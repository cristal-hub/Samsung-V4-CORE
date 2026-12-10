# durable_persistence/recovery/results.py
# SAMSUNG V4 CORE — H7.6 — R5 — ТИПИЗИРОВАННЫЕ РЕЗУЛЬТАТЫ RECOVERY
# (ЗАКРЫТЫЕ ТИПЫ ПОЛНОГО ПРОТОКОЛА; frozen dataclass — НЕ исключения)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Нормативные источники:
#   * H7_6_API_AND_DATA_CONTRACTS.md §3/§7 (документ 4) — закрытый тип
#     RecoveryOutcome (RECOVERY_COMPLETE / RECOVERY_BLOCKED);
#     flush_after_recovery допустим ТОЛЬКО после
#     RecoveryOutcome.RECOVERY_COMPLETE; после BLOCKED flush запрещён;
#   * RECOVERY_STATE_MACHINE §1/§2 (Stage 0, Correction E) — закрытая
#     модель РОВНО 10 состояний (сохранена решением B-3);
#   * H7_6_FAILURE_AND_RECOVERY_SPEC.md §2 (документ 5) — Mode
#     N-заполнение состояний: STARTUP → STORAGE_DISCOVERY (N0/N1) →
#     FORMAT_VALIDATION → INTEGRITY_VALIDATION (N2/N3/N4) → R6/R7;
#   * документ 5 §10.2 — обязательные честные формулировки отчётов;
#   * план R5 §3.3 прим. 1 (ISSUE A), §7.3 (ISSUE B), §16.3 — R5
#     эмитирует из закрытого RecoveryOutcome ТОЛЬКО RECOVERY_BLOCKED;
#     RECOVERY_COMPLETE НЕ эмитируется (терминальный исход полного
#     протокола — после R6/R7); успешный результат R5 — валидированная
#     COMPLETE-граница (typed report, НЕ значение enum).
#
# Границы: никаких новых публичных enum-значений и состояний (значения
# RecoveryOutcome и перечни состояний — дословно нормативные); никаких
# time-полей (B-2); никакой телеметрии; отчёты детерминированы
# (сортированные кортежи; повторный запуск даёт идентичный отчёт).

from dataclasses import dataclass
from enum import Enum
from typing import Mapping, Optional, Tuple

__all__ = [
    "RecoveryOutcome",
    "RECOVERY_STATES",
    "STATES_EXECUTED_R5",
    "STATES_PENDING_R5",
    "RECOVER_EXISTING",
    "StorageInventory",
    "GateCounters",
    "ErrorEntry",
    "TailCaseEntry",
    "PartialAckCandidateInfo",
    "DiscoveryReport",
    "RecoveryReport",
]


class RecoveryOutcome(str, Enum):
    """ЗАКРЫТЫЙ тип исхода полного протокола восстановления
    (документ 4 §3/§7; план §16.3).

    Значения — РОВНО нормативный набор:
      * RECOVERY_COMPLETE — терминальный исход ПОЛНОГО протокола
        (после N5/N6, R6/R7); flush_after_recovery допустим только
        после него;
      * RECOVERY_BLOCKED — неоднозначность/отказ; flush запрещён.

    R5-поставка (N0–N4) эмитирует из этого типа ТОЛЬКО
    RECOVERY_BLOCKED (план §16.3; ISSUE A): RECOVERY_COMPLETE в R5 НЕ
    эмитируется ни в каком поле ни одного отчёта — терминальный исход
    полного протокола наступает только после поставки R6/R7
    (RECOVERY_PROTOCOL §11). Никаких дополнительных значений не
    вводится (B-3: никаких вымышленных состояний).
    """

    RECOVERY_COMPLETE = "RECOVERY_COMPLETE"
    RECOVERY_BLOCKED = "RECOVERY_BLOCKED"


# Закрытая модель РОВНО 10 состояний (RECOVERY_STATE_MACHINE §1;
# решение B-3; документ 5 §2). Имена — дословно нормативные.
RECOVERY_STATES = (
    "STARTUP",
    "STORAGE_DISCOVERY",
    "FORMAT_VALIDATION",
    "INTEGRITY_VALIDATION",
    "JOURNAL_RECONSTRUCTION",
    "POSITION_RECONSTRUCTION",
    "AUDIT_RECONSTRUCTION",
    "CROSS_LAYER_VERIFICATION",
    "RECOVERY_COMPLETE",
    "RECOVERY_BLOCKED",
)

# Состояния, исполняемые R5-поставкой (документ 5 §2 Mode
# N-заполнение): гейты N0/N1 — STORAGE_DISCOVERY; паспорт/профиль —
# FORMAT_VALIDATION; гейты N2/N3/N4 — INTEGRITY_VALIDATION.
STATES_EXECUTED_R5 = (
    "STARTUP",
    "STORAGE_DISCOVERY",
    "FORMAT_VALIDATION",
    "INTEGRITY_VALIDATION",
)

# Состояния полного протокола, НЕ исполняемые R5-поставкой (R6/R7):
# N5 — JOURNAL_RECONSTRUCTION; позиции/аудит — R6; N6 и терминальное
# RECOVERY_COMPLETE — R7/полный протокол.
STATES_PENDING_R5 = (
    "JOURNAL_RECONSTRUCTION",
    "POSITION_RECONSTRUCTION",
    "AUDIT_RECONSTRUCTION",
    "CROSS_LAYER_VERIFICATION",
    "RECOVERY_COMPLETE",
)

# Закрытый перечень intent владельца (документ 5 §3 Шаг 0: intent
# ТРЕБУЕТСЯ, авто-выбор запрещён — C-9). INITIALIZE_NEW реэкспортируется
# из R3 (константа init_storage); RECOVER_EXISTING — нормативное
# значение того же перечня.
RECOVER_EXISTING = "RECOVER_EXISTING"


@dataclass(frozen=True)
class StorageInventory:
    """Полный read-only инвентарь артефактов хранилища (гейт N0;
    документ 2 §1.2 — закрытый перечень шаблонов; CORRECTION R5-A §4).

    Все поля — сортированные кортежи имён (детерминизм); сегменты —
    по ключам pj/ej/aj (относительные имена внутри каталога журнала).
    Никаких путей вне корня хранилища и никаких time-полей.

    uninventoried_paths — ЧЕСТНАЯ фиксация поддеревьев, которые НЕ
    удалось инвентаризировать (отсутствие/недоступность каталога —
    OSError либо обязательный каталог раскладки отсутствует): путь
    здесь НЕ подменяется пустым «успешно инвентаризированным» списком
    (CORRECTION R5-A §4 п.11). В успешном инвентаре — РОВНО пустой
    кортеж; отсутствие необязательной владельческой области incidents/
    (ленивое создание, документ 4 §2) нормативно и не помечается.
    """

    root_entries: Tuple[str, ...]
    journals_entries: Tuple[str, ...]
    segment_names: Mapping[str, Tuple[str, ...]]
    metadata_names: Tuple[str, ...]
    ack_names: Tuple[str, ...]
    snapshot_names: Tuple[str, ...]
    incident_names: Tuple[str, ...]
    uninventoried_paths: Tuple[str, ...] = ()


@dataclass(frozen=True)
class GateCounters:
    """Счётчики проверенных артефактов гейтов N2/N3/N4."""

    acks_checked: int
    metadata_checked: int
    segments_checked: int


@dataclass(frozen=True)
class ErrorEntry:
    """Типизированная запись об отказе (BLOCKED-диагностика).

    error_type — имя СУЩЕСТВУЮЩЕГО класса закрытой модели (документ 4
    §6) либо честная ссылка на семантику закрытой позиции, класса
    которой нет в коде (R5 не создаёт новых исключений);
    h76_code — существующий код словаря Mode N (None, если для случая
    нормативный код не определён); stage — имя состояния машины, в
    котором отказ обнаружен; message — точное описание.
    """

    stage: str
    error_type: str
    h76_code: Optional[str]
    message: str


@dataclass(frozen=True)
class TailCaseEntry:
    """Элемент закрытой классификации N-01…N-17 (документ 2 §8).

    case_id — нормативный номер случая ("N-01"…"N-17"); applicable —
    наблюдаемое состояние соответствует случаю (локально
    неразличимые окна помечаются РОВНО как нормативная таблица —
    например, чистая граница N-01/N-08/N-16); h76_code — код исхода
    случая (None у окон с успешным исходом); outcome — нормативный
    исход полного протокола и R5-результат; explanation — нормативное
    содержание случая.
    """

    case_id: str
    applicable: bool
    h76_code: Optional[str]
    outcome: str
    explanation: str


@dataclass(frozen=True)
class PartialAckCandidateInfo:
    """Нормативный кандидат частичного ACK N-07(в) (план §7.3;
    CORRECTION R5-A §3).

    generation — поколение кандидата G (подтверждённая цепочка
    заканчивается на G−1); cascade_passed — результат
    ДИАГНОСТИЧЕСКОЙ N2–N4-проверки кандидата в R5-поставке: True
    означает «bind metadata и сегменты/границы поколения G
    верифицированы», но НЕ означает принятия кандидата как
    подтверждённого поколения — полный каскад N2–N6 не выполнен,
    терминальное принятие — полный протокол (R6/R7); подтверждённая
    граница остаётся K = G−1; продолжение записи после принятия
    частичного ACK — отдельное решение владельца (план §19.7).
    """

    generation: int
    cascade_passed: bool
    notes: Tuple[str, ...] = ()


@dataclass(frozen=True)
class DiscoveryReport:
    """Результат read-only discovery (гейты N0/N1; план §16.3).

    head_ack_index — голова ACK-цепочки ПО ИМЕНАМ (OD-NEW-1); 0 —
    acks/ пуст. Полная непрерывность 1..K и различение нормативного
    кандидата частичного ACK — гейт N2 (ack_chain.py).
    """

    root_path: str
    storage_schema_version: int
    profile: str
    inventory: StorageInventory
    head_ack_index: int
    warnings: Tuple[str, ...] = ()


@dataclass(frozen=True)
class RecoveryReport:
    """Детерминированный отчёт R5-поставки (план §16.3/§16.5 п.8(iv);
    ТЗ §14; CORRECTION R5-A §3).

    * outcome — значение закрытого RecoveryOutcome; R5 устанавливает
      РОВНО одно значение: RECOVERY_BLOCKED (при отказе). Для
      валидированной COMPLETE-границы outcome = None: терминальный
      исход полного протокола (RecoveryOutcome.RECOVERY_COMPLETE) в R5
      НЕ эмитируется (ISSUE A; §3.3 прим. 1).
    * boundary_validated — подтверждённая граница K валидирована
      (гейты N2–N4 на подтверждённой цепочке 1..K зелёные; хвост
      отсутствует либо кандидат N-07(в) прошёл N2–N4-часть каскада
      ДИАГНОСТИЧЕСКИ). НЕ означает принятия кандидата N-07(в):
      подтверждённая граница и кандидат различены явно.
    * confirmed_generation — последнее ПОДТВЕРЖДЁННОЕ поколение K
      (позиция подтверждённой ack-цепочки). Кандидат N-07(в) поколения
      G = K+1 НЕ включается: прохождение им N2–N4 — диагностический
      результат в partial_ack_candidate, полный каскад N2–N6 не
      выполнен (CORRECTION R5-A §3).
    * next_generation — поколение, СЛЕДУЮЩЕЕ за подтверждённой
      границей: K+1; при кандидате — РОВНО поколение кандидата G
      (не G+1).
    * per_journal_boundaries — границы подтверждённой границы K
      (confirmed_boundary ack(K); нулевая форма Q2 при K=0), НЕ
      границы кандидата.
    * full_protocol_outcome — ОТЛОЖЕННОЕ нормативное поле: значение
      терминального исхода появляется только в полном протоколе после
      R6/R7; в R5-поставке РОВНО None.
    * classification — ВСЕ 17 случаев закрытой таблицы документ 2 §8 с
      флагами применимости (§7.1 плана).
    * honest_statements — обязательные честные формулировки документ 5
      §10.2 + PI-2 (NOT COVERED) + OD-NEW-2 (ACCEPT OPTION α).
    """

    intent: str
    root_path: str
    outcome: Optional[RecoveryOutcome]
    boundary_validated: bool
    confirmed_generation: Optional[int]
    next_generation: Optional[int]
    per_journal_boundaries: Mapping[str, Tuple[int, Optional[str],
                                               Optional[str]]]
    counters: GateCounters
    states_executed: Tuple[str, ...]
    states_pending: Tuple[str, ...]
    classification: Tuple[TailCaseEntry, ...]
    inventory: StorageInventory
    warnings: Tuple[str, ...]
    errors: Tuple[ErrorEntry, ...]
    owner_diagnostics: Tuple[str, ...]
    partial_ack_candidate: Optional[PartialAckCandidateInfo]
    honest_statements: Tuple[str, ...]
    full_protocol_outcome: None = None
