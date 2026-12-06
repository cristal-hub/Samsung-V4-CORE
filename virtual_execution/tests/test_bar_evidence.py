# virtual_execution/tests/test_bar_evidence.py
# SAMSUNG V4 — STAGE H.7.5 IMPLEMENTATION V1 — GROUP C: BAR EVIDENCE
# (ED-23; EXECUTION_PRICE_POLICY §1.4).
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# Покрытие (UT-I ROADMAP): полный payload / чужой payload / пропущенный
# open / чужая эпоха / голый anchor; BarEvidence — иммутабельный handoff
# glue→provider; Verification provider'а (все шаги обязательны).

from __future__ import annotations

import pytest

from virtual_execution.errors import ExecutionInputError, \
    PriceEvidenceUnavailable
from virtual_execution.models import VirtualOrder
from virtual_execution.pricing import BarEvidence, NextBarOpenPriceProvider

from stack import INSTRUMENT_X, PROVIDER_SOURCE

MARKER = pytest.mark.h75_impl


def _full_bar():
    return {"open": 101.5, "high": 102.5, "low": 100.5, "close": 102.0,
            "volume": 12.0}


def _evidence(**overrides):
    payload = dict(
        event_id="be-1", event_type="BAR_CLOSED",
        instrument_id=INSTRUMENT_X, execution_run_id="run_foundation",
        stream_epoch=1, sequence_number=4,
        event_time="2026-12-01T10:03:00Z",
        source="h75_impl_fixture_source",
        state_version_after=5, bar=_full_bar())
    payload.update(overrides)
    return BarEvidence(**payload)


def _order(**overrides):
    from test_foundation import _order_payload
    payload = _order_payload()
    payload.update(overrides)
    return VirtualOrder(**payload)


@MARKER
class TestBarEvidenceStructure:
    def test_full_payload_accepted_frozen(self):
        evidence = _evidence()
        assert evidence.bar["open"] == 101.5
        with pytest.raises(Exception):
            evidence.bar["open"] = 0.0   # frozen
        payload = evidence.as_dict()
        assert set(payload["bar"].keys()) == \
            {"open", "high", "low", "close", "volume"}

    def test_bar_keys_exactly_ohlc(self):
        with pytest.raises(ExecutionInputError):
            _evidence(bar={"open": 1.0, "high": 2.0, "low": 0.5,
                           "close": 1.5})   # volume отсутствует
        with pytest.raises(ExecutionInputError):
            _evidence(bar={"open": 1.0, "high": 2.0, "low": 0.5,
                           "close": 1.5, "volume": 1.0,
                           "extra": 9.0})

    def test_missing_open_rejected(self):
        bar = _full_bar()
        del bar["open"]
        with pytest.raises(ExecutionInputError):
            _evidence(bar=bar)

    def test_non_positive_ohlc_rejected(self):
        with pytest.raises(ExecutionInputError):
            _evidence(bar={**_full_bar(), "open": 0.0})
        with pytest.raises(ExecutionInputError):
            _evidence(bar={**_full_bar(), "close": -1.0})

    def test_ohlc_geometry_enforced(self):
        with pytest.raises(ExecutionInputError):
            _evidence(bar={"open": 105.0, "high": 102.0, "low": 100.5,
                           "close": 102.0, "volume": 12.0})
        with pytest.raises(ExecutionInputError):
            _evidence(bar={"open": 101.5, "high": 102.5, "low": 102.0,
                           "close": 100.0, "volume": 12.0})

    def test_negative_volume_rejected(self):
        with pytest.raises(ExecutionInputError):
            _evidence(bar={**_full_bar(), "volume": -1.0})

    def test_state_version_after_none_forbidden(self):
        with pytest.raises(ExecutionInputError):
            _evidence(state_version_after=None)

    def test_state_version_after_type_checked(self):
        with pytest.raises(ExecutionInputError):
            _evidence(state_version_after="4")
        with pytest.raises(ExecutionInputError):
            _evidence(state_version_after=True)


@MARKER
class TestProviderVerification:
    def test_valid_evidence_produces_price_at_open(self):
        provider = NextBarOpenPriceProvider(source=PROVIDER_SOURCE)
        order = _order()
        price = provider.price_for(order=order, bar_evidence=_evidence())
        # цена РОВНО bar["open"] без округления (PD-7)
        assert price.price == 101.5
        assert price.price_basis == "OWNER_EXPLICIT"
        assert price.price_source_policy == "LATER_EVENT"
        assert price.price_time is None
        assert price.time_policy == "EVENT_TIME_ABSENT_DECLARED"
        assert price.signal_decision_sha256 == order.decision_sha256
        assert price.event_id == "be-1"
        assert price.sequence_number == 4
        assert price.stream_epoch == 1
        assert price.state_version == 5
        # high/low/close/volume НЕ копируются в доказательства
        payload = price.as_dict()
        assert "high" not in payload and "low" not in payload \
            and "close" not in payload and "volume" not in payload

    def test_non_bar_event_rejected_invalid_anchors(self):
        provider = NextBarOpenPriceProvider(source=PROVIDER_SOURCE)
        with pytest.raises(PriceEvidenceUnavailable) as excinfo:
            provider.price_for(order=_order(),
                               bar_evidence=_evidence(
                                   event_type="MARKET_DATA_UPDATE"))
        assert excinfo.value.reason == "INVALID_ANCHORS"

    def test_foreign_epoch_rejected(self):
        provider = NextBarOpenPriceProvider(source=PROVIDER_SOURCE)
        with pytest.raises(PriceEvidenceUnavailable) as excinfo:
            provider.price_for(order=_order(),
                               bar_evidence=_evidence(stream_epoch=2))
        assert excinfo.value.reason == "INVALID_ANCHORS"

    def test_sequence_not_after_signal_rejected(self):
        provider = NextBarOpenPriceProvider(source=PROVIDER_SOURCE)
        # seq == after_sequence_number (НЕ строго после сигнала)
        with pytest.raises(PriceEvidenceUnavailable) as excinfo:
            provider.price_for(order=_order(),
                               bar_evidence=_evidence(sequence_number=3))
        assert excinfo.value.reason == "INVALID_ANCHORS"
        # seq ДО сигнала
        with pytest.raises(PriceEvidenceUnavailable) as excinfo:
            provider.price_for(order=_order(),
                               bar_evidence=_evidence(sequence_number=2))
        assert excinfo.value.reason == "INVALID_ANCHORS"

    def test_foreign_instrument_rejected(self):
        provider = NextBarOpenPriceProvider(source=PROVIDER_SOURCE)
        with pytest.raises(PriceEvidenceUnavailable) as excinfo:
            provider.price_for(order=_order(),
                               bar_evidence=_evidence(
                                   instrument_id="inst_other"))
        assert excinfo.value.reason == "INVALID_ANCHORS"

    def test_foreign_run_rejected(self):
        provider = NextBarOpenPriceProvider(source=PROVIDER_SOURCE)
        with pytest.raises(PriceEvidenceUnavailable):
            provider.price_for(order=_order(),
                               bar_evidence=_evidence(
                                   execution_run_id="run_other"))

    def test_causality_token_deterministic_and_scoped(self):
        import validators.canonical as vc
        provider = NextBarOpenPriceProvider(source=PROVIDER_SOURCE)
        order = _order()
        first = provider.price_for(order=order, bar_evidence=_evidence())
        second = provider.price_for(order=order, bar_evidence=_evidence())
        assert first.causality_token == second.causality_token
        # токен детерминирован якорями события; переиспользование между
        # ордерами исключено (вход signal_decision_sha256 в payload
        # цены различает ордера)
        other_order = _order(decision_sha256="b" * 64,
                             signal_sha256="c" * 64)
        other = provider.price_for(order=other_order,
                                   bar_evidence=_evidence())
        assert other.signal_decision_sha256 == "b" * 64

    def test_unregistered_provider_source_rejected_downstream(self):
        """NQ-5: source обязан состоять в реестре доверенных источников
        политики; незарегистрированный provider → pre-flight отказ цены
        (PRICE_EVIDENCE_INVALID) — проверяется в test_execution_price."""
        provider = NextBarOpenPriceProvider(source="unregistered_source")
        price = provider.price_for(order=_order(),
                                   bar_evidence=_evidence())
        assert price.source == "unregistered_source"   # сборка возможна;
        # допуск на pre-flight движка решает реестр политики (см.
        # test_execution_price.py::test_unregistered_source_cancels)
