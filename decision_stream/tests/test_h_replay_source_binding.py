# decision_stream/tests/test_h_replay_source_binding.py
# SAMSUNG V4 — STAGE H.7.0.1. Группа H — изоляция replay-источника
# (целевые коррекции H.7.0.1, блокер «привязка Replay к источнику»).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяется (H.7.0.1 §1–§2): первый вызов replay()/replay_instance()
# привязывает Reader к конкретному ОБЪЕКТУ DecisionJournal; все
# последующие вызовы обоих методов обязаны использовать тот же
# объект-источник. Передача другого объекта журнала (той же длины,
# более длинного, равного по содержимому) отклоняется
# ReaderInputError'ом ДО обработки и без продвижения курсоров и без
# записей в журнал Reader'а. Привязка — по идентичности ОБЪЕКТА (`is`),
# НЕ по digest/содержимому/длине: append-only журнал закономерно
# растёт, и тот же продолжающий пополняться журнал обрабатывается
# корректно; совместное использование replay() и replay_instance()
# для одного источника разрешено; привязка НЕ очищается RESET'ом
# отдельного экземпляра. Все обращения к журналу H.6 — только через
# публичные API (all_records()/journal_for()/append*/count/digest).

from __future__ import annotations

import pytest

import decision_stream as ds

import h6_test_fixtures as h6f
import h7_test_fixtures as h7f


def _journal_copy(source):
    """ДРУГОЙ объект DecisionJournal с идентичным содержимым
    (публичные all_records() + append() H.6; никаких приватных
    полей). Используется как подменный источник в негативных
    сценариях H-1…H-3, H-6, H-7."""
    from decision_engine import DecisionJournal
    journal = DecisionJournal()
    for record in source.all_records():
        journal.append(record)
    return journal


def _feed_one_decision(env, event_id, *, sequence_number: int = 1,
                       stream_epoch: int = 1):
    """Одно решение через публичный decide() H.6 (запись решения
    попадает в журнал H.6 через append_decision самого движка);
    Reader.inline-потребление НЕ выполняется (чистый replay-сценарий)."""
    event = h6f.make_bar_event(event_id, sequence_number=sequence_number,
                               stream_epoch=stream_epoch,
                               instrument_id=env.instrument_id,
                               execution_run_id=env.execution_run_id)
    decision_input = h6f.unit_input(
        env.engine, event, dict(h7f.DEMO_BLOCK_OUTPUTS),
        runtime_instance_id=env.runtime_instance_id,
        instrument_id=env.instrument_id,
        execution_run_id=env.execution_run_id)
    return env.engine.decide(decision_input)


def _feed_reset_decision(env, event_id, *, sequence_number: int):
    """RESET-решение через публичный decide(kind="reset") H.6 (запись
    reset попадает в журнал H.6; Reader.inline-потребление не
    выполняется)."""
    event = h6f.make_reset_event(event_id, sequence_number=sequence_number,
                                 instrument_id=env.instrument_id,
                                 execution_run_id=env.execution_run_id)
    decision_input = h6f.unit_input(
        env.engine, event, dict(h7f.DEMO_BLOCK_OUTPUTS),
        runtime_instance_id=env.runtime_instance_id,
        instrument_id=env.instrument_id,
        execution_run_id=env.execution_run_id, kind="reset")
    return env.engine.decide(decision_input)


def test_H1_replay_rejects_other_journal_same_length():
    """H-1: после частичного replay передача ДРУГОГО объекта журнала
    ТОЙ ЖЕ длины (идентичного по содержимому) отклоняется
    ReaderInputError'ом — привязка по идентичности объекта, а не по
    содержимому/длине; обработка не выполняется."""
    env = h7f.make_env()
    _feed_one_decision(env, "evt_h1_0001")
    _feed_one_decision(env, "evt_h1_0002", sequence_number=2)
    reader = env.reader
    first = reader.replay(env.engine.journal)   # привязка + прогон
    assert h7f.stream_types(first) == ["DecisionEvent", "DecisionEvent"]
    other = _journal_copy(env.engine.journal)
    assert other is not env.engine.journal
    assert other.count() == env.engine.journal.count()   # та же длина
    with pytest.raises(ds.ReaderInputError) as excinfo:
        reader.replay(other)
    assert "источник replay не совпадает" in str(excinfo.value)
    assert "fail-closed" in str(excinfo.value)
    # Reader продолжает работать с привязанным источником
    assert reader.replay(env.engine.journal) == ()


def test_H2_replay_rejects_other_journal_longer():
    """H-2: передача другого, БОЛЕЕ ДЛИННОГО журнала отклоняется —
    рост подменного источника не обходит проверку (cursor-проверки
    по длине недостаточно; привязка к объекту)."""
    env = h7f.make_env()
    _feed_one_decision(env, "evt_h2_0001")
    reader = env.reader
    assert len(reader.replay(env.engine.journal)) == 1
    longer = _journal_copy(env.engine.journal)
    # +1 запись через ПУБЛИЧНЫЙ append_decision H.6 (решение другого
    # экземпляра из независимой среды)
    env_extra = h7f.make_env(
        runtime_instance_id=h7f.RUNTIME_INSTANCE_B,
        instrument_id=h6f.INSTRUMENT_ID_B,
        execution_run_id=h6f.EXECUTION_RUN_B)
    extra_result = _feed_one_decision(env_extra, "evt_h2_extra")
    longer.append_decision(extra_result)
    assert longer.count() == env.engine.journal.count() + 1
    with pytest.raises(ds.ReaderInputError) as excinfo:
        reader.replay(longer)
    assert "источник replay не совпадает" in str(excinfo.value)
    # и replay_instance() на подменном источнике отклоняется так же
    with pytest.raises(ds.ReaderInputError):
        reader.replay_instance(longer, env.runtime_instance_id)
    assert reader.replay(env.engine.journal) == ()


def test_H3_replay_instance_source_substitution_rejected():
    """H-3: подмена источника через replay_instance() отклоняется —
    в том числе когда Reader изначально привязан через
    replay_instance(); общий объект-источник для обоих методов."""
    env = h7f.make_env()
    _feed_one_decision(env, "evt_h3_0001")
    reader = env.reader
    rid = env.runtime_instance_id
    items = reader.replay_instance(env.engine.journal, rid)   # привязка
    assert h7f.stream_types(items) == ["DecisionEvent"]
    other = _journal_copy(env.engine.journal)
    with pytest.raises(ds.ReaderInputError) as excinfo:
        reader.replay_instance(other, rid)
    assert "источник replay не совпадает" in str(excinfo.value)
    # и через replay() та же подмена отклоняется (общая привязка)
    with pytest.raises(ds.ReaderInputError):
        reader.replay(other)
    # оба пути продолжают работать с привязанным источником
    assert reader.replay_instance(env.engine.journal, rid) == ()
    assert reader.replay(env.engine.journal) == ()


def test_H4_replay_instance_then_replay_same_object_allowed():
    """H-4: переключение replay_instance() → replay() для ОДНОГО И ТОГО
    ЖЕ объекта-источника разрешено; каждая запись источника
    обрабатывается ровно один раз (отпечатки)."""
    env = h7f.make_env()
    _feed_one_decision(env, "evt_h4_0001")
    # отказ доставки БЕЗ экземпляра — виден только на replay()-пути
    env.engine.journal.append_delivery_failure(
        h6f.make_bar_event("evt_h4_rej", sequence_number=2,
                           instrument_id=env.instrument_id,
                           execution_run_id=env.execution_run_id),
        h6f.rejected_outcome("NO_INSTANCE_FOR_KEY",
                             runtime_instance_id=None),
        runtime_instance_id=None)
    reader = env.reader
    rid = env.runtime_instance_id
    items_instance = reader.replay_instance(env.engine.journal, rid)
    assert h7f.stream_types(items_instance) == ["DecisionEvent"]
    # тот же ОБЪЕКТ источника — разрешено
    items_full = reader.replay(env.engine.journal)
    assert h7f.stream_types(items_full) == ["DeliveryFailureNotice"]
    # каждая запись обработана ровно один раз
    kinds = h7f.journal_kinds(reader)
    assert kinds.count("decision") == 1
    assert kinds.count("delivery_failure") == 1
    # повторные вызовы обоих путей — пусто (идемпотентность)
    assert reader.replay(env.engine.journal) == ()
    assert reader.replay_instance(env.engine.journal, rid) == ()


def test_H5_same_journal_growth_continues():
    """H-5: дополнение ТОГО ЖЕ исходного журнала новыми записями
    продолжает корректно обрабатываться — append-only рост источника
    не является подменой (привязка по объекту, не по digest/длине)."""
    env = h7f.make_env()
    _feed_one_decision(env, "evt_h5_0001")
    reader = env.reader
    first = reader.replay(env.engine.journal)   # привязка
    assert h7f.stream_types(first) == ["DecisionEvent"]
    assert reader.global_cursor() == env.engine.journal.count()
    # источник продолжает пополняться (append-only) БЕЗ
    # inline-потребления: RESET + решение новой эпохи
    _feed_reset_decision(env, "evt_h5_reset", sequence_number=3)
    _feed_one_decision(env, "evt_h5_0003", stream_epoch=2)
    second = reader.replay(env.engine.journal)   # ТОТ ЖЕ объект
    assert h7f.stream_types(second) == ["ResetNotice", "DecisionEvent"]
    assert reader.global_cursor() == env.engine.journal.count()
    assert reader.instance_cursor(env.runtime_instance_id) == 3
    assert reader.reader_epoch(env.runtime_instance_id) == 1
    # повторный replay — пусто
    assert reader.replay(env.engine.journal) == ()


def test_H6_rejection_leaves_cursors_and_journal_untouched():
    """H-6: при отказе из-за подмены источника курсоры (глобальный и
    по экземпляру), реестр отпечатков, журнал Reader'а (состав,
    digest, записи) и снимок состояния НЕ меняются; Reader остаётся
    работоспособным на привязанном источнике."""
    env = h7f.make_env()
    _feed_one_decision(env, "evt_h6_0001")
    reader = env.reader
    rid = env.runtime_instance_id
    # частичный прогон через replay_instance
    items = reader.replay_instance(env.engine.journal, rid)
    assert len(items) == 1
    state_before = reader.reader_state_snapshot()
    cursor_before = reader.global_cursor()
    inst_cursor_before = reader.instance_cursor(rid)
    consumed_before = reader.consumed_source_records()
    count_before = reader.journal.count()
    digest_before = reader.journal.digest()
    records_before = list(reader.journal.all_records())
    other = _journal_copy(env.engine.journal)
    # подмена через replay() — отказ
    with pytest.raises(ds.ReaderInputError):
        reader.replay(other)
    # подмена через replay_instance() — тот же отказ
    with pytest.raises(ds.ReaderInputError):
        reader.replay_instance(other, rid)
    # ни курсоры, ни журнал Reader'а не изменились
    assert reader.global_cursor() == cursor_before
    assert reader.instance_cursor(rid) == inst_cursor_before
    assert reader.consumed_source_records() == consumed_before
    assert reader.journal.count() == count_before
    assert reader.journal.digest() == digest_before
    assert list(reader.journal.all_records()) == records_before
    assert reader.reader_state_snapshot() == state_before
    assert state_before["replay_source_bound"] is True
    # Reader работоспособен на привязанном источнике
    assert reader.replay(env.engine.journal) == ()


def test_H7_reset_does_not_clear_source_binding():
    """H-7: RESET отдельного экземпляра НЕ очищает привязку
    replay-источника: после inline-RESET того же экземпляра тот же
    объект-источник продолжает обрабатываться, а подменный журнал
    по-прежнему отклоняется (привязка — состояние уровня Reader'а)."""
    env = h7f.make_env()
    _feed_one_decision(env, "evt_h7_0001")
    reader = env.reader
    rid = env.runtime_instance_id
    assert len(reader.replay(env.engine.journal)) == 1   # привязка
    # inline RESET экземпляра (DC-2; owner-lifecycle вне Reader'а)
    reset_fed = h7f.feed(
        env,
        h6f.make_reset_event("evt_h7_reset", sequence_number=2,
                             instrument_id=env.instrument_id,
                             execution_run_id=env.execution_run_id),
        kind="reset")
    assert h7f.stream_types(reset_fed.items) == ["ResetNotice"]
    assert reader.reader_epoch(rid) == 1
    # источник пополняется решением новой эпохи
    _feed_one_decision(env, "evt_h7_0002", stream_epoch=2)
    items = reader.replay(env.engine.journal)   # тот же объект — разрешено
    assert h7f.stream_types(items) == ["DecisionEvent"]
    # подмена источника по-прежнему отклоняется (привязка пережила RESET)
    with pytest.raises(ds.ReaderInputError) as excinfo:
        reader.replay(_journal_copy(env.engine.journal))
    assert "источник replay не совпадает" in str(excinfo.value)
