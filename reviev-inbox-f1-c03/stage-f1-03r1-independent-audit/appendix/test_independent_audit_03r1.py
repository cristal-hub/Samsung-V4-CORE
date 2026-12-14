# test_independent_audit_03r1.py
# НЕЗАВИСИМЫЙ ADVERSARIAL-АУДИТ Stage F1 Correction 03R1 (read-only).
# Набор создан СТОРОННИМ аудитором (не входит в поставку, не изменяет
# поставляемые тесты и исходники). Все кейсы идут через РЕАЛЬНЫЕ
# объекты H.3/H.5 и реальную обработку (SequentialEventLoop ->
# EventDispatcher -> RuntimeInstance.process_event -> DispatchOutcome),
# подмена событий — штатным RuntimeEvent.from_mapping H.3.
#
# Категории: A (подмена одного поля), B (комбинированные подмены),
# C (позитивные контроли), D (fail-closed), E (сохранность состояния —
# встроена в каждый негатив через contour_state), F (BAR-регрессия).
#
# КАЖДЫЙ негатив проверяет: (1) typed refusal (CarrierIntegrationError),
# (2) ПОЛНОЕ состояние контура до/после — carrier state_sha256, лента
# сертификации, лента parity, документ прогрессии, payload живого
# экземпляра H.3 (cursor/last_event), т.е. отказ не меняет состояние.

from __future__ import annotations

import dataclasses
import hashlib
import json

import pytest

from historical_engine.carrier_integration import (
    AcceptedBarParity,
    BarProgressionCarrierRuntime,
    BarProgressionCodec,
    CarrierIntegrationError,
    CertifiedProgressionSink,
    correlate_delivery_report,
)
from historical_engine.event_certification import EventCertificationError
from strategy_runtime.events import RuntimeEvent
from strategy_runtime.state import RuntimeState

from stage_f1_fixtures import (
    anchor_of_first_event,
    assemble_f1_instance,
    make_bar_source,
    make_f1_loop,
)

from runtime_orchestration.dispatcher import DispatchOutcome

BLOCK_ID = "bar_prog_audit"
MARKET_TIME = "2026-01-05T10:12:30Z"
LATER_TIME = "2026-01-05T10:17:30Z"
SOURCE = "stage_f1_fixture"
FORGED_SOURCE = "stage_f1_forge"
WITNESS_CODE = "PARITY_RUNTIME_WITNESS_MISMATCH"


# ----------------------------------------------------------------------------------
# helpers: состояние контура (полный дайджест) + сборка событий
# ----------------------------------------------------------------------------------

def sha_of(value) -> str:
    """Детерминированный sha256 JSON-представления (byte-level)."""
    canonical = json.dumps(value, sort_keys=True, ensure_ascii=True,
                           separators=(",", ":"), allow_nan=False,
                           default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def contour_state(carrier, instance) -> dict:
    """ПОЛНОЕ состояние контура: carrier state, ленты, документ
    прогрессии, runtime cursor/last_event живого экземпляра."""
    document = carrier.progression_view()
    return {
        "carrier_state_sha256": carrier.state_sha256(),
        "certification_log": [item.as_jsonable()
                              for item in carrier.certification_log],
        "parity_log": [item.as_dict() for item in carrier.parity_log],
        "progression_doc_sha256": sha_of(document.as_jsonable()),
        "progression_count": document.progression_count,
        "instance_state_sha256": instance.state_sha256(),
        "instance_last_event": instance.state_payload()["last_event"],
        "instance_events_processed":
            instance.state_payload()["events_processed"],
    }


def assert_unchanged(carrier, instance, before) -> None:
    """Отказ witness/слоя контура НЕ меняет НИ ОДНОГО элемента
    состояния (сравнение по содержимому и digest, не по длине)."""
    after = contour_state(carrier, instance)
    assert after == before, (
        "STATE CHANGED AFTER REFUSAL:\n"
        f"before={json.dumps(before, sort_keys=True, default=str)}\n"
        f"after={json.dumps(after, sort_keys=True, default=str)}")


def market_event(*, event_id: str, sequence_number: int,
                 event_time: str = MARKET_TIME, source: str = SOURCE,
                 event_type: str = "MARKET_DATA_UPDATE",
                 price: float = 123.5) -> RuntimeEvent:
    """Штатный не-барный RuntimeEvent (публичный контракт H.3)."""
    payload = {"price": price} \
        if event_type == "MARKET_DATA_UPDATE" else {}
    return RuntimeEvent.from_mapping({
        "event_id": event_id,
        "event_type": event_type,
        "instrument_id": "inst_f1_fixture",
        "event_time": event_time,
        "sequence_number": sequence_number,
        "payload": payload,
        "source": source,
        "execution_run_id": "run_stage_f1_fixture",
        "stream_epoch": 1,
    })


def substitute(base: RuntimeEvent, **overrides) -> RuntimeEvent:
    """Событие-подмена: копия base с заменой РОВНО указанных полей
    (сборка штатным from_mapping H.3 — валидное событие). Смена типа
    на SESSION_*/RESET_REQUESTED сбрасывает payload на {} (строгая
    payload-схема H.3 не допускает price у сессионных событий)."""
    mapping = {
        "event_id": base.event_id,
        "event_type": base.event_type.value,
        "instrument_id": base.instrument_id,
        "event_time": base.event_time,
        "sequence_number": base.sequence_number,
        "payload": dict(base.payload),
        "source": base.source,
        "execution_run_id": base.execution_run_id,
        "stream_epoch": base.stream_epoch,
    }
    payload_override = overrides.pop("payload_override", None)
    mapping.update(overrides)
    new_type = mapping["event_type"]
    if payload_override is not None:
        mapping["payload"] = payload_override
    elif new_type != base.event_type.value and \
            new_type in ("SESSION_STARTED", "SESSION_ENDED",
                         "RESET_REQUESTED"):
        mapping["payload"] = {}
    return RuntimeEvent.from_mapping(mapping)


REFUSAL_EXC = (CarrierIntegrationError, EventCertificationError)


def expect_refusal(carrier, instance, before, event, outcome,
                   code=None, fragment=None,
                   exc_types=REFUSAL_EXC):
    """Единый негативный сценарий: typed refusal + состояние не изменено.
    Уровень отказа фиксируется по типу исключения/коду (сертификация
    producer'а пробрасывает EventCertificationError как есть)."""
    with pytest.raises(exc_types) as exc_info:
        carrier.observe_accepted(event=event, outcome=outcome)
    refusal = exc_info.value
    code_value = getattr(refusal, "reason_code", None)
    if code is not None:
        assert code_value == code, (
            f"expected {code}, got {code_value}: {refusal}")
    if fragment is not None:
        assert fragment in str(refusal), str(refusal)
    assert_unchanged(carrier, instance, before)
    return refusal


def build_contour(*, bar_count: int = 6, block_id: str = BLOCK_ID):
    instance = assemble_f1_instance()
    loop = make_f1_loop(instance)
    _src, events = make_bar_source(bar_count=bar_count)
    carrier = BarProgressionCarrierRuntime(
        block_instance_id=block_id, instance=instance, stream_epoch=1,
        opened_event_anchor=anchor_of_first_event(events))
    sink = CertifiedProgressionSink(event_loop=loop, carriers={
        instance.runtime_instance_id: carrier})
    return instance, loop, events, carrier, sink


def doctored_state(instance, **changes) -> RuntimeState:
    """FAULT INJECTION (только в тесте, вне модели доверия): реальный
    RuntimeState, пересобранный dataclasses.replace с изменёнными
    полями, подставленный в РЕАЛЬНЫЙ экземпляр H.3 через
    object.__setattr__. Нужен для fail-closed путей witness'а,
    недостижимых через штатный API H.3 (missing field/wrong type)."""
    state = instance._state
    assert state is not None, "fault injection требует committed state"
    doctored = dataclasses.replace(state, **changes)
    object.__setattr__(instance, "_state", doctored)
    return doctored


# ----------------------------------------------------------------------------------
# fixtures: реальное «окно» (runtime обработал, контур ещё не наблюдал)
# ----------------------------------------------------------------------------------

@pytest.fixture()
def nonbar_window():
    """Бар 1 наблюдён (контур на 1); рыночное событие A (seq 2)
    РЕАЛЬНО обработано экземпляром БЕЗ observe — настоящее окно."""
    instance, loop, events, carrier, sink = build_contour(bar_count=2)
    assert not sink((events[0],)).has_failures
    event_a = market_event(event_id="audit-market-a", sequence_number=2)
    outcome_a = loop.run((event_a,)).outcomes[0]
    assert outcome_a.accepted is True and outcome_a.kind == "event"
    return {"instance": instance, "loop": loop, "events": events,
            "carrier": carrier, "sink": sink,
            "event_a": event_a, "outcome_a": outcome_a}


@pytest.fixture()
def bar_window():
    """Бар 1 наблюдён (контур на 1); бар 2 (seq 2) РЕАЛЬНО обработан
    экземпляром БЕЗ observe — окно на BAR_CLOSED."""
    instance, loop, events, carrier, sink = build_contour(bar_count=3)
    assert not sink((events[0],)).has_failures
    outcome_b = loop.run((events[1],)).outcomes[0]
    assert outcome_b.accepted is True and outcome_b.kind == "event"
    return {"instance": instance, "loop": loop, "events": events,
            "carrier": carrier, "sink": sink,
            "event_b": events[1], "outcome_b": outcome_b}


# ==================================================================================
# A. ПОДМЕНА КАЖДОГО ПОЛЯ ОТДЕЛЬНО (не-барное окно: witness — единственный слой)
# ==================================================================================

def test_a01_nonbar_event_type_only_refused(nonbar_window):
    env = nonbar_window
    forged = substitute(env["event_a"], event_type="SESSION_STARTED")
    before = contour_state(env["carrier"], env["instance"])
    refusal = expect_refusal(env["carrier"], env["instance"], before,
                             forged, env["outcome_a"], code=WITNESS_CODE,
                             fragment="'event_type'")
    assert "SESSION_STARTED" in str(refusal)


def test_a02_nonbar_event_time_only_refused(nonbar_window):
    env = nonbar_window
    forged = substitute(env["event_a"], event_time=LATER_TIME)
    before = contour_state(env["carrier"], env["instance"])
    expect_refusal(env["carrier"], env["instance"], before,
                   forged, env["outcome_a"], code=WITNESS_CODE,
                   fragment="'event_time'")


def test_a03_nonbar_source_only_refused(nonbar_window):
    env = nonbar_window
    forged = substitute(env["event_a"], source=FORGED_SOURCE)
    before = contour_state(env["carrier"], env["instance"])
    expect_refusal(env["carrier"], env["instance"], before,
                   forged, env["outcome_a"], code=WITNESS_CODE,
                   fragment="'source'")


def test_a04_nonbar_event_id_only_refused(nonbar_window):
    env = nonbar_window
    forged = substitute(env["event_a"], event_id="audit-forged-id")
    before = contour_state(env["carrier"], env["instance"])
    expect_refusal(env["carrier"], env["instance"], before,
                   forged, env["outcome_a"], code=WITNESS_CODE,
                   fragment="'event_id'")


def test_a05_nonbar_sequence_only_refused(nonbar_window):
    # seq=3: слой 1 контура (непрерывность) отказывает раньше witness'а
    # (2 != 1+1); подмена seq всё равно typed refusal без изменения state.
    env = nonbar_window
    forged = substitute(env["event_a"], sequence_number=3)
    before = contour_state(env["carrier"], env["instance"])
    expect_refusal(env["carrier"], env["instance"], before,
                   forged, env["outcome_a"],
                   code="CONTOUR_SEQUENCE_CONTINUITY_MISMATCH")


def test_a06_bar_event_id_only_refused(bar_window):
    # BAR-путь: сертификация (trace-связка) отказывает раньше witness'а.
    env = bar_window
    forged = substitute(env["event_b"], event_id="audit-forged-bar")
    before = contour_state(env["carrier"], env["instance"])
    expect_refusal(env["carrier"], env["instance"], before,
                   forged, env["outcome_b"])


def test_a07_bar_sequence_only_refused(bar_window):
    env = bar_window
    forged = substitute(env["event_b"], sequence_number=3)
    before = contour_state(env["carrier"], env["instance"])
    expect_refusal(env["carrier"], env["instance"], before,
                   forged, env["outcome_b"])


def test_a08_bar_event_time_only_refused(bar_window):
    env = bar_window
    forged = substitute(env["event_b"], event_time=LATER_TIME)
    before = contour_state(env["carrier"], env["instance"])
    expect_refusal(env["carrier"], env["instance"], before,
                   forged, env["outcome_b"])


def test_a09_bar_event_type_only_refused(bar_window):
    # BAR_CLOSED -> MARKET_DATA_UPDATE при той же trace-identity:
    # событие уходит в не-барную ветку, witness отказывает по event_type.
    env = bar_window
    forged = substitute(env["event_b"],
                        event_type="MARKET_DATA_UPDATE",
                        payload_override={"price": 1.0})
    before = contour_state(env["carrier"], env["instance"])
    expect_refusal(env["carrier"], env["instance"], before,
                   forged, env["outcome_b"], code=WITNESS_CODE,
                   fragment="'event_type'")


def test_a10_bar_ohlcv_close_only_refused(bar_window):
    # Подмена payload (OHLCV close) при идентичной trace-identity —
    # ГЛАВНЫЙ сценарий B-5: witness last_bar отказывает по 'close'.
    # Геометрия H.3 сохранена валидной (close в границах high/low) —
    # событие-подмена штатно собирается.
    env = bar_window
    bar = dict(env["event_b"].payload["bar"])
    tampered = dict(bar)
    tampered["close"] = bar["close"] + 0.2   # <= high, >= low: геометрия OK
    forged = substitute(env["event_b"],
                        payload_override={"bar": tampered})
    assert forged.event_id == env["event_b"].event_id
    assert forged.sequence_number == env["event_b"].sequence_number
    before = contour_state(env["carrier"], env["instance"])
    expect_refusal(env["carrier"], env["instance"], before,
                   forged, env["outcome_b"], code=WITNESS_CODE,
                   fragment="'close'")


# ==================================================================================
# B. КОМБИНИРОВАННЫЕ ПОДМЕНЫ (не-барное окно)
# ==================================================================================

def test_b01_nonbar_type_plus_source_refused(nonbar_window):
    env = nonbar_window
    forged = substitute(env["event_a"], event_type="SESSION_STARTED",
                        source=FORGED_SOURCE)
    before = contour_state(env["carrier"], env["instance"])
    expect_refusal(env["carrier"], env["instance"], before,
                   forged, env["outcome_a"], code=WITNESS_CODE)


def test_b02_nonbar_time_plus_source_refused(nonbar_window):
    env = nonbar_window
    forged = substitute(env["event_a"], event_time=LATER_TIME,
                        source=FORGED_SOURCE)
    before = contour_state(env["carrier"], env["instance"])
    expect_refusal(env["carrier"], env["instance"], before,
                   forged, env["outcome_a"], code=WITNESS_CODE)


def test_b03_nonbar_id_plus_type_refused(nonbar_window):
    env = nonbar_window
    forged = substitute(env["event_a"], event_id="audit-forged-b3",
                        event_type="SESSION_ENDED")
    before = contour_state(env["carrier"], env["instance"])
    expect_refusal(env["carrier"], env["instance"], before,
                   forged, env["outcome_a"], code=WITNESS_CODE)


def test_b04_nonbar_all_except_sequence_refused(nonbar_window):
    # Все поля кроме sequence_number: event_id+event_type+event_time+source.
    env = nonbar_window
    forged = substitute(env["event_a"],
                        event_id="audit-forged-b4",
                        event_type="SESSION_STARTED",
                        event_time=LATER_TIME,
                        source=FORGED_SOURCE)
    assert forged.sequence_number == env["event_a"].sequence_number
    before = contour_state(env["carrier"], env["instance"])
    expect_refusal(env["carrier"], env["instance"], before,
                   forged, env["outcome_a"], code=WITNESS_CODE)


def test_b05_nonbar_all_except_event_id_refused(nonbar_window):
    # Все поля кроме event_id: event_type+event_time+sequence_number+source.
    env = nonbar_window
    forged = substitute(env["event_a"],
                        event_type="SESSION_STARTED",
                        event_time=LATER_TIME,
                        sequence_number=3,
                        source=FORGED_SOURCE)
    before = contour_state(env["carrier"], env["instance"])
    # seq подменён -> слой 1 (непрерывность контура) отказывает раньше.
    expect_refusal(env["carrier"], env["instance"], before,
                   forged, env["outcome_a"],
                   code="CONTOUR_SEQUENCE_CONTINUITY_MISMATCH")


# ==================================================================================
# C. ПОЗИТИВНЫЕ КОНТРОЛИ (реальные события проходят; witness не «зажимает»)
# ==================================================================================

def test_c01_real_bar_observe_accepted():
    instance, loop, events, carrier, sink = build_contour(bar_count=2)
    for event in events:
        result = sink((event,))
        assert not result.has_failures
    assert carrier.state_payload()["events_processed"] == 2
    assert len(carrier.certification_log) == 2
    assert len(carrier.parity_log) == 2
    assert carrier.progression_view().progression_count == 2
    parity = carrier.parity_log[-1]
    bar = events[-1].payload["bar"]
    assert parity.open == bar["open"] and parity.close == bar["close"]
    assert parity.volume == bar["volume"]
    assert parity.event_id == events[-1].event_id


def test_c02_real_nonbar_observe_accepted():
    instance, loop, events, carrier, sink = build_contour(bar_count=2)
    assert not sink((events[0],)).has_failures          # бар 1 -> контур на 1
    event_a = market_event(event_id="audit-market-c2", sequence_number=2)
    outcome_a = loop.run((event_a,)).outcomes[0]
    assert outcome_a.accepted is True
    before = contour_state(carrier, instance)
    result = carrier.observe_accepted(event=event_a, outcome=outcome_a)
    assert result is None                                # контракт не-барного
    after = contour_state(carrier, instance)
    assert after["instance_events_processed"] == 2
    assert after["carrier_state_sha256"] != before["carrier_state_sha256"]
    assert len(after["certification_log"]) == 1          # не расширилась
    assert len(after["parity_log"]) == 1                 # не расширилась
    assert after["progression_count"] == 1               # прогрессия не двинулась


def test_c03_mixed_stream_multiple_event_types():
    # Смешанный поток: бар1, market2, бар3, market4 — все реальные.
    instance, loop, events, carrier, sink = build_contour(bar_count=4)
    # Времена монотонны: bar1 10:00 < market2 10:05 < bar3 10:10 <
    # market4 10:20 (H.3 контролирует временной порядок потока).
    market2 = market_event(event_id="audit-mixed-2", sequence_number=2,
                           event_time="2026-01-05T10:05:00Z")
    market4 = market_event(event_id="audit-mixed-4", sequence_number=4,
                           event_time="2026-01-05T10:20:00Z")
    # Барные события источника имеют seq 1..4: бары на 1 и 3,
    # рыночные события вставляются в 2 и 4 (непрерывный поток).
    stream = (events[0], market2, events[2], market4)
    for event in stream:
        result = sink((event,))
        assert not result.has_failures
    assert carrier.state_payload()["events_processed"] == 4
    assert len(carrier.certification_log) == 2           # только бары
    assert len(carrier.parity_log) == 2
    assert carrier.progression_view().progression_count == 2
    last_event = instance.state_payload()["last_event"]
    assert last_event["event_type"] == "MARKET_DATA_UPDATE"
    assert last_event["sequence_number"] == 4


def test_c04_session_lifecycle_start_end():
    # SESSION_STARTED (seq1) -> бар (seq2) -> SESSION_ENDED (seq3).
    instance, loop, events, carrier, sink = build_contour(bar_count=3)
    started = market_event(event_id="audit-sess-start", sequence_number=1,
                           event_type="SESSION_STARTED",
                           event_time="2026-01-05T09:59:00Z")
    ended = market_event(event_id="audit-sess-end", sequence_number=3,
                         event_type="SESSION_ENDED",
                         event_time="2026-01-05T18:00:00Z")
    assert not sink((started,)).has_failures
    assert carrier.state_payload()["session_open"] is True
    assert not sink((events[1],)).has_failures           # бар seq2 источника
    assert not sink((ended,)).has_failures
    assert carrier.state_payload()["session_open"] is False
    assert carrier.state_payload()["events_processed"] == 3
    assert len(carrier.certification_log) == 1           # один бар
    assert len(carrier.parity_log) == 1


def test_c05_restart_after_window_resume_parity():
    # Разрешённое восстановление: снапшоты пары на точке 2, окно на
    # событии 3, рестарт (экземпляр ПЕРВЫМ), повторная доставка события 3,
    # продолжение до 6; паритет с непрерывным эталонным прогоном.
    from runtime_orchestration import RuntimeLifecycleController
    ref_instance, ref_loop, ref_events, ref_carrier, ref_sink = \
        build_contour(bar_count=6)
    for event in ref_events:
        assert not ref_sink((event,)).has_failures
    instance, loop, events, carrier, sink = build_contour(bar_count=6)
    for event in events[:2]:
        assert not sink((event,)).has_failures
    carrier_snapshot = carrier.snapshot()
    instance_snapshot = instance.snapshot()
    outcome = loop.run((events[2],)).outcomes[0]         # окно на 3
    assert outcome.accepted is True
    assert instance.state_payload()["events_processed"] == 3
    assert carrier.state_payload()["events_processed"] == 2
    fresh_instance = assemble_f1_instance(activate=False)
    assert fresh_instance.identity.as_dict() == \
        instance.identity.as_dict()
    fresh_instance.restore_snapshot(instance_snapshot)
    RuntimeLifecycleController().activate(fresh_instance)
    fresh_carrier = BarProgressionCarrierRuntime(
        block_instance_id=BLOCK_ID, instance=fresh_instance,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(events))
    fresh_carrier.restore_snapshot(carrier_snapshot)
    fresh_loop = make_f1_loop(fresh_instance)
    fresh_sink = CertifiedProgressionSink(event_loop=fresh_loop, carriers={
        fresh_instance.runtime_instance_id: fresh_carrier})
    for event in events[2:]:
        assert not fresh_sink((event,)).has_failures
    assert fresh_carrier.state_sha256() == ref_carrier.state_sha256()
    assert fresh_carrier.progression_view().as_jsonable() == \
        ref_carrier.progression_view().as_jsonable()
    assert fresh_carrier.progression_view().progression_count == 6
    assert [item.sequence_number
            for item in fresh_carrier.certification_log] == [3, 4, 5, 6]


# ==================================================================================
# D. FAIL-CLOSED (отсутствие/порча witness-данных, курсор, outcome, reset)
# ==================================================================================

def test_d01_fresh_instance_nonbar_observe_refused():
    # Экземпляр без ЕДИНОГО коммита (last_event=None, events_processed=0)
    # + событие, которое runtime НЕ обрабатывал: witness обязан отказать
    # по отсутствию last_event. Исход — настоящий DispatchOutcome по
    # форме ([SYNTHETIC-OUTCOME]: реальный runtime-исход не существует,
    # т.к. событие не доставлялось; witness не использует его данных).
    instance, loop, events, carrier, sink = build_contour(bar_count=2)
    assert instance.state_payload()["last_event"] is None
    event_a = market_event(event_id="audit-d1", sequence_number=1)
    outcome_a = DispatchOutcome(
        runtime_instance_id=instance.runtime_instance_id,
        accepted=True, kind="event", state_version_after=1,
        stream_epoch_after=1, reason_code="OK", error=None)
    before = contour_state(carrier, instance)
    expect_refusal(carrier, instance, before, event_a, outcome_a,
                   code=WITNESS_CODE, fragment="last_event")


def test_d02_fresh_instance_bar_observe_refused():
    # Свежий экземпляр (ни одного коммита) + BAR_CLOSED, который runtime
    # НЕ обрабатывал ([SYNTHETIC-OUTCOME]): сертификация отказывает
    # TRACE_RECORD_NOT_FOUND, состояние контура не изменяется.
    instance, loop, events, carrier, sink = build_contour(bar_count=2)
    assert instance.state_payload()["last_event"] is None
    outcome_b = DispatchOutcome(
        runtime_instance_id=instance.runtime_instance_id,
        accepted=True, kind="event", state_version_after=1,
        stream_epoch_after=1, reason_code="OK", error=None)
    before = contour_state(carrier, instance)
    with pytest.raises(EventCertificationError) as exc_info:
        carrier.observe_accepted(event=events[0], outcome=outcome_b)
    assert "TRACE_RECORD_NOT_FOUND" in str(exc_info.value)
    assert_unchanged(carrier, instance, before)


def test_d03_missing_field_in_last_event_refused():
    # FAULT INJECTION: last_event без поля 'source' (недостижимо штатным
    # API H.3; witness обязан отказать fail-closed).
    instance, loop, events, carrier, sink = build_contour(bar_count=2)
    assert not sink((events[0],)).has_failures
    event_a = market_event(event_id="audit-d3", sequence_number=2)
    outcome_a = loop.run((event_a,)).outcomes[0]
    assert outcome_a.accepted is True
    last_event = dict(instance.state_payload()["last_event"])
    pruned = {key: value for key, value in last_event.items()
              if key != "source"}
    doctored_state(instance, last_event=pruned)
    before = contour_state(carrier, instance)
    expect_refusal(carrier, instance, before, event_a, outcome_a,
                   code=WITNESS_CODE, fragment="'source'")


def test_d04_wrong_field_type_in_last_event_refused():
    # FAULT INJECTION: sequence_number в last_event — строка "2".
    instance, loop, events, carrier, sink = build_contour(bar_count=2)
    assert not sink((events[0],)).has_failures
    event_a = market_event(event_id="audit-d4", sequence_number=2)
    outcome_a = loop.run((event_a,)).outcomes[0]
    assert outcome_a.accepted is True
    tampered = dict(instance.state_payload()["last_event"])
    tampered["sequence_number"] = "2"
    doctored_state(instance, last_event=tampered)
    before = contour_state(carrier, instance)
    expect_refusal(carrier, instance, before, event_a, outcome_a,
                   code=WITNESS_CODE)


def test_d05_last_event_none_with_zero_cursor_refused():
    # FAULT INJECTION: committed state есть, но last_event=None.
    instance, loop, events, carrier, sink = build_contour(bar_count=2)
    assert not sink((events[0],)).has_failures
    event_a = market_event(event_id="audit-d5", sequence_number=2)
    outcome_a = loop.run((event_a,)).outcomes[0]
    assert outcome_a.accepted is True
    doctored_state(instance, last_event=None)
    before = contour_state(carrier, instance)
    expect_refusal(carrier, instance, before, event_a, outcome_a,
                   code=WITNESS_CODE)


def test_d06_malformed_last_event_not_mapping_refused():
    # FAULT INJECTION: last_event — список (не Mapping).
    instance, loop, events, carrier, sink = build_contour(bar_count=2)
    assert not sink((events[0],)).has_failures
    event_a = market_event(event_id="audit-d6", sequence_number=2)
    outcome_a = loop.run((event_a,)).outcomes[0]
    assert outcome_a.accepted is True
    doctored_state(instance, last_event=["event_id", "x"])
    before = contour_state(carrier, instance)
    expect_refusal(carrier, instance, before, event_a, outcome_a,
                   code=WITNESS_CODE)


def test_d07_runtime_cursor_ahead_refused():
    # Курсор экземпляра опережает наблюдаемое событие: обработаны 1..3,
    # observe события seq 2 (НАСТОЯЩИЙ outcome, снятый при первом
    # прогоне) — last_event уже принадлежит событию 3: witness отказывает.
    instance, loop, events, carrier, sink = build_contour(bar_count=2)
    assert not sink((events[0],)).has_failures
    event_a = market_event(event_id="audit-d7a", sequence_number=2)
    event_c = market_event(event_id="audit-d7c", sequence_number=3,
                           price=130.0)
    outcome_a = loop.run((event_a,)).outcomes[0]
    assert outcome_a.accepted is True                   # настоящий исход A
    assert loop.run((event_c,)).outcomes[0].accepted    # runtime ушёл на 3
    before = contour_state(carrier, instance)
    expect_refusal(carrier, instance, before, event_a, outcome_a,
                   code=WITNESS_CODE)


def test_d07b_events_processed_mismatch_fault_injected_refused():
    # FAULT INJECTION: last_event принадлежит событию A (поля совпадают),
    # но events_processed завышен (3 != 2) — отдельный слой witness'а.
    instance, loop, events, carrier, sink = build_contour(bar_count=2)
    assert not sink((events[0],)).has_failures
    event_a = market_event(event_id="audit-d7b", sequence_number=2)
    outcome_a = loop.run((event_a,)).outcomes[0]
    assert outcome_a.accepted is True
    doctored_state(instance, events_processed=3)
    before = contour_state(carrier, instance)
    expect_refusal(carrier, instance, before, event_a, outcome_a,
                   code=WITNESS_CODE, fragment="events_processed")


def test_d08_reobserve_already_observed_event_refused():
    # Повторное observe уже закоммиченного события: непрерывность контура.
    instance, loop, events, carrier, sink = build_contour(bar_count=2)
    assert not sink((events[0],)).has_failures
    before = contour_state(carrier, instance)
    outcome = loop.run((events[0],)).outcomes[0]        # дубликат: H3 отклонит
    assert outcome.accepted is False
    expect_refusal(carrier, instance, before, events[0], outcome,
                   code="SINK_OUTCOME_SHAPE_INVALID")
    # Повторное observe последнего закоммиченного с сохранением seq:
    # sequence_number(1) != events_processed(1)+1 -> continuity refusal.
    event_dup = substitute(events[0], event_time=LATER_TIME)
    outcome_dup = loop.run((event_dup,)).outcomes[0]
    assert outcome_dup.accepted is False
    expect_refusal(carrier, instance, before, event_dup, outcome_dup,
                   code="SINK_OUTCOME_SHAPE_INVALID")


def test_d09_retry_after_refusal_still_refused(nonbar_window):
    # Повторная попытка observe той же подмены после отказа — отказ
    # воспроизводим, состояние неизменно дважды.
    env = nonbar_window
    forged = substitute(env["event_a"], event_time=LATER_TIME)
    before = contour_state(env["carrier"], env["instance"])
    expect_refusal(env["carrier"], env["instance"], before,
                   forged, env["outcome_a"], code=WITNESS_CODE)
    expect_refusal(env["carrier"], env["instance"], before,
                   forged, env["outcome_a"], code=WITNESS_CODE)


def test_d10_rejected_outcome_refused():
    # Отказанный исход (gap -> H3_REJECTED) не проходит observe.
    instance, loop, events, carrier, sink = build_contour(bar_count=2)
    assert not sink((events[0],)).has_failures
    gap = market_event(event_id="audit-gap", sequence_number=10)
    outcome_gap = loop.run((gap,)).outcomes[0]
    assert outcome_gap.accepted is False
    before = contour_state(carrier, instance)
    expect_refusal(carrier, instance, before, gap, outcome_gap,
                   code="SINK_OUTCOME_SHAPE_INVALID")


def test_d11_reset_outcome_refused():
    # kind="reset" (реальный DispatchOutcome) -> CONTOUR_RESET_NOT_SUPPORTED.
    instance, loop, events, carrier, sink = build_contour(bar_count=2)
    assert not sink((events[0],)).has_failures
    reset_outcome = DispatchOutcome(
        runtime_instance_id=instance.runtime_instance_id,
        accepted=True, kind="reset", state_version_after=1,
        stream_epoch_after=2, reason_code="OK", error=None)
    before = contour_state(carrier, instance)
    expect_refusal(carrier, instance, before, events[0], reset_outcome,
                   code="CONTOUR_RESET_NOT_SUPPORTED")


def test_d12_runtime_reset_then_observe_refused():
    # РЕАЛЬНЫЙ reset экземпляра (API reset()): курсор 0, last_event None;
    # observe следующего события -> typed refusal, состояние контура
    # не изменено (скрытое догоняющее продвижение отсутствует).
    instance, loop, events, carrier, sink = build_contour(bar_count=2)
    assert not sink((events[0],)).has_failures
    event_a = market_event(event_id="audit-d12", sequence_number=2)
    outcome_a = loop.run((event_a,)).outcomes[0]
    assert outcome_a.accepted is True
    instance.reset()
    assert instance.state_payload()["events_processed"] == 0
    before = contour_state(carrier, instance)
    with pytest.raises(CarrierIntegrationError):
        carrier.observe_accepted(event=event_a, outcome=outcome_a)
    assert_unchanged(carrier, instance, before)


# ==================================================================================
# F. BAR-РЕГРЕССИЯ (witness не ослабил BAR-защиту)
# ==================================================================================

def test_f01_bar_full_ohlcv_substitution_refused(bar_window):
    env = bar_window
    bar = dict(env["event_b"].payload["bar"])
    # Сдвиг всех пяти OHLCV на константу: геометрия H.3 сохраняется
    # (high-open=2, low=open-1, close=open+1), volume увеличен.
    tampered = {key: (value + 500.0 if key != "volume" else value + 10.0)
                for key, value in bar.items()}
    forged = substitute(env["event_b"], payload_override={"bar": tampered})
    before = contour_state(env["carrier"], env["instance"])
    expect_refusal(env["carrier"], env["instance"], before,
                   forged, env["outcome_b"], code=WITNESS_CODE)


def test_f02_bar_high_only_substitution_refused(bar_window):
    env = bar_window
    bar = dict(env["event_b"].payload["bar"])
    tampered = dict(bar)
    tampered["high"] = bar["high"] + 0.4   # high >= max(open, close): OK
    forged = substitute(env["event_b"], payload_override={"bar": tampered})
    before = contour_state(env["carrier"], env["instance"])
    expect_refusal(env["carrier"], env["instance"], before,
                   forged, env["outcome_b"], code=WITNESS_CODE,
                   fragment="'high'")


def test_f03_foreign_certificate_outcome_refused(bar_window):
    # Чужой сертификат: outcome ДРУГОГО реально обработанного бара (seq 3)
    # при observe бара 2 — trace-связка отказывает.
    env = bar_window
    outcome_c = env["loop"].run((env["events"][2],)).outcomes[0]
    assert outcome_c.accepted is True
    before = contour_state(env["carrier"], env["instance"])
    expect_refusal(env["carrier"], env["instance"], before,
                   env["event_b"], outcome_c)


def test_f04_direct_parity_construction_refused():
    # Публичный конструктор наблюдения закрыт: без токена доверия —
    # PARITY_TRUST_TOKEN_INVALID (обход witness через прямой билд невозможен).
    with pytest.raises(CarrierIntegrationError) as exc_info:
        AcceptedBarParity(
            trust=None, event_id="x", sequence_number=1,
            runtime_instance_id="rti", execution_run_id="run",
            instrument_id="inst", stream_epoch=1,
            open=1.0, high=2.0, low=0.5, close=1.5, volume=10.0)
    assert exc_info.value.reason_code == "PARITY_TRUST_TOKEN_INVALID"
    with pytest.raises(CarrierIntegrationError):
        AcceptedBarParity(
            trust=object(), event_id="x", sequence_number=1,
            runtime_instance_id="rti", execution_run_id="run",
            instrument_id="inst", stream_epoch=1,
            open=1.0, high=2.0, low=0.5, close=1.5, volume=10.0)


def test_f05_correlation_without_report_refused():
    # Альтернативный путь (корреляция) fail-closed: без настоящего
    # DELIVERED-отчёта корреляция отказывает typed refusal; состояние
    # контура (журнал/сертификаты) не изменяется.
    instance, loop, events, carrier, sink = build_contour(bar_count=2)
    for event in events:
        assert not sink((event,)).has_failures
    before = contour_state(carrier, instance)
    with pytest.raises(CarrierIntegrationError):
        correlate_delivery_report(
            certificates=tuple(carrier.certification_log),
            carrier=carrier, report=None, parity_records=None)
    assert_unchanged(carrier, instance, before)


def test_f06_carrier_protected_attrs_guard():
    # Прямая перезапись лент/состояния контура обычным присваиванием
    # отказывает (Correction 03R: охрана __setattr__).
    instance, loop, events, carrier, sink = build_contour(bar_count=2)
    assert not sink((events[0],)).has_failures
    before = contour_state(carrier, instance)
    for attr, value in (("_certificates", ()), ("_parity", ()),
                        ("_state", None), ("_document", None),
                        ("_instance", None)):
        with pytest.raises(AttributeError):
            setattr(carrier, attr, value)
    assert_unchanged(carrier, instance, before)


# ==================================================================================
# G. НЕЗАВИСИМАЯ ПРОВЕРКА ОСТАТОЧНЫХ ГРАНИЦ (результаты для FINDINGS)
# ==================================================================================

def test_g01_nonbar_payload_substitution_witness_visibility(nonbar_window):
    """G-01 (проверка остаточной границы): подмена ТОЛЬКО payload
    (price) не-барного события при идентичных пяти журнальных полях и
    курсоре. Witness связывает ЖУРНАЛЬНЫЕ поля (их five в last_event)
    и НЕ связывает payload не-барного события — потенциальная
    недекларированная граница B-5 для не-барных payload."""
    env = nonbar_window
    # Контроль: исходный payload A — цена 123.5.
    assert env["event_a"].payload["price"] == 123.5
    forged = substitute(env["event_a"], payload_override={"price": 999.0})
    assert forged.event_id == env["event_a"].event_id
    assert forged.event_type == env["event_a"].event_type
    assert forged.event_time == env["event_a"].event_time
    assert forged.sequence_number == env["event_a"].sequence_number
    assert forged.source == env["event_a"].source
    assert forged.payload["price"] == 999.0
    result = env["carrier"].observe_accepted(event=forged,
                                             outcome=env["outcome_a"])
    assert result is None  # подмена payload ПРОШЛА witness (граница)
    committed_price = env["carrier"].state_payload()["last_price"]
    # Зеркало carrier зафиксировало ПОДМЕНЁННУЮ цену, тогда как
    # состояние экземпляра H.3 хранит цену реально обработанного A.
    instance_price = env["instance"].state_payload()["last_price"]
    print(f"\nG-01: carrier last_price={committed_price!r}; "
          f"instance last_price={instance_price!r}")
    assert committed_price == 999.0
    assert instance_price == 123.5
    # Расхождение зеркала не детектируется witness'ом: witness читает
    # только last_event/events_processed, last_price не сверяется.


def test_g02_bar_payload_substitution_still_refused(bar_window):
    """G-02 (контроль асимметрии): та же атака на BAR_CLOSED остаётся
    закрытой (last_bar связывает payload по пяти OHLCV)."""
    env = bar_window
    bar = dict(env["event_b"].payload["bar"])
    tampered = dict(bar)
    tampered["volume"] = bar["volume"] + 1.0
    forged = substitute(env["event_b"], payload_override={"bar": tampered})
    before = contour_state(env["carrier"], env["instance"])
    expect_refusal(env["carrier"], env["instance"], before,
                   forged, env["outcome_b"], code=WITNESS_CODE)
