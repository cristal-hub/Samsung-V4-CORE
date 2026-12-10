# durable_persistence/recovery/report.py
# SAMSUNG V4 CORE — H7.6 — R5 — BLOCKED-ДИАГНОСТИКА И ОТЧЁТ R5-ПОСТАВКИ
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Нормативные источники:
#   * документ 5 §10.2 (Correction A-4) — ОБЯЗАТЕЛЬНЫЕ честные
#     формулировки диагностических отчётов: подтверждённая граница
#     означает «все присутствующие артефакты верифицированы до
#     границы», а НЕ «история не была утрачена» и НЕ «артефакты
#     гарантированно durable»;
#   * документ 5 §7 — закрытый перечень владельческих путей
#     (TRUNC-1/RST-1/INIT-1; только вручную);
#   * документ 2 §7 N6 (L-1) — PI-2 NOT COVERED: гейты ЯКОРНЫЕ, НЕ
#     порядковые;
#   * план §3.3 прим. 1 (ISSUE A), §7.3 (ISSUE B), §16.3 (report.py),
#     §19.7 (N-07(v)/R4-A — решение владельца).
#
# Границы: отчёт — frozen dataclass (НЕ исключение); детерминирован;
# никаких телеметрий и time-полей (B-2); НИКАКОГО отчёта терминального
# RECOVERY_COMPLETE в R5 (§3.3 прим. 1); коды ошибок — только
# существующие позиции закрытой модели (документ 4 §6).

from typing import Optional, Tuple

from durable_persistence.recovery.results import (
    ErrorEntry,
    GateCounters,
    PartialAckCandidateInfo,
    RecoveryOutcome,
    RecoveryReport,
    RECOVER_EXISTING,
    STATES_PENDING_R5,
    StorageInventory,
)

__all__ = ["HONEST_STATEMENTS", "OWNER_PATH_DIAGNOSTICS",
           "error_entry_for", "build_boundary_report",
           "build_blocked_report"]

# Обязательные честные формулировки (документ 5 §10.2; план §7.1
# примечание; §9). Входят в КАЖДЫЙ отчёт R5.
HONEST_STATEMENTS = (
    "Подтверждённая граница означает «все присутствующие артефакты "
    "верифицированы до границы», а НЕ «история не была утрачена» и НЕ "
    "«артефакты гарантированно durable» (durability — U9/U1/U2, "
    "документ 3 §5; эмпирические свидетельства — только R8-B "
    "per-конфигурация; документ 5 §10.2).",
    "Отсутствие хвостовых артефактов НЕ доказывает отсутствие утраты "
    "последнего подтверждённого поколения (L-9); координированная "
    "утрата поколения K локально неотличима от чистой границы K−1 "
    "(OD-NEW-2 ACCEPT OPTION α; вне-полосный журнал поколений не "
    "вводится).",
    "PI-2 (глобальный межжурнальный порядок EJ↔PJ) NOT COVERED: гейты "
    "R5 ЯКОРНЫЕ, НЕ порядковые (документ 2 §7 N6; L-1).",
    "Полный протокол восстановления (N5: restore_records/replay; N6: "
    "cross-layer; RecoverySession; терминальный "
    "RecoveryOutcome.RECOVERY_COMPLETE) — этапы R6/R7; R5-поставка "
    "выдаёт валидированную COMPLETE-границу или RECOVERY_BLOCKED "
    "(план §3.3 прим. 1, ISSUE A).",
    "RESUME заблокирован по построению (EPOCH_CONTINUATION_UNAVAILABLE; "
    "OD-H76-3 DEFER_PENDING_EVIDENCE; L-18; C-3).",
)

# Владельческая диагностика по кодам отказа (документ 5 §7 — закрытый
# перечень допустимых путей; ТОЛЬКО вручную; никаких автоматических
# путей — документ 2 §9 п.3/п.10).
OWNER_PATH_DIAGNOSTICS = {
    "H76-B-31N": (
        "Владельческие пути для неподтверждённого хвоста (документ 5 §7, "
        "закрытый перечень, ТОЛЬКО вручную, с incident record — §9.1): "
        "TRUNC-1 (удалить ТОЛЬКО артефакты generation==G после "
        "верификации, что удаляемое НЕ подтверждено), RST-1 "
        "(восстановление из внешней копии с ЦЕЛИКОМ валидацией копии "
        "recovery-алгоритмом), INIT-1 (только новое хранилище или после "
        "владельческой записи о стирании). Автоматическое отбрасывание "
        "хвоста запрещено (документ 2 §9 п.3).",
    ),
    "H76-B-28N": (
        "Неизвестный артефакт не удаляется автоматически: разбор — "
        "владельцем (runbook RB-2/TRUNC-1 или RB-5; документ 2 §1.2; "
        "документ 5 §9).",
    ),
    "H76-B-33N": (
        "Повреждение подтверждённого объекта невосполнимо средствами "
        "H7.6 без внешней копии (runbook RB-3/RB-4: RST-1; документ 5 "
        "§9); никаких автоматических исправлений (R4-A §25; документ 2 "
        "§9).",
    ),
    "H76-B-32N": (
        "Утрата подтверждённого объекта: инвентарь → образ → RST-1 "
        "(runbook RB-4; документ 5 §9); без копии — потеря "
        "неисправима (L-21) — владельческое решение.",
    ),
    "H76-B-34N": (
        "Пустое хранилище при RECOVER_EXISTING: история неизвестна "
        "(H76-B-34N; документ 2 §7 N1); создание нового хранилища — "
        "ЯВНАЯ команда владельца init_storage(INITIALIZE_NEW) вне "
        "recovery-движка (C-9; план §14.3).",
    ),
    "H76-B-37N": (
        "Домен хранилища недоступен (runbook RB-5/RB-6; документ 5 §9): "
        "после восстановления доступа — обычный recovery; полная "
        "потеря неотличима от нового хранилища (L-11) — решение всегда "
        "владельческое.",
    ),
    "H76-B-01N": (
        "Несовместимый формат/структура: владелец разбирает артефакты "
        "(никаких авто-исправлений; документ 2 §9).",
    ),
}

# Mapping классов ЗАКРЫТОЙ модели → существующие коды Mode N
# (документ 4 §6; документ 2 §7; НИКАКИХ новых кодов).
ERROR_H76_CODE_BY_CLASS = {
    "UnknownArtifactError": "H76-B-28N",
    "StorageUnavailableError": "H76-B-37N",
    "StorageRootNotFoundError": "H76-B-37N",
    "PathRedirectionError": "H76-B-37N",
    "UnsupportedVolumeError": "H76-B-37N",
    "PathUnavailableError": "H76-B-37N",
    "StorageIOError": "H76-B-37N",
    "StorageFormatMissingError": "H76-B-34N",
    "StorageFormatInvalidError": "H76-B-01N",
    "ContentHashMismatchError": "H76-B-01N",
    "FormatVersionUnsupportedError": "H76-B-01N",
    "StructureInvalidError": "H76-B-01N",
    "PersistenceFormatError": "H76-B-01N",
    "ChainGapError": "H76-B-33N",
    "ChainBranchError": "H76-B-33N",
    "ChainCorruptionError": "H76-B-33N",
    "VerifyFailedError": "H76-B-33N",
    "AckStateUnprovableError": "H76-B-31N",
    "ConfirmedArtifactMissingError": "H76-B-32N",
    "SegmentOrderError": "H76-B-21N/22N",
    "WriteOnceViolationError": "H76-B-26N",
}


def error_entry_for(stage, exc):
    """Типизированная запись об отказе из СУЩЕСТВУЮЩЕГО исключения
    закрытой модели (никаких новых классов; переименования запрещены —
    ТЗ §16)."""
    error_type = type(exc).__name__
    code = ERROR_H76_CODE_BY_CLASS.get(error_type)
    return ErrorEntry(
        stage=stage,
        error_type=error_type,
        h76_code=code,
        message=str(exc),
    )


def build_boundary_report(*, intent, root_path, inventory, counters,
                          confirmed_generation, next_generation,
                          per_journal_boundaries, classification, warnings,
                          partial_ack_candidate):
    """Отчёт валидированной COMPLETE-границы (план §16.3 report.py;
    CORRECTION R5-A §3).

    outcome = None: терминальный исход полного протокола
    (RecoveryOutcome.RECOVERY_COMPLETE) в R5 НЕ эмитируется (ISSUE A);
    boundary_validated=True относится к подтверждённой границе K
    (confirmed_generation); при кандидате N-07(в): confirmed_generation
    = K = G−1, next_generation = G (поколение кандидата), границы —
    подтверждённой границы K; кандидат НЕ включается в подтверждённую
    границу, его N2–N4-результат — диагностический и живёт отдельно в
    partial_ack_candidate (полный каскад N2–N6 не выполнен; полное
    принятие — за пределами R5). full_protocol_outcome — отложенное
    поле, РОВНО None в R5.
    """
    candidate_notes: Tuple[str, ...] = ()
    warnings = tuple(warnings)
    if partial_ack_candidate is not None:
        candidate_notes = (
            "N-07(в): кандидат частичного ACK (утрачен только финальный "
            "'\\n') прошёл N2–N4-часть каскада ДИАГНОСТИЧЕСКИ по "
            "строгому зонду §7.3 плана (строгий парсер R4-A не ослаблен "
            "и не обойдён).",
            "Полный каскад N-07(в) N2–N6 НЕ выполнен: кандидат НЕ "
            "принят как подтверждённое поколение; confirmed_generation "
            "остаётся равным предыдущему подтверждённому поколению "
            f"K = {partial_ack_candidate.generation - 1}.",
            "Терминальное принятие частичного ACK (RECOVERY_COMPLETE на "
            "G) — полный протокол после R6/R7; R5 не эмитирует "
            "RecoveryOutcome.RECOVERY_COMPLETE.",
            "Продолжение записи после принятия частичного ACK НЕ "
            "разрешается этим результатом R5; решение владельца "
            "обязательно (план §19.7: N-07(v) ACCEPTANCE vs R4-A STRICT "
            "ACK RESOLUTION — NORMATIVE/IMPLEMENTATION INCOMPATIBILITY "
            "зафиксирована; R4-A не изменяется).",
        )
        warnings = warnings + (
            "ack-файл поколения "
            f"{partial_ack_candidate.generation:06d} остаётся на диске "
            "без финального '\\n' (write-once; R5 не исправляет артефакты "
            "— документ 2 §9).",
        )
    return RecoveryReport(
        intent=intent,
        root_path=root_path,
        outcome=None,
        boundary_validated=True,
        confirmed_generation=confirmed_generation,
        next_generation=next_generation,
        per_journal_boundaries=dict(per_journal_boundaries),
        counters=counters,
        states_executed=_states_executed_for_boundary(),
        states_pending=STATES_PENDING_R5,
        classification=classification,
        inventory=inventory,
        warnings=warnings,
        errors=(),
        owner_diagnostics=(),
        partial_ack_candidate=partial_ack_candidate,
        honest_statements=HONEST_STATEMENTS + candidate_notes,
        full_protocol_outcome=None,
    )


def build_blocked_report(*, intent, root_path, inventory, counters,
                         classification, warnings, error_entry,
                         owner_diagnostics, partial_ack_candidate,
                         states_executed, confirmed_generation=None):
    """BLOCKED-отчёт с полным диагностическим инвентарём (план §16.3;
    документ 5 §3: «RECOVERY_BLOCKED с кодом и полным инвентарём
    артефактов в диагностике»).

    outcome — ЕДИНСТВЕННОЕ значение закрытого RecoveryOutcome,
    устанавливаемое R5: RECOVERY_BLOCKED; boundary_validated=False;
    confirmed_generation — подтверждённый префикс, проверенный до
    отказа (None, если отказ до верификации цепочки);
    full_protocol_outcome — РОВНО None в R5.
    """
    owner_diagnostics = tuple(owner_diagnostics)
    code = error_entry.h76_code
    if code in OWNER_PATH_DIAGNOSTICS:
        owner_diagnostics = owner_diagnostics + OWNER_PATH_DIAGNOSTICS[code]
    return RecoveryReport(
        intent=intent,
        root_path=root_path,
        outcome=RecoveryOutcome.RECOVERY_BLOCKED,
        boundary_validated=False,
        confirmed_generation=confirmed_generation,
        next_generation=None,
        per_journal_boundaries={},
        counters=counters,
        states_executed=tuple(states_executed),
        states_pending=STATES_PENDING_R5,
        classification=classification,
        inventory=inventory,
        warnings=tuple(warnings),
        errors=(error_entry,),
        owner_diagnostics=owner_diagnostics,
        partial_ack_candidate=partial_ack_candidate,
        honest_statements=HONEST_STATEMENTS,
        full_protocol_outcome=None,
    )


def _states_executed_for_boundary():
    from durable_persistence.recovery.results import STATES_EXECUTED_R5
    return STATES_EXECUTED_R5
