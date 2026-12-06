# virtual_execution/lifecycle.py
# SAMSUNG V4 — STAGE H.7.5 IMPLEMENTATION V1 (GROUP D — VIRTUAL ORDER
# LIFECYCLE). Закрытый конечный автомат ордера/филла
# (VIRTUAL_ORDER_LIFECYCLE §1/§2; ED-3 — РАТИФИЦИРОВАНО PHASE 1.7).
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# АВТОМАТ ОРДЕРА (ED-3; LIFECYCLE §1.2):
#   PENDING → FILLED     (fill_created; окно открыто; pre-flight пройден)
#   PENDING → CANCELLED  (order_cancelled; причина из CANCELLATION_REASONS;
#                         все cancel-ветки ДО advance window-события)
#   FILLED  → APPLIED    (fill_applied; vpm.apply() успешен; якоря вериф.)
#   APPLIED/CANCELLED → * : ЗАПРЕЩЕНО (терминальные)
#   FILLED  → * (иной):  ЗАПРЕЩЕНО (единственный исход — APPLIED; особый
#               случай fill_voided касается ФИЛЛА, ордер замораживается
#               FILLED — LIFECYCLE §1.3; перехода FILLED→CANCELLED НЕТ)
#   PENDING → PENDING (РОВНО тот же контент): идемпотентный no-op (ED-4)
#
# АВТОМАТ ФИЛЛА (LIFECYCLE §2):
#   CREATED → APPLIED (верифицированное применение)
#   CREATED → VOIDED  (ТОЛЬКО служебно и ТОЛЬКО после верифицированной
#                      неприменённости — протокол трёх исходов R §6:
#                      Outcome 2; Outcome 3 → execution_blocked)
#   APPLIED/VOIDED → * : ЗАПРЕЩЕНО
#
# Недопустимый переход — ГРОМКИЙ отказ (ExecutionStateError), НИКОГДА
# не тихий no-op (§6.2 задания ТЗ GATE-2; LIFECYCLE §1.2).
#
# Только stdlib; никаких wall-clock/случайности/сети/потоков (N-20).

from __future__ import annotations

from typing import Mapping, Optional

from . import dictionaries as D
from .errors import ExecutionStateError
from .models import VirtualFill, VirtualOrder

# --- таблица переходов ордера (LIFECYCLE §1.2) -----------------------------------

ORDER_TRANSITIONS: Mapping[str, Mapping[str, Optional[str]]] = {
    # from -> {to -> journal_kind (None — идемпотентный no-op без записи)}
    "PENDING": {
        "FILLED": "fill_created",
        "CANCELLED": "order_cancelled",
        "PENDING": None,   # идемпотентный повтор (ED-4) — отдельная ветка
    },
    "FILLED": {
        "APPLIED": "fill_applied",
    },
    "APPLIED": {},
    "CANCELLED": {},
}

# --- таблица переходов филла (LIFECYCLE §2.1) -------------------------------------

FILL_TRANSITIONS: Mapping[str, Mapping[str, str]] = {
    "CREATED": {
        "APPLIED": "fill_applied",
        "VOIDED": "fill_voided",
    },
    "APPLIED": {},
    "VOIDED": {},
}

TERMINAL_ORDER_STATES: tuple = ("APPLIED", "CANCELLED")
TERMINAL_FILL_STATES: tuple = ("APPLIED", "VOIDED")


def require_order_transition(order: VirtualOrder, to_state: str,
                             ) -> Optional[str]:
    """Проверка перехода ордера; возвращает kind журнальной записи или
    None (идемпотентный no-op). Запрещённый переход →
    ExecutionStateError (громко; никакого тихого no-op)."""
    if to_state not in D.ORDER_STATE_VALUES:
        raise ExecutionStateError(
            f"переход ордера {order.order_sha256[:12]}…: целевое "
            f"состояние {to_state!r} вне закрытого словаря "
            f"{list(D.ORDER_STATE_VALUES)}")
    if order.state == to_state:
        # Идемпотентный повтор с РОВНО тем же контентом (ED-4): вызову
        # приём только для PENDING→PENDING; для терминальных состояний
        # повтор операцией не является и отвергается.
        if order.state == "PENDING":
            return None
        raise ExecutionStateError(
            f"переход ордера {order.order_sha256[:12]}…: повторная "
            f"операция над терминальным состоянием {order.state!r} "
            "запрещена")
    table = ORDER_TRANSITIONS[order.state]
    kind = table.get(to_state)
    if kind is None and to_state != order.state:
        raise ExecutionStateError(
            f"переход ордера {order.order_sha256[:12]}…: "
            f"{order.state!r} → {to_state!r} ЗАПРЕЩЁН (закрытый автомат "
            f"ED-3; LIFECYCLE §1.2); допустимые цели из {order.state!r}: "
            f"{sorted(table.keys())}")
    return kind


def transition_order(order: VirtualOrder, to_state: str,
                     ) -> "tuple[VirtualOrder, Optional[str]]":
    """Выполнение перехода ордера: новый frozen экземпляр + kind
    журнальной записи (или None для идемпотентного no-op)."""
    kind = require_order_transition(order, to_state)
    if kind is None:
        return order, None
    return order.with_state(to_state), kind


def require_fill_transition(fill: VirtualFill, to_state: str) -> str:
    """Проверка перехода филла; возвращает kind журнальной записи.
    Запрещённый переход → ExecutionStateError."""
    if to_state not in D.FILL_STATE_VALUES:
        raise ExecutionStateError(
            f"переход филла {fill.fill_sha256[:12]}…: целевое состояние "
            f"{to_state!r} вне закрытого словаря "
            f"{list(D.FILL_STATE_VALUES)}")
    if fill.state == to_state:
        raise ExecutionStateError(
            f"переход филла {fill.fill_sha256[:12]}…: повторная операция "
            f"над состоянием {fill.state!r} запрещена")
    table = FILL_TRANSITIONS[fill.state]
    kind = table.get(to_state)
    if kind is None:
        raise ExecutionStateError(
            f"переход филла {fill.fill_sha256[:12]}…: {fill.state!r} → "
            f"{to_state!r} ЗАПРЕЩЁН (закрытый автомат; LIFECYCLE §2.1); "
            f"допустимые цели из {fill.state!r}: {sorted(table.keys())}")
    return kind


def is_outstanding(order: VirtualOrder) -> bool:
    """outstanding-ордер — ордер в состоянии PENDING (LIFECYCLE §1)."""
    return order.state == "PENDING"


def qualification_matches(order: VirtualOrder, evidence: Mapping) -> bool:
    """Квалификация события как допустимого бара ордера (LIFECYCLE §6
    п.4; P §2.2 (1)-(4)): BAR_CLOSED; инструмент/прогон ордера; та же
    эпоха; sequence_number СТРОГО после after_sequence_number binding'а.
    УСЛОВИЕ (5) (окно: РОВНО следующее accepted-событие) — протокольный
    инвариант INV-17a/17b, проверяемый гейтом окна движка по
    watermark'ам, НЕ этим предикатом (shape identity ордера не меняется;
    P §2.2)."""
    binding = order.eligible_bar_binding
    return (
        evidence.get("event_type") in D.ELIGIBLE_PRICE_EVENT_KINDS
        and evidence.get("instrument_id") == order.instrument_id
        and evidence.get("execution_run_id") == order.execution_run_id
        and evidence.get("stream_epoch") == binding["stream_epoch"]
        and isinstance(evidence.get("sequence_number"), int)
        and evidence["sequence_number"]
        > binding["after_sequence_number"]
    )


__all__ = [
    "ORDER_TRANSITIONS",
    "FILL_TRANSITIONS",
    "TERMINAL_ORDER_STATES",
    "TERMINAL_FILL_STATES",
    "require_order_transition",
    "transition_order",
    "require_fill_transition",
    "is_outstanding",
    "qualification_matches",
]
