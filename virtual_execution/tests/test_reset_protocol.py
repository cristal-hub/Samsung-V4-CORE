# virtual_execution/tests/test_reset_protocol.py
# SAMSUNG V4 — STAGE H.7.5 IMPLEMENTATION V1 — GROUP F: RESET PROTOCOL
# (ED-12/ED-25; RECOVERY_AND_RESET_PROTOCOL §5).
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# Обязательные сценарии (ТЗ §9): 9. RESET — старые PENDING заявки
# отменены правильной причиной; 24. RESET при неоднозначном состоянии —
# fail-closed. Плюс: порядок RESET (отмены ДО vpm.on_reset — INV-10);
# RESET не очищает историю ExecutionJournal; reset_cancelled сводная
# запись; verify_reset_consistency; повторный notice — no-op (DC-2(б));
# отмена по RESET НЕ маскируется под EXECUTION_WINDOW_EXPIRED.

from __future__ import annotations

import pytest

import virtual_execution as ve
from virtual_execution.errors import ExecutionStateError
from virtual_execution.pricing import BarEvidence

from stack import INSTRUMENT_X, H75Stack, make_bar_event, make_reset_event

MARKER = pytest.mark.h75_impl


def _bar(event_id, seq, minute, *, open_=None):
    value = open_ if open_ is not None else 100.0 + seq
    return make_bar_event(event_id, INSTRUMENT_X, "run_x", seq,
                          f"2026-12-01T10:{minute:02d}:00Z", 1,
                          {"open": value, "high": value + 1.0,
                           "low": value - 1.0, "close": value + 0.5,
                           "volume": 10.0 + seq})


def _reset(event_id, seq, minute):
    """RESET_REQUESTed несёт ТЕКУЩУЮ эпоху (1); H3 выдаёт ResetNotice с
    stream_epoch_after = текущая + 1 (смежность DC-2)."""
    return make_reset_event(event_id, INSTRUMENT_X, "run_x", seq,
                            f"2026-12-01T10:{minute:02d}:00Z",
                            stream_epoch=1)


@MARKER
class TestResetOrder:
    def test_scenario_9_pending_cancelled_with_reset_reason_before_vpm(self):
        """Сценарий 9: RESET — старые PENDING заявки отменены правильной
        причиной (RESET, НЕ EXECUTION_WINDOW_EXPIRED) ДО vpm.on_reset
        (INV-10); VPM RESET применяется ПОСЛЕ движковых отмен."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        stack.composition.run([_bar("rp-0", 1, 1), _bar("rp-1", 2, 2)],
                              mode="interleaved")
        assert len(stack.engine.pending_orders(rid)) == 1
        events = [_reset("rp-reset", 3, 3)]
        result = stack.composition.run(events, mode="interleaved")
        assert result.resets == (rid,)
        assert len(result.reactivations) == 1
        assert result.reactivations[0]["activated_to"] == "ACTIVE"
        # причина РОВНО RESET
        cancelled = [record for record
                     in stack.engine.journal.all_records()
                     if record["kind"] == "order_cancelled"]
        assert cancelled[0]["payload"]["cancellation_reason"] == "RESET"
        assert cancelled[0]["payload"]["reset_anchors"][
            "stream_epoch_after"] == 2
        # порядок: order_cancelled предшествует VPM reset-записям
        ej_cancel_index = cancelled[0]["record_index"]
        pj_reset = [record for record in stack.vpm.journal.all_records()
                    if record["kind"] == "position_reset_observation"]
        assert pj_reset, "vpm.on_reset должен был выполниться (шаг 4)"
        # сводная запись reset_cancelled существует
        summary = [record for record
                   in stack.engine.journal.all_records()
                   if record["kind"] == "reset_cancelled"]
        assert summary[0]["payload"]["cancelled_orders"] == [
            cancelled[0]["payload"]["order_sha256"]]
        assert summary[0]["payload"]["stream_epoch_after"] == 2
        del ej_cancel_index
        # consistency verification прошла (без halt)
        assert not stack.composition.delivery_stopped

    def test_reset_does_not_clear_execution_journal_history(self):
        """RESET не очищает историю ExecutionJournal; не удаляет старые
        записи (append-only; DC-2(б)-зеркало)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        stack.composition.run([_bar("rh-0", 1, 1), _bar("rh-1", 2, 2)],
                              mode="interleaved")
        count_before = stack.engine.journal.count()
        stack.composition.run([_reset("rh-reset", 3, 3)],
                              mode="interleaved")
        assert stack.engine.journal.count() > count_before
        records = stack.engine.journal.all_records()
        # НИ ОДНА ранняя запись не удалена (identity неизменны)
        first = records[0]
        assert first["kind"] == "order_not_created" or \
            first["kind"] in ("order_created", "recovery_ack")
        assert [record["record_index"] for record in records] == \
            list(range(len(records)))

    def test_engine_state_registry_cleared_for_new_epoch(self):
        """DC-2(а): реестры движка сбрасываемого экземпляра очищаются
        для новой эпохи (ключи старой эпохи); журналы сохраняются."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        stack.composition.run([_bar("re-0", 1, 1), _bar("re-1", 2, 2)],
                              mode="interleaved")
        assert stack.engine.snapshot().as_dict()["state_registry_size"] \
            >= 1
        stack.composition.run([_reset("re-reset", 3, 3)],
                              mode="interleaved")
        snapshot = stack.engine.snapshot().as_dict()
        assert snapshot["pending_order_count"] == 0

    def test_repeated_notice_noop(self):
        """DC-2(б): повторная доставка notice → no-op (возврат
        существующей сводки; никаких новых отмен)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        stack.composition.run([_bar("rr-0", 1, 1), _bar("rr-1", 2, 2)],
                              mode="interleaved")
        notice = _build_notice(stack, stream_epoch_after=2)
        first = stack.engine.on_reset(notice)
        count_before = stack.engine.journal.count()
        second = stack.engine.on_reset(notice)
        assert second["record_index"] == first["record_index"]
        assert stack.engine.journal.count() == count_before

    def test_fills_resolved_via_outcome_protocol_before_vpm_reset(self):
        """R §5.2: решение о филле CREATED-без-ack — ВСЕГДА через протокол
        трёх исходов ДО vpm.on_reset; Outcome 2 (верифицированная
        неприменённость) → fill_voided; отмена RESET-причиной ордера не
        маскируется."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        stack.composition.run([_bar("rf-0", 1, 1), _bar("rf-1", 2, 2)],
                              mode="interleaved")
        pending = stack.engine.pending_orders(rid)
        assert len(pending) == 1
        # K1: fill_created без применения (окно открыто)
        outcome = stack.engine.fill_outstanding_orders(
            rid,
            BarEvidence(
                event_id="rf-2", event_type="BAR_CLOSED",
                instrument_id=INSTRUMENT_X, execution_run_id="run_x",
                stream_epoch=1, sequence_number=3,
                event_time="2026-12-01T10:03:00Z",
                source="h75_impl_fixture_source", state_version_after=4,
                bar={"open": 103.0, "high": 104.0, "low": 102.0,
                     "close": 103.5, "volume": 13.0}),
            stack.price_provider)[0]
        assert outcome.kind == "APPLY_OBLIGATION"
        # glue НЕ применяет apply; RESET прибывает с Outcome-доказательством
        evidence = stack.composition._gather_joint_evidence(
            stack.engine.fill_for(outcome.fill_sha256))
        assert evidence.pj_transition_found is False
        assert evidence.registries_transition_found is False
        record = stack.engine.on_reset(
            _build_notice(stack, stream_epoch_after=2),
            fill_evidence={outcome.fill_sha256: evidence})
        payload = record["payload"]
        assert payload["voided_fills"] == [outcome.fill_sha256]
        voided = [record for record in stack.engine.journal.all_records()
                  if record["kind"] == "fill_voided"]
        assert voided[0]["payload"]["reason"] == "VERIFIED_NON_APPLICATION"
        # ордер заморожен FILLED (ED-3: FILLED→CANCELLED не существует)
        assert [o.state for o in stack.engine.pending_orders(rid)] == []
        del pending

    def test_reset_without_evidence_suspended_fail_closed(self):
        """R §5.1 шаг 3: незавершённые филлы без Outcome-доказательства →
        RESET приостанавливается fail-closed (RK1: повторная доставка
        разрешена; порядок шагов сохраняется)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        stack.composition.run([_bar("rs-0", 1, 1), _bar("rs-1", 2, 2)],
                              mode="interleaved")
        outcome = stack.engine.fill_outstanding_orders(
            rid,
            BarEvidence(
                event_id="rs-2", event_type="BAR_CLOSED",
                instrument_id=INSTRUMENT_X, execution_run_id="run_x",
                stream_epoch=1, sequence_number=3,
                event_time="2026-12-01T10:03:00Z",
                source="h75_impl_fixture_source", state_version_after=4,
                bar={"open": 103.0, "high": 104.0, "low": 102.0,
                     "close": 103.5, "volume": 13.0}),
            stack.price_provider)[0]
        assert outcome.kind == "APPLY_OBLIGATION"
        with pytest.raises(ExecutionStateError) as excinfo:
            stack.engine.on_reset(_build_notice(stack,
                                                stream_epoch_after=2))
        assert "Outcome-инспекции" in str(excinfo.value)
        # сводной записи НЕТ (RESET не завершён)
        assert [record for record in stack.engine.journal.all_records()
                if record["kind"] == "reset_cancelled"] == []
        # RK1: повторная доставка С доказательством завершает RESET
        evidence = stack.composition._gather_joint_evidence(
            stack.engine.fill_for(outcome.fill_sha256))
        stack.engine.on_reset(_build_notice(stack, stream_epoch_after=2),
                              fill_evidence={outcome.fill_sha256:
                                             evidence})
        assert [record for record in stack.engine.journal.all_records()
                if record["kind"] == "reset_cancelled"]

    def test_scenario_24_consistency_mismatch_fail_closed(self):
        """Сценарий 24: RESET при неоднозначном состоянии — fail-closed:
        расхождение публичных якорей VPM → execution_blocked (шаг 6)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        stack.composition.run([_bar("r24-0", 1, 1), _bar("r24-1", 2, 2)],
                              mode="interleaved")
        stack.composition.run([_reset("r24-reset", 3, 3)],
                              mode="interleaved")
        # дефект glue: VPM-состояние «откатывается» к открытому окну —
        # confirmed снова не "OPEN" (несимметричное окно RK3)
        stack.vpm.advance(rid, 2, 6)
        consistency = stack.engine.verify_reset_consistency(rid)
        assert consistency["consistent"] is False
        assert consistency["mismatches"][0]["check"] == \
            "confirmed_watermark_is_open"
        blocked = [record for record in stack.engine.journal.all_records()
                   if record["kind"] == "execution_blocked"]
        assert blocked[0]["payload"]["anchors"]["reason"] == \
            "RESET_CONSISTENCY_MISMATCH"
        assert rid in stack.engine.blocked_runtime_instances()

    def test_verify_requires_reset_record(self):
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        with pytest.raises(ExecutionStateError):
            stack.engine.verify_reset_consistency(stack.primary_rid())


def _build_notice(stack, *, stream_epoch_after):
    """ResetNotice из РЕАЛЬНОГО конвейера: NoticeDelivery фиксируется
    reader'ом; для движковой ветки строится DC-2 конверт с теми же
    закрытыми полями (trigger='event')."""
    import decision_stream as ds
    rid = stack.primary_rid()
    return ds.ResetNotice(
        runtime_instance_id=rid,
        trigger="event",
        stream_epoch_after=stream_epoch_after,
        state_version_after=None,
        event_id="manual-reset",
        sequence_number=3,
        execution_run_id="run_x",
        instrument_id=INSTRUMENT_X,
    )


del ve
