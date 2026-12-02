# decision_stream/tests/test_c_idempotency.py
# SAMSUNG V4 — STAGE H.7.0. Группа C — Идемпотентность (ТЗ §11).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяется: повтор decision_sha256 (отказ + приостановка
# экземпляра Reader'а); повтор RESET; повтор SuspensionNotice
# (идемпотентный no-op + аудит); повторное чтение одного диапазона;
# переключение между режимами чтения (без повторной выдачи).

from __future__ import annotations

import pytest

import decision_stream as ds
from decision_engine.errors import DecisionStateError

import h6_test_fixtures as h6f
import h7_test_fixtures as h7f


def test_C1_duplicate_decision_sha256_rejected(h7_env):
    """C-1: повтор уже выданного решения (decision_sha256) через
    INLINE — отказ с диагностикой и ЛОКАЛЬНОЙ приостановкой
    экземпляра Reader'а (зеркало P-19); повторных записей нет."""
    env = h7_env
    event = h6f.make_bar_event("evt_c1_0001", sequence_number=1,
                               stream_epoch=1)
    fed = h7f.feed(env, event)
    assert len(fed.items) == 1
    records_before = env.reader.journal.count()
    digest_before = env.reader.journal.digest()
    # повторная передача ТОГО ЖЕ результата (без decide) — повтор уже
    # выданного решения (протокольное нарушение вызывающего кода)
    with pytest.raises(ds.ReaderStateError) as exc_info:
        env.reader.consume(event=event, outcome=fed.decision_input.outcome,
                           result=fed.result, engine=env.engine)
    assert "decision_sha256" in str(exc_info.value)
    assert env.reader.is_suspended(env.runtime_instance_id)
    assert env.reader.suspension_reason(env.runtime_instance_id)
    # повторных записей нет; история не изменена
    assert env.reader.journal.count() == records_before
    assert env.reader.journal.digest() == digest_before


def test_C2_duplicate_reset_rejected(h7_env):
    """C-2: повтор RESET того же (runtime_instance_id,
    stream_epoch_after) — отказ + приостановка (DC-2)."""
    env = h7_env
    h7f.feed(env, h6f.make_bar_event("evt_c2_0001", sequence_number=1,
                                     stream_epoch=1))
    reset_event = h6f.make_reset_event("evt_c2_reset", sequence_number=2,
                                       stream_epoch=1)
    fed = h7f.feed(env, reset_event, kind="reset")
    assert h7f.stream_types(fed.items) == ["ResetNotice"]
    with pytest.raises(ds.ReaderStateError):
        h7f.feed(env, reset_event, kind="reset")
    assert env.reader.is_suspended(env.runtime_instance_id)


def test_C3_repeated_suspension_notice_no_duplicate(h7_env):
    """C-3: повтор SuspensionNotice с той же причиной — идемпотентный
    no-op: повторного события нет; факт повторного наблюдения — в
    аудите Reader'а (suspension_observation)."""
    env = h7_env
    event = h6f.make_bar_event("evt_c3_0001", sequence_number=1,
                               stream_epoch=1)
    h7f.feed(env, event)
    duplicate = h6f.make_bar_event("evt_c3_0001", sequence_number=1,
                                   stream_epoch=1)
    inp = h6f.unit_input(env.engine, duplicate,
                         dict(h7f.DEMO_BLOCK_OUTPUTS),
                         runtime_instance_id=env.runtime_instance_id,
                         instrument_id=env.instrument_id,
                         execution_run_id=env.execution_run_id)
    with pytest.raises(DecisionStateError) as exc_info:
        env.engine.decide(inp)
    first = env.reader.consume(event=duplicate, outcome=inp.outcome,
                               result=None, engine=env.engine,
                               decide_error=exc_info.value)
    assert h7f.stream_types(first) == ["SuspensionNotice"]
    count = env.reader.journal.count()
    # повторное наблюдение той же приостановки — no-op
    second = env.reader.consume(event=duplicate, outcome=inp.outcome,
                                result=None, engine=env.engine,
                                decide_error=exc_info.value)
    assert second == ()
    assert env.reader.journal.count() == count + 1   # только аудит-факт
    assert h7f.journal_kinds(env.reader)[-1] == "suspension_observation"


def test_C4_repeated_range_replay(h7_env):
    """C-4: повторное чтение одного диапазона — без повторных
    элементов; digest журнала Reader'а стабилен."""
    from decision_engine import DecisionJournal
    from h6_test_fixtures import accepted_outcome, make_bar_event
    env = h7f.make_env()
    engine = env.engine
    for seq in (1, 2):
        event = make_bar_event(f"evt_c4_{seq:04d}", sequence_number=seq,
                               stream_epoch=1)
        inp = h6f.unit_input(engine, event, dict(h7f.DEMO_BLOCK_OUTPUTS),
                             runtime_instance_id=env.runtime_instance_id)
        result = engine.decide(inp)
        env.reader.consume(event=event, outcome=inp.outcome, result=result,
                           engine=engine)
    # тот же журнал через replay (новый Reader)
    journal_reader = ds.DecisionStreamReader(
        bindings={env.runtime_instance_id: env.instance})
    journal = DecisionJournal()
    for record in engine.journal.all_records():
        journal.append(record)   # публичный append (копия источника)
    first = journal_reader.replay(journal)
    assert len(first) == 2
    digest = journal_reader.journal.digest()
    second = journal_reader.replay(journal)
    assert second == ()
    assert journal_reader.journal.digest() == digest
    assert journal_reader.consumed_source_records() == 2


def test_C5_mode_switch_inline_to_journal(h7_env):
    """C-5: переключение INLINE → JOURNAL — уже выданные (inline)
    решения/RESET пропускаются при replay без повторной выдачи и без
    ошибок (общие реестры выданного)."""
    env = h7_env
    event = h6f.make_bar_event("evt_c5_0001", sequence_number=1,
                               stream_epoch=1)
    h7f.feed(env, event)
    reset_event = h6f.make_reset_event("evt_c5_reset", sequence_number=2,
                                       stream_epoch=1)
    h7f.feed(env, reset_event, kind="reset")
    count = env.reader.journal.count()
    digest = env.reader.journal.digest()
    # replay того же журнала H.6 тем же Reader'ом
    items = env.reader.replay(env.engine.journal)
    assert items == ()
    assert env.reader.journal.count() == count
    assert env.reader.journal.digest() == digest


def test_C6_mode_switch_journal_to_inline_strict(h7_env):
    """C-6: переключение JOURNAL → INLINE — повторная выдача уже
    выданного решения через INLINE-вход запрещена (strict: повтор уже
    выданного решения — отказ + приостановка, DC-1)."""
    from h6_test_fixtures import (accepted_outcome, build_e2e,
                                  make_bar_event)
    env = build_e2e()
    reader = h7f.make_e2e_reader(env)
    rid = env.instance.runtime_instance_id
    batch = [
        make_bar_event("evt_c6_0001", sequence_number=1,
                       execution_run_id=env.run_spec.execution_run_id),
        make_bar_event("evt_c6_0002", sequence_number=2,
                       execution_run_id=env.run_spec.execution_run_id),
    ]
    h6f.run_batch_through_engine(env, batch)
    items = reader.replay(env.engine.journal)
    assert len(items) == 2
    assert not reader.is_suspended(rid)
    # INLINE-повтор первой записи: событие/исход/результат
    # восстанавливаются из записи журнала Reader'а публичными средствами
    record = [rec for rec in reader.journal.all_records()
              if rec["kind"] == "decision"][0]
    payload = record["payload"]
    event = make_bar_event(payload["event_id"],
                           sequence_number=payload["sequence_number"],
                           stream_epoch=payload["stream_epoch"],
                           execution_run_id=env.run_spec.execution_run_id)
    outcome = accepted_outcome(
        rid, state_version_after=payload["state_version_after"],
        stream_epoch_after=event.stream_epoch)
    result = h7f.rebuild_result(payload["result"])
    with pytest.raises(ds.ReaderStateError):
        reader.consume(event=event, outcome=outcome, result=result,
                       engine=env.engine)
    assert reader.is_suspended(rid)


def test_C7_history_survives_reset_on_replay(h7_env):
    """C-7: повторное чтение записей прежней эпохи ПОСЛЕ RESET —
    пропуск без повторной выдачи и без ошибки (история выданного —
    append-only; «повторное чтение уже обработанных записей не
    создаёт повторных элементов»)."""
    env = h7_env
    event = h6f.make_bar_event("evt_c7_0001", sequence_number=1,
                               stream_epoch=1)
    h7f.feed(env, event)
    reset_event = h6f.make_reset_event("evt_c7_reset", sequence_number=2,
                                       stream_epoch=1)
    h7f.feed(env, reset_event, kind="reset")
    assert env.reader.reader_epoch(env.runtime_instance_id) == 1
    count = env.reader.journal.count()
    # replay полного журнала: решение прежней эпохи и RESET уже
    # выданы inline — пропускаются; ошибка «старой эпохи» не возникает
    items = env.reader.replay(env.engine.journal)
    assert items == ()
    assert env.reader.journal.count() == count
    assert not env.reader.is_suspended(env.runtime_instance_id)


def test_C8_registry_cleared_by_reset_allows_new_decisions(h7_env):
    """C-8: после RESET реестр выданных решений экземпляра очищен —
    новое решение (новая эпоха) выдаётся; при этом реестр НЕ
    «запоминает» решения старой эпохи как блокирующие (DC-1:
    «RESET: очистка реестра выданного»)."""
    env = h7_env
    event = h6f.make_bar_event("evt_c8_0001", sequence_number=1,
                               stream_epoch=1)
    h7f.feed(env, event)
    reset_event = h6f.make_reset_event("evt_c8_reset", sequence_number=2,
                                       stream_epoch=1)
    h7f.feed(env, reset_event, kind="reset")
    snapshot = env.reader.reader_state_snapshot()
    instance_state = snapshot["instances"][env.runtime_instance_id]
    assert instance_state["issued_decisions"] == []
    assert instance_state["reader_epoch"] == 1
    assert instance_state["epoch_floor"] == 2
