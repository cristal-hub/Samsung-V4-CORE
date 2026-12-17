# IMPLEMENTATION REPORT — HISTORICAL BACKTESTER (Samsung-V4-CORE)

**Задача:** полноценный исторический бэктестер торговых стратегий (единое ТЗ, фазы 1–6).
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
**Baseline репозитория:** commit `26b848ea8454a0eab2df83705505a67a249115c9` (main).
**Дата отчёта:** 2026-12-18 (среда исполнения — Linux-песочница; целевая среда владельца — Windows, Python 3.11).

---

## 1. Краткое описание реализованного бэктестера

Реализован новый изолированный пакет `historical_backtest/`, дающий владельцу возможность: выбрать стратегию из JSON-конфигурации, подать исторические 5-минутные OHLCV CSV, прогнать стратегию через полный вычислительный контур (DecisionEngine по block-outputs), исполнить сигналы виртуально, повести позиции через SL/TS/BE/TP, учесть комиссии и проскальзывание, записать каждую сделку в журнал и получить проверяемый финансовый отчёт.

Единственный способ запуска:

```powershell
py -3.11 -m historical_backtest run --config configs/backtest/sma_cross.json --out-dir reports\backtest\sma_cross_backtest
```

Цикл: `Historical CSV → HistoricalDataset → BAR_CLOSED (порядок (event_time, FIGI)) → Strategy Decision → Signal → Risk Gate → Virtual Order/Fill (входы) / Glue Exit (выходы) → Position Lifecycle (VPM) → Trade Journal → Backtest Report`.

Артефакты прогона: `backtest_summary.json`, `backtest_summary.md`, `trades.csv`, `trades.jsonl`, `equity_curve.csv`, `execution_events.jsonl`, `backtest_run_meta.json`.

## 2. Какие существующие компоненты повторно использованы

| Компонент | Использование в бэктестере |
|---|---|
| `historical_engine.HistoricalDataSource/HistoricalDataset` | загрузка CSV, проверки качества, SHA-256 набора, канонизация времени |
| `historical_engine.HistoricalEventDriver + SimulationClock` | детерминированный поток BAR_CLOSED (порядок (event_time, FIGI), монотонность, дедуп) |
| H.2 `strategy_definitions`, `parameter_profiles`, `block_registry`, `active_selection`, `validators` | DefinitionDocument/ParameterProfile из конфигурации, каталог блоков, канонический SHA-256 |
| H.3 `strategy_runtime` | RuntimeInstance + ExecutiveBlockRegistry (реальные SMA-блоки) |
| H.5 `runtime_orchestration` | InstrumentDirectory, RuntimeAssembler, RunSpec/ExecutionRunRegistry, диспетчер, SequentialEventLoop |
| H.6 `decision_engine` | DecisionEngine: обязательное условие `cross_up is_true` по block-outputs |
| H.7.0 `decision_stream`, H.7.1 `signal_interpretation`, H.7.2 `risk_gate` | конвейер решение→сигнал→риск (оригинальный Signal Dictionary: ENTRY_SIGNAL/EXIT_SIGNAL/NO_SIGNAL/ERROR_SIGNAL) |
| H.7.3.1 `virtual_position` | единственный владелец жизненного цикла позиций (FLAT→OPEN→CLOSED), реализованный PnL, PositionJournal |
| H.7.5 `virtual_execution` | ExecutionEngine (`execution_enabled=True` ТОЛЬКО здесь), виртуальные ордера/филлы, ExecutionCompositionRoot, ExecutionJournal |
| `compat` Stage A мост | валидация/нормализация параметров профиля (через принятый `validate_profile`) |

## 3. Какие новые компоненты добавлены

```
historical_backtest/
    __init__.py            — bootstrap путей H.2/H.3, защитный реэкспорт EXECUTION_DISABLED
    errors.py              — иерархия BacktestError c reason_code
    config.py              — JSON-конфигурация: строгая схема, валидация, config_sha256
    strategy_blocks.py     — ПРОДАКШЕН-блоки sma_cross_entry/sma_cross_exit (контракт H.3 BlockExecutor)
    strategy_adapter.py    — definition/profile mapping из конфигурации
    runtime_wiring.py      — единая явная композиция стека (BacktestStack)
    execution_adapter.py   — BacktestNextBarOpenPriceProvider (OPEN+slippage), BacktestGlueExitExecutor
    stop_engine.py         — SL/TS/BE/TP: уровни, консервативная внутрисвечная модель
    portfolio.py           — капитал/экспозиция/серии убытков (Decimal)
    cost_model.py          — BacktestCostModel: комиссия от фактического оборота, проскальзывание (Decimal)
    runner.py              — оркестратор прогона (последовательность ТЗ §5.6)
    trade_journal.py       — журнал сделок (все поля ТЗ §6) + provenance
    report.py              — метрики ТЗ §7.1, summary json/md, equity_curve.csv
    cli.py, __main__.py    — CLI `python -m historical_backtest run --config ...`
    tests/                 — 95 тестов (9 файлов)
configs/backtest/
    sma_cross.json         — готовая конфигурация (шаблон; FIGI/лотность — заполнить владельцу)
    sma_cross_multi.json   — мультиинструментальный шаблон GAZP/LKOH/ROSN/SBER/VTBR
```

## 4. Какие существующие файлы изменены и почему

**Ни один существующий файл не изменён.** `git status --short` на baseline `26b848e`: только новые каталоги `configs/` и `historical_backtest/` (untracked). Минимальный diff отсутствует по построению.

## 5. Какие контракты остались неизменными

* `historical_engine/virtual_integration.py::EXECUTION_DISABLED = True` — не тронут; тест `test_safety.py::test_execution_disabled_contract_intact` проверяет константу и то, что стек не вызывает `VirtualIntegrationBuilder`/`VirtualHistoryRunner` (AST-проверка).
* Signal Dictionary (`ENTRY_SIGNAL/EXIT_SIGNAL/NO_SIGNAL/ERROR_SIGNAL`) и политика интерпретации v1 — не расширены.
* Словари VPM/RiskGate/Execution (закрытые таксономии) — не расширены; никаких новых kinds.
* `FeesPolicy` (PER_TRANSITION_AMOUNT) — не изменён (см. §9.4 ТЗ и раздел 10 ниже).
* Защищённые стадии H2–H7, SF-0/SF-1/SF-2, `verification/` — не затронуты; наборы H2 (159 passed) и H3 (150 passed) зелёные.

## 6. Результаты тестирования (реальные запуски)

Среда: Linux-песочница, CPython **3.12.16**, pytest. Команда: `python3 -m pytest historical_backtest/tests -q`.

```
95 passed in 6.30s
```

Покрытие по фазам ТЗ (§12):

| Файл тестов | Фаза | Тестов |
|---|---|---|
| test_config.py | Фаза 6 (конфигурация) | 22 |
| test_strategy_blocks.py | Фаза 1 (блоки/индикаторы) | 8 |
| test_strategy_execution.py | Фаза 1 (исполнение стратегии, look-ahead) | 7 |
| test_position_lifecycle.py | Фаза 2 (позиции, SHORT, дедуп) | 6 |
| test_risk_management.py | Фаза 3 (SL/TS/BE/TP, гэпы, консервативность) | 20 |
| test_trading_costs.py | Фаза 4 (комиссии/проскальзывание) | 6 |
| test_trade_journal.py | Фаза 4 (журнал) | 4 |
| test_backtest_report.py | Фаза 5 (отчёт) | 6 |
| test_end_to_end.py | сквозные (§12.5) | 6 |
| test_safety.py | безопасность (§12.6) | 10 |

**Python 3.11: НЕ ЗАПУСКАЛСЯ** (в песочнице интерпретатор 3.11 отсутствует — есть 3.12.16 и 3.13 без pytest). Код написан в подмножестве, совместимом с 3.11: только stdlib, без синтаксиса 3.12+, без зависимостей. Владельцу рекомендуется прогон на `py -3.11`; результат этого прогона в отчёт НЕ включается, пока он не выполнен.

Регрессия соседних пакетов на том же дереве (реальные запуски, по-пакетно — совместный запуск нескольких корней тестов в одном pytest-процессе является заранее существующим ограничением репозитория, подтверждено на чистом клоне):

```
historical_engine:  830 passed, 1 failed*    (*test_hep12_s2_filesystem_safety — см. §8)
virtual_execution:  312 passed
runtime_orchestration: 85 passed
virtual_position:   207 passed
risk_gate: 93 | decision_engine: 180 | signal_interpretation: 53 | decision_stream: 62
exit_contracts: 445 | exit_glue: 85 | audit_ledger: 154 | execution_audit_glue: 54
H2 (принятая база): 159 passed, 1 skipped
H3 (принятая база): 150 passed
```

## 7. Результаты сквозного теста (с ручной проверкой)

Сквозной тест `test_end_to_end.py::test_full_pipeline_known_result` на детерминированном синтетическом ряде (SMA 5/10, все уровни входа/выхода рассчитаны заранее):

| Параметр | Ожидание (ручной расчёт) | Факт |
|---|---|---|
| cross_up | бар index 15 (закрытие 129.80) | бар index 15 |
| Вход | OPEN бара 16 = 129.80 → exec 129.83 (slip 0.02%, точность 2) | 129.83 |
| cross_down | бар index 47 (закрытие 140.20) | бар index 47 |
| Выход | OPEN бара 48 = 140.20 → exec 140.17 | 140.17 |
| Комиссия входа | 129.83×100×0.05% = 6.4915 | 6.4915 |
| Комиссия выхода | 140.17×100×0.05% = 7.0085 | 7.0085 |
| Gross PnL | (140.17−129.83)×100 = 1034.00 | 1034.00 |
| Net PnL | 1034.00 − 6.4915 − 7.0085 = 1020.50 | 1020.50 |
| Капитал | 100000 + 1020.50 = 101020.50 | 101020.50 |

Пример рассчитанной сделки из CLI-прогона (демо-конфигурация со всеми защитными уровнями, synthetic data, логи сохранены): вход signal 11:15 → fill 11:20 (OPEN 129.80 → exec 129.83, комиссия 6.4915, slippage 3.00); выход 11:25 по trailing-стопу (гэп: OPEN 130.30 → exec 130.27, комиссия 6.5135, slippage 3.00); gross 44.00; net 30.995 → отчёт 31.00; причина выхода TRAILING_STOP; result WIN.

Детерминизм: два прогона одной конфигурации дают **бит-в-бит идентичные** наборы артефактов (проверено SHA-256 всех 7 файлов; лог `cli_run_1.log`/`cli_run_2.log`, `delivery_digests.json`).

## 8. Проверка комиссии и проскальзывания

* Тест `test_trading_costs.py::test_buy_slippage_and_commission_manual_arithmetic` — пример ТЗ §12.4: покупка 100 по reference 100.00 → exec **100.02**, оборот 10002, комиссия **5.001**.
* `test_sell_slippage_and_commission_manual_arithmetic` — продажа 100 по reference 101.00, точность 4 → exec **100.9798**, комиссия **5.048990**.
* `test_gross_net_no_double_counting` — gross по ценам исполнения (проскальзывание внутри цен), net = gross − комиссии (единый вычет).
* Модель: комиссия от **фактического оборота** каждой стороны (ТЗ §9.1); проскальзывание — в неблагоприятную сторону (покупка вверх, продажа вниз; SHORT симметрично); округление цены — только по явной `price_precision` инструмента (ROUND_HALF_UP), исходные OHLC не изменяются; reference и execution цены хранятся раздельно (ТЗ §9.2).

## 9. Проверка SL/TS/BE (реальное влияние)

Unit-тесты `test_risk_management.py` на точно заданных состояниях + интеграционные на известном ряде:

* **SL**: закрывает позицию по стоп-уровню; гэп через стоп → исполнение по OPEN (§5.5 п.2); активен с бара входа.
* **TS**: следует за благоприятным экстремумом; новый уровень действует только со следующей свечи (§5.5 п.4); не ухудшается (LONG — только вверх, SHORT — только вниз); атрибуция причины — по компоненту, образующему эффективный стоп.
* **BE**: активация по благоприятному экстремуму ≥ trigger_pct; перенос на вход+offset; **не ретроспективен** (§5.5 п.5) — выход только со следующей свечи.
* **TP**: лимитная семантика (гэп за целью → исполнение по OPEN — лучше цели); **SL приоритетнее TP в одной свече** (§5.5 п.3).
* **Конец данных**: MARK_TO_MARKET — позиция остаётся открытой, отражается как нереализованная (без фиктивного закрытия); CLOSE_AT_LAST_CLOSE — явное закрытие по последнему close с причиной END_OF_DATA.

## 10. Проверка отсутствия look-ahead

* Вход: сигнал по закрытию бара N исполняется только по OPEN бара N+1 (проверено `test_no_look_ahead_signal_executes_on_next_bar_open`: `fill_bar_index == signal_bar_index + 1`).
* Разогрев: до накопления `sma_slow` закрытий сигналов нет (`test_warmup_generates_no_trades`).
* Выходы: cross_down бара N исполняется на OPEN бара N+1; защитные стопы проверяются по OHLC ТЕКУЩЕЙ свечи уровнями, действовавшими ДО неё; новые уровни трейлинга/BE применяются со следующей свечи.
* Запрещённые вызовы времени/случайности в коде пакета — AST-тест `test_no_random_uuid_wallclock_in_package_code` (uuid/random/datetime.now и т.п. — ноль вхождений).

## 11. Проверка отсутствия реальных брокерских вызовов

* AST-скан пакета: нет импортов socket/ssl/requests/urllib/http.client/grpc/tinkoff/telegram/threading/asyncio (`test_no_network_broker_imports_in_package`).
* Нет идентификаторов боевых API (place_order/cancel_order/TinkoffClient/urlopen/…) (`test_no_broker_api_identifiers_in_source`).
* Стек не содержит брокерских объектов; ордера — только `VirtualOrder` (`test_no_real_orders_possible`).
* Конфигурация закрыта: неизвестные поля верхнего уровня (в т.ч. попытки «боевого» включения) отклоняются схемой (`test_config_cannot_enable_live_mode`).
* Исходные CSV не изменяются: SHA-256 до/после прогона совпадают (`test_source_csv_not_modified_by_run`).
* `EXECUTION_DISABLED == True` HE-3 сохраняется; стек его не обходится и fixture-каталог HE-3 не использует (`test_execution_disabled_contract_intact`).

## 12. Статус запуска на реальных данных

**REAL_DATA_RUN: NOT_RUN_DATA_NOT_AVAILABLE.**

Реальные CSV в песочнице отсутствуют; данные не скачивались и не выдумывались (ТЗ §18). Подготовлены готовые конфигурации: `configs/backtest/sma_cross.json` (один инструмент) и `configs/backtest/sma_cross_multi.json` (GAZP/LKOH/ROSN/SBER/VTBR). **Владелец должен заполнить реальные FIGI, lot_size, tick_size, price_precision и пути к CSV** — в поставке стоят заведомо синтетические FIGI-плейсхолдеры (BBG000000001…), чтобы не выдумывать инструментальные метаданные (ТЗ §10). Команда для реального прогона:

```powershell
py -3.11 -m historical_backtest run --config configs/backtest/sma_cross.json
```

(артефакты по умолчанию — `reports/backtest/<run_id>/`).

## 13. Известные ограничения и незавершённые функции

1. **Денежный режим размера позиции** (FIXED_MONEY) не поддержан: контракт `PositionOperationPolicy` (PD-4/PD-7) допускает только фиксированные на прогон количества; поддержан FIXED_QUANTITY (по инструменту из конфигурации). Расширение потребовало бы изменения защищённого контракта — не выполнялось.
2. **Выходы исполняются glue-адаптером через публичный `VPM.apply`**, а не через окно ордеров H.7.5. Обоснование: окно ордеров одношансовое (ордер бара N исполняется только на N+1) и не выражает внутрисвечные исполнения защитных стопов (ТЗ §5.5); кроме того, `confirm_fill_applied` карантинит экземпляр на диагностическом переходе (`NON_STATE_CHANGING_TRANSITION`, engine.py), что делает EXIT-ордер против уже закрытой позиции фатальным. Жизненный цикл позиции в любом случае ведёт единственный владелец — VPM; полная родословная выхода (SignalRecord + RiskVerdict через реальный RiskGate + ExecutionPrice SAME_EVENT_LATER_POINT) сохраняется в журналах.
3. **FeesPolicy VPM — явные нули**: процентные комиссии от оборота считаются `BacktestCostModel` (ТЗ §9.4 прямо предписывает отдельную модель и запрещает подмену процента фиктивной константой); VPM realized PnL == gross PnL; двойного учёта нет (проверено тестами).
4. **Unrealized PnL — нетто-база**: включает уплаченную комиссию входа (комиссия выхода неизвестна до закрытия); модель учёта зафиксирована в `backtest_summary.json → accounting_model`.
5. **Приоритет защитного выхода над сигнальным в одной свече** (CONSERVATIVE_STOP_FIRST): если на одном баре срабатывает стоп и есть отложенный сигнальный выход — исполняется защитный (худший для стратегии сценарий), сигнальный отменяется с записью причины в журнал.
6. **Таймфрейм**: только 5m; мультивалютность не поддержана (валюты инструментов и account должны совпадать).
7. **hep12 filesystem-safety**: в git-worktree песочницы тест падает из-за отсутствия каталога `.git/` (там он — файл-указатель); в полном клоне тест проходит — артефакт среды, не поставки.
8. **Python 3.11** владельцем не прогонялся (см. §6); 3.13 в песочнице недоступна для pytest.
9. Одна позиция на инструмент, без частичных исполнений/усреднения/мартингейла (ТЗ §4.4 — поддержано контрактами VPM: ENTRY_IGNORED_POSITION_OPEN + MAX_POSITIONS_PER_INSTRUMENT=1 в RiskGate).

## 14. Приёмка по Gate 1–8

| Gate | Статус | Основание |
|---|---|---|
| 1 Strategy | PASS | сигналы вычисляются DecisionEngine по block-outputs; разогрев; look-ahead отсутствует (§7/§10) |
| 2 Execution | PASS | ENTRY-сигналы → виртуальные ордера → fill по OPEN+slippage; повторный вход блокируется gate (VPM-диагностика ENTRY_IGNORED невозможна) |
| 3 Risk | PASS | SL/TS/BE/TP закрывают позиции; консервативная внутрисвечная модель покрыта 20 тестами |
| 4 Accounting | PASS | комиссия от фактического оборота каждой стороны; slippage в цене; gross≠net; двойного учёта нет |
| 5 Journal | PASS | все поля ТЗ §6; причины входа/выхода; фиктивных закрытий нет |
| 6 Report | PASS | метрики согласованы с журналом; equity curve; открытые позиции отдельно; NOT_AVAILABLE без подмены нулём |
| 7 Configuration | PASS | стратегия/параметры из JSON; config_sha256 в отчёте и meta; детерминизм |
| 8 Safety | PASS | §11; EXECUTION_DISABLED не тронут; защищённые стадии зелёные |

## 15. Состав поставки

ZIP `SF2_F3A_DELIVERY_HISTORICAL_BACKTESTER.zip` распаковывается в корень репозитория (пути относительные, без папки-обёртки): `historical_backtest/**` (код + тесты + отчёт), `configs/backtest/*.json`, `historical_backtest/SHA256SUMS.txt`. Без `.git`, `__pycache__`, исходных CSV, архивов внутри архива. Commit/push/PR не выполнялись.
