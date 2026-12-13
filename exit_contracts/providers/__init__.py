# exit_contracts/providers/__init__.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE C.
# Провайдеры контекстов exit-семейства.
#
# НОРМАТИВНАЯ ОСНОВА: спецификация HE-P16 §15.2 (row C: provider package),
# §16.2 (Stage C allowlist: exit_contracts/providers/__init__.py — новый
# файл), OD-2b §3.1 (параллельный канал PositionContext).
#
# Stage C добавляет ТОЛЬКО PositionContext provider. HistoricalContext
# provider — Stage D (ЗАПРЕЩЕНО создавать в Stage C: ТЗ §19 «Do not
# create placeholder modules for D or E»).
#
# Пакетный __init__ верхнего уровня exit_contracts НЕ изменяется
# (protected Stage B): потребители импортируют
# exit_contracts.providers.position_context_provider напрямую.

from .position_context_provider import (
    ExpectedAnchor,
    FacadeReadError,
    PositionContextProvider,
    PositionContextResult,
    ProviderStatus,
    ProvisioningAnchor,
    VirtualPositionReadFacade,
)

__all__ = [
    "ProviderStatus",
    "PositionContextResult",
    "PositionContextProvider",
    "VirtualPositionReadFacade",
    "FacadeReadError",
    "ProvisioningAnchor",
    "ExpectedAnchor",
]
