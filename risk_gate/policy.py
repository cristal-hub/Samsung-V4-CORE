# risk_gate/policy.py
# SAMSUNG V4 — STAGE H.7.2.5. Risk Gate — контракт RiskProfile и
# ЗАКРЫТЫЙ реестр групп ограничений RISK_CONSTRAINT_GROUPS (v1)
# (DATA_CONTRACTS_H7_2.md §3/§4.1; RISK_POLICY_MODEL.md; решения
# RQ-2/RQ-3/RQ-7/RQ-8/RQ-9 — APPROVED, H.7.2.4).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# ПРИНЦИПЫ (RISK_POLICY_MODEL.md §1):
#   * политика — ДАННЫЕ ВЛАДЕЛЬЦА: Risk Gate не содержит встроенных
#     лимитов, не подставляет значения по умолчанию и не вычисляет
#     «разумные» пороги (§4.2 ТЗ H.7.2);
#   * нет молчаливо разрешающих умолчаний: группа, отсутствующая в
#     constraints, НЕ существует как ограничение;
#   * ПУСТОЙ constraints запрещён (RQ-2 A — APPROVED):
#     RiskGateConfigError при регистрации;
#   * неизменяемость и версионирование: профиль frozen;
#     risk_policy_version — метка владельца; risk_policy_sha256
#     вычисляется и верифицируется конструктором (fail-closed,
#     прецедент DC-5 [ФАКТ signal_interpretation/model.py]);
#   * единицы измерения — метка владельца: Risk Gate сравнивает числа
#     «наблюдаемое значение vs лимит» и не интерпретирует смысл
#     единиц.
#
# СЕМАНТИКА СРАВНЕНИЯ (единственная, фиксированная —
# RISK_POLICY_MODEL.md §3; DATA_CONTRACTS §3.2 правило 5):
#   ENTRY запрещён, если observed >= limit для групп MAX_* и
#   observed < limit для MIN_PERIOD_PNL (сравнение, не вычисление);
#   наблюдаемое значение берётся ТОЛЬКО из RiskContext.
#
# Только stdlib; никаких I/O, сети, системного времени, случайности.

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from validators.canonical import canonical_sha256
from validators.immutability import jsonable_copy

from .errors import RiskGateConfigError

# hex64 — SHA-256 hexdigest (прецедент _require_hex64 H.7.0/H.7.1;
# локальная регулярка, re — stdlib).
HEX64_PATTERN = re.compile(r"^[0-9a-f]{64}$")

# --- ЗАКРЫТЫЙ реестр групп ограничений v1 (DATA_CONTRACTS §4.1) -----
# РОВНО шесть групп §6 ТЗ H.7.2. Реестр ЗАКРЫТ для v1: добавление
# новых групп — только новая версия реестра по решению владельца
# (RQ-2). Порядок членов — lex (канонический порядок оценки групп).

MAX_ACTIVE_POSITIONS = "MAX_ACTIVE_POSITIONS"
MAX_POSITIONS_PER_INSTRUMENT = "MAX_POSITIONS_PER_INSTRUMENT"
MAX_INSTRUMENT_EXPOSURE = "MAX_INSTRUMENT_EXPOSURE"
MAX_TOTAL_EXPOSURE = "MAX_TOTAL_EXPOSURE"
MIN_PERIOD_PNL = "MIN_PERIOD_PNL"
MAX_CONSECUTIVE_LOSSES = "MAX_CONSECUTIVE_LOSSES"

RISK_CONSTRAINT_GROUPS: tuple = (
    MAX_ACTIVE_POSITIONS,
    MAX_CONSECUTIVE_LOSSES,
    MAX_INSTRUMENT_EXPOSURE,
    MAX_POSITIONS_PER_INSTRUMENT,
    MAX_TOTAL_EXPOSURE,
    MIN_PERIOD_PNL,
)

# Тип лимита по группе (DATA_CONTRACTS §3.2 правило 4):
#   counting — int ≥ 0; exposure — конечное число ≥ 0;
#   pnl — любое конечное число (пол PnL может быть отрицательным).
COUNTING_GROUPS: tuple = (
    MAX_ACTIVE_POSITIONS,
    MAX_POSITIONS_PER_INSTRUMENT,
    MAX_CONSECUTIVE_LOSSES,
)
EXPOSURE_GROUPS: tuple = (
    MAX_INSTRUMENT_EXPOSURE,
    MAX_TOTAL_EXPOSURE,
)
PNL_GROUPS: tuple = (MIN_PERIOD_PNL,)

# Обязательный раздел RiskContext для группы (DATA_CONTRACTS §4.1;
# коды — ЗАКРЫТЫЙ реестр RISK_CONTEXT_SECTIONS, risk_gate.context).
GROUP_REQUIRED_SECTIONS: Mapping[str, str] = MappingProxyType({
    MAX_ACTIVE_POSITIONS: "PORTFOLIO_POSITIONS",
    MAX_POSITIONS_PER_INSTRUMENT: "PORTFOLIO_POSITIONS",
    MAX_INSTRUMENT_EXPOSURE: "INSTRUMENT_EXPOSURE",
    MAX_TOTAL_EXPOSURE: "TOTAL_EXPOSURE",
    MIN_PERIOD_PNL: "CUMULATIVE_RESULT",
    MAX_CONSECUTIVE_LOSSES: "CONSECUTIVE_LOSSES",
})

# Наблюдаемое поле контекста для группы (единственный источник
# наблюдаемого значения — RiskContext; RISK_POLICY_MODEL.md §3).
GROUP_OBSERVED_FIELDS: Mapping[str, str] = MappingProxyType({
    MAX_ACTIVE_POSITIONS: "active_positions_count",
    MAX_POSITIONS_PER_INSTRUMENT: "instrument_positions_count",
    MAX_INSTRUMENT_EXPOSURE: "instrument_exposure",
    MAX_TOTAL_EXPOSURE: "total_exposure",
    MIN_PERIOD_PNL: "period_pnl",
    MAX_CONSECUTIVE_LOSSES: "consecutive_losses",
})

# Поля identity-payload (все поля §3.1 DATA_CONTRACTS, кроме самого
# risk_policy_sha256; порядок в canonical JSON не значим — sort_keys).
IDENTITY_PAYLOAD_FIELDS: tuple = (
    "profile_id",
    "risk_policy_version",
    "constraints",
)


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value:
        raise RiskGateConfigError(
            f"RiskProfile.{field_name}: ожидается непустая строка; "
            f"получено {value!r}")
    return value


def _require_finite_limit(value: Any, group_code: str) -> Any:
    """limit — строго конечное число (bool запрещён; NaN/±Infinity
    запрещены — детерминированная сериализация невозможна)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RiskGateConfigError(
            f"RiskProfile.constraints[{group_code!r}].limit: ожидается "
            f"конечное число (bool запрещён); получено {value!r}")
    if not math.isfinite(value):
        raise RiskGateConfigError(
            f"RiskProfile.constraints[{group_code!r}].limit: NaN/"
            "Infinity запрещены (детерминированная сериализация "
            f"невознима); получено {value!r}")
    return value


@dataclass(frozen=True)
class ConstraintSpec:
    """Спецификация одного ограничения (frozen; DATA_CONTRACTS §3.1).

    enabled — строго bool: включение/отключение отдельной проверки
    (§4.2 ТЗ); отключённая группа попадает в not_applicable_groups
    вердикта — выбор владельца всегда виден в аудите.
    limit — численный порог владельца; единицы измерения декларирует
    владелец (Risk Gate их не интерпретирует); сравнение —
    «наблюдаемое значение контекста против лимита» без вычислений
    сверх сравнения."""

    enabled: bool
    limit: Any  # int | float (конечное; тип проверяется по группе)

    def __post_init__(self) -> None:
        if not isinstance(self.enabled, bool):
            raise RiskGateConfigError(
                "RiskProfile.ConstraintSpec.enabled: ожидается строго "
                f"bool; получено {self.enabled!r}")
        _require_finite_limit(self.limit, "<ConstraintSpec>")

    def as_dict(self) -> Mapping[str, Any]:
        return {"enabled": self.enabled, "limit": self.limit}


def identity_payload(profile: "RiskProfile") -> Mapping[str, Any]:
    """Канонический payload risk_policy_sha256: ВСЕ поля §3.1, кроме
    самого risk_policy_sha256. Без системного времени, случайных
    значений и локальных счётчиков."""
    return {
        "profile_id": profile.profile_id,
        "risk_policy_version": profile.risk_policy_version,
        "constraints": {
            group_code: spec.as_dict()
            for group_code, spec in sorted(
                profile.constraints.items())
        },
    }


@dataclass(frozen=True)
class RiskProfile:
    """Контракт политики риска (DATA_CONTRACTS_H7_2.md §3; УТВЕРЖДЁН
    ВЛАДЕЛЬЦЕМ — H.7.2.4).

    Неизменяемый, версионированный (risk_policy_version — метка
    владельца), самоверифицируемый (risk_policy_sha256) контракт
    ЯВНО заданных ограничений. Группы ограничений — закрытый реестр
    v1; каждая группа — {enabled, limit}; отсутствующая группа не
    получает значения по умолчанию (никаких скрытых умолчаний).
    ПУСТОЙ constraints запрещён (RQ-2 A — APPROVED). risk_policy_
    sha256 обязан совпадать с canonical payload (fail-closed; профиль
    с произвольным sha не существует)."""

    risk_policy_sha256: str
    profile_id: str
    risk_policy_version: str
    constraints: Mapping[str, ConstraintSpec]

    def __post_init__(self) -> None:
        # --- формат (RiskGateConfigError) --------------------------------
        _require_non_empty_str(self.profile_id, "profile_id")
        _require_non_empty_str(self.risk_policy_version,
                               "risk_policy_version")
        if not isinstance(self.risk_policy_sha256, str) or \
                not HEX64_PATTERN.match(self.risk_policy_sha256):
            raise RiskGateConfigError(
                "RiskProfile.risk_policy_sha256: ожидается SHA-256 "
                f"hexdigest (64 hex-символа); получено "
                f"{self.risk_policy_sha256!r}")
        if not isinstance(self.constraints, Mapping):
            raise RiskGateConfigError(
                "RiskProfile.constraints: ожидается Mapping "
                f"[group_code → ConstraintSpec]; получено "
                f"{type(self.constraints).__name__}")
        # ПУСТОЙ constraints запрещён (RQ-2 A — APPROVED, H.7.2.4;
        # RISK_POLICY_MODEL.md §1 принцип 2)
        if len(self.constraints) == 0:
            raise RiskGateConfigError(
                "RiskProfile.constraints: ПУСТОЙ профиль запрещён "
                "(минимум одна запись; RQ-2 A — APPROVED, H.7.2.4; "
                "RISK_POLICY_MODEL.md §1.2)")
        for group_code, spec in self.constraints.items():
            if not isinstance(group_code, str) or \
                    group_code not in RISK_CONSTRAINT_GROUPS:
                raise RiskGateConfigError(
                    f"RiskProfile.constraints: ключ {group_code!r} вне "
                    f"ЗАКРЫТОГО реестра групп {list(RISK_CONSTRAINT_GROUPS)} "
                    "(DATA_CONTRACTS §3.2 правило 2: неизвестная группа — "
                    "ConfigError; реестр закрыт для v1)")
            if not isinstance(spec, ConstraintSpec):
                raise RiskGateConfigError(
                    f"RiskProfile.constraints[{group_code!r}]: ожидается "
                    f"ConstraintSpec; получено {type(spec).__name__}")
            # тип лимита по группе (DATA_CONTRACTS §3.2 правило 4)
            limit = spec.limit
            if group_code in COUNTING_GROUPS:
                if isinstance(limit, bool) or not isinstance(limit, int) \
                        or limit < 0:
                    raise RiskGateConfigError(
                        f"RiskProfile.constraints[{group_code!r}].limit: "
                        "счётная группа требует int ≥ 0; получено "
                        f"{limit!r}")
            elif group_code in EXPOSURE_GROUPS:
                if not math.isfinite(limit) or limit < 0:
                    raise RiskGateConfigError(
                        f"RiskProfile.constraints[{group_code!r}].limit: "
                        "группа экспозиции требует конечное число ≥ 0; "
                        f"получено {limit!r}")
            # MIN_PERIOD_PNL: любое конечное число — проверено в
            # ConstraintSpec (пол PnL может быть отрицательным)
        # --- read-only constraints (READ ONLY DATA) ------------------------
        # Значения — frozen ConstraintSpec (неизменяемы по построению);
        # само отображение защищено MappingProxyType (прецедент
        # read-only Mapping H.6/H.7.x; deep_freeze к не-JSON объектам
        # ConstraintSpec не применяется).
        object.__setattr__(
            self, "constraints",
            MappingProxyType({
                group_code: spec
                for group_code, spec in sorted(
                    self.constraints.items())
            }))
        # --- верификация identity (fail-closed) ---------------------------
        expected = canonical_sha256(identity_payload(self))
        if self.risk_policy_sha256 != expected:
            raise RiskGateConfigError(
                "RiskProfile.risk_policy_sha256 не соответствует "
                f"canonical payload (ожидается {expected!r}; получено "
                f"{self.risk_policy_sha256!r}; профиль с произвольным "
                "sha не существует — fail-closed, прецедент DC-5)")

    def as_dict(self) -> Mapping[str, Any]:
        """Плоский JSON-словарь профиля (прецедент as_dict H.2/H.7.x)."""
        return {
            "risk_policy_sha256": self.risk_policy_sha256,
            "profile_id": self.profile_id,
            "risk_policy_version": self.risk_policy_version,
            "constraints": {
                group_code: jsonable_copy(spec.as_dict())
                for group_code, spec in sorted(
                    self.constraints.items())
            },
        }
