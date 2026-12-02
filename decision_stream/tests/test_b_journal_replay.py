# decision_stream/tests/test_b_journal_replay.py
# SAMSUNG V4 — STAGE H.7.0. Группа B — Journal replay (ТЗ §11).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяется: чтение всех ЧЕТЫРЁХ видов записей журнала H.6
# (decision / reset / delivery_failure / cadence_not_selected) через
# ПУБЛИЧНЫЕ методы; совпадение INLINE и JOURNAL для эквивалентных
# источников; повторный replay без дублирования; корректная работа
# курсоров (глобального и по экземпляру).

from __future__ import annotations

import pytest

import decision_stream as ds

import h6_test_fixtures as h6f
import h7_test_fixtures as h7f


def _glue_env_with_all_four_kinds(demo_definition_mapping):
    """E2E-среда с журналом H.6, содержащим ВСЕ ЧЕТЫРЕ вида записей:
    decision, reset, delivery_failure, cadence_not_selected."""
    from h6_test_fixtures import (build_e2e, make_bar_event,
                                  make_price_event, make_reset_event)
    env = build_e2e(cadence_mode="BAR_ONLY")
    run_id = env.run_spec.execution_run_id
    batch1 = [
        make_bar_event("evt_b1_0001", sequence_number=1,
                       execution_run_id=run_id),
        make_price_event("evt_b1_tick", sequence_number=2,
                         execution_run_id=run_id),   # cadence
        make_reset_event("evt_b1_reset", sequence_number=3,
                         execution_run_id=run_id),
    ]
    h6f.run_batch_through_engine(env, batch1)
    # владелец: reinitialize() + activate() после RESET [ФАКТ H.5]
    env.controller.reinitialize(env.instance)
    env.controller.activate(env.instance)
    batch2 = [
        make_bar_event("evt_b1_0002", sequence_number=1, stream_epoch=2,
                       execution_run_id=run_id),
    ]
    h6f.run_batch_through_engine(env, batch2)
    # отказ доставки (H3_REJECTED) — публичный append журнала H.6
    rejected = h6f.make_bar_event("evt_b1_rej", sequence_number=2,
                                  stream_epoch=2,
                                  execution_run_id=run_id)
    outcome = h6f.rejected_outcome(
        "H3_REJECTED",
        runtime_instance_id=env.instance.runtime_instance_id,
        error="ValueError: fixture rejection")
    env.engine.journal.append_delivery_failure(
        rejected, outcome,
        runtime_instance_id=env.instance.runtime_instance_id)
    return env, rejected, outcome


def test_B1_all_four_record_kinds_read(demo_definition_mapping):
    """B-1: replay читает ВСЕ ЧЕТЫРЕ вида записей журнала H.6 через
    публичный all_records(): decision → DC-1, reset → DC-2,
    delivery_failure → DC-4, cadence → audit-only факт."""
    env, rejected, outcome = _glue_env_with_all_four_kinds(
        demo_definition_mapping)
    source_kinds = {record["kind"] for record in
                    env.engine.journal.all_records()}
    assert {"cadence_not_selected", "reset",
            "delivery_failure"} <= source_kinds
    assert source_kinds & set(ds.DECISION_KIND_VALUES), \
        "в журнале обязана быть минимум одна запись решения"
    reader = h7f.make_e2e_reader(env)
    items = reader.replay(env.engine.journal)
    types = h7f.stream_types(items)
    decision_kinds_in_source = len([record for record in
                                    env.engine.journal.all_records()
                                    if record["kind"] in
                                    ds.DECISION_KIND_VALUES])
    assert types.count("DecisionEvent") == decision_kinds_in_source
    assert "ResetNotice" in types
    assert "DeliveryFailureNotice" in types
    kinds = h7f.journal_kinds(reader)
    assert kinds.count("cadence_not_selected") == 1  # audit-only
    reset = [item for item in items
             if isinstance(item, ds.ResetNotice)][0]
    assert reset.trigger == ds.RESET_TRIGGER_EVENT
    assert reset.stream_epoch_after == 2
    failure = [item for item in items
               if isinstance(item, ds.DeliveryFailureNotice)][0]
    assert failure.reason_code == "H3_REJECTED"
    assert failure.event_id == rejected.event_id


def test_B2_inline_and_journal_equivalence(demo_definition_mapping):
    """B-2: совпадение INLINE и JOURNAL для эквивалентных источников —
    потоки (без поля source) идентичны по содержанию и порядку."""
    from h6_test_fixtures import build_e2e, make_bar_event
    env = build_e2e()
    batch = [
        make_bar_event("evt_b2_0001", sequence_number=1,
                       execution_run_id=env.run_spec.execution_run_id),
        make_bar_event("evt_b2_0002", sequence_number=2,
                       execution_run_id=env.run_spec.execution_run_id),
        make_bar_event("evt_b2_0003", sequence_number=3,
                       execution_run_id=env.run_spec.execution_run_id),
    ]
    # Reader 1 — INLINE
    inline_reader = h7f.make_e2e_reader(env)
    h7f.run_glue_with_reader(env, batch, inline_reader)
    # Reader 2 — JOURNAL (тот же журнал, новый Reader)
    journal_reader = h7f.make_e2e_reader(env)
    journal_reader.replay(env.engine.journal)
    inline_stream = [h7f.identity_of_record(record)
                     for record in inline_reader.journal.all_records()
                     if record["kind"] == "decision"]
    journal_stream = [h7f.identity_of_record(record)
                      for record in journal_reader.journal.all_records()
                      if record["kind"] == "decision"]
    assert inline_stream == journal_stream
    # digest'ы журналов Reader'ов различаются только источником
    # (source в identity) — сверяем identity-части payload
    assert len(inline_stream) == len(journal_stream) == len(batch)


def test_B3_repeated_replay_no_duplicates(demo_definition_mapping):
    """B-3: повторный replay того же журнала не создаёт повторных
    элементов (курсор; digest журнала Reader'а стабилен)."""
    from h6_test_fixtures import build_e2e, make_bar_event
    env = build_e2e()
    batch = [
        make_bar_event("evt_b3_0001", sequence_number=1,
                       execution_run_id=env.run_spec.execution_run_id),
        make_bar_event("evt_b3_0002", sequence_number=2,
                       execution_run_id=env.run_spec.execution_run_id),
    ]
    h6f.run_batch_through_engine(env, batch)
    reader = h7f.make_e2e_reader(env)
    first = reader.replay(env.engine.journal)
    assert len(first) == 2
    digest_after_first = reader.journal.digest()
    count_after_first = reader.journal.count()
    second = reader.replay(env.engine.journal)
    assert second == ()
    assert reader.journal.digest() == digest_after_first
    assert reader.journal.count() == count_after_first
    third = reader.replay(env.engine.journal)
    assert third == ()
    assert reader.journal.digest() == digest_after_first


def test_B4_cursor_incremental_replay(demo_definition_mapping):
    """B-4: корректная работа курсоров — после новых записей журнала
    replay выдаёт ТОЛЬКО новые элементы; курсоры продвинутся ровно на
    число обработанных записей."""
    from h6_test_fixtures import (build_e2e, make_bar_event,
                                  make_reset_event)
    env = build_e2e()
    reader = h7f.make_e2e_reader(env)
    batch1 = [
        make_bar_event("evt_b4_0001", sequence_number=1,
                       execution_run_id=env.run_spec.execution_run_id),
        make_bar_event("evt_b4_0002", sequence_number=2,
                       execution_run_id=env.run_spec.execution_run_id),
    ]
    h6f.run_batch_through_engine(env, batch1)
    first = reader.replay(env.engine.journal)
    assert h7f.stream_types(first) == ["DecisionEvent", "DecisionEvent"]
    assert reader.global_cursor() == env.engine.journal.count()
    rid = env.instance.runtime_instance_id
    assert reader.instance_cursor(rid) == 2
    # RESET (владелец переинициализирует экземпляр после сброса)
    batch2 = [
        make_reset_event("evt_b4_reset", sequence_number=3,
                         execution_run_id=env.run_spec.execution_run_id),
    ]
    h6f.run_batch_through_engine(env, batch2)
    env.controller.reinitialize(env.instance)
    env.controller.activate(env.instance)
    second = reader.replay(env.engine.journal)
    assert h7f.stream_types(second) == ["ResetNotice"]
    assert reader.instance_cursor(rid) == 3
    # новые записи журнала (событие новой эпохи)
    batch3 = [
        make_bar_event("evt_b4_0003", sequence_number=1, stream_epoch=2,
                       execution_run_id=env.run_spec.execution_run_id),
    ]
    h6f.run_batch_through_engine(env, batch3)
    third = reader.replay(env.engine.journal)
    assert h7f.stream_types(third) == ["DecisionEvent"]
    assert reader.global_cursor() == env.engine.journal.count()
    assert reader.instance_cursor(rid) == 4
    # повторный replay — пусто
    assert reader.replay(env.engine.journal) == ()


def test_B5_replay_instance_and_visibility(demo_definition_mapping):
    """B-5: replay_instance (публичный journal_for) читает записи
    экземпляра; записи delivery_failure без runtime_instance_id на
    этом пути структурно недостижимы и доступны только через
    replay()."""
    from decision_engine import DecisionJournal
    env, rejected, outcome = _glue_env_with_all_four_kinds(
        demo_definition_mapping)
    rid = env.instance.runtime_instance_id
    # delivery_failure БЕЗ экземпляра (NO_INSTANCE_FOR_KEY)
    env.engine.journal.append_delivery_failure(
        rejected, h6f.rejected_outcome("NO_INSTANCE_FOR_KEY",
                                       runtime_instance_id=None),
        runtime_instance_id=None)
    reader = h7f.make_e2e_reader(env)
    items = reader.replay_instance(env.engine.journal, rid)
    types = h7f.stream_types(items)
    assert "ResetNotice" in types
    assert "DecisionEvent" in types
    # при инстанс-пути delivery_failure с rid=None не виден
    assert types.count("DeliveryFailureNotice") == 1   # только H3_REJECTED (с rid)
    # полный replay видит отказ БЕЗ экземпляра (уже прочитанные
    # записи инстанс-пути пропущены по отпечаткам)
    full_items = reader.replay(env.engine.journal)
    failures = [item for item in full_items
                if isinstance(item, ds.DeliveryFailureNotice)]
    assert len(failures) == 1
    assert failures[0].reason_code == "NO_INSTANCE_FOR_KEY"
    assert failures[0].runtime_instance_id is None
    # суммарно в журнале Reader'а — оба отказа (все записи источника
    # обработаны ровно один раз)
    failure_records = [record for record in reader.journal.all_records()
                       if record["kind"] == "delivery_failure"]
    assert len(failure_records) == 2
    assert {record["payload"]["reason_code"]
            for record in failure_records} == {"H3_REJECTED",
                                               "NO_INSTANCE_FOR_KEY"}


def test_B6_source_digest_public_api(demo_definition_mapping):
    """B-6: source_digest использует ПУБЛИЧНЫЕ digest()/digest_for()
    журнала H.6; digest по экземпляру согласован с составом записей."""
    from h6_test_fixtures import build_e2e, make_bar_event
    env = build_e2e()
    batch = [
        make_bar_event("evt_b6_0001", sequence_number=1,
                       execution_run_id=env.run_spec.execution_run_id),
    ]
    h6f.run_batch_through_engine(env, batch)
    reader = h7f.make_e2e_reader(env)
    snapshot = reader.source_digest(env.engine.journal)
    assert set(snapshot) == {"digest", "digest_for"}
    rid = env.instance.runtime_instance_id
    assert snapshot["digest"] == env.engine.journal.digest()
    assert snapshot["digest_for"][rid] == env.engine.journal.digest_for(rid)


def test_B7_replay_after_reset_no_reemission(demo_definition_mapping):
    """B-7: replay полного журнала ПОСЛЕ inline-RESET: записи прежней
    эпохи, уже выданные inline, пропускаются без повторной выдачи и
    без ошибки (история выданного — append-only); новые записи новой
    эпохи выдаются."""
    from h6_test_fixtures import (build_e2e, make_bar_event,
                                  make_reset_event)
    env = build_e2e()
    reader = h7f.make_e2e_reader(env)
    batch1 = [
        make_bar_event("evt_b7_0001", sequence_number=1,
                       execution_run_id=env.run_spec.execution_run_id),
        make_bar_event("evt_b7_0002", sequence_number=2,
                       execution_run_id=env.run_spec.execution_run_id),
    ]
    h7f.run_glue_with_reader(env, batch1, reader)   # inline: 2 решения
    batch2 = [
        make_reset_event("evt_b7_reset", sequence_number=3,
                         execution_run_id=env.run_spec.execution_run_id),
        make_bar_event("evt_b7_0003", sequence_number=1, stream_epoch=2,
                       execution_run_id=env.run_spec.execution_run_id),
    ]
    h7f.run_glue_with_reader(env, batch2, reader)   # inline: RESET + решение
    assert reader.reader_epoch(env.instance.runtime_instance_id) == 1
    # полный replay журнала (включая уже выданные записи) — без
    # повторов и без ошибок
    items = reader.replay(env.engine.journal)
    assert items == ()
    assert reader.journal.count() == 4   # 2 решения + reset + решение


def test_B8_unknown_instance_record_fails_closed(demo_definition_mapping):
    """B-8: запись журнала неизвестного экземпляра — ReaderInputError
    (молча пропустить неизвестную привязку запрещено; fail-closed)."""
    from decision_engine import DecisionJournal
    from h6_test_fixtures import accepted_outcome, make_bar_event
    env = h7f.make_env()
    foreign_event = make_bar_event("evt_foreign_1", sequence_number=1,
                                   stream_epoch=1)
    foreign_outcome = accepted_outcome("rti_unknown_instance",
                                       state_version_after=1,
                                       stream_epoch_after=1)
    del foreign_outcome
    # корректная reset-запись неизвестного экземпляра
    reset_outcome = accepted_outcome("rti_unknown_instance", kind="reset",
                                     state_version_after=2,
                                     stream_epoch_after=2)
    journal = DecisionJournal()
    journal.append_reset(runtime_instance_id="rti_unknown_instance",
                         event=foreign_event, outcome=reset_outcome)
    with pytest.raises(ds.ReaderInputError):
        reader = ds.DecisionStreamReader(
            bindings={env.runtime_instance_id: env.instance})
        reader.replay(journal)
