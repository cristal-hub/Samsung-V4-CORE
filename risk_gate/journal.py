# risk_gate/journal.py
# SAMSUNG V4 — STAGE H.7.2.5. Risk Gate — append-only журнал проверок
# RiskJournal (DATA_CONTRACTS_H7_2.md §6; FAIL_CLOSED_AND_STATE_MODEL.md
# §6; прецедент SignalJournal H.7.1 [ФАКТ signal_interpretation/
# journal.py], execution_trace H.3, DecisionJournal H.6, ReaderJournal
# H.7.0).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Обязательные свойства (DATA_CONTRACTS §6.3; ТЗ H.7.2 §10):
#   * только добавление записей (append-only); ранее записанные записи
#     никогда не изменяются и не удаляются (в т.ч. при RESET — S-11);
#   * deep-freeze записей (прецедент H.2 validators/immutability.py);
#   * детерминированный порядок (порядок обработки потока = порядок
#     поступления DC-5/DC-2);
#   * canonical SHA-256 каждой записи (record_sha256) и digest всего
#     журнала и по экземпляру (validators.canonical.canonical_sha256
#     [ФАКТ H.2]);
#   * all_records(); journal_for(runtime_instance_id); count();
#     count_for(runtime_instance_id); digest(); digest_for(
#     runtime_instance_id) — API зеркала SignalJournal [ФАКТ];
#   * RESET не удаляет историю (append-only);
#   * дедуп на уровне RiskGate: журнал фиксирует только фактические
#     выдачи вердиктов и управляющие факты; повторная обработка не
#     создаёт дубликатов (прецедент H.7.1 [ФАКТ]).
#
# Закрытые kind записей (DATA_CONTRACTS §6.2 — ровно пять):
#   verdict                              — фактическая выдача ФИНАЛЬНОГО
#                                          вердикта (PERMITTED/BLOCKED/
#                                          INDETERMINATE; единственный
#                                          не-audit-only kind);
#   risk_gate_integrity_violation        — диагностическая запись
#                                          ERROR-исхода класса B
#                                          (audit-only);
#   reset                                — применение RESET экземпляру;
#   reset_repeat                         — идемпотентный повтор RESET
#                                          (audit-only);
#   risk_gate_evaluation_error           — диагностика дефекта оценки
#                                          одного элемента (audit-only).
#
# AUDIT_ONLY_RECORD_KINDS = {risk_gate_integrity_violation, reset,
# reset_repeat, risk_gate_evaluation_error}: управляющие и
# диагностические записи НЕ являются финальными вердиктами, не
# передаются downstream как разрешение и не смешиваются со словарём
# verdict_status/signal_kind (прецедент разделения словарей H.6 [ФАКТ]).
#
# Политика времени V-9=B (решение владельца, H.6.2.1):
# processing_timestamp — отдельное НЕ-identity поле на границе
# потребления: хранится в записи журнала, НЕ участвует в record_sha256
# и в digest'ах; Risk Gate никогда не вычисляет его сам (системные
# часы запрещены) — значение передаётся владельцем или остаётся None.
#
# Только stdlib; никаких I/O, сети, системного времени, случайности.

from __future__ import annotations

from typing import Any, List, Mapping, Optional, Tuple

from validators.canonical import canonical_sha256
from validators.immutability import deep_freeze, jsonable_copy

from .errors import RiskGateInputError

# --- закрытый набор kind записей журнала Risk Gate (прецедент
# --- закрытых словарей H.6; НЕ смешивается со словарём
# --- verdict_status/signal_kind) --------------------------------------

RECORD_KIND_VERDICT = "verdict"
RECORD_KIND_RISK_GATE_INTEGRITY_VIOLATION = "risk_gate_integrity_violation"
RECORD_KIND_RESET = "reset"
RECORD_KIND_RESET_REPEAT = "reset_repeat"
RECORD_KIND_RISK_GATE_EVALUATION_ERROR = "risk_gate_evaluation_error"

ALLOWED_RECORD_KINDS: tuple = (
    RECORD_KIND_VERDICT,
    RECORD_KIND_RISK_GATE_INTEGRITY_VIOLATION,
    RECORD_KIND_RESET,
    RECORD_KIND_RESET_REPEAT,
    RECORD_KIND_RISK_GATE_EVALUATION_ERROR,
)

AUDIT_ONLY_RECORD_KINDS: frozenset = frozenset({
    RECORD_KIND_RISK_GATE_INTEGRITY_VIOLATION,
    RECORD_KIND_RESET,
    RECORD_KIND_RESET_REPEAT,
    RECORD_KIND_RISK_GATE_EVALUATION_ERROR,
})


def record_identity_payload(record: Mapping[str, Any]) -> \
        Mapping[str, Any]:
    """Identity-часть записи БЕЗ processing_timestamp (V-9=B:
    processing timestamp — не-identity поле и в хеши записей Risk Gate
    не входит; прецедент record_identity_payload SignalJournal
    [ФАКТ])."""
    payload = jsonable_copy(record)
    payload.pop("processing_timestamp", None)
    return payload


class RiskJournal:
    """Append-only журнал проверок Risk Gate (DATA_CONTRACTS §6).

    Записи deep-frozen; ранее записанные записи никогда не изменяются;
    RESET не очищает журнал; публичное чтение all_records()/
    journal_for(runtime_instance_id); digest()/digest_for() —
    canonical_sha256 identity-частей записей (без
    processing_timestamp — V-9=B; прецедент K-07/L-04 H.6).

    append() — внутренняя операция RiskGate (единственный писатель —
    DATA_CONTRACTS §6 «Источник: RiskGate (единственный писатель)»);
    внешний код потребляет журнал ТОЛЬКО через методы чтения и
    digest-apis (DOWNSTREAM_INTEGRATION_H7_3.md §2.2: приватные поля
    journal._records не используются)."""

    def __init__(self) -> None:
        self._records: List[Mapping[str, Any]] = []

    # --- запись (внутренняя операция RiskGate) ---------------------------

    def append(self, *, kind: str,
               runtime_instance_id: Optional[str],
               payload: Mapping[str, Any],
               processing_timestamp: Optional[str] = None) -> \
            Mapping[str, Any]:
        """Добавление одной deep-frozen записи (append-only).

        record_sha256 — canonical_sha256 identity-части записи
        (record_index/kind/runtime_instance_id/payload) БЕЗ
        processing_timestamp (V-9=B)."""
        if kind not in ALLOWED_RECORD_KINDS:
            raise RiskGateInputError(
                f"kind {kind!r} вне закрытого набора записей журнала "
                f"Risk Gate {list(ALLOWED_RECORD_KINDS)}")
        if processing_timestamp is not None:
            if not isinstance(processing_timestamp, str) or \
                    not processing_timestamp:
                raise RiskGateInputError(
                    "processing_timestamp: ожидается непустая строка "
                    "(метка владельца по политике V-9=B) или None; "
                    "Risk Gate не обращается к системным часам")
        base = {
            "record_index": len(self._records),
            "kind": kind,
            "runtime_instance_id": runtime_instance_id,
            "payload": deep_freeze(jsonable_copy(payload)),
        }
        record_sha256 = canonical_sha256(jsonable_copy(base))
        record = dict(base)
        record["record_sha256"] = record_sha256
        record["processing_timestamp"] = processing_timestamp
        frozen = deep_freeze(jsonable_copy(record))
        self._records.append(frozen)
        return frozen

    # --- чтение ------------------------------------------------------------

    def all_records(self) -> Tuple[Mapping[str, Any], ...]:
        return tuple(self._records)

    def journal_for(self, runtime_instance_id: str) -> \
            Tuple[Mapping[str, Any], ...]:
        """Все записи экземпляра (append-only, порядок записи)."""
        return tuple(record for record in self._records
                     if record.get("runtime_instance_id")
                     == runtime_instance_id)

    def count(self) -> int:
        return len(self._records)

    def count_for(self, runtime_instance_id: str) -> int:
        return len(self.journal_for(runtime_instance_id))

    def digest(self) -> str:
        """Канонический digest всего журнала (canonical_sha256
        identity-частей записей; processing_timestamp исключён —
        V-9=B)."""
        return canonical_sha256([
            record_identity_payload(record)
            for record in self._records
        ])

    def digest_for(self, runtime_instance_id: str) -> str:
        return canonical_sha256([
            record_identity_payload(record)
            for record in self._records
            if record.get("runtime_instance_id")
            == runtime_instance_id
        ])
