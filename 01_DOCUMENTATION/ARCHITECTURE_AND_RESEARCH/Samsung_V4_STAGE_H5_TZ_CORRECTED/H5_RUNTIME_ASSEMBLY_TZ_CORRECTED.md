# SAMSUNG V4 — STAGE H.5 (CORRECTED)
# RUNTIME ASSEMBLY & EVENT ORCHESTRATION
## Исправленное техническое задание для исполнителя (редакция 2)

**Дата документа:** 2026-11-30.
**Статус:** корректирующее дополнение к исходному ТЗ H.5 (H4_NEXT_STAGE_TZ.md из поставки
SAMSUNG_V4_STAGE_H4_ARCHITECTURE_AUDIT). Исправленная редакция ЗАМЕНЯЕТ исходную
редакцию целиком; сводка изменений — H5_CORRECTION_REPORT.md, трассировка требований
в реальные контракты кода — H5_H2_H3_CONTRACT_TRACEABILITY.md.
**Тип задачи (этапа H.5):** реализация (ZIP-поставка). **GitHub не трогать: никаких
коммитов/веток/загрузок.**

**База (все якоря проверены аудитом H.4 и повторно сверены при подготовке данной
редакции):**

| Якорь | Значение |
|---|---|
| Репозиторий | `cristal-hub/Samsung-V4-CORE`, ветка `main` |
| Commit CORE | `7f69fbac6c0dc6b762716010beb955f0f450b92e` («Initial commit», 2026-11-30) |
| Исторический коммит интеграции H.2 | `4df57c1b0e5f3d2f126aa4f35f2826d93f0153bb` (ссылка на историю; в CORE пакеты сверяются манифестами) |
| Исторический коммит финальной коррекции H.3 | `e85f40e26d79da3e1c3f62de5de82148956c9f74` (ссылка на историю) |
| SHA-256 `candidate/strategy_api.py` (Stage A) | `94330280e6c64c84aad8c75f1c4bd2099624b8b477e4e7682646ad266b33d3ee` |
| SHA-256 `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/strategy_definitions/model.py` (гейт H.2.1.1) | `41da257508c9867862f36947e54f93f9d095202a768cd3250cb3222020871090` |
| Регрессионный чекпоинт | H.2 = 159 passed + 1 skipped; H.3 = 150 passed |

**Самодостаточность:** исполнитель получает (а) ссылку на репозиторий, (б) принятую
базу H.2/H.3, (в) настоящий документ — и этого достаточно. Восстанавливать контекст
предыдущих чатов не требуется: все используемые контракты приведены в разделе 4
с точными сигнатурами и координатами «файл:строка».

---

## 0. ГЛАВНЫЕ МАНДАТЫ

```text
NO STRATEGY LOGIC CHANGES
NO NEW INDICATORS / FILTERS
NO PARAMETER OPTIMIZATION
NO PORTFOLIO / RISK / POSITION / ORDER / EXECUTION LOGIC
NO NETWORK / BROKER / LIVE ORDERS / REAL MONEY
NO FORCE_TRADE
NO HISTORICAL DATA LOADER / NO BACKTEST ENGINE (см. §2.3)
NO MODIFICATION OF ACCEPTED PACKAGES (candidate/, H.2, H.3, 01_DOCUMENTATION)
FAIL-CLOSED EVERYWHERE
DETERMINISM ONLY (no system time in execution, no randomness in execution)
NO THREADS / NO ASYNC (детерминированная последовательная оркестрация)
TEST FIXTURES ONLY: end-to-end тесты — ТОЛЬКО на fixture-каталоге H.3 (§9)
```

Главный принцип этапа: **H.5 соединяет уже принятые H.2 и H.3, а не создаёт вместо
них новую архитектуру.** Каждый шаг сборки и доставки обязан проходить через
СУЩЕСТВУЮЩИЕ проверенные контракты принятых пакетов.

## 1. ЦЕЛЬ

Создать интеграционный слой `runtime_orchestration/`, который соединяет принятые
компоненты H.2 (Definition/Profile/Passport/BlockRegistry/ActiveSelection) и H.3
(RuntimeManager/RuntimeInstance/RuntimeEvent) в исполняемую цепочку:

```
выбор (figi, ticker) → идентификация инструмента → сборка экземпляра
→ явная инициализация → ЯВНАЯ активация → детерминированная последовательная
доставка событий → изолированное исполнение → trace/snapshot
```

— не изменив ни одного принятого файла и не дублировав ни одного принятого
контракта. Ни один экземпляр не активируется автоматически; события обрабатываются
единым последовательным детерминированным циклом; порядок обработки определён
формальным правилом сортировки, а не порядком поступления событий.

## 2. SCOPE

### 2.1. Входит (создаётся; единственный новый код-пакет — `runtime_orchestration/`)

1. **InstrumentDirectory** — единый реестр идентификации инструментов: явная
   двусторонняя привязка 1:1 между ссылкой инструмента `(figi, ticker)`
   (контракт выбора H.2) и `instrument_id` (контракт Runtime H.3). CORRECTION C-1.
2. **RunSpec + ExecutionRunRegistry** — документ идентичности прогона и write-once
   реестр прогонов (сохранено из исходного ТЗ; уточнена семантика «прогон = группа
   экземпляров», CORRECTION C-7).
3. **RuntimeAssembler** — сборка RuntimeInstance из артефактов H.2/H.3 по выбору
   профиля (ActiveSelection или явное указание) с полным использованием принятых
   проверок; сборщик НЕ активирует экземпляр (CORRECTION C-3).
4. **RuntimeLifecycleController** — явный слой активации: единственное место, где
   выполняется `start()` (CORRECTION C-3).
5. **EventDispatcher** — детерминированная маршрутизация RuntimeEvent к
   экземплярам по `(instrument_id, execution_run_id)` с гейтом ACTIVE
   (сохранено + усилено, CORRECTION C-3).
6. **SequentialEventLoop** — единый последовательный event loop для нескольких
   инструментов и экземпляров с формальным правилом сортировки событий
   (CORRECTION C-2).
7. **InMemoryBarSource** — минимальный детерминированный источник событий из
   переданной последовательности баров (без сети, без часов; один источник на
   инструмент) (сохранено из исходного ТЗ).
8. Тесты + документация + манифесты (§10).

### 2.2. НЕ входит (явные запреты)

- Исполнение entry/exit-логики definition (Decision Engine) — последующий этап
  (в реестре нумерации настоящей линейки — H.6, см. §14).
- Portfolio, Risk, позиции, ордера, исполнение заявок, комиссии/спред/проскальзывание.
- Реальные провайдеры данных, загрузка исторических данных, парсеры внешних
  форматов (CSV/API), хранилища рыночных данных.
- Изменение `candidate/`, H.2, H.3, 01_DOCUMENTATION (в т.ч. «улучшающая» правка
  замеченного аудитом `validators/__init__.py` — не делать).
- Перенос кода из legacy-монолита; переписывание H.2/H.3 «ради стиля».
- Любые абстракции без конкретного назначения из этого ТЗ.
- Асинхронность/потоки: всё синхронно и однопоточно (модель H.3).
- Автоматическое переключение стратегий по результатам торговли; подбор
  оптимальных параметров; FORCE TRADE.

### 2.3. Архитектурная граница (сохранить для будущих этапов)

H.5 не превращается в универсальный торговый движок. Он отвечает ТОЛЬКО за сборку
и оркестрацию уже существующих H.2/H.3 компонентов. При этом архитектура обязана
сохранять возможность последующего использования ОБЩЕЙ стратегии и ОДИНАКОВОЙ
логики принятия решений в историческом и виртуальном исполнении: различие
контуров — в источниках событий (RuntimeEvent.source), а не в логике (прецедент
H.3 ARCHITECTURE_REPORT.md:13-31 «один Runtime, один контракт событий»). Будущие
подсистемы (Decision Engine, Portfolio/Risk, Execution, Market Data Provider) в
H.5 НЕ реализуются и не «заготовливаются» абстракциями впрок.

## 3. ПРАВИЛА РАЗРАБОТКИ (сохранены из исходного ТЗ)

1. **Только stdlib** в новом коде (прецедент H.2/H.3; AST-тест обязателен).
2. **Повторное использование, не дублирование:** сборка обязана пройти через
   `verify_passport` (H.2), `validate_profile` (H.2), `RuntimeManager.create_instance`
   (H.3). Запрещено копировать/повторно реализовывать любые проверки принятых
   пакетов — контролируется AST-тестом по образцу
   `test_no_duplicate_contract_classes_in_h3_sources` (H.3 test_i_compat).
3. **Fail-closed:** неизвестная стратегия/профиль/инструмент, отсутствие активного
   выбора (`NoActiveSelectionError`), неразрешённая идентификация инструмента,
   недоступный паспорт/реестр, неразрешённый адресат события, попытка обработки
   события не в ACTIVE — контролируемые ошибки; никакой молчаливой подстановки
   дефолтов, никаких «починенных» входных данных.
4. **Детерминизм:** никаких `datetime.now`/`random` в коде исполнения; все метки —
   из данных (event_time баров) или из явных аргументов. Допустимая точка
   системного времени — ровно одна функция метаданных RunRegistry (по прецеденту
   active_selection/log.py `now_utc_iso`), НЕ участвующая в исполнении.
5. **Изоляция:** диспетчер и цикл не хранят общего изменяемого состояния стратегий;
   состояние живёт в экземплярах (H.3 RuntimeState). Ошибка одного экземпляра не
   повреждает состояние других (транзакционность H.3 `process_event` — раздел 4.9).
6. **append-only/write-once:** реестр прогонов и его артефакты не перезаписываются
   (переиспользовать validators.persistence H.2).
7. **Иммутабельность:** все наружные структуры нового пакета — deep_freeze
   (validators.immutability H.2).
8. **Раскладка:** новый пакет `runtime_orchestration/` кладётся в КОРЕНЬ
   репозитория рядом с `candidate/` и `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/`;
   импорты H.2/H.3 — абсолютные, как в H.3; conftest нового пакета повторяет
   трёхраскладочный поиск базы H.2 (прецедент H.3 conftest) и SHA-гейт
   `41da2575…0871090`.

## 4. ИСПОЛЬЗУЕМЫЕ ПРИНЯТЫЕ КОНТРАКТЫ (справочник исполнителя)

Все сигнатуры ниже сверены с фактическим кодом CORE
(commit `7f69fba…`); координаты — «файл:строка». Запрещается «угадывать»
сигнатуры: импортировать только перечисленное.

### 4.1. H.2 — active_selection (контракт выбора)

Пакет: `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/active_selection/`.

```python
# manager.py:135-137 — ТОЧНАЯ СИГНАТУРА (CORRECTION C-1)
ActiveSelectionManager.current_for_instrument(figi: str, ticker: str) -> SelectionRecord
# manager.py:139-140 — БЕЗ параметров (в исходном ТЗ был ошибочный вызов
# current_global(scope=GLOBAL) — не использовать)
ActiveSelectionManager.current_global() -> SelectionRecord
# manager.py:59-66 — активация (используется владельцем/тестами, не сборщиком)
ActiveSelectionManager.activate(*, strategy_id: str, strategy_version: str,
    profile_id: str, profile_version: str,
    scope: "GLOBAL" | {"scope_type": "INSTRUMENT", "figi": ..., "ticker": ...},
    activated_at_utc: str | None = None, activated_by: str = "manual") -> SelectionRecord
```

**Правило разрешения (log.py:58-81, FACT):** точное INSTRUMENT-совпадение
(и `figi`, И `ticker` совпадают одновременно) просматривается от последней записи
к первой; иначе последнее GLOBAL-назначение; иначе `NoActiveSelectionError`
(validators/errors.py:53). «Последняя wins» — ПРИНЯТЫЙ детерминированный контракт
H.2: несколько исторических записей для одного инструмента НЕ считаются
неоднозначностью (правило пересмотра не менять). Неоднозначность на уровне H.5
определена ТОЛЬКО для привязок InstrumentDirectory (§6.2).

**SelectionRecord (model.py:84-98, FACT):** frozen; поля `selection_id` (SEL-NNNNNN),
`selection_mode` (ровно "MANUAL"), `strategy_id`, `strategy_version`, `profile_id`,
`profile_version`, `scope`, `profile_hash` (hex64), `profile_content_sha256`
(hex64), `config_hash` (hex64), `activated_at_utc` (метаданные), `activated_by`.
Scope строго: `{"scope_type": "GLOBAL"}` (без figi/ticker) либо
`{"scope_type": "INSTRUMENT", "figi": str(<=64), "ticker": str(<=64)}`
(model.py:59-81).

### 4.2. H.2 — хранилища, валидация, паспорта, реестр

```python
# strategy_definitions/store.py:61
DefinitionStore.require(strategy_id: str, strategy_version: str) -> DefinitionDocument
# parameter_profiles/store.py:62
ProfileStore.require(strategy_id: str, profile_id: str, profile_version: str) -> ParameterProfile
# parameter_profiles/validate.py:53
validate_profile(profile, definition, registry) -> ValidatedProfile
#   ValidatedProfile(model.py:40-44): profile, profile_hash, config_hash, normalized_params
#   profile_hash = profile_hash_of(profile) = canonical_sha256(identity_payload())
#   (без created_at_utc/notes); config_hash = Stage A compute_config_hash (validate.py:121-131)
# strategy_passports/builder.py:108
build_passport(document: DefinitionDocument, registry: BlockRegistry) -> StrategyPassport
#   passport.passport_sha256 (builder.py:59)
# strategy_passports/verify.py:22
verify_passport(passport, definition, registry) -> None   # побитовая пересборка+сверка
# block_registry/registry.py:39,173
BlockRegistry(*, allow_fixtures: bool = False); registry.catalog_sha256() -> str
# block_registry/catalog.py:30,72,121
load_catalog_document(mapping) -> dict; load_catalog_into_registry(mapping, registry) -> list[str]
register_initial_catalog(registry) -> list[str]   # 31 блок, ВСЕ SPECIFIED, fixture=false
```

`DefinitionStore.register` запрещает дубликаты («изменение логики = НОВАЯ
strategy_version»); аналогично `ProfileStore`. Наличие записи в каталоге НЕ
означает исполняемость (31 блок — SPECIFIED ONLY, FACT).

### 4.3. H.3 — идентичность и Manager

```python
# strategy_runtime/identity.py:59-64 — instrument_id СТРОГО snake_case (CORRECTION C-1)
validate_instrument_id(value)   # ^[a-z][a-z0-9_]{2,63}$ (validators.ids.ID_PATTERN)
validate_execution_run_id(value)  # тот же паттерн
# manager.py:80-88 — ТОЧНАЯ СИГНАТУРА
RuntimeManager.create_instance(*, definition: DefinitionDocument,
    profile: ParameterProfile, passport: StrategyPassport,
    specification_registry: BlockRegistry,
    executive_registry: ExecutiveBlockRegistry,
    instrument_id: str, execution_run_id: str,
    runtime_instance_id: str | None = None) -> RuntimeInstance
# manager.py:233-247
RuntimeManager.find(*, execution_run_id: str, instrument_id: str) -> tuple[RuntimeInstance, ...]
```

5-шаговый fail-closed порядок `create_instance` (manager.py:101-206, FACT):
типы артефактов → паспорт (сверка strategy_id/version + definition_sha256 +
побитовый `verify_passport`) → профиль (совпадение привязки + полная
`validate_profile`) → исполнимость (каждый блок definition обязан иметь
исполнительную реализацию; SPECIFIED ONLY → `UnsupportedBlock`) → identity
(валидность; уникальность `runtime_instance_id`; уникальность ключа
`(execution_run_id, instrument_id, definition_hash, profile_hash)`).

**Важно (FACT, manager.py:194-206):** H.3 ДОПУСКАЕТ несколько экземпляров на одном
`(execution_run_id, instrument_id)`, если различаются definition_hash/profile_hash
(ключ уникальности четырёхсоставный). Диспетчер обязан отказывать в доставке при
нескольких адресатах (`AmbiguousDispatchError`) — конфликт идентичности не
маскируется.

### 4.4. H.3 — жизненный цикл (CORRECTION C-3 опирается на существующую модель)

```python
# lifecycle.py:89-98 — 7 статусов; НОВЫЕ СОСТОЯНИЯ НЕ СОЗДАЮТСЯ
LifecycleStatus: CREATED, INITIALIZED, ACTIVE, PAUSED, COMPLETED, FAILED, RESET
# lifecycle.py:111-127 — единственная таблица переходов (15 пар):
#   CREATED--initialize-->INITIALIZED; RESET--initialize-->INITIALIZED;
#   INITIALIZED--start-->ACTIVE; ACTIVE--pause-->PAUSED; PAUSED--resume-->ACTIVE;
#   ACTIVE|PAUSED--complete-->COMPLETED; INITIALIZED|ACTIVE|PAUSED--fail-->FAILED;
#   INITIALIZED|ACTIVE|PAUSED|COMPLETED|FAILED--reset-->RESET
# lifecycle.py:130-148
transition(current, operation) -> LifecycleStatus   # недопустимый -> InvalidLifecycleTransition
# instance.py:285 (CREATED|RESET -> INITIALIZED), instance.py:326 (INITIALIZED -> ACTIVE)
instance.initialize() -> None; instance.start() -> None
# instance.py:241 — публичное read-only свойство
instance.lifecycle_status -> LifecycleStatus
```

`process_event` допустим ТОЛЬКО в ACTIVE (instance.py:405-409). Переходы атомарны:
`start()` либо переводит статус, либо вызывает исключение —
«частично активированный» экземпляр невозможен (CORRECTION C-3 использует эту
гарантию).

### 4.5. H.3 — события

```python
# events.py:182-205 — frozen, 9 полей (CORRECTION C-2 опирается на них)
RuntimeEvent: event_id, event_type, instrument_id, event_time (ISO-8601 UTC),
    sequence_number (int>=1), payload (deep-frozen), source (identity ИСТОЧНИКА
    данных, не участвует в проверке прогона), execution_run_id (проверяемая
    привязка к прогону, H.3.1), stream_epoch (int>=1; после сброса epoch+1)
# events.py:224 — единственная точка сборки (неизвестные ключи запрещены)
RuntimeEvent.from_mapping(mapping) -> RuntimeEvent
# events.py:358 — удобный конструктор (все 9 полей обязательны)
make_event(event_id, event_type, instrument_id, event_time, sequence_number,
           payload, source, execution_run_id, stream_epoch) -> RuntimeEvent
# events.py:103 — детерминированный разбор метки (для сравнения порядка)
parse_event_time(value: str, field_name: str = "event_time") -> datetime  (UTC)
# events.py:137 — публичная строгая схема свечи
validate_bar_payload(bar, where) -> None   # ровно {open,high,low,close,volume};
#   цены конечные >0, volume конечный >=0, OHLC-геометрия
```

5 типов событий (закрытый перечень, events.py:72-79): `MARKET_DATA_UPDATE {price}`,
`BAR_CLOSED {bar}`, `SESSION_STARTED {}`, `SESSION_ENDED {}`, `RESET_REQUESTED {}`.
payload-схемы строгие; неизвестный тип/ключ → `InvalidEvent`.

### 4.6. H.3 — обработка события (10 проверок в строгом порядке; instance.py:395-541)

FACT-порядок: (1) статус ACTIVE; (2) тип RuntimeEvent; (3) `instrument_id`
(InstrumentMismatch); (4) `execution_run_id` (ExecutionRunMismatch, H.3.1);
(5) состояние существует; (6) `event.stream_epoch == state.event_stream_epoch`
(OutOfOrderEvent); (7) дедуп `event_id` (DuplicateEvent); (8) непрерывность
`sequence_number == last+1` (OutOfOrderEvent); (9) `event_time >= предыдущего`
(равенство допускается; немонотонность — OutOfOrderEvent); (10) session-семантика.
Далее — транзакционное исполнение блоков, `state.with_committed_event(...)`,
integrity_check, append trace, frozen `EventProcessingResult`. Любое отклонение
оставляет состояние/trace/state_version ровно прежними; повторная доставка того же
`event_id` после устранения причины разрешена.

**RESET_REQUESTED/stream_epoch (instance.py:543-599, H.3.1):** RESET_REQUESTED
принадлежит старому потоку; сброс завершает поток (epoch+1), курсор
последовательности перезапускается с 1; события старого потока после сброса
отклоняются по stream_epoch; `initialize()` из RESET сохраняет увеличенный epoch.

**EventProcessingResult (instance.py:112-124):** kind ("event"|"reset"), event_id,
event_type, sequence_number, state_version_after, stream_epoch, block_outputs.

### 4.7. H.3 — состояние, snapshot, trace

```python
# state.py:108-141 — RuntimeState (frozen): state_version, events_processed,
#   last_event, session_open, last_price, last_bar, block_states,
#   processed_event_ids, event_stream_epoch; payload() НЕ содержит
#   runtime_instance_id (случайный id не влияет на вычисление)
# state.py:101-102 — runtime_state_v2 / runtime_snapshot_v2 (v1 отклоняется)
# instance.py:674,688
instance.snapshot() -> Mapping; instance.restore_snapshot(envelope) -> int
#   restore ТОЛЬКО в заранее подготовленный INITIALIZED (RESTORE_TARGET_STATUS,
#   lifecycle.py:155); источники INITIALIZED/ACTIVE/PAUSED (lifecycle.py:158-162);
#   FAILED/COMPLETED/RESET/CREATED — контролируемый отказ; restore НИКОГДА
#   не меняет lifecycle_status; после restore активация — явным start()
# instance.py:756-788 — append-only execution_trace (deep-freeze; reset-записи
#   В КОНЕЦ; initialize()/restore журнал не очищают); instance.execution_trace()
# instance.state_sha256() — хеш канонического payload состояния
# persistence.py:48-101 — SnapshotStore: write-once, один snapshot на
#   runtime_instance_id, валидация при загрузке; единственный файловый канал H.3
```

### 4.8. H.3 — fixture-блоки (CORRECTION C-4 опирается на принятую инфраструктуру)

Пакет `runtime_test_blocks/` (technical.py, FACT): три ТЕХНИЧЕСКИХ исполнителя —
`CONST_OUTPUT_EXECUTOR` (test_const_output, stateless), `LINEAR_COUNTER_EXECUTOR`
(test_linear_counter, stateful), `LAST_PRICE_DELTA_EXECUTOR` (test_last_price_delta,
stateful); кортеж `RUNTIME_TEST_EXECUTORS`. Каталог
`runtime_test_blocks/data/runtime_test_fixture_catalog_v1.json`
(`catalog_kind: "test_fixtures"`, каждая запись `fixture: true`,
`historical_engine_compatibility.supported: false`, engines: [],
usage_constraints: ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
NOT_A_PROFITABLE_STRATEGY). Реестр принимает fixture-записи ТОЛЬКО с
`allow_fixtures=True` (registry.py:39,50; catalog.py:76).

Прецедент сборки тестовой среды (H.3 tests/conftest.py:154-171): `BlockRegistry(
allow_fixtures=True)` + `load_catalog_into_registry(load_catalog_document(...))`;
`ExecutiveBlockRegistry()` + `registry.register(executor,
specification_registry=...)` для каждого из RUNTIME_TEST_EXECUTORS; definition из
fixture-блоков (`tests/h3_test_fixtures.py:23-47`: strategy
`runtime_pipeline_demo`, блоки const_value/counter/price_delta, роли
entry_confirmation/entry_filter/entry_filter). Definition `user_trend_example`
(реальные SPECIFIED-блоки) в H.3 используется ТОЛЬКО как негативный тест
«SPECIFIED ONLY неисполним».

### 4.9. H.2 — validators (переиспользуемые примитивы)

```python
# validators/canonical.py — canonical_json / canonical_sha256 / validate_json_value
# validators/ids.py:25 — ID_PATTERN ^[a-z][a-z0-9_]{2,63}$; SEMVER_PATTERN
# validators/immutability.py — deep_freeze / jsonable_copy / FrozenList
# validators/persistence.py — stamp_document / verify_document_stamp /
#   write_document_once / load_json_file (write-once, tempfile+os.replace)
# validators/require.py — require_str / require_mapping / check_unknown_keys
# validators/errors.py:21-71 — H2Error; DefinitionError; ProfileError;
#   RegistryError; PassportError→PassportMismatchError; SelectionError→
#   NoActiveSelectionError; BridgeError; PersistenceError; CanonicalizationError
# strategy_runtime/errors.py:28-144 — StrategyRuntimeError и 14 подклассов:
#   InvalidRuntimeIdentity, InvalidLifecycleTransition, InvalidEvent,
#   DuplicateEvent, OutOfOrderEvent, InstrumentMismatch, ExecutionRunMismatch,
#   UnsupportedBlock, ExecutiveBlockRegistrationError, BlockExecutionError,
#   StateIntegrityError, StateVersionMismatch, DefinitionProfileMismatch,
#   PassportValidationError
```

## 5. ЕДИНЫЙ КОНТРАКТ ИДЕНТИФИКАЦИИ ИНСТРУМЕНТА (CORRECTION C-1)

**Проблема (FACT):** слой выбора H.2 идентифицирует инструмент парой
`(figi, ticker)` (scope INSTRUMENT, model.py:80-81; метод
`current_for_instrument(figi, ticker)`), а Runtime H.3 — `instrument_id` со
строгим snake_case-паттерном `^[a-z][a-z0-9_]{2,63}$` (identity.py:59-64).
Строки FIGI/ticker (заглавные буквы/цифры) этому паттерну НЕ удовлетворяют;
никакое правило преобразования в принятом коде не определено. Исходное ТЗ H.5
содержало несуществующий вызов `current_for_instrument(instrument)` с одним
аргументом и несуществующий вариант `current_global(scope=GLOBAL)`.

**Правила (обязательные):**

1. **Ссылка инструмента** = `(figi, ticker)`: оба — непустые строки ≤ 64 символов
   (те же правила, что scope H.2; переиспользовать `validators.require.require_str`).
   Никакой произвольной строки-заменителя; никакой подмены идентификаторов.
2. **Идентичность Runtime** = `instrument_id`: строго `ID_PATTERN`
   (переиспользовать `strategy_runtime.identity.validate_instrument_id`).
3. **Привязка — явная и двусторонняя 1:1** в `InstrumentDirectory` (§6.2):
   `(figi, ticker) → instrument_id` и обратно. `instrument_id` НЕ выводится из
   figi/ticker автоматически (никаких `figi.lower()`, никакой конкатенации) и НЕ
   подставляется молча: отсутствие/неоднозначность привязки — контролируемый отказ.
4. **Отказ (fail-closed):** незнакомая пара (figi, ticker) → `InstrumentIdentityError`;
   незнакомый instrument_id (обратный поиск) → `InstrumentIdentityError`;
   повторная привязка той же пары к ДРУГОМУ instrument_id или того же instrument_id
   к ДРУГОЙ паре → `InstrumentIdentityError`; идентичная повторная привязка —
   идемпотентный no-op. Несоответствие figi/ticker (например, пара, у которой
   есть привязка, но в выборе H.2 фигурирует только один из идентификаторов)
   невозможно по построению: `current_for_instrument` сравнивает ОБА поля
   (log.py:62-64) и молчаливый частичный матч исключён принятой реализацией.
5. **Кто где используется:** `(figi, ticker)` — только на входе сборки и в выборe
   H.2; `instrument_id` — в `RuntimeManager.create_instance`, `RuntimeEvent`,
   `InMemoryBarSource`, `EventDispatcher`, ключе сортировки `SequentialEventLoop`,
   H.3-identity экземпляра. В события figi/ticker НЕ попадают (схема payload H.3
   строгая, неизвестные поля запрещены).
6. **Контракт един для сборщика и диспетчера событий:** диспетчер доставляет по
   `event.instrument_id`, который обязан совпадать с instrument_id привязки
   экземпляра (совпадение гарантируется H.3 `process_event`, проверка №3;
   диспетчер не выполняет собственную «вторую» проверку совпадения — это уже
   принятый контракт).

## 6. ТОЧНЫЕ КОНТРАКТЫ НОВОГО ПАКЕТА (обязательные сигнатуры)

### 6.1. Ошибки (`runtime_orchestration/errors.py`)

База `RuntimeOrchestrationError(Exception)`. Классы (минимум):
- `InstrumentIdentityError` — неразрешённая/неоднозначная/некорректная
  идентификация инструмента (CORRECTION C-1);
- `AssemblyError` — сборка невозможна (артефакты несовместимы/неполны; обёртка
  ошибок хранилищ/валидации H.2 с сохранением причины);
- `RunIdentityError` — невалидный/конфликтующий execution_run_id/RunSpec;
- `RunNotFoundError` — прогон не зарегистрирован;
- `DispatchError` — доставка невозможна (нет подходящего ACTIVE-адресата);
- `AmbiguousDispatchError(DispatchError)` — несколько экземпляров под один ключ
  без явного выбора;
- `BarSourceError` — источник баров невалиден (структура/геометрия/пустота);
- `OrchestrationStateError` — операция в недопустимом состоянии реестра/
  диспетчера/цикла.
Все сообщения — с причиной и контекстом (прецедент H.3 errors.py).
Ошибки H.2/H.3 (`NoActiveSelectionError`, `InvalidRuntimeIdentity`,
`UnsupportedBlock`, `InvalidLifecycleTransition`, `DuplicateEvent`,
`OutOfOrderEvent`, `InstrumentMismatch`, `ExecutionRunMismatch`,
`PassportValidationError`, `DefinitionProfileMismatch`, `PersistenceError` и др.)
НЕ заворачиваются без нужды: пробрасываются как есть, если обёртка не требуется
контрактом слоя (см. шаги §6.4). Маскировка причины запрещена.

### 6.2. InstrumentDirectory (`runtime_orchestration/instrument_directory.py`) — CORRECTION C-1

```python
class InstrumentDirectory:
    def __init__(self) -> None: ...

    def bind(self, *, figi: str, ticker: str, instrument_id: str) -> None:
        """Явная двусторонняя привязка 1:1 (fail-closed):
        - figi/ticker: require_str (непустая строка, <=64) — правила scope H.2;
        - instrument_id: validate_instrument_id (H.3 identity.py) — импорт
          ПРИНЯТОЙ функции, не локальная копия паттерна;
        - конфликт любой стороны -> InstrumentIdentityError (состояние не меняется);
        - идентичная повторная привязка — идемпотентный no-op."""

    def require_instrument_id(self, figi: str, ticker: str) -> str:
        """Прямой поиск; отсутствие -> InstrumentIdentityError."""

    def require_instrument_ref(self, instrument_id: str) -> "tuple[str, str]":
        """Обратный поиск -> (figi, ticker); отсутствие -> InstrumentIdentityError."""

    def bindings(self) -> Mapping[str, "tuple[str, str]"]:
        """deep-frozen снимок {instrument_id: (figi, ticker)}."""
```

Реализация — на принятых примитивах (deep_freeze; словарь не раскрывается наружу).
Хранение привязок — в памяти; персистентность каталога НЕ входит в H.5
(каталог задаётся конфигурацией владельца; сценарий восстановления — вне этапа).

### 6.3. RunSpec + ExecutionRunRegistry (`runtime_orchestration/run_registry.py`)

```python
@dataclass(frozen=True)
class RunSpec:                       # сборка только через RunSpecBuilder (внутри модуля)
    execution_run_id: str            # snake_case, валидация как в H.3 identity.py
    strategy_id: str
    strategy_version: str
    definition_sha256: str           # hex64
    profile_id: str
    profile_version: str
    profile_hash: str                # hex64 (из ValidatedProfile)
    config_hash: str                 # hex64 (из ValidatedProfile/Stage A)
    passport_sha256: str             # hex64
    block_catalog_sha256: str        # hex64
    assembler_version: str           # семвер сборщика H.5
    data_source_id: str              # идентификатор набора данных/источника (Q-04)
    created_at_utc: str              # метаданные (НЕ входит в run identity payload)

    def identity_payload(self) -> dict       # без created_at_utc (прецедент profile_hash)
    def run_spec_sha256(self) -> str         # canonical_sha256(identity_payload())
```

```python
class ExecutionRunRegistry:
    def __init__(self, *, id_generator: Callable[[], str] | None = None) -> None:
        # по умолчанию uuid4-based генератор "run_<hex>" (удовлетворяет ID_PATTERN);
        # допускается детерминированный последовательный генератор (прецедент
        # SequentialIdGenerator H.3) — программная инъекция, без чтения окружения
    def register(self, spec: RunSpec) -> str              # уникальность execution_run_id
    def require(self, execution_run_id: str) -> RunSpec   # RunNotFoundError
    def has(self, execution_run_id: str) -> bool
    def snapshot(self) -> Mapping[str, Mapping[str, Any]] # read-only deep-frozen копия
    def save_directory(self, directory: str) -> list[str] # write-once дамп через validators.persistence
```

**Правила (уточнены CORRECTION C-7; сохранена уникальность execution_run_id):**

1. `execution_run_id` уникален в реестре; повторная регистрация РАЗНЫХ хешей под
   тем же id — `RunIdentityError`.
2. **Прогон = группа экземпляров** (семантика H.3: ключ уникальности экземпляра
   четырёхсоставный, один execution_run_id может нести экземпляры на нескольких
   инструментах). Поэтому сборка второго и последующих экземпляров ПОД
   УЖЕ ЗАРЕГИСТРИРОВАННЫЙ execution_run_id не повторно регистрирует RunSpec, а
   ПРИСОЕДИНЯЕТСЯ: сборщик обязан сверить ВСЕ hash-поля новой сборки
   (definition_sha256, profile_hash, config_hash, passport_sha256,
   block_catalog_sha256) с зарегистрированным RunSpec — полное совпадение →
   присоединение (re-регистрации нет); любое расхождение → `RunIdentityError`
   (подмешивание другого definition/profile/каталога под существующий прогон
   запрещено).
3. RunSpec собирается ТОЛЬКО из фактических артефактов (§6.4, шаг 8) —
   расхождение любого хеша с артефактом = `AssemblyError` на стороне сборщика.
4. `run_spec_sha256` детерминирован и не зависит от `created_at_utc`.
5. Дамп write-once: повторный `save_directory` в тот же каталог — отказ
   (PersistenceError через принятый примитив).

### 6.4. RuntimeAssembler (`runtime_orchestration/assembler.py`) — CORRECTION C-1/C-3

```python
class RuntimeAssembler:
    def __init__(self, *, definitions: DefinitionStore,
                 profiles: ProfileStore,
                 selection: ActiveSelectionManager,
                 specification_registry: BlockRegistry,
                 executive_registry: ExecutiveBlockRegistry,
                 run_registry: ExecutionRunRegistry,
                 instruments: InstrumentDirectory) -> None: ...

    def assemble(self, *, figi: str, ticker: str,
                 execution_run_id: str | None = None,
                 strategy_id: str | None = None,
                 profile_id: str | None = None,
                 profile_version: str | None = None) -> AssemblyResult:
        """Порядок (fail-closed; каждый шаг через ПРИНЯТЫЙ контракт):
        1) figi/ticker: require_str (<=64) — правила scope H.2; иначе
           InstrumentIdentityError;
        2) instrument_id = instruments.require_instrument_id(figi, ticker)
           [незнакомая пара -> InstrumentIdentityError];
        3) разрешение стратегии/профиля:
           a) явный путь: strategy_id+profile_id+profile_version заданы ВСЕ ТРИ
              (частичная явность = AssemblyError) -> definition/profile из
              хранилищ (require; ошибки хранилищ -> AssemblyError с причиной);
           b) путь выбора: selection.current_for_instrument(figi, ticker)
              [ТОЧНАЯ сигнатура H.2, два аргумента; отсутствие выбора ->
              NoActiveSelectionError — ПРОБРОС без обёртки];
              definition = definitions.require(record.strategy_id,
                                               record.strategy_version);
              profile = profiles.require(record.strategy_id, record.profile_id,
                                         record.profile_version).
           GLOBAL-перекрытие не вызывается отдельным методом: приоритет
           «INSTRUMENT точное → последнее GLOBAL» уже реализован в
           current_for_instrument (log.py:58-71) — дублировать его запрещено;
        4) validated = validate_profile(profile, definition,
                                        specification_registry) — ПОЛНАЯ
           валидация В МОМЕНТ СБОРКИ (прецедент activate());
        5) только путь выбора: согласованность записи выбора со свежей
           валидацией: record.profile_hash == validated.profile_hash И
           record.config_hash == validated.config_hash, иначе AssemblyError
           (устаревшая/подменённая запись выбора; защита глубины);
        6) passport = build_passport(definition, specification_registry) —
           сборка заново из definition+реестра (никаких «принесённых»
           паспортов); verify_passport(passport, definition,
           specification_registry) обязателен (быстрый отказ до H.3);
        7) instance = RuntimeManager.create_instance(definition=...,
           profile=..., passport=..., specification_registry=...,
           executive_registry=..., instrument_id=instrument_id,
           execution_run_id=execution_run_id или сгенерированный) —
           ВСЕ проверки H.3 (UnsupportedBlock при неисполнимых блоках и
           InvalidRuntimeIdentity при конфликте идентичности ПРОБРАСЫВАЮТСЯ);
        8) RunSpec из фактических хешей: definition_sha256() definition,
           validated.profile_hash, validated.config_hash,
           passport.passport_sha256, specification_registry.catalog_sha256();
           регистрация в run_registry по правилам §6.3.2 (новый id ->
           register; уже зарегистрированный id -> сверка всех хешей:
           совпадение = присоединение, расхождение = RunIdentityError);
        9) instance.initialize() — сборщик возвращает экземпляр в INITIALIZED;
           start() ВНУТРИ СБОРЩИКА ЗАПРЕЩЁН (CORRECTION C-3: активация —
           решение отдельного слоя, §7)."""

@dataclass(frozen=True)
class AssemblyResult:
    instance: RuntimeInstance                  # lifecycle_status == INITIALIZED
    run_spec: RunSpec
    instrument_ref: "tuple[str, str]"          # (figi, ticker) — из запроса
    instrument_id: str                         # из InstrumentDirectory
    selection: SelectionRecord | None          # если выбор пришёл из ActiveSelection
```

**Запреты:** Assembler НЕ принимает готовый passport как аргумент (только строит),
НЕ вычисляет хеши самостоятельно (только из артефактов), НЕ меняет lifecycle
дальше `initialize()`, НЕ выполняет `current_global()` напрямую (приоритет
разрешения — контракт H.2 внутри `current_for_instrument`), НЕ конструирует
`instrument_id` из строк figi/ticker.

## 7. ЯВНАЯ АКТИВАЦИЯ И LIFECYCLE ORCHESTRATION (CORRECTION C-3)

**Концептуальная схема этапов (реальные имена состояний — H.3 LifecycleStatus;
дублирующие состояния НЕ создаются):**

```
SELECTED → BUILT → INITIALIZED → STARTED/ACTIVE → EVENT PROCESSING
   │         │          │              │                │
 выбор      create_   initialize()   start()          process_event
(figi,      instance  (сборщик,      (ТОЛЬКО          (только в ACTIVE;
 ticker)    (H.3,     §6.4 шаг 9)    Lifecycle-       проверки №1-10 H.3)
 + каталог  CREATED)                 Controller)
 → BUILT
```

- **SELECTED → BUILT**: сборщик разрешил выбор/явные идентификаторы, H.3
  `create_instance` прошёл все 5 проверок; статус экземпляра — CREATED.
- **BUILT → INITIALIZED**: сборщик выполняет `initialize()` (последний шаг
  сборки). Экземпляр ГОТОВ, но НЕ АКТИВЕН.
- **INITIALIZED → STARTED/ACTIVE**: выполняется ТОЛЬКО явным вызовом
  `RuntimeLifecycleController.activate(...)`. Сборщик не активирует никогда
  (тест 32/33).
- **EVENT PROCESSING**: диспетчер доставляет события ТОЛЬКО экземплярам в ACTIVE
  (гейт адресуемости, §6.6).

```python
# runtime_orchestration/lifecycle_controller.py — CORRECTION C-3
@dataclass(frozen=True)
class ActivationResult:
    runtime_instance_id: str
    from_status: str            # "INITIALIZED"
    to_status: str              # "ACTIVE"

class RuntimeLifecycleController:
    """Единственное место orchestration, где выполняется start()."""
    def activate(self, instance: RuntimeInstance) -> ActivationResult:
        """Предусловие (публичное свойство): lifecycle_status == INITIALIZED;
        затем instance.start() (атомарный переход H.3 INITIALIZED->ACTIVE).
        Ошибки H.3 InvalidLifecycleTransition ПРОБРАСЫВАЮТСЯ без обёртки:
        активация CREATED/PAUSED/FAILED/RESET, повторная активация ACTIVE —
        контролируемый отказ, состояние и статус экземпляра не изменяются
        (атомарность перехода H.3), «частично активированных» экземпляров
        не существует."""
```

**Обязательные свойства:**
1. Сборщик получает и валидирует данные, создаёт экземпляр через существующий
   H.3 API, выполняет `initialize()` — и останавливается.
2. Экземпляр остаётся в `INITIALIZED`, пока отдельный управляющий слой явно не
   разрешит запуск.
3. Вызов `start()` выполняется явно и в единственном документированном месте
   (RuntimeLifecycleController.activate).
4. Только после успешного перехода в `ACTIVE` экземпляр допускается к обработке
   событий.
5. Автоматическая активация внутри сборщика запрещена (AST-тест §11.J).
6. События экземпляру в неподходящем lifecycle-состоянии не отправляются
   (гейт диспетчера, §6.6).
7. Ошибки создания/инициализации/активации имеют определённый результат
   (проброс H.3-ошибок) и не оставляют частично активированных экземпляров.
8. Переактивация после PAUSED выполняется через принятый H.3-переход
   `resume()`/явный `start()` владельцем — H.5 не добавляет собственных
   переходов.

## 8. ЕДИНЫЙ ДЕТЕРМИНИРОВАННЫЙ EVENT LOOP (CORRECTION C-2)

**Проблема (FACT):** исходное ТЗ описывало только `EventDispatcher.dispatch(event)`
— доставку ОДНОГО события. Для целевой архитектуры (несколько инструментов ×
несколько экземпляров) требуется единый последовательный цикл с формальным
порядком обработки.

### 8.1. Архитектура доставки

```
InMemoryBarSource(instr A) ─┐
InMemoryBarSource(instr B) ─┼─► batch: Sequence[RuntimeEvent] ─► SequentialEventLoop
        ...                 │                                     │  сортировка K(e)
InMemoryBarSource(instr N) ─┘                                     ▼  (§8.2)
                                              EventDispatcher.dispatch(event) — по одному
                                                        │
                                              RuntimeInstance.process_event (H.3)
```

- **EventDispatcher** остаётся единицей РАЗРЕШЕНИЯ АДРЕСАТА (одно событие →
  экземпляры по `(instrument_id, execution_run_id)` с гейтом ACTIVE).
- **SequentialEventLoop** — единица ПОРЯДКА: принимает батч событий от нескольких
  инструментов, сортирует по формальному ключу и последовательно передаёт каждое
  событие диспетчеру. Многопоточность/асинхронность запрещены.

### 8.2. Формальное правило сортировки (обязательное)

Каждое событие получает ключ:

```
K(e) = ( parse_event_time(e.event_time),   # UTC datetime, по возрастанию
         e.instrument_id,                  # str, лексикографически
         e.execution_run_id,               # str, лексикографически
         e.stream_epoch,                   # int, по возрастанию
         e.sequence_number,                # int, по возрастанию
         e.event_id )                      # str, лексикографически (последний ключ)
```

Свойства (каждое защищается тестами):
1. Все компоненты берутся ИЗ САМОГО СОБЫТИЯ — никакой зависимости от порядка
   поступления, времени выполнения кода, порядка обхода неупорядоченных
   коллекций или системного времени.
2. Внутри одного потока `(instrument_id, execution_run_id, stream_epoch)`
   порядок по `sequence_number` сохраняется (подпотоки сортировки монотонны)
   — рыночная семантика потока не меняется; непрерывность sequence (проверка №8
   H.3) не нарушается сортировкой.
3. Время — первый ключ: события «позже» не обгоняют события «раньше» (проверка
   №9 H.3 допускает равенство времени, но не убывание — сортировка по времени
   делает такие отказы невозможными для корректных входов и детерминированно
   выявляет некорректные).
4. `parse_event_time` — ПРИНЯТАЯ функция H.3 (events.py:103), не локальный разбор.

**Два события с одинаковым timestamp (обязательная семантика):** порядок
определяет цепочка равенства — `(instrument_id, execution_run_id, stream_epoch,
sequence_number, event_id)`. Обоснование (фиксируется в документации пакета):
- внутри одного инструмента/потока ключ `sequence_number` — это ПРИНЯТЫЙ
  порядок потока (H.3), а не искусственное правило; равные метки времени внутри
  потока легальны по контракту H.3 (events.py:47-48);
- между РАЗНЫМИ инструментами/потоками порядок не влияет на результат НИ ОДНОГО
  экземпляра: диспетчер адресует событие строго своему инструменту/прогону, а
  изоляция состояний экземпляров доказана на уровне H.3 (test_f_isolation:
  interleaved == solo) и дублируется тестами H.5 (§11.F/I). Дополнительный
  ключ — устройство детерминизма, а НЕ утверждение о рыночном приоритете;
  он не меняет рыночную семантику, поскольку не меняет порядок событий
  внутри любого потока.
- `event_id` — завершающий уникализатор (два события с полным совпадением
  предыдущих ключей — точный повтор; второй будет отклонён H.3 как
  DuplicateEvent, что детерминированно).

### 8.3. Контракт SequentialEventLoop (`runtime_orchestration/event_loop.py`)

```python
@dataclass(frozen=True)
class EventLoopResult:
    outcomes: "tuple[DispatchOutcome, ...]"   # в порядке обработки (сортировка K(e))
    processed_count: int                      # попыток доставки (== len(outcomes))
    failed_count: int
    has_failures: bool

class SequentialEventLoop:
    def __init__(self, *, dispatcher: EventDispatcher) -> None: ...

    def run(self, events: Sequence[RuntimeEvent]) -> EventLoopResult:
        """Пакетная семантика: обрабатывается НЕИЗМЕННЫЙ снимок батча.
        0) пустой батч -> OrchestrationStateError (fail-closed: тихий no-op
           скрыл бы дефект сборки потока);
        1) каждое событие — isinstance RuntimeEvent, иначе OrchestrationStateError
           (типовая проверка, не дублирование from_mapping);
        2) сортировка снимка по K(e) (устойчивый sort по полному ключу);
        3) последовательная dispatch() каждого события; отказ доставки не
           прерывает батч — исход фиксируется, обработка продолжается
           (изоляция: отказ события не повреждает другие экземпляры —
           транзакционность H.3 process_event);
        4) НЕ выполняется циклом: дедупликация, фильтрация устаревших
           sequence/epoch, повторные попытки, перезапись, буферизация
           между вызовами run(). Дедуп/устаревшие/повторы — ПРИНЯТЫЕ
           контракты H.3 (DuplicateEvent/OutOfOrderEvent): событие
           доставляется, H.3 выносит вердикт, исход (failed) фиксируется;
           повторная доставка того же event_id после устранения причины
           разрешена политикой H.3."""
```

**Семантика дублей и устаревших событий (обязательная фиксация):**
- дубль в батче (тот же event_id): первое вхождение обрабатывается, второе →
  `DuplicateEvent` → исход failed (состояние экземпляра не меняется);
- устаревшая sequence (разрыв) → `OutOfOrderEvent` → failed; последующие события
  потока тоже отказывают (ожидается last+1) — каскад отказов детерминирован,
  состояние экземпляра остаётся на последнем успешном sequence;
- событие чужого/устаревшего `stream_epoch` (после сброса) → `OutOfOrderEvent`
  → failed; RESET_REQUESTED текущего потока обрабатывается в общем порядке
  сортировки, сброс завершает поток (epoch+1, курсор с 1), события нового
  потока принимаются, старого — отказывают (§4.6);
- цикл не «предфильтрует» ни один из этих случаев — единственный источник
  вердикта о валидности события для экземпляра остаётся H.3.

**Изоляция при ошибке одного экземпляра:** отказ обработки (любое H.3-исключение
внутри `process_event`) не влияет на состояние других экземпляров — их события
продолжают доставляться, их state/trace/state_version не меняются (гарантия
транзакционности H.3 + тесты §11.F).

**Запреты цикла:** никакого изменения событий, никакого хранения между вызовами
`run()`, никакого re-ordering кроме K(e), никаких параллельных исполнений,
никаких «тихих» пропусков (каждое событие батча даёт исход; непокрытых событий
не существует).

### 8.4. EventDispatcher (`runtime_orchestration/dispatcher.py`) — сохранено + гейт ACTIVE

```python
class EventDispatcher:
    def __init__(self, *, instances: Mapping[str, RuntimeInstance],
                 run_registry: ExecutionRunRegistry) -> None: ...
        # instances: ключ == instance.runtime_instance_id (проверка при
        # конструировании; расхождение ключа/identity или не-RuntimeInstance
        # значение -> OrchestrationStateError)

    def dispatch(self, event: RuntimeEvent) -> "list[DispatchOutcome]":
        """Адресаты = все экземпляры, у которых instrument_id == event.instrument_id
        И execution_run_id == event.execution_run_id (identity+реестр)
        И lifecycle_status == ACTIVE (гейт адресуемости, CORRECTION C-3:
        событие не отправляется экземпляру не в ACTIVE; чтение публичного
        свойства — правило маршрутизации, законность переходов остаётся H.3).
        Правила:
        - 0 адресатов -> DispatchError (fail-closed; событие НЕ отбрасывается
          молча; сообщение содержит event_id и причину: нет экземпляра /
          экземпляры не в ACTIVE);
        - 1 адресат -> instance.process_event(event); отказ -> DispatchOutcome(failed, error);
        - >1 адресатов -> AmbiguousDispatchError (конфликт идентичности не
          маскируется; H.3 допускает несколько экземпляров на (run, instrument)
          при разных definition/profile — раздел 4.3);
        - порядок обхода адресатов — отсортированный по runtime_instance_id
          (детерминизм);
        - диспетчер НЕ изменяет событие и НЕ хранит его."""

@dataclass(frozen=True)
class DispatchOutcome:
    runtime_instance_id: str
    accepted: bool
    kind: str                  # "event" | "reset"
    state_version_after: int
    error: str | None
```

Методы запроса: `targets_for(event) -> tuple[str, ...]` (сортированный кортеж
ACTIVE-адресатов), `instance_ids() -> tuple[str, ...]`.

### 8.5. InMemoryBarSource (`runtime_orchestration/bar_source.py`) — сохранено

```python
class InMemoryBarSource:
    def __init__(self, *, instrument_id: str, execution_run_id: str,
                 stream_epoch: int = 1,
                 source: str = "in_memory_bars",
                 open_session: bool = True,
                 close_session: bool = True) -> None: ...
        # instrument_id: validate_instrument_id (H.3) — привязка (figi, ticker)
        # выполняется ВЫШЕ (InstrumentDirectory), источник работает в
        # терминах instrument_id (в события figi/ticker не входят)

    def load_bars(self, bars: Sequence[Mapping[str, Any]]) -> None
        # строгая валидация КАЖДОГО бара функцией validate_bar_payload (H.3),
        # дополнительное требование: строго возрастающие event_time (ISO-8601
        # UTC) внутри набора; пустой набор -> BarSourceError; бар не
        # «чинится» (fail-closed)

    def events(self) -> tuple[RuntimeEvent, ...]:
        """SESSION_STARTED (если open_session) + по BAR_CLOSED на каждый бар
        + SESSION_ENDED (если close_session); sequence_number = 1..N непрерывно
        ВНУТРИ данного источника (поток одного инструмента/прогона/epoch);
        event_time = время бара (из данных); payload баров — точно по схеме
        H.3; instrumentation: instrument_id/execution_run_id/stream_epoch —
        как в __init__; идентичный вызов -> побитово идентичный кортеж событий."""
```

**Запреты:** никаких чтений файлов/сети; никаких часов; никаких «поправок»
OHLC/времени. Несколько источников (по одному на инструмент) объединяются
владельцем в батч для `SequentialEventLoop.run(...)`.

## 9. ТЕСТОВЫЕ FIXTURES H.3 (CORRECTION C-4)

**База (FACT):** исполняемых торговых блоков нет — 31 блок основного каталога H.2
имеет статус SPECIFIED ONLY; для end-to-end проверок существуют ТОЛЬКО
инфраструктурные fixture-блоки H.3 (§4.8).

**Обязательные правила:**
1. End-to-end и все прочие тесты H.5 используют ТОЛЬКО fixture-каталог
   `runtime_test_blocks/data/runtime_test_fixture_catalog_v1.json`, загружаемый
   в `BlockRegistry` с ЯВНЫМ `allow_fixtures=True`.
2. Тестовый каталог НЕ смешивается с рабочим каталогом H.2: conftest H.5 НЕ
   вызывает `register_initial_catalog` (AST-проверка тестовых источников —
   сценарий 77). Рабочий каталог (31 блок) остаётся вне тестовой среды H.5
   полностью.
3. Исходный каталог из 31 блока НЕ изменяется (никаких правок файла, никаких
   promote'ов статусов).
4. Fixture-блоки НЕ объявляются торговыми стратегиями, прибыльными моделями или
   пригодными для исторического тестирования (их
   `historical_engine_compatibility` не изменяется: engines [], supported false).
5. Никакие «production-исполнители» не создаются ради прохождения тестов:
   исполнительные реализации в тестах — ровно `RUNTIME_TEST_EXECUTORS` H.3.
   Неисполнимость доказывается ИЗ обратного: fixture-блок, зарегистрированный
   в spec-реестре БЕЗ исполнителя в executive-реестре, даёт `UnsupportedBlock`
   (сценарий 26) — без привлечения 31-блочного каталога.
6. Все тесты H.5 маркируются как инфраструктурные (файл-уровневый docstring
   «ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
   NOT_A_PROFITABLE_STRATEGY» + pytest-маркер `infrastructure`).
7. Definition для end-to-end — только fixture-составы из блоков
   test_const_output / test_linear_counter / test_last_price_delta (прецедент
   H.3 h3_test_fixtures.py RUNTIME_TEST_DEFINITION; H.5 создаёт СВОЙ модуль
   fixture-данных h5_test_fixtures.py, не импортируя тестовые данные H.3-тестов
   напрямую, кроме констант каталога/исполнителей, экспортируемых пакетом
   runtime_test_blocks).
8. В инфраструктурных тестах H.5 запрещены реальные рыночные данные, сетевые
   обращения, брокерские операции и системное время.

## 10. СПИСОК ФАЙЛОВ

### 10.1. Создаваемые (код)

```
runtime_orchestration/__init__.py                 — экспорты публичного API
runtime_orchestration/errors.py                   — §6.1
runtime_orchestration/instrument_directory.py     — §6.2 (CORRECTION C-1)
runtime_orchestration/run_registry.py             — §6.3 (RunSpec+Registry, C-7)
runtime_orchestration/assembler.py                — §6.4 (CORRECTION C-1/C-3)
runtime_orchestration/lifecycle_controller.py     — §7 (CORRECTION C-3)
runtime_orchestration/dispatcher.py               — §8.4 (гейт ACTIVE, C-3)
runtime_orchestration/event_loop.py               — §8.3 (CORRECTION C-2)
runtime_orchestration/bar_source.py               — §8.5
runtime_orchestration/tests/__init__.py
runtime_orchestration/tests/conftest.py           — трёхраскладочный поиск базы H.2
                                                    (прецедент H.3 conftest) + SHA-гейт
                                                    41da2575…0871090 + FIXTURE-ONLY среда (C-4)
runtime_orchestration/tests/h5_test_fixtures.py   — детерминированные fixture-данные H.5
                                                    (бары, 2 fixture-definition, профили,
                                                    привязки InstrumentDirectory)
runtime_orchestration/tests/test_a_instrument_directory.py
runtime_orchestration/tests/test_b_run_registry.py
runtime_orchestration/tests/test_c_assembler.py
runtime_orchestration/tests/test_d_activation.py
runtime_orchestration/tests/test_e_dispatcher.py
runtime_orchestration/tests/test_f_event_loop.py
runtime_orchestration/tests/test_g_bar_source.py
runtime_orchestration/tests/test_h_end_to_end.py
runtime_orchestration/tests/test_i_determinism.py
runtime_orchestration/tests/test_j_safety_ast.py
```

### 10.2. Создаваемые (документация/отчёты)

```
runtime_orchestration/README_STAGE_H5.md
runtime_orchestration/RUNTIME_ORCHESTRATION_SPECIFICATION.md
runtime_orchestration/COMPATIBILITY_REPORT_H5.md
runtime_orchestration/SAFETY_REPORT_H5.md
runtime_orchestration/TEST_RESULTS_H5.txt            — протоколы прогонов (обе версии Python)
runtime_orchestration/PREVIOUS_STAGES_IMMUTABILITY_REPORT_H5.txt
runtime_orchestration/SHA256_MANIFEST.txt            — все файлы поставки H.5
H5_DELIVERY_REPORT.md                                — сводный отчёт этапа (в корень поставки ZIP)
```

### 10.3. Изменяемые файлы

**НИ ОДНОГО.** Этап строго аддитивен. Если потребуется изменение принятого
файла — BLOCKER, зафиксировать в отчёте, не реализовывать.

## 11. ТЕСТОВЫЕ СЦЕНАРИИ (защищаемый набор, 74)

Маркировка: каждый файл — docstring «инфраструктурный тест Stage H.5…» и
pytest-маркер `infrastructure` (§9.6).

**A. InstrumentDirectory (test_a, сценарии 1-8):**
1. bind + require_instrument_id + require_instrument_ref: двусторонний
   roundtrip; bindings() — deep-frozen снимок (мутация → TypeError).
2. Незнакомая пара (figi, ticker) → InstrumentIdentityError.
3. Незнакомый instrument_id (обратный поиск) → InstrumentIdentityError.
4. Повторная привязка (figi, ticker) к ДРУГОМУ instrument_id →
   InstrumentIdentityError; состояние каталога не изменилось.
5. Привязка instrument_id, уже занятого другой парой → InstrumentIdentityError.
6. Идентичная повторная привязка — идемпотентный no-op (снимок не изменился).
7. instrument_id, не удовлетворяющий ID_PATTERN (в т.ч. строка FIGI/ticker вида
   "BBG000BL9H11" / "SBER") → InstrumentIdentityError (используется ПРИНЯТАЯ
   validate_instrument_id H.3).
8. Пустой/слишком длинный figi или ticker → InstrumentIdentityError.

**B. RunRegistry (test_b, сценарии 9-17):**
9. Регистрация/require/has; snapshot read-only (мутация → TypeError).
10. Дубликат execution_run_id (разные хеши) → RunIdentityError.
11. Неизвестный run → RunNotFoundError.
12. run_spec_sha256 детерминирован и не зависит от created_at_utc.
13. Изменение любого хеш-поля меняет run_spec_sha256.
14. Невалидный execution_run_id (не snake_case) → RunIdentityError.
15. write-once дамп в каталог + перезагрузка require-полями; повторный дамп в
    тот же каталог → PersistenceError.
16. Присоединение: регистрация RunSpec, затем «сборка под тот же run с
    идентичными хешами» (уровень реестра: повторная передача идентичного spec)
    — не создаёт вторую запись (idempotent attach, CORRECTION C-7).
17. Конфликт присоединения: тот же execution_run_id с любым отличающимся
    хеш-полем → RunIdentityError.

**C. Assembler (test_c, сценарии 18-31):**
18. Полная сборка по явному пути (strategy_id+profile_id+profile_version):
    instance.lifecycle_status == INITIALIZED; RunSpec зарегистрирован; все 5
    хешей RunSpec == фактическим хешам артефактов (definition_sha256(),
    validated.profile_hash, validated.config_hash, passport.passport_sha256,
    catalog_sha256()).
19. Частичная явность (два из трёх идентификаторов) → AssemblyError.
20. Сборка через ActiveSelection (INSTRUMENT-запись): current_for_instrument
    вызывается ровно с (figi, ticker); профиль/стратегия взяты из записи
    выбора; AssemblyResult.selection содержит запись; instrument_id — из
    InstrumentDirectory (не из строки запроса).
21. Сборка через GLOBAL-выбор (нет INSTRUMENT-записи): приоритет
    «INSTRUMENT→GLOBAL» реализован контрактом H.2 (внутри
    current_for_instrument); сборщик отдельных вызовов current_global() не
    выполняет (AST-сценарий 70).
22. Отсутствие какого-либо выбора → NoActiveSelectionError (проброс, не обёртка).
23. Неизвестная стратегия/профиль/версия → AssemblyError (обёртка ошибок
    хранилищ с сохранением причины).
24. Запись выбора с несогласованными hash-полями (подменённая profile_hash/
    config_hash в SelectionRecord) → AssemblyError (защита глубины §6.4.5).
25. build_passport невозможен (definition ссылается на блок, отсутствующий в
    spec-реестре) → AssemblyError (причина RegistryError сохранена).
26. Нецелевая fixture-запись: блок зарегистрирован в spec-реестре, но его
    исполнитель НЕ зарегистрирован в executive-реестре → UnsupportedBlock
    (проброс H.3) — без привлечения 31-блочного каталога (CORRECTION C-4).
27. Конфигурация, несовместимая с definition (значение вне диапазона Stage A) →
    AssemblyError (обёртка ProfileError; полный validate_profile в момент
    сборки).
28. Конфликт execution_run_id: явный повтор под другим составом хешей →
    RunIdentityError (смежен с 17, на уровне сборщика).
29. Повторная сборка того же (definition, profile, instrument, run) →
    InvalidRuntimeIdentity (проброс H.3: уникальность identity-ключа).
30. 2 инструмента × 2 прогона → 4 экземпляра с уникальными identity-ключами,
    РОВНО 2 RunSpec (по одному на прогон; оба экземпляра каждого прогона
    присоединены к своему RunSpec) — CORRECTION C-7.
31. Сборщик не мутирует входные артефакты (deep-freeze проверка definition/
    profile/выбора до и после); сборщик возвращает INITIALIZED, а не ACTIVE
    (start() вне сборщика).

**D. Активация / RuntimeLifecycleController (test_d, сценарии 32-39):**
32. activate() на INITIALIZED → ACTIVE; ActivationResult (from="INITIALIZED",
    to="ACTIVE").
33. Экземпляр после assemble() НЕ активирован (INITIALIZED) — автоматической
    активации нет.
34. activate() на CREATED → InvalidLifecycleTransition (проброс H.3); статус
    остался CREATED.
35. Повторная активация ACTIVE-экземпляра → InvalidLifecycleTransition.
36. activate() на PAUSED → InvalidLifecycleTransition (resume() — отдельный
    принятый переход H.3, контроллер его не подменяет).
37. Неудачная активация не оставляет «частично активированного» экземпляра:
    статус и состояние до/после отказа идентичны.
38. Событие, адресованное экземпляру в INITIALIZED (совпадение
    instrument/run): диспетчер исключает не-ACTIVE адресатов → DispatchError
    (нет ACTIVE-адресата); состояние экземпляра не изменилось.
39. Полная цепочка SELECTED→BUILT→INITIALIZED→ACTIVE→EVENT PROCESSING: один
    сквозной сценарий фиксирует статусы после каждого шага.

**E. Dispatcher (test_e, сценарии 40-46):**
40. Доставка к единственному ACTIVE-адресату; outcome.accepted == True;
    state_version_after == 2 (после первого события); kind == "event".
41. Неразрешённый адресат (чужой instrument/run) → DispatchError с event_id в
    сообщении; событие не потеряно молча.
42. События run_a не доставляются экземпляру run_b и наоборот (по одному вызову
    dispatch на каждое событие — «диспетчер не broadcasting»).
43. Два экземпляра с одинаковым (instrument, run) и РАЗНЫМИ definition/profile
    (легально по H.3) → AmbiguousDispatchError при dispatch (конструирование
    такого конфликта — через assemble двух разных fixture-definition под один
    run/instrument; тест доказывает отказ).
44. Отказ process_event (например DuplicateEvent) → DispatchOutcome(failed) с
    текстом ошибки; состояние экземпляра не изменилось.
45. Конструирование диспетчера: ключ != runtime_instance_id или не-
    RuntimeInstance значение → OrchestrationStateError.
46. targets_for/instance_ids возвращают сортированные кортежи; гейт ACTIVE
    отражён в targets_for (не-ACTIVE не входят).

**F. SequentialEventLoop (test_f, сценарии 47-55):**
47. Несколько инструментов × несколько экземпляров: батч доставлен полностью;
    processed_count == len(батч); у каждого экземпляра только его события.
48. Формальный порядок: батч с перемешанными временем/инструментами —
    фактический порядок обработки == сортировка K(e) (проверка по
    state_version_after/trace).
49. Два события с одинаковым event_time (разные инструменты) → детерминированный
    порядок по цепочке tie-break; повтор с обратным порядком входа даёт тот же
    результат (сценарий 51 усиливает).
50. Равные метки внутри одного потока (MARKET_DATA_UPDATE и BAR_CLOSED с одной
    event_time) → оба приняты, порядок по sequence_number (легальность равенства
    времени — контракт H.3).
51. Независимость от порядка поступления: N перестановок одного батча →
    идентичные per-instance state_sha256 и execution_trace.
52. Дубли в батче → первый принят, второй → DispatchOutcome(failed) с
    DuplicateEvent; состояние не изменилось.
53. Разрыв sequence (устаревшее/пропущенное) → OutOfOrderEvent → failed;
    батч продолжается; последующие события потока отказывают детерминированно.
54. RESET_REQUESTED в потоке: принят в общем порядке сортировки; после сброса
    epoch+1 и курсор с 1; события старого потока → OutOfOrderEvent; события
    нового потока принимаются (включая sequence 1 после sequence N).
55. Ошибка одного экземпляра (принудительный отказ через недоставимое/битое
    событие этого экземпляра) не меняет state_sha256/trace остальных
    экземпляров относительно их solo-прогонов; пустой батч →
    OrchestrationStateError.

**G. BarSource (test_g, сценарии 56-62):**
56. Канонический набор 5 баров → ровно 7 событий (SESSION_STARTED + 5
    BAR_CLOSED + SESSION_ENDED), sequence 1..7, instrumentation корректен.
57. Побитовая повторяемость events().
58. Бар с нарушенной OHLC-геометрией → BarSourceError.
59. Немонотонное время баров → BarSourceError.
60. Пустой набор → BarSourceError.
61. open_session=False/close_session=False убирают SESSION-события.
62. События проходят валидацию RuntimeEvent.from_mapping (совместимость со
    схемой H.3 — все 9 полей); отрицательный volume → BarSourceError (бар не
    «чинится»).

**H. End-to-end (test_h, сценарии 63-64):**
63. Сквозной прогон: 2 инструмента (привязки каталога, например figi_a/ticker_a
    → "sber", figi_b/ticker_b → "gazp") × 2 прогона; сборка через выбор/
    явный путь; ЯВНАЯ активация обоих; 2 независимых bar-набора; единый батч →
    SequentialEventLoop → у обоих экземпляров: lifecycle ACTIVE,
    state_version == N+1, trace длины N+2 (только event-записи; init-записей
    нет — журнал не очищается initialize()), block_outputs соответствуют
    fixture-блокам.
64. Snapshot→restore roundtrip: snapshot обоих экземпляров до dispatch;
    restore в заранее подготовленные копии (CREATED→initialize→INITIALIZED);
    restore НЕ активирует (статус INITIALIZED — контракт H.3) → ЯВНАЯ
    активация → продолжение dispatch — идентичные результаты (инвариант
    «восстановление для правильной пары» + явная активация после restore).

**I. Детерминизм (test_i, сценарии 65-68):**
65. Повторное выполнение ОДНОГО И ТОГО ЖЕ набора входных событий с одинаковыми
    исходными состояниями даёт побитово идентичный результат: порядок
    обработки, runtime states, execution traces, итоговые state_sha256.
66. Interleaved == solo: per-instance результат при совместном прогоне в одном
    батче == результат solo-прогона того же экземпляра (прецедент H.3
    test_g_determinism, поднят на уровень оркестрации).
67. С детерминированными генераторами id (SequentialIdGenerator для
    runtime_instance_id; последовательный генератор run id) повторный полный
    конвейер даёт идентичные идентификаторы и идентичные дампы RunSpec
    (run_spec_sha256 без created_at_utc).
68. Инфраструктурная чистота: в тестах H.5 нет реальных рыночных данных/сети/
    брокера/системного времени (структурная проверка среды + сценарии 70-73).

**J. Safety AST (test_j, сценарии 69-74):**
69. AST-скан `runtime_orchestration/`: запрещены импорты
    сети/процессов/брокера/pandas/numpy/threading/asyncio, вызовы
    open/eval/exec/system/popen/environ, FORCE_TRADE-токен (образец — H.3
    test_h_safety).
70. Отсутствие дублирования контрактов: ни один класс/функция H.2/H.3 не
    переопределён в новом пакете (AST по образцу
    test_no_duplicate_contract_classes_in_h3_sources); assembler не содержит
    вызовов `current_global` (приоритет «INSTRUMENT→GLOBAL» — принятый
    контракт внутри current_for_instrument).
71. Единственная точка datetime.now (если используется) — функция метаданных
    RunRegistry; в assembler/dispatcher/event_loop/lifecycle_controller/
    instrument_directory/bar_source — ноль вхождений.
72. Исполнительная цепочка не содержит ордерных символов (order/sell/buy/
    position в API — запрет по образцу test_h_safety H.3).
73. Сборщик/диспетчер/цикл не содержат вызовов start() вне
    lifecycle_controller.py (AST: `\.start\(` встречается только в
    lifecycle_controller.py и тестах) — CORRECTION C-3 enforcement.
74. Тестовые источники runtime_orchestration/tests/ не содержат
    register_initial_catalog (fixture-only среда, CORRECTION C-4 enforcement).

## 12. ACCEPTANCE CRITERIA

1. Все 74 сценария §11 зелёные (артефакт TEST_RESULTS_H5.txt с полными
   протоколами; пометка «инфраструктурные» на каждом файле).
2. Прогон регрессии без изменений: H.2 = 159 passed + 1 skipped; H.3 = 150
   passed (пути запуска — TEST_RUN_INSTRUCTIONS.md H.3).
3. Прогоны выполняются на **обоих** Python: 3.11.6 и 3.12.16 (минимум 3.12.16 +
   второй по доступности; недоступность версии фиксируется в отчёте честно).
4. `git status` исходного репозитория чист; SHA-256 всех файлов candidate/ +
   H.2 + H.3 совпадают с манифестами поставки (отчёт
   PREVIOUS_STAGES_IMMUTABILITY_REPORT_H5.txt: 0 расхождений).
5. SHA-256 якорей не изменились: strategy_api.py `94330280…`,
   strategy_definitions/model.py `41da2575…`.
6. Ни один принятый файл не изменён и не удалён; новые файлы — только из §10.
7. Все наружные структуры нового пакета deep-frozen; write-once соблюдён;
   fail-closed проверен негативными тестами (каждый класс ошибок §6.1 покрыт
   хотя бы одним отказом).
8. Fixture-политика §9 соблюдена и защищена тестами (сценарии 26, 68, 74);
   смешения с 31-блочным каталогом нет.
9. README_STAGE_H5.md фиксирует: назначение, границы (что сознательно НЕ
   сделано), таблицу «контракт → источник», политику идентификации инструмента
   (§5), формальное правило сортировки (§8.2) с обоснованием tie-break,
   lifecycle orchestration (§7) и совместимость с коллизией нумерации (§14).

## 13. SHA-256 / РЕГРЕССИЯ / ПОСТАВКА

- **SHA-256:** манифест всех новых файлов (пути относительно корня поставки);
  контроль неизменности базы — полный diff-список с 0 расхождений (как в
  PREVIOUS_STAGES_IMMUTABILITY_REPORT.txt H.3).
- **Regression requirements:** H.2 (159+1), H.3 (150) — неизменные результаты;
  новый suite — зелёный; никаких «известных падений» не допускается.
- **Формат поставки:** ОДИН ZIP в чат: папка
  `SAMSUNG_V4_STAGE_H5_RUNTIME_ORCHESTRATION/` с новым пакетом + все отчёты;
  GitHub не загружать, коммиты не создавать, исходный репозиторий не изменять.
- **Отчёт об изменениях:** список созданных файлов + подтверждение «0
  изменённых/удалённых принятых файлов» + протоколы обеих версий Python.

## 14. НУМЕРАЦИЯ ЭТАПОВ (обязательная фиксация, CORRECTION C-5)

**FACT (аудит H.4):** в принятых документах H.2 зарезервированы имена «H.4 =
Research Identity v2» (HISTORICAL_COMPATIBILITY.md:44-45,
H2_IMPLEMENTATION_REPORT.md:68-69), «H.5 = Decision Engine»
(strategy_definitions/validate.py:137; STRATEGY_DEFINITION_SCHEMA.md:96),
«H.10 = Exit Engine (EG-1)» (H2_IMPLEMENTATION_REPORT.md:71).

**Фиксация настоящей редакции:**
1. **H.5 означает RUNTIME ASSEMBLY & EVENT ORCHESTRATION** — этап, определённый
   настоящим ТЗ.
2. Прежние упоминания «H.5» в старых документах (validate.py:137,
   STRATEGY_DEFINITION_SCHEMA.md:96) относятся к ДРУГОЙ, старой версии
   дорожной карты и означают исполнение entry/exit-логики (Decision Engine).
   Они не переименовываются и не переписываются (база принята и заморожена);
   они фиксируются как устаревшая нумерация.
3. Decision Engine будет рассмотрен в последующей дорожной карте (в линейке
   H.4-аудита — H.6) и **не входит в эту поставку**.
4. Реестр линейки (утверждается владельцем; Proposal H.4 RECOMMENDATION §7):
   H.5 = Runtime Assembly & Event Orchestration (настоящее ТЗ); H.6 = Decision
   Engine («H.5» старых доков); H.7 = Market Data; H.8 = Portfolio/Risk;
   H.9 = Execution; H.10 = Exit Engine/позиционное сопровождение.

## 15. ПОСЛЕДОВАТЕЛЬНОСТЬ РЕАЛИЗАЦИИ (рекомендуемая)

1. errors.py + instrument_directory.py + тесты A.
2. run_registry.py + тесты B (включая семантику присоединения C-7).
3. assembler.py + тесты C (сначала явный путь, затем ActiveSelection-путь,
   затем защита глубины записи выбора).
4. lifecycle_controller.py + тесты D (запрет автоактивации — фиксируется
   AST-сценарием 73 сразу).
5. bar_source.py + тесты G.
6. dispatcher.py + тесты E.
7. event_loop.py + тесты F (сортировка, tie-break, дубли/устаревшие/сброс,
   изоляция).
8. End-to-end H + детерминизм I.
9. AST-безопасность J.
10. Документация + манифесты + отчёты; полная регрессия + неизменность базы +
    упаковка ZIP.
