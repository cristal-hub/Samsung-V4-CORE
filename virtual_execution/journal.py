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

    def restore_records(self, records, *, expected_digest=None) -> None:
        """R6(a) — restore_records, контракт C-1 (документ 4 §4;
        OD-H76-1; разрешение OD-NEW-3 ACCEPT WITH STRICT SCOPE —
        ратификация 2026-12-09). НОВЫЙ публичный метод (поставка
        R6-IMPLEMENTATION-01): существующие строки и методы не изменены.
        Единственный легальный путь инжекции verbatim-записей при
        восстановлении H7.6 (Stage 0 §5; EJ инжектируется СТРОГО в
        исходном порядке конкатенации сегментов — Stage 0 §5
        Correction B; приватная инъекция _records.append запрещена —
        документ 4 §7).

        Семантика — строго документ 4 §4 (никакой нормализации входа;
        никакой пересортировки; никакой перенумерации):
          * восстановление ТОЛЬКО на ПУСТОЙ журнал; непустой →
            RestoreRefusedError (никакого слияния; повторный restore
            запрещён);
          * records — последовательность 8-полевых контрактных огибающих
            (record_index, kind, source, runtime_instance_id, event_time,
            payload, record_sha256, processing_timestamp);
          * ВСЕ записи проверяются ДО изменения состояния (частичная
            инъекция при ошибке запрещена): огибающая (РОВНО 8 полей),
            kind — закрытый словарь EXECUTION_RECORD_KINDS, source —
            РОВНО "EXECUTION" (единственный source, который журнал
            пишет — валидация identical to append), record_index —
            строго смежный 0..n-1 (исходный порядок конкатенации
            поколений сохраняется), типы полей — как в append;
            нарушение → RestoreRefusedError;
          * record_sha256 КАЖДОЙ записи пересчитывается по формуле слоя
            (record_sha256_of) и сверяется с исходным значением (исходное
            значение НЕ подменяется пересчитанным) — несовпадение →
            RestoreDigestError (подмена payload или нарушение исходного
            порядка EJ выявляются здесь — record_sha256 связывает
            record_index с содержимым);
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
                "ExecutionJournal.restore_records: журнал не пуст "
                f"({len(self._records)} записей); восстановление "
                "допускается ТОЛЬКО на пустой журнал (документ 4 §4; "
                "никакого слияния; повторный restore запрещён)")
        if records is None or isinstance(records, (str, bytes)) or \
                not hasattr(records, "__iter__"):
            raise RestoreRefusedError(
                "ExecutionJournal.restore_records: records — ожидается "
                "последовательность 8-полевых записей; получено "
                f"{type(records).__name__}")
        try:
            items = list(records)
        except TypeError as exc:
            raise RestoreRefusedError(
                "ExecutionJournal.restore_records: records не "
                f"материализуется в последовательность: {exc}") from exc
        envelope_fields = frozenset((
            "record_index", "kind", "source", "runtime_instance_id",
            "event_time", "payload", "record_sha256",
            "processing_timestamp"))
        validated = []
        for position, record in enumerate(items):
            if not isinstance(record, Mapping):
                raise RestoreRefusedError(
                    "ExecutionJournal.restore_records: запись на позиции "
                    f"{position} — ожидается Mapping (8-полевая "
                    f"огибающая); получено {type(record).__name__}")
            if frozenset(record) != envelope_fields:
                missing = sorted(set(envelope_fields) - set(record))
                unknown = sorted(set(record) - set(envelope_fields))
                raise RestoreRefusedError(
                    "ExecutionJournal.restore_records: запись на позиции "
                    f"{position} нарушает 8-полевую контрактную "
                    f"огибающую (JOURNAL_OWNERSHIP §2): "
                    f"missing={missing} unknown={unknown}")
            record_index = record["record_index"]
            if isinstance(record_index, bool) or \
                    not isinstance(record_index, int):
                raise RestoreRefusedError(
                    "ExecutionJournal.restore_records: запись на позиции "
                    f"{position}: record_index — ожидается int; получено "
                    f"{record_index!r}")
            if record_index != position:
                raise RestoreRefusedError(
                    "ExecutionJournal.restore_records: нарушение смежности "
                    "record_index (ожидался строго смежный 0..n-1; "
                    "исходный порядок конкатенации поколений EJ "
                    f"сохраняется): позиция {position} несёт record_index="
                    f"{record_index!r}; никакой перенумерации и никакой "
                    "пересортировки (Stage 0 §5 Correction B; "
                    "документ 4 §4)")
            if record["kind"] not in D.EXECUTION_RECORD_KINDS:
                raise RestoreRefusedError(
                    "ExecutionJournal.restore_records: запись на позиции "
                    f"{position}: kind {record['kind']!r} вне закрытого "
                    f"набора {list(D.EXECUTION_RECORD_KINDS)} (валидация "
                    "identical to append)")
            if record["source"] != D.EXECUTION_JOURNAL_SOURCES[0]:
                raise RestoreRefusedError(
                    "ExecutionJournal.restore_records: запись на позиции "
                    f"{position}: source {record['source']!r} вне "
                    f"закрытого набора "
                    f"{list(D.EXECUTION_JOURNAL_SOURCES)} (журнал пишет "
                    "РОВНО этот source; валидация identical to append)")
            runtime_instance_id = record["runtime_instance_id"]
            if runtime_instance_id is not None and \
                    (not isinstance(runtime_instance_id, str) or
                     not runtime_instance_id):
                raise RestoreRefusedError(
                    "ExecutionJournal.restore_records: запись на позиции "
                    f"{position}: runtime_instance_id — ожидается "
                    "непустая строка или None "
                    f"{runtime_instance_id!r}")
            event_time = record["event_time"]
            if event_time is not None and \
                    (not isinstance(event_time, str) or not event_time):
                raise RestoreRefusedError(
                    "ExecutionJournal.restore_records: запись на позиции "
                    f"{position}: event_time — ожидается непустая строка "
                    f"(verbatim, V-9=B) или None; получено {event_time!r}")
            processing_timestamp = record["processing_timestamp"]
            if processing_timestamp is not None and \
                    (not isinstance(processing_timestamp, str) or
                     not processing_timestamp):
                raise RestoreRefusedError(
                    "ExecutionJournal.restore_records: запись на позиции "
                    f"{position}: processing_timestamp — ожидается "
                    "непустая строка (метка владельца, V-9=B) или None; "
                    f"получено {processing_timestamp!r}")
            if not isinstance(record["payload"], Mapping):
                raise RestoreRefusedError(
                    "ExecutionJournal.restore_records: запись на позиции "
                    f"{position}: payload — ожидается Mapping (полная "
                    "frozen-форма)")
            actual_sha = record_sha256_of(record)
            if record["record_sha256"] != actual_sha:
                raise RestoreDigestError(
                    "ExecutionJournal.restore_records: запись на позиции "
                    f"{position} (record_index={record_index}): "
                    "record_sha256 не соответствует пересчёту по формуле "
                    f"слоя (пересчитано {actual_sha!r}, в записи "
                    f"{record['record_sha256']!r}) — подмена payload/"
                    "значений или нарушение исходного порядка EJ; "
                    "исходное значение не подменяется пересчитанным "
                    "(документ 4 §4; R-01/R-03)")
            validated.append(record)
        if expected_digest is not None:
            would_be = canonical_sha256([
                record_identity_payload(record) for record in validated])
            if would_be != expected_digest:
                raise RestoreDigestError(
                    "ExecutionJournal.restore_records: expected_digest не "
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
                    "ExecutionJournal.restore_records: digest() журнала "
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
# Наследуют ExecutionStateError — семантика журнального словаря
# «отказ/дефект журнала при восстановлении, fail-closed (PD-13-зеркало)».)

class RestoreRefusedError(ExecutionStateError):
    """Restore-контракт C-1 (документ 4 §4): отказ восстановления.

    Возникает ТОЛЬКО в restore_records: непустой журнал; вход не
    материализуется в последовательность; нарушение 8-полевой
    контрактной огибающей; kind/source вне закрытых словарей;
    несмежный record_index (нарушение исходного порядка конкатенации
    поколений EJ); некорректные типы полей. Никакого частичного
    применения: состояние журнала не меняется."""


class RestoreDigestError(ExecutionStateError):
    """Restore-контракт C-1 (документ 4 §4): digest-отказ восстановления.

    Возникает ТОЛЬКО в restore_records: record_sha256 записи не
    сходится с пересчётом по формуле слоя (подмена payload/значений —
    R-01/R-03; в т.ч. перестановка записей EJ: record_sha256 связывает
    record_index с содержимым); expected_digest не сходится с digest()
    восстанавливаемой последовательности (до инъекции) либо с digest()
    журнала (после восстановления). Исходное значение record_sha256
    НЕ подменяется пересчитанным (verbatim)."""


__all__ = ["ExecutionJournal"]
