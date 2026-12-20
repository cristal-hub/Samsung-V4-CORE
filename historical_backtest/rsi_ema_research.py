"""Research-only long-position simulation for RSI/EMA signals.

Independent prototype; NOT integrated with VPM or production strategy registry.
Signals at close, fills at next open. Stops active on entry bar; stop-first
on ambiguous OHLC. ATR fixed at signal close. Trailing and BE updates take
effect on next bar. Prices are RUB per share, quantity is shares.
"""
from datetime import timedelta, timezone
from math import floor
from historical_backtest.rsi_ema_indicators import Indicators, signals

MSK = timezone(timedelta(hours=3))


def position_size(equity, cash, entry, atr, lot, commission=0.0005, slippage=0.0002):
    if min(equity, cash, entry, atr, lot) <= 0 or int(lot) != lot:
        return 0
    # Include estimated round-trip costs in the risk budget.
    per_share = 1.5*atr + 2*entry*(commission+slippage)
    risk_lots = floor(equity*0.005/(per_share*lot))
    cash_lots = floor(cash/(entry*(1+commission+slippage)*lot))
    return max(0, min(risk_lots, cash_lots))*int(lot)


def run(bars, strategy, lot, tick, initial=100000.0):
    """bars: iterable of (aware datetime, open, high, low, close, volume).
    One instrument, one independent cash account. Input timestamps denote
    bar OPEN; decisions use completed bar and execute on following open.
    """
    if strategy not in ("rsi_reversal", "ema_pullback") or tick <= 0 or lot <= 0:
        raise ValueError("invalid strategy or instrument metadata")
    ind = Indicators()
    cash = float(initial)
    position = None
    pending = None
    trades = []
    equity = []
    previous_time = None
    import math
    def rounded(price, up):
        return (math.ceil(price/tick-1e-10) if up else math.floor(price/tick+1e-10))*tick
    def close_position(ref, reason, t):
        nonlocal cash, position
        p = position
        fill = rounded(ref*(1-0.0002), False)
        fee = fill*p["qty"]*0.0005
        cash += fill*p["qty"]-fee
        net = (fill-p["entry"])*p["qty"]-fee-p["fee"]
        trades.append(dict(entry_time=p["time"].isoformat(), exit_time=t.isoformat(),
                           entry=p["entry"], exit=fill, quantity=p["qty"], net=net, reason=reason))
        position = None
    for t,o,h,l,c,v in bars:
        local = t.astimezone(MSK)
        if previous_time is not None and t <= previous_time:
            raise ValueError("unordered bars")
        previous_time = t
        # The 18:40 bar OPEN is the scheduled exit. Missing bars: first
        # subsequent available open; never carry an entry across a date.
        clock = local.strftime("%H:%M")
        if position and (local.date() != position["time"].astimezone(MSK).date() or clock >= "18:40"):
            close_position(o, "SESSION_EXIT", t)
        if pending and pending[0] == "exit" and position:
            close_position(o, "SIGNAL_EXIT", t)
        if pending and pending[0] == "entry" and not position:
            _, atr, signal_day = pending
            if local.date() == signal_day and "10:05" <= clock < "18:40":
                fill = rounded(o*(1+0.0002), True)
                qty = position_size(cash, cash, fill, atr, lot)
                if qty:
                    fee = fill*qty*0.0005
                    cash -= fill*qty+fee
                    position = dict(time=t, entry=fill, qty=qty, fee=fee, atr=atr,
                                    stop=rounded(fill-1.5*atr, False),
                                    target=rounded(fill+2*atr, True), high=fill)
        pending = None
        if position:
            p = position
            if l <= p["stop"]:
                close_position(min(o,p["stop"]), "STOP", t)
            elif h >= p["target"]:
                close_position(max(o,p["target"]), "TAKE_PROFIT", t)
        s = ind.update(t,o,h,l,c,v)
        a,b,exit_signal = signals(s)
        if position:
            p = position
            p["high"] = max(p["high"], h)
            if p["high"] >= p["entry"]+p["atr"]:
                # Approximate round-trip commission on entry notional.
                be = p["entry"]*(1+0.001)
                trail = p["high"]-1.5*p["atr"]
                p["stop"] = max(p["stop"], rounded(be,False), rounded(trail,False))
            if exit_signal:
                pending = ("exit",)
        elif "10:05" <= clock < "18:35" and s["atr"] and (a if strategy=="rsi_reversal" else b):
            pending = ("entry", s["atr"], local.date())
        equity.append((t.isoformat(), cash+(position["qty"]*c if position else 0)))
    # Explicit end-of-data mark, not a fictitious fill.
    return dict(trades=trades, equity=equity, cash=cash, open_position=position)
