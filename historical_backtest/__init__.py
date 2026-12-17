# historical_backtest/__init__.py
# SAMSUNG V4-CORE — HISTORICAL BACKTESTER (ФАЗЫ 1-6 ЕДИНОГО ТЗ).
#
# НАЗНАЧЕНИЕ: полноценный исторический бэктестер торговых стратегий на
# 5-минутных OHLCV-данных. РЕЖИМ: READ ONLY DATA / RESEARCH ONLY /
# VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO BROKER EXECUTION /
# NO REAL MONEY. Пакет НИКОГДА не обращается к сети, брокеру и не
# создаёт реальных ордеров; работает только на локальных исторических
# CSV и только с виртуальными позициями.
#
# РЕИСПОЛЬЗОВАНИЕ ПРИНЯТЫХ КОМПОНЕНТОВ (не параллельные реализации):
#   * historical_engine.HistoricalDataSource/HistoricalDataset — загрузка,
#     проверки качества и SHA-256 исторического набора;
#   * historical_engine.HistoricalEventDriver + SimulationClock —
#     детерминированный хронологический поток BAR_CLOSED (порядок
#     (event_time, FIGI), без look-ahead);
#   * H.2 strategy_definitions/parameter_profiles/block_registry/
#     active_selection/validators — определение стратегии, профили
#     параметров, реестр спецификаций блоков, канонический SHA-256;
#   * H.3 strategy_runtime — RuntimeInstance/ExecutiveBlockRegistry
#     (реальные вычислительные блоки стратегии);
#   * H.5 runtime_orchestration — InstrumentDirectory/RuntimeAssembler/
#     диспетчер/последовательный цикл/RunSpec;
#   * H.6 decision_engine — DecisionEngine (вычисление стратегических
#     решений по block-outputs);
#   * H.7.0 decision_stream, H.7.1 signal_interpretation,
#     H.7.2 risk_gate — конвейер сигнал/риск;
#   * H.7.3.1 virtual_position — единственный владелец жизненного цикла
#     виртуальных позиций (FLAT -> OPEN -> CLOSED) и реализованного PnL;
#   * H.7.5 virtual_execution — виртуальные ордера/филлы и
#     ExecutionCompositionRoot (execution_enabled=True ТОЛЬКО внутри
#     этого пакета; EXECUTION_DISABLED существующего HE-3 не затрагивается).
#
# КОНТРАКТ БЕЗОПАСНОСТИ HE-3: historical_engine.virtual_integration.
# EXECUTION_DISABLED == True остаётся неизменным; настоящий пакет НЕ
# использует VirtualIntegrationBuilder/VirtualHistoryRunner и строит
# собственную явную композицию из ПУБЛИЧНЫХ API перечисленных слоёв.
#
# САМОБОРОТ ЗАВИСИМОСТЕЙ (fail-closed, прецедент runtime_orchestration):
# перед импортом подмодулей выполняется детерминированный поиск принятых
# баз H.2/H.3 по предкам каталога пакета; отсутствующая база — ImportError.
# Только stdlib; никаких потоков/сети/файловых мутаций вне отчётных
# каталогов, заданных конфигурацией прогона.

from __future__ import annotations

import os
import sys

__version__ = "1.0.0"
__stage__ = "HISTORICAL_BACKTEST_V1"

_REQUIRED_BASE_MODULES = ("validators", "strategy_runtime")

_H2_LAYOUTS = (
    ("Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED", None),
    ("Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED",
     "SAMSUNG_V4_STAGE_H2_STRATEGY_PROFILES_AND_REGISTRY"),
    ("Samsung_V4_STAGE_H2",
     "SAMSUNG_V4_STAGE_H2_STRATEGY_PROFILES_AND_REGISTRY"),
)
_H3_LAYOUTS = (
    ("Samsung_V4_STAGE_H3", "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME"),
    ("Samsung_V4_STAGE_H3_STRATEGY_RUNTIME", None),
)


def _search_base_roots(start_dir: str) -> "dict[str, str]":
    """Детерминированный поиск корней принятых баз по предкам каталога.

    Возвращает {'repo_root':..., 'h2_root':..., 'h3_root':...}; при
    неудаче — ImportError (fail-closed, никакого молчаливого пропуска).
    """
    roots: "dict[str, str]" = {}
    current = os.path.abspath(start_dir)
    repo_root = None
    h2_root = None
    h3_root = None
    for _level in range(8):
        if repo_root is None and \
                os.path.isdir(os.path.join(current, "historical_engine")):
            repo_root = current
        if h2_root is None:
            for head, tail in _H2_LAYOUTS:
                base = os.path.join(current, head)
                probe = os.path.join(base, tail) if tail else base
                if os.path.isdir(
                        os.path.join(probe, "strategy_definitions")):
                    h2_root = probe
                    break
        if h3_root is None:
            for head, tail in _H3_LAYOUTS:
                base = os.path.join(current, head)
                probe = os.path.join(base, tail) if tail else base
                if os.path.isdir(
                        os.path.join(probe, "strategy_runtime")):
                    h3_root = probe
                    break
        if repo_root is not None and h2_root is not None \
                and h3_root is not None:
            break
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent
    missing = [name for name, value in
               (("repo_root", repo_root), ("h2_root", h2_root),
                ("h3_root", h3_root)) if value is None]
    if missing:
        raise ImportError(
            "historical_backtest: не найдены принятые базы репозитория "
            f"({', '.join(missing)}); ожидается размещение пакета в корне "
            "Samsung-V4-CORE рядом с historical_engine/, "
            "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/ и Samsung_V4_STAGE_H3/")
    roots["repo_root"] = repo_root
    roots["h2_root"] = h2_root
    roots["h3_root"] = h3_root
    return roots


def _bootstrap_base_paths() -> "dict[str, str]":
    roots = _search_base_roots(os.path.dirname(os.path.abspath(__file__)))
    for path in (roots["h2_root"], roots["h3_root"], roots["repo_root"]):
        if path not in sys.path:
            sys.path.insert(0, path)
    return roots


_ROOTS = _bootstrap_base_paths()

# Защитный контракт HE-3 переэкспортируется для проверок безопасности
# (тесты пакета и внешние проверки читают ЭТОТ алиас; сам флаг не
# изменяется и не обходится).
from historical_engine.virtual_integration import (  # noqa: E402
    EXECUTION_DISABLED,
)

if EXECUTION_DISABLED is not True:  # pragma: no cover - защита глубины
    raise ImportError(
        "historical_backtest: защитный контракт HE-3 нарушен "
        f"(EXECUTION_DISABLED={EXECUTION_DISABLED!r}); бэктестер "
        "допускает только виртуальное историческое исполнение")

from historical_backtest.errors import (  # noqa: E402
    BacktestError,
    BacktestConfigError,
    BacktestDataError,
    BacktestExecutionError,
    BacktestSafetyError,
)
from historical_backtest.config import (  # noqa: E402
    BacktestConfig,
    InstrumentConfig,
    RiskConfig,
    CostsConfig,
    ExecutionConfigSpec,
    load_config_file,
    config_sha256,
)
from historical_backtest.strategy_blocks import (  # noqa: E402
    SMA_CROSS_ENTRY_BLOCK_ID,
    SMA_CROSS_EXIT_BLOCK_ID,
    build_backtest_specification_registry,
    register_backtest_executors,
)

__all__ = [
    "__version__",
    "__stage__",
    "EXECUTION_DISABLED",
    "BacktestError",
    "BacktestConfigError",
    "BacktestDataError",
    "BacktestExecutionError",
    "BacktestSafetyError",
    "BacktestConfig",
    "InstrumentConfig",
    "RiskConfig",
    "CostsConfig",
    "ExecutionConfigSpec",
    "load_config_file",
    "config_sha256",
    "SMA_CROSS_ENTRY_BLOCK_ID",
    "SMA_CROSS_EXIT_BLOCK_ID",
    "build_backtest_specification_registry",
    "register_backtest_executors",
    "_ROOTS",
]
