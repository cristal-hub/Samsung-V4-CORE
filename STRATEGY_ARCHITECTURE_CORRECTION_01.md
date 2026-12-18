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

## Изменённые файлы Correction 01

- historical_backtest/strategy_registry.py
- historical_backtest/strategy_catalog.py
- historical_backtest/tests/test_strategy_registry.py

Другие файлы движка, защищённые стадии H2/H3/H4/H5/H7, virtual_execution, virtual_position, risk_gate, EXECUTION_DISABLED, FORCE_TRADE, SL/TS/BE/TP, комиссии, проскальзывание и торговые пороги не менялись в Correction 01.

## Windows acceptance — выполнено владельцем

Проверенная кодовая ревизия: `4afdf93f7c17a3495424eb2cbd44eee56b0ebfa0`  
Среда: Windows, Python 3.11.

Команды и фактические результаты:

```powershell
py -3.11 -m pytest historical_backtest\tests -q
# 158 passed in 29.41s

py -3.11 -m pytest historical_engine\tests -q
# 831 passed in 56.90s

py -3.11 -m historical_backtest strategies list
# зарегистрирована ровно одна production-стратегия: sma_cross

py -3.11 -m historical_backtest strategies show sma_cross
# статус AVAILABLE_TECHNICAL_DEMO; демонстрационная, не прибыльная,
# не оптимизированная и не рекомендованная стратегия

py -3.11 -m historical_backtest strategies show no_such_strategy
# CONFIG ERROR; неизвестный ID отклонён, fallback отсутствует
```

Итого: 989 тестов пройдены на Windows в двух основных наборах. Все три CLI-проверки дали ожидаемое поведение.

Во время pytest выводилось предупреждение pytest-asyncio о незаданном `asyncio_default_fixture_loop_scope`. Оно носит предупредительный характер; оба набора завершились с нулём ошибок.

## Ограничения приёмки

- Проверены именно `historical_backtest/tests` и `historical_engine/tests`; это не полный запуск всех тестов репозитория.
- Реальные MOEX CSV отсутствуют. Реальный рыночный прогон не выполнялся.
- `sma_cross` остаётся `AVAILABLE_TECHNICAL_DEMO` и не является подтверждённой прибыльной стратегией.
- Windows acceptance выполнен на кодовом HEAD `4afdf93`. Последующие изменения этого документа и PR-описания — только документация; код не менялся.

## Решение

Correction 01 и основная Windows acceptance пройдены. PR готов к обычному review. Это НЕ разрешение на слияние или реальную торговлю: перед merge остаётся обычное рассмотрение PR, а перед реальным исследовательским прогоном необходимы корректные реальные CSV и заполненная конфигурация. FORCE_TRADE не используется, live orders не добавляются, реальная торговля запрещена.
