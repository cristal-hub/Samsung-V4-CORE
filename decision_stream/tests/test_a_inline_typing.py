# decision_stream/tests/test_a_inline_typing.py
# SAMSUNG V4 — STAGE H.7.0. Группа A — INLINE и типизация (ТЗ §11).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяется: корректное формирование DC-1 DecisionEvent; RESET →
# DC-2 ResetNotice; приостановка → DC-3 SuspensionNotice; сбой
# доставки → DC-4 DeliveryFailureNotice; правильное разрешение
# identity (привязка владельца; сервисные записи); сохранение
# исходного порядка (порядок H.5 T-1); cadence — audit-only без
# элемента потока.

from __future__ import annotations

import pytest

import decision_stream as ds
from decision_engine.errors import DecisionStateError

import h6_test_fixtures as h6f
import h7_test_fixtures as h7f


def test_A1_dc1_decision_event_typing(h7_env):
    """A-1: корректное формирование DC-1 — frozen dataclass, полный
    result, source=INLINE, state_version_after только из
    DispatchOutcome (P-20)."""
    env = h7_env
    event = h6f.make_bar_event("evt_a1_0001", sequence_number=1,
                               stream_epoch=1)
    fed = h7f.feed(env, event)
    assert len(fed.items) == 1
    item = fed.items[0]
    assert isinstance(item, ds.DecisionEvent)
    assert item.source == ds.SOURCE_INLINE
    assert item.runtime_instance_id == env.runtime_instance_id
    assert item.execution_run_id == env.execution_run_id
    assert item.instrument_id == env.instrument_id
    assert item.event_id == event.event_id
    assert item.event_type == event.event_type.value
    assert item.sequence_number == event.sequence_number
    assert item.stream_epoch == event.stream_epoch
    assert item.state_version_after == fed.decision_input.outcome.\
        state_version_after
    assert item.decision == fed.result.decision
    assert item.decision_sha256 == fed.result.decision_sha256
    assert item.decision_config_sha256 == \
        fed.result.decision_config_sha256
    assert item.result == fed.result.as_dict()
    # frozen dataclass: мутация запрещена
    with pytest.raises(Exception):
        item.decision = "other"   # type: ignore[misc]
    # as_dict() — плоский JSON-словарь, согласован с конвертом
    mapping = item.as_dict()
    assert mapping["decision_sha256"] == item.decision_sha256
    assert mapping["result"] == item.result
    assert mapping["source"] == ds.SOURCE_INLINE


def test_A2_reset_notice_typing(h7_env):
    """A-2: RESET → DC-2 ResetNotice; trigger='event';
    stream_epoch_after == stream_epoch + 1 [ФАКТ]; identity прогона
    разрешён через привязку владельца (закрывает пробел G-13)."""
    env = h7_env
    h7f.feed(env, h6f.make_bar_event("evt_a2_0001", sequence_number=1,
                                     stream_epoch=1))
    reset_event = h6f.make_reset_event("evt_a2_reset", sequence_number=2,
                                       stream_epoch=1)
    fed = h7f.feed(env, reset_event, kind="reset")
    assert fed.result is None
    assert len(fed.items) == 1
    notice = fed.items[0]
    assert isinstance(notice, ds.ResetNotice)
    assert notice.runtime_instance_id == env.runtime_instance_id
    assert notice.trigger == ds.RESET_TRIGGER_EVENT
    assert notice.stream_epoch_after == reset_event.stream_epoch + 1
    assert notice.state_version_after == \
        fed.decision_input.outcome.state_version_after
    assert notice.event_id == reset_event.event_id
    assert notice.sequence_number == reset_event.sequence_number
    assert notice.execution_run_id == env.execution_run_id
    assert notice.instrument_id == env.instrument_id
    mapping = notice.as_dict()
    assert mapping["trigger"] == "event"
    assert mapping["stream_epoch_after"] == 2
    # реестр RESET: повтор того же RESET запрещён (DC-2)
    with pytest.raises(ds.ReaderStateError):
        h7f.feed(env, reset_event, kind="reset")


def test_A3_suspension_notice_decide_raised(h7_env):
    """A-3: приостановка → DC-3 origin=DECIDE_RAISED: DecisionStateError
    при decide() (дедуп P-19) передаётся владельцем в Reader; reason —
    из DecisionState H.6; семантика H.6 сохраняется (экземпляр
    приостановлен, журнал append-only)."""
    env = h7_env
    event = h6f.make_bar_event("evt_a3_0001", sequence_number=1,
                               stream_epoch=1)
    h7f.feed(env, event)
    # повторное решение по тому же событию → DecisionStateError (P-19)
    duplicate = h6f.make_bar_event("evt_a3_0001", sequence_number=1,
                                   stream_epoch=1)
    fed = h7f.feed(env, duplicate)
    assert isinstance(fed.decide_error, DecisionStateError)
    assert fed.result is None
    assert len(fed.items) == 1
    notice = fed.items[0]
    assert isinstance(notice, ds.SuspensionNotice)
    assert notice.origin == ds.SUSPENSION_ORIGIN_DECIDE_RAISED
    assert notice.runtime_instance_id == env.runtime_instance_id
    assert notice.reason == env.engine.state.suspension_reason(
        env.runtime_instance_id)
    assert notice.reason
    assert notice.event_id == event.event_id
    assert notice.stream_epoch == event.stream_epoch
    # семантика H.6 сохранена: экземпляр приостановлен
    assert env.engine.state.is_suspended(env.runtime_instance_id)


def test_A4_suspension_notice_state_flag(h7_env):
    """A-4: приостановка → DC-3 origin=STATE_FLAG: обнаружение через
    публичный флаг engine.state.is_suspended() (владелец не передал
    decide_error). Повторное уведомление с той же причиной (уже через
    DECIDE_RAISED) — идемпотентный no-op + факт в аудите Reader'а."""
    env = h7_env
    event = h6f.make_bar_event("evt_a4_0001", sequence_number=1,
                               stream_epoch=1)
    h7f.feed(env, event)
    # повторное решение → DecisionStateError (P-19); владелец НЕ
    # передаёт ошибку в Reader — Reader наблюдает флаг состояния
    duplicate = h6f.make_bar_event("evt_a4_0001", sequence_number=1,
                                   stream_epoch=1)
    decision_input = h6f.unit_input(
        env.engine, duplicate, dict(h7f.DEMO_BLOCK_OUTPUTS),
        runtime_instance_id=env.runtime_instance_id,
        instrument_id=env.instrument_id,
        execution_run_id=env.execution_run_id)
    with pytest.raises(DecisionStateError) as exc_info:
        env.engine.decide(decision_input)
    assert env.engine.state.is_suspended(env.runtime_instance_id)
    # такт 2: consume БЕЗ decide_error (результата нет) → STATE_FLAG
    items = env.reader.consume(event=duplicate,
                               outcome=decision_input.outcome,
                               result=None, engine=env.engine)
    assert len(items) == 1
    notice = items[0]
    assert isinstance(notice, ds.SuspensionNotice)
    assert notice.origin == ds.SUSPENSION_ORIGIN_STATE_FLAG
    assert notice.reason == env.engine.state.suspension_reason(
        env.runtime_instance_id)
    assert notice.reason
    # такт 3: владелец передаёт пойманную ошибку → DECIDE_RAISED с той
    # же причиной → повторное уведомление НЕ создаёт повторного события
    items = env.reader.consume(event=duplicate,
                               outcome=decision_input.outcome,
                               result=None, engine=env.engine,
                               decide_error=exc_info.value)
    assert items == ()
    kinds = h7f.journal_kinds(env.reader)
    assert kinds[-1] == "suspension_observation"
    # семантика H.6 сохранена: экземпляр приостановлен
    assert env.engine.state.is_suspended(env.runtime_instance_id)


def test_A5_delivery_failure_notice_typing(h7_env):
    """A-5: сбой доставки → DC-4 DeliveryFailureNotice; reason_code —
    закрытый словарь H.5; identity из привязки."""
    env = h7_env
    event = h6f.make_bar_event("evt_a5_0001", sequence_number=1,
                               stream_epoch=1)
    outcome = h6f.rejected_outcome("H3_REJECTED",
                                   runtime_instance_id=env.runtime_instance_id,
                                   error="ValueError: блок отклонил событие")
    items = h7f.feed_raw(env, event, outcome, None)
    assert len(items) == 1
    notice = items[0]
    assert isinstance(notice, ds.DeliveryFailureNotice)
    assert notice.reason_code == "H3_REJECTED"
    assert notice.runtime_instance_id == env.runtime_instance_id
    assert notice.event_id == event.event_id
    assert notice.event_type == event.event_type.value
    assert notice.sequence_number == event.sequence_number
    assert notice.stream_epoch == event.stream_epoch
    assert notice.error == "ValueError: блок отклонил событие"
    mapping = notice.as_dict()
    assert mapping["reason_code"] == "H3_REJECTED"


def test_A5b_no_instance_for_key_nullable_rid(h7_env):
    """A-5b: NO_INSTANCE_FOR_KEY — runtime_instance_id остаётся
    nullable согласно DC-4 [ФАКТ dispatcher.py:64-87]."""
    env = h7_env
    event = h6f.make_bar_event("evt_a5b_0001", sequence_number=1,
                               stream_epoch=1)
    outcome = h6f.rejected_outcome("NO_INSTANCE_FOR_KEY",
                                   runtime_instance_id=None,
                                   error="нет адресатов по ключу")
    items = h7f.feed_raw(env, event, outcome, None)
    assert len(items) == 1
    notice = items[0]
    assert notice.runtime_instance_id is None
    assert notice.reason_code == "NO_INSTANCE_FOR_KEY"


def test_A6_identity_resolution_for_service_records(h7_env):
    """A-6: правильное разрешение identity — сервисные записи журнала
    H.6 не содержат execution_run_id/instrument_id; Reader разрешает их
    ТОЛЬКО через привязку владельца (replay reset-записи)."""
    from decision_engine import DecisionJournal
    env = h7_env
    reset_outcome = h6f.accepted_outcome(
        env.runtime_instance_id, kind="reset", state_version_after=2,
        stream_epoch_after=2)
    journal = DecisionJournal()
    journal.append_reset(runtime_instance_id=env.runtime_instance_id,
                         event=None, outcome=reset_outcome)
    replay_reader = ds.DecisionStreamReader(
        bindings={env.runtime_instance_id: env.instance})
    items = replay_reader.replay(journal)
    assert len(items) == 1
    notice = items[0]
    assert isinstance(notice, ds.ResetNotice)
    assert notice.trigger == ds.RESET_TRIGGER_API
    assert notice.event_id is None and notice.sequence_number is None
    assert notice.execution_run_id == env.execution_run_id
    assert notice.instrument_id == env.instrument_id


def test_A7_source_order_preserved(demo_definition_mapping):
    """A-7: сохранение исходного порядка — порядок элементов потока =
    порядок доставки H.5 (T-1) [ФАКТ deterministic_stream_merge]."""
    from h6_test_fixtures import build_e2e, make_bar_event
    from h7_test_fixtures import make_e2e_reader, run_glue_with_reader
    env = build_e2e()
    reader = make_e2e_reader(env)
    batch = [
        make_bar_event("evt_order_0001", sequence_number=1,
                       execution_run_id=env.run_spec.execution_run_id),
        make_bar_event("evt_order_0002", sequence_number=2,
                       execution_run_id=env.run_spec.execution_run_id),
        make_bar_event("evt_order_0003", sequence_number=3,
                       execution_run_id=env.run_spec.execution_run_id),
    ]
    glue = h7f.run_glue_with_reader(env, batch, reader)
    stream_event_ids = [record["payload"]["event_id"]
                        for record in reader.journal.all_records()
                        if record["kind"] == "decision"]
    assert stream_event_ids == [event.event_id
                                for event, _outcome in glue.pairs]


def test_A8_cadence_audit_only(h7_env):
    """A-8: cadence_not_selected — audit-only запись журнала Reader'а,
    БЕЗ элемента потока; в DecisionEvent не превращается (ТЗ §4/§8)."""
    env = h7_env
    price = h6f.make_price_event("evt_a8_price", sequence_number=1,
                                 stream_epoch=1)
    fed = h7f.feed(env, price)
    assert fed.result is None
    assert fed.items == ()
    kinds = h7f.journal_kinds(env.reader)
    assert kinds == ["cadence_not_selected"]
    record = env.reader.journal.all_records()[0]
    assert record["payload"]["reason"] == "CADENCE_NOT_SELECTED"
    assert record["event_time"] == price.event_time


def test_A9_session_boundary_is_decision_event(h7_env):
    """A-9: SESSION_* → обычный DC-1 DecisionEvent (NO_DECISION/
    SESSION_BOUNDARY) — фильтрации по «важности» нет."""
    env = h7_env
    session = h6f.make_session_event("evt_a9_session", started=True,
                                     sequence_number=1, stream_epoch=1)
    fed = h7f.feed(env, session)
    assert fed.result is not None
    assert fed.result.decision == "NO_DECISION"
    assert len(fed.items) == 1
    assert fed.items[0].decision == "NO_DECISION"
    assert fed.items[0].result["reasons"][0]["code"] == "SESSION_BOUNDARY"


def test_A10_dc1_rejects_inconsistent_envelope(h7_env):
    """A-10: расхождение конверта и result — ReaderStateError
    (DC-1: Reader перекрёстно проверяет; fail-closed)."""
    env = h7_env
    event = h6f.make_bar_event("evt_a10_0001", sequence_number=1,
                               stream_epoch=1)
    outcome = h6f.accepted_outcome(env.runtime_instance_id,
                                   state_version_after=7,
                                   stream_epoch_after=1)
    from h7_test_fixtures import build_error_result
    result = build_error_result(env, event)   # state_version_after=1
    with pytest.raises(ds.ReaderStateError):
        h7f.feed_raw(env, event, outcome, result)
    assert env.reader.is_suspended(env.runtime_instance_id)
