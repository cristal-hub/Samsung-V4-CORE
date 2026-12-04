# audit_ledger/journal.py
# SAMSUNG V4 — STAGE H.7.4 IMPLEMENTATION. Group B — AUDITJOURNAL:
# СОБСТВЕННЫЙ append-only ЖУРНАЛ LEDGER'А (AL-2; DATA_CONTRACTS §4;
# зеркало PositionJournal H.7.3.1 [ФАКТ journal.py] и ReaderJournal
# H.7.0).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# ОБЯЗАТЕЛЬНЫЕ СВОЙСТВА (AL-2; зеркало принятых журналов):
#   1. Записи не редактируются и не удаляются (append-only; защита
#      глубины: список приватный, наружу — только tuple-копии;
#      HASH_CHAIN §5). Никаких публичных API update/delete/truncate.
#   2. Каждая запись — deep-frozen Mapping; record_index монотонный
#      0..n-1 (паритет audit_index соответствующей AuditRecord — OD-5).
#   3. record_sha256 воспроизводим: canonical_sha256({record_index,
#      kind, source, runtime_instance_id, event_time,
#      project_identity(payload)}) — правило P-ID применяется к
#      payload-компоненту (полная AuditRecord несёт вложенные метки);
#      верхнеуровневая метка processing_timestamp ВНЕ хеша (V-9=B;
#      DATA_CONTRACTS §4).
#   4. digest()/digest_for() воспроизводимы — по record_identity_payload
#      записей С ЕДИНОЙ проекцией P-ID (детерминизм сквозь вложенные
#      метки); digest() журнала == audit_digest() Ledger'а (одна
#      последовательность — DATA_CONTRACTS §4).
#   5. RESET журнал НЕ очищает [ФАКТ DC-2(б)-зеркало/DC-9].
#   6. Несовпадение digest/record_sha256 выявляется (verify_digest/
#      verify_record); непрерывность — verify_continuity.
#
# Только stdlib + принятая база H.2 (validators).

from __future__ import annotations

from typing import Any, List, Mapping, Optional, Tuple

from validators.canonical import canonical_sha256
from validators.immutability import deep_freeze, jsonable_copy

from . import dictionaries as D
from .errors import AuditInputError, AuditStateError
from .model import project_identity


def journal_record_identity_payload(record: Mapping) -> Mapping:
    """Identity-часть записи AuditJournal (6-полевая форма AL-2 с
    ЕДИНОЙ проекцией P-ID на payload-компоненте): верхнеуровневые
    record_sha256 и processing_timestamp вне состава; из payload
    ключ "processing_timestamp" исключается рекурсивно (правило P-ID —
    AUDIT_RECORD_MODEL §3.3: P-ID управляет ВСЕМИ identity-хешами
    Ledger'а). jsonable_copy разворачивает deep-frozen контейнеры в
    чистые JSON-структуры (прецедент record_identity_payload
    PositionJournal)."""
    identity = {
        "record_index": record["record_index"],
        "kind": record["kind"],
        "source": record["source"],
        "runtime_instance_id": record["runtime_instance_id"],
        "event_time": record["event_time"],
        "payload": project_identity(jsonable_copy(record["payload"])),
    }
    return jsonable_copy(identity)


class AuditJournal:
    """AL-2 — собственный append-only журнал Audit Ledger
    (зеркало принятых журналов; DATA_CONTRACTS §4).

    Единственный источник восстановления Ledger'а (recover() —
    RESET_AND_RECOVERY §3.1: восстановление из чужих данных
    запрещено). append — внутренняя операция AuditLedger (единственный
    писатель chain — AL-1); контролируемые тестовые источники
    используют append только для воспроизведения журналов и
    инъекции дефектов по матрице RESET_AND_RECOVERY §3.4.
    """

    def __init__(self) -> None:
        self._records: List[Mapping[str, Any]] = []

    # --- запись (внутренняя операция AuditLedger) --------------------------

    def append(self, *, kind: str,
               runtime_instance_id: Optional[str],
               event_time: Optional[str],
               payload: Mapping[str, Any],
               processing_timestamp: Optional[str] = None) -> Mapping:
        """Добавление одной deep-frozen записи (append-only; РОВНО один
        append на запись chain — HASH_CHAIN §5).

        record_sha256 = canonical_sha256({record_index, kind, source,
        runtime_instance_id, event_time, project_identity(payload)}).
        source — РОВНО "LEDGER" (закрытый словарь AUDIT_JOURNAL_
        SOURCES). Валидация формы записи; нарушение → AuditInputError
        (append не выполняется, состояние не меняется)."""
        known_kinds = set()
        for layer in D.AUDIT_LAYERS:
            known_kinds.update(D.layer_record_kinds(layer))
        if not isinstance(kind, str) or kind not in known_kinds:
            raise AuditInputError(
                f"kind {kind!r} вне объединённого закрытого набора "
                "kind-записей AuditJournal (kind == record_kind "
                "AuditRecord; расширение — отдельное решение владельца, "
                "N-20)")
        if runtime_instance_id is not None and \
                (not isinstance(runtime_instance_id, str) or
                 not runtime_instance_id):
            raise AuditInputError(
                "runtime_instance_id: ожидается непустая строка или None "
                f"(None-семантика сохранена); получено "
                f"{runtime_instance_id!r}")
        if event_time is not None and \
                (not isinstance(event_time, str) or not event_time):
            raise AuditInputError(
                "event_time: ожидается непустая строка (verbatim из "
                f"данных, V-9=B) или None; получено {event_time!r}")
        if not isinstance(payload, Mapping):
            raise AuditInputError(
                "payload: ожидается Mapping (полная AuditRecord — "
                "самодостаточность восстановления chain)")
        if processing_timestamp is not None and \
                (not isinstance(processing_timestamp, str) or
                 not processing_timestamp):
            raise AuditInputError(
                "processing_timestamp: ожидается непустая строка (метка "
                "владельца) или None; журнал НЕ вычисляет метки "
                "самостоятельно (V-9=B)")
        base = {
            "record_index": len(self._records),
            "kind": kind,
            "source": D.AUDIT_JOURNAL_SOURCE_LEDGER,
            "runtime_instance_id": runtime_instance_id,
            "event_time": event_time,
            "payload": deep_freeze(jsonable_copy(dict(payload))),
        }
        record_sha256 = canonical_sha256(
            jsonable_copy(journal_record_identity_payload(base)))
        record = dict(base)
        record["record_sha256"] = record_sha256
        record["processing_timestamp"] = processing_timestamp
        frozen = deep_freeze(jsonable_copy(record))
        self._records.append(frozen)
        return frozen

    # --- чтение ------------------------------------------------------------

    def all_records(self) -> Tuple[Mapping, ...]:
        """Все записи (append-only, порядок record_index)."""
        return tuple(self._records)

    def journal_for(self, runtime_instance_id: str) -> Tuple[Mapping, ...]:
        """Все записи экземпляра (порядок записи). Записи без
        runtime_instance_id не принадлежат ни одному экземпляру."""
        return tuple(record for record in self._records
                     if record.get("runtime_instance_id")
                     == runtime_instance_id)

    def count(self) -> int:
        return len(self._records)

    def count_for(self, runtime_instance_id: str) -> int:
        return len(self.journal_for(runtime_instance_id))

    def last_record(self) -> Optional[Mapping]:
        if not self._records:
            return None
        return self._records[-1]

    # --- digest / верификация ----------------------------------------------

    def digest(self) -> str:
        """Канонический digest всего журнала (canonical_sha256
        identity-частей записей с ЕДИНОЙ проекцией P-ID; == audit_
        digest() Ledger'а — DATA_CONTRACTS §4)."""
        return canonical_sha256([
            journal_record_identity_payload(record)
            for record in self._records])

    def digest_for(self, runtime_instance_id: str) -> str:
        return canonical_sha256([
            journal_record_identity_payload(record)
            for record in self._records
            if record.get("runtime_instance_id")
            == runtime_instance_id])

    def verify_record(self, record: Mapping) -> None:
        """Перепроверка record_sha256 одной записи (recover();
        несовпадение → AuditStateError — дефект журнала; JOURNAL_DEFECT
        — fail-closed)."""
        actual = canonical_sha256(jsonable_copy(
            journal_record_identity_payload(record)))
        if record.get("record_sha256") != actual:
            raise AuditStateError(
                "AuditJournal: record_sha256 не соответствует записи "
                f"(record_index={record.get('record_index')!r}; "
                f"ожидалось {actual!r}, получено "
                f"{record.get('record_sha256')!r}) — дефект журнала "
                "(JOURNAL_DEFECT); восстановление fail-closed (PD-13)")

    def verify_digest(self, expected: str, *,
                      runtime_instance_id: Optional[str] = None) -> None:
        """Сверка digest (несовпадение → AuditStateError; никакого
        «тихого исправления»)."""
        actual = (self.digest() if runtime_instance_id is None
                  else self.digest_for(runtime_instance_id))
        if actual != expected:
            raise AuditStateError(
                "AuditJournal: digest не совпадает с ожидаемым "
                f"(ожидалось {expected!r}, фактически {actual!r}) — "
                "аудиторский инцидент; без «тихого исправления»")

    def verify_continuity(self) -> None:
        """Проверка непрерывности record_index (0..n-1) — recover();
        дыра → AuditStateError (S-8/S-10-зеркало; никакого «пропуска с
        молча»; «додумывание» дыр запрещено — PD-13-зеркало)."""
        for index, record in enumerate(self._records):
            if record.get("record_index") != index:
                raise AuditStateError(
                    "AuditJournal: дыра record_index — ожидался "
                    f"{index}, получен {record.get('record_index')!r} "
                    "(fail-closed; INDEX_DISCONTINUITY-семантика)")

    # --- ledger-специфика (AL-2; DATA_CONTRACTS §4) ------------------------

    def last_audit_sha256(self) -> Optional[str]:
        """audit_sha256 последней записи chain; None при пустом журнале
        (genesis-подстановка — знание Ledger'а: last_audit_sha256()
        AuditLedger возвращает genesis при пустой chain)."""
        last = self.last_record()
        if last is None:
            return None
        return last["payload"]["audit_sha256"]

    def chain_anchor(self) -> Optional[str]:
        """Текущий якорь chain (= audit_sha256 последней записи);
        None при пустом журнале (см. last_audit_sha256)."""
        return self.last_audit_sha256()


__all__ = ["AuditJournal", "journal_record_identity_payload"]
