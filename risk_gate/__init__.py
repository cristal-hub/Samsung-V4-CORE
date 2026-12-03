# risk_gate/__init__.py
# SAMSUNG V4 — STAGE H.7.2.5. Risk Gate — публичный API пакета
# (V-11=ACCEPT: имя пакета risk_gate/ и компонента RiskGate утверждены
# владельцем, H.6.2.1; реализация утверждённой архитектуры H.7.2 по
# отдельному ТЗ владельца — H.7.2.5; решения RQ-1…RQ-12 — APPROVED,
# H.7.2.4, протокол — OWNER_DECISIONS_RATIFICATION_H7_2_4.md).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Risk Gate — инфраструктурный слой контроля ограничений риска,
# расположенный после H.7.0 Decision Stream Reader и H.7.1 Signal
# Interpreter и перед будущим H.7.3 Virtual Position Manager: DC-5
# SignalRecord + RiskProfile (данные владельца) + RiskContext (передаётся
# извне) → DC-6 RiskVerdict; DC-2 ResetNotice → очистка реестра
# идемпотентности и floor ТОЛЬКО указанного экземпляра; append-only
# журнал проверок RiskJournal с canonical SHA-256; fail-closed поведение
# (ARCHITECTURE_H7_2.md §1).
#
# Границы (§3/§12 ТЗ H.7.2; PUBLIC_API_AND_DEPENDENCIES.md §6/§7): только
# stdlib + публичные API принятых пакетов (signal_interpretation H.7.1 —
# DC-5; decision_stream H.7.0 — DC-2; validators H.2); никакого I/O,
# сети, системного времени, случайности, асинхронности, потоков; никаких
# приватных полей принятых компонентов; никаких обратных импортов из
# принятых пакетов в downstream; Risk Gate НЕ вызывает decide(), Reader
# и Signal Interpreter — потребляет только их результаты; не
# импортирует H.7.3 (virtual_position/) — направление зависимостей
# virtual_position/ → risk_gate/ (RQ-11 A — APPROVED). Risk Gate не
# является Decision Engine, Signal Interpreter, торговой стратегией,
# генератором сигналов, менеджером позиций/ордеров, механизмом
# исполнения или брокерским адаптером: PERMITTED означает ТОЛЬКО
# «кандидат прошёл применимые проверки и может быть передан следующему
# инфраструктурному слою» — НЕ создание позиции, НЕ исполнение сделки,
# НЕ команда закрытия. Торговая стратегия, оптимизация, backtest,
# индикаторы, sizing, виртуальные позиции/ордера, исполнение,
# LIVE/sandbox execution, FORCE_TRADE отсутствуют.
#
# Экспорт — дословно через __init__.py (прецедент
# signal_interpretation/__init__.py [ФАКТ]); никаких скрытых экспортов.

from __future__ import annotations

# Bootstrap принятых путей базы (H.2/H.3) ДО любых импортов
# validators/decision_engine/decision_stream/signal_interpretation
# (прецедент decision_engine/__init__.py, decision_stream/__init__.py,
# signal_interpretation/__init__.py).
import decision_engine  # noqa: F401  (bootstrap + публичный API H.6)
import decision_stream  # noqa: F401  (публичный API H.7.0 — DC-1…DC-4)
import signal_interpretation  # noqa: F401  (публичный API H.7.1 — DC-5)

from risk_gate.errors import (                           # noqa: E402
    RiskGateError,
    RiskGateConfigError,
    RiskGateInputError,
    RiskGateStateError,
    RiskGateEvaluationError,
)
from risk_gate.policy import (                           # noqa: E402
    MAX_ACTIVE_POSITIONS,
    MAX_POSITIONS_PER_INSTRUMENT,
    MAX_INSTRUMENT_EXPOSURE,
    MAX_TOTAL_EXPOSURE,
    MIN_PERIOD_PNL,
    MAX_CONSECUTIVE_LOSSES,
    RISK_CONSTRAINT_GROUPS,
    ConstraintSpec,
    RiskProfile,
    identity_payload as profile_identity_payload,
)
from risk_gate.context import (                          # noqa: E402
    PORTFOLIO_POSITIONS,
    INSTRUMENT_EXPOSURE,
    TOTAL_EXPOSURE,
    CUMULATIVE_RESULT,
    CONSECUTIVE_LOSSES,
    RISK_CONTEXT_SECTIONS,
    RiskContext,
    identity_payload as context_identity_payload,
    validate_context_structure,
)
from risk_gate.verdict import (                          # noqa: E402
    VERDICT_STATUS_VALUES,
    RISK_REASON_CODES,
    RISK_ALLOWED,
    RISK_POLICY_ABSENT,
    RISK_POLICY_DENIED,
    RISK_LIMIT_EXCEEDED,
    RISK_STATE_UNAVAILABLE,
    RISK_INTEGRITY_VIOLATION,
    RISK_INTERNAL_ERROR,
    VERDICT_PERMITTED,
    VERDICT_BLOCKED,
    VERDICT_INDETERMINATE,
    VERDICT_ERROR,
    VERDICT_IDENTITY_PAYLOAD_FIELDS,
    RiskVerdict,
)
from risk_gate.journal import (                          # noqa: E402
    RECORD_KIND_VERDICT,
    RECORD_KIND_RISK_GATE_INTEGRITY_VIOLATION,
    RECORD_KIND_RESET,
    RECORD_KIND_RESET_REPEAT,
    RECORD_KIND_RISK_GATE_EVALUATION_ERROR,
    ALLOWED_RECORD_KINDS,
    AUDIT_ONLY_RECORD_KINDS,
    RiskJournal,
)
from risk_gate.gate import (                             # noqa: E402
    ROUTABLE_SIGNAL_KINDS,
    RiskGate,
)

__version__ = "1.0.0"

__all__ = [
    # RiskGate (V-11=ACCEPT: имя компонента утверждено)
    "RiskGate",
    # DC-6 RiskVerdict (DATA_CONTRACTS_H7_2.md §2)
    "RiskVerdict",
    # RiskProfile — политика риска — данные владельца (§3)
    "RiskProfile",
    "ConstraintSpec",
    # RiskContext — контекст риска (§5)
    "RiskContext",
    "validate_context_structure",
    # append-only журнал проверок (§6)
    "RiskJournal",
    # закрытый реестр групп ограничений v1 (§4.1)
    "RISK_CONSTRAINT_GROUPS",
    "MAX_ACTIVE_POSITIONS",
    "MAX_POSITIONS_PER_INSTRUMENT",
    "MAX_INSTRUMENT_EXPOSURE",
    "MAX_TOTAL_EXPOSURE",
    "MIN_PERIOD_PNL",
    "MAX_CONSECUTIVE_LOSSES",
    # закрытый реестр разделов контекста (§5.1)
    "RISK_CONTEXT_SECTIONS",
    "PORTFOLIO_POSITIONS",
    "INSTRUMENT_EXPOSURE",
    "TOTAL_EXPOSURE",
    "CUMULATIVE_RESULT",
    "CONSECUTIVE_LOSSES",
    # закрытые словари статусов и причин (§4.2/§4.3)
    "VERDICT_STATUS_VALUES",
    "RISK_REASON_CODES",
    "RISK_ALLOWED",
    "RISK_POLICY_ABSENT",
    "RISK_POLICY_DENIED",
    "RISK_LIMIT_EXCEEDED",
    "RISK_STATE_UNAVAILABLE",
    "RISK_INTEGRITY_VIOLATION",
    "RISK_INTERNAL_ERROR",
    "VERDICT_PERMITTED",
    "VERDICT_BLOCKED",
    "VERDICT_INDETERMINATE",
    "VERDICT_ERROR",
    "VERDICT_IDENTITY_PAYLOAD_FIELDS",
    # закрытые kind записей журнала (§6.2; не смешиваются со словарём
    # verdict_status/signal_kind)
    "RECORD_KIND_VERDICT",
    "RECORD_KIND_RISK_GATE_INTEGRITY_VIOLATION",
    "RECORD_KIND_RESET",
    "RECORD_KIND_RESET_REPEAT",
    "RECORD_KIND_RISK_GATE_EVALUATION_ERROR",
    "ALLOWED_RECORD_KINDS",
    "AUDIT_ONLY_RECORD_KINDS",
    # identity-payload (детерминизм; прецедент identity_payload H.7.1)
    "profile_identity_payload",
    "context_identity_payload",
    # маршрутизируемые signal_kind (ЗАКРЫТЫЙ Signal Dictionary,
    # V-11=ACCEPT; источник — signal_interpretation)
    "ROUTABLE_SIGNAL_KINDS",
    # иерархия ошибок (PUBLIC_API_AND_DEPENDENCIES.md §5; зеркало P-23)
    "RiskGateError",
    "RiskGateConfigError",
    "RiskGateInputError",
    "RiskGateStateError",
    "RiskGateEvaluationError",
]
