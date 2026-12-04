# virtual_position/tests/vpm_test_helpers.py
# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION. Тестовые фабрики VPM.
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.
#
# Fixture-политика (наследуется от H.6/H.7.0/H.7.1/H.7.2.5, [ПРИНЯТО]):
# DC-5 SignalRecord строится ТОЛЬКО принятой цепочкой фабрик
# (h6_test_fixtures → h7_test_fixtures → h71_test_fixtures); DC-6
# RiskVerdict — самоверифицируемый ПУБЛИЧНЫЙ dataclass Risk Gate
# (конструирование напрямую легально: identity верифицируется
# конструктором); ExecutionPrice/ReferencePrice — публичные frozen
# dataclass VP-5/VP-6 (identity верифицируется конструктором). Никакой
# торговой логики; virtual_position не изменяется.

from __future__ import annotations

import hashlib
from typing import Mapping, Optional

import risk_gate as rg
import virtual_position as vp

from risk_gate.verdict import RiskVerdict
from validators.canonical import canonical_sha256
from validators.immutability import jsonable_copy

PROVIDER = "vpm_test_provider"
POLICY_VERSION = "vpm_impl_policy_v1"
INSTRUMENT_DEFAULT = "sber"


def make_policy(*, direction_map: Optional[Mapping] = None,
                qty: float = 10.0,
                direction_mode: str = "OWNER_MAPPING",
                quantity_mode: str = "OWNER_FIXED_VALUE",
                quantity_map: Optional[Mapping] = None,
                entry_fee: float = 2.0, exit_fee: float = 3.0,
                tick_size: Optional[float] = None,
                price_precision: Optional[int] = None,
                providers=(PROVIDER,),
                instrument=INSTRUMENT_DEFAULT) \
        -> vp.PositionOperationPolicy:
    """PositionOperationPolicy (VP-2) с явными данными владельца
    (все обязательные поля; PD-8: обе fees-суммы; NQ-5: provider_versions)."""
    direction_map = dict(direction_map) if direction_map is not None \
        else {instrument: "LONG"}
    q_map = dict(quantity_map) if quantity_map is not None else {}
    return vp.build_policy(
        position_policy_version=POLICY_VERSION,
        direction_policy={"mode": direction_mode,
                          "mappings": direction_map,
                          "direction_policy_version": "dir_v1"},
        quantity_policy={"mode": quantity_mode,
                         "fixed_value": (qty if quantity_mode ==
                                         "OWNER_FIXED_VALUE" else None),
                         "mappings": q_map,
                         "quantity_policy_version": "qty_v1"},
        price_policy={"basis": "OWNER_EXPLICIT",
                      "provider_versions": list(providers),
                      "price_policy_version": "price_v1"},
        precision_policy={"rounding": "NONE", "tick_size": tick_size,
                          "price_precision": price_precision,
                          "precision_policy_version": "prec_v1"},
        fees_policy={"mode": "PER_TRANSITION_AMOUNT",
                     "entry_fee_amount": entry_fee,
                     "exit_fee_amount": exit_fee,
                     "fee_policy_version": "fees_v1"},
        units_policy={"quantity_unit": "shares", "price_currency": "USD",
                      "value_unit": "USD", "units_policy_version": "u_v1"},
        open_position_policy={"mode": "ENTRY_IGNORED_POSITION_OPEN"},
        reset_clearing_policy={"mode": "WITHOUT_REALIZATION"},
        valuation_policy={"exposure_basis": "MARK_PRICE",
                          "scope": "RUNTIME_INSTANCE",
                          "flat_exposure": "ZERO_WHEN_CONFIRMED"},
        period_policy={"period": "STREAM_EPOCH",
                       "streak_rules": {"LOSS": "INCREMENT",
                                        "WIN": "RESET_TO_ZERO",
                                        "BREAKEVEN": "UNCHANGED",
                                        "RESET_CLEARING": "UNCHANGED"}})


def make_verdict(signal, *, allowed: bool = True,
                 status: Optional[str] = None, reason: Optional[str] = None,
                 policy_version: str = "vpm_test_profile_v1",
                 policy_sha: Optional[str] = None,
                 context_sha: Optional[str] = None,
                 triggered=(), not_evaluated=()) -> RiskVerdict:
    """DC-6 RiskVerdict, согласованный с DC-5 (самоверифицируемый;
    §2.3 правила соблюдаются фабрикой)."""
    if policy_sha is None:
        policy_sha = hashlib.sha256(b"vpm-test-profile").hexdigest()
    if allowed:
        status = status or rg.VERDICT_PERMITTED
        reason = reason or rg.RISK_ALLOWED
        complete = True
    else:
        status = status or rg.VERDICT_BLOCKED
        reason = reason or rg.RISK_LIMIT_EXCEEDED
        complete = False
    if signal.signal_kind == "EXIT_SIGNAL":
        not_applicable = tuple(sorted(rg.RISK_CONSTRAINT_GROUPS))
        triggered, not_evaluated = (), ()
    else:
        not_applicable = ()
    fields = {
        "signal_sha256": signal.signal_sha256,
        "decision_sha256": signal.decision_sha256,
        "decision_config_sha256": signal.decision_config_sha256,
        "runtime_instance_id": signal.runtime_instance_id,
        "execution_run_id": signal.execution_run_id,
        "instrument_id": signal.instrument_id,
        "event_id": signal.event_id,
        "event_type": signal.event_type,
        "sequence_number": signal.sequence_number,
        "stream_epoch": signal.stream_epoch,
        "state_version_after": signal.state_version_after,
        "signal_kind": signal.signal_kind,
        "risk_policy_version": policy_version,
        "risk_policy_sha256": policy_sha,
        "risk_context_sha256": context_sha,
        "verdict_status": status,
        "allowed": bool(allowed),
        "reason_code": reason,
        "triggered_constraints": tuple(triggered),
        "not_evaluated_groups": tuple(not_evaluated),
        "not_applicable_groups": not_applicable,
        "evaluation_complete": complete,
    }
    sha = canonical_sha256({key: jsonable_copy(value)
                            for key, value in fields.items()})
    return RiskVerdict(verdict_sha256=sha, **fields)


def make_exec_price(signal, *, price: float = 100.0, source: str = PROVIDER,
                    state_version: Optional[int] = None,
                    price_source_policy: str = "SAME_EVENT_LATER_POINT",
                    event_id: Optional[str] = None,
                    sequence_number: Optional[int] = None,
                    price_time: Optional[str] = "2026-12-03T10:00:00Z",
                    time_policy: str = "EVENT_TIME_PROVIDED",
                    slippage=None, normalization=None) \
        -> vp.ExecutionPrice:
    """VP-5 ExecutionPrice с корректной причинностью по якорям сигнала
    (SAME_EVENT_LATER_POINT по умолчанию)."""
    if state_version is None:
        state_version = signal.state_version_after
    if event_id is None:
        event_id = signal.event_id
    if sequence_number is None:
        sequence_number = signal.sequence_number
    payload = {
        "price": float(price),
        "price_basis": "OWNER_EXPLICIT",
        "source": source,
        "price_time": price_time,
        "time_policy": time_policy,
        "stream_epoch": signal.stream_epoch,
        "state_version": state_version,
        "event_id": event_id,
        "sequence_number": sequence_number,
        "signal_decision_sha256": signal.decision_sha256,
        "price_source_policy": price_source_policy,
        "causality_token": canonical_sha256(
            {"provider_version": source, "event_id": event_id,
             "sequence_number": sequence_number,
             "state_version": state_version}),
        "slippage": slippage,
        "normalization": normalization,
    }
    sha = vp.execution_price_sha256_of(payload)
    return vp.ExecutionPrice(execution_price_sha256=sha, **payload)


def make_mark(price: float = 100.0, *, epoch: int = 1,
              state_version: int = 2, source: str = PROVIDER) \
        -> vp.ReferencePrice:
    """VP-6 ReferencePrice (mark для снимков)."""
    payload = {"price": float(price), "source": source,
               "stream_epoch": epoch, "state_version": state_version}
    sha = vp.reference_price_sha256_of(payload)
    return vp.ReferencePrice(reference_price_sha256=sha, **payload)


def make_slot_identity(tag: str = "vpm-implementation"):
    import virtual_position as _vp
    return _vp.SlotIdentity(
        definition_sha256=hashlib.sha256(
            f"{tag}-definition".encode()).hexdigest(),
        profile_hash=hashlib.sha256(
            f"{tag}-profile".encode()).hexdigest())


def make_manager(policy, *, journal=None, slots=None):
    """Тестовая фабрика VPM (H7.3.1): конструирование с публичной
    сигнатурой РОВНО по PUBLIC_API_AND_DEPENDENCIES §3 (параметр `slots`
    НЕ утверждён и отсутствует); slot-identity регистрируются ВНУТРЕННИМ
    механизмом `manager._register_slot_identity` — настройка слотов
    остаётся внутренней деталью реализации (ТЗ H7.3.1 §3.2), тесты
    проверяют именно утверждённый публичный контракт."""
    manager = vp.VirtualPositionManager(policy=policy, journal=journal)
    if slots:
        for rid, identity in slots.items():
            manager._register_slot_identity(rid, identity)
    return manager


def reader_reset(entry_env, *, event_id: str, sequence_number: int,
                 anchor_version: int):
    """Reader-side RESET (plumbing тестов): floor эпохи Reader'а
    смещается на stream_epoch_after; принято только для подготовки
    DC-5 заданной эпохи в тестах якорной модели."""
    import h6_test_fixtures as _h6f
    reset_event = _h6f.make_reset_event(event_id,
                                        sequence_number=sequence_number)
    _h7f_feed()(entry_env, reset_event, kind="reset",
                state_version_after=anchor_version)


def interpret_signal(entry_env, *, event_id: str, sequence_number: int,
                     state_version_after: int, stream_epoch: int = 1):
    """DC-5 SignalRecord из bar-события заданной эпохи (принятая
    фабрика; reader floor обязан допускать эпоху — reader_reset
    выполняется вызывающим кодом)."""
    import h6_test_fixtures as _h6f
    event = _h6f.make_bar_event(event_id, sequence_number=sequence_number,
                                stream_epoch=stream_epoch)
    step = _h71f_interpret()(entry_env, event,
                             state_version_after=state_version_after)
    return step.signal


def _h7f_feed():
    import h7_test_fixtures as _h7f
    return _h7f.feed


def _h71f_interpret():
    import h71_test_fixtures as _h71f
    return _h71f.interpret


def exit_signal(exit_env, *, event_id: str, sequence_number: int,
                state_version_after: int, stream_epoch: int = 1,
                fired: bool = True):
    """DC-5 EXIT_SIGNAL из exit-среды (принятая фабрика H.6/H.7.0/H.7.1)
    с ЯВНЫМ state_version_after (advance-first якорь)."""
    import h6_test_fixtures as _h6f
    event = _h6f.make_bar_event(event_id, sequence_number=sequence_number,
                                stream_epoch=stream_epoch)
    outputs = dict(EXIT_BASE_OUTPUTS)
    outputs["exit_stop"] = {"stop_level_decl": bool(fired)}
    decision_input = _h6f.unit_input(
        exit_env.engine, event, outputs,
        runtime_instance_id=exit_env.runtime_instance_id,
        instrument_id=exit_env.instrument_id,
        execution_run_id=exit_env.execution_run_id,
        state_version_after=state_version_after)
    result = exit_env.engine.decide(decision_input)
    items = exit_env.reader.consume(event=event,
                                    outcome=decision_input.outcome,
                                    result=result,
                                    engine=exit_env.engine)
    return exit_env.interpreter.interpret(items[0])


EXIT_BASE_OUTPUTS = {
    "const_value": {"value": 5.0},
    "counter": {"count": 3, "linear_value": 7.0},
    "price_delta": {"delta": 0.5},
    "exit_stop": {"stop_level_decl": True},
}


