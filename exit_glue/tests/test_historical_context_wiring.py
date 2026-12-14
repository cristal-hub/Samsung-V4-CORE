# exit_glue/tests/test_historical_context_wiring.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE D.
# Матрица wiring Stage D (ТЗ §10; спецификация §18.4 HC-P-1…HC-P-8 в
# интеграционной форме) + adversarial-тесты + AST-границы импорта.
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.
#
# УРОВНИ ТЕСТОВ (§18.8: никакая симуляция не выдаётся за production-
# интеграцию):
#   * [INTEGRATION] — РЕАЛЬНЫЕ объекты HE-1/HE-2: HistoricalDataSource
#     загружает временные CSV (tmp_path), HistoricalEventDriver доставляет
#     BAR_CLOSED в recording-sink (синглтон-кортежи, штатный контракт
#     sink) и возвращает настоящий DeliveryReport; wiring работает на
#     этих объектах. Это НЕ production composition call-site: wiring —
#     standalone/testable компонент (ТЗ §9/§14/§17).
#   * [CONTRACT-SIM] — duck-typed симуляции формы dataset/report для
#     adversarial-ветвей provenance-конвейера; ТОЛЬКО контрактная
#     проверка wiring-логики, не доказательство интеграции.
#   * AST/рантайм — границы импорта (ТЗ §11) и направление зависимостей
#     в чистом интерпретаторе.
#
# КЛЮЧЕВЫЕ ИНВАРИАНТЫ: окно только из принятых записей успешного
# DELIVERED-отчёта (I-1); строгое `<` (I-2); дубликат не считается
# дважды (I-6); никаких нулей (I-13); BlockExecutionContext v1 не
# упоминается вовсе; Stage C wiring не затрагивается.

from __future__ import annotations

import ast
import hashlib
import os
import subprocess
import sys
from dataclasses import FrozenInstanceError
from types import MappingProxyType, SimpleNamespace

import pytest

from exit_contracts.errors import (
    HistoricalContextInsufficientError,
    HistoricalContextLookaheadError,
)
from exit_contracts.historical_context import (
    HistoricalContext,
    HistoricalContextStatus,
    recomputed_historical_context_sha256,
)
from exit_contracts.providers.historical_context_provider import (
    EVENT_TYPE_BAR_CLOSED,
    REASON_FACTORY_REFUSED,
    REASON_SOURCE_PROVENANCE_INVALID,
    REASON_SOURCE_RECORDS_INVALID,
    REASON_SOURCE_UNAVAILABLE,
    BarWindowSource,
    HistoricalProviderStatus,
    HistoricalWindowRequest,
    SOURCE_PROVENANCE_INVALID,
    SOURCE_RECORDS_INVALID,
    SOURCE_UNAVAILABLE,
    SourceReadError,
)
from exit_glue.historical_context_wiring import (
    WIRING_BOUND_EVENT_DUPLICATE,
    WIRING_BOUND_EVENT_EPOCH_MISMATCH,
    WIRING_BOUND_EVENT_INSTRUMENT_MISMATCH,
    WIRING_BOUND_EVENT_NOT_PROVEN,
    WIRING_BOUND_EVENT_SEQUENCE_MISMATCH,
    WIRING_BOUND_EVENT_SEQUENCE_TYPE_INVALID,
    WIRING_BOUND_EVENT_TYPE_NOT_BAR_CLOSED,
    WIRING_CONTEXT_RECEPTION_FAILED,
    WIRING_IDENTITY_STRUCTURE_INVALID,
    WIRING_RESULT_INVARIANT_VIOLATED,
    WIRING_RUN_IDENTITY_MISMATCH,
    WIRING_SOURCE_STRUCTURE_INVALID,
    WIRING_STREAM_EPOCH_MISMATCH,
    HistoricalContextProvisioningError,
    HistoricalContextWiring,
    HistoricalDatasetDeliveryWindowSource,
    HistoricalProvisioningOutcome,
    HistoricalProvisioningProvenance,
)

# --- РЕАЛЬНЫЕ объекты HE-1/HE-2 (интеграционная среда; conftest
#     exit_glue/tests добавляет корень репозитория в sys.path).
#     Импорт decision_engine ПОДКЛЮЧАЕТ корни принятой базы H.2/H.3 к
#     sys.path — задокументированное поведение принятого пакета
#     (decision_engine/__init__.py: _bootstrap_base_paths); исторический
#     движок (historical_engine.*) требует H.3 strategy_runtime. -------

import decision_engine  # noqa: F401  (bootstrap H.2/H.3 base paths)

from historical_engine.data_source import (
    HistoricalDataSource,
    InstrumentFileSpec,
)
from historical_engine.event_driver import (
    EventDriverDeliveryError,
    HistoricalEventDriver,
)
from historical_engine.clock import SimulationClock
from runtime_orchestration.instrument_directory import InstrumentDirectory
from strategy_runtime.events import RuntimeEventType

# --- константы интеграционного стенда (не торговые параметры) --------------

FIGI = "BBG000000009"
TICKER = "SBER"
INSTRUMENT = "sber_test"
RUN = "run_stage_d_1"
EPOCH = 1
CSV_HEADER = "time,open,high,low,close,volume\n"


def _csv_row(minute: int, close: float) -> str:
    hour = 10 + minute // 60
    return (f"2025-06-02T{hour:02d}:{minute % 60:02d}:00Z,"
            f"{close - 0.5:.2f},{close + 0.5:.2f},{close - 1.0:.2f},"
            f"{close:.2f},1000\n")


def _write_csv(path, closes) -> None:
    lines = [CSV_HEADER]
    for minute, close in enumerate(closes):
        lines.append(_csv_row(minute, close))
    path.write_text("".join(lines), encoding="utf-8")


def _build_dataset(tmp_path, closes, *, figi=FIGI, ticker=TICKER):
    csv_path = tmp_path / f"{figi}.csv"
    _write_csv(csv_path, closes)
    source = HistoricalDataSource()
    return source.load([InstrumentFileSpec(figi=figi, ticker=ticker,
                                           csv_path=csv_path)])


def _directory(*, figi=FIGI, ticker=TICKER, instrument_id=INSTRUMENT):
    directory = InstrumentDirectory()
    directory.bind(figi=figi, ticker=ticker, instrument_id=instrument_id)
    return directory


class _RecordingSink:
    """Простой sink (штатный контракт HE-2: один позиционный аргумент —
    синглтон-кортеж RuntimeEvent; None = семантика приёма HE-2)."""

    def __init__(self, *, fail_after: int | None = None) -> None:
        self.recorded = []
        self.calls = 0
        self._fail_after = fail_after

    def __call__(self, events) -> None:
        self.calls += 1
        if self._fail_after is not None and self.calls > self._fail_after:
            raise RuntimeError("sink failure (fixture)")
        self.recorded.extend(events)


def _run_driver(dataset, directory, *, run=RUN, epoch=EPOCH,
                sink=None):
    """Запуск реального драйвера HE-2; возвращает DeliveryReport."""
    driver = HistoricalEventDriver(
        dataset=dataset, clock=SimulationClock(),
        runtime_sink=sink if sink is not None else _RecordingSink(),
        instrument_directory=directory, execution_run_id=run,
        stream_epoch=epoch, source_label="hep16_stage_d_test")
    return driver.run()


def _bound_for(report, *, instrument_id=INSTRUMENT, sequence: int):
    """bound event = РЕАЛЬНОЕ принятое событие отчёта (event_id берётся
    из DeliveryRecord — никакой выдуманной identity)."""
    for record in report.events:
        if record.instrument_id == instrument_id and \
                record.sequence_number == sequence:
            return record.event_id
    raise AssertionError(f"нет принятого события seq={sequence}")


def _provision(wiring, report, *, instrument_id=INSTRUMENT,
               sequence=4, min_bars=None, run=RUN, epoch=EPOCH):
    bound_event_id = _bound_for(report, instrument_id=instrument_id,
                                sequence=sequence)
    return wiring.provision(
        runtime_instance_id="rti-stage-d-1",
        execution_run_id=run,
        instrument_id=instrument_id,
        stream_epoch=epoch,
        bound_event_id=bound_event_id,
        bound_event_sequence=sequence,
        min_bars_required=min_bars)


# =============================================================================
# [INTEGRATION] HC-P-1…HC-P-8 на реальных объектах HE-1/HE-2
# =============================================================================

def test_integration_window_from_dataset(tmp_path):
    """HC-P-1 [INTEGRATION]: окно из принятого DELIVERED-отчёта реального
    драйвера: строго предшествующие принятые BAR_CLOSED, oldest ->
    newest, значения — зеркало CSV."""
    dataset = _build_dataset(tmp_path, [10.0, 10.5, 11.0, 11.5, 12.0])
    report = _run_driver(dataset, _directory())
    assert report.status == "DELIVERED"
    wiring = HistoricalContextWiring(dataset, report)
    outcome = _provision(wiring, report, sequence=4)
    assert outcome.provider_status is HistoricalProviderStatus.PROVISIONED
    assert outcome.reason is None
    context = outcome.context
    assert isinstance(context, HistoricalContext)
    assert tuple(bar.sequence_number for bar in context.bars) == (1, 2, 3)
    assert context.bars[0].close == 10.0
    assert context.bars[-1].close == 11.0
    assert context.oldest_sequence == 1
    assert context.newest_sequence == 3
    assert context.status is HistoricalContextStatus.COMPLETE
    # identity конверта = identity прогона драйвера
    assert context.execution_run_id == RUN
    assert context.stream_epoch == EPOCH
    assert context.instrument_id == INSTRUMENT


def test_integration_eligibility_after_acceptance_only(tmp_path):
    """HC-P-2 [INTEGRATION]: окно строится ТОЛЬКО из DELIVERED-отчёта:
    реальный отказ sink'а -> STOPPED_DELIVERY_ERROR -> typed refusal
    (никогда не окно из префикса неполного отчёта). bound event берётся
    из ПАРАЛЛЕЛЬНОГО успешного прогона на том же наборе (схема event_id
    детерминирована набором+прогоном+эпохой — public behavior HE-2)."""
    dataset = _build_dataset(tmp_path, [10.0, 10.5, 11.0, 11.5])
    reference_report = _run_driver(dataset, _directory())
    assert reference_report.status == "DELIVERED"
    bound_event_id = _bound_for(reference_report, sequence=2)
    failing_sink = _RecordingSink(fail_after=1)
    driver = HistoricalEventDriver(
        dataset=dataset, clock=SimulationClock(),
        runtime_sink=failing_sink, instrument_directory=_directory(),
        execution_run_id=RUN, stream_epoch=EPOCH,
        source_label="hep16_stage_d_test")
    with pytest.raises(EventDriverDeliveryError):
        driver.run()
    # драйвер fail-closed: отчёт честный, delivery остановлена
    report = driver.report
    assert report.status == "STOPPED_DELIVERY_ERROR"
    assert report.delivered_count < report.prepared_event_count
    wiring = HistoricalContextWiring(dataset, report)
    outcome = wiring.provision(
        runtime_instance_id="rti-stage-d-1",
        execution_run_id=RUN,
        instrument_id=INSTRUMENT,
        stream_epoch=EPOCH,
        bound_event_id=bound_event_id,
        bound_event_sequence=2,
        min_bars_required=None)
    assert outcome.provider_status is HistoricalProviderStatus.INVALID
    assert REASON_SOURCE_PROVENANCE_INVALID in outcome.reason
    assert "REPORT_NOT_DELIVERED" in outcome.reason
    assert outcome.context is None


def test_integration_ordering_strict(tmp_path):
    """HC-P-3 [INTEGRATION]: реальный DELIVERED-отчёт несёт
    монотонную per-instrument последовательность; окно oldest -> newest;
    дубликатов нет."""
    dataset = _build_dataset(
        tmp_path, [10.0, 10.5, 11.0, 11.5, 12.0, 12.5, 13.0])
    report = _run_driver(dataset, _directory())
    wiring = HistoricalContextWiring(dataset, report)
    outcome = _provision(wiring, report, sequence=7)
    seqs = tuple(bar.sequence_number for bar in outcome.context.bars)
    assert seqs == (1, 2, 3, 4, 5, 6)
    assert len(set(seqs)) == len(seqs)
    times = [bar.event_time for bar in outcome.context.bars]
    assert times == sorted(times)  # oldest -> newest по времени тоже


def test_integration_min_bars_none_until_od4(tmp_path):
    """HC-P-4 [INTEGRATION]: min_bars_required=None — COMPLETE при любой
    длине окна; никаких собственных минимумов wiring'а."""
    dataset = _build_dataset(tmp_path, [10.0, 10.5, 11.0])
    report = _run_driver(dataset, _directory())
    wiring = HistoricalContextWiring(dataset, report)
    for sequence in (1, 2, 3):
        outcome = _provision(wiring, report, sequence=sequence,
                             min_bars=None)
        assert outcome.provider_status is \
            HistoricalProviderStatus.PROVISIONED
        assert outcome.context.status is HistoricalContextStatus.COMPLETE


def test_integration_insufficient_history_typed(tmp_path):
    """HC-P-5 [INTEGRATION]: окно меньше заявленного минимума ->
    INSUFFICIENT_HISTORY (typed; DATA_INSUFFICIENT-путь)."""
    dataset = _build_dataset(tmp_path, [10.0, 10.5, 11.0, 11.5])
    report = _run_driver(dataset, _directory())
    wiring = HistoricalContextWiring(dataset, report)
    outcome = _provision(wiring, report, sequence=3, min_bars=10)
    assert outcome.provider_status is HistoricalProviderStatus.PROVISIONED
    context = outcome.context
    assert context.status is HistoricalContextStatus.INSUFFICIENT_HISTORY
    assert len(context.bars) == 2  # окно не усечено и не дополнено
    with pytest.raises(HistoricalContextInsufficientError):
        context.require_complete()
    # provenance честно фиксирует статус конверта
    assert outcome.provenance.historical_context_status == \
        "INSUFFICIENT_HISTORY"


def test_integration_no_current_event_duplication(tmp_path):
    """HC-P-6 [INTEGRATION]: бар текущего события (sequence ==
    bound_event.sequence_number) никогда не входит в окно; будущие
    тоже."""
    dataset = _build_dataset(
        tmp_path, [10.0, 10.5, 11.0, 11.5, 12.0])
    report = _run_driver(dataset, _directory())
    wiring = HistoricalContextWiring(dataset, report)
    outcome = _provision(wiring, report, sequence=3)
    seqs = tuple(bar.sequence_number for bar in outcome.context.bars)
    assert seqs == (1, 2)
    assert 3 not in seqs
    assert all(seq < 3 for seq in seqs)


def test_integration_no_lookahead_invariant(tmp_path):
    """HC-P-8 [INTEGRATION]: no-lookahead на построенном конверте:
    bar(offset >= 0) — typed lookahead отказ; строгое `<` на всех
    барах."""
    dataset = _build_dataset(tmp_path, [10.0, 10.5, 11.0, 11.5])
    report = _run_driver(dataset, _directory())
    wiring = HistoricalContextWiring(dataset, report)
    outcome = _provision(wiring, report, sequence=3)
    context = outcome.context
    for bar in context.bars:
        assert bar.sequence_number < context.bound_event.sequence_number
    with pytest.raises(HistoricalContextLookaheadError):
        context.bar(0)


def test_integration_deterministic_replay(tmp_path):
    """HC-P-7 [INTEGRATION]: два независимых прогона РЕАЛЬНОГО драйвера
    на том же наборе -> идентичные отчёты -> идентичные конверты и
    идентичный historical_context_sha256 (E-12/E-49)."""
    dataset = _build_dataset(
        tmp_path, [10.0, 10.5, 11.0, 11.5, 12.0])
    report_a = _run_driver(dataset, _directory())
    report_b = _run_driver(dataset, _directory())
    assert report_a.status == report_b.status == "DELIVERED"
    assert report_a.dataset_sha256 == report_b.dataset_sha256
    wiring_a = HistoricalContextWiring(dataset, report_a)
    wiring_b = HistoricalContextWiring(dataset, report_b)
    outcome_a = _provision(wiring_a, report_a, sequence=4)
    outcome_b = _provision(wiring_b, report_b, sequence=4)
    assert outcome_a.context.as_jsonable() == \
        outcome_b.context.as_jsonable()
    assert outcome_a.context.historical_context_sha256 == \
        outcome_b.context.historical_context_sha256
    # provenance детерминирован (G-5)
    assert outcome_a.provenance == outcome_b.provenance


def test_integration_event_type_literal_consistency():
    """[INTEGRATION]: литерал провайдера совпадает с реальным значением
    публичного словаря H.3 (консистентность duck-typed границы)."""
    assert EVENT_TYPE_BAR_CLOSED == RuntimeEventType.BAR_CLOSED.value


def test_integration_multi_instrument_isolated_windows(tmp_path):
    """[INTEGRATION]: два инструмента в одном наборе — окна изолированы
    по instrument_id; поток одного инструмента не смешивается с
    другим."""
    figi_a, figi_b = "BBG000000009", "BBG000000017"
    dataset = tmp_path / "dataset"
    dataset.mkdir()
    csv_a = dataset / f"{figi_a}.csv"
    csv_b = dataset / f"{figi_b}.csv"
    _write_csv(csv_a, [10.0, 10.5, 11.0, 11.5])
    _write_csv(csv_b, [20.0, 20.5, 21.0, 21.5])
    loaded = HistoricalDataSource().load([
        InstrumentFileSpec(figi=figi_a, ticker="SBER", csv_path=csv_a),
        InstrumentFileSpec(figi=figi_b, ticker="GAZP", csv_path=csv_b),
    ])
    directory = InstrumentDirectory()
    directory.bind(figi=figi_a, ticker="SBER", instrument_id="sber_test")
    directory.bind(figi=figi_b, ticker="GAZP", instrument_id="gazp_test")
    report = _run_driver(loaded, directory)
    assert report.status == "DELIVERED"
    wiring = HistoricalContextWiring(loaded, report)
    outcome_a = _provision(wiring, report, instrument_id="sber_test",
                           sequence=3)
    outcome_b = _provision(wiring, report, instrument_id="gazp_test",
                           sequence=3)
    assert outcome_a.provider_status is HistoricalProviderStatus.PROVISIONED
    assert outcome_b.provider_status is HistoricalProviderStatus.PROVISIONED
    assert tuple(bar.close for bar in outcome_a.context.bars) == \
        (10.0, 10.5)
    assert tuple(bar.close for bar in outcome_b.context.bars) == \
        (20.0, 20.5)
    assert all(bar.sequence_number < 3
               for bar in outcome_a.context.bars)
    assert all(bar.sequence_number < 3
               for bar in outcome_b.context.bars)


def test_integration_served_window_matches_accepted_stream(tmp_path):
    """[INTEGRATION]: каждое окно = точный префикс принятого потока
    отчёта (никакого лишнего бара, никакой синтетики)."""
    dataset = _build_dataset(
        tmp_path, [10.0, 10.5, 11.0, 11.5, 12.0, 12.5])
    report = _run_driver(dataset, _directory())
    accepted = sorted(
        (record.sequence_number, record.close)
        for record in report.events
        if record.instrument_id == INSTRUMENT)
    wiring = HistoricalContextWiring(dataset, report)
    for bound in (1, 3, 6):
        outcome = _provision(wiring, report, sequence=bound)
        expected = [close for seq, close in accepted if seq < bound]
        assert tuple(bar.close for bar in outcome.context.bars) == \
            tuple(expected)


# =============================================================================
# [INTEGRATION] wiring-отказы: identity против отчёта; чужой набор
# =============================================================================

def test_integration_wrong_execution_run_id_typed_refusal(tmp_path):
    """ТЗ §10 [INTEGRATION]: отчёт чужого execution_run_id — typed отказ
    ДО вызова провайдера."""
    dataset = _build_dataset(
        tmp_path, [10.0, 10.5, 11.0, 11.5, 12.0])
    report = _run_driver(dataset, _directory())
    wiring = HistoricalContextWiring(dataset, report)
    with pytest.raises(HistoricalContextProvisioningError) as exc_info:
        _provision(wiring, report, run="run_other_2")
    assert exc_info.value.reason == WIRING_RUN_IDENTITY_MISMATCH


def test_integration_wrong_stream_epoch_typed_refusal(tmp_path):
    """ТЗ §10 [INTEGRATION]: отчёт чужого stream_epoch — typed отказ ДО
    вызова провайдера."""
    dataset = _build_dataset(
        tmp_path, [10.0, 10.5, 11.0, 11.5, 12.0])
    report = _run_driver(dataset, _directory())
    wiring = HistoricalContextWiring(dataset, report)
    with pytest.raises(HistoricalContextProvisioningError) as exc_info:
        _provision(wiring, report, epoch=2)
    assert exc_info.value.reason == WIRING_STREAM_EPOCH_MISMATCH


def test_integration_wrong_dataset_sha256_invalid(tmp_path):
    """ТЗ §10 [INTEGRATION]: отчёт против ЧУЖОГО набора (dataset_sha256
    не совпал) — typed refusal источника -> INVALID (ТЗ §5(2))."""
    dataset_a = _build_dataset(
        tmp_path, [10.0, 10.5, 11.0, 11.5, 12.0])
    report = _run_driver(dataset_a, _directory())
    dataset_b = _build_dataset(
        tmp_path, [10.0, 10.5, 11.0, 11.5, 12.0, 12.5])
    assert dataset_b.manifest.dataset_sha256 != \
        report.dataset_sha256
    wiring = HistoricalContextWiring(dataset_b, report)
    outcome = _provision(wiring, report)
    assert outcome.provider_status is HistoricalProviderStatus.INVALID
    assert "DATASET_SHA256_MISMATCH" in outcome.reason


def test_integration_wrong_instrument_invalid(tmp_path):
    """ТЗ §10 [INTEGRATION]: запрос неизвестного instrument_id — typed
    refusal источника -> INVALID (никогда не пустое окно). bound event —
    реальное событие отчёта; identity запроса — чужая."""
    dataset = _build_dataset(
        tmp_path, [10.0, 10.5, 11.0, 11.5, 12.0])
    report = _run_driver(dataset, _directory())
    wiring = HistoricalContextWiring(dataset, report)
    bound_event_id = _bound_for(report, instrument_id=INSTRUMENT,
                                sequence=4)
    outcome = wiring.provision(
        runtime_instance_id="rti-stage-d-1",
        execution_run_id=RUN,
        instrument_id="unknown_id",
        stream_epoch=EPOCH,
        bound_event_id=bound_event_id,
        bound_event_sequence=4,
        min_bars_required=None)
    assert outcome.provider_status is HistoricalProviderStatus.INVALID
    assert "UNKNOWN_INSTRUMENT" in outcome.reason


def test_integration_malformed_identity_typed_refusal(tmp_path):
    """ТЗ §10 [INTEGRATION]: malformed identity/bound event/min_bars —
    структурный typed отказ wiring (никаких умолчаний)."""
    dataset = _build_dataset(tmp_path, [10.0, 10.5, 11.0])
    report = _run_driver(dataset, _directory())
    wiring = HistoricalContextWiring(dataset, report)
    bound_event_id = _bound_for(report, sequence=2)
    bad_calls = [
        dict(runtime_instance_id="", execution_run_id=RUN,
             instrument_id=INSTRUMENT, stream_epoch=EPOCH,
             bound_event_id=bound_event_id, bound_event_sequence=2,
             min_bars_required=None),
        dict(runtime_instance_id="rti-stage-d-1", execution_run_id="",
             instrument_id=INSTRUMENT, stream_epoch=EPOCH,
             bound_event_id=bound_event_id, bound_event_sequence=2,
             min_bars_required=None),
        dict(runtime_instance_id="rti-stage-d-1", execution_run_id=RUN,
             instrument_id=INSTRUMENT, stream_epoch=True,
             bound_event_id=bound_event_id, bound_event_sequence=2,
             min_bars_required=None),
        dict(runtime_instance_id="rti-stage-d-1", execution_run_id=RUN,
             instrument_id=INSTRUMENT, stream_epoch=EPOCH,
             bound_event_id="", bound_event_sequence=2,
             min_bars_required=None),
        dict(runtime_instance_id="rti-stage-d-1", execution_run_id=RUN,
             instrument_id=INSTRUMENT, stream_epoch=EPOCH,
             bound_event_id=bound_event_id, bound_event_sequence=-1,
             min_bars_required=None),
        dict(runtime_instance_id="rti-stage-d-1", execution_run_id=RUN,
             instrument_id=INSTRUMENT, stream_epoch=EPOCH,
             bound_event_id=bound_event_id, bound_event_sequence=2,
             min_bars_required=0),
    ]
    for kwargs in bad_calls:
        with pytest.raises(HistoricalContextProvisioningError) as exc_info:
            wiring.provision(**kwargs)
        assert exc_info.value.reason == WIRING_IDENTITY_STRUCTURE_INVALID


def test_integration_min_bars_none_default_safe_mode(tmp_path):
    """ТЗ §6/§8 [INTEGRATION]: wiring НЕ внедряет собственный минимум:
    provision без min_bars_required даёт COMPLETE-окно той же длины,
    что и принятый префикс."""
    dataset = _build_dataset(tmp_path, [10.0, 10.5, 11.0, 11.5])
    report = _run_driver(dataset, _directory())
    wiring = HistoricalContextWiring(dataset, report)
    outcome = _provision(wiring, report, sequence=3)
    assert outcome.context.status is HistoricalContextStatus.COMPLETE
    assert outcome.provenance.min_bars_required is None


def test_integration_provenance_deterministic(tmp_path):
    """G-5 [INTEGRATION]: provenance детерминирован — никаких часов/
    случайности/environment; повторный provision даёт равный provenance;
    поля содержат только данные."""
    dataset = _build_dataset(tmp_path, [10.0, 10.5, 11.0, 11.5])
    report = _run_driver(dataset, _directory())
    wiring = HistoricalContextWiring(dataset, report)
    first = _provision(wiring, report, sequence=3)
    second = _provision(wiring, report, sequence=3)
    assert first.provenance == second.provenance
    assert first.provenance.dataset_sha256 == report.dataset_sha256
    assert first.provenance.report_status == "DELIVERED"
    assert first.provenance.window_size == 2
    assert first.provenance.historical_context_sha256 == \
        first.context.historical_context_sha256


def test_integration_outcome_frozen_separate_channel(tmp_path):
    """G-1/G-2-линейка [INTEGRATION]: outcome неизменяем; конверт идёт
    отдельным каналом; BlockExecutionContext не затрагивается (его имя
    отсутствует в wiring-модуле — AST-тест ниже)."""
    dataset = _build_dataset(tmp_path, [10.0, 10.5, 11.0, 11.5])
    report = _run_driver(dataset, _directory())
    wiring = HistoricalContextWiring(dataset, report)
    outcome = _provision(wiring, report, sequence=3)
    with pytest.raises(FrozenInstanceError):
        outcome.provider_status = HistoricalProviderStatus.INVALID
    with pytest.raises(FrozenInstanceError):
        outcome.context = None
    assert isinstance(outcome.context, HistoricalContext)


def test_integration_stage_c_surface_untouched(tmp_path):
    """[INTEGRATION]: Stage D wiring не смешивается с PositionContext:
    Stage C поверхность разрешается как прежде; фасады Stage D не
    протаскиваются в Stage C surface."""
    import exit_contracts.providers as providers
    import exit_glue
    assert hasattr(exit_glue, "PositionContextWiring")
    stage_d_leak = sorted({"HistoricalContextProvider", "BarWindowSource",
                           "HistoricalContextResult"}
                          & set(providers.__all__))
    assert not stage_d_leak
    assert "HistoricalContextWiring" not in providers.__all__


# =============================================================================
# [CONTRACT-SIM] adversarial-ветви provenance-конвейера (симуляции формы)
# =============================================================================

def _sim_record(seq, *, instrument_id="sim_id", figi="BBG000000009",
                ticker="SIM", event_time=None, close=100.0,
                event_id=None, event_type=EVENT_TYPE_BAR_CLOSED,
                epoch=1):
    return SimpleNamespace(
        index=seq, event_id=event_id or f"bar_closed-{seq:06d}-sim",
        event_type=event_type, figi=figi, ticker=ticker,
        instrument_id=instrument_id,
        event_time=event_time or
        f"2025-06-02T10:{(seq - 1) % 60:02d}:00Z",
        sequence_number=seq, stream_epoch=epoch,
        open=close - 0.5, high=close + 0.5, low=close - 1.0, close=close,
        volume=1000.0)


def _sim_manifest_entry(*, figi="BBG000000009", ticker="SIM",
                        bar_count=4):
    return SimpleNamespace(figi=figi, ticker=ticker, uid=None,
                           source_name="sim.csv",
                           file_sha256="0" * 64, bar_count=bar_count,
                           first_event_time="2025-06-02T10:00:00Z",
                           last_event_time="2025-06-02T10:03:00Z",
                           is_complete_provided=False)


def _sim_dataset(*, dataset_sha256="d" * 64, entries=None, bars=None):
    entries = entries or [_sim_manifest_entry()]
    bars_by_figi = {entry.figi: tuple(bars or [
        SimpleNamespace(
            figi=entry.figi, ticker=entry.ticker, uid=None,
            event_time=f"2025-06-02T10:{m:02d}:00Z",
            open=99.5, high=100.5, low=99.0, close=100.0, volume=1000.0,
            is_complete_provided=False, source_name="sim.csv",
            line_number=m + 2, raw_event_time="raw")
        for m in range(4)]) for entry in entries}
    manifest = SimpleNamespace(
        schema_version="sim", declared_interval=None,
        instruments=tuple(entries), dataset_sha256=dataset_sha256,
        completeness_field_status="absent_all",
        first_event_time="2025-06-02T10:00:00Z",
        last_event_time="2025-06-02T10:03:00Z")
    return SimpleNamespace(manifest=manifest,
                           instrument_figis=lambda: tuple(
                               bars_by_figi.keys()),
                           bars=lambda figi: bars_by_figi[figi])


def _sim_report(*, status="DELIVERED", dataset_sha256="d" * 64,
                bindings=("BBG000000009|SIM|sim_id",),
                execution_run_id=RUN, stream_epoch=1,
                prepared=4, delivered=4, events=None, **overrides):
    events = events if events is not None else tuple(
        _sim_record(seq) for seq in range(1, 5))
    fields = dict(
        status=status, dataset_sha256=dataset_sha256,
        bindings=bindings, execution_run_id=execution_run_id,
        stream_epoch=stream_epoch, source_label="sim",
        ordering_rule="sim", prepared_event_count=prepared,
        delivered_count=delivered,
        first_event_time="2025-06-02T10:00:00Z",
        last_event_time="2025-06-02T10:03:00Z",
        clock_final_time="2025-06-02T10:03:00Z",
        stop_error=None, rejected_event_id=None,
        rejected_reason_codes=(), events=events)
    fields.update(overrides)
    return SimpleNamespace(**fields)


def _sim_outcome(wiring, *, sequence=3, instrument_id="sim_id", **kwargs):
    bound_id = f"bar_closed-{sequence:06d}-sim"
    return wiring.provision(
        runtime_instance_id="rti-sim", execution_run_id=RUN,
        instrument_id=instrument_id, stream_epoch=1,
        bound_event_id=bound_id, bound_event_sequence=sequence,
        min_bars_required=None, **kwargs)


def test_contract_sim_happy_path_provisioned():
    """[CONTRACT-SIM]: корректная симуляция формы -> PROVISIONED
    (контрактная проверка wiring-логики; НЕ production-доказательство)."""
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report())
    outcome = _sim_outcome(wiring)
    assert outcome.provider_status is HistoricalProviderStatus.PROVISIONED
    assert tuple(bar.sequence_number for bar in outcome.context.bars) == \
        (1, 2)


def test_contract_sim_report_not_delivered():
    """[CONTRACT-SIM]: статус не DELIVERED -> INVALID (ТЗ §5(1))."""
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report(
        status="STOPPED_RUNTIME_REJECTION",
        delivered=2, prepared=4,
        events=tuple(_sim_record(seq) for seq in range(1, 3)),
        rejected_event_id="bar_closed-000003-sim",
        rejected_reason_codes=("SOME_REASON",)))
    outcome = _sim_outcome(wiring)
    assert outcome.provider_status is HistoricalProviderStatus.INVALID
    assert "REPORT_NOT_DELIVERED" in outcome.reason


def test_contract_sim_delivery_count_mismatch():
    """[CONTRACT-SIM]: счётчики несогласованы -> INVALID (ТЗ §5(4))."""
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report(
        delivered=3, prepared=4))
    outcome = _sim_outcome(wiring)
    assert outcome.provider_status is HistoricalProviderStatus.INVALID
    assert "DELIVERY_COUNT_MISMATCH" in outcome.reason


def test_contract_sim_stop_artifacts_present():
    """[CONTRACT-SIM]: DELIVERED с артефактами остановки -> INVALID
    (fail-closed)."""
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report(
        stop_error="что-то не так"))
    outcome = _sim_outcome(wiring)
    assert outcome.provider_status is HistoricalProviderStatus.INVALID
    assert "STOP_ARTIFACTS_PRESENT" in outcome.reason


def test_contract_sim_bindings_malformed():
    """[CONTRACT-SIM]: битые bindings -> INVALID."""
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report(
        bindings=("only-two|parts",)))
    outcome = _sim_outcome(wiring)
    assert outcome.provider_status is HistoricalProviderStatus.INVALID
    assert "BINDINGS_MALFORMED" in outcome.reason


def test_contract_sim_ambiguous_instrument():
    """[CONTRACT-SIM]: один instrument_id в двух привязках -> INVALID."""
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report(
        bindings=("BBG000000009|SIM|sim_id", "BBG000000017|SIM2|sim_id")))
    outcome = _sim_outcome(wiring)
    assert outcome.provider_status is HistoricalProviderStatus.INVALID
    assert "AMBIGUOUS_INSTRUMENT" in outcome.reason


def test_contract_sim_record_not_bar_closed():
    """[CONTRACT-SIM]: не-BAR_CLOSED запись отчёта -> INVALID (§9.2(2))."""
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report(
        events=(_sim_record(1), _sim_record(2, event_type="SESSION_ENDED"),
                _sim_record(3), _sim_record(4))))
    outcome = _sim_outcome(wiring)
    assert outcome.provider_status is HistoricalProviderStatus.INVALID
    assert "RECORD_NOT_BAR_CLOSED" in outcome.reason


def test_contract_sim_record_epoch_mismatch():
    """[CONTRACT-SIM]: запись чужой эпохи -> INVALID."""
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report(
        events=(_sim_record(1), _sim_record(2, epoch=2), _sim_record(3),
                _sim_record(4))))
    outcome = _sim_outcome(wiring)
    assert outcome.provider_status is HistoricalProviderStatus.INVALID
    assert "RECORD_EPOCH_MISMATCH" in outcome.reason


def test_contract_sim_record_binding_mismatch():
    """[CONTRACT-SIM]: figi/ticker записи не совпали с привязкой ->
    INVALID (ТЗ §5(6))."""
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report(
        events=(_sim_record(1, figi="BBG000000025"), _sim_record(2),
                _sim_record(3), _sim_record(4))))
    outcome = _sim_outcome(wiring)
    assert outcome.provider_status is HistoricalProviderStatus.INVALID
    assert "RECORD_BINDING_MISMATCH" in outcome.reason


def test_contract_sim_duplicate_event():
    """[CONTRACT-SIM]: дубликат event_id -> INVALID (I-6)."""
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report(
        events=(_sim_record(1), _sim_record(2, event_id="bar_closed-"
                                             "000001-sim"),
                _sim_record(3), _sim_record(4))))
    outcome = _sim_outcome(wiring)
    assert outcome.provider_status is HistoricalProviderStatus.INVALID
    assert "DUPLICATE_EVENT" in outcome.reason


def test_contract_sim_sequence_collision():
    """[CONTRACT-SIM]: коллизия sequence_number одного инструмента ->
    INVALID."""
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report(
        events=(_sim_record(1), _sim_record(2),
                _sim_record(2, event_id="bar_closed-x2-sim"),
                _sim_record(4))))
    outcome = _sim_outcome(wiring)
    assert outcome.provider_status is HistoricalProviderStatus.INVALID
    assert "SEQUENCE_COLLISION" in outcome.reason


def test_contract_sim_order_violation():
    """[CONTRACT-SIM]: нарушение порядка доставки -> INVALID; никакой
    пересортировки (ТЗ §7(8))."""
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report(
        events=(_sim_record(1), _sim_record(3), _sim_record(2),
                _sim_record(4))))
    outcome = _sim_outcome(wiring)
    assert outcome.provider_status is HistoricalProviderStatus.INVALID
    assert "ORDER_VIOLATION" in outcome.reason


def test_contract_sim_missing_bar():
    """[CONTRACT-SIM]: запись события без соответствующего бара набора
    -> INVALID (ТЗ §5(7); никакой синтетики)."""
    missing = _sim_record(3, event_time="2025-06-02T23:59:00Z")
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report(
        events=(_sim_record(1), _sim_record(2), missing, _sim_record(4))))
    outcome = _sim_outcome(wiring)
    assert outcome.provider_status is HistoricalProviderStatus.INVALID
    assert "MISSING_BAR" in outcome.reason


def test_contract_sim_ohlcv_mismatch():
    """[CONTRACT-SIM]: OHLCV записи не совпал с баром набора -> INVALID
    (ТЗ §5(7))."""
    broken = _sim_record(2, close=999.0)
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report(
        events=(_sim_record(1), broken, _sim_record(3), _sim_record(4))))
    outcome = _sim_outcome(wiring)
    assert outcome.provider_status is HistoricalProviderStatus.INVALID
    assert "OHLCV_MISMATCH" in outcome.reason


def test_contract_sim_timestamp_mismatch():
    """[CONTRACT-SIM]: метка записи не совпала с баром (missing в
    наборе) -> INVALID; никакой нормализации времени."""
    shifted = _sim_record(2, event_time="2025-06-02T10:01:30Z")
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report(
        events=(_sim_record(1), shifted, _sim_record(3), _sim_record(4))))
    outcome = _sim_outcome(wiring)
    assert outcome.provider_status is HistoricalProviderStatus.INVALID
    assert "MISSING_BAR" in outcome.reason


def test_contract_sim_instrument_count_mismatch():
    """[CONTRACT-SIM]: per-instrument полнота DELIVERED-отчёта: записей
    != manifest.bar_count -> INVALID (ТЗ §5(4))."""
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report(
        events=(_sim_record(1), _sim_record(2)),
        prepared=2, delivered=2))
    outcome = _sim_outcome(wiring)
    assert outcome.provider_status is HistoricalProviderStatus.INVALID
    assert "INSTRUMENT_COUNT_MISMATCH" in outcome.reason


def test_contract_sim_served_mapping_is_immutable():
    """[CONTRACT-SIM]: выданные записи — только для чтения; мутация
    Mapping -> TypeError (никакого разделяемого мутируемого состояния)."""
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report())
    outcome = _sim_outcome(wiring)
    assert outcome.provider_status is HistoricalProviderStatus.PROVISIONED
    # повторное чтение через провайдера выдаёт MappingProxyType
    source = wiring._source
    records = source.read_accepted_records(
        instrument_id="sim_id", stream_epoch=1)
    assert isinstance(records[0], MappingProxyType)
    with pytest.raises(TypeError):
        records[0]["close"] = 999.0


def test_contract_sim_repeated_provision_identical():
    """[CONTRACT-SIM]: повторный provision на тех же объектах —
    идентичный результат (никакого кэша/скрытого состояния wiring)."""
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report())
    first = _sim_outcome(wiring)
    second = _sim_outcome(wiring)
    assert first.provenance == second.provenance
    assert first.context.as_jsonable() == second.context.as_jsonable()


def test_contract_sim_malformed_source_structure():
    """[CONTRACT-SIM]: malformed dataset/report -> структурный typed
    отказ при конструировании wiring (fail-closed)."""
    with pytest.raises(HistoricalContextProvisioningError) as exc_none:
        HistoricalContextWiring(None, None)
    assert exc_none.value.reason == WIRING_SOURCE_STRUCTURE_INVALID
    with pytest.raises(HistoricalContextProvisioningError) as exc_manifest:
        HistoricalContextWiring(SimpleNamespace(), _sim_report())
    assert exc_manifest.value.reason == WIRING_SOURCE_STRUCTURE_INVALID
    dataset = _sim_dataset()
    report = _sim_report()
    report.events = None
    with pytest.raises(HistoricalContextProvisioningError):
        HistoricalContextWiring(dataset, report)


def test_contract_sim_report_identity_fields_validated():
    """[CONTRACT-SIM]: пустой run_id/нелегальный epoch в отчёте —
    структурный отказ (никаких умолчаний)."""
    dataset = _sim_dataset()
    with pytest.raises(HistoricalContextProvisioningError):
        HistoricalContextWiring(dataset, _sim_report(execution_run_id=""))
    with pytest.raises(HistoricalContextProvisioningError):
        HistoricalContextWiring(dataset, _sim_report(stream_epoch=True))


def test_contract_sim_unexpected_dataset_read_failure():
    """[CONTRACT-SIM]: неожиданный отказ dataset.bars -> SourceReadError
    (доказательство приёмки не может быть установлено ->
    SOURCE_PROVENANCE_INVALID / DATASET_READ_FAILED; fail-open
    запрещён)."""
    dataset = _sim_dataset()
    dataset.bars = lambda figi: (_ for _ in ()).throw(
        RuntimeError("storage broken"))
    source = HistoricalDatasetDeliveryWindowSource(dataset, _sim_report())
    with pytest.raises(SourceReadError) as exc_info:
        source.read_accepted_records(instrument_id="sim_id",
                                     stream_epoch=1)
    assert exc_info.value.reason == SOURCE_PROVENANCE_INVALID
    assert "DATASET_READ_FAILED" in str(exc_info.value)


def test_contract_sim_source_is_readonly_bar_window_source():
    """[CONTRACT-SIM]: источник — BarWindowSource; интерфейс read-only
    (единственный метод чтения; никаких мутаций dataset/report)."""
    dataset = _sim_dataset()
    report = _sim_report()
    source = HistoricalDatasetDeliveryWindowSource(dataset, report)
    assert isinstance(source, BarWindowSource)
    records = source.read_accepted_records(
        instrument_id="sim_id", stream_epoch=1)
    assert all(record["event_type"] == EVENT_TYPE_BAR_CLOSED
               for record in records)
    assert all(record["instrument_id"] == "sim_id" for record in records)
    # данные нижележащей формы не искажаются чтением
    assert report.events[0].close == 100.0
    assert report.status == "DELIVERED"


# =============================================================================
# AST-границы импорта (ТЗ §11) + рантайм-пруф направления
# =============================================================================

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
_WIRING_PATH = os.path.join(_REPO_ROOT, "exit_glue",
                            "historical_context_wiring.py")
_PROVIDER_PATH = os.path.join(
    _REPO_ROOT, "exit_contracts", "providers",
    "historical_context_provider.py")

_STDLIB_ALLOWED = {"__future__", "dataclasses", "types", "typing"}
_CONTRACT_TARGETS_ALLOWED = {
    "exit_contracts.historical_context",
    "exit_contracts.providers.historical_context_provider",
    "exit_contracts.errors",
    "exit_contracts.versioning",
}
_FORBIDDEN_ROOTS = {
    "decision_engine", "decision_stream", "signal_interpretation",
    "risk_gate", "virtual_position", "virtual_execution", "audit_ledger",
    "execution_audit_glue", "runtime_orchestration", "historical_engine",
    "strategy_runtime", "candidate", "durable_persistence", "verification",
    "os", "io", "pathlib", "socket", "subprocess", "random", "datetime",
    "time", "uuid", "contextvars",
}


def _wiring_source() -> str:
    with open(_WIRING_PATH, "r", encoding="utf-8") as handle:
        return handle.read()


def _wiring_tree() -> ast.Module:
    return ast.parse(_wiring_source(),
                     filename="exit_glue/historical_context_wiring.py")


def _collect_imports(tree: ast.Module):
    absolute, relative = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                absolute.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0:
                if node.module:
                    absolute.add(node.module)
            else:
                relative.add(node.module or "")
    return absolute, relative


def test_wiring_ast_import_allowlist():
    """AST (ТЗ §11): glue импортирует ТОЛЬКО stdlib-allowlist + контракт
    TC-2 + Stage D provider; относительных импортов нет; исторический
    движок НЕ импортируется вовсе (duck-typed потребление объектов)."""
    absolute, relative = _collect_imports(_wiring_tree())
    assert not relative, f"относительные импорты запрещены: {relative}"
    roots = {name.split(".")[0] for name in absolute}
    extra = sorted(roots - _STDLIB_ALLOWED - {"exit_contracts"})
    assert not extra, f"импорты вне Stage D glue allowlist: {extra}"
    targets = {name for name in absolute
               if name.split(".")[0] == "exit_contracts"}
    unexpected = sorted(targets - _CONTRACT_TARGETS_ALLOWED)
    assert not unexpected, (
        f"импорты exit_contracts.* вне allowlist: {unexpected}")


def test_wiring_ast_no_forbidden_roots():
    """AST (ТЗ §11): defense in depth — ни один запрещённый корень не
    импортируется (включая historical_engine: glue потребляет ОБЪЕКТЫ,
    а не модули)."""
    absolute, _ = _collect_imports(_wiring_tree())
    roots = {name.split(".")[0] for name in absolute}
    violated = sorted(roots & _FORBIDDEN_ROOTS)
    assert not violated, f"запрещённые импорты: {violated}"


def test_wiring_ast_no_broker_network_io():
    """AST (ТЗ §11): никаких broker/network-токенов и IO-вызовов."""
    absolute, _ = _collect_imports(_wiring_tree())
    for name in absolute:
        lowered = name.lower()
        for token in ("broker", "network", "socket", "urllib", "http",
                      "requests", "grpc", "websocket"):
            assert token not in lowered, f"запрещённый import {name!r}"
    tree = _wiring_tree()
    call_names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name):
                call_names.add(func.id)
            elif isinstance(func, ast.Attribute):
                call_names.add(func.attr)
    forbidden_calls = {
        "open", "read_text", "write_text", "Path", "mkdir", "remove",
        "unlink", "urlopen", "connect", "getenv", "environ", "listdir",
        "stat", "system", "popen",
    }
    violated = sorted(call_names & forbidden_calls)
    assert not violated, f"запрещённые вызовы IO: {violated}"


def test_wiring_ast_no_clock_no_random_no_bec():
    """AST: никаких часов/случайности; BlockExecutionContext не
    упоминается вовсе (G-1; отдельный канал)."""
    absolute, _ = _collect_imports(_wiring_tree())
    for root in ("datetime", "time", "random", "uuid", "secrets"):
        assert root not in absolute, f"запрещённый import {root!r}"
    tree = _wiring_tree()
    identifiers = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            identifiers.add(node.id)
        elif isinstance(node, ast.Attribute):
            identifiers.add(node.attr)
    assert "BlockExecutionContext" not in identifiers


def test_wiring_ast_stage_d_graph_acyclic():
    """AST (§15.3): граф Stage D ацикличен и направлен вниз:
    wiring -> provider -> TC-2; НИКАКИХ обратных рёбер (провайдер не
    импортирует exit_glue; glue не импортирует Stage C wiring)."""
    provider_absolute, provider_relative = _collect_imports(
        ast.parse(open(_PROVIDER_PATH, "r", encoding="utf-8").read(),
                  filename="historical_context_provider.py"))
    assert not provider_relative
    for name in provider_absolute:
        assert not (name == "exit_glue" or name.startswith("exit_glue.")), \
            f"провайдер зависит от exit_glue: {name}"
    wiring_absolute, _ = _collect_imports(_wiring_tree())
    for name in wiring_absolute:
        assert name != "exit_glue.position_context_wiring", \
            "Stage D wiring не смешивается со Stage C wiring"
    # ленивая поверхность glue (exit_glue/__init__) не ре-экспортирует
    # Stage D напрямую: потребители импортируют модуль по полному пути
    init_path = os.path.join(_REPO_ROOT, "exit_glue", "__init__.py")
    init_source = open(init_path, "r", encoding="utf-8").read()
    assert "historical_context_wiring" not in init_source


_RUNTIME_PROBE_TEMPLATE = '''
# Рантайм-пруф направления зависимостей Stage D wiring в ЧИСТОМ
# интерпретаторе: duck-typed glue НЕ тянет тяжёлые пакеты.
import os
import sys

repo_root = __REPO_ROOT__
h2_root = os.path.join(
    repo_root, "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED")
sys.path.insert(0, repo_root)
sys.path.insert(0, h2_root)

FORBIDDEN_ROOTS = ("historical_engine", "strategy_runtime",
                   "runtime_orchestration", "virtual_position",
                   "decision_engine", "virtual_execution",
                   "execution_audit_glue")

import exit_glue.historical_context_wiring as hc_wiring
assert hasattr(hc_wiring, "HistoricalContextWiring")
assert hasattr(hc_wiring, "HistoricalDatasetDeliveryWindowSource")
assert not any(root in sys.modules for root in FORBIDDEN_ROOTS), (
    "wiring протянул запрещённые пакеты: "
    + str([root for root in FORBIDDEN_ROOTS if root in sys.modules]))
import exit_contracts
assert not hasattr(exit_contracts, "HistoricalContextWiring")
print("STAGE_D_WIRING_RUNTIME_BOUNDARY_OK")
'''


def test_wiring_runtime_fresh_import_direction():
    """Рантайм (ТЗ §11): wiring в чистом интерпретаторе не тянет
    historical_engine/strategy_runtime/runtime_orchestration/VPM/DE —
    границы duck-typed потребления доказаны импортом."""
    code = _RUNTIME_PROBE_TEMPLATE.replace("__REPO_ROOT__",
                                           repr(_REPO_ROOT))
    result = subprocess.run(
        [sys.executable, "-B", "-c", code],
        capture_output=True, text=True, timeout=180,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    assert result.returncode == 0, (
        "рантайм-границы Stage D wiring нарушены\n"
        f"stdout (tail): {result.stdout[-2000:]}\n"
        f"stderr (tail): {result.stderr[-2000:]}")
    assert "STAGE_D_WIRING_RUNTIME_BOUNDARY_OK" in result.stdout


# =============================================================================
# CORRECTION 01 (STAGE D): BOUND EVENT AUTHENTICITY / DELIVERY REPORT
# ANCHOR VERIFICATION (ТЗ коррекции §4-§5, adversarial-тесты A-J)
# =============================================================================
#
# Проверяется: до вызова HistoricalContextProvider и до построения
# HistoricalContext wiring доказывает ПО DeliveryReport.events, что
# переданная пара (bound_event_id, bound_event_sequence) принадлежит
# ОДНОМУ реально принятому событию: ровно одна запись с этим event_id,
# её sequence_number (строгий int, bool запрещён), instrument_id,
# stream_epoch точно равны запрошенным, event_type == BAR_CLOSED.
# Подмена ID/sequence, чужой инструмент/эпоха, дубликат, отсутствующий
# ID и некорректные типы — typed refusal / fail-closed; при любой
# ошибке контекст не создаётся и источник не изменяется.

def _snapshot_report(report):
    """Детерминированный снимок публичных полей отчёта и всех записей
    (для проверки отсутствия побочных эффектов; ТЗ коррекции §5-J)."""
    return (
        report.status, report.dataset_sha256, report.execution_run_id,
        report.stream_epoch, report.prepared_event_count,
        report.delivered_count, report.stop_error,
        report.rejected_event_id, tuple(report.rejected_reason_codes),
        tuple(report.bindings),
        tuple(
            (record.event_id, record.event_type, record.figi,
             record.ticker, record.instrument_id, record.event_time,
             record.sequence_number, record.stream_epoch, record.open,
             record.high, record.low, record.close, record.volume)
            for record in report.events))


def _snapshot_dataset(dataset):
    """Детерминированный снимок публичной формы набора (ТЗ §5-J)."""
    manifest = dataset.manifest
    return (
        manifest.dataset_sha256,
        tuple((entry.figi, entry.ticker, entry.bar_count)
              for entry in manifest.instruments),
        tuple(
            tuple((bar.event_time, bar.open, bar.high, bar.low,
                   bar.close, bar.volume)
                  for bar in dataset.bars(entry.figi))
            for entry in manifest.instruments))


def test_corr01_integration_substituted_id_refused(tmp_path):
    """ТЗ коррекции §5-A [INTEGRATION]: подмена ID — передан event_id
    ДРУГОГО принятого события при sequence корректной точки привязки.
    Ровно одна запись совпадает по ID, её sequence_number != переданного
    — typed refusal; контекст не строится."""
    dataset = _build_dataset(tmp_path, [10.0, 10.5, 11.0, 11.5, 12.0])
    report = _run_driver(dataset, _directory())
    assert report.status == "DELIVERED"
    wiring = HistoricalContextWiring(dataset, report)
    foreign_id = _bound_for(report, sequence=2)  # ID другого события
    with pytest.raises(HistoricalContextProvisioningError) as exc_info:
        wiring.provision(
            runtime_instance_id="rti-stage-d-1", execution_run_id=RUN,
            instrument_id=INSTRUMENT, stream_epoch=EPOCH,
            bound_event_id=foreign_id, bound_event_sequence=3,
            min_bars_required=None)
    assert exc_info.value.reason == WIRING_BOUND_EVENT_SEQUENCE_MISMATCH
    assert "не принадлежат одному принятому событию" in exc_info.value.detail


def test_corr01_integration_substituted_sequence_refused(tmp_path):
    """ТЗ коррекции §5-B [INTEGRATION]: подмена sequence — правильный
    ID, но sequence ДРУГОГО события. Никакой подмены sequence по ID:
    typed refusal; контекст не строится."""
    dataset = _build_dataset(tmp_path, [10.0, 10.5, 11.0, 11.5, 12.0])
    report = _run_driver(dataset, _directory())
    wiring = HistoricalContextWiring(dataset, report)
    bound_id = _bound_for(report, sequence=3)  # правильный ID
    with pytest.raises(HistoricalContextProvisioningError) as exc_info:
        wiring.provision(
            runtime_instance_id="rti-stage-d-1", execution_run_id=RUN,
            instrument_id=INSTRUMENT, stream_epoch=EPOCH,
            bound_event_id=bound_id, bound_event_sequence=2,
            min_bars_required=None)
    assert exc_info.value.reason == WIRING_BOUND_EVENT_SEQUENCE_MISMATCH
    # симметричный вектор: ID(seq=2) + sequence(seq=4)
    other_id = _bound_for(report, sequence=2)
    with pytest.raises(HistoricalContextProvisioningError) as exc_info:
        wiring.provision(
            runtime_instance_id="rti-stage-d-1", execution_run_id=RUN,
            instrument_id=INSTRUMENT, stream_epoch=EPOCH,
            bound_event_id=other_id, bound_event_sequence=4,
            min_bars_required=None)
    assert exc_info.value.reason == WIRING_BOUND_EVENT_SEQUENCE_MISMATCH


def test_corr01_integration_foreign_instrument_bound_event_refused(
        tmp_path):
    """ТЗ коррекции §5-C [INTEGRATION]: bound event ДРУГОГО инструмента
    (реальный двух-инструментальный стенд). Никакого автопоиска другого
    инструмента: typed refusal; контекст не строится."""
    figi_a, figi_b = "BBG000000009", "BBG000000017"
    dataset_dir = tmp_path / "dataset"
    dataset_dir.mkdir()
    csv_a = dataset_dir / f"{figi_a}.csv"
    csv_b = dataset_dir / f"{figi_b}.csv"
    _write_csv(csv_a, [10.0, 10.5, 11.0, 11.5])
    _write_csv(csv_b, [20.0, 20.5, 21.0, 21.5])
    loaded = HistoricalDataSource().load([
        InstrumentFileSpec(figi=figi_a, ticker="SBER", csv_path=csv_a),
        InstrumentFileSpec(figi=figi_b, ticker="GAZP", csv_path=csv_b),
    ])
    directory = InstrumentDirectory()
    directory.bind(figi=figi_a, ticker="SBER", instrument_id="sber_test")
    directory.bind(figi=figi_b, ticker="GAZP", instrument_id="gazp_test")
    report = _run_driver(loaded, directory)
    assert report.status == "DELIVERED"
    wiring = HistoricalContextWiring(loaded, report)
    id_sber = _bound_for(report, instrument_id="sber_test", sequence=3)
    with pytest.raises(HistoricalContextProvisioningError) as exc_info:
        wiring.provision(
            runtime_instance_id="rti-stage-d-1", execution_run_id=RUN,
            instrument_id="gazp_test", stream_epoch=EPOCH,
            bound_event_id=id_sber, bound_event_sequence=3,
            min_bars_required=None)
    assert exc_info.value.reason == \
        WIRING_BOUND_EVENT_INSTRUMENT_MISMATCH


def test_corr01_integration_absent_bound_event_refused(tmp_path):
    """ТЗ коррекции §5-E [INTEGRATION]: ID отсутствует в
    DeliveryReport.events — отсутствие доказательства НЕ является
    разрешением: typed refusal (BOUND_EVENT_NOT_PROVEN)."""
    dataset = _build_dataset(tmp_path, [10.0, 10.5, 11.0, 11.5, 12.0])
    report = _run_driver(dataset, _directory())
    wiring = HistoricalContextWiring(dataset, report)
    with pytest.raises(HistoricalContextProvisioningError) as exc_info:
        wiring.provision(
            runtime_instance_id="rti-stage-d-1", execution_run_id=RUN,
            instrument_id=INSTRUMENT, stream_epoch=EPOCH,
            bound_event_id="bar_closed-does-not-exist-0001",
            bound_event_sequence=3, min_bars_required=None)
    assert exc_info.value.reason == WIRING_BOUND_EVENT_NOT_PROVEN
    assert "отсутствует среди" in exc_info.value.detail


def test_corr01_integration_bound_event_type_strictness(tmp_path):
    """ТЗ коррекции §5-G [INTEGRATION]: строгие типы входов —
    bound_event_sequence=True/строка/float/None/отрицательное и
    bound_event_id пустой/bool/int/None — структурный typed refusal
    (bool не принимается вместо int)."""
    dataset = _build_dataset(tmp_path, [10.0, 10.5, 11.0, 11.5])
    report = _run_driver(dataset, _directory())
    wiring = HistoricalContextWiring(dataset, report)
    bound_id = _bound_for(report, sequence=3)
    bad_sequences = (True, "3", 3.0, None, -1, False)
    for variant in bad_sequences:
        with pytest.raises(HistoricalContextProvisioningError) \
                as exc_info:
            wiring.provision(
                runtime_instance_id="rti-stage-d-1", execution_run_id=RUN,
                instrument_id=INSTRUMENT, stream_epoch=EPOCH,
                bound_event_id=bound_id, bound_event_sequence=variant,
                min_bars_required=None)
        assert exc_info.value.reason == WIRING_IDENTITY_STRUCTURE_INVALID
    bad_ids = ("", True, 7, None)
    for variant in bad_ids:
        with pytest.raises(HistoricalContextProvisioningError) \
                as exc_info:
            wiring.provision(
                runtime_instance_id="rti-stage-d-1", execution_run_id=RUN,
                instrument_id=INSTRUMENT, stream_epoch=EPOCH,
                bound_event_id=variant, bound_event_sequence=3,
                min_bars_required=None)
        assert exc_info.value.reason == WIRING_IDENTITY_STRUCTURE_INVALID


def test_corr01_integration_positive_control_window(tmp_path):
    """ТЗ коррекции §5-H [INTEGRATION]: положительный контроль —
    корректная пара ID/sequence из принятого отчёта продолжает строить
    контекст; окно полностью соответствует правилам TC-2 (строго
    предшествующие принятые BAR_CLOSED, oldest -> newest, значения —
    зеркало набора, self-hash воспроизводится фабрикой TC-2)."""
    dataset = _build_dataset(tmp_path, [10.0, 10.5, 11.0, 11.5, 12.0])
    report = _run_driver(dataset, _directory())
    wiring = HistoricalContextWiring(dataset, report)
    bound_id = _bound_for(report, sequence=4)
    outcome = wiring.provision(
        runtime_instance_id="rti-stage-d-1", execution_run_id=RUN,
        instrument_id=INSTRUMENT, stream_epoch=EPOCH,
        bound_event_id=bound_id, bound_event_sequence=4,
        min_bars_required=None)
    assert outcome.provider_status is HistoricalProviderStatus.PROVISIONED
    assert outcome.reason is None
    context = outcome.context
    assert isinstance(context, HistoricalContext)
    assert tuple(bar.sequence_number for bar in context.bars) == (1, 2, 3)
    assert [bar.close for bar in context.bars] == [10.0, 10.5, 11.0]
    assert context.status is HistoricalContextStatus.COMPLETE
    assert context.bound_event.event_id == bound_id
    assert context.bound_event.sequence_number == 4
    assert recomputed_historical_context_sha256(context) == \
        context.historical_context_sha256


def test_corr01_integration_no_lookahead_authentic_binding(tmp_path):
    """ТЗ коррекции §5-I [INTEGRATION]: при корректной (доказанной)
    привязке ни один бар с sequence >= sequence bound event не попадает
    в окно; lookahead-чтение конверта — typed отказ TC-2."""
    dataset = _build_dataset(
        tmp_path, [10.0, 10.5, 11.0, 11.5, 12.0, 12.5])
    report = _run_driver(dataset, _directory())
    wiring = HistoricalContextWiring(dataset, report)
    bound_id = _bound_for(report, sequence=4)
    outcome = wiring.provision(
        runtime_instance_id="rti-stage-d-1", execution_run_id=RUN,
        instrument_id=INSTRUMENT, stream_epoch=EPOCH,
        bound_event_id=bound_id, bound_event_sequence=4,
        min_bars_required=None)
    context = outcome.context
    assert context.bound_event.sequence_number == 4
    sequences = [bar.sequence_number for bar in context.bars]
    assert sequences == [1, 2, 3]
    assert all(sequence < 4 for sequence in sequences)
    assert 4 not in sequences and 5 not in sequences
    with pytest.raises(HistoricalContextLookaheadError):
        context.bar(0)


def test_corr01_integration_no_side_effects_on_refusals(tmp_path):
    """ТЗ коррекции §5-J [INTEGRATION]: при любой ошибке контекст не
    создаётся, отчёт и набор не изменяются; после отказов provisioning
    продолжает работать детерминированно (никакого скрытого состояния)."""
    dataset = _build_dataset(
        tmp_path, [10.0, 10.5, 11.0, 11.5, 12.0])
    report = _run_driver(dataset, _directory())
    wiring = HistoricalContextWiring(dataset, report)
    report_before = _snapshot_report(report)
    dataset_before = _snapshot_dataset(dataset)
    adversarial_calls = (
        # (A) подменённый ID: ID(seq=2) с sequence точки привязки 3
        dict(bound_event_id=_bound_for(report, sequence=2),
             bound_event_sequence=3),
        # (B) подменённый sequence: правильный ID(seq=3), чужой sequence
        dict(bound_event_id=_bound_for(report, sequence=3),
             bound_event_sequence=2),
        # (E) отсутствующий ID
        dict(bound_event_id="bar_closed-absent-000042",
             bound_event_sequence=3),
        # (G) некорректный тип sequence (bool)
        dict(bound_event_id=_bound_for(report, sequence=3),
             bound_event_sequence=True),
    )
    for kwargs in adversarial_calls:
        with pytest.raises(HistoricalContextProvisioningError):
            wiring.provision(
                runtime_instance_id="rti-stage-d-1", execution_run_id=RUN,
                instrument_id=INSTRUMENT, stream_epoch=EPOCH,
                min_bars_required=None, **kwargs)
    assert _snapshot_report(report) == report_before
    assert _snapshot_dataset(dataset) == dataset_before
    # после отказов — положительный контроль на том же wiring
    outcome = wiring.provision(
        runtime_instance_id="rti-stage-d-1", execution_run_id=RUN,
        instrument_id=INSTRUMENT, stream_epoch=EPOCH,
        bound_event_id=_bound_for(report, sequence=3),
        bound_event_sequence=3, min_bars_required=None)
    assert outcome.provider_status is HistoricalProviderStatus.PROVISIONED
    assert tuple(bar.sequence_number for bar in outcome.context.bars) == \
        (1, 2)


def test_corr01_sim_bound_event_foreign_epoch_refused():
    """ТЗ коррекции §5-D [CONTRACT-SIM]: bound event принадлежит другой
    stream epoch. Вариант 1: запись эпохи 2 внутри отчёта эпохи 1 —
    provenance-конвейер отказывает ДО построения контекста (typed
    INVALID outcome, RECORD_EPOCH_MISMATCH). Вариант 2: запрошенная
    эпоха != эпохе отчёта — структурный typed отказ identity."""
    events = (_sim_record(1), _sim_record(2), _sim_record(3, epoch=2),
              _sim_record(4))
    wiring = HistoricalContextWiring(_sim_dataset(),
                                     _sim_report(events=events))
    outcome = wiring.provision(
        runtime_instance_id="rti-sim", execution_run_id=RUN,
        instrument_id="sim_id", stream_epoch=1,
        bound_event_id="bar_closed-000003-sim", bound_event_sequence=3,
        min_bars_required=None)
    assert outcome.provider_status is HistoricalProviderStatus.INVALID
    assert outcome.context is None
    assert "RECORD_EPOCH_MISMATCH" in outcome.reason
    with pytest.raises(HistoricalContextProvisioningError) as exc_info:
        wiring.provision(
            runtime_instance_id="rti-sim", execution_run_id=RUN,
            instrument_id="sim_id", stream_epoch=2,
            bound_event_id="bar_closed-000001-sim", bound_event_sequence=1,
            min_bars_required=None)
    assert exc_info.value.reason == WIRING_STREAM_EPOCH_MISMATCH


def test_corr01_sim_duplicate_bound_event_refused():
    """ТЗ коррекции §5-F [CONTRACT-SIM]: две записи с одним event_id —
    отказ, даже если остальные поля совпадают (порядок обработки
    отчёта не «чинится»; typed INVALID outcome, DUPLICATE_EVENT;
    контекст не строится)."""
    duplicate_id = "bar_closed-000002-sim"
    events = (_sim_record(1), _sim_record(2, event_id=duplicate_id),
              _sim_record(2, event_id=duplicate_id), _sim_record(4))
    wiring = HistoricalContextWiring(_sim_dataset(),
                                     _sim_report(events=events))
    outcome = wiring.provision(
        runtime_instance_id="rti-sim", execution_run_id=RUN,
        instrument_id="sim_id", stream_epoch=1,
        bound_event_id=duplicate_id, bound_event_sequence=2,
        min_bars_required=None)
    assert outcome.provider_status is HistoricalProviderStatus.INVALID
    assert outcome.context is None
    assert "DUPLICATE_EVENT" in outcome.reason


def test_corr01_sim_record_sequence_bool_refused():
    """ТЗ коррекции §4/§5-G [CONTRACT-SIM]: запись отчёта с
    sequence_number=True (bool). True == 1 в Python: без строгой
    проверки типа подлинность была бы «доказана» молча. Скан привязки
    отказывает по типу (bool запрещён) ДО вызова провайдера; та же
    запись с int sequence продолжает строить контекст (контраст)."""
    bool_record = _sim_record(1)
    bool_record.sequence_number = True
    events = (bool_record, _sim_record(2), _sim_record(3), _sim_record(4))
    wiring = HistoricalContextWiring(_sim_dataset(),
                                     _sim_report(events=events))
    with pytest.raises(HistoricalContextProvisioningError) as exc_info:
        wiring.provision(
            runtime_instance_id="rti-sim", execution_run_id=RUN,
            instrument_id="sim_id", stream_epoch=1,
            bound_event_id="bar_closed-000001-sim", bound_event_sequence=1,
            min_bars_required=None)
    assert exc_info.value.reason == \
        WIRING_BOUND_EVENT_SEQUENCE_TYPE_INVALID
    # контраст: та же точка привязки с int sequence доказуема
    honest = _sim_record(1)
    honest_report = _sim_report(
        events=(honest, _sim_record(2), _sim_record(3), _sim_record(4)))
    wiring = HistoricalContextWiring(_sim_dataset(), honest_report)
    outcome = wiring.provision(
        runtime_instance_id="rti-sim", execution_run_id=RUN,
        instrument_id="sim_id", stream_epoch=1,
        bound_event_id="bar_closed-000001-sim", bound_event_sequence=1,
        min_bars_required=None)
    assert outcome.provider_status is HistoricalProviderStatus.PROVISIONED


def test_corr01_sim_record_epoch_bool_refused():
    """ТЗ коррекции §4 [CONTRACT-SIM]: запись отчёта с
    stream_epoch=True проходит конвейер (True == 1), но скан привязки
    требует строгий int — typed refusal (BOUND_EVENT_EPOCH_MISMATCH)."""
    bool_epoch = _sim_record(2)
    bool_epoch.stream_epoch = True
    events = (_sim_record(1), bool_epoch, _sim_record(3), _sim_record(4))
    wiring = HistoricalContextWiring(_sim_dataset(),
                                     _sim_report(events=events))
    with pytest.raises(HistoricalContextProvisioningError) as exc_info:
        wiring.provision(
            runtime_instance_id="rti-sim", execution_run_id=RUN,
            instrument_id="sim_id", stream_epoch=1,
            bound_event_id="bar_closed-000002-sim", bound_event_sequence=2,
            min_bars_required=None)
    assert exc_info.value.reason == WIRING_BOUND_EVENT_EPOCH_MISMATCH


def test_corr01_sim_positive_control():
    """ТЗ коррекции §5-H [CONTRACT-SIM]: положительный контроль на
    симуляционной форме — корректная пара продолжает строить контекст;
    конверт соответствует TC-2 (identity bound event == запросу,
    self-hash воспроизводится)."""
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report())
    outcome = _sim_outcome(wiring, sequence=3)
    assert outcome.provider_status is HistoricalProviderStatus.PROVISIONED
    assert outcome.reason is None
    context = outcome.context
    assert tuple(bar.sequence_number for bar in context.bars) == (1, 2)
    assert context.bound_event.event_id == "bar_closed-000003-sim"
    assert context.bound_event.sequence_number == 3
    assert recomputed_historical_context_sha256(context) == \
        context.historical_context_sha256


def test_corr01_sim_no_side_effects_on_refusals():
    """ТЗ коррекции §5-J [CONTRACT-SIM]: при любой ошибке (скан-отказ,
    отказ provenance-конвейера) контекст не создаётся, отчёт и набор не
    изменяются; повторный provision детерминирован."""
    dataset = _sim_dataset()
    report = _sim_report()
    wiring = HistoricalContextWiring(dataset, report)
    report_before = _snapshot_report(report)
    dataset_before = _snapshot_dataset(dataset)
    refusals = (
        # (A) подменённый ID
        dict(bound_event_id="bar_closed-000002-sim",
             bound_event_sequence=3),
        # (B) подменённый sequence
        dict(bound_event_id="bar_closed-000003-sim",
             bound_event_sequence=2),
        # (E) отсутствующий ID
        dict(bound_event_id="bar_closed-000099-sim",
             bound_event_sequence=3),
    )
    for kwargs in refusals:
        with pytest.raises(HistoricalContextProvisioningError):
            wiring.provision(runtime_instance_id="rti-sim",
                             execution_run_id=RUN, instrument_id="sim_id",
                             stream_epoch=1, min_bars_required=None,
                             **kwargs)
    # отказ provenance-конвейера (чужой набор) — typed INVALID outcome
    broken_wiring = HistoricalContextWiring(
        _sim_dataset(dataset_sha256="e" * 64), report)
    outcome = broken_wiring.provision(
        runtime_instance_id="rti-sim", execution_run_id=RUN,
        instrument_id="sim_id", stream_epoch=1,
        bound_event_id="bar_closed-000003-sim", bound_event_sequence=3,
        min_bars_required=None)
    assert outcome.provider_status is HistoricalProviderStatus.INVALID
    assert outcome.context is None
    assert "DATASET_SHA256_MISMATCH" in outcome.reason
    # ни отчёт, ни набор не изменены ни при одной ошибке
    assert _snapshot_report(report) == report_before
    assert _snapshot_dataset(dataset) == dataset_before
    # отказы не оставляют скрытого состояния: положительный контроль
    outcome = wiring.provision(
        runtime_instance_id="rti-sim", execution_run_id=RUN,
        instrument_id="sim_id", stream_epoch=1,
        bound_event_id="bar_closed-000003-sim", bound_event_sequence=3,
        min_bars_required=None)
    assert outcome.provider_status is HistoricalProviderStatus.PROVISIONED
    assert tuple(bar.sequence_number for bar in outcome.context.bars) == \
        (1, 2)


def test_corr01_sim_scan_defensive_branches_unit():
    """[CONTRACT-SIM] unit: защитные ветви скана привязки,
    недостижимые после успешного provenance-конвейера (конвейер
    глобально запрещает дубликаты event_id и не-BAR_CLOSED записи),
    остаются fail-closed при прямом вызове (defense in depth; ТЗ
    коррекции §4(1)/(5)). Вызов приватного скана — только unit-проверка
    ветви; flow-поведение покрыто тестами выше."""
    request = HistoricalWindowRequest(
        runtime_instance_id="rti-sim", execution_run_id=RUN,
        instrument_id="sim_id", stream_epoch=1,
        bound_event_id="bar_closed-000002-sim", bound_event_sequence=2,
        min_bars_required=None)
    # (a) две записи с одним event_id (остальные поля совпадают)
    duplicate = _sim_record(2)
    wiring = HistoricalContextWiring(
        _sim_dataset(),
        _sim_report(events=(_sim_record(1), duplicate, duplicate,
                            _sim_record(4))))
    with pytest.raises(HistoricalContextProvisioningError) as exc_info:
        wiring._verify_bound_event_authenticity(request)
    assert exc_info.value.reason == WIRING_BOUND_EVENT_DUPLICATE
    # (b) запись не BAR_CLOSED при совпадающих ID/identity
    not_bar = _sim_record(2, event_type="SESSION_ENDED")
    wiring = HistoricalContextWiring(
        _sim_dataset(),
        _sim_report(events=(_sim_record(1), not_bar, _sim_record(3),
                            _sim_record(4))))
    with pytest.raises(HistoricalContextProvisioningError) as exc_info:
        wiring._verify_bound_event_authenticity(request)
    assert exc_info.value.reason == WIRING_BOUND_EVENT_TYPE_NOT_BAR_CLOSED


def test_corr01_ast_authenticity_precedes_provider_call():
    """AST (ТЗ коррекции §4; структурное доказательство): в provision()
    доказательство подлинности bound event (полный provenance-конвейер
    источника + скан привязки ПО DeliveryReport.events) выполняется ДО
    конструирования HistoricalContextProvider и ДО build_for_event() —
    контекст не строится до завершения всех проверок."""
    tree = _wiring_tree()
    provision_func = None
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "provision":
            provision_func = node
            break
    assert provision_func is not None, "provision() не найден в wiring"

    def _call_name(call_node):
        func = call_node.func
        if isinstance(func, ast.Attribute):
            return func.attr
        if isinstance(func, ast.Name):
            return func.id
        return None

    tracked = ("read_accepted_records",
               "_verify_bound_event_authenticity",
               "HistoricalContextProvider", "build_for_event")
    first_index = {}
    for position, statement in enumerate(provision_func.body):
        for node in ast.walk(statement):
            if isinstance(node, ast.Call):
                name = _call_name(node)
                if name in tracked and name not in first_index:
                    first_index[name] = position
    missing = [name for name in tracked if name not in first_index]
    assert not missing, f"вызовы не найдены в provision(): {missing}"
    assert first_index["read_accepted_records"] < \
        first_index["_verify_bound_event_authenticity"] < \
        first_index["HistoricalContextProvider"] < \
        first_index["build_for_event"], (
            f"порядок проверок нарушен (ТЗ коррекции §4): {first_index}")
