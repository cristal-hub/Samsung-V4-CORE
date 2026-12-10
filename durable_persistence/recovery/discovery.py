# durable_persistence/recovery/discovery.py
# SAMSUNG V4 CORE — H7.6 — R5 — READ-ONLY DISCOVERY (ГЕЙТЫ N0/N1)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Нормативные источники:
#   * MODE_N_ACK_AND_METADATA_PROTOCOL.md §1.2 (документ 2) — закрытый
#     перечень допустимых шаблонов имён; ЛЮБОЙ другой файл/имя в
#     дерево-зоне (включая *.tmp/*.bak/~ и witness-подобные) —
#     неизвестный артефакт → UnknownArtifactError (H76-B-28N);
#     повреждённый incident record → предупреждение, НЕ BLOCKED
#     (Correction A-3; документ 5 §9.1 п.3);
#   * документ 2 §7 N0/N1 — формат/профиль/версии; witness-артефакт →
#     H76-B-28N; intent RECOVER_EXISTING обязателен (C-9);
#   * документ 2 §4/OD-NEW-1 — голова ACK по позиции ack-цепочки;
#   * документ 5 §3 Шаги 0–2; план §5 (discovery), §16.3 (модуль),
#     §6.5 (переиспользование), §13 (снимки — только имена в N0–N4).
#
# Переиспользование (план §6.5 — запрет дублирования):
#   * discover_storage (R3) — паспорт/reparse-граница/раскладка;
#   * ACK_NAME_PATTERN/METADATA_NAME_PATTERN/SEGMENT_NAME_PATTERN,
#     list_segment_names (R4 boundaries) — закрытые шаблоны имён;
#   * parse_canonical_bytes (R4-A) — строгий парс incident records
#     (только диагностика повреждения; вне verify-гейтов — A-3).
#
# Границы: ТОЛЬКО чтение (ни одной записи/удаления/переименования);
# порядок — только по именам/поколениям (B-2); снимки — только
# распознавание имён, содержимое НЕ читается и НЕ проверяется
# (B-4; план §13: проверка снимка — R7); хвосты не читаются как
# история и не классифицируются здесь (гейты N2–N4 + §7).

import os
import re
from typing import Tuple

from durable_persistence.storage.discovery import discover_storage
from durable_persistence.storage.format_manifest import (
    ACKS_DIRNAME,
    INCIDENTS_DIRNAME,
    JOURNALS_ALLOWED_ENTRIES,
    JOURNALS_DIRNAME,
    MANIFEST_FILENAME,
    METADATA_DIRNAME,
    SNAPSHOTS_DIRNAME,
)
from durable_persistence.flush.boundaries import (
    ACK_NAME_PATTERN,
    JOURNAL_DIRECTORY_BY_KEY,
    JOURNAL_KEYS,
    METADATA_NAME_PATTERN,
    SEGMENT_NAME_PATTERN,
    list_segment_names,
    parse_ack_name,
)
from durable_persistence.flush.serialization import parse_canonical_bytes
from durable_persistence.recovery.results import (
    DiscoveryReport,
    StorageInventory,
)

__all__ = ["inventory_storage_tree", "discover_for_recovery"]

# Дополнительные закрытые шаблоны гейта N0 (документ 2 §1.2); шаблоны
# сегментов/metadata/ack переиспользуются из boundaries (R4).
SNAPSHOT_NAME_PATTERN = re.compile(r"^snapshot-(\d{6})\.json$")
INCIDENT_NAME_PATTERN = re.compile(r"^incident-(\d{6})\.json$")

_ROOT_ALLOWED = frozenset({
    MANIFEST_FILENAME,
    JOURNALS_DIRNAME,
    METADATA_DIRNAME,
    ACKS_DIRNAME,
    SNAPSHOTS_DIRNAME,
    INCIDENTS_DIRNAME,
})


def _read_bytes(path):
    with open(path, "rb") as handle:
        return handle.read()


def _require_template_entries(directory, pattern, where):
    """Имена каталога обязаны совпадать с закрытым шаблоном и быть
    файлами; любое отклонение → UnknownArtifactError (H76-B-28N)."""
    from durable_persistence.recovery.errors import (
        PathUnavailableError,
        UnknownArtifactError,
    )

    try:
        entries = sorted(os.listdir(directory))
    except OSError as exc:
        raise PathUnavailableError(
            f"listing failed for {directory!r}: {exc}") from exc
    names = []
    for entry in entries:
        full = os.path.join(directory, entry)
        if pattern.match(entry) is None or not os.path.isfile(full):
            raise UnknownArtifactError(
                f"{where} contains a name outside the closed template "
                f"{pattern.pattern!r} (or a non-file entry): "
                f"{entry!r} (H76-B-28N; no automatic removal; the "
                "inventory belongs to the owner; gate N0, R5)")
        names.append(entry)
    return tuple(names)


def _walk_layout_subtree(root_path, *parts):
    """Каталог раскладки, если он существует и является каталогом;
    иначе None (структурные отказы раскладки — discover_storage R3)."""
    target = os.path.join(root_path, *parts)
    if os.path.isdir(target):
        return target
    return None


def inventory_storage_tree(root_path):
    """Инвентаризация по закрытому перечню документ 2 §1.2 (гейт N0).

    Отказ: любое имя вне шаблонов (корень/journals/сегменты/metadata/
    acks/snapshots/incidents; включая witness-подобные, *.tmp, *.bak,
    не-файловые записи) → UnknownArtifactError (H76-B-28N).

    Incident records: содержимое читается ТОЛЬКО для диагностики
    повреждения (неканонические байты → предупреждение в отчёте, НЕ
    BLOCKED — Correction A-3; вне verify-гейтов — документ 2 §9 п.11).

    Отсутствующие каталоги раскладки здесь НЕ отказ: структурные
    отказы (частичная инициализация) — discover_storage (R3).

    Возврат: (StorageInventory, warnings).
    """
    from durable_persistence.recovery.errors import (
        PathUnavailableError,
        UnknownArtifactError,
    )

    try:
        root_entries = sorted(os.listdir(root_path))
    except OSError as exc:
        raise PathUnavailableError(
            f"storage root listing failed for {root_path!r}: "
            f"{exc}") from exc

    for entry in root_entries:
        if entry not in _ROOT_ALLOWED:
            raise UnknownArtifactError(
                "storage root contains a name outside the closed "
                "template list (document 2 §1.2): "
                f"{entry!r} (H76-B-28N; no automatic removal; the "
                "inventory belongs to the owner; gate N0, R5)")

    journals_dir = _walk_layout_subtree(root_path, JOURNALS_DIRNAME)
    journals_entries: Tuple[str, ...] = ()
    segment_names = {}
    if journals_dir is not None:
        journals_entries = tuple(sorted(os.listdir(journals_dir)))
        for entry in journals_entries:
            if entry not in JOURNALS_ALLOWED_ENTRIES:
                raise UnknownArtifactError(
                    "journals directory contains a name outside the "
                    "closed layout list: "
                    f"{entry!r} (H76-B-28N)")
        for key in JOURNAL_KEYS:
            journal_dir = _walk_layout_subtree(
                root_path, JOURNALS_DIRNAME, JOURNAL_DIRECTORY_BY_KEY[key])
            if journal_dir is None:
                segment_names[key] = ()
                continue
            for entry in sorted(os.listdir(journal_dir)):
                full = os.path.join(journal_dir, entry)
                if SEGMENT_NAME_PATTERN.match(entry) is None or \
                        not os.path.isfile(full):
                    raise UnknownArtifactError(
                        "journal directory contains a name outside the "
                        "closed segment template: "
                        f"{entry!r} (H76-B-28N)")
            segment_names[key] = tuple(list_segment_names(journal_dir))

    metadata_dir = _walk_layout_subtree(root_path, METADATA_DIRNAME)
    metadata_names: Tuple[str, ...] = ()
    if metadata_dir is not None:
        metadata_names = _require_template_entries(
            metadata_dir, METADATA_NAME_PATTERN, "metadata directory")

    acks_dir = _walk_layout_subtree(root_path, ACKS_DIRNAME)
    ack_names: Tuple[str, ...] = ()
    if acks_dir is not None:
        ack_names = _require_template_entries(
            acks_dir, ACK_NAME_PATTERN, "acks directory")

    snapshots_dir = _walk_layout_subtree(root_path, SNAPSHOTS_DIRNAME)
    snapshot_names: Tuple[str, ...] = ()
    if snapshots_dir is not None:
        # Содержимое снимков НЕ читается и НЕ проверяется в N0–N4
        # (B-4; план §13: снимок-гейт — R7); только имена.
        snapshot_names = _require_template_entries(
            snapshots_dir, SNAPSHOT_NAME_PATTERN, "snapshots directory")

    incident_names: Tuple[str, ...] = ()
    warnings = []
    incidents_dir = _walk_layout_subtree(root_path, INCIDENTS_DIRNAME)
    if incidents_dir is not None:
        incident_names = _require_template_entries(
            incidents_dir, INCIDENT_NAME_PATTERN, "incidents directory")
        for name in incident_names:
            path = os.path.join(incidents_dir, name)
            try:
                parse_canonical_bytes(_read_bytes(path))
            except ValueError as exc:
                warnings.append(
                    "damaged incident record (warning only, NOT "
                    "BLOCKED; Correction A-3; outside verify gates): "
                    f"{name!r}: {exc}")

    inventory = StorageInventory(
        root_entries=tuple(root_entries),
        journals_entries=journals_entries,
        segment_names=segment_names,
        metadata_names=metadata_names,
        ack_names=ack_names,
        snapshot_names=snapshot_names,
        incident_names=incident_names,
    )
    return inventory, tuple(warnings)


def discover_for_recovery(root_path, *, api=None):
    """Гейты N0/N1: инвентарь по закрытому перечню + паспорт (R3) +
    голова ACK по именам (документ 2 §4/OD-NEW-1).

    Порядок (детерминированный, документ 5 §3 Шаги 0–2):
      1. инвентаризация закрытого перечня (неизвестный артефакт →
         UnknownArtifactError, H76-B-28N);
      2. discover_storage (R3): паспорт/reparse-граница/раскладка —
         строгая проверка схемы паспорта и профиля;
      3. голова ACK по именам acks/ (максимум индекса; 0 — пусто).

    Отказы структурной раскладки/паспорта — типизированные классы R3
    (mapping в закрытые коды — engine). Возвращает DiscoveryReport.
    Ноль записей: состояние хранилища байт-идентично.
    """
    inventory, warnings = inventory_storage_tree(root_path)
    discovered = discover_storage(root_path, api=api)

    head_ack_index = 0
    for name in inventory.ack_names:
        parsed = parse_ack_name(name)
        if parsed is not None and parsed > head_ack_index:
            head_ack_index = parsed

    # Профиль Mode N v1 выражается ЗАКРЫТОЙ схемой паспорта R3-C
    # (точный набор ключей + точные нормативные значения journal_ids/
    # flush_order/stamp_algorithm/canonicalizer; witness-поли-
    # морфные записи невозможны) — отдельного поля "profile" в схеме
    # паспорта §3.4 нет; DiscoveryReport.profile несёт нормативную
    # константу после строгой валидации паспорта discover_storage.
    from durable_persistence.storage.format_manifest import (
        FLUSH_ORDER,
        JOURNAL_IDS,
    )
    manifest = discovered.manifest
    if tuple(manifest["flush_order"]) != FLUSH_ORDER or \
            tuple(manifest["journal_ids"]) != JOURNAL_IDS:
        from durable_persistence.recovery.errors import (
            PersistenceFormatError,
        )
        raise PersistenceFormatError(
            "storage manifest does not carry the normative Mode N v1 "
            f"journal set/order (H76-B-01N): flush_order="
            f"{manifest['flush_order']!r}, journal_ids="
            f"{manifest['journal_ids']!r}")
    return DiscoveryReport(
        root_path=discovered.storage_root.path,
        storage_schema_version=discovered.schema_version,
        profile="MODE_N_V1",
        inventory=inventory,
        head_ack_index=head_ack_index,
        warnings=warnings,
    )
