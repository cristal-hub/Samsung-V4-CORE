# historical_engine/tests/test_stage_f1_correction02_payload_parity.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE F1. CORRECTION 02.
# PAYLOAD PARITY: доказательство содержательного паритета OHLCV между
# ПРИНЯТЫМ runtime событием и записью DeliveryReport (НОВЫЙ файл —
# прежние F1-тесты не изменены ни одной строкой, кроме двух вызовов
# correlate_delivery_report, адаптированных к УСИЛЕННОМУ контракту
# корреляции: parity-наблюдения payload обязательны; intent этих
# тестов сохранён, адаптация задокументирована в комментарии на месте
# и в HE_P16_STAGE_F1_CORRECTION_02_REPORT.md).
#
# ЦЕПОЧКА ДОКАЗАТЕЛЬСТВА (шапка carrier_integration.py, аудит
# HE_P16_STAGE_F1_CORRECTION_02_PAYLOAD_PARITY_AUDIT.md):
#   RuntimeEvent frozen + payload deep-frozen (H.3) -> драйвер снимает
#   OHLCV записи отчёта из payload ТОГО ЖЕ объекта события плана и
#   передаёт РОВНО ЭТОТ объект sink'у -> loop/dispatcher/process_event
#   принимают объект как есть -> DispatchOutcome привязан к событию
#   полным набором журнальных полей -> parity-наблюдение снимается в
#   observe_accepted ПОСЛЕ успешного исхода из ТОГО ЖЕ замороженного
#   payload -> корреляция сравнивает ВСЕ ПЯТЬ OHLCV-полей записи
#   отчёта с наблюдением (строго, без округления/допусков/нормализации).
#
# ЧТО ДОКАЗЫВАЮТ ТЕСТЫ (требование Correction 02: «тесты проверяют
# именно содержимое принятого события, а не два независимых источника
# с одинаковыми метаданными»):
#   * позитив: на РЕАЛЬНОМ прогоне parity VERIFIED; наблюдение 1:1 с
#     лентой сертификации; значения наблюдения == payload принятых
#     событий == last_bar в committed-состоянии ЭКЗЕМПЛЯРА (публичное
#     свидетельство стороны runtime) == last_bar контейнера контура;
#   * негатив per-field: изменение РОВНО ОДНОГО OHLCV-поля записи
#     отчёта (open/high/low/close/volume) ловится CORRELATION_PAYLOAD_
#     MISMATCH — если бы сравнение не читало содержимое, эти тесты
#     падали бы отсутствием отказа;
#   * «одинаковые метаданные при различном OHLCV»: подменная запись
#     собирается из РЕАЛЬНОГО RuntimeEvent с ТОЧНО теми же метаданными
#     (event_id детерминирован identity потока + sequence_number —
#     fixtures), но другим валидным payload — детектится по содержимому;
#   * некорректные значения записи отчёта (bool/NaN/Inf/не-число) —
#     отказ без сравнения (строгая обработка);
#   * missing/malformed payload: defensive-слой захвата отказает
#     PARITY_PAYLOAD_INVALID (штатным валидатором H.3 — тем же, что
#     на сборке события); отдельным тестом доказано, что RuntimeEvent
#     с malformed payload НЕ СОБИРАЕТСЯ H.3 в принципе (поэтому в
#     реальной операции захват никогда не видит некорректный payload —
#     защитная глубина, не маскировка);
#   * coverage: неполная/перепутанная лента наблюдений — fail-closed
#     CORRELATION_PARITY_COVERAGE_MISMATCH («частичный parity»
#     невозможен); после restore лента сегмента пуста — явная
#     конкатенация лент сегментов владельцем (те же правила, что для
#     сертификатов);
#   * мульти-сегментный рестарт: окно коммитов -> согласованная пара
#     -> рестарт -> повторная доставка: parity коррелирует по
#     конкатенированным лентам; подмена payload в любом сегменте
#     ловится.

from __future__ import annotations

import dataclasses
from types import SimpleNamespace

import pytest

from historical_engine.carrier_integration import (
    AcceptedBarParity,
    BarProgressionCarrierRuntime,
    CarrierIntegrationError,
    CertifiedProgressionSink,
    CorrelationMismatchError,
    correlate_delivery_report,
)
from historical_engine.clock import SimulationClock
from historical_engine.event_driver import DeliveryRecord, \
    HistoricalEventDriver
from runtime_orchestration import InstrumentDirectory
from stage_f1_fixtures import (
    DEFAULT_RUN_ID,
    FIGI,
    INSTRUMENT_ID,
    TICKER,
    anchor_of_first_event,
    assemble_f1_driver,
    assemble_f1_instance,
    build_f1_dataset,
    make_bar_source,
    make_f1_loop,
)

PARITY_FIELDS = ("open", "high", "low", "close", "volume")


# --- локальный РЕАЛЬНО доставленный прогон (прецедент delivered) -----------------------

@pytest.fixture()
def delivered(tmp_path):
    """РЕАЛЬНО доставленный прогон: driver + carrier + DELIVERED отчёт."""
    driver, carrier, instance = assemble_f1_driver(
        build_f1_dataset(tmp_path, rows=5), bar_count=5)
    report = driver.run()
    assert report.status == "DELIVERED"
    return SimpleNamespace(driver=driver, carrier=carrier,
                           instance=instance, report=report)


# ======================================================================================
# ПОЗИТИВ: parity на реальном прогоне + четыре независимых свидетельства
# ======================================================================================

def test_c02_parity_real_run_verified_four_witnesses(tmp_path):
    """РЕАЛЬНЫЙ прогон: parity VERIFIED; лента наблюдений 1:1 с лентой
    сертификации и записями отчёта; значения наблюдений == OHLCV
    записей отчёта == payload принятых событий == last_bar
    committed-состояния ЭКЗЕМПЛЯРА (публичное свидетельство стороны
    runtime, instance.py:497-500) == last_bar контейнера контура."""
    driver, carrier, instance = assemble_f1_driver(
        build_f1_dataset(tmp_path), bar_count=6)
    report = driver.run()
    assert report.status == "DELIVERED"
    assert report.delivered_count == 6
    _source, events = make_bar_source(bar_count=6)

    parity = carrier.parity_log
    assert len(parity) == len(carrier.certification_log) == 6

    summary = correlate_delivery_report(
        certificates=carrier.certification_log, carrier=carrier,
        report=report)
    assert summary["status"] == "CORRELATED"
    # parity объявлен ТОЛЬКО потому, что сравнение всех полей всех
    # позиций фактически выполнено (иначе — CorrelationMismatchError).
    assert summary["payload_parity"] == "VERIFIED"
    assert summary["parity_observation_count"] == 6
    assert summary["parity_fields_compared"] == 5 * 6

    # (1) наблюдение == запись отчёта (все пять полей, позиционно).
    for observation, record in zip(parity, report.events):
        assert observation.event_id == record.event_id
        assert observation.sequence_number == record.sequence_number
        for field in PARITY_FIELDS:
            assert getattr(observation, field) == getattr(record, field)
    # (2) наблюдение == payload ПРИНЯТОГО события (raw, без
    #     преобразований).
    for observation, event in zip(parity, events):
        assert observation.event_id == event.event_id
        bar = event.payload["bar"]
        for field in PARITY_FIELDS:
            assert getattr(observation, field) == bar[field]
    # (3) независимое свидетельство СТОРОНЫ RUNTIME: committed
    #     RuntimeState экземпляра хранит last_bar последнего принятого
    #     BAR_CLOSED (публичный state_payload()).
    live_last_bar = instance.state_payload()["last_bar"]
    last_observation = parity[-1]
    for field in PARITY_FIELDS:
        assert live_last_bar[field] == getattr(last_observation, field)
    # (4) контейнер контура (собственный RuntimeState) — то же
    #     значение.
    carrier_last_bar = carrier.state_payload()["last_bar"]
    for field in PARITY_FIELDS:
        assert carrier_last_bar[field] == getattr(last_observation, field)


def test_c02_parity_summary_deterministic_with_parity(delivered):
    """Сводка корреляции с parity детерминированна (два вызова —
    побитово один результат; поля parity в сводке стабильны)."""
    carrier = delivered.carrier
    one = correlate_delivery_report(
        certificates=carrier.certification_log, carrier=carrier,
        report=delivered.report)
    two = correlate_delivery_report(
        certificates=carrier.certification_log, carrier=carrier,
        report=delivered.report)
    assert one == two
    assert one["payload_parity"] == "VERIFIED"


def test_c02_parity_observation_immutable_and_raw(delivered):
    """Наблюдение иммутабельно (property, __slots__; запись —
    AttributeError) и хранит RAW значения payload (без округления/
    нормализации); eq/hash согласованы."""
    observation = delivered.carrier.parity_log[0]
    with pytest.raises(AttributeError):
        observation.open = 0.0
    with pytest.raises(AttributeError):
        observation.sequence_number = 99
    _source, events = make_bar_source(bar_count=5)
    bar = events[0].payload["bar"]
    for field in PARITY_FIELDS:
        assert getattr(observation, field) == bar[field]
    assert observation == delivered.carrier.parity_log[0]
    assert observation != delivered.carrier.parity_log[1]
    assert hash(observation) == hash(delivered.carrier.parity_log[0])
    assert "AcceptedBarParity" in repr(observation)


# ======================================================================================
# НЕГАТИВ per-field: изменение РОВНО ОДНОГО OHLCV-поля записи отчёта
# ======================================================================================

@pytest.mark.parametrize("field,value", [
    ("open", 123.456),
    ("high", 999.0),
    ("low", 1.5),
    ("close", 555.5),
    ("volume", 42.0),
])
def test_c02_parity_detects_single_field_tampering(delivered, field, value):
    """Payload parity читает СОДЕРЖИМОЕ: подмена РОВНО ОДНОГО OHLCV-
    поля одной записи отчёта (dataclasses.replace; метаданные нетронуты)
    -> CORRELATION_PAYLOAD_MISMATCH с именем поля и обоими значениями.
    Если бы корреляция сравнивала только метаданные, отказа бы не было."""
    records = list(delivered.report.events)
    position = 2
    records[position] = dataclasses.replace(records[position],
                                            **{field: value})
    forged_report = dataclasses.replace(delivered.report,
                                        events=tuple(records))
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=delivered.carrier.certification_log,
            carrier=delivered.carrier, report=forged_report)
    assert exc_info.value.reason_code == "CORRELATION_PAYLOAD_MISMATCH"
    assert f"'{field}'" in str(exc_info.value)


@pytest.mark.parametrize("field,value", [
    ("open", True),                 # bool вместо числа
    ("close", float("nan")),        # NaN
    ("volume", float("inf")),       # +Infinity
    ("low", float("-inf")),         # -Infinity
    ("high", "101.0"),              # строка вместо числа
])
def test_c02_parity_refuses_non_finite_and_non_numeric_record(
        delivered, field, value):
    """Некорректное значение записи отчёта (bool/NaN/±Inf/не-число) —
    отказ БЕЗ сравнения значений (строгая обработка; никакого
    приведения типов)."""
    records = list(delivered.report.events)
    records[1] = dataclasses.replace(records[1], **{field: value})
    forged_report = dataclasses.replace(delivered.report,
                                        events=tuple(records))
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=delivered.carrier.certification_log,
            carrier=delivered.carrier, report=forged_report)
    assert exc_info.value.reason_code == "CORRELATION_PAYLOAD_MISMATCH"


def test_c02_parity_same_metadata_different_ohlcv_detected(tmp_path):
    """«Одинаковые метаданные при различном OHLCV»: подменная запись
    строится из РЕАЛЬНОГО RuntimeEvent с ТОЧНО теми же метаданными
    (event_id детерминирован identity потока + sequence_number —
    fixtures; event_time/instrument/epoch совпадают), но другим
    ВАЛИДНЫМ payload. Детектится РОВНО по содержимому — это прямое
    доказательство, что тесты проверяют содержимое принятого события,
    а не два независимых источника с одинаковыми метаданными."""
    driver, carrier, instance = assemble_f1_driver(
        build_f1_dataset(tmp_path), bar_count=5)
    report = driver.run()
    assert report.status == "DELIVERED"
    victim = report.events[2]

    forged_event = RuntimeEvent_from_mapping({
        "event_id": victim.event_id,          # детерминированный event_id
        "event_type": "BAR_CLOSED",
        "instrument_id": victim.instrument_id,
        "event_time": victim.event_time,
        "sequence_number": victim.sequence_number,
        "payload": {"bar": {"open": 999.5, "high": 1001.5,
                            "low": 998.5, "close": 1000.5,
                            "volume": 777.7}},
        "source": "stage_f1_fixture",
        "execution_run_id": DEFAULT_RUN_ID,
        "stream_epoch": victim.stream_epoch,
    })
    bar = forged_event.payload["bar"]
    forged_record = DeliveryRecord(
        index=victim.index, event_id=forged_event.event_id,
        event_type=forged_event.event_type.value, figi=FIGI, ticker=TICKER,
        instrument_id=INSTRUMENT_ID, event_time=forged_event.event_time,
        sequence_number=forged_event.sequence_number,
        stream_epoch=forged_event.stream_epoch,
        open=bar["open"], high=bar["high"], low=bar["low"],
        close=bar["close"], volume=bar["volume"])
    # Метаданные побитово совпадают с жертвой; отличается ТОЛЬКО OHLCV.
    assert forged_record.event_id == victim.event_id
    assert forged_record.sequence_number == victim.sequence_number
    assert forged_record.instrument_id == victim.instrument_id
    assert forged_record.event_time == victim.event_time
    assert forged_record.stream_epoch == victim.stream_epoch
    assert forged_record.event_type == victim.event_type
    assert forged_record.open != victim.open

    records = list(report.events)
    records[2] = forged_record
    forged_report = dataclasses.replace(report, events=tuple(records))
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=carrier.certification_log, carrier=carrier,
            report=forged_report)
    assert exc_info.value.reason_code == "CORRELATION_PAYLOAD_MISMATCH"


def RuntimeEvent_from_mapping(mapping):
    """Штатная сборка RuntimeEvent (публичный контракт H.3) — обёртка
    для читаемости теста."""
    from strategy_runtime.events import RuntimeEvent
    return RuntimeEvent.from_mapping(mapping)


# ======================================================================================
# DEFENSIVE-СЛОЙ ЗАХВАТА: missing/malformed payload (PARITY_PAYLOAD_INVALID)
# ======================================================================================

def _capture(payload, *, event_id="bar_closed-c02-capture",
             sequence_number=1):
    """Вызов defensive-валидации payload ([FIXTURE]: defensive-глубина
    слоя захвата проверяется напрямую, т.к. H.3 запрещает сборку события
    с некорректным payload — см. следующий тест).

    [АДАПТАЦИЯ CORRECTION 03/03R, задокументирована: Correction 03
    добавила полное provenance из реальных объектов (event + outcome);
    Correction 03R ввела в самой фабрике _accepted_bar_parity типовые
    гварды RuntimeEvent/DispatchOutcome (повышение стоимости обхода
    T2.5), а defensive-валидация payload выделена в отдельную функцию
    _validated_parity_bar_values. Helper вызывает РОВНО её — смысл
    defensive-тестов (PARITY_PAYLOAD_INVALID на malformed payload)
    сохранён без изменения; типовые гварды фабрики проверяются тестами
    Correction 03R (SINK_EVENT_NOT_RUNTIME_EVENT /
    SINK_OUTCOME_SHAPE_INVALID).]"""
    from historical_engine import carrier_integration
    return carrier_integration._validated_parity_bar_values(
        event_id=event_id, payload=payload)


@pytest.mark.parametrize("payload", [
    {},                                              # payload без 'bar'
    {"bar": {"open": 1.0, "high": 2.0, "low": 0.5}},  # missing close/volume
    {"bar": {"open": True, "high": 2.0, "low": 0.5,
             "close": 1.5, "volume": 10.0}},          # bool цена
    {"bar": {"open": 1.0, "high": 2.0, "low": 0.5,
             "close": float("nan"), "volume": 10.0}},  # NaN
    {"bar": {"open": 1.0, "high": 2.0, "low": 0.5,
             "close": 1.5, "volume": float("inf")}},   # Inf volume
    {"bar": {"open": 3.0, "high": 2.0, "low": 0.5,
             "close": 1.5, "volume": 10.0}},           # OHLC-геометрия
    {"bar": {"open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5,
             "volume": 10.0, "adj": True}},            # неизвестный ключ
    {"bar": "not-a-mapping"},                          # не-отображение
])
def test_c02_parity_capture_refuses_missing_or_malformed_payload(payload):
    """DEFENSIVE-ГЛУБИНА захвата ([FIXTURE]): missing/malformed
    payload -> typed refusal PARITY_PAYLOAD_INVALID (валидация ШТАТНЫМ
    публичным валидатором H.3 validate_bar_payload + строгие числовые
    проверки). Никакого молчаливого пропуска/значения по умолчанию."""
    with pytest.raises(CarrierIntegrationError) as exc_info:
        _capture(payload)
    assert exc_info.value.reason_code == "PARITY_PAYLOAD_INVALID"


def test_c02_parity_h3_never_builds_malformed_bar_events():
    """ГРАНИЦА РЕАЛЬНОЙ ОПЕРАЦИИ (публичный контракт H.3): RuntimeEvent
    с malformed BAR_CLOSED payload НЕ СОБИРАЕТСЯ (from_mapping ->
    InvalidEvent). Следовательно, в реальной операции capture НИКОГДА
    не видит некорректный payload: defensive-слой выше — защита от
    нарушения контракта, а не маскировка реальных событий."""
    from strategy_runtime.errors import InvalidEvent
    base = {"event_id": "bar_closed-c02-malformed", "event_type":
            "BAR_CLOSED", "instrument_id": INSTRUMENT_ID,
            "event_time": "2026-01-05T10:00:00Z", "sequence_number": 1,
            "payload": {"bar": {"open": 1.0, "high": 2.0, "low": 0.5,
                                "close": 1.5, "volume": 10.0}},
            "source": "stage_f1_fixture",
            "execution_run_id": DEFAULT_RUN_ID, "stream_epoch": 1}
    # Контроль: валидный payload собирается.
    assert RuntimeEvent_from_mapping(base).event_type.value == "BAR_CLOSED"
    malformed_variants = [
        {**base, "payload": {}},
        {**base, "payload": {"bar": {"open": 1.0, "high": 2.0,
                                     "low": 0.5}}},
        {**base, "payload": {"bar": {"open": 3.0, "high": 2.0,
                                     "low": 0.5, "close": 1.5,
                                     "volume": 10.0}}},
    ]
    for mapping in malformed_variants:
        with pytest.raises(InvalidEvent):
            RuntimeEvent_from_mapping(mapping)


def test_c02_parity_capture_positive_returns_raw_values():
    """Позитивный контроль capture ([FIXTURE]): РЕАЛЬНЫЙ RuntimeEvent с
    валидным payload + РЕАЛЬНЫЙ DispatchOutcome -> наблюдение с RAW
    значениями (int volume остаётся int по значению — сравнение значений
    строгое; преобразований нет).

    [АДАПТАЦИЯ CORRECTION 03R: фабрика требует реальные типы
    (RuntimeEvent/DispatchOutcome), поэтому позитив собирается из
    штатных объектов публичных контрактов H.3/H.5, а не синтетических
    носителей.]"""
    from runtime_orchestration.dispatcher import DispatchOutcome
    from historical_engine import carrier_integration
    event = RuntimeEvent_from_mapping({
        "event_id": "bar_closed-c02-capture", "event_type": "BAR_CLOSED",
        "instrument_id": INSTRUMENT_ID,
        "event_time": "2026-01-05T10:00:00Z", "sequence_number": 1,
        "payload": {"bar": {"open": 10.0, "high": 12.0, "low": 9.0,
                            "close": 11.0, "volume": 250}},
        "source": "stage_f1_fixture",
        "execution_run_id": DEFAULT_RUN_ID, "stream_epoch": 1})
    outcome = DispatchOutcome(
        runtime_instance_id="rti_f1t_c02_capture", accepted=True,
        kind="event", state_version_after=2, stream_epoch_after=1,
        reason_code="OK", error=None)
    observation = carrier_integration._accepted_bar_parity(event, outcome)
    assert isinstance(observation, AcceptedBarParity)
    assert observation.event_id == "bar_closed-c02-capture"
    assert observation.sequence_number == 1
    assert observation.open == 10.0 and observation.high == 12.0
    assert observation.low == 9.0 and observation.close == 11.0
    assert observation.volume == 250
    assert observation.runtime_instance_id == "rti_f1t_c02_capture"
    assert observation.instrument_id == INSTRUMENT_ID
    assert observation.execution_run_id == DEFAULT_RUN_ID
    assert observation.stream_epoch == 1


def test_c02_parity_payload_deep_frozen_runtime_backed(delivered):
    """RUNTIME-доказательство звена (1) доказательной цепочки (не
    статическое допущение): payload РЕАЛЬНОГО принятого события
    deep-frozen — попытка записи в payload / вложенный бар / список
    вызывает TypeError (MappingProxyType/FrozenList); событие иммутабельно
    (frozen dataclass — FrozenInstanceError). Иммутабельность payload —
    технически enforced контракт H.3, на котором держится parity."""
    from validators.immutability import FrozenList
    import dataclasses as _dataclasses
    _source, events = make_bar_source(bar_count=5)
    event = events[0]
    with pytest.raises(_dataclasses.FrozenInstanceError):  # frozen dataclass
        event.sequence_number = 99
    with pytest.raises(TypeError):           # payload -> MappingProxyType
        event.payload["bar"] = {}
    bar = event.payload["bar"]
    with pytest.raises(TypeError):           # вложенный бар
        bar["open"] = 0.0
    with pytest.raises((TypeError, AttributeError)):
        bar.clear()                          # мутация отображения запрещена
    assert set(bar.keys()) == set(PARITY_FIELDS)
    assert isinstance(delivered.carrier.parity_log[0], AcceptedBarParity)
    # FrozenList — иммутабельный tuple-подкласс (прецедент H.2.1).
    assert issubclass(FrozenList, tuple)


# ======================================================================================
# COVERAGE: неполная/перепутанная лента наблюдений — fail-closed
# ======================================================================================

def test_c02_parity_refuses_incomplete_parity_tape(delivered):
    """Явная лента наблюдений короче ленты сертификации ->
    CORRELATION_PARITY_COVERAGE_MISMATCH (частичный parity невозможен;
    подсказка про конкатенацию сегментов в сообщении)."""
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=delivered.carrier.certification_log,
            carrier=delivered.carrier, report=delivered.report,
            parity_records=delivered.carrier.parity_log[:-1])
    assert exc_info.value.reason_code == \
        "CORRELATION_PARITY_COVERAGE_MISMATCH"
    assert "конкатенацию" in str(exc_info.value)


def test_c02_parity_restored_carrier_has_empty_segment_tape(delivered):
    """СЕГМЕНТНАЯ СЕМАНТИКА parity-ленты: строгий restore начинает
    ленту заново (как certification_log). Корреляция с восстановленным
    контуром без явных наблюдений — fail-closed COVERAGE (честная
    граница); с РЕАЛЬНЫМИ наблюдениями прогона, переданными явно, —
    CORRELATED (правила мульти-сегментного прогона = правила
    сертификатов)."""
    envelope = delivered.carrier.snapshot()
    fresh_carrier = BarProgressionCarrierRuntime(
        block_instance_id=delivered.carrier.block_instance_id,
        instance=delivered.instance, stream_epoch=1,
        opened_event_anchor=anchor_of_first_event(make_bar_source(
            bar_count=5)[1]))
    fresh_carrier.restore_snapshot(envelope)
    assert fresh_carrier.parity_log == ()
    assert fresh_carrier.certification_log == ()
    # Без явных наблюдений — отказ (fail-closed; никакой подмены
    # «пустая лента == пустая проверка»).
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=delivered.carrier.certification_log,
            carrier=fresh_carrier, report=delivered.report)
    assert exc_info.value.reason_code == \
        "CORRELATION_PARITY_COVERAGE_MISMATCH"
    # С явными РЕАЛЬНЫМИ наблюдениями логического прогона — parity.
    summary = correlate_delivery_report(
        certificates=delivered.carrier.certification_log,
        carrier=fresh_carrier, report=delivered.report,
        parity_records=delivered.carrier.parity_log)
    assert summary["status"] == "CORRELATED"
    assert summary["payload_parity"] == "VERIFIED"


@pytest.mark.parametrize("mutate", ["swap", "foreign"])
def test_c02_parity_refuses_unbound_or_forged_observations(
        delivered, mutate):
    """Привязка наблюдений: (swap) перепутанный порядок ленты ->
    наблюдение не привязано к сертификату позиции -> COVERAGE;
    (foreign) элемент-подмена (не AcceptedBarParity) -> COVERAGE."""
    parity = list(delivered.carrier.parity_log)
    if mutate == "swap":
        parity[1], parity[3] = parity[3], parity[1]
    else:
        parity[2] = SimpleNamespace(event_id=parity[2].event_id,
                                    sequence_number=parity[2]
                                    .sequence_number, open=1.0, high=2.0,
                                    low=0.5, close=1.5, volume=10.0)
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=delivered.carrier.certification_log,
            carrier=delivered.carrier, report=delivered.report,
            parity_records=parity)
    assert exc_info.value.reason_code == \
        "CORRELATION_PARITY_COVERAGE_MISMATCH"


# ======================================================================================
# МУЛЬТИ-СЕГМЕНТНЫЙ РЕСТАРТ: окно -> согласованная пара -> повторная доставка
# ======================================================================================

def test_c02_parity_multi_segment_restart_correlated(tmp_path):
    """Рестарт через окно коммитов (OD-F1-C01-01, исход A —
    согласованная пара): parity коррелирует по КОНКАТЕНИРОВАННЫМ лентам
    сертификатов и наблюдений; негативный контроль: подмена volume в
    записи любого сегмента ловится и после рестарта.
    Сегмент 1 — РЕАЛЬНЫЙ драйвер (dataset 2 строки) -> РЕАЛЬНЫЙ отчёт.
    Сегмент 2 — штатный sink доставляет 3..6 (повторная доставка
    нового прогона, события НЕ дубликаты: восстановленный
    processed_event_ids содержит 1..2); записи сегмента 2 собираются
    тестовым слоем ([FIXTURE]) из РЕАЛЬНЫХ принятых событий (payload
    ['bar']) — контракт драйвера не позволяет начать план с sequence 3.
    Комбинированный отчёт — конкатенация [FIXTURE] (каждая запись —
    реальное принятое событие своего сегмента)."""
    # Сегмент 1: РЕАЛЬНЫЙ прогон 1..2 (драйвер, dataset 2 строки).
    segment1_dir = tmp_path / "seg1"
    segment1_dir.mkdir()
    dataset1 = build_f1_dataset(segment1_dir, rows=2)
    driver1, carrier1, instance1 = assemble_f1_driver(
        dataset1, bar_count=2)
    report1 = driver1.run()
    assert report1.status == "DELIVERED"
    assert report1.delivered_count == 2
    tape1, parity1 = carrier1.certification_log, carrier1.parity_log
    assert len(tape1) == len(parity1) == 2
    # Согласованная durable-пара на точке 2 (оба снапшота ДО окна).
    carrier_snapshot = carrier1.snapshot()
    instance_snapshot = instance1.snapshot()

    _source, events6 = make_bar_source(bar_count=6)
    # Терминация в окне на событии 3: коммит runtime без observe
    # (точная последовательность sink: loop.run -> outcome -> observe).
    loop1 = make_f1_loop(instance1)
    result = loop1.run((events6[2],))
    assert result.outcomes[0].accepted is True
    assert instance1.state_payload()["events_processed"] == 3
    assert carrier1.state_payload()["events_processed"] == 2

    # РЕСТАРТ: экземпляр ПЕРВЫМ (контракт зеркала курсора), контур —
    # вторым; оба на точке 2.
    from runtime_orchestration import RuntimeLifecycleController
    fresh_instance = assemble_f1_instance(activate=False)
    fresh_instance.restore_snapshot(instance_snapshot)
    RuntimeLifecycleController().activate(fresh_instance)
    fresh_carrier = BarProgressionCarrierRuntime(
        block_instance_id=carrier1.block_instance_id,  # та же identity
        instance=fresh_instance,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(events6))
    fresh_carrier.restore_snapshot(carrier_snapshot)
    assert fresh_carrier.parity_log == ()
    assert fresh_carrier.certification_log == ()

    # Сегмент 2: штатный sink доставляет 3..6 (повторная доставка).
    fresh_loop = make_f1_loop(fresh_instance)
    fresh_sink = CertifiedProgressionSink(event_loop=fresh_loop,
                                          carriers={
        fresh_instance.runtime_instance_id: fresh_carrier})
    for event in events6[2:]:
        result = fresh_sink((event,))
        assert not result.has_failures
    tape2, parity2 = (fresh_carrier.certification_log,
                      fresh_carrier.parity_log)
    assert len(tape2) == len(parity2) == 4

    # Комбинированный отчёт ([FIXTURE]): реальные записи сегмента 1 +
    # записи сегмента 2 из РЕАЛЬНЫХ принятых событий.
    segment2_records = tuple(
        DeliveryRecord(
            index=position, event_id=event.event_id,
            event_type=event.event_type.value, figi=FIGI, ticker=TICKER,
            instrument_id=INSTRUMENT_ID, event_time=event.event_time,
            sequence_number=event.sequence_number,
            stream_epoch=event.stream_epoch,
            **{field: event.payload["bar"][field]
               for field in PARITY_FIELDS})
        for position, event in enumerate(events6[2:], start=2))
    combined_report = dataclasses.replace(
        report1, events=report1.events + segment2_records,
        prepared_event_count=6, delivered_count=6,
        last_event_time=segment2_records[-1].event_time,
        clock_final_time=segment2_records[-1].event_time)
    assert len(combined_report.events) == 6

    # Parity по ПОЛНОЙ ленте логического прогона (конкатенация
    # сегментов — те же правила, что для сертификатов).
    summary = correlate_delivery_report(
        certificates=tape1 + tape2, carrier=fresh_carrier,
        report=combined_report, parity_records=parity1 + parity2)
    assert summary["status"] == "CORRELATED"
    assert summary["payload_parity"] == "VERIFIED"
    assert summary["parity_fields_compared"] == 5 * 6
    assert summary["progression_count"] == 6

    # Негативный контроль: подмена volume записи сегмента 2 ловится.
    records = list(combined_report.events)
    records[4] = dataclasses.replace(records[4], volume=1.0)
    forged = dataclasses.replace(combined_report, events=tuple(records))
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=tape1 + tape2, carrier=fresh_carrier,
            report=forged, parity_records=parity1 + parity2)
    assert exc_info.value.reason_code == "CORRELATION_PAYLOAD_MISMATCH"
    assert "'volume'" in str(exc_info.value)


# ======================================================================================
# ДВУХИНСТРУМЕНТАЛЬНЫЙ ПРОГОН: parity per instrument
# ======================================================================================

def test_c02_parity_two_instrument_run_per_carrier(tmp_path):
    """Двухинструментальный прогон: parity-лента каждого контура
    содержит наблюдения ТОЛЬКО своего инструмента; корреляция обоих
    контуров CORRELATED (parity не смешивает потоки)."""
    FIGI_B = "BBG000000202"
    TICKER_B = "F1B"
    INSTRUMENT_B = "inst_f1_fixture_b"
    dataset = build_f1_dataset(
        tmp_path, instruments=((FIGI, TICKER), (FIGI_B, TICKER_B)))
    instance_a = assemble_f1_instance(instrument_id=INSTRUMENT_ID,
                                      runtime_prefix="rti_a")
    instance_b = assemble_f1_instance(instrument_id=INSTRUMENT_B,
                                      runtime_prefix="rti_b")
    loop = make_f1_loop(instance_a, instance_b)
    _src_a, events_a = make_bar_source(bar_count=6)
    _src_b, events_b = make_bar_source(instrument_id=INSTRUMENT_B,
                                       bar_count=6)
    carrier_a = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_a", instance=instance_a,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(events_a))
    carrier_b = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_b", instance=instance_b,
        stream_epoch=1,
        opened_event_anchor=anchor_of_first_event(events_b))
    sink = CertifiedProgressionSink(event_loop=loop, carriers={
        instance_a.runtime_instance_id: carrier_a,
        instance_b.runtime_instance_id: carrier_b})
    directory = InstrumentDirectory()
    directory.bind(figi=FIGI, ticker=TICKER, instrument_id=INSTRUMENT_ID)
    directory.bind(figi=FIGI_B, ticker=TICKER_B, instrument_id=INSTRUMENT_B)
    driver = HistoricalEventDriver(
        dataset=dataset, clock=SimulationClock(), runtime_sink=sink,
        instrument_directory=directory,
        execution_run_id=DEFAULT_RUN_ID, stream_epoch=1)
    report = driver.run()
    assert report.status == "DELIVERED"
    assert report.delivered_count == 12
    summary_a = correlate_delivery_report(
        certificates=carrier_a.certification_log, carrier=carrier_a,
        report=report)
    summary_b = correlate_delivery_report(
        certificates=carrier_b.certification_log, carrier=carrier_b,
        report=report)
    assert summary_a["payload_parity"] == "VERIFIED"
    assert summary_b["payload_parity"] == "VERIFIED"
    assert summary_a["parity_fields_compared"] == 30
    assert summary_b["parity_fields_compared"] == 30
    # Наблюдения не перепутаны: каждое — событие СВОЕГО инструмента.
    assert carrier_a.parity_log[0].event_id == events_a[0].event_id
    assert carrier_b.parity_log[0].event_id == events_b[0].event_id
    assert {item.event_id for item in carrier_a.parity_log}.isdisjoint(
        {item.event_id for item in carrier_b.parity_log})
