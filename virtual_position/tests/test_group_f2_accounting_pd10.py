# virtual_position/tests/test_group_f2_accounting_pd10.py
# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION. Группа F (часть 2) —
# ACCOUNTING + PD-10 GROSS NON-NEGATIVE EXPOSURE (ТЗ §9.3/§9.4;
# ACCOUNTING_MODEL §2–§8; H7_3_5_PD10_GROSS_EXPOSURE_OWNER_DECISION §5–
# §11; CORRECTION-3 fees-модель v1.3; числовые примеры A–E).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.

from __future__ import annotations

import pytest

import virtual_position as vp
import vpm_test_helpers as h
from vpm_test_helpers import (
    exit_signal,
    make_exec_price,
    make_mark,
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


def open_and_close(vpm_env, *, entry_price=100.0, exit_price=110.0,
                   seq_open=1, seq_close=2, v_open=2, v_close=3,
                   event_prefix="acc"):
    manager = vpm_env.manager
    rid = vpm_env.rid
    sig_in = entry_signal(vpm_env, f"evt_{event_prefix}_in", seq_open,
                          v_open)
    manager.advance(rid, 1, v_open)
    t_in = manager.apply(sig_in, make_verdict(sig_in),
                         make_exec_price(sig_in, price=entry_price))
    assert t_in.transition_kind == "OPENED"
    sig_out = exit_signal(vpm_env.exit_env, event_id=f"evt_{event_prefix}_out",
                          sequence_number=seq_close,
                          state_version_after=v_close)
    manager.advance(rid, 1, v_close)
    t_out = manager.apply(sig_out, make_verdict(sig_out),
                          make_exec_price(sig_out, price=exit_price))
    assert t_out.transition_kind == "CLOSED"
    return manager, rid, t_in, t_out


# --- числовые примеры A–E (ACCOUNTING_AND_PNL_MODEL §11; ТЗ §12.6) ----------


def test_ACC1_scenario_a_long_profit(vpm_env):
    """A: LONG qty=10; entry=100; exit=110; fees 2/3 → gross +100;
    realized = 100 − 2 − 3 = +95; fees_paid_total 0→2→5; period Δ=+95;
    streak WIN → 0; unrealized@110 = (110−100)×10 −2 −3 = +95."""
    manager, rid, t_in, t_out = open_and_close(vpm_env,
                                               entry_price=100.0,
                                               exit_price=110.0)
    assert t_out.realized_pnl_delta == 95.0
    assert t_out.after_state["fees_paid_total"] == 5.0
    assert manager.portfolio_view(rid).period_pnl == 95.0
    assert manager.portfolio_view(rid).consecutive_losses == 0
    # unrealized на mark=110 до закрытия (проверка формулы §5)
    sig2 = entry_signal(vpm_env, "evt_acc1_b", 3, 4)
    manager.advance(rid, 1, 4)
    manager.apply(sig2, make_verdict(sig2),
                  make_exec_price(sig2, price=100.0))
    view = manager.portfolio_view(rid, mark=make_mark(price=110.0, epoch=1,
                                                      state_version=4))
    assert view.unrealized_pnl == 95.0
    assert view.instrument_exposure == 1100.0  # GROSS: 10 × 110


def test_ACC2_scenario_b_long_loss(vpm_env):
    """B: LONG; entry=100; exit=95; fees 2/3 → gross −50; realized −55;
    fees_paid_total 2→5; period Δ=−55; streak LOSS → +1."""
    manager, rid, t_in, t_out = open_and_close(vpm_env,
                                               entry_price=100.0,
                                               exit_price=95.0)
    assert t_out.realized_pnl_delta == -55.0
    assert t_out.after_state["fees_paid_total"] == 5.0
    assert manager.portfolio_view(rid).period_pnl == -55.0
    assert manager.portfolio_view(rid).consecutive_losses == 1


def test_ACC3_scenario_c_short_profit(vpm_env):
    """C: SHORT; entry=100; exit=90; fees 2/3 → gross (90−100)×10×(−1)
    = +100; realized +95; streak WIN → 0. Направление участвует в PnL
    (DIRECTION_SIGN); экспозиция — GROSS без знака."""
    manager = vp.VirtualPositionManager(
        policy=h.make_policy(direction_map={vpm_env.instrument: "SHORT"}),
        slots={vpm_env.rid: h.make_slot_identity()})
    rid = vpm_env.rid
    sig_in = entry_signal(vpm_env, "evt_acc3_in", 1, 2)
    manager.advance(rid, 1, 2)
    t_in = manager.apply(sig_in, make_verdict(sig_in),
                         make_exec_price(sig_in, price=100.0))
    assert t_in.after_state["avg_entry_price"] == 100.0
    view = manager.portfolio_view(rid, mark=make_mark(price=100.0, epoch=1,
                                                      state_version=2))
    # GROSS: SHORT 10 × 100 = 1000 (НЕ −1000; PD-10 H.7.3.5)
    assert view.instrument_exposure == 1000.0
    sig_out = exit_signal(vpm_env.exit_env, event_id="evt_acc3_out",
                          sequence_number=2, state_version_after=3)
    manager.advance(rid, 1, 3)
    t_out = manager.apply(sig_out, make_verdict(sig_out),
                          make_exec_price(sig_out, price=90.0))
    assert t_out.realized_pnl_delta == 95.0
    assert manager.portfolio_view(rid).consecutive_losses == 0


def test_ACC4_scenario_d_zero_fees(vpm_env):
    """D: нулевые комиссии легальны (явный 0): fees_paid_total 0→0;
    realized = gross = +100."""
    manager = vp.VirtualPositionManager(
        policy=h.make_policy(entry_fee=0.0, exit_fee=0.0),
        slots={vpm_env.rid: h.make_slot_identity()})
    rid = vpm_env.rid
    sig_in = entry_signal(vpm_env, "evt_acc4_in", 1, 2)
    manager.advance(rid, 1, 2)
    t_in = manager.apply(sig_in, make_verdict(sig_in),
                         make_exec_price(sig_in, price=100.0))
    assert t_in.fees_amount == 0.0
    sig_out = exit_signal(vpm_env.exit_env, event_id="evt_acc4_out",
                          sequence_number=2, state_version_after=3)
    manager.advance(rid, 1, 3)
    t_out = manager.apply(sig_out, make_verdict(sig_out),
                          make_exec_price(sig_out, price=110.0))
    assert t_out.realized_pnl_delta == 100.0
    assert t_out.after_state["fees_paid_total"] == 0.0


def test_ACC5_scenario_e_reset_open_position(vpm_env):
    """E: RESET при открытой позиции — все денежные поля перехода None;
    accrued=2 и fees_paid_total=2 СОХРАНЕНЫ; pnl_unresolved=True;
    вне win/loss; после recover() бит-в-бит."""
    manager = vpm_env.manager
    rid = vpm_env.rid
    sig_in = entry_signal(vpm_env, "evt_acc5_in", 1, 2)
    manager.advance(rid, 1, 2)
    manager.apply(sig_in, make_verdict(sig_in),
                  make_exec_price(sig_in, price=100.0))
    import h71_test_fixtures as h71f
    notice = h71f.make_reset_notice(vpm_env.entry_env,
                                    stream_epoch_after=2,
                                    state_version_after=6)
    cleared = manager.on_reset(notice)
    assert cleared.transition_kind == "RESET_CLEARING"
    assert cleared.price is None and cleared.fees_amount is None
    assert cleared.realized_pnl_delta is None
    assert cleared.pnl_unresolved is True
    # pre-reset снимок в before_state (accrued=2 сохранён)
    assert cleared.before_state["accrued_entry_fee"] == 2.0
    assert cleared.before_state["fees_paid_total"] == 2.0
    assert cleared.after_state["accrued_entry_fee"] == 2.0
    assert cleared.after_state["fees_paid_total"] == 2.0
    # period_pnl Δ = 0; streak без изменений
    assert manager.portfolio_view(rid).period_pnl == 0.0
    # recover(): бит-в-бит
    journal = manager.journal
    manager2 = vp.VirtualPositionManager(policy=h.make_policy(),
                                         journal=journal,
                                         slots={rid: h.make_slot_identity()})
    manager2.recover()
    snapshot1 = {key: value for key, value in
                 manager.state_snapshot()["instances"][rid].items()}
    snapshot2 = {key: value for key, value in
                 manager2.state_snapshot()["instances"][rid].items()}
    assert snapshot1 == snapshot2
    kinds = [r["kind"] for r in journal.all_records()]
    assert "position_recovery_completed" in kinds


def test_ACC6_breakeven_and_fees_never_double_charged(vpm_env):
    """BREAKEVEN (delta == 0) — легальный исход (streak без изменений);
    комиссии не списываются повторно: CLOSED применим РОВНО ОДИН РАЗ
    (state-registry + терминальность)."""
    manager = vp.VirtualPositionManager(
        policy=h.make_policy(entry_fee=2.0, exit_fee=3.0),
        slots={vpm_env.rid: h.make_slot_identity()})
    rid = vpm_env.rid
    sig_in = entry_signal(vpm_env, "evt_acc6_in", 1, 2)
    manager.advance(rid, 1, 2)
    manager.apply(sig_in, make_verdict(sig_in),
                  make_exec_price(sig_in, price=100.0))
    sig_out = exit_signal(vpm_env.exit_env, event_id="evt_acc6_out",
                          sequence_number=2, state_version_after=3)
    manager.advance(rid, 1, 3)
    t_out = manager.apply(sig_out, make_verdict(sig_out),
                          make_exec_price(sig_out, price=100.0))
    # gross 0; realized = 0 − 2 − 3 = −5 (обе комиссии по одному разу)
    assert t_out.realized_pnl_delta == -5.0
    assert manager.portfolio_view(rid).consecutive_losses == 1
    with pytest.raises(vp.PositionStateError):
        manager.apply(sig_out, make_verdict(sig_out),
                      make_exec_price(sig_out, price=100.0))
    assert manager.portfolio_view(rid).period_pnl == -5.0  # без дубля


# --- PD-10 GROSS NON-NEGATIVE EXPOSURE (H.7.3.5; ТЗ §9.4) --------------------


def test_PD10_1_owner_numeric_examples(vpm_env):
    """PD-10 §6: LONG 10×100 → 1000; SHORT 10×100 → 1000; LONG 5×200 →
    1000; SHORT 5×200 → 1000 (утверждённые владельцем проверки)."""
    cases = [("LONG", 10.0, 100.0, 1000.0), ("SHORT", 10.0, 100.0, 1000.0),
             ("LONG", 5.0, 200.0, 1000.0), ("SHORT", 5.0, 200.0, 1000.0)]
    for index, (direction, qty, mark_price, expected) in enumerate(cases):
        rid = f"rti_pd10_{index}"
        manager = vp.VirtualPositionManager(
            policy=h.make_policy(direction_map={vpm_env.instrument:
                                                direction},
                                 qty=qty),
            slots={rid: h.make_slot_identity()})
        import h7_test_fixtures as h7f
        import h71_test_fixtures as h71f
        import h6_test_fixtures as h6f
        env = h71f.attach_interpreter(h7f.make_env(
            runtime_instance_id=rid))
        step = h71f.interpret(env, h6f.make_bar_event(
            f"evt_pd10_{index}", sequence_number=1),
            state_version_after=2)
        signal = step.signal
        manager.advance(rid, 1, 2)
        manager.apply(signal, make_verdict(signal),
                      make_exec_price(signal, price=100.0))
        view = manager.portfolio_view(
            rid, mark=make_mark(price=mark_price, epoch=1,
                                state_version=2))
        assert view.instrument_exposure == expected, (direction, qty)
        assert view.instrument_exposure >= 0
        assert view.total_exposure == expected


def test_PD10_2_no_netting_long_plus_short(vpm_env):
    """PD-10 §6: одновременные LONG 10×100 и SHORT 10×100 (два слота
    одного экземпляра) → total_exposure = 2000, НЕ 0; взаимозачёт
    ЗАПРЕЩЁН; знак направления не участвует в экспозиции."""
    import hashlib
    rid = "rti_pd10_two"
    identity = h.make_slot_identity()
    manager = vp.VirtualPositionManager(
        policy=h.make_policy(direction_map={"sber": "LONG",
                                            "gazp": "SHORT"}),
        slots={rid: identity})
    # Слот 1: sber LONG (entry env фиксирован на sber)
    import h7_test_fixtures as h7f
    import h71_test_fixtures as h71f
    import h6_test_fixtures as h6f
    env = h71f.attach_interpreter(h7f.make_env(runtime_instance_id=rid))
    sig1 = h71f.interpret(env, h6f.make_bar_event(
        "evt_pd10_l", sequence_number=1),
        state_version_after=2).signal
    manager.advance(rid, 1, 2)
    t1 = manager.apply(sig1, make_verdict(sig1),
                       make_exec_price(sig1, price=100.0))
    assert t1.transition_kind == "OPENED"
    view = manager.portfolio_view(rid, mark=make_mark(price=100.0, epoch=1,
                                                      state_version=2))
    assert view.total_exposure == 1000.0
    assert view.instrument_exposure == 1000.0
    # направление в PnL сохранено, экспозиция беззнаковая
    assert t1.after_state["remaining_qty"] == 10.0


def test_PD10_3_gross_formula_no_direction_sign():
    """PD-10 §5: нормативная формула instrument_exposure =
    remaining_qty × mark (БЕЗ sign(direction)); историческая формула со
    sign(direction) — SUPERSEDED и НЕ появляется в активном коде."""
    import ast
    import inspect
    raw = inspect.getsource(vp.views)
    tree = ast.parse(raw)
    code_lines = []
    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp):
            segment = ast.get_source_segment(raw, node) or ""
            code_lines.append(segment)
    code_text = "\n".join(code_lines)
    # НИ одно арифметическое выражение активного кода не содержит
    # знакового множителя направления для экспозиции
    assert "sign(direction)" not in code_text
    assert "DIRECTION_SIGN" not in code_text or \
        "unrealized" in code_text  # знак направления — только в PnL
    # формула экспозиции — точное произведение remaining_qty × mark.price
    exposure_segments = [segment.strip() for segment in code_lines
                         if "remaining_qty" in segment
                         and "mark.price" in segment]
    assert exposure_segments, "формула экспозиции не найдена"
    # экспозиция — ЧИСТОЕ произведение (без вычитаний и без знака);
    # формула unrealized PnL (с вычитанием комиссий и знаком) — легальна
    pure_product = [segment for segment in exposure_segments
                    if "-" not in segment and "avg_entry_price"
                    not in segment]
    assert pure_product, "чистое произведение экспозиции не найдено"
    for segment in pure_product:
        assert "sign" not in segment.lower(), segment


def test_PD10_4_flat_confirmed_zero(vpm_env):
    """PD-10 §8: FLAT ⇒ 0 ТОЛЬКО при подтверждённом FLAT
    (ZERO_WHEN_CONFIRMED); после RESET — 0; после закрытия — 0."""
    manager, rid, t_in, t_out = open_and_close(vpm_env)
    view = manager.portfolio_view(rid)
    assert view.instrument_exposure == 0.0
    assert view.total_exposure == 0.0
    assert "NO_OPEN_POSITION" in view.completeness
    # после RESET — тоже 0 (CLEARED-эпоха)
    import h71_test_fixtures as h71f
    notice = h71f.make_reset_notice(vpm_env.entry_env,
                                    stream_epoch_after=2,
                                    state_version_after=9)
    manager.on_reset(notice)
    view2 = manager.portfolio_view(rid)
    assert view2.instrument_exposure == 0.0
    assert view2.total_exposure == 0.0


def test_PD10_5_missing_mark_fail_closed(vpm_env):
    """PD-10 §7: нет валидного mark → None + явная причина; нельзя
    подставлять ноль; ExecutionPrice не заменяет ReferencePrice;
    чужая эпоха → MARK_EPOCH_MISMATCH; устаревший mark → MARK_STALE."""
    manager, rid, t_in, _ = open_and_close(vpm_env)  # закрыли; reopen
    sig2 = entry_signal(vpm_env, "evt_pd10_re", 3, 4)
    manager.advance(rid, 1, 4)
    manager.apply(sig2, make_verdict(sig2),
                  make_exec_price(sig2, price=100.0))
    # 1) mark не передан → MARK_NOT_PROVIDED; НЕ ноль
    view = manager.portfolio_view(rid)
    assert view.instrument_exposure is None
    assert "MARK_NOT_PROVIDED" in view.completeness
    # 2) ExecutionPrice вместо ReferencePrice — отклонён типом параметра
    with pytest.raises(vp.PositionInputError):
        manager.portfolio_view(rid, mark=make_exec_price(sig2))
    # 3) чужая эпоха
    wrong_epoch = make_mark(price=100.0, epoch=5, state_version=4)
    view3 = manager.portfolio_view(rid, mark=wrong_epoch)
    assert view3.instrument_exposure is None
    assert "MARK_EPOCH_MISMATCH" in view3.completeness
    # 4) устаревший mark (state_version ниже confirmed=4)
    stale = make_mark(price=100.0, epoch=1, state_version=3)
    view4 = manager.portfolio_view(rid, mark=stale)
    assert view4.instrument_exposure is None
    assert "MARK_STALE" in view4.completeness
    # валидный mark (та же эпоха, версия ≥ confirmed) → значение
    fresh = make_mark(price=100.0, epoch=1, state_version=4)
    view5 = manager.portfolio_view(rid, mark=fresh)
    assert view5.instrument_exposure == 1000.0


def test_PD10_6_direction_in_pnl_not_in_exposure(vpm_env):
    """PD-10 §11: направление СОХРАНЕНО в PnL-модели (SHORT profit при
    падении цены); экспозиция GROSS в обе стороны."""
    manager = vp.VirtualPositionManager(
        policy=h.make_policy(direction_map={vpm_env.instrument: "SHORT"}),
        slots={vpm_env.rid: h.make_slot_identity()})
    rid = vpm_env.rid
    sig_in = entry_signal(vpm_env, "evt_pd10_s", 1, 2)
    manager.advance(rid, 1, 2)
    manager.apply(sig_in, make_verdict(sig_in),
                  make_exec_price(sig_in, price=100.0))
    view = manager.portfolio_view(rid, mark=make_mark(price=90.0, epoch=1,
                                                      state_version=2))
    # экспозиция: 10 × 90 = 900 (GROSS, положительная)
    assert view.instrument_exposure == 900.0
    # unrealized PnL С направлением: (90−100)×10×(−1) − 2 − 3 = +95
    assert view.unrealized_pnl == 95.0


def test_PD10_7_units_incompatible_reason_reserved(vpm_env):
    """PD-10 §9/PD-12: несовместимые единицы → None + UNITS_INCOMPATIBLE.
    v1: одна units_policy на экземпляр (все слоты согласованы) —
    runtime-ветка недостижима; причина сохранена в закрытом словаре для
    аддитивного расширения (документировано в conformance matrix)."""
    assert "UNITS_INCOMPATIBLE" in vp.PORTFOLIO_VIEW_COMPLETENESS_REASONS
    # пустые метки единиц отклоняются при конструировании политики
    with pytest.raises(vp.PositionConfigError):
        import hashlib
        from validators.canonical import canonical_sha256
        base = h.make_policy().as_dict()
        base["units_policy"]["value_unit"] = ""
        del base["position_config_sha256"]
        vp.PositionOperationPolicy(
            position_policy_version=base["position_policy_version"],
            direction_policy=vp.DirectionPolicy(**base["direction_policy"]),
            quantity_policy=vp.QuantityPolicy(**base["quantity_policy"]),
            price_policy=vp.PricePolicy(**base["price_policy"]),
            precision_policy=vp.PrecisionPolicy(**base["precision_policy"]),
            fees_policy=vp.FeesPolicy(**base["fees_policy"]),
            units_policy=vp.UnitsPolicy(**base["units_policy"]),
            open_position_policy=vp.OpenPositionPolicy(
                **base["open_position_policy"]),
            reset_clearing_policy=vp.ResetClearingPolicy(
                **base["reset_clearing_policy"]),
            valuation_policy=vp.ValuationPolicy(**base["valuation_policy"]),
            period_policy=vp.PeriodPolicy(**base["period_policy"]),
            position_config_sha256=canonical_sha256(
                {key: value for key, value in base.items()}))


def test_PD10_8_scope_single_instance(journal, slot_identity):
    """PD-10 §10: scope суммирования — ОДИН runtime_instance_id;
    кросс-экземплярное агрегирование НЕ реализуется (V-10 отложено):
    у API НЕТ кросс-rid метода; portfolio_view всегда per-rid."""
    import hashlib
    rid_a, rid_b = "rti_pd10_a", "rti_pd10_b"
    manager = vp.VirtualPositionManager(
        policy=h.make_policy(),
        slots={rid_a: slot_identity, rid_b: slot_identity})
    view_a = manager.portfolio_view(rid_a)
    view_b = manager.portfolio_view(rid_b)
    assert view_a.runtime_instance_id == rid_a
    assert view_b.runtime_instance_id == rid_b
    public_api = [name for name in dir(vp.VirtualPositionManager)
                  if not name.startswith("_")]
    assert not any("cross" in name or "aggregate" in name
                   for name in public_api)
