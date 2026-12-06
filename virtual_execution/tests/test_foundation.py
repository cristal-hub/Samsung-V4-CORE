# virtual_execution/tests/test_foundation.py
# SAMSUNG V4 — STAGE H.7.5 IMPLEMENTATION V1 — GROUP A: FOUNDATION.
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# Покрытие (ТЗ §6 GROUP A): закрытые словари; типизированные ошибки;
# immutable-модели; каноническая сериализация; SHA-256 идентичность;
# проверка обязательных полей; запрет неизвестных enum/status/reason;
# детерминированность. Никаких бизнес-решений исполнения в Foundation.

from __future__ import annotations

import dataclasses

import pytest

import virtual_execution as ve
from virtual_execution import dictionaries as D
from virtual_execution.errors import (
    ExecutionConfigError,
    ExecutionInputError,
    ExecutionStateError,
    ExecutionEvaluationError,
    ExecutionError,
    PriceEvidenceUnavailable,
)
from virtual_execution.identity import (
    fill_sha256_of,
    is_hex64,
    order_sha256_of,
    record_sha256_of,
)
from virtual_execution.models import ExecutionConfig, VirtualFill, VirtualOrder

from stack import PROVIDER_SOURCE, TEST_BAR, make_bar_event  # noqa: E402,F401


MARKER = pytest.mark.h75_impl


# --- закрытые словари -----------------------------------------------------------


@MARKER
class TestClosedDictionaries:
    def test_order_states_are_closed_v1(self):
        assert D.ORDER_STATE_VALUES == ("PENDING", "FILLED", "APPLIED",
                                        "CANCELLED")

    def test_fill_states_are_closed_v1(self):
        assert D.FILL_STATE_VALUES == ("CREATED", "APPLIED", "VOIDED")

    def test_side_dictionary_ratified_ed2(self):
        assert D.ORDER_SIDE_VALUES == ("BUY", "SELL")

    def test_quantity_basis_dictionary_ratified_ed9(self):
        assert D.ORDER_QUANTITY_BASIS_VALUES == (
            "POLICY_FIXED_VALUE", "POLICY_MAPPING",
            "EXIT_REMAINING_POSITION")

    def test_cancellation_reasons_no_eligible_bar_reason_u4(self):
        # PHASE 1.7 (U-4, ратифицировано): причина ELIGIBLE_BAR_NOT_
        # PROCESSED УДАЛЕНА из закрытого словаря до реализации
        assert D.CANCELLATION_REASONS == (
            "RESET", "EXECUTION_WINDOW_EXPIRED",
            "PRICE_EVIDENCE_UNAVAILABLE", "PRICE_EVIDENCE_INVALID")
        assert "ELIGIBLE_BAR_NOT_PROCESSED" not in D.CANCELLATION_REASONS

    def test_record_kinds_exactly_eleven_ed13(self):
        assert len(D.EXECUTION_RECORD_KINDS) == 11
        for kind in ("order_created", "fill_created", "fill_applied",
                     "order_cancelled", "reset_cancelled", "recovery_ack",
                     "order_not_created", "fill_voided",
                     "execution_blocked", "execution_protocol_violation",
                     "execution_evaluation_error"):
            assert kind in D.EXECUTION_RECORD_KINDS

    def test_reason_codes_include_position_view_ratified_ed21(self):
        for reason in ("POSITION_VIEW_UNAVAILABLE", "POSITION_VIEW_STALE",
                       "POSITION_VIEW_AMBIGUOUS", "POSITION_VIEW_INVALID"):
            assert reason in D.EXECUTION_REASON_CODES

    def test_eligible_price_event_kinds_bar_closed_only_ed6(self):
        assert D.ELIGIBLE_PRICE_EVENT_KINDS == ("BAR_CLOSED",)

    def test_journal_sources_exactly_execution(self):
        assert D.EXECUTION_JOURNAL_SOURCES == ("EXECUTION",)


# --- типизированные ошибки -------------------------------------------------------


@MARKER
class TestTypedErrors:
    def test_error_hierarchy_mirrors_downstream_model(self):
        assert issubclass(ExecutionConfigError, ExecutionError)
        assert issubclass(ExecutionInputError, ExecutionError)
        assert issubclass(ExecutionStateError, ExecutionError)
        assert issubclass(ExecutionEvaluationError, ExecutionError)
        assert issubclass(PriceEvidenceUnavailable, ExecutionError)

    def test_price_evidence_unavailable_carries_reason(self):
        refusal = PriceEvidenceUnavailable("INVALID_STRUCTURE", "деталь")
        assert refusal.reason == "INVALID_STRUCTURE"
        assert refusal.detail == "деталь"


# --- immutable-модели и identity --------------------------------------------------


def _order_payload(**overrides):
    payload = {
        "runtime_instance_id": "rti_foundation",
        "execution_run_id": "run_foundation",
        "instrument_id": "inst_x",
        "decision_sha256": "a" * 64,
        "signal_sha256": "b" * 64,
        "verdict_sha256": "c" * 64,
        "stream_epoch": 1,
        "state_version_after": 2,
        "event_id": "evt_foundation",
        "event_type": "BAR_CLOSED",
        "sequence_number": 3,
        "signal_kind": "ENTRY_SIGNAL",
        "side": "BUY",
        "quantity": 10.0,
        "quantity_basis": "POLICY_FIXED_VALUE",
        "order_policy_version": "policy_v1",
        "execution_config_sha256": "d" * 64,
        "created_event_binding": {"event_id": "evt_foundation",
                                  "stream_epoch": 1,
                                  "state_version_after": 2},
        "eligible_bar_binding": {"event_kind": "BAR_CLOSED",
                                 "stream_epoch": 1,
                                 "after_sequence_number": 3},
        "state": "PENDING",
    }
    payload.update(overrides)
    return payload


@MARKER
class TestVirtualOrderModel:
    def test_order_is_frozen_and_identity_computed(self):
        order = VirtualOrder(**_order_payload())
        assert dataclasses.is_dataclass(order)
        with pytest.raises(dataclasses.FrozenInstanceError):
            order.quantity = 999.0
        assert is_hex64(order.order_sha256)
        assert order.order_sha256 == order_sha256_of(order.identity_dict())

    def test_identity_deterministic_across_construction(self):
        first = VirtualOrder(**_order_payload())
        second = VirtualOrder(**_order_payload())
        assert first.order_sha256 == second.order_sha256

    def test_content_difference_changes_identity(self):
        base = VirtualOrder(**_order_payload())
        other = VirtualOrder(**_order_payload(quantity=11.0))
        assert base.order_sha256 != other.order_sha256

    def test_state_not_in_identity_transition_preserves_sha(self):
        order = VirtualOrder(**_order_payload())
        filled = order.with_state("FILLED")
        assert filled.state == "FILLED"
        assert filled.order_sha256 == order.order_sha256

    def test_unknown_side_rejected_fail_closed(self):
        with pytest.raises(ExecutionInputError):
            VirtualOrder(**_order_payload(side="MODIFY"))

    def test_unknown_signal_kind_rejected(self):
        with pytest.raises(ExecutionInputError):
            VirtualOrder(**_order_payload(signal_kind="SCALP_SIGNAL"))

    def test_unknown_state_rejected(self):
        with pytest.raises(ExecutionInputError):
            VirtualOrder(**_order_payload(state="EXPIRED"))

    def test_unknown_quantity_basis_rejected(self):
        with pytest.raises(ExecutionInputError):
            VirtualOrder(**_order_payload(quantity_basis="PARTIAL"))

    def test_non_hex64_lineage_rejected(self):
        with pytest.raises(ExecutionInputError):
            VirtualOrder(**_order_payload(decision_sha256="zzz"))

    def test_non_positive_quantity_rejected(self):
        with pytest.raises(ExecutionInputError):
            VirtualOrder(**_order_payload(quantity=0.0))
        with pytest.raises(ExecutionInputError):
            VirtualOrder(**_order_payload(quantity=-3.0))
        with pytest.raises(ExecutionInputError):
            VirtualOrder(**_order_payload(quantity=float("nan")))

    def test_binding_shape_enforced(self):
        with pytest.raises(ExecutionInputError):
            VirtualOrder(**_order_payload(
                created_event_binding={"event_id": "x"}))
        with pytest.raises(ExecutionInputError):
            VirtualOrder(**_order_payload(
                eligible_bar_binding={"event_kind": "BAR_CLOSED",
                                      "stream_epoch": 1,
                                      "after_sequence_number": 99}))
        with pytest.raises(ExecutionInputError):
            VirtualOrder(**_order_payload(
                eligible_bar_binding={"event_kind": "MARKET_DATA_UPDATE",
                                      "stream_epoch": 1,
                                      "after_sequence_number": 3}))

    def test_tampered_sha_rejected(self):
        with pytest.raises(ExecutionInputError):
            VirtualOrder(**_order_payload(order_sha256="f" * 64))

    def test_as_dict_json_safe_roundtrip(self):
        import json
        order = VirtualOrder(**_order_payload())
        restored = json.loads(json.dumps(order.as_dict()))
        assert restored["order_sha256"] == order.order_sha256


@MARKER
class TestVirtualFillModel:
    def _price(self):
        from virtual_position import ExecutionPrice, execution_price_sha256_of
        from virtual_position.dictionaries import (
            EVENT_TIME_ABSENT_DECLARED, LATER_EVENT, OWNER_EXPLICIT)
        payload = {
            "price": 101.5,
            "price_basis": OWNER_EXPLICIT,
            "source": PROVIDER_SOURCE,
            "price_time": None,
            "time_policy": EVENT_TIME_ABSENT_DECLARED,
            "stream_epoch": 1,
            "state_version": 4,
            "event_id": "evt_fill",
            "sequence_number": 4,
            "signal_decision_sha256": "a" * 64,
            "price_source_policy": LATER_EVENT,
            "causality_token": "t" * 64,
            "slippage": {"applied": False, "method": None,
                         "provider_version": PROVIDER_SOURCE},
            "normalization": {"applied": False, "method": None,
                              "tick_size": None,
                              "provider_version": PROVIDER_SOURCE},
        }
        return ExecutionPrice(
            execution_price_sha256=execution_price_sha256_of(payload),
            **payload)

    def test_fill_identity_includes_price_sha(self):
        fill = VirtualFill(
            order_sha256="e" * 64, quantity=10.0,
            execution_price=self._price(),
            execution_config_sha256="d" * 64,
            runtime_instance_id="rti_foundation",
            decision_sha256="a" * 64)
        assert is_hex64(fill.fill_sha256)
        assert fill.fill_sha256 == fill_sha256_of({
            "order_sha256": "e" * 64,
            "quantity": 10.0,
            "execution_price_sha256":
                fill.execution_price.execution_price_sha256,
            "execution_config_sha256": "d" * 64,
        })

    def test_applied_without_transition_binding_impossible(self):
        with pytest.raises(ExecutionInputError):
            VirtualFill(
                order_sha256="e" * 64, quantity=10.0,
                execution_price=self._price(),
                execution_config_sha256="d" * 64,
                runtime_instance_id="rti_foundation",
                decision_sha256="a" * 64,
                state="APPLIED")

    def test_transition_binding_only_at_applied(self):
        with pytest.raises(ExecutionInputError):
            VirtualFill(
                order_sha256="e" * 64, quantity=10.0,
                execution_price=self._price(),
                execution_config_sha256="d" * 64,
                runtime_instance_id="rti_foundation",
                decision_sha256="a" * 64,
                state="CREATED", transition_binding={"x": 1})

    def test_non_execution_price_type_rejected(self):
        with pytest.raises(ExecutionInputError):
            VirtualFill(
                order_sha256="e" * 64, quantity=10.0,
                execution_price={"price": 101.5},   # не принятый тип
                execution_config_sha256="d" * 64,
                runtime_instance_id="rti_foundation",
                decision_sha256="a" * 64)


@MARKER
class TestExecutionConfig:
    def test_default_disabled_fail_closed(self):
        config = ExecutionConfig(
            execution_policy_version="v1")
        assert config.execution_enabled is False

    def test_explicit_enable_only_via_configuration(self):
        config = ExecutionConfig(execution_policy_version="v1",
                                 execution_enabled=True)
        assert config.execution_enabled is True

    def test_config_frozen(self):
        config = ExecutionConfig(execution_policy_version="v1")
        with pytest.raises(dataclasses.FrozenInstanceError):
            config.execution_enabled = True

    def test_price_event_kinds_fixed_ed6(self):
        with pytest.raises(ExecutionConfigError):
            ExecutionConfig(execution_policy_version="v1",
                            price_event_kinds=("BAR_CLOSED", "TICK"))

    def test_identity_sha_changes_with_flag(self):
        disabled = ExecutionConfig(execution_policy_version="v1")
        enabled = ExecutionConfig(execution_policy_version="v1",
                                  execution_enabled=True)
        assert disabled.execution_config_sha256 != \
            enabled.execution_config_sha256
        assert is_hex64(disabled.execution_config_sha256)

    def test_identity_deterministic(self):
        first = ExecutionConfig(execution_policy_version="v1",
                                execution_enabled=True)
        second = ExecutionConfig(execution_policy_version="v1",
                                 execution_enabled=True)
        assert first.execution_config_sha256 == \
            second.execution_config_sha256


# --- identity-функции ------------------------------------------------------------


@MARKER
class TestIdentityFunctions:
    def test_record_sha_excludes_processing_timestamp(self):
        record = {
            "record_index": 0,
            "kind": "order_created",
            "source": "EXECUTION",
            "runtime_instance_id": "rti_foundation",
            "event_time": None,
            "payload": {"x": 1},
        }
        sha = record_sha256_of(record)
        decorated = dict(record)
        decorated["processing_timestamp"] = "2026-12-06T00:00:00Z"
        assert record_sha256_of(decorated) == sha

    def test_is_hex64(self):
        assert is_hex64("a" * 64)
        assert not is_hex64("A" * 64)
        assert not is_hex64("a" * 63)
        assert not is_hex64(None)

    def test_order_identity_payload_requires_all_fields(self):
        import copy
        payload = _order_payload()
        payload.pop("state")
        full = order_sha256_of(payload)
        broken = copy.deepcopy(payload)
        broken.pop("quantity")
        with pytest.raises(KeyError):
            order_sha256_of(broken)
        assert is_hex64(full)
