# audit_ledger/reconcile.py
# SAMSUNG V4 — STAGE H.7.4 IMPLEMENTATION. Group E — СВЕРКА DIGEST
# СЛОЙ-ЖУРНАЛОВ (HASH_CHAIN_AND_INTEGRITY_H7_4 §6; N-10; DC-9 [ФАКТ]
# «расхождение — аудит-инцидент»; OD-8/OD-9/OD-10).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# ОБЯЗАТЕЛЬНЫЕ СВОЙСТВА (HASH_CHAIN §6.1):
#   1. Ожидаемый digest пересчитывается Ledger'ом РОВНО по контрактной
#      композиции digest() ИСТОЧНИКА по verbatim-записям, хранённым в
#      AuditRecord.payload, bit-for-bit в порядке chain. Применение
#      проекции P-ID к этой сверке ЗАПРЕЩЕНО (корректировка PHASE 1.1
#      №1 п.4 — проверка источника идёт по контракту источника).
#   2. Атрибуция источника слою — ЗАКРЫТАЯ детерминированная процедура
#      (без «догадок»): (а) имя публичного класса РЕАЛЬНОГО журнала
#      принятого пакета [ФАКТ PUBLIC_API §4: glue передаёт РЕАЛЬНЫЕ
#      журналы ReaderJournal/SignalJournal/RiskJournal/PositionJournal];
#      (б) для контролируемых источников вне реестра имён — закрытые
#      структурные профили записей. Смешанные/неатрибутируемые наборы
#      записей → AuditInputError (fail-closed, ноль эффектов).
#   3. Порядок сверки: доингест хвоста → полнота (count) → digest
#      (HASH_CHAIN §6.1 шаги 1–3).
#   4. Расхождение — LEDGER-инцидент; никакого «тихого исправления» ни
#      в одну сторону (AL-TF-02/AL-TF-20).
#
# Только stdlib + принятая база H.2 (validators).

from __future__ import annotations

from types import MappingProxyType
from typing import Any, Iterable, Mapping, Optional

from validators.canonical import canonical_sha256
from validators.immutability import jsonable_copy

from . import dictionaries as D
from .errors import AuditInputError

# Публичные имена классов РЕАЛЬНЫХ журналов принятых пакетов
# (PUBLIC_API §4: «glue передаёт РЕАЛЬНЫЕ журналы принятых пакетов
# (ReaderJournal/SignalJournal/RiskJournal/PositionJournal)»).
# Распознавание — по публичному имени типа (структурный факт, БЕЗ
# импорта классов слоя — N-11/AL-16-граница импортов). Расширение
# реестра (новый слой) — отдельное решение владельца (N-20).
# STAGE 1 EI-12 (OWNER_RATIFICATION_RECORD §2: выбор A — добавить
# ExecutionJournal в закрытый реестр): "ExecutionJournal" → слой
# EXECUTION. Ратифицированный отказ от структурной атрибуции EXECUTION
# ВНЕ реестра имён сохранён: fallback-путь по записям для EXECUTION
# НЕ расширялся (см. infer_source_layer — OI-1, Вариант A).
REAL_JOURNAL_CLASS_NAMES: Mapping[str, str] = MappingProxyType({
    "ReaderJournal": D.LAYER_DECISION_STREAM,
    "SignalJournal": D.LAYER_SIGNAL,
    "RiskJournal": D.LAYER_RISK,
    "PositionJournal": D.LAYER_POSITION,
    "ExecutionJournal": D.LAYER_EXECUTION,
})


def record_identity_for_digest(layer: str, record: Mapping) -> Mapping:
    """Identity-форма ОДНОЙ записи для пересчёта ожидаемого digest —
    РОВНО контрактная композиция digest() ИСТОЧНИКА (HASH_CHAIN §6.1,
    таблица; БЕЗ проекции P-ID):
      full-minus-label (Reader/Signal/Risk) — ПОЛНАЯ запись минус ключ
        processing_timestamp: record_sha256 ВХОДИТ, event_time ВХОДИТ
        [ФАКТ decision_stream/signal_interpretation/risk_gate
        record_identity_payload];
      position six-field — ЯВНАЯ 6-полевая форма {record_index, kind,
        source, runtime_instance_id, event_time, payload}:
        record_sha256 НЕ входит, event_time ВХОДИТ, payload VERBATIM —
        включая вложенную метку уровня перехода [ФАКТ virtual_position/
        journal.py:40-53,149-159]."""
    composition = D.LAYER_DIGEST_COMPOSITION[layer]
    record_json = jsonable_copy(dict(record))
    if composition == D.DIGEST_COMPOSITION_FULL_MINUS_LABEL:
        identity = dict(record_json)
        identity.pop("processing_timestamp", None)
        return identity
    return {
        "record_index": record_json["record_index"],
        "kind": record_json["kind"],
        "source": record_json["source"],
        "runtime_instance_id": record_json["runtime_instance_id"],
        "event_time": record_json["event_time"],
        "payload": record_json["payload"],
    }


def expected_layer_digest(layer: str,
                          records: Iterable[Mapping]) -> str:
    """Ожидаемый digest слоя: canonical_sha256(список identity-форм
    записей В ЗАДАННОМ порядке) — порядок chain (bit-for-bit; расхождение
    порядка доставки выявляется как MISMATCH_DIGEST — IDEMPOTENCY §3
    №3). Записи — verbatim payload-копии AuditRecord из chain."""
    return canonical_sha256([
        record_identity_for_digest(layer, record) for record in records])


def _classify_record(record: Mapping) -> Optional[str]:
    """Классификация ОДНОЙ записи по закрытым структурным профилям
    принятых журналов (six-field: source+event_time; four-field: без
    них; kind-наборы слоёв [ФАКТ журналов]). None — не классифицируется."""
    record_json = jsonable_copy(dict(record))
    kind = record_json.get("kind")
    if not isinstance(kind, str):
        return None
    six_field = "source" in record_json and "event_time" in record_json
    if six_field:
        if kind in D.LAYER_RECORD_KINDS[D.LAYER_DECISION_STREAM]:
            return D.LAYER_DECISION_STREAM
        if kind in D.LAYER_RECORD_KINDS[D.LAYER_POSITION]:
            return D.LAYER_POSITION
        return None
    if kind in ("signal", "interpreter_evaluation_error"):
        return D.LAYER_SIGNAL
    if kind in ("verdict", "risk_gate_integrity_violation",
                "risk_gate_evaluation_error"):
        return D.LAYER_RISK
    # four-field reset/reset_repeat структурно совпадают у SIGNAL и
    # RISK [ФАКТ журналов] — по записям НЕатрибутируемо; атрибуция
    # возможна только по публичному имени класса реального журнала.
    return None


def infer_source_layer(source: Any,
                       records: Iterable[Mapping]) -> str:
    """ЗАКРЫТАЯ детерминированная атрибуция источника сверки слою
    AUDIT_LAYERS (без «догадок» — AUDIT_RECORD_MODEL §4 п.2 «Ledger не
    догадывается»):

      1. Публичное имя типа РЕАЛЬНОГО журнала принятого пакета
         (ReaderJournal/SignalJournal/RiskJournal/PositionJournal —
         PUBLIC_API §4) → слой по закрытому реестру имён.
      2. Иначе — закрытая структурная классификация КАЖДОЙ записи;
         ВСЕ записи обязаны классифицироваться РОВНО одним слоем
         (смешанные наборы → AuditInputError).

      Пустой набор записей атрибутируется ТОЛЬКО по п.1 (пустые записи
      профиля не несут; для источника вне реестра имён вызов дефектен —
      retryable AuditInputError, ноль эффектов).

      H.6 DecisionJournal НЕ является слоем AUDIT_LAYERS и по записям
      (нет per-record record_sha256 [ФАКТ]) не классифицируется —
      digest-only сверка выполняется reconcile_digest_only (OD-10).
    """
    records = tuple(records)
    class_layer = REAL_JOURNAL_CLASS_NAMES.get(type(source).__name__)
    if class_layer is not None:
        # Согласованность семейства форм (грубая дефект конфигурации):
        # six-field имена требуют формы с source+event_time у всех
        # записей; four-field — без них.
        if class_layer == D.LAYER_EXECUTION:
            # STAGE 1 — OI-1 (Вариант A, принято решение владельца;
            # исполнение ратифицированного EI-12): per-record проверка
            # согласованности для слоя EXECUTION выполняется ПРЯМОЙ
            # проверкой формы записи (kind ∈ LAYER_RECORD_KINDS[EXECUTION]
            # + SIX_FIELD-конверт source+event_time) ВМЕСТО вызова
            # _classify_record — который знает ТОЛЬКО kind-наборы
            # DECISION_STREAM/POSITION/SIGNAL/RISK и для EXECUTION-записей
            # возвращал бы None → AuditInputError на КАЖДОЙ записи.
            # _classify_record НЕ расширяется; fallback-путь ниже НЕ
            # расширяется → структурная атрибуция EXECUTION вне реестра
            # имён остаётся невозможной (ратифицированный отказ EI-12
            # сохранён дословно); поведение 4 принятых слоёв — побитово
            # неизменно. Неизвестный класс с EXECUTION-kind-записями
            # по-прежнему отклоняется (fail-closed).
            execution_kinds = D.LAYER_RECORD_KINDS[D.LAYER_EXECUTION]
            for record in records:
                record_json = jsonable_copy(dict(record))
                kind = record_json.get("kind")
                six_field = ("source" in record_json and
                             "event_time" in record_json)
                if not isinstance(kind, str) or \
                        kind not in execution_kinds or not six_field:
                    raise AuditInputError(
                        "запись источника "
                        f"{type(source).__name__} не соответствует "
                        f"структурному профилю слоя {class_layer} "
                        f"(kind={record.get('kind')!r}) — дефект "
                        "вызова; fail-closed")
            return class_layer
        for record in records:
            classified = _classify_record(record)
            if classified is None:
                raise AuditInputError(
                    "запись источника "
                    f"{type(source).__name__} не соответствует структурному "
                    f"профилю слоя {class_layer} (kind="
                    f"{record.get('kind')!r}) — дефект вызова; fail-closed")
        return class_layer
    if not records:
        raise AuditInputError(
            "источник сверки неатрибутируем: пустой набор записей "
            "источника вне реестра имён реальных журналов "
            f"{sorted(REAL_JOURNAL_CLASS_NAMES)} (закрытый реестр — "
            "N-20); ожидается реальный журнал слоя или контролируемый "
            "источник с классифицируемыми записями")
    classified = {_classify_record(record) for record in records}
    if None in classified:
        raise AuditInputError(
            "источник сверки неатрибутируем: часть записей не "
            "соответствует структурным профилям принятых журналов "
            "(напр., записи без per-record record_sha256 — H.6 "
            "DecisionJournal не является слоем; digest-only — "
            "reconcile_digest_only)")
    if len(classified) > 1:
        raise AuditInputError(
            "источник сверки неатрибутируем: смешанный набор записей "
            f"нескольких слоёв {sorted(classified)} — РОВНО один слой "
            "требуется (AL-TF-04: неверная атрибуция записи слою "
            "невозможна)")
    return classified.pop()


__all__ = [
    "REAL_JOURNAL_CLASS_NAMES",
    "record_identity_for_digest",
    "expected_layer_digest",
    "infer_source_layer",
]
