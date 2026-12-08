# audit_ledger/tests/test_group_j_execution_schema.py
# SAMSUNG V4 — STAGE 1 (H7.4/H7.5 INTEGRATION) — ГРУППА J: EXECUTION
# SCHEMA SUPPORT (EI-1/EI-3/EI-4/EI-5/EI-6/EI-7/EI-9/EI-11/EI-12;
# OI-1 Вариант A; IMPLEMENTATION_SPECIFICATION §2 Stage 1, §4, §8 стр.9).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY /
# READ_ONLY / RESEARCH_ONLY / VIRTUAL_EXECUTION_ONLY.
#
# ПРАВИЛА ТЗ Stage 1:
#   * H7.5 НЕ изменяется (импорт virtual_execution и существующего
#     тестового стека stack.py — ТОЛЬКО чтение/получение данных через
#     публичные API; тест-механизмы H7.5 используются как есть);
#   * verbatim-записи КАЖДОГО из 11 kind берутся ИЗ РЕАЛЬНЫХ ПРОГОНОВ
#     движка H7.5 (composition/engine через публичный API; сборщики
#     payload — код движка; никаких рукописных «похожих» payload'ов);
#   * v1-политика НЕ трогается: observe("EXECUTION") под v1 —
#     fail-closed через disabled-layer контроль (OI-3: observe-уровень
#     EXECUTION закреплён за Stage 2); v1-гейт AuditOperationPolicy
#     сохранён; verify_layer_record_sha256=True без изменений;
#   * EXECUTION не включается: ни одна проверка не активирует слой;
#     Stage 2 (политика v2), Stage 3 (glue) и Stage 4 (EI-GATE) —
#     отдельные будущие этапы.
#
# Покрывает обязательные проверки ТЗ Stage 1 §6 (J1..J15):
#   J1  SOURCE_LAYERS: EXECUTION пятым элементом;
#   J2  LAYER_RECORD_KINDS[EXECUTION] == EXECUTION_RECORD_KINDS H7.5
#       в точности;
#   J3  все 11 kind проходят validate_layer_record (реальные записи);
#   J4  recompute_source_record_sha256 == record_sha256 для каждого kind;
#   J5  expected_layer_digest("EXECUTION", records) ==
#       ExecutionJournal.digest() для каждого реального журнала;
#   J6  корректное извлечение якорей для всех 11 kind (таблица §4.2);
#   J7  None остаётся None (инвариант None ≠ 0);
#   J8  некорректные типы якорей отклоняются;
#   J9  AuditRecord EXECUTION с корректным hex64 конструируется;
#   J10 неизвестный EXECUTION-kind отклоняется;
#   J11 источник с классом ExecutionJournal корректно атрибутируется
#       (EI-12 + OI-1 Вариант A);
#   J12 другой класс с EXECUTION-kind-записями НЕ атрибутируется
#       (ратифицированный отказ от fallback для EXECUTION);
#   J13 v1 observe("EXECUTION") по-прежнему fail-closed (EI-11; ноль
#       побочных эффектов; reconcile(ej) под v1 — AuditInputError);
#   J14 v1-политика с EXECUTION в enabled_layers отклоняется;
#   J15 LEDGER по-прежнему запрещён для observe.

from __future__ import annotations

import os
import sys

import pytest

import audit_ledger as al
from audit_ledger.model import (
    extract_anchors,
    recompute_source_record_sha256,
    validate_layer_record,
)
from audit_ledger.reconcile import (
    expected_layer_digest,
    infer_source_layer,
)

from al_test_helpers import JournalDigestSourceStub
from conftest import RID

# --- bootstrap: существующий тестовый стек H7.5 (ТОЛЬКО чтение) -----------

_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
_AL_ROOT = os.path.dirname(_TESTS_DIR)
_REPO_ROOT = os.path.dirname(_AL_ROOT)
_H2_ROOT = os.path.join(_REPO_ROOT,
                        "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED")
_H3_ROOT = os.path.join(_REPO_ROOT, "Samsung_V4_STAGE_H3",
                        "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME")
_VE_TESTS_DIR = os.path.join(_REPO_ROOT, "virtual_execution", "tests")
for _path in (_REPO_ROOT, _H2_ROOT, _H3_ROOT, _VE_TESTS_DIR):
    if os.path.isdir(_path) and _path not in sys.path:
        sys.path.insert(0, _path)

import virtual_execution as ve  # noqa: E402  (публичный API H7.5; ED-19
# действует на ПАКЕТЫ — audit_ledger не импортирует virtual_execution;
# тесты Stage 1 сравнивают словари и получают verbatim-записи)
from virtual_execution.composition import gather_joint_fill_evidence  # noqa: E402
from virtual_execution.journal import ExecutionJournal  # noqa: E402
from virtual_execution.pricing import BarEvidence  # noqa: E402
from virtual_execution.validation import reconstruct_signal  # noqa: E402

import risk_gate as rg  # noqa: E402
from stack import H75Stack, INSTRUMENT_X, make_bar_event, make_reset_event  # noqa: E402

pytestmark = pytest.mark.infrastructure

# hex64-константа для проверки конструирования AuditRecord (прецедент
# "a"*64/"f"*64 в группах A/E — проверяется форма hex64, не данные)
GENESIS_LIKE = "0" * 64

EXECUTION_KINDS = tuple(ve.EXECUTION_RECORD_KINDS)


# --- реальные прогоны H7.5 (единственный источник verbatim-записей) -------

def _bar(event_id, seq, minute, *, run_id="run_x", open_=None):
    value = open_ if open_ is not None else 100.0 + seq
    return make_bar_event(event_id, INSTRUMENT_X, run_id, seq,
                          f"2026-12-01T10:{minute:02d}:00Z", 1,
                          {"open": value, "high": value + 1.0,
                           "low": value - 1.0, "close": value + 0.5,
                           "volume": 10.0 + seq})


def _corpus():
    """Детерминированный корпус (прецедент test_engine_integration):
    b0 (NO_SIGNAL), b1 (ENTRY-ордер), b2 (fill-before-advance),
    b3 (ENTRY@OPEN → order_not_created, стандартный вариант)."""
    return [_bar("s1-b0", 1, 1), _bar("s1-b1", 2, 2), _bar("s1-b2", 3, 3),
            _bar("s1-b3", 4, 4), _bar("s1-b4", 5, 5)]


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


class _RaisingPriceProvider:
    """Контролируемый provider-дабл (прецедент unit-даблов provider в
    тестах H7.5 — изолированный provider-тест, контракт не подменяется):
    форсирует РЕАЛЬНУЮ ветку ED-8/U-5 движка (execution_evaluation_error
    + execution_blocked). Записи создаёт сам движок — payload'ы
    движковые, не рукописные."""

    def price_for(self, *, order, bar_evidence):
        raise RuntimeError("controlled provider failure (stage1 tests)")


@pytest.fixture(scope="module")
def h75_real_records():
    """РЕАЛЬНЫЕ verbatim-записи ExecutionJournal всех 11 kind — из
    реальных прогонов движка H7.5 (публичные API; H7.5 не изменяется).
    Собирается ОДИН раз на модуль (детерминированные сценарии).

    Сценарии (каждый — свежий реальный стек):
      1. entry+refusal  → order_created, fill_created, fill_applied,
                           order_not_created (стандартный вариант);
      2. RESET          → order_cancelled(RESET), reset_cancelled;
      3. K1-gap + протокол трёх исходов (E1) → fill_voided;
      4. отказ provider'а (ED-8/U-5) → execution_evaluation_error,
                           execution_blocked;
      5. recover() на реинжектированном СОБСТВЕННОМ журнале
         (задокументированный тест-механизм H7.5 — прецедент
         _reinject_engine test_recovery.py) → recovery_ack (rid=None);
      6. risk-фаза (публичный record_risk_phase_view_failure) →
         order_not_created (risk-вариант);
      7. ED-4 conflicting request (реальный свежий RiskGate с другим
         контекстом) → execution_protocol_violation.
    """
    records_by_kind: dict = {}
    journals: list = []

    def _collect(stack):
        journal = stack.engine.journal
        journals.append(journal)
        for record in journal.all_records():
            records_by_kind.setdefault(record["kind"], record)

    # 1. entry + order_not_created (стандартный вариант)
    stack_entry = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                           execution_enabled=True)
    result = stack_entry.composition.run(_corpus(), mode="interleaved")
    assert not result.halted
    assert result.orders_created == 1 and result.fills_applied == 1
    _collect(stack_entry)

    # 2. RESET-протокол
    stack_reset = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                           execution_enabled=True)
    rid_reset = stack_reset.primary_rid()
    stack_reset.composition.run([_bar("s2-b0", 1, 1), _bar("s2-b1", 2, 2)],
                                mode="interleaved")
    reset_event = make_reset_event("s2-reset", INSTRUMENT_X, "run_x", 3,
                                   "2026-12-01T10:03:00Z", stream_epoch=1)
    reset_result = stack_reset.composition.run([reset_event],
                                               mode="interleaved")
    assert reset_result.resets == (rid_reset,)
    _collect(stack_reset)

    # 3. K1-gap (fill_created без apply) → fill_voided (Outcome 2)
    stack_void = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                          execution_enabled=True)
    rid_void = stack_void.primary_rid()
    stack_void.composition.run([_bar("s3-b0", 1, 1), _bar("s3-b1", 2, 2)],
                               mode="interleaved")
    apply_outcome = stack_void.engine.fill_outstanding_orders(
        rid_void, _evidence_for(_bar("s3-b2", 3, 3), 4),
        stack_void.price_provider)[0]
    assert apply_outcome.kind == "APPLY_OBLIGATION"
    fill = stack_void.engine.incomplete_fills()[0]
    joint = {fill.fill_sha256: gather_joint_fill_evidence(stack_void.vpm,
                                                          fill)}
    voided = stack_void.engine.resolve_incomplete_fill(
        fill.fill_sha256, joint_evidence=joint[fill.fill_sha256])
    assert voided["kind"] == "fill_voided"
    _collect(stack_void)

    # 4. отказ provider'а → execution_evaluation_error + execution_blocked
    stack_fail = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                          execution_enabled=True)
    rid_fail = stack_fail.primary_rid()
    stack_fail.composition.run([_bar("s4-b0", 1, 1), _bar("s4-b1", 2, 2)],
                               mode="interleaved")
    fail_outcomes = stack_fail.engine.fill_outstanding_orders(
        rid_fail, _evidence_for(_bar("s4-b2", 3, 3), 4),
        _RaisingPriceProvider())
    assert fail_outcomes[-1].kind == "EVALUATION_ERROR"
    _collect(stack_fail)

    # 5. recovery_ack: реинъекция РЕАЛЬНЫХ записей СОБСТВЕННОГО журнала
    #    в свежий ExecutionJournal + публичный recover() (точный
    #    задокументированный тест-механизм H7.5 — _reinject_engine;
    #    никакой подмены записей: append-only verbatim-копии).
    recovery_journal = ExecutionJournal()
    for record in stack_entry.engine.journal.all_records():
        recovery_journal._records.append(record)
    recovery_engine = ve.ExecutionEngine(
        policy=stack_entry.position_policy,
        config=stack_entry.execution_config,
        state_source=ve.VpmPositionStateSource(stack_entry.vpm),
        journal=recovery_journal)
    assert recovery_engine.recovery_status == "UNRECOVERED"
    recovery_engine.recover()
    journals.append(recovery_journal)
    for record in recovery_engine.journal.all_records():
        records_by_kind.setdefault(record["kind"], record)

    # 6. order_not_created — risk-вариант (публичный метод движка)
    report = stack_entry.composition.detailed_report()
    entry_payloads = [entry["signal"] for entry in report["signals"]
                      if entry.get("signal", {}).get("signal_kind")
                      == "ENTRY_SIGNAL"]
    risk_signal = reconstruct_signal(
        [entry for entry in entry_payloads
         if entry.get("event_id") == "s1-b3"][0])
    risk_record = stack_entry.engine.record_risk_phase_view_failure(
        risk_signal, "POSITION_VIEW_STALE",
        "stage1 tests: controlled view read failure")
    assert risk_record["kind"] == "order_not_created"

    # 7. ED-4 conflicting request → execution_protocol_violation
    #    (РОВНО документированный тест-механизм H7.5:
    #    test_order_lifecycle.test_conflicting_request_loud_failure —
    #    второй вердикт строится НАСТОЯЩИМ свежим RiskGate).
    first_entry = reconstruct_signal(entry_payloads[0])
    fresh_gate = rg.RiskGate()
    fresh_gate.set_profile(first_entry.runtime_instance_id,
                           stack_entry.risk_profile)
    context = stack_entry.composition._risk_context_factory({
        "risk_context_version": "risk_context_v1",
        "context_id": "ctx_conflict_variant",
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
    with pytest.raises(ve.ExecutionStateError):
        stack_entry.engine.process_allowed_decision(first_entry,
                                                    verdict_variant)
    violations = [record for record
                  in stack_entry.engine.journal.all_records()
                  if record["kind"] == "execution_protocol_violation"]
    assert violations
    records_by_kind.setdefault("execution_protocol_violation", violations[0])

    missing = [kind for kind in EXECUTION_KINDS
               if kind not in records_by_kind]
    assert not missing, (
        f"BTW BLOCKED-проверка целостности фикстуры: реальные записи "
        f"не получены для kind {missing} — соответствующие "
        f"доказательства фиксировались бы NOT RUN")
    return {
        "records_by_kind": records_by_kind,
        "risk_record": risk_record,
        "journals": tuple(journals),
    }


# --- J1..J2: закрытые словари ------------------------------------------------

def test_J1_source_layers_execution_fifth():
    """EI-1 (Stage 1): SOURCE_LAYERS — РОВНО 5 элементов, EXECUTION
    пятым; порядок принятых слоёв сохранён; AUDIT_LAYERS/V1_ENABLED_
    LAYERS не изменены."""
    assert al.SOURCE_LAYERS == ("DECISION_STREAM", "SIGNAL", "RISK",
                                "POSITION", "EXECUTION")
    assert al.AUDIT_LAYERS == ("DECISION_STREAM", "SIGNAL", "RISK",
                               "POSITION", "EXECUTION", "LEDGER")
    # v1-константа НЕ изменена (Stage 1 не добавляет политику v2)
    assert al.V1_ENABLED_LAYERS == ("DECISION_STREAM", "SIGNAL", "RISK",
                                    "POSITION", "LEDGER")
    # следствие EI-1: is_source_layer("EXECUTION") → True
    assert al.is_source_layer("EXECUTION") is True


def test_J2_execution_kinds_mirror_h75_exactly():
    """EI-3 (Stage 1): LAYER_RECORD_KINDS["EXECUTION"] совпадает с
    закрытым словарём H7.5 EXECUTION_RECORD_KINDS В ТОЧНОСТИ — тот же
    состав и тот же порядок; никаких дополнительных/переименованных
    типов."""
    assert al.layer_record_kinds("EXECUTION") == EXECUTION_KINDS
    assert tuple(al.layer_record_kinds("EXECUTION")) == \
        tuple(ve.EXECUTION_RECORD_KINDS)
    assert len(EXECUTION_KINDS) == 11
    # H7.5 не изменён: словарь H7.4 — дословная копия значения H7.5
    assert list(EXECUTION_KINDS) == [
        "order_created", "fill_created", "fill_applied",
        "order_cancelled", "reset_cancelled", "recovery_ack",
        "order_not_created", "fill_voided", "execution_blocked",
        "execution_protocol_violation", "execution_evaluation_error"]


# --- J3..J5: структурная валидация / source SHA-256 / digest -----------------

def test_J3_all_11_kinds_pass_validate_layer_record(h75_real_records):
    records = h75_real_records["records_by_kind"]
    for kind in EXECUTION_KINDS:
        record = records[kind]
        validated = validate_layer_record("EXECUTION", record)
        # jsonable-копия; состав SIX_FIELD обязательных полей полон
        assert validated["kind"] == kind
    # риск-вариант order_not_created валидируется отдельной записью
    validated = validate_layer_record("EXECUTION",
                                      h75_real_records["risk_record"])
    assert validated["kind"] == "order_not_created"
    assert validated["payload"]["reason"] == "POSITION_VIEW_STALE"


def test_J4_recompute_matches_record_sha256(h75_real_records):
    records = h75_real_records["records_by_kind"]
    for kind in EXECUTION_KINDS:
        record = records[kind]
        recomputed = recompute_source_record_sha256("EXECUTION", record)
        assert recomputed == record["record_sha256"], (
            f"kind={kind}: пересчёт SOURCE_SIX_FIELD не совпал с "
            f"record_sha256")


def test_J5_expected_layer_digest_matches_ej_digest(h75_real_records):
    """Для КАЖДОГО реального журнала прогона: expected_layer_digest
    (DIGEST_POSITION_SIX_FIELD, порядок record_index) == digest() EJ —
    побитово (реальный прогон → реальный digest)."""
    for position, journal in enumerate(h75_real_records["journals"]):
        records = journal.all_records()
        computed = expected_layer_digest("EXECUTION", records)
        assert computed == journal.digest(), (
            f"journal#{position}: expected_layer_digest != ej.digest()")


# --- J6..J8: якоря (таблица §4.2; EI-7; честный None; EI-8=B) ----------------

def test_J6_anchors_for_all_11_kinds(h75_real_records):
    """Таблица ANCHOR_EXTRACTION §4.2: 10 kind — все три якоря честный
    None (вложенные носители НЕ извлекаются — EI-8=B, nested-path
    extraction НЕ вводится); order_not_created — decision_sha256 в ОБОИХ
    вариантах; event_id/stream_epoch — только в risk-варианте."""
    records = h75_real_records["records_by_kind"]
    for kind in EXECUTION_KINDS:
        record = records[kind]
        decision, event_id, stream_epoch = extract_anchors(
            "EXECUTION", kind, record["payload"])
        if kind == "order_not_created":
            # стандартный вариант: decision_sha256 верхний уровень
            assert decision == record["payload"]["decision_sha256"]
            assert al.is_hex64(decision)
            assert event_id is None and stream_epoch is None
            continue
        assert (decision, event_id, stream_epoch) == (None, None, None), (
            f"kind={kind}: якоря должны быть честным None")
    # риск-вариант order_not_created: все три якоря на верхнем уровне
    risk = h75_real_records["risk_record"]
    decision, event_id, stream_epoch = extract_anchors(
        "EXECUTION", "order_not_created", risk["payload"])
    assert decision == risk["payload"]["decision_sha256"]
    assert al.is_hex64(decision)
    assert event_id == risk["payload"]["event_id"] and \
        isinstance(event_id, str) and event_id
    assert stream_epoch == risk["payload"]["stream_epoch"] and \
        isinstance(stream_epoch, int) and \
        not isinstance(stream_epoch, bool)


def test_J7_none_stays_none_no_substitution(h75_real_records):
    """Инвариант None ≠ 0: отсутствующий верхнеуровневый ключ → None —
    никакой подмены нулём/пустой строкой/фиктивным значением; верхний
    уровень не «достаёт» вложенные якоря (payload.order.order_sha256 и
    т.п. остаются вне плоских якорей — сохраняются verbatim в payload)."""
    records = h75_real_records["records_by_kind"]
    for kind in EXECUTION_KINDS:
        if kind == "order_not_created":
            continue
        decision, event_id, stream_epoch = extract_anchors(
            "EXECUTION", kind, records[kind]["payload"])
        assert decision is None
        assert event_id is None
        assert stream_epoch is None
    # fill_applied: верхний уровень несёт order_sha256/fill_sha256, но
    # ОНИ НЕ ЯВЛЯЮТСЯ якорными ключами (EI-8=B) — якоря None
    applied = records["fill_applied"]
    assert "order_sha256" in applied["payload"] and \
        "fill_sha256" in applied["payload"]
    assert extract_anchors("EXECUTION", "fill_applied",
                           applied["payload"]) == (None, None, None)
    # стандартный вариант order_not_created: decision — реальный hex64;
    # event_id/stream_epoch отсутствуют верхним уровнем → None
    standard = records["order_not_created"]
    decision, event_id, stream_epoch = extract_anchors(
        "EXECUTION", "order_not_created", standard["payload"])
    assert decision is not None and al.is_hex64(decision)
    assert event_id is None
    assert stream_epoch is None
    assert "event_id" not in standard["payload"] and \
        "stream_epoch" not in standard["payload"]


def test_J8_invalid_anchor_types_rejected(h75_real_records):
    """Типовая валидация якорей extract_anchors (model.py:517-535):
    некорректный тип значения по якорному ключу → AuditInputError.
    Мутируется ТОЛЬКО якорное поле реальной записи (негатив на тип —
    не «придуманный payload»)."""
    risk_payload = dict(h75_real_records["risk_record"]["payload"])
    bad_decision = dict(risk_payload, decision_sha256="not-a-hash")
    with pytest.raises(al.AuditInputError):
        extract_anchors("EXECUTION", "order_not_created", bad_decision)
    bad_event = dict(risk_payload, event_id=123)
    with pytest.raises(al.AuditInputError):
        extract_anchors("EXECUTION", "order_not_created", bad_event)
    bad_epoch = dict(risk_payload, stream_epoch="3")
    with pytest.raises(al.AuditInputError):
        extract_anchors("EXECUTION", "order_not_created", bad_epoch)
    bad_epoch_bool = dict(risk_payload, stream_epoch=True)
    with pytest.raises(al.AuditInputError):
        extract_anchors("EXECUTION", "order_not_created", bad_epoch_bool)


# --- J9..J10: AuditRecord EXECUTION / неизвестный kind ------------------------

def test_J9_audit_record_execution_constructs(h75_real_records,
                                              run_identity):
    """EI-9 (Stage 1): безусловная fail-closed ветка AuditRecord для
    EXECUTION удалена — EXECUTION-записи проходят ОБЩЕЕ правило hex64
    record_sha256. LEDGER-ветка (record_sha256 РОВНО None) сохранена;
    остальные проверки AuditRecord не ослаблены."""
    records = h75_real_records["records_by_kind"]
    record = records["order_created"]
    audit_record = al.AuditRecord(
        audit_index=0, layer="EXECUTION", record_kind=record["kind"],
        record_sha256=record["record_sha256"], decision_sha256=None,
        runtime_instance_id=record["runtime_instance_id"], event_id=None,
        stream_epoch=None, payload=record,
        run_identity=run_identity.as_dict(),
        event_time=record.get("event_time"), processing_timestamp=None,
        prev_audit_sha256=GENESIS_LIKE)
    assert audit_record.layer == "EXECUTION"
    assert audit_record.record_sha256 == record["record_sha256"]
    # recovery_ack: rid=None — None-семантика verbatim сохранена
    ack = records["recovery_ack"]
    ack_record = al.AuditRecord(
        audit_index=1, layer="EXECUTION", record_kind="recovery_ack",
        record_sha256=ack["record_sha256"], decision_sha256=None,
        runtime_instance_id=None, event_id=None, stream_epoch=None,
        payload=ack, run_identity=run_identity.as_dict(),
        event_time=ack.get("event_time"), processing_timestamp=None,
        prev_audit_sha256=GENESIS_LIKE)
    assert ack_record.runtime_instance_id is None
    # не-hex64 record_sha256 по-прежнему отклоняется (общая ветка)
    with pytest.raises(al.AuditInputError):
        al.AuditRecord(
            audit_index=0, layer="EXECUTION", record_kind="order_created",
            record_sha256="0" * 63, decision_sha256=None,
            runtime_instance_id=RID, event_id=None, stream_epoch=None,
            payload=record, run_identity=run_identity.as_dict(),
            event_time=None, processing_timestamp=None,
            prev_audit_sha256=GENESIS_LIKE)
    # LEDGER-ветка не ослаблена: record_sha256 обязана быть None
    with pytest.raises(al.AuditInputError):
        al.AuditRecord(
            audit_index=0, layer="LEDGER",
            record_kind="ledger_chain_checkpoint",
            record_sha256=GENESIS_LIKE, decision_sha256=None,
            runtime_instance_id=None, event_id=None, stream_epoch=None,
            payload={"audit_index": 0, "audit_digest": GENESIS_LIKE,
                     "ledger_operation_id": "b" * 64},
            run_identity=run_identity.as_dict(), event_time=None,
            processing_timestamp=None, prev_audit_sha256=GENESIS_LIKE)


def test_J10_unknown_execution_kind_rejected(h75_real_records):
    """Закрытость словаря: неизвестный kind слоя EXECUTION →
    AuditInputError (validate_layer_record + AuditRecord; N-20)."""
    record = dict(h75_real_records["records_by_kind"]["order_created"])
    unknown = dict(record, kind="virtual_fill")
    with pytest.raises(al.AuditInputError):
        validate_layer_record("EXECUTION", unknown)
    # мутированный kind реальной записи — тоже отклоняется
    renamed = dict(record, kind="order_amended")
    with pytest.raises(al.AuditInputError):
        validate_layer_record("EXECUTION", renamed)


# --- J11..J12: атрибуция источника (EI-12 + OI-1 Вариант A) -------------------

def test_J11_execution_journal_attributed_by_class_name(
        h75_real_records):
    """EI-12 + OI-1 (Вариант A): источник с публичным именем класса
    ExecutionJournal атрибутируется слою EXECUTION; per-record проверка
    — прямая (kind ∈ LAYER_RECORD_KINDS[EXECUTION] + SIX_FIELD-конверт),
    без расширения _classify_record."""
    entry_journal = h75_real_records["journals"][0]
    assert type(entry_journal).__name__ == "ExecutionJournal"
    records = entry_journal.all_records()
    assert records, "реальный журнал прогона обязан содержать записи"
    assert infer_source_layer(entry_journal, records) == "EXECUTION"
    # пустой набор записей атрибутируется ТОЛЬКО по имени класса
    assert infer_source_layer(ExecutionJournal(), ()) == "EXECUTION"


def test_J12_non_registry_class_not_attributed(h75_real_records):
    """Ратифицированный отказ EI-12: структурная атрибуция EXECUTION вне
    реестра имён ЗАПРЕЩЕНА — другой класс с EXECUTION-kind-записями
    неатрибутируем → AuditInputError (fail-closed; ноль эффектов)."""
    records = h75_real_records["journals"][0].all_records()
    stub = JournalDigestSourceStub(records)
    assert type(stub).__name__ != "ExecutionJournal"
    with pytest.raises(al.AuditInputError):
        infer_source_layer(stub, records)


# --- J13..J15: fail-closed граница v1 (EI-11; OI-3) ---------------------------

def test_J13_v1_observe_execution_fail_closed(ledger, h75_real_records):
    """EI-11 + v1-граница: observe("EXECUTION", …) под v1-политикой →
    AuditInputError через disabled-layer контроль; НОЛЬ побочных
    эффектов (chain не растёт); observe_many и reconcile(ej) — так же
    fail-closed (отклонение ДО первой мутации)."""
    record = h75_real_records["records_by_kind"]["order_created"]
    count = ledger.audit_count()
    with pytest.raises(al.AuditInputError):
        ledger.observe("EXECUTION", record)
    assert ledger.audit_count() == count
    entry_journal = h75_real_records["journals"][0]
    with pytest.raises(al.AuditInputError):
        ledger.observe_many("EXECUTION", entry_journal.all_records())
    with pytest.raises(al.AuditInputError):
        ledger.reconcile(entry_journal)
    assert ledger.audit_count() == count
    assert ledger.verify_chain().status == "VERIFIED"


def test_J14_v1_policy_rejects_execution_enabled():
    """v1-гейт политики (Stage 1 НЕ трогает model.py:320-324): метка v1
    с EXECUTION в enabled_layers → AuditConfigError; EXECUTION остаётся
    недоступен до политики v2 (Stage 2)."""
    with pytest.raises(al.AuditConfigError):
        al.AuditOperationPolicy(
            audit_policy_version="ap_v1_demo",
            enabled_layers=("DECISION_STREAM", "SIGNAL", "RISK",
                            "POSITION", "EXECUTION", "LEDGER"))


def test_J15_observe_ledger_still_forbidden(ledger):
    """observe("LEDGER") запрещён (AL-TF-10) — ветка сохранена дословно
    при снятии EXECUTION-ветки."""
    with pytest.raises(al.AuditInputError):
        ledger.observe("LEDGER", {"record_index": 0,
                                  "kind": "ledger_chain_checkpoint",
                                  "runtime_instance_id": None,
                                  "payload": {}, "record_sha256": None,
                                  "processing_timestamp": None})
