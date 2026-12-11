# verification/h7_6_r7/conftest.py
# SAMSUNG V4 CORE — H7.6 — R7 — ТЕСТОВЫЙ HARNESS (прецедент R2–R6;
# план R6/R7 §9 F6, §10; ТЗ R7 §11/§13).
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# РОЛЬ ЭТОГО ФАЙЛА:
#   * детерминированный bootstrap sys.path (прецедент conftest R2–R6);
#   * регистрация маркеров h7_6_r7 / windows_integration;
#   * переиспользование harness R6 (importlib, единый источник, нулевой
#     дрейф): fault-injection seam R2 (FakeWindowsApi), физическая
#     изоляция tmp_path (H76-TEST-HARNESS-CORRECTION-01: Windows —
#     абсолютный путь "<tmp_path>\<name>-<n>"; POSIX — Windows-стиль имя
#     внутри tmp_path; fail-closed H76_TMP_VOLUME_NOT_C), РЕАЛЬНЫЕ
#     корпуса прогонов H7.5, фабрика циклов, run_r5/run_r6-обёртки,
#     tree_snapshot;
#   * НОВЫЕ живые корпуса R7 (RESET при открытой позиции — строка R4
#     матрицы §9; неполный fill без apply — исход E1/Outcome 2),
#     собранные ТОЛЬКО публичными API принятых слоёв (никаких
#     синтетических подделок реальных журналов);
#   * трансформации корпусов для N6-негативов (orphan/конфликт/дубликат/
#     идентификаторы/последовательности/RESET-строки): ТОЛЬКО тестовый
#     код над синтетическими хранилищами; record_sha256/transition_sha256
#     мутированных записей пересчитываются ПО ФОРМУЛЕ ИСТОЧНИКА
#     (композиции виртуальных журналов/переходов — R-04: формулы НЕ
#     меняются и не дублируются); цепочка AJ перестраивается РЕАЛЬНОЙ
#     доставкой glue (свежий AuditLedger + ExecutionAuditCoordinator) —
#     AJ всегда согласован с изменённым EJ;
#   * владельческая фабрика RecoverySession (прецедент composition.
#     open_recovery_session(): RecoverySession КАК ЕСТЬ над переданными
#     engine/vpm; session_registry — свежий носитель границы «одна сессия
#     за раз»).
#
# Границы: production-код не изменяется и не подменяется; никакой
# случайности; системное время не используется (фиксированные строки
# времени — данные); mutations — только в тестовых корпусах до flush.

import copy
import importlib.util
import os
import sys
from types import SimpleNamespace

import pytest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_VERIFICATION_DIR = os.path.dirname(_THIS_DIR)
_REPO_ROOT = os.path.dirname(_VERIFICATION_DIR)

if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

_H2_ROOT = os.path.join(_REPO_ROOT,
                        "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED")
_H3_ROOT = os.path.join(_REPO_ROOT, "Samsung_V4_STAGE_H3",
                        "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME")
_VE_TESTS_DIR = os.path.join(_REPO_ROOT, "virtual_execution", "tests")

# --- fail-closed: наличие production-поставок ------------------------------
if not os.path.isfile(os.path.join(_REPO_ROOT, "durable_persistence",
                                   "recovery", "crosslayer.py")):
    raise pytest.UsageError(
        "H7_6_R7: не найден production-модуль durable_persistence/"
        "recovery/crosslayer.py — поставка R7 неполна")
if not os.path.isfile(os.path.join(_REPO_ROOT, "durable_persistence",
                                   "recovery", "replay.py")):
    raise pytest.UsageError(
        "H7_6_R7: не найден production-модуль durable_persistence/"
        "recovery/replay.py — поставка R6(б) неполна")
if not os.path.isfile(os.path.join(_H2_ROOT, "validators",
                                   "canonical.py")):
    raise pytest.UsageError(
        "H7_6_R7: не найдена интегрированная база H.2 — репозиторий "
        "неполон")
if not os.path.isfile(os.path.join(_H3_ROOT, "strategy_runtime",
                                   "__init__.py")):
    raise pytest.UsageError(
        "H7_6_R7: не найдена поставка H.3 (механизм H75Stack) — "
        "репозиторий неполон")

for _path in (_REPO_ROOT, _H2_ROOT, _H3_ROOT, _VE_TESTS_DIR):
    if os.path.isdir(_path) and _path not in sys.path:
        sys.path.insert(0, _path)

# --- переиспользование harness R6 (тот же файл-источник, без копии; ------
# --- R6 conftest сам переиспользует harness R5) ---------------------------
_R6_CONFTEST_PATH = os.path.join(_VERIFICATION_DIR, "h7_6_r6",
                                 "conftest.py")
_spec = importlib.util.spec_from_file_location(
    "h7_6_r6_conftest_for_r7", _R6_CONFTEST_PATH)
_r6_conftest = importlib.util.module_from_spec(_spec)
sys.modules["h7_6_r6_conftest_for_r7"] = _r6_conftest
_spec.loader.exec_module(_r6_conftest)

_r5_conftest = _r6_conftest._r5_conftest

FakeWindowsApi = _r6_conftest.FakeWindowsApi
tree_snapshot = _r6_conftest.tree_snapshot
read_raw = _r6_conftest.read_raw
write_raw = _r6_conftest.write_raw
JOURNAL_DIRNAME_BY_KEY = _r6_conftest.JOURNAL_DIRNAME_BY_KEY
build_main_corpus = _r6_conftest.build_main_corpus
build_reset_corpus = _r6_conftest.build_reset_corpus
build_k1_corpus = _r6_conftest.build_k1_corpus
build_confirmed_storage = _r6_conftest.build_confirmed_storage
run_r5 = _r6_conftest.run_r5
build_composition = _r6_conftest.build_composition
run_r6_replay = _r6_conftest.run_r6_replay
make_run_identity = _r6_conftest.make_run_identity
make_v2_policy = _r6_conftest.make_v2_policy
_capture = _r6_conftest._capture
_deliver = _r6_conftest._deliver
_stack_slot_identity = _r6_conftest._stack_slot_identity
INSTRUMENT_X = _r6_conftest.INSTRUMENT_X
RESET_EVENT_TIME = _r6_conftest.RESET_EVENT_TIME
H75Stack = _r6_conftest.H75Stack

# --- принятые публичные поверхности (только чтение) ------------------------
import audit_ledger  # noqa: E402
import execution_audit_glue as eag  # noqa: E402
import virtual_execution as ve  # noqa: E402
import virtual_position as vp  # noqa: E402
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical import (  # noqa: E402
    canonical_sha256,
)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.immutability import (  # noqa: E402
    jsonable_copy,
)
from durable_persistence.recovery import RECOVER_EXISTING  # noqa: E402
from durable_persistence.recovery.crosslayer import (  # noqa: E402
    run_crosslayer,
)
from durable_persistence.recovery.replay import run_replay  # noqa: E402
from virtual_execution.composition import (  # noqa: E402
    RecoverySession,
    VpmPositionStateSource,
)
from virtual_execution.identity import record_sha256_of  # noqa: E402
from virtual_position.journal import (  # noqa: E402
    record_identity_payload as pj_record_identity_payload,
)

from stack import make_bar_event, make_reset_event  # noqa: E402


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "h7_6_r7: тесты этапа R7 (N6 CROSS_LAYER_VERIFICATION + N7 FINAL "
        "ACCEPTANCE)")
    config.addinivalue_line(
        "markers",
        "windows_integration: РЕАЛЬНЫЙ Windows API/пути (os.name == "
        "'nt'); исполняется только на Windows (на других хостах — "
        "SKIP с явной причиной REAL_WINDOWS_ONLY)",
    )


# --- формулы ИСТОЧНИКА (перерасчёт мутированных записей; R-04: формулы ----
# --- не меняются — используются публичные композиции принятых слоёв) ------

def recompute_ej_record_sha256(record):
    """record_sha256 EJ-записи по формуле ИСТОЧНИКА
    (virtual_execution.identity.record_sha256_of)."""
    return record_sha256_of(jsonable_copy(dict(record)))


def recompute_pj_record_sha256(record):
    """record_sha256 PJ-записи по формуле ИСТОЧНИКА
    (virtual_position.journal.record_identity_payload)."""
    return canonical_sha256(
        jsonable_copy(pj_record_identity_payload(jsonable_copy(dict(record)))))


def recompute_transition_sha256(pj_payload):
    """transition_sha256 по формуле ИСТОЧНИКА (PositionTransition:
    canonical_sha256(identity-полей БЕЗ transition_sha256 и
    processing_timestamp — V-9=B); проверено на неизменённых записях
    корпуса (совпадение с сохранённым значением)."""
    identity = {key: value for key, value in pj_payload.items()
                if key not in ("transition_sha256",
                               "processing_timestamp")}
    return canonical_sha256(jsonable_copy(identity))


def renumber_and_rehash(records, rehash):
    """Перенумерация record_index 0..n-1 + перерасчёт record_sha256
    (тестовая сборка альтернативной истории; запись — plain dict)."""
    result = []
    for position, record in enumerate(records):
        item = jsonable_copy(dict(record))
        item["record_index"] = position
        item.pop("record_sha256", None)
        item["record_sha256"] = rehash(item)
        result.append(item)
    return result


# --- перестройка AJ РЕАЛЬНОЙ доставкой (glue; никакой ручной сборки ------
# --- chain) ---------------------------------------------------------------

def rebuild_aj_by_real_delivery(run_identity, policy, ej_records):
    """Свежий AuditLedger + РЕАЛЬНЫЙ ExecutionJournal (restore_records —
    публичный контракт C-1; он же валидирует перерасчитанные
    record_sha256 мутированных записей) + публичная доставка glue
    (observe_many → reconcile) — источник РЕАЛЬНЫХ AJ-записей,
    согласованных с изменённым EJ."""
    journal = ve.ExecutionJournal()
    journal.restore_records([jsonable_copy(dict(record))
                             for record in ej_records])
    ledger = audit_ledger.AuditLedger(run_identity=run_identity,
                                      policy=policy)
    coordinator = eag.ExecutionAuditCoordinator(execution_journal=journal,
                                                ledger=ledger)
    result = coordinator.deliver()
    assert result.reconcile_status == "RECONCILED", result.reconcile_status
    return tuple(ledger.journal.all_records())


def make_variant_corpus(base, *, name, pj=None, ej=None, aj=None):
    """Вариант корпуса: трансформированные PJ/EJ/AJ записи границы
    (вся история границы в ОДНОМ поколении, K=1); якоря композиции,
    slot identities и live-водяные знаки наследуются от base."""
    boundary = SimpleNamespace(
        pj=tuple(pj) if pj is not None
        else tuple(base.boundary_records.pj),
        ej=tuple(ej) if ej is not None
        else tuple(base.boundary_records.ej),
        aj=tuple(aj) if aj is not None
        else tuple(base.boundary_records.aj))
    variant = SimpleNamespace(
        name=name,
        run_identity=base.run_identity,
        audit_policy=base.audit_policy,
        position_policy=base.position_policy,
        execution_config=base.execution_config,
        slot_identity=base.slot_identity,
        rid=base.rid,
        phase_a=boundary,
        phase_b_delta=SimpleNamespace(pj=(), ej=(), aj=()),
        boundary_records=boundary,
        all_records=boundary,
        live_confirmed=base.live_confirmed,
        live_applied=base.live_applied,
        live_anchor=base.live_anchor,
        expected_incomplete_fills=getattr(base,
                                          "expected_incomplete_fills", 0),
    )
    variant.slot_identities = dict(base.slot_identities)
    return variant


# --- НОВЫЕ живые корпуса R7 (только публичные API принятых слоёв) ---------

def build_open_reset_corpus():
    """Живой корпус R4-строки: fill applied (позиция OPEN, confirmed
    watermark установлен) → RESET при открытой позиции → observation
    (position_cleared=true) + RESET_CLEARING + reset_cancelled — полный
    RESET-набор (Stage 0 §9 R4)."""
    run_identity = make_run_identity(
        execution_run_id="run_r7_open_reset")
    policy = make_v2_policy()
    stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                     execution_enabled=True)
    result = stack.composition.run(
        [_bar(1, 1), _bar(2, 2)], mode="interleaved")
    assert not result.halted
    result = stack.composition.run([_bar(3, 3)], mode="interleaved")
    assert not result.halted
    reset_event = make_reset_event("r7-open-reset", INSTRUMENT_X, "run_x",
                                   4, RESET_EVENT_TIME, 1)
    result = stack.composition.run([reset_event], mode="interleaved")
    assert not result.halted
    ledger, _ = _deliver(stack, run_identity, policy)
    snapshot = _capture(stack, ledger)
    kinds_pj = [record["kind"] for record in snapshot["pj"]]
    assert "position_reset_observation" in kinds_pj
    cleared = [record["payload"]["position_cleared"]
               for record in snapshot["pj"]
               if record["kind"] == "position_reset_observation"]
    assert cleared == [True], cleared
    return _corpus_from_snapshot(snapshot, run_identity, policy, stack,
                                 name="open_reset")


def build_k1_no_apply_corpus():
    """Живой корпус исхода E1 (Outcome 2 VOIDED): fill_created в EJ;
    vpm.apply НЕ вызывался — ни перехода PJ, ни реестров; подтверждённая
    continuity делает отсутствие кандидатов полным независимым
    доказательством отсутствия (R §6.4; таблица §8.2 fill_created)."""
    run_identity = make_run_identity(
        execution_run_id="run_r7_k1_no_apply")
    policy = make_v2_policy()
    stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                     execution_enabled=True)
    result = stack.composition.run(
        [_bar(1, 1), _bar(2, 2)], mode="interleaved")
    assert not result.halted
    from virtual_execution.pricing import BarEvidence
    rid = stack.primary_rid()
    event = _bar(3, 3)
    evidence = BarEvidence(
        event_id=event.event_id, event_type="BAR_CLOSED",
        instrument_id=event.instrument_id,
        execution_run_id=event.execution_run_id,
        stream_epoch=event.stream_epoch,
        sequence_number=event.sequence_number,
        event_time=event.event_time, source=event.source,
        state_version_after=4, bar=dict(event.payload["bar"]))
    outcome = stack.engine.fill_outstanding_orders(
        rid, evidence, stack.price_provider)[0]
    assert outcome.kind == "APPLY_OBLIGATION"
    # vpm.apply СОЗНАТЕЛЬНО НЕ вызывается — окно E1 (переход PJ и
    # реестры отсутствуют; RecoverySession → Outcome 2 VOIDED)
    ledger, _ = _deliver(stack, run_identity, policy)
    snapshot = _capture(stack, ledger)
    kinds_ej = [record["kind"] for record in snapshot["ej"]]
    assert "fill_created" in kinds_ej
    assert not [record for record in snapshot["pj"]
                if record["kind"] == "transition"]
    return _corpus_from_snapshot(snapshot, run_identity, policy, stack,
                                 name="k1_no_apply",
                                 expected_incomplete_fills=1)


def _bar(seq, minute):
    return make_bar_event(f"r7-b{seq}", INSTRUMENT_X, "run_x", seq,
                          f"2026-12-01T10:{minute:02d}:00Z", 1,
                          {"open": 100.0 + seq, "high": 101.0 + seq,
                           "low": 99.0 + seq, "close": 100.5 + seq,
                           "volume": 10.0 + seq})


def _corpus_from_snapshot(snapshot, run_identity, policy, stack, *,
                          name, expected_incomplete_fills=0):
    corpus = SimpleNamespace(
        name=name,
        run_identity=run_identity,
        audit_policy=policy,
        position_policy=stack.position_policy,
        execution_config=stack.execution_config,
        slot_identity=_stack_slot_identity(stack),
        rid=snapshot["rid"],
        phase_a=SimpleNamespace(
            pj=tuple(snapshot["pj"]),
            ej=tuple(snapshot["ej"]),
            aj=tuple(snapshot["aj"]),
        ),
        phase_b_delta=SimpleNamespace(pj=(), ej=(), aj=()),
        boundary_records=SimpleNamespace(
            pj=tuple(snapshot["pj"]),
            ej=tuple(snapshot["ej"]),
            aj=tuple(snapshot["aj"]),
        ),
        all_records=SimpleNamespace(
            pj=tuple(snapshot["pj"]),
            ej=tuple(snapshot["ej"]),
            aj=tuple(snapshot["aj"]),
        ),
        live_confirmed=snapshot["confirmed"],
        live_applied=snapshot["applied"],
        live_anchor=snapshot["anchor"],
        expected_incomplete_fills=expected_incomplete_fills,
    )
    corpus.slot_identities = {corpus.rid: corpus.slot_identity}
    return corpus


# --- полный конвейер R5 → R6 → R7 ---------------------------------------

def run_r5_r6(make_cycle, corpus, *, single_generation=True,
              extra_delta=None):
    """Хранилище из корпуса → R5 (валидированная граница) → R6 (зелёный
    N5). Возвращает namespace с report/replay/composition/engine/vpm/
    ledger/execution_journal/cycle."""
    cycle = build_confirmed_storage(make_cycle, corpus,
                                    single_generation=single_generation,
                                    extra_delta=extra_delta)
    report = run_r5(cycle)
    composition = build_composition(corpus)
    captured = {"engine": None}
    real_factory = composition.engine_factory

    def factory(journal):
        engine = real_factory(journal)
        captured["engine"] = engine
        return engine

    composition.engine_factory = factory
    replay = run_r6_replay(report, corpus, composition=composition)
    return SimpleNamespace(
        cycle=cycle, report=report, replay=replay,
        composition=composition, engine=captured["engine"],
        vpm=composition.vpm, ledger=composition.ledger,
        execution_journal=composition.execution_journal)


def run_r7(pipeline, *, opener=None, opener_counter=None):
    """R7 над результатом R5/R6 (владельческая фабрика сессии —
    прецедент composition.open_recovery_session; RecoverySession КАК
    ЕСТЬ). opener_counter — список-счётчик открытий сессии (тестовая
    инструментация; вызов реального протокола не подменяется)."""
    if opener is None:
        def opener():
            if opener_counter is not None:
                opener_counter.append(1)
            return RecoverySession(
                engine=pipeline.engine,
                position_manager=pipeline.vpm,
                session_registry=SimpleNamespace(
                    _recovery_session_open=False))
    return run_crosslayer(
        pipeline.report, pipeline.replay,
        engine=pipeline.engine, vpm=pipeline.vpm,
        ledger=pipeline.ledger,
        execution_journal=pipeline.execution_journal,
        recovery_session_opener=opener)


def make_failing_session_opener(error, counter):
    """Тестовый double владельческой фабрики: сессия-объект, чей run()
    выбрасывает переданную ошибку закрытой модели (инъекция отказа
    сессии; RecoverySession-протокол не подменяется — отказ
    симулируется НА границе владельческой фабрики)."""
    class _FailingSession:
        def run(self):
            raise error

    def opener():
        counter.append(1)
        return _FailingSession()
    return opener


# --- трансформации корпусов для N6-негативов (ТОЛЬКО тестовый код; -------
# --- формулы ИСТОЧНИКА; AJ — реальная доставка glue) ---------------------

_D = "ab" * 32        # детерминированная hex64-подмена идентификатора
_E = "cd" * 32        # вторая детерминированная hex64-подмена


def _plain(records):
    return [jsonable_copy(dict(record)) for record in records]


def variant_orphan_ej(corpus):
    """orphan EJ (таблица §8.2 fill_applied): transition_binding EJ
    fill_applied указывает на transition_sha256, которого нет в
    подтверждённой PJ-истории (EJ transform; AJ перестроен реальной
    доставкой) — EJ fill_applied без identity-равного PJ-перехода:
    восстановление позиции «как применённой» по одному EJ запрещено."""
    ej = _plain(corpus.boundary_records.ej)
    mutated = False
    for record in ej:
        if record["kind"] != "fill_applied":
            continue
        payload = dict(record["payload"])
        binding = dict(payload["transition_binding"])
        binding["transition_sha256"] = _D
        payload["transition_binding"] = binding
        record["payload"] = payload
        record["record_sha256"] = recompute_ej_record_sha256(record)
        mutated = True
    assert mutated
    ej = renumber_and_rehash(ej, recompute_ej_record_sha256)
    aj = rebuild_aj_by_real_delivery(corpus.run_identity,
                                     corpus.audit_policy, ej)
    return make_variant_corpus(corpus, name="orphan_ej", ej=ej, aj=aj)


def variant_wrong_identifier(corpus):
    """неверный идентификатор (§8.1): decision_sha256 PJ-перехода
    заменён (transition_sha256 пересчитан; EJ binding синхронизирован с
    новым transition_sha256 — полная binding-сверка в направлении
    EJ→PJ проходит), поэтому отказ — ТОЛЬКО отсутствие order_created по
    (rid, stream_epoch, decision_sha256) в направлении PJ→EJ."""
    pj = _plain(corpus.boundary_records.pj)
    new_t_sha = None
    for record in pj:
        if record["kind"] != "transition":
            continue
        payload = dict(record["payload"])
        if payload.get("transition_kind") in ("OPENED", "CLOSED"):
            payload["decision_sha256"] = _D
            payload["transition_sha256"] = \
                recompute_transition_sha256(payload)
            new_t_sha = payload["transition_sha256"]
            record["payload"] = payload
            record["record_sha256"] = recompute_pj_record_sha256(record)
    assert new_t_sha is not None
    ej = _plain(corpus.boundary_records.ej)
    for record in ej:
        if record["kind"] != "fill_applied":
            continue
        payload = dict(record["payload"])
        binding = dict(payload["transition_binding"])
        binding["transition_sha256"] = new_t_sha
        payload["transition_binding"] = binding
        record["payload"] = payload
        record["record_sha256"] = recompute_ej_record_sha256(record)
    ej = renumber_and_rehash(ej, recompute_ej_record_sha256)
    aj = rebuild_aj_by_real_delivery(corpus.run_identity,
                                     corpus.audit_policy, ej)
    return make_variant_corpus(corpus, name="wrong_identifier",
                               pj=pj, ej=ej, aj=aj)


def variant_orphan_pj(corpus):
    """orphan PJ (таблица §8.1 OPENED/CLOSED): из EJ удалены
    fill_created и fill_applied (перенумерация+перехеш по формуле
    ИСТОЧНИКА; AJ перестроен реальной доставкой) — PJ-переход без
    обязательных EJ-свидетельств; никакой синтез."""
    ej = [record for record in _plain(corpus.boundary_records.ej)
          if record["kind"] not in ("fill_created", "fill_applied")]
    assert any(record["kind"] == "order_created" for record in ej)
    ej = renumber_and_rehash(ej, recompute_ej_record_sha256)
    aj = rebuild_aj_by_real_delivery(corpus.run_identity,
                                     corpus.audit_policy, ej)
    return make_variant_corpus(corpus, name="orphan_pj", ej=ej, aj=aj)


def variant_conflicting_pair(corpus):
    """противоречивая пара (§8.1/§8.2): stream_epoch в
    transition_binding EJ fill_applied заменён — binding не
    identity-равен PJ-переходу в обе стороны."""
    ej = _plain(corpus.boundary_records.ej)
    mutated = False
    for record in ej:
        if record["kind"] != "fill_applied":
            continue
        payload = dict(record["payload"])
        binding = dict(payload["transition_binding"])
        binding["stream_epoch"] = (binding["stream_epoch"] or 1) + 1
        payload["transition_binding"] = binding
        record["payload"] = payload
        record["record_sha256"] = recompute_ej_record_sha256(record)
        mutated = True
    assert mutated
    ej = renumber_and_rehash(ej, recompute_ej_record_sha256)
    aj = rebuild_aj_by_real_delivery(corpus.run_identity,
                                     corpus.audit_policy, ej)
    return make_variant_corpus(corpus, name="conflicting_pair",
                               ej=ej, aj=aj)


def variant_duplicate_applied(corpus):
    """дубликат (§8.2; Stage 0 §12 п.2): вторая копия fill_applied
    (перенумерация+перехеш; AJ перестроен) — РОВНО один fill_applied
    на филл нарушен."""
    import copy as _copy
    ej = _plain(corpus.boundary_records.ej)
    position = next(index for index, record in enumerate(ej)
                    if record["kind"] == "fill_applied")
    ej.insert(position + 1, _copy.deepcopy(ej[position]))
    ej = renumber_and_rehash(ej, recompute_ej_record_sha256)
    aj = rebuild_aj_by_real_delivery(corpus.run_identity,
                                     corpus.audit_policy, ej)
    return make_variant_corpus(corpus, name="duplicate_applied",
                               ej=ej, aj=aj)


def variant_unprovable_link(corpus):
    """недоказуемая связь (§8.1: identity-якоря): event_id PJ-перехода
    заменён (transition_sha256 пересчитан; EJ binding синхронизирован —
    EJ→PJ сверпается), order_created находится по (rid, epoch, decision),
    но якорная сверка order_created ↔ PJ transition не сходится:
    недоказуемое соответствие; никаких эвристик."""
    pj = _plain(corpus.boundary_records.pj)
    new_t_sha = None
    for record in pj:
        if record["kind"] != "transition":
            continue
        payload = dict(record["payload"])
        if payload.get("transition_kind") in ("OPENED", "CLOSED"):
            payload["event_id"] = "r7-anchor-mismatch-event"
            payload["transition_sha256"] = \
                recompute_transition_sha256(payload)
            new_t_sha = payload["transition_sha256"]
            record["payload"] = payload
            record["record_sha256"] = recompute_pj_record_sha256(record)
    assert new_t_sha is not None
    ej = _plain(corpus.boundary_records.ej)
    for record in ej:
        if record["kind"] != "fill_applied":
            continue
        payload = dict(record["payload"])
        binding = dict(payload["transition_binding"])
        binding["transition_sha256"] = new_t_sha
        payload["transition_binding"] = binding
        record["payload"] = payload
        record["record_sha256"] = recompute_ej_record_sha256(record)
    ej = renumber_and_rehash(ej, recompute_ej_record_sha256)
    aj = rebuild_aj_by_real_delivery(corpus.run_identity,
                                     corpus.audit_policy, ej)
    return make_variant_corpus(corpus, name="unprovable_link",
                               pj=pj, ej=ej, aj=aj)


def variant_invalid_sequence(corpus):
    """недопустимая последовательность (закрытый автомат ED-3):
    fill_applied переставлен РАНЬШЕ fill_created (перенумерация+перехеш;
    AJ перестроен). engine.recover() (R6-6) отказывает раньше — каскад
    fail-closed задокументирован тестом."""
    import copy as _copy
    ej = _plain(corpus.boundary_records.ej)
    applied_index = next(index for index, record in enumerate(ej)
                         if record["kind"] == "fill_applied")
    created_index = next(index for index, record in enumerate(ej)
                         if record["kind"] == "fill_created")
    assert created_index < applied_index
    ej[created_index], ej[applied_index] = \
        ej[applied_index], ej[created_index]
    ej = renumber_and_rehash(ej, recompute_ej_record_sha256)
    aj = rebuild_aj_by_real_delivery(corpus.run_identity,
                                     corpus.audit_policy, ej)
    return make_variant_corpus(corpus, name="invalid_sequence",
                               ej=ej, aj=aj)


def variant_kind_violation(corpus):
    """fill_applied, ссылающийся на переход kind=RESET_CLEARING
    (§8.2: kind ∈ {OPENED, CLOSED} — FACT engine.py:2160-2167):
    transition_binding EJ fill_applied переводится на transition_sha256
    РЕАЛЬНОГО RESET_CLEARING-перехода корпуса открытого RESET (оба
    перехода PJ валидны и реплеируются; нарушение — ТОЛЬКО в паре
    EJ→PJ); AJ перестроен."""
    clearing_sha = None
    for record in corpus.boundary_records.pj:
        if record["kind"] == "transition" and \
                record["payload"].get("transition_kind") == \
                "RESET_CLEARING":
            clearing_sha = record["payload"]["transition_sha256"]
    assert clearing_sha is not None
    ej = _plain(corpus.boundary_records.ej)
    mutated = False
    for record in ej:
        if record["kind"] != "fill_applied":
            continue
        payload = dict(record["payload"])
        binding = dict(payload["transition_binding"])
        binding["transition_sha256"] = clearing_sha
        payload["transition_binding"] = binding
        record["payload"] = payload
        record["record_sha256"] = recompute_ej_record_sha256(record)
        mutated = True
    assert mutated
    ej = renumber_and_rehash(ej, recompute_ej_record_sha256)
    aj = rebuild_aj_by_real_delivery(corpus.run_identity,
                                     corpus.audit_policy, ej)
    return make_variant_corpus(corpus, name="kind_violation",
                               ej=ej, aj=aj)


def variant_ej_reset_cancelled_removed(corpus):
    """Строка R1 (легальная): reset_cancelled удалён из EJ —
    observation (position_cleared=false) без RESET_CLEARING и без
    reset_cancelled (Stage 0 §9 R1: РОВНО наблюдение)."""
    ej = [record for record in _plain(corpus.boundary_records.ej)
          if record["kind"] != "reset_cancelled"]
    ej = renumber_and_rehash(ej, recompute_ej_record_sha256)
    aj = rebuild_aj_by_real_delivery(corpus.run_identity,
                                     corpus.audit_policy, ej)
    return make_variant_corpus(corpus, name="r1_legal", ej=ej, aj=aj)


def variant_pj_clearing_removed(corpus):
    """Строки R1/R3-нелегальные: RESET_CLEARING удалён из PJ при
    observation position_cleared=true (перенумерация+перехеш PJ; AJ не
    затронут — PJ не доставляется в ledger)."""
    pj = []
    removed = False
    for record in _plain(corpus.boundary_records.pj):
        if record["kind"] == "transition" and \
                record["payload"].get("transition_kind") == \
                "RESET_CLEARING":
            removed = True
            continue
        pj.append(record)
    assert removed
    pj = renumber_and_rehash(pj, recompute_pj_record_sha256)
    return make_variant_corpus(corpus, name="clearing_removed", pj=pj)


def variant_open_reset_without_summary(corpus):
    """Строка R1-нелегальная (полная форма): у корпуса открытого RESET
    удалены И RESET_CLEARING (PJ), И reset_cancelled (EJ) —
    observation position_cleared=true без перехода (fabricate
    ЗАПРЕЩЁН, Stage 0 §9 R1)."""
    corpus = variant_pj_clearing_removed(corpus)
    ej = [record for record in _plain(corpus.boundary_records.ej)
          if record["kind"] != "reset_cancelled"]
    ej = renumber_and_rehash(ej, recompute_ej_record_sha256)
    aj = rebuild_aj_by_real_delivery(corpus.run_identity,
                                     corpus.audit_policy, ej)
    return make_variant_corpus(corpus, name="r1_illegal", ej=ej, aj=aj)


def variant_ej_reset_cancelled_removed_open(corpus):
    """Строка R2: reset_cancelled удалён из EJ при полном PJ-наборе
    (observation position_cleared=true + RESET_CLEARING) — дефект/
    подмена (Stage 0 §9 R2; сценарий 13-г)."""
    ej = [record for record in _plain(corpus.boundary_records.ej)
          if record["kind"] != "reset_cancelled"]
    ej = renumber_and_rehash(ej, recompute_ej_record_sha256)
    aj = rebuild_aj_by_real_delivery(corpus.run_identity,
                                     corpus.audit_policy, ej)
    return make_variant_corpus(corpus, name="r2", ej=ej, aj=aj)


def variant_pj_observation_removed(corpus):
    """Строка R5 (непоказуемая комбинация): position_reset_observation
    удалена из PJ при сохранении RESET_CLEARING и reset_cancelled —
    наблюдение-якорь эпохи отсутствует (Stage 0 §9; таблица §8.2
    reset_cancelled)."""
    pj = [record for record in _plain(corpus.boundary_records.pj)
          if record["kind"] != "position_reset_observation"]
    pj = renumber_and_rehash(pj, recompute_pj_record_sha256)
    return make_variant_corpus(corpus, name="r5_unprovable", pj=pj)


def variant_pj_second_observation(corpus, *, epoch, anchor, name):
    """Строки R6/R7: в PJ добавлена вторая position_reset_observation
    (перенумерация+перехеш PJ) — adjacency/конфликт якорей/no-op."""
    import copy as _copy
    pj = _plain(corpus.boundary_records.pj)
    base_obs = next(record for record in pj
                    if record["kind"] == "position_reset_observation")
    second = _copy.deepcopy(base_obs)
    second["payload"] = dict(base_obs["payload"])
    second["payload"]["stream_epoch_after"] = epoch
    second["payload"]["state_version_after"] = anchor
    pj.append(second)
    pj = renumber_and_rehash(pj, recompute_pj_record_sha256)
    return make_variant_corpus(corpus, name=name, pj=pj)


def variant_append_execution_blocked(corpus, *, name):
    """Таблица §8.2 execution_blocked: в EJ добавлена самосогласованная
    execution_blocked-запись (E4-классификация); AJ перестроен.
    Согласованность определяется наличием PJ reset-window записи."""
    ej = _plain(corpus.boundary_records.ej)
    fill_sha = None
    order_sha = None
    for record in ej:
        if record["kind"] == "fill_created":
            fill = record["payload"]["fill"]
            fill_sha = fill["fill_sha256"]
            order_sha = fill["order_sha256"]
    assert fill_sha is not None
    record = {
        "record_index": len(ej),
        "kind": "execution_blocked",
        "source": "EXECUTION",
        "runtime_instance_id": corpus.rid,
        "event_time": None,
        "payload": {
            "reason": "RESET_APPEND_BEFORE_STATE_WINDOW",
            "classification": "E4",
            "fill_sha256": fill_sha,
            "order_sha256": order_sha,
            "detail": {"note": "R7 harness variant (синтетический "
                               "тестовый корпус)"},
        },
        "processing_timestamp": None,
    }
    record["record_sha256"] = recompute_ej_record_sha256(record)
    ej.append(record)
    aj = rebuild_aj_by_real_delivery(corpus.run_identity,
                                     corpus.audit_policy, ej)
    return make_variant_corpus(corpus, name=name, ej=ej, aj=aj)


def variant_aj_broken_chain(corpus):
    """F: разрыв chain AJ — prev_audit_sha256 одной записи заменён
    (record_sha256 журнальной записи пересчитан; audit_sha256 цепочки
    становится stale) — ledger.recover() отказывает (H76-C-7)."""
    from audit_ledger.journal import journal_record_identity_payload
    aj = _plain(corpus.boundary_records.aj)
    assert len(aj) >= 2
    record = dict(aj[1])
    payload = dict(record["payload"])
    payload["prev_audit_sha256"] = _E
    record["payload"] = payload
    record["record_sha256"] = canonical_sha256(
        jsonable_copy(journal_record_identity_payload(record)))
    aj[1] = record
    return make_variant_corpus(corpus, name="aj_broken_chain", aj=aj)


def variant_aj_truncated(corpus):
    """F: AJ без ПОСЛЕДНЕЙ chain-записи (легальная догонка re-delivery):
    restore+recover зелёные; deliver() доставляет недостающее через
    публичный glue-протокол (документ 5 §7 п.4 — догонка НЕ
    реконструкция); AJ не rebuilt никаким приватным путём."""
    aj = _plain(corpus.boundary_records.aj)[:-1]
    assert aj
    return make_variant_corpus(corpus, name="aj_truncated", aj=aj)


def variant_aj_extra_record(corpus):
    """F/G: лишняя EXECUTION-запись в AJ (chain построен реальной
    доставкой по EJ+дубль-запись с иным record_index) — AJ отражает
    больше, чем источник EJ → reconcile != RECONCILED → BLOCKED."""
    import copy as _copy
    ej = _plain(corpus.boundary_records.ej)
    extra = _copy.deepcopy(ej[-1])
    extra["record_index"] = len(ej)
    extra.pop("record_sha256", None)
    extra["record_sha256"] = recompute_ej_record_sha256(extra)
    extended = list(ej) + [extra]
    aj = rebuild_aj_by_real_delivery(corpus.run_identity,
                                     corpus.audit_policy, extended)
    return make_variant_corpus(corpus, name="aj_extra_record",
                               ej=ej, aj=aj)


def variant_aj_duplicate_audit_operation(corpus):
    """F (дедупликация AJ): дубль EXECUTION chain-записи (тот же
    source record_sha256; audit-протокол пересобран конструктором
    AuditRecord) — повтор операции отклоняется дедуп-реестром H7.4."""
    from audit_ledger.journal import journal_record_identity_payload
    aj = _plain(corpus.boundary_records.aj)
    duplicate_source = None
    for record in aj:
        if record["payload"].get("layer") == "EXECUTION":
            duplicate_source = record
            break
    assert duplicate_source is not None
    import copy as _copy
    tail = _copy.deepcopy(duplicate_source)
    payload = dict(tail["payload"])
    payload["audit_index"] = len(aj)
    payload["prev_audit_sha256"] = aj[-1]["payload"]["audit_sha256"]
    audit_record = audit_ledger.AuditRecord(
        audit_index=payload["audit_index"],
        layer=payload["layer"],
        record_kind=payload["record_kind"],
        record_sha256=payload["record_sha256"],
        decision_sha256=payload["decision_sha256"],
        runtime_instance_id=payload["runtime_instance_id"],
        event_id=payload["event_id"],
        stream_epoch=payload["stream_epoch"],
        payload=payload["payload"],
        run_identity=payload["run_identity"],
        event_time=payload["event_time"],
        processing_timestamp=payload.get("processing_timestamp"),
        prev_audit_sha256=payload["prev_audit_sha256"],
    )
    tail["payload"] = audit_record.as_dict()
    tail["record_index"] = len(aj)
    tail["record_sha256"] = canonical_sha256(
        jsonable_copy(journal_record_identity_payload(tail)))
    aj = aj + [tail]
    return make_variant_corpus(corpus, name="aj_dup", aj=aj)


# --- fixtures -------------------------------------------------------------

@pytest.fixture(scope="session")
def corpus_main():
    return build_main_corpus()


@pytest.fixture(scope="session")
def corpus_reset():
    return build_reset_corpus()


@pytest.fixture(scope="session")
def corpus_k1():
    return build_k1_corpus()


@pytest.fixture(scope="session")
def corpus_open_reset():
    return build_open_reset_corpus()


@pytest.fixture(scope="session")
def corpus_k1_no_apply():
    return build_k1_no_apply_corpus()


@pytest.fixture()
def fake_api():
    return FakeWindowsApi()


@pytest.fixture()
def storage_scope(tmp_path, monkeypatch):
    """Изолированная область хранилища одного теста (прецедент
    R3/R4/R5/R6; H76-TEST-HARNESS-CORRECTION-01)."""
    monkeypatch.chdir(tmp_path)
    if os.name == "nt":
        _r5_conftest._require_windows_tmp_on_c_drive(tmp_path)
    counter = {"next": 0}

    def _make_root(name="r7-storage"):
        counter["next"] += 1
        return _r5_conftest._isolated_storage_root(tmp_path, name,
                                                   counter["next"])

    return _make_root


@pytest.fixture()
def make_storage(storage_scope, fake_api):
    from durable_persistence.storage.initialize import INITIALIZE_NEW
    from durable_persistence.storage.initialize import init_storage

    def _make(name="r7-storage"):
        directory = storage_scope(name)
        return init_storage(directory, mode=INITIALIZE_NEW, api=fake_api)

    return _make


@pytest.fixture()
def make_cycle(make_storage, fake_api):
    """Фабрика полного цикла (прецедент conftest R5/R6): хранилище +
    три журнала-double + JournalSources + store'ы + координатор."""
    from durable_persistence.flush import (
        AckStore, FlushCoordinator, JournalSources, MetadataStore,
        SegmentStore)

    def _make(name="r7-storage"):
        root = make_storage(name)
        journals = {key: _r5_conftest.SimpleJournal(key)
                    for key in ("pj", "ej", "aj")}
        sources = JournalSources(
            pj=journals["pj"], ej=journals["ej"], aj=journals["aj"])
        cycle = SimpleNamespace()
        cycle.root = root
        cycle.root_path = root.path
        cycle.api = fake_api
        cycle.journals = journals
        cycle.sources = sources
        cycle.segment_store = SegmentStore(root, api=fake_api)
        cycle.metadata_store = MetadataStore(root, api=fake_api)
        cycle.ack_store = AckStore(root, api=fake_api)
        cycle.coordinator = FlushCoordinator(
            root,
            segment_store=cycle.segment_store,
            metadata_store=cycle.metadata_store,
            ack_store=cycle.ack_store,
            journal_sources=sources,
        )
        cycle.last_confirmed = {"pj": -1, "ej": -1, "aj": -1}
        cycle.generations = 0
        return cycle

    return _make


@pytest.fixture()
def pipeline_factory(make_cycle):
    """R5→R6 конвейер над корпусом (детерминированный)."""
    def _make(corpus, **kwargs):
        return run_r5_r6(make_cycle, corpus, **kwargs)
    return _make


@pytest.fixture()
def r7_runner():
    """R7-прогон (владельческая фабрика сессии по умолчанию)."""
    def _run(pipeline, **kwargs):
        return run_r7(pipeline, **kwargs)
    return _run


@pytest.fixture()
def r7_helpers():
    """Хелперы harness R7 (только тестовый код): tree-снапшоты,
    формулы-пересчёты ИСТОЧНИКА, трансформации корпусов для N6-
    негативов, R5→R6→R7-конвейер, инъекция отказа сессии."""
    return SimpleNamespace(
        tree_snapshot=tree_snapshot,
        read_raw=read_raw,
        write_raw=write_raw,
        drop_final_newline=_r5_conftest.drop_final_newline,
        build_confirmed_storage=build_confirmed_storage,
        run_r5=run_r5,
        build_composition=build_composition,
        run_r6_replay=run_r6_replay,
        run_r5_r6=run_r5_r6,
        run_r7=run_r7,
        make_failing_session_opener=make_failing_session_opener,
        make_variant_corpus=make_variant_corpus,
        rebuild_aj_by_real_delivery=rebuild_aj_by_real_delivery,
        recompute_ej_record_sha256=recompute_ej_record_sha256,
        recompute_pj_record_sha256=recompute_pj_record_sha256,
        recompute_transition_sha256=recompute_transition_sha256,
        renumber_and_rehash=renumber_and_rehash,
        jsonable_copy=jsonable_copy,
        canonical_sha256=canonical_sha256,
        SimpleJournal=_r5_conftest.SimpleJournal,
        JOURNAL_DIRNAME_BY_KEY=_r5_conftest.JOURNAL_DIRNAME_BY_KEY,
        compute_segment_digest=_r6_conftest.compute_segment_digest,
        stamp_document=_r6_conftest.stamp_document,
        canonical_bytes=_r6_conftest.canonical_bytes,
        parse_canonical_bytes=_r6_conftest.parse_canonical_bytes,
        variant_orphan_ej=variant_orphan_ej,
        variant_orphan_pj=variant_orphan_pj,
        variant_conflicting_pair=variant_conflicting_pair,
        variant_duplicate_applied=variant_duplicate_applied,
        variant_wrong_identifier=variant_wrong_identifier,
        variant_unprovable_link=variant_unprovable_link,
        variant_invalid_sequence=variant_invalid_sequence,
        variant_kind_violation=variant_kind_violation,
        variant_ej_reset_cancelled_removed=variant_ej_reset_cancelled_removed,
        variant_pj_clearing_removed=variant_pj_clearing_removed,
        variant_open_reset_without_summary=variant_open_reset_without_summary,
        variant_ej_reset_cancelled_removed_open=
            variant_ej_reset_cancelled_removed_open,
        variant_pj_observation_removed=variant_pj_observation_removed,
        variant_pj_second_observation=variant_pj_second_observation,
        variant_append_execution_blocked=variant_append_execution_blocked,
        variant_aj_broken_chain=variant_aj_broken_chain,
        variant_aj_truncated=variant_aj_truncated,
        variant_aj_extra_record=variant_aj_extra_record,
        variant_aj_duplicate_audit_operation=
            variant_aj_duplicate_audit_operation,
    )
