# virtual_execution/models.py
# SAMSUNG V4 — STAGE H.7.5 IMPLEMENTATION V1 (GROUP A/B/G — MODELS).
# Immutable-модели слоя исполнения (ARCHITECTURE_H7_5 §4; ED-2/ED-9/
# ED-18/ED-21/ED-23; DC-8 конкретизация).
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# ПРАВИЛА:
#   * все модели — frozen (immutable); все поля JSON-безопасны
#     (ARCHITECTURE §4.2);
#   * identity (order_sha256/fill_sha256) вычисляется при конструировании
#     и верифицируется (fail-closed; §4.4); state НЕ входит в identity
#     ордера (§4.4 identity-payload) — переход состояния создаёт новый
#     frozen экземпляр с тем же order_sha256;
#   * время: объекты НЕ содержат вычисляемых меток (V-9=B; §4.2);
#   * никаких бизнес-решений исполнения в Foundation (ТЗ §6 GROUP A).
#
# Только stdlib + принятые публичные типы upstream (ED-19 whitelist).

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping, Optional, Tuple

from virtual_position import ExecutionPrice, PositionTransition
from signal_interpretation import SignalRecord
from risk_gate import RiskVerdict

from . import dictionaries as D
from .errors import ExecutionConfigError, ExecutionInputError
from .identity import (
    fill_sha256_of,
    is_hex64,
    order_sha256_of,
)
from .validation import (
    require_closed_value,
    require_hex64,
    require_int,
    require_mapping,
    require_non_empty_str,
    require_positive_finite_float,
)


def _frozen_mapping(payload: Mapping) -> Mapping:
    """Иммутабельная JSON-безопасная форма Mapping-поля (deep-frozen;
    прецедент frozen Mapping-полей ARCHITECTURE §4.2)."""
    return MappingProxyType(dict(payload))


# --- GROUP B: ExecutionConfig (ED-18; ARCHITECTURE §2) --------------------------


@dataclass(frozen=True)
class ExecutionConfig:
    """Immutable конфигурация слоя исполнения (ED-18/U-7 — РАТИФИЦИРОВАНО
    PHASE 1.7).

    Обязательные свойства (ТЗ §6 GROUP B):
      * execution_enabled по умолчанию False;
      * включение возможно ТОЛЬКО явной конфигурацией composition root
        (никаких environment variables / Telegram toggles / скрытого
        runtime-разрешения — U-7);
      * конфигурация неизменна в рамках экземпляра движка (frozen);
      * identity — execution_config_sha256 = canonical_sha256(payload
        без самого поля; N-22-зеркало [ФАКТ DATA_CONTRACTS_H7_4 §7]);
      * price_event_kinds v1 — РОВНО {BAR_CLOSED} (ED-6);
      * смена config identity при непустом ExecutionJournal ЗАПРЕЩЕНА
        (проверка выполняется движком при recover()-replay: каждая
        order_created запись обязана нести РОВНО config_sha256 движка).
    """

    execution_policy_version: str
    execution_enabled: bool = False
    price_event_kinds: Tuple[str, ...] = ("BAR_CLOSED",)

    def __post_init__(self) -> None:
        require_non_empty_str(self.execution_policy_version,
                              "ExecutionConfig.execution_policy_version")
        if not isinstance(self.execution_enabled, bool):
            raise ExecutionConfigError(
                "ExecutionConfig.execution_enabled: ожидается bool; "
                f"получено {type(self.execution_enabled).__name__}")
        kinds = tuple(self.price_event_kinds)
        if kinds != tuple(D.ELIGIBLE_PRICE_EVENT_KINDS):
            raise ExecutionConfigError(
                "ExecutionConfig.price_event_kinds: v1 — РОВНО "
                f"{list(D.ELIGIBLE_PRICE_EVENT_KINDS)} (ED-6); получено "
                f"{list(kinds)}")

    @property
    def execution_config_sha256(self) -> str:
        """Identity конфигурации (canonical payload без самого поля;
        N-22-зеркало)."""
        from validators.canonical import canonical_sha256
        return canonical_sha256({
            "execution_policy_version": self.execution_policy_version,
            "execution_enabled": self.execution_enabled,
            "price_event_kinds": list(self.price_event_kinds),
        })

    def as_dict(self) -> Mapping:
        return {
            "execution_policy_version": self.execution_policy_version,
            "execution_enabled": self.execution_enabled,
            "price_event_kinds": list(self.price_event_kinds),
            "execution_config_sha256": self.execution_config_sha256,
        }


# --- GROUP A/D: VirtualOrder (ARCHITECTURE §4.2; DC-8) --------------------------


@dataclass(frozen=True)
class VirtualOrder:
    """VirtualOrder — DC-8 конкретизация (frozen; все поля
    JSON-безопасны; §4.2).

    identity (order_sha256) вычисляется при конструировании из
    ORDER_IDENTITY_FIELDS и верифицируется; state НЕ входит в identity —
    переход состояния создаёт новый frozen экземпляр с тем же
    order_sha256 (реестр движка хранит текущую форму)."""

    runtime_instance_id: str
    execution_run_id: str
    instrument_id: str
    decision_sha256: str
    signal_sha256: str
    verdict_sha256: str
    stream_epoch: int
    state_version_after: int
    event_id: str
    event_type: str
    sequence_number: int
    signal_kind: str
    side: str
    quantity: float
    quantity_basis: str
    order_policy_version: str
    execution_config_sha256: str
    created_event_binding: Mapping
    eligible_bar_binding: Mapping
    state: str = D.ORDER_STATE_VALUES[0]
    order_sha256: str = ""

    def __post_init__(self) -> None:
        # --- обязательные поля (fail-closed; §4.2) -----------------------
        require_non_empty_str(self.runtime_instance_id,
                              "VirtualOrder.runtime_instance_id")
        require_non_empty_str(self.execution_run_id,
                              "VirtualOrder.execution_run_id")
        require_non_empty_str(self.instrument_id,
                              "VirtualOrder.instrument_id")
        require_hex64(self.decision_sha256, "VirtualOrder.decision_sha256")
        require_hex64(self.signal_sha256, "VirtualOrder.signal_sha256")
        require_hex64(self.verdict_sha256, "VirtualOrder.verdict_sha256")
        require_int(self.stream_epoch, "VirtualOrder.stream_epoch",
                    minimum=1)
        require_int(self.state_version_after,
                    "VirtualOrder.state_version_after", minimum=1)
        require_non_empty_str(self.event_id, "VirtualOrder.event_id")
        require_non_empty_str(self.event_type, "VirtualOrder.event_type")
        require_int(self.sequence_number, "VirtualOrder.sequence_number",
                    minimum=1)
        require_closed_value(self.signal_kind, "VirtualOrder.signal_kind",
                             D.ROUTABLE_SIGNAL_KINDS)
        require_closed_value(self.side, "VirtualOrder.side",
                             D.ORDER_SIDE_VALUES)
        require_positive_finite_float(self.quantity, "VirtualOrder.quantity")
        require_closed_value(self.quantity_basis,
                             "VirtualOrder.quantity_basis",
                             D.ORDER_QUANTITY_BASIS_VALUES)
        require_non_empty_str(self.order_policy_version,
                              "VirtualOrder.order_policy_version")
        require_hex64(self.execution_config_sha256,
                      "VirtualOrder.execution_config_sha256")
        require_mapping(self.created_event_binding,
                        "VirtualOrder.created_event_binding")
        require_mapping(self.eligible_bar_binding,
                        "VirtualOrder.eligible_bar_binding")
        require_closed_value(self.state, "VirtualOrder.state",
                             D.ORDER_STATE_VALUES)
        # --- binding-формы (DC-8; ED-6) ----------------------------------
        if tuple(sorted(self.created_event_binding.keys())) != \
                ("event_id", "state_version_after", "stream_epoch"):
            raise ExecutionInputError(
                "VirtualOrder.created_event_binding: ключи РОВНО "
                "{event_id, stream_epoch, state_version_after}; получено "
                f"{sorted(self.created_event_binding.keys())}")
        if tuple(sorted(self.eligible_bar_binding.keys())) != \
                ("after_sequence_number", "event_kind", "stream_epoch"):
            raise ExecutionInputError(
                "VirtualOrder.eligible_bar_binding: ключи РОВНО "
                "{event_kind, stream_epoch, after_sequence_number}; "
                f"получено {sorted(self.eligible_bar_binding.keys())}")
        if self.eligible_bar_binding["event_kind"] not in \
                D.ELIGIBLE_PRICE_EVENT_KINDS:
            raise ExecutionInputError(
                "VirtualOrder.eligible_bar_binding.event_kind: РОВНО "
                f"{list(D.ELIGIBLE_PRICE_EVENT_KINDS)} (ED-6); получено "
                f"{self.eligible_bar_binding['event_kind']!r}")
        if self.eligible_bar_binding["after_sequence_number"] != \
                self.sequence_number or \
                self.eligible_bar_binding["stream_epoch"] != \
                self.stream_epoch:
            raise ExecutionInputError(
                "VirtualOrder.eligible_bar_binding: привязка допустимого "
                "бара обязана ссылаться на сигнальное событие S "
                "(after_sequence_number == sequence_number; "
                "stream_epoch == stream_epoch)")
        # --- identity: вычисление/верификация (fail-closed; §4.4) --------
        computed = order_sha256_of(self._identity_payload())
        if self.order_sha256 == "":
            object.__setattr__(self, "order_sha256", computed)
        elif self.order_sha256 != computed:
            raise ExecutionInputError(
                "VirtualOrder.order_sha256 не соответствует canonical "
                f"identity payload (ожидается {computed!r}; получено "
                f"{self.order_sha256!r}) — ордер с произвольным sha не "
                "существует (fail-closed)")

    def _identity_payload(self) -> Mapping:
        from .identity import order_identity_payload
        return order_identity_payload({
            "runtime_instance_id": self.runtime_instance_id,
            "execution_run_id": self.execution_run_id,
            "instrument_id": self.instrument_id,
            "decision_sha256": self.decision_sha256,
            "signal_sha256": self.signal_sha256,
            "verdict_sha256": self.verdict_sha256,
            "stream_epoch": self.stream_epoch,
            "state_version_after": self.state_version_after,
            "event_id": self.event_id,
            "event_type": self.event_type,
            "sequence_number": self.sequence_number,
            "signal_kind": self.signal_kind,
            "side": self.side,
            "quantity": self.quantity,
            "quantity_basis": self.quantity_basis,
            "order_policy_version": self.order_policy_version,
            "execution_config_sha256": self.execution_config_sha256,
            "created_event_binding": dict(self.created_event_binding),
            "eligible_bar_binding": dict(self.eligible_bar_binding),
        })

    def with_state(self, state: str) -> "VirtualOrder":
        """Новый frozen экземпляр с тем же identity и другим state
        (переход автомата; state вне identity payload)."""
        require_closed_value(state, "VirtualOrder.state",
                             D.ORDER_STATE_VALUES)
        return VirtualOrder(
            runtime_instance_id=self.runtime_instance_id,
            execution_run_id=self.execution_run_id,
            instrument_id=self.instrument_id,
            decision_sha256=self.decision_sha256,
            signal_sha256=self.signal_sha256,
            verdict_sha256=self.verdict_sha256,
            stream_epoch=self.stream_epoch,
            state_version_after=self.state_version_after,
            event_id=self.event_id,
            event_type=self.event_type,
            sequence_number=self.sequence_number,
            signal_kind=self.signal_kind,
            side=self.side,
            quantity=self.quantity,
            quantity_basis=self.quantity_basis,
            order_policy_version=self.order_policy_version,
            execution_config_sha256=self.execution_config_sha256,
            created_event_binding=dict(self.created_event_binding),
            eligible_bar_binding=dict(self.eligible_bar_binding),
            state=state,
            order_sha256=self.order_sha256,
        )

    def identity_dict(self) -> Mapping:
        return dict(self._identity_payload())

    def as_dict(self) -> Mapping:
        payload = dict(self._identity_payload())
        payload["state"] = self.state
        payload["order_sha256"] = self.order_sha256
        return payload


# --- GROUP D/E: VirtualFill (ARCHITECTURE §4.2; DC-8) ----------------------------


@dataclass(frozen=True)
class VirtualFill:
    """VirtualFill — DC-8 конкретизация (frozen; §4.2). quantity —
    РОВНО order.quantity (полный филл; частичных нет — ED-5);
    execution_price — РОВНО принятый тип ExecutionPrice (VP-5; VPM
    apply() проверяет isinstance [ФАКТ manager.py guard 1]);
    transition_binding заполняется ТОЛЬКО при APPLIED (§4.6 — филл без
    transition_binding с state=APPLIED невозможен)."""

    order_sha256: str
    quantity: float
    execution_price: ExecutionPrice
    execution_config_sha256: str
    runtime_instance_id: str
    decision_sha256: str
    state: str = D.FILL_STATE_VALUES[0]
    transition_binding: Optional[Mapping] = None
    fill_sha256: str = ""

    def __post_init__(self) -> None:
        require_hex64(self.order_sha256, "VirtualFill.order_sha256")
        require_positive_finite_float(self.quantity, "VirtualFill.quantity")
        if not isinstance(self.execution_price, ExecutionPrice):
            raise ExecutionInputError(
                "VirtualFill.execution_price: ожидается РОВНО принятый "
                f"тип ExecutionPrice (virtual_position); получено "
                f"{type(self.execution_price).__name__}")
        require_hex64(self.execution_config_sha256,
                      "VirtualFill.execution_config_sha256")
        require_non_empty_str(self.runtime_instance_id,
                              "VirtualFill.runtime_instance_id")
        require_hex64(self.decision_sha256, "VirtualFill.decision_sha256")
        require_closed_value(self.state, "VirtualFill.state",
                             D.FILL_STATE_VALUES)
        if self.state == "APPLIED" and self.transition_binding is None:
            raise ExecutionInputError(
                "VirtualFill: филл без transition_binding с state=APPLIED "
                "невозможен (fail-closed конструирования; §4.6)")
        if self.state != "APPLIED" and self.transition_binding is not None:
            raise ExecutionInputError(
                "VirtualFill: transition_binding заполняется ТОЛЬКО при "
                f"APPLIED; state={self.state!r}")
        if self.transition_binding is not None:
            require_mapping(self.transition_binding,
                            "VirtualFill.transition_binding")
        computed = fill_sha256_of({
            "order_sha256": self.order_sha256,
            "quantity": self.quantity,
            "execution_price_sha256":
                self.execution_price.execution_price_sha256,
            "execution_config_sha256": self.execution_config_sha256,
        })
        if self.fill_sha256 == "":
            object.__setattr__(self, "fill_sha256", computed)
        elif self.fill_sha256 != computed:
            raise ExecutionInputError(
                "VirtualFill.fill_sha256 не соответствует canonical "
                f"identity payload (ожидается {computed!r}; получено "
                f"{self.fill_sha256!r})")

    def with_state(self, state: str,
                   transition_binding: Optional[Mapping] = None
                   ) -> "VirtualFill":
        require_closed_value(state, "VirtualFill.state",
                             D.FILL_STATE_VALUES)
        binding = self.transition_binding
        if state == "APPLIED":
            binding = transition_binding if transition_binding is not None \
                else self.transition_binding
            if binding is None:
                raise ExecutionInputError(
                    "VirtualFill.with_state(APPLIED): transition_binding "
                    "обязателен (§4.6)")
        return VirtualFill(
            order_sha256=self.order_sha256,
            quantity=self.quantity,
            execution_price=self.execution_price,
            execution_config_sha256=self.execution_config_sha256,
            runtime_instance_id=self.runtime_instance_id,
            decision_sha256=self.decision_sha256,
            state=state,
            transition_binding=dict(binding) if binding is not None else None,
            fill_sha256=self.fill_sha256,
        )

    def as_dict(self) -> Mapping:
        return {
            "fill_sha256": self.fill_sha256,
            "order_sha256": self.order_sha256,
            "quantity": self.quantity,
            "execution_price_sha256":
                self.execution_price.execution_price_sha256,
            "execution_config_sha256": self.execution_config_sha256,
            "runtime_instance_id": self.runtime_instance_id,
            "decision_sha256": self.decision_sha256,
            "state": self.state,
            "transition_binding": dict(self.transition_binding)
            if self.transition_binding is not None else None,
        }


# --- GROUP A/ED-21: PositionSnapshot (ARCHITECTURE §4.7.2) -----------------------


@dataclass(frozen=True)
class PositionSnapshot:
    """Иммутабельный снимок позиции (ED-21; §4.7.2) — доказательство в
    payload'ах order_created/fill_created. instrument_id/execution_run_id
    — из ИСХОДНОГО сигнала (S-4); НЕ из view (PositionView не несёт
    rid/instrument [ФАКТ model.py:594-660])."""

    runtime_instance_id: str
    instrument_id: str
    execution_run_id: str
    stream_epoch: int
    state_version_binding: Mapping          # freshness.confirmed_watermark
    applied_watermark_binding: Optional[Tuple[int, int]]
    reset_version_anchor: Optional[int]
    reset_seen: bool
    position_view_payload: Mapping          # РОВНО PositionView.as_dict()
    policy_config_sha256: str

    def __post_init__(self) -> None:
        require_non_empty_str(self.runtime_instance_id,
                              "PositionSnapshot.runtime_instance_id")
        require_non_empty_str(self.instrument_id,
                              "PositionSnapshot.instrument_id")
        require_non_empty_str(self.execution_run_id,
                              "PositionSnapshot.execution_run_id")
        require_int(self.stream_epoch, "PositionSnapshot.stream_epoch",
                    minimum=1)
        require_mapping(self.state_version_binding,
                        "PositionSnapshot.state_version_binding")
        require_mapping(self.position_view_payload,
                        "PositionSnapshot.position_view_payload")
        require_hex64(self.policy_config_sha256,
                      "PositionSnapshot.policy_config_sha256")
        if not isinstance(self.reset_seen, bool):
            raise ExecutionInputError(
                "PositionSnapshot.reset_seen: ожидается bool")

    def as_dict(self) -> Mapping:
        return {
            "runtime_instance_id": self.runtime_instance_id,
            "instrument_id": self.instrument_id,
            "execution_run_id": self.execution_run_id,
            "stream_epoch": self.stream_epoch,
            "state_version_binding": dict(self.state_version_binding),
            "applied_watermark_binding": list(self.applied_watermark_binding)
            if self.applied_watermark_binding is not None else None,
            "reset_version_anchor": self.reset_version_anchor,
            "reset_seen": self.reset_seen,
            "position_view_payload": dict(self.position_view_payload),
            "policy_config_sha256": self.policy_config_sha256,
        }


# --- исходы создания ордера (ED-18; LIFECYCLE §7) --------------------------------


@dataclass(frozen=True)
class OrderNotCreatedOutcome:
    """Диагностический исход «ордер НЕ создан» (закрытая причина
    EXECUTION_REASON_CODES; audit-only запись order_not_created)."""

    reason: str
    runtime_instance_id: str
    decision_sha256: Optional[str]
    signal_sha256: Optional[str]
    event_id: Optional[str]
    detail: Mapping = field(default_factory=dict)

    def __post_init__(self) -> None:
        require_closed_value(self.reason, "OrderNotCreatedOutcome.reason",
                             D.EXECUTION_REASON_CODES)

    def as_dict(self) -> Mapping:
        return {
            "reason": self.reason,
            "runtime_instance_id": self.runtime_instance_id,
            "decision_sha256": self.decision_sha256,
            "signal_sha256": self.signal_sha256,
            "event_id": self.event_id,
            "detail": dict(self.detail),
        }


# --- исход fill-фазы события T (ED-10; ED-27; BOUNDARIES §3) ----------------------


@dataclass(frozen=True)
class FillOutcome:
    """Исход разрешения окна исполнения для одного ордера (tuple
    возврата fill_outstanding_orders; «возврат обязательств apply для
    glue (ED-10)»). kind — закрытый словарь FILL_OUTCOME_KINDS."""

    kind: str
    runtime_instance_id: str
    order_sha256: Optional[str]
    fill_sha256: Optional[str]
    decision_sha256: Optional[str]
    # РОВНО для APPLY_OBLIGATION: исходные объекты apply() (glue
    # передаёт их в vpm.apply(ИСХОДНЫЙ signal, ИСХОДНЫЙ verdict, цена))
    signal: Optional[SignalRecord] = None
    verdict: Optional[RiskVerdict] = None
    execution_price: Optional[ExecutionPrice] = None
    cancellation_reason: Optional[str] = None
    detail: Mapping = field(default_factory=dict)

    def __post_init__(self) -> None:
        require_closed_value(self.kind, "FillOutcome.kind",
                             D.FILL_OUTCOME_KINDS)
        require_non_empty_str(self.runtime_instance_id,
                              "FillOutcome.runtime_instance_id")
        if self.kind == "APPLY_OBLIGATION":
            if self.signal is None or self.verdict is None \
                    or self.execution_price is None:
                raise ExecutionInputError(
                    "FillOutcome APPLY_OBLIGATION обязан нести исходные "
                    "объекты apply() (signal/verdict/execution_price; "
                    "ED-10)")
            if self.fill_sha256 is None:
                raise ExecutionInputError(
                    "FillOutcome APPLY_OBLIGATION обязан нести fill_sha256")
        if self.kind == "ORDER_CANCELLED":
            require_closed_value(self.cancellation_reason,
                                 "FillOutcome.cancellation_reason",
                                 D.CANCELLATION_REASONS)

    def as_dict(self) -> Mapping:
        return {
            "kind": self.kind,
            "runtime_instance_id": self.runtime_instance_id,
            "order_sha256": self.order_sha256,
            "fill_sha256": self.fill_sha256,
            "decision_sha256": self.decision_sha256,
            "cancellation_reason": self.cancellation_reason,
            "detail": dict(self.detail),
        }


# --- совместное доказательство six-state (R §6.2; glue-передаваемое) --------------


@dataclass(frozen=True)
class JointFillEvidence:
    """Верифицированный результат СОВМЕСТНОЙ инспекции (реестры И
    PositionJournal), собранный GLUE из публичных API и передаваемый
    движку для решения по протоколу трёх исходов (R §6.2; §6.7 шаги 1-2;
    ED-25/ED-30). Движок PositionJournal сам НЕ открывает (BOUNDARIES
    §2.1) — glue читает vpm.journal публично и передаёт результат."""

    fill_sha256: str
    order_sha256: str
    runtime_instance_id: str
    decision_sha256: str
    # реестры (публичные is_applied/transition_for через PositionStateSource)
    registries_transition_found: bool
    registries_transition_sha256: Optional[str]
    # PositionJournal (публичное чтение glue: all_records/journal_for +
    # verify_continuity() ВСЕГО журнала + verify_record(record))
    pj_continuity_verified: bool
    pj_candidate_records_verified: bool
    pj_transition_found: bool
    pj_transition_count: int
    pj_transition_payload: Optional[Mapping]   # identity-поля PJ-перехода
    # признаки reset-окна (E4/M6a): reset-записи в PJ при незавершённом
    # reset-состоянии
    reset_window_incomplete: bool
    # результат VPM-реконструкции сессии (РОВНО ОДИН глобальный проход;
    # glue-шаг; None — проход не выполнялся)
    vpm_recover_performed: Optional[bool]
    vpm_recovery_status: Optional[str]

    def __post_init__(self) -> None:
        require_hex64(self.fill_sha256, "JointFillEvidence.fill_sha256")
        require_hex64(self.order_sha256, "JointFillEvidence.order_sha256")
        require_non_empty_str(self.runtime_instance_id,
                              "JointFillEvidence.runtime_instance_id")
        require_hex64(self.decision_sha256,
                      "JointFillEvidence.decision_sha256")
        for flag in ("registries_transition_found", "pj_continuity_verified",
                     "pj_candidate_records_verified", "pj_transition_found",
                     "reset_window_incomplete"):
            if not isinstance(getattr(self, flag), bool):
                raise ExecutionInputError(
                    f"JointFillEvidence.{flag}: ожидается bool")
        if self.pj_transition_found and not self.pj_continuity_verified:
            raise ExecutionInputError(
                "JointFillEvidence: pj_transition_found=True при "
                "pj_continuity_verified=False запрещено (R §6.7 шаг 2: "
                "verify_continuity() ВСЕГО журнала обязателен)")
        if self.pj_transition_payload is not None:
            require_mapping(self.pj_transition_payload,
                            "JointFillEvidence.pj_transition_payload")

    def as_dict(self) -> Mapping:
        return {
            "fill_sha256": self.fill_sha256,
            "order_sha256": self.order_sha256,
            "runtime_instance_id": self.runtime_instance_id,
            "decision_sha256": self.decision_sha256,
            "registries_transition_found": self.registries_transition_found,
            "registries_transition_sha256":
                self.registries_transition_sha256,
            "pj_continuity_verified": self.pj_continuity_verified,
            "pj_candidate_records_verified":
                self.pj_candidate_records_verified,
            "pj_transition_found": self.pj_transition_found,
            "pj_transition_count": self.pj_transition_count,
            "pj_transition_payload": dict(self.pj_transition_payload)
            if self.pj_transition_payload is not None else None,
            "reset_window_incomplete": self.reset_window_incomplete,
            "vpm_recover_performed": self.vpm_recover_performed,
            "vpm_recovery_status": self.vpm_recovery_status,
        }


# --- GROUP G: результаты жизненного цикла движка ---------------------------------


@dataclass(frozen=True)
class ExecutionEngineResult:
    """Итог одного жизненного цикла координатора (run lifecycle; GROUP G)
    — детерминированная JSON-безопасная сводка."""

    mode: str
    delivered: Tuple[str, ...]
    walked: int
    orders_created: int
    fills_created: int
    fills_applied: int
    orders_cancelled: int
    orders_not_created: int
    execution_blocked_count: int
    resets: Tuple[str, ...]
    reactivations: Tuple[Mapping, ...]
    halted: bool
    halt_reason: Optional[str]

    def __post_init__(self) -> None:
        if self.mode not in ("batch_post_pass", "interleaved"):
            raise ExecutionInputError(
                f"ExecutionEngineResult.mode: неизвестный режим "
                f"{self.mode!r}")
        if not isinstance(self.halted, bool):
            raise ExecutionInputError(
                "ExecutionEngineResult.halted: ожидается bool")

    def as_dict(self) -> Mapping:
        return {
            "mode": self.mode,
            "delivered": list(self.delivered),
            "walked": self.walked,
            "orders_created": self.orders_created,
            "fills_created": self.fills_created,
            "fills_applied": self.fills_applied,
            "orders_cancelled": self.orders_cancelled,
            "orders_not_created": self.orders_not_created,
            "execution_blocked_count": self.execution_blocked_count,
            "resets": list(self.resets),
            "reactivations": [dict(item) for item in self.reactivations],
            "halted": self.halted,
            "halt_reason": self.halt_reason,
        }


@dataclass(frozen=True)
class ExecutionEngineSnapshot:
    """Read-only инспекционный снимок движка (GROUP G; read-only
    inspection API) — frozen-форма без раскрытия внутреннего состояния."""

    recovery_status: str
    execution_enabled: bool
    config_sha256: str
    journal_count: int
    journal_digest: str
    pending_order_count: int
    blocked_runtime_instances: Tuple[str, ...]
    instruments_by_rid: Mapping
    state_registry_size: int
    order_count: int
    fill_count: int

    def __post_init__(self) -> None:
        require_closed_value(self.recovery_status,
                             "ExecutionEngineSnapshot.recovery_status",
                             D.RECOVERY_STATUS_VALUES)
        if not isinstance(self.execution_enabled, bool):
            raise ExecutionInputError(
                "ExecutionEngineSnapshot.execution_enabled: ожидается bool")
        require_hex64(self.config_sha256,
                      "ExecutionEngineSnapshot.config_sha256")
        require_mapping(self.instruments_by_rid,
                        "ExecutionEngineSnapshot.instruments_by_rid")

    def as_dict(self) -> Mapping:
        return {
            "recovery_status": self.recovery_status,
            "execution_enabled": self.execution_enabled,
            "config_sha256": self.config_sha256,
            "journal_count": self.journal_count,
            "journal_digest": self.journal_digest,
            "pending_order_count": self.pending_order_count,
            "blocked_runtime_instances":
                list(self.blocked_runtime_instances),
            "instruments_by_rid": dict(self.instruments_by_rid),
            "state_registry_size": self.state_registry_size,
            "order_count": self.order_count,
            "fill_count": self.fill_count,
        }


__all__ = [
    "ExecutionConfig",
    "VirtualOrder",
    "VirtualFill",
    "PositionSnapshot",
    "OrderNotCreatedOutcome",
    "FillOutcome",
    "JointFillEvidence",
    "ExecutionEngineResult",
    "ExecutionEngineSnapshot",
]
