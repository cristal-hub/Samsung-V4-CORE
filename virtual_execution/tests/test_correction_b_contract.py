# virtual_execution/tests/test_correction_b_contract.py
# SAMSUNG V4 — STAGE H.7.5 PHASE 2 — CORRECTION B: PUBLIC API BLUEPRINT
# REVIEW (ТЗ CORRECTION A §5.1/§5.2 — независимый аудит implementation V1).
#
# CORRECTION B / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# Что доказывает этот модуль (ТЗ CORRECTION A §5):
#
# B1 — WindowEventAnchors (якоря accepted-события для гейта окна ED-27):
#   * тип НЕ заменяет BarEvidence: несёт РОВНО якоря, НИКАКИХ полей
#     OHLC; из него принципиально невозможно собрать ExecutionPrice —
#     provider отвергает anchors-only evidence типизированным отказом
#     (P §1.4.2 п.6: никакой фабрикации OHLC);
#   * обязательная валидация BarEvidence НЕ обходится: движок вызывает
#     provider ТОЛЬКО при isinstance(window_event, BarEvidence); провайдер
#     повторно валидирует структуру (P §1.4.2 п.1);
#   * полный OHLC и причинная связь с исходным сигналом сохраняются
#     ТОЛЬКО через BarEvidence, собранный glue из ИСХОДНОГО RuntimeEvent
#     + DispatchOutcome (P §1.4.1 — привязка payload к event-identity
#     по конструкции);
#   * «голый» BAR_CLOSED anchor → отмена ED-8 (уже покрыто
#     test_execution_window.TestBareAnchorHandoff; здесь — provider-
#     уровень).
#
# B2 — fill_evidence в engine.on_reset():
#   * blueprint-форма вызова РОВНО engine.on_reset(notice) (R §5.1 шаг 2)
#     сохраняется: дополнительные параметры — keyword-only с умолчаниями;
#   * fill_evidence НЕ меняет публичный контракт RESET: отмена PENDING
#     причиной RESET; журнал не очищается; сводная запись;
#   * НЕ создаёт альтернативный путь подтверждения Fill: разрешение
#     незавершённых филлов — РОВНО протокол трёх исходов §6 (ED-25) через
#     approve-механизм resolve_incomplete_fill; доказательство проходит
#     identity-сверку с реестрами движка (fail-closed);
#   * НЕ обходит обязательную последовательность Recovery/RESET:
#     Outcome-инспекция выполняется ДО vpm.on_reset (R §5.1 шаг 3 /
#     §5.2 INV-10); отсутствие доказательства → RESET приостанавливается
#     fail-closed (RK1);
#   * НЕ допускает ретроспективного применения Fill после RESET: движок
#     в on_reset НИКОГДА не мутирует VPM (PJ transition-записей не
#     появляется; fill_applied(recovery) — ack СУЩЕСТВУЮЩЕГО перехода
#     после верификации, не применение).

from __future__ import annotations

import pytest

import virtual_execution as ve
from virtual_execution.errors import ExecutionInputError, \
    PriceEvidenceUnavailable
from virtual_execution.pricing import BarEvidence, NextBarOpenPriceProvider, \
    WindowEventAnchors

from stack import INSTRUMENT_X, H75Stack, make_bar_event
from test_foundation import _order_payload
from test_reset_protocol import _build_notice
from virtual_execution.models import VirtualOrder

MARKER = pytest.mark.h75_impl


def _bar(event_id, seq, minute, *, run_id="run_x"):
    value = 100.0 + seq
    return make_bar_event(event_id, INSTRUMENT_X, run_id, seq,
                          f"2026-12-01T10:{minute:02d}:00Z", 1,
                          {"open": value, "high": value + 1.0,
                           "low": value - 1.0, "close": value + 0.5,
                           "volume": 10.0 + seq})


class CapturingPriceProvider:
    """Обёртка provider'а: фиксирует РОВНО переданное glue evidence
    (проверка «полный OHLC + причинная связь с исходным событием»)."""

    def __init__(self, inner) -> None:
        self._inner = inner
        self.captured: list = []

    def price_for(self, *, order, bar_evidence):
        self.captured.append((order, bar_evidence))
        return self._inner.price_for(order=order,
                                     bar_evidence=bar_evidence)


@MARKER
class TestWindowEventAnchorsContract:
    def test_anchors_carry_no_ohlc_fields(self):
        """WindowEventAnchors несёт РОВНО якоря события: НИКАКИХ полей
        bar/OHLC — тип принципиально не может заменить BarEvidence как
        доказательство цены (P §1.4.1: OHLC — только в BarEvidence)."""
        anchors = WindowEventAnchors(
            event_id="anc-1", event_type="BAR_CLOSED",
            instrument_id=INSTRUMENT_X, execution_run_id="run_x",
            stream_epoch=1, sequence_number=3,
            event_time="2026-12-01T10:03:00Z",
            source="h75_impl_fixture_source", state_version_after=4)
        payload = dict(anchors.as_dict())
        for forbidden in ("bar", "open", "high", "low", "close", "volume"):
            assert forbidden not in payload
        assert set(payload) == {
            "event_id", "event_type", "instrument_id", "execution_run_id",
            "stream_epoch", "sequence_number", "event_time", "source",
            "state_version_after"}

    def test_provider_rejects_anchors_only_evidence(self):
        """Даже при обходе движкового гейта provider НЕ может собрать
        ExecutionPrice из WindowEventAnchors: отсутствует bar-payload →
        типизированный отказ INVALID_STRUCTURE (P §1.4.2 п.6; никакой
        фабрикации OHLC)."""
        provider = NextBarOpenPriceProvider(source="h75_impl_test_provider")
        order = VirtualOrder(**_order_payload())
        anchors = WindowEventAnchors(
            event_id="anc-2", event_type="BAR_CLOSED",
            instrument_id=INSTRUMENT_X, execution_run_id="run_x",
            stream_epoch=1, sequence_number=3,
            event_time="2026-12-01T10:03:00Z",
            source="h75_impl_fixture_source", state_version_after=4)
        with pytest.raises(PriceEvidenceUnavailable) as excinfo:
            provider.price_for(order=order, bar_evidence=anchors)
        assert excinfo.value.reason == "INVALID_STRUCTURE"

    def test_engine_accepts_only_two_evidence_types(self):
        """Публичная сигнатура fill_outstanding_orders: window_event —
        РОВНО BarEvidence (ED-23) или WindowEventAnchors; чужой объект →
        ExecutionInputError (класс A, ноль эффектов)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        stack.composition.run([_bar("et-0", 1, 1), _bar("et-1", 2, 2)],
                              mode="interleaved")
        rid = stack.primary_rid()
        assert len(stack.engine.pending_orders(rid)) == 1
        with pytest.raises(ExecutionInputError):
            stack.engine.fill_outstanding_orders(
                rid, {"event_id": "forged"}, stack.price_provider)

    def test_barevidence_from_original_event_full_ohlc_causality(self):
        """BarEvidence собирается glue из ИСХОДНОГО RuntimeEvent
        (payload bar verbatim) + DispatchOutcome.state_version_after:
        полный OHLC и якорная причинность с квалифицирующим событием
        сохраняются по конструкции (P §1.4.1)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        provider = CapturingPriceProvider(stack.price_provider)
        composition = ve.ExecutionCompositionRoot(
            position_policy=stack.position_policy,
            execution_config=stack.execution_config,
            position_manager=stack.vpm,
            event_loop=stack.loop,
            decision_input_adapter=stack.adapter,
            decision_engine=stack.decision_engine,
            stream_reader=stack.reader,
            signal_interpreter=stack.interpreter,
            risk_gate=stack.gate,
            risk_context_factory=__import__("stack").risk_context_factory,
            stream_merge=__import__(
                "runtime_orchestration.event_loop",
                fromlist=["deterministic_stream_merge"]
            ).deterministic_stream_merge,
            instance_reactivator=stack._reactivate,
            instance_resolver=lambda rid: stack.instances[rid],
            price_provider=provider)
        qualifying = _bar("cb-2", 3, 3)
        composition.run([_bar("cb-0", 1, 1), _bar("cb-1", 2, 2),
                         qualifying], mode="interleaved")
        assert len(provider.captured) == 1
        order, evidence = provider.captured[0]
        assert isinstance(evidence, BarEvidence)
        # якоря РОВНО квалифицирующего события T (причинность)
        assert evidence.event_id == qualifying.event_id
        assert evidence.sequence_number == qualifying.sequence_number
        assert evidence.stream_epoch == qualifying.stream_epoch
        assert evidence.event_time == qualifying.event_time
        assert evidence.instrument_id == order.instrument_id
        assert evidence.execution_run_id == order.execution_run_id
        # полный OHLC verbatim payload исходного события (без округления)
        assert dict(evidence.bar) == dict(qualifying.payload["bar"])
        # state_version_after — РОВНО DispatchOutcome accepted-исхода T
        assert evidence.state_version_after == 4


@MARKER
class TestOnResetFillEvidenceContract:
    def _k1_fill(self, stack: H75Stack):
        """K1-состояние: fill_created без применения (окно открыто)."""
        rid = stack.primary_rid()
        stack.composition.run([_bar("k1-0", 1, 1), _bar("k1-1", 2, 2)],
                              mode="interleaved")
        assert len(stack.engine.pending_orders(rid)) == 1
        outcome = stack.engine.fill_outstanding_orders(
            rid,
            BarEvidence(
                event_id="k1-2", event_type="BAR_CLOSED",
                instrument_id=INSTRUMENT_X, execution_run_id="run_x",
                stream_epoch=1, sequence_number=3,
                event_time="2026-12-01T10:03:00Z",
                source="h75_impl_fixture_source", state_version_after=4,
                bar={"open": 103.0, "high": 104.0, "low": 102.0,
                     "close": 103.5, "volume": 13.0}),
            stack.price_provider)[0]
        assert outcome.kind == "APPLY_OBLIGATION"
        return rid, outcome

    def _pj_transitions(self, stack: H75Stack) -> list:
        return [record for record in stack.vpm.journal.all_records()
                if record["kind"] == "transition"]

    def test_blueprint_call_form_without_kwargs(self):
        """Blueprint-форма РОВНО engine.on_reset(notice) (R §5.1 шаг 2)
        остаётся валидной: без незавершённых филлов RESET завершается
        без fill_evidence."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        stack.composition.run([_bar("bf-0", 1, 1), _bar("bf-1", 2, 2)],
                              mode="interleaved")
        record = stack.engine.on_reset(
            _build_notice(stack, stream_epoch_after=2))
        assert record["kind"] == "reset_cancelled"
        assert record["payload"]["cancelled_orders"]
        assert record["payload"]["voided_fills"] == []

    def test_fill_evidence_is_keyword_only(self):
        """Дополнительные параметры on_reset — keyword-only: позиционная
        передача fill_evidence невозможна (публичная сигнатура
        защищена от случайного позиционного расширения)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid, outcome = self._k1_fill(stack)
        evidence = stack.composition._gather_joint_evidence(
            stack.engine.fill_for(outcome.fill_sha256))
        with pytest.raises(TypeError):
            stack.engine.on_reset(
                _build_notice(stack, stream_epoch_after=2),
                {outcome.fill_sha256: evidence})

    def test_identity_mismatched_evidence_fail_closed(self):
        """Доказательство, не совпадающее с реестрами движка
        (identity-сверка resolve_incomplete_fill), → fail-closed:
        ExecutionInputError; RESET приостановлен; сводной записи нет;
        RK1: повторная доставка с ВЕРНЫМ доказательством завершает."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid, outcome = self._k1_fill(stack)
        evidence = stack.composition._gather_joint_evidence(
            stack.engine.fill_for(outcome.fill_sha256))
        from virtual_execution.models import JointFillEvidence
        forged = JointFillEvidence(
            fill_sha256=evidence.fill_sha256,
            order_sha256=evidence.order_sha256,
            runtime_instance_id=evidence.runtime_instance_id,
            decision_sha256="f" * 64,   # чужой decision — не совпадает
            registries_transition_found=False,
            registries_transition_sha256=None,
            pj_continuity_verified=True,
            pj_candidate_records_verified=True,
            pj_transition_found=False,
            pj_transition_count=0,
            pj_transition_payload=None,
            reset_window_incomplete=False,
            vpm_recover_performed=False,
            vpm_recovery_status=None)
        with pytest.raises(ExecutionInputError):
            stack.engine.on_reset(
                _build_notice(stack, stream_epoch_after=2),
                fill_evidence={outcome.fill_sha256: forged})
        assert [record for record
                in stack.engine.journal.all_records()
                if record["kind"] == "reset_cancelled"] == []
        # RK1: верное доказательство завершает RESET
        stack.engine.on_reset(
            _build_notice(stack, stream_epoch_after=2),
            fill_evidence={outcome.fill_sha256: evidence})
        assert [record for record
                in stack.engine.journal.all_records()
                if record["kind"] == "reset_cancelled"]

    def test_no_retrospective_vpm_application_in_on_reset(self):
        """Движок в on_reset НИКАК не мутирует VPM: Outcome-инспекция —
        классификация + записи СОБСТВЕННОГО журнала; PJ не получает
        transition-записей; fill_applied НЕ фабрикуется без
        верифицированного перехода; филл VOIDED (Outcome 2), ордер
        заморожен FILLED (LIFECYCLE §1.3)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid, outcome = self._k1_fill(stack)
        assert self._pj_transitions(stack) == []   # K1: применений нет
        evidence = stack.composition._gather_joint_evidence(
            stack.engine.fill_for(outcome.fill_sha256))
        record = stack.engine.on_reset(
            _build_notice(stack, stream_epoch_after=2),
            fill_evidence={outcome.fill_sha256: evidence})
        # РЕТРОСПЕКТИВНОГО ПРИМЕНЕНИЯ НЕТ: PJ по-прежнему без переходов
        assert self._pj_transitions(stack) == []
        # fill_applied НЕ фабрикован (Outcome 2 — VERIFIED_NON_APPLICATION)
        assert [rec for rec in stack.engine.journal.all_records()
                if rec["kind"] == "fill_applied"] == []
        assert record["payload"]["voided_fills"] == [outcome.fill_sha256]
        fill = stack.engine.fill_for(outcome.fill_sha256)
        assert fill.state == "VOIDED"
        order = [o for o in stack.engine.pending_orders(rid)]
        assert order == []   # PENDING-ордеров нет (все разрешены)
        # ордер заморожен FILLED: ни отмены (order_cancelled), ни вхождения
        # в reset-сводку cancelled_orders; PENDING он тоже не PENDING —
        # единственное согласованное состояние автомата — FILLED
        cancelled = [record for record
                     in stack.engine.journal.all_records()
                     if record["kind"] == "order_cancelled"
                     and record["payload"].get("order_sha256")
                     == outcome.order_sha256]
        assert cancelled == []
        summary = [record for record
                   in stack.engine.journal.all_records()
                   if record["kind"] == "reset_cancelled"][0]
        assert outcome.order_sha256 not in \
            summary["payload"]["cancelled_orders"]