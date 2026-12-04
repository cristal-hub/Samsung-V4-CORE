# virtual_position/tests/test_group_h3_recovery_identity.py
# SAMSUNG V4 — STAGE H7.3.1 CORRECTIVE PATCH. Группа H3 — ПУСТОЙ
# РЕЕСТР И runtime_instance_id=None (ТЗ H7.3.1 §4/§6):
#   * recovery ПУСТОГО журнала → корректное пустое начальное состояние;
#   * БЕЗ фиктивной completion-записи (никакой
#     position_recovery_completed с runtime_instance_id=None);
#   * БЕЗ выдуманного/сгенерированного runtime identity;
#   * корректное последующее bootstrap-поведение по утверждённому
#     контракту;
#   * повреждённый/некорректный журнал → fail-closed (None остаётся
#     резервом дефектов, не идентичностью реестра).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.

from __future__ import annotations

import pytest

import virtual_position as vp
import vpm_test_helpers as h

pytestmark = pytest.mark.infrastructure


def test_H3_1_empty_journal_recovery_status():
    """H3-1 (ТЗ §6): recovery пустого journal → RECOVERED_EMPTY; журнал
    остаётся пустым (никакой записи ради «завершения» recovery)."""
    journal = vp.PositionJournal()
    manager = h.make_manager(policy=h.make_policy(), journal=journal,
                             slots={"rti_h3": h.make_slot_identity()})
    assert manager.recovery_status == "RECOVERED_EMPTY"
    manager.recover()
    assert manager.recovery_status == "RECOVERED_EMPTY"
    assert journal.count() == 0  # НИ ОДНОЙ добавленной записи


def test_H3_2_no_completion_record_with_none_identity():
    """H3-2 (ТЗ §6): отсутствие runtime_instance_id=None в completion-
    записи: пустой журнал НЕ порождает position_recovery_completed; ни
    одна запись журнала не содержит runtime_instance_id=None (None —
    резерв дефектов/отсутствующей идентичности, не идентичность пустого
    реестра; ТЗ §4.1)."""
    journal = vp.PositionJournal()
    manager = h.make_manager(policy=h.make_policy(), journal=journal,
                             slots={"rti_h3": h.make_slot_identity()})
    manager.recover()
    records = list(journal.all_records())
    assert records == []
    completed = [r for r in records
                 if r["kind"] == "position_recovery_completed"]
    assert completed == []
    none_identity = [r for r in records
                     if r.get("runtime_instance_id") is None]
    assert none_identity == []


def test_H3_3_no_invented_runtime_identity():
    """H3-3 (ТЗ §6): отсутствие выдуманного runtime identity — после
    recovery пустого журнала НЕТ ни одного экземпляра/слота; снимок
    состояния не содержит никаких rid."""
    journal = vp.PositionJournal()
    manager = h.make_manager(policy=h.make_policy(), journal=journal,
                             slots={"rti_h3": h.make_slot_identity()})
    manager.recover()
    snapshot = manager.state_snapshot()
    assert snapshot["instances"] == {}
    assert snapshot["registered_slots"] == ["rti_h3"]
    assert snapshot["journal_count"] == 0
    assert manager.confirmed_watermark("rti_h3") is None
    assert manager.applied_watermark("rti_h3") is None
    assert manager.epoch_floor("rti_h3") is None
    # никакого выдуманного identity: для отсутствующего экземпляра view
    # — None (никакой фабрикации FLAT-состояния с чужой идентичностью)
    assert manager.position_view("rti_h3") is None


def test_H3_4_bootstrap_after_empty_recovery():
    """H3-4 (ТЗ §6): корректное последующее bootstrap-поведение по
    утверждённому контракту — первый advance после recovery пустого
    журнала: first-observation с нижней границей v ≥ 2; v < 2 →
    GAP_DETECTED."""
    journal = vp.PositionJournal()
    rid = "rti_h3"
    manager = h.make_manager(policy=h.make_policy(), journal=journal,
                             slots={rid: h.make_slot_identity()})
    manager.recover()
    assert manager.recovery_status == "RECOVERED_EMPTY"
    with pytest.raises(vp.PositionStateError) as exc:
        manager.advance(rid, 1, 1)  # ниже нижней границы bootstrap
    assert exc.value.reason == "GAP_DETECTED"
    manager.advance(rid, 1, 2)  # нижняя граница принята
    assert manager.confirmed_watermark(rid) == (1, 2)
    # подтверждение журналировано (H7.3.1 ТЗ §2); отклонённый advance
    # оставил только protocol_violation (не advance_confirmation)
    kinds = [r["kind"] for r in journal.all_records()]
    assert kinds == ["protocol_violation", "advance_confirmation"]


def test_H3_5_damaged_journal_fail_closed(slot_identity):
    """H3-5 (ТЗ §6.5): повреждённый/некорректный журнал — отсутствие
    identity обрабатывается fail-closed: (а) подмена payload →
    record_sha256-невязка → UNRECOVERED; (б) advance_confirmation без
    runtime_instance_id → UNRECOVERED (None не становится допустимой
    идентичностью)."""
    rid = "rti_h3"
    # (а) подмена payload записи
    manager = h.make_manager(policy=h.make_policy(),
                             slots={rid: slot_identity})
    manager.advance(rid, 1, 2)
    records = list(manager.journal.all_records())
    from validators.immutability import deep_freeze, jsonable_copy
    damaged = vp.PositionJournal()
    tampered = dict(jsonable_copy(dict(records[0])))
    payload = dict(tampered["payload"])
    payload["state_version"] = 99
    tampered["payload"] = payload
    damaged.append(tampered["kind"], tampered["source"],
                   tampered["runtime_instance_id"], payload,
                   event_time=tampered["event_time"])
    manager2 = h.make_manager(policy=h.make_policy(), journal=damaged,
                              slots={rid: slot_identity})
    with pytest.raises(vp.PositionStateError):
        manager2.recover()
    assert manager2.recovery_status == "UNRECOVERED"
    # (б) некорректная запись без runtime identity (None) — fail-closed
    no_identity = vp.PositionJournal()
    no_identity.append("advance_confirmation", "PROTOCOL", None,
                       {"stream_epoch": 1, "state_version": 2,
                        "watermark_after": {"applied": None,
                                            "confirmed": [1, 2],
                                            "reset_version_anchor": None}})
    manager3 = h.make_manager(policy=h.make_policy(), journal=no_identity,
                              slots={rid: slot_identity})
    with pytest.raises(vp.PositionStateError):
        manager3.recover()
    assert manager3.recovery_status == "UNRECOVERED"
    assert manager3.confirmed_watermark(rid) is None


def test_H3_6_recovery_completed_records_carry_real_identity(vpm_env):
    """H3-6: для НЕпустого журнала completion-записи создаются только с
    достоверными runtime_instance_id записей (per-rid; никакой
    None-идентичности); digest-якорь присутствует."""
    import h71_test_fixtures as h71f
    rid = vpm_env.rid
    manager = vpm_env.manager
    manager.advance(rid, 1, 2)
    manager2 = h.make_manager(policy=h.make_policy(),
                              journal=manager.journal,
                              slots={rid: h.make_slot_identity()})
    manager2.recover()
    completed = [r for r in manager2.journal.all_records()
                 if r["kind"] == "position_recovery_completed"]
    assert len(completed) == 1
    assert completed[0]["runtime_instance_id"] == rid
    payload = completed[0]["payload"]
    # digest-якорь вычислен от журнала ДО completion-записи
    # (recovered_records == число записей на момент recover())
    assert payload["recovered_records"] == 1
    from validators.canonical import canonical_sha256
    from virtual_position.journal import record_identity_payload
    from validators.immutability import jsonable_copy
    pre_records = [r for r in manager2.journal.all_records()
                   if r["kind"] != "position_recovery_completed"]
    expected_anchor = canonical_sha256([
        jsonable_copy(record_identity_payload(r)) for r in pre_records])
    assert payload["digest_anchor"] == expected_anchor
    assert payload["recovery_status"] == "RECOVERED"
    notice = h71f.make_reset_notice(vpm_env.entry_env,
                                    stream_epoch_after=2,
                                    state_version_after=10)
    # журнал дополнялся completion-записью; исходный manager продолжает
    # работать (append-only не нарушен)
    manager.on_reset(notice)
    assert manager.epoch_floor(rid) == 2
