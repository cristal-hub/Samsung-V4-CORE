# RSI / EMA: пакетный исследовательский прогон

Две независимые стратегии × пять инструментов. Виртуальное исполнение,
без брокера и реальных денег. Это отдельный исследовательский симулятор,
а не основной VPM Samsung; результаты требуют проверки и не являются
приёмкой интеграции с VPM. Автоматический выбор победителя отсутствует.

## Запуск (PowerShell, из корня репозитория)

```powershell
py -3.11 -m historical_backtest.rsi_ema_batch --data-dir "C:\Users\Cristal\Desktop\MOEX-STRATEGY-LAB\data\raw" --out-dir reports/rsi_ema_batch
```

Входные файлы SBER_5m.csv, GAZP_5m.csv, LKOH_5m.csv, ROSN_5m.csv,
VTBR_5m.csv. Поддерживаются time или timestamp; naive время считается
московским. Строки должны идти строго по времени. Демо-файлы не подставляются.
Прогон использует весь предоставленный период, без оптимизации.
Начальный капитал 100 000 RUB на каждый из десяти независимых прогонов.

## Результаты

reports/rsi_ema_batch/summary.json — сводка; для каждой пары тикер/стратегия
trades.csv, equity.csv, summary.json. Незакрытая позиция в конце данных
оценивается по последнему close и отмечается отдельно; не считается закрытой
сделкой. Profit factor не определён при отсутствии убыточных сделок.

## Ограничения

Параметры лота и шага цены в configs/backtest/rsi_ema_instruments.json —
редактируемые допущения, не исторический справочник. Перед интерпретацией
проверить их соответствие инструментам и периоду. Сигнал на закрытии,
вход на следующем открытии, стоп приоритетнее цели внутри свечи; обновление
BE/трейлинга действует со следующей свечи. Сессия закрывается на открытии
18:40 МСК либо первой доступной последующей свечи. Комиссия 0.05% и
проскальзывание 0.02% на каждую сторону. OHLC не восстанавливает путь цены.
Существующий основной бэктестер и его каталог стратегий не изменены.


## Position lifecycle diagnostics

Each ticker/strategy folder contains trades.csv, diagnostics.json, summary.json
and equity.csv. The root summary.json contains all ten runs.

In trades.csv:
- be_activated_at: first stop moved to at least the approximate break-even
  level (entry + 0.1% for round-trip commission; slippage is not covered).
- trailing_activated_at: first time the ATR trail overtakes that BE level.
- stop_updates / trailing_updates: counts of actual stop increases.
- exit_stop_kind: INITIAL_SL, BREAKEVEN, TRAILING, or blank for non-stop exits.
- initial_stop / final_stop: stop levels; final_stop is the last active level.
- bars_held: number of observed bars from entry through exit inclusive.
- max_favorable_pct / max_adverse_pct: observed price excursion relative to
  entry fill, excluding unobservable extremes on the exit bar. Adverse is
  negative. These are conservative OHLC estimates, not tick-level paths.

Activation timestamps denote the nominal close of the five-minute candle
whose information triggers the update; the new stop is used from the next
available bar. No intrabar order is inferred. If both stop and target are
touched, stop takes priority. A same-bar stop/target exit occurs before any
close-based stop update. Gaps can produce worse fills; BE does not guarantee
a nonnegative net result. Exit timestamps identify the bar open, not an
exact intrabar execution time.

The lifecycle section in diagnostics.json and summary.json counts closed
positions with BE/trailing, exits by stop type, initial stops without BE,
and initial stops on the entry bar. Counts in diagnostics.counts can also
include an open position at end of data. No forced fictitious end-of-data
fill is made. A stop on the entry bar does not establish the tick-by-tick
price path.
