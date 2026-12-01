# decision_engine/tests/test_h612_corrections.py
# SAMSUNG V4 — STAGE H.6.1.2. ФИНАЛЬНЫЕ КРИТИЧЕСКИЕ КОРРЕКЦИИ Decision
# Engine — регрессионные тесты СВЕРХ исходных 146 acceptance-сценариев
# и шести корректирующих тестов H.6.1.1 (H6_ACCEPTANCE_MATRIX.md без
# изменений; нормативные документы H.6.0.2 не редактируются).
#
# Три дефекта H.6.1.1, устраняемые H.6.1.2:
#
#   Блокер №1 (Q-7, §6.10): неопределённая exit-логика (INDETERMINATE)
#     имеет ПРИОРИТЕТ над ЛЮБЫМ исходом entry-логики: итог —
#     NO_DECISION / EXIT_INDETERMINATE и при Entry PASSED, и при Entry
#     BLOCKED; ENTRY_REJECTED в сценарии «Entry BLOCKED + exit
#     INDETERMINATE» запрещён. EXIT_REJECTED — только при полном
#     достоверном вычислении всех правил без срабатываний.
#
#   Блокер №2: диагностическая информация Exit Logic обязана попадать
#     в итоговый DecisionResult.conditions_trace (вместе с записями
#     Entry Logic) — без дубликатов, в детерминированном порядке,
#     deep-frozen; публичная схема DecisionResult не меняется.
#
#   Блокер №3 (P-23/P-24): DecisionStateError при обновлении состояния
#     на ЛЮБОМ пути (успешное вычисление; обработка
#     DecisionEvaluationError/DecisionResultError/общего Exception;
#     дедуп P-19) приостанавливает соответствующий runtime instance и
#     выбрасывается вызывающему коду; DECISION_ERROR и запись решения
#     в журнал не создаются; RESET восстанавливает обработку; другие
#     экземпляры не затрагиваются; журнал append-only.
#
# Имена тестов СОЗНАТЕЛЬНО не соответствуют шаблону ID матрицы
# (test_<A-L><2 цифры>_*), чтобы контроль полноты матрицы
# (test_matrix_completeness.py) продолжал находить ровно 146 исходных
# сценариев A-01…L-08.

from __future__ import annotations

import pytest

import decision_engine as de
from h6_test_fixtures import (
    DEMO_PARAMS,
    build_specification_registry,
    make_bar_event,
    make_definition_mapping,
    make_reset_event,
    unit_input,
)

pytestmark = pytest.mark.infrastructure

DEMO_OUTPUTS = {"const_value": {"value": 5.0},
                "counter": {"count": 3, "linear_value": 7.0},
                "price_delta": {"delta": 0.5}}

# --- среда: entry-тройка демо-стратегии + exit-блоки принятого
#     начального каталога (SPECIFIED, одновыходные; прецедент групп
#     F и коррекций H.6.1.1) -------------------------------------------

T12_ENTRY_BLOCKS = (
    {"instance_id": "const_value", "block_id": "test_const_output",
     "block_version": "1.0.0", "role": "entry_confirmation"},
    {"instance_id": "counter", "block_id": "test_linear_counter",
     "block_version": "1.0.0", "role": "entry_filter"},
    {"instance_id": "price_delta", "block_id": "test_last_price_delta",
     "block_version": "1.0.0", "role": "entry_filter"},
)
T12_EXIT_BLOCKS = (
    {"instance_id": "exit_stop", "block_id": "initial_stop",
     "block_version": "1.0.0", "role": "exit_rule"},
    {"instance_id": "exit_time", "block_id": "time_exit",
     "block_version": "1.0.0", "role": "exit_rule"},
    {"instance_id": "exit_target", "block_id": "fixed_target",
     "block_version": "1.0.0", "role": "exit_rule"},
)
T12_ALL_BLOCKS = T12_ENTRY_BLOCKS + T12_EXIT_BLOCKS

T12_PARAMETERS = (
    {"name": "entry_value_min", "param_type": "float", "required": True,
     "description": "p"},
    {"name": "entry_delta_veto_min", "param_type": "float",
     "required": True, "description": "p"},
    {"name": "entry_count_min", "param_type": "float", "required": True,
     "description": "p"},
    {"name": "weight_counter", "param_type": "float", "minimum": 0.0,
     "required": True, "description": "p"},
    {"name": "score_threshold", "param_type": "float", "required": True,
     "description": "p"},
)
T12_PARAMS = dict(DEMO_PARAMS)
T12_PARAMS.update({
    "exit_stop.stop_fraction": 0.02,
    "exit_time.max_bars_in_position": 10,
    "exit_target.target_fraction": 0.05,
})

T12_EXIT_RULES = {"rules": [
    {"rule_id": "r_stop", "instance_id": "exit_stop", "priority": 10},
    {"rule_id": "r_time", "instance_id": "exit_time", "priority": 20},
    {"rule_id": "r_target", "instance_id": "exit_target", "priority": 30},
]}
T12_ONE_RULE = {"rules": [
    {"rule_id": "r_stop", "instance_id": "exit_stop", "priority": 10},
]}


def _outputs(**overrides):
    outputs = {
        "const_value": {"value": 5.0},
        "counter": {"count": 3, "linear_value": 7.0},
        "price_delta": {"delta": 0.5},
    }
    outputs.update(overrides)
    return outputs


def _entry_exit_engine(strategy_id, *, exit_logic=T12_ONE_RULE,
                       entry_logic="DEFAULT"):
    """Движок с канонической entry-логикой демо-стратегии и exit-логикой
    на принятых exit-блоках каталога (одновыходные — привязка
    опциональна, P-2). entry_logic=None — exit-only документ."""
    from h6_test_fixtures import build_engine
    mapping = make_definition_mapping(
        strategy_id=strategy_id, blocks=T12_ALL_BLOCKS,
        parameters=T12_PARAMETERS, entry_logic=entry_logic,
        exit_logic=dict(exit_logic) if exit_logic is not None else None)
    return build_engine(
        mapping, T12_PARAMS,
        scoring_threshold_param=None if entry_logic is None
        else "score_threshold",
        specification_registry=build_specification_registry(
            with_initial_catalog=True))


# --- Блокер №1: приоритет Q-7 над любым исходом entry ----------------


def test_t12_q7_entry_passed_exit_indeterminate():
    """Q-7 (§6.10): Entry PASSED + exit INDETERMINATE → NO_DECISION /
    EXIT_INDETERMINATE; ENTRY_CANDIDATE запрещён; фактические статусы
    частей сохранены (entry PASSED, exit INDETERMINATE)."""
    engine = _entry_exit_engine("h612_q7_pass")
    event = make_bar_event("h612_q7_pass_bar_0001", sequence_number=1)
    result = engine.decide(unit_input(
        engine, event,
        _outputs(**{"exit_stop": {"stop_level_decl": None}})))
    assert result.decision == "NO_DECISION"
    assert [r.code for r in result.reasons] == ["EXIT_INDETERMINATE"]
    assert result.entry_part.status == "PASSED"
    assert [r.code for r in result.entry_part.reasons] == \
        ["ENTRY_GATES_PASSED"]
    assert result.exit_part.status == "INDETERMINATE"
    assert result.exit_part.fired_rules == ()
    records = engine.journal.all_records()
    assert len(records) == 1
    assert records[0]["kind"] == "NO_DECISION"


def test_t12_q7_entry_blocked_exit_indeterminate():
    """Q-7 (§6.10; коррекция H.6.1.2, Blocker №1): Entry BLOCKED + exit
    INDETERMINATE → NO_DECISION / EXIT_INDETERMINATE. ENTRY_REJECTED в
    этом сценарии ЗАПРЕЩЁН (неопределённость exit не может стать
    достоверной блокировкой entry); EXIT_REJECTED также запрещён.
    Фактические статусы частей сохранены (entry BLOCKED с
    MANDATORY_NOT_TRUE, exit INDETERMINATE)."""
    engine = _entry_exit_engine("h612_q7_block")
    event = make_bar_event("h612_q7_block_bar_0001", sequence_number=1)
    result = engine.decide(unit_input(
        engine, event,
        _outputs(**{"const_value": {"value": 3.0},   # 3.0 < 4.0 → FALSE
                    "exit_stop": {"stop_level_decl": None}})))
    # итог — NO_DECISION / EXIT_INDETERMINATE (приоритет над entry)
    assert result.decision == "NO_DECISION"
    assert [r.code for r in result.reasons] == ["EXIT_INDETERMINATE"]
    # запрещённые исходы этого сценария
    assert result.decision != "ENTRY_REJECTED"
    assert result.decision != "EXIT_REJECTED"
    assert result.decision != "ENTRY_CANDIDATE"
    # фактические статусы частей сохранены
    assert result.entry_part.status == "BLOCKED"
    assert [r.code for r in result.entry_part.reasons] == \
        ["MANDATORY_NOT_TRUE"]
    assert result.exit_part.status == "INDETERMINATE"
    assert engine.journal.all_records()[0]["kind"] == "NO_DECISION"


def test_t12_q7_control_no_exit_logic_entry_passed():
    """Контроль Q-7: exit-логика ОТСУТСТВУЕТ (NOT_EVALUATED — не
    неопределённость) + Entry PASSED → ENTRY_CANDIDATE (штатная
    entry-семантика не изменена)."""
    engine = _entry_exit_engine("h612_q7_noexit", exit_logic=None)
    event = make_bar_event("h612_q7_noexit_bar_0001", sequence_number=1)
    result = engine.decide(unit_input(engine, event, _outputs()))
    assert result.decision == "ENTRY_CANDIDATE"
    assert [r.code for r in result.reasons] == ["ENTRY_GATES_PASSED"]
    assert result.exit_part.status == "NOT_EVALUATED"


def test_t12_q7_control_exit_not_fired_entry_blocked():
    """Контроль Q-7: exit полностью оценена и НЕ сработала (все правила
    достоверны) + Entry BLOCKED → EXIT_REJECTED (приоритет первичного
    поля EXIT_* > ENTRY_*, G-9/P-27; матрица H.6.0.2); entry_part
    сохраняет BLOCKED."""
    engine = _entry_exit_engine("h612_q7_nf_blk")
    event = make_bar_event("h612_q7_nf_blk_bar_0001", sequence_number=1)
    result = engine.decide(unit_input(
        engine, event,
        _outputs(**{"const_value": {"value": 3.0},   # mandatory FALSE
                    "exit_stop": {"stop_level_decl": False}})))
    assert result.decision == "EXIT_REJECTED"
    assert [r.code for r in result.reasons] == ["EXIT_NO_RULE_FIRED"]
    assert result.exit_part.status == "NOT_FIRED"
    assert result.entry_part.status == "BLOCKED"


def test_t12_q7_control_exit_not_fired_entry_passed():
    """Контроль Q-7: exit полностью оценена и НЕ сработала + Entry
    PASSED → EXIT_REJECTED (NO_DECISION при entry PASSED и exit
    NOT_FIRED недопустим инвариантом результата; матрица H.6.0.2);
    entry_part сохраняет PASSED."""
    engine = _entry_exit_engine("h612_q7_nf_pass")
    event = make_bar_event("h612_q7_nf_pass_bar_0001", sequence_number=1)
    result = engine.decide(unit_input(
        engine, event,
        _outputs(**{"exit_stop": {"stop_level_decl": False}})))
    assert result.decision == "EXIT_REJECTED"
    assert [r.code for r in result.reasons] == ["EXIT_NO_RULE_FIRED"]
    assert result.exit_part.status == "NOT_FIRED"
    assert result.entry_part.status == "PASSED"


# --- Блокер №2: Exit Trace в итоговом DecisionResult -----------------


def test_t12_trace_entry_and_exit_present():
    """Трасса (1): Entry и Exit выполнены → итоговый
    conditions_trace содержит ОБЕ части: записи entry-условий
    (mandatory → veto → scoring) и запись exit-правила в нормативной
    схеме (condition_id=rule_id, instance_id, output_name, предикат
    is_true, value/outcome/reason)."""
    engine = _entry_exit_engine("h612_tr_basic")
    event = make_bar_event("h612_tr_basic_bar_0001", sequence_number=1)
    result = engine.decide(unit_input(
        engine, event,
        _outputs(**{"exit_stop": {"stop_level_decl": False}})))
    assert result.decision == "EXIT_REJECTED"
    ids = [e.condition_id for e in result.conditions_trace]
    # entry-часть: все три вычисленных условия; exit-часть: правило
    assert ids == ["c_const_above_min", "c_delta_too_low",
                   "c_count_enough", "r_stop"]
    # entry-записи сохраняют нормативные поля
    first = result.conditions_trace[0]
    assert first.instance_id == "const_value"
    assert first.output_name == "value"
    assert first.operator == "gt"
    assert first.value == 5.0
    assert first.operand == 4.0
    assert first.outcome == "TRUE"
    # exit-запись: полный нормативный набор диагностической информации
    rule_entry = result.conditions_trace[-1]
    assert isinstance(rule_entry, de.ConditionTraceEntry)
    assert rule_entry.condition_id == "r_stop"
    assert rule_entry.instance_id == "exit_stop"
    assert rule_entry.output_name == "stop_level_decl"
    assert rule_entry.operator == "is_true"       # предикат правила P-15
    assert rule_entry.value is False
    assert rule_entry.operand is None
    assert rule_entry.outcome == "FALSE"
    assert rule_entry.reason is None


def test_t12_trace_multiple_exit_rules_preserved():
    """Трасса (2): exit содержит несколько правил → ВСЕ
    предусмотренные диагностические записи сохранены в итоговом
    результате (сработавшее, достоверно не сработавшее и
    неопределённое правила одновременно); порядок правил — порядок
    оценки (priority asc, rule_id asc — Q-4)."""
    engine = _entry_exit_engine("h612_tr_multi", exit_logic=T12_EXIT_RULES)
    event = make_bar_event("h612_tr_multi_bar_0001", sequence_number=1)
    result = engine.decide(unit_input(
        engine, event,
        _outputs(**{"exit_stop": {"stop_level_decl": False},
                    "exit_time": {"exit_signal_decl": True},
                    "exit_target": {"target_level_decl": None}})))
    # exit FIRED (r_time) — приоритет первичного поля
    assert result.decision == "EXIT_CANDIDATE"
    rule_entries = [e for e in result.conditions_trace
                    if e.condition_id.startswith("r_")]
    assert [e.condition_id for e in rule_entries] == \
        ["r_stop", "r_time", "r_target"]
    by_id = {e.condition_id: e for e in rule_entries}
    # достоверно не сработавшее правило — FALSE без причины
    assert by_id["r_stop"].outcome == "FALSE"
    assert by_id["r_stop"].value is False
    assert by_id["r_stop"].instance_id == "exit_stop"
    assert by_id["r_stop"].output_name == "stop_level_decl"
    assert by_id["r_stop"].reason is None
    # сработавшее правило — TRUE с причиной EXIT_RULE_FIRED
    assert by_id["r_time"].outcome == "TRUE"
    assert by_id["r_time"].value is True
    assert by_id["r_time"].reason == "EXIT_RULE_FIRED"
    # неопределённое правило — INDETERMINATE с причиной EXIT_VALUE_MISSING
    assert by_id["r_target"].outcome == "INDETERMINATE"
    assert by_id["r_target"].value is None
    assert by_id["r_target"].reason == "EXIT_VALUE_MISSING"
    # части результата не изменены (публичная схема сохранена)
    assert result.exit_part.primary_rule.rule_id == "r_time"
    assert {r.rule_id for r in result.exit_part.fired_rules} == {"r_time"}


def test_t12_trace_indeterminate_reason_in_result():
    """Трасса (3): exit INDETERMINATE → причина (EXIT_VALUE_MISSING) и
    соответствующие диагностические записи присутствуют в ИТОГОВОМ
    результате (не только в вычислителе); агрегированная причина
    решения — EXIT_INDETERMINATE."""
    engine = _entry_exit_engine("h612_tr_indet")
    event = make_bar_event("h612_tr_indet_bar_0001", sequence_number=1)
    result = engine.decide(unit_input(
        engine, event,
        _outputs(**{"exit_stop": {"stop_level_decl": None}})))
    assert result.decision == "NO_DECISION"
    assert [r.code for r in result.reasons] == ["EXIT_INDETERMINATE"]
    rule_entries = [e for e in result.conditions_trace
                    if e.condition_id == "r_stop"]
    assert len(rule_entries) == 1
    rule_entry = rule_entries[0]
    assert rule_entry.outcome == "INDETERMINATE"
    assert rule_entry.reason == "EXIT_VALUE_MISSING"
    assert rule_entry.value is None
    # entry-диагностика также сохранена в той же трассе
    assert any(e.condition_id == "c_const_above_min"
               for e in result.conditions_trace)


def test_t12_trace_no_fictitious_entry_records():
    """Трасса (4): Entry отсутствует или не выполняется — фиктивные
    записи Entry НЕ создаются. (а) entry-секции нет в definition →
    трасса состоит только из записей exit-правил; (б) entry-оценка не
    выполнена (дефект вычислителя) → итоговая трасса пуста."""
    # (а) entry_logic отсутствует
    engine = _entry_exit_engine("h612_tr_noentry", entry_logic=None)
    event = make_bar_event("h612_tr_noentry_bar_0001", sequence_number=1)
    result = engine.decide(unit_input(
        engine, event,
        _outputs(**{"exit_stop": {"stop_level_decl": False}})))
    assert result.decision == "EXIT_REJECTED"
    assert result.entry_part.status == "NOT_EVALUATED"
    assert [e.condition_id for e in result.conditions_trace] == ["r_stop"]
    assert all(e.outcome != "NOT_EVALUATED"
               for e in result.conditions_trace)
    # (б) entry-оценка не выполнена (вычислитель поднял дефект)
    engine_broken = _entry_exit_engine("h612_tr_broken")

    class BrokenEntry:
        def evaluate(self, *args, **kwargs):
            raise de.DecisionEvaluationError(
                "имитация дефекта entry-вычислителя (H.6.1.2)")

    engine_broken._entry_evaluator = BrokenEntry()
    error_result = engine_broken.decide(unit_input(
        engine_broken,
        make_bar_event("h612_tr_broken_bar_0001", sequence_number=1),
        _outputs()))
    assert error_result.decision == "DECISION_ERROR"
    # ни одной записи (ни Entry, ни Exit) в трассе неоценённого решения
    assert error_result.conditions_trace == ()


def test_t12_trace_order_stable_on_replay():
    """Трасса (5): порядок записей стабилен при повторном одинаковом
    входе — два идентичных движка на одинаковом входе дают
    побитово одинаковую трассу (entry-часть, затем exit-часть) и
    одинаковый decision_sha256."""
    engine_a = _entry_exit_engine("h612_tr_order", exit_logic=T12_EXIT_RULES)
    engine_b = _entry_exit_engine("h612_tr_order", exit_logic=T12_EXIT_RULES)
    event = make_bar_event("h612_tr_order_bar_0001", sequence_number=1)
    outputs = _outputs(**{"exit_stop": {"stop_level_decl": False},
                          "exit_time": {"exit_signal_decl": True},
                          "exit_target": {"target_level_decl": False}})
    result_a = engine_a.decide(unit_input(engine_a, event, outputs))
    result_b = engine_b.decide(unit_input(engine_b, event, outputs))
    assert result_a.decision == result_b.decision == "EXIT_CANDIDATE"
    trace_a = [e.as_dict() for e in result_a.conditions_trace]
    trace_b = [e.as_dict() for e in result_b.conditions_trace]
    assert trace_a == trace_b
    # детерминированный порядок: entry-условия, затем exit-правила (Q-4)
    ids = [entry["condition_id"] for entry in trace_a]
    assert ids == ["c_const_above_min", "c_delta_too_low",
                   "c_count_enough", "r_stop", "r_time", "r_target"]
    # детерминизм hash: одинаковый вход → одинаковый decision_sha256
    assert result_a.decision_sha256 == result_b.decision_sha256


def test_t12_trace_deeply_immutable():
    """Трасса (6): трасса результата глубоко неизменяема — кортеж
    frozen-записей; попытка мутации записи/атрибута отклоняется;
    содержимое стабильно после попыток мутации; запись журнала
    deep-frozen."""
    engine = _entry_exit_engine("h612_tr_frozen")
    event = make_bar_event("h612_tr_frozen_bar_0001", sequence_number=1)
    result = engine.decide(unit_input(
        engine, event,
        _outputs(**{"exit_stop": {"stop_level_decl": False}})))
    trace = result.conditions_trace
    assert isinstance(trace, tuple)
    assert all(isinstance(e, de.ConditionTraceEntry) for e in trace)
    snapshot = [e.as_dict() for e in trace]
    # попытки мутации результата и записей трассы отклоняются
    with pytest.raises(Exception):
        result.conditions_trace = ()
    with pytest.raises(Exception):
        trace[0].value = None
    with pytest.raises(Exception):
        trace[-1].operator = "tampered"
    with pytest.raises(Exception):
        trace[-1].reason = "tampered"
    # содержимое не изменилось после попыток мутации
    assert [e.as_dict() for e in result.conditions_trace] == snapshot
    # запись журнала deep-frozen (включая трассу)
    record = engine.journal.all_records()[0]
    with pytest.raises(TypeError):
        record["result"]["conditions_trace"][0]["condition_id"] = "x"
    with pytest.raises(TypeError):
        record["result"]["conditions_trace"][0] = {}
    assert record["result"]["conditions_trace"][0]["condition_id"] == \
        "c_const_above_min"


def test_t12_trace_dedup_no_duplicate_records():
    """Трасса (требование без дубликатов): одно и то же условие,
    участвующее в mandatory и scoring-группе и вычисленное на одном
    событии с одинаковым результатом, даёт ОДНУ запись в итоговой
    трассе (объединение без дубликатов); решение не меняется."""
    entry_logic = {
        "mandatory": [{"condition_id": "c_count",
                       "instance_id": "counter", "operator": "ge",
                       "operand_param": "entry_count_min"}],
        "scoring_groups": [{"group_id": "g_dup",
                            "conditions": [{"condition_id": "c_count",
                                            "instance_id": "counter",
                                            "operator": "ge",
                                            "operand_param":
                                            "entry_count_min"}],
                            "weight_param": "weight_counter"}],
    }
    engine = _entry_exit_engine("h612_tr_dedup", exit_logic=None,
                                entry_logic=entry_logic)
    event = make_bar_event("h612_tr_dedup_bar_0001", sequence_number=1)
    result = engine.decide(unit_input(engine, event, _outputs()))
    assert result.decision == "ENTRY_CANDIDATE"
    ids = [e.condition_id for e in result.conditions_trace]
    assert ids.count("c_count") == 1, \
        f"дубликат записи условия в объединённой трассе: {ids}"


def test_t12_trace_sha256_covers_corrected_trace():
    """Трасса (hash): нормативный алгоритм decision_sha256 не изменён
    (canonical_sha256 payload без системного времени); исправленная
    трасса детерминированно входит в payload — результат с
    exit-диагностикой и результат с той же entry-диагностикой без
    exit-записи имеют РАЗНЫЕ hash при прочих равных полях."""
    engine = _entry_exit_engine("h612_tr_sha")
    event = make_bar_event("h612_tr_sha_bar_0001", sequence_number=1)
    result = engine.decide(unit_input(
        engine, event,
        _outputs(**{"exit_stop": {"stop_level_decl": False}})))
    assert result.decision == "EXIT_REJECTED"
    # воспроизведение hash принятым алгоритмом (детерминизм)
    assert de.decision_sha256_of(result) == result.decision_sha256
    # трасса детерминированно влияет на hash: без exit-записи hash иной
    full_trace = result.conditions_trace
    entry_only = tuple(e for e in full_trace
                       if e.condition_id != "r_stop")
    assert len(entry_only) == len(full_trace) - 1
    variant = de.build_decision_result(
        decision=result.decision,
        reasons=result.reasons,
        entry_part=result.entry_part,
        exit_part=result.exit_part,
        score=result.score,
        threshold=result.threshold,
        conditions_trace=entry_only,
        runtime_instance_id=result.runtime_instance_id,
        execution_run_id=result.execution_run_id,
        instrument_id=result.instrument_id,
        event_id=result.event_id,
        event_type=result.event_type,
        sequence_number=result.sequence_number,
        stream_epoch=result.stream_epoch,
        state_version_after=result.state_version_after,
        decision_config_sha256=result.decision_config_sha256)
    assert variant.decision_sha256 != result.decision_sha256


# --- Блокер №3: DecisionStateError на всех путях ----------------------

CROSSES_MANDATORY = {"mandatory": [
    {"condition_id": "c_cross", "instance_id": "counter",
     "operator": "crosses_above", "operand_param": "entry_count_min"},
]}


def _crosses_engine(strategy_id="h612_state", *, state=None):
    """Движок с CROSSES-условием: вычислимый исход CROSSES формирует
    state update → store_prev() (прецедент группы E / H.6.1.1)."""
    from h6_test_fixtures import build_engine
    return build_engine(
        make_definition_mapping(
            strategy_id=strategy_id, entry_logic=dict(CROSSES_MANDATORY),
            blocks=[{"instance_id": "counter",
                     "block_id": "test_linear_counter",
                     "block_version": "1.0.0",
                     "role": "entry_filter"}]),
        DEMO_PARAMS, scoring_threshold_param=None, state=state)


def _crosses_call(engine, linear_value, *, seq, epoch=1,
                  runtime_instance_id="rti_h6_unit"):
    event = make_bar_event(f"h612_ca_bar_{seq:04d}",
                           sequence_number=seq, stream_epoch=epoch)
    outputs = {"counter": {"count": int(linear_value),
                           "linear_value": linear_value}}
    return unit_input(engine, event, outputs, state_version_after=seq,
                      runtime_instance_id=runtime_instance_id)


def _break_store_prev(engine, message):
    """Контролируемая подмена метода состояния (прецедент H.6.1.1):
    store_prev() выбрасывает DecisionStateError."""
    def _broken_store_prev(*args, **kwargs):
        raise de.DecisionStateError(message)
    engine.state.store_prev = _broken_store_prev


def _break_store_prev_for_instance(engine, target_rid, message):
    """Контролируемая подмена метода состояния, отказ ТОЛЬКО для
    указанного runtime_instance_id (изоляция дефекта по экземпляру);
    остальные экземпляры обслуживаются исходным методом."""
    state = engine.state
    original = type(state).store_prev

    def _selective_store_prev(runtime_instance_id, stream_epoch,
                              condition_key, **kwargs):
        if runtime_instance_id == target_rid:
            raise de.DecisionStateError(message)
        return original(state, runtime_instance_id, stream_epoch,
                        condition_key, **kwargs)

    state.store_prev = _selective_store_prev


def _assert_no_decision_record_for(engine, event_id):
    for record in engine.journal.all_records():
        assert not (record["event_id"] == event_id and
                    record["result"] is not None), \
            f"журнал содержит запись решения для события {event_id!r}"


def test_t12_state_error_normal_path_suspends():
    """StateError (1): DecisionStateError при обычном обновлении
    состояния → экземпляр приостановлен, исключение выброшено;
    DECISION_ERROR не создан; запись решения в журнал не добавлена."""
    engine = _crosses_engine("h612_se_normal")
    first = engine.decide(_crosses_call(engine, 11.0, seq=1))
    assert first.decision == "ENTRY_REJECTED"
    assert engine.journal.count() == 1
    _break_store_prev(engine, "отказ состояния store_prev (H.6.1.2)")
    try:
        with pytest.raises(de.DecisionStateError):
            engine.decide(_crosses_call(engine, 12.0, seq=2))
    finally:
        del engine.state.store_prev
    # экземпляр приостановлен
    assert engine.state.is_suspended("rti_h6_unit")
    assert engine.state.suspension_reason("rti_h6_unit") is not None
    # журнал: новой записи решения нет, DECISION_ERROR нет
    assert engine.journal.count() == 1
    assert not any(rec["decision"] == "DECISION_ERROR"
                   for rec in engine.journal.all_records())
    _assert_no_decision_record_for(engine, "h612_ca_bar_0002")


def test_t12_state_error_from_evaluation_error_handler():
    """StateError (2): DecisionStateError при обновлении состояния ИЗ
    ВЕТКИ DecisionEvaluationError (exit-вычислитель поднял дефект
    после успешного entry с CROSSES-updates) → тот же результат:
    экземпляр приостановлен, выброшен ИМЕННО DecisionStateError
    (не DecisionEvaluationError, не DECISION_ERROR), записи решения
    в журнале нет."""
    engine = _crosses_engine("h612_se_eval")
    first = engine.decide(_crosses_call(engine, 11.0, seq=1))
    assert first.decision == "ENTRY_REJECTED"
    assert engine.journal.count() == 1
    _break_store_prev(engine, "отказ состояния store_prev (H.6.1.2)")

    class BrokenExit:
        def evaluate(self, *args, **kwargs):
            raise de.DecisionEvaluationError(
                "имитация дефекта exit-вычислителя (H.6.1.2)")

    engine._exit_evaluator = BrokenExit()
    try:
        with pytest.raises(de.DecisionStateError):
            engine.decide(_crosses_call(engine, 12.0, seq=2))
    finally:
        del engine.state.store_prev
        engine._exit_evaluator = de.ExitLogicEvaluator()
    assert engine.state.is_suspended("rti_h6_unit")
    assert engine.journal.count() == 1
    assert not any(rec["decision"] == "DECISION_ERROR"
                   for rec in engine.journal.all_records())
    _assert_no_decision_record_for(engine, "h612_ca_bar_0002")


def test_t12_state_error_from_result_error_handler():
    """StateError (3): DecisionStateError при обновлении состояния ИЗ
    ВЕТКИ DecisionResultError (сборка результата подняла дефект после
    успешного entry с CROSSES-updates) → тот же результат:
    экземпляр приостановлен, выброшен ИМЕННО DecisionStateError,
    записи решения в журнале нет."""
    engine = _crosses_engine("h612_se_res")
    first = engine.decide(_crosses_call(engine, 11.0, seq=1))
    assert first.decision == "ENTRY_REJECTED"
    assert engine.journal.count() == 1
    _break_store_prev(engine, "отказ состояния store_prev (H.6.1.2)")

    def _broken_build_result(*args, **kwargs):
        raise de.DecisionResultError(
            "имитация дефекта сборки результата (H.6.1.2)")

    engine._build_result = _broken_build_result
    try:
        with pytest.raises(de.DecisionStateError):
            engine.decide(_crosses_call(engine, 12.0, seq=2))
    finally:
        del engine.state.store_prev
        del engine._build_result
    assert engine.state.is_suspended("rti_h6_unit")
    assert engine.journal.count() == 1
    assert not any(rec["decision"] == "DECISION_ERROR"
                   for rec in engine.journal.all_records())
    _assert_no_decision_record_for(engine, "h612_ca_bar_0002")


def test_t12_state_error_blocks_following_events():
    """StateError (4): после ошибки новое корректное событие ТОГО ЖЕ
    экземпляра заблокировано гейтом приостановки (DecisionStateError,
    решений нет, журнал не растёт)."""
    engine = _crosses_engine("h612_se_block")
    engine.decide(_crosses_call(engine, 11.0, seq=1))
    _break_store_prev(engine, "отказ состояния (H.6.1.2)")
    with pytest.raises(de.DecisionStateError):
        engine.decide(_crosses_call(engine, 12.0, seq=2))
    del engine.state.store_prev
    blocked_count = engine.journal.count()
    with pytest.raises(de.DecisionStateError) as gate_error:
        engine.decide(_crosses_call(engine, 13.0, seq=3))
    assert "приостановлены" in str(gate_error.value)
    assert engine.journal.count() == blocked_count
    _assert_no_decision_record_for(engine, "h612_ca_bar_0003")


def test_t12_state_error_other_instance_unaffected():
    """StateError (5): состояние и обработка ДРУГОГО runtime instance
    не затрагиваются — отказ store_prev ограничен экземпляром
    rti_h6_unit: его обработка приостановлена, экземпляр rti_other
    продолжает работать на том же состоянии/движке, приостановлен
    только rti_h6_unit."""
    engine = _crosses_engine("h612_se_iso")
    first = engine.decide(_crosses_call(engine, 11.0, seq=1))
    assert first.decision == "ENTRY_REJECTED"
    # отказ состояния ТОЛЬКО для rti_h6_unit
    _break_store_prev_for_instance(engine, "rti_h6_unit",
                                   "отказ состояния rti_h6_unit "
                                   "(H.6.1.2)")
    with pytest.raises(de.DecisionStateError):
        engine.decide(_crosses_call(engine, 12.0, seq=2))
    del engine.state.store_prev
    assert engine.state.is_suspended("rti_h6_unit")
    # приостановлен ТОЛЬКО экземпляр-владелец ошибки
    suspended = engine.state.snapshot()["suspended"]
    assert list(suspended.keys()) == ["rti_h6_unit"]
    # другой экземпляр продолжает работать (первое наблюдение — FALSE)
    other = engine.decide(_crosses_call(engine, 20.0, seq=3,
                                        runtime_instance_id="rti_other"))
    assert other is not None
    assert other.runtime_instance_id == "rti_other"
    assert other.decision == "ENTRY_REJECTED"
    # состояние другого экземпляра изолировано и не затронуто
    assert engine.state.instance_records("rti_other") == 1
    assert engine.state.event_seen(
        "rti_other", 1, "h612_ca_bar_0003")
    # журнал: решения обоих экземпляров присутствуют, ошибки нет
    decisions = [(rec["runtime_instance_id"], rec["kind"])
                 for rec in engine.journal.all_records()
                 if rec["result"] is not None]
    assert ("rti_h6_unit", "ENTRY_REJECTED") in decisions
    assert ("rti_other", "ENTRY_REJECTED") in decisions
    assert not any(rec["decision"] == "DECISION_ERROR"
                   for rec in engine.journal.all_records())


def test_t12_state_error_reset_restores_processing():
    """StateError (6): RESET (kind="reset") восстанавливает обработку
    согласно нормативной последовательности H.6.0.2: приостановка
    снята, события новой эпохи обрабатываются; журнал append-only
    (история решений + запись RESET сохранены)."""
    engine = _crosses_engine("h612_se_reset")
    engine.decide(_crosses_call(engine, 11.0, seq=1))
    _break_store_prev(engine, "отказ состояния (H.6.1.2)")
    with pytest.raises(de.DecisionStateError):
        engine.decide(_crosses_call(engine, 12.0, seq=2))
    del engine.state.store_prev
    # блокировка до сброса
    with pytest.raises(de.DecisionStateError):
        engine.decide(_crosses_call(engine, 13.0, seq=3))
    # внешний RESET владельцем
    reset_event = make_reset_event("h612_ca_reset_0001", sequence_number=4)
    assert engine.decide(unit_input(engine, reset_event, {},
                                    kind="reset")) is None
    assert not engine.state.is_suspended("rti_h6_unit")
    # восстановление обработки в НОВОЙ эпохе
    recovery = engine.decide(_crosses_call(engine, 13.0, seq=5, epoch=2))
    assert recovery is not None
    assert recovery.decision == "ENTRY_REJECTED"
    assert recovery.stream_epoch == 2
    # append-only: история решений сохранена + добавлена запись RESET
    records = engine.journal.all_records()
    assert sum(1 for rec in records if rec["kind"] == "ENTRY_REJECTED") == 2
    assert sum(1 for rec in records if rec["kind"] == "reset") == 1


def test_t12_evaluation_error_control_still_decision_error():
    """StateError (7, контроль): обычный DecisionEvaluationError без
    сопутствующего StateError по-прежнему формирует нормативный
    DECISION_ERROR одного события; экземпляр НЕ приостановлен;
    следующее независимое событие обрабатывается нормально."""
    engine = _crosses_engine("h612_se_evalctl")
    first = engine.decide(_crosses_call(engine, 11.0, seq=1))
    assert first.decision == "ENTRY_REJECTED"
    original = engine._entry_evaluator

    class BrokenEntry:
        def evaluate(self, *args, **kwargs):
            raise de.DecisionEvaluationError(
                "имитация дефекта entry-вычислителя (H.6.1.2)")

    engine._entry_evaluator = BrokenEntry()
    error_result = engine.decide(_crosses_call(engine, 12.0, seq=2))
    assert error_result.decision == "DECISION_ERROR"
    assert [r.code for r in error_result.reasons] == \
        ["DECISION_INTERNAL_ERROR"]
    # StateError-семантика не задействована: экземпляр не приостановлен
    assert not engine.state.is_suspended("rti_h6_unit")
    # обработка независимых последующих событий продолжается
    engine._entry_evaluator = original
    third = engine.decide(_crosses_call(engine, 13.0, seq=3))
    assert third.decision == "ENTRY_REJECTED"
    kinds = [rec["kind"] for rec in engine.journal.all_records()]
    assert kinds.count("DECISION_ERROR") == 1
    assert kinds.count("ENTRY_REJECTED") == 2


def test_t12_state_error_no_journal_record():
    """StateError (8): DecisionJournal не получает запись результата
    для события, завершившегося DecisionStateError; digest журнала до
    и после неудачной попытки совпадает (append-only: ничего не
    добавлено и не изменено)."""
    engine = _crosses_engine("h612_se_journal")
    first = engine.decide(_crosses_call(engine, 11.0, seq=1))
    assert first.decision == "ENTRY_REJECTED"
    digest_before = engine.journal.digest()
    count_before = engine.journal.count()
    _break_store_prev(engine, "отказ состояния (H.6.1.2)")
    try:
        with pytest.raises(de.DecisionStateError):
            engine.decide(_crosses_call(engine, 12.0, seq=2))
    finally:
        del engine.state.store_prev
    # журнал не изменился ни по составу, ни по digest
    assert engine.journal.count() == count_before
    assert engine.journal.digest() == digest_before
    records = engine.journal.all_records()
    assert len(records) == 1
    assert records[0]["event_id"] == "h612_ca_bar_0001"
    assert not any(rec["event_id"] == "h612_ca_bar_0002"
                   for rec in records)
    assert not any(rec["decision"] == "DECISION_ERROR"
                   for rec in records)
