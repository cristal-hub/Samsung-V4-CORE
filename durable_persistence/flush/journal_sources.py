# durable_persistence/flush/journal_sources.py
# SAMSUNG V4 CORE — H7.6 — R4 — READ-ONLY АДАПТЕРЫ ТРЁХ ЖУРНАЛОВ
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Нормативные источники:
#   * H7_6_API_AND_DATA_CONTRACTS.md §3 (документ 4) — JournalSources:
#     read-only адаптеры над журналами (all_records(); НИКАКИХ записей
#     в слои; инверсия зависимостей — слои о H7.6 не знают);
#   * JOURNAL_OWNERSHIP_AND_DATA_MODEL.md §2 — 8-полевая verbatim-
#     огибающая записи журнала;
#   * R4_IMPLEMENTATION_PLAN.md §4.2/§8.1 п.4–7 (0B) — suffix_after
#     вычисляет дельту в ИСХОДНОМ порядке (без сортировки/фильтрации/
#     переупорядочивания); контрактная форма/порядок/границы suffix
#     ОБЯЗАТЕЛЬНО проверяются координатором в PRE-FLIGHT до фазы 1.
#
# Границы: персистентность watermark НЕ реализуется (L-5); приватные
# API слоёв не используются; никаких записей в слои (документ 4 §0.2).

from typing import Mapping, Tuple

from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical import (
    validate_json_value,
)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.immutability import (
    deep_freeze,
    jsonable_copy,
)

__all__ = [
    "RECORD_ENVELOPE_FIELDS",
    "validate_record_envelope",
    "JournalSources",
]

# 8-полевая контрактная огибающая записи (JOURNAL_OWNERSHIP §2; план
# §8.1 п.5). Дополнительных полей не существует; не придумывать.
RECORD_ENVELOPE_FIELDS = (
    "record_index",
    "kind",
    "source",
    "runtime_instance_id",
    "event_time",
    "payload",
    "record_sha256",
    "processing_timestamp",
)


def _is_hex64(value):
    if not isinstance(value, str) or len(value) != 64:
        return False
    return all(ch in "0123456789abcdef" for ch in value)


def validate_record_envelope(record):
    """Контрактная форма ОДНОЙ записи (план §8.1 п.5, 0B): ровно
    8-полевая огибающая JOURNAL_OWNERSHIP §2.

    Нарушение → стандартный ValueError (нарушение предусловия ВЫЗОВА;
    НЕ новый публичный класс R4, закрытая модель док. 4 §6 не
    расширяется — та же семантика «некорректный вызов», что и у Q4).

    Типы (по фактическим журналам-владельцам — virtual_execution/
    virtual_position/audit_ledger append):
      * record_index — int (bool исключён);
      * kind, source — str;
      * runtime_instance_id — str или None (None-семантика слоёв
        сохранена verbatim);
      * event_time — str или None (V-9=B);
      * processing_timestamp — str или None (V-9=B);
      * record_sha256 — hex64-строка слоя (verbatim, НЕ пересчитывается
        R4 — план §7.2);
      * payload — произвольное JSON-значение (проверка H2
        validate_json_value; не-JSON payload отклоняется ДО первой
        записи — иначе verbatim-сегмент был бы невозможен).

    Записи не изменяются и не переупорядочиваются: проверка только
    читает.
    """
    if not isinstance(record, Mapping):
        raise ValueError(
            "record must be a Mapping (8-field journal envelope); got "
            f"{type(record).__name__}")
    keys = frozenset(record)
    expected = frozenset(RECORD_ENVELOPE_FIELDS)
    if keys != expected:
        missing = sorted(expected - keys)
        unknown = sorted(keys - expected)
        raise ValueError(
            "record violates the 8-field journal envelope "
            f"(JOURNAL_OWNERSHIP §2): missing={missing} unknown={unknown}")
    record_index = record["record_index"]
    if isinstance(record_index, bool) or not isinstance(record_index, int):
        raise ValueError(
            f"record_index must be an int; got {record_index!r}")
    for field in ("kind", "source"):
        if not isinstance(record[field], str):
            raise ValueError(
                f"{field} must be a string; got {record[field]!r}")
    for field in ("runtime_instance_id", "event_time",
                  "processing_timestamp"):
        value = record[field]
        if value is not None and not isinstance(value, str):
            raise ValueError(
                f"{field} must be a string or None (verbatim layer "
                f"semantics); got {value!r}")
    if not _is_hex64(record["record_sha256"]):
        raise ValueError(
            "record_sha256 must be a SHA-256 hex64 string owned by the "
            f"layer; got {record['record_sha256']!r}")
    try:
        validate_json_value(record["payload"], "payload")
    except Exception as exc:
        raise ValueError(
            f"payload must be a JSON value (verbatim persistence "
            f"requires deterministic serialization): {exc}") from exc


class JournalSources:
    """Read-only адаптеры трёх журналов (документ 4 §3; план §4.2).

    Источник записей — ТОЛЬКО публичный all_records() журнала.
    Записи передаются координатору verbatim (jsonable_copy разворачивает
    deep-frozen контейнеры слоёв в чистые JSON-структуры БЕЗ изменения
    содержимого и порядка; прецедент H2: canonical_json(jsonable_copy(
    frozen)) == canonical_json(исходных данных)).

    ЛЮБАЯ запись в слои, приватная инъекция, сортировка, фильтрация и
    переинтерпретация ЗАПРЕЩЕНЫ (план §3.3). Персистентность watermark
    не реализуется (L-5).
    """

    def __init__(self, *, pj, ej, aj) -> None:
        """pj/ej/aj — экземпляры PositionJournal/ExecutionJournal/
        AuditJournal (или совместимые read-only double в тестах,
        предоставляющие публичный all_records())."""
        self._journals = {"pj": pj, "ej": ej, "aj": aj}

    def _resolve(self, journal):
        if journal not in self._journals:
            raise ValueError(
                f"journal must be one of 'pj'|'ej'|'aj'; got {journal!r}")
        return self._journals[journal]

    def all_records(self, journal) -> Tuple[Mapping, ...]:
        """Verbatim-копии всех записей журнала (порядок источника;
        публичный all_records())."""
        source = self._resolve(journal)
        records = source.all_records()
        return tuple(jsonable_copy(record) for record in records)

    def suffix_after(self, journal, *, last_confirmed_index
                     ) -> Tuple[Mapping, ...]:
        """Дельта после подтверждённой границы: записи с record_index
        > last_confirmed_index в ИСХОДНОМ порядке (план §4.2).

        Граница -1 (G=1, журнал пуст/не подтверждался) → suffix с
        record_index от 0. Контрактная форма/порядок/границы suffix
        ОБЯЗАТЕЛЬНО проверяются координатором в PRE-FLIGHT VALIDATION
        до фазы 1 (0B; §8.1 п.5–7); suffix_after только вычисляет дельту
        в исходном порядке (без сортировки/переупорядочивания);
        несмежность suffix → SegmentOrderError в pre-flight.
        """
        if isinstance(last_confirmed_index, bool) or \
                not isinstance(last_confirmed_index, int):
            raise ValueError(
                "last_confirmed_index must be an int; got "
                f"{last_confirmed_index!r}")
        records = self.all_records(journal)
        return tuple(
            record for record in records
            if record["record_index"] > last_confirmed_index
        )


def deep_frozen_suffix(records):
    """Фиксация verbatim-suffix (план §8.1 п.4, 0B): независимая
    глубокая копия + deep-freeze — все проверки п.5–7 и все фазы 1–4
    читают записи ТОЛЬКО из snapshot; изменение исходных объектов
    вызова после фиксации не влияет на цикл; изменение самого snapshot
    структурно невозможно (TypeError/AttributeError на любом уровне
    вложенности)."""
    plain = [jsonable_copy(record) for record in records]
    return deep_freeze(plain)
