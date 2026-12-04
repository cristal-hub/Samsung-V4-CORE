# audit_ledger/__init__.py
# SAMSUNG V4 — STAGE H.7.4 IMPLEMENTATION. Audit & Accounting Ledger —
# публичный API пакета (имя пакета audit_ledger/ — OD-12; реализация
# утверждённой архитектуры H7.4 по ТЗ владельца — группы A–I;
# PUBLIC_API_AND_DEPENDENCIES_H7_4 §1/§3).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Audit Ledger — ШЕСТОЙ функциональный слой downstream-конвейера
# (после VPM H.7.3.1, перед будущими H.7.5 Virtual Execution /
# H.7.6 персистентность): append-only DC-9 AuditRecord hash-chain
# (OD-1/OD-2/OD-5), дедуп слой-записей по (layer, record_sha256)
# (OD-4), отдельный реестр LEDGER-операций по ledger_operation_id
# (OD-15), сверка digest слой-журналов через публичный JournalDigestSource
# (OD-8/OD-9), digest-only сверка H.6 DecisionJournal (OD-10),
# checkpoint (OD-11), recover из СОБСТВЕННОГО журнала (AL-12), сводка
# v1 — РОВНО audit_summary() (OD-13=B). Ledger — пассивный наблюдатель:
# не источник решений, не торговые вычисления, не записи в другие слои
# (N-10), без брокеров/ордеров/реальных денег.
#
# Границы (PUBLIC_API §5; AL-серия): ядро импортирует ТОЛЬКО stdlib и
# принятые H2 validators (canonical_sha256, immutability, ids-паттерны);
# никаких импортов decision_engine/runtime_orchestration/H.3/H.5/
# candidate/signal_interpretation/risk_gate/decision_stream/
# virtual_position (структурный JournalDigestSource-протокол вместо
# импортов классов слоёв — §4); никаких обратных импортов из принятых
# пакетов в audit_ledger; никакого I/O, сети, системного времени,
# случайности, потоков в ядре; RunIdentity — через glue mapping (OD-6).
#
# Экспорт — дословно через __init__.py (прецедент virtual_position/
# __init__.py, risk_gate/__init__.py); никаких скрытых экспортов.

from __future__ import annotations

import os
import sys


def _bootstrap_validators_path() -> None:
    """Bootstrap принятой базы H.2 (validators) — прецедент
    decision_engine/__init__._bootstrap_base_paths: подключение корня
    Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED к sys.path только при
    необходимости; собственный путь база не меняет."""
    try:
        import validators.canonical  # noqa: F401
        import validators.immutability  # noqa: F401
        return
    except ImportError:
        pass
    current = os.path.dirname(os.path.abspath(__file__))
    for _level in range(8):
        current = os.path.dirname(current)
        for layout in (
                ("Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED",),
                ("SAMSUNG_V4_STAGE_H2_STRATEGY_PROFILES_AND_REGISTRY",),
        ):
            h2_root = os.path.join(current, *layout)
            if os.path.isdir(h2_root):
                if h2_root not in sys.path:
                    sys.path.insert(0, h2_root)
                try:
                    import validators.canonical  # noqa: F401
                    import validators.immutability  # noqa: F401
                    return
                except ImportError:  # pragma: no cover
                    continue
    raise ImportError(
        "audit_ledger: не найден принятый пакет базы H.2 "
        "(Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/validators) — "
        "ожидается корень репозитория (PUBLIC_API §2: "
        "audit_ledger → validators H.2)")


_bootstrap_validators_path()

from audit_ledger.errors import (                         # noqa: E402
    AuditError,
    AuditConfigError,
    AuditInputError,
    AuditStateError,
    AuditEvaluationError,
)
from audit_ledger.dictionaries import (                   # noqa: E402
    AUDIT_LAYERS,
    SOURCE_LAYERS,
    DIGEST_ONLY_SOURCES,
    LEDGER_RECORD_KINDS,
    AUDIT_JOURNAL_SOURCES,
    RECONCILIATION_STATUSES,
    CHAIN_VIOLATION_REASONS,
    AUDIT_INTEGRITY_VIOLATION_REASONS,
    RECOVERY_STATUSES,
    GENESIS_MARKER,
    LEDGER_OP_MARKER,
    V1_ENABLED_LAYERS,
    LAYER_RECORD_KINDS,
    ANCHOR_EXTRACTION,
    LEDGER_OP_SCOPE_FIELDS,
    LEDGER_OP_EVIDENCE_FIELDS,
    LAYER_DECISION_STREAM,
    LAYER_SIGNAL,
    LAYER_RISK,
    LAYER_POSITION,
    LAYER_EXECUTION,
    LAYER_LEDGER,
    DIGEST_ONLY_DECISION_JOURNAL,
    LEDGER_KIND_RECONCILIATION,
    LEDGER_KIND_DIGEST_MISMATCH,
    LEDGER_KIND_COMPLETENESS_VIOLATION,
    LEDGER_KIND_INTEGRITY_VIOLATION,
    LEDGER_KIND_CHAIN_CHECKPOINT,
    is_known_layer,
    is_source_layer,
    layer_record_kinds,
    op_scope_of,
    ledger_operation_id,
)
from audit_ledger.model import (                          # noqa: E402
    HEX64_PATTERN,
    is_hex64,
    project_identity,
    compute_audit_sha256,
    RUN_IDENTITY_FIELDS,
    RunIdentity,
    validate_run_identity_mapping,
    AuditOperationPolicy,
    AuditRecord,
    AUDIT_RECORD_FIELDS,
    ReconciliationReport,
    ChainVerificationReport,
    validate_layer_record,
    recompute_source_record_sha256,
    extract_anchors,
)
from audit_ledger.journal import (                        # noqa: E402
    AuditJournal,
    journal_record_identity_payload,
)
from audit_ledger.reconcile import (                      # noqa: E402
    REAL_JOURNAL_CLASS_NAMES,
    record_identity_for_digest,
    expected_layer_digest,
    infer_source_layer,
)
from audit_ledger.ledger import (                         # noqa: E402
    AuditLedger,
    EMPTY_CHAIN_POSITION,
)

__all__ = [
    # errors (PUBLIC_API §7)
    "AuditError",
    "AuditConfigError",
    "AuditInputError",
    "AuditStateError",
    "AuditEvaluationError",
    # dictionaries (DATA_CONTRACTS §8)
    "AUDIT_LAYERS",
    "SOURCE_LAYERS",
    "DIGEST_ONLY_SOURCES",
    "LEDGER_RECORD_KINDS",
    "AUDIT_JOURNAL_SOURCES",
    "RECONCILIATION_STATUSES",
    "CHAIN_VIOLATION_REASONS",
    "AUDIT_INTEGRITY_VIOLATION_REASONS",
    "RECOVERY_STATUSES",
    "GENESIS_MARKER",
    "LEDGER_OP_MARKER",
    "V1_ENABLED_LAYERS",
    "LAYER_RECORD_KINDS",
    "ANCHOR_EXTRACTION",
    "LEDGER_OP_SCOPE_FIELDS",
    "LEDGER_OP_EVIDENCE_FIELDS",
    "LAYER_DECISION_STREAM",
    "LAYER_SIGNAL",
    "LAYER_RISK",
    "LAYER_POSITION",
    "LAYER_EXECUTION",
    "LAYER_LEDGER",
    "DIGEST_ONLY_DECISION_JOURNAL",
    "LEDGER_KIND_RECONCILIATION",
    "LEDGER_KIND_DIGEST_MISMATCH",
    "LEDGER_KIND_COMPLETENESS_VIOLATION",
    "LEDGER_KIND_INTEGRITY_VIOLATION",
    "LEDGER_KIND_CHAIN_CHECKPOINT",
    "is_known_layer",
    "is_source_layer",
    "layer_record_kinds",
    "op_scope_of",
    "ledger_operation_id",
    # model (AUDIT_RECORD_MODEL §2–§5; DATA_CONTRACTS §3–§6)
    "HEX64_PATTERN",
    "is_hex64",
    "project_identity",
    "compute_audit_sha256",
    "RUN_IDENTITY_FIELDS",
    "RunIdentity",
    "validate_run_identity_mapping",
    "AuditOperationPolicy",
    "AuditRecord",
    "AUDIT_RECORD_FIELDS",
    "ReconciliationReport",
    "ChainVerificationReport",
    "validate_layer_record",
    "recompute_source_record_sha256",
    "extract_anchors",
    # journal (AL-2)
    "AuditJournal",
    "journal_record_identity_payload",
    # reconcile (HASH_CHAIN §6)
    "REAL_JOURNAL_CLASS_NAMES",
    "record_identity_for_digest",
    "expected_layer_digest",
    "infer_source_layer",
    # ledger (PUBLIC_API §3)
    "AuditLedger",
    "EMPTY_CHAIN_POSITION",
]
