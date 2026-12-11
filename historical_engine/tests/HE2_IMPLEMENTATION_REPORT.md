# SAMSUNG V4 CORE — HISTORICAL ENGINE
# HE2_IMPLEMENTATION_REPORT.md — TASK HE-2: HISTORICAL EVENT DRIVER

Дата: 2026-12-10. Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL
EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION / STRATEGY LOGIC: UNCHANGED / NO
THRESHOLD IS OPTIMIZED / NO FILTER IS INSTALLED.

Базовый HEAD: `103d510d923cf1f560ee42c6f27acb01a32fdd4f` (main; принятая
поставка HE-1-B). Commit/push/PR/merge не выполнялись.

---

## 1. Проверенные существующие API и точные пути файлов

Реализация построена ТОЛЬКО на существующих публичных контрактах
(никаких новых сигнатур вместо существующих; никакой копии H3 runtime;
никаких альтернативных DecisionEngine/RiskGate/ExecutionEngine; H3
RuntimeEvent/BAR_CLOSED не изменялись):

| Компонент | Точный путь | Использование в HE-2 |
|---|---|---|
| `HistoricalDataset` / `HistoricalBar.to_bar_entry()` / `instrument_figis()` / `bars(figi)` / `manifest.dataset_sha256` | `historical_engine/data_source.py` (HE-1) | вход; форма записи бара `{"event_time", "bar": {OHLCV}}` (data_source.py:328-346) передаётся штатному источнику БЕЗ изменений |
| `SimulationClock.advance_to` / `current_time` / `is_initialized` | `historical_engine/clock.py` (HE-1) | время строго из исторических меток |
| `RuntimeEvent.from_mapping` / `RuntimeEventType.BAR_CLOSED` / `parse_event_time` / `validate_bar_payload` | `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/events.py` (72-100, 103-115, 137-174, 182-…) | контракт события; только BAR_CLOSED |
| `validate_execution_run_id` / `validate_instrument_id` (ID_PATTERN snake_case) | `…/strategy_runtime/identity.py` (51-70) | идентичность прогона/потока |
| `InMemoryBarSource` (load_bars/events/bar_count; строгая валидация баров; strictly increasing event_time внутри потока) | `runtime_orchestration/bar_source.py` (76-279) | штатный источник событий потока; второй источник НЕ создавался |
| `InstrumentDirectory.bind/require_instrument_id` | `runtime_orchestration/instrument_directory.py` (42-118) | штатная привязка (figi, ticker) → instrument_id |
| `SequentialEventLoop` / `deterministic_stream_merge` (ключ M(e)) | `runtime_orchestration/event_loop.py` (100-178, 181-260) | интеграционный sink в тестах; канонический merge-порядок |
| `EventDispatcher` / `DispatchOutcome` / `DISPATCH_REASON_NO_INSTANCE_FOR_KEY` | `runtime_orchestration/dispatcher.py` (65-170), `runtime_orchestration/errors.py` | реальная доставка в тестах |
| `ExecutionCompositionRoot.run(batch, *, mode="interleaved")` | `virtual_execution/composition.py` (269-436) | совместимость по сигнатуре (см. §5/§7) |
| `ExecutionConfig.execution_enabled` (default False) | `virtual_execution/models.py` (~76-95) | исполнение НЕ активируется драйвером |

## 2. Схема прохождения одного исторического бара до runtime

```
HistoricalDataset (HE-1, принят без изменений)
  → для каждого figi (канонический порядок instrument_figis()):
      bars(figi) → HistoricalBar.to_bar_entry()  [{event_time, bar:OHLCV}]
      InstrumentDirectory.require_instrument_id(figi, ticker) → instrument_id
      InMemoryBarSource(instrument_id, execution_run_id, stream_epoch,
                        open_session=False, close_session=False)
        .load_bars([...])          ← штатная строгая валидация H.3
        .events()                  ← RuntimeEvent (BAR_CLOSED)
  → слияние всех потоков ключом (event_time, instrument_id)
  → run(): для каждого события по порядку:
      SimulationClock.advance_to(event.event_time)   [отказ → STOPPED_CLOCK_ERROR]
      runtime_sink((event,))                          [отказ → STOPPED_DELIVERY_ERROR]
      DeliveryRecord → DeliveryReport
```

Sink вызывается ОДНИМ синглтон-кортежем на событие: runtime получает
события строго последовательно; никакой атомарной обработки нескольких
инструментов в один момент не заявляется (её не предоставляет и
runtime: SequentialEventLoop — единица ПОРЯДКА, event_loop.py:181-188).

## 3. Правило детерминированной сортировки

Глобальный порядок потока: **(event_time как мгновение UTC,
instrument_id)** — задокументирован в шапке `event_driver.py` и в
`DeliveryReport.ordering_rule` (событие носит обе идентичности: figi и
instrument_id). Обоснование отклонения от предложенного в ТЗ FIGI-порядка:
существующий runtime сам переупорядочивает батчи каноническим
`deterministic_stream_merge` (event_loop.py:124, ключ M(e):113-121),
начинающимся ровно с `(parse_event_time(event_time), instrument_id, …)`.
Порядок доставки HE-2 задан тем же ключом, поэтому порядок передачи
драйвера и фактический порядок обработки runtime СОВПАДАЮТ точно.
FIGI-лексикографический порядок получается у владельца автоматически,
если привязки сохраняют порядок figi → instrument_id. Никакого порядка
обхода файловой системы/словаря, никакой случайности, никакого
системного времени; повторные запуски дают идентичный порядок.

## 4. Поведение SimulationClock

* Начальное время не задаётся (не существует до первого advance_to —
  HE-1 контракт); никакой привязки к системным часам.
* Clock продвигается ТОЛЬКО к event_time очередного события строго
  перед его передачей в sink: при доставке k-го события
  `clock.current_time == event_time[k]` (тест
  `test_clock_tracks_each_event_at_handover`).
* Равные времена последовательных событий легальны; назад — fail-closed.
* Никаких datetime.now()/time.time()/таймеров/потоков (AST-тест).
* После успешного прогона `clock.current_time` == время последнего
  переданного события; в отчёте — `clock_final_time`.

## 5. Интеграция с InMemoryBarSource и ExecutionCompositionRoot

* **InMemoryBarSource** — штатный источник используется как есть
  (контракт HE-1 `to_bar_entry()` совпадает с форматом `load_bars`
  ровно по построению). HE-2 не создаёт второй источник и не дублирует
  логику сборки событий. Сессионные события источника
  (SESSION_STARTED/ENDED) не используются: HE-2 передаёт только
  BAR_CLOSED (ТЗ §7); источник собирается с open_session=False/
  close_session=False.
* **ExecutionCompositionRoot** — приоритетная штатная точка входа
  владельца: контракт sink драйвера (один позиционный аргумент —
  последовательность RuntimeEvent) сигнатурно совместим с
  `run(batch, *, mode="interleaved")` (тест
  `test_composition_root_run_signature_compatible`). Драйвер НЕ собирает
  композицию сам (сборка — владельческая glue, как в прецеденте
  virtual_execution/tests/stack.py) и НЕ активирует исполнение
  (execution_enabled по умолчанию False; драйвер этого поля не касается).
  В тестах HE-2 sink'ом выступает реальная цепочка
  SequentialEventLoop → EventDispatcher; composition run() в тестах не
  собирался и не вызывался.

## 6. Какие компоненты runtime реально вызываются

* H3: `RuntimeEvent.from_mapping`, `RuntimeEventType.BAR_CLOSED`,
  `parse_event_time`, `validate_bar_payload`,
  `validate_execution_run_id`, `validate_instrument_id` (через
  InMemoryBarSource/InstrumentDirectory).
* H5: `InMemoryBarSource.load_bars/events/bar_count`,
  `InstrumentDirectory.bind/require_instrument_id`,
  `SequentialEventLoop.run`, `deterministic_stream_merge`,
  `EventDispatcher.dispatch` (в интеграционном тесте), `EventLoopResult`/
  `DispatchOutcome`.
* HE-1: `HistoricalDataset`, `HistoricalBar.to_bar_entry`,
  `SimulationClock.advance_to/current_time/is_initialized`.

## 7. Какие компоненты пока не задействованы

* `ExecutionCompositionRoot` и вся сборка виртуальной композиции
  (decision_input_adapter, DecisionEngine, stream_reader,
  SignalInterpreter, RiskGate, VirtualExecution, VPM, journals) —
  совместимость подтверждена сигнатурно; фактический прогон через
  композицию — будущий этап (виртуальная конфигурация, явная).
* `virtual_execution.ExecutionEngine`, `ExecutionJournal`,
  lifecycle-контроллер, runbook'и H.5 — не вызывались.
* SESSION_STARTED/SESSION_ENDED — не передаются (ТЗ §7).

## 8. Ограничения, обнаруженные в runtime

1. `instrument_id` обязан быть snake_case
   `^[a-z][a-z0-9_]{2,63}$` (identity.py:59-64) — FIGI формата
   `^[A-Z]{2}[A-Z0-9]{9}[0-9]$` напрямую инструментом быть не может;
   штатная привязка — InstrumentDirectory, привязки задаёт владелец.
2. `InMemoryBarSource.load_bars` требует СТРОГО возрастающее время
   внутри одного потока (bar_source.py:183-187) — совпадает с
   контрактом HE-1 (строго возрастающая хронология файла), поэтому
   равные времена допустимы ТОЛЬКО между разными инструментами.
3. `SequentialEventLoop.run` отклоняет пустой батч
   (OrchestrationStateError) — драйвер соответствует (синглтоны).
4. Отказ адресации диспетчера (нет экземпляра под ключ) НЕ является
   исключением на уровне цикла: loop возвращает
   `DispatchOutcome(reason_code=NO_INSTANCE_FOR_KEY)` — исходы
   обработки остаются отчётностью runtime; драйвер считает доставкой
   только передачу sink'у (разделение транспорт/обработка зафиксировано
   в тесте `test_delivery_through_real_sequential_event_loop_and_dispatcher`).
5. `ExecutionCompositionRoot.run` хранит halt-состояние между вызовами
   (ExecutionStateError после останова) — при использовании как sink
   повторная доставка после отказа владельцем инициируется заново
   (новый driver/clock), без автоповтора.

## 9. Полный список изменённых/новых файлов

Новые (ЕДИНСТВЕННЫЕ изменения; git status содержит ровно эти пути):

| Файл | Назначение |
|---|---|
| `historical_engine/event_driver.py` | HistoricalEventDriver + типизированные ошибки + DeliveryRecord/DeliveryReport |
| `historical_engine/tests/test_event_driver.py` | базовая доставка + fail-closed входа |
| `historical_engine/tests/test_event_ordering.py` | порядок/tiebreak/последовательность |
| `historical_engine/tests/test_event_driver_determinism.py` | детерминизм/неизменность входа |
| `historical_engine/tests/test_event_driver_safety.py` | структурная безопасность + реальная интеграция + композиционная совместимость |

Изменённых существующих файлов: 0. `historical_engine/__init__.py`
намеренно НЕ тронут (защита HE-1-гейта conftest `__stage__ == "HE-1"`;
импорт HE-2 — прямой `historical_engine.event_driver`).

## 10. Результаты тестов: ОС, версия Python, точная команда

* Фактический прогон (песочница подготовки поставки): Linux
  (5.10.134-013.15.kangaroo.al8.x86_64), **Python 3.12.16**,
  команда `python3 -m pytest historical_engine/tests -q` →
  **249 passed** (HE-1 + HE-2; 0.82s). Результат: все 249 тестов
  проходят, включая полный набор HE-1.
* Каноническая команда владельца на Windows (эквивалент по ТЗ §15):
  `py -3.11 -m pytest historical_engine/tests -q` — на Windows
  не выполнялась (среда подготовки Linux); поставка проверена на
  Python 3.12 и не содержит конструкций, зависящих от версии.
* Регрессия импортируемых runtime-компонентов (без их изменения):
  прямой импорт `strategy_runtime`, `runtime_orchestration`
  (bar_source/event_loop/dispatcher/instrument_directory/run_registry),
  `virtual_execution.composition`, `virtual_execution.models`,
  `historical_engine.event_driver` — успешен;
  `ExecutionConfig.execution_enabled` default False подтверждён.

## 11. Подтверждение отсутствия изменений за пределами разрешённых путей

`git status --porcelain` на baseline `103d510d` содержит ровно 5 записей
— перечисленные в §9 новые файлы (все в `historical_engine/**`).
Защищённые области не изменялись: H2 validators, H3 runtime, H4/H5/H6/H7,
virtual_position, audit_ledger, virtual_execution, durable_persistence,
verification/h7_6_*, существующие тесты (в т.ч. HE-1), стратегии и
нормативные документы. Никаких рефакторингов/переименований/форматирования.

## 12. Подтверждение отсутствия live/broker/network execution

* Структурно (AST-тесты `test_event_driver_safety.py`): в
  event_driver.py отсутствуют импорты socket/ssl/urllib/http/requests/
  subprocess/random/uuid/threading/asyncio/time/datetime и вызовы
  open/eval/exec/write*/now/time/monotonic/sleep/urlopen/system/environ.
* Поведенчески: драйвер не касается ExecutionConfig, не включает
  execution_enabled, не создаёт ордеров/сделок/событий исполнения
  (только BAR_CLOSED), не обращается к сети/брокеру/файлам; любые
  исполнительные компоненты — только виртуальные, и они в HE-2 не
  задействованы (§7).
* Никакой автоматической активации исполнения не существует; стратегия
  не изменена; никаких порогов не оптимизировано; никаких фильтров не
  установлено.

## Заявления о границах проверки

HE-2 проверяет ТОЛЬКО доставку исторических событий в runtime
(транспорт, порядок, время, fail-closed, детерминизм). НЕ заявляется,
что торговая стратегия протестирована, что бэктест завершён, что
получены результаты/метрики, и что реальная Windows-приёмка выполнена.
Persistence/resume/checkpoint в HE-2 отсутствуют (ТЗ §10): каждый
запуск — отдельный запуск с новым состоянием driver и clock.
