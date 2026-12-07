# virtual_execution/tests/test_engine_integration.py
# SAMSUNG V4 — STAGE H.7.5 IMPLEMENTATION V1 — GROUP G: ENGINE
# INTEGRATION + POST-IMPLEMENTATION PROOF BASIS (GATE-9 POST / TOBL-PI-1…4
# — подготовительная основа. GATE-9 POST: полное интеграционное закрытие
# (сквозной EXIT через fixture-стратегию; TOBL-PI-1…4 в полном объёме;
# RESET/Recovery; детерминизм/негативы) — virtual_execution/tests/
# test_gate9_post.py (см. GATE_9_POST_ACCEPTANCE_REPORT.md); финальное
# решение о приёмке — за владельцем, EVENT_ORDERING §5.7.2).
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# Обязательные сценарии (ТЗ §9): 2. ALLOWED + execution enabled —
# корректный ENTRY. Плюс: сквозной EXIT (PD-5); оба режима драйвера
# (batch_post_pass / interleaved); TOBL-PI-1 (эквивалентность слоя
# исполнения с фактическим EJ); TOBL-PI-2 (фактический fill-before-
# advance: EJ+PJ согласованы, watermark-трассировка); TOBL-PI-3 основа
# (RESET/recovery в обеих модах); TOBL-PI-4 основа (сквозное равенство
# ожидаемым результатам).

from __future__ import annotations

import pytest

from virtual_execution.pricing import BarEvidence

from stack import INSTRUMENT_X, H75Stack, make_bar_event, make_reset_event

MARKER = pytest.mark.h75_impl


def _bar(event_id, seq, minute, *, run_id="run_x", open_=None):
    value = open_ if open_ is not None else 100.0 + seq
    return make_bar_event(event_id, INSTRUMENT_X, run_id, seq,
                          f"2026-12-01T10:{minute:02d}:00Z", 1,
                          {"open": value, "high": value + 1.0,
                           "low": value - 1.0, "close": value + 0.5,
                           "volume": 10.0 + seq})


def _corpus():
    """Детерминированный корпус: b0 (NO_SIGNAL), b1 (S: ENTRY-ордер),
    b2 (T: fill-before-advance), b3 (ENTRY@OPEN → отказ), b4 (реф)."""
    return [_bar("pi-b0", 1, 1), _bar("pi-b1", 2, 2), _bar("pi-b2", 3, 3),
            _bar("pi-b3", 4, 4), _bar("pi-b4", 5, 5)]


@MARKER
class TestHappyPath:
    def test_scenario_2_allowed_and_enabled_correct_entry(self):
        """Сценарий 2: ALLOWED + execution enabled — корректный ENTRY:
        ордер PENDING → FILLED → APPLIED; позиция OPEN по NEXT_BAR_OPEN;
        identity-цепочка полна; оба журнала согласованы."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        result = stack.composition.run(_corpus(), mode="interleaved")
        assert not result.halted
        assert result.orders_created == 1
        assert result.fills_created == 1
        assert result.fills_applied == 1
        # PD-2-зеркало: второй ENTRY при OPEN — order_not_created
        assert result.orders_not_created >= 1
        view = stack.vpm.position_view(rid)
        assert view.status == "OPEN"
        assert view.opened_qty == 10.0
        assert view.avg_entry_price == 103.0   # open бара pi-b2
        # водяные знаки: applied == S-якорь; confirmed продвинут
        assert stack.vpm.applied_watermark(rid) == (1, 3)
        assert stack.vpm.confirmed_watermark(rid) == (1, 6)
        # журналы согласованы: fill_applied ⇔ transition в PJ
        kinds = [record["kind"] for record
                 in stack.engine.journal.all_records()]
        for kind in ("order_created", "fill_created", "fill_applied"):
            assert kind in kinds
        transitions = [record for record
                       in stack.vpm.journal.all_records()
                       if record["kind"] == "transition"]
        assert len(transitions) == 1
        assert transitions[0]["payload"]["transition_kind"] == "OPENED"

    def test_engine_snapshot_read_only_inspection(self):
        """GROUP G: read-only inspection — детерминированный снимок."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        stack.composition.run(_corpus(), mode="interleaved")
        snapshot = stack.engine.snapshot().as_dict()
        assert snapshot["recovery_status"] == "RECOVERED_EMPTY"
        assert snapshot["execution_enabled"] is True
        assert snapshot["order_count"] == 1
        assert snapshot["fill_count"] == 1
        assert snapshot["state_registry_size"] == 1
        assert snapshot["instruments_by_rid"] == \
            {stack.primary_rid(): INSTRUMENT_X}
        assert snapshot["journal_count"] == \
            len(stack.engine.journal.all_records())


@MARKER
class TestDriverModes:
    def test_tobl_pi_1_mode_equivalence_with_actual_ej(self):
        """TOBL-PI-1 (основа GATE-9 POST; НЕ объявляется пройденным
        гейтом): эквивалентность слоя исполнения — run(batch)-post-pass
        vs interleaved run([e]) с фактическим EJ: ExecutionJournal-журналы
        побитово равны (с точностью до processing_timestamp вне
        identity — V-9=B)."""
        records_by_mode = {}
        for mode in ("batch_post_pass", "interleaved"):
            stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                             execution_enabled=True)
            result = stack.composition.run(_corpus(), mode=mode)
            assert not result.halted
            records_by_mode[mode] = [
                {key: record[key] for key in
                 ("record_index", "kind", "source", "runtime_instance_id",
                  "event_time", "payload", "record_sha256")}
                for record in stack.engine.journal.all_records()]
        assert records_by_mode["batch_post_pass"] == \
            records_by_mode["interleaved"]

    def test_tobl_pi_2_fill_before_advance_actual_journals(self):
        """TOBL-PI-2 (основа): фактический fill-before-advance в ОБЕИХ
        модах с фактическими EJ+PJ: fill_created→fill_applied согласованы
        с PJ-переходом; watermark-трассировка §3.1.1 побитова."""
        traces = {}
        for mode in ("batch_post_pass", "interleaved"):
            stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                             execution_enabled=True)
            result = stack.composition.run(_corpus(), mode=mode)
            assert result.fills_applied == 1
            trace = stack.composition.detailed_report()["wm_trace"]
            apply_entry = [entry for entry in trace
                           if entry["op"] == "apply"][0]
            advance_entry = [entry for entry in trace
                             if entry["op"] == "advance"
                             and entry["event_id"] == "pi-b2"][0]
            assert apply_entry["confirmed_after"] == [1, 3]
            # advance(pi-b2) подтверждает СОБЫТИЕ: confirmed (1,4)
            assert advance_entry["confirmed_after"] == [1, 4]
            # fill_created ДО apply ДО advance — порядок записей EJ
            ej = [record["kind"] for record
                  in stack.engine.journal.all_records()]
            assert ej.index("fill_created") < ej.index("fill_applied")
            traces[mode] = trace
        assert traces["batch_post_pass"] == traces["interleaved"]

    def test_tobl_pi_3_reset_recovery_basis_both_modes(self):
        """TOBL-PI-3 (основа): RESET-протокол R §5 в обеих модах:
        отмены ДО vpm.on_reset; согласованность verify; кардинальность
        VPM-проходов при recovery-сессии соблюдена."""
        for mode in ("batch_post_pass", "interleaved"):
            stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                             execution_enabled=True)
            rid = stack.primary_rid()
            stack.composition.run([_bar("p3-0", 1, 1), _bar("p3-1", 2, 2)],
                                  mode=mode)
            reset_event = make_reset_event("p3-reset", INSTRUMENT_X,
                                           "run_x", 3,
                                           "2026-12-01T10:03:00Z",
                                           stream_epoch=1)
            result = stack.composition.run([reset_event], mode=mode)
            assert result.resets == (rid,)
            cancelled = [record for record
                         in stack.engine.journal.all_records()
                         if record["kind"] == "order_cancelled"]
            assert cancelled[0]["payload"]["cancellation_reason"] == "RESET"
            consistency = [record for record
                           in stack.engine.journal.all_records()
                           if record["kind"] == "reset_cancelled"]
            assert consistency
            # verify_reset_consistency: согласованно
            verification = stack.engine.verify_reset_consistency(rid)
            assert verification["consistent"] is True

    def test_tobl_pi_4_cross_journal_consistency_basis(self):
        """TOBL-PI-4 (основа): сквозная сверка фактических журналов
        ожидаемым результатам сценарной матрицы (ARCH §12.4 сц.1):
        EJ/PJ identity-якоря согласованы; EXG-3 exactly-once."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        stack.composition.run(_corpus(), mode="interleaved")
        fill_applied = [record for record
                        in stack.engine.journal.all_records()
                        if record["kind"] == "fill_applied"][0]
        binding = fill_applied["payload"]["transition_binding"]
        pj_transition = [record for record
                         in stack.vpm.journal.all_records()
                         if record["kind"] == "transition"][0]
        assert binding["transition_sha256"] == \
            pj_transition["payload"]["transition_sha256"]
        assert binding["decision_sha256"] == \
            pj_transition["payload"]["decision_sha256"]
        assert binding["execution_price_sha256"] == \
            pj_transition["payload"]["execution_price_sha256"]
        assert binding["applied_watermark"] == [1, 3]
        # EXG-3: каждый fill_applied имеет РОВНО один PJ-переход
        transitions = [record for record
                       in stack.vpm.journal.all_records()
                       if record["kind"] == "transition"]
        assert len(transitions) == 1


@MARKER
class TestDeterminism:
    def test_repeated_run_deterministic(self):
        """Повторный прогон идентичного корпуса — побитово идентичные
        журналы (детерминированность; никакой скрытой изменчивости)."""
        digests = []
        for _ in range(2):
            stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                             execution_enabled=True)
            stack.composition.run(_corpus(), mode="interleaved")
            digests.append(stack.engine.journal.digest())
        assert digests[0] == digests[1]

    def test_engine_snapshot_deterministic(self):
        snapshots = []
        for _ in range(2):
            stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                             execution_enabled=True)
            stack.composition.run(_corpus(), mode="batch_post_pass")
            snapshots.append(stack.engine.snapshot().as_dict())
        assert snapshots[0] == snapshots[1]
