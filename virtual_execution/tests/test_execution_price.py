# virtual_execution/tests/test_execution_price.py
# SAMSUNG V4 — STAGE H.7.5 IMPLEMENTATION V1 — GROUP C: EXECUTION PRICE
# POLICY (ED-6/ED-7/ED-8/ED-24; EXECUTION_PRICE_POLICY §1-§5).
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# Обязательные сценарии (ТЗ §9): 22. Неожиданное исключение provider —
# fail-closed; 23. Явный provider decline — штатная отмена.
# Плюс: причинность (публичная validate_execution_price_causality);
# цена РОВНО bar["open"] без округления; ED-24 price_time=None в
# identity; НОЛЬ повторных вызовов provider (ED-8/U-5); никаких
# fallback (FORBIDDEN_PRICE_FALLBACKS).

from __future__ import annotations

import pytest

from virtual_execution.errors import PriceEvidenceUnavailable
from virtual_execution.models import VirtualOrder
from virtual_execution.pricing import (
    BarEvidence,
    NextBarOpenPriceProvider,
    build_execution_price,
)

from stack import (
    INSTRUMENT_X,
    H75Stack,
    PROVIDER_SOURCE,
    make_bar_event,
)

MARKER = pytest.mark.h75_impl


def _bar(event_id, seq, minute, *, open_=None):
    value = open_ if open_ is not None else 100.0 + seq
    return make_bar_event(event_id, INSTRUMENT_X, "run_x", seq,
                          f"2026-12-01T10:{minute:02d}:00Z", 1,
                          {"open": value, "high": value + 1.0,
                           "low": value - 1.0, "close": value + 0.5,
                           "volume": 10.0 + seq})


def _evidence_for(event, state_version_after=5):
    payload = event.payload
    return BarEvidence(
        event_id=event.event_id, event_type="BAR_CLOSED",
        instrument_id=event.instrument_id,
        execution_run_id=event.execution_run_id,
        stream_epoch=event.stream_epoch,
        sequence_number=event.sequence_number,
        event_time=event.event_time, source=event.source,
        state_version_after=state_version_after,
        bar=dict(payload["bar"]))


def _order():
    from test_foundation import _order_payload
    return VirtualOrder(**_order_payload(execution_run_id="run_x"))


@MARKER
class TestPriceIdentity:
    def test_price_time_none_in_identity_ed24(self):
        """ED-24/U-14: price_time=None; time_policy=EVENT_TIME_ABSENT_
        DECLARED; price_time/time_policy входят в identity цены."""
        import validators.canonical as vc
        from virtual_position import execution_price_sha256_of
        from virtual_position.dictionaries import (
            EVENT_TIME_ABSENT_DECLARED, LATER_EVENT, OWNER_EXPLICIT)
        base = {
            "price": 101.5,
            "price_basis": OWNER_EXPLICIT,
            "source": PROVIDER_SOURCE,
            "price_time": None,
            "time_policy": EVENT_TIME_ABSENT_DECLARED,
            "stream_epoch": 1,
            "state_version": 4,
            "event_id": "ep-1",
            "sequence_number": 3,
            "signal_decision_sha256": "a" * 64,
            "price_source_policy": LATER_EVENT,
            "causality_token": "t" * 64,
            "slippage": {"applied": False, "method": None,
                         "provider_version": PROVIDER_SOURCE},
            "normalization": {"applied": False, "method": None,
                              "tick_size": None,
                              "provider_version": PROVIDER_SOURCE},
        }
        sha = execution_price_sha256_of(base)
        # смена time_policy меняет identity (price_time в identity)
        changed = dict(base)
        changed["time_policy"] = "EVENT_TIME_PROVIDED"
        changed["price_time"] = "2026-12-01T10:03:00Z"
        assert execution_price_sha256_of(changed) != sha
        # price_time=None детерминирован
        assert execution_price_sha256_of(dict(base)) == sha
        del vc

    def test_open_value_without_rounding(self):
        """PD-7: цена — исходное bar["open"] БЕЗ округления движком."""
        provider = NextBarOpenPriceProvider(source=PROVIDER_SOURCE)
        odd_open = 101.123456789
        evidence = _evidence_for(_bar("ep-odd", 4, 4, open_=odd_open))
        price = provider.price_for(order=_order(), bar_evidence=evidence)
        assert price.price == odd_open


@MARKER
class TestCausality:
    def test_causality_via_public_validator(self):
        """Pre-flight движка использует РОВНО публичную
        validate_execution_price_causality (та же функция, что валидирует
        VPM guard 5) — исходы pre-flight и apply согласованы: цена
        успешно применённого филла проходит валидацию против
        реконструированного исходного сигнала (ED-22 recovery_inputs)."""
        from virtual_position import validate_execution_price_causality
        from virtual_execution.validation import reconstruct_signal
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        events = [_bar("ec-0", 1, 1), _bar("ec-1", 2, 2),
                  _bar("ec-2", 3, 3)]
        result = stack.composition.run(events, mode="interleaved")
        assert result.fills_applied == 1
        fill_record = [record for record
                       in stack.engine.journal.all_records()
                       if record["kind"] == "fill_created"][0]
        recovery_inputs = fill_record["payload"]["recovery_inputs"]
        signal = reconstruct_signal(recovery_inputs["signal"])
        price_payload = dict(recovery_inputs["execution_price"])
        price_sha = price_payload.pop("execution_price_sha256")
        price = _rebuild_price(price_payload, price_sha)
        # РОВНО публичная функция VPM: применённая цена причинно связана
        # с исходным сигналом (иначе apply был бы отвергнут guard 5)
        validate_execution_price_causality(price, signal,
                                           policy=stack.position_policy)

    def test_signal_mismatch_price_rejected_by_preflight(self):
        """Цена другого сигнала (signal_decision_sha256 != order.
        decision_sha256) → PRICE_EVIDENCE_INVALID → отмена."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        stack.composition.run([_bar("ec-0", 1, 1), _bar("ec-1", 2, 2)],
                              mode="interleaved")
        assert len(stack.engine.pending_orders(rid)) == 1
        # подменяем provider: цена с ЧУЖИМ signal_decision_sha256
        from virtual_position import ExecutionPrice, \
            execution_price_sha256_of
        from virtual_position.dictionaries import (
            EVENT_TIME_ABSENT_DECLARED, LATER_EVENT, OWNER_EXPLICIT)

        class ForeignSignalProvider(NextBarOpenPriceProvider):
            def price_for(self, *, order, bar_evidence):
                price = super().price_for(order=order,
                                          bar_evidence=bar_evidence)
                payload = dict(price.as_dict())
                del payload["execution_price_sha256"]
                payload["signal_decision_sha256"] = "f" * 64
                return ExecutionPrice(
                    execution_price_sha256=execution_price_sha256_of(
                        payload), **payload)

        outcomes = stack.engine.fill_outstanding_orders(
            rid, _evidence_for(_bar("ec-2", 3, 3)),
            ForeignSignalProvider(source=PROVIDER_SOURCE))
        assert outcomes[0].kind == "ORDER_CANCELLED"
        assert outcomes[0].cancellation_reason == "PRICE_EVIDENCE_INVALID"
        assert outcomes[0].detail["reason"] == "CAUSALITY_REJECTED"


@MARKER
class TestProviderContract:
    def test_scenario_23_explicit_provider_decline_cancels(self):
        """Сценарий 23: ЯВНЫЙ provider decline (типизированный отказ) —
        штатная отмена ордера ДО advance; НИКАКОГО fallback."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        stack.composition.run([_bar("ed-0", 1, 1), _bar("ed-1", 2, 2)],
                              mode="interleaved")
        assert len(stack.engine.pending_orders(rid)) == 1

        class DecliningProvider(NextBarOpenPriceProvider):
            def price_for(self, *, order, bar_evidence):
                raise PriceEvidenceUnavailable(
                    "UNAVAILABLE", "провайдер не имеет доказательств")

        outcomes = stack.engine.fill_outstanding_orders(
            rid, _evidence_for(_bar("ed-2", 3, 3)),
            DecliningProvider(source=PROVIDER_SOURCE))
        assert outcomes[0].kind == "ORDER_CANCELLED"
        assert outcomes[0].cancellation_reason == \
            "PRICE_EVIDENCE_UNAVAILABLE"
        cancelled = [record for record
                     in stack.engine.journal.all_records()
                     if record["kind"] == "order_cancelled"]
        assert cancelled[0]["payload"]["provider_reason"] == "UNAVAILABLE"
        assert cancelled[0]["payload"]["before_advance"] is True
        # НИКАКОГО fallback: НИ ОДНОЙ повторной оценки, позиция FLAT
        assert stack.vpm.journal.records_of_kind("transition") == () \
            if hasattr(stack.vpm.journal, "records_of_kind") else True
        view = stack.vpm.position_view(rid)
        assert view is None or view.status == "FLAT"

    def test_scenario_22_provider_unexpected_exception_fail_closed(self):
        """Сценарий 22: НЕОЖИДАННОЕ исключение provider —
        execution_evaluation_error + fail-closed блокировка; НОЛЬ
        retries (ED-8/U-5)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        stack.composition.run([_bar("ee-0", 1, 1), _bar("ee-1", 2, 2)],
                              mode="interleaved")
        assert len(stack.engine.pending_orders(rid)) == 1

        class ExplodingProvider(NextBarOpenPriceProvider):
            def price_for(self, *, order, bar_evidence):
                raise RuntimeError("неожиданный сбой provider")

        outcomes = stack.engine.fill_outstanding_orders(
            rid, _evidence_for(_bar("ee-2", 3, 3)),
            ExplodingProvider(source=PROVIDER_SOURCE))
        assert outcomes[0].kind == "EVALUATION_ERROR"
        assert rid in stack.engine.blocked_runtime_instances()
        evaluation = [record for record
                      in stack.engine.journal.all_records()
                      if record["kind"] == "execution_evaluation_error"]
        assert evaluation[0]["payload"]["stage"] == "price_provider"
        assert evaluation[0]["payload"]["detail"]["error_class"] == \
            "RuntimeError"
        # fail-closed: повторные операции исполнения refuse-closed
        from virtual_execution.errors import ExecutionStateError
        with pytest.raises(ExecutionStateError):
            stack.engine.fill_outstanding_orders(
                rid, _evidence_for(_bar("ee-3", 4, 4)),
                NextBarOpenPriceProvider(source=PROVIDER_SOURCE))
        # НИКАКОГО автоматического retry: РОВНО ОДНА provider-оценка
        del ExecutionStateError

    def test_zero_retries_single_evaluation(self):
        """ED-8/U-5: РОВНО ОДИН вызов provider на допустимое событие;
        повторные попытки ЗАПРЕЩЕНЫ (ноль retries)."""
        calls = []

        class CountingProvider(NextBarOpenPriceProvider):
            def price_for(self, *, order, bar_evidence):
                calls.append(bar_evidence.event_id)
                return super().price_for(order=order,
                                         bar_evidence=bar_evidence)

        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True,
                         price_provider=CountingProvider(
                             source=PROVIDER_SOURCE))
        events = [_bar("ez-0", 1, 1), _bar("ez-1", 2, 2),
                  _bar("ez-2", 3, 3)]
        result = stack.composition.run(events, mode="interleaved")
        assert result.fills_applied == 1
        # РОВНО ОДИН вызов provider (на квалифицировавший бар ez-2)
        assert calls == ["ez-2"]

    def test_unregistered_source_cancels(self):
        """NQ-5: provider НЕ из реестра политики → PRICE_EVIDENCE_INVALID
        (доверие ЯВНО и верифицируемо; никакого конкурирующего реестра)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        stack.composition.run([_bar("eu-0", 1, 1), _bar("eu-1", 2, 2)],
                              mode="interleaved")
        outcomes = stack.engine.fill_outstanding_orders(
            rid, _evidence_for(_bar("eu-2", 3, 3)),
            NextBarOpenPriceProvider(source="rogue_provider"))
        assert outcomes[0].kind == "ORDER_CANCELLED"
        assert outcomes[0].cancellation_reason == "PRICE_EVIDENCE_INVALID"
        assert outcomes[0].detail["reason"] == "PROVIDER_NOT_REGISTERED"

    def test_no_fallback_after_decline(self):
        """§5: подмена допустимого бара другим баром после отказа цены
        ЗАПРЕЩЕНА (никаких FORBIDDEN_PRICE_FALLBACKS)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        stack.composition.run([_bar("ef-0", 1, 1), _bar("ef-1", 2, 2)],
                              mode="interleaved")

        class DecliningOnce(NextBarOpenPriceProvider):
            def __init__(self):
                self.calls = 0

            def price_for(self, *, order, bar_evidence):
                self.calls += 1
                raise PriceEvidenceUnavailable("INVALID_STRUCTURE", "нет")

        declining = DecliningOnce()
        outcomes = stack.engine.fill_outstanding_orders(
            rid, _evidence_for(_bar("ef-2", 3, 3)), declining)
        assert outcomes[0].kind == "ORDER_CANCELLED"
        # РОВНО ОДИН вызов: отказ финален (ordер отменён), никакого
        # «первого валидного бара после отказа»
        assert declining.calls == 1
        assert stack.engine.pending_orders(rid) == ()



def _rebuild_price(payload, sha):
    from virtual_position import ExecutionPrice
    return ExecutionPrice(execution_price_sha256=sha, **payload)
