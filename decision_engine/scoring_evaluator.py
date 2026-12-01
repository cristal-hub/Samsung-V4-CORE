# decision_engine/scoring_evaluator.py
# SAMSUNG V4 — STAGE H.6.1. Decision Engine. Scoring-вычислитель
# (P-9/P-10, Q-1) — семантика §6.4.
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Группа = конъюнкция условий (Kleene); score = Σ weight × group_value
# в ПОРЯДКЕ ОПРЕДЕЛЕНИЯ; INDETERMINATE-группа останавливает scoring
# (воздержание); вес — из normalized_params (int|float, не bool,
# конечен, >= 0 — повторная проверка как защита глубины; единственная
# система валидации профилей — принятый validate_profile); порог — из
# normalized_params по имени scoring_threshold_param (Q-1: проверен
# при конструировании; повторная проверка — защита глубины). Никаких
# скрытых порогов и весов по умолчанию.

from __future__ import annotations

import math
from typing import Any, List, Mapping, Optional, Tuple

from decision_engine.condition_evaluator import (
    FALSE,
    INDETERMINATE,
    TRUE,
    ConditionEvaluator,
    StateView,
    is_valid_number,
)
from decision_engine.logic_evaluator import ScoringResult
from decision_engine.errors import DecisionEvaluationError


class ScoringEvaluator:
    """Scoring: конъюнкции групп + Σ weight×fire + порог Q-1."""

    def __init__(self, condition_evaluator: ConditionEvaluator,
                 threshold_param: Optional[str]) -> None:
        # threshold_param может быть None, когда scoring_groups в
        # definition отсутствуют (гейт не используется); при ВЫЗОВЕ
        # evaluate без имени порога — DecisionEvaluationError (Q-1:
        # порог задаётся явно в конфигурации)
        self._conditions = condition_evaluator
        self._threshold_param = threshold_param

    def evaluate(self, scoring_groups, *, resolved_outputs: Mapping[str, str],
                 block_outputs: Mapping[str, Any],
                 normalized_params: Mapping[str, Any],
                 state_view: Optional[StateView],
                 threshold_value: Optional[float]) -> ScoringResult:
        if not self._threshold_param:
            raise DecisionEvaluationError(
                "ScoringEvaluator вызван без scoring_threshold_param "
                "(Q-1: порог задаётся явно в конфигурации)")
        trace: List = []
        updates: List = []
        score = 0.0
        computed_any = False
        groups_fired: List[Mapping[str, Any]] = []

        for index, group in enumerate(scoring_groups):
            group_id = str(group.get("group_id"))
            weight_param = str(group.get("weight_param"))
            weight = self._read_weight(normalized_params, weight_param,
                                       group_id)
            # Конъюнкция условий группы (P-9.1): FALSE доминирует;
            # short-circuit — через evaluate_node групп (условия
            # объединяются неявной AND-группой в порядке определения)
            group_outcome = TRUE
            for condition in (group.get("conditions") or []):
                node_result = self._conditions.evaluate_node(
                    condition,
                    resolved_outputs=resolved_outputs,
                    block_outputs=block_outputs,
                    normalized_params=normalized_params,
                    state_view=state_view)
                trace.extend(node_result.entries)
                updates.extend(node_result.updates)
                if node_result.outcome == FALSE:
                    group_outcome = FALSE
                    break
                if node_result.outcome == INDETERMINATE:
                    group_outcome = INDETERMINATE
            if group_outcome == INDETERMINATE:
                # Воздержание вместо догадки (P-9.1): scoring
                # останавливается, score не вычисляется (D-05);
                # оставшиеся группы — не вычислены
                return ScoringResult(
                    status=INDETERMINATE, passed=False, score=None,
                    threshold=self._read_threshold(normalized_params,
                                                   threshold_value),
                    trace=tuple(trace), updates=tuple(updates))
            group_value = 1.0 if group_outcome == TRUE else 0.0
            score += weight * group_value
            computed_any = True
            groups_fired.append({
                "group_id": group_id,
                "weight_param": weight_param,
                "weight": weight,
                "group_value": group_value,
                "position": index + 1,
            })

        threshold = self._read_threshold(normalized_params, threshold_value)
        if not computed_any:
            raise DecisionEvaluationError(
                "scoring_groups без групп (схема H.2 требует 1..8)")
        passed = score >= threshold
        return ScoringResult(
            status=(TRUE if passed else FALSE),
            passed=passed,
            score=score,
            threshold=threshold,
            trace=tuple(trace),
            updates=tuple(updates),
        )

    # --- вес и порог (защита глубины; единственная нормализация — H.2) ----

    def _read_weight(self, normalized_params: Mapping[str, Any],
                     weight_param: str, group_id: str) -> float:
        if weight_param not in normalized_params:
            raise DecisionEvaluationError(
                f"scoring-группа {group_id!r}: вес {weight_param!r} "
                "отсутствует в normalized_params (после validate_profile "
                "required-вес присутствует; защита глубины)")
        weight = normalized_params[weight_param]
        if not is_valid_number(weight):
            raise DecisionEvaluationError(
                f"scoring-группа {group_id!r}: вес {weight_param!r}="
                f"{weight!r} не является конечным числом int|float "
                "(bool не допускается; защита глубины)")
        value = float(weight)
        if value < 0.0:
            raise DecisionEvaluationError(
                f"scoring-группа {group_id!r}: отрицательный вес "
                f"{value!r} (веса неотрицательны [ПРИНЯТО H.2]; защита "
                "глубины)")
        return value

    def _read_threshold(self, normalized_params: Mapping[str, Any],
                        threshold_value: Optional[float]) -> float:
        if threshold_value is None:
            raise DecisionEvaluationError(
                f"порог scoring по имени {self._threshold_param!r} не "
                "вычислен (Q-1: проверка при конструировании; защита "
                "глубины)")
        if not is_valid_number(threshold_value):
            raise DecisionEvaluationError(
                f"порог scoring {self._threshold_param!r}="
                f"{threshold_value!r} не является конечным числом "
                "(защита глубины)")
        return float(threshold_value)
