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
