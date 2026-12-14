# historical_engine/tests/test_stage_f1_correction01_audit.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE F1. CORRECTION 01.
# Дополнительный инженерный аудит (три замечания владельца; НОВЫЙ файл —
# прежние F1-тесты не изменены ни одной строкой).
#
# СОДЕРЖАНИЕ (соответствие замечаниям владельца):
#   Замечание 1 (атомарность): механическое доказательство ДВУХ
#     РАЗДЕЛЬНЫХ коммитов (runtime первый, carrier второй), точного
#     состояния при терминации в окне между ними и исходов рестарта
#     для согласованной и рассогласованной durable-пары. Атомарность
#     МЕЖДУ коммитами НЕ заявляется: см. GAP-F1-C01-01 /
#     HE_P16_STAGE_F1_OWNER_DECISION_REGISTER.md (OD-F1-C01-01).
#   Замечание 2 (sequence gaps): реальный H.3 RuntimeInstance
#     отклоняет gap-событие (OutOfOrderEvent -> H3_REJECTED) ДО контура;
#     семантика Stage E codec (gaps разрешены, §6.8.2) НЕ изменена —
#     доказано прямым прогоном НЕИЗМЕНЁННОГО codec'а с gap-последовательностью
#     сертификатов (конструирование сертификатов тестовым слоем —
#     легальный [FIXTURE] приём, прецедент test_f1_correlation_detects_
#     extra_certificate).
#   Замечание 3 (DeliveryReport correlation): смешанный отчёт
#     (BAR_CLOSED + ПРИНЯТЫЙ runtime non-BAR event) — non-BAR запись
#     НЕ считается пропущенным сертификатом и НЕ двигает прогрессию;
#     отрицательный контроль: фильтр BAR_CLOSED не ослабляет
#     обнаружение пропусков.
#
# ЧЕСТНЫЕ МЕТКИ: состояния «терминации в окне» собираются штатными
# публичными вызовами (loop.run / observe_accepted) в той же
# последовательности, что и в CertifiedProgressionSink; DeliveryRecord
# не-BAR события строится тестовым слоем ([FIXTURE]), т.к. контракт
# HE-2 драйвера формирует ТОЛЬКО BAR_CLOSED записи (event_driver.py:
# §7, _stream_events пропускает не-барные события) — сам факт принятия
# не-BAR события реальным runtime в тесте РЕАЛЬНЫЙ (через sink -> loop
# -> dispatcher -> process_event).

from __future__ import annotations

import dataclasses
from types import SimpleNamespace

import pytest

from exit_contracts.carriers import (
    CALLER_ACCEPTANCE_STATUS_ACCEPTED,
    EVENT_TYPE_BAR_CLOSED,
    BarProgressionCodec,
    CertifiedAcceptedEvent,
)
from historical_engine.carrier_integration import (
    BarProgressionCarrierRuntime,
    CarrierIntegrationError,
    CertifiedProgressionSink,
    CorrelationMismatchError,
    correlate_delivery_report,
)
from historical_engine.clock import SimulationClock
from historical_engine.event_driver import DeliveryRecord, \
    HistoricalEventDriver
from runtime_orchestration import InstrumentDirectory, \
    RuntimeLifecycleController
from strategy_runtime.events import RuntimeEvent

from stage_f1_fixtures import (
    DEFAULT_RUN_ID,
    FIGI,
    INSTRUMENT_ID,
    TICKER,
    anchor_of_first_event,
    assemble_f1_instance,
    make_bar_source,
    make_f1_loop,
)

BLOCK_ID = "bar_progression_f1"


# --- локальная сборка РЕАЛЬНОГО контура (прецедент contour_env) -----------------------

def _build_contour(*, bar_count: int = 6) -> SimpleNamespace:
    instance = assemble_f1_instance()
    loop = make_f1_loop(instance)
    _source, events = make_bar_source(bar_count=bar_count)
    carrier = BarProgressionCarrierRuntime(
        block_instance_id=BLOCK_ID, instance=instance, stream_epoch=1,
        opened_event_anchor=anchor_of_first_event(events))
    sink = CertifiedProgressionSink(event_loop=loop, carriers={
        instance.runtime_instance_id: carrier})
    return SimpleNamespace(instance=instance, loop=loop, events=events,
                           carrier=carrier, sink=sink)


def _cursors(env) -> "tuple[int, int]":
    """(events_processed экземпляра, events_processed контейнера
    контура) — РЕАЛЬНЫЕ курсоры двух разных контейнеров."""
    return (env.instance.state_payload()["events_processed"],
            env.carrier.state_payload()["events_processed"])


# ======================================================================================
# ЗАМЕЧАНИЕ 1: атомарность — два раздельных коммита, окно, исходы рестарта
# ======================================================================================

def test_c01_commits_are_separate_and_ordered_runtime_first_carrier_second():
    """МЕХАНИКА КОММИТОВ (замечание 1): коммит реального RuntimeInstance
    выполняется ВНУТРИ loop.run (dispatcher -> process_event ->
    self._state = new_state, instance.py:519); коммит контура — в
    observe_accepted ПОСЛЕ возврата loop.run. Между ними существует
    окно, в котором экземпляр УЖЕ продвинут, а контур — ЕЩЁ нет.
    Завершение observe_accepted (тот же публичный вызов, что и в sink)
    синхронизирует пару в живом процессе. Атомарность МЕЖДУ коммитами
    НЕ заявляется (GAP-F1-C01-01)."""
    env = _build_contour()
    for event in env.events[:2]:
        assert not env.sink((event,)).has_failures
    assert _cursors(env) == (2, 2)

    # Точная последовательность sink: loop.run -> outcome -> observe.
    # Точка между двумя вызовами — РОВНО окно двух коммитов.
    outcome = env.loop.run((env.events[2],)).outcomes[0]
    assert outcome.accepted is True and outcome.reason_code == "OK"
    # В окне: экземпляр закоммитил событие 3, контур — ещё нет.
    assert _cursors(env) == (3, 2)
    # Живой процесс: завершение observe синхронизирует (тот же вызов,
    # что выполняет CertifiedProgressionSink после loop.run).
    certificate = env.carrier.observe_accepted(
        event=env.events[2], outcome=outcome)
    assert certificate is not None
    assert _cursors(env) == (3, 3)
    assert certificate.sequence_number == 3


def test_c01_termination_in_window_runtime_ahead_carrier_unchanged():
    """ТОЧНОЕ ПОВЕДЕНИЕ ПРИ ТЕРМИНАЦИИ В ОКНЕ (замечание 1): процесс
    остановлен между коммитом runtime и observe_accepted ->
    (a) экземпляр продвинут ровно на одно событие (событие N
    закоммичено, execution_trace содержит его запись);
    (b) контейнер контура побитово на предыдущей точке: state_sha256
    тот же, лента сертификации без сертификата N;
    (c) сертификат N НЕ существует (сертификация F0-OD-B требует
    завершённого observe — и не была вызвана);
    (d) направление рассогласования ЕДИНСТВЕННО возможно
    «экземпляр впереди контура» (observe вызывается только ПОСЛЕ
    коммита runtime; обратный порядок недостижим через sink)."""
    env = _build_contour()
    for event in env.events[:2]:
        assert not env.sink((event,)).has_failures
    digest_before = env.carrier.state_sha256()
    tape_before = env.carrier.certification_log

    # Терминация: loop.run вернулся (коммит runtime выполнен), observe
    # НЕ вызван (процесс остановлен в окне).
    outcome = env.loop.run((env.events[2],)).outcomes[0]
    assert outcome.accepted is True

    # (a) экземпляр продвинут; запись события в append-only журнале.
    assert _cursors(env) == (3, 2)
    trace_ids = {record.get("event_id")
                 for record in env.instance.execution_trace()
                 if record.get("kind") == "event"}
    assert env.events[2].event_id in trace_ids
    # (b) контур побитово на предыдущей точке.
    assert env.carrier.state_sha256() == digest_before
    # (c) сертификата N не существует.
    assert env.carrier.certification_log == tape_before
    assert len(tape_before) == 2
    assert env.events[2].event_id not in \
        {item.event_id for item in tape_before}


def test_c01_termination_in_window_consistent_pair_restart_resumes():
    """ИСХОД РЕСТАРТА A — согласуемая durable-пара (замечание 1):
    владелец снял снапшоты пары ДО доставки события N (оба на N-1);
    терминация в окне; рестарт: экземпляр восстанавливается ПЕРВЫМ
    (контракт зеркала курсора), контур — вторым; повторная доставка
    события N в новый прогон принимается, контур продолжает ленту;
    финальное состояние ПОБИТОВО равно непрерывному прогону (паритет
    рестарта, прецедент T-10). Потерянных/дважды применённых событий
    нет: эффект события N runtime теряется вместе с процессом и
    повторяется ШТАТНОЙ доставкой в новом прогоне (решение владельца)."""
    # Эталон: непрерывный прогон 1..6.
    reference = _build_contour()
    for event in reference.events:
        assert not reference.sink((event,)).has_failures

    # Прерванный прогон: события 1..2, durable-снапшоты пары на точке 2.
    env = _build_contour()
    for event in env.events[:2]:
        assert not env.sink((event,)).has_failures
    carrier_snapshot = env.carrier.snapshot()      # durable контур @2
    instance_snapshot = env.instance.snapshot()    # durable экземпляр @2

    # Терминация в окне на событии 3 (runtime commit без observe).
    outcome = env.loop.run((env.events[2],)).outcomes[0]
    assert outcome.accepted is True
    assert _cursors(env) == (3, 2)                 # окно зафиксировано

    # РЕСТАРТ: свежая сборка той же identity (INITIALIZED — целевой
    # статус restore_snapshot H.3); экземпляр ПЕРВЫМ.
    fresh_instance = assemble_f1_instance(activate=False)
    assert fresh_instance.identity.as_dict() == \
        env.instance.identity.as_dict()
    fresh_instance.restore_snapshot(instance_snapshot)
    RuntimeLifecycleController().activate(fresh_instance)
    fresh_carrier = BarProgressionCarrierRuntime(
        block_instance_id=BLOCK_ID, instance=fresh_instance,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(env.events))
    fresh_carrier.restore_snapshot(carrier_snapshot)   # зеркало: 2 == 2

    # Повторная доставка события 3 (новый прогон; событие не дубликат:
    # восстановленный processed_event_ids содержит только 1..2).
    fresh_loop = make_f1_loop(fresh_instance)
    fresh_sink = CertifiedProgressionSink(event_loop=fresh_loop, carriers={
        fresh_instance.runtime_instance_id: fresh_carrier})
    for event in env.events[2:]:
        result = fresh_sink((event,))
        assert not result.has_failures

    # Паритет рестарта: побитово равен непрерывному прогону.
    assert fresh_carrier.state_sha256() == \
        reference.carrier.state_sha256()
    assert fresh_carrier.progression_view().as_jsonable() == \
        reference.carrier.progression_view().as_jsonable()
    assert fresh_carrier.progression_view().progression_count == 6
    assert [item.sequence_number
            for item in fresh_carrier.certification_log] == [3, 4, 5, 6]


def test_c01_termination_in_window_desynced_pair_restore_refused():
    """ИСХОД РЕСТАРТА B — рассогласованная durable-пара (замечание 1):
    снапшот экземпляра снят ПОСЛЕ коммита события N (в окне, до краша),
    снапшот контура — до N; рестарт восстанавливает экземпляр на N,
    контур требует N-1 -> зеркало курсора отказывает
    CONTOUR_RESTORE_CURSOR_MISMATCH (fail-closed; молчаливое
    рассогласование невозможно; контур после отказа побитово не
    изменён). Устранение самого окна — GAP-F1-C01-01 / OD-F1-C01-01,
    не реализуется в F1 (требует изменения защищённой архитектуры)."""
    env = _build_contour()
    for event in env.events[:2]:
        assert not env.sink((event,)).has_failures
    carrier_snapshot = env.carrier.snapshot()      # durable контур @2
    # Терминация в окне; снапшот экземпляра снят в окне (после коммита
    # события 3, до остановки процесса).
    env.loop.run((env.events[2],))
    instance_snapshot = env.instance.snapshot()    # durable экземпляр @3

    # РЕСТАРТ: экземпляр восстановлен на 3 (его собственный снапшот;
    # INITIALIZED — целевой статус restore).
    fresh_instance = assemble_f1_instance(activate=False)
    fresh_instance.restore_snapshot(instance_snapshot)
    assert fresh_instance.state_payload()["events_processed"] == 3
    fresh_carrier = BarProgressionCarrierRuntime(
        block_instance_id=BLOCK_ID, instance=fresh_instance,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(env.events))
    with pytest.raises(CarrierIntegrationError) as exc_info:
        fresh_carrier.restore_snapshot(carrier_snapshot)
    assert exc_info.value.reason_code == "CONTOUR_RESTORE_CURSOR_MISMATCH"
    # Отказ не оставил частичного restore (контур на начальной точке).
    assert fresh_carrier.state_payload()["events_processed"] == 0


def test_c01_owner_snapshot_misalignment_reverse_direction_refused():
    """Зеркало курсора выявляет рассогласование В ОБЕ СТОРОНЫ (замечание
    1, полнота защиты): owner снял снапшот контура после события 3,
    а снапшот экземпляра — только после события 1 (перекрёстная
    каденция снапшотов владельца; через sink-поток направление «контур
    впереди» недостижимо, но рассинхронизированная каденция снапшотов
    владельца может дать такую durable-пару). Рестарт: экземпляр на 1,
    контур требует 3 -> CONTOUR_RESTORE_CURSOR_MISMATCH (fail-closed;
    направление «контур впереди» обнаруживается так же надёжно)."""
    ahead_env = _build_contour()
    for event in ahead_env.events[:3]:
        assert not ahead_env.sink((event,)).has_failures
    carrier_snapshot = ahead_env.carrier.snapshot()   # durable контур @3

    behind_env = _build_contour()
    assert not behind_env.sink((behind_env.events[0],)).has_failures
    instance_snapshot = behind_env.instance.snapshot()  # durable @1

    fresh_instance = assemble_f1_instance(activate=False)
    fresh_instance.restore_snapshot(instance_snapshot)
    assert fresh_instance.state_payload()["events_processed"] == 1
    fresh_carrier = BarProgressionCarrierRuntime(
        block_instance_id=BLOCK_ID, instance=fresh_instance,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(
            ahead_env.events))
    with pytest.raises(CarrierIntegrationError) as exc_info:
        fresh_carrier.restore_snapshot(carrier_snapshot)
    assert exc_info.value.reason_code == "CONTOUR_RESTORE_CURSOR_MISMATCH"


# ======================================================================================
# ЗАМЕЧАНИЕ 2: sequence gaps — реальный runtime против семантики Stage E
# ======================================================================================

def test_c01_real_runtime_rejects_sequence_gap_before_carrier():
    """РЕАЛЬНЫЙ H.3 RuntimeInstance ЗАПРЕЩАЕТ gap в принятом потоке
    (замечание 2): событие с sequence_number=4 при курсоре 2 (пропуск 3)
    -> process_event OutOfOrderEvent -> DispatchOutcome
    accepted=False, reason_code=H3_REJECTED (dispatcher.py:207-218) ->
    sink возвращает результат драйверу как есть (HE-2-A) и НЕ вызывает
    observe_accepted: gap-событие не доходит до контура и не доходит до
    Stage E codec'а. Состояние экземпляра и контура побитово не
    изменены (транзакционность H.3). Штатное событие 3 после попытки
    gap принимается — попытка gap ничего не разрушила."""
    env = _build_contour()
    for event in env.events[:2]:
        assert not env.sink((event,)).has_failures
    digest_instance = env.instance.state_sha256()
    digest_carrier = env.carrier.state_sha256()
    tape_before = env.carrier.certification_log

    gap_event = RuntimeEvent.from_mapping({
        "event_id": "bar_closed-000004-gap-attempt",
        "event_type": "BAR_CLOSED",
        "instrument_id": env.instance.instrument_id,
        "event_time": "2026-01-05T10:26:00Z",
        "sequence_number": 4,          # пропуск 3 при курсоре 2
        "payload": dict(env.events[3].payload),
        "source": "stage_f1_fixture",
        "execution_run_id": DEFAULT_RUN_ID,
        "stream_epoch": 1,
    })
    result = env.sink((gap_event,))
    assert result.has_failures
    assert len(result.outcomes) == 1
    assert result.outcomes[0].accepted is False
    assert result.outcomes[0].reason_code == "H3_REJECTED"
    assert "непрерывную последовательность" in result.outcomes[0].error
    # Контур не видел событие: побитово та же точка.
    assert env.carrier.state_sha256() == digest_carrier
    assert env.carrier.certification_log == tape_before
    assert env.instance.state_sha256() == digest_instance
    # Штатное продолжение: событие 3 принимается, лента продолжается.
    result = env.sink((env.events[2],))
    assert not result.has_failures
    assert [item.sequence_number
            for item in env.carrier.certification_log] == [1, 2, 3]


def test_c01_stage_e_codec_gap_tolerance_unchanged():
    """СЕМАНТИКА STAGE E НЕ ИЗМЕНЕНА (замечание 2): НЕИЗМЕНЁННЫЙ
    BarProgressionCodec (защищённый файл, SHA в audit) допускает
    gap-последовательность сертификатов — progression_count независим
    от разностей sequence_number (§6.8.2, bar_progression.py:451-452:
    «Sequence gaps разрешены; разности sequence_number НИГДЕ не
    вычисляются»). Условие контура
    sequence_number == events_processed + 1 — инвариант ПОЛНОТЫ
    НАБЛЮДЕНИЯ контура (зеркало H.3), НЕ ограничение носителя.
    Сертификаты последовательностей 2 и 5 (gap 3..4) сконструированы
    ТЕСТОВЫМ слоем ([FIXTURE]) поверх РЕАЛЬНОЙ identity сборки —
    прецедент тестового конструирования в
    test_f1_correlation_detects_extra_certificate."""
    instance = assemble_f1_instance()
    _source, events = make_bar_source(bar_count=5)
    anchor = anchor_of_first_event(events)
    document = BarProgressionCodec.build_initial(
        block_instance_id="bar_progression_c01_gap",
        runtime_instance_id=instance.runtime_instance_id,
        execution_run_id=instance.execution_run_id,
        instrument_id=instance.instrument_id,
        stream_epoch=1, opened_event_anchor=anchor)

    def test_certificate(sequence: int) -> CertifiedAcceptedEvent:
        return CertifiedAcceptedEvent(
            event_id=f"bar_closed-{sequence:06d}-c01-gap-proof",
            event_type=EVENT_TYPE_BAR_CLOSED, sequence_number=sequence,
            runtime_instance_id=instance.runtime_instance_id,
            execution_run_id=instance.execution_run_id,
            instrument_id=instance.instrument_id, stream_epoch=1,
            acceptance_status=CALLER_ACCEPTANCE_STATUS_ACCEPTED)

    # gap 3..4: последовательность сертификатов 2, затем 5.
    advanced = BarProgressionCodec.advance(document,
                                           event=test_certificate(2))
    advanced = BarProgressionCodec.advance(advanced,
                                           event=test_certificate(5))
    view = BarProgressionCodec.restore(
        BarProgressionCodec.persist(advanced),
        expected_block_instance_id="bar_progression_c01_gap",
        expected_runtime_instance_id=instance.runtime_instance_id,
        expected_execution_run_id=instance.execution_run_id,
        expected_instrument_id=instance.instrument_id,
        expected_stream_epoch=1, expected_opened_event_anchor=anchor)
    assert view.progression_count == 2          # по ОДНОМУ на событие
    assert view.last_bar_sequence_number == 5   # gap не «чинится»
    assert view.last_bar_event_id == "bar_closed-000005-c01-gap-proof"


# ======================================================================================
# ЗАМЕЧАНИЕ 3: DeliveryReport correlation — объём сравнения = BAR_CLOSED
# ======================================================================================

def _mixed_report_fixture(tmp_path) -> SimpleNamespace:
    """РЕАЛЬНЫЙ прогон 5 баров (driver -> sink -> loop -> dispatcher ->
    process_event) + РЕАЛЬНО принятое runtime не-барное событие
    (sequence 6, штатный sink) + смешанный DeliveryReport: реальные
    BAR_CLOSED записи отчёта + тестовая DeliveryRecord не-барного
    события ([FIXTURE]: контракт HE-2 формирует только BAR_CLOSED
    записи — event_driver.py:_stream_events; сама НЕ-барная запись
    моделирует гипотетическую композицию, доставляющую принятые
    события других типов)."""
    instance = assemble_f1_instance()
    loop = make_f1_loop(instance)
    _source, events = make_bar_source(bar_count=6)
    carrier = BarProgressionCarrierRuntime(
        block_instance_id=BLOCK_ID, instance=instance, stream_epoch=1,
        opened_event_anchor=anchor_of_first_event(events))
    sink = CertifiedProgressionSink(event_loop=loop, carriers={
        instance.runtime_instance_id: carrier})
    directory = InstrumentDirectory()
    directory.bind(figi=FIGI, ticker=TICKER, instrument_id=INSTRUMENT_ID)
    driver = HistoricalEventDriver(
        dataset=build_dataset(tmp_path), clock=SimulationClock(),
        runtime_sink=sink, instrument_directory=directory,
        execution_run_id=DEFAULT_RUN_ID, stream_epoch=1)
    report = driver.run()
    assert report.status == "DELIVERED"
    assert report.delivered_count == 5

    # РЕАЛЬНО принятое не-барное событие (тот же поток, sequence 6):
    # sink -> loop -> dispatcher -> process_event, курсор экземпляра 6.
    market_event = RuntimeEvent.from_mapping({
        "event_id": "market-update-c01-mixed-1",
        "event_type": "MARKET_DATA_UPDATE",
        "instrument_id": instance.instrument_id,
        "event_time": "2026-01-05T10:26:00Z",
        "sequence_number": 6,
        "payload": {"price": 101.5},
        "source": "stage_f1_fixture",
        "execution_run_id": DEFAULT_RUN_ID,
        "stream_epoch": 1,
    })
    result = sink((market_event,))
    assert not result.has_failures
    assert result.outcomes[0].accepted is True
    assert carrier.state_payload()["events_processed"] == 6
    assert carrier.progression_view().progression_count == 5  # не двинул
    assert len(carrier.certification_log) == 5

    # Смешанный отчёт: 5 реальных BAR_CLOSED записей + тестовая запись
    # принятого не-барного события (OHLCV не значимы для non-BAR и
    # корреляцией не читаются — сравнение identity-only).
    market_record = DeliveryRecord(
        index=5, event_id=market_event.event_id,
        event_type="MARKET_DATA_UPDATE", figi=FIGI, ticker=TICKER,
        instrument_id=INSTRUMENT_ID, event_time=market_event.event_time,
        sequence_number=6, stream_epoch=1,
        open=0.0, high=0.0, low=0.0, close=0.0, volume=0.0)
    mixed_report = dataclasses.replace(
        report, events=report.events + (market_record,),
        prepared_event_count=6, delivered_count=6)
    assert len(mixed_report.events) == 6
    return SimpleNamespace(report=report, mixed_report=mixed_report,
                           carrier=carrier, market_event=market_event)


def build_dataset(tmp_path):
    """Синтетический dataset HE-1 на 5 строк (штатный загрузчик)."""
    from stage_f1_fixtures import build_f1_dataset
    return build_f1_dataset(tmp_path, rows=5)


def test_c01_mixed_report_non_bar_record_not_missing_certificate(tmp_path):
    """СМЕШАННЫЙ ОТЧЁТ (замечание 3): один DeliveryReport содержит
    BAR_CLOSED записи и запись ПРИНЯТОГО non-BAR события. Non-BAR
    запись:
      (a) НЕ считается пропущенным сертификатом (корреляция сравнивает
          ленту сертификации ТОЛЬКО с принятыми BAR_CLOSED записями
          инструмента — объём сертификации producer'а F0-OD-B);
      (b) НЕ двигает прогрессию (progression_count == 5);
      (c) видна в сводке честно (non_bar_closed_records_skipped),
          никакой маскировки.
    Отрицательный контроль: лента без одного сертификата на ТОМ ЖЕ
    смешанном отчёте -> «пропущенные сертификаты» — фильтр BAR_CLOSED
    не ослабил обнаружение пропусков."""
    env = _mixed_report_fixture(tmp_path)
    tape = env.carrier.certification_log
    assert len(tape) == 5

    summary = correlate_delivery_report(
        certificates=tape, carrier=env.carrier,
        report=env.mixed_report)
    assert summary["status"] == "CORRELATED"
    assert summary["certificate_count"] == 5
    assert summary["record_count"] == 5          # только BAR_CLOSED
    assert summary["non_bar_closed_records_skipped"] == 1
    assert summary["report_records_total"] == 6
    # (b) non-BAR не двигает прогрессию.
    assert summary["progression_count"] == 5
    assert summary["last_bar_sequence_number"] == 5
    assert summary["last_bar_event_id"] != env.market_event.event_id
    # Чистый отчёт (без не-барной записи) даёт те же решения паритета.
    clean_summary = correlate_delivery_report(
        certificates=tape, carrier=env.carrier, report=env.report)
    assert clean_summary["status"] == "CORRELATED"
    assert clean_summary["non_bar_closed_records_skipped"] == 0

    # Отрицательный контроль: пропуск сертификата обнаруживается.
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=tape[:-1], carrier=env.carrier,
            report=env.mixed_report)
    assert exc_info.value.reason_code == \
        "CORRELATION_CERTIFICATES_VS_RECORDS_MISMATCH"
    assert "пропущенные" in str(exc_info.value)


def test_c01_mixed_report_progression_view_untouched_by_non_bar(tmp_path):
    """Носитель после принятого не-барного события: payload блоков в
    контейнерном RuntimeState реставрируется строгим restore с полной
    identity, progression/last_bar не изменены не-барным событием
    (§6.8.4); корреляция с чистым отчётом CORRELATED."""
    env = _mixed_report_fixture(tmp_path)
    view = env.carrier.progression_view()
    assert view.progression_count == 5
    assert view.last_bar_sequence_number == 5
    tape = env.carrier.certification_log
    summary = correlate_delivery_report(
        certificates=tape, carrier=env.carrier, report=env.report)
    assert summary["status"] == "CORRELATED"
    assert summary["progression_count"] == 5
