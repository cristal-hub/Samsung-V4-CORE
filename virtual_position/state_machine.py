# virtual_position/state_machine.py
# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION. Group E — FSM СЛОТА/ВХОЖДЕНИЙ
# (VIRTUAL_POSITION_LIFECYCLE §1–§2/§6; DATA_CONTRACTS §4.1; PD-2/PD-5/
# PD-11/PD-18; 8 kinds; accrued_entry_fee-переходы CORRECTION-3).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# ГРАНИЦА (ARCHITECTURE §2): FSM выполняет ПРОВЕРЕННЫЕ переходы слота и
# собирает вхождения/переходы; НЕ хранит историю (журнал — отдельно); НЕ
# решает политику (резолюция данных владельца — manager); guards 0–6
# (протокол/реестры/watermark'и) — конвейер manager.apply() (LIFECYCLE
# §3 «Конвейер apply()» — публичный метод менеджера). Шаг 7 (ветвление
# signal_kind × статус) — ЧИСТАЯ функция этого модуля.
#
# Небылицы, которых в FSM НЕТ (LIFECYCLE §2): REOPENED, PENDING/FILLED,
# PARTIALLY_CLOSED, INCREASED/DECREASED, REJECTED_DUPLICATE.
#
# Только stdlib + принятая база H.2.

from __future__ import annotations

from typing import Mapping, Optional

from validators.immutability import jsonable_copy

from . import dictionaries as D
from .canonical import position_id_from, position_key_sha256_from
from .errors import PositionEvaluationError
from .model import (
    CLOSED_BY_RESET_CLEARING,
    CLOSED_BY_SIGNAL,
    STATE_SNAPSHOT_FIELDS,
    PositionTransition,
    VirtualPosition,
)


def _evaluation_fail(message: str) -> None:
    raise PositionEvaluationError(message)


# --- каноническая таблица переходов слота (LIFECYCLE §2) -------------------
# kind → (status_before, status_after). Диагностические kinds оставляют
# статус без изменений (identity-переходы).

STATE_CHANGING_TABLE = {
    D.OPENED: (D.FLAT, D.OPEN),
    D.CLOSED: (D.OPEN, D.CLOSED_STATUS),
    D.RESET_CLEARING: (D.OPEN, D.CLEARED),
}

DIAGNOSTIC_TABLE = {
    D.ENTRY_IGNORED_POSITION_OPEN: (D.OPEN, D.OPEN),
    D.EXIT_IGNORED_NO_POSITION: (D.FLAT, D.FLAT),
    D.EXECUTION_PRICE_REJECTED: None,   # любой → тот же статус
    D.POSITION_DATA_UNAVAILABLE: None,  # любой → тот же статус
    D.UNSUPPORTED_OPERATION: (D.OPEN, D.OPEN),  # запрос увеличения/
    # частичного закрытия при открытом вхождении (PD-5; v1-канал запроса
    # отсутствует — EXIT закрывает всё; ENTRY@OPEN → ENTRY_IGNORED PD-2)
}


def resolve_transition_kind(signal_kind: str, slot_status: str) -> str:
    """Шаг 7 конвейера apply() (LIFECYCLE §3.7): ветвление
    signal_kind × статус слота. ENTRY/EXIT — кандидаты, НЕ факт
    открытия/закрытия (SIGNAL_INTEGRATION_CONTRACT §1)."""
    if signal_kind == "ENTRY_SIGNAL":
        if slot_status == D.FLAT:
            return D.OPENED
        if slot_status == D.OPEN:
            return D.ENTRY_IGNORED_POSITION_OPEN
        _evaluation_fail(
            f"ENTRY при статусе слота {slot_status!r} недопустим "
            "(активные вхождения ∈ {0, 1}; PD-2)")
    if signal_kind == "EXIT_SIGNAL":
        if slot_status == D.OPEN:
            return D.CLOSED
        if slot_status == D.FLAT:
            return D.EXIT_IGNORED_NO_POSITION
        _evaluation_fail(
            f"EXIT при статусе слота {slot_status!r} недопустим")
    _evaluation_fail(
        f"signal_kind {signal_kind!r} вне маршрутизируемых кандидатов "
        "{{ENTRY_SIGNAL, EXIT_SIGNAL}} (guard 1 отсекает NO_SIGNAL/"
        "ERROR_SIGNAL — SIGNAL_INTEGRATION §1)")


def check_transition(kind: str, slot_status: str) -> None:
    """Проверка перехода по канонической таблице (защита от «собственного
    упрощённого FSM»): недопустимая пара kind × статус →
    PositionEvaluationError (дефект сборки, БЕЗ мутаций)."""
    if kind in STATE_CHANGING_TABLE:
        expected_before, expected_after = STATE_CHANGING_TABLE[kind]
        if slot_status != expected_before:
            _evaluation_fail(
                f"переход {kind}: статус слота {slot_status!r} != "
                f"ожидаемого {expected_before!r} (LIFECYCLE §2)")
        return
    if kind in DIAGNOSTIC_TABLE:
        table = DIAGNOSTIC_TABLE[kind]
        if table is None:
            return
        expected_before, expected_after = table
        if slot_status != expected_before:
            _evaluation_fail(
                f"диагностический переход {kind}: статус слота "
                f"{slot_status!r} != ожидаемого {expected_before!r}")
        return
    _evaluation_fail(f"kind {kind!r} вне закрытого словаря переходов")


def build_state_snapshot(slot_status: str,
                         occurrence: Optional[VirtualPosition]) -> Mapping:
    """Канонический snapshot-маппинг слота для before_state/after_state
    (DATA_CONTRACTS §4.2: {status, remaining_qty, avg_entry_price,
    accrued_entry_fee, fees_paid_total, realized_pnl}). FLAT —
    подтверждённое нулевое состояние (PD-10 ZERO_WHEN_CONFIRMED)."""
    if slot_status == D.FLAT:
        if occurrence is not None:
            _evaluation_fail("FLAT слот не может нести активное вхождение")
        return {
            "status": D.FLAT,
            "remaining_qty": 0.0,
            "avg_entry_price": None,
            "accrued_entry_fee": 0.0,
            "fees_paid_total": 0.0,
            "realized_pnl": 0.0,
        }
    if occurrence is None:
        _evaluation_fail(
            f"статус {slot_status!r} требует активное вхождение")
    expected_status = {
        D.OPEN: D.OPEN,
        D.CLOSED_STATUS: D.CLOSED_STATUS,
        D.CLEARED: D.CLEARED,
    }[slot_status]
    if occurrence.status != expected_status:
        _evaluation_fail(
            f"статус слота {slot_status!r} противоречит статусу вхождения "
            f"{occurrence.status!r}")
    return {
        "status": occurrence.status,
        "remaining_qty": occurrence.remaining_qty,
        "avg_entry_price": occurrence.avg_entry_price,
        "accrued_entry_fee": occurrence.accrued_entry_fee,
        "fees_paid_total": occurrence.fees_paid_total,
        "realized_pnl": occurrence.realized_pnl,
    }


def event_anchor_from_signal(signal) -> Mapping:
    """Якорь события из DC-5 (DOMAIN_MODEL §8: {event_id, event_type,
    sequence_number, stream_epoch, state_version_after, event_time});
    event_time — verbatim из данных: DC-5 поля не несёт [ФАКТ] → None
    (отсутствие декларировано; никаких синтетических времён — V-9=B)."""
    return {
        "event_id": signal.event_id,
        "event_type": signal.event_type,
        "sequence_number": signal.sequence_number,
        "stream_epoch": signal.stream_epoch,
        "state_version_after": signal.state_version_after,
        "event_time": None,
    }


def event_anchor_from_notice(notice) -> Mapping:
    """Якорь закрывающего события из DC-2 ResetNotice (nullable поля
    event_id/sequence_number для trigger='api' [ФАКТ notices.py])."""
    return {
        "event_id": notice.event_id,
        "event_type": None,
        "sequence_number": notice.sequence_number,
        "stream_epoch": notice.stream_epoch_after,
        "state_version_after": notice.state_version_after,
        "event_time": None,
    }


def build_opened_occurrence(*, runtime_instance_id: str,
                            execution_run_id: str, instrument_id: str,
                            definition_sha256: str, profile_hash: str,
                            stream_epoch: int, position_seq: int,
                            direction: str, quantity: float,
                            execution_price, entry_fee_amount: float,
                            opened_event_anchor: Mapping,
                            decision_sha256: str,
                            signal_sha256: str, verdict_sha256: str,
                            execution_price_sha256: str,
                            position_config_sha256: str) -> VirtualPosition:
    """OPENED-вхождение (ACCOUNTING_MODEL §3 OPENED): fees_amount =
    entry_fee_amount; accrued_entry_fee = entry_fee_amount;
    fees_paid_total = 0 + entry_fee_amount; realized_pnl_delta = None
    (без realized-результата); avg_entry_price — ExecutionPrice открытия,
    НИКОГДА не пересчитывается."""
    position_id = position_id_from(
        runtime_instance_id=runtime_instance_id,
        execution_run_id=execution_run_id,
        instrument_id=instrument_id,
        definition_sha256=definition_sha256,
        profile_hash=profile_hash,
        stream_epoch=stream_epoch,
        position_seq=position_seq)
    return VirtualPosition(
        position_id=position_id,
        runtime_instance_id=runtime_instance_id,
        execution_run_id=execution_run_id,
        instrument_id=instrument_id,
        definition_sha256=definition_sha256,
        profile_hash=profile_hash,
        stream_epoch=stream_epoch,
        position_seq=position_seq,
        direction=direction,
        opened_qty=quantity,
        remaining_qty=quantity,
        avg_entry_price=execution_price.price,
        accrued_entry_fee=entry_fee_amount,
        realized_pnl=0.0,
        fees_paid_total=0.0 + entry_fee_amount,
        status=D.OPEN,
        closed_by=None,
        pnl_unresolved=False,
        opened_event_anchor=opened_event_anchor,
        closed_event_anchor=None,
        opened_signal_sha256=signal_sha256,
        closed_signal_sha256=None,
        opened_verdict_sha256=verdict_sha256,
        closed_verdict_sha256=None,
        opened_execution_price_sha256=execution_price_sha256,
        closed_execution_price_sha256=None,
        last_decision_sha256=decision_sha256,
        position_config_sha256=position_config_sha256,
    )


def build_closed_occurrence(occurrence: VirtualPosition,
                            execution_price, *, exit_fee_amount: float,
                            closed_event_anchor: Mapping,
                            decision_sha256: str, signal_sha256: str,
                            verdict_sha256: str,
                            execution_price_sha256: str
                            ) -> tuple:
    """CLOSED-вхождение (ACCOUNTING_MODEL §3 CLOSED; CORRECTION-3):
    gross = (execution_price − avg_entry_price) × opened_qty × d;
    fees_amount = exit_fee_amount; fees_paid_total += exit_fee_amount
    (== entry + exit — сохраняет обе); realized_pnl_delta = gross −
    accrued_entry_fee − exit_fee_amount (ОБЕ комиссии, каждая РОВНО ОДИН
    раз); accrued_entry_fee → 0 (погашена); remaining_qty → 0 (PD-5).
    Возвращает (новое вхождение, realized_pnl_delta)."""
    if occurrence.status != D.OPEN:
        _evaluation_fail(
            f"CLOSED допустим только для OPEN вхождения; получено "
            f"{occurrence.status!r}")
    if occurrence.remaining_qty <= 0:
        _evaluation_fail(
            "CLOSED требует положительный remaining_qty (PD-5; полное "
            f"закрытие); получено {occurrence.remaining_qty!r}")
    sign = D.DIRECTION_SIGN[occurrence.direction]
    gross = (execution_price.price - occurrence.avg_entry_price) \
        * occurrence.opened_qty * sign
    realized_delta = gross - occurrence.accrued_entry_fee - exit_fee_amount
    closed_position = VirtualPosition(
        position_id=occurrence.position_id,
        runtime_instance_id=occurrence.runtime_instance_id,
        execution_run_id=occurrence.execution_run_id,
        instrument_id=occurrence.instrument_id,
        definition_sha256=occurrence.definition_sha256,
        profile_hash=occurrence.profile_hash,
        stream_epoch=occurrence.stream_epoch,
        position_seq=occurrence.position_seq,
        direction=occurrence.direction,
        opened_qty=occurrence.opened_qty,
        remaining_qty=0.0,
        avg_entry_price=occurrence.avg_entry_price,
        accrued_entry_fee=0.0,
        realized_pnl=occurrence.realized_pnl + realized_delta,
        fees_paid_total=occurrence.fees_paid_total + exit_fee_amount,
        status=D.CLOSED_STATUS,
        closed_by=CLOSED_BY_SIGNAL,
        pnl_unresolved=False,
        opened_event_anchor=jsonable_copy(occurrence.opened_event_anchor),
        closed_event_anchor=closed_event_anchor,
        opened_signal_sha256=occurrence.opened_signal_sha256,
        closed_signal_sha256=signal_sha256,
        opened_verdict_sha256=occurrence.opened_verdict_sha256,
        closed_verdict_sha256=verdict_sha256,
        opened_execution_price_sha256=occurrence
            .opened_execution_price_sha256,
        closed_execution_price_sha256=execution_price_sha256,
        last_decision_sha256=decision_sha256,
        position_config_sha256=occurrence.position_config_sha256,
    )
    return closed_position, realized_delta


def build_cleared_occurrence(occurrence: VirtualPosition, *,
                             closed_event_anchor: Mapping,
                             decision_sha256: str) -> VirtualPosition:
    """CLEARED-вхождение (RESET_CLEARING; PD-11; CORRECTION-3): без
    цены/комиссии/PnL; pnl_unresolved=True; accrued_entry_fee и
    fees_paid_total СОХРАНЯЮТСЯ (sunk cost в pre-reset снимке;
    fees_paid_total — историческая сумма, entry fee уже учтена при
    OPENED); closed_execution_price_sha256=None."""
    if occurrence.status != D.OPEN:
        _evaluation_fail(
            f"RESET_CLEARING допустим только для OPEN вхождения; "
            f"получено {occurrence.status!r}")
    return VirtualPosition(
        position_id=occurrence.position_id,
        runtime_instance_id=occurrence.runtime_instance_id,
        execution_run_id=occurrence.execution_run_id,
        instrument_id=occurrence.instrument_id,
        definition_sha256=occurrence.definition_sha256,
        profile_hash=occurrence.profile_hash,
        stream_epoch=occurrence.stream_epoch,
        position_seq=occurrence.position_seq,
        direction=occurrence.direction,
        opened_qty=occurrence.opened_qty,
        remaining_qty=0.0,
        avg_entry_price=occurrence.avg_entry_price,
        accrued_entry_fee=occurrence.accrued_entry_fee,
        realized_pnl=occurrence.realized_pnl,
        fees_paid_total=occurrence.fees_paid_total,
        status=D.CLEARED,
        closed_by=CLOSED_BY_RESET_CLEARING,
        pnl_unresolved=True,
        opened_event_anchor=jsonable_copy(occurrence.opened_event_anchor),
        closed_event_anchor=closed_event_anchor,
        opened_signal_sha256=occurrence.opened_signal_sha256,
        closed_signal_sha256=None,
        opened_verdict_sha256=occurrence.opened_verdict_sha256,
        closed_verdict_sha256=None,
        opened_execution_price_sha256=occurrence
            .opened_execution_price_sha256,
        closed_execution_price_sha256=None,
        last_decision_sha256=occurrence.last_decision_sha256,
        position_config_sha256=occurrence.position_config_sha256,
    )


def build_transition(*, transition_kind: str, runtime_instance_id: str,
                     execution_run_id: str, instrument_id: str,
                     definition_sha256: str, profile_hash: str,
                     position_id: Optional[str],
                     position_key_sha256: Optional[str],
                     position_seq: Optional[int],
                     decision_sha256: str,
                     signal_sha256: Optional[str],
                     verdict_sha256: Optional[str],
                     event_id: Optional[str], event_type: Optional[str],
                     sequence_number: Optional[int], stream_epoch: int,
                     state_version_after: Optional[int],
                     before_state: Optional[Mapping],
                     after_state: Optional[Mapping],
                     qty_delta: Optional[float],
                     price: Optional[float],
                     price_basis: Optional[str],
                     execution_price_sha256: Optional[str],
                     fees_amount: Optional[float],
                     realized_pnl_delta: Optional[float],
                     pnl_unresolved: bool,
                     position_policy_version: str,
                     position_config_sha256: str,
                     data_unavailable_reason: Optional[str],
                     rejection_reason: Optional[str],
                     watermark_after: Mapping,
                     processing_timestamp: Optional[str]
                     ) -> PositionTransition:
    """Сборка frozen PositionTransition (guard 8): sha вычисляется
    детерминированно; дефект сборки (инварианты DATA_CONTRACTS §4.2) →
    PositionEvaluationError (audit-only — manager журналирует и
    пробрасывает; состояние НЕ меняется)."""
    payload = {
        "transition_kind": transition_kind,
        "runtime_instance_id": runtime_instance_id,
        "execution_run_id": execution_run_id,
        "instrument_id": instrument_id,
        "definition_sha256": definition_sha256,
        "profile_hash": profile_hash,
        "position_id": position_id,
        "position_key_sha256": position_key_sha256,
        "position_seq": position_seq,
        "decision_sha256": decision_sha256,
        "signal_sha256": signal_sha256,
        "verdict_sha256": verdict_sha256,
        "event_id": event_id,
        "event_type": event_type,
        "sequence_number": sequence_number,
        "stream_epoch": stream_epoch,
        "state_version_after": state_version_after,
        "before_state": (jsonable_copy(before_state)
                         if before_state is not None else None),
        "after_state": (jsonable_copy(after_state)
                        if after_state is not None else None),
        "qty_delta": qty_delta,
        "price": price,
        "price_basis": price_basis,
        "execution_price_sha256": execution_price_sha256,
        "fees_amount": fees_amount,
        "realized_pnl_delta": realized_pnl_delta,
        "pnl_unresolved": pnl_unresolved,
        "position_policy_version": position_policy_version,
        "position_config_sha256": position_config_sha256,
        "data_unavailable_reason": data_unavailable_reason,
        "rejection_reason": rejection_reason,
        "watermark_after": jsonable_copy(watermark_after),
    }
    from validators.canonical import canonical_sha256
    transition_sha256 = canonical_sha256(payload)
    return PositionTransition(
        transition_kind=transition_kind,
        runtime_instance_id=runtime_instance_id,
        execution_run_id=execution_run_id,
        instrument_id=instrument_id,
        definition_sha256=definition_sha256,
        profile_hash=profile_hash,
        position_id=position_id,
        position_key_sha256=position_key_sha256,
        position_seq=position_seq,
        decision_sha256=decision_sha256,
        signal_sha256=signal_sha256,
        verdict_sha256=verdict_sha256,
        event_id=event_id,
        event_type=event_type,
        sequence_number=sequence_number,
        stream_epoch=stream_epoch,
        state_version_after=state_version_after,
        before_state=(jsonable_copy(before_state)
                      if before_state is not None else None),
        after_state=(jsonable_copy(after_state)
                     if after_state is not None else None),
        qty_delta=qty_delta,
        price=price,
        price_basis=price_basis,
        execution_price_sha256=execution_price_sha256,
        fees_amount=fees_amount,
        realized_pnl_delta=realized_pnl_delta,
        pnl_unresolved=pnl_unresolved,
        position_policy_version=position_policy_version,
        position_config_sha256=position_config_sha256,
        data_unavailable_reason=data_unavailable_reason,
        rejection_reason=rejection_reason,
        watermark_after=jsonable_copy(watermark_after),
        transition_sha256=transition_sha256,
        processing_timestamp=processing_timestamp,
    )


def slot_key_sha256_for(*, runtime_instance_id: str,
                        execution_run_id: str, instrument_id: str,
                        definition_sha256: str, profile_hash: str,
                        stream_epoch: int) -> str:
    """position_key_sha256 для slot-уровневых диагностик
    (DOMAIN_MODEL §3.3)."""
    return position_key_sha256_from(
        runtime_instance_id=runtime_instance_id,
        execution_run_id=execution_run_id,
        instrument_id=instrument_id,
        definition_sha256=definition_sha256,
        profile_hash=profile_hash,
        stream_epoch=stream_epoch)


__all__ = [
    "STATE_CHANGING_TABLE", "DIAGNOSTIC_TABLE",
    "resolve_transition_kind", "check_transition",
    "build_state_snapshot", "event_anchor_from_signal",
    "event_anchor_from_notice", "build_opened_occurrence",
    "build_closed_occurrence", "build_cleared_occurrence",
    "build_transition", "slot_key_sha256_for",
]
