# exit_contracts/tests/test_historical_context.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE B. Матрица HC-1...HC-8
# (ТЗ §12.2; спецификация §18.2 TC-2). [NEW-UNIT]
#
# Покрывают: правильный порядок; bar(-1); остальные допустимые offsets;
# выход за границы; пустую историю; insufficient history; ошибочное
# включение текущего события; future bar; нарушение порядка; дубликаты;
# повторяемость hash; immutability; отсутствие синтетических баров;
# sequence не является bar-счётчиком; JSON-safety.

from __future__ import annotations

import json

import pytest

from exit_contracts.errors import (
    ErrorCategory,
    HistoricalContextInsufficientError,
    HistoricalContextInvalidError,
    HistoricalContextLookaheadError,
)
from exit_contracts.historical_context import (
    HISTORICAL_CONTEXT_V1,
    BoundEvent,
    ClosedBarRecord,
    HistoricalContext,
    HistoricalContextFactory,
    HistoricalContextStatus,
    recomputed_historical_context_sha256,
)

import hep16b_fixtures as fx


def _bars(*sequence_numbers, **overrides):
    return [fx.bar_record(seq, **overrides)
            for seq in sequence_numbers]


# --- HC-1: правильный порядок oldest -> newest -------------------------------

def test_hc_chronological_ordering():
    ctx = fx.build_historical_context(_bars(10, 11, 12, 13),
                                      bound_event_sequence=50)
    sequences = [bar.sequence_number for bar in ctx.bars]
    assert sequences == [10, 11, 12, 13]
    assert ctx.oldest_sequence == 10
    assert ctx.newest_sequence == 13
    assert ctx.status is HistoricalContextStatus.COMPLETE


def test_hc_disorder_typed_refusal():
    with pytest.raises(HistoricalContextInvalidError):
        fx.build_historical_context(_bars(12, 11, 10),
                                    bound_event_sequence=50)


# --- HC-2: bar(-1) — последний закрытый бар ----------------------------------

def test_hc_bar_minus_one_is_newest_prior_bar():
    ctx = fx.build_historical_context(_bars(10, 11, 12),
                                      bound_event_sequence=50)
    assert ctx.bar(-1).sequence_number == 12
    assert ctx.bar(-2).sequence_number == 11
    assert ctx.bar(-3).sequence_number == 10


def test_hc_relative_offsets_only_no_absolute_index():
    ctx = fx.build_historical_context(_bars(10, 11, 12),
                                      bound_event_sequence=50)
    # Позитивные смещения указывают на текущее/будущее — typed lookahead
    # отказ (текущее событие никогда не входит в окно).
    for offset in (0, 1, 5):
        with pytest.raises(HistoricalContextLookaheadError):
            ctx.bar(offset)
    # Абсолютные индексы наружу не предоставляются: нет __getitem__/len
    # доступа к «бару по номеру» через публичный контракт (список баров
    # — замороженный tuple записей, индексируемый только как серия).
    assert not hasattr(ctx, "bar_at")
    assert not hasattr(ctx, "absolute_index")


# --- HC-3: выход за границы ---------------------------------------------------

def test_hc_offset_out_of_bounds_typed():
    ctx = fx.build_historical_context(_bars(10, 11, 12),
                                      bound_event_sequence=50)
    with pytest.raises(HistoricalContextInvalidError):
        ctx.bar(-4)
    with pytest.raises(HistoricalContextInvalidError):
        ctx.bar(-100)
    with pytest.raises(HistoricalContextInvalidError):
        ctx.bar(True)  # bool не является смещением


# --- HC-4: пустая история ------------------------------------------------------

def test_hc_empty_history_is_valid_window():
    ctx = fx.build_historical_context([], bound_event_sequence=1)
    assert ctx.bars == ()
    assert ctx.status is HistoricalContextStatus.COMPLETE  # порог не заявлен
    assert ctx.oldest_sequence is None  # отсутствие границы — не ноль
    assert ctx.newest_sequence is None
    with pytest.raises(HistoricalContextInvalidError):
        ctx.bar(-1)


def test_hc_empty_history_bounds_are_none_never_zero():
    ctx = fx.build_historical_context([], bound_event_sequence=1)
    payload = json.loads(json.dumps(ctx.as_jsonable()))
    assert payload["oldest_sequence"] is None
    assert payload["newest_sequence"] is None


# --- HC-5: insufficient history (typed; OD-4 не выбирается) -------------------

def test_hc_insufficient_history_typed():
    ctx = fx.build_historical_context(_bars(1, 2),
                                      bound_event_sequence=100,
                                      min_bars_required=5)
    assert ctx.status is HistoricalContextStatus.INSUFFICIENT_HISTORY
    # Никакого «тихо усечённого полного окна»: бары присутствуют все три
    # доступных? Нет — ровно те, что переданы; статус честно заявлен.
    assert len(ctx.bars) == 2
    with pytest.raises(HistoricalContextInsufficientError):
        ctx.require_complete()


def test_hc_min_bars_mechanism_without_owner_values():
    # Контракт несёт МЕХАНИЗМ min_bars_required; торговые пороги (OD-4)
    # не выбираются: None = порог ещё не заявлен.
    ctx = fx.build_historical_context(_bars(1, 2),
                                      bound_event_sequence=100,
                                      min_bars_required=None)
    assert ctx.status is HistoricalContextStatus.COMPLETE
    # Заявленный порог выполнен -> COMPLETE.
    ctx2 = fx.build_historical_context(_bars(1, 2),
                                       bound_event_sequence=100,
                                       min_bars_required=2)
    assert ctx2.status is HistoricalContextStatus.COMPLETE
    ctx2.require_complete()


def test_hc_insufficient_error_category_data_insufficient():
    assert HistoricalContextInsufficientError.CATEGORY is \
        ErrorCategory.DATA_INSUFFICIENT
    from exit_contracts.errors import ExitContractIndeterminateError
    assert issubclass(HistoricalContextInsufficientError,
                      ExitContractIndeterminateError)


# --- HC-6: текущее событие не дублируется / future bar ------------------------

def test_hc_current_event_not_duplicated():
    # бар с sequence == bound_event.sequence_number — СТРОГОЕ `<` нарушено
    with pytest.raises(HistoricalContextLookaheadError):
        fx.build_historical_context(_bars(99, 100),
                                    bound_event_sequence=100)


def test_hc_future_event_rejected():
    with pytest.raises(HistoricalContextLookaheadError):
        fx.build_historical_context(_bars(10, 101),
                                    bound_event_sequence=100)
    with pytest.raises(HistoricalContextLookaheadError):
        fx.build_historical_context(_bars(200),
                                    bound_event_sequence=100)


def test_hc_lookahead_error_category_and_semantics():
    assert HistoricalContextLookaheadError.CATEGORY is ErrorCategory.TECHNICAL
    # window bound invariant: каждый элемент строго меньше bound event.
    ctx = fx.build_historical_context(_bars(97, 98, 99),
                                      bound_event_sequence=100)
    assert all(bar.sequence_number < ctx.bound_event.sequence_number
               for bar in ctx.bars)


# --- HC-7: дубликаты -----------------------------------------------------------

def test_hc_duplicates_typed_refusal():
    with pytest.raises(HistoricalContextInvalidError):
        fx.build_historical_context(_bars(10, 10, 11),
                                    bound_event_sequence=50)


# --- HC-8: sequence — НЕ bar-счётчик -------------------------------------------

def test_hc_sequence_not_bar_counter():
    # Документируем и закрепляем: sequence_number элемента — порядок его
    # СОБСТВЕННОГО BAR_CLOSED события. В контракте НЕТ API bar-индекса,
    # bar-счётчика, длительности сделки или числа баров в позиции.
    ctx = fx.build_historical_context(_bars(3, 507, 8124),
                                      bound_event_sequence=9000)
    # «расстояние» между sequence-ами НЕ равно количеству баров и не
    # используется как таковое: length окна = len(bars) = 3.
    assert len(ctx.bars) == 3
    assert (8124 - 3) != len(ctx.bars)  # разность порядков != счётчик
    for absent in ("bar_count", "bars_count", "length_in_bars",
                   "bar_index", "total_bars"):
        assert not hasattr(ctx, absent)
    # Гэпы в sequence (пропущенные события) сохраняются как есть:
    # никаких синтетических баров между 3 и 507.
    assert [bar.sequence_number for bar in ctx.bars] == [3, 507, 8124]


def test_hc_gaps_preserved_no_synthesis():
    ctx = fx.build_historical_context(_bars(1, 9, 10, 55),
                                      bound_event_sequence=100)
    assert [bar.sequence_number for bar in ctx.bars] == [1, 9, 10, 55]
    assert len(ctx.bars) == 4  # НЕ «заполнено» до 55-1 = 54 баров


def test_hc_closed_bars_only_no_synthetic_bars():
    # Фабрика принимает только валидированные ClosedBarRecord; произвольные
    # отображения/синтетика отклоняются.
    with pytest.raises(HistoricalContextInvalidError):
        fx.build_historical_context(
            [{"open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5,
              "volume": 10.0, "sequence_number": 1,
              "event_time": "2026-01-02T10:00:00Z"}],
            bound_event_sequence=50)
    with pytest.raises(HistoricalContextInvalidError):
        fx.build_historical_context(
            ["synthetic-bar"], bound_event_sequence=50)


# --- валидация закрытого бара (зеркало H.3) ------------------------------------

@pytest.mark.parametrize("bad_value", [0.0, -1.0, float("nan"),
                                       float("inf"), "10", True, None])
def test_hc_bar_price_rejections(bad_value):
    with pytest.raises(HistoricalContextInvalidError):
        fx.bar_record(1, open_=bad_value)
    with pytest.raises(HistoricalContextInvalidError):
        fx.bar_record(1, close=bad_value)
    with pytest.raises(HistoricalContextInvalidError):
        fx.bar_record(1, high=bad_value)
    with pytest.raises(HistoricalContextInvalidError):
        fx.bar_record(1, low=bad_value)


def test_hc_bar_volume_rejections():
    for bad in (-1.0, float("nan"), "10", True):
        with pytest.raises(HistoricalContextInvalidError):
            fx.bar_record(1, volume=bad)
    # volume == 0 легален (бар без оборота) — неотрицательность, не >0.
    assert fx.bar_record(1, volume=0.0).volume == 0.0


def test_hc_bar_ohlc_geometry_rejection():
    # Зеркало validate_bar_payload: high >= max(open, close),
    # low <= min(open, close), high >= low.
    with pytest.raises(HistoricalContextInvalidError):
        fx.bar_record(1, open_=10.0, high=9.0, low=5.0, close=10.5)
    with pytest.raises(HistoricalContextInvalidError):
        fx.bar_record(1, open_=10.0, high=12.0, low=10.5, close=10.0)
    with pytest.raises(HistoricalContextInvalidError):
        fx.bar_record(1, open_=10.0, high=8.0, low=9.0, close=7.0)


def test_hc_bar_event_time_iso_utc_required():
    for bad in (None, "", "2026-01-02 10:00:00", "not-a-time",
                "2026-01-02T10:00:00", 17, True):
        with pytest.raises(HistoricalContextInvalidError):
            ClosedBarRecord(open=1.0, high=2.0, low=0.5, close=1.5,
                            volume=10.0, sequence_number=1,
                            event_time=bad)
    # Некорректный event_time внутри серии -> отказ фабрики.
    broken = ClosedBarRecord(open=1.0, high=2.0, low=0.5, close=1.5,
                             volume=10.0, sequence_number=1,
                             event_time="2026-01-02T10:00:00Z")
    object.__setattr__(broken, "event_time", "garbage")
    with pytest.raises(HistoricalContextInvalidError):
        fx.build_historical_context([broken], bound_event_sequence=50)


def test_hc_bar_sequence_rejections():
    # Прямое конструирование записи (минуя форматтер event_time
    # фикстур): sequence_number валидируется в __post_init__.
    for bad in (-1, 1.5, "1", True, None):
        with pytest.raises(HistoricalContextInvalidError):
            ClosedBarRecord(open=1.0, high=2.0, low=0.5, close=1.5,
                            volume=10.0, sequence_number=bad,
                            event_time="2026-01-02T10:00:00Z")



# --- bound_event ---------------------------------------------------------------

def test_hc_bound_event_validation():
    with pytest.raises(HistoricalContextInvalidError):
        BoundEvent(event_id="", sequence_number=5)
    with pytest.raises(HistoricalContextInvalidError):
        BoundEvent(event_id="ev", sequence_number=-1)
    with pytest.raises(HistoricalContextInvalidError):
        BoundEvent(event_id="ev", sequence_number=True)
    ctx = fx.build_historical_context(_bars(1), bound_event_sequence=10)
    assert ctx.bound_event == BoundEvent("bound-ev-1", 10)


# --- детерминизм / replay --------------------------------------------------------

def test_hc_deterministic_reconstruction():
    bars = _bars(10, 11, 12)
    ctx1 = fx.build_historical_context(bars, bound_event_sequence=50)
    ctx2 = fx.build_historical_context(bars, bound_event_sequence=50)
    assert ctx1.historical_context_sha256 == ctx2.historical_context_sha256
    assert ctx1.as_jsonable() == ctx2.as_jsonable()


def test_hc_replay_equality():
    # Повторный прогон (воссоздание из тех же входов) — идентичный hash.
    bars = _bars(1, 2, 3, 4)
    replay = fx.build_historical_context(bars, bound_event_sequence=10,
                                         min_bars_required=4)
    first = fx.build_historical_context(bars, bound_event_sequence=10,
                                        min_bars_required=4)
    assert replay.historical_context_sha256 == \
        first.historical_context_sha256


def test_hc_hash_independent_of_input_list_type():
    bars = _bars(10, 11)
    from_list = fx.build_historical_context(bars, bound_event_sequence=50)
    from_tuple = fx.build_historical_context(tuple(bars),
                                             bound_event_sequence=50)
    assert from_list.historical_context_sha256 == \
        from_tuple.historical_context_sha256


# --- immutability ----------------------------------------------------------------

def test_hc_frozen_immutability():
    ctx = fx.build_historical_context(_bars(10, 11), bound_event_sequence=50)
    with pytest.raises(Exception):
        ctx.status = HistoricalContextStatus.INSUFFICIENT_HISTORY  # type: ignore
    with pytest.raises(Exception):
        ctx.bound_event.sequence_number = 1  # type: ignore[misc]
    with pytest.raises(Exception):
        ctx.bars[0].close = 999.0  # type: ignore[misc]
    with pytest.raises(AttributeError):
        setattr(ctx.bound_event, "event_id", "evil")  # frozen dataclass


def test_hc_bars_tuple_not_list():
    ctx = fx.build_historical_context(_bars(10, 11), bound_event_sequence=50)
    assert isinstance(ctx.bars, tuple)


# --- hash tampering ----------------------------------------------------------------

def test_hc_hash_tampering_rejected():
    ctx = fx.build_historical_context(_bars(10, 11), bound_event_sequence=50)
    object.__setattr__(ctx, "stream_epoch", 5)
    assert recomputed_historical_context_sha256(ctx) != \
        ctx.historical_context_sha256


def test_hc_hash_excludes_itself():
    ctx = fx.build_historical_context(_bars(10, 11), bound_event_sequence=50)
    payload = ctx.as_jsonable()
    without_hash = {k: v for k, v in payload.items()
                    if k != "historical_context_sha256"}
    from validators.canonical import canonical_sha256
    assert canonical_sha256(without_hash) == ctx.historical_context_sha256


# --- JSON-safety ---------------------------------------------------------------------

def test_hc_json_safety_roundtrip():
    ctx = fx.build_historical_context(_bars(10, 11), bound_event_sequence=50)
    payload = json.loads(json.dumps(ctx.as_jsonable()))
    assert payload["historical_context_version"] == HISTORICAL_CONTEXT_V1
    assert payload["status"] == "COMPLETE"
    assert payload["bars"][0]["sequence_number"] == 10
    assert payload["bound_event"] == {"event_id": "bound-ev-1",
                                      "sequence_number": 50}


def test_hc_version_gate():
    from exit_contracts.versioning import require_supported_version
    from exit_contracts.versioning import UnsupportedVersionError
    for bad in ("historical_context_v2", "historical_context_v0", "", None,
                1, True):
        with pytest.raises(UnsupportedVersionError):
            require_supported_version(
                bad, frozenset({HISTORICAL_CONTEXT_V1}),
                contract="HistoricalContext",
                field="historical_context_version")
    ctx = fx.build_historical_context(_bars(10), bound_event_sequence=50)
    assert ctx.historical_context_version == HISTORICAL_CONTEXT_V1
