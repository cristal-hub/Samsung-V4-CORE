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
#   * N0–N4 НЕ дублируются: граница K, целостность и валидность
#     приходят ТОЛЬКО из RecoveryReport R5 (потребление предусловия).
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
#   * каталоги/перечни — ensure_component_directory (публичная
#     поверхность R4);
#   * содержимое сегмента: публичной read-поверхности содержимого
#     сегмента в R3/R4/R5 НЕ существует (N4-верификатор R5 проверяет и
#     НЕ экспортирует содержимое; SegmentStore пишет, но не читает).
#     Поэтому здесь МИНИМАЛЬНОЕ чтение (open + строгий canonical parse
#     через flush-поверхность parse_canonical_bytes) БЕЗ повторения
#     гейтов N4 (схема/штамп H2/segment_digest-пересчёт сегментов
#     проверены R5; повторное исполнение N0–N4 запрещено планом §8.3
#     п.1). Расхождение прочитанного с валидированной границей R5
#     (TOCTOU/подмена между R5 и R6) классифицируется fail-closed.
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
import os
from typing import Any, Mapping, Optional, Tuple

from durable_persistence.flush import parse_canonical_bytes
from durable_persistence.flush.boundaries import (
    JOURNAL_DIRECTORY_BY_KEY,
    JOURNAL_KEYS,
    JOURNALS_DIRNAME,
    ensure_component_directory,
    read_confirmed_metadata_document,
)
from durable_persistence.flush.errors import (
    ChainCorruptionError,
    ConfirmedArtifactMissingError,
    PersistenceError,
)
from durable_persistence.flush.segment_store import compute_segment_digest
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
    if name == "StorageUnavailableError":
        return "H76-B-37N"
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


def _read_segment_document(root_path: str, journal_key: str,
                           segment_name: str) -> Mapping:
    """Минимальное чтение ПОДТВЕРЖДЁННОГО сегмента (см. докстринг
    модуля: публичной read-поверхности содержимого сегмента не
    существует; гейты N4 не повторяются). Отказы — закрытая модель:
    файл отсутствует → ConfirmedArtifactMissingError (H76-B-32N);
    строгий canonical parse не разрешается → ChainCorruptionError
    (H76-B-33N)."""
    journal_dir = ensure_component_directory(
        root_path, JOURNALS_DIRNAME, JOURNAL_DIRECTORY_BY_KEY[journal_key])
    path = os.path.join(journal_dir, segment_name)
    if not os.path.isfile(path):
        raise ConfirmedArtifactMissingError(
            f"confirmed segment {segment_name!r} of journal "
            f"{journal_key!r} is missing: {path!r} (H76-B-32N; the "
            "R5-validated boundary does not resolve at replay read "
            "time)")
    with open(path, "rb") as handle:
        raw = handle.read()
    try:
        document = parse_canonical_bytes(raw)
    except ValueError as exc:
        raise ChainCorruptionError(
            f"confirmed segment {segment_name!r} of journal "
            f"{journal_key!r} does not parse as strict canonical JSON "
            f"(H76-B-33N): {exc}") from exc
    if not isinstance(document, Mapping):
        raise ChainCorruptionError(
            f"confirmed segment {segment_name!r} of journal "
            f"{journal_key!r} is not a mapping (H76-B-33N)")
    return document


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


def _restore_one_journal(recovery_report, root_path: str, journal_key: str,
                         confirmed_generation: int,
                         metadata_documents, journal) \
        -> JournalReplayEvidence:
    """R6-2/R6-3/R6-4 + R6-5 для ОДНОГО журнала: чтение ПОДТВЕРЖДЁННЫХ
    сегментов (перечни metadata(1..K) — только до границы; кандидат
    N-07(v) не читается), restore_records (публичный контракт C-1;
    исходный порядок конкатенации сохраняется — никакой сортировки),
    пост-проверки N5 (verify_continuity; счётчик против границы R5;
    segment-якорь R5; дайджест-сверка journal.digest() против
    независимого пересчёта). Для EJ — дополнительно полный проход
    verify_record (Stage 0 §5 п.2)."""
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
    raw_records = []
    segment_names = []
    last_segment = (None, None)
    for generation, seg_entry in listings:
        name = seg_entry.get("segment_name")
        document = _read_segment_document(root_path, journal_key, name)
        records = document.get("records")
        if not isinstance(records, list):
            raise ChainCorruptionError(
                f"confirmed segment {name!r} of journal "
                f"{journal_key!r} carries no records list (H76-B-33N)")
        raw_records.extend(records)
        segment_names.append(name)
        last_segment = (name, document.get("segment_digest"))
    # --- потребление границы R5: сверка с валидированным якорем -------
    if last_segment != (boundary_name, boundary_digest):
        raise ChainCorruptionError(
            f"journal {journal_key!r}: the last confirmed segment read "
            f"at replay time {last_segment!r} disagrees with the "
            f"R5-validated boundary {(boundary_name, boundary_digest)!r} "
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

    Порядок строго детерминирован: R6-1 предусловие → R6-2 PJ →
    R6-3 EJ (исходный порядок конкатенации поколений) → R6-4 AJ →
    R6-5 пост-проверки → R6-6 engine_factory(EJ) + config identity +
    engine.recover() → R6-7 slot re-registration + vpm.recover()
    (РОВНО ОДИН вызов; vpm_recover_calls ∈ {0,1} — ED-30/H76-C-10) →
    R6-8 ledger.recover() + verify_chain() == VERIFIED (H76-C-7) →
    R6-9 ReplayResult.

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
    try:
        metadata_documents = []
        for generation in range(1, confirmed_generation + 1):
            metadata_documents.append(
                read_confirmed_metadata_document(root_path, generation))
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
    states_executed.append(_STATE_JOURNAL)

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
    verification = ledger.verify_chain()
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

    # --- R6-9: результат N5 (validated; НЕ терминальная приёмка) -------
    states_executed.append(_STATE_POSITION)
    states_executed.append(_STATE_AUDIT)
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
