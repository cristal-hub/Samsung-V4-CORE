# historical_backtest/portfolio.py
# ПОРТФЕЛЬНАЯ АРИФМЕТИКА БЭКТЕСТЕРА (ТЗ §7.2): разделение результата
# до расходов / влияния проскальзывания / комиссий / итога; Realized
# Net PnL, Unrealized PnL, Total Equity, экспозиция для Risk Gate.
#
# ПРИНЦИПЫ:
#   * ОДНА согласованная модель расчёта с BacktestCostModel (Decimal);
#     gross PnL — по ценам исполнения (проскальзывание внутри цен),
#     net PnL = gross − комиссии (единственный вычет, без двойного
#     учёта — FeesPolicy VPM создан с явными нулями);
#   * реализованный и нереализованный PnL не смешиваются;
#   * открытая позиция на последней свече НЕ закрывается фиктивно —
#     отражается как нереализованная (MARK_TO_MARKET) либо закрывается
#     явной политикой CLOSE_AT_LAST_CLOSE (решение runner);
#   * экспозиция — GROSS (qty × mark) по прецеденту VPM PD-10;
#   * consecutive_losses — по NET-результату закрытых сделок
#     (win: > 0; loss: < 0; breakeven: без изменения — прецедент
#     StreakRules VPM).
#
# БЕЗОПАСНОСТЬ: только stdlib; детерминировано; никакой торговли.

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Mapping, Optional

from historical_backtest.config import BacktestConfig
from historical_backtest.cost_model import BacktestCostModel, money, to_decimal


@dataclass(frozen=True)
class OpenPositionRecord:
    """Открытая виртуальная позиция в портфеле (зеркало VPM-состояния
    для портфельной арифметики; источник истины — VPM)."""

    instrument_id: str
    direction: str
    quantity: Decimal
    entry_price: Decimal
    entry_commission: Decimal
    entry_slippage: Decimal
    entry_event_time: str

    def as_dict(self) -> Mapping:
        return {
            "instrument_id": self.instrument_id,
            "direction": self.direction,
            "quantity": str(self.quantity),
            "entry_price": str(self.entry_price),
            "entry_commission": str(self.entry_commission),
            "entry_slippage": str(self.entry_slippage),
            "entry_event_time": self.entry_event_time,
        }


@dataclass(frozen=True)
class EquityPoint:
    """Точка кривой капитала на обработанном событии."""

    event_time: str
    instrument_id: str
    event_kind: str
    realized_net: Decimal
    unrealized: Decimal
    equity: Decimal
    gross_exposure: Decimal
    open_positions: int

    def as_dict(self) -> Mapping:
        return {
            "event_time": self.event_time,
            "instrument_id": self.instrument_id,
            "event_kind": self.event_kind,
            "realized_net": str(self.realized_net),
            "unrealized": str(self.unrealized),
            "equity": str(self.equity),
            "gross_exposure": str(self.gross_exposure),
            "open_positions": self.open_positions,
        }


class BacktestPortfolio:
    """Капитал/экспозиция/серии убытков бэктестера (Decimal)."""

    def __init__(self, config: BacktestConfig,
                 cost_model: BacktestCostModel) -> None:
        self._config = config
        self._cost_model = cost_model
        self._initial_capital = to_decimal(config.initial_capital)
        self._realized_gross = Decimal("0")
        self._realized_net = Decimal("0")
        self._commissions_total = Decimal("0")
        self._slippage_total = Decimal("0")
        self._turnover = Decimal("0")
        self._marks: "dict[str, Decimal]" = {}
        self._open: "dict[str, OpenPositionRecord]" = {}
        self._consecutive_losses = 0
        self._equity_curve: "list[EquityPoint]" = []
        self._closed_trades = 0
        self._wins = 0
        self._losses = 0

    # --- события позиций -----------------------------------------------------

    def on_entry(self, *, instrument_id: str, direction: str,
                 entry_price, quantity, entry_commission,
                 entry_slippage, entry_event_time: str) \
            -> OpenPositionRecord:
        if instrument_id in self._open:
            raise RuntimeError(
                f"portfolio: повторное открытие {instrument_id!r} без "
                "закрытия (одно открытое вхождение на инструмент)")
        record = OpenPositionRecord(
            instrument_id=instrument_id,
            direction=direction,
            quantity=to_decimal(quantity),
            entry_price=to_decimal(entry_price),
            entry_commission=to_decimal(entry_commission),
            entry_slippage=to_decimal(entry_slippage),
            entry_event_time=entry_event_time,
        )
        self._open[instrument_id] = record
        self._commissions_total += record.entry_commission
        self._slippage_total += record.entry_slippage
        self._turnover += record.entry_price * record.quantity
        return record

    def on_exit(self, *, instrument_id: str, exit_price,
                exit_commission, exit_slippage,
                gross_pnl) -> Decimal:
        record = self._open.pop(instrument_id, None)
        if record is None:
            raise RuntimeError(
                f"portfolio: закрытие без открытой позиции "
                f"{instrument_id!r}")
        exit_price_d = to_decimal(exit_price)
        exit_commission_d = to_decimal(exit_commission)
        exit_slippage_d = to_decimal(exit_slippage)
        gross = to_decimal(gross_pnl)
        net = gross - record.entry_commission - exit_commission_d
        self._realized_gross += gross
        self._realized_net += net
        self._commissions_total += exit_commission_d
        self._slippage_total += exit_slippage_d
        self._turnover += exit_price_d * record.quantity
        self._closed_trades += 1
        if net > 0:
            self._wins += 1
            self._consecutive_losses = 0
        elif net < 0:
            self._losses += 1
            self._consecutive_losses += 1
        return net

    # --- отметки и капитал -----------------------------------------------------

    def update_mark(self, instrument_id: str, close) -> None:
        self._marks[instrument_id] = to_decimal(close)

    def mark(self, instrument_id: str) -> Optional[Decimal]:
        return self._marks.get(instrument_id)

    def open_position(self, instrument_id: str) \
            -> Optional[OpenPositionRecord]:
        return self._open.get(instrument_id)

    @property
    def open_positions_count(self) -> int:
        return len(self._open)

    def unrealized(self, instrument_id: str) -> Optional[Decimal]:
        """Нереализованный PnL открытой позиции (НЕТТО-база):
        (mark − entry) × qty × sign − entry_commission (комиссия входа
        уже уплачена и потому входит в нереализованный результат;
        комиссия выхода ещё не известна и начисляется при закрытии).
        Непрерывность капитала: после закрытия unrealized → 0, а
        realized_net получает ровно те же компоненты."""
        record = self._open.get(instrument_id)
        mark = self._marks.get(instrument_id)
        if record is None or mark is None:
            return None
        sign = Decimal(1) if record.direction == "LONG" else Decimal(-1)
        return (mark - record.entry_price) * record.quantity * sign \
            - record.entry_commission

    def unrealized_total(self) -> Decimal:
        missing_marks = sorted(set(self._open) - set(self._marks))
        if missing_marks:
            raise RuntimeError(
                "portfolio: cannot calculate unrealized PnL; "
                f"missing close marks for {missing_marks!r}")
        total = Decimal("0")
        for instrument_id in self._open:
            value = self.unrealized(instrument_id)
            if value is None:
                raise RuntimeError(
                    "portfolio: open position has no usable mark for "
                    f"{instrument_id!r}")
            total += value
        return total

    @property
    def realized_gross(self) -> Decimal:
        return self._realized_gross

    @property
    def realized_net(self) -> Decimal:
        return self._realized_net

    @property
    def commissions_total(self) -> Decimal:
        return self._commissions_total

    @property
    def slippage_total(self) -> Decimal:
        return self._slippage_total

    @property
    def turnover(self) -> Decimal:
        return self._turnover

    @property
    def consecutive_losses(self) -> int:
        return self._consecutive_losses

    @property
    def closed_trades(self) -> int:
        return self._closed_trades

    @property
    def wins(self) -> int:
        return self._wins

    @property
    def losses(self) -> int:
        return self._losses

    @property
    def equity_curve(self) -> "tuple[EquityPoint, ...]":
        return tuple(self._equity_curve)

    def equity(self) -> Decimal:
        """Total Equity = начальный капитал + realized net +
        unrealized (не смешиваются: unrealized только открытых позиций)."""
        return self._initial_capital + self._realized_net \
            + self.unrealized_total()

    def instrument_exposure_float(self, instrument_id: str) \
            -> Optional[float]:
        """GROSS экспозиция инструмента (qty × mark) для RiskContext;
        mark отсутствует → None (отсутствие данных ≠ ноль)."""
        record = self._open.get(instrument_id)
        mark = self._marks.get(instrument_id)
        if record is None:
            return 0.0
        if mark is None:
            return None
        return float(record.quantity * mark)

    def pro_forma_exposure_float(self, instrument_id: str,
                                 quantity) -> Optional[float]:
        """Проформа экспозиции для ЗАЯВКИ на вход (текущая gross +
        qty × mark заявляемого вхождения); mark отсутствует → None."""
        mark = self._marks.get(instrument_id)
        if mark is None:
            return None
        current = self.instrument_exposure_float(instrument_id)
        if current is None:
            return None
        pending = float(to_decimal(quantity) * mark)
        return float(to_decimal(str(current)) + to_decimal(str(pending)))

    def total_exposure_float(self, instrument_id: Optional[str] = None,
                             quantity=None) -> Optional[float]:
        """TOTAL gross экспозиция портфеля; для заявки на вход —
        проформа (текущая + заявляемое вхождение)."""
        total = Decimal("0")
        known = False
        for item_id in set(self._open) | set(self._marks):
            record = self._open.get(item_id)
            mark = self._marks.get(item_id)
            if record is None:
                continue
            if mark is None:
                return None
            total += record.quantity * mark
            known = True
        if instrument_id is not None and quantity is not None \
                and instrument_id not in self._open:
            mark = self._marks.get(instrument_id)
            if mark is None:
                return None
            total += to_decimal(quantity) * mark
            known = True
        return float(total) if known else 0.0

    def record_equity_point(self, *, event_time: str,
                            instrument_id: str, event_kind: str) \
            -> EquityPoint:
        unrealized = self.unrealized_total()
        exposure = Decimal("0")
        known = False
        for item_id, record in self._open.items():
            mark = self._marks.get(item_id)
            if mark is None:
                continue
            exposure += record.quantity * mark
            known = True
        if not known:
            exposure = Decimal("0")
        point = EquityPoint(
            event_time=event_time,
            instrument_id=instrument_id,
            event_kind=event_kind,
            realized_net=self._realized_net,
            unrealized=unrealized,
            equity=self._initial_capital + self._realized_net + unrealized,
            gross_exposure=exposure,
            open_positions=len(self._open),
        )
        self._equity_curve.append(point)
        return point

    def summary(self) -> Mapping:
        return {
            "initial_capital": str(money(self._initial_capital)),
            "realized_gross": str(money(self._realized_gross)),
            "realized_net": str(money(self._realized_net)),
            "unrealized": str(money(self.unrealized_total())),
            "equity": str(money(self.equity())),
            "commissions_total": str(money(self._commissions_total)),
            "slippage_total": str(money(self._slippage_total)),
            "turnover": str(money(self._turnover)),
            "consecutive_losses": self._consecutive_losses,
            "closed_trades": self._closed_trades,
            "wins": self._wins,
            "losses": self._losses,
            "open_positions": {
                item_id: record.as_dict()
                for item_id, record in sorted(self._open.items())
            },
        }


__all__ = [
    "OpenPositionRecord",
    "EquityPoint",
    "BacktestPortfolio",
]
