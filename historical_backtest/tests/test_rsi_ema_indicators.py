from datetime import datetime, timedelta, timezone
import pytest
from historical_backtest.rsi_ema_indicators import Indicators, signals


def test_indicators_warmup_and_volume():
    i = Indicators()
    t = datetime(2025, 1, 1, 7, tzinfo=timezone.utc)
    for n in range(21):
        s = i.update(t+timedelta(minutes=5*n), 100+n, 102+n, 99+n, 101+n, 10)
        if n < 20:
            assert s["avg_volume20"] is None
    assert s["rsi"] == 100
    assert s["atr"] > 0
    assert s["avg_volume20"] == 10
    assert s["ema20"] < s["close"]
    assert s["vwap"] < s["close"]
    with pytest.raises(ValueError):
        i.update(t, 100, 102, 99, 101, 10)


def test_vwap_resets_moscow_day():
    i = Indicators()
    t = datetime(2025, 1, 1, 20, 55, tzinfo=timezone.utc)
    i.update(t, 100, 100, 100, 100, 10)
    s = i.update(t+timedelta(minutes=5), 200, 200, 200, 200, 10)
    assert s["vwap"] == 200


def test_independent_predicates():
    s = dict(open=99, close=101, low=100, ema20=100, vwap=98,
             volume=11, avg_volume20=10, rsi=45, prev_rsi=44, atr=1)
    assert signals(s) == (False, True, False)
    s.update(rsi=31, prev_rsi=29)
    assert signals(s) == (True, False, False)
    s.update(rsi=74, prev_rsi=75)
    assert signals(s) == (False, False, True)
