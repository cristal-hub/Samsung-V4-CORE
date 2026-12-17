# historical_backtest/errors.py
# Иерархия ошибок исторического бэктестера (fail-closed; каждая ошибка
# несёт машинный reason_code по прецеденту reason_code-ошибок
# historical_engine.data_source и runtime_orchestration.errors).
#
# БЕЗОПАСНОСТЬ: только stdlib.

from __future__ import annotations


class BacktestError(Exception):
    """Базовая ошибка бэктестера."""

    reason_code = "backtest_error"

    def __init__(self, message: str, *, reason_code: str | None = None) -> None:
        super().__init__(message)
        if reason_code is not None:
            self.reason_code = reason_code


class BacktestConfigError(BacktestError):
    """Конфигурация отсутствует, нечитаема, не проходит схему или
    ссылается на несуществующие компоненты."""

    reason_code = "backtest_config_error"


class BacktestDataError(BacktestError):
    """Исторические данные отсутствуют/не проходят проверку качества;
    инструменты конфигурации не совпадают с набором."""

    reason_code = "backtest_data_error"


class BacktestExecutionError(BacktestError):
    """Отказ виртуального исторического исполнения (включая fail-closed
    halt принятых компонентов)."""

    reason_code = "backtest_execution_error"


class BacktestSafetyError(BacktestError):
    """Попытка нарушения защитного контракта (реальные ордера, сеть,
    брокер, мутация исходных данных, обход EXECUTION_DISABLED)."""

    reason_code = "backtest_safety_error"


__all__ = [
    "BacktestError",
    "BacktestConfigError",
    "BacktestDataError",
    "BacktestExecutionError",
    "BacktestSafetyError",
]
