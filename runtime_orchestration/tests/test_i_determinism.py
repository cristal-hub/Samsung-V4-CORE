# runtime_orchestration/tests/test_i_determinism.py
# SAMSUNG V4 — STAGE H.5. Группа I: детерминизм оркестрации (ТЗ §11,
# сценарии 65-68).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# 65 — повтор ОДНОГО И ТОГО ЖЕ набора событий на свежих идентичных
#      экземплярах -> побитово идентичные порядок, состояния, traces,
#      state_sha256, ПОЛНЫЙ состав outcomes (включая reason_code
#      отказов доставки);
# 66 — interleaved == solo на уровне оркестрации; вариант с RESET:
#      совместный прогон с RESET одного экземпляра == комбинация
#      solo-прогонов (P-5/P-6);
# 67 — детерминированные генераторы id -> идентичные идентификаторы и
#      дампы RunSpec (run_spec_sha256 без created_at_utc);
# 68 — инфраструктурная чистота среды: fixture-only реестр, только
#      RUNTIME_TEST_EXECUTORS, запрет запрещённых импортов/системного
#      времени в тестовых источниках.

import ast
import json
import os

import pytest

from validators.persistence import verify_document_stamp

pytestmark = pytest.mark.infrastructure

from runtime_orchestration import SequentialEventLoop, EventDispatcher

from h5_test_fixtures import (
    FIGI_A,
    FIGI_B,
    INSTRUMENT_ID_A,
    INSTRUMENT_ID_B,
    PROFILE_ID,
    TICKER_A,
    TICKER_B,
    FreshEnvironment,
    make_bar_event,
    make_price_event,
    make_reset_event,
    register_demo_artifacts,
)

_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))

FORBIDDEN_TEST_MODULES = {
    "socket", "ssl", "urllib", "http", "requests", "websocket",
    "subprocess", "multiprocessing", "threading", "asyncio",
    "pandas", "numpy", "ctypes",
}


def _loop_for(instances, run_registry):
    dispatcher = EventDispatcher(
        instances={instance.runtime_instance_id: instance
                   for instance in instances},
        run_registry=run_registry)
    return SequentialEventLoop(dispatcher=dispatcher)


def _deterministic_batch():
    """Батч с ПОЛНЫМ спектром исходов: успешные доставки, отказ
    обработки H.3 (дубль) и отказ доставки (чужой ключ)."""
    return [
        make_price_event("evt-i-a1", INSTRUMENT_ID_A, "run_h5_i65", 1,
                         "2026-11-30T10:00:00Z"),
        make_price_event("evt-i-b1", INSTRUMENT_ID_B, "run_h5_i65", 1,
                         "2026-11-30T10:01:00Z"),
        # Дубль event_id (второй -> H3_REJECTED DuplicateEvent).
        make_price_event("evt-i-a1", INSTRUMENT_ID_A, "run_h5_i65", 1,
                         "2026-11-30T10:00:00Z"),
        # Чужой ключ (ни одного экземпляра) -> NO_INSTANCE_FOR_KEY.
        make_price_event("evt-i-x1", "other_instrument", "run_h5_i65", 1,
                         "2026-11-30T10:02:00Z"),
        make_bar_event("evt-i-a2", INSTRUMENT_ID_A, "run_h5_i65", 2,
                       "2026-11-30T10:03:00Z"),
        make_bar_event("evt-i-b2", INSTRUMENT_ID_B, "run_h5_i65", 2,
                       "2026-11-30T10:04:00Z"),
    ]


def test_scenario_65_repeated_run_bitwise_identical(
        specification_registry, executive_registry):
    """(65) Повтор того же набора событий на свежих идентичных
    экземплярах (детерминированные id) -> побитово идентичные порядок,
    состояния, traces, state_sha256 и полный состав outcomes."""
    fingerprints = []
    for _run_index in range(2):
        env = FreshEnvironment(specification_registry, executive_registry)
        env.register_demo_artifacts()
        result_a = env.assemble_active(
            figi=FIGI_A, ticker=TICKER_A, execution_run_id="run_h5_i65",
            strategy_id="h5_pipeline_demo", profile_id=PROFILE_ID,
            profile_version="1.0.0")
        result_b = env.assemble_active(
            figi=FIGI_B, ticker=TICKER_B, execution_run_id="run_h5_i65",
            strategy_id="h5_pipeline_demo", profile_id=PROFILE_ID,
            profile_version="1.0.0")
        loop = _loop_for([result_a.instance, result_b.instance],
                         env.run_registry)
        loop_result = loop.run(_deterministic_batch())
        fingerprints.append({
            "order": [outcome.runtime_instance_id
                      for outcome in loop_result.outcomes],
            "reasons": [outcome.reason_code
                        for outcome in loop_result.outcomes],
            "errors": [outcome.error for outcome in loop_result.outcomes],
            "versions": [outcome.state_version_after
                         for outcome in loop_result.outcomes],
            "sha_a": result_a.instance.state_sha256(),
            "sha_b": result_b.instance.state_sha256(),
            "trace_a": result_a.instance.execution_trace(),
            "trace_b": result_b.instance.execution_trace(),
            "run_ids": [result_a.run_spec.execution_run_id,
                        result_b.run_spec.execution_run_id],
            "instance_ids": [result_a.instance.runtime_instance_id,
                             result_b.instance.runtime_instance_id],
        })
    assert fingerprints[0] == fingerprints[1]
    # Спектр исходов действительно представлен (проверка не пустая);
    # порядок исходов == порядку слияния: a1(10:00), дубль a1(10:00,
    # вторая голова того же потока), b1(10:01), x1(10:02), a2(10:03),
    # b2(10:04).
    assert fingerprints[0]["reasons"] == [
        "OK", "H3_REJECTED", "OK", "NO_INSTANCE_FOR_KEY", "OK", "OK"]
    assert "DuplicateEvent" in fingerprints[0]["errors"][1]
    # Причина отказа доставки — машиночитаемый reason_code (T-2/R-6),
    # а не подстрока сообщения.
    assert fingerprints[0]["reasons"][3] == "NO_INSTANCE_FOR_KEY"


def test_scenario_66_interleaved_equals_solo_including_reset(
        specification_registry, executive_registry):
    """(66) Interleaved == solo на уровне оркестрации; в варианте с
    RESET: совместный прогон с RESET экземпляра A == комбинация
    solo-прогонов (P-5/P-6)."""
    # --- solo-прогоны (эталон) ------------------------------------------
    solo = {}
    for tag, figi, ticker, instrument, events in (
            ("a", FIGI_A, TICKER_A, INSTRUMENT_ID_A, [
                make_price_event("evt-66-a1", INSTRUMENT_ID_A,
                                 "run_h5_i66_solo", 1,
                                 "2026-11-30T10:00:00Z"),
                make_bar_event("evt-66-a2", INSTRUMENT_ID_A,
                               "run_h5_i66_solo", 2,
                               "2026-11-30T10:01:00Z"),
                make_reset_event("evt-66-a-reset", INSTRUMENT_ID_A,
                                 "run_h5_i66_solo", 3,
                                 "2026-11-30T10:02:00Z"),
            ]),
            ("b", FIGI_B, TICKER_B, INSTRUMENT_ID_B, [
                make_price_event("evt-66-b1", INSTRUMENT_ID_B,
                                 "run_h5_i66_solo", 1,
                                 "2026-11-30T10:00:00Z"),
                make_bar_event("evt-66-b2", INSTRUMENT_ID_B,
                               "run_h5_i66_solo", 2,
                               "2026-11-30T10:01:00Z"),
                make_bar_event("evt-66-b3", INSTRUMENT_ID_B,
                               "run_h5_i66_solo", 3,
                               "2026-11-30T10:02:00Z"),
            ])):
        env = FreshEnvironment(specification_registry, executive_registry)
        env.register_demo_artifacts()
        result = env.assemble_active(
            figi=figi, ticker=ticker, execution_run_id="run_h5_i66_solo",
            strategy_id="h5_pipeline_demo", profile_id=PROFILE_ID,
            profile_version="1.0.0")
        loop = _loop_for([result.instance], env.run_registry)
        loop.run(events)
        solo[tag] = (result.instance.state_sha256(),
                     result.instance.execution_trace(),
                     result.instance.lifecycle_status.value)
    assert solo["a"][2] == "RESET"       # RESET_REQUESTED обработан
    assert solo["b"][2] == "ACTIVE"

    # --- совместный прогон (interleaved, RESET A в общем батче) ---------
    env = FreshEnvironment(specification_registry, executive_registry)
    env.register_demo_artifacts()
    result_a = env.assemble_active(
        figi=FIGI_A, ticker=TICKER_A, execution_run_id="run_h5_i66_joint",
        strategy_id="h5_pipeline_demo", profile_id=PROFILE_ID,
        profile_version="1.0.0")
    result_b = env.assemble_active(
        figi=FIGI_B, ticker=TICKER_B, execution_run_id="run_h5_i66_joint",
        strategy_id="h5_pipeline_demo", profile_id=PROFILE_ID,
        profile_version="1.0.0")
    joint_loop = _loop_for([result_a.instance, result_b.instance],
                           env.run_registry)
    joint = joint_loop.run([
        make_price_event("evt-66-a1", INSTRUMENT_ID_A,
                         "run_h5_i66_joint", 1, "2026-11-30T10:00:00Z"),
        make_price_event("evt-66-b1", INSTRUMENT_ID_B,
                         "run_h5_i66_joint", 1, "2026-11-30T10:00:00Z"),
        make_bar_event("evt-66-a2", INSTRUMENT_ID_A,
                       "run_h5_i66_joint", 2, "2026-11-30T10:01:00Z"),
        make_bar_event("evt-66-b2", INSTRUMENT_ID_B,
                       "run_h5_i66_joint", 2, "2026-11-30T10:01:00Z"),
        make_reset_event("evt-66-a-reset", INSTRUMENT_ID_A,
                         "run_h5_i66_joint", 3, "2026-11-30T10:02:00Z"),
        make_bar_event("evt-66-b3", INSTRUMENT_ID_B,
                       "run_h5_i66_joint", 3, "2026-11-30T10:02:00Z"),
    ])
    assert joint.failed_count == 0
    assert all(outcome.reason_code == "OK"
               for outcome in joint.outcomes)
    # per-instance: joint == solo (P-5/P-6); статус A — RESET, B — ACTIVE.
    assert (result_a.instance.state_sha256(),
            result_a.instance.execution_trace(),
            result_a.instance.lifecycle_status.value) == solo["a"]
    assert (result_b.instance.state_sha256(),
            result_b.instance.execution_trace(),
            result_b.instance.lifecycle_status.value) == solo["b"]


def test_scenario_67_deterministic_ids_and_run_spec_dumps(
        specification_registry, executive_registry, tmp_path):
    """(67) С детерминированными генераторами id повторный полный
    конвейер даёт идентичные идентификаторы и идентичные дампы RunSpec
    (run_spec_sha256 не зависит от created_at_utc)."""
    dumps = []
    for index in range(2):
        env = FreshEnvironment(specification_registry, executive_registry)
        env.register_demo_artifacts()
        result_a = env.assemble_active(
            figi=FIGI_A, ticker=TICKER_A,
            strategy_id="h5_pipeline_demo", profile_id=PROFILE_ID,
            profile_version="1.0.0")
        result_b = env.assemble_active(
            figi=FIGI_B, ticker=TICKER_B,
            strategy_id="h5_pipeline_demo", profile_id=PROFILE_ID,
            profile_version="1.0.0")
        target = str(tmp_path / f"dumps_{index}")
        os.makedirs(target, exist_ok=False)
        written = env.run_registry.save_directory(target)
        assert len(written) == 2
        dumps.append({
            "instance_ids": [result_a.instance.runtime_instance_id,
                             result_b.instance.runtime_instance_id],
            "run_ids": [result_a.run_spec.execution_run_id,
                        result_b.run_spec.execution_run_id],
            "sha": [result_a.run_spec.run_spec_sha256(),
                    result_b.run_spec.run_spec_sha256()],
            "files": {os.path.basename(path):
                      json.load(open(path, encoding="utf-8"))
                      for path in written},
        })
    assert dumps[0]["instance_ids"] == dumps[1]["instance_ids"]
    assert dumps[0]["run_ids"] == dumps[1]["run_ids"]
    assert dumps[0]["sha"] == dumps[1]["sha"]
    # Каждый дамп независимо проходит проверку целостности. Штамп
    # content_sha256 покрывает ВЕСЬ документ, включая created_at_utc,
    # поэтому между двумя корректными дампами он может различаться.
    for name in dumps[0]["files"]:
        left = dict(dumps[0]["files"][name])
        right = dict(dumps[1]["files"][name])
        assert verify_document_stamp(left) == left["content_sha256"]
        assert verify_document_stamp(right) == right["content_sha256"]

        # Сравниваем идентичность RunSpec и остальные данные. Временная
        # метка и её производный integrity-stamp не являются identity.
        left.pop("created_at_utc")
        right.pop("created_at_utc")
        left.pop("content_sha256")
        right.pop("content_sha256")
        assert left == right, name
    assert "created_at_utc" in dumps[0]["files"][
        dumps[0]["run_ids"][0] + ".run_spec.json"]


def test_scenario_68_infrastructure_purity(specification_registry,
                                           executive_registry):
    """(68) Инфраструктурная чистота: fixture-only реестр (catalog_kind
    test_fixtures; каждая запись fixture=true; historical_engine_
    compatibility.supported=false, engines=[]); исполнители — ровно
    RUNTIME_TEST_EXECUTORS; в тестовых источниках нет запрещённых
    импортов и системного времени."""
    from h5_test_fixtures import RUNTIME_FIXTURE_CATALOG
    from runtime_test_blocks import RUNTIME_TEST_EXECUTORS
    assert RUNTIME_FIXTURE_CATALOG["catalog_kind"] == "test_fixtures"
    entries = RUNTIME_FIXTURE_CATALOG["entries"]
    assert len(entries) == 3
    for entry in entries:
        assert entry["fixture"] is True
        compatibility = entry["historical_engine_compatibility"]
        assert compatibility["supported"] is False
        assert compatibility["engines"] == []
    # Реестр спецификаций содержит РОВНО fixture-блоки (без 31-блочного
    # рабочего каталога).
    assert specification_registry.count() == 3
    assert set(specification_registry.block_ids()) == {
        "test_const_output", "test_linear_counter",
        "test_last_price_delta"}
    # Исполнители — ровно три технических реализации H.3.
    assert len(RUNTIME_TEST_EXECUTORS) == 3
    assert executive_registry.count() == 3
    # Тестовые источники: без запрещённых импортов и без системного
    # времени (структурная проверка среды; сценарии 70-73 закрепляют
    # пакет, этот — тестовую среду).
    for name in sorted(os.listdir(_TESTS_DIR)):
        if not name.endswith(".py"):
            continue
        path = os.path.join(_TESTS_DIR, name)
        with open(path, "r", encoding="utf-8") as handle:
            source = handle.read()
        tree = ast.parse(source, filename=path)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    assert top not in FORBIDDEN_TEST_MODULES, \
                        f"tests/{name}: запрещённый import {alias.name}"
            elif isinstance(node, ast.ImportFrom):
                top = (node.module or "").split(".")[0]
                if node.level == 0 and top:
                    assert top not in FORBIDDEN_TEST_MODULES, \
                        f"tests/{name}: запрещённый import from " \
                        f"{node.module}"
                    assert top != "datetime", \
                        f"tests/{name}: системное время запрещено"
            elif isinstance(node, ast.Call) and \
                    isinstance(node.func, ast.Attribute) and \
                    node.func.attr == "now":
                raise AssertionError(
                    f"tests/{name}: вызов .now() запрещён "
                    "(никакого системного времени в тестах H.5)")
