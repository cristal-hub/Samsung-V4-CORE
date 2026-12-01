# SAMSUNG V4 — STAGE H.5
# README — RUNTIME ASSEMBLY & EVENT ORCHESTRATION (реализация)

**Дата:** 2026-12-01.
**Статус:** реализация принятой спецификации H.5, редакция 4 с
MICRO-CORRECTION T-2.1 (`H5_RUNTIME_ASSEMBLY_TZ_CORRECTED_FINAL.md`,
commit документов `48c1320`), кодовая база `7f69fba…` (Stage A
`candidate/`, H.2 `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/`, H.3
`Samsung_V4_STAGE_H3/`).
**Тип поставки:** исполняемый код (единственный новый пакет
`runtime_orchestration/`) + тесты (84 сценария ТЗ §11, 85 тестовых
функций) + отчёты. **GitHub не изменялся** (нет коммитов/веток/загрузок).

---

## 1. Назначение и границы

H.5 — связующий инфраструктурный слой, соединяющий принятые H.2
(Definition/Profile/Passport/BlockRegistry/ActiveSelection) и H.3
(RuntimeManager/RuntimeInstance/RuntimeEvent) в исполняемую цепочку:

```
выбор (figi, ticker) → идентификация инструмента → сборка экземпляра
→ явная инициализация → ЯВНАЯ активация → детерминированная
последовательная доставка событий → изолированное исполнение
→ (RESET_REQUESTED) → RESET → ЯВНАЯ повторная инициализация
→ ЯВНАЯ повторная активация → продолжение → trace/snapshot
```

**Сделано (входит):** InstrumentDirectory; RunSpec +
ExecutionRunRegistry; RuntimeAssembler; RuntimeLifecycleController
(activate/reinitialize); EventDispatcher (гейт ACTIVE, точка raise
`AmbiguousDispatchError`); SequentialEventLoop (алгоритм слияния
потоков T-1, перехват ошибок доставки T-2/T-2.1); InMemoryBarSource;
тестовая матрица 84 сценариев; отчёты.

**Сознательно НЕ сделано (вне скоупа, ТЗ §2.2):** Decision Engine
(entry/exit-логика definition); Portfolio/Risk/Position/Order Engine;
брокерское исполнение, сеть, реальные/рыночные данные; исторический
загрузчик и Backtest Engine; торговые стратегии/индикаторы/фильтры;
оптимизация параметров; FORCE_TRADE; потоки/async/случайность в
исполнении; скрытая буферизация событий между батчами; автоматические
lifecycle-переходы; персистентность InstrumentDirectory (каталог
задаётся конфигурацией владельца в памяти); повторная поставка
отклонённых событий (решение владельца, не цикла).

**Запреты enforced тестами (группа J):** только stdlib; AST-скан
запрещённых импортов/вызовов; ноль вызовов `.reset(`/`.resume(`/`
.pause(`/`.complete(`/`.fail(` в нетестовом коде; `.start(` — только
`lifecycle_controller.py`; `.initialize(` — только `assembler.py` (шаг
9 сборки на СВОЁМ свежесозданном экземпляре) и
`lifecycle_controller.py` (reinitialize); единственная точка
`datetime.now` — метаданные RunRegistry.

## 2. Архитектура компонентов

```
InstrumentDirectory ──► RuntimeAssembler ──► RuntimeManager.create_instance (H.3)
        ▲                    │  шаги 1-9 §6.4         │
(figi,ticker)↔instrument_id  │                        ▼
                             │            RuntimeInstance (CREATED→INITIALIZED)
ExecutionRunRegistry ◄───────┘                        │
(RunSpec write-once,                                  ▼
 attach C-7)              RuntimeLifecycleController.activate()
                                        │ (единственный start())
                                        ▼
InMemoryBarSource ─► batch ─► SequentialEventLoop ─► EventDispatcher ─►
 (по одному на           слияние T-1 §8.2      гейт ACTIVE,          RuntimeInstance
 инструмент)             (S/G/M)               raise ADE              .process_event (H.3)
                                              │
                                              ▼
                              перехват T-2/T-2.1 → DispatchOutcome (словарь §8.6.4)
```

Компонент → файл:

| Компонент | Файл |
|---|---|
| Иерархия ошибок (§6.1) | `runtime_orchestration/errors.py` |
| InstrumentDirectory (§6.2, C-1) | `runtime_orchestration/instrument_directory.py` |
| RunSpec + ExecutionRunRegistry (§6.3, C-7) | `runtime_orchestration/run_registry.py` |
| RuntimeAssembler (§6.4, C-1/C-3) | `runtime_orchestration/assembler.py` |
| RuntimeLifecycleController (§7, C-3/R-5) | `runtime_orchestration/lifecycle_controller.py` |
| EventDispatcher + DispatchOutcome (§8.4, T-2/R-4/R-6) | `runtime_orchestration/dispatcher.py` |
| SequentialEventLoop + слияние T-1 (§8.2/§8.3, T-1/T-2/T-2.1) | `runtime_orchestration/event_loop.py` |
| InMemoryBarSource (§8.5) | `runtime_orchestration/bar_source.py` |
| Публичный API + bootstrapping путей баз | `runtime_orchestration/__init__.py` |
| Тесты (84 сценария) | `runtime_orchestration/tests/test_a…test_k` |
| Fixture-данные H.5 | `runtime_orchestration/tests/h5_test_fixtures.py` |
| Тестовое окружение (SHA-гейт, fixture-only) | `runtime_orchestration/tests/conftest.py` |

## 3. Таблица «контракт → источник» (все проверки — ПРИНЯТЫЕ контракты)

| Контракт | Источник (принятый код) |
|---|---|
| `current_for_instrument(figi, ticker)`, приоритет «INSTRUMENT→GLOBAL» | H.2 `active_selection/manager.py:135-137`; `log.py:58-81` |
| `SelectionRecord` (frozen, scope GLOBAL/INSTRUMENT) | H.2 `active_selection/model.py:84-98` |
| `DefinitionStore.require(strategy_id, strategy_version)` | H.2 `strategy_definitions/store.py:61` |
| `ProfileStore.require(strategy_id, profile_id, profile_version)` | H.2 `parameter_profiles/store.py:62` |
| `validate_profile(profile, definition, registry) → ValidatedProfile` | H.2 `parameter_profiles/validate.py:53` |
| `build_passport(document, registry)` / `verify_passport(...)` | H.2 `strategy_passports/builder.py:108`; `verify.py:22` |
| `BlockRegistry(allow_fixtures=…)`, `catalog_sha256()` | H.2 `block_registry/registry.py:39,173` |
| `deep_freeze` / `jsonable_copy` / `FrozenList` | H.2 `validators/immutability.py` |
| `canonical_json` / `canonical_sha256` | H.2 `validators/canonical.py:75` |
| `require_str` (figi/ticker ≤ 64) | H.2 `validators/require.py` |
| `write_document_once` / `stamp_document` / `verify_document_stamp` | H.2 `validators/persistence.py` |
| `ID_PATTERN`, `require_iso_utc`, `SEMVER_PATTERN` | H.2 `validators/ids.py:25` |
| `validate_instrument_id` / `validate_execution_run_id` | H.3 `strategy_runtime/identity.py:59-72` |
| `RuntimeManager.create_instance(...)` — 5-шаговый fail-closed порядок | H.3 `strategy_runtime/manager.py:80-217` |
| `RuntimeManager.find(...)`, `reset_instance(...)` | H.3 `manager.py:233-247, 263-265` |
| `LifecycleStatus` (7 статусов), `LIFECYCLE_TRANSITIONS` (15 пар), `transition()` | H.3 `lifecycle.py:89-148` |
| `instance.initialize()` (CREATED\|RESET→INITIALIZED; epoch сохранён) | H.3 `instance.py:285-324` |
| `instance.start()` (INITIALIZED→ACTIVE, атомарно) | H.3 `instance.py:326-328` |
| `instance.process_event()` — 10 проверок в строгом порядке | H.3 `instance.py:395-541` |
| RESET_REQUESTED: сброс ВНУТРИ process_event, epoch+1, курсор с 1 | H.3 `instance.py:543-599 (582)` |
| `EventProcessingResult` (kind/event_id/…/stream_epoch) | H.3 `instance.py:112-124` |
| `RuntimeEvent`, `from_mapping`, `make_event` (9 полей, strict payload) | H.3 `events.py:182-205, 224, 358` |
| `parse_event_time` (timezone-aware UTC) | H.3 `events.py:103-113` |
| `validate_bar_payload` (OHLC-геометрия) | H.3 `events.py:137-174` |
| snapshot/restore (RESTORE_TARGET_STATUS; статусы источника) | H.3 `instance.py:674-754`; `lifecycle.py:151-181` |
| `execution_trace()` append-only; journal не очищается | H.3 `instance.py:756-788` |
| Fixture-блоки: `RUNTIME_TEST_EXECUTORS`, каталог v1 | H.3 `runtime_test_blocks/technical.py`; `data/runtime_test_fixture_catalog_v1.json` |
| Иерархия ошибок H.3 (`StrategyRuntimeError` + 14 подклассов) | H.3 `strategy_runtime/errors.py:28-144` |

Ни один контракт H.2/H.3 не продублирован и не переопределён
(проверяется AST-сценарием 70 по образцу H.3
`test_no_duplicate_contract_classes_in_h3_sources`).

## 4. Идентификация инструмента (CORRECTION C-1, ТЗ §5)

* Ссылка инструмента = `(figi, ticker)` — оба `require_str` (непустая
  строка ≤ 64, правила scope H.2). Идентичность Runtime =
  `instrument_id` — строго `ID_PATTERN` (`^[a-z][a-z0-9_]{2,63}$`),
  валидация ТОЛЬКО принятой `validate_instrument_id` H.3.
* `InstrumentDirectory` хранит явные двусторонние привязки 1:1:
  конфликт любой стороны → `InstrumentIdentityError` (состояние не
  меняется); идентичная повторная привязка — идемпотентный no-op;
  `bindings()` — deep-frozen снимок.
* `instrument_id` НЕ выводится из figi/ticker (никаких `lower()`,
  конкатенаций) и НЕ подставляется молча. Строки FIGI/ticker
  («BBG000BL9H11»/«SBER») паттерну не удовлетворяют и отклоняются.
* `figi/ticker` живут только на входе сборки и в выборе H.2; в события
  они не попадают (строгая payload-схема H.3 запрещает неизвестные
  поля).

## 5. Lifecycle и RESET-оркестрация (§7, §8.6; CORRECTION C-3/R-5)

* Сборщик возвращает экземпляр в `INITIALIZED`; `start()` выполняется
  ТОЛЬКО в `RuntimeLifecycleController.activate()` (атомарный переход
  H.3); сборка никогда не активирует (сценарии 33, 73).
* Полный RESET-цикл (все переходы — принятые пары таблицы H.3):
  `ACTIVE → RESET` — выполняется САМИМ H.3 внутри `process_event` при
  обработке `RESET_REQUESTED` (trace-запись `trigger="event"`); далее
  `RESET → INITIALIZED` — только явный
  `RuntimeLifecycleController.reinitialize()` (состояние создаётся
  заново, `state_version` +1, epoch СОХРАНЁН, курсор ждёт
  `sequence_number == 1`); далее `INITIALIZED → ACTIVE` — только явный
  отдельный `activate()`. Комбинированных операций нет.
* До повторной активации экземпляр не адресуем: каждое событие даёт
  явный отказ доставки `NO_ACTIVE_TARGET` с фактическими статусами в
  сообщении (R-4). Никакой межбатчевой буферизации (Политика R-1:
  «контролируемый отказ без удержания», F-1…F-5); повторная поставка
  недоставленных событий — явное решение владельца (event_id,
  sequence_number, stream_epoch не изменяются; легальность — контракт
  повторной поставки H.3).
* События старого потока после сброса: до активации — отказ доставки;
  после повторной активации — `OutOfOrderEvent` (проверка №6 H.3).

## 6. Алгоритм слияния потоков T-1 (§8.2, Вариант B)

1. **Снимок** батча — граница алгоритма; между вызовами `run()` ничего
   не хранится (P-8, R-1). Пустой батч → `OrchestrationStateError`.
2. **Группировка** по `S(e) = (instrument_id, execution_run_id,
   stream_epoch)` — по очереди на поток.
3. **Внутрипотоковый порядок** `G(e) = (sequence_number, event_id)` —
   ВСЕГДА; `event_time` внутрипотоковый порядок не меняет НИКОГДА
   (G-1: инверсия времени не переставляет события; вердикт — проверка
   №9 H.3 → исход `H3_REJECTED`, сценарий 75).
4. **Слияние**: на каждом шаге выбирается голова `h` с минимальным
   `M(h) = (parse_event_time(h.event_time), instrument_id,
   execution_run_id, stream_epoch, sequence_number, event_id)`
   (`parse_event_time` — ПРИНЯТАЯ функция H.3); при полном совпадении
   M — fallback `canonical_json(event.as_dict())` лексикографически
   (тотальный порядок, вырожденные повторы event_id); потребляется
   РОВНО одна голова, без look-ahead и удержания (G-3).
5. **Доставка** по одному диспетчеру; исходы — в порядке обработки.

Гарантии G-1…G-7 закреплены тестами 75-79 (см. IMPLEMENTATION_REPORT
§4). **Tie-break:** порядок при равных метках определяет цепочка
`(instrument_id, execution_run_id, stream_epoch, sequence_number,
event_id)` — устройство детерминизма, не рыночного приоритета; внутри
потока порядок задаёт `sequence_number` (принятый порядок H.3);
RESET_REQUESTED участвует в слиянии без исключений (события новой
эпохи при равных предшествующих компонентах строго ПОСЛЕ сброса:
`stream_epoch+1`, R-2/G-5). Для согласованных по времени входов
порядок совпадает с прежней сортировкой K(e) (G-6, сценарий 76).

**Таблица нарушений входных инвариантов** (арбитр — H.3 или гейт
доставки; ни один случай не обрабатывается молча, G-4/G-7):
инверсия event_time → доставка в sequence-порядке, вердикт №9 H.3;
повтор sequence → порядок `(sequence_number, event_id)`, второй —
вердикт №8 H.3; повтор event_id → fallback канонизирует порядок,
вердикт №7 H.3 (DuplicateEvent); «дыра» sequence → заранее не
отвергается (курсор H.3 — единственный арбитр; кросс-батчевое
продолжение легально, сценарий 78b); чужая эпоха → №6 H.3 или гейт;
не-ACTIVE адресат → `NO_ACTIVE_TARGET`; чужой ключ →
`NO_INSTANCE_FOR_KEY`. Валидация входа «validation-first» отклонена
(D-1…D-5 ТЗ).

## 7. Ambiguous dispatch T-2/T-2.1 (§8.3 шаг 3, §8.4, §8.6.4)

* Диспетчер адресует события по `(instrument_id, execution_run_id)`
  с гейтом ACTIVE. При >1 ACTIVE-адресатах — точка RAISE
  `AmbiguousDispatchError` (подкласс `DispatchError`, `reason ==
  "AMBIGUOUS_TARGET"`; сообщение содержит event_id и ОТСОРТИРОВАННЫЙ
  кортеж кандидатов). Ни один кандидат не получает событие; выбор
  адресата запрещён (§8.6.5).
* **T-2.1 (обязательный порядок перехвата):** в `event_loop.py`
  специальная ветка `except AmbiguousDispatchError` стоит РАНЬШЕ
  общей ветки `except DispatchError` — иначе общий обработчик
  перехватил бы подкласс первым (семантика except — первая подходящая
  ветка сверху вниз), и `AMBIGUOUS_TARGET` был бы ошибочно
  классифицирован как `NO_INSTANCE_FOR_KEY`/`NO_ACTIVE_TARGET`.
  Закреплено сценариями 80-84, включая AST-проверку порядка
  except-веток (84f) и `issubclass` (84e).
* Семантика: `AmbiguousDispatchError` → РОВНО один
  `DispatchOutcome(accepted=False, runtime_instance_id=None, kind=None,
  state_version_after=None, stream_epoch_after=None,
  reason_code="AMBIGUOUS_TARGET", error=класс+сообщение с event_id и
  кортежем кандидатов)`; общий `DispatchError` → исход с
  `reason_code = exc.reason`; отказ одного события не прерывает батч
  (сценарии 81-82); повторных доставок/вторых исходов не существует.
* Словарь reason_code ЗАКРЫТ: `OK`, `H3_REJECTED`, `NO_ACTIVE_TARGET`,
  `NO_INSTANCE_FOR_KEY`, `AMBIGUOUS_TARGET` (§8.6.4; проверяется
  сценарием 84c).

## 8. Fixture policy (§9, CORRECTION C-4)

* Тестовая среда — ТОЛЬКО принятый fixture-каталог H.3
  `runtime_test_blocks/data/runtime_test_fixture_catalog_v1.json`,
  загружаемый в `BlockRegistry(allow_fixtures=True)` (conftest H.5
  НЕ вызывает загрузку рабочего каталога — сценарий 74).
* Исполнители — ровно `RUNTIME_TEST_EXECUTORS` H.3
  (CONST_OUTPUT_EXECUTOR, LINEAR_COUNTER_EXECUTOR,
  LAST_PRICE_DELTA_EXECUTOR) — технические тестовые исполнители, НЕ
  торговые стратегии.
* `historical_engine_compatibility` fixture-записей не изменяется
  (`supported: false`, `engines: []`); fixture-блоки не объявляются
  прибыльными стратегиями; собственные исполняемые блоки ради тестов
  не создаются; 31-блочный рабочий каталог в тестовую среду H.5 не
  загружается (сценарий 26 доказывает неисполнимость SPECIFIED-блока
  без привлечения рабочего каталога).
* Все тестовые файлы маркированы docstring
  «ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
  NOT_A_PROFITABLE_STRATEGY» и pytest-маркером `infrastructure`.

## 9. Раскладка и запуск

Пакет кладётся в КОРЕНЬ репозитория рядом с `candidate/`,
`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/` и `Samsung_V4_STAGE_H3/`
(поиск баз — по предкам, трёхраскладочный прецедент conftest H.3;
SHA-гейт `41da2575…0871090` в conftest). Точные команды —
`TEST_RUN_INSTRUCTIONS.md`. Прогон: Python 3.11.6 и 3.12.16; H.5 — 85
зелёных (84 сценария + 14b); регрессия H.2 = 159 passed + 1 skipped,
H.3 = 150 passed — воспроизведена без изменений на обеих версиях.

## 10. Совместимость нумерации (§14 ТЗ)

H.5 здесь — RUNTIME ASSEMBLY & EVENT ORCHESTRATION. Упоминания «H.5 =
Decision Engine» в старых документах H.2 (`validate.py:137`,
`STRATEGY_DEFINITION_SCHEMA.md:96`) — устаревшая нумерация предыдущей
дорожной карты; Decision Engine — будущий этап H.6; в эту поставку не
входит.
