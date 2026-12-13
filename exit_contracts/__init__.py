# exit_contracts/__init__.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE B — публичный API пакета.
#
# КОНТРАКТНЫЙ СЛОЙ EXIT FAMILY (TC-1...TC-4 + fail-closed adapter):
#   Stage B экспортирует ТОЛЬКО:
#     * четыре контрактных конверта (PositionContext, HistoricalContext,
#       StateDocument, ExitResult);
#     * предусмотренные спецификацией фабрики/codec (PositionContextFactory,
#       HistoricalContextFactory, StateDocumentCodec, ExitResultFactory);
#     * adapter scaffolding (ExitResultAdapter, MappingRules, PolicyBinding,
#       AdaptedExitDecision, AdaptedExitKind, версия пустой таблицы);
#     * классы ошибок (иерархия §6.5) и константы версий.
#
# Provider facades в Stage B НЕ экспортируются (спецификация §15.2 строка
# 1: "Provider facades are added only in their respective later provider
# stages" — Stage C/D; §16.2 row B/§20.2: providers/ в Stage B не
# создаётся). Пакет-слой — самостоятельный нижний слой: он не импортирует
# никакие существующие пакеты репозитория, кроме H.2 validators
# (canonical/immutability) — направление зависимостей строго однонаправ-
# ленное (§15.3/§15.4); обратные импорты из существующих пакетов в
# exit_contracts запрещены (AST-тест закрепляет).
#
# Режим Stage B (ратификация §5; ТЗ):
#   READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
#   NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
#   NO AUTOMATIC EXECUTION ACTIVATION.
#   Контракты не создают ордеров, позиций, сигналов и путей исполнения.

from .errors import (
    ErrorCategory,
    ExitContractError,
    ExitContractIndeterminateError,
    ExitContractOwnerBlockedError,
    HistoricalContextError,
    HistoricalContextInsufficientError,
    HistoricalContextInvalidError,
    HistoricalContextLookaheadError,
    PositionContextError,
    PositionContextInvalidError,
    PositionContextStaleError,
    StateDocumentError,
    StateDocumentIdentityError,
    StateDocumentInvalidError,
    StateDocumentVersionError,
    ExitResultAdapterError,
    ExitResultError,
    ExitResultInvalidError,
)
from .versioning import (
    EXIT_RESULT_V1,
    HISTORICAL_CONTEXT_V1,
    MAPPING_TABLE_VERSION_UNRATIFIED,
    POSITION_CONTEXT_V1,
    SUPPORTED_EXIT_RESULT_VERSIONS,
    SUPPORTED_HISTORICAL_CONTEXT_VERSIONS,
    SUPPORTED_MAPPING_TABLE_VERSIONS,
    SUPPORTED_POSITION_CONTEXT_VERSIONS,
    UnsupportedVersionError,
    require_supported_version,
)
from .position_context import (
    POSITION_DIRECTION_VALUES,
    POSITION_STATUS_VALUES,
    PositionContext,
    PositionContextFactory,
    PositionContextState,
    PositionSection,
    recomputed_position_state_sha256,
)
from .historical_context import (
    BoundEvent,
    ClosedBarRecord,
    HistoricalContext,
    HistoricalContextFactory,
    HistoricalContextStatus,
    recomputed_historical_context_sha256,
)
from .state_document import (
    STATE_DOCUMENT_SCOPE_RUNTIME_INSTANCE,
    StateDocument,
    StateDocumentCodec,
)
from .exit_result import (
    EvaluationStatus,
    EventBinding,
    ExitResult,
    ExitResultFactory,
    TradingOutcome,
    recomputed_exit_result_sha256,
)
from .exit_result_adapter import (
    AdaptedExitDecision,
    AdaptedExitKind,
    ExitResultAdapter,
    MappingRules,
    PolicyBinding,
    REASON_EVALUATED_WITHOUT_OUTCOME,
    REASON_EXIT_RESULT_TAMPERED,
    REASON_MAPPED_BY_TABLE,
    REASON_NO_BOOL_STATUS_PREFIX,
    REASON_NO_BOOL_UNMAPPED,
    REASON_RECEPTION_MALFORMED,
    REASON_RECEPTION_NOT_EXIT_RESULT,
    REASON_UNKNOWN_OUTCOME,
    REASON_UNKNOWN_STATUS,
)

__all__ = [
    # --- версия и границы ---------------------------------------------------
    "POSITION_CONTEXT_V1",
    "HISTORICAL_CONTEXT_V1",
    "EXIT_RESULT_V1",
    "MAPPING_TABLE_VERSION_UNRATIFIED",
    "SUPPORTED_POSITION_CONTEXT_VERSIONS",
    "SUPPORTED_HISTORICAL_CONTEXT_VERSIONS",
    "SUPPORTED_EXIT_RESULT_VERSIONS",
    "SUPPORTED_MAPPING_TABLE_VERSIONS",
    "UnsupportedVersionError",
    "require_supported_version",
    # --- TC-1 PositionContext ------------------------------------------------
    "PositionContext",
    "PositionSection",
    "PositionContextFactory",
    "PositionContextState",
    "POSITION_DIRECTION_VALUES",
    "POSITION_STATUS_VALUES",
    "recomputed_position_state_sha256",
    # --- TC-2 HistoricalContext ----------------------------------------------
    "HistoricalContext",
    "ClosedBarRecord",
    "BoundEvent",
    "HistoricalContextFactory",
    "HistoricalContextStatus",
    "recomputed_historical_context_sha256",
    # --- TC-3 StateDocument ---------------------------------------------------
    "StateDocument",
    "StateDocumentCodec",
    "STATE_DOCUMENT_SCOPE_RUNTIME_INSTANCE",
    # --- TC-4 ExitResult -------------------------------------------------------
    "ExitResult",
    "EventBinding",
    "EvaluationStatus",
    "TradingOutcome",
    "ExitResultFactory",
    "recomputed_exit_result_sha256",
    # --- ExitResult Adapter (fail-closed scaffolding, пустая таблица v0) -----
    "ExitResultAdapter",
    "MappingRules",
    "PolicyBinding",
    "AdaptedExitDecision",
    "AdaptedExitKind",
    "REASON_RECEPTION_NOT_EXIT_RESULT",
    "REASON_RECEPTION_MALFORMED",
    "REASON_EXIT_RESULT_TAMPERED",
    "REASON_UNKNOWN_STATUS",
    "REASON_UNKNOWN_OUTCOME",
    "REASON_EVALUATED_WITHOUT_OUTCOME",
    "REASON_MAPPED_BY_TABLE",
    "REASON_NO_BOOL_UNMAPPED",
    "REASON_NO_BOOL_STATUS_PREFIX",
    # --- таксономия ошибок (§6.5) ---------------------------------------------
    "ErrorCategory",
    "ExitContractError",
    "ExitContractIndeterminateError",
    "ExitContractOwnerBlockedError",
    "PositionContextError",
    "PositionContextInvalidError",
    "PositionContextStaleError",
    "HistoricalContextError",
    "HistoricalContextLookaheadError",
    "HistoricalContextInsufficientError",
    "HistoricalContextInvalidError",
    "StateDocumentError",
    "StateDocumentVersionError",
    "StateDocumentIdentityError",
    "StateDocumentInvalidError",
    "ExitResultError",
    "ExitResultInvalidError",
    "ExitResultAdapterError",
]
