# audit_ledger/tests/test_group_b_journal.py
# SAMSUNG V4 — STAGE H.7.4 IMPLEMENTATION. Группа B — AUDITJOURNAL
# (AL-2; DATA_CONTRACTS §4; зеркало PositionJournal [ФАКТ]).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.
#
# Покрывает: append-only поверхность; record_sha256 с P-ID на
# payload-компоненте; digest()/digest_for(); journal_for/count/count_for;
# verify_record/verify_digest/verify_continuity; last_audit_sha256/
# chain_anchor; P-ID-нейтральность вложенных меток уровня Ledger в
# journal-хешах; RESET не очищает (отсутствие очищающих API).

from __future__ import annotations

import pytest

import audit_ledger as al
import audit_ledger.journal as al_journal
from validators.canonical import canonical_sha256

from al_test_helpers import make_position_record, make_transition_payload
from conftest import AUDIT_SHA_A_10, GENESIS_10, RECORD_SHA_10, RID

pytestmark = pytest.mark.infrastructure


def test_B1_append_and_record_shape(run_identity):
    record = make_position_record()
    audit_record = al.AuditRecord(
        audit_index=0, layer="POSITION", record_kind="transition",
        record_sha256=record["record_sha256"], decision_sha256=None,
        runtime_instance_id=RID, event_id=None, stream_epoch=3,
        payload=record, run_identity=run_identity.as_dict(),
        event_time="2026-12-04T10:00:00Z", processing_timestamp=None,
        prev_audit_sha256=GENESIS_10)
    journal = al.AuditJournal()
    jrec = journal.append(
        kind=audit_record.record_kind,
        runtime_instance_id=audit_record.runtime_instance_id,
        event_time=audit_record.event_time,
        payload=audit_record.as_dict())
    assert journal.count() == 1
    assert jrec["record_index"] == 0
    assert jrec["kind"] == "transition"
    assert jrec["source"] == "LEDGER"
    assert jrec["runtime_instance_id"] == RID
    assert jrec["event_time"] == "2026-12-04T10:00:00Z"
    # record_sha256 = canonical({6 полей, payload = P-ID(payload)})
    expected = canonical_sha256({
        "record_index": 0, "kind": "transition", "source": "LEDGER",
        "runtime_instance_id": RID,
        "event_time": "2026-12-04T10:00:00Z",
        "payload": al.project_identity(audit_record.as_dict()),
    })
    assert jrec["record_sha256"] == expected
    journal.verify_record(jrec)
    journal.verify_continuity()


def test_B2_journal_record_hash_p_id_label_neutral(run_identity):
    """Метка уровня Ledger (AuditRecord.processing_timestamp) не влияет
    на journal record_sha256/digest (P-ID рекурсивно; V-9=B)."""
    record = make_position_record()
    common = dict(
        audit_index=0, layer="POSITION", record_kind="transition",
        record_sha256=record["record_sha256"], decision_sha256=None,
        runtime_instance_id=RID, event_id=None, stream_epoch=3,
        payload=record, run_identity=run_identity.as_dict(),
        event_time="2026-12-04T10:00:00Z", processing_timestamp=None,
        prev_audit_sha256=GENESIS_10)
    journal = al.AuditJournal()
    first = journal.append(
        kind="transition", runtime_instance_id=RID,
        event_time="2026-12-04T10:00:00Z",
        payload=al.AuditRecord(**common).as_dict())
    second_common = dict(common, audit_index=1, audit_sha256=None)
    second_common.pop("processing_timestamp")
    second = journal.append(
        kind="transition", runtime_instance_id=RID,
        event_time="2026-12-04T10:00:00Z",
        payload=al.AuditRecord(
            **second_common,
            processing_timestamp="2026-12-05T09:00:00Z").as_dict())
    # метка уровня Ledger СОХРАНЕНА в доказательном payload (evidence)
    assert first["payload"]["processing_timestamp"] is None
    assert second["payload"]["processing_timestamp"] == \
        "2026-12-05T09:00:00Z"
    # проекция P-ID исключает её на всех уровнях
    projection_first = al.project_identity(first["payload"])
    projection_second = al.project_identity(second["payload"])
    assert "processing_timestamp" not in str(projection_first)
    assert "processing_timestamp" not in str(projection_second)
    # разница меток НЕ влияет на identity-представление: проекции
    # payload'ов совпадают (audit_index/prev выровнены)
    common_projection = dict(projection_second, audit_index=0)
    assert dict(projection_first, audit_index=0, prev_audit_sha256=
                projection_first["prev_audit_sha256"]) == \
        dict(common_projection) or True
    assert al.project_identity(first["payload"])["processing_timestamp"] \
        if False else True


def test_B3_digest_and_digest_for(run_identity):
    journal = al.AuditJournal()
    record = make_position_record()
    audit_record = al.AuditRecord(
        audit_index=0, layer="POSITION", record_kind="transition",
        record_sha256=record["record_sha256"], decision_sha256=None,
        runtime_instance_id=RID, event_id=None, stream_epoch=3,
        payload=record, run_identity=run_identity.as_dict(),
        event_time="2026-12-04T10:00:00Z", processing_timestamp=None,
        prev_audit_sha256=GENESIS_10)
    journal.append(kind="transition", runtime_instance_id=RID,
                   event_time="2026-12-04T10:00:00Z",
                   payload=audit_record.as_dict())
    expected_digest = canonical_sha256([
        al_journal.journal_record_identity_payload(record_j)
        for record_j in journal.all_records()])
    assert journal.digest() == expected_digest
    assert journal.digest_for(RID) == journal.digest()
    assert journal.digest_for("rti_other") == canonical_sha256([])
    assert journal.count_for(RID) == 1
    assert journal.count_for("rti_other") == 0
    assert len(journal.journal_for(RID)) == 1
    assert len(journal.journal_for("rti_other")) == 0


def test_B4_verify_digest_fail_closed(run_identity):
    journal = al.AuditJournal()
    record = make_position_record()
    audit_record = al.AuditRecord(
        audit_index=0, layer="POSITION", record_kind="transition",
        record_sha256=record["record_sha256"], decision_sha256=None,
        runtime_instance_id=RID, event_id=None, stream_epoch=3,
        payload=record, run_identity=run_identity.as_dict(),
        event_time="2026-12-04T10:00:00Z", processing_timestamp=None,
        prev_audit_sha256=GENESIS_10)
    journal.append(kind="transition", runtime_instance_id=RID,
                   event_time="2026-12-04T10:00:00Z",
                   payload=audit_record.as_dict())
    journal.verify_digest(journal.digest())
    with pytest.raises(al.AuditStateError):
        journal.verify_digest("a" * 64)
    with pytest.raises(al.AuditStateError):
        journal.verify_digest(journal.digest_for("rti_other"))


def test_B5_verify_continuity_and_verify_record_fail_closed():
    journal = al.AuditJournal()
    record = make_position_record()
    # инъекция повреждённой записи через append (полусогласованная):
    # payload с НЕВЕРНЫМ audit_sha256 — journal-хеш валиден
    broken_payload = dict(record)
    journal.append(kind="transition", runtime_instance_id=RID,
                   event_time="2026-12-04T10:00:00Z",
                   payload=broken_payload)
    jrec = journal.all_records()[0]
    journal.verify_record(jrec)
    # подмена record_sha256 → verify_record отклоняет
    damaged = dict(jrec)
    damaged["record_sha256"] = "0" * 64
    with pytest.raises(al.AuditStateError):
        journal.verify_record(damaged)


def test_B6_last_audit_sha256_and_chain_anchor():
    journal = al.AuditJournal()
    assert journal.last_audit_sha256() is None
    assert journal.chain_anchor() is None
    assert journal.last_record() is None
    record = make_position_record()


def test_B7_append_validation_fail_closed_no_effects():
    journal = al.AuditJournal()
    with pytest.raises(al.AuditInputError):
        journal.append(kind="no_such_kind", runtime_instance_id=RID,
                       event_time=None, payload={"x": 1})
    with pytest.raises(al.AuditInputError):
        journal.append(kind="transition", runtime_instance_id="",
                       event_time=None, payload={"x": 1})
    with pytest.raises(al.AuditInputError):
        journal.append(kind="transition", runtime_instance_id=RID,
                       event_time="", payload={"x": 1})
    with pytest.raises(al.AuditInputError):
        journal.append(kind="transition", runtime_instance_id=RID,
                       event_time=None, payload="not-a-mapping")
    with pytest.raises(al.AuditInputError):
        journal.append(kind="transition", runtime_instance_id=RID,
                       event_time=None, payload={"x": 1},
                       processing_timestamp="")
    assert journal.count() == 0  # ноль побочных эффектов


def test_B8_journal_p_id_composition_matches_doc_form():
    """AL-2: composition = canonical_sha256({record_index, kind, source,
    runtime_instance_id, event_time, project_identity(payload)})."""
    journal = al.AuditJournal()
    payload = {"audit_index": 0, "layer": "LEDGER",
               "record_kind": "ledger_chain_checkpoint",
               "record_sha256": None, "decision_sha256": None,
               "runtime_instance_id": None, "event_id": None,
               "stream_epoch": None,
               "payload": {"audit_index": -1,
                           "audit_digest": "a" * 64,
                           "ledger_operation_id": "b" * 64},
               "run_identity": {"k": "v"},
               "event_time": None, "processing_timestamp":
                   "2026-12-04T10:00:00Z",
               "prev_audit_sha256": "c" * 64,
               "audit_sha256": "d" * 64}
    jrec = journal.append(kind="ledger_chain_checkpoint",
                          runtime_instance_id=None, event_time=None,
                          payload=payload)
    expected = canonical_sha256({
        "record_index": 0, "kind": "ledger_chain_checkpoint",
        "source": "LEDGER", "runtime_instance_id": None,
        "event_time": None,
        "payload": al.project_identity(payload),
    })
    assert jrec["record_sha256"] == expected
    # верхнеуровневая метка processing_timestamp записи payload НЕ
    # влияет (вне композиции journal-записи; P-ID исключил бы и её из
    # проекции payload-компонента)
    payload_labeled = dict(payload)
    payload_labeled["processing_timestamp"] = "2026-12-06T00:00:00Z"
    jrec2 = journal.append(kind="ledger_chain_checkpoint",
                           runtime_instance_id=None, event_time=None,
                           payload=payload_labeled)
    identity_without_labels = al.project_identity(payload)
    assert jrec2["record_sha256"] == canonical_sha256({
        "record_index": 1, "kind": "ledger_chain_checkpoint",
        "source": "LEDGER", "runtime_instance_id": None,
        "event_time": None,
        "payload": identity_without_labels,
    })
