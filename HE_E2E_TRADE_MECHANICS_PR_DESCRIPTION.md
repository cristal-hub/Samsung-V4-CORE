# Draft PR: Cover owner CLI entry point with end-to-end regression tests

**Base:** main `81c0e70` → **Head:** `functional/e2e-trade-mechanics` `ba8f480`
**Статус:** DRAFT — Windows acceptance выполняется владельцем отдельно.
**Correction 01 / PR #3 не затронуты.**

## Что уже работало

Сквозная торговая механика historical_backtest (свечи → SMA-cross сигнал →
виртуальный вход по OPEN+slippage → SL/Trailing/Breakeven/TP → выход →
журнал сделок → финансовая статистика) была реализована и зелёная на
синтетических данных. Атакующие пробы через реальный конвейер (SL на баре
входа, BE-перенос, чистый SL, сигнальный выход, TP, end-of-data, 5
инструментов с лимитом экспозиции) и дифференциальный аудит всех 24
показателей сводки дефектов механики не выявили.

## Функциональный пробел

Единственная реальная точка входа владельца — CLI
`python -m historical_backtest run --config <json>` — не была покрыта ни
одним тестом: все существующие тесты вызывают BacktestRunner программно.
Загрузка конфигурации/CSV из файлов, сборка signal_times, запись всех 7
артефактов, коды возврата 0/2/3/4/5 и консольный вывод оставались без
регрессионной защиты — поломка проявлялась бы только на реальном прогоне
владельца. Сопутствующий дефект: при нуле сделок консоль печатала сырой
`None` вместо явного статуса неполного результата (нарушение ТЗ §7.1).

## Что сделано

1. `historical_backtest/tests/test_cli_end_to_end.py` — 14 тестов полного
   CLI-пути на уровне артефактов: EXIT_OK и все 7 артефактов; точная схема
   trades.csv (TRADE_CSV_FIELDS); точная арифметика известного ряда
   (вход 129.80→129.83, выход 140.20→140.17, gross 1034.00, комиссии
   6.4915/7.0085, net 1020.50); согласованность summary с журналом и честный
   NOT_AVAILABLE; идентичность капитала по equity_curve; происхождение
   прогона (backtest_run_meta); детерминизм байт-в-байт двух прогонов;
   сценарии STOP_LOSS (holding_bars=0) и BREAKEVEN_STOP через CLI;
   CLOSE_AT_LAST_CLOSE; коды возврата DATA/CONFIG ERROR; консольный
   NOT_AVAILABLE вместо None.
2. `historical_backtest/cli.py` (+18/−4): `console_metric()` — явный
   `NOT_AVAILABLE (причина)` в консоли.
3. `historical_backtest/SHA256SUMS.txt` — пересобран (30 записей).

## Файлы

* `historical_backtest/cli.py` (изменён)
* `historical_backtest/tests/test_cli_end_to_end.py` (новый)
* `historical_backtest/SHA256SUMS.txt` (пересобран)

## Тесты (Python 3.11.18, Linux; Windows acceptance — отдельно)

* historical_backtest: **109 passed** (95 база + 14 новых), в т.ч.
  `-W error::FutureWarning`
* virtual_position 207, historical_engine 831, decision_engine 180,
  decision_stream 62, risk_gate 93, signal_interpretation 53,
  virtual_execution 312, exit_glue 85, exit_contracts 445, audit_ledger 154,
  runtime_orchestration 85, execution_audit_glue 54 — все passed.

## Защищённые стадии

Не изменены. Diff ограничен `historical_backtest/`. Расширенный SHA-аудит
33 защищённых файлов (28-эталон + VPM/risk_gate/runtime): 33/33 идентичны
до/после. EXECUTION_DISABLED == True сохранён. Тестовый корень
`historical_backtest/tests` в реестре T-0 runner'а не классифицирован
(пре-существующий registry drift на main) — требуется владельческое
решение; полный runner fail-closed это честно фиксирует.

## Следующий шаг к сквозному прогону

Заполнить реальными данными `configs/backtest/sma_cross.json` и выполнить
первый REAL_DATA_RUN на Windows (формат CSV: time,open,high,low,close,volume,
ISO-8601 UTC, строго возрастающее время; сессионные гэпы допустимы).
