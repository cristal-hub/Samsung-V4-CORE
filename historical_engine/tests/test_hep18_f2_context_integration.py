# historical_engine/tests/test_hep18_f2_context_integration.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P18 STAGE F2.
# HISTORICAL CONTEXT PRODUCTION INTEGRATION — тестовый набор F2.
#
# НОРМАТИВНАЯ ОСНОВА: задание HE-P18 F2 §6 (temporal safety / no
# lookahead), §7 (multi-instrument / multi-event), §8 (determinism and
# replay), §9 (failure injection), §10 (execution boundary guard), §11
# (test architecture: LEVEL A-E; идентификаторы F2-S01…; запрещены
# always-true assertions, мёртвые ветви, if False, or True, широкие
# pytest.raises(Exception) без строгой последующей проверки, проверки
# только по тексту, фиктивный production runner, ожидание, сформированное
# тем же кодом, который проверяется).
#
# УРОВНИ (§11):
#   LEVEL A — CONTRACT: TC-2 factory/provider: identity, temporal
#             semantics, typed errors (F2-S01…F2-S04).
#   LEVEL B — INTEGRATION: реальные HistoricalDataset/HistoricalEventDriver/
#             DeliveryReport/Stage D/production integration component
#             (F2-S05…F2-S10, F2-S23).
#   LEVEL C — DOWNSTREAM HANDOFF: реальная передача контекста
#             предусмотренному consumer'у; consumer получает РОВНО
#             контекст текущего события (F2-S11…F2-S14).
#   LEVEL D — SAFETY: no lookahead, fail closed, no execution, no side
#             effects (F2-S15…F2-S22; инъекции отказов — тестовые
#             duck-typed объекты ЯВНО помечены MOCK-ONLY).
#   LEVEL E — REPLAY: determinism, repeated runs, stable provenance
#             (F2-S24…F2-S26).
#
# КАЖДЫЙ тест проверяет конкретные наблюдаемые факты (значения identity,
# хеши, содержимое окна, typed reason codes, счётчики) — «код не упал»
# не является проверкой нигде. Защищённые тесты предыдущих стадий не
# изменяются. MOCK-ONLY пометка: инъекционные объекты (adversarial
# dataset/report/ledger/reader-view) — ТОЛЬКО тестовый инжекционный
# механизм отказов; production proof — только тесты на РЕАЛЬНЫХ
# компонентах (Level B/C/E).
#
# БЕЗОПАСНОСТЬ: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION; fixture-данные —
# синтетические CSV; никакого wall-clock/сети/окружения; execution не
# активируется (G02 не пересекается).

from __future__ import annotations

import ast
import copy
import dataclasses
import os
import sys
from typing import Mapping, Optional, Tuple

import pytest

from historical_engine.clock import SimulationClock

# --- контест HE-1 (синтетические данные) --------------------------------------
from conftest import (
    FIGI_A,
    FIGI_B,
    TICKER_A,
    TICKER_B,
    make_spec,
    write_csv,
)

# --- существующий production контур (публичные API; файлы не изменяются) ------
from historical_engine.context_integration import (
    CONTEXT_INTEGRATION_REASON_CODES,
    CONTEXT_INTEGRATION_SCHEMA_VERSION,
    HistoricalContextDelivery,
    HistoricalContextDeliveryLedger,
    HistoricalContextIntegrationError,
    HistoricalContextProductionIntegrator,
    HistoricalContextProductionPipeline,
    HistoricalProvisioningEvidenceRow,
    recomputed_integration_report_sha256,
)
from historical_engine.event_driver import (
    DeliveryReport,
    EventDriverInputError,
    HistoricalEventDriver,
)
from historical_engine.virtual_integration import (
    EXECUTION_DISABLED,
    VirtualIntegration,
    VirtualIntegrationBuilder,
)
from exit_contracts.errors import (
    HistoricalContextInsufficientError,
    HistoricalContextInvalidError,
    HistoricalContextLookaheadError,
)
from exit_contracts.historical_context import (
    ClosedBarRecord,
    HistoricalContext,
    HistoricalContextFactory,
    HistoricalContextStatus,
)
from exit_contracts.providers.historical_context_provider import (
    BarWindowSource,
    HistoricalContextProvider,
    HistoricalProviderStatus,
    HistoricalWindowRequest,
    RECORD_FIELDS,
    SourceReadError,
    SOURCE_UNAVAILABLE,
)
from exit_glue.historical_context_wiring import (
    HistoricalContextWiring,
    WIRING_BOUND_EVENT_NOT_FOUND,
    WIRING_RUN_IDENTITY_MISMATCH,
)

# --- заимствованный технический контур-фикстура HE-P17 (НЕ торговая
# --- стратегия; сборка ТОЛЬКО публичными API; файл не изменяется) -------------
from test_hep17_end_to_end_integration import (
    build_position_policy,
    make_definition_mapping,
    make_profile_mapping,
)

# --- константы контура HE-P18 F2 (детерминированные) ---------------------------

INST_A = "inst_f2_a"
INST_B = "inst_f2_b"
BINDINGS = ((FIGI_A, TICKER_A, INST_A),
            (FIGI_B, TICKER_B, INST_B))
PRICE_SOURCE = "f2_price_provider"
EXECUTION_POLICY_VERSION = "f2_execution_v1"
EXECUTION_RUN_ID = "run_f2_e2e"
DATASET_ID = "f2_e2e_dataset_v1"
RISK_PROFILE_ID = "f2_risk_profile"
RISK_POLICY_VERSION = "f2_risk_v1"

RISK_CONSTRAINTS = {
    "MAX_ACTIVE_POSITIONS": {"enabled": True, "limit": 5},
    "MAX_POSITIONS_PER_INSTRUMENT": {"enabled": True, "limit": 5},
    "MAX_INSTRUMENT_EXPOSURE": {"enabled": False, "limit": 100000.0},
    "MAX_TOTAL_EXPOSURE": {"enabled": False, "limit": 1000000.0},
    "MIN_PERIOD_PNL": {"enabled": False, "limit": -100000.0},
    "MAX_CONSECUTIVE_LOSSES": {"enabled": False, "limit": 10},
}

# --- сборка синтетических данных (детерминированная; РАЗНЫЕ уровни цен
# --- инструментов — кросс-инструментальное загрязнение окна детектируемо) -----


def _rows_with_base(count: int, *, base_price: float) -> "list[str]":
    """Детерминированные валидные строки с заданной базой цены
    (геометрия high=open+2, low=open-1, close=open+1; mirrors conftest)."""
    from conftest import synthetic_timestamp

    rows = []
    for index in range(count):
        ts = synthetic_timestamp(index)
        open_price = base_price + index * 0.5
        high = open_price + 2.0
        low = open_price - 1.0
        close = open_price + 1.0
        volume = 1000.0 + 10 * index
        rows.append(f"{ts},{open_price},{high},{low},{close},{volume}")
    return rows


def build_dataset(source, data_dir, *, rows=6):
    """Синтетический HistoricalDataset из двух инструментов; общая
    временная сетка; РАЗНЫЕ ценовые уровни (A: база 100, B: база 200)."""
    specs = []
    for figi, ticker, filename, base in (
            (FIGI_A, TICKER_A, "a.csv", 100.0),
            (FIGI_B, TICKER_B, "b.csv", 200.0)):
        write_csv(data_dir / filename,
                  rows=_rows_with_base(rows, base_price=base))
        specs.append(make_spec(data_dir, figi=figi, ticker=ticker,
                               filename=filename))
    return source.load(specs)


def build_config(dataset) -> object:
    from historical_engine.virtual_integration import VirtualRunConfig
    return VirtualRunConfig(
        dataset=dataset,
        bindings=BINDINGS,
        definition_mapping=make_definition_mapping(),
        profile_mapping=make_profile_mapping(),
        execution_run_id=EXECUTION_RUN_ID,
        data_source_id=DATASET_ID,
        execution_policy_version=EXECUTION_POLICY_VERSION,
        risk_constraints=RISK_CONSTRAINTS,
        risk_profile_id=RISK_PROFILE_ID,
        risk_policy_version=RISK_POLICY_VERSION,
        decision_condition_bindings={"c_count_enough": "count"},
        decision_scoring_threshold_param="score_threshold",
        position_policy=build_position_policy(),
        price_source_label=PRICE_SOURCE,
    )


# --- фикстуры -------------------------------------------------------------------

@pytest.fixture()
def dataset(source, data_dir):
    return build_dataset(source, data_dir, rows=6)


@pytest.fixture()
def config(dataset):
    return build_config(dataset)


@pytest.fixture()
def integration(config):
    return VirtualIntegrationBuilder().build(config)


@pytest.fixture()
def outcome(pipeline):
    return pipeline.run()


@pytest.fixture()
def pipeline(config):
    return HistoricalContextProductionPipeline(config)


# --- вспомогательные (только публичные данные) -----------------------------------


def _records_of(report, instrument_id: str) -> Tuple:
    return tuple(record for record in report.events
                 if record.instrument_id == instrument_id)


def _expect_integration_error(excinfo, reason_code: str, *,
                              detail_contains: Optional[str] = None) -> None:
    """Строгая проверка typed отказа: закрытый reason_code + (опционально)
    вербатим-фрагмент детали. Никаких широких исключений."""
    error = excinfo.value
    assert isinstance(error, HistoricalContextIntegrationError)
    assert error.reason_code == reason_code, (
        f"ожидается {reason_code!r}, получено {error.reason_code!r}: "
        f"{error.detail!r}")
    if detail_contains is not None:
        assert detail_contains in error.detail, (
            f"в детали отказа отсутствует вербатим {detail_contains!r}: "
            f"{error.detail!r}")


# =============================================================================
# LEVEL A — CONTRACT (TC-2 factory/provider; identity; temporal; typed errors)
# =============================================================================


def test_f2_s01_tc2_strict_less_no_lookahead_contract():
    """F2-S01 (LEVEL A; Phase D сценарии 2/3): контракт TC-2 — СТРОГОЕ
    `<`: бар sequence == bound и sequence == bound+1 — typed lookahead-
    отказ; строго предшествующий — принимается. Ожидание ИЗ контракта
    (historical_context.py §6.2.2(3)), не из результата теста."""
    def bar(seq):
        return ClosedBarRecord(open=10.0, high=12.0, low=9.0, close=11.0,
                               volume=1.0, sequence_number=seq,
                               event_time="2026-01-05T10:00:00Z")
    kwargs = dict(bound_event_id="evt_bound",
                  bound_event_sequence=5,
                  runtime_instance_id="rti_f2_a",
                  execution_run_id=EXECUTION_RUN_ID,
                  instrument_id=INST_A, stream_epoch=1,
                  min_bars_required=None)
    # 1) бар текущего события (sequence == bound) — lookahead-отказ.
    with pytest.raises(HistoricalContextLookaheadError) as exc:
        HistoricalContextFactory.build([bar(5)], **kwargs)
    assert "lookahead" in str(exc.value)
    # 2) бар будущего события (sequence == bound+1) — lookahead-отказ.
    with pytest.raises(HistoricalContextLookaheadError) as exc:
        HistoricalContextFactory.build([bar(6)], **kwargs)
    assert "lookahead" in str(exc.value)
    # 3) строго предшествующий бар — конверт строится.
    context = HistoricalContextFactory.build([bar(4)], **kwargs)
    assert context.status is HistoricalContextStatus.COMPLETE
    assert context.bars[0].sequence_number == 4


def test_f2_s02_tc2_threshold_mechanism_unchanged():
    """F2-S02 (LEVEL A; Phase D сценарии 14/15): механизм порога
    сохраняется: None = порог не заявлен (COMPLETE при любой длине,
    включая пустое окно); явный минимум не достигнут ->
    INSUFFICIENT_HISTORY (typed статус, не отказ, не «тихое усечение»).
    F2 порог не выбирает (OD-4 — owner)."""
    kwargs = dict(bound_event_id="evt_bound", bound_event_sequence=10,
                  runtime_instance_id="rti_f2_a",
                  execution_run_id=EXECUTION_RUN_ID,
                  instrument_id=INST_A, stream_epoch=1)
    # 1) пустое окно + None-порог -> COMPLETE, границы None (без нулей).
    empty = HistoricalContextFactory.build([], min_bars_required=None,
                                           **kwargs)
    assert empty.status is HistoricalContextStatus.COMPLETE
    assert empty.bars == ()
    assert empty.oldest_sequence is None
    assert empty.newest_sequence is None
    # 2) явный порог 3, баров 2 -> INSUFFICIENT_HISTORY (typed).
    bars = [ClosedBarRecord(open=10.0 + i, high=12.0 + i, low=9.0 + i,
                            close=11.0 + i, volume=1.0,
                            sequence_number=i + 1,
                            event_time="2026-01-05T10:00:00Z")
            for i in range(2)]
    insufficient = HistoricalContextFactory.build(
        bars, min_bars_required=3, **kwargs)
    assert insufficient.status is \
        HistoricalContextStatus.INSUFFICIENT_HISTORY
    assert len(insufficient.bars) == 2
    # 3) потребитель полного комплекта получает typed отказ
    #    (HistoricalContextInsufficientError), а не тишину.
    with pytest.raises(HistoricalContextInsufficientError):
        insufficient.require_complete()


def test_f2_s03_tc2_order_and_duplicate_typed_refusals():
    """F2-S03 (LEVEL A; Phase D сценарии 4/5): нарушение порядка
    oldest->newest и дубликат sequence — typed refusal фабрики TC-2;
    никакой тихой пересортировки."""
    def bar(seq, t):
        return ClosedBarRecord(open=10.0, high=12.0, low=9.0, close=11.0,
                               volume=1.0, sequence_number=seq,
                               event_time=t)
    kwargs = dict(bound_event_id="evt_bound", bound_event_sequence=10,
                  runtime_instance_id="rti_f2_a",
                  execution_run_id=EXECUTION_RUN_ID,
                  instrument_id=INST_A, stream_epoch=1,
                  min_bars_required=None)
    # 1) перемешанная последовательность (D-4) — отказ порядка.
    with pytest.raises(HistoricalContextInvalidError) as exc:
        HistoricalContextFactory.build(
            [bar(3, "2026-01-05T10:00:00Z"),
             bar(2, "2026-01-05T10:05:00Z")], **kwargs)
    assert "нарушение порядка oldest -> newest" in str(exc.value)
    assert "никакой тихой пересортировки" in str(exc.value)
    # 2) дублированная sequence (D-5) — отказ дубликата.
    with pytest.raises(HistoricalContextInvalidError) as exc:
        HistoricalContextFactory.build(
            [bar(3, "2026-01-05T10:00:00Z"),
             bar(3, "2026-01-05T10:05:00Z")], **kwargs)
    assert "дубликат" in str(exc.value)


class _StaticWindowSource(BarWindowSource):
    """LEVEL A fixture-источник провайдера (замороженный кортеж записей;
    МОК-ONLY по построению: юнит-фикстура Level A, не production proof;
    production источник — HistoricalDatasetDeliveryWindowSource, Level B)."""

    def __init__(self, records: Tuple[Mapping, ...]) -> None:
        self._records = records

    def read_accepted_records(self, *, instrument_id: str,
                              stream_epoch: int) -> Tuple[Mapping, ...]:
        if instrument_id != INST_A or stream_epoch != 1:
            raise SourceReadError(
                SOURCE_UNAVAILABLE,
                f"fixture: поток {instrument_id!r}/{stream_epoch} "
                "не существует")
        return self._records


def test_f2_s04_provider_window_rules_identity_and_fields():
    """F2-S04 (LEVEL A; Phase D сценарии 6/7/8 на уровне провайдера):
    правила окна §7 — identity-фильтр (instrument_id/stream_epoch),
    BAR_CLOSED-only, строгое `<`, RECORD_FIELDS. Провайдер реальный;
    источник — замороженная fixture (помечен MOCK-ONLY)."""
    def record(seq, *, instrument_id=INST_A, stream_epoch=1,
               event_type="BAR_CLOSED", event_time=None):
        return {
            "event_id": f"evt_{seq:03d}", "event_type": event_type,
            "instrument_id": instrument_id,
            "event_time": event_time or f"2026-01-05T10:{seq:02d}:00Z",
            "sequence_number": seq, "stream_epoch": stream_epoch,
            "open": 100.0, "high": 102.0, "low": 99.0, "close": 101.0,
            "volume": 10.0,
        }

    request = HistoricalWindowRequest(
        runtime_instance_id="rti_f2_a", execution_run_id=EXECUTION_RUN_ID,
        instrument_id=INST_A, stream_epoch=1,
        bound_event_id="evt_004", bound_event_sequence=4,
        min_bars_required=None)
    records = tuple(
        record(seq) for seq in (1, 2, 3, 4, 5))  # 4/5 — будущие
    result = HistoricalContextProvider(
        _StaticWindowSource(records), request).build_for_event()
    # 1) статус PROVISIONED; окно — СТРОГО предшествующие (1..3);
    #    текущий (4) и будущий (5) исключены.
    assert result.status is HistoricalProviderStatus.PROVISIONED
    assert result.reason is None
    sequences = [bar.sequence_number for bar in result.context.bars]
    assert sequences == [1, 2, 3]
    # 2) identity конверта == identity запроса (все поля).
    context = result.context
    assert context.runtime_instance_id == "rti_f2_a"
    assert context.execution_run_id == EXECUTION_RUN_ID
    assert context.instrument_id == INST_A
    assert context.stream_epoch == 1
    assert context.bound_event.event_id == "evt_004"
    assert context.bound_event.sequence_number == 4
    # 3) чужой инструмент / чужая эпоха — источник недоступен для
    #    identity -> MISSING (никогда не пустое окно).
    other = HistoricalWindowRequest(
        runtime_instance_id="rti_f2_a", execution_run_id=EXECUTION_RUN_ID,
        instrument_id=INST_B, stream_epoch=1,
        bound_event_id="evt_004", bound_event_sequence=4,
        min_bars_required=None)
    other_result = HistoricalContextProvider(
        _StaticWindowSource(records), other).build_for_event()
    assert other_result.status is HistoricalProviderStatus.MISSING
    assert other_result.context is None
    assert SOURCE_UNAVAILABLE in other_result.reason
    # 4) не-BAR_CLOSED запись — INVALID (RECORD_NOT_BAR_CLOSED).
    non_bar = tuple(
        record(seq, event_type="SESSION_STARTED") if seq == 2
        else record(seq) for seq in (1, 2, 3))
    bad_request = HistoricalWindowRequest(
        runtime_instance_id="rti_f2_a", execution_run_id=EXECUTION_RUN_ID,
        instrument_id=INST_A, stream_epoch=1,
        bound_event_id="evt_003", bound_event_sequence=3,
        min_bars_required=None)
    bad = HistoricalContextProvider(
        _StaticWindowSource(non_bar), bad_request).build_for_event()
    assert bad.status is HistoricalProviderStatus.INVALID
    assert "RECORD_NOT_BAR_CLOSED" in bad.reason
    # 5) контракт записи: RECORD_FIELDS — закрытый словарь полей потока.
    assert set(RECORD_FIELDS) == {
        "event_id", "event_type", "instrument_id", "event_time",
        "sequence_number", "stream_epoch", "open", "high", "low",
        "close", "volume"}


# =============================================================================
# LEVEL B — INTEGRATION (реальные dataset/driver/report/Stage D/F2 component)
# =============================================================================


def test_f2_s05_full_production_pipeline_provisions_every_event(
        outcome):
    """F2-S05 (LEVEL B): полный production pipeline: реальный прогон
    (build/run/finalize_audit/results collect) + provisioning КАЖДОГО
    принятого события через РЕАЛЬНЫЙ Stage D + typed handoff.
    Проверяются факты, а не отсутствие исключений."""
    report = outcome.delivery_report
    integration_report = outcome.context_integration_report
    # 1) production путь не изменён: DELIVERED, полная доставка.
    assert report.status == "DELIVERED"
    assert report.delivered_count == len(report.events) == 12
    assert report.execution_run_id == EXECUTION_RUN_ID
    # 2) reconcile реального Audit Ledger — RECONCILED по всем слоям.
    assert set(outcome.reconcile_summary) == {
        "DECISION_STREAM", "SIGNAL", "RISK", "POSITION", "EXECUTION"}
    assert all(status == "RECONCILED"
               for status in outcome.reconcile_summary.values())
    # 3) provisioning: КАЖДОЕ событие provisioned + доставлено.
    assert integration_report.provisioned_count == 12
    assert integration_report.handoff_count == 12
    assert integration_report.delivered_count == 12
    assert len(integration_report.evidence) == 12
    assert all(row.provider_status == "PROVISIONED"
               for row in integration_report.evidence)
    assert all(row.delivery_status == "HANDOFF_DELIVERED"
               for row in integration_report.evidence)
    # 4) identity: evidence-строки == записям отчёта (по порядку).
    for row, record in zip(integration_report.evidence, report.events):
        assert row.record_index == record.index
        assert row.event_id == record.event_id
        assert row.event_sequence_number == record.sequence_number
        assert row.instrument_id == record.instrument_id
        assert row.figi == record.figi
        assert row.stream_epoch == record.stream_epoch
        assert row.execution_run_id == EXECUTION_RUN_ID
        assert row.dataset_sha256 == report.dataset_sha256
    # 5) runtime-экземпляры: РОВНО по одному на инструмент.
    assert len(integration_report.runtime_instance_ids) == 2
    rids = set(integration_report.runtime_instance_ids)
    assert len(rids) == 2
    rid_by_instrument = {row.instrument_id: row.runtime_instance_id
                         for row in integration_report.evidence}
    assert rid_by_instrument[INST_A] != rid_by_instrument[INST_B]
    # 6) self-hash сводного отчёта сходится (ATD-9).
    assert integration_report.report_sha256 == \
        recomputed_integration_report_sha256(integration_report)
    # 7) production результат HE-4 собран (существующий финал пути).
    assert outcome.historical_run_result.result_sha256
    assert outcome.historical_run_result.event_processing.events_processed == 12
    assert outcome.historical_run_result.event_processing.events_not_processed == 0


def test_f2_s06_window_equals_accepted_prefix_no_lookahead(outcome):
    """F2-S06 (LEVEL B; Phase D сценарии 1/2/3 на production данных):
    окно каждого события == ТОЧНО принятый префикс отчёта того же
    инструмента со sequence < bound (по всем полям); бар текущего
    события и будущие — исключены. Post-run == in-run эквивалентность
    префикса (accepted поток append-only)."""
    report = outcome.delivery_report
    ledger = outcome.delivery_ledger
    accepted_by_instrument_seq = {}
    for record in report.events:
        accepted_by_instrument_seq[
            (record.instrument_id, record.sequence_number)] = record
    for delivery in ledger.deliveries():
        context = delivery.context
        instrument_id = context.instrument_id
        bound_seq = context.bound_event.sequence_number
        expected = [record
                    for record in _records_of(report, instrument_id)
                    if record.sequence_number < bound_seq]
        # 1) размер и порядок окна == префиксу (oldest -> newest).
        assert [bar.sequence_number for bar in context.bars] == \
            [record.sequence_number for record in expected]
        # 2) каждый бар — bit-равенство полей принятой записи.
        for bar, record in zip(context.bars, expected):
            assert bar.sequence_number == record.sequence_number
            assert bar.event_time == record.event_time
            assert bar.open == record.open
            assert bar.high == record.high
            assert bar.low == record.low
            assert bar.close == record.close
            assert bar.volume == record.volume
        # 3) бар текущего события отсутствует в окне (строгое `<`);
        #    будущие бары отсутствуют.
        assert bound_seq not in {
            bar.sequence_number for bar in context.bars}
        assert max((bar.sequence_number for bar in context.bars),
                   default=-1) < bound_seq


def test_f2_s07_empty_history_first_event_complete(outcome):
    """F2-S07 (LEVEL B; Phase D сценарий 14 на production данных):
    первое событие каждого инструмента — пустое окно (нет принятых
    предшествующих баров): status COMPLETE при None-пороге, границы
    None (отсутствие границы — не ноль), конверт доставлен consumer'у."""
    integration_report = outcome.context_integration_report
    ledger = outcome.delivery_ledger
    first_rows = [row for row in integration_report.evidence
                  if row.window_size == 0]
    # 1) РОВНО два пустых окна — первые события двух инструментов.
    assert len(first_rows) == 2
    assert integration_report.empty_windows == 2
    for row in first_rows:
        assert row.context_status == "COMPLETE"
        assert row.oldest_sequence is None
        assert row.newest_sequence is None
    # 2) пустые конверты реально доставлены (не отброшены).
    empty_deliveries = [delivery for delivery in ledger.deliveries()
                        if delivery.context.bars == ()]
    assert len(empty_deliveries) == 2
    for delivery in empty_deliveries:
        context = delivery.context
        assert context.status is HistoricalContextStatus.COMPLETE
        assert context.oldest_sequence is None
        assert context.newest_sequence is None
    # 3) доступ bar(-1) к пустому окну — typed отказ границ (не тишина).
    with pytest.raises(HistoricalContextInvalidError):
        empty_deliveries[0].context.bar(-1)


def test_f2_s08_insufficient_history_typed_status_delivered(source,
                                                            data_dir):
    """F2-S08 (LEVEL B; Phase D сценарий 15 на production данных):
    при заявленном владельцем в ВЫЗОВЕ пороге (механизм Stage D;
    значение — тестовая identity владельческого вызова, НЕ production
    конфигурация F2) недостающая история -> INSUFFICIENT_HISTORY:
    typed статус доставляется КАК ЕСТЬ (не отказ, не подмена COMPLETE)."""
    dataset = build_dataset(source, data_dir, rows=2)
    pipeline = HistoricalContextProductionPipeline(
        build_config(dataset), min_bars_required=5)
    outcome = pipeline.run()
    integration_report = outcome.context_integration_report
    # 1) все 4 события provisioned; НИ ОДНО не COMPLETE.
    assert integration_report.provisioned_count == 4
    assert integration_report.complete_contexts == 0
    assert integration_report.insufficient_contexts == 4
    for row in integration_report.evidence:
        assert row.context_status == "INSUFFICIENT_HISTORY"
        assert row.provider_status == "PROVISIONED"
        assert row.min_bars_required == 5
    # 2) конверты доставлены со статусом INSUFFICIENT_HISTORY (без
    #    ремапа; consumer получает честный статус).
    for delivery in outcome.delivery_ledger.deliveries():
        assert delivery.context.status is \
            HistoricalContextStatus.INSUFFICIENT_HISTORY
        assert delivery.context_status == "INSUFFICIENT_HISTORY"
    # 3) require_complete() typed отказ (E-47 INSUFFICIENT_DATA-путь).
    first_delivery = outcome.delivery_ledger.deliveries()[0]
    with pytest.raises(HistoricalContextInsufficientError):
        first_delivery.context.require_complete()


def test_f2_s09_multi_instrument_shared_timestamps_isolation(outcome):
    """F2-S09 (LEVEL B; Phase E 1-8): два инструмента, общие метки,
    РАЗНЫЕ ценовые уровни, interleaved delivery: окна изолированы
    (A не содержит данных B и наоборот); sequence не смешиваются;
    tie-break (event_time, FIGI) НЕ изменён; контекст не переносится
    между runtime_instance_id/execution_run_id."""
    report = outcome.delivery_report
    ledger = outcome.delivery_ledger
    # 1) порядок доставки: РОВНО чередование A/B по меткам (FIGI_A
    #    лексикографически меньше — при равной метке A первый).
    for index in range(0, len(report.events), 2):
        pair = report.events[index:index + 2]
        assert [record.figi for record in pair] == [FIGI_A, FIGI_B]
        assert pair[0].event_time == pair[1].event_time
    # 2) изоляция окон: бары окна A имеют цены уровня A (база 100),
    #    окна B — уровня B (база 200); кросс-инструментальные цены
    #    (вне диапазона своего уровня) — отказ доказательства.
    for delivery in ledger.deliveries():
        context = delivery.context
        base = 100.0 if context.instrument_id == INST_A else 200.0
        for bar in context.bars:
            assert base - 1.0 <= bar.low <= bar.high <= base + 8.0, (
                f"бар {bar.sequence_number} окна "
                f"{context.instrument_id} вне ценового уровня "
                f"инструмента: {bar.open}/{bar.close}")
    # 3) sequence окне принадлежат потоку СВОЕГО инструмента
    #    (per-instrument нумерация HE-2: 1..N без смешивания).
    for delivery in ledger.deliveries():
        context = delivery.context
        own = {record.sequence_number
               for record in _records_of(report, context.instrument_id)}
        assert {bar.sequence_number for bar in context.bars} <= own
    # 4) разные runtime_instance_id; execution_run_id один и тот же
    #    прогона (переноса между прогонами нет — witness + приёмка).
    rid_by_instrument = {}
    for delivery in ledger.deliveries():
        rid_by_instrument.setdefault(
            delivery.instrument_id, delivery.runtime_instance_id)
        assert delivery.runtime_instance_id == \
            rid_by_instrument[delivery.instrument_id]
        assert delivery.execution_run_id == EXECUTION_RUN_ID
    assert len(rid_by_instrument) == 2
    assert rid_by_instrument[INST_A] != rid_by_instrument[INST_B]


def test_f2_s10_multi_bound_events_windows_grow_strictly(outcome):
    """F2-S10 (LEVEL B; Phase E: несколько bound events на инструмент):
    окна событий одного инструмента строго растут (k-е событие — окно
    из k-1 баров), oldest константен, newest == sequence предыдущего
    события; никакого неконтролируемого состояния между событиями."""
    report = outcome.delivery_report
    ledger = outcome.delivery_ledger
    for instrument_id in (INST_A, INST_B):
        deliveries = [delivery for delivery in ledger.deliveries()
                      if delivery.instrument_id == instrument_id]
        records = _records_of(report, instrument_id)
        assert len(deliveries) == len(records) == 6
        for position, delivery in enumerate(deliveries):
            context = delivery.context
            assert context.bound_event.sequence_number == \
                records[position].sequence_number
            assert len(context.bars) == position
            if position == 0:
                assert context.oldest_sequence is None
                assert context.newest_sequence is None
            else:
                assert context.oldest_sequence == \
                    records[0].sequence_number
                assert context.newest_sequence == \
                    records[position - 1].sequence_number


# =============================================================================
# LEVEL C — DOWNSTREAM HANDOFF (реальная передача предусмотренному consumer'у)
# =============================================================================


def test_f2_s11_consumer_receives_exactly_its_event_context(outcome):
    """F2-S11 (LEVEL C): consumer получает РОВНО контекст текущего
    события: identity доставки == evidence == записи отчёта (6 полей +
    figi/ticker provenance); журнал доставки полон и детерминирован."""
    report = outcome.delivery_report
    integration_report = outcome.context_integration_report
    ledger = outcome.delivery_ledger
    deliveries = ledger.deliveries()
    # 1) полнота: доставок == provisioned == принятых событий.
    assert ledger.count() == integration_report.provisioned_count == \
        len(report.events) == len(deliveries)
    for index, (delivery, row, record) in enumerate(
            zip(deliveries, integration_report.evidence, report.events)):
        # 2) identity доставки == evidence-строки.
        assert delivery.bound_event_id == row.event_id == record.event_id
        assert delivery.bound_event_sequence == \
            row.event_sequence_number == record.sequence_number
        assert delivery.instrument_id == row.instrument_id == \
            record.instrument_id
        assert delivery.stream_epoch == record.stream_epoch
        assert delivery.execution_run_id == row.execution_run_id
        assert delivery.runtime_instance_id == row.runtime_instance_id
        # 3) figi/ticker provenance уровня provisioning.
        assert delivery.figi == record.figi
        assert delivery.ticker == record.ticker
        # 4) конверт несёт РОВНО контекст своего события; хеши
        #    согласованы (context == envelope == evidence).
        assert delivery.context.bound_event.event_id == \
            delivery.bound_event_id
        assert delivery.historical_context_sha256 == \
            row.historical_context_sha256 == \
            delivery.context.historical_context_sha256
        assert delivery.context_status == row.context_status
        assert delivery.schema_version == CONTEXT_INTEGRATION_SCHEMA_VERSION
    # 5) digest журнала детерминирован (повторное чтение — тот же).
    assert ledger.digest() == ledger.digest()
    assert integration_report.ledger_digest == ledger.digest()


def test_f2_s12_duplicate_handoff_refused(outcome):
    """F2-S12 (LEVEL C; Phase G duplicate request): повторная доставка
    ТОГО ЖЕ bound event в тот же ledger — typed refusal; состояние
    журнала не изменяется (append-only идемпотентность)."""
    ledger = outcome.delivery_ledger
    deliveries = ledger.deliveries()
    before = ledger.count()
    with pytest.raises(HistoricalContextIntegrationError) as exc:
        ledger.deliver(deliveries[0])
    _expect_integration_error(exc, "HANDOFF_DUPLICATE_REFUSED")
    assert ledger.count() == before
    assert ledger.deliveries() == deliveries


def test_f2_s13_stale_and_foreign_context_refused(source, data_dir):
    """F2-S13 (LEVEL C; Phase D сценарий 16; Phase G повторное
    использование старого контекста): перенос контекста предыдущего
    события и конверт с чужой identity — typed refusal (fail-closed)."""
    dataset = build_dataset(source, data_dir, rows=3)
    config = build_config(dataset)
    integration = VirtualIntegrationBuilder().build(config)
    report = HistoricalEventDriver(
        dataset=dataset, clock=SimulationClock(),
        runtime_sink=integration.sink,
        instrument_directory=integration.instrument_directory,
        execution_run_id=EXECUTION_RUN_ID).run()
    integrator = HistoricalContextProductionIntegrator(
        dataset=dataset, report=report, integration=integration)
    integration_report = integrator.provision_all()
    ledger = integrator.ledger
    deliveries = ledger.deliveries()
    # 1) перенос контекста ПРЕДЫДУЩЕГО события: конверт события seq=1,
    #    доставленный ПОСЛЕ события seq=2 (нестрого после последней
    #    принятой sequence инструмента) — HANDOFF_STALE_CONTEXT_REFUSED.
    older = next(delivery for delivery in deliveries
                 if delivery.instrument_id == INST_A and
                 delivery.bound_event_sequence == 1)
    with pytest.raises(HistoricalContextIntegrationError) as exc:
        ledger.deliver(older)
    _expect_integration_error(exc, "HANDOFF_DUPLICATE_REFUSED")
    # (тот же bound event — дубликат; для чистого stale-случая берём
    # конверт более старого события, не доставленного в ЭТОТ журнал:
    # второй интегратор поверх ТОГО ЖЕ отчёта строит идентичные
    # конверты — переносим старый конверт в ЧУЖОЙ журнал, где более
    # новое событие уже доставлено.)
    other_integrator = HistoricalContextProductionIntegrator(
        dataset=dataset, report=report, integration=integration)
    other_report = other_integrator.provision_all()
    other_ledger = other_integrator.ledger
    # чужой журнал: доставим ТОЛЬКО позднее событие инструмента A.
    late = next(delivery for delivery in other_ledger.deliveries()
                if delivery.instrument_id == INST_A and
                delivery.bound_event_sequence == 3)
    fresh_ledger = HistoricalContextDeliveryLedger()
    fresh_ledger.deliver(late)
    with pytest.raises(HistoricalContextIntegrationError) as exc:
        fresh_ledger.deliver(older)
    _expect_integration_error(exc, "HANDOFF_STALE_CONTEXT_REFUSED")
    # 2) конверт с ЧУЖОЙ identity (поле не совпадает с контекстом) —
    #    typed refusal соответствующего identity-кода.
    foreign = dataclasses.replace(older, runtime_instance_id="rti_f2_zzz")
    with pytest.raises(HistoricalContextIntegrationError) as exc:
        fresh_ledger.deliver(foreign)
    _expect_integration_error(exc, "IDENTITY_MISMATCH_RUNTIME_INSTANCE")
    foreign_seq = dataclasses.replace(
        older, bound_event_sequence=older.bound_event_sequence + 100)
    with pytest.raises(HistoricalContextIntegrationError) as exc:
        fresh_ledger.deliver(foreign_seq)
    _expect_integration_error(exc, "IDENTITY_MISMATCH_BOUND_EVENT_SEQUENCE")
    # 3) состояние журналов не изменено отказами (append-only).
    assert fresh_ledger.count() == 1
    assert other_ledger.count() == other_report.handoff_count
    assert ledger.count() == integration_report.handoff_count


def test_f2_s14_envelope_integrity_tamper_refused(outcome):
    """F2-S14 (LEVEL C; Phase G повреждение provenance): подмена
    self-hash контекста в конверте (обход frozen через
    object.__setattr__ — обнаруживается пересчётом) и подмена статуса —
    typed refusal; подлинные конверты не затронуты."""
    ledger = outcome.delivery_ledger
    target = ledger.deliveries()[0]
    # tamper КОПИИ контекста (deepcopy; оригинал в журнале не трогается).
    tampered_context = copy.deepcopy(target.context)
    object.__setattr__(tampered_context, "historical_context_sha256",
                       "0" * 64)
    tampered = dataclasses.replace(
        target,
        historical_context_sha256="0" * 64,
        context=tampered_context)
    with pytest.raises(HistoricalContextIntegrationError) as exc:
        HistoricalContextDeliveryLedger().deliver(tampered)
    _expect_integration_error(exc, "CONTEXT_INTEGRITY_FAILED")
    # подмена статуса конверта (не совпадает с контекстом)
    bad_status = dataclasses.replace(target, context_status="COMPLETE"
                                     if target.context_status !=
                                     "COMPLETE" else "INSUFFICIENT_HISTORY")
    with pytest.raises(HistoricalContextIntegrationError) as exc:
        HistoricalContextDeliveryLedger().deliver(bad_status)
    _expect_integration_error(exc, "CONTEXT_STATUS_INVALID")


# =============================================================================
# LEVEL D — SAFETY (no lookahead / fail closed / no execution / side effects)
# =============================================================================


def test_f2_s15_execution_boundary_untouched(outcome):
    """F2-S15 (LEVEL D; Phase H): F2 не пересёк G02: EXECUTION_DISABLED
    неизменен; execution disabled в собранной конфигурации; НОЛЬ
    orders/fills в реальной статистике исполнения HE-4; разрешение
    создания ордеров — EXECUTION_NOT_PERMITTED."""
    # 1) модульная константа исторического контура не изменена.
    assert EXECUTION_DISABLED is True
    # 2) реальная статистика исполнения прогона (HE-4, публичный
    #    источник H7.5 snapshot): значимые нули.
    execution = outcome.historical_run_result.execution_statistics
    assert execution.execution_enabled is False
    assert execution.execution_disabled is True
    assert execution.order_creation_permission == "EXECUTION_NOT_PERMITTED"
    assert execution.orders_created == 0
    assert execution.fills_created == 0
    assert execution.fills_applied == 0
    assert execution.orders_cancelled == 0
    assert execution.pending_orders == 0
    # 3) journal исполнения не содержит ордеров/fills
    #    (by_record_kind — фактические kinds записей).
    for kind in ("order_created", "fill_created", "fill_applied"):
        assert execution.by_record_kind.get(kind, 0) == 0
    # 4) profitability: НОЛЬ virtual fills -> метрики ЯВНО UNAVAILABLE
    #    (никакой торговой активности не объявляется).
    profitability = outcome.historical_run_result.profitability_metrics
    assert profitability.realized_pnl.value is None


def test_f2_s16_pipeline_guards_report_dataset_minbars(
        dataset, integration, source, data_dir):
    """F2-S16 (LEVEL D): guards ДО provisioning: не-DELIVERED отчёт;
    отчёт чужого набора; порог вне контракта механизма."""
    # 1) реальный прогон 1 бара для построения валидного отчёта...
    one_bar_dataset = build_dataset(source, data_dir, rows=1)
    one_bar_integration = VirtualIntegrationBuilder().build(
        build_config(one_bar_dataset))
    driver = HistoricalEventDriver(
        dataset=one_bar_dataset, clock=SimulationClock(),
        runtime_sink=one_bar_integration.sink,
        instrument_directory=one_bar_integration.instrument_directory,
        execution_run_id=EXECUTION_RUN_ID)
    report = driver.run()
    assert report.status == "DELIVERED"
    # 2) не-DELIVERED отчёт (реальный DeliveryReport с честным статусом
    #    останова HE-2-A) — provisioning не выполняется.
    stopped = DeliveryReport(
        status="STOPPED_DELIVERY_ERROR",
        dataset_sha256=one_bar_dataset.manifest.dataset_sha256,
        bindings=report.bindings,
        execution_run_id=EXECUTION_RUN_ID, stream_epoch=1,
        source_label="historical_event_driver",
        ordering_rule=report.ordering_rule,
        prepared_event_count=report.prepared_event_count,
        delivered_count=0, first_event_time=None, last_event_time=None,
        clock_final_time=None, stop_error="injected stop (test)",
        rejected_event_id=None, rejected_reason_codes=(), events=())
    with pytest.raises(HistoricalContextIntegrationError) as exc:
        HistoricalContextProductionIntegrator(
            dataset=one_bar_dataset, report=stopped,
            integration=one_bar_integration)
    _expect_integration_error(exc, "PIPELINE_REPORT_NOT_DELIVERED",
                              detail_contains="STOPPED_DELIVERY_ERROR")
    # 3) отчёт ЧУЖОГО набора (sha другого dataset) — typed refusal.
    with pytest.raises(HistoricalContextIntegrationError) as exc:
        HistoricalContextProductionIntegrator(
            dataset=dataset, report=report, integration=integration)
    _expect_integration_error(exc, "PIPELINE_DATASET_MISMATCH",
                              detail_contains="dataset_sha256")
    # 4) порог вне контракта механизма Stage D (0/bool/str) — typed
    #    refusal; None и int>=1 принимаются (механизм, не значение).
    for invalid in (0, True, -2, "3"):
        with pytest.raises(HistoricalContextIntegrationError) as exc:
            HistoricalContextProductionIntegrator(
                dataset=one_bar_dataset, report=report,
                integration=one_bar_integration,
                min_bars_required=invalid)
        _expect_integration_error(exc, "MIN_BARS_INVALID")


def test_f2_s17_provider_exception_fail_closed_no_partial_delivery(
        dataset, integration):
    """F2-S17 (LEVEL D; Phase G provider exception / malformed dataset):
    отказ чтения dataset (MOCK-ONLY adversarial dataset поверх РЕАЛЬНОГО
    отчёта и Stage D) -> provider INVALID (разрушенное доказательство
    приёмки: DATASET_READ_FAILED) -> typed refusal с вербатимом причины
    Stage D и тела отказа; НОЛЬ доставок (никакой частичной поставки)."""
    report = HistoricalEventDriver(
        dataset=dataset, clock=SimulationClock(),
        runtime_sink=integration.sink,
        instrument_directory=integration.instrument_directory,
        execution_run_id=EXECUTION_RUN_ID).run()
    assert report.status == "DELIVERED"

    class _ExplodingDataset:
        """MOCK-ONLY: dataset-объект, у которого bars() отказывает
        (инъекция отказа чтения; контракт объекта — форма HE-1)."""

        def __init__(self, inner) -> None:
            self.manifest = inner.manifest

        def bars(self, figi):
            raise RuntimeError("injected dataset read failure (MOCK-ONLY)")

    integrator = HistoricalContextProductionIntegrator(
        dataset=_ExplodingDataset(dataset), report=report,
        integration=integration)
    with pytest.raises(HistoricalContextIntegrationError) as exc:
        integrator.provision_all()
    _expect_integration_error(exc, "CONTEXT_NOT_PROVISIONED",
                              detail_contains="injected dataset read failure")
    # fail-closed: ни одной доставки; evidence отказа приложена.
    assert integrator.ledger.count() == 0
    error = exc.value
    assert error.evidence is not None
    assert error.evidence.delivery_status == "HANDOFF_REFUSED"
    assert error.evidence.provider_status == "INVALID"
    assert "DATASET_READ_FAILED" in error.evidence.wiring_reason


def test_f2_s18_mid_stream_poison_stops_without_false_success(
        dataset, integration):
    """F2-S18 (LEVEL D; Phase G partial provisioning): источник,
    отказывающий на середине прогона provisioning (MOCK-ONLY), — typed отказ;
    batch handoff не вызывается, ledger остаётся ПУСТЫМ; evidence отказа
    приложена. Частичная публикация запрещена."""
    report = HistoricalEventDriver(
        dataset=dataset, clock=SimulationClock(),
        runtime_sink=integration.sink,
        instrument_directory=integration.instrument_directory,
        execution_run_id=EXECUTION_RUN_ID).run()
    assert report.status == "DELIVERED"

    class _PoisonAfterN:
        """MOCK-ONLY: dataset, успешно отдающий bars() первые N раз,
        затем отказывающий (инъекция отказа на середине)."""

        def __init__(self, inner, succeed_calls: int) -> None:
            self.manifest = inner.manifest
            self._inner = inner
            self._left = succeed_calls

        def bars(self, figi):
            if self._left <= 0:
                raise RuntimeError("injected mid-stream poison (MOCK-ONLY)")
            self._left -= 1
            return self._inner.bars(figi)

    # Каждое provisioning делает 2 чтения; каждое чтение вызывает
    # bars() по каждому инструменту (2). Падение на 7-м вызове —
    # в момент provisioning ВТОРОГО события (проверяем детерминизм
    # места отказа расчётом, а не ожиданием).
    integrator = HistoricalContextProductionIntegrator(
        dataset=_PoisonAfterN(dataset, succeed_calls=6), report=report,
        integration=integration)
    with pytest.raises(HistoricalContextIntegrationError) as exc:
        integrator.provision_all()
    _expect_integration_error(exc, "CONTEXT_NOT_PROVISIONED",
                              detail_contains="injected mid-stream poison")
    # Provisioning второго события отказал ДО batch handoff:
    # опубликованных доставок нет вообще.
    assert integrator.ledger.count() == 0
    assert integrator.ledger.deliveries() == ()
    error = exc.value
    assert error.evidence is not None
    assert error.evidence.event_id == report.events[1].event_id
    assert error.evidence.delivery_status == "HANDOFF_REFUSED"


def test_f2_s19_consumer_exception_and_typed_refusal_passthrough(
        dataset, integration):
    """F2-S19 (LEVEL D; Phase G consumer exception): неожиданный отказ
    consumer-канала -> HANDOFF_DELIVERY_FAILED (не маскируется);
    typed отказы consumer'а проходят БЕЗ перемаппинга."""
    report = HistoricalEventDriver(
        dataset=dataset, clock=SimulationClock(),
        runtime_sink=integration.sink,
        instrument_directory=integration.instrument_directory,
        execution_run_id=EXECUTION_RUN_ID).run()
    assert report.status == "DELIVERED"

    class _ExplodingLedger(HistoricalContextDeliveryLedger):
        """MOCK-ONLY: consumer, падающий на первой же доставке."""

        def deliver_many(self, deliveries):
            raise RuntimeError("injected consumer failure (MOCK-ONLY)")

    integrator = HistoricalContextProductionIntegrator(
        dataset=dataset, report=report, integration=integration,
        ledger=_ExplodingLedger())
    with pytest.raises(HistoricalContextIntegrationError) as exc:
        integrator.provision_all()
    _expect_integration_error(exc, "HANDOFF_DELIVERY_FAILED",
                              detail_contains="injected consumer failure")
    assert integrator.ledger.count() == 0

    # typed refusal consumer'а — verbatim (без перемаппинга).
    class _RefusingLedger(HistoricalContextDeliveryLedger):
        """MOCK-ONLY: consumer с typed отказом дубликата."""

        def deliver_many(self, deliveries):
            raise HistoricalContextIntegrationError(
                "HANDOFF_DUPLICATE_REFUSED", "injected duplicate refusal")

    integrator2 = HistoricalContextProductionIntegrator(
        dataset=dataset, report=report, integration=integration,
        ledger=_RefusingLedger())
    with pytest.raises(HistoricalContextIntegrationError) as exc:
        integrator2.provision_all()
    _expect_integration_error(exc, "HANDOFF_DUPLICATE_REFUSED")
    assert integrator2.ledger.count() == 0


def test_f2_s20_witness_failures_typed(dataset, integration):
    """F2-S20 (LEVEL D; Phase G corrupted identity): witness-отказы:
    экземпляр не найден / более одного / decision-запись отсутствует /
    rid аудита не совпадает — typed refusal (fail-closed)."""
    report = HistoricalEventDriver(
        dataset=dataset, clock=SimulationClock(),
        runtime_sink=integration.sink,
        instrument_directory=integration.instrument_directory,
        execution_run_id=EXECUTION_RUN_ID).run()
    assert report.status == "DELIVERED"
    first = report.events[0]

    # 1) экземпляр не найден: убираем экземпляр инструмента A.
    rid_a = next(rid for rid, instance in integration.instances.items()
                 if instance.instrument_id == INST_A)
    saved_instance = integration.instances.pop(rid_a)
    integrator = HistoricalContextProductionIntegrator(
        dataset=dataset, report=report, integration=integration)
    with pytest.raises(HistoricalContextIntegrationError) as exc:
        integrator.provision_all()
    _expect_integration_error(exc, "INSTANCE_UNRESOLVED",
                              detail_contains=INST_A)
    integration.instances[rid_a] = saved_instance

    # 2) более одного экземпляра ключа: дублируем экземпляр A под
    #    другим rid (адверсариальная мутация fixture-объекта теста).
    integration.instances[rid_a + "_shadow"] = saved_instance
    integrator2 = HistoricalContextProductionIntegrator(
        dataset=dataset, report=report, integration=integration)
    with pytest.raises(HistoricalContextIntegrationError) as exc:
        integrator2.provision_all()
    _expect_integration_error(exc, "INSTANCE_UNRESOLVED")
    del integration.instances[rid_a + "_shadow"]

    # 3) decision-запись события отсутствует (reader-view без одной
    #    decision-записи; MOCK-ONLY view поверх реального журнала).
    class _FilteredJournal:
        def __init__(self, inner, drop_event_id) -> None:
            self._inner = inner
            self._drop = drop_event_id

        def all_records(self):
            return tuple(record for record in
                         self._inner.all_records()
                         if not (record.get("kind") == "decision" and
                                 record.get("payload", {}).get(
                                     "event_id") == self._drop))

    class _ReaderView:
        def __init__(self, inner, drop_event_id) -> None:
            self.journal = _FilteredJournal(inner.journal, drop_event_id)

    saved_reader = integration.reader
    integration.reader = _ReaderView(saved_reader, first.event_id)
    integrator3 = HistoricalContextProductionIntegrator(
        dataset=dataset, report=report, integration=integration)
    with pytest.raises(HistoricalContextIntegrationError) as exc:
        integrator3.provision_all()
    _expect_integration_error(exc, "RUNTIME_WITNESS_MISMATCH",
                              detail_contains=first.event_id)
    integration.reader = saved_reader

    # 4) rid аудита не совпадает с разрешённым экземпляром (payload с
    #    чужим runtime_instance_id; MOCK-ONLY view).
    class _WrongRidJournal:
        def __init__(self, inner, target_event_id) -> None:
            self._inner = inner
            self._target = target_event_id

        def all_records(self):
            patched = []
            for record in self._inner.all_records():
                if record.get("kind") == "decision" and \
                        record.get("payload", {}).get("event_id") == \
                        self._target:
                    payload = dict(record["payload"])
                    payload["runtime_instance_id"] = "rti_f2_ghost"
                    record = dict(record)
                    record["payload"] = payload
                patched.append(record)
            return tuple(patched)

    class _WrongRidReader:
        def __init__(self, inner, target_event_id) -> None:
            self.journal = _WrongRidJournal(inner.journal, target_event_id)

    integration.reader = _WrongRidReader(saved_reader, first.event_id)
    integrator4 = HistoricalContextProductionIntegrator(
        dataset=dataset, report=report, integration=integration)
    with pytest.raises(HistoricalContextIntegrationError) as exc:
        integrator4.provision_all()
    _expect_integration_error(exc, "RUNTIME_WITNESS_MISMATCH",
                              detail_contains="rti_f2_ghost")
    integration.reader = saved_reader


def test_f2_s21_stage_d_typed_refusal_mapping(dataset, integration):
    """F2-S21 (LEVEL D; Phase G missing event / execution run mismatch):
    typed отказы Stage D проходят в F2 КАК ЕСТЬ (вербатим reason в
    деталях CONTEXT_NOT_PROVISIONED); контекст не строится."""
    report = HistoricalEventDriver(
        dataset=dataset, clock=SimulationClock(),
        runtime_sink=integration.sink,
        instrument_directory=integration.instrument_directory,
        execution_run_id=EXECUTION_RUN_ID).run()
    assert report.status == "DELIVERED"
    integrator = HistoricalContextProductionIntegrator(
        dataset=dataset, report=report, integration=integration)

    class _ReportView:
        """MOCK-ONLY: view отчёта с ПОДМЕНЁННЫМ event_id первой записи
        при консистентных счётчиках/записях (инъекция 'event not found'
        для Stage D: запрошенный bound event отсутствует в отчёте)."""

        def __init__(self, inner, ghost_event_id) -> None:
            self._inner = inner
            self._ghost = ghost_event_id

        @property
        def events(self):
            first = self._inner.events[0]
            replaced = dataclasses.replace(first, event_id=self._ghost)
            return (replaced,) + tuple(self._inner.events[1:])

        def __getattr__(self, name):
            return getattr(self._inner, name)

    ghost_view = _ReportView(report, "evt_ghost_not_in_report")
    integrator._wiring = HistoricalContextWiring(dataset, ghost_view)
    with pytest.raises(HistoricalContextIntegrationError) as exc:
        integrator.provision_all()
    _expect_integration_error(exc, "CONTEXT_NOT_PROVISIONED",
                              detail_contains=WIRING_BOUND_EVENT_NOT_FOUND)
    assert integrator.ledger.count() == 0

    # run mismatch: view с ЧУЖИМ execution_run_id.
    class _ForeignRunView(_ReportView):
        @property
        def execution_run_id(self):
            return "run_f2_foreign"

    integrator2 = HistoricalContextProductionIntegrator(
        dataset=dataset, report=report, integration=integration)
    integrator2._wiring = HistoricalContextWiring(
        dataset, _ForeignRunView(report, "evt_ghost_not_in_report"))
    with pytest.raises(HistoricalContextIntegrationError) as exc:
        integrator2.provision_all()
    _expect_integration_error(exc, "CONTEXT_NOT_PROVISIONED",
                              detail_contains=WIRING_RUN_IDENTITY_MISMATCH)
    assert integrator2.ledger.count() == 0


def test_f2_s22_integration_report_tamper_detection(outcome):
    """F2-S22 (LEVEL D; Phase G сбой audit recording / tamper):
    подмена любого поля сводного отчёта обнаруживается пересчётом
    self-hash (tamper detection ATD-9)."""
    import dataclasses
    report = outcome.context_integration_report
    assert report.report_sha256 == \
        recomputed_integration_report_sha256(report)
    tampered = dataclasses.replace(report)
    object.__setattr__(tampered, "provisioned_count",
                       report.provisioned_count + 1)
    assert recomputed_integration_report_sha256(tampered) != \
        report.report_sha256
    tampered2 = dataclasses.replace(report)
    object.__setattr__(tampered2, "ledger_digest", "0" * 64)
    assert recomputed_integration_report_sha256(tampered2) != \
        report.report_sha256


def test_f2_s23_empty_dataset_refused_at_production_data_source(
        source, data_dir):
    """F2-S23 (LEVEL B; Phase G empty dataset): пустой набор отклоняется
    РАННИМ production гейтом — HistoricalDataSource (HE-1, typed
    reason 'empty_dataset'); F2 не добавляет обходного пути и не
    роняет защиту ниже по потоку (HE-2 имеет второй слой
    total_bar_count < 1 — недостижим через публичные API, т.к. HE-1
    не возвращает пустой набор; слои защиты задокументированы)."""
    from historical_engine.data_source import DataSourceRecordError
    from runtime_orchestration.instrument_directory import InstrumentDirectory
    directory = InstrumentDirectory()
    directory.bind(figi=FIGI_A, ticker=TICKER_A, instrument_id=INST_A)
    specs = [make_spec(data_dir, figi=FIGI_A, ticker=TICKER_A,
                       filename="e.csv")]
    write_csv(data_dir / "e.csv", rows=[])
    with pytest.raises(DataSourceRecordError) as exc:
        source.load(specs)
    # typed reason закрытого словаря HE-1 (fail-closed; I-13).
    assert exc.value.reason_code == "empty_dataset"
    assert "пустой набор для инструмента" in str(exc.value)


# =============================================================================
# LEVEL E — REPLAY (determinism; repeated runs; stable provenance)
# =============================================================================


def test_f2_s24_replay_two_independent_runs_bit_identical(source,
                                                          data_dir):
    """F2-S24 (LEVEL E; Phase F): два НЕЗАВИСИМЫХ полных прогона на
    одинаковых данных/конфигурации: порядок событий, все хеши
    контекстов, сводный отчёт (canonical_json) и digest журнала —
    бит-в-бит идентичны. Wall-clock/случайности в provisioning нет
    (закреплено AST-тестом F2-S26)."""
    def one_run():
        dataset = build_dataset(source, data_dir, rows=6)
        outcome = HistoricalContextProductionPipeline(
            build_config(dataset)).run()
        return outcome

    first, second = one_run(), one_run()
    # 1) порядок и identity событий идентичны.
    events1 = [(r.event_id, r.sequence_number, r.instrument_id,
                r.event_time) for r in first.delivery_report.events]
    events2 = [(r.event_id, r.sequence_number, r.instrument_id,
                r.event_time) for r in second.delivery_report.events]
    assert events1 == events2
    # 2) хеши контекстов (содержимое окон) идентичны.
    hashes1 = [d.context.historical_context_sha256
               for d in first.delivery_ledger.deliveries()]
    hashes2 = [d.context.historical_context_sha256
               for d in second.delivery_ledger.deliveries()]
    assert hashes1 == hashes2
    # 3) сводный отчёт бит-в-бит (включая evidence и ledger digest).
    assert first.context_integration_report.canonical_json() == \
        second.context_integration_report.canonical_json()
    # 4) production результаты идентичны (путь не изменён).
    assert first.historical_run_result.canonical_json() == \
        second.historical_run_result.canonical_json()


def test_f2_s25_reprovisioning_same_bound_event_identical(source,
                                                          data_dir):
    """F2-S25 (LEVEL E; Phase D сценарий 17 на компонентном уровне):
    повторный provisioning ТОГО ЖЕ bound event НОВЫМ интегратором на
    ТОЙ ЖЕ паре (dataset, report) — идентичный конверт и хеш; никакого
    кэша и неконтролируемого состояния (провайдер Stage D stateless)."""
    dataset = build_dataset(source, data_dir, rows=4)
    integration = VirtualIntegrationBuilder().build(build_config(dataset))
    report = HistoricalEventDriver(
        dataset=dataset, clock=SimulationClock(),
        runtime_sink=integration.sink,
        instrument_directory=integration.instrument_directory,
        execution_run_id=EXECUTION_RUN_ID).run()
    first = HistoricalContextProductionIntegrator(
        dataset=dataset, report=report, integration=integration)
    first_report = first.provision_all()
    second = HistoricalContextProductionIntegrator(
        dataset=dataset, report=report, integration=integration)
    second_report = second.provision_all()
    # 1) все хеши контекстов идентичны.
    assert [row.historical_context_sha256
            for row in first_report.evidence] == \
        [row.historical_context_sha256 for row in second_report.evidence]
    # 2) сводный отчёт идентичен (evidence verbatim).
    assert first_report.canonical_json() == \
        second_report.canonical_json()
    # 3) повторный provision_all ТОГО ЖЕ экземпляра — typed refusal
    #    (один проход на прогон; replay — новый интегратор).
    with pytest.raises(HistoricalContextIntegrationError) as exc:
        first.provision_all()
    _expect_integration_error(exc, "PROVISIONING_DUPLICATE")


_BANNED_MODULE_TOPS = (
    "socket", "ssl", "requests", "ftplib", "telnetlib", "smtplib",
    "websocket", "ccxt", "aiohttp", "http", "urllib", "tinkoff",
    "tinkoff_client", "t_tech", "grpc", "random", "secrets", "uuid",
    "datetime", "time", "os", "subprocess", "environment",
)
_F2_MODULE_ALLOWED_ROOTS = (
    "historical_engine", "exit_contracts", "exit_glue", "validators",
)


def test_f2_s26_module_import_allowlist_and_no_wallclock():
    """F2-S26 (LEVEL E/D; AST): модуль интеграции — только разрешённые
    корни + stdlib-минимум; НЕТ сетевых/брокерских модулей, НЕТ
    wall-clock (time/datetime), случайности, окружения; детерминизм
    provisioning по построению. Причина включения random/secrets/uuid/
    datetime/time/os/subprocess в banned: provisioning обязан быть
    чистой функцией данных."""
    module_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "context_integration.py")
    with open(module_path, "r", encoding="utf-8") as handle:
        source_text = handle.read()
    tree = ast.parse(source_text)
    imported = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.append(node.module)
    top_modules = {name.split(".")[0] for name in imported}
    # 1) ничего запрещённого (сеть/брокер/wall-clock/случайность/env).
    leaked = top_modules & set(_BANNED_MODULE_TOPS)
    assert not leaked, f"запрещённые импорты в F2-модуле: {sorted(leaked)}"
    # 2) только разрешённые корни + stdlib dataclasses/typing.
    unexpected = top_modules - set(_F2_MODULE_ALLOWED_ROOTS) - {
        "dataclasses", "typing", "__future__"}
    assert not unexpected, (
        f"импорты вне allowlist F2-модуля: {sorted(unexpected)}")
    # 3) закрытый словарь причин не пуст и не имеет дубликатов.
    assert len(CONTEXT_INTEGRATION_REASON_CODES) >= 20
    assert len(set(CONTEXT_INTEGRATION_REASON_CODES)) == \
        len(CONTEXT_INTEGRATION_REASON_CODES)



def test_f2_s27_ledger_batch_validation_is_atomic(source, data_dir):
    """F2-S27 (LEVEL D; atomic ledger contract): если второй элемент batch
    является дублем или повреждённым envelope, первый элемент НЕ должен
    появиться в опубликованном ledger. Проверяется реальный ledger и
    реальные контексты, полученные штатным provisioning."""
    import dataclasses

    dataset = build_dataset(source, data_dir, rows=4)
    integration = VirtualIntegrationBuilder().build(build_config(dataset))
    report = HistoricalEventDriver(
        dataset=dataset, clock=SimulationClock(),
        runtime_sink=integration.sink,
        instrument_directory=integration.instrument_directory,
        execution_run_id=EXECUTION_RUN_ID).run()
    integrator = HistoricalContextProductionIntegrator(
        dataset=dataset, report=report, integration=integration)
    integrator.provision_all()
    deliveries = integrator.ledger.deliveries()
    assert len(deliveries) >= 2

    duplicate_ledger = HistoricalContextDeliveryLedger()
    with pytest.raises(HistoricalContextIntegrationError) as duplicate_exc:
        duplicate_ledger.deliver_many((deliveries[0], deliveries[0]))
    _expect_integration_error(duplicate_exc, "HANDOFF_DUPLICATE_REFUSED")
    assert duplicate_ledger.count() == 0
    assert duplicate_ledger.deliveries() == ()

    invalid_ledger = HistoricalContextDeliveryLedger()
    invalid_delivery = dataclasses.replace(
        deliveries[1], bound_event_id="evt_f2_tampered_batch")
    with pytest.raises(HistoricalContextIntegrationError) as invalid_exc:
        invalid_ledger.deliver_many((deliveries[0], invalid_delivery))
    _expect_integration_error(invalid_exc, "IDENTITY_MISMATCH_BOUND_EVENT_ID")
    assert invalid_ledger.count() == 0
    assert invalid_ledger.deliveries() == ()
