# durable_persistence/recovery/engine.py
# SAMSUNG V4 CORE — H7.6 — R5 — RECOVERY STATE MACHINE (N0–N4)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Нормативные источники:
#   * RECOVERY_STATE_MACHINE §1/§2/§5 (Stage 0, Correction E; B-3) —
#     закрытая модель РОВНО 10 состояний; R5 исполняет РОВНО
#     STARTUP → STORAGE_DISCOVERY → FORMAT_VALIDATION →
#     INTEGRITY_VALIDATION; результат R5-поставки: валидированная
#     COMPLETE-граница | RECOVERY_BLOCKED; прерванный recovery — с нуля
#     (RECOVERY_STATE_MACHINE §5);
#   * документ 5 §2 (Mode N-заполнение) и §3 (Шаги 0–3: «Отказ ЛЮБОГО
#     шага → RECOVERY_BLOCKED с кодом и полным инвентарём артефактов в
#     диагностике»);
#   * документ 2 §7 (гейты N0–N4), §8 (N-01…N-17), §9 (запреты);
#   * план §3.3 прим. 1 (ISSUE A), §7.3 (ISSUE B), §14.3 (ISSUE C:
#     INITIALIZE_NEW — явная команда владельца ВНЕ движка), §16.4
#     (read-only инвариант), §6.1 (фиксированный порядок гейтов
#     N2 → N3 → N4).
#
# Границы: НИКАКИХ записей/удалений/переименований (read-only
# абсолютный инвариант — ТЗ §15); никакого init_storage; никакого
# RECOVERY_COMPLETE; никаких новых состояний/enum-значений/H76-кодов;
# никаких auto-retry/auto-repair; детерминизм (системное время не
# используется — B-2). PersistenceErrorBundle — ВНУТРЕННЯЯ обёртка
# прогона (не покидает run_recovery; закрытая модель ошибок не
# расширяется).

import os
from typing import Tuple

from durable_persistence.storage.format_manifest import (
    SUPPORTED_STORAGE_SCHEMA_VERSION,
)
from durable_persistence.storage.initialize import INITIALIZE_NEW
from durable_persistence.storage.errors import (
    StorageRootNotFoundError,
)
from durable_persistence.flush.boundaries import (
    parse_ack_name,
    parse_metadata_name,
)
from durable_persistence.flush.errors import (
    AckStateUnprovableError,
    ChainCorruptionError,
    PersistenceFormatError,
    StorageUnavailableError,
)
from durable_persistence.recovery.errors import PathRedirectionError
from durable_persistence.recovery.errors import PersistenceError
from durable_persistence.recovery.ack_chain import verify_ack_chain
from durable_persistence.recovery.discovery import (
    discover_for_recovery,
    ensure_no_redirection_for_recovery,
)
from durable_persistence.recovery.metadata_bind import (
    verify_candidate_bind,
    verify_metadata_bind,
)
from durable_persistence.recovery.report import (
    HONEST_STATEMENTS,
    build_blocked_report,
    build_boundary_report,
    error_entry_for,
)
from durable_persistence.recovery.results import (
    GateCounters,
    PartialAckCandidateInfo,
    RECOVER_EXISTING,
    STATES_EXECUTED_R5,
    STATES_PENDING_R5,
    RecoveryReport,
    StorageInventory,
)
from durable_persistence.recovery.segment_inventory import (
    verify_segment_inventory,
)
from durable_persistence.recovery.tail_classification import (
    build_classification,
)

__all__ = ["run_recovery"]

_METADATA_DIR = "metadata"
_JOURNAL_DIR_BY_KEY = {"pj": "position_journal",
                       "ej": "execution_journal",
                       "aj": "audit_journal"}


class PersistenceErrorBundle(Exception):
    """ВНУТРЕННЯЯ обёртка прогона: запись об отказе закрытой модели +
    заранее вычисленная классификация случая. НЕ публичное исключение
    (не покидает run_recovery); никаких новых классов закрытой модели."""

    def __init__(self, entry, case_ids, case_notes):
        super().__init__(entry.message)
        self.entry = entry
        self.case_ids = tuple(case_ids)
        self.case_notes = dict(case_notes)


def _read_root_entries(root_path):
    """Read-only перечень записей корня; отказ IO → домен недоступен
    (H76-B-37N-семантика, документ 2 §8 N-17: «недоступен (IO)»).
    CORRECTION R5-B §5.4 + CORRECTION R5-C Fix B: no-follow guard пути
    (публичный R3 helper + POSIX-компоненты) ДО перечисления —
    переадресованный корень/родитель (symlink/junction/reparse point)
    НЕ листится; PathRedirectionError R3 пробрасывается КАК ЕСТЬ
    (классификация R3 сохраняется; mapping H76-B-37N — engine)."""
    ensure_no_redirection_for_recovery(root_path)
    try:
        return sorted(os.listdir(root_path))
    except OSError as exc:
        raise StorageUnavailableError(
            "storage root listing failed; the storage domain is "
            f"unavailable (H76-B-37N): {exc}") from exc


def _initialization_diagnostics_report(root_path, intent, entries,
                                       redirection_note=None):
    """Владельческая диагностика для intent INITIALIZE_NEW (план
    §14.3, ISSUE C): движок НИКОГДА не вызывает init_storage и не
    создаёт артефакты; пусто → «инициализация — явная команда
    init_storage»; не пусто → «инициализация запрещена при
    существующих артефактах» (C-9). Хранилище байт-идентично.
    CORRECTION R5-C (Fix A п.6): переадресованный корень НЕ
    превращается в сообщение об успешно пустом каталоге — entries
    принудительно None, состояние честно помечается, причина
    переадресации сохраняется в diagnostics (redirection_note);
    при redirection_note=None поведение/формат БЕЗ ИЗМЕНЕНИЙ
    (R5-A/R5-B регрессии не затронуты). Новых исключений/кодов нет."""
    if redirection_note is not None:
        state_note = ("корень переадресован — содержимое НЕ "
                      "перечислялось")
        diagnostics = (
            "INITIALIZE_NEW — ЯВНАЯ команда владельца вне "
            "recovery-движка: init_storage(directory, "
            "mode=INITIALIZE_NEW) (R3; документ 4 §1; C-9). "
            f"Корень {root_path!r} переадресован "
            "(symlink/junction/reparse point): перечисление "
            "содержимого НЕ выполнялось; отчёт НЕ утверждает, что "
            "корень пуст; исходная классификация R3 сохранена.",
            redirection_note,
        )
    elif entries is None:
        state_note = "корень не существует (или нечитаем)"
        diagnostics = (
            "INITIALIZE_NEW — ЯВНАЯ команда владельца вне "
            "recovery-движка: init_storage(directory, "
            "mode=INITIALIZE_NEW) (R3; документ 4 §1; C-9). "
            f"Корень {root_path!r} не существует; recovery-движок не "
            "создаёт каталоги и паспорт.",
        )
    elif not entries:
        state_note = "корень пуст"
        diagnostics = (
            "INITIALIZE_NEW — ЯВНАЯ команда владельца вне "
            "recovery-движка: init_storage(directory, "
            "mode=INITIALIZE_NEW) (R3; документ 4 §1; C-9). "
            f"Корень {root_path!r} пуст; recovery-движок не "
            "инициализирует хранилище.",
        )
    else:
        state_note = "корень содержит артефакты"
        diagnostics = (
            "INITIALIZE_NEW отклонено (bootstrap-ветка, C-9): корень "
            f"{root_path!r} содержит артефакты {entries}; "
            "инициализация при существующих артефактах запрещена; "
            "recovery-движок их не изменяет.",
        )
    return RecoveryReport(
        intent=intent,
        root_path=root_path,
        outcome=None,
        boundary_validated=False,
        confirmed_generation=None,
        next_generation=None,
        per_journal_boundaries={},
        counters=GateCounters(acks_checked=0, metadata_checked=0,
                              segments_checked=0),
        states_executed=("STARTUP",),
        states_pending=STATES_PENDING_R5,
        classification=build_classification(()),
        inventory=StorageInventory(
            root_entries=tuple(entries) if entries is not None else (),
            journals_entries=(),
            segment_names={key: () for key in ("pj", "ej", "aj")},
            metadata_names=(),
            ack_names=(),
            snapshot_names=(),
            incident_names=(),
        ),
        warnings=(
            "Протокол восстановления НЕ входил (intent INITIALIZE_NEW; "
            f"состояние корня: {state_note}).",
        ),
        errors=(),
        owner_diagnostics=diagnostics,
        partial_ack_candidate=None,
        honest_statements=HONEST_STATEMENTS,
        full_protocol_outcome=None,
    )


def run_recovery(root_path, intent, *, api=None):
    """Исполнить read-only recovery-протокол R5 (гейты N0–N4).

    Аргументы (проверяются ДО любого обращения к хранилищу — ТЗ §14
    п.1; нарушение предусловия вызова → стандартный ValueError, план
    §15 последняя строка):
      * root_path — явный путь корня хранилища (неявный выбор
        запрещён — R3);
      * intent — РОВНО одно из закрытых значений: RECOVER_EXISTING |
        INITIALIZE_NEW (документ 5 §3 Шаг 0; авто-выбор запрещён — C-9).

    Возвращает RecoveryReport (frozen dataclass; детерминированный):
      * RECOVER_EXISTING: валидированная COMPLETE-граница
        (boundary_validated=True; outcome=None — терминальный исход
        полного протокола в R5 НЕ эмитируется, ISSUE A) либо
        RECOVERY_BLOCKED (outcome=RecoveryOutcome.RECOVERY_BLOCKED);
      * INITIALIZE_NEW: владельческая диагностика БЕЗ входа в протокол
        и БЕЗ каких-либо мутаций (план §14.3).

    Любой отказ гейта → RECOVERY_BLOCKED с кодом закрытой модели и
    полным инвентарём артефактов (документ 5 §3); никаких частичных
    успехов; хранилище остаётся байт-идентичным (ТЗ §15); прерванный
    recovery запускается заново с STARTUP (RECOVERY_STATE_MACHINE §5).
    """
    if not isinstance(root_path, str) or not root_path:
        raise ValueError(
            "root_path must be a non-empty string (explicit storage "
            f"root); got {root_path!r}")
    if intent not in (RECOVER_EXISTING, INITIALIZE_NEW):
        raise ValueError(
            "intent must be exactly one of the closed owner intents "
            f"({RECOVER_EXISTING!r} | {INITIALIZE_NEW!r}); "
            f"auto-selection is forbidden (C-9); got {intent!r}")

    if intent == INITIALIZE_NEW:
        entries = None
        redirection_note = None
        # CORRECTION R5-C (Fix A, ТЗ §3 п.1-4): no-follow проверка
        # пути ПЕРЕД os.path.isdir — при переадресации ни isdir, ни
        # listdir/scandir, ни открытие содержимого НЕ выполняются;
        # при успешной проверке только затем существование/тип
        # каталога, и только после этого перечисление корня (п.5:
        # формат диагностики сохранён; п.6: переадресованный путь НЕ
        # превращается в «успешно пустой каталог»; п.7: новых
        # исключений/кодов/RecoveryOutcome нет — PathRedirectionError
        # R3 классифицируется в diagnostics честной пометкой).
        try:
            ensure_no_redirection_for_recovery(root_path)
        except PathRedirectionError as exc:
            entries = None
            redirection_note = (
                "причина: компонент пути корня является "
                "symlink/junction/mount point/reparse point "
                "(no-follow guard R5-C/R3-B); путь не следован: "
                f"{exc}")
        else:
            if os.path.isdir(root_path):
                try:
                    entries = sorted(os.listdir(root_path))
                except OSError:
                    entries = None
        return _initialization_diagnostics_report(
            root_path, intent, entries,
            redirection_note=redirection_note)

    return _recover_existing(root_path, api=api)


# --- внутренний каркас прогона ------------------------------------------------


class _RunState:
    """Изменяемое состояние одного прогона (стадия, гейт, накопленные
    факты для классификации). НЕ часть публичной поверхности."""

    def __init__(self, root_path):
        self.root_path = root_path
        self.stage = "STARTUP"
        self.gate = None
        self.discovery = None
        # CORRECTION R5-A §4: частично собранный инвентарь discovery,
        # прикреплённый к исключению при отказе N0 (полный инвентарь
        # в BLOCKED-диагностике).
        self.partial_inventory = None
        self.confirmed_generation = None
        self.candidate = None
        self.tail_segment_names = ()
        self.tail_metadata_names = ()
        self.tail_ack_names = ()
        self.counters = GateCounters(acks_checked=0, metadata_checked=0,
                                     segments_checked=0)
        self.warnings = []


def _recover_existing(root_path, *, api):
    state = _RunState(root_path)
    try:
        return _run_protocol(root_path, state, api=api)
    except PersistenceErrorBundle as bundle:
        return _blocked_report(state, bundle.entry, bundle.case_ids,
                               bundle.case_notes)
    except PersistenceError as exc:
        case_ids = getattr(exc, "recovery_case_ids", None)
        case_notes = getattr(exc, "recovery_case_notes", None) or {}
        progress = getattr(exc, "recovery_progress", None)
        if progress is not None:
            state.counters = progress
        # CORRECTION R5-A §4: частично собранный инвентарь discovery
        # (при отказе N0 до возврата DiscoveryReport) попадает в
        # BLOCKED-отчёт; исходная причина отказа и её H76-код
        # сохраняются.
        partial = getattr(exc, "recovery_partial_inventory", None)
        if partial is not None:
            state.partial_inventory = partial
        if not case_ids:
            case_ids = _default_case_ids(state, exc)
        return _blocked_report(state, error_entry_for(state.stage, exc),
                               case_ids, case_notes)


def _default_case_ids(state, exc):
    """Классификация по умолчанию для отказов без явной маркировки:
    домен/пустое хранилище → N-17; отказ каскада кандидата N-07(в) →
    N-07; остальные гейт-отказы вне закрытых crash-окон → пустой набор
    (честно: случай не из таблицы документ 2 §8)."""
    entry = error_entry_for(state.stage, exc)
    if entry.h76_code in ("H76-B-37N", "H76-B-34N"):
        return ("N-17",)
    if isinstance(exc, ChainCorruptionError) and \
            state.candidate is not None and state.gate in ("N3", "N4"):
        return ("N-07",)
    return ()


def _blocked_report(state, entry, case_ids, case_notes):
    """BLOCKED-отчёт: ПОЛНЫЙ инвентарь артефактов (документ 5 §3;
    CORRECTION R5-A §4): discovery, если достигнут; иначе частично
    собранный discovery-инвентарь, прикреплённый к исключению; иначе
    минимальный read-only перечень корня. Исходная причина отказа и её
    H76-код сохраняются; недоступные/неинвентаризируемые поддеревья
    помечены честно (uninventoried_paths), НЕ подменяются пустыми
    списками."""
    partial_warnings: Tuple[str, ...] = ()
    if state.discovery is not None:
        inventory = state.discovery.inventory
    elif state.partial_inventory is not None:
        inventory, partial_warnings = state.partial_inventory
    else:
        try:
            # CORRECTION R5-B §5.4 + R5-C Fix B: no-follow guard пути
            # ДО перечисления; переадресованный корень/родитель не
            # листится — честная пометка «неинвентаризируем», не
            # пустой список.
            ensure_no_redirection_for_recovery(state.root_path)
            entries = sorted(os.listdir(state.root_path))
        except (OSError, PersistenceError):
            entries = ()
            uninventoried = (".",)
        else:
            uninventoried = ()
        inventory = StorageInventory(
            root_entries=tuple(entries),
            journals_entries=(),
            segment_names={key: () for key in ("pj", "ej", "aj")},
            metadata_names=(),
            ack_names=(),
            snapshot_names=(),
            incident_names=(),
            uninventoried_paths=uninventoried,
        )
    candidate_info = None
    if state.candidate is not None:
        candidate_info = PartialAckCandidateInfo(
            generation=state.candidate.generation,
            cascade_passed=False,
            notes=(),
        )
    return build_blocked_report(
        intent=RECOVER_EXISTING,
        root_path=state.root_path,
        inventory=inventory,
        counters=state.counters,
        classification=build_classification(
            tuple(case_ids or ()), notes_by_case=case_notes or {}),
        warnings=tuple(state.warnings) + tuple(partial_warnings),
        error_entry=entry,
        owner_diagnostics=(),
        partial_ack_candidate=candidate_info,
        states_executed=_states_up_to(state.stage),
        confirmed_generation=state.confirmed_generation,
    )


def _states_up_to(stage):
    if stage not in STATES_EXECUTED_R5:
        raise ValueError(f"internal: unknown stage {stage!r}")
    return STATES_EXECUTED_R5[:STATES_EXECUTED_R5.index(stage) + 1]


# --- фиксированная последовательность гейтов (план §6.1) ----------------------


def _run_protocol(root_path, state, *, api):
    # --- STORAGE_DISCOVERY (гейты N0/N1; документ 5 §3 Шаги 0–2) ------
    state.stage = "STORAGE_DISCOVERY"
    # CORRECTION R5-C (главный принцип ТЗ §10): никакой операции,
    # СЛЕДУЮЩЕЙ по переадресованному пути, до проверки его компонентов
    # — no-follow guard (публичный R3 helper + POSIX-компоненты)
    # выполняется ДО os.path.isdir, который следует ссылкам.
    # Отсутствующие компоненты guard пропускает нормативно
    # (StorageRootNotFoundError ниже не изменён).
    ensure_no_redirection_for_recovery(root_path)
    if not os.path.isdir(root_path):
        raise PersistenceErrorBundle(
            _domain_missing_entry(state.stage, root_path),
            ("N-17",),
            {},
        )
    entries = _read_root_entries(root_path)
    if not entries:
        raise PersistenceErrorBundle(
            _empty_storage_entry(state.stage, root_path),
            ("N-17",),
            {"N-17": "пустой корень при RECOVER_EXISTING"},
        )
    discovery = discover_for_recovery(root_path, api=api)
    state.discovery = discovery
    state.warnings.extend(discovery.warnings)

    # --- FORMAT_VALIDATION (документ 5 §3 Шаг 2) ------------------------
    # Паспорт/профиль/версии строго валидированы discover_storage (R3:
    # точный набор ключей, точные нормативные значения, штамп H2,
    # версия ДО содержательных проверок); профиль Mode N v1 выражен
    # закрытой схемой паспорта (без отдельного поля "profile") и
    # подтверждён в discover_for_recovery (flush_order/journal_ids).
    state.stage = "FORMAT_VALIDATION"
    if discovery.profile != "MODE_N_V1" or \
            discovery.storage_schema_version != \
            SUPPORTED_STORAGE_SCHEMA_VERSION:
        raise PersistenceFormatError(
            f"storage profile/version is not the supported Mode N v1 "
            f"(H76-B-01N): profile={discovery.profile!r}, "
            f"schema_version={discovery.storage_schema_version!r}")

    # --- INTEGRITY_VALIDATION (N2 → N3 → N4; план §6.1) ------------------
    state.stage = "INTEGRITY_VALIDATION"

    # N2: полная непрерывность ACK-цепочки 1..K + кандидат N-07(в).
    state.gate = "N2"
    ack_indices = []
    for name in discovery.inventory.ack_names:
        parsed = parse_ack_name(name)
        if parsed is not None:
            ack_indices.append(parsed)
    chain = verify_ack_chain(root_path, sorted(ack_indices))
    state.counters = GateCounters(
        acks_checked=len(chain.documents) + (
            1 if chain.candidate is not None else 0),
        metadata_checked=0,
        segments_checked=0,
    )
    state.confirmed_generation = chain.confirmed_generation
    state.candidate = chain.candidate
    state.tail_ack_names = chain.tail_ack_names

    # N3: metadata-bind для каждого ack(G) подтверждённой цепочки.
    state.gate = "N3"
    metadata_documents = verify_metadata_bind(root_path, chain.documents)
    candidate_metadata = None
    if chain.candidate is not None:
        candidate_metadata = verify_candidate_bind(
            root_path, chain.candidate.document,
            previous_metadata=metadata_documents[-1]
            if metadata_documents else None,
            previous_ack_document=chain.documents[-1]
            if chain.documents else None)
    state.counters = GateCounters(
        acks_checked=state.counters.acks_checked,
        metadata_checked=len(metadata_documents) + (
            1 if candidate_metadata is not None else 0),
        segments_checked=0,
    )

    # N4: сегменты перечней 1..K + ДИАГНОСТИЧЕСКАЯ проверка кандидата
    # N-07(в) (план §7.3) + границы + инвентарь хвоста.
    # boundary_generation — ДИАГНОСТИЧЕСКАЯ граница верификации: для
    # чистой цепочки совпадает с подтверждённой K; при кандидате —
    # поколение кандидата G (его N2–N4-проверка диагностическая и НЕ
    # расширяет подтверждённую границу — CORRECTION R5-A, §3).
    state.gate = "N4"
    ack_documents_for_n4 = chain.documents
    metadata_documents_for_n4 = metadata_documents
    if chain.candidate is not None:
        ack_documents_for_n4 = chain.documents + \
            (chain.candidate.document,)
        metadata_documents_for_n4 = metadata_documents + \
            (candidate_metadata,)
    boundary_generation = chain.confirmed_generation
    if chain.candidate is not None:
        boundary_generation = chain.candidate.generation
    segment_result = verify_segment_inventory(
        root_path,
        ack_documents_for_n4,
        metadata_documents_for_n4,
        boundary_generation=boundary_generation,
    )
    state.counters = GateCounters(
        acks_checked=state.counters.acks_checked,
        metadata_checked=state.counters.metadata_checked,
        segments_checked=segment_result.segments_checked,
    )
    state.tail_segment_names = segment_result.tail_segment_names
    state.tail_metadata_names = _tail_metadata_names(
        discovery.inventory.metadata_names, boundary_generation)

    # 3e/§7 N4: артефакты за границей верификации → неподтверждённый
    # хвост (H76-B-31N; Mode N строгий; авто-отбрасывание запрещено).
    tail_names = tuple(sorted(
        tuple(state.tail_segment_names)
        + tuple(f"{_METADATA_DIR}/{name}"
                for name in state.tail_metadata_names)
        + tuple(f"acks/{name}" for name in state.tail_ack_names)))
    if tail_names:
        case_ids, case_notes = _tail_case_ids(
            root_path, state, boundary_generation)
        state.warnings.append(
            "Неподтверждённые артефакты хвоста НЕ читаются как история, "
            "НЕ верифицируются и НЕ удаляются (план §5 правило 3; "
            "документ 2 §9 п.3).")
        raise PersistenceErrorBundle(
            _entry_of(
                stage=state.stage,
                exc=AckStateUnprovableError(
                    "unconfirmed tail beyond the verified boundary "
                    f"{boundary_generation}: artifacts "
                    f"{list(tail_names)} (H76-B-31N; document 2 §7 N4/"
                    "§8; automatic fallback is prohibited; owner "
                    "runbooks — document 5 §7)"),
            ),
            case_ids,
            case_notes,
        )

    # --- валидированная COMPLETE-граница (план §3.3 прим. 1) ------------
    # CORRECTION R5-A §3: подтверждённая граница — K
    # (chain.confirmed_generation). Кандидат N-07(в), прошедший
    # N2–N4, НЕ включается в подтверждённую границу: его результат
    # сохраняется отдельно в partial_ack_candidate (диагностическая
    # проверка; полный каскад N2–N6 не выполнен; полное принятие —
    # за пределами R5).
    confirmed_generation = chain.confirmed_generation
    if chain.candidate is not None:
        next_generation = chain.candidate.generation
    else:
        next_generation = chain.confirmed_generation + 1
    if chain.documents:
        confirmed_ack = chain.documents[-1]
        per_journal_boundaries = {}
        for key in ("pj", "ej", "aj"):
            entry = confirmed_ack["confirmed_boundary"][key]
            per_journal_boundaries[key] = (
                entry["last_record_index"],
                entry["last_segment_name"],
                entry["last_segment_digest"],
            )
    else:
        # K=0: подтверждённых ack нет — утверждённая нулевая граница
        # Q2 для всех трёх журналов (план §14.3: повторный recovery
        # после явной инициализации → валидированная COMPLETE-граница
        # вакуумно).
        per_journal_boundaries = {}
        for key in ("pj", "ej", "aj"):
            per_journal_boundaries[key] = (-1, None, None)
    if chain.candidate is not None:
        case_ids = ("N-07",)
        case_notes = {
            "N-07": (
                "подслучай (в): кандидат частичного ACK поколения "
                f"{chain.candidate.generation:06d} прошёл "
                "N2–N4-часть каскада ДИАГНОСТИЧЕСКИ; подтверждённая "
                f"граница остаётся K={confirmed_generation}; кандидат "
                "НЕ принят как подтверждённое поколение (полный каскад "
                "N2–N6 не выполнен); терминальное принятие — полный "
                "протокол (R6/R7); продолжение записи — решение "
                "владельца (план §19.7)"),
        }
        candidate_info = PartialAckCandidateInfo(
            generation=chain.candidate.generation,
            cascade_passed=True,
            notes=(),
        )
    else:
        case_ids = ("N-01", "N-08", "N-16")
        case_notes = {
            "N-01": f"чистая граница K={confirmed_generation}",
            "N-08": f"чистая граница K={confirmed_generation}",
            "N-16": f"чистая граница K={confirmed_generation}; окна "
                    "N-01/N-08/N-16 локально неразличимы (L-9); "
                    "координированная утрата поколения "
                    f"{confirmed_generation + 1} локально неотличима "
                    "(OD-NEW-2 ACCEPT OPTION α)",
        }
        candidate_info = None
    return build_boundary_report(
        intent=RECOVER_EXISTING,
        root_path=root_path,
        inventory=discovery.inventory,
        counters=state.counters,
        confirmed_generation=confirmed_generation,
        next_generation=next_generation,
        per_journal_boundaries=per_journal_boundaries,
        classification=build_classification(
            case_ids, notes_by_case=case_notes),
        warnings=state.warnings,
        partial_ack_candidate=candidate_info,
    )


def _tail_metadata_names(metadata_names, boundary_generation):
    """Имена metadata за границей (generation > boundary; документ 2
    §7 N4: артефакты после ack K → хвост)."""
    names = []
    for name in metadata_names:
        parsed = parse_metadata_name(name)
        if parsed is not None and parsed > boundary_generation:
            names.append(name)
    return tuple(sorted(names))


def _tail_case_ids(root_path, state, boundary_generation):
    """Классификация хвоста по НАБЛЮДАЕМЫМ артефактам (документ 2 §8;
    локально неразличимые окна помечаются вместе — исход одинаков:
    H76-B-31N → RECOVERY_BLOCKED)."""
    from durable_persistence.flush.serialization import (
        parse_canonical_bytes,
    )

    case_ids = []
    case_notes = {}
    journals_with_tail_segments = []
    for name in state.tail_segment_names:
        parts = name.split("/")
        if len(parts) == 3:
            for key, dirname in _JOURNAL_DIR_BY_KEY.items():
                if parts[1] == dirname and key not in \
                        journals_with_tail_segments:
                    journals_with_tail_segments.append(key)
    # порядок — РАТИФИЦИРОВАННЫЙ протокол PJ → EJ → AJ (документ 2 §6,
    # B-1), НЕ алфавитный
    protocol_order = {"pj": 0, "ej": 1, "aj": 2}
    journals_with_tail_segments.sort(key=lambda k: protocol_order[k])
    if journals_with_tail_segments == ["pj"]:
        case_ids.append("N-02")
    elif journals_with_tail_segments == ["pj", "ej"]:
        case_ids.append("N-03")
    elif journals_with_tail_segments == ["pj", "ej", "aj"]:
        case_ids.append("N-04")
    if journals_with_tail_segments:
        case_ids.append("N-15")

    if state.tail_metadata_names:
        metadata_partial = False
        for name in state.tail_metadata_names:
            path = os.path.join(state.root_path, _METADATA_DIR, name)
            try:
                with open(path, "rb") as handle:
                    raw = handle.read()
                parse_canonical_bytes(raw)
            except (OSError, ValueError):
                metadata_partial = True
                break
        if metadata_partial:
            case_ids.append("N-05")
        else:
            case_ids.extend(("N-06", "N-09", "N-07"))
            case_notes["N-07"] = (
                "подслучай (а): ack отсутствует при полном metadata "
                "поколения за границей (окна N-06/N-09/N-07(а) "
                "локально неразличимы — исход одинаков: H76-B-31N)")
    return tuple(case_ids), case_notes


# --- записи об отказах без использования несуществующих классов ---------------


def _entry_of(*, stage, exc):
    """ErrorEntry из СУЩЕСТВУЮЩЕГО исключения закрытой модели."""
    return error_entry_for(stage, exc)


def _domain_missing_entry(stage, root_path):
    """Домен недоступен: корень отсутствует (StorageRootNotFoundError —
    существующий класс R3; H76-B-37N; N-17)."""
    return error_entry_for(stage, StorageRootNotFoundError(
        f"storage root does not exist: {root_path!r} (H76-B-37N; "
        "N-17: the storage domain is unavailable)"))


def _empty_storage_entry(stage, root_path):
    """Пустое хранилище при RECOVER_EXISTING (H76-B-34N; документ 2
    §7 N1). Класс StorageInitRefusedError закрытой модели (документ 4
    §6) не существует в коде — R5 НЕ создаёт новых исключений; запись
    честно ссылается на семантику закрытой позиции."""
    from durable_persistence.recovery.results import ErrorEntry
    return ErrorEntry(
        stage=stage,
        error_type="StorageInitRefusedError-семантика (документ 4 §6; "
                   "класс отсутствует в поставленных пакетах — R5 не "
                   "создаёт новых исключений)",
        h76_code="H76-B-34N",
        message=(
            "empty storage root with RECOVER_EXISTING: the storage "
            f"history is unknown: {root_path!r} (H76-B-34N; "
            "документ 2 §7 N1; N-17: пуст при RECOVER_EXISTING)"),
    )
