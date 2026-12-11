# SAMSUNG V4 CORE — HISTORICAL ENGINE
# HE2_A_CORRECTION_REPORT.md — TASK HE-2-A: TARGETED CORRECTION
# (FAIL-CLOSED RUNTIME DELIVERY + CANONICAL FIGI TIE-BREAKER)

Дата: 2026-12-11. Режим: STRICTLY ADDITIVE / TARGETED CORRECTION.
Базовый HEAD: `c1628be3f7bd3445146afaa388623aa54a355ed3` (main; принятая
поставка HE-2). Commit/push/PR/merge/смена ветки не выполнялись.

Ограничения сохранены: READ ONLY DATA / RESEARCH ONLY / VIRTUAL
EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION / стратегия, пороги, фильтры — без
изменений; сетевых источников не добавлено.

---

## 1. Проверка базового коммита

* Фактический HEAD после checkout: `c1628be3f7bd3445146afaa388623aa54a355ed3`
  — совпадает с указанным baseline; рабочее дерево чистое.
* Состав принятой HE-2 на baseline проверен: ровно 6 файлов
  (`event_driver.py` + 5 файлов тестов/отчёта), содержимое совпадает с
  поставкой HE-2. Адаптация задачи не потребовалась.

## 2. Изученные контракты перед правкой (точные пути)

* `historical_engine/event_driver.py` (baseline) — реализация HE-2.
* `runtime_orchestration/dispatcher.py:65-86` — `DispatchOutcome`
  (публичный frozen-dataclass: `runtime_instance_id`, `accepted`,
  `kind`, `state_version_after`, `stream_epoch_after`, `reason_code`,
  `error`) и закрытый словарь `REASON_CODES` с `REASON_CODE_OK="OK"`,
  `REASON_CODE_H3_REJECTED`, `NO_INSTANCE_FOR_KEY`, `NO_ACTIVE_TARGET`,
  `AMBIGUOUS_TARGET`.
* `runtime_orchestration/event_loop.py:90-98` — `EventLoopResult`
  (`outcomes`, `processed_count`, `failed_count`, `has_failures`).
* `virtual_execution/models.py:613-629` — `ExecutionEngineResult`
  (`mode`, `delivered`, `walked`, …, `halted`, `halt_reason`).
* `runtime_orchestration/instrument_directory.py:42-118` —
  `bind`/`require_instrument_id` (штатная привязка (figi, ticker) →
  instrument_id; публичный API, изменений не требует).
* `runtime_orchestration/errors.py` — `DISPATCH_REASON_*` константы.

## 3. CORRECTION A — FAIL-CLOSED RUNTIME DELIVERY (§4)

**Дефект:** успешный возврат из `runtime_sink` засчитывался как успех;
при `NO_INSTANCE_FOR_KEY` прогон завершался со статусом `DELIVERED` —
отсутствие исключения считалось эквивалентом успешной обработки.

**Исправление (файл `historical_engine/event_driver.py`):**
* Новый типизированный отказ `EventDriverRuntimeRejectionError`
  (потомок `EventDriverError`; атрибуты `reason_codes`, `event_id`,
  `index`) — существующие HE-2 классы не изменялись, добавлен адресный.
* Новая проверка `_runtime_result_rejections(sink_result, event)` —
  ТОЛЬКО по существующим публичным контрактам runtime:
  - `None` → семантика приёма HE-2 (простые sink-адаптеры, в т.ч.
    тестовые recording sink, не ломаются);
  - `EventLoopResult` → отказ при `has_failures` / `failed_count > 0`
    / пустых исходах (синглтон обязан давать ровно один исход —
    `EXPECTED_SINGLE_OUTCOME_GOT_N`) или `reason_code != "OK"`;
  - `ExecutionEngineResult` → отказ при `halted`
    (`EXECUTION_HALTED:<halt_reason>`) или отсутствии `event_id`
    события в `delivered` (`EVENT_NOT_IN_DELIVERED`);
  - иной объект → семантика приёма HE-2 (результат не
    интерпретируется).
* Цикл `run()`: событие фиксируется в отчёте как доставленное
  ТОЛЬКО после подтверждения обработки без отказа. При отказе:
  остановка потока; следующие события НЕ передаются; повторов нет;
  статус `STOPPED_RUNTIME_REJECTION` (НЕ `DELIVERED`); в отчёте —
  `rejected_event_id`, `rejected_reason_codes`, `stop_error` с
  reason_code'ами runtime; `delivered_count` — только события,
  обработанные runtime без отказа.
* `DeliveryReport` дополнен двумя полями (`rejected_event_id`,
  `rejected_reason_codes`); статусная строка дополнена
  `STOPPED_RUNTIME_REJECTION`.

**Тесты (§4.3):** `historical_engine/tests/test_he2_a_fail_closed_delivery.py`
(13 тестов, сценарии A–D) + переписанный интеграционный тест
`test_event_driver_safety.py::test_delivery_through_real_sequential_event_loop_and_dispatcher`:
* A (реальные `SequentialEventLoop` + `EventDispatcher` +
  `ExecutionRunRegistry`, получатель не зарегистрирован): первый event
  передан ровно один раз; runtime вернул `NO_INSTANCE_FOR_KEY`;
  прогон остановлен (`EventDriverRuntimeRejectionError`); статус
  `STOPPED_RUNTIME_REJECTION` (не DELIVERED); второе событие не
  передано (`len(sink.batches)==1`); повторной доставки нет; отчёт:
  `delivered_count==0`, `rejected_event_id` и reason_code зафиксированы.
* B (реальный runtime возвращает успех): реальный `EventLoopResult` с
  реальным `DispatchOutcome(reason_code=REASON_CODE_OK)` и реальный
  `ExecutionEngineResult(halted=False, delivered=(event_id,))` →
  `DELIVERED`, счётчики фактические; реальный `ExecutionEngineResult`
  с `halted=True` и без event_id в `delivered` → останов; реальный
  `EventLoopResult` с `H3_REJECTED` / `NO_ACTIVE_TARGET` (частичный
  успех 1 из 2) / пустыми исходами → останов c честным
  `delivered_count==1` / `==0`.
* C (sink возвращает `None`): `DELIVERED`, совместимость с простым
  sink сохранена; неизвестный объект-результат — семантика HE-2.
* D (sink выбрасывает исключение): прежнее fail-closed поведение
  (`STOPPED_DELIVERY_ERROR`, ровно одна попытка) сохранено.
Замена реальных runtime-контрактов самодельными объектами не
производилась: негативный путь — полная реальная цепочка
loop+dispatcher+registry; позитивный путь — реальные публичные классы
`DispatchOutcome`/`EventLoopResult`/`ExecutionEngineResult` (сборка
полного H.2-стека экземпляра вне скоупа коррекции; отмечено в §7).

## 4. CORRECTION B — CANONICAL FIGI TIE-BREAKER (§5)

**Дефект:** tie-breaker был `instrument_id` (несогласованное
отклонение от канонического правила `(event_time, FIGI)`).

**Исправление (`historical_engine/event_driver.py`):**
* Ключ сортировки в `_build_plan`: `(parse_event_time(event_time),
  item[1].figi)` — FIGI из ПРОВЕРЕННОЙ штатной привязки
  `HistoricalDataset ↔ InstrumentDirectory`: поток включается в план
  только после успешного `require_instrument_id(figi, ticker)`, поэтому
  figi записи — идентичность привязки. FIGI не выводится из имени
  файла; контракт `HistoricalDataset` и `InstrumentDirectory` не
  менялся; новый API не потребовался (препятствий нет).
* tie-breaker НЕ использует ticker, UID, instrument_id, порядок
  исходного списка файлов, порядок обхода словаря, порядок поступления
  инструментов, случайность и системное время.
* Документация синхронизирована: шапка модуля (раздел «ПОРЯДОК
  СОБЫТИЙ» + «КОРРЕКЦИЯ HE-2-A» — с объяснением, почему прежнее
  основание «runtime сам переупорядочит по instrument_id» не
  действует: синглтон-доставка не даёт runtime общего набора
  равновременных событий), docstring `_build_plan`, строка
  `DeliveryReport.ordering_rule` («(parse_event_time(event_time),
  figi); … НЕ использует ticker/UID/instrument_id/порядок
  файлов/словаря/поступления …»).
* instrument_id остаётся в составе `RuntimeEvent` (контракт H.3) и в
  отчёте доставки, но в сортировке не участвует.

**Тесты (§5.3):** `historical_engine/tests/test_he2_a_figi_tiebreaker.py`
(5 тестов): instrument_id специально противоречат FIGI
(`FIGI_EARLY="AA0000000009"→inst_zzz`, `FIGI_LATE="ZZ0000000009"→
inst_aaa`); равные event_time сортируются по FIGI (AA перед ZZ,
вопреки aaa<zzz); порядок не зависит от порядка `InstrumentFileSpec`
и от имён файлов («z.csv»↔FIGI_AA, «a.csv»↔FIGI_ZZ); три повторных
прогона дают одинаковый порядок event_id; разные времена остаются
хронологическими. Обновлён
`test_event_ordering.py::test_equal_time_tiebreak_by_canonical_figi`
(+ проверка `ordering_rule` и FIGI-порядка в записях отчёта).

## 5. Полный список изменённых/новых файлов (+ SHA-256)

| Файл | Тип | SHA-256 (первые 16) |
|---|---|---|
| `historical_engine/event_driver.py` | изменён | см. манифест поставки |
| `historical_engine/tests/test_event_ordering.py` | изменён | см. манифест |
| `historical_engine/tests/test_event_driver_safety.py` | изменён | см. манифест |
| `historical_engine/tests/test_he2_a_fail_closed_delivery.py` | новый | см. манифест |
| `historical_engine/tests/test_he2_a_figi_tiebreaker.py` | новый | см. манифест |
| `historical_engine/tests/HE2_A_CORRECTION_REPORT.md` | новый | см. манифест |

Точные SHA-256 приведены в SHA256_MANIFEST.txt поставки и в отчёте
доставки владельцу. Других изменений нет: `git diff --stat c1628be3`
содержит ровно 3 изменённых файла + 3 новых (включая отчёт), все — в
`historical_engine/**`.

## 6. Тесты: ОС, Python, команда, счётчики

* Среда выполнения: **Linux** (5.10.134-013.15.kangaroo.al8.x86_64),
  **Python 3.12.16**. Среда НЕ Windows: каноничная команда ТЗ
  `py -3.11 -m pytest historical_engine/tests -q` на Windows не
  выполнялась и не выдаётся за Windows-проверку; эквивалент выполнен:
  `python3 -m pytest historical_engine/tests -q`.
* Результат: **266 passed / 0 failed / 0 skipped** (0.83s) — все тесты
  HE-1, HE-2 и новые HE-2-A; никаких регрессий; пропущенных нет.
  Полный вывод (pytest -v, 266 строк PASSED) — pytest_full_output.txt
  в поставке.
* Регрессия импорта runtime-компонентов без их изменения:
  `strategy_runtime`, `runtime_orchestration`
  (bar_source/event_loop/dispatcher/instrument_directory/run_registry),
  `virtual_execution.composition`/`models`,
  `historical_engine.event_driver` — успешна;
  `ExecutionConfig.execution_enabled` default False подтверждён.

## 7. Ограничения и честные заявления

* `RuntimeInstance` требует полной H.2-цепочки (DefinitionDocument/
  ValidatedProfile/Passport/ExecutiveBlockRegistry), поэтому
  позитивный путь через реальный dispatch к зарегистрированному
  экземпляру в тестах HE-2-A не собирается: успех проверен реальными
  публичными классами результатов runtime, негативный — полной реальной
  цепочкой loop+dispatcher+registry. Сборка полного стека — будущий
  этап (виртуальная конфигурация).
* HE-2-A НЕ заявляет: стратегия протестирована, бэктест завершён,
  есть результаты/метрики, есть persistence/resume (их нет — ТЗ §6),
  есть гарантия атомарной обработки равновременных событий (её нет).
* `HE2_IMPLEMENTATION_REPORT.md` (стадия HE-2) намеренно не изменялся:
  исторический документ принятой HE-2; актуальные правила — в шапке
  `event_driver.py`, `DeliveryReport.ordering_rule` и настоящем
  отчёте.

## 8. Самопроверка (§8 ТЗ)

1. Diff относительно baseline — ровно разрешённые пути (см. §5).
2. HE-1 (`data_source.py`, `clock.py`, manifest/schema, `__init__.py`,
   conftest, тесты HE-1) — НЕ изменены.
3. H2 validators, H3 RuntimeEvent, runtime_orchestration,
   virtual_execution, H7.3/H7.4/H7.5, durable_persistence, H7.6 R2–R7,
   R8, нормативные документы, стратегии/пороги/фильтры — НЕ изменены.
4. Live/broker/network функции — отсутствуют (AST-тесты
   `test_event_driver_safety.py` проходят: нет запрещённых импортов и
   вызовов; новых сетевых источников не добавлено).
5. Автоматической активации execution нет: `ExecutionConfig` не
   конструируется, `execution_enabled` не включается.
6. Случайного времени и недетерминированного порядка нет: сортировка —
   чистая функция (event_time-мгновение, FIGI); повторные прогоны
   дают идентичные последовательности и отчёты (тесты детерминизма).
7. Статус DELIVERED не выставляется при отрицательном результате
   runtime — доказано тестами сценария A/B-отказов.
8. Tie-breaker использует FIGI — доказано противоречащим
   instrument_id-тестом.
