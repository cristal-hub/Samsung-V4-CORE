# verification/h7_6_r8/crash_matrix.py
# SAMSUNG V4 CORE — H7.6 — R8-A — МАТРИЦА ОЖИДАЕМЫХ ИСХОДОВ PROCESS-KILL
# (нормативная матрица N-01…N-17, документ 2 §8; документ 3 §7 R8-A)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# РОЛЬ ЭТОГО ФАЙЛА:
#   * ЗАКРЫТЫЙ каталог контрольных точек R8-A (ТЗ R8-A §4.1/§4.2):
#     6 фазовых точек FlushCoordinator (документ 2 §6: фазы 1 PJ, 2 EJ,
#     3 AJ, 4 METADATA, 5a VERIFY-0, 5b ACK_COMMIT) + 4 точки шага
#     примитива durable_write_once (документ 3 §3.1: после CreateFileW,
#     после WriteFile, после FlushFileBuffers, после CloseHandle) для
#     КАЖДОГО артефакта, реально создаваемого в тестовом цикле
#     (PJ segment, EJ segment, AJ segment, metadata, ACK) = 20 точек;
#     ИТОГО 26 точек;
#   * ЗАКРЫТАЯ матрица ожидаемых исходов по нормативной таблице
#     N-01…N-17 (документ 2 §8). Финальный ожидаемый результат
#     соответствует ТОЧНОМУ нормативному N-коду и фактическому
#     состоянию файлов, а не только названию контрольной точки
#     (ТЗ R8-A §6.1). Нормативная таблица исходов —
#     durable_persistence/recovery/tail_classification.py (_CASE_TABLE,
#     документ 2 §8 дословно); эта матрица НЕ создаёт новых категорий.
#
# МОДЕЛЬ СВИДЕТЕЛЬСТВА R8-A (документ 3 §7, Correction A-1 + B-1E):
# принудительное завершение процесса сохраняет OS-кэш. Поэтому:
#   * имя, созданное CreateFileW(CREATE_NEW), переживает kill (W-β
#     открыта, содержимое отсутствует/не сброшено — в process-kill
#     содержимое, записанное WriteFile ДО kill, ОСТАЁТСЯ в OS-кэше и
#     читается recovery; это свойство потери ПРОЦЕССА, НЕ durability);
#   * после успешного WriteFile полный payload (включая финальный "\n"
#     канонической формы ACK) читаем recovery;
#   * частичная форма ACK (каноническое тело без финального "\n") в
#     process-kill НЕ воспроизводится: примитив пишет payload ОДНИМ
#     WriteFile, частичность требует torn write при потере питания
#     (U2) — предмет R8-B, НЕ R8-A.
#
# Запрещено (ТЗ R8-A §0/§4): подмена process-kill исключением Python,
# os._exit(), graceful shutdown, finally, mock-recovery, ручным
# редактированием файлов после остановки. Этот файл — ТОЛЬКО данные.

__all__ = [
    "PHASE_CHECKPOINTS",
    "DWO_CHECKPOINTS",
    "ALL_CHECKPOINTS",
    "CHECKPOINT_IDS",
    "Checkpoint",
    "ExpectedOutcome",
    "EXPECTED_OUTCOMES",
    "outcome_of",
    "REPEATS_PER_CHECKPOINT",
    "DWO_ARTIFACTS",
    "DWO_STEPS",
]

from dataclasses import dataclass
from typing import Dict, Optional, Tuple


@dataclass(frozen=True)
class Checkpoint:
    """Одна контрольная точка останова R8-A.

    checkpoint_id — закрытый идентификатор точки (имя в маркере
    дочернего процесса);
    kind — "phase" (после завершённой фазы FlushCoordinator, документ 2
    §6) или "dwo_step" (после успешного шага примитива
    durable_write_once, документ 3 §3.1);
    artifact — артефакт цикла ("cycle" для фазовых точек; "pj_segment"
    / "ej_segment" / "aj_segment" / "metadata" / "ack" для точек
    примитива);
    step — нормативный шаг (для фазовых точек — имя фазы);
    description — человеческое описание точки останова.
    """

    checkpoint_id: str
    kind: str
    artifact: str
    step: str
    description: str


@dataclass(frozen=True)
class ExpectedOutcome:
    """Ожидаемый исход recovery после kill в контрольной точке.

    terminal — "BLOCKED" (терминальный исход полного протокола
    RECOVERY_BLOCKED; R5-отчёт BLOCKED, R6/R7 по контракту машины
    состояний не исполняются) или "COMPLETE" (полный протокол
    R5→R6→R7 завершается RECOVERY_COMPLETE);
    h76_code — ожидаемый код закрытой модели в первой записи errors
    BLOCKED-отчёта (None для COMPLETE);
    applicable_case_ids — ожидаемое множество применимых N-кодов
    классификации документа 2 §8 в отчёте R5 (локально неразличимые
    окна помечаются РОВНО как в нормативной таблице);
    confirmed_generation — ожидаемое поле confirmed_generation отчёта
    R5 (None — гейт N2 не завершился, валидированной границы нет);
    note — нормативное обоснование строки (документ 2 §8).
    """

    checkpoint_id: str
    terminal: str
    h76_code: Optional[str]
    applicable_case_ids: Tuple[str, ...]
    confirmed_generation: Optional[int]
    note: str


# --- фазовые контрольные точки FlushCoordinator (ТЗ R8-A §4.1) -----------

PHASE_CHECKPOINTS: Tuple[Checkpoint, ...] = (
    Checkpoint(
        checkpoint_id="phase_1_pj_after_write_segment",
        kind="phase",
        artifact="cycle",
        step="phase_1_pj",
        description=("kill после ЗАВЕРШЁННОЙ фазы 1 (PJ-сегмент цикла G "
                     "записан примитивом полностью, включая CloseHandle); "
                     "документ 2 §6 фаза 1"),
    ),
    Checkpoint(
        checkpoint_id="phase_2_ej_after_write_segment",
        kind="phase",
        artifact="cycle",
        step="phase_2_ej",
        description=("kill после ЗАВЕРШЁННОЙ фазы 2 (EJ-сегмент записан); "
                     "документ 2 §6 фаза 2"),
    ),
    Checkpoint(
        checkpoint_id="phase_3_aj_after_write_segment",
        kind="phase",
        artifact="cycle",
        step="phase_3_aj",
        description=("kill после ЗАВЕРШЁННОЙ фазы 3 (AJ-сегмент записан); "
                     "документ 2 §6 фаза 3"),
    ),
    Checkpoint(
        checkpoint_id="phase_4_metadata_after_write_metadata",
        kind="phase",
        artifact="cycle",
        step="phase_4_metadata",
        description=("kill после ЗАВЕРШЁННОЙ фазы 4 (metadata-<G>.json "
                     "записан); документ 2 §6 фаза 4"),
    ),
    Checkpoint(
        checkpoint_id="phase_5a_verify0_after_verify",
        kind="phase",
        artifact="cycle",
        step="phase_5a_verify0",
        description=("kill после успешного возврата VERIFY-0 (фаза 5a), "
                     "но ДО начала ACK_COMMIT (фаза 5b); ТЗ R8-A §4.1"),
    ),
    Checkpoint(
        checkpoint_id="phase_5b_ack_commit_after_commit_ack",
        kind="phase",
        artifact="cycle",
        step="phase_5b_ack_commit",
        description=("kill после успешного возврата ACK_COMMIT (фаза 5b), "
                     "но до штатного завершения flush-цикла; ТЗ R8-A §4.1"),
    ),
)

# --- точки шагов примитива durable_write_once (ТЗ R8-A §4.2) -------------
# Для КАЖДОГО артефакта, реально создаваемого в тестовом цикле G=K+1
# (корпус R6 main: дельта фазы B непуста для всех трёх журналов —
# сегменты PJ/EJ/AJ, metadata и ACK создаются РЕАЛЬНО). Если бы suffix
# журнала был пуст, сегмент НЕ создавался бы и его точки не объявлялись
# бы пройденными (ТЗ §4.2) — в корпусе main пустых suffix нет.

DWO_ARTIFACTS: Tuple[str, ...] = (
    "pj_segment",
    "ej_segment",
    "aj_segment",
    "metadata",
    "ack",
)

DWO_STEPS: Tuple[str, ...] = (
    "after_create_file_w",
    "after_write_file",
    "after_flush_file_buffers",
    "after_close_handle",
)

_STEP_DESCRIPTION = {
    "after_create_file_w":
        "kill после успешного CreateFileW(CREATE_NEW): имя артефакта "
        "создано, содержимое отсутствует (начало окна W-β; документ 3 "
        "§3.2)",
    "after_write_file":
        "kill после успешного WriteFile: полный payload в OS-кэше; "
        "FlushFileBuffers НЕ выполнялся (окно W-β); при потере ПРОЦЕССА "
        "содержимое сохраняется (OS-кэш выживает; документ 3 §7)",
    "after_flush_file_buffers":
        "kill после успешного FlushFileBuffers: данные и metadata ФАЙЛА "
        "сброшены; CloseHandle НЕ выполнен (документ 3 §3.1 шаг 3)",
    "after_close_handle":
        "kill после успешного CloseHandle: примитив завершён полностью; "
        "вызывающая фаза ещё НЕ завершена",
}

_ARTIFACT_DESCRIPTION = {
    "pj_segment": "PJ-сегмент поколения G (journals/position_journal)",
    "ej_segment": "EJ-сегмент поколения G (journals/execution_journal)",
    "aj_segment": "AJ-сегмент поколения G (journals/audit_journal)",
    "metadata": "metadata-<G>.json (metadata/)",
    "ack": "ack-<G>.json (acks/; ACK_COMMIT, фаза 5b)",
}


def _dwo_checkpoints() -> Tuple[Checkpoint, ...]:
    points = []
    for artifact in DWO_ARTIFACTS:
        for step in DWO_STEPS:
            points.append(Checkpoint(
                checkpoint_id=f"{artifact}.{step}",
                kind="dwo_step",
                artifact=artifact,
                step=step,
                description=(
                    f"{_ARTIFACT_DESCRIPTION[artifact]} — "
                    f"{_STEP_DESCRIPTION[step]}"),
            ))
    return tuple(points)


DWO_CHECKPOINTS: Tuple[Checkpoint, ...] = _dwo_checkpoints()

ALL_CHECKPOINTS: Tuple[Checkpoint, ...] = PHASE_CHECKPOINTS + \
    DWO_CHECKPOINTS

CHECKPOINT_IDS: Tuple[str, ...] = tuple(
    point.checkpoint_id for point in ALL_CHECKPOINTS)

# Обязательное число повторов каждой точки (ТЗ R8-A §4.3: не менее
# трёх; каждый повтор — отдельное тестовое хранилище).
REPEATS_PER_CHECKPOINT = 3


# --- закрытая матрица ожидаемых исходов (документ 2 §8) -------------------
# Модель состояния диска после kill при K=1, G=2 (дельты всех трёх
# журналов непусты):
#   * до записи ACK на диске появляется неподтверждённый хвост
#     поколения G: H76-B-31N → RECOVERY_BLOCKED (N-02/N-03/N-04 по
#     составу сегментов журналов; N-15 добавляется к любому составу
#     сегментов хвоста; N-05 при нечитаемом metadata хвоста; N-06/N-09/
#     N-07(а) при полном metadata без ack);
#   * kill после CreateFileW ACK: пустой ack-файл с финальным именем →
#     зонд частичной формы отказывает (пустое тело) → H76-B-33N
#     (документ 2 §8 N-07(б)) → RECOVERY_BLOCKED; гейт N2 не завершён →
#     confirmed_generation в BLOCKED-отчёте честно None;
#   * kill после успешного WriteFile ACK (и далее): полный канонический
#     ACK (с финальным "\n") на диске; OS-кэш переживает потерю
#     процесса → цепочка ACK продлевается до G; полный протокол
#     R5→R6→R7 → RECOVERY_COMPLETE на G (чистая граница G:
#     N-01/N-08/N-16 локально неразличимы). Это НЕ ложное
#     подтверждение: подтверждаются ФАКТИЧЕСКИ верифицированные байты
#     (документ 2 §7 N2–N4; документ 3 §3.2.1);
#   * частичная форма ACK (тело без финального "\n", N-07(в)) в
#     process-kill НЕ воспроизводится (один WriteFile полного payload;
#     torn write — предмет U2/R8-B).

_K1 = 1   # подтверждённая исходная граница K
_G = 2    # поколение kill-цикла G = K+1

# Применимые N-коды записываются в ЗАКРЫТОМ порядке классификации
# N-01…N-17 (порядок выдачи отчёта R5; документ 2 §8).
_TAIL_PJ = ("N-02", "N-15")
_TAIL_PJ_EJ = ("N-03", "N-15")
_TAIL_PJ_EJ_AJ = ("N-04", "N-15")
_TAIL_AJ_META_PARTIAL = ("N-04", "N-05", "N-15")
_TAIL_AJ_META_FULL = ("N-04", "N-06", "N-07", "N-09", "N-15")
_CLEAN_G = ("N-01", "N-08", "N-16")

_NOTE_TAIL = ("неподтверждённый хвост поколения G без ack G: "
              "H76-B-31N → RECOVERY_BLOCKED (документ 2 §8; авто-"
              "отбрасывание запрещено; R6/R7 не исполняются — "
              "BLOCKED терминален)")
_NOTE_ACK_EMPTY = ("пустой ack-файл после CreateFileW: частичная форма "
                   "N-07(в) НЕ подтверждается зондом (пустое тело) → "
                   "H76-B-33N, N-07(б) → RECOVERY_BLOCKED; гейт N2 не "
                   "завершён, confirmed_generation в отчёте честно None")
_NOTE_COMPLETE = ("полный канонический ACK на диске (OS-кэш переживает "
                  "потерю процесса): цепочка продлевается до G, полный "
                  "протокол R5→R6→R7 → RECOVERY_COMPLETE на G; "
                  "подтверждение — только фактически верифицированное "
                  "содержимое (документ 2 §7; документ 3 §3.2.1); "
                  "ложного подтверждения нет")

_EXPECTED_TABLE: Dict[str, ExpectedOutcome] = {
    # --- фазовые точки ---
    "phase_1_pj_after_write_segment": ExpectedOutcome(
        checkpoint_id="phase_1_pj_after_write_segment",
        terminal="BLOCKED", h76_code="H76-B-31N",
        applicable_case_ids=_TAIL_PJ, confirmed_generation=_K1,
        note="документ 2 §8 N-02 (+N-15): " + _NOTE_TAIL),
    "phase_2_ej_after_write_segment": ExpectedOutcome(
        checkpoint_id="phase_2_ej_after_write_segment",
        terminal="BLOCKED", h76_code="H76-B-31N",
        applicable_case_ids=_TAIL_PJ_EJ, confirmed_generation=_K1,
        note="документ 2 §8 N-03 (+N-15): " + _NOTE_TAIL),
    "phase_3_aj_after_write_segment": ExpectedOutcome(
        checkpoint_id="phase_3_aj_after_write_segment",
        terminal="BLOCKED", h76_code="H76-B-31N",
        applicable_case_ids=_TAIL_PJ_EJ_AJ, confirmed_generation=_K1,
        note="документ 2 §8 N-04 (+N-15): " + _NOTE_TAIL),
    "phase_4_metadata_after_write_metadata": ExpectedOutcome(
        checkpoint_id="phase_4_metadata_after_write_metadata",
        terminal="BLOCKED", h76_code="H76-B-31N",
        applicable_case_ids=_TAIL_AJ_META_FULL, confirmed_generation=_K1,
        note=("документ 2 §8 N-06/N-09/N-07(а) (+N-04, N-15): "
              + _NOTE_TAIL)),
    "phase_5a_verify0_after_verify": ExpectedOutcome(
        checkpoint_id="phase_5a_verify0_after_verify",
        terminal="BLOCKED", h76_code="H76-B-31N",
        applicable_case_ids=_TAIL_AJ_META_FULL, confirmed_generation=_K1,
        note=("ТЗ R8-A §4.1 (после VERIFY-0, до ACK_COMMIT); состояние "
              "диска идентично N-06/N-09/N-07(а): " + _NOTE_TAIL)),
    "phase_5b_ack_commit_after_commit_ack": ExpectedOutcome(
        checkpoint_id="phase_5b_ack_commit_after_commit_ack",
        terminal="COMPLETE", h76_code=None,
        applicable_case_ids=_CLEAN_G, confirmed_generation=_G,
        note="документ 2 §8 N-08: " + _NOTE_COMPLETE),
    # --- точки примитива: PJ/EJ/AJ-сегменты (все 4 шага) ---
    **{
        f"pj_segment.{step}": ExpectedOutcome(
            checkpoint_id=f"pj_segment.{step}",
            terminal="BLOCKED", h76_code="H76-B-31N",
            applicable_case_ids=_TAIL_PJ, confirmed_generation=_K1,
            note=f"документ 2 §8 N-02 (+N-15), шаг {step}: " + _NOTE_TAIL)
        for step in DWO_STEPS
    },
    **{
        f"ej_segment.{step}": ExpectedOutcome(
            checkpoint_id=f"ej_segment.{step}",
            terminal="BLOCKED", h76_code="H76-B-31N",
            applicable_case_ids=_TAIL_PJ_EJ, confirmed_generation=_K1,
            note=f"документ 2 §8 N-03 (+N-15), шаг {step}: " + _NOTE_TAIL)
        for step in DWO_STEPS
    },
    **{
        f"aj_segment.{step}": ExpectedOutcome(
            checkpoint_id=f"aj_segment.{step}",
            terminal="BLOCKED", h76_code="H76-B-31N",
            applicable_case_ids=_TAIL_PJ_EJ_AJ, confirmed_generation=_K1,
            note=f"документ 2 §8 N-04 (+N-15), шаг {step}: " + _NOTE_TAIL)
        for step in DWO_STEPS
    },
    # --- точки примитива: metadata ---
    "metadata.after_create_file_w": ExpectedOutcome(
        checkpoint_id="metadata.after_create_file_w",
        terminal="BLOCKED", h76_code="H76-B-31N",
        applicable_case_ids=_TAIL_AJ_META_PARTIAL,
        confirmed_generation=_K1,
        note=("документ 2 §8 N-05 (+N-04, N-15): metadata с финальным "
              "именем пуста (W-β), хвост по именам; " + _NOTE_TAIL)),
    **{
        f"metadata.{step}": ExpectedOutcome(
            checkpoint_id=f"metadata.{step}",
            terminal="BLOCKED", h76_code="H76-B-31N",
            applicable_case_ids=_TAIL_AJ_META_FULL,
            confirmed_generation=_K1,
            note=(f"документ 2 §8 N-06/N-09/N-07(а) (+N-04, N-15), шаг "
                  f"{step}: содержимое metadata в OS-кэше; " + _NOTE_TAIL))
        for step in ("after_write_file", "after_flush_file_buffers",
                     "after_close_handle")
    },
    # --- точки примитива: ACK ---
    "ack.after_create_file_w": ExpectedOutcome(
        checkpoint_id="ack.after_create_file_w",
        terminal="BLOCKED", h76_code="H76-B-33N",
        applicable_case_ids=("N-07",), confirmed_generation=None,
        note=_NOTE_ACK_EMPTY),
    **{
        f"ack.{step}": ExpectedOutcome(
            checkpoint_id=f"ack.{step}",
            terminal="COMPLETE", h76_code=None,
            applicable_case_ids=_CLEAN_G, confirmed_generation=_G,
            note=f"документ 2 §8 N-08, шаг {step}: " + _NOTE_COMPLETE)
        for step in ("after_write_file", "after_flush_file_buffers",
                     "after_close_handle")
    },
}


def outcome_of(checkpoint_id: str) -> ExpectedOutcome:
    """Ожидаемый исход для точки; неизвестный идентификатор —
    ValueError (закрытый каталог, новых точек не вводится)."""
    if checkpoint_id not in _EXPECTED_TABLE:
        raise ValueError(
            f"unknown checkpoint id {checkpoint_id!r}; the closed R8-A "
            f"catalog is {list(CHECKPOINT_IDS)}")
    return _EXPECTED_TABLE[checkpoint_id]


EXPECTED_OUTCOMES: Tuple[ExpectedOutcome, ...] = tuple(
    _EXPECTED_TABLE[cid] for cid in CHECKPOINT_IDS)

# Инвариант замкнутости: каждой точке каталога соответствует ровно
# одна строка матрицы, и наоборот.
assert len(_EXPECTED_TABLE) == len(ALL_CHECKPOINTS)
assert set(_EXPECTED_TABLE) == set(CHECKPOINT_IDS)
