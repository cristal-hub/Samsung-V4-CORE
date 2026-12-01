# runtime_orchestration/bar_source.py
# SAMSUNG V4 — STAGE H.5. RUNTIME ASSEMBLY & EVENT ORCHESTRATION.
# InMemoryBarSource — минимальный детерминированный источник событий из
# явно переданной последовательности баров (ТЗ H.5 §8.5).
#
# КОНТРАКТ (ТЗ §8.5):
#   * instrument_id — validate_instrument_id (H.3); привязка
#     (figi, ticker) выполняется ВЫШЕ (InstrumentDirectory), источник
#     работает в терминах instrument_id (в события figi/ticker не
#     входят);
#   * load_bars: строгая валидация КАЖДОГО бара функцией
#     validate_bar_payload (H.3); дополнительное требование: строго
#     возрастающие event_time (ISO-8601 UTC) внутри набора; пустой
#     набор -> BarSourceError; бар не «чинится» (fail-closed);
#   * events(): SESSION_STARTED (если open_session) + по BAR_CLOSED на
#     каждый бар + SESSION_ENDED (если close_session);
#     sequence_number = 1..N непрерывно ВНУТРИ данного источника
#     (поток одного инструмента/прогона/epoch); event_time = время бара
#     (из данных); payload баров — точно по схеме H.3; идентичный
#     вызов -> побитово идентичный кортеж событий;
#   * (R-3) источник НЕ управляет жизненным циклом экземпляров и НЕ
#     «подбирает» stream_epoch под текущее состояние экземпляра:
#     stream_epoch — явный аргумент конструктора.
#
# ФОРМАТ ЗАПИСИ БАРА (схема источника; единственная валидная):
#   {"event_time": "<ISO-8601 UTC>", "bar": {open, high, low, close,
#    volume}} — ровно два ключа; бар валидируется принятой
#    validate_bar_payload H.3 (events.py:137), время — принятой
#    parse_event_time H.3 (events.py:103); неизвестные/отсутствующие
#    ключи -> BarSourceError.
#
# ЗАПРЕТЫ: никаких чтений файлов/сети; никаких часов; никаких
# «поправок» OHLC/времени. Несколько источников (по одному на
# инструмент) объединяются владельцем в батч для
# SequentialEventLoop.run(...).
#
# БЕЗОПАСНОСТЬ: только stdlib; никаких сетевых/файловых/брокерских
# операций; окружение не читается.

from __future__ import annotations

from collections.abc import Sequence as _AbcSequence
from typing import Any, Mapping, Sequence

from validators.immutability import deep_freeze, jsonable_copy

from strategy_runtime.events import (
    RuntimeEvent,
    parse_event_time,
    validate_bar_payload,
)
from strategy_runtime.identity import (
    validate_execution_run_id,
    validate_instrument_id,
)
from strategy_runtime.events import RuntimeEventType

from .errors import BarSourceError

_BAR_ENTRY_KEYS = frozenset({"event_time", "bar"})


def _validate_identifier(value: object, field_name: str) -> str:
    """Валидация идентификатора принятой функцией H.3 (обёртка в
    BarSourceError с сохранением причины; маскировка запрещена)."""
    try:
        if field_name == "instrument_id":
            return validate_instrument_id(value)
        return validate_execution_run_id(value)
    except Exception as exc:
        raise BarSourceError(
            f"{field_name}: валидация принятой функцией H.3 не "
            f"пройдена ({type(exc).__name__}: {exc})") from exc


class InMemoryBarSource:
    """Детерминированный источник событий одного потока
    (instrument_id, execution_run_id, stream_epoch) из явно переданных
    баров. Без сети, без системных часов, без загрузки данных.
    """

    def __init__(self, *, instrument_id: str, execution_run_id: str,
                 stream_epoch: int = 1,
                 source: str = "in_memory_bars",
                 open_session: bool = True,
                 close_session: bool = True) -> None:
        self._instrument_id = _validate_identifier(
            instrument_id, "instrument_id")
        self._execution_run_id = _validate_identifier(
            execution_run_id, "execution_run_id")
        if isinstance(stream_epoch, bool) or \
                not isinstance(stream_epoch, int) or stream_epoch < 1:
            raise BarSourceError(
                "stream_epoch: ожидается целое число >= 1 (bool "
                f"запрещён); получено {stream_epoch!r}")
        if not isinstance(source, str) or not source.strip() or \
                len(source) > 128:
            raise BarSourceError(
                "source: ожидается непустая строка до 128 символов "
                f"(identity источника); получено {source!r}")
        if not isinstance(open_session, bool) or \
                not isinstance(close_session, bool):
            raise BarSourceError(
                "open_session/close_session: ожидается bool; получено "
                f"{open_session!r}/{close_session!r}")
        self._stream_epoch = stream_epoch
        self._source = source
        self._open_session = open_session
        self._close_session = close_session
        self._bars: "tuple[Mapping[str, Any], ...]" = ()

    # --- свойства (read-only) -------------------------------------------------------

    @property
    def instrument_id(self) -> str:
        return self._instrument_id

    @property
    def execution_run_id(self) -> str:
        return self._execution_run_id

    @property
    def stream_epoch(self) -> int:
        return self._stream_epoch

    # --- загрузка -------------------------------------------------------------------

    def load_bars(self, bars: "Sequence[Mapping[str, Any]]") -> None:
        """Строгая валидация и фиксация набора баров (fail-closed).

        Каждый элемент — {"event_time": str, "bar": {open, high, low,
        close, volume}}; бар валидируется ПРИНЯТОЙ validate_bar_payload
        H.3; время — ПРИНЯТОЙ parse_event_time H.3; дополнительное
        требование: строго возрастающие event_time внутри набора.
        Пустой набор -> BarSourceError. Бар не «чинится».
        """
        if bars is None or isinstance(bars, (str, bytes)) or \
                not isinstance(bars, _AbcSequence):
            raise BarSourceError(
                "bars: ожидается последовательность записей баров; "
                f"получено {type(bars).__name__}")
        if len(bars) == 0:
            raise BarSourceError(
                "bars: пустой набор отклонён (fail-closed, ТЗ §8.5)")
        validated: "list[Mapping[str, Any]]" = []
        previous_time = None
        for index, entry in enumerate(bars):
            where = f"bars[{index}]"
            if not isinstance(entry, Mapping):
                raise BarSourceError(
                    f"{where}: ожидается отображение "
                    f"{{'event_time': str, 'bar': {...}}}; получено "
                    f"{type(entry).__name__}")
            unknown = sorted(set(entry.keys()) - _BAR_ENTRY_KEYS)
            if unknown:
                raise BarSourceError(
                    f"{where}: неизвестные ключи записи бара "
                    f"(fail-closed): {', '.join(unknown)}")
            for key in sorted(_BAR_ENTRY_KEYS):
                if key not in entry:
                    raise BarSourceError(
                        f"{where}: отсутствует '{key}'")
            # Время бара: ПРИНЯТАЯ функция H.3 (ISO-8601 UTC; отказ
            # невалидного формата — BarSourceError, не «починка»).
            try:
                parsed = parse_event_time(entry["event_time"],
                                          field_name=f"{where}.event_time")
            except Exception as exc:
                raise BarSourceError(
                    f"{where}.event_time: валидация ПРИНЯТОЙ функцией "
                    f"H.3 parse_event_time не пройдена "
                    f"({type(exc).__name__}: {exc})") from exc
            # Свеча: ПРИНЯТАЯ функция H.3 validate_bar_payload
            # (структура, конечность, OHLC-геометрия).
            try:
                validate_bar_payload(entry["bar"],
                                     where=f"{where}.bar")
            except Exception as exc:
                raise BarSourceError(
                    f"{where}.bar: валидация ПРИНЯТОЙ функцией H.3 "
                    f"validate_bar_payload не пройдена "
                    f"({type(exc).__name__}: {exc})") from exc
            if previous_time is not None and parsed <= previous_time:
                raise BarSourceError(
                    f"{where}.event_time: метка {entry['event_time']!r} "
                    "не СТРОГО возрастает относительно предыдущего бара "
                    "(fail-closed, ТЗ §8.5)")
            previous_time = parsed
            validated.append(deep_freeze({
                "event_time": entry["event_time"],
                "bar": dict(entry["bar"]),
            }))
        self._bars = tuple(validated)

    # --- сборка событий ---------------------------------------------------------------

    def _make_event_id(self, sequence_number: int,
                       event_type: RuntimeEventType) -> str:
        """Детерминированный event_id потока источника.

        Схема: '<type>-<seq:06d>-<hash16>', где hash16 — SHA-256
        инструментальной идентичности потока (instrument_id,
        execution_run_id, stream_epoch). Детерминирован, не зависит от
        системного времени; длина ограничена (суммарно <= 128 символов
        при любых валидных instrument_id/execution_run_id).
        """
        import hashlib
        identity = "|".join((
            self._instrument_id, self._execution_run_id,
            str(self._stream_epoch)))
        digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16]
        return f"{event_type.value.lower()}-{sequence_number:06d}-{digest}"

    def events(self) -> "tuple[RuntimeEvent, ...]":
        """SESSION_STARTED (если open_session) + BAR_CLOSED на каждый
        бар + SESSION_ENDED (если close_session); sequence_number =
        1..N непрерывно внутри данного источника; event_time = время
        бара (SESSION_STARTED — время первого бара; SESSION_ENDED —
        время последнего бара: детерминированно ИЗ ДАННЫХ, без часов;
        равенство меток легально по контракту H.3, events.py:47-48).
        Идентичный вызов -> побитово идентичный кортеж событий.
        """
        if not self._bars:
            raise BarSourceError(
                "events: набор баров не загружен (fail-closed: "
                "неявная сборка пустого потока запрещена)")
        plan: "list[tuple[RuntimeEventType, str | None, int]]" = []
        total = len(self._bars) \
            + (1 if self._open_session else 0) \
            + (1 if self._close_session else 0)
        sequence = 0
        if self._open_session:
            sequence += 1
            plan.append((RuntimeEventType.SESSION_STARTED,
                         self._bars[0]["event_time"], sequence))
        for bar_entry in self._bars:
            sequence += 1
            plan.append((RuntimeEventType.BAR_CLOSED,
                         bar_entry["event_time"], sequence))
        if self._close_session:
            sequence += 1
            plan.append((RuntimeEventType.SESSION_ENDED,
                         self._bars[-1]["event_time"], sequence))
        if sequence != total:
            raise BarSourceError(
                f"events: внутренняя ошибка нумерации ({sequence} != "
                f"{total}); сборка прервана (fail-closed)")

        produced: "list[RuntimeEvent]" = []
        for event_type, event_time, sequence_number in plan:
            if event_type is RuntimeEventType.BAR_CLOSED:
                bar_entry = self._bars[sequence_number
                                       - (1 if self._open_session else 0)
                                       - 1]
                payload = {"bar": jsonable_copy(bar_entry["bar"])}
            else:
                payload = {}
            produced.append(RuntimeEvent.from_mapping({
                "event_id": self._make_event_id(sequence_number,
                                                event_type),
                "event_type": event_type.value,
                "instrument_id": self._instrument_id,
                "event_time": event_time,
                "sequence_number": sequence_number,
                "payload": payload,
                "source": self._source,
                "execution_run_id": self._execution_run_id,
                "stream_epoch": self._stream_epoch,
            }))
        return tuple(produced)

    def bar_count(self) -> int:
        """Число загруженных баров (диагностика владельца)."""
        return len(self._bars)

    def loaded_bars(self) -> "tuple[Mapping[str, Any], ...]":
        """deep-frozen снимок загруженных баров (read-only; запись в
        любой уровень -> TypeError/AttributeError)."""
        return self._bars
