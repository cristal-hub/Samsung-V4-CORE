# virtual_position/model.py
# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION. Group D — МОДЕЛЬ ДАННЫХ
# (DC-7/V VirtualPosition, DC-7/T PositionTransition, VP-4
# PositionView/PortfolioView, SlotIdentity; DATA_CONTRACTS_H7_3 §3/§4/
# §7; VIRTUAL_POSITION_DOMAIN_MODEL §8; PD-1/PD-19; CORRECTION-3).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# ПРАВИЛА:
#   * Все объекты контрактов — frozen dataclass с валидацией при
#     конструировании + deep-freeze структурных полей (прецедент H.2
#     validators/immutability.py; jsonable_copy для сериализации).
#   * transition_sha256 = canonical_sha256(identity payload всех полей
#     перехода, кроме самого хеша и processing_timestamp) (PD-19; V-9=B).
#   * position_id = canonical_sha256({rid, run, instrument, definition,
#     profile, epoch, seq}) (PD-1; rid в payload явно).
#   * slot-уровневые диагностики (без seq) используют position_key_sha256
#     (DOMAIN_MODEL §3.3) и position_id=None.
#   * NaN/±Infinity/bool в числовых полях запрещены (fail-closed).
#   * Identity детерминирована: без UUID/random/системного времени/
#     локальных счётчиков вне причинной модели (PD-1).
#   * Экспозиция — GROSS NON-NEGATIVE (PD-10, H.7.3.5): PortfolioView
#     строится views.py; знак направления НЕ участвует в экспозиции,
#     направление сохранено в PnL-модели (DIRECTION_SIGN).
#
# Только stdlib + принятая база H.2.

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Optional

from validators.canonical import canonical_sha256
from validators.immutability import deep_freeze, jsonable_copy

from . import dictionaries as D
from .canonical import (
    is_finite_number,
    is_hex64,
    is_non_negative_finite_number,
    is_positive_finite_number,
    position_id_from,
)
from .errors import PositionEvaluationError, PositionInputError


def _fail(message: str) -> None:
    raise PositionEvaluationError(message)


def _require_int(value: Any, field_name: str, *, minimum: Optional[int],
                 nullable: bool = False) -> Optional[int]:
    if value is None:
        if nullable:
            return None
        _fail(f"{field_name}: ожидается int; получено None")
    if isinstance(value, bool) or not isinstance(value, int):
        _fail(f"{field_name}: ожидается int (bool запрещён); получено "
              f"{value!r}")
    if minimum is not None and value < minimum:
        _fail(f"{field_name}: ожидается int ≥ {minimum}; получено "
              f"{value!r}")
    return value


def _require_hex64(value: Any, field_name: str, *,
                   nullable: bool = False) -> Optional[str]:
    if value is None:
        if nullable:
            return None
        _fail(f"{field_name}: ожидается SHA-256 hexdigest; получено None")
    if not is_hex64(value):
        _fail(f"{field_name}: ожидается SHA-256 hexdigest"
              f"{' или None' if nullable else ''}; получено {value!r}")
    return value


def _require_number(value: Any, field_name: str, *, positive: bool,
                    non_negative: bool, nullable: bool) -> Optional[float]:
    if value is None:
        if nullable:
            return None
        _fail(f"{field_name}: ожидается число; получено None")
    if not is_finite_number(value):
        _fail(f"{field_name}: ожидается конечное число (bool/NaN/"
              f"±Infinity запрещены); получено {value!r}")
    if positive and value <= 0:
        _fail(f"{field_name}: ожидается число > 0; получено {value!r}")
    if non_negative and value < 0:
        _fail(f"{field_name}: ожидается число ≥ 0; получено {value!r}")
    return float(value)


def _freeze_mapping_field(value: Any, field_name: str, *,
                          nullable: bool) -> Optional[Mapping]:
    if value is None:
        if nullable:
            return None
        _fail(f"{field_name}: ожидается Mapping; получено None")
    if not isinstance(value, Mapping):
        _fail(f"{field_name}: ожидается Mapping; получено "
              f"{type(value).__name__}")
    try:
        return deep_freeze(jsonable_copy(dict(value)))
    except Exception as exc:
        _fail(f"{field_name}: значение не канонизируется (JSON-"
              f"совместимость обязательна): {exc}")


# --- SlotIdentity (identity слота; PD-1; DOMAIN_MODEL §4) ------------------


@dataclass(frozen=True)
class SlotIdentity:
    """Стратегическая идентичность слота: definition_sha256 + profile_hash
    (зеркало 4-составного ключа экземпляра H.3 [ФАКТ manager.py:194-195];
    DOMAIN_MODEL §4). rid/run/instrument приходят из DC-5; definition/
    profile — данные владельца при конфигурации manager'а (DC-5 их не
    несёт [ФАКТ model.py H.7.1]). Смена profile_hash создаёт НОВЫЙ слот."""

    definition_sha256: str
    profile_hash: str

    def __post_init__(self) -> None:
        if not is_hex64(self.definition_sha256):
            raise PositionInputError(
                "SlotIdentity.definition_sha256: ожидается SHA-256 "
                f"hexdigest; получено {self.definition_sha256!r}")
        if not is_hex64(self.profile_hash):
            raise PositionInputError(
                "SlotIdentity.profile_hash: ожидается SHA-256 hexdigest; "
                f"получено {self.profile_hash!r}")

    def as_dict(self) -> Mapping:
        return {
            "definition_sha256": self.definition_sha256,
            "profile_hash": self.profile_hash,
        }


# --- VirtualPosition (DC-7/V; DOMAIN_MODEL §8) ------------------------------
# Поля identity-payload хешей родословной; status вхождения ∈ {OPEN,
# CLOSED, CLEARED} (FLAT — статус слота, не вхождения).


@dataclass(frozen=True)
class VirtualPosition:
    """Иммутабельный снимок текущего состояния вхождения (DC-7/V;
    DOMAIN_MODEL §8; DATA_CONTRACTS §3)."""

    position_id: str
    runtime_instance_id: str
    execution_run_id: str
    instrument_id: str
    definition_sha256: str
    profile_hash: str
    stream_epoch: int
    position_seq: int
    direction: str
    opened_qty: float
    remaining_qty: float
    avg_entry_price: float
    accrued_entry_fee: float
    realized_pnl: float
    fees_paid_total: float
    status: str
    closed_by: Optional[str]
    pnl_unresolved: bool
    opened_event_anchor: Mapping
    closed_event_anchor: Optional[Mapping]
    opened_signal_sha256: Optional[str]
    closed_signal_sha256: Optional[str]
    opened_verdict_sha256: Optional[str]
    closed_verdict_sha256: Optional[str]
    opened_execution_price_sha256: Optional[str]
    closed_execution_price_sha256: Optional[str]
    last_decision_sha256: str
    position_config_sha256: str

    def __post_init__(self) -> None:
        # --- identity ------------------------------------------------------
        if not is_hex64(self.position_id):
            _fail("VirtualPosition.position_id: ожидается SHA-256 hexdigest")
        expected_id = position_id_from(
            runtime_instance_id=self.runtime_instance_id,
            execution_run_id=self.execution_run_id,
            instrument_id=self.instrument_id,
            definition_sha256=self.definition_sha256,
            profile_hash=self.profile_hash,
            stream_epoch=self.stream_epoch,
            position_seq=self.position_seq)
        if self.position_id != expected_id:
            _fail("VirtualPosition.position_id не соответствует canonical "
                  f"payload PD-1 (ожидается {expected_id!r}; получено "
                  f"{self.position_id!r})")
        for name in ("runtime_instance_id", "execution_run_id",
                     "instrument_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value:
                _fail(f"VirtualPosition.{name}: ожидается непустая строка; "
                      f"получено {value!r}")
        _require_hex64(self.definition_sha256, "VirtualPosition."
                       "definition_sha256")
        _require_hex64(self.profile_hash, "VirtualPosition.profile_hash")
        _require_hex64(self.last_decision_sha256,
                       "VirtualPosition.last_decision_sha256")
        _require_hex64(self.position_config_sha256,
                       "VirtualPosition.position_config_sha256")
        _require_int(self.stream_epoch, "VirtualPosition.stream_epoch",
                     minimum=1)
        _require_int(self.position_seq, "VirtualPosition.position_seq",
                     minimum=1)
        # --- направление/количество/цены -----------------------------------
        if self.direction not in D.POSITION_DIRECTION_VALUES:
            _fail(f"VirtualPosition.direction {self.direction!r} вне "
                  f"закрытого словаря {list(D.POSITION_DIRECTION_VALUES)}")
        opened_qty = _require_number(
            self.opened_qty, "VirtualPosition.opened_qty", positive=True,
            non_negative=False, nullable=False)
        remaining_qty = _require_number(
            self.remaining_qty, "VirtualPosition.remaining_qty",
            positive=False, non_negative=True, nullable=False)
        avg = _require_number(
            self.avg_entry_price, "VirtualPosition.avg_entry_price",
            positive=True, non_negative=False, nullable=False)
        accrued = _require_number(
            self.accrued_entry_fee, "VirtualPosition.accrued_entry_fee",
            positive=False, non_negative=True, nullable=False)
        realized = _require_number(
            self.realized_pnl, "VirtualPosition.realized_pnl",
            positive=False, non_negative=False, nullable=False)
        fees_total = _require_number(
            self.fees_paid_total, "VirtualPosition.fees_paid_total",
            positive=False, non_negative=True, nullable=False)
        if remaining_qty > opened_qty:
            _fail("VirtualPosition: инвариант remaining_qty ≤ opened_qty "
                  f"нарушен ({remaining_qty} > {opened_qty})")
        # --- статус --------------------------------------------------------
        if self.status not in D.OCCURRENCE_STATUS_VALUES:
            _fail(f"VirtualPosition.status {self.status!r} недопустим для "
                  f"вхождения (допустимо {list(D.OCCURRENCE_STATUS_VALUES)}"
                  "; FLAT — статус слота)")
        if not isinstance(self.pnl_unresolved, bool):
            _fail("VirtualPosition.pnl_unresolved: ожидается строго bool")
        if self.status == D.OPEN:
            if self.closed_by is not None or \
                    self.closed_event_anchor is not None or \
                    self.closed_signal_sha256 is not None or \
                    self.closed_verdict_sha256 is not None or \
                    self.closed_execution_price_sha256 is not None:
                _fail("VirtualPosition: OPEN ⇒ closed_* поля None")
            if self.pnl_unresolved:
                _fail("VirtualPosition: OPEN ⇒ pnl_unresolved=False")
        elif self.status == D.CLOSED_STATUS:
            if self.closed_by != CLOSED_BY_SIGNAL:
                _fail("VirtualPosition: CLOSED ⇒ closed_by=SIGNAL; "
                      f"получено {self.closed_by!r}")
            for name in ("closed_event_anchor", "closed_signal_sha256",
                         "closed_verdict_sha256",
                         "closed_execution_price_sha256"):
                if getattr(self, name) is None:
                    _fail(f"VirtualPosition: CLOSED ⇒ {name} не None")
            if self.pnl_unresolved:
                _fail("VirtualPosition: CLOSED ⇒ pnl_unresolved=False")
            if accrued != 0.0:
                _fail("VirtualPosition: CLOSED ⇒ accrued_entry_fee == 0 "
                      f"(погашено); получено {accrued}")
        else:  # CLEARED
            if self.closed_by != CLOSED_BY_RESET_CLEARING:
                _fail("VirtualPosition: CLEARED ⇒ closed_by=RESET_CLEARING; "
                      f"получено {self.closed_by!r}")
            if not self.pnl_unresolved:
                _fail("VirtualPosition: CLEARED ⇒ pnl_unresolved=True")
            if self.closed_execution_price_sha256 is not None:
                _fail("VirtualPosition: CLEARED ⇒ "
                      "closed_execution_price_sha256=None (без цены — PD-11)")
            if self.closed_signal_sha256 is not None or \
                    self.closed_verdict_sha256 is not None:
                _fail("VirtualPosition: CLEARED ⇒ closed_signal/verdict "
                      "sha None (родословная закрытия — ResetNotice)")
        _freeze_mapping_field(self.opened_event_anchor,
                              "VirtualPosition.opened_event_anchor",
                              nullable=False)
        _freeze_mapping_field(self.closed_event_anchor,
                              "VirtualPosition.closed_event_anchor",
                              nullable=True)
        # зарезервированные вычисления для lint-замкнутости (не меняют
        # семантики; avg/realized/fees_total проверены выше)
        del avg, realized, fees_total

    def as_dict(self) -> Mapping:
        return {
            "position_id": self.position_id,
            "runtime_instance_id": self.runtime_instance_id,
            "execution_run_id": self.execution_run_id,
            "instrument_id": self.instrument_id,
            "definition_sha256": self.definition_sha256,
            "profile_hash": self.profile_hash,
            "stream_epoch": self.stream_epoch,
            "position_seq": self.position_seq,
            "direction": self.direction,
            "opened_qty": self.opened_qty,
            "remaining_qty": self.remaining_qty,
            "avg_entry_price": self.avg_entry_price,
            "accrued_entry_fee": self.accrued_entry_fee,
            "realized_pnl": self.realized_pnl,
            "fees_paid_total": self.fees_paid_total,
            "status": self.status,
            "closed_by": self.closed_by,
            "pnl_unresolved": self.pnl_unresolved,
            "opened_event_anchor": jsonable_copy(self.opened_event_anchor),
            "closed_event_anchor": (
                jsonable_copy(self.closed_event_anchor)
                if self.closed_event_anchor is not None else None),
            "opened_signal_sha256": self.opened_signal_sha256,
            "closed_signal_sha256": self.closed_signal_sha256,
            "opened_verdict_sha256": self.opened_verdict_sha256,
            "closed_verdict_sha256": self.closed_verdict_sha256,
            "opened_execution_price_sha256":
                self.opened_execution_price_sha256,
            "closed_execution_price_sha256":
                self.closed_execution_price_sha256,
            "last_decision_sha256": self.last_decision_sha256,
            "position_config_sha256": self.position_config_sha256,
        }


CLOSED_BY_SIGNAL = "SIGNAL"
CLOSED_BY_RESET_CLEARING = "RESET_CLEARING"

CLOSED_BY_VALUES: tuple = (CLOSED_BY_SIGNAL, CLOSED_BY_RESET_CLEARING)

# Поля snapshot-маппингов before_state/after_state (DATA_CONTRACTS §4.2).
STATE_SNAPSHOT_FIELDS: tuple = (
    "status", "remaining_qty", "avg_entry_price", "accrued_entry_fee",
    "fees_paid_total", "realized_pnl",
)

# Поля identity-payload перехода: ВСЕ поля, кроме transition_sha256 и
# processing_timestamp (PD-19; V-9=B).
TRANSITION_IDENTITY_FIELDS: tuple = (
    "transition_kind",
    "runtime_instance_id", "execution_run_id", "instrument_id",
    "definition_sha256", "profile_hash",
    "position_id", "position_key_sha256", "position_seq",
    "decision_sha256", "signal_sha256", "verdict_sha256",
    "event_id", "event_type", "sequence_number", "stream_epoch",
    "state_version_after",
    "before_state", "after_state",
    "qty_delta", "price", "price_basis",
    "execution_price_sha256",
    "fees_amount", "realized_pnl_delta",
    "pnl_unresolved",
    "position_policy_version", "position_config_sha256",
    "data_unavailable_reason", "rejection_reason",
    "watermark_after",
)


@dataclass(frozen=True)
class PositionTransition:
    """DC-7/T — единичный детерминированный факт изменения состояния
    позиции (DATA_CONTRACTS §4). transition_sha256 верифицируется
    конструктором (fail-closed; processing_timestamp вне identity —
    V-9=B/PD-19)."""

    transition_kind: str
    runtime_instance_id: str
    execution_run_id: str
    instrument_id: str
    definition_sha256: str
    profile_hash: str
    position_id: Optional[str]
    position_key_sha256: Optional[str]
    position_seq: Optional[int]
    decision_sha256: str
    signal_sha256: Optional[str]
    verdict_sha256: Optional[str]
    event_id: Optional[str]
    event_type: Optional[str]
    sequence_number: Optional[int]
    stream_epoch: int
    state_version_after: Optional[int]
    before_state: Optional[Mapping]
    after_state: Optional[Mapping]
    qty_delta: Optional[float]
    price: Optional[float]
    price_basis: Optional[str]
    execution_price_sha256: Optional[str]
    fees_amount: Optional[float]
    realized_pnl_delta: Optional[float]
    pnl_unresolved: bool
    position_policy_version: str
    position_config_sha256: str
    data_unavailable_reason: Optional[str]
    rejection_reason: Optional[str]
    watermark_after: Mapping
    transition_sha256: str
    processing_timestamp: Optional[str] = None

    def __post_init__(self) -> None:
        # --- закрытые словари и идентификаторы ------------------------------
        if self.transition_kind not in D.POSITION_TRANSITION_KINDS:
            _fail(f"PositionTransition.transition_kind "
                  f"{self.transition_kind!r} вне закрытого словаря "
                  f"{list(D.POSITION_TRANSITION_KINDS)}")
        for name in ("runtime_instance_id", "execution_run_id",
                     "instrument_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value:
                _fail(f"PositionTransition.{name}: ожидается непустая "
                      f"строка; получено {value!r}")
        _require_hex64(self.definition_sha256,
                       "PositionTransition.definition_sha256")
        _require_hex64(self.profile_hash,
                       "PositionTransition.profile_hash")
        _require_hex64(self.position_id, "PositionTransition.position_id",
                       nullable=True)
        _require_hex64(self.position_key_sha256,
                       "PositionTransition.position_key_sha256",
                       nullable=True)
        _require_hex64(self.decision_sha256,
                       "PositionTransition.decision_sha256")
        _require_hex64(self.signal_sha256,
                       "PositionTransition.signal_sha256", nullable=True)
        _require_hex64(self.verdict_sha256,
                       "PositionTransition.verdict_sha256", nullable=True)
        _require_int(self.stream_epoch, "PositionTransition.stream_epoch",
                     minimum=1)
        _require_int(self.position_seq, "PositionTransition.position_seq",
                     minimum=1, nullable=True)
        _require_int(self.sequence_number,
                     "PositionTransition.sequence_number", minimum=1,
                     nullable=True)
        _require_int(self.state_version_after,
                     "PositionTransition.state_version_after", minimum=None,
                     nullable=True)
        if self.event_id is not None and \
                (not isinstance(self.event_id, str) or not self.event_id):
            _fail("PositionTransition.event_id: ожидается непустая строка "
                  f"или None; получено {self.event_id!r}")
        if self.event_type is not None and \
                (not isinstance(self.event_type, str) or not self.event_type):
            _fail("PositionTransition.event_type: ожидается непустая "
                  f"строка или None; получено {self.event_type!r}")
        if not isinstance(self.pnl_unresolved, bool):
            _fail("PositionTransition.pnl_unresolved: ожидается bool")
        if not isinstance(self.position_policy_version, str) or \
                not self.position_policy_version:
            _fail("PositionTransition.position_policy_version: ожидается "
                  "непустая строка")
        _require_hex64(self.position_config_sha256,
                       "PositionTransition.position_config_sha256")
        if self.data_unavailable_reason is not None and \
                self.data_unavailable_reason not in \
                D.POSITION_DATA_UNAVAILABLE_REASONS:
            _fail("PositionTransition.data_unavailable_reason "
                  f"{self.data_unavailable_reason!r} вне закрытого словаря")
        if self.rejection_reason is not None and \
                self.rejection_reason not in \
                D.UNSUPPORTED_OPERATION_REASONS:
            _fail(f"PositionTransition.rejection_reason "
                  f"{self.rejection_reason!r} вне закрытого словаря")
        # slot-level диагностика: position_id=None + position_key_sha256;
        # state-changing/occurrence-переходы: position_id задан, ключ None
        if (self.position_id is None) == (self.position_key_sha256 is None):
            _fail("PositionTransition: ровно одно из position_id/"
                  "position_key_sha256 должно быть задано (slot-level "
                  "диагностика — position_key_sha256; DOMAIN_MODEL §3.3)")
        # --- поля-значения ---------------------------------------------------
        qty_delta = _require_number(
            self.qty_delta, "PositionTransition.qty_delta", positive=False,
            non_negative=False, nullable=True)
        price = _require_number(
            self.price, "PositionTransition.price", positive=True,
            non_negative=False, nullable=True)
        if self.price_basis is not None and \
                self.price_basis != D.OWNER_EXPLICIT:
            _fail(f"PositionTransition.price_basis {self.price_basis!r} "
                  f"вне закрытого словаря "
                  f"{list(D.PRICE_BASIS_VALUES)}")
        fees_amount = _require_number(
            self.fees_amount, "PositionTransition.fees_amount",
            positive=False, non_negative=True, nullable=True)
        realized_delta = _require_number(
            self.realized_pnl_delta, "PositionTransition."
            "realized_pnl_delta", positive=False, non_negative=False,
            nullable=True)
        before = _freeze_mapping_field(
            self.before_state, "PositionTransition.before_state",
            nullable=True)
        after = _freeze_mapping_field(
            self.after_state, "PositionTransition.after_state",
            nullable=True)
        watermark = _freeze_mapping_field(
            self.watermark_after, "PositionTransition.watermark_after",
            nullable=False)
        for key in ("applied", "confirmed", "reset_version_anchor"):
            if key not in watermark:
                _fail(f"PositionTransition.watermark_after: отсутствует "
                      f"ключ {key!r} (PD-20/CORRECTION-1)")
        # --- правила kinds (DATA_CONTRACTS §4.2) ------------------------------
        if self.transition_kind in D.DIAGNOSTIC_KINDS:
            if before is None or after is None or before != after:
                _fail("диагностический переход: before_state == after_state")
            if qty_delta is not None:
                _fail("диагностический переход: qty_delta is None")
            if price is not None:
                _fail("диагностический переход: price is None")
            if self.position_key_sha256 is None:
                _fail("slot-level диагностический переход обязан нести "
                      "position_key_sha256 (position_id=None)")
        if self.transition_kind == D.OPENED:
            if before is not None:
                _fail("OPENED: before_state is None")
            if realized_delta is not None:
                _fail("OPENED: realized_pnl_delta is None (без "
                      "realized-результата)")
            if fees_amount is None:
                _fail("OPENED: fees_amount = entry_fee_amount")
        if self.transition_kind == D.RESET_CLEARING:
            if price is not None or fees_amount is not None or \
                    realized_delta is not None:
                _fail("RESET_CLEARING: price/fees_amount/"
                      "realized_pnl_delta is None (PD-11 — без цены/"
                      "комиссии/PnL)")
            if after is None or after.get("status") != D.CLEARED:
                _fail("RESET_CLEARING: after.status == CLEARED")
            if not self.pnl_unresolved:
                _fail("RESET_CLEARING: pnl_unresolved=True")
        if self.transition_kind == D.CLOSED:
            if after is None or after.get("status") != D.CLOSED_STATUS:
                _fail("CLOSED: after.status == CLOSED")
            if after.get("remaining_qty") != 0.0:
                _fail("CLOSED: after.remaining_qty == 0 (полное закрытие, "
                      "PD-5)")
            if after.get("accrued_entry_fee") != 0.0:
                _fail("CLOSED: after.accrued_entry_fee == 0 (погашено)")
            if before is None or fees_amount is None:
                _fail("CLOSED: before_state и fees_amount обязательны")
            if after.get("fees_paid_total") != \
                    before.get("fees_paid_total") + fees_amount:
                _fail("CLOSED: after.fees_paid_total == before."
                      "fees_paid_total + exit_fee (CORRECTION-3)")
            if realized_delta is None:
                _fail("CLOSED: realized_pnl_delta обязателен")
            if after.get("realized_pnl") != \
                    before.get("realized_pnl") + realized_delta:
                _fail("CLOSED: after.realized_pnl == before.realized_pnl + "
                      "realized_pnl_delta")
        if self.transition_kind == D.OPENED and after is not None:
            if fees_amount is not None and \
                    after.get("accrued_entry_fee") != fees_amount:
                _fail("OPENED: after.accrued_entry_fee == entry_fee_amount")
            if fees_amount is not None and \
                    after.get("fees_paid_total") != fees_amount:
                _fail("OPENED: after.fees_paid_total == entry_fee_amount")
        # --- identity (PD-19) -------------------------------------------------
        if not is_hex64(self.transition_sha256):
            _fail("PositionTransition.transition_sha256: ожидается SHA-256 "
                  "hexdigest")
        expected = canonical_sha256({
            key: jsonable_copy(getattr(self, key))
            for key in TRANSITION_IDENTITY_FIELDS
        })
        if self.transition_sha256 != expected:
            _fail("PositionTransition.transition_sha256 не соответствует "
                  f"canonical payload (ожидается {expected!r}; получено "
                  f"{self.transition_sha256!r}; payload всех полей, кроме "
                  "transition_sha256 и processing_timestamp — PD-19)")
        if self.processing_timestamp is not None and \
                (not isinstance(self.processing_timestamp, str) or
                 not self.processing_timestamp):
            _fail("PositionTransition.processing_timestamp: ожидается "
                  "непустая строка (метка владельца) или None; значение "
                  "НЕ вычисляется VPM (V-9=B)")

    def as_dict(self) -> Mapping:
        payload = {
            key: jsonable_copy(getattr(self, key))
            for key in TRANSITION_IDENTITY_FIELDS
        }
        payload["transition_sha256"] = self.transition_sha256
        payload["processing_timestamp"] = self.processing_timestamp
        return payload


# --- PositionView / PortfolioView (VP-4; DATA_CONTRACTS §7) ----------------


@dataclass(frozen=True)
class PositionView:
    """Read-only снимок ОДНОГО вхождения/слота (VP-4; DATA_CONTRACTS
    §7.1). status ∈ POSITION_STATUS_VALUES (FLAT — слот без вхождения)."""

    position_id: Optional[str]
    direction: Optional[str]
    status: str
    opened_qty: Optional[float]
    remaining_qty: Optional[float]
    avg_entry_price: Optional[float]
    accrued_entry_fee: Optional[float]
    fees_paid_total: Optional[float]
    realized_pnl: Optional[float]
    opened_event_anchor: Optional[Mapping]
    stream_epoch: Optional[int]
    last_transition_anchor: Optional[Mapping]
    pnl_unresolved: bool
    closed_by: Optional[str]

    def __post_init__(self) -> None:
        if self.status not in D.POSITION_STATUS_VALUES:
            _fail(f"PositionView.status {self.status!r} вне закрытого "
                  f"словаря {list(D.POSITION_STATUS_VALUES)}")
        if self.status == D.FLAT:
            if self.position_id is not None or \
                    self.direction is not None or \
                    self.opened_qty is not None or \
                    self.remaining_qty is not None or \
                    self.avg_entry_price is not None:
                _fail("PositionView: FLAT слот не несёт вхождения "
                      "(position_id/direction/qty/avg = None)")
        else:
            if self.position_id is None or self.direction is None:
                _fail("PositionView: не-FLAT статус требует position_id и "
                      "direction")
            if self.direction not in D.POSITION_DIRECTION_VALUES:
                _fail(f"PositionView.direction {self.direction!r} вне "
                      f"закрытого словаря")
        if not isinstance(self.pnl_unresolved, bool):
            _fail("PositionView.pnl_unresolved: ожидается bool")
        if self.opened_event_anchor is not None:
            _freeze_mapping_field(self.opened_event_anchor,
                                  "PositionView.opened_event_anchor",
                                  nullable=False)
        if self.last_transition_anchor is not None:
            _freeze_mapping_field(self.last_transition_anchor,
                                  "PositionView.last_transition_anchor",
                                  nullable=True)

    def as_dict(self) -> Mapping:
        return {
            "position_id": self.position_id,
            "direction": self.direction,
            "status": self.status,
            "opened_qty": self.opened_qty,
            "remaining_qty": self.remaining_qty,
            "avg_entry_price": self.avg_entry_price,
            "accrued_entry_fee": self.accrued_entry_fee,
            "fees_paid_total": self.fees_paid_total,
            "realized_pnl": self.realized_pnl,
            "opened_event_anchor": (
                jsonable_copy(self.opened_event_anchor)
                if self.opened_event_anchor is not None else None),
            "stream_epoch": self.stream_epoch,
            "last_transition_anchor": (
                jsonable_copy(self.last_transition_anchor)
                if self.last_transition_anchor is not None else None),
            "pnl_unresolved": self.pnl_unresolved,
            "closed_by": self.closed_by,
        }


@dataclass(frozen=True)
class PortfolioView:
    """Read-only снимок ЭКЗЕМПЛЯРА — единственный публичный канал данных
    VPM для glue-адаптера RiskContext (VP-4; RISK_GATE_INTEGRATION_
    CONTRACT §3; PD-16). Значение ЛИБО достоверно вычислено, ЛИБО None
    с причиной из закрытого словаря — НИКОГДА ноль вместо отсутствия
    данных (AI-13). Экспозиция — GROSS NON-NEGATIVE (PD-10, H.7.3.5)."""

    runtime_instance_id: str
    active_positions_count: int
    instrument_positions_count: int
    instrument_exposure: Optional[float]
    total_exposure: Optional[float]
    period_pnl: float
    consecutive_losses: int
    unrealized_pnl: Optional[float]
    freshness: Mapping
    completeness: Mapping

    def __post_init__(self) -> None:
        if not isinstance(self.runtime_instance_id, str) or \
                not self.runtime_instance_id:
            _fail("PortfolioView.runtime_instance_id: ожидается непустая "
                  "строка")
        for name in ("active_positions_count", "instrument_positions_count",
                     "consecutive_losses"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or \
                    value < 0:
                _fail(f"PortfolioView.{name}: ожидается int ≥ 0; получено "
                      f"{value!r}")
        for name in ("period_pnl",):
            if not is_finite_number(getattr(self, name)):
                _fail(f"PortfolioView.{name}: ожидается конечное число "
                      "(всегда определено — 0 при новой эпохе; PD-14)")
        for name in ("instrument_exposure", "total_exposure",
                     "unrealized_pnl"):
            value = getattr(self, name)
            if value is None:
                continue
            if not is_finite_number(value):
                _fail(f"PortfolioView.{name}: ожидается конечное число или "
                      f"None (NaN/±Infinity запрещены; H.7.2 RiskContext); "
                      f"получено {value!r}")
        exposure = self.instrument_exposure
        if exposure is not None and exposure < 0:
            _fail("PortfolioView.instrument_exposure: GROSS NON-NEGATIVE "
                  f"(PD-10, H.7.3.5) — отрицательное значение запрещено; "
                  f"получено {exposure!r}")
        total = self.total_exposure
        if total is not None and total < 0:
            _fail("PortfolioView.total_exposure: GROSS NON-NEGATIVE "
                  f"(PD-10, H.7.3.5); получено {total!r}")
        _freeze_mapping_field(self.freshness, "PortfolioView.freshness",
                              nullable=False)
        _freeze_mapping_field(self.completeness,
                              "PortfolioView.completeness", nullable=False)
        for reason in self.completeness:
            if reason not in D.PORTFOLIO_VIEW_COMPLETENESS_REASONS:
                _fail(f"PortfolioView.completeness: причина {reason!r} "
                      "вне закрытого словаря "
                      f"{list(D.PORTFOLIO_VIEW_COMPLETENESS_REASONS)}")

    def as_dict(self) -> Mapping:
        return {
            "runtime_instance_id": self.runtime_instance_id,
            "active_positions_count": self.active_positions_count,
            "instrument_positions_count": self.instrument_positions_count,
            "instrument_exposure": self.instrument_exposure,
            "total_exposure": self.total_exposure,
            "period_pnl": self.period_pnl,
            "consecutive_losses": self.consecutive_losses,
            "unrealized_pnl": self.unrealized_pnl,
            "freshness": jsonable_copy(self.freshness),
            "completeness": jsonable_copy(self.completeness),
        }


__all__ = [
    "SlotIdentity", "VirtualPosition", "PositionTransition",
    "PositionView", "PortfolioView",
    "CLOSED_BY_SIGNAL", "CLOSED_BY_RESET_CLEARING", "CLOSED_BY_VALUES",
    "STATE_SNAPSHOT_FIELDS", "TRANSITION_IDENTITY_FIELDS",
]
