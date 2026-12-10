# durable_persistence/flush/__init__.py
# SAMSUNG V4 CORE — H7.6 — R4 — ПУБЛИЧНАЯ ПОВЕРХНОСТЬ FLUSH-ПАКЕТА
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Экспорт публичной поверхности R4 (план §4.2; документ 4 §2/§3/§6).
# Без side-effects: импорт пакета не выполняет никаких операций
# ввода-вывода, не создаёт каталогов/файлов и не активирует никакой
# автоматической логики (C-9; ТЗ R4 §3).

from durable_persistence.flush.errors import (
    AckStateUnprovableError,
    ChainBranchError,
    ChainCorruptionError,
    ChainGapError,
    ConfirmedArtifactMissingError,
    PersistenceFormatError,
    UnknownArtifactError,
    SegmentOrderError,
    StorageUnavailableError,
    UnfinishedCycleError,
    VerifyFailedError,
)
from durable_persistence.flush.serialization import (
    canonical_bytes,
    parse_canonical_bytes,
)
from durable_persistence.flush.journal_sources import (
    JournalSources,
    RECORD_ENVELOPE_FIELDS,
    validate_record_envelope,
)
from durable_persistence.flush.segment_store import (
    GENESIS,
    SEGMENT_SCHEMA_VERSION,
    SegmentEnvelope,
    SegmentStore,
)
from durable_persistence.flush.metadata_store import (
    META_SCHEMA_VERSION,
    MetadataStore,
)
from durable_persistence.flush.ack_store import (
    ACK_SCHEMA_VERSION,
    AckStore,
    BoundaryHead,
)
from durable_persistence.flush.verify0 import Verify0
from durable_persistence.flush.coordinator import (
    FlushCoordinator,
    FlushResult,
)

__all__ = [
    # stores / coordinator / verification
    "SegmentStore",
    "MetadataStore",
    "AckStore",
    "FlushCoordinator",
    "Verify0",
    "JournalSources",
    # immutable result types
    "SegmentEnvelope",
    "FlushResult",
    "BoundaryHead",
    # serialization helpers (план §7.1)
    "canonical_bytes",
    "parse_canonical_bytes",
    # record contract (JOURNAL_OWNERSHIP §2)
    "RECORD_ENVELOPE_FIELDS",
    "validate_record_envelope",
    # schema versions / genesis sentinel
    "SEGMENT_SCHEMA_VERSION",
    "META_SCHEMA_VERSION",
    "ACK_SCHEMA_VERSION",
    "GENESIS",
    # typed errors — ДОБАВЛЕНИЯ закрытой модели документа 4 §6
    # (никаких новых публичных исключений сверх перечня)
    "SegmentOrderError",
    "UnfinishedCycleError",
    "VerifyFailedError",
    "ChainCorruptionError",
    "ChainGapError",
    "ChainBranchError",
    "AckStateUnprovableError",
    "UnknownArtifactError",
    "ConfirmedArtifactMissingError",
    "PersistenceFormatError",
    "StorageUnavailableError",
]
