"""Compare two existing RSI/EMA batch report directories. Read-only."""
import argparse
import json
from pathlib import Path

def load(folder):
    rows = json.loads((folder / "summary.json").read_text(encoding="utf-8-sig"))
    result = {}
    for row in rows:
        key = (row["ticker"], row["strategy"])
        if key in result:
            raise ValueError(f"Duplicate {key} in {folder}")
        result[key] = row
    if not result:
        raise ValueError(f"Empty report: {folder}")
    return result

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--before", type=Path, required=True)
    p.add_argument("--after", type=Path, required=True)
    args = p.parse_args()
    if args.before.resolve() == args.after.resolve():
        p.error("before and after must differ")
    a, b = load(args.before), load(args.after)
    if a.keys() != b.keys():
        raise ValueError("Different ticker/strategy sets; comparison stopped")
    for key in sorted(a):
        x, y = a[key], b[key]
        for field in ("bars", "first", "last", "initial"):
            if x[field] != y[field]:
                raise ValueError(f"{key}: different {field}; comparison stopped")
    print("Same report keys, bar counts, date bounds and initial capital.")
    print("This does not prove identical candle contents or instrument metadata.")
    for key in sorted(a):
        x, y = a[key], b[key]
        print("\n" + " / ".join(key))
        for field in ("net_equity", "max_drawdown_pct", "closed_trades", "win_rate_pct", "profit_factor", "open_position"):
            u, v = x.get(field), y.get(field)
            delta = f"  delta={v-u:+.4f}" if type(u) in (int,float) and type(v) in (int,float) else ""
            print(f"  {field}: {u} -> {v}{delta}")
        for section in ("lifecycle", "costs_rub", "exit_reasons"):
            u, v = x.get(section, {}), y.get(section, {})
            print("  " + section + ":")
            for field in sorted(set(u) | set(v)):
                print(f"    {field}: {u.get(field, 'n/a')} -> {v.get(field, 'n/a')}")

if __name__ == "__main__":
    main()
