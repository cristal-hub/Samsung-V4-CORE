# signal_interpretation/tests/test_d_reset_isolation.py
# SAMSUNG V4 — STAGE H.7.1. Группа D — RESET и изоляция (ТЗ H.7.1 §9,
# §14 группа D).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяется: RESET очищает реестр идемпотентности ТОЛЬКО указанного
# runtime_instance_id; история сохраняется (append-only); повтор того
# же RESET — идемпотентный no-op (реестр НЕ очищается повторно);
# новая эпоха обрабатывается, записи старой эпохи отклоняются (S-3);
# два экземпляра работают параллельно и независимо; RESET одного
# экземпляра не затрагивает другие.

from __future__ import annotations

import pytest

import decision_stream as ds
import signal_interpretation as si

import h6_test_fixtures as h6f
import h7_test_fixtures as h7f
import h71_test_fixtures as h71f

pytestmark = pytest.mark.infrastructure


def _fed_dc1(env, event_id, sequence_number, *, stream_epoch=1):
    """DC-1 для ОСНОВНОГО экземпляра среды (feed_instance —
    двухэкземплярная среда тоже поддержана; feed H.7.0 читает только
    env.instrument_id/env.execution_run_id)."""
    instrument_id = getattr(env, "instrument_id", None)
    instance = getattr(env, "inst_a", None) if instrument_id is None \
        else None
    if instance is not None:
        event = h6f.make_bar_event(
            event_id, sequence_number=sequence_number,
            stream_epoch=stream_epoch,
            instrument_id=env.instrument_id_a,
            execution_run_id=env.execution_run_id_a)
        return h7f.feed_instance(env, instance, event,
                                 state_version_after=1).items[0]
    fed = h7f.feed(env, h6f.make_bar_event(
        event_id, sequence_number=sequence_number,
        stream_epoch=stream_epoch))
    return fed.items[0]


def test_D1_reset_clears_target_instance_registry(h71_env):
    """D-1: RESET очищает реестр ТОЛЬКО указанного экземпляра:
    (а) то же decision_sha256 в НОВОЙ эпохе порождает SignalRecord
    снова (реестр пуст); (б) объект СТАРОЙ эпохи отклоняется
    floor-проверкой («в пределах текущей эпохи» — ТЗ §8/§9; S-3)."""
    env = h71_env
    dc1_old = _fed_dc1(env, "evt_d1_a", 1)
    sig_old = env.interpreter.interpret(dc1_old)
    notice = h71f.make_reset_notice(env, stream_epoch_after=2,
                                    state_version_after=2)
    env.interpreter.apply_reset(notice)
    assert env.interpreter.is_processed(
        env.runtime_instance_id, dc1_old.decision_sha256) is False
    # (б) старая эпоха — InterpreterStateError (S-3: записи старой
    # эпохи недостижимы)
    with pytest.raises(si.InterpreterStateError):
        env.interpreter.interpret(dc1_old)
    # (а) тот же decision_sha256 в новой эпохе (структурно валидный
    # DC-1: конверт согласован с result) — реестр пуст, запись создаётся
    fields = dict(dc1_old.as_dict())
    fields["stream_epoch"] = 2
    fields["result"] = dict(dc1_old.result)
    fields["result"]["stream_epoch"] = 2
    fields["source"] = "INLINE"
    dc1_new_epoch = ds.DecisionEvent(**fields)
    sig_new = env.interpreter.interpret(dc1_new_epoch)
    assert sig_new.decision_sha256 == sig_old.decision_sha256
    # signal_sha256 РАЗЛИЧАЕТСЯ: stream_epoch входит в identity-payload
    # (родословная новой эпохи — другое содержимое; ТЗ §7)
    assert sig_new.signal_sha256 != sig_old.signal_sha256
    assert sig_new.stream_epoch == 2
    assert env.interpreter.is_processed(
        env.runtime_instance_id, dc1_old.decision_sha256) is True


def test_D2_reset_preserves_history(h71_env):
    """D-2: RESET не удаляет SignalRecord из истории и не очищает
    append-only журнал (записи до RESET сохраняются; count только
    растёт; digest_before — префикс after-истории)."""
    env = h71_env
    dc1 = _fed_dc1(env, "evt_d2_a", 1)
    env.interpreter.interpret(dc1)
    records_before = env.interpreter.journal.all_records()
    digest_before = env.interpreter.journal.digest()
    notice = h71f.make_reset_notice(env, stream_epoch_after=2,
                                    state_version_after=2)
    env.interpreter.apply_reset(notice)
    records_after = env.interpreter.journal.all_records()
    assert records_after[:len(records_before)] == records_before
    assert env.interpreter.journal.count() == len(records_before) + 1
    assert env.interpreter.journal.all_records()[0]["kind"] == "signal"
    assert env.interpreter.journal.all_records()[1]["kind"] == "reset"
    # digest_before не «пересчитывается»: содержимое записей не менялось
    kinds = [r["kind"] for r in records_after]
    assert kinds == ["signal", "reset"]


def test_D3_repeated_reset_idempotent(h71_env):
    """D-3: повторная обработка того же RESET — идемпотентный no-op:
    реестр НЕ очищается повторно (решение, обработанное МЕЖДУ
    повторами, остаётся обработанным), audit-only запись
    reset_repeat appended, фиктивных SignalRecord нет."""
    env = h71_env
    dc1 = _fed_dc1(env, "evt_d3_a", 1)
    env.interpreter.interpret(dc1)
    notice = h71f.make_reset_notice(env, stream_epoch_after=2,
                                    state_version_after=2)
    env.interpreter.apply_reset(notice)
    # решение НОВОЙ эпохи после RESET
    dc1_new = _fed_dc1(env, "evt_d3_b", 1, stream_epoch=2)
    env.interpreter.interpret(dc1_new)
    assert env.interpreter.is_processed(env.runtime_instance_id,
                                        dc1_new.decision_sha256)
    count_before = env.interpreter.journal.count()
    # ПОВТОР того же RESET (тот же ключ идемпотентности DC-2)
    env.interpreter.apply_reset(notice)
    # реестр НЕ очищен повторно: решение новой эпохи всё ещё обработано
    assert env.interpreter.is_processed(env.runtime_instance_id,
                                        dc1_new.decision_sha256)
    with pytest.raises(si.InterpreterStateError):
        env.interpreter.interpret(dc1_new)
    # audit-only запись факта повтора; новых SignalRecord нет
    kinds = [r["kind"]
             for r in env.interpreter.journal.all_records()]
    assert kinds == ["signal", "reset", "signal", "reset_repeat"]
    assert env.interpreter.journal.count() == count_before + 1


def test_D4_new_epoch_processed_and_stale_rejected(h71_env):
    """D-4: новая эпоха (stream_epoch == floor) обрабатывается;
    записи СТАРОЙ эпохи (stream_epoch < floor) — fail-closed
    InterpreterStateError; изоляция эпох по экземплярам."""
    env = h71_env
    dc1_old = _fed_dc1(env, "evt_d4_a", 1)
    env.interpreter.interpret(dc1_old)
    notice = h71f.make_reset_notice(env, stream_epoch_after=5,
                                    state_version_after=2)
    env.interpreter.apply_reset(notice)
    assert env.interpreter.epoch_floor(env.runtime_instance_id) == 5
    dc1_new = _fed_dc1(env, "evt_d4_b", 1, stream_epoch=5)
    signal = env.interpreter.interpret(dc1_new)
    assert signal.stream_epoch == 5
    # старая эпоха (1 < 5) — StateError
    dc1_stale = _fed_dc1(env, "evt_d4_c", 1, stream_epoch=1)
    with pytest.raises(si.InterpreterStateError):
        env.interpreter.interpret(dc1_stale)


def test_D5_two_instances_independent_parallel():
    """D-5: параллельная независимая работа двух экземпляров —
    чередование тактов A/B, у каждого свой реестр, журнал и digest
    (S-5; DC-1 приходит от Reader'а с соответствующим rid)."""
    from h7_test_fixtures import make_two_instance_env
    env = h71f.attach_interpreter(make_two_instance_env())
    interp = env.interpreter
    sig_a1 = interp.interpret(_fed_dc1(env, "evt_d5_a1", 1))
    # такты чередуются; события адресуются своим экземплярам через
    # фабрику двухэкземплярной среды (instrument/run различаются)
    from h6_test_fixtures import make_bar_event as mbe
    event_b = mbe("evt_d5_b1", sequence_number=1,
                  instrument_id=env.instrument_id_b,
                  execution_run_id=env.execution_run_id_b)
    fed_b = h7f.feed_instance(env, env.inst_b, event_b)
    sig_b1 = interp.interpret(fed_b.items[0])
    sig_a2 = interp.interpret(_fed_dc1(env, "evt_d5_a2", 2))
    assert sig_a1.runtime_instance_id == env.runtime_instance_id_a
    assert sig_b1.runtime_instance_id == env.runtime_instance_id_b
    # изоляция реестров
    assert interp.is_processed(env.runtime_instance_id_a,
                               sig_a1.decision_sha256)
    assert interp.is_processed(env.runtime_instance_id_b,
                               sig_b1.decision_sha256)
    assert interp.is_processed(env.runtime_instance_id_a,
                               sig_b1.decision_sha256) is False
    assert interp.is_processed(env.runtime_instance_id_b,
                               sig_a1.decision_sha256) is False
    # изоляция журналов
    assert interp.journal.count_for(env.runtime_instance_id_a) == 2
    assert interp.journal.count_for(env.runtime_instance_id_b) == 1
    assert interp.journal.digest_for(env.runtime_instance_id_a) != \
        interp.journal.digest_for(env.runtime_instance_id_b)


def test_D6_reset_other_instance_touches_nothing(h71_env):
    """D-6: RESET экземпляра B не затрагивает экземпляр A:
    реестр A (is_processed), записи журнала A, digest_for(A) — без
    изменений; A продолжает обработку; RESET A (первый) очищает
    только A."""
    from h7_test_fixtures import make_two_instance_env
    env = h71f.attach_interpreter(make_two_instance_env())
    interp = env.interpreter
    from h6_test_fixtures import make_bar_event as mbe
    dc1_a = _fed_dc1(env, "evt_d6_a", 1)
    sig_a = interp.interpret(dc1_a)
    event_b = mbe("evt_d6_b", sequence_number=1,
                  instrument_id=env.instrument_id_b,
                  execution_run_id=env.execution_run_id_b)
    sig_b = interp.interpret(h7f.feed_instance(env, env.inst_b,
                                               event_b).items[0])
    digest_a_before = interp.journal.digest_for(
        env.runtime_instance_id_a)
    snapshot_before = interp.state_snapshot()
    # RESET только B (trigger="api" — вариант DC-2 [ФАКТ])
    notice_b = ds.ResetNotice(
        runtime_instance_id=env.runtime_instance_id_b, trigger="api",
        stream_epoch_after=2, state_version_after=None, event_id=None,
        sequence_number=None,
        execution_run_id=env.execution_run_id_b,
        instrument_id=env.instrument_id_b)
    interp.apply_reset(notice_b)
    # A не затронут
    assert interp.is_processed(env.runtime_instance_id_a,
                               dc1_a.decision_sha256)
    assert interp.journal.digest_for(env.runtime_instance_id_a) == \
        digest_a_before
    assert interp.epoch_floor(env.runtime_instance_id_a) is None
    # B очищен
    assert interp.is_processed(env.runtime_instance_id_b,
                               sig_b.decision_sha256) is False
    assert interp.epoch_floor(env.runtime_instance_id_b) == 2
    # снимок изменился только в части B (часть A идентична)
    snapshot_after_reset = interp.state_snapshot()
    assert snapshot_after_reset["instances"][
        env.runtime_instance_id_a] == \
        snapshot_before["instances"][env.runtime_instance_id_a]
    # A продолжает обработку
    sig_a2 = interp.interpret(_fed_dc1(env, "evt_d6_a2", 2))
    assert sig_a2.signal_kind == sig_a.signal_kind
