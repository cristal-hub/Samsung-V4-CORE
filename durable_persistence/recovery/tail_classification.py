# durable_persistence/recovery/tail_classification.py
# SAMSUNG V4 CORE — H7.6 — R5 — ЗАКРЫТАЯ КЛАССИФИКАЦИЯ N-01…N-17
# И ЧАСТИЧНЫЕ ФАЙЛЫ (ИМЯ ≤ K / ИМЯ > K)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Нормативные источники:
#   * документ 2 §8 — ЗАКРЫТАЯ таблица классификации crash-окон
#     N-01…N-17 (все исходы воспроизведены ДОСЛОВНО по смыслу);
#     N-02…N-06, N-09…N-15 — RECOVERY_BLOCKED по построению; N-07 — по
#     подслучаям; N-01/N-08/N-16 — чистая граница (полный протокол:
#     RECOVERY_COMPLETE; R5: валидированная COMPLETE-граница);
#   * документ 5 §4/§10 (Correction A-4; OD-NEW-2 ACCEPT OPTION α) —
#     координированная утрата поколения K локально неотличима от чистой
#     границы K−1; «граница верифицирована» НЕ означает «история не
#     утрачивалась»;
#   * документ 2 §1.2 — частичные файлы: имя ≤ K (подтверждённый
#     диапазон) → H76-B-33N; имя > K → часть неподтверждённого хвоста
#     H76-B-31N;
#   * документ 3 §3.2.1; план §7.1/§7.3 (ISSUE B; R5-0A), §19.7
#     (N-07(v)/R4-A несовместимость — решение владельца).
#
# Границы: НИКАКИХ новых категорий состояний и НИКАКИХ новых H76-кодов
# (ТЗ §12; план §16.4 п.3): перечень случаев и исходов закрыт
# документом 2 §8. Отсутствие ACK НЕ выводится как «ack никогда не
# существовал» (L-9); PI-2 NOT COVERED; время файловой системы не
# используется (B-2).

from typing import Optional, Tuple

from durable_persistence.recovery.results import TailCaseEntry

__all__ = [
    "CLOSED_CASE_IDS",
    "build_classification",
    "partial_artifact_class",
]

# Закрытый перечень случаев документ 2 §8 (порядок фиксированный).
CLOSED_CASE_IDS = tuple(f"N-{index:02d}" for index in range(1, 18))

# Нормативные исходы полного протокола и R5-результат по каждому случаю
# (документ 2 §8; план §7.1 [R5-0A]). case_id → (h76_code | None,
# исход, нормативное содержание).
_CASE_TABLE = {
    "N-01": (
        None,
        "полный протокол: RECOVERY_COMPLETE на G−1; R5: валидированная "
        "COMPLETE-граница G−1, next = G (RecoveryOutcome.RECOVERY_"
        "COMPLETE не эмитируется — план §3.3 прим. 1)",
        "до начала записи артефактов G; только ack(K=G−1); ничего "
        "лишнего — неоднозначности нет",
    ),
    "N-02": (
        "H76-B-31N",
        "RECOVERY_BLOCKED; владелец: runbook TRUNC-1 (усечение) или "
        "RST-1 (восстановление из копии)",
        "после PJ-сегмента, до EJ: сегмент PJ G без ack G — "
        "неподтверждённый хвост",
    ),
    "N-03": (
        "H76-B-31N",
        "RECOVERY_BLOCKED (аналогично N-02)",
        "после EJ-сегмента, до AJ: PJ+EJ G без ack G — "
        "неподтверждённый хвост",
    ),
    "N-04": (
        "H76-B-31N",
        "RECOVERY_BLOCKED",
        "после AJ-сегмента, до METADATA: PJ+EJ+AJ G без ack G — "
        "неподтверждённый хвост",
    ),
    "N-05": (
        "H76-B-31N",
        "RECOVERY_BLOCKED (частичный metadata не верифицируется, "
        "подтверждением быть не может)",
        "во время записи metadata (окно W-β): сегменты G + metadata "
        "частична (финальное имя, неполное содержимое); ack G "
        "отсутствует → хвост",
    ),
    "N-06": (
        "H76-B-31N",
        "RECOVERY_BLOCKED (metadata НЕ подтверждение)",
        "после METADATA, до ACK: сегменты+metadata G без ack G",
    ),
    "N-07": (
        None,
        "(а) ack отсутствует → H76-B-31N → BLOCKED; (б) частичный/"
        "невалидный ack → H76-B-33N → BLOCKED; (в) полный валидный ack "
        "(утрачен только финальный '\\n') → каскад N2–N6 → "
        "RECOVERY_COMPLETE на G (полный протокол); R5 [CORRECTION "
        "R5-A]: N2–N4-часть каскада выполняется ДИАГНОСТИЧЕСКИ, "
        "кандидат НЕ принимается как подтверждённое поколение — "
        "confirmed_generation остаётся K = G−1, next_generation = G, "
        "границы — подтверждённой границы K; терминальное принятие — "
        "полный протокол после R6/R7; продолжение записи после такого "
        "ACK не разрешается результатом R5 — решение владельца "
        "(план §19.7)",
        "во время записи ACK (окно W-β): артефакты G + ack с финальным "
        "именем: отсутствует / частичен / полон (документ 3 §3.2.1)",
    ),
    "N-08": (
        None,
        "полный протокол: RECOVERY_COMPLETE на G; R5: валидированная "
        "COMPLETE-граница G (RecoveryOutcome.RECOVERY_COMPLETE не "
        "эмитируется)",
        "после ACK_COMMIT (успешный 5b), до следующего цикла: полный "
        "цикл G подтверждён",
    ),
    "N-09": (
        "H76-B-31N",
        "RECOVERY_BLOCKED (локальная неразличимость «не был записан»/"
        "«был и утрачен» — L-9; Mode N строгий)",
        "ACK-файл G отсутствует, прочее на месте (= N-06)",
    ),
    "N-10": (
        "H76-B-33N",
        "RECOVERY_BLOCKED",
        "ACK-файл существует, повреждён (хвост/содержимое искажено)",
    ),
    "N-11": (
        "H76-B-33N",
        "RECOVERY_BLOCKED",
        "цепочка ACK: разрыв (нет ack j, j<K) — дыра в серии",
    ),
    "N-12": (
        "H76-B-33N",
        "RECOVERY_BLOCKED (внешнее вмешательство — L-14)",
        "ветвление ACK (два файла G) — конфликт write-once",
    ),
    "N-13": (
        "H76-B-32N",
        "RECOVERY_BLOCKED (нереконструируемо; RST-1)",
        "ACK указывает на отсутствующую metadata — подтверждённый "
        "объект утрачен",
    ),
    "N-14": (
        "H76-B-33N",
        "RECOVERY_BLOCKED",
        "metadata существует, digest не совпадает — доказательство "
        "повреждено",
    ),
    "N-15": (
        "H76-B-31N",
        "RECOVERY_BLOCKED",
        "сегменты G без ACK (хвост), включая случай «сегменты есть, "
        "metadata есть» (= N-02/N-06)",
    ),
    "N-16": (
        None,
        "полный протокол: RECOVERY_COMPLETE на K; R5: валидированная "
        "COMPLETE-граница K (RecoveryOutcome.RECOVERY_COMPLETE не "
        "эмитируется)",
        "предыдущий ACK существует, следующий отсутствует, НЕТ "
        "артефактов сверх него — чистая граница",
    ),
    "N-17": (
        None,
        "недоступен (IO) → H76-B-37N → BLOCKED; пуст при "
        "RECOVER_EXISTING → H76-B-34N → BLOCKED; владельческая запись "
        "о стирании → H76-B-35N-путь (RECOVERED_EMPTY только через "
        "INITIALIZE_NEW)",
        "повреждение/потеря единственного storage domain целиком; "
        "полная потеря НЕОТЛИЧИМА от нового хранилища (L-11)",
    ),
}


def build_classification(applicable_case_ids, *, notes_by_case=None):
    """Собрать ВСЕ 17 записей закрытой классификации (план §16.3:
    «классификация N-01…N-17» в отчёте).

    applicable_case_ids — случаи, которым соответствует НАБЛЮДАЕМОЕ
    состояние (локально неразличимые окна помечаются РОВНО как в
    нормативной таблице: чистая граница → N-01, N-08 и N-16
    одновременно — исход одинаков); notes_by_case — дополнительные
    наблюдаемые факты для применимых случаев (строки, детерминированные).

    Отказ: id вне закрытого перечня → ValueError (нарушение предусловия
    вызова; новые категории не вводятся — ТЗ §12).
    """
    applicable = tuple(applicable_case_ids)
    notes_by_case = notes_by_case or {}
    for case_id in applicable:
        if case_id not in _CASE_TABLE:
            raise ValueError(
                f"unknown tail case id {case_id!r}; the closed "
                f"classification is {list(CLOSED_CASE_IDS)} (document 2 "
                "§8; no new categories are allowed)")
        if case_id not in CLOSED_CASE_IDS:
            raise ValueError(
                f"case id {case_id!r} is not part of the closed "
                "N-01…N-17 classification")
    entries = []
    for case_id in CLOSED_CASE_IDS:
        code, outcome, explanation = _CASE_TABLE[case_id]
        note = notes_by_case.get(case_id)
        text = outcome if note is None else f"{outcome}. Наблюдаемое: {note}"
        entries.append(TailCaseEntry(
            case_id=case_id,
            applicable=case_id in applicable,
            h76_code=code,
            outcome=text,
            explanation=explanation,
        ))
    return tuple(entries)


def partial_artifact_class(generation, boundary_generation):
    """Классификация частичного/неверифицируемого файла ПО ИМЕНИ
    (документ 2 §1.2): имя ≤ K (подтверждённый диапазон) →
    ("H76-B-33N", "confirmed-range damage"); имя > K → ("H76-B-31N",
    "unconfirmed tail"). Содержимое частичного файла не верифицируется
    и подтверждением стать не может (документ 2 §1.2; план §7 п.5)."""
    if generation <= boundary_generation:
        return ("H76-B-33N",
                f"partial/unverifiable artifact within the confirmed "
                f"range (generation {generation} ≤ boundary "
                f"{boundary_generation})")
    return ("H76-B-31N",
            f"partial/unverifiable artifact beyond the confirmed "
            f"boundary (generation {generation} > boundary "
            f"{boundary_generation}); part of the unconfirmed tail")
