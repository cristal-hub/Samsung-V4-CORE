# decision_stream/tests/test_e_errors.py
# SAMSUNG V4 — STAGE H.7.0. Группа E — Ошибки (ТЗ §11).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяется (ТЗ §5/§9): неизвестный runtime_instance_id;
# неоднозначная привязка; повреждённая запись журнала; недопустимый
# reason_code; DECISION_ERROR без автоматической приостановки
# (V-12=A); DecisionStateError с сохранением семантики H.6; fail-closed
# и отсутствие маскирования StateError (ReaderStateError не
# преобразуется в ReaderEvaluationError).

from __future__ import annotations

import pytest

import decision_stream as ds
from decision_engine.errors import DecisionStateError

import h6_test_fixtures as h6f
import h7_test_fixtures as h7f


def test_E1_unknown_runtime_instance_id_inline(h7_env):
    """E-1: consume с неизвестным runtime_instance_id —
    ReaderInputError с диагностикой (молча пропустить неизвестную
    привязку запрещено); экземпляр НЕ приостанавливается; записей в
    журнале Reader'а нет."""
    env = h7_env
    event = h6f.make_bar_event("evt_e1_0001", sequence_number=1,
                               stream_epoch=1)
    outcome = h6f.accepted_outcome("rti_e1_unknown",
                                   state_version_after=1,
                                   stream_epoch_after=1)
    count = env.reader.journal.count()
    with pytest.raises(ds.ReaderInputError) as exc_info:
        env.reader.consume(event=event, outcome=outcome, result=None,
                           engine=env.engine)
    assert "rti_e1_unknown" in str(exc_info.value)
    assert "привязк" in str(exc_info.value)
    assert not env.reader.is_suspended(env.runtime_instance_id)
    assert env.reader.journal.count() == count


def test_E2_ambiguous_binding_rejected():
    """E-2: неоднозначная привязка (тот же runtime_instance_id с
    расходящимся identity) — ReaderConfigError при КОНСТРУИРОВАНИИ;
    также отклоняются расхождение ключа и identity и неизвестная форма
    привязки."""
    from collections.abc import Mapping as MappingABC
    engine = h6f.build_engine(h6f.make_definition_mapping())
    inst_a = h6f.instance_for(engine, runtime_instance_id="rti_e2",
                              instrument_id=h6f.INSTRUMENT_ID_A,
                              execution_run_id=h6f.EXECUTION_RUN_A)
    # допустимо: та же identity повторно (неоднозначности нет)
    ds.DecisionStreamReader(
        bindings={"rti_e2": h6f.instance_for(
            engine, runtime_instance_id="rti_e2",
            instrument_id=h6f.INSTRUMENT_ID_A,
            execution_run_id=h6f.EXECUTION_RUN_A)})

    class DuplicateKeyMapping(MappingABC):
        """Отображение с ПОВТОРНЫМ ключом и РАСХОДЯЩИМИСЯ значениями
        (защитная проверка Reader'а на неоднозначность привязки одного
        runtime_instance_id)."""

        def __init__(self, pairs):
            self._pairs = list(pairs)

        def __iter__(self):
            return iter(key for key, _value in self._pairs)

        def __len__(self):
            return len(self._pairs)

        def __getitem__(self, key):
            for candidate, value in self._pairs:
                if candidate == key:
                    return value
            raise KeyError(key)

        def items(self):
            return list(self._pairs)

    # неоднозначность: другой instrument_id у того же ключа
    inst_b_conflict = h6f.instance_for(
        engine, runtime_instance_id="rti_e2",
        instrument_id=h6f.INSTRUMENT_ID_B,
        execution_run_id=h6f.EXECUTION_RUN_A)
    with pytest.raises(ds.ReaderConfigError) as exc_info:
        ds.DecisionStreamReader(bindings=DuplicateKeyMapping([
            ("rti_e2", inst_a), ("rti_e2", inst_b_conflict)]))
    assert "неоднозначная привязка" in str(exc_info.value)
    # расхождение ключа и identity объекта
    with pytest.raises(ds.ReaderConfigError):
        ds.DecisionStreamReader(bindings={
            "rti_e2_other": h7f.make_binding_for(
                engine, runtime_instance_id="rti_e2")})
    # неизвестная форма привязки
    with pytest.raises(ds.ReaderConfigError):
        ds.DecisionStreamReader(bindings={"rti_e2": object()})


def test_E2b_run_spec_binding_rejects_service_records():
    """E-2b: привязка RunSpec (без instrument_id) допускает
    decision-записи, но сервисные записи (reset) отклоняются с
    диагностикой — identity прогона сервисных записей разрешается
    только полной привязкой экземпляра."""
    from h6_test_fixtures import build_e2e
    env = build_e2e()
    run_spec = env.run_spec
    reader = ds.DecisionStreamReader(
        bindings={env.instance.runtime_instance_id: run_spec})
    reset_outcome = h6f.accepted_outcome(
        env.instance.runtime_instance_id, kind="reset",
        state_version_after=2, stream_epoch_after=2)
    from decision_engine import DecisionJournal
    journal = DecisionJournal()
    journal.append_reset(
        runtime_instance_id=env.instance.runtime_instance_id,
        event=None, outcome=reset_outcome)
    with pytest.raises(ds.ReaderInputError) as exc_info:
        reader.replay(journal)
    assert "RunSpec" in str(exc_info.value)
    assert "instrument_id" in str(exc_info.value)


def test_E3_corrupted_record_fails_closed(h7_env):
    """E-3: повреждённая запись журнала (расхождение event_id записи и
    result) — ReaderStateError (НЕ маскируется), fail-closed: запись не
    потреблена (курсор не продвинут, отпечаток не зафиксирован),
    экземпляр Reader'а приостановлен."""
    from decision_engine import DecisionJournal
    env = h7_env
    event = h6f.make_bar_event("evt_e3_0001", sequence_number=1,
                               stream_epoch=1)
    journal = DecisionJournal()
    journal.append(h7f.corrupted_decision_record(env, event,
                                                 field="event_id",
                                                 value="evt_corrupted"))
    reader = ds.DecisionStreamReader(
        bindings={env.runtime_instance_id: env.instance})
    with pytest.raises(ds.ReaderStateError) as exc_info:
        reader.replay(journal)
    assert "повреждённая запись" in str(exc_info.value)
    assert reader.global_cursor() == 0
    assert reader.consumed_source_records() == 0
    assert reader.is_suspended(env.runtime_instance_id)
    assert reader.journal.count() == 0


def test_E3b_unknown_record_kind_fails_closed(h7_env):
    """E-3b: запись неизвестного kind — ReaderStateError
    (fail-closed, закрытый словарь kind журнала H.6)."""
    from decision_engine import DecisionJournal
    env = h7_env
    journal = DecisionJournal()
    journal.append({
        "kind": "SOMETHING_ELSE", "decision": "SOMETHING_ELSE",
        "runtime_instance_id": env.runtime_instance_id,
        "event_id": "evt_e3b", "event_type": "BAR_CLOSED",
        "sequence_number": 1, "stream_epoch": 1,
        "state_version_after": 1, "result": None,
        "delivery_reason_code": None, "error": None})
    reader = ds.DecisionStreamReader(
        bindings={env.runtime_instance_id: env.instance})
    with pytest.raises(ds.ReaderStateError) as exc_info:
        reader.replay(journal)
    assert "неизвестный kind" in str(exc_info.value)
    assert reader.is_suspended(env.runtime_instance_id)


def test_E4_invalid_reason_code_rejected(h7_env):
    """E-4: недопустимый reason_code (вне ЗАКРЫТОГО словаря H.5) —
    ReaderInputError; коды доставки не смешиваются с кодами ошибок
    downstream; экземпляр не приостанавливается."""
    env = h7_env
    event = h6f.make_bar_event("evt_e4_0001", sequence_number=1,
                               stream_epoch=1)
    outcome = h6f.rejected_outcome("NOT_A_H5_CODE",
                                   runtime_instance_id=None)
    count = env.reader.journal.count()
    with pytest.raises(ds.ReaderInputError) as exc_info:
        h7f.feed_raw(env, event, outcome, None)
    assert "NOT_A_H5_CODE" in str(exc_info.value)
    assert not env.reader.is_suspended(env.runtime_instance_id)
    assert env.reader.journal.count() == count
    # контракт DC-4 отклоняет недопустимый reason_code при сборке
    with pytest.raises(ds.ReaderInputError):
        ds.DeliveryFailureNotice(
            event_id=None, event_type=None, sequence_number=None,
            stream_epoch=None, runtime_instance_id=None,
            reason_code="SOME_DOWNSTREAM_CODE", error=None)


def test_E5_decision_error_no_automatic_suspension(h7_env):
    """E-5 (V-12=A): DECISION_ERROR — обычный результат Decision
    Engine, представим в DC-1 как DecisionEvent; НЕ вызывает
    автоматическую приостановку Reader'а или других слоёв; независимый
    последующий элемент обрабатывается штатно."""
    env = h7_env
    event = h6f.make_bar_event("evt_e5_0001", sequence_number=1,
                               stream_epoch=1)
    result = h7f.build_error_result(env, event)
    assert result.decision == "DECISION_ERROR"
    outcome = h6f.accepted_outcome(env.runtime_instance_id,
                                   state_version_after=1,
                                   stream_epoch_after=1)
    items = h7f.feed_raw(env, event, outcome, result)
    assert h7f.stream_types(items) == ["DecisionEvent"]
    assert items[0].decision == "DECISION_ERROR"
    assert items[0].source == ds.SOURCE_INLINE
    assert not env.reader.is_suspended(env.runtime_instance_id)
    assert not env.engine.state.is_suspended(env.runtime_instance_id)
    # независимый последующий элемент — штатная обработка
    event2 = h6f.make_bar_event("evt_e5_0002", sequence_number=2,
                                stream_epoch=1)
    fed2 = h7f.feed(env, event2)
    assert h7f.stream_types(fed2.items) == ["DecisionEvent"]
    assert not env.reader.is_suspended(env.runtime_instance_id)


def test_E6_decision_state_error_semantics_preserved(h7_env):
    """E-6: DecisionStateError с сохранением семантики H.6 —
    экземпляр приостановлен в DecisionState H.6; записи решения в
    журнале H.6 НЕТ; Reader выдаёт DC-3; выдача DC-3 не приостанавливает
    Reader'а и не изменяет DecisionEngine; снятие приостановки
    экземпляра H.6 — только внешний RESET владельца."""
    env = h7_env
    event = h6f.make_bar_event("evt_e6_0001", sequence_number=1,
                               stream_epoch=1)
    h7f.feed(env, event)
    # успешное первое решение — ровно одна запись решения в журнале H.6
    records_before = env.engine.journal.count()
    duplicate = h6f.make_bar_event("evt_e6_0001", sequence_number=1,
                                   stream_epoch=1)
    fed = h7f.feed(env, duplicate)
    assert isinstance(fed.decide_error, DecisionStateError)
    assert fed.result is None
    # H.6: экземпляр приостановлен; StateError НЕ добавляет записи
    # решения в журнал H.6 (нет DecisionResult — нет записи)
    assert env.engine.state.is_suspended(env.runtime_instance_id)
    assert env.engine.journal.count() == records_before
    # Reader: DC-3 (SuspensionNotice); Reader сам НЕ приостанавливается
    # выдачей DC-3 (инфраструктура чтения продолжает работать; локальная
    # приостановка Reader'а — только на ReaderStateError, ТЗ §6)
    assert h7f.stream_types(fed.items) == ["SuspensionNotice"]
    assert not env.reader.is_suspended(env.runtime_instance_id)
    # Reader НЕ изменяет DecisionEngine: H.6 по-прежнему приостановлен
    # до внешнего RESET владельца
    assert env.engine.state.is_suspended(env.runtime_instance_id)
    # снятие приостановки экземпляра H.6 — внешний RESET владельца
    # (decide(kind='reset')) → DC-2; семантика H.6 без изменений
    reset_fed = h7f.feed(env,
                         h6f.make_reset_event("evt_e6_reset",
                                              sequence_number=2,
                                              stream_epoch=1),
                         kind="reset")
    assert h7f.stream_types(reset_fed.items) == ["ResetNotice"]
    assert not env.engine.state.is_suspended(env.runtime_instance_id)
    assert not env.reader.is_suspended(env.runtime_instance_id)


def test_E7_fail_closed_state_error_not_masked(h7_env):
    """E-7: fail-closed без маскирования — (a) повтор уже выданного
    решения и (b) повреждённая запись — ровно ReaderStateError
    (не ReaderEvaluationError и не подкласс-обёртка); (c) дефект сборки
    ОДНОГО элемента (не-хешируемый decision_sha256) — ReaderEvaluationError,
    изоляция одного элемента: независимый следующий элемент
    обрабатывается, Reader НЕ приостановлен, факт — audit-only запись."""
    from decision_engine import DecisionJournal
    env = h7_env
    # (a) повтор decision_sha256 — ReaderStateError
    event = h6f.make_bar_event("evt_e7_0001", sequence_number=1,
                               stream_epoch=1)
    fed = h7f.feed(env, event)
    duplicate = h6f.make_bar_event("evt_e7_0001", sequence_number=1,
                                   stream_epoch=1)
    with pytest.raises(ds.ReaderStateError) as exc_info:
        env.reader.consume(event=duplicate,
                           outcome=fed.decision_input.outcome,
                           result=fed.result, engine=env.engine)
    assert not isinstance(exc_info.value, ds.ReaderEvaluationError)
    assert type(exc_info.value) is ds.ReaderStateError
    # (b) повреждённая запись — ReaderStateError
    journal = DecisionJournal()
    journal.append(h7f.corrupted_decision_record(
        h7f.make_env(), event, field="event_id", value="evt_bad"))
    reader_b = ds.DecisionStreamReader(
        bindings={env.runtime_instance_id: env.instance})
    with pytest.raises(ds.ReaderStateError) as exc_info_b:
        reader_b.replay(journal)
    assert type(exc_info_b.value) is ds.ReaderStateError
    assert not isinstance(exc_info_b.value, ds.ReaderEvaluationError)
    # (c) не-хешируемый decision_sha256 → изоляция ОДНОГО элемента
    env_c = h7f.make_env()
    evt_bad = h6f.make_bar_event("evt_e7_bad", sequence_number=1,
                                 stream_epoch=1)
    evt_good = h6f.make_bar_event("evt_e7_good", sequence_number=2,
                                  stream_epoch=1)
    good_result = h7f.build_error_result(env_c, evt_good)
    good_record = {
        "kind": good_result.decision,
        "decision": good_result.decision,
        "runtime_instance_id": env_c.runtime_instance_id,
        "event_id": good_result.event_id,
        "event_type": good_result.event_type,
        "sequence_number": good_result.sequence_number,
        "stream_epoch": good_result.stream_epoch,
        "state_version_after": good_result.state_version_after,
        "result": good_result.as_dict(),
        "delivery_reason_code": None, "error": None}
    journal_c = DecisionJournal()
    journal_c.append(h7f.unhashable_decision_record(env_c, evt_bad))
    journal_c.append(good_record)
    reader_c = ds.DecisionStreamReader(
        bindings={env_c.runtime_instance_id: env_c.instance})
    items = reader_c.replay(journal_c)
    # независимый следующий элемент выдан (изоляция одного элемента)
    assert h7f.stream_types(items) == ["DecisionEvent"]
    assert items[0].event_id == "evt_e7_good"
    assert items[0].decision == "DECISION_ERROR"
    # Reader НЕ приостановлен (evaluation error не приостанавливает)
    assert not reader_c.is_suspended(env_c.runtime_instance_id)
    # факт дефекта — audit-only запись reader_evaluation_error
    kinds = h7f.journal_kinds(reader_c)
    assert kinds == ["reader_evaluation_error", "decision"]
    assert kinds[0] in ds.AUDIT_ONLY_RECORD_KINDS


def test_E8_input_error_does_not_suspend(h7_env):
    """E-8: ReaderInputError не приостанавливает экземпляр Reader'а
    (ошибка вызывающего кода, прецедент DecisionInputError H.6):
    после отклонённого вызова следующий корректный элемент
    обрабатывается штатно."""
    env = h7_env
    event = h6f.make_bar_event("evt_e8_0001", sequence_number=1,
                               stream_epoch=1)
    # несогласованный вызов: result при не-accepted исходе
    outcome = h6f.rejected_outcome("H3_REJECTED",
                                   runtime_instance_id=None)
    result = h7f.build_error_result(env, event)
    with pytest.raises(ds.ReaderInputError):
        env.reader.consume(event=event, outcome=outcome, result=result,
                           engine=env.engine)
    assert not env.reader.is_suspended(env.runtime_instance_id)
    # типовые проверки типа входа
    with pytest.raises(ds.ReaderInputError):
        env.reader.consume(event="not-an-event", outcome=outcome,
                           result=None, engine=env.engine)
    with pytest.raises(ds.ReaderInputError):
        env.reader.consume(event=event, outcome="not-an-outcome",
                           result=None, engine=env.engine)
    assert not env.reader.is_suspended(env.runtime_instance_id)
    # следующий корректный элемент — штатная обработка
    fed = h7f.feed(env, event)
    assert h7f.stream_types(fed.items) == ["DecisionEvent"]
