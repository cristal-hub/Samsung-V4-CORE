# audit_ledger/tests/test_group_h_determinism.py
# SAMSUNG V4 — STAGE H.7.4 IMPLEMENTATION. Группа H — ДЕТЕРМИНИЗМ/N-23
# (IMPLEMENTATION_ROADMAP §2 группа H; IDEMPOTENCY §5–§6; AUDIT_RECORD
# _MODEL §3).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.
#
# Покрывает: повтор одного потока событий → идентичная chain бит-в-бит
# (genesis, все audit_sha256, audit_index, LEDGER-записи); recovery и
# последующий replay дают идентичные SHA; processing_timestamp
# обрабатывается согласно P-ID; audit_summary детерминирован.

from __future__ import annotations

import pytest

import audit_ledger as al

from al_test_helpers import (
    JournalDigestSourceStub,
    make_position_record,
    make_transition_payload,
)
from conftest import GENESIS_10, RECORD_SHA_10, RID, TRANSITION_SHA_C_10

pytestmark = pytest.mark.infrastructure


def _second_position_record():
    return make_position_record(
        record_index=8,
        payload=make_transition_payload(event_id="evt-2026-12-04-0008",
                                        transition_sha256=TRANSITION_SHA_C_10))


def _event_stream():
    return [make_position_record(), _second_position_record()]


def _make_ledger(run_identity, policy):
    return al.AuditLedger(run_identity=run_identity, policy=policy)


def _run_stream(ledger, stream, *, processing_timestamps):
    results = []
    for record, ts in zip(stream, processing_timestamps):
        results.append(ledger.observe("POSITION", record,
                                      processing_timestamp=ts))
    return results


def test_H1_replay_same_stream_bit_for_bit(run_identity, policy):
    """N-23: повторный прогон одного и того же потока слой-записей
    воспроизводит chain бит-в-бит (включая genesis) — при РАЗНЫХ
    метках processing_timestamp уровня Ledger (метки вне
    источник-identity; P-ID)."""
    timestamps_first = ["2026-12-04T10:00:06Z", "2026-12-04T10:00:07Z"]
    timestamps_second = ["2026-12-05T09:30:00Z", "2026-12-05T09:30:01Z"]
    ledger_first = _make_ledger(run_identity, policy)
    _run_stream(ledger_first, _event_stream(),
                processing_timestamps=timestamps_first)
    checkpoint_first = ledger_first.checkpoint()
    ledger_second = _make_ledger(run_identity, policy)
    _run_stream(ledger_second, _event_stream(),
                processing_timestamps=timestamps_second)
    checkpoint_second = ledger_second.checkpoint()
    assert ledger_first.last_audit_sha256() == \
        ledger_second.last_audit_sha256()
    assert [record.audit_sha256 for record in ledger_first.audit_records()] \
        == [record.audit_sha256 for record in ledger_second.audit_records()]
    assert [record.prev_audit_sha256 for record in
            ledger_first.audit_records()] == \
        [record.prev_audit_sha256 for record in
         ledger_second.audit_records()]
    assert ledger_first.audit_digest() == ledger_second.audit_digest()
    assert ledger_first.journal.digest() == ledger_second.journal.digest()
    # LEDGER-записи тоже идентичны (детерминированные входы)
    assert checkpoint_first.payload["ledger_operation_id"] == \
        checkpoint_second.payload["ledger_operation_id"]
    assert checkpoint_first.audit_sha256 == checkpoint_second.audit_sha256
    # исходные метки СОХРАНЕНЫ в доказательных payload (не потеряны)
    first_labels = [record.processing_timestamp for record in
                    ledger_first.audit_records()]
    second_labels = [record.processing_timestamp for record in
                     ledger_second.audit_records()]
    assert first_labels == timestamps_first + [None]
    assert second_labels == timestamps_second + [None]


def test_H2_recover_then_replay_identical_sha(run_identity, policy):
    journal_owner = _make_ledger(run_identity, policy)
    _run_stream(journal_owner, _event_stream(),
                processing_timestamps=["t1", "t2"])
    journal_owner.checkpoint()
    original_journal = journal_owner.journal
    # recover: пересчёт хешей при recover() идентичен созданию (P-ID)
    recovered = al.AuditLedger(run_identity=run_identity, policy=policy,
                               journal=original_journal)
    recovered.recover()
    assert [record.audit_sha256 for record in recovered.audit_records()] \
        == [record.audit_sha256 for record in journal_owner.audit_records()]
    # последующий replay (наблюдение тех же записей в новом прогоне)
    replayed = _make_ledger(run_identity, policy)
    _run_stream(replayed, _event_stream(),
                processing_timestamps=["t1", "t2"])
    replayed.checkpoint()
    assert replayed.audit_digest() == recovered.audit_digest()
    assert replayed.audit_summary() == recovered.audit_summary()


def test_H3_audit_summary_deterministic(run_identity, policy):
    ledger = _make_ledger(run_identity, policy)
    stream = _event_stream()
    _run_stream(ledger, stream, processing_timestamps=["t1", "t2"])
    first_summary = ledger.audit_summary()
    second_summary = ledger.audit_summary()
    assert first_summary == second_summary
    assert list(first_summary["by_layer"]) == \
        sorted(first_summary["by_layer"])
    assert list(first_summary["by_record_kind"]) == \
        sorted(first_summary["by_record_kind"])
    assert list(first_summary["by_runtime_instance_id"]) == \
        sorted(first_summary["by_runtime_instance_id"])
    # полный replay — та же сводка
    replayed = _make_ledger(run_identity, policy)
    _run_stream(replayed, stream, processing_timestamps=["x1", "x2"])
    assert replayed.audit_summary() == first_summary


def test_H4_processing_timestamp_p_id_handling(run_identity, policy):
    """P-ID: processing_timestamp обрабатывается согласно правилу —
    исключается из identity-проекции РЕКУРСИВНО; исходные значения
    сохраняются в доказательном payload."""
    record = make_position_record()
    ledger_a = _make_ledger(run_identity, policy)
    ledger_b = _make_ledger(run_identity, policy)
    a = ledger_a.observe("POSITION", record,
                         processing_timestamp="2026-12-04T10:00:06Z")
    b = ledger_b.observe("POSITION", record,
                         processing_timestamp=None)
    assert a.audit_sha256 == b.audit_sha256
    assert a.processing_timestamp == "2026-12-04T10:00:06Z"
    assert b.processing_timestamp is None
    # вложенная метка уровня ЗАПИСИ журнала слоя — тоже вне identity
    record_labeled = make_position_record()
    record_labeled["processing_timestamp"] = "2026-12-04T23:59:59Z"
    assert record_labeled["record_sha256"] == RECORD_SHA_10
    ledger_c = _make_ledger(run_identity, policy)
    c = ledger_c.observe("POSITION", record_labeled,
                         processing_timestamp="2026-12-06T00:00:00Z")
    assert c.audit_sha256 == a.audit_sha256


def test_H5_different_stream_order_detected_by_reconcile(
        run_identity, policy):
    """Перестановка доставки РАЗНЫХ записей одного журнала — каждая
    наблюдается, порядок chain = порядок observe; reconcile обнаружит
    расхождение порядка digest'ом (IDEMPOTENCY §3 №3)."""
    stream = _event_stream()
    ledger_ordered = _make_ledger(run_identity, policy)
    _run_stream(ledger_ordered, stream, processing_timestamps=["t", "t"])
    ledger_swapped = _make_ledger(run_identity, policy)
    _run_stream(ledger_swapped, list(reversed(stream)),
                processing_timestamps=["t", "t"])
    assert ledger_ordered.audit_digest() != ledger_swapped.audit_digest()
    # ordered-цепочка сходится с источником; swapped — MISMATCH_DIGEST
    report_ordered = ledger_ordered.reconcile(
        JournalDigestSourceStub(tuple(stream), layer="POSITION"))
    report_swapped = ledger_swapped.reconcile(
        JournalDigestSourceStub(tuple(stream), layer="POSITION"))
    assert report_ordered.status == "RECONCILED"
    assert report_swapped.status == "MISMATCH_DIGEST"


def test_H6_two_ledgers_same_config_same_genesis(run_identity, policy):
    first = _make_ledger(run_identity, policy)
    second = _make_ledger(run_identity, policy)
    assert first.last_audit_sha256() == second.last_audit_sha256()
    assert first.config_sha256 == second.config_sha256
    foreign_run = al.RunIdentity(
        execution_run_id="run_other_demo",
        strategy_id="audit_demo_strategy", strategy_version="1.0.0",
        definition_sha256=GENESIS_10, profile_id="audit_demo_profile",
        profile_version="1.0.0", profile_hash=GENESIS_10,
        config_hash="1" * 64, passport_sha256="2" * 64,
        block_catalog_sha256="3" * 64, assembler_version="1.0.0",
        data_source_id="other")
    third = _make_ledger(foreign_run, policy)
    assert third.last_audit_sha256() != first.last_audit_sha256()
