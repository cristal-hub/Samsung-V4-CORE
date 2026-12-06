# verification/h7_5_gate2_pre/gate2_harness/driver.py
# SAMSUNG V4 — STAGE H7.5. GATE-2 PRE (TOBL-H5-1…9) — драйвер двух
# режимов обработки событий и окно исполнения ED-27 (Pre-implementation
# proof; EVENT_ORDERING §5.7.1, §5.7.3, §3.1; VIRTUAL_ORDER_LIFECYCLE).
#
# ONLY_FOR_PRE_IMPLEMENTATION_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / NO_PRODUCTION_CHANGES.
#
# РЕЖИМЫ (гипотеза H5 singleton-run; §5.7.1):
#   A. "batch_post_pass"  — H5: ОДИН вызов loop.run(batch) (весь батч
#      диспетчируется ДО downstream), затем post-pass: последовательный
#      проход по парам align() В merge-порядке (deterministic_stream_merge
#      — та же публичная функция H.5), с разрешением окна каждого
#      события ДО его advance (§5.7.3 п.4);
#   B. "interleaved"      — пособытийные вызовы loop.run([e]) в
#      детерминированном merge-порядке той же публичной функции
#      (обязательство §5.6 п.1: ре-имплементация порядка ЗАПРЕЩЕНА).
#
# ПЕР-СОБЫТИЙНЫЙ ПРОТОКОЛ (одинаков в обоих режимах; канонический
# конвейер §3.1 — DIRECT-шаги + FILL-фаза окна ED-27):
#   1) H6: adapter.build_input -> decide (reset-исход -> decide сбрасывает
#      DecisionState; не-accepted -> journal.append_delivery_failure);
#   2) FILL-фаза (окно INV-17a/ED-27, §3.1 шаг 2.0) — разрешение
#      PENDING-ордеров rid ТЕКУЩИМ accepted-событием ДО advance:
#        2.0-а  не квалифицирует + окно ОТКРЫТО  -> order_cancelled
#               (EXECUTION_WINDOW_EXPIRED) ДО advance;
#               квалифицирует + окно ОТКРЫТО            -> provider
#               (ExecutionPrice от bar["open"] события T; якоря T) ->
#               pre-flight (причинность публичной
#               validate_execution_price_causality; is_applied()==False;
#               свежий position_view) -> fill_created ->
#               vpm.apply(ИСХОДНЫЙ сигнал S, вердикт V_S, цена) ->
#               верификация якорей перехода (§3.3, публичные API) ->
#               fill_applied — ВСЁ ДО advance(T);
#        2.0-б  окно УЖЕ ЗАКРЫТО (confirmed != S-якоря) -> НИКАКОГО
#               fill/отмены: execution_blocked + протокольное нарушение
#               (INV-17b/INV-20), ордер заморожен PENDING, флаг
#               fail-closed (штатно невозможен; сценарий F TOBL-H5-9
#               воспроизводит дефект ЯВНО, идентично в обоих режимах);
#   3) Reader consume (0/1 элемента потока) -> interpret (DC-5) /
#      RESET-протокол (DC-2: отмена PENDING-ордеров ДО vpm.on_reset —
#      R §5; apply_reset Interpreter/Gate; on_reset VPM);
#   4) advance(rid, epoch, state_version_after) — ЕДИНСТВЕННОЕ
#      подтверждение accepted-события (PD-20 шаг 3); проверка
#      confirmed == (E.epoch, E.state_version_after) РОВНО (PD-20 шаг 4);
#   5) RiskContext (F-1 СТРОГО; раздел PORTFOLIO_POSITIONS из
#      ПУБЛИЧНОГО position_view) -> risk_gate.check;
#   6) process_allowed_decision: ENTRY при FLAT -> order_created
#      (PENDING; eligible_bar_binding); ENTRY при OPEN ->
#      order_not_created (POSITION_OPEN_ENTRY_IGNORED; LIFECYCLE §6/§7).
#
# ОРДЕР-КНИГА harness: собственная bookkeeping-структура слоя
# исполнения (§5.7.1: «harness-драйвер фиксирует исходы окна вне
# H7.5»). H7.5 ExecutionEngine/ExecutionJournal НЕ создаются и НЕ
# эмулируются: книга фиксирует ТОЛЬКО исходы окна (order_created/
# fill_created/fill_applied/order_cancelled/order_not_created/
# execution_blocked), а позиционные переходы фиксирует РЕАЛЬНЫЙ
# PositionJournal VPM.
#
# ЗАПРЕТЫ: никакой буферизации событий между вызовами (§5.6 п.5);
# никаких пропусков без исхода (§5.6 п.2); никакой ре-имплементации
# порядка (§5.6 п.1); никакой подмены журналов принятых компонентов.

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from runtime_orchestration.event_loop import deterministic_stream_merge
from runtime_orchestration.dispatcher import DispatchOutcome

import decision_stream as ds
import risk_gate as rg
import virtual_position as vp
from virtual_position.pricing import PriceRejection
from virtual_position.dictionaries import EVENT_TIME_ABSENT_DECLARED
from strategy_runtime.events import RuntimeEvent

import validators.canonical as vc

from .env import HARNESS_PROVIDER

# --- ратифицированный словарь причин отмены (LIFECYCLE §4) ------------------

CANCEL_RESET = "RESET"
CANCEL_WINDOW_EXPIRED = "EXECUTION_WINDOW_EXPIRED"
CANCEL_PRICE_UNAVAILABLE = "PRICE_EVIDENCE_UNAVAILABLE"
CANCEL_PRICE_INVALID = "PRICE_EVIDENCE_INVALID"

# Закрытые причины order_not_created (LIFECYCLE §6/§7; EVENT_ORDERING
# §3.1 шаг 11).
NOT_CREATED_POSITION_OPEN = "POSITION_OPEN_ENTRY_IGNORED"

STATUS_PENDING = "PENDING"
STATUS_FILLED = "FILLED"
STATUS_APPLIED = "APPLIED"
STATUS_CANCELLED = "CANCELLED"
STATUS_FROZEN = "FROZEN"          # execution_blocked (INV-20)

_WINDOW_EVENT_KINDS = ("BAR_CLOSED",)


class HarnessProtocolViolation(RuntimeError):
    """Fail-closed останов драйвера (§5.6 п.3): обнаружено нарушение
    протокола окна (INV-17b) штатным путём — НИКАКОГО продолжения
    цикла; сценарий F TOBL-H5-9 использует отдельный явный режим
    violation_injection и не попадает в это исключение."""


class HarnessAbort(RuntimeError):
    """Управляющее исключение TOBL-H5-7: останов interleaved-цикла
    ПОСЛЕ доставки подмножества (скрытой догоняющей доставки не
    существует — продолжение ТОЛЬКО явным вызовом продолжения)."""


class OrderBook:
    """Книга ордеров/исходов окна harness (слой исполнения ВНЕ H7.5).

    Никаких H7.5-типов не создаётся; записи — детерминированные
    dictionaries, сравнимые побитово (canonical_json)."""

    def __init__(self) -> None:
        self.orders: List[Dict[str, Any]] = []
        self.actions: List[Dict[str, Any]] = []
        self._counter = 0

    def create_order(self, *, rid: str, signal, verdict,
                     quantity: float) -> Dict[str, Any]:
        self._counter += 1
        order = {
            "order_index": self._counter,
            "runtime_instance_id": rid,
            "decision_sha256": signal.decision_sha256,
            "signal_sha256": signal.signal_sha256,
            "verdict_sha256": verdict.verdict_sha256,
            "side": signal.signal_kind,
            "quantity": quantity,
            "instrument_id": signal.instrument_id,
            "execution_run_id": signal.execution_run_id,
            "stream_epoch": signal.stream_epoch,
            "state_version_after": signal.state_version_after,
            "event_id": signal.event_id,
            "sequence_number": signal.sequence_number,
            "eligible_bar_binding": {
                "kinds": ("BAR_CLOSED",),
                "stream_epoch": signal.stream_epoch,
                "after_sequence_number": signal.sequence_number,
            },
            "status": STATUS_PENDING,
        }
        self.orders.append(order)
        self.actions.append({
            "action": "order_created",
            "order_index": order["order_index"],
            "runtime_instance_id": rid,
            "decision_sha256": order["decision_sha256"],
            "signal_sha256": order["signal_sha256"],
            "verdict_sha256": order["verdict_sha256"],
            "side": order["side"],
            "quantity": order["quantity"],
            "stream_epoch": order["stream_epoch"],
            "state_version_after": order["state_version_after"],
            "event_id": order["event_id"],
            "sequence_number": order["sequence_number"],
        })
        return order

    def order_by_decision(self, rid: str,
                          decision_sha256: str) -> Optional[Dict[str, Any]]:
        for order in self.orders:
            if order["runtime_instance_id"] == rid and \
                    order["decision_sha256"] == decision_sha256:
                return order
        return None

    def pending_orders(self, rid: str) -> List[Dict[str, Any]]:
        return [order for order in self.orders
                if order["runtime_instance_id"] == rid
                and order["status"] == STATUS_PENDING]

    def frozen_orders(self, rid: str) -> List[Dict[str, Any]]:
        return [order for order in self.orders
                if order["runtime_instance_id"] == rid
                and order["status"] == STATUS_FROZEN]

    def set_status(self, order: Dict[str, Any], status: str) -> None:
        order["status"] = status

    def action(self, **payload: Any) -> None:
        self.actions.append(payload)

    def canonical_dict(self) -> Dict[str, Any]:
        """JSON-совместимый снимок книги: служебные ключи
        (underscore-префикс: frozen-объекты DC-5/DC-6 fill-фазы) не
        входят — сравнивается только контрактное состояние."""
        orders = [{key: value for key, value in order.items()
                   if not key.startswith("_")}
                  for order in self.orders]
        return {"orders": orders,
                "actions": [dict(action) for action in self.actions]}


class WindowDriver:
    """Единый пер-событийный протокол поверх двух режимов dispatch.

    Все наблюдения (исходы, журналы, watermark-трассировка, книга
    ордеров) собираются в DriverReport — вход побитового сравнения
    TOBL."""

    def __init__(self, env, *, mode: str,
                 violation_injection: bool = False,
                 advance_before_window: bool = False) -> None:
        if mode not in ("batch_post_pass", "interleaved"):
            raise ValueError(f"неизвестный режим драйвера: {mode!r}")
        self.env = env
        self.mode = mode
        # violation_injection (ТОБЛ-H5-9 сценарий F): ЯВНОЕ воспроизведение
        # дефекта glue — advance(E) ДО разрешения окна (2.0-б) и попытка
        # apply ПОСЛЕ advance — ожидание PositionStateError (guard 3);
        # идентично в обоих режимах; только для негативного корпуса.
        self.violation_injection = violation_injection
        self.advance_before_window = advance_before_window
        if advance_before_window and not violation_injection:
            raise ValueError(
                "advance_before_window допустим только с "
                "violation_injection=True")
        self.book = OrderBook()
        # watermark-трассировка §3.1.1 (побитовое сравнение TOBL-H5-9)
        self.wm_trace: List[Dict[str, Any]] = []
        # per-event записи (TOBL-H5-1/3): исходы, решения, элементы потока
        self.event_records: List[Dict[str, Any]] = []
        # сигналы/вердикты per accepted-решение (TOBL-H5-3/4)
        self.signals: List[Dict[str, Any]] = []
        self.verdicts: List[Dict[str, Any]] = []
        self.delivered: List[str] = []          # event_id в порядке доставки
        self.fail_closed = False                # флаг 2.0-б штатного пути
        # Карантин исполнения (INV-20): rid с execution_blocked — исполнение
        # экземпляра блокируется до разрешения владельца: НИКАКИХ новых
        # window-разрешений и НИКАКИХ новых ордеров (audit-only записи).
        self.blocked_rids: List[str] = []
        # Ре-активация после event-triggered RESET (R-5) — ТОЛЬКО на
        # границе батча (конец run(); §5.6 п.4-зеркало); re-активация
        # между dispatch-ами батча не выполняется (D3).
        self.reactivations: List[Dict[str, Any]] = []
        self._reactivation_pending: List[str] = []
        # EventLoopResult последнего run(batch) (P-8: агрегаты батча)
        self.last_result = None

    # --- запуск -------------------------------------------------------------

    def run(self, batch: Sequence[RuntimeEvent], *,
            abort_after: Optional[int] = None) -> Dict[str, Any]:
        """Полный прогон режима по батчу; возвращает сводку прогона.

        abort_after (TOBL-H5-7, ТОЛЬКО interleaved): останов ПОСЛЕ
        доставки и полной downstream-обработки РОВНО abort_after
        событий (HarnessAbort; скрытой догоняющей доставки нет).
        """
        if abort_after is not None and self.mode != "interleaved":
            raise ValueError("abort_after допустим только в interleaved")
        ordered = deterministic_stream_merge(tuple(batch))
        walked = 0
        run_delivered: List[str] = []
        if self.mode == "batch_post_pass":
            # РЕЖИМ A: H5 диспетчирует ВЕСЬ батч ДО первого downstream-шага
            # (§5.7.3 п.1); затем post-pass по парам align() в merge-порядке
            # (окно каждого события разрешается ДО его advance — п.4).
            result = self.env.loop.run(batch)
            self.last_result = result   # EventLoopResult для P-8-измерений
            pairs = self.env.adapter.align(batch, result)
            # Порядок пар == порядку merge (та же публичная функция H.5
            # внутри align [ФАКТ decision_input.py:142-181]).
            if [event.event_id for event, _ in pairs] != \
                    [event.event_id for event in ordered]:
                raise HarnessProtocolViolation(
                    "порядок align() не совпал с "
                    "deterministic_stream_merge (§5.6 п.1)")
            for index, (event, outcome) in enumerate(pairs):
                self.delivered.append(event.event_id)
                run_delivered.append(event.event_id)
                self._walk_event(event, outcome, index)
                walked += 1
        else:
            # РЕЖИМ B: dispatch и downstream ЧЕРЕДУЮТСЯ пособытийно
            # (decide(S) выполняется ДО dispatch(T) — §5.4 D1); порядок
            # dispatch = РОВНО merge-порядок публичной функции.
            for index, event in enumerate(ordered):
                singleton = self.env.loop.run([event])
                if len(singleton.outcomes) != 1:
                    raise HarnessProtocolViolation(
                        "singleton run([e]) обязан давать РОВНО один "
                        "исход (P-7)")
                outcome = singleton.outcomes[0]
                self.delivered.append(event.event_id)
                run_delivered.append(event.event_id)
                self._walk_event(event, outcome, index)
                walked += 1
                if abort_after is not None and walked == abort_after:
                    raise HarnessAbort(
                        f"harness: останов после доставки {walked} "
                        "событий (TOBL-H5-7); доставленный префикс: "
                        f"{run_delivered}")
        self._reactivate_at_boundary()
        return {"delivered": run_delivered,
                "walked": walked}

    def _reactivate_at_boundary(self) -> None:
        """Граница батча: ре-активация экземпляров после RESET (R-5;
        полный публичный цикл RuntimeLifecycleController)."""
        for rid in self._reactivation_pending:
            instance = self.env.instances.get(rid)
            if instance is None:
                continue
            from_status = instance.lifecycle_status.value
            self.env.controller.reinitialize(instance)
            mid_status = instance.lifecycle_status.value
            activation = self.env.controller.activate(instance)
            self.reactivations.append({
                "runtime_instance_id": rid,
                "from_status": from_status,
                "reinitialized_to": mid_status,
                "activated_to": activation.to_status,
            })
        self._reactivation_pending.clear()

    # --- пер-событийный протокол --------------------------------------------

    def _walk_event(self, event: RuntimeEvent, outcome: DispatchOutcome,
                    index: int) -> None:
        rid = outcome.runtime_instance_id
        record: Dict[str, Any] = {
            "index": len(self.event_records),   # сквозной номер сессии
            "event_id": event.event_id,
            "event_type": event.event_type.value,
            "sequence_number": event.sequence_number,
            "stream_epoch": event.stream_epoch,
            "outcome": _outcome_dict(outcome),
        }
        # --- шаг 1: H6 ------------------------------------------------------
        decision_dict: Optional[Mapping[str, Any]] = None
        decision_input_dict: Optional[Mapping[str, Any]] = None
        result = None
        decide_error: Optional[Exception] = None
        if outcome.accepted and outcome.kind == "event":
            decision_input = self.env.adapter.build_input(
                instance=self.env.instances[rid], event=event,
                outcome=outcome)
            decision_input_dict = dict(decision_input.as_dict())
            result = self.env.engine.decide(decision_input)
            decision_dict = dict(result.as_dict()) if result is not None \
                else None
        elif outcome.kind == "reset":
            decision_input = self.env.adapter.build_input(
                instance=self.env.instances[rid], event=event,
                outcome=outcome)
            decision_input_dict = dict(decision_input.as_dict())
            result = self.env.engine.decide(decision_input)   # None; сброс
        else:
            # не-accepted: решения не существует (P-22) — журнал H.6
            self.env.engine.journal.append_delivery_failure(
                event, outcome, runtime_instance_id=rid)
        record["decision_input"] = decision_input_dict
        record["decision"] = decision_dict

        # --- шаг 2/7: порядок зависит от violation-режима ------------------
        #   штатный протокол (§3.1): окно ДО advance (fill-before-advance);
        #   violation_injection (сценарий F): advance ДО окна — PENDING-
        #   ордер переживает advance, попытка apply обязана быть
        #   отклонена guard 3 (fail-closed execution_blocked).
        if outcome.accepted and outcome.kind == "event" \
                and self.advance_before_window:
            self._advance_event(event, outcome, record)
            self._window_phase(event, outcome)
        elif outcome.accepted and outcome.kind == "event":
            self._window_phase(event, outcome)
        record["window_confirmed_before_advance"] = (
            _wm(self.env.vpm.confirmed_watermark(rid))
            if rid is not None else None)

        # --- шаги 5-6: Reader + Interpreter / RESET-протокол ---------------
        items = self.env.reader.consume(
            event=event, outcome=outcome, result=result,
            engine=self.env.engine,
            decide_error=decide_error)
        record["stream_items"] = [_item_dict(item) for item in items]
        signal = self._downstream_notices(event, outcome, items)

        # --- шаг 7: advance (ЕДИНСТВЕННОЕ подтверждение; PD-20) ------------
        if outcome.accepted and outcome.kind == "event" \
                and not self.advance_before_window:
            self._advance_event(event, outcome, record)

        # --- шаги 9-11: Risk Gate + создание ордера ------------------------
        if signal is not None:
            self._risk_phase(signal, record)
        self.event_records.append(record)

    def _advance_event(self, event: RuntimeEvent,
                       outcome: DispatchOutcome,
                       record: Dict[str, Any]) -> None:
        """Шаг 7 канонического конвейера: advance — ЕДИНСТВЕННОЕ
        подтверждение события (PD-20 шаг 3) + проверка шага 4."""
        rid = outcome.runtime_instance_id
        confirmed_before = self.env.vpm.confirmed_watermark(rid)
        self.env.vpm.advance(rid, outcome.stream_epoch_after,
                             outcome.state_version_after)
        confirmed_after = self.env.vpm.confirmed_watermark(rid)
        if confirmed_after != (outcome.stream_epoch_after,
                               outcome.state_version_after):
            raise HarnessProtocolViolation(
                "PD-20 шаг 4: confirmed != (E.epoch, "
                f"E.state_version_after) для {event.event_id!r}")
        self._wm_record("advance", rid, confirmed_before,
                        confirmed_after, event)
        record["confirmed_after_advance"] = _wm(confirmed_after)

    # --- FILL-фаза окна ED-27 (§3.1 шаг 2.0) --------------------------------

    def _window_phase(self, event: RuntimeEvent,
                      outcome: DispatchOutcome) -> None:
        rid = outcome.runtime_instance_id
        if rid in self.blocked_rids or self.book.frozen_orders(rid):
            # INV-20: исполнение экземпляра блокировано — окно НЕ
            # разрешается (ордер заморожен; никаких переходов)
            return
        pending = self.book.pending_orders(rid)
        if len(pending) > 1:
            raise HarnessProtocolViolation(
                f"ED-28: >1 PENDING-ордера на rid {rid!r}")
        if not pending:
            return
        order = pending[0]
        qualifies = self._qualifies(order, event)
        s_anchor = (order["stream_epoch"], order["state_version_after"])
        confirmed = self.env.vpm.confirmed_watermark(rid)
        if confirmed != s_anchor:
            # --- шаг 2.0-б: окно УЖЕ ЗАКРЫТО (нарушение INV-17b) --------
            self._execution_blocked(order, event, confirmed)
            if self.violation_injection:
                # ЯВНАЯ демонстрация fail-closed VPM (сценарий F):
                # попытка apply ПОСЛЕ advance обязана быть отклонена
                # guard 3 (PositionStateError PREFIX_NOT_CONFIRMED +
                # protocol_violation в PJ; §8 таблица; INV-20).
                self._attempt_apply_after_violation(order, event, outcome)
            return
        if not qualifies:
            # --- шаг 2.0-а: штатное истечение окна ДО advance -----------
            self.book.set_status(order, STATUS_CANCELLED)
            self.book.action(
                action="order_cancelled", order_index=order["order_index"],
                runtime_instance_id=rid, reason=CANCEL_WINDOW_EXPIRED,
                by_event_id=event.event_id,
                by_sequence_number=event.sequence_number,
                window_confirmed=_wm(confirmed),
                before_advance=True)
            return
        # --- шаги 2a-2c: fill-путь ДО advance(T) ---------------------------
        try:
            price = self._provider_price(order, event, outcome)
        except PriceRejection as rejection:
            self.book.set_status(order, STATUS_CANCELLED)
            self.book.action(
                action="order_cancelled", order_index=order["order_index"],
                runtime_instance_id=rid, reason=CANCEL_PRICE_UNAVAILABLE,
                price_rejection_reason=rejection.reason,
                by_event_id=event.event_id, before_advance=True)
            return
        # pre-flight (LIFECYCLE §6; ED-20)
        vp.validate_execution_price_causality(
            price, order["_signal"], policy=self.env.position_policy)
        if self.env.vpm.is_applied(rid, order["decision_sha256"]):
            raise HarnessProtocolViolation(
                "pre-flight: решение уже применено (is_applied==True)")
        position = self.env.vpm.position_view(rid)
        if order["side"] == "ENTRY_SIGNAL" and \
                position.status == vp.OPEN:
            raise HarnessProtocolViolation(
                "pre-flight: ENTRY при открытой позиции "
                "(POSITION_OPEN_ENTRY_IGNORED) — по построению не "
                "возникает (см. README §Сценарии)")
        # 2c: fill_created (append-before-state; ордер PENDING→FILLED)
        self.book.set_status(order, STATUS_FILLED)
        self.book.action(
            action="fill_created", order_index=order["order_index"],
            runtime_instance_id=rid,
            price_event_id=event.event_id,
            price_sequence_number=event.sequence_number,
            execution_price_sha256=price.execution_price_sha256,
            before_advance=True)
        # шаг 3: apply ИСХОДНОГО сигнала (guard 3: confirmed == S-якоря)
        confirmed_before = self.env.vpm.confirmed_watermark(rid)
        transition = self.env.vpm.apply(
            order["_signal"], order["_verdict"], price)
        confirmed_after = self.env.vpm.confirmed_watermark(rid)
        applied_after = self.env.vpm.applied_watermark(rid)
        self._wm_record("apply", rid, confirmed_before, confirmed_after,
                        event, applied_after=applied_after)
        # шаг 4: верификация якорей перехода (§3.3; публичные API) и
        # confirm_fill_applied-эквивалент (fill_applied; FILLED→APPLIED)
        if not self.env.vpm.is_applied(rid, order["decision_sha256"]):
            raise HarnessProtocolViolation(
                "apply не зафиксирован в state-registry (is_applied==False)")
        stored = self.env.vpm.transition_for(rid,
                                             order["decision_sha256"])
        if stored is None:
            raise HarnessProtocolViolation(
                "transition_for не нашёл переход после apply")
        _verify_transition_anchors(stored, order, price)
        if applied_after != s_anchor:
            raise HarnessProtocolViolation(
                "applied watermark != S-якорю после apply (§3.1.1 шаг 3)")
        self.book.action(
            action="fill_applied", order_index=order["order_index"],
            runtime_instance_id=rid,
            transition_kind=transition.transition_kind,
            transition_sha256=transition.transition_sha256,
            position_id=transition.position_id,
            applied_watermark=_wm(applied_after))
        self.book.set_status(order, STATUS_APPLIED)

    def _qualifies(self, order: Dict[str, Any], event: RuntimeEvent) -> bool:
        """Квалификация события как допустимого бара ордера (§1.1 T;
        LIFECYCLE §6 п.4: BAR_CLOSED; инструмент/прогон ордера; та же
        эпоха; seq строго после binding; accepted)."""
        binding = order["eligible_bar_binding"]
        return (
            event.event_type.value == "BAR_CLOSED"
            and event.instrument_id == order["instrument_id"]
            and event.execution_run_id == order["execution_run_id"]
            and event.stream_epoch == binding["stream_epoch"]
            and event.sequence_number > binding["after_sequence_number"]
        )

    def _provider_price(self, order: Dict[str, Any], event: RuntimeEvent,
                        outcome: DispatchOutcome) -> vp.ExecutionPrice:
        """Доверенный provider harness (P §1.2/§2.3; ED-23: evidence —
        verbatim payload события T; цена РОВНО bar['open']; PD-7 без
        округления; ED-24: price_time=None /
        EVENT_TIME_ABSENT_DECLARED; price_source_policy=LATER_EVENT)."""
        if outcome.state_version_after is None:
            raise vp.PriceRejection(
                "PRICE_UNAVAILABLE", "accepted исход без state_version")
        payload = event.payload
        bar = payload.get("bar") if isinstance(payload, Mapping) else None
        if event.event_type.value != "BAR_CLOSED" or \
                not isinstance(bar, Mapping) or \
                not all(key in bar for key in
                        ("open", "high", "low", "close", "volume")):
            raise vp.PriceRejection(
                "PRICE_UNAVAILABLE",
                f"событие {event.event_id!r} не несёт bar-payload")
        price_value = float(bar["open"])
        price_payload = {
            "price": price_value,
            "price_basis": vp.OWNER_EXPLICIT,
            "source": HARNESS_PROVIDER,
            "price_time": None,
            "time_policy": EVENT_TIME_ABSENT_DECLARED,
            "stream_epoch": event.stream_epoch,
            "state_version": int(outcome.state_version_after),
            "event_id": event.event_id,
            "sequence_number": event.sequence_number,
            "signal_decision_sha256": order["decision_sha256"],
            "price_source_policy": vp.LATER_EVENT,
            "causality_token": vc.canonical_sha256({
                "provider_version": HARNESS_PROVIDER,
                "event_id": event.event_id,
                "sequence_number": event.sequence_number,
                "state_version": int(outcome.state_version_after),
            }),
            "slippage": {"applied": False, "method": None,
                         "provider_version": HARNESS_PROVIDER},
            "normalization": {"applied": False, "method": None,
                              "tick_size": None,
                              "provider_version": HARNESS_PROVIDER},
        }
        return vp.ExecutionPrice(
            execution_price_sha256=vp.execution_price_sha256_of(
                price_payload),
            **price_payload)

    def _execution_blocked(self, order: Dict[str, Any],
                           event: RuntimeEvent,
                           confirmed: Optional[Tuple[int, int]]) -> None:
        """Шаг 2.0-б (INV-17b/INV-20): окно закрыто — НИКАКОГО fill,
        НИКАКОЙ ретроспективной отмены; ордер заморожен PENDING."""
        self.fail_closed = True
        self.book.set_status(order, STATUS_FROZEN)
        if order["runtime_instance_id"] not in self.blocked_rids:
            self.blocked_rids.append(order["runtime_instance_id"])
        self.book.action(
            action="execution_blocked", order_index=order["order_index"],
            runtime_instance_id=order["runtime_instance_id"],
            reason="PROTOCOL_VIOLATION",
            order_sha256=vc.canonical_sha256({
                key: value for key, value in order.items()
                if not key.startswith("_")}),
            signal_anchors={
                "stream_epoch": order["stream_epoch"],
                "state_version_after": order["state_version_after"],
                "event_id": order["event_id"],
                "sequence_number": order["sequence_number"],
            },
            confirmed_watermark=_wm(confirmed),
            by_event_id=event.event_id)

    def _attempt_apply_after_violation(self, order: Dict[str, Any],
                                       event: RuntimeEvent,
                                       outcome: DispatchOutcome) -> None:
        """Сценарий F TOBL-H5-9: РОВНО ОДНА попытка apply(S) ПОСЛЕ
        advance(E) — РЕАЛЬНЫЙ публичный вызов VPM; ожидание —
        PositionStateError (guard 3: confirmed != S-якоря), НИКАКОГО
        перехода, PJ получает protocol_violation. Исход фиксируется в
        книге (fail-closed доказательство); исключение НЕ маскируется
        (не превращается в успех)."""
        rid = order["runtime_instance_id"]
        try:
            price = self._provider_price(order, event, outcome)
        except PriceRejection as rejection:
            raise HarnessProtocolViolation(
                "violation-сценарий: provider отказал "
                f"({rejection.reason}) — сценарий F предполагает "
                "валидный бар") from rejection
        applied_before = self.env.vpm.applied_watermark(rid)
        try:
            transition = self.env.vpm.apply(
                order["_signal"], order["_verdict"], price)
        except Exception as exc:   # ожидаемая ветка fail-closed
            self.book.action(
                action="apply_rejected_after_advance",
                order_index=order["order_index"],
                runtime_instance_id=rid,
                error_class=type(exc).__name__,
                error_detail=str(exc),
                by_event_id=event.event_id)
            applied_after = self.env.vpm.applied_watermark(rid)
            if applied_after != applied_before:
                raise HarnessProtocolViolation(
                    "violation-сценарий: applied watermark сдвинулся "
                    "отклонённым apply")
            return
        # apply НЕ обязан проходить; если прошёл — это дефект VPM/глюка
        raise HarnessProtocolViolation(
            "violation-сценарий: apply ПОСЛЕ advance ПРОШЁЛ — нарушение "
            f"INV-17b/guard 3; переход {transition.transition_kind}")

    # --- RESET-протокол и downstream -----------------------------------------

    def _downstream_notices(self, event: RuntimeEvent,
                            outcome: DispatchOutcome,
                            items: Sequence[Any]) -> Optional[Any]:
        """DC-2/DC-1 обработка: interpret / RESET-протокол (R §5)."""
        signal = None
        for item in items:
            if isinstance(item, ds.ResetNotice):
                self._reset_protocol(item)
            elif isinstance(item, ds.DecisionEvent):
                record_signal = self.env.interpreter.interpret(item)
                self.signals.append({
                    "event_id": event.event_id,
                    "signal": dict(record_signal.as_dict()),
                })
                if signal is None:
                    signal = record_signal
            else:
                # DC-3 SuspensionNotice / DC-4 DeliveryFailureNotice —
                # audit-only; позиционных действий нет
                pass
        return signal

    def _reset_protocol(self, notice: ds.ResetNotice) -> None:
        """RESET-протокол (R §5; §5.5): отмена PENDING-ордеров rid ДО
        vpm.on_reset; apply_reset Interpreter/Gate; on_reset VPM."""
        rid = notice.runtime_instance_id
        confirmed_before = self.env.vpm.confirmed_watermark(rid)
        for order in self.book.pending_orders(rid):
            if order["status"] != STATUS_PENDING:
                continue
            self.book.set_status(order, STATUS_CANCELLED)
            self.book.action(
                action="order_cancelled", order_index=order["order_index"],
                runtime_instance_id=rid, reason=CANCEL_RESET,
                by_event_id=notice.event_id,
                reset_epoch_after=notice.stream_epoch_after,
                reset_anchor=notice.state_version_after)
        self.env.interpreter.apply_reset(notice)
        self.env.gate.apply_reset(notice)
        self.env.vpm.on_reset(notice)
        self._wm_record("on_reset", rid, confirmed_before,
                        self.env.vpm.confirmed_watermark(rid), None,
                        notice=notice.as_dict())
        # Ре-активация экземпляра (R-5: RESET -> reinitialize() ->
        # INITIALIZED -> activate() -> ACTIVE) — интервенция владельца,
        # выполняемая ТОЛЬКО на границах батчей (зеркало §5.6 п.4:
        # lifecycle-интервенции между dispatch-ами батча запрещены;
        # D3 — честное различие режимов). Откладывается до конца run().
        if rid not in self._reactivation_pending:
            self._reactivation_pending.append(rid)

    # --- Risk Gate + создание ордера ------------------------------------------

    def _risk_phase(self, signal, record: Dict[str, Any]) -> None:
        rid = signal.runtime_instance_id
        if signal.signal_kind not in ("ENTRY_SIGNAL", "EXIT_SIGNAL"):
            return
        if rid in self.blocked_rids:
            # INV-20: исполнение экземпляра блокировано — новые ордера
            # не создаются (решения upstream не затрагиваются)
            self.book.action(
                action="order_creation_blocked",
                runtime_instance_id=rid,
                decision_sha256=signal.decision_sha256,
                by_event_id=signal.event_id)
            return
        context = build_risk_context(signal, self.env)
        verdict = self.env.gate.check(signal, context)
        self.verdicts.append({
            "event_id": signal.event_id,
            "verdict": dict(verdict.as_dict()),
        })
        record["verdict"] = dict(verdict.as_dict())
        if not verdict.allowed:
            return
        position = self.env.vpm.position_view(rid)
        if signal.signal_kind == "ENTRY_SIGNAL" and \
                position.status == vp.OPEN:
            # шаг 11: ENTRY при OPEN -> order_not_created (закрытая
            # причина; LIFECYCLE §6/§7); НИКАКОГО нового ордера
            self.book.action(
                action="order_not_created",
                runtime_instance_id=rid,
                decision_sha256=signal.decision_sha256,
                reason=NOT_CREATED_POSITION_OPEN,
                by_event_id=signal.event_id)
            return
        if signal.signal_kind == "EXIT_SIGNAL" and \
                position.status == vp.FLAT:
            self.book.action(
                action="order_not_created",
                runtime_instance_id=rid,
                decision_sha256=signal.decision_sha256,
                reason="NO_OPEN_POSITION_EXIT",
                by_event_id=signal.event_id)
            return
        quantity = self.env.position_policy.quantity_for(
            signal.instrument_id)
        order = self.book.create_order(
            rid=rid, signal=signal, verdict=verdict, quantity=quantity)
        # порядок хранит frozen контракты DC-5/DC-6 для fill-фазы
        order["_signal"] = signal
        order["_verdict"] = verdict

    # --- watermark-трассировка ------------------------------------------------

    def _wm_record(self, op: str, rid: str, confirmed_before,
                   confirmed_after, event: Optional[RuntimeEvent],
                   applied_after: Optional[Tuple[int, int]] = None,
                   notice: Optional[Mapping[str, Any]] = None) -> None:
        self.wm_trace.append({
            "op": op,
            "runtime_instance_id": rid,
            "confirmed_before": _wm(confirmed_before),
            "confirmed_after": _wm(confirmed_after),
            "applied_after": _wm(applied_after)
            if applied_after is not None else _wm(
                self.env.vpm.applied_watermark(rid)),
            "event_id": event.event_id if event is not None else None,
            "notice": dict(notice) if notice is not None else None,
        })


# --- вспомогательные функции -------------------------------------------------

def _wm(value) -> Optional[List[int]]:
    if value is None:
        return None
    return [int(value[0]), int(value[1])]


def _outcome_dict(outcome: DispatchOutcome) -> Dict[str, Any]:
    return {
        "runtime_instance_id": outcome.runtime_instance_id,
        "accepted": outcome.accepted,
        "kind": outcome.kind,
        "state_version_after": outcome.state_version_after,
        "stream_epoch_after": outcome.stream_epoch_after,
        "reason_code": outcome.reason_code,
        "error": outcome.error,
    }


def _item_dict(item: Any) -> Dict[str, Any]:
    return dict(item.as_dict())


def build_risk_context(signal, env) -> rg.RiskContext:
    """RiskContext glue-адаптера (PD-16) harness: F-1 СТРОГО
    (context.stream_epoch == signal.stream_epoch; context.state_version
    == signal.state_version_after); раздел PORTFOLIO_POSITIONS из
    ПУБЛИЧНОГО position_view (FLAT -> 0; OPEN -> 1); остальные разделы
    не объявлены (отсутствие данных ≠ ноль)."""
    position = env.vpm.position_view(signal.runtime_instance_id)
    open_count = 1 if (position is not None
                       and position.status == vp.OPEN) else 0
    fields: Dict[str, Any] = {
        "risk_context_version": "risk_context_v1",
        "context_id": f"ctx_{signal.signal_sha256[:12]}",
        "runtime_instance_id": signal.runtime_instance_id,
        "execution_run_id": signal.execution_run_id,
        "instrument_id": signal.instrument_id,
        "stream_epoch": signal.stream_epoch,
        "state_version": signal.state_version_after,
        "state_sha256": None,
        "provided_sections": ("PORTFOLIO_POSITIONS",),
        "active_positions_count": open_count,
        "instrument_positions_count": open_count,
        "instrument_exposure": None,
        "total_exposure": None,
        "period_pnl": None,
        "consecutive_losses": None,
    }
    sha = vc.canonical_sha256(dict(fields))
    return rg.RiskContext(risk_context_sha256=sha, **fields)


def _verify_transition_anchors(transition, order: Dict[str, Any],
                               price) -> None:
    """Верификация якорей confirm_fill_applied (§3.3; публичные поля
    DC-7 PositionTransition)."""
    signal = order["_signal"]
    expected = {
        "runtime_instance_id": order["runtime_instance_id"],
        "decision_sha256": signal.decision_sha256,
        "signal_sha256": signal.signal_sha256,
        "verdict_sha256": order["verdict_sha256"],
        "stream_epoch": order["stream_epoch"],
        "state_version_after": order["state_version_after"],
        "event_id": order["event_id"],
        "sequence_number": order["sequence_number"],
        "execution_price_sha256": price.execution_price_sha256,
    }
    mismatches = []
    for field, expected_value in expected.items():
        actual = getattr(transition, field, None)
        if actual != expected_value:
            mismatches.append((field, actual, expected_value))
    if mismatches:
        raise HarnessProtocolViolation(
            "верификация якорей перехода (§3.3) провалилась: "
            f"{mismatches}")
    if not getattr(transition, "transition_sha256", None):
        raise HarnessProtocolViolation("transition_sha256 отсутствует")
    if transition.transition_kind not in (vp.OPENED, vp.CLOSED):
        raise HarnessProtocolViolation(
            "переход не является state-changing: "
            f"{transition.transition_kind!r}")
