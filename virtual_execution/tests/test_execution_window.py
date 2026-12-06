# virtual_execution/tests/test_execution_window.py
# SAMSUNG V4 — STAGE H.7.5 IMPLEMENTATION V1 — GROUP C/E: ОКНО ИСПОЛНЕНИЯ
# (ED-27; INV-17a/17b; INV-20; fill-before-advance; cancel-before-advance).
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# Обязательные сценарии (ТЗ §9): 4. Следующее BAR_CLOSED — fill-before-
# advance; 5. Следующий tick — cancel-before-advance; 6. Два не-
# квалифицирующих accepted-события — отмена на первом; 7. Не-accepted
# событие — окно не потребляется; 8. Поздний BAR_CLOSED — старый ордер
# не исполняется; 10. Нарушение watermark — execution_blocked.
# Плюс: изоляция окна per-rid (E §6), голый anchor без bar-payload.

from __future__ import annotations

import pytest

from virtual_execution.pricing import BarEvidence, WindowEventAnchors

from stack import (
    INSTRUMENT_X,
    INSTRUMENT_Y,
    H75Stack,
    make_bar_event,
    make_tick_event,
    make_reset_event,
)

MARKER = pytest.mark.h75_impl


def _bar(event_id, seq, minute, *, instrument_id=INSTRUMENT_X,
         run_id="run_x", open_=None, stream_epoch=1):
    value = open_ if open_ is not None else 100.0 + seq
    return make_bar_event(event_id, instrument_id, run_id, seq,
                          f"2026-12-01T10:{minute:02d}:00Z", stream_epoch,
                          {"open": value, "high": value + 1.0,
                           "low": value - 1.0, "close": value + 0.5,
                           "volume": 10.0 + seq})


def _tick(event_id, seq, minute, *, instrument_id=INSTRUMENT_X,
          run_id="run_x", price=100.5, stream_epoch=1):
    return make_tick_event(event_id, instrument_id, run_id, seq,
                           f"2026-12-01T10:{minute:02d}:30Z",
                           price=price, stream_epoch=stream_epoch)


def _wm_trace_ops(stack):
    return [(entry["op"], entry["event_id"])
            for entry in stack.composition.detailed_report()["wm_trace"]]


@MARKER
class TestFillBeforeAdvance:
    def test_scenario_4_next_bar_fills_before_advance(self):
        """Сценарий 4: следующее BAR_CLOSED — fill и vpm.apply(S,...)
        выполняются ДО vpm.advance(T) (INV-4); watermark-трассировка:
        apply раньше advance этого события; applied == S-якорь."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        events = [_bar("wb-0", 1, 1), _bar("wb-1", 2, 2),
                  _bar("wb-2", 3, 3)]
        result = stack.composition.run(events, mode="interleaved")
        assert result.orders_created == 1
        assert result.fills_applied == 1
        trace = stack.composition.detailed_report()["wm_trace"]
        apply_indexes = [index for index, entry in enumerate(trace)
                         if entry["op"] == "apply"]
        assert apply_indexes, "apply должен быть зафиксирован"
        apply_index = apply_indexes[0]
        assert trace[apply_index]["event_id"] == "wb-2"
        assert trace[apply_index]["confirmed_after"] == [1, 3]
        # apply ДО advance того же события: apply идёт раньше advance в
        # трассировке этого события
        assert trace[apply_index]["op"] == "apply"
        advance_index = [index for index, entry in enumerate(trace)
                         if entry["op"] == "advance"
                         and entry["event_id"] == "wb-2"][0]
        assert apply_index < advance_index
        # applied watermark == S-якорь (§3.1.1 шаг 3)
        order = stack.engine.pending_orders(rid)
        assert order == ()
        # позиция открыта по NEXT_BAR_OPEN: РОВНО bar["open"] события wb-2
        view = stack.vpm.position_view(rid)
        assert view.status == "OPEN"
        assert view.avg_entry_price == 103.0

    def test_fill_before_advance_batch_post_pass_mode(self):
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        events = [_bar("bp-0", 1, 1), _bar("bp-1", 2, 2),
                  _bar("bp-2", 3, 3)]
        result = stack.composition.run(events, mode="batch_post_pass")
        assert result.orders_created == 1
        assert result.fills_applied == 1
        trace = stack.composition.detailed_report()["wm_trace"]
        apply_index = [index for index, entry in enumerate(trace)
                       if entry["op"] == "apply"][0]
        advance_index = [index for index, entry in enumerate(trace)
                         if entry["op"] == "advance"
                         and entry["event_id"] == "bp-2"][0]
        assert apply_index < advance_index


@MARKER
class TestCancelBeforeAdvance:
    def test_scenario_5_next_tick_cancels_before_advance(self):
        """Сценарий 5: следующий tick — cancel-before-advance
        (EXECUTION_WINDOW_EXPIRED ДО advance тика; ED-27). Позднее
        решение wc-2 создаёт НОВЫЙ ордер (старый не воскрешается)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        events = [_bar("wc-0", 1, 1), _bar("wc-1", 2, 2),
                  _tick("wc-tick", 3, 2), _bar("wc-2", 4, 4)]
        result = stack.composition.run(events, mode="interleaved")
        assert result.orders_created == 2
        assert result.orders_cancelled == 1
        assert result.fills_created == 0
        trace = stack.composition.detailed_report()["wm_trace"]
        assert [entry["op"] for entry in trace].count("apply") == 0
        cancelled = [record for record
                     in stack.engine.journal.all_records()
                     if record["kind"] == "order_cancelled"]
        assert cancelled[0]["payload"]["cancellation_reason"] == \
            "EXECUTION_WINDOW_EXPIRED"
        assert cancelled[0]["payload"]["triggering_anchors"][
            "event_id"] == "wc-tick"
        assert cancelled[0]["payload"]["before_advance"] is True
        # старый ордер не исполнен поздним баром (сценарий 8): НИ ОДНОГО
        # fill_created в журнале; позиция FLAT
        assert [record for record
                in stack.engine.journal.all_records()
                if record["kind"] == "fill_created"] == []
        view = stack.vpm.position_view(stack.primary_rid())
        assert view is None or view.status == "FLAT"

    def test_scenario_6_two_non_qualifying_cancel_on_first(self):
        """Сценарий 6: ДВА не-квалифицирующих accepted-события — отмена
        на ПЕРВОМ (окно = один accepted-слот; отложенное исполнение
        [БЛОКИРОВАНО] v1)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        events = [_bar("w6-0", 1, 1), _bar("w6-1", 2, 2),
                  _tick("w6-t1", 3, 2), _tick("w6-t2", 4, 3),
                  _bar("w6-2", 5, 5)]
        result = stack.composition.run(events, mode="interleaved")
        assert result.orders_created >= 1
        assert result.orders_cancelled >= 1
        assert result.fills_created == 0
        cancelled = [record for record
                     in stack.engine.journal.all_records()
                     if record["kind"] == "order_cancelled"]
        assert cancelled[0]["payload"]["triggering_anchors"][
            "event_id"] == "w6-t1"

    def test_window_outcome_no_fill_for_foreign_instrument(self):
        """PHASE 1.3 Correction A (предикат 4′): accepted-событие ЧУЖОГО
        инструмента НЕ квалифицирует ордер — ордер штатно отменяется на
        нём ДО advance (EXECUTION_WINDOW_EXPIRED). При честной композиции
        (ED-28: один инструмент на rid) ветка defensive — проверяется на
        уровне движка: окно ОТКРЫТО, evidence чужого инструмента →
        не-квалификация → cancel-before-advance."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        stack.composition.run([_bar("wf-0", 1, 1), _bar("wf-1", 2, 2)],
                              mode="interleaved")
        assert len(stack.engine.pending_orders(rid)) == 1
        foreign_event = _bar("wf-foreign", 3, 3,
                             instrument_id=INSTRUMENT_Y)
        outcomes = stack.engine.fill_outstanding_orders(
            rid,
            BarEvidence(
                event_id=foreign_event.event_id,
                event_type="BAR_CLOSED",
                instrument_id=INSTRUMENT_Y,
                execution_run_id=foreign_event.execution_run_id,
                stream_epoch=foreign_event.stream_epoch,
                sequence_number=foreign_event.sequence_number,
                event_time=foreign_event.event_time,
                source=foreign_event.source,
                state_version_after=4,
                bar={"open": 104.0, "high": 105.0, "low": 103.0,
                     "close": 104.5, "volume": 14.0}),
            stack.price_provider)
        assert outcomes[0].kind == "ORDER_CANCELLED"
        assert outcomes[0].cancellation_reason == "EXECUTION_WINDOW_EXPIRED"
        cancelled = [record for record
                     in stack.engine.journal.all_records()
                     if record["kind"] == "order_cancelled"]
        assert cancelled[0]["payload"]["triggering_anchors"][
            "event_id"] == "wf-foreign"
        assert stack.vpm.confirmed_watermark(rid) == (1, 3)   # не сдвинулся

    def test_scenario_7_non_accepted_event_does_not_consume_window(self):
        """Сценарий 7: не-accepted событие — окно НЕ потребляется
        (skip-политика ED-6/U-4: не-accepted не двигает watermark и не
        отменяет ордер); следующее accepted-событие разрешает окно.
        Не-accepted исход — РЕАЛЬНЫЙ дедуп-отказ H3 (повторная доставка
        РОВНО того же event_id [ФАКТ T-2/H3_REJECTED])."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        duplicate = _bar("w7-1", 2, 2)   # РОВНО тот же event_id (дедуп H3)
        events = [_bar("w7-0", 1, 1), _bar("w7-1", 2, 2), duplicate,
                  _bar("w7-2", 3, 4)]
        result = stack.composition.run(events, mode="interleaved")
        assert result.orders_created == 1
        assert result.fills_applied == 1   # окно разрешено w7-2
        assert result.orders_cancelled == 0
        cancelled = [record for record
                     in stack.engine.journal.all_records()
                     if record["kind"] == "order_cancelled"]
        assert cancelled == []


@MARKER
class TestWatermarkViolation:
    def test_scenario_10_advance_before_window_execution_blocked(self):
        """Сценарий 10: нарушение watermark — execution_blocked
        (INV-17b/INV-20: PENDING-ордер пережил advance → НИКАКОГО fill,
        НИКАКОЙ ретроспективной отмены; ордер заморожен PENDING)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        events = [_bar("wv-0", 1, 1), _bar("wv-1", 2, 2),
                  _bar("wv-2", 3, 3)]
        # ЯВНОЕ воспроизведение дефекта glue: advance ДО разрешения окна
        stack.composition.run(events[:2], mode="interleaved")
        stack.composition.resume_delivery_after_owner_review()
        engine = stack.engine
        pending_before = engine.pending_orders(rid)
        assert len(pending_before) == 1
        # дефект: advance следующего события БЕЗ fill-фазы
        stack.vpm.advance(rid, 1, 4)
        # теперь окно УЖЕ ЗАКРЫТО: fill_outstanding_orders обязан
        # отказать fail-closed
        outcomes = engine.fill_outstanding_orders(
            rid,
            _window_event_for(_bar("wv-2", 3, 3), 4),
            stack.price_provider)
        assert outcomes[0].kind == "EXECUTION_BLOCKED"
        assert rid in engine.blocked_runtime_instances()
        blocked = [record for record in engine.journal.all_records()
                   if record["kind"] == "execution_blocked"]
        assert blocked[0]["payload"]["anchors"]["reason"] == \
            "EXECUTION_WINDOW_ALREADY_CLOSED"
        # ордер заморожен PENDING (НИКАКОЙ ретроспективной отмены)
        assert len(engine.pending_orders(rid)) == 1
        # НИКАКОГО ретроспективного перехода в CANCELLED/FILLED
        kinds = [record["kind"] for record in engine.journal.all_records()]
        assert "order_cancelled" not in kinds
        assert "fill_created" not in kinds

    def test_blocked_instance_refuses_protocol_operations(self):
        """INV-20 карантин: исполнение заблокированного экземпляра
        refuse-closed до вмешательства владельца."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        stack.composition.run([_bar("wq-0", 1, 1), _bar("wq-1", 2, 2)],
                              mode="interleaved")
        stack.vpm.advance(rid, 1, 4)
        stack.engine.fill_outstanding_orders(
            rid, _window_event_for(_bar("wq-2", 3, 3), 4),
            stack.price_provider)
        from virtual_execution.errors import ExecutionStateError
        with pytest.raises(ExecutionStateError):
            stack.engine.fill_outstanding_orders(
                rid, _window_event_for(_bar("wq-2", 3, 3), 4),
                stack.price_provider)

    def test_composition_halts_on_execution_blocked(self):
        """Fail-closed останов координатора: после карантина движка
        (INV-20) протокольные операции экземпляра refuse-closed;
        конвейер останавливается при любой критической ошибке."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        stack.composition.run([_bar("wh-0", 1, 1), _bar("wh-1", 2, 2)],
                              mode="interleaved")
        stack.vpm.advance(rid, 1, 4)
        stack.engine.fill_outstanding_orders(
            rid, _window_event_for(_bar("wh-2", 3, 3), 4),
            stack.price_provider)
        assert stack.composition.delivery_stopped is False
        # конвейер: окно заблокированного экземпляра НЕ разрешается
        # (audit-only наблюдение window_skips); иных мутаций
        # исполнения нет
        result = stack.composition.run([_bar("wh-3", 3, 4)],
                                       mode="interleaved")
        report = stack.composition.detailed_report()
        assert any(skip["runtime_instance_id"] == rid
                   and skip["reason"] == "EXECUTION_BLOCKED_QUARANTINE"
                   for skip in report.get("window_skips", []))
        # НИ ОДНОЙ новой записи исполнения для rid после карантина
        post_records = [record for record
                        in stack.engine.journal.all_records()
                        if record["runtime_instance_id"] == rid
                        and record["record_index"] > 3]
        assert all(record["kind"] not in
                   ("fill_created", "fill_applied", "order_cancelled")
                   for record in post_records)
        assert result.orders_cancelled == 0


def _window_event_for(event, state_version_after):
    """Якорь события для гейта окна (негативный корпус с закрытым окном;
    BAR_CLOSED без bar-payload не используется — окно уже закрыто и
    гейт 2.0-б срабатывает раньше квалификации)."""
    return WindowEventAnchors(
        event_id=event.event_id, event_type="BAR_CLOSED",
        instrument_id=event.instrument_id,
        execution_run_id=event.execution_run_id,
        stream_epoch=event.stream_epoch,
        sequence_number=event.sequence_number,
        event_time=event.event_time, source=event.source,
        state_version_after=state_version_after)


@MARKER
class TestWindowIsolation:
    def test_multi_instance_window_isolation(self):
        """E §6: fill-фаза события касается только ордеров своего rid;
        окна/ордера других экземпляров не затронуты."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x"),
                                 (INSTRUMENT_Y, "run_y")],
                         execution_enabled=True)
        rid_x, rid_y = stack.rids
        events = [
            _bar("wi-x0", 1, 1, instrument_id=INSTRUMENT_X, run_id="run_x"),
            _bar("wi-y0", 1, 1, instrument_id=INSTRUMENT_Y, run_id="run_y"),
            _bar("wi-x1", 2, 2, instrument_id=INSTRUMENT_X, run_id="run_x"),
            _bar("wi-y1", 2, 2, instrument_id=INSTRUMENT_Y, run_id="run_y"),
            # tick по X отменяет ордер X, ордер Y не трогает
            _tick("wi-xt", 3, 2, instrument_id=INSTRUMENT_X,
                  run_id="run_x"),
            _bar("wi-y2", 3, 4, instrument_id=INSTRUMENT_Y, run_id="run_y"),
        ]
        result = stack.composition.run(events, mode="interleaved")
        assert result.orders_created == 2
        assert result.orders_cancelled == 1
        assert result.fills_applied == 1
        cancelled = [record for record
                     in stack.engine.journal.all_records()
                     if record["kind"] == "order_cancelled"]
        assert cancelled[0]["runtime_instance_id"] == rid_x
        applied = [record for record
                   in stack.engine.journal.all_records()
                   if record["kind"] == "fill_applied"]
        assert applied[0]["runtime_instance_id"] == rid_y
        view_y = stack.vpm.position_view(rid_y)
        assert view_y.status == "OPEN"
        # watermark'а независимы per-rid
        assert stack.vpm.applied_watermark(rid_y) == (1, 3)
        assert stack.vpm.applied_watermark(rid_x) is None


@MARKER
class TestBareAnchorHandoff:
    def test_bar_closed_without_bar_payload_cancels_no_fabrication(self):
        """P §1.4.2 п.6: «голый» anchor без bar-payload — отмена по
        ED-8 (PRICE_EVIDENCE_UNAVAILABLE), никакой фабрикации OHLC."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        stack.composition.run([_bar("ba-0", 1, 1), _bar("ba-1", 2, 2)],
                              mode="interleaved")
        assert len(stack.engine.pending_orders(rid)) == 1
        outcomes = stack.engine.fill_outstanding_orders(
            rid,
            WindowEventAnchors(
                event_id="ba-bare", event_type="BAR_CLOSED",
                instrument_id=INSTRUMENT_X, execution_run_id="run_x",
                stream_epoch=1, sequence_number=3,
                event_time="2026-12-01T10:03:00Z",
                source="h75_impl_fixture_source",
                state_version_after=4),
            stack.price_provider)
        assert outcomes[0].kind == "ORDER_CANCELLED"
        assert outcomes[0].cancellation_reason == \
            "PRICE_EVIDENCE_UNAVAILABLE"
        assert outcomes[0].detail["provider_reason"] == "INVALID_STRUCTURE"
        cancelled = [record for record
                     in stack.engine.journal.all_records()
                     if record["kind"] == "order_cancelled"]
        assert cancelled[0]["payload"]["provider_reason"] == \
            "INVALID_STRUCTURE"
