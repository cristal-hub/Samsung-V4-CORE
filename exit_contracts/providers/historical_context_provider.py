# exit_contracts/providers/historical_context_provider.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE D.
# HistoricalContext Provider — read-only мост между ПРИНЯТЫМ историческим
# потоком BAR_CLOSED и конвертом TC-2 (HistoricalContext).
#
# НОРМАТИВНАЯ ОСНОВА:
#   * Спецификация HE-P16 §9 (exact integration design; §9.2 девять
#     дизайн-пунктов; §9.4 публичный API [PROPOSAL]), §6.2 (TC-2),
#     §15.2 (row D: модуль/поверхность/зависимости), §16.2 (row D:
#     allowlist Stage D), §18.4 (HC-P-1…HC-P-8).
#   * Инварианты §19: I-2 (никакого lookahead), I-4 (sequence_number —
#     порядок события, НЕ счётчик баров; §6.8.2), I-6 (дубликат BAR_CLOSED
#     не считается дважды), I-13 (отсутствующие данные никогда не ноль),
#     I-17 (никаких broker/network).
#   * ТЗ Stage D §5-§8 (acceptance provenance, контракт провайдера,
#     правила окна, INSUFFICIENT_HISTORY), §11 (границы импорта).
#
# АРХИТЕКТУРНАЯ РОЛЬ (§9):
#   Провайдер — ТОЛЬКО построение окна: фильтрация строго предшествующих
#   принятых BAR_CLOSED записей, проверка правил окна (§7) и сборка
#   конверта ИСКЛЮЧИТЕЛЬНО через фабрику TC-2
#   (HistoricalContextFactory.build). Это инфраструктура контекста, а НЕ
#   реализация ATR/trailing/торгового блока: никаких порогов, минимумов
#   по умолчанию, торговых вычислений (min_bars_required — только
#   механизм; None = порог не заявлен, безопасный режим до OD-4).
#
# РЕКОНЦИЛЯЦИЯ ACCEPTANCE PROVENANCE (ТЗ §5; спецификация §9.1):
#   Исторический бар сам по себе НЕ доказывает, что соответствующее
#   событие было ПРИНЯТО runtime. Безопасный источник Stage D —
#   уже загруженный HistoricalDataset + УСПЕШНО завершённый
#   DeliveryReport (status="DELIVERED"); только записи
#   DeliveryReport.events (они фиксируются драйвером ТОЛЬКО после
#   подтверждённой успешной обработки runtime; [FACT]
#   historical_engine/event_driver.py, шаг 4 run()).
#   Проверки приёмки (статус DELIVERED, dataset_sha256 report ==
#   manifest, счётчики, bindings, сверка каждой записи с HistoricalBar
#   набора, дубликаты/порядок на уровне отчёта) выполняются ИСТОЧНИКОМ
#   данных (wiring, exit_glue), потому что они требуют одновременного
#   доступа к dataset И report. Провайдер НЕ импортирует
#   historical_engine вовсе: источник данных абстрагирован узким
#   read-only интерфейсом BarWindowSource (ABC ЭТОГО модуля); конкретная
#   реализация поверх РОВНО публичных объектов HE-1/HE-2 живёт в
#   exit_glue (Stage D wiring). Это сохраняет провайдер тестируемым на
#   замороженных fixture-источниках [NEW-UNIT] и делает граф
#   зависимостей ациклическим (§15.3): провайдер зависит только от
#   Stage B контракта TC-2 и stdlib.
#
# ПРАВИЛА ОКНА (ТЗ §7 — non-negotiable; проверяются здесь + фабрикой):
#   1. только принятые BAR_CLOSED (event_type каждой записи);
#   2. только тот же instrument_id и тот же stream_epoch;
#   3. только bar.sequence_number < bound_event.sequence_number
#      (строгое `<`; текущий и будущие бары ИСКЛЮЧАЮТСЯ, never
#      включаются);
#   4. порядок oldest -> newest по sequence_number как ПРИБЫЛ источник:
#      нарушение порядка — typed refusal, никакой тихой сортировки;
#   5. дубликаты event_id/sequence_number запрещены;
#   6. отсутствующие бары остаются отсутствующими: никаких
#      интерполяций/заполнения нулями/синтетических баров;
#   7. преобразование в ClosedBarRecord — только фактически
#      подтверждённые поля (open, high, low, close, volume,
#      sequence_number, event_time); никаких новых полей;
#   8. одинаковый источник + одинаковый bound event + одинаковые
#      identity/параметры -> одинаковый historical_context_sha256
#      (хеш считает ТОЛЬКО фабрика TC-2; никакого второго хеша).
#
# ГРАНИЦЫ ИМПОРТА (§15.2 row D; ТЗ §11): stdlib +
#   exit_contracts.historical_context (TC-2). ЗАПРЕЩЕНО: decision_engine,
#   decision_stream, signal_interpretation, risk_gate, virtual_execution,
#   execution_audit_glue, strategy_runtime, virtual_position, VPM,
#   historical_engine, broker/network/candidate, exit_glue (AST-тест
#   закрепляет). Провайдер не читает файлы, не загружает CSV, не создаёт
#   RuntimeEvent, не мутирует dataset/runtime, не использует часы,
#   случайность, глобальное состояние или mutable cache.

from __future__ import annotations

import abc
import enum
from dataclasses import dataclass
from typing import Mapping, Optional, Tuple

from exit_contracts.historical_context import (
    ClosedBarRecord,
    HistoricalContext,
    HistoricalContextFactory,
)


# --- статус провайдера (§9.4 provider statuses; ТЗ §6) -----------------------

class HistoricalProviderStatus(enum.Enum):
    """Закрытый трёхзначный статус провайдера окна (ТЗ §6/§9; §9.4).

    PROVISIONED — конверт построен фабрикой TC-2 (статус полноты окна
    COMPLETE/INSUFFICIENT_HISTORY несут ВНУТРЕННИЕ поля конверта; это
    легитимные состояния, а не отказы провайдера). MISSING — источник
    недоступен/принятых данных нет (никогда не подменяется пустым
    окном). INVALID — данные есть, но им нельзя доверять (нарушение
    правил окна/контракта источника; fail-closed, никакой «тихой
    сортировки» и никакого ремонта)."""

    PROVISIONED = "PROVISIONED"
    MISSING = "MISSING"
    INVALID = "INVALID"


# --- закрытый словарь причин источников (SourceReadError.reason) -------------

# источник недоступен/принятого потока для identity нет -> MISSING
SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"
# доказательство приёмки разрушено (report не DELIVERED, dataset_sha256
# не совпал, счётчики/привязки/перекрестные сверки не сошлись) -> INVALID
SOURCE_PROVENANCE_INVALID = "SOURCE_PROVENANCE_INVALID"
# записи источника нарушают контракт потока (не Mapping, не кортеж и
# т.п.) -> INVALID
SOURCE_RECORDS_INVALID = "SOURCE_RECORDS_INVALID"

_SOURCE_UNAVAILABLE_CODES = (SOURCE_UNAVAILABLE,)


# --- закрытый словарь причин результатов провайдера --------------------------

REASON_SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"
REASON_SOURCE_PROVENANCE_INVALID = "SOURCE_PROVENANCE_INVALID"
REASON_SOURCE_RECORDS_INVALID = "SOURCE_RECORDS_INVALID"
REASON_MISSING_FIELD_PREFIX = "MISSING_FIELD_"      # + имя поля
REASON_INVALID_FIELD_PREFIX = "INVALID_FIELD_"      # + имя поля
REASON_RECORD_NOT_BAR_CLOSED = "RECORD_NOT_BAR_CLOSED"
REASON_RECORD_IDENTITY_MISMATCH = "RECORD_IDENTITY_MISMATCH"
REASON_RECORD_DUPLICATE = "RECORD_DUPLICATE"
REASON_RECORD_ORDER_VIOLATION = "RECORD_ORDER_VIOLATION"
REASON_BAR_RECORD_INVALID = "BAR_RECORD_INVALID"
REASON_FACTORY_REFUSED = "FACTORY_REFUSED"

_RESULT_REASON_BY_SOURCE_REASON = {
    SOURCE_PROVENANCE_INVALID: REASON_SOURCE_PROVENANCE_INVALID,
    SOURCE_RECORDS_INVALID: REASON_SOURCE_RECORDS_INVALID,
}


# --- публичные литералы контракта данных потока (закреплены тестами) ---------

# событийный тип, единственный дающий бары (RuntimeEventType.BAR_CLOSED;
# строковое значение публичного словаря H.3; консистентность с реальным
# объектом закреплена интеграционным тестом wiring, [INTEGRATION]).
EVENT_TYPE_BAR_CLOSED = "BAR_CLOSED"

# Обязательные ключи записи принятого потока (Mapping). Ровно
# подтверждённые данными поля: identity события/потока + OHLCV + метка.
# sequence_number — порядок СОБСТВЕННОГО BAR_CLOSED события бара
# (НЕ номер бара и НЕ счётчик; §6.8.2/I-4).
RECORD_FIELDS = (
    "event_id",
    "event_type",
    "instrument_id",
    "event_time",
    "sequence_number",
    "stream_epoch",
    "open",
    "high",
    "low",
    "close",
    "volume",
)


# --- типизированный отказ источника (прецедент FacadeReadError Stage C) ------

class SourceReadError(Exception):
    """Типизированный отказ read-only источника принятого потока
    (закрытый словарь reason; исходное исключение сохраняется цепочкой
    __cause__). Никогда не превращает отказ чтения в «пустое окно»,
    нулевую подстановку или частичный поток (fail-open запрещён)."""

    def __init__(self, reason: str, detail: str) -> None:
        super().__init__(f"{reason}: {detail}")
        self.reason = reason
        self.detail = detail


# --- узкий read-only интерфейс источника (ТЗ §6; §9.4) ------------------------

class BarWindowSource(abc.ABC):
    """Узкий read-only источник принятых BAR_CLOSED записей (§9.4).

    Контракт метода:
      * возвращает КОРТЕЖ записей (Mapping) принятых BAR_CLOSED событий
        ОДНОГО потока (instrument_id + stream_epoch) в порядке ДОСТАВКИ
        (oldest -> newest по sequence_number);
      * каждая запись несёт ровно подтверждённые поля RECORD_FIELDS
        (identity события/потока + OHLCV + event_time);
      * «принято» означает: BAR_CLOSED успешно обработан runtime
        (для исторического адаптера — записи успешного DeliveryReport);
      * источник НЕ мутирует предоставляемые данные, НЕ кэширует,
        НЕ читает файлы/сеть, НЕ создаёт RuntimeEvent;
      * отказ — ТОЛЬКО SourceReadError с закрытым словарём reason;
        неожиданные исключения — дефект источника и наружу не маскируются.

    ЗАПРЕЩЕНО раскрывать любые мутационные операции; интерфейс —
    адаптер чтения, НЕ второй драйвер (AST-тест закрепляет)."""

    @abc.abstractmethod
    def read_accepted_records(self, *, instrument_id: str,
                              stream_epoch: int) -> Tuple[Mapping, ...]:
        """Принятые BAR_CLOSED записи потока (порядок доставки) либо
        SourceReadError (fail-closed)."""


# --- строгие локальные валидаторы identity (fail-closed; никакой коэрции) -----

def _require_identifier(value: object, field_name: str) -> str:
    if isinstance(value, bool) or not isinstance(value, str) or not value:
        raise ValueError(
            f"{field_name}: ожидается непустая строка; получено {value!r} "
            f"(тип {type(value).__name__})")
    return value


def _require_epoch(value: object, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(
            f"{field_name}: ожидается int >= 1 (bool запрещён); получено "
            f"{value!r} (тип {type(value).__name__})")
    return value


def _require_sequence(value: object, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(
            f"{field_name}: ожидается int >= 0 (bool запрещён); получено "
            f"{value!r} (тип {type(value).__name__})")
    return value


def _require_min_bars(value: object) -> Optional[int]:
    # None = порог не заявлен (обязательный безопасный режим до OD-4,
    # ТЗ §6/§8). Явный минимум: int >= 1; вырожденный 0 отклонён как
    # неоднозначный (семантически совпадал бы с «порога нет» и скрыл бы
    # отсутствие заявленного порога — fail-closed).
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(
            "min_bars_required: ожидается None (порог не заявлен) или "
            f"int >= 1 (bool запрещён); получено {value!r}")
    return value


# --- явная identity/bound event запроса (ТЗ §6) -------------------------------

@dataclass(frozen=True)
class HistoricalWindowRequest:
    """Явная identity окна (ТЗ §6): identity экземпляра/прогона +
    bound event + механизм порога. Никаких значений по умолчанию:
    недостающая identity — структурная ошибка, а не «пустая подстановка».

    bound_event_sequence — порядок СОБСТВЕННОГО события привязки
    (НЕ номер бара; I-4). min_bars_required=None — порог не заявлен
    (безопасный режим до OD-4); провайдер НИКОГДА не выбирает минимум
    сам и не интерпретирует порог как торговую рекомендацию."""

    runtime_instance_id: str
    execution_run_id: str
    instrument_id: str
    stream_epoch: int
    bound_event_id: str
    bound_event_sequence: int
    min_bars_required: Optional[int]

    def __post_init__(self) -> None:
        _require_identifier(self.runtime_instance_id,
                            "runtime_instance_id")
        _require_identifier(self.execution_run_id, "execution_run_id")
        _require_identifier(self.instrument_id, "instrument_id")
        _require_epoch(self.stream_epoch, "stream_epoch")
        _require_identifier(self.bound_event_id, "bound_event_id")
        _require_sequence(self.bound_event_sequence,
                          "bound_event_sequence")
        _require_min_bars(self.min_bars_required)


# --- результат провайдера (ТЗ §6/§9; прецедент PositionContextResult) ---------

@dataclass(frozen=True)
class HistoricalContextResult:
    """Неизменяемый типизированный результат провайдера окна.

    Инварианты закрепляются при конструировании:
      PROVISIONED -> конверт HistoricalContext обязателен, reason=None;
      MISSING/INVALID -> context=None, reason обязателен (непустая
      строка). Никаких truthiness-проверок статуса; никаких неявных
      преобразований."""

    status: HistoricalProviderStatus
    context: Optional[HistoricalContext]
    reason: Optional[str]

    def __post_init__(self) -> None:
        if not isinstance(self.status, HistoricalProviderStatus):
            raise ValueError(
                "HistoricalContextResult: поле 'status': ожидается "
                f"HistoricalProviderStatus; получено {self.status!r}")
        if self.status is HistoricalProviderStatus.PROVISIONED:
            if not isinstance(self.context, HistoricalContext):
                raise ValueError(
                    "HistoricalContextResult: статус PROVISIONED требует "
                    f"HistoricalContext; получено "
                    f"{type(self.context).__name__}")
            if self.reason is not None:
                raise ValueError(
                    "HistoricalContextResult: PROVISIONED не несёт reason "
                    f"(получено {self.reason!r})")
        else:
            if self.context is not None:
                raise ValueError(
                    "HistoricalContextResult: статус "
                    f"{self.status.value} не несёт конверта (оконный "
                    "конверт не построен); получено "
                    f"{type(self.context).__name__}")
            if isinstance(self.reason, bool) or \
                    not isinstance(self.reason, str) or not self.reason:
                raise ValueError(
                    "HistoricalContextResult: статус "
                    f"{self.status.value} требует непустой typed reason; "
                    f"получено {self.reason!r}")


# --- провайдер (ТЗ §6-§7; спецификация §9) ------------------------------------

class HistoricalContextProvider:
    """Read-only провайдер TC-2 (§9): один вызов build_for_event() —
    одно чтение источника, одно окно, один конверт фабрики TC-2.

    * Не хранит исторического состояния; не кэширует конверты: каждый
      вызов заново читает источник (детерминизм: одинаковый источник +
      одинаковый запрос -> идентичный конверт и hash).
    * Ошибки источника содержатся и преобразуются в типизированные
      статусы (MISSING/INVALID); неожиданные исключения источника НЕ
      маскируются (пробрасываются — дефект источника громкий).
    * Никакой сортировки входа: нарушение порядка — typed refusal
      (ТЗ §7(8)); никакой интерполяции/заполнения (§7(10)).
    * Преобразование записей в ClosedBarRecord и сборка конверта —
      ТОЛЬКО контракт TC-2 (вся валидация/хеширование фабрики; никакого
      дублирования, §4 ТЗ).
    * Не выполняет торговых вычислений; min_bars_required проходит в
      фабрику БЕЗ изменений (None = порог не заявлен, до OD-4).
    """

    def __init__(self, bar_window_source: BarWindowSource,
                 request: HistoricalWindowRequest) -> None:
        if not isinstance(bar_window_source, BarWindowSource):
            raise ValueError(
                "HistoricalContextProvider: 'bar_window_source': "
                "ожидается BarWindowSource; получено "
                f"{type(bar_window_source).__name__}")
        if not isinstance(request, HistoricalWindowRequest):
            raise ValueError(
                "HistoricalContextProvider: 'request': ожидается "
                f"HistoricalWindowRequest; получено "
                f"{type(request).__name__}")
        self._source = bar_window_source
        self._request = request

    # --- служебные конструкторы результатов -----------------------------------

    @staticmethod
    def _missing(reason: str, detail: str) -> HistoricalContextResult:
        return HistoricalContextResult(
            status=HistoricalProviderStatus.MISSING, context=None,
            reason=f"{reason}: {detail}")

    @staticmethod
    def _invalid(reason: str, detail: str) -> HistoricalContextResult:
        return HistoricalContextResult(
            status=HistoricalProviderStatus.INVALID, context=None,
            reason=f"{reason}: {detail}")

    def _source_failure(self, error: SourceReadError,
                        operation: str) -> HistoricalContextResult:
        """Единая классификация отказов источника: недоступность ->
        MISSING (никогда не пустое окно); разрушенное доказательство
        приёмки/контракт потока -> INVALID (никогда не ремонт)."""
        detail = f"{operation}: {error.detail}"
        if error.reason in _SOURCE_UNAVAILABLE_CODES:
            return self._missing(REASON_SOURCE_UNAVAILABLE, detail)
        mapped = _RESULT_REASON_BY_SOURCE_REASON.get(
            error.reason, error.reason)
        return self._invalid(mapped, detail)

    # --- основная операция -----------------------------------------------------

    def build_for_event(self) -> HistoricalContextResult:
        """Построение окна принятых предшествующих закрытых баров.

        Одно чтение источника для identity запроса; правила окна §7;
        сборка конверта ТОЛЬКО фабрикой TC-2. Текущий и будущие бары
        исключаются (строгое `<`); отсутствие истории при заявленном
        минимуме — статус INSUFFICIENT_HISTORY конверта (typed, никогда
        не «тихо усечённое» окно); None-порог — COMPLETE при любой
        длине окна (механизм фабрики TC-2)."""
        request = self._request

        # 1) одно чтение принятого потока (никакого кэша) -------------
        try:
            records = self._source.read_accepted_records(
                instrument_id=request.instrument_id,
                stream_epoch=request.stream_epoch)
        except SourceReadError as error:
            return self._source_failure(error, "read_accepted_records")

        # 2) контракт потока: кортеж Mapping ---------------------------
        if not isinstance(records, tuple):
            return self._invalid(
                REASON_SOURCE_RECORDS_INVALID,
                "read_accepted_records: ожидается кортеж записей; "
                f"получено {type(records).__name__}")

        # 3) построчная проверка контракта записи + правил окна §7 ------
        checked: "list[Mapping]" = []
        seen_event_ids: "set[str]" = set()
        previous_sequence: Optional[int] = None
        for position, record in enumerate(records):
            failure = self._check_record(position, record)
            if failure is not None:
                return failure
            event_id = record["event_id"]
            if event_id in seen_event_ids:
                return self._invalid(
                    REASON_RECORD_DUPLICATE,
                    f"запись {position}: дубликат event_id="
                    f"{event_id!r} запрещён (I-6; fail-closed)")
            seen_event_ids.add(event_id)
            sequence = record["sequence_number"]
            if previous_sequence is not None:
                if sequence == previous_sequence:
                    return self._invalid(
                        REASON_RECORD_DUPLICATE,
                        f"запись {position}: коллизия sequence_number="
                        f"{sequence} (тот же порядок события повторно; "
                        "fail-closed)")
                if sequence < previous_sequence:
                    return self._invalid(
                        REASON_RECORD_ORDER_VIOLATION,
                        f"запись {position}: нарушение порядка oldest "
                        f"-> newest: sequence_number {sequence} после "
                        f"{previous_sequence} — вход обязан быть в "
                        "порядке доставки; никакой тихой пересортировки "
                        "(ТЗ §7(8))")
            previous_sequence = sequence
            checked.append(record)

        # 4) no-lookahead фильтр: строго предшествующие события
        #    (ТЗ §7(3)-(5); I-2). bar.sequence_number < bound — строгое
        #    `<`: бар текущего события и будущие бары НЕ включаются
        #    (легитимное исключение, не отказ: источник доставляет весь
        #    принятый поток, окно — префикс до bound event).
        bound_sequence = request.bound_event_sequence
        prior = [record for record in checked
                 if record["sequence_number"] < bound_sequence]

        # 5) преобразование в ClosedBarRecord: ровно подтверждённые
        #    поля (ТЗ §7(11)); глубокая валидация OHLC/event_time —
        #    контракт TC-2 (никакого дублирования, §4 ТЗ).
        bar_records: "list[ClosedBarRecord]" = []
        for position, record in enumerate(prior):
            try:
                bar_records.append(ClosedBarRecord(
                    open=record["open"],
                    high=record["high"],
                    low=record["low"],
                    close=record["close"],
                    volume=record["volume"],
                    sequence_number=record["sequence_number"],
                    event_time=record["event_time"],
                ))
            except Exception as error:
                return self._invalid(
                    REASON_BAR_RECORD_INVALID,
                    f"запись {position} (event_id="
                    f"{record['event_id']!r}): бар отклонён контрактом "
                    f"TC-2 (ClosedBarRecord): {type(error).__name__}: "
                    f"{error}")

        # 6) конверт строит ТОЛЬКО фабрика TC-2 (хеш/валидация/статус
        #    INSUFFICIENT_HISTORY — фабрика; никакого второго хеша; §4).
        try:
            context = HistoricalContextFactory.build(
                bar_records,
                bound_event_id=request.bound_event_id,
                bound_event_sequence=request.bound_event_sequence,
                runtime_instance_id=request.runtime_instance_id,
                execution_run_id=request.execution_run_id,
                instrument_id=request.instrument_id,
                stream_epoch=request.stream_epoch,
                min_bars_required=request.min_bars_required,
            )
        except Exception as error:
            return self._invalid(
                REASON_FACTORY_REFUSED,
                f"конверт отклонён фабрикой TC-2: "
                f"{type(error).__name__}: {error}")

        return HistoricalContextResult(
            status=HistoricalProviderStatus.PROVISIONED, context=context,
            reason=None)

    # --- построчная проверка записи (структура + identity потока) --------------

    def _check_record(self, position: int,
                      record: object) -> Optional[HistoricalContextResult]:
        """Контракт одной записи потока: Mapping, полнота полей, типы,
        BAR_CLOSED-only, identity потока == identity запроса (ТЗ §7(1)-
        (2)). Глубокая валидация значений OHLC/event_time НЕ
        дублируется здесь — её выполняет контракт TC-2 (шаг 5)."""
        request = self._request
        where = f"запись {position}"
        if not isinstance(record, Mapping):
            return self._invalid(
                REASON_SOURCE_RECORDS_INVALID,
                f"{where}: ожидается Mapping; получено "
                f"{type(record).__name__}")
        for field in RECORD_FIELDS:
            if field not in record:
                return self._invalid(
                    REASON_MISSING_FIELD_PREFIX + field,
                    f"{where}: обязательное поле '{field}' отсутствует "
                    "(никаких подстановок, I-13)")
        event_type = record["event_type"]
        if event_type != EVENT_TYPE_BAR_CLOSED:
            return self._invalid(
                REASON_RECORD_NOT_BAR_CLOSED,
                f"{where}: event_type {event_type!r} != "
                f"{EVENT_TYPE_BAR_CLOSED!r} — не-барные события не дают "
                "баров (§9.2(2); ТЗ §7(1))")
        if record["instrument_id"] != request.instrument_id:
            return self._invalid(
                REASON_RECORD_IDENTITY_MISMATCH,
                f"{where}: instrument_id {record['instrument_id']!r} != "
                f"запрошенного {request.instrument_id!r} — окно строится "
                "только для того же инструмента (ТЗ §7(2))")
        if record["stream_epoch"] != request.stream_epoch:
            return self._invalid(
                REASON_RECORD_IDENTITY_MISMATCH,
                f"{where}: stream_epoch {record['stream_epoch']!r} != "
                f"запрошенного {request.stream_epoch!r} — окно строится "
                "только внутри того же stream epoch (ТЗ §7(2))")
        event_id = record["event_id"]
        if isinstance(event_id, bool) or not isinstance(event_id, str) \
                or not event_id:
            return self._invalid(
                REASON_INVALID_FIELD_PREFIX + "event_id",
                f"{where}: 'event_id' обязан быть непустой строкой; "
                f"получено {event_id!r}")
        event_time = record["event_time"]
        if isinstance(event_time, bool) or not isinstance(event_time, str) \
                or not event_time:
            return self._invalid(
                REASON_INVALID_FIELD_PREFIX + "event_time",
                f"{where}: 'event_time' обязан быть непустой строкой "
                f"(ISO-8601 UTC; валидирует контракт TC-2); получено "
                f"{event_time!r}")
        sequence = record["sequence_number"]
        if isinstance(sequence, bool) or not isinstance(sequence, int) \
                or sequence < 0:
            return self._invalid(
                REASON_INVALID_FIELD_PREFIX + "sequence_number",
                f"{where}: 'sequence_number' обязан быть int >= 0 (bool "
                f"запрещён; порядок СОБСТВЕННОГО BAR_CLOSED события, "
                f"§6.8.2); получено {sequence!r}")
        for field in ("open", "high", "low", "close", "volume"):
            value = record[field]
            if isinstance(value, bool) or \
                    not isinstance(value, (int, float)):
                return self._invalid(
                    REASON_INVALID_FIELD_PREFIX + field,
                    f"{where}: '{field}' обязан быть числом (валидацию "
                    f"значения выполняет контракт TC-2); получено "
                    f"{value!r} (тип {type(value).__name__})")
        return None


__all__ = [
    "HistoricalProviderStatus",
    "HistoricalWindowRequest",
    "HistoricalContextResult",
    "HistoricalContextProvider",
    "BarWindowSource",
    "SourceReadError",
    "SOURCE_UNAVAILABLE",
    "SOURCE_PROVENANCE_INVALID",
    "SOURCE_RECORDS_INVALID",
    "REASON_SOURCE_UNAVAILABLE",
    "REASON_SOURCE_PROVENANCE_INVALID",
    "REASON_SOURCE_RECORDS_INVALID",
    "REASON_MISSING_FIELD_PREFIX",
    "REASON_INVALID_FIELD_PREFIX",
    "REASON_RECORD_NOT_BAR_CLOSED",
    "REASON_RECORD_IDENTITY_MISMATCH",
    "REASON_RECORD_DUPLICATE",
    "REASON_RECORD_ORDER_VIOLATION",
    "REASON_BAR_RECORD_INVALID",
    "REASON_FACTORY_REFUSED",
    "EVENT_TYPE_BAR_CLOSED",
    "RECORD_FIELDS",
]
