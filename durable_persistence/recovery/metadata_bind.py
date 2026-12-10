# durable_persistence/recovery/metadata_bind.py
# SAMSUNG V4 CORE — H7.6 — R5 — ГЕЙТ N3: METADATA-BIND
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Нормативные источники:
#   * документ 2 §7 N3 — для каждого ack(G): metadata-<G>.json
#     существует; canonical content hash == metadata_content_sha256;
#     metadata.flush_generation == G; metadata.prev_metadata_sha256 ==
#     hash(metadata G−1) (G=1 → null); metadata отсутствует →
#     H76-B-32N; hash/несогласованность поколений → H76-B-33N;
#   * документ 2 §2 — metadata — МАНИФЕСТ, НЕ подтверждение;
#   * план §6.1 Шаг 2 (cross-check confirmed_boundary ↔ metadata),
#     §6.4 (классификация ссылок), §7.3 п.3 (каскад кандидата N-07(в):
#     ЛЮБОЙ отказ каскада → H76-B-33N), §6.5 (переиспользование).
#
# Переиспользование: parse_canonical_bytes (R4-A),
# validate_metadata_schema (R4-A schemas), canonical_sha256 (H2),
# metadata_name/METADATA_NAME_PATTERN (R4 boundaries).
#
# Границы: ТОЛЬКО чтение; никаких собственных реализаций
# canonical JSON/схем/хеширования (ТЗ §10); metadata никогда не
# является подтверждением.

import os

from durable_persistence.storage.format_manifest import METADATA_DIRNAME
from durable_persistence.flush.boundaries import (
    JOURNAL_KEYS,
    metadata_name,
)
from durable_persistence.flush.serialization import parse_canonical_bytes
from durable_persistence.flush.schemas import validate_metadata_schema
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical import (
    canonical_sha256,
)
from durable_persistence.recovery.errors import PersistenceError
from durable_persistence.recovery.results import GateCounters

__all__ = ["verify_metadata_bind", "verify_candidate_bind"]


def _case_error(error_class, message, case_ids):
    """Исключение закрытой модели с внутренней маркировкой случая
    N-01…N-17 (документ 2 §8); класс/код закрытой модели не
    расширяются."""
    exc = error_class(message)
    exc.recovery_case_ids = tuple(case_ids)
    return exc


def _read_bytes(path):
    with open(path, "rb") as handle:
        return handle.read()


def _verify_single(root_path, generation, ack_document,
                   previous_metadata, previous_ack_document, *,
                   cascade_mode):
    """Полная N3-проверка одного поколения G.

    cascade_mode=False (подтверждённая цепочка): metadata отсутствует →
    ConfirmedArtifactMissingError (H76-B-32N; N-13); остальные отказы →
    ChainCorruptionError (H76-B-33N).

    cascade_mode=True (каскад кандидата N-07(в), план §7.3 п.3 п.3):
    ЛЮБОЙ отказ каскада → ChainCorruptionError (H76-B-33N; документ 2
    §1.2/§8 N-07(в): «любой отказ каскада → H76-B-33N → BLOCKED»).
    """
    from durable_persistence.recovery.errors import (
        ChainCorruptionError,
        ConfirmedArtifactMissingError,
    )

    metadata_dir = os.path.join(root_path, METADATA_DIRNAME)
    path = os.path.join(metadata_dir, metadata_name(generation))
    if not os.path.isfile(path):
        if cascade_mode:
            raise ChainCorruptionError(
                "N-07(в) cascade refused: metadata "
                f"{metadata_name(generation)} bound by the partial-ACK "
                "candidate is missing (document 2 §1.2/§8 N-07(в): any "
                "cascade failure → H76-B-33N)")
        raise _case_error(
            ConfirmedArtifactMissingError,
            f"confirmed metadata {metadata_name(generation)} referenced "
            f"by ack-{generation:06d}.json is missing: {path!r} "
            "(H76-B-32N; N-13; the confirmed chain does not resolve)",
            ("N-13",))
    try:
        raw = _read_bytes(path)
    except OSError as exc:
        raise ChainCorruptionError(
            f"metadata {metadata_name(generation)} read failed "
            f"(H76-B-33N): {exc}") from exc
    try:
        document = parse_canonical_bytes(raw)
    except ValueError as exc:
        raise ChainCorruptionError(
            f"metadata {metadata_name(generation)} does not parse as "
            f"strict canonical JSON (H76-B-33N): {exc}") from exc
    try:
        validate_metadata_schema(document)
    except ValueError as exc:
        raise ChainCorruptionError(
            f"metadata {metadata_name(generation)} violates the closed "
            f"metadata v1 schema (H76-B-33N): {exc}") from exc
    if document.get("flush_generation") != generation:
        raise ChainCorruptionError(
            f"metadata {metadata_name(generation)} declares "
            f"flush_generation={document.get('flush_generation')!r}; "
            f"expected {generation} (H76-B-33N)")
    actual_hash = canonical_sha256(document)
    if actual_hash != ack_document["metadata_content_sha256"]:
        raise _case_error(
            ChainCorruptionError,
            f"metadata {metadata_name(generation)} canonical content "
            "hash does not match the ack bind: "
            f"ack metadata_content_sha256="
            f"{ack_document['metadata_content_sha256']!r}, actual "
            f"{actual_hash!r} (H76-B-33N; N-14)", ("N-14",))
    prev_link = document["prev_metadata_sha256"]
    if generation == 1:
        if prev_link is not None:
            raise ChainCorruptionError(
                "metadata prev_metadata_sha256 must be null at G=1; "
                f"got {prev_link!r} (H76-B-33N)")
    else:
        if previous_metadata is None:
            raise ChainCorruptionError(
                "internal: previous metadata document is required at "
                f"G={generation} (H76-B-33N)")
        actual_prev_hash = canonical_sha256(previous_metadata)
        if prev_link != actual_prev_hash:
            raise ChainCorruptionError(
                f"metadata {metadata_name(generation)} "
                "prev_metadata_sha256 does not match the canonical "
                f"content hash of {metadata_name(generation - 1)}: "
                f"declared {prev_link!r}, actual {actual_prev_hash!r} "
                "(H76-B-33N)")

    # Cross-check confirmed_boundary ack(G) ↔ metadata(G) (план §6.1
    # Шаг 2; противоречие границ — подмена → H76-B-33N).
    boundary = ack_document["confirmed_boundary"]
    journals = document["journals"]
    for key in JOURNAL_KEYS:
        ack_entry = boundary[key]
        meta_entry = journals[key]
        if ack_entry["last_record_index"] != \
                meta_entry["last_record_index"]:
            raise ChainCorruptionError(
                f"confirmed_boundary[{key!r}].last_record_index "
                f"disagrees with metadata {metadata_name(generation)} "
                f"journals.{key}: "
                f"{ack_entry['last_record_index']!r} != "
                f"{meta_entry['last_record_index']!r} (H76-B-33N)")
        if ack_entry["last_segment_digest"] != \
                meta_entry["last_segment_digest"]:
            raise ChainCorruptionError(
                f"confirmed_boundary[{key!r}].last_segment_digest "
                f"disagrees with metadata {metadata_name(generation)} "
                f"journals.{key} (H76-B-33N)")
        segments = meta_entry["segments"]
        if segments:
            expected_name = segments[0]["segment_name"]
        elif generation == 1:
            expected_name = None
        else:
            expected_name = \
                previous_ack_document["confirmed_boundary"][key][
                    "last_segment_name"]
        if ack_entry["last_segment_name"] != expected_name:
            raise ChainCorruptionError(
                f"confirmed_boundary[{key!r}].last_segment_name "
                f"disagrees with metadata {metadata_name(generation)} "
                f"journals.{key} segments / carry-forward "
                f"(ack-{generation - 1:06d}): "
                f"{ack_entry['last_segment_name']!r} != "
                f"{expected_name!r} (H76-B-33N)")
    return document


def verify_metadata_bind(root_path, ack_documents):
    """Гейт N3 для подтверждённой цепочки 1..K (план §6.1 Шаг 2).

    ack_documents — ack-документы поколений 1..K по возрастанию
    (результат гейта N2). Возвращает кортеж metadata-документов тех же
    поколений. ТОЛЬКО чтение.
    """
    documents = []
    previous_metadata = None
    try:
        for position, ack_document in enumerate(ack_documents):
            generation = position + 1
            previous_ack = ack_documents[position - 1] if generation > 1 \
                else None
            document = _verify_single(
                root_path, generation, ack_document,
                previous_metadata, previous_ack, cascade_mode=False)
            documents.append(document)
            previous_metadata = document
    except PersistenceError as exc:
        if not hasattr(exc, "recovery_progress"):
            exc.recovery_progress = GateCounters(
                acks_checked=len(ack_documents),
                metadata_checked=len(documents), segments_checked=0)
        raise
    return tuple(documents)


def verify_candidate_bind(root_path, candidate_document, *,
                          previous_metadata, previous_ack_document):
    """N3-часть каскада кандидата N-07(в) (план §7.3 п.3 п.3).

    bind metadata(G) под частичный ACK кандидата: ЛЮБОЙ отказ →
    ChainCorruptionError (H76-B-33N; документ 2 §1.2/§8 N-07(в)).
    previous_metadata — metadata(G−1) подтверждённой цепочки (результат
    verify_metadata_bind; None при G=1); previous_ack_document —
    ack(G−1) подтверждённой цепочки (cross-check carry-forward имён;
    None при G=1). Каскад проверяет РОВНО те же связи, что и полный
    протокол: prev_metadata_sha256 == hash(metadata(G−1)) и границы
    против carry-forward ack(G−1). Возвращает metadata-документ
    поколения кандидата. ТОЛЬКО чтение.
    """
    generation = candidate_document["ack_index"]
    return _verify_single(
        root_path, generation, candidate_document,
        previous_metadata, previous_ack_document, cascade_mode=True)
