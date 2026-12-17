# historical_backtest/cost_model.py
# ТОРГОВЫЕ РАСХОДЫ (ТЗ §9/§12.4): прозрачная модель BacktestCostModel.
#
# ПРИНЦИПЫ (ТЗ §9.4):
#   * комиссия рассчитывается от ФАКТИЧЕСКОГО оборота (notional) каждой
#     операции отдельно для входа и выхода:
#       commission = execution_notional * commission_rate / 100;
#   * проскальзывание — влияние на ЦЕНУ ИСПОЛНЕНИЯ (в неблагоприятную
#     сторону), фактическая цена хранится отдельно от reference price;
#   * VPM (FeesPolicy PER_TRANSITION_AMOUNT) создаётся с ЯВНЫМИ нулями
#     — процентные комиссии НЕ подменяются фиктивной константой и НЕ
#     учитываются дважды: VPM realized_pnl == gross PnL (по ценам
#     исполнения, проскальзывание уже внутри цен), комиссии добавляются
#     моделью только в net PnL отчёта/журнала;
#   * в отчёте отдельно показываются gross PnL, slippage impact,
#     commissions и net PnL.
#
# ТОЧНОСТЬ (ТЗ §12.4): денежная арифметика на Decimal (исключает
# накопление ошибок float); ставки из конфигурации; цены округляются
# ТОЛЬКО к явно заданной точности инструмента (price_precision +
# ROUND_HALF_UP; None => без округления, исходные OHLC не изменяются).
#
# БЕЗОПАСНОСТЬ: только stdlib.

from __future__ import annotations

import decimal
from dataclasses import dataclass
from decimal import Decimal
from typing import Mapping, Optional

from historical_backtest.config import CostsConfig, InstrumentConfig

ROUNDING_MODE = "ROUND_HALF_UP"


def to_decimal(value) -> Decimal:
    """Точное преобразование цены/количества в Decimal (через str —
    без двоичных артефактов float)."""
    if isinstance(value, Decimal):
        return value
    if isinstance(value, int) and not isinstance(value, bool):
        return Decimal(value)
    return Decimal(str(value))


def round_price(value, precision: Optional[int]) -> Decimal:
    """Округление цены по ЯВНО заданной точности инструмента
    (ROUND_HALF_UP); precision=None => без округления (исходное
    значение)."""
    price = to_decimal(value)
    if precision is None:
        return price
    quantum = Decimal(1).scaleb(-int(precision))
    return price.quantize(quantum, rounding=decimal.ROUND_HALF_UP)


def money(value) -> Decimal:
    """Денежная величина для отчёта: копейки (2 знака, ROUND_HALF_UP)."""
    return to_decimal(value).quantize(Decimal("0.01"),
                                      rounding=decimal.ROUND_HALF_UP)


@dataclass(frozen=True)
class SideCosts:
    """Расходы одной стороны операции (вход или выход)."""

    reference_price: Decimal
    execution_price: Decimal
    quantity: Decimal
    execution_notional: Decimal
    commission: Decimal
    slippage_impact: Decimal

    def as_dict(self) -> Mapping:
        return {
            "reference_price": str(self.reference_price),
            "execution_price": str(self.execution_price),
            "quantity": str(self.quantity),
            "execution_notional": str(self.execution_notional),
            "commission": str(self.commission),
            "slippage_impact": str(self.slippage_impact),
        }


class BacktestCostModel:
    """Расчёт комиссии и проскальзывания по фактическому обороту.

    Формулы (ТЗ §9):
      notional   = execution_price * quantity
      commission = notional * commission_rate / 100
      slippage:  покупка — цена ИСПОЛНЕНИЯ хуже reference (выше):
                   exec = ref * (1 + slippage_buy_pct / 100)
                 продажа — цена ИСПОЛНЕНИЯ хуже reference (ниже):
                   exec = ref * (1 - slippage_sell_pct / 100)
                 для SHORT симметрично в неблагоприятную сторону
                 (покупка для закрытия SHORT ухудшается вверх,
                 продажа для открытия SHORT ухудшается вниз);
      slippage_impact = |exec - ref| * quantity (расход в валюте).
    """

    def __init__(self, costs: CostsConfig) -> None:
        self._commission_buy = to_decimal(costs.commission_buy_pct)
        self._commission_sell = to_decimal(costs.commission_sell_pct)
        self._slippage_buy = to_decimal(costs.slippage_buy_pct)
        self._slippage_sell = to_decimal(costs.slippage_sell_pct)

    # --- цена исполнения -------------------------------------------------

    def execution_price(self, *, reference_price, side: str,
                        instrument: InstrumentConfig) -> Decimal:
        """Цена исполнения с проскальзыванием в неблагоприятную сторону,
        округлённая по явной точности инструмента.

        side: "BUY" (покупка) | "SELL" (продажа) — направление
        операции, а не позиции (для SHORT-входа side=SELL и т.д.).
        """
        ref = to_decimal(reference_price)
        if side == "BUY":
            raw = ref * (Decimal(1) + self._slippage_buy / Decimal(100))
        elif side == "SELL":
            raw = ref * (Decimal(1) - self._slippage_sell / Decimal(100))
        else:
            raise ValueError(
                f"cost model: неизвестная сторона {side!r} (BUY|SELL)")
        return round_price(raw, instrument.price_precision)

    # --- расходы стороны ---------------------------------------------------

    def side_costs(self, *, reference_price, execution_price,
                   quantity, side: str) -> SideCosts:
        """Комиссия от фактического оборота стороны + величина
        проскальзывания."""
        ref = to_decimal(reference_price)
        exec_price = to_decimal(execution_price)
        qty = to_decimal(quantity)
        notional = exec_price * qty
        rate = self._commission_buy if side == "BUY" \
            else self._commission_sell
        commission = notional * rate / Decimal(100)
        slippage_impact = abs(exec_price - ref) * qty
        return SideCosts(
            reference_price=ref,
            execution_price=exec_price,
            quantity=qty,
            execution_notional=notional,
            commission=commission,
            slippage_impact=slippage_impact,
        )

    # --- итоговая арифметика сделки ----------------------------------------

    @staticmethod
    def gross_pnl(*, entry_price, exit_price, quantity,
                  direction: str) -> Decimal:
        """Gross PnL по ценам ИСПОЛНЕНИЯ (проскальзывание внутри цен;
        комиссий НЕТ — они не входят в gross, исключён двойной учёт)."""
        entry = to_decimal(entry_price)
        exit_price_d = to_decimal(exit_price)
        qty = to_decimal(quantity)
        sign = Decimal(1) if direction == "LONG" else Decimal(-1)
        return (exit_price_d - entry) * qty * sign

    @staticmethod
    def net_pnl(*, gross: Decimal, entry_commission: Decimal,
                exit_commission: Decimal) -> Decimal:
        """Net PnL = gross − комиссии (единственный вычет комиссий)."""
        return gross - entry_commission - exit_commission


__all__ = [
    "BacktestCostModel",
    "SideCosts",
    "to_decimal",
    "round_price",
    "money",
    "ROUNDING_MODE",
]
