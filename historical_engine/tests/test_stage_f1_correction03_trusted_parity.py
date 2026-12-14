# historical_engine/tests/test_stage_f1_correction03_trusted_parity.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE F1. CORRECTION 03.
# TRUSTED PAYLOAD PARITY EVIDENCE: подлинность parity-наблюдения.
#
# ДЕФЕКТ CORRECTION 02 (задание владельца): механизм parity не доказывал
# ПОДЛИННОСТЬ наблюдения — __slots__ не доказывает immutable, публичный
# конструктор позволял собрать произвольный объект, correlate_delivery_
# report принимал parity_records извне по совпадению event_id/
# sequence_number, подделка «те же идентификаторы, другой OHLCV»
# получала payload_parity="VERIFIED".
#
# МОДЕЛЬ ДОВЕРИЯ CORRECTION 03 (HE_P16_STAGE_F1_CORRECTION_03_TRUST_
# MODEL.md; реализация — carrier_integration.py):
#   * доверенная фабрика _accepted_bar_parity(event, outcome) —
#     ЕДИНСТВЕННЫЙ путь сборки; вызывается ТОЛЬКО из observe_accepted
#     ПОСЛЕ успешного DispatchOutcome и успешной сертификации;
#   * публичный конструктор ЗАКРЫТ приватным токеном доверия модуля
#     (PARITY_TRUST_TOKEN_INVALID); свежий экземпляр приватного класса
#     токеном НЕ является (identity-проверка);
#   * полное provenance (6 полей) — ТОЛЬКО из реальных объектов:
#     event_id/sequence_number/execution_run_id/instrument_id/
#     stream_epoch из RuntimeEvent, runtime_instance_id из
#     DispatchOutcome;
#   * самоподтверждение: integrity_sha256 — детерминированный sha256
#     канонического payload ВСЕХ полей; корреляция ПЕРЕСЧИТЫВАЕТ
#     дайджест — ин-плейс мутация любого поля (включая обход
#     __setattr__ через object.__setattr__) обнаруживается fail-closed
#     PARITY_INTEGRITY_MISMATCH;
#   * иммутабельность: __slots__ без __dict__, __setattr__/__delattr__
#     отказывают, свойства read-only, backing storage отсутствует;
#   * полная provenance-привязка: наблюдение сверяется с сертификатом
#     позиции (все 6 полей) и с identity контура; перестановка/повторное
#     использование/меж-инструментальная/меж-эпохальная/меж-прогонная
#     подмена — CORRELATION_PARITY_COVERAGE_MISMATCH;
#   * восстановление сериализованных наблюдений (мульти-сегментный
#     рестарт) — только restore_trusted_parity: схема + пересчёт
#     дайджеста (PARITY_RESTORE_SHAPE_INVALID / PARITY_RESTORE_
#     INTEGRITY_MISMATCH).
#
# ЧЕСТНАЯ ГРАНИЦА (не заявляется большее): защита действует в рамках
# ШТАТНОГО публичного API. Код, намеренно импортирующий приватные
# примитивы модуля (токен/фабрика/дайджест-функция), находится вне
# модели доверия — та же честная граница, что у сертификации producer'а
# (event_certification.py: подделка возможна только коду, который
# целенаправленно работает с приватной поверхностью). Дайджест —
# отпечаток самосогласованности содержимого, НЕ криптографическая
# подпись: секретов не существует, и никакая криптографическая гарантия
# не заявляется. Тесты ниже прямо доказывают: ни один путь штатного API
# не даёт VERIFIED при подмене.

from __future__ import annotations

import dataclasses
from types import SimpleNamespace

import pytest

from historical_engine.carrier_integration import (
    ACCEPTED_BAR_PARITY_SCHEMA_VERSION,
    AcceptedBarParity,
    BarProgressionCarrierRuntime,
    CarrierIntegrationError,
    CertifiedProgressionSink,
    CorrelationMismatchError,
    correlate_delivery_report,
    restore_trusted_parity,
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
PROVENANCE_FIELDS = ("event_id", "sequence_number",
                     "runtime_instance_id", "execution_run_id",
                     "instrument_id", "stream_epoch")


@pytest.fixture()
def delivered(tmp_path):
    """РЕАЛЬНО доставленный прогон: driver + carrier + DELIVERED отчёт."""
    driver, carrier, instance = assemble_f1_driver(
        build_f1_dataset(tmp_path, rows=5), bar_count=5)
    report = driver.run()
    assert report.status == "DELIVERED"
    return SimpleNamespace(driver=driver, carrier=carrier,
                           instance=instance, report=report)


def _forge_in_place(observation, field: str, value) -> None:
    """Ин-плейс мутация закрытого поля наблюдения в обход охраны
    __setattr__ (object.__setattr__) — имитация вызывающего кода,
    работающего с приватной поверхностью объекта. Сама запись проходит
    МОЛЧА (Python это позволяет), но самоподтверждающий дайджест
    наблюдения перестаёт совпадать с содержимым — подмена обнаруживается
    корреляцией (это и проверяется)."""
    object.__setattr__(observation, f"_{field}", value)


# ======================================================================================
# A. НЕИЗМУТАБЕЛЬНОСТЬ (негативы 1-4 задания)
# ======================================================================================

@pytest.mark.parametrize("field,value", [
    ("open", 123.456),
    ("high", 999.0),
    ("low", 1.5),
    ("close", 555.5),
    ("volume", 42.0),
    ("event_id", "forged-id"),
    ("sequence_number", 99),
])
def test_c03_public_field_assignment_refused(delivered, field, value):
    """НЕГАТИВ 1: присвоение публичного поля (включая OHLCV и
    identity) — AttributeError; наблюдение после отказа бит-в-бит
    исходное (отказ не частичен)."""
    observation = delivered.carrier.parity_log[0]
    snapshot = observation.as_dict()
    with pytest.raises(AttributeError):
        setattr(observation, field, value)
    assert observation.as_dict() == snapshot  # отказ не частичен


def test_c03_internal_field_assignment_refused(delivered):
    """НЕГАТИВ 2: присвоение внутреннего поля _open — AttributeError
    (охрана __setattr__; __slots__ без __dict__)."""
    observation = delivered.carrier.parity_log[0]
    snapshot = observation.as_dict()
    with pytest.raises(AttributeError):
        observation._open = 0.0
    with pytest.raises(AttributeError):
        observation._event_id = "forged"
    assert observation.as_dict() == snapshot


@pytest.mark.parametrize("field,value", [
    ("open", 111.0),
    ("high", 222.0),
    ("low", 333.0),
    ("close", 444.0),
    ("volume", 555.0),
])
def test_c03_internal_ohlcv_mutation_detected_by_correlation(
        delivered, field, value):
    """НЕГАТИВ 3: присвоение КАЖДОГО внутреннего OHLCV-поля через
    object.__setattr__ (обход охраны) МОЛЧА проходит, но корреляция
    ПЕРЕСЧИТЫВАЕТ дайджест самоподтверждения — подмена обнаруживается
    fail-closed PARITY_INTEGRITY_MISMATCH; VERIFIED НЕ выдаётся."""
    observation = delivered.carrier.parity_log[1]
    _forge_in_place(observation, field, value)
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=delivered.carrier.certification_log,
            carrier=delivered.carrier, report=delivered.report,
            parity_records=delivered.carrier.parity_log)
    assert exc_info.value.reason_code == "PARITY_INTEGRITY_MISMATCH"


def test_c03_backing_storage_absent_and_new_attributes_refused(delivered):
    """НЕГАТИВ 4: backing storage НЕ существует (__slots__ без
    __dict__): vars() -> TypeError; добавление нового атрибута ->
    AttributeError; удаление внутреннего поля -> AttributeError; запись
    в несуществующий слот через object.__setattr__ -> AttributeError;
    данные сравнения недоступны как отдельный изменяемый объект
    (значения — иммутабельные скаляры иммутабельного объекта)."""
    observation = delivered.carrier.parity_log[0]
    with pytest.raises(TypeError):
        vars(observation)
    with pytest.raises(AttributeError):
        observation.new_attr = 1
    with pytest.raises(AttributeError):
        del observation._close
    with pytest.raises(AttributeError):
        object.__setattr__(observation, "_not_a_slot", 1)
    # Прочитанные OHLCV-скаляры — копии значений: правка локальных
    # переменных не влияет на наблюдение.
    values = {field: getattr(observation, field)
              for field in PARITY_FIELDS}
    values["open"] = 0.0
    assert observation.open != 0.0


# ======================================================================================
# B. ЗАКРЫТАЯ СБОРКА (негативы 5-7 задания)
# ======================================================================================

_CTOR_KWARGS = dict(
    event_id="bar_closed-forged", sequence_number=1,
    runtime_instance_id="rti_f1t", execution_run_id=DEFAULT_RUN_ID,
    instrument_id=INSTRUMENT_ID, stream_epoch=1,
    open=10.0, high=12.0, low=9.0, close=11.0, volume=100.0)


def test_c03_public_construction_refused():
    """НЕГАТИВ 5: произвольный AcceptedBarParity с совпадающими
    event_id/sequence_number НЕ создаётся: (а) без токена — TypeError;
    (б) с токеном-не-тем-самым (None, строка, СВЕЖИЙ экземпляр
    приватного класса) — typed refusal PARITY_TRUST_TOKEN_INVALID.
    Публичный конструктор закрыт: «правильные цифры» без доверенного
    пути не существуют."""
    from historical_engine.carrier_integration import _ParityTrustToken
    with pytest.raises(TypeError):
        AcceptedBarParity(**_CTOR_KWARGS)  # токен не передан вовсе
    for forged_trust in (None, "token", _ParityTrustToken(),
                         _ParityTrustToken()):
        with pytest.raises(CarrierIntegrationError) as exc_info:
            AcceptedBarParity(trust=forged_trust, **_CTOR_KWARGS)
        assert exc_info.value.reason_code == "PARITY_TRUST_TOKEN_INVALID"


def test_c03_forged_foreign_object_via_parity_records_refused(delivered):
    """НЕГАТИВ 6: передача поддельного объекта (SimpleNamespace с ТОЧНО
    совпадающими event_id/sequence_number, но другим OHLCV) через
    parity_records — отказ ДО чтения содержимого (не настоящий класс):
    CORRELATION_PARITY_COVERAGE_MISMATCH; VERIFIED НЕ выдаётся."""
    tape = list(delivered.carrier.parity_log)
    tape[2] = SimpleNamespace(event_id=tape[2].event_id,
                              sequence_number=tape[2].sequence_number,
                              open=1.0, high=2.0, low=0.5, close=1.5,
                              volume=10.0)
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=delivered.carrier.certification_log,
            carrier=delivered.carrier, report=delivered.report,
            parity_records=tape)
    assert exc_info.value.reason_code == \
        "CORRELATION_PARITY_COVERAGE_MISMATCH"


def test_c03_right_type_with_matching_ids_but_wrong_ohlcv_detected(
        delivered):
    """НЕГАТИВ 7: объект ПРАВИЛЬНОГО типа со ВСЕМИ согласованными
    идентификаторами (полное provenance сертификата позиции), но другим
    OHLCV — ин-плейс мутация реального наблюдения обнаруживается
    самоподтверждением: PARITY_INTEGRITY_MISMATCH; VERIFIED НЕ
    выдаётся. Совпадение идентификаторов само по себе недостаточно —
    прямое доказательство дефекта Correction 02 закрыто."""
    position = 2
    certificate = delivered.carrier.certification_log[position]
    observation = delivered.carrier.parity_log[position]
    # Все идентификаторы наблюдения побитово согласованы с сертификатом.
    assert observation.event_id == certificate.event_id
    assert observation.sequence_number == certificate.sequence_number
    _forge_in_place(observation, "close", 777.7)
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=delivered.carrier.certification_log,
            carrier=delivered.carrier, report=delivered.report,
            parity_records=delivered.carrier.parity_log)
    assert exc_info.value.reason_code == "PARITY_INTEGRITY_MISMATCH"


def test_c03_provenance_tampering_detected_even_with_matching_ohlcv(
        delivered):
    """Самоподтверждение покрывает НЕ ТОЛЬКО OHLCV: подмена provenance-
    поля (instrument_id) ин-плейс — PARITY_INTEGRITY_MISMATCH (дайджест
    пересчитывается по ВСЕМ полям, включая identity)."""
    observation = delivered.carrier.parity_log[0]
    _forge_in_place(observation, "instrument_id", "inst_forged")
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=delivered.carrier.certification_log,
            carrier=delivered.carrier, report=delivered.report,
            parity_records=delivered.carrier.parity_log)
    assert exc_info.value.reason_code == "PARITY_INTEGRITY_MISMATCH"


# ======================================================================================
# C. ПОЛНАЯ ПРИВЯЗКА (негативы 8-14 задания)
# ======================================================================================

def test_c03_swap_two_observations_refused(delivered):
    """НЕГАТИВ 8: перестановка двух наблюдений ленты — наблюдение
    позиции не привязано к сертификату позиции: COVERAGE; VERIFIED НЕ
    выдаётся."""
    parity = list(delivered.carrier.parity_log)
    parity[1], parity[3] = parity[3], parity[1]
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=delivered.carrier.certification_log,
            carrier=delivered.carrier, report=delivered.report,
            parity_records=parity)
    assert exc_info.value.reason_code == \
        "CORRELATION_PARITY_COVERAGE_MISMATCH"


def test_c03_duplicated_observation_refused(delivered):
    """НЕГАТИВ 9: дублирование наблюдения (лишний элемент ленты) —
    длина ленты != ленте сертификации: COVERAGE."""
    parity = list(delivered.carrier.parity_log)
    parity.insert(3, parity[3])
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=delivered.carrier.certification_log,
            carrier=delivered.carrier, report=delivered.report,
            parity_records=parity)
    assert exc_info.value.reason_code == \
        "CORRELATION_PARITY_COVERAGE_MISMATCH"


def test_c03_removed_observation_refused(delivered):
    """НЕГАТИВ 10: удаление одного наблюдения (неполная лента) —
    COVERAGE («частичный parity» невозможен)."""
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=delivered.carrier.certification_log,
            carrier=delivered.carrier, report=delivered.report,
            parity_records=delivered.carrier.parity_log[:-1])
    assert exc_info.value.reason_code == \
        "CORRELATION_PARITY_COVERAGE_MISMATCH"


def test_c03_cross_instrument_substitution_refused(tmp_path):
    """НЕГАТИВ 11: подмена наблюдения между РАЗНЫМИ инструментами
    (два РЕАЛЬНЫХ контура двухинструментального прогона): наблюдение
    инструмента B в ленте контура A — provenance не привязан к
    сертификату и к identity контура: COVERAGE; VERIFIED НЕ выдаётся."""
    FIGI_B = "BBG000000203"
    TICKER_B = "F1C"
    INSTRUMENT_B = "inst_f1_fixture_c"
    dataset = build_f1_dataset(
        tmp_path, instruments=((FIGI, TICKER), (FIGI_B, TICKER_B)))
    instance_a = assemble_f1_instance(instrument_id=INSTRUMENT_ID,
                                      runtime_prefix="rti_ca")
    instance_b = assemble_f1_instance(instrument_id=INSTRUMENT_B,
                                      runtime_prefix="rti_cb")
    loop = make_f1_loop(instance_a, instance_b)
    _src_a, events_a = make_bar_source(bar_count=5)
    _src_b, events_b = make_bar_source(instrument_id=INSTRUMENT_B,
                                       bar_count=5)
    carrier_a = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_ca", instance=instance_a,
        stream_epoch=1,
        opened_event_anchor=anchor_of_first_event(events_a))
    carrier_b = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_cb", instance=instance_b,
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
    assert carrier_a.parity_log[0].instrument_id == INSTRUMENT_ID
    assert carrier_b.parity_log[0].instrument_id == INSTRUMENT_B
    # Подмена: лента контура A содержит наблюдение инструмента B.
    cross_tape_a = (carrier_b.parity_log[0],) + carrier_a.parity_log[1:]
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=carrier_a.certification_log, carrier=carrier_a,
            report=report, parity_records=cross_tape_a)
    assert exc_info.value.reason_code == \
        "CORRELATION_PARITY_COVERAGE_MISMATCH"
    # Позитивный контроль: подлинные ленты обоих контуров коррелируют.
    assert correlate_delivery_report(
        certificates=carrier_a.certification_log, carrier=carrier_a,
        report=report)["payload_parity"] == "VERIFIED"
    assert correlate_delivery_report(
        certificates=carrier_b.certification_log, carrier=carrier_b,
        report=report)["payload_parity"] == "VERIFIED"


def test_c03_cross_stream_epoch_substitution_refused(tmp_path):
    """НЕГАТИВ 12: подмена наблюдения между РАЗНЫМИ stream_epoch —
    РЕАЛЬНЫЕ прогоны эпох 1 и 2; наблюдения одной эпохи в корреляции
    контура другой — provenance не привязан: COVERAGE; VERIFIED НЕ
    выдаётся."""
    dataset1 = build_f1_dataset(tmp_path, rows=5)
    driver1, carrier1, _ = assemble_f1_driver(dataset1, bar_count=5,
                                              stream_epoch=1)
    report1 = driver1.run()
    assert report1.status == "DELIVERED"
    dataset2_dir = tmp_path / "epoch2"
    dataset2_dir.mkdir()
    dataset2 = build_f1_dataset(dataset2_dir, rows=5)
    # РЕАЛЬНЫЙ прогон эпохи 2: штатный жизненный цикл H.3 — reset()
    # (ACTIVE -> RESET, эпоха потока + 1) -> initialize() (RESET ->
    # INITIALIZED) -> activate() (INITIALIZED -> ACTIVE); события
    # эпохи 2 принимаются только экземпляром этой эпохи.
    from runtime_orchestration import RuntimeLifecycleController
    instance2 = assemble_f1_instance()
    instance2.reset()
    instance2.initialize()
    RuntimeLifecycleController().activate(instance2)
    loop2 = make_f1_loop(instance2)
    directory2 = InstrumentDirectory()
    directory2.bind(figi=FIGI, ticker=TICKER, instrument_id=INSTRUMENT_ID)
    _source2, events2 = make_bar_source(bar_count=5, stream_epoch=2)
    carrier2 = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_epoch2", instance=instance2,
        stream_epoch=2,
        opened_event_anchor=anchor_of_first_event(events2))
    sink2 = CertifiedProgressionSink(event_loop=loop2, carriers={
        instance2.runtime_instance_id: carrier2})
    driver2 = HistoricalEventDriver(
        dataset=dataset2, clock=SimulationClock(), runtime_sink=sink2,
        instrument_directory=directory2,
        execution_run_id=DEFAULT_RUN_ID, stream_epoch=2)
    report2 = driver2.run()
    assert report2.status == "DELIVERED"
    assert carrier2.parity_log[0].stream_epoch == 2
    # Наблюдения эпохи 2 в корреляции контура эпохи 1 — отказ.
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=carrier1.certification_log, carrier=carrier1,
            report=report1, parity_records=carrier2.parity_log)
    assert exc_info.value.reason_code == \
        "CORRELATION_PARITY_COVERAGE_MISMATCH"
    # И наоборот (симметрично).
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=carrier2.certification_log, carrier=carrier2,
            report=report2, parity_records=carrier1.parity_log)
    assert exc_info.value.reason_code == \
        "CORRELATION_PARITY_COVERAGE_MISMATCH"
    # Позитивный контроль обоих прогонов.
    assert correlate_delivery_report(
        certificates=carrier1.certification_log, carrier=carrier1,
        report=report1)["payload_parity"] == "VERIFIED"
    assert correlate_delivery_report(
        certificates=carrier2.certification_log, carrier=carrier2,
        report=report2)["payload_parity"] == "VERIFIED"


def test_c03_cross_execution_run_substitution_refused(tmp_path):
    """НЕГАТИВЫ 13+14: подмена/повторное использование наблюдения из
    ДРУГОГО прогона (другой execution_run_id): РЕАЛЬНЫЙ второй прогон с
    иным run id; его наблюдение на позиции ленты первого прогона —
    COVERAGE (identity-поля наблюдения != сертификату/контур); VERIFIED
    НЕ выдаётся. Совпадение позиции ленты не спасает: event_id
    детерминирован identity потока (включая run id) и не совпадает."""
    dataset1 = build_f1_dataset(tmp_path, rows=5)
    driver1, carrier1, _ = assemble_f1_driver(dataset1, bar_count=5)
    report1 = driver1.run()
    assert report1.status == "DELIVERED"
    other_run_dir = tmp_path / "other_run"
    other_run_dir.mkdir()
    dataset2 = build_f1_dataset(other_run_dir, rows=5)
    driver2, carrier2, _ = assemble_f1_driver(
        dataset2, bar_count=5,
        execution_run_id="run_stage_f1_other")
    report2 = driver2.run()
    assert report2.status == "DELIVERED"
    assert carrier2.parity_log[0].execution_run_id == \
        "run_stage_f1_other"
    assert carrier2.parity_log[0].event_id != \
        carrier1.parity_log[0].event_id
    # Повторное использование: позиция 1 ленты прогона 1 заменена
    # наблюдением прогона 2.
    reused_tape = (carrier1.parity_log[0], carrier2.parity_log[1]) \
        + carrier1.parity_log[2:]
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=carrier1.certification_log, carrier=carrier1,
            report=report1, parity_records=reused_tape)
    assert exc_info.value.reason_code == \
        "CORRELATION_PARITY_COVERAGE_MISMATCH"
    # Полная подмена лент между прогонами (та же длина) — отказ.
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=carrier1.certification_log, carrier=carrier1,
            report=report1, parity_records=carrier2.parity_log)
    assert exc_info.value.reason_code == \
        "CORRELATION_PARITY_COVERAGE_MISMATCH"
    # Позитивный контроль обоих прогонов.
    assert correlate_delivery_report(
        certificates=carrier1.certification_log, carrier=carrier1,
        report=report1)["payload_parity"] == "VERIFIED"
    assert correlate_delivery_report(
        certificates=carrier2.certification_log, carrier=carrier2,
        report=report2)["payload_parity"] == "VERIFIED"


# ======================================================================================
# D. ВОССТАНОВЛЕНИЕ СЕРИАЛИЗОВАННЫХ НАБЛЮДЕНИЙ (негатив 15 задания)
# ======================================================================================

def test_c03_restore_refuses_tampered_serialization(delivered):
    """НЕГАТИВ 15: подмена наблюдения после восстановления —
    сериализованная форма с подменой ЛЮБОГО поля (OHLCV, provenance)
    отказывается restore_trusted_parity (пересчёт дайджеста):
    PARITY_RESTORE_INTEGRITY_MISMATCH; нарушение схемы/версии —
    PARITY_RESTORE_SHAPE_INVALID; VERIFIED НЕ выдаётся. Позитивный
    контроль: корректная форма восстанавливается бит-в-бит и
    коррелирует как подлинное наблюдение."""
    observation = delivered.carrier.parity_log[2]
    serialized = observation.as_dict()
    assert serialized["schema_version"] == \
        ACCEPTED_BAR_PARITY_SCHEMA_VERSION
    # Позитивный контроль: корректная форма -> бит-в-бит наблюдение.
    restored = restore_trusted_parity(serialized)
    assert restored == observation
    # Подмена одного OHLCV-поля сериализованной формы.
    for field, value in (("open", 321.0), ("close", 654.0),
                         ("volume", 999.0)):
        tampered = dict(serialized)
        tampered[field] = value
        with pytest.raises(CarrierIntegrationError) as exc_info:
            restore_trusted_parity(tampered)
        assert exc_info.value.reason_code == \
            "PARITY_RESTORE_INTEGRITY_MISMATCH"
    # Подмена provenance-поля (в т.ч. смена инструмента/прогона/эпохи).
    for field, value in (("instrument_id", "inst_forged"),
                         ("execution_run_id", "run_forged"),
                         ("stream_epoch", 7),
                         ("sequence_number", 42)):
        tampered = dict(serialized)
        tampered[field] = value
        with pytest.raises(CarrierIntegrationError) as exc_info:
            restore_trusted_parity(tampered)
        assert exc_info.value.reason_code == \
            "PARITY_RESTORE_INTEGRITY_MISMATCH"
    # Нарушение схемы: версия, лишний/отсутствующий ключ, не-hex дайджест.
    bad_schema = dict(serialized)
    bad_schema["schema_version"] = "accepted_bar_parity_v0"
    with pytest.raises(CarrierIntegrationError) as exc_info:
        restore_trusted_parity(bad_schema)
    assert exc_info.value.reason_code == "PARITY_RESTORE_SHAPE_INVALID"
    extra = dict(serialized)
    extra["forged_field"] = 1
    with pytest.raises(CarrierIntegrationError) as exc_info:
        restore_trusted_parity(extra)
    assert exc_info.value.reason_code == "PARITY_RESTORE_SHAPE_INVALID"
    missing = {key: serialized[key] for key in serialized
               if key != "runtime_instance_id"}
    with pytest.raises(CarrierIntegrationError) as exc_info:
        restore_trusted_parity(missing)
    assert exc_info.value.reason_code == "PARITY_RESTORE_SHAPE_INVALID"
    bad_digest = dict(serialized)
    bad_digest["integrity_sha256"] = "zz" * 32
    with pytest.raises(CarrierIntegrationError) as exc_info:
        restore_trusted_parity(bad_digest)
    assert exc_info.value.reason_code == "PARITY_RESTORE_SHAPE_INVALID"
    # Пересобранное наблюдение коррелирует как подлинное (позитив).
    summary = correlate_delivery_report(
        certificates=delivered.carrier.certification_log,
        carrier=delivered.carrier, report=delivered.report,
        parity_records=delivered.carrier.parity_log[:2] + (restored,)
        + delivered.carrier.parity_log[3:])
    assert summary["payload_parity"] == "VERIFIED"


def test_c03_restore_refuses_non_mapping_and_invalid_values(delivered):
    """Restore fail-closed: не-Mapping, некорректные значения OHLCV
    (bool/NaN/Inf/не-число), некорректные типы provenance — отказ БЕЗ
    частичного результата."""
    serialized = delivered.carrier.parity_log[0].as_dict()
    with pytest.raises(CarrierIntegrationError) as exc_info:
        restore_trusted_parity(["not", "a", "mapping"])
    assert exc_info.value.reason_code == "PARITY_RESTORE_SHAPE_INVALID"
    for field, value in (("open", True), ("close", float("nan")),
                         ("high", float("inf")), ("low", "101.0")):
        invalid = dict(serialized)
        invalid[field] = value
        with pytest.raises(CarrierIntegrationError) as exc_info:
            restore_trusted_parity(invalid)
        assert exc_info.value.reason_code == \
            "PARITY_RESTORE_SHAPE_INVALID"
    bad_sequence = dict(serialized)
    bad_sequence["sequence_number"] = True  # bool вместо int
    with pytest.raises(CarrierIntegrationError) as exc_info:
        restore_trusted_parity(bad_sequence)
    assert exc_info.value.reason_code == "PARITY_RESTORE_SHAPE_INVALID"


# ======================================================================================
# E. НЕКОРРЕКТНЫЕ ЗНАЧЕНИЯ И НЕПОЛНОТА (негативы 16-18 задания)
# ======================================================================================

@pytest.mark.parametrize("field,value", [
    ("open", True),              # bool вместо числа
    ("close", float("nan")),     # NaN
    ("high", float("inf")),      # +Infinity
    ("low", float("-inf")),      # -Infinity
    ("volume", "42.0"),          # строка вместо числа
])
def test_c03_observation_with_invalid_ohlcv_refused(delivered,
                                                    field, value):
    """НЕГАТИВ 16: наблюдение с некорректным OHLCV — ин-плейс подмена
    поля наблюдения (object.__setattr__) обнаруживается самоподтверждением
    ДО сравнения значений: PARITY_INTEGRITY_MISMATCH; VERIFIED НЕ
    выдаётся. (Доверенная фабрика такие значения не выдаёт никогда:
    payload РЕАЛЬНОГО принятого BAR_CLOSED валидирован H.3 на сборке —
    см. C02; здесь проверяется детекция обхода API.)"""
    observation = delivered.carrier.parity_log[1]
    _forge_in_place(observation, field, value)
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=delivered.carrier.certification_log,
            carrier=delivered.carrier, report=delivered.report,
            parity_records=delivered.carrier.parity_log)
    assert exc_info.value.reason_code == "PARITY_INTEGRITY_MISMATCH"


def test_c03_single_field_substitution_with_matching_ids_refused(
        delivered):
    """НЕГАТИВ 17: подмена ОДНОГО поля при сохранении ВСЕХ
    идентификаторов — прямое воспроизведение дефекта Correction 02:
    ин-плейс замена volume реального наблюдения (identity нетронута) ->
    PARITY_INTEGRITY_MISMATCH; VERIFIED НЕ выдаётся."""
    position = 3
    certificate = delivered.carrier.certification_log[position]
    observation = delivered.carrier.parity_log[position]
    before = {field: getattr(observation, field)
              for field in PROVENANCE_FIELDS}
    _forge_in_place(observation, "volume", 1.0)
    after = {field: getattr(observation, field)
             for field in PROVENANCE_FIELDS}
    assert before == after  # все идентификаторы сохранены
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=delivered.carrier.certification_log,
            carrier=delivered.carrier, report=delivered.report,
            parity_records=delivered.carrier.parity_log)
    assert exc_info.value.reason_code == "PARITY_INTEGRITY_MISMATCH"


def test_c03_empty_tape_with_certificates_refused(delivered):
    """НЕГАТИВ 18: пустая лента при наличии сертификатов —
    COVERAGE (никакой подмены «пустая лента == пустая проверка»)."""
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=delivered.carrier.certification_log,
            carrier=delivered.carrier, report=delivered.report,
            parity_records=())
    assert exc_info.value.reason_code == \
        "CORRELATION_PARITY_COVERAGE_MISMATCH"


# ======================================================================================
# F. ПОЗИТИВНЫЕ СЦЕНАРИИ (§19-20 задания; §10)
# ======================================================================================

def test_c03_positive_full_tape_after_real_run_verified(delivered):
    """НЕГАТИВ 19 (позитивная форма): ПОЛНАЯ корректная лента после
    штатного прогона — VERIFIED. Каждое наблюдение: полное provenance
    == сертификату позиции == identity контура (6 полей); самоподтверждение
    сходится; сводка детерминирована."""
    carrier = delivered.carrier
    summary = correlate_delivery_report(
        certificates=carrier.certification_log, carrier=carrier,
        report=delivered.report)
    assert summary["status"] == "CORRELATED"
    assert summary["payload_parity"] == "VERIFIED"
    assert summary["parity_observation_count"] == 5
    assert summary["parity_fields_compared"] == 5 * 5
    assert summary["parity_trust_model"] == "trusted_observation_v1"
    # Полное provenance каждого наблюдения == сертификату позиции ==
    # identity контура.
    for position, (certificate, observation) in enumerate(
            zip(carrier.certification_log, carrier.parity_log)):
        assert observation.event_id == certificate.event_id
        assert observation.sequence_number == \
            certificate.sequence_number
        assert observation.runtime_instance_id == \
            certificate.runtime_instance_id == \
            carrier.runtime_instance_id == \
            delivered.instance.runtime_instance_id
        assert observation.execution_run_id == \
            certificate.execution_run_id == \
            carrier.execution_run_id == DEFAULT_RUN_ID
        assert observation.instrument_id == \
            certificate.instrument_id == carrier.instrument_id == \
            INSTRUMENT_ID
        assert observation.stream_epoch == certificate.stream_epoch == \
            carrier.stream_epoch == 1
        # Самоподтверждение: публичный дайджест == пересчитанному.
        from historical_engine.carrier_integration import (
            _parity_integrity_payload, _parity_integrity_sha256)
        assert observation.integrity_sha256 == _parity_integrity_sha256(
            _parity_integrity_payload(
                observation.provenance_payload(),
                {field: getattr(observation, field)
                 for field in PARITY_FIELDS}))
    # Детерминированность: повторный вызов — побитово тот же результат.
    assert correlate_delivery_report(
        certificates=carrier.certification_log, carrier=carrier,
        report=delivered.report) == summary


def test_c03_observation_exists_only_after_accepted_event(tmp_path):
    """§10: наблюдение появляется ТОЛЬКО после успешной обработки —
    событие, ОТКЛОНЁННОЕ runtime (чужой инструмент), не создаёт ни
    сертификата, ни наблюдения (прямой вызов observe_accepted с
    отказным исходом — typed refusal; ленты пусты)."""
    driver, carrier, instance = assemble_f1_driver(
        build_f1_dataset(tmp_path, rows=3), bar_count=3)
    _source, events = make_bar_source(bar_count=3)
    FOREIGN = "inst_f1_fixture_foreign"
    foreign_source, foreign_events = make_bar_source(
        instrument_id=FOREIGN, bar_count=1)
    loop = make_f1_loop(instance)
    result = loop.run((foreign_events[0],))
    assert result.outcomes[0].accepted is False  # H3 отклонил
    outcome = result.outcomes[0]
    with pytest.raises(CarrierIntegrationError) as exc_info:
        carrier.observe_accepted(event=foreign_events[0], outcome=outcome)
    assert exc_info.value.reason_code == "SINK_OUTCOME_SHAPE_INVALID"
    assert carrier.certification_log == ()
    assert carrier.parity_log == ()
    # Итог реального прогона: ленты появляются РОВНО по принятым.
    report = driver.run()
    assert report.status == "DELIVERED"
    assert len(carrier.parity_log) == len(carrier.certification_log) \
        == report.delivered_count == 3


def test_c03_multi_segment_restore_with_serialized_tape_verified(
        tmp_path):
    """НЕГАТИВ 20 (позитивная форма): корректная корреляция после
    мульти-сегментного restore; сегмент 1 конкатенируется ПО
    СЕРИАЛИЗОВАННОЙ форме (restore_trusted_parity — прежние объекты
    Python НЕ требуются); негативный контроль: подменённая
    сериализованная форма сегмента 1 — PARITY_RESTORE_INTEGRITY_
    MISMATCH; подмена volume в записи любого сегмента ловится
    (CORRELATION_PAYLOAD_MISMATCH). Сценарий рестарта — тот же, что в
    Correction 02 (окно коммитов OD-F1-C01-01)."""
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
    # Сериализованная лента сегмента 1 (форма для рестарта процесса).
    parity1_serialized = [observation.as_dict()
                          for observation in parity1]
    # Согласованная durable-пара на точке 2 (оба снапшота ДО окна).
    carrier_snapshot = carrier1.snapshot()
    instance_snapshot = instance1.snapshot()

    _source, events6 = make_bar_source(bar_count=6)
    # Терминация в окне на событии 3: коммит runtime без observe.
    loop1 = make_f1_loop(instance1)
    result = loop1.run((events6[2],))
    assert result.outcomes[0].accepted is True
    assert instance1.state_payload()["events_processed"] == 3
    assert carrier1.state_payload()["events_processed"] == 2

    # РЕСТАРТ: экземпляр ПЕРВЫМ (контракт зеркала курсора), контур —
    # вторым; оба на точке 2. Прежние объекты parity НЕ требуются —
    # лента сегмента 1 восстанавливается из сериализованных форм.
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

    parity1_restored = tuple(restore_trusted_parity(mapping)
                             for mapping in parity1_serialized)
    assert parity1_restored == parity1  # бит-в-бит эквивалентны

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

    # Parity по ПОЛНОЙ ленте логического прогона: сериализованный
    # сегмент 1 + живой сегмент 2 — VERIFIED.
    summary = correlate_delivery_report(
        certificates=tape1 + tape2, carrier=fresh_carrier,
        report=combined_report,
        parity_records=parity1_restored + parity2)
    assert summary["status"] == "CORRELATED"
    assert summary["payload_parity"] == "VERIFIED"
    assert summary["parity_fields_compared"] == 5 * 6
    assert summary["progression_count"] == 6

    # Негативный контроль 1: подменённая сериализованная форма
    # сегмента 1 не восстанавливается (отказ ДО корреляции).
    tampered_serialized = [dict(item) for item in parity1_serialized]
    tampered_serialized[0]["volume"] = 1.0
    with pytest.raises(CarrierIntegrationError) as exc_info:
        restore_trusted_parity(tampered_serialized[0])
    assert exc_info.value.reason_code == \
        "PARITY_RESTORE_INTEGRITY_MISMATCH"
    # Негативный контроль 2: подмена volume в записи отчёта сегмента 2
    # ловится и после рестарта.
    records = list(combined_report.events)
    records[4] = dataclasses.replace(records[4], volume=1.0)
    forged = dataclasses.replace(combined_report, events=tuple(records))
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=tape1 + tape2, carrier=fresh_carrier,
            report=forged, parity_records=parity1_restored + parity2)
    assert exc_info.value.reason_code == "CORRELATION_PAYLOAD_MISMATCH"
    assert "'volume'" in str(exc_info.value)


def test_c03_progression_state_matches_certificates(delivered):
    """§10: progression state соответствует ленте сертификации —
    progression_count == len(лента), last_bar == последний сертификат;
    корреляция с РЕАЛЬНЫМ носителем VERIFIED (прогрессия сверяется
    самой корреляцией — CORRELATION_PROGRESSION_MISMATCH при
    рассогласовании невозможен на штатном пути)."""
    carrier = delivered.carrier
    view = carrier.progression_view()
    assert view.progression_count == len(carrier.certification_log) == 5
    last = carrier.certification_log[-1]
    assert view.last_bar_event_id == last.event_id
    assert view.last_bar_sequence_number == last.sequence_number
    summary = correlate_delivery_report(
        certificates=carrier.certification_log, carrier=carrier,
        report=delivered.report)
    assert summary["progression_count"] == 5
    assert summary["payload_parity"] == "VERIFIED"
