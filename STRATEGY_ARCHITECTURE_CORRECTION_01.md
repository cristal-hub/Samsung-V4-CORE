# STRATEGY ARCHITECTURE — CORRECTION 01

Дата: 2026-12-18  
Ветка: feature/strategy-architecture-selector  
Область: только historical_backtest Strategy Registry и его тесты.

## Причина

Независимое ревью PR #5 выявило, что production catalog полагался на то, что тестовые адаптеры не будут в него добавлены случайно. Сам StrategyCatalog не запрещал статус TEST_ONLY или executable=False. Кроме того, базовый метод validate_config_parameters() ничего не делал, поэтому новый адаптер мог не реализовать проверку параметров.

## Выполненные исправления

1. Добавлен режим StrategyCatalog(production=True).
2. build_production_catalog() использует production=True.
3. Production catalog отклоняет дескриптор со статусом TEST_ONLY.
4. Production catalog отклоняет executable=False.
5. Production catalog требует переопределённый validate_config_parameters().
6. Базовый validate_config_parameters() теперь бросает NotImplementedError вместо молчаливого пропуска валидации.
7. Проверяется тип StrategyDescriptor и соответствие descriptor.strategy_id значению adapter.strategy_id.
8. Ограничения повторно проверяются при получении адаптера из production catalog.
9. Добавлены три регрессионных теста:
   - test_production_catalog_rejects_test_only_adapter
   - test_production_catalog_rejects_non_executable_adapter
   - test_production_catalog_requires_explicit_parameter_validator

Обычный StrategyCatalog() оставлен доступным изолированным тестовым контурам, где TEST_ONLY адаптеры необходимы для проверки механизма переключения.

## Изменённые файлы

- historical_backtest/strategy_registry.py
- historical_backtest/strategy_catalog.py
- historical_backtest/tests/test_strategy_registry.py

Другие файлы движка, защищённые стадии H2/H3/H4/H5/H7, virtual_execution, virtual_position, risk_gate, EXECUTION_DISABLED, FORCE_TRADE, SL/TS/BE/TP, комиссии, проскальзывание и торговые пороги не менялись в Correction 01.

## Проверки

До Correction 01 владелец выполнил на Windows:
- historical_backtest: 155 passed;
- historical_engine: 831 passed;
- H2: 159 passed, 1 skipped;
- H3: 150 passed;
- выбранные H7: 1039 passed, 25 skipped;
- exit_contracts, exit_glue, risk_gate, virtual_position и virtual_execution сообщены владельцем как зелёные.

Эти результаты относятся к предыдущей ревизии. После Correction 01 требуется повторно выполнить на Windows:

```powershell
py -3.11 -m pytest historical_backtest\tests -q
py -3.11 -m pytest historical_engine\tests -q
```

Ожидаемое число тестов historical_backtest — 158; это ожидание, не заявленный результат. До повторного запуска нельзя считать Correction 01 принятой.

Реальные MOEX CSV отсутствуют. Реальный рыночный прогон не выполнялся. sma_cross остаётся AVAILABLE_TECHNICAL_DEMO и не является подтверждённой прибыльной стратегией.

## Решение

Correction 01 закрывает найденные замечания безопасности production registry и документации. Слияние PR запрещено до успешного Windows acceptance именно текущего HEAD.
