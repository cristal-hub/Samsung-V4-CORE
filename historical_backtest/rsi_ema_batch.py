"""Batch research backtest, isolated from the main VPM. No broker access."""
import argparse
import csv
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
from statistics import mean
from historical_backtest.rsi_ema_research import run

def read_bars(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        time_key = "timestamp" if "timestamp" in (reader.fieldnames or []) else "time"
        required = {time_key, "open", "high", "low", "close", "volume"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"{path}: missing columns {required-set(reader.fieldnames or [])}")
        for row in reader:
            if row.get("is_complete", "true").strip().lower() not in ("true", "1"):
                continue
            t = datetime.fromisoformat(row[time_key].replace("Z", "+00:00"))
            if t.utcoffset() is None:
                t = t.replace(tzinfo=timezone(timedelta(hours=3)))  # naive timestamps assumed Moscow time
            yield (t, *(float(row[k]) for k in ("open", "high", "low", "close", "volume")))

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-dir", type=Path, required=True)
    p.add_argument("--instruments", type=Path, default=Path("configs/backtest/rsi_ema_instruments.json"))
    p.add_argument("--out-dir", type=Path, default=Path("reports/rsi_ema_batch"))
    p.add_argument("--capital", type=float, default=100000)
    p.add_argument("--min-span-days", type=int, default=700, help="Minimum calendar span per instrument; default rejects short samples")
    args = p.parse_args()
    if args.min_span_days < 0:
        p.error("min-span-days must be non-negative")
    if args.capital <= 0:
        p.error("capital must be positive")
    instruments = json.loads(args.instruments.read_text(encoding="utf-8"))
    datasets = {}
    for ticker, meta in instruments.items():
        path = args.data_dir / meta["file"]
        bars = list(read_bars(path))
        if not bars:
            raise ValueError(f"empty dataset: {path}")
        times = [bar[0] for bar in bars]
        if any(b <= a for a, b in zip(times, times[1:])):
            raise ValueError(f"{ticker}: timestamps must be strictly increasing: {path}")
        span = (times[-1] - times[0]).total_seconds() / 86400
        print(f"DATA {ticker}: {path.resolve()} | {len(bars)} bars | {times[0].isoformat()} .. {times[-1].isoformat()} | {span:.1f} days")
        if span < args.min_span_days:
            raise ValueError(f"{ticker}: history too short ({span:.1f} days, required {args.min_span_days}); select full historical CSV directory with --data-dir. No backtest started.")
        datasets[ticker] = bars
    args.out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for ticker, bars in datasets.items():
        meta = instruments[ticker]
        for strategy in ("rsi_reversal", "ema_pullback"):
            result = run(bars, strategy, meta["lot"], meta["tick"], args.capital)
            folder = args.out_dir / ticker / strategy
            folder.mkdir(parents=True, exist_ok=True)
            trades = result["trades"]
            fields = ["entry_time", "exit_time", "entry", "exit", "quantity", "net", "reason",
                      "exit_stop_kind", "initial_stop", "final_stop", "be_activated_at",
                      "trailing_activated_at", "stop_updates", "trailing_updates",
                      "bars_held", "max_favorable_pct", "max_adverse_pct"]
            with (folder / "trades.csv").open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=fields)
                w.writeheader()
                w.writerows(trades)
            with (folder / "equity.csv").open("w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["time", "equity"])
                w.writerows(result["equity"])
            peak = args.capital
            dd = 0.0
            for _, value in result["equity"]:
                peak = max(peak, value)
                dd = max(dd, (peak-value)/peak*100)
            wins = sum(t["net"] for t in trades if t["net"] > 0)
            losses = -sum(t["net"] for t in trades if t["net"] < 0)
            final = result["equity"][-1][1]
            summary = dict(ticker=ticker, strategy=strategy, bars=len(bars),
                first=bars[0][0].isoformat(), last=bars[-1][0].isoformat(),
                initial=args.capital, final_equity=final, net_equity=final-args.capital,
                closed_trades=len(trades), win_rate_pct=100*sum(t["net"]>0 for t in trades)/len(trades) if trades else None,
                profit_factor=wins/losses if losses else None, max_drawdown_pct=dd,
                open_position=result["open_position"] is not None)
            diagnostics = result["diagnostics"]
            costs = result["costs"]
            positive = [t["net"] for t in trades if t["net"] > 0]
            negative = [t["net"] for t in trades if t["net"] < 0]
            # Closed-position counts are distinct from activation counters,
            # which may also include a position still open at end of data.
            lifecycle = {
                "closed_with_be": sum(bool(t["be_activated_at"]) for t in trades),
                "closed_with_trailing": sum(bool(t["trailing_activated_at"]) for t in trades),
                "initial_sl_exits": sum(t["exit_stop_kind"] == "INITIAL_SL" for t in trades),
                "breakeven_exits": sum(t["exit_stop_kind"] == "BREAKEVEN" for t in trades),
                "trailing_exits": sum(t["exit_stop_kind"] == "TRAILING" for t in trades),
                "initial_sl_without_be": sum(t["exit_stop_kind"] == "INITIAL_SL" and not t["be_activated_at"] for t in trades),
                "initial_sl_entry_bar": sum(t["exit_stop_kind"] == "INITIAL_SL" and t["bars_held"] == 1 for t in trades),
                "mean_bars_held": mean(t["bars_held"] for t in trades) if trades else None,
                "mean_max_favorable_pct": mean(t["max_favorable_pct"] for t in trades) if trades else None,
                "mean_max_adverse_pct": mean(t["max_adverse_pct"] for t in trades) if trades else None,
            }
            summary["lifecycle"] = lifecycle
            summary["diagnostics"] = diagnostics
            summary["costs_rub"] = {k: round(v, 6) for k, v in costs.items()}
            summary["average_win_rub"] = mean(positive) if positive else None
            summary["average_loss_rub"] = mean(negative) if negative else None
            summary["exit_reasons"] = {reason: sum(t["reason"] == reason for t in trades)
                for reason in sorted({t["reason"] for t in trades})}
            (folder/"diagnostics.json").write_text(json.dumps({
                "ticker": ticker, "strategy": strategy,
                "counts": diagnostics, "lifecycle": lifecycle, "costs_rub": summary["costs_rub"],
                "average_win_rub": summary["average_win_rub"],
                "average_loss_rub": summary["average_loss_rub"],
                "exit_reasons": summary["exit_reasons"],
                "open_position": summary["open_position"]
            }, indent=2), encoding="utf-8")
            (folder/"summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
            results.append(summary)
            print(ticker, strategy, "trades", len(trades), "net", round(final-args.capital, 2), "DD%", round(dd, 2))
    (args.out_dir/"summary.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("Reports:", args.out_dir.resolve())

if __name__ == "__main__":
    main()
