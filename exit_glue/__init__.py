# exit_glue/__init__.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE C.
# Glue-пакет provisioning'а контекстов exit-семейства (вне защищённых
# пакетов; спецификация §15.2, §16.2 row C; ТЗ Stage C §4.2).
#
# Stage C содержит ТОЛЬКО PositionContext wiring. ExitResult wiring —
# Stage F (ЗАПРЕЩЕНО создавать в Stage C: ТЗ §19).
#
# ЛЕНИВАЯ ЭКСПОРТ-ПОВЕРХНОСТЬ (PEP 562 module __getattr__; [PROPOSAL
# механика, NORMATIVE REQUIREMENT семантика §15.2]):
#   пакетный __init__ НЕ выполняет импортов подмодулей при загрузке —
#   bootstrap тестовой среды (sys.path) успевает выполниться ДО первого
#   фактического импорта (прецедент порядка conftest -> package import;
#   никакого import-side effect в пакете production-уровня). Символы
#   разрешаются лениво при первом обращении.

from typing import Any

_STAGE_C_SURFACE = (
    "PositionContextWiring",
    "VpmPositionReadFacade",
    "PositionContextProvisioningError",
    "ProvisioningProvenance",
    "ProvisioningOutcome",
)

_LAZY_EXPORTS = {
    "PositionContextWiring":
        "exit_glue.position_context_wiring",
    "VpmPositionReadFacade":
        "exit_glue.position_context_wiring",
    "PositionContextProvisioningError":
        "exit_glue.position_context_wiring",
    "ProvisioningProvenance":
        "exit_glue.position_context_wiring",
    "ProvisioningOutcome":
        "exit_glue.position_context_wiring",
}


def __getattr__(name: str) -> Any:
    if name in _LAZY_EXPORTS:
        import importlib
        module = importlib.import_module(_LAZY_EXPORTS[name])
        return getattr(module, name)
    raise AttributeError(
        f"module 'exit_glue' has no attribute {name!r} "
        f"(Stage C surface: {_STAGE_C_SURFACE})")


def __dir__() -> list:
    return sorted(list(globals().keys()) + list(_LAZY_EXPORTS))


__all__ = list(_STAGE_C_SURFACE)
