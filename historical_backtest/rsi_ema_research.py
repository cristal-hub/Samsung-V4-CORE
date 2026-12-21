"""Research-only long-position simulation for RSI/EMA signals.

Independent prototype; NOT integrated with VPM or production strategy registry.
Signals at close, fills at next open. Stops active on entry bar; stop-first
on ambiguous OHLC. ATR fixed at signal close. Trailing and BE updates take
effect on next bar. Prices are RUB per share, quantity is shares.
"""
from datetime import timedelta, timezone
from math import floor
from collections import Counter
from historical_backtest.rsi_ema_indicators import Indicators, signals

MSK = timezone(timedelta(hours=3))


def session_bar(t):
    """Weekday 5-minute bar opens in [10:00, 23:00), Moscow time."""
    if t.tzinfo is None or t.utcoffset() is None:
        raise ValueError("timezone-aware time required")
    local = t.astimezone(MSK)
    return local.weekday() < 5 and (10, 0) <= (local.hour, local.minute) < (23, 0)


def last_session_bar(t):
    local = t.astimezone(MSK)
    return local.hour == 22 and local.minute == 55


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
    diagnostics = Counter()
    costs = Counter()
    equity = []
    previous_time = None
    bar_index = -1
    import math
    def rounded(price, up):
        return (math.ceil(price/tick-1e-10) if up else math.floor(price/tick+1e-10))*tick
    def close_position(ref, reason, t):
        nonlocal cash, position
        p = position
        if reason == "STOP":
            diagnostics["stop_exit_"+p.get("stop_kind", "INITIAL_SL")] += 1
        fill = rounded(ref*(1-0.0002), False)
        fee = fill*p["qty"]*0.0005
        costs["exit_commission"] += fee
        costs["exit_slippage"] += (ref-fill)*p["qty"]
        cash += fill*p["qty"]-fee
        net = (fill-p["entry"])*p["qty"]-fee-p["fee"]
        # Only completed surviving bars plus the exit reference are known in
        # chronological order. Do not attribute exit-bar extremes to the trade.
        p["high"] = max(p["high"], ref)
        p["low"] = min(p["low"], ref)
        trades.append(dict(entry_time=p["time"].isoformat(), exit_time=t.isoformat(),
                           entry=p["entry"], exit=fill, quantity=p["qty"], net=net, reason=reason,
                           exit_stop_kind=p["stop_kind"] if reason == "STOP" else "",
                           initial_stop=p["initial_stop"], final_stop=p["stop"],
                           be_activated_at=p["be_at"] or "", trailing_activated_at=p["trail_at"] or "",
                           stop_updates=p["updates"], trailing_updates=p["trail_updates"],
                           bars_held=bar_index-p["index"]+1,
                           max_favorable_pct=100*(p["high"]/p["entry"]-1),
                           max_adverse_pct=100*(p["low"]/p["entry"]-1)))
        position = None
    for t,o,h,l,c,v in bars:
        bar_index += 1
        local = t.astimezone(MSK)
        if previous_time is not None and t <= previous_time:
            raise ValueError("unordered bars")
        previous_time = t
        # Ignore out-of-session candles for indicators and execution alike.
        if not session_bar(t):
            diagnostics["bars_outside_session"] += 1
            continue
        clock = local.strftime("%H:%M")
        # If the final bar is missing, flatten at the next session's first
        # available open; never use an out-of-session candle for execution.
        if position and local.date() != position["time"].astimezone(MSK).date():
            close_position(o, "SESSION_EXIT", t)
        if pending and pending[0] == "exit" and position:
            close_position(o, "SIGNAL_EXIT", t)
        if pending and pending[0] == "entry" and not position:
            _, atr, signal_day, _ = pending
            if local.date() == signal_day and t == pending[3]:
                fill = rounded(o*(1+0.0002), True)
                qty = position_size(cash, cash, fill, atr, lot)
                if not qty:
                    diagnostics["entry_rejected_size"] += 1
                if qty:
                    diagnostics["entries"] += 1
                    fee = fill*qty*0.0005
                    costs["entry_commission"] += fee
                    costs["entry_slippage"] += (fill-o)*qty
                    cash -= fill*qty+fee
                    position = dict(time=t, entry=fill, qty=qty, fee=fee, atr=atr,
                                    stop=rounded(fill-1.5*atr, False),
                                    initial_stop=rounded(fill-1.5*atr, False), stop_kind="INITIAL_SL",
                                    target=rounded(fill+2*atr, True), high=fill, low=fill,
                                    index=bar_index, be_at=None, trail_at=None, updates=0, trail_updates=0)
        pending = None
        if position:
            p = position
            if l <= p["stop"]:
                close_position(min(o,p["stop"]), "STOP", t)
            elif h >= p["target"]:
                close_position(max(o,p["target"]), "TAKE_PROFIT", t)
        s = ind.update(t,o,h,l,c,v)
        a,b,exit_signal = signals(s)
        diagnostics["bars"] += 1
        ready = all(s[k] is not None for k in ("rsi","prev_rsi","atr","vwap","avg_volume20"))
        if ready and not last_session_bar(t):
            diagnostics["eligible_time_ready"] += 1
            checks = {"above_vwap": c > s["vwap"], "above_ema20": c > s["ema20"], "volume_above_avg20": v > s["avg_volume20"]}
            if strategy == "rsi_reversal":
                checks["rsi_cross"] = s["prev_rsi"] < 30 and s["rsi"] > 30
            else:
                checks["ema_touch"] = abs(l-s["ema20"]) <= s["ema20"]*0.001
                checks["rsi_range"] = 40 <= s["rsi"] <= 60
                checks["bullish"] = c > o
            for key, passed in checks.items():
                diagnostics["filter_pass_"+key] += int(passed)
            if (a if strategy == "rsi_reversal" else b):
                diagnostics["entry_signals"] += 1
                if position:
                    diagnostics["signals_while_in_position"] += 1
        # Scheduled flatten at the close of the 22:55 bar, after stop/TP
        # checks. The journal timestamp identifies the bar's open.
        if position and last_session_bar(t):
            close_position(c, "SESSION_EXIT", t)
        if position:
            p = position
            p["high"] = max(p["high"], h)
            p["low"] = min(p["low"], l)
            if p["high"] >= p["entry"]+p["atr"]:
                # Minimum sell reference covering both commissions and exit slippage.
                # Entry fill already includes buy slippage.
                commission, slippage = 0.0005, 0.0002
                required_fill = rounded(p["entry"]*(1+commission)/(1-commission), True)
                be = rounded(required_fill/(1-slippage), True)
                trail = p["high"]-1.5*p["atr"]
                new_stop = max(p["stop"], rounded(be,False), rounded(trail,False))
                # Activation is known only at this bar close; new stop applies next bar.
                stamp = (t + timedelta(minutes=5)).isoformat()
                if p["be_at"] is None and new_stop >= rounded(be,False):
                    p["be_at"] = stamp
                    diagnostics["positions_be_activated"] += 1
                if p["trail_at"] is None and rounded(trail,False) > rounded(be,False) and new_stop > p["stop"]:
                    p["trail_at"] = stamp
                    diagnostics["positions_trailing_activated"] += 1
                if new_stop > p["stop"]:
                    diagnostics["stop_updates"] += 1
                    p["updates"] += 1
                    if rounded(trail,False) > rounded(be,False):
                        p["trail_updates"] += 1
                    p["stop_kind"] = "TRAILING" if rounded(trail,False) > rounded(be,False) else "BREAKEVEN"
                p["stop"] = new_stop
            if exit_signal:
                pending = ("exit",)
        elif not last_session_bar(t) and s["atr"] and (a if strategy=="rsi_reversal" else b):
            pending = ("entry", s["atr"], local.date(), t + timedelta(minutes=5))
        equity.append((t.isoformat(), cash+(position["qty"]*c if position else 0)))
    # Explicit end-of-data mark, not a fictitious fill.
    return dict(trades=trades, equity=equity, cash=cash, open_position=position, diagnostics=dict(diagnostics), costs=dict(costs))
