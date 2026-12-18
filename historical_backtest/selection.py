# historical_backtest/selection.py
# ЯВНЫЙ ВЫБОР СТРАТЕГИИ ПЕРЕД ЗАПУСКОМ (Stage C: механизм выбора и
# переключения). Центральная функция resolve_selection():
#
#   raw config JSON (+ опционально --strategy-id, --profile)
#     -> проверки согласованности (fail-closed, БЕЗ fallback)
#     -> профиль <-> параметры прогона
#     -> parse_config (полная валидация схемы прогона)
#     -> SelectionDecision(BacktestConfig, ParameterProfile|None, mode)
#
# ПРАВИЛА ЯВНОСТИ (ТЗ Stage C):
#   * выбор стратегии ВСЕГДА явный: strategy.strategy_id в конфигурации
#     прогона (обязательное поле без дефолта);
#   * --strategy-id ПОДТВЕРЖДАЕТ выбор: расхождение с конфигурацией —
#     ошибка ambiguous_strategy_selection, а не молчаливая замена;
#   * профиль из файла обязан соответствовать выбранной стратегии
#     ТОЧНО по strategy_id, strategy_version и profile_id;
#   * конфликт параметров конфигурации и профиля — ошибка
#     conflicting_parameters (профиль не «перешибает» конфигурацию
#     молча);
#   * неизвестная стратегия — strategy_unknown; автоматический выбор
#     другой стратегии запрещён.
#
# НЕСОВМЕСТИМОСТЬ профиля со стратегией проверяется ДВАЖДЫ (defense in
# depth): рано — здесь (validate_profile H.2 против definition и
# реестра блоков), и повторно — при активации выбора в BacktestStack.
#
# БЕЗОПАСНОСТЬ: только stdlib; никакого выбора стратегии самим
# движком; никакой сети.

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Optional

from historical_backtest.config import BacktestConfig, parse_config
from historical_backtest.errors import BacktestConfigError
from historical_backtest.strategy_registry import (
    StrategyCatalog,
    StrategySelectionError,
)

SELECTION_MODE_CONFIG = "CONFIG"
SELECTION_MODE_CLI_STRATEGY = "CLI_STRATEGY"
SELECTION_MODE_CLI_PROFILE = "CLI_PROFILE"


@dataclass(frozen=True)
class SelectionDecision:
    """Результат явного выбора: иммутабельная конфигурация прогона,
    загруженный профиль (если передан) и режим выбора."""
    config: BacktestConfig
    profile: Optional[object]
    strategy_id: str
    selection_mode: str

    def as_dict(self) -> Mapping:
        return {
            "strategy_id": self.strategy_id,
            "selection_mode": self.selection_mode,
            "profile_loaded": self.profile is not None,
        }


def _fail(message: str, reason_code: str) -> None:
    raise StrategySelectionError(message, reason_code=reason_code)


def resolve_selection(raw: Mapping, *,
                      catalog: Optional[StrategyCatalog] = None,
                      strategy_id: Optional[str] = None,
                      profile: Optional[object] = None) -> SelectionDecision:
    """Согласование явного выбора стратегии и профиля (fail-closed).

    raw — неотвалидированное отображение конфигурации прогона (JSON);
    strategy_id — явное подтверждение из CLI (--strategy-id);
    profile — ParameterProfile из CLI (--profile), уже загруженный
    load_strategy_profile().
    """
    if catalog is None:
        from historical_backtest.strategy_catalog import (
            build_production_catalog,
        )
        catalog = build_production_catalog()

    raw = dict(raw)
    strategy_section = raw.get("strategy")
    if not isinstance(strategy_section, Mapping):
        _fail("strategy: обязательный раздел конфигурации отсутствует "
              "(выбор стратегии обязан быть явным)",
              "strategy_section_missing")
    config_strategy_id = strategy_section.get("strategy_id")
    if not isinstance(config_strategy_id, str) or \
            not config_strategy_id.strip():
        _fail("strategy.strategy_id: обязательное поле отсутствует или "
              "пусто (никакого молчаливого выбора стратегии)",
              "strategy_id_missing")

    # --- 1. подтверждение strategy_id из CLI ------------------------------
    if strategy_id is not None:
        if strategy_id != config_strategy_id:
            _fail(
                f"неоднозначный выбор стратегии: --strategy-id "
                f"{strategy_id!r} не совпадает с "
                f"strategy.strategy_id {config_strategy_id!r} "
                "конфигурации прогона (молчаливая замена стратегии "
                "запрещена; приведите конфигурацию и аргумент к одному "
                "значению)",
                "ambiguous_strategy_selection")

    # --- 2. стратегия существует в реестре (БЕЗ fallback) -----------------
    adapter = catalog.get(config_strategy_id)

    # --- 3. профиль из файла: согласование со стратегией ------------------
    effective_params = strategy_section.get("parameters")
    if profile is not None:
        profile_strategy_id = getattr(profile, "strategy_id", None)
        if profile_strategy_id != config_strategy_id:
            _fail(
                f"профиль {getattr(profile, 'profile_id', '?')!r} "
                f"привязан к стратегии {profile_strategy_id!r}, а выбрана "
                f"стратегия {config_strategy_id!r} (несовместимый "
                "профиль; применение профиля другой стратегии "
                "запрещено)",
                "profile_strategy_mismatch")
        profile_version = getattr(profile, "strategy_version", None)
        config_version = strategy_section.get("strategy_version")
        if profile_version != config_version:
            _fail(
                f"профиль рассчитан на версию стратегии "
                f"{profile_version!r}, конфигурация прогона указывает "
                f"{config_version!r} (автоматическое применение профиля "
                "другой версии запрещено)",
                "profile_version_mismatch")
        profile_id = getattr(profile, "profile_id", None)
        config_profile_id = strategy_section.get("profile_id")
        if profile_id != config_profile_id:
            _fail(
                f"profile_id профиля {profile_id!r} не совпадает с "
                f"strategy.profile_id конфигурации "
                f"{config_profile_id!r} (приведите конфигурацию к "
                "идентификатору профиля — идентичность прогона обязана "
                "отражать использованный профиль)",
                "profile_id_mismatch")

        # параметры прогона ИЗ профиля (профиль — источник параметров)
        profile_params = getattr(profile, "params", None)
        if not isinstance(profile_params, Mapping):
            _fail("профиль без params — загрузка невозможна",
                  "profile_params_missing")
        derived = adapter.run_parameters_from_profile_params(profile_params)
        if isinstance(effective_params, Mapping) and effective_params:
            mismatched = sorted(
                key for key in sorted(set(derived)
                                      | set(effective_params))
                if derived.get(key) != effective_params.get(key))
            if mismatched:
                _fail(
                    "конфликт параметров: strategy.parameters "
                    f"{_brief(effective_params, mismatched)} не совпадает "
                    f"со значениями профиля "
                    f"{_brief(derived, mismatched)} (профиль и "
                    "конфигурация обязаны описывать одну и ту же "
                    "конфигурацию параметров; молчаливый приоритет "
                    "любого из источников запрещён)",
                    "conflicting_parameters")
        effective_params = dict(derived)

    if not isinstance(effective_params, Mapping) or not effective_params:
        _fail("strategy.parameters: обязательный раздел отсутствует "
              "(параметры стратегии задаются конфигурацией явно либо "
              "профилем --profile; молчаливых дефолтов нет)",
              "strategy_parameters_missing")

    # --- 4. сборка финального отображения и полная валидация --------------
    merged_strategy = dict(strategy_section)
    merged_strategy["parameters"] = dict(effective_params)
    raw["strategy"] = merged_strategy

    mode = SELECTION_MODE_CONFIG
    if strategy_id is not None and profile is None:
        mode = SELECTION_MODE_CLI_STRATEGY
    elif profile is not None:
        mode = SELECTION_MODE_CLI_PROFILE

    config = parse_config(raw, catalog=catalog)

    # --- 5. ранняя проверка совместимости профиля со стратегией -----------
    if profile is not None:
        _validate_profile_early(config, profile, catalog)

    return SelectionDecision(config=config, profile=profile,
                             strategy_id=config_strategy_id,
                             selection_mode=mode)


def _validate_profile_early(config: BacktestConfig, profile, catalog) -> None:
    """Ранняя валидация профиля против definition стратегии и реестра
    блоков (принятое validate_profile H.2; повторно выполняется при
    активации выбора в BacktestStack — защита глубины)."""
    from parameter_profiles.validate import validate_profile

    adapter = catalog.get(config.strategy_id)
    definition_mapping = adapter.build_definition_mapping(
        config.strategy_parameters)
    definition = _definition_from_mapping(definition_mapping)
    registry = _specification_registry(catalog)
    try:
        validate_profile(profile, definition, registry)
    except Exception as error:
        raise StrategySelectionError(
            f"профиль {getattr(profile, 'profile_id', '?')!r} не "
            f"совместим со стратегией {config.strategy_id!r}: "
            f"{type(error).__name__}: {error} (полная валидация H.2 "
            "не пройдена; частично валидный профиль не существует)",
            reason_code="profile_incompatible") from error


def _definition_from_mapping(mapping: Mapping):
    from strategy_definitions.model import DefinitionDocument
    return DefinitionDocument.from_mapping(mapping)


def _specification_registry(catalog):
    from historical_backtest.strategy_catalog import (
        build_specification_registry,
    )
    return build_specification_registry(catalog)


def _brief(mapping: Mapping, keys) -> str:
    return "{" + ", ".join(
        f"{key}: {mapping.get(key)!r}" for key in keys) + "}"


__all__ = [
    "SelectionDecision",
    "resolve_selection",
    "SELECTION_MODE_CONFIG",
    "SELECTION_MODE_CLI_STRATEGY",
    "SELECTION_MODE_CLI_PROFILE",
]