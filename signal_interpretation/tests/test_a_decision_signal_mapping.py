# signal_interpretation/tests/test_a_decision_signal_mapping.py
# SAMSUNG V4 — STAGE H.7.1. Группа A — Decision ↔ Signal Mapping
# (ТЗ H.7.1 §5, §14 группа A).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяется: все шесть значений закрытой таксономии Q-6 строго
# сопоставлены четырём значениям утверждённого Signal Dictionary
# (V-11=ACCEPT); DECISION_ERROR → ИМЕННО ERROR_SIGNAL (V-12=A, не
# NO_SIGNAL); NO_SIGNAL не создаёт торгового действия; неизвестное
# значение decision — fail-closed; несовместимые статусы — fail-closed;
# инвариант Q-7 для EXIT_REJECTED (коррекция H.7.1.1: наличие
# EXIT_INDETERMINATE в exit_part.reasons делает EXIT_REJECTED
# недопустимым — зеркало build_decision_result H.6); отсутствие
# обязательных полей — fail-closed; перенос полей DC-5
# verbatim (родословная без пересчёта и подмены).

from __future__ import annotations

import pytest

import decision_engine as de
import decision_stream as ds
import signal_interpretation as si

import h6_test_fixtures as h6f
import h7_test_fixtures as h7f
import h71_test_fixtures as h71f

pytestmark = pytest.mark.infrastructure


# --- A-1…A-6: все шесть значений Q-6 -----------------------------------


def test_A1_entry_candidate_maps_to_entry_signal(h71_env):
    """A-1: ENTRY_CANDIDATE → ENTRY_SIGNAL (единственная строка
    таблицы v1 для кандидата входа)."""
    env = h71_env
    step = h71f.interpret(env, h6f.make_bar_event("evt_a1_0001",
                                                  sequence_number=1))
    assert step.dc1.decision == "ENTRY_CANDIDATE"
    assert step.signal.signal_kind == "ENTRY_SIGNAL"
    assert step.signal.decision_sha256 == step.dc1.decision_sha256


def test_A2_exit_candidate_maps_to_exit_signal():
    """A-2: EXIT_CANDIDATE → EXIT_SIGNAL (exit-среда на принятых
    exit-блоках каталога — прецедент группы F H.6)."""
    env = h71f.make_exit_env()
    fed = h71f.feed_exit(
        env, h6f.make_bar_event("evt_a2_0001", sequence_number=1),
        fired=True)
    assert fed.result.decision == "EXIT_CANDIDATE"
    signal = env.interpreter.interpret(fed.items[0])
    assert signal.signal_kind == "EXIT_SIGNAL"


def test_A3_no_decision_maps_to_no_signal(h71_env):
    """A-3: NO_DECISION → NO_SIGNAL (SESSION_BOUNDARY)."""
    env = h71_env
    step = h71f.interpret(env, h6f.make_session_event("evt_a3_0001",
                                                      sequence_number=1))
    assert step.dc1.decision == "NO_DECISION"
    assert step.signal.signal_kind == "NO_SIGNAL"


def test_A4_entry_rejected_maps_to_no_signal(h71_env):
    """A-4: ENTRY_REJECTED → NO_SIGNAL (MANDATORY_NOT_TRUE)."""
    env = h71_env
    step = h71f.interpret(
        env, h6f.make_bar_event("evt_a4_0001", sequence_number=1),
        block_outputs={"const_value": {"value": 3.0},
                       "counter": {"count": 3.0, "linear_value": 3.0},
                       "price_delta": {"delta": 0.5}})
    assert step.dc1.decision == "ENTRY_REJECTED"
    assert step.dc1.result["entry_part"]["status"] == "BLOCKED"
    assert step.signal.signal_kind == "NO_SIGNAL"


def test_A5_exit_rejected_maps_to_no_signal():
    """A-5: EXIT_REJECTED → NO_SIGNAL (правило exit достоверно
    оценено false — Q-7)."""
    env = h71f.make_exit_env()
    fed = h71f.feed_exit(
        env, h6f.make_bar_event("evt_a5_0001", sequence_number=1),
        fired=False)
    assert fed.result.decision == "EXIT_REJECTED"
    assert fed.result.exit_part.status == "NOT_FIRED"
    signal = env.interpreter.interpret(fed.items[0])
    assert signal.signal_kind == "NO_SIGNAL"


def test_A6_decision_error_maps_to_error_signal(h71_env):
    """A-6 (V-12=A): DECISION_ERROR → ИМЕННО ERROR_SIGNAL, а не
    NO_SIGNAL; ERROR_SIGNAL — audit/diagnostic результат, не торговый
    сигнал; автоматической приостановки Interpreter'а нет; следующие
    независимые решения обрабатываются."""
    env = h71_env
    step = h71f.interpret(env, h6f.make_bar_event("evt_a6_0001",
                                                  sequence_number=1))
    assert step.signal.signal_kind == "ENTRY_SIGNAL"
    fed_err = h71f.feed_error(env, h6f.make_bar_event(
        "evt_a6_err", sequence_number=2))
    assert fed_err.result.decision == "DECISION_ERROR"
    signal_err = env.interpreter.interpret(fed_err.items[0])
    assert signal_err.signal_kind == "ERROR_SIGNAL"
    assert signal_err.signal_kind != "NO_SIGNAL"
    # V-12=A: после ERROR_SIGNAL следующие независимые решения
    # продолжают обрабатываться; собственной приостановки нет
    step_next = h71f.interpret(env, h6f.make_bar_event("evt_a6_next",
                                                       sequence_number=3))
    assert step_next.signal.signal_kind == "ENTRY_SIGNAL"
    assert h71f.signal_kinds(env.interpreter) == [
        "ENTRY_SIGNAL", "ERROR_SIGNAL", "ENTRY_SIGNAL"]


# --- A-7: полнота и закрытость таблицы ---------------------------------


def test_A7_all_four_signal_kinds_and_closed_table():
    """A-7: таблица v1 покрывает ВСЕ шесть значений Q-6 ровно
    (источник ключей — принятый enum DecisionKind) и все ЧЕТЫРЕ
    значения Signal Dictionary достижимы на реальном потоке;
    дополнительных значений нет."""
    assert set(si.DECISION_TO_SIGNAL_KIND) == \
        set(k.value for k in de.DecisionKind)
    assert len(si.DECISION_TO_SIGNAL_KIND) == 6
    assert set(si.SIGNAL_KIND_VALUES) == {
        "ENTRY_SIGNAL", "EXIT_SIGNAL", "NO_SIGNAL", "ERROR_SIGNAL"}
    assert len(si.SIGNAL_KIND_VALUES) == 4

    produced = set()
    # ENTRY_CANDIDATE / NO_DECISION / ENTRY_REJECTED / DECISION_ERROR
    env = h71f.attach_interpreter(h7f.make_env())
    steps = (
        ("evt_a7_entry", h6f.make_bar_event, {}),
        ("evt_a7_session", h6f.make_session_event, {}),
        ("evt_a7_rej", h6f.make_bar_event,
         {"block_outputs": {"const_value": {"value": 3.0},
                            "counter": {"count": 3.0, "linear_value": 3.0},
                            "price_delta": {"delta": 0.5}}}),
    )
    for index, (event_id, factory, kwargs) in enumerate(steps, start=1):
        step = h71f.interpret(env, factory(event_id,
                                           sequence_number=index), **kwargs)
        produced.add(step.signal.signal_kind)
    produced.add(env.interpreter.interpret(
        h71f.feed_error(env, h6f.make_bar_event(
            "evt_a7_err", sequence_number=4)).items[0]).signal_kind)
    # EXIT_CANDIDATE / EXIT_REJECTED
    exit_env = h71f.make_exit_env()
    produced.add(exit_env.interpreter.interpret(h71f.feed_exit(
        exit_env, h6f.make_bar_event("evt_a7_exit_f", sequence_number=1),
        fired=True).items[0]).signal_kind)
    produced.add(exit_env.interpreter.interpret(h71f.feed_exit(
        exit_env, h6f.make_bar_event("evt_a7_exit_r", sequence_number=2),
        fired=False).items[0]).signal_kind)
    assert produced == {"ENTRY_SIGNAL", "EXIT_SIGNAL", "NO_SIGNAL",
                        "ERROR_SIGNAL"}


def test_A8_unknown_decision_value_fail_closed():
    """A-8: неизвестное значение decision — fail-closed
    InterpreterInputError (защита глубины: валидный DC-1 исключает
    путь структурно; таблица v1 полная и закрытая)."""
    with pytest.raises(si.InterpreterInputError):
        si.interpret_decision("UNKNOWN_KIND")
    with pytest.raises(si.InterpreterInputError):
        si.interpret_decision("ENTRY_SIGNAL")     # сигнал — не decision
    with pytest.raises(si.InterpreterInputError):
        si.interpret_decision("")
    with pytest.raises(si.InterpreterInputError):
        si.interpret_decision(None)               # type: ignore[arg-type]


# --- A-9: несовместимые статусы -----------------------------------------


def test_A9_status_outside_closed_dicts_rejected(h71_env):
    """A-9a: статус части вне ЗАКРЫТОГО набора — fail-closed
    InterpreterInputError."""
    env = h71_env
    # DC-1 из Reader'а БЕЗ интерпретации; каждому варианту — свой sha,
    # чтобы отказ был именно от закрытого словаря статусов, а не от
    # идемпотентности (ТЗ §14 группа A)
    fed = h7f.feed(env, h6f.make_bar_event("evt_a9_0001",
                                           sequence_number=1))
    base = fed.items[0]
    bad_entry = h71f.with_unique_sha(h71f.rebuild_dc1(
        base, result_overrides={
            "entry_part": {"status": "MAYBE", "reasons": []}}),
        "a9_bad_entry")
    with pytest.raises(si.InterpreterInputError):
        env.interpreter.interpret(bad_entry)
    bad_exit = h71f.with_unique_sha(h71f.rebuild_dc1(
        base, result_overrides={
            "exit_part": {"status": "MAYBE", "reasons": [],
                          "fired_rules": [], "primary_rule": None}}),
        "a9_bad_exit")
    with pytest.raises(si.InterpreterInputError):
        env.interpreter.interpret(bad_exit)


def test_A9b_status_decision_contradiction_rejected(h71_env):
    """A-9b: противоречие decision ↔ статусы частей (инварианты
    build_decision_result H.6 — P-25) — fail-closed
    InterpreterStateError (DC-5: нарушение соответствия kind ↔
    decision — INTERPRETER_STATE_ERROR)."""
    env = h71_env
    # DC-1 из Reader'а БЕЗ интерпретации + уникальный sha варианта
    fed = h7f.feed(env, h6f.make_bar_event("evt_a9b_0001",
                                           sequence_number=1))
    # ENTRY_CANDIDATE с entry BLOCKED (H.6 требует PASSED)
    bad = h71f.with_unique_sha(h71f.rebuild_dc1(
        fed.items[0], result_overrides={
            "entry_part": {"status": "BLOCKED", "reasons": []}}),
        "a9b_bad_entry")
    with pytest.raises(si.InterpreterStateError):
        env.interpreter.interpret(bad)
    # DECISION_ERROR с entry PASSED (инвариант P-25/J-04)
    err_result = h7f.build_error_result(
        env, h6f.make_bar_event("evt_a9b_err", sequence_number=98)
    ).as_dict()
    err_result["entry_part"] = {"status": "PASSED", "reasons": []}
    err_dc1 = _dc1_from_result(err_result)
    with pytest.raises(si.InterpreterStateError):
        env.interpreter.interpret(err_dc1)
    # EXIT_REJECTED с exit FIRED (H.6 требует NOT_FIRED)
    exit_env = h71f.make_exit_env()
    fed = h71f.feed_exit(exit_env, h6f.make_bar_event(
        "evt_a9b_exit", sequence_number=1), fired=False)
    exit_dict = fed.result.exit_part.as_dict()
    bad_exit = h71f.rebuild_dc1(
        fed.items[0],
        result_overrides={
            "exit_part": {"status": "FIRED",
                          "reasons": exit_dict["reasons"],
                          "fired_rules": exit_dict["fired_rules"],
                          "primary_rule": exit_dict["primary_rule"]}})
    with pytest.raises(si.InterpreterStateError):
        exit_env.interpreter.interpret(bad_exit)


# --- Q7-1…Q7-3: инвариант Q-7 для EXIT_REJECTED (коррекция H.7.1.1) -----


def test_Q7_1_exit_rejected_with_indeterminate_reason_rejected():
    """Q7-1 (коррекция H.7.1.1): EXIT_REJECTED при
    exit_part.reasons, содержащей EXIT_INDETERMINATE, — fail-closed
    InterpreterStateError (зеркало build_decision_result H.6, Q-7:
    «INDETERMINATE не маскируется под EXIT_REJECTED»; DC-1 не
    повторяет внутреннюю проверку причин H.6, поэтому структурно
    допустимый, но противоречивый DC-1 отклоняется Interpreter'ом).
    SignalRecord НЕ создаётся; реестр идемпотентности, журнал и
    состояние НЕ изменяются (отказ ДО мутаций)."""
    env = h71f.make_exit_env()
    fed = h71f.feed_exit(env, h6f.make_bar_event("evt_q7_1_0001",
                                                 sequence_number=1),
                         fired=False)
    assert fed.result.decision == "EXIT_REJECTED"
    base = fed.items[0]
    assert base.result["exit_part"]["status"] == "NOT_FIRED"
    assert base.result["exit_part"]["reasons"] == [
        {"code": "EXIT_NO_RULE_FIRED", "node_id": None}]
    # структурно валидный DC-1 (конверт ↔ result согласованы; DC-1 не
    # проверяет вложенные части — [ФАКТ events.py]) с противоречивой
    # причиной exit-части
    bad = h71f.with_unique_sha(h71f.rebuild_dc1(
        base,
        result_overrides={
            "exit_part": {
                "status": "NOT_FIRED",
                "reasons": [{"code": "EXIT_INDETERMINATE",
                             "node_id": None}],
                "fired_rules": [],
                "primary_rule": None,
            }}),
        "q7_1_indeterminate")
    assert bad.decision == "EXIT_REJECTED"
    assert bad.result["exit_part"]["reasons"][0]["code"] == \
        "EXIT_INDETERMINATE"
    count_before = env.interpreter.journal.count()
    digest_before = env.interpreter.journal.digest()
    with pytest.raises(si.InterpreterStateError) as excinfo:
        env.interpreter.interpret(bad)
    assert "EXIT_INDETERMINATE" in excinfo.value.message
    # отказ ДО мутаций: журнал/реестр/запись — без изменений
    assert env.interpreter.journal.count() == count_before
    assert env.interpreter.journal.digest() == digest_before
    assert env.interpreter.is_processed(
        env.runtime_instance_id, bad.decision_sha256) is False
    assert env.interpreter.signal_for(
        env.runtime_instance_id, bad.decision_sha256) is None
    # «наличие» причины: EXIT_INDETERMINATE среди нескольких причин
    # также делает EXIT_REJECTED недопустимым
    mixed = h71f.with_unique_sha(h71f.rebuild_dc1(
        base,
        result_overrides={
            "exit_part": {
                "status": "NOT_FIRED",
                "reasons": [{"code": "EXIT_NO_RULE_FIRED",
                             "node_id": None},
                            {"code": "EXIT_INDETERMINATE",
                             "node_id": None}],
                "fired_rules": [],
                "primary_rule": None,
            }}),
        "q7_1_mixed")
    with pytest.raises(si.InterpreterStateError) as excinfo_mixed:
        env.interpreter.interpret(mixed)
    assert "EXIT_INDETERMINATE" in excinfo_mixed.value.message
    assert env.interpreter.journal.count() == count_before
    # fail-closed на непроверяемых причинах (зеркало контракта полного
    # DecisionResult.as_dict()):
    #   (а) exit_part без reasons — StateError (полный result
    #       обязателен; зеркало отсутствия status);
    missing = h71f.with_unique_sha(h71f.rebuild_dc1(
        base, result_overrides={"exit_part": {"status": "NOT_FIRED"}}),
        "q7_1_missing_reasons")
    with pytest.raises(si.InterpreterStateError):
        env.interpreter.interpret(missing)
    assert env.interpreter.journal.count() == count_before
    #   (б) элемент reasons не Mapping / code не строка — InputError
    #       (нарушение формы DecisionReason.as_dict() H.6)
    for tag, broken_reasons in (
            ("q7_1_str_entry", ["EXIT_INDETERMINATE"]),
            ("q7_1_int_code", [{"code": 42, "node_id": None}])):
        variant = h71f.with_unique_sha(h71f.rebuild_dc1(
            base,
            result_overrides={
                "exit_part": {
                    "status": "NOT_FIRED",
                    "reasons": broken_reasons,
                    "fired_rules": [],
                    "primary_rule": None,
                }}),
            tag)
        with pytest.raises(si.InterpreterInputError):
            env.interpreter.interpret(variant)
    assert env.interpreter.journal.count() == count_before
    # прямое зеркало: функция политики отклоняет EXIT_INDETERMINATE
    with pytest.raises(si.InterpreterStateError):
        si.check_status_consistency(
            "EXIT_REJECTED", "NOT_EVALUATED", "NOT_FIRED",
            exit_reasons=[{"code": "EXIT_INDETERMINATE",
                           "node_id": None}])
    # прежний контракт (3 аргумента) сохранён: без причин — отказ
    # только по статусам
    si.check_status_consistency("EXIT_REJECTED", "NOT_EVALUATED",
                                "NOT_FIRED")


def test_Q7_2_exit_rejected_with_no_rule_fired_interpreted():
    """Q7-2 (коррекция H.7.1.1): обычный корректный EXIT_REJECTED
    (exit_part.status = NOT_FIRED, причина EXIT_NO_RULE_FIRED)
    интерпретируется штатно — NO_SIGNAL; таблица соответствия V-11
    НЕ изменена коррекцией; EXIT_INDETERMINATE в корректном потоке
    не встречается (H.6 агрегирует его ТОЛЬКО со статусом
    INDETERMINATE — [ФАКТ logic_evaluator.py])."""
    env = h71f.make_exit_env()
    fed = h71f.feed_exit(env, h6f.make_bar_event("evt_q7_2_0001",
                                                 sequence_number=1),
                         fired=False)
    assert fed.result.decision == "EXIT_REJECTED"
    assert fed.result.exit_part.status == "NOT_FIRED"
    assert [reason.code for reason in fed.result.exit_part.reasons] == \
        ["EXIT_NO_RULE_FIRED"]
    signal = env.interpreter.interpret(fed.items[0])
    assert signal.signal_kind == "NO_SIGNAL"
    assert signal.signal_kind != "ERROR_SIGNAL"
    assert signal.exit_status == "NOT_FIRED"
    assert env.interpreter.is_processed(
        env.runtime_instance_id,
        fed.items[0].decision_sha256) is True


def test_Q7_3_independent_decision_processed_after_q7_rejection():
    """Q7-3 (коррекция H.7.1.1): после отказа Q7-1 следующий
    корректный независимый DC-1 обрабатывается ТЕМ ЖЕ экземпляром
    Interpreter'а (InterpreterStateError не приостанавливает
    экземпляр — V-12=A; отказ изолирован на одном элементе;
    состояние при отказе не изменялось)."""
    env = h71f.make_exit_env()
    fed = h71f.feed_exit(env, h6f.make_bar_event("evt_q7_3_bad",
                                                 sequence_number=1),
                         fired=False)
    bad = h71f.with_unique_sha(h71f.rebuild_dc1(
        fed.items[0],
        result_overrides={
            "exit_part": {
                "status": "NOT_FIRED",
                "reasons": [{"code": "EXIT_INDETERMINATE",
                             "node_id": None}],
                "fired_rules": [],
                "primary_rule": None,
            }}),
        "q7_3_indeterminate")
    with pytest.raises(si.InterpreterStateError):
        env.interpreter.interpret(bad)
    assert env.interpreter.is_processed(
        env.runtime_instance_id, bad.decision_sha256) is False
    # следующий корректный независимый DC-1 — тот же Interpreter
    fed_next = h71f.feed_exit(env, h6f.make_bar_event("evt_q7_3_next",
                                                      sequence_number=2),
                              fired=False)
    assert fed_next.result.decision == "EXIT_REJECTED"
    assert [reason.code for reason in
            fed_next.result.exit_part.reasons] == ["EXIT_NO_RULE_FIRED"]
    signal = env.interpreter.interpret(fed_next.items[0])
    assert signal.signal_kind == "NO_SIGNAL"
    assert signal.decision_sha256 == fed_next.items[0].decision_sha256
    assert env.interpreter.is_processed(
        env.runtime_instance_id,
        fed_next.items[0].decision_sha256) is True
    # в журнале — ровно одна signal-запись (отказ Q7-1 записи не создал)
    assert h71f.signal_kinds(env.interpreter) == ["NO_SIGNAL"]


# --- A-10: отсутствие обязательных полей и тип входа --------------------


def test_A10_missing_required_result_fields_rejected(h71_env):
    """A-10: result без entry_part/exit_part/score/threshold —
    fail-closed InterpreterStateError (полный
    DecisionResult.as_dict() обязателен; частично корректные объекты
    не принимаются)."""
    env = h71_env
    fed = h7f.feed(env, h6f.make_bar_event("evt_a10_0001",
                                           sequence_number=1))
    for missing in ("entry_part", "exit_part", "score", "threshold"):
        result = dict(fed.items[0].result)
        result.pop(missing)
        fields = dict(fed.items[0].as_dict())
        fields["result"] = result
        fields["source"] = ds.SOURCE_INLINE
        broken = ds.DecisionEvent(**fields)
        # уникальный sha варианта: отказ обязан прийти от отсутствия
        # обязательного поля, а не от реестра идемпотентности
        broken = h71f.with_unique_sha(broken, f"a10_missing_{missing}")
        with pytest.raises(si.InterpreterStateError) as excinfo:
            env.interpreter.interpret(broken)
        assert missing in excinfo.value.message


def test_A10b_input_type_check(h71_env):
    """A-10b: interpret() принимает ТОЛЬКО DC-1 DecisionEvent; вход
    иного типа — InterpreterInputError."""
    env = h71_env
    for wrong in ({"decision": "ENTRY_CANDIDATE"}, None, 42,
                  "DC-1-as-string"):
        with pytest.raises(si.InterpreterInputError):
            env.interpreter.interpret(wrong)   # type: ignore[arg-type]


# --- A-11/A-12: перенос полей DC-5 ---------------------------------------


def test_A11_lineage_transferred_verbatim(h71_env):
    """A-11: поля родословной DC-5 наследуются из DC-1 БЕЗ пересчёта
    и подмены (S-4); score/threshold переносятся без изменения
    значений; strength_basis при политике v1 всегда None; версия
    политики зафиксирована."""
    env = h71_env
    step = h71f.interpret(env, h6f.make_bar_event("evt_a11_0001",
                                                  sequence_number=1))
    dc1, signal = step.dc1, step.signal
    assert signal.decision_sha256 == dc1.decision_sha256
    assert signal.runtime_instance_id == dc1.runtime_instance_id
    assert signal.execution_run_id == dc1.execution_run_id
    assert signal.instrument_id == dc1.instrument_id
    assert signal.event_id == dc1.event_id
    assert signal.event_type == dc1.event_type
    assert signal.sequence_number == dc1.sequence_number
    assert signal.stream_epoch == dc1.stream_epoch
    assert signal.state_version_after == dc1.state_version_after
    assert signal.decision_config_sha256 == dc1.decision_config_sha256
    # score/threshold verbatim из result
    assert signal.score == dc1.result["score"]
    assert signal.threshold == dc1.result["threshold"]
    assert signal.score == step.result.score
    assert signal.threshold == step.result.threshold
    # v1: strength_basis None; версия политики
    assert signal.strength_basis is None
    assert signal.interpretation_policy_version == \
        si.INTERPRETATION_POLICY_VERSION == \
        "signal_interpretation_policy_v1"
    # статусы частей перенесены из соответствующих частей DecisionResult
    assert signal.entry_status == dc1.result["entry_part"]["status"]
    assert signal.exit_status == dc1.result["exit_part"]["status"]


def test_A12_entry_exit_score_threshold_all_variants(h71_env):
    """A-12: перенос score/threshold/статусов для всех вариантов
    частей (ENTRY_CANDIDATE: PASSED/NOT_EVALUATED + score; EXIT_*:
    NOT_EVALUATED/FIRED/NOT_FIRED; DECISION_ERROR: NOT_EVALUATED +
    None)."""
    env = h71_env
    entry = h71f.interpret(env, h6f.make_bar_event("evt_a12_e",
                                                   sequence_number=1))
    assert (entry.signal.entry_status, entry.signal.exit_status) == \
        ("PASSED", "NOT_EVALUATED")
    assert entry.signal.score == entry.result.score
    exit_env = h71f.make_exit_env()
    fired = h71f.feed_exit(exit_env, h6f.make_bar_event(
        "evt_a12_x", sequence_number=1), fired=True)
    sig_f = exit_env.interpreter.interpret(fired.items[0])
    assert (sig_f.entry_status, sig_f.exit_status) == \
        ("NOT_EVALUATED", "FIRED")
    not_fired = h71f.feed_exit(exit_env, h6f.make_bar_event(
        "evt_a12_y", sequence_number=2), fired=False)
    sig_r = exit_env.interpreter.interpret(not_fired.items[0])
    assert (sig_r.entry_status, sig_r.exit_status) == \
        ("NOT_EVALUATED", "NOT_FIRED")
    err_env = h71f.make_exit_env()
    fed_err = h71f.feed_error(err_env, h6f.make_bar_event(
        "evt_a12_err", sequence_number=1))
    sig_err = err_env.interpreter.interpret(fed_err.items[0])
    assert (sig_err.entry_status, sig_err.exit_status) == \
        ("NOT_EVALUATED", "NOT_EVALUATED")
    assert sig_err.score is None and sig_err.threshold is None


# --- вспомогательная фабрика DC-1 из result ------------------------------


def _dc1_from_result(result):
    """DC-1, согласованный с переданным result (конверт = поля
    result; fail-closed тесты противоречивых статусов)."""
    return ds.DecisionEvent(
        decision_sha256=result["decision_sha256"],
        runtime_instance_id=result["runtime_instance_id"],
        execution_run_id=result["execution_run_id"],
        instrument_id=result["instrument_id"],
        event_id=result["event_id"],
        event_type=result["event_type"],
        sequence_number=result["sequence_number"],
        stream_epoch=result["stream_epoch"],
        state_version_after=result["state_version_after"],
        decision=result["decision"],
        result=result,
        decision_config_sha256=result["decision_config_sha256"],
        source=ds.SOURCE_INLINE,
    )
