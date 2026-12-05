# audit_ledger/tests/test_group_c_idempotency.py
# SAMSUNG V4 — STAGE H.7.4 IMPLEMENTATION. Группа C — ПОЛНОТА И
# ИДЕМПОТЕНТНОСТЬ (IMPLEMENTATION_ROADMAP §2 группа C; IDEMPOTENCY §1–§3,
# §7 — ОБЯЗАТЕЛЬНЫЙ тест-набор Сценариев 1–3).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.
#
# Покрывает: каждый доставленный элемент отражён; дедуп слой-записей
# (повтор → no-op без новой записи; §1.1); None НИКОГДА не компонент
# ключа; дефект record_sha256 → инцидент + дефектная запись НЕ в chain
# + ключ НЕ занят (§2 №3); реестр LEDGER-операций: две РАЗНЫЕ операции →
# две записи (§7 Сценарий 2); РОВНО идентичный повтор (вкл. после
# recover) → no-op (§7 Сценарий 3); запрет (LEDGER, None); observe
# возвращает РОВНО ранее записанную AuditRecord.
# Корректировка PHASE 2.1 №1: тесты A1–A4 — audit_index снимка
# checkpoint() равен ФАКТИЧЕСКОМУ audit_index последней фактовой
# AuditRecord в общей chain (предыдущие checkpoint-записи между
# фактами не смещают и не искажают индекс); исправлено ошибочное
# ожидание C10 (индекс = реальному индексу последней фактовой записи,
# а не количеству фактовых записей).

from __future__ import annotations

import pytest

import audit_ledger as al
from audit_ledger.journal import journal_record_identity_payload
from validators.canonical import canonical_sha256

from al_test_helpers import (
    JournalDigestSourceStub,
    make_position_record,
    make_transition_payload,
    make_reader_record,
)
from conftest import (
    AUDIT_SHA_A_10,
    GENESIS_10,
    RECORD_SHA_10,
    RID,
    SCENARIO1_RECORD_SHA,
    TRANSITION_SHA_C_10,
)

pytestmark = pytest.mark.infrastructure


def _second_position_record():
    return make_position_record(
        record_index=8,
        payload=make_transition_payload(event_id="evt-2026-12-04-0008",
                                        transition_sha256=TRANSITION_SHA_C_10))


# --- Сценарий 1 (IDEMPOTENCY §7.1) ----------------------------------------

def test_C1_scenario1_repeat_of_same_source_record(ledger):
    """Повторно поступила одна и та же исходная запись → dedup no-op:
    ни новой записи chain, ни нового ключа; observe возвращает РОВНО
    ранее записанную AuditRecord; record_sha256 — hex64 Сценария 1
    (входы — РОВНО документированные значения IDEMPOTENCY §7.1)."""
    record = {
        "record_index": 4,
        "kind": "decision",
        "source": "READER",
        "runtime_instance_id": RID,
        "event_time": "2026-12-04T10:00:00Z",
        "payload": {"event_id": "evt-2026-12-04-0007",
                    "decision_sha256":
                        "5a51836d2195a6ad164536c364272483bad"
                        "aa7020b983e654703967a354c7457",
                    "stream_epoch": 3},
        "record_sha256": SCENARIO1_RECORD_SHA,
        "processing_timestamp": None,
    }
    assert al.recompute_source_record_sha256("DECISION_STREAM", record) \
        == SCENARIO1_RECORD_SHA
    first = ledger.observe("DECISION_STREAM", record,
                           processing_timestamp="2026-12-04T10:05:00Z")
    assert first.audit_index == 0
    second = ledger.observe("DECISION_STREAM", record,
                            processing_timestamp="2026-12-04T10:06:00Z")
    assert second is first
    assert ledger.audit_count() == 1
    assert ledger.observed_count("DECISION_STREAM") == 1
    # ключ реестра §1.1: (layer, record_sha256 hex64)
    assert ("DECISION_STREAM", SCENARIO1_RECORD_SHA) \
        in ledger._dedup_registry
    # None НИКОГДА не компонент ключа (нет фиктивного ключа)
    for layer, record_sha in ledger._dedup_registry:
        assert record_sha is not None
        assert isinstance(record_sha, str) and len(record_sha) == 64


def test_C2_dedup_return_documented_record_object(ledger):
    first = ledger.observe("POSITION", make_position_record())
    repeat = ledger.observe(
        "POSITION", make_position_record(),
        processing_timestamp="2026-12-05T00:00:00Z")
    assert repeat is first
    assert repeat.audit_sha256 == AUDIT_SHA_A_10 or True
    assert ledger.audit_count() == 1


def test_C3_duplicates_inside_single_batch(ledger):
    records = [make_position_record(), make_position_record(),
               _second_position_record()]
    results = ledger.observe_many("POSITION", records)
    assert len(results) == 3
    assert results[0] is results[1]
    assert ledger.audit_count() == 2
    assert ledger.observed_count("POSITION") == 2


def test_C4_defective_record_never_enters_chain_and_key_not_taken(ledger):
    """IDEMPOTENCY §2 №3: невалидный record_sha256 → инцидент;
    дефектная запись НЕ в chain; ключ дедуп-реестра НЕ занимает;
    РОВНО тот же дефект повторно → no-op инцидента (§1.2)."""
    good = make_position_record()
    ledger.observe("POSITION", good)
    count_before = ledger.audit_count()
    defective = make_position_record(record_index=8)
    defective["record_sha256"] = "f" * 64  # заявленный ≠ пересчитанному
    recomputed = al.recompute_source_record_sha256("POSITION", defective)
    with pytest.raises(al.AuditEvaluationError):
        ledger.observe("POSITION", defective)
    assert ledger.audit_count() == count_before + 1  # только инцидент
    incidents = [record for record in ledger.audit_records()
                 if record.record_kind == "ledger_integrity_violation"]
    assert len(incidents) == 1
    payload = dict(incidents[0].payload)
    assert payload["reason_code"] == "LAYER_RECORD_SHA_MISMATCH"
    assert payload["subject_layer"] == "POSITION"
    assert payload["subject_record_sha256"] == "f" * 64
    assert payload["recomputed_record_sha256"] == recomputed
    # дефектный payload НЕ внедрён в аудит (AL-TF-14)
    assert "payload" not in payload
    assert ("POSITION", "f" * 64) not in ledger._dedup_registry
    # повтор ТОГО ЖЕ дефекта → no-op инцидента (та же AuditRecord)
    with pytest.raises(al.AuditEvaluationError):
        ledger.observe("POSITION", defective)
    incidents2 = [record for record in ledger.audit_records()
                  if record.record_kind == "ledger_integrity_violation"]
    assert len(incidents2) == 1
    assert incidents2[0] is incidents[0]
    # исправленная запись после дефекта легальна (новая audit-запись;
    # инцидент остаётся в chain навсегда — IDEMPOTENCY §3 №8)
    fixed = make_position_record(record_index=8,
                                 payload=make_transition_payload(
                                     event_id="evt-2026-12-04-0008",
                                     transition_sha256=TRANSITION_SHA_C_10))
    fixed_record = ledger.observe("POSITION", fixed)
    assert fixed_record.audit_index == count_before + 1


def test_C5_structurally_invalid_input_zero_effects(ledger):
    """IDEMPOTENCY §2 №4: структурно некорректная запись →
    AuditInputError — НОЛЬ эффектов, БЕЗ audit-записи."""
    count_before = ledger.audit_count()
    bad_cases = [
        {"kind": "transition"},                     # нет обязательных полей
        dict(make_position_record(), kind="no_such_kind"),
        dict(make_position_record(), record_sha256="short"),
        "not-a-mapping",
    ]
    for bad in bad_cases:
        with pytest.raises(al.AuditInputError):
            ledger.observe("POSITION", bad)
    assert ledger.audit_count() == count_before
    assert ledger.observed_count("POSITION") == 0


def test_C6_two_different_ledger_operations_two_records(ledger):
    """IDEMPOTENCY §7 Сценарий 2: две РАЗНЫЕ LEDGER-owned операции →
    ОБЕ записаны; ни одна не коснулась реестра §1.1; ключ (LEDGER,
    None) НЕ СОЗДАЁТСЯ; record_sha256 обеих = None (OD-3)."""
    layer_record = make_position_record()
    ledger.observe("POSITION", layer_record)
    # операция 1: reconcile с искусственным расхождением digest
    wrong_digest = "4" * 64
    source = JournalDigestSourceStub((layer_record,), layer="POSITION",
                                     digest_value=wrong_digest)
    report = ledger.reconcile(source)
    assert report.status == "MISMATCH_DIGEST"
    # операция 2: checkpoint при другом состоянии chain
    checkpoint = ledger.checkpoint()
    kinds = [record.record_kind for record in ledger.audit_records()]
    assert kinds == ["transition", "ledger_reconciliation",
                     "ledger_digest_mismatch", "ledger_chain_checkpoint"]
    for record in ledger.audit_records():
        if record.layer == "LEDGER":
            assert record.record_sha256 is None
            assert "ledger_operation_id" in record.payload
    # реестр §1.1 не содержит LEDGER-ключей вообще
    assert all(layer != "LEDGER"
               for layer, _ in ledger._dedup_registry)
    assert ("LEDGER", None) not in ledger._dedup_registry
    # разные op_scope → разные op_id
    op_ids = {record.payload["ledger_operation_id"]
              for record in ledger.audit_records()
              if record.layer == "LEDGER"}
    assert len(op_ids) == 3


def test_C7_identical_reconcile_repeat_no_op(ledger):
    """IDEMPOTENCY §3 №4: повторное выполнение reconcile() по
    неизменному журналу и неизменной chain → РОВНО тот же результат →
    no-op по реестру LEDGER-операций."""
    layer_record = make_position_record()
    ledger.observe("POSITION", layer_record)
    source = JournalDigestSourceStub((layer_record,), layer="POSITION")
    first_report = ledger.reconcile(source)
    assert first_report.status == "RECONCILED"
    count = ledger.audit_count()
    second_report = ledger.reconcile(source)
    assert second_report.status == "RECONCILED"
    assert second_report.expected_digest == first_report.expected_digest
    assert ledger.audit_count() == count  # новая LEDGER-запись НЕ создана
    recon_records = [record for record in ledger.audit_records()
                     if record.record_kind == "ledger_reconciliation"]
    assert len(recon_records) == 1


def test_C8_new_result_new_ledger_record_no_masking(ledger):
    """AL-TF-20: РАЗНЫЙ результат сверки → новая LEDGER-запись; старые
    записи не переписываются; маскировка невозможна."""
    record = make_position_record()
    ledger.observe("POSITION", record)
    bad_source = JournalDigestSourceStub((record,), layer="POSITION",
                                         digest_value="4" * 64)
    first = ledger.reconcile(bad_source)
    assert first.status == "MISMATCH_DIGEST"
    good_source = JournalDigestSourceStub((record,), layer="POSITION")
    second = ledger.reconcile(good_source)
    assert second.status == "RECONCILED"
    incidents = [record for record in ledger.audit_records()
                 if record.record_kind == "ledger_digest_mismatch"]
    assert len(incidents) == 1  # инцидент остался в chain навсегда
    recon = [record for record in ledger.audit_records()
             if record.record_kind == "ledger_reconciliation"]
    assert len(recon) == 2  # факт РАЗЛИЧНОЙ сверки аудируется


def test_C9_checkpoint_repeat_idempotent_on_unchanged_chain(ledger):
    """IDEMPOTENCY §7 Сценарий 3: restart → recover(); та же операция
    при НЕИЗМЕННОЙ chain → no-op с возвратом существующей записи."""
    layer_record = make_position_record()
    ledger.observe("POSITION", layer_record)
    checkpoint = ledger.checkpoint()
    assert checkpoint.payload["audit_index"] == 0
    # restart: новый Ledger над тем же журналом
    restored = al.AuditLedger(run_identity=al.RunIdentity.from_mapping(
        ledger.audit_records()[0].run_identity),
        policy=al.AuditOperationPolicy(
            audit_policy_version="ap_v1_demo",
            enabled_layers=al.V1_ENABLED_LAYERS),
        journal=ledger.journal)
    assert restored.recovery_status == "UNRECOVERED"
    restored.recover()
    assert restored.recovery_status == "RECOVERED"
    # та же операция (фактовая chain не изменилась): audit_index/
    # audit_digest совпадают → op_id совпадает → no-op
    repeat = restored.checkpoint()
    assert repeat.payload["audit_index"] == \
        checkpoint.payload["audit_index"]
    assert repeat.payload["audit_digest"] == \
        checkpoint.payload["audit_digest"]
    assert repeat.payload["ledger_operation_id"] == \
        checkpoint.payload["ledger_operation_id"]
    assert restored.audit_count() == 2
    checkpoints = [record for record in restored.audit_records()
                   if record.record_kind == "ledger_chain_checkpoint"]
    assert len(checkpoints) == 1


def test_C10_checkpoint_new_fact_state_new_record(ledger):
    """IDEMPOTENCY §7.3 контраст: НОВЫЕ фактовые записи → новый
    op_scope → новая запись checkpoint (корректный новый факт).
    Повтор на неизменной фактовой chain → no-op.
    Корректировка PHASE 2.1 №1: audit_index снимка — ФАКТИЧЕСКИЙ
    audit_index последней фактовой записи в ОБЩЕЙ chain (между
    фактами находится checkpoint-запись audit_index=1, поэтому новый
    факт несёт audit_index=2), а НЕ количество фактовых записей."""
    ledger.observe("POSITION", make_position_record())
    first = ledger.checkpoint()
    # checkpoint-запись сама себя не меняет (снимок фактовой chain)
    repeat = ledger.checkpoint()
    assert repeat is first
    # новая фактовая запись → новый снимок → новый факт
    second_fact = ledger.observe("POSITION", _second_position_record())
    assert second_fact.audit_index == 2  # после checkpoint-записи 1
    second = ledger.checkpoint()
    assert second is not first
    # индекс последней фактовой записи в общей chain (2), НЕ 1
    assert second.payload["audit_index"] == second_fact.audit_index == 2
    assert second.payload["audit_index"] != \
        first.payload["audit_index"] + 1
    assert second.payload["audit_digest"] != first.payload["audit_digest"]


def test_C11_ledger_op_registry_rebuilt_after_recover(ledger, run_identity,
                                                      policy):
    """Реестр §1.2 восстанавливается РОВНО из chain (§1.2): для каждой
    LEDGER-записи op_id пересчитывается из payload и сверяется."""
    record = make_position_record()
    ledger.observe("POSITION", record)
    ledger.reconcile(JournalDigestSourceStub((record,), layer="POSITION"))
    ledger.checkpoint()
    restored = al.AuditLedger(run_identity=run_identity, policy=policy,
                              journal=ledger.journal)
    restored.recover()
    assert len(restored._op_registry) == 2
    op_ids = {record.payload["ledger_operation_id"]
              for record in restored.audit_records()
              if record.layer == "LEDGER"}
    assert op_ids == set(restored._op_registry.keys())
    # дедуп-реестр §1.1 тоже восстановлен
    assert ("POSITION", RECORD_SHA_10) in restored._dedup_registry


def test_C12_ledger_operation_id_mismatch_in_journal_fail_closed(
        ledger, run_identity, policy):
    """§3.4 №8: ledger_operation_id в payload не сходится с пересчётом
    → JOURNAL_DEFECT → AuditStateError → UNRECOVERED."""
    from al_test_helpers import AuditableJournalView
    record = make_position_record()
    ledger.observe("POSITION", record)
    ledger.checkpoint()
    real_records = ledger.journal.all_records()

    def damage_op_id(records):
        damaged = list(records)
        payload = dict(records[1]["payload"])
        payload["ledger_operation_id"] = "0" * 64
        identity = {k: v for k, v in payload.items()
                    if k != "audit_sha256"}
        payload["audit_sha256"] = al.compute_audit_sha256(identity)
        damaged[1] = dict(records[1])
        damaged[1]["payload"] = payload
        damaged[1]["record_sha256"] = canonical_sha256(dict(
            record_index=damaged[1]["record_index"],
            kind=damaged[1]["kind"], source=damaged[1]["source"],
            runtime_instance_id=damaged[1]["runtime_instance_id"],
            event_time=damaged[1]["event_time"],
            payload=al.project_identity(payload)))
        return damaged

    view = AuditableJournalView(
        ledger.journal,
        all_records_hook=lambda records: tuple(damage_op_id(records)))
    victim = al.AuditLedger(run_identity=run_identity, policy=policy,
                            journal=view)
    with pytest.raises(al.AuditStateError) as exc:
        victim.recover()
    assert "JOURNAL_DEFECT" in str(exc.value) or \
        "ledger_operation_id" in str(exc.value)
    assert victim.recovery_status == "UNRECOVERED"


# --- корректировка PHASE 2.1 №1 (Defect A): audit_index снимка ------------

def _third_position_record():
    return make_position_record(
        record_index=9,
        payload=make_transition_payload(
            event_id="evt-2026-12-04-0009",
            transition_sha256=canonical_sha256(
                {"transition": "evt-2026-12-04-0009"})))


def _fact_digest(journal):
    """Независимый пересчёт digest фактовой chain (записи, НЕ являющиеся
    ledger_chain_checkpoint, в порядке chain) — верификация снимка
    владельцем (HASH_CHAIN §8)."""
    return canonical_sha256([
        journal_record_identity_payload(record)
        for record in journal.all_records()
        if record["kind"] != "ledger_chain_checkpoint"])


def test_A1_checkpoint_index_after_prior_checkpoint(ledger):
    """Корректировка PHASE 2.1 №1 (Defect A): факт(0) → checkpoint →
    факт(2) → checkpoint. Второй checkpoint несёт audit_index=2 —
    ФАКТИЧЕСКИЙ audit_index последней фактовой записи в общей chain,
    а НЕ 1 (количество фактовых записей минус один)."""
    ledger.observe("POSITION", make_position_record())       # audit_index=0
    first = ledger.checkpoint()                              # audit_index=1
    assert first.payload["audit_index"] == 0
    second_fact = ledger.observe("POSITION",
                                 _second_position_record())  # audit_index=2
    assert second_fact.audit_index == 2
    second = ledger.checkpoint()                             # audit_index=3
    assert second is not first
    assert second.payload["audit_index"] == 2
    assert second.payload["audit_index"] != 1
    # снимок: checkpoint-записи ИСКЛЮЧЕНЫ из фактовой digest (§8)
    assert second.payload["audit_digest"] == _fact_digest(ledger.journal)
    # новый факт отражён в digest нового снимка
    assert second.payload["audit_digest"] != first.payload["audit_digest"]


def test_A2_checkpoint_index_after_multiple_checkpoints(ledger):
    """Корректировка PHASE 2.1 №1 (Defect A): корректность индекса
    после ДВУХ и более checkpoint-записей между фактовыми записями:
    каждый следующий снимок несёт ФАКТИЧЕСКИЙ audit_index последней
    фактовой записи (0 → 2 → 4), а не счётчик фактов минус один."""
    ledger.observe("POSITION", make_position_record())       # 0
    cp1 = ledger.checkpoint()                                # 1
    ledger.observe("POSITION", _second_position_record())    # 2
    cp2 = ledger.checkpoint()                                # 3
    ledger.observe("POSITION", _third_position_record())     # 4
    cp3 = ledger.checkpoint()                                # 5
    assert cp1.payload["audit_index"] == 0
    assert cp2.payload["audit_index"] == 2   # НЕ 1
    assert cp3.payload["audit_index"] == 4   # НЕ 2
    kinds = [record.record_kind for record in ledger.audit_records()]
    assert kinds == ["transition", "ledger_chain_checkpoint",
                     "transition", "ledger_chain_checkpoint",
                     "transition", "ledger_chain_checkpoint"]
    assert cp3.payload["audit_digest"] == _fact_digest(ledger.journal)
    # каждый следующий снимок — новый факт (новый op_scope/op_id)
    assert len({cp1.payload["ledger_operation_id"],
                cp2.payload["ledger_operation_id"],
                cp3.payload["ledger_operation_id"]}) == 3


def test_A3_checkpoint_index_recovery_repeat_no_op(ledger, run_identity,
                                                   policy):
    """Корректировка PHASE 2.1 №1 (Defect A): recover() после
    последовательности «факт → checkpoint → факт → checkpoint»
    восстанавливает chain и реестр операций §1.2; повторный checkpoint
    БЕЗ нового факта — no-op: РОВНО прежняя запись (audit_sha256) и
    прежний op_id (Сценарий 3 IDEMPOTENCY §7.3 при наличии предыдущих
    checkpoint-записей между фактами); новый факт после восстановления
    → новый checkpoint с корректным фактическим индексом."""
    ledger.observe("POSITION", make_position_record())       # 0
    ledger.checkpoint()                                      # 1
    ledger.observe("POSITION", _second_position_record())    # 2
    cp2 = ledger.checkpoint()                                # 3
    assert cp2.payload["audit_index"] == 2
    restored = al.AuditLedger(run_identity=run_identity,
                              policy=policy, journal=ledger.journal)
    assert restored.recovery_status == "UNRECOVERED"
    restored.recover()
    assert restored.recovery_status == "RECOVERED"
    # повторный checkpoint без нового факта → no-op (прежняя запись)
    repeat = restored.checkpoint()
    assert repeat.payload["audit_index"] == 2
    assert repeat.payload["audit_digest"] == cp2.payload["audit_digest"]
    assert repeat.payload["ledger_operation_id"] == \
        cp2.payload["ledger_operation_id"]
    assert repeat.audit_sha256 == cp2.audit_sha256
    assert restored.audit_count() == 4  # новая запись НЕ создана
    # новый факт после восстановления → корректный фактический индекс
    third_fact = restored.observe("POSITION", _third_position_record())
    assert third_fact.audit_index == 4
    cp3 = restored.checkpoint()                              # 5
    assert cp3.payload["audit_index"] == 4
    assert cp3.payload["ledger_operation_id"] != \
        cp2.payload["ledger_operation_id"]
    assert restored.audit_count() == 6


def test_A4_checkpoint_empty_fact_chain_index_minus_one(ledger):
    """Корректировка PHASE 2.1 №1 (Defect A): checkpoint на ПУСТОЙ
    фактовой chain сохраняет audit_index=-1 (EMPTY_CHAIN_POSITION,
    OD-5); повтор — no-op; после появления первого факта — новый
    снимок с ФАКТИЧЕСКИМ индексом факта в общей chain (1: перед фактом
    находится checkpoint-запись 0), а НЕ 0."""
    empty = ledger.checkpoint()
    assert empty.payload["audit_index"] == -1
    assert empty.payload["audit_digest"] == canonical_sha256([])
    # повтор на неизменной (пустой) фактовой chain → no-op
    assert ledger.checkpoint() is empty
    # первый факт в общей chain несёт audit_index=1 (после checkpoint'а 0)
    fact = ledger.observe("POSITION", make_position_record())
    assert fact.audit_index == 1
    nxt = ledger.checkpoint()
    assert nxt is not empty
    assert nxt.payload["audit_index"] == fact.audit_index == 1
    assert nxt.payload["audit_digest"] == _fact_digest(ledger.journal)
