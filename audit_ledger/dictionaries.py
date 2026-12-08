# audit_ledger/dictionaries.py
# SAMSUNG V4 — STAGE H.7.4 IMPLEMENTATION. Group A — ЗАКРЫТЫЕ СЛОВАРИ
# AUDIT LEDGER (DATA_CONTRACTS_H7_4 §8; AUDIT_RECORD_MODEL §5–§7;
# N-20: расширение любого словаря — ОТДЕЛЬНОЕ решение владельца).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# ПРАВИЛО ЗАКРЫТОСТИ (N-20; fail-closed прецедент H.7.2/H.7.3): все
# реестры значений ЗАКРЫТЫ. Неизвестное значение → контролируемый отказ
# (AuditInputError/AuditStateError или LEDGER-инцидент с причиной из
# словаря) — НИКОГДА не пермиссивный дефолт (AL-7/AL-14).
#
# Значения словарей H7.4 — ДОСЛОВНО значения документов PHASE 1.3
# (DATA_CONTRACTS §8); значения per-layer kind-наборов — дословные
# закрытые наборы принятых журналов [ФАКТ decision_stream/journal.py,
# signal_interpretation/journal.py, risk_gate/journal.py,
# virtual_position/dictionaries.py].
#
# Только stdlib + принятая база H.2 (validators).

from __future__ import annotations

from types import MappingProxyType
from typing import Any, Mapping, Optional

from validators.canonical import canonical_sha256
from validators.immutability import deep_freeze, jsonable_copy

# --- AUDIT_LAYERS — РОВНО набор DC-9 (DATA_CONTRACTS §8; H6_2
# --- DATA_CONTRACTS §11 [ФАКТ]) ------------------------------------------

LAYER_DECISION_STREAM = "DECISION_STREAM"
LAYER_SIGNAL = "SIGNAL"
LAYER_RISK = "RISK"
LAYER_POSITION = "POSITION"
LAYER_EXECUTION = "EXECUTION"
LAYER_LEDGER = "LEDGER"

AUDIT_LAYERS: tuple = (
    LAYER_DECISION_STREAM,
    LAYER_SIGNAL,
    LAYER_RISK,
    LAYER_POSITION,
    LAYER_EXECUTION,
    LAYER_LEDGER,
)

# Слои-ИСТОЧНИКИ (ингестируются observe(); layer=LEDGER создается ТОЛЬКО
# операциями Ledger — observe("LEDGER") запрещён, AL-TF-10; EXECUTION —
# источник H.7.5: добавлен 5-м элементом по ратифицированному EI-1
# (STAGE 1; EXECUTION_LAYER_CONTRACT §2.1); фактическая запись
# observe("EXECUTION") под v1-политикой остаётся fail-closed через
# общий disabled-layer контроль (EXECUTION отсутствует в
# V1_ENABLED_LAYERS; доступен только с политикой v2 — Stage 2).
SOURCE_LAYERS: tuple = (
    LAYER_DECISION_STREAM,
    LAYER_SIGNAL,
    LAYER_RISK,
    LAYER_POSITION,
    LAYER_EXECUTION,
)

# --- DIGEST_ONLY_SOURCES — внешние источники digest-only сверки
# --- (DATA_CONTRACTS §8; OD-10; записи НЕ ингестируются) ------------------

DIGEST_ONLY_DECISION_JOURNAL = "DECISION_JOURNAL"

DIGEST_ONLY_SOURCES: tuple = (DIGEST_ONLY_DECISION_JOURNAL,)

# --- LEDGER_RECORD_KINDS — собственные служебные записи Ledger'а
# --- (AUDIT_RECORD_MODEL §6; OD-7) ---------------------------------------

LEDGER_KIND_RECONCILIATION = "ledger_reconciliation"
LEDGER_KIND_DIGEST_MISMATCH = "ledger_digest_mismatch"
LEDGER_KIND_COMPLETENESS_VIOLATION = "ledger_completeness_violation"
LEDGER_KIND_INTEGRITY_VIOLATION = "ledger_integrity_violation"
LEDGER_KIND_CHAIN_CHECKPOINT = "ledger_chain_checkpoint"

LEDGER_RECORD_KINDS: tuple = (
    LEDGER_KIND_RECONCILIATION,
    LEDGER_KIND_DIGEST_MISMATCH,
    LEDGER_KIND_COMPLETENESS_VIOLATION,
    LEDGER_KIND_INTEGRITY_VIOLATION,
    LEDGER_KIND_CHAIN_CHECKPOINT,
)

# Инцидентные kind'ы (создаются reconcile при соответствующем статусе).
RECONCILE_INCIDENT_KINDS: tuple = (
    LEDGER_KIND_DIGEST_MISMATCH,
    LEDGER_KIND_COMPLETENESS_VIOLATION,
)

# --- AUDIT_JOURNAL_SOURCES — источник записей AuditJournal
# --- (DATA_CONTRACTS §8: РОВНО {LEDGER}) ----------------------------------

AUDIT_JOURNAL_SOURCE_LEDGER = "LEDGER"

AUDIT_JOURNAL_SOURCES: tuple = (AUDIT_JOURNAL_SOURCE_LEDGER,)

# --- RECONCILIATION_STATUSES (DATA_CONTRACTS §8; AL-3) --------------------

STATUS_RECONCILED = "RECONCILED"
STATUS_MISMATCH_DIGEST = "MISMATCH_DIGEST"
STATUS_MISMATCH_COUNT = "MISMATCH_COUNT"
STATUS_SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"

RECONCILIATION_STATUSES: tuple = (
    STATUS_RECONCILED,
    STATUS_MISMATCH_DIGEST,
    STATUS_MISMATCH_COUNT,
    STATUS_SOURCE_UNAVAILABLE,
)

# --- CHAIN_VIOLATION_REASONS (DATA_CONTRACTS §8; AL-4) --------------------

REASON_PREV_LINK_MISMATCH = "PREV_LINK_MISMATCH"
REASON_AUDIT_SHA_MISMATCH = "AUDIT_SHA_MISMATCH"
REASON_INDEX_DISCONTINUITY = "INDEX_DISCONTINUITY"
REASON_RUN_IDENTITY_MISMATCH = "RUN_IDENTITY_MISMATCH"
REASON_GENESIS_MISMATCH = "GENESIS_MISMATCH"

CHAIN_VIOLATION_REASONS: tuple = (
    REASON_PREV_LINK_MISMATCH,
    REASON_AUDIT_SHA_MISMATCH,
    REASON_INDEX_DISCONTINUITY,
    REASON_RUN_IDENTITY_MISMATCH,
    REASON_GENESIS_MISMATCH,
)

# --- AUDIT_INTEGRITY_VIOLATION_REASONS (DATA_CONTRACTS §8) ----------------

REASON_LAYER_RECORD_SHA_MISMATCH = "LAYER_RECORD_SHA_MISMATCH"
REASON_STRUCTURAL_VALIDATION_FAILED = "STRUCTURAL_VALIDATION_FAILED"
REASON_DUPLICATE_CONFLICT = "DUPLICATE_CONFLICT"
REASON_JOURNAL_DEFECT = "JOURNAL_DEFECT"
REASON_SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"

AUDIT_INTEGRITY_VIOLATION_REASONS: tuple = (
    REASON_LAYER_RECORD_SHA_MISMATCH,
    REASON_STRUCTURAL_VALIDATION_FAILED,
    REASON_DUPLICATE_CONFLICT,
    REASON_JOURNAL_DEFECT,
    REASON_SOURCE_UNAVAILABLE,
)

# --- статусы восстановления (RESET_AND_RECOVERY §3.2) ---------------------

RECOVERY_UNRECOVERED = "UNRECOVERED"
RECOVERY_RECOVERED_EMPTY = "RECOVERED_EMPTY"
RECOVERY_RECOVERED = "RECOVERED"

RECOVERY_STATUSES: tuple = (
    RECOVERY_UNRECOVERED,
    RECOVERY_RECOVERED_EMPTY,
    RECOVERY_RECOVERED,
)

# --- константы-маркеры (HASH_CHAIN §2; AUDIT_RECORD_MODEL §6.1) -----------

GENESIS_MARKER = "AUDIT_CHAIN_GENESIS"
LEDGER_OP_MARKER = "AUDIT_LEDGER_OPERATION"

# --- v1-конфигурация (DATA_CONTRACTS §7: enabled_layers РОВНО;
# --- verify_layer_record_sha256=False ЗАПРЕЩЁН в v1) ----------------------

V1_ENABLED_LAYERS: tuple = (
    LAYER_DECISION_STREAM,
    LAYER_SIGNAL,
    LAYER_RISK,
    LAYER_POSITION,
    LAYER_LEDGER,
)

# --- v2-конфигурация (STAGE 2, EI-2/EI-10; метка v2 — OI-4) ---------------
# РОВНО явное определение кортежем реальных констант в каноническом
# порядке AUDIT_LAYERS с включённым EXECUTION (CORRECTION A1:
# определение НЕ является конкатенацией V1_ENABLED_LAYERS +
# (LAYER_EXECUTION,), которая давала бы порядок (…, POSITION, LEDGER,
# EXECUTION) — LEDGER раньше EXECUTION — и не соответствовала бы
# AUDIT_LAYERS). V1_ENABLED_LAYERS, AUDIT_LAYERS, SOURCE_LAYERS и все
# прочие словари/профили/композиции/якоря Stage 1 НЕ изменяются; новый
# алгоритм нормализации НЕ вводится (существующая нормализация
# enabled_layers model.py приводит вход к каноническому порядку
# автоматически). Константа НЕ добавляется в __all__ (ратифицировано:
# «новых имён экспорта не требуется» — EXECUTION_LAYER_CONTRACT §2.5;
# доступ через audit_ledger.dictionaries). Включение EXECUTION в
# эксплуатацию Stage 2 НЕ выполняет: v2-политика допускает слой
# EXECUTION ТОЛЬКО на новой chain (OD-14; genesis-привязка метки),
# под v1-семантикой EXECUTION по-прежнему fail-closed.

V2_ENABLED_LAYERS: tuple = (
    LAYER_DECISION_STREAM,
    LAYER_SIGNAL,
    LAYER_RISK,
    LAYER_POSITION,
    LAYER_EXECUTION,
    LAYER_LEDGER,
)

# --- закрытые per-layer kind-наборы принятых журналов ([ФАКТ] журналов;
# --- AUDIT_RECORD_MODEL §2: verbatim kind слоя) ---------------------------

DECISION_STREAM_RECORD_KINDS: tuple = (
    "decision",
    "reset",
    "suspension",
    "delivery_failure",
    "cadence_not_selected",
    "suspension_observation",
    "reader_evaluation_error",
)

SIGNAL_RECORD_KINDS: tuple = (
    "signal",
    "reset",
    "reset_repeat",
    "interpreter_evaluation_error",
)

RISK_RECORD_KINDS: tuple = (
    "verdict",
    "risk_gate_integrity_violation",
    "reset",
    "reset_repeat",
    "risk_gate_evaluation_error",
)

POSITION_RECORD_KINDS: tuple = (
    "transition",
    "advance_confirmation",
    "position_data_violation",
    "position_evaluation_error",
    "position_reset_observation",
    "protocol_violation",
    "position_recovery_completed",
)

# EXECUTION (H.7.5; STAGE 1 EI-3): РОВНО 11 kind из закрытого словаря
# EXECUTION_RECORD_KINDS (virtual_execution/dictionaries.py) ДОСЛОВНО —
# без переименований и без дополнительных значений (N-20). Прямой импорт
# virtual_execution в ядро H7.4 ЗАПРЕЩЁН (ED-19 — импорт-изоляция
# обоюдная), поэтому набор фиксируется литералом; побитовому равенству
# с EXECUTION_RECORD_KINDS посвящён отдельный тест Stage 1
# (test_group_j_execution_schema.py::test_J2).
LAYER_RECORD_KINDS: Mapping[str, tuple] = MappingProxyType({
    LAYER_DECISION_STREAM: DECISION_STREAM_RECORD_KINDS,
    LAYER_SIGNAL: SIGNAL_RECORD_KINDS,
    LAYER_RISK: RISK_RECORD_KINDS,
    LAYER_POSITION: POSITION_RECORD_KINDS,
    LAYER_EXECUTION: (
        "order_created",
        "fill_created",
        "fill_applied",
        "order_cancelled",
        "reset_cancelled",
        "recovery_ack",
        "order_not_created",
        "fill_voided",
        "execution_blocked",
        "execution_protocol_violation",
        "execution_evaluation_error",
    ),
    LAYER_LEDGER: LEDGER_RECORD_KINDS,
})

# --- закрытая per-kind таблица извлечения якорей
# --- (AUDIT_RECORD_MODEL §5) ----------------------------------------------
# Значения: payload-ключ для извлечения или None (якорь не извлекается —
# честный None без подмены; поле отсутствует → None — .get()).

_ANCHOR_EVENT_EPOCH: Mapping[str, Optional[str]] = MappingProxyType({
    "decision_sha256": "decision_sha256",
    "event_id": "event_id",
    "stream_epoch": "stream_epoch",
})
_ANCHOR_RESET_EPOCH: Mapping[str, Optional[str]] = MappingProxyType({
    "decision_sha256": None,
    "event_id": "event_id",
    "stream_epoch": "stream_epoch_after",
})
_ANCHOR_EVENT_ONLY: Mapping[str, Optional[str]] = MappingProxyType({
    "decision_sha256": None,
    "event_id": "event_id",
    "stream_epoch": "stream_epoch",
})
_ANCHOR_ADVANCE: Mapping[str, Optional[str]] = MappingProxyType({
    "decision_sha256": None,
    "event_id": None,
    "stream_epoch": "stream_epoch",
})
_ANCHOR_NONE: Mapping[str, Optional[str]] = MappingProxyType({
    "decision_sha256": None,
    "event_id": None,
    "stream_epoch": None,
})

ANCHOR_EXTRACTION: Mapping[tuple, Mapping[str, Optional[str]]] = \
    MappingProxyType({
        # DECISION_STREAM (ReaderJournal; §5)
        (LAYER_DECISION_STREAM, "decision"): _ANCHOR_EVENT_EPOCH,
        (LAYER_DECISION_STREAM, "reset"): _ANCHOR_RESET_EPOCH,
        (LAYER_DECISION_STREAM, "suspension"): _ANCHOR_EVENT_ONLY,
        (LAYER_DECISION_STREAM, "delivery_failure"): _ANCHOR_EVENT_ONLY,
        (LAYER_DECISION_STREAM,
         "cadence_not_selected"): _ANCHOR_EVENT_ONLY,
        (LAYER_DECISION_STREAM,
         "suspension_observation"): _ANCHOR_NONE,
        (LAYER_DECISION_STREAM,
         "reader_evaluation_error"): _ANCHOR_NONE,
        # SIGNAL (H.7.1; §5)
        (LAYER_SIGNAL, "signal"): _ANCHOR_EVENT_EPOCH,
        (LAYER_SIGNAL, "reset"): _ANCHOR_RESET_EPOCH,
        (LAYER_SIGNAL, "reset_repeat"): _ANCHOR_RESET_EPOCH,
        (LAYER_SIGNAL,
         "interpreter_evaluation_error"): _ANCHOR_NONE,
        # RISK (H.7.2.5; §5)
        (LAYER_RISK, "verdict"): _ANCHOR_EVENT_EPOCH,
        (LAYER_RISK, "reset"): _ANCHOR_RESET_EPOCH,
        (LAYER_RISK, "reset_repeat"): _ANCHOR_RESET_EPOCH,
        (LAYER_RISK,
         "risk_gate_integrity_violation"): _ANCHOR_NONE,
        (LAYER_RISK,
         "risk_gate_evaluation_error"): _ANCHOR_NONE,
        # POSITION (H.7.3.1; §5)
        (LAYER_POSITION, "transition"): _ANCHOR_EVENT_EPOCH,
        (LAYER_POSITION, "advance_confirmation"): _ANCHOR_ADVANCE,
        (LAYER_POSITION,
         "position_reset_observation"): _ANCHOR_RESET_EPOCH,
        (LAYER_POSITION, "protocol_violation"): _ANCHOR_EVENT_ONLY,
        (LAYER_POSITION,
         "position_data_violation"): _ANCHOR_EVENT_ONLY,
        (LAYER_POSITION,
         "position_evaluation_error"): _ANCHOR_EVENT_ONLY,
        (LAYER_POSITION,
         "position_recovery_completed"): _ANCHOR_EVENT_ONLY,
        # LEDGER (§5: якорей в payload нет; subject-instance — в поле
        # runtime_instance_id)
        (LAYER_LEDGER, LEDGER_KIND_RECONCILIATION): _ANCHOR_NONE,
        (LAYER_LEDGER, LEDGER_KIND_DIGEST_MISMATCH): _ANCHOR_NONE,
        (LAYER_LEDGER,
         LEDGER_KIND_COMPLETENESS_VIOLATION): _ANCHOR_NONE,
        (LAYER_LEDGER, LEDGER_KIND_INTEGRITY_VIOLATION): _ANCHOR_NONE,
        (LAYER_LEDGER, LEDGER_KIND_CHAIN_CHECKPOINT): _ANCHOR_NONE,
        # EXECUTION (H.7.5; STAGE 1 EI-7; EXECUTION_RECORD_MAPPING §1;
        # IMPLEMENTATION_SPECIFICATION §4.2): только payload-ключи
        # ВЕРХНЕГО уровня (ограничение extract_anchors); nested-path
        # extraction НЕ вводится (EI-8 = B, отложено). Для 10 kind якоря
        # на верхнем уровне отсутствуют → честный None (инвариант
        # None ≠ 0; вложенные носители сохраняются verbatim ВНУТРИ
        # payload chain). Для order_not_created decision_sha256 — на
        # верхнем уровне в ОБОИХ вариантах (стандарт/risk-фаза);
        # event_id/stream_epoch — только в risk-варианте; отсутствие
        # ключа в конкретном варианте → None (.get(), без подмены).
        (LAYER_EXECUTION, "order_created"): _ANCHOR_NONE,
        (LAYER_EXECUTION, "fill_created"): _ANCHOR_NONE,
        (LAYER_EXECUTION, "fill_applied"): _ANCHOR_NONE,
        (LAYER_EXECUTION, "order_cancelled"): _ANCHOR_NONE,
        (LAYER_EXECUTION, "reset_cancelled"): _ANCHOR_NONE,
        (LAYER_EXECUTION, "recovery_ack"): _ANCHOR_NONE,
        (LAYER_EXECUTION,
         "order_not_created"): _ANCHOR_EVENT_EPOCH,
        (LAYER_EXECUTION, "fill_voided"): _ANCHOR_NONE,
        (LAYER_EXECUTION, "execution_blocked"): _ANCHOR_NONE,
        (LAYER_EXECUTION,
         "execution_protocol_violation"): _ANCHOR_NONE,
        (LAYER_EXECUTION,
         "execution_evaluation_error"): _ANCHOR_NONE,
    })

# --- закрытые per-layer структурные профили записи слоя
# --- (AUDIT_RECORD_MODEL §4 п.1; формы [ФАКТ] append() принятых
# --- журналов) ------------------------------------------------------------
# six-field family (DECISION_STREAM/POSITION/EXECUTION — Reader/
# Position/Execution journal формы: record_index, kind, source,
# runtime_instance_id, event_time, payload, record_sha256,
# processing_timestamp); four-field family (SIGNAL/RISK — Interpreter/
# Risk journal формы: БЕЗ source/event_time).
# LAYER_EXECUTION — STAGE 1 EI-4: состав записи ExecutionJournal ==
# SIX_FIELD_REQUIRED_FIELDS доказан (IDENTITY_AND_DIGEST_COMPATIBILITY
# §2, §3.вопрос1).

STRUCTURAL_PROFILE_SIX_FIELD = "SIX_FIELD"
STRUCTURAL_PROFILE_FOUR_FIELD = "FOUR_FIELD"

LAYER_STRUCTURAL_PROFILE: Mapping[str, str] = MappingProxyType({
    LAYER_DECISION_STREAM: STRUCTURAL_PROFILE_SIX_FIELD,
    LAYER_SIGNAL: STRUCTURAL_PROFILE_FOUR_FIELD,
    LAYER_RISK: STRUCTURAL_PROFILE_FOUR_FIELD,
    LAYER_POSITION: STRUCTURAL_PROFILE_SIX_FIELD,
    LAYER_EXECUTION: STRUCTURAL_PROFILE_SIX_FIELD,
})

# --- закрытые контрактные композиции record_sha256 ИСТОЧНИКОВ
# --- (AUDIT_RECORD_MODEL §4 п.2; [ФАКТ] record_identity_payload /
# --- append-составы журналов) ---------------------------------------------
# six-field source: canonical_sha256({record_index, kind, source,
# runtime_instance_id, event_time, payload}) — payload VERBATIM;
# four-field source: canonical_sha256({record_index, kind,
# runtime_instance_id, payload}).
# LAYER_EXECUTION — STAGE 1 EI-5: композиция EJ дословно совпадает с
# SOURCE_SIX_FIELD (RECORD_IDENTITY_FIELDS virtual_execution/identity.py
# == состав six-field; IDENTITY_AND_DIGEST_COMPATIBILITY §2).

SOURCE_COMPOSITION_SIX_FIELD = "SOURCE_SIX_FIELD"
SOURCE_COMPOSITION_FOUR_FIELD = "SOURCE_FOUR_FIELD"

LAYER_SOURCE_COMPOSITION: Mapping[str, str] = MappingProxyType({
    LAYER_DECISION_STREAM: SOURCE_COMPOSITION_SIX_FIELD,
    LAYER_SIGNAL: SOURCE_COMPOSITION_FOUR_FIELD,
    LAYER_RISK: SOURCE_COMPOSITION_FOUR_FIELD,
    LAYER_POSITION: SOURCE_COMPOSITION_SIX_FIELD,
    LAYER_EXECUTION: SOURCE_COMPOSITION_SIX_FIELD,
})

# --- закрытые контрактные композиции digest() источников для reconcile
# --- (HASH_CHAIN §6.1; [ФАКТ] record_identity_payload журналов) -----------
# full-minus-label: ПОЛНАЯ запись минус ключ processing_timestamp
# (record_sha256 ВХОДИТ, event_time ВХОДИТ) — Reader/Signal/Risk;
# position six-field: ЯВНАЯ 6-полевая форма БЕЗ record_sha256
# (event_time ВХОДИТ, payload VERBATIM) — Position.
# LAYER_EXECUTION — STAGE 1 EI-6: digest EJ дословно совпадает с
# DIGEST_POSITION_SIX_FIELD (record_identity_payload
# virtual_execution/journal.py:144-148 == форма без record_sha256 и
# processing_timestamp; IDENTITY_AND_DIGEST_COMPATIBILITY §2).

DIGEST_COMPOSITION_FULL_MINUS_LABEL = "DIGEST_FULL_MINUS_LABEL"
DIGEST_COMPOSITION_POSITION_SIX_FIELD = "DIGEST_POSITION_SIX_FIELD"

LAYER_DIGEST_COMPOSITION: Mapping[str, str] = MappingProxyType({
    LAYER_DECISION_STREAM: DIGEST_COMPOSITION_FULL_MINUS_LABEL,
    LAYER_SIGNAL: DIGEST_COMPOSITION_FULL_MINUS_LABEL,
    LAYER_RISK: DIGEST_COMPOSITION_FULL_MINUS_LABEL,
    LAYER_POSITION: DIGEST_COMPOSITION_POSITION_SIX_FIELD,
    LAYER_EXECUTION: DIGEST_COMPOSITION_POSITION_SIX_FIELD,
})

# --- закрытые per-kind op_scope формы LEDGER-операций
# --- (AUDIT_RECORD_MODEL §6.1–§6.2; OD-15) ---------------------------------
# scope-ключи (содержимое результата операции) и evidence-ключи (вне
# identity операции) для каждого LEDGER_RECORD_KINDS.

RECONCILE_SCOPE_FIELDS: tuple = (
    "layer",
    "source_id",
    "runtime_instance_id",
    "status",
    "expected_digest",
    "actual_digest",
    "observed_count",
    "source_count",
)
RECONCILE_EVIDENCE_FIELDS: tuple = ("checked_at_audit_index",)

INTEGRITY_SCOPE_FIELDS: tuple = (
    "reason_code",
    "subject_layer",
    "subject_record_sha256",
    "recomputed_record_sha256",
    "runtime_instance_id",
)
INTEGRITY_EVIDENCE_FIELDS: tuple = ("detected_at_audit_index",)

CHECKPOINT_SCOPE_FIELDS: tuple = ("audit_index", "audit_digest")
CHECKPOINT_EVIDENCE_FIELDS: tuple = ()

LEDGER_OP_SCOPE_FIELDS: Mapping[str, tuple] = MappingProxyType({
    LEDGER_KIND_RECONCILIATION: RECONCILE_SCOPE_FIELDS,
    LEDGER_KIND_DIGEST_MISMATCH: RECONCILE_SCOPE_FIELDS,
    LEDGER_KIND_COMPLETENESS_VIOLATION: RECONCILE_SCOPE_FIELDS,
    LEDGER_KIND_INTEGRITY_VIOLATION: INTEGRITY_SCOPE_FIELDS,
    LEDGER_KIND_CHAIN_CHECKPOINT: CHECKPOINT_SCOPE_FIELDS,
})

LEDGER_OP_EVIDENCE_FIELDS: Mapping[str, tuple] = MappingProxyType({
    LEDGER_KIND_RECONCILIATION: RECONCILE_EVIDENCE_FIELDS,
    LEDGER_KIND_DIGEST_MISMATCH: RECONCILE_EVIDENCE_FIELDS,
    LEDGER_KIND_COMPLETENESS_VIOLATION: RECONCILE_EVIDENCE_FIELDS,
    LEDGER_KIND_INTEGRITY_VIOLATION: INTEGRITY_EVIDENCE_FIELDS,
    LEDGER_KIND_CHAIN_CHECKPOINT: CHECKPOINT_EVIDENCE_FIELDS,
})

# --- служебные словарные операции (закрытость; N-20) ----------------------


def is_known_layer(layer: Any) -> bool:
    return isinstance(layer, str) and layer in AUDIT_LAYERS


def is_source_layer(layer: Any) -> bool:
    return isinstance(layer, str) and layer in SOURCE_LAYERS


def layer_record_kinds(layer: str) -> tuple:
    return LAYER_RECORD_KINDS[layer]


def op_scope_of(kind: str, payload: Mapping) -> Mapping:
    """Закрытое per-kind op_scope-подмножество payload LEDGER-записи
    (AUDIT_RECORD_MODEL §6.2). Неизвестный kind — KeyError (словарь
    закрыт; вызывающий контур валидирует kind заранее)."""
    fields = LEDGER_OP_SCOPE_FIELDS[kind]
    return {name: payload.get(name) for name in fields}


def ledger_operation_id(kind: str, op_scope: Mapping) -> str:
    """ledger_operation_id = canonical_sha256({LEDGER_OP_MARKER,
    op_kind, op_scope}) (AUDIT_RECORD_MODEL §6.1; OD-15).

    Детерминированная функция вида операции и закрытой per-kind
    устойчивой идентичности результата; jsonable_copy нормализует
    вход (deep-frozen контейнеры → чистые JSON-структуры) — прецедент
    record_identity_payload принятых журналов."""
    return canonical_sha256(jsonable_copy({
        "ledger_operation": LEDGER_OP_MARKER,
        "op_kind": kind,
        "op_scope": dict(op_scope),
    }))


__all__ = [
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
    "LAYER_STRUCTURAL_PROFILE",
    "LAYER_SOURCE_COMPOSITION",
    "LAYER_DIGEST_COMPOSITION",
    "LEDGER_OP_SCOPE_FIELDS",
    "LEDGER_OP_EVIDENCE_FIELDS",
    "STRUCTURAL_PROFILE_SIX_FIELD",
    "STRUCTURAL_PROFILE_FOUR_FIELD",
    "SOURCE_COMPOSITION_SIX_FIELD",
    "SOURCE_COMPOSITION_FOUR_FIELD",
    "DIGEST_COMPOSITION_FULL_MINUS_LABEL",
    "DIGEST_COMPOSITION_POSITION_SIX_FIELD",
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
    "AUDIT_JOURNAL_SOURCE_LEDGER",
    "STATUS_RECONCILED",
    "STATUS_MISMATCH_DIGEST",
    "STATUS_MISMATCH_COUNT",
    "STATUS_SOURCE_UNAVAILABLE",
    "REASON_PREV_LINK_MISMATCH",
    "REASON_AUDIT_SHA_MISMATCH",
    "REASON_INDEX_DISCONTINUITY",
    "REASON_RUN_IDENTITY_MISMATCH",
    "REASON_GENESIS_MISMATCH",
    "REASON_LAYER_RECORD_SHA_MISMATCH",
    "REASON_STRUCTURAL_VALIDATION_FAILED",
    "REASON_DUPLICATE_CONFLICT",
    "REASON_JOURNAL_DEFECT",
    "REASON_SOURCE_UNAVAILABLE",
    "RECOVERY_UNRECOVERED",
    "RECOVERY_RECOVERED_EMPTY",
    "RECOVERY_RECOVERED",
    "is_known_layer",
    "is_source_layer",
    "layer_record_kinds",
    "op_scope_of",
    "ledger_operation_id",
]
