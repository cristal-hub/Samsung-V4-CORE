# signal_interpretation/journal.py
# SAMSUNG V4 — STAGE H.7.1. Signal Interpreter. Append-only журнал
# сигналов (ТЗ H.7.1 §10; прецеденты — execution_trace H.3 [ФАКТ],
# DecisionJournal H.6 [ФАКТ decision_journal.py], ReaderJournal
# H.7.0 [ФАКТ decision_stream/journal.py]).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Обязательные свойства (ТЗ H.7.1 §10):
#   * только добавление записей (append-only);
#   * deep-freeze записей (прецедент H.2 validators/immutability.py);
#   * детерминированный порядок (порядок обработки потока = порядок
#     поступления DC-1/DC-2 от Reader'а H.7.0);
#   * canonical SHA-256 каждой записи (record_sha256) и digest всего
#     журнала и по экземпляру (validators.canonical.canonical_sha256
#     [ФАКТ]);
#   * all_records(); journal_for(runtime_instance_id); count();
#     count_for(runtime_instance_id); digest(); digest_for(
#     runtime_instance_id);
#   * RESET не удаляет историю (append-only);
#   * повторная обработка не создаёт дубликаты записей (дедуп на
#     уровне Interpreter'а: журнал фиксирует только фактические
#     выдачи SignalRecord и управляющие факты).
#
# Записи журнала: SignalRecord (kind="signal") и, для воспроизводимости
# RESET, отдельные управляющие audit-записи (kind="reset"/
# "reset_repeat"). Управляющие записи НЕ являются SignalRecord, не
# передаются в качестве сигналов и НЕ смешиваются с закрытым словарём
# signal_kind (ТЗ H.7.1 §10); audit-диагностика дефекта сборки одного
# элемента — kind="interpreter_evaluation_error" (прецедент
# DECISION_ERROR/P-24 H.6).
#
# Политика времени V-9=B (решение владельца, H.6.2.1):
#   * processing_timestamp — отдельное НЕ-identity поле на границе
#     потребления: хранится в записи журнала, НЕ участвует в
#     record_sha256 и в digest'ах; Interpreter никогда не вычисляет его
#     сам (системные часы запрещены) — значение передаётся владельцем
#     или остаётся None;
#   * event_time в DC-1/DC-5 отсутствует — Interpreter не получает
#     event_time и не синтезирует его (нет поля — нет подмены).
#
# Только stdlib; никаких I/O, сети, системного времени, случайности.

from __future__ import annotations

from typing import Any, List, Mapping, Optional, Tuple

from validators.canonical import canonical_sha256
from validators.immutability import deep_freeze, jsonable_copy

from .errors import InterpreterInputError

# Закрытый набор kind записей журнала сигналов (прецедент закрытых
# словарей H.6; НЕ смешивается со словарём signal_kind — ТЗ H.7.1 §10).
RECORD_KIND_SIGNAL = "signal"
RECORD_KIND_RESET = "reset"
RECORD_KIND_RESET_REPEAT = "reset_repeat"
# audit-only запись (в типизированный поток сигналов не выдаётся):
RECORD_KIND_INTERPRETER_EVALUATION_ERROR = "interpreter_evaluation_error"

ALLOWED_RECORD_KINDS: tuple = (
    RECORD_KIND_SIGNAL,
    RECORD_KIND_RESET,
    RECORD_KIND_RESET_REPEAT,
    RECORD_KIND_INTERPRETER_EVALUATION_ERROR,
)

AUDIT_ONLY_RECORD_KINDS: frozenset = frozenset({
    RECORD_KIND_RESET,
    RECORD_KIND_RESET_REPEAT,
    RECORD_KIND_INTERPRETER_EVALUATION_ERROR,
})


def record_identity_payload(record: Mapping[str, Any]) -> \
        Mapping[str, Any]:
    """Identity-часть записи БЕЗ processing_timestamp (V-9=B:
    processing timestamp — не-identity поле и в хеши записей
    Interpreter'а не входит)."""
    payload = jsonable_copy(record)
    payload.pop("processing_timestamp", None)
    return payload


class SignalJournal:
    """Append-only журнал сигналов (ТЗ H.7.1 §10).

    Записи deep-frozen; ранее записанные записи никогда не изменяются;
    RESET не очищает журнал; публичное чтение all_records()/
    journal_for(runtime_instance_id); digest()/digest_for() —
    canonical_sha256 identity-частей записей (без
    processing_timestamp — V-9=B; воспроизводимость — прецедент
    K-07/L-04 H.6).
    """

    def __init__(self) -> None:
        self._records: List[Mapping[str, Any]] = []

    # --- запись ------------------------------------------------------------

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
            raise InterpreterInputError(
                f"kind {kind!r} вне закрытого набора записей журнала "
                f"сигналов {list(ALLOWED_RECORD_KINDS)}")
        if processing_timestamp is not None:
            if not isinstance(processing_timestamp, str) or \
                    not processing_timestamp:
                raise InterpreterInputError(
                    "processing_timestamp: ожидается непустая строка "
                    "(метка владельца по политике V-9=B) или None; "
                    "Interpreter не обращается к системным часам")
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
