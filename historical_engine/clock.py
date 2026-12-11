# historical_engine/clock.py
# SAMSUNG V4 — NEW STRATEGY ENGINE. HISTORICAL ENGINE, TASK HE-1.
# SimulationClock — минимальные детерминированные моделируемые часы,
# продвигаемые ТОЛЬКО явно переданными историческими метками.
#
# РЕЖИМ ПРОЕКТА: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC
# EXECUTION ACTIVATION / STRATEGY LOGIC: UNCHANGED / NO THRESHOLD IS
# OPTIMIZED / NO FILTER IS INSTALLED.
#
# КОНТРАКТ (ТЗ HE-1 §5; архитектура HE-0 §4.3.C — «тонкая обёртка»):
#   1.  Начальное время ОТСУТСТВУЕТ до первого advance_to (явной
#       установки нет: единственная публичная операция — advance_to);
#       чтение current_time до инициализации — типизированный отказ.
#   2.  Время берётся ТОЛЬКО из переданного event_time.
#   3.  Продвижение только монотонное: движение назад запрещено
#       (типизированный отказ, состояние не меняется).
#   4.  Одинаковое время допустимо для нескольких событий (равенство
#       НЕ является движением назад); порядок равных событий разрешает
#       вышестоящий контракт (H.3: немонотонность — только «меньше»).
#   5.  Никаких datetime.now()/time.time()/random/monotonic — любых
#       системных часов и случайности не существует по построению;
#       проверяется AST-тестами (historical_engine/tests/test_safety.py).
#   6.  Clock НЕ создаёт RuntimeEvent.
#   7.  Clock НЕ выбирает цены.
#   8.  Clock НЕ меняет торговое состояние.
#   9.  Clock НЕ влияет на стратегические решения.
#   10. Clock ничего не хранит, кроме текущего моделируемого времени.
#
# ПАРСЕР: разбор метки выполняет ПРИНЯТЫЙ парсер H.3 parse_event_time
# (strategy_runtime.events) — его публичный контракт подходит: часы
# находятся НИЖЕ уровня нормализации данных, поэтому принимают ровно
# тот формат, который уже выдаёт HistoricalDataSource (канонический
# ISO-8601 UTC "Z"). ISO-8601 парсер НЕ дублируется (ТЗ §5).
# Метки со смещением/naive отклоняются принятым парсером как
# некорректные для этого уровня (нормализация — зона ответственности
# источника данных, ТЗ §3.3).
#
# HE-1 НЕ ДЕЛАЕТ (ТЗ §6): события, цены, позиции, исполнение,
# решения, риск, результаты прогона.
#
# БЕЗОПАСНОСТЬ: только stdlib + принятая публичная функция H.3;
# никаких сетевых/файловых/брокерских операций; никаких часов и
# случайности; окружение не читается.

from __future__ import annotations

from datetime import datetime
from typing import Optional

from strategy_runtime.events import parse_event_time

__all__ = [
    "SimulationClockError",
    "ClockNotInitializedError",
    "ClockInvalidTimeError",
    "ClockBackwardAdvanceError",
    "SimulationClock",
]


# --- типизированные ошибки HE-1 ------------------------------------------------

class SimulationClockError(Exception):
    """База типизированных ошибок SimulationClock (fail-closed)."""


class ClockNotInitializedError(SimulationClockError):
    """current_time запрошено до первого advance_to (начального нет)."""


class ClockInvalidTimeError(SimulationClockError):
    """event_time некорректен (не строка/не принятая H.3 метка UTC)."""


class ClockBackwardAdvanceError(SimulationClockError):
    """Попытка продвижения назад (состояние часов НЕ изменено)."""


# --- часы ------------------------------------------------------------------------

class SimulationClock:
    """Детерминированные моделируемые часы исторического контура (HE-1).

    Единственный источник времени — явно переданные event_time
    (исторические данные). current_time — timezone-aware datetime UTC,
    результат ПРИНЯТОГО парсера H.3 для последней переданной метки.
    Компонент не создаёт событий, не выбирает цены, не меняет торговое
    состояние и не влияет на решения (ТЗ §5, правила 6-10).
    """

    def __init__(self) -> None:
        self._current_time: Optional[datetime] = None

    # --- свойства (read-only) -------------------------------------------------

    @property
    def is_initialized(self) -> bool:
        """True после первого успешного advance_to, иначе False."""
        return self._current_time is not None

    @property
    def current_time(self) -> datetime:
        """Текущее моделируемое время (datetime UTC, из данных).

        До первого advance_to начального времени НЕ существует —
        типизированный отказ (fail-closed), а не None-значение,
        которое могло бы «тихо» протечь в потребителей.
        """
        if self._current_time is None:
            raise ClockNotInitializedError(
                "current_time: время не инициализировано — начального "
                "времени не существует до первого advance_to (ТЗ §5.1; "
                "никаких системных часов у Clock нет)")
        return self._current_time

    # --- единственная операция -------------------------------------------------

    def advance_to(self, event_time: object) -> None:
        """Монотонное продвижение к явно переданной исторической метке.

        event_time — строка ISO-8601 UTC ("Z", формат принятого парсера
        H.3). Первое успешное продвижение инициализирует часы.
        Равенство текущему мгновению допустимо (ТЗ §5.4); движение
        НАЗАД запрещено — типизированный отказ, состояние не меняется.
        Некорректная метка — типизированный отказ, состояние не меняется.
        Возвращает None; ничего кроме времени не хранит и не меняет.
        """
        if not isinstance(event_time, str) or not event_time:
            raise ClockInvalidTimeError(
                "event_time: ожидается непустая строка ISO-8601 UTC "
                f"(формат принятого парсера H.3); получено "
                f"{event_time!r}")
        try:
            parsed = parse_event_time(event_time, field_name="event_time")
        except Exception as exc:
            raise ClockInvalidTimeError(
                f"event_time: метка {event_time!r} не принята ПРИНЯТЫМ "
                f"парсером H.3 parse_event_time ({type(exc).__name__}: "
                f"{exc}); Clock принимает только уже нормализованные "
                "UTC-метки исторического набора (нормализация — "
                "зона ответственности источника данных)") from exc
        if self._current_time is not None and \
                parsed < self._current_time:
            raise ClockBackwardAdvanceError(
                f"event_time: продвижение НАЗАД запрещено (ТЗ §5.5): "
                f"передано {parsed.isoformat()}, текущее "
                f"{self._current_time.isoformat()}; состояние часов "
                "не изменено")
        # Равенство допустимо (ТЗ §5.4) — фиксируется то же мгновение.
        # parse_event_time гарантирует timezone-aware UTC (require_iso_utc).
        self._current_time = parsed
