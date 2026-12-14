# exit_glue/historical_context_wiring.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE D.
# HistoricalContext wiring — адаптер принятого исторического потока
# (dataset + delivery report) + provisioning call-site: явная identity ->
# доказательство подлинности bound event -> провайдер -> приёмка конверта
# -> отдельный канал + детерминированный provenance.
#
# CORRECTION 01 (STAGE D) — BOUND EVENT AUTHENTICITY /
# DELIVERY REPORT ANCHOR VERIFICATION:
#   Дефект: пара (bound_event_id, bound_event_sequence) ранее НЕ
#   доказывалась как одно реально принятое событие отчёта — вызывающий
#   код мог передать ID одного события с sequence другого, и окно
#   строилось относительно неверной точки привязки (риск для
#   no-lookahead/причинности: ID идёт в конверт как метаданные, sequence
#   управляет фильтром `<`).
#   Исправление (до вызова HistoricalContextProvider и до построения
#   HistoricalContext):
#     (a) полный provenance-конвейер источника выполняется ДО провайдера
#         (условие 6 ТЗ коррекции: запись удовлетворяет уже действующим
#         проверкам provenance/identity отчёта); отказ конвейера
#         проецируется в типизированный outcome ТОЧНО как классификация
#         провайдера (поведение Stage D сохранено);
#     (b) доказательство привязки ПО DeliveryReport.events: ровно одна
#         запись с event_id == bound_event_id; её sequence_number
#         (строгий int, bool запрещён; True == 1 не проходит),
#         instrument_id, stream_epoch точно равны запрошенным; event_type
#         == BAR_CLOSED. Любой отказ — typed refusal; никакого выбора
#         «ближайшего» события, никакой подмены ID по sequence и
#         наоборот, никакого автопоиска другого инструмента, никакой
#         пересортировки отчёта; отсутствие доказательства = отказ.
#
# НОРМАТИВНАЯ ОСНОВА:
#   * Спецификация HE-P16 §9 (variant A: dataset window; §9.2 девять
#     дизайн-пунктов), §15.2 (row D: dataset-window glue вне защищённых
#     пакетов), §15.3 (направление зависимостей), §16.2 (row D
#     allowlist), §18.4 (HC-P-1…HC-P-8).
#   * Инварианты §19: I-1/I-2 (accepted-only/никакого lookahead),
#     I-4 (sequence_number — порядок события), I-6 (дубликат не
#     считается дважды), I-13 (никаких нулей), I-17/I-18 (никаких
#     broker/network/активации исполнения).
#   * ТЗ Stage D §5 (acceptance provenance), §6 (контракт провайдера),
#     §9 (wiring), §11 (границы импорта).
#
# ПРАВИЛА МОДУЛЯ (ТЗ §9):
#   * ТОЛЬКО provisioning окна HistoricalContext: никаких exit-условий,
#     ExitResult, сигналов, ордеров, fills, вызовов Decision Engine,
#     мутаций dataset/runtime/VPM, активации исполнения.
#   * HistoricalContext НЕ смешивается с PositionContext (отдельный
#     модуль, отдельная поверхность; Stage C wiring не затрагивается).
#   * BlockExecutionContext v1 не изменяется и не импортируется:
#     конверт возвращается в outcome (отдельный канал, прецедент G-2).
#   * dataset/report потребляются read-only и DUCK-TYPED (прецедент
#     VpmPositionReadFacade: класс менеджера не импортируется;
#     зависимость внедряется duck-typed) — exit_glue НЕ импортирует
#     historical_engine/strategy_runtime/runtime_orchestration. Опора
#     только на задокументированные ПУБЛИЧНЫЕ атрибуты объектов HE-1/HE-2
#     (HistoricalDataset.manifest/.bars(figi); DeliveryReport.status/
#     .dataset_sha256/.bindings/.execution_run_id/.stream_epoch/
#     .prepared_event_count/.delivered_count/.events/.stop_error/
#     .rejected_event_id/.rejected_reason_codes; DeliveryRecord.*).
#   * ACCEPTANCE PROVENANCE (ТЗ §5): исторический бар сам по себе НЕ
#     доказывает принятие события runtime. Источник отдаёт записи ТОЛЬКО
#     из успешного завершённого DeliveryReport (status="DELIVERED")
#     после полной перекрестной сверки с dataset: hash набора, счётчики,
#     bindings "figi|ticker|instrument_id", каждая запись vs
#     соответствующий HistoricalBar (OHLCV/event_time точно), отсутствие
#     дубликатов/коллизий/нарушений порядка, полнота per-instrument
#     (records == manifest.bar_count). Любое несоответствие — typed
#     refusal (fail-closed; никаких «частичных окон» из неполных
#     отчётов).
#   * Провайдер конструируется НА КАЖДЫЙ provisioning (никакого кэша
#     конвертов, P-11-линейка); provenance детерминирован (G-5: никаких
#     часов/случая/environment).
#
# N-1 / NO-LOOKAHEAD TIMING: окно строится по sequence_number bound
# event'а (строгое `<`) из уже принятых записей отчёта — структурно
# невозможно включить текущий/будущий бар (I-2; ТЗ §7(3)-(5)). Точка
# привязки сама доказана по DeliveryReport.events ДО построения окна
# (Correction 01): пара ID/sequence обязана принадлежать одному
# реально принятому BAR_CLOSED событию отчёта.
#
# ГРАНИЦЫ ИМПОРТА (ТЗ §11): stdlib + exit_contracts (TC-2 контракт +
# Stage D provider). ЗАПРЕЩЕНО: decision_engine, decision_stream,
# signal_interpretation, risk_gate, virtual_execution,
# execution_audit_glue, strategy_runtime, virtual_position,
# historical_engine, runtime_orchestration, broker/network/candidate,
# приватные internals (AST-тест закрепляет; рантайм-пруф — чистый
# интерпретатор без тяжёлых транзитивных пакетов).

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping, Optional, Tuple

from exit_contracts.historical_context import (
    HistoricalContext,
    recomputed_historical_context_sha256,
)
from exit_contracts.providers.historical_context_provider import (
    EVENT_TYPE_BAR_CLOSED,
    REASON_MISSING_FIELD_PREFIX,
    REASON_SOURCE_PROVENANCE_INVALID,
    REASON_SOURCE_RECORDS_INVALID,
    REASON_SOURCE_UNAVAILABLE,
    SOURCE_PROVENANCE_INVALID,
    SOURCE_RECORDS_INVALID,
    SOURCE_UNAVAILABLE,
    BarWindowSource,
    HistoricalContextProvider,
    HistoricalContextResult,
    HistoricalProviderStatus,
    HistoricalWindowRequest,
    SourceReadError,
)


# --- закрытый словарь причин wiring -------------------------------------------

# структурные отказы входов wiring (typed exception, ДО вызова провайдера)
WIRING_SOURCE_STRUCTURE_INVALID = "WIRING_SOURCE_STRUCTURE_INVALID"
WIRING_IDENTITY_STRUCTURE_INVALID = "WIRING_IDENTITY_STRUCTURE_INVALID"
# перекрестные сверки identity против отчёта (typed exception)
WIRING_RUN_IDENTITY_MISMATCH = "RUN_IDENTITY_MISMATCH"
WIRING_STREAM_EPOCH_MISMATCH = "STREAM_EPOCH_MISMATCH"
# доказательство подлинности bound event по DeliveryReport.events
# (Correction 01; typed exception ДО вызова провайдера; closed dict)
WIRING_BOUND_EVENT_NOT_PROVEN = "BOUND_EVENT_NOT_PROVEN"
WIRING_BOUND_EVENT_DUPLICATE = "BOUND_EVENT_DUPLICATE"
WIRING_BOUND_EVENT_SEQUENCE_TYPE_INVALID = "BOUND_EVENT_SEQUENCE_TYPE_INVALID"
WIRING_BOUND_EVENT_SEQUENCE_MISMATCH = "BOUND_EVENT_SEQUENCE_MISMATCH"
WIRING_BOUND_EVENT_INSTRUMENT_MISMATCH = "BOUND_EVENT_INSTRUMENT_MISMATCH"
WIRING_BOUND_EVENT_EPOCH_MISMATCH = "BOUND_EVENT_EPOCH_MISMATCH"
WIRING_BOUND_EVENT_TYPE_NOT_BAR_CLOSED = "BOUND_EVENT_TYPE_NOT_BAR_CLOSED"
# защитные исходы после вызова провайдера (typed OUTCOME, не exception)
WIRING_RESULT_INVARIANT_VIOLATED = "PROVIDER_RESULT_INVARIANT_VIOLATED"
WIRING_CONTEXT_RECEPTION_FAILED = "CONTEXT_RECEPTION_FAILED"

# точная проекция классификации источника провайдером (ТЗ §6:
# SOURCE_UNAVAILABLE -> MISSING; provenance/records -> INVALID;
# неизвестный reason проецируется как есть — прецедент
# _RESULT_REASON_BY_SOURCE_REASON провайдера / .get(reason, reason))
_SOURCE_REASON_TO_RESULT_REASON = {
    SOURCE_PROVENANCE_INVALID: REASON_SOURCE_PROVENANCE_INVALID,
    SOURCE_RECORDS_INVALID: REASON_SOURCE_RECORDS_INVALID,
}

# закрытый словарь причин источника (SourceReadError.reason; диагностика)
_REPORT_NOT_DELIVERED = "REPORT_NOT_DELIVERED"
_DATASET_SHA256_MISMATCH = "DATASET_SHA256_MISMATCH"
_DELIVERY_COUNT_MISMATCH = "DELIVERY_COUNT_MISMATCH"
_STOP_ARTIFACTS_PRESENT = "STOP_ARTIFACTS_PRESENT"
_BINDINGS_MALFORMED = "BINDINGS_MALFORMED"
_AMBIGUOUS_INSTRUMENT = "AMBIGUOUS_INSTRUMENT"
_UNKNOWN_INSTRUMENT = "UNKNOWN_INSTRUMENT"
_STREAM_EPOCH_MISMATCH = "STREAM_EPOCH_MISMATCH"
_RECORD_NOT_BAR_CLOSED = "RECORD_NOT_BAR_CLOSED"
_RECORD_EPOCH_MISMATCH = "RECORD_EPOCH_MISMATCH"
_RECORD_MALFORMED = "RECORD_MALFORMED"
_RECORD_BINDING_MISMATCH = "RECORD_BINDING_MISMATCH"
_DUPLICATE_EVENT = "DUPLICATE_EVENT"
_SEQUENCE_COLLISION = "SEQUENCE_COLLISION"
_ORDER_VIOLATION = "ORDER_VIOLATION"
_BINDING_DATASET_MISMATCH = "BINDING_DATASET_MISMATCH"
_DATASET_READ_FAILED = "DATASET_READ_FAILED"
_DATASET_AMBIGUOUS_BAR = "DATASET_AMBIGUOUS_BAR"
_MISSING_BAR = "MISSING_BAR"
_OHLCV_MISMATCH = "OHLCV_MISMATCH"
_INSTRUMENT_COUNT_MISMATCH = "INSTRUMENT_COUNT_MISMATCH"

_PROVIDER_STATUSES = ("PROVISIONED", "MISSING", "INVALID")

_REPORT_STATUS_DELIVERED = "DELIVERED"

_MISSING = object()

_OHLCV_FIELDS = ("open", "high", "low", "close", "volume")


class HistoricalContextProvisioningError(Exception):
    """Типизированный отказ wiring ДО вызова провайдера (структура
    входов/консистентность identity против отчёта; закрытый словарь
    reason; исходное исключение сохраняется цепочкой __cause__).
    Никогда не возникает ПОСЛЕ успешного вызова провайдера:
    пост-провайдерные исходы — типизированные INVALID-результаты
    (HistoricalProvisioningOutcome)."""

    def __init__(self, reason: str, detail: str) -> None:
        super().__init__(f"{reason}: {detail}")
        self.reason = reason
        self.detail = detail


# --- строгие duck-typed валидаторы (прецедент Stage C wiring) -----------------

def _attr(obj: Any, name: str) -> Any:
    return getattr(obj, name, _MISSING)


def _require_str_attr(obj: Any, name: str, where: str,
                      reason: str = WIRING_SOURCE_STRUCTURE_INVALID) -> str:
    value = _attr(obj, name)
    if value is _MISSING or isinstance(value, bool) or \
            not isinstance(value, str) or not value:
        raise HistoricalContextProvisioningError(
            reason,
            f"{where}: атрибут '{name}' обязан быть непустой строкой; "
            f"получено {value!r}")
    return value


def _require_int_attr(obj: Any, name: str, where: str, *,
                      minimum: int,
                      reason: str = WIRING_SOURCE_STRUCTURE_INVALID) -> int:
    value = _attr(obj, name)
    if value is _MISSING or isinstance(value, bool) or \
            not isinstance(value, int) or value < minimum:
        raise HistoricalContextProvisioningError(
            reason,
            f"{where}: атрибут '{name}' обязан быть int >= {minimum} "
            f"(bool запрещён); получено {value!r}")
    return value


# --- конкретный read-only источник поверх объектов HE-1/HE-2 -------------------

class HistoricalDatasetDeliveryWindowSource(BarWindowSource):
    """Реализация BarWindowSource РОВНО поверх публичных объектов
    HE-1/HE-2 (duck-typed; классы не импортируются — ED-19 прецедент).

    Acceptance provenance (ТЗ §5) проверяется НА КАЖДОЕ чтение из
    замороженных объектов (никакого кэша): только DELIVERED-отчёт,
    только точное совпадение dataset_sha256, только согласованные
    счётчики, только записи BAR_CLOSED с консистентной identity,
    без дубликатов/коллизий/нарушений порядка, каждая запись
    OHLCV/event_time точно совпадает с соответствующим HistoricalBar
    набора, per-instrument полнота (records == manifest.bar_count).
    Любое нарушение — SourceReadError (закрытый словарь reason);
    никогда не «частичное окно» и никогда не молчаливый ремонт.

    Выдача: кортеж fresh MappingProxyType записей (ровно
    RECORD_FIELDS) в порядке доставки отчёта; мутация выданной записи
    невозможна (TypeError), разделяемого мутируемого состояния нет.
    """

    def __init__(self, dataset: Any, report: Any) -> None:
        where = "HistoricalDatasetDeliveryWindowSource"
        if dataset is None or report is None:
            raise HistoricalContextProvisioningError(
                WIRING_SOURCE_STRUCTURE_INVALID,
                f"{where}: dataset и report обязательны")
        # dataset: задокументированные публичные атрибуты HE-1
        manifest = _attr(dataset, "manifest")
        if manifest is _MISSING or manifest is None:
            raise HistoricalContextProvisioningError(
                WIRING_SOURCE_STRUCTURE_INVALID,
                f"{where}: dataset.manifest отсутствует (форма HE-1)")
        dataset_sha256 = _require_str_attr(
            manifest, "dataset_sha256", f"{where}.dataset.manifest")
        instruments = _attr(manifest, "instruments")
        if instruments is _MISSING or \
                not isinstance(instruments, (tuple, list)):
            raise HistoricalContextProvisioningError(
                WIRING_SOURCE_STRUCTURE_INVALID,
                f"{where}: dataset.manifest.instruments обязан быть "
                f"кортежем записей; получено {instruments!r}")
        for entry in instruments:
            _require_str_attr(entry, "figi", f"{where}.manifest entry")
            _require_str_attr(entry, "ticker", f"{where}.manifest entry")
            _require_int_attr(entry, "bar_count", f"{where}.manifest entry",
                              minimum=1)
        if not callable(_attr(dataset, "bars")):
            raise HistoricalContextProvisioningError(
                WIRING_SOURCE_STRUCTURE_INVALID,
                f"{where}: dataset.bars обязан быть вызываемым (HE-1)")
        # report: задокументированные публичные атрибуты HE-2
        _require_str_attr(report, "status", f"{where}.report")
        _require_str_attr(report, "dataset_sha256", f"{where}.report")
        _require_str_attr(report, "execution_run_id", f"{where}.report")
        _require_int_attr(report, "stream_epoch", f"{where}.report",
                          minimum=1)
        _require_int_attr(report, "prepared_event_count",
                          f"{where}.report", minimum=1)
        _require_int_attr(report, "delivered_count", f"{where}.report",
                          minimum=0)
        events = _attr(report, "events")
        if events is _MISSING or not isinstance(events, (tuple, list)):
            raise HistoricalContextProvisioningError(
                WIRING_SOURCE_STRUCTURE_INVALID,
                f"{where}: report.events обязан быть кортежем записей "
                f"(HE-2); получено {events!r}")
        bindings = _attr(report, "bindings")
        if bindings is _MISSING or not isinstance(bindings, (tuple, list)):
            raise HistoricalContextProvisioningError(
                WIRING_SOURCE_STRUCTURE_INVALID,
                f"{where}: report.bindings обязан быть кортежем строк "
                f'"figi|ticker|instrument_id"; получено {bindings!r}')
        self._dataset = dataset
        self._report = report

    # --- полный конвейер provenance (одно чтение = одна проверка) --------------

    def read_accepted_records(self, *, instrument_id: str,
                              stream_epoch: int) -> Tuple[Mapping, ...]:
        try:
            bindings = self._verify_acceptance_provenance()
            if stream_epoch != self._report.stream_epoch:
                raise SourceReadError(
                    _STREAM_EPOCH_MISMATCH,
                    f"запрошенный stream_epoch {stream_epoch!r} != "
                    f"report.stream_epoch "
                    f"{self._report.stream_epoch!r} — источник обслуживает "
                    "только поток собственного отчёта (fail-closed)")
            self._verify_report_records(bindings)
            self._resolve_binding(bindings, instrument_id)
            records = self._collect_instrument_records(instrument_id)
        except SourceReadError:
            raise
        except HistoricalContextProvisioningError:
            raise
        except Exception as error:
            # неожиданный отказ чтения замороженных объектов —
            # недоступность источника (прецедент фасада Stage C);
            # fail-open запрещён.
            raise SourceReadError(
                SOURCE_UNAVAILABLE,
                f"read_accepted_records({instrument_id!r}): "
                f"{type(error).__name__}: {error}") from error
        return records

    # --- шаг 1: proof приёмки на уровне отчёта -----------------------------------

    def _verify_acceptance_provenance(
            self) -> "dict[str, tuple[str, str]]":
        report = self._report
        if report.status != _REPORT_STATUS_DELIVERED:
            raise SourceReadError(
                SOURCE_PROVENANCE_INVALID,
                f"{_REPORT_NOT_DELIVERED}: report.status="
                f"{report.status!r} != {_REPORT_STATUS_DELIVERED!r} — "
                "успешный завершённый отчёт обязателен (ТЗ §5(1)); "
                "окно из неполного отчёта не строится")
        if report.dataset_sha256 != self._dataset.manifest.dataset_sha256:
            raise SourceReadError(
                SOURCE_PROVENANCE_INVALID,
                f"{_DATASET_SHA256_MISMATCH}: report.dataset_sha256="
                f"{report.dataset_sha256!r} != manifest.dataset_sha256="
                f"{self._dataset.manifest.dataset_sha256!r} — отчёт "
                "чужого набора (ТЗ §5(2))")
        if report.delivered_count != len(report.events) or \
                report.prepared_event_count != len(report.events):
            raise SourceReadError(
                SOURCE_PROVENANCE_INVALID,
                f"{_DELIVERY_COUNT_MISMATCH}: prepared="
                f"{report.prepared_event_count}, delivered="
                f"{report.delivered_count}, events="
                f"{len(report.events)} — счётчики несогласованы "
                "(ТЗ §5(4))")
        stop_error = _attr(report, "stop_error")
        rejected_id = _attr(report, "rejected_event_id")
        rejected_codes = _attr(report, "rejected_reason_codes")
        if stop_error is not None or rejected_id is not None or \
                (rejected_codes is not None and len(rejected_codes) > 0):
            raise SourceReadError(
                SOURCE_PROVENANCE_INVALID,
                f"{_STOP_ARTIFACTS_PRESENT}: DELIVERED-отчёт не может "
                f"нести артефактов остановки (stop_error={stop_error!r}, "
                f"rejected_event_id={rejected_id!r}, "
                f"rejected_reason_codes={rejected_codes!r})")
        # bindings: "figi|ticker|instrument_id"; парсер защищённый
        parsed: "dict[str, tuple[str, str]]" = {}
        for binding in report.bindings:
            if not isinstance(binding, str):
                raise SourceReadError(
                    SOURCE_PROVENANCE_INVALID,
                    f"{_BINDINGS_MALFORMED}: привязка {binding!r} не "
                    "строка")
            parts = binding.split("|")
            if len(parts) != 3 or any(not part for part in parts):
                raise SourceReadError(
                    SOURCE_PROVENANCE_INVALID,
                    f"{_BINDINGS_MALFORMED}: привязка {binding!r} не "
                    'формы "figi|ticker|instrument_id"')
            figi, ticker, bound_instrument = parts
            if bound_instrument in parsed:
                raise SourceReadError(
                    SOURCE_PROVENANCE_INVALID,
                    f"{_AMBIGUOUS_INSTRUMENT}: instrument_id "
                    f"{bound_instrument!r} встречается более одной "
                    "привязкой (fail-closed)")
            parsed[bound_instrument] = (figi, ticker)
        return parsed

    # --- шаг 2: разрешение identity запроса ----------------------------------------

    def _resolve_binding(self, bindings, instrument_id: str) -> tuple:
        binding = bindings.get(instrument_id)
        if binding is None:
            raise SourceReadError(
                SOURCE_PROVENANCE_INVALID,
                f"{_UNKNOWN_INSTRUMENT}: instrument_id "
                f"{instrument_id!r} отсутствует в report.bindings "
                f"{sorted(bindings)} — запрошена чужая identity")
        figi, ticker = binding
        entry = self._manifest_entry_for(figi, ticker)
        return (figi, ticker, entry)

    def _manifest_entry_for(self, figi: str, ticker: str) -> Any:
        """Разрешение привязки в manifest набора (fail-closed; форма
        задокументированных публичных атрибутов HE-1)."""
        for entry in self._dataset.manifest.instruments:
            if entry.figi == figi:
                if entry.ticker != ticker:
                    raise SourceReadError(
                        SOURCE_PROVENANCE_INVALID,
                        f"{_BINDING_DATASET_MISMATCH}: ticker привязки "
                        f"{ticker!r} != manifest.ticker "
                        f"{entry.ticker!r} для figi={figi!r}")
                return entry
        raise SourceReadError(
            SOURCE_PROVENANCE_INVALID,
            f"{_BINDING_DATASET_MISMATCH}: привязка figi={figi!r} "
            "отсутствует в manifest набора (fail-closed)")

    # --- шаг 3: построчная консистентность ВСЕХ записей отчёта ----------------------

    def _verify_report_records(self, bindings) -> None:
        seen_event_ids: "set[str]" = set()
        previous_by_instrument: "dict[str, int]" = {}
        for position, record in enumerate(self._report.events):
            where = f"запись {position}"
            for field in ("event_id", "event_type", "figi", "ticker",
                          "instrument_id", "event_time", "sequence_number",
                          "stream_epoch") + _OHLCV_FIELDS:
                if _attr(record, field) is _MISSING:
                    raise SourceReadError(
                        SOURCE_RECORDS_INVALID,
                        f"{REASON_MISSING_FIELD_PREFIX}{field}: {where} "
                        "отчёта (форма DeliveryRecord HE-2)")
            if record.event_type != EVENT_TYPE_BAR_CLOSED:
                raise SourceReadError(
                    SOURCE_PROVENANCE_INVALID,
                    f"{_RECORD_NOT_BAR_CLOSED}: {where}: event_type="
                    f"{record.event_type!r} — отчёт доставки несёт "
                    f"только {EVENT_TYPE_BAR_CLOSED!r}")
            if record.stream_epoch != self._report.stream_epoch:
                raise SourceReadError(
                    SOURCE_PROVENANCE_INVALID,
                    f"{_RECORD_EPOCH_MISMATCH}: {where}: "
                    f"stream_epoch={record.stream_epoch!r} != "
                    f"report.stream_epoch={self._report.stream_epoch!r}")
            binding = bindings.get(record.instrument_id)
            if binding is None:
                raise SourceReadError(
                    SOURCE_PROVENANCE_INVALID,
                    f"{_RECORD_BINDING_MISMATCH}: {where}: "
                    f"instrument_id={record.instrument_id!r} вне "
                    "привязок отчёта")
            if (record.figi, record.ticker) != binding:
                raise SourceReadError(
                    SOURCE_PROVENANCE_INVALID,
                    f"{_RECORD_BINDING_MISMATCH}: {where}: "
                    f"(figi={record.figi!r}, ticker={record.ticker!r}) != "
                    f"привязка {binding!r}")
            if record.event_id in seen_event_ids:
                raise SourceReadError(
                    SOURCE_PROVENANCE_INVALID,
                    f"{_DUPLICATE_EVENT}: {where}: дубликат event_id="
                    f"{record.event_id!r} (I-6)")
            seen_event_ids.add(record.event_id)
            previous = previous_by_instrument.get(record.instrument_id)
            if previous is not None:
                if record.sequence_number == previous:
                    raise SourceReadError(
                        SOURCE_PROVENANCE_INVALID,
                        f"{_SEQUENCE_COLLISION}: {where}: коллизия "
                        f"sequence_number={record.sequence_number} "
                        f"instrument_id={record.instrument_id!r}")
                if record.sequence_number < previous:
                    raise SourceReadError(
                        SOURCE_PROVENANCE_INVALID,
                        f"{_ORDER_VIOLATION}: {where}: "
                        f"sequence_number={record.sequence_number} после "
                        f"{previous} (порядок доставки нарушен; никакой "
                        "пересортировки)")
            previous_by_instrument[record.instrument_id] = \
                record.sequence_number
        # шаг 4: перекрестная сверка записей с барами набора (все
        # инструменты: DELIVERED-отчёт — единое доказательство приёмки)
        for bound_instrument, (figi, ticker) in bindings.items():
            entry = self._manifest_entry_for(figi, ticker)
            self._verify_records_against_dataset(bindings, figi, entry)

    def _verify_records_against_dataset(self, bindings, figi: str,
                                        entry: Any) -> None:
        where = f"figi={figi!r}"
        try:
            bars = self._dataset.bars(figi)
        except Exception as error:
            raise SourceReadError(
                SOURCE_PROVENANCE_INVALID,
                f"{_DATASET_READ_FAILED}: {where}: dataset.bars "
                f"отказал: {type(error).__name__}: {error}") from error
        if not isinstance(bars, (tuple, list)) or not bars:
            raise SourceReadError(
                SOURCE_PROVENANCE_INVALID,
                f"{_DATASET_READ_FAILED}: {where}: набор баров пуст или "
                f"не кортеж: {bars!r}")
        bars_by_time: "dict[str, Any]" = {}
        for bar in bars:
            if bar.event_time in bars_by_time:
                raise SourceReadError(
                    SOURCE_PROVENANCE_INVALID,
                    f"{_DATASET_AMBIGUOUS_BAR}: {where}: дубликат "
                    f"event_time={bar.event_time!r} в наборе (fail-"
                    "closed)")
            bars_by_time[bar.event_time] = bar
        instrument_records = [
            record for record in self._report.events
            if record.instrument_id in bindings
            and bindings[record.instrument_id][0] == figi]
        for record in instrument_records:
            bar = bars_by_time.get(record.event_time)
            if bar is None:
                raise SourceReadError(
                    SOURCE_PROVENANCE_INVALID,
                    f"{_MISSING_BAR}: {where}: event_time="
                    f"{record.event_time!r} отсутствует в наборе — "
                    "запись события без бара (ТЗ §5(7); никакой "
                    "синтетики)")
            for field in _OHLCV_FIELDS:
                if getattr(record, field) != getattr(bar, field):
                    raise SourceReadError(
                        SOURCE_PROVENANCE_INVALID,
                        f"{_OHLCV_MISMATCH}: {where}: {field} записи "
                        f"{record.event_id!r} "
                        f"({getattr(record, field)!r}) != бара "
                        f"({getattr(bar, field)!r}) — запись и набор "
                        "противоречивы (ТЗ §5(7))")
        if len(instrument_records) != entry.bar_count:
            raise SourceReadError(
                SOURCE_PROVENANCE_INVALID,
                f"{_INSTRUMENT_COUNT_MISMATCH}: {where}: записей "
                f"{len(instrument_records)} != manifest.bar_count="
                f"{entry.bar_count} — DELIVERED-отчёт обязан быть "
                "полным (ТЗ §5(4))")

    # --- шаг 5: выдача записей запрошенного потока --------------------------------

    def _collect_instrument_records(
            self, instrument_id: str) -> Tuple[Mapping, ...]:
        served: "list[Mapping]" = []
        for record in self._report.events:
            if record.instrument_id != instrument_id:
                continue
            served.append(MappingProxyType({
                "event_id": record.event_id,
                "event_type": record.event_type,
                "instrument_id": record.instrument_id,
                "event_time": record.event_time,
                "sequence_number": record.sequence_number,
                "stream_epoch": record.stream_epoch,
                "open": record.open,
                "high": record.high,
                "low": record.low,
                "close": record.close,
                "volume": record.volume,
            }))
        return tuple(served)


# --- детерминированный provenance (ТЗ §9(4); G-5) ------------------------------

@dataclass(frozen=True)
class HistoricalProvisioningProvenance:
    """Детерминированный provenance provisioning окна (ТЗ §9: «сохранять
    детерминированную provenance»): identity запроса, состояние отчёта,
    статус провайдера, параметры конверта при наличии, typed reason при
    отказе. Никакого wall-clock времени, случайных идентификаторов или
    environment-значений."""

    runtime_instance_id: str
    execution_run_id: str
    instrument_id: str
    stream_epoch: int
    bound_event_id: str
    bound_event_sequence: int
    min_bars_required: Optional[int]
    dataset_sha256: Optional[str]
    report_status: Optional[str]
    report_execution_run_id: Optional[str]
    report_stream_epoch: Optional[int]
    provider_status: str                 # PROVISIONED/MISSING/INVALID
    historical_context_status: Optional[str]
    historical_context_sha256: Optional[str]
    window_size: Optional[int]
    oldest_sequence: Optional[int]
    newest_sequence: Optional[int]
    reason: Optional[str]

    def __post_init__(self) -> None:
        if self.provider_status not in _PROVIDER_STATUSES:
            raise ValueError(
                "HistoricalProvisioningProvenance: provider_status "
                f"{self.provider_status!r} вне закрытого словаря "
                f"{list(_PROVIDER_STATUSES)}")


@dataclass(frozen=True)
class HistoricalProvisioningOutcome:
    """Типизированный результат provisioning окна (ТЗ §9; G-2/G-4).

    provider_status — статус провайдера БЕЗ перемаппинга; context —
    конверт TC-2, передаваемый ОТДЕЛЬНЫМ каналом (BlockExecutionContext
    v1 не затрагивается и не импортируется); reason — typed reason
    провайдера/wiring."""

    provider_status: HistoricalProviderStatus
    context: Optional[HistoricalContext]
    reason: Optional[str]
    provenance: HistoricalProvisioningProvenance

    def __post_init__(self) -> None:
        if not isinstance(self.provider_status, HistoricalProviderStatus):
            raise ValueError(
                "HistoricalProvisioningOutcome: 'provider_status': "
                "ожидается HistoricalProviderStatus; получено "
                f"{type(self.provider_status).__name__}")
        if self.provider_status is HistoricalProviderStatus.PROVISIONED:
            if not isinstance(self.context, HistoricalContext):
                raise ValueError(
                    "HistoricalProvisioningOutcome: PROVISIONED обязан "
                    "нести конверт отдельным каналом")
            if self.reason is not None:
                raise ValueError(
                    "HistoricalProvisioningOutcome: PROVISIONED не несёт "
                    f"reason (получено {self.reason!r})")
        else:
            if self.context is not None:
                raise ValueError(
                    "HistoricalProvisioningOutcome: "
                    f"{self.provider_status.value} не несёт конверта "
                    "(оконный конверт не построен)")
            if isinstance(self.reason, bool) or \
                    not isinstance(self.reason, str) or not self.reason:
                raise ValueError(
                    "HistoricalProvisioningOutcome: "
                    f"{self.provider_status.value} требует непустой "
                    f"typed reason; получено {self.reason!r}")


# --- wiring (ТЗ §9) -------------------------------------------------------------

class HistoricalContextWiring:
    """Stage D provisioning glue (§9): явные identity/bound event ->
    провайдер -> приёмка конверта -> отдельный канал + provenance.

    * Экземпляр stateless по окну: держит ТОЛЬКО read-only источник;
      провайдер конструируется НА КАЖДЫЙ provisioning (никакого кэша).
    * min_bars_required проходит БЕЗ изменений (None = порог не заявлен,
      безопасный режим до OD-4; никаких собственных минимумов).
    * Решение exit-условий, ExitResult, сигналы, ордера, fills, мутации
      dataset/runtime и активация исполнения ЗАПРЕЩЕНЫ.
    * Отказы ДО вызова провайдера — typed exception (закрытый словарь
      причин); пост-провайдерные защитные исходы — INVALID-результаты.
    """

    def __init__(self, dataset: Any, report: Any) -> None:
        self._source = HistoricalDatasetDeliveryWindowSource(dataset,
                                                             report)
        # детерминированные поля provenance (замороженные объекты);
        # отчёт хранится ТОЛЬКО для чтения events при доказательстве
        # подлинности bound event (Correction 01) — read-only
        self._report = report
        self._dataset_sha256: str = dataset.manifest.dataset_sha256
        self._report_status: str = report.status
        self._report_run_id: str = report.execution_run_id
        self._report_epoch: int = report.stream_epoch

    def provision(self, *, runtime_instance_id: str,
                  execution_run_id: str, instrument_id: str,
                  stream_epoch: int, bound_event_id: str,
                  bound_event_sequence: int,
                  min_bars_required: Optional[int]
                  ) -> HistoricalProvisioningOutcome:
        """Одна операция provisioning окна для явной identity + bound
        event (ТЗ §9). Отчёт обязан относиться к ТОМУ ЖЕ execution_run_id
        и stream_epoch (ТЗ §5(3)) — иначе typed отказ ДО провайдера.
        Подлинность bound event доказывается ПО DeliveryReport.events ДО
        вызова провайдера и до построения конверта (Correction 01)."""
        # 1) явная identity -> запрос (структурные отказы — typed;
        #    типы значений строго: bool/строки/отрицательные sequence
        #    отклоняются валидацией HistoricalWindowRequest)
        try:
            request = HistoricalWindowRequest(
                runtime_instance_id=runtime_instance_id,
                execution_run_id=execution_run_id,
                instrument_id=instrument_id,
                stream_epoch=stream_epoch,
                bound_event_id=bound_event_id,
                bound_event_sequence=bound_event_sequence,
                min_bars_required=min_bars_required)
        except ValueError as error:
            raise HistoricalContextProvisioningError(
                WIRING_IDENTITY_STRUCTURE_INVALID,
                f"identity/bound event: {error}") from error

        # 2) перекрестные сверки identity против отчёта (ТЗ §5(3);
        #    G-3-прецедент: без подстановок)
        if self._report_run_id != request.execution_run_id:
            raise HistoricalContextProvisioningError(
                WIRING_RUN_IDENTITY_MISMATCH,
                f"report.execution_run_id {self._report_run_id!r} != "
                f"запрошенного {request.execution_run_id!r} — отчёт "
                "чужого прогона")
        if self._report_epoch != request.stream_epoch:
            raise HistoricalContextProvisioningError(
                WIRING_STREAM_EPOCH_MISMATCH,
                f"report.stream_epoch {self._report_epoch!r} != "
                f"запрошенного {request.stream_epoch!r} — отчёт чужой "
                "эпохи потока")

        # 3) АУТЕНТИЧНОСТЬ BOUND EVENT (Correction 01; ТЗ §4) — ДО
        #    вызова провайдера и до построения HistoricalContext:
        #    3a) полный конвейер provenance источника (уже действующие
        #        проверки отчёта: DELIVERED, dataset_sha256, счётчики,
        #        bindings, BAR_CLOSED, отсутствие дубликатов/коллизий/
        #        нарушений порядка, перекрестная сверка с набором —
        #        условие 6 ТЗ коррекции). Отказ конвейера проецируется
        #        в типизированный outcome ТОЧНО как классификация
        #        провайдера (поведение Stage D сохранено); провайдер
        #        при отказе НЕ вызывается (никакого контекста до
        #        завершения всех проверок).
        try:
            self._source.read_accepted_records(
                instrument_id=request.instrument_id,
                stream_epoch=request.stream_epoch)
        except SourceReadError as error:
            return self._outcome_from_source_error(request, error)
        #    3b) доказательство привязки ПО DeliveryReport.events:
        #        ровно одна запись с этим event_id; её sequence_number
        #        (строгий int, bool запрещён), instrument_id,
        #        stream_epoch точно равны запрошенным; event_type ==
        #        BAR_CLOSED. Любой отказ — typed exception; никакого
        #        «ближайшего» события, никаких подмен ID<->sequence,
        #        никакого автопоиска другого инструмента.
        self._verify_bound_event_authenticity(request)

        # 4) провайдер НА КАЖДЫЙ вызов (никакого кэша, P-11-линейка)
        provider = HistoricalContextProvider(self._source, request)
        result = provider.build_for_event()

        # 5) защитная проверка инвариантов результата (adversarial;
        #    типизированный INVALID-исход, не исключение)
        if not self._result_invariants_ok(result):
            return self._outcome_invalid(
                request, WIRING_RESULT_INVARIANT_VIOLATED,
                f"результат провайдера violates инварианты "
                f"(status={getattr(result, 'status', None)!r}) — "
                "доставка запрещена (fail-closed)")

        # 6) приёмка конверта: точное равенство identity + пересчёт
        #    self-hash (tamper detection; ATD-9; прецедент класса B)
        context = result.context
        if context is not None and not self._reception_ok(context,
                                                          request):
            return self._outcome_invalid(
                request, WIRING_CONTEXT_RECEPTION_FAILED,
                "конверт не прошёл приёмку (identity/само-хеш) — "
                "доставка запрещена (fail-closed)")

        return HistoricalProvisioningOutcome(
            provider_status=result.status,
            context=result.context,
            reason=result.reason,
            provenance=self._provenance(request, result))

    # --- Correction 01: доказательство подлинности bound event -------

    def _verify_bound_event_authenticity(
            self, request: HistoricalWindowRequest) -> None:
        """Доказательство подлинности bound event ПО DeliveryReport.events
        (Correction 01; ТЗ коррекции §4). Вызывается ПОСЛЕ успешного
        прогона полного provenance-конвейера источника (условие 6:
        запись удовлетворяет уже действующим проверкам provenance и
        identity отчёта) и ДО конструирования HistoricalContextProvider.

        Устанавливает ровно и только по прямым сравнениям (никакого
        «ближайшего» события, никаких подмен, никакой пересортировки,
        отсутствие доказательства = отказ):
          1. существует РОВНО одна запись с event_id == bound_event_id;
          2. её sequence_number — строгий int (bool запрещён;
             True == 1 не проходит) и точно равен bound_event_sequence;
          3. её instrument_id точно равен запрошенному;
          4. её stream_epoch точно равен запрошенному;
          5. её event_type == BAR_CLOSED.
        Любое нарушение — HistoricalContextProvisioningError (закрытый
        словарь причин wiring); HistoricalContext не строится.
        """
        report = self._report
        matches: "list[tuple[int, Any]]" = []
        for position, record in enumerate(report.events):
            event_id = _attr(record, "event_id")
            if event_id is not _MISSING and \
                    event_id == request.bound_event_id:
                matches.append((position, record))
        if not matches:
            raise HistoricalContextProvisioningError(
                WIRING_BOUND_EVENT_NOT_PROVEN,
                f"event_id={request.bound_event_id!r} отсутствует среди "
                f"{len(report.events)} записей DeliveryReport.events — "
                "пара ID/sequence не доказана как одно реально "
                "принятое событие (отсутствие доказательства = отказ; "
                "fail-closed)")
        if len(matches) > 1:
            raise HistoricalContextProvisioningError(
                WIRING_BOUND_EVENT_DUPLICATE,
                f"event_id={request.bound_event_id!r} встречается "
                f"{len(matches)} раза в DeliveryReport.events — ровно "
                "одна запись обязательна (fail-closed)")
        position, record = matches[0]
        where = f"запись {position} DeliveryReport.events"
        # (2) sequence_number: строгий тип ДО равенства (bool
        #     запрещён; True == 1 не проходит молча) + точное равенство
        record_sequence = _attr(record, "sequence_number")
        if isinstance(record_sequence, bool) or \
                not isinstance(record_sequence, int):
            raise HistoricalContextProvisioningError(
                WIRING_BOUND_EVENT_SEQUENCE_TYPE_INVALID,
                f"{where}: sequence_number={record_sequence!r} (тип "
                f"{type(record_sequence).__name__}) не является int "
                "(bool запрещён; порядок СОБСТВЕННОГО BAR_CLOSED "
                "события, §6.8.2/I-4) — подлинность пары не доказана")
        if record_sequence != request.bound_event_sequence:
            raise HistoricalContextProvisioningError(
                WIRING_BOUND_EVENT_SEQUENCE_MISMATCH,
                f"{where}: sequence_number={record_sequence} != "
                f"переданного bound_event_sequence="
                f"{request.bound_event_sequence} — ID и sequence не "
                "принадлежат одному принятому событию (никакой "
                "подмены sequence по ID и наоборот)")
        # (3) instrument_id записи точно равен запрошенному (строгий
        #     тип: только непустая строка способна совпасть с
        #     валидированным запросом)
        record_instrument = _attr(record, "instrument_id")
        if isinstance(record_instrument, bool) or \
                not isinstance(record_instrument, str) or \
                not record_instrument or \
                record_instrument != request.instrument_id:
            raise HistoricalContextProvisioningError(
                WIRING_BOUND_EVENT_INSTRUMENT_MISMATCH,
                f"{where}: instrument_id={record_instrument!r} != "
                f"запрошенного {request.instrument_id!r} — bound "
                "event чужого инструмента (никакого автопоиска "
                "другого инструмента)")
        # (4) stream_epoch записи точно равен запрошенному (тип
        #     строгий: bool запрещён; True == 1 не проходит)
        record_epoch = _attr(record, "stream_epoch")
        if isinstance(record_epoch, bool) or \
                not isinstance(record_epoch, int) or \
                record_epoch != request.stream_epoch:
            raise HistoricalContextProvisioningError(
                WIRING_BOUND_EVENT_EPOCH_MISMATCH,
                f"{where}: stream_epoch={record_epoch!r} != "
                f"запрошенного {request.stream_epoch!r} — bound "
                "event чужой эпохи потока")
        # (5) event_type записи — BAR_CLOSED
        record_type = _attr(record, "event_type")
        if record_type != EVENT_TYPE_BAR_CLOSED:
            raise HistoricalContextProvisioningError(
                WIRING_BOUND_EVENT_TYPE_NOT_BAR_CLOSED,
                f"{where}: event_type={record_type!r} != "
                f"{EVENT_TYPE_BAR_CLOSED!r} — bound event не является "
                "принятым BAR_CLOSED событием (никакой трактовки "
                "отсутствия доказательства как разрешения)")

    # --- служебные ------------------------------------------------------------------

    @staticmethod
    def _result_invariants_ok(result: HistoricalContextResult) -> bool:
        """Защитная перекрестная проверка инвариантов результата
        провайдера (status/context/reason согласованы)."""
        if not isinstance(result, HistoricalContextResult):
            return False
        if result.status is HistoricalProviderStatus.PROVISIONED:
            return isinstance(result.context, HistoricalContext) and \
                result.reason is None
        return result.context is None and \
            isinstance(result.reason, str) and bool(result.reason)

    @staticmethod
    def _reception_ok(context: HistoricalContext,
                      request: HistoricalWindowRequest) -> bool:
        """Приёмка конверта: точное равенство identity запроса и bound
        event + пересчитанный self-hash (никаких допусков)."""
        if context.runtime_instance_id != request.runtime_instance_id:
            return False
        if context.execution_run_id != request.execution_run_id:
            return False
        if context.instrument_id != request.instrument_id:
            return False
        if context.stream_epoch != request.stream_epoch:
            return False
        if context.bound_event.event_id != request.bound_event_id:
            return False
        if context.bound_event.sequence_number != \
                request.bound_event_sequence:
            return False
        return recomputed_historical_context_sha256(context) == \
            context.historical_context_sha256

    def _provenance(self, request: HistoricalWindowRequest,
                    result: HistoricalContextResult
                    ) -> HistoricalProvisioningProvenance:
        context = result.context
        if context is not None:
            bars = context.bars
            return HistoricalProvisioningProvenance(
                runtime_instance_id=request.runtime_instance_id,
                execution_run_id=request.execution_run_id,
                instrument_id=request.instrument_id,
                stream_epoch=request.stream_epoch,
                bound_event_id=request.bound_event_id,
                bound_event_sequence=request.bound_event_sequence,
                min_bars_required=request.min_bars_required,
                dataset_sha256=self._dataset_sha256,
                report_status=self._report_status,
                report_execution_run_id=self._report_run_id,
                report_stream_epoch=self._report_epoch,
                provider_status=result.status.value,
                historical_context_status=context.status.value,
                historical_context_sha256=context
                .historical_context_sha256,
                window_size=len(bars),
                oldest_sequence=context.oldest_sequence,
                newest_sequence=context.newest_sequence,
                reason=None)
        return HistoricalProvisioningProvenance(
            runtime_instance_id=request.runtime_instance_id,
            execution_run_id=request.execution_run_id,
            instrument_id=request.instrument_id,
            stream_epoch=request.stream_epoch,
            bound_event_id=request.bound_event_id,
            bound_event_sequence=request.bound_event_sequence,
            min_bars_required=request.min_bars_required,
            dataset_sha256=self._dataset_sha256,
            report_status=self._report_status,
            report_execution_run_id=self._report_run_id,
            report_stream_epoch=self._report_epoch,
            provider_status=result.status.value,
            historical_context_status=None,
            historical_context_sha256=None,
            window_size=None,
            oldest_sequence=None,
            newest_sequence=None,
            reason=result.reason)

    def _outcome_invalid(self, request: HistoricalWindowRequest,
                         reason: str, detail: str
                         ) -> HistoricalProvisioningOutcome:
        return self._outcome_typed(request,
                                   HistoricalProviderStatus.INVALID,
                                   reason, detail)

    def _outcome_typed(self, request: HistoricalWindowRequest,
                       status: HistoricalProviderStatus, reason: str,
                       detail: str) -> HistoricalProvisioningOutcome:
        """Типизированный отказ-исход (не исключение): MISSING/INVALID
        с закрытым reason и детерминированным provenance (G-5: никаких
        часов/случая/environment). Конверт при отказе не строится."""
        provenance = HistoricalProvisioningProvenance(
            runtime_instance_id=request.runtime_instance_id,
            execution_run_id=request.execution_run_id,
            instrument_id=request.instrument_id,
            stream_epoch=request.stream_epoch,
            bound_event_id=request.bound_event_id,
            bound_event_sequence=request.bound_event_sequence,
            min_bars_required=request.min_bars_required,
            dataset_sha256=self._dataset_sha256,
            report_status=self._report_status,
            report_execution_run_id=self._report_run_id,
            report_stream_epoch=self._report_epoch,
            provider_status=status.value,
            historical_context_status=None,
            historical_context_sha256=None,
            window_size=None,
            oldest_sequence=None,
            newest_sequence=None,
            reason=f"{reason}: {detail}")
        return HistoricalProvisioningOutcome(
            provider_status=status, context=None,
            reason=provenance.reason, provenance=provenance)

    def _outcome_from_source_error(
            self, request: HistoricalWindowRequest,
            error: SourceReadError) -> HistoricalProvisioningOutcome:
        """Точная проекция классификации источника провайдером (ТЗ §6:
        SOURCE_UNAVAILABLE -> MISSING; provenance/records -> INVALID;
        неизвестный reason — как есть) на outcome wiring.

        Correction 01: provenance-конвейер выполняется ДО провайдера;
        чтобы поведение Stage D для отказов конвейера осталось
        неизменным (ранее конвейер отказывал на чтении ВНУТРИ
        провайдера и классифицировался им), проекция повторяет
        классификацию провайдера строка в строку (те же reason/detail
        строки: "<reason>: read_accepted_records: <detail>")."""
        detail = f"read_accepted_records: {error.detail}"
        if error.reason == SOURCE_UNAVAILABLE:
            return self._outcome_typed(
                request, HistoricalProviderStatus.MISSING,
                REASON_SOURCE_UNAVAILABLE, detail)
        mapped = _SOURCE_REASON_TO_RESULT_REASON.get(error.reason,
                                                     error.reason)
        return self._outcome_typed(
            request, HistoricalProviderStatus.INVALID, mapped, detail)


__all__ = [
    "HistoricalDatasetDeliveryWindowSource",
    "HistoricalContextProvisioningError",
    "HistoricalProvisioningProvenance",
    "HistoricalProvisioningOutcome",
    "HistoricalContextWiring",
    "WIRING_SOURCE_STRUCTURE_INVALID",
    "WIRING_IDENTITY_STRUCTURE_INVALID",
    "WIRING_RUN_IDENTITY_MISMATCH",
    "WIRING_STREAM_EPOCH_MISMATCH",
    "WIRING_BOUND_EVENT_NOT_PROVEN",
    "WIRING_BOUND_EVENT_DUPLICATE",
    "WIRING_BOUND_EVENT_SEQUENCE_TYPE_INVALID",
    "WIRING_BOUND_EVENT_SEQUENCE_MISMATCH",
    "WIRING_BOUND_EVENT_INSTRUMENT_MISMATCH",
    "WIRING_BOUND_EVENT_EPOCH_MISMATCH",
    "WIRING_BOUND_EVENT_TYPE_NOT_BAR_CLOSED",
    "WIRING_RESULT_INVARIANT_VIOLATED",
    "WIRING_CONTEXT_RECEPTION_FAILED",
]
