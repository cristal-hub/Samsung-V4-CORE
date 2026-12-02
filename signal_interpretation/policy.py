# signal_interpretation/policy.py
# SAMSUNG V4 — STAGE H.7.1. Signal Interpreter. Политика интерпретации
# v1 (ТЗ H.7.1 §5–§6) — НЕИЗМЕНЯЕМАЯ детерминированная таблица
# соответствия шести значений закрытой таксономии Q-6 четырём значениям
# утверждённого Signal Dictionary (V-11=ACCEPT, H.6.2.1).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# ОБЯЗАТЕЛЬНАЯ ТАБЛИЦА ИНТЕРПРЕТАЦИИ (ТЗ H.7.1 §5 — полная и закрытая,
# версия v1; дополнительные значения запрещены):
#
#   Decision Engine decision   |  signal_kind
#   ---------------------------+---------------
#   ENTRY_CANDIDATE            |  ENTRY_SIGNAL
#   EXIT_CANDIDATE             |  EXIT_SIGNAL
#   NO_DECISION                |  NO_SIGNAL
#   ENTRY_REJECTED             |  NO_SIGNAL
#   EXIT_REJECTED              |  NO_SIGNAL
#   DECISION_ERROR             |  ERROR_SIGNAL
#
# Особо (ТЗ H.7.1 §5, V-12=A): DECISION_ERROR преобразуется ИМЕННО в
# ERROR_SIGNAL, а не в NO_SIGNAL; ERROR_SIGNAL не является торговым
# сигналом; NO_SIGNAL не создаёт торгового действия; ENTRY_SIGNAL/
# EXIT_SIGNAL — только интерпретация кандидата Decision Engine, они не
# означают разрешения на исполнение.
#
# ПОЛИТИКА V1 (ТЗ H.7.1 §6 — все 10 правил обязательны):
#   1. Не изменяет исходное решение.
#   2. Не вычисляет новые торговые условия.
#   3. Не использует новые пороги.
#   4. Не принимает решений о допустимости сделки.
#   5. Не анализирует виртуальные позиции.
#   6. Не вычисляет размер позиции.
#   7. Не вычисляет цену входа или выхода.
#   8. Не использует ATR, ADX, MACD, RSI или другие индикаторы.
#   9. Не выполняет риск-проверки.
#  10. Не меняет score и threshold.
#
# Никаких настраиваемых торговых параметров в H.7.1 не вводится
# (ТЗ H.7.1 §6). Версия политики входит в signal_sha256 (ТЗ §7) —
# дрейф политики невозможен без смены identity (R-22, H.6.2).
#
# Согласованность decision ↔ сигнал ↔ статусы ↔ причины частей (ТЗ
# H.7.1 §11; DC-5 DATA_CONTRACTS.md §7: «нарушение соответствия
# kind ↔ decision — INTERPRETER_STATE_ERROR») проверяется по
# инвариантам сборки build_decision_result H.6 [ФАКТ,
# decision_model.py] — P-25/J-04: DECISION_ERROR не сосуществует с
# entry PASSED / exit FIRED; ENTRY_CANDIDATE требует entry PASSED и
# не допускает exit FIRED; ENTRY_REJECTED требует entry BLOCKED;
# EXIT_CANDIDATE требует exit FIRED; EXIT_REJECTED требует exit
# NOT_FIRED И НЕ допускает EXIT_INDETERMINATE в exit_part.reasons
# (инвариант Q-7 build_decision_result [ФАКТ decision_model.py:
# «EXIT_REJECTED недопустим при неопределённых правилах»]; зеркальная
# проверка H.7.1.1 — DC-1 не повторяет внутреннюю проверку причин
# H.6, поэтому некорректный, но структурно допустимый DC-1 отклоня-
# ется здесь, fail-closed); NO_DECISION не допускает полногласную
# комбинацию entry PASSED + exit FIRED/NOT_FIRED.
# Полная матрица комбинаций — домен H.6 (fail-closed сборка); Interpreter
# зеркалирует ТОЛЬКО эти зафиксированные инварианты принятого кода.
# Таблица соответствия сигналов НЕ меняется (V-11: EXIT_REJECTED →
# NO_SIGNAL); EXIT_INDETERMINATE НЕ превращается в NO_SIGNAL —
# противоречивый DC-1 отклоняется целиком.
#
# Только stdlib; никаких I/O, сети, системного времени, случайности.

from __future__ import annotations

from types import MappingProxyType
from typing import Mapping

from decision_engine.decision_model import (
    DecisionKind,
    EntryPartStatus,
    ExitPartStatus,
)

from .errors import InterpreterInputError, InterpreterStateError

# --- инвариант Q-7 (зеркало build_decision_result, decision_model.py
# --- H.6 [ФАКТ]; целевая коррекция H.7.1.1) ----------------------------

# Причина неопределённости exit-части: литерал принятого инварианта
# H.6 (decision_model.py: «EXIT_REJECTED недопустим при
# неопределённых правилах (Q-7: INDETERMINATE не маскируется под
# EXIT_REJECTED)»); код — член ЗАКРЫТОГО словаря причин
# DECISION_REASON_CODES [ФАКТ decision_model.py, публичный экспорт
# decision_engine]. Локальной копии таксономии не создаётся — только
# ссылка на зафиксированный код принятого словаря.
REASON_CODE_EXIT_INDETERMINATE = "EXIT_INDETERMINATE"

# --- версия политики (входит в signal_sha256; ТЗ H.7.1 §7) -------------

INTERPRETATION_POLICY_VERSION = "signal_interpretation_policy_v1"

# --- закрытый Signal Dictionary (V-11=ACCEPT, H.6.2.1) ------------------

SIGNAL_KIND_ENTRY_SIGNAL = "ENTRY_SIGNAL"
SIGNAL_KIND_EXIT_SIGNAL = "EXIT_SIGNAL"
SIGNAL_KIND_NO_SIGNAL = "NO_SIGNAL"
SIGNAL_KIND_ERROR_SIGNAL = "ERROR_SIGNAL"

# Закрытый словарь signal_kind — ровно 4 утверждённых значения;
# дополнительные значения запрещены (ТЗ H.7.1 §5).
SIGNAL_KIND_VALUES: tuple = (
    SIGNAL_KIND_ENTRY_SIGNAL,
    SIGNAL_KIND_EXIT_SIGNAL,
    SIGNAL_KIND_NO_SIGNAL,
    SIGNAL_KIND_ERROR_SIGNAL,
)

# --- закрытая таблица интерпретации v1 (ТЗ H.7.1 §5) --------------------
# Ключи — значения ЗАКРЫТОЙ таксономии Q-6 [ФАКТ DecisionKind,
# decision_model.py]; единственный источник ключей — принятый enum
# decision_engine (никаких локальных копий таксономии).

DECISION_TO_SIGNAL_KIND: Mapping[str, str] = MappingProxyType({
    DecisionKind.ENTRY_CANDIDATE.value: SIGNAL_KIND_ENTRY_SIGNAL,
    DecisionKind.EXIT_CANDIDATE.value: SIGNAL_KIND_EXIT_SIGNAL,
    DecisionKind.NO_DECISION.value: SIGNAL_KIND_NO_SIGNAL,
    DecisionKind.ENTRY_REJECTED.value: SIGNAL_KIND_NO_SIGNAL,
    DecisionKind.EXIT_REJECTED.value: SIGNAL_KIND_NO_SIGNAL,
    DecisionKind.DECISION_ERROR.value: SIGNAL_KIND_ERROR_SIGNAL,
})

# --- закрытые наборы статусов частей DecisionResult [ФАКТ H.6] ----------

ENTRY_STATUS_VALUES: tuple = tuple(
    status.value for status in EntryPartStatus)
EXIT_STATUS_VALUES: tuple = tuple(
    status.value for status in ExitPartStatus)

# --- текст правил политики v1 (неизменяемая документация контракта) -----

POLICY_V1_RULES: tuple = (
    "1. Не изменяет исходное решение.",
    "2. Не вычисляет новые торговые условия.",
    "3. Не использует новые пороги.",
    "4. Не принимает решений о допустимости сделки.",
    "5. Не анализирует виртуальные позиции.",
    "6. Не вычисляет размер позиции.",
    "7. Не вычисляет цену входа или выхода.",
    "8. Не использует ATR, ADX, MACD, RSI или другие индикаторы.",
    "9. Не выполняет риск-проверки.",
    "10. Не меняет score и threshold.",
)


def interpret_decision(decision: str) -> str:
    """Закрытый lookup таблицы интерпретации v1 (ТЗ H.7.1 §5).

    Неизвестное значение decision — fail-closed
    InterpreterInputError (нарушение закрытой таксономии входа;
    валидный DC-1 исключает этот путь структурно — DC-1 проверяет
    Q-6 при конструировании, — проверка сохраняется как защита
    глубины)."""
    if not isinstance(decision, str) or \
            decision not in DECISION_TO_SIGNAL_KIND:
        raise InterpreterInputError(
            f"decision {decision!r} вне закрытой таблицы интерпретации "
            f"v1 {sorted(DECISION_TO_SIGNAL_KIND)} (ТЗ H.7.1 §5: "
            "таблица полная и закрытая; дополнительные значения "
            "запрещены)")
    return DECISION_TO_SIGNAL_KIND[decision]


def check_status_consistency(decision: str, entry_status: str,
                             exit_status: str,
                             exit_reasons=()) -> None:
    """Зеркало инвариантов сборки build_decision_result H.6 [ФАКТ]
    (P-25/J-04 и Q-7; DC-5: нарушение соответствия kind ↔ decision —
    INTERPRETER_STATE_ERROR). Противоречивые комбинации
    decision ↔ статусы ↔ причины частей fail-closed отклоняются ДО
    сборки SignalRecord — частично согласованный вход не существует.

    exit_reasons — причины exit_part из DC-1 result
    (DecisionResult.as_dict(): последовательность {"code": …,
    "node_id": …}; после deep-freeze DC-1 — FrozenList/
    MappingProxyType). Инвариант Q-7 (зеркало build_decision_result
    H.6, целевая коррекция H.7.1.1): для EXIT_REJECTED наличие
    REASON_CODE_EXIT_INDETERMINATE в exit_part.reasons делает
    decision недопустимым — InterpreterStateError; DC-1 не повторяет
    внутреннюю проверку причин H.6, поэтому зеркальная проверка
    обязательна. Для остальных решений exit_reasons не используется
    (сфера зеркала — только зафиксированные инварианты принятого
    кода H.6). Значение по умолчанию () сохраняет совместимость с
    прежними прямыми вызовами по трём аргументам."""
    if decision == DecisionKind.DECISION_ERROR.value:
        if entry_status == EntryPartStatus.PASSED.value:
            raise _status_inconsistent(
                decision, entry_status, exit_status,
                "DECISION_ERROR не может содержать entry_part PASSED "
                "(инвариант P-25/J-04 H.6)")
        if exit_status == ExitPartStatus.FIRED.value:
            raise _status_inconsistent(
                decision, entry_status, exit_status,
                "DECISION_ERROR не может содержать exit_part FIRED "
                "(инвариант P-25/J-04 H.6)")
        return
    if decision == DecisionKind.ENTRY_CANDIDATE.value:
        if entry_status != EntryPartStatus.PASSED.value:
            raise _status_inconsistent(
                decision, entry_status, exit_status,
                "ENTRY_CANDIDATE требует entry_part PASSED (H.6)")
        if exit_status == ExitPartStatus.FIRED.value:
            raise _status_inconsistent(
                decision, entry_status, exit_status,
                "ENTRY_CANDIDATE невозможен при exit FIRED "
                "(приоритет EXIT_* > ENTRY_*; H.6)")
        return
    if decision == DecisionKind.ENTRY_REJECTED.value:
        if entry_status != EntryPartStatus.BLOCKED.value:
            raise _status_inconsistent(
                decision, entry_status, exit_status,
                "ENTRY_REJECTED требует entry_part BLOCKED (H.6)")
        return
    if decision == DecisionKind.EXIT_CANDIDATE.value:
        if exit_status != ExitPartStatus.FIRED.value:
            raise _status_inconsistent(
                decision, entry_status, exit_status,
                "EXIT_CANDIDATE требует exit_part FIRED (H.6)")
        return
    if decision == DecisionKind.EXIT_REJECTED.value:
        if exit_status != ExitPartStatus.NOT_FIRED.value:
            raise _status_inconsistent(
                decision, entry_status, exit_status,
                "EXIT_REJECTED требует exit_part NOT_FIRED "
                "(все правила достоверно оценены, ни одно не "
                "сработало — Q-7; H.6)")
        # инвариант Q-7 build_decision_result H.6 [ФАКТ]: INDETERMINATE
        # не маскируется под EXIT_REJECTED (зеркальная проверка причин,
        # целевая коррекция H.7.1.1)
        if REASON_CODE_EXIT_INDETERMINATE in \
                _exit_part_reason_codes(exit_reasons):
            raise _status_inconsistent(
                decision, entry_status, exit_status,
                "EXIT_REJECTED недопустим при неопределённых правилах: "
                "exit_part.reasons содержит EXIT_INDETERMINATE "
                "(Q-7: INDETERMINATE не маскируется под EXIT_REJECTED; "
                "зеркало build_decision_result H.6)")
        return
    if decision == DecisionKind.NO_DECISION.value:
        if entry_status == EntryPartStatus.PASSED.value and \
                exit_status in (ExitPartStatus.NOT_FIRED.value,
                                ExitPartStatus.FIRED.value):
            raise _status_inconsistent(
                decision, entry_status, exit_status,
                "NO_DECISION недопустим при entry PASSED и exit "
                "FIRED/NOT_FIRED (полногласные исходы дают "
                "ENTRY_*/EXIT_*; H.6)")
        return
    raise _status_inconsistent(
        decision, entry_status, exit_status,
        "decision вне закрытой таблицы интерпретации v1 (fail-closed)")


def _exit_part_reason_codes(exit_reasons) -> tuple:
    """Коды причин exit_part.reasons из DC-1 result (форма
    DecisionResult.as_dict() H.6). Fail-closed (целевая коррекция
    H.7.1.1):
      * отсутствие/не-последовательность — InterpreterStateError
        (полный DecisionResult.as_dict() обязателен; зеркало
        отсутствия status части; инвариант Q-7 непроверяем);
      * элемент не Mapping или code не строка —
        InterpreterInputError (нарушение формы
        DecisionReason.as_dict() H.6).
    Структурная валидация полных наборов причин остаётся доменом H.6
    (fail-closed сборка); здесь извлекаются ТОЛЬКО коды для зеркала
    инварианта Q-7."""
    if exit_reasons is None or \
            not isinstance(exit_reasons, (list, tuple)):
        raise InterpreterStateError(
            "DC-1: result.exit_part.reasons отсутствует или не является "
            "последовательностью причин (полный DecisionResult.as_dict() "
            "обязателен; инвариант Q-7 непроверяем — fail-closed)")
    codes = []
    for entry in exit_reasons:
        code = entry.get("code") if isinstance(entry, Mapping) else None
        if not isinstance(code, str):
            raise InterpreterInputError(
                "DC-1: result.exit_part.reasons: элементы обязаны быть "
                "Mapping со строковым кодом причины "
                f"(DecisionReason.as_dict() H.6); получено {entry!r}")
        codes.append(code)
    return tuple(codes)


def _status_inconsistent(decision: str, entry_status: str,
                         exit_status: str, detail: str) -> \
        InterpreterStateError:
    """Фабрика ошибки несоответствия decision ↔ статусы
    (InterpreterStateError — DC-5; оформлена функцией ради единого
    формата диагностик)."""
    return InterpreterStateError(
        f"несоответствие decision ↔ статусам частей: decision="
        f"{decision!r}, entry_status={entry_status!r}, "
        f"exit_status={exit_status!r}; {detail} (DC-5: нарушение "
        "соответствия kind ↔ decision — INTERPRETER_STATE_ERROR)")
