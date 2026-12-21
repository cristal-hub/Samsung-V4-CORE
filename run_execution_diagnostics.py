"""Deterministic execution diagnostics; no market data or live orders.
Run: py -3.11 run_execution_diagnostics.py
Exit 1 means at least one invariant failed. Does not change strategy code.
"""
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import math
import historical_backtest.rsi_ema_research as engine

TZ = timezone(timedelta(hours=3))
START = datetime(2026, 12, 21, 10, 0, tzinfo=TZ)

class FixedIndicators:
    def update(self, t, o, h, l, c, v):
        return dict(rsi=50, prev_rsi=50, atr=1.0, vwap=99,
                    ema20=99, avg_volume20=1, marker=v)

def signals(s):
    return s['marker'] == 1, False, s['marker'] == 2

def bar(i, o=100, h=100.1, l=99.9, c=100, v=0, start=START):
    return (start + timedelta(minutes=5*i), o,h,l,c,v)

def run(bars):
    with patch.object(engine, 'Indicators', FixedIndicators), patch.object(engine, 'signals', signals):
        return engine.run(bars, 'rsi_reversal', 1, 0.01)

def near(a,b):
    return abs(a-b) < 1e-7

def trade(bars):
    result = run(bars)
    assert len(result['trades']) == 1, result
    return result['trades'][0], result

def check(name, fn):
    try:
        detail = fn()
        print('PASS', name, detail or '')
        return True
    except Exception as e:
        print('FAIL', name, type(e).__name__, str(e))
        return False

def entry():
    t,r = trade([bar(0,v=1),bar(1),bar(2,v=2),bar(3)])
    assert t['entry_time'] == bar(1)[0].isoformat(), t
    assert t['reason'] == 'SIGNAL_EXIT', t
    assert near(t['entry'],100.02), t

def sl():
    t,_=trade([bar(0,v=1),bar(1,h=100.1,l=98)])
    assert t['reason']=='STOP' and t['exit_stop_kind']=='INITIAL_SL',t
    assert near(t['initial_stop'],98.52),t

def tp():
    t,_=trade([bar(0,v=1),bar(1,h=103)])
    assert t['reason']=='TAKE_PROFIT',t

def ambiguous():
    t,_=trade([bar(0,v=1),bar(1,h=103,l=98)])
    assert t['reason']=='STOP',t

def costs():
    t,r=trade([bar(0,v=1),bar(1),bar(2,v=2),bar(3)])
    expected=(t['exit']-t['entry'])*t['quantity']-(t['exit']+t['entry'])*t['quantity']*.0005
    assert near(t['net'],expected),(t,expected)
    assert near(r['costs']['entry_commission'],t['entry']*t['quantity']*.0005),r
    assert near(r['costs']['exit_commission'],t['exit']*t['quantity']*.0005),r
    assert t['entry']>100 and t['exit']<100,t
    assert near(r['cash'],100000+t['net']),r

def be():
    t,_=trade([bar(0,v=1),bar(1,h=101.2),bar(2,o=100.5,h=100.6,l=100,c=100.4)])
    assert t['be_activated_at'] and t['exit_stop_kind']=='BREAKEVEN',t
    assert t['net']>=-1e-7, 'BE exit net=%s; entry=%s exit=%s stop=%s (fees and slippage included)'%(t['net'],t['entry'],t['exit'],t['final_stop'])

def trail():
    t,_=trade([bar(0,v=1),bar(1,h=101.8),bar(2,o=101,h=101.95,l=100.3,c=101.5),bar(3,o=101,h=101.1,l=100,c=100.5)])
    assert t['trailing_activated_at'] and t['trailing_updates']>=1,t
    assert t['exit_stop_kind']=='TRAILING',t

def gap():
    t,_=trade([bar(0,v=1),bar(1),bar(2,o=97,h=98,l=96,c=97)])
    assert t['reason']=='STOP' and t['exit']<97,t

def next_bar():
    t,_=trade([bar(0,v=1),bar(1,h=101.2,l=99.5),bar(2,o=100.5,h=100.6,l=100,c=100.4)])
    assert t['exit_time']==bar(2)[0].isoformat(),t

def session():
    start=START.replace(hour=22,minute=50)
    t,_=trade([bar(0,v=1,start=start),bar(1,start=start)])
    assert t['reason']=='SESSION_EXIT',t
    sat=START+timedelta(days=5)
    r=run([bar(0,v=1,start=sat),bar(1,start=sat)])
    assert not r['trades'] and not r['open_position'] and r['diagnostics'].get('bars_outside_session')==2,r

def sizing():
    q=engine.position_size(100000,100000,100.02,1,10)
    assert q%10==0 and q>0 and q*(1.5+2*100.02*.0007)<=500,q
    assert engine.position_size(100000,1,100,1,10)==0

def no_future():
    prefix=[bar(0,v=1),bar(1),bar(2,v=2),bar(3)]
    a=run(prefix); b=run(prefix+[bar(4,h=150,l=90)])
    assert a['trades']==b['trades'] and a['equity']==b['equity'][:len(prefix)],(a,b)

def end_data():
    r=run([bar(0,v=1),bar(1)])
    assert r['open_position'] and not r['trades'],r

if __name__=='__main__':
    cases=[('next-open entry / signal exit',entry),('initial SL',sl),('TP',tp),
           ('SL before TP on same bar',ambiguous),('two-sided costs / cash',costs),
           ('BE net nonnegative without gap',be),('trailing',trail),('gap through stop',gap),
           ('stop update next bar',next_bar),('session / weekend',session),
           ('risk sizing / lot / cash',sizing),('no future bars',no_future),
           ('end of data open position',end_data)]
    passed=sum(check(n,f) for n,f in cases)
    print('\nRESULT: %d PASS, %d FAIL'%(passed,len(cases)-passed))
    print('Synthetic execution checks only; indicators are stubbed. No strategy optimization.')
    raise SystemExit(0 if passed==len(cases) else 1)
