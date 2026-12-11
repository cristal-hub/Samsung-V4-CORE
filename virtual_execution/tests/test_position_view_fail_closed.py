# virtual_execution/tests/test_position_view_fail_closed.py
# SAMSUNG V4 — STAGE H.7.5 PHASE 2 — CORRECTION A: FAIL-CLOSED POSITION
# VIEW (ТЗ CORRECTION A §4.2/§4.3 — независимый аудит implementation V1).
#
# CORRECTION A / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# Что доказывает этот модуль (ТЗ CORRECTION A §4.2, §4.3):
#   * валидный пустой Position View  → ПОДТВЕРЖДЁННЫЙ 0 (не блокируется);
#   * валидный Position View с одной позицией → 1;
#   * VPM unavailable  → fail-closed (типизированный отказ; Risk Gate
#     НЕ вызывается; VirtualOrder/VirtualFill НЕ создаются);
#   * VPM ambiguous    → fail-closed (тот же протокол);
#   * stale view       → fail-closed (POSITION_VIEW_STALE);
#   * invalid view     → fail-closed (POSITION_VIEW_INVALID);
#   * неожиданное исключение VPM → fail-closed (никакой подмены нулём);
#   * ни в одном ошибочном сценарии Risk Gate не получает подставленный 0;
#   * ни в одном ошибочном сценарии не создаются VirtualOrder/VirtualFill;
#   * ExecutionJournal содержит корректную диагностическую запись
#     order_not_created(POSITION_VIEW_*, stage=risk_context_position_view);
#   * корректный нулевой view НЕ блокируется ошибочно (ордер создаётся).
#
# Метод: РЕАЛЬНЫЙ стек принятых компонентов (H.2→H.3→H.5→H.6→H.7.0→
# H.7.1→H.7.2.5→H.7.3.1) + armable duck-typed прокси РЕАЛЬНОГО VPM
# (интерцепция ТОЛЬКО канала position_view/portfolio_view/epoch_floor —
# все прочие вызовы делегируются реальному VPM). Прокси — тестовый
# instrument unreliable-channel; production-путь неизменен.

from __future__ import annotations

from types import SimpleNamespace

import pytest

import virtual_execution as ve
import virtual_position as vp
from runtime_orchestration.event_loop import deterministic_stream_merge
from virtual_position.dictionaries import CLOSED_STATUS, FLAT, OPEN

from stack import INSTRUMENT_X, H75Stack, make_bar_event

MARKER = pytest.mark.h75_impl


def _bar(event_id, seq, minute, *, run_id="run_x"):
    value = 100.0 + seq
    return make_bar_event(event_id, INSTRUMENT_X, run_id, seq,
                          f"2026-12-01T10:{minute:02d}:00Z", 1,
                          {"open": value, "high": value + 1.0,
                           "low": value - 1.0, "close": value + 0.5,
                           "volume": 10.0 + seq})


class ArmedVpmProxy:
    """Duck-typed прокси РЕАЛЬНОГО VPM с armable отказами канала
    position view (единственный интерцептируемый канал — CORRECTION A).
    Все прочие атрибуты/методы делегируются реальному VPM без изменений."""

    def __init__(self, inner) -> None:
        self._inner = inner
        # pass | none | raise_input | raise_runtime | wrong_type |
        # closed_status
        self.mode = "pass"
        self.epoch_floor_override = None

    def __getattr__(self, name):
        return getattr(self._inner, name)

    def position_view(self, rid: str):
        if self.mode == "none":
            # [ФАКТ manager.py:1731-1732] — unknown rid → None
            return None
        if self.mode == "raise_input":
            # [ФАКТ manager.py:1747-1751] — >1 открытых слотов → cut
            raise vp.PositionInputError(
                f"position_view({rid!r}): >1 открытых слотов — v1 view "
                "требует селектор слота")
        if self.mode == "raise_runtime":
            raise RuntimeError(
                "непредвиденный отказ канала данных VPM (armed test)")
        if self.mode == "wrong_type":
            # структурно невалидный envelope (не PositionView)
            return SimpleNamespace(
                status=OPEN, direction="LONG", remaining_qty=10.0,
                stream_epoch=1, position_id="p_forged")
        if self.mode == "closed_status":
            # РЕАЛЬНЫЙ PositionView со статусом вне {FLAT, OPEN} для
            # position_view текущего слота (структурный отказ)
            return vp.PositionView(
                position_id="p1", direction="LONG", status=CLOSED_STATUS,
                opened_qty=10.0, remaining_qty=10.0, avg_entry_price=100.0,
                accrued_entry_fee=2.0, fees_paid_total=2.0,
                realized_pnl=None, opened_event_anchor=None,
                stream_epoch=1, last_transition_anchor=None,
                pnl_unresolved=False, closed_by=None)
        return self._inner.position_view(rid)

    def portfolio_view(self, rid: str, **kwargs):
        if self.mode == "raise_input":
            raise vp.PositionInputError(
                f"portfolio_view({rid!r}): >1 открытых слотов — v1 view "
                "требует селектор слота")
        return self._inner.portfolio_view(rid, **kwargs)

    def epoch_floor(self, rid: str):
        if self.epoch_floor_override is not None:
            return self.epoch_floor_override
        return self._inner.epoch_floor(rid)


class CapturingRiskContextFactory:
    """Обёртка PD-16 glue-фабрики RiskContext: фиксирует РОВНО те поля,
    которые получил бы Risk Gate (проверка «никакого фиктивного нуля»)."""

    def __init__(self, inner) -> None:
        self._inner = inner
        self.contexts: list = []

    def __call__(self, fields):
        self.contexts.append(dict(fields))
        return self._inner(fields)


def _armed_composition(stack: H75Stack, proxy: ArmedVpmProxy,
                       factory: CapturingRiskContextFactory,
                       *, engine=None):
    """Отдельный composition root вокруг прокси (реальные зависимости
    стека; тот же публичный конструктор — никакой приватной зашивки)."""
    return ve.ExecutionCompositionRoot(
        position_policy=stack.position_policy,
        execution_config=stack.execution_config,
        position_manager=proxy,
        event_loop=stack.loop,
        decision_input_adapter=stack.adapter,
        decision_engine=stack.decision_engine,
        stream_reader=stack.reader,
        signal_interpreter=stack.interpreter,
        risk_gate=stack.gate,
        risk_context_factory=factory,
        stream_merge=deterministic_stream_merge,
        instance_reactivator=stack._reactivate,
        instance_resolver=lambda rid: stack.instances[rid],
        price_provider=stack.price_provider,
        engine=engine or stack.engine,
    )


def _journal_records(stack: H75Stack, kind: str) -> list:
    return [record for record in stack.engine.journal.all_records()
            if record["kind"] == kind]


def _view_failure_records(stack: H75Stack) -> list:
    return [record for record in _journal_records(stack, "order_not_created")
            if (record.get("payload") or {}).get("stage")
            == "risk_context_position_view"]


def _assert_no_order_fill(stack: H75Stack) -> None:
    """Ни VirtualOrder, ни VirtualFill в ошибочном сценарии; PJ не несёт
    НИ ОДНОГО transition (позиционное состояние VPM не мутировано;
    advance_confirmation от штатного watermark-протокола — норма)."""
    assert list(stack.engine.pending_orders()) == []
    for kind in ("order_created", "fill_created", "fill_applied"):
        assert _journal_records(stack, kind) == []
    transitions = [record for record in stack.vpm.journal.all_records()
                   if record["kind"] == "transition"]
    assert transitions == []


@MARKER
class TestConfirmedCounts:
    def test_valid_empty_view_confirmed_zero_not_blocked(self):
        """Валидный пустой (FLAT) Position View → подтверждённый 0 в
        RiskContext; корректный ноль НЕ блокируется ошибочно — ордер
        создаётся штатно (сценарий 2 ТЗ §9)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = ArmedVpmProxy(stack.vpm)
        composition = _armed_composition(stack, proxy, factory)
        result = composition.run([_bar("pv-b0", 1, 1), _bar("pv-b1", 2, 2)],
                                 mode="interleaved")
        assert not result.halted
        # первый сигнальный бар: FLAT-view → подтверждённый 0
        assert len(factory.contexts) >= 1
        first = factory.contexts[0]
        assert first["active_positions_count"] == 0
        assert first["instrument_positions_count"] == 0
        assert first["provided_sections"] == ("PORTFOLIO_POSITIONS",)
        # подтверждённый 0 НЕ блокируется: ордер создан
        assert result.orders_created == 1
        assert len(_journal_records(stack, "order_created")) == 1

    def test_valid_open_view_confirmed_one(self):
        """Валидный Position View с одной позицией → 1 в RiskContext
        (после fill-before-advance позиция OPEN)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = ArmedVpmProxy(stack.vpm)
        composition = _armed_composition(stack, proxy, factory)
        result = composition.run([_bar("po-b0", 1, 1), _bar("po-b1", 2, 2),
                                  _bar("po-b2", 3, 3), _bar("po-b3", 4, 4)],
                                 mode="interleaved")
        assert not result.halted
        assert result.fills_applied == 1
        # позиция OPEN → следующий сигнальный контекст несёт 1
        counts = [(context["active_positions_count"],
                   context["instrument_positions_count"])
                  for context in factory.contexts]
        assert counts[0] == (0, 0)     # до вхождения
        assert counts[-1] == (1, 1)    # после fill (OPEN; PD-2-зеркало)
        assert stack.vpm.position_view(stack.primary_rid()).status == OPEN


@MARKER
class TestFailClosedOnReadFailures:
    def test_vpm_unavailable_fail_closed(self):
        """VPM unavailable (position_view == None [ФАКТ
        manager.py:1731-1732]) → типизированный fail-closed: Risk Gate
        НЕ вызван; ордер/филл не созданы; диагностическая запись EJ."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = ArmedVpmProxy(stack.vpm)
        proxy.mode = "none"
        composition = _armed_composition(stack, proxy, factory)
        composition.run([_bar("un-b0", 1, 1)], mode="interleaved")   # прогрев: NO_SIGNAL
        result = composition.run([_bar("un-b1", 2, 2)], mode="interleaved")
        assert not result.halted          # одиночный отказ: доставка жива
        assert result.orders_created == 0
        assert result.orders_not_created == 1
        assert factory.contexts == []     # Risk Gate НЕ получил контекст
        failures = _view_failure_records(stack)
        assert len(failures) == 1
        payload = failures[0]["payload"]
        assert payload["reason"] == "POSITION_VIEW_UNAVAILABLE"
        assert payload["stage"] == "risk_context_position_view"
        assert payload["detail"]["risk_gate_invoked"] is False
        _assert_no_order_fill(stack)

    def test_vpm_ambiguous_fail_closed(self):
        """VPM ambiguous (PositionInputError >1 слота [ФАКТ
        manager.py:1747-1751]) → POSITION_VIEW_AMBIGUOUS; тот же
        fail-closed протокол."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = ArmedVpmProxy(stack.vpm)
        proxy.mode = "raise_input"
        composition = _armed_composition(stack, proxy, factory)
        composition.run([_bar("am-b0", 1, 1)], mode="interleaved")   # прогрев: NO_SIGNAL
        result = composition.run([_bar("am-b1", 2, 2)], mode="interleaved")
        assert result.orders_created == 0
        assert factory.contexts == []
        failures = _view_failure_records(stack)
        assert len(failures) == 1
        assert failures[0]["payload"]["reason"] == \
            "POSITION_VIEW_AMBIGUOUS"
        _assert_no_order_fill(stack)

    def test_stale_view_fail_closed(self):
        """Stale view (epoch_floor другой эпохи; §4.7.5-зеркало) →
        POSITION_VIEW_STALE; fail-closed."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = ArmedVpmProxy(stack.vpm)
        proxy.epoch_floor_override = 2   # сигнальная эпоха = 1
        composition = _armed_composition(stack, proxy, factory)
        composition.run([_bar("st-b0", 1, 1)], mode="interleaved")   # прогрев: NO_SIGNAL
        result = composition.run([_bar("st-b1", 2, 2)], mode="interleaved")
        assert result.orders_created == 0
        assert factory.contexts == []
        failures = _view_failure_records(stack)
        assert len(failures) == 1
        assert failures[0]["payload"]["reason"] == "POSITION_VIEW_STALE"
        _assert_no_order_fill(stack)

    def test_invalid_view_fail_closed_wrong_envelope(self):
        """Invalid view (структурно невалидный envelope — не
        PositionView) → POSITION_VIEW_INVALID; fail-closed."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = ArmedVpmProxy(stack.vpm)
        proxy.mode = "wrong_type"
        composition = _armed_composition(stack, proxy, factory)
        composition.run([_bar("iv-b0", 1, 1)], mode="interleaved")   # прогрев: NO_SIGNAL
        result = composition.run([_bar("iv-b1", 2, 2)], mode="interleaved")
        assert result.orders_created == 0
        assert factory.contexts == []
        failures = _view_failure_records(stack)
        assert len(failures) == 1
        assert failures[0]["payload"]["reason"] == "POSITION_VIEW_INVALID"
        _assert_no_order_fill(stack)

    def test_invalid_view_fail_closed_closed_status(self):
        """Invalid view (реальный PositionView со статусом CLOSED вне
        {FLAT, OPEN} для position_view текущего слота) →
        POSITION_VIEW_INVALID; fail-closed (закрытый словарь: неизвестное
        значение — ошибка, N-20)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = ArmedVpmProxy(stack.vpm)
        proxy.mode = "closed_status"
        composition = _armed_composition(stack, proxy, factory)
        composition.run([_bar("cs-b0", 1, 1)], mode="interleaved")   # прогрев: NO_SIGNAL
        result = composition.run([_bar("cs-b1", 2, 2)], mode="interleaved")
        assert result.orders_created == 0
        assert factory.contexts == []
        failures = _view_failure_records(stack)
        assert len(failures) == 1
        assert failures[0]["payload"]["reason"] == "POSITION_VIEW_INVALID"
        _assert_no_order_fill(stack)

    def test_unexpected_vpm_exception_fail_closed(self):
        """Неожиданное исключение VPM → типизированный fail-closed отказ
        (никакой подмены «отсутствием позиции»/нулём)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = ArmedVpmProxy(stack.vpm)
        proxy.mode = "raise_runtime"
        composition = _armed_composition(stack, proxy, factory)
        composition.run([_bar("rt-b0", 1, 1)], mode="interleaved")   # прогрев: NO_SIGNAL
        result = composition.run([_bar("rt-b1", 2, 2)], mode="interleaved")
        assert result.orders_created == 0
        assert factory.contexts == []
        failures = _view_failure_records(stack)
        assert len(failures) == 1
        # CORRECTION C §3.1 (нормативная таблица): НЕОЖИДАННОЕ исключение
        # источника (RuntimeError) → POSITION_VIEW_UNAVAILABLE («источник
        # недоступен»; §4.7.7 строка 5); AMBIGUOUS зарезервирован РОВНО
        # за PositionInputError (неоднозначный слот)
        assert failures[0]["payload"]["reason"] == \
            "POSITION_VIEW_UNAVAILABLE"
        _assert_no_order_fill(stack)


@MARKER
class TestSystematicFailureAndRecovery:
    def test_second_consecutive_failure_quarantines_rid(self):
        """CORRECTION D (ТЗ §3): «систематический отказ» (второй подряд
        отказ того же rid без успешного чтения между ними) → ЛОКАЛЬНЫЙ
        EXECUTION_BLOCKED-карантин ТОЛЬКО этого rid (INV-20
        blocked_rids движка; execution_blocked запись); ГЛОБАЛЬНЫЙ halt
        НЕ выполняется — доставка продолжается; последующие run()-
        вызовы разрешены; снятие карантина — только владелец."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = ArmedVpmProxy(stack.vpm)
        proxy.mode = "none"
        composition = _armed_composition(stack, proxy, factory)
        composition.run([_bar("sf-b0", 1, 1)], mode="interleaved")   # прогрев: NO_SIGNAL
        first = composition.run([_bar("sf-b1", 2, 2)], mode="interleaved")
        assert not first.halted           # одиночный отказ не халтит
        second = composition.run([_bar("sf-b2", 3, 3)],
                                 mode="interleaved")
        assert not second.halted          # CORRECTION D: НЕ глобальный halt
        assert second.halt_reason is None
        assert not composition.delivery_stopped
        assert len(_view_failure_records(stack)) == 2
        _assert_no_order_fill(stack)
        rid = stack.primary_rid()
        assert rid in stack.engine.blocked_runtime_instances()
        blocked = [record for record in stack.engine.journal.all_records()
                   if record["kind"] == "execution_blocked"]
        assert blocked[-1]["payload"]["reason"] == \
            "SYSTEMATIC_POSITION_VIEW_FAILURE"
        # карантинный rid не создаёт ордеров из последующих событий
        third = composition.run([_bar("sf-b3", 4, 4)], mode="interleaved")
        assert not third.halted
        assert third.orders_created == 0
        assert len(stack.engine.blocked_runtime_instances()) == 1
        assert _view_failure_records(stack)[-1]["payload"]["reason"] == \
            "POSITION_VIEW_UNAVAILABLE"

    def test_success_between_failures_resets_counter(self):
        """Успешное чтение сбрасывает счётчик подряд-отказов: отказ →
        успех (подтверждённый 0, ордер создан) → отказ — карантин НЕ
        наступает; корректный нулевой view после отказа НЕ блокируется."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = ArmedVpmProxy(stack.vpm)
        composition = _armed_composition(stack, proxy, factory)
        proxy.mode = "none"
        composition.run([_bar("rc-b0", 1, 1)], mode="interleaved")   # прогрев: NO_SIGNAL
        composition.run([_bar("rc-b1", 2, 2)], mode="interleaved")
        proxy.mode = "pass"
        recovered = composition.run([_bar("rc-b2", 3, 3)],
                                    mode="interleaved")
        assert not recovered.halted
        assert recovered.orders_created == 1
        proxy.mode = "none"
        third = composition.run([_bar("rc-b3", 4, 4)], mode="interleaved")
        assert not third.halted           # счётчик был сброшен успехом
        assert len(_view_failure_records(stack)) == 2
        assert stack.engine.blocked_runtime_instances() == ()


@MARKER
class TestEngineLayerFailClosed:
    """Второй слой call graph (ТЗ §4.2: process_allowed_decision /
    _capture_snapshot): отказ канала данных в движке — типизированный
    order_not_created(POSITION_VIEW_*); никакого ордера."""

    def _signal_and_verdict(self, stack: H75Stack):
        stack.composition.run([_bar("el-b0", 1, 1), _bar("el-b1", 2, 2)],
                              mode="interleaved")
        from virtual_execution.validation import reconstruct_signal, \
            reconstruct_verdict
        report = stack.composition.detailed_report()
        signal = reconstruct_signal(report["signals"][-1]["signal"])
        verdict = reconstruct_verdict(report["verdicts"][-1]["verdict"])
        return signal, verdict

    def test_engine_unavailable_position_view_order_not_created(self):
        """_capture_snapshot: view == None → OrderNotCreatedOutcome
        POSITION_VIEW_UNAVAILABLE; журнал EJ; ни ордера, ни филла."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        signal, verdict = self._signal_and_verdict(stack)
        proxy = ArmedVpmProxy(stack.vpm)
        proxy.mode = "none"
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=ve.VpmPositionStateSource(proxy))
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == "POSITION_VIEW_UNAVAILABLE"
        records = [record for record in engine.journal.all_records()
                   if record["kind"] == "order_not_created"]
        assert len(records) == 1
        assert records[0]["payload"]["reason"] == \
            "POSITION_VIEW_UNAVAILABLE"
        assert engine.pending_orders() == ()

    def test_engine_ambiguous_position_view_order_not_created(self):
        """_capture_snapshot: VPM PositionInputError (т typed glue
        маппинг) → OrderNotCreatedOutcome POSITION_VIEW_AMBIGUOUS."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        signal, verdict = self._signal_and_verdict(stack)
        proxy = ArmedVpmProxy(stack.vpm)
        proxy.mode = "raise_input"
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=ve.VpmPositionStateSource(proxy))
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == "POSITION_VIEW_AMBIGUOUS"
        assert engine.pending_orders() == ()

    def test_engine_stale_position_view_order_not_created(self):
        """_capture_snapshot: epoch_floor другой эпохи →
        OrderNotCreatedOutcome POSITION_VIEW_STALE (§4.7.5)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        signal, verdict = self._signal_and_verdict(stack)
        proxy = ArmedVpmProxy(stack.vpm)
        proxy.epoch_floor_override = 2
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=ve.VpmPositionStateSource(proxy))
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == "POSITION_VIEW_STALE"
        assert engine.pending_orders() == ()

    def test_engine_invalid_freshness_order_not_created(self):
        """_capture_snapshot: freshness вне контрактной формы →
        OrderNotCreatedOutcome POSITION_VIEW_INVALID."""

        class BrokenFreshnessVpm(ArmedVpmProxy):
            def portfolio_view(self, rid, **kwargs):
                view = self._inner.portfolio_view(rid, **kwargs)
                return SimpleNamespace(
                    freshness={"confirmed_watermark": "UNEXPECTED_FORM"},
                    as_dict=view.as_dict)

        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        signal, verdict = self._signal_and_verdict(stack)
        proxy = BrokenFreshnessVpm(stack.vpm)
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=ve.VpmPositionStateSource(proxy))
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == "POSITION_VIEW_INVALID"
        assert engine.pending_orders() == ()


@MARKER
class TestDiagnosticRecordContract:
    def test_diagnostic_record_shape_and_engine_authorship(self):
        """Диагностическая запись appended ЕДИНСТВЕННЫМ писателем
        (движком) через публичный record_risk_phase_view_failure: closed
        reason; вердикта нет; никакой подмены нуля; record integrity."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = ArmedVpmProxy(stack.vpm)
        proxy.mode = "none"
        composition = _armed_composition(stack, proxy, factory)
        composition.run([_bar("dr-b0", 1, 1)], mode="interleaved")   # прогрев: NO_SIGNAL
        composition.run([_bar("dr-b1", 2, 2)], mode="interleaved")
        records = _view_failure_records(stack)
        assert len(records) == 1
        record = records[0]
        assert record["source"] == "EXECUTION"
        assert record["runtime_instance_id"] == stack.primary_rid()
        payload = record["payload"]
        assert payload["reason"] in ("POSITION_VIEW_UNAVAILABLE",
                                     "POSITION_VIEW_STALE",
                                     "POSITION_VIEW_AMBIGUOUS",
                                     "POSITION_VIEW_INVALID")
        assert "verdict" not in payload   # вердикта не существует
        stack.engine.journal.verify_record(record)
        stack.engine.journal.verify_continuity()

    def test_engine_method_rejects_unknown_reason(self):
        """Закрытый словарь причин (N-20): неизвестная причина →
        ExecutionInputError."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        stack.composition.run([_bar("ur2-b0", 1, 1), _bar("ur2-b1", 2, 2)],
                              mode="interleaved")
        from virtual_execution.validation import reconstruct_signal
        report = stack.composition.detailed_report()
        signal = reconstruct_signal(report["signals"][-1]["signal"])
        with pytest.raises(ve.ExecutionInputError):
            stack.engine.record_risk_phase_view_failure(
                signal, "POSITION_VIEW_SOMEDAY", "тест")
        with pytest.raises(ve.ExecutionInputError):
            stack.engine.record_risk_phase_view_failure(
                signal, "", "тест")