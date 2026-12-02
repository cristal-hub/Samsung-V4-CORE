# signal_interpretation/__init__.py
# SAMSUNG V4 — STAGE H.7.1. Signal Interpreter — публичный API пакета
# (V-11=ACCEPT: имя пакета signal_interpretation/ утверждено
# владельцем, H.6.2.1).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Signal Interpreter — инфраструктура интерпретации результатов
# Decision Engine: DC-1 DecisionEvent (H.7.0) → DC-5 SignalRecord по
# неизменяемой политике signal_interpretation_policy_v1; DC-2
# ResetNotice → очистка реестра идемпотентности экземпляра;
# append-only журнал сигналов с canonical SHA-256; fail-closed
# поведение (ТЗ H.7.1 §1).
#
# Границы (ТЗ H.7.1 §3/§15/§16): только stdlib + публичные API
# принятых пакетов (decision_stream H.7.0 — DC-1/DC-2;
# decision_engine — ТОЛЬКО закрытая таксономия Q-6 и статусы частей
# [ФАКТ decision_model.py]; validators H.2); никакого I/O, сети,
# системного времени, случайности, асинхронности, потоков; никаких
# приватных полей принятых компонентов; никаких обратных импортов из
# H.6 в downstream; никаких вызовов decide()/EventLoop/Dispatcher;
# Interpreter не изменяет H.7.0. Сигналы не являются торговыми
# действиями: ENTRY_SIGNAL/EXIT_SIGNAL — только интерпретация
# кандидата Decision Engine, они НЕ означают разрешения на
# исполнение; NO_SIGNAL не создаёт торгового действия; ERROR_SIGNAL —
# audit/diagnostic результат (V-12=A). Торговая стратегия,
# оптимизация, backtest, индикаторы, sizing, риск-менеджмент,
# виртуальные позиции/ордера, исполнение, LIVE/sandbox execution,
# FORCE_TRADE отсутствуют (ТЗ H.7.1 §15).

from __future__ import annotations

# Bootstrap принятых путей базы (H.2/H.3) ДО любых импортов
# validators/decision_engine (прецедент decision_engine/__init__.py и
# decision_stream/__init__.py).
import decision_engine  # noqa: F401  (bootstrap + закрытая таксономия)
import decision_stream  # noqa: F401  (публичный API H.7.0 — DC-1/DC-2)

from signal_interpretation.errors import (                # noqa: E402
    InterpreterError,
    InterpreterConfigError,
    InterpreterInputError,
    InterpreterStateError,
    InterpreterEvaluationError,
)
from signal_interpretation.policy import (                # noqa: E402
    INTERPRETATION_POLICY_VERSION,
    SIGNAL_KIND_ENTRY_SIGNAL,
    SIGNAL_KIND_EXIT_SIGNAL,
    SIGNAL_KIND_NO_SIGNAL,
    SIGNAL_KIND_ERROR_SIGNAL,
    SIGNAL_KIND_VALUES,
    DECISION_TO_SIGNAL_KIND,
    ENTRY_STATUS_VALUES,
    EXIT_STATUS_VALUES,
    POLICY_V1_RULES,
    interpret_decision,
    check_status_consistency,
)
from signal_interpretation.model import (                 # noqa: E402
    IDENTITY_PAYLOAD_FIELDS,
    SignalRecord,
    identity_payload,
)
from signal_interpretation.journal import (               # noqa: E402
    RECORD_KIND_SIGNAL,
    RECORD_KIND_RESET,
    RECORD_KIND_RESET_REPEAT,
    RECORD_KIND_INTERPRETER_EVALUATION_ERROR,
    ALLOWED_RECORD_KINDS,
    AUDIT_ONLY_RECORD_KINDS,
    SignalJournal,
)
from signal_interpretation.interpreter import (           # noqa: E402
    SignalInterpreter,
)

__version__ = "1.0.0"

__all__ = [
    # Interpreter (V-11=ACCEPT: имя компонента утверждено)
    "SignalInterpreter",
    # DC-5 SignalRecord (ТЗ H.7.1 §4)
    "SignalRecord",
    # append-only журнал сигналов (ТЗ H.7.1 §10)
    "SignalJournal",
    # политика интерпретации v1 (ТЗ H.7.1 §5–§6)
    "INTERPRETATION_POLICY_VERSION",
    "SIGNAL_KIND_ENTRY_SIGNAL",
    "SIGNAL_KIND_EXIT_SIGNAL",
    "SIGNAL_KIND_NO_SIGNAL",
    "SIGNAL_KIND_ERROR_SIGNAL",
    "SIGNAL_KIND_VALUES",
    "DECISION_TO_SIGNAL_KIND",
    "ENTRY_STATUS_VALUES",
    "EXIT_STATUS_VALUES",
    "POLICY_V1_RULES",
    "interpret_decision",
    "check_status_consistency",
    # identity-payload signal_sha256 (ТЗ H.7.1 §7)
    "IDENTITY_PAYLOAD_FIELDS",
    "identity_payload",
    # закрытые kind записей журнала (ТЗ H.7.1 §10; не смешиваются со
    # словарём signal_kind)
    "RECORD_KIND_SIGNAL",
    "RECORD_KIND_RESET",
    "RECORD_KIND_RESET_REPEAT",
    "RECORD_KIND_INTERPRETER_EVALUATION_ERROR",
    "ALLOWED_RECORD_KINDS",
    "AUDIT_ONLY_RECORD_KINDS",
    # иерархия ошибок (ТЗ H.7.1 §13)
    "InterpreterError",
    "InterpreterConfigError",
    "InterpreterInputError",
    "InterpreterStateError",
    "InterpreterEvaluationError",
]
