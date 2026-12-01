# decision_engine/tests/test_h611_corrections.py
# SAMSUNG V4 — STAGE H.6.1.1 (ред. H.6.1.2). Критические коррекции
# Decision Engine — регрессионные тесты СВЕРХ исходных 146
# acceptance-сценариев (H6_ACCEPTANCE_MATRIX.md без изменений;
# нормативные документы H.6.0.2 не редактируются).
#
# Два нарушения нормативной семантики H.6.0.2, устраняемые H.6.1.1
# (редакция ожиданий — H.6.1.2):
#
#   1. Q-7 (H6_DECISION_SEMANTICS_MATRIX.md §6.10): неопределённая
#      exit-логика (статус INDETERMINATE) обязана давать NO_DECISION с
#      единственной агрегированной причиной EXIT_INDETERMINATE и имеет
#      ПРИОРИТЕТ над ЛЮБЫМ исходом entry-гейтов — при успешно
#      пройденных (PASSED) и при достоверно заблокированных (BLOCKED)
#      [уточнение H.6.1.2, Blocker №1: ENTRY_REJECTED при
#      неопределённости exit запрещён]. ENTRY_CANDIDATE и
#      EXIT_REJECTED при неопределённости exit запрещены. Отсутствие
#      exit-логики в definition (NOT_EVALUATED) — НЕ неопределённость:
#      штатная entry-семантика сохраняется.
#
#   2. P-23/P-24 (H6_DECISION_ENGINE_ARCHITECTURE_TZ_DRAFT.md §5.1,
#      errors.py): DecisionStateError НЕ перехватывается общим
#      обработчиком и НЕ превращается в DECISION_ERROR: обычный
#      DecisionResult не создаётся, запись решения в журнал не
#      выполняется (журнал append-only), экземпляр приостанавливается
#      до явного внешнего сброса владельцем (RESET kind="reset"
#      восстанавливает обработку), исходная ошибка выбрасывается
#      дальше. DecisionEvaluationError по-прежнему → DECISION_ERROR
#      одного события с продолжением обработки независимых событий.
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.
#
# Имена тестов СОЗНАТЕЛЬНО не соответствуют шаблону ID матрицы
# (test_<A-L><2 цифры>_*), чтобы контроль полноты матрицы
# (test_matrix_completeness.py) продолжал находить ровно 146
# исходных сценариев A-01…L-08.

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

# Блоки Q-7-среды: entry-тройка демо-стратегии + exit-блоки принятого
# начального каталога (SPECIFIED, одновыходные; прецедент группы F)
Q7_ENTRY_BLOCKS = (
    {"instance_id": "const_value", "block_id": "test_const_output",
     "block_version": "1.0.0", "role": "entry_confirmation"},
    {"instance_id": "counter", "block_id": "test_linear_counter",
     "block_version": "1.0.0", "role": "entry_filter"},
    {"instance_id": "price_delta", "block_id": "test_last_price_delta",
     "block_version": "1.0.0", "role": "entry_filter"},
)
Q7_EXIT_BLOCKS = (
    {"instance_id": "exit_stop", "block_id": "initial_stop",
     "block_version": "1.0.0", "role": "exit_rule"},
    {"instance_id": "exit_time", "block_id": "time_exit",
     "block_version": "1.0.0", "role": "exit_rule"},
    {"instance_id": "exit_target", "block_id": "fixed_target",
     "block_version": "1.0.0", "role": "exit_rule"},
)
Q7_ALL_BLOCKS = Q7_ENTRY_BLOCKS + Q7_EXIT_BLOCKS

Q7_PARAMETERS = (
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
Q7_PARAMS = dict(DEMO_PARAMS)
Q7_PARAMS.update({
    "exit_stop.stop_fraction": 0.02,
    "exit_time.max_bars_in_position": 10,
    "exit_target.target_fraction": 0.05,
})

Q7_EXIT_LOGIC = {"rules": [
    {"rule_id": "r_stop", "instance_id": "exit_stop", "priority": 10},
]}


def _q7_outputs(**overrides):
    outputs = {
        "const_value": {"value": 5.0},
        "counter": {"count": 3, "linear_value": 7.0},
        "price_delta": {"delta": 0.5},
    }
    outputs.update(overrides)
    return outputs


def _entry_exit_engine(strategy_id, *, exit_logic=Q7_EXIT_LOGIC):
    """Движок с канонической entry-логикой демо-стратегии (DEFAULT) и
    exit-логикой на принятом initial_stop (одновыходный блок —
    привязка опциональна, P-2)."""
    from h6_test_fixtures import build_engine
    mapping = make_definition_mapping(
        strategy_id=strategy_id, blocks=Q7_ALL_BLOCKS,
        parameters=Q7_PARAMETERS, entry_logic="DEFAULT",
        exit_logic=dict(exit_logic) if exit_logic is not None else None)
    return build_engine(mapping, Q7_PARAMS,
                        scoring_threshold_param="score_threshold",
                        specification_registry=build_specification_registry(
                            with_initial_catalog=True))


# --- исправление №1 (Q-7) ------------------------------------------------------


def test_q7_exit_indeterminate_overrides_entry_candidate():
    """Q-7 (H.6.1.1): entry-гейты и scoring успешно пройдены (PASSED),
    exit-правило получает INDETERMINATE (выход None → EXIT_VALUE_MISSING)
    → итоговое решение NO_DECISION с единственной агрегированной причиной
    EXIT_INDETERMINATE. ENTRY_CANDIDATE не выдаётся (неопределённость не
    может стать разрешением на вход), EXIT_REJECTED не выдаётся (Q-7:
    «как будто все условия достоверно оценены» — запрещено).
    entry_part/exit_part сохраняют фактические статусы; журнал содержит
    именно NO_DECISION."""
    engine = _entry_exit_engine("h6_h611_q7")
    event = make_bar_event("h611_q7_bar_0001", sequence_number=1)
    result = engine.decide(unit_input(
        engine, event,
        _q7_outputs(**{"exit_stop": {"stop_level_decl": None}})))
    # итоговое решение: NO_DECISION (не ENTRY_CANDIDATE, не EXIT_REJECTED)
    assert result.decision == "NO_DECISION"
    assert [r.code for r in result.reasons] == ["EXIT_INDETERMINATE"]
    # entry_part сохраняет фактический статус PASSED
    assert result.entry_part.status == "PASSED"
    assert [r.code for r in result.entry_part.reasons] == \
        ["ENTRY_GATES_PASSED"]
    # exit_part сохраняет INDETERMINATE; сработавших правил нет
    assert result.exit_part.status == "INDETERMINATE"
    assert result.exit_part.fired_rules == ()
    assert result.exit_part.primary_rule is None
    assert [r.code for r in result.exit_part.reasons] == \
        ["EXIT_INDETERMINATE"]
    # подробности exit-оценки доступны в trace вычислителя exit
    # (прецедент F-14): правило с выходом None → INDETERMINATE /
    # EXIT_VALUE_MISSING
    exit_evaluation = de.ExitLogicEvaluator().evaluate(
        Q7_EXIT_LOGIC, resolved_rule_outputs={"r_stop": "stop_level_decl"},
        block_outputs=_q7_outputs(**{"exit_stop":
                                     {"stop_level_decl": None}}))
    assert exit_evaluation.status == "INDETERMINATE"
    assert exit_evaluation.trace[0]["rule_id"] == "r_stop"
    assert exit_evaluation.trace[0]["outcome"] == "INDETERMINATE"
    assert exit_evaluation.trace[0]["reason"] == "EXIT_VALUE_MISSING"
    # entry-подробности в conditions_trace результата сохранены
    assert result.conditions_trace, \
        "entry-трасса условий обязана сохраняться в результате"
    # журнал: записан именно NO_DECISION
    records = engine.journal.all_records()
    assert len(records) == 1
    assert records[0]["kind"] == "NO_DECISION"
    assert records[0]["decision"] == "NO_DECISION"
    assert records[0]["event_id"] == "h611_q7_bar_0001"


def test_q7_control_entry_candidate_without_exit_logic():
    """Контроль Q-7 (H.6.1.1): при ОТСУТСТВИИ exit-логики в definition
    (exit NOT_EVALUATED — штатная причина, не неопределённость)
    успешный entry по-прежнему даёт ENTRY_CANDIDATE (семантика entry не
    изменена)."""
    engine = _entry_exit_engine("h6_h611_q7ctl", exit_logic=None)
    event = make_bar_event("h611_q7ctl_bar_0001", sequence_number=1)
    result = engine.decide(unit_input(engine, event, _q7_outputs()))
    assert result.decision == "ENTRY_CANDIDATE"
    assert [r.code for r in result.reasons] == ["ENTRY_GATES_PASSED"]
    assert result.entry_part.status == "PASSED"
    assert result.exit_part.status == "NOT_EVALUATED"
    records = engine.journal.all_records()
    assert len(records) == 1
    assert records[0]["kind"] == "ENTRY_CANDIDATE"


def test_q7_exit_indeterminate_overrides_entry_rejected():
    """Контроль Q-7 (исправление ошибочного ожидания H.6.1.1 — коррекция
    H.6.1.2, Blocker №1): при надёжно вычисленном блокирующем mandatory
    (entry BLOCKED) и неопределённом exit итог — NO_DECISION с
    единственной агрегированной причиной EXIT_INDETERMINATE. Правило
    Q-7 (§6.10) имеет ПРИОРИТЕТ над любым исходом entry-логики:
    ENTRY_REJECTED в этом сценарии ЗАПРЕЩЁН (неопределённость exit не
    может стать достоверной блокировкой entry), EXIT_REJECTED при
    неопределённости также запрещён. Фактические статусы частей
    сохраняются: entry_part BLOCKED (MANDATORY_NOT_TRUE), exit_part
    INDETERMINATE; журнал содержит именно NO_DECISION."""
    engine = _entry_exit_engine("h6_h611_q7bl")
    event = make_bar_event("h611_q7bl_bar_0001", sequence_number=1)
    result = engine.decide(unit_input(
        engine, event,
        _q7_outputs(**{"const_value": {"value": 3.0},   # 3.0 < 4.0 → FALSE
                       "exit_stop": {"stop_level_decl": None}})))
    # итоговое решение: NO_DECISION / EXIT_INDETERMINATE (приоритет Q-7);
    # ENTRY_REJECTED запрещён нормативным правилом Q-7 (§6.10)
    assert result.decision == "NO_DECISION"
    assert [r.code for r in result.reasons] == ["EXIT_INDETERMINATE"]
    # фактический статус entry-части сохранён (BLOCKED)
    assert result.entry_part.status == "BLOCKED"
    assert [r.code for r in result.entry_part.reasons] == \
        ["MANDATORY_NOT_TRUE"]
    # фактический статус exit-части сохранён (INDETERMINATE)
    assert result.exit_part.status == "INDETERMINATE"
    assert [r.code for r in result.exit_part.reasons] == \
        ["EXIT_INDETERMINATE"]
    # журнал: записан именно NO_DECISION (не ENTRY_REJECTED)
    records = engine.journal.all_records()
    assert len(records) == 1
    assert records[0]["kind"] == "NO_DECISION"
    assert records[0]["decision"] == "NO_DECISION"
    assert records[0]["event_id"] == "h611_q7bl_bar_0001"


# --- исправление №2 (P-23/P-24) -------------------------------------------------


CROSSES_MANDATORY = {"mandatory": [
    {"condition_id": "c_cross", "instance_id": "counter",
     "operator": "crosses_above", "operand_param": "entry_count_min"},
]}


def _crosses_engine(strategy_id="h6_h611_state"):
    """Движок с CROSSES-условием (прецедент группы E): вычислимый исход
    CROSSES формирует state update → store_prev()."""
    from h6_test_fixtures import build_engine
    return build_engine(
        make_definition_mapping(
            strategy_id=strategy_id, entry_logic=dict(CROSSES_MANDATORY),
            blocks=[{"instance_id": "counter",
                     "block_id": "test_linear_counter",
                     "block_version": "1.0.0", "role": "entry_filter"}]),
        DEMO_PARAMS, scoring_threshold_param=None)


def _crosses_call(engine, linear_value, *, seq, epoch=1):
    event = make_bar_event(f"h611_ca_bar_{seq:04d}", sequence_number=seq,
                           stream_epoch=epoch)
    outputs = {"counter": {"count": int(linear_value),
                           "linear_value": linear_value}}
    return unit_input(engine, event, outputs, state_version_after=seq)


def _break_store_prev(engine, message):
    """Контролируемая подмена метода состояния (по условию задачи):
    store_prev() выбрасывает DecisionStateError. Возвращает исходный
    метод для восстановления."""
    def _broken_store_prev(*args, **kwargs):
        raise de.DecisionStateError(message)
    engine.state.store_prev = _broken_store_prev


def test_state_error_store_prev_not_masked():
    """Тест A (P-23/P-24, H.6.1.1): DecisionStateError при store_prev()
    во время применения state updates НЕ превращается в DECISION_ERROR:
    decide() выбрасывает именно DecisionStateError; в журнале нет
    DECISION_ERROR для этого события и вообще нет новой записи; обычный
    DecisionResult не создан; экземпляр приостановлен."""
    engine = _crosses_engine()
    # корректный первый ход: создаёт prev-запись и запись журнала
    first = engine.decide(_crosses_call(engine, 11.0, seq=1))
    assert first.decision == "ENTRY_REJECTED"
    assert engine.journal.count() == 1
    # контролируемая подмена состояния
    _break_store_prev(engine, "имитация расстройки состояния при "
                              "store_prev (H.6.1.1)")
    try:
        with pytest.raises(de.DecisionStateError):
            engine.decide(_crosses_call(engine, 12.0, seq=2))
    finally:
        del engine.state.store_prev          # снятие подмены
    # журнал: новая запись решения НЕ создана, DECISION_ERROR отсутствует
    assert engine.journal.count() == 1
    assert not any(rec["decision"] == "DECISION_ERROR"
                   for rec in engine.journal.all_records())
    # обычный DecisionResult для события не существует; экземпляр
    # приостановлен
    assert engine.state.is_suspended("rti_h6_unit")
    assert engine.state.suspension_reason("rti_h6_unit") is not None


def test_state_error_blocks_until_external_reset():
    """Тест B (P-23/P-24, H.6.1.1): после StateError новое корректное
    событие того же экземпляра отклоняется (DecisionStateError, решений
    нет, журнал не растёт); предусмотренный внешний RESET
    (kind="reset") восстанавливает обработку в новой эпохе; журнал
    остаётся append-only (история решений не очищается)."""
    engine = _crosses_engine()
    engine.decide(_crosses_call(engine, 11.0, seq=1))
    _break_store_prev(engine, "имитация расстройки состояния (H.6.1.1)")
    with pytest.raises(de.DecisionStateError):
        engine.decide(_crosses_call(engine, 12.0, seq=2))
    del engine.state.store_prev

    # 2. новое корректное событие тому же экземпляру — отклоняется гейтом
    # приостановки (P-24/H-07)
    with pytest.raises(de.DecisionStateError) as gate_error:
        engine.decide(_crosses_call(engine, 13.0, seq=3))
    assert "приостановлены" in str(gate_error.value)
    assert engine.journal.count() == 1          # результата нет

    # 3. предусмотренный внешний RESET владельцем
    reset_event = make_reset_event("h611_ca_reset_0001", sequence_number=4)
    assert engine.decide(unit_input(engine, reset_event, {},
                                    kind="reset")) is None
    assert not engine.state.is_suspended("rti_h6_unit")
    records = engine.journal.all_records()
    # append-only: история решений сохранена + добавлена запись RESET
    assert sum(1 for rec in records
               if rec["kind"] == "ENTRY_REJECTED") == 1
    assert sum(1 for rec in records if rec["kind"] == "reset") == 1

    # 4. восстановление обработки в НОВОЙ эпохе
    recovery = engine.decide(_crosses_call(engine, 13.0, seq=5, epoch=2))
    assert recovery is not None
    assert recovery.decision == "ENTRY_REJECTED"   # первое наблюдение эпохи
    assert recovery.stream_epoch == 2
    assert not engine.state.is_suspended("rti_h6_unit")


def test_eval_error_control_decision_error_continues():
    """Тест C (контроль P-23/P-24, H.6.1.1): обычная ошибка вычислителя
    (DecisionEvaluationError) по-прежнему превращается в DECISION_ERROR
    ОДНОГО события (запись в журнале есть), экземпляр НЕ приостанавливается,
    следующее независимое событие обрабатывается нормально."""
    from h6_test_fixtures import build_engine
    engine = build_engine(
        make_definition_mapping(strategy_id="h6_h611_ctl"),
        DEMO_PARAMS, scoring_threshold_param="score_threshold")
    original = engine._entry_evaluator
    first = engine.decide(unit_input(
        engine, make_bar_event("h611_ctl_bar_0001", sequence_number=1),
        DEMO_OUTPUTS))
    assert first.decision == "ENTRY_CANDIDATE"

    class Broken:
        def evaluate(self, *args, **kwargs):
            raise de.DecisionEvaluationError(
                "имитация дефекта вычислителя (H.6.1.1)")

    engine._entry_evaluator = Broken()
    error_result = engine.decide(unit_input(
        engine, make_bar_event("h611_ctl_bar_0002", sequence_number=2),
        DEMO_OUTPUTS, state_version_after=2))
    assert error_result.decision == "DECISION_ERROR"
    assert [r.code for r in error_result.reasons] == \
        ["DECISION_INTERNAL_ERROR"]
    # StateError-семантика не задействована: экземпляр не приостановлен
    assert not engine.state.is_suspended("rti_h6_unit")
    # обработка независимых последующих событий продолжается
    engine._entry_evaluator = original
    third = engine.decide(unit_input(
        engine, make_bar_event("h611_ctl_bar_0003", sequence_number=3),
        DEMO_OUTPUTS, state_version_after=3))
    assert third.decision == "ENTRY_CANDIDATE"
    kinds = [rec["decision"] for rec in engine.journal.all_records()]
    assert kinds.count("DECISION_ERROR") == 1
    assert kinds.count("ENTRY_CANDIDATE") == 2
