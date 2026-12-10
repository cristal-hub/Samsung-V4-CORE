# durable_persistence/recovery/ack_chain.py
# SAMSUNG V4 CORE — H7.6 — R5 — ГЕЙТ N2: ПОЛНАЯ НЕПРЕРЫВНОСТЬ
# ACK-ЦЕПОЧКИ 1..K + НОРМАТИВНЫЙ КАНДИДАТ ЧАСТИЧНОГО ACK N-07(в)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Нормативные источники:
#   * документ 2 §7 N2 — ack-файлы образуют непрерывную серию 1..K;
#     каждый parse + schema; ack_index == flush_generation == G;
#     prev_ack_sha256 == ack_content_sha256(G−1); G=1 → prev == null;
#     разрыв/ветвление/hash-несовпадение → H76-B-33N;
#   * документ 2 §1.2/§8 N-07(в); документ 3 §3.2.1 — частичный ACK
#     (утрачен исключительно финальный `\n`) принимается ТОЛЬКО при
#     полном каскаде N2–N6; иначе H76-B-33N;
#   * план §7.3 п.3 (ISSUE B, R5-0A) — РЕШЕНИЕ R5: строгий парсер
#     R4-A НЕ ослабляется и НЕ обходится; специальный путь = проверка
#     нормативной формы кандидата (bytes, UTF-8, без финального `\n`,
#     без внутренних `\n`) + зонд РОВНО существующим строгим парсером
#     parse_canonical_bytes(raw + b"\n"); в R5-поставке выполняется
#     N2–N4-часть каскада, терминальное принятие — полный протокол
#     после R6/R7; любой отказ → H76-B-33N → BLOCKED;
#   * документ 2 §3 — ack_content_sha256 = canonical_sha256
#     (canonical-представление документа; без самоссылки);
#   * план §6.1 Шаг 1, §6.5 (переиспользование), §15 (карта отказов).
#
# Переиспользование: parse_canonical_bytes (R4 serialization),
# validate_ack_schema (R4-A schemas), canonical_sha256 (H2),
# ack_name/ensure_component_directory (R4 boundaries).
#
# Границы: ТОЛЬКО чтение; никаких новых исключений/H76-кодов; никаких
# правок ACK на диске (ни дописывания `\n`, ни перезаписи, ни удаления
# — документ 2 §9; ТЗ §15). Атрибуты recovery_case_ids/
# recovery_progress на экземплярах исключений — ВНУТРЕННЯЯ маркировка
# для классификации/счётчиков отчёта R5; классы и коды закрытой модели
# ошибок не расширяются.

import os
from dataclasses import dataclass
from typing import Optional, Tuple

from durable_persistence.storage.format_manifest import ACKS_DIRNAME
from durable_persistence.flush.boundaries import (
    ack_name,
    ensure_component_directory,
)
from durable_persistence.flush.serialization import parse_canonical_bytes
from durable_persistence.flush.schemas import validate_ack_schema
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical import (
    canonical_sha256,
)
from durable_persistence.recovery.errors import (
    ChainBranchError,
    ChainCorruptionError,
    ChainGapError,
    PersistenceError,
)
from durable_persistence.recovery.results import GateCounters

__all__ = ["PartialAckProbe", "AckChainResult", "verify_ack_chain",
           "probe_partial_ack_document"]


def _case_error(error_class, message, case_ids):
    """Исключение ЗАКРЫТОЙ модели с внутренней маркировкой случая
    N-01…N-17 (документ 2 §8) для классификации отчёта R5; класс и
    код закрытой модели НЕ расширяются."""
    exc = error_class(message)
    exc.recovery_case_ids = tuple(case_ids)
    return exc


@dataclass(frozen=True)
class PartialAckProbe:
    """Нормативный кандидат частичного ACK (план §7.3; N-07(в)).

    generation — поколение кандидата (подтверждённая цепочка
    заканчивается на generation−1); document — документ, разобранный
    РОВНО строгим парсером R4-A из дополненной формы raw + b"\\n";
    content_hash — canonical_sha256 документа (совпадает с хешем
    полной канонической формы — документ 2 §3).
    """

    generation: int
    document: dict
    content_hash: str


@dataclass(frozen=True)
class AckChainResult:
    """Результат гейта N2 (план §6.1 Шаг 1).

    documents — подтверждённые ack-документы поколений 1..K
    (по возрастанию); content_hashes — canonical content hashes тех же
    поколений; confirmed_generation — K (последнее ПОДТВЕРЖДЁННОЕ
    поколение; 0 — цепочка пуста); candidate — кандидат N-07(в)
    поколения K+1 (strict parse обычным путём невозможен, нормативная
    частичная форма подтверждена зондом) либо None; tail_ack_names —
    имена ack-файлов за кандидатом (неподтверждённые артефакты хвоста).
    """

    documents: Tuple[dict, ...]
    content_hashes: Tuple[str, ...]
    confirmed_generation: int
    candidate: Optional[PartialAckProbe]
    tail_ack_names: Tuple[str, ...]


def _read_bytes(path):
    with open(path, "rb") as handle:
        return handle.read()


def probe_partial_ack_document(raw):
    """Нормативный зонд частичной формы ACK (план §7.3 п.3 п.2).

    Проверяет РОВНО нормативное условие кандидата N-07(в):
      * raw — bytes/bytearray;
      * декодируется UTF-8;
      * НЕ заканчивается `\\n` (иначе это не частичная форма, а
        обычный — уже отказавший — файл);
      * не содержит внутренних `\\n` (каноническая форма — одна
        строка);
      * parse_canonical_bytes(raw + b"\\n") УСПЕШЕН — РОВНО тот же
        строгий парсер R4-A над дополненной формой: успех возможен
        ТОЛЬКО если тело — байт-в-байт точная H2-каноническая форма
        документа (никакая более слабая канонизация не вводится, ни
        один байт содержимого не прощается; ТЗ §9 п.4: «Не использовать
        другой, более слабый JSON parser как замену R4»).

    Любое отклонение → ChainCorruptionError (H76-B-33N; документ 2
    §8 N-07(б): частичный/невалидный ack → BLOCKED).
    """
    if not isinstance(raw, (bytes, bytearray)):
        raise _case_error(
            ChainCorruptionError,
            "ack artifact bytes must be bytes; got "
            f"{type(raw).__name__} (H76-B-33N)", ("N-07",))
    try:
        text = bytes(raw).decode("utf-8")
    except UnicodeDecodeError as exc:
        raise _case_error(
            ChainCorruptionError,
            "ack artifact is not valid UTF-8; the normative partial-ACK "
            f"candidate form does not hold (H76-B-33N): {exc}",
            ("N-07",)) from exc
    if text.endswith("\n"):
        raise _case_error(
            ChainCorruptionError,
            "ack artifact ends with '\\n' but failed the strict "
            "canonical parse; the normative partial-ACK candidate form "
            "(exact canonical body minus the final '\\n') does not "
            "hold (H76-B-33N)", ("N-07",))
    if "\n" in text:
        raise _case_error(
            ChainCorruptionError,
            "ack artifact contains an embedded newline; the normative "
            "partial-ACK candidate form does not hold (H76-B-33N)",
            ("N-07",))
    if not text.strip():
        raise _case_error(
            ChainCorruptionError,
            "ack artifact body is empty; the normative partial-ACK "
            "candidate form does not hold (H76-B-33N)", ("N-07",))
    try:
        document = parse_canonical_bytes(bytes(raw) + b"\n")
    except ValueError as exc:
        raise _case_error(
            ChainCorruptionError,
            "ack artifact does not parse as the exact H2 canonical "
            "encoding even after restoring the final '\\n'; the "
            "normative partial-ACK candidate form does not hold and "
            f"the strict R4-A parser is not weakened (H76-B-33N): "
            f"{exc}", ("N-07",)) from exc
    return document


def verify_ack_chain(root_path, ack_indices):
    """Гейт N2: полная непрерывность ACK-цепочки 1..K (план §6.1
    Шаг 1; документ 2 §7 N2).

    ack_indices — поколения всех ack-файлов по инвентарю N0
    (ack_names). Обход G = 1, 2, …:

    * файл отсутствует → обход остановлен: K = G−1; если существуют
      ack-файлы с индексами ≥ G — разрыв серии → ChainGapError
      (H76-B-33N; N-11);
    * строгий parse отказал → зонд нормативной частичной формы §7.3:
      кандидат N-07(в) (валидация закрытой схемы + prev-связь — часть
      каскада) либо ChainCorruptionError (H76-B-33N);
    * validate_ack_schema(expected_generation=G) отказал →
      ChainCorruptionError (H76-B-33N; N-10);
    * prev_ack_sha256 != ack_content_sha256(G−1) → ChainCorruptionError
      (H76-B-33N; N-10; для G=1 null фиксирует схема);
    * ветвление (два файла одного G) структурно невозможно
      (детерминированные имена, write-once) — проверка состава
      индексов сохранена как defense-in-depth → ChainBranchError
      (H76-B-33N; N-12).

    Возвращает AckChainResult. ТОЛЬКО чтение. Частичный прогресс
    (число проверенных ack) прикрепляется к исключению
    (recovery_progress) для честных счётчиков BLOCKED-отчёта.
    """
    indices = tuple(ack_indices)
    if len(set(indices)) != len(indices):
        raise _case_error(
            ChainBranchError,
            "ack chain branching detected: duplicate generation index "
            f"in the acks inventory: {sorted(indices)} (H76-B-33N; "
            "N-12; deterministic write-once names make two files of one "
            "generation structurally impossible — presence of "
            "duplicates is external interference, L-14)", ("N-12",))

    acks_dir = ensure_component_directory(root_path, ACKS_DIRNAME)
    documents = []
    content_hashes = []
    candidate = None
    generation = 1
    try:
        while True:
            path = os.path.join(acks_dir, ack_name(generation))
            if not os.path.isfile(path):
                break
            raw = _read_bytes(path)
            try:
                document = parse_canonical_bytes(raw)
                content_hash = canonical_sha256(document)
            except ValueError:
                document = probe_partial_ack_document(raw)
                content_hash = canonical_sha256(document)
                candidate = PartialAckProbe(
                    generation=generation,
                    document=document,
                    content_hash=content_hash,
                )
            try:
                validate_ack_schema(document,
                                    expected_generation=generation)
            except ValueError as exc:
                raise _case_error(
                    ChainCorruptionError,
                    f"ack {ack_name(generation)} violates the closed "
                    f"ack v1 schema: {exc} (H76-B-33N)",
                    ("N-10",)) from exc
            if generation > 1 and \
                    document["prev_ack_sha256"] != content_hashes[-1]:
                raise _case_error(
                    ChainCorruptionError,
                    f"ack {ack_name(generation)} prev_ack_sha256 does "
                    "not match the canonical content hash of "
                    f"{ack_name(generation - 1)}: declared "
                    f"{document['prev_ack_sha256']!r}, expected "
                    f"{content_hashes[-1]!r} (H76-B-33N)", ("N-10",))
            if candidate is not None:
                break
            documents.append(document)
            content_hashes.append(content_hash)
            generation += 1
    except PersistenceError as exc:
        if not hasattr(exc, "recovery_progress"):
            exc.recovery_progress = GateCounters(
                acks_checked=len(documents), metadata_checked=0,
                segments_checked=0)
        raise

    confirmed_generation = generation - 1
    if candidate is not None:
        confirmed_generation = candidate.generation - 1

    # Разрыв серии: подтверждённая цепочка остановилась на G при
    # существующих ack-файлах с индексами ≥ G (N-11).
    stop = confirmed_generation + 1
    tail_ack_names: Tuple[str, ...] = ()
    later = [index for index in indices if index >= stop]
    if later and candidate is None:
        raise _case_error(
            ChainGapError,
            "ack chain gap: "
            f"{ack_name(stop)} is missing while ack files exist for "
            f"generations {sorted(later)} (H76-B-33N; N-11; full "
            "continuity 1..K — gate N2, R5)", ("N-11",))
    if candidate is not None:
        # ack-файлы ЗА кандидатом (поколения > кандидата):
        # неподтверждённые артефакты хвоста (B-31N-класс; разбор —
        # инвентарь хвоста, решение — гейты N4/§7 и владелец).
        tail_ack_names = tuple(
            ack_name(index) for index in sorted(
                index for index in indices
                if index > candidate.generation))
    return AckChainResult(
        documents=tuple(documents),
        content_hashes=tuple(content_hashes),
        confirmed_generation=confirmed_generation,
        candidate=candidate,
        tail_ack_names=tail_ack_names,
    )
