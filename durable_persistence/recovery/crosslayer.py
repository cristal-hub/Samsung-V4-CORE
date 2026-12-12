# durable_persistence/recovery/crosslayer.py
# SAMSUNG V4 CORE — H7.6 — R7 — N6 CROSS_LAYER_VERIFICATION + N7 FINAL
# ACCEPTANCE (общая часть полного протокола восстановления; НЕ зависит
# от N-07(v); ветки A/B/C1/C2 НЕ реализуются — решение владельца НЕ
# принято, досье §9.4).
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Нормативные источники:
#   * R6_R7_ARCHITECTURE_PLAN.md §5 (архитектура R7; поток R7-1..R7-9),
#     §5.3 (RESET-классификация), §5.5 (контракт вывода
#     FinalRecoveryReport), §6.1 (общая архитектура, независимая от
#     N-07(v)), §8 (контроль сложности), §9 (файловая карта F4),
#     §11 (публичные контракты: НЕТ новых публичных кодов/enum/состояний);
#   * Stage 0 RECOVERY_PROTOCOL.md §8 (CROSS_LAYER_VERIFICATION:
#     §8.0 гейты доставки/chain/конфигурации; §8.1 обязательная таблица 1
#     PJ→EJ; §8.2 обязательная таблица 2 EJ→PJ; §8.3 правила двусторонней
#     сверки), §9 (RESET-матрица R1–R7), §10 (E2/E4, ED-30),
#     §11 (RECOVERY_COMPLETE п.1–9; деградация), §12 (запрещённые
#     действия);
#   * Stage 0 RECOVERY_STATE_MACHINE.md §2.8/§2.9 (состояния
#     CROSS_LAYER_VERIFICATION / RECOVERY_COMPLETE), §4 (гейты
#     H76-C-5a/5b/5c, C-6, C-7, C-10, C-11, C-12), §5 (идемпотентность);
#   * документ 2 (MODE_N_ACK_AND_METADATA_PROTOCOL.md) §7 (гейты N6/N7),
#     §10 (Mode N-сводка: witness-гейты НЕПРИМЕНИМЫ);
#   * документ 4 (H7_6_API_AND_DATA_CONTRACTS.md) §6 (закрытая модель
#     ошибок), §7 (RecoverySession КАК ЕСТЬ; flush_after_recovery только
#     после RECOVERY_COMPLETE; после BLOCKED flush запрещён), §0.1
#     (правило зависимостей: только публичные API слоёв);
#   * документ 5 (H7_6_FAILURE_AND_RECOVERY_SPEC.md) §3 (Шаг 5 CROSS_LAYER,
#     Шаг 6 RECOVERY_COMPLETE: отчёт {K, next=K+1}; RESUME-гейт), §5
#     (RESET/FILL Mode N: гейты ЯКОРНЫЕ, НЕ порядковые);
#   * план R5 §19.1 (Mode N: metadata-якорные гейты C-8/C-9/C-11
#     неисполнимы; config identity — по якорям композиции владельца);
#   * Owner Ratification: L-1 (PI-2 NOT COVERED), L-17 (NO EXECUTION),
#     L-18 (RESUME заблокирован: EPOCH_CONTINUATION_UNAVAILABLE),
#     L-21 (AJ нереконструируем из EJ);
#   * досье N07V §3 Q2/Q6, §9.4 (кандидат задокументирован, НЕ принят;
#     K не двигается; вариант НЕ выбран).
#
# ГРАНИЦЫ ЭТАПА (строго):
#   * РОВНО N6 + N7: предусловия R5/R6 → glue deliver() (H76-C-6) →
#     двусторонняя якорная сверка EJ↔PJ (H76-C-5a, таблицы Stage 0
#     §8.1/§8.2) → RESET-матрица R1–R7 (H76-C-5b, Stage 0 §9) →
#     диагностический класс (H76-C-5c, без ложных отказов) → сводные
#     гейты H76-C-10/11/12 → RecoverySession КАК ЕСТЬ при непустых
#     incomplete_fills() (E1–E6, K2a, ED-29/30/31 — документ 4 §7) →
#     финальная приёмка Stage 0 §11 п.1–9 (Mode N-сужение) →
#     FinalRecoveryReport.
#   * Дисковое I/O: НОЛЬ операций (чтение/запись/удаление/переименование/
#     усечение) — все входы уже восстановлены R5/R6 и переданы объектами;
#     модуль не открывает файлов, не создаёт каталогов, не пишет отчётов
#     на диск (машина §5: отчёт детерминированно вычислим повторно).
#   * RecoverySession вызывается КАК ЕСТЬ (РОВНО один запуск при непустых
#     incomplete_fills()); никаких повторов, чекпоинтов, session-journal,
#     resume-токенов, персистентности сессии (машина §2.8/§5; задача §7).
#   * deliver() вызывается РОВНО ОДИН раз через НОВЫЙ
#     ExecutionAuditCoordinator (READY, watermark −1 — Stage 0 §8.0);
#     после отказа автоматические повторные вызовы ЗАПРЕЩЕНЫ (машина
#     §2.8). In-memory эффекты легитимного протокола glue (дедуп no-op
#     повторной доставки) отделены от запрещённых операций: модуль НЕ
#     выполняет НИКАКИХ дисковых мутаций и НИКАКИХ приватных мутаций
#     слоёв (документ 4 §7).
#   * Никаких новых публичных ошибок/кодов/enum/состояний: исход —
#     RecoveryOutcome (закрытый enum); классификация отказов — ErrorEntry
#     R5 с кодами закрытого словаря документ 4 §6 / RECOVERY_STATE_MACHINE
#     §4; RESUME-статус — нормативная строка EPOCH_CONTINUATION_UNAVAILABLE
#     (L-18; OD-H76-3) как содержимое отчёта, НЕ новое состояние.
#   * N-07(v): кандидат остаётся задокументированным объектом; K НЕ
#     двигается; при невыбранном варианте A/B/C1/C2 веточный терминальный
#     исход НЕ выдаётся (досье §9.4; задача §3): финальная приёмка
#     хранилища с кандидатом → RECOVERY_BLOCKED (существующая BLOCKED-
#     семантика, закрытый словарь) с явной фиксацией «owner decision
#     pending».
#   * Mode N-сужение (обязательные честные формулировки): witness-каталог
#     отсутствует; witness-гейты C-14/C-16 NOT_APPLICABLE; metadata-якорные
#     C-8/C-9/C-11 НЕПРИМЕНИМЫ (закрытая схема metadata R4-A);
#     config identity — по якорям композиции владельца; PI-2 global
#     cross-journal order NOT COVERED (L-1). Никаких ложных заявлений о
#     выполнении неприменимых гейтов.
#   * НЕТ: RESUME API, открытия новой эпохи, автоматического flush,
#     FlushCoordinator-вызовов, активации исполнения, новых файлов,
#     cross-journal reconciliation порядков (PI-2), реконструкции AJ из
#     EJ (L-21), синтеза отсутствующих записей, авто-перехода
#     BLOCKED→COMPLETE (Stage 0 §12).

from __future__ import annotations

import dataclasses
from typing import Any, Mapping, Optional, Tuple

from durable_persistence.flush.errors import PersistenceError
from durable_persistence.recovery.results import (
    ErrorEntry,
    RecoveryOutcome,
    RecoveryReport,
)
from execution_audit_glue import ExecutionAuditCoordinator
from execution_audit_glue.errors import (
    GlueCompatibilityError,
    GlueProtocolError,
    GlueReconcileStatusError,
    GlueStateError,
)
from virtual_position import reset_clearing_decision_key

# --- закрытые имена состояний машины (RECOVERY_STATE_MACHINE §1; строки
# --- закрытого перечня; НИКАКИХ новых значений) -------------------------

_STATE_CROSS = "CROSS_LAYER_VERIFICATION"
_STATE_COMPLETE = "RECOVERY_COMPLETE"

STATES_PENDING_R7 = (_STATE_CROSS, _STATE_COMPLETE)

# Закрытые статусы recovery слоёв (Stage 0 §11 п.2; машина §2.5–2.7).
_LAYER_RECOVERED_STATUSES = ("RECOVERED", "RECOVERED_EMPTY")

# Нормативные строки ReconciliationReport H7.4 (audit_ledger dictionaries).
_RECONCILED = "RECONCILED"

# Нормативные строки RecoverySession (virtual_execution dictionaries;
# R §3.3.1 шаг 12). Сравнение — по существующим значениям словаря H7.5.
_SESSION_PASSED = "SESSION_PASSED"
_SESSION_FAILED = "SESSION_FAILED"

# RESUME-гейт: нормативная строка честной блокировки продолжения эпох
# (Stage 0 машина §2.9; OD-H76-3 DEFER_PENDING_EVIDENCE; L-18; S-03).
# Это СОДЕРЖИМОЕ отчёта, НЕ новое состояние/код.
RESUME_BLOCKED_STATEMENT = "EPOCH_CONTINUATION_UNAVAILABLE"

# PJ transition kinds FILL-класса (Stage 0 §8.1) и RESET-класса (§9).
_FILL_TRANSITION_KINDS = ("OPENED", "CLOSED")
_RESET_TRANSITION_KIND = "RESET_CLEARING"
# PJ kinds, НЕ требующие EJ-свидетельств (Stage 0 §8.1 прим.; §8.2).
_PJ_DIAGNOSTIC_TRANSITION_KINDS = (
    "ENTRY_IGNORED_POSITION_OPEN",
    "EXIT_IGNORED_NO_POSITION",
    "EXECUTION_PRICE_REJECTED",
    "POSITION_DATA_UNAVAILABLE",
    "UNSUPPORTED_OPERATION",
)

# Mode N-деградации (план R5 §19.1; документ 2 §10; честные формулировки).
_MODE_N_DEGRADATIONS = (
    "H76-C-8 (снимок VPM против metadata-ссылки): НЕПРИМЕНИМ в Mode N "
    "v1 — закрытая схема metadata R4-A не содержит ссылок на снимки "
    "(план R5 §19.1; расширение закрытой схемы запрещено)",
    "H76-C-9 (resume-якоря metadata против восстановленных водяных "
    "знаков): НЕПРИМЕНИМ в Mode N v1 — resume-якоря в закрытой схеме "
    "metadata R4-A отсутствуют (план R5 §19.1)",
    "H76-C-11 metadata-якоря: НЕПРИМЕНИМЫ в Mode N v1; config identity "
    "исполнен ПО ЯКОРЯМ КОМПОЗИЦИИ владельца "
    "(execution_config_sha256/audit_config_sha256/run_spec_sha256 — "
    "план R5 §19.1)",
    "H76-C-13 witness-связки / H76-C-14 / H76-C-16: NOT_APPLICABLE в "
    "Mode N — witness-каталог отсутствует структурно (документ 2 §1/§10); "
    "ACK-цепочка верифицирована R5 (N2/N3) без witness-связок",
    "PI-2 (глобальный межжурнальный порядок EJ↔PJ): NOT COVERED (L-1); "
    "сверка ЯКОРНАЯ, НЕ порядковая (документ 5 §5)",
)

_CHECKS_NOT_PERFORMED = (
    "снимки (документ 4 §8) — опциональны, в минимальном R7 НЕ "
    "исполняются и на обязательные гейты не влияют",
    "N-07(v) ветки A/B/C1/C2 — решение владельца НЕ принято (досье "
    "§9.4); веточные поля и терминальные исходы кандидата НЕ реализованы",
    "RESUME (продолжение эпох) — заблокирован по построению "
    "(EPOCH_CONTINUATION_UNAVAILABLE; OD-H76-3; L-18)",
    "последующий flush — НЕ выполняется автоматически ни при каком "
    "исходе (документ 4 §7: решение о фактическом flush — владельческое)",
)

_N07V_STATEMENT = (
    "N-07(v) owner decision pending: вариант A/B/C1/C2 НЕ выбран "
    "(досье §9.4); кандидат частичного ACK (при наличии) остаётся "
    "задокументированным объектом, НЕ принят; подтверждённая граница K "
    "не двигается; веточный терминальный исход не выдаётся "
    "(задача R7 §3; план §6/§13 строка 1)"
)

_HEX64 = "0123456789abcdef"


def _is_hex64(value: Any) -> bool:
    return (isinstance(value, str) and len(value) == 64
            and all(ch in _HEX64 for ch in value))


def _norm_wm_pair(value: Any) -> Optional[Tuple[int, int]]:
    """Нормализация watermark-пары к сопоставимой форме (None | [int,
    int]); jsonable-форма восстановленных записей — список; in-memory —
    кортеж. Никакой нормализации строк/bool (контракт CORRECTION E)."""
    if value is None:
        return None
    if isinstance(value, tuple):
        value = list(value)
    if isinstance(value, list) and len(value) == 2 and \
            all(isinstance(item, int) and not isinstance(item, bool)
                for item in value):
        return (value[0], value[1])
    return value  # неконтрактная форма — сравнение даст несовпадение


# --- внутренние структуры результатов (НЕ публичные контракты; план -----
# --- §5.5: наружу — только RecoveryOutcome) ------------------------------


@dataclasses.dataclass(frozen=True)
class DeliverEvidence:
    """Доказательство гейта H76-C-6 (Stage 0 §8.0; план R7-2)."""

    reconcile_status: str
    delivered_records: int
    journal_count: int
    watermark_after: int
    coordinator_state: str


@dataclasses.dataclass(frozen=True)
class FillPairEvidence:
    """Классификация ОДНОЙ fill-пары (Stage 0 §8.1/§8.2; H76-C-5a)."""

    transition_sha256: str
    transition_kind: str
    runtime_instance_id: str
    stream_epoch: int
    decision_sha256: str
    fill_sha256: Optional[str]
    status: str          # CLOSED_APPLIED | INCOMPLETE_SESSION_PENDING |
                         # INCOMPLETE_RESOLVED_APPLIED |
                         # INCOMPLETE_RESOLVED_VOIDED |
                         # INCOMPLETE_RESOLVED_BLOCKED_OUTCOME_3
    pj_record_index: int
    ej_order_record_index: Optional[int]
    ej_fill_created_record_index: Optional[int]
    ej_fill_applied_record_index: Optional[int]


@dataclasses.dataclass(frozen=True)
class ResetCellClassification:
    """Классификация ОДНОЙ ячейки RESET-матрицы (rid, epoch) по Stage 0
    §9 (строки R1–R7; дискриминатор position_cleared)."""

    matrix_row: str       # "R1".."R7" (нормативный номер строки)
    runtime_instance_id: str
    stream_epoch_after: int
    position_cleared: Optional[bool]
    outcome: str          # "RECOVERY_COMPLETE" | "RECOVERY_BLOCKED"
    detail: str


@dataclasses.dataclass(frozen=True)
class RecoverySessionEvidence:
    """Доказательство шага RecoverySession (Stage 0 §10/§11 п.6; план
    R7-7; документ 4 §7 — сессия КАК ЕСТЬ)."""

    started: bool
    call_count: int                     # РОВНО 0 или 1
    session_result: Optional[str]       # SESSION_PASSED/SESSION_FAILED
    outcomes: Tuple[Mapping, ...]       # документированные исходы
    blocked_rids: Tuple[str, ...]       # Outcome 3 — честный исход
    vpm_recover_calls_in_session: Optional[int]
    incomplete_fills_before: int
    documented_fills: Tuple[str, ...]
    undocumented_fills: Tuple[str, ...]


@dataclasses.dataclass(frozen=True)
class AcceptanceCondition:
    """Одно из девяти условий Stage 0 §11 (Mode N-сужение; план R7-8)."""

    number: int            # 1..9 (нормативный номер п. §11)
    status: str            # "PASS" | "FAIL" | "NOT_APPLICABLE"
    evidence: str          # ссылка на соответствующие данные R5/R6/N6


@dataclasses.dataclass(frozen=True)
class CrossLayerEvidence:
    """Сводные доказательства N6 (план §5.5 «N6 cross-layer evidence»)."""

    deliver: Optional[DeliverEvidence]
    fill_pairs: Tuple[FillPairEvidence, ...]
    diagnostic_records_counted: int
    ej_original_order_verified: bool
    aj_coverage_le_ej: Optional[bool]
    aj_observed_count: Optional[int]
    ej_record_count: Optional[int]
    execution_blocked_rids: Tuple[str, ...]   # honest blocked rids
                                              # (Outcome 3-семантика,
                                              # Stage 0 §11 п.6)


@dataclasses.dataclass(frozen=True)
class FinalRecoveryReport:
    """ВНУТРЕННЯЯ структура результата R7 (план §5.5; ТЗ §10).

    НЕ публичный контракт пакета durable_persistence.recovery
    (recovery/__init__.py не расширяется); наружу — ТОЛЬКО
    RecoveryOutcome (закрытый enum, results.py). Детерминирован: те же
    входы → байт-идентичный результат (машина §5 п.1)."""

    root_path: str
    outcome: RecoveryOutcome
    confirmed_generation: Optional[int]     # K
    next_generation: Optional[int]          # K+1 ТОЛЬКО как отчётное
                                            # значение при COMPLETE
    states_executed: Tuple[str, ...]
    states_pending: Tuple[str, ...]
    per_journal_boundaries: Mapping[str, Tuple[int, Optional[str],
                                               Optional[str]]]
    r5_report: RecoveryReport               # R5 evidence (ссылка)
    replay_result: Any                      # R6 ReplayResult (ссылка)
    n6_evidence: CrossLayerEvidence
    reset_classifications: Tuple[ResetCellClassification, ...]
    recovery_session: RecoverySessionEvidence
    acceptance_conditions: Tuple[AcceptanceCondition, ...]
    mode_n_degradations: Tuple[str, ...]
    checks_not_performed: Tuple[str, ...]
    resume_status: str                      # РОВНО
                                            # EPOCH_CONTINUATION_UNAVAILABLE
    subsequent_flush_permitted: Optional[bool]  # True iff COMPLETE;
                                                # False при BLOCKED;
                                            # None — приёмка не достигнута
    n07v_owner_decision_pending: bool       # всегда True (решение —
                                            # владельческое)
    n07v_statement: str
    partial_ack_candidate_generation: Optional[int]
    errors: Tuple[ErrorEntry, ...]
    warnings: Tuple[str, ...]


__all__ = ["run_crosslayer"]


# --- классификация отказов (закрытая модель документ 4 §6; прецедент ----
# --- replay.py) ----------------------------------------------------------

_CLOSED_MODEL_ERROR_NAMES = frozenset((
    "RestoreRefusedError", "RestoreDigestError",
    "PositionStateError", "PositionInputError", "PositionConfigError",
    "ExecutionStateError", "ExecutionInputError", "ExecutionConfigError",
    "AuditStateError", "AuditConfigError", "AuditInputError",
    "GlueCompatibilityError", "GlueProtocolError",
    "GlueReconcileStatusError", "GlueStateError",
))


def _is_closed_model_failure(exc: BaseException) -> bool:
    """Отказ закрытой модели документ 4 §6 / словаря glue / слоёв
    (классифицируется в BLOCKED-инвентарь); иные исключения (дефект
    программирования) передаются как есть (прецедент run_replay)."""
    if isinstance(exc, (PersistenceError, GlueCompatibilityError,
                        GlueProtocolError, GlueReconcileStatusError,
                        GlueStateError)):
        return True
    return type(exc).__name__ in _CLOSED_MODEL_ERROR_NAMES


def _h76_code_for(error: BaseException, stage: str) -> Optional[str]:
    """Отображение класса отказа на код закрытого словаря Mode N
    (RECOVERY_STATE_MACHINE §4: H76-B-19/21/22/23/24/25/26/27;
    документ 4 §6). None — журнальный словарь Stage 0 (прецедент
    ErrorEntry R5)."""
    name = type(error).__name__
    if name in ("GlueProtocolError", "GlueReconcileStatusError",
                "GlueStateError", "GlueCompatibilityError"):
        return "H76-B-24"  # glue deliver-канал (H76-C-6)
    if name in ("RestoreRefusedError", "RestoreDigestError"):
        return None  # журнальный словарь (restore-контракт)
    if stage == _STATE_CROSS:
        if name == "PositionStateError":
            return "H76-B-25"
        if name in ("ExecutionStateError", "ExecutionInputError"):
            return "H76-B-26"
        if name in ("AuditStateError", "AuditConfigError",
                    "AuditInputError"):
            return "H76-B-23"
    return None


def _error_entry(stage: str, error_type: str, h76_code: Optional[str],
                 message: str) -> ErrorEntry:
    return ErrorEntry(stage=stage, error_type=error_type,
                      h76_code=h76_code, message=message)


# --- гейт H76-C-6: glue deliver() → РОВНО RECONCILED (Stage 0 §8.0; ----
# --- план R7-2) ----------------------------------------------------------

def _deliver_gate(execution_journal, ledger, errors):
    """НОВЫЙ ExecutionAuditCoordinator (READY, watermark −1) над
    восстановленными EJ/Ledger; РОВНО ОДИН публичный deliver().

    Отказы классифицируются в BLOCKED-инвентарь по закрытой модели
    (класс glue / слоёв передаётся КАК ЕСТЬ); НИКАКИХ автоматических
    повторных вызовов после отказа (машина §2.8 «Запрещённые переходы»).
    In-memory эффекты легитимного glue-протокола (дедуп-нооп повторной
    доставки уже отражённых в chain записей; наблюдение записей,
    отсутствовавших в подтверждённом AJ — легальная догонка re-delivery,
    Stage 0 §7 п.4 Correction B) НЕ являются дисковыми мутациями: модуль
    не выполняет ни одной операции на диске."""
    try:
        coordinator = ExecutionAuditCoordinator(
            execution_journal=execution_journal, ledger=ledger)
    except Exception as exc:
        if not _is_closed_model_failure(exc):
            raise
        errors.append(_error_entry(
            stage=_STATE_CROSS,
            error_type=type(exc).__name__,
            h76_code=_h76_code_for(exc, _STATE_CROSS),
            message=(
                "H76-C-6: создание ExecutionAuditCoordinator над "
                "восстановленными EJ/Ledger отклонено: "
                f"{type(exc).__name__}: {exc} (Stage 0 §8.0; READY/"
                f"watermark −1; никакой повторной попытки)"),
        ))
        return None
    try:
        delivery = coordinator.deliver()
    except Exception as exc:
        if not _is_closed_model_failure(exc):
            raise
        errors.append(_error_entry(
            stage=_STATE_CROSS,
            error_type=type(exc).__name__,
            h76_code=_h76_code_for(exc, _STATE_CROSS),
            message=(
                "H76-C-6: deliver() завершился отказом: "
                f"{type(exc).__name__}: {exc} (Stage 0 §8.0: статус "
                "должен быть РОВНО RECONCILED; координатор "
                "закарантинирован самим glue; автоматический повтор "
                "запрещён — машина §2.8)"),
        ))
        return None
    if delivery.reconcile_status != _RECONCILED:
        errors.append(_error_entry(
            stage=_STATE_CROSS,
            error_type="GlueReconcileStatusError-семантика "
                       "(H76-B-24; RECONCILE_NOT_RECONCILED)",
            h76_code="H76-B-24",
            message=(
                "H76-C-6: reconcile_status == "
                f"{delivery.reconcile_status!r} вместо РОВНО "
                f"'RECONCILED' (Stage 0 §8.0; машина §2.8: QUARANTINED "
                "+ RECOVERY_BLOCKED; никакого авто-повтора)"),
        ))
        return None
    return DeliverEvidence(
        reconcile_status=delivery.reconcile_status,
        delivered_records=delivery.delivered_records,
        journal_count=delivery.journal_count,
        watermark_after=delivery.watermark_after,
        coordinator_state=delivery.state,
    )


# --- гейт H76-C-5a: двусторонняя якорная сверка EJ↔PJ (Stage 0 §8.1/----
# --- §8.2/§8.3; план R7-3; документ 5 §5: сверка ЯКОРНАЯ, НЕ порядковая) --

def _binding_matches_transition(binding: Mapping, transition: Mapping
                                ) -> Optional[str]:
    """ПОЛНАЯ якорная сверка 10 полей binding (Stage 0 §8.2 fill_applied;
    EVENT_ORDERING §3.3). None — совпадает; иначе — имя поля."""

    def binding_value(name):
        return binding.get(name)

    def transition_value(name):
        return transition.get(name)

    field_checks = (
        ("transition_sha256", binding_value("transition_sha256"),
         transition_value("transition_sha256")),
        ("position_id", binding_value("position_id"),
         transition_value("position_id")),
        ("transition_kind", binding_value("transition_kind"),
         transition_value("transition_kind")),
        ("decision_sha256", binding_value("decision_sha256"),
         transition_value("decision_sha256")),
        ("signal_sha256", binding_value("signal_sha256"),
         transition_value("signal_sha256")),
        ("verdict_sha256", binding_value("verdict_sha256"),
         transition_value("verdict_sha256")),
        ("stream_epoch", binding_value("stream_epoch"),
         transition_value("stream_epoch")),
        ("state_version_after", binding_value("state_version_after"),
         transition_value("state_version_after")),
        ("execution_price_sha256",
         binding_value("execution_price_sha256"),
         transition_value("execution_price_sha256")),
        ("applied_watermark",
         _norm_wm_pair(binding_value("applied_watermark")),
         _norm_wm_pair((transition_value("watermark_after") or {})
                       .get("applied")
                       if isinstance(transition_value("watermark_after"),
                                     Mapping) else None)),
    )
    for name, actual, expected in field_checks:
        if actual != expected:
            return name
    return None


def _fill_pair_gate(pj_records, ej_records, incomplete_fill_shas,
                    errors, warnings):
    """Двусторонняя сверка по таблицам Stage 0 §8.1 (PJ→EJ) и §8.2
    (EJ→PJ); каждая пара закрывается в ОБЕ стороны (§8.3 п.1).
    Незавершённые филлы (fill_created без fill_applied) НЕ отказываются:
    им РОВНО RecoverySession (§8.1 OPENED/CLOSED decision; план R7-7).
    Никакого синтеза отсутствующей стороны; никаких эвристик и
    «объяснений» расхождений (§8.3 п.2).

    Возвращает (fill_pairs, incomplete_pairs, ok)."""
    fill_pairs = []
    incomplete_pairs = []
    ok = True

    # --- индексы EJ (якорные, НЕ порядковые; L-1) -----------------------
    ej_orders_by_decision = {}
    ej_order_by_sha = {}
    for record in ej_records:
        if record.get("kind") != "order_created":
            continue
        payload = record.get("payload") or {}
        order = payload.get("order") or {}
        key = (order.get("runtime_instance_id"), order.get("stream_epoch"),
               order.get("decision_sha256"))
        ej_orders_by_decision.setdefault(key, []).append(record)
        sha = order.get("order_sha256")
        if sha is not None:
            ej_order_by_sha.setdefault(sha, []).append(record)
    ej_fill_created_by_decision = {}
    ej_fill_created_by_order_sha = {}
    for record in ej_records:
        if record.get("kind") != "fill_created":
            continue
        payload = record.get("payload") or {}
        fill = payload.get("fill") or {}
        key = (fill.get("runtime_instance_id"), None,
               fill.get("decision_sha256"))
        ej_fill_created_by_decision.setdefault(key, []).append(record)
        order_sha = fill.get("order_sha256")
        if order_sha is not None:
            ej_fill_created_by_order_sha.setdefault(order_sha,
                                                    []).append(record)
    ej_fill_applied_by_fill_sha = {}
    ej_fill_applied_by_order_sha = {}
    ej_fill_applied_by_binding = {}
    for record in ej_records:
        if record.get("kind") != "fill_applied":
            continue
        payload = record.get("payload") or {}
        fill_sha = payload.get("fill_sha256")
        if fill_sha is not None:
            ej_fill_applied_by_fill_sha.setdefault(fill_sha,
                                                   []).append(record)
        order_sha = payload.get("order_sha256")
        if order_sha is not None:
            ej_fill_applied_by_order_sha.setdefault(order_sha,
                                                    []).append(record)
        binding = payload.get("transition_binding") or {}
        t_sha = binding.get("transition_sha256")
        if t_sha is not None:
            ej_fill_applied_by_binding.setdefault(t_sha, []).append(record)
    pj_transitions_by_sha = {}
    for record in pj_records:
        if record.get("kind") != "transition":
            continue
        payload = record.get("payload") or {}
        t_sha = payload.get("transition_sha256")
        if t_sha is not None:
            pj_transitions_by_sha.setdefault(t_sha, []).append(record)

    # --- недопустимые последовательности жизненного цикла (закрытый
    # --- автомат ED-3: PENDING → FILLED → APPLIED / CANCELLED;
    # --- задача R7 §5.2 «недопустимые последовательности») ---------------
    for order_sha, orders in sorted(ej_order_by_sha.items()):
        order_index = min(record.get("record_index") or 0
                          for record in orders)
        fill_created = ej_fill_created_by_order_sha.get(order_sha, ())
        fill_index = None
        if fill_created:
            fill_index = min(record.get("record_index") or 0
                             for record in fill_created)
            if fill_index < order_index:
                errors.append(_error_entry(
                    stage=_STATE_CROSS,
                    error_type="H76-B-21 (недопустимая "
                               "последовательность: fill_created раньше "
                               "order_created)",
                    h76_code="H76-B-21",
                    message=(
                        f"EJ: fill_created (record_index={fill_index}) "
                        f"раньше order_created ({order_index}) ордера "
                        f"{str(order_sha)[:12]}… — закрытый автомат "
                        "жизненного цикла нарушен (ED-3; §8.1/§8.2)"),
                ))
                ok = False
                continue
        for applied_record in ej_fill_applied_by_order_sha.get(order_sha, ()):
            applied_index = applied_record.get("record_index") or 0
            if fill_index is None or applied_index < fill_index:
                errors.append(_error_entry(
                    stage=_STATE_CROSS,
                    error_type="H76-B-21 (недопустимая "
                               "последовательность: fill_applied раньше "
                               "fill_created)",
                    h76_code="H76-B-21",
                    message=(
                        f"EJ: fill_applied (record_index={applied_index}) "
                        "не следует за fill_created "
                        f"({fill_index!r}) ордера "
                        f"{str(order_sha)[:12]}… — закрытый автомат "
                        "жизненного цикла нарушен (ED-3; §8.1/§8.2)"),
                ))
                ok = False
                break

    # --- направление PJ→EJ (таблица §8.1; OPENED/CLOSED — FILL-класс) ---
    for record in pj_records:
        if record.get("kind") != "transition":
            continue
        payload = record.get("payload") or {}
        kind = payload.get("transition_kind")
        if kind not in _FILL_TRANSITION_KINDS:
            continue  # RESET-класс и диагностический — другие гейты
        rid = payload.get("runtime_instance_id")
        epoch = payload.get("stream_epoch")
        decision = payload.get("decision_sha256")
        t_sha = payload.get("transition_sha256")
        base = dict(
            transition_sha256=t_sha, transition_kind=kind,
            runtime_instance_id=rid, stream_epoch=epoch,
            decision_sha256=decision, fill_sha256=None,
            pj_record_index=record.get("record_index"),
            ej_order_record_index=None,
            ej_fill_created_record_index=None,
            ej_fill_applied_record_index=None)

        # order_created по (rid, stream_epoch, decision_sha256) — §8.1
        orders = ej_orders_by_decision.get((rid, epoch, decision), ())
        if len(orders) != 1:
            errors.append(_error_entry(
                stage=_STATE_CROSS,
                error_type="H76-B-21 (FILL-класс; таблица §8.1: "
                           "order_created по (rid, stream_epoch, "
                           "decision_sha256))",
                h76_code="H76-B-21",
                message=(
                    "PJ transition "
                    f"{str(t_sha)[:12]}… (kind={kind!r}, rid={rid!r}, "
                    f"epoch={epoch!r}, decision={str(decision)[:12]}…): "
                    f"найдено {len(orders)} EJ order_created вместо "
                    "РОВНО одного — обязательная сторона пары "
                    "отсутствует либо идентификаторы конфликтуют; "
                    "никакого синтеза отсутствующей стороны (§8.3 п.2)"),
            ))
            ok = False
            continue
        order_record = orders[0]
        order_payload = order_record.get("payload") or {}
        order = order_payload.get("order") or {}
        base["ej_order_record_index"] = order_record.get("record_index")
        # якорная сверка order_created ↔ PJ transition (§8.1)
        anchor_mismatch = None
        for anchor in ("signal_sha256", "verdict_sha256", "stream_epoch",
                       "state_version_after", "event_id",
                       "sequence_number"):
            if order.get(anchor) != payload.get(anchor):
                anchor_mismatch = anchor
                break
        if anchor_mismatch is not None:
            errors.append(_error_entry(
                stage=_STATE_CROSS,
                error_type="H76-B-21 (FILL-класс; якорное "
                           "несоответствие order_created ↔ PJ transition)",
                h76_code="H76-B-21",
                message=(
                    "PJ transition "
                    f"{str(t_sha)[:12]}…: якорь {anchor_mismatch!r} "
                    f"order_created (rid={rid!r}, decision="
                    f"{str(decision)[:12]}…) не совпадает с "
                    "identity-якорем PJ transition — противоречивая "
                    "связь (§8.1; никаких эвристик)"),
            ))
            ok = False
            continue
        # fill_created по order-lineage — §8.1
        fills = ej_fill_created_by_decision.get((rid, None, decision), ())
        fills = [f for f in fills
                 if (f.get("payload") or {}).get("fill", {}).get(
                     "order_sha256") == order.get("order_sha256")]
        if len(fills) != 1:
            errors.append(_error_entry(
                stage=_STATE_CROSS,
                error_type="H76-B-21 (FILL-класс; таблица §8.1: "
                           "fill_created по order-lineage)",
                h76_code="H76-B-21",
                message=(
                    "PJ transition "
                    f"{str(t_sha)[:12]}… (rid={rid!r}, decision="
                    f"{str(decision)[:12]}…): найдено {len(fills)} EJ "
                    "fill_created вместо РОВНО одного — обязательная "
                    "сторона пары отсутствует либо дублирована; "
                    "восстановление позиции «как применённой» по одному "
                    "PJ ЗАПРЕЩЕНО (Stage 0 §12 п.5)"),
            ))
            ok = False
            continue
        fill_record = fills[0]
        fill = (fill_record.get("payload") or {}).get("fill") or {}
        base["ej_fill_created_record_index"] = \
            fill_record.get("record_index")
        # execution_price_sha256 якорь (§8.1)
        if fill.get("execution_price_sha256") != \
                payload.get("execution_price_sha256"):
            errors.append(_error_entry(
                stage=_STATE_CROSS,
                error_type="H76-B-21 (FILL-класс; якорь "
                           "execution_price_sha256)",
                h76_code="H76-B-21",
                message=(
                    "PJ transition "
                    f"{str(t_sha)[:12]}…: execution_price_sha256 "
                    "fill_created не совпадает с identity-якорем "
                    "PJ transition (§8.1)"),
            ))
            ok = False
            continue
        # fill_applied: РОВНО 0 (незавершён → RecoverySession) или 1
        applied = ej_fill_applied_by_fill_sha.get(
            fill.get("fill_sha256"), ())
        if len(applied) > 1:
            errors.append(_error_entry(
                stage=_STATE_CROSS,
                error_type="H76-B-21 (FILL-класс; дубликат fill_applied)",
                h76_code="H76-B-21",
                message=(
                    "fill_sha256="
                    f"{str(fill.get('fill_sha256'))[:12]}…: найдено "
                    f"{len(applied)} EJ fill_applied вместо РОВНО "
                    "одного — дубликат обязательной стороны пары "
                    "(Stage 0 §12 п.2; никакого дедупа «молчком»)"),
            ))
            ok = False
            continue
        if not applied:
            fill_sha = fill.get("fill_sha256")
            if fill_sha not in incomplete_fill_shas:
                errors.append(_error_entry(
                    stage=_STATE_CROSS,
                    error_type="H76-B-21 (FILL-класс; fill_created без "
                               "fill_applied вне реестра незавершённых "
                               "филлов движка)",
                    h76_code="H76-B-21",
                    message=(
                        "PJ transition "
                        f"{str(t_sha)[:12]}…: EJ fill_created "
                        f"{str(fill_sha)[:12]}… без fill_applied, но "
                        "движок не несёт такой незавершённый fill "
                        "(incomplete_fills) — противоречивая связь "
                        "(§8.1; RecoverySession невозможна: движок не "
                        "знает филл)"),
                ))
                ok = False
                continue
            incomplete_pairs.append((t_sha, fill_sha))
            base["fill_sha256"] = fill_sha
            base["status"] = "INCOMPLETE_SESSION_PENDING"
            fill_pairs.append(FillPairEvidence(**base))
            continue
        applied_record = applied[0]
        applied_payload = applied_record.get("payload") or {}
        mismatch_field = _binding_matches_transition(
            applied_payload.get("transition_binding") or {}, payload)
        if mismatch_field is not None:
            errors.append(_error_entry(
                stage=_STATE_CROSS,
                error_type="H76-B-21 (FILL-класс; transition_binding не "
                           "identity-равен PJ transition)",
                h76_code="H76-B-21",
                message=(
                    "PJ transition "
                    f"{str(t_sha)[:12]}…: EJ fill_applied "
                    f"(record_index={applied_record.get('record_index')})"
                    " несёт transition_binding, поле "
                    f"{mismatch_field!r} которого не совпадает с "
                    "identity-якорем перехода (§8.1: transition_binding "
                    "обязан быть identity-равен переходу)"),
            ))
            ok = False
            continue
        base["fill_sha256"] = fill.get("fill_sha256")
        base["ej_fill_applied_record_index"] = \
            applied_record.get("record_index")
        base["status"] = "CLOSED_APPLIED"
        fill_pairs.append(FillPairEvidence(**base))

    # --- направление EJ→PJ (таблица §8.2) -------------------------------
    for record in ej_records:
        kind = record.get("kind")
        payload = record.get("payload") or {}
        rid = record.get("runtime_instance_id")
        if kind == "fill_applied":
            binding = payload.get("transition_binding") or {}
            t_sha = binding.get("transition_sha256")
            transitions = pj_transitions_by_sha.get(t_sha, ())
            if len(transitions) == 0:
                errors.append(_error_entry(
                    stage=_STATE_CROSS,
                    error_type="H76-B-22 (таблица §8.2 fill_applied: "
                               "PJ-переход отсутствует)",
                    h76_code="H76-B-22",
                    message=(
                        "EJ fill_applied "
                        f"(record_index={record.get('record_index')}, "
                        f"rid={rid!r}): PJ transition "
                        f"{str(t_sha)[:12]}… не найден — "
                        "восстановление позиции «как применённой» по "
                        "одному EJ СТРОГО ЗАПРЕЩЕНО (§8.2; Stage 0 "
                        "§12 п.5)"),
                ))
                ok = False
                continue
            if len(transitions) > 1:
                errors.append(_error_entry(
                    stage=_STATE_CROSS,
                    error_type="H76-B-21 (дубликат PJ transition_sha256)",
                    h76_code="H76-B-21",
                    message=(
                        "EJ fill_applied "
                        f"(record_index={record.get('record_index')}): "
                        f"найдено {len(transitions)} PJ transitions с "
                        f"transition_sha256={str(t_sha)[:12]}… — "
                        "конфликтующие идентификаторы (§8.2)"),
                ))
                ok = False
                continue
            transition = transitions[0]
            tpayload = transition.get("payload") or {}
            if tpayload.get("transition_kind") not in \
                    _FILL_TRANSITION_KINDS:
                errors.append(_error_entry(
                    stage=_STATE_CROSS,
                    error_type="H76-B-21 (таблица §8.2: kind перехода "
                               "вне {OPENED, CLOSED})",
                    h76_code="H76-B-21",
                    message=(
                        "EJ fill_applied "
                        f"(record_index={record.get('record_index')}): "
                        "PJ transition "
                        f"{str(t_sha)[:12]}… имеет kind="
                        f"{tpayload.get('transition_kind')!r} вне "
                        "{OPENED, CLOSED} (§82; FACT engine.py:2160-2167)"),
                ))
                ok = False
                continue
            mismatch_field = _binding_matches_transition(binding, tpayload)
            if mismatch_field is not None:
                errors.append(_error_entry(
                    stage=_STATE_CROSS,
                    error_type="H76-B-22 (таблица §8.2: полная "
                               "якорная сверка 10 полей binding)",
                    h76_code="H76-B-22",
                    message=(
                        "EJ fill_applied "
                        f"(record_index={record.get('record_index')}): "
                        "поле binding "
                        f"{mismatch_field!r} не совпадает с PJ transition "
                        f"{str(t_sha)[:12]}… — недоказуемое "
                        "соответствие (§8.2; H76-B-22)"),
                ))
                ok = False
                continue
        elif kind == "fill_created":
            fill = payload.get("fill") or {}
            fill_sha = fill.get("fill_sha256")
            applied = ej_fill_applied_by_fill_sha.get(fill_sha, ())
            if not applied and fill_sha not in incomplete_fill_shas:
                # филл без fill_applied: легален ТОЛЬКО при
                # документированном исходе RecoverySession
                # (fill_voided — Outcome 2) либо при честно
                # заблокированном rid (execution_blocked — Outcome 3;
                # Stage 0 §11 п.6); иначе — противоречивая
                # последовательность
                documented_outcome = any(
                    rec.get("kind") in ("fill_voided", "execution_blocked")
                    and (rec.get("payload") or {}).get("fill_sha256") ==
                    fill_sha
                    for rec in ej_records)
                if not documented_outcome:
                    errors.append(_error_entry(
                        stage=_STATE_CROSS,
                        error_type="H76-B-21 (таблица §8.2 fill_created: "
                                   "филл без fill_applied вне реестра "
                                   "незавершённых и без документированного "
                                   "исхода)",
                        h76_code="H76-B-21",
                        message=(
                            "EJ fill_created "
                            f"(record_index={record.get('record_index')}, "
                            f"fill_sha256={str(fill_sha)[:12]}…): нет "
                            "fill_applied, филл отсутствует в "
                            "incomplete_fills() движка и не имеет "
                            "документированного исхода сессии "
                            "(fill_voided/execution_blocked) — "
                            "противоречивая жизненная "
                            "последовательность (§8.2)"),
                    ))
                    ok = False
                    continue
        elif kind == "fill_voided":
            order_sha = payload.get("order_sha256")
            orders = ej_order_by_sha.get(order_sha, ())
            if len(orders) != 1:
                errors.append(_error_entry(
                    stage=_STATE_CROSS,
                    error_type="H76-B-21 (таблица §8.2 fill_voided: "
                               "order-lineage недоказуем)",
                    h76_code="H76-B-21",
                    message=(
                        "EJ fill_voided "
                        f"(record_index={record.get('record_index')}, "
                        f"order_sha256={str(order_sha)[:12]}…): найдено "
                        f"{len(orders)} order_created вместо РОВНО "
                        "одного — lineage недоказуем (§8.2)"),
                ))
                ok = False
                continue
            order = (orders[0].get("payload") or {}).get("order") or {}
            decision = order.get("decision_sha256")
            conflict = any(
                (tr.get("payload") or {}).get("decision_sha256") ==
                decision and
                (tr.get("payload") or {}).get("transition_kind") in
                _FILL_TRANSITION_KINDS
                for tr in pj_records if tr.get("kind") == "transition")
            if conflict:
                errors.append(_error_entry(
                    stage=_STATE_CROSS,
                    error_type="H76-B-21 (таблица §8.2 fill_voided: "
                               "PJ-переход решения НАЙДЕН — противоречие)",
                    h76_code="H76-B-21",
                    message=(
                        "EJ fill_voided "
                        f"(record_index={record.get('record_index')}, "
                        f"decision={str(decision)[:12]}…): для того же "
                        "решения существует PJ transition FILL-класса — "
                        "противоречие доказанного отсутствия (§8.2: "
                        "Outcome 2 требует zero verified candidates)"),
                ))
                ok = False
                continue
        elif kind == "execution_blocked":
            classification = payload.get("classification")
            reason = payload.get("reason")
            if classification == "E4" or \
                    reason == "RESET_APPEND_BEFORE_STATE_WINDOW":
                observation_exists = any(
                    tr.get("kind") == "position_reset_observation" and
                    tr.get("runtime_instance_id") == rid
                    for tr in pj_records)
                if not observation_exists:
                    errors.append(_error_entry(
                        stage=_STATE_CROSS,
                        error_type="H76-B-21 (таблица §8.2 "
                                   "execution_blocked: несогласованные "
                                   "E4-свидетельства)",
                        h76_code="H76-B-21",
                        message=(
                            "EJ execution_blocked "
                            f"(record_index="
                            f"{record.get('record_index')}, rid={rid!r}, "
                            f"classification={classification!r}): "
                            "E4-классификация требует PJ reset-window "
                            "записи (position_reset_observation) — "
                            "отсутствуют; несогласованные E4-"
                            "свидетельства → E6 → BLOCKED (§8.2)"),
                    ))
                    ok = False
                    continue
        elif kind == "order_cancelled":
            if payload.get("cancellation_reason") != "RESET":
                continue
            anchors = payload.get("reset_anchors") or {}
            epoch_after = anchors.get("stream_epoch_after")
            order_sha = payload.get("order_sha256")
            summaries = [
                (tr.get("payload") or {})
                for tr in ej_records
                if tr.get("kind") == "reset_cancelled" and
                tr.get("runtime_instance_id") == rid and
                (tr.get("payload") or {}).get("stream_epoch_after") ==
                epoch_after]
            if not summaries:
                # изолированная форма без reset_cancelled/observation —
                # легальная ПОДВЕШЕННАЯ форма RESET (§8.2; сценарий 13-е)
                continue
            listed = any(order_sha in (s.get("cancelled_orders") or ())
                         for s in summaries)
            if not listed:
                errors.append(_error_entry(
                    stage=_STATE_CROSS,
                    error_type="H76-B-21 (таблица §8.2 order_cancelled: "
                               "кросс-сверка с RESET-набором)",
                    h76_code="H76-B-21",
                    message=(
                        "EJ order_cancelled "
                        f"(record_index={record.get('record_index')}, "
                        f"rid={rid!r}, reason=RESET, epoch_after="
                        f"{epoch_after!r}): reset_cancelled сводка той "
                        "же эпохи существует, но ордер отсутствует в "
                        "её cancelled_orders — несогласованный "
                        "RESET-набор (§8.2/§9)"),
                ))
                ok = False
                continue
        # order_created: PJ-свидетельства НЕ требуются напрямую (§8.2:
        # ордер может остаться PENDING; свидетельство приходит через его
        # филлы). order_not_created / recovery_ack /
        # execution_protocol_violation / execution_evaluation_error:
        # PJ-свидетельства НЕ требуются (диагностические).
    return fill_pairs, incomplete_pairs, ok


# --- гейт H76-C-5b: RESET-матрица R1–R7 (Stage 0 §9; план R7-4/R7-5.3) ----

def _reset_matrix_gate(pj_records, ej_records, errors):
    """Программная классификация ВСЕХ комбинаций RESET по Stage 0 §9
    (R1–R7). RESET здесь — ТОЛЬКО проверка и классификация: никакой
    RESET не выполняется, записи не удаляются, версии не меняются,
    недостающие события не создаются, эпоха не переключается (Stage 0
    §9/§12; план §5.3).

    Возвращает (classifications, ok)."""
    classifications = []
    ok = True
    observations_by_key = {}
    clearing_by_key = {}
    cancelled_by_key = {}
    observation_order_by_rid = {}
    for record in pj_records:
        kind = record.get("kind")
        payload = record.get("payload") or {}
        rid = record.get("runtime_instance_id")
        if kind == "position_reset_observation":
            if payload.get("reset_repeat"):
                # DC-2(б): повторный notice той же эпохи/якоря — no-op
                # (audit-only повтор; в классификацию ячейки не входит)
                continue
            key = (rid, payload.get("stream_epoch_after"))
            observations_by_key.setdefault(key, []).append(payload)
            observation_order_by_rid.setdefault(rid, []).append(
                (record.get("record_index"), payload))
        elif kind == "transition" and \
                payload.get("transition_kind") == _RESET_TRANSITION_KIND:
            key = (rid, payload.get("stream_epoch"))
            clearing_by_key.setdefault(key, []).append(payload)
    for record in ej_records:
        if record.get("kind") != "reset_cancelled":
            continue
        payload = record.get("payload") or {}
        rid = record.get("runtime_instance_id")
        key = (rid, payload.get("stream_epoch_after"))
        cancelled_by_key.setdefault(key, []).append(payload)

    def classify(row, rid, epoch, cleared, outcome, detail):
        classifications.append(ResetCellClassification(
            matrix_row=row, runtime_instance_id=rid,
            stream_epoch_after=epoch, position_cleared=cleared,
            outcome=outcome, detail=detail))
        return (ok and outcome == "RECOVERY_COMPLETE")

    # R6 (повторный RESET в новой эпохе): adjacency по rid (Stage 0 §9 R6);
    # повторные observation ТОЙ ЖЕ эпохи — DC-2(б) no-op-форма и в
    # adjacency-последовательность не входят
    for rid in sorted(observation_order_by_rid):
        sequence = observation_order_by_rid[rid]
        distinct_epochs = []
        for _, payload in sequence:
            epoch = payload.get("stream_epoch_after")
            if not distinct_epochs or distinct_epochs[-1] != epoch:
                distinct_epochs.append(epoch)
        if len(distinct_epochs) <= 1:
            continue
        adjacent = all(
            isinstance(distinct_epochs[i], int) and
            isinstance(distinct_epochs[i - 1], int) and
            distinct_epochs[i] == distinct_epochs[i - 1] + 1
            for i in range(1, len(distinct_epochs)))
        if not adjacent:
            ok = classify(
                "R6", rid, distinct_epochs[-1], None, "RECOVERY_BLOCKED",
                "adjacency нарушена: различные эпохи наблюдений "
                f"{distinct_epochs!r} не образуют epoch_after = текущая "
                "+ 1 (Stage 0 §9 R6; FACT manager.py:1165-1179)")
        else:
            ok = classify(
                "R6", rid, distinct_epochs[-1], None, "RECOVERY_COMPLETE",
                "повторный RESET в новой эпохе: adjacency "
                f"{distinct_epochs!r} подтверждена (Stage 0 §9 R6)")
    # R6-конфликт: две observation одной эпохи с разными якорями
    for (rid, epoch), payloads in sorted(
            observations_by_key.items(),
            key=lambda item: (str(item[0][0]),
                              item[0][1] if item[0][1] is not None
                              else -1)):
        anchors = {payload.get("state_version_after")
                   for payload in payloads}
        if len(anchors) > 1:
            ok = classify(
                "R6", rid, epoch, None, "RECOVERY_BLOCKED",
                "CONFLICTING_RESET: две observation одной эпохи "
                f"с разными якорями {sorted(map(repr, anchors))} "
                "(Stage 0 §9 R6; F-11/R13)")

    # ячейки (rid, epoch) — строки R1–R5/R7 (Stage 0 §9)
    cell_keys = sorted(
        set(observations_by_key) | set(clearing_by_key) |
        set(cancelled_by_key),
        key=lambda item: (str(item[0]), item[1] if item[1] is not None
                          else -1))
    classified_r6 = {(c.runtime_instance_id, c.stream_epoch_after)
                     for c in classifications if c.matrix_row == "R6"}
    for (rid, epoch) in cell_keys:
        if (rid, epoch) in classified_r6:
            # конфликтная/нарушенная эпоха уже классифицирована строкой R6
            continue
        observations = observations_by_key.get((rid, epoch), ())
        clearings = clearing_by_key.get((rid, epoch), ())
        cancelled = cancelled_by_key.get((rid, epoch), ())
        if not observations:
            # наблюдение = якорь эпохи; RESET_CLEARING/reset_cancelled
            # без наблюдения — непоказуемая комбинация (Stage 0 §9 R2-
            # механизм/R5: «единый CP-снимок делает набор совместным»)
            ok = classify(
                "R5", rid, epoch, None, "RECOVERY_BLOCKED",
                "непоказуемая комбинация: RESET-записи "
                f"(RESET_CLEARING={len(clearings)}, reset_cancelled="
                f"{len(cancelled)}) без position_reset_observation — "
                "наблюдение обязано присутствовать в подтверждённой "
                "истории (Stage 0 §9; таблица §8.2 reset_cancelled)")
            continue
        if len(observations) > 1:
            # одинаковые якоря повторной observation — no-op (R7-строка);
            # разные якоря уже отклонены R6-конфликтом выше
            anchors = {payload.get("state_version_after")
                       for payload in observations}
            if len(anchors) > 1:
                continue  # уже классифицировано R6 (CONFLICTING_RESET)
            ok = classify(
                "R7", rid, epoch,
                observations[-1].get("position_cleared"),
                "RECOVERY_COMPLETE",
                "повторное чтение восстановленного RESET: observation "
                "той же эпохи/якоря — идемпотентный no-op "
                "(Stage 0 §9 R7; DC-2(б))")
            observations = [observations[-1]]
        observation = observations[-1]
        cleared = observation.get("position_cleared")
        anchor = observation.get("state_version_after")
        if not isinstance(cleared, bool):
            ok = classify(
                "R5", rid, epoch, None, "RECOVERY_BLOCKED",
                "неконтрактная форма дискриминатора position_cleared "
                f"({cleared!r}) — недоказуемая комбинация (Stage 0 §9)")
            continue
        if clearings:
            if not cleared:
                ok = classify(
                    "R1", rid, epoch, cleared, "RECOVERY_BLOCKED",
                    "RESET_CLEARING присутствует при "
                    "position_cleared=false — противоречие: очистки не "
                    "было (Stage 0 §9 R1: при false — РОВНО наблюдение)")
                continue
            if len(clearings) > 1:
                ok = classify(
                    "R4", rid, epoch, cleared, "RECOVERY_BLOCKED",
                    f"дубликат RESET_CLEARING одной эпохи "
                    f"({len(clearings)} переходов) — конфликтующие "
                    "идентификаторы (Stage 0 §9/§12 п.2)")
                continue
            clearing = clearings[-1]
            synthetic = reset_clearing_decision_key(
                runtime_instance_id=rid, stream_epoch_after=epoch)
            if clearing.get("decision_sha256") != synthetic or \
                    clearing.get("state_version_after") != anchor:
                ok = classify(
                    "R4", rid, epoch, cleared, "RECOVERY_BLOCKED",
                    "якоря RESET_CLEARING не согласованы с observation "
                    "(синтетический decision_sha256/state_version_after; "
                    "Stage 0 §9)")
                continue
            watermark = clearing.get("watermark_after") or {}
            non_retroactive = (
                watermark.get("applied") is None and
                watermark.get("confirmed") == "OPEN" and
                watermark.get("reset_version_anchor") == anchor)
            if not non_retroactive:
                ok = classify(
                    "R4", rid, epoch, cleared, "RECOVERY_BLOCKED",
                    "нарушена неретроактивность: post-reset "
                    "watermark_after обязан быть "
                    "{applied: None, confirmed: \"OPEN\", "
                    "reset_version_anchor: anchor} (Stage 0 §9)")
                continue
            if not cancelled:
                ok = classify(
                    "R2", rid, epoch, cleared, "RECOVERY_BLOCKED",
                    "RESET_CLEARING сохранён, EJ reset_cancelled "
                    "отсутствует — дефект/подмена: фактический порядок "
                    "движка пишет сводку ДО vpm.on_reset (Stage 0 §9 R2; "
                    "сценарий 13-г)")
                continue
            summary = cancelled[-1]
            if summary.get("state_version_after") != anchor or \
                    summary.get("trigger") != observation.get("trigger"):
                ok = classify(
                    "R4", rid, epoch, cleared, "RECOVERY_BLOCKED",
                    "якоря reset_cancelled не согласованы с observation "
                    "(state_version_after/trigger; Stage 0 §9)")
                continue
            ok = classify(
                "R4", rid, epoch, cleared, "RECOVERY_COMPLETE",
                "полный RESET-набор: observation (position_cleared=true) "
                "+ RESET_CLEARING + reset_cancelled; якоря согласованы; "
                "неретроактивность подтверждена (Stage 0 §9 R4)")
            continue
        # clearings пусты
        if cancelled:
            summary = cancelled[-1]
            if summary.get("state_version_after") != anchor or \
                    summary.get("trigger") != observation.get("trigger"):
                ok = classify(
                    "R3", rid, epoch, cleared, "RECOVERY_BLOCKED",
                    "якоря reset_cancelled не согласованы с observation "
                    "(state_version_after/trigger; Stage 0 §9 R3)")
                continue
            if cleared:
                ok = classify(
                    "R3", rid, epoch, cleared, "RECOVERY_BLOCKED",
                    "EJ reset_cancelled сохранён, PJ RESET_CLEARING "
                    "отсутствует при position_cleared=true — BLOCKED "
                    "(Stage 0 §9 R3; сценарий 13-в)")
                continue
            ok = classify(
                "R3", rid, epoch, cleared, "RECOVERY_COMPLETE",
                "EJ reset_cancelled + observation "
                "(position_cleared=false), RESET_CLEARING отсутствует "
                "легально — очистки не было (Stage 0 §9 R3)")
            continue
        if cleared:
            ok = classify(
                "R1", rid, epoch, cleared, "RECOVERY_BLOCKED",
                "RESET observation (position_cleared=true) без "
                "RESET_CLEARING — fabricate ЗАПРЕЩЁН (Stage 0 §9 R1: "
                "BLOCKED при position_cleared=true без перехода)")
            continue
        ok = classify(
            "R1", rid, epoch, cleared, "RECOVERY_COMPLETE",
            "RESET observation (position_cleared=false) без "
            "RESET_CLEARING и без reset_cancelled — очистки и не было "
            "(Stage 0 §9 R1: ДА при position_cleared=false)")
    if not ok:
        blocked_cells = [cell for cell in classifications
                         if cell.outcome == "RECOVERY_BLOCKED"]
        errors.append(_error_entry(
            stage=_STATE_CROSS,
            error_type="H76-B-21 (RESET-класс; Stage 0 §9 — "
                       "непоказуемые комбинации)",
            h76_code="H76-B-21",
            message=(
                "H76-C-5b: RESET-матрица §9 выявила непоказуемые "
                "комбинации: " + "; ".join(
                    f"[{cell.matrix_row}] rid={cell.runtime_instance_id!r} "
                    f"epoch={cell.stream_epoch_after!r} — {cell.detail}"
                    for cell in blocked_cells) +
                " (никакого синтеза отсутствующих RESET-записей — "
                "Stage 0 §9/§12 п.4)"),
        ))
    return tuple(classifications), ok


# --- гейт H76-C-5c: диагностический класс (Stage 0 §8.1 прим.; план ------
# --- R7-5) ---------------------------------------------------------------

def _diagnostic_class_count(pj_records) -> int:
    """Диагностические PJ kinds/переходы: EJ-свидетельства НЕ требуются;
    verbatim-целостность — общими гейтами (R5/R6); ложных отказов нет
    (машина §4 H76-C-5c). Возвращает только счётчик для отчёта."""
    count = 0
    for record in pj_records:
        kind = record.get("kind")
        payload = record.get("payload") or {}
        if kind == "transition" and \
                payload.get("transition_kind") in \
                _PJ_DIAGNOSTIC_TRANSITION_KINDS:
            count += 1
        elif kind in ("advance_confirmation", "protocol_violation",
                      "position_data_violation",
                      "position_evaluation_error",
                      "position_recovery_completed"):
            count += 1
    return count


# --- сводные гейты H76-C-10/11/12 (Stage 0 §8.0; машина §4; план R7-6) ----

def _summary_gates(replay_result, engine, vpm, ledger, execution_journal,
                   errors):
    """C-10: recovery-статусы слоёв ∈ {RECOVERED, RECOVERED_EMPTY};
    vpm_recover_calls ∈ {0,1} (ED-30). C-11: config identity ПО ЯКОРЯМ
    КОМПОЗИЦИИ владельца (Mode N; plan R5 §19.1) — потребляется
    доказательство R6 (config/run_spec якоря верифицированы на этапе N5)
    + живая инспекция публичных config_sha256. C-12: сквозной исходный
    порядок EJ (record_index 0..n-1 строго по возрастанию);
    AJ-покрытие ≤ EJ (observed_count EXECUTION ≤ len(EJ)); монотонность
    flush_generation потребляется как доказательство R5 (N2/N3: ack-
    цепочка 1..K верифицирована R5, границы непрерывны); RESET-набор
    одного CP — все RESET-записи восстановлены в пределах подтверждённой
    границы (restore до K) и классифицированы матрицей.

    Возвращает (ej_original_order_verified, aj_coverage_ok,
    aj_observed_count, ej_count, ok)."""
    ok = True
    for name, status in (("engine", engine.recovery_status),
                         ("vpm", vpm.recovery_status),
                         ("ledger", ledger.recovery_status)):
        if status not in _LAYER_RECOVERED_STATUSES:
            errors.append(_error_entry(
                stage=_STATE_CROSS,
                error_type="H76-B-25/26/23-семантика (H76-C-10: "
                           "recovery_status слоя вне {RECOVERED, "
                           "RECOVERED_EMPTY})",
                h76_code="H76-B-27",
                message=(
                    f"H76-C-10: {name}.recovery_status == {status!r} "
                    "вне {RECOVERED, RECOVERED_EMPTY} на входе N6 "
                    "(Stage 0 §8.0 C-10; машина §2.8)"),
            ))
            ok = False
    vpm_calls = getattr(replay_result, "vpm_recover_calls", None)
    if vpm_calls not in (0, 1):
        errors.append(_error_entry(
            stage=_STATE_CROSS,
            error_type="H76-B-27-семантика (H76-C-10: vpm_recover_calls "
                       "вне {0,1}; ED-30)",
            h76_code="H76-B-27",
            message=(
                f"H76-C-10: vpm_recover_calls == {vpm_calls!r} в "
                "ReplayResult R6 — РОВНО ОДИН глобальный vpm.recover() "
                "на сессию обязателен (ED-30; машина §4 C-10)"),
        ))
        ok = False
    # C-11 (Mode N): якоря композиции владельца — потребление
    # доказательства R6 + живая инспекция публичных config_sha256.
    run_spec_check = getattr(replay_result, "run_spec_anchor_check", None)
    engine_sha = getattr(engine, "config_sha256", None)
    ledger_sha = getattr(ledger, "config_sha256", None)
    if run_spec_check not in ("VERIFIED_BY_CHAIN_RECORDS",
                              "NOT_APPLICABLE_EMPTY_JOURNAL"):
        errors.append(_error_entry(
            stage=_STATE_CROSS,
            error_type="H76-B-19-семантика (H76-C-11: config identity "
                       "не верифицирован в N5)",
            h76_code="H76-B-19",
            message=(
                "H76-C-11: run_spec_anchor_check R6 == "
                f"{run_spec_check!r} — якорь конфигурации запуска не "
                "верифицирован (Mode N: по якорям композиции владельца, "
                "план R5 §19.1)"),
        ))
        ok = False
    if not _is_hex64(engine_sha) or not _is_hex64(ledger_sha):
        errors.append(_error_entry(
            stage=_STATE_CROSS,
            error_type="H76-B-19-семантика (H76-C-11: config_sha256 "
                       "композиции вне hex64-формы)",
            h76_code="H76-B-19",
            message=(
                "H76-C-11: engine.config_sha256="
                f"{engine_sha!r}, ledger.config_sha256={ledger_sha!r} — "
                "ожидаются SHA-256 hex64 якоря композиции владельца"),
        ))
        ok = False
    # C-12: сквозной исходный порядок EJ (Stage 0 §8.0 C-12 Correction B)
    ej_records = execution_journal.all_records()
    ej_order_ok = True
    for position, record in enumerate(ej_records):
        index = record.get("record_index")
        if isinstance(index, bool) or index != position:
            ej_order_ok = False
            break
    if not ej_order_ok:
        errors.append(_error_entry(
            stage=_STATE_CROSS,
            error_type="H76-B-22 (H76-C-12: сквозной исходный порядок EJ)",
            h76_code="H76-B-22",
            message=(
                "H76-C-12: all_records() EJ не непрерывен 0..n-1 в "
                "исходном порядке (первое нарушение на позиции "
                f"{position}: record_index={index!r}) — никакой "
                "пересортировки (Stage 0 §12 п.3)"),
        ))
        ok = False
    observed = ledger.observed_count("EXECUTION")
    coverage_ok = observed <= len(ej_records)
    if not coverage_ok:
        errors.append(_error_entry(
            stage=_STATE_CROSS,
            error_type="H76-B-22 (H76-C-12: AJ-покрытие > EJ)",
            h76_code="H76-B-22",
            message=(
                "H76-C-12: EXECUTION-покрытие chain "
                f"({observed}) превышает число записей EJ "
                f"({len(ej_records)}) — chain не может отражать больше "
                "EXECUTION-записей, чем существует в источнике "
                "(Stage 0 §8.0 C-12)"),
        ))
        ok = False
    return ej_order_ok, coverage_ok, observed, len(ej_records), ok


# --- RecoverySession (Stage 0 §10/§11 п.6; машина §2.8; документ 4 §7; ----
# --- план R7-7) ----------------------------------------------------------

def _recovery_session_gate(engine, vpm, recovery_session_opener, errors):
    """РОВНО ратифицированный протокол H7.5 (E1–E6, K2a, ED-29/30/31 —
    документ 4 §7: поведение H7.5 не меняется):
      * incomplete_fills() пуст → сессия НЕ запускается (0 вызовов);
      * непуст → владельческая open_recovery_session() + run() РОВНО
        ОДИН раз; повторный автоматический запуск ЗАПРЕЩЁН (машина
        §2.8);
      * SESSION_PASSED либо все незавершённые fill'ы получили
        документированные исходы (Outcome 1/2); rids с Outcome 3
        остаются заблокированными — честный исход, НЕ провал гейта
        (Stage 0 §11 п.6);
      * отказ сессии → BLOCKED (H76-B-27);
      * сессия НЕ персистируется: никаких session journal/checkpoints/
        resume tokens (машина §5; задача §7 п.9-11).
    После сессии EJ содержит легитимные recovery-записи исходов
    (fill_applied(recovery)/fill_voided/execution_blocked) — durable-
    следы в ЖУРНАЛЕ (in-memory объект), НЕ на диске."""
    incomplete = engine.incomplete_fills()
    incomplete_shas = tuple(fill.fill_sha256 for fill in incomplete)
    if not incomplete:
        return RecoverySessionEvidence(
            started=False, call_count=0, session_result=None,
            outcomes=(), blocked_rids=tuple(
                engine.blocked_runtime_instances()),
            vpm_recover_calls_in_session=None,
            incomplete_fills_before=0, documented_fills=(),
            undocumented_fills=()), incomplete_shas, True
    call_count = 0
    session_report = None
    try:
        session = recovery_session_opener()
        call_count = 1  # открытие + РОВНО один run() — без повторов
        session_report = session.run()
    except Exception as exc:
        if not _is_closed_model_failure(exc):
            raise
        errors.append(_error_entry(
            stage=_STATE_CROSS,
            error_type=type(exc).__name__,
            h76_code="H76-B-27",
            message=(
                "RecoverySession завершилась отказом: "
                f"{type(exc).__name__}: {exc} (машина §2.8: отказ "
                "сессии → RECOVERY_BLOCKED; повторный автоматический "
                "запуск ЗАПРЕЩЁН)"),
        ))
        return RecoverySessionEvidence(
            started=True, call_count=call_count, session_result=None,
            outcomes=(), blocked_rids=tuple(
                engine.blocked_runtime_instances()),
            vpm_recover_calls_in_session=None,
            incomplete_fills_before=len(incomplete_shas),
            documented_fills=(),
            undocumented_fills=incomplete_shas), incomplete_shas, False
    if not isinstance(session_report, Mapping):
        errors.append(_error_entry(
            stage=_STATE_CROSS,
            error_type="H76-B-27-семантика (RecoverySession вернула "
                       "не Mapping)",
            h76_code="H76-B-27",
            message=(
                "RecoverySession.run() вернул "
                f"{type(session_report).__name__} вместо Mapping-отчёта "
                "(документ 4 §7; отказ → BLOCKED)"),
        ))
        return RecoverySessionEvidence(
            started=True, call_count=call_count, session_result=None,
            outcomes=(), blocked_rids=tuple(
                engine.blocked_runtime_instances()),
            vpm_recover_calls_in_session=None,
            incomplete_fills_before=len(incomplete_shas),
            documented_fills=(),
            undocumented_fills=incomplete_shas), incomplete_shas, False
    session_result = session_report.get("session_result")
    outcomes = tuple(
        dict(outcome) for outcome in
        (session_report.get("outcomes") or ()) if isinstance(outcome,
                                                             Mapping))
    blocked_rids = tuple(sorted(
        rid for rid in (session_report.get("blocked_rids") or ())
        if isinstance(rid, str)))
    vpm_calls_in_session = session_report.get("vpm_recover_calls")
    if session_result != _SESSION_PASSED:
        errors.append(_error_entry(
            stage=_STATE_CROSS,
            error_type="H76-B-27 (RecoverySession не завершена "
                       "документированными исходами)",
            h76_code="H76-B-27",
            message=(
                f"RecoverySession session_result == {session_result!r} "
                f"(ожидалось РОВНО '{_SESSION_PASSED}'); EXG/per-rid "
                "отказы сессии → RECOVERY_BLOCKED (машина §2.8; никакой "
                "авто-повтор сессии)"),
        ))
        return RecoverySessionEvidence(
            started=True, call_count=call_count,
            session_result=session_result, outcomes=outcomes,
            blocked_rids=blocked_rids,
            vpm_recover_calls_in_session=vpm_calls_in_session,
            incomplete_fills_before=len(incomplete_shas),
            documented_fills=(),
            undocumented_fills=incomplete_shas), incomplete_shas, False
    # документированные исходы каждого незавершённого филла
    # (Stage 0 §11 п.6: Outcome 1/2; rids с Outcome 3 остаются
    # заблокированными — честный исход)
    post_records = engine.journal.all_records()
    documented = []
    undocumented = []
    for fill_sha in incomplete_shas:
        outcome_kind = None
        for record in post_records:
            payload = record.get("payload") or {}
            kind = record.get("kind")
            if payload.get("fill_sha256") != fill_sha:
                continue
            if kind == "fill_applied":
                outcome_kind = "OUTCOME_1_APPLIED"
                break
            if kind == "fill_voided":
                outcome_kind = "OUTCOME_2_VOIDED"
                break
            if kind == "execution_blocked":
                outcome_kind = "OUTCOME_3_EXECUTION_BLOCKED"
                break
        if outcome_kind is None:
            undocumented.append(fill_sha)
        else:
            documented.append(fill_sha)
    if undocumented:
        errors.append(_error_entry(
            stage=_STATE_CROSS,
            error_type="H76-B-27 (незавершённые fill'ы без "
                       "документированного исхода)",
            h76_code="H76-B-27",
            message=(
                "RecoverySession: fill'ы без документированного исхода "
                f"(Outcome 1/2/3): {undocumented!r} (Stage 0 §11 п.6; "
                "машина §2.8 → RECOVERY_BLOCKED)"),
        ))
        return RecoverySessionEvidence(
            started=True, call_count=call_count,
            session_result=session_result, outcomes=outcomes,
            blocked_rids=blocked_rids,
            vpm_recover_calls_in_session=vpm_calls_in_session,
            incomplete_fills_before=len(incomplete_shas),
            documented_fills=tuple(documented),
            undocumented_fills=tuple(undocumented)), \
            incomplete_shas, False
    evidence = RecoverySessionEvidence(
        started=True, call_count=call_count, session_result=session_result,
        outcomes=outcomes, blocked_rids=blocked_rids,
        vpm_recover_calls_in_session=vpm_calls_in_session,
        incomplete_fills_before=len(incomplete_shas),
        documented_fills=tuple(documented),
        undocumented_fills=())
    return evidence, incomplete_shas, True


def _resolve_incomplete_pairs(fill_pairs, ej_records):
    """Повторная оценка незавершённых пар ПОСЛЕ сессии (план R7-3/R7-7):
    каждый незавершённый филл получил документированный исход — пара
    закрывается исходом (Outcome 1: fill_applied(recovery); Outcome 2:
    fill_voided; Outcome 3: honest blocked rid — НЕ провал гейта,
    Stage 0 §11 п.6). Сама полная сверка пар уже выполнена повторно
    (проход 2) над post-session EJ; здесь — только итоговые статусы
    пар, оставшихся INCOMPLETE_SESSION_PENDING (филлы Outcome 3).
    Возвращает обновлённый кортеж fill_pairs."""
    outcome_by_fill = {}
    for record in ej_records:
        payload = record.get("payload") or {}
        fill_sha = payload.get("fill_sha256")
        kind = record.get("kind")
        if fill_sha is None:
            continue
        if kind == "fill_applied":
            outcome_by_fill.setdefault(fill_sha,
                                       "INCOMPLETE_RESOLVED_APPLIED")
        elif kind == "fill_voided":
            outcome_by_fill.setdefault(fill_sha,
                                       "INCOMPLETE_RESOLVED_VOIDED")
        elif kind == "execution_blocked":
            outcome_by_fill.setdefault(
                fill_sha, "INCOMPLETE_RESOLVED_BLOCKED_OUTCOME_3")
    resolved = []
    for pair in fill_pairs:
        if pair.status != "INCOMPLETE_SESSION_PENDING":
            resolved.append(pair)
            continue
        status = outcome_by_fill.get(pair.fill_sha256,
                                     "INCOMPLETE_RESOLVED_BLOCKED_OUTCOME_3")
        # прямая сборка frozen dataclass (без dataclasses.replace —
        # структурный запрет .replace-вызовов в production R2–R5; поле
        # fill_sha256 дублируется в конструкторе намеренно)
        resolved.append(FillPairEvidence(
            transition_sha256=pair.transition_sha256,
            transition_kind=pair.transition_kind,
            runtime_instance_id=pair.runtime_instance_id,
            stream_epoch=pair.stream_epoch,
            decision_sha256=pair.decision_sha256,
            fill_sha256=pair.fill_sha256,
            status=status,
            pj_record_index=pair.pj_record_index,
            ej_order_record_index=pair.ej_order_record_index,
            ej_fill_created_record_index=pair.ej_fill_created_record_index,
            ej_fill_applied_record_index=pair.ej_fill_applied_record_index))
    return tuple(resolved)


# --- N7 финальная приёмка: девять условий Stage 0 §11 (Mode N-сужение; ----
# --- план R7-8) ----------------------------------------------------------

def _final_acceptance(recovery_report, replay_result, deliver_evidence,
                      fill_pairs, reset_classifications,
                      session_evidence, engine, vpm, ledger,
                      execution_journal, candidate_generation):
    """RECOVERY_COMPLETE объявляется РОВНО при одновременном выполнении
    Stage 0 §11 п.1–9 в Mode N-сужении (план R7-8). Каждое условие —
    точная проверка + фактическое доказательство + PASS/FAIL/
    NOT_APPLICABLE + ссылка на данные R5/R6/N6."""
    conditions = []

    def add(number, passed, not_applicable, evidence):
        status = "NOT_APPLICABLE" if not_applicable else \
            ("PASS" if passed else "FAIL")
        conditions.append(AcceptanceCondition(
            number=number, status=status, evidence=evidence))

    journals = getattr(replay_result, "journals", {}) or {}
    boundary_ok = bool(getattr(replay_result, "replay_validated", False)) \
        and all(
            evidence.continuity_verified and
            evidence.digest_recompute_match and
            evidence.segment_anchor_match and evidence.boundary_records_match
            for evidence in journals.values()) and \
        bool(journals)
    add(1, boundary_ok, False,
        "ReplayResult R6: replay_validated="
        f"{getattr(replay_result, 'replay_validated', None)!r}; "
        f"журналов проверено: {len(journals)}; continuity/"
        "per-record record_sha256/digest-пересчёт/границы ack K — "
        "Stage 0 §5–§7 (условие §11 п.1)")

    live_statuses = {
        "engine": getattr(engine, "recovery_status", None),
        "vpm": getattr(vpm, "recovery_status", None),
        "ledger": getattr(ledger, "recovery_status", None),
    }
    statuses_ok = all(status in _LAYER_RECOVERED_STATUSES
                      for status in live_statuses.values()) and all(
        getattr(replay_result, f"{name}_recovery_status", None)
        in _LAYER_RECOVERED_STATUSES
        for name in ("engine", "vpm", "ledger"))
    add(2, statuses_ok, False,
        f"recovery_status (R6/живая инспекция): {live_statuses!r} "
        "(Stage 0 §11 п.2)")

    verify_chain = getattr(replay_result, "verify_chain_status", None)
    deliver_ok = deliver_evidence is not None and \
        deliver_evidence.reconcile_status == _RECONCILED
    add(3, verify_chain == "VERIFIED" and deliver_ok, False,
        f"R6 verify_chain={verify_chain!r} (H76-C-7); N6 deliver → "
        f"{deliver_evidence.reconcile_status if deliver_evidence else None!r}"
        " (H76-C-6; Stage 0 §11 п.3)")

    fill_ok = all(pair.status in (
        "CLOSED_APPLIED", "INCOMPLETE_RESOLVED_APPLIED",
        "INCOMPLETE_RESOLVED_VOIDED",
        "INCOMPLETE_RESOLVED_BLOCKED_OUTCOME_3")
        for pair in fill_pairs)
    add(4, fill_ok, False,
        f"двусторонняя сверка EJ↔PJ: {len(fill_pairs)} fill-пар "
        "закрыты в обе стороны (таблицы §8.1/§8.2; H76-C-5a; "
        "Stage 0 §11 п.4)")

    reset_ok = all(cell.outcome == "RECOVERY_COMPLETE"
                   for cell in reset_classifications)
    add(5, reset_ok, len(reset_classifications) == 0,
        f"RESET-матрица §9: {len(reset_classifications)} ячеек "
        "классифицировано, непоказуемых комбинаций нет (H76-C-5b; "
        "Stage 0 §11 п.5)" if reset_classifications else
        "RESET-записи в подтверждённой истории отсутствуют — матрице "
        "нечего классифицировать (NOT_APPLICABLE)")

    session_ok = (not session_evidence.started and
                  session_evidence.incomplete_fills_before == 0) or \
        (session_evidence.started and
         session_evidence.call_count == 1 and
         session_evidence.session_result == _SESSION_PASSED and
         not session_evidence.undocumented_fills)
    add(6, session_ok, False,
        "RecoverySession: " +
        ("не запускалась — incomplete_fills() пуст (Stage 0 §11 п.6)"
         if not session_evidence.started else
         f"РОВНО 1 запуск; session_result="
         f"{session_evidence.session_result!r}; документировано "
         f"{len(session_evidence.documented_fills)} филлов; Outcome 3 "
         f"rids (честно заблокированы): "
         f"{session_evidence.blocked_rids!r}"))

    run_spec_check = getattr(replay_result, "run_spec_anchor_check", None)
    anchors_ok = run_spec_check in ("VERIFIED_BY_CHAIN_RECORDS",
                                    "NOT_APPLICABLE_EMPTY_JOURNAL")
    add(7, anchors_ok, False,
        "Mode N: metadata-якоря C-8/C-9/C-11 НЕПРИМЕНИМЫ (закрытая "
        "схема R4-A — легальное отсутствие, деградация зафиксирована); "
        "якоря композиции владельца: run_spec_anchor_check="
        f"{run_spec_check!r} (R6; Stage 0 §11 п.7)")

    r5_ok = bool(recovery_report.boundary_validated) and \
        recovery_report.confirmed_generation is not None
    add(8, r5_ok, False,
        "ACK-цепочка верифицирована R5 (N2/N3: цепочка 1..K, bindы, "
        "границы); гейт инициализации H76-C-15 пройден (R5 discovery); "
        "Mode N: witness-связки H76-C-13(witness)/C-14/C-16 "
        "NOT_APPLICABLE — witness-каталог отсутствует (документ 2 §1/§10; "
        "Stage 0 §11 п.8)")

    gates_ok = all(condition.status in ("PASS", "NOT_APPLICABLE")
                   for condition in conditions) and \
        getattr(replay_result, "errors", ()) == ()
    add(9, gates_ok, False,
        "ни один гейт H76-C-* не провален: условия 1–8 выше — РОВНО "
        "ноль FAIL (PASS/NOT_APPLICABLE допустимы) + ошибки "
        "R6 ReplayResult пусты (Stage 0 §11 п.9)")
    return tuple(conditions), all(
        condition.status in ("PASS", "NOT_APPLICABLE")
        for condition in conditions) and not candidate_generation


# --- точка входа ----------------------------------------------------------

def run_crosslayer(recovery_report, replay_result, *, engine, vpm, ledger,
                   execution_journal, recovery_session_opener
                   ) -> FinalRecoveryReport:
    """N6 CROSS_LAYER_VERIFICATION + N7 FINAL ACCEPTANCE (документ 5 §3
    Шаги 5–6; Stage 0 §8–§11; машина §2.8–§2.9; план R7-1..R7-9).

    Входы:
      * recovery_report — RecoveryReport R5 (валидированная
        COMPLETE-граница; evidence R5);
      * replay_result — ReplayResult R6 (зелёный N5) либо None (N5 не
        завершён → BLOCKED без запуска N6);
      * engine / vpm / ledger / execution_journal — ВОССТАНОВЛЕННЫЕ
        объекты слоёв, использованные R6 (публичные API; никаких
        приватных мутаций — документ 4 §7);
      * recovery_session_opener — владельческая фабрика callable() →
        RecoverySession (прецедент composition.open_recovery_session();
        сессия вызывается КАК ЕСТЬ — E1–E6, K2a, ED-29/30/31).

    Детерминирован; fail-closed; отказ любого шага → RECOVERY_BLOCKED с
    инвентарём (ErrorEntry закрытой модели); read-only: НОЛЬ дисковых
    операций; RESUME честно заблокирован; flush НЕ вызывается.

    Нарушение контракта ВЫЗОВА (типы аргументов) → стандартный ValueError
    (прецедент run_replay)."""
    # --- контракты вызова (ValueError) ---------------------------------
    if not isinstance(recovery_report, RecoveryReport):
        raise ValueError(
            "recovery_report: ожидается RecoveryReport R5 (durable_"
            f"persistence.recovery.results); получено "
            f"{type(recovery_report).__name__}")
    if replay_result is not None and \
            not hasattr(replay_result, "replay_validated"):
        raise ValueError(
            "replay_result: ожидается ReplayResult R6 "
            "(durable_persistence.recovery.replay) или None; получено "
            f"{type(replay_result).__name__}")

    root_path = recovery_report.root_path
    confirmed_generation = recovery_report.confirmed_generation
    per_journal_boundaries = dict(
        recovery_report.per_journal_boundaries or {})
    r6_states = tuple(getattr(replay_result, "states_executed", ())
                      if replay_result is not None else ())
    errors = []
    warnings = []
    states_executed = list(r6_states)

    def blocked(next_generation=None, *, flush_permitted=False,
                deliver_evidence=None, fill_pairs=(), reset_cells=(),
                session_evidence=None, acceptance=()):
        return FinalRecoveryReport(
            root_path=root_path,
            outcome=RecoveryOutcome.RECOVERY_BLOCKED,
            confirmed_generation=confirmed_generation,
            next_generation=next_generation,
            states_executed=tuple(states_executed),
            states_pending=tuple(
                state for state in STATES_PENDING_R7
                if state not in states_executed),
            per_journal_boundaries=per_journal_boundaries,
            r5_report=recovery_report,
            replay_result=replay_result,
            n6_evidence=CrossLayerEvidence(
                deliver=deliver_evidence, fill_pairs=fill_pairs,
                diagnostic_records_counted=0,
                ej_original_order_verified=False,
                aj_coverage_le_ej=None, aj_observed_count=None,
                ej_record_count=None,
                execution_blocked_rids=execution_blocked_rids_of(
                    execution_journal)),
            reset_classifications=reset_cells,
            recovery_session=session_evidence or RecoverySessionEvidence(
                started=False, call_count=0, session_result=None,
                outcomes=(), blocked_rids=(),
                vpm_recover_calls_in_session=None,
                incomplete_fills_before=0, documented_fills=(),
                undocumented_fills=()),
            acceptance_conditions=acceptance,
            mode_n_degradations=_MODE_N_DEGRADATIONS,
            checks_not_performed=_CHECKS_NOT_PERFORMED,
            resume_status=RESUME_BLOCKED_STATEMENT,
            subsequent_flush_permitted=flush_permitted,
            n07v_owner_decision_pending=True,
            n07v_statement=_N07V_STATEMENT,
            partial_ack_candidate_generation=candidate_generation_of(
                recovery_report),
            errors=tuple(errors), warnings=tuple(warnings))

    # --- R7-1: предусловия (план R7-1; документ 4 §7) ------------------
    candidate_generation = candidate_generation_of(recovery_report)
    if recovery_report.outcome is not None or \
            not recovery_report.boundary_validated or \
            confirmed_generation is None:
        errors.append(_error_entry(
            stage="STARTUP",
            error_type="RecoveryReport (R5) не является валидированной "
                       "COMPLETE-границей",
            h76_code=None,
            message=(
                "N6/N7 не начинаются: R5-отчёт не несёт валидированной "
                f"границы (outcome={recovery_report.outcome!r}, "
                f"boundary_validated="
                f"{recovery_report.boundary_validated!r}); после BLOCKED "
                "flush/recovery-продолжение запрещены (документ 4 §7)"),
        ))
        return blocked()
    if replay_result is None or \
            not getattr(replay_result, "replay_validated", False) or \
            getattr(replay_result, "outcome", None) is not None or \
            tuple(getattr(replay_result, "errors", ()) or ()):
        # Коррекция R7-A (совместимость с Python 3.11): многострочное
        # выражение внутри f-строки недопустимо до PEP 701 (Python 3.12).
        # Счётчик ошибок replay вынесен в отдельный оператор; текст
        # диагностики не изменён.
        replay_error_count = len(
            tuple(getattr(replay_result, "errors", ()) or ()))
        errors.append(_error_entry(
            stage=_STATE_CROSS,
            error_type="ReplayResult (R6) не является зелёным N5",
            h76_code=None,
            message=(
                "N6 не начинается: ReplayResult R6 не валидирован "
                f"(replay_validated="
                f"{getattr(replay_result, 'replay_validated', None)!r}, "
                f"outcome={getattr(replay_result, 'outcome', None)!r}, "
                f"errors={replay_error_count}) — машина §2.8 требует все "
                "три слоя восстановленными независимо"),
        ))
        return blocked()
    if getattr(replay_result, "root_path", None) != root_path or \
            getattr(replay_result, "confirmed_generation", None) != \
            confirmed_generation:
        errors.append(_error_entry(
            stage=_STATE_CROSS,
            error_type="ValueError-семантика: R5/R6 относятся к разным "
                       "границам/корням",
            h76_code=None,
            message=(
                "R7-1: replay_result "
                f"(root={getattr(replay_result, 'root_path', None)!r}, "
                f"K={getattr(replay_result, 'confirmed_generation', None)!r})"
                f" не согласован с R5-отчётом (root={root_path!r}, "
                f"K={confirmed_generation!r})"),
        ))
        return blocked()
    verify_chain_status = getattr(replay_result, "verify_chain_status", None)
    if verify_chain_status != "VERIFIED":
        errors.append(_error_entry(
            stage=_STATE_CROSS,
            error_type="H76-B-23 (H76-C-7: verify_chain R6 не VERIFIED)",
            h76_code="H76-B-23",
            message=(
                "N6 не начинается: R6 verify_chain_status == "
                f"{verify_chain_status!r} (Stage 0 §11 п.3 требует "
                "VERIFIED до приёмки)"),
        ))
        return blocked()

    # --- контракты слоёв и владельческой фабрики сессии (ValueError; ---
    # --- проверяются ПОСЛЕ предусловий R5/R6: на отказных путях до N6 ---
    # --- слои могут быть не переданы) ----------------------------------
    for name, obj, protocol in (
            ("engine", engine, ("recovery_status", "incomplete_fills",
                                "journal", "config_sha256")),
            ("vpm", vpm, ("recovery_status", "journal")),
            ("ledger", ledger, ("recovery_status", "journal",
                                "config_sha256", "observed_count")),
            ("execution_journal", execution_journal,
             ("all_records", "verify_continuity"))):
        if obj is None or any(not callable(getattr(obj, attr, None)) and
                              not hasattr(obj, attr)
                              for attr in protocol):
            got = type(obj).__name__ if obj is not None else None
            raise ValueError(
                f"{name}: ожидается восстановленный объект слоя с "
                f"публичным протоколом {'/'.join(protocol)}; получено "
                f"{got}")
    if not callable(recovery_session_opener):
        raise ValueError(
            "recovery_session_opener: ожидается владельческая фабрика "
            "callable() -> RecoverySession (прецедент composition."
            "open_recovery_session(); документ 4 §7); получено "
            f"{type(recovery_session_opener).__name__}")

    # --- R7-2: H76-C-6 deliver (Stage 0 §8.0) --------------------------
    deliver_evidence = _deliver_gate(execution_journal, ledger, errors)
    if deliver_evidence is None:
        return blocked()

    pj_records = tuple(vpm.journal.all_records())
    ej_records = tuple(execution_journal.all_records())
    incomplete_before = tuple(
        fill.fill_sha256 for fill in engine.incomplete_fills())

    # --- R7-3: H76-C-5a fill-пары (таблицы §8.1/§8.2; проход 1) --------
    fill_pairs, incomplete_pairs_pass1, fill_ok = _fill_pair_gate(
        pj_records, ej_records, set(incomplete_before), errors, warnings)
    if not fill_ok:
        return blocked(deliver_evidence=deliver_evidence,
                       fill_pairs=tuple(fill_pairs))

    # --- R7-4: H76-C-5b RESET-матрица (Stage 0 §9) ---------------------
    reset_cells, reset_ok = _reset_matrix_gate(pj_records, ej_records,
                                               errors)
    if not reset_ok:
        return blocked(deliver_evidence=deliver_evidence,
                       fill_pairs=tuple(fill_pairs),
                       reset_cells=reset_cells)

    # --- R7-5: H76-C-5c диагностический класс (без ложных отказов) -----
    diagnostic_count = _diagnostic_class_count(pj_records)

    # --- R7-6: H76-C-10/11/12 (Stage 0 §8.0) ---------------------------
    (ej_order_ok, coverage_ok, observed, ej_count,
     summary_ok) = _summary_gates(replay_result, engine, vpm, ledger,
                                  execution_journal, errors)
    if not summary_ok:
        return blocked(deliver_evidence=deliver_evidence,
                       fill_pairs=tuple(fill_pairs),
                       reset_cells=reset_cells)

    # --- R7-7: RecoverySession КАК ЕСТЬ (Stage 0 §10/§11 п.6) ----------
    session_evidence, incomplete_shas, session_ok = _recovery_session_gate(
        engine, vpm, recovery_session_opener, errors)
    if not session_ok:
        return blocked(deliver_evidence=deliver_evidence,
                       fill_pairs=tuple(fill_pairs),
                       reset_cells=reset_cells,
                       session_evidence=session_evidence)
    # --- R7-3 (проход 2): повторная ДВУСТОРОННЯЯ сверка ПОСЛЕ сессии ---
    # (легитимные recovery-записи исходов в EJ проверяются теми же
    # таблицами §8.1/§8.2: fill_applied(recovery) — полная binding-сверка
    # 10 полей; fill_voided — доказанное отсутствие PJ-перехода)
    post_ej_records = tuple(engine.journal.all_records())
    post_incomplete = set(fill.fill_sha256
                          for fill in engine.incomplete_fills())
    fill_pairs, _, fill_ok = _fill_pair_gate(
        pj_records, post_ej_records, post_incomplete, errors, warnings)
    if not fill_ok:
        return blocked(deliver_evidence=deliver_evidence,
                       fill_pairs=tuple(fill_pairs),
                       reset_cells=reset_cells,
                       session_evidence=session_evidence)
    fill_pairs = _resolve_incomplete_pairs(tuple(fill_pairs),
                                           post_ej_records)
    states_executed.append(_STATE_CROSS)

    # --- R7-8: N7 финальная приёмка (Stage 0 §11 п.1–9) ----------------
    conditions, acceptance_ok = _final_acceptance(
        recovery_report, replay_result, deliver_evidence, fill_pairs,
        reset_cells, session_evidence, engine, vpm, ledger,
        execution_journal, candidate_generation)
    if not acceptance_ok:
        if candidate_generation:
            errors.append(_error_entry(
                stage=_STATE_COMPLETE,
                error_type="AckStateUnprovableError-семантика "
                           "(H76-B-31N; N-07(v) owner decision pending)",
                h76_code="H76-B-31N",
                message=(
                    "N7: финальная приёмка хранилища с кандидатом "
                    "частичного ACK поколения "
                    f"{candidate_generation:06d} требует решения "
                    "владельца: вариант N-07(v) A/B/C1/C2 НЕ выбран "
                    "(досье §9.4); кандидат остаётся "
                    "ЗАДОКУМЕНТИРОВАННЫМ и НЕ принятым; подтверждённая "
                    "граница K не двигается; веточный терминальный "
                    "исход не выдаётся (задача R7 §3; существующая "
                    "BLOCKED-семантика)"),
            ))
        else:
            failed = [condition.number for condition in conditions
                      if condition.status != "PASS"]
            errors.append(_error_entry(
                stage=_STATE_COMPLETE,
                error_type="N7: условия Stage 0 §11 не доказаны",
                h76_code=None,
                message=(
                    "N7: RECOVERY_COMPLETE не объявляется — условия "
                    f"Stage 0 §11 п.1–9 со статусом FAIL/NOT_APPLICABLE: "
                    f"{failed!r} (план R7-8; никакого auto-перехода "
                    "BLOCKED→COMPLETE — Stage 0 §12 п.1)"),
            ))
        return blocked(
            deliver_evidence=deliver_evidence, fill_pairs=fill_pairs,
            reset_cells=reset_cells, session_evidence=session_evidence,
            acceptance=conditions, flush_permitted=False)

    # --- R7-9: RECOVERY_COMPLETE + отчёт (документ 5 §3 Шаг 6) ---------
    warnings.append(
        "RESUME заблокирован по построению (EPOCH_CONTINUATION_"
        "UNAVAILABLE; OD-H76-3 DEFER_PENDING_EVIDENCE; L-18; S-03): "
        "никакого RESUME API, никакой новой эпохи, никакой "
        "автоматической активации исполнения (L-17; машина §2.9)")
    warnings.append(
        "последующий flush НЕ выполняется автоматически: "
        "subsequent_flush_permitted=True означает ЛИШЬ владельческое "
        "РАЗРЕШЕНИЕ через существующий FlushCoordinator (документ 4 §7; "
        "документ 5 §3 Шаг 6); решение о фактической записи — за "
        "владельцем")
    states_executed.append(_STATE_COMPLETE)
    candidate_warning = None
    if candidate_generation:
        # недостижимо на зелёном пути (acceptance_ok=False при
        # кандидате); защитная фиксация для полноты отчёта
        candidate_warning = (
            "Кандидат частичного ACK N-07(v) поколения "
            f"{candidate_generation:06d} задокументирован, НЕ принят; "
            "в restore не входил (досье §3 Q2/Q6)")
    if candidate_warning:
        warnings.append(candidate_warning)
    return FinalRecoveryReport(
        root_path=root_path,
        outcome=RecoveryOutcome.RECOVERY_COMPLETE,
        confirmed_generation=confirmed_generation,
        next_generation=confirmed_generation + 1,  # ТОЛЬКО отчётное
        states_executed=tuple(states_executed),
        states_pending=(),
        per_journal_boundaries=per_journal_boundaries,
        r5_report=recovery_report,
        replay_result=replay_result,
        n6_evidence=CrossLayerEvidence(
            deliver=deliver_evidence, fill_pairs=tuple(fill_pairs),
            diagnostic_records_counted=diagnostic_count,
            ej_original_order_verified=ej_order_ok,
            aj_coverage_le_ej=coverage_ok, aj_observed_count=observed,
            ej_record_count=ej_count,
            execution_blocked_rids=execution_blocked_rids_of(
                execution_journal)),
        reset_classifications=reset_cells,
        recovery_session=session_evidence,
        acceptance_conditions=conditions,
        mode_n_degradations=_MODE_N_DEGRADATIONS,
        checks_not_performed=_CHECKS_NOT_PERFORMED,
        resume_status=RESUME_BLOCKED_STATEMENT,
        subsequent_flush_permitted=True,
        n07v_owner_decision_pending=True,
        n07v_statement=_N07V_STATEMENT,
        partial_ack_candidate_generation=candidate_generation,
        errors=(), warnings=tuple(warnings))


def candidate_generation_of(recovery_report):
    """Поколение кандидата N-07(v) из R5-отчёта (None — кандидата нет)."""
    candidate = getattr(recovery_report, "partial_ack_candidate", None)
    return getattr(candidate, "generation", None) \
        if candidate is not None else None


def execution_blocked_rids_of(execution_journal):
    """Честный перечень rids с execution_blocked-записями в EJ
    (Outcome 3-семантика: rids остаются заблокированными; Stage 0 §11
    п.6 — фиксируется в отчёте, НЕ провал гейта). Только чтение.
    None (слои не переданы на отказном пути до N6) — пустой перечень."""
    if execution_journal is None:
        return ()
    rids = set()
    for record in execution_journal.all_records():
        if record.get("kind") == "execution_blocked":
            rid = record.get("runtime_instance_id")
            if isinstance(rid, str) and rid:
                rids.add(rid)
    return tuple(sorted(rids))
