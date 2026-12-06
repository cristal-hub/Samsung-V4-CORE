# virtual_execution/__init__.py
# SAMSUNG V4 — STAGE H.7.5 IMPLEMENTATION V1 (GROUP A — FOUNDATION).
# Virtual Execution Engine — пакет слоя виртуального исполнения.
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# H7.5 — самостоятельный слой между Risk Gate (H.7.2.5) и Virtual
# Position Manager (H.7.3.1) в режиме FILL: принимает разрешённые к
# исполнению сигналы, создаёт виртуальные заявки, определяет
# возможность их исполнения на РОВНО следующем accepted-событии
# (окно ED-27), формирует виртуальные Fill и согласованно применяет их
# к VPM через glue-композицию. H7.5 НЕ является историческим
# бэктестером; НЕ отправляет реальные заявки брокеру; НЕ работает с
# реальными деньгами.
#
# ИМПОРТ-БЕЛЫЙ СПИСОК (ED-19 — РАТИФИЦИРОВАНО PHASE 1.7; BOUNDARIES
# §1.2, синхронизирован PHASE 1.8): validators/ (canonical/immutability,
# H.2); decision_stream/ — только ТИП ResetNotice; signal_interpretation/
# — только ТИП SignalRecord; risk_gate/ — только ТИП RiskVerdict;
# virtual_position/ — ТОЛЬКО контрактные объекты/функции (ExecutionPrice,
# MarketDataView, PositionOperationPolicy, validate_execution_price_
# causality, execution_price_sha256_of, PositionView, PortfolioView,
# PositionTransition). НЕ импортируются: runtime_orchestration/,
# virtual_position.manager (класс VirtualPositionManager), audit_ledger/,
# strategy_runtime/. Bootstrap-прецедент decision_engine — опционален и
# в v1 не используется.
#
# Компонентная декомпозиция — ED-1 (модули-прецеденты VPM/Ledger):
#   models.py      — frozen-объекты VirtualOrder/VirtualFill/ExecutionConfig
#                    + outcomes (прецедент virtual_position/model.py)
#   dictionaries.py — закрытые словари §8.2 (ED-13; N-20)
#   journal.py     — ExecutionJournal (§8; зеркало PositionJournal)
#   engine.py      — ExecutionEngine — фасад состояния исполнения
#                    (прецедент virtual_position/manager.py)
#   errors.py      — модель ошибок downstream-прецедента
#   identity.py    — каноническая идентичность (order/fill/record sha)
#   validation.py  — структурная валидация + реконструкция ED-22
#   pricing.py     — BarEvidence/WindowEventAnchors + provider policy
#                    (ED-23; ED-6/ED-7/ED-24)
#   lifecycle.py   — закрытый автомат ордера/филла (ED-3)
#   composition.py — composition root + координатор + recovery-сессия
#                    (GROUP F/G; зависимости — явная инъекция)
#
# Никаких wall-clock/случайности/сети/брокерских SDK/файловой
# персистентности в core (N-20; ТЗ §5 п.9/§11).

from __future__ import annotations

from .errors import (
    ExecutionError,
    ExecutionConfigError,
    ExecutionInputError,
    ExecutionStateError,
    ExecutionEvaluationError,
    PriceEvidenceUnavailable,
)
from .dictionaries import (
    ORDER_STATE_VALUES,
    FILL_STATE_VALUES,
    ORDER_SIDE_VALUES,
    ORDER_QUANTITY_BASIS_VALUES,
    CANCELLATION_REASONS,
    EXECUTION_RECORD_KINDS,
    EXECUTION_JOURNAL_SOURCES,
    EXECUTION_REASON_CODES,
    ELIGIBLE_PRICE_EVENT_KINDS,
    RECOVERY_STATUS_VALUES,
    FILL_OUTCOME_KINDS,
)
from .identity import (
    order_sha256_of,
    fill_sha256_of,
    record_sha256_of,
    is_hex64,
    ORDER_IDENTITY_FIELDS,
    FILL_IDENTITY_FIELDS,
)
from .models import (
    ExecutionConfig,
    VirtualOrder,
    VirtualFill,
    PositionSnapshot,
    OrderNotCreatedOutcome,
    FillOutcome,
    JointFillEvidence,
    ExecutionEngineResult,
    ExecutionEngineSnapshot,
)
from .journal import ExecutionJournal
from .pricing import (
    BarEvidence,
    WindowEventAnchors,
    NextBarOpenPriceProvider,
    build_execution_price,
    next_bar_open_price_payload,
)
from .lifecycle import (
    ORDER_TRANSITIONS,
    FILL_TRANSITIONS,
    qualification_matches,
    transition_order,
)
from .engine import (
    ExecutionEngine,
    PositionStateSource,
    PositionStateSourceUnavailable,
)
from .composition import (
    VpmPositionStateSource,
    ExecutionCompositionRoot,
    RecoverySession,
)

__version__ = "1.0.0"

# Псевдоним по ТЗ GROUP G («ExecutionEngine») — РОВНО тот же класс, что
# и blueprint-имя BOUNDARIES §3 / ROADMAP §2.2 («VirtualExecutionEngine»).
VirtualExecutionEngine = ExecutionEngine
ExecutionEngineAlias = ExecutionEngine

__all__ = [
    # версия
    "__version__",
    # иерархия ошибок (модель downstream; зеркало P-23)
    "ExecutionError", "ExecutionConfigError", "ExecutionInputError",
    "ExecutionStateError", "ExecutionEvaluationError",
    "PriceEvidenceUnavailable",
    # закрытые словари (ED-13; N-20)
    "ORDER_STATE_VALUES", "FILL_STATE_VALUES", "ORDER_SIDE_VALUES",
    "ORDER_QUANTITY_BASIS_VALUES", "CANCELLATION_REASONS",
    "EXECUTION_RECORD_KINDS", "EXECUTION_JOURNAL_SOURCES",
    "EXECUTION_REASON_CODES", "ELIGIBLE_PRICE_EVENT_KINDS",
    "RECOVERY_STATUS_VALUES", "FILL_OUTCOME_KINDS",
    # identity (§4.4; PD-19)
    "order_sha256_of", "fill_sha256_of", "record_sha256_of", "is_hex64",
    "ORDER_IDENTITY_FIELDS", "FILL_IDENTITY_FIELDS",
    # модели (ED-2/ED-9/ED-18/ED-21/ED-23)
    "ExecutionConfig", "VirtualOrder", "VirtualFill", "PositionSnapshot",
    "OrderNotCreatedOutcome", "FillOutcome", "JointFillEvidence",
    "ExecutionEngineResult", "ExecutionEngineSnapshot",
    # журнал (ED-13)
    "ExecutionJournal",
    # цена/доказательства (ED-23; ED-6/ED-7/ED-24)
    "BarEvidence", "WindowEventAnchors", "NextBarOpenPriceProvider",
    "build_execution_price", "next_bar_open_price_payload",
    # автомат (ED-3)
    "ORDER_TRANSITIONS", "FILL_TRANSITIONS", "qualification_matches",
    "transition_order",
    # фасад движка (ED-1; BOUNDARIES §3)
    "ExecutionEngine", "VirtualExecutionEngine",
    "PositionStateSource", "PositionStateSourceUnavailable",
    # composition root + координатор + recovery-сессия (GROUP F/G)
    "VpmPositionStateSource", "ExecutionCompositionRoot",
    "RecoverySession",
]
