# virtual_position/__init__.py
# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION. Virtual Position Manager —
# публичный API пакета (V-11=ACCEPT: имя пакета virtual_position/
# утверждено владельцем, H.6.2.1; реализация утверждённой архитектуры
# H7.3 по ТЗ владельца — группы A–G).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Virtual Position Manager — ПЯТЫЙ функциональный слой downstream-
# конвейера (после Risk Gate H.7.2, перед будущими H.7.4 Ledger /
# H.7.5 Virtual Execution / H.7.6 персистентность): DC-5 SignalRecord +
# DC-6 RiskVerdict (allowed=True) + обязательная валидированная
# ExecutionPrice (PD-6, DIRECT v1) → DC-7 PositionTransition /
# VirtualPosition; advance-first протокол (PD-20/CORRECTION-2); два
# реестра идемпотентности (PD-17); RESET_CLEARING без фиктивного PnL
# (PD-11); append-only PositionJournal + recover() из СОБСТВЕННОГО
# журнала (PD-13); GROSS NON-NEGATIVE EXPOSURE (PD-10, H.7.3.5).
#
# Границы (ARCHITECTURE §5/§8; S-12; RQ-11): только stdlib + публичные
# API принятых пакетов (decision_stream H.7.0 — DC-2;
# signal_interpretation H.7.1 — DC-5; risk_gate H.7.2 — DC-6; validators
# H.2 — канонизация); никакого I/O, сети, системного времени,
# случайности, потоков; никаких брокерских API/LIVE ORDERS/реальных
# денег/ордеров; никакой загрузки исторических данных; никакого
# RiskContext-конструирования (PD-16 — внешний glue-адаптер); никакой
# записи DC-9; никаких импортов decision_engine в собственных модулях
# (только bootstrap-эффект), runtime_orchestration, strategy_runtime
# (H.3), candidate (Stage A); обратные импорты из принятых пакетов в
# virtual_position отсутствуют (все принятые пакеты НИКОГДА не
# импортируют H.7.3). VPM НЕ является торговой стратегией, генератором
# сигналов, исполнителем, брокерским адаптером; FORCE_TRADE отсутствует.
#
# Экспорт — дословно через __init__.py (прецедент
# signal_interpretation/__init__.py, risk_gate/__init__.py); никаких
# скрытых экспортов.

from __future__ import annotations

# Bootstrap принятых путей базы (H.2/H.3) ДО любых импортов
# validators/decision_engine/decision_stream/signal_interpretation/
# risk_gate (прецедент risk_gate/__init__.py).
import decision_engine  # noqa: F401  (bootstrap + публичный API H.6)
import decision_stream  # noqa: F401  (публичный API H.7.0 — DC-1/DC-2)
import signal_interpretation  # noqa: F401  (публичный API H.7.1 — DC-5)
import risk_gate  # noqa: F401  (публичный API H.7.2 — DC-6)

from virtual_position.errors import (                    # noqa: E402
    PositionError,
    PositionConfigError,
    PositionInputError,
    PositionStateError,
    PositionEvaluationError,
)
from virtual_position.dictionaries import (              # noqa: E402
    POSITION_TRANSITION_KINDS,
    STATE_CHANGING_KINDS,
    DIAGNOSTIC_KINDS,
    POSITION_STATUS_VALUES,
    OCCURRENCE_STATUS_VALUES,
    POSITION_DIRECTION_VALUES,
    PRICE_BASIS_VALUES,
    PRICE_SOURCE_POLICY_VALUES,
    TIME_POLICY_VALUES,
    FORBIDDEN_PRICE_FALLBACKS,
    FORBIDDEN_QUANTITY_SOURCES,
    POSITION_DATA_UNAVAILABLE_REASONS,
    UNSUPPORTED_OPERATION_REASONS,
    PROTOCOL_VIOLATION_REASONS,
    PORTFOLIO_VIEW_COMPLETENESS_REASONS,
    POSITION_JOURNAL_KINDS,
    JOURNAL_SOURCES,
    STREAK_OUTCOME_VALUES,
    RECOVERY_STATUS_VALUES,
    OPENED,
    CLOSED,
    RESET_CLEARING,
    ENTRY_IGNORED_POSITION_OPEN,
    EXIT_IGNORED_NO_POSITION,
    EXECUTION_PRICE_REJECTED,
    POSITION_DATA_UNAVAILABLE,
    UNSUPPORTED_OPERATION,
    FLAT,
    OPEN,
    CLOSED_STATUS,
    CLEARED,
    LONG,
    SHORT,
    OWNER_EXPLICIT,
    SAME_EVENT_LATER_POINT,
    LATER_EVENT,
)
from virtual_position.canonical import (                 # noqa: E402
    canonical_json,
    canonical_sha256,
    deep_freeze,
    jsonable_copy,
    position_id_from,
    position_key_sha256_from,
    reset_clearing_decision_key,
)
from virtual_position.policy import (                    # noqa: E402
    PositionOperationPolicy,
    DirectionPolicy,
    QuantityPolicy,
    PricePolicy,
    PrecisionPolicy,
    FeesPolicy,
    UnitsPolicy,
    OpenPositionPolicy,
    ResetClearingPolicy,
    ValuationPolicy,
    StreakRules,
    PeriodPolicy,
    build_policy,
    policy_identity_payload,
)
from virtual_position.pricing import (                   # noqa: E402
    ExecutionPrice,
    ReferencePrice,
    MarketDataView,
    validate_execution_price_causality,
    execution_price_sha256_of,
    reference_price_sha256_of,
)
from virtual_position.model import (                     # noqa: E402
    SlotIdentity,
    VirtualPosition,
    PositionTransition,
    PositionView,
    PortfolioView,
)
from virtual_position.journal import PositionJournal     # noqa: E402
from virtual_position.state_machine import (             # noqa: E402
    resolve_transition_kind,
    check_transition,
    build_state_snapshot,
)
from virtual_position.views import build_portfolio_view  # noqa: E402
from virtual_position.manager import (                   # noqa: E402
    VirtualPositionManager,
)

__version__ = "1.0.0"

__all__ = [
    # VirtualPositionManager (V-11=ACCEPT: имя компонента утверждено)
    "VirtualPositionManager",
    # объекты контрактов (DC-7/T, DC-7/V, VP-1…VP-6, VP-2)
    "VirtualPosition", "PositionTransition", "PositionView",
    "PortfolioView", "SlotIdentity",
    "ExecutionPrice", "ReferencePrice", "MarketDataView",
    "PositionOperationPolicy",
    "DirectionPolicy", "QuantityPolicy", "PricePolicy", "PrecisionPolicy",
    "FeesPolicy", "UnitsPolicy", "OpenPositionPolicy",
    "ResetClearingPolicy", "ValuationPolicy", "StreakRules", "PeriodPolicy",
    "build_policy", "policy_identity_payload",
    # журнал (VP-3)
    "PositionJournal",
    # FSM-хелперы (Group E; guards-конвейер — manager.apply)
    "resolve_transition_kind", "check_transition", "build_state_snapshot",
    # views
    "build_portfolio_view",
    # pricing-хелперы (PD-6 причинность; NQ-5 provider; PD-7 precision)
    "validate_execution_price_causality",
    "execution_price_sha256_of", "reference_price_sha256_of",
    # canonical (H.2 принятая база; PD-1 identity)
    "canonical_json", "canonical_sha256", "deep_freeze", "jsonable_copy",
    "position_id_from", "position_key_sha256_from",
    "reset_clearing_decision_key",
    # иерархия ошибок (ERROR_MODEL §1; зеркало P-23)
    "PositionError", "PositionConfigError", "PositionInputError",
    "PositionStateError", "PositionEvaluationError",
    # закрытые словари (ERROR_MODEL §4; DATA_CONTRACTS §9; расширение —
    # отдельное решение владельца)
    "POSITION_TRANSITION_KINDS", "STATE_CHANGING_KINDS",
    "DIAGNOSTIC_KINDS", "POSITION_STATUS_VALUES",
    "OCCURRENCE_STATUS_VALUES", "POSITION_DIRECTION_VALUES",
    "PRICE_BASIS_VALUES", "PRICE_SOURCE_POLICY_VALUES",
    "TIME_POLICY_VALUES", "FORBIDDEN_PRICE_FALLBACKS",
    "FORBIDDEN_QUANTITY_SOURCES", "POSITION_DATA_UNAVAILABLE_REASONS",
    "UNSUPPORTED_OPERATION_REASONS", "PROTOCOL_VIOLATION_REASONS",
    "PORTFOLIO_VIEW_COMPLETENESS_REASONS", "POSITION_JOURNAL_KINDS",
    "JOURNAL_SOURCES", "STREAK_OUTCOME_VALUES", "RECOVERY_STATUS_VALUES",
    "OPENED", "CLOSED", "RESET_CLEARING", "ENTRY_IGNORED_POSITION_OPEN",
    "EXIT_IGNORED_NO_POSITION", "EXECUTION_PRICE_REJECTED",
    "POSITION_DATA_UNAVAILABLE", "UNSUPPORTED_OPERATION",
    "FLAT", "OPEN", "CLOSED_STATUS", "CLEARED", "LONG", "SHORT",
    "OWNER_EXPLICIT", "SAME_EVENT_LATER_POINT", "LATER_EVENT",
]
