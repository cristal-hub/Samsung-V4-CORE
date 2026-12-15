# HE-P18 F2 — ASSERTION AUDIT

**Задание:** HE-P18 F2 §11 (запрещены always-true assertions, мёртвые ветви, if False, or True, широкие pytest.raises(Exception) без строгой последующей проверки, проверки только по тексту сообщения, фиктивный production runner, ожидание, сформированное тем же кодом, который проверяется).

Объект аудита: `historical_engine/context_integration.py` + `historical_engine/tests/test_hep18_f2_context_integration.py`.

## 1. Автоматический поиск запрещённых паттернов

Паттерны: `if False`, `or True`, `assert True`, `pytest.raises(Exception)`, `except Exception: pass`, `pytest.mark.skip`, `pytest.mark.xfail`, TODO/FIXME/XXX.

Результат (grep по обоим файлам): **единственное совпадение — текст ПРАВИЛА в docstring тестового модуля (строки 9-10), не код**. Запрещённых паттернов в коде нет.

## 2. Статистика утверждений

* 163 assert в 26 тестах (в среднем ~6.3 на тест; ни один тест не ограничивается «код не упал»);
* 30 pytest.raises: 21 HistoricalContextIntegrationError (строгий reason_code + вербатим через _expect_integration_error), 3 HistoricalContextInvalidError (+ проверка фрагмента сообщения), 3 HistoricalContextLookaheadError (+ проверка текста), 2 HistoricalContextInsufficientError, 1 DataSourceRecordError (+ reason_code). **Ноль** `pytest.raises(Exception)` в коде;
* каждый typed-отказ проверяется парой (reason_code == ожидаемый) AND (вербатим-фрагмент детали) — проверка «только по тексту» исключена: reason_code из закрытого словаря всегда первичен.

## 3. Циклические ожидания (anticipation) — проверка

Ожидания тестов НЕ формируются тестируемым кодом:

* F2-S01-S03: ожидания из нормативного текста контракта TC-2 (строгое `<`, порядок, дубликаты) — значения баров/констант захардкожены в тесте;
* F2-S06: ожидаемое окно строится из DeliveryReport.events (НЕЗАВИСИМЫЙ источник — production отчёт HE-2) и сравнивается с контекстом по бит-равенству полей;
* F2-S05: ожидаемые счётчики (12/12/RECONCILED) — из фикстуры данных (6 баров × 2 инструмента), не из результата provisioning;
* F2-S09: ожидаемый порядок чередования A/B — из правила HE-2 (event_time, FIGI), цены уровней из фикстур CSV (100/200), не из контекстов;
* F2-S24/S25: сравнение двух независимых прогонов МЕЖДУ собой (воспроизводимость), без подгонки ожиданий;
* tamper-тесты (S14/S22) используют независимый пересчёт (recomputed_*), а не доверяют сохранённому хешу.

## 4. Мёртвые ветви и фиктивные runner'ы

* фиктивный production runner отсутствует: все REAL_INTEGRATION тесты идут через РЕАЛЬНЫЙ VirtualIntegrationBuilder/VirtualHistoryRunner/HistoricalExecutionSink/composition (protected, не изменены);
* MOCK-ONLY объекты используются ТОЛЬКО как инъекции отказов (S04-источник Level A помечен; S17/S18/S19/S20/S21 view/wrapper'ы помечены) и не подменяют production путь;
* мёртвых ветвей `if False` / недостижимых else нет (AST-скан §1).

## 5. Вывод

Дефектов качества утверждений не обнаружено. Полный список тестов и их содержательная нагрузка — HE_P18_F2_TEST_MATRIX.md.
