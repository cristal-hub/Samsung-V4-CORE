# exit_contracts/historical_context.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE B. TC-2 — HistoricalContext.
#
# НОРМАТИВНАЯ ОСНОВА:
#   * HE-P15 ATD-4 (индексация), §6.3 (нормативный контракт, правила
#     (1)-(9)), ATD-9 (provenance sha256); спецификация HE-P16 §6.2.
#
# НАЗНАЧЕНИЕ (§6.2):
#   Серия КВАЛИФИЦИРУЮЩИХ ЗАКРЫТЫХ баров текущего инструмента,
#   предшествующих текущему событию. Строго ПРЕДЫДУЩИЕ закрытые бары;
#   порядок oldest -> newest; доступ по относительному смещению
#   (bar(-1) — последний закрытый бар до текущего события); абсолютные
#   индексы наружу не предоставляются; текущее событие никогда не входит
#   в серию (оно доставляется отдельно через BlockExecutionContext.event).
#   Один адаптер-слепой контракт для исторического и будущего
#   streaming-движков (HE-P15 §6.7).
#
# ИНВАРИАНТЫ (§6.2.2; тесты HC-1..HC-8):
#   1. Членство: только квалифицирующие закрытые бары, принятые
#      протоколом runtime. Не-барные события не дают баров.
#   2. Порядок: oldest -> newest по sequence_number; строгое возрастание;
#      дубликаты запрещены; вход с нарушенным порядком -> typed refusal.
#   3. No-lookahead: bar.sequence_number < bound_event.sequence_number —
#      СТРОГОЕ `<` (не `<=`): бар текущего события никогда не входит.
#   4. sequence_number элемента — порядок ЕГО СОБСТВЕННОГО BAR_CLOSED
#      события (окно/идентичность). Он НИКОГДА не интерпретируется как
#      номер бара, bar-счётчик, длительность сделки или число баров в
#      позиции (CORRECTION-01 §6.8.2; нормативный запрет).
#   5. Недостаточная история: заявленный минимум не выполнен ->
#      status=INSUFFICIENT_HISTORY (typed; никогда не «тихо усечённое
#      окно»). Пороговые ЗНАЧЕНИЯ не выбираются: OD-4 остаётся owner
#      decision; контракт несёт только механизм min_bars_required
#      (None = порог ещё не заявлен).
#   6. Детерминизм: одинаковые допустимые входные бары + одинаковая
#      event binding identity -> идентичный результат и hash; replay-
#      идентичность (E-12/E-49).
#   7. Паритет: один контракт для обоих движков; наполнение — адаптер.
#   8. Гэпы: отсутствующие в источнике бары отсутствуют в серии;
#      синтез/интерполяция/нулевое заполнение ЗАПРЕЩЕНЫ.
#   9. provenance: historical_context_sha256 в каждом конверте
#      (canonical_sha256 БЕЗ самого hash-поля).
#
# СХЕМА ЗАКРЫТОГО БАРА (ClosedBarRecord): точное зеркало фактических
#   полей BAR_CLOSED payload + event identity [FACT events.py:92
#   BAR_KEYS = {open, high, low, close, volume}; ATD-4]:
#   {open, high, low, close, volume, sequence_number, event_time}.
#   Валидация зеркалит принятую схему H.3 validate_bar_payload:
#   OHLC — конечные строго положительные числа; volume — конечное
#   неотрицательное; OHLC-геометрия (high >= max(open,close),
#   low <= min(open,close), high >= low); никакой синтетики/интерполяции.
#   event_time — ISO-8601 UTC строка, как в самом RuntimeEvent
#   (parse_event_time: обязательная tz-aware UTC метка).
#
# ГРАНИЦЫ ИМПОРТА (спецификация §6.2.3/§15.2): stdlib, собственные
#   подмодули, H.2 validators.canonical / validators.immutability.
#   ЗАПРЕЩЕНО: всё остальное (в т.ч. historical_engine, strategy_runtime).

from __future__ import annotations

import enum
import math
from dataclasses import dataclass, field
from datetime import datetime
from typing import Mapping, Optional, Sequence

from validators.canonical import canonical_sha256
from validators.immutability import jsonable_copy

from .errors import (
    HistoricalContextInsufficientError,
    HistoricalContextInvalidError,
    HistoricalContextLookaheadError,
)
from .versioning import HISTORICAL_CONTEXT_V1, require_supported_version

_FACTORY_TOKEN = object()


class HistoricalContextStatus(enum.Enum):
    """Статус полноты окна (§6.2.1).

    INSUFFICIENT_HISTORY — явное типизированное состояние: окно не
    достигло заявленного потребителем минимума. НИКОГДА не представляется
    как «тихо усечённое» полное окно. Пороговое значение — OD-4 (owner);
    контракт несёт только механизм.
    """

    COMPLETE = "COMPLETE"
    INSUFFICIENT_HISTORY = "INSUFFICIENT_HISTORY"


def _fail_invalid(message: str) -> HistoricalContextInvalidError:
    return HistoricalContextInvalidError(f"{HISTORICAL_CONTEXT_V1}: {message}")


def _require_identifier(value: object, field_name: str) -> str:
    if isinstance(value, bool) or not isinstance(value, str):
        raise _fail_invalid(
            f"поле {field_name!r}: ожидается непустая строка; получено "
            f"{value!r} (тип {type(value).__name__})")
    if not value:
        raise _fail_invalid(f"поле {field_name!r}: пустая строка запрещена")
    return value


def _require_index_int(value: object, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise _fail_invalid(
            f"поле {field_name!r}: ожидается целое число >= 0 (bool "
            f"запрещён); получено {value!r} (тип {type(value).__name__})")
    if value < 0:
        raise _fail_invalid(
            f"поле {field_name!r}: отрицательное значение запрещено: "
            f"{value!r}")
    return int(value)


def _require_price(value: object, field_name: str) -> float:
    """Зеркало H.3 _validate_price: конечное строго положительное число
    (bool запрещён; NaN/Infinity запрещены)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _fail_invalid(
            f"поле {field_name!r}: ожидается число (bool запрещён); "
            f"получено {value!r} (тип {type(value).__name__})")
    result = float(value)
    if not math.isfinite(result):
        raise _fail_invalid(f"поле {field_name!r}: NaN/Infinity запрещены")
    if result <= 0.0:
        raise _fail_invalid(
            f"поле {field_name!r}: цена обязана быть конечным "
            f"положительным числом; получено {result!r}")
    return result


def _require_volume(value: object) -> float:
    """Зеркало H.3 volume-правила: конечное неотрицательное число."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _fail_invalid(
            f"поле 'volume': ожидается число; получено {value!r} "
            f"(тип {type(value).__name__})")
    result = float(value)
    if not math.isfinite(result) or result < 0.0:
        raise _fail_invalid(
            f"поле 'volume': ожидается конечное неотрицательное число; "
            f"получено {value!r}")
    return result


def _require_iso_utc_event_time(value: object) -> str:
    """event_time — как в RuntimeEvent (E-12): ISO-8601 UTC строка.

    Зеркало семантики H.3 parse_event_time (без импорта strategy_runtime:
    локальная проверка формата с той же политикой). None не допускается:
    RuntimeEvent BAR_CLOSED всегда несёт обязательную метку; синтетические
    времена запрещены (V-9=B), но и подменять их отсутствием нельзя.
    """
    if isinstance(value, bool) or not isinstance(value, str) or not value:
        raise _fail_invalid(
            f"поле 'event_time': ожидается непустая ISO-8601 UTC строка; "
            f"получено {value!r}")
    text = value.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise _fail_invalid(
            f"поле 'event_time': некорректная метка {value!r}: {exc}") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise _fail_invalid(
            f"поле 'event_time': ожидается timezone-aware метка; "
            f"получено {value!r}")
    if parsed.utcoffset().total_seconds() != 0.0:
        raise _fail_invalid(
            f"поле 'event_time': ожидается UTC (offset 0); получено "
            f"{value!r}")
    return value


@dataclass(frozen=True)
class ClosedBarRecord:
    """Один квалифицирующий закрытый бар (ATD-4; §6.2.1).

    Ровно семь полей — фактические имена BAR_CLOSED payload + event
    identity. Никаких дополнительных полей; никакой синтетики.
    sequence_number — порядок СОБСТВЕННОГО BAR_CLOSED события бара
    (окно/идентичность); НЕ номер бара и НЕ bar-счётчик (§6.8.2).
    """

    open: float
    high: float
    low: float
    close: float
    volume: float
    sequence_number: int
    event_time: str

    def __post_init__(self) -> None:
        o = _require_price(self.open, "open")
        h = _require_price(self.high, "high")
        l = _require_price(self.low, "low")
        c = _require_price(self.close, "close")
        v = _require_volume(self.volume)
        seq = _require_index_int(self.sequence_number, "sequence_number")
        event_time = _require_iso_utc_event_time(self.event_time)
        # OHLC-геометрия — зеркало validate_bar_payload (H.3; fail-closed).
        if h < max(o, c) or l > min(o, c) or h < l:
            raise _fail_invalid(
                f"нарушена OHLC-геометрия (high={h!r}, low={l!r}, "
                f"open={o!r}, close={c!r})")
        object.__setattr__(self, "open", o)
        object.__setattr__(self, "high", h)
        object.__setattr__(self, "low", l)
        object.__setattr__(self, "close", c)
        object.__setattr__(self, "volume", v)
        object.__setattr__(self, "sequence_number", seq)
        object.__setattr__(self, "event_time", event_time)

    def to_jsonable(self) -> Mapping:
        """JSON-safe копия записи (для provenance/trace)."""
        return jsonable_copy({
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "volume": self.volume,
            "sequence_number": self.sequence_number,
            "event_time": self.event_time,
        })


@dataclass(frozen=True)
class BoundEvent:
    """Событие привязки окна (§6.2.1 bound_event).

    {event_id, sequence_number} — порядок/каузальность события, к
    которому привязано окно. НИКОГДА не bar-счётчик (§6.8.2).
    """

    event_id: str
    sequence_number: int

    def __post_init__(self) -> None:
        if isinstance(self.event_id, bool) or \
                not isinstance(self.event_id, str) or not self.event_id:
            raise _fail_invalid(
                f"поле 'bound_event.event_id': ожидается непустая строка; "
                f"получено {self.event_id!r}")
        object.__setattr__(
            self, "sequence_number",
            _require_index_int(self.sequence_number,
                               "bound_event.sequence_number"))

    def to_jsonable(self) -> Mapping:
        return jsonable_copy(
            {"event_id": self.event_id,
             "sequence_number": self.sequence_number})


@dataclass(frozen=True)
class HistoricalContext:
    """Конверт TC-2 (§6.2.1): серия закрытых баров, oldest -> newest.

    Создание — ТОЛЬКО через HistoricalContextFactory. Абсолютные индексы
    наружу не предоставляются; доступ — bar(offset), offset <= -1.
    """

    historical_context_version: str
    runtime_instance_id: str
    execution_run_id: str
    instrument_id: str
    stream_epoch: int
    bound_event: BoundEvent
    bars: tuple                      # tuple[ClosedBarRecord, ...], oldest->newest
    oldest_sequence: Optional[int]   # None для пустого окна (без нулевых подстановок)
    newest_sequence: Optional[int]   # None для пустого окна
    status: HistoricalContextStatus
    historical_context_sha256: str
    _creation_token: object = field(repr=False, compare=False, default=None)

    def __post_init__(self) -> None:
        if self._creation_token is not _FACTORY_TOKEN:
            raise _fail_invalid(
                "прямой вызов конструктора запрещён: конверт создаётся "
                "только через HistoricalContextFactory (fail-closed)")
        require_supported_version(
            self.historical_context_version,
            frozenset({HISTORICAL_CONTEXT_V1}),
            contract="HistoricalContext",
            field="historical_context_version")
        _require_identifier(self.runtime_instance_id, "runtime_instance_id")
        _require_identifier(self.execution_run_id, "execution_run_id")
        _require_identifier(self.instrument_id, "instrument_id")
        _require_index_int(self.stream_epoch, "stream_epoch")
        if not isinstance(self.bound_event, BoundEvent):
            raise _fail_invalid(
                "поле 'bound_event': ожидается BoundEvent; получено "
                f"{type(self.bound_event).__name__}")
        if not isinstance(self.bars, tuple) or any(
                not isinstance(bar, ClosedBarRecord) for bar in self.bars):
            raise _fail_invalid(
                "поле 'bars': ожидается tuple ClosedBarRecord (oldest -> "
                "newest); никакой синтетики баров не допускается")
        if not isinstance(self.status, HistoricalContextStatus):
            raise _fail_invalid(
                f"поле 'status': ожидается HistoricalContextStatus; "
                f"получено {type(self.status).__name__}")
        if self.bars:
            if self.oldest_sequence != self.bars[0].sequence_number or \
                    self.newest_sequence != self.bars[-1].sequence_number:
                raise _fail_invalid(
                    "границы окна oldest_sequence/newest_sequence не "
                    "согласованы с серией баров (fail-closed)")
        else:
            if self.oldest_sequence is not None or \
                    self.newest_sequence is not None:
                raise _fail_invalid(
                    "пустое окно: oldest_sequence/newest_sequence должны "
                    "быть None (отсутствие границы — не ноль)")

    # --- доступ (ATD-4: относительные смещения; без абсолютных индексов) --

    def bar(self, offset: int) -> ClosedBarRecord:
        """Доступ по относительному смещению от текущего события.

        bar(-1) — последний закрытый бар до текущего события;
        bar(-len) — самый старый бар окна. offset >= 0 указывает на
        текущее/будущее событие — typed lookahead-отказ (текущее событие
        никогда не входит в окно). Выход за границы — typed отказ.
        """
        if isinstance(offset, bool) or not isinstance(offset, int):
            raise _fail_invalid(
                f"bar(offset): ожидается целое смещение; получено "
                f"{offset!r}")
        if offset >= 0:
            raise HistoricalContextLookaheadError(
                f"{HISTORICAL_CONTEXT_V1}: bar(offset={offset}): смещение "
                f">= 0 указывает на текущее/будущее событие; окно "
                f"содержит только ПРЕДЫДУЩИЕ закрытые бары (no-lookahead, "
                f"§6.2.2(3); bound_event.sequence_number="
                f"{self.bound_event.sequence_number})")
        index = offset + len(self.bars)
        if index < 0:
            raise _fail_invalid(
                f"bar(offset={offset}): выход за границы окна "
                f"(доступно {len(self.bars)} баров; самое старое "
                f"допустимое смещение {-len(self.bars)})")
        return self.bars[index]

    def require_complete(self) -> None:
        """Типизированный гейт для потребителей, требующих полный комплект.

        INSUFFICIENT_HISTORY -> HistoricalContextInsufficientError
        (DATA_INSUFFICIENT, ATD-7; потребитель обязан перевести в
        ExitResult.evaluation_status = INSUFFICIENT_DATA — не сигнал,
        E-47-путь).
        """
        if self.status is not HistoricalContextStatus.COMPLETE:
            raise HistoricalContextInsufficientError(
                f"{HISTORICAL_CONTEXT_V1}: история недостаточна "
                f"(status={self.status.value}, bars={len(self.bars)}, "
                f"bound_event.sequence_number="
                f"{self.bound_event.sequence_number}) — не сигнал, "
                f"INSUFFICIENT_DATA-путь (E-47); пороговые значения — "
                f"OD-4 (owner decision)")

    def as_jsonable(self) -> Mapping:
        """Полное JSON-safe представление конверта (provenance/trace)."""
        return jsonable_copy({
            "historical_context_version": self.historical_context_version,
            "runtime_instance_id": self.runtime_instance_id,
            "execution_run_id": self.execution_run_id,
            "instrument_id": self.instrument_id,
            "stream_epoch": self.stream_epoch,
            "bound_event": self.bound_event.to_jsonable(),
            "bars": [bar.to_jsonable() for bar in self.bars],
            "oldest_sequence": self.oldest_sequence,
            "newest_sequence": self.newest_sequence,
            "status": self.status.value,
            "historical_context_sha256": self.historical_context_sha256,
        })


def _hash_payload(*, runtime_instance_id: str, execution_run_id: str,
                  instrument_id: str, stream_epoch: int,
                  bound_event: BoundEvent, bars: tuple,
                  oldest_sequence: Optional[int],
                  newest_sequence: Optional[int],
                  status: HistoricalContextStatus) -> Mapping:
    """Канонический payload хеша БЕЗ historical_context_sha256 (ATD-9)."""
    return {
        "historical_context_version": HISTORICAL_CONTEXT_V1,
        "runtime_instance_id": runtime_instance_id,
        "execution_run_id": execution_run_id,
        "instrument_id": instrument_id,
        "stream_epoch": stream_epoch,
        "bound_event": bound_event.to_jsonable(),
        "bars": [bar.to_jsonable() for bar in bars],
        "oldest_sequence": oldest_sequence,
        "newest_sequence": newest_sequence,
        "status": status.value,
    }


def recomputed_historical_context_sha256(ctx: HistoricalContext) -> str:
    """Пересчёт self-hash по текущим полям конверта (tamper detection)."""
    return canonical_sha256(_hash_payload(
        runtime_instance_id=ctx.runtime_instance_id,
        execution_run_id=ctx.execution_run_id,
        instrument_id=ctx.instrument_id,
        stream_epoch=ctx.stream_epoch,
        bound_event=ctx.bound_event,
        bars=ctx.bars,
        oldest_sequence=ctx.oldest_sequence,
        newest_sequence=ctx.newest_sequence,
        status=ctx.status,
    ))


class HistoricalContextFactory:
    """Фабрика TC-2 (§6.2.3): валидный конверт либо typed refusal.

    Принимает ТОЛЬКО уже упорядоченные (oldest -> newest) допустимые
    записи закрытых баров: нарушение порядка/дубликаты/lookahead —
    типизированные отказы (никакой тихой сортировки, скрывающей дефект
    провайдера; ТЗ Stage B §5.3: «бар с нарушенным порядком должен
    приводить к typed refusal»). Гэпы сохраняются как есть — синтез,
    интерполяция и нулевое заполнение запрещены (§6.2.2(8)).
    """

    @staticmethod
    def build(bars: Sequence[ClosedBarRecord], *,
              bound_event_id: str, bound_event_sequence: int,
              runtime_instance_id: str, execution_run_id: str,
              instrument_id: str, stream_epoch: int,
              min_bars_required: Optional[int]) -> HistoricalContext:
        """Сборка окна.

        min_bars_required: Optional[int] — МЕХАНИЗМ порога без выбора
        торговых значений (OD-4 остаётся owner decision); None = порог
        ещё не заявлен (статус COMPLETE при любой длине серии).
        """
        bound = BoundEvent(event_id=bound_event_id,
                           sequence_number=bound_event_sequence)
        runtime_instance_id = _require_identifier(
            runtime_instance_id, "runtime_instance_id")
        execution_run_id = _require_identifier(
            execution_run_id, "execution_run_id")
        instrument_id = _require_identifier(instrument_id, "instrument_id")
        stream_epoch = _require_index_int(stream_epoch, "stream_epoch")
        if min_bars_required is not None:
            min_bars_required = _require_index_int(
                min_bars_required, "min_bars_required")

        records = list(bars)
        for record in records:
            if not isinstance(record, ClosedBarRecord):
                raise _fail_invalid(
                    f"bars: ожидается ClosedBarRecord; получено "
                    f"{type(record).__name__} — никакой синтетики баров")

        # No-lookahead: строгое `<` (§6.2.2(3)); бар текущего события и
        # любые будущие бары запрещены. Каждая запись заново
        # реконструируется через валидатор ClosedBarRecord: обход
        # __post_init__ (например object.__setattr__ после
        # конструирования) отклоняется — фабрика не принимает объект,
        # испорченный после сборки (fail-closed, зеркало H.3-схемы бара).
        revalidated = [
            ClosedBarRecord(
                open=record.open,
                high=record.high,
                low=record.low,
                close=record.close,
                volume=record.volume,
                sequence_number=record.sequence_number,
                event_time=record.event_time,
            )
            for record in records
        ]
        for record in revalidated:
            if record.sequence_number >= bound.sequence_number:
                raise HistoricalContextLookaheadError(
                    f"{HISTORICAL_CONTEXT_V1}: lookahead запрещён: бар с "
                    f"sequence_number={record.sequence_number} не "
                    f"строго меньше bound_event.sequence_number="
                    f"{bound.sequence_number} (текущее событие никогда "
                    f"не входит в окно; строгое `<`)")

        # Порядок oldest -> newest: строгое возрастание; дубликаты и
        # нарушения порядка — typed refusal (ТЗ §5.3/§12.2).
        previous: Optional[int] = None
        for record in revalidated:
            if previous is not None:
                if record.sequence_number == previous:
                    raise _fail_invalid(
                        f"bars: дубликат sequence_number="
                        f"{record.sequence_number} запрещён (fail-closed)")
                if record.sequence_number < previous:
                    raise _fail_invalid(
                        f"bars: нарушение порядка oldest -> newest: "
                        f"sequence_number {record.sequence_number} после "
                        f"{previous} — вход обязан быть упорядочен; "
                        f"никакой тихой пересортировки")
            previous = record.sequence_number

        if revalidated:
            oldest_sequence: Optional[int] = revalidated[0].sequence_number
            newest_sequence: Optional[int] = revalidated[-1].sequence_number
        else:
            oldest_sequence = None
            newest_sequence = None

        if min_bars_required is not None and \
                len(revalidated) < min_bars_required:
            status = HistoricalContextStatus.INSUFFICIENT_HISTORY
        else:
            status = HistoricalContextStatus.COMPLETE

        digest = canonical_sha256(_hash_payload(
            runtime_instance_id=runtime_instance_id,
            execution_run_id=execution_run_id,
            instrument_id=instrument_id,
            stream_epoch=stream_epoch,
            bound_event=bound,
            bars=tuple(revalidated),
            oldest_sequence=oldest_sequence,
            newest_sequence=newest_sequence,
            status=status,
        ))
        return HistoricalContext(
            historical_context_version=HISTORICAL_CONTEXT_V1,
            runtime_instance_id=runtime_instance_id,
            execution_run_id=execution_run_id,
            instrument_id=instrument_id,
            stream_epoch=stream_epoch,
            bound_event=bound,
            bars=tuple(revalidated),
            oldest_sequence=oldest_sequence,
            newest_sequence=newest_sequence,
            status=status,
            historical_context_sha256=digest,
            _creation_token=_FACTORY_TOKEN,
        )
