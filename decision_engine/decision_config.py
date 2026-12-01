# decision_engine/decision_config.py
# SAMSUNG V4 — STAGE H.6.1. Decision Engine. Конфигурация и привязки
# выходов (P-1/P-2/P-17, Q-1, Q-5, G-10).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / READ_ONLY / RESEARCH_ONLY /
# VIRTUAL_EXECUTION_ONLY.
#
# Q-1 [ЗАФИКСИРОВАНО]: имя порогового параметра задаётся ЯВНО в
# конфигурации (scoring_threshold_param); жёсткое глобальное имя
# entry_score_threshold НЕ вводится; никакого порога по умолчанию.
# Q-5 [ЗАФИКСИРОВАНО]: cadence_mode BAR_ONLY (умолчание) |
# BAR_AND_TICKS (только явное задание); режим фиксируется на весь
# execution_run и входит в decision_config_sha256.

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Optional

from validators.canonical import canonical_sha256
from validators.immutability import deep_freeze, jsonable_copy

from decision_engine.errors import DecisionConfigError

CADENCE_BAR_ONLY = "BAR_ONLY"
CADENCE_BAR_AND_TICKS = "BAR_AND_TICKS"
ALLOWED_CADENCE_MODES = (CADENCE_BAR_ONLY, CADENCE_BAR_AND_TICKS)

# Канонический маркер отсутствия операнда в condition_key (P-13.0):
# для операторов, которым operand_param запрещён схемой H.2
# (is_true/is_false), ключ содержит этот маркер вместо имени.
NO_OPERAND_MARKER = "NONE"


@dataclass(frozen=True)
class DecisionOutputBinding:
    """Карта выходов (P-1): condition_id|rule_id → output_name.

    Карта поставляется владельцем ЯВНО. Валидация против
    BlockRegistration.outputs выполняется при конструировании
    DecisionEngine (нужны definition + registry).
    """

    condition_bindings: Mapping[str, str] = field(default_factory=dict)
    rule_bindings: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for where, table in (("condition_bindings", self.condition_bindings),
                             ("rule_bindings", self.rule_bindings)):
            if table is None:
                object.__setattr__(self, where, {})
            frozen = deep_freeze(jsonable_copy(table))
            object.__setattr__(self, where, frozen)
            for key, output_name in frozen.items():
                if not isinstance(key, str) or not key:
                    raise DecisionConfigError(
                        f"{where}: ключ обязателен, получено {key!r}")
                if not isinstance(output_name, str) or not output_name:
                    raise DecisionConfigError(
                        f"{where}[{key!r}]: output_name обязан быть "
                        "непустой строкой")

    def as_dict(self) -> Mapping[str, Any]:
        return {
            "conditions": jsonable_copy(dict(self.condition_bindings)),
            "rules": jsonable_copy(dict(self.rule_bindings)),
        }

    @classmethod
    def from_mapping(cls, mapping: Optional[Mapping[str, Any]]) -> (
            "DecisionOutputBinding"):
        """Из словаря вида {"conditions": {...}, "rules": {...}}.

        Допустимы также плоские формы: None/{} — без привязок;
        {"c1": "out"} — только условия; отдельные ключи
        conditions/rules. Иные ключи — DecisionConfigError.
        """
        if mapping is None:
            return cls()
        if not isinstance(mapping, Mapping):
            raise DecisionConfigError(
                "output_bindings обязан быть Mapping или None")
        conditions: Mapping[str, str] = {}
        rules: Mapping[str, str] = {}
        unknown = [k for k in mapping
                   if k not in ("conditions", "rules")]
        if unknown:
            raise DecisionConfigError(
                f"output_bindings: неизвестные ключи {sorted(unknown)} "
                "(допустимы 'conditions' и 'rules')")
        if "conditions" in mapping:
            if mapping["conditions"] is not None:
                conditions = mapping["conditions"]
        if "rules" in mapping:
            if mapping["rules"] is not None:
                rules = mapping["rules"]
        return cls(condition_bindings=conditions, rule_bindings=rules)


@dataclass(frozen=True)
class DecisionConfig:
    """Конфигурация слоя решений (ТЗ §5.3, Q-1/Q-5, G-10).

    decision_config_sha256 собирается функцией
    compute_decision_config_sha256 после validate_profile в
    конструкторе DecisionEngine (нужны definition_sha256,
    profile_hash, config_hash).
    """

    output_bindings: DecisionOutputBinding = field(
        default_factory=DecisionOutputBinding)
    scoring_threshold_param: Optional[str] = None
    cadence_mode: str = CADENCE_BAR_ONLY      # Q-5: BAR_ONLY — умолчание (H-11)
    policy_version: str = "h6_policy_v1"

    def __post_init__(self) -> None:
        if not isinstance(self.output_bindings, DecisionOutputBinding):
            raise DecisionConfigError(
                "output_bindings обязан быть DecisionOutputBinding")
        if self.scoring_threshold_param is not None and (
                not isinstance(self.scoring_threshold_param, str)
                or not self.scoring_threshold_param):
            raise DecisionConfigError(
                "scoring_threshold_param обязан быть непустой строкой "
                "или None (Q-1: явное имя, никакого глобального "
                "умолчания)")
        if self.cadence_mode not in ALLOWED_CADENCE_MODES:
            raise DecisionConfigError(
                f"cadence_mode {self.cadence_mode!r} вне закрытого "
                f"набора {ALLOWED_CADENCE_MODES} (Q-5)")
        if not isinstance(self.policy_version, str) or \
                not self.policy_version:
            raise DecisionConfigError(
                "policy_version обязана быть непустой строкой")


def compute_decision_config_sha256(
    *,
    definition_sha256: str,
    profile_hash: str,
    config_hash: str,
    effective_condition_bindings: Mapping[str, str],
    effective_rule_bindings: Mapping[str, str],
    scoring_threshold_param: Optional[str],
    cadence_mode: str,
    policy_version: str,
) -> str:
    """decision_config_sha256 (P-1.3, G-10) — canonical_sha256 payload.

    Входят: definition identity/hash, profile_hash, config_hash,
    ЭФФЕКТИВНЫЕ привязки выходов (включая вывод одновыходных блоков
    P-2), имя порога Q-1, каденция Q-5, policy_version. Разные
    привязки/пороги/каденции дают разную идентичность (G-04/G-09).
    """
    payload = {
        "kind": "decision_config_sha256_v1",
        "definition_sha256": definition_sha256,
        "profile_hash": profile_hash,
        "config_hash": config_hash,
        "output_bindings": {
            "conditions": jsonable_copy(
                dict(effective_condition_bindings)),
            "rules": jsonable_copy(dict(effective_rule_bindings)),
        },
        "scoring_threshold_param": scoring_threshold_param,
        "cadence_mode": cadence_mode,
        "policy_version": policy_version,
    }
    return canonical_sha256(payload)
