# virtual_execution/journal.py
# SAMSUNG V4 — STAGE H.7.5 IMPLEMENTATION V1 (GROUP A/C — EXECUTION JOURNAL).
# Append-only ExecutionJournal слоя исполнения (ARCHITECTURE_H7_5 §8;
# ED-13; композиция-зеркало PositionJournal [ФАКТ journal.py:56-199]).
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# ОБЕСПЕЧИВАЕТ (ТЗ §7):
#   * детерминированную identity каждой записи (record_sha256 — §4.4);
#   * непрерывный record index (0-based сквозной);
#   * append-only; отсутствие update/delete;
#   * проверку record integrity (verify_record);
#   * проверку continuity (verify_continuity() БЕЗ аргументов — ВСЕГО
#     журнала; точная семантика PHASE 1.5/ED-31);
#   * read-only выборки (all_records/journal_for/count/last_record);
#   * digest()/digest_for(rid) (JournalDigestSource-совместимость —
#     [ФАКТ-требование DOWNSTREAM_INTEGRATION §4 п.2 H7.4 выполняется
#     заранее; ED-13);
#   * отдельные kind'ы записей (закрытый словарь EXECUTION_RECORD_KINDS —
#     РОВНО 11 kind'ов §8.2);
#   * отсутствие смешения identity H7.5 с hash-контрактами H7.4
#     (record_sha256 — собственная композиция §8.1; никакой записи в
#     audit_ledger — INV-11/ED-14).
#
# Единственный писатель — движок (append — внутренняя операция; AL-2-
# прецедент). processing_timestamp — НЕ-identity метка владельца
# (V-9=B; журнал НЕ вычисляет метки сам).
#
# Только stdlib + принятая публичная база H.2 (validators; ED-19).

from __future__ import annotations

from typing import List, Mapping, Optional, Tuple

from validators.canonical import canonical_sha256
from validators.immutability import deep_freeze, jsonable_copy

from . import dictionaries as D
from .errors import ExecutionInputError, ExecutionStateError
from .identity import record_identity_payload, record_sha256_of
from .identity import freeze_payload


class ExecutionJournal:
    """ExecutionJournal — append-only журнал слоя исполнения (ED-13).

    Никогда не изменяет и не удаляет записи; RESET не очищает историю
    (DC-2(б)-зеркало; INV: журнальная история НИКОГДА не удаляется).
    API-прецедент — PositionJournal [ФАКТ journal.py:56-199]."""

    def __init__(self) -> None:
        self._records: List[Mapping] = []

    # --- запись (внутренняя операция движка; append-before-state INV-6) --

    def append(self, kind: str, runtime_instance_id: Optional[str],
               payload: Mapping, *,
               event_time: Optional[str] = None,
               processing_timestamp: Optional[str] = None) -> Mapping:
        """Добавление одной deep-frozen записи (append-only).

        record_sha256 — canonical_sha256 identity-части БЕЗ
        processing_timestamp (V-9=B). source — РОВНО "EXECUTION"
        (закрытый словарь EXECUTION_JOURNAL_SOURCES; ED-13)."""
        if kind not in D.EXECUTION_RECORD_KINDS:
            raise ExecutionInputError(
                f"kind {kind!r} вне закрытого набора записей журнала "
                f"{list(D.EXECUTION_RECORD_KINDS)} (расширение словаря — "
                "отдельное решение владельца; N-20)")
        if runtime_instance_id is not None and \
                (not isinstance(runtime_instance_id, str) or
                 not runtime_instance_id):
            raise ExecutionInputError(
                "runtime_instance_id: ожидается непустая строка или None "
                "(None — только для сервисных записей без экземпляра)")
        if not isinstance(payload, Mapping):
            raise ExecutionInputError(
                "payload: ожидается Mapping (полная frozen-форма)")
        if event_time is not None and \
                (not isinstance(event_time, str) or not event_time):
            raise ExecutionInputError(
                "event_time: ожидается непустая строка (verbatim из "
                "данных, V-9=B) или None")
        if processing_timestamp is not None and \
                (not isinstance(processing_timestamp, str) or
                 not processing_timestamp):
            raise ExecutionInputError(
                "processing_timestamp: ожидается непустая строка (метка "
                "владельца) или None; журнал НЕ вычисляет метки "
                "самостоятельно (V-9=B)")
        base = {
            "record_index": len(self._records),
            "kind": kind,
            "source": D.EXECUTION_JOURNAL_SOURCES[0],
            "runtime_instance_id": runtime_instance_id,
            "event_time": event_time,
            "payload": freeze_payload(payload),
        }
        record_sha256 = record_sha256_of(base)
        record = dict(base)
        record["record_sha256"] = record_sha256
        record["processing_timestamp"] = processing_timestamp
        frozen = deep_freeze(jsonable_copy(record))
        self._records.append(frozen)
        return frozen

    # --- read-only выборки (JournalDigestSource-совместимость; ED-13) ----

    def all_records(self) -> Tuple[Mapping, ...]:
        """Все записи (append-only, порядок record_index)."""
        return tuple(self._records)

    def journal_for(self, runtime_instance_id: str) -> Tuple[Mapping, ...]:
        """Все записи экземпляра (порядок записи). Записи без
        runtime_instance_id не принадлежат ни одному экземпляру."""
        return tuple(record for record in self._records
                     if record.get("runtime_instance_id")
                     == runtime_instance_id)

    def records_of_kind(self, kind: str) -> Tuple[Mapping, ...]:
        """Все записи заданного kind (закрытый словарь; read-only
        выборка для recovery-инспекции)."""
        if kind not in D.EXECUTION_RECORD_KINDS:
            raise ExecutionInputError(
                f"kind {kind!r} вне закрытого набора "
                f"{list(D.EXECUTION_RECORD_KINDS)}")
        return tuple(record for record in self._records
                     if record.get("kind") == kind)

    def count(self) -> int:
        return len(self._records)

    def count_for(self, runtime_instance_id: str) -> int:
        return len(self.journal_for(runtime_instance_id))

    def last_record(self) -> Optional[Mapping]:
        if not self._records:
            return None
        return self._records[-1]

    # --- digest / верификация -----------------------------------------------

    def digest(self) -> str:
        """Канонический digest всего журнала (canonical_sha256
        identity-частей; processing_timestamp исключён — V-9=B)."""
        return canonical_sha256([
            record_identity_payload(record) for record in self._records])

    def digest_for(self, runtime_instance_id: str) -> str:
        return canonical_sha256([
            record_identity_payload(record)
            for record in self._records
            if record.get("runtime_instance_id") == runtime_instance_id])

    def verify_record(self, record: Mapping) -> None:
        """Перепроверка record_sha256 ОДНОЙ записи (recover();
        несовпадение → ExecutionStateError — дефект журнала). Точная
        семантика PHASE 1.5/ED-31 (зеркало PositionJournal.verify_record
        [ФАКТ journal.py:161-172])."""
        actual = record_sha256_of(record)
        if record.get("record_sha256") != actual:
            raise ExecutionStateError(
                "ExecutionJournal: record_sha256 не соответствует payload "
                f"(record_index={record.get('record_index')!r}; "
                f"ожидалось {actual!r}, получено "
                f"{record.get('record_sha256')!r}) — дефект журнала; "
                "восстановление fail-closed (PD-13-зеркало)")

    def verify_digest(self, expected: str, *,
                      runtime_instance_id: Optional[str] = None) -> None:
        """Сверка digest (несовпадение — аудиторский инцидент →
        ExecutionStateError; никакого «тихого исправления»)."""
        actual = (self.digest() if runtime_instance_id is None
                  else self.digest_for(runtime_instance_id))
        if actual != expected:
            raise ExecutionStateError(
                "ExecutionJournal: digest не совпадает с ожидаемым "
                f"(ожидалось {expected!r}, фактически {actual!r}) — "
                "аудиторский инцидент; без «тихого исправления»")

    def verify_continuity(self) -> None:
        """Проверка непрерывности record_index (0..n-1) ВСЕГО журнала —
        recover(); дыра → ExecutionStateError. БЕЗ аргументов: проверка
        непрерывности произвольной выборки НЕ поддерживается (точная
        семантика PHASE 1.5/ED-31 [ФАКТ journal.py:186-195])."""
        for index, record in enumerate(self._records):
            if record.get("record_index") != index:
                raise ExecutionStateError(
                    "ExecutionJournal: дыра record_index — ожидался "
                    f"{index}, получен {record.get('record_index')!r} "
                    "(fail-closed; «додумывание» дыр запрещено)")

    def rebuild_payload(self, record: Mapping) -> Mapping:
        """JSON-безопасная копия payload записи (recover()-replay)."""
        return jsonable_copy(record.get("payload"))


__all__ = ["ExecutionJournal"]
