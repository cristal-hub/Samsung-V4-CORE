# decision_stream/__init__.py
# SAMSUNG V4 — STAGE H.7.0. Decision Stream Reader — публичный API
# пакета (V-8=A: Reader — отдельный самостоятельный package; V-11=
# ACCEPT: имя пакета утверждено владельцем, H.6.2.1).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Reader — инфраструктура чтения и доставки результатов Decision
# Engine H.6 downstream-слоям: типизированный поток DC-1…DC-4
# (DecisionEvent / ResetNotice / SuspensionNotice / DeliveryFailureNotice),
# идемпотентность (decision_sha256; (runtime_instance_id,
# stream_epoch_after); SuspensionNotice по причине), курсоры чтения
# журнала, INLINE и JOURNAL replay, append-only журнал потребления с
# canonical SHA-256, fail-closed поведение.
#
# Границы (ТЗ H.7.0 §10): только stdlib + публичные API принятых
# пакетов (decision_engine H.6, runtime_orchestration H.5,
# strategy_runtime H.3, validators H.2); никакого I/O, сети,
# системного времени, случайности, асинхронности, потоков; никаких
# lifecycle-вызовов H.3/H.5; никаких приватных полей принятых
# компонентов; обратные импорты из decision_engine запрещены.
# Reader не является торговым компонентом: сигналы, позиции, ордера
# и торговые решения не создаются; LIVE/sandbox execution/FORCE_TRADE
# отсутствуют.

from __future__ import annotations

# Bootstrap принятых путей базы (H.2/H.3) ДО любых импортов
# validators/strategy_runtime (прецедент decision_engine/__init__.py).
import decision_engine  # noqa: F401  (bootstrap + публичный API H.6)

from decision_stream.errors import (                     # noqa: E402
    ReaderError,
    ReaderConfigError,
    ReaderInputError,
    ReaderStateError,
    ReaderEvaluationError,
)
from decision_stream.events import (                     # noqa: E402
    SOURCE_INLINE,
    SOURCE_JOURNAL,
    ALLOWED_SOURCES,
    DECISION_KIND_VALUES,
    DecisionEvent,
)
from decision_stream.notices import (                    # noqa: E402
    RESET_TRIGGER_EVENT,
    RESET_TRIGGER_API,
    ALLOWED_RESET_TRIGGERS,
    SUSPENSION_ORIGIN_DECIDE_RAISED,
    SUSPENSION_ORIGIN_STATE_FLAG,
    ALLOWED_SUSPENSION_ORIGINS,
    H5_DELIVERY_REASON_CODES,
    ResetNotice,
    SuspensionNotice,
    DeliveryFailureNotice,
)
from decision_stream.journal import (                    # noqa: E402
    RECORD_KIND_DECISION,
    RECORD_KIND_RESET,
    RECORD_KIND_SUSPENSION,
    RECORD_KIND_DELIVERY_FAILURE,
    RECORD_KIND_CADENCE_NOT_SELECTED,
    RECORD_KIND_SUSPENSION_OBSERVATION,
    RECORD_KIND_READER_EVALUATION_ERROR,
    ALLOWED_RECORD_KINDS,
    AUDIT_ONLY_RECORD_KINDS,
    ReaderJournal,
)
from decision_stream.reader import (                     # noqa: E402
    InstanceBinding,
    DecisionStreamReader,
)

__version__ = "1.0.0"

__all__ = [
    # Reader (V-8=A: отдельный самостоятельный package)
    "DecisionStreamReader",
    "InstanceBinding",
    # DC-1…DC-4 (ТЗ H.7.0 §4)
    "DecisionEvent",
    "ResetNotice",
    "SuspensionNotice",
    "DeliveryFailureNotice",
    # append-only журнал потребления (ТЗ H.7.0 §8)
    "ReaderJournal",
    # иерархия ошибок (ТЗ H.7.0 §9)
    "ReaderError",
    "ReaderConfigError",
    "ReaderInputError",
    "ReaderStateError",
    "ReaderEvaluationError",
    # закрытые наборы значений и константы контрактов
    "SOURCE_INLINE",
    "SOURCE_JOURNAL",
    "ALLOWED_SOURCES",
    "DECISION_KIND_VALUES",
    "RESET_TRIGGER_EVENT",
    "RESET_TRIGGER_API",
    "ALLOWED_RESET_TRIGGERS",
    "SUSPENSION_ORIGIN_DECIDE_RAISED",
    "SUSPENSION_ORIGIN_STATE_FLAG",
    "ALLOWED_SUSPENSION_ORIGINS",
    "H5_DELIVERY_REASON_CODES",
    "RECORD_KIND_DECISION",
    "RECORD_KIND_RESET",
    "RECORD_KIND_SUSPENSION",
    "RECORD_KIND_DELIVERY_FAILURE",
    "RECORD_KIND_CADENCE_NOT_SELECTED",
    "RECORD_KIND_SUSPENSION_OBSERVATION",
    "RECORD_KIND_READER_EVALUATION_ERROR",
    "ALLOWED_RECORD_KINDS",
    "AUDIT_ONLY_RECORD_KINDS",
]
