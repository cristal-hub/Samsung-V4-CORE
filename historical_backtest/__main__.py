# historical_backtest/__main__.py
# Точка входа `python -m historical_backtest` (ТЗ §8.3: один понятный
# способ запуска прогона конфигурации).
#
# БЕЗОПАСНОСТЬ: только stdlib; никакого автозапуска торговли.

import sys

from historical_backtest.cli import main

if __name__ == "__main__":
    sys.exit(main())
