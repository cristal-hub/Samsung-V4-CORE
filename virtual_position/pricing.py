# virtual_position/pricing.py
# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION. Group C — МОДЕЛЬ ЦЕНЫ
# (VP-5 ExecutionPrice / VP-6 ReferencePrice / VP-1 MarketDataView;
# PD-6/PD-7/PD-9/PD-15; EXECUTION_PRICE_PROVENANCE_CONTRACT §2–§6;
# EVENT_ORDERING_AND_FRESHNESS_PROTOCOL §4).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# ПРАВИЛА:
#   * ExecutionPrice — ЕДИНСТВЕННАЯ цена переходов OPENED/CLOSED;
#     OWNER_EXPLICIT; конструируется ДОВЕРЕННЫМ provider'ом (glue), НЕ
#     VPM; валидация при конструировании fail-closed (§2.2); identity
#     execution_price_sha256 верифицируется (§2.3).
#   * Причинность цены — ТОЛЬКО по якорям сигнала (Блокер №2; БЕЗ
#     watermark-зависимости): эпоха; decision-связь; state_version ≥
#     S.state_version_after; price_source_policy {SAME_EVENT_LATER_POINT,
#     LATER_EVENT} согласован с event-якорями (§3.4).
#   * ReferencePrice — mark ТОЛЬКО для снимков (unrealized PnL /
#     exposure); НИКОГДА не цена перехода; конвертация в ExecutionPrice
#     запрещена (PD-6; FORBIDDEN_PRICE_FALLBACKS).
#   * MarketDataView — ТОЛЬКО диагностический контекст; НЕ источник
#     цены; неполнота фотографируется, не заполняется.
#   * Никаких fallback'ов (FORBIDDEN_PRICE_FALLBACKS недостижимы); нет
#     look-ahead вне LATER_EVENT-политики; нет системных часов/эвристик
#     времени в причинности.
#   * NQ-5: provider-метка проверяется против ЯВНО зарегистрированного
#     списка (price_policy.provider_versions) — проверка на apply
#     (PRICE_VALIDATION_FAILED).
#   * PD-7: VPM НЕ округляет; tick_size/price_precision — только
#     ВАЛИДАЦИЯ (несоответствие → PRICE_PRECISION_MISMATCH).
#
# Только stdlib + принятая база H.2.

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping, Optional

from validators.canonical import canonical_sha256
from validators.immutability import deep_freeze, jsonable_copy

from . import dictionaries as D
from .canonical import (
    is_hex64,
    is_positive_finite_number,
    price_precision_violation,
    tick_size_violation,
)
from .errors import PositionInputError


def _require_mapping_optional(value: Any, field_name: str,
                              required_keys: tuple) -> Optional[Mapping]:
    """Provenance-маппинг (slippage/normalization): None или Mapping с
    обязательной формой {applied: bool, method: str|None,
    provider_version: str} (EXECUTION_PRICE_PROVENANCE_CONTRACT §2.1)."""
    if value is None:
        return None
    if not isinstance(value, Mapping):
        raise PositionInputError(
            f"ExecutionPrice.{field_name}: ожидается Mapping или None; "
            f"получено {type(value).__name__}")
    if set(value.keys()) != set(required_keys):
        raise PositionInputError(
            f"ExecutionPrice.{field_name}: ожидается РОВНО ключи "
            f"{sorted(required_keys)}; получено {sorted(value.keys())}")
    if not isinstance(value["applied"], bool):
        raise PositionInputError(
            f"ExecutionPrice.{field_name}.applied: ожидается bool; "
            f"получено {value['applied']!r}")
    if value["method"] is not None and \
            (not isinstance(value["method"], str) or not value["method"]):
        raise PositionInputError(
            f"ExecutionPrice.{field_name}.method: ожидается непустая "
            f"строка или None; получено {value['method']!r}")
    if not isinstance(value["provider_version"], str) or \
            not value["provider_version"]:
        raise PositionInputError(
            f"ExecutionPrice.{field_name}.provider_version: ожидается "
            f"непустая строка; получено {value['provider_version']!r}")
    return deep_freeze(jsonable_copy(dict(value)))


EXECUTION_PRICE_IDENTITY_FIELDS: tuple = (
    "price", "price_basis", "source", "price_time", "time_policy",
    "stream_epoch", "state_version", "event_id", "sequence_number",
    "signal_decision_sha256", "price_source_policy", "causality_token",
    "slippage", "normalization",
)


@dataclass(frozen=True)
class ExecutionPrice:
    """VP-5 — единственная цена перехода OPENED/CLOSED (OWNER_EXPLICIT;
    доверенный provider через glue; PD-6). Конструктор валидирует
    §2.2 fail-closed и верифицирует execution_price_sha256 (§2.3);
    processing timestamp в identity ОТСУТСТВУЕТ (V-9=B)."""

    price: float
    price_basis: str
    source: str
    price_time: Optional[str]
    time_policy: str
    stream_epoch: int
    state_version: int
    event_id: str
    sequence_number: int
    signal_decision_sha256: str
    price_source_policy: str
    causality_token: str
    slippage: Optional[Mapping]
    normalization: Optional[Mapping]
    execution_price_sha256: str

    def __post_init__(self) -> None:
        # --- §2.2 валидация (fail-closed) --------------------------------
        if not is_positive_finite_number(self.price):
            raise PositionInputError(
                "ExecutionPrice.price: ожидается конечное число > 0 "
                "(bool/NaN/±Infinity запрещены; PD-7: без округления "
                f"VPM); получено {self.price!r}")
        object.__setattr__(self, "price", float(self.price))
        if self.price_basis != D.OWNER_EXPLICIT:
            raise PositionInputError(
                "ExecutionPrice.price_basis: единственный допустимый "
                f"базис перехода v1 — OWNER_EXPLICIT (PD-6); получено "
                f"{self.price_basis!r}")
        if not isinstance(self.source, str) or not self.source:
            raise PositionInputError(
                "ExecutionPrice.source: ожидается непустая строка "
                f"(метка доверенного provider'а); получено {self.source!r}")
        if self.time_policy == D.EVENT_TIME_PROVIDED:
            if not isinstance(self.price_time, str) or not self.price_time:
                raise PositionInputError(
                    "ExecutionPrice.price_time: при "
                    "time_policy=EVENT_TIME_PROVIDED обязателен непустой "
                    "event-time (ISO-8601 UTC, данные владельца); "
                    f"получено {self.price_time!r}")
        elif self.time_policy == D.EVENT_TIME_ABSENT_DECLARED:
            if self.price_time is not None:
                raise PositionInputError(
                    "ExecutionPrice.price_time: при "
                    "time_policy=EVENT_TIME_ABSENT_DECLARED значение "
                    f"обязано быть None; получено {self.price_time!r}")
        else:
            raise PositionInputError(
                "ExecutionPrice.time_policy: вне закрытого словаря "
                f"{list(D.TIME_POLICY_VALUES)}; получено "
                f"{self.time_policy!r}")
        for name in ("stream_epoch", "state_version", "sequence_number"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or \
                    value < 1:
                raise PositionInputError(
                    f"ExecutionPrice.{name}: ожидается int ≥ 1 (bool "
                    f"запрещён); получено {value!r}")
        if not is_hex64(self.signal_decision_sha256):
            raise PositionInputError(
                "ExecutionPrice.signal_decision_sha256: ожидается SHA-256 "
                f"hexdigest; получено {self.signal_decision_sha256!r}")
        if self.price_source_policy not in D.PRICE_SOURCE_POLICY_VALUES:
            raise PositionInputError(
                "ExecutionPrice.price_source_policy: вне закрытого "
                f"словаря {list(D.PRICE_SOURCE_POLICY_VALUES)}; получено "
                f"{self.price_source_policy!r}")
        if not isinstance(self.causality_token, str) or \
                not self.causality_token:
            raise PositionInputError(
                "ExecutionPrice.causality_token: ожидается непустая "
                "детерминированная метка provider'а; получено "
                f"{self.causality_token!r}")
        object.__setattr__(
            self, "slippage",
            _require_mapping_optional(self.slippage, "slippage",
                                      ("applied", "method",
                                       "provider_version")))
        object.__setattr__(
            self, "normalization",
            _require_mapping_optional(self.normalization, "normalization",
                                      ("applied", "method", "tick_size",
                                       "provider_version")))
        # --- §2.3 identity (fail-closed) ---------------------------------
        if not is_hex64(self.execution_price_sha256):
            raise PositionInputError(
                "ExecutionPrice.execution_price_sha256: ожидается SHA-256 "
                f"hexdigest; получено {self.execution_price_sha256!r}")
        expected = canonical_sha256({
            key: jsonable_copy(getattr(self, key))
            for key in EXECUTION_PRICE_IDENTITY_FIELDS
        })
        if self.execution_price_sha256 != expected:
            raise PositionInputError(
                "ExecutionPrice.execution_price_sha256 не соответствует "
                f"canonical payload (ожидается {expected!r}; получено "
                f"{self.execution_price_sha256!r}; sha вычисляется от "
                "canonical payload §2.3 БЕЗ processing timestamp — V-9=B)")

    def identity_payload(self) -> Mapping:
        return {key: jsonable_copy(getattr(self, key))
                for key in EXECUTION_PRICE_IDENTITY_FIELDS}

    def as_dict(self) -> Mapping:
        payload = self.identity_payload()
        payload["execution_price_sha256"] = self.execution_price_sha256
        return payload


def execution_price_sha256_of(payload: Mapping) -> str:
    """Вычисление identity-хеша по payload §2.3 (используется provider-глю
    и тестовыми фабриками; VPM только верифицирует)."""
    missing = [key for key in EXECUTION_PRICE_IDENTITY_FIELDS
               if key not in payload]
    if missing:
        raise PositionInputError(
            f"execution_price payload: отсутствуют поля {missing}")
    return canonical_sha256({
        key: jsonable_copy(payload[key])
        for key in EXECUTION_PRICE_IDENTITY_FIELDS
    })


REFERENCE_PRICE_IDENTITY_FIELDS: tuple = (
    "price", "source", "stream_epoch", "state_version",
)


@dataclass(frozen=True)
class ReferencePrice:
    """VP-6 — mark для снимков (unrealized PnL, exposure; PD-9/PD-10
    GROSS). НИКОГДА не цена перехода; конвертация в ExecutionPrice
    запрещена; недоступность/невалидность в снимках → None + причина,
    никогда ноль (PD-10 §7; AI-13)."""

    price: float
    source: str
    stream_epoch: int
    state_version: int
    reference_price_sha256: str

    def __post_init__(self) -> None:
        if not is_positive_finite_number(self.price):
            raise PositionInputError(
                "ReferencePrice.price: ожидается конечное число > 0 "
                f"(bool/NaN/±Infinity запрещены); получено {self.price!r}")
        object.__setattr__(self, "price", float(self.price))
        if not isinstance(self.source, str) or not self.source:
            raise PositionInputError(
                "ReferencePrice.source: ожидается непустая строка "
                f"(метка provider'а); получено {self.source!r}")
        for name in ("stream_epoch", "state_version"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or \
                    value < 1:
                raise PositionInputError(
                    f"ReferencePrice.{name}: ожидается int ≥ 1; получено "
                    f"{value!r}")
        if not is_hex64(self.reference_price_sha256):
            raise PositionInputError(
                "ReferencePrice.reference_price_sha256: ожидается SHA-256 "
                f"hexdigest; получено {self.reference_price_sha256!r}")
        expected = canonical_sha256({
            key: jsonable_copy(getattr(self, key))
            for key in REFERENCE_PRICE_IDENTITY_FIELDS
        })
        if self.reference_price_sha256 != expected:
            raise PositionInputError(
                "ReferencePrice.reference_price_sha256 не соответствует "
                f"canonical payload (ожидается {expected!r}; получено "
                f"{self.reference_price_sha256!r})")

    def as_dict(self) -> Mapping:
        return {
            "price": self.price,
            "source": self.source,
            "stream_epoch": self.stream_epoch,
            "state_version": self.state_version,
            "reference_price_sha256": self.reference_price_sha256,
        }


def reference_price_sha256_of(payload: Mapping) -> str:
    missing = [key for key in REFERENCE_PRICE_IDENTITY_FIELDS
               if key not in payload]
    if missing:
        raise PositionInputError(
            f"reference_price payload: отсутствуют поля {missing}")
    return canonical_sha256({
        key: jsonable_copy(payload[key])
        for key in REFERENCE_PRICE_IDENTITY_FIELDS
    })


@dataclass(frozen=True)
class MarketDataView:
    """VP-1 — справочный диагностический контекст (glue из state_payload
    H.3). НЕ источник цены перехода (PD-6); VPM НЕ выбирает из него
    цену; неполнота фотографируется, не заполняется. Поля — только
    якоря/метка/произвольный JSON-payload владельца; ценовых полей НЕ
    существует (структурный запрет подмены MARK → EXECUTION)."""

    stream_epoch: Optional[int]
    state_version: Optional[int]
    source: Optional[str]
    payload: Mapping

    def __post_init__(self) -> None:
        for name in ("stream_epoch", "state_version"):
            value = getattr(self, name)
            if value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, int) or \
                    value < 1:
                raise PositionInputError(
                    f"MarketDataView.{name}: ожидается int ≥ 1 или None; "
                    f"получено {value!r}")
        if self.source is not None and \
                (not isinstance(self.source, str) or not self.source):
            raise PositionInputError(
                "MarketDataView.source: ожидается непустая строка или "
                f"None; получено {self.source!r}")
        if not isinstance(self.payload, Mapping):
            raise PositionInputError(
                "MarketDataView.payload: ожидается Mapping; получено "
                f"{type(self.payload).__name__}")
        try:
            object.__setattr__(
                self, "payload",
                deep_freeze(jsonable_copy(dict(self.payload))))
        except Exception as exc:
            raise PositionInputError(
                f"MarketDataView.payload: значение не канонизируется "
                f"(JSON-совместимость обязательна): {exc}")

    def as_dict(self) -> Mapping:
        return {
            "stream_epoch": self.stream_epoch,
            "state_version": self.state_version,
            "source": self.source,
            "payload": jsonable_copy(self.payload),
        }


# --- причинность цены (EXECUTION_PRICE_PROVENANCE_CONTRACT §3) ------------


class PriceRejection(Exception):
    """Внутренний носитель причины семантического отказа цены (reason из
    закрытого словаря POSITION_DATA_UNAVAILABLE_REASONS). Преобразуется
    менеджером в диагностический переход EXECUTION_PRICE_REJECTED; НЕ
    является публичным исключением (public API — диагностический исход)."""

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason


def validate_execution_price_causality(execution_price: ExecutionPrice,
                                       signal, *, policy) -> None:
    """Семантическая валидация цены ПО ЯКОРЯМ СИГНАЛА (§3; БЕЗ
    watermark-зависимости — Блокер №2). Нарушение → PriceRejection с
    reason из закрытого словаря; структурные дефекты объекта невозможны
    (конструктор fail-closed).

    Правила:
      1. epoch: execution_price.stream_epoch == signal.stream_epoch
         (строго; иначе PRICE_EPOCH_MISMATCH);
      2. принадлежность: signal_decision_sha256 == signal.decision_sha256
         (иначе PRICE_SIGNAL_MISMATCH);
      3. не-раньше-сигнала: state_version ≥ signal.state_version_after
         (иначе PRICE_CAUSALITY_REJECTED); верхней границы НЕТ;
      4. price_source_policy согласован с якорями события:
         SAME_EVENT_LATER_POINT — те же event_id/sequence_number;
         LATER_EVENT — sequence_number > S.sequence_number И
         state_version > S.state_version_after в той же эпохе;
         прочие сочетания → PRICE_CAUSALITY_REJECTED;
      5. NQ-5: price.source зарегистрирован в
         price_policy.provider_versions (иначе PRICE_VALIDATION_FAILED);
      6. PD-7: tick_size/price_precision (если заданы) — иначе
         PRICE_PRECISION_MISMATCH.
    """
    if execution_price.stream_epoch != signal.stream_epoch:
        raise PriceRejection(
            D.PRICE_EPOCH_MISMATCH,
            f"ExecutionPrice.stream_epoch "
            f"{execution_price.stream_epoch} != signal.stream_epoch "
            f"{signal.stream_epoch} (§3.1: эпоха цены == эпохе сигнала)")
    if execution_price.signal_decision_sha256 != signal.decision_sha256:
        raise PriceRejection(
            D.PRICE_SIGNAL_MISMATCH,
            "ExecutionPrice.signal_decision_sha256 != signal.decision_sha256 "
            "(§3.2: цена привязана к исходному решению сигнала)")
    if execution_price.state_version < signal.state_version_after:
        raise PriceRejection(
            D.PRICE_CAUSALITY_REJECTED,
            f"ExecutionPrice.state_version {execution_price.state_version} "
            f"< signal.state_version_after {signal.state_version_after} "
            "(§3.3: цена до сигнала = look-ahead)")
    if execution_price.price_source_policy == D.SAME_EVENT_LATER_POINT:
        if execution_price.event_id != signal.event_id or \
                execution_price.sequence_number != signal.sequence_number:
            raise PriceRejection(
                D.PRICE_CAUSALITY_REJECTED,
                "price_source_policy=SAME_EVENT_LATER_POINT требует "
                "event_id/sequence_number ТОГО ЖЕ события "
                f"(price: {execution_price.event_id!r}/"
                f"{execution_price.sequence_number}; signal: "
                f"{signal.event_id!r}/{signal.sequence_number})")
    elif execution_price.price_source_policy == D.LATER_EVENT:
        if execution_price.sequence_number <= signal.sequence_number or \
                execution_price.state_version <= signal.state_version_after:
            raise PriceRejection(
                D.PRICE_CAUSALITY_REJECTED,
                "price_source_policy=LATER_EVENT требует СТРОГО "
                "последующего события той же эпохи (sequence_number > "
                f"{signal.sequence_number} И state_version > "
                f"{signal.state_version_after}; получено "
                f"{execution_price.sequence_number}/"
                f"{execution_price.state_version})")
    else:  # защита глубины; конструктор уже исключает
        raise PriceRejection(
            D.PRICE_CAUSALITY_REJECTED,
            f"price_source_policy {execution_price.price_source_policy!r} "
            "вне закрытого словаря")
    if not policy.provider_registered(execution_price.source):
        raise PriceRejection(
            D.PRICE_VALIDATION_FAILED,
            f"ExecutionPrice.source {execution_price.source!r} не "
            "зарегистрирован среди доверенных provider'ов "
            f"{list(policy.price_policy.provider_versions)} (NQ-5: явная "
            "регистрация; скрытые default/fallback запрещены)")
    precision = policy.precision_policy
    if precision.tick_size is not None and \
            tick_size_violation(execution_price.price, precision.tick_size):
        raise PriceRejection(
            D.PRICE_PRECISION_MISMATCH,
            f"ExecutionPrice.price {execution_price.price} не кратен "
            f"tick_size {precision.tick_size} (PD-7: нормализация — "
            "только upstream с provenance)")
    if precision.price_precision is not None and \
            price_precision_violation(execution_price.price,
                                      precision.price_precision):
        raise PriceRejection(
            D.PRICE_PRECISION_MISMATCH,
            f"ExecutionPrice.price {execution_price.price} длиннее "
            f"price_precision {precision.price_precision} (PD-7)")


__all__ = [
    "ExecutionPrice", "ReferencePrice", "MarketDataView",
    "PriceRejection", "validate_execution_price_causality",
    "execution_price_sha256_of", "reference_price_sha256_of",
    "EXECUTION_PRICE_IDENTITY_FIELDS", "REFERENCE_PRICE_IDENTITY_FIELDS",
]
