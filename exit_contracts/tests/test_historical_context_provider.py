# exit_contracts/tests/test_historical_context_provider.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE D.
# Матрица HC-P-1…HC-P-8 (спецификация §18.4) + adversarial-матрица
# ТЗ Stage D §10 + AST-границы импорта (§11). [NEW-UNIT]
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.
#
# УРОВЕНЬ ТЕСТОВ: ВСЕ тесты этого файла [NEW-UNIT] — замороженные
# fixture-источники (duck-typed BarWindowSource), РЕАЛЬНАЯ фабрика TC-2.
# Интеграционные доказательства с настоящими объектами HE-1/HE-2 —
# exit_glue/tests/test_historical_context_wiring.py [INTEGRATION];
# никакой fixture не выдаётся за production-интеграцию (§18.8).
#
# КЛЮЧЕВЫЕ ИНВАРИАНТЫ: окно только из ПРИНЯТЫХ BAR_CLOSED (I-1/§9.1);
# строго предшествующие события (I-2, `<`); sequence_number — порядок
# СОБСТВЕННОГО BAR_CLOSED события, НЕ счётчик баров (I-4); дубликат не
# считается дважды (I-6); отсутствие данных никогда не ноль (I-13);
# никаких broker/network (I-17); никаких порогов до OD-4 (ТЗ §8).
#
# AST-границы (ТЗ §11): провайдер импортирует ТОЛЬКО stdlib +
# exit_contracts.historical_context (TC-2). Запрещены: decision_engine,
# decision_stream, signal_interpretation, risk_gate, virtual_position,
# virtual_execution, execution_audit_glue, runtime_orchestration,
# historical_engine, strategy_runtime, exit_glue, candidate/*,
# broker/network-namespace — и ЛЮБОЙ другой корень вне allowlist
# (allowlist-подход + defense in depth). Рантайм-пруф направления —
# в чистом интерпретаторе (subprocess).

from __future__ import annotations

import ast
import copy
import os
import subprocess
import sys

import pytest

from exit_contracts.errors import (
    ErrorCategory,
    HistoricalContextInsufficientError,
    HistoricalContextInvalidError,
    HistoricalContextLookaheadError,
)
from exit_contracts.historical_context import (
    ClosedBarRecord,
    HistoricalContext,
    HistoricalContextFactory,
    HistoricalContextStatus,
    recomputed_historical_context_sha256,
)
from exit_contracts.providers.historical_context_provider import (
    EVENT_TYPE_BAR_CLOSED,
    RECORD_FIELDS,
    REASON_BAR_RECORD_INVALID,
    REASON_FACTORY_REFUSED,
    REASON_INVALID_FIELD_PREFIX,
    REASON_MISSING_FIELD_PREFIX,
    REASON_RECORD_DUPLICATE,
    REASON_RECORD_IDENTITY_MISMATCH,
    REASON_RECORD_NOT_BAR_CLOSED,
    REASON_RECORD_ORDER_VIOLATION,
    REASON_SOURCE_PROVENANCE_INVALID,
    REASON_SOURCE_RECORDS_INVALID,
    REASON_SOURCE_UNAVAILABLE,
    BarWindowSource,
    HistoricalContextProvider,
    HistoricalContextResult,
    HistoricalProviderStatus,
    HistoricalWindowRequest,
    SOURCE_PROVENANCE_INVALID,
    SOURCE_RECORDS_INVALID,
    SOURCE_UNAVAILABLE,
    SourceReadError,
)

# --- константы фикстур (не торговые параметры) --------------------------------

RID = "rti_stage_d_unit_a"
RUN = "run-stage-d-unit-1"
INSTRUMENT = "sber"
EPOCH = 1
TIME_BASE = "2025-06-02T10:00:00Z"


def _hex32(seed: str) -> str:
    import hashlib
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:32]


def _event_time(seq: int) -> str:
    """Детерминированная монотонная метка для sequence_number (фикстура;
    метка — время СОБСТВЕННОГО BAR_CLOSED события бара)."""
    import datetime as _dt
    base = _dt.datetime(2025, 6, 2, 10, 0, 0,
                        tzinfo=_dt.timezone.utc)
    moment = base + _dt.timedelta(minutes=seq)
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def _record(seq: int, *, instrument: str = INSTRUMENT, epoch: int = EPOCH,
            event_type: str = EVENT_TYPE_BAR_CLOSED,
            event_id: str | None = None, event_time: str | None = None,
            open_: float = 100.0, high: float = 101.0, low: float = 99.0,
            close: float = 100.5, volume: float = 1000.0) -> dict:
    """Запись принятого BAR_CLOSED события (форма контракта
    RECORD_FIELDS; duck-typed — провайдер не импортирует
    historical_engine)."""
    return {
        "event_id": event_id or f"bar_closed-{seq:06d}-{_hex32(instrument)}",
        "event_type": event_type,
        "instrument_id": instrument,
        "event_time": event_time or _event_time(seq),
        "sequence_number": seq,
        "stream_epoch": epoch,
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
    }


class FakeWindowSource(BarWindowSource):
    """Fixture-источник: замороженный кортеж записей; каждое чтение
    отдаёт СВЕЖИЕ копии (форма реального адаптера delivery-отчёта);
    конфигурируемый отказ для adversarial-матрицы; счётчик чтений
    (no-cache-доказательство)."""

    def __init__(self, records=(), *, error: SourceReadError | None = None,
                 raise_unexpected: Exception | None = None):
        # записи хранятся как есть (adversarial-матрица подаёт и
        # не-Mapping элементы); копируются при выдаче только Mapping
        self._records = tuple(records)
        self._error = error
        self._unexpected = raise_unexpected
        self.read_calls = 0

    def read_accepted_records(self, *, instrument_id: str,
                              stream_epoch: int) -> tuple:
        self.read_calls += 1
        if self._unexpected is not None:
            raise self._unexpected
        if self._error is not None:
            raise self._error
        return tuple(
            dict(record) if isinstance(record, dict) else record
            for record in self._records)

    def append_record(self, record: dict) -> None:
        """Мутация источника ПОСЛЕ конструирования провайдера
        (no-cache-тест)."""
        self._records = self._records + (dict(record),)


def _request(bound: int = 5, *, min_bars: int | None = None,
             instrument: str = INSTRUMENT, epoch: int = EPOCH,
             run: str = RUN, rid: str = RID,
             bound_event_id: str | None = None) -> HistoricalWindowRequest:
    return HistoricalWindowRequest(
        runtime_instance_id=rid,
        execution_run_id=run,
        instrument_id=instrument,
        stream_epoch=epoch,
        bound_event_id=bound_event_id or f"bound-{bound:06d}",
        bound_event_sequence=bound,
        min_bars_required=min_bars,
    )


def _provider(records, *, bound: int = 5, min_bars: int | None = None,
              **request_kwargs) -> HistoricalContextProvider:
    return HistoricalContextProvider(
        FakeWindowSource(records),
        _request(bound=bound, min_bars=min_bars, **request_kwargs))


def _seqs(context: HistoricalContext) -> tuple:
    return tuple(bar.sequence_number for bar in context.bars)


# =============================================================================
# HC-P-1: окно принятых предшествующих закрытых баров
# =============================================================================

def test_prov_hc_window_from_dataset():
    """HC-P-1 [NEW-UNIT]: окно из принятого потока — строго предшествующие
    BAR_CLOSED записи, oldest -> newest, конверт фабрики TC-2."""
    records = [_record(seq) for seq in range(1, 9)]  # принятые 1..8
    provider = _provider(records, bound=5)
    result = provider.build_for_event()
    assert result.status is HistoricalProviderStatus.PROVISIONED
    assert result.reason is None
    context = result.context
    assert isinstance(context, HistoricalContext)
    assert _seqs(context) == (1, 2, 3, 4)  # строго < bound=5
    assert context.oldest_sequence == 1
    assert context.newest_sequence == 4
    assert context.status is HistoricalContextStatus.COMPLETE
    assert context.bars[-1] == context.bar(-1)
    # identity запроса перенесена в конверт без изменений
    request = _request(bound=5)
    assert context.runtime_instance_id == request.runtime_instance_id
    assert context.execution_run_id == request.execution_run_id
    assert context.instrument_id == request.instrument_id
    assert context.stream_epoch == request.stream_epoch
    assert context.bound_event.event_id == request.bound_event_id
    assert context.bound_event.sequence_number == request.bound_event_sequence
    # self-hash пересчитывается (tamper detection; ATD-9)
    assert recomputed_historical_context_sha256(context) == \
        context.historical_context_sha256


def test_prov_hc_window_records_mirror_source_fields():
    """HC-P-1 [NEW-UNIT]: значения полей конверта — точное зеркало
    принятых записей (только подтверждённые поля; никаких новых полей)."""
    records = [_record(1, open_=10.0, high=11.5, low=9.25, close=10.75,
                       volume=2500.0)]
    result = _provider(records, bound=2).build_for_event()
    bar = result.context.bar(-1)
    assert isinstance(bar, ClosedBarRecord)
    assert (bar.open, bar.high, bar.low, bar.close, bar.volume) == \
        (10.0, 11.5, 9.25, 10.75, 2500.0)
    assert bar.event_time == records[0]["event_time"]
    assert bar.sequence_number == 1


def test_prov_hc_empty_prior_window():
    """HC-P-1 [NEW-UNIT]: пустое предшествующее окно — легитимный
    COMPLETE-конверт с bars=() (без нулевых подстановок; oldest/newest
    — None, не ноль)."""
    records = [_record(seq) for seq in range(1, 4)]
    result = _provider(records, bound=1).build_for_event()
    assert result.status is HistoricalProviderStatus.PROVISIONED
    context = result.context
    assert context.bars == ()
    assert context.oldest_sequence is None
    assert context.newest_sequence is None
    assert context.status is HistoricalContextStatus.COMPLETE


# =============================================================================
# HC-P-2: eligibility только после подтверждённой приёмки
# =============================================================================

def test_prov_hc_eligibility_after_acceptance_only():
    """HC-P-2 [NEW-UNIT]: провайдер принимает поток ТОЛЬКО от источника
    принятых записей — контракт BarWindowSource не позволяет передать
    «сырые» бары; source-отказ разрушенного доказательства приёмки ->
    INVALID (никогда не окно)."""
    # источник, чьё доказательство приёмки разрушено (wiring-уровень:
    # report не DELIVERED / dataset_sha256 не совпал) — окно не строится
    source = FakeWindowSource([], error=SourceReadError(
        SOURCE_PROVENANCE_INVALID,
        "report status STOPPED_DELIVERY_ERROR != DELIVERED"))
    provider = HistoricalContextProvider(source, _request(bound=5))
    result = provider.build_for_event()
    assert result.status is HistoricalProviderStatus.INVALID
    assert result.reason is not None
    assert REASON_SOURCE_PROVENANCE_INVALID in result.reason
    assert result.context is None


def test_prov_hc_unavailable_source_is_missing_not_empty_window():
    """HC-P-2 [NEW-UNIT]: недоступный источник -> MISSING (никогда не
    «пустое окно» — пустое окно легитимно только при пустом ПРИНЯТОМ
    префиксе; I-13)."""
    source = FakeWindowSource([], error=SourceReadError(
        SOURCE_UNAVAILABLE, "принятый поток для identity отсутствует"))
    result = HistoricalContextProvider(
        source, _request(bound=5)).build_for_event()
    assert result.status is HistoricalProviderStatus.MISSING
    assert REASON_SOURCE_UNAVAILABLE in result.reason
    assert result.context is None


def test_prov_hc_non_bar_closed_record_refused():
    """HC-P-2 [NEW-UNIT]: не-BAR_CLOSED запись в принятом потоке —
    typed refusal (не-барные события не дают баров; §9.2(2))."""
    records = [_record(1), _record(2, event_type="MARKET_DATA_UPDATE"),
               _record(3)]
    result = _provider(records, bound=5).build_for_event()
    assert result.status is HistoricalProviderStatus.INVALID
    assert REASON_RECORD_NOT_BAR_CLOSED in result.reason


# =============================================================================
# HC-P-3: строгий порядок — typed refusal, никакой тихой сортировки
# =============================================================================

def test_prov_hc_ordering_strict():
    """HC-P-3 [NEW-UNIT]: нарушение порядка доставки (последовательность
    не строго возрастает) — typed refusal; тихая пересортировка
    запрещена (ТЗ §7(8))."""
    records = [_record(3), _record(1), _record(2)]  # подан не по порядку
    result = _provider(records, bound=9).build_for_event()
    assert result.status is HistoricalProviderStatus.INVALID
    assert REASON_RECORD_ORDER_VIOLATION in result.reason
    assert result.context is None


def test_prov_hc_ordering_strict_equal_sequence_collision():
    """HC-P-3 [NEW-UNIT]: коллизия sequence_number (тот же порядок
    события повторно, разные event_id) — typed refusal (I-6)."""
    records = [_record(2), _record(2, event_id="bar_closed-other-id")]
    result = _provider(records, bound=9).build_for_event()
    assert result.status is HistoricalProviderStatus.INVALID
    assert REASON_RECORD_DUPLICATE in result.reason


def test_prov_hc_duplicate_event_id_refused():
    """HC-P-3 [NEW-UNIT]: дубликат event_id (тот же event повторно) —
    typed refusal (I-6: дубликат BAR_CLOSED не считается дважды)."""
    duplicate = _record(1)
    records = [duplicate, dict(duplicate, sequence_number=2)]
    result = _provider(records, bound=9).build_for_event()
    assert result.status is HistoricalProviderStatus.INVALID
    assert REASON_RECORD_DUPLICATE in result.reason
    assert result.context is None


def test_prov_hc_duplicate_never_counted_twice_in_window():
    """HC-P-3 [NEW-UNIT]: корректный поток без дубликатов даёт РОВНО
    по одному бару на принятое событие (размер окна == число
    предшествующих принятых событий)."""
    records = [_record(seq) for seq in range(1, 7)]
    result = _provider(records, bound=6).build_for_event()
    assert _seqs(result.context) == (1, 2, 3, 4, 5)
    assert len(set(_seqs(result.context))) == 5


# =============================================================================
# HC-P-4: min_bars_required=None — обязательный безопасный режим до OD-4
# =============================================================================

def test_prov_hc_min_bars_none_until_od4():
    """HC-P-4 [NEW-UNIT]: None-порог — COMPLETE при ЛЮБОЙ длине окна
    (0, 1, 5 баров); провайдер не вводит собственного минимума."""
    for count in (0, 1, 5):
        records = [_record(seq) for seq in range(1, count + 1)]
        result = _provider(records, bound=100, min_bars=None)
        outcome = result.build_for_event()
        assert outcome.status is HistoricalProviderStatus.PROVISIONED
        assert outcome.context.status is HistoricalContextStatus.COMPLETE


def test_prov_hc_min_bars_passed_through_unchanged():
    """HC-P-4 [NEW-UNIT]: заявленный минимум проходит в фабрику TC-2 БЕЗ
    изменений (никакой собственной интерпретации порога)."""
    records = [_record(seq) for seq in range(1, 6)]
    result = _provider(records, bound=100, min_bars=5).build_for_event()
    assert result.context.status is HistoricalContextStatus.COMPLETE
    assert len(result.context.bars) == 5


def test_prov_hc_min_bars_zero_and_negative_refused():
    """HC-P-4 [NEW-UNIT]: вырожденный порог 0/отрицательный —
    структурный отказ запроса (fail-closed; неоднозначная подмена
    «порога не заявлен» запрещена)."""
    with pytest.raises(ValueError):
        _request(min_bars=0)
    with pytest.raises(ValueError):
        _request(min_bars=-3)


def test_prov_hc_min_bars_wrong_types_refused():
    """HC-P-4 [NEW-UNIT]: bool/float/строка в min_bars_required —
    структурный отказ запроса (никакой коэрции)."""
    for bad in (True, False, 3.0, "5", [3]):
        with pytest.raises(ValueError):
            _request(min_bars=bad)


# =============================================================================
# HC-P-5: typed insufficient history
# =============================================================================

def test_prov_hc_insufficient_history_typed():
    """HC-P-5 [NEW-UNIT]: окно меньше заявленного минимума ->
    INSUFFICIENT_HISTORY (typed статус конверта; никакой «тихо
    усечённой» подмены COMPLETE; порог — OD-4)."""
    records = [_record(seq) for seq in range(1, 3)]  # 2 бара
    result = _provider(records, bound=100, min_bars=3).build_for_event()
    assert result.status is HistoricalProviderStatus.PROVISIONED
    context = result.context
    assert context.status is HistoricalContextStatus.INSUFFICIENT_HISTORY
    assert _seqs(context) == (1, 2)  # окно НЕ усечено и НЕ дополнено
    # require_complete — DATA_INSUFFICIENT-носитель (E-47; не сигнал)
    with pytest.raises(HistoricalContextInsufficientError) as exc_info:
        context.require_complete()
    assert exc_info.value.CATEGORY is ErrorCategory.DATA_INSUFFICIENT


def test_prov_hc_insufficient_empty_window_with_threshold():
    """HC-P-5 [NEW-UNIT]: пустое предшествующее окно при заявленном
    минимуме — INSUFFICIENT_HISTORY (0 баров не «улыбается» порогу)."""
    records = [_record(seq) for seq in range(1, 4)]
    result = _provider(records, bound=1, min_bars=2).build_for_event()
    assert result.status is HistoricalProviderStatus.PROVISIONED
    context = result.context
    assert context.bars == ()
    assert context.status is HistoricalContextStatus.INSUFFICIENT_HISTORY


def test_prov_hc_insufficient_never_becomes_signal():
    """HC-P-5 [NEW-UNIT]: INSUFFICIENT_HISTORY — не сигнал: категория
    DATA_INSUFFICIENT, статус не COMPLETE, никаких торговых вычислений
    в провайдере (окно передаётся как есть)."""
    records = [_record(seq) for seq in range(1, 2)]
    result = _provider(records, bound=100, min_bars=10).build_for_event()
    context = result.context
    assert context.status is not HistoricalContextStatus.COMPLETE
    with pytest.raises(HistoricalContextInsufficientError):
        context.require_complete()


# =============================================================================
# HC-P-6: текущее событие никогда не входит в окно
# =============================================================================

def test_prov_hc_no_current_event_duplication():
    """HC-P-6 [NEW-UNIT]: запись с sequence_number == bound_event.
    sequence_number (текущее событие) ИСКЛЮЧЕНА из окна — даже если
    она присутствует в принятом потоке."""
    records = [_record(seq) for seq in range(1, 9)]  # принятые 1..8
    result = _provider(records, bound=5).build_for_event()
    assert _seqs(result.context) == (1, 2, 3, 4)
    assert 5 not in _seqs(result.context)


def test_prov_hc_future_records_never_included():
    """HC-P-6 [NEW-UNIT]: будущие принятые события (sequence >
    bound_event.sequence_number) никогда не входят в окно."""
    records = [_record(seq) for seq in range(1, 12)]
    result = _provider(records, bound=3).build_for_event()
    assert _seqs(result.context) == (1, 2)
    assert max(_seqs(result.context)) < 3


def test_prov_hc_no_lookahead_invariant():
    """HC-P-8 [NEW-UNIT]: no-lookahead инвариант на всех слоях:
    (a) фильтр провайдера — строгое `<`; (b) фабрика TC-2 отклоняет
    lookahead typed'ом; (c) доступ bar(offset >= 0) — typed lookahead
    отказ конверта."""
    records = [_record(seq) for seq in range(1, 9)]
    result = _provider(records, bound=5).build_for_event()
    context = result.context
    for bar in context.bars:
        assert bar.sequence_number < context.bound_event.sequence_number
    with pytest.raises(HistoricalContextLookaheadError):
        context.bar(0)
    with pytest.raises(HistoricalContextLookaheadError):
        context.bar(1)
    # фабрика TC-2 — самостоятельный gate: lookahead-вход отклонён
    with pytest.raises(HistoricalContextLookaheadError):
        HistoricalContextFactory.build(
            [ClosedBarRecord(open=100.0, high=101.0, low=99.0,
                             close=100.5, volume=1.0, sequence_number=5,
                             event_time=_event_time(5))],
            bound_event_id="bound-000005",
            bound_event_sequence=5,
            runtime_instance_id=RID,
            execution_run_id=RUN,
            instrument_id=INSTRUMENT,
            stream_epoch=EPOCH,
            min_bars_required=None)


# =============================================================================
# HC-P-7: детерминированный replay / идентичный hash
# =============================================================================

def test_prov_hc_deterministic_replay():
    """HC-P-7 [NEW-UNIT]: одинаковый источник + одинаковый bound event +
    одинаковые identity/параметры -> идентичный конверт и идентичный
    historical_context_sha256 (E-12/E-49; replay-идентичность)."""
    records = [_record(seq) for seq in range(1, 9)]
    first = _provider(records, bound=5).build_for_event()
    second = _provider(list(records), bound=5).build_for_event()
    assert first.status is HistoricalProviderStatus.PROVISIONED
    assert second.status is HistoricalProviderStatus.PROVISIONED
    assert first.context.as_jsonable() == second.context.as_jsonable()
    assert first.context.historical_context_sha256 == \
        second.context.historical_context_sha256


def test_prov_hc_repeated_call_identical_output():
    """HC-P-7 [NEW-UNIT]: повторный вызов ТОГО ЖЕ провайдера на
    неизменном источнике — идентичный вывод (нет скрытого состояния)."""
    provider = _provider([_record(seq) for seq in range(1, 6)], bound=4)
    first = provider.build_for_event()
    second = provider.build_for_event()
    assert first.context.as_jsonable() == second.context.as_jsonable()


def test_prov_hc_different_identity_different_hash():
    """HC-P-7 [NEW-UNIT]: другая identity/другой bound event -> другой
    hash (хеш чувствителен к identity конверта)."""
    records = [_record(seq) for seq in range(1, 6)]
    base = _provider(records, bound=5).build_for_event()
    other_bound = _provider(records, bound=6).build_for_event()
    other_run = _provider(records, bound=5,
                          run="run-stage-d-unit-2").build_for_event()
    assert base.context.historical_context_sha256 != \
        other_bound.context.historical_context_sha256
    assert base.context.historical_context_sha256 != \
        other_run.context.historical_context_sha256


def test_prov_hc_no_clock_no_random_in_envelope():
    """HC-P-7 [NEW-UNIT]: конверт не несёт времени сборки/случайности:
    повторная сборка байт-идентична; поля содержат только данные."""
    records = [_record(seq) for seq in range(1, 4)]
    first = _provider(records, bound=3).build_for_event().context
    second = _provider(records, bound=3).build_for_event().context
    assert first.as_jsonable() == second.as_jsonable()
    forbidden_markers = ("timestamp", "created_at", "nonce", "uuid",
                         "random")
    for name in vars(first):
        lowered = name.lower()
        for marker in forbidden_markers:
            assert marker not in lowered


# =============================================================================
# Adversarial-матрица ТЗ §10 (дополнительно к HC-P-1…HC-P-8)
# =============================================================================

def test_prov_hc_wrong_instrument_record_refused():
    """ТЗ §10 [NEW-UNIT]: запись чужого инструмента в потоке — typed
    refusal (окно только для того же инструмента)."""
    records = [_record(1), _record(2, instrument="gazp")]
    result = _provider(records, bound=9).build_for_event()
    assert result.status is HistoricalProviderStatus.INVALID
    assert REASON_RECORD_IDENTITY_MISMATCH in result.reason


def test_prov_hc_wrong_stream_epoch_record_refused():
    """ТЗ §10 [NEW-UNIT]: запись чужого stream epoch — typed refusal."""
    records = [_record(1), _record(2, epoch=2)]
    result = _provider(records, bound=9).build_for_event()
    assert result.status is HistoricalProviderStatus.INVALID
    assert REASON_RECORD_IDENTITY_MISMATCH in result.reason


def test_prov_hc_wrong_instrument_identity_in_request():
    """ТЗ §10 [NEW-UNIT]: смена instrument_id запроса меняет окно:
    источник обслуживает запрошенный поток; записи чужого инструмента
    отклонены (перекрестная проверка identity на каждой записи)."""
    records = [_record(seq) for seq in range(1, 6)]
    result = _provider(records, bound=9,
                       instrument="other").build_for_event()
    assert result.status is HistoricalProviderStatus.INVALID
    assert REASON_RECORD_IDENTITY_MISMATCH in result.reason


def test_prov_hc_missing_field_refused():
    """ТЗ §10 [NEW-UNIT]: отсутствующее обязательное поле записи —
    typed refusal (никаких подстановок, I-13)."""
    for field in RECORD_FIELDS:
        broken = _record(1)
        del broken[field]
        result = _provider([broken], bound=9).build_for_event()
        assert result.status is HistoricalProviderStatus.INVALID, field
        assert REASON_MISSING_FIELD_PREFIX + field in result.reason


def test_prov_hc_malformed_ohlcv_refused():
    """ТЗ §10 [NEW-UNIT]: некорректный OHLCV — typed refusal.
    Группа A (нечисловые значения): отказ на границе типов провайдера.
    Группа B (значения не проходят валидацию контракта TC-2:
    отрицательная цена, NaN/Inf, геометрия): отказ конверсии бара
    (BAR_RECORD_INVALID) — валидация значений НЕ дублируется."""
    type_failures = [
        _record(1, volume="1000"),
        _record(1, low=True),
        _record(1, open_="100.0"),
    ]
    for broken in type_failures:
        result = _provider([broken], bound=9).build_for_event()
        assert result.status is HistoricalProviderStatus.INVALID
        assert REASON_INVALID_FIELD_PREFIX in result.reason
    value_failures = [
        _record(1, open_=-5.0),
        _record(1, high=float("nan")),
        _record(1, close=float("inf")),
        _record(1, high=90.0, low=95.0),  # geometry: high < low
    ]
    for broken in value_failures:
        result = _provider([broken], bound=9).build_for_event()
        assert result.status is HistoricalProviderStatus.INVALID
        assert REASON_BAR_RECORD_INVALID in result.reason


def test_prov_hc_malformed_event_time_refused():
    """ТЗ §10 [NEW-UNIT]: некорректная метка события — typed refusal.
    Нестроковая метка — отказ на границе типов; naive/не-ISO строка —
    отказ через контракт TC-2 (никакого локального парсера)."""
    result = _provider([_record(1, event_time=12345)],
                       bound=9).build_for_event()
    assert result.status is HistoricalProviderStatus.INVALID
    assert REASON_INVALID_FIELD_PREFIX + "event_time" in result.reason
    for bad_time in ("2025-06-02T10:00:00", "not-a-time"):
        result = _provider([_record(1, event_time=bad_time)],
                           bound=9).build_for_event()
        assert result.status is HistoricalProviderStatus.INVALID
        assert REASON_BAR_RECORD_INVALID in result.reason


def test_prov_hc_timestamp_mismatch_changes_window():
    """ТЗ §10 [NEW-UNIT]: другая метка события у записи -> другой конверт
    (время — подтверждённое поле; никакой нормализации/пересчёта)."""
    shifted = [_record(1, event_time="2025-06-02T09:59:00Z")]
    normal = [_record(1)]
    first = _provider(shifted, bound=2).build_for_event().context
    second = _provider(normal, bound=2).build_for_event().context
    assert first.bar(-1).event_time == "2025-06-02T09:59:00Z"
    assert first.historical_context_sha256 != \
        second.historical_context_sha256


def test_prov_hc_source_records_not_tuple_refused():
    """ТЗ §10 [NEW-UNIT]: источник вернул список вместо кортежа —
    нарушение контракта источника -> typed refusal."""
    source = FakeWindowSource([_record(1)])

    def read_list(**kwargs):
        source.read_calls += 1
        return [dict(record) for record in source._records]

    source.read_accepted_records = read_list  # нарушенный контракт
    result = HistoricalContextProvider(
        source, _request(bound=9)).build_for_event()
    assert result.status is HistoricalProviderStatus.INVALID
    assert REASON_SOURCE_RECORDS_INVALID in result.reason


def test_prov_hc_source_non_mapping_record_refused():
    """ТЗ §10 [NEW-UNIT]: не-Mapping запись — typed refusal (закрытый
    контракт записи; никакой «тихой» конверсии)."""
    result = _provider([("not-a-mapping",)], bound=9).build_for_event()
    assert result.status is HistoricalProviderStatus.INVALID
    assert REASON_SOURCE_RECORDS_INVALID in result.reason


def test_prov_hc_source_dict_mutation_does_not_leak():
    """ТЗ §10 [NEW-UNIT]: мутация записей источника не влияет на уже
    построенный конверт и не искажает повторные сборки на неизменном
    источнике (fresh copies; никакого разделяемого мутируемого
    состояния)."""
    source = FakeWindowSource([_record(1), _record(2)])
    provider = HistoricalContextProvider(source, _request(bound=3))
    first = provider.build_for_event().context
    snapshot = first.as_jsonable()
    # мутируем ВНУТРЕННИЕ копии источника между вызовами
    source._records = (dict(_record(1), close=100.75), dict(_record(2)))
    second = provider.build_for_event().context
    assert second.bar(-2).close == 100.75  # свежее чтение (нет кэша)
    assert snapshot == first.as_jsonable()  # построенный конверт неизменен


def test_prov_hc_no_caching_fresh_read_each_call():
    """ТЗ §10 [NEW-UNIT]: каждый вызов заново читает источник (счётчик
    чтений); появление новых принятых записей отражается в окне."""
    source = FakeWindowSource([_record(seq) for seq in range(1, 4)])
    provider = HistoricalContextProvider(source, _request(bound=100))
    first = provider.build_for_event()
    assert len(first.context.bars) == 3
    assert source.read_calls == 1
    source.append_record(_record(4))
    second = provider.build_for_event()
    assert source.read_calls == 2
    assert len(second.context.bars) == 4
    assert _seqs(second.context) == (1, 2, 3, 4)


def test_prov_hc_source_mutation_never_mutates_envelope():
    """ТЗ §10 [NEW-UNIT]: провайдер НЕ мутирует записи источника
    (build не изменяет входные данные источника)."""
    records = [_record(1), _record(2)]
    frozen_before = copy.deepcopy(records)
    provider = _provider(records, bound=3)
    provider.build_for_event()
    assert records == frozen_before


def test_prov_hc_unexpected_source_exception_not_masked():
    """ТЗ §10 [NEW-UNIT]: неожиданное исключение источника НЕ маскируется
    под результат (дефект источника громкий; содержатся ТОЛЬКО
    типизированные SourceReadError)."""
    source = FakeWindowSource([],
                              raise_unexpected=RuntimeError("boom"))
    provider = HistoricalContextProvider(source, _request(bound=5))
    with pytest.raises(RuntimeError):
        provider.build_for_event()


def test_prov_hc_unknown_source_fails_closed():
    """ТЗ §10 [NEW-UNIT]: unknown/malformed источник — структурный отказ
    при конструировании провайдера (fail-closed)."""
    with pytest.raises(ValueError):
        HistoricalContextProvider(object(), _request())
    with pytest.raises(ValueError):
        HistoricalContextProvider(None, _request())
    with pytest.raises(ValueError):
        HistoricalContextProvider(FakeWindowSource(), request=None)
    with pytest.raises(ValueError):
        HistoricalContextProvider(FakeWindowSource(),
                                  request="not-a-request")


def test_prov_hc_malformed_request_fails_closed():
    """ТЗ §10 [NEW-UNIT]: malformed identity запроса — структурный отказ
    (никаких умолчаний; bool-подмена int запрещена)."""
    bad_args = [
        dict(runtime_instance_id=""),
        dict(runtime_instance_id=42),
        dict(execution_run_id=""),
        dict(instrument_id=""),
        dict(stream_epoch=0),
        dict(stream_epoch=True),
        dict(bound_event_id=""),
        dict(bound_event_sequence=-1),
        dict(bound_event_sequence=True),
    ]
    for overrides in bad_args:
        kwargs = dict(
            runtime_instance_id=RID, execution_run_id=RUN,
            instrument_id=INSTRUMENT, stream_epoch=EPOCH,
            bound_event_id="bound-000005", bound_event_sequence=5,
            min_bars_required=None)
        kwargs.update(overrides)
        with pytest.raises(ValueError):
            HistoricalWindowRequest(**kwargs)


def test_prov_hc_result_invariants_pinned():
    """ТЗ §10 [NEW-UNIT]: инварианты результата закреплены при
    конструировании (PROVISIONED требует конверт; MISSING/INVALID не
    несут конверта и требуют reason)."""
    with pytest.raises(ValueError):
        HistoricalContextResult(
            status=HistoricalProviderStatus.PROVISIONED, context=None,
            reason=None)
    with pytest.raises(ValueError):
        HistoricalContextResult(
            status=HistoricalProviderStatus.PROVISIONED,
            context=object(), reason=None)
    with pytest.raises(ValueError):
        HistoricalContextResult(
            status=HistoricalProviderStatus.MISSING,
            context=object(), reason="x")
    with pytest.raises(ValueError):
        HistoricalContextResult(
            status=HistoricalProviderStatus.INVALID, context=None,
            reason=None)
    with pytest.raises(ValueError):
        HistoricalContextResult(
            status="INVALID", context=None, reason="x")
    ok_missing = HistoricalContextResult(
        status=HistoricalProviderStatus.MISSING, context=None,
        reason="SOURCE_UNAVAILABLE: нет потока")
    assert ok_missing.context is None


def test_prov_hc_source_error_reasons_closed_dictionary():
    """ТЗ §10 [NEW-UNIT]: SourceReadError несёт закрытый словарь причин;
    маппинг: UNAVAILABLE -> MISSING; PROVENANCE/RECORDS -> INVALID."""
    assert SOURCE_UNAVAILABLE == "SOURCE_UNAVAILABLE"
    assert SOURCE_PROVENANCE_INVALID == "SOURCE_PROVENANCE_INVALID"
    assert SOURCE_RECORDS_INVALID == "SOURCE_RECORDS_INVALID"
    mapping = [
        (SOURCE_RECORDS_INVALID, HistoricalProviderStatus.INVALID,
         REASON_SOURCE_RECORDS_INVALID),
        (SOURCE_PROVENANCE_INVALID, HistoricalProviderStatus.INVALID,
         REASON_SOURCE_PROVENANCE_INVALID),
    ]
    for reason, status, result_reason in mapping:
        source = FakeWindowSource([], error=SourceReadError(reason, "d"))
        result = HistoricalContextProvider(
            source, _request()).build_for_event()
        assert result.status is status
        assert result_reason in result.reason


def test_prov_hc_contract_literals_pinned():
    """ТЗ §10 [NEW-UNIT]: публичные литералы контракта закреплены
    (BAR_CLOSED; ровно одиннадцать подтверждённых полей записи)."""
    assert EVENT_TYPE_BAR_CLOSED == "BAR_CLOSED"
    assert RECORD_FIELDS == (
        "event_id", "event_type", "instrument_id", "event_time",
        "sequence_number", "stream_epoch", "open", "high", "low",
        "close", "volume")
    assert len(RECORD_FIELDS) == 11


def test_prov_hc_sequence_number_is_event_order_not_bar_counter():
    """I-4 [NEW-UNIT]: sequence_number элементов окна — порядок их
    СОБСТВЕННЫХ BAR_CLOSED событий; окна с sequence 1..N и 1001..1005
    равны по длине и НЕ интерпретируются как номера баров."""
    low = [_record(seq) for seq in range(1, 6)]
    high = [_record(seq) for seq in range(1001, 1006)]
    first = _provider(low, bound=1000).build_for_event().context
    second = _provider(high, bound=2000).build_for_event().context
    assert len(first.bars) == len(second.bars) == 5
    assert _seqs(first) == (1, 2, 3, 4, 5)
    assert _seqs(second) == (1001, 1002, 1003, 1004, 1005)


# =============================================================================
# AST-границы импорта (ТЗ §11) + отсутствие IO/часов/мутаций
# =============================================================================

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
_PROVIDER_PATH = os.path.join(
    _REPO_ROOT, "exit_contracts", "providers",
    "historical_context_provider.py")

# Allowlist Stage D (ТЗ §11): stdlib + TC-2 contract. H.2 validators
# провайдеру НЕ нужны (весь хешинг — фабрика TC-2).
_STDLIB_ALLOWED = {"__future__", "abc", "enum", "dataclasses", "typing"}
_CONTRACT_TARGETS_ALLOWED = {
    "exit_contracts.historical_context",
    "exit_contracts.errors",
    "exit_contracts.versioning",
}
_FORBIDDEN_ROOTS = {
    "decision_engine", "decision_stream", "signal_interpretation",
    "risk_gate", "virtual_position", "virtual_execution", "audit_ledger",
    "execution_audit_glue", "runtime_orchestration", "historical_engine",
    "strategy_runtime", "candidate", "durable_persistence", "verification",
    "exit_glue", "exit_blocks", "os", "io", "pathlib", "socket",
    "subprocess", "random", "datetime", "time", "uuid", "contextvars",
}


def _provider_source() -> str:
    with open(_PROVIDER_PATH, "r", encoding="utf-8") as handle:
        return handle.read()


def _provider_tree() -> ast.Module:
    return ast.parse(_provider_source(),
                     filename="exit_contracts/providers/"
                              "historical_context_provider.py")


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


def test_prov_hc_p12_provider_imports_contract_only():
    """AST [NEW-UNIT]: провайдер импортирует ТОЛЬКО stdlib-allowlist и
    контракт TC-2 (ТЗ §11); относительных импортов нет."""
    absolute, relative = _collect_imports(_provider_tree())
    assert not relative, f"относительные импорты запрещены: {relative}"
    roots = {name.split(".")[0] for name in absolute}
    extra = sorted(roots - _STDLIB_ALLOWED
                   - {"exit_contracts"})
    assert not extra, f"импорты вне Stage D allowlist: {extra}"
    targets = {name for name in absolute
               if name.split(".")[0] == "exit_contracts"}
    unexpected = sorted(targets - _CONTRACT_TARGETS_ALLOWED)
    assert not unexpected, (
        f"импорты exit_contracts.* вне TC-2-allowlist: {unexpected}")


def test_prov_hc_p12b_no_forbidden_roots():
    """AST [NEW-UNIT]: defense in depth — ни один запрещённый корень
    (decision/execution/VPM/historical_engine/exit_glue/IO/часы) не
    импортируется."""
    absolute, _ = _collect_imports(_provider_tree())
    roots = {name.split(".")[0] for name in absolute}
    violated = sorted(roots & _FORBIDDEN_ROOTS)
    assert not violated, f"запрещённые импорты (ТЗ §11): {violated}"


def test_prov_hc_p12c_no_broker_network_tokens():
    """AST [NEW-UNIT]: I-17 — никаких broker/network доступов."""
    absolute, _ = _collect_imports(_provider_tree())
    for name in absolute:
        lowered = name.lower()
        for token in ("broker", "network", "socket", "urllib", "http",
                      "requests", "grpc", "websocket"):
            assert token not in lowered, \
                f"запрещённый import {name!r}"


def test_prov_hc_p12d_no_filesystem_network_calls():
    """AST [NEW-UNIT]: провайдер не читает файлы/сеть и не загружает CSV:
    ни одного вызова open/чтения, ни одного os/pathlib-обращения."""
    tree = _provider_tree()
    call_names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name):
                call_names.add(func.id)
            elif isinstance(func, ast.Attribute):
                call_names.add(func.attr)
    forbidden_calls = {
        "open", "read_text", "write_text", "read_bytes", "Path", "mkdir",
        "remove", "unlink", "urlopen", "connect", "getenv", "environ",
        "listdir", "scandir", "stat",
    }
    violated = sorted(call_names & forbidden_calls)
    assert not violated, f"запрещённые вызовы IO/окружения: {violated}"


def test_prov_hc_p12e_no_clock_no_random_imports():
    """AST [NEW-UNIT]: никаких часов/случайности (детерминизм §7(12))."""
    absolute, _ = _collect_imports(_provider_tree())
    for root in ("datetime", "time", "random", "uuid", "secrets",
                 "contextvars"):
        assert root not in absolute, f"запрещённый import {root!r}"


def test_prov_hc_p12f_source_surface_readonly():
    """AST [NEW-UNIT]: поверхность источника read-only — единственное
    обращение провайдера к источнику: read_accepted_records; никаких
    мутационных вызовов на источнике."""
    tree = _provider_tree()
    attribute_chains = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            attribute_chains.append(node.attr)
    # единственный используемый член источника:
    assert "read_accepted_records" in attribute_chains
    for attr in attribute_chains:
        if attr.startswith("read_") or attr in ("read_accepted_records",):
            assert attr == "read_accepted_records"
    mutation_methods = {"append", "extend", "insert", "pop", "remove",
                        "clear", "update", "sort", "reverse", "__setitem__",
                        "__delitem__", "add"}
    # мутации на САМОМ источнике запрещены: ищем вызовы
    # <что-то>.<mutation>() где receiver — источник (self._source/…)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and \
                isinstance(node.func, ast.Attribute):
            receiver = node.func.value
            if isinstance(receiver, ast.Attribute) and \
                    isinstance(receiver.value, ast.Name) and \
                    receiver.value.id == "self" and \
                    receiver.attr in ("_source", "bar_window_source"):
                assert node.func.attr == "read_accepted_records", (
                    f"мутационное обращение к источнику: "
                    f"{node.func.attr}")


def test_prov_hc_p12g_no_runtime_event_creation():
    """AST [NEW-UNIT]: провайдер не создаёт RuntimeEvent и не обращается
    к событийному слою runtime (проверка по AST-идентификаторам, не по
    подстрокам документации)."""
    tree = _provider_tree()
    identifiers = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            identifiers.add(node.id)
        elif isinstance(node, ast.Attribute):
            identifiers.add(node.attr)
    assert "RuntimeEvent" not in identifiers
    assert "RuntimeEventType" not in identifiers


def test_prov_hc_p12h_stage_d_graph_acyclic_no_upward_edges():
    """AST [NEW-UNIT]: граф Stage D ацикличен и направлен строго вниз:
    провайдер -> TC-2/ошибки/версии; НЕТ рёбер к exit_glue, к Stage C
    provider'у и к каким-либо верхним слоям (§15.3)."""
    absolute, relative = _collect_imports(_provider_tree())
    assert not relative
    for name in absolute:
        if name.split(".")[0] == "exit_contracts":
            assert name in _CONTRACT_TARGETS_ALLOWED, name
        if name == "exit_glue" or name.startswith("exit_glue."):
            pytest.fail(f"провайдер зависит от exit_glue: {name}")
        if name == "exit_contracts.providers.position_context_provider":
            pytest.fail("провайдер Stage D не зависит от Stage C provider")


_RUNTIME_PROBE_TEMPLATE = '''
# Рантайм-пруф направления зависимостей Stage D в ЧИСТОМ интерпретаторе.
import os
import sys

repo_root = __REPO_ROOT__
h2_root = os.path.join(
    repo_root, "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED")
sys.path.insert(0, repo_root)
sys.path.insert(0, h2_root)

FORBIDDEN_ROOTS = ("exit_glue", "historical_engine", "strategy_runtime",
                   "virtual_position", "decision_engine",
                   "runtime_orchestration", "virtual_execution")

# (1) Stage B корень отдельно: providers/ НЕ загружается автоматически.
import exit_contracts
assert "exit_contracts.providers" not in sys.modules
assert not any(root in sys.modules for root in FORBIDDEN_ROOTS)

# (2) Stage D provider импортируется ТОЛЬКО явно; тяжёлых пакетов нет.
import exit_contracts.providers.historical_context_provider as hc
assert hasattr(hc, "HistoricalContextProvider")
assert hasattr(hc, "BarWindowSource")
assert hasattr(hc, "HistoricalContextResult")
assert hasattr(hc, "HistoricalWindowRequest")
assert not any(root in sys.modules for root in FORBIDDEN_ROOTS)
assert "exit_glue" not in sys.modules

# (3) Корневой namespace Stage B не мутирует фасадами.
assert not hasattr(exit_contracts, "HistoricalContextProvider")
assert not hasattr(exit_contracts, "BarWindowSource")
print("STAGE_D_PROVIDER_RUNTIME_BOUNDARY_OK")
'''


def test_prov_hc_p12i_runtime_fresh_import_direction():
    """AST/рантайм [NEW-UNIT]: направление зависимостей в чистом
    интерпретаторе (subprocess, без pytest/sys.modules-загрязнения)."""
    code = _RUNTIME_PROBE_TEMPLATE.replace("__REPO_ROOT__",
                                           repr(_REPO_ROOT))
    result = subprocess.run(
        [sys.executable, "-B", "-c", code],
        capture_output=True, text=True, timeout=180,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    assert result.returncode == 0, (
        "рантайм-границы Stage D нарушены (чистый интерпретатор)\n"
        f"stdout (tail): {result.stdout[-2000:]}\n"
        f"stderr (tail): {result.stderr[-2000:]}")
    assert "STAGE_D_PROVIDER_RUNTIME_BOUNDARY_OK" in result.stdout


def test_prov_hc_p12j_no_pycache_side_effects():
    """AST/гигиена [NEW-UNIT]: новый файл не тянет запрещённых
    подстрок-маркеров исполнения/брокера в исходнике (execution-границы
    не затрагиваются)."""
    source = _provider_source()
    assert "EXECUTION_DISABLED" not in source
    assert "execution_enabled" not in source.lower()
    assert "VirtualExecutionEngine" not in source
    assert "VirtualPositionManager" not in source
    assert ".apply(" not in source
    assert "BlockExecutionContext" not in source
