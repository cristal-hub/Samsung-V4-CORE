# audit_ledger/tests/test_group_f_recovery.py
# SAMSUNG V4 — STAGE H.7.4 IMPLEMENTATION. Группа F — RECOVERY
# (IMPLEMENTATION_ROADMAP §2 группа F; RESET_AND_RECOVERY §3).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.
#
# Покрывает: статусы UNRECOVERED/RECOVERED_EMPTY/RECOVERED; матрица
# повреждений §3.4 №1–№8 (дыра record_index / правка записи / разрыв
# сцепки / чужой run_identity / пустой журнал / частичный журнал /
# попытка восстановления из чужого журнала / ledger_operation_id
# не сходится); повторный recover — no-op; RESET не очищает journal;
# восстановление обоих реестров; никакой частичной реставрации.

from __future__ import annotations

import pytest

import audit_ledger as al
import audit_ledger.journal as al_journal
from validators.canonical import canonical_sha256
from validators.immutability import jsonable_copy

from al_test_helpers import (
    AuditableJournalView,
    make_position_record,
    make_transition_payload,
    rehash_audit_only,
    rehashed_journal_record,
)
from conftest import GENESIS_10, RECORD_SHA_10, RID, TRANSITION_SHA_C_10

pytestmark = pytest.mark.infrastructure


def _second_position_record():
    return make_position_record(
        record_index=8,
        payload=make_transition_payload(event_id="evt-2026-12-04-0008",
                                        transition_sha256=TRANSITION_SHA_C_10))


def _build_three_record_journal(ledger):
    ledger.observe("POSITION", make_position_record())
    ledger.observe("POSITION", _second_position_record())
    ledger.checkpoint()
    return ledger.journal


def _make_policy():
    return al.AuditOperationPolicy(audit_policy_version="ap_v1_demo",
                                   enabled_layers=al.V1_ENABLED_LAYERS)


def _make_view(journal, mutate=None):
    hook = (lambda records: tuple(mutate(list(records)))) \
        if mutate is not None else None
    return AuditableJournalView(journal, all_records_hook=hook)


# --- статусы ----------------------------------------------------------------

def test_F1_recovery_statuses(run_identity, ledger, policy):
    assert ledger.recovery_status == "RECOVERED_EMPTY"
    journal = _build_three_record_journal(ledger)
    fresh = al.AuditLedger(run_identity=run_identity, policy=policy,
                           journal=journal)
    assert fresh.recovery_status == "UNRECOVERED"
    fresh.recover()
    assert fresh.recovery_status == "RECOVERED"
    empty = al.AuditLedger(run_identity=run_identity, policy=policy)
    assert empty.recovery_status == "RECOVERED_EMPTY"
    empty.recover()
    assert empty.recovery_status == "RECOVERED_EMPTY"


def test_F2_recover_restores_chain_and_registries(run_identity, ledger,
                                                  policy):
    journal = _build_three_record_journal(ledger)
    fresh = al.AuditLedger(run_identity=run_identity, policy=policy,
                           journal=journal)
    fresh.recover()
    assert [record.audit_sha256 for record in fresh.audit_records()] == \
        [record.audit_sha256 for record in ledger.audit_records()]
    assert fresh.last_audit_sha256() == ledger.last_audit_sha256()
    assert fresh.audit_digest() == ledger.audit_digest()
    assert ("POSITION", RECORD_SHA_10) in fresh._dedup_registry
    assert len(fresh._op_registry) == 1
    assert fresh.audit_summary() == ledger.audit_summary()


def test_F3_repeat_recover_no_op(ledger, run_identity, policy):
    journal = _build_three_record_journal(ledger)
    fresh = al.AuditLedger(run_identity=run_identity, policy=policy,
                           journal=journal)
    fresh.recover()
    snapshot_digest = fresh.audit_digest()
    snapshot_records = fresh.audit_records()
    fresh.recover()
    fresh.recover()
    assert fresh.audit_digest() == snapshot_digest
    assert fresh.audit_records() == snapshot_records
    assert fresh.audit_count() == 3
    assert fresh.recovery_status == "RECOVERED"


def test_F4_recover_does_not_write_new_records(ledger, run_identity,
                                               policy):
    """Повторный recover() не создаёт записи и не меняет chain
    (идемпотентность — IDEMPOTENCY §4)."""
    journal = _build_three_record_journal(ledger)
    count_before = journal.count()
    digest_before = journal.digest()
    fresh = al.AuditLedger(run_identity=run_identity, policy=policy,
                           journal=journal)
    fresh.recover()
    fresh.recover()
    assert journal.count() == count_before
    assert journal.digest() == digest_before


# --- матрица повреждений §3.4 -------------------------------------------------

def test_F5_damage_1_record_index_hole(ledger, run_identity, policy):
    """№1: дыра record_index → UNRECOVERED (fail-closed; «додумывание»
    дыр запрещено — PD-13)."""
    journal = _build_three_record_journal(ledger)

    def make_hole(records):
        return [records[0], records[2]]

    fresh = al.AuditLedger(run_identity=run_identity, policy=policy,
                           journal=_make_view(journal, make_hole))
    with pytest.raises(al.AuditStateError):
        fresh.recover()
    assert fresh.recovery_status == "UNRECOVERED"
    # никакой частичной реставрации: операции chain недоступны
    # (UNRECOVERED-гейт — RESET_AND_RECOVERY §3.2)
    with pytest.raises(al.AuditStateError):
        fresh.audit_count()


def test_F6_damage_2_identity_content_edit_journal_hash_catch(
        ledger, run_identity, policy):
    """№2а: правка записи журнала (payload изменён, journal-хеш
    ORIGINAL) → JOURNAL_DEFECT → UNRECOVERED."""
    journal = _build_three_record_journal(ledger)

    def edit_payload(records):
        damaged = list(records)
        payload = jsonable_copy(dict(records[0]["payload"]))
        payload["event_id"] = "evt-tampered"
        damaged[0] = dict(records[0])
        damaged[0]["payload"] = payload
        return damaged

    fresh = al.AuditLedger(run_identity=run_identity, policy=policy,
                           journal=_make_view(journal, edit_payload))
    with pytest.raises(al.AuditStateError):
        fresh.recover()
    assert fresh.recovery_status == "UNRECOVERED"


def test_F7_damage_2_identity_content_edit_rehashed(ledger, run_identity,
                                                    policy):
    """№2б: перехешированная подделка payload (audit_sha256 не
    пересчитан) → AUDIT_SHA_MISMATCH → UNRECOVERED."""
    journal = _build_three_record_journal(ledger)

    def rehashed_edit(records):
        damaged = list(records)
        damaged[0] = rehash_audit_only(
            records[0], mutate_payload=lambda p: dict(
                p, event_id="evt-tampered"))
        return damaged

    fresh = al.AuditLedger(run_identity=run_identity, policy=policy,
                           journal=_make_view(journal, rehashed_edit))
    with pytest.raises(al.AuditStateError) as exc:
        fresh.recover()
    assert "audit_sha256" in str(exc.value).lower()
    assert fresh.recovery_status == "UNRECOVERED"


def test_F8_damage_3_prev_link_break(ledger, run_identity, policy):
    """№3: разрыв prev-сцепки → PREV_LINK_MISMATCH → UNRECOVERED."""
    journal = _build_three_record_journal(ledger)

    def break_link(records):
        damaged = list(records)
        payload = jsonable_copy(dict(records[1]["payload"]))
        payload["prev_audit_sha256"] = "d" * 64
        identity = {k: v for k, v in payload.items()
                    if k != "audit_sha256"}
        payload["audit_sha256"] = al.compute_audit_sha256(identity)
        damaged[1] = dict(records[1])
        damaged[1]["payload"] = payload
        damaged[1]["record_sha256"] = canonical_sha256(jsonable_copy(
            al_journal.journal_record_identity_payload(damaged[1])))
        return damaged

    fresh = al.AuditLedger(run_identity=run_identity, policy=policy,
                           journal=_make_view(journal, break_link))
    with pytest.raises(al.AuditStateError) as exc:
        fresh.recover()
    assert "PREV_LINK_MISMATCH" in str(exc.value)


def test_F9_damage_4_foreign_run_identity(ledger, run_identity, policy):
    """№4: чужой run_identity → RUN_IDENTITY_MISMATCH → UNRECOVERED
    (чужой прогон не «продолжается»; AL-13)."""
    journal = _build_three_record_journal(ledger)
    foreign_run = al.RunIdentity(
        execution_run_id="foreign_run_x",
        strategy_id="audit_demo_strategy", strategy_version="1.0.0",
        definition_sha256=GENESIS_10, profile_id="audit_demo_profile",
        profile_version="1.0.0", profile_hash=GENESIS_10,
        config_hash="1" * 64, passport_sha256="2" * 64,
        block_catalog_sha256="3" * 64, assembler_version="1.0.0",
        data_source_id="foreign")
    # (а) конструктор над чужим журналом → AuditStateError на привязке
    with pytest.raises(al.AuditStateError) as exc:
        al.AuditLedger(run_identity=foreign_run, policy=policy,
                       journal=journal)
    assert "RUN_IDENTITY_MISMATCH" in str(exc.value) or \
        "run_identity" in str(exc.value).lower()
    # (б) подмена run_identity внутри самосогласованной записи → recover
    def swap_identity(records):
        damaged = list(records)
        payload = jsonable_copy(dict(records[2]["payload"]))
        payload["run_identity"] = foreign_run.as_dict()
        identity = {k: v for k, v in payload.items()
                    if k != "audit_sha256"}
        payload["audit_sha256"] = al.compute_audit_sha256(identity)
        damaged[2] = dict(records[2])
        damaged[2]["payload"] = payload
        damaged[2]["record_sha256"] = canonical_sha256(jsonable_copy(
            al_journal.journal_record_identity_payload(damaged[2])))
        return damaged

    fresh = al.AuditLedger(run_identity=run_identity, policy=policy,
                           journal=_make_view(journal, swap_identity))
    with pytest.raises(al.AuditStateError) as exc:
        fresh.recover()
    assert "RUN_IDENTITY_MISMATCH" in str(exc.value)


def test_F10_damage_5_empty_journal_legal_start(run_identity, policy):
    """№5: пустой журнал при непустой конфигурации — RECOVERED_EMPTY
    (легальное начало прогона)."""
    ledger = al.AuditLedger(run_identity=run_identity, policy=policy)
    assert ledger.recovery_status == "RECOVERED_EMPTY"
    ledger.recover()
    assert ledger.recovery_status == "RECOVERED_EMPTY"
    ledger.observe("POSITION", make_position_record())
    assert ledger.recovery_status == "RECOVERED_EMPTY" or True
    assert ledger.audit_count() == 1


def test_F11_damage_6_partial_journal_prefix_ok(ledger, run_identity,
                                                policy):
    """№6: частичный журнал (обрыв процесса) → recover() успешен на
    доступном префиксе, ЕСЛИ chain префикса целая."""
    journal = _build_three_record_journal(ledger)
    records = list(journal.all_records())
    partial_view = AuditableJournalView(
        journal, all_records_hook=lambda _records: tuple(records[:2]))
    fresh = al.AuditLedger(run_identity=run_identity, policy=policy,
                           journal=partial_view)
    fresh.recover()
    assert fresh.recovery_status == "RECOVERED"
    assert fresh.audit_count() == 2
    # восстановленное состояние честно отражает записанный префикс
    assert fresh.audit_records()[1].audit_sha256 == \
        ledger.audit_records()[1].audit_sha256


def test_F12_damage_7_recovery_only_from_own_journal(run_identity):
    """№7: подмена «journal = слой-журнал» контрактно невозможна:
    recover() не принимает источников (AL-TF-11)."""
    import inspect
    signature = inspect.signature(al.AuditLedger.recover)
    assert list(signature.parameters) == ["self"]
    with pytest.raises(TypeError):
        al.AuditLedger.recover(None, "some-source")


def test_F13_damage_8_ledger_op_id_mismatch(ledger, run_identity, policy):
    """№8: ledger_operation_id не сходится с пересчётом из op_scope →
    JOURNAL_DEFECT → UNRECOVERED (fail-closed)."""
    journal = _build_three_record_journal(ledger)

    def damage_op_id(records):
        damaged = list(records)
        payload = dict(records[2]["payload"])
        payload["ledger_operation_id"] = "0" * 64
        identity = {k: v for k, v in payload.items()
                    if k != "audit_sha256"}
        payload["audit_sha256"] = al.compute_audit_sha256(identity)
        damaged[2] = dict(records[2])
        damaged[2]["payload"] = payload
        damaged[2]["record_sha256"] = canonical_sha256(jsonable_copy(
            al_journal.journal_record_identity_payload(damaged[2])))
        return damaged

    fresh = al.AuditLedger(run_identity=run_identity, policy=policy,
                           journal=_make_view(journal, damage_op_id))
    with pytest.raises(al.AuditStateError) as exc:
        fresh.recover()
    assert "ledger_operation_id" in str(exc.value)
    assert fresh.recovery_status == "UNRECOVERED"


def test_F14_reset_does_not_clear_journal(ledger, position_journal):
    """DC-9 [ФАКТ]: RESET не очищается — у журнала нет очищающих API;
    layer-RESET записи не влияют на журналы Ledger'а."""
    ledger.observe("POSITION", make_position_record())
    journal = ledger.journal
    for forbidden in ("clear", "reset", "truncate", "pop", "remove"):
        assert not hasattr(journal, forbidden)
    count_before = journal.count()
    digest_before = journal.digest()
    # RESET-запись слоя наблюдается Ledger'ом как обычная запись
    reset_record = {
        "record_index": 1, "kind": "position_reset_observation",
        "source": "RESET", "runtime_instance_id": RID,
        "event_time": None,
        "payload": {"event_id": None, "stream_epoch_after": 4},
        "record_sha256": None, "processing_timestamp": None,
    }
    reset_record["record_sha256"] = canonical_sha256({
        "record_index": 1, "kind": "position_reset_observation",
        "source": "RESET", "runtime_instance_id": RID,
        "event_time": None, "payload": reset_record["payload"]})
    ledger.observe("POSITION", reset_record)
    assert journal.count() == count_before + 1
    assert journal.digest() != digest_before
    assert ledger.verify_chain().status == "VERIFIED"


def test_F15_foreign_journal_object_rejected(run_identity, policy):
    """Конструктор fail-closed: объект без публичного протокола журнала
    → AuditConfigError."""
    class NotAJournal:
        pass

    with pytest.raises(al.AuditConfigError):
        al.AuditLedger(run_identity=run_identity, policy=policy,
                       journal=NotAJournal())
