# signal_interpretation/tests/test_c_idempotency.py
# SAMSUNG V4 — STAGE H.7.1. Группа C — Идемпотентность (ТЗ H.7.1 §8,
# §14 группа C).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяется: повтор одного decision_sha256 → InterpreterStateError,
# без второй записи и без дубликата в журнале; разные decision_sha256
# обрабатываются; одинаковый decision_sha256 у разных
# runtime_instance_id не конфликтует (изоляция реестра); состояние
# при отказе не изменяется (снимок до/после; ранее созданная запись не
# изменяется).

from __future__ import annotations

import pytest

import signal_interpretation as si

import h6_test_fixtures as h6f
import h7_test_fixtures as h7f
import h71_test_fixtures as h71f

pytestmark = pytest.mark.infrastructure


def test_C1_repeat_same_decision_sha256_rejected(h71_env):
    """C-1: повтор того же decision_sha256 → InterpreterStateError;
    второй SignalRecord не создаётся; повтор НЕ изменяет ранее
    созданную запись (тот же deep-frozen объект)."""
    env = h71_env
    fed = h7f.feed(env, h6f.make_bar_event("evt_c1_0001",
                                           sequence_number=1))
    first = env.interpreter.interpret(fed.items[0])
    with pytest.raises(si.InterpreterStateError):
        env.interpreter.interpret(fed.items[0])
    # ранее созданная запись не изменяется
    again = env.interpreter.signal_for(env.runtime_instance_id,
                                       fed.items[0].decision_sha256)
    assert again is first
    assert again.signal_sha256 == first.signal_sha256
    assert again.as_dict() == first.as_dict()


def test_C2_different_decisions_processed(h71_env):
    """C-2: разные decision_sha256 → каждый порождает свой
    SignalRecord (реестр не блокирует независимые решения)."""
    env = h71_env
    fed1 = h7f.feed(env, h6f.make_bar_event("evt_c2_a",
                                            sequence_number=1))
    sig1 = env.interpreter.interpret(fed1.items[0])
    fed2 = h7f.feed(env, h6f.make_bar_event("evt_c2_b",
                                            sequence_number=2))
    sig2 = env.interpreter.interpret(fed2.items[0])
    assert sig1.decision_sha256 != sig2.decision_sha256
    assert sig1.signal_sha256 != sig2.signal_sha256
    kinds = [r["payload"]["signal_kind"]
             for r in env.interpreter.journal.all_records()
             if r["kind"] == "signal"]
    assert len(kinds) == 2


def test_C3_same_decision_sha256_other_instance_no_conflict(h71_env):
    """C-3: одинаковый decision_sha256 у разных runtime_instance_id НЕ
    конфликтует — реестры изолированы по экземплярам (ТЗ §8);
    решение, обработанное экземпляром A, обрабатывается экземпляром B
    (структурно валидный DC-1: конверт согласован с result)."""
    env = h71_env
    fed_a = h7f.feed(env, h6f.make_bar_event("evt_c3_a",
                                             sequence_number=1))
    dc1_a = fed_a.items[0]
    sig_a = env.interpreter.interpret(dc1_a)
    assert env.interpreter.is_processed(env.runtime_instance_id,
                                        dc1_a.decision_sha256)
    # тот же decision_sha256 под ДРУГИМ runtime_instance_id
    other_rid = "rti_h71_other"
    fields = dict(dc1_a.as_dict())
    fields["runtime_instance_id"] = other_rid
    fields["result"] = dict(dc1_a.result)
    fields["result"]["runtime_instance_id"] = other_rid
    fields["source"] = "INLINE"
    import decision_stream as ds
    dc1_b = ds.DecisionEvent(**fields)
    assert dc1_b.decision_sha256 == dc1_a.decision_sha256
    sig_b = env.interpreter.interpret(dc1_b)
    assert sig_b.decision_sha256 == sig_a.decision_sha256
    # signal_sha256 различается: runtime_instance_id входит в payload
    assert sig_b.signal_sha256 != sig_a.signal_sha256
    assert env.interpreter.is_processed(other_rid,
                                        dc1_a.decision_sha256)
    # повтор в B — StateError; повтор в A — StateError (изоляция)
    with pytest.raises(si.InterpreterStateError):
        env.interpreter.interpret(dc1_b)
    with pytest.raises(si.InterpreterStateError):
        env.interpreter.interpret(dc1_a)


def test_C4_no_journal_duplicates_on_repeat(h71_env):
    """C-4: повторная обработка НЕ создаёт дубликатов записей в
    журнале (count/digest неизменны после отказа)."""
    env = h71_env
    fed = h7f.feed(env, h6f.make_bar_event("evt_c4_0001",
                                           sequence_number=1))
    env.interpreter.interpret(fed.items[0])
    count_before = env.interpreter.journal.count()
    digest_before = env.interpreter.journal.digest()
    digest_rid_before = env.interpreter.journal.digest_for(
        env.runtime_instance_id)
    with pytest.raises(si.InterpreterStateError):
        env.interpreter.interpret(fed.items[0])
    assert env.interpreter.journal.count() == count_before
    assert env.interpreter.journal.digest() == digest_before
    assert env.interpreter.journal.digest_for(
        env.runtime_instance_id) == digest_rid_before


def test_C5_no_state_change_on_rejection(h71_env):
    """C-5: отказ повторной обработки не изменяет состояние:
    снимок состояния до/после идентичен (реестр, floor, журнал)."""
    env = h71_env
    fed1 = h7f.feed(env, h6f.make_bar_event("evt_c5_a",
                                            sequence_number=1))
    env.interpreter.interpret(fed1.items[0])
    snapshot_before = env.interpreter.state_snapshot()
    with pytest.raises(si.InterpreterStateError):
        env.interpreter.interpret(fed1.items[0])
    assert env.interpreter.state_snapshot() == snapshot_before
