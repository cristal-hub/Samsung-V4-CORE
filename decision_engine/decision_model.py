# decision_engine/decision_model.py
# SAMSUNG V4 — STAGE H.6.1. Decision Engine. Модель результата (P-29).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Закрытая таксономия решений — ровно шесть значений [ЗАФИКСИРОВАНО
# Q-6]: ENTRY_APPROVED/EXIT_APPROVED/HOLD не вводятся. Закрытый словарь
# DECISION_REASON_CODES и закрытые наборы причин по категориям взяты
# без изменений из архитектуры §3.1–3.2. Нарушение набора при сборке
# результата — отказ создания (fail-closed: частично валидный результат
# не существует).
#
# Все объекты deep-frozen (прецедент H.2/H.3 [ФАКТ]);
# decision_sha256 — canonical_sha256 канонического payload БЕЗ
# системного времени (примитив H.2 validators/canonical.py).

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional, Tuple

from validators.canonical import canonical_sha256
from validators.immutability import deep_freeze, jsonable_copy

from decision_engine.errors import DecisionEngineError


class DecisionResultError(DecisionEngineError):
    """Сборка DecisionResult нарушает инварианты (fail-closed, P-29).

    Внутренняя ошибка модели (не вычислителя): некорректная комбинация
    decision/reason_code/частей результата.
    """


class DecisionKind(str, enum.Enum):
    """Закрытая таксономия решений [ЗАФИКСИРОВАНО Q-6]: 6 значений."""

    NO_DECISION = "NO_DECISION"
    ENTRY_CANDIDATE = "ENTRY_CANDIDATE"
    ENTRY_REJECTED = "ENTRY_REJECTED"
    EXIT_CANDIDATE = "EXIT_CANDIDATE"
    EXIT_REJECTED = "EXIT_REJECTED"
    DECISION_ERROR = "DECISION_ERROR"


class EntryPartStatus(str, enum.Enum):
    """Статус entry-части результата (ТЗ §3.2)."""

    PASSED = "PASSED"
    BLOCKED = "BLOCKED"
    INDETERMINATE = "INDETERMINATE"
    NOT_EVALUATED = "NOT_EVALUATED"


class ExitPartStatus(str, enum.Enum):
    """Статус exit-части результата (ТЗ §3.2)."""

    FIRED = "FIRED"
    NOT_FIRED = "NOT_FIRED"
    INDETERMINATE = "INDETERMINATE"
    NOT_EVALUATED = "NOT_EVALUATED"


class ConditionOutcome(str, enum.Enum):
    """Исход вычисления условия/узла (трёхзначная логика, P-3)."""

    TRUE = "TRUE"
    FALSE = "FALSE"
    INDETERMINATE = "INDETERMINATE"
    NOT_EVALUATED = "NOT_EVALUATED"


# --- закрытый словарь причин (ТЗ §3.2; ред. H.6.0.1) ------------------------

DECISION_REASON_CODES: frozenset = frozenset({
    "ENTRY_GATES_PASSED",
    "MANDATORY_NOT_TRUE",
    "VETO_TRUE",
    "SCORE_BELOW_THRESHOLD",
    "ENTRY_INDETERMINATE",
    "EXIT_RULE_FIRED",
    "EXIT_NO_RULE_FIRED",
    "EXIT_INDETERMINATE",
    "EXIT_VALUE_MISSING",
    "EXIT_TYPE_MISMATCH",
    "CONDITION_VALUE_MISSING",
    "CONDITION_TYPE_MISMATCH",
    "CONDITION_NON_FINITE",
    "CONDITION_OPERAND_MISSING",
    "CONDITION_PRIOR_STATE_MISSING",
    "NOT_EVALUATED",
    "SESSION_BOUNDARY",
    "CADENCE_NOT_SELECTED",
    "DECISION_INTERNAL_ERROR",
    "DECISION_INPUT_INVALID",
})

# Закрытые наборы reason_code по категориям [ЗАФИКСИРОВАНО Q-6]
# (модульный константный словарь; не мутируется).
CATEGORY_REASON_SETS: Mapping[str, frozenset] = {
    DecisionKind.ENTRY_CANDIDATE.value: frozenset({"ENTRY_GATES_PASSED"}),
    DecisionKind.ENTRY_REJECTED.value: frozenset({
        "MANDATORY_NOT_TRUE", "VETO_TRUE", "SCORE_BELOW_THRESHOLD"}),
    DecisionKind.EXIT_CANDIDATE.value: frozenset({"EXIT_RULE_FIRED"}),
    DecisionKind.EXIT_REJECTED.value: frozenset({"EXIT_NO_RULE_FIRED"}),
    DecisionKind.NO_DECISION.value: frozenset({
        "ENTRY_INDETERMINATE", "EXIT_INDETERMINATE", "NOT_EVALUATED",
        "SESSION_BOUNDARY", "CADENCE_NOT_SELECTED"}),
    DecisionKind.DECISION_ERROR.value: frozenset({
        "DECISION_INTERNAL_ERROR", "DECISION_INPUT_INVALID"}),
}

# Категории, требующие РОВНО ОДНОЙ причины (закрытый набор Q-6).
SINGLE_REASON_CATEGORIES: frozenset = frozenset({
    DecisionKind.ENTRY_CANDIDATE.value,
    DecisionKind.EXIT_CANDIDATE.value,
    DecisionKind.EXIT_REJECTED.value,
})

_REASON_ENTRY_CANDIDATE = "ENTRY_GATES_PASSED"
_REASON_EXIT_CANDIDATE = "EXIT_RULE_FIRED"
_REASON_EXIT_REJECTED = "EXIT_NO_RULE_FIRED"


@dataclass(frozen=True)
class DecisionReason:
    """Машиночитаемая причина: код закрытого словаря + узел (P-8/P-26).

    Без свободного текста в машиночитаемых полях; node_id —
    condition_id/group_id/rule_id или None (агрегированная причина).
    """

    code: str
    node_id: Optional[str] = None

    def __post_init__(self) -> None:
        if not isinstance(self.code, str) or not self.code:
            raise DecisionResultError(
                "DecisionReason.code обязан быть непустой строкой")
        if self.node_id is not None and (
                not isinstance(self.node_id, str) or not self.node_id):
            raise DecisionResultError(
                "DecisionReason.node_id обязан быть строкой или None")

    def as_dict(self) -> Mapping[str, Any]:
        return {"code": self.code, "node_id": self.node_id}

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, Any]) -> "DecisionReason":
        return cls(code=mapping["code"], node_id=mapping.get("node_id"))


@dataclass(frozen=True)
class ConditionTraceEntry:
    """Запись трассы условия (ТЗ §3.2 conditions_trace)."""

    condition_id: str
    instance_id: str
    output_name: str
    operator: str
    value: Any
    operand: Any
    outcome: str                 # TRUE | FALSE | INDETERMINATE | NOT_EVALUATED
    reason: Optional[str]        # код закрытого словаря или None

    def as_dict(self) -> Mapping[str, Any]:
        return {
            "condition_id": self.condition_id,
            "instance_id": self.instance_id,
            "output_name": self.output_name,
            "operator": self.operator,
            "value": jsonable_copy(self.value),
            "operand": jsonable_copy(self.operand),
            "outcome": self.outcome,
            "reason": self.reason,
        }


@dataclass(frozen=True)
class FiredRule:
    """Сработавшее exit-правило (P-16.5); position — позиция в definition (с 1)."""

    rule_id: str
    instance_id: str
    output_name: str
    priority: int
    position: int

    def as_dict(self) -> Mapping[str, Any]:
        return {
            "rule_id": self.rule_id,
            "instance_id": self.instance_id,
            "output_name": self.output_name,
            "priority": self.priority,
            "position": self.position,
        }


@dataclass(frozen=True)
class EntryDecisionPart:
    """Entry-часть результата: статус + причины (ТЗ §3.2)."""

    status: str                  # EntryPartStatus.value
    reasons: Tuple[DecisionReason, ...] = ()

    def __post_init__(self) -> None:
        if self.status not in tuple(s.value for s in EntryPartStatus):
            raise DecisionResultError(
                f"неизвестный статус entry-части: {self.status!r}")
        object.__setattr__(self, "reasons", tuple(self.reasons))
        for reason in self.reasons:
            if not isinstance(reason, DecisionReason):
                raise DecisionResultError(
                    "entry_part.reasons содержит не DecisionReason")
            if reason.code not in DECISION_REASON_CODES:
                raise DecisionResultError(
                    f"неизвестный reason_code в entry_part: "
                    f"{reason.code!r} (закрытый словарь причин, J-11)")

    def as_dict(self) -> Mapping[str, Any]:
        return {
            "status": self.status,
            "reasons": [r.as_dict() for r in self.reasons],
        }


@dataclass(frozen=True)
class ExitDecisionPart:
    """Exit-часть результата: статус, сработавшие правила, первичное правило.

    primary_rule — по (priority asc, rule_id lex asc) [ЗАФИКСИРОВАНО Q-4].
    """

    status: str                  # ExitPartStatus.value
    reasons: Tuple[DecisionReason, ...] = ()
    fired_rules: Tuple[FiredRule, ...] = ()
    primary_rule: Optional[FiredRule] = None

    def __post_init__(self) -> None:
        if self.status not in tuple(s.value for s in ExitPartStatus):
            raise DecisionResultError(
                f"неизвестный статус exit-части: {self.status!r}")
        object.__setattr__(self, "reasons", tuple(self.reasons))
        object.__setattr__(self, "fired_rules", tuple(self.fired_rules))
        for reason in self.reasons:
            if not isinstance(reason, DecisionReason):
                raise DecisionResultError(
                    "exit_part.reasons содержит не DecisionReason")
            if reason.code not in DECISION_REASON_CODES:
                raise DecisionResultError(
                    f"неизвестный reason_code в exit_part: "
                    f"{reason.code!r} (закрытый словарь причин, J-11)")
        if self.primary_rule is not None and \
                self.primary_rule not in self.fired_rules:
            raise DecisionResultError(
                "primary_rule обязан входить в fired_rules")
        if self.status == ExitPartStatus.FIRED.value and \
                not self.fired_rules:
            raise DecisionResultError(
                "exit_part FIRED без сработавших правил")
        if self.status != ExitPartStatus.FIRED.value and \
                self.primary_rule is not None:
            raise DecisionResultError(
                "primary_rule допустим только при статусе FIRED")

    def as_dict(self) -> Mapping[str, Any]:
        return {
            "status": self.status,
            "reasons": [r.as_dict() for r in self.reasons],
            "fired_rules": [r.as_dict() for r in self.fired_rules],
            "primary_rule": (
                self.primary_rule.as_dict()
                if self.primary_rule is not None else None),
        }


@dataclass(frozen=True)
class DecisionResult:
    """Иммутабельный результат решения (ТЗ §3.2, P-29).

    Создаётся ТОЛЬКО через build_decision_result(): конструктор
    выполняет проверку закрытых наборов причин и инвариантов
    комбинаций (fail-closed).
    """

    decision: str
    reasons: Tuple[DecisionReason, ...]
    entry_part: EntryDecisionPart
    exit_part: ExitDecisionPart
    score: Optional[float]
    threshold: Optional[float]
    conditions_trace: Tuple[ConditionTraceEntry, ...]
    decision_sha256: str
    runtime_instance_id: str
    execution_run_id: str
    instrument_id: str
    event_id: str
    event_type: str
    sequence_number: int
    stream_epoch: int
    state_version_after: int
    decision_config_sha256: str

    def as_dict(self) -> Mapping[str, Any]:
        """Плоский JSON-словарь результата (прецедент as_dict H.2/H.3)."""
        return {
            "decision": self.decision,
            "reasons": [r.as_dict() for r in self.reasons],
            "entry_part": self.entry_part.as_dict(),
            "exit_part": self.exit_part.as_dict(),
            "score": self.score,
            "threshold": self.threshold,
            "conditions_trace": [e.as_dict() for e in self.conditions_trace],
            "decision_sha256": self.decision_sha256,
            "runtime_instance_id": self.runtime_instance_id,
            "execution_run_id": self.execution_run_id,
            "instrument_id": self.instrument_id,
            "event_id": self.event_id,
            "event_type": self.event_type,
            "sequence_number": self.sequence_number,
            "stream_epoch": self.stream_epoch,
            "state_version_after": self.state_version_after,
            "decision_config_sha256": self.decision_config_sha256,
        }


def _validate_reason_tuple(reasons, where: str) -> Tuple[DecisionReason, ...]:
    if not isinstance(reasons, tuple):
        reasons = tuple(reasons)
    for reason in reasons:
        if not isinstance(reason, DecisionReason):
            raise DecisionResultError(
                f"{where}: причины обязаны быть DecisionReason")
    return reasons


def build_decision_result(
    *,
    decision: str,
    reasons: Tuple[DecisionReason, ...],
    entry_part: EntryDecisionPart,
    exit_part: ExitDecisionPart,
    score: Optional[float],
    threshold: Optional[float],
    conditions_trace: Tuple[ConditionTraceEntry, ...],
    runtime_instance_id: str,
    execution_run_id: str,
    instrument_id: str,
    event_id: str,
    event_type: str,
    sequence_number: int,
    stream_epoch: int,
    state_version_after: int,
    decision_config_sha256: str,
) -> DecisionResult:
    """Фабрика результата с fail-closed валидацией инвариантов (Q-6, P-25).

    Проверяются: закрытая таксономия; закрытый набор причин категории
    (ровно одна причина для ENTRY_CANDIDATE/EXIT_CANDIDATE/EXIT_REJECTED);
    согласованность статусов частей; DECISION_ERROR никогда не
    сосуществует с ENTRY_*/EXIT_*; числовые score/threshold конечны.
    """
    if not isinstance(decision, str) or \
            decision not in tuple(k.value for k in DecisionKind):
        raise DecisionResultError(
            f"decision обязан быть значением закрытой таксономии "
            f"(6 значений Q-6), получено {decision!r}")
    reasons = _validate_reason_tuple(reasons, "result.reasons")
    if not reasons:
        raise DecisionResultError(
            f"result.reasons пуст для категории {decision} "
            "(наборы причин Q-6 непустые)")

    codes = [r.code for r in reasons]
    allowed = CATEGORY_REASON_SETS[decision]
    unknown = [c for c in codes if c not in allowed]
    if unknown:
        raise DecisionResultError(
            f"reason_code {unknown} вне ЗАКРЫТОГО НАБОРА категории "
            f"{decision} (Q-6, J-13)")
    if decision in SINGLE_REASON_CATEGORIES and len(reasons) != 1:
        raise DecisionResultError(
            f"категория {decision} требует ровно одну причину "
            f"{sorted(allowed)}, получено {codes}")
    if len(set(codes)) != len(codes):
        raise DecisionResultError(
            f"дубликаты reason_code в result.reasons: {codes}")

    for name, part in (("entry_part", entry_part), ("exit_part", exit_part)):
        if part is None:
            raise DecisionResultError(
                f"{name} обязана присутствовать (статус NOT_EVALUATED, "
                "если гейт не оценивался)")
        _validate_reason_tuple(part.reasons, f"{name}.reasons")

    if decision == DecisionKind.DECISION_ERROR.value:
        if entry_part.status == EntryPartStatus.PASSED.value:
            raise DecisionResultError(
                "DECISION_ERROR не может содержать entry_part PASSED "
                "(инвариант P-25/J-04)")
        if exit_part.status == ExitPartStatus.FIRED.value:
            raise DecisionResultError(
                "DECISION_ERROR не может содержать exit_part FIRED "
                "(инвариант P-25/J-04)")
    if decision == DecisionKind.ENTRY_CANDIDATE.value:
        if entry_part.status != EntryPartStatus.PASSED.value:
            raise DecisionResultError(
                "ENTRY_CANDIDATE требует entry_part PASSED")
        if exit_part.status == ExitPartStatus.FIRED.value:
            raise DecisionResultError(
                "ENTRY_CANDIDATE невозможен при exit FIRED "
                "(приоритет EXIT_* > ENTRY_*)")
    if decision == DecisionKind.ENTRY_REJECTED.value and \
            entry_part.status != EntryPartStatus.BLOCKED.value:
        raise DecisionResultError(
            "ENTRY_REJECTED требует entry_part BLOCKED")
    if decision == DecisionKind.EXIT_CANDIDATE.value:
        if exit_part.status != ExitPartStatus.FIRED.value:
            raise DecisionResultError(
                "EXIT_CANDIDATE требует exit_part FIRED")
        if not exit_part.fired_rules:
            raise DecisionResultError(
                "EXIT_CANDIDATE требует хотя бы одно сработавшее правило")
    if decision == DecisionKind.EXIT_REJECTED.value:
        if exit_part.status != ExitPartStatus.NOT_FIRED.value:
            raise DecisionResultError(
                "EXIT_REJECTED требует exit_part NOT_FIRED (все правила "
                "достоверно оценены, ни одно не сработало — Q-7)")
        if any(r.code == "EXIT_INDETERMINATE" for r in exit_part.reasons):
            raise DecisionResultError(
                "EXIT_REJECTED недопустим при неопределённых правилах "
                "(Q-7: INDETERMINATE не маскируется под EXIT_REJECTED)")
    if decision == DecisionKind.NO_DECISION.value:
        if entry_part.status == EntryPartStatus.PASSED.value and \
                exit_part.status in (ExitPartStatus.NOT_FIRED.value,
                                     ExitPartStatus.FIRED.value):
            raise DecisionResultError(
                "NO_DECISION недопустим при entry PASSED и exit "
                "FIRED/NOT_FIRED (полногласные исходы дают ENTRY_*/EXIT_*)")

    for value, where in ((score, "score"), (threshold, "threshold")):
        if value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise DecisionResultError(
                f"{where} обязан быть числом или None, получено "
                f"{value!r}")
        if not (value == value and value not in
                (float("inf"), float("-inf"))):
            raise DecisionResultError(
                f"{where} обязан быть конечным числом")

    result = DecisionResult(
        decision=decision,
        reasons=tuple(reasons),
        entry_part=entry_part,
        exit_part=exit_part,
        score=score,
        threshold=threshold,
        conditions_trace=tuple(conditions_trace),
        decision_sha256="",
        runtime_instance_id=runtime_instance_id,
        execution_run_id=execution_run_id,
        instrument_id=instrument_id,
        event_id=event_id,
        event_type=event_type,
        sequence_number=sequence_number,
        stream_epoch=stream_epoch,
        state_version_after=state_version_after,
        decision_config_sha256=decision_config_sha256,
    )
    sha = decision_sha256_of(result)
    object.__setattr__(result, "decision_sha256", sha)
    return result


def decision_payload(result: DecisionResult) -> Mapping[str, Any]:
    """Канонический payload для decision_sha256 (без самого хеша)."""
    payload = result.as_dict()
    payload.pop("decision_sha256", None)
    return payload


def decision_sha256_of(result: DecisionResult) -> str:
    """decision_sha256 через принятый canonical_sha256 (без времени)."""
    return canonical_sha256(decision_payload(result))
