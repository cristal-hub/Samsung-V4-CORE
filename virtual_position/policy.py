# virtual_position/policy.py
# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION. Group B — ПОЛИТИКА ОПЕРАЦИИ
# (VP-2; DATA_CONTRACTS_H7_3 §6; ACCOUNTING_MODEL §1–§2; PD-3/PD-4/
# PD-6/PD-7/PD-8/PD-10/PD-11/PD-12/PD-14; NQ-5/NQ-8).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# ПРАВИЛА:
#   * PositionOperationPolicy — frozen-данные владельца; ВСЕ значения
#     явные; никаких эвристик и скрытых дефолтов (ARCHITECTURE §4).
#   * Неполная/некорректная политика → PositionConfigError при
#     конструировании (fail-closed; PD-8: ОБЕ fees-суммы обязательны,
#     отсутствие ≠ 0; явный 0 допустим).
#   * position_config_sha256 = canonical_sha256(payload всех блоков без
#     самого поля) — детерминированный (N-22); конструктор верифицирует
#     (fail-closed: политика с произвольным sha не существует).
#   * Смена position_config_sha256 при непустом state-registry →
#     PositionConfigError (PD-17) — проверка в manager.set_policy
#     (окно NQ-8: пустой реестр после подтверждённого RESET).
#   * Никакой динамической смены параметров посреди обработки событий
#     (ТЗ Group B п.10): реестры запрещают смену при непустом
#     реестре эпохи.
#   * FORBIDDEN_QUANTITY_SOURCES недостижимы: quantity_policy допускает
#     ТОЛЬКО OWNER_FIXED_VALUE/OWNER_MAPPING (PD-4).
#   * provider_versions — ЯВНАЯ регистрация доверенного provider'а
#     (NQ-5): непустой список source-меток; ExecutionPrice.source вне
#     списка → EXECUTION_PRICE_REJECTED/PRICE_VALIDATION_FAILED.
#
# Только stdlib + принятая база H.2.

from __future__ import annotations

import math
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping, Optional

from validators.canonical import canonical_sha256
from validators.immutability import deep_freeze, jsonable_copy

from . import dictionaries as D
from .canonical import (
    is_hex64,
    is_non_negative_finite_number,
    is_positive_finite_number,
)
from .errors import PositionConfigError


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value:
        raise PositionConfigError(
            f"PositionOperationPolicy.{field_name}: ожидается непустая "
            f"строка; получено {value!r}")
    return value


def _require_str_enum(value: Any, field_name: str, allowed: tuple) -> str:
    _require_non_empty_str(value, field_name)
    if value not in allowed:
        raise PositionConfigError(
            f"PositionOperationPolicy.{field_name} {value!r} вне "
            f"закрытого словаря {list(allowed)} (дополнительные значения "
            "запрещены — расширение словаря: отдельное решение владельца)")
    return value


def _require_version(value: Any, field_name: str) -> str:
    return _require_non_empty_str(value, field_name)


def _require_fee_amount(value: Any, field_name: str) -> float:
    """Обязательная сумма комиссии: конечное ≥ 0; ОТСУТСТВИЕ ≠ 0
    (PD-8: None/missing → PositionConfigError)."""
    if value is None:
        raise PositionConfigError(
            f"PositionOperationPolicy.{field_name}: ОБЯЗАТЕЛЬНОЕ поле "
            "(PD-8); отсутствие поля не эквивалентно нулю — явная сумма "
            "владельца обязательна (явный 0 допустим)")
    if not is_non_negative_finite_number(value):
        raise PositionConfigError(
            f"PositionOperationPolicy.{field_name}: ожидается конечное "
            f"число ≥ 0 (bool/NaN/±Infinity запрещены); получено "
            f"{value!r}")
    return float(value)


def _freeze_mapping(value: Mapping, field_name: str) -> Mapping:
    if not isinstance(value, Mapping):
        raise PositionConfigError(
            f"PositionOperationPolicy.{field_name}: ожидается Mapping; "
            f"получено {type(value).__name__}")
    try:
        return deep_freeze(jsonable_copy(dict(value)))
    except Exception as exc:
        raise PositionConfigError(
            f"PositionOperationPolicy.{field_name}: значение не "
            f"канонизируется (JSON-совместимость обязательна): {exc}")


def _require_mapping_str_str(value: Any, field_name: str,
                             allowed_values: tuple) -> Mapping:
    frozen = _freeze_mapping(value, field_name)
    for key, item in frozen.items():
        if not isinstance(key, str) or not key:
            raise PositionConfigError(
                f"PositionOperationPolicy.{field_name}: ключи — непустые "
                f"строки; получен ключ {key!r}")
        if not isinstance(item, str) or item not in allowed_values:
            raise PositionConfigError(
                f"PositionOperationPolicy.{field_name}[{key!r}]: значение "
                f"{item!r} вне закрытого словаря {list(allowed_values)}")
    return frozen


# --- блоки политики (frozen dataclass; состав — DATA_CONTRACTS §6) -------


@dataclass(frozen=True)
class DirectionPolicy:
    """PD-3: направление ТОЛЬКО явным OWNER_MAPPING по slot-scope;
    auto-LONG/вывод из типа сигнала ЗАПРЕЩЕНЫ (ACCOUNTING_MODEL §1;
    VIRTUAL_POSITION_MODEL §3). mappings — явные метки владельца:
    ключ — slot-scope селектор (в v1 — instrument_id; slot 1:1 к
    инструменту), значение ∈ {LONG, SHORT}; отсутствующий ключ →
    диагностический DIRECTION_UNAVAILABLE (никакого дефолта)."""
    mode: str
    mappings: Mapping
    direction_policy_version: str

    def __post_init__(self) -> None:
        _require_str_enum(self.mode, "direction_policy.mode",
                          D.DIRECTION_POLICY_MODE_VALUES)
        object.__setattr__(
            self, "mappings",
            _require_mapping_str_str(self.mappings,
                                     "direction_policy.mappings",
                                     D.POSITION_DIRECTION_VALUES))
        _require_version(self.direction_policy_version,
                         "direction_policy.direction_policy_version")

    def as_dict(self) -> Mapping:
        return {
            "mode": self.mode,
            "mappings": jsonable_copy(self.mappings),
            "direction_policy_version": self.direction_policy_version,
        }


@dataclass(frozen=True)
class QuantityPolicy:
    """PD-4: количество ТОЛЬКО явной конфигурацией
    (OWNER_FIXED_VALUE | OWNER_MAPPING); конечное float > 0;
    FORBIDDEN_QUANTITY_SOURCES запрещены и структурно недостижимы
    (ACCOUNTING_MODEL §1). Ключ OWNER_MAPPING — slot-scope селектор
    (в v1 — instrument_id); отсутствующий ключ → QUANTITY_UNAVAILABLE."""
    mode: str
    fixed_value: Optional[float]
    mappings: Mapping
    quantity_policy_version: str

    def __post_init__(self) -> None:
        _require_str_enum(self.mode, "quantity_policy.mode",
                          D.QUANTITY_POLICY_MODE_VALUES)
        if self.mode == D.POLICY_MODE_OWNER_FIXED_VALUE:
            if not is_positive_finite_number(self.fixed_value):
                raise PositionConfigError(
                    "PositionOperationPolicy.quantity_policy.fixed_value: "
                    "ожидается конечное число > 0 (PD-4); получено "
                    f"{self.fixed_value!r}")
            object.__setattr__(self, "fixed_value", float(self.fixed_value))
        else:
            if self.fixed_value is not None:
                raise PositionConfigError(
                    "PositionOperationPolicy.quantity_policy.fixed_value: "
                    "при mode=OWNER_MAPPING значение должно быть None "
                    "(никаких скрытых дефолтов); получено "
                    f"{self.fixed_value!r}")
        object.__setattr__(
            self, "mappings",
            _freeze_mapping(self.mappings, "quantity_policy.mappings"))
        if self.mode == D.POLICY_MODE_OWNER_MAPPING:
            if len(self.mappings) == 0:
                raise PositionConfigError(
                    "PositionOperationPolicy.quantity_policy.mappings: "
                    "mode=OWNER_MAPPING требует непустой явный маппинг "
                    "(PD-4; отсутствие данных → диагностический отказ, "
                    "не дефолт)")
            for key, item in self.mappings.items():
                if not isinstance(key, str) or not key:
                    raise PositionConfigError(
                        "PositionOperationPolicy.quantity_policy.mappings:"
                        f" ключи — непустые строки; получен ключ {key!r}")
                if not is_positive_finite_number(item):
                    raise PositionConfigError(
                        "PositionOperationPolicy.quantity_policy."
                        f"mappings[{key!r}]: ожидается конечное число > 0 "
                        f"(PD-4); получено {item!r}")
        _require_version(self.quantity_policy_version,
                         "quantity_policy.quantity_policy_version")

    def as_dict(self) -> Mapping:
        return {
            "mode": self.mode,
            "fixed_value": self.fixed_value,
            "mappings": jsonable_copy(self.mappings),
            "quantity_policy_version": self.quantity_policy_version,
        }


@dataclass(frozen=True)
class PricePolicy:
    """PD-6/NQ-5: basis ТОЛЬКО OWNER_EXPLICIT; provider_versions —
    явная регистрация доверенного provider'а (непустой список
    source-меток; ExecutionPrice.source вне списка → отказ цены)."""
    basis: str
    provider_versions: tuple
    price_policy_version: str

    def __post_init__(self) -> None:
        _require_str_enum(self.basis, "price_policy.basis",
                          D.PRICE_POLICY_BASIS_VALUES)
        if not isinstance(self.provider_versions, tuple) or \
                len(self.provider_versions) == 0:
            raise PositionConfigError(
                "PositionOperationPolicy.price_policy.provider_versions: "
                "обязателен НЕПУСТОЙ кортеж source-меток доверенного "
                "provider'а (NQ-5 — явная регистрация; неявный provider "
                "по умолчанию запрещён)")
        for item in self.provider_versions:
            _require_non_empty_str(item, "price_policy.provider_versions[]")
        if len(set(self.provider_versions)) != len(self.provider_versions):
            raise PositionConfigError(
                "PositionOperationPolicy.price_policy.provider_versions: "
                "дубликаты source-меток запрещены")
        if tuple(self.provider_versions) != tuple(
                sorted(self.provider_versions)):
            raise PositionConfigError(
                "PositionOperationPolicy.price_policy.provider_versions: "
                "ожидается lex-порядок (детерминизм)")
        _require_version(self.price_policy_version,
                         "price_policy.price_policy_version")

    def as_dict(self) -> Mapping:
        return {
            "basis": self.basis,
            "provider_versions": list(self.provider_versions),
            "price_policy_version": self.price_policy_version,
        }


@dataclass(frozen=True)
class PrecisionPolicy:
    """PD-7: ROUNDING_POLICY = NONE — VPM не округляет/не квантует;
    tick_size/price_precision — НЕобязательные валидационные пороги
    (None → проверка не выполняется); несоответствие →
    PRICE_PRECISION_MISMATCH (EXECUTION_PRICE_REJECTED)."""
    rounding: str
    tick_size: Optional[float]
    price_precision: Optional[int]
    precision_policy_version: str

    def __post_init__(self) -> None:
        _require_str_enum(self.rounding, "precision_policy.rounding",
                          D.ROUNDING_POLICY_VALUES)
        if self.tick_size is not None:
            if not is_positive_finite_number(self.tick_size):
                raise PositionConfigError(
                    "PositionOperationPolicy.precision_policy.tick_size: "
                    f"ожидается конечное число > 0 или None; получено "
                    f"{self.tick_size!r}")
            object.__setattr__(self, "tick_size", float(self.tick_size))
        if self.price_precision is not None:
            if isinstance(self.price_precision, bool) or \
                    not isinstance(self.price_precision, int) or \
                    self.price_precision < 0:
                raise PositionConfigError(
                    "PositionOperationPolicy.precision_policy."
                    "price_precision: ожидается int ≥ 0 или None; "
                    f"получено {self.price_precision!r}")
        _require_version(self.precision_policy_version,
                         "precision_policy.precision_policy_version")

    def as_dict(self) -> Mapping:
        return {
            "rounding": self.rounding,
            "tick_size": self.tick_size,
            "price_precision": self.price_precision,
            "precision_policy_version": self.precision_policy_version,
        }


@dataclass(frozen=True)
class FeesPolicy:
    """PD-8 (fees-модель v1.3, CORRECTION-3): mode=PER_TRANSITION_AMOUNT;
    entry_fee_amount и exit_fee_amount — ОБЯЗАТЕЛЬНЫЕ суммы
    (отсутствие ≠ 0 → PositionConfigError; явный 0 допустим)."""
    mode: str
    entry_fee_amount: float
    exit_fee_amount: float
    fee_policy_version: str

    def __post_init__(self) -> None:
        _require_str_enum(self.mode, "fees_policy.mode",
                          D.FEES_POLICY_MODE_VALUES)
        object.__setattr__(
            self, "entry_fee_amount",
            _require_fee_amount(self.entry_fee_amount,
                                "fees_policy.entry_fee_amount"))
        object.__setattr__(
            self, "exit_fee_amount",
            _require_fee_amount(self.exit_fee_amount,
                                "fees_policy.exit_fee_amount"))
        _require_version(self.fee_policy_version,
                         "fees_policy.fee_policy_version")

    def as_dict(self) -> Mapping:
        return {
            "mode": self.mode,
            "entry_fee_amount": self.entry_fee_amount,
            "exit_fee_amount": self.exit_fee_amount,
            "fee_policy_version": self.fee_policy_version,
        }


@dataclass(frozen=True)
class UnitsPolicy:
    """PD-12: явные метки единиц владельца; автоконвертация валют
    отсутствует; арифметика безразмерная; несовместимость → агрегат
    недоступен (None + причина), никогда «пересчёт по курсу»."""
    quantity_unit: str
    price_currency: str
    value_unit: str
    units_policy_version: str

    def __post_init__(self) -> None:
        _require_non_empty_str(self.quantity_unit,
                               "units_policy.quantity_unit")
        _require_non_empty_str(self.price_currency,
                               "units_policy.price_currency")
        _require_non_empty_str(self.value_unit, "units_policy.value_unit")
        _require_version(self.units_policy_version,
                         "units_policy.units_policy_version")

    def as_dict(self) -> Mapping:
        return {
            "quantity_unit": self.quantity_unit,
            "price_currency": self.price_currency,
            "value_unit": self.value_unit,
            "units_policy_version": self.units_policy_version,
        }


@dataclass(frozen=True)
class OpenPositionPolicy:
    """PD-2: ENTRY при открытом вхождении слота — диагностический
    no-op ENTRY_IGNORED_POSITION_OPEN (без пирамидинга/усреднения)."""
    mode: str

    def __post_init__(self) -> None:
        _require_str_enum(self.mode, "open_position_policy.mode",
                          D.OPEN_POSITION_POLICY_MODE_VALUES)

    def as_dict(self) -> Mapping:
        return {"mode": self.mode}


@dataclass(frozen=True)
class ResetClearingPolicy:
    """PD-11: RESET при открытой позиции — RESET_CLEARING
    WITHOUT_REALIZATION (без цены/комиссии/PnL; pnl_unresolved=True)."""
    mode: str

    def __post_init__(self) -> None:
        _require_str_enum(self.mode, "reset_clearing_policy.mode",
                          D.RESET_CLEARING_POLICY_MODE_VALUES)

    def as_dict(self) -> Mapping:
        return {"mode": self.mode}


@dataclass(frozen=True)
class ValuationPolicy:
    """PD-10 (GROSS NON-NEGATIVE EXPOSURE, H.7.3.5): база — MARK_PRICE;
    scope — ОДИН runtime_instance_id; FLAT ⇒ 0 ТОЛЬКО при
    подтверждении (ZERO_WHEN_CONFIRMED); кросс-экземплярное
    агрегирование НЕ реализуется (V-10 отложено)."""
    exposure_basis: str
    scope: str
    flat_exposure: str

    def __post_init__(self) -> None:
        _require_str_enum(self.exposure_basis,
                          "valuation_policy.exposure_basis",
                          D.VALUATION_EXPOSURE_BASIS_VALUES)
        _require_str_enum(self.scope, "valuation_policy.scope",
                          D.VALUATION_SCOPE_VALUES)
        _require_str_enum(self.flat_exposure,
                          "valuation_policy.flat_exposure",
                          D.VALUATION_FLAT_EXPOSURE_VALUES)

    def as_dict(self) -> Mapping:
        return {
            "exposure_basis": self.exposure_basis,
            "scope": self.scope,
            "flat_exposure": self.flat_exposure,
        }


@dataclass(frozen=True)
class StreakRules:
    """PD-14: LOSS → +1; WIN → сброс в 0; BREAKEVEN → без изменений;
    RESET_CLEARING → без изменений (вне win/loss-статистики)."""
    LOSS: str
    WIN: str
    BREAKEVEN: str
    RESET_CLEARING: str

    def __post_init__(self) -> None:
        allowed = (
            D.STREAK_RULE_LOSS_INCREMENT,
            D.STREAK_RULE_WIN_RESET_TO_ZERO,
            D.STREAK_RULE_BREAKEVEN_UNCHANGED,
        )
        for name in ("LOSS", "WIN", "BREAKEVEN", "RESET_CLEARING"):
            _require_str_enum(getattr(self, name),
                              f"period_policy.streak_rules.{name}", allowed)
        if self.LOSS != D.STREAK_RULE_LOSS_INCREMENT:
            raise PositionConfigError(
                "PositionOperationPolicy.period_policy.streak_rules.LOSS: "
                "PD-14 фиксирует INCREMENT; получено "
                f"{self.LOSS!r}")
        if self.WIN != D.STREAK_RULE_WIN_RESET_TO_ZERO:
            raise PositionConfigError(
                "PositionOperationPolicy.period_policy.streak_rules.WIN: "
                "PD-14 фиксирует RESET_TO_ZERO; получено "
                f"{self.WIN!r}")
        if self.BREAKEVEN != D.STREAK_RULE_BREAKEVEN_UNCHANGED:
            raise PositionConfigError(
                "PositionOperationPolicy.period_policy.streak_rules."
                "BREAKEVEN: PD-14 фиксирует UNCHANGED; получено "
                f"{self.BREAKEVEN!r}")
        if self.RESET_CLEARING != D.STREAK_RULE_RESET_CLEARING_UNCHANGED:
            raise PositionConfigError(
                "PositionOperationPolicy.period_policy.streak_rules."
                "RESET_CLEARING: PD-14 фиксирует UNCHANGED; получено "
                f"{self.RESET_CLEARING!r}")

    def as_dict(self) -> Mapping:
        return {
            "LOSS": self.LOSS,
            "WIN": self.WIN,
            "BREAKEVEN": self.BREAKEVEN,
            "RESET_CLEARING": self.RESET_CLEARING,
        }


@dataclass(frozen=True)
class PeriodPolicy:
    """PD-14: период PnL = stream_epoch (wall-clock НЕ используется)."""
    period: str
    streak_rules: StreakRules

    def __post_init__(self) -> None:
        _require_str_enum(self.period, "period_policy.period",
                          D.PERIOD_POLICY_VALUES)
        if not isinstance(self.streak_rules, StreakRules):
            raise PositionConfigError(
                "PositionOperationPolicy.period_policy.streak_rules: "
                "ожидается StreakRules")

    def as_dict(self) -> Mapping:
        return {
            "period": self.period,
            "streak_rules": self.streak_rules.as_dict(),
        }


# Порядок блоков в identity payload (детерминизм; sort_keys канонического
# JSON делает порядок ключей незначимым, порядок блоков фиксируем для
# стабильности структуры).
POLICY_IDENTITY_BLOCKS: tuple = (
    "position_policy_version",
    "direction_policy",
    "quantity_policy",
    "price_policy",
    "precision_policy",
    "fees_policy",
    "units_policy",
    "open_position_policy",
    "reset_clearing_policy",
    "valuation_policy",
    "period_policy",
)


def policy_identity_payload(policy: "PositionOperationPolicy") -> Mapping:
    """Канонический payload position_config_sha256: ВСЕ блоки политики,
    БЕЗ самого position_config_sha256 (DATA_CONTRACTS §6; N-22)."""
    return {
        "position_policy_version": policy.position_policy_version,
        "direction_policy": policy.direction_policy.as_dict(),
        "quantity_policy": policy.quantity_policy.as_dict(),
        "price_policy": policy.price_policy.as_dict(),
        "precision_policy": policy.precision_policy.as_dict(),
        "fees_policy": policy.fees_policy.as_dict(),
        "units_policy": policy.units_policy.as_dict(),
        "open_position_policy": policy.open_position_policy.as_dict(),
        "reset_clearing_policy": policy.reset_clearing_policy.as_dict(),
        "valuation_policy": policy.valuation_policy.as_dict(),
        "period_policy": policy.period_policy.as_dict(),
    }


@dataclass(frozen=True)
class PositionOperationPolicy:
    """VP-2 — frozen-данные владельца (DATA_CONTRACTS §6). Неполная/
    некорректная политика → PositionConfigError при конструировании
    (fail-closed); position_config_sha256 верифицируется. Все блоки
    ОБЯЗАТЕЛЬНЫ: None/отсутствие → PositionConfigError (неполная
    политика не заменяется дефолтами)."""

    position_policy_version: str
    direction_policy: Optional[DirectionPolicy] = None
    quantity_policy: Optional[QuantityPolicy] = None
    price_policy: Optional[PricePolicy] = None
    precision_policy: Optional[PrecisionPolicy] = None
    fees_policy: Optional[FeesPolicy] = None
    units_policy: Optional[UnitsPolicy] = None
    open_position_policy: Optional[OpenPositionPolicy] = None
    reset_clearing_policy: Optional[ResetClearingPolicy] = None
    valuation_policy: Optional[ValuationPolicy] = None
    period_policy: Optional[PeriodPolicy] = None
    position_config_sha256: str = ""

    _BLOCK_TYPES = {
        "direction_policy": DirectionPolicy,
        "quantity_policy": QuantityPolicy,
        "price_policy": PricePolicy,
        "precision_policy": PrecisionPolicy,
        "fees_policy": FeesPolicy,
        "units_policy": UnitsPolicy,
        "open_position_policy": OpenPositionPolicy,
        "reset_clearing_policy": ResetClearingPolicy,
        "valuation_policy": ValuationPolicy,
        "period_policy": PeriodPolicy,
    }

    def __post_init__(self) -> None:
        _require_version(self.position_policy_version,
                         "position_policy_version")
        missing = [name for name in self._BLOCK_TYPES
                   if getattr(self, name) is None]
        if missing:
            raise PositionConfigError(
                "PositionOperationPolicy: неполная политика — отсутствуют "
                f"обязательные блоки {missing} (никаких дефолтов; "
                "DATA_CONTRACTS §6)")
        for block_name, block_type in self._BLOCK_TYPES.items():
            if not isinstance(getattr(self, block_name), block_type):
                raise PositionConfigError(
                    f"PositionOperationPolicy.{block_name}: ожидается "
                    f"{block_type.__name__}; получено "
                    f"{type(getattr(self, block_name)).__name__}")
        if not is_hex64(self.position_config_sha256):
            raise PositionConfigError(
                "PositionOperationPolicy.position_config_sha256: "
                "обязателен SHA-256 hexdigest; получено "
                f"{self.position_config_sha256!r}")
        expected = canonical_sha256(policy_identity_payload(self))
        if self.position_config_sha256 != expected:
            raise PositionConfigError(
                "PositionOperationPolicy.position_config_sha256 не "
                f"соответствует canonical payload (ожидается "
                f"{expected!r}; получено {self.position_config_sha256!r}; "
                "sha вычисляется от canonical payload всех блоков, кроме "
                "самого sha)")

    @property
    def config_sha256(self) -> str:
        return self.position_config_sha256

    def as_dict(self) -> Mapping:
        return {
            "position_policy_version": self.position_policy_version,
            "direction_policy": self.direction_policy.as_dict(),
            "quantity_policy": self.quantity_policy.as_dict(),
            "price_policy": self.price_policy.as_dict(),
            "precision_policy": self.precision_policy.as_dict(),
            "fees_policy": self.fees_policy.as_dict(),
            "units_policy": self.units_policy.as_dict(),
            "open_position_policy": self.open_position_policy.as_dict(),
            "reset_clearing_policy": self.reset_clearing_policy.as_dict(),
            "valuation_policy": self.valuation_policy.as_dict(),
            "period_policy": self.period_policy.as_dict(),
            "position_config_sha256": self.position_config_sha256,
        }

    # --- резолюция данных владельца (ACCOUNTING_MODEL §1; PD-3/PD-4) ----

    def direction_for(self, instrument_id: str) -> Optional[str]:
        """Направление slot-scope (PD-3): явный OWNER_MAPPING по
        instrument_id; отсутствующий ключ → None (вызывающий код обязан
        выдать DIRECTION_UNAVAILABLE; никакого дефолта)."""
        mapping = self.direction_policy.mappings
        if instrument_id in mapping:
            return mapping[instrument_id]
        return None

    def quantity_for(self, instrument_id: str) -> Optional[float]:
        """Количество (PD-4): OWNER_FIXED_VALUE либо OWNER_MAPPING по
        instrument_id; отсутствующий ключ → None (→
        QUANTITY_UNAVAILABLE)."""
        if self.quantity_policy.mode == D.POLICY_MODE_OWNER_FIXED_VALUE:
            return self.quantity_policy.fixed_value
        mapping = self.quantity_policy.mappings
        if instrument_id in mapping:
            return float(mapping[instrument_id])
        return None

    def provider_registered(self, source: str) -> bool:
        """NQ-5: source доверенного provider'а зарегистрирован явно."""
        return source in self.price_policy.provider_versions


def build_policy(*, position_policy_version: str,
                 direction_policy: Mapping, quantity_policy: Mapping,
                 price_policy: Mapping, precision_policy: Mapping,
                 fees_policy: Mapping, units_policy: Mapping,
                 open_position_policy: Mapping,
                 reset_clearing_policy: Mapping,
                 valuation_policy: Mapping,
                 period_policy: Mapping) -> PositionOperationPolicy:
    """Фабрика политики: блоки из Mapping-данных владельца; sha
    вычисляется автоматически; возвращает frozen-политику с
    верифицированным position_config_sha256. Все обязательные поля
    читаются через .get(): отсутствие → None → fail-closed
    PositionConfigError блока-конструктора (никогда KeyError)."""
    direction = DirectionPolicy(
        mode=direction_policy.get("mode"),
        mappings=direction_policy.get("mappings"),
        direction_policy_version=direction_policy.get(
            "direction_policy_version"))
    quantity = QuantityPolicy(
        mode=quantity_policy.get("mode"),
        fixed_value=quantity_policy.get("fixed_value"),
        mappings=quantity_policy.get("mappings") or {},
        quantity_policy_version=quantity_policy.get(
            "quantity_policy_version"))
    price = PricePolicy(
        basis=price_policy.get("basis"),
        provider_versions=tuple(price_policy.get("provider_versions")
                                or ()),
        price_policy_version=price_policy.get("price_policy_version"))
    precision = PrecisionPolicy(
        rounding=precision_policy.get("rounding"),
        tick_size=precision_policy.get("tick_size"),
        price_precision=precision_policy.get("price_precision"),
        precision_policy_version=precision_policy.get(
            "precision_policy_version"))
    fees = FeesPolicy(
        mode=fees_policy.get("mode"),
        entry_fee_amount=fees_policy.get("entry_fee_amount"),
        exit_fee_amount=fees_policy.get("exit_fee_amount"),
        fee_policy_version=fees_policy.get("fee_policy_version"))
    units = UnitsPolicy(
        quantity_unit=units_policy.get("quantity_unit"),
        price_currency=units_policy.get("price_currency"),
        value_unit=units_policy.get("value_unit"),
        units_policy_version=units_policy.get("units_policy_version"))
    open_position = OpenPositionPolicy(
        mode=open_position_policy.get("mode"))
    reset_clearing = ResetClearingPolicy(
        mode=reset_clearing_policy.get("mode"))
    valuation = ValuationPolicy(
        exposure_basis=valuation_policy.get("exposure_basis"),
        scope=valuation_policy.get("scope"),
        flat_exposure=valuation_policy.get("flat_exposure"))
    streak_rules_raw = period_policy.get("streak_rules") or {}
    streak_rules = StreakRules(
        LOSS=streak_rules_raw.get("LOSS"),
        WIN=streak_rules_raw.get("WIN"),
        BREAKEVEN=streak_rules_raw.get("BREAKEVEN"),
        RESET_CLEARING=streak_rules_raw.get("RESET_CLEARING"))
    period = PeriodPolicy(
        period=period_policy.get("period"), streak_rules=streak_rules)
    sha = canonical_sha256({
        "position_policy_version": position_policy_version,
        "direction_policy": direction.as_dict(),
        "quantity_policy": quantity.as_dict(),
        "price_policy": price.as_dict(),
        "precision_policy": precision.as_dict(),
        "fees_policy": fees.as_dict(),
        "units_policy": units.as_dict(),
        "open_position_policy": open_position.as_dict(),
        "reset_clearing_policy": reset_clearing.as_dict(),
        "valuation_policy": valuation.as_dict(),
        "period_policy": period.as_dict(),
    })
    return PositionOperationPolicy(
        position_policy_version=position_policy_version,
        direction_policy=direction,
        quantity_policy=quantity,
        price_policy=price,
        precision_policy=precision,
        fees_policy=fees,
        units_policy=units,
        open_position_policy=open_position,
        reset_clearing_policy=reset_clearing,
        valuation_policy=valuation,
        period_policy=period,
        position_config_sha256=sha)


__all__ = [
    "DirectionPolicy", "QuantityPolicy", "PricePolicy", "PrecisionPolicy",
    "FeesPolicy", "UnitsPolicy", "OpenPositionPolicy",
    "ResetClearingPolicy", "ValuationPolicy", "StreakRules", "PeriodPolicy",
    "PositionOperationPolicy", "policy_identity_payload", "build_policy",
    "POLICY_IDENTITY_BLOCKS",
]
