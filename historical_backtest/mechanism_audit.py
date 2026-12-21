"""Offline audit of RSI/EMA research journals; no broker or order access.

Checks recorded trades against source bars and closed-bar signals. This is
not an intrabar tick replay: OHLC cannot establish the true intrabar path.
"""
import argparse
import csv
import json
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from historical_backtest.rsi_ema_batch import read_bars
from historical_backtest.rsi_ema_indicators import Indicators, signals
from historical_backtest.rsi_ema_research import session_bar, last_session_bar

MSK = timezone(timedelta(hours=3))


def stamp(s):
    t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return t.replace(tzinfo=MSK) if t.tzinfo is None else t


def audit(bars, trades, strategy, tick=None):
    if strategy not in ("rsi_reversal", "ema_pullback"):
        raise ValueError("unknown strategy")
    # Match the research engine: excluded candles do not affect indicators.
    bars = [b for b in bars if session_bar(b[0])]
    ind = Indicators()
    snapshots = []
    for bar in bars:
        snapshots.append(ind.update(*bar))
    index = {b[0]: i for i, b in enumerate(bars)}
    issues = []
    counts = Counter()
    details = []
    def check(ok, code, n):
        counts["checks"] += 1
        if not ok:
            counts[code] += 1
            issues.append({"trade": n, "check": code})
    def rounded(x, up):
        import math
        return (math.ceil(x/tick-1e-10) if up else math.floor(x/tick+1e-10))*tick
    def near(a, b):
        return abs(a-b) <= max(1e-7, abs(b)*1e-9)
    previous_exit = None
    for n, tr in enumerate(trades, 1):
        try:
            et, xt = stamp(tr["entry_time"]), stamp(tr["exit_time"])
            i, j = index[et], index[xt]
            entry, exit_, qty, net = (float(tr[k]) for k in ("entry","exit","quantity","net"))
            check(i > 0 and j >= i, "time_order", n)
            check(previous_exit is None or et >= previous_exit, "overlap", n)
            previous_exit = xt
            if i == 0 or j < i:
                continue
            sig = signals(snapshots[i-1])
            check(sig[0 if strategy == "rsi_reversal" else 1], "entry_signal", n)
            check(bars[i-1][0].astimezone(MSK).date() == et.astimezone(MSK).date(), "entry_day", n)
            check(session_bar(et) and et.astimezone(MSK).weekday() < 5, "entry_time_window", n)
            check(bars[i-1][0] + timedelta(minutes=5) == et, "next_bar", n)
            check(qty > 0 and qty.is_integer(), "quantity", n)
            atr = snapshots[i-1]["atr"]
            stop = float(tr["initial_stop"])
            if tick:
                check(near(entry, rounded(bars[i][1]*1.0002, True)), "entry_fill", n)
                check(near(stop, rounded(entry-1.5*atr, False)), "initial_stop", n)
                target = rounded(entry+2*atr, True)
            else:
                counts["tick_checks_skipped"] += 1
                target = entry+2*atr
            high = entry
            kind = "INITIAL_SL"
            expected = None
            for k in range(i, j+1):
                t,o,h,l,c,v = bars[k]
                local = t.astimezone(MSK)
                if local.date() != et.astimezone(MSK).date():
                    expected = ("SESSION_EXIT", o, k)
                elif k > i and signals(snapshots[k-1])[2]:
                    expected = ("SIGNAL_EXIT", o, k)
                elif l <= stop:
                    expected = ("STOP", min(o,stop), k)
                elif tick and h >= target:
                    expected = ("TAKE_PROFIT", max(o,target), k)
                elif last_session_bar(t):
                    expected = ("SESSION_EXIT", c, k)
                if expected:
                    break
                high = max(high,h)
                if tick and high >= entry+atr:
                    be = rounded(entry*1.001, False)
                    trail = rounded(high-1.5*atr, False)
                    new = max(stop,be,trail)
                    if new > stop:
                        kind = "TRAILING" if trail > be else "BREAKEVEN"
                    stop = new
            if tick:
                check(expected is not None, "missing_expected_exit", n)
                if expected:
                    reason, ref, k = expected
                    check(k == j and reason == tr["reason"], "exit_reason_or_bar", n)
                    check(near(exit_, rounded(ref*0.9998, False)), "exit_fill", n)
                    if reason == "STOP":
                        check(kind == tr.get("exit_stop_kind"), "stop_kind", n)
                check(near(stop, float(tr["final_stop"])), "final_stop", n)
            # P&L includes commission; slippage is already in fill prices.
            expected_net = (exit_-entry)*qty - (entry+exit_)*qty*0.0005
            check(near(net, expected_net), "net_pnl", n)
            counts["trades"] += 1
            if et.astimezone(MSK).weekday() >= 5:
                counts["weekend_entries"] += 1
            if len(details) < 20:
                details.append({"trade": n, "entry": et.isoformat(), "exit": xt.isoformat(),
                                "reason": tr["reason"], "net": net})
        except (KeyError, ValueError, TypeError, IndexError) as e:
            issues.append({"trade": n, "check": "invalid_record", "error": str(e)})
    return {"counts": dict(counts), "issue_count": len(issues), "issues": issues[:100],
            "sample": details}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-dir", type=Path, required=True)
    p.add_argument("--reports", type=Path, required=True)
    p.add_argument("--instruments", type=Path, help="JSON: ticker -> {file, tick, lot}; optional")
    p.add_argument("--out", type=Path, default=Path("mechanism_audit.json"))
    args = p.parse_args()
    meta = json.loads(args.instruments.read_text(encoding="utf-8-sig")) if args.instruments else {}
    result = {}
    for folder in sorted(args.reports.glob("*/*/trades.csv")):
        ticker, strategy = folder.parent.parent.name, folder.parent.name
        m = meta.get(ticker, {})
        path = args.data_dir / m.get("file", ticker+"_5m.csv")
        if not path.exists():
            raise FileNotFoundError(path)
        bars = list(read_bars(path))
        with folder.open(encoding="utf-8-sig", newline="") as f:
            trades = list(csv.DictReader(f))
        tick = float(m["tick"]) if "tick" in m else None
        if tick is not None and tick <= 0:
            raise ValueError("tick must be positive")
        report = audit(bars, trades, strategy, tick)
        result[ticker+"/"+strategy] = report
        print(ticker, strategy, "trades", len(trades), "issues", report["issue_count"],
              "exact_tick_checks", tick is not None)
    if not result:
        raise ValueError("No ticker/strategy/trades.csv found")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Saved", args.out.resolve())


if __name__ == "__main__":
    main()
