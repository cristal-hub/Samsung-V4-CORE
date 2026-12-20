from datetime import datetime, timedelta, timezone
import historical_backtest.rsi_ema_research as research


def simulate(monkeypatch, candles):
    class Stub:
        def __init__(self):
            self.n = 0

        def update(self, t, o, h, l, c, v):
            self.n += 1
            return dict(n=self.n, atr=1.0, rsi=50, prev_rsi=50,
                        vwap=99, ema20=99, avg_volume20=5)

    monkeypatch.setattr(research, "Indicators", Stub)
    monkeypatch.setattr(research, "signals", lambda s: (s["n"] == 1, False, False))
    start = datetime(2025, 1, 2, 7, 5, tzinfo=timezone.utc)
    bars = [(start + timedelta(minutes=5*i), *c, 10) for i, c in enumerate(candles)]
    return research.run(bars, "rsi_reversal", 1, 0.01)


def test_initial_stop_no_activation(monkeypatch):
    r = simulate(monkeypatch, [(100,100,100,100), (100,100.1,98,99)])
    t = r["trades"][0]
    assert t["exit_stop_kind"] == "INITIAL_SL"
    assert t["be_activated_at"] == t["trailing_activated_at"] == ""
    assert t["bars_held"] == 1


def test_be_then_trailing_stop(monkeypatch):
    r = simulate(monkeypatch, [(100,100,100,100), (100,101.2,99.5,101),
                               (101,101.8,100.5,101.5), (101,101.1,100.2,100.4)])
    t = r["trades"][0]
    assert t["exit_stop_kind"] == "TRAILING"
    assert t["be_activated_at"] and t["trailing_activated_at"]
    assert t["be_activated_at"] < t["trailing_activated_at"]
    assert t["trailing_updates"] >= 1
    assert t["bars_held"] == 3
    assert r["diagnostics"]["stop_exit_TRAILING"] == 1


def test_breakeven_exit(monkeypatch):
    r = simulate(monkeypatch, [(100,100,100,100), (100,101.2,99.5,101),
                               (101,101.1,100,100.1)])
    t = r["trades"][0]
    assert t["exit_stop_kind"] == "BREAKEVEN"
    assert t["be_activated_at"] and not t["trailing_activated_at"]
    assert r["diagnostics"]["stop_exit_BREAKEVEN"] == 1
