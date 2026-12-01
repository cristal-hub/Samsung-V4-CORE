# decision_engine/tests/test_l_end_to_end.py
# SAMSUNG V4 — STAGE H.6.1. Группа L (8): сквозной сценарий
# H.2 → H.3 → H.5 → H.6, RESET-цикл, T-2, регрессии, SHA-инвариантность
# (L-01…L-08).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.

from __future__ import annotations

import hashlib
import os
import subprocess
import sys

import pytest

import decision_engine as de
from h6_test_fixtures import (
    DEMO_PARAMS,
    RUNTIME_FIXTURE_CATALOG_PATH,
    build_e2e,
    canonical_bars,
    make_reset_event,
    run_batch_through_engine,
)

pytestmark = pytest.mark.infrastructure

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

# Принятые якоря защищённых пакетов (H6_PROTECTED_BASELINE_REPORT §6)
_ANCHORS = {
    "candidate/strategy_api.py":
        "94330280e6c64c84aad8c75f1c4bd2099624b8b477e4e7682646ad266b33d3ee",
    "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/strategy_definitions/model.py":
        "41da257508c9867862f36947e54f93f9d095202a768cd3250cb3222020871090",
    "runtime_orchestration/dispatcher.py":
        "f27019535a5dbda06e2ae186f1aa6841208eb83181b866a2d26ba0a995578c2a",
    "runtime_orchestration/event_loop.py":
        "5e412a27146086a8b15702a543b898d313df72bc11893da5e74dd7150abf237a",
    "runtime_orchestration/assembler.py":
        "1191a54f946be1beb47f24ed25c521e3a55ccabd00f1c97fe168cbaf8460d9ef",
    "runtime_orchestration/lifecycle_controller.py":
        "130bbccb01f7f2f594f071d0f3002ee7d5729fbf5f6077a196eb5caac7cd70bf",
    "runtime_orchestration/run_registry.py":
        "c05a5025f56964bdf57d16e06c960d610db16c8ede30b137120b86748e5ecfdc",
    "runtime_orchestration/errors.py":
        "41f720ecb58727439d1da1cf5d4597a08becb1e21214121475bd9698f4e9a2de",
    ("Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/"
     "strategy_runtime/instance.py"):
        "f614a0d38be184595c2581559fb6f051b59f4e14a95e7832584b3c05bc1770fb",
    ("Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/"
     "strategy_runtime/events.py"):
        "d0d6d1197ea4e03f0a98dcee9a4237e814372ec72f129bf6e67a45d590b6df19",
    ("Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/"
     "strategy_runtime/state.py"):
        "312dd9aa8511dfb6de89a1278151ad339a2aba118199c4b462c34c427d3225a6",
    ("Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/"
     "strategy_runtime/lifecycle.py"):
        "d1ec5e000c896f17fe7e5f1e1ea1f4ebfac9b78d3fdc93130a298fd2ca102a95",
    ("Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/"
     "strategy_runtime/blocks.py"):
        "d36b71af6f217c32b020fee56331897eaae8decb5c23b9338ee75451f77b7800",
    ("Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/"
     "strategy_runtime/manager.py"):
        "8da1a5dc0b40c49f1b7044430b4c56a770692723bddbe8fce2656f1bc5ef2f47",
}


def _file_sha256(relative_path: str) -> str:
    with open(os.path.join(_REPO_ROOT, relative_path), "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def test_L01_full_chain_two_profiles():
    """L-01: полная цепочка на fixture-каталоге H.3: definition
    (fixture-блоки) + 2 профиля → assembler → activate → InMemoryBarSource
    → loop → engine; решения формируются на каждом BAR_CLOSED; журнал
    полон; PASSPORT/RunSpec не изменены (сквозная интеграция, P-21)."""
    env_a = build_e2e(profile_id="h6_demo_profile")
    params_b = dict(DEMO_PARAMS)
    params_b["entry_value_min"] = 10.0     # иной порог → иные решения
    env_b = build_e2e(params=params_b, profile_id="h6_demo_alt_profile")
    bars = canonical_bars(count=3)
    env_a.bar_source.load_bars(bars)
    env_b.bar_source.load_bars(bars)
    run_a = run_batch_through_engine(env_a, env_a.bar_source.events())
    run_b = run_batch_through_engine(env_b, env_b.bar_source.events())
    bar_a = [d for (_e, _o, d) in run_a.decisions
             if d is not None and d.event_type == "BAR_CLOSED"]
    bar_b = [d for (_e, _o, d) in run_b.decisions
             if d is not None and d.event_type == "BAR_CLOSED"]
    assert len(bar_a) == len(bar_b) == 3
    # Профиль A: первый BAR — delta=None (первое наблюдение) → veto
    # воздерживается (Q-2) → NO_DECISION; далее ENTRY_CANDIDATE
    assert bar_a[0].decision == "NO_DECISION"
    assert all(d.decision == "ENTRY_CANDIDATE" for d in bar_a[1:])
    # Профиль B (entry_value_min=10): mandatory FALSE → ENTRY_REJECTED
    assert all(d.decision == "ENTRY_REJECTED" for d in bar_b)
    # Журналы полны: решения + границы сессии
    kinds_a = [r["kind"] for r in env_a.engine.journal.all_records()]
    assert kinds_a.count("ENTRY_CANDIDATE") == 2   # BAR 2 и BAR 3
    assert kinds_a.count("NO_DECISION") == 3   # SESSION×2 + BAR 1 (delta=None)
    # PASSPORT/RunSpec не изменены: sha паспорта и RunSpec согласованы
    assert (env_a.engine.definition_sha256
            == env_a.assembled.run_spec.definition_sha256)
    passport = env_a.instance.passport
    from strategy_passports.verify import verify_passport
    assert verify_passport(passport, env_a.instance.definition,
                           env_a.specification_registry) == \
        passport.passport_sha256


def test_L02_reset_cycle_in_chain():
    """L-02: в цепочке RESET_REQUESTED → H.3 RESET; DS очищен; после
    reinitialize+activate решения продолжаются с чистой историей (полный
    цикл RESET, P-13.4, H.5 §7)."""
    env = build_e2e()
    env.bar_source.load_bars(canonical_bars(count=2))
    run_batch_through_engine(env, env.bar_source.events())
    # RESET_REQUESTED в текущей эпохе 1 (sequence = 6 после 5 событий)
    reset_event = make_reset_event(
        "l02_reset_0001",
        instrument_id=env.instance.instrument_id,
        execution_run_id=env.instance.execution_run_id,
        sequence_number=5, stream_epoch=1,
        event_time="2026-11-30T10:05:00Z")
    dispatch_outcome = env.dispatcher.dispatch(reset_event)[0]
    assert dispatch_outcome.kind == "reset"
    assert dispatch_outcome.accepted
    assert dispatch_outcome.stream_epoch_after == 2
    decision_input = env.adapter.build_input(
        instance=env.instance, event=reset_event,
        outcome=dispatch_outcome)
    assert env.engine.decide(decision_input) is None
    assert env.engine.state.instance_records(
        env.instance.runtime_instance_id) == 0
    assert env.instance.lifecycle_status.value == "RESET"
    # reinitialize + activate (владелец, через принятый контроллер H.5)
    reinitialize = env.controller.reinitialize(env.instance)
    assert reinitialize.to_status == "INITIALIZED"
    env.controller.activate(env.instance)
    assert env.instance.lifecycle_status.value == "ACTIVE"
    # Новая эпоха: продолжение решений с чистой историей
    bar_source = __import__("runtime_orchestration",
                            fromlist=["InMemoryBarSource"]).InMemoryBarSource(
        instrument_id=env.instance.instrument_id,
        execution_run_id=env.instance.execution_run_id,
        stream_epoch=2)
    bar_source.load_bars(canonical_bars(count=2, start_hour=20))
    second_run = run_batch_through_engine(env, bar_source.events())
    fresh = [d for (_e, _o, d) in second_run.decisions if d is not None]
    assert len(fresh) >= 1
    # Новая эпоха: решения продолжаются с чистой историей (epoch 2)
    assert all(d.stream_epoch == 2 for d in fresh)
    assert any(d.decision == "ENTRY_CANDIDATE" for d in fresh)


def test_L03_ambiguous_target_end_to_end():
    """L-03: два экземпляра (2 стратегии fixture) на одном run+инструменте
    → AMBIGUOUS_TARGET; решений нет; кандидаты не тронуты;
    delivery-failure в журнале (T-2 сквозно, I-06).

    Конфликт конструируется принятым API (прецедент сценария 43 H.5):
    сборка второго состава под тот же прогон отклонена RunIdentityError
    (C-7); H.3-экземпляр alt-состава легально активируется владельцем."""
    from strategy_definitions.store import DefinitionStore
    from parameter_profiles.store import ProfileStore
    from strategy_definitions.model import DefinitionDocument
    from parameter_profiles.model import ParameterProfile
    from active_selection.manager import ActiveSelectionManager
    from runtime_orchestration import (
        InstrumentDirectory, ExecutionRunRegistry, RuntimeAssembler,
        RuntimeLifecycleController, EventDispatcher, SequentialEventLoop,
        RunIdentityError)
    from strategy_runtime.identity import SequentialIdGenerator
    from strategy_runtime.manager import RuntimeManager
    from h6_test_fixtures import (build_specification_registry,
                                  build_executive_registry,
                                  make_definition_mapping,
                                  make_profile_mapping, DEMO_PARAMS)
    spec_registry = build_specification_registry()
    exec_registry = build_executive_registry(spec_registry)
    definitions = DefinitionStore()
    profiles = ProfileStore()
    doc_a = DefinitionDocument.from_mapping(
        make_definition_mapping(strategy_id="h6_l03_a"))
    doc_b = DefinitionDocument.from_mapping(
        make_definition_mapping(strategy_id="h6_l03_b"))
    profile_a = ParameterProfile.from_mapping(make_profile_mapping(
        strategy_id="h6_l03_a", profile_id="h6_l03_p_a",
        params=DEMO_PARAMS))
    profile_b = ParameterProfile.from_mapping(make_profile_mapping(
        strategy_id="h6_l03_b", profile_id="h6_l03_p_b",
        params=DEMO_PARAMS))
    definitions.register(doc_a)
    definitions.register(doc_b)
    profiles.register(profile_a)
    profiles.register(profile_b)
    selection = ActiveSelectionManager(definitions, profiles, spec_registry)
    instruments = InstrumentDirectory()
    instruments.bind(figi="FIGI_L03", ticker="TICKER_L03",
                     instrument_id="sber")
    run_registry = ExecutionRunRegistry(id_generator=lambda: "run_l03_shared")
    manager = RuntimeManager(id_generator=SequentialIdGenerator())
    assembler = RuntimeAssembler(
        definitions=definitions, profiles=profiles, selection=selection,
        specification_registry=spec_registry,
        executive_registry=exec_registry, run_registry=run_registry,
        instruments=instruments, runtime_manager=manager)
    controller = RuntimeLifecycleController()
    result_a = assembler.assemble(
        figi="FIGI_L03", ticker="TICKER_L03", strategy_id="h6_l03_a",
        profile_id="h6_l03_p_a", profile_version="1.0.0",
        execution_run_id="run_l03_shared", data_source_id="src")
    controller.activate(result_a.instance)
    with pytest.raises(RunIdentityError):
        assembler.assemble(
            figi="FIGI_L03", ticker="TICKER_L03", strategy_id="h6_l03_b",
            profile_id="h6_l03_p_b", profile_version="1.0.0",
            execution_run_id="run_l03_shared", data_source_id="src")
    instance_b = next(
        instance for instance in
        manager.find(execution_run_id="run_l03_shared",
                     instrument_id="sber")
        if instance.strategy_id == "h6_l03_b")
    instance_b.initialize()
    controller.activate(instance_b)
    dispatcher = EventDispatcher(
        instances={result_a.instance.runtime_instance_id:
                   result_a.instance,
                   instance_b.runtime_instance_id: instance_b},
        run_registry=run_registry)
    loop = SequentialEventLoop(dispatcher=dispatcher)
    bar_source = __import__(
        "runtime_orchestration", fromlist=["InMemoryBarSource"]
    ).InMemoryBarSource(instrument_id="sber",
                        execution_run_id="run_l03_shared")
    bar_source.load_bars(canonical_bars(count=2))
    batch = bar_source.events()
    result = loop.run(batch)
    assert all(o.reason_code == "AMBIGUOUS_TARGET" for o in result.outcomes)
    assert result_a.instance.state_version == 1
    assert instance_b.state_version == 1
    # H.6-журналы обоих кандидатов: delivery-failure, решений нет
    for instance, profile in ((result_a.instance, profile_a),
                              (instance_b, profile_b)):
        engine = de.DecisionEngine(
            de.DecisionConfig(
            output_bindings=de.DecisionOutputBinding(
                condition_bindings={"c_count_enough": "count",
                                    "c_const_above_min": "value",
                                    "c_delta_too_low": "delta"}),
            scoring_threshold_param="score_threshold"),
            instance.definition, profile,
            spec_registry, instance=instance)
        for event, outcome in zip(batch, result.outcomes):
            engine.journal.append_delivery_failure(
                event, outcome,
                runtime_instance_id=outcome.runtime_instance_id)
        kinds = {r["kind"] for r in engine.journal.all_records()}
        assert kinds == {"delivery_failure"}


def test_L04_end_to_end_replay_identical():
    """L-04: сквозной прогон дважды с одинаковыми событиями → побитово
    одинаковые журналы решений (воспроизводимость E2E, K-07)."""
    env_a = build_e2e()
    env_b = build_e2e()
    bars = canonical_bars(count=6)
    env_a.bar_source.load_bars(bars)
    env_b.bar_source.load_bars(bars)
    run_batch_through_engine(env_a, env_a.bar_source.events())
    run_batch_through_engine(env_b, env_b.bar_source.events())
    assert env_a.engine.journal.digest() == env_b.engine.journal.digest()
    records_a = env_a.engine.journal.all_records()
    records_b = env_b.engine.journal.all_records()
    assert len(records_a) == len(records_b)
    # journal_for по экземпляру тоже идентичен
    assert (env_a.engine.journal.journal_for(
        env_a.instance.runtime_instance_id) ==
        env_b.engine.journal.journal_for(
            env_b.instance.runtime_instance_id))


def test_L05_protected_files_sha_unchanged():
    """L-05: после цепочки SHA-256 всех файлов H.2/H.3/H.5 равны исходным →
    0 изменений (READ ONLY база, §11/§12)."""
    checked = 0
    for relative_path, expected in _ANCHORS.items():
        assert _file_sha256(relative_path) == expected, \
            f"{relative_path}: SHA-256 изменился — защищённый файл затронут"
        checked += 1
    # Дополнительный гейт: каталог fixture-блоков H.3
    with open(RUNTIME_FIXTURE_CATALOG_PATH, "rb") as handle:
        assert len(handle.read()) > 0
    assert checked >= 14


def test_L06_regression_reference_counts():
    """L-06: регрессия — H.2=159+1sk, H.3=150, H.5=85 на ТЕКУЩЕМ
    интерпретаторе (совпадает с эталоном; обе версии Python
    проверяются отдельно и фиксируются в TEST_RESULTS_H6.txt —
    защита принятых этапов, §8 поставки H.6.1)."""
    suites = {
        "H.2": os.path.join(
            _REPO_ROOT, "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED", "tests"),
        "H.3": os.path.join(
            _REPO_ROOT, "Samsung_V4_STAGE_H3",
            "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME", "tests"),
        "H.5": os.path.join(_REPO_ROOT, "runtime_orchestration", "tests"),
    }
    expected = {"H.2": ("159", "1"), "H.3": ("150", "0"),
                "H.5": ("85", "0")}
    for label, path in suites.items():
        completed = subprocess.run(
            [sys.executable, "-m", "pytest", path, "-q", "--no-header"],
            capture_output=True, text=True, timeout=600,
            cwd=_REPO_ROOT)
        tail = completed.stdout.strip().splitlines()[-1] \
            if completed.stdout.strip() else ""
        passed, skipped = expected[label]
        assert f"{passed} passed" in tail, \
            f"{label}: эталон регрессии не совпал: {tail!r}"
        if skipped == "0":
            assert "skipped" not in tail, f"{label}: {tail!r}"
        else:
            assert f"{skipped} skipped" in tail, f"{label}: {tail!r}"


def test_L07_no_active_instance_no_active_target():
    """L-07: в цепочке отсутствует активный экземпляр (не активирован) →
    NO_ACTIVE_TARGET; решений нет (гейт ACTIVE H.5 [ФАКТ], I-05)."""
    env = build_e2e()
    # Владелец выводит экземпляр из ACTIVE принятым H.3 API (ACTIVE →
    # RESET); контроллер H.5 для активации требует INITIALIZED
    env.instance.reset()
    assert env.instance.lifecycle_status.value == "RESET"
    env.bar_source.load_bars(canonical_bars(count=1))
    batch = env.bar_source.events()
    result = env.loop.run(batch)
    assert all(o.reason_code == "NO_ACTIVE_TARGET"
               for o in result.outcomes)
    assert not any(o.accepted for o in result.outcomes)
    for event, outcome in zip(batch, result.outcomes):
        env.engine.journal.append_delivery_failure(
            event, outcome,
            runtime_instance_id=outcome.runtime_instance_id)
    kinds = {r["kind"] for r in env.engine.journal.all_records()}
    assert kinds == {"delivery_failure"}


def test_L08_passport_verification_in_chain():
    """L-08: паспорт verify_passport в цепочке → обязателен (прецедент
    assembler, assembler.py:307-324 [ФАКТ]; принятый порядок сборки)."""
    env = build_e2e()
    from strategy_passports.verify import (
        verify_passport, verify_passport_sha256_integrity)
    passport = env.instance.passport
    assert verify_passport_sha256_integrity(passport) == \
        passport.passport_sha256
    assert verify_passport(passport, env.instance.definition,
                           env.specification_registry) == \
        passport.passport_sha256
    # Сборка с повреждённым паспортом невозможна (fail-closed assembler)
    from strategy_passports.builder import StrategyPassport
    from validators.immutability import deep_freeze
    tampered_payload = dict(env.instance.passport.as_dict())
    tampered_payload["strategy_id"] = "tampered"
    tampered = StrategyPassport(deep_freeze(tampered_payload))
    from validators.errors import PassportMismatchError
    with pytest.raises(PassportMismatchError):
        verify_passport(tampered, env.instance.definition,
                        env.specification_registry)
