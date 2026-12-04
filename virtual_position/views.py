# virtual_position/views.py
# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION. Group D/F — СБОРКА СНИМКОВ
# (VP-4 PositionView/PortfolioView; DATA_CONTRACTS §7;
# RISK_GATE_INTEGRATION_CONTRACT §3; ACCOUNTING_MODEL §5–§7; PD-9/PD-10
# GROSS NON-NEGATIVE EXPOSURE (H.7.3.5)/PD-12/PD-14/PD-15/PD-20).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# ИНВАРИАНТЫ СНИМКОВ (RISK_GATE_INTEGRATION_CONTRACT §3; AI-13):
#   * значение ЛИБО достоверно вычислено, ЛИБО None с причиной из
#     закрытого словаря PORTFOLIO_VIEW_COMPLETENESS_REASONS — НИКОГДА
#     ноль вместо отсутствующих данных;
#   * period_pnl / consecutive_losses определены ВСЕГДА;
#   * instrument_exposure = remaining_qty × mark — GROSS (без знака
#     направления; LONG и SHORT формируют положительную валовую
#     экспозицию; взаимозачёт LONG/SHORT запрещён; историческая формула
#     со sign(direction) — SUPERSEDED, H.7.3.5);
#   * instrument_exposure = 0 ТОЛЬКО при подтверждённом FLAT
#     (ZERO_WHEN_CONFIRMED); после RESET — 0;
#   * нет валидного mark → None + причина (MARK_NOT_PROVIDED |
#     MARK_STALE | MARK_EPOCH_MISMATCH); ноль вместо отсутствующей цены
#     ЗАПРЕЩЁН; ExecutionPrice НЕ заменяет ReferencePrice (PD-6/NQ-5);
#   * направление участвует в PnL (DIRECTION_SIGN) и НЕ участвует в
#     знаке экспозиции;
#   * scope суммирования — ОДИН runtime_instance_id; кросс-экземплярное
#     агрегирование НЕ реализуется (PD-10; V-10 отложено).
#
# Только stdlib + принятая база H.2.

from __future__ import annotations

from typing import Iterable, Mapping, Optional, Sequence

from validators.immutability import jsonable_copy

from . import dictionaries as D
from .errors import PositionInputError
from .model import PortfolioView, PositionView, VirtualPosition


def build_position_view(slot_status: str,
                        occurrence: Optional[VirtualPosition], *,
                        last_transition_anchor: Optional[Mapping],
                        stream_epoch: Optional[int]) -> PositionView:
    """PositionView одного слота (DATA_CONTRACTS §7.1). FLAT слот →
    status=FLAT (подтверждённое отсутствие вхождения; position_id=None;
    значения полей вхождения — None, НЕ нули-подмены)."""
    if slot_status == D.FLAT:
        return PositionView(
            position_id=None, direction=None, status=D.FLAT,
            opened_qty=None, remaining_qty=None, avg_entry_price=None,
            accrued_entry_fee=None, fees_paid_total=None,
            realized_pnl=None, opened_event_anchor=None,
            stream_epoch=stream_epoch,
            last_transition_anchor=(
                jsonable_copy(last_transition_anchor)
                if last_transition_anchor is not None else None),
            pnl_unresolved=False, closed_by=None)
    return PositionView(
        position_id=occurrence.position_id,
        direction=occurrence.direction,
        status=occurrence.status,
        opened_qty=occurrence.opened_qty,
        remaining_qty=occurrence.remaining_qty,
        avg_entry_price=occurrence.avg_entry_price,
        accrued_entry_fee=occurrence.accrued_entry_fee,
        fees_paid_total=occurrence.fees_paid_total,
        realized_pnl=occurrence.realized_pnl,
        opened_event_anchor=jsonable_copy(occurrence.opened_event_anchor),
        stream_epoch=occurrence.stream_epoch,
        last_transition_anchor=(
            jsonable_copy(last_transition_anchor)
            if last_transition_anchor is not None else None),
        pnl_unresolved=occurrence.pnl_unresolved,
        closed_by=occurrence.closed_by)


def freshness_snapshot(*, stream_epoch: Optional[int], confirmed,
                       applied, reset_version_anchor: Optional[int],
                       reset_seen: bool) -> Mapping:
    """freshness-маппинг (RISK_GATE_INTEGRATION_CONTRACT §3; PD-20;
    CORRECTION-1: confirmed="OPEN" — эпоха открыта, обычных
    подтверждений ещё нет)."""
    return {
        "stream_epoch": stream_epoch,
        "confirmed_watermark": (
            "OPEN" if confirmed == "OPEN"
            else [int(confirmed[0]), int(confirmed[1])]),
        "applied_watermark": (
            None if applied is None
            else [int(applied[0]), int(applied[1])]),
        "reset_version_anchor": reset_version_anchor,
        "reset_seen": bool(reset_seen),
    }


def evaluate_mark(mark, *, confirmed, reset_version_anchor: Optional[int],
                  stream_epoch: Optional[int]) -> tuple:
    """Детерминированная оценка валидности ReferencePrice (PD-15).
    Правила (документированные; никаких эвристик времени):
      * mark is None → (False, MARK_NOT_PROVIDED);
      * mark.stream_epoch != текущая эпоха экземпляра →
        (False, MARK_EPOCH_MISMATCH);
      * mark.state_version ниже версии подтверждённого watermark'а той
        же эпохи (при confirmed="OPEN" — ниже якоря сброса A: mark
        сформирован ДО сброса) → (False, MARK_STALE);
      * иначе — валидный mark.
    Недоступность/невалидность → None + причина; никогда ноль;
    ExecutionPrice не используется как mark (PD-6)."""
    if mark is None:
        return False, D.MARK_NOT_PROVIDED
    if stream_epoch is not None and mark.stream_epoch != stream_epoch:
        return False, D.MARK_EPOCH_MISMATCH
    if confirmed == "OPEN":
        bound = reset_version_anchor if reset_version_anchor is not None \
            else 0
    else:
        bound = confirmed[1]
    if mark.state_version < bound:
        return False, D.MARK_STALE
    return True, None


def build_portfolio_view(*, runtime_instance_id: str,
                         open_occurrences: Sequence[VirtualPosition],
                         cleared_unresolved_present: bool,
                         confirmed, applied,
                         reset_version_anchor: Optional[int],
                         reset_seen: bool,
                         stream_epoch: Optional[int],
                         period_pnl: float,
                         consecutive_losses: int,
                         mark,
                         exit_fee_amount: float) -> PortfolioView:
    """PortfolioView экземпляра (VP-4; единственный публичный канал
    данных VPM для glue-адаптера RiskContext, PD-16).

    GROSS-экспозиция (PD-10, H.7.3.5):
      instrument_exposure = remaining_qty × mark (≥ 0);
      total_exposure = Σ instrument_exposure по открытым вхождениям
      ЭКЗЕМПЛЯРА (scope = ОДИН rid; взаимозачёт запрещён).
      v1: H.5 dispatch гарантирует один активный слот на rid [ФАКТ];
      при >1 открытых вхождениях instrument_exposure = None (селектор
      инструмента — будущее расширение; причина UNITS_INCOMPATIBLE не
      используется — отдельные причины будут введены отдельным решением
      владельца; документировано в conformance matrix).
    unrealized_pnl (PD-9, ТОЛЬКО диагностика — вне schema Risk Gate):
      (mark − avg_entry_price) × remaining_qty × d − accrued_entry_fee −
      exit_fee_amount (ACCOUNTING_MODEL §5; пример A: (110−100)×10 −2−3
      = +95)."""
    completeness = []
    exposure: Optional[float] = None
    total: Optional[float] = None
    unrealized: Optional[float] = None
    if len(open_occurrences) == 0:
        # Подтверждённый FLAT — истинное нулевое значение
        # (ZERO_WHEN_CONFIRMED; active_positions_count=0 — ИСТИНА, не
        # подмена отсутствующих данных — AI-13).
        exposure = 0.0
        total = 0.0
        completeness.append(D.NO_OPEN_POSITION)
    else:
        occurrence = open_occurrences[0]
        ok, reason = evaluate_mark(
            mark, confirmed=confirmed,
            reset_version_anchor=reset_version_anchor,
            stream_epoch=stream_epoch)
        if not ok:
            exposure = None
            total = None
            completeness.append(reason)
        else:
            exposures = []
            unrealized_values = []
            for item in open_occurrences:
                item_exposure = item.remaining_qty * mark.price
                if item_exposure < 0:
                    raise PositionInputError(
                        "instrument_exposure: GROSS NON-NEGATIVE нарушен "
                        f"({item_exposure!r}) — PD-10/H.7.3.5")
                exposures.append(item_exposure)
                sign = D.DIRECTION_SIGN[item.direction]
                unrealized_values.append(
                    (mark.price - item.avg_entry_price)
                    * item.remaining_qty * sign
                    - item.accrued_entry_fee
                    - exit_fee_amount)
            # GROSS: каждое слагаемое ≥ 0; суммирование БЕЗ взаимозачёта
            total = sum(exposures)
            unrealized = sum(unrealized_values)
            if len(open_occurrences) == 1:
                exposure = exposures[0]
            else:
                exposure = None
    if cleared_unresolved_present:
        completeness.append(D.PNL_UNRESOLVED_PRESENT)
    return PortfolioView(
        runtime_instance_id=runtime_instance_id,
        active_positions_count=len(open_occurrences),
        instrument_positions_count=len(open_occurrences),
        instrument_exposure=exposure,
        total_exposure=total,
        period_pnl=period_pnl,
        consecutive_losses=consecutive_losses,
        unrealized_pnl=unrealized,
        freshness=freshness_snapshot(
            stream_epoch=stream_epoch, confirmed=confirmed, applied=applied,
            reset_version_anchor=reset_version_anchor,
            reset_seen=reset_seen),
        completeness={reason: True for reason in completeness})


__all__ = [
    "build_position_view", "build_portfolio_view", "freshness_snapshot",
    "evaluate_mark",
]
