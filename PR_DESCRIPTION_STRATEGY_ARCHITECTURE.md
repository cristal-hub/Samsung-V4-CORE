# DRAFT PR: Strategy Architecture & Selector (единый контракт, реестр, профили, выбор через CLI)

- **Base:** `f9c55b79b84e34839a79007d0eee94f3f04a3580` (main)
- **Branch:** `feature/strategy-architecture-selector`
- **Head:** актуальный HEAD указан в метаданных PR #5; реализация и Correction 01 опубликованы последовательными коммитами в одной ветке.
- **Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
  NO LIVE ORDERS / NO REAL MONEY

## Что делает PR

Вводит полноценный механизм выбора/переключения торговых стратегий
исторического бэктестера поверх принятой artifact-системы H.2
(Strategy Profiles & Registry), НЕ дублируя её и НЕ меняя ядро
движка:

1. **Единый контракт стратегии** (`StrategyAdapter`) — расширяемый
   интерфейс создания артефактов (definition, profile, блоки H.3,
   привязки выходов решений, контракт сигнального выхода) из явных
   параметров прогона.
2. **Реестр стратегий** (`StrategyCatalog`) — уникальный
   strategy_id/название/версия/описание/статус/параметры; fail-closed:
   дубликат запрещён, неизвестный id — ошибка БЕЗ fallback; каталоги
   изолированы (без глобального состояния).
3. **Профили из файлов** — parameter_profile_v1 с content_sha256;
   повреждение/правка задним числом обнаруживаются.
4. **Явный выбор** — `strategies list`, `strategies show`,
   `run --strategy-id --profile` с полной проверкой согласованности
   (стратегия/версия/profile_id/параметры); ранняя + повторная
   валидация профиля H.2.
5. **Активация выбора** — BacktestStack активирует выбор через
   принятый `ActiveSelectionManager` (фиксированный timestamp —
   детерминизм).
6. **Идентификация и воспроизводимость** — definition_sha256/
   profile_hash/profile_config_hash/profile_content_sha256/
   selection_mode в `backtest_summary.{json,md}` и
   `backtest_run_meta.json`; повторный прогон — байт-идентичные
   артефакты.
7. **Первая стратегия** — `sma_cross` подключена адаптером со статусом
   `AVAILABLE_TECHNICAL_DEMO` (НЕ прибыльная, НЕ рекомендована);
   тест-контурная `test_price_level` (`TEST_ONLY`) доказывает
   переключение и изоляцию и недоступна как рабочая.

## Изменённые файлы и причины

См. `STRATEGY_ARCHITECTURE_AND_SELECTOR_REPORT.md` §1.5 и
`STRATEGY_ARCHITECTURE_SHA256_MANIFEST.txt`. Кратко: 8 файлов
`historical_backtest/` изменены минимально (поведение sma_cross
сохранено), 4 новых модуля + 4 тестовых файла + ДЕМО-профиль +
настоящий отчёт и манифест.

## Защищённые области

0 изменённых файлов защищённых стадий (побайтовая сверка SHA-256 с
базой): H.2/H.3/historical_engine/virtual_*/risk_gate/
signal_interpretation/decision_*/runtime_orchestration/exit_*/
audit_ledger/durable_persistence. EXECUTION_DISABLED, FORCE_TRADE,
торговые пороги, ценообразование/комиссии/проскальзывание — без
изменений. PR #3 и PR #4 не затронуты. REGISTRY DRIFT не исправлялся.

## Тесты

155 passed (historical_backtest: 95 исторических + 60 новых,
матрица Stage H 25 пунктов); все соседние наборы совпадают с базой:
historical_engine 831, H.2 159+1 skip, runtime_orchestration 85,
decision_engine 180, virtual_execution 312, virtual_position 207,
risk_gate 93, signal_interpretation 53, decision_stream 62.
Первоначальный отчёт GLM был выполнен на Linux. Владелец отдельно провёл Windows acceptance базовой версии PR до Correction 01: historical_backtest 155 passed; historical_engine 831 passed; H2 159 passed/1 skipped; H3 150 passed; выбранные H7-наборы 1039 passed/25 skipped; exit_contracts, exit_glue, risk_gate, virtual_position и virtual_execution сообщены как зелёные. Повторный Windows acceptance ПОСЛЕ Correction 01 пока не выполнялся и не заявляется.

## Ограничения (задокументированы)

Exit-периоды профиля == entry-периоды (v1); Risk/Execution остаются в
конфигурации прогона (владельческая политика); sma_fast/sma_slow —
исторические поля демонстрационной стратегии (другие стратегии несут
параметры в strategy_parameters); производственная стратегия ровно
одна; подключение стратегий MOEX-STRATEGY-LAB — через явный адаптер.


## Correction 01 — результат независимого ревью

- Production catalog создаётся с production-ограничениями.
- TEST_ONLY и executable=False отклоняются при регистрации в production catalog.
- Адаптер без собственной реализации validate_config_parameters() отклоняется.
- Базовая реализация validate_config_parameters() теперь fail-closed (NotImplementedError).
- Дескриптор проверяется на тип и совпадение strategy_id; проверки повторяются при получении адаптера.
- Добавлены три регрессионных теста. Ожидаемый набор historical_backtest теперь 158 тестов; фактический результат после Correction 01 должен быть подтверждён владельцем на Windows.
- Изменения Correction 01 ограничены strategy_registry.py, strategy_catalog.py и test_strategy_registry.py. Protected H2/H3/H4/H5/H7, execution/risk modules, FORCE_TRADE, EXECUTION_DISABLED, комиссии, проскальзывание и торговые пороги не менялись.

**Текущий статус:** Draft PR. Не сливать до повторного Windows acceptance после Correction 01. Реальные MOEX CSV отсутствуют; запуск на реальном рынке не выполнялся.
