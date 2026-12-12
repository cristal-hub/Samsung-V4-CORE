# historical_engine/results.py
# SAMSUNG V4 — HISTORICAL ENGINE, TASK HE-4-IMPLEMENTATION-01.
# HISTORICAL RUN RESULTS & METRICS COLLECTOR.
# IMPLEMENTATION — READ-ONLY / DETERMINISTIC.
#
# РЕЖИМ ПРОЕКТА (без изменений, не нарушается):
# READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE
# ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC EXECUTION
# ACTIVATION / STRATEGY LOGIC: UNCHANGED / NO THRESHOLD OPTIMIZATION /
# NO FILTER INSTALLATION.
#
# НАЗНАЧЕНИЕ (ТЗ HE-4 §1): детерминированный read-only сборщик и
# НЕИЗМЕНЯЕМАЯ модель результатов исторического прогона. HE-4 собирает
# и представляет то, что существующий контур HE-1/HE-2/HE-3 ФАКТИЧЕСКИ
# сделал, исключительно через ПРИНЯТЫЕ публичные API:
#   * HE-1: HistoricalDataset + HistoricalDatasetManifest (provenance);
#   * HE-2: DeliveryReport/DeliveryRecord (события и доставка);
#   * HE-3: VirtualIntegration.layer_journals (ReaderJournal,
#     SignalJournal, RiskJournal, PositionJournal, ExecutionJournal),
#     DecisionJournal (H6), ExecutionEngine.snapshot(),
#     VirtualPositionManager.position_view(), RunIdentity (AL-1);
#   * H.2: validators.canonical.canonical_json/canonical_sha256
#     (единственная принятая канонизация).
#
# ЧТО ЭТО НЕ (ТЗ §2/§9): НЕ торговый компонент; НИКАКОЙ стратегии,
# сигналов, порогов, фильтров; НИКАКОГО исполнения (исполнение не
# включается, VirtualOrder/VirtualFill НЕ создаются, позиции НЕ
# изобретаются); НИКАКОЙ persistence/resume/checkpoint/export;
# НИКАКИХ записей файлов, сети, системных часов, случайности,
# окружения; НИКАКОГО доступа к приватным атрибутам защищённых
# пакетов (только публичные API; проверяется AST-тестом).
#
# СЕМАНТИКА МЕТРИК (ТЗ §6): каждое скалярное наблюдение имеет ЯВНОЕ
# состояние (MetricValue.state):
#   MEASURED       — есть подтверждающая запись публичного источника;
#   UNAVAILABLE    — источник существует, но данных в этом прогоне нет
#                    (например, ноль virtual fills при выключенном
#                    исполнении) — НЕ представляется нулём;
#   NOT_APPLICABLE — к данному прогону метрика неприменима;
#   NOT_COLLECTED  — сборщик не имеет ратифицированного определения
#                    или публичного источника (например, completed
#                    trades) — НЕ вычисляется и НЕ выдумывается.
# Счётчики записей журналов (закрытые словари kind) — значимые нули:
# источник (журнал) присутствует и прочитан.
#
# ЗАКРЫТЫЕ СЛОВАРИ Импортируются, НЕ переопределяются: DecisionKind
# (H6), DECISION_KIND_VALUES и kind'ы журнала Reader'а (H7.0),
# SIGNAL_KIND_VALUES и kind'ы SignalJournal (H7.1), VERDICT_STATUS_VALUES
# и kind'ы RiskJournal (H7.2.5), POSITION_JOURNAL_KINDS и
# POSITION_STATUS_VALUES/POSITION_TRANSITION_KINDS (H7.3.1),
# EXECUTION_RECORD_KINDS и EXECUTION_REASON_CODES (H7.5). Неизвестный
# kind/статус — типизированный fail-closed отказ (расширение словаря —
# отдельное решение владельца), никакой «тихой» перекатегоризации.
#
# ДЕТЕРМИНИЗМ (ТЗ §7): одинаковые входные снимки -> бит-в-бит
# одинаковый канонический результат. Порядок: таксономии в
# объявленном порядке закрытых словарей; инструменты — канонический
# порядок манифеста HE-1 (сортировка по FIGI); ни случайных значений,
# ни системных часов, ни путей машины в хешах. result_sha256 =
# canonical_sha256 полного канонического payload РЕЗУЛЬТАТА без самого
# поля result_sha256 (самохеширование невозможно); канонизация —
# canonical_json H.2 (sort_keys, компактные разделители, ensure_ascii,
# отклонение NaN/не-JSON типов).
#
# ИЗМЕНЯЕМОСТЬ: все структуры — frozen dataclasses; отображения
# упаковываются в MappingProxyType (поверхностная неизменяемость
# публичного представления; записи журналов уже deep-frozen в H6/H7).

from __future__ import annotations

import math
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping, Optional, Sequence, Tuple, Union

from validators.canonical import canonical_json, canonical_sha256

# --- закрытые таксономии принятых стадий (ПУБЛИЧНЫЕ экспорты) ---------------

from decision_engine import DecisionKind
from decision_engine.decision_journal import (
    KIND_CADENCE_NOT_SELECTED,
    KIND_DELIVERY_FAILURE,
    KIND_RESET,
)
from decision_stream import (
    ALLOWED_RECORD_KINDS as READER_RECORD_KINDS,
    DECISION_KIND_VALUES,
    RECORD_KIND_DELIVERY_FAILURE as READER_KIND_DELIVERY_FAILURE,
    RECORD_KIND_READER_EVALUATION_ERROR,
)
from risk_gate import VERDICT_STATUS_VALUES
from risk_gate.journal import (
    ALLOWED_RECORD_KINDS as RISK_JOURNAL_RECORD_KINDS,
    RECORD_KIND_RISK_GATE_EVALUATION_ERROR,
    RECORD_KIND_RISK_GATE_INTEGRITY_VIOLATION,
    RECORD_KIND_RESET as RISK_KIND_RESET,
    RECORD_KIND_RESET_REPEAT as RISK_KIND_RESET_REPEAT,
    RECORD_KIND_VERDICT,
)
from signal_interpretation import SIGNAL_KIND_VALUES
from signal_interpretation.journal import (
    ALLOWED_RECORD_KINDS as SIGNAL_JOURNAL_RECORD_KINDS,
    RECORD_KIND_INTERPRETER_EVALUATION_ERROR,
    RECORD_KIND_RESET as SIGNAL_KIND_RESET,
    RECORD_KIND_RESET_REPEAT as SIGNAL_KIND_RESET_REPEAT,
    RECORD_KIND_SIGNAL,
)
from virtual_execution import (
    EXECUTION_REASON_CODES,
    EXECUTION_RECORD_KINDS,
)
from virtual_position import (
    POSITION_JOURNAL_KINDS,
    POSITION_STATUS_VALUES,
    POSITION_TRANSITION_KINDS,
)

# --- HE-1 / HE-2 (собственный пакет, публичные типы) --------------------------

from historical_engine.data_source import (
    HistoricalDataset,
    HistoricalDatasetManifest,
    HistoricalInstrumentManifestEntry,
)
from historical_engine.event_driver import DeliveryReport

__all__ = [
    "RUN_RESULT_SCHEMA_VERSION",
    "METRIC_STATE_MEASURED",
    "METRIC_STATE_UNAVAILABLE",
    "METRIC_STATE_NOT_APPLICABLE",
    "METRIC_STATE_NOT_COLLECTED",
    "DELIVERY_STATUS_VALUES",
    "ORDER_CREATION_PERMITTED_BY_CONFIG_GATE",
    "ORDER_CREATION_NOT_PERMITTED",
    "HistoricalRunResultsError",
    "HistoricalRunSourcesError",
    "HistoricalRunRecordError",
    "MetricValue",
    "InstrumentProvenanceEntry",
    "RunIdentitySection",
    "DatasetProvenanceSection",
    "EventProcessingSection",
    "DecisionStatisticsSection",
    "SignalStatisticsSection",
    "RiskStatisticsSection",
    "ExecutionStatisticsSection",
    "PositionStatisticsSection",
    "ProfitabilityMetricsSection",
    "HistoricalRunResult",
    "HistoricalRunSources",
    "HistoricalRunResultsCollector",
]


# --- константы контракта результата ------------------------------------------

RUN_RESULT_SCHEMA_VERSION = "historical_run_result_v1"
"""Версия схемы канонического результата HE-4 (закрытая константа
стадии; изменение — отдельное решение владельца)."""

METRIC_STATE_MEASURED = "MEASURED"
METRIC_STATE_UNAVAILABLE = "UNAVAILABLE"
METRIC_STATE_NOT_APPLICABLE = "NOT_APPLICABLE"
METRIC_STATE_NOT_COLLECTED = "NOT_COLLECTED"
"""Закрытый набор состояний MetricValue (ТЗ §6: различать zero /
unavailable / not applicable / not collected)."""

METRIC_STATE_VALUES: Tuple[str, ...] = (
    METRIC_STATE_MEASURED,
    METRIC_STATE_UNAVAILABLE,
    METRIC_STATE_NOT_APPLICABLE,
    METRIC_STATE_NOT_COLLECTED,
)

DELIVERY_STATUS_VALUES: Tuple[str, ...] = (
    "DELIVERED",
    "STOPPED_CLOCK_ERROR",
    "STOPPED_DELIVERY_ERROR",
    "STOPPED_RUNTIME_REJECTION",
)
"""Документированный закрытый набор статусов DeliveryReport (ТЗ HE-2
§10, комментарий поля DeliveryReport.status). Неизвестный статус —
fail-closed."""

ORDER_CREATION_PERMITTED_BY_CONFIG_GATE = "PERMITTED_BY_CONFIG_GATE"
ORDER_CREATION_NOT_PERMITTED = "EXECUTION_NOT_PERMITTED"
"""Состояние КОНФИГУРАЦИОННОГО ГЕЙТА создания ордеров
ExecutionEngine (Коррекция B HE-4-A: значение однозначно описывает
гейт конфигурации, а НЕ фактическое разрешение конкретной сделки).

  * ORDER_CREATION_NOT_PERMITTED — РОВНО публичная причина
    EXECUTION_NOT_PERMITTED закрытого словаря H7.5 (ED-18); честно
    отражает execution_enabled=False (семантика не изменена);
  * ORDER_CREATION_PERMITTED_BY_CONFIG_GATE — конфигурационный гейт
    ExecutionEngine включён (execution_enabled: True); это НЕ
    доказывает, что конкретное решение прошло RiskGate, и НЕ
    доказывает, что конкретный ордер создан или разрешён: фактические
    исходы ордеров/fills представляются ТОЛЬКО orders_created /
    fills_created / order_not_created_by_reason и записями
    ExecutionJournal.

Любое из значений — представление конфигурации, а НЕ «неудачная
сделка» и НЕ убыток стратегии (ТЗ HE-4 §5.F)."""

DECISION_NON_DECISION_KINDS: Tuple[str, ...] = (
    KIND_RESET,
    KIND_DELIVERY_FAILURE,
    KIND_CADENCE_NOT_SELECTED,
)
"""Закрытый набор НЕ-решающих kind'ов DecisionJournal (H6
decision_journal.py: KIND_RESET/KIND_DELIVERY_FAILURE/
KIND_CADENCE_NOT_SELECTED; значения совпадают с публичными константами
модуля)."""

DECISION_JOURNAL_KINDS: Tuple[str, ...] = tuple(DECISION_KIND_VALUES) + \
    DECISION_NON_DECISION_KINDS
"""Полный закрытый набор kind'ов DecisionJournal: таксономия решений
Q-6 + НЕ-решающие kind'ы."""

ERROR_RECORD_KINDS_BY_SOURCE: Mapping[str, Tuple[str, ...]] = \
    MappingProxyType({
        "DECISION_STREAM": (RECORD_KIND_READER_EVALUATION_ERROR,),
        "SIGNAL": (RECORD_KIND_INTERPRETER_EVALUATION_ERROR,),
        "RISK": (RECORD_KIND_RISK_GATE_INTEGRITY_VIOLATION,
                 RECORD_KIND_RISK_GATE_EVALUATION_ERROR),
        "POSITION": ("position_data_violation",
                     "position_evaluation_error",
                     "protocol_violation"),
        "EXECUTION": ("execution_protocol_violation",
                      "execution_evaluation_error"),
    })
"""Диагностические kind'ы ошибок/нарушений ПО СЛОЯМ (источники —
закрытые наборы kind'ов журналов H7.0/H7.1/H7.2.5/H7.3.1/H7.5).
DECISION_ERROR решений H6 учитывается в decision_statistics.decision_errors
и в processing_errors НЕ дублируется (никакого двойного счёта)."""

COMPLETED_TRADES_DETAIL = (
    "нет ратифицированного публичного интерфейса завершённых виртуальных "
    "сделок в принятой поставке; метрика не вычисляется и не изобретается "
    "(ТЗ HE-4 §5.G/§6)")
PROFITABILITY_UNAVAILABLE_DETAIL = (
    "нет виртуальных сделок в прогоне: fills_created=0 "
    "(исполнение отключено; источник ExecutionEngineSnapshot.fill_count)")
PROFITABILITY_NOT_COLLECTED_DETAIL = (
    "в прогоне есть virtual fills, но определения метрик доходности не "
    "ратифицированы в принятой поставке; расчёт запрещён (ТЗ HE-4 §6)")

PROFITABILITY_METRIC_NAMES: Tuple[str, ...] = (
    "realized_pnl",
    "win_rate",
    "profit_factor",
    "max_drawdown",
    "sharpe_ratio",
    "average_trade_return",
)
"""Закрытый набор имён метрик доходности (ТЗ HE-4 §6). HE-4 НЕ
вычисляет ни одну из них (см. ProfitabilityMetricsSection)."""


# --- типизированные ошибки (fail-closed) --------------------------------------

class HistoricalRunResultsError(Exception):
    """База типизированных ошибок HE-4 (ТЗ §8.11: некорректный вход —
    отказ, а не «починенный» результат). Атрибут: reason_code."""

    def __init__(self, message: str, *,
                 reason_code: Optional[str] = None) -> None:
        super().__init__(message)
        self.reason_code = reason_code


class HistoricalRunSourcesError(HistoricalRunResultsError):
    """Источники результата отсутствуют, не соответствуют публичным
    контрактам или взаимно не согласованы (fail-closed)."""


class HistoricalRunRecordError(HistoricalRunResultsError):
    """Запись журнала вне закрытого словаря kind/статуса или нарушен
    структурный контракт записи (fail-closed; расширение словаря —
    отдельное решение владельца)."""


# --- примитив метрики -----------------------------------------------------------

MetricValueNumber = Union[int, float]


@dataclass(frozen=True)
class MetricValue:
    """Явное состояние одного скалярного наблюдения (ТЗ §6).

    MEASURED обязано нести КОНЕЧНОЕ числовое значение (int/float, не
    bool; NaN, +inf и -inf запрещены — Коррекция A HE-4-A; обычные
    конечные числа, включая 0, разрешены);
    любое другое состояние значение НЕ несёт (None) — ноль и
    «недоступно» структурно различимы. detail — детерминированная
    поясняющая строка (без времени/окружения/путей)."""

    state: str
    value: Optional[MetricValueNumber] = None
    detail: Optional[str] = None

    def __post_init__(self) -> None:
        if self.state not in METRIC_STATE_VALUES:
            raise HistoricalRunResultsError(
                f"state {self.state!r} вне закрытого набора "
                f"{list(METRIC_STATE_VALUES)}",
                reason_code="metric_state_unknown")
        if self.state == METRIC_STATE_MEASURED:
            if isinstance(self.value, bool) or \
                    not isinstance(self.value, (int, float)):
                raise HistoricalRunResultsError(
                    "MEASURED обязано нести числовое значение "
                    f"(int/float, не bool); получено {self.value!r}",
                    reason_code="metric_value_missing")
            if isinstance(self.value, float) and \
                    not math.isfinite(self.value):
                raise HistoricalRunResultsError(
                    "MEASURED обязано нести КОНЕЧНОЕ число "
                    f"(NaN / +inf / -inf запрещены); получено "
                    f"{self.value!r}",
                    reason_code="metric_value_not_finite")
        elif self.value is not None:
            raise HistoricalRunResultsError(
                f"состояние {self.state!r} не несёт значения; получено "
                f"{self.value!r} (нуль и «недоступно» различимы "
                "структурно)",
                reason_code="metric_value_forbidden")

    def as_dict(self) -> Mapping[str, Any]:
        return {
            "state": self.state,
            "value": self.value,
            "detail": self.detail,
        }

    @staticmethod
    def measured(value: MetricValueNumber) -> "MetricValue":
        return MetricValue(state=METRIC_STATE_MEASURED, value=value)

    @staticmethod
    def unavailable(detail: str) -> "MetricValue":
        return MetricValue(state=METRIC_STATE_UNAVAILABLE, detail=detail)

    @staticmethod
    def not_applicable(detail: str) -> "MetricValue":
        return MetricValue(state=METRIC_STATE_NOT_APPLICABLE,
                           detail=detail)

    @staticmethod
    def not_collected(detail: str) -> "MetricValue":
        return MetricValue(state=METRIC_STATE_NOT_COLLECTED, detail=detail)


# --- вспомогательные функции сборки (без состояния) ---------------------------

def _zero_counts(taxonomy: Sequence[str]) -> "dict[str, int]":
    """Значимые нули по закрытому словарю (порядок объявления)."""
    return {kind: 0 for kind in taxonomy}


def _journal_records(journal: Any, *, source_name: str) -> Tuple[Mapping, ...]:
    """Публичное чтение журнала (all_records) с проверкой контракта
    count() == len(all_records()) (fail-closed)."""
    if journal is None or not callable(getattr(journal, "all_records", None)):
        raise HistoricalRunSourcesError(
            f"{source_name}: журнал обязан предоставлять публичный "
            "all_records() (контракт журналов H6/H7)",
            reason_code="journal_contract")
    records = journal.all_records()
    if not isinstance(records, (tuple, list)):
        raise HistoricalRunSourcesError(
            f"{source_name}: all_records() обязан возвращать "
            f"последовательность; получено {type(records).__name__}",
            reason_code="journal_contract")
    records = tuple(records)
    count_callable = getattr(journal, "count", None)
    if not callable(count_callable):
        raise HistoricalRunSourcesError(
            f"{source_name}: журнал обязан предоставлять публичный "
            "count() (контракт журналов H6/H7)",
            reason_code="journal_contract")
    count_value = count_callable()
    if not isinstance(count_value, int) or isinstance(count_value, bool) \
            or count_value != len(records):
        raise HistoricalRunSourcesError(
            f"{source_name}: count()={count_value!r} расходится с "
            f"len(all_records())={len(records)} (fail-closed)",
            reason_code="journal_count_mismatch")
    for record in records:
        if not isinstance(record, Mapping) or \
                not isinstance(record.get("kind"), str):
            raise HistoricalRunRecordError(
                f"{source_name}: запись обязана быть Mapping со строковым "
                f"kind; получено {type(record).__name__}",
                reason_code="record_shape_invalid")
    return records


def _validate_kinds(records: Sequence[Mapping], *,
                    allowed: Sequence[str], source_name: str) -> None:
    """Все kind'ов записей — в закрытом словаре источника (fail-closed)."""
    allowed_set = frozenset(allowed)
    for record in records:
        kind = record["kind"]
        if kind not in allowed_set:
            raise HistoricalRunRecordError(
                f"{source_name}: kind {kind!r} вне закрытого словаря "
                f"{list(allowed)} (расширение словаря — отдельное решение "
                "владельца)",
                reason_code="unknown_record_kind")


def _count_kinds(records: Sequence[Mapping], *,
                 taxonomy: Sequence[str]) -> "dict[str, int]":
    """Счётчик kind'ов записей по закрытому словарю (значимые нули).

    Подмножественная семантика: записи вне запрошенного словаря в этот
    счётчик НЕ попадают (они учтены в своём разделе; полнота покрытия
    kind'ов уже проверена fail-closed в _validate_kinds)."""
    counts = _zero_counts(taxonomy)
    allowed = frozenset(taxonomy)
    for record in records:
        kind = record["kind"]
        if kind in allowed:
            counts[kind] += 1
    return counts


def _payload_of(record: Mapping, *, source_name: str) -> Mapping:
    """payload вложенной записи журнала H7 (shape all_records():
    {record_index, kind, ..., payload, record_sha256, ...})."""
    payload = record.get("payload")
    if not isinstance(payload, Mapping):
        raise HistoricalRunRecordError(
            f"{source_name}: запись kind={record['kind']!r} без Mapping "
            "payload (контракт журналов H7 нарушен)",
            reason_code="record_shape_invalid")
    return payload


def _payload_field(payload: Mapping, field: str, *,
                   source_name: str, kind: str) -> str:
    value = payload.get(field)
    if not isinstance(value, str) or not value:
        raise HistoricalRunRecordError(
            f"{source_name}: запись kind={kind!r} без строкового поля "
            f"{field!r} в payload (контракт as_dict() источника)",
            reason_code="payload_field_missing")
    return value


def _sorted_tuple_strings(values: Sequence[str]) -> Tuple[str, ...]:
    return tuple(sorted(str(value) for value in values))


def _frozen_mapping(mapping: Mapping) -> Mapping:
    return MappingProxyType(dict(mapping))


# --- разделы результата (A-G; неизменяемые) ------------------------------------

@dataclass(frozen=True)
class InstrumentProvenanceEntry:
    """Происхождение ОДНОГО инструмента (verbatim из публичного
    манифеста HE-1; порядок — канонический манифеста, сортировка по
    FIGI). source_name — basename из манифеста HE-1 (абсолютные пути
    исключены на уровне HE-1: «в хеши не входит», data_source.py)."""

    figi: str
    ticker: str
    uid: Optional[str]
    source_name: str
    file_sha256: str
    bar_count: int
    first_event_time: str
    last_event_time: str
    is_complete_provided: bool

    def as_dict(self) -> Mapping[str, Any]:
        return {
            "figi": self.figi,
            "ticker": self.ticker,
            "uid": self.uid,
            "source_name": self.source_name,
            "file_sha256": self.file_sha256,
            "bar_count": self.bar_count,
            "first_event_time": self.first_event_time,
            "last_event_time": self.last_event_time,
            "is_complete_provided": self.is_complete_provided,
        }


@dataclass(frozen=True)
class RunIdentitySection:
    """A. Идентичность прогона (verbatim из публичного RunIdentity AL-1
    — РОВНО 12 identity-полей, created_at_utc НЕ входит — плюс
    идентичность доставки HE-2)."""

    execution_run_id: str
    data_source_id: str
    strategy_id: str
    strategy_version: str
    profile_id: str
    profile_version: str
    definition_sha256: str
    profile_hash: str
    config_hash: str
    passport_sha256: str
    block_catalog_sha256: str
    assembler_version: str
    dataset_sha256: str
    stream_epoch: int
    source_label: str

    def as_dict(self) -> Mapping[str, Any]:
        return {
            "execution_run_id": self.execution_run_id,
            "data_source_id": self.data_source_id,
            "strategy_id": self.strategy_id,
            "strategy_version": self.strategy_version,
            "profile_id": self.profile_id,
            "profile_version": self.profile_version,
            "definition_sha256": self.definition_sha256,
            "profile_hash": self.profile_hash,
            "config_hash": self.config_hash,
            "passport_sha256": self.passport_sha256,
            "block_catalog_sha256": self.block_catalog_sha256,
            "assembler_version": self.assembler_version,
            "dataset_sha256": self.dataset_sha256,
            "stream_epoch": self.stream_epoch,
            "source_label": self.source_label,
        }


@dataclass(frozen=True)
class DatasetProvenanceSection:
    """A. Происхождение набора (verbatim публичного манифеста HE-1) +
    детерминированное правило порядка HE-2 (verbatim)."""

    dataset_sha256: str
    dataset_schema_version: str
    declared_interval: Optional[str]
    completeness_field_status: str
    instrument_count: int
    total_input_bar_count: int
    dataset_first_event_time: str
    dataset_last_event_time: str
    instruments: Tuple[InstrumentProvenanceEntry, ...]
    ordering_rule: str

    def as_dict(self) -> Mapping[str, Any]:
        return {
            "dataset_sha256": self.dataset_sha256,
            "dataset_schema_version": self.dataset_schema_version,
            "declared_interval": self.declared_interval,
            "completeness_field_status": self.completeness_field_status,
            "instrument_count": self.instrument_count,
            "total_input_bar_count": self.total_input_bar_count,
            "dataset_first_event_time": self.dataset_first_event_time,
            "dataset_last_event_time": self.dataset_last_event_time,
            "instruments": [entry.as_dict()
                            for entry in self.instruments],
            "ordering_rule": self.ordering_rule,
        }


@dataclass(frozen=True)
class EventProcessingSection:
    """B. Статистика обработки событий (HE-2 DeliveryReport + фактические
    отказы доставки/обработки из реальных журналов).

    КЛЮЧЕВОЕ различение (ТЗ §5.B): events_submitted — события,
    ПОДГОТОВЛЕННЫЕ драйвером (план HE-2); events_processed — события,
    обработанные runtime БЕЗ отказа (delivered_count HE-2-A: передача
    sink НЕ равняется успешной обработке). events_not_processed —
    разность (событие останова + все последующие за ним при останове).
    dispatch_failures — фактические записи delivery_failure в журналах
    H6/H7.0; processing_errors — фактические диагностические записи
    ошибок/нарушений в журналах слоёв (набор
    ERROR_RECORD_KINDS_BY_SOURCE; DECISION_ERROR учитывается в
    decision_statistics и здесь НЕ дублируется)."""

    delivery_status: str
    events_submitted: int
    events_processed: int
    events_not_processed: int
    events_rejected: int
    dispatch_failures: int
    decision_journal_delivery_failures: int
    decision_stream_delivery_failures: int
    processing_errors: int
    first_processed_event_time: Optional[str]
    last_processed_event_time: Optional[str]
    clock_final_time: Optional[str]
    stop_error: Optional[str]
    rejected_event_id: Optional[str]
    rejected_reason_codes: Tuple[str, ...]

    def as_dict(self) -> Mapping[str, Any]:
        return {
            "delivery_status": self.delivery_status,
            "events_submitted": self.events_submitted,
            "events_processed": self.events_processed,
            "events_not_processed": self.events_not_processed,
            "events_rejected": self.events_rejected,
            "dispatch_failures": self.dispatch_failures,
            "decision_journal_delivery_failures":
                self.decision_journal_delivery_failures,
            "decision_stream_delivery_failures":
                self.decision_stream_delivery_failures,
            "processing_errors": self.processing_errors,
            "first_processed_event_time": self.first_processed_event_time,
            "last_processed_event_time": self.last_processed_event_time,
            "clock_final_time": self.clock_final_time,
            "stop_error": self.stop_error,
            "rejected_event_id": self.rejected_event_id,
            "rejected_reason_codes": list(self.rejected_reason_codes),
        }


@dataclass(frozen=True)
class DecisionStatisticsSection:
    """C. Статистика решений ФАКТИЧЕСКОГО DecisionEngine (H6
    DecisionJournal, публичный all_records()).

    Определения (закрытая таксономия Q-6):
      * permitted  — ENTRY_CANDIDATE + EXIT_CANDIDATE (решение
                     передано downstream как кандидат);
      * rejected   — ENTRY_REJECTED + EXIT_REJECTED;
      * no_decision — NO_DECISION (каденция/сессия);
      * errors     — DECISION_ERROR.
    НЕ-решающие kind'ы журнала (reset/delivery_failure/
    cadence_not_selected) решениями НЕ считаются и учитываются
    отдельно. DECISION_STREAM (H7.0 ReaderJournal) — отдельный слой
    потребления со своим закрытым набором kind'ов."""

    journal_records_total: int
    decisions_total: int
    decisions_permitted: int
    decisions_rejected: int
    decisions_no_decision: int
    decision_errors: int
    entry_candidates: int
    exit_candidates: int
    entry_rejected: int
    exit_rejected: int
    by_kind: Mapping[str, int]
    non_decision_records: Mapping[str, int]
    decision_stream_records_total: int
    decision_stream_by_kind: Mapping[str, int]

    def as_dict(self) -> Mapping[str, Any]:
        return {
            "journal_records_total": self.journal_records_total,
            "decisions_total": self.decisions_total,
            "decisions_permitted": self.decisions_permitted,
            "decisions_rejected": self.decisions_rejected,
            "decisions_no_decision": self.decisions_no_decision,
            "decision_errors": self.decision_errors,
            "entry_candidates": self.entry_candidates,
            "exit_candidates": self.exit_candidates,
            "entry_rejected": self.entry_rejected,
            "exit_rejected": self.exit_rejected,
            "by_kind": dict(self.by_kind),
            "non_decision_records": dict(self.non_decision_records),
            "decision_stream_records_total":
                self.decision_stream_records_total,
            "decision_stream_by_kind": dict(self.decision_stream_by_kind),
        }


@dataclass(frozen=True)
class SignalStatisticsSection:
    """D. Статистика фактических выдач SignalInterpreter (H7.1
    SignalJournal; signal_kind — закрытый словарь SIGNAL_KIND_VALUES из
    payload SignalRecord.as_dict()). Сигналы НЕ выводятся из
    произвольных данных событий (ТЗ §5.D)."""

    journal_records_total: int
    signals_total: int
    entry_signals: int
    exit_signals: int
    no_signals: int
    error_signals: int
    by_signal_kind: Mapping[str, int]
    reset_records: int
    reset_repeat_records: int
    interpreter_evaluation_error_records: int

    def as_dict(self) -> Mapping[str, Any]:
        return {
            "journal_records_total": self.journal_records_total,
            "signals_total": self.signals_total,
            "entry_signals": self.entry_signals,
            "exit_signals": self.exit_signals,
            "no_signals": self.no_signals,
            "error_signals": self.error_signals,
            "by_signal_kind": dict(self.by_signal_kind),
            "reset_records": self.reset_records,
            "reset_repeat_records": self.reset_repeat_records,
            "interpreter_evaluation_error_records":
                self.interpreter_evaluation_error_records,
        }


@dataclass(frozen=True)
class RiskStatisticsSection:
    """E. Статистика фактических исходов RiskGate (H7.2.5 RiskJournal;
    verdict_status — закрытый словарь VERDICT_STATUS_VALUES из payload
    RiskVerdict.as_dict()). Поведение RiskGate НЕ изменяется (ТЗ §5.E)."""

    journal_records_total: int
    verdicts_total: int
    permitted: int
    blocked: int
    indeterminate: int
    errors: int
    by_verdict_status: Mapping[str, int]
    integrity_violation_records: int
    reset_records: int
    reset_repeat_records: int
    evaluation_error_records: int

    def as_dict(self) -> Mapping[str, Any]:
        return {
            "journal_records_total": self.journal_records_total,
            "verdicts_total": self.verdicts_total,
            "permitted": self.permitted,
            "blocked": self.blocked,
            "indeterminate": self.indeterminate,
            "errors": self.errors,
            "by_verdict_status": dict(self.by_verdict_status),
            "integrity_violation_records":
                self.integrity_violation_records,
            "reset_records": self.reset_records,
            "reset_repeat_records": self.reset_repeat_records,
            "evaluation_error_records": self.evaluation_error_records,
        }


@dataclass(frozen=True)
class ExecutionStatisticsSection:
    """F. Статистика исполнения (H7.5 ExecutionEngineSnapshot +
    ExecutionJournal).

    Для конфигурации HE-3 (execution_enabled=False) корректное
    представление: execution_disabled=True; order_creation_permission =
    EXECUTION_NOT_PERMITTED (публичная причина закрытого словаря H7.5);
    orders_created=0; fills_created=0 — ЗНАЧИМЫЕ нули (источник
    snapshot присутствует), НЕ «неудачная сделка» и НЕ убыток стратегии
    (ТЗ §5.F).

    order_creation_permission описывает ТОЛЬКО состояние
    конфигурационного гейта создания ордеров ExecutionEngine
    (Коррекция B HE-4-A): PERMITTED_BY_CONFIG_GATE при
    execution_enabled: True НЕ доказывает, что конкретное решение
    прошло RiskGate, и НЕ доказывает, что конкретный ордер создан или
    разрешён; фактические исходы — только orders_created /
    fills_created / order_not_created_by_reason / ExecutionJournal."""

    execution_enabled: bool
    execution_disabled: bool
    # Состояние КОНФИГУРАЦИОННОГО ГЕЙТА создания ордеров (НЕ факт
    # разрешения конкретной сделки; Коррекция B HE-4-A).
    order_creation_permission: str
    orders_created: int
    fills_created: int
    fills_applied: int
    orders_cancelled: int
    pending_orders: int
    blocked_runtime_instances: Tuple[str, ...]
    journal_records_total: int
    by_record_kind: Mapping[str, int]
    order_not_created_by_reason: Mapping[str, int]
    execution_not_permitted_count: int

    def as_dict(self) -> Mapping[str, Any]:
        return {
            "execution_enabled": self.execution_enabled,
            "execution_disabled": self.execution_disabled,
            "order_creation_permission": self.order_creation_permission,
            "orders_created": self.orders_created,
            "fills_created": self.fills_created,
            "fills_applied": self.fills_applied,
            "orders_cancelled": self.orders_cancelled,
            "pending_orders": self.pending_orders,
            "blocked_runtime_instances":
                list(self.blocked_runtime_instances),
            "journal_records_total": self.journal_records_total,
            "by_record_kind": dict(self.by_record_kind),
            "order_not_created_by_reason":
                dict(self.order_not_created_by_reason),
            "execution_not_permitted_count":
                self.execution_not_permitted_count,
        }


@dataclass(frozen=True)
class PositionStatisticsSection:
    """G. Виртуальные позиции и fills.

    Реальные позиции представляются ТОЛЬКО от публичного источника:
    position_views (VirtualPositionManager.position_view().status) —
    когда владелец их передал. Без источника — ЯВНО UNAVAILABLE, а не
    ноль (ТЗ §5.G/§6). Переходы позиций считаются по фактическим
    записям PositionJournal (transition_kind — закрытый словарь
    H7.3.1). completed_trades — NOT_COLLECTED: ратифицированного
    публичного интерфейса завершённых сделок в поставке нет; PnL /
    win rate / profit factor НЕ вычисляются (см.
    ProfitabilityMetricsSection)."""

    position_views_supplied: bool
    open_positions: MetricValue
    flat_positions: MetricValue
    by_view_status: Mapping[str, int]
    journal_records_total: int
    by_record_kind: Mapping[str, int]
    transitions_by_kind: Mapping[str, int]
    completed_trades: MetricValue

    def as_dict(self) -> Mapping[str, Any]:
        return {
            "position_views_supplied": self.position_views_supplied,
            "open_positions": self.open_positions.as_dict(),
            "flat_positions": self.flat_positions.as_dict(),
            "by_view_status": dict(self.by_view_status),
            "journal_records_total": self.journal_records_total,
            "by_record_kind": dict(self.by_record_kind),
            "transitions_by_kind": dict(self.transitions_by_kind),
            "completed_trades": self.completed_trades.as_dict(),
        }


@dataclass(frozen=True)
class ProfitabilityMetricsSection:
    """Метрики доходности (ТЗ §6): HE-4 НЕ вычисляет прибыльность,
    win rate, profit factor, drawdown, Sharpe, среднюю доходность
    сделки. Для конфигурации HE-3 (ноль virtual fills) все метрики —
    ЯВНО UNAVAILABLE (не нули); при наличии fills в будущем прогоне —
    NOT_COLLECTED (определения не ратифицированы)."""

    realized_pnl: MetricValue
    win_rate: MetricValue
    profit_factor: MetricValue
    max_drawdown: MetricValue
    sharpe_ratio: MetricValue
    average_trade_return: MetricValue

    def as_dict(self) -> Mapping[str, Any]:
        return {
            name: getattr(self, name).as_dict()
            for name in PROFITABILITY_METRIC_NAMES
        }


@dataclass(frozen=True)
class HistoricalRunResult:
    """Неизменяемый детерминированный результат исторического прогона
    (ТЗ §5/§7). Каноническое представление — as_dict()/canonical_json();
    result_sha256 = canonical_sha256(as_dict() БЕЗ поля result_sha256)
    — включено: все разделы A-G verbatim; исключено: само значение хеша
    (самохеширование невозможно), любые пути машины, системное время,
    случайные значения."""

    schema_version: str
    run_identity: RunIdentitySection
    dataset_provenance: DatasetProvenanceSection
    event_processing: EventProcessingSection
    decision_statistics: DecisionStatisticsSection
    signal_statistics: SignalStatisticsSection
    risk_statistics: RiskStatisticsSection
    execution_statistics: ExecutionStatisticsSection
    position_statistics: PositionStatisticsSection
    profitability_metrics: ProfitabilityMetricsSection
    result_sha256: str

    def as_dict(self) -> Mapping[str, Any]:
        """Канонический JSON-совместимый payload (plain dict; порядок
        ключей не влияет на canonical_json)."""
        return {
            "schema_version": self.schema_version,
            "run_identity": self.run_identity.as_dict(),
            "dataset_provenance": self.dataset_provenance.as_dict(),
            "event_processing": self.event_processing.as_dict(),
            "decision_statistics": self.decision_statistics.as_dict(),
            "signal_statistics": self.signal_statistics.as_dict(),
            "risk_statistics": self.risk_statistics.as_dict(),
            "execution_statistics": self.execution_statistics.as_dict(),
            "position_statistics": self.position_statistics.as_dict(),
            "profitability_metrics": self.profitability_metrics.as_dict(),
            "result_sha256": self.result_sha256,
        }

    def canonical_json(self) -> str:
        """Байт-в-байт детерминированный канонический JSON (единственная
        принятая канонизация H.2 validators.canonical.canonical_json)."""
        return canonical_json(self.as_dict())


# --- явные публичные источники сбора ----------------------------------------------

@dataclass(frozen=True)
class HistoricalRunSources:
    """Явные источники сбора, собранные ВЛАДЕЛЬЦЕМ из публичных API
    (никакого скрытого service-locator и приватного доступа).

    Контракты (проверяются fail-closed в collect()):
      * dataset          — HistoricalDataset HE-1 (публичный тип);
      * delivery_report  — DeliveryReport HE-2 (публичный тип);
      * run_identity     — RunIdentity AL-1 (публичные 12 полей);
      * decision_journal — DecisionJournal H6 (all_records/count);
      * *_journal        — журналы слоёв H7 (all_records/count);
      * engine_snapshot  — ExecutionEngineSnapshot H7.5 (публичный тип
                           или совместимый Mapping-контракт);
      * execution_enabled— фактический флаг ExecutionConfig H7.5;
      * position_views   — ОПЦИОНАЛЬНО: {runtime_instance_id: статус}
                           из публичного
                           VirtualPositionManager.position_view(rid).status;
                           None/пусто -> позиции ЯВНО UNAVAILABLE.
    """

    dataset: HistoricalDataset
    delivery_report: DeliveryReport
    run_identity: Any
    decision_journal: Any
    decision_stream_journal: Any
    signal_journal: Any
    risk_journal: Any
    position_journal: Any
    execution_journal: Any
    engine_snapshot: Any
    execution_enabled: bool
    position_views: Optional[Mapping[str, str]] = None

    @classmethod
    def from_virtual_integration(
            cls, *, dataset: HistoricalDataset,
            delivery_report: DeliveryReport,
            integration: Any) -> "HistoricalRunSources":
        """Сборка источников ИСКЛЮЧИТЕЛЬНО из публичных атрибутов
        собранной интеграции HE-3 (VirtualIntegration): layer_journals,
        decision_engine.journal, engine.snapshot(), run_identity,
        execution_enabled, vpm.position_view(). Никаких приватных
        атрибутов."""
        from historical_engine.virtual_integration import VirtualIntegration
        if not isinstance(integration, VirtualIntegration):
            raise HistoricalRunSourcesError(
                "integration: ожидается VirtualIntegration (HE-3); "
                f"получено {type(integration).__name__}",
                reason_code="integration_type")
        journals = dict(integration.layer_journals)
        missing = {"DECISION_STREAM", "SIGNAL", "RISK", "POSITION",
                   "EXECUTION"} - set(journals)
        if missing:
            raise HistoricalRunSourcesError(
                f"layer_journals: отсутствуют слои {sorted(missing)} "
                "(контракт VirtualIntegration.layer_journals)",
                reason_code="layer_journals_incomplete")
        decision_engine = integration.decision_engine
        decision_journal = getattr(decision_engine, "journal", None)
        if decision_journal is None:
            raise HistoricalRunSourcesError(
                "decision_engine.journal: публичный журнал H6 недоступен",
                reason_code="decision_journal_missing")
        engine = integration.engine
        snapshot = engine.snapshot()
        views: "dict[str, str]" = {}
        vpm = integration.vpm
        for rid in sorted(integration.instances):
            view = vpm.position_view(rid)
            if view is not None:
                views[rid] = view.status
        return cls(
            dataset=dataset,
            delivery_report=delivery_report,
            run_identity=integration.run_identity,
            decision_journal=decision_journal,
            decision_stream_journal=journals["DECISION_STREAM"],
            signal_journal=journals["SIGNAL"],
            risk_journal=journals["RISK"],
            position_journal=journals["POSITION"],
            execution_journal=journals["EXECUTION"],
            engine_snapshot=snapshot,
            execution_enabled=bool(integration.execution_enabled),
            position_views=views or None,
        )


# --- сборщик ----------------------------------------------------------------------

class HistoricalRunResultsCollector:
    """Детерминированный read-only сборщик результата исторического
    прогона (ТЗ §5-§7). Без состояния: одинаковые источники ->
    бит-в-бит одинаковый HistoricalRunResult; источники не изменяются;
    записей файлов нет; системных часов и случайности нет; исполнения
    нет."""

    def collect(self, sources: HistoricalRunSources) -> HistoricalRunResult:
        if not isinstance(sources, HistoricalRunSources):
            raise HistoricalRunSourcesError(
                "sources: ожидается HistoricalRunSources (явные публичные "
                f"источники); получено {type(sources).__name__}",
                reason_code="sources_type")
        dataset = self._validate_dataset(sources.dataset)
        report = self._validate_delivery_report(sources.delivery_report)
        identity = self._validate_run_identity(sources.run_identity)
        snapshot = self._validate_engine_snapshot(sources.engine_snapshot)
        self._validate_execution_flag(sources, snapshot)
        views = self._validate_position_views(sources.position_views)

        # --- чтение журналов (по одному разу; только публичные API) -----
        decision_records = _journal_records(
            sources.decision_journal, source_name="decision_journal")
        _validate_kinds(decision_records,
                        allowed=DECISION_JOURNAL_KINDS,
                        source_name="decision_journal")
        decision_stream_records = _journal_records(
            sources.decision_stream_journal,
            source_name="decision_stream_journal")
        _validate_kinds(decision_stream_records,
                        allowed=READER_RECORD_KINDS,
                        source_name="decision_stream_journal")
        signal_records = _journal_records(
            sources.signal_journal, source_name="signal_journal")
        _validate_kinds(signal_records,
                        allowed=SIGNAL_JOURNAL_RECORD_KINDS,
                        source_name="signal_journal")
        risk_records = _journal_records(
            sources.risk_journal, source_name="risk_journal")
        _validate_kinds(risk_records,
                        allowed=RISK_JOURNAL_RECORD_KINDS,
                        source_name="risk_journal")
        position_records = _journal_records(
            sources.position_journal, source_name="position_journal")
        _validate_kinds(position_records,
                        allowed=POSITION_JOURNAL_KINDS,
                        source_name="position_journal")
        execution_records = _journal_records(
            sources.execution_journal, source_name="execution_journal")
        _validate_kinds(execution_records,
                        allowed=EXECUTION_RECORD_KINDS,
                        source_name="execution_journal")

        # --- перекрёстная согласованность источников (fail-closed) ------
        self._validate_cross_consistency(
            dataset, report, identity, snapshot, execution_records)

        run_identity_section = self._build_run_identity(identity, report)
        dataset_section = self._build_dataset_provenance(dataset, report)
        event_section = self._build_event_processing(
            report,
            layer_records={
                "DECISION_STREAM": decision_stream_records,
                "SIGNAL": signal_records,
                "RISK": risk_records,
                "POSITION": position_records,
                "EXECUTION": execution_records,
            },
            decision_records=decision_records)
        decision_section = self._build_decision_statistics(
            decision_records, decision_stream_records)
        signal_section = self._build_signal_statistics(signal_records)
        risk_section = self._build_risk_statistics(risk_records)
        execution_section = self._build_execution_statistics(
            snapshot, execution_records, sources.execution_enabled)
        position_section = self._build_position_statistics(
            views, position_records)
        profitability_section = self._build_profitability_metrics(
            execution_section.fills_created)

        payload = {
            "schema_version": RUN_RESULT_SCHEMA_VERSION,
            "run_identity": run_identity_section.as_dict(),
            "dataset_provenance": dataset_section.as_dict(),
            "event_processing": event_section.as_dict(),
            "decision_statistics": decision_section.as_dict(),
            "signal_statistics": signal_section.as_dict(),
            "risk_statistics": risk_section.as_dict(),
            "execution_statistics": execution_section.as_dict(),
            "position_statistics": position_section.as_dict(),
            "profitability_metrics": profitability_section.as_dict(),
        }
        result_sha256 = canonical_sha256(payload)
        return HistoricalRunResult(
            schema_version=RUN_RESULT_SCHEMA_VERSION,
            run_identity=run_identity_section,
            dataset_provenance=dataset_section,
            event_processing=event_section,
            decision_statistics=decision_section,
            signal_statistics=signal_section,
            risk_statistics=risk_section,
            execution_statistics=execution_section,
            position_statistics=position_section,
            profitability_metrics=profitability_section,
            result_sha256=result_sha256,
        )

    # --- валидация источников (fail-closed) -----------------------------

    @staticmethod
    def _validate_dataset(dataset: Any) -> HistoricalDataset:
        if not isinstance(dataset, HistoricalDataset):
            raise HistoricalRunSourcesError(
                "dataset: ожидается HistoricalDataset (HE-1); получено "
                f"{type(dataset).__name__}",
                reason_code="dataset_type")
        manifest = dataset.manifest
        if not isinstance(manifest, HistoricalDatasetManifest):
            raise HistoricalRunSourcesError(
                "dataset.manifest: ожидается HistoricalDatasetManifest "
                "(HE-1); получено "
                f"{type(manifest).__name__}",
                reason_code="dataset_manifest_type")
        for entry in manifest.instruments:
            if not isinstance(entry, HistoricalInstrumentManifestEntry):
                raise HistoricalRunSourcesError(
                    "dataset.manifest.instruments: ожидается "
                    "HistoricalInstrumentManifestEntry; получено "
                    f"{type(entry).__name__}",
                    reason_code="dataset_manifest_entry_type")
        return dataset

    @staticmethod
    def _validate_delivery_report(report: Any) -> DeliveryReport:
        if not isinstance(report, DeliveryReport):
            raise HistoricalRunSourcesError(
                "delivery_report: ожидается DeliveryReport (HE-2); "
                f"получено {type(report).__name__}",
                reason_code="delivery_report_type")
        if report.status not in DELIVERY_STATUS_VALUES:
            raise HistoricalRunSourcesError(
                f"delivery_report.status {report.status!r} вне "
                f"документированного набора {list(DELIVERY_STATUS_VALUES)}",
                reason_code="delivery_status_unknown")
        if report.delivered_count > report.prepared_event_count:
            raise HistoricalRunSourcesError(
                "delivery_report: delivered_count превышает "
                "prepared_event_count (успешно обработанных не может "
                "быть больше переданных)",
                reason_code="delivered_exceeds_prepared")
        return report

    @staticmethod
    def _validate_run_identity(identity: Any) -> Any:
        if identity is None:
            raise HistoricalRunSourcesError(
                "run_identity: требуется RunIdentity (AL-1)",
                reason_code="run_identity_contract")
        fields = ("execution_run_id", "strategy_id", "strategy_version",
                  "definition_sha256", "profile_id", "profile_version",
                  "profile_hash", "config_hash", "passport_sha256",
                  "block_catalog_sha256", "assembler_version",
                  "data_source_id")
        for name in fields:
            value = getattr(identity, name, None)
            if not isinstance(value, str) or not value:
                raise HistoricalRunSourcesError(
                    f"run_identity.{name}: ожидается непустая строка "
                    "(публичные identity-поля RunIdentity AL-1); получено "
                    f"{value!r}",
                    reason_code="run_identity_contract")
        return identity

    @staticmethod
    def _validate_engine_snapshot(snapshot: Any) -> Any:
        if snapshot is None:
            raise HistoricalRunSourcesError(
                "engine_snapshot: требуется ExecutionEngineSnapshot "
                "(H7.5 snapshot())",
                reason_code="engine_snapshot_contract")
        for name in ("order_count", "fill_count",
                     "pending_order_count", "journal_count"):
            value = getattr(snapshot, name, None)
            if isinstance(value, bool) or not isinstance(value, int):
                raise HistoricalRunSourcesError(
                    f"engine_snapshot.{name}: ожидается int (bool "
                    f"запрещён); получено {value!r}",
                    reason_code="engine_snapshot_contract")
        if not isinstance(getattr(snapshot, "execution_enabled", None),
                          bool):
            raise HistoricalRunSourcesError(
                "engine_snapshot.execution_enabled: ожидается bool",
                reason_code="engine_snapshot_contract")
        blocked = getattr(snapshot, "blocked_runtime_instances", None)
        if not isinstance(blocked, (tuple, list)):
            raise HistoricalRunSourcesError(
                "engine_snapshot.blocked_runtime_instances: ожидается "
                "последовательность",
                reason_code="engine_snapshot_contract")
        return snapshot

    @staticmethod
    def _validate_execution_flag(sources: HistoricalRunSources,
                                 snapshot: Any) -> None:
        if not isinstance(sources.execution_enabled, bool):
            raise HistoricalRunSourcesError(
                "execution_enabled: ожидается bool (фактический флаг "
                "ExecutionConfig H7.5)",
                reason_code="execution_flag_type")
        if sources.execution_enabled != snapshot.execution_enabled:
            raise HistoricalRunSourcesError(
                "execution_enabled расходится с "
                f"engine_snapshot.execution_enabled "
                f"({sources.execution_enabled} vs "
                f"{snapshot.execution_enabled}) — источники "
                "несогласованы (fail-closed)",
                reason_code="execution_flag_mismatch")

    @staticmethod
    def _validate_cross_consistency(
            dataset: HistoricalDataset, report: DeliveryReport,
            identity: Any, snapshot: Any,
            execution_records: Sequence[Mapping]) -> None:
        manifest = dataset.manifest
        if report.dataset_sha256 != manifest.dataset_sha256:
            raise HistoricalRunSourcesError(
                "delivery_report.dataset_sha256 расходится с "
                "dataset.manifest.dataset_sha256 — отчёт и набор из "
                "разных прогонов (fail-closed)",
                reason_code="dataset_sha256_mismatch")
        if report.execution_run_id != identity.execution_run_id:
            raise HistoricalRunSourcesError(
                "delivery_report.execution_run_id расходится с "
                "run_identity.execution_run_id — источники разных "
                "прогонов (fail-closed)",
                reason_code="execution_run_id_mismatch")
        if report.prepared_event_count != manifest.total_bar_count:
            raise HistoricalRunSourcesError(
                "delivery_report.prepared_event_count расходится с "
                "dataset.manifest.total_bar_count (план HE-2 содержит "
                "РОВНО одно событие BAR_CLOSED на бар набора)",
                reason_code="prepared_count_mismatch")
        if snapshot.journal_count != len(execution_records):
            raise HistoricalRunSourcesError(
                "engine_snapshot.journal_count расходится с фактическим "
                "execution_journal.count() — снимок и журнал разных "
                "моментов (fail-closed)",
                reason_code="snapshot_journal_count_mismatch")

    @staticmethod
    def _validate_position_views(
            views: Optional[Mapping[str, str]]) -> Mapping[str, str]:
        if views is None:
            return MappingProxyType({})
        if not isinstance(views, Mapping):
            raise HistoricalRunSourcesError(
                "position_views: ожидается Mapping "
                "{runtime_instance_id: status} из публичного "
                "VirtualPositionManager.position_view().status",
                reason_code="position_views_invalid")
        validated: "dict[str, str]" = {}
        for rid, status in views.items():
            if not isinstance(rid, str) or not rid or \
                    not isinstance(status, str) or \
                    status not in POSITION_STATUS_VALUES:
                raise HistoricalRunSourcesError(
                    f"position_views[{rid!r}]: статус {status!r} вне "
                    f"закрытого словаря "
                    f"{list(POSITION_STATUS_VALUES)}",
                    reason_code="position_views_invalid")
            validated[rid] = status
        return MappingProxyType(dict(sorted(validated.items())))

    # --- сборка разделов ----------------------------------------------------

    @staticmethod
    def _build_run_identity(identity: Any,
                            report: DeliveryReport) -> RunIdentitySection:
        return RunIdentitySection(
            execution_run_id=identity.execution_run_id,
            data_source_id=identity.data_source_id,
            strategy_id=identity.strategy_id,
            strategy_version=identity.strategy_version,
            profile_id=identity.profile_id,
            profile_version=identity.profile_version,
            definition_sha256=identity.definition_sha256,
            profile_hash=identity.profile_hash,
            config_hash=identity.config_hash,
            passport_sha256=identity.passport_sha256,
            block_catalog_sha256=identity.block_catalog_sha256,
            assembler_version=identity.assembler_version,
            dataset_sha256=report.dataset_sha256,
            stream_epoch=report.stream_epoch,
            source_label=report.source_label,
        )

    @staticmethod
    def _build_dataset_provenance(
            dataset: HistoricalDataset,
            report: DeliveryReport) -> DatasetProvenanceSection:
        manifest = dataset.manifest
        entries = tuple(
            InstrumentProvenanceEntry(
                figi=entry.figi, ticker=entry.ticker, uid=entry.uid,
                source_name=entry.source_name,
                file_sha256=entry.file_sha256,
                bar_count=entry.bar_count,
                first_event_time=entry.first_event_time,
                last_event_time=entry.last_event_time,
                is_complete_provided=entry.is_complete_provided)
            for entry in manifest.instruments)
        return DatasetProvenanceSection(
            dataset_sha256=manifest.dataset_sha256,
            dataset_schema_version=manifest.schema_version,
            declared_interval=manifest.declared_interval,
            completeness_field_status=manifest.completeness_field_status,
            instrument_count=len(manifest.instruments),
            total_input_bar_count=manifest.total_bar_count,
            dataset_first_event_time=manifest.first_event_time,
            dataset_last_event_time=manifest.last_event_time,
            instruments=entries,
            ordering_rule=report.ordering_rule,
        )

    @staticmethod
    def _build_event_processing(
            report: DeliveryReport,
            layer_records: Mapping[str, Sequence[Mapping]],
            decision_records: Sequence[Mapping]
    ) -> EventProcessingSection:
        decision_delivery_failures = sum(
            1 for record in decision_records
            if record["kind"] == KIND_DELIVERY_FAILURE)
        stream_delivery_failures = sum(
            1 for record in layer_records["DECISION_STREAM"]
            if record["kind"] == READER_KIND_DELIVERY_FAILURE)
        processing_errors = 0
        for layer, kinds in ERROR_RECORD_KINDS_BY_SOURCE.items():
            kind_set = frozenset(kinds)
            processing_errors += sum(
                1 for record in layer_records[layer]
                if record["kind"] in kind_set)
        return EventProcessingSection(
            delivery_status=report.status,
            events_submitted=report.prepared_event_count,
            events_processed=report.delivered_count,
            events_not_processed=(report.prepared_event_count
                                  - report.delivered_count),
            events_rejected=1 if report.rejected_event_id is not None
            else 0,
            dispatch_failures=(decision_delivery_failures
                               + stream_delivery_failures),
            decision_journal_delivery_failures=decision_delivery_failures,
            decision_stream_delivery_failures=stream_delivery_failures,
            processing_errors=processing_errors,
            first_processed_event_time=report.first_event_time,
            last_processed_event_time=report.last_event_time,
            clock_final_time=report.clock_final_time,
            stop_error=report.stop_error,
            rejected_event_id=report.rejected_event_id,
            rejected_reason_codes=tuple(report.rejected_reason_codes),
        )

    @staticmethod
    def _build_decision_statistics(
            decision_records: Sequence[Mapping],
            decision_stream_records: Sequence[Mapping]
    ) -> DecisionStatisticsSection:
        by_kind = _count_kinds(
            decision_records, taxonomy=tuple(DECISION_KIND_VALUES))
        decisions = _count_kinds(
            decision_records, taxonomy=tuple(DECISION_KIND_VALUES))
        permitted = (decisions[DecisionKind.ENTRY_CANDIDATE.value]
                     + decisions[DecisionKind.EXIT_CANDIDATE.value])
        rejected = (decisions[DecisionKind.ENTRY_REJECTED.value]
                    + decisions[DecisionKind.EXIT_REJECTED.value])
        return DecisionStatisticsSection(
            journal_records_total=len(decision_records),
            decisions_total=sum(decisions.values()),
            decisions_permitted=permitted,
            decisions_rejected=rejected,
            decisions_no_decision=decisions[
                DecisionKind.NO_DECISION.value],
            decision_errors=decisions[DecisionKind.DECISION_ERROR.value],
            entry_candidates=decisions[
                DecisionKind.ENTRY_CANDIDATE.value],
            exit_candidates=decisions[DecisionKind.EXIT_CANDIDATE.value],
            entry_rejected=decisions[DecisionKind.ENTRY_REJECTED.value],
            exit_rejected=decisions[DecisionKind.EXIT_REJECTED.value],
            by_kind=_frozen_mapping(by_kind),
            non_decision_records=_frozen_mapping(_count_kinds(
                decision_records, taxonomy=DECISION_NON_DECISION_KINDS)),
            decision_stream_records_total=len(decision_stream_records),
            decision_stream_by_kind=_frozen_mapping(_count_kinds(
                decision_stream_records, taxonomy=READER_RECORD_KINDS)),
        )

    @staticmethod
    def _build_signal_statistics(
            signal_records: Sequence[Mapping]) -> SignalStatisticsSection:
        by_signal_kind = _zero_counts(SIGNAL_KIND_VALUES)
        for record in signal_records:
            if record["kind"] != RECORD_KIND_SIGNAL:
                continue
            payload = _payload_of(record, source_name="signal_journal")
            signal_kind = _payload_field(
                payload, "signal_kind", source_name="signal_journal",
                kind=RECORD_KIND_SIGNAL)
            if signal_kind not in by_signal_kind:
                raise HistoricalRunRecordError(
                    f"signal_journal: signal_kind {signal_kind!r} вне "
                    f"закрытого словаря {list(SIGNAL_KIND_VALUES)}",
                    reason_code="unknown_signal_kind")
            by_signal_kind[signal_kind] += 1
        audit_kinds = _count_kinds(signal_records, taxonomy=(
            SIGNAL_KIND_RESET, SIGNAL_KIND_RESET_REPEAT,
            RECORD_KIND_INTERPRETER_EVALUATION_ERROR))
        signals_total = sum(
            1 for record in signal_records
            if record["kind"] == RECORD_KIND_SIGNAL)
        return SignalStatisticsSection(
            journal_records_total=len(signal_records),
            signals_total=signals_total,
            entry_signals=by_signal_kind["ENTRY_SIGNAL"],
            exit_signals=by_signal_kind["EXIT_SIGNAL"],
            no_signals=by_signal_kind["NO_SIGNAL"],
            error_signals=by_signal_kind["ERROR_SIGNAL"],
            by_signal_kind=_frozen_mapping(by_signal_kind),
            reset_records=audit_kinds[SIGNAL_KIND_RESET],
            reset_repeat_records=audit_kinds[SIGNAL_KIND_RESET_REPEAT],
            interpreter_evaluation_error_records=audit_kinds[
                RECORD_KIND_INTERPRETER_EVALUATION_ERROR],
        )

    @staticmethod
    def _build_risk_statistics(
            risk_records: Sequence[Mapping]) -> RiskStatisticsSection:
        by_status = _zero_counts(VERDICT_STATUS_VALUES)
        for record in risk_records:
            if record["kind"] != RECORD_KIND_VERDICT:
                continue
            payload = _payload_of(record, source_name="risk_journal")
            status = _payload_field(
                payload, "verdict_status", source_name="risk_journal",
                kind=RECORD_KIND_VERDICT)
            if status not in by_status:
                raise HistoricalRunRecordError(
                    f"risk_journal: verdict_status {status!r} вне "
                    f"закрытого словаря {list(VERDICT_STATUS_VALUES)}",
                    reason_code="unknown_verdict_status")
            by_status[status] += 1
        audit_kinds = _count_kinds(risk_records, taxonomy=(
            RECORD_KIND_RISK_GATE_INTEGRITY_VIOLATION, RISK_KIND_RESET,
            RISK_KIND_RESET_REPEAT,
            RECORD_KIND_RISK_GATE_EVALUATION_ERROR))
        return RiskStatisticsSection(
            journal_records_total=len(risk_records),
            verdicts_total=by_status["PERMITTED"] + by_status["BLOCKED"]
            + by_status["INDETERMINATE"] + by_status["ERROR"],
            permitted=by_status["PERMITTED"],
            blocked=by_status["BLOCKED"],
            indeterminate=by_status["INDETERMINATE"],
            errors=by_status["ERROR"],
            by_verdict_status=_frozen_mapping(by_status),
            integrity_violation_records=audit_kinds[
                RECORD_KIND_RISK_GATE_INTEGRITY_VIOLATION],
            reset_records=audit_kinds[RISK_KIND_RESET],
            reset_repeat_records=audit_kinds[RISK_KIND_RESET_REPEAT],
            evaluation_error_records=audit_kinds[
                RECORD_KIND_RISK_GATE_EVALUATION_ERROR],
        )

    @staticmethod
    def _build_execution_statistics(
            snapshot: Any, execution_records: Sequence[Mapping],
            execution_enabled: bool) -> ExecutionStatisticsSection:
        by_kind = _count_kinds(execution_records,
                               taxonomy=EXECUTION_RECORD_KINDS)
        by_reason = _zero_counts(EXECUTION_REASON_CODES)
        for record in execution_records:
            if record["kind"] != "order_not_created":
                continue
            payload = _payload_of(record, source_name="execution_journal")
            reason = _payload_field(
                payload, "reason", source_name="execution_journal",
                kind="order_not_created")
            if reason not in by_reason:
                raise HistoricalRunRecordError(
                    f"execution_journal: order_not_created reason "
                    f"{reason!r} вне закрытого словаря "
                    f"{list(EXECUTION_REASON_CODES)}",
                    reason_code="unknown_order_not_created_reason")
            by_reason[reason] += 1
        return ExecutionStatisticsSection(
            execution_enabled=execution_enabled,
            execution_disabled=not execution_enabled,
            order_creation_permission=(
                ORDER_CREATION_NOT_PERMITTED if not execution_enabled
                else ORDER_CREATION_PERMITTED_BY_CONFIG_GATE),
            orders_created=snapshot.order_count,
            fills_created=snapshot.fill_count,
            fills_applied=by_kind["fill_applied"],
            orders_cancelled=(by_kind["order_cancelled"]
                              + by_kind["reset_cancelled"]),
            pending_orders=snapshot.pending_order_count,
            blocked_runtime_instances=_sorted_tuple_strings(
                snapshot.blocked_runtime_instances),
            journal_records_total=len(execution_records),
            by_record_kind=_frozen_mapping(by_kind),
            order_not_created_by_reason=_frozen_mapping(by_reason),
            execution_not_permitted_count=by_reason[
                ORDER_CREATION_NOT_PERMITTED],
        )

    @staticmethod
    def _build_position_statistics(
            views: Mapping[str, str],
            position_records: Sequence[Mapping]
    ) -> PositionStatisticsSection:
        supplied = len(views) > 0
        by_status = _zero_counts(POSITION_STATUS_VALUES)
        if supplied:
            for status in views.values():
                by_status[status] += 1
        open_positions = MetricValue.measured(by_status["OPEN"]) \
            if supplied else MetricValue.unavailable(
                "position_views не переданы: публичный источник "
                "VirtualPositionManager.position_view() не включён в "
                "sources")
        flat_positions = MetricValue.measured(by_status["FLAT"]) \
            if supplied else MetricValue.unavailable(
                "position_views не переданы: публичный источник "
                "VirtualPositionManager.position_view() не включён в "
                "sources")
        by_kind = _count_kinds(position_records,
                               taxonomy=POSITION_JOURNAL_KINDS)
        transitions_by_kind = _zero_counts(POSITION_TRANSITION_KINDS)
        for record in position_records:
            if record["kind"] != "transition":
                continue
            payload = _payload_of(record, source_name="position_journal")
            transition_kind = _payload_field(
                payload, "transition_kind",
                source_name="position_journal", kind="transition")
            if transition_kind not in transitions_by_kind:
                raise HistoricalRunRecordError(
                    f"position_journal: transition_kind "
                    f"{transition_kind!r} вне закрытого словаря "
                    f"{list(POSITION_TRANSITION_KINDS)}",
                    reason_code="unknown_transition_kind")
            transitions_by_kind[transition_kind] += 1
        return PositionStatisticsSection(
            position_views_supplied=supplied,
            open_positions=open_positions,
            flat_positions=flat_positions,
            by_view_status=_frozen_mapping(by_status) if supplied
            else MappingProxyType({}),
            journal_records_total=len(position_records),
            by_record_kind=_frozen_mapping(by_kind),
            transitions_by_kind=_frozen_mapping(transitions_by_kind),
            completed_trades=MetricValue.not_collected(
                COMPLETED_TRADES_DETAIL),
        )

    @staticmethod
    def _build_profitability_metrics(
            fills_created: int) -> ProfitabilityMetricsSection:
        if fills_created == 0:
            metric = MetricValue.unavailable(
                PROFITABILITY_UNAVAILABLE_DETAIL)
        else:
            metric = MetricValue.not_collected(
                PROFITABILITY_NOT_COLLECTED_DETAIL)
        return ProfitabilityMetricsSection(
            realized_pnl=metric,
            win_rate=metric,
            profit_factor=metric,
            max_drawdown=metric,
            sharpe_ratio=metric,
            average_trade_return=metric,
        )
