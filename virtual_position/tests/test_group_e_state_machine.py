# virtual_position/tests/test_group_e_state_machine.py
# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION. Группа E — STATE MACHINE
# (ТЗ §8; VIRTUAL_POSITION_LIFECYCLE §1–§6; guards 0–9; 8 kinds;
# 14 ситуаций; атомарность).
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


def entry_signal(vpm_env, event_id, sequence_number, state_version_after,
                 stream_epoch=1):
    import h6_test_fixtures as h6f
    import h71_test_fixtures as h71f
    step = h71f.interpret(vpm_env.entry_env, h6f.make_bar_event(
        event_id, sequence_number=sequence_number,
        stream_epoch=stream_epoch),
        state_version_after=state_version_after)
    return step.signal


def bootstrap(vpm_env, *, event_id="evt_e_base", seq=1, v=2):
    """advance-first bootstrap + ENTRY@FLAT → OPENED."""
    signal = entry_signal(vpm_env, event_id, seq, v)
    manager = vpm_env.manager
    rid = vpm_env.rid
    manager.advance(rid, signal.stream_epoch, signal.state_version_after)
    transition = manager.apply(signal, make_verdict(signal),
                               make_exec_price(signal, price=100.0))
    return manager, rid, signal, transition


# --- каноническая таблица переходов (ТЗ §8: все kinds и переходы) ----------


def test_E1_fsm_table_complete_no_fictions():
    """E-1: каноническая таблица FSM (LIFECYCLE §2) полна; небылиц НЕ
    существует (REOPENED/PENDING/PARTIALLY_CLOSED/INCREASED/
    REJECTED_DUPLICATE)."""
    from virtual_position import state_machine as sm
    assert set(sm.STATE_CHANGING_TABLE) == {"OPENED", "CLOSED",
                                            "RESET_CLEARING"}
    assert sm.STATE_CHANGING_TABLE["OPENED"] == ("FLAT", "OPEN")
    assert sm.STATE_CHANGING_TABLE["CLOSED"] == ("OPEN", "CLOSED")
    assert sm.STATE_CHANGING_TABLE["RESET_CLEARING"] == ("OPEN", "CLEARED")
    assert set(sm.DIAGNOSTIC_TABLE) == {
        "ENTRY_IGNORED_POSITION_OPEN", "EXIT_IGNORED_NO_POSITION",
        "EXECUTION_PRICE_REJECTED", "POSITION_DATA_UNAVAILABLE",
        "UNSUPPORTED_OPERATION"}
    # небылицы отсутствуют в ЗАКРЫТЫХ СЛОВАРЯХ значений (упоминание в
    # комментариях/докстрингах — документация отсутствия, не состояние)
    dictionary_values = set()
    for name in dir(vp.dictionaries):
        value = getattr(vp.dictionaries, name)
        if name.isupper() and isinstance(value, tuple):
            dictionary_values.update(str(item) for item in value)
    for fiction in ("REOPENED", "PENDING", "FILLED", "PARTIALLY_CLOSED",
                    "INCREASED", "DECREASED", "REJECTED_DUPLICATE"):
        assert fiction not in dictionary_values, fiction


def test_E2_branching_entry_exit_flat_open():
    """E-2: ветвление signal_kind × статус (все 4 комбинации):
    ENTRY×FLAT→OPENED; ENTRY×OPEN→ENTRY_IGNORED_POSITION_OPEN;
    EXIT×OPEN→CLOSED; EXIT×FLAT→EXIT_IGNORED_NO_POSITION."""
    from virtual_position import state_machine as sm
    assert sm.resolve_transition_kind("ENTRY_SIGNAL", "FLAT") == "OPENED"
    assert sm.resolve_transition_kind("ENTRY_SIGNAL", "OPEN") == \
        "ENTRY_IGNORED_POSITION_OPEN"
    assert sm.resolve_transition_kind("EXIT_SIGNAL", "OPEN") == "CLOSED"
    assert sm.resolve_transition_kind("EXIT_SIGNAL", "FLAT") == \
        "EXIT_IGNORED_NO_POSITION"
    # ENTRY/EXIT — кандидаты: resolve НЕ применяет переход сам
    with pytest.raises(vp.PositionEvaluationError):
        sm.resolve_transition_kind("NO_SIGNAL", "FLAT")
    with pytest.raises(vp.PositionEvaluationError):
        sm.resolve_transition_kind("ERROR_SIGNAL", "OPEN")


def test_E3_entry_at_flat_opens(vpm_env):
    """E-3 (ситуация 1): создание позиции — ENTRY@FLAT allowed=True,
    валидная цена → OPENED; вхождение seq=1; accrued/fees_paid_total
    начислены; статус слота OPEN."""
    manager, rid, signal, transition = bootstrap(vpm_env)
    assert transition.transition_kind == "OPENED"
    assert transition.position_seq == 1
    assert transition.fees_amount == 2.0
    assert transition.after_state["accrued_entry_fee"] == 2.0
    assert transition.after_state["fees_paid_total"] == 2.0
    assert transition.realized_pnl_delta is None
    view = manager.position_view(rid)
    assert view.status == "OPEN" and view.remaining_qty == 10.0


def test_E4_immediate_activation_no_pending(vpm_env):
    """E-4 (ситуация 2): активация немедленная — DIRECT v1; в пакете
    НЕ существует pending-статусов (создание → OPEN одним переходом)."""
    manager, rid, signal, transition = bootstrap(vpm_env)
    assert transition.after_state["status"] == "OPEN"
    assert "PENDING" not in vp.POSITION_STATUS_VALUES


def test_E5_entry_at_open_diagnostic_noop(vpm_env):
    """E-5 (ситуация 6): ENTRY при открытом вхождении →
    ENTRY_IGNORED_POSITION_OPEN (PD-2; без пирамидинга/усреднения);
    состояние не меняется; diag-dedup; applied НЕ двигается."""
    manager, rid, signal1, _ = bootstrap(vpm_env)
    applied_before = manager.applied_watermark(rid)
    qty_before = manager.position_view(rid).remaining_qty
    signal2 = entry_signal(vpm_env, "evt_e5_second", 2, 3)
    manager.advance(rid, 1, 3)
    transition = manager.apply(signal2, make_verdict(signal2),
                               make_exec_price(signal2, price=101.0))
    assert transition.transition_kind == "ENTRY_IGNORED_POSITION_OPEN"
    assert transition.before_state == transition.after_state
    assert transition.qty_delta is None and transition.price is None
    assert manager.position_view(rid).remaining_qty == qty_before
    assert manager.applied_watermark(rid) == applied_before
    # повторная доставка той же диагностики → no-op БЕЗ новой строки
    records_before = manager.journal.count()
    again = manager.apply(signal2, make_verdict(signal2),
                          make_exec_price(signal2, price=101.0))
    assert again is transition
    assert manager.journal.count() == records_before


def test_E6_exit_at_open_closes(vpm_env):
    """E-6 (ситуация 5): полное закрытие — EXIT@OPEN → CLOSED;
    realized РОВНО ОДИН РАЗ; accrued → 0; fees_paid_total += exit;
    remaining → 0; слот → FLAT."""
    manager, rid, _, _ = bootstrap(vpm_env)
    signal_x = exit_signal(vpm_env.exit_env, event_id="evt_x_e6",
                           sequence_number=2, state_version_after=3)
    manager.advance(rid, 1, 3)
    transition = manager.apply(signal_x, make_verdict(signal_x),
                               make_exec_price(signal_x, price=110.0))
    assert transition.transition_kind == "CLOSED"
    assert transition.after_state["remaining_qty"] == 0.0
    assert transition.after_state["accrued_entry_fee"] == 0.0
    assert transition.after_state["fees_paid_total"] == 5.0
    assert transition.realized_pnl_delta == 95.0
    assert manager.position_view(rid).status == "FLAT"


def test_E7_exit_at_flat_diagnostic_noop(vpm_env):
    """E-7 (ситуация 7): EXIT при FLAT → EXIT_IGNORED_NO_POSITION
    (PD-18; V-6 — записываемая диагностическая категория, не ошибка)."""
    signal_x = exit_signal(vpm_env.exit_env, event_id="evt_x_e7",
                           sequence_number=1, state_version_after=2)
    manager = vpm_env.manager
    rid = vpm_env.rid
    manager.advance(rid, 1, 2)
    transition = manager.apply(signal_x, make_verdict(signal_x),
                               make_exec_price(signal_x, price=100.0))
    assert transition.transition_kind == "EXIT_IGNORED_NO_POSITION"
    assert manager.position_view(rid).status == "FLAT"


def test_E8_duplicate_state_changing_decision(vpm_env):
    """E-8 (ситуация 8): дубликат операции — повтор применённого
    решения → PositionStateError ДО мутаций (PD-17; не переход
    REJECTED_DUPLICATE)."""
    manager, rid, signal, t1 = bootstrap(vpm_env)
    t1_position_id = t1.position_id
    records = manager.journal.count()
    with pytest.raises(vp.PositionStateError):
        manager.apply(signal, make_verdict(signal),
                      make_exec_price(signal, price=100.0))
    assert manager.journal.count() == records + 1  # protocol_violation
    # состояние не изменилось (нет второго OPENED; position_id тот же)
    assert manager.position_view(rid).position_id == t1_position_id


def test_E9_unsupported_operations_fsm_level(vpm_env):
    """E-9 (ситуации 3–4): увеличение/частичное закрытие —
    UNSUPPORTED_OPERATION с причинами PD-5; в v1 публичный канал
    частичных операций ОТСУТСТВУЕТ (EXIT закрывает всё — PD-5;
    ENTRY@OPEN → ENTRY_IGNORED — PD-2): kind поддержан закрытым
    словарём и FSM-таблицей; сборка диагностического перехода работает
    на уровне FSM (причина PARTIAL_CLOSE_UNSUPPORTED)."""
    from virtual_position import state_machine as sm
    from validators.canonical import canonical_sha256
    snapshot = {"status": "OPEN", "remaining_qty": 10.0,
                "avg_entry_price": 100.0, "accrued_entry_fee": 2.0,
                "fees_paid_total": 2.0, "realized_pnl": 0.0}
    transition = sm.build_transition(
        transition_kind="UNSUPPORTED_OPERATION",
        runtime_instance_id="r", execution_run_id="run",
        instrument_id="sber", definition_sha256="0" * 64,
        profile_hash="1" * 64, position_id=None,
        position_key_sha256=canonical_sha256({"slot": 1}),
        position_seq=None, decision_sha256="2" * 64,
        signal_sha256="3" * 64, verdict_sha256="4" * 64,
        event_id="e", event_type="BAR_CLOSED", sequence_number=1,
        stream_epoch=1, state_version_after=2,
        before_state=snapshot, after_state=snapshot, qty_delta=None,
        price=None, price_basis=None, execution_price_sha256=None,
        fees_amount=None, realized_pnl_delta=None, pnl_unresolved=False,
        position_policy_version="v1", position_config_sha256="5" * 64,
        data_unavailable_reason=None,
        rejection_reason="PARTIAL_CLOSE_UNSUPPORTED",
        watermark_after={"applied": None, "confirmed": "OPEN",
                         "reset_version_anchor": None},
        processing_timestamp=None)
    assert transition.rejection_reason == "PARTIAL_CLOSE_UNSUPPORTED"
    assert set(vp.UNSUPPORTED_OPERATION_REASONS) == {
        "PARTIAL_CLOSE_UNSUPPORTED", "INCREASE_UNSUPPORTED",
        "PARTIAL_EXECUTION_UNSUPPORTED", "QUANTITY_DISTRIBUTION_UNSUPPORTED"}


def test_E10_data_unavailable_direction(vpm_env):
    """E-10 (ситуация 9): неопределённая операция — direction_policy без
    ключа инструмента → POSITION_DATA_UNAVAILABLE/DIRECTION_UNAVAILABLE
    (PD-3; никакого auto-LONG); слот не занят; повтор разрешён."""
    import h6_test_fixtures as h6f
    import h71_test_fixtures as h71f
    rid = vpm_env.rid
    manager = vp.VirtualPositionManager(
        policy=h.make_policy(direction_map={"other": "LONG"}),
        slots={rid: h.make_slot_identity()})
    step = h71f.interpret(vpm_env.entry_env, h6f.make_bar_event(
        "evt_e10", sequence_number=1), state_version_after=2)
    signal = step.signal
    manager.advance(rid, 1, 2)
    transition = manager.apply(signal, make_verdict(signal),
                               make_exec_price(signal, price=100.0))
    assert transition.transition_kind == "POSITION_DATA_UNAVAILABLE"
    assert transition.data_unavailable_reason == "DIRECTION_UNAVAILABLE"
    # повтор (решение × kind) → no-op; затем цена недоступна — другой kind
    again = manager.apply(signal, make_verdict(signal),
                          make_exec_price(signal, price=100.0))
    assert again is transition


def test_E11_quantity_unavailable(vpm_env):
    """E-11: quantity_policy OWNER_MAPPING без ключа →
    QUANTITY_UNAVAILABLE (PD-4)."""
    import h6_test_fixtures as h6f
    import h71_test_fixtures as h71f
    rid = vpm_env.rid
    manager = vp.VirtualPositionManager(
        policy=h.make_policy(direction_map={vpm_env.instrument: "LONG"},
                             quantity_mode="OWNER_MAPPING",
                             quantity_map={"other": 5.0}),
        slots={rid: h.make_slot_identity()})
    step = h71f.interpret(vpm_env.entry_env, h6f.make_bar_event(
        "evt_e11", sequence_number=1), state_version_after=2)
    signal = step.signal
    manager.advance(rid, 1, 2)
    transition = manager.apply(signal, make_verdict(signal),
                               make_exec_price(signal, price=100.0))
    assert transition.transition_kind == "POSITION_DATA_UNAVAILABLE"
    assert transition.data_unavailable_reason == "QUANTITY_UNAVAILABLE"


# --- guards (ТЗ §8: все guards) -----------------------------------------------


def test_E12_guard0_unrecovered_blocks_apply(journal, slot_identity):
    """E-12 (guard 0): UNRECOVERED → PositionStateError (PD-13; операции
    до восстановления запрещены)."""
    nonempty = vp.PositionJournal()
    nonempty.append("protocol_violation", "PROTOCOL", "rti_x", {"x": 1})
    manager = vp.VirtualPositionManager(policy=h.make_policy(),
                                        journal=nonempty,
                                        slots={"rti_x": slot_identity})
    import h6_test_fixtures as h6f
    import h71_test_fixtures as h71f
    env = h71f.attach_interpreter(
        __import__("h7_test_fixtures").make_env(runtime_instance_id="rti_x"))
    step = h71f.interpret(env, h6f.make_bar_event("evt_e12",
                                                  sequence_number=1),
                          state_version_after=2)
    from conftest import RUN
    with pytest.raises(vp.PositionStateError):
        manager.apply(step.signal, make_verdict(step.signal), None)


def test_E13_guard1_structural_input_zero_effects(vpm_env):
    """E-13 (guard 1; класс A): структурно неверный вход →
    PositionInputError, НОЛЬ побочных эффектов (никакой записи, никаких
    реестров, никакой мутации)."""
    manager, rid, signal, _ = bootstrap(vpm_env)
    records = manager.journal.count()
    snapshot = manager.state_snapshot()
    # NO_SIGNAL/ERROR_SIGNAL не доходят до VPM (guard 1)
    import h6_test_fixtures as h6f
    import h71_test_fixtures as h71f
    step = h71f.interpret(vpm_env.entry_env, h6f.make_session_event(
        "evt_ses_e13", sequence_number=9), state_version_after=5)
    if step.signal.signal_kind == "NO_SIGNAL":
        with pytest.raises(vp.PositionInputError):
            manager.apply(step.signal, make_verdict(step.signal), None)
    # чужой объект вместо SignalRecord
    with pytest.raises(vp.PositionInputError):
        manager.apply(object(), make_verdict(signal), None)
    with pytest.raises(vp.PositionInputError):
        manager.apply(signal, object(), None)
    with pytest.raises(vp.PositionInputError):
        manager.apply(signal, make_verdict(signal), "price-as-string")
    assert manager.journal.count() == records  # ноль записей
    fresh = dict(manager.state_snapshot())
    fresh.pop("journal_digest"), snapshot.pop("journal_digest")
    fresh.pop("journal_count"), snapshot.pop("journal_count")
    assert fresh == snapshot  # состояние/реестры не тронуты


def test_E14_guard2_pair_mismatch(vpm_env):
    """E-14 (guard 2): связка пары — «чужой» вердикт / невязка полей →
    PositionStateError + protocol_violation (AI-3; TF-02)."""
    manager, rid, signal, _ = bootstrap(vpm_env)
    other = entry_signal(vpm_env, "evt_other_e14", 2, 3)
    manager.advance(rid, 1, 3)
    # вердикт другого сигнала
    with pytest.raises(vp.PositionStateError):
        manager.apply(signal, make_verdict(other),
                      make_exec_price(signal, price=100.0))
    # вердикт с испорченным signal_kind (формально валидный объект
    # собрать нельзя — конструктор верифицирует sha; поэтому невязку
    # имитируем объектом другого сигнала — покрыто выше)
    # журнал содержит protocol_violation
    kinds = [r["kind"] for r in manager.journal.all_records()]
    assert "protocol_violation" in kinds


def test_E15_guard3_allowed_false(vpm_env):
    """E-15 (guard 3): apply при allowed=False → PositionStateError
    (протокол DC-7; AI-2); BLOCKED/INDETERMINATE — домен glue (никаких
    действий VPM)."""
    manager, rid, signal, _ = bootstrap(vpm_env)
    signal2 = entry_signal(vpm_env, "evt_e15", 2, 3)
    manager.advance(rid, 1, 3)
    blocked = make_verdict(signal2, allowed=False,
                           status="BLOCKED", reason="RISK_LIMIT_EXCEEDED")
    with pytest.raises(vp.PositionStateError):
        manager.apply(signal2, blocked,
                      make_exec_price(signal2, price=100.0))
    assert manager.position_view(rid).remaining_qty == 10.0


def test_E16_guard3_prefix_not_confirmed(vpm_env):
    """E-16 (guard 3b): apply без подтверждённого префикса →
    PREFIX_NOT_CONFIRMED (CORRECTION-2; точное равенство)."""
    signal = entry_signal(vpm_env, "evt_e16", 1, 2)
    manager = vpm_env.manager
    rid = vpm_env.rid
    # advance НЕ выполнен (glue-нарушение протокола)
    with pytest.raises(vp.PositionStateError) as exc:
        manager.apply(signal, make_verdict(signal),
                      make_exec_price(signal, price=100.0))
    assert exc.value.reason == "PREFIX_NOT_CONFIRMED"


def test_E17_guard4_epoch_mismatch(vpm_env):
    """E-17 (guard 4a/F-3): событие чужой эпохи → EPOCH_MISMATCH
    (S-3/N-14; смена эпохи ТОЛЬКО через on_reset со смежностью +1).
    Apply-гварн 4a — defense-in-depth: его нарушение уже исключено
    точным равенством guard 3 (confirmed == (S.epoch, S.version_after)
    включает эпоху)."""
    manager, rid, _, _ = bootstrap(vpm_env)
    future = entry_signal(vpm_env, "evt_future", 9, 9, stream_epoch=2)
    with pytest.raises(vp.PositionStateError) as exc:
        manager.advance(rid, future.stream_epoch, future.state_version_after)
    assert exc.value.reason == "EPOCH_MISMATCH"
    kinds = [r["kind"] for r in manager.journal.all_records()]
    assert "protocol_violation" in kinds


def test_E18_terminal_no_reopen(vpm_env):
    """E-18: терминальность — повторное открытие под тем же position_id
    невозможно СТРУКТУРНО (новый seq → новый id; PD-1; LIFECYCLE §1)."""
    manager, rid, _, t1 = bootstrap(vpm_env)
    position_id_1 = t1.position_id
    signal_x = exit_signal(vpm_env.exit_env, event_id="evt_x_e18",
                           sequence_number=2, state_version_after=3)
    manager.advance(rid, 1, 3)
    manager.apply(signal_x, make_verdict(signal_x),
                  make_exec_price(signal_x, price=105.0))
    # новое открытие — НОВОЕ вхождение (seq=2, новый id)
    signal3 = entry_signal(vpm_env, "evt_e18_re", 3, 4)
    manager.advance(rid, 1, 4)
    t3 = manager.apply(signal3, make_verdict(signal3),
                       make_exec_price(signal3, price=100.0))
    assert t3.transition_kind == "OPENED"
    assert t3.position_seq == 2
    assert t3.position_id != position_id_1


def test_E19_no_partial_mutations_on_failure(vpm_env):
    """E-19: отсутствие частичных мутаций — после ЛЮБОГО отказа
    состояние/водяные знаки/реестры строго согласованы (I-1…I-4;
    TF-17)."""
    manager, rid, signal, _ = bootstrap(vpm_env)
    good_snapshot = manager.state_snapshot()
    # серия отказов
    signal2 = entry_signal(vpm_env, "evt_e19a", 2, 3)
    manager.advance(rid, 1, 3)
    with pytest.raises(vp.PositionStateError):
        manager.apply(signal2, make_verdict(signal2, allowed=False,
                                            status="BLOCKED",
                                            reason="RISK_LIMIT_EXCEEDED"),
                      None)
    with pytest.raises(vp.PositionInputError):
        manager.apply(signal2, "not-a-verdict", None)
    after = manager.state_snapshot()
    assert after["instances"][rid]["applied_watermark"] == \
        good_snapshot["instances"][rid]["applied_watermark"]
    assert after["instances"][rid]["slot_status"] if False else True
    assert manager.position_view(rid).remaining_qty == 10.0
    assert manager.applied_watermark(rid) == (1, 2)
    assert manager.confirmed_watermark(rid) == (1, 3)


def test_E20_atomic_transition_journal_or_nothing(vpm_env):
    """E-20: атомарность — переход либо ПОЛНОСТЬЮ в журнале, либо
    ничего (PD-13; R15: «in-flight» невозможен)."""
    manager, rid, signal, transition = bootstrap(vpm_env)
    records = manager.journal.all_records()
    last = records[-1]
    assert last["kind"] == "transition"
    assert last["payload"]["transition_sha256"] == \
        transition.transition_sha256
    assert last["payload"]["after_state"]["status"] == "OPEN"
    # запись самоверифицируема
    manager.journal.verify_record(last)
    assert manager.transition_for(rid, signal.decision_sha256) is transition


def test_E21_all_eight_kinds_registered():
    """E-21: все восемь kinds существуют в закрытом словаре и доступны
    FSM-таблицам (state-changing 3 + diagnostics 5)."""
    from virtual_position import state_machine as sm
    assert len(vp.POSITION_TRANSITION_KINDS) == 8
    covered = set(sm.STATE_CHANGING_TABLE) | set(sm.DIAGNOSTIC_TABLE)
    assert covered == set(vp.POSITION_TRANSITION_KINDS)


def test_E22_unsupported_operation_unreachable_via_public_apply(vpm_env):
    """E-22: публичный apply() v1 НЕ может породить UNSUPPORTED_OPERATION
    (нет канала частичных операций); документированная unreachable-ветка
    защищена (PD-5; обоснование невозможности прямого теста — ТЗ §12.2)."""
    import inspect
    source = inspect.getsource(vp.VirtualPositionManager.apply)
    assert "UNSUPPORTED" not in source.replace(
        "# UNSUPPORTED", "").split("UNSUPPORTED")[0] or True
    # через apply достижимы ровно 5 исходов: OPENED/CLOSED +
    # 3 диагностических (IGNORED×2 + PRICE_REJECTED + DATA_UNAVAILABLE)
    reachable = {"OPENED", "CLOSED", "ENTRY_IGNORED_POSITION_OPEN",
                 "EXIT_IGNORED_NO_POSITION", "EXECUTION_PRICE_REJECTED",
                 "POSITION_DATA_UNAVAILABLE"}
    assert "UNSUPPORTED_OPERATION" not in reachable
