# decision_engine/__init__.py
# SAMSUNG V4 — STAGE H.6.1. Decision Engine — вычислительный слой
# решений (публичный API пакета).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Decision Engine НЕ является торговым роботом: он интерпретирует
# block_outputs по логике DefinitionDocument со значениями
# ValidatedProfile.normalized_params и формирует формализованное
# решение с полной диагностической трассой. Брокерских заявок нет,
# позициями не управляет, lifecycle H.3 не изменяет.
#
# Границы (ТЗ H.6.1 §2): только stdlib + принятые публичные API
# H.2/H.3/H.5; никакого I/O, сети, системного времени, случайности,
# асинхронности и потоков в вычислительном ядре.

from __future__ import annotations

import importlib.util
import os
import sys

__version__ = "1.0.0"

_REQUIRED_BASE_MODULES = ("validators", "strategy_runtime",
                          "runtime_test_blocks")


def _module_importable(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def _search_base_roots(package_dir: str):
    """Поиск корней принятых пакетов H.2 и H.3 среди предков (прецедент
    bootstrap runtime_orchestration/__init__.py [ПРИНЯТО])."""
    h2_root = None
    h3_root = None
    current = package_dir
    for _level in range(8):
        current = os.path.dirname(current)
        if h2_root is None and os.path.isdir(os.path.join(
                current, "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED")):
            h2_root = os.path.join(
                current, "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED")
        if h2_root is None and os.path.isdir(os.path.join(
                current, "SAMSUNG_V4_STAGE_H2_STRATEGY_PROFILES_AND_REGISTRY")):
            h2_root = os.path.join(
                current, "SAMSUNG_V4_STAGE_H2_STRATEGY_PROFILES_AND_REGISTRY")
        for h3_layout in (
                ("Samsung_V4_STAGE_H3", "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME"),
                ("SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME",),
        ):
            candidate = os.path.join(current, *h3_layout)
            if h3_root is None and os.path.isdir(candidate):
                h3_root = candidate
    return h2_root, h3_root


def _bootstrap_base_paths():
    """Подключение корней принятых пакетов к sys.path (только при
    необходимости; собственного пути база не меняет)."""
    if all(_module_importable(name) for name in _REQUIRED_BASE_MODULES):
        return None, None
    package_dir = os.path.dirname(os.path.abspath(__file__))
    h2_root, h3_root = _search_base_roots(package_dir)
    missing = [name for name in _REQUIRED_BASE_MODULES
               if not _module_importable(name)]
    if missing:
        if h2_root is not None and h2_root not in sys.path:
            sys.path.insert(0, h2_root)
        if h3_root is not None and h3_root not in sys.path:
            sys.path.insert(0, h3_root)
    still_missing = [name for name in _REQUIRED_BASE_MODULES
                     if not _module_importable(name)]
    if still_missing:
        raise ImportError(
            "decision_engine: не найдены принятые пакеты базы "
            f"{still_missing} (ожидается корень репозитория с "
            "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/ и "
            "Samsung_V4_STAGE_H3/)")
    return h2_root, h3_root


_H2_ROOT_FOUND, _H3_ROOT_FOUND = _bootstrap_base_paths()

from decision_engine.errors import (                    # noqa: E402
    DecisionEngineError,
    DecisionConfigError,
    DecisionInputError,
    DecisionStateError,
    DecisionEvaluationError,
)
from decision_engine.decision_model import (            # noqa: E402
    DecisionKind,
    EntryPartStatus,
    ExitPartStatus,
    ConditionOutcome,
    DecisionReason,
    DecisionResult,
    DecisionResultError,
    ConditionTraceEntry,
    FiredRule,
    EntryDecisionPart,
    ExitDecisionPart,
    DECISION_REASON_CODES,
    CATEGORY_REASON_SETS,
    build_decision_result,
    decision_sha256_of,
)
from decision_engine.decision_config import (           # noqa: E402
    DecisionOutputBinding,
    DecisionConfig,
    compute_decision_config_sha256,
    CADENCE_BAR_ONLY,
    CADENCE_BAR_AND_TICKS,
    ALLOWED_CADENCE_MODES,
)
from decision_engine.decision_input import (            # noqa: E402
    DecisionInput,
    DecisionInputAdapter,
    ResetSignal,
    DeliveryFailure,
)
from decision_engine.condition_evaluator import (       # noqa: E402
    ConditionEvaluator,
    StateView,
    ConditionEvaluation,
    NodeResult,
    build_condition_key,
    and3,
    or3,
    TRUE,
    FALSE,
    INDETERMINATE,
    NOT_EVALUATED,
)
from decision_engine.logic_evaluator import (           # noqa: E402
    EntryLogicEvaluator,
    ExitLogicEvaluator,
    EntryEvaluation,
    ExitEvaluation,
    ScoringResult,
)
from decision_engine.scoring_evaluator import (         # noqa: E402
    ScoringEvaluator,
)
from decision_engine.decision_state import DecisionState  # noqa: E402
from decision_engine.decision_journal import (          # noqa: E402
    DecisionJournal,
    H5_DELIVERY_REASON_CODES,
)
from decision_engine.decision_engine import DecisionEngine  # noqa: E402

__all__ = [
    "DecisionEngine",
    "DecisionConfig",
    "DecisionOutputBinding",
    "DecisionInput",
    "DecisionInputAdapter",
    "ResetSignal",
    "DeliveryFailure",
    "DecisionResult",
    "DecisionReason",
    "DecisionKind",
    "EntryPartStatus",
    "ExitPartStatus",
    "ConditionOutcome",
    "DecisionResultError",
    "ConditionTraceEntry",
    "FiredRule",
    "EntryDecisionPart",
    "ExitDecisionPart",
    "DECISION_REASON_CODES",
    "CATEGORY_REASON_SETS",
    "build_decision_result",
    "decision_sha256_of",
    "compute_decision_config_sha256",
    "CADENCE_BAR_ONLY",
    "CADENCE_BAR_AND_TICKS",
    "ALLOWED_CADENCE_MODES",
    "ConditionEvaluator",
    "StateView",
    "ConditionEvaluation",
    "NodeResult",
    "build_condition_key",
    "and3",
    "or3",
    "TRUE",
    "FALSE",
    "INDETERMINATE",
    "NOT_EVALUATED",
    "EntryLogicEvaluator",
    "ExitLogicEvaluator",
    "EntryEvaluation",
    "ExitEvaluation",
    "ScoringResult",
    "ScoringEvaluator",
    "DecisionState",
    "DecisionJournal",
    "H5_DELIVERY_REASON_CODES",
    "DecisionEngineError",
    "DecisionConfigError",
    "DecisionInputError",
    "DecisionStateError",
    "DecisionEvaluationError",
]
