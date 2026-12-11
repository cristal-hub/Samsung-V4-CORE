# historical_engine/event_driver.py
# SAMSUNG V4 — NEW STRATEGY ENGINE. HISTORICAL ENGINE, TASK HE-2
# (+ TARGETED CORRECTION HE-2-A: fail-closed runtime delivery,
# canonical FIGI tie-breaker). HistoricalEventDriver — транспорт
# исторических событий закрытия свечей в СУЩЕСТВУЮЩИЙ runtime (H3
# RuntimeEvent / BAR_CLOSED через штатные публичные компоненты H.5).
#
# РЕЖИМ ПРОЕКТА: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC
# EXECUTION ACTIVATION / STRATEGY LOGIC: UNCHANGED / NO THRESHOLD IS
# OPTIMIZED / NO FILTER IS INSTALLED.
#
# НАЗНАЧЕНИЕ (ТЗ HE-2 §1):
#   1. Принимает уже загруженный и проверенный HistoricalDataset (HE-1)
#      — БЕЗ повторного чтения CSV и без собственного формата баров;
#   2. последовательно организует исторические бары по времени;
#   3. продвигает SimulationClock (HE-1) ИСКЛЮЧИТЕЛЬНО по историческому
#      времени — для каждого события часы соответствуют времени именно
#      этого события;
#   4. формирует и передаёт события BAR_CLOSED в существующий runtime
#      через его действующий контракт RuntimeEvent (H.3 events.py) и
#      штатный источник InMemoryBarSource (H.5 bar_source.py);
#   5. обеспечивает воспроизводимый порядок событий при повторном
#      запуске на одинаковом наборе данных.
#
# ЧТО ЭТО НЕ (ТЗ §2/§11): НЕ торговая стратегия, НЕ движок исполнения;
# никаких TICK/ORDER/ORDER_FILLED/искусственных сделок; никаких
# изменений H2–H7.5 API; никаких приватных путей и monkeypatch;
# никакой persistence/resume/checkpoint (каждый запуск — отдельный
# запуск с новым состоянием driver и clock).
#
# ПОРЯДОК СОБЫТИЙ (ТЗ HE-2 §5 + КОРРЕКЦИЯ HE-2-A §5; ЯВНО
# ЗАДОКУМЕНТИРОВАННОЕ ПРАВИЛО):
#   единый поток всех инструментов упорядочивается ключом
#       (event_time как мгновение UTC, FIGI лексикографически),
#   оба компонента детерминированы:
#     * event_time — ПРИНЯТАЯ функция H.3 parse_event_time (мгновение,
#       независимое от точности долей секунды канонической строки);
#     * FIGI — каноническая идентичность инструмента, полученная из
#       ПРОВЕРЕННОЙ штатной привязки HistoricalDataset ↔
#       InstrumentDirectory (поток собирается только после успешного
#       require_instrument_id(figi, ticker)); FIGI НЕ выводится из
#       имени файла и не берётся из порядка подачи spec'ов.
#   КОРРЕКЦИЯ HE-2-A: tie-breaker восстановлен на FIGI (было
#   instrument_id — несогласованное отклонение). Основание прежней
#   правки («runtime сам переупорядочит по instrument_id») не
#   действует: драйвер передаёт события ОТЕЛЬНЫМИ ПОСЛЕДОВАТЕЛЬНЫМИ
#   синглтон-вызовами sink, поэтому runtime НЕ получает общего набора
#   равновременных событий разных инструментов и НЕ выполняет
#   межинструментальную сортировку сам — порядок драйвера и есть
#   нормативный порядок обработки. Для tie-breaker НЕ используются:
#   ticker, UID, instrument_id, порядок исходного списка файлов,
#   порядок обхода словаря, порядок поступления инструментов в
#   dataset, случайность, системное время. instrument_id остаётся в
#   составе каждого события (контракт RuntimeEvent) и в отчёте
#   доставки, но НЕ участвует в сортировке.
#
# ПОСЛЕДОВАТЕЛЬНОСТЬ И АТОМАРНОСТЬ (ТЗ §5): события передаются в
# runtime ПО ОДНОМУ (синглтон-батч на вызов sink) строго друг за
# другом; события с одинаковым event_time разных инструментов
# обрабатываются runtime ПОСЛЕДОВАТЕЛЬНО. Никакой гарантии атомарной
# обработки нескольких инструментов в один момент времени НЕ
# заявляется — её не предоставляет и существующий runtime
# (SequentialEventLoop — единица ПОРЯДКА, не атомарности).
#
# ШТАТНЫЕ КОМПОНЕНТЫ (переиспользованы, не скопированы):
#   * InMemoryBarSource (runtime_orchestration.bar_source) — штатный
#     источник событий потока; строгая валидация баров ПРИНЯТОЙ
#     validate_bar_payload H.3; требования строгого возрастания
#     event_time ВНУТРИ потока удовлетворяются контрактом HE-1
#     (HistoricalDataset хранит бары каждого файла в проверенной
#     строго возрастающей хронологии);
#   * RuntimeEvent.from_mapping / RuntimeEventType.BAR_CLOSED (H.3);
#   * parse_event_time (H.3);
#   * validate_execution_run_id (H.3 identity);
#   * InstrumentDirectory (H.5 instrument_directory);
#   * SimulationClock (HE-1 clock.py).
#   Второго источника баров, альтернативных DecisionEngine/RiskGate/
#   ExecutionEngine, копий H3 runtime НЕ создаётся.
#
# ИНТЕГРАЦИЯ С RUNTIME (ТЗ §8 + КОРРЕКЦИЯ HE-2-A §4): sink —
# ЕДИНСТВЕННАЯ точка доставки; контракт sink: вызываемый объект,
# принимающий РОВНО ОДИН позиционный аргумент — последовательность
# RuntimeEvent (синглтон-кортеж), и либо выполняющий доставку, либо
# выбрасывающий исключение. Совместимые штатные точки входа (выбор за
# владельцем):
#   * ExecutionCompositionRoot.run (H.5/virtual_execution composition;
#     mode по умолчанию "interleaved" — штатный режим драйвера;
#     ExecutionConfig.execution_enabled по умолчанию False — драйвер
#     НИКОГДА не включает исполнение сам);
#   * SequentialEventLoop.run (H.5 event_loop) — единица порядка
#     runtime.
# КОРРЕКЦИЯ HE-2-A (fail-closed delivery): успешный ВОЗВРАТ из sink —
# НЕ доказательство успешной ОБРАБОТКИ события. Драйвер различает
# три стадии: (1) событие передано sink; (2) sink принял событие
# (вызов вернулся без исключения); (3) runtime ОБРАБОТАЛ событие
# без отказа. Возвращаемое значение sink проверяется ПО СУЩЕСТВУЮЩИМ
# публичным контрактам runtime (никаких выдуманных полей, никаких
# приватных API):
#   * None — простой sink (например, тестовый recording sink):
#     сохраняется семантика приёма HE-2 (допустимые пользовательские
#     sink-адаптеры не ломаются);
#   * EventLoopResult (H.5 event_loop.py:90-98) — отказ при
#     failed_count > 0 / has_failures / пустых исходах; reason_code
#     каждого исхода — закрытый словарь DispatchOutcome
#     (dispatcher.py:65-86; REASON_CODE_OK="OK"); закрытый словарь REASON_CODES — dispatcher.py;
#   * ExecutionEngineResult (H.7.5 models.py:613-629) — отказ при
#     halted или при отсутствии event_id события в delivered;
#   * любой иной объект — семантика приёма HE-2 (результат не
#     интерпретируется; исходы обработки остаются отчётностью
#     runtime).
# Отрицательный результат обработки = fail-closed: остановка потока,
# следующие события НЕ передаются, автоматических повторов нет,
# статус DELIVERED НЕ выставляется, отчёт честно фиксирует
# STOPPED_RUNTIME_REJECTION + отклонённое событие и reason_code'ы
# (типизированная ошибка EventDriverRuntimeRejectionError).
# Отказом ДОСТАВКИ по-прежнему считается и исключение, выброшенное
# sink'ом (STOPPED_DELIVERY_ERROR).
#
# ОШИБКИ (ТЗ §9): типизированные (класс EventDriverError и подклассы,
# стиль HE-1); любые ошибки — fail-closed: поток останавливается,
# частичный отчёт доставки фиксируется, повторная доставка НЕ
# выполняется, ложного статуса COMPLETE не существует. Никакие
# существующие error-контракты H2–H7.5 не изменяются.
#
# БЕЗОПАСНОСТЬ: только stdlib + принятые публичные API (HE-1, H.3,
# H.5); никаких сетевых/файловых/брокерских операций; никаких
# системных часов, случайности, таймеров, потоков; окружение не
# читается (проверяется AST-тестом historical_engine/tests/
# test_event_driver_safety.py).

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional, Sequence, Tuple

from historical_engine.clock import (
    SimulationClock,
    SimulationClockError,
)
from historical_engine.data_source import (
    HistoricalBar,
    HistoricalDataset,
)
from runtime_orchestration.bar_source import InMemoryBarSource
from runtime_orchestration.dispatcher import REASON_CODE_OK
from runtime_orchestration.errors import BarSourceError
from runtime_orchestration.event_loop import EventLoopResult
from runtime_orchestration.instrument_directory import InstrumentDirectory
from strategy_runtime.events import (
    RuntimeEvent,
    RuntimeEventType,
    parse_event_time,
)
from strategy_runtime.identity import validate_execution_run_id
from virtual_execution.models import ExecutionEngineResult

__all__ = [
    "EventDriverError",
    "EventDriverInputError",
    "EventDriverStateError",
    "EventDriverOrderError",
    "EventDriverClockError",
    "EventDriverEventError",
    "EventDriverDeliveryError",
    "EventDriverRuntimeRejectionError",
    "DeliveryRecord",
    "DeliveryReport",
    "HistoricalEventDriver",
]


# --- типизированные ошибки HE-2 -------------------------------------------------

class EventDriverError(Exception):
    """База типизированных ошибок HistoricalEventDriver (fail-closed)."""


class EventDriverInputError(EventDriverError):
    """Вход не соответствует контракту (dataset/clock/sink/привязки/ID)."""


class EventDriverStateError(EventDriverError):
    """Повторный run() на том же экземпляре или чтение отчёта до запуска
    (каждый запуск — отдельный запуск с новым состоянием, ТЗ §10)."""


class EventDriverOrderError(EventDriverError):
    """Нарушение детерминированного временного порядка (fail-closed до
    доставки; никакой пересортировки «молчком» не выполняется)."""


class EventDriverClockError(EventDriverError):
    """SimulationClock не смог продвинуться к времени события
    (событие НЕ передано в runtime)."""


class EventDriverEventError(EventDriverError):
    """Ошибка сборки RuntimeEvent штатным источником
    (InMemoryBarSource/H.3) — некорректные данные отклонены, а не
    «починены»."""


class EventDriverDeliveryError(EventDriverError):
    """Sink (существующая точка входа runtime) выбросил исключение при
    доставке события. Повтор НЕ выполняется; поток остановлен."""

    def __init__(self, message: str, *, event_id: Optional[str] = None,
                 index: Optional[int] = None) -> None:
        super().__init__(message)
        self.event_id = event_id
        self.index = index


class EventDriverRuntimeRejectionError(EventDriverError):
    """Runtime вернул ОТРИЦАТЕЛЬНЫЙ результат обработки события по
    своему штатному публичному контракту (DispatchOutcome.reason_code
    != "OK", EventLoopResult.has_failures / failed_count > 0 /
    пустые исходы, ExecutionEngineResult.halted или отсутствие
    event_id в delivered). Событие передано sink, НО обработано с
    отказом: fail-closed — поток остановлен, следующие события не
    передаются, автоматических повторов нет, DELIVERED не
    выставляется (коррекция HE-2-A §4)."""

    def __init__(self, message: str, *,
                 reason_codes: Tuple[str, ...] = (),
                 event_id: Optional[str] = None,
                 index: Optional[int] = None) -> None:
        super().__init__(message)
        self.reason_codes = tuple(reason_codes)
        self.event_id = event_id
        self.index = index


# --- записи отчёта доставки ------------------------------------------------------

@dataclass(frozen=True)
class DeliveryRecord:
    """Неизменяемая запись доставки ОДНОГО события (только данные)."""

    index: int
    event_id: str
    event_type: str
    figi: str
    ticker: str
    instrument_id: str
    event_time: str
    sequence_number: int
    stream_epoch: int
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass(frozen=True)
class DeliveryReport:
    """Неизменяемый итоговый отчёт доставки (ТЗ §10: одинаков для
    одинаковых dataset+конфигурации). Не содержит системного времени,
    случайных идентификаторов и путей файловой системы.
    """

    status: str                    # "DELIVERED" | "STOPPED_CLOCK_ERROR" |
                                   # "STOPPED_DELIVERY_ERROR" |
                                   # "STOPPED_RUNTIME_REJECTION" (HE-2-A)
    dataset_sha256: str
    bindings: Tuple[str, ...]      # "figi|ticker|instrument_id" отсортировано
    execution_run_id: str
    stream_epoch: int
    source_label: str
    ordering_rule: str
    prepared_event_count: int
    delivered_count: int           # события, обработанные runtime БЕЗ
                                   # отказа (передано+принято+обработано)
    first_event_time: Optional[str]
    last_event_time: Optional[str]
    clock_final_time: Optional[str]
    stop_error: Optional[str]
    rejected_event_id: Optional[str]      # HE-2-A: отклонённое событие
    rejected_reason_codes: Tuple[str, ...]  # HE-2-A: reason_code'ы runtime
    events: Tuple[DeliveryRecord, ...]


# --- драйвер ----------------------------------------------------------------------

class HistoricalEventDriver:
    """Транспорт исторических событий BAR_CLOSED в существующий runtime
    (ТЗ HE-2 §1). Компонент не содержит торговой логики: он упорядочивает
    уже проверенные бары HE-1, продвигает SimulationClock и передаёт
    события через штатный источник InMemoryBarSource в sink владельца.

    Один экземпляр допускает РОВНО ОДИН запуск run() (ТЗ §10: каждый
    запуск — отдельный запуск с новым состоянием driver и clock).
    """

    def __init__(self, *, dataset: Any, clock: Any, runtime_sink: Any,
                 instrument_directory: Any, execution_run_id: str,
                 stream_epoch: int = 1,
                 source_label: str = "historical_event_driver") -> None:
        """Все зависимости — явные, владелец (прецедент composition root).

        dataset — HistoricalDataset HE-1 (принимается БЕЗ изменений);
        clock — SimulationClock HE-1; runtime_sink — штатная точка входа
        runtime (см. докстринг класса); instrument_directory —
        InstrumentDirectory H.5 со связками (figi, ticker) ->
        instrument_id для ВСЕХ инструментов набора; execution_run_id —
        snake_case идентификатор прогона (владелец; детерминированный);
        stream_epoch >= 1; source_label — identity источника в событиях.

        Сессионные события InMemoryBarSource (SESSION_STARTED/ENDED) НЕ
        используются: HE-2 формирует и передаёт ТОЛЬКО события закрытия
        свечей (ТЗ §7) — источник собирается с open_session=False и
        close_session=False (штатные параметры, минимальная поверхность).
        """
        # --- dataset: контракт HE-1 --------------------------------------
        if not isinstance(dataset, HistoricalDataset):
            raise EventDriverInputError(
                "dataset: ожидается HistoricalDataset (принятая поставка "
                f"HE-1); получено {type(dataset).__name__}")
        if dataset.manifest.total_bar_count < 1:
            raise EventDriverInputError(
                "dataset: набор не содержит баров (fail-closed: пустой "
                "исторический прогон не запускается, ТЗ §9)")
        # Детерминированная идентичность набора — manifest HE-1
        # (dataset_sha256, канонический хеш содержимого; ТЗ §10).
        self._dataset_sha256: str = dataset.manifest.dataset_sha256
        # --- clock ---------------------------------------------------------
        if not isinstance(clock, SimulationClock):
            raise EventDriverInputError(
                "clock: ожидается SimulationClock (поставкка HE-1); "
                f"получено {type(clock).__name__}")
        # --- sink -----------------------------------------------------------
        if not callable(runtime_sink):
            raise EventDriverInputError(
                "runtime_sink: ожидается вызываемая штатная точка входа "
                "runtime (например ExecutionCompositionRoot.run или "
                "SequentialEventLoop.run; один позиционный аргумент — "
                "последовательность RuntimeEvent)")
        # --- directory и привязки -------------------------------------------
        if not isinstance(instrument_directory, InstrumentDirectory):
            raise EventDriverInputError(
                "instrument_directory: ожидается InstrumentDirectory "
                f"(H.5, штатная привязка); получено "
                f"{type(instrument_directory).__name__}")
        # --- идентичность прогона --------------------------------------------
        try:
            validated_run_id = validate_execution_run_id(execution_run_id)
        except Exception as exc:
            raise EventDriverInputError(
                f"execution_run_id: валидация ПРИНЯТОЙ функцией H.3 "
                f"validate_execution_run_id не пройдена ({exc})") from exc
        if isinstance(stream_epoch, bool) or \
                not isinstance(stream_epoch, int) or stream_epoch < 1:
            raise EventDriverInputError(
                "stream_epoch: ожидается целое число >= 1 (bool "
                f"запрещён); получено {stream_epoch!r}")
        if not isinstance(source_label, str) or not source_label.strip() \
                or len(source_label) > 128:
            raise EventDriverInputError(
                "source_label: ожидается непустая строка до 128 символов; "
                f"получено {source_label!r}")

        self._clock = clock
        self._runtime_sink = runtime_sink
        self._execution_run_id = validated_run_id
        self._stream_epoch = stream_epoch
        self._source_label = source_label
        self._run_started = False
        self._report: Optional[DeliveryReport] = None

        # --- план событий (детерминированная сборка при создании) -----------
        self._plan: Tuple[Tuple[Any, DeliveryRecord], ...] = ()
        self._bindings: Tuple[str, ...] = ()
        self._build_plan(dataset, instrument_directory)

    # --- сборка плана (детерминированная; никаких мутаций данных) --------

    def _build_plan(self, dataset: HistoricalDataset,
                    directory: InstrumentDirectory) -> None:
        """Сборка плана доставки из HistoricalDataset (ТЗ §4/§5 + §5.2
        коррекции HE-2-A).

        Бары НЕ изменяются и НЕ пересортировываются на уровне данных:
        поток каждого инструмента собирается штатным InMemoryBarSource
        из баров HE-1 в их проверенной файловой хронологии; глобальный
        порядок — слияние потоков по каноническому ключу
        (event_time, FIGI): FIGI берётся ТОЛЬКО из ПРОВЕРЕННОЙ штатной
        привязки (figi, ticker) -> instrument_id (InstrumentDirectory):
        поток включается в план только после успешного
        require_instrument_id, поэтому figi записи — идентичность
        привязки, а не вывод из имени файла.
        """
        instrument_ids_by_figi: "dict[str, str]" = {}
        collected: "list[tuple[Any, DeliveryRecord]]" = []
        for figi in dataset.instrument_figis():
            bars = dataset.bars(figi)
            if not bars:
                raise EventDriverInputError(
                    f"dataset: инструмент {figi!r} не содержит баров "
                    "(fail-closed)")
            # ticker всего потока — из баров HE-1 (консистентность
            # проверяется защитно; HE-1 фиксирует ticker из spec).
            tickers = {bar.ticker for bar in bars}
            if len(tickers) != 1:
                raise EventDriverInputError(
                    f"dataset: инструмент {figi!r} несёт несколько "
                    f"ticker ({sorted(tickers)!r}) — контракт HE-1 "
                    "нарушен (fail-closed)")
            ticker = bars[0].ticker
            try:
                instrument_id = directory.require_instrument_id(
                    figi, ticker)
            except Exception as exc:
                raise EventDriverInputError(
                    f"привязка: (figi={figi!r}, ticker={ticker!r}) не "
                    f"разрешена InstrumentDirectory ({exc}); все "
                    "инструменты набора обязаны иметь явную штатную "
                    "привязку владельца") from exc
            if instrument_id in instrument_ids_by_figi.values():
                raise EventDriverInputError(
                    f"привязка: instrument_id {instrument_id!r} уже "
                    "привязан к другому figi набора (fail-closed: "
                    "потоки одного instrument_id смешивать запрещено)")
            instrument_ids_by_figi[figi] = instrument_id
            collected.extend(
                self._stream_events(bars, figi, ticker, instrument_id))
        if not collected:
            raise EventDriverInputError(
                "dataset: не собрано ни одного события BAR_CLOSED "
                "(fail-closed)")
        # Глобальный порядок (ТЗ HE-2 §5 + §5.2 коррекции HE-2-A):
        # (event_time как мгновение, FIGI лексикографически). FIGI —
        # из проверенной привязки (item[1].figi — идентичность потока,
        # включённого после успешного require_instrument_id).
        # Сортировка — чистая функция содержимого; никакого порядка
        # обхода словаря/файловой системы, никакой случайности.
        try:
            collected.sort(
                key=lambda item: (parse_event_time(
                    item[0].event_time,
                    field_name="plan.event_time"), item[1].figi))
        except Exception as exc:
            raise EventDriverOrderError(
                f"план: некорректная метка event_time в собранных "
                f"событиях ({exc}); данные HE-1 обязаны нести "
                "канонические UTC-метки (fail-closed)") from exc
        # Защитная верификация глобальной монотонности времени
        # (fail-closed ДО доставки; равенство допустимо, назад — нет).
        previous_time = None
        for event, _record in collected:
            parsed = parse_event_time(event.event_time,
                                      field_name="plan.event_time")
            if previous_time is not None and parsed < previous_time:
                raise EventDriverOrderError(
                    f"план: событие {event.event_id!r} с event_time "
                    f"{event.event_time!r} нарушает монотонность "
                    f"({parsed.isoformat()} < "
                    f"{previous_time.isoformat()}); пересортировка "
                    "запрещена (fail-closed)")
            previous_time = parsed
        self._plan = tuple(collected)
        self._bindings = tuple(
            f"{figi}|{self._figi_ticker(dataset, figi)}|"
            f"{instrument_ids_by_figi[figi]}"
            for figi in sorted(instrument_ids_by_figi))

    def _figi_ticker(self, dataset: HistoricalDataset, figi: str) -> str:
        bars = dataset.bars(figi)
        return bars[0].ticker if bars else ""

    def _stream_events(self, bars: "Sequence[HistoricalBar]", figi: str,
                       ticker: str, instrument_id: str
                       ) -> "list[tuple[Any, DeliveryRecord]]":
        """События BAR_CLOSED одного потока штатным InMemoryBarSource.

        Форма записи бара — РОВНО HistoricalBar.to_bar_entry() HE-1
        ({"event_time": str, "bar": {OHLCV}}), принятая load_bars.
        Никакой дублирующей логики сборки событий не создаётся.
        """
        source = InMemoryBarSource(
            instrument_id=instrument_id,
            execution_run_id=self._execution_run_id,
            stream_epoch=self._stream_epoch,
            source=self._source_label,
            open_session=False,
            close_session=False)
        try:
            source.load_bars([bar.to_bar_entry() for bar in bars])
            events = source.events()
        except BarSourceError as exc:
            raise EventDriverEventError(
                f"поток {figi!r}/{instrument_id!r}: штатный источник "
                f"InMemoryBarSource отклонил данные ({exc}); бары не "
                "«чинятся» (fail-closed)") from exc
        result: "list[tuple[Any, DeliveryRecord]]" = []
        for event in events:
            if event.event_type is not RuntimeEventType.BAR_CLOSED:
                continue
            bar = event.payload["bar"]
            result.append((event, DeliveryRecord(
                index=-1,  # присваивается при финализации плана
                event_id=event.event_id,
                event_type=event.event_type.value,
                figi=figi,
                ticker=ticker,
                instrument_id=instrument_id,
                event_time=event.event_time,
                sequence_number=event.sequence_number,
                stream_epoch=event.stream_epoch,
                open=bar["open"], high=bar["high"], low=bar["low"],
                close=bar["close"], volume=bar["volume"],
            )))
        if not result:
            raise EventDriverEventError(
                f"поток {figi!r}/{instrument_id!r}: штатный источник не "
                "собрал ни одного события BAR_CLOSED (fail-closed)")
        # Финализация индексов ПОСЛЕ глобальной сортировки невозможна
        # здесь — индекс присваивается в _finalize_plan_indices().
        return result

    # --- запуск (РОВНО ОДИН на экземпляр) --------------------------------

    def run(self) -> DeliveryReport:
        """Последовательная доставка плана в runtime (ТЗ §6-§9).

        Для каждого события по порядку:
          1. SimulationClock продвигается к event_time ИМЕННО этого
             события (ClockError -> fail-closed, событие НЕ передаётся);
          2. событие передаётся sink'у ОДНИМ синглтон-кортежем (отказ
             sink -> fail-closed, повтор НЕ выполняется);
          3. возвращённый sink'ом результат штатного runtime
             проверяется по СУЩЕСТВУЮЩЕМУ публичному контракту
             (коррекция HE-2-A: успешный возврат — НЕ доказательство
             успешной обработки; EventLoopResult/ExecutionEngineResult
             с отказом -> STOPPED_RUNTIME_REJECTION, следующие события
             НЕ передаются, повторов нет);
          4. событие фиксируется в отчёте как доставленное ТОЛЬКО при
             успешной обработке runtime.
        Любая остановка фиксируется в отчёте честным status (никакого
        ложного COMPLETE); исключение пробрасывается владельцу.
        """
        if self._run_started:
            raise EventDriverStateError(
                "run: повторный запуск на том же экземпляре запрещён "
                "(ТЗ §10: каждый запуск — отдельный запуск с новым "
                "состоянием driver и clock; повторная доставка события "
                "нарушает контракт)")
        self._run_started = True

        records: "list[DeliveryRecord]" = []
        status = "DELIVERED"
        stop_error: Optional[str] = None
        rejected_event_id: Optional[str] = None
        rejected_reason_codes: Tuple[str, ...] = ()
        try:
            for index, (event, record) in enumerate(self._plan):
                # 1) часы — время именно этого события (ТЗ §6).
                try:
                    self._clock.advance_to(event.event_time)
                except SimulationClockError as exc:
                    status = "STOPPED_CLOCK_ERROR"
                    stop_error = (
                        f"событие {event.event_id!r} (index {index}): "
                        f"SimulationClock отказал ({exc}); событие НЕ "
                        "передано в runtime")
                    raise EventDriverClockError(stop_error) from exc
                # 2) доставка — РОВНО ОДНА попытка, без повторов.
                try:
                    sink_result = self._runtime_sink((event,))
                except Exception as exc:
                    status = "STOPPED_DELIVERY_ERROR"
                    stop_error = (
                        f"событие {event.event_id!r} (index {index}): "
                        f"runtime sink отказал "
                        f"({type(exc).__name__}: {exc}); поток "
                        "остановлен, повтор не выполняется")
                    raise EventDriverDeliveryError(
                        stop_error, event_id=event.event_id,
                        index=index) from exc
                # 3) КОРРЕКЦИЯ HE-2-A: результат штатного runtime
                #    проверяется по его публичному контракту. Отсутствие
                #    исключения НЕ эквивалентно успешной обработке.
                reason_codes = self._runtime_result_rejections(
                    sink_result, event)
                if reason_codes:
                    status = "STOPPED_RUNTIME_REJECTION"
                    rejected_event_id = event.event_id
                    rejected_reason_codes = reason_codes
                    stop_error = (
                        f"событие {event.event_id!r} (index {index}): "
                        f"runtime вернул отрицательный результат "
                        f"обработки (reason_code={'/'.join(reason_codes)}"
                        f"); поток остановлен, следующие события не "
                        "передаются, повтор не выполняется")
                    raise EventDriverRuntimeRejectionError(
                        stop_error, reason_codes=reason_codes,
                        event_id=event.event_id, index=index)
                # 4) запись — ТОЛЬКО после подтверждения обработки.
                records.append(DeliveryRecord(
                    index=index, event_id=event.event_id,
                    event_type=event.event_type.value,
                    figi=record.figi, ticker=record.ticker,
                    instrument_id=record.instrument_id,
                    event_time=event.event_time,
                    sequence_number=record.sequence_number,
                    stream_epoch=record.stream_epoch,
                    open=record.open, high=record.high,
                    low=record.low, close=record.close,
                    volume=record.volume))
        except EventDriverError:
            self._finalize_report(records, status, stop_error,
                                  rejected_event_id,
                                  rejected_reason_codes)
            raise
        self._finalize_report(records, status, stop_error,
                              rejected_event_id, rejected_reason_codes)
        return self._report

    def _runtime_result_rejections(
            self, sink_result: Any, event: RuntimeEvent
    ) -> "Tuple[str, ...]":
        """Проверка результата штатного runtime ПО СУЩЕСТВУЮЩЕМУ
        публичному контракту (HE-2-A §4.2; никаких выдуманных полей и
        приватных API). Возвращает кортеж reason_code'ов отказа; пустой
        кортеж — обработка без отказа.

        * None — простой sink (семантика приёма HE-2 сохранена);
        * EventLoopResult (H.5 event_loop.py:90-98) — отказ при
          has_failures / failed_count > 0 / пустых исходах
          (reason_code DispatchOutcome, закрытый словарь errors.py);
        * ExecutionEngineResult (H.7.5 models.py:613-629) — отказ при
          halted или при отсутствии event_id события в delivered
          (halt_reason включается в reason_codes);
        * иной объект — семантика приёма HE-2 (результат не
          интерпретируется).
        """
        if sink_result is None:
            return ()
        if isinstance(sink_result, EventLoopResult):
            outcomes = tuple(sink_result.outcomes)
            if len(outcomes) != 1:
                return (
                    f"EXPECTED_SINGLE_OUTCOME_GOT_{len(outcomes)}",)
            if sink_result.has_failures or sink_result.failed_count > 0 \
                    or outcomes[0].reason_code != REASON_CODE_OK:
                return (outcomes[0].reason_code,)
            return ()
        if isinstance(sink_result, ExecutionEngineResult):
            rejections: "list[str]" = []
            if sink_result.halted:
                rejections.append(
                    f"EXECUTION_HALTED:{sink_result.halt_reason}")
            if event.event_id not in sink_result.delivered:
                rejections.append("EVENT_NOT_IN_DELIVERED")
            return tuple(rejections)
        return ()

    # --- отчёт --------------------------------------------------------------

    @property
    def report(self) -> DeliveryReport:
        """Отчёт доставки (после run(); до запуска — типизированный
        отказ: отчёта не существует, пока доставка не выполнялась)."""
        if self._report is None:
            raise EventDriverStateError(
                "report: доставка не выполнялась (запустите run(); "
                "отчёта до запуска не существует — fail-closed)")
        return self._report

    @property
    def prepared_event_count(self) -> int:
        """Число собранных событий BAR_CLOSED (диагностика владельца)."""
        return len(self._plan)

    @property
    def bindings(self) -> Tuple[str, ...]:
        """Привязки набора "figi|ticker|instrument_id" (отсортировано)."""
        return self._bindings

    def _finalize_report(self, records: "list[DeliveryRecord]",
                         status: str, stop_error: Optional[str],
                         rejected_event_id: Optional[str] = None,
                         rejected_reason_codes: Tuple[str, ...] = ()
                         ) -> None:
        if self._report is not None:
            raise EventDriverStateError(
                "internal: отчёт уже финализирован (fail-closed)")
        delivered_count = len(records)
        first_time = records[0].event_time if records else None
        last_time = records[-1].event_time if records else None
        clock_final: Optional[str]
        if self._clock.is_initialized:
            clock_final = self._clock.current_time.isoformat()
        else:
            clock_final = None
        self._report = DeliveryReport(
            status=status,
            dataset_sha256=self._dataset_sha256,
            bindings=self._bindings,
            execution_run_id=self._execution_run_id,
            stream_epoch=self._stream_epoch,
            source_label=self._source_label,
            ordering_rule=self._ordering_rule,
            prepared_event_count=len(self._plan),
            delivered_count=delivered_count,
            first_event_time=first_time,
            last_event_time=last_time,
            clock_final_time=clock_final,
            stop_error=stop_error,
            rejected_event_id=rejected_event_id,
            rejected_reason_codes=rejected_reason_codes,
            events=tuple(records))

    _ordering_rule: str = (
        "(parse_event_time(event_time), figi); при равном event_time — "
        "лексикографический FIGI из ПРОВЕРЕННОЙ штатной привязки "
        "HistoricalDataset <-> InstrumentDirectory (коррекция HE-2-A); "
        "tie-breaker НЕ использует ticker/UID/instrument_id/порядок "
        "файлов/словаря/поступления; доставка синглтон-батчами строго "
        "последовательная, runtime не получает общего набора "
        "равновременных событий для собственной межинструментальной "
        "сортировки; никакой атомарности нескольких инструментов не "
        "заявляется")
