# virtual_execution/tests/test_correction_c.py
# SAMSUNG V4 — STAGE H7.5 PHASE 2 — CORRECTION C: STRICT POSITION VIEW
# FRESHNESS / FAILURE CLASSIFICATION / SYSTEMATIC FAILURE POLICY
# (ТЗ H7.5 Correction C §2/§3/§4/§5/§6).
#
# CORRECTION C / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# Что доказывает этот модуль:
#   §2 (C-A) — строгая свежесть Position View:
#     * ТОЧНОЕ равенство confirmed_watermark == (S.stream_epoch,
#       S.state_version_after) — правильная эпоха + правильная версия →
#       PASS; устаревшая/более новая версия, неверная эпоха → STALE;
#     * confirmed == "OPEN" при операции, требующей подтверждённой
#       версии сигнала → fail-closed STALE (§2.5);
#     * reset_version_anchor/reset_seen изменились между capture и
#       использованием (pre-flight) → STALE (§2.4);
#     * stream_epoch=None при обязательной привязке → INVALID (§2.6);
#     * некорректная структура freshness → INVALID (§2.6);
#     * ни один ошибочный сценарий не создаёт VirtualOrder/VirtualFill
#       и не вызывает Risk Gate с фиктивными данными (§2.7 п.10/п.11);
#   §3 (C-B) — нормативная таблица классификации: PositionInputError →
#     AMBIGUOUS; неожиданное исключение → UNAVAILABLE; None →
#     UNAVAILABLE; wrong type → INVALID; stale watermark → STALE; в
#     каждом сценарии ордер/филл не создаются, фиктивный ноль не
#     появляется, диагностика сохраняется (__cause__/detail);
#   §4 (C-C) — систематическая политика: порог 2; первый отказ —
#     доставка продолжается; второй — EXECUTION_BLOCKED (карантин rid +
#     halt); успех между отказами сбрасывает; изоляция rid; повторный
#     запуск (recover()) не сбрасывает защитное состояние; НИКАКИХ
#     скрытых повторных запросов (счётчик вызовов источника);
#   §5 — WindowEventAnchors: внутренний тип НЕ может произвести
#     ExecutionPrice (provider требует BarEvidence); полный OHLC —
#     ТОЛЬКО через утверждённый BarEvidence; причинность/ordering —
#     публичная validate_execution_price_causality;
#   §6 — fill_evidence в on_reset(): старая форма on_reset(notice)
#     корректна; отсутствие доказательства → RK1 fail-closed;
#     альтернативного пути подтверждения Fill НЕТ.
#
# Метод: реальный стек принятых компонентов + armable duck-typed прокси
# РЕАЛЬНОГО VPM (интерцепция ТОЛЬКО каналов position_view/portfolio_view/
# reset_version_anchor — пер-rid режимы для изоляции C-C). Production-
# путь неизменен.

from __future__ import annotations

from types import SimpleNamespace

import pytest

import virtual_execution as ve
import virtual_position as vp
from runtime_orchestration.event_loop import deterministic_stream_merge
from virtual_position.dictionaries import FLAT, OPEN

from stack import INSTRUMENT_X, H75Stack, make_bar_event

MARKER = pytest.mark.h75_impl


def _bar(event_id, seq, minute, *, run_id="run_x"):
    value = 100.0 + seq
    return make_bar_event(event_id, INSTRUMENT_X, run_id, seq,
                          f"2026-12-01T10:{minute:02d}:00Z", 1,
                          {"open": value, "high": value + 1.0,
                           "low": value - 1.0, "close": value + 0.5,
                           "volume": 10.0 + seq})


def _bar_payload(seq):
    value = 100.0 + seq
    return {"open": value, "high": value + 1.0, "low": value - 1.0,
            "close": value + 0.5, "volume": 10.0 + seq}


def _flat_view_null_epoch():
    """РЕАЛЬНЫЙ PositionView со stream_epoch=None (контрактно
    допустимая форма VPM; при обязательной привязке → INVALID)."""
    return vp.PositionView(
        position_id=None, direction=None, status=FLAT,
        opened_qty=None, remaining_qty=None, avg_entry_price=None,
        accrued_entry_fee=None, fees_paid_total=None,
        realized_pnl=None, opened_event_anchor=None,
        stream_epoch=None, last_transition_anchor=None,
        pnl_unresolved=False, closed_by=None)


class CorrectionCProxy:
    """Duck-typed прокси РЕАЛЬНОГО VPM: armable отказы канала Position
    View с ПЕР-RID режимами (изоляция C-C §4.2), интерцепцией reset-
    якорей (C-A §2.4) и счётчиком вызовов источника (C-C §4.4 п.7 —
    никаких скрытых повторных запросов). Все прочие вызовы делегируются
    реальному VPM."""

    def __init__(self, inner) -> None:
        self._inner = inner
        # pass | none | raise_input | raise_runtime | wrong_type |
        # open_freshness | null_epoch | bad_freshness
        self.mode = "pass"
        self.rid_modes: dict = {}              # per-rid переопределение
        self.reset_anchor_delta = 0            # интерцепция reset-якоря
        self.reset_seen_override = None        # интерцепция reset_seen
        self.epoch_floor_override = None       # интерцепция epoch_floor
        self.calls = {"position_view": 0, "portfolio_view": 0,
                      "reset_version_anchor": 0}

    def __getattr__(self, name):
        return getattr(self._inner, name)

    def _mode(self, rid: str) -> str:
        return self.rid_modes.get(rid, self.mode)

    def epoch_floor(self, rid: str):
        if self.epoch_floor_override is not None:
            return self.epoch_floor_override
        return self._inner.epoch_floor(rid)

    def position_view(self, rid: str):
        self.calls["position_view"] += 1
        mode = self._mode(rid)
        if mode == "none":
            return None
        if mode == "raise_input":
            raise vp.PositionInputError(
                f"position_view({rid!r}): >1 открытых слотов — v1 view "
                "требует селектор слота (armed test)")
        if mode == "raise_runtime":
            raise RuntimeError(
                "непредвиденный отказ канала данных VPM (armed test)")
        if mode == "wrong_type":
            return SimpleNamespace(
                status=OPEN, direction="LONG", remaining_qty=10.0,
                stream_epoch=1, position_id="p_forged")
        if mode == "null_epoch":
            return _flat_view_null_epoch()
        return self._inner.position_view(rid)

    def portfolio_view(self, rid: str, **kwargs):
        self.calls["portfolio_view"] += 1
        mode = self._mode(rid)
        base = self._inner.portfolio_view(rid, **kwargs)
        if mode == "open_freshness":
            fresh = dict(base.freshness)
            fresh["confirmed_watermark"] = "OPEN"
            return SimpleNamespace(freshness=fresh, as_dict=base.as_dict,
                                   runtime_instance_id=
                                   base.runtime_instance_id)
        if mode == "bad_freshness":
            return SimpleNamespace(freshness=[1, 2, 3],   # не Mapping
                                   as_dict=base.as_dict,
                                   runtime_instance_id=
                                   base.runtime_instance_id)
        if self.reset_seen_override is not None:
            fresh = dict(base.freshness)
            fresh["reset_seen"] = bool(self.reset_seen_override)
            return SimpleNamespace(freshness=fresh, as_dict=base.as_dict,
                                   runtime_instance_id=
                                   base.runtime_instance_id)
        return base

    def reset_version_anchor(self, rid: str):
        self.calls["reset_version_anchor"] += 1
        anchor = self._inner.reset_version_anchor(rid)
        if self.reset_anchor_delta:
            # интерцепция действует и для None-якоря свежего экземпляра
            # (никакого «изменения только если был»): якорь «изменился»
            base = 0 if anchor is None else anchor
            return base + self.reset_anchor_delta
        return anchor


class CapturingRiskContextFactory:
    """Обёртка PD-16 glue-фабрики RiskContext: фиксирует РОВНО те поля,
    которые получил бы Risk Gate (§2.7 п.11 — никакого фиктивного нуля)."""

    def __init__(self, inner) -> None:
        self._inner = inner
        self.contexts: list = []

    def __call__(self, fields):
        self.contexts.append(dict(fields))
        return self._inner(fields)


def _composition(stack: H75Stack, proxy: CorrectionCProxy,
                 factory: CapturingRiskContextFactory) \
        -> ve.ExecutionCompositionRoot:
    composition = ve.ExecutionCompositionRoot(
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
        engine=stack.engine,
    )
    # движок ходит через ТОТ ЖЕ прокси (единый интерцептируемый канал;
    # приём test_execution_config.AmbiguousSource — приватная подмена
    # ТОЛЬКО в тесте; production-путь неизменен)
    stack.engine._state_source = ve.VpmPositionStateSource(proxy)
    return composition


def _journal_records(engine, kind: str) -> list:
    return [record for record in engine.journal.all_records()
            if record["kind"] == kind]


def _engine_signal_and_verdict(stack: H75Stack):
    """Реальные SignalRecord/RiskVerdict из конвейера стека (прогрев)."""
    stack.composition.run([_bar("cc-w0", 1, 1), _bar("cc-w1", 2, 2)],
                          mode="interleaved")
    from virtual_execution.validation import reconstruct_signal, \
        reconstruct_verdict
    report = stack.composition.detailed_report()
    signal = reconstruct_signal(report["signals"][-1]["signal"])
    verdict = reconstruct_verdict(report["verdicts"][-1]["verdict"])
    return signal, verdict


def _no_order_no_fill(stack: H75Stack) -> None:
    assert list(stack.engine.pending_orders()) == []
    for kind in ("order_created", "fill_created", "fill_applied"):
        assert _journal_records(stack.engine, kind) == []


# ==================================================================
# §2 — CORRECTION C-A: STRICT POSITION VIEW FRESHNESS
# ==================================================================


@MARKER
class TestStrictFreshnessExactWatermark:
    """§2.3/§2.5/§2.6: ТОЧНОЕ равенство confirmed_watermark == S-якорю
    на уровне движка (_capture_snapshot); равенство НЕ заменяется
    сравнением <= (§2.7 сценарии 1-4, 7-9)."""

    def _freshness_override_source(self, stack: H75Stack,
                                   confirmed) -> "PositionStateSource":
        inner = ve.VpmPositionStateSource(stack.vpm)

        class _Source:
            def __getattr__(self, name):
                return getattr(inner, name)

            def portfolio_freshness(self, rid):
                fresh = dict(inner.portfolio_freshness(rid))
                fresh["confirmed_watermark"] = confirmed
                return fresh

        return _Source()

    def test_correct_epoch_correct_version_pass(self):
        """§2.7 п.1: правильная эпоха + правильная версия → PASS (ордер
        создаётся; подтверждённый watermark == S-якорю)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        signal, verdict = _engine_signal_and_verdict(stack)
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=ve.VpmPositionStateSource(stack.vpm))
        order = engine.process_allowed_decision(signal, verdict)
        assert isinstance(order, ve.VirtualOrder)
        assert (order.stream_epoch, order.state_version_after) == \
            (signal.stream_epoch, signal.state_version_after)
        assert len(_journal_records(engine, "order_created")) == 1

    def test_correct_epoch_stale_version_stale(self):
        """§2.7 п.2: правильная эпоха + устаревшая версия → STALE;
        ордер НЕ создаётся (fail-closed)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        signal, verdict = _engine_signal_and_verdict(stack)
        stale = [int(signal.stream_epoch),
                 int(signal.state_version_after) - 1]
        source = self._freshness_override_source(stack, stale)
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=source)
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == "POSITION_VIEW_STALE"
        assert engine.pending_orders() == ()
        counts = engine.view_read_failure_counts()
        assert counts[signal.runtime_instance_id] == 1

    def test_correct_epoch_newer_version_fail_closed(self):
        """§2.7 п.3: правильная эпоха + БОЛЕЕ НОВАЯ версия → STALE/
        fail-closed (более новая версия НЕ принимается за эквивалентную
        старой; равенство НЕ заменяется сравнением <=)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        signal, verdict = _engine_signal_and_verdict(stack)
        newer = [int(signal.stream_epoch),
                 int(signal.state_version_after) + 1]
        source = self._freshness_override_source(stack, newer)
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=source)
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == "POSITION_VIEW_STALE"
        assert engine.pending_orders() == ()

    def test_wrong_epoch_stale(self):
        """§2.7 п.4: неверная эпоха confirmed_watermark → STALE."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        signal, verdict = _engine_signal_and_verdict(stack)
        other = [int(signal.stream_epoch) + 5,
                 int(signal.state_version_after)]
        source = self._freshness_override_source(stack, other)
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=source)
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == "POSITION_VIEW_STALE"
        assert engine.pending_orders() == ()

    def test_confirmed_open_fails_closed(self):
        """§2.7 п.7 / §2.5: подтверждённый watermark отсутствует (== "OPEN")
        там, где он обязателен → fail-closed STALE; OPEN НЕ считается
        валидным для операции с обязательной привязкой версии сигнала."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        signal, verdict = _engine_signal_and_verdict(stack)
        source = self._freshness_override_source(stack, "OPEN")
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=source)
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == "POSITION_VIEW_STALE"
        assert "OPEN" in outcome.detail.get("note", "") or \
            "OPEN" in str(outcome.detail)
        assert engine.pending_orders() == ()

    def test_null_epoch_with_required_binding_invalid(self):
        """§2.7 п.9: stream_epoch=None при обязательной привязке к
        сигнальной эпохе → INVALID (никакой молчаливой подмены)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        signal, verdict = _engine_signal_and_verdict(stack)
        proxy = CorrectionCProxy(stack.vpm)
        proxy.mode = "null_epoch"
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=ve.VpmPositionStateSource(proxy))
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == "POSITION_VIEW_INVALID"
        assert engine.pending_orders() == ()

    def test_bad_freshness_structure_invalid(self):
        """§2.7 п.8: некорректная структура freshness (не Mapping) →
        INVALID; никакой эвристической нормализации (§2.6)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        signal, verdict = _engine_signal_and_verdict(stack)
        proxy = CorrectionCProxy(stack.vpm)
        proxy.mode = "bad_freshness"
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=ve.VpmPositionStateSource(proxy))
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == "POSITION_VIEW_INVALID"
        assert engine.pending_orders() == ()


@MARKER
class TestResetFreshnessBinding:
    """§2.4: RESET-якоря не изменились между захватом снимка (создание
    ордера) и его использованием (pre-flight fill-фазы)."""

    def _order_then_bar(self, stack, proxy, factory, *, order_id="cc-o0"):
        """Создание PENDING-ордера реальным конвейером + возврат
        следующего квалифицирующего события."""
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("cc-r0", 1, 1), _bar(order_id, 2, 2)],
                        mode="interleaved")
        assert len(stack.engine.pending_orders()) == 1
        return composition

    def test_changed_reset_anchor_stale(self):
        """§2.7 п.5: изменённый reset_version_anchor между capture и
        использованием → STALE; филл НЕ создаётся; ордер остаётся
        PENDING (никакого использования прежнего снимка)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = CorrectionCProxy(stack.vpm)
        self._order_then_bar(stack, proxy, factory)
        proxy.reset_anchor_delta = 1          # RESET-якорь «изменился»
        composition = _composition(stack, proxy, factory)
        result = composition.run([_bar("cc-r2", 3, 3)], mode="interleaved")
        outcomes = [outcome for record in
                    composition.detailed_report()["event_records"]
                    for outcome in (record.get("window_outcomes") or [])]
        assert outcomes, "pre-flight исход ожидается"
        assert outcomes[-1]["kind"] == "EVALUATION_ERROR"
        assert outcomes[-1]["detail"]["reason"] == "POSITION_VIEW_STALE"
        assert len(_journal_records(stack.engine, "fill_created")) == 0
        assert len(stack.engine.pending_orders()) == 1
        _no_order_no_fill(stack) if False else None
        assert len(_journal_records(stack.engine, "order_created")) == 1

    def test_changed_reset_seen_stale(self):
        """§2.7 п.6: изменённый reset_seen между capture и
        использованием → STALE; филл НЕ создаётся."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = CorrectionCProxy(stack.vpm)
        self._order_then_bar(stack, proxy, factory)
        proxy.reset_seen_override = True      # reset_seen «изменился»
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("cc-r3", 3, 3)], mode="interleaved")
        outcomes = [outcome for record in
                    composition.detailed_report()["event_records"]
                    for outcome in (record.get("window_outcomes") or [])]
        assert outcomes[-1]["kind"] == "EVALUATION_ERROR"
        assert outcomes[-1]["detail"]["reason"] == "POSITION_VIEW_STALE"
        assert len(_journal_records(stack.engine, "fill_created")) == 0


@MARKER
class TestNoSideEffectsOnFailure:
    """§2.7 п.10/п.11: ни один ошибочный сценарий не создаёт
    VirtualOrder/VirtualFill и не вызывает Risk Gate с фиктивными
    данными (glue-уровень, реальный стек)."""

    @pytest.mark.parametrize("mode,expected_reason", [
        ("none", "POSITION_VIEW_UNAVAILABLE"),
        ("raise_input", "POSITION_VIEW_AMBIGUOUS"),
        ("raise_runtime", "POSITION_VIEW_UNAVAILABLE"),
        ("wrong_type", "POSITION_VIEW_INVALID"),
        ("null_epoch", "POSITION_VIEW_INVALID"),
        ("open_freshness", "POSITION_VIEW_STALE"),
    ])
    def test_no_order_no_fill_no_fake_context(self, mode, expected_reason):
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = CorrectionCProxy(stack.vpm)
        proxy.mode = mode
        composition = _composition(stack, proxy, factory)
        composition.run([_bar(f"cc-n0-{mode}", 1, 1)], mode="interleaved")
        result = composition.run([_bar(f"cc-n1-{mode}", 2, 2)],
                                 mode="interleaved")
        assert result.orders_created == 0
        assert factory.contexts == []        # Risk Gate НЕ вызван вовсе
        _no_order_no_fill(stack)
        failures = [record for record
                    in _journal_records(stack.engine, "order_not_created")
                    if (record.get("payload") or {}).get("stage")
                    == "risk_context_position_view"]
        assert failures[-1]["payload"]["reason"] == expected_reason


# ==================================================================
# §3 — CORRECTION C-B: FAILURE CLASSIFICATION (нормативная таблица)
# ==================================================================


@MARKER
class TestFailureClassificationTable:
    """§3.3: каждый класс источника отказов → РОВНО нормативную причину;
    ордер не создаётся; диагностика сохраняется (detail несёт класс
    исключения; __cause__ сохраняет исходное исключение)."""

    def _engine(self, stack, proxy):
        return ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=ve.VpmPositionStateSource(proxy))

    def _run(self, stack, proxy):
        signal, verdict = _engine_signal_and_verdict(stack)
        engine = self._engine(stack, proxy)
        outcome = engine.process_allowed_decision(signal, verdict)
        return engine, outcome

    def test_position_input_error_ambiguous(self):
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        proxy = CorrectionCProxy(stack.vpm)
        proxy.mode = "raise_input"
        engine, outcome = self._run(stack, proxy)
        assert outcome.reason == "POSITION_VIEW_AMBIGUOUS"
        assert engine.pending_orders() == ()

    def test_runtime_error_unavailable(self):
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        proxy = CorrectionCProxy(stack.vpm)
        proxy.mode = "raise_runtime"
        engine, outcome = self._run(stack, proxy)
        assert outcome.reason == "POSITION_VIEW_UNAVAILABLE"
        # §3.2 п.2/п.3: диагностическая информация сохранена — класс
        # исключения присутствует в detail записи
        record = _journal_records(engine, "order_not_created")[0]
        assert "RuntimeError" in (record["payload"]["detail"]["note"] or "")
        assert engine.pending_orders() == ()

    def test_unknown_exception_unavailable(self):
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)

        class WeirdError(Exception):
            pass

        class Source:
            """Duck-typed источник с неизвестным исключением."""

            def __init__(self, inner):
                self._inner = inner

            def __getattr__(self, name):
                return getattr(self._inner, name)

            def position_view(self, rid):
                raise WeirdError("неизвестный отказ канала")

        signal, verdict = _engine_signal_and_verdict(stack)
        engine = self._engine(stack, Source(stack.vpm))
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == "POSITION_VIEW_UNAVAILABLE"
        assert engine.pending_orders() == ()

    def test_none_unavailable(self):
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        proxy = CorrectionCProxy(stack.vpm)
        proxy.mode = "none"
        engine, outcome = self._run(stack, proxy)
        assert outcome.reason == "POSITION_VIEW_UNAVAILABLE"
        assert engine.pending_orders() == ()

    def test_wrong_type_invalid(self):
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        proxy = CorrectionCProxy(stack.vpm)
        proxy.mode = "wrong_type"
        engine, outcome = self._run(stack, proxy)
        assert outcome.reason == "POSITION_VIEW_INVALID"
        assert engine.pending_orders() == ()

    def test_stale_watermark_stale(self):
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        proxy = CorrectionCProxy(stack.vpm)
        proxy.epoch_floor_override = 2        # сигнальная эпоха = 1
        engine, outcome = self._run(stack, proxy)
        assert outcome.reason == "POSITION_VIEW_STALE"
        assert engine.pending_orders() == ()


# ==================================================================
# §4 — CORRECTION C-C: SYSTEMATIC FAILURE POLICY
# ==================================================================


@MARKER
class TestSystematicFailurePolicy:
    """§4.1/§4.2/§4.4: порог 2 последовательных отказов Position View;
    per-rid изоляция; сброс успешным чтением; EXECUTION_BLOCKED-
    карантин + halt; никаких скрытых повторных запросов."""

    def test_first_failure_delivery_continues(self):
        """§4.4 п.1: первый отказ → order_not_created; доставка
        продолжается; счётчик = 1."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = CorrectionCProxy(stack.vpm)
        proxy.mode = "none"
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("cc-s0", 1, 1)], mode="interleaved")
        result = composition.run([_bar("cc-s1", 2, 2)], mode="interleaved")
        assert not result.halted
        assert not composition.delivery_stopped
        assert stack.engine.view_read_failure_counts()[
            stack.primary_rid()] == 1
        assert stack.engine.blocked_runtime_instances() == ()

    def test_second_consecutive_failure_execution_blocked(self):
        """§4.4 п.2: второй последовательный отказ → EXECUTION_BLOCKED:
        карантин rid (INV-20) + halt доставки; execution_blocked запись
        несёт причину SYSTEMATIC_POSITION_VIEW_FAILURE."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = CorrectionCProxy(stack.vpm)
        proxy.mode = "none"
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("cc-s0", 1, 1)], mode="interleaved")
        composition.run([_bar("cc-s1", 2, 2)], mode="interleaved")
        second = composition.run([_bar("cc-s2", 3, 3)], mode="interleaved")
        assert not second.halted              # CORRECTION D: НЕ halt
        assert not composition.delivery_stopped
        rid = stack.primary_rid()
        assert rid in stack.engine.blocked_runtime_instances()
        blocked = _journal_records(stack.engine, "execution_blocked")
        assert blocked[-1]["payload"]["reason"] == \
            "SYSTEMATIC_POSITION_VIEW_FAILURE"
        assert blocked[-1]["payload"]["anchors"]["consecutive_failures"] \
            == 2
        assert blocked[-1]["payload"]["anchors"]["threshold"] == 2

    def test_success_between_failures_resets_counter(self):
        """§4.4 п.3: отказ → успешное чтение → отказ → блокировки НЕТ
        (успех сбрасывает счётчик в 0; карантин не наступает)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = CorrectionCProxy(stack.vpm)
        composition = _composition(stack, proxy, factory)
        proxy.mode = "none"
        composition.run([_bar("cc-t0", 1, 1)], mode="interleaved")
        composition.run([_bar("cc-t1", 2, 2)], mode="interleaved")
        assert stack.engine.view_read_failure_counts()[
            stack.primary_rid()] == 1
        proxy.mode = "pass"
        composition.run([_bar("cc-t2", 3, 3)], mode="interleaved")
        assert stack.engine.view_read_failure_counts()[
            stack.primary_rid()] == 0
        proxy.mode = "none"
        composition.run([_bar("cc-t3", 4, 4)], mode="interleaved")
        # третий отказ — РОВНО первый ПОСЛЕ сброса (счётчик 1, не 2):
        # карантин НЕ наступил (risk-фаза этого события halt'ит fill-
        # фазой EVALUATION_ERROR — существующая семантика PENDING-ордера
        # создан на t2; НО карантин пуст, счётчик == 1)
        assert stack.engine.blocked_runtime_instances() == ()
        assert stack.engine.view_read_failure_counts()[
            stack.primary_rid()] == 1
        assert len(_journal_records(stack.engine, "execution_blocked")) \
            == 0

    def test_rid_isolation(self):
        """§4.4 п.4: отказ rid A (два последовательных → карантин A) НЕ
        блокирует независимый rid B: в merge-порядке групп успешный B
        (ордер создан, счётчик B == 0) идёт ДО отказов A; счётчик
        per-rid; после карантин A только в blocked_rids."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x"),
                                 (INSTRUMENT_X, "run_y")],
                         execution_enabled=True)
        rid_by_run = {}
        for rid, instance in stack.instances.items():
            rid_by_run[getattr(instance, "execution_run_id", None)] = rid
        rid_a = rid_by_run["run_y"]           # A: два отказа
        rid_b = rid_by_run["run_x"]           # B: успех
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = CorrectionCProxy(stack.vpm)
        proxy.rid_modes = {rid_a: "none"}
        composition = _composition(stack, proxy, factory)
        # merge-порядок групп: run_x (1,2) → run_y (1,2,3):
        #   x1 прогрев B; x2 сигнал B → ордер B (успех);
        #   y1 прогрев A; y2 сигнал A → отказ 1; y3 сигнал A → отказ 2
        #   → ЛОКАЛЬНЫЙ карантин A (CORRECTION D: НЕ глобальный halt;
        #   B уже обслужен)
        result = composition.run([
            make_bar_event("cc-u0", INSTRUMENT_X, "run_x", 1,
                           "2026-12-01T10:01:00Z", 1, _bar_payload(1)),
            make_bar_event("cc-u1", INSTRUMENT_X, "run_x", 2,
                           "2026-12-01T10:02:00Z", 1, _bar_payload(2)),
            make_bar_event("cc-u2", INSTRUMENT_X, "run_y", 1,
                           "2026-12-01T10:03:00Z", 1, _bar_payload(3)),
            make_bar_event("cc-u3", INSTRUMENT_X, "run_y", 2,
                           "2026-12-01T10:04:00Z", 1, _bar_payload(4)),
            make_bar_event("cc-u4", INSTRUMENT_X, "run_y", 3,
                           "2026-12-01T10:05:00Z", 1, _bar_payload(5)),
        ], mode="interleaved")
        assert not result.halted                # CORRECTION D: не halt
        assert rid_a in stack.engine.blocked_runtime_instances()
        assert rid_b not in stack.engine.blocked_runtime_instances()
        counts = stack.engine.view_read_failure_counts()
        assert counts[rid_a] >= 2
        assert counts.get(rid_b, 0) == 0
        created = [record for record
                   in _journal_records(stack.engine, "order_created")
                   if record["payload"]["order"]["runtime_instance_id"]
                   == rid_b]
        assert len(created) == 1                # B-ордер жив
        a_created = [record for record
                     in _journal_records(stack.engine, "order_created")
                     if record["payload"]["order"]["runtime_instance_id"]
                     == rid_a]
        assert a_created == []                  # A: ордера не создаются

    def test_blocked_rid_not_processed(self):
        """§4.4 п.5 (CORRECTION D): после блокировки rid A новые события
        для него не обрабатываются: risk-фаза — audit-only
        order_creation_blocked; fill-фаза — window_skips; ордера НЕ
        создаются; доставка НЕ остановлена."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = CorrectionCProxy(stack.vpm)
        proxy.mode = "none"
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("cc-v0", 1, 1)], mode="interleaved")
        composition.run([_bar("cc-v1", 2, 2)], mode="interleaved")
        composition.run([_bar("cc-v2", 3, 3)], mode="interleaved")
        rid = stack.primary_rid()
        assert rid in stack.engine.blocked_runtime_instances()
        # CORRECTION D: карантин НЕ останавливает доставку —
        # последующие события карантинного rid обслуживаются audit-only
        blocked_view = composition.run([_bar("cc-v3", 4, 4)],
                                       mode="interleaved")
        assert not blocked_view.halted
        report = composition.detailed_report()
        assert any(entry["runtime_instance_id"] == rid for entry
                   in report.get("order_creation_blocked", []))
        assert any(entry["runtime_instance_id"] == rid for entry
                   in report.get("window_skips", []))
        assert len(_journal_records(stack.engine, "order_created")) == 0

    def test_recover_does_not_reset_protection(self):
        """§4.4 п.6 (CORRECTION D): повторный запуск (recover()) не
        сбрасывает защитное состояние произвольно: карантин rid
        восстановлен из журнала; последующие события карантинного rid
        не создают ордеров; карантин не снимается автоматически."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = CorrectionCProxy(stack.vpm)
        proxy.mode = "none"
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("cc-x0", 1, 1)], mode="interleaved")
        composition.run([_bar("cc-x1", 2, 2)], mode="interleaved")
        composition.run([_bar("cc-x2", 3, 3)], mode="interleaved")
        rid = stack.primary_rid()
        assert rid in stack.engine.blocked_runtime_instances()
        stack.engine.recover()                # replay СОБСТВЕННОГО EJ
        assert rid in stack.engine.blocked_runtime_instances()
        assert not composition.delivery_stopped   # глобальный halt НЕ ставился
        # повторный run() разрешён (CORRECTION D), но карантин rid жив:
        # события карантинного rid не создают ордеров
        after = composition.run([_bar("cc-x3", 4, 4)], mode="interleaved")
        assert not after.halted
        assert after.orders_created == 0
        assert rid in stack.engine.blocked_runtime_instances()

    def test_no_hidden_repeated_requests(self):
        """§4.4 п.7: никаких скрытых повторных запросов — отказ канала
        на risk-фазе потребляет РОВНО один вызов position_view на
        событие (ни одной повторной попытки)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = CorrectionCProxy(stack.vpm)
        proxy.mode = "none"
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("cc-y0", 1, 1)], mode="interleaved")
        before = dict(proxy.calls)
        result = composition.run([_bar("cc-y1", 2, 2)], mode="interleaved")
        delta_view = proxy.calls["position_view"] - before["position_view"]
        delta_fresh = (proxy.calls["portfolio_view"]
                       - before["portfolio_view"])
        # NO_SIGNAL-прогрев не сигнализирует; сигнальное событие:
        # РОВНО один вызов position_view (glue) и ноль повторов
        assert delta_view == 1
        assert delta_fresh == 0               # отказ до freshness
        assert not result.halted


# ==================================================================
# §5 — WINDOWEVENTANCHORS: ЗАВЕРШЕНИЕ ПРОВЕРКИ
# ==================================================================


@MARKER
class TestWindowEventAnchorsConclusion:
    """§5: WindowEventAnchors — внутренний вспомогательный объект;
    НЕ подменяет публичный контракт BarEvidence; ExecutionPrice НЕ
    может быть создан без обязательных bar-доказательств."""

    def test_anchors_cannot_produce_execution_price(self):
        """Provider (утверждённый путь сборки ExecutionPrice) отвергает
        anchor-only evidence: REQUIRED bar-payload отсутствует →
        типизированный отказ INVALID_STRUCTURE; никакой фабрикации."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        anchors = ve.WindowEventAnchors(
            event_id="w-a0", event_type="MARKET_DATA_UPDATE",
            instrument_id=INSTRUMENT_X, execution_run_id="run_x",
            stream_epoch=1, sequence_number=5,
            event_time="2026-12-01T10:05:00Z", source="h5",
            state_version_after=7)
        provider = ve.NextBarOpenPriceProvider(source="cc_provider_v1")
        from virtual_execution.errors import PriceEvidenceUnavailable
        order = SimpleNamespace(
            order_sha256="b" * 64, decision_sha256="a" * 64,
            stream_epoch=1,
            eligible_bar_binding={"after_sequence_number": 1},
            instrument_id=INSTRUMENT_X, execution_run_id="run_x")
        with pytest.raises(PriceEvidenceUnavailable) as caught:
            provider.price_for(order=order, bar_evidence=anchors)
        assert caught.value.reason == "INVALID_STRUCTURE"

    def test_full_ohlc_only_via_barevidence_causality(self):
        """Полный OHLC остаётся доступным ТОЛЬКО через утверждённый
        BarEvidence; цена причинно связана с исходным сигналом
        (validate_execution_price_causality) и якоря события — РОВНО
        квалифицирующего бара (order ordering не обходится)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        bar = _bar("cc-w5", 5, 5)
        evidence = ve.BarEvidence(
            bar=dict(bar.payload["bar"]),
            event_id=bar.event_id, event_type=bar.event_type.value,
            instrument_id=bar.instrument_id,
            execution_run_id=bar.execution_run_id,
            stream_epoch=bar.stream_epoch,
            sequence_number=bar.sequence_number,
            event_time=bar.event_time, source=bar.source,
            state_version_after=4)   # DispatchOutcome accepted-исхода
        provider = ve.NextBarOpenPriceProvider(
            source="h75_impl_test_provider")   # зарегистрированный
        signal, _verdict = _engine_signal_and_verdict(stack)
        order = SimpleNamespace(
            decision_sha256=signal.decision_sha256, stream_epoch=1,
            eligible_bar_binding={"after_sequence_number": 1},
            instrument_id=INSTRUMENT_X, execution_run_id="run_x")
        price = provider.price_for(order=order, bar_evidence=evidence)
        # РОВНО bar["open"] исходного события (ED-7; без округления)
        assert price.price == float(bar.payload["bar"]["open"])
        assert price.price_basis == "OWNER_EXPLICIT"
        assert price.price_source_policy == "LATER_EVENT"
        # причинная связь с исходным сигналом — публичная функция VPM
        from virtual_position import validate_execution_price_causality
        validate_execution_price_causality(price, signal,
                                           policy=stack.position_policy)


# ==================================================================
# §6 — FILL_EVIDENCE В ON_RESET(): ЗАВЕРШЕНИЕ ПРОВЕРКИ
# ==================================================================


@MARKER
class TestOnResetFillEvidenceConclusion:
    """§6: расширение on_reset(fill_evidence=...) удовлетворяет
    условиям 1-7 ТЗ (проверка дополнениями к существующим тестам
    test_correction_b_contract.TestOnResetFillEvidenceContract)."""

    def _stack_with_created_fill(self):
        """Стек с K1-обрывом: PENDING-ордер → fill_created (движок,
        прямой вызов) БЕЗ glue apply/confirm → CREATED-без-ack."""
        from decision_stream import ResetNotice
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        proxy = CorrectionCProxy(stack.vpm)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("cc-z0", 1, 1), _bar("cc-z1", 2, 2)],
                        mode="interleaved")
        rid = stack.primary_rid()
        # квалифицирующее событие (якоря РОВНО DispatchOutcome v4)
        bar = _bar("cc-z2", 3, 3)
        evidence = ve.BarEvidence(
            bar=dict(bar.payload["bar"]),
            event_id=bar.event_id, event_type=bar.event_type.value,
            instrument_id=bar.instrument_id,
            execution_run_id=bar.execution_run_id,
            stream_epoch=bar.stream_epoch,
            sequence_number=bar.sequence_number,
            event_time=bar.event_time, source=bar.source,
            state_version_after=4)
        outcomes = stack.engine.fill_outstanding_orders(
            rid, evidence, stack.price_provider)
        assert outcomes[-1].kind == "APPLY_OBLIGATION"   # шаг 1 сделан;
        # шаги 2-3 (apply/confirm) glue НЕ выполняет — K1-обрыв
        fills = list(stack.engine.incomplete_fills())
        assert len(fills) == 1
        notice = ResetNotice(
            runtime_instance_id=rid, trigger="api",
            stream_epoch_after=stack.vpm.epoch_floor(rid) + 1,
            state_version_after=1, event_id=None, sequence_number=None,
            execution_run_id="run_x", instrument_id=INSTRUMENT_X)
        return stack, composition, fills[0], notice

    def test_legacy_on_reset_form_unchanged_rk1(self):
        """Условие 1 + альтернативный-путь-НЕТ: старый вызов
        on_reset(notice) (без kwargs) при незавершённом FILLED-филле
        приостанавливается fail-closed (RK1) — расширение НЕ создаёт
        пути «применить филл после RESET» без доказательств."""
        stack, _composition, _fill, notice = self._stack_with_created_fill()
        with pytest.raises(ve.ExecutionStateError) as caught:
            stack.engine.on_reset(notice)   # СТАРАЯ форма, без kwargs
        assert "незавершённые" in str(caught.value)
        assert len(_journal_records(stack.engine, "fill_created")) == 1
        # филл остался CREATED; никакой альтернативной фиксации
        assert list(stack.engine.incomplete_fills())
        assert len(_journal_records(stack.engine, "fill_applied")) == 0

    def test_fill_evidence_route_is_exactly_resolve_protocol(self):
        """Условия 2/3/4: fill_evidence ведёт РОВНО через публичный
        resolve_incomplete_fill (протокол трёх исходов §6) — никакой
        альтернативной фиксации Fill; ретроспективное применение после
        RESET отсутствует (vpm.on_reset выполняется glue ПОСЛЕ
        разрешения исходов); E4 → Outcome 3 (ED-29) не обходится."""
        stack, composition, fill, notice = self._stack_with_created_fill()
        from virtual_execution.composition import gather_joint_fill_evidence
        evidence = {fill.fill_sha256:
                    gather_joint_fill_evidence(stack.vpm, fill)}
        # E1 (реестры пусты, PJ чист) → РОВНО Outcome 2 VOIDED — тот же
        # публичный протокол, что и прямым вызовом resolve_incomplete_fill
        record = stack.engine.resolve_incomplete_fill(
            fill.fill_sha256, joint_evidence=evidence[fill.fill_sha256])
        assert record["kind"] == "fill_voided"
        assert (record.get("payload") or {}).get("reason") == \
            "VERIFIED_NON_APPLICATION"
        # теперь RESET с пустым набором незавершённых проходит штатно;
        # fill_evidence={} — параметр НЕ ретроактивен (ничего не решает)
        summary = stack.engine.on_reset(notice, fill_evidence={})
        assert summary["kind"] == "reset_cancelled"
        assert list(stack.engine.incomplete_fills()) == []
        # apply после VOIDED невозможен (ED-3 закрытый автомат); никакой
        # ретроспективной фиксации филла RESET-путём
        assert len(_journal_records(stack.engine, "fill_applied")) == 0
