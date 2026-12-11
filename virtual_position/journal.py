# virtual_position/journal.py
# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION. Group D — POSITION JOURNAL
# (VP-3; DATA_CONTRACTS_H7_3 §8; EVENT_PROCESSING_AND_IDEMPOTENCY §8;
# append-only; зеркало ReaderJournal H.7.0 [ФАКТ journal.py:121-129]).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# ОБЯЗАТЕЛЬНЫЕ СВОЙСТВА (ТЗ Group D):
#   1. Записи не редактируются и не удаляются (append-only; защита
#      глубины: список приватный, наружу — только tuple-копии).
#   2. Каждая запись имеет каноническое представление (deep-frozen).
#   3. record_sha256 воспроизводим: canonical_sha256({record_index, kind,
#      source, runtime_instance_id, event_time, payload}); processing
#      _timestamp ВНЕ хеша (V-9=B).
#   4. digest()/digest_for() воспроизводимы.
#   5. Порядок записей детерминирован (record_index монотонный).
#   6. RESET журнал НЕ очищает [ФАКТ DC-2(б)].
#   7. Подмена отсутствия журнала пустым корректным состоянием
#      невозможна (recover() перепроверяет хеши и непрерывность
#      record_index; дыры → UNRECOVERED).
#   8. Несовпадение digest выявляется (verify_digest/verify_record).
#   9. Частичная мутация журнала и состояния невозможна (каждая запись
#      атомарно frozen; fail-closed при неизвестном kind/source).
#
# Только stdlib + принятая база H.2.

from __future__ import annotations

from typing import Any, List, Mapping, Optional, Tuple

from validators.canonical import canonical_sha256
from validators.immutability import deep_freeze, jsonable_copy

from . import dictionaries as D
from .errors import PositionInputError, PositionStateError


def record_identity_payload(record: Mapping) -> Mapping:
    """Identity-часть записи (БЕЗ record_sha256 и processing_timestamp
    — V-9=B; прецедент ReaderJournal record_identity_payload:
    jsonable_copy разворачивает deep-frozen контейнеры в чистые
    JSON-структуры)."""
    identity = {
        "record_index": record["record_index"],
        "kind": record["kind"],
        "source": record["source"],
        "runtime_instance_id": record["runtime_instance_id"],
        "event_time": record["event_time"],
        "payload": record["payload"],
    }
    return jsonable_copy(identity)


class PositionJournal:
    """VP-3 — append-only журнал переходов/диагностик/наблюдений
    (DATA_CONTRACTS §8). Никогда не изменяет и не удаляет записи;
    RESET не очищает; API-прецеденты [ФАКТ]: append, all_records,
    journal_for, count, count_for, digest, digest_for."""

    def __init__(self) -> None:
        self._records: List[Mapping] = []

    # --- запись -------------------------------------------------------------

    def append(self, kind: str, source: str,
               runtime_instance_id: Optional[str],
               payload: Mapping[str, Any],
               event_time: Optional[str] = None,
               processing_timestamp: Optional[str] = None) -> Mapping:
        """Добавление одной deep-frozen записи (append-only).
        record_sha256 — canonical_sha256 identity-части БЕЗ
        processing_timestamp (V-9=B)."""
        if kind not in D.POSITION_JOURNAL_KINDS:
            raise PositionInputError(
                f"kind {kind!r} вне закрытого набора записей журнала "
                f"{list(D.POSITION_JOURNAL_KINDS)} (расширение словаря — "
                "отдельное решение владельца)")
        if source not in D.JOURNAL_SOURCES:
            raise PositionInputError(
                f"source {source!r} вне закрытого набора "
                f"{list(D.JOURNAL_SOURCES)}")
        if runtime_instance_id is not None and \
                (not isinstance(runtime_instance_id, str) or
                 not runtime_instance_id):
            raise PositionInputError(
                "runtime_instance_id: ожидается непустая строка или None "
                "(None — только для безынстансных дефектов сборки)")
        if not isinstance(payload, Mapping):
            raise PositionInputError(
                "payload: ожидается Mapping (полный as_dict() перехода/"
                "наблюдения)")
        if event_time is not None and \
                (not isinstance(event_time, str) or not event_time):
            raise PositionInputError(
                "event_time: ожидается непустая строка (verbatim из "
                "данных, V-9=B) или None")
        if processing_timestamp is not None and \
                (not isinstance(processing_timestamp, str) or
                 not processing_timestamp):
            raise PositionInputError(
                "processing_timestamp: ожидается непустая строка (метка "
                "владельца) или None; журнал НЕ вычисляет метки "
                "самостоятельно (V-9=B)")
        base = {
            "record_index": len(self._records),
            "kind": kind,
            "source": source,
            "runtime_instance_id": runtime_instance_id,
            "event_time": event_time,
            "payload": deep_freeze(jsonable_copy(dict(payload))),
        }
        record_sha256 = canonical_sha256(
            jsonable_copy(record_identity_payload(base)))
        record = dict(base)
        record["record_sha256"] = record_sha256
        record["processing_timestamp"] = processing_timestamp
        frozen = deep_freeze(jsonable_copy(record))
        self._records.append(frozen)
        return frozen

    # --- чтение ---------------------------------------------------------------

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

    # --- digest / верификация ---------------------------------------------------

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
        """Перепроверка record_sha256 одной записи (recover();
        несовпадение → PositionStateError — дефект журнала)."""
        actual = canonical_sha256(jsonable_copy(
            record_identity_payload(record)))
        if record.get("record_sha256") != actual:
            raise PositionStateError(
                "PositionJournal: record_sha256 не соответствует payload "
                f"(record_index={record.get('record_index')!r}; "
                f"ожидалось {actual!r}, получено "
                f"{record.get('record_sha256')!r}) — дефект журнала; "
                "восстановление fail-closed (PD-13)")

    def verify_digest(self, expected: str, *,
                      runtime_instance_id: Optional[str] = None) -> None:
        """Сверка digest (несовпадение — аудиторский инцидент →
        PositionStateError; никакого «тихого исправления»)."""
        actual = (self.digest() if runtime_instance_id is None
                  else self.digest_for(runtime_instance_id))
        if actual != expected:
            raise PositionStateError(
                "PositionJournal: digest не совпадает с ожидаемым "
                f"(ожидалось {expected!r}, фактически {actual!r}) — "
                "аудиторский инцидент (TF-10); без «тихого исправления»")

    def verify_continuity(self) -> None:
        """Проверка непрерывности record_index (0..n-1) — recover();
        дыра → PositionStateError (S-8/S-10; никакого «пропуска с
        молча»)."""
        for index, record in enumerate(self._records):
            if record.get("record_index") != index:
                raise PositionStateError(
                    "PositionJournal: дыра record_index — ожидался "
                    f"{index}, получен {record.get('record_index')!r} "
                    "(fail-closed; «додумывание» дыр запрещено — PD-13)")

    def rebuild_payload(self, record: Mapping) -> Mapping:
        """JSON-безопасная копия payload записи (recover()-replay)."""
        return jsonable_copy(record.get("payload"))

    def restore_records(self, records, *, expected_digest=None) -> None:
        """R6(a) — restore_records, контракт C-1 (документ 4 §4;
        OD-H76-1; разрешение OD-NEW-3 ACCEPT WITH STRICT SCOPE —
        ратификация 2026-12-09). НОВЫЙ публичный метод (поставка
        R6-IMPLEMENTATION-01): существующие строки и методы не изменены.
        Единственный легальный путь инжекции verbatim-записей при
        восстановлении H7.6 (Stage 0 §5; приватная инъекция
        _records.append запрещена — документ 4 §7).

        Семантика — строго документ 4 §4 (никакой нормализации входа):
          * восстановление ТОЛЬКО на ПУСТОЙ журнал; непустой →
            RestoreRefusedError (никакого слияния; повторный restore
            запрещён);
          * records — последовательность 8-полевых контрактных огибающих
            (record_index, kind, source, runtime_instance_id, event_time,
            payload, record_sha256, processing_timestamp);
          * ВСЕ записи проверяются ДО изменения состояния (частичная
            инъекция при ошибке запрещена): огибающая (РОВНО 8 полей),
            kind/source — закрытые словари слоя (валидация identical to
            append), record_index — строго смежный 0..n-1 (перенумерация
            запрещена), типы полей — как в append; нарушение →
            RestoreRefusedError;
          * record_sha256 КАЖДОЙ записи пересчитывается по формуле слоя
            и сверяется с исходным значением (исходное значение НЕ
            подменяется пересчитанным) — несовпадение →
            RestoreDigestError;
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
                "PositionJournal.restore_records: журнал не пуст "
                f"({len(self._records)} записей); восстановление "
                "допускается ТОЛЬКО на пустой журнал (документ 4 §4; "
                "никакого слияния; повторный restore запрещён)")
        if records is None or isinstance(records, (str, bytes)) or \
                not hasattr(records, "__iter__"):
            raise RestoreRefusedError(
                "PositionJournal.restore_records: records — ожидается "
                "последовательность 8-полевых записей; получено "
                f"{type(records).__name__}")
        try:
            items = list(records)
        except TypeError as exc:
            raise RestoreRefusedError(
                "PositionJournal.restore_records: records не "
                f"материализуется в последовательность: {exc}") from exc
        envelope_fields = frozenset((
            "record_index", "kind", "source", "runtime_instance_id",
            "event_time", "payload", "record_sha256",
            "processing_timestamp"))
        validated = []
        for position, record in enumerate(items):
            if not isinstance(record, Mapping):
                raise RestoreRefusedError(
                    "PositionJournal.restore_records: запись на позиции "
                    f"{position} — ожидается Mapping (8-полевая "
                    f"огибающая); получено {type(record).__name__}")
            if frozenset(record) != envelope_fields:
                missing = sorted(set(envelope_fields) - set(record))
                unknown = sorted(set(record) - set(envelope_fields))
                raise RestoreRefusedError(
                    "PositionJournal.restore_records: запись на позиции "
                    f"{position} нарушает 8-полевую контрактную "
                    "огибающую (JOURNAL_OWNERSHIP §2): "
                    f"missing={missing} unknown={unknown}")
            record_index = record["record_index"]
            if isinstance(record_index, bool) or \
                    not isinstance(record_index, int):
                raise RestoreRefusedError(
                    "PositionJournal.restore_records: запись на позиции "
                    f"{position}: record_index — ожидается int; получено "
                    f"{record_index!r}")
            if record_index != position:
                raise RestoreRefusedError(
                    "PositionJournal.restore_records: нарушение смежности "
                    "record_index (ожидался строго смежный 0..n-1): "
                    f"позиция {position} несёт record_index="
                    f"{record_index!r}; никакой перенумерации и никакой "
                    "пересортировки (Stage 0 §5; документ 4 §4)")
            if record["kind"] not in D.POSITION_JOURNAL_KINDS:
                raise RestoreRefusedError(
                    "PositionJournal.restore_records: запись на позиции "
                    f"{position}: kind {record['kind']!r} вне закрытого "
                    f"набора {list(D.POSITION_JOURNAL_KINDS)} (валидация "
                    "identical to append)")
            if record["source"] not in D.JOURNAL_SOURCES:
                raise RestoreRefusedError(
                    "PositionJournal.restore_records: запись на позиции "
                    f"{position}: source {record['source']!r} вне "
                    f"закрытого набора {list(D.JOURNAL_SOURCES)}")
            runtime_instance_id = record["runtime_instance_id"]
            if runtime_instance_id is not None and \
                    (not isinstance(runtime_instance_id, str) or
                     not runtime_instance_id):
                raise RestoreRefusedError(
                    "PositionJournal.restore_records: запись на позиции "
                    f"{position}: runtime_instance_id — ожидается "
                    "непустая строка или None (None-семантика append "
                    f"сохранена); получено {runtime_instance_id!r}")
            event_time = record["event_time"]
            if event_time is not None and \
                    (not isinstance(event_time, str) or not event_time):
                raise RestoreRefusedError(
                    "PositionJournal.restore_records: запись на позиции "
                    f"{position}: event_time — ожидается непустая строка "
                    f"(verbatim, V-9=B) или None; получено {event_time!r}")
            processing_timestamp = record["processing_timestamp"]
            if processing_timestamp is not None and \
                    (not isinstance(processing_timestamp, str) or
                     not processing_timestamp):
                raise RestoreRefusedError(
                    "PositionJournal.restore_records: запись на позиции "
                    f"{position}: processing_timestamp — ожидается "
                    "непустая строка (метка владельца, V-9=B) или None; "
                    f"получено {processing_timestamp!r}")
            if not isinstance(record["payload"], Mapping):
                raise RestoreRefusedError(
                    "PositionJournal.restore_records: запись на позиции "
                    f"{position}: payload — ожидается Mapping (полный "
                    "as_dict() перехода/наблюдения)")
            actual_sha = canonical_sha256(jsonable_copy(
                record_identity_payload(record)))
            if record["record_sha256"] != actual_sha:
                raise RestoreDigestError(
                    "PositionJournal.restore_records: запись на позиции "
                    f"{position} (record_index={record_index}): "
                    "record_sha256 не соответствует пересчёту по формуле "
                    f"слоя (пересчитано {actual_sha!r}, в записи "
                    f"{record['record_sha256']!r}) — подмена payload/"
                    "значений; исходное значение не подменяется "
                    "пересчитанным (документ 4 §4; R-01/R-03)")
            validated.append(record)
        if expected_digest is not None:
            would_be = canonical_sha256([
                jsonable_copy(record_identity_payload(record))
                for record in validated])
            if would_be != expected_digest:
                raise RestoreDigestError(
                    "PositionJournal.restore_records: expected_digest не "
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
                    "PositionJournal.restore_records: digest() журнала "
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
# Наследуют PositionStateError — семантика журнального словаря
# «отказ/дефект журнала при восстановлении, fail-closed (PD-13)».)

class RestoreRefusedError(PositionStateError):
    """Restore-контракт C-1 (документ 4 §4): отказ восстановления.

    Возникает ТОЛЬКО в restore_records: непустой журнал; вход не
    материализуется в последовательность; нарушение 8-полевой
    контрактной огибающей; kind/source вне закрытых словарей;
    несмежный record_index; некорректные типы полей. Никакого
    частичного применения: состояние журнала не меняется."""


class RestoreDigestError(PositionStateError):
    """Restore-контракт C-1 (документ 4 §4): digest-отказ восстановления.

    Возникает ТОЛЬКО в restore_records: record_sha256 записи не
    сходится с пересчётом по формуле слоя (подмена payload/значений;
    R-01/R-03); expected_digest не сходится с digest()
    восстанавливаемой последовательности (до инъекции) либо с
    digest() журнала (после восстановления). Исходное значение
    record_sha256 НЕ подменяется пересчитанным (verbatim)."""


__all__ = ["PositionJournal", "record_identity_payload"]
