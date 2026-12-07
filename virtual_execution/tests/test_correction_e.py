# virtual_execution/tests/test_correction_e.py
# SAMSUNG V4 — STAGE H7.5 PHASE 2 — CORRECTION E: UNIFIED FRESHNESS
# VALIDATION & QUARANTINED RID RESET ISOLATION (ТЗ §3/§4/§5/§7).
#
# CORRECTION E / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# Что доказывает этот модуль:
#   E-B (ТЗ §4) — строгие типы и одинаковая проверка во всех путях
#     (risk-фаза glue / capture / pre-flight / window gate):
#     1. confirmed_watermark=[True, 1] → INVALID;
#     2. confirmed_watermark=["1", "2"] → INVALID;
#     3. applied_watermark=[True, 2] → INVALID (capture, pre-flight,
#        risk-фаза);
#     4. view.stream_epoch=True → INVALID;
#     5. view.stream_epoch="1" → INVALID;
#     6. reset_version_anchor=True → INVALID;
#     7. reset_seen=1 → INVALID;
#     8. отсутствующий reset_seen → INVALID;
#     9. applied_watermark отсутствует (неконтрактное значение) в
#        обязательном контексте → fail-closed;
#     10. некорректный RESET-якорь в риск-фазе НЕ допускает Risk Gate;
#     11. одинаковый некорректный источник → РОВНО один код отказа в
#         risk/capture/pre-flight;
#     12. корректные штатные FLAT и OPEN проходят.
#     Каждая позиция проверяет и ОТСУТСТВИЕ побочных действий: Risk
#     Gate не вызван, ордер не создан, филл не создан.
#   E-C (ТЗ §5) — RESET карантинного RID:
#     1. карантин остаётся; 2. глобального halt нет; 3. B продолжает;
#     4. следующий батч — A заблокирован, B обрабатывается;
#     5. никаких ордеров/филлов A от RESET; 6. recover/RESET не снимают
#     карантин; 7. настоящее глобальное нарушение — halt.
#
# Метод: реальный стек + пер-rid armable прокси РЕАЛЬНОГО VPM
# (DProxy из Correction D + сырые подмены view/freshness для E-B).

from __future__ import annotations

import dataclasses
from types import SimpleNamespace

import pytest

import virtual_execution as ve
import virtual_position as vp
from test_correction_c import (
    CapturingRiskContextFactory,
    _bar,
    _bar_payload,
    _composition as _c_composition,
    _engine_signal_and_verdict,
    _journal_records,
)
from test_correction_d import DProxy, SENTINEL, _order_created_for, _rid_by_run

from stack import INSTRUMENT_X, H75Stack, make_bar_event, make_reset_event

MARKER = pytest.mark.h75_impl


class EProxy(DProxy):
    """Correction E прокси: сырые подмены view.stream_epoch (через
    dataclasses.replace РЕАЛЬНОГО frozen PositionView) и
    freshness["confirmed_watermark"] (канал portfolio_freshness) поверх
    DProxy (reset_seen/reset_anchor/applied/confirmed/epoch_floor)."""

    def __init__(self, inner) -> None:
        super().__init__(inner)
        self.fresh_confirmed_raw = SENTINEL   # fresh["confirmed_watermark"]
        self.view_epoch_raw = SENTINEL        # view.stream_epoch
        self.view_override = SENTINEL         # ЦЕЛИКОМ view (OPEN-сценарий)

    def position_view(self, rid: str):
        if self.view_override is not SENTINEL:
            return self.view_override
        view = super().position_view(rid)
        if self.view_epoch_raw is not SENTINEL and view is not None:
            view = dataclasses.replace(view,
                                       stream_epoch=self.view_epoch_raw)
        return view

    def portfolio_view(self, rid: str, **kwargs):
        base = super().portfolio_view(rid, **kwargs)
        if self.fresh_confirmed_raw is SENTINEL:
            return base
        fresh = dict(base.freshness)
        if self.fresh_confirmed_raw is None:
            fresh.pop("confirmed_watermark", None)
        else:
            fresh["confirmed_watermark"] = self.fresh_confirmed_raw
        return SimpleNamespace(freshness=fresh, as_dict=base.as_dict,
                               runtime_instance_id=base.runtime_instance_id)


def _composition(stack, proxy, factory):
    composition = _c_composition(stack, proxy, factory)
    stack.engine._state_source = ve.VpmPositionStateSource(proxy)
    return composition


def _warm_order(stack, proxy, factory, prefix):
    """Прогрев + ордер: bars seq 1-2 (interleaved)."""
    composition = _composition(stack, proxy, factory)
    composition.run([_bar(f"{prefix}-0", 1, 1), _bar(f"{prefix}-1", 2, 2)],
                    mode="interleaved")
    assert len(stack.engine.pending_orders()) == 1
    return composition


def _window_outcomes(composition) -> list:
    return [outcome for record in
            composition.detailed_report()["event_records"]
            for outcome in (record.get("window_outcomes") or [])]


def _last_not_created_reason(stack) -> str:
    records = _journal_records(stack.engine, "order_not_created")
    return (records[-1]["payload"] or {}).get("reason")


# ==================================================================
# §4 — CORRECTION E-B: STRICT TYPES & UNIFORM VALIDATION
# ==================================================================


@MARKER
class TestStrictTypeChecksE:
    """ТЗ §4 п.1-9: нестрогие типы watermark/epoch/RESET-якорей →
    типизированный fail-closed отказ; никаких int()-сокрытий."""

    def test_confirmed_bool_component_invalid(self):
        """п.1: confirmed_watermark=[True, 1] — bool-компонент → INVALID
        в risk-фазе (ранее int(True)==1 скрывал подмену)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = EProxy(stack.vpm)
        proxy.fresh_confirmed_raw = [True, 1]
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("pe-a0", 1, 1)], mode="interleaved")
        result = composition.run([_bar("pe-a1", 2, 2)], mode="interleaved")
        assert result.orders_created == 0
        assert _last_not_created_reason(stack) == "POSITION_VIEW_INVALID"
        assert factory.contexts == []            # Risk Gate не вызван
        assert _order_created_for(stack, stack.primary_rid()) == 0
        assert _journal_records(stack.engine, "fill_created") == []

    def test_confirmed_string_components_invalid(self):
        """п.2: confirmed_watermark=["1", "2"] — числовые строки не
        принимаются (никакой int()-нормализации) → INVALID."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = EProxy(stack.vpm)
        proxy.fresh_confirmed_raw = ["1", "2"]
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("pe-b0", 1, 1)], mode="interleaved")
        result = composition.run([_bar("pe-b1", 2, 2)], mode="interleaved")
        assert result.orders_created == 0
        assert _last_not_created_reason(stack) == "POSITION_VIEW_INVALID"
        assert factory.contexts == []
        assert _journal_records(stack.engine, "fill_created") == []

    def test_applied_bool_component_invalid_all_paths(self):
        """п.3: applied_watermark=[True, 2] — INVALID во ВСЕХ
        соответствующих путях (capture движка; pre-flight fill-фазы)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        signal, verdict = _engine_signal_and_verdict(stack)
        proxy = EProxy(stack.vpm)
        proxy.applied_raw = [True, 2]
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=ve.VpmPositionStateSource(proxy))
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == "POSITION_VIEW_INVALID"
        assert engine.pending_orders() == ()
        assert _journal_records(engine, "fill_created") == []
        # pre-flight: ордер создан при честном источнике, подмена ПОСЛЕ
        stack2 = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                          execution_enabled=True)
        factory2 = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy2 = EProxy(stack2.vpm)
        composition = _warm_order(stack2, proxy2, factory2, "pe-c")
        proxy2.applied_raw = [True, 2]
        composition.run([_bar("pe-c2", 3, 3)], mode="interleaved")
        outcomes = _window_outcomes(composition)
        assert outcomes[-1]["kind"] == "EVALUATION_ERROR"
        assert outcomes[-1]["detail"]["reason"] == "POSITION_VIEW_INVALID"
        assert _journal_records(stack2.engine, "fill_created") == []

    def test_view_epoch_bool_invalid(self):
        """п.4: view.stream_epoch=True — bool НЕ является int → INVALID
        в risk-фазе (раньше True==1 проходил сравнения)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = EProxy(stack.vpm)
        proxy.view_epoch_raw = True
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("pe-d0", 1, 1)], mode="interleaved")
        result = composition.run([_bar("pe-d1", 2, 2)], mode="interleaved")
        assert result.orders_created == 0
        assert _last_not_created_reason(stack) == "POSITION_VIEW_INVALID"
        assert factory.contexts == []
        assert _journal_records(stack.engine, "fill_created") == []

    def test_view_epoch_string_invalid(self):
        """п.5: view.stream_epoch="1" — числовая строка не принимается
        → INVALID."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = EProxy(stack.vpm)
        proxy.view_epoch_raw = "1"
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("pe-e0", 1, 1)], mode="interleaved")
        result = composition.run([_bar("pe-e1", 2, 2)], mode="interleaved")
        assert result.orders_created == 0
        assert _last_not_created_reason(stack) == "POSITION_VIEW_INVALID"
        assert factory.contexts == []

    def test_view_epoch_bool_invalid_capture(self):
        """п.4 (движок): view.stream_epoch=True в _capture_snapshot →
        INVALID (одинаковая проверка с glue)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        signal, verdict = _engine_signal_and_verdict(stack)
        proxy = EProxy(stack.vpm)
        proxy.view_epoch_raw = True
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=ve.VpmPositionStateSource(proxy))
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == "POSITION_VIEW_INVALID"
        assert engine.pending_orders() == ()

    def test_reset_anchor_bool_invalid_engine_and_glue(self):
        """п.6: reset_version_anchor=True — bool НЕ int → INVALID
        (capture движка); в glue риск-фазы Risk Gate НЕ вызван."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        signal, verdict = _engine_signal_and_verdict(stack)
        proxy = EProxy(stack.vpm)
        proxy.reset_anchor_raw = True
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=ve.VpmPositionStateSource(proxy))
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == "POSITION_VIEW_INVALID"
        assert engine.pending_orders() == ()
        # glue risk-фаза: RESET-якорь проверяется ДО Risk Gate (E-A)
        stack2 = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                          execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy2 = EProxy(stack2.vpm)
        proxy2.reset_anchor_raw = True
        composition = _composition(stack2, proxy2, factory)
        composition.run([_bar("pe-f0", 1, 1)], mode="interleaved")
        result = composition.run([_bar("pe-f1", 2, 2)], mode="interleaved")
        assert result.orders_created == 0
        assert _last_not_created_reason(stack2) == "POSITION_VIEW_INVALID"
        assert factory.contexts == []

    def test_reset_seen_int_invalid(self):
        """п.7: reset_seen=1 (int) — НАСТОЯЩИЙ bool обязателен →
        INVALID (никакой bool(value)-нормализации)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        signal, verdict = _engine_signal_and_verdict(stack)
        proxy = EProxy(stack.vpm)
        proxy.reset_seen_raw = 1
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=ve.VpmPositionStateSource(proxy))
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == "POSITION_VIEW_INVALID"
        assert "reset_seen" in str(outcome.detail)
        assert engine.pending_orders() == ()
        # glue risk-фаза тоже (E-A: reset_seen в риск-фазе)
        stack2 = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                          execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy2 = EProxy(stack2.vpm)
        proxy2.reset_seen_raw = 1
        composition = _composition(stack2, proxy2, factory)
        composition.run([_bar("pe-g0", 1, 1)], mode="interleaved")
        result = composition.run([_bar("pe-g1", 2, 2)], mode="interleaved")
        assert result.orders_created == 0
        assert _last_not_created_reason(stack2) == "POSITION_VIEW_INVALID"
        assert factory.contexts == []

    def test_reset_seen_missing_invalid(self):
        """п.8: отсутствующий reset_seen → INVALID (обязательное поле;
        никакой подстановки False)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        signal, verdict = _engine_signal_and_verdict(stack)
        proxy = EProxy(stack.vpm)
        proxy.reset_seen_raw = None              # ключ удаляется
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=ve.VpmPositionStateSource(proxy))
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == "POSITION_VIEW_INVALID"
        assert "reset_seen" in str(outcome.detail)
        assert engine.pending_orders() == ()

    def test_applied_missing_fail_closed(self):
        """п.9: applied_watermark отсутствует (неконтрактное значение
        вместо None | [int, int]) в обязательном контексте → fail-closed
        INVALID; Risk Gate не вызван; ордер не создан."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = EProxy(stack.vpm)
        proxy.applied_raw = "absent"
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("pe-h0", 1, 1)], mode="interleaved")
        result = composition.run([_bar("pe-h1", 2, 2)], mode="interleaved")
        assert result.orders_created == 0
        assert _last_not_created_reason(stack) == "POSITION_VIEW_INVALID"
        assert factory.contexts == []
        assert _journal_records(stack.engine, "fill_created") == []

    def test_bad_reset_anchor_no_risk_gate(self):
        """п.10 (усиление п.6): некорректный RESET-якорь в риск-фазе
        (строка вместо int) — Risk Gate НЕ вызван, RiskContext НЕ
        построен, ордер/филл не созданы."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = EProxy(stack.vpm)
        proxy.reset_anchor_raw = "7"
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("pe-i0", 1, 1)], mode="interleaved")
        result = composition.run([_bar("pe-i1", 2, 2)], mode="interleaved")
        assert factory.contexts == []            # RiskContext не строился
        assert result.orders_created == 0
        assert _journal_records(stack.engine, "fill_created") == []
        assert _last_not_created_reason(stack) == "POSITION_VIEW_INVALID"


@MARKER
class TestUniformClassificationE:
    """ТЗ §4 п.11-12: одинаковые трактовки и штатные пути."""

    def test_same_source_same_code_all_paths(self):
        """п.11: одинаковый некорректный источник (confirmed=[True,1])
        получает РОВНО один код (POSITION_VIEW_INVALID) в risk-фазе
        glue, capture движка и pre-flight fill-фазы."""
        # glue risk-фаза
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = EProxy(stack.vpm)
        proxy.fresh_confirmed_raw = [True, 1]
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("pe-j0", 1, 1)], mode="interleaved")
        composition.run([_bar("pe-j1", 2, 2)], mode="interleaved")
        glue_reason = _last_not_created_reason(stack)
        assert glue_reason == "POSITION_VIEW_INVALID"
        # capture движка (СВЕЖИЙ стек: seq-прогрев не должен дублироваться)
        stack3 = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                          execution_enabled=True)
        signal, verdict = _engine_signal_and_verdict(stack3)
        proxy2 = EProxy(stack3.vpm)
        proxy2.fresh_confirmed_raw = [True, 1]
        engine = ve.ExecutionEngine(
            policy=stack3.position_policy, config=stack3.execution_config,
            state_source=ve.VpmPositionStateSource(proxy2))
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == glue_reason     # РОВНО тот же код
        # pre-flight fill-фазы: confirmed попадает в pre-flight РОВНО
        # через window-gate геттер confirmed_watermark (raw подмена того
        # же некорректного значения [True, 1])
        stack2 = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                          execution_enabled=True)
        factory2 = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy3 = EProxy(stack2.vpm)
        composition2 = _warm_order(stack2, proxy3, factory2, "pe-j")
        proxy3.confirmed_raw = [True, 1]
        composition2.run([_bar("pe-j2", 3, 3)], mode="interleaved")
        outcomes = _window_outcomes(composition2)
        assert outcomes[-1]["kind"] == "EVALUATION_ERROR"
        assert outcomes[-1]["detail"]["reason"] == glue_reason
        assert _journal_records(stack2.engine, "fill_created") == []

    def test_valid_flat_state_still_passes(self):
        """п.12 (FLAT): штатное FLAT-состояние с корректными типами
        проходит все проверки; ордер создаётся (никакой избыточной
        строгости на честных данных)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = EProxy(stack.vpm)
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("pe-k0", 1, 1)], mode="interleaved")
        result = composition.run([_bar("pe-k1", 2, 2)], mode="interleaved")
        assert result.orders_created == 1
        assert len(factory.contexts) == 1        # Risk Gate вызван
        ctx = factory.contexts[0]
        assert ctx["active_positions_count"] == 0    # подтверждённый FLAT
        assert isinstance(ctx["active_positions_count"], int)
        assert ctx["stream_epoch"] == 1   # сигнальная эпоха (pre-advance)

    def test_valid_open_state_still_passes(self):
        """п.12 (OPEN): штатное OPEN-состояние (валидные контракту поля)
        проходит; Risk Gate получает подтверждённое количество 1."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = EProxy(stack.vpm)
        proxy.view_override = vp.PositionView(
            position_id="p_live", direction="LONG", status=vp.OPEN,
            opened_qty=10.0, remaining_qty=10.0, avg_entry_price=100.5,
            accrued_entry_fee=0.0, fees_paid_total=0.0, realized_pnl=0.0,
            opened_event_anchor={"event_id": "pe-k0"},
            stream_epoch=1, last_transition_anchor=None,
            pnl_unresolved=False, closed_by=None)
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("pe-l0", 1, 1)], mode="interleaved")
        result = composition.run([_bar("pe-l1", 2, 2)], mode="interleaved")
        # строгая freshness-валидация OPEN ПРОЙДЕНА: RiskContext
        # построен, Risk Gate вызван, получено ПОДТВЕРЖДЁННОЕ
        # количество 1 (никакого фиктивного нуля); движковый исход —
        # валидный СЕМАНТИЧЕСКИЙ отказ ENTRY при открытой позиции
        # (POSITION_OPEN_ENTRY_IGNORED), а НЕ freshness-отказ
        assert len(factory.contexts) == 1
        ctx = factory.contexts[0]
        assert ctx["active_positions_count"] == 1    # подтверждённый OPEN
        assert ctx["instrument_positions_count"] == 1
        assert _last_not_created_reason(stack) == "POSITION_OPEN_ENTRY_IGNORED"
        assert _journal_records(stack.engine, "fill_created") == []


# ==================================================================
# §5 — CORRECTION E-C: QUARANTINED RID RESET ISOLATION
# ==================================================================


@MARKER
class TestQuarantinedRidResetIsolation:
    """ТЗ §5 п.1-7: RESET карантинного RID — audit-only skip всего
    RESET-протокола; карантин сохраняется; глобальный halt НЕ
    выполняется; независимые RID продолжают работу."""

    def _blocked_a(self, proxy, stack, composition, rid_a):
        """Прогрев + два сигнальных отказа A → локальный карантин A."""
        composition.run([
            make_bar_event("pe-m0", INSTRUMENT_X, "run_y", 1,
                           "2026-12-01T10:01:00Z", 1, _bar_payload(1)),
            make_bar_event("pe-m1", INSTRUMENT_X, "run_y", 2,
                           "2026-12-01T10:02:00Z", 1, _bar_payload(2)),
            make_bar_event("pe-m2", INSTRUMENT_X, "run_y", 3,
                           "2026-12-01T10:03:00Z", 1, _bar_payload(3)),
        ], mode="interleaved")
        assert rid_a in stack.engine.blocked_runtime_instances()

    def test_reset_keeps_quarantine(self):
        """п.1: RID A уже заблокирован, приходит RESET A — карантин
        остаётся; RESET-протокол НЕ исполняется (audit-only
        reset_skips; никакой мутации состояния)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x"),
                                 (INSTRUMENT_X, "run_y")],
                         execution_enabled=True)
        rid_a = _rid_by_run(stack)["run_y"]
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = EProxy(stack.vpm)
        proxy.rid_modes = {rid_a: "none"}
        composition = _composition(stack, proxy, factory)
        self._blocked_a(proxy, stack, composition, rid_a)
        confirmed_before = stack.vpm.confirmed_watermark(rid_a)
        anchor_before = stack.vpm.reset_version_anchor(rid_a)
        composition.run([
            make_reset_event("pe-m-reset", INSTRUMENT_X, "run_y", 4,
                             "2026-12-01T10:04:00Z"),
        ], mode="interleaved")
        assert rid_a in stack.engine.blocked_runtime_instances()
        skip = composition.detailed_report().get("reset_skips", [])
        assert len(skip) == 1 and \
            skip[0]["runtime_instance_id"] == rid_a
        assert skip[0]["reason"] == "EXECUTION_BLOCKED_QUARANTINE"
        # состояние экземпляра НЕ изменено (никакого частичного RESET)
        assert stack.vpm.confirmed_watermark(rid_a) == confirmed_before
        assert stack.vpm.reset_version_anchor(rid_a) == anchor_before
        assert composition.detailed_report()["resets"] == []

    def test_reset_no_global_halt(self):
        """п.2: RESET карантинного A НЕ вызывает глобальный halt и НЕ
        останавливает доставку (прежний код halt'ил по факту
        карантина)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x"),
                                 (INSTRUMENT_X, "run_y")],
                         execution_enabled=True)
        rid_a = _rid_by_run(stack)["run_y"]
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = EProxy(stack.vpm)
        proxy.rid_modes = {rid_a: "none"}
        composition = _composition(stack, proxy, factory)
        self._blocked_a(proxy, stack, composition, rid_a)
        result = composition.run([
            make_reset_event("pe-n-reset", INSTRUMENT_X, "run_y", 4,
                             "2026-12-01T10:04:00Z"),
        ], mode="interleaved")
        assert not result.halted
        assert not composition.delivery_stopped

    def test_b_continues_after_reset_a(self):
        """п.3: RID B продолжает работу после RESET A — B создаёт ордер
        в ТОМ ЖЕ батче, где RESET карантинного A."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x"),
                                 (INSTRUMENT_X, "run_y")],
                         execution_enabled=True)
        rids = _rid_by_run(stack)
        rid_a, rid_b = rids["run_y"], rids["run_x"]
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = EProxy(stack.vpm)
        proxy.rid_modes = {rid_a: "none"}
        composition = _composition(stack, proxy, factory)
        self._blocked_a(proxy, stack, composition, rid_a)
        result = composition.run([
            make_reset_event("pe-o-reset", INSTRUMENT_X, "run_y", 4,
                             "2026-12-01T10:04:00Z"),
            make_bar_event("pe-o0", INSTRUMENT_X, "run_x", 1,
                           "2026-12-01T10:05:00Z", 1, _bar_payload(4)),
            make_bar_event("pe-o1", INSTRUMENT_X, "run_x", 2,
                           "2026-12-01T10:06:00Z", 1, _bar_payload(5)),
        ], mode="interleaved")
        assert not result.halted
        assert result.orders_created == 1
        assert _order_created_for(stack, rid_b) == 1
        assert _order_created_for(stack, rid_a) == 0

    def test_next_batch_a_blocked_b_processed(self):
        """п.4: следующий batch с A и B — A остаётся заблокирован
        (audit-only skip), B обрабатывается нормально."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x"),
                                 (INSTRUMENT_X, "run_y")],
                         execution_enabled=True)
        rids = _rid_by_run(stack)
        rid_a, rid_b = rids["run_y"], rids["run_x"]
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = EProxy(stack.vpm)
        proxy.rid_modes = {rid_a: "none"}
        composition = _composition(stack, proxy, factory)
        self._blocked_a(proxy, stack, composition, rid_a)
        reset_run = composition.run([
            make_reset_event("pe-p-reset", INSTRUMENT_X, "run_y", 4,
                             "2026-12-01T10:04:00Z"),
        ], mode="interleaved")
        # RESET карантинного A в ЭТОМ батче: ранний audit-only skip
        reset_report = composition.detailed_report()
        assert len(reset_report.get("reset_skips", [])) == 1
        assert reset_report["reset_skips"][0]["runtime_instance_id"]             == rid_a
        assert reset_report["reset_skips"][0]["event_id"] == "pe-p-reset"
        assert not reset_run.halted
        next_batch = composition.run([
            make_bar_event("pe-p0", INSTRUMENT_X, "run_y", 6,
                           "2026-12-01T10:05:00Z", 1, _bar_payload(4)),
            make_bar_event("pe-p1", INSTRUMENT_X, "run_x", 1,
                           "2026-12-01T10:06:00Z", 1, _bar_payload(5)),
            make_bar_event("pe-p2", INSTRUMENT_X, "run_x", 2,
                           "2026-12-01T10:07:00Z", 1, _bar_payload(6)),
        ], mode="interleaved")
        assert not next_batch.halted
        assert rid_a in stack.engine.blocked_runtime_instances()
        assert next_batch.orders_created == 1
        assert _order_created_for(stack, rid_b) == 1
        assert _order_created_for(stack, rid_a) == 0
        # событие A (p0) после RESET_REQUESTED той же эпохи диспетчер
        # отвергает (audit-only delivery_failure) — НИКАКИХ
        # ордеров/филлов A; карантин жив; доставка продолжается
        assert _order_created_for(stack, rid_a) == 0
        assert _journal_records(stack.engine, "fill_created") == []

    def test_reset_creates_no_orders_or_fills_for_a(self):
        """п.5: RESET карантинного A не создаёт ордеров или филлов для
        A (никаких мутаций; аудит — reset_skips, НЕ resets)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x"),
                                 (INSTRUMENT_X, "run_y")],
                         execution_enabled=True)
        rid_a = _rid_by_run(stack)["run_y"]
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = EProxy(stack.vpm)
        proxy.rid_modes = {rid_a: "none"}
        composition = _composition(stack, proxy, factory)
        self._blocked_a(proxy, stack, composition, rid_a)
        composition.run([
            make_reset_event("pe-q-reset", INSTRUMENT_X, "run_y", 4,
                             "2026-12-01T10:04:00Z"),
        ], mode="interleaved")
        a_created = [record for record
                     in _journal_records(stack.engine, "order_created")
                     if record["payload"]["order"]["runtime_instance_id"]
                     == rid_a]
        a_filled = [record for record
                    in _journal_records(stack.engine, "fill_created")
                    if record["payload"].get("runtime_instance_id")
                    == rid_a]
        assert a_created == [] and a_filled == []
        assert composition.detailed_report()["resets"] == []
        assert len(stack.engine.pending_orders(rid_a)) == 0

    def test_recover_and_reset_do_not_release_quarantine(self):
        """п.6: никакого автоматического снятия карантина через recover()
        или RESET (повторный run() разрешён, карантин жив)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x"),
                                 (INSTRUMENT_X, "run_y")],
                         execution_enabled=True)
        rid_a = _rid_by_run(stack)["run_y"]
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = EProxy(stack.vpm)
        proxy.rid_modes = {rid_a: "none"}
        composition = _composition(stack, proxy, factory)
        self._blocked_a(proxy, stack, composition, rid_a)
        composition.run([
            make_reset_event("pe-r-reset", INSTRUMENT_X, "run_y", 4,
                             "2026-12-01T10:04:00Z"),
        ], mode="interleaved")
        assert rid_a in stack.engine.blocked_runtime_instances()
        stack.engine.recover()
        assert rid_a in stack.engine.blocked_runtime_instances()
        # второй RESET карантинного A — снова skip, карантин жив
        composition.run([
            make_reset_event("pe-r-reset2", INSTRUMENT_X, "run_y", 5,
                             "2026-12-01T10:05:00Z"),
        ], mode="interleaved")
        assert rid_a in stack.engine.blocked_runtime_instances()
        assert not composition.delivery_stopped

    def test_true_global_integrity_violation_still_halts(self):
        """п.7: настоящее глобальное нарушение целостности по-прежнему
        вызывает глобальный halt: fill-фаза fail-closed (pre-flight
        STALE при изменении RESET-якорей — ордер заморожен) → halt →
        delivery_stopped → run() запрещён до владельческого разрешения;
        карантинный механизм E-C НЕ распространяется на этот класс."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = EProxy(stack.vpm)
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("pe-s0", 1, 1), _bar("pe-s1", 2, 2)],
                        mode="interleaved")
        assert len(stack.engine.pending_orders()) == 1
        proxy.reset_anchor_delta = 1
        result = composition.run([_bar("pe-s2", 3, 3)], mode="interleaved")
        assert result.halted
        assert composition.delivery_stopped
        assert stack.engine.blocked_runtime_instances() == ()
        with pytest.raises(ve.ExecutionStateError):
            composition.run([_bar("pe-s3", 4, 4)], mode="interleaved")
        composition.resume_delivery_after_owner_review()
        assert not composition.delivery_stopped

