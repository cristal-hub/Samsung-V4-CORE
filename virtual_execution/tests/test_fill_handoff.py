# virtual_execution/tests/test_fill_handoff.py
# SAMSUNG V4 — STAGE H.7.5 IMPLEMENTATION V1 — GROUP E: VIRTUAL FILL AND
# POSITION HANDOFF (ED-10 протокол двух журналов; ED-20 pre-flight;
# ED-22 reconstruction; §4.6 transition_binding).
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# Обязательные сценарии (ТЗ §9): 11. Повторный apply — никакого blind
# retry; 12. Повторный Fill — защита от повторного исполнения.
# Плюс: порядок протокола (fill_created → vpm.apply → fill_applied);
# верификация якорей перехода (§3.3); идемпотентный confirm; конфликтный
# confirm; ED-19: VPM.apply получает РОВНО SignalRecord/RiskVerdict/
# ExecutionPrice (не VirtualFill); identity-цепочка decision→order→fill→
# price→transition.

from __future__ import annotations

import pytest

from virtual_execution.pricing import BarEvidence

from stack import INSTRUMENT_X, H75Stack, make_bar_event

MARKER = pytest.mark.h75_impl


def _bar(event_id, seq, minute, *, open_=None, run_id="run_x"):
    value = open_ if open_ is not None else 100.0 + seq
    return make_bar_event(event_id, INSTRUMENT_X, run_id, seq,
                          f"2026-12-01T10:{minute:02d}:00Z", 1,
                          {"open": value, "high": value + 1.0,
                           "low": value - 1.0, "close": value + 0.5,
                           "volume": 10.0 + seq})


def _evidence_for(event, state_version_after):
    return BarEvidence(
        event_id=event.event_id, event_type="BAR_CLOSED",
        instrument_id=event.instrument_id,
        execution_run_id=event.execution_run_id,
        stream_epoch=event.stream_epoch,
        sequence_number=event.sequence_number,
        event_time=event.event_time, source=event.source,
        state_version_after=state_version_after,
        bar=dict(event.payload["bar"]))


def _prepare_pending(stack):
    stack.composition.run([_bar("fh-0", 1, 1), _bar("fh-1", 2, 2)],
                          mode="interleaved")
    rid = stack.primary_rid()
    orders = stack.engine.pending_orders(rid)
    assert len(orders) == 1
    return rid, orders[0]


@MARKER
class TestTwoJournalProtocol:
    def test_protocol_order_fill_created_apply_fill_applied(self):
        """ED-10 каноническая последовательность: Шаг 1 EJ fill_created →
        Шаг 2 vpm.apply (append PJ) → Шаг 3 EJ fill_applied; fill_created
        ДО apply; fill_applied ПОСЛЕ верификации якорей."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid, order = _prepare_pending(stack)
        event = _bar("fh-2", 3, 3)
        outcomes = stack.engine.fill_outstanding_orders(
            rid, _evidence_for(event, 4), stack.price_provider)
        assert outcomes[0].kind == "APPLY_OBLIGATION"
        records = stack.engine.journal.all_records()
        kinds = [record["kind"] for record in records]
        assert kinds[-1] == "fill_created"
        # fill_created ДО vpm.apply: PJ ещё пуст
        assert [record for record in stack.vpm.journal.all_records()
                if record["kind"] == "transition"] == []
        # ED-19/ED-10: glue передаёт apply РОВНО исходные объекты
        outcome = outcomes[0]
        transition = stack.vpm.apply(outcome.signal, outcome.verdict,
                                     outcome.execution_price, view=None)
        assert transition.transition_kind in ("OPENED", "CLOSED")
        applied = stack.engine.confirm_fill_applied(
            outcome.fill_sha256, transition)
        kinds = [record["kind"] for record in
                 stack.engine.journal.all_records()]
        assert kinds[-1] == "fill_applied"
        del applied
        # позиция применена РОВНО ОДИН раз; watermark согласован
        assert stack.vpm.applied_watermark(rid) == (1, 3)
        assert stack.vpm.confirmed_watermark(rid) == (1, 3)

    def test_transition_binding_anchors_recorded(self):
        """§4.6: transition_binding {transition_sha256, position_id,
        transition_kind, decision_sha256, ..., execution_price_sha256,
        applied_watermark} фиксируется при APPLIED."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid, _ = _prepare_pending(stack)
        event = _bar("fh-2b", 3, 3)
        outcome = stack.engine.fill_outstanding_orders(
            rid, _evidence_for(event, 4), stack.price_provider)[0]
        transition = stack.vpm.apply(outcome.signal, outcome.verdict,
                                     outcome.execution_price, view=None)
        stack.engine.confirm_fill_applied(outcome.fill_sha256, transition)
        record = [record for record in stack.engine.journal.all_records()
                  if record["kind"] == "fill_applied"][0]
        binding = record["payload"]["transition_binding"]
        assert binding["transition_sha256"] == transition.transition_sha256
        assert binding["position_id"] == transition.position_id
        assert binding["transition_kind"] == transition.transition_kind
        assert binding["decision_sha256"] == outcome.decision_sha256
        assert binding["execution_price_sha256"] == \
            outcome.execution_price.execution_price_sha256
        assert binding["applied_watermark"] == [1, 3]

    def test_identity_chain_decision_order_fill_price_transition(self):
        """ТЗ §8: отдельная проверяемая связь decision_sha256 →
        order_sha256 → fill_sha256 → execution_price_sha256 →
        transition_sha256. VPM не знает fill_sha256/order_sha256."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid, order = _prepare_pending(stack)
        event = _bar("fh-2c", 3, 3)
        outcome = stack.engine.fill_outstanding_orders(
            rid, _evidence_for(event, 4), stack.price_provider)[0]
        transition = stack.vpm.apply(outcome.signal, outcome.verdict,
                                     outcome.execution_price, view=None)
        stack.engine.confirm_fill_applied(outcome.fill_sha256, transition)
        order_record = [record for record
                        in stack.engine.journal.all_records()
                        if record["kind"] == "order_created"][0]
        fill_record = [record for record
                       in stack.engine.journal.all_records()
                       if record["kind"] == "fill_created"][0]
        applied_record = [record for record
                          in stack.engine.journal.all_records()
                          if record["kind"] == "fill_applied"][0]
        decision = order.decision_sha256
        assert order_record["payload"]["order"]["decision_sha256"] == \
            decision
        assert fill_record["payload"]["fill"]["order_sha256"] == \
            order.order_sha256
        assert fill_record["payload"]["fill"]["decision_sha256"] == \
            decision
        assert fill_record["payload"]["execution_price"][
            "signal_decision_sha256"] == decision
        assert applied_record["payload"]["transition_binding"][
            "transition_sha256"] == transition.transition_sha256
        assert applied_record["payload"]["transition_binding"][
            "decision_sha256"] == decision
        # VPM не приписывается знание fill/order identity: в payload
        # перехода PJ эти поля отсутствуют (DC-7)
        pj_transition = [record for record
                         in stack.vpm.journal.all_records()
                         if record["kind"] == "transition"][0]
        assert "fill_sha256" not in pj_transition["payload"]
        assert "order_sha256" not in pj_transition["payload"]

    def test_apply_receives_contract_types_not_virtual_fill(self):
        """ТЗ §6 GROUP E: НЕ передавать VirtualFill в vpm.apply() —
        такого параметра нет; VPM.apply получает РОВНО (signal, verdict,
        execution_price)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid, _ = _prepare_pending(stack)
        outcome = stack.engine.fill_outstanding_orders(
            rid, _evidence_for(_bar("fh-2d", 3, 3), 4),
            stack.price_provider)[0]
        import inspect
        from virtual_position import VirtualPositionManager
        signature = inspect.signature(VirtualPositionManager.apply)
        parameters = list(signature.parameters)
        assert "signal" in parameters and "verdict" in parameters \
            and "execution_price" in parameters
        assert "fill" not in parameters
        assert "virtual_fill" not in parameters
        del outcome, rid


@MARKER
class TestConfirmSemantics:
    def test_confirm_anchor_mismatch_blocks(self):
        """§3.3: якоря перехода обязаны совпасть; расхождение →
        execution_blocked + ExecutionStateError (никакой подмены)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid, _ = _prepare_pending(stack)
        outcome = stack.engine.fill_outstanding_orders(
            rid, _evidence_for(_bar("cm-2", 3, 3), 4),
            stack.price_provider)[0]
        transition = stack.vpm.apply(outcome.signal, outcome.verdict,
                                     outcome.execution_price, view=None)
        # tamper: подмена decision в филле невозможна (frozen), поэтому
        # конфликтный confirm симулируется передачей перехода ЧУЖОГО
        # решения: применяем второй сигнал через настоящий конвейер
        # невозможно при fill冻结; используем переход из РАЗНОГО прогона
        other_stack = H75Stack(layout=[(INSTRUMENT_X, "run_other")],
                               execution_enabled=True)
        del other_stack
        from virtual_execution.errors import ExecutionStateError
        # подмена: confirm с переходом, чей decision_sha256 отличается —
        # строим событие с другой decision и не подтверждаем; напрямую
        # конфликт проверяется через вызов confirm с чужим transition
        # (fixture: transition от другого rid с той же структурой)
        with pytest.raises(ExecutionStateError):
            stack.engine.confirm_fill_applied(
                outcome.fill_sha256, _foreign_transition())

    def test_confirm_idempotent_same_binding_noop(self):
        """LIFECYCLE §2.2/§3: повторный confirm РОВНО с тем же
        transition_binding — идемпотентный no-op (возврат существующей
        записи; журнал не растёт)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid, _ = _prepare_pending(stack)
        outcome = stack.engine.fill_outstanding_orders(
            rid, _evidence_for(_bar("ci-2", 3, 3), 4),
            stack.price_provider)[0]
        transition = stack.vpm.apply(outcome.signal, outcome.verdict,
                                     outcome.execution_price, view=None)
        first = stack.engine.confirm_fill_applied(outcome.fill_sha256,
                                                  transition)
        count_before = stack.engine.journal.count()
        second = stack.engine.confirm_fill_applied(outcome.fill_sha256,
                                                   transition)
        assert first["record_index"] == second["record_index"]
        assert stack.engine.journal.count() == count_before
        from virtual_execution.errors import ExecutionStateError

    def test_scenario_11_no_blind_retry_of_apply(self):
        """Сценарий 11: повторный apply — никакого blind retry: движок
        отказывает (is_applied==True → DECISION_ALREADY_APPLIED), а
        повторный vpm.apply того же решения — PositionStateError VPM
        [ФАКТ guard 4b], НЕ успешный идемпотентный replay."""
        from virtual_position import VirtualPositionManager
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid, _ = _prepare_pending(stack)
        outcome = stack.engine.fill_outstanding_orders(
            rid, _evidence_for(_bar("nb-2", 3, 3), 4),
            stack.price_provider)[0]
        transition = stack.vpm.apply(outcome.signal, outcome.verdict,
                                     outcome.execution_price, view=None)
        stack.engine.confirm_fill_applied(outcome.fill_sha256, transition)
        assert stack.engine.incomplete_fills() == ()
        # K1-resume не находит незавершённых филлов: повторная fill-фаза
        # не возвращает APPLY_OBLIGATION (is_applied==True → blocked)
        outcomes = stack.engine.fill_outstanding_orders(
            rid, _evidence_for(_bar("nb-3", 4, 4), 5),
            stack.price_provider)
        assert all(outcome.kind != "APPLY_OBLIGATION"
                   for outcome in outcomes)
        # повторный apply того же решения — ГРОМКИЙ отказ VPM
        with pytest.raises(Exception) as excinfo:
            stack.vpm.apply(outcome.signal, outcome.verdict,
                            outcome.execution_price, view=None)
        assert "PositionStateError" in type(excinfo.value).__mro__[
            0].__name__ or excinfo.errisinstance(
            __import__("virtual_position").PositionStateError)

    def test_scenario_12_no_double_fill_for_same_decision(self):
        """Сценарий 12: повторный Fill — защита от повторного исполнения:
        state-registry (rid, epoch, decision) занят успешным созданием
        ордера; второй fill того же решения невозможен."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid, order = _prepare_pending(stack)
        event = _bar("df-2", 3, 3)
        first = stack.engine.fill_outstanding_orders(
            rid, _evidence_for(event, 4), stack.price_provider)[0]
        assert first.kind == "APPLY_OBLIGATION"
        # повторная fill-фаза на ТОМ ЖЕ окне: ордер уже FILLED →
        # K1-resume (обязательство apply), НО ВТОРОЙ fill_created не
        # создаётся; fill РОВНО ОДИН на ордер (ED-5)
        second = stack.engine.fill_outstanding_orders(
            rid, _evidence_for(event, 4), stack.price_provider)[0]
        assert second.kind == "APPLY_OBLIGATION"
        assert second.fill_sha256 == first.fill_sha256
        fill_created = [record for record
                        in stack.engine.journal.all_records()
                        if record["kind"] == "fill_created"]
        assert len(fill_created) == 1
        del order


def _foreign_transition():
    """Transition ЧУЖОГО решения (реальный объект, собранный настоящим
    VPM в изолированном прогоне) для негативного confirm-корпуса."""
    other = H75Stack(layout=[(INSTRUMENT_X, "run_foreign")],
                     execution_enabled=True)
    other_rid = other.primary_rid()
    other.composition.run(
        [_bar("ft-0", 1, 1, run_id="run_foreign"),
         _bar("ft-1", 2, 2, run_id="run_foreign")],
        mode="interleaved")
    outcome = other.engine.fill_outstanding_orders(
        other_rid,
        _evidence_for(_bar("ft-2", 3, 3, run_id="run_foreign"), 4),
        other.price_provider)[0]
    assert outcome.kind == "APPLY_OBLIGATION"
    return other.vpm.apply(outcome.signal, outcome.verdict,
                           outcome.execution_price, view=None)
