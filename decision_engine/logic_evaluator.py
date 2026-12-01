# decision_engine/logic_evaluator.py
# SAMSUNG V4 — STAGE H.6.1. Decision Engine. Логические вычислители
# entry (P-7/P-8) и exit (P-15/P-16, Q-4, Q-7).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# EntryLogicEvaluator: порядок гейтов неизменен mandatory → veto →
# scoring (P-10; scoring вычисляется только при полном проходе
# mandatory и veto без TRUE). mandatory — AND всех узлов; veto — OR
# всех узлов; INDETERMINATE в veto — воздержание [ЗАФИКСИРОВАНО Q-2] с
# сохранением диагностики.
#
# ExitLogicEvaluator: все применимые правила; предикат — достоверный
# bool-true привязанного выхода (P-15); порядок (priority asc, rule_id
# лексикографически asc) [ЗАФИКСИРОВАНО Q-4]; полное сохранение
# сработавших правил; EXIT_REJECTED только при полном достоверном
# вычислении [ЗАФИКСИРОВАНО Q-7].

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Tuple

from decision_engine.condition_evaluator import (
    FALSE,
    INDETERMINATE,
    NOT_EVALUATED,
    TRUE,
    ConditionEvaluator,
    NodeResult,
    and3,
    or3,
)
from decision_engine.decision_model import (
    ConditionTraceEntry,
    DecisionReason,
    EntryPartStatus,
    ExitPartStatus,
    FiredRule,
)
from decision_engine.errors import DecisionEvaluationError

# Коды причин (закрытый словарь DECISION_REASON_CODES)
R_MANDATORY_NOT_TRUE = "MANDATORY_NOT_TRUE"
R_VETO_TRUE = "VETO_TRUE"
R_SCORE_BELOW = "SCORE_BELOW_THRESHOLD"
R_ENTRY_INDETERMINATE = "ENTRY_INDETERMINATE"
R_ENTRY_GATES_PASSED = "ENTRY_GATES_PASSED"
R_EXIT_RULE_FIRED = "EXIT_RULE_FIRED"
R_EXIT_NO_RULE_FIRED = "EXIT_NO_RULE_FIRED"
R_EXIT_INDETERMINATE = "EXIT_INDETERMINATE"
R_EXIT_VALUE_MISSING = "EXIT_VALUE_MISSING"
R_EXIT_TYPE_MISMATCH = "EXIT_TYPE_MISMATCH"
R_NOT_EVALUATED = "NOT_EVALUATED"

GATE_NOT_EVALUATED = "NOT_EVALUATED"
GATE_PASSED = "PASSED"
GATE_BLOCKED = "BLOCKED"
GATE_INDETERMINATE = "INDETERMINATE"
GATE_TRIGGERED = "TRIGGERED"       # veto: есть TRUE (блокирует)
GATE_CLEAR = "CLEAR"               # veto: все FALSE (не блокирует)


@dataclass(frozen=True)
class EntryEvaluation:
    """Итог entry-гейтов: статус части, причины, score/threshold,
    погейт-статусы (диагностика B-08/C-07)."""

    status: str                                  # EntryPartStatus.value
    reasons: Tuple[DecisionReason, ...]
    trace: Tuple[ConditionTraceEntry, ...]
    state_updates: Tuple[Mapping[str, Any], ...]
    score: Optional[float] = None
    threshold: Optional[float] = None
    gate_statuses: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class ScoringResult:
    """Результат scoring-гейта (P-9)."""

    status: str                       # TRUE (пройден) | FALSE | INDETERMINATE
    passed: bool
    score: Optional[float]
    threshold: Optional[float]
    trace: Tuple[ConditionTraceEntry, ...] = ()
    updates: Tuple[Mapping[str, Any], ...] = ()


class EntryLogicEvaluator:
    """Обход mandatory → veto → scoring в фиксированном порядке (P-10)."""

    def __init__(self, condition_evaluator: ConditionEvaluator,
                 scoring_evaluator) -> None:
        self._conditions = condition_evaluator
        self._scoring = scoring_evaluator

    def evaluate(self, entry_logic: Optional[Mapping[str, Any]], *,
                 resolved_outputs: Mapping[str, str],
                 block_outputs: Mapping[str, Any],
                 normalized_params: Mapping[str, Any],
                 state_view, threshold_value: Optional[float]) -> (
            EntryEvaluation):
        trace: List[ConditionTraceEntry] = []
        updates: List[Mapping[str, Any]] = []
        gates: Dict = {}

        if not entry_logic:
            # Секция entry_logic в definition отсутствует целиком →
            # entry-гейт не оценивался (симметрично F-09 для exit);
            # решение определяется exit-частью
            return EntryEvaluation(
                status=EntryPartStatus.NOT_EVALUATED.value,
                reasons=(DecisionReason(code=R_NOT_EVALUATED),),
                trace=(),
                state_updates=(),
                gate_statuses={"mandatory": GATE_NOT_EVALUATED,
                               "veto": GATE_NOT_EVALUATED,
                               "scoring": GATE_NOT_EVALUATED})

        mandatory = entry_logic.get("mandatory")
        veto = entry_logic.get("veto") if entry_logic else None
        scoring_groups = (entry_logic.get("scoring_groups")
                          if entry_logic else None)

        # --- гейт 1: mandatory (AND всех узлов, P-7) -----------------------
        if mandatory:
            outcome, nodes_trace, nodes_updates, blocking_node = (
                self._evaluate_conjunction(
                    mandatory,
                    resolved_outputs=resolved_outputs,
                    block_outputs=block_outputs,
                    normalized_params=normalized_params,
                    state_view=state_view))
            trace.extend(nodes_trace)
            updates.extend(nodes_updates)
            if outcome == FALSE:
                gates["mandatory"] = GATE_BLOCKED
                # Fail-fast: veto не оценивается, но его узлы фиксируются
                # в trace как NOT_EVALUATED (C-04, полнота диагностики)
                for node in (veto or []):
                    trace.extend(self._conditions._not_evaluated_entries(
                        node, resolved_outputs))
                return self._finish(
                    EntryPartStatus.BLOCKED.value,
                    (DecisionReason(code=R_MANDATORY_NOT_TRUE,
                                    node_id=blocking_node),),
                    trace, updates, gates, scoring_groups,
                    resolved_outputs)
            if outcome == INDETERMINATE:
                gates["mandatory"] = GATE_INDETERMINATE
                gates["veto"] = (
                    self._evaluate_veto_status(
                        veto,
                        resolved_outputs=resolved_outputs,
                        block_outputs=block_outputs,
                        normalized_params=normalized_params,
                        state_view=state_view,
                        trace=trace,
                        updates=updates)
                    if veto else GATE_NOT_EVALUATED)
                gates["scoring"] = GATE_NOT_EVALUATED
                trace.extend(self._not_evaluated_scoring(
                    scoring_groups, resolved_outputs))
                return self._finish(
                    EntryPartStatus.INDETERMINATE.value,
                    (DecisionReason(code=R_ENTRY_INDETERMINATE),),
                    trace, updates, gates, scoring_groups,
                    resolved_outputs, score=None, threshold=None)
            gates["mandatory"] = GATE_PASSED
        else:
            # Секция отсутствует → конъюнкция над пустым множеством =
            # TRUE (гейт не участвует в фильтре, P-7); помечается
            # NOT_EVALUATED (B-08)
            gates["mandatory"] = GATE_NOT_EVALUATED

        # --- гейт 2: veto (OR всех узлов, P-8, Q-2) ------------------------
        if veto:
            veto_status, veto_reasons = self._evaluate_veto(
                veto,
                resolved_outputs=resolved_outputs,
                block_outputs=block_outputs,
                normalized_params=normalized_params,
                state_view=state_view,
                trace=trace,
                updates=updates)
            gates["veto"] = veto_status
            if veto_status == GATE_TRIGGERED:
                # Вето-блокировка: scoring не оценивается (до scoring
                # не доходит, P-10); узлы scoring — NOT_EVALUATED
                gates["scoring"] = GATE_NOT_EVALUATED
                trace.extend(self._not_evaluated_scoring(
                    scoring_groups, resolved_outputs))
                return self._finish(
                    EntryPartStatus.BLOCKED.value, veto_reasons,
                    trace, updates, gates, scoring_groups,
                    resolved_outputs)
            if veto_status == GATE_INDETERMINATE:
                # Q-2: воздержание — не блокирует и не разрешает;
                # диагностика неопределённого veto сохраняется (C-09)
                gates["scoring"] = GATE_NOT_EVALUATED
                trace.extend(self._not_evaluated_scoring(
                    scoring_groups, resolved_outputs))
                return self._finish(
                    EntryPartStatus.INDETERMINATE.value,
                    (DecisionReason(code=R_ENTRY_INDETERMINATE),),
                    trace, updates, gates, scoring_groups,
                    resolved_outputs)
            # GATE_CLEAR — не блокирует
        else:
            gates["veto"] = GATE_NOT_EVALUATED

        # --- гейт 3: scoring (P-9; только при полном проходе) ---------------
        if not scoring_groups:
            # Секция отсутствует → гейт отсутствует (P-10); вход
            # разрешён остальными гейтами (score не вычисляется)
            gates["scoring"] = GATE_NOT_EVALUATED
            return self._finish(
                EntryPartStatus.PASSED.value,
                (DecisionReason(code=R_ENTRY_GATES_PASSED),),
                trace, updates, gates, scoring_groups, resolved_outputs)
        scoring_result = self._scoring.evaluate(
            scoring_groups,
            resolved_outputs=resolved_outputs,
            block_outputs=block_outputs,
            normalized_params=normalized_params,
            state_view=state_view,
            threshold_value=threshold_value)
        trace.extend(scoring_result.trace)
        updates.extend(scoring_result.updates)
        gates["scoring"] = (
            GATE_INDETERMINATE
            if scoring_result.status == INDETERMINATE
            else (GATE_PASSED if scoring_result.passed else GATE_BLOCKED))
        if scoring_result.status == INDETERMINATE:
            return self._finish(
                EntryPartStatus.INDETERMINATE.value,
                (DecisionReason(code=R_ENTRY_INDETERMINATE),),
                trace, updates, gates, scoring_groups, resolved_outputs,
                score=None, threshold=scoring_result.threshold)
        if scoring_result.passed:
            return self._finish(
                EntryPartStatus.PASSED.value,
                (DecisionReason(code=R_ENTRY_GATES_PASSED),),
                trace, updates, gates, scoring_groups, resolved_outputs,
                score=scoring_result.score,
                threshold=scoring_result.threshold)
        return self._finish(
            EntryPartStatus.BLOCKED.value,
            (DecisionReason(code=R_SCORE_BELOW),),
            trace, updates, gates, scoring_groups, resolved_outputs,
            score=scoring_result.score, threshold=scoring_result.threshold)

    # --- служебные ---------------------------------------------------------

    def _finish(self, status, reasons, trace, updates, gates,
                scoring_groups, resolved_outputs, *, score=None,
                threshold=None) -> EntryEvaluation:
        if "scoring" not in gates:
            gates["scoring"] = GATE_NOT_EVALUATED
            trace = list(trace)
            trace.extend(self._not_evaluated_scoring(
                scoring_groups, resolved_outputs))
        return EntryEvaluation(
            status=status,
            reasons=tuple(reasons),
            trace=tuple(trace),
            state_updates=tuple(updates),
            score=score,
            threshold=threshold,
            gate_statuses=dict(gates),
        )

    def _evaluate_veto(self, veto, *, resolved_outputs, block_outputs,
                       normalized_params, state_view, trace,
                       updates) -> Tuple[str, Tuple[DecisionReason, ...]]:
        """OR по узлам veto; short-circuit после первого TRUE разрешён
        с пометкой остальных (P-8); TRUE-узлы собираются полностью."""
        veto_true_nodes: List[str] = []
        outcomes: List[str] = []
        for index, node in enumerate(veto):
            node_result: NodeResult = self._conditions.evaluate_node(
                node,
                resolved_outputs=resolved_outputs,
                block_outputs=block_outputs,
                normalized_params=normalized_params,
                state_view=state_view)
            trace.extend(node_result.entries)
            updates.extend(node_result.updates)
            outcomes.append(node_result.outcome)
            if node_result.outcome == TRUE:
                veto_true_nodes.append(node_result.node_id)
            if node_result.outcome == TRUE and index < len(veto) - 1:
                for rest in veto[index + 1:]:
                    trace.extend(self._conditions._not_evaluated_entries(
                        rest, resolved_outputs))
                break
        if veto_true_nodes:
            return GATE_TRIGGERED, tuple(
                DecisionReason(code=R_VETO_TRUE, node_id=node_id)
                for node_id in veto_true_nodes)
        outcome = or3(outcomes)
        if outcome == INDETERMINATE:
            return GATE_INDETERMINATE, (DecisionReason(
                code=R_ENTRY_INDETERMINATE),)
        return GATE_CLEAR, ()

    def _evaluate_veto_status(self, veto, resolved_outputs, block_outputs,
                              normalized_params, state_view, trace,
                              updates) -> str:
        status, _reasons = self._evaluate_veto(
            veto, resolved_outputs=resolved_outputs,
            block_outputs=block_outputs,
            normalized_params=normalized_params, state_view=state_view,
            trace=trace, updates=updates)
        if status == GATE_TRIGGERED:
            return GATE_BLOCKED
        return status

    def _evaluate_conjunction(self, nodes, *, resolved_outputs,
                              block_outputs, normalized_params,
                              state_view) -> Tuple[str, list, list,
                                                   Optional[str]]:
        """AND по узлам верхнего уровня mandatory с short-circuit на
        первом FALSE (P-6, B-09): невычисленные узлы — NOT_EVALUATED."""
        trace: List[ConditionTraceEntry] = []
        updates: List[Mapping[str, Any]] = []
        outcomes: List[str] = []
        blocking_node: Optional[str] = None
        for index, node in enumerate(nodes):
            node_result: NodeResult = self._conditions.evaluate_node(
                node,
                resolved_outputs=resolved_outputs,
                block_outputs=block_outputs,
                normalized_params=normalized_params,
                state_view=state_view)
            trace.extend(node_result.entries)
            updates.extend(node_result.updates)
            outcomes.append(node_result.outcome)
            if node_result.outcome == FALSE:
                blocking_node = node_result.node_id
                for rest in nodes[index + 1:]:
                    trace.extend(self._conditions._not_evaluated_entries(
                        rest, resolved_outputs))
                break
        return and3(outcomes), trace, updates, blocking_node

    def _not_evaluated_scoring(self, scoring_groups, resolved_outputs) -> (
            List[ConditionTraceEntry]):
        if not scoring_groups:
            return []
        entries: List[ConditionTraceEntry] = []
        for group in scoring_groups:
            for condition in (group.get("conditions") or []):
                entries.extend(self._conditions._not_evaluated_entries(
                    condition, resolved_outputs))
        return entries


@dataclass(frozen=True)
class ExitEvaluation:
    """Результат exit-гейта (P-16, Q-4, Q-7)."""

    status: str                                   # ExitPartStatus.value
    reasons: Tuple[DecisionReason, ...]
    fired_rules: Tuple[FiredRule, ...] = ()
    primary_rule: Optional[FiredRule] = None
    trace: Tuple[Mapping[str, Any], ...] = field(default=())


class ExitLogicEvaluator:
    """Вычисление всех применимых exit-правил (P-15/P-16)."""

    def evaluate(self, exit_logic: Optional[Mapping[str, Any]], *,
                 resolved_rule_outputs: Mapping[str, str],
                 block_outputs: Mapping[str, Any]) -> ExitEvaluation:
        if not exit_logic:
            return ExitEvaluation(
                status=ExitPartStatus.NOT_EVALUATED.value,
                reasons=(DecisionReason(code=R_NOT_EVALUATED),))
        rules = list(exit_logic.get("rules") or [])
        if not rules:
            raise DecisionEvaluationError(
                "exit_logic.rules пуст (схема H.2 требует 1..N правил)")
        ordered = sorted(
            rules,
            key=lambda rule: (int(rule["priority"]), str(rule["rule_id"])))
        # position — позиция правила в ОПРЕДЕЛЕНИИ (1-based, P-16.5)
        definition_positions = {str(rule["rule_id"]): index + 1
                                for index, rule in enumerate(rules)}

        fired: List[FiredRule] = []
        reasons: List[DecisionReason] = []
        indeterminate = False
        trace: List[Mapping[str, Any]] = []
        for position_zero, rule in enumerate(ordered):
            rule_id = str(rule["rule_id"])
            instance_id = str(rule["instance_id"])
            priority = int(rule["priority"])
            position = definition_positions[rule_id]
            output_name = str(resolved_rule_outputs[rule_id])
            outputs = block_outputs.get(instance_id)
            value = None if outputs is None else outputs.get(output_name)
            if value is None:
                # Отсутствующий результат — не сигнал (P-16.4)
                indeterminate = True
                reasons.append(DecisionReason(
                    code=R_EXIT_VALUE_MISSING, node_id=rule_id))
                trace.append({
                    "rule_id": rule_id, "instance_id": instance_id,
                    "output_name": output_name, "priority": priority,
                    "position": position, "value": None,
                    "outcome": INDETERMINATE,
                    "reason": R_EXIT_VALUE_MISSING,
                })
                continue
            if not isinstance(value, bool):
                # Не-bool — типовая неопределённость; недостоверные
                # данные не превращаются в срабатывание (P-15/P-16.4)
                indeterminate = True
                reasons.append(DecisionReason(
                    code=R_EXIT_TYPE_MISMATCH, node_id=rule_id))
                trace.append({
                    "rule_id": rule_id, "instance_id": instance_id,
                    "output_name": output_name, "priority": priority,
                    "position": position,
                    "value": value if isinstance(value, (int, float, str))
                    else str(value),
                    "outcome": INDETERMINATE,
                    "reason": R_EXIT_TYPE_MISMATCH,
                })
                continue
            if value is True:
                fired.append(FiredRule(
                    rule_id=rule_id, instance_id=instance_id,
                    output_name=output_name, priority=priority,
                    position=position))
                trace.append({
                    "rule_id": rule_id, "instance_id": instance_id,
                    "output_name": output_name, "priority": priority,
                    "position": position, "value": True,
                    "outcome": TRUE, "reason": R_EXIT_RULE_FIRED,
                })
            else:
                trace.append({
                    "rule_id": rule_id, "instance_id": instance_id,
                    "output_name": output_name, "priority": priority,
                    "position": position, "value": False,
                    "outcome": FALSE, "reason": None,
                })

        if fired:
            primary = fired[0]   # порядок уже (priority asc, rule_id asc)
            return ExitEvaluation(
                status=ExitPartStatus.FIRED.value,
                reasons=(DecisionReason(code=R_EXIT_RULE_FIRED),),
                fired_rules=tuple(fired),
                primary_rule=primary,
                trace=tuple(trace),
            )
        if indeterminate:
            # Q-7: нельзя выдавать EXIT_REJECTED, как будто все условия
            # достоверно оценены (F-12)
            return ExitEvaluation(
                status=ExitPartStatus.INDETERMINATE.value,
                reasons=(DecisionReason(code=R_EXIT_INDETERMINATE),),
                trace=tuple(trace),
            )
        # Все правила достоверно оценены (False), ни одно не сработало
        return ExitEvaluation(
            status=ExitPartStatus.NOT_FIRED.value,
            reasons=(DecisionReason(code=R_EXIT_NO_RULE_FIRED),),
            trace=tuple(trace),
        )
