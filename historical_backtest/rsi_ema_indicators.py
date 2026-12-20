"""Closed-bar indicators and entry/exit predicates for research only.

Input timestamps must be timezone-aware; VWAP resets on Moscow calendar date.
RSI uses Wilder smoothing, seeded with the first 14 price changes.
EMA uses the first close as seed; ATR uses Wilder smoothing.
No execution, orders or network access.
"""
from datetime import datetime
from math import isfinite
from zoneinfo import ZoneInfo


class Indicators:
    def __init__(self):
        self.closes = []
        self.volumes = []
        self.ema20 = self.ema50 = None
        self.rsi = self.atr = None
        self.gain = self.loss = None
        self.trs = []
        self.day = None
        self.pv = self.volume = 0.0
        self.last_time = None

    def update(self, time, open, high, low, close, volume):
        """Return a snapshot for one completed bar, never a future bar."""
        if time.tzinfo is None or time.utcoffset() is None:
            raise ValueError("timezone-aware time required")
        if self.last_time is not None and time <= self.last_time:
            raise ValueError("bars must be strictly increasing")
        o, h, l, c, v = map(float, (open, high, low, close, volume))
        if not all(map(isfinite, (o, h, l, c, v))) or min(o,h,l,c) <= 0 or v < 0 or h < max(o,c) or l > min(o,c):
            raise ValueError("invalid OHLCV")
        day = time.astimezone(ZoneInfo("Europe/Moscow")).date()
        if day != self.day:
            self.day, self.pv, self.volume = day, 0.0, 0.0
        prev = self.closes[-1] if self.closes else None
        prev_rsi = self.rsi
        avgvol = sum(self.volumes[-20:])/20 if len(self.volumes) >= 20 else None
        self.pv += (h+l+c)/3*v
        self.volume += v
        vwap = self.pv/self.volume if self.volume else None
        self.ema20 = c if self.ema20 is None else self.ema20 + 2/21*(c-self.ema20)
        self.ema50 = c if self.ema50 is None else self.ema50 + 2/51*(c-self.ema50)
        tr = h-l if prev is None else max(h-l, abs(h-prev), abs(l-prev))
        if self.atr is None:
            self.trs.append(tr)
            if len(self.trs) == 14:
                self.atr = sum(self.trs)/14
        else:
            self.atr = (13*self.atr+tr)/14
        if prev is not None:
            gain, loss = max(c-prev,0), max(prev-c,0)
            if self.gain is None:
                # Seed from the first 14 close-to-close changes.
                changes = [b-a for a,b in zip(self.closes,self.closes[1:])] + [c-prev]
                if len(changes) == 14:
                    self.gain = sum(max(x,0) for x in changes)/14
                    self.loss = sum(max(-x,0) for x in changes)/14
            else:
                self.gain = (13*self.gain+gain)/14
                self.loss = (13*self.loss+loss)/14
            if self.gain is not None:
                self.rsi = (50.0 if self.loss == 0 and self.gain == 0 else
                            100.0 if self.loss == 0 else
                            100-100/(1+self.gain/self.loss))
        self.closes.append(c)
        self.volumes.append(v)
        self.last_time = time
        # Keep bounded history after RSI seeding.
        self.closes = self.closes[-20:]
        self.volumes = self.volumes[-20:]
        return dict(open=o, high=h, low=l, close=c, volume=v,
                    ema20=self.ema20, ema50=self.ema50, vwap=vwap,
                    rsi=self.rsi, prev_rsi=prev_rsi, atr=self.atr,
                    avg_volume20=avgvol)


def signals(s):
    """Return independent entry A/B and exit predicates (long only)."""
    r, p = s["rsi"], s["prev_rsi"]
    ready = all(s[k] is not None for k in ("rsi","prev_rsi","atr","vwap","avg_volume20"))
    if not ready:
        return False, False, False
    common = s["close"] > s["vwap"] and s["close"] > s["ema20"] and s["volume"] > s["avg_volume20"]
    touch = abs(s["low"]-s["ema20"]) <= s["ema20"]*0.001
    return (common and p < 30 and r > 30,
            common and touch and 40 <= r <= 60 and s["close"] > s["open"],
            (p >= 75 and r < p) or s["close"] < s["ema20"])
