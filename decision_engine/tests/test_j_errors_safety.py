# decision_engine/tests/test_j_errors_safety.py
# SAMSUNG V4 — STAGE H.6.1. Группа J (13): ошибки и fail-closed —
# типовой контроль, AST-запреты, иммутабельность, закрытые наборы причин
# (J-01…J-13).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.

from __future__ import annotations

import ast
import os
import re

import pytest

import decision_engine as de
from h6_test_fixtures import (
    DEMO_PARAMS,
    build_engine,
    make_bar_event,
    make_definition_mapping,
    unit_input,
)

pytestmark = pytest.mark.infrastructure

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
_H6_DIR = os.path.join(_REPO_ROOT, "decision_engine")
_TESTS_DIR = os.path.join(_H6_DIR, "tests")

DEMO_OUTPUTS = {"const_value": {"value": 5.0},
                "counter": {"count": 3, "linear_value": 7.0},
                "price_delta": {"delta": 0.5}}


def _engine():
    return build_engine(make_definition_mapping(strategy_id="h6_j_group"),
                        DEMO_PARAMS,
                        scoring_threshold_param="score_threshold")


def test_J01_decide_rejects_non_decision_input():
    """J-01: в decide передан не DecisionInput → DecisionInputError
    (типовой контроль, P-23)."""
    engine = _engine()
    with pytest.raises(de.DecisionInputError):
        engine.decide({"event_id": "not-a-decision-input"})
    with pytest.raises(de.DecisionInputError):
        engine.decide(None)


def test_J02_binding_to_undeclared_output_rejected():
    """J-02: привязка выхода к необъявленному output → DecisionConfigError
    при конструировании (fail-closed конфигурации, P-1)."""
    with pytest.raises(de.DecisionConfigError) as error:
        build_engine(
            make_definition_mapping(strategy_id="h6_j02"),
            DEMO_PARAMS,
            condition_bindings={"c_const_above_min": "nonexistent_output"},
            scoring_threshold_param="score_threshold")
    assert "nonexistent_output" in str(error.value)


def test_J03_internal_exception_becomes_decision_error():
    """J-03: внутреннее исключение вычислителя → DECISION_ERROR (R),
    решение без ENTRY_*/EXIT_*; обработка продолжается (изоляция одного
    решения, P-24)."""
    engine = _engine()
    original = engine._entry_evaluator
    event_1 = make_bar_event("j03_bar_0001", sequence_number=1)
    assert engine.decide(unit_input(
        engine, event_1, DEMO_OUTPUTS)).decision == "ENTRY_CANDIDATE"

    class Broken:
        def evaluate(self, *args, **kwargs):
            raise de.DecisionEvaluationError("имитация дефекта вычислителя")

    engine._entry_evaluator = Broken()
    event_2 = make_bar_event("j03_bar_0002", sequence_number=2)
    result = engine.decide(unit_input(engine, event_2, DEMO_OUTPUTS,
                                      state_version_after=2))
    assert result.decision == "DECISION_ERROR"
    assert [r.code for r in result.reasons] == ["DECISION_INTERNAL_ERROR"]
    assert result.entry_part.status != "PASSED"
    assert result.exit_part.status != "FIRED"
    # Обработка независимых последующих событий продолжается
    engine._entry_evaluator = original
    event_3 = make_bar_event("j03_bar_0003", sequence_number=3)
    result = engine.decide(unit_input(engine, event_3, DEMO_OUTPUTS,
                                      state_version_after=3))
    assert result.decision == "ENTRY_CANDIDATE"


def test_J04_decision_error_never_entry_passed():
    """J-04: DECISION_ERROR не содержит entry PASSED — инвариант результата
    (ошибка ≠ разрешение на вход, P-25)."""
    # Сборка такого результата невозможна (fail-closed модели)
    with pytest.raises(de.DecisionResultError) as error:
        de.build_decision_result(
            decision="DECISION_ERROR",
            reasons=(de.DecisionReason(code="DECISION_INTERNAL_ERROR"),),
            entry_part=de.EntryDecisionPart(
                status="PASSED",
                reasons=(de.DecisionReason(code="ENTRY_GATES_PASSED"),)),
            exit_part=de.ExitDecisionPart(
                status="NOT_EVALUATED",
                reasons=(de.DecisionReason(code="NOT_EVALUATED"),)),
            score=None, threshold=None, conditions_trace=(),
            runtime_instance_id="rti", execution_run_id="run",
            instrument_id="sber", event_id="e", event_type="BAR_CLOSED",
            sequence_number=1, stream_epoch=1, state_version_after=1,
            decision_config_sha256="abc")
    assert "DECISION_ERROR" in str(error.value)


def test_J05_indeterminate_mandatory_never_candidate():
    """J-05: INDETERMINATE во всех mandatory → NO_DECISION (не
    ENTRY_CANDIDATE; fail-closed, P-7)."""
    engine = build_engine(
        make_definition_mapping(strategy_id="h6_j05",
                                entry_logic={"mandatory": [
                                    {"condition_id": "c_count",
                                     "instance_id": "counter",
                                     "operator": "ge",
                                     "operand_param": "entry_count_min"}],
                                    }),
        DEMO_PARAMS, scoring_threshold_param=None)
    event = make_bar_event("j05_bar_0001", sequence_number=1)
    outputs = {"const_value": {"value": 5.0},
               "counter": {"count": None, "linear_value": None},
               "price_delta": {"delta": 0.5}}
    result = engine.decide(unit_input(engine, event, outputs))
    assert result.decision == "NO_DECISION"
    assert result.entry_part.status == "INDETERMINATE"


def test_J06_results_immutable_after_two_decisions():
    """J-06: экспорт результатов после 2 решений → первый R неизменен
    (deep-freeze, иммутабельность, P-26)."""
    engine = _engine()
    first = engine.decide(unit_input(
        engine, make_bar_event("j06_bar_0001", sequence_number=1),
        DEMO_OUTPUTS))
    second = engine.decide(unit_input(
        engine, make_bar_event("j06_bar_0002", sequence_number=2),
        DEMO_OUTPUTS, state_version_after=2))
    assert first.decision == "ENTRY_CANDIDATE"
    assert second.decision == "ENTRY_CANDIDATE"
    sha_before = first.decision_sha256
    with pytest.raises(Exception):
        first.decision = "EXIT_CANDIDATE"       # frozen dataclass
    with pytest.raises(Exception):
        del first.reasons                        # frozen dataclass
    with pytest.raises(Exception):
        first.entry_part.status = "BLOCKED"      # frozen dataclass
    assert first.decision_sha256 == sha_before
    assert first.entry_part.status == "PASSED"


def test_J07_journal_record_mutation_raises():
    """J-07: Journal: попытка изменить запись → TypeError
    (mappingproxy/FrozenList; прецедент H.3 trace [ФАКТ], P-26)."""
    engine = _engine()
    engine.decide(unit_input(
        engine, make_bar_event("j07_bar_0001", sequence_number=1),
        DEMO_OUTPUTS))
    record = engine.journal.all_records()[0]
    with pytest.raises(TypeError):
        record["kind"] = "tampered"
    with pytest.raises(TypeError):
        record["result"]["decision"] = "ENTRY_CANDIDATE"


def test_J08_trace_cursor_desync_state_error():
    """J-08: расстройка курсора trace (запись не найдена) →
    DecisionStateError; экземпляр приостановлен (fail-closed к
    рассинхронизации, P-21)."""
    engine = _engine()
    adapter = de.DecisionInputAdapter(state=engine.state)
    ghost_event = make_bar_event("j08_ghost_0001", sequence_number=999)
    from h6_test_fixtures import accepted_outcome
    ghost_outcome = accepted_outcome("rti_ghost",
                                     state_version_after=999,
                                     stream_epoch_after=1)
    with pytest.raises(de.DecisionStateError):
        adapter.build_input(instance=_Fake(), event=ghost_event,
                            outcome=ghost_outcome)
    assert engine.state.is_suspended("rti_ghost")


class _Fake:
    """Минимальный duck-typed экземпляр с пустым trace (J-08)."""

    runtime_instance_id = "rti_ghost"
    instrument_id = "sber"
    execution_run_id = "run_h6_a"
    profile_hash = ""
    config_hash = ""
    definition_hash = ""

    def execution_trace(self):
        return ()


def test_J09_no_forbidden_imports_or_calls():
    """J-09: AST — в decision_engine/ нет импортов socket/requests/
    asyncio/threading/random; нет datetime.now; нет open(...) (только
    stdlib-вычисления, прецедент группы J H.5 [ПРИНЯТО], §8)."""
    forbidden_modules = {"socket", "ssl", "urllib", "http", "ftplib",
                         "smtplib", "subprocess", "ctypes",
                         "multiprocessing", "threading", "asyncio",
                         "requests", "websocket", "pandas", "numpy",
                         "random", "uuid"}
    checked = 0
    for name in sorted(os.listdir(_H6_DIR)):
        if not name.endswith(".py"):
            continue
        path = os.path.join(_H6_DIR, name)
        with open(path, "r", encoding="utf-8") as handle:
            source = handle.read()
        assert "FORCE_TRADE" not in source, f"{name}: FORCE_TRADE"
        assert "environ" not in source, f"{name}: environ"
        tree = ast.parse(source, filename=path)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    assert top not in forbidden_modules, \
                        f"{name}: запрещённый import {alias.name}"
                    checked += 1
            elif isinstance(node, ast.ImportFrom):
                top = (node.module or "").split(".")[0]
                if node.level == 0 and top:
                    assert top not in forbidden_modules, \
                        f"{name}: запрещённый import from {node.module}"
                    checked += 1
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Attribute) and \
                        node.func.attr in ("now", "today",
                                           "utcnow"):
                    raise AssertionError(
                        f"{name}: системное время .{node.func.attr}() "
                        "запрещено")
                if isinstance(node.func, ast.Name) and \
                        node.func.id in ("open", "eval", "exec",
                                         "compile", "__import__"):
                    raise AssertionError(
                        f"{name}: вызов {node.func.id}() запрещён")
    assert checked > 10, "AST-скан импортов не выполнен"


def test_J10_no_lifecycle_api_calls():
    """J-10: AST — нет вызовов .initialize(/.start(/.reset(/.pause(/
    .resume(/.complete(/.fail( в исходниках decision_engine/ (lifecycle
    не из H.6, R-9). Проверяются ИМЕННО вызовы (Call-узлы), а не
    совпадения текста: определения методов и упоминания в docstring не
    являются вызовами."""
    forbidden_attrs = {"initialize", "start", "reset", "pause", "resume",
                       "complete", "fail"}
    violations = []
    scanned_calls = 0
    for name in sorted(os.listdir(_H6_DIR)):
        if not name.endswith(".py"):
            continue
        path = os.path.join(_H6_DIR, name)
        with open(path, "r", encoding="utf-8") as handle:
            tree = ast.parse(handle.read(), filename=path)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and \
                    isinstance(node.func, ast.Attribute):
                scanned_calls += 1
                if node.func.attr in forbidden_attrs:
                    violations.append(
                        f"{name}: вызов .{node.func.attr}() — lifecycle "
                        "API не вызывается из H.6")
    assert scanned_calls > 20, "AST-скан вызовов не выполнен"
    assert not violations, "; ".join(violations)
    # Негативная самопроверка: правила проверяют именно Call-узлы —
    # вызов с запрещённым именем детектируется
    probe = ast.parse("obj.start()\nself._state.on_reset(x)")
    detected = [n.func.attr for n in ast.walk(probe)
                if isinstance(n, ast.Call)
                and isinstance(n.func, ast.Attribute)
                and n.func.attr in forbidden_attrs]
    assert detected == ["start"], "сканер не детектирует вызовы"


def test_J11_unknown_reason_code_rejected():
    """J-11: неизвестный reason_code при сборке R → отклоняется при
    создании (закрытый словарь причин, P-29, Q-6)."""
    with pytest.raises(de.DecisionResultError) as error:
        de.build_decision_result(
            decision="NO_DECISION",
            reasons=(de.DecisionReason(code="TOTALLY_UNKNOWN_CODE"),),
            entry_part=de.EntryDecisionPart(
                status="NOT_EVALUATED",
                reasons=(de.DecisionReason(code="NOT_EVALUATED"),)),
            exit_part=de.ExitDecisionPart(
                status="NOT_EVALUATED",
                reasons=(de.DecisionReason(code="NOT_EVALUATED"),)),
            score=None, threshold=None, conditions_trace=(),
            runtime_instance_id="rti", execution_run_id="run",
            instrument_id="sber", event_id="e", event_type="BAR_CLOSED",
            sequence_number=1, stream_epoch=1, state_version_after=1,
            decision_config_sha256="abc")
    assert "TOTALLY_UNKNOWN_CODE" in str(error.value)


def test_J12_decision_error_and_no_decision_distinguishable():
    """J-12: DECISION_ERROR и NO_DECISION различимы в журнале — разные
    kind + причины (явное различение, P-25)."""
    engine = _engine()
    event_1 = make_bar_event("j12_bar_0001", sequence_number=1)
    ok_result = engine.decide(unit_input(engine, event_1, DEMO_OUTPUTS))
    assert ok_result.decision == "ENTRY_CANDIDATE"
    original = engine._entry_evaluator

    class Broken:
        def evaluate(self, *args, **kwargs):
            raise de.DecisionEvaluationError("дефект")

    engine._entry_evaluator = Broken()
    event_2 = make_bar_event("j12_bar_0002", sequence_number=2)
    error_result = engine.decide(unit_input(
        engine, event_2, DEMO_OUTPUTS, state_version_after=2))
    engine._entry_evaluator = original
    records = engine.journal.all_records()
    kinds = {r["kind"] for r in records}
    assert "ENTRY_CANDIDATE" in kinds and "DECISION_ERROR" in kinds
    error_records = [r for r in records if r["kind"] == "DECISION_ERROR"]
    assert len(error_records) == 1
    assert [code["code"] for code in
            error_records[0]["result"]["reasons"]] == \
        ["DECISION_INTERNAL_ERROR"]
    # NO_DECISION-запись (граница сессии) отличается kind'ом и причинами
    session_event = make_bar_event("j12_bar_0003", sequence_number=3)
    from h6_test_fixtures import make_session_event
    session_event = make_session_event("j12_session_0003",
                                       sequence_number=3)
    engine.decide(unit_input(engine, session_event, {}))
    records = engine.journal.all_records()
    kinds = [r["kind"] for r in records]
    assert kinds == ["ENTRY_CANDIDATE", "DECISION_ERROR", "NO_DECISION"]
    assert records[2]["result"]["reasons"][0]["code"] == "SESSION_BOUNDARY"


def test_J13_reason_outside_category_set_rejected():
    """J-13: сборка R с reason_code вне ЗАКРЫТОГО НАБОРА категории
    (например, ENTRY_CANDIDATE с VETO_TRUE) → отклоняется при создании
    (fail-closed) [ЗАФИКСИРОВАНО Q-6] (P-29, Q-6)."""
    parts = dict(
        entry_part=de.EntryDecisionPart(
            status="PASSED",
            reasons=(de.DecisionReason(code="ENTRY_GATES_PASSED"),)),
        exit_part=de.ExitDecisionPart(
            status="NOT_EVALUATED",
            reasons=(de.DecisionReason(code="NOT_EVALUATED"),)),
        score=2.0, threshold=1.5, conditions_trace=(),
        runtime_instance_id="rti", execution_run_id="run",
        instrument_id="sber", event_id="e", event_type="BAR_CLOSED",
        sequence_number=1, stream_epoch=1, state_version_after=1,
        decision_config_sha256="abc")
    with pytest.raises(de.DecisionResultError) as error:
        de.build_decision_result(
            decision="ENTRY_CANDIDATE",
            reasons=(de.DecisionReason(code="VETO_TRUE"),), **parts)
    assert "VETO_TRUE" in str(error.value)
    with pytest.raises(de.DecisionResultError):
        de.build_decision_result(
            decision="EXIT_REJECTED",
            reasons=(de.DecisionReason(code="EXIT_INDETERMINATE"),),
            entry_part=de.EntryDecisionPart(
                status="NOT_EVALUATED",
                reasons=(de.DecisionReason(code="NOT_EVALUATED"),)),
            exit_part=de.ExitDecisionPart(
                status="NOT_FIRED",
                reasons=(de.DecisionReason(code="EXIT_NO_RULE_FIRED"),)),
            score=None, threshold=None, conditions_trace=(),
            runtime_instance_id="rti", execution_run_id="run",
            instrument_id="sber", event_id="e", event_type="BAR_CLOSED",
            sequence_number=1, stream_epoch=1, state_version_after=1,
            decision_config_sha256="abc")
