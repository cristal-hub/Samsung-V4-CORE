# historical_engine/tests/test_stage_f1_correction03r1_nonbar_witness.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE F1. CORRECTION 03R.1.
# NON-BAR RUNTIME WITNESS: ПОЛНАЯ связка пяти журнальных полей last_event.
#
# ДЕФЕКТ CORRECTION 03R (задание 03R.1): _verify_runtime_witness для
# не-барных событий сверяла last_event ТОЛЬКО по event_id и
# sequence_number. H.3 RuntimeState.with_committed_event формирует
# last_event из ПЯТИ полей (event_id, event_type, event_time,
# sequence_number, source — state.py) — подмена event_type/event_time/
# source при совпадающих event_id/sequence_number не детектировалась
# witness'ом (для не-барных событий сертификация не вызывается, и
# witness — ЕДИНСТВЕННЫЙ слой payload-side связки).
#
# ИСПРАВЛЕНИЕ 03R.1 (carrier_integration.py): witness обязателен по
# ВСЕМ ПЯТИ полям для ЛЮБОГО наблюдаемого события (не-барного и
# барного); расхождение любого поля — typed refusal
# PARITY_RUNTIME_WITNESS_MISMATCH с именем поля и обоими значениями.
# Проверка BAR_CLOSED (last_bar == payload["bar"] по пяти OHLCV)
# сохранена без ухудшения.
#
# ТРЕБОВАНИЯ К ТЕСТАМ (§5 задания): каждая атака проходит через
# ШТАТНУЮ публичную границу observe_accepted (никаких подмен
# внутренних объектов); свидетельство стороны runtime — РЕАЛЬНАЯ
# обработка (loop.run -> dispatcher -> process_event, настоящий
# DispatchOutcome); каждый негатив проверяет typed refusal И
# побитовую неизменность состояния контура (state_sha256 + ленты).

from __future__ import annotations

from types import SimpleNamespace

import pytest

from historical_engine.carrier_integration import (
    BarProgressionCarrierRuntime,
    CarrierIntegrationError,
    CertifiedProgressionSink,
)
from strategy_runtime.events import RuntimeEvent

from stage_f1_fixtures import (
    DEFAULT_RUN_ID,
    anchor_of_first_event,
    assemble_f1_instance,
    make_bar_source,
    make_f1_loop,
)

MARKET_TIME = "2026-01-05T10:12:30Z"
LATER_TIME = "2026-01-05T10:17:30Z"
SOURCE = "stage_f1_fixture"
FORGED_SOURCE = "stage_f1_forge"


def carrier_digest(carrier) -> tuple:
    """Детерминированный отпечаток состояния контура и лент."""
    return (carrier.state_sha256(),
            tuple(item.as_jsonable() for item in
                  carrier.certification_log),
            tuple(item.as_dict() for item in carrier.parity_log))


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
        "execution_run_id": DEFAULT_RUN_ID,
        "stream_epoch": 1,
    })


@pytest.fixture()
def nonbar_env():
    """РЕАЛЬНЫЙ контур с окном на не-барном событии: бар 1 наблюдён
    sink'ом (контур на 1), рыночное событие A (seq 2) РЕАЛЬНО
    обработано экземпляром БЕЗ observe (окно) — настоящий outcome."""
    instance = assemble_f1_instance()
    loop = make_f1_loop(instance)
    _src, events = make_bar_source(bar_count=2)
    carrier = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_r1", instance=instance,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(events))
    sink = CertifiedProgressionSink(event_loop=loop, carriers={
        instance.runtime_instance_id: carrier})
    assert not sink((events[0],)).has_failures  # контур на 1
    event_a = market_event(event_id="market-a-r1", sequence_number=2)
    outcome_a = loop.run((event_a,)).outcomes[0]
    assert outcome_a.accepted is True
    return SimpleNamespace(instance=instance, loop=loop, events=events,
                           carrier=carrier, sink=sink,
                           event_a=event_a, outcome_a=outcome_a)


def substitute(base: RuntimeEvent, **overrides) -> RuntimeEvent:
    """Событие-подмена B: копия A с подменой РОВНО указанных полей
    (сборка штатным from_mapping H.3 — валидное событие)."""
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
    if payload_override is not None:
        mapping["payload"] = payload_override
    return RuntimeEvent.from_mapping(mapping)


# ======================================================================================
# RT-01: подмена event_type (event_id/sequence/time/source одинаковы)
# ======================================================================================

def test_rt01_nonbar_event_type_substitution_refused(nonbar_env):
    """RT-01: B отличается от реально обработанного A РОВНО
    event_type (MARKET_DATA_UPDATE -> SESSION_STARTED) при одинаковых
    event_id/sequence_number/event_time/source. Correction 03R
    пропускала бы такую подмену (проверялись только event_id+sequence);
    03R.1 отказывает по полю 'event_type'; состояние контура побитово
    не изменяется (журнал/сертификаты/курсор)."""
    env = nonbar_env
    forged = RuntimeEvent.from_mapping({
        "event_id": env.event_a.event_id,
        "event_type": "SESSION_STARTED",
        "instrument_id": env.event_a.instrument_id,
        "event_time": env.event_a.event_time,
        "sequence_number": env.event_a.sequence_number,
        "payload": {},
        "source": env.event_a.source,
        "execution_run_id": env.event_a.execution_run_id,
        "stream_epoch": env.event_a.stream_epoch,
    })
    assert forged.event_id == env.event_a.event_id
    assert forged.sequence_number == env.event_a.sequence_number
    assert forged.event_time == env.event_a.event_time
    assert forged.source == env.event_a.source
    assert forged.event_type.value == "SESSION_STARTED"
    before = carrier_digest(env.carrier)
    with pytest.raises(CarrierIntegrationError) as exc_info:
        env.carrier.observe_accepted(event=forged, outcome=env.outcome_a)
    assert exc_info.value.reason_code == "PARITY_RUNTIME_WITNESS_MISMATCH"
    assert "'event_type'" in str(exc_info.value)
    assert carrier_digest(env.carrier) == before


# ======================================================================================
# RT-02: подмена event_time
# ======================================================================================

def test_rt02_nonbar_event_time_substitution_refused(nonbar_env):
    """RT-02: B отличается РОВНО event_time (позднее время) при
    одинаковых event_id/sequence/event_type/source. Сертификация для
    не-барных не вызывается — witness единственный слой связки:
    отказ по 'event_time'; состояние побитово не изменяется."""
    env = nonbar_env
    forged = substitute(env.event_a, event_time=LATER_TIME)
    assert forged.event_time != env.event_a.event_time
    assert forged.event_id == env.event_a.event_id
    assert forged.sequence_number == env.event_a.sequence_number
    assert forged.source == env.event_a.source
    before = carrier_digest(env.carrier)
    with pytest.raises(CarrierIntegrationError) as exc_info:
        env.carrier.observe_accepted(event=forged, outcome=env.outcome_a)
    assert exc_info.value.reason_code == "PARITY_RUNTIME_WITNESS_MISMATCH"
    assert "'event_time'" in str(exc_info.value)
    assert carrier_digest(env.carrier) == before


# ======================================================================================
# RT-03: подмена source
# ======================================================================================

def test_rt03_nonbar_source_substitution_refused(nonbar_env):
    """RT-03: B отличается РОВНО source при одинаковых
    event_id/sequence/event_type/event_time. Отказ по 'source';
    состояние побитово не изменяется."""
    env = nonbar_env
    forged = substitute(env.event_a, source=FORGED_SOURCE)
    assert forged.source != env.event_a.source
    assert forged.event_id == env.event_a.event_id
    assert forged.sequence_number == env.event_a.sequence_number
    before = carrier_digest(env.carrier)
    with pytest.raises(CarrierIntegrationError) as exc_info:
        env.carrier.observe_accepted(event=forged, outcome=env.outcome_a)
    assert exc_info.value.reason_code == "PARITY_RUNTIME_WITNESS_MISMATCH"
    assert "'source'" in str(exc_info.value)
    assert carrier_digest(env.carrier) == before


# ======================================================================================
# RT-04: positive control — подлинное событие проходит
# ======================================================================================

def test_rt04_nonbar_genuine_observe_accepted(nonbar_env):
    """RT-04 (positive control): РЕАЛЬНОЕ событие A с ЕГО настоящим
    outcome проходит witness по всем пяти полям; контур коммитит
    (курсор 2); ленты сертификации/parity НЕ расширяются (не-барное
    событие — контракт None)."""
    env = nonbar_env
    result = env.carrier.observe_accepted(event=env.event_a,
                                          outcome=env.outcome_a)
    assert result is None  # контракт не-барного observe
    assert env.carrier.state_payload()["events_processed"] == 2
    assert len(env.carrier.certification_log) == 1
    assert len(env.carrier.parity_log) == 1


# ======================================================================================
# RT-05: field-by-field матрица — все пять полей last_event
# ======================================================================================

def test_rt05_nonbar_matrix_event_id_substitution_refused(nonbar_env):
    """RT-05 (1/5): подмена event_id при одинаковых остальных четырёх
    полях. Слой: witness (сертификация для не-барных не вызывается).
    Перекрёстная ссылка: подмена event_id у не-барного события в
    сценарии с другим payload —
    test_stage_f1_correction03r_trusted_parity.py::
    test_c03r_non_bar_substitution_refused_by_witness."""
    env = nonbar_env
    forged = substitute(env.event_a, event_id="market-forged-r1")
    assert forged.sequence_number == env.event_a.sequence_number
    assert forged.event_time == env.event_a.event_time
    assert forged.source == env.event_a.source
    before = carrier_digest(env.carrier)
    with pytest.raises(CarrierIntegrationError) as exc_info:
        env.carrier.observe_accepted(event=forged, outcome=env.outcome_a)
    assert exc_info.value.reason_code == "PARITY_RUNTIME_WITNESS_MISMATCH"
    assert "'event_id'" in str(exc_info.value)
    assert carrier_digest(env.carrier) == before


def test_rt05_nonbar_matrix_event_type_time_source_refused(nonbar_env):
    """RT-05 (2-4/5): свёрнутая матрица event_type/event_time/source —
    контролируемое несовпадение РОВНО ОДНОГО поля (те же атаки, что
    RT-01/RT-02/RT-03, в матричной форме). Позитивное совпадение всех
    полей — RT-04. Ссылки: RT-01, RT-02, RT-03."""
    env = nonbar_env
    cases = (
        ("event_type", RuntimeEvent.from_mapping({
            "event_id": env.event_a.event_id,
            "event_type": "SESSION_STARTED",
            "instrument_id": env.event_a.instrument_id,
            "event_time": env.event_a.event_time,
            "sequence_number": env.event_a.sequence_number,
            "payload": {},
            "source": env.event_a.source,
            "execution_run_id": env.event_a.execution_run_id,
            "stream_epoch": env.event_a.stream_epoch,
        })),
        ("event_time", substitute(env.event_a, event_time=LATER_TIME)),
        ("source", substitute(env.event_a, source=FORGED_SOURCE)),
    )
    for field, forged in cases:
        before = carrier_digest(env.carrier)
        with pytest.raises(CarrierIntegrationError) as exc_info:
            env.carrier.observe_accepted(event=forged,
                                         outcome=env.outcome_a)
        assert exc_info.value.reason_code == \
            "PARITY_RUNTIME_WITNESS_MISMATCH"
        assert f"'{field}'" in str(exc_info.value)
        assert carrier_digest(env.carrier) == before


def test_rt05_nonbar_matrix_sequence_number_refused(nonbar_env):
    """RT-05 (5/5): подмена sequence_number при одинаковых остальных
    ЧЕТЫРЁХ полях (B = A с sequence_number+1). Курсор контура уже на 2
    (A наблюдена штатно) — непрерывность проходит (N+1 == cursor+1),
    witness обязан отказать по 'sequence_number': identical identity
    не позволяет обойти проверку sequence. Побочная проверка: обычный
    вариант «курсор позади» отсекается слоем непрерывности (RT-07)."""
    env = nonbar_env
    # Штатное наблюдение A (курсор контура 1 -> 2).
    assert env.carrier.observe_accepted(event=env.event_a,
                                        outcome=env.outcome_a) is None
    after_legit = carrier_digest(env.carrier)
    forged = substitute(env.event_a,
                        sequence_number=env.event_a.sequence_number + 1)
    assert forged.event_id == env.event_a.event_id
    assert forged.event_time == env.event_a.event_time
    assert forged.source == env.event_a.source
    assert forged.sequence_number != env.event_a.sequence_number
    with pytest.raises(CarrierIntegrationError) as exc_info:
        env.carrier.observe_accepted(event=forged, outcome=env.outcome_a)
    assert exc_info.value.reason_code == "PARITY_RUNTIME_WITNESS_MISMATCH"
    assert "'sequence_number'" in str(exc_info.value)
    assert carrier_digest(env.carrier) == after_legit


# ======================================================================================
# RT-06: malformed/missing last_event — fail-closed (без изменения H.3)
# ======================================================================================

def test_rt06_nonbar_missing_last_event_after_reset(nonbar_env):
    """RT-06 (a): отсутствие last_event при живом состоянии — штатный
    reset() экземпляра (публичное средство H.3: trace сохраняется,
    накопленное состояние теряется). observe РЕАЛЬНОГО события с его
    настоящим outcome — fail-closed отказ 'без last_event'; состояние
    контура побитово не изменяется."""
    env = nonbar_env
    env.instance.reset()
    before = carrier_digest(env.carrier)
    with pytest.raises(CarrierIntegrationError) as exc_info:
        env.carrier.observe_accepted(event=env.event_a,
                                     outcome=env.outcome_a)
    assert exc_info.value.reason_code == "PARITY_RUNTIME_WITNESS_MISMATCH"
    assert "last_event" in str(exc_info.value)
    assert carrier_digest(env.carrier) == before


def test_rt06_nonbar_missing_committed_state(nonbar_env):
    """RT-06 (b): инкарнация с той же детерминированной identity-строкой
    runtime_instance_id (перезапускаемый генератор фикстуры) БЕЗ НИ
    ОДНОГО коммита (last_event отсутствует): outcome настоящего прогона
    другой инкарнации с совпадающим rti НЕ проходит — witness отказывает
    fail-closed ('committed-состояние без last_event'). Отличие от
    RT-06(a): там коммиты БЫЛИ и сброшены reset(); здесь инкарнация
    никогда ничего не коммитила — outcome-арбитраж между инкарнациями
    невозможен. Сборка — только публичные средства; состояние контура
    побитово не изменяется."""
    instance_2 = assemble_f1_instance()
    assert instance_2.runtime_instance_id == \
        nonbar_env.instance.runtime_instance_id
    assert instance_2.state_payload()["events_processed"] == 0
    assert instance_2.state_payload()["last_event"] is None
    _src, events = make_bar_source(bar_count=1)
    fresh_carrier = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_r1_fresh",
        instance=instance_2, stream_epoch=1,
        opened_event_anchor=anchor_of_first_event(events))
    event_first = market_event(event_id="market-first-r1",
                               sequence_number=1)
    before = carrier_digest(fresh_carrier)
    with pytest.raises(CarrierIntegrationError) as exc_info:
        fresh_carrier.observe_accepted(event=event_first,
                                       outcome=nonbar_env.outcome_a)
    assert exc_info.value.reason_code == "PARITY_RUNTIME_WITNESS_MISMATCH"
    assert "last_event" in str(exc_info.value)
    assert carrier_digest(fresh_carrier) == before


# ======================================================================================
# RT-07: не-барные cursor/events_processed — identity не обходит курсор
# ======================================================================================

def test_rt07_nonbar_continuity_cursor_refused(nonbar_env):
    """RT-07 (a): ПОДЛИННОЕ событие с настоящим outcome при КУРСORE
    контура позади (не-барное событие обработано, но предшествующие
    события не наблюдены) — слой непрерывности отказывает ДО witness'а;
    «правильная» идентичность не обходит курсор. Состояние побитово
    не изменяется."""
    env = nonbar_env  # контур на 1, событие A имеет seq 2 (== cursor+1):
    # для проверки отказа поднимаем окно: РЕАЛЬНО обрабатываем событие
    # seq 3 (A2) без observe, после чего наблюдаем ПОДЛИННОЕ A2 при
    # курсоре 1: continuity 3 != 2 -> отказ непрерывности.
    event_a2 = market_event(event_id="market-a2-r1", sequence_number=3,
                            event_time=LATER_TIME)
    outcome_a2 = env.loop.run((event_a2,)).outcomes[0]
    assert outcome_a2.accepted is True
    before = carrier_digest(env.carrier)
    with pytest.raises(CarrierIntegrationError) as exc_info:
        env.carrier.observe_accepted(event=event_a2, outcome=outcome_a2)
    assert exc_info.value.reason_code == \
        "CONTOUR_SEQUENCE_CONTINUITY_MISMATCH"
    assert carrier_digest(env.carrier) == before


def test_rt07_nonbar_stale_witness_same_identity_family(nonbar_env):
    """RT-07 (b): экземпляр ушёл вперёд (A2 закоммичен после A1), контур
    в окне на 1: наблюдение ПОДЛИННОГО A1 (seq 2, continuity проходит)
    отказывается witness'ом — last_event уже A2 (другое событие);
    идентичность A1 не позволяет «наблюдать задним числом». Состояние
    побитово не изменяется."""
    env = nonbar_env
    event_a2 = market_event(event_id="market-a2-r1", sequence_number=3,
                            event_time=LATER_TIME)
    env.loop.run((event_a2,)).outcomes[0]
    assert env.instance.state_payload()["last_event"]["event_id"] == \
        event_a2.event_id
    before = carrier_digest(env.carrier)
    with pytest.raises(CarrierIntegrationError) as exc_info:
        env.carrier.observe_accepted(event=env.event_a,
                                     outcome=env.outcome_a)
    assert exc_info.value.reason_code == "PARITY_RUNTIME_WITNESS_MISMATCH"
    assert "'event_id'" in str(exc_info.value)
    assert carrier_digest(env.carrier) == before


# ======================================================================================
# 03R.1 regression guard: BAR_CLOSED проверка не ухудшена
# ======================================================================================

def test_rt01_bar_payload_check_preserved_after_5field_bind(nonbar_env):
    """REGRESSION GUARD (§3 задания): усиление связки last_event не
    ухудшило BAR_CLOSED-проверку: подмена payload бара при
    полностью совпадающих пяти журнальных полях по-прежнему
    отказывается witness'ом по OHLCV-полю (позиция: связка полей
    проходит, отказ на last_bar)."""
    env = nonbar_env
    env.carrier.observe_accepted(event=env.event_a,
                                 outcome=env.outcome_a)  # окно закрыто
    _src, events = make_bar_source(bar_count=3)
    real = events[2]
    # Бар с временой меткой ПОЗЖЕ последнего коммита (market 10:12:30):
    # H.3 требует неубывающий временной порядок (OutOfOrderEvent иначе).
    forged_source_bar = dict(real.payload["bar"])
    bar_event = RuntimeEvent.from_mapping({
        "event_id": real.event_id,
        "event_type": "BAR_CLOSED",
        "instrument_id": real.instrument_id,
        "event_time": "2026-01-05T10:15:00Z",
        "sequence_number": real.sequence_number,
        "payload": {"bar": forged_source_bar},
        "source": real.source,
        "execution_run_id": real.execution_run_id,
        "stream_epoch": real.stream_epoch,
    })
    outcome = env.loop.run((bar_event,)).outcomes[0]
    assert outcome.accepted is True
    forged_bar = dict(bar_event.payload["bar"])
    forged_bar["volume"] = forged_bar["volume"] + 5000.0
    forged = RuntimeEvent.from_mapping({
        "event_id": bar_event.event_id,
        "event_type": bar_event.event_type.value,
        "instrument_id": bar_event.instrument_id,
        "event_time": bar_event.event_time,
        "sequence_number": bar_event.sequence_number,
        "payload": {"bar": forged_bar},
        "source": bar_event.source,
        "execution_run_id": bar_event.execution_run_id,
        "stream_epoch": bar_event.stream_epoch,
    })
    before = carrier_digest(env.carrier)
    with pytest.raises(CarrierIntegrationError) as exc_info:
        env.carrier.observe_accepted(event=forged, outcome=outcome)
    assert exc_info.value.reason_code == "PARITY_RUNTIME_WITNESS_MISMATCH"
    assert "'volume'" in str(exc_info.value)
    assert carrier_digest(env.carrier) == before
    # Подлинное событие наблюдается штатно (fail-closed без blockage).
    assert env.carrier.observe_accepted(event=bar_event,
                                        outcome=outcome) is not None
