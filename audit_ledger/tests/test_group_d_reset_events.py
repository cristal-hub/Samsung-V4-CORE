# audit_ledger/tests/test_group_d_reset_events.py
# SAMSUNG V4 — STAGE H.7.4 IMPLEMENTATION. Группа D — RESET/СЕРВИСНЫЕ
# СОБЫТИЯ (IMPLEMENTATION_ROADMAP §2 группа D; RESET_AND_RECOVERY §1–§2).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.
#
# Покрывает: RESET-записи всех слоёв в chain; chain непрерывна сквозь
# RESET (audit_index/prev-сцепка не сбрасываются); реестр дедупа
# переживает RESET (старая запись не задублируется); suspension/
# delivery_failure/evaluation-error verbatim; якоря DC-2
# (event_id nullable при trigger="api"; stream_epoch_after).

from __future__ import annotations

import pytest

import audit_ledger as al
from validators.canonical import canonical_sha256

from al_test_helpers import (
    make_layer_reset_record,
    make_position_record,
    make_reader_record,
    make_risk_record,
    make_signal_record,
    make_transition_payload,
)
from conftest import (
    DECISION_SHA_10,
    GENESIS_10,
    RID,
    TRANSITION_SHA_C_10,
)

pytestmark = pytest.mark.infrastructure


def test_D1_reset_records_of_all_layers_ingested_verbatim(
        ledger, signal_journal, risk_journal, reader_journal):
    reset_signal = make_layer_reset_record(signal_journal,
                                           stream_epoch_after=4,
                                           event_id="evt-reset-1")
    reset_risk = dict(risk_journal.append(
        kind="reset", runtime_instance_id=RID,
        payload={"event_id": "evt-reset-1", "stream_epoch_after": 4},
        processing_timestamp="ts"))
    reset_reader = dict(reader_journal.append(
        kind="reset", source="INLINE", runtime_instance_id=RID,
        payload={"event_id": None, "stream_epoch_after": 4},
        event_time="2026-12-04T10:05:00Z", processing_timestamp="ts"))
    reset_position = dict(ledger.observe) if False else None
    first = ledger.observe("SIGNAL", reset_signal)
    second = ledger.observe("RISK", reset_risk)
    third = ledger.observe("DECISION_STREAM", reset_reader)
    assert (first.audit_index, second.audit_index, third.audit_index) == \
        (0, 1, 2)
    assert first.prev_audit_sha256 == GENESIS_10
    assert second.prev_audit_sha256 == first.audit_sha256
    assert third.prev_audit_sha256 == second.audit_sha256
    assert ledger.last_audit_sha256() == third.audit_sha256
    # якоря DC-2: stream_epoch = stream_epoch_after новой эпохи
    assert first.stream_epoch == 4
    assert second.stream_epoch == 4
    assert third.stream_epoch == 4
    # event_id nullable при trigger="api" → None сохранён без подмены
    assert third.event_id is None
    assert first.event_id == "evt-reset-1"
    # RESET-записи verbatim в payload
    assert third.payload == reset_reader
    assert ledger.verify_chain().status == "VERIFIED"


def test_D2_chain_continuous_across_reset_and_old_records_survive(ledger):
    """RESET не очищает audit: старые записи остаются; audit_index не
    сбрасывается; дедуп-реестр переживает RESET — повтор старой записи
    после RESET → no-op (AL-TF-13)."""
    before = make_position_record()
    ledger.observe("POSITION", before)
    reset_record = {
        "record_index": 1, "kind": "position_reset_observation",
        "source": "RESET", "runtime_instance_id": RID,
        "event_time": "2026-12-04T10:05:00Z",
        "payload": {"event_id": "evt-reset-1", "stream_epoch_after": 4,
                    "cleared_positions": 1},
        "record_sha256": None,
        "processing_timestamp": None,
    }
    reset_record["record_sha256"] = canonical_sha256({
        "record_index": 1, "kind": "position_reset_observation",
        "source": "RESET", "runtime_instance_id": RID,
        "event_time": "2026-12-04T10:05:00Z",
        "payload": reset_record["payload"]})
    after_reset = ledger.observe("POSITION", reset_record)
    assert after_reset.audit_index == 1
    assert after_reset.stream_epoch == 4
    # повтор ДОрестенной записи → dedup no-op (реестр НЕ очищен)
    repeat = ledger.observe("POSITION", before,
                            processing_timestamp="2026-12-06T00:00:00Z")
    assert repeat is ledger.audit_records()[0]
    assert ledger.audit_count() == 2
    assert ledger.observed_count("POSITION") == 2


def test_D3_reset_repeat_kind_observed(ledger, signal_journal):
    reset = make_layer_reset_record(signal_journal, stream_epoch_after=4)
    reset_repeat = dict(signal_journal.append(
        kind="reset_repeat", runtime_instance_id=RID,
        payload={"event_id": "evt-reset-1", "stream_epoch_after": 4,
                 "observation": "repeat_noop"},
        processing_timestamp="ts"))
    first = ledger.observe("SIGNAL", reset)
    second = ledger.observe("SIGNAL", reset_repeat)
    assert first.record_kind == "reset"
    assert second.record_kind == "reset_repeat"
    assert second.stream_epoch == 4
    assert ledger.verify_chain().status == "VERIFIED"


def test_D4_service_records_verbatim_anchors(ledger, signal_journal,
                                             reader_journal):
    """suspension/delivery_failure/evaluation-error — обычные записи
    слоёв (V-12=A-зеркало); якоря по закрытой таблице §5."""
    suspension = dict(reader_journal.append(
        kind="suspension", source="INLINE", runtime_instance_id=RID,
        payload={"event_id": "evt-susp-1", "stream_epoch": 3,
                 "reason": None},
        event_time="2026-12-04T10:00:00Z", processing_timestamp="ts"))
    delivery_failure = dict(reader_journal.append(
        kind="delivery_failure", source="INLINE", runtime_instance_id=None,
        payload={"event_id": "evt-df-1", "stream_epoch": 3},
        event_time="2026-12-04T10:00:01Z", processing_timestamp="ts"))
    evaluation_error = dict(signal_journal.append(
        kind="interpreter_evaluation_error", runtime_instance_id=None,
        payload={"error": "build failed"},
        processing_timestamp="ts"))
    suspension_record = ledger.observe("DECISION_STREAM", suspension)
    failure_record = ledger.observe("DECISION_STREAM", delivery_failure)
    error_record = ledger.observe("SIGNAL", evaluation_error)
    assert suspension_record.event_id == "evt-susp-1"
    assert suspension_record.stream_epoch == 3
    assert failure_record.event_id == "evt-df-1"
    assert failure_record.runtime_instance_id is None  # None-семантика
    assert error_record.event_id is None
    assert error_record.stream_epoch is None
    assert error_record.runtime_instance_id is None
    # безынстансные записи: audit_for(rid) не возвращает, chain возвращает
    assert all(record.runtime_instance_id is not None
               for record in ledger.audit_for(RID))
    assert ledger.audit_count_for(RID) == 1
    assert len(ledger.audit_records()) == 3
    summary = dict(ledger.audit_summary())
    assert summary["count_without_instance"] == 2
    assert summary["by_runtime_instance_id"] == {RID: 1}


def test_D5_reset_then_new_epoch_records_chain_unchanged(ledger,
                                                         signal_journal):
    record_epoch3 = make_signal_record(signal_journal)
    ledger.observe("SIGNAL", record_epoch3)
    anchor_before = ledger.last_audit_sha256()
    reset = make_layer_reset_record(signal_journal, stream_epoch_after=4)
    ledger.observe("SIGNAL", reset)
    record_epoch4 = make_signal_record(
        signal_journal,
        record_payload={"event_id": "evt-new-epoch",
                        "decision_sha256": DECISION_SHA_10,
                        "signal_sha256": "f" * 64,
                        "stream_epoch": 4})
    new_epoch = ledger.observe("SIGNAL", record_epoch4)
    assert new_epoch.prev_audit_sha256 != anchor_before
    assert new_epoch.stream_epoch == 4
    assert ledger.verify_chain().status == "VERIFIED"
    # audit_index непрерывен сквозь RESET (audit не очищается)
    indexes = [record.audit_index for record in ledger.audit_records()]
    assert indexes == [0, 1, 2]
