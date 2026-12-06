# virtual_execution/tests/test_correction_d.py
# SAMSUNG V4 — STAGE H7.5 PHASE 2 — CORRECTION D: PER-RUNTIME ISOLATION
# & STRICT POSITION VIEW CONTRACT (ТЗ H7.5 Correction D §3/§4/§5/§7).
#
# CORRECTION D / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# Что доказывает этот модуль (ТЗ Correction D §3 п.1-7 + §4):
#   D-A — per-runtime isolation:
#     1. RID A первый отказ — RID B продолжает работу;
#     2. RID A второй последовательный отказ — блокируется ТОЛЬКО A
#        (локальный EXECUTION_BLOCKED-карантин; ГЛОБАЛЬНЫЙ halt НЕ
#        выполняется; delivery НЕ остановлена);
#     3. ПОСЛЕ блокировки A следующий НОВЫЙ батч с событиями A и B:
#        A остаётся заблокирован; B обрабатывается нормально; B создаёт
#        ордер;
#     4. отказ A не меняет счётчик B;
#     5. успешное чтение A между двумя отказами сбрасывает счётчик;
#     6. повторный запуск и recovery НЕ снимают карантин автоматически;
#     7. ГЛОБАЛЬНАЯ ошибка целостности (fill-фаза EVALUATION_ERROR —
#        ордер заморожен) по-прежнему останавливает ВСЮ композицию.
#   D-B — строгая freshness (единая трактовка во всех путях):
#     * epoch_floor=None / не-int (в т.ч. bool) → INVALID (glue,
#       capture, preflight; НЕ «допустимый пропуск»);
#     * СТРОГОЕ равенство view.stream_epoch == epoch_floor ==
#       сигнальная/ордерная эпоха;
#     * reset_seen обязан присутствовать и быть НАСТОЯЩИМ bool (никакой
#       bool(value)-нормализации) → иначе INVALID;
#     * reset_version_anchor — контрактная форма None | int → иначе
#       INVALID;
#     * applied_watermark — контрактная форма None | [int, int] →
#       иначе INVALID (strict _wm_tuple);
#     * неконтрактный confirmed_watermark в fill-фазе (window gate) →
#       fail-closed EVALUATION_ERROR (никакого исключения мимо
#       протокола).
#
# Метод: реальный стек + пер-rid armable прокси РЕАЛЬНОГО VPM
# (ре Correction C-прокси; наследование test_correction_c).

from __future__ import annotations

from types import SimpleNamespace

import pytest

import virtual_execution as ve
from test_correction_c import (
    CapturingRiskContextFactory,
    CorrectionCProxy,
    MARKER,
    _bar,
    _bar_payload,
    _composition as _c_composition,
    _engine_signal_and_verdict,
    _journal_records,
)

from stack import INSTRUMENT_X, H75Stack, make_bar_event

SENTINEL = object()


class DProxy(CorrectionCProxy):
    """Correction D прокси: сырые (НЕ нормализуемые) подмены
    reset_seen/reset_version_anchor/applied_watermark/confirmed/
    epoch_floor для D-B тестов (никакой bool(value)-нормализации в
    самой подмене; sentinel отличает «нет подмены» от подмены None)."""

    def __init__(self, inner) -> None:
        super().__init__(inner)
        self.reset_seen_raw = SENTINEL      # сырое значение reset_seen
        self.reset_anchor_raw = SENTINEL    # сырое значение anchor
        self.applied_raw = SENTINEL         # сырое значение applied
        self.confirmed_raw = SENTINEL       # сырое значение confirmed
        self.epoch_floor_raw = SENTINEL     # сырое значение epoch_floor

    def epoch_floor(self, rid: str):
        if self.epoch_floor_raw is not SENTINEL:
            return self.epoch_floor_raw
        return super().epoch_floor(rid)

    def portfolio_view(self, rid: str, **kwargs):
        base = self._inner.portfolio_view(rid, **kwargs)
        if self.reset_seen_raw is not SENTINEL:
            fresh = dict(base.freshness)
            if self.reset_seen_raw is None:
                fresh.pop("reset_seen", None)
            else:
                fresh["reset_seen"] = self.reset_seen_raw
            return SimpleNamespace(freshness=fresh, as_dict=base.as_dict,
                                   runtime_instance_id=
                                   base.runtime_instance_id)
        return super().portfolio_view(rid, **kwargs)

    def reset_version_anchor(self, rid: str):
        if self.reset_anchor_raw is not SENTINEL:
            return self.reset_anchor_raw
        return super().reset_version_anchor(rid)

    def applied_watermark(self, rid: str):
        if self.applied_raw is not SENTINEL:
            return self.applied_raw
        return self._inner.applied_watermark(rid)

    def confirmed_watermark(self, rid: str):
        if self.confirmed_raw is not SENTINEL:
            return self.confirmed_raw
        return self._inner.confirmed_watermark(rid)


def _composition(stack, proxy, factory):
    composition = _c_composition(stack, proxy, factory)
    stack.engine._state_source = ve.VpmPositionStateSource(proxy)
    return composition


def _rid_by_run(stack) -> dict:
    return {getattr(instance, "execution_run_id", None): rid
            for rid, instance in stack.instances.items()}


def _order_created_for(stack, rid) -> int:
    return len([record for record
                in _journal_records(stack.engine, "order_created")
                if record["payload"]["order"]["runtime_instance_id"]
                == rid])


# ==================================================================
# §3 — CORRECTION D-A: PER-RUNTIME ISOLATION
# ==================================================================


@MARKER
class TestPerRuntimeIsolation:
    """ТЗ §3 п.1-7: локальный карантин одного RID не останавливает
    независимые RID; глобальный halt — РОВНО для нарушений
    целостности."""

    def test_first_failure_a_b_continues(self):
        """П.1: RID A первый отказ → ордер не создаётся, диагностика
        записана, доставка продолжается; RID B продолжает работу."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x"),
                                 (INSTRUMENT_X, "run_y")],
                         execution_enabled=True)
        rids = _rid_by_run(stack)
        rid_a, rid_b = rids["run_y"], rids["run_x"]
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = DProxy(stack.vpm)
        proxy.rid_modes = {rid_a: "none"}
        composition = _composition(stack, proxy, factory)
        result = composition.run([
            make_bar_event("pd-a0", INSTRUMENT_X, "run_y", 1,
                           "2026-12-01T10:01:00Z", 1, _bar_payload(1)),
            make_bar_event("pd-a1", INSTRUMENT_X, "run_y", 2,
                           "2026-12-01T10:02:00Z", 1, _bar_payload(2)),
            make_bar_event("pd-b0", INSTRUMENT_X, "run_x", 1,
                           "2026-12-01T10:03:00Z", 1, _bar_payload(3)),
            make_bar_event("pd-b1", INSTRUMENT_X, "run_x", 2,
                           "2026-12-01T10:04:00Z", 1, _bar_payload(4)),
        ], mode="interleaved")
        # merge-порядок групп: run_x (b0,b1) → run_y (a0,a1)
        assert not result.halted
        assert not composition.delivery_stopped
        assert result.orders_created == 1        # B-ордер создан
        assert _order_created_for(stack, rid_b) == 1
        assert _order_created_for(stack, rid_a) == 0
        failures = [entry for entry
                    in composition.detailed_report()
                    .get("position_view_failures", [])
                    if entry["runtime_instance_id"] == rid_a]
        assert len(failures) == 1                # диагностика A
        assert stack.engine.view_read_failure_counts()[rid_a] == 1
        assert stack.engine.view_read_failure_counts().get(rid_b, 0) == 0
        assert stack.engine.blocked_runtime_instances() == ()

    def test_second_consecutive_failure_blocks_only_a(self):
        """П.2: RID A второй последовательный отказ → EXECUTION_BLOCKED-
        карантин ТОЛЬКО A (execution_blocked запись); ГЛОБАЛЬНЫЙ halt НЕ
        выполняется; delivery НЕ остановлена; B не тронут."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x"),
                                 (INSTRUMENT_X, "run_y")],
                         execution_enabled=True)
        rids = _rid_by_run(stack)
        rid_a, rid_b = rids["run_y"], rids["run_x"]
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = DProxy(stack.vpm)
        proxy.rid_modes = {rid_a: "none"}
        composition = _composition(stack, proxy, factory)
        composition.run([
            make_bar_event("pd-c0", INSTRUMENT_X, "run_y", 1,
                           "2026-12-01T10:01:00Z", 1, _bar_payload(1)),
            make_bar_event("pd-c1", INSTRUMENT_X, "run_y", 2,
                           "2026-12-01T10:02:00Z", 1, _bar_payload(2)),
        ], mode="interleaved")                    # отказ 1 (A)
        result = composition.run([
            make_bar_event("pd-c2", INSTRUMENT_X, "run_y", 3,
                           "2026-12-01T10:03:00Z", 1, _bar_payload(3)),
        ], mode="interleaved")                    # отказ 2 (A)
        assert not result.halted                  # НЕ глобальный halt
        assert not composition.delivery_stopped
        assert rid_a in stack.engine.blocked_runtime_instances()
        assert rid_b not in stack.engine.blocked_runtime_instances()
        blocked = _journal_records(stack.engine, "execution_blocked")
        assert blocked[-1]["payload"]["reason"] == \
            "SYSTEMATIC_POSITION_VIEW_FAILURE"
        # B свободен: сразу создаёт ордер в ТОМ ЖЕ батче
        third = composition.run([
            make_bar_event("pd-c3", INSTRUMENT_X, "run_x", 1,
                           "2026-12-01T10:04:00Z", 1, _bar_payload(4)),
            make_bar_event("pd-c4", INSTRUMENT_X, "run_x", 2,
                           "2026-12-01T10:05:00Z", 1, _bar_payload(5)),
        ], mode="interleaved")
        assert not third.halted
        assert third.orders_created == 1
        assert _order_created_for(stack, rid_b) == 1

    def test_subsequent_batch_a_blocked_b_creates_order(self):
        """П.3 (ключевой, ТЗ §7): ПОСЛЕ блокировки A следующий НОВЫЙ
        батч с событиями A и B: A остаётся заблокирован (audit-only
        order_creation_blocked / window_skips; ордера/филлы не
        создаются); B обрабатывается НОРМАЛЬНО и создаёт ордер."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x"),
                                 (INSTRUMENT_X, "run_y")],
                         execution_enabled=True)
        rids = _rid_by_run(stack)
        rid_a, rid_b = rids["run_y"], rids["run_x"]
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = DProxy(stack.vpm)
        proxy.rid_modes = {rid_a: "none"}
        composition = _composition(stack, proxy, factory)
        # батч 1: только A — прогрев + два сигнальных отказа → карантин A
        batch1 = composition.run([
            make_bar_event("pd-d0", INSTRUMENT_X, "run_y", 1,
                           "2026-12-01T10:01:00Z", 1, _bar_payload(1)),
            make_bar_event("pd-d1", INSTRUMENT_X, "run_y", 2,
                           "2026-12-01T10:02:00Z", 1, _bar_payload(2)),
            make_bar_event("pd-d2", INSTRUMENT_X, "run_y", 3,
                           "2026-12-01T10:03:00Z", 1, _bar_payload(3)),
        ], mode="interleaved")
        assert not batch1.halted
        assert rid_a in stack.engine.blocked_runtime_instances()
        # батч 2 (НОВЫЙ батч): события A И B
        batch2 = composition.run([
            make_bar_event("pd-d3", INSTRUMENT_X, "run_y", 4,
                           "2026-12-01T10:04:00Z", 1, _bar_payload(4)),
            make_bar_event("pd-d4", INSTRUMENT_X, "run_x", 1,
                           "2026-12-01T10:05:00Z", 1, _bar_payload(5)),
            make_bar_event("pd-d5", INSTRUMENT_X, "run_x", 2,
                           "2026-12-01T10:06:00Z", 1, _bar_payload(6)),
        ], mode="interleaved")
        assert not batch2.halted                  # доставка продолжается
        assert not composition.delivery_stopped
        # A остаётся заблокирован
        assert rid_a in stack.engine.blocked_runtime_instances()
        report = composition.detailed_report()
        assert any(entry["runtime_instance_id"] == rid_a for entry
                   in report.get("order_creation_blocked", []))
        assert any(entry["runtime_instance_id"] == rid_a for entry
                   in report.get("window_skips", []))
        assert _order_created_for(stack, rid_a) == 0
        # B обрабатывается нормально и создаёт ордер
        assert batch2.orders_created == 1
        assert _order_created_for(stack, rid_b) == 1
        assert stack.engine.view_read_failure_counts().get(rid_b, 0) == 0

    def test_failure_a_does_not_change_b_counter(self):
        """П.4: отказ A не меняет счётчик B (per-rid изоляция счётчика;
        успех B сбрасывает РОВНО счётчик B)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x"),
                                 (INSTRUMENT_X, "run_y")],
                         execution_enabled=True)
        rids = _rid_by_run(stack)
        rid_a, rid_b = rids["run_y"], rids["run_x"]
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = DProxy(stack.vpm)
        proxy.rid_modes = {rid_a: "none"}
        composition = _composition(stack, proxy, factory)
        composition.run([
            make_bar_event("pd-e0", INSTRUMENT_X, "run_y", 1,
                           "2026-12-01T10:01:00Z", 1, _bar_payload(1)),
            make_bar_event("pd-e1", INSTRUMENT_X, "run_y", 2,
                           "2026-12-01T10:02:00Z", 1, _bar_payload(2)),
            make_bar_event("pd-e2", INSTRUMENT_X, "run_x", 1,
                           "2026-12-01T10:03:00Z", 1, _bar_payload(3)),
            make_bar_event("pd-e3", INSTRUMENT_X, "run_x", 2,
                           "2026-12-01T10:04:00Z", 1, _bar_payload(4)),
        ], mode="interleaved")
        counts = stack.engine.view_read_failure_counts()
        assert counts[rid_a] == 1                 # отказ A
        assert counts.get(rid_b, 0) == 0          # B не задет
        # успех B: счётчик B остаётся 0; счётчик A не изменяется успехом B
        composition.run([
            make_bar_event("pd-e4", INSTRUMENT_X, "run_x", 3,
                           "2026-12-01T10:05:00Z", 1, _bar_payload(5)),
        ], mode="interleaved")
        counts = stack.engine.view_read_failure_counts()
        assert counts.get(rid_b, 0) == 0
        assert counts[rid_a] == 1

    def test_success_between_failures_resets_counter(self):
        """П.5: успешное чтение A между двумя отказами сбрасывает
        счётчик: отказ A → успех A → отказ A → карантин НЕ наступает."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_y")],
                         execution_enabled=True)
        rid_a = stack.primary_rid()
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = DProxy(stack.vpm)
        composition = _composition(stack, proxy, factory)
        proxy.mode = "none"
        composition.run([_bar("pd-f0", 1, 1, run_id="run_y")],
                        mode="interleaved")
        composition.run([_bar("pd-f1", 2, 2, run_id="run_y")],
                        mode="interleaved")
        assert stack.engine.view_read_failure_counts()[rid_a] == 1
        proxy.mode = "pass"
        composition.run([_bar("pd-f2", 3, 3, run_id="run_y")],
                        mode="interleaved")
        assert stack.engine.view_read_failure_counts()[rid_a] == 0
        proxy.mode = "none"
        result = composition.run([_bar("pd-f3", 4, 4, run_id="run_y")],
                                 mode="interleaved")
        # pd-f2 создал PENDING-ордер → третий отказ возникает в fill-фазе
        # (pre-flight UNAVAILABLE → EVALUATION_ERROR halt — СУЩЕСТВУЮЩАЯ
        # глобальная семантика замороженного ордера, ED-26). Главный
        # критерий п.5: счётчик был сброшен успехом, поэтому третий отказ
        # = РОВНО первый → карантин НЕ наступил.
        assert stack.engine.view_read_failure_counts()[rid_a] == 1
        assert rid_a not in stack.engine.blocked_runtime_instances()
        assert len(_journal_records(stack.engine, "execution_blocked")) == 0
        del result

    def test_run_and_recovery_do_not_release_quarantine(self):
        """П.6: повторный запуск и recovery НЕ снимают карантин
        автоматически: карантин восстанавливается из журнала;
        последующие события карантинного rid не создают ордеров; снятие
        — только владелец (никакого автоповтора)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x"),
                                 (INSTRUMENT_X, "run_y")],
                         execution_enabled=True)
        rids = _rid_by_run(stack)
        rid_a, rid_b = rids["run_y"], rids["run_x"]
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = DProxy(stack.vpm)
        proxy.rid_modes = {rid_a: "none"}
        composition = _composition(stack, proxy, factory)
        composition.run([
            make_bar_event("pd-g0", INSTRUMENT_X, "run_y", 1,
                           "2026-12-01T10:01:00Z", 1, _bar_payload(1)),
            make_bar_event("pd-g1", INSTRUMENT_X, "run_y", 2,
                           "2026-12-01T10:02:00Z", 1, _bar_payload(2)),
            make_bar_event("pd-g2", INSTRUMENT_X, "run_y", 3,
                           "2026-12-01T10:03:00Z", 1, _bar_payload(3)),
        ], mode="interleaved")
        assert rid_a in stack.engine.blocked_runtime_instances()
        stack.engine.recover()                    # replay СОБСТВЕННОГО EJ
        assert rid_a in stack.engine.blocked_runtime_instances()
        # повторный запуск разрешён (CORRECTION D), карантин A жив;
        # B в том же батче продолжает создавать ордера
        result = composition.run([
            make_bar_event("pd-g3", INSTRUMENT_X, "run_x", 1,
                           "2026-12-01T10:04:00Z", 1, _bar_payload(4)),
            make_bar_event("pd-g4", INSTRUMENT_X, "run_x", 2,
                           "2026-12-01T10:05:00Z", 1, _bar_payload(5)),
        ], mode="interleaved")
        assert not result.halted
        assert result.orders_created == 1
        assert _order_created_for(stack, rid_a) == 0
        assert _order_created_for(stack, rid_b) == 1
        # карантин не снялся и после успешной работы B
        assert rid_a in stack.engine.blocked_runtime_instances()

    def test_global_integrity_halt_still_stops_everything(self):
        """П.7: ГЛОБАЛЬНАЯ ошибка целостности по-прежнему останавливает
        ВСЮ композицию: fill-фаза fail-closed исход (pre-flight STALE
        при изменении RESET-якорей — ордер заморожен) → _halt →
        delivery_stopped → дальнейшие run() запрещены до владельческого
        разрешения (ED-26); карантинный механизм D-A НЕ расширяется на
        этот класс нарушений."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = DProxy(stack.vpm)
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("pd-h0", 1, 1), _bar("pd-h1", 2, 2)],
                        mode="interleaved")       # PENDING-ордер создан
        assert len(stack.engine.pending_orders()) == 1
        proxy.reset_anchor_delta = 1              # RESET-якорь «изменился»
        result = composition.run([_bar("pd-h2", 3, 3)], mode="interleaved")
        assert result.halted                      # глобальный halt (ED-26)
        assert composition.delivery_stopped
        assert stack.engine.blocked_runtime_instances() == ()  # не D-A
        with pytest.raises(ve.ExecutionStateError):
            composition.run([_bar("pd-h3", 4, 4)], mode="interleaved")
        composition.resume_delivery_after_owner_review()
        assert not composition.delivery_stopped


# ==================================================================
# §4/§5 — CORRECTION D-B: STRICT POSITION VIEW FRESHNESS
# ==================================================================


@MARKER
class TestStrictFreshnessContract:
    """ТЗ §4: строгая fail-closed проверка freshness во всех путях;
    единые коды classification (§5); никаких подстановок по умолчанию."""

    def _engine_stack(self):
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        return stack

    def test_epoch_floor_none_invalid_glue(self):
        """epoch_floor=None в risk-фазе glue → INVALID (НЕ «допустимый
        пропуск»); Risk Gate НЕ вызывается; ордер не создаётся."""
        stack = self._engine_stack()
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = DProxy(stack.vpm)
        proxy.epoch_floor_raw = None
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("pd-i0", 1, 1)], mode="interleaved")
        result = composition.run([_bar("pd-i1", 2, 2)], mode="interleaved")
        assert result.orders_created == 0
        failures = [record for record
                    in _journal_records(stack.engine, "order_not_created")
                    if (record.get("payload") or {}).get("stage")
                    == "risk_context_position_view"]
        assert failures[-1]["payload"]["reason"] == "POSITION_VIEW_INVALID"
        factory_ctx = factory.contexts
        assert factory_ctx == []                  # Risk Gate не вызван

    def test_epoch_floor_none_invalid_engine_capture(self):
        """epoch_floor=None в _capture_snapshot → INVALID (единая
        трактовка glue/движок; D-C)."""
        stack = self._engine_stack()
        signal, verdict = _engine_signal_and_verdict(stack)
        proxy = DProxy(stack.vpm)
        proxy.epoch_floor_raw = None
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=ve.VpmPositionStateSource(proxy))
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == "POSITION_VIEW_INVALID"
        assert "epoch_floor" in str(outcome.detail)
        assert engine.pending_orders() == ()

    def test_epoch_floor_bool_form_invalid(self):
        """epoch_floor=True (bool — НЕ int) → INVALID (строгая форма)."""
        stack = self._engine_stack()
        signal, verdict = _engine_signal_and_verdict(stack)
        proxy = DProxy(stack.vpm)
        proxy.epoch_floor_raw = True
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=ve.VpmPositionStateSource(proxy))
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == "POSITION_VIEW_INVALID"
        assert engine.pending_orders() == ()

    def test_reset_seen_not_bool_invalid_engine(self):
        """reset_seen=1 (int) → INVALID в _capture_snapshot: НАСТОЯЩИЙ
        тип bool обязателен; bool(value)-нормализация запрещена."""
        stack = self._engine_stack()
        signal, verdict = _engine_signal_and_verdict(stack)
        proxy = DProxy(stack.vpm)
        proxy.reset_seen_raw = 1                  # сырой int
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=ve.VpmPositionStateSource(proxy))
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == "POSITION_VIEW_INVALID"
        assert "reset_seen" in str(outcome.detail)
        assert engine.pending_orders() == ()

    def test_reset_seen_string_invalid_preflight(self):
        """reset_seen="yes" (str) на pre-flight → EVALUATION_ERROR
        INVALID (никакой нормализации в_truthy)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = DProxy(stack.vpm)
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("pd-j0", 1, 1), _bar("pd-j1", 2, 2)],
                        mode="interleaved")       # ордер создан (capture
        # при capture reset_seen строго bool ✓; подмена ПОСЛЕ)
        assert len(stack.engine.pending_orders()) == 1
        proxy.reset_seen_raw = "yes"
        result = composition.run([_bar("pd-j2", 3, 3)], mode="interleaved")
        outcomes = [outcome for record in
                    composition.detailed_report()["event_records"]
                    for outcome in (record.get("window_outcomes") or [])]
        assert outcomes[-1]["kind"] == "EVALUATION_ERROR"
        assert outcomes[-1]["detail"]["reason"] == "POSITION_VIEW_INVALID"
        assert len(_journal_records(stack.engine, "fill_created")) == 0
        del result

    def test_reset_seen_missing_invalid_engine(self):
        """reset_seen отсутствует в freshness → INVALID (обязательное
        поле; никакой подстановки False)."""
        stack = self._engine_stack()
        signal, verdict = _engine_signal_and_verdict(stack)
        proxy = DProxy(stack.vpm)
        proxy.reset_seen_raw = None               # ключ удаляется
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=ve.VpmPositionStateSource(proxy))
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == "POSITION_VIEW_INVALID"
        assert "reset_seen" in str(outcome.detail)
        assert engine.pending_orders() == ()

    def test_reset_anchor_wrong_form_invalid_engine(self):
        """reset_version_anchor="7" (str) → INVALID (контрактная форма
        None | int)."""
        stack = self._engine_stack()
        signal, verdict = _engine_signal_and_verdict(stack)
        proxy = DProxy(stack.vpm)
        proxy.reset_anchor_raw = "7"
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=ve.VpmPositionStateSource(proxy))
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == "POSITION_VIEW_INVALID"
        assert "reset_version_anchor" in str(outcome.detail)
        assert engine.pending_orders() == ()

    def test_reset_anchor_bool_form_invalid_preflight(self):
        """reset_version_anchor=True (bool) на pre-flight →
        EVALUATION_ERROR INVALID."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = DProxy(stack.vpm)
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("pd-k0", 1, 1), _bar("pd-k1", 2, 2)],
                        mode="interleaved")
        assert len(stack.engine.pending_orders()) == 1
        proxy.reset_anchor_raw = True
        composition.run([_bar("pd-k2", 3, 3)], mode="interleaved")
        outcomes = [outcome for record in
                    composition.detailed_report()["event_records"]
                    for outcome in (record.get("window_outcomes") or [])]
        assert outcomes[-1]["kind"] == "EVALUATION_ERROR"
        assert outcomes[-1]["detail"]["reason"] == "POSITION_VIEW_INVALID"
        assert len(_journal_records(stack.engine, "fill_created")) == 0

    def test_applied_watermark_bad_form_invalid_engine(self):
        """applied_watermark=[1] (неконтрактная форма) → INVALID через
        строгий _wm_tuple (никакой молчаливой нормализации)."""
        stack = self._engine_stack()
        signal, verdict = _engine_signal_and_verdict(stack)
        proxy = DProxy(stack.vpm)
        proxy.applied_raw = [1]
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=ve.VpmPositionStateSource(proxy))
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == "POSITION_VIEW_INVALID"
        assert engine.pending_orders() == ()

    def test_applied_watermark_bool_component_invalid_engine(self):
        """applied_watermark=[True, 2] (bool-компонент) → INVALID."""
        stack = self._engine_stack()
        signal, verdict = _engine_signal_and_verdict(stack)
        proxy = DProxy(stack.vpm)
        proxy.applied_raw = [True, 2]
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=ve.VpmPositionStateSource(proxy))
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == "POSITION_VIEW_INVALID"
        assert engine.pending_orders() == ()

    def test_confirmed_bad_form_window_gate_fail_closed(self):
        """Неконтрактный confirmed_watermark в fill-фазе (window gate) →
        fail-closed EVALUATION_ERROR (глобальный halt — ордер заморожен;
        исключение НЕ покидает протокол)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = DProxy(stack.vpm)
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("pd-l0", 1, 1), _bar("pd-l1", 2, 2)],
                        mode="interleaved")
        assert len(stack.engine.pending_orders()) == 1
        proxy.confirmed_raw = "garbage"
        composition.run([_bar("pd-l2", 3, 3)], mode="interleaved")
        outcomes = [outcome for record in
                    composition.detailed_report()["event_records"]
                    for outcome in (record.get("window_outcomes") or [])]
        assert outcomes[-1]["kind"] == "EVALUATION_ERROR"
        assert outcomes[-1]["detail"]["reason"] == "POSITION_VIEW_INVALID"
        assert len(_journal_records(stack.engine, "fill_created")) == 0
        eval_records = _journal_records(stack.engine,
                                        "execution_evaluation_error")
        assert eval_records[-1]["payload"]["stage"] == "window_gate"

    def test_epoch_floor_mismatch_order_epoch_stale_preflight(self):
        """СТРОГОЕ равенство epoch_floor == ордерная эпоха на pre-flight:
        расхождение → STALE (никакого None-пропуска; D-C единая
        трактовка с risk-фазой/созданием ордера)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(
            __import__("stack").risk_context_factory)
        proxy = DProxy(stack.vpm)
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("pd-m0", 1, 1), _bar("pd-m1", 2, 2)],
                        mode="interleaved")
        assert len(stack.engine.pending_orders()) == 1
        proxy.epoch_floor_raw = 9               # другая эпоха
        composition.run([_bar("pd-m2", 3, 3)], mode="interleaved")
        outcomes = [outcome for record in
                    composition.detailed_report()["event_records"]
                    for outcome in (record.get("window_outcomes") or [])]
        assert outcomes[-1]["kind"] == "EVALUATION_ERROR"
        assert outcomes[-1]["detail"]["reason"] == "POSITION_VIEW_STALE"
        assert len(_journal_records(stack.engine, "fill_created")) == 0

    def test_no_defaults_for_required_anchors(self):
        """Никаких подстановок по умолчанию: absent reset_seen и None
        epoch_floor дают РАЗНЫЕ диагностические сообщения (поля не
        замещаются False/None silently)."""
        stack = self._engine_stack()
        signal, verdict = _engine_signal_and_verdict(stack)
        proxy = DProxy(stack.vpm)
        proxy.reset_seen_raw = None
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=ve.VpmPositionStateSource(proxy))
        outcome = engine.process_allowed_decision(signal, verdict)
        assert outcome.reason == "POSITION_VIEW_INVALID"
        assert "отсутствует или не bool" in str(outcome.detail)
        proxy2 = DProxy(stack.vpm)
        proxy2.epoch_floor_raw = None
        engine2 = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=ve.VpmPositionStateSource(proxy2))
        outcome2 = engine2.process_allowed_decision(signal, verdict)
        assert outcome2.reason == "POSITION_VIEW_INVALID"
        assert "epoch_floor" in str(outcome2.detail)
        assert str(outcome.detail) != str(outcome2.detail)
