# decision_engine/condition_evaluator.py
# SAMSUNG V4 — STAGE H.6.1. Decision Engine. Вычислитель условий
# (P-3..P-6, P-13.0, P-14) — семантика §6.1–6.5.
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Чистые функции оценки условий: 10 операторов H.2 по таблицам
# H6_DECISION_SEMANTICS_MATRIX.md §6.1.2; трёхзначная логика Клини для
# AND/OR; проверки типов (bool ≠ число), isfinite, missing; операнд —
# из ValidatedProfile.normalized_params через принятый
# split_strategy_param_name. Состояние CROSSES — чтение ПЕРЕДАННОГО
# снимка DecisionState по ПОЛНОМУ condition_key P-13.0.

from __future__ import annotations

import math
from typing import Any, Mapping, Optional, Tuple

from validators.ids import split_strategy_param_name

from decision_engine.decision_config import NO_OPERAND_MARKER
from decision_engine.decision_model import ConditionTraceEntry
from decision_engine.errors import DecisionEvaluationError

# Исходы трёхзначной логики
TRUE = "TRUE"
FALSE = "FALSE"
INDETERMINATE = "INDETERMINATE"
NOT_EVALUATED = "NOT_EVALUATED"

# Причины неопределённости (закрытый словарь DECISION_REASON_CODES)
R_VALUE_MISSING = "CONDITION_VALUE_MISSING"
R_TYPE_MISMATCH = "CONDITION_TYPE_MISMATCH"
R_NON_FINITE = "CONDITION_NON_FINITE"
R_OPERAND_MISSING = "CONDITION_OPERAND_MISSING"
R_PRIOR_MISSING = "CONDITION_PRIOR_STATE_MISSING"
R_NOT_EVALUATED = "NOT_EVALUATED"

OPERATORS_REQUIRING_OPERAND = frozenset({
    "eq", "ne", "gt", "ge", "lt", "le", "crosses_above", "crosses_below"})
OPERATORS_FORBIDDING_OPERAND = frozenset({"is_true", "is_false"})
KNOWN_OPERATORS = OPERATORS_REQUIRING_OPERAND | OPERATORS_FORBIDDING_OPERAND

# Канонический маркер отсутствия операнда в condition_key (P-13.0)
CONDITION_KEY_OPERAND_NONE = NO_OPERAND_MARKER


def build_condition_key(condition: Mapping[str, Any],
                        output_name: str) -> Tuple[str, str, str, str, str]:
    """Канонический condition_key P-13.0 (ПОЛНЫЙ кортеж).

    (condition_id, instance_id, output_name, operator, operand_param)
    где operand_param — ИМЯ параметра-операнда; для операторов без
    операнда — канонический маркер NONE. Сокращённые ключи вида
    (instance_id, output_name, operator) ЗАПРЕЩЕНЫ."""
    operand_param = condition.get("operand_param")
    operand_component = (str(operand_param) if operand_param is not None
                         else CONDITION_KEY_OPERAND_NONE)
    return (
        str(condition["condition_id"]),
        str(condition["instance_id"]),
        str(output_name),
        str(condition["operator"]),
        operand_component,
    )


def and3(outcomes) -> str:
    """Клини AND: FALSE доминирует; иначе INDETERMINATE; иначе TRUE."""
    result = TRUE
    for outcome in outcomes:
        if outcome == FALSE:
            return FALSE
        if outcome == INDETERMINATE:
            result = INDETERMINATE
    return result


def or3(outcomes) -> str:
    """Клини OR: TRUE доминирует; иначе INDETERMINATE; иначе FALSE."""
    result = FALSE
    for outcome in outcomes:
        if outcome == TRUE:
            return TRUE
        if outcome == INDETERMINATE:
            result = INDETERMINATE
    return result


def is_valid_number(value: Any) -> bool:
    """Число int|float, НЕ bool (P-5); NaN/Infinity отклоняются."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(value)


def as_float(value: Any) -> float:
    """Явная нормализация int → float (P-5)."""
    return float(value)


class StateView:
    """Снимок состояния для ОДНОГО решения (P-13.10).

    Все вычисления одного решения читают prev-наблюдения через ОДИН
    view, привязанный к (runtime_instance_id, stream_epoch); обновления
    собираются движком и применяются после оценки (идемпотентно для
    полных дубликатов кортежа — P-13.9)."""

    __slots__ = ("_state", "_runtime_instance_id", "_stream_epoch")

    def __init__(self, state, runtime_instance_id: str,
                 stream_epoch: int) -> None:
        self._state = state
        self._runtime_instance_id = runtime_instance_id
        self._stream_epoch = stream_epoch

    def get_prev(self, condition_key: Tuple) -> Optional[Mapping[str, Any]]:
        return self._state.get_prev(
            self._runtime_instance_id, self._stream_epoch, condition_key)


class ConditionEvaluation:
    """Результат вычисления одного условия (трасса + обновление)."""

    __slots__ = ("entry", "outcome", "reason", "state_update")

    def __init__(self, entry: ConditionTraceEntry, outcome: str,
                 reason: Optional[str],
                 state_update: Optional[Mapping[str, Any]]) -> None:
        self.entry = entry
        self.outcome = outcome
        self.reason = reason
        self.state_update = state_update


class NodeResult:
    """Результат вычисления узла логики (условие или группа)."""

    __slots__ = ("outcome", "entries", "updates", "node_id", "node_type")

    def __init__(self, outcome: str,
                 entries: Tuple[ConditionTraceEntry, ...],
                 updates: Tuple[Mapping[str, Any], ...],
                 node_id: Optional[str] = None,
                 node_type: str = "condition") -> None:
        self.outcome = outcome
        self.entries = entries
        self.updates = updates
        self.node_id = node_id
        self.node_type = node_type


class ConditionEvaluator:
    """Чистый вычислитель условий и узлов логики (без собственного
    состояния; снимок DecisionState передаётся извне — P-13)."""

    def evaluate_condition(
        self, condition: Mapping[str, Any], *, output_name: str,
        block_outputs: Mapping[str, Any],
        normalized_params: Mapping[str, Any],
        prev_record: Optional[Mapping[str, Any]]) -> ConditionEvaluation:
        """Оценка одного условия по таблицам §6.1.2 / §6.5.

        prev_record — предыдущее наблюдение ТОГО ЖЕ условия по полному
        condition_key P-13.0 (None — первое наблюдение)."""
        condition_id = str(condition["condition_id"])
        instance_id = str(condition["instance_id"])
        operator = str(condition["operator"])
        operand_param = condition.get("operand_param")

        if operator not in KNOWN_OPERATORS:
            raise DecisionEvaluationError(
                f"условие {condition_id!r}: неизвестный оператор "
                f"{operator!r} (закрытый набор ConditionOperator H.2)")
        if operator in OPERATORS_REQUIRING_OPERAND and not operand_param:
            raise DecisionEvaluationError(
                f"условие {condition_id!r}: оператор {operator!r} "
                "обязан иметь operand_param (схема H.2)")
        if operator in OPERATORS_FORBIDDING_OPERAND and operand_param:
            raise DecisionEvaluationError(
                f"условие {condition_id!r}: оператору {operator!r} "
                "operand_param запрещён (схема H.2)")

        value = self._read_value(block_outputs, instance_id, output_name)
        operand = None
        if operator in OPERATORS_REQUIRING_OPERAND:
            operand = self._read_operand(normalized_params,
                                         str(operand_param))

        outcome, reason, update = self._apply_operator(
            operator, value, operand, prev_record)
        entry = ConditionTraceEntry(
            condition_id=condition_id,
            instance_id=instance_id,
            output_name=output_name,
            operator=operator,
            value=value,
            operand=operand,
            outcome=outcome,
            reason=reason,
        )
        return ConditionEvaluation(entry, outcome, reason, update)

    # --- чтение значения и операнда ---------------------------------------

    def _read_value(self, block_outputs: Mapping[str, Any],
                    instance_id: str, output_name: str) -> Any:
        """value = block_outputs[instance_id][output_name].

        Отсутствующий результат (None/нет ключа) не подменяется
        дефолтом → INDETERMINATE(VALUE_MISSING) на уровне оператора."""
        outputs = block_outputs.get(instance_id)
        if outputs is None:
            return None
        return outputs.get(output_name)

    def _read_operand(self, normalized_params: Mapping[str, Any],
                      operand_param: str) -> Any:
        """Операнд из normalized_params по имени (§6.7).

        Виды имён [ПРИНЯТО H.2]: параметр уровня definition или
        `<instance_id>.<param>` того же экземпляра; межэкземплярные
        ссылки уже отклонены H.2. split_strategy_param_name — принятый
        разбор union-имени (защита глубины: нестандартное имя
        отклоняется принятым валидатором)."""
        split_strategy_param_name(operand_param)
        if operand_param not in normalized_params:
            return None
        return normalized_params[operand_param]

    # --- пооператорная семантика (§6.1.2) ----------------------------------

    def _apply_operator(self, operator: str, value: Any, operand: Any,
                        prev_record: Optional[Mapping[str, Any]]) -> (
                Tuple[str, Optional[str], Optional[Mapping[str, Any]]]):
        """Возврат (outcome, reason, state_update).

        state_update — для каждого ВЫЧИСЛИМОГО наблюдения CROSSES_*:
        TRUE/FALSE, включая FALSE первого наблюдения (P-14/P-13.7); при
        INDETERMINATE — None (история сохраняется, P-13.7)."""
        if operator == "is_true":
            return self._bool_operator(value, expected=True)
        if operator == "is_false":
            return self._bool_operator(value, expected=False)
        if operator in ("eq", "ne"):
            return self._equality_operator(operator, value, operand)
        if operator in ("gt", "ge", "lt", "le"):
            return self._comparison_operator(operator, value, operand)
        if operator in ("crosses_above", "crosses_below"):
            return self._crosses_operator(operator, value, operand,
                                          prev_record)
        raise DecisionEvaluationError(
            f"оператор {operator!r} не покрыт семантикой §6.1.2")

    def _bool_operator(self, value: Any, *, expected: bool) -> (
            Tuple[str, Optional[str], None]):
        if value is None:
            return INDETERMINATE, R_VALUE_MISSING, None
        if not isinstance(value, bool):
            return INDETERMINATE, R_TYPE_MISMATCH, None
        outcome = TRUE if value is expected else FALSE
        return outcome, None, None

    def _equality_operator(self, operator: str, value: Any,
                           operand: Any) -> Tuple[str, Optional[str], None]:
        if value is None:
            return INDETERMINATE, R_VALUE_MISSING, None
        if operand is None:
            return INDETERMINATE, R_OPERAND_MISSING, None
        if isinstance(value, str) and isinstance(operand, str):
            equal = value == operand        # точное совпадение строк
        elif is_valid_number(value) and is_valid_number(operand):
            equal = as_float(value) == as_float(operand)
        else:
            # bool отвергается как нечисло (P-5); строка не сравнивается
            # с числом; прочие комбинации — типовая неопределённость
            return INDETERMINATE, R_TYPE_MISMATCH, None
        outcome = (equal if operator == "eq" else not equal)
        return (TRUE if outcome else FALSE), None, None

    def _comparison_operator(self, operator: str, value: Any,
                             operand: Any) -> Tuple[str, Optional[str], None]:
        if value is None:
            return INDETERMINATE, R_VALUE_MISSING, None
        if operand is None:
            return INDETERMINATE, R_OPERAND_MISSING, None
        if not is_valid_number(value):
            if isinstance(value, (int, float)):
                return INDETERMINATE, R_NON_FINITE, None
            return INDETERMINATE, R_TYPE_MISMATCH, None
        if not is_valid_number(operand):
            if isinstance(operand, (int, float)):
                return INDETERMINATE, R_NON_FINITE, None
            return INDETERMINATE, R_TYPE_MISMATCH, None
        v = as_float(value)
        o = as_float(operand)
        if operator == "gt":
            outcome = v > o
        elif operator == "ge":
            outcome = v >= o
        elif operator == "lt":
            outcome = v < o
        elif operator == "le":
            outcome = v <= o
        else:  # pragma: no cover — закрытый набор
            raise DecisionEvaluationError(
                f"оператор {operator!r} не покрыт")
        return (TRUE if outcome else FALSE), None, None

    def _crosses_operator(self, operator: str, value: Any, operand: Any,
                          prev_record: Optional[Mapping[str, Any]]) -> (
                Tuple[str, Optional[str], Optional[Mapping[str, Any]]]):
        """CROSSES_ABOVE: prev(v) <= prev(o) И v > o; CROSSES_BELOW:
        prev(v) >= prev(o) И v < o (§6.5).

        Первое наблюдение без истории → FALSE с маркером
        PRIOR_STATE_MISSING (P-14 — точная семантика предиката, не
        ошибка). Запись чужой/повреждённой истории не потребляется
        (fail-closed, P-13.5)."""
        if value is None:
            return INDETERMINATE, R_VALUE_MISSING, None
        if operand is None:
            return INDETERMINATE, R_OPERAND_MISSING, None
        if not is_valid_number(value):
            if isinstance(value, (int, float)):
                return INDETERMINATE, R_NON_FINITE, None
            return INDETERMINATE, R_TYPE_MISMATCH, None
        if not is_valid_number(operand):
            if isinstance(operand, (int, float)):
                return INDETERMINATE, R_NON_FINITE, None
            return INDETERMINATE, R_TYPE_MISMATCH, None

        v = as_float(value)
        o = as_float(operand)
        if prev_record is None or \
                not is_valid_number(prev_record.get("prev_value")) or \
                not is_valid_number(prev_record.get("prev_operand_value")):
            # Две точки нужны для пересечения; наблюдение фиксируется
            # (FALSE вычислим) — P-13.7
            return FALSE, R_PRIOR_MISSING, {
                "prev_value": value,
                "prev_operand_value": operand,
            }
        pv = as_float(prev_record["prev_value"])
        po = as_float(prev_record["prev_operand_value"])
        if operator == "crosses_above":
            outcome = pv <= po and v > o
        elif operator == "crosses_below":
            outcome = pv >= po and v < o
        else:  # pragma: no cover — закрытый набор
            raise DecisionEvaluationError(
                f"оператор {operator!r} не покрыт семантикой CROSSES")
        return (TRUE if outcome else FALSE), None, {
            "prev_value": value,
            "prev_operand_value": operand,
        }

    # --- узлы логики (рекурсивный обход в порядке определения, P-6) --------

    def evaluate_node(self, node: Mapping[str, Any], *,
                      resolved_outputs: Mapping[str, str],
                      block_outputs: Mapping[str, Any],
                      normalized_params: Mapping[str, Any],
                      state_view: Optional[StateView]) -> NodeResult:
        """Рекурсивная оценка узла: условие или группа AND/OR (§6.1.1).

        Short-circuit разрешён только там, где не меняет результат
        трёхзначной логики: AND останавливается на первом FALSE, OR —
        на первом TRUE; невычисленные листья помечаются NOT_EVALUATED
        (полнота trace сохраняется, P-6)."""
        if "group_id" in node:
            return self._evaluate_group(node,
                                        resolved_outputs=resolved_outputs,
                                        block_outputs=block_outputs,
                                        normalized_params=normalized_params,
                                        state_view=state_view)
        return self._evaluate_single(node,
                                     resolved_outputs=resolved_outputs,
                                     block_outputs=block_outputs,
                                     normalized_params=normalized_params,
                                     state_view=state_view)

    def _evaluate_single(self, node: Mapping[str, Any], *,
                         resolved_outputs: Mapping[str, str],
                         block_outputs: Mapping[str, Any],
                         normalized_params: Mapping[str, Any],
                         state_view: Optional[StateView]) -> NodeResult:
        condition_id = str(node["condition_id"])
        output_name = str(resolved_outputs[condition_id])
        condition_key = build_condition_key(node, output_name)
        prev_record = None
        if state_view is not None:
            prev_record = state_view.get_prev(condition_key)
        evaluation = self.evaluate_condition(
            node,
            output_name=output_name,
            block_outputs=block_outputs,
            normalized_params=normalized_params,
            prev_record=prev_record,
        )
        updates = ()
        if evaluation.state_update is not None:
            updates = (dict(evaluation.state_update,
                            condition_key=condition_key),)
        return NodeResult(
            outcome=evaluation.outcome,
            entries=(evaluation.entry,),
            updates=updates,
            node_id=condition_id,
            node_type="condition",
        )

    def _evaluate_group(self, node: Mapping[str, Any], *,
                        resolved_outputs: Mapping[str, str],
                        block_outputs: Mapping[str, Any],
                        normalized_params: Mapping[str, Any],
                        state_view: Optional[StateView]) -> NodeResult:
        group_type = str(node.get("type"))
        if group_type not in ("and", "or"):
            raise DecisionEvaluationError(
                f"группа {node.get('group_id')!r}: неизвестный тип "
                f"{group_type!r} (схема H.2: and|or)")
        children = list(node.get("children") or [])
        if not children:
            raise DecisionEvaluationError(
                f"группа {node.get('group_id')!r} без детей (схема H.2)")
        entries: list = []
        updates: list = []
        outcomes: list = []
        short_circuit_on = FALSE if group_type == "and" else TRUE
        for index, child in enumerate(children):
            child_result = self.evaluate_node(
                child,
                resolved_outputs=resolved_outputs,
                block_outputs=block_outputs,
                normalized_params=normalized_params,
                state_view=state_view,
            )
            entries.extend(child_result.entries)
            updates.extend(child_result.updates)
            outcomes.append(child_result.outcome)
            if child_result.outcome == short_circuit_on and \
                    index < len(children) - 1:
                # Результат группы уже определён доминирующим значением;
                # невычисленные листья помечаются NOT_EVALUATED (P-6)
                for rest in children[index + 1:]:
                    entries.extend(self._not_evaluated_entries(
                        rest, resolved_outputs))
                break
        outcome = and3(outcomes) if group_type == "and" else or3(outcomes)
        return NodeResult(
            outcome=outcome,
            entries=tuple(entries),
            updates=tuple(updates),
            node_id=str(node.get("group_id")),
            node_type="group",
        )

    def _not_evaluated_entries(self, node: Mapping[str, Any],
                               resolved_outputs: Mapping[str, str]) -> (
            Tuple[ConditionTraceEntry, ...]):
        """NOT_EVALUATED-записи trace для невычисленного узла (P-6):
        группы раскрываются до листьев-условий."""
        if "group_id" in node:
            entries: list = []
            for child in (node.get("children") or []):
                entries.extend(self._not_evaluated_entries(
                    child, resolved_outputs))
            return tuple(entries)
        condition_id = str(node["condition_id"])
        return (ConditionTraceEntry(
            condition_id=condition_id,
            instance_id=str(node["instance_id"]),
            output_name=str(resolved_outputs.get(condition_id, "-")),
            operator=str(node.get("operator", "")),
            value=None,
            operand=None,
            outcome=NOT_EVALUATED,
            reason=R_NOT_EVALUATED,
        ),)
