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

    def restore_records(self, records, *, expected_digest=None) -> None:
        """R6(a) — restore_records, контракт C-1 (документ 4 §4;
        OD-H76-1; разрешение OD-NEW-3 ACCEPT WITH STRICT SCOPE —
        ратификация 2026-12-09). НОВЫЙ публичный метод (поставка
        R6-IMPLEMENTATION-01): существующие строки и методы не изменены.
        Единственный легальный путь инжекции verbatim-записей при
        восстановлении H7.6 (Stage 0 §7: AJ НЕ реконструируется из EJ —
        L-21/JOURNAL_OWNERSHIP §2.3; приватная инъекция _records.append
        запрещена — документ 4 §7).

        Семантика — строго документ 4 §4 (никакой нормализации входа):
          * восстановление ТОЛЬКО на ПУСТОЙ журнал; непустой →
            RestoreRefusedError (никакого слияния; повторный restore
            запрещён);
          * records — последовательность 8-полевых контрактных огибающих
            (record_index, kind, source, runtime_instance_id, event_time,
            payload, record_sha256, processing_timestamp);
          * ВСЕ записи проверяются ДО изменения состояния (частичная
            инъекция при ошибке запрещена): огибающая (РОВНО 8 полей),
            kind — объединённый закрытый набор kind-записей AuditJournal
            (валидация identical to append), source — РОВНО "LEDGER"
            (единственный source, который журнал пишет), record_index —
            строго смежный 0..n-1 (перенумерация запрещена), типы полей —
            как в append; нарушение → RestoreRefusedError;
          * record_sha256 КАЖДОЙ записи пересчитывается по формуле слоя
            (ЕДИНАЯ проекция P-ID на payload-компоненте —
            journal_record_identity_payload) и сверяется с исходным
            значением (исходное значение НЕ подменяется пересчитанным) —
            несовпадение → RestoreDigestError;
          * expected_digest (опционально) — сверка с journal.digest()
            ПОСЛЕ восстановления (документ 4 §4); восстановляемая
            последовательность дополнительно сверяется с expected_digest
            ДО инъекции (проверка входных записей до изменения
            состояния) — несовпадение → RestoreDigestError;
          * порядок записей сохраняется; значения и поля сохраняются
            verbatim (processing_timestamp принимается verbatim —
            V-9=B, вне identity);
          * инъекция — deep_freeze(jsonable_copy(...)) — те же
            immutable/deep-freeze семантики, что у append."""
        if self._records:
            raise RestoreRefusedError(
                "AuditJournal.restore_records: журнал не пуст "
                f"({len(self._records)} записей); восстановление "
                "допускается ТОЛЬКО на пустой журнал (документ 4 §4; "
                "никакого слияния; повторный restore запрещён)")
        if records is None or isinstance(records, (str, bytes)) or \
                not hasattr(records, "__iter__"):
            raise RestoreRefusedError(
                "AuditJournal.restore_records: records — ожидается "
                "последовательность 8-полевых записей; получено "
                f"{type(records).__name__}")
        try:
            items = list(records)
        except TypeError as exc:
            raise RestoreRefusedError(
                "AuditJournal.restore_records: records не "
                f"материализуется в последовательность: {exc}") from exc
        known_kinds = set()
        for layer in D.AUDIT_LAYERS:
            known_kinds.update(D.layer_record_kinds(layer))
        envelope_fields = frozenset((
            "record_index", "kind", "source", "runtime_instance_id",
            "event_time", "payload", "record_sha256",
            "processing_timestamp"))
        validated = []
        for position, record in enumerate(items):
            if not isinstance(record, Mapping):
                raise RestoreRefusedError(
                    "AuditJournal.restore_records: запись на позиции "
                    f"{position} — ожидается Mapping (8-полевая "
                    f"огибающая); получено {type(record).__name__}")
            if frozenset(record) != envelope_fields:
                missing = sorted(set(envelope_fields) - set(record))
                unknown = sorted(set(record) - set(envelope_fields))
                raise RestoreRefusedError(
                    "AuditJournal.restore_records: запись на позиции "
                    f"{position} нарушает 8-полевую контрактную "
                    f"огибающую (JOURNAL_OWNERSHIP §2): "
                    f"missing={missing} unknown={unknown}")
            record_index = record["record_index"]
            if isinstance(record_index, bool) or \
                    not isinstance(record_index, int):
                raise RestoreRefusedError(
                    "AuditJournal.restore_records: запись на позиции "
                    f"{position}: record_index — ожидается int; получено "
                    f"{record_index!r}")
            if record_index != position:
                raise RestoreRefusedError(
                    "AuditJournal.restore_records: нарушение смежности "
                    "record_index (ожидался строго смежный 0..n-1): "
                    f"позиция {position} несёт record_index="
                    f"{record_index!r}; никакой перенумерации и никакой "
                    "пересортировки (Stage 0 §7; документ 4 §4)")
            if not isinstance(record["kind"], str) or \
                    record["kind"] not in known_kinds:
                raise RestoreRefusedError(
                    "AuditJournal.restore_records: запись на позиции "
                    f"{position}: kind {record['kind']!r} вне "
                    "объединённого закрытого набора kind-записей "
                    "AuditJournal (валидация identical to append; "
                    "расширение — отдельное решение владельца, N-20)")
            if record["source"] != D.AUDIT_JOURNAL_SOURCE_LEDGER:
                raise RestoreRefusedError(
                    "AuditJournal.restore_records: запись на позиции "
                    f"{position}: source {record['source']!r} вне "
                    f"закрытого набора {list(D.AUDIT_JOURNAL_SOURCES)} "
                    "(журнал пишет РОВНО "
                    f"{D.AUDIT_JOURNAL_SOURCE_LEDGER!r}; валидация "
                    "identical to append)")
            runtime_instance_id = record["runtime_instance_id"]
            if runtime_instance_id is not None and \
                    (not isinstance(runtime_instance_id, str) or
                     not runtime_instance_id):
                raise RestoreRefusedError(
                    "AuditJournal.restore_records: запись на позиции "
                    f"{position}: runtime_instance_id — ожидается "
                    "непустая строка или None (None-семантика append "
                    f"сохранена); получено {runtime_instance_id!r}")
            event_time = record["event_time"]
            if event_time is not None and \
                    (not isinstance(event_time, str) or not event_time):
                raise RestoreRefusedError(
                    "AuditJournal.restore_records: запись на позиции "
                    f"{position}: event_time — ожидается непустая строка "
                    f"(verbatim, V-9=B) или None; получено {event_time!r}")
            processing_timestamp = record["processing_timestamp"]
            if processing_timestamp is not None and \
                    (not isinstance(processing_timestamp, str) or
                     not processing_timestamp):
                raise RestoreRefusedError(
                    "AuditJournal.restore_records: запись на позиции "
                    f"{position}: processing_timestamp — ожидается "
                    "непустая строка (метка владельца, V-9=B) или None; "
                    f"получено {processing_timestamp!r}")
            if not isinstance(record["payload"], Mapping):
                raise RestoreRefusedError(
                    "AuditJournal.restore_records: запись на позиции "
                    f"{position}: payload — ожидается Mapping (полная "
                    "AuditRecord — самодостаточность восстановления "
                    "chain)")
            actual_sha = canonical_sha256(jsonable_copy(
                journal_record_identity_payload(record)))
            if record["record_sha256"] != actual_sha:
                raise RestoreDigestError(
                    "AuditJournal.restore_records: запись на позиции "
                    f"{position} (record_index={record_index}): "
                    "record_sha256 не соответствует пересчёту по формуле "
                    f"слоя (пересчитано {actual_sha!r}, в записи "
                    f"{record['record_sha256']!r}) — подмена payload/"
                    "значений; исходное значение не подменяется "
                    "пересчитанным (документ 4 §4; R-01/R-03)")
            validated.append(record)
        if expected_digest is not None:
            would_be = canonical_sha256([
                jsonable_copy(journal_record_identity_payload(record))
                for record in validated])
            if would_be != expected_digest:
                raise RestoreDigestError(
                    "AuditJournal.restore_records: expected_digest не "
                    "совпадает с digest() восстанавливаемой "
                    f"последовательности (ожидалось {expected_digest!r}, "
                    f"вычислено {would_be!r}) — отказ ДО изменения "
                    "состояния журнала (проверка входных записей до "
                    "изменения состояния)")
        for record in validated:
            self._records.append(deep_freeze(jsonable_copy(dict(record))))
        if expected_digest is not None:
            actual = self.digest()
            if actual != expected_digest:
                raise RestoreDigestError(
                    "AuditJournal.restore_records: digest() журнала "
                    "после восстановления не совпадает с expected_digest "
                    f"(ожидалось {expected_digest!r}, фактически "
                    f"{actual!r}) — документ 4 §4 (сверка после "
                    "восстановления)")


# --- restore-контракт C-1: позиции закрытого словаря ошибок --------------
# (документ 4 §6, строка «RestoreRefusedError / RestoreDigestError |
# restore-контракт | журнальный словарь»: материализация СУЩЕСТВУЮЩИХ
# ратифицированных позиций закрытого словаря как классов слоя — РОВНО
# в объёме контракта C-1 / OD-NEW-3. НИКАКИХ новых H76-кодов, enum и
# семантических позиций; существующие классы и строки не изменены.
# Наследуют AuditStateError — семантика журнального словаря
# «отказ/дефект журнала при восстановлении, fail-closed (PD-13-зеркало)».)

class RestoreRefusedError(AuditStateError):
    """Restore-контракт C-1 (документ 4 §4): отказ восстановления.

    Возникает ТОЛЬКО в restore_records: непустой журнал; вход не
    материализуется в последовательность; нарушение 8-полевой
    контрактной огибающей; kind/source вне закрытых словарей;
    несмежный record_index; некорректные типы полей. Никакого
    частичного применения: состояние журнала не меняется."""


class RestoreDigestError(AuditStateError):
    """Restore-контракт C-1 (документ 4 §4): digest-отказ восстановления.

    Возникает ТОЛЬКО в restore_records: record_sha256 записи не
    сходится с пересчётом по формуле слоя (подмена payload/значений;
    R-01/R-03); expected_digest не сходится с digest()
    восстанавливаемой последовательности (до инъекции) либо с digest()
    журнала (после восстановления). Исходное значение record_sha256
    НЕ подменяется пересчитанным (verbatim)."""


__all__ = ["AuditJournal", "journal_record_identity_payload"]
