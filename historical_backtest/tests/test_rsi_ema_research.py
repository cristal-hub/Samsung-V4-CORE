from historical_backtest.rsi_ema_research import position_size, run
from datetime import datetime, timedelta, timezone


def test_risk_size():
    q = position_size(100000, 100000, 100, 2, 10)
    assert q % 10 == 0 and q > 0
    assert q * (3 + 2*100*0.0007) <= 500
    assert position_size(100, 100, 100, 2, 10) == 0
    assert position_size(100000, 100, 100, 2, 10) == 0


def test_empty():
    assert run([], "rsi_reversal", 10, 0.01)["trades"] == []


def test_invalid_strategy():
    import pytest
    with pytest.raises(ValueError):
        run([], "unknown", 10, 0.01)


def test_no_trade_flat():
    t = datetime(2025, 1, 2, 7, tzinfo=timezone.utc)
    bars = [(t+timedelta(minutes=5*n), 100, 100, 100, 100, 10) for n in range(50)]
    r = run(bars, "ema_pullback", 10, 0.01)
    assert r["trades"] == [] and r["cash"] == 100000


def test_diagnostics_flat():
    t = datetime(2025, 1, 2, 7, tzinfo=timezone.utc)
    bars = [(t+timedelta(minutes=5*n), 100, 100, 100, 100, 10) for n in range(50)]
    r = run(bars, "ema_pullback", 10, 0.01)
    assert r["diagnostics"]["bars"] == 50
    assert r["diagnostics"].get("entries", 0) == 0
    assert r["diagnostics"].get("filter_pass_volume_above_avg20", 0) == 0
    assert r["costs"] == {}


def test_moscow_session_boundaries():
    from historical_backtest.rsi_ema_research import session_bar
    def t(day, hour, minute):
        return datetime(2025, 1, day, hour, minute, tzinfo=timezone(timedelta(hours=3)))
    assert not session_bar(t(3, 9, 55))  # Friday
    assert session_bar(t(3, 10, 0))
    assert session_bar(t(3, 22, 55))
    assert not session_bar(t(3, 23, 0))
    assert not session_bar(t(4, 12, 0))  # Saturday
    assert not session_bar(t(5, 12, 0))  # Sunday
    assert session_bar(t(6, 10, 0))


def test_weekend_ignored_and_session_flatten(monkeypatch):
    import historical_backtest.rsi_ema_research as engine
    monkeypatch.setattr(engine, "signals", lambda s: (True, True, False))
    msk = timezone(timedelta(hours=3))
    def bar(t):
        return (t, 100, 101, 99, 100, 10)
    # Warm up on Friday; include forbidden weekend and after-hours bars.
    start = datetime(2025, 1, 3, 21, 0, tzinfo=msk)
    bars = [bar(start+timedelta(minutes=5*n)) for n in range(24)]
    bars += [bar(datetime(2025, 1, 4, 12, 0, tzinfo=msk)),
             bar(datetime(2025, 1, 5, 12, 0, tzinfo=msk)),
             bar(datetime(2025, 1, 6, 10, 0, tzinfo=msk)),
             bar(datetime(2025, 1, 6, 10, 5, tzinfo=msk))]
    result = engine.run(bars, "ema_pullback", 10, 0.01)
    assert result["diagnostics"]["bars_outside_session"] == 2
    assert result["trades"]
    assert all(datetime.fromisoformat(x["entry_time"]).weekday() < 5 for x in result["trades"])
    assert result["trades"][0]["reason"] == "SESSION_EXIT"
    assert result["trades"][0]["exit_time"].startswith("2025-01-03T22:55")
    assert result["open_position"] is not None
    assert result["open_position"]["time"].hour == 10
    assert result["open_position"]["time"].minute == 5


def test_no_entry_across_missing_bar(monkeypatch):
    import historical_backtest.rsi_ema_research as engine
    # Emit exactly one signal on the last bar before the gap.
    calls = 0
    def signal_before_gap(s):
        nonlocal calls
        calls += 1
        return (calls == 20, calls == 20, False)
    monkeypatch.setattr(engine, "signals", signal_before_gap)
    t = datetime(2025, 1, 3, 12, tzinfo=timezone.utc)
    bars = [(t+timedelta(minutes=5*n), 100, 101, 99, 100, 10) for n in range(20)]
    bars.append((t+timedelta(minutes=110), 100, 101, 99, 100, 10))
    result = engine.run(bars, "ema_pullback", 10, 0.01)
    assert not result["trades"] and result["open_position"] is None
