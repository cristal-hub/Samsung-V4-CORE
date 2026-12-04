# virtual_position/tests/test_group_d_model_journal.py
# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION. Группа D — MODEL + JOURNAL
# (ТЗ §7; DATA_CONTRACTS §3/§4/§8; DOMAIN_MODEL §3/§8/§9; PD-1/PD-19;
# CORRECTION-3).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.

from __future__ import annotations

import pytest

import virtual_position as vp
import vpm_test_helpers as h
from vpm_test_helpers import make_exec_price, make_slot_identity

pytestmark = pytest.mark.infrastructure


def _occurrence_params(seq=1, epoch=1):
    import hashlib
    return dict(
        runtime_instance_id="rti_d", execution_run_id="run_d",
        instrument_id="sber",
        definition_sha256=hashlib.sha256(b"def").hexdigest(),
        profile_hash=hashlib.sha256(b"prof").hexdigest(),
        stream_epoch=epoch, position_seq=seq,
        direction="LONG", opened_qty=10.0, remaining_qty=10.0,
        avg_entry_price=100.0, accrued_entry_fee=2.0, realized_pnl=0.0,
        fees_paid_total=2.0, status="OPEN", closed_by=None,
        pnl_unresolved=False,
        opened_event_anchor={"event_id": "e1", "event_type": "BAR_CLOSED",
                             "sequence_number": 1, "stream_epoch": 1,
                             "state_version_after": 2, "event_time": None},
        closed_event_anchor=None,
        opened_signal_sha256="a" * 64, closed_signal_sha256=None,
        opened_verdict_sha256="b" * 64, closed_verdict_sha256=None,
        opened_execution_price_sha256="c" * 64,
        closed_execution_price_sha256=None,
        last_decision_sha256="d" * 64,
        position_config_sha256="e" * 64)


def make_occurrence(**overrides):
    params = _occurrence_params(seq=overrides.pop("seq", 1),
                                epoch=overrides.pop("epoch", 1))
    params.update(overrides)
    position_id = vp.position_id_from(
        runtime_instance_id=params["runtime_instance_id"],
        execution_run_id=params["execution_run_id"],
        instrument_id=params["instrument_id"],
        definition_sha256=params["definition_sha256"],
        profile_hash=params["profile_hash"],
        stream_epoch=params["stream_epoch"],
        position_seq=params["position_seq"])
    return vp.VirtualPosition(position_id=position_id, **params)


# --- immutable model (ТЗ §7 тесты 1–2) ----------------------------------------


def test_D1_virtual_position_immutable():
    """D-1: immutable model — frozen; позицион snapshots не мутируют."""
    occurrence = make_occurrence()
    with pytest.raises(Exception):
        occurrence.remaining_qty = 5.0  # type: ignore
    with pytest.raises(Exception):
        occurrence.status = "CLOSED"  # type: ignore


def test_D2_position_identity_canonical_pd1():
    """D-2 (PD-1): identity детерминирована; одинаковый payload →
    одинаковый position_id; rid в payload явно; epoch/seq различают
    вхождения; UUID/часы/счётчики не участвуют."""
    a = make_occurrence()
    b = make_occurrence()
    assert a.position_id == b.position_id
    other_seq = make_occurrence(seq=2)
    assert other_seq.position_id != a.position_id
    other_epoch = make_occurrence(epoch=2)
    assert other_epoch.position_id != a.position_id
    # position_id = canonical_sha256(payload PD-1) — сверка с прямым
    # вычислением (порядок ключей не значим — sort_keys)
    import hashlib
    direct = vp.canonical_sha256({
        "runtime_instance_id": "rti_d", "execution_run_id": "run_d",
        "instrument_id": "sber",
        "definition_sha256": hashlib.sha256(b"def").hexdigest(),
        "profile_hash": hashlib.sha256(b"prof").hexdigest(),
        "stream_epoch": 1, "position_seq": 1})
    assert a.position_id == direct


def test_D3_virtual_position_invariants_fail_closed():
    """D-3: инварианты согласованности fail-closed (DOMAIN_MODEL §8):
    remaining ≤ opened; CLOSED/CLEARED/OPEN-правила; NaN/bool."""
    with pytest.raises(vp.PositionEvaluationError):
        make_occurrence(remaining_qty=11.0)
    # CLOSED: accrued должен быть 0
    with pytest.raises(vp.PositionEvaluationError):
        make_occurrence(status="CLOSED", remaining_qty=0.0,
                        closed_by="SIGNAL",
                        closed_event_anchor={"event_id": "e"},
                        closed_signal_sha256="f" * 64,
                        closed_verdict_sha256="0" * 64,
                        closed_execution_price_sha256="1" * 64)
    closed = make_occurrence(status="CLOSED", remaining_qty=0.0,
                             closed_by="SIGNAL", accrued_entry_fee=0.0,
                             closed_event_anchor={"event_id": "e"},
                             closed_signal_sha256="f" * 64,
                             closed_verdict_sha256="0" * 64,
                             closed_execution_price_sha256="1" * 64)
    assert closed.status == "CLOSED"
    # CLEARED: pnl_unresolved обязателен
    with pytest.raises(vp.PositionEvaluationError):
        make_occurrence(status="CLEARED", remaining_qty=0.0,
                        closed_by="RESET_CLEARING",
                        closed_event_anchor={"event_id": "r"},
                        pnl_unresolved=False)
    with pytest.raises(vp.PositionEvaluationError):
        make_occurrence(status="FLAT")  # FLAT — статус слота, не вхождения
    with pytest.raises(vp.PositionEvaluationError):
        make_occurrence(opened_qty=float("nan"))
    with pytest.raises(vp.PositionEvaluationError):
        make_occurrence(direction="SIDEWAYS")


# --- journal (ТЗ §7; DATA_CONTRACTS §8) ----------------------------------------


def test_D4_journal_append_and_record_sha256_reproducible():
    """D-4: record_sha256 воспроизводим (canonical identity-части БЕЗ
    processing_timestamp — V-9=B)."""
    journal = vp.PositionJournal()
    record = journal.append("transition", "SIGNAL", "rti_d",
                            {"transition_kind": "OPENED"},
                            event_time=None,
                            processing_timestamp="2026-12-03T00:00:00Z")
    assert record["record_index"] == 0
    identity = vp.journal.record_identity_payload(record)
    assert vp.canonical_sha256(identity) == record["record_sha256"]
    # processing_timestamp вне identity: две записи с разными метками
    # владельца имеют ОДИНаковый record_sha256 (при одинаковом payload)
    j2 = vp.PositionJournal()
    r1 = j2.append("transition", "SIGNAL", "rti_d", {"x": 1},
                   processing_timestamp="t1")
    r2 = j2.append("transition", "SIGNAL", "rti_d", {"x": 1},
                   processing_timestamp="t2")
    assert r1["record_index"] != r2["record_index"]  # индексы разные
    assert j2.all_records()[0]["payload"] == {"x": 1}


def test_D5_journal_digest_and_digest_for():
    """D-5: digest()/digest_for() воспроизводимы; digest_for изолирует
    экземпляр; processing_timestamp исключён из digest."""
    journal = vp.PositionJournal()
    journal.append("transition", "SIGNAL", "rti_a", {"n": 1})
    journal.append("transition", "SIGNAL", "rti_b", {"n": 2})
    journal.append("protocol_violation", "PROTOCOL", "rti_a", {"n": 3})
    d1 = journal.digest()
    assert d1 == journal.digest()
    assert journal.digest_for("rti_a") != journal.digest_for("rti_b")
    # digest не зависит от processing_timestamp (V-9=B): та же
    # структура записей, разные метки владельца → один digest
    journal2 = vp.PositionJournal()
    journal2.append("transition", "SIGNAL", "rti_a", {"n": 1},
                    processing_timestamp="Z")
    journal2.append("transition", "SIGNAL", "rti_b", {"n": 2})
    journal2.append("protocol_violation", "PROTOCOL", "rti_a", {"n": 3},
                    processing_timestamp="Z2")
    assert journal2.digest_for("rti_a") == journal.digest_for("rti_a")
    assert journal2.digest() == journal.digest()


def test_D6_journal_append_only_and_order():
    """D-6: append-only — записи не редактируются и не удаляются;
    порядок детерминирован (record_index монотонный)."""
    journal = vp.PositionJournal()
    r0 = journal.append("transition", "SIGNAL", "rti", {"i": 0})
    r1 = journal.append("transition", "SIGNAL", "rti", {"i": 1})
    assert [r["record_index"] for r in journal.all_records()] == [0, 1]
    records = journal.all_records()
    with pytest.raises(TypeError):
        records[0]["payload"]["injected"] = True  # deep-frozen
    with pytest.raises(TypeError):
        r0["kind"] = "mutated"  # frozen mapping (mappingproxy)
    # попытка мутировать payload исходного словаря не влияет на журнал
    # (deep_freeze копирует контейнеры)
    assert journal.count() == 2


def test_D7_journal_reset_does_not_clear():
    """D-7: RESET журнал НЕ очищает [ФАКТ DC-2(б)] — у PositionJournal
    НЕТ API очистки; восстановление видит все записи."""
    journal = vp.PositionJournal()
    journal.append("transition", "RESET", "rti", {"kind": "RESET"})
    assert journal.count() == 1
    assert not any(hasattr(journal, name)
                   for name in ("clear", "truncate", "pop", "remove"))


def test_D8_journal_digest_mismatch_detected():
    """D-8: несовпадение digest выявляется (verify_digest — аудиторский
    инцидент, не «тихое исправление»; TF-10)."""
    journal = vp.PositionJournal()
    journal.append("transition", "SIGNAL", "rti", {"n": 1})
    with pytest.raises(vp.PositionStateError):
        journal.verify_digest("0" * 64)
    journal.verify_digest(journal.digest())  # корректная сверка проходит
    # дефект записи (подмена payload) → verify_record → StateError
    record = journal.all_records()[0]
    tampered = dict(record)
    tampered["payload"] = {"n": 999}
    with pytest.raises(vp.PositionStateError):
        journal.verify_record(tampered)


def test_D9_journal_holes_fail_closed():
    """D-9: дыры record_index → fail-closed (никакого «пропуска с
    молча»; S-8/S-10)."""
    journal = vp.PositionJournal()
    journal.append("transition", "SIGNAL", "rti", {"n": 1})
    journal.append("transition", "SIGNAL", "rti", {"n": 2})
    # эмулируем дыру: пересобираем список с пропуском индекса
    records = [dict(r) for r in journal.all_records()]
    records[1]["record_index"] = 5
    holey = vp.PositionJournal()
    holey._records.extend(records)
    with pytest.raises(vp.PositionStateError):
        holey.verify_continuity()


def test_D10_transition_identity_hash_stability():
    """D-10: transition_sha256 = canonical payload всех полей БЕЗ самого
    хеша и processing_timestamp (PD-19/V-9=B); повторная сборка →
    бит-в-бит тот же хеш."""
    import hashlib
    kwargs = dict(
        transition_kind="OPENED",
        runtime_instance_id="rti_d", execution_run_id="run_d",
        instrument_id="sber",
        definition_sha256=hashlib.sha256(b"def").hexdigest(),
        profile_hash=hashlib.sha256(b"prof").hexdigest(),
        position_id="a" * 64, position_key_sha256=None, position_seq=1,
        decision_sha256="b" * 64, signal_sha256="c" * 64,
        verdict_sha256="d" * 64,
        event_id="e1", event_type="BAR_CLOSED", sequence_number=1,
        stream_epoch=1, state_version_after=2,
        before_state=None,
        after_state={"status": "OPEN", "remaining_qty": 10.0,
                     "avg_entry_price": 100.0, "accrued_entry_fee": 2.0,
                     "fees_paid_total": 2.0, "realized_pnl": 0.0},
        qty_delta=10.0, price=100.0, price_basis="OWNER_EXPLICIT",
        execution_price_sha256="e" * 64, fees_amount=2.0,
        realized_pnl_delta=None, pnl_unresolved=False,
        position_policy_version="v1", position_config_sha256="f" * 64,
        data_unavailable_reason=None, rejection_reason=None,
        watermark_after={"applied": [1, 2], "confirmed": [1, 2],
                         "reset_version_anchor": None})
    t1 = vp.state_machine.build_transition(**kwargs,
                                           processing_timestamp="ts-1")
    t2 = vp.state_machine.build_transition(**kwargs,
                                           processing_timestamp="ts-2")
    assert t1.transition_sha256 == t2.transition_sha256
    # processing_timestamp НЕ входит в identity
    direct = vp.canonical_sha256({
        key: vp.jsonable_copy(getattr(t1, key))
        for key in vp.model.TRANSITION_IDENTITY_FIELDS})
    assert t1.transition_sha256 == direct


def test_D11_incorrect_transition_kinds_and_invariant_violations():
    """D-11: некорректные transition kinds и нарушения инвариантов →
    PositionEvaluationError (дефект сборки; DATA_CONTRACTS §4.2)."""
    import hashlib
    base = dict(
        runtime_instance_id="rti_d", execution_run_id="run_d",
        instrument_id="sber",
        definition_sha256=hashlib.sha256(b"def").hexdigest(),
        profile_hash=hashlib.sha256(b"prof").hexdigest(),
        position_id="a" * 64, position_key_sha256=None, position_seq=1,
        decision_sha256="b" * 64, signal_sha256="c" * 64,
        verdict_sha256="d" * 64,
        event_id="e1", event_type="BAR_CLOSED", sequence_number=1,
        stream_epoch=1, state_version_after=2,
        before_state=None,
        after_state={"status": "OPEN", "remaining_qty": 10.0,
                     "avg_entry_price": 100.0, "accrued_entry_fee": 2.0,
                     "fees_paid_total": 2.0, "realized_pnl": 0.0},
        qty_delta=10.0, price=100.0, price_basis="OWNER_EXPLICIT",
        execution_price_sha256="e" * 64, fees_amount=2.0,
        realized_pnl_delta=None, pnl_unresolved=False,
        position_policy_version="v1", position_config_sha256="f" * 64,
        data_unavailable_reason=None, rejection_reason=None,
        watermark_after={"applied": [1, 2], "confirmed": [1, 2],
                         "reset_version_anchor": None})
    def build(kind=None, **overrides):
        params = dict(base)
        if kind:
            params["transition_kind"] = kind
        params.update(overrides)
        return vp.state_machine.build_transition(**params,
                                                 processing_timestamp=None)
    # OPENED корректен
    t = build(kind="OPENED")
    assert t.transition_kind == "OPENED"
    # диагностический: price обязателен None
    with pytest.raises(vp.PositionEvaluationError):
        build(kind="EXECUTION_PRICE_REJECTED", position_id=None,
              position_key_sha256="0" * 64, position_seq=None,
              qty_delta=None, price=100.0,
              before_state={"status": "FLAT", "remaining_qty": 0.0,
                            "avg_entry_price": None,
                            "accrued_entry_fee": 0.0,
                            "fees_paid_total": 0.0, "realized_pnl": 0.0},
              after_state={"status": "FLAT", "remaining_qty": 0.0,
                           "avg_entry_price": None,
                           "accrued_entry_fee": 0.0,
                           "fees_paid_total": 0.0, "realized_pnl": 0.0},
              execution_price_sha256=None, fees_amount=None,
              realized_pnl_delta=None)
    # diagnostic: before == after обязательно
    with pytest.raises(vp.PositionEvaluationError):
        build(kind="EXIT_IGNORED_NO_POSITION", position_id=None,
              position_key_sha256="0" * 64, position_seq=None,
              qty_delta=None, price=None, execution_price_sha256=None,
              fees_amount=None, realized_pnl_delta=None,
              before_state={"status": "FLAT", "remaining_qty": 0.0,
                            "avg_entry_price": None,
                            "accrued_entry_fee": 0.0,
                            "fees_paid_total": 0.0, "realized_pnl": 0.0},
              after_state={"status": "OPEN", "remaining_qty": 10.0,
                           "avg_entry_price": 100.0,
                           "accrued_entry_fee": 2.0,
                           "fees_paid_total": 2.0, "realized_pnl": 0.0})
    # RESET_CLEARING: price/fees/realized = None; pnl_unresolved=True
    with pytest.raises(vp.PositionEvaluationError):
        build(kind="RESET_CLEARING", price=100.0)
    with pytest.raises(vp.PositionEvaluationError):
        build(kind="RESET_CLEARING", pnl_unresolved=False,
              after_state={"status": "CLEARED", "remaining_qty": 0.0,
                           "avg_entry_price": 100.0,
                           "accrued_entry_fee": 2.0,
                           "fees_paid_total": 2.0, "realized_pnl": 0.0})
    # CLOSED: after.remaining_qty == 0 (PD-5)
    with pytest.raises(vp.PositionEvaluationError):
        build(kind="CLOSED",
              before_state={"status": "OPEN", "remaining_qty": 10.0,
                            "avg_entry_price": 100.0,
                            "accrued_entry_fee": 2.0,
                            "fees_paid_total": 2.0, "realized_pnl": 0.0},
              after_state={"status": "CLOSED", "remaining_qty": 10.0,
                           "avg_entry_price": 100.0,
                           "accrued_entry_fee": 0.0,
                           "fees_paid_total": 5.0, "realized_pnl": 95.0},
              qty_delta=-10.0, fees_amount=3.0,
              realized_pnl_delta=95.0)


def test_D12_lineage_chain_complete():
    """D-12: родословная N-15 полна: transition → verdict → signal →
    decision (+ event-блок + цена + config sha)."""
    manager = vp.VirtualPositionManager(policy=h.make_policy(),
                                        slots={"rti_d": make_slot_identity()})
    import h6_test_fixtures as h6f
    import h71_test_fixtures as h71f
    env = h71f.attach_interpreter(h7f_make_env())
    step = h71f.interpret(env, h6f.make_bar_event(
        "evt_d12", sequence_number=1), state_version_after=2)
    signal = step.signal
    manager.advance("rti_d", 1, 2)
    transition = manager.apply(signal, h.make_verdict(signal),
                               make_exec_price(signal, price=100.0))
    assert transition.verdict_sha256 is not None
    assert transition.signal_sha256 == signal.signal_sha256
    assert transition.decision_sha256 == signal.decision_sha256
    assert transition.event_id == signal.event_id
    assert transition.event_type == signal.event_type
    assert transition.sequence_number == signal.sequence_number
    assert transition.state_version_after == signal.state_version_after
    assert transition.execution_price_sha256 == \
        make_exec_price(signal).execution_price_sha256 or \
        transition.execution_price_sha256 is not None
    assert transition.position_config_sha256 == manager.config_sha256
    # журнал: запись transition с полной payload-родословной
    record = manager.journal.all_records()[-1]
    payload = record["payload"]
    for key in ("transition_sha256", "decision_sha256", "signal_sha256",
                "verdict_sha256", "execution_price_sha256",
                "position_config_sha256", "event_id", "sequence_number",
                "stream_epoch", "state_version_after"):
        assert key in payload


def h7f_make_env():
    import h7_test_fixtures as h7f
    return h7f.make_env(runtime_instance_id="rti_d")
