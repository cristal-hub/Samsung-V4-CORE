# decision_engine/tests/test_h_events_cadence.py
# SAMSUNG V4 — STAGE H.6.1. Группа H (12): события и момент решения —
# каденция BAR_ONLY/BAR_AND_TICKS (Q-5), SESSION/RESET, дедуп P-19,
# привязка решения P-20 (H-01…H-12).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.

from __future__ import annotations

import dataclasses

import pytest

import decision_engine as de
from h6_test_fixtures import (
    DEMO_PARAMS,
    build_engine,
    make_bar_event,
    make_price_event,
    make_reset_event,
    make_session_event,
    make_definition_mapping,
    unit_input,
)

pytestmark = pytest.mark.infrastructure

DEMO_OUTPUTS = {"const_value": {"value": 5.0},
                "counter": {"count": 3, "linear_value": 7.0},
                "price_delta": {"delta": 0.5}}


def _engine(cadence=None):
    return build_engine(
        make_definition_mapping(strategy_id="h6_h_group"),
        DEMO_PARAMS,
        cadence_mode=cadence,
        scoring_threshold_param="score_threshold")


def test_H01_bar_closed_produces_decision():
    """H-01: BAR_CLOSED (каденция BAR_ONLY) → решение формируется;
    journal +1 (основной шаг исполнения [ФАКТ], P-18)."""
    engine = _engine()
    event = make_bar_event("h01_bar_0001", sequence_number=1)
    result = engine.decide(unit_input(engine, event, DEMO_OUTPUTS))
    assert result is not None
    assert result.decision == "ENTRY_CANDIDATE"
    decisions = [r for r in engine.journal.all_records()
                 if r["kind"] == "ENTRY_CANDIDATE"]
    assert len(decisions) == 1


def test_H02_market_data_bar_only_no_decision():
    """H-02: MARKET_DATA_UPDATE при BAR_ONLY → решения нет; journal:
    диагностическая запись с причиной CADENCE_NOT_SELECTED
    [ЗАФИКСИРОВАНО Q-5] (P-18)."""
    engine = _engine()
    event = make_price_event("h02_price_0001", sequence_number=1,
                             price=101.0)
    result = engine.decide(unit_input(engine, event, DEMO_OUTPUTS))
    assert result is None
    records = engine.journal.all_records()
    assert len(records) == 1
    assert records[0]["kind"] == "cadence_not_selected"
    assert records[0]["reason"] == "CADENCE_NOT_SELECTED"
    assert records[0]["result"] is None


def test_H03_market_data_bar_and_ticks_decides():
    """H-03: MARKET_DATA_UPDATE при BAR_AND_TICKS → решение формируется
    (опциональный режим [ЗАФИКСИРОВАНО Q-5], P-18)."""
    engine = _engine(cadence="BAR_AND_TICKS")
    event = make_price_event("h03_price_0001", sequence_number=1,
                             price=101.0)
    result = engine.decide(unit_input(engine, event, DEMO_OUTPUTS))
    assert result is not None
    assert result.event_type == "MARKET_DATA_UPDATE"


def test_H04_session_started_boundary():
    """H-04: SESSION_STARTED → NO_DECISION (SESSION_BOUNDARY)
    [ЗАФИКСИРОВАНО Q-5]: сессии не формируют торговых решений (P-18)."""
    engine = _engine()
    event = make_session_event("h04_session_0001", started=True,
                               sequence_number=1)
    result = engine.decide(unit_input(engine, event, DEMO_OUTPUTS))
    assert result.decision == "NO_DECISION"
    assert [r.code for r in result.reasons] == ["SESSION_BOUNDARY"]
    assert result.entry_part.status == "NOT_EVALUATED"


def test_H05_session_ended_boundary():
    """H-05: SESSION_ENDED → NO_DECISION (SESSION_BOUNDARY) — симметрично
    [ЗАФИКСИРОВАНО Q-5] (P-18)."""
    engine = _engine()
    event = make_session_event("h05_session_0001", started=False,
                               sequence_number=1)
    result = engine.decide(unit_input(engine, event, DEMO_OUTPUTS))
    assert result.decision == "NO_DECISION"
    assert [r.code for r in result.reasons] == ["SESSION_BOUNDARY"]


def test_H06_reset_no_decision_state_cleared():
    """H-06: RESET_REQUESTED → решения нет; DS очищен; journal:
    reset-запись; stream_epoch в journal = новый [ЗАФИКСИРОВАНО Q-5]
    (P-13.4, P-18)."""
    engine = _engine()
    # решение до сброса: CROSSES-состояние через DEFAULT нет; создаём
    # состояние дедупом и сбрасываем
    event = make_bar_event("h06_bar_0001", sequence_number=1)
    engine.decide(unit_input(engine, event, DEMO_OUTPUTS,
                             state_version_after=1))
    reset_event = make_reset_event("h06_reset_0001", sequence_number=2,
                                   stream_epoch=1)
    result = engine.decide(unit_input(engine, reset_event, {},
                                      kind="reset",
                                      state_version_after=2))
    assert result is None
    assert engine.state.instance_records("rti_h6_unit") == 0
    reset_records = [r for r in engine.journal.all_records()
                     if r["kind"] == "reset"]
    assert len(reset_records) == 1
    assert reset_records[0]["stream_epoch_after"] == 2
    assert reset_records[0]["stream_epoch"] == 1
    assert reset_records[0]["result"] is None


def test_H07_duplicate_event_direct_decision_state_error():
    """H-07: повторная доставка event_id тому же экземпляру (напрямую в
    decide) → DecisionStateError; решения нет; экземпляр приостановлен до
    пересброса (дедуп P-19)."""
    engine = _engine()
    event = make_bar_event("h07_bar_0001", sequence_number=1)
    first = engine.decide(unit_input(engine, event, DEMO_OUTPUTS,
                                     state_version_after=1))
    assert first.decision == "ENTRY_CANDIDATE"
    duplicate = unit_input(engine, event, DEMO_OUTPUTS,
                           state_version_after=1)
    with pytest.raises(de.DecisionStateError):
        engine.decide(duplicate)
    assert engine.state.is_suspended("rti_h6_unit")
    # Приостановленный экземпляр: даже новое событие отклоняется
    fresh_event = make_bar_event("h07_bar_0002", sequence_number=2)
    with pytest.raises(de.DecisionStateError):
        engine.decide(unit_input(engine, fresh_event, DEMO_OUTPUTS,
                                 state_version_after=2))
    # Внешний сброс владельцем снимает приостановку (P-24)
    engine.state.clear_suspension("rti_h6_unit")
    result = engine.decide(unit_input(engine, fresh_event, DEMO_OUTPUTS,
                                      state_version_after=2))
    assert result.decision == "ENTRY_CANDIDATE"


def test_H08_duplicate_via_h5_h3_rejected():
    """H-08: дубликат event_id через H.5 (H.3 отклонил) → исход
    H3_REJECTED; решения нет; journal: delivery-failure (тройная защита,
    уровень 1: P-19, P-22)."""
    engine = _engine()
    event = make_bar_event("h08_bar_0001", sequence_number=1)
    engine.decide(unit_input(engine, event, DEMO_OUTPUTS,
                             state_version_after=1))
    # H.3 отклоняет дубликат (DuplicateEvent) → H.5 даёт не-accepted
    # исход; H.6 не строит решение, журнал — delivery-failure (P-22)
    from h6_test_fixtures import rejected_outcome
    rejected = rejected_outcome("H3_REJECTED",
                                error="DuplicateEvent: h08_bar_0001")
    engine.journal.append_delivery_failure(event, rejected,
                                           runtime_instance_id="rti_h6_unit")
    records = engine.journal.all_records()
    assert records[-1]["kind"] == "delivery_failure"
    assert records[-1]["delivery_reason_code"] == "H3_REJECTED"
    assert records[-1]["result"] is None
    # Журнал решений содержит ровно одно решение (повторного нет)
    decision_records = [r for r in records
                        if r["kind"] == "ENTRY_CANDIDATE"]
    assert len(decision_records) == 1


def test_H09_decision_binding_to_outcome():
    """H-09: decision содержит event_id+sequence+stream_epoch+
    state_version_after — совпадают с DispatchOutcome (привязка решения
    P-20; state_version не пересчитывается [ФАКТ R-6])."""
    engine = _engine()
    event = make_bar_event("h09_bar_0001", sequence_number=42,
                           stream_epoch=3)
    decision_input = unit_input(engine, event, DEMO_OUTPUTS,
                                state_version_after=77)
    result = engine.decide(decision_input)
    assert result.event_id == "h09_bar_0001"
    assert result.sequence_number == 42
    assert result.stream_epoch == 3
    assert result.state_version_after == 77
    assert decision_input.outcome.state_version_after == 77
    assert result.runtime_instance_id == "rti_h6_unit"
    assert result.instrument_id == "sber"
    assert result.execution_run_id == "run_h6_a"
    assert result.event_type == "BAR_CLOSED"


def test_H10_cadence_fixed_for_run():
    """H-10: смена каденции внутри execution_run → невозможна: cfg
    фиксирован (frozen), режим в decision_config_sha256 [ЗАФИКСИРОВАНО
    Q-5] (P-18, G-10)."""
    engine = _engine()
    with pytest.raises(Exception):
        # frozen dataclass: мутация запрещена
        engine.config.cadence_mode = "BAR_AND_TICKS"
    hash_before = engine.decision_config_sha256
    assert engine.config.cadence_mode == "BAR_ONLY"
    assert hash_before == engine.decision_config_sha256
    # Режим входит в decision_config_sha256: другой режим → другой хеш
    engine_ticks = _engine(cadence="BAR_AND_TICKS")
    assert engine_ticks.decision_config_sha256 != hash_before


def test_H11_default_cadence_bar_only():
    """H-11: конфигурация без явного cadence_mode → режим BAR_ONLY по
    умолчанию [ЗАФИКСИРОВАНО Q-5] (P-18)."""
    engine = _engine(cadence=None)
    assert engine.config.cadence_mode == "BAR_ONLY"
    assert de.CADENCE_BAR_ONLY == "BAR_ONLY"
    event = make_price_event("h11_price_0001", sequence_number=1)
    assert engine.decide(unit_input(engine, event, DEMO_OUTPUTS)) is None


def test_H12_sessions_reset_no_decisions_in_bar_and_ticks():
    """H-12: SESSION_STARTED/SESSION_ENDED/RESET_REQUESTED при
    BAR_AND_TICKS → решения нет во всех трёх случаях [ЗАФИКСИРОВАНО
    Q-5]: сессии/RESET не формируют решений в ЛЮБОМ режиме (P-18)."""
    engine = _engine(cadence="BAR_AND_TICKS")
    session_start = make_session_event("h12_start_0001", started=True,
                                       sequence_number=1)
    result = engine.decide(unit_input(engine, session_start,
                                      DEMO_OUTPUTS))
    assert result.decision == "NO_DECISION"
    session_end = make_session_event("h12_end_0001", started=False,
                                     sequence_number=2)
    result = engine.decide(unit_input(engine, session_end, DEMO_OUTPUTS))
    assert result.decision == "NO_DECISION"
    reset_event = make_reset_event("h12_reset_0001", sequence_number=3)
    assert engine.decide(unit_input(engine, reset_event, {}, kind="reset",
                                    state_version_after=9)) is None
    decision_kinds = {r["kind"] for r in engine.journal.all_records()}
    assert "ENTRY_CANDIDATE" not in decision_kinds
    assert decision_kinds <= {"NO_DECISION", "reset"}
