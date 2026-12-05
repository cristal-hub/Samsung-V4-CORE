# audit_ledger/tests/test_group_b_reconcile.py
# SAMSUNG V4 — STAGE H.7.4 IMPLEMENTATION. Группа B — СВЕРКА DIGEST
# (IMPLEMENTATION_ROADMAP §2 группа B; HASH_CHAIN §6; OD-8/OD-9/OD-10).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.
#
# Покрывает: RECONCILED по каждому слою на РЕАЛЬНЫХ журналах (пересчёт
# ожидаемого digest РОВНО по контрактным композициям §6.1);
# digest_for(rid); искусственное расхождение → MISMATCH_DIGEST +
# ledger_digest_mismatch (Сценарий 2 IDEMPOTENCY §7 — статус/счётчики
# согласованы); MISMATCH_COUNT + ledger_completeness_violation;
# SOURCE_UNAVAILABLE (fail-closed инцидент, никакого «успеха по
# умолчанию»); digest-only H.6 DecisionJournal (ВНЕШНИЙ источник,
# layer=None/source_id, source_count из count(), observed_count=None,
# без выдуманных значений); Ledger вызывает ТОЛЬКО публичные методы.
# Корректировка PHASE 2.1 №2: тесты B1–B3 — отказ all_records() у
# РЕАЛЬНОГО журнала (слой атрибутируем по закрытому реестру имён) →
# SOURCE_UNAVAILABLE после атрибуции (отказ НЕ подменяется пустым
# журналом; никакого фиктивного доингеста/RECONCILED/MISMATCH_COUNT);
# None-результат all_records() — fail-closed AuditInputError;
# неатрибутируемый источник с отказом all_records() → AuditInputError
# с нулём побочных эффектов.

from __future__ import annotations

import pytest

import audit_ledger as al
from validators.canonical import canonical_sha256

from al_test_helpers import (
    DigestOnlySourceStub,
    JournalDigestSourceStub,
    SpyJournalDigestSource,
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
    RID_B,
    TRANSITION_SHA_C_10,
)

pytestmark = pytest.mark.infrastructure


def _second_position_record():
    return make_position_record(
        record_index=8,
        payload=make_transition_payload(event_id="evt-2026-12-04-0008",
                                        transition_sha256=TRANSITION_SHA_C_10))


def _observe_all(ledger, journal, layer, factory=None):
    records = [dict(record) for record in journal.all_records()]
    return ledger.observe_many(layer, records)


# --- RECONCILED на реальных журналах всех слоёв ---------------------------

def test_B30_reconcile_position_real_journal(ledger, position_journal):
    position_journal.append(
        kind="transition", source="SIGNAL", runtime_instance_id=RID,
        payload=make_transition_payload(),
        event_time="2026-12-04T10:00:00Z",
        processing_timestamp="2026-12-04T10:00:04Z")
    position_journal.append(
        kind="transition", source="RESET", runtime_instance_id=RID,
        payload=make_transition_payload(event_id="evt-2026-12-04-0008",
                                        transition_sha256=TRANSITION_SHA_C_10),
        event_time="2026-12-04T10:01:00Z",
        processing_timestamp="2026-12-04T10:01:04Z")
    report = ledger.reconcile(position_journal)
    assert report.layer == "POSITION"
    assert report.source_id is None
    assert report.status == "RECONCILED"
    assert report.observed_count == report.source_count == 2
    assert report.expected_digest == report.actual_digest
    assert report.actual_digest == position_journal.digest()
    # пересчёт Ledger совпадает с публичным digest источника
    assert report.expected_digest == position_journal.digest_for(RID)
    # checked_at — audit_index последней записи chain НА МОМЕНТ сверки
    # (до append LEDGER-факта сверки; AL-3)
    assert report.checked_at_audit_index == 1
    recon = [record for record in ledger.audit_records()
             if record.record_kind == "ledger_reconciliation"]
    assert len(recon) == 1
    payload = dict(recon[0].payload)
    assert payload["layer"] == "POSITION"
    assert payload["status"] == "RECONCILED"
    assert recon[0].record_sha256 is None
    assert recon[0].runtime_instance_id is None
    # digest_for(rid) scope
    report_rid = ledger.reconcile(position_journal,
                                  runtime_instance_id=RID)
    assert report_rid.status == "RECONCILED"
    assert report_rid.runtime_instance_id == RID
    assert report_rid.source_count == position_journal.count_for(RID)


def test_B31_reconcile_reader_signal_risk_real_journals(
        ledger, reader_journal, signal_journal, risk_journal):
    reader_journal.append(kind="decision", source="INLINE",
                          runtime_instance_id=RID,
                          payload={"event_id": "evt-1",
                                   "decision_sha256": DECISION_SHA_10,
                                   "stream_epoch": 3},
                          event_time="2026-12-04T10:00:00Z",
                          processing_timestamp="ts-1")
    signal_journal.append(kind="signal", runtime_instance_id=RID,
                          payload={"event_id": "evt-1",
                                   "decision_sha256": DECISION_SHA_10,
                                   "signal_sha256": "s" * 64,
                                   "stream_epoch": 3},
                          processing_timestamp="ts-2")
    risk_journal.append(kind="verdict", runtime_instance_id=RID,
                        payload={"event_id": "evt-1",
                                 "decision_sha256": DECISION_SHA_10,
                                 "verdict_sha256": "v" * 64,
                                 "stream_epoch": 3},
                        processing_timestamp="ts-3")
    for journal, layer in ((reader_journal, "DECISION_STREAM"),
                           (signal_journal, "SIGNAL"),
                           (risk_journal, "RISK")):
        report = ledger.reconcile(journal)
        assert report.layer == layer
        assert report.status == "RECONCILED"
        assert report.expected_digest == report.actual_digest
        assert report.actual_digest == journal.digest()
    # повторная сверка того же журнала — РОВНО тот же результат → no-op
    empty_report = ledger.reconcile(risk_journal)
    assert empty_report.status == "RECONCILED"
    assert empty_report.observed_count == empty_report.source_count == 1
    assert ledger.audit_count() == 6  # 3 слоя × (факт); повтор — no-op


def test_B32_reconcile_detects_tail_and_ingests(ledger, position_journal):
    """Доингест хвоста (HASH_CHAIN §6.1 шаг 1): записи источника, ещё
    не отражённые в chain, наблюдаются через observe_many."""
    position_journal.append(
        kind="transition", source="SIGNAL", runtime_instance_id=RID,
        payload=make_transition_payload(),
        event_time="2026-12-04T10:00:00Z",
        processing_timestamp="ts")
    first = ledger.reconcile(position_journal)
    assert first.observed_count == 1
    assert ledger.observed_count("POSITION") == 1
    # хвост появился
    position_journal.append(
        kind="transition", source="RESET", runtime_instance_id=RID,
        payload=_second_position_record()["payload"],
        event_time="2026-12-04T10:01:00Z",
        processing_timestamp="ts")
    second = ledger.reconcile(position_journal)
    assert second.status == "RECONCILED"
    assert second.observed_count == 2
    assert ledger.observed_count("POSITION") == 2


def test_B33_reconcile_mismatch_digest_incident(ledger):
    """IDEMPOTENCY §7 Сценарий 2: счётчики равны, digest'ы РАЗЛИЧНЫ →
    MISMATCH_DIGEST + ledger_digest_mismatch; никакого «тихого
    исправления»; op_scope несёт пару expected/actual."""
    record = make_position_record()
    ledger.observe("POSITION", record)
    source = JournalDigestSourceStub(
        (record,), layer="POSITION",
        digest_value=("c6fd03b495d895b73b2ccf9f932be3c1c48399679015679311828"
                      "ee732e7624a"))
    report = ledger.reconcile(source)
    assert report.status == "MISMATCH_DIGEST"
    assert report.observed_count == report.source_count == 1
    assert report.expected_digest != report.actual_digest
    incident = [record for record in ledger.audit_records()
                if record.record_kind == "ledger_digest_mismatch"]
    assert len(incident) == 1
    payload = dict(incident[0].payload)
    assert payload["status"] == "MISMATCH_DIGEST"
    assert payload["expected_digest"] == report.expected_digest
    assert payload["actual_digest"] == report.actual_digest
    assert payload["observed_count"] == 1
    assert payload["source_count"] == 1
    # идемпотентность инцидента: РОВНО тот же результат → no-op
    count = ledger.audit_count()
    report2 = ledger.reconcile(source)
    assert report2.status == "MISMATCH_DIGEST"
    assert ledger.audit_count() == count


def test_B34_reconcile_mismatch_count_completeness(ledger):
    """MISMATCH_COUNT: источник содержит записи, не отражённые в chain
    → ledger_completeness_violation; дайджесты фиксируются честно."""
    record = make_position_record()
    extra = _second_position_record()
    ledger.observe("POSITION", record)
    source = JournalDigestSourceStub((record, extra), layer="POSITION",
                                     count_value=2)
    report = ledger.reconcile(source)
    # хвост ДОингестится → после доингеста счётчики равны; проверяем
    # MISMATCH_COUNT искусственно: счётчик источника больше фактического
    source = JournalDigestSourceStub(
        (record, extra), layer="POSITION", count_value=3,
        digest_value=canonical_sha256([]))
    report = ledger.reconcile(source)
    assert report.status == "MISMATCH_COUNT"
    assert report.observed_count == 2
    assert report.source_count == 3
    incident = [record for record in ledger.audit_records()
                if record.record_kind == "ledger_completeness_violation"]
    assert len(incident) == 1
    payload = dict(incident[0].payload)
    assert payload["observed_count"] == 2
    assert payload["source_count"] == 3
    assert payload["expected_digest"] == report.expected_digest
    assert payload["actual_digest"] == report.actual_digest


def test_B35_reconcile_source_unavailable(ledger):
    """SOURCE_UNAVAILABLE (HASH_CHAIN §6.3): отказ публичного API
    источника → fail-closed инцидент-запись, НЕ «успех по умолчанию»;
    expected/actual/source_count — None (AL-3; None ≠ 0)."""
    record = make_position_record()
    ledger.observe("POSITION", record)
    source = JournalDigestSourceStub(
        (record,), layer="POSITION", fail_methods=("digest",))
    report = ledger.reconcile(source)
    assert report.status == "SOURCE_UNAVAILABLE"
    assert report.expected_digest is None
    assert report.actual_digest is None
    assert report.source_count is None
    assert report.observed_count == 1
    recon = [record for record in ledger.audit_records()
             if record.record_kind == "ledger_reconciliation"]
    assert len(recon) == 1
    payload = dict(recon[0].payload)
    assert payload["status"] == "SOURCE_UNAVAILABLE"
    assert payload["expected_digest"] is None
    assert payload["actual_digest"] is None
    assert payload["source_count"] is None
    # повтор недоступности при неизменной chain → no-op инцидента
    count = ledger.audit_count()
    report2 = ledger.reconcile(source)
    assert report2.status == "SOURCE_UNAVAILABLE"
    assert ledger.audit_count() == count


def test_B36_unattributable_source_zero_effects(ledger):
    """Неатрибутируемый источник (H.6-подобные записи без per-record
    record_sha256; смешанные слои; пустой набор вне реестра имён) →
    AuditInputError, ноль эффектов, retryable."""
    count = ledger.audit_count()
    h6_like = [{"kind": "decision", "decision": None,
                "runtime_instance_id": RID}]
    with pytest.raises(al.AuditInputError):
        ledger.reconcile(JournalDigestSourceStub(tuple(h6_like)))
    mixed = (make_position_record(), make_signal_record(
        __import__("signal_interpretation").SignalJournal()))
    with pytest.raises(al.AuditInputError):
        ledger.reconcile(JournalDigestSourceStub(
            tuple(mixed), layer="POSITION"))
    assert ledger.audit_count() == count
    assert ledger.observed_count("POSITION") == 0


# --- digest-only H.6 (OD-10; HASH_CHAIN §6.2) ------------------------------

def test_B37_digest_only_reconciled_real_decision_journal(
        ledger, decision_journal):
    from decision_engine import DecisionJournal
    assert isinstance(decision_journal, DecisionJournal)
    decision_journal.append({
        "kind": "decision", "decision": {"decision_sha256":
                                         DECISION_SHA_10},
        "runtime_instance_id": RID, "event_id": "evt-1",
        "event_type": None, "sequence_number": 1, "stream_epoch": 3,
        "state_version_after": 1, "result": None,
        "delivery_reason_code": None, "error": None})
    decision_journal.append({
        "kind": "reset", "decision": None,
        "runtime_instance_id": RID, "event_id": None,
        "event_type": None, "sequence_number": None, "stream_epoch": 3,
        "state_version_after": 2, "result": None,
        "delivery_reason_code": None, "error": None,
        "stream_epoch_after": 4})
    baseline = decision_journal.digest()  # владелец предоставил базлайн
    report = ledger.reconcile_digest_only(decision_journal,
                                          expected_digest=baseline)
    assert report.layer is None
    assert report.source_id == "DECISION_JOURNAL"
    assert report.status == "RECONCILED"
    assert report.expected_digest == baseline
    assert report.actual_digest == decision_journal.digest()
    assert report.observed_count is None
    assert report.source_count == decision_journal.count()
    # chain пуста на момент сверки (записи H.6 не ингестируются) →
    # маркер пустой chain −1 (OD-5: позиция «до первой записи»)
    assert report.checked_at_audit_index == -1
    recon = [record for record in ledger.audit_records()
             if record.record_kind == "ledger_reconciliation"]
    assert len(recon) == 1
    payload = dict(recon[0].payload)
    assert payload["layer"] is None
    assert payload["source_id"] == "DECISION_JOURNAL"
    assert payload["observed_count"] is None
    # записи H.6 НЕ в chain (не несут per-record record_sha256)
    for record in ledger.audit_records():
        assert record.layer != "DECISION_STREAM" or \
            record.payload.get("record_sha256") is not None


def test_B38_digest_only_mismatch_incident_and_no_masking(ledger):
    baseline = "a" * 64
    actual = "b" * 64
    source = DigestOnlySourceStub(digest_value=actual, count_value=7)
    report = ledger.reconcile_digest_only(source, expected_digest=baseline)
    assert report.status == "MISMATCH_DIGEST"
    assert report.expected_digest == baseline
    assert report.actual_digest == actual
    assert report.source_count == 7
    assert report.observed_count is None
    recon = [record for record in ledger.audit_records()
             if record.record_kind == "ledger_reconciliation"]
    mismatch = [record for record in ledger.audit_records()
                if record.record_kind == "ledger_digest_mismatch"]
    assert len(recon) == 1 and len(mismatch) == 1
    assert dict(mismatch[0].payload)["source_id"] == "DECISION_JOURNAL"
    # повтор РОВНО того же результата → no-op обеих записей
    count = ledger.audit_count()
    report2 = ledger.reconcile_digest_only(source, expected_digest=baseline)
    assert report2.status == "MISMATCH_DIGEST"
    assert ledger.audit_count() == count
    # «успешная» повторная сверка → другой op_id → НОВАЯ запись факта
    good = DigestOnlySourceStub(digest_value=baseline, count_value=7)
    report3 = ledger.reconcile_digest_only(good, expected_digest=baseline)
    assert report3.status == "RECONCILED"
    assert ledger.audit_count() == count + 1  # только факт (без инцидента)
    mismatch2 = [record for record in ledger.audit_records()
                 if record.record_kind == "ledger_digest_mismatch"]
    assert len(mismatch2) == 1  # инцидент остался (append-only)


def test_B39_digest_only_source_unavailable_and_missing_baseline(ledger):
    source = DigestOnlySourceStub(digest_value="a" * 64,
                                  fail_methods=("digest",))
    report = ledger.reconcile_digest_only(source, expected_digest="b" * 64)
    assert report.status == "SOURCE_UNAVAILABLE"
    assert report.expected_digest is None
    assert report.actual_digest is None
    assert report.source_count is None
    assert report.observed_count is None
    # отсутствие базлайна → вызов невозможен (AuditInputError, fail-closed)
    with pytest.raises(al.AuditInputError):
        ledger.reconcile_digest_only(source, expected_digest=None)
    with pytest.raises(al.AuditInputError):
        ledger.reconcile_digest_only(source, expected_digest="xyz")


def test_B40_digest_only_scope_rid(ledger):
    source = DigestOnlySourceStub(
        digest_value="a" * 64,
        digest_for_values={RID: "c" * 64},
        count_value=3, count_for_values={RID: 2})
    report = ledger.reconcile_digest_only(source, expected_digest="c" * 64,
                                          runtime_instance_id=RID)
    assert report.status == "RECONCILED"
    assert report.runtime_instance_id == RID
    assert report.actual_digest == "c" * 64
    assert report.source_count == 2


def test_B41_ledger_calls_only_public_source_methods(ledger,
                                                     position_journal):
    """S-12-зеркало: Ledger вызывает ТОЛЬКО документированные
    JournalDigestSource-методы; записи слоя не изменяются."""
    position_journal.append(
        kind="transition", source="SIGNAL", runtime_instance_id=RID,
        payload=make_transition_payload(),
        event_time="2026-12-04T10:00:00Z", processing_timestamp="ts")
    spy = SpyJournalDigestSource(position_journal)
    digest_before = position_journal.digest()
    count_before = position_journal.count()
    report = ledger.reconcile(spy)
    assert report.status == "RECONCILED"
    allowed = {"all_records", "count", "count_for", "digest", "digest_for"}
    assert set(spy.calls_seen) <= allowed
    assert position_journal.digest() == digest_before
    assert position_journal.count() == count_before


# --- корректировка PHASE 2.1 №2 (Defect B): отказ all_records() -----------

def test_B1_all_records_failure_source_unavailable(ledger,
                                                   position_journal):
    """Корректировка PHASE 2.1 №2 (Defect B): отказ all_records() у
    РЕАЛЬНОГО журнала (PositionJournal — слой атрибутируем однозначно
    по закрытому реестру имён REAL_JOURNAL_CLASS_NAMES) → статус
    SOURCE_UNAVAILABLE ПОСЛЕ атрибуции (граница №1 §8). Отказ НЕ
    подменяется пустым набором записей: никакого фиктивного доингеста
    (observe_many не вызывается), никакого ложного RECONCILED или
    MISMATCH_COUNT, никаких fabricated zero/empty значений;
    expected/actual/source_count = None (AL-3; None ≠ 0);
    observed_count — РЕАЛЬНОЕ число записей слоя, уже отражённых в
    chain; результат зафиксирован инцидент-записью ledger_
    reconciliation согласно контракту LEDGER reconciliation (§6.1);
    повтор отказа при неизменной chain → no-op (OD-15)."""
    record = make_position_record()
    ledger.observe("POSITION", record)
    # источник содержит хвост, который Ledger прочитать не может
    position_journal.append(
        kind="transition", source="SIGNAL", runtime_instance_id=RID,
        payload=make_transition_payload(event_id="evt-2026-12-04-0008",
                                        transition_sha256=TRANSITION_SHA_C_10),
        event_time="2026-12-04T10:01:00Z", processing_timestamp="ts")
    calls = []
    real_count = position_journal.count
    real_digest = position_journal.digest

    def failing_all_records():
        calls.append("all_records")
        raise RuntimeError("controlled source failure: all_records")

    def spy_count():
        calls.append("count")
        return real_count()

    def spy_digest():
        calls.append("digest")
        return real_digest()

    # контролируемый отказ ТОЛЬКО all_records() на реальном экземпляре
    # (count()/digest() доступны — отказ изолирован; подмена не
    # затрагивает проверяемую логику Ledger'а)
    position_journal.all_records = failing_all_records
    position_journal.count = spy_count
    position_journal.digest = spy_digest
    count_before = ledger.audit_count()
    report = ledger.reconcile(position_journal)
    assert report.layer == "POSITION"          # атрибуция по реестру имён
    assert report.source_id is None
    assert report.status == "SOURCE_UNAVAILABLE"
    assert report.expected_digest is None
    assert report.actual_digest is None
    assert report.source_count is None
    assert report.observed_count == 1          # реальное число в chain
    assert report.checked_at_audit_index == 0
    # никакого фиктивного доингеста и никакого ложного успеха
    assert ledger.observed_count("POSITION") == 1
    assert calls == ["all_records"]            # count()/digest() не звались
    # результат зафиксирован РОВНО одной инцидент-записью сверки
    recon = [record for record in ledger.audit_records()
             if record.record_kind == "ledger_reconciliation"]
    assert len(recon) == 1
    payload = dict(recon[0].payload)
    assert payload["layer"] == "POSITION"
    assert payload["status"] == "SOURCE_UNAVAILABLE"
    assert payload["expected_digest"] is None
    assert payload["actual_digest"] is None
    assert payload["source_count"] is None
    assert payload["observed_count"] == 1
    assert [record for record in ledger.audit_records()
            if record.record_kind in ("ledger_digest_mismatch",
                                      "ledger_completeness_violation")] == []
    assert ledger.audit_count() == count_before + 1
    # повтор отказа при неизменной chain → РОВНО тот же op_scope → no-op
    report2 = ledger.reconcile(position_journal)
    assert report2.status == "SOURCE_UNAVAILABLE"
    assert ledger.audit_count() == count_before + 1
    assert len([record for record in ledger.audit_records()
                if record.record_kind == "ledger_reconciliation"]) == 1


def test_B2_all_records_none_fail_closed(ledger, position_journal):
    """Корректировка PHASE 2.1 №2 (Defect B): all_records() вернул None
    вместо Sequence — нарушение контрактной формы входа (PUBLIC_API
    §4): fail-closed AuditInputError; None НЕ трактуется как пустой
    журнал; ноль побочных эффектов (никакой инцидент-записи сверки,
    никакого доингеста). То же для контролируемого источника вне
    реестра имён реальных журналов."""
    count_before = ledger.audit_count()
    position_journal.all_records = lambda: None
    with pytest.raises(al.AuditInputError):
        ledger.reconcile(position_journal)
    assert ledger.audit_count() == count_before
    assert ledger.observed_count("POSITION") == 0
    assert [record for record in ledger.audit_records()
            if record.record_kind == "ledger_reconciliation"] == []
    stub = JournalDigestSourceStub((), layer="POSITION")
    stub.all_records = lambda: None
    with pytest.raises(al.AuditInputError):
        ledger.reconcile(stub)
    assert ledger.audit_count() == count_before
    assert [record for record in ledger.audit_records()
            if record.record_kind == "ledger_reconciliation"] == []


def test_B3_unknown_source_all_records_failure_zero_effects(ledger):
    """Корректировка PHASE 2.1 №2 (Defect B): неатрибутируемый источник
    (имя класса вне закрытого реестра REAL_JOURNAL_CLASS_NAMES) с
    отказом all_records() → retryable AuditInputError (слой определить
    нельзя — инцидент по закрытой форме §6.2 честно не заполняется),
    НОЛЬ побочных эффектов."""
    ledger.observe("POSITION", make_position_record())
    count_before = ledger.audit_count()
    source = JournalDigestSourceStub((make_position_record(),),
                                     layer="POSITION",
                                     fail_methods=("all_records",))
    with pytest.raises(al.AuditInputError):
        ledger.reconcile(source)
    assert source.calls == ["all_records"]
    assert ledger.audit_count() == count_before
    assert ledger.observed_count("POSITION") == 1
    assert [record for record in ledger.audit_records()
            if record.record_kind == "ledger_reconciliation"] == []
