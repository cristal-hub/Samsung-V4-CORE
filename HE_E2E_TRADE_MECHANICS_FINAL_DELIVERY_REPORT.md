# HE-E2E TRADE MECHANICS — ИТОГОВЫЙ ОТЧЁТ ПОСТАВКИ
## Функциональная стадия «END-TO-END HISTORICAL BACKTEST»

**База (main):** `81c0e709f536749b21e7a9b6f5d16c037b7c8c20`
**Ветка:** `functional/e2e-trade-mechanics` (отдельная, от актуального main)
**HEAD:** `ba8f48021e4d8f2f273739d80ba4e414a0e20ea8` — 1 коммит
**Correction 01 / PR #3:** не затронуты (не сливались, не переносились)
**Интерпретатор:** Python 3.11.18 (venv песочницы, Linux); **Windows acceptance — отдельная владельческая процедура, НЕ выполнялась и не заявляется**
**Статус приёмки: ГОТОВО К ПРОВЕРКЕ ВЛАДЕЛЬЦЕМ** (не «принято»)

---

## 1. Что уже работало до изменений (подтверждено на main 81c0e70)

Сквозная цепочка исторического бэктеста была реализована и работала на
синтетических данных end-to-end:

* загрузка CSV → `HistoricalDataSource` (SHA-256, строгая валидация, fail-closed);
* закрытые свечи → `BAR_CLOSED` в порядке (event_time, FIGI), без look-ahead;
* стратегия SMA-cross (демонстрационная, параметры из JSON-конфигурации);
* решение `DecisionEngine` по block-outputs → `SignalInterpreter` → `RiskGate`;
* вход виртуальными ордерами `ExecutionEngine` по OPEN следующего бара
  с проскальзыванием и комиссией (`BacktestNextBarOpenPriceProvider`);
* сопровождение позиции `BacktestStopEngine`: SL / Trailing / Breakeven / TP,
  консервативная внутрисвечная модель (гэп → OPEN; SL старше TP; уровни
  действуют со следующей свечи);
* выходы через glue-адаптер поверх публичного `VPM.apply` (полная родословная
  SignalRecord + RiskVerdict + ExecutionPrice);
* журнал сделок `trades.csv`/`trades.jsonl` (все поля ТЗ §6),
  `execution_events.jsonl`, `equity_curve.csv`, `backtest_summary.json/.md`,
  `backtest_run_meta.json`;
* финансовая статистика: сделки, win/loss, gross/gross loss, комиссия,
  проскальзывание, net, Profit Factor, Max Drawdown, средние, серии,
  удержание; честный `NOT_AVAILABLE` без подмены нулями.

Базовые наборы на main: historical_backtest 95, virtual_position 207,
historical_engine 831 — зелёные.

## 2. Карта фактического исполнения (кратко)

```
CSV → HistoricalDataSource.load → HistoricalDataset (SHA-256)
  → HistoricalEventDriver (BAR_CLOSED, порядок (event_time, FIGI))
  → composition.run: [окно ордеров: вход по OPEN+slippage]
                     [SMA-блоки по close] → [DecisionEngine] → [RiskGate]
  → VPM (единственный владелец позиций; OPENED/CLOSED в PositionJournal)
  → runner: защитные уровни ДО свечи → VPM.apply (PROTECTIVE)
            отложенный сигнальный выход по OPEN следующей свечи
            обновление экстремумов/TS/BE — со следующей свечи
  → BacktestPortfolio (Decimal: realized/unrealized/equity/exposure)
  → assemble_trades → TradeJournalWriter → compute_summary → артефакты
```

## 3. Функциональная оценка: методика и результаты

Проводились атаки на торговую механику через РЕАЛЬНЫЙ конвейер
(не unit-заглушки), с независимым Decimal-пересчётом ожидаемых значений:

| Проба | Сценарий | Результат |
|---|---|---|
| C | чистый SL: уровень, гэп-семантика, slippage SELL, убыток | PASS |
| D | сигнальный выход: ref=OPEN след. бара, exec-цены, время сигнала | PASS |
| E | Take Profit: ref=уровень цели, exec с slippage, прибыль | PASS |
| A | SL на баре входа (holding_bars=0, same-event выход) | PASS |
| B | Breakeven: перенос стопа на вход, закрытие по BE-уровню | PASS |
| G | end_of_data=CLOSE_AT_LAST_CLOSE: END_OF_DATA-выход | PASS |
| F | полный CLI-прогон реального multi-конфига (5 инструментов, 900 баров, max_total_exposure=1 млн) | PASS: 94 сделки, 5 инструментов, сводка сходится с журналом, состояние по инструментам корректно, 1 открытая позиция на конец (MARK_TO_MARKET) |
| H | фильтр дат start/end: 576 обработано, 624 пропущено, честный NOT_AVAILABLE при нуле сделок | PASS |

Дополнительно:

* **Дифференциальный аудит статистики**: все 24 показателя
  `backtest_summary.json` пересчитаны независимо из `trades.jsonl` +
  `equity_curve.csv` на 94 сделках — полное совпадение (расхождение
  max_drawdown 0.01 объясняется округлением equity_curve.csv до копеек;
  внутри отчёта значение считается на нераспылённой Decimal-кривой).
  Отсутствие убыточных сделок → `gross_loss`/`profit_factor` честно
  NOT_AVAILABLE (нуль-подмена отсутствует).
* **Детерминизм**: два CLI-прогона одной конфигурации → все 7 артефактов
  байт-в-байт идентичны.
* **Арифметика сделок**: 22/22 сделок прогона 1200 баров — gross/net/комиссии
  пересчитаны независимо, расхождений нет.
* **Загрузчик данных**: проверка правил — реальный формат данных владельца
  (сессионные гэпы, volume=0, is_complete) принимается; fail-closed только
  на реальных дефектах (дубликаты, движение времени назад, некорректная
  OHLC-геометрия, не-UTC время).

**Вывод оценки: функциональный пробел в торговой механике НЕ обнаружен.**
Цепочка «свечи → сигнал → вход → SL/TS/BE → выход → журнал → статистика»
работает корректно на всех проверенных сценариях.

## 4. Обнаруженный функциональный пробел (реализованное исправление)

**Пробел: единственная реальная точка входа владельца для сквозного прогона —
CLI `python -m historical_backtest run --config <json>` — не была покрыта ни
одним тестом.**

* Все 95 существующих тестов historical_backtest вызывают `BacktestRunner`
  программно (run_config) и передают `signal_times_by_decision={}`.
* Ни один тест не выполнял: загрузку конфигурации из JSON-файла, загрузку
  набора из CSV-файлов, сборку signal_times из журнала ордеров, запись ВСЕХ
  артефактов на диск, коды возврата 0/2/3/4/5, консольный вывод.
* Регрессия на этом пути (поломка записи артефактов, потеря колонки
  журнала, неверный код возврата, «None» в консоли) была бы замечена
  только владельцем на реальном прогоне — т.е. ровно в момент целевого
  сквозного прогона.

**Второй, сопутствующий дефект (исправлен):** при прогоне без сделок
консоль печатала `net profit : None` — сырой Python-None вместо явного
статуса неполного результата, требуемого ТЗ §5/§7.1
(«недостаточные данные → явная ошибка или статус неполного результата»).
В JSON/MD честный `NOT_AVAILABLE` был, в консоли — нет.

## 5. Почему это мешало целевому сквозному прогону

Критерий успеха стадии — «реальное продвижение к сквозному прогону».
Сквозной прогон владельца физически проходит через CLI-путь и артефакты.
Единственная незащищённая регрессиями поверхность была именно она. После
исправления весь путь владельца — от JSON-конфигурации и CSV до каждого
артефакта — зафиксирован 14 regression-тестами на уровне результатов
исполнения (не наличия классов).

## 6. Что исправлено

1. **Новый `historical_backtest/tests/test_cli_end_to_end.py`** — 14 тестов
   полного CLI-пути (детализация в §8).
2. **`historical_backtest/cli.py`** — `console_metric()`: печать явного
   `NOT_AVAILABLE (причина)` вместо сырого `None` (2 строки вывода;
   +18/−4 строк всего).
3. **`historical_backtest/SHA256SUMS.txt`** — пересобран (30 записей):
   новый SHA cli.py, новая запись теста.

Никакие торговые правила, параметры, пороги, стратегия, модель расходов —
не изменялись.

## 7. Изменённые файлы (полный список)

| Файл | Изменение |
|---|---|
| `historical_backtest/cli.py` | +18/−4: `console_metric`, 2 места печати, экспорт |
| `historical_backtest/tests/test_cli_end_to_end.py` | новый, 14 тестов (~430 строк) |
| `historical_backtest/SHA256SUMS.txt` | пересобран (30 записей) |

Полный diff: `e2e_trade_mechanics_full.diff` (23.1 KB); патч:
`0001_e2e_trade_mechanics_cli_regression.patch`.

## 8. Проверенные сценарии виртуальных сделок (ТЗ §7, 10/10)

| # | Сценарий | Уровень | Тест/проба |
|---|---|---|---|
| 1 | Вход и успешное закрытие | runner + CLI-артефакты | test_full_pipeline_known_result; test_cli_trade_arithmetic_exact_known_result |
| 2 | Закрытие по Stop Loss | runner + CLI-артефакты | test_stop_loss_integration_closes_position; test_cli_stop_loss_scenario_artifact |
| 3 | Срабатывание Trailing Stop | runner | test_trailing_stop_integration |
| 4 | SL → Breakeven и закрытие | runner + CLI-артефакты | test_breakeven_integration_not_retroactive; test_cli_breakeven_scenario_artifact |
| 5 | Сделка с прибылью | runner + CLI | известный ряд: net 1020.50, result WIN |
| 6 | Сделка с убытком | runner + CLI | STOP_LOSS-сценарии, gross < 0 |
| 7 | Комиссия и проскальзывание | runner + CLI-артефакты | 6.4915/7.0085, slip-цены — точные значения |
| 8 | Корректная запись журнала | runner + CLI-артефакты | test_trade_record_contains_all_required_fields; test_cli_trades_csv_schema_exact |
| 9 | Итоговая статистика | runner + дифференциальный аудит | 24/24 показателя на 94 сделках |
| 10 | Отсутствие повторных/противоречивых событий | runner + multi-CLI | test_no_double_execution_of_same_event; проба F (per-instrument state) |

## 9. Финансовые результаты, которые теперь получает владелец

Все показатели ТЗ §7.1/§7.2 — подтверждены дифференциальным аудитом:
количество сделок; прибыльные/убыточные; валовая прибыль; валовый убыток;
комиссия; проскальзывание; чистая прибыль (+%); Profit Factor; Max
Drawdown (валюта и %); средняя прибыль/убыток; Expectancy; серии
win/loss; оборот; realized/unrealized/total equity; открытые позиции на
конец; удержание (бары/длительность); модель учёта. Пример реального
прогона (multi, 5 инструментов, 900 баров): 94 сделки, net 55 001.04,
комиссии 2 231.46, проскальзывание 894.05, оборот 4 462 926.30,
max DD 768.12 (0.077%).

## 10. Результаты тестирования (точные команды и счётчики)

Интерпретатор: `/home/z/my-project/work/venv311/bin/python` (Python 3.11.18).

| Набор | Команда | Результат |
|---|---|---|
| historical_backtest | `python -m pytest historical_backtest/tests -q` | **109 passed** (95 база + 14 новых) |
| historical_backtest strict | `... -q -W error::FutureWarning` | 109 passed |
| virtual_position | `python -m pytest virtual_position/tests -q` | 207 passed |
| historical_engine | `python -m pytest historical_engine/tests -q` | 831 passed |
| decision_engine / decision_stream / risk_gate / signal_interpretation | per-package -q | 180 / 62 / 93 / 53 passed |
| virtual_execution / exit_glue / exit_contracts / audit_ledger | per-package -q | 312 / 85 / 445 / 154 passed |
| runtime_orchestration / execution_audit_glue | per-package -q | 85 / 54 passed |

Полный лог: `HE_E2E_TRADE_MECHANICS_REGRESSION_LOG.txt`.

**T-0 runner (`scripts/run_regression.py`) — REGISTRY DRIFT (fail-closed),
прогон не выполнялся.** Причина — пре-существующая (присутствует на
main 81c0e70 без моих изменений): корни `historical_backtest/tests` и
`verification/he_p16_stage_f3/tests` отсутствуют в реестре REGISTRY
runner'а; классификация корней — владельческое решение (см. §13).

## 11. Подтверждение неизменности защищённых стадий

* Принятый аудит-скрипт `r1_2_protected_audit.py` (28 эталонных файлов):
  текущее дерево идентично состоянию main 81c0e70; два MISMATCH против
  R1.2-эпохи (`historical_engine/virtual_integration.py`,
  `virtual_execution/composition.py`) существуют на main БЕЗ моих
  изменений — это легитимная эволюция позднее принятых стадий
  (F1/F2/F3/WRC), не результат этой поставки.
* Расширенный набор 33 файлов (28 + VPM manager/state/policy, risk_gate
  gate/policy, strategy_runtime/blocks): SHA-256 до/после — 33/33
  идентичны (`HE_E2E_TRADE_MECHANICS_PROTECTED_SHA_AUDIT.txt`).
* Diff ограничен `historical_backtest/` — защищённые поверхности
  (H2–H7.5, SF-0/1/2, strategy, EXECUTION_DISABLED, composition.py,
  carrier_integration.py) не затронуты.
* `EXECUTION_DISABLED == True` не изменялся; боевых импортов нет
  (AST-тесты пакета зелёные, включая скан нового файла).

## 12. Следующий функциональный шаг к полноценному прогону

1. **REAL_DATA_RUN (критический путь):** владелец заполняет
   `configs/backtest/sma_cross.json` реальными FIGI/lot_size/tick_size/
   price_precision и путями к CSV (формат: `time,open,high,low,close,volume`,
   ISO-8601 UTC, строго возрастающее время; сессионные гэпы допустимы) и
   выполняет `py -3.11 -m historical_backtest run --config ...` на Windows.
   Это единственный оставшийся шаг к первому реальному сквозному прогону
   (в отчёте стадии SF зафиксирован REAL_DATA_RUN: NOT_RUN_DATA_NOT_AVAILABLE).
2. Классификация владельцем тестового корня `historical_backtest/tests` в
   реестре T-0 runner'а (устраняет fail-closed drift, возвращает полный
   регресс в штатный контур).
3. Далее — по дорожной карте: собственная стратегия владельца через
   block-контракты (требует OD-решений; вне минимального объёма этой стадии).

## 13. Ограничения и вопросы владельцу

1. **Windows acceptance NOT RUN** — выполняется владельцем отдельно; Linux-прогоны его не заменяют.
2. **Registry drift** (пре-существующий): требуется владельческая
   классификация корня `historical_backtest/tests` (и
   `verification/he_p16_stage_f3/tests`) в REGISTRY runner'а.
3. **SHORT-семантика демо-стратегии**: вход SHORT на cross_up —
   документированное поведение v1 (направление из конфигурации, ТЗ §4.4);
   не менялось.
4. Данные в песочнице синтетические (реальные CSV отсутствуют, данные не
   выдумывались и не скачивались); все числовые утверждения этой поставки
   получены на синтетических рядах с независимым пересчётом.
5. `holding_duration` валиден только для 5m (конфигурация жёстко требует
   `interval=="5m"`; расширение таймфреймов — отдельное решение).

## 14. Состав поставки

| Артефакт | Назначение |
|---|---|
| `e2e_trade_mechanics_incremental_from_main_81c0e70.bundle` (7.5 KB) | **основной**: восстановление ветки поверх вашего локального main 81c0e70 |
| `e2e_trade_mechanics_full.bundle` (63.9 MB) + части 1of3/2of3/3of3 (≤25 MB для веб-загрузки GitHub) | полная история ветки (нужен, только если main 81c0e70 недоступен локально) |
| `0001_e2e_trade_mechanics_cli_regression.patch` | альтернатива: `git am` на main |
| `e2e_trade_mechanics_full.diff` | полный diff main → HEAD |
| `HE_E2E_TRADE_MECHANICS_SHA256_MANIFEST.txt` | SHA256 всех артефактов |
| `HE_E2E_TRADE_MECHANICS_REGRESSION_LOG.txt` | лог всех прогонов |
| `HE_E2E_TRADE_MECHANICS_PROTECTED_SHA_AUDIT.txt` | аудит 28 защищённых файлов |
| `HE_E2E_TRADE_MECHANICS_PR_DESCRIPTION.md` | готовый текст Draft PR |
