# decision_engine/tests/test_h613_corrections.py
# SAMSUNG V4 — STAGE H.6.1.3. ФИНАЛЬНАЯ КОРРЕКЦИЯ ПОРЯДКА ОПЕРАЦИЙ
# (STATE-ERROR ORDERING) — регрессионные тесты СВЕРХ исходных 146
# acceptance-сценариев, шести корректирующих тестов H.6.1.1 и
# двадцати одного регрессионного теста H.6.1.2 (H6_ACCEPTANCE_MATRIX.md
# без изменений; нормативные документы H.6.0.2 не редактируются).
#
# Дефект H.6.1.2, устраняемый H.6.1.3: в трёх обработчиках ошибок
# decide() (except DecisionEvaluationError / except
# DecisionResultError / except Exception) объект DECISION_ERROR
# создавался (_build_error_result) ДО обновления состояния
# (_apply_state_updates_safely). Если обновление состояния
# выбрасывало DecisionStateError, объект DECISION_ERROR УЖЕ был
# создан — это противоречит контракту H.6.1.2 (Blocker №3): при
# DecisionStateError обычный DecisionResult для данного события не
# должен создаваться.
#
# Требуемый порядок (коррекция H.6.1.3):
#   1. _apply_state_updates_safely();
#   2. DecisionStateError → экземпляр приостановлен, исходная
#      DecisionStateError выброшена вызывающему коду; DecisionResult
#      не создан, DECISION_ERROR не создан, записи решения в журнале
#      нет;
#   3. только при УСПЕШНОМ обновлении состояния — предусмотренный
#      DECISION_ERROR через _build_error_result().
#
# Контроль отсутствия вызова _build_error_result() выполняется
# КОНТРОЛИРУЕМОЙ ПОДМЕНОЙ метода со счётчиком вызовов (требование
# ТЗ H.6.1.3 §4) — проверки одного лишь журнала недостаточно.
#
# Имена тестов СОЗНАТЕЛЬНО не соответствуют шаблону ID матрицы
# (test_<A-L><2 цифры>_*), чтобы контроль полноты матрицы
# (test_matrix_completeness.py) продолжал находить ровно 146 исходных
# сценариев A-01…L-08 (прецедент test_h612_corrections.py).

from __future__ import annotations

import pytest

import decision_engine as de
from h6_test_fixtures import (
    DEMO_PARAMS,
    make_definition_mapping,
    make_reset_event,
    unit_input,
)

pytestmark = pytest.mark.infrastructure

# --- среда: CROSSES-условие (прецедент группы E / коррекций
#     H.6.1.1/H.6.1.2): вычислимый исход CROSSES формирует state
#     update → store_prev() в _apply_state_updates_safely -------------

CROSSES_MANDATORY = {"mandatory": [
    {"condition_id": "c_cross", "instance_id": "counter",
     "operator": "crosses_above", "operand_param": "entry_count_min"},
]}


def _crosses_engine(strategy_id="h613_order"):
    """Движок с CROSSES-условием: entry-вычисление успешно собирает
    state updates ДО инжекции сбоя в try-тело — обновления должны
    дойти до _apply_state_updates_safely в обработчике ошибки."""
    from h6_test_fixtures import build_engine
    return build_engine(
        make_definition_mapping(
            strategy_id=strategy_id, entry_logic=dict(CROSSES_MANDATORY),
            blocks=[{"instance_id": "counter",
                     "block_id": "test_linear_counter",
                     "block_version": "1.0.0",
                     "role": "entry_filter"}]),
        DEMO_PARAMS, scoring_threshold_param=None)


def _crosses_call(engine, linear_value, *, seq, epoch=1,
                  runtime_instance_id="rti_h6_unit"):
    event = _bar_event(f"h613_ca_bar_{seq:04d}",
                       sequence_number=seq, stream_epoch=epoch)
    outputs = {"counter": {"count": int(linear_value),
                           "linear_value": linear_value}}
    return unit_input(engine, event, outputs, state_version_after=seq,
                      runtime_instance_id=runtime_instance_id)


def _bar_event(event_id, *, sequence_number, stream_epoch):
    from h6_test_fixtures import make_bar_event
    return make_bar_event(event_id, sequence_number=sequence_number,
                          stream_epoch=stream_epoch)


def _break_store_prev_from_call(engine, *, allow_first, message):
    """Контролируемая подмена метода состояния (прецедент H.6.1.1/
    H.6.1.2): store_prev() выбрасывает DecisionStateError, начиная с
    вызова номер allow_first+1; первые allow_first вызовов обслуживаются
    исходным методом. allow_first=0 — отказ с первого вызова
    (сценарии DecisionEvaluationError/Exception: exit-вычислитель
    падает ДО обновления состояния в try-теле, первый вызов store_prev
    выполняется в обработчике). allow_first=1 — сценарий
    DecisionResultError: обновление состояния в try-теле УСПЕШНО
    (1-й вызов), сборка результата падает DecisionResultError, и
    отказ store_prev происходит УЖЕ ВНУТРИ обработчика (2-й вызов)."""
    state = engine.state
    original = type(state).store_prev
    counter = {"calls": 0}

    def _broken_store_prev(runtime_instance_id, stream_epoch,
                           condition_key, **kwargs):
        counter["calls"] += 1
        if counter["calls"] > allow_first:
            raise de.DecisionStateError(message)
        return original(state, runtime_instance_id, stream_epoch,
                        condition_key, **kwargs)

    engine.state.store_prev = _broken_store_prev


class _BrokenExit:
    """Exit-вычислитель, выбрасывающий заданное исключение ПОСЛЕ
    успешного entry-вычисления (state updates уже собраны).
    exc_type=DecisionEvaluationError → ветка except
    DecisionEvaluationError; exc_type=RuntimeError (любое исключение
    вне иерархии Decision*) → ветка except Exception."""

    def __init__(self, exc_type, message) -> None:
        self._exc_type = exc_type
        self._message = message

    def evaluate(self, *args, **kwargs):
        raise self._exc_type(self._message)


def _broken_build_result(*args, **kwargs):
    """Подмена сборки результата: DecisionResultError → ветка except
    DecisionResultError (прецедент H.6.1.2)."""
    raise de.DecisionResultError(
        "имитация дефекта сборки результата (H.6.1.3)")


def _count_error_result_calls(engine):
    """Контролируемая подмена _build_error_result со счётчиком вызовов
    (требование ТЗ H.6.1.3 §4): обёртка делегирует исходному методу и
    фиксирует reason_code каждого вызова. Недостаточно проверять
    только итоговый журнал — счётчик доказывает, что объект
    DECISION_ERROR не строился вовсе. Возвращает список-счётчик."""
    calls = []
    original = type(engine)._build_error_result

    def _counting_build_error_result(*args, **kwargs):
        calls.append(kwargs.get("reason_code"))
        return original(engine, *args, **kwargs)

    engine._build_error_result = _counting_build_error_result
    return calls


def _inject_failure(engine, failure):
    """Инжекция сбоя в try-тело decide() ПОСЛЕ успешного entry-
    вычисления: попадание в требуемый обработчик ошибки.
    failure: "evaluation" | "result" | "generic". Возвращает также
    политику подмены store_prev: число разрешённых вызовов до отказа
    (0 — отказ с первого вызова; 1 — отказ только со второго вызова,
    чтобы обновление состояния в try-теле успело выполниться и
    DecisionStateError возник УЖЕ ВНУТРИ обработчика)."""
    if failure == "evaluation":
        engine._exit_evaluator = _BrokenExit(
            de.DecisionEvaluationError,
            "имитация дефекта exit-вычислителя (H.6.1.3)")
        restore = ("_exit_evaluator", de.ExitLogicEvaluator())
        allow_first = 0
    elif failure == "result":
        engine._build_result = _broken_build_result
        restore = ("_build_result", None)
        allow_first = 1
    elif failure == "generic":
        engine._exit_evaluator = _BrokenExit(
            RuntimeError,
            "имитация общего отказа вычисления (H.6.1.3)")
        restore = ("_exit_evaluator", de.ExitLogicEvaluator())
        allow_first = 0
    else:
        raise ValueError(f"неизвестный тип сбоя: {failure!r}")
    return restore, allow_first


def _scenario_setup(strategy_id, failure):
    """Полная подготовка сценария StateError в обработчике: первый
    штатный шаг (журнал: 1 запись), подмена store_prev (отказ
    начинается с вызова allow_first+1 — так, чтобы DecisionStateError
    возник УЖЕ ВНУТРИ требуемого обработчика), инжекция сбоя,
    счётчик _build_error_result. Возвращает (engine, calls,
    restore)."""
    engine = _crosses_engine(strategy_id)
    first = engine.decide(_crosses_call(engine, 11.0, seq=1))
    assert first.decision == "ENTRY_REJECTED"
    assert engine.journal.count() == 1
    restore, allow_first = _inject_failure(engine, failure)
    _break_store_prev_from_call(
        engine, allow_first=allow_first,
        message="отказ состояния store_prev (H.6.1.3)")
    calls = _count_error_result_calls(engine)
    return engine, calls, restore


def _teardown_scenario(engine, restore):
    del engine.state.store_prev
    del engine._build_error_result
    attr, value = restore
    if value is not None:
        setattr(engine, attr, value)
    else:
        delattr(engine, attr)


def _assert_no_decision_record_for(engine, event_id):
    for record in engine.journal.all_records():
        assert not (record["event_id"] == event_id and
                    record["result"] is not None), \
            f"журнал содержит запись решения для события {event_id!r}"


# --- Сценарий 1: StateError в обработчике DecisionEvaluationError ----


def test_t13_no_error_result_on_state_error_in_evaluation_handler():
    """H.6.1.3 (1): DecisionStateError при обновлении состояния ИЗ
    ВЕТКИ DecisionEvaluationError → _build_error_result() НЕ ВЫЗВАН
    (счётчик == 0): объект DECISION_ERROR не построен; экземпляр
    приостановлен; исходная DecisionStateError выброшена; записи
    решения в журнале нет."""
    engine, calls, restore = _scenario_setup(
        "h613_order_eval", "evaluation")
    try:
        with pytest.raises(de.DecisionStateError) as info:
            engine.decide(_crosses_call(engine, 12.0, seq=2))
        assert isinstance(info.value, de.DecisionStateError)
        # ГЛАВНОЕ новое требование H.6.1.3: DECISION_ERROR вообще
        # не строился
        assert calls == []
        assert engine.state.is_suspended("rti_h6_unit")
        assert "отказ состояния store_prev (H.6.1.3)" in \
            engine.state.suspension_reason("rti_h6_unit")
        assert engine.journal.count() == 1
        assert not any(rec["decision"] == "DECISION_ERROR"
                       for rec in engine.journal.all_records())
        _assert_no_decision_record_for(engine, "h613_ca_bar_0002")
    finally:
        _teardown_scenario(engine, restore)


# --- Сценарий 2: StateError в обработчике DecisionResultError --------


def test_t13_no_error_result_on_state_error_in_result_error_handler():
    """H.6.1.3 (2): DecisionStateError при обновлении состояния ИЗ
    ВЕТКИ DecisionResultError → _build_error_result() НЕ ВЫЗВАН
    (счётчик == 0); экземпляр приостановлен; исходная
    DecisionStateError выброшена; записи решения в журнале нет."""
    engine, calls, restore = _scenario_setup(
        "h613_order_res", "result")
    try:
        with pytest.raises(de.DecisionStateError) as info:
            engine.decide(_crosses_call(engine, 12.0, seq=2))
        assert isinstance(info.value, de.DecisionStateError)
        assert calls == []
        assert engine.state.is_suspended("rti_h6_unit")
        assert engine.journal.count() == 1
        assert not any(rec["decision"] == "DECISION_ERROR"
                       for rec in engine.journal.all_records())
        _assert_no_decision_record_for(engine, "h613_ca_bar_0002")
    finally:
        _teardown_scenario(engine, restore)


# --- Сценарий 3: StateError в общем обработчике Exception ------------


def test_t13_no_error_result_on_state_error_in_generic_handler():
    """H.6.1.3 (3): DecisionStateError при обновлении состояния ИЗ
    ОБЩЕЙ ВЕТКИ Exception (сбой вычисления вне иерархии Decision*)
    → _build_error_result() НЕ ВЫЗВАН (счётчик == 0); экземпляр
    приостановлен; исходная DecisionStateError выброшена; записи
    решения в журнале нет."""
    engine, calls, restore = _scenario_setup(
        "h613_order_gen", "generic")
    try:
        with pytest.raises(de.DecisionStateError) as info:
            engine.decide(_crosses_call(engine, 12.0, seq=2))
        assert isinstance(info.value, de.DecisionStateError)
        assert calls == []
        assert engine.state.is_suspended("rti_h6_unit")
        assert engine.journal.count() == 1
        assert not any(rec["decision"] == "DECISION_ERROR"
                       for rec in engine.journal.all_records())
        _assert_no_decision_record_for(engine, "h613_ca_bar_0002")
    finally:
        _teardown_scenario(engine, restore)


# --- Сценарий 4: инварианты всех трёх обработчиков вместе ------------


def test_t13_all_handlers_suspend_raise_and_keep_journal():
    """H.6.1.3 (4): ВО ВСЕХ ТРЁХ обработчиках (DecisionEvaluationError
    / DecisionResultError / Exception) DecisionStateError из
    обновления состояния даёт ОДИН И ТОТ ЖЕ контракт: экземпляр
    приостановлен, выброшена ИМЕННО исходная DecisionStateError
    (точный тип, не обёртка), журнал не изменился ни по составу, ни
    по digest, _build_error_result() не вызван."""
    for failure in ("evaluation", "result", "generic"):
        engine, calls, restore = _scenario_setup(
            f"h613_order_all_{failure}", failure)
        try:
            digest_before = engine.journal.digest()
            count_before = engine.journal.count()
            with pytest.raises(de.DecisionStateError) as info:
                engine.decide(_crosses_call(engine, 12.0, seq=2))
            # выброшена ИМЕННО исходная DecisionStateError (точный тип)
            assert type(info.value) is de.DecisionStateError
            assert "отказ состояния store_prev (H.6.1.3)" in \
                str(info.value)
            # экземпляр приостановлен с причиной исходной ошибки
            assert engine.state.is_suspended("rti_h6_unit")
            assert "отказ состояния store_prev (H.6.1.3)" in \
                engine.state.suspension_reason("rti_h6_unit")
            # журнал append-only: ничего не добавлено и не изменено
            assert engine.journal.count() == count_before
            assert engine.journal.digest() == digest_before
            assert not any(rec["decision"] == "DECISION_ERROR"
                           for rec in engine.journal.all_records())
            _assert_no_decision_record_for(engine, "h613_ca_bar_0002")
            # DECISION_ERROR не строился ни в одном из трёх обработчиков
            assert calls == []
        finally:
            _teardown_scenario(engine, restore)


# --- Сценарий 5: обычный DecisionEvaluationError без StateError ------


def test_t13_plain_evaluation_error_still_builds_decision_error():
    """H.6.1.3 (5, контроль): обычный DecisionEvaluationError БЕЗ
    сопутствующего StateError по-прежнему формирует нормативный
    DECISION_ERROR: _build_error_result() вызван РОВНО ОДИН раз
    (новый порядок операций H.6.1.3 — состояние прежде error-
    результата), DECISION_ERROR создан и записан в журнал;
    экземпляр НЕ приостановлен."""
    engine = _crosses_engine("h613_order_ctl")
    first = engine.decide(_crosses_call(engine, 11.0, seq=1))
    assert first.decision == "ENTRY_REJECTED"
    engine._exit_evaluator = _BrokenExit(
        de.DecisionEvaluationError,
        "имитация дефекта exit-вычислителя (H.6.1.3)")
    calls = _count_error_result_calls(engine)
    try:
        error_result = engine.decide(_crosses_call(engine, 12.0, seq=2))
        # _build_error_result вызван ровно один раз с нормативным кодом
        assert calls == ["DECISION_INTERNAL_ERROR"]
        assert error_result.decision == "DECISION_ERROR"
        assert [r.code for r in error_result.reasons] == \
            ["DECISION_INTERNAL_ERROR"]
        assert error_result.entry_part.status == "NOT_EVALUATED"
        assert error_result.exit_part.status == "NOT_EVALUATED"
        # StateError-семантика не задействована: экземпляр не
        # приостановлен
        assert not engine.state.is_suspended("rti_h6_unit")
        # DECISION_ERROR записан в журнал
        records = engine.journal.all_records()
        assert engine.journal.count() == 2
        assert records[-1]["kind"] == "DECISION_ERROR"
        assert records[-1]["event_id"] == "h613_ca_bar_0002"
        # обработка независимых последующих событий продолжается
        engine._exit_evaluator = de.ExitLogicEvaluator()
        third = engine.decide(_crosses_call(engine, 13.0, seq=3))
        assert third.decision == "ENTRY_REJECTED"
        kinds = [rec["kind"] for rec in engine.journal.all_records()]
        assert kinds.count("DECISION_ERROR") == 1
        assert kinds.count("ENTRY_REJECTED") == 2
    finally:
        del engine._build_error_result
        engine._exit_evaluator = de.ExitLogicEvaluator()


# --- Сценарий 6: обычная обработка после RESET -----------------------


def test_t13_processing_continues_after_reset():
    """H.6.1.3 (6): после DecisionStateError в обработчике внешний
    RESET (kind="reset") восстанавливает обработку согласно
    нормативной последовательности H.6.0.2: приостановка снята,
    события новой эпохи обрабатываются, обработчики ошибок вернулись
    к штатной семантике DECISION_ERROR (после RESET обычный
    DecisionEvaluationError снова создаёт DECISION_ERROR —
    _build_error_result вызван); журнал append-only (история решений
    + запись RESET сохранены)."""
    engine, calls, restore = _scenario_setup(
        "h613_order_reset", "evaluation")
    try:
        with pytest.raises(de.DecisionStateError):
            engine.decide(_crosses_call(engine, 12.0, seq=2))
        assert calls == []
        assert engine.state.is_suspended("rti_h6_unit")
    finally:
        _teardown_scenario(engine, restore)
    # блокировка до сброса
    with pytest.raises(de.DecisionStateError) as gate_error:
        engine.decide(_crosses_call(engine, 13.0, seq=3))
    assert "приостановлены" in str(gate_error.value)
    # внешний RESET владельцем
    reset_event = make_reset_event("h613_ca_reset_0001",
                                   sequence_number=4)
    assert engine.decide(unit_input(engine, reset_event, {},
                                    kind="reset")) is None
    assert not engine.state.is_suspended("rti_h6_unit")
    # восстановление обработки в НОВОЙ эпохе
    recovery = engine.decide(_crosses_call(engine, 13.0, seq=5, epoch=2))
    assert recovery is not None
    assert recovery.decision == "ENTRY_REJECTED"
    assert recovery.stream_epoch == 2
    # после RESET обработчики ошибок вернулись к штатной семантике:
    # обычный DecisionEvaluationError → DECISION_ERROR (один вызов
    # _build_error_result), экземпляр не приостанавливается
    engine._exit_evaluator = _BrokenExit(
        de.DecisionEvaluationError,
        "имитация дефекта exit-вычислителя после RESET (H.6.1.3)")
    post_reset_calls = _count_error_result_calls(engine)
    try:
        error_result = engine.decide(_crosses_call(engine, 14.0, seq=6,
                                                   epoch=2))
        assert post_reset_calls == ["DECISION_INTERNAL_ERROR"]
        assert error_result.decision == "DECISION_ERROR"
        assert not engine.state.is_suspended("rti_h6_unit")
    finally:
        del engine._build_error_result
        engine._exit_evaluator = de.ExitLogicEvaluator()
    # append-only: история решений + запись RESET + штатный
    # DECISION_ERROR сохранены
    records = engine.journal.all_records()
    assert sum(1 for rec in records
               if rec["kind"] == "ENTRY_REJECTED") == 2
    assert sum(1 for rec in records if rec["kind"] == "reset") == 1
    assert sum(1 for rec in records
               if rec["kind"] == "DECISION_ERROR") == 1
