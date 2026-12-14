# historical_engine/tests/test_stage_f1_correction03r_trusted_parity.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE F1. CORRECTION 03R.
# TRUSTED PAYLOAD PARITY — RUNTIME WITNESS + АВТОРИТЕТНЫЙ ЖУРНАЛ.
#
# НАЗНАЧЕНИЕ (remediation независимого аудита Correction 03; задание
# SAMSUNG-V4-CORE — STAGE F1 — CORRECTION 03R): закрытие остаточных
# обходов B-4, B-5, B-6, B-7, B-8 на архитектуре Correction 03, плюс
# hardening поверхностей обхода, обнаруженных собственным red-team.
#
# ЧТО ДОБАВЛЯЕТ CORRECTION 03R (реализация — carrier_integration.py):
#   * RUNTIME WITNESS (B-5, главный дефект): наблюдение строится
#     ТОЛЬКО если committed-состояние привязанного экземпляра
#     (публичный state_payload()) подтверждает обработку ИМЕННО этого
#     события с ИМЕННО этим payload (last_event/событие, cursor,
#     last_bar/OHLCV) — PARITY_RUNTIME_WITNESS_MISMATCH; корреляция
#     сверяет последнее наблюдение с last_bar носителя И экземпляра —
#     CORRELATION_LAST_BAR_WITNESS_MISMATCH;
#   * АВТОРИТЕТНЫЙ ЖУРНАЛ (B-4): единственный источник истины — живая
#     лента контура; явный parity_records обязан соответствовать живому
#     журналу хвостом (объекты или бит-в-бит as_dict) —
#     CORRELATION_PARITY_JOURNAL_MISMATCH; прямая перезапись
#     защищённых полей контура обычным присваиванием отказывает
#     (охрана __setattr__);
#   * IDENTITY СЕРТИФИКАТОВ (B-7): каждый сертификат сверяется со
#     всеми четырьмя identity-полями контура —
#     CORRELATION_CERTIFICATE_CARRIER_MISMATCH;
#   * НОЛЬ СРАВНЕНИЙ (B-8): пустой сравниваемый объём — typed refusal
#     CORRELATION_NO_PARITY_COMPARISON (VERIFIED при нуле сравнений
#     невозможен);
#   * HARDENING: типовые гварды в доверенной фабрике
#     (SINK_EVENT_NOT_RUNTIME_EVENT / SINK_OUTCOME_SHAPE_INVALID);
#     точная проверка типа наблюдения + getattr-устойчивые чтения
#     маркера/дайджеста (обход object.__new__ — typed refusal, а не
#     случайный AttributeError).
#
# ЧЕСТНЫЕ ГРАНИЦЫ (не заявлять большее):
#   * witness — детерминированная архитектурная связка ВНУТРИ процесса
#     (payload последнего фактического коммита экземпляра), НЕ
#     криптографическое доказательство; слой 3 (произвольный контроль
#     процесса/памяти) вне модели доверия;
#   * payload-witness для «исторической» головы мульти-сегментной
#     ленты недоступен (живое состояние хранит только последний бар):
#     голова покрыта сертификацией (trace), provenance-привязкой и
#     самоподтверждением; хвост обязан совпадать с живым журналом;
#   * ленты, проходящие все проверки, содержательно идентичны
#     подлинным — совпадение содержимого при совпадающих identity-
#     строках само по себе не опровергается (детерминированный event_id
#     не является доказательством происхождения; граница задокументирована).

from __future__ import annotations

import dataclasses
import pickle
from types import SimpleNamespace

import pytest

from historical_engine.carrier_integration import (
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
from runtime_orchestration.dispatcher import DispatchOutcome
from strategy_runtime.events import RuntimeEvent

from stage_f1_fixtures import (
    DEFAULT_RUN_ID,
    FIGI,
    INSTRUMENT_ID,
    TICKER,
    anchor_of_first_event,
    assemble_f1_driver,
    assemble_f1_instance,
    build_f1_dataset,
    fixture_bar,
    make_bar_source,
    make_f1_loop,
)

PARITY_FIELDS = ("open", "high", "low", "close", "volume")


@pytest.fixture()
def delivered(tmp_path):
    """РЕАЛЬНО доставленный прогон: driver + carrier + DELIVERED отчёт."""
    driver, carrier, instance = assemble_f1_driver(
        build_f1_dataset(tmp_path, rows=5), bar_count=5)
    report = driver.run()
    assert report.status == "DELIVERED"
    return SimpleNamespace(driver=driver, carrier=carrier,
                           instance=instance, report=report)


def _carrier_digest(carrier) -> tuple:
    """Детерминированный отпечаток состояния контура и лент (прецедент
    fail-closed тестов Correction 01/02: отказ не изменяет состояние)."""
    return (carrier.state_sha256(),
            tuple(item.as_jsonable() for item in
                  carrier.certification_log),
            tuple(item.as_dict() for item in carrier.parity_log))


def _substituted_event(real_event, *, bar: dict) -> RuntimeEvent:
    """Событие-подмена B-5: ПОЛНОСТЬЮ совпадающая trace-видимая identity
    (event_id детерминирован identity потока + sequence_number; copied
    event_time/source/instrument/epoch) с ДРУГИМ валидным payload.
    Сертификация такую пару проходит (payload в trace не входит —
    честная граница H.3); её обязан отклонить RUNTIME WITNESS."""
    return RuntimeEvent.from_mapping({
        "event_id": real_event.event_id,
        "event_type": real_event.event_type.value,
        "instrument_id": real_event.instrument_id,
        "event_time": real_event.event_time,
        "sequence_number": real_event.sequence_number,
        "payload": {"bar": dict(bar)},
        "source": real_event.source,
        "execution_run_id": real_event.execution_run_id,
        "stream_epoch": real_event.stream_epoch,
    })


# ======================================================================================
# B-5: RUNTIME WITNESS В МОМЕНТ НАБЛЮДЕНИЯ (observe-time)
# ======================================================================================

def test_c03r_witness_genuine_observe_accepted(tmp_path):
    """Цепочка доказательства B-5 (позитив): runtime обработал A ->
    committed witness A -> observe A -> ACCEPT: сертификат и наблюдение
    в журнале; witness-сверка (last_event/событие, cursor, last_bar/
    payload) сходится на подлинной паре."""
    driver, carrier, instance = assemble_f1_driver(
        build_f1_dataset(tmp_path, rows=3), bar_count=3)
    report = driver.run()
    assert report.status == "DELIVERED"
    _source, events = make_bar_source(bar_count=4)
    loop = make_f1_loop(instance)
    outcome = loop.run((events[3],)).outcomes[0]
    assert outcome.accepted is True
    certificate = carrier.observe_accepted(event=events[3],
                                           outcome=outcome)
    assert certificate is not None
    assert certificate.event_id == events[3].event_id
    assert len(carrier.certification_log) == \
        len(carrier.parity_log) == 4
    # Наблюдение == payload, фактически закоммиченный экземпляром.
    witness_bar = instance.state_payload()["last_bar"]
    observation = carrier.parity_log[-1]
    for field in PARITY_FIELDS:
        assert getattr(observation, field) == witness_bar[field] == \
            events[3].payload["bar"][field]


def test_c03r_witness_refuses_substituted_payload_same_trace_identity(
        tmp_path):
    """ГЛАВНЫЙ ДЕФЕКТ B-5 (PoC-5a аудита): runtime фактически обработал
    событие с payload A; вызывающий передаёт в observe_accepted событие
    с ТОЙ ЖЕ trace-видимой identity (event_id/sequence/time/source/
    epoch — сертификация проходит) и РЕАЛЬНЫМ исходом, но ДРУГИМ
    payload B. Correction 03 пропускала подмену в журнал; Correction
    03R отказывает ДО снятия наблюдения:
    PARITY_RUNTIME_WITNESS_MISMATCH с полем и обоими значениями;
    журнал/состояние контура побитово не изменяются; ПОДЛИННОЕ событие
    наблюдается штатно после отказа (fail-closed, без repair)."""
    driver, carrier, instance = assemble_f1_driver(
        build_f1_dataset(tmp_path, rows=2), bar_count=2)
    assert driver.run().status == "DELIVERED"
    _source, events = make_bar_source(bar_count=3)
    loop = make_f1_loop(instance)
    outcome = loop.run((events[2],)).outcomes[0]
    assert outcome.accepted is True
    forged_bar = {"open": 111.0, "high": 113.0, "low": 109.0,
                  "close": 112.0, "volume": 12345.0}
    forged_event = _substituted_event(events[2], bar=forged_bar)
    assert forged_event.event_id == events[2].event_id
    assert forged_event.event_time == events[2].event_time
    assert forged_event.source == events[2].source
    digest_before = _carrier_digest(carrier)
    with pytest.raises(CarrierIntegrationError) as exc_info:
        carrier.observe_accepted(event=forged_event, outcome=outcome)
    assert exc_info.value.reason_code == "PARITY_RUNTIME_WITNESS_MISMATCH"
    assert "'volume'" in str(exc_info.value) or "'open'" in \
        str(exc_info.value)
    # Отказ не частичен: журнал/состояние побитово те же.
    assert _carrier_digest(carrier) == digest_before
    # Продолжение ПОДЛИННЫМ событием штатно (никакого repair/блокировки).
    certificate = carrier.observe_accepted(event=events[2],
                                           outcome=outcome)
    assert certificate is not None
    assert len(carrier.certification_log) == \
        len(carrier.parity_log) == 3
    for field in PARITY_FIELDS:
        assert getattr(carrier.parity_log[-1], field) == \
            events[2].payload["bar"][field]


# Значения single-field подмен (B-5 матрица): подмена РОВНО ОДНОГО
# OHLCV-поля при СОХРАННОЙ валидной OHLC-геометрии (контракт сборки
# H.3: high >= max(open, close), low <= min(open, close); high/low/
# volume свободны в своих направлениях). Реальный бар события 3:
# open=101.0, high=103.0, low=99.0, close=102.0, volume=1020.0.
_FORGED_SINGLE_FIELD_VALUES = {
    "open": 102.9,     # внутри (low..high), != witness 101.0
    "high": 1103.0,    # high свободен вверх
    "low": 1.0,        # low свободен вниз
    "close": 102.5,    # внутри (low..high), != witness 102.0
    "volume": 12345.0, # volume не ограничен геометрией
}


@pytest.mark.parametrize("field", PARITY_FIELDS)
def test_c03r_witness_catches_each_single_ohlcv_field(tmp_path, field):
    """B-5 матрица: A и B отличаются РОВНО ОДНИМ OHLCV-полем (геометрия
    валидна — событие B собирается H.3) — witness отказывает по ЭТОМУ
    полю с обоими значениями."""
    driver, carrier, instance = assemble_f1_driver(
        build_f1_dataset(tmp_path, rows=2), bar_count=2)
    assert driver.run().status == "DELIVERED"
    _source, events = make_bar_source(bar_count=3)
    forged_bar = dict(events[2].payload["bar"])
    forged_bar[field] = _FORGED_SINGLE_FIELD_VALUES[field]
    loop = make_f1_loop(instance)
    outcome = loop.run((events[2],)).outcomes[0]
    assert outcome.accepted is True
    forged_event = _substituted_event(events[2], bar=forged_bar)
    with pytest.raises(CarrierIntegrationError) as exc_info:
        carrier.observe_accepted(event=forged_event, outcome=outcome)
    assert exc_info.value.reason_code == "PARITY_RUNTIME_WITNESS_MISMATCH"
    assert f"'{field}'" in str(exc_info.value)


def test_c03r_witness_refuses_stale_witness_after_later_commit(tmp_path):
    """B-5 матрица (witness stale): событие N наблюдается ПОСЛЕ того,
    как экземпляр закоммитил N+1 (последний коммит — другое событие):
    witness не принадлежит наблюдаемому событию — отказ; состояние
    контура побитово не изменяется."""
    driver, carrier, instance = assemble_f1_driver(
        build_f1_dataset(tmp_path, rows=2), bar_count=2)
    assert driver.run().status == "DELIVERED"
    _source, events = make_bar_source(bar_count=4)
    loop = make_f1_loop(instance)
    outcome_3 = loop.run((events[2],)).outcomes[0]
    assert outcome_3.accepted is True
    # Экземпляр уходит вперёд: коммит события 4 БЕЗ observe.
    outcome_4 = loop.run((events[3],)).outcomes[0]
    assert outcome_4.accepted is True
    assert instance.state_payload()["last_event"]["event_id"] == \
        events[3].event_id
    digest_before = _carrier_digest(carrier)
    with pytest.raises(CarrierIntegrationError) as exc_info:
        carrier.observe_accepted(event=events[2], outcome=outcome_3)
    assert exc_info.value.reason_code == "PARITY_RUNTIME_WITNESS_MISMATCH"
    assert "последний коммит" in str(exc_info.value) or \
        "другое событие" in str(exc_info.value)
    assert _carrier_digest(carrier) == digest_before


def test_c03r_witness_refuses_without_committed_event(tmp_path):
    """B-5 матрица (witness отсутствует): экземпляр после штатного
    reset() (H.3.1: trace сохраняется, накопленное состояние теряется):
    сценарий — окно коммитов (экземпляр обработал событие 3, контур ещё
    на 2), затем штатный reset(): сертификация на trace-записи ПРОХОДИТ
    (журнал append-only), а committed-состояние не содержит last_event
    — witness отказывает. Никакой «восстановленной» сертификации без
    подтверждения состояния; состояние контура побитово не изменяется."""
    driver, carrier, instance = assemble_f1_driver(
        build_f1_dataset(tmp_path, rows=2), bar_count=2)
    assert driver.run().status == "DELIVERED"
    _source, events = make_bar_source(bar_count=3)
    loop = make_f1_loop(instance)
    # Окно: экземпляр коммитит событие 3 БЕЗ observe (контур на 2).
    outcome = loop.run((events[2],)).outcomes[0]
    assert outcome.accepted is True
    # Штатный сброс потока (H.3): trace сохраняется, состояние — нет.
    instance.reset()
    digest_before = _carrier_digest(carrier)
    with pytest.raises(CarrierIntegrationError) as exc_info:
        carrier.observe_accepted(event=events[2], outcome=outcome)
    assert exc_info.value.reason_code == "PARITY_RUNTIME_WITNESS_MISMATCH"
    assert "last_event" in str(exc_info.value)
    assert _carrier_digest(carrier) == digest_before


def test_c03r_witness_layered_behind_certification(tmp_path):
    """СЛОИ ОТКАЗА (документирование порядка): событие, которое
    экземпляр НИКОГДА не коммитил, с подменным исходом — отказ слоя
    СЕРТИФИКАЦИИ (TRACE_RECORD_NOT_FOUND: full journal-field binding);
    witness включается только ПОСЛЕ успешной сертификации (для пары
    «та же trace-identity, другой payload» сертификация проходит и
    отказывает уже witness — см. предыдущие тесты). Состояние контура
    побитово не изменяется."""
    driver, carrier, instance = assemble_f1_driver(
        build_f1_dataset(tmp_path, rows=2), bar_count=2)
    assert driver.run().status == "DELIVERED"
    _source, events = make_bar_source(bar_count=3)
    digest_before = _carrier_digest(carrier)
    # Событие 3 НЕ обрабатывалось экземпляром; подменный исход
    # (accepted/OK/kind, ложный state_version_after).
    forged_outcome = DispatchOutcome(
        runtime_instance_id=instance.runtime_instance_id, accepted=True,
        kind="event", state_version_after=99, stream_epoch_after=1,
        reason_code="OK", error=None)
    from historical_engine.event_certification import EventCertificationError
    with pytest.raises(EventCertificationError) as exc_info:
        carrier.observe_accepted(event=events[2], outcome=forged_outcome)
    assert exc_info.value.reason_code == "TRACE_RECORD_NOT_FOUND"
    assert _carrier_digest(carrier) == digest_before


def test_c03r_non_bar_event_commits_without_witness():
    """Контракт §6.8.4 не изменён: принятый не-BAR_CLOSED коммитит
    состояние контура без сертификации/наблюдения (None — контракт, не
    refusal); witness-гейт (bar_payload=False) применяется к курсору,
    но не к last_bar."""
    instance = assemble_f1_instance()
    loop = make_f1_loop(instance)
    _source, events = make_bar_source(bar_count=2)
    carrier = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_c03r", instance=instance,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(events))
    sink = CertifiedProgressionSink(event_loop=loop, carriers={
        instance.runtime_instance_id: carrier})
    assert not sink((events[0],)).has_failures
    market_event = RuntimeEvent.from_mapping({
        "event_id": "market-update-c03r-1",
        "event_type": "MARKET_DATA_UPDATE",
        "instrument_id": instance.instrument_id,
        "event_time": "2026-01-05T10:12:30Z",
        "sequence_number": 2,
        "payload": {"price": 123.5},
        "source": "stage_f1_fixture",
        "execution_run_id": DEFAULT_RUN_ID,
        "stream_epoch": 1,
    })
    assert not sink((market_event,)).has_failures
    assert carrier.certification_log == carrier.certification_log[:1]
    assert len(carrier.parity_log) == 1
    assert carrier.state_payload()["events_processed"] == 2


def test_c03r_non_bar_substitution_refused_by_witness():
    """SELF-REVIEW находка (Correction 03R): подмена НЕ-БАРНОГО события
    (observe чужого исхода того же sequence_number, но другого event_id)
    — witness (bar_payload=False) отказывает по несовпадению last_event;
    курсор зеркала H.3 не может разойтись молча; состояние контура
    побитово не изменяется."""
    instance = assemble_f1_instance()
    loop = make_f1_loop(instance)
    _source, events = make_bar_source(bar_count=2)
    carrier = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_c03r", instance=instance,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(events))
    sink = CertifiedProgressionSink(event_loop=loop, carriers={
        instance.runtime_instance_id: carrier})
    assert not sink((events[0],)).has_failures
    # РЕАЛЬНАЯ обработка рыночного события A (коммит экземпляра, БЕЗ
    # observe — окно коммитов).
    market_a = RuntimeEvent.from_mapping({
        "event_id": "market-update-c03r-a", "event_type":
        "MARKET_DATA_UPDATE", "instrument_id": instance.instrument_id,
        "event_time": "2026-01-05T10:12:30Z", "sequence_number": 2,
        "payload": {"price": 123.5}, "source": "stage_f1_fixture",
        "execution_run_id": DEFAULT_RUN_ID, "stream_epoch": 1})
    outcome_a = loop.run((market_a,)).outcomes[0]
    assert outcome_a.accepted is True
    # Атака: observe событие B (тот же seq, другой event_id/время) с
    # реальным исходом события A.
    market_b = RuntimeEvent.from_mapping({
        "event_id": "market-update-c03r-b", "event_type":
        "MARKET_DATA_UPDATE", "instrument_id": instance.instrument_id,
        "event_time": "2026-01-05T10:17:30Z", "sequence_number": 2,
        "payload": {"price": 999.9}, "source": "stage_f1_fixture",
        "execution_run_id": DEFAULT_RUN_ID, "stream_epoch": 1})
    digest_before = _carrier_digest(carrier)
    with pytest.raises(CarrierIntegrationError) as exc_info:
        carrier.observe_accepted(event=market_b, outcome=outcome_a)
    assert exc_info.value.reason_code == "PARITY_RUNTIME_WITNESS_MISMATCH"
    assert _carrier_digest(carrier) == digest_before
    # Подлинное событие A наблюдается штатно.
    assert carrier.observe_accepted(event=market_a,
                                    outcome=outcome_a) is None
    assert carrier.state_payload()["events_processed"] == 2


# ======================================================================================
# B-5/B-6: RUNTIME WITNESS В КОРРЕЛЯЦИИ (последний бар, два свидетельства)
# ======================================================================================

def test_c03r_correlation_witness_positive_and_summary_fields(delivered):
    """Позитив: штатный прогон — witness последнего бара сходится с
    носителем и экземпляром; сводка объявляет journal_source/
    journal_tail_verified/runtime_witness (детерминированная
    диагностика модели доверия 03R)."""
    carrier = delivered.carrier
    summary = correlate_delivery_report(
        certificates=carrier.certification_log, carrier=carrier,
        report=delivered.report)
    assert summary["payload_parity"] == "VERIFIED"
    assert summary["parity_journal_source"] == "carrier_parity_log"
    assert summary["parity_journal_tail_verified"] == 5
    assert summary["parity_runtime_witness"] == "verified"
    # Witness-поля реально согласованы (сами свидетельства).
    for source in (carrier.state_payload()["last_bar"],
                   delivered.instance.state_payload()["last_bar"]):
        for field in PARITY_FIELDS:
            assert getattr(carrier.parity_log[-1], field) == source[field]


def test_c03r_correlation_witness_refuses_detached_last_observation(
        delivered):
    """Корреляционный witness (B-5/B-6): ПОСЛЕДНЕЕ наблюдение явной
    ленты, расходящееся с last_bar носителя/экземпляра при непустом
    живом журнале — CORRELATION_LAST_BAR_WITNESS_MISMATCH. Атака:
    genuine-наблюдение другого (объектно иного) события на последней
    позиции не привязывает ленту к фактически обработанному потоку.
    (Перестановка двух позиций ловится позиционной привязкой — см.
    тесты Correction 03; здесь подменяется РОВНО хвост совместимой
    длины из genuine-объектов того же контура: позиции 3<->4.)"""
    carrier = delivered.carrier
    # Хвостовая подмена: две последние позиции обменяны местами —
    # позиционная привязка (Correction 03) отказывает по первой
    # несовпавшей позиции.
    parity = list(carrier.parity_log)
    parity[3], parity[4] = parity[4], parity[3]
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=carrier.certification_log, carrier=carrier,
            report=delivered.report, parity_records=parity)
    assert exc_info.value.reason_code in (
        "CORRELATION_PARITY_COVERAGE_MISMATCH",
        "CORRELATION_PARITY_JOURNAL_MISMATCH")


def test_c03r_correlation_witness_refuses_when_instance_diverged(
        tmp_path):
    """Отрыв ленты от живого экземпляра: носитель и лента согласованы,
    но живой экземпляр ушёл вперёд (доп. коммит без observe) —
    witness последнего бара против ЭКЗЕМПЛЯРА отказывает
    (CORRELATION_LAST_BAR_WITNESS_MISMATCH): корреляция пост-фактум
    обязана доказывать согласованность с ФАКТИЧЕСКИ обработанным
    потоком."""
    driver, carrier, instance = assemble_f1_driver(
        build_f1_dataset(tmp_path, rows=3), bar_count=3)
    report = driver.run()
    assert report.status == "DELIVERED"
    _source, events = make_bar_source(bar_count=4)
    loop = make_f1_loop(instance)
    outcome = loop.run((events[3],)).outcomes[0]
    assert outcome.accepted is True  # экземпляр впереди контура (окно)
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=carrier.certification_log, carrier=carrier,
            report=report)
    assert exc_info.value.reason_code == \
        "CORRELATION_LAST_BAR_WITNESS_MISMATCH"


# ======================================================================================
# B-4: АВТОРИТЕТНЫЙ ЖУРНАЛ — защита носителя и соответствие лент
# ======================================================================================

def test_c03r_carrier_journal_direct_assignment_refused(delivered):
    """B-4 (исходный PoC-3a): carrier._parity = (…), а также записи
    остальных защищённых полей контура обычным присваиванием —
    AttributeError; состояние контура побитово не изменяется.
    (Корреляция после отказа штатна — отказ не частичен.)"""
    carrier = delivered.carrier
    digest_before = _carrier_digest(carrier)
    fake = object()
    for attr in ("_parity", "_certificates", "_state", "_document",
                 "_instance", "_runtime_instance_id", "_execution_run_id",
                 "_instrument_id", "_stream_epoch", "_anchor",
                 "_block_instance_id"):
        with pytest.raises(AttributeError):
            setattr(carrier, attr, fake)
    assert _carrier_digest(carrier) == digest_before
    # Штатная корреляция после отказов — VERIFIED (отказы не частичны).
    summary = correlate_delivery_report(
        certificates=carrier.certification_log, carrier=carrier,
        report=delivered.report)
    assert summary["payload_parity"] == "VERIFIED"


def test_c03r_external_tape_diverging_from_live_journal_refused(tmp_path):
    """B-4/B-6 (главный случай соответствия журналу): ДВА РЕАЛЬНЫХ
    прогона с ПОБИТОВО совпадающими identity-строками (детерминированный
    генератор runtime_instance_id; тот же execution_run_id/instrument/
    epoch), но РАЗНЫМИ данными: лента+сертификаты+отчёт прогона A
    против контура прогона B (который реально обработал свои данные).
    Correction 03 давала VERIFIED (все привязки по identity-строкам
    сходятся); Correction 03R: хвост внешней ленты не соответствует
    живому авторитетному журналу контура B —
    CORRELATION_PARITY_JOURNAL_MISMATCH (fail-closed)."""
    # Прогон A: штатные данные (open=100.0+...).
    driver_a, carrier_a, _instance_a, report_a = _delivered_run(
        tmp_path / "a", rows=4, prefix="rti_same")
    # Прогон B: ТОТ ЖЕ runtime_prefix (совпадающие identity-строки),
    # ДРУГОЙ dataset (open=200.0+...).
    driver_b, carrier_b, _instance_b, report_b = _delivered_run(
        tmp_path / "b", rows=4, prefix="rti_same", base_open=200.0)
    # Identity-строки побитово совпадают (детерминизм генератора)…
    assert carrier_a.runtime_instance_id == \
        carrier_b.runtime_instance_id
    assert carrier_a.execution_run_id == carrier_b.execution_run_id
    assert carrier_a.instrument_id == carrier_b.instrument_id
    # …но данные РАЗНЫЕ.
    assert carrier_a.parity_log[0].open != carrier_b.parity_log[0].open
    # Атака: сертификаты/лента/отчёт прогона A в корреляцию контура B.
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=carrier_a.certification_log, carrier=carrier_b,
            report=report_a, parity_records=carrier_a.parity_log)
    assert exc_info.value.reason_code in (
        "CORRELATION_PARITY_JOURNAL_MISMATCH",
        "CORRELATION_LAST_BAR_WITNESS_MISMATCH")
    # Позитивный контроль: собственные ленты контура B — VERIFIED.
    summary = correlate_delivery_report(
        certificates=carrier_b.certification_log, carrier=carrier_b,
        report=report_b)
    assert summary["payload_parity"] == "VERIFIED"


def _delivered_run(directory, *, rows: int, prefix: str,
                   base_open: float = 100.0):
    """РЕАЛЬНЫЙ прогон с заданным runtime_prefix (identity-строки) и
    базовой ценой данных (dataset). Возвращает (driver, carrier,
    instance, report)."""
    from historical_engine.data_source import HistoricalDataSource, \
        InstrumentFileSpec
    directory.mkdir(parents=True, exist_ok=True)
    csv_path = directory / "f1.csv"
    header = "time,open,high,low,close,volume"
    rows_lines = []
    for index in range(rows):
        open_price = base_open + index * 0.5
        minute_of_day = 10 * 60 + 5 * index
        hour, minute = divmod(minute_of_day, 60)
        ts = f"2026-01-05T{hour:02d}:{minute:02d}:00Z"
        rows_lines.append(
            f"{ts},{open_price},{open_price + 2.0},{open_price - 1.0},"
            f"{open_price + 1.0},{1000.0 + 10 * index}")
    csv_path.write_text("\n".join([header] + rows_lines) + "\n",
                        encoding="utf-8")
    source = HistoricalDataSource()
    dataset = source.load([InstrumentFileSpec(
        figi=FIGI, ticker=TICKER, csv_path=str(csv_path),
        uid=f"uid-{prefix}")])
    instance = assemble_f1_instance(runtime_prefix=prefix)
    loop = make_f1_loop(instance)
    directory_binding = InstrumentDirectory()
    directory_binding.bind(figi=FIGI, ticker=TICKER,
                           instrument_id=INSTRUMENT_ID)
    _s, events = make_bar_source(bar_count=rows)
    carrier = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_fixture", instance=instance,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(events))
    sink = CertifiedProgressionSink(event_loop=loop, carriers={
        instance.runtime_instance_id: carrier})
    driver = HistoricalEventDriver(
        dataset=dataset, clock=SimulationClock(), runtime_sink=sink,
        instrument_directory=directory_binding,
        execution_run_id=DEFAULT_RUN_ID, stream_epoch=1)
    report = driver.run()
    assert report.status == "DELIVERED"
    return driver, carrier, instance, report


def test_c03r_journal_correspondence_same_content_passes(delivered):
    """Честная граница (задокументирована): лента, бит-в-бит равная
    живому журналу по содержимо+дайджест (восстановленная из
    сериализованных форм теми же значениями), проходит соответствие
    журналу — содержимое идентично подлинному; откат через
    restore_trusted_parity не меняет семантики."""
    carrier = delivered.carrier
    rebuilt = tuple(restore_trusted_parity(item.as_dict())
                    for item in carrier.parity_log)
    summary = correlate_delivery_report(
        certificates=carrier.certification_log, carrier=carrier,
        report=delivered.report, parity_records=rebuilt)
    assert summary["payload_parity"] == "VERIFIED"
    assert summary["parity_journal_source"] == \
        "caller_supplied_journal_matched"


# ======================================================================================
# B-7: IDENTITY СЕРТИФИКАТОВ ПРОТИВ КОНТУРА
# ======================================================================================

def _foreign_contour(tmp_path, prefix="rti_foreign_b7"):
    """Второй РЕАЛЬНЫЙ контур с ДРУГИМ runtime_instance_id (та же
    instrument/run identity) и его собственный прогон."""
    _d, carrier, _i, report = _delivered_run(
        tmp_path / "foreign", rows=4, prefix=prefix)
    return carrier, report


def test_c03r_foreign_certificate_whole_log_refused(tmp_path):
    """B-7 (PoC-4b аудита): сертификаты ЧУЖОГО контура (другой
    runtime_instance_id) при carrier= текущем — отказ по КАЖДОЙ
    позиции: CORRELATION_CERTIFICATE_CARRIER_MISMATCH. Подтверждено,
    что runtime_instance_id у контуров различается (не совпадение
    identity-строк)."""
    (tmp_path / "main").mkdir(parents=True, exist_ok=True)
    driver, carrier, instance = assemble_f1_driver(
        build_f1_dataset(tmp_path / "main", rows=4), bar_count=4)
    report = driver.run()
    assert report.status == "DELIVERED"
    foreign, _foreign_report = _foreign_contour(tmp_path / "foreign")
    assert foreign.runtime_instance_id != carrier.runtime_instance_id
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=foreign.certification_log, carrier=carrier,
            report=report, parity_records=carrier.parity_log)
    assert exc_info.value.reason_code == \
        "CORRELATION_CERTIFICATE_CARRIER_MISMATCH"
    assert "runtime_instance_id" in str(exc_info.value)


def test_c03r_foreign_certificate_single_and_mixed_refused(tmp_path):
    """B-7 матрица: подстановка ОДНОГО сертификата чужого контура и
    СМЕШАННОГО журнала (genuine текущего + чужой на позиции 2) —
    CORRELATION_CERTIFICATE_CARRIER_MISMATCH по каждой позиции."""
    (tmp_path / "main").mkdir(parents=True, exist_ok=True)
    driver, carrier, instance = assemble_f1_driver(
        build_f1_dataset(tmp_path / "main", rows=4), bar_count=4)
    report = driver.run()
    assert report.status == "DELIVERED"
    foreign, _foreign_report = _foreign_contour(tmp_path / "foreign")
    assert foreign.runtime_instance_id != carrier.runtime_instance_id
    genuine = carrier.certification_log
    # (1) один чужой сертификат на позиции 2.
    single = list(genuine)
    single[2] = foreign.certification_log[2]
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=single, carrier=carrier, report=report,
            parity_records=carrier.parity_log)
    assert exc_info.value.reason_code == \
        "CORRELATION_CERTIFICATE_CARRIER_MISMATCH"
    # (2) смешанный журнал (чужие на позициях 1 и 3).
    mixed = list(genuine)
    mixed[1] = foreign.certification_log[1]
    mixed[3] = foreign.certification_log[3]
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=mixed, carrier=carrier, report=report,
            parity_records=carrier.parity_log)
    assert exc_info.value.reason_code == \
        "CORRELATION_CERTIFICATE_CARRIER_MISMATCH"
    # Позитивный контроль: собственный журнал — VERIFIED.
    assert correlate_delivery_report(
        certificates=genuine, carrier=carrier,
        report=report)["payload_parity"] == "VERIFIED"


# ======================================================================================
# B-8: НОЛЬ СРАВНЕНИЙ — VERIFIED НЕВОЗМОЖЕН
# ======================================================================================

def test_c03r_zero_comparison_empty_report_refused(tmp_path):
    """B-8 (PoC-6b аудита): пустой DELIVERED-отчёт + пустые ленты +
    свежий контур — Correction 03 возвращала CORRELATED/VERIFIED при
    parity_fields_compared=0; Correction 03R — typed refusal
    CORRELATION_NO_PARITY_COMPARISON (ноль сравнений не может означать
    успешную проверку; вариант NOT_APPLICABLE не используется —
    предпочтение задания: typed refusal)."""
    _driver, _carrier, instance, report = _delivered_run(
        tmp_path / "run", rows=3, prefix="rti_b8")
    _source, events = make_bar_source(bar_count=3)
    fresh_carrier = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_b8_fresh", instance=instance,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(events))
    assert fresh_carrier.parity_log == ()
    empty_report = dataclasses.replace(
        report, status="DELIVERED", prepared_event_count=0,
        delivered_count=0, events=())
    with pytest.raises(CarrierIntegrationError) as exc_info:
        correlate_delivery_report(
            certificates=(), carrier=fresh_carrier, report=empty_report)
    assert exc_info.value.reason_code == "CORRELATION_NO_PARITY_COMPARISON"


def test_c03r_zero_comparison_non_bar_records_refused(tmp_path):
    """B-8 матрица (частичные сравнения): отчёт содержит ТОЛЬКО не-барные
    записи данного инструмента (event_type != BAR_CLOSED) — сравниваемый
    объём после фильтра пуст -> тот же typed refusal; «пустой объём ==
    пустая проверка» невозможен ни в одной форме."""
    (tmp_path / "main").mkdir(parents=True, exist_ok=True)
    driver, carrier, instance = assemble_f1_driver(
        build_f1_dataset(tmp_path / "main", rows=3), bar_count=3)
    report = driver.run()
    assert report.status == "DELIVERED"
    victim = report.events[0]
    non_bar = DeliveryRecord(
        index=victim.index, event_id="market-update-b8",
        event_type="MARKET_DATA_UPDATE", figi=victim.figi,
        ticker=victim.ticker, instrument_id=victim.instrument_id,
        event_time=victim.event_time,
        sequence_number=victim.sequence_number,
        stream_epoch=victim.stream_epoch, open=1.0, high=2.0, low=0.5,
        close=1.5, volume=10.0)
    non_bar_report = dataclasses.replace(
        report, events=(non_bar,), prepared_event_count=1,
        delivered_count=1)
    fresh_instance = assemble_f1_instance(runtime_prefix="rti_b8b")
    _src2, events2 = make_bar_source(bar_count=2)
    fresh_carrier = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_b8b", instance=fresh_instance,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(events2))
    with pytest.raises(CarrierIntegrationError) as exc_info:
        correlate_delivery_report(
            certificates=(), carrier=fresh_carrier,
            report=non_bar_report)
    assert exc_info.value.reason_code == "CORRELATION_NO_PARITY_COMPARISON"


def test_c03r_full_comparison_positive_control(delivered):
    """B-8 матрица (полные сравнения — позитивный контроль): все
    позиции фактически сравнены; VERIFIED объявлен ровно потому, что
    parity_fields_compared == 5 * len(records) > 0."""
    carrier = delivered.carrier
    summary = correlate_delivery_report(
        certificates=carrier.certification_log, carrier=carrier,
        report=delivered.report)
    assert summary["parity_fields_compared"] == \
        5 * len(delivered.report.events) > 0
    assert summary["payload_parity"] == "VERIFIED"


# ======================================================================================
# HARDENING: гварды фабрики, обход object.__new__, подкласс, pickle/copy
# ======================================================================================

def test_c03r_factory_requires_real_types(delivered):
    """Correction 03R: доверенная фабрика сама типопроверяет аргументы:
    синтетический носитель payload (SimpleNamespace) —
    SINK_EVENT_NOT_RUNTIME_EVENT; реальное событие с синтетическим
    исходом — SINK_OUTCOME_SHAPE_INVALID (повышение стоимости обхода
    T2.5; слой 3 — документированная граница)."""
    from historical_engine import carrier_integration
    fake_event = SimpleNamespace(
        event_id="forged", sequence_number=1,
        payload={"bar": {"open": 1.0, "high": 2.0, "low": 0.5,
                         "close": 1.5, "volume": 10.0}})
    fake_outcome = SimpleNamespace(runtime_instance_id="rti_forged")
    with pytest.raises(CarrierIntegrationError) as exc_info:
        carrier_integration._accepted_bar_parity(fake_event, fake_outcome)
    assert exc_info.value.reason_code == "SINK_EVENT_NOT_RUNTIME_EVENT"
    _source, events = make_bar_source(bar_count=1)
    with pytest.raises(CarrierIntegrationError) as exc_info:
        carrier_integration._accepted_bar_parity(events[0], fake_outcome)
    assert exc_info.value.reason_code == "SINK_OUTCOME_SHAPE_INVALID"


def test_c03r_object_new_bypass_typed_refusal(delivered):
    """Обход object.__new__ (сборка экземпляра без __init__, слоты
    пусты) в parity_records — TYPED refusal из закрытого словаря, а НЕ
    случайный AttributeError (Correction 03R: getattr-устойчивые чтения
    шага привязки и маркера/дайджеста). Пустой объект отсекается
    СЛОЕМ ПРИВЯЗКИ (позиция 1: COVERAGE — event_id/sequence отсутствуют);
    это документирует порядок слоёв отказа — каждый слой typed."""
    bypassed = object.__new__(AcceptedBarParity)
    carrier = delivered.carrier
    parity = list(carrier.parity_log)
    parity[1] = bypassed
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=carrier.certification_log, carrier=carrier,
            report=delivered.report, parity_records=parity)
    assert exc_info.value.reason_code in (
        "CORRELATION_PARITY_COVERAGE_MISMATCH",
        "PARITY_OBSERVATION_UNTRUSTED")


def test_c03r_subclass_property_shadowing_refused(delivered):
    """Подкласс с перекрытым свойством (обход через наследование,
    B-1 матрица), даже с ЗАПОЛНЕННЫМИ слотами genuine-значениями
    (сборка слоя 3 в самом тесте): позиционная привязка проходит, но
    ТОЧНАЯ проверка типа в корреляции отказывает —
    PARITY_OBSERVATION_UNTRUSTED; свойства подкласса не участвуют."""

    class EvilObservation(AcceptedBarParity):
        @property
        def open(self):  # noqa: D401 - подмена чтения
            return 999.0

    carrier = delivered.carrier
    genuine = carrier.parity_log[0]
    evil = object.__new__(EvilObservation)
    # Слой-3 сборка: слоты заполняются genuine-значениями (привязка
    # шага 1 сходится), но класс — НЕ доверенный.
    for name in ("_trust", "_event_id", "_sequence_number",
                 "_runtime_instance_id", "_execution_run_id",
                 "_instrument_id", "_stream_epoch", "_open", "_high",
                 "_low", "_close", "_volume", "_integrity_sha256"):
        object.__setattr__(evil, name, getattr(genuine, name))
    parity = list(carrier.parity_log)
    parity[0] = evil
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=carrier.certification_log, carrier=carrier,
            report=delivered.report, parity_records=parity)
    assert exc_info.value.reason_code == "PARITY_OBSERVATION_UNTRUSTED"
    # Позитив: точный тип не отвергает genuine-наблюдения.
    assert correlate_delivery_report(
        certificates=carrier.certification_log, carrier=carrier,
        report=delivered.report)["payload_parity"] == "VERIFIED"


def test_c03r_observation_pickle_and_copy_refused(delivered):
    """Сериализация/копирование наблюдения в обход доверенной фабрики
    (pickle/copy через setattr-восстановление) — отказ (fail-closed);
    легальный перенос между процессами — только as_dict() ->
    restore_trusted_parity (Correction 03)."""
    observation = delivered.carrier.parity_log[0]
    with pytest.raises(Exception):
        pickle.loads(pickle.dumps(observation))
    import copy
    with pytest.raises(Exception):
        copy.deepcopy(observation)


def test_c03r_non_protected_attributes_still_assignable(delivered):
    """Охрана __setattr__ контура точечная: защищённые поля отказывают,
    посторонние (незапланированные внешние атрибуты) не блокируются —
    охрана не ломает штатные расширения и не является ложной защитой
    «всего объекта» (слой 3 для незащищённых имён — граница
    документирована)."""
    carrier = delivered.carrier
    marker = ["diagnostic"]  # не защищённое имя
    carrier.diagnostic_marker = marker
    assert carrier.diagnostic_marker is marker


# ======================================================================================
# МУЛЬТИ-СЕГМЕНТ / RESTORE (сценарии §5 задания на модели 03R)
# ======================================================================================

def test_c03r_multi_segment_restart_with_witness_verified(tmp_path):
    """Сценарии §5: корректный рестарт (окно коммитов OPTION A) ->
    повторная доставка с witness'ом -> конкатенация genuine-лент ->
    CORRELATED/VERIFIED; подмена volume в записи ЛЮБОГО сегмента
    ловится; строгий restore и crash-window семантика без изменений."""
    # Сегмент 1: РЕАЛЬНЫЙ прогон 1..2 (драйвер, dataset 2 строки).
    seg1_dir = tmp_path / "seg1"
    seg1_dir.mkdir(parents=True, exist_ok=True)
    driver1, carrier1, instance1 = assemble_f1_driver(
        build_f1_dataset(seg1_dir, rows=2), bar_count=2)
    report1 = driver1.run()
    assert report1.status == "DELIVERED"
    tape1, parity1 = carrier1.certification_log, carrier1.parity_log
    carrier_snapshot = carrier1.snapshot()
    instance_snapshot = instance1.snapshot()
    # Окно: коммит runtime без observe (событие 3).
    _source, events6 = make_bar_source(bar_count=6)
    loop1 = make_f1_loop(instance1)
    result = loop1.run((events6[2],))
    assert result.outcomes[0].accepted is True
    assert instance1.state_payload()["events_processed"] == 3
    assert carrier1.state_payload()["events_processed"] == 2
    # РЕСТАРТ: экземпляр ПЕРВЫМ (зеркало курсора), контур — вторым.
    from runtime_orchestration import RuntimeLifecycleController
    fresh_instance = assemble_f1_instance(activate=False)
    fresh_instance.restore_snapshot(instance_snapshot)
    RuntimeLifecycleController().activate(fresh_instance)
    fresh_carrier = BarProgressionCarrierRuntime(
        block_instance_id=carrier1.block_instance_id,  # та же identity
        instance=fresh_instance, stream_epoch=1,
        opened_event_anchor=anchor_of_first_event(events6))
    fresh_carrier.restore_snapshot(carrier_snapshot)
    assert fresh_carrier.parity_log == ()
    # Сегмент 2: штатный sink доставляет 3..6 (повторная доставка;
    # observe-time witness свеж на каждом событии).
    fresh_sink = CertifiedProgressionSink(
        event_loop=make_f1_loop(fresh_instance),
        carriers={fresh_instance.runtime_instance_id: fresh_carrier})
    for event in events6[2:]:
        assert not fresh_sink((event,)).has_failures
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
            **{field: event.payload["bar"][field] for field in
               PARITY_FIELDS})
        for position, event in enumerate(events6[2:], start=2))
    combined_report = dataclasses.replace(
        report1, events=report1.events + segment2_records,
        prepared_event_count=6, delivered_count=6,
        last_event_time=segment2_records[-1].event_time,
        clock_final_time=segment2_records[-1].event_time)
    # Верификация 03R: конкатенация + witness последнего бара.
    summary = correlate_delivery_report(
        certificates=tape1 + tape2, carrier=fresh_carrier,
        report=combined_report, parity_records=parity1 + parity2)
    assert summary["status"] == "CORRELATED"
    assert summary["payload_parity"] == "VERIFIED"
    assert summary["parity_journal_tail_verified"] == 4
    assert summary["parity_runtime_witness"] == "verified"
    # Негативный контроль: подмена volume записи сегмента 1 ловится.
    records = list(combined_report.events)
    records[1] = dataclasses.replace(records[1], volume=1.0)
    forged = dataclasses.replace(combined_report, events=tuple(records))
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=tape1 + tape2, carrier=fresh_carrier,
            report=forged, parity_records=parity1 + parity2)
    assert exc_info.value.reason_code == "CORRELATION_PAYLOAD_MISMATCH"


def test_c03r_multi_segment_tampered_head_observation_refused(tmp_path):
    """Сценарий §5.16: подмена в «исторической» голове конкатенации —
    ин-плейс мутация наблюдения сегмента 1 обнаруживается
    самоподтверждением (Correction 03) ДО witness-слоя:
    PARITY_INTEGRITY_MISMATCH; VERIFIED недостижим."""
    seg1_dir = tmp_path / "seg1"
    seg1_dir.mkdir(parents=True, exist_ok=True)
    driver1, carrier1, instance1 = assemble_f1_driver(
        build_f1_dataset(seg1_dir, rows=2), bar_count=2)
    report1 = driver1.run()
    assert report1.status == "DELIVERED"
    tape1, parity1 = carrier1.certification_log, carrier1.parity_log
    carrier_snapshot = carrier1.snapshot()
    instance_snapshot = instance1.snapshot()
    _source, events6 = make_bar_source(bar_count=6)
    make_f1_loop(instance1).run((events6[2],))
    from runtime_orchestration import RuntimeLifecycleController
    fresh_instance = assemble_f1_instance(activate=False)
    fresh_instance.restore_snapshot(instance_snapshot)
    RuntimeLifecycleController().activate(fresh_instance)
    fresh_carrier = BarProgressionCarrierRuntime(
        block_instance_id=carrier1.block_instance_id, instance=fresh_instance,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(events6))
    fresh_carrier.restore_snapshot(carrier_snapshot)
    fresh_sink = CertifiedProgressionSink(
        event_loop=make_f1_loop(fresh_instance),
        carriers={fresh_instance.runtime_instance_id: fresh_carrier})
    for event in events6[2:]:
        assert not fresh_sink((event,)).has_failures
    tape2, parity2 = (fresh_carrier.certification_log,
                      fresh_carrier.parity_log)
    # Мутация «исторической» головы (слой 2: object.__setattr__).
    head_observation = parity1[0]
    object.__setattr__(head_observation, "_volume", 424242.0)
    records = tuple(report1.events)
    segment2_records = tuple(
        DeliveryRecord(
            index=position, event_id=event.event_id,
            event_type=event.event_type.value, figi=FIGI, ticker=TICKER,
            instrument_id=INSTRUMENT_ID, event_time=event.event_time,
            sequence_number=event.sequence_number,
            stream_epoch=event.stream_epoch,
            **{field: event.payload["bar"][field] for field in
               PARITY_FIELDS})
        for position, event in enumerate(events6[2:], start=2))
    combined = dataclasses.replace(
        report1, events=records + segment2_records,
        prepared_event_count=6, delivered_count=6,
        last_event_time=segment2_records[-1].event_time,
        clock_final_time=segment2_records[-1].event_time)
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=tape1 + tape2, carrier=fresh_carrier,
            report=combined, parity_records=parity1 + parity2)
    assert exc_info.value.reason_code == "PARITY_INTEGRITY_MISMATCH"


def test_c03r_restore_fail_closed_matrix(tmp_path):
    """Сценарии §5.15-5.21 (OPTION A без auto-repair): (1) restore
    рассогласованной пары (окно) — CONTOUR_RESTORE_CURSOR_MISMATCH,
    контур не изменён; (2) повторный restore — тот же отказ; (3)
    продолжение наблюдения после отказа restore невозможно без
    явного владельческого действия (контур остаётся на курсоре 0);
    (4) корректный restore с РЕАЛЬНЫМ witness'ом (экземпляр
    восстановлен первым) — succeeds и наблюдение продолжается."""
    seg_dir = tmp_path / "seg"
    seg_dir.mkdir(parents=True, exist_ok=True)
    driver1, carrier1, instance1 = assemble_f1_driver(
        build_f1_dataset(seg_dir, rows=2), bar_count=2)
    report1 = driver1.run()
    assert report1.status == "DELIVERED"
    tape1, parity1 = carrier1.certification_log, carrier1.parity_log
    carrier_snapshot = carrier1.snapshot()
    instance_snapshot = instance1.snapshot()
    _source, events6 = make_bar_source(bar_count=4)
    # Окно: экземпляр на 3, контур на 2. Снапшот экземпляра ПОСЛЕ окна —
    # материал для рассогласованного restore.
    make_f1_loop(instance1).run((events6[2],))
    window_instance_snapshot = instance1.snapshot()
    # (1) свежий контур: экземпляр восстановлен с ТОЧКИ 3 (после окна),
    # снапшот контура с ТОЧКИ 2 -> strict restore fail-closed
    # (CONTOUR_RESTORE_CURSOR_MISMATCH); контур побитово не изменён
    # (OPTION A: никакого auto-repair).
    from runtime_orchestration import RuntimeLifecycleController
    fresh_instance = assemble_f1_instance(activate=False)
    fresh_instance.restore_snapshot(window_instance_snapshot)
    RuntimeLifecycleController().activate(fresh_instance)
    assert fresh_instance.state_payload()["events_processed"] == 3
    fresh_carrier = BarProgressionCarrierRuntime(
        block_instance_id=carrier1.block_instance_id,
        instance=fresh_instance, stream_epoch=1,
        opened_event_anchor=anchor_of_first_event(events6))
    carrier_digest_before = _carrier_digest(fresh_carrier)
    for _attempt in (1, 2):
        with pytest.raises(CarrierIntegrationError) as exc_info:
            fresh_carrier.restore_snapshot(carrier_snapshot)
        assert exc_info.value.reason_code == \
            "CONTOUR_RESTORE_CURSOR_MISMATCH"
    assert _carrier_digest(fresh_carrier) == carrier_digest_before
    assert fresh_carrier.parity_log == ()
    # (3) продолжение после отказов restore невозможно: повторная
    # доставка события 3 экземпляру на точке 3 — DuplicateEvent
    # (accepted=False), observe такого исхода — typed refusal
    # (SINK_OUTCOME_SHAPE_INVALID); курсор контура (0) никто не «чинит».
    outcome = make_f1_loop(fresh_instance).run((events6[2],)).outcomes[0]
    assert outcome.accepted is False  # DuplicateEvent (H.3)
    with pytest.raises(CarrierIntegrationError) as exc_info:
        fresh_carrier.observe_accepted(event=events6[2], outcome=outcome)
    assert exc_info.value.reason_code == "SINK_OUTCOME_SHAPE_INVALID"
    assert _carrier_digest(fresh_carrier) == carrier_digest_before
    # (4) корректный путь владельца: экземпляр из ЕГО снапшота (на 2),
    # затем restore контура — пары согласованы; повторная доставка 3..4
    # с witness'ом проходит штатно; верификация 03R — VERIFIED.
    instance_restored = assemble_f1_instance(activate=False)
    instance_restored.restore_snapshot(instance_snapshot)
    RuntimeLifecycleController().activate(instance_restored)
    restored_carrier = BarProgressionCarrierRuntime(
        block_instance_id=carrier1.block_instance_id,
        instance=instance_restored, stream_epoch=1,
        opened_event_anchor=anchor_of_first_event(events6))
    restored_carrier.restore_snapshot(carrier_snapshot)
    sink = CertifiedProgressionSink(
        event_loop=make_f1_loop(instance_restored),
        carriers={instance_restored.runtime_instance_id: restored_carrier})
    for event in events6[2:]:
        assert not sink((event,)).has_failures
    assert len(restored_carrier.parity_log) == 2
    summary = correlate_delivery_report(
        certificates=tape1 + restored_carrier.certification_log,
        carrier=restored_carrier,
        report=_combined_report_4(report1, events6),
        parity_records=parity1 + tuple(restored_carrier.parity_log))
    assert summary["payload_parity"] == "VERIFIED"


def _combined_report_4(report1, events):
    """[FIXTURE] Комбинированный отчёт: записи сегмента 1 + записи
    событий 3..4 из РЕАЛЬНЫХ принятых событий (4 события логического
    прогона)."""
    segment2_records = tuple(
        DeliveryRecord(
            index=position, event_id=event.event_id,
            event_type=event.event_type.value, figi=FIGI, ticker=TICKER,
            instrument_id=INSTRUMENT_ID, event_time=event.event_time,
            sequence_number=event.sequence_number,
            stream_epoch=event.stream_epoch,
            **{field: event.payload["bar"][field] for field in
               PARITY_FIELDS})
        for position, event in enumerate(events[2:], start=2))
    return dataclasses.replace(
        report1, events=report1.events + segment2_records,
        prepared_event_count=4, delivered_count=4,
        last_event_time=segment2_records[-1].event_time,
        clock_final_time=segment2_records[-1].event_time)
