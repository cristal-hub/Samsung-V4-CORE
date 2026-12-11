# durable_persistence/recovery/replay.py
# SAMSUNG V4 CORE — H7.6 — R6(б) — N5 REPLAY: ВОССТАНОВЛЕНИЕ ТРЁХ ЖУРНАЛОВ
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Нормативные источники:
#   * R6_R7_ARCHITECTURE_PLAN.md §4 (компонентная архитектура R6; поток
#     R6-1..R6-9), §4.4 (read-only граница), §4.5 (контракт вывода),
#     §6.1 (общая архитектура, независимая от N-07(v));
#   * документ 6 §R6 (scope (а)/(б), acceptance, negative);
#   * Stage 0 RECOVERY_PROTOCOL §5–§7 (шаги 4–6 протокола);
#   * Stage 0 RECOVERY_STATE_MACHINE §2.5–2.7 (состояния/отказы),
#     §4 (гейты H76-C-* и коды отказов);
#   * документ 2 §7 (гейт N5 REPLAY: restore_records трёх журналов до
#     границ ack K; verify_continuity; per-record record_sha256;
#     P-ID-проекции), §8 (краш-матрица);
#   * документ 4 §4 (C-1 restore_records), §5 (C-2
#     register_slot_identity), §6 (ЗАКРЫТАЯ модель ошибок),
#     §7 (recover-интеграция; приватная инъекция запрещена),
#     §0.1 (правило зависимостей/импортов);
#   * документ 5 §3 Шаг 4 (RECONSTRUCTION/N5);
#   * план R5 §16.2 (распределение состояний/отказов 2.5–2.7),
#     §19.1 (Mode N: metadata-якорные гейты C-8/C-9/C-11 неисполнимы;
#     slot identities — из конфигурации запуска; config identity — по
#     якорям композиции владельца);
#   * досье N07V §3 Q6 (K не двигается от кандидата; кандидат —
#     задокументирован, НЕ принят).
#
# ГРАНИЦЫ ЭТАПА (строго):
#   * РОВНО N5: предусловие R5 → restore PJ→EJ→AJ (порядок Stage 0
#     §2.5–2.7) → пост-проверки → engine/vpm/ledger recover() →
#     ReplayResult. N6 (межжурнальная якорная сверка EJ↔PJ, RESET-
#     матрица, glue deliver, RecoverySession) и N7 (финальная приёмка
#     RECOVERY_COMPLETE) — R7; в этом модуле ОТСУТСТВУЮТ.
#   * Дисковое I/O: НОЛЬ мутаций — только чтение существующего
#     хранилища и in-memory восстановление объектов (план §4.4).
#   * N0–N4 как ГЕЙТ-СТРУКТУРА (discovery, классификация случаев
#     N-01…N-17, хвост, ACK-цепочка 1..K) НЕ дублируется: граница K
#     и валидность приходят из RecoveryReport R5 (потребление
#     предусловия). ИСКЛЮЧЕНИЕ — R6-A (точечная коррекция владельца,
#     TASK R6-A §2): КАЖДЫЙ сегмент, используемый при восстановлении,
#     проходит ПОВТОРНУЮ проверку в момент чтения R6 против
#     подтверждённых данных R5/R4 (строгий canonical parse, закрытая
#     схема, штамп H2, пересчёт segment_digest той же функцией R4,
#     сверка с подтверждённой записью metadata соответствующего
#     поколения, journal_id/flush_phase/поколения/границы записей,
#     prev_segment_digest/journal_local_generation, сквозная
#     непрерывность, подтверждённая граница R5). Основание:
#     между R5 и R6 содержимое файла может измениться; полагаться
#     только на факт прежней R5-проверки запрещено; валидированная
#     R5-граница остаётся единственным источником ожидаемых digest
#     и границ (fail-closed при любом несоответствии; никаких
#     частичных восстановлений из непроверенных записей).
#   * Кандидат N-07(v) НЕ смешивается с confirmed boundary: читаются
#     ТОЛЬКО перечни metadata(1..K); K не двигается (досье §3 Q6;
#     ack_chain.py:268–269).
#   * Никаких новых публичных ошибок/кодов/enum/состояний: исход —
#     RecoveryOutcome (закрытый enum, results.py); классификация
#     отказов — ErrorEntry R5 (существующий тип) с кодами закрытого
#     словаря документ 4 §6 / RECOVERY_STATE_MACHINE §4; ошибки слоёв
#     передаются КАК ЕСТЬ. ReplayResult — ВНУТРЕННЯЯ структура (НЕ
#     публичный контракт пакета: recovery/__init__.py не расширяется).
#   * Восстановление журналов — ТОЛЬКО через публичный
#     restore_records (контракт C-1; OD-NEW-3) и публичные recover()
#     слоёв; никакой приватной инъекции (документ 4 §7).
#
# READ-ПОВЕРХНОСТИ (план §4.4; ТЗ §10 «не добавлять прямой файловый
# обход, если для этого уже существует публичная read-поверхность»):
#   * metadata(1..K) — read_confirmed_metadata_document (публичная
#     read-поверхность R4; строгий canonical parse + закрытая схема);
#   * ack(K) — чтение по закрытой схеме validate_ack_schema + bind
#     metadata_content_sha256 == canonical_sha256(metadata(K)) + сверка
#     confirmed_boundary с границами R5-отчёта (R6-A: якорь
#     подтверждённых данных перепроверяется в момент чтения R6;
#     используется ТОЛЬКО существующая контрактная поверхность R4-A —
#     parse_canonical_bytes/validate_ack_schema/canonical_sha256;
#     ACK-цепочка 1..K-1 НЕ обходится — N2 не дублируется);
#   * каталоги/перечни — ensure_component_directory (публичная
#     поверхность R4);
#   * содержимое сегмента: публичной read-поверхности содержимого
#     сегмента в R3/R4/R5 НЕ существует (N4-верификатор R5 проверяет и
#     НЕ экспортирует содержимое; SegmentStore пишет, но не читает).
#     Поэтому здесь чтение (no-follow гейт + open fd + строгий
#     canonical parse через flush-поверхность parse_canonical_bytes)
#     с ПОВТОРНОЙ проверкой
#     КАЖДОГО восстанавливаемого сегмента по чек-листу N4-верификатора
#     R5 (segment_inventory._verify_listed_segment): закрытая схема
#     сегмента, штамп H2, пересчёт segment_digest (композиция digest()
#     ИСТОЧНИКА — compute_segment_digest R4; альтернативный алгоритм
#     НЕ создаётся), сверка с подтверждённой записью metadata,
#     prev-цепочка и границы (R6-A; TOCTOU между R5 и R6 —
#     fail-closed). Проверка охватывает КАЖДЫЙ сегмент, включая
#     первый и все промежуточные, а не только последний сегмент
#     журнала; записи передаются в restore_records ТОЛЬКО после
#     успешного завершения ВСЕХ проверок журнала; никакой сортировки
#     записей (сокрытие нарушений исходного порядка запрещено).
#   * NO-FOLLOW ГЕЙТ R6-B (TASK R6-B §2/§3): каждый ПОДТВЕРЖДЁННЫЙ
#     артефакт, который R6 читает напрямую с диска (сегменты, ack(K);
#     metadata 1..K — гейт ПЕРЕД публичным R4-ридером), проходит
#     перед открытием lstat-гейт no-follow семантики R3-B/R5:
#     os.lstat() (НЕ os.path.isfile, который проходит ссылки и не
#     является security gate), ТОЛЬКО stat.S_ISREG; stat.S_ISLNK и
#     любой ненулевой st_reparse_tag (symlink, junction, mount point,
#     иной reparse-объект) — fail-closed; отказ lstat — fail-closed
#     (не «отсутствие проверки»); отклонённый объект НЕ открывается,
#     НЕ читается и его digest НЕ вычисляется. TOCTOU между гейтом и
#     open: POSIX — os.open с O_NOFOLLOW (атомарный no-follow финального
#     компонента) + post-open fstat-сверка идентичности (st_ino, st_dev)
#     с lstat-результатом; Windows — O_NOFOLLOW недоступен в os.open,
#     компенсация — lstat-гейт + post-open fstat-сверка идентичности
#     (file index); АТОМАРНАЯ no-follow гарантия на Windows НЕ
#     заявляется (честно задокументированное окно). Классификация —
#     только СУЩЕСТВУЮЩИЕ классы закрытой модели (PathRedirectionError/
#     StorageUnavailableError/InvalidPathError/
#     ConfirmedArtifactMissingError; mapping H76-B-37N — закрытый словарь
#     report.py); НИКАКИХ новых публичных ошибок/кодов/enum/состояний.
#
# ФОРМУЛЫ ДАЙДЖЕСТОВ НЕ ИЗМЕНЯЮТСЯ (R-04; CODE-VERIFIED):
#   * дайджест-сверка journal.digest() выполняется против независимого
#     пересчёта из сырых записей сегментов по композиции digest()
#     ИСТОЧНИКА — compute_segment_digest (flush.segment_store, та же
#     функция R4; нулевой дрейф формул);
#   * journal-digest якорь в закрытой схеме ack/metadata v1 Mode N
#     ОТСУТСТВУЕТ — сверка journal.digest() с внешним якорем
#     НЕИСПОЛНИМА и честно фиксируется как деградация Mode N (план R5
#     §19.1; прецедент неприменимых гейтов).

from __future__ import annotations

import dataclasses
import errno
import os
import stat as stat_module
from typing import Any, Mapping, Optional, Tuple

from durable_persistence.flush import parse_canonical_bytes
from durable_persistence.flush.boundaries import (
    FLUSH_PHASE_BY_KEY,
    JOURNAL_DIRECTORY_BY_KEY,
    JOURNAL_ID_BY_KEY,
    JOURNAL_KEYS,
    JOURNALS_DIRNAME,
    ack_name,
    ensure_component_directory,
    metadata_name,
    parse_segment_name,
    read_confirmed_metadata_document,
)
from durable_persistence.flush.errors import (
    ChainCorruptionError,
    ConfirmedArtifactMissingError,
    PersistenceError,
)
from durable_persistence.flush.journal_sources import (
    validate_record_envelope,
)
from durable_persistence.flush.schemas import (
    validate_ack_schema,
    validate_segment_schema,
)
from durable_persistence.flush.segment_store import (
    GENESIS,
    SEGMENT_FIELDS,
    compute_segment_digest,
)
from durable_persistence.storage.format_manifest import (
    ACKS_DIRNAME,
    METADATA_DIRNAME,
)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical import (
    canonical_sha256,
)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.persistence import (
    verify_document_stamp,
)
from durable_persistence.recovery.errors import (
    InvalidPathError,
    PathRedirectionError,
    StorageUnavailableError,
)
from durable_persistence.recovery.results import (
    ErrorEntry,
    RecoveryOutcome,
    RecoveryReport,
)

# --- закрытые имена состояний машины (RECOVERY_STATE_MACHINE §1; строки
# --- закрытого перечня; НИКАКИХ новых значений) -------------------------

_STATE_JOURNAL = "JOURNAL_RECONSTRUCTION"
_STATE_POSITION = "POSITION_RECONSTRUCTION"
_STATE_AUDIT = "AUDIT_RECONSTRUCTION"

STATES_EXECUTED_R6 = (_STATE_JOURNAL, _STATE_POSITION, _STATE_AUDIT)
STATES_PENDING_R6 = ("CROSS_LAYER_VERIFICATION", "RECOVERY_COMPLETE")

# Закрытые статусы recovery слоёв (Stage 0 §11 п.2; машина §2.5–2.7).
_LAYER_RECOVERED_STATUSES = ("RECOVERED", "RECOVERED_EMPTY")

# Классификация отказов шагов по ЗАКРЫТОЙ модели документ 4 §6:
# persistence-база R2 (isinstance) + имена классов журнальных словарей
# слоёв (позиции закрытого словаря; точные имена защищены).
# Иные исключения (дефект программирования) НЕ глушатся — передаются
# как есть (прецедент run_recovery). Импорты классов ошибок слоёв в
# N5 не выполняются: слои передают объекты, классификация отказов —
# по имени класса закрытого словаря (прецедент ErrorEntry.error_type).
_CLOSED_MODEL_ERROR_NAMES = frozenset((
    "RestoreRefusedError", "RestoreDigestError",
    "PositionStateError", "PositionInputError", "PositionConfigError",
    "ExecutionStateError", "ExecutionInputError", "ExecutionConfigError",
    "AuditStateError", "AuditConfigError", "AuditInputError",
))


def _is_closed_model_failure(exc: BaseException) -> bool:
    """Отказ закрытой модели документ 4 §6 (классифицируется в
    BLOCKED-инвентарь); иные исключения передаются как есть."""
    if isinstance(exc, PersistenceError):
        return True
    return type(exc).__name__ in _CLOSED_MODEL_ERROR_NAMES

_HEX64 = "0123456789abcdef"


def _is_hex64(value: Any) -> bool:
    return (isinstance(value, str) and len(value) == 64
            and all(ch in _HEX64 for ch in value))


def _h76_code_for(error: BaseException, stage: str) -> Optional[str]:
    """Отображение класса отказа на код закрытого словаря Mode N
    (RECOVERY_STATE_MACHINE §4; документ 2 §7/§8; распределение 2.5–2.7
    — план R5 §16.2). None — журнальный словарь Stage 0 (для случая
    нормативный H76-код не определён; прецедент ErrorEntry R5)."""
    name = type(error).__name__
    if name in ("RestoreRefusedError", "RestoreDigestError"):
        return None  # журнальный словарь (restore-контракт)
    if name == "ChainCorruptionError":
        return "H76-B-33N"
    if name == "ConfirmedArtifactMissingError":
        return "H76-B-32N"
    if name == "SegmentOrderError":
        return "H76-B-21N"
    if name == "AckStateUnprovableError":
        return "H76-B-31N"
    if name in ("StorageUnavailableError", "PathRedirectionError"):
        return "H76-B-37N"  # закрытый mapping report.py (R3-B/R5-C)
    if name == "PersistenceFormatError":
        return "H76-B-01N"
    if name == "UnknownArtifactError":
        return "H76-B-28N"
    if name == "WriteOnceViolationError":
        return "H76-B-26N"
    if stage == _STATE_POSITION and name == "PositionConfigError":
        return "H76-B-20"  # SLOT_IDENTITY_CONFLICT-семантика (OD-H76-2)
    if stage == _STATE_JOURNAL and name in ("ExecutionStateError",
                                            "ExecutionInputError"):
        return "H76-B-26"
    if stage == _STATE_POSITION and name in ("PositionStateError",
                                             "PositionInputError"):
        return "H76-B-25"
    if stage == _STATE_AUDIT and name in ("AuditStateError",
                                          "AuditConfigError",
                                          "AuditInputError"):
        return "H76-B-23"
    return None


@dataclasses.dataclass(frozen=True)
class JournalReplayEvidence:
    """Доказательства восстановления ОДНОГО журнала (внутренняя
    структура; план §4.5 «ссылки-доказательства»). Дайджест/счётчик
    фиксируются СРАЗУ после restore_records и пост-проверок N5, ДО
    recover() слоя (recover() слоёв дописывает легитимные
    recovery-записи в СОБСТВЕННЫЙ журнал — Stage 0 §5 п.3 / §6 п.2)."""

    journal_key: str
    restored_records: int
    journal_digest: str
    continuity_verified: bool
    boundary_last_record_index: int
    boundary_records_match: bool
    boundary_last_segment_name: Optional[str]
    boundary_last_segment_digest: Optional[str]
    segment_anchor_match: bool
    digest_recompute_match: bool
    segments_restored: Tuple[str, ...]


@dataclasses.dataclass(frozen=True)
class ReplayResult:
    """ВНУТРЕННЯЯ структура результата N5 (план §4.5; ТЗ §8 R6-9).

    НЕ публичный контракт пакета durable_persistence.recovery
    (recovery/__init__.py не расширяется); публичный исход полного
    протокола остаётся RecoveryOutcome. В R6 исход
    RecoveryOutcome.RECOVERY_COMPLETE НЕ эмитируется НИКОГДА
    (терминальная приёмка — R7-8; «отсутствие ложного
    RECOVERY_COMPLETE»). Детерминирован: те же входы → байт-идентичный
    результат (машина §5 п.1)."""

    root_path: str
    confirmed_generation: Optional[int]
    replay_validated: bool
    outcome: Optional[RecoveryOutcome]
    states_executed: Tuple[str, ...]
    states_pending: Tuple[str, ...]
    journals: Mapping[str, JournalReplayEvidence]
    engine_recovery_status: Optional[str]
    vpm_recovery_status: Optional[str]
    ledger_recovery_status: Optional[str]
    vpm_recover_calls: int
    slot_registrations: Tuple[str, ...]
    verify_chain_status: Optional[str]
    last_audit_sha256: Optional[str]
    run_spec_anchor_check: str
    partial_ack_candidate_generation: Optional[int]
    mode_n_degradations: Tuple[str, ...]
    checks_not_performed: Tuple[str, ...]
    errors: Tuple[ErrorEntry, ...]
    warnings: Tuple[str, ...]


__all__ = ["run_replay"]


def _blocked_result(recovery_report, errors, warnings, *, journals,
                    states_executed, engine_status, vpm_status,
                    ledger_status, vpm_recover_calls,
                    slot_registrations, verify_chain_status,
                    last_audit, run_spec_anchor_check) -> ReplayResult:
    """Детерминированный BLOCKED-результат (RecoveryOutcome.RECOVERY_
    BLOCKED — существующее значение закрытого enum; никаких частичных
    успехов)."""
    return ReplayResult(
        root_path=getattr(recovery_report, "root_path", ""),
        confirmed_generation=getattr(recovery_report,
                                     "confirmed_generation", None),
        replay_validated=False,
        outcome=RecoveryOutcome.RECOVERY_BLOCKED,
        states_executed=tuple(states_executed),
        states_pending=STATES_PENDING_R6,
        journals=dict(journals),
        engine_recovery_status=engine_status,
        vpm_recovery_status=vpm_status,
        ledger_recovery_status=ledger_status,
        vpm_recover_calls=vpm_recover_calls,
        slot_registrations=tuple(slot_registrations),
        verify_chain_status=verify_chain_status,
        last_audit_sha256=last_audit,
        run_spec_anchor_check=run_spec_anchor_check,
        partial_ack_candidate_generation=(
            recovery_report.partial_ack_candidate.generation
            if getattr(recovery_report, "partial_ack_candidate", None)
            is not None else None),
        mode_n_degradations=_MODE_N_DEGRADATIONS,
        checks_not_performed=_CHECKS_NOT_PERFORMED,
        errors=tuple(errors),
        warnings=tuple(warnings),
    )


_MODE_N_DEGRADATIONS = (
    "H76-C-8 (снимок VPM против metadata-ссылки): НЕПРИМЕНИМ в Mode N "
    "v1 — закрытая схема metadata R4-A не содержит ссылок на снимки "
    "(план R5 §19.1; расширение закрытой схемы запрещено)",
    "H76-C-9 (resume-якоря metadata против восстановленных водяных "
    "знаков): НЕПРИМЕНИМ в Mode N v1 — resume-якоря в закрытой схеме "
    "metadata R4-A отсутствуют (план R5 §19.1)",
    "H76-C-11 (config identity): исполняется ПО ЯКОРЯМ КОМПОЗИЦИИ "
    "владельца (execution_config_sha256/audit_config_sha256/"
    "run_spec_sha256 из конфигурации запуска); metadata-якоря "
    "отсутствуют в закрытой схеме R4-A (план R5 §19.1)",
    "verify_digest(journal-digest-якорь из confirmed_boundary): НЕ "
    "ИСПОЛНЯЕТСЯ — закрытая схема ack/metadata v1 не несёт journal-"
    "digest якорей; вместо неё исполнены: per-record record_sha256 "
    "(restore_records), дайджест-сверка journal.digest() с "
    "независимым пересчётом из сырых записей подтверждённых сегментов "
    "(композиция digest() источника без изменений, R-04) и сверка "
    "segment-якоря границы R5",
    "PI-2 (глобальный межжурнальный порядок EJ↔PJ): НЕ заявляется "
    "доказанным (L-1; якорные гейты N6 — R7)",
    "slot identities: восстанавливаются ИЗ КОНФИГУРАЦИИ ЗАПУСКА "
    "владельца через register_slot_identity (C-2); из metadata v1 не "
    "читаются — закрытая схема R4-A не расширяется (план R5 §19.1 п.2)",
)

_CHECKS_NOT_PERFORMED = (
    "N6 CROSS_LAYER_VERIFICATION: двусторонняя якорная сверка EJ↔PJ "
    "(обязательные таблицы Stage 0 §8.1/§8.2) — R7",
    "RESET-классификация по матрице Stage 0 §9 (R1–R7) — R7",
    "H76-C-6: ExecutionAuditCoordinator.deliver() → РОВНО RECONCILED — "
    "R7",
    "RecoverySession (E1–E6, K2a, ED-29/30/31) при непустых "
    "incomplete_fills() — R7",
    "H76-C-10 (сводно): RecoverySession завершён документированными "
    "исходами — R7 (R6 фиксирует только vpm_recover_calls ∈ {0,1})",
    "N7 финальная приёмка RECOVERY_COMPLETE (Stage 0 §11 п.1–9) — R7",
    "отчёт {confirmed_generation=K, next=K+1} и flush_after_recovery — "
    "R7 (R6 next не вычисляет и поколение не двигает)",
    "RESUME-гейт (EPOCH_CONTINUATION_UNAVAILABLE) — R7",
)


def _confirmed_boundary_entry(recovery_report, journal_key: str):
    """Граница R5 для журнала (confirmed_boundary ack(K); нулевая форма
    Q2 при K=0). Отсутствие записи — некорректный отчёт (fail-closed)."""
    boundaries = getattr(recovery_report, "per_journal_boundaries", None)
    if not isinstance(boundaries, Mapping) or \
            journal_key not in boundaries:
        raise ChainCorruptionError(
            "R5 RecoveryReport lacks the confirmed boundary entry for "
            f"journal {journal_key!r} (invalid report shape; "
            "H76-B-33N)")
    entry = boundaries[journal_key]
    if not isinstance(entry, (tuple, list)) or len(entry) != 3:
        raise ChainCorruptionError(
            f"R5 RecoveryReport boundary entry for journal "
            f"{journal_key!r} has unexpected shape {entry!r} "
            "(H76-B-33N)")
    return entry[0], entry[1], entry[2]


# --- R6-B: no-follow гейты подтверждённых артефактов ------------------------
# Семантика R3-B/R5 (storage/root.py._reject_if_reparse; прецедент
# ensure_no_path_redirection): os.lstat() НЕ проходит ссылки и reparse-
# объекты; stat.S_ISLNK — символьная ссылка; ЛЮБОЙ ненулевой
# st_reparse_tag — symlink, junction (IO_REPARSE_TAG_MOUNT_POINT),
# точка монтирования тома, иной reparse-объект (перечень
# stat.IO_REPARSE_TAG_* не исчерпывающий — проверяется ноль-тег, а не
# membership). os.path.isfile() как security gate ЗАПРЕЩЁН (следует
# ссылкам). Отклонённый объект не открывается, не читается; digest
# отклонённого объекта не вычисляется. Классификация — только
# существующие классы закрытой модели (документ 4 §6; report.py).

# Флаги gated-open replay.py (R6-B): ТОЛЬКО чтение (O_RDONLY) плюс
# платформенные no-follow/бинарные/неблокирующие дополнения с 0-
# фолбэком; НИКАКИХ write-флагов (O_WRONLY/O_RDWR/O_CREAT/O_TRUNC/
# O_APPEND исключены составом константы; runtime- и AST-тесты
# закрепляют состав — read-only инвариант §4.4).
_GATED_OPEN_FLAGS = (
    os.O_RDONLY
    | getattr(os, "O_NOFOLLOW", 0)   # POSIX: атомарный no-follow
    | getattr(os, "O_BINARY", 0)     # Windows: бинарный режим fd
    | getattr(os, "O_NONBLOCK", 0)   # POSIX: FIFO-подмена не блокирует
)


def _no_follow_lstat_gate(path: str, what: str):
    """Ядро lstat-гейта R6-B: конечный объект пути обязан НЕ быть
    переадресацией (symlink/junction/mount point/reparse point).

    Возврат None — объект ОТСУТСТВУЕТ (классификация отсутствия —
    ответственность вызывающей стороны: сегменты/ack(K) —
    ConfirmedArtifactMissingError, как прежде os.path.isfile → False;
    metadata 1..K — существующая классификация R4-ридера без
    изменений). Прочие отказы lstat — fail-closed: ValueError →
    InvalidPathError (прецедент root.py), OSError →
    StorageUnavailableError (H76-B-37N; отказ lstat НЕ трактуется как
    отсутствие проверки или разрешение на чтение — TASK R6-B §2 п.4)."""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return None
    except ValueError as exc:
        raise InvalidPathError(
            f"{what} path is not valid on this platform; the no-follow "
            "gate refuses an uninspectable path (R6-B; R3-B precedent): "
            f"{path!r}: {exc}") from exc
    except OSError as exc:
        raise StorageUnavailableError(
            f"{what} could not be inspected at replay time; the "
            "no-follow gate fails closed on lstat refusal (R6-B; "
            f"H76-B-37N): {path!r}: {exc}") from exc
    if stat_module.S_ISLNK(st.st_mode) or \
            getattr(st, "st_reparse_tag", 0) != 0:
        raise PathRedirectionError(
            f"{what} is a symlink/junction/mount point/reparse point "
            "at replay time; following it is forbidden by the "
            "no-follow gate (R6-B; R3-B/R5 semantics, H76-B-37N): "
            f"{path!r}")
    return st


def _gate_confirmed_regular_file(path: str, what: str):
    """Гейт ПОЛНОГО чтения подтверждённого артефакта (сегменты, ack(K)):
    отсутствие → ConfirmedArtifactMissingError (классификация R6-A
    сохранена — прежде os.path.isfile → False); не-регулярность
    (каталог/FIFO/устройство) → ConfirmedArtifactMissingError (та же
    прежняя ветка os.path.isfile → False); переадресация →
    PathRedirectionError (R6-B). Возвращает lstat-результат регулярного
    файла для post-open сверки идентичности."""
    st = _no_follow_lstat_gate(path, what)
    if st is None:
        raise ConfirmedArtifactMissingError(
            f"{what} is missing at replay time: {path!r} (H76-B-32N; "
            "the R5-validated boundary does not resolve at replay read "
            "time)")
    if not stat_module.S_ISREG(st.st_mode):
        raise ConfirmedArtifactMissingError(
            f"{what} is not a regular file at replay time: {path!r} "
            "(H76-B-32N; the R5-validated boundary does not resolve "
            "at replay read time)")
    return st


def _assert_opened_matches_gate(path: str, what: str, gated, opened) -> None:
    """TOCTOU-сверка R6-B: открытый дескриптор обязан ссылаться на ТОТ
    ЖЕ объект, что прошёл lstat-гейт — (st_ino, st_dev). На Windows
    st_ino — file index (CPython заполняет для lstat/fstat), st_dev —
    volume serial. Сверка честно пропускается, если идентичность
    сравнить невозможно (st_ino == 0 на какой-либо стороне;
    документированная деградация — POSIX O_NOFOLLOW при этом всё равно
    гарантирует no-follow финального компонента). Подмена объекта между
    lstat и open — fail-closed."""
    if getattr(gated, "st_ino", 0) == 0 or \
            getattr(opened, "st_ino", 0) == 0:
        return
    if (opened.st_ino, opened.st_dev) != (gated.st_ino, gated.st_dev):
        raise PathRedirectionError(
            f"{what} changed identity between the no-follow gate and "
            "open (TOCTOU swap detected; R6-B fail-closed, "
            f"H76-B-37N): {path!r}")


def _read_regular_file_nofollow(path: str, what: str) -> bytes:
    """Чтение исходных байтов подтверждённого артефакта через no-follow
    гейт (R6-B; TASK R6-B §2/§3): lstat-гейт → os.open с _GATED_OPEN_FLAGS
    (POSIX — O_NOFOLLOW, атомарный no-follow финального компонента;
    Windows — флаг недоступен, компенсация — lstat-гейт + post-open
    fstat) → fstat ОТКРЫТОГО объекта (fstat не следует ссылкам):
    запрет S_ISLNK/st_reparse_tag, обязательность S_ISREG, сверка
    идентичности (st_ino, st_dev) с lstat-результатом → чтение через
    builtin open(fd, "rb") ОТКРЫТОГО дескриптора (повторного прохода
    по пути НЕТ — проследовать по ссылке невозможно; паритет с
    open(path, "rb") R6-A по бинарному режиму).
    Отказы open — закрытая модель (FileNotFoundError →
    ConfirmedArtifactMissingError; ELOOP → PathRedirectionError —
    O_NOFOLLOW отказал следовать; прочие OSError →
    StorageUnavailableError). Read-фаза (fd) — raw OSError:
    классификация read-фазы — ответственность вызывающей стороны
    (прецедент «read failed» R6-A)."""
    gated = _gate_confirmed_regular_file(path, what)
    try:
        fd = os.open(path, _GATED_OPEN_FLAGS)
    except FileNotFoundError as exc:
        raise ConfirmedArtifactMissingError(
            f"{what} is missing at replay time: {path!r} (H76-B-32N; "
            "TOCTOU between the no-follow gate and open)") from exc
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise PathRedirectionError(
                f"{what} resolved to a symlink at open time; O_NOFOLLOW "
                "refused to follow (no-follow gate R6-B, H76-B-37N): "
                f"{path!r}") from exc
        raise StorageUnavailableError(
            f"{what} could not be opened at replay time (no-follow "
            f"gate R6-B; fail-closed, H76-B-37N): {path!r}: {exc}"
        ) from exc
    try:
        opened = os.fstat(fd)
        if stat_module.S_ISLNK(opened.st_mode) or \
                getattr(opened, "st_reparse_tag", 0) != 0:
            raise PathRedirectionError(
                f"{what} opened object is a symlink/reparse point "
                "(post-open fstat; no-follow gate R6-B, H76-B-37N): "
                f"{path!r}")
        if not stat_module.S_ISREG(opened.st_mode):
            raise ConfirmedArtifactMissingError(
                f"{what} opened object is not a regular file at replay "
                f"time: {path!r} (H76-B-32N)")
        _assert_opened_matches_gate(path, what, gated, opened)
        with open(fd, "rb") as handle:
            fd = None  # владение fd передано контекстному менеджеру
            return handle.read()
    finally:
        if fd is not None:
            os.close(fd)


def _gate_confirmed_metadata_path(root_path: str, generation: int) -> None:
    """R6-B: гейт ПЕРЕД публичным R4-чтением metadata(generation)
    (TASK R6-B §3: metadata(K), которую R6 переоткрывает через
    read_confirmed_metadata_document, защищена тем же минимальным
    no-follow гейтом). ТОЛЬКО запрет переадресации: отсутствие/
    не-регулярность классифицирует сам R4-ридер (существующая
    классификация R4 сохранена без изменений — задача не расширяется
    на неиспользуемые пути); гейт — только чтение, сам ничего не
    открывает."""
    metadata_dir = ensure_component_directory(root_path, METADATA_DIRNAME)
    path = os.path.join(metadata_dir, metadata_name(generation))
    _no_follow_lstat_gate(path,
                          f"confirmed metadata-{generation:06d}.json")


def _reverify_confirmed_anchor(root_path: str, confirmed_generation: int,
                               metadata_documents, recovery_report) -> None:
    """R6-A: повторная проверка ЯКОРЯ подтверждённых данных в момент
    чтения R6 (источник ожидаемых digest/границ для сегментной
    перепроверки сам не должен быть подменён между R5 и R6):
      1) prev-связи metadata 2..K: prev_metadata_sha256 ==
         canonical_sha256(metadata(G-1)) — закрытое поле схемы v1,
         сверка канонической функцией H2 (альтернативной нет);
      2) ack(K): чтение исходных байтов, строгий canonical parse,
         закрытая схема ACK v1 c тождеством
         ack_index == flush_generation == K (validate_ack_schema R4-A);
      3) привязка metadata(K): ack.metadata_content_sha256 ==
         canonical_sha256(metadata(K)) (тот же bind, что в
         resolve_confirmed_state R4);
      4) confirmed_boundary ack(K) против границ RecoveryReport R5
         (полная тройка per journal) — отчёт R5 соответствует голове
         подтверждённой цепочки именно ЭТОГО хранилища.

    ACK-цепочка 1..K-1 НЕ обходится и случаи N-01…N-17 НЕ
    переклассифицируются (N2/N3-структура не дублируется; голова
    остаётся R5-валидированным якорем). K == 0 — нулевая форма Q2:
    metadata/ack отсутствуют, проверять нечего. Отказы — закрытая
    модель: ConfirmedArtifactMissingError (H76-B-32N),
    ChainCorruptionError (H76-B-33N). Чтение ack(K) — через no-follow
    гейт R6-B (TASK R6-B §3): lstat-гейт до открытия, отказ lstat —
    fail-closed, symlink/junction/reparse — PathRedirectionError;
    read-фаза fd — StorageUnavailableError (H76-B-37N; прежде raw
    OSError покидала run_replay — теперь закрытая модель, BLOCKED)."""
    if confirmed_generation == 0:
        return
    for generation in range(2, confirmed_generation + 1):
        previous_document = metadata_documents[generation - 2]
        document = metadata_documents[generation - 1]
        link = document.get("prev_metadata_sha256")
        actual = canonical_sha256(previous_document)
        if link != actual:
            raise ChainCorruptionError(
                f"metadata prev-link does not resolve at replay time: "
                f"metadata-{generation:06d}.prev_metadata_sha256 "
                f"{link!r} != canonical hash of metadata-"
                f"{generation - 1:06d} {actual!r} (H76-B-33N; storage "
                "changed between R5 validation and replay — "
                "fail-closed)")
    acks_dir = ensure_component_directory(root_path, ACKS_DIRNAME)
    path = os.path.join(acks_dir, ack_name(confirmed_generation))
    # R6-B: no-follow гейт (os.path.isfile как security gate запрещён:
    # следует ссылкам; отказ lstat — fail-closed; отклонённый объект
    # не открывается и не читается).
    try:
        raw = _read_regular_file_nofollow(
            path, f"confirmed ack head {ack_name(confirmed_generation)}")
    except OSError as exc:
        raise StorageUnavailableError(
            f"confirmed ack head {ack_name(confirmed_generation)} read "
            f"failed at replay time (H76-B-37N): {exc}") from exc
    try:
        document = parse_canonical_bytes(raw)
    except ValueError as exc:
        raise ChainCorruptionError(
            f"confirmed ack head {ack_name(confirmed_generation)} does "
            f"not parse as strict canonical JSON (H76-B-33N): "
            f"{exc}") from exc
    try:
        validate_ack_schema(document,
                            expected_generation=confirmed_generation)
    except ValueError as exc:
        raise ChainCorruptionError(
            f"confirmed ack head {ack_name(confirmed_generation)} "
            f"violates the closed ack v1 schema (H76-B-33N): "
            f"{exc}") from exc
    actual_metadata_hash = canonical_sha256(metadata_documents[-1])
    if document.get("metadata_content_sha256") != actual_metadata_hash:
        raise ChainCorruptionError(
            f"confirmed metadata-{confirmed_generation:06d}.json does "
            "not bind to the ack head at replay time: ack "
            f"metadata_content_sha256 "
            f"{document.get('metadata_content_sha256')!r} != canonical "
            f"hash {actual_metadata_hash!r} (H76-B-33N; storage changed "
            "between R5 validation and replay — fail-closed)")
    boundaries = document.get("confirmed_boundary")
    if not isinstance(boundaries, Mapping):
        raise ChainCorruptionError(
            f"confirmed ack head {ack_name(confirmed_generation)} "
            "carries no confirmed_boundary mapping (H76-B-33N)")
    for journal_key in JOURNAL_KEYS:
        report_index, report_name, report_digest = \
            _confirmed_boundary_entry(recovery_report, journal_key)
        ack_entry = boundaries[journal_key]
        ack_computed = (ack_entry.get("last_record_index"),
                        ack_entry.get("last_segment_name"),
                        ack_entry.get("last_segment_digest"))
        if ack_computed != (report_index, report_name, report_digest):
            raise ChainCorruptionError(
                f"confirmed_boundary of the ack head "
                f"{ack_name(confirmed_generation)} for journal "
                f"{journal_key!r} {ack_computed!r} disagrees with the "
                f"R5-validated boundary "
                f"{(report_index, report_name, report_digest)!r} "
                "(H76-B-33N; storage changed between R5 validation and "
                "replay — fail-closed)")


def _reverify_segment(root_path: str, journal_key: str, journal_dir: str,
                      position: int, generation: int, seg_entry: Mapping,
                      previous_document) -> Mapping:
    """R6-A: ПОВТОРНАЯ проверка ОДНОГО сегмента, используемого при
    восстановлении, относительно подтверждённых данных R5/R4 (чек-лист
    N4-верификатора R5 — segment_inventory._verify_listed_segment —
    применён к моменту чтения R6; между R5 и R6 содержимое файла могло
    измениться, в том числе РАННИЙ сегмент при неизменном последнем).
    Порядок проверок (fail-closed на каждом шаге; никакого «продолжения
    с частично проверенного»):
      1) no-follow гейт (R6-B) и исходные байты с диска (через
         гейт: lstat → os.open O_NOFOLLOW → fstat-сверка → fd);
         отклонённый объект не открывается/не читается;
      2) строгий canonical parse (parse_canonical_bytes R4-A);
      3) закрытая схема сегмента v1 — РОВНО 14 полей
         (validate_segment_schema R4-A);
      4) штамп содержимого H2 content_sha256 (verify_document_stamp);
      5) тождество поколения/journal_id/flush_phase перечню metadata;
      6) огибающая записей: закрытый 8-полевой конверт
         (validate_record_envelope R4), record_count/first/last_
         record_index против фактических записей, смежность
         record_index В ИСХОДНОМ ПОРЯДКЕ (никакой сортировки),
         first/last_record_sha256 против verbatim-значений;
      7) пересчёт segment_digest по композиции digest() ИСТОЧНИКА
         (compute_segment_digest R4 — альтернативный алгоритм НЕ
         создаётся, R-04) и сверка с заявленным в сегменте;
      8) сверка того же digest с ПОДТВЕРЖДЁННОЙ записью metadata
         соответствующего поколения (источник ожидаемых digest —
         подтверждённые перечни, проверенные R5; значения, прочитанные
         из самих сегментов, доверии не подлежат);
      9) prev_segment_digest (первый — "GENESIS"; далее — digest
         предыдущего проверенного сегмента) и journal_local_generation
         (consecutive, Q1);
      10) границы metadata-перечня и сквозная непрерывность
          record_index журнала (первый подтверждённый сегмент — с 0;
          следующий — previous.last_record_index + 1;
          INDEX_DISCONTINUITY-семантика H76-B-14/22);
      11) сверка последнего сегмента с подтверждённой границей R5 —
          в _restore_one_journal ПОСЛЕ всех сегментов, ПОЛНОЙ тройкой
          (last_record_index, имя, digest).
    Возвращает проверенный документ (записи — verbatim; никакой
    нормализации)."""
    name = seg_entry["segment_name"]
    path = os.path.join(journal_dir, name)
    # R6-B: no-follow гейт до открытия (os.path.isfile как security
    # gate запрещён: следует ссылкам). Отсутствие/не-регулярность —
    # ConfirmedArtifactMissingError (классификация прежней ветки
    # isfile → False сохранена); symlink/junction/reparse —
    # PathRedirectionError; отказ lstat — fail-closed (не «отсутствие
    # проверки»); отклонённый объект не открывается, не читается,
    # его digest не вычисляется.
    _gate_confirmed_regular_file(
        path, f"confirmed segment {name!r} of journal {journal_key!r}")
    parsed = parse_segment_name(name)
    if parsed is None or parsed[0] != generation:
        raise ChainCorruptionError(
            f"segment name {name!r} does not belong to the listing "
            f"generation {generation} of journal {journal_key!r} "
            "(H76-B-33N)")
    try:
        raw = _read_regular_file_nofollow(
            path, f"confirmed segment {name!r} of journal {journal_key!r}")
    except OSError as exc:
        raise ChainCorruptionError(
            f"confirmed segment {name!r} of journal {journal_key!r} "
            f"read failed (H76-B-33N): {exc}") from exc
    try:
        document = parse_canonical_bytes(raw)
    except ValueError as exc:
        raise ChainCorruptionError(
            f"confirmed segment {name!r} of journal {journal_key!r} "
            f"does not parse as strict canonical JSON (H76-B-33N): "
            f"{exc}") from exc
    if not isinstance(document, Mapping):
        raise ChainCorruptionError(
            f"confirmed segment {name!r} of journal {journal_key!r} is "
            "not a mapping (H76-B-33N)")
    try:
        validate_segment_schema(document, segment_fields=SEGMENT_FIELDS)
    except ValueError as exc:
        raise ChainCorruptionError(
            f"confirmed segment {name!r} of journal {journal_key!r} "
            "violates the closed segment v1 schema "
            f"(exactly {len(SEGMENT_FIELDS)} fields) (H76-B-33N): "
            f"{exc}") from exc
    try:
        verify_document_stamp(document)
    except Exception as exc:
        raise ChainCorruptionError(
            f"confirmed segment {name!r} of journal {journal_key!r} "
            "content_sha256 stamp does not verify (tamper evidence, "
            f"H2) (H76-B-33N): {exc}") from exc
    if document["flush_generation"] != generation:
        raise ChainCorruptionError(
            f"segment {name!r} flush_generation "
            f"{document['flush_generation']!r} != listing generation "
            f"{generation} of journal {journal_key!r} (H76-B-33N)")
    if document["journal_id"] != JOURNAL_ID_BY_KEY[journal_key]:
        raise ChainCorruptionError(
            f"segment {name!r} journal_id {document['journal_id']!r} != "
            f"{JOURNAL_ID_BY_KEY[journal_key]!r} (H76-B-33N)")
    if document["flush_phase"] != FLUSH_PHASE_BY_KEY[journal_key]:
        raise ChainCorruptionError(
            f"segment {name!r} flush_phase "
            f"{document['flush_phase']!r} != "
            f"{FLUSH_PHASE_BY_KEY[journal_key]!r} (H76-B-33N)")
    records = document["records"]
    for record in records:
        try:
            validate_record_envelope(record)
        except ValueError as exc:
            raise ChainCorruptionError(
                f"segment {name!r} of journal {journal_key!r} records "
                "must carry the exact 8-field journal envelope "
                f"(H76-B-33N): {exc}") from exc
    first_index = records[0]["record_index"]
    last_index = records[-1]["record_index"]
    if document["record_count"] != len(records):
        raise ChainCorruptionError(
            f"segment {name!r} record_count "
            f"{document['record_count']!r} != len(records) "
            f"{len(records)} (H76-B-33N)")
    if document["first_record_index"] != first_index or \
            document["last_record_index"] != last_index:
        raise ChainCorruptionError(
            f"segment {name!r} first/last_record_index disagree with "
            f"its records (H76-B-33N)")
    for record_position, record in enumerate(records):
        expected_index = first_index + record_position
        if record["record_index"] != expected_index:
            raise ChainCorruptionError(
                f"segment {name!r} records are not adjacent in original "
                f"order: position {record_position} expected "
                f"record_index {expected_index}, got "
                f"{record['record_index']} (no sorting is ever applied "
                "to mask the error) (INDEX_DISCONTINUITY; "
                "H76-B-14/22-семантика)")
    if document["first_record_sha256"] != records[0]["record_sha256"] \
            or document["last_record_sha256"] != \
            records[-1]["record_sha256"]:
        raise ChainCorruptionError(
            f"segment {name!r} first/last_record_sha256 disagree with "
            f"the verbatim record values (H76-B-33N)")
    recomputed = compute_segment_digest(journal_key, records)
    if recomputed != document["segment_digest"]:
        raise ChainCorruptionError(
            f"segment {name!r} segment_digest mismatch: recomputed "
            f"{recomputed!r}, declared "
            f"{document['segment_digest']!r} (H76-B-33N)")
    if recomputed != seg_entry["segment_digest"]:
        raise ChainCorruptionError(
            f"segment {name!r} segment_digest mismatch with the "
            f"confirmed metadata-{generation:06d} listing: recomputed "
            f"{recomputed!r}, metadata "
            f"{seg_entry['segment_digest']!r} (H76-B-33N; storage "
            "changed between R5 validation and replay — fail-closed)")
    expected_prev = GENESIS if position == 0 \
        else previous_document["segment_digest"]
    if document["prev_segment_digest"] != expected_prev:
        raise ChainCorruptionError(
            f"segment {name!r} prev_segment_digest mismatch for "
            f"journal {journal_key!r}: declared "
            f"{document['prev_segment_digest']!r}, expected "
            f"{expected_prev!r} (H76-B-33N)")
    if document["journal_local_generation"] != position + 1:
        raise ChainCorruptionError(
            f"segment {name!r} journal_local_generation "
            f"{document['journal_local_generation']!r} != "
            f"{position + 1} (the confirmed segment sequence of "
            f"journal {journal_key!r} must be consecutive; Q1) "
            "(H76-B-33N)")
    if seg_entry["first_record_index"] != first_index or \
            seg_entry["last_record_index"] != last_index:
        raise ChainCorruptionError(
            f"metadata-{generation:06d}.journals.{journal_key}"
            f".segments[0] boundary disagrees with the actual segment "
            f"{name!r} (H76-B-33N)")
    if position == 0 and first_index != 0:
        raise ChainCorruptionError(
            f"first confirmed segment of journal {journal_key!r} starts "
            f"at record_index {first_index}; the journal history must "
            "start at 0 (INDEX_DISCONTINUITY; H76-B-14/22-семантика)")
    if position > 0 and first_index != \
            previous_document["last_record_index"] + 1:
        raise ChainCorruptionError(
            f"segment {name!r} first_record_index {first_index} != "
            "previous confirmed segment last_record_index + 1 "
            f"({previous_document['last_record_index'] + 1}) for "
            f"journal {journal_key!r} (INDEX_DISCONTINUITY; "
            "H76-B-14/22-семантика)")
    return document


def _restore_one_journal(recovery_report, root_path: str, journal_key: str,
                         confirmed_generation: int,
                         metadata_documents, journal) \
        -> JournalReplayEvidence:
    """R6-2/R6-3/R6-4 + R6-5 для ОДНОГО журнала: ПОВТОРНАЯ проверка
    каждого подтверждённого сегмента (перечни metadata(1..K) — только
    до границы; кандидат N-07(v) не читается) и ТОЛЬКО затем
    restore_records (публичный контракт C-1; исходный порядок
    конкатенации поколений сохраняется — никакой сортировки; restore
    не вызывается, пока не завершены ВСЕ проверки этого журнала),
    пост-проверки N5 (verify_continuity; счётчик против границы R5;
    segment-якорь R5 полной тройкой; дайджест-сверка journal.digest()
    против независимого пересчёта). Для EJ — дополнительно полный
    проход verify_record (Stage 0 §5 п.2)."""
    boundary_index, boundary_name, boundary_digest = \
        _confirmed_boundary_entry(recovery_report, journal_key)
    # --- подтверждённые перечни сегментов журнала (metadata 1..K) ------
    listings = []
    for generation, document in enumerate(metadata_documents, start=1):
        journals_entry = document.get("journals")
        if not isinstance(journals_entry, Mapping) or \
                journal_key not in journals_entry:
            raise ChainCorruptionError(
                f"metadata-{generation:06d} lacks the {journal_key!r} "
                "journal entry (H76-B-33N)")
        segments = journals_entry[journal_key].get("segments")
        if segments:
            listings.append((generation, segments[0]))
    journal_dir = ensure_component_directory(
        root_path, JOURNALS_DIRNAME, JOURNAL_DIRECTORY_BY_KEY[journal_key])
    raw_records = []
    segment_names = []
    previous_document = None
    last_document = None
    for position, (generation, seg_entry) in enumerate(listings):
        # --- R6-A: повторная проверка КАЖДОГО сегмента (включая
        # --- первый и все промежуточные) до передачи записей ----------
        document = _reverify_segment(
            root_path, journal_key, journal_dir, position, generation,
            seg_entry, previous_document)
        raw_records.extend(document["records"])
        segment_names.append(seg_entry["segment_name"])
        previous_document = document
        last_document = document
    # --- потребление границы R5: полная тройка (index, имя, digest) ---
    computed_boundary = (last_document["last_record_index"],
                         segment_names[-1],
                         last_document["segment_digest"]) \
        if last_document is not None else (-1, None, None)
    if computed_boundary != (boundary_index, boundary_name,
                             boundary_digest):
        raise ChainCorruptionError(
            f"journal {journal_key!r}: the last confirmed segment read "
            f"at replay time {computed_boundary!r} disagrees with the "
            "R5-validated boundary "
            f"{(boundary_index, boundary_name, boundary_digest)!r} "
            "(H76-B-33N; storage changed between R5 validation and "
            "replay — fail-closed)")
    # --- R6-2/3/4: restore_records (публичный контракт C-1) ------------
    journal.restore_records(raw_records)
    # --- R6-5: пост-проверки N5 (публичные API журнала) ---------------
    journal.verify_continuity()
    if journal.count() != boundary_index + 1:
        raise ChainCorruptionError(
            f"journal {journal_key!r}: restored record count "
            f"{journal.count()} disagrees with the R5-confirmed boundary "
            f"last_record_index {boundary_index} (expected "
            f"{boundary_index + 1}) (H76-B-22; no re-indexing, no "
            "padding)")
    recomputed = compute_segment_digest(journal_key, raw_records)
    digest = journal.digest()
    if digest != recomputed:
        raise ChainCorruptionError(
            f"journal {journal_key!r}: journal.digest() {digest!r} "
            "disagrees with the independent recomputation from the raw "
            f"confirmed segment records {recomputed!r} (H76-B-11; "
            "digest composition of the source unchanged, R-04)")
    if journal_key == "ej":
        for record in journal.all_records():
            journal.verify_record(record)
    return JournalReplayEvidence(
        journal_key=journal_key,
        restored_records=journal.count(),
        journal_digest=digest,
        continuity_verified=True,
        boundary_last_record_index=boundary_index,
        boundary_records_match=True,
        boundary_last_segment_name=boundary_name,
        boundary_last_segment_digest=boundary_digest,
        segment_anchor_match=True,
        digest_recompute_match=True,
        segments_restored=tuple(segment_names),
    )


def run_replay(recovery_report, *, vpm, ledger, execution_journal,
               engine_factory, execution_config_sha256,
               audit_config_sha256, run_spec_sha256,
               slot_identities) -> ReplayResult:
    """N5 REPLAY — восстановление трёх журналов из валидированной R5
    границы K (документ 2 §7 N5; документ 5 §3 Шаг 4; Stage 0 §5–§7;
    план R6/R7 §4.2 R6-1..R6-9).

    Входы:
      * recovery_report — RecoveryReport R5 класса «валидированная
        COMPLETE-граница» (boundary_validated=True, outcome=None,
        confirmed_generation=K). Отчёт RECOVERY_BLOCKED (или отчёт без
        валидированной границы) → replay НЕ начинается: ни один журнал
        не изменяется, recover() слоёв не вызываются, возвращается
        BLOCKED-результат (документ 4 §7; BLOCKED→COMPLETE только
        владельческий путь).
      * vpm / ledger — СОЗДАННЫЕ ВЛАДЕЛЬЦЕМ пустые объекты слоёв
        (композиция H7.3/H7.4 с пустыми собственными журналами);
        vpm.recover()/ledger.recover() реплеируют РОВНО собственные
        PJ/AJ после restore (Stage 0 §6/§7).
      * execution_journal — СОЗДАННЫЙ ВЛАДЕЛЬЦЕМ ПУСТОЙ
        ExecutionJournal (журнал движка до связывания с движком).
      * engine_factory — владельческая фабрика движка:
        callable(execution_journal) → ExecutionEngine. Контракт
        composition PD-13/L2 [ФАКТ virtual_execution/engine.py:174-176]:
        движок, созданный над ПУСТЫМ журналом, стартует в
        RECOVERED_EMPTY и его recover() идемпотентно no-op; движок,
        созданный над НЕПУСТЫМ (восстановленным) журналом, стартует в
        UNRECOVERED и recover() исполняет полный replay реестров.
        Поэтому владелец строит движок над УЖЕ восстановленным EJ —
        фабрика вызывается N5 СТРОГО после restore EJ и пост-проверок
        R6-5, ДО вызова engine.recover(). Никаких приватных мутаций
        движка (документ 4 §7).
      * execution_config_sha256 / audit_config_sha256 /
        run_spec_sha256 — якоря композиции владельца (конфигурация
        запуска; Mode N: metadata-якоря отсутствуют — план R5 §19.1).
      * slot_identities — Mapping rid → SlotIdentity из конфигурации
        запуска владельца (C-2/OD-H76-2; register_slot_identity).

    Порядок строго детерминирован: R6-1 предусловие (+ R6-A:
    перепроверка якоря подтверждённых данных — metadata prev-связи,
    ack(K), bind, границы R5; + R6-B: no-follow гейты КАЖДОГО
    читаемого подтверждённого артефакта — metadata 1..K перед
    R4-ридером и ack(K) при чтении якоря) → R6-2 PJ (+ R6-A:
    повторная проверка КАЖДОГО сегмента против подтверждённых
    перечней metadata через no-follow гейт R6-B; restore — только
    после всех проверок журнала) →
    R6-3 EJ (исходный порядок конкатенации поколений) → R6-4 AJ →
    R6-5 пост-проверки → R6-6 engine_factory(EJ) + config identity +
    engine.recover() → R6-7 slot re-registration + vpm.recover()
    (РОВНО ОДИН вызов; vpm_recover_calls ∈ {0,1} — ED-30/H76-C-10) →
    R6-8 ledger.recover() + verify_chain() == VERIFIED (H76-C-7) →
    R6-9 ReplayResult. states_executed обновляется В МОМЕНТ
    фактического завершения соответствующего этапа машины (2.5/2.6/2.7
    — включая гейты статусов); при отказе этапа состояние не
    добавляется; уже завершённые этапы сохраняются в отчёте (R6-A
    Correction B; нормативный порядок и перечень состояний не
    меняются).

    Отказы: любой отказ шага → детерминированный BLOCKED-результат с
    инвентарём (ErrorEntry: класс закрытой модели + код закрытого
    словаря + состояние машины); ошибки слоёв передаются как классы
    закрытой модели документ 4 §6; никаких новых публичных ошибок.
    Нарушение контракта ВЫЗОВА (типы аргументов) → стандартный
    ValueError (прецедент run_recovery; нарушение предусловия вызова).

    Read-only: ни одной дисковой мутации (план §4.4); устойчивость к
    повторному запуску — рестарт с нуля на свежей композиции владельца
    (машина §5)."""
    # --- контракты вызова (ValueError; прецедент run_recovery) ---------
    if not isinstance(recovery_report, RecoveryReport):
        raise ValueError(
            "recovery_report: ожидается RecoveryReport R5 (durable_"
            f"persistence.recovery.results); получено "
            f"{type(recovery_report).__name__}")
    for name, obj in (("vpm", vpm), ("ledger", ledger)):
        if obj is None or not callable(getattr(obj, "recover", None)) or \
                not hasattr(obj, "recovery_status") or \
                not hasattr(obj, "journal") or \
                not hasattr(obj, "config_sha256"):
            got = type(obj).__name__ if obj is not None else None
            raise ValueError(
                f"{name}: ожидается объект композиции владельца с "
                "публичным протоколом recover()/recovery_status/journal/"
                f"config_sha256; получено {got}")
    if not callable(engine_factory):
        raise ValueError(
            "engine_factory: ожидается владельческая фабрика движка "
            "callable(execution_journal) -> ExecutionEngine (контракт "
            "PD-13/L2: движок строится над УЖЕ восстановленным EJ); "
            f"получено {type(engine_factory).__name__}")
    _JOURNAL_PROTOCOL = ("restore_records", "all_records", "count",
                         "digest", "verify_continuity", "verify_record")
    if execution_journal is None or \
            any(not callable(getattr(execution_journal, name, None))
                for name in _JOURNAL_PROTOCOL):
        got = type(execution_journal).__name__ \
            if execution_journal is not None else None
        raise ValueError(
            "execution_journal: ожидается СОЗДАННЫЙ ВЛАДЕЛЬЦЕМ ПУСТОЙ "
            "ExecutionJournal (публичный протокол restore_records/"
            f"all_records/count/digest/verify_continuity/verify_record); "
            f"получено {got}")
    for name, anchor in (("execution_config_sha256",
                          execution_config_sha256),
                         ("audit_config_sha256", audit_config_sha256),
                         ("run_spec_sha256", run_spec_sha256)):
        if not _is_hex64(anchor):
            raise ValueError(
                f"{name}: ожидается SHA-256 hex64-якорь конфигурации "
                f"запуска; получено {anchor!r}")
    if not isinstance(slot_identities, Mapping):
        raise ValueError(
            "slot_identities: ожидается Mapping rid → SlotIdentity "
            f"(конфигурация запуска владельца); получено "
            f"{type(slot_identities).__name__}")
    for rid, identity in slot_identities.items():
        if not isinstance(rid, str) or not rid:
            raise ValueError(
                f"slot_identities: ключ rid — ожидается непустая строка; "
                f"получено {rid!r}")
        if identity is None or not hasattr(identity, "as_dict"):
            got = type(identity).__name__ if identity is not None \
                else None
            raise ValueError(
                f"slot_identities[{rid!r}]: ожидается SlotIdentity "
                "(public virtual_position model); получено "
                f"{got}")

    # --- R6-1: предусловие — валидированная COMPLETE-граница R5 --------
    if recovery_report.outcome == RecoveryOutcome.RECOVERY_BLOCKED or \
            not recovery_report.boundary_validated or \
            recovery_report.outcome is not None or \
            recovery_report.confirmed_generation is None:
        errors = list(recovery_report.errors)
        errors.append(ErrorEntry(
            stage="STARTUP",
            error_type="RecoveryReport (R5) не является валидированной "
                       "COMPLETE-границей",
            h76_code=None,
            message=(
                "N5 REPLAY не начинается: R5-отчёт не несёт "
                "валидированной COMPLETE-границы "
                f"(outcome={recovery_report.outcome!r}, "
                f"boundary_validated="
                f"{recovery_report.boundary_validated!r}, "
                f"confirmed_generation="
                f"{recovery_report.confirmed_generation!r}); ни один "
                "журнал не изменён, recover() слоёв не вызывались "
                "(документ 4 §7; BLOCKED→COMPLETE — только "
                "владельческий путь)"),
        ))
        return _blocked_result(
            recovery_report, errors, (), journals={}, states_executed=(),
            engine_status=None, vpm_status=None, ledger_status=None,
            vpm_recover_calls=0, slot_registrations=(),
            verify_chain_status=None, last_audit=None,
            run_spec_anchor_check="NOT_CHECKED")

    confirmed_generation = recovery_report.confirmed_generation
    root_path = recovery_report.root_path
    errors = []
    warnings = []
    evidences = {}
    states_executed = []
    engine_status = None
    vpm_status = None
    ledger_status = None
    vpm_recover_calls = 0
    slot_registrations = []
    verify_chain_status = None
    last_audit = None
    run_spec_anchor_check = "NOT_CHECKED"

    def _fail(exc: BaseException, stage: str) -> None:
        errors.append(ErrorEntry(
            stage=stage,
            error_type=type(exc).__name__,
            h76_code=_h76_code_for(exc, stage),
            message=str(exc),
        ))

    # --- R6-2..R6-5: restore PJ → EJ → AJ + пост-проверки N5 -----------
    # --- R6-A: якорь подтверждённых данных перепроверяется в момент
    # --- чтения R6 (metadata prev-связи + ack(K) + bind + границы R5) --
    try:
        metadata_documents = []
        for generation in range(1, confirmed_generation + 1):
            # R6-B: no-follow гейт metadata(generation) перед публичным
            # R4-ридером (переадресация — fail-closed; отсутствие/
            # не-регулярность классифицирует сам R4 без изменений).
            _gate_confirmed_metadata_path(root_path, generation)
            metadata_documents.append(
                read_confirmed_metadata_document(root_path, generation))
        _reverify_confirmed_anchor(root_path, confirmed_generation,
                                   metadata_documents, recovery_report)
    except Exception as exc:
        if not _is_closed_model_failure(exc):
            raise
        _fail(exc, _STATE_JOURNAL)
        return _blocked_result(
            recovery_report, errors, warnings, journals=dict(evidences),
            states_executed=states_executed, engine_status=engine_status,
            vpm_status=vpm_status, ledger_status=ledger_status,
            vpm_recover_calls=vpm_recover_calls,
            slot_registrations=slot_registrations,
            verify_chain_status=verify_chain_status,
            last_audit=last_audit, run_spec_anchor_check=run_spec_anchor_check)

    for journal_key, stage in (("pj", _STATE_JOURNAL),):
        try:
            evidences[journal_key] = _restore_one_journal(
                recovery_report, root_path, journal_key,
                confirmed_generation, metadata_documents, vpm.journal)
        except Exception as exc:
            if not _is_closed_model_failure(exc):
                raise
            _fail(exc, stage)
            return _blocked_result(
                recovery_report, errors, warnings,
                journals=dict(evidences), states_executed=states_executed,
                engine_status=engine_status, vpm_status=vpm_status,
                ledger_status=ledger_status,
                vpm_recover_calls=vpm_recover_calls,
                slot_registrations=slot_registrations,
                verify_chain_status=verify_chain_status,
                last_audit=last_audit,
                run_spec_anchor_check=run_spec_anchor_check)

    try:
        evidences["ej"] = _restore_one_journal(
            recovery_report, root_path, "ej", confirmed_generation,
            metadata_documents, execution_journal)
    except Exception as exc:
        if not _is_closed_model_failure(exc):
            raise
        _fail(exc, _STATE_JOURNAL)
        return _blocked_result(
            recovery_report, errors, warnings, journals=dict(evidences),
            states_executed=states_executed, engine_status=engine_status,
            vpm_status=vpm_status, ledger_status=ledger_status,
            vpm_recover_calls=vpm_recover_calls,
            slot_registrations=slot_registrations,
            verify_chain_status=verify_chain_status,
            last_audit=last_audit, run_spec_anchor_check=run_spec_anchor_check)

    try:
        evidences["aj"] = _restore_one_journal(
            recovery_report, root_path, "aj", confirmed_generation,
            metadata_documents, ledger.journal)
    except Exception as exc:
        if not _is_closed_model_failure(exc):
            raise
        _fail(exc, _STATE_JOURNAL)
        return _blocked_result(
            recovery_report, errors, warnings, journals=dict(evidences),
            states_executed=states_executed, engine_status=engine_status,
            vpm_status=vpm_status, ledger_status=ledger_status,
            vpm_recover_calls=vpm_recover_calls,
            slot_registrations=slot_registrations,
            verify_chain_status=verify_chain_status,
            last_audit=last_audit,
            run_spec_anchor_check=run_spec_anchor_check)

    # --- R6-6: машина 2.5 — engine над восстановленным EJ (PD-13/L2),
    # --- config identity + engine.recover() ---------------------------
    try:
        engine = engine_factory(execution_journal)
    except Exception as exc:
        if not _is_closed_model_failure(exc):
            raise
        _fail(exc, _STATE_JOURNAL)
        return _blocked_result(
            recovery_report, errors, warnings, journals=dict(evidences),
            states_executed=states_executed, engine_status=engine_status,
            vpm_status=vpm_status, ledger_status=ledger_status,
            vpm_recover_calls=vpm_recover_calls,
            slot_registrations=slot_registrations,
            verify_chain_status=verify_chain_status,
            last_audit=last_audit,
            run_spec_anchor_check=run_spec_anchor_check)
    if not callable(getattr(engine, "recover", None)) or \
            not hasattr(engine, "recovery_status") or \
            not hasattr(engine, "config_sha256"):
        got = type(engine).__name__ if engine is not None else None
        errors.append(ErrorEntry(
            stage=_STATE_JOURNAL,
            error_type="ValueError-семантика контракта вызова: "
                       "engine_factory вернула объект без публичного "
                       "протокола recover()/recovery_status/"
                       "config_sha256",
            h76_code=None,
            message=(
                "engine_factory вернула "
                f"{got!r} — ожидается объект движка H7.5 с публичным "
                "протоколом recover()/recovery_status/config_sha256"),
        ))
        return _blocked_result(
            recovery_report, errors, warnings, journals=dict(evidences),
            states_executed=states_executed, engine_status=engine_status,
            vpm_status=vpm_status, ledger_status=ledger_status,
            vpm_recover_calls=vpm_recover_calls,
            slot_registrations=slot_registrations,
            verify_chain_status=verify_chain_status,
            last_audit=last_audit,
            run_spec_anchor_check=run_spec_anchor_check)
    if engine.config_sha256 != execution_config_sha256:
        errors.append(ErrorEntry(
            stage=_STATE_JOURNAL,
            error_type="H76-B-19 (CONFIG_IDENTITY_MISMATCH; класса в "
                       "закрытой модели нет — семантическая ссылка)",
            h76_code="H76-B-19",
            message=(
                "execution_config_sha256 композиции "
                f"{engine.config_sha256!r} не совпадает с якорем "
                f"конфигурации запуска владельца "
                f"{execution_config_sha256!r} (Stage 0 §5 п.3; Mode N: "
                "якорь — из композиции владельца, план R5 §19.1); "
                "engine.recover() не вызывался"),
        ))
        return _blocked_result(
            recovery_report, errors, warnings, journals=dict(evidences),
            states_executed=states_executed, engine_status=engine_status,
            vpm_status=vpm_status, ledger_status=ledger_status,
            vpm_recover_calls=vpm_recover_calls,
            slot_registrations=slot_registrations,
            verify_chain_status=verify_chain_status,
            last_audit=last_audit,
            run_spec_anchor_check=run_spec_anchor_check)
    try:
        engine.recover()
    except Exception as exc:
        if not _is_closed_model_failure(exc):
            raise
        _fail(exc, _STATE_JOURNAL)
        return _blocked_result(
            recovery_report, errors, warnings, journals=dict(evidences),
            states_executed=states_executed, engine_status=engine_status,
            vpm_status=vpm_status, ledger_status=ledger_status,
            vpm_recover_calls=vpm_recover_calls,
            slot_registrations=slot_registrations,
            verify_chain_status=verify_chain_status,
            last_audit=last_audit,
            run_spec_anchor_check=run_spec_anchor_check)
    engine_status = engine.recovery_status
    if engine_status not in _LAYER_RECOVERED_STATUSES:
        errors.append(ErrorEntry(
            stage=_STATE_JOURNAL,
            error_type="H76-B-26-семантика: recovery_status движка вне "
                       "{RECOVERED, RECOVERED_EMPTY} (гейт Stage 0 §5 "
                       "п.3)",
            h76_code="H76-B-26",
            message=(
                f"engine.recovery_status == {engine_status!r} после "
                "recover(); ожидается RECOVERED или RECOVERED_EMPTY "
                "(Stage 0 §5 п.3; машина §2.5)"),
        ))
        return _blocked_result(
            recovery_report, errors, warnings, journals=dict(evidences),
            states_executed=states_executed, engine_status=engine_status,
            vpm_status=vpm_status, ledger_status=ledger_status,
            vpm_recover_calls=vpm_recover_calls,
            slot_registrations=slot_registrations,
            verify_chain_status=verify_chain_status,
            last_audit=last_audit,
            run_spec_anchor_check=run_spec_anchor_check)
    # --- R6-A (Correction B): состояние 2.5 фиксируется ТОЛЬКО теперь —
    # --- после фактического завершения ВСЕЙ операции этапа (restore
    # --- PJ/EJ/AJ + пост-проверки + композиция движка + якорь
    # --- конфигурации + engine.recover() + гейт статуса; машина §2.5
    # --- «Успешный переход»); при отказе любого шага этапа состояние
    # --- НЕ добавляется, уже добавленные состояния сохраняются
    states_executed.append(_STATE_JOURNAL)

    # --- R6-7: машина 2.6 — slot re-registration + vpm.recover() -------
    try:
        for rid in sorted(slot_identities):
            vpm.register_slot_identity(runtime_instance_id=rid,
                                       identity=slot_identities[rid])
            slot_registrations.append(rid)
    except Exception as exc:
        if not _is_closed_model_failure(exc):
            raise
        _fail(exc, _STATE_POSITION)
        return _blocked_result(
            recovery_report, errors, warnings, journals=dict(evidences),
            states_executed=states_executed, engine_status=engine_status,
            vpm_status=vpm_status, ledger_status=ledger_status,
            vpm_recover_calls=vpm_recover_calls,
            slot_registrations=slot_registrations,
            verify_chain_status=verify_chain_status,
            last_audit=last_audit,
            run_spec_anchor_check=run_spec_anchor_check)
    try:
        vpm.recover()
        vpm_recover_calls = 1  # РОВНО ОДИН глобальный вызов (ED-30)
    except Exception as exc:
        if not _is_closed_model_failure(exc):
            raise
        _fail(exc, _STATE_POSITION)
        vpm_recover_calls = 1
        return _blocked_result(
            recovery_report, errors, warnings, journals=dict(evidences),
            states_executed=states_executed, engine_status=engine_status,
            vpm_status=vpm_status, ledger_status=ledger_status,
            vpm_recover_calls=vpm_recover_calls,
            slot_registrations=slot_registrations,
            verify_chain_status=verify_chain_status,
            last_audit=last_audit,
            run_spec_anchor_check=run_spec_anchor_check)
    vpm_status = vpm.recovery_status
    if vpm_status not in _LAYER_RECOVERED_STATUSES:
        errors.append(ErrorEntry(
            stage=_STATE_POSITION,
            error_type="H76-B-25-семантика: recovery_status VPM вне "
                       "{RECOVERED, RECOVERED_EMPTY} (гейт Stage 0 §6 "
                       "п.2)",
            h76_code="H76-B-25",
            message=(
                f"vpm.recovery_status == {vpm_status!r} после recover(); "
                "ожидается RECOVERED или RECOVERED_EMPTY (Stage 0 §6 "
                "п.2; машина §2.6)"),
        ))
        return _blocked_result(
            recovery_report, errors, warnings, journals=dict(evidences),
            states_executed=states_executed, engine_status=engine_status,
            vpm_status=vpm_status, ledger_status=ledger_status,
            vpm_recover_calls=vpm_recover_calls,
            slot_registrations=slot_registrations,
            verify_chain_status=verify_chain_status,
            last_audit=last_audit,
            run_spec_anchor_check=run_spec_anchor_check)
    # --- R6-A (Correction B): состояние 2.6 фиксируется ТОЛЬКО после
    # --- успешного завершения операции этапа (slot re-registration +
    # --- vpm.recover() + гейт статуса; машина §2.6 «Успешный переход»)
    states_executed.append(_STATE_POSITION)

    # --- R6-8: машина 2.7 — якоря + ledger.recover() + verify_chain ----
    if ledger.config_sha256 != audit_config_sha256:
        errors.append(ErrorEntry(
            stage=_STATE_AUDIT,
            error_type="H76-B-19 (CONFIG_IDENTITY_MISMATCH; класса в "
                       "закрытой модели нет — семантическая ссылка)",
            h76_code="H76-B-19",
            message=(
                "audit_config_sha256 композиции "
                f"{ledger.config_sha256!r} не совпадает с якорем "
                f"конфигурации запуска владельца "
                f"{audit_config_sha256!r} (Stage 0 §7 п.1; Mode N: "
                "якорь — из композиции владельца, план R5 §19.1); "
                "ledger.recover() не вызывался"),
        ))
        return _blocked_result(
            recovery_report, errors, warnings, journals=dict(evidences),
            states_executed=states_executed, engine_status=engine_status,
            vpm_status=vpm_status, ledger_status=ledger_status,
            vpm_recover_calls=vpm_recover_calls,
            slot_registrations=slot_registrations,
            verify_chain_status=verify_chain_status,
            last_audit=last_audit,
            run_spec_anchor_check=run_spec_anchor_check)
    try:
        ledger.recover()
    except Exception as exc:
        if not _is_closed_model_failure(exc):
            raise
        _fail(exc, _STATE_AUDIT)
        return _blocked_result(
            recovery_report, errors, warnings, journals=dict(evidences),
            states_executed=states_executed, engine_status=engine_status,
            vpm_status=vpm_status, ledger_status=ledger_status,
            vpm_recover_calls=vpm_recover_calls,
            slot_registrations=slot_registrations,
            verify_chain_status=verify_chain_status,
            last_audit=last_audit,
            run_spec_anchor_check=run_spec_anchor_check)
    ledger_status = ledger.recovery_status
    if ledger_status not in _LAYER_RECOVERED_STATUSES:
        errors.append(ErrorEntry(
            stage=_STATE_AUDIT,
            error_type="H76-B-23-семантика: recovery_status Ledger вне "
                       "{RECOVERED, RECOVERED_EMPTY} (гейт Stage 0 §7 "
                       "п.2)",
            h76_code="H76-B-23",
            message=(
                f"ledger.recovery_status == {ledger_status!r} после "
                "recover(); ожидается RECOVERED или RECOVERED_EMPTY "
                "(Stage 0 §7 п.2; машина §2.7)"),
        ))
        return _blocked_result(
            recovery_report, errors, warnings, journals=dict(evidences),
            states_executed=states_executed, engine_status=engine_status,
            vpm_status=vpm_status, ledger_status=ledger_status,
            vpm_recover_calls=vpm_recover_calls,
            slot_registrations=slot_registrations,
            verify_chain_status=verify_chain_status,
            last_audit=last_audit,
            run_spec_anchor_check=run_spec_anchor_check)
    # --- R6-A (Correction B): отказ verify_chain() — ТА ЖЕ закрытая
    # --- модель, что и у остальных ветвей (прецедент ledger.recover()
    # --- выше): классифицируется в BLOCKED-инварь С сохранением уже
    # --- выполненных этапов/статусов; иные исключения (дефект
    # --- программирования) передаются как есть. Раньше это
    # --- пространство не имело обработки — отчёт терялся целиком.
    try:
        verification = ledger.verify_chain()
    except Exception as exc:
        if not _is_closed_model_failure(exc):
            raise
        _fail(exc, _STATE_AUDIT)
        return _blocked_result(
            recovery_report, errors, warnings, journals=dict(evidences),
            states_executed=states_executed, engine_status=engine_status,
            vpm_status=vpm_status, ledger_status=ledger_status,
            vpm_recover_calls=vpm_recover_calls,
            slot_registrations=slot_registrations,
            verify_chain_status=verify_chain_status,
            last_audit=last_audit,
            run_spec_anchor_check=run_spec_anchor_check)
    verify_chain_status = verification.status
    if verify_chain_status != "VERIFIED":
        errors.append(ErrorEntry(
            stage=_STATE_AUDIT,
            error_type="H76-B-23 (AUDIT_CHAIN_BROKEN; H76-C-7)",
            h76_code="H76-B-23",
            message=(
                "verify_chain() вернула "
                f"{verify_chain_status!r} (ожидалось РОВНО 'VERIFIED'; "
                "Stage 0 §7 п.3; машина §2.7)"),
        ))
        return _blocked_result(
            recovery_report, errors, warnings, journals=dict(evidences),
            states_executed=states_executed, engine_status=engine_status,
            vpm_status=vpm_status, ledger_status=ledger_status,
            vpm_recover_calls=vpm_recover_calls,
            slot_registrations=slot_registrations,
            verify_chain_status=verify_chain_status,
            last_audit=last_audit,
            run_spec_anchor_check=run_spec_anchor_check)
    last_audit = ledger.last_audit_sha256()
    # run_spec_sha256 — якорное равенство с подтверждённой историей:
    # Mode N metadata-якорь отсутствует (закрытая схема R4-A); для
    # непустого AJ сверяется по run_identity записей chain (public
    # поверхность Ledger); для пустого AJ сверка с историей невозможна
    # и честно фиксируется.
    audit_records = ledger.journal.all_records()
    if audit_records:
        for position, record in enumerate(audit_records):
            payload = record.get("payload")
            run_identity = payload.get("run_identity") \
                if isinstance(payload, Mapping) else None
            actual = run_identity.get("run_identity_sha256") \
                if isinstance(run_identity, Mapping) else None
            if actual != run_spec_sha256:
                errors.append(ErrorEntry(
                    stage=_STATE_AUDIT,
                    error_type="H76-B-19 (RUN/CONFIG_IDENTITY_MISMATCH; "
                               "класса в закрытой модели нет — "
                               "семантическая ссылка)",
                    h76_code="H76-B-19",
                    message=(
                        "run_spec_sha256 якорь конфигурации запуска "
                        f"{run_spec_sha256!r} не совпадает с "
                        "run_identity_sha256 записи chain на позиции "
                        f"{position} ({actual!r}) — чужой прогон не "
                        "продолжается (Stage 0 §7 п.1; AL-13)"),
                ))
                return _blocked_result(
                    recovery_report, errors, warnings,
                    journals=dict(evidences),
                    states_executed=states_executed,
                    engine_status=engine_status, vpm_status=vpm_status,
                    ledger_status=ledger_status,
                    vpm_recover_calls=vpm_recover_calls,
                    slot_registrations=slot_registrations,
                    verify_chain_status=verify_chain_status,
                    last_audit=last_audit,
                    run_spec_anchor_check=run_spec_anchor_check)
        run_spec_anchor_check = "VERIFIED_BY_CHAIN_RECORDS"
    else:
        run_spec_anchor_check = "NOT_APPLICABLE_EMPTY_JOURNAL"
    # --- R6-A (Correction B): состояние 2.7 фиксируется ТОЛЬКО после
    # --- успешного завершения операции этапа (якорь конфигурации
    # --- аудита + ledger.recover() + гейт статуса +
    # --- verify_chain == VERIFIED + run_spec-якорь по chain-записям;
    # --- машина §2.7 «Успешный переход»)
    states_executed.append(_STATE_AUDIT)

    # --- R6-9: результат N5 (validated; НЕ терминальная приёмка) -------
    candidate = recovery_report.partial_ack_candidate
    warnings = []
    if candidate is not None:
        warnings.append(
            "Кандидат частичного ACK N-07(v) поколения "
            f"{candidate.generation:06d} присутствует и "
            "ЗАДОКУМЕНТИРОВАН, но НЕ принят: confirmed boundary "
            f"остаётся K={confirmed_generation}; сегменты за границей "
            "не читались и в restore не входили (досье §3 Q2/Q6; "
            "ack_chain.py:268–269; N-07(v) не выбран — досье §9.4)")
    return ReplayResult(
        root_path=root_path,
        confirmed_generation=confirmed_generation,
        replay_validated=True,
        outcome=None,  # RECOVERY_COMPLETE в R6 НЕ эмитируется (R7-8)
        states_executed=tuple(states_executed),
        states_pending=STATES_PENDING_R6,
        journals=dict(evidences),
        engine_recovery_status=engine_status,
        vpm_recovery_status=vpm_status,
        ledger_recovery_status=ledger_status,
        vpm_recover_calls=vpm_recover_calls,
        slot_registrations=tuple(slot_registrations),
        verify_chain_status=verify_chain_status,
        last_audit_sha256=last_audit,
        run_spec_anchor_check=run_spec_anchor_check,
        partial_ack_candidate_generation=(
            candidate.generation if candidate is not None else None),
        mode_n_degradations=_MODE_N_DEGRADATIONS,
        checks_not_performed=_CHECKS_NOT_PERFORMED,
        errors=(),
        warnings=tuple(warnings),
    )
