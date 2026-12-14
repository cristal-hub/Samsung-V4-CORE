# refusal_codes_probe.py — фиксация фактических кодов отказов по слоям
# (для отчёта независимого аудита). Запускается в изолированной копии.
import sys

sys.path.insert(0, "/home/z/my-project/work/adversarial")  # conftest path setup
import os

REPO = "/home/z/my-project/work/isolated/Samsung-V4-CORE"
for p in (REPO,
          os.path.join(REPO, "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED"),
          os.path.join(REPO, "Samsung_V4_STAGE_H3",
                       "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME"),
          os.path.join(REPO, "historical_engine", "tests")):
    sys.path.insert(0, p)

from historical_engine.carrier_integration import (
    BarProgressionCarrierRuntime, CertifiedProgressionSink)
from historical_engine.event_certification import EventCertificationError
from strategy_runtime.events import RuntimeEvent
from strategy_runtime.state import RuntimeState
from stage_f1_fixtures import (anchor_of_first_event, assemble_f1_instance,
                               make_bar_source, make_f1_loop)
from runtime_orchestration.dispatcher import DispatchOutcome
import dataclasses

BLOCK_ID = "bar_prog_probe"
SOURCE = "stage_f1_fixture"


def market_event(event_id, sequence_number, event_time="2026-01-05T10:12:30Z",
                 source=SOURCE, event_type="MARKET_DATA_UPDATE", price=123.5):
    payload = {"price": price} if event_type == "MARKET_DATA_UPDATE" else {}
    return RuntimeEvent.from_mapping({
        "event_id": event_id, "event_type": event_type,
        "instrument_id": "inst_f1_fixture", "event_time": event_time,
        "sequence_number": sequence_number, "payload": payload,
        "source": source, "execution_run_id": "run_stage_f1_fixture",
        "stream_epoch": 1})


def substitute(base, **overrides):
    mapping = {"event_id": base.event_id,
               "event_type": base.event_type.value,
               "instrument_id": base.instrument_id,
               "event_time": base.event_time,
               "sequence_number": base.sequence_number,
               "payload": dict(base.payload), "source": base.source,
               "execution_run_id": base.execution_run_id,
               "stream_epoch": base.stream_epoch}
    payload_override = overrides.pop("payload_override", None)
    mapping.update(overrides)
    if payload_override is not None:
        mapping["payload"] = payload_override
    elif mapping["event_type"] != base.event_type.value and \
            mapping["event_type"] in ("SESSION_STARTED", "SESSION_ENDED",
                                      "RESET_REQUESTED"):
        mapping["payload"] = {}
    return RuntimeEvent.from_mapping(mapping)


def contour(bar_count=3):
    instance = assemble_f1_instance()
    loop = make_f1_loop(instance)
    _src, events = make_bar_source(bar_count=bar_count)
    carrier = BarProgressionCarrierRuntime(
        block_instance_id=BLOCK_ID, instance=instance, stream_epoch=1,
        opened_event_anchor=anchor_of_first_event(events))
    sink = CertifiedProgressionSink(event_loop=loop, carriers={
        instance.runtime_instance_id: carrier})
    return instance, loop, events, carrier, sink


def probe(label, fn):
    try:
        fn()
        print(f"{label}: NO REFUSAL  <-- ВНИМАНИЕ")
    except Exception as exc:
        code = getattr(exc, "reason_code", type(exc).__name__)
        print(f"{label}: {type(exc).__name__} / {code}")


# --- A05: подмена sequence_number (не-бар) ---
def a05():
    instance, loop, events, carrier, sink = contour()
    assert not sink((events[0],)).has_failures
    event_a = market_event("probe-a", 2)
    outcome_a = loop.run((event_a,)).outcomes[0]
    forged = substitute(event_a, sequence_number=3)
    carrier.observe_accepted(event=forged, outcome=outcome_a)


# --- A06: подмена event_id (BAR) ---
def a06():
    instance, loop, events, carrier, sink = contour()
    assert not sink((events[0],)).has_failures
    outcome_b = loop.run((events[1],)).outcomes[0]
    forged = substitute(events[1], event_id="probe-forged-bar")
    carrier.observe_accepted(event=forged, outcome=outcome_b)


# --- A07: подмена sequence_number (BAR) ---
def a07():
    instance, loop, events, carrier, sink = contour()
    assert not sink((events[0],)).has_failures
    outcome_b = loop.run((events[1],)).outcomes[0]
    forged = substitute(events[1], sequence_number=3)
    carrier.observe_accepted(event=forged, outcome=outcome_b)


# --- A08: подмена event_time (BAR) ---
def a08():
    instance, loop, events, carrier, sink = contour()
    assert not sink((events[0],)).has_failures
    outcome_b = loop.run((events[1],)).outcomes[0]
    forged = substitute(events[1], event_time="2026-01-05T10:17:30Z")
    carrier.observe_accepted(event=forged, outcome=outcome_b)


# --- A10: подмена payload close (BAR) — witness layer ---
def a10():
    instance, loop, events, carrier, sink = contour()
    assert not sink((events[0],)).has_failures
    outcome_b = loop.run((events[1],)).outcomes[0]
    bar = dict(events[1].payload["bar"])
    tampered = dict(bar)
    tampered["close"] = bar["close"] + 0.2
    forged = substitute(events[1], payload_override={"bar": tampered})
    carrier.observe_accepted(event=forged, outcome=outcome_b)


# --- D02: свежий экземпляр + BAR, synthetic outcome ---
def d02():
    instance, loop, events, carrier, sink = contour()
    outcome = DispatchOutcome(
        runtime_instance_id=instance.runtime_instance_id,
        accepted=True, kind="event", state_version_after=1,
        stream_epoch_after=1, reason_code="OK", error=None)
    carrier.observe_accepted(event=events[0], outcome=outcome)


# --- D03: last_event без 'source' (fault injection) ---
def d03():
    instance, loop, events, carrier, sink = contour()
    assert not sink((events[0],)).has_failures
    event_a = market_event("probe-d3", 2)
    outcome_a = loop.run((event_a,)).outcomes[0]
    pruned = {k: v for k, v in
              instance.state_payload()["last_event"].items()
              if k != "source"}
    object.__setattr__(instance, "_state",
                       dataclasses.replace(instance._state,
                                           last_event=pruned))
    carrier.observe_accepted(event=event_a, outcome=outcome_a)


# --- D08: повторное observe уже закоммиченного события ---
def d08():
    instance, loop, events, carrier, sink = contour()
    assert not sink((events[0],)).has_failures
    dup = market_event(events[0].event_id, 1,
                       event_time=events[0].event_time,
                       event_type="BAR_CLOSED",
                       price=None)
    # дубликат оригинального события через loop
    outcome = loop.run((events[0],)).outcomes[0]
    carrier.observe_accepted(event=events[0], outcome=outcome)


# --- F03: чужой outcome (сертификат другого бара) ---
def f03():
    instance, loop, events, carrier, sink = contour()
    assert not sink((events[0],)).has_failures
    outcome_b = loop.run((events[1],)).outcomes[0]
    outcome_c = loop.run((events[2],)).outcomes[0]
    carrier.observe_accepted(event=events[1], outcome=outcome_c)


probe("A05 sequence-only (non-BAR)", a05)
probe("A06 event_id-only (BAR)", a06)
probe("A07 sequence-only (BAR)", a07)
probe("A08 event_time-only (BAR)", a08)
probe("A10 close-only OHLCV (BAR, witness)", a10)
probe("D02 fresh instance + BAR (synthetic outcome)", d02)
probe("D03 missing 'source' (fault injection)", d03)
probe("D08 re-observe committed event", d08)
probe("F03 foreign certificate outcome (BAR)", f03)
