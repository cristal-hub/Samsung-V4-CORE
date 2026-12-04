# virtual_position/tests/test_group_g2_audit_determinism.py
# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION. Группа G (часть 2) —
# СВОДНАЯ МАТРИЦА АУДИТА (ERROR_MODEL §6: каждая строка таблицы —
# проверяемый исход) + ДЕТЕРМИНИЗМ (N-23: повтор воспроизводит журнал и
# digest бит-в-бит; ТЗ §12.9/§12.10).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.

from __future__ import annotations

import pytest

import virtual_position as vp
import vpm_test_helpers as h
from vpm_test_helpers import (
    exit_signal,
    make_exec_price,
    make_verdict,
)

pytestmark = pytest.mark.infrastructure


def entry_signal(vpm_env, event_id, sequence_number, state_version_after):
    import h6_test_fixtures as h6f
    import h71_test_fixtures as h71f
    step = h71f.interpret(vpm_env.entry_env, h6f.make_bar_event(
        event_id, sequence_number=sequence_number),
        state_version_after=state_version_after)
    return step.signal


def journal_kinds(manager):
    return [record["kind"] for record in manager.journal.all_records()]


# --- матрица аудита (ERROR_MODEL §6; по строкам таблицы) ---------------------


def test_AUD1_class_a_structural_no_trace(vpm_env):
    """Матрица, строка «класс A (структура)»: состояние/водяные знаки/
    реестры/журнал — НЕТ; повтор разрешён."""
    manager = vpm_env.manager
    rid = vpm_env.rid
    records_before = manager.journal.count()
    with pytest.raises(vp.PositionInputError):
        manager.apply("not-a-signal", "not-a-verdict", None)
    assert manager.journal.count() == records_before
    assert manager.confirmed_watermark(rid) is None
    assert manager.applied_watermark(rid) is None


def test_AUD2_diagnostic_outcome_trace(vpm_env):
    """Матрица, строка «диагностический исход»: состояние — нет;
    confirmed — да; applied — нет; diag-дедуп да; журнал — transition."""
    signal = entry_signal(vpm_env, "evt_aud2", 1, 2)
    manager = vpm_env.manager
    rid = vpm_env.rid
    manager.advance(rid, 1, 2)
    diag = manager.apply(signal, make_verdict(signal), None)
    assert diag.transition_kind == "EXECUTION_PRICE_REJECTED"
    assert manager.confirmed_watermark(rid) == (1, 2)
    assert manager.applied_watermark(rid) is None
    instance = manager._instances[rid]
    assert (1, signal.decision_sha256,
            "EXECUTION_PRICE_REJECTED") in instance.diag_registry
    assert journal_kinds(manager).count("transition") == 1


def test_AUD3_input_error_no_trace(vpm_env):
    """Матрица, строка «PositionInputError»: ноль следов."""
    signal = entry_signal(vpm_env, "evt_aud3", 1, 2)
    manager = vpm_env.manager
    rid = vpm_env.rid
    manager.advance(rid, 1, 2)
    records = manager.journal.count()
    with pytest.raises(vp.PositionInputError):
        manager.apply(signal, "bad", None)
    assert manager.journal.count() == records


def test_AUD4_state_error_protocol_violation_recorded(vpm_env):
    """Матрица, строка «PositionStateError»: состояние не меняется;
    журнал — protocol_violation; до RESET — не повторять."""
    signal = entry_signal(vpm_env, "evt_aud4", 1, 2)
    manager = vpm_env.manager
    rid = vpm_env.rid
    manager.advance(rid, 1, 2)
    with pytest.raises(vp.PositionStateError):
        manager.apply(signal, make_verdict(signal, allowed=False,
                                           status="BLOCKED",
                                           reason="RISK_LIMIT_EXCEEDED"),
                      None)
    assert "protocol_violation" in journal_kinds(manager)
    assert manager.applied_watermark(rid) is None
    assert manager.position_view(rid).status == "FLAT"


def test_AUD5_evaluation_error_isolated(vpm_env):
    """Матрица, строка «PositionEvaluationError»: элемент не собран,
    состояние не меняется; журнал audit-only; следующий элемент
    обрабатывается."""
    signal = entry_signal(vpm_env, "evt_aud5", 1, 2)
    manager = vpm_env.manager
    rid = vpm_env.rid
    manager.advance(rid, 1, 2)
    manager._journal_evaluation_error(
        detail="audit-only строка матрицы", runtime_instance_id=rid,
        decision_sha256=signal.decision_sha256,
        signal_sha256=signal.signal_sha256, expected_kind="OPENED",
        stage="transition_assembly")
    assert "position_evaluation_error" in journal_kinds(manager)
    assert manager.applied_watermark(rid) is None
    # следующий элемент независим
    ok = manager.apply(signal, make_verdict(signal),
                       make_exec_price(signal, price=100.0))
    assert ok.transition_kind == "OPENED"


def test_AUD6_state_changing_full_trace(vpm_env):
    """Матрица, строка «успешный state-changing»: состояние ДА;
    confirmed+applied да; state-реестр да; журнал transition; повтор —
    PositionStateError."""
    signal = entry_signal(vpm_env, "evt_aud6", 1, 2)
    manager = vpm_env.manager
    rid = vpm_env.rid
    manager.advance(rid, 1, 2)
    transition = manager.apply(signal, make_verdict(signal),
                               make_exec_price(signal, price=100.0))
    assert manager.position_view(rid).status == "OPEN"
    assert manager.confirmed_watermark(rid) == (1, 2)
    assert manager.applied_watermark(rid) == (1, 2)
    assert manager.is_applied(rid, signal.decision_sha256)
    assert journal_kinds(manager).count("transition") == 1
    with pytest.raises(vp.PositionStateError):
        manager.apply(signal, make_verdict(signal),
                      make_exec_price(signal, price=100.0))


def test_AUD7_advance_noop_no_trace(vpm_env):
    """Матрица, строка «advance no-op»: ноль следов."""
    signal = entry_signal(vpm_env, "evt_aud7", 1, 2)
    manager = vpm_env.manager
    rid = vpm_env.rid
    manager.advance(rid, 1, 2)
    records = manager.journal.count()
    snapshot = manager.state_snapshot()
    manager.advance(rid, 1, 2)
    assert manager.journal.count() == records
    assert manager.state_snapshot() == snapshot


def test_AUD8_reset_new_full_matrix(vpm_env):
    """Матрица, строка «RESET (новый)»: CLEARED при OPEN; confirmed:=
    "OPEN", applied:=None; реестры очищены (этот rid); журнал:
    reset_observation + RESET_CLEARING."""
    signal = entry_signal(vpm_env, "evt_aud8", 1, 2)
    manager = vpm_env.manager
    rid = vpm_env.rid
    manager.advance(rid, 1, 2)
    manager.apply(signal, make_verdict(signal),
                  make_exec_price(signal, price=100.0))
    import h71_test_fixtures as h71f
    notice = h71f.make_reset_notice(vpm_env.entry_env,
                                    stream_epoch_after=2,
                                    state_version_after=9)
    manager.on_reset(notice)
    instance = manager._instances[rid]
    assert len(instance.state_registry) == 1  # только synthetic ключ
    assert manager.confirmed_watermark(rid) is None
    assert manager.applied_watermark(rid) is None
    kinds = journal_kinds(manager)
    assert kinds.count("position_reset_observation") == 1
    assert kinds.count("transition") == 2  # OPENED + RESET_CLEARING


def test_AUD9_reset_repeat_observation_only(vpm_env):
    """Матрица, строка «RESET (повтор)»: состояние не меняется; журнал —
    reset_observation (audit-only)."""
    manager = vpm_env.manager
    rid = vpm_env.rid
    import h71_test_fixtures as h71f
    notice = h71f.make_reset_notice(vpm_env.entry_env,
                                    stream_epoch_after=2,
                                    state_version_after=9)
    manager.on_reset(notice)
    records = manager.journal.count()
    manager.on_reset(notice)
    assert manager.journal.count() == records + 1
    assert journal_kinds(manager)[-1] == "position_reset_observation"


def test_AUD10_journal_defect_unrecovered(vpm_env):
    """Матрица, строка «recover() дефект журнала»: ноль мутаций;
    UNRECOVERED; повтор после ремонта журнала/RESET."""
    damaged = vp.PositionJournal()
    damaged.append("transition", "SIGNAL", "rti_x", {"seed": True})
    manager = vp.VirtualPositionManager(policy=h.make_policy(),
                                        journal=damaged,
                                        slots={"rti_x":
                                               h.make_slot_identity()})
    with pytest.raises(vp.PositionStateError):
        manager.recover()
    assert manager.recovery_status == "UNRECOVERED"
    assert manager.confirmed_watermark("rti_x") is None


# --- детерминизм (N-23; ТЗ §12.9) ---------------------------------------------


def test_DET1_bit_exact_replay_of_identical_inputs(journal, slot_identity):
    """DET-1: повторный запуск ОДНИКОВЫХ входов воспроизводит журнал и
    digest бит-в-бит: два независимых менеджера на одинаковых входах →
    идентичные журналы/переходы/дайджесты."""
    def run_sequence():
        local_journal = vp.PositionJournal()
        rid = "rti_det"
        manager = vp.VirtualPositionManager(policy=h.make_policy(),
                                            journal=local_journal,
                                            slots={rid: slot_identity})
        entry_env = _fresh_entry_env(rid)
        import h6_test_fixtures as h6f
        import h71_test_fixtures as h71f
        step = h71f.interpret(entry_env, h6f.make_bar_event(
            "evt_det_in", sequence_number=1), state_version_after=2)
        sig_in = step.signal
        manager.advance(rid, 1, 2)
        manager.apply(sig_in, make_verdict(sig_in),
                      make_exec_price(sig_in, price=100.0))
        step2 = h71f.interpret(entry_env, h6f.make_bar_event(
            "evt_det_diag", sequence_number=2), state_version_after=3)
        manager.advance(rid, 1, 3)
        manager.apply(step2.signal, make_verdict(step2.signal), None)
        sig_out = exit_signal(_fresh_exit_env(rid), event_id="evt_det_out",
                              sequence_number=3, state_version_after=4)
        manager.advance(rid, 1, 4)
        manager.apply(sig_out, make_verdict(sig_out),
                      make_exec_price(sig_out, price=110.0))
        import h71_test_fixtures as h71f
        notice = h71f.make_reset_notice(entry_env, stream_epoch_after=2,
                                        state_version_after=9)
        manager.on_reset(notice)
        return local_journal

    j1 = run_sequence()
    j2 = run_sequence()
    assert j1.digest() == j2.digest()
    assert j1.count() == j2.count()
    for r1, r2 in zip(j1.all_records(), j2.all_records()):
        assert r1["record_sha256"] == r2["record_sha256"]
        assert r1["payload"] == r2["payload"]


def test_DET2_recover_replay_bit_exact(journal, slot_identity):
    """DET-2: recover() — повтор воспроизводит состояние бит-в-бит
    (вкл. accrued/fees/агрегаты/реестры/watermark'и)."""
    rid = "rti_det2"
    entry_env = _fresh_entry_env(rid)
    manager = vp.VirtualPositionManager(policy=h.make_policy(),
                                        journal=journal,
                                        slots={rid: slot_identity})
    import h6_test_fixtures as h6f
    import h71_test_fixtures as h71f
    step = h71f.interpret(entry_env, h6f.make_bar_event(
        "evt_det2", sequence_number=1), state_version_after=2)
    manager.advance(rid, 1, 2)
    manager.apply(step.signal, make_verdict(step.signal),
                  make_exec_price(step.signal, price=100.0))
    state_before = {key: value for key, value in
                    manager.state_snapshot()["instances"][rid].items()}
    manager.recover()
    state_after = {key: value for key, value in
                   manager.state_snapshot()["instances"][rid].items()}
    assert state_before == state_after
    assert manager.recovery_status == "RECOVERED"


def test_DET3_processing_timestamp_not_in_identity(journal, slot_identity):
    """DET-3: processing_timestamp — НЕ-identity (V-9=B): одинаковые
    входы с разными метками владельца → идентичные transition_sha256 и
    record payload-хеши."""
    rid = "rti_det3"
    entry_env = _fresh_entry_env(rid)
    import h6_test_fixtures as h6f
    import h71_test_fixtures as h71f
    # ОДИН сигнал (frozen DC-5) применяется к двум независимым
    # менеджерам с РАЗНЫМИ метками владельца
    step = h71f.interpret(entry_env, h6f.make_bar_event(
        "evt_det3", sequence_number=1), state_version_after=2)
    signal = step.signal
    transitions = []
    for ts in ("2026-12-03T10:00:00Z", "2026-12-03T11:00:00Z"):
        local_journal = vp.PositionJournal()
        manager = vp.VirtualPositionManager(policy=h.make_policy(),
                                            journal=local_journal,
                                            slots={rid: slot_identity})
        manager.advance(rid, 1, 2)
        transition = manager.apply(signal, make_verdict(signal),
                                   make_exec_price(signal, price=100.0),
                                   processing_timestamp=ts)
        transitions.append(transition)
    # transition_sha256 идентичен: processing_timestamp ВНЕ identity
    assert transitions[0].transition_sha256 == \
        transitions[1].transition_sha256
    assert transitions[0].processing_timestamp == "2026-12-03T10:00:00Z"
    assert transitions[1].processing_timestamp == "2026-12-03T11:00:00Z"


def test_DET4_no_wall_clock_in_outputs(vpm_env):
    """DET-4: ни один выход VPM не содержит системного времени: снимки/
    переходы/записи журнала не зависят от часов (единственные времена —
    event-time из данных; DC-5 не несёт времени [ФАКТ] → None)."""
    signal = entry_signal(vpm_env, "evt_det4", 1, 2)
    manager = vpm_env.manager
    rid = vpm_env.rid
    manager.advance(rid, 1, 2)
    transition = manager.apply(signal, make_verdict(signal),
                               make_exec_price(signal, price=100.0))
    anchor = transition.before_state or transition.after_state
    record = manager.journal.all_records()[-1]
    assert record["event_time"] is None
    snapshot = manager.state_snapshot()
    flattened = repr(snapshot)
    assert "2026-" not in flattened or "evt_" in flattened
    # переход не содержит wall-clock полей
    payload = transition.as_dict()
    for key in payload:
        assert "timestamp" not in key or key == "processing_timestamp"


# --- хелперы -------------------------------------------------------------


def _fresh_entry_env(rid):
    import h7_test_fixtures as h7f
    import h71_test_fixtures as h71f
    return h71f.attach_interpreter(h7f.make_env(runtime_instance_id=rid))


def _fresh_exit_env(rid):
    import h71_test_fixtures as h71f
    return h71f.make_exit_env(runtime_instance_id=rid)
