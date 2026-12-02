# decision_stream/journal.py
# SAMSUNG V4 — STAGE H.7.0. Decision Stream Reader. Append-only журнал
# потребления (ТЗ H.7.0 §8; прецеденты — execution_trace H.3 [ФАКТ],
# DecisionJournal H.6 [ФАКТ decision_journal.py]).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Обязательные свойства (ТЗ H.7.0 §8):
#   * неизменяемые записи (deep-frozen, прецедент H.2 validators);
#   * детерминированный порядок (порядок обработки потока = порядок
#     доставки H.5 (T-1) / порядок записей журнала H.6);
#   * canonical SHA-256 каждой записи (record_sha256) и digest всего
#     журнала и по экземпляру (validators.canonical.canonical_sha256
#     [ФАКТ]);
#   * отсутствие удаления истории при RESET (append-only);
#   * воспроизводимость replay (повторный прогон — побитово тот же
#     журнал и digest);
#   * отсутствие повторных записей при повторном чтении (дедуп на
#     уровне Reader'а; журнал только фиксирует фактические выдачи);
#   * события cadence_not_selected сохраняются как audit-only факт и
#     НЕ передаются как DecisionEvent (ТЗ H.7.0 §4/§8; DC-4).
#
# Политика времени V-9=B (решение владельца, H.6.2.1):
#   * processing_timestamp — отдельное НЕ-identity поле на границе
#     потребления: хранится в записи, НЕ участвует в record_sha256 и в
#     digest'ах; Reader никогда не вычисляет его сам (системные часы
#     запрещены) — значение передаётся владельцем или остаётся None;
#   * event_time — только из исходного события (verbatim, без
#     изменений); входит в identity записи (детерминированные данные
#     источника).
#
# Только stdlib; никаких I/O, сети, системного времени, случайности.

from __future__ import annotations

from typing import Any, List, Mapping, Optional, Tuple

from validators.canonical import canonical_sha256
from validators.immutability import deep_freeze, jsonable_copy

from .errors import ReaderInputError
from .notices import freeze_notice_payload

# Закрытый набор kind записей журнала Reader'а (J-прецедент закрытых
# словарей H.6).
RECORD_KIND_DECISION = "decision"
RECORD_KIND_RESET = "reset"
RECORD_KIND_SUSPENSION = "suspension"
RECORD_KIND_DELIVERY_FAILURE = "delivery_failure"
# audit-only записи (в типизированный поток не выдаются):
RECORD_KIND_CADENCE_NOT_SELECTED = "cadence_not_selected"
RECORD_KIND_SUSPENSION_OBSERVATION = "suspension_observation"
RECORD_KIND_READER_EVALUATION_ERROR = "reader_evaluation_error"

ALLOWED_RECORD_KINDS: tuple = (
    RECORD_KIND_DECISION,
    RECORD_KIND_RESET,
    RECORD_KIND_SUSPENSION,
    RECORD_KIND_DELIVERY_FAILURE,
    RECORD_KIND_CADENCE_NOT_SELECTED,
    RECORD_KIND_SUSPENSION_OBSERVATION,
    RECORD_KIND_READER_EVALUATION_ERROR,
)

AUDIT_ONLY_RECORD_KINDS: frozenset = frozenset({
    RECORD_KIND_CADENCE_NOT_SELECTED,
    RECORD_KIND_SUSPENSION_OBSERVATION,
    RECORD_KIND_READER_EVALUATION_ERROR,
})


def record_identity_payload(record: Mapping[str, Any]) -> Mapping[str, Any]:
    """Identity-часть записи БЕЗ processing_timestamp (V-9=B:
    processing timestamp — не-identity поле и в хеши записей Reader'а
    не входит)."""
    payload = jsonable_copy(record)
    payload.pop("processing_timestamp", None)
    return payload


class ReaderJournal:
    """Append-only журнал потребления Reader'а (ТЗ H.7.0 §8).

    Записи deep-frozen; ранее записанные записи никогда не изменяются;
    RESET не очищает журнал; публичное чтение all_records()/
    journal_for(runtime_instance_id); digest()/digest_for() —
    canonical_sha256 identity-частей записей (без
    processing_timestamp — V-9=B; воспроизводимость replay K-прецедент
    H.6 K-07/L-04).
    """

    def __init__(self) -> None:
        self._records: List[Mapping[str, Any]] = []

    # --- запись ------------------------------------------------------------

    def append(self, *, kind: str, source: str,
               runtime_instance_id: Optional[str],
               payload: Mapping[str, Any],
               event_time: Optional[str] = None,
               processing_timestamp: Optional[str] = None) -> Mapping[str, Any]:
        """Добавление одной deep-frozen записи (append-only).

        record_sha256 — canonical_sha256 identity-части записи
        (record_index/kind/source/runtime_instance_id/event_time/
        payload) БЕЗ processing_timestamp (V-9=B).
        """
        if kind not in ALLOWED_RECORD_KINDS:
            raise ReaderInputError(
                f"kind {kind!r} вне закрытого набора записей журнала "
                f"Reader'а {list(ALLOWED_RECORD_KINDS)}")
        if processing_timestamp is not None:
            if not isinstance(processing_timestamp, str) or \
                    not processing_timestamp:
                raise ReaderInputError(
                    "processing_timestamp: ожидается непустая строка "
                    "(метка владельца) или None; Reader не вычисляет "
                    "метки самостоятельно")
        base = {
            "record_index": len(self._records),
            "kind": kind,
            "source": source,
            "runtime_instance_id": runtime_instance_id,
            "event_time": event_time,
            "payload": freeze_notice_payload(payload),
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

    def journal_for(self, runtime_instance_id: str) -> (
            Tuple[Mapping[str, Any], ...]):
        """Все записи экземпляра (append-only, порядок записи).

        Записи без runtime_instance_id (например, delivery_failure при
        NO_INSTANCE_FOR_KEY) не принадлежат ни одному экземпляру и
        сюда не входят."""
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
