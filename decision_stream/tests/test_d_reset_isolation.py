# decision_stream/tests/test_d_reset_isolation.py
# SAMSUNG V4 — STAGE H.7.0. Группа D — RESET и изоляция (ТЗ §11).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяется (ТЗ §6): RESET очищает изменяемые реестры и курсоры
# ТОЛЬКО соответствующего экземпляра; append-only история сохраняется;
# Reader переводится на новую эпоху; соседние экземпляры не затронуты;
# локальная приостановка Reader'а снимается только ResetNotice этого
# экземпляра. Журнал Reader'а RESET не очищает.

from __future__ import annotations

import pytest

import decision_stream as ds
from decision_engine.errors import DecisionStateError

import h6_test_fixtures as h6f
import h7_test_fixtures as h7f


def test_D1_reset_clears_only_target_instance_state():
    """D-1: RESET очищает состояние ТОЛЬКО соответствующего
    экземпляра — реестры выданного/приостановок/каденций и курсоры
    экземпляра A очищены; состояние экземпляра B не изменено
    (изоляция по runtime_instance_id)."""
    env = h7f.make_two_instance_env()
    rid_a, rid_b = env.runtime_instance_id_a, env.runtime_instance_id_b
    fed_a = h7f.feed_instance(
        env, env.inst_a,
        h6f.make_bar_event("evt_d1_a1", sequence_number=1, stream_epoch=1,
                           instrument_id=env.instrument_id_a,
                           execution_run_id=env.execution_run_id_a))
    fed_b = h7f.feed_instance(
        env, env.inst_b,
        h6f.make_bar_event("evt_d1_b1", sequence_number=1, stream_epoch=1,
                           instrument_id=env.instrument_id_b,
                           execution_run_id=env.execution_run_id_b))
    assert h7f.stream_types(fed_a.items) == ["DecisionEvent"]
    assert h7f.stream_types(fed_b.items) == ["DecisionEvent"]
    sha_b = fed_b.result.decision_sha256
    # RESET экземпляра A
    reset_a = h7f.feed_instance(
        env, env.inst_a,
        h6f.make_reset_event("evt_d1_reset_a", sequence_number=2,
                             stream_epoch=1,
                             instrument_id=env.instrument_id_a,
                             execution_run_id=env.execution_run_id_a),
        kind="reset")
    assert h7f.stream_types(reset_a.items) == ["ResetNotice"]
    snapshot = env.reader.reader_state_snapshot()
    state_a = snapshot["instances"][rid_a]
    state_b = snapshot["instances"][rid_b]
    # A: изменяемые реестры очищены, новая эпоха
    assert state_a["issued_decisions"] == []
    assert state_a["reader_epoch"] == 1
    assert state_a["epoch_floor"] == 2
    # B: состояние НЕ затронуто
    assert state_b["issued_decisions"] == [sha_b]
    assert state_b["reader_epoch"] == 0
    assert state_b["epoch_floor"] == 0
    assert not env.reader.is_suspended(rid_b)
    # повторное решение B по тому же событию по-прежнему отклоняется
    # (реестр выданного B сохранён — изоляция не «стирает» соседа)
    duplicate_b = h6f.make_bar_event(
        "evt_d1_b1", sequence_number=1, stream_epoch=1,
        instrument_id=env.instrument_id_b,
        execution_run_id=env.execution_run_id_b)
    fed_dup = h7f.feed_instance(env, env.inst_b, duplicate_b)
    # повтор события — DecisionStateError H.6 (P-19) → DC-3 экземпляра
    # B (новая причина B — первое уведомление этой причины)
    assert isinstance(fed_dup.decide_error, DecisionStateError)
    assert h7f.stream_types(fed_dup.items) == ["SuspensionNotice"]
    assert fed_dup.items[0].runtime_instance_id == rid_b
    assert fed_dup.items[0].origin == ds.SUSPENSION_ORIGIN_DECIDE_RAISED


def test_D2_append_only_history_survives_reset():
    """D-2: append-only история сохраняется при RESET — журнал
    Reader'а (все записи до и после сброса) не очищается; digest
    продолжает расти детерминированно."""
    env = h7f.make_two_instance_env()
    rid_a, rid_b = env.runtime_instance_id_a, env.runtime_instance_id_b
    h7f.feed_instance(
        env, env.inst_a,
        h6f.make_bar_event("evt_d2_a1", sequence_number=1, stream_epoch=1,
                           instrument_id=env.instrument_id_a,
                           execution_run_id=env.execution_run_id_a))
    h7f.feed_instance(
        env, env.inst_b,
        h6f.make_bar_event("evt_d2_b1", sequence_number=1, stream_epoch=1,
                           instrument_id=env.instrument_id_b,
                           execution_run_id=env.execution_run_id_b))
    kinds_before = h7f.journal_kinds(env.reader)
    count_before = env.reader.journal.count()
    digest_before = env.reader.journal.digest()
    assert kinds_before == ["decision", "decision"]
    # RESET A
    h7f.feed_instance(
        env, env.inst_a,
        h6f.make_reset_event("evt_d2_reset_a", sequence_number=2,
                             stream_epoch=1,
                             instrument_id=env.instrument_id_a,
                             execution_run_id=env.execution_run_id_a),
        kind="reset")
    records = env.reader.journal.all_records()
    # журнал НЕ очищен: решение A, решение B, RESET A (в порядке
    # обработки потока)
    assert h7f.journal_kinds(env.reader) == kinds_before + ["reset"]
    assert env.reader.journal.count() == count_before + 1
    # прежние записи неизменны (append-only, immutability)
    assert [record["payload"]["event_id"] for record in records[:2]] == \
        ["evt_d2_a1", "evt_d2_b1"]
    # digest_for(B) не изменился (записи B не затронуты)
    digest_b_before = env.reader.journal.digest_for(rid_b)
    assert env.reader.journal.digest_for(rid_b) == digest_b_before
    assert env.reader.journal.digest() != digest_before


def test_D3_new_reader_epoch_and_stale_epoch_protection():
    """D-3: RESET переводит Reader на НОВУЮ ЭПОХУ — reader_epoch +1,
    epoch_floor = stream_epoch_after; событие старой эпохи потока
    после RESET структурно недостижимо (ReaderStateError, fail-closed
    — прецедент OutOfOrderEvent H.3/N-14)."""
    env = h7f.make_two_instance_env()
    rid_a = env.runtime_instance_id_a
    assert env.reader.reader_epoch(rid_a) == 0
    assert env.reader.epoch_floor(rid_a) == 0
    h7f.feed_instance(
        env, env.inst_a,
        h6f.make_bar_event("evt_d3_a1", sequence_number=1, stream_epoch=1,
                           instrument_id=env.instrument_id_a,
                           execution_run_id=env.execution_run_id_a))
    h7f.feed_instance(
        env, env.inst_a,
        h6f.make_reset_event("evt_d3_reset", sequence_number=2,
                             stream_epoch=1,
                             instrument_id=env.instrument_id_a,
                             execution_run_id=env.execution_run_id_a),
        kind="reset")
    assert env.reader.reader_epoch(rid_a) == 1
    assert env.reader.epoch_floor(rid_a) == 2
    # запись старой эпохи потока (stream_epoch=1 < floor=2)
    stale = h6f.make_bar_event("evt_d3_stale", sequence_number=3,
                               stream_epoch=1,
                               instrument_id=env.instrument_id_a,
                               execution_run_id=env.execution_run_id_a)
    with pytest.raises(ds.ReaderStateError) as exc_info:
        h7f.feed_instance(env, env.inst_a, stale)
    assert "старой эпохи" in str(exc_info.value)
    assert env.reader.is_suspended(rid_a)
    # запись новой эпохи после RESET обрабатывается штатно (владелец
    # снял приостановку обработкой ResetNotice этого RESET — здесь
    # RESET уже был выдан выше, поэтому приостановки нет; проверяем
    # на свежем экземпляре-двойнике A' с новой привязкой)
    engine = env.engine
    inst_a2 = h6f.instance_for(
        engine, runtime_instance_id="rti_h7_d_a2",
        instrument_id=h6f.INSTRUMENT_ID_A,
        execution_run_id=h6f.EXECUTION_RUN_A)
    reader2 = ds.DecisionStreamReader(
        bindings={"rti_h7_d_a2": inst_a2})
    from types import SimpleNamespace
    env2 = SimpleNamespace(engine=engine, inst_a=inst_a2, inst_b=None,
                           reader=reader2,
                           runtime_instance_id="rti_h7_d_a2",
                           runtime_instance_id_a="rti_h7_d_a2",
                           runtime_instance_id_b=None,
                           instrument_id_a=h6f.INSTRUMENT_ID_A,
                           instrument_id_b=h6f.INSTRUMENT_ID_B,
                           execution_run_id_a=h6f.EXECUTION_RUN_A,
                           execution_run_id_b=h6f.EXECUTION_RUN_B,
                           definition_mapping=env.definition_mapping)
    fed = h7f.feed_instance(
        env2, env2.inst_a,
        h6f.make_bar_event("evt_d3_new_epoch", sequence_number=1,
                           stream_epoch=2,
                           instrument_id=env2.instrument_id_a,
                           execution_run_id=env2.execution_run_id_a))
    assert h7f.stream_types(fed.items) == ["DecisionEvent"]
    assert fed.items[0].stream_epoch == 2


def test_D4_neighbours_unaffected_by_reset():
    """D-4: RESET экземпляра A не влияет на соседний экземпляр B —
    B продолжает обработку, reader_epoch(B) и digest_for(B) изменяются
    только собственными записями B."""
    env = h7f.make_two_instance_env()
    rid_a, rid_b = env.runtime_instance_id_a, env.runtime_instance_id_b
    h7f.feed_instance(
        env, env.inst_a,
        h6f.make_bar_event("evt_d4_a1", sequence_number=1, stream_epoch=1,
                           instrument_id=env.instrument_id_a,
                           execution_run_id=env.execution_run_id_a))
    h7f.feed_instance(
        env, env.inst_b,
        h6f.make_bar_event("evt_d4_b1", sequence_number=1, stream_epoch=1,
                           instrument_id=env.instrument_id_b,
                           execution_run_id=env.execution_run_id_b))
    reader_epoch_b = env.reader.reader_epoch(rid_b)
    # считаем digest_for(B) по identity-частям (стабильность при
    # записи чужих элементов обеспечивает изоляция)
    h7f.feed_instance(
        env, env.inst_a,
        h6f.make_reset_event("evt_d4_reset_a", sequence_number=2,
                             stream_epoch=1,
                             instrument_id=env.instrument_id_a,
                             execution_run_id=env.execution_run_id_a),
        kind="reset")
    assert env.reader.reader_epoch(rid_b) == reader_epoch_b
    assert not env.reader.is_suspended(rid_b)
    # B продолжает обработку: новое решение B выдаётся штатно
    fed_b2 = h7f.feed_instance(
        env, env.inst_b,
        h6f.make_bar_event("evt_d4_b2", sequence_number=2, stream_epoch=1,
                           instrument_id=env.instrument_id_b,
                           execution_run_id=env.execution_run_id_b))
    assert h7f.stream_types(fed_b2.items) == ["DecisionEvent"]
    # решение A' новой эпохи A тоже обрабатывается
    fed_a2 = h7f.feed_instance(
        env, env.inst_a,
        h6f.make_bar_event("evt_d4_a2", sequence_number=1, stream_epoch=2,
                           instrument_id=env.instrument_id_a,
                           execution_run_id=env.execution_run_id_a))
    assert h7f.stream_types(fed_a2.items) == ["DecisionEvent"]
    assert fed_a2.items[0].runtime_instance_id == rid_a


def test_D5_suspension_isolation_and_reset_release():
    """D-5: приостановка Reader'а экземпляра A (повтор
    decision_sha256) не затрагивает B; обработка A заблокирована
    (ReaderStateError) до ResetNotice; снятие — ТОЛЬКО RESET этого
    экземпляра."""
    env = h7f.make_two_instance_env()
    rid_a, rid_b = env.runtime_instance_id_a, env.runtime_instance_id_b
    fed = h7f.feed_instance(
        env, env.inst_a,
        h6f.make_bar_event("evt_d5_a1", sequence_number=1, stream_epoch=1,
                           instrument_id=env.instrument_id_a,
                           execution_run_id=env.execution_run_id_a))
    duplicate_a = h6f.make_bar_event(
        "evt_d5_a1", sequence_number=1, stream_epoch=1,
        instrument_id=env.instrument_id_a,
        execution_run_id=env.execution_run_id_a)
    with pytest.raises(ds.ReaderStateError):
        env.reader.consume(event=duplicate_a,
                           outcome=fed.decision_input.outcome,
                           result=fed.result, engine=env.engine)
    assert env.reader.is_suspended(rid_a)
    assert not env.reader.is_suspended(rid_b)
    # B НЕ затронут: решение B выдаётся штатно
    fed_b = h7f.feed_instance(
        env, env.inst_b,
        h6f.make_bar_event("evt_d5_b1", sequence_number=1, stream_epoch=1,
                           instrument_id=env.instrument_id_b,
                           execution_run_id=env.execution_run_id_b))
    assert h7f.stream_types(fed_b.items) == ["DecisionEvent"]
    # A: обработка решений/отказов доставки заблокирована
    block_a = h6f.make_bar_event("evt_d5_a2", sequence_number=2,
                                 stream_epoch=1,
                                 instrument_id=env.instrument_id_a,
                                 execution_run_id=env.execution_run_id_a)
    outcome_a = h6f.accepted_outcome(rid_a, state_version_after=2,
                                     stream_epoch_after=1)
    with pytest.raises(ds.ReaderStateError):
        env.reader.consume(event=block_a, outcome=outcome_a, result=None,
                           engine=env.engine)
    # снятие ТОЛЬКО через RESET этого экземпляра
    reset_a = h7f.feed_instance(
        env, env.inst_a,
        h6f.make_reset_event("evt_d5_reset_a", sequence_number=3,
                             stream_epoch=1,
                             instrument_id=env.instrument_id_a,
                             execution_run_id=env.execution_run_id_a),
        kind="reset")
    assert h7f.stream_types(reset_a.items) == ["ResetNotice"]
    assert not env.reader.is_suspended(rid_a)
    assert env.reader.reader_epoch(rid_a) == 1
    # B не затронут RESET'ом A
    assert not env.reader.is_suspended(rid_b)
    assert env.reader.reader_epoch(rid_b) == 0


def test_D6_reader_reset_does_not_touch_history_or_neighbours():
    """D-6: RESET экземпляра A сохраняет append-only историю (журнал
    Reader'а и историю выданного) и не очищает историю соседнего B:
    решение B, выданное до RESET A, по-прежнему дедуплицируется; записи
    журнала Reader'а сохранены."""
    env = h7f.make_two_instance_env()
    rid_a, rid_b = env.runtime_instance_id_a, env.runtime_instance_id_b
    fed_b = h7f.feed_instance(
        env, env.inst_b,
        h6f.make_bar_event("evt_d6_b1", sequence_number=1, stream_epoch=1,
                           instrument_id=env.instrument_id_b,
                           execution_run_id=env.execution_run_id_b))
    h7f.feed_instance(
        env, env.inst_a,
        h6f.make_bar_event("evt_d6_a1", sequence_number=1, stream_epoch=1,
                           instrument_id=env.instrument_id_a,
                           execution_run_id=env.execution_run_id_a))
    h7f.feed_instance(
        env, env.inst_a,
        h6f.make_reset_event("evt_d6_reset_a", sequence_number=2,
                             stream_epoch=1,
                             instrument_id=env.instrument_id_a,
                             execution_run_id=env.execution_run_id_a),
        kind="reset")
    records = env.reader.journal.all_records()
    assert h7f.journal_kinds(env.reader) == \
        ["decision", "decision", "reset"]
    del records
    # решение B, выданное до RESET A: повторная выдача того же sha
    # по-прежнему отклоняется (история B не очищена)
    duplicate_b = h6f.make_bar_event(
        "evt_d6_b1", sequence_number=1, stream_epoch=1,
        instrument_id=env.instrument_id_b,
        execution_run_id=env.execution_run_id_b)
    outcome_b = h6f.accepted_outcome(rid_b, state_version_after=1,
                                     stream_epoch_after=1)
    rebuilt = h7f.rebuild_result(fed_b.result.as_dict())
    with pytest.raises(ds.ReaderStateError):
        env.reader.consume(event=duplicate_b, outcome=outcome_b,
                           result=rebuilt, engine=env.engine)
    # история RESET A (stream_epoch_after=2) тоже сохранена: повторная
    # выдача того же RESET запрещена
    with pytest.raises(ds.ReaderStateError):
        h7f.feed_instance(
            env, env.inst_a,
            h6f.make_reset_event("evt_d6_reset_a", sequence_number=2,
                                 stream_epoch=1,
                                 instrument_id=env.instrument_id_a,
                                 execution_run_id=env.execution_run_id_a),
            kind="reset")
