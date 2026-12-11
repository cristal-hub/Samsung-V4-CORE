# historical_engine/__init__.py
# SAMSUNG V4 — NEW STRATEGY ENGINE. HISTORICAL ENGINE, TASK HE-1.
#
# РЕЖИМ ПРОЕКТА: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC
# EXECUTION ACTIVATION / STRATEGY LOGIC: UNCHANGED / NO THRESHOLD IS
# OPTIMIZED / NO FILTER IS INSTALLED.
#
# НАЗНАЧЕНИЕ (ТЗ HE-1 §2): два независимых новых компонента исторического
# контура —
#   A. HistoricalDataSource — безопасное чтение и строгая проверка
#      подготовленных исторических CSV-файлов (data_source.py);
#   B. SimulationClock — детерминированное моделируемое время,
#      продвигаемое только явно переданными историческими метками
#      (clock.py).
#
# ГРАНИЦЫ ЭТАПА: компоненты HE-1 НЕ запускают RuntimeEvent, стратегию,
# DecisionEngine, RiskGate, VPM или VirtualExecution; интеграция с
# runtime — этап HE-2 (вне скоупа HE-1, ТЗ §2/§6). Никакой второй
# стратегии, никаких новых параметров/порогов/фильтров.
#
# ЗАЩИЩЁННЫЕ ОБЛАСТИ (ТЗ §9): пакет не изменяет ни один существующий
# файл; используются только ПУБЛИЧНЫЕ API принятых пакетов H.2
# (validators.canonical.canonical_sha256) и H.3
# (strategy_runtime.events.parse_event_time / validate_bar_payload).
#
# БЕЗОПАСНОСТЬ: только stdlib + принятые публичные API; никаких
# сетевых/брокерских операций; никаких системных часов; никаких
# записей файлов; окружение не читается.

from .data_source import (
    DATASET_MANIFEST_SCHEMA_VERSION,
    DataSourceFileError,
    DataSourceIdentityError,
    DataSourceRecordError,
    DataSourceSchemaError,
    HistoricalBar,
    HistoricalDataSource,
    HistoricalDataSourceError,
    HistoricalDataset,
    HistoricalDatasetManifest,
    HistoricalInstrumentManifestEntry,
    InstrumentFileSpec,
)
from .clock import (
    ClockBackwardAdvanceError,
    ClockInvalidTimeError,
    ClockNotInitializedError,
    SimulationClock,
    SimulationClockError,
)

__stage__ = "HE-1"

__all__ = [
    "__stage__",
    # data source
    "HistoricalDataSource",
    "InstrumentFileSpec",
    "HistoricalBar",
    "HistoricalDataset",
    "HistoricalDatasetManifest",
    "HistoricalInstrumentManifestEntry",
    "DATASET_MANIFEST_SCHEMA_VERSION",
    # data source errors
    "HistoricalDataSourceError",
    "DataSourceIdentityError",
    "DataSourceFileError",
    "DataSourceSchemaError",
    "DataSourceRecordError",
    # clock
    "SimulationClock",
    # clock errors
    "SimulationClockError",
    "ClockNotInitializedError",
    "ClockInvalidTimeError",
    "ClockBackwardAdvanceError",
]
