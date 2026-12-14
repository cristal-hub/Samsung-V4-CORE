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
    WIRING_BOUND_EVENT_INSTRUMENT_MISMATCH,
    WIRING_BOUND_EVENT_MALFORMED,
    WIRING_BOUND_EVENT_NOT_FOUND,
    WIRING_BOUND_EVENT_SEQUENCE_MISMATCH,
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
# CORRECTION-01: adversarial-тесты подлинности bound event (A–J)
# =============================================================================
# Требование CORRECTION-01: перед построением HistoricalContext wiring
# доказывает по DeliveryReport.events, что пара (bound_event_id,
# bound_event_sequence) — РОВНО одно реально принятое событие. Отказ
# проверяется по РЕЗУЛЬТАТУ (typed exception с причиной wiring либо
# typed INVALID-исход провайдера на тех же замороженных объектах), а не
# по факту вызова приватной функции. Канал отказа каждого сценария
# задокументирован в отчёте CORRECTION-01.
# =============================================================================

def _provision_raw(wiring, report, *, instrument_id=INSTRUMENT,
                   bound_event_id, sequence, run=RUN, epoch=EPOCH,
                   min_bars=None):
    """provision с ЯВНОЙ парой (id, sequence) — для подмен/фабрикаций
    (никакого _bound_for: пара не обязана быть корректной)."""
    return wiring.provision(
        runtime_instance_id="rti-stage-d-1",
        execution_run_id=run,
        instrument_id=instrument_id,
        stream_epoch=epoch,
        bound_event_id=bound_event_id,
        bound_event_sequence=sequence,
        min_bars_required=min_bars)


def test_correction01_a_substituted_id_refused(tmp_path):
    """A [INTEGRATION]: подмена ID — передан event_id другого принятого
    события (seq 5), sequence оставлен прежним (4). Пара не соответствует
    одному принятому событию -> typed отказ wiring ДО провайдера."""
    dataset = _build_dataset(
        tmp_path, [10.0, 10.5, 11.0, 11.5, 12.0])
    report = _run_driver(dataset, _directory())
    assert report.status == "DELIVERED"
    wiring = HistoricalContextWiring(dataset, report)
    foreign_id = _bound_for(report, sequence=5)
    with pytest.raises(HistoricalContextProvisioningError) as exc_info:
        _provision_raw(wiring, report, bound_event_id=foreign_id,
                       sequence=4)
    assert exc_info.value.reason == WIRING_BOUND_EVENT_SEQUENCE_MISMATCH
    assert "sequence_number" in exc_info.value.detail


def test_correction01_b_substituted_sequence_refused(tmp_path):
    """B [INTEGRATION]: подмена sequence — передан корректный event_id
    (seq 4), но sequence другого события (5) -> typed отказ."""
    dataset = _build_dataset(
        tmp_path, [10.0, 10.5, 11.0, 11.5, 12.0])
    report = _run_driver(dataset, _directory())
    wiring = HistoricalContextWiring(dataset, report)
    real_id = _bound_for(report, sequence=4)
    with pytest.raises(HistoricalContextProvisioningError) as exc_info:
        _provision_raw(wiring, report, bound_event_id=real_id, sequence=5)
    assert exc_info.value.reason == WIRING_BOUND_EVENT_SEQUENCE_MISMATCH
    assert repr(real_id) in exc_info.value.detail


def test_correction01_c_foreign_instrument_refused(tmp_path):
    """C [INTEGRATION]: bound event ДРУГОГО инструмента (реальный
    gazp_test-событие) при запросе sber_test -> typed отказ wiring ДО
    провайдера (никакой автоподмены инструмента; окно sber не строится
    относительно чужого якоря)."""
    dataset = tmp_path / "dataset"
    dataset.mkdir()
    _write_csv(dataset / "BBG000000009.csv", [10.0, 10.5, 11.0, 11.5])
    _write_csv(dataset / "BBG000000017.csv", [20.0, 20.5, 21.0, 21.5])
    loaded = HistoricalDataSource().load([
        InstrumentFileSpec(figi="BBG000000009", ticker="SBER",
                           csv_path=dataset / "BBG000000009.csv"),
        InstrumentFileSpec(figi="BBG000000017", ticker="GAZP",
                           csv_path=dataset / "BBG000000017.csv"),
    ])
    directory = InstrumentDirectory()
    directory.bind(figi="BBG000000009", ticker="SBER",
                   instrument_id="sber_test")
    directory.bind(figi="BBG000000017", ticker="GAZP",
                   instrument_id="gazp_test")
    report = _run_driver(loaded, directory)
    assert report.status == "DELIVERED"
    wiring = HistoricalContextWiring(loaded, report)
    foreign_bound_id = _bound_for(report, instrument_id="gazp_test",
                                  sequence=3)
    with pytest.raises(HistoricalContextProvisioningError) as exc_info:
        _provision_raw(wiring, report, instrument_id="sber_test",
                       bound_event_id=foreign_bound_id, sequence=3)
    assert exc_info.value.reason == \
        WIRING_BOUND_EVENT_INSTRUMENT_MISMATCH
    assert "gazp_test" in exc_info.value.detail


def test_correction01_d_foreign_epoch_refused():
    """D [CONTRACT-SIM]: bound event чужой stream epoch -> отказ, конверт
    не построен. Запись чужой эпохи разрушает provenance-конвейер
    (RECORD_EPOCH_MISMATCH) — отказ идёт typed INVALID-исходом провайдера
    на тех же замороженных объектах (канал Stage D сохранён); wiring-ветка
    BOUND_EVENT_EPOCH_MISMATCH остаётся защитной глубиной."""
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report(
        events=(_sim_record(1), _sim_record(2, epoch=2), _sim_record(3),
                _sim_record(4))))
    outcome = _sim_outcome(wiring, sequence=2)
    assert outcome.provider_status is HistoricalProviderStatus.INVALID
    assert "RECORD_EPOCH_MISMATCH" in outcome.reason
    assert outcome.context is None


def test_correction01_e_missing_bound_event_refused(tmp_path):
    """E [INTEGRATION]: event_id отсутствует в DeliveryReport.events ->
    typed отказ wiring ДО провайдера (отсутствие доказательства — не
    разрешение; никакой выборки «ближайшего» события)."""
    dataset = _build_dataset(
        tmp_path, [10.0, 10.5, 11.0, 11.5, 12.0])
    report = _run_driver(dataset, _directory())
    wiring = HistoricalContextWiring(dataset, report)
    with pytest.raises(HistoricalContextProvisioningError) as exc_info:
        _provision_raw(wiring, report,
                       bound_event_id="bar_closed-000099-ghost",
                       sequence=4)
    assert exc_info.value.reason == WIRING_BOUND_EVENT_NOT_FOUND
    assert "bar_closed-000099-ghost" in exc_info.value.detail


def test_correction01_e_sim_missing_bound_event_refused():
    """E [CONTRACT-SIM]: та же ветка на симуляции формы: provenance чист,
    но пары с таким event_id в отчёте нет -> typed отказ wiring."""
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report())
    with pytest.raises(HistoricalContextProvisioningError) as exc_info:
        _provision_raw(wiring, _sim_report(),
                       instrument_id="sim_id",
                       bound_event_id="bar_closed-999999-sim",
                       sequence=3)
    assert exc_info.value.reason == WIRING_BOUND_EVENT_NOT_FOUND


def test_correction01_f_duplicate_bound_event_refused():
    """F [CONTRACT-SIM]: две записи с одним event_id (остальные поля
    совпадают) -> отказ, конверт не построен. Дубликат разрушает
    provenance-конвейер (DUPLICATE_EVENT, I-6) — отказ идёт typed
    INVALID-исходом провайдера на тех же замороженных объектах;
    wiring-ветка BOUND_EVENT_DUPLICATE остаётся защитной глубиной."""
    duplicated = _sim_record(2)
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report(
        events=(_sim_record(1), duplicated, _sim_record(2),
                _sim_record(4))))
    outcome = _sim_outcome(wiring, sequence=2)
    assert outcome.provider_status is HistoricalProviderStatus.INVALID
    assert "DUPLICATE_EVENT" in outcome.reason
    assert outcome.context is None


def test_correction01_g_request_type_refusals(tmp_path):
    """G1 [INTEGRATION]: некорректные типы bound_event_sequence на входе
    (bool/строка/float/отрицательное) — структурный typed отказ wiring
    (валидация identity TC-2: bool не int; никакого коэрцирования)."""
    dataset = _build_dataset(tmp_path, [10.0, 10.5, 11.0])
    report = _run_driver(dataset, _directory())
    wiring = HistoricalContextWiring(dataset, report)
    real_id = _bound_for(report, sequence=2)
    for bad_sequence in (True, "2", 2.0, -1, None):
        with pytest.raises(HistoricalContextProvisioningError) as \
                exc_info:
            _provision_raw(wiring, report, bound_event_id=real_id,
                           sequence=bad_sequence)
        assert exc_info.value.reason == WIRING_IDENTITY_STRUCTURE_INVALID


def test_correction01_g_record_bool_sequence_refused():
    """G2 [CONTRACT-SIM]: sequence_number matched-записи == True при
    provenance-чистом отчёте (source не типизирует поля) -> wiring
    отвергает ДО провайдера: bool не принимается вместо int, True == 1
    не проходит как sequence 1 (typed MALFORMED)."""
    forged = _sim_record(1)
    forged.sequence_number = True
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report(
        events=(forged, _sim_record(2), _sim_record(3), _sim_record(4))))
    with pytest.raises(HistoricalContextProvisioningError) as exc_info:
        _sim_outcome(wiring, sequence=1)
    assert exc_info.value.reason == WIRING_BOUND_EVENT_MALFORMED
    assert "True" in exc_info.value.detail


def test_correction01_h_positive_control_provisioned(tmp_path):
    """H [INTEGRATION]: положительный контроль — корректная пара
    (event_id, sequence) из принятого отчёта продолжает строить контекст:
    PROVISIONED, окно = префикс строго предшествующих принятых баров,
    значения — зеркало CSV, identity прогона (существующие TC-2 правила
    не изменены корректировкой)."""
    dataset = _build_dataset(
        tmp_path, [10.0, 10.5, 11.0, 11.5, 12.0])
    report = _run_driver(dataset, _directory())
    wiring = HistoricalContextWiring(dataset, report)
    outcome = _provision(wiring, report, sequence=4)
    assert outcome.provider_status is HistoricalProviderStatus.PROVISIONED
    assert outcome.reason is None
    context = outcome.context
    assert tuple(bar.sequence_number for bar in context.bars) == (1, 2, 3)
    assert tuple(bar.close for bar in context.bars) == (10.0, 10.5, 11.0)
    assert context.status is HistoricalContextStatus.COMPLETE
    assert context.execution_run_id == RUN
    assert context.stream_epoch == EPOCH
    assert context.instrument_id == INSTRUMENT
    assert recomputed_historical_context_sha256(context) == \
        context.historical_context_sha256


def test_correction01_i_no_lookahead_with_authentic_binding(tmp_path):
    """I [INTEGRATION]: при корректной привязке ни один бар с sequence,
    равным или большим sequence bound event, не попадает в окно (строгое
    `<`, I-2); доступ bar(offset >= 0) — typed lookahead-отказ TC-2."""
    dataset = _build_dataset(
        tmp_path, [10.0, 10.5, 11.0, 11.5, 12.0, 12.5])
    report = _run_driver(dataset, _directory())
    wiring = HistoricalContextWiring(dataset, report)
    outcome = _provision(wiring, report, sequence=4)
    context = outcome.context
    assert tuple(bar.sequence_number for bar in context.bars) == (1, 2, 3)
    assert all(bar.sequence_number <
               context.bound_event.sequence_number
               for bar in context.bars)
    assert not any(bar.sequence_number >= 4 for bar in context.bars)
    assert context.newest_sequence == 3
    with pytest.raises(HistoricalContextLookaheadError):
        context.bar(0)


def test_correction01_j_no_side_effects_on_refusal(tmp_path):
    """J1 [INTEGRATION]: при отказе подлинности контекст не создаётся,
    dataset/report не изменяются, состояние wiring не отравляется:
    последующий корректный provision успешен и детерминирован."""
    dataset = _build_dataset(
        tmp_path, [10.0, 10.5, 11.0, 11.5, 12.0])
    report = _run_driver(dataset, _directory())
    wiring = HistoricalContextWiring(dataset, report)
    snapshot = tuple(
        (record.event_id, record.sequence_number, record.instrument_id,
         record.stream_epoch, record.event_type, record.close)
        for record in report.events)
    status_before = report.status
    sha_before = dataset.manifest.dataset_sha256
    with pytest.raises(HistoricalContextProvisioningError):
        _provision_raw(wiring, report,
                       bound_event_id=_bound_for(report, sequence=5),
                       sequence=4)
    assert tuple(
        (record.event_id, record.sequence_number, record.instrument_id,
         record.stream_epoch, record.event_type, record.close)
        for record in report.events) == snapshot
    assert report.status == status_before
    assert dataset.manifest.dataset_sha256 == sha_before
    # никакой анти-коррупции состояния: корректный provision работает
    outcome = _provision(wiring, report, sequence=4)
    assert outcome.provider_status is HistoricalProviderStatus.PROVISIONED
    fresh = HistoricalContextWiring(dataset, report)
    assert _provision(fresh, report, sequence=4).provenance == \
        outcome.provenance


def test_correction01_j_sim_no_state_poisoning():
    """J2 [CONTRACT-SIM]: отказ подлинности на симуляции не оставляет
    состояния: последующий корректный provision идентичен свежему wiring
    (никакого кэша/скрытых флагов)."""
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report())
    with pytest.raises(HistoricalContextProvisioningError):
        _provision_raw(wiring, _sim_report(), instrument_id="sim_id",
                       bound_event_id="bar_closed-999999-sim",
                       sequence=3)
    outcome = _sim_outcome(wiring)
    fresh = HistoricalContextWiring(_sim_dataset(), _sim_report())
    fresh_outcome = _sim_outcome(fresh)
    assert outcome.provider_status is \
        fresh_outcome.provider_status
    assert outcome.context.as_jsonable() == \
        fresh_outcome.context.as_jsonable()
    assert outcome.provenance == fresh_outcome.provenance


def test_correction01_sim_substituted_pair_refused():
    """A/B [CONTRACT-SIM]: та же ветка SEQUENCE_MISMATCH на симуляции
    формы: реальный id записи 3 при sequence 2 -> typed отказ wiring."""
    wiring = HistoricalContextWiring(_sim_dataset(), _sim_report())
    with pytest.raises(HistoricalContextProvisioningError) as exc_info:
        _provision_raw(wiring, _sim_report(), instrument_id="sim_id",
                       bound_event_id="bar_closed-000003-sim",
                       sequence=2)
    assert exc_info.value.reason == WIRING_BOUND_EVENT_SEQUENCE_MISMATCH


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
