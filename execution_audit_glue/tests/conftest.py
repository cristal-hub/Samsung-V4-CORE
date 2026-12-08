# execution_audit_glue/tests/conftest.py
# SAMSUNG V4 — H7.4/H7.5 INTEGRATION — STAGE 3 — тестовый bootstrap и
# фикстуры glue-тестов (прецедент conftest принятых пакетов:
# virtual_execution/tests/conftest.py, audit_ledger/tests/conftest.py).
#
# IMPLEMENTATION V1 / READ ONLY / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# РОЛЬ: детерминированный bootstrap sys.path (корень репозитория ->
# H7.4/H7.5 и принятые слои; интегрированная база H.2 -> validators;
# поставка H.3 -> strategy_runtime/runtime_test_blocks; каталог тестов
# H7.5 -> пакет stack — СУЩЕСТВУЮЩИЙ тестовый механизм H7.5,
# используется КАК ЕСТЬ, только чтение).
#
# ИСТОЧНИК ЗАПИСЕЙ: РЕАЛЬНЫЕ verbatim-записи ExecutionJournal из
# реальных прогонов движка H7.5 (публичные API; composition.run /
# engine через H75Stack — задокументированный тестовый механизм
# H7.5). Никаких синтетических записей, имитирующих реальные журналы
# (ТЗ Stage 3 §4). Негативные тесты получают дефектные объекты
# ТОЛЬКО через контролируемые копии (изменение копии записи /
# документированный механизм реинъекции journal._records — прецедент
# virtual_execution/tests/test_recovery.py:141 _reinject_engine) и не
# подменяют реальные успешные сценарии.
#
# Только stdlib; никаких сетевых/файловых операций вне репозитория;
# окружение не читается; никакой случайности и системного времени.

from __future__ import annotations

import copy
import os
import sys

import pytest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_GLUE_ROOT = os.path.dirname(_THIS_DIR)               # execution_audit_glue/
_REPO_ROOT = os.path.dirname(_GLUE_ROOT)              # корень репозитория

_H2_ROOT = os.path.join(_REPO_ROOT,
                        "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED")
_H3_ROOT = os.path.join(_REPO_ROOT, "Samsung_V4_STAGE_H3",
                        "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME")
_VE_TESTS_DIR = os.path.join(_REPO_ROOT, "virtual_execution", "tests")

# --- fail-closed: наличие принятых поставок (прецедент conftest H7.5)
if not os.path.isfile(os.path.join(_H2_ROOT, "strategy_definitions",
                                   "model.py")):
    raise pytest.UsageError(
        "STAGE 3 GLUE TESTS: не найдена интегрированная база H.2 "
        f"({_H2_ROOT}) — тесты запускаются ТОЛЬКО из корня репозитория "
        "Samsung-V4-CORE.")
if not os.path.isfile(os.path.join(_H3_ROOT, "strategy_runtime",
                                   "__init__.py")) or not os.path.isfile(
        os.path.join(_H3_ROOT, "runtime_test_blocks", "__init__.py")):
    raise pytest.UsageError(
        "STAGE 3 GLUE TESTS: не найдена поставка H.3 "
        f"({_H3_ROOT}) — тесты запускаются ТОЛЬКО из корня репозитория "
        "Samsung-V4-CORE.")

for _path in (_REPO_ROOT, _H2_ROOT, _H3_ROOT, _VE_TESTS_DIR, _THIS_DIR):
    if os.path.isdir(_path) and _path not in sys.path:
        sys.path.insert(0, _path)

# Принятые пакеты (публичные API; порядок import — прецедент
# audit_ledger -> bootstrap H.2 -> остальные слои)
import audit_ledger  # noqa: F401,E402
import virtual_execution as ve  # noqa: E402
from audit_ledger import dictionaries as al_dicts  # noqa: E402
from validators.immutability import jsonable_copy  # noqa: E402

import risk_gate as rg  # noqa: E402
from virtual_execution.composition import (  # noqa: E402
    gather_joint_fill_evidence,
)
from virtual_execution.journal import ExecutionJournal  # noqa: E402
from virtual_execution.validation import reconstruct_signal  # noqa: E402
from virtual_execution.pricing import BarEvidence  # noqa: E402

from stack import H75Stack, INSTRUMENT_X, make_bar_event, \
    make_reset_event  # noqa: E402  (существующий тестовый механизм H7.5)

import execution_audit_glue as eag  # noqa: E402


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "stage3_glue: внешние glue-тесты Stage 3 (NOT_A_PROFITABLE_"
        "STRATEGY; READ ONLY; VIRTUAL EXECUTION ONLY)")


# --- константы RunIdentity (форма AL-1; детерминированные значения ---
# --- фикстурной формы PHASE 1.3 §10 — прецедент conftest H7.4) -------

RUN_ID = "run_stage3_glue"
GLUE_RID_X = "rti_h75_r3g_x"


def make_run_identity(*, execution_run_id: str = RUN_ID):
    """RunIdentity полного состава AL-1 (детерминированные hex64-
    константы фикстурной формы; валидируется конструктором H7.4)."""
    return audit_ledger.RunIdentity(
        execution_run_id=execution_run_id,
        strategy_id="stage3_glue_strategy",
        strategy_version="1.0.0",
        definition_sha256="a" * 64,
        profile_id="stage3_glue_profile",
        profile_version="1.0.0",
        profile_hash="b" * 64,
        config_hash="c" * 64,
        passport_sha256="d" * 64,
        block_catalog_sha256="e" * 64,
        assembler_version="1.0.0",
        data_source_id="stage3_glue_dataset_v1",
    )


@pytest.fixture()
def run_identity():
    return make_run_identity()


@pytest.fixture()
def v2_policy():
    """Политика v2 (OI-4; Stage 2): РОВНО ap_v2_execution +
    V2_ENABLED_LAYERS через публичный конструктор."""
    return audit_ledger.AuditOperationPolicy(
        audit_policy_version=eag.V2_POLICY_LABEL,
        enabled_layers=al_dicts.V2_ENABLED_LAYERS)


@pytest.fixture()
def v2_ledger(run_identity, v2_policy):
    """Заранее созданный AuditLedger H7.4 под политикой v2 (RECOVERED_
    EMPTY — готов к операциям записи; glue Ledger НЕ создаёт)."""
    return audit_ledger.AuditLedger(run_identity=run_identity,
                                    policy=v2_policy)


# --- контролируемый provider-дабл (прецедент _RaisingPriceProvider ----
# --- Stage 1; форсирует РЕАЛЬНУЮ ветку ED-8/U-5 движка H7.5; записи ---
# --- создаёт сам движок) ----------------------------------------------

class _RaisingPriceProvider:
    def price_for(self, *, order, bar_evidence):
        raise RuntimeError("controlled provider failure (stage3 glue)")


# --- корпус реальных прогонов H7.5 (единственный источник verbatim) ----

def _bar(event_id, seq, minute, *, run_id="run_x", open_=None):
    value = open_ if open_ is not None else 100.0 + seq
    return make_bar_event(event_id, INSTRUMENT_X, run_id, seq,
                          f"2026-12-01T10:{minute:02d}:00Z", 1,
                          {"open": value, "high": value + 1.0,
                           "low": value - 1.0, "close": value + 0.5,
                           "volume": 10.0 + seq})


def _corpus():
    """Детерминированный корпус (прецедент Stage 1 / test_engine_
    integration): b0 NO_SIGNAL, b1 ENTRY, b2 fill-before-advance,
    b3 ENTRY@OPEN → order_not_created (стандарт), b4-хвост."""
    return [_bar("s3-b0", 1, 1), _bar("s3-b1", 2, 2), _bar("s3-b2", 3, 3),
            _bar("s3-b3", 4, 4), _bar("s3-b4", 5, 5)]


def _evidence_for(event, state_version_after):
    return BarEvidence(
        event_id=event.event_id, event_type="BAR_CLOSED",
        instrument_id=event.instrument_id,
        execution_run_id=event.execution_run_id,
        stream_epoch=event.stream_epoch,
        sequence_number=event.sequence_number,
        event_time=event.event_time, source=event.source,
        state_version_after=state_version_after,
        bar=dict(event.payload["bar"]))


@pytest.fixture(scope="session")
def h75_corpus():
    """РЕАЛЬНЫЕ verbatim-записи ExecutionJournal всех 11 kind и
    РЕАЛЬНЫЕ журналы реальных прогонов H7.5 (механизм фикстуры —
    РОВНО принятый механизм Stage 1 test_group_j_execution_schema:
    реальные прогоны через публичные API; H7.5 не изменяется).
    Собирается ОДИН раз на pytest-сессию (детерминированные сценарии).

    Сценарии:
      1. entry + отказ b3 → order_created, fill_created, fill_applied,
         order_not_created (стандартный вариант);
      2. RESET → order_cancelled(RESET), reset_cancelled;
      3. K1-gap + Outcome 2 → fill_voided;
      4. отказ provider'а (ED-8/U-5) → execution_evaluation_error,
         execution_blocked;
      5. recovery_ack: реинъекция РЕАЛЬНЫХ записей СОБСТВЕННОГО журнала
         (документированный тест-механизм H7.5 _reinject_engine) +
         публичный recover();
      6. risk-фаза (публичный record_risk_phase_view_failure) →
         order_not_created (risk-вариант; попадает в journal стека 1);
      7. ED-4 conflicting request (настоящий свежий RiskGate) →
         execution_protocol_violation (journal стека 1)."""
    records_by_kind: dict = {}
    journals: dict = {}

    # 1. entry-стек (после сценариев 6-7 несёт 5 distinct kind)
    stack_entry = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                           execution_enabled=True)
    result = stack_entry.composition.run(_corpus(), mode="interleaved")
    assert not result.halted
    assert result.orders_created == 1 and result.fills_applied == 1
    for record in stack_entry.engine.journal.all_records():
        records_by_kind.setdefault(record["kind"], record)
    journals["entry"] = stack_entry.engine.journal

    # 2. RESET-протокол
    stack_reset = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                           execution_enabled=True)
    rid_reset = stack_reset.primary_rid()
    stack_reset.composition.run([_bar("r3-b0", 1, 1), _bar("r3-b1", 2, 2)],
                                mode="interleaved")
    reset_event = make_reset_event("r3-reset", INSTRUMENT_X, "run_x", 3,
                                   "2026-12-01T10:03:00Z", stream_epoch=1)
    reset_result = stack_reset.composition.run([reset_event],
                                               mode="interleaved")
    assert reset_result.resets == (rid_reset,)
    for record in stack_reset.engine.journal.all_records():
        records_by_kind.setdefault(record["kind"], record)
    journals["reset"] = stack_reset.engine.journal

    # 3. K1-gap (fill_created без apply) → fill_voided (Outcome 2)
    stack_void = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                          execution_enabled=True)
    rid_void = stack_void.primary_rid()
    stack_void.composition.run([_bar("r4-b0", 1, 1), _bar("r4-b1", 2, 2)],
                               mode="interleaved")
    apply_outcome = stack_void.engine.fill_outstanding_orders(
        rid_void, _evidence_for(_bar("r4-b2", 3, 3), 4),
        stack_void.price_provider)[0]
    assert apply_outcome.kind == "APPLY_OBLIGATION"
    fill = stack_void.engine.incomplete_fills()[0]
    joint = {fill.fill_sha256: gather_joint_fill_evidence(stack_void.vpm,
                                                          fill)}
    voided = stack_void.engine.resolve_incomplete_fill(
        fill.fill_sha256, joint_evidence=joint[fill.fill_sha256])
    assert voided["kind"] == "fill_voided"
    for record in stack_void.engine.journal.all_records():
        records_by_kind.setdefault(record["kind"], record)
    journals["void"] = stack_void.engine.journal

    # 4. отказ provider'а → execution_evaluation_error + execution_blocked
    stack_fail = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                          execution_enabled=True)
    rid_fail = stack_fail.primary_rid()
    stack_fail.composition.run([_bar("r5-b0", 1, 1), _bar("r5-b1", 2, 2)],
                               mode="interleaved")
    fail_outcomes = stack_fail.engine.fill_outstanding_orders(
        rid_fail, _evidence_for(_bar("r5-b2", 3, 3), 4),
        _RaisingPriceProvider())
    assert fail_outcomes[-1].kind == "EVALUATION_ERROR"
    for record in stack_fail.engine.journal.all_records():
        records_by_kind.setdefault(record["kind"], record)
    journals["fail"] = stack_fail.engine.journal

    # 5. recovery_ack: реинъекция РЕАЛЬНЫХ записей СОБСТВЕННОГО журнала
    #    стека 1 (до сценариев 6-7) + публичный recover() движка
    #    (документированный тест-механизм H7.5 — _reinject_engine;
    #    append-only verbatim-копии).
    recovery_journal = ExecutionJournal()
    for record in journals["entry"].all_records():
        recovery_journal._records.append(record)
    recovery_engine = ve.ExecutionEngine(
        policy=stack_entry.position_policy,
        config=stack_entry.execution_config,
        state_source=ve.VpmPositionStateSource(stack_entry.vpm),
        journal=recovery_journal)
    assert recovery_engine.recovery_status == "UNRECOVERED"
    recovery_engine.recover()
    journals["recovery"] = recovery_journal
    for record in recovery_journal.all_records():
        records_by_kind.setdefault(record["kind"], record)

    # 6. order_not_created — risk-вариант (публичный метод движка стека 1)
    report = stack_entry.composition.detailed_report()
    entry_payloads = [entry["signal"] for entry in report["signals"]
                      if entry.get("signal", {}).get("signal_kind")
                      == "ENTRY_SIGNAL"]
    risk_signal = reconstruct_signal(
        [entry for entry in entry_payloads
         if entry.get("event_id") == "s3-b3"][0])
    risk_record = stack_entry.engine.record_risk_phase_view_failure(
        risk_signal, "POSITION_VIEW_STALE",
        "stage3 glue: controlled view read failure")
    assert risk_record["kind"] == "order_not_created"
    records_by_kind.setdefault("order_not_created", risk_record)

    # 7. ED-4 conflicting request → execution_protocol_violation
    #    (РОВНО документированный тест-механизм H7.5
    #    test_order_lifecycle.test_conflicting_request_loud_failure —
    #    второй вердикт строится НАСТОЯЩИМ свежим RiskGate).
    first_entry = reconstruct_signal(entry_payloads[0])
    fresh_gate = rg.RiskGate()
    fresh_gate.set_profile(first_entry.runtime_instance_id,
                           stack_entry.risk_profile)
    context = stack_entry.composition._risk_context_factory({
        "risk_context_version": "risk_context_v1",
        "context_id": "ctx_stage3_conflict_variant",
        "runtime_instance_id": first_entry.runtime_instance_id,
        "execution_run_id": first_entry.execution_run_id,
        "instrument_id": first_entry.instrument_id,
        "stream_epoch": first_entry.stream_epoch,
        "state_version": first_entry.state_version_after,
        "state_sha256": None,
        "provided_sections": ("PORTFOLIO_POSITIONS",),
        "active_positions_count": 1,
        "instrument_positions_count": 1,
        "instrument_exposure": None,
        "total_exposure": None,
        "period_pnl": None,
        "consecutive_losses": None,
    })
    verdict_variant = fresh_gate.check(first_entry, context)
    try:
        stack_entry.engine.process_allowed_decision(first_entry,
                                                    verdict_variant)
    except ve.ExecutionStateError:
        pass  # громкий отказ — ожидаемая РЕАЛЬНАЯ ветка движка (ED-4)
    violations = [record for record
                  in journals["entry"].all_records()
                  if record["kind"] == "execution_protocol_violation"]
    assert violations
    records_by_kind.setdefault("execution_protocol_violation",
                               violations[0])

    missing = [kind for kind in ve.EXECUTION_RECORD_KINDS
               if kind not in records_by_kind]
    assert not missing, (
        f"BTW BLOCKED-проверка целостности фикстуры: реальные записи "
        f"не получены для kind {missing} — соответствующие "
        f"доказательства фиксировались бы NOT RUN")
    return {
        "records_by_kind": records_by_kind,
        "journals": journals,
        "kinds": tuple(ve.EXECUTION_RECORD_KINDS),
    }


# --- вспомогательные фабрики glue-тестов ---------------------------------

@pytest.fixture()
def tampered_fill_created(h75_corpus):
    """КОНТРОЛИРУЕМАЯ дефектная копия РЕАЛЬНОЙ fill_created-записи
    void-журнала (ТОЛЬКО негативный тест №6b/№9: «негативные тесты
    могут изменять копии записей для проверки отказов»): payload-копия
    помечается дополнительным ключом; record_sha256 НЕ пересчитывается
    — дефект фиксируется СУЩЕСТВУЮЩИМ пересчётом H7.4 (hash-дефект —
    LEDGER-инцидент + AuditEvaluationError; синтетика не создаётся)."""
    real = [record for record
            in h75_corpus["journals"]["void"].all_records()
            if record["kind"] == "fill_created"][0]
    return tampered_copy(
        real,
        field_path=("payload", "stage3_negative_tamper"),
        value=True)


def fresh_v2_ledger():
    """Новый RECOVERED_EMPTY AuditLedger v2 с детерминированной
    RunIdentity (независимая цепочка для каждого (EJ, Ledger)-пары)."""
    return audit_ledger.AuditLedger(run_identity=make_run_identity(),
                                    policy=audit_ledger
                                    .AuditOperationPolicy(
                                        audit_policy_version=eag
                                        .V2_POLICY_LABEL,
                                        enabled_layers=al_dicts
                                        .V2_ENABLED_LAYERS))


def make_binding(journal):
    """(EJ, Ledger, Coordinator) с РЕАЛЬНЫМ журналом и свежим v2-
    Ledger'ом — рабочая тройка glue-канала."""
    ledger = fresh_v2_ledger()
    coordinator = eag.ExecutionAuditCoordinator(execution_journal=journal,
                                                ledger=ledger)
    return journal, ledger, coordinator


def journal_snapshot(journal):
    """Полный read-only снимок состояния РЕАЛЬНОГО EJ (для честного
    доказательства «источник не изменён»: глубоко-замороженная копия
    verbatim-записей + count + digest)."""
    records = journal.all_records()
    return {
        "count": journal.count(),
        "digest": journal.digest(),
        "records": jsonable_copy([dict(record) for record in records]),
        "record_indexes": [record.get("record_index")
                           for record in records],
    }


def tampered_copy(record, *, field_path, value):
    """КОНТРОЛИРУЕМАЯ дефектная копия verbatim-записи (ТОЛЬКО для
    негативных тестов ТЗ §4: «негативные тесты могут изменять копии
    записей для проверки отказов»): deep-copy + изменение поля
    (field_path — кортеж ключей), record_sha256 НЕ пересчитывается —
    дефект фиксируется СУЩЕСТВУЮЩИМ пересчётом H7.4 (никакой
    синтетики успешных сценариев; успешные доставки используют
    ТОЛЬКО реальные записи)."""
    defective = copy.deepcopy(jsonable_copy(dict(record)))
    target = defective
    for key in field_path[:-1]:
        target = target[key]
    target[field_path[-1]] = value
    return defective


def chain_execution_records(ledger):
    """EXECUTION-записи chain (AuditRecord) в порядке audit_index."""
    return [record for record in ledger.audit_records()
            if record.layer == "EXECUTION"]
