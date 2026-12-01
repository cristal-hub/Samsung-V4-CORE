# SAMSUNG V4 — STAGE H.5 (CORRECTED, FINAL)
# RUNTIME ASSEMBLY & EVENT ORCHESTRATION
## Исправленное техническое задание для исполнителя (редакция 4, FINAL)

**Дата документа:** 2026-12-01.
**Статус:** финальная редакция ТЗ H.5. Редакция 4 ЗАМЕНЯЕТ редакцию 3
(`H5_RUNTIME_ASSEMBLY_TZ_CORRECTED_FINAL.md` поставки
Samsung_V4_H5_RESET_ORCHESTRATION_CORRECTION) целиком; редакция 3 заменяла
редакцию 2 (`H5_RUNTIME_ASSEMBLY_TZ_CORRECTED.md`), а редакция 2 — исходное ТЗ
(H4_NEXT_STAGE_TZ.md из поставки SAMSUNG_V4_STAGE_H4_ARCHITECTURE_AUDIT).
Редакция 3 устранила противоречие между §8.2–8.3 редакции 2 и фактическим
lifecycle-контрактом принятого H.3 (обработка RESET_REQUESTED; серия R —
`H5_RESET_ORCHESTRATION_CORRECTION.md`, сводка —
`H5_CORRECTION_REPORT_RESET.md`). Редакция 4 добавляет ТРЕТЬЮ адресную
коррекцию (серия T): T-1 — детерминированный алгоритм обработки нескольких
потоков (§8.2 переработан: детерминированное слияние потоков вместо глобальной
сортировки), T-2 — закрепление точки преобразования `AmbiguousDispatchError`
в per-event исход `AMBIGUOUS_TARGET` (§8.3/§8.4/§8.6.4/§8.6.5), T-2.1 —
фиксация ОБЯЗАТЕЛЬНОГО порядка перехвата исключений доставки (§8.3 шаг 3):
специальная ветка `AmbiguousDispatchError` обрабатывается РАНЬШЕ общей ветки
`DispatchError` — иначе общий обработчик перехватил бы подкласс первым
(`AmbiguousDispatchError` — подкласс `DispatchError`, §6.1). Адресное
описание третьей коррекции и её дополнения T-2.1 —
`H5_THIRD_CORRECTION_REPORT.md`; трассировка
требований в реальные контракты кода —
`H5_H3_RESET_LIFECYCLE_TRACEABILITY.md` (RESET-цепочка §1-6 сохранена без
изменений, дополнена §7 — ordering/error-handling).
**Тип задачи (этапа H.5):** реализация (ZIP-поставка). **GitHub не трогать:
никаких коммитов/веток/загрузок.**

**База (все якоря проверены аудитом H.4, повторно сверены при подготовке
редакции 2 и ТРЕТИЙ раз — при подготовке настоящей редакции; код H.2/H.3 между
этими сверками не изменялся):**

| Якорь | Значение |
|---|---|
| Репозиторий | `cristal-hub/Samsung-V4-CORE`, ветка `main` |
| Commit CORE (код) | `7f69fbac6c0dc6b762716010beb955f0f450b92e` («Initial commit», 2026-11-30) |
| Commit CORE (HEAD на момент редакции 3) | `c3995ba1c9cfac22d19a65fa741904d20d5b36e1` (upload документации редакции 3; код не затрагивал) |
| Commit CORE (текущий HEAD на момент редакции 4) | `0ed7427a231a9ca85e83eb4166b644a04583b0c6` (upload документации редакции 3 в репозиторий; код не затрагивал) |
| Исторический коммит интеграции H.2 | `4df57c1b0e5f3d2f126aa4f35f2826d93f0153bb` (ссылка на историю; в CORE пакеты сверяются манифестами) |
| Исторический коммит финальной коррекции H.3 | `e85f40e26d79da3e1c3f62de5de82148956c9f74` (ссылка на историю) |
| SHA-256 `candidate/strategy_api.py` (Stage A) | `94330280e6c64c84aad8c75f1c4bd2099624b8b477e4e7682646ad266b33d3ee` |
| SHA-256 `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/strategy_definitions/model.py` (гейт H.2.1.1) | `41da257508c9867862f36947e54f93f9d095202a768cd3250cb3222020871090` |
| Регрессионный чекпоинт | H.2 = 159 passed + 1 skipped; H.3 = 150 passed (повторно подтверждён при подготовке редакции 3) |
| Исполняемая верификация RESET-цепочки | 28/28 проверок на реальном коде H.3 (см. `H5_CORRECTION_REPORT_RESET.md` §5; повторно не опровергнута редакцией 4 — код H.3 не менялся, HEAD-различие только документационное) |

**Самодостаточность:** исполнитель получает (а) ссылку на репозиторий, (б) принятую
базу H.2/H.3, (в) настоящий документ — и этого достаточно. Восстанавливать контекст
предыдущих чатов не требуется: все используемые контракты приведены в разделе 4
с точными координатами «файл:строка».

**Что изменилось в редакции 4 относительно редакции 3 (серия T, адресно):**
только §1 (формулировка), §6.1 (атрибут reason ошибок доставки), §8.1 (схема),
§8.2 (ПЕРЕРАБОТАН: алгоритм слияния потоков T-1), §8.3 (перехват ошибок
доставки — T-2), §8.4 (контракт raise диспетчера — T-2), §8.6.4 (строка
AMBIGUOUS_TARGET — T-2), §8.6.5 (+запрет произвольного выбора адресата),
§10.1 (+test_k), §11 (74 → 84: новая группа K, сценарии 75-84), §12
(критерий 11), §15 (формулировка шага 7), Приложение А (реестр серии T).
**Дополнение редакции 4 — MICRO-CORRECTION T-2.1 (адресное; ни одного
принятого решения не меняет):** §8.3 шаг 3 — зафиксирован ОБЯЗАТЕЛЬНЫЙ
порядок перехвата исключений доставки: специальная ветка
`AmbiguousDispatchError` — ПЕРВОЙ (РОВНО один исход `AMBIGUOUS_TARGET`),
общая ветка `DispatchError` — ЗАТЕМ (`NO_INSTANCE_FOR_KEY`/`NO_ACTIVE_TARGET`),
с иллюстрацией порядка; причина: `AmbiguousDispatchError` — подкласс
`DispatchError` (§6.1), общий обработчик «первым» сделал бы специальную
ветку недостижимой; §11 сценарий 84 — расширен статическими проверками
(e)-(f); §12.11 — дополнен пунктом (f); Приложение А — реестр (+T-2.1).
Все решения редакции 3 (серия R: RESET-цепочка, Политика R-1, словарь
reason_code, P-1…P-8, запреты §8.6.5) сохранены БЕЗ изменений. Код H.2/H.3
не затронут. Алгоритм T-1 (§8.2) и решение T-2 T-2.1 не изменены.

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
NO AUTOMATIC LIFECYCLE TRANSITIONS (сборка не активирует; диспетчер/цикл
  не выполняют initialize()/start()/reset() — §7, §8.6)
NO EVENT BUFFERING BETWEEN BATCHES (никакой скрытой очереди событий — §8.6.3)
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
доставка событий → изолированное исполнение → (RESET_REQUESTED) → RESET
→ ЯВНАЯ повторная инициализация → ЯВНАЯ повторная активация → продолжение
→ trace/snapshot
```

— не изменив ни одного принятого файла и не дублировав ни одного принятого
контракта. Ни один экземпляр не активируется автоматически; после RESET_REQUESTED
экземпляр НЕ адресуем диспетчером до явной повторной инициализации и явной
повторной активации («автоматического продолжения» после сброса НЕ существует);
события обрабатываются единым последовательным детерминированным циклом; порядок
обработки определён формальным алгоритмом детерминированного слияния потоков
(§8.2, CORRECTION T-1), а не порядком поступления событий; порядок внутри
каждого потока совпадает с порядком `sequence_number` этого потока ВСЕГДА
(независимо от согласованности меток времени).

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
4. **RuntimeLifecycleController** — явный слой активации: единственное место,
   где выполняется `start()`; единственное место оркестрации, где выполняется
   `initialize()` повторной инициализации после RESET (CORRECTION C-3; расширено
   R-5, §7).
5. **EventDispatcher** — детерминированная маршрутизация RuntimeEvent к
   экземплярам по `(instrument_id, execution_run_id)` с гейтом ACTIVE и явной
   фиксацией причин отказа доставки (сохранено + усилено, CORRECTION C-3;
   уточнено R-4/R-6, §8.4/§8.6).
6. **SequentialEventLoop** — единый последовательный event loop для нескольких
   инструментов и экземпляров с формальным алгоритмом детерминированного
   слияния потоков (§8.2, T-1: sequence-порядок внутри потока — всегда;
   детерминированный межпоточный порядок) и явно
   определённой политикой недоставляемых событий (CORRECTION C-2; уточнено
   R-1/R-3, §8.3/§8.6).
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
- Любой механизм удержания/буферизации событий МЕЖДУ пакетами (скрытая очередь) —
  отклонён политикой R-1 (§8.6.3); повторная поставка отклонённых событий —
  решение владельца, не цикла.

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
   RESET или отказ одного экземпляра не сбрасывает и не останавливает остальные
   экземпляры (§8.6.2, свойство P-5).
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
(commit `7f69fba…`; повторная сверка при подготовке редакций 2 и 3 дала
идентичные результаты); координаты — «файл:строка». Запрещается «угадывать»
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
# manager.py:263-265 — изолированный сброс ОДНОГО экземпляра по явному запросу
# владельца (остальные не затрагиваются; используется ТОЛЬКО владельцем, не
# диспетчером/циклом — §8.6.5)
RuntimeManager.reset_instance(runtime_instance_id: str) -> None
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

### 4.4. H.3 — жизненный цикл (CORRECTION C-3 и R-5 опираются на существующую модель)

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

**RESET — самостоятельный статус (lifecycle.py:27-33, FACT):** «сброшен, ожидает
повторной инициализации», а НЕ синоним INITIALIZED. Из RESET существует РОВНО ОДИН
выход — `initialize()` (пара `(RESET, initialize)` — lifecycle.py:113). Активация
из RESET невозможна: пары `(RESET, start)` в таблице переходов НЕ существует —
`start()` из RESET отклоняется `InvalidLifecycleTransition`.

`process_event` допустим ТОЛЬКО в ACTIVE (instance.py:405-409), и проверка статуса
— ПЕРВАЯ из десяти проверок (срабатывает РАНЬШЕ epoch-гейта №6: событие
новой/старой эпохи, доставленное экземпляру не в ACTIVE, отклоняется
`InvalidLifecycleTransition`, а не `OutOfOrderEvent`). Переходы атомарны:
`start()` либо переводит статус, либо вызывает исключение — «частично
активированный» экземпляр невозможен (CORRECTION C-3 использует эту гарантию;
R-5 опирается на неё же).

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
отклоняются по stream_epoch (когда событие ДОСТИГЛО H.3 — см. §8.6);
`initialize()` из RESET сохраняет увеличенный epoch. **Переход ACTIVE→RESET
выполняется ВНУТРИ `process_event` (instance.py:582, запись в trace с
`trigger: "event"` — instance.py:583-590); сразу после возврата
`EventProcessingResult(kind="reset")` экземпляр уже в статусе RESET и НЕ
адресуем диспетчером до явной цепочки `initialize()` + `start()` (§8.6.1).
«Автоматического продолжения» обработки событий после RESET_REQUESTED не
существует ни в H.3, ни в H.5.**

**EventProcessingResult (instance.py:112-124):** kind ("event"|"reset"), event_id,
event_type, sequence_number, state_version_after, stream_epoch, block_outputs.

### 4.7. H.3 — состояние, snapshot, trace

```python
# state.py:108-141 — RuntimeState (frozen): state_version, events_processed,
#   last_event, session_open, last_price, last_bar, block_states,
#   processed_event_ids, event_stream_epoch; payload() НЕ содержит
#   runtime_instance_id (случайный id не влияет на вычисление)
# state.py:221-244 — with_reset: event_stream_epoch = prev+1; events_processed = 0;
#   last_event = None; processed_event_ids очищен (курсор нового потока с 1)
# state.py:101-102 — runtime_state_v2 / runtime_snapshot_v2 (v1 отклоняется)
# instance.py:674,688
instance.snapshot() -> Mapping; instance.restore_snapshot(envelope) -> int
#   restore ТОЛЬКО в заранее подготовленный INITIALIZED (RESTORE_TARGET_STATUS,
#   lifecycle.py:155); источники INITIALIZED/ACTIVE/PAUSED (lifecycle.py:158-162);
#   FAILED/COMPLETED/RESET/CREATED — контролируемый отказ; restore НИКОГДА
#   не меняет lifecycle_status; после restore активация — явным start()
# instance.py:756-788 — append-only execution_trace (deep-freeze; reset-записи
#   В КОНЕЦ; initialize()/restore журнал не очищают); instance.execution_trace()
# instance.state_payload() / instance.state_sha256() — read-only диагностика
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
   `InMemoryBarSource`, `EventDispatcher`, алгоритме слияния потоков
   `SequentialEventLoop` (§8.2, T-1),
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
  НЕСЁТ МАШИНОЧИТАЕМУЮ ПРИЧИНУ — атрибут `reason: str` со значением из
  закрытого словаря §8.6.4 (`"NO_INSTANCE_FOR_KEY"` — ни одного экземпляра
  с ключом (instrument_id, execution_run_id); `"NO_ACTIVE_TARGET"` —
  экземпляры найдены, но ни один не в ACTIVE); преобразуется циклом в
  per-event исход (§8.3, CORRECTION T-2);
- `AmbiguousDispatchError(DispatchError)` — несколько ACTIVE-экземпляров под
  один ключ (instrument_id, execution_run_id) без явного выбора; атрибут
  `reason == "AMBIGUOUS_TARGET"`; сообщение обязано содержать event_id и
  ОТСОРТИРОВАННЫЙ кортеж runtime_instance_id всех кандидатов; диспетчер НЕ
  выбирает адресата и НЕ формирует исход — исключение преобразуется циклом
  в ровно один per-event исход `AMBIGUOUS_TARGET` (§8.3/§8.6.4, CORRECTION
  T-2);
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
           решение отдельного слоя, §7). Сборщик выполняет initialize()
           ТОЛЬКО на свежесозданном CREATED-экземпляре (шаг 7 данной сборки);
           повторная инициализация RESET-экземпляра сборщиком НЕ выполняется
           никогда (R-5: это функция RuntimeLifecycleController.reinitialize,
           §7)."""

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
дальше `initialize()` на СВОЁМ свежесозданном экземпляре (никаких initialize()
на чужих/существующих экземплярах, никаких start()), НЕ выполняет
`current_global()` напрямую (приоритет разрешения — контракт H.2 внутри
`current_for_instrument`), НЕ конструирует `instrument_id` из строк figi/ticker.

## 7. ЯВНАЯ АКТИВАЦИЯ, ПОВТОРНАЯ ИНИЦИАЛИЗАЦИЯ И LIFECYCLE ORCHESTRATION (CORRECTION C-3; расширено CORRECTION R-5)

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

**Цикл сброса (CORRECTION R-5; фактический lifecycle-контракт H.3):**

```
                       RESET_REQUESTED (событие СТАРОГО потока,
                       обрабатывается В ОБЩЕМ порядке слияния §8.2, T-1)
                                    │
                                    ▼  H.3 process_event: сброс состояния,
                                       epoch+1, курсор с 1 (instance.py:543-599)
   EVENT PROCESSING ◄──────────  ACTIVE ──►  RESET ──►  INITIALIZED ──►  ACTIVE
   (новая эпоха,                     │          │            │             │
   sequence_number                  событие    reinitialize() activate()   события
   начинается с 1)                  только     (ТОЛЬКО Lifecycle-          новой эпохи
                                    в ACTIVE   Controller,                 seq=1..M
                                               §7.1)
```

- **SELECTED → BUILT**: сборщик разрешил выбор/явные идентификаторы, H.3
  `create_instance` прошёл все 5 проверок; статус экземпляра — CREATED.
- **BUILT → INITIALIZED**: сборщик выполняет `initialize()` (последний шаг
  сборки). Экземпляр ГОТОВ, но НЕ АКТИВЕН.
- **INITIALIZED → STARTED/ACTIVE**: выполняется ТОЛЬКО явным вызовом
  `RuntimeLifecycleController.activate(...)`. Сборщик не активирует никогда
  (тест 32/33).
- **EVENT PROCESSING**: диспетчер доставляет события ТОЛЬКО экземплярам в ACTIVE
  (гейт адресуемости, §8.4).
- **ACTIVE → RESET** (R-5): выполняется ТОЛЬКО обработкой события
  `RESET_REQUESTED` внутри H.3 `process_event` (instance.py:582) или явным
  `reset()`/`reset_instance()` владельца через принятый API H.3. Диспетчер,
  цикл и сборщик переходов в RESET НЕ выполняют никогда (§8.6.5).
- **RESET → INITIALIZED** (R-5): выполняется ТОЛЬКО явным вызовом
  `RuntimeLifecycleController.reinitialize(...)` (или прямым `initialize()`
  владельцем). Никакой компонент оркестрации не выполняет его скрыто.
- **INITIALIZED → ACTIVE после сброса** (R-5): ТОЛЬКО явным
  `RuntimeLifecycleController.activate(...)`. Пары `(RESET, start)` в таблице
  переходов H.3 НЕ существует — активация из RESET невозможна по построению
  (lifecycle.py:111-127); «автоматического продолжения» после RESET не
  существует.

```python
# runtime_orchestration/lifecycle_controller.py — CORRECTION C-3 + R-5
@dataclass(frozen=True)
class ActivationResult:
    runtime_instance_id: str
    from_status: str            # "INITIALIZED"
    to_status: str              # "ACTIVE"

@dataclass(frozen=True)
class ReinitializeResult:
    runtime_instance_id: str
    from_status: str            # "RESET"
    to_status: str              # "INITIALIZED"
    state_version_after: int    # состояние пересоздано: +1 (instance.py:307-309)
    stream_epoch_after: int     # СОХРАНЁН увеличенный при сбросе epoch
                                # (instance.py:310-311, H.3.1)

class RuntimeLifecycleController:
    """Единственное место orchestration, где выполняются start() (активация)
    и initialize() повторной инициализации после RESET (R-5)."""
    def activate(self, instance: RuntimeInstance) -> ActivationResult:
        """Предусловие (публичное свойство): lifecycle_status == INITIALIZED;
        затем instance.start() (атомарный переход H.3 INITIALIZED->ACTIVE).
        Ошибки H.3 InvalidLifecycleTransition ПРОБРАСЫВАЮТСЯ без обёртки:
        активация CREATED/PAUSED/FAILED/RESET, повторная активация ACTIVE —
        контролируемый отказ, состояние и статус экземпляра не изменяются
        (атомарность перехода H.3), «частично активированных» экземпляров
        не существует."""

    def reinitialize(self, instance: RuntimeInstance) -> ReinitializeResult:
        """Явная повторная инициализация сброшенного экземпляра (R-5,
        единственный документированный путь RESET -> INITIALIZED в
        orchestration; сам переход выполняет ПРИНЯТЫЙ H.3 API
        instance.initialize() — lifecycle.py:113, instance.py:285-324).
        Предусловие (публичное свойство): lifecycle_status == RESET;
        затем instance.initialize(). Ошибки H.3 InvalidLifecycleTransition
        ПРОБРАСЫВАЮТСЯ без обёртки: reinitialize CREATED/INITIALIZED/ACTIVE/
        PAUSED/COMPLETED/FAILED — контролируемый отказ, состояние и статус
        не изменяются. H.3-семантика initialize() из RESET (FACT):
        состояние создаётся ЗАНОВО, state_version продолжается монотонно
        (+1), event_stream_epoch СОХРАНЯЕТСЯ (он уже увеличен выполненным
        сбросом), курсор последовательности нового потока ожидает первое
        событие с sequence_number == 1. Контроллер НЕ выполняет start() в
        составе reinitialize: активация — ВСЕГДА отдельное явное решение
        (шаг activate)."""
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
   (гейт диспетчера, §8.4).
7. Ошибки создания/инициализации/активации имеют определённый результат
   (проброс H.3-ошибок) и не оставляют частично активированных экземпляров.
8. Переактивация после PAUSED выполняется через принятый H.3-переход
   `resume()`/явный `start()` владельцем — H.5 не добавляет собственных
   переходов.
9. **(R-5)** Повторная инициализация после RESET выполняется явным
   `RuntimeLifecycleController.reinitialize` (или прямым H.3-вызовом
   `initialize()` владельцем); возврат в ACTIVE — ТОЛЬКО отдельным явным
   `activate()`. Комбинированных «reinit+start» операций НЕ существует.
10. **(R-5)** Ни EventDispatcher, ни SequentialEventLoop, ни RuntimeAssembler
    не вызывают `initialize()`, `start()`, `reset()`, `pause()`, `resume()`,
    `complete()`, `fail()` на экземплярах (AST-сценарий 73: `\.start\(` —
    только lifecycle_controller.py и тесты; `\.initialize\(` — только
    assembler.py, lifecycle_controller.py и тесты; `\.reset\(` — ноль
    вхождений в нетестовом коде пакета).
11. **(R-5)** Полный цикл после RESET: `RESET → reinitialize() → INITIALIZED →
    activate() → ACTIVE` — оба перехода раздельные, явные, на реальном API H.3;
    промежуточный INITIALIZED наблюдаем публичным свойством
    `lifecycle_status` (тест 54).

## 8. ЕДИНЫЙ ДЕТЕРМИНИРОВАННЫЙ EVENT LOOP (CORRECTION C-2; уточнено R-1/R-3)

**Проблема (FACT):** исходное ТЗ описывало только `EventDispatcher.dispatch(event)`
— доставку ОДНОГО события. Для целевой архитектуры (несколько инструментов ×
несколько экземпляров) требуется единый последовательный цикл с формальным
порядком обработки.

### 8.1. Архитектура доставки

```
InMemoryBarSource(instr A) ─┐
InMemoryBarSource(instr B) ─┼─► batch: Sequence[RuntimeEvent] ─► SequentialEventLoop
        ...                 │                                     │  слияние потоков M(e)
InMemoryBarSource(instr N) ─┘                                     ▼  (§8.2, T-1)
                                              EventDispatcher.dispatch(event) — по одному
                                                        │  (ошибки доставки →
                                                        │  исходы: §8.3, T-2)
                                              RuntimeInstance.process_event (H.3)
```

- **EventDispatcher** остаётся единицей РАЗРЕШЕНИЯ АДРЕСАТА (одно событие →
  экземпляры по `(instrument_id, execution_run_id)` с гейтом ACTIVE);
  ошибка разрешения (DispatchError/AmbiguousDispatchError) — ЕГО контракт,
  но исход события формирует цикл (§8.3, T-2).
- **SequentialEventLoop** — единица ПОРЯДКА: принимает батч событий от нескольких
  инструментов, упорядочивает формальным алгоритмом детерминированного слияния
  потоков (§8.2, T-1) и последовательно передаёт каждое
  событие диспетчеру, перехватывая ошибки доставки на уровне конкретного
  события. Многопоточность/асинхронность запрещены.
- **(R-3)** Цикл НЕ является единицей ЖИЗНЕННОГО ЦИКЛА: он не переводит
  экземпляры между статусами и не подготавливает их к приёму событий; после
  RESET одного экземпляра цикл продолжает доставку событий ОСТАЛЬНЫМ
  экземплярам согласно общему порядку слияния (§8.2, T-1), а событиям сброшенного
  экземпляра даёт явные отказы доставки (§8.6.2).

### 8.2. Формальный алгоритм детерминированной обработки нескольких потоков (обязательное; CORRECTION T-1 — детерминированное слияние потоков)

**Противоречие редакции 3 (FACT, устраняется настоящим разделом):** глобальная
сортировка `K(e) = (parse_event_time, instrument_id, execution_run_id,
stream_epoch, sequence_number, event_id)` ставила `event_time` ПЕРВЫМ
компонентом и одновременно утверждала (свойство 2), что «внутри одного потока
порядок по `sequence_number` сохраняется». Эти два утверждения несовместимы:
для потока с событиями `A (sequence=1, time=10:01)` и `B (sequence=2,
time=10:00)` сортировка по времени ставит `B` перед `A` и тем самым НАРУШАЕТ
порядок `sequence_number` внутри потока — свойство 2 было ложным для
несогласованных меток времени. Доставку в таком порядке H.3 отклонила бы
(проверка №8: ожидается `last+1`), т.е. корректные по sequence события
теряли бы шанс на обработку, а аномалия выглядела бы как каскад отказов,
вызванный САМОЙ ОРКЕСТРАЦИЕЙ, а не входом.

**Выбранное решение (фиксируется как решение CORRECTION T-1): Вариант B —
детерминированное слияние потоков (deterministic stream merge).** Порядок
событий ВНУТРИ каждого потока определяется `sequence_number` этого потока
(канонический порядок потока по H.3) ВСЕГДА; порядок МЕЖДУ потоками
определяется детерминированным ключом головы потока. Валидация входа
(Вариант A «validation-first») ОТКЛОНЕНА — обоснование D-1…D-5 ниже.

**Формальные определения.**

- **Идентичность потока:** `S(e) = (e.instrument_id, e.execution_run_id,
  e.stream_epoch)`. События одного потока — события с одинаковым `S(e)`.
- **Канонический порядок внутри потока:** по ключу
  `G(e) = (e.sequence_number, e.event_id)` — по возрастанию, лексикографически.
  `sequence_number` — ПРИНЯТЫЙ порядок потока (H.3, проверка №8: ожидается
  `last+1`; для пустого курсора — 1, instance.py:453-461); `event_id` —
  завершающий уникализатор для вырожденного случая повтора
  `sequence_number`. Метка времени (`event_time`) в порядок ВНУТРИ потока
  НЕ входит: поток не переставляется по времени НИКОГДА.
- **Ключ слияния (головы потока):**
  `M(h) = (parse_event_time(h.event_time), h.instrument_id,
  h.execution_run_id, h.stream_epoch, h.sequence_number, h.event_id)` —
  по возрастанию; `parse_event_time` — ПРИНЯТАЯ функция H.3
  (events.py:103-113, timezone-aware UTC datetime — детерминированное
  сравнение независимо от точности долей секунды), не локальный разбор.
- **Полный порядок (гарантия тотальности):** два РАЗЛИЧНЫХ события могут
  совпасть по `M` только при совпадении всех шести компонентов, включая
  `event_id` (вырожденный ввод — два объекта RuntimeEvent с одним
  `event_id`; валидность такого ввода — юрисдикция H.3, проверка №7).
  Для тотального порядка без обращения к порядку поступления вводится
  финальный fallback: сравнение по `canonical_json(event.as_dict())`
  (ПРИНЯТЫЙ примитив H.2 validators/canonical.py:75) — лексикографически.
  Fallback достижим только для вырожденных повторов `event_id`; вердикт H.3
  для пары (первый принят, второй DuplicateEvent) от него не зависит —
  канонизируется лишь то, КОТОРЫЙ из двух объектов будет первым.

**Алгоритм (пошагово; выполняется циклом над НЕИЗМЕННЫМ снимком одного
батча — без неоднозначности относительно доступности событий и границ
батча):**

1. **Снимок.** Зафиксировать батч как неизменяемый снимок (§8.3, шаг 0:
   пустой батч — `OrchestrationStateError`). Границы батча — граница
   алгоритма: слияние работает ТОЛЬКО с событиями этого батча; между
   вызовами `run()` ничего не хранится и не переносится (P-8).
2. **Группировка.** Разбить снимок на группы по `S(e)` — по одному
   кортежу-очереди на поток. Кросс-поточного смешивания на этом шаге нет.
3. **Внутрипотоковое упорядочение.** Каждую группу отсортировать по
   `G(e) = (sequence_number, event_id)`. Результат — очередь потока в
   каноническом порядке; порядок поступления событий от владельца в
   очередь НЕ входит (воспроизводимость при любой перестановке входа).
4. **Слияние.** Пока есть непустые очереди: выбрать очередь, голова `h`
   которой минимизирует `M(h)` (при полном совпадении `M` — fallback
   `canonical_json`); дописать голову в глобальный порядок обработки;
   удалить её из очереди. Каждый шаг потребляет РОВНО одну доступную
   голову; «доступность» = событие находится в голове НЕисчерпанной
   очереди ЭТОГО батча. Никакого ожидания «будущих» событий, никакого
   взгляда вперёд (look-ahead), никакого удержания: недоступных для
   алгоритма событий не существует, а события вне снимка для алгоритма
   не существуют.
5. **Доставка.** Передать события глобального порядка диспетчеру по
   одному (§8.3 шаг 3); каждый исход — в `EventLoopResult.outcomes` в
   порядке обработки (§8.6.4).

**Гарантии (каждое защищается тестами §11.K):**

- **G-1 (порядок внутри потока — БЕЗУСЛОВНЫЙ).** Два события одного
  потока `S(e)` обрабатываются в порядке `G(e)` = `(sequence_number,
  event_id)` ВСЕГДА — независимо от согласованности меток времени,
  порядка поступления и содержимого других потоков. Пример-противоречие
  редакции 3: `A (sequence=1, time=10:01)`, `B (sequence=2, time=10:00)`
  обрабатываются в порядке `A, B`; инверсия времени НЕ переставляет их
  молча — событие `B` доставляется в sequence-порядке и детерминированно
  отклоняется H.3 (проверка №9, instance.py:462-471 → исход
  `H3_REJECTED`, класс ошибки в `error`). Аномалия входа обнаруживается
  явно, вердикт — только H.3 (сценарий 75).
- **G-2 (межпоточный порядок детерминирован).** Глобальный порядок —
  чистая функция снимка батча: группировка, `G`-сортировка и выбор
  минимальной головы по полному `M` не зависят от порядка поступления,
  времени выполнения, обхода неупорядоченных коллекций и системного
  времени. Любая перестановка входного списка даёт идентичный глобальный
  порядок и идентичные исходы (сценарии 76, 77, 79; усиление 51).
- **G-3 (без look-ahead и скрытой буферизации).** Алгоритм — однопроходное
  слияние очередей ЭТОГО батча; выбор головы не задерживает доступное
  событие в ожидании будущего; между батчами ничего не удерживается
  (P-8, Политика R-1). Легальность продолжения потока МЕЖДУ батчами
  арбитрируется курсором H.3 (проверка №8), а не алгоритмом (сценарий 78b).
- **G-4 (ничего не маскируется).** Несогласованные
  timestamp/sequence/epoch НЕ исправляются, НЕ выбрасываются, НЕ
  префильтруются и не «молчат»: каждое событие достигает СВОЕГО арбитра —
  H.3 (если адресат ACTIVE) или гейта доставки (§8.4, если нет) — и даёт
  явный исход (таблица нарушений ниже; сценарий 78).
- **G-5 (порядок не выполняет lifecycle-переходы — сохранено R-2).**
  Компонент `stream_epoch` в `M` упорядочивает события РАЗНЫХ потоков
  одного инструмента/прогона (события новой эпохи при равных предшествующих
  компонентах упорядочиваются строго ПОСЛЕ RESET_REQUESTED старой эпохи:
  `stream_epoch=старый+1 > старый`), но НЕ «переключает» экземпляр на
  новый поток. Событие новой эпохи с event_time МЕНЬШЕ event_time
  RESET_REQUESTED упорядочивается ДО сброса (меньшее время — меньший
  `M`), доставляется ACTIVE-экземпляру старого потока и детерминированно
  отклоняется H.3 (OutOfOrderEvent, проверка №6) — ни один компонент H.5
  не «угадывает» намерение источника и не исправляет вход (fail-closed).
  Слияние — устройство детерминированного ПОРЯДКА, а не механизм
  ЖИЗНЕННОГО ЦИКЛА; единственный арбитр принадлежности события потоку —
  проверка №6 H.3, достижимая ТОЛЬКО в ACTIVE.
- **G-6 (эквивалентность для согласованных входов).** Если в каждом
  потоке батча `parse_event_time` не убывает в порядке
  `sequence_number` (вход согласован по времени), глобальный порядок
  слияния ПОБИТОВО совпадает с прежней сортировкой `K(e)` редакции 3
  (классическая эквивалентность слияния отсортированных очередей и
  глобальной сортировки по тому же ключу: очереди, отсортированные по
  `G`, для согласованных входов отсортированы и по `M`). Все ожидаемые
  результаты редакции 3 для корректных входов (сценарии 48-51) сохраняются
  без изменений; меняется поведение ТОЛЬКО на несогласованных входах.
- **G-7 (семантика H.3 не изменяется).** H.5 не добавляет, не ослабляет и
  не дублирует ни одну проверку H.3: слияние лишь предъявляет каждый
  поток экземпляру в каноническом sequence-порядке; вердикты о валидности
  доставленных событий — только проверки №1-№10 H.3 (instance.py:395-541),
  вердикты о недоставленных — только гейт доставки (§8.4). Язык тестов §11.K
  фиксирует: ожидаемые отказы — ИСХОДНЫЕ классы H.3
  (DuplicateEvent/OutOfOrderEvent) или reason_code гейта; никакой
  переинтерпретации H.5.

**Таблица нарушений входных инвариантов (обязательное поведение;
«арбитр» — кто выносит вердикт; ни один случай не обрабатывается молча):**

| Нарушение во входном батче | Поведение слияния | Арбитр вердикта | Исход |
|---|---|---|---|
| Инверсия event_time внутри потока (послед. time убывает в sequence-порядке) | Доставка в sequence-порядке (G-1); события не переставляются по времени | H.3, проверка №9 (instance.py:462-471) | `H3_REJECTED` (OutOfOrderEvent) для события с убыванием; предыдущие события потока обработаны штатно |
| Повтор sequence_number в потоке (разные event_id) | Оба доставляются в порядке `(sequence_number, event_id)` | H.3, проверка №8 (instance.py:453-461) | Второй → `H3_REJECTED` (OutOfOrderEvent: ожидается last+1); состояние не изменилось |
| Точный повтор event_id (дубликат события) | Полное совпадение `G`/`M` — fallback `canonical_json` канонизирует, кто первый | H.3, проверка №7 (instance.py:447-452) | Первый — по своей доставке; второй → `H3_REJECTED` (DuplicateEvent) |
| Пропуск sequence_number («дыра» в батче) | НЕ отвергается слиянием ЗАРАНЕЕ: легальность зависит от курсора H.3, который циклу неизвестен (P-8); доставка в sequence-порядке | H.3, проверка №8 (курсор: ожидается last+1) | Некоторый исход для каждого события: продолжение легально (след. батч после 1..2 — 3,4 принимаются) или `H3_REJECTED` (OutOfOrderEvent) — сценарий 78b |
| Нарушение stream_epoch (событие чужой/старой эпохи) | Слияние НЕ префильтрует эпохи (R-2/G-5); доставка по общему порядку | ACTIVE: H.3, проверка №6 (instance.py:440-446); не-ACTIVE: гейт §8.4 | `H3_REJECTED` (OutOfOrderEvent) или `NO_ACTIVE_TARGET` |
| Не-ACTIVE адресат (RESET/INITIALIZED/…) | Слияние не обращает внимания на статусы (порядок — не lifecycle) | Гейт доставки §8.4 | `NO_ACTIVE_TARGET` (статусы в `error`) |
| Событие чужого инструмента/прогона (нет адресата) | Общий порядок без исключений | Гейт доставки §8.4 | `NO_INSTANCE_FOR_KEY` |

**Почему отклонён Вариант A «validation-first» (формальные причины D-1…D-5;
решение фиксируется вместе с алгоритмом):**

- **D-1 (вторая точка вынесения вердиктов).** Предварительный отказ потока
  до доставки — это вердикт цикла о валидности событий, которые В ПРИНЦИПЕ
  могли бы достичь H.3 (адресат ACTIVE). Это противоречит зафиксированному
  разделению вердиктов (§8.3 шаг 4: для событий, достигших экземпляра,
  вердикт — только H.3; §8.6.5: обход проверок H.3 запрещён) и создаёт
  вторую семантику валидации параллельно с проверками №6-№10.
- **D-2 (ложные отказы на легальных входах).** «Дыра» sequence в батче
  НЕ противоречит легальности: курсор H.3 (`last+1`, instance.py:453-461)
  может делать следующий батч валидным продолжением (например, после
  повторной поставки), и цикл без состояния между батчами (P-8) не может
  это знать. Validation-first был бы вынужден либо отвергать легальные
  продолжения, либо ограничиваться проверкой времени — т.е. не покрывал
  бы «повтор/пропуск sequence» без нарушения D-1.
- **D-3 (лишняя политика без функциональной необходимости).** Вариант A
  требует нового класса отказа, решения «весь батч или только поток» и
  доказательства отсутствия частично обработанного некорректного потока —
  при том, что алгоритм B уже даёт все гарантии G-1…G-7 БЕЗ единого
  нового отказа: ничего не отвергается заранее, значит, и «частично
  обработанный некорректный поток» невозможен по построению (слияние не
  является фильтром).
- **D-4 (безусловность гарантии порядка).** Гарантия G-1 в Варианте B
  выполняется по построению для ЛЮБОГО входа; в Варианте A она была бы
  условной (верна, пока предпроверка что-то поймала) — а условная
  гарантия порядка для оркестрационного слоя слабее безусловной.
- **D-5 (минимальная поверхность изменений).** Вариант B не добавляет
  reason_code, не меняет словарь §8.6.4, не меняет роль цикла
  (порядок, не валидация) и сохраняет результаты всех существующих
  сценариев (G-6); Вариант A расширял бы контракт цикла и матрицу
  новыми ветками без выигрыша в гарантиях.

**Равные метки времени (обязательная семантика, сохранена и расширена):**
порядок определяет цепочка равенства ключа `M` —
`(instrument_id, execution_run_id, stream_epoch, sequence_number, event_id)`.
Обоснование (фиксируется в документации пакета):
- внутри одного инструмента/потока порядок задаёт `G(e)` —
  `sequence_number` как ПРИНЯТЫЙ порядок потока (H.3), а не искусственное
  правило; равные метки времени внутри потока легальны по контракту H.3
  (events.py:47-48) — слияние доставляет их в порядке sequence (сценарий 50
  сохраняет ожидания);
- между РАЗНЫМИ инструментами/потоками порядок не влияет на результат НИ
  ОДНОГО экземпляра: диспетчер адресует событие строго своему
  инструменту/прогону, а изоляция состояний экземпляров доказана на уровне
  H.3 (test_f_isolation: interleaved == solo) и дублируется тестами H.5
  (§11.F/I/K). Дополнительные компоненты ключа — устройство детерминизма,
  а НЕ утверждение о рыночном приоритете; они не меняют рыночную семантику,
  поскольку не меняют порядок событий внутри любого потока;
- RESET_REQUESTED участвует в слиянии БЕЗ исключений: в пределах старого
  потока его позиция определяется `(stream_epoch=старый,
  sequence_number=N+1, event_id)`; события новой эпохи того же
  инструмента/прогона при равных предшествующих компонентах упорядочиваются
  строго ПОСЛЕ него (stream_epoch = старый+1) — детерминированный порядок
  «сброс завершает поток» воспроизводим из самих событий (R-2/G-5);
- `event_id` — завершающий уникализатор; два события с полным совпадением
  предыдущих компонентов и `event_id` канонизируются fallback-ом
  `canonical_json` (тотальный порядок) и дают H.3-вердикт
  DuplicateEvent для второго — детерминированно.

### 8.3. Контракт SequentialEventLoop (`runtime_orchestration/event_loop.py`)

```python
@dataclass(frozen=True)
class EventLoopResult:
    outcomes: "tuple[DispatchOutcome, ...]"   # в порядке обработки (слияние §8.2, T-1)
    processed_count: int                      # попыток доставки (== len(outcomes);
                                              # каждое событие батча даёт РОВНО
                                              # один исход, включая отказы доставки)
    failed_count: int                         # исходы с reason_code != "OK"
    has_failures: bool

class SequentialEventLoop:
    def __init__(self, *, dispatcher: EventDispatcher) -> None: ...

    def run(self, events: Sequence[RuntimeEvent]) -> EventLoopResult:
        """Пакетная семантика: обрабатывается НЕИЗМЕННЫЙ снимок батча.
        0) пустой батч -> OrchestrationStateError (fail-closed: тихий no-op
           скрыл бы дефект сборки потока);
        1) каждое событие — isinstance RuntimeEvent, иначе OrchestrationStateError
           (типовая проверка, не дублирование from_mapping);
        2) упорядочение снимка алгоритмом детерминированного слияния потоков
           (§8.2, T-1: группировка по S(e), G-сортировка очередей, слияние по
           M(head)) — порядок внутри потока совпадает с sequence-порядком
           ВСЕГДА, межпоточный порядок детерминирован;
        3) последовательная dispatch() каждого события. ИСКЛЮЧЕНИЯ СЛОЯ
           ДОСТАВКИ ПЕРЕХВАТЫВАЮТСЯ ЦИКЛОМ НА УРОВНЕ КОНКРЕТНОГО СОБЫТИЯ
           (CORRECTION T-2; ЕДИНСТВЕННАЯ точка перехвата и формирования
           исхода). ПОРЯДОК ПЕРЕХВАТА ФИКСИРУЕТСЯ ОДНОЗНАЧНО (CORRECTION
           T-2.1): AmbiguousDispatchError — ПОДКЛАСС DispatchError (§6.1),
           поэтому при общем обработчике, поставленном ПЕРВЫМ, он был бы
           перехвачен им (семантика except — первая подходящая ветка сверху
           вниз), специальная ветка стала бы недостижимой, а исход
           ambiguous-события лишился бы специальных гарантий (состав error
           с event_id и кортежем кандидатов; запрет доставки кому-либо из
           кандидатов). ОБЯЗАТЕЛЬНЫЙ порядок веток перехвата:
           - (3a) СНАЧАЛА перехватывается AmbiguousDispatchError ->
             РОВНО ОДИН DispatchOutcome(accepted=False,
             runtime_instance_id=None, kind=None, state_version_after=None,
             stream_epoch_after=None, reason_code="AMBIGUOUS_TARGET",
             error=класс+сообщение с event_id и отсортированным кортежем
             кандидатов); событие НЕ передаётся никакому из кандидатов,
             состояния кандидатов не меняются;
           - (3b) ЗАТЕМ перехватывается общий DispatchError ->
             DispatchOutcome(accepted=False, runtime_instance_id=None,
             kind=None, state_version_after=None, stream_epoch_after=None,
             reason_code=ex.reason ("NO_INSTANCE_FOR_KEY" |
             "NO_ACTIVE_TARGET"), error=класс+сообщение);
           этим порядком AMBIGUOUS_TARGET не может попасть в общий
           обработчик и быть зафиксирован как NO_INSTANCE_FOR_KEY /
           NO_ACTIVE_TARGET (ветка (3a) достижима только для
           AmbiguousDispatchError; ветка (3b) — только для остальных
           DispatchError). Иллюстрация обязательного порядка (имена функций
           — пример, НЕ требование контракта; допустим любой эквивалентный
           механизм при условии, что он гарантирует те же свойства:
           специальная ветка обрабатывается раньше общей; событие получает
           РОВНО один исход; AMBIGUOUS_TARGET не попадает в общий
           обработчик как NO_INSTANCE_FOR_KEY/NO_ACTIVE_TARGET):

           try:
               outcomes = dispatcher.dispatch(event)

           except AmbiguousDispatchError as exc:
               outcome = make_ambiguous_target_outcome(event, exc)

           except DispatchError as exc:
               outcome = make_dispatch_failure_outcome(event, exc)

           обработка СЛЕДУЮЩИХ независимых событий батча продолжается; отказ
           одного события не уничтожает результаты остальных; повторных
           доставок и вторых исходов для того же события не существует.
           Отказ ОБРАБОТКИ (H.3-исключение из process_event) также не прерывает
           батч — исход фиксируется в outcomes с reason_code H3_REJECTED
           (изоляция: отказ или RESET одного экземпляра не повреждает и не
           останавливает другие экземпляры — транзакционность и изоляция H.3
           process_event; §8.6.2, P-5/P-6);
        4) НЕ выполняется циклом: дедупликация, фильтрация устаревших
           sequence/epoch, повторные попытки, перезапись, буферизация между
           вызовами run(), ЛЮБЫЕ lifecycle-переходы (initialize/start/reset/
           resume/...), произвольный выбор одного из неоднозначных адресатов.
           Вердикт о валидности события для ДОСТИГШЕГО H.3
           события выносит ТОЛЬКО H.3 (DuplicateEvent/OutOfOrderEvent/...):
           событие доставляется, H.3 выносит вердикт, исход фиксируется.
           Если событие НЕ достигло H.3 (экземпляр не в ACTIVE — отказ
           доставки на слое оркестрации, §8.6), исход фиксируется с
           reason_code гейта (NO_ACTIVE_TARGET / NO_INSTANCE_FOR_KEY /
           AMBIGUOUS_TARGET — §8.6.4); H.3-вердикта в этом случае НЕ
           существует (проверка №1 H.3 — статус ACTIVE — является ПЕРВОЙ;
           до неё epoch/sequence/дедуп-проверки не выполняются — FACT,
           instance.py:405-409 предшествует 435-461). Повторная доставка
           того же event_id после устранения причины разрешена политикой
           H.3 (§8.6.3, контракт повторной поставки)."""
```

**Семантика дублей, устаревших событий и RESET (обязательная фиксация;
редакция переработана CORRECTION R-1/R-3 — редакция 2 ошибочно утверждала
автоматический приём событий новой эпохи после RESET_REQUESTED):**
- дубль в батче (тот же event_id): первое вхождение обрабатывается, второе →
  `DuplicateEvent` (если достигло ACTIVE-экземпляра) → исход failed, reason_code
  H3_REJECTED (состояние экземпляра не меняется);
- устаревшая sequence (разрыв) → `OutOfOrderEvent` → failed; последующие события
  потока тоже отказывают (ожидается last+1) — каскад отказов детерминирован,
  ограничен данным экземпляром, состояние экземпляра остаётся на последнем
  успешном sequence;
- событие СТАРОГО потока, доставленное экземпляру, который ещё ACTIVE (до
  сброса) → вердикт H.3 `OutOfOrderEvent` (проверка №6) → failed — единственный
  случай, когда «устаревший epoch» виден H.3;
- `RESET_REQUESTED` текущего потока обрабатывается в общем порядке слияния
  (§8.2): H.3 выполняет сброс (epoch+1, курсор с 1), переводит экземпляр в RESET
  ВНУТРИ process_event и возвращает `EventProcessingResult(kind="reset")`;
  **сразу после этого экземпляр НЕ АДРЕСУЕМ** (гейт ACTIVE, §8.4): события
  новой эпохи того же инструмента/прогона, следующие в этом же батче или в
  любом последующем батче до явной повторной инициализации и активации, НЕ
  обрабатываются — исход каждого такого события: отказ доставки,
  reason_code `NO_ACTIVE_TARGET` (сообщение перечисляет фактические статусы
  подходящих по ключу экземпляров, например `RESET` или `INITIALIZED`);
  «автоматического продолжения» НЕ существует (§8.6.1);
- события старого потока после сброса: пока экземпляр не ACTIVE — отказ
  доставки `NO_ACTIVE_TARGET`; после повторной активации (экземпляр снова
  ACTIVE, текущий поток = новый) событие старого потока, доставленное повторно
  (например, в составе повторной поставки владельца), достигает H.3 и
  отклоняется проверкой №6 (`OutOfOrderEvent`) → failed;
- цикл не «предфильтрует» ни один из этих случаев — единственный источник
  вердикта о валидности события для экземпляра остаётся H.3 (для событий,
  достигших H.3); для событий, не достигших H.3, единственный источник
  вердикта — гейт ACTIVE диспетчера (§8.4).

**Изоляция при ошибке или RESET одного экземпляра:** отказ обработки (любое
H.3-исключение внутри `process_event`) или переход в RESET не влияет на
состояние других экземпляров — их события продолжают доставляться в общем
порядке слияния (§8.2), их state/trace/state_version не меняются (гарантия
транзакционности H.3 + изолированный `reset_instance` manager.py:263-265 +
тесты §11.F). Отказ ДОСТАВКИ одного события (гейт/Ambiguous) также не влияет
на обработку остальных событий батча (T-2, сценарии 80-82).

**Запреты цикла:** никакого изменения событий (event_id, sequence_number,
stream_epoch, event_time — неизменны), никакого хранения между вызовами
`run()` (никакой скрытой очереди удержания — политика R-1, §8.6.3), никакого
re-ordering кроме слияния §8.2 (T-1), никаких параллельных исполнений, никаких
«тихих»
пропусков (каждое событие батча даёт исход; непокрытых событий не существует),
никаких автоматических повторов отклонённых событий, никаких lifecycle-
переходов (§7, свойство 10), никакого произвольного выбора одного из
неоднозначных адресатов и никаких двух исходов для одного события (T-2,
§8.6.4/§8.6.5).

### 8.4. EventDispatcher (`runtime_orchestration/dispatcher.py`) — гейт ACTIVE, явная фиксация отказов (CORRECTION C-3; уточнено R-4/R-6; точка raise — T-2)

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
          молча; сообщение содержит event_id, причину и ФАКТИЧЕСКИЕ статусы
          найденных по ключу не-ACTIVE экземпляров (R-4: «нет экземпляра с
          ключом» / «экземпляры есть, но ни один не в ACTIVE; статусы: …» —
          например RESET/INITIALIZED/PAUSED); атрибут reason исключения:
          "NO_INSTANCE_FOR_KEY" | "NO_ACTIVE_TARGET" (§6.1, T-2); диспетчер
          НЕ выполняет и НЕ предлагает lifecycle-переходов — восстановление
          адресуемости (initialize/start) — обязанность владельца через §7;
        - 1 адресат -> instance.process_event(event); отказ -> DispatchOutcome
          (accepted=False, reason_code=H3_REJECTED, error=класс+сообщение);
        - >1 адресатов -> AmbiguousDispatchError, НЕ DispatchOutcome
          (CORRECTION T-2: диспетчер — ТОЧКА RAISE, не точка формирования
          исхода; конфликт идентичности не маскируется и НЕ «разрешается»
          выбором одного из кандидатов — ни случайного, ни по какому-либо
          правилу; H.3 допускает несколько экземпляров на (run, instrument)
          при разных definition/profile — раздел 4.3). Сообщение исключения
          содержит event_id и ОТСОРТИРОВАННЫЙ по runtime_instance_id кортеж
          всех кандидатов; атрибут reason == "AMBIGUOUS_TARGET". Преобразование
          исключения в РОВНО ОДИН per-event исход reason_code
          "AMBIGUOUS_TARGET" выполняет ТОЛЬКО SequentialEventLoop (§8.3,
          шаг 3; словарь §8.6.4); обработка остальных событий батча
          продолжается; повторной доставки ни одному из кандидатов не
          существует;
        - порядок обхода адресатов — отсортированный по runtime_instance_id
          (детерминизм);
        - диспетчер НЕ изменяет событие, НЕ хранит его и НЕ выполняет
          lifecycle-переходов (R-4: ни initialize(), ни start(), ни reset()."""

@dataclass(frozen=True)
class DispatchOutcome:
    runtime_instance_id: str | None    # None — адресат не разрешён (отказ доставки)
    accepted: bool                     # True — H.3 принял событие
    kind: str | None                   # "event" | "reset" | None (нет доставки)
    state_version_after: int | None    # None — доставка не состоялась или H.3 отказал
    stream_epoch_after: int | None     # None — доставка не состоялась или H.3
                                       # отказал; для kind="reset" — НОВЫЙ поток
                                       # (EventProcessingResult.stream_epoch)
    reason_code: str                   # управляемый словарь §8.6.4 (R-6)
    error: str | None                  # причина отказа (класс+сообщение, без
                                       # маскировки); None при accepted=True
```

Методы запроса: `targets_for(event) -> tuple[str, ...]` (сортированный кортеж
ACTIVE-адресатов), `instance_ids() -> tuple[str, ...]`. `targets_for` возвращает
ВСЕХ ACTIVE-адресатов — в т.ч. обоих кандидатов при неоднозначности (неоднозначность
выявляется и фиксируется, а не «разрешается» — T-2, сценарий 83).

**(R-6) Расширение DispatchOutcome относительно редакции 2 — АДДИТИВНОЕ:**
добавлены поля `stream_epoch_after` и `reason_code`; поля `runtime_instance_id`,
`kind`, `state_version_after` стали Optional (None для отказов доставки).
Контракт H.3 не затрагивается; значения принимаются ТОЛЬКО из
`EventProcessingResult` (не пересчитываются). Обоснование и фиксация — §8.6.4,
открытый вопрос OQ-09 (`H5_OPEN_QUESTIONS_RESET.md`).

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
владельцем в батч для `SequentialEventLoop.run(...)`. **(R-3)** Источник НЕ
управляет жизненным циклом экземпляров и НЕ «подбирает» stream_epoch под
текущее состояние экземпляра: stream_epoch — явный аргумент конструктора;
согласование эпохи источника с эпохой экземпляра — обязанность владельца
(после сброса владелец создаёт источник нового потока с stream_epoch = новый;
расхождение выявляется детерминированно: проверка №6 H.3, если экземпляр
ACTIVE; гейт доставки, если нет).

### 8.6. RESET-ОРКЕСТРАЦИЯ И ПОЛИТИКА НЕДОСТАВЛЯЕМЫХ СОБЫТИЙ (CORRECTION R-серия; новый раздел редакции 3)

#### 8.6.1. Каноническая цепочка (исправленная последовательность)

Фактический lifecycle-контракт H.3 (все шаги — ФАКТ, координаты в
`H5_H3_RESET_LIFECYCLE_TRACEABILITY.md` §2; подтверждено исполняемым прогоном
на реальном коде — 28/28 проверок):

```
ACTIVE
  → (событие RESET_REQUESTED старого потока; проверки №1-10 H.3 в общем
     порядке слияния §8.2 (T-1); сброс состояния, epoch+1, курсор с 1,
     запись "reset" в append-only trace — instance.py:543-599)
RESET                      ← переход выполнен ВНУТРИ process_event
  → [события НЕ обрабатываются: статус-гейт №1 H.3 отклоняет ЛЮБУЮ
     обработку; диспетчер не адресует (§8.4)]
  → initialize() (ТОЛЬКО RuntimeLifecycleController.reinitialize или
     явный вызов владельца; RESET→INITIALIZED; state_version+1; epoch
     СОХРАНЁН — instance.py:307-311)
INITIALIZED                ← НЕ ACTIVE; события по-прежнему не обрабатываются
  → activate() (ТОЛЬКО RuntimeLifecycleController.activate; атомарный
     переход INITIALIZED→ACTIVE — instance.py:326-328)
ACTIVE                     ← экземпляр снова адресуем
  → обработка событий НОВОЙ эпохи: первое событие обязано иметь
     sequence_number == 1 (проверка №8: ожидается last+1 при пустом
     курсоре), stream_epoch == новый (проверка №6); события СТАРОЙ эпохи
     отклоняются OutOfOrderEvent (проверка №6)
```

Инвариант редакций 3-4 (сохранён без изменений): **H.5 не предполагает невозможного автоматического
продолжения после RESET.** Между RESET и возобновлением обработки событий
всегда лежат ДВЕ явные операции (reinitialize, activate), выполняемые
существующим API H.3 через RuntimeLifecycleController (§7). Ни упорядочение
потоков (§8.2, G-5 — сохранено R-2), ни диспетчер (§8.4), ни цикл (§8.3)
переходов не выполняют.

#### 8.6.2. Пакетная семантика SequentialEventLoop при RESET одного экземпляра

Свойства P-1…P-8 (каждое защищается тестами §11.F/H):

- **P-1 (общая очередь):** RESET_REQUESTED обрабатывается в общем
  детерминированном порядке слияния потоков (§8.2, T-1); его обработка
  не прерывает батч и не меняет порядок остальных событий.
- **P-2 (не адресуем вне ACTIVE):** события одного экземпляра не
  обрабатываются, пока он не вернулся в ACTIVE: в RESET и INITIALIZED
  экземпляр исключается гейтом диспетчера; каждый отказ доставки даёт явный
  исход `NO_ACTIVE_TARGET` с перечнем фактических статусов (§8.4, R-4).
- **P-3 (новая эпоха не обрабатывается до активации):** события новой эпохи
  не могут быть доставлены экземпляру в RESET или INITIALIZED; попытка
  доставки не обращается к H.3 (проверка №1 H.3 недостижима не-ACTIVE
  адресатом — FACT, instance.py:405-409 предшествует всем остальным
  проверкам).
- **P-4 (старая эпоха отклоняется):** события старой эпохи после сброса не
  принимаются H.3: до повторной активации — отказ доставки (P-2); после
  повторной активации (ACTIVE, текущий поток = новый) — `OutOfOrderEvent`
  (проверка №6). Повторная доставка того же RESET_REQUESTED старого потока
  после сброса невозможна как «повторный сброс»: до активации — отказ
  доставки; после активации — OutOfOrderEvent (устаревший epoch).
- **P-5 (изоляция RESET):** RESET одного экземпляра не сбрасывает и не
  приостанавливает остальные экземпляры; независимые инструменты и
  экземпляры продолжают обработку согласно общей детерминированной очереди
  (manager.py:263-265 — изолированный reset; тест 55).
- **P-6 (изоляция ошибок):** ошибка обработки события одного экземпляра не
  прерывает батч и не влияет на state/trace/state_version других
  экземпляров (транзакционность H.3; тест 55).
- **P-7 (без потерь и без повторов):** ни одно событие не теряется молча
  (каждое событие батча даёт РОВНО один исход в `EventLoopResult.outcomes`,
  включая отказы доставки); события не повторяются автоматически,
  sequence_number и stream_epoch не исправляются и не переписываются.
- **P-8 (без состояния между батчами):** цикл не хранит событий и не
  удерживает их между вызовами `run()` (политика R-1); каждый батч —
  независимая детерминированная функция от своего снимка.

#### 8.6.3. Политика для событий новой эпохи, поступивших до повторной
#### активации (выбор зафиксирован: Политика R-1 «контролируемый отказ без
#### удержания»)

**Формулировка:** событие новой эпохи (и любое событие экземпляра, не
находящегося в ACTIVE) НЕ обрабатывается и НЕ удерживается; итог — явный
контролируемый отказ доставки с полным исходом в `DispatchOutcome`
(`runtime_instance_id=None`, `accepted=False`, `reason_code=NO_ACTIVE_TARGET`,
`error` содержит event_id, instrument_id, execution_run_id и фактические
статусы найденных по ключу экземпляров). Повторная поставка этих событий
(после того как владелец выполнит reinitialize+activate и экземпляр вернётся
в ACTIVE) — ЯВНОЕ решение владельца: он повторно передаёт те же события
(без изменений: event_id, sequence_number, stream_epoch неизменны) в
последующем батче `run(...)`. Легальность повторной поставки — контракт H.3:
отказанное событие не помечено обработанным (event_id отсутствует в
processed_event_ids, состояние не менялось), повторная доставка того же
event_id после устранения причины разрешена (instance.py: преамбула
fail-closed; §4.6).

**Почему отклонена альтернатива «Policy R-2: удержание событий до следующего
пакета» (формальные причины F-1…F-5):**

- **F-1 (вторая точка истины):** буфер удержания создаёт вторую, скрытую
  копию «очереди новых эпох» вне H.3 и вне батча владельца. Кто владеет
  буфером, когда он сбрасывается, что происходит при COMPLETED/FAILED
  экземпляре — отдельная спецификация уровня новой подсистемы, а не
  корректировка H.5; вводить её заданием корректировки запрещено.
- **F-2 (нарушение P-8/детерминизма):** удержание делает `run(...)`
  функцией с состоянием между вызовами: результат батча начинает зависеть
  от истории предыдущих батчей (инвариант interleaved == solo и побитовой
  повторяемости §11.I доказуемо усложняется, а «снимок батча» перестаёт быть
  снимком).
- **F-3 (риск неявной доставки):** автоматический сброс буфера в следующий
  батч — это неявная повторная доставка, запрещённая fail-closed-требованиями
  (§8.6.5); явное управление буфером (hold/release API) — это уже отдельный
  компонент с собственными отказами, порядком, дедупом и лимитами.
- **F-4 (незакрываемые границы):** любое ограничение буфера (максимальный
  размер, TTL, политика при отсутствии активации) вводит произвольные
  решения, не определённые контрактом H.3, и создаёт сценарии молчаливой
  потери (переполнение) — прямое нарушение P-7.
- **F-5 (нет функциональной необходимости):** контракт H.3 уже даёт
  безопасный механизм возобновления — повторная доставка необработанных
  событий легальна и детерминированна (P-7/F-обоснование выше); удержание
  не добавляет гарантий, а только перемещает решение «когда доставить» из
  явного слоя владельца в скрытый слой цикла.

Простая последовательная семантика (R-1) при этом выполняет ВСЕ обязательные
свойства §4.3 задания корректировки (P-1…P-8) — усложняющий буфер не нужен.

**Контракт повторной поставки (единственный легальный путь событий новой
эпохи):** владелец: (1) читает `EventLoopResult.outcomes` (исходы
`NO_ACTIVE_TARGET` — полный перечень недоставленных событий с их
неизменёнными полями); (2) выполняет RESET-цепочку §8.6.1
(reinitialize → activate); (3) повторно передаёт те же события (без каких-либо
изменений полей) в новом батче. Цикл и диспетчер повторную поставку НЕ
выполняют и не «напоминают» о ней (никаких колбэков/ретраев).

#### 8.6.4. Словарь reason_code DispatchOutcome (закрытый, R-6)

| reason_code | Значение | runtime_instance_id | Доставка к H.3 |
|---|---|---|---|
| `OK` | Событие доставлено единственному ACTIVE-адресату и принято H.3 | id адресата | да |
| `H3_REJECTED` | Событие доставлено ACTIVE-адресату, H.3 отклонил (класс ошибки в `error`: InvalidEvent, DuplicateEvent, OutOfOrderEvent, InstrumentMismatch, ExecutionRunMismatch, BlockExecutionError, InvalidLifecycleTransition, StateIntegrityError или иной StrategyRuntimeError); состояние экземпляра не изменилось | id адресата | да |
| `NO_ACTIVE_TARGET` | Найдены экземпляры по (instrument_id, execution_run_id), но ни один не в ACTIVE; статусы перечислены в `error` (типовые: RESET, INITIALIZED, PAUSED, COMPLETED, FAILED) | None | нет |
| `NO_INSTANCE_FOR_KEY` | Ни одного экземпляра с ключом (instrument_id, execution_run_id) не зарегистрировано | None | нет |
| `AMBIGUOUS_TARGET` | Более одного ACTIVE-адресата: диспетчер raised `AmbiguousDispatchError` (точка raise — §8.4), цикл перехватил его на уровне события и сформировал РОВНО ОДИН этот исход (точка перехвата — §8.3 шаг 3, CORRECTION T-2); `error` содержит event_id и ОТСОРТИРОВАННЫЙ кортеж runtime_instance_id всех кандидатов; событие НЕ передано ни одному из кандидатов, их состояния не изменились | None | нет |

Правила: словарь ЗАКРЫТ (расширение — только новой редакцией ТЗ); исход
фиксируется ТОЛЬКО в outcomes (никаких дополнительных каналов); `error`
не маскирует класс исходной ошибки (прецедент §6.1); StateIntegrityError
внутри H.3 переводит экземпляр в FAILED (instance.py:509-518) — последующие
события этого экземпляра получают `NO_ACTIVE_TARGET` (FAILED не адресуем),
никаких скрытых восстановлений. **(T-2) Единственная точка преобразования
исключений доставки в исходы — SequentialEventLoop (§8.3 шаг 3): каждое
входное событие даёт РОВНО один исход, перехват — на уровне конкретного
события, отказ одного события не прерывает обработку остальных независимых
событий батча и не уничтожает их исходы; повторной доставки ambiguous-события
(и любого отказанного) циклом не существует; `AMBIGUOUS_TARGET` не означает
выбора одного из кандидатов — событие никому не передано.**

#### 8.6.5. Запреты (fail-closed; любая неоднозначность — контролируемый отказ)

Не допускается НИ В ОДНОМ компоненте H.5 (assembler/dispatcher/event_loop/
bar_source/registries):
- автоматическая активация (`start()` вне lifecycle_controller — AST-сценарий 73);
- автоматический `initialize()` вне assembler (только свежесозданный
  CREATED-экземпляр своей сборки) и lifecycle_controller (только RESET-
  экземпляр в reinitialize) — AST-сценарий 73;
- автоматический `reset()` (ноль вхождений `\.reset\(` в нетестовом коде
  пакета — AST-сценарий 73);
- скрытая смена epoch (stream_epoch события и потока экземпляра изменяется
  ТОЛЬКО H.3 при сбросе; H.5 не вычисляет и не «подгоняет» эпохи);
- исправление/перезапись sequence_number;
- молчаливое удаление событий (каждое событие батча даёт исход);
- неявная повторная доставка (никаких ретраев/буферов — Политика R-1);
- произвольный выбор одного из неоднозначных адресатов — диспетчером или
  циклом: при >1 ACTIVE-адресатах событие никому не передаётся, формируется
  РОВНО один исход `AMBIGUOUS_TARGET`, обработка батча продолжается (T-2,
  §8.3 шаг 3, §8.4, §8.6.4);
- второй исход для одного события / потеря исхода (каждое входное событие
  даёт РОВНО один исход — T-2, P-7);
- обход проверок H.3 (вердикт о событии, достигшем экземпляра, — только H.3);
- скрытые lifecycle-переходы любого рода (единственные точки переходов —
  §7, свойство 10).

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
   сценарий 74). Рабочий каталог (31 блок) остаётся вне тестовой среды H.5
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
runtime_orchestration/lifecycle_controller.py     — §7 (CORRECTION C-3, R-5)
runtime_orchestration/dispatcher.py               — §8.4 (гейт ACTIVE, C-3/R-4/R-6)
runtime_orchestration/event_loop.py               — §8.3 (CORRECTION C-2, R-1/R-3)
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
runtime_orchestration/tests/test_k_ordering_ambiguity.py — слияние потоков
                                                    (T-1) и перехват
                                                    AmbiguousDispatchError
                                                    (T-2), сценарии 75-84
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

## 11. ТЕСТОВЫЕ СЦЕНАРИИ (защищаемый набор, 84)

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
    (нет ACTIVE-адресата; сообщение содержит фактический статус
    «INITIALIZED» — R-4); состояние экземпляра не изменилось.
39. Полная цепочка SELECTED→BUILT→INITIALIZED→ACTIVE→EVENT PROCESSING: один
    сквозной сценарий фиксирует статусы после каждого шага.

**E. Dispatcher (test_e, сценарии 40-46):**
40. Доставка к единственному ACTIVE-адресату; outcome.accepted == True;
    reason_code == "OK"; state_version_after == 2 (после первого события);
    kind == "event"; stream_epoch_after == текущий поток.
41. Неразрешённый адресат (чужой instrument/run) → DispatchError с event_id в
    сообщении; событие не потеряно молча.
42. События run_a не доставляются экземпляру run_b и наоборот (по одному вызову
    dispatch на каждое событие — «диспетчер не broadcasting»).
43. Два экземпляра с одинаковым (instrument, run) и РАЗНЫМИ definition/profile
    (легально по H.3) → AmbiguousDispatchError при dispatch (конструирование
    такого конфликта — через assemble двух разных fixture-definition под один
    run/instrument; тест доказывает отказ).
44. Отказ process_event (например DuplicateEvent) → DispatchOutcome(failed,
    reason_code=H3_REJECTED, error содержит класс H.3-ошибки); состояние
    экземпляра не изменилось.
45. Конструирование диспетчера: ключ != runtime_instance_id или не-
    RuntimeInstance значение → OrchestrationStateError.
46. targets_for/instance_ids возвращают сортированные кортежи; гейт ACTIVE
    отражён в targets_for (не-ACTIVE не входят; RESET- и INITIALIZED-
    экземпляры адресуемыми не становятся — R-4).

**F. SequentialEventLoop (test_f, сценарии 47-55):**
47. Несколько инструментов × несколько экземпляров: батч доставлен полностью;
    processed_count == len(батч); у каждого экземпляра только его события.
48. Формальный порядок: батч с перемешанными временем/инструментами —
    фактический порядок обработки == порядку слияния потоков §8.2 (для
    согласованных по времени входов == прежней сортировке K(e) — G-6;
    проверка по state_version_after/trace).
49. Два события с одинаковым event_time (разные инструменты) → детерминированный
    порядок по цепочке tie-break; повтор с обратным порядком входа даёт тот же
    результат (сценарий 51 усиливает).
50. Равные метки внутри одного потока (MARKET_DATA_UPDATE и BAR_CLOSED с одной
    event_time) → оба приняты, порядок по sequence_number (легальность равенства
    времени — контракт H.3).
51. Независимость от порядка поступления: N перестановок одного батча →
    идентичные per-instance state_sha256 и execution_trace.
52. Дубли в батче → первый принят, второй → DispatchOutcome(failed,
    reason_code=H3_REJECTED, DuplicateEvent); состояние не изменилось.
53. Разрыв sequence (устаревшее/пропущенное) → OutOfOrderEvent → failed;
    батч продолжается; последующие события потока отказывают детерминированно.
54. **RESET-цепочка в цикле (переработан, CORRECTION R-1/R-3; обязательные
    проверки №1-6, 8-10 задания корректировки):**
    (a) RESET_REQUESTED старого потока в батче ACTIVE-экземпляра: принят в
    общем порядке слияния (§8.2, T-1); outcome kind="reset", accepted=True,
    reason_code="OK"; instance.lifecycle_status == RESET сразу после
    обработки; state_version_after == prev+1; stream_epoch_after == prev+1
    (DispatchOutcome); курсор нового потока: state_payload().events_processed
    == 0, last_event == None.
    (b) события НОВОЙ эпохи (stream_epoch=новый, sequence_number=1..) в ТОМ ЖЕ
    батче после RESET_REQUESTED: НЕ обрабатываются — outcome
    reason_code="NO_ACTIVE_TARGET", accepted=False, error содержит фактический
    статус "RESET" и event_id; состояние экземпляра не изменилось
    (events_processed остаётся 0); экземпляр в RESET не получает ни одного
    события.
    (c) события СТАРОГО потока (stream_epoch=старый), доставленные ДО сброса
    (в порядке слияния до RESET_REQUESTED; например, повтор ранее
    обработанного) → H3_REJECTED OutOfOrderEvent/DuplicateEvent (проверка №6/№7
    H.3 при ACTIVE) — H.3-вердикт; отказ не влияет на последующий сброс.
    (d) явный RuntimeLifecycleController.reinitialize() → статус INITIALIZED
    (НЕ ACTIVE); ReinitializeResult: stream_epoch_after == новый (сохранён),
    state_version_after == prev+1; повторная попытка доставки события новой
    эпохи до активации → снова NO_ACTIVE_TARGET со статусом "INITIALIZED"
    (события не обрабатываются до явной активации).
    (e) явный RuntimeLifecycleController.activate() → статус ACTIVE;
    последующий батч с событием новой эпохи sequence_number=1 → принято
    (kind="event", sequence 1 после старого sequence N — возобновление с
    начала нового потока); событие СТАРОЙ эпохи (stream_epoch=старый,
    легальный по структуре) в этом батче → H3_REJECTED OutOfOrderEvent
    (проверка №6 H.3 — старый поток после сброса не принимается); trace
    append-only: запись "reset" (trigger="event") в конце, история ранее
    обработанных событий сохранена, journal не очищался initialize().
55. **Изоляция при отказе и RESET (переработан, CORRECTION R-1/R-3;
    обязательные проверки №11-12 задания корректировки):**
    (a) RESET_REQUESTED одного экземпляра в общем батче нескольких
    инструментов/экземпляров: остальные экземпляры продолжают обработку
    согласно общей очереди — их исходы OK, state_sha256/trace эквивалентны
    solo-прогонам (в т.ч. события, отсортированные после RESET_REQUESTED
    сброшенного экземпляра); сброшенный экземпляр не сбрасывает и не
    приостанавливает остальных (P-5).
    (b) отказ одного экземпляра (недоставимое/битое событие) не меняет
    state_sha256/trace остальных относительно solo-прогонов (P-6).
    (c) ни EventDispatcher, ни SequentialEventLoop не выполнили скрытых
    lifecycle-переходов: у всех затронутых сценарием (a) экземпляров статусы
    до/после соответствуют только явным операциям (сброшенный — RESET,
    остальные — ACTIVE; никакой «тихой» активации/реинициализации; AST-
    сценарий 73 закрепляет запрет на уровне исходников).
    (d) пустой батч → OrchestrationStateError.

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
63. **Сквозной прогон с RESET-продолжением (переработан, CORRECTION R-1/R-3):**
    ФАЗА 1 — 2 инструмента (привязки каталога, например figi_a/ticker_a →
    "sber", figi_b/ticker_b → "gazp") × 2 прогона; сборка через выбор/явный
    путь; ЯВНАЯ активация обоих; 2 независимых bar-набора (по M событий на
    экземпляр; канонический вариант: 5 баров + SESSION_STARTED/ENDED → M=7);
    единый батч → SequentialEventLoop → у обоих экземпляров: lifecycle ACTIVE,
    state_version == 1 + M (инициализация задаёт 1; каждое событие +1), trace
    длины M (только event-записи; init-записей нет — журнал не очищается
    initialize()), block_outputs соответствуют fixture-блокам. ФАЗА 2
    (RESET-продолжение, обязательная): батч с RESET_REQUESTED (seq=M+1,
    stream_epoch=старый) экземпляра A + события НОВОЙ эпохи A (seq=1..,
    stream_epoch=новый): RESET_REQUESTED принят (kind="reset"), события новой
    эпохи → NO_ACTIVE_TARGET (статус "RESET" в сообщении); экземпляр B
    в том же батче продолжает обрабатывать свои события без изменений (P-5);
    явное reinitialize() → INITIALIZED (не ACTIVE; epoch сохранён;
    state_version+1); событие новой эпохи до активации → NO_ACTIVE_TARGET
    ("INITIALIZED"); явное activate() → ACTIVE; финальный батч: события новой
    эпохи A (seq=1..K) приняты, событие старой эпохи A → H3_REJECTED
    OutOfOrderEvent; итог A: state_version == (1+M)+1 (reset) +1 (reinit) +K;
    trace содержит запись "reset" trigger="event" В КОНЦЕ (append-only,
    история фазы 1 сохранена); итог B не изменён фазой 2.
64. **Snapshot/restore с RESET-политикой (переработан, CORRECTION R-3):**
    (a) snapshot обоих экземпляров до dispatch; restore в заранее подготовленные
    копии (CREATED→initialize→INITIALIZED); restore НЕ активирует (статус
    INITIALIZED — контракт H.3) → ЯВНАЯ активация → продолжение dispatch —
    идентичные результаты (инвариант «восстановление для правильной пары» +
    явная активация после restore). (b) RESET-негатив (обязательный):
    snapshot экземпляра в статусе RESET (после RESET_REQUESTED) несёт
    lifecycle_status="RESET" → restore такого конверта в подготовленную копию
    → InvalidLifecycleTransition (RESET вне SNAPSHOT_STATUSES_RESTORE_ALLOWED,
    lifecycle.py:158-162; «восстанавливать нечего» — lifecycle.py:174-177);
    restore В RESET-экземпляр (цель не INITIALIZED) → InvalidLifecycleTransition
    (RESTORE_TARGET_STATUS, lifecycle.py:155); ни одна из попыток restore НЕ
    изменяет статус/состояние целей; после reinitialize() snapshot имеет
    статус INITIALIZED и восстанавливается штатно (без активации).

**I. Детерминизм (test_i, сценарии 65-68):**
65. Повторное выполнение ОДНОГО И ТОГО ЖЕ набора входных событий с одинаковыми
    исходными состояниями даёт побитово идентичный результат: порядок
    обработки, runtime states, execution traces, итоговые state_sha256,
    ПОЛНЫЙ состав outcomes (включая reason_code отказов доставки).
66. Interleaved == solo: per-instance результат при совместном прогоне в одном
    батче == результат solo-прогона того же экземпляра (прецедент H.3
    test_g_determinism, поднят на уровень оркестрации); в variant с RESET:
    совместный прогон с RESET одного экземпляра == комбинация solo-прогонов
    (P-5/P-6).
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
73. **Запрет скрытых lifecycle-переходов (расширен, CORRECTION R-5):**
    `\.start\(` встречается ТОЛЬКО в lifecycle_controller.py и тестах
    (сборщик/диспетчер/цикл не активируют); `\.initialize\(` — ТОЛЬКО в
    assembler.py (шаг 9, свежесозданный CREATED-экземпляр),
    lifecycle_controller.py (reinitialize) и тестах; `\.reset\(` — НОЛЬ
    вхождений в нетестовом коде пакета (никто не сбрасывает экземпляры);
    `\.resume\(|\.pause\(|\.complete\(|\.fail\(` — НОЛЬ вхождений в
    нетестовом коде пакета. CORRECTION C-3/R-5 enforcement.
74. Тестовые источники runtime_orchestration/tests/ не содержат
    register_initial_catalog (fixture-only среда, CORRECTION C-4 enforcement).

**K. Детерминированное слияние потоков и неоднозначная доставка (test_k,
сценарии 75-84; CORRECTION T-1/T-2):** алгоритм слияния §8.2, таблица
нарушений входных инвариантов, перехват AmbiguousDispatchError (§8.3 шаг 3)
и словарь reason_code §8.6.4. Каждый сценарий явно фиксирует: H.5 НЕ изменяет
семантику H.3 — ожидаемые отказы суть исходные классы H.3
(DuplicateEvent/OutOfOrderEvent) или reason_code гейта доставки; слияние —
устройство ПОРЯДКА, а не валидации или lifecycle.
75. Один поток, инверсия времени: `seq=1, time=10:01`; `seq=2, time=10:00`
    (один instrument/run/epoch; адресат ACTIVE). Проверить: порядок обработки
    == sequence-порядку (1, затем 2) — НЕ порядку времени (нет молчаливой
    перестановки — G-1); исход seq=1 — OK; исход seq=2 — failed,
    reason_code=H3_REJECTED, error содержит OutOfOrderEvent (проверка №9 H.3,
    instance.py:462-471: time убывает); порядок доказуем по
    state_version_after исходов и execution_trace (запись seq=1 до отказа
    seq=2); состояние экземпляра осталось на seq=1.
76. Два независимых потока с пересекающимися timestamp (например,
    instrument "sber": 10:00, 10:02; instrument "gazp": 10:01, 10:03; по
    одному ACTIVE-экземпляру). Проверить детерминированный межпоточный
    порядок: фактический порядок обработки == порядку слияния §8.2 (для
    согласованных входов == прежней сортировке K(e) — G-6); per-instance
    результаты == solo-прогонам (interleaved == solo); обратный порядок
    входа даёт тот же порядок и те же исходы.
77. Одинаковые timestamps в разных потоках: (a) разные инструменты с равным
    event_time; (b) один инструмент, два прогона с равным event_time.
    Проверить stable tie-break по цепочке M: (instrument_id,
    execution_run_id, stream_epoch, sequence_number, event_id); обратный
    порядок входа и N перестановок → идентичный порядок обработки и
    идентичные исходы (G-2).
78. Нарушения входных инвариантов — согласованное fail-closed поведение
    с учётом H.3 (таблица §8.2): (a) повтор sequence (seq=2 дважды,
    разные event_ids): оба доставлены в порядке (sequence_number,
    event_id); второй → H3_REJECTED (OutOfOrderEvent — проверка №8:
    ожидается last+1); состояние не изменилось; (b) пропуск sequence
    (seq=1, seq=3 в новом потоке): seq=1 → OK; seq=3 → H3_REJECTED
    (OutOfOrderEvent: ожидается 2) — И кросс-батчевое продолжение
    (батч 1: seq=1,2 → батч 2: seq=3,4) принимается полностью: слияние
    НЕ отвергает «дыры» заранее (курсор H.3 — единственный арбитр, G-3);
    (c) нарушение stream_epoch: событие старой эпохи после повторной
    активации → H3_REJECTED (OutOfOrderEvent — проверка №6); до
    активации → NO_ACTIVE_TARGET (гейт); ни один случай не обработан
    молча (G-4); все вердикты — H.3 или гейт (G-7).
79. Воспроизводимость: повторный запуск ОДНОГО И ТОГО ЖЕ входного набора
    (свежие идентичные экземпляры, детерминированные id) → идентичный
    порядок обработки и ПОЛНЫЙ состав исходов (включая reason_code всех
    отказов); N перестановок входа → идентичные порядок, исходы,
    state_sha256, execution_trace (усиление 51/65 для алгоритма слияния —
    G-2; включая вариант с несогласованными метками времени из 75).
80. Неоднозначная доставка: два ACTIVE-экземпляра на одном
    (instrument, run) с разными definition/profile (легально по H.3 —
    конструирование как в 43); одно событие через цикл → РОВНО один
    исход: reason_code="AMBIGUOUS_TARGET", accepted=False,
    runtime_instance_id=None, kind=None, state_version_after=None,
    stream_epoch_after=None; error содержит event_id и ОТСОРТИРОВАННЫЙ
    кортеж ОБОИХ кандидатов (T-2; точка raise — диспетчер §8.4, точка
    перехвата — цикл §8.3 шаг 3).
81. Продолжение после ambiguous: батч [ambiguous-событие инструмента X;
    независимое событие инструмента Y с единственным корректным адресатом]
    → исход ambiguous-события AMBIGUOUS_TARGET; событие Y обработано
    успешно (accepted=True, reason_code="OK", state_version вырос,
    trace дополнен); батч не прерван; processed_count == 2.
82. Ровно один исход на событие: батч из K событий разных
    инструментов/потоков, одно из которых ambiguous → каждое входное
    событие даёт РОВНО один исход: processed_count == K;
    len(outcomes) == K; РОВНО один исход с AMBIGUOUS_TARGET; остальные —
    согласно своим доставкам; ни одного дубликата исхода и ни одной
    потери (P-7 + T-2); порядок исходов == порядку слияния §8.2.
83. Отсутствие случайного выбора: после ambiguous-события ОБОИХ кандидатов
    state_version/trace/state_sha256 НЕ изменились (событие никому не
    передано); targets_for(event) возвращает ОБОИХ кандидатов
    (сортированный кортеж — неоднозначность выявляется, не «разрешается»);
    повторный прогон того же батча → идентичный исход AMBIGUOUS_TARGET с
    идентичным кортежем кандидатов (детерминизм, не «первый побеждает»).
84. Словарная согласованность reason_code и ПОРЯДОК ПЕРЕХВАТА (статическая
    проверка, стиль группы J; порядок перехвата — CORRECTION T-2.1):
    (a) AmbiguousDispatchError несёт reason == "AMBIGUOUS_TARGET",
    DispatchError несёт reason из {"NO_INSTANCE_FOR_KEY",
    "NO_ACTIVE_TARGET"} (§6.1); (b) ТЗ §8.6.4 содержит все пять кодов
    словаря (OK, H3_REJECTED, NO_ACTIVE_TARGET, NO_INSTANCE_FOR_KEY,
    AMBIGUOUS_TARGET) и матрица приёмки содержит строки 80-84; (c) ни один
    компонент пакета не формирует reason_code вне закрытого словаря
    (структурная проверка исходников); (d) тесты 80-83 используют код
    AMBIGUOUS_TARGET исключительно из словаря; (e) AmbiguousDispatchError
    является подклассом DispatchError (проверка иерархии errors.py:
    issubclass(AmbiguousDispatchError, DispatchError) — объявление §6.1);
    (f) в исходнике event_loop.py специальная ветка перехвата
    AmbiguousDispatchError стоит РАНЬШЕ общей ветки DispatchError
    (структурная проверка порядка except-веток, стиль AST-сценария 73 —
    T-2.1: общий обработчик не перехватывает подкласс первым);
    (g) cross-проверка с динамикой группы K: ambiguous-событие даёт РОВНО
    ОДИН исход reason_code="AMBIGUOUS_TARGET" с error, содержащим event_id
    и отсортированный кортеж кандидатов (сценарий 80), следующие
    независимые события батча продолжают обрабатываться (81-82) —
    поведение достижимо ТОЛЬКО при соблюдении (f); нарушение (e) или (f)
    — несоответствие ТЗ, приёмка невозможна.

## 12. ACCEPTANCE CRITERIA

1. Все 84 сценария §11 зелёные (артефакт TEST_RESULTS_H5.txt с полными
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
   (§5), формальный алгоритм детерминированного слияния потоков (§8.2, T-1)
   с обоснованием tie-break и таблицей нарушений входных инвариантов,
   lifecycle orchestration (§7), RESET-оркестрацию и политику недоставляемых
   событий (§8.6) и совместимость с коллизией нумерации (§14).
10. **(R-серия)** RESET-семантика согласована: §8.6 не противоречит §7 и
    фактическому lifecycle-контракту H.3; сценарии 54/55/63/64 проверяют
    РЕАЛЬНЫЕ переходы H.3 (RESET_REQUESTED→RESET→INITIALIZED→ACTIVE);
    редакция не предполагает автоматического продолжения после RESET
    (автоактивации/авто-реинициализации/скрытых переходов нет — AST-сценарий
    73 и свойство 10 §7); ни один компонент H.5 не удерживает события между
    батчами (Политика R-1, §8.6.3); каждый отказ доставки явен
    (reason_code §8.6.4).
11. **(T-серия, CORRECTION T-1/T-2/T-2.1)** Ordering и error-handling согласованы:
    (a) алгоритм §8.2 сохраняет sequence-порядок внутри потока ВСЕГДА и
    детерминирован между потоками (сценарии 75-79); (b) несогласованные
    sequence/timestamp/epoch не обрабатываются молча — каждый даёт явный
    исход с арбитром H.3 или гейтом (таблица §8.2, сценарий 78); (c)
    AmbiguousDispatchError всегда преобразуется в РОВНО один per-event исход
    AMBIGUOUS_TARGET (сценарии 80-82); после ambiguous-события независимые
    события продолжают обрабатываться, состояния кандидатов не изменены
    (сценарии 81-83); (d) AMBIGUOUS_TARGET присутствует в словаре §8.6.4 и
    в матрице приёмки (сценарий 84); (e) решения редакции 3 (серия R)
    сохранены без изменений; (f) порядок перехвата исключений доставки
    зафиксирован (T-2.1): специальная ветка AmbiguousDispatchError
    обрабатывается РАНЬШЕ общей ветки DispatchError (§8.3 шаг 3; сценарий
    84 (e)-(f)); AMBIGUOUS_TARGET не попадает в общий обработчик как
    NO_INSTANCE_FOR_KEY/NO_ACTIVE_TARGET.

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
   AST-сценарием 73 сразу; reinitialize() — R-5).
5. bar_source.py + тесты G.
6. dispatcher.py + тесты E (включая reason_code-исходы отказов — R-6).
7. event_loop.py + тесты F (слияние потоков §8.2, tie-break, дубли/
   устаревшие, RESET-цепочка 54, изоляция 55, политика недоставляемых
   R-1) + тесты K (сценарии 75-84: слияние T-1, перехват
   AmbiguousDispatchError T-2).
8. End-to-end H (включая RESET-продолжение 63 и RESET-политику restore 64)
   + детерминизм I.
9. AST-безопасность J (включая расширенный 73 — запрет скрытых lifecycle-
   переходов).
10. Документация + манифесты + отчёты; полная регрессия + неизменность базы +
    упаковка ZIP.

---

## Приложение А. Реестр коррекций

### Реестр коррекций, вошедших в редакцию 4 (серия T)

| ID | Кратко | Разделы |
|---|---|---|
| T-1 | §8.2 переработан: детерминированное слияние потоков (Вариант B) вместо глобальной сортировки K(e) — устранено противоречие «event_time первым компонентом vs сохранение sequence-порядка внутри потока»; алгоритм пошагово, гарантии G-1…G-7, таблица нарушений входных инвариантов, отказ от Варианта A (D-1…D-5); R-2 сохранён (G-5) | §1, §8.1, §8.2, §11 (75-79), §12.11 |
| T-2 | Закреплена единственная точка перехвата AmbiguousDispatchError — SequentialEventLoop (§8.3 шаг 3): РОВНО один per-event исход reason_code=AMBIGUOUS_TARGET, продолжение батча, без выбора кандидата, без вторых исходов; диспетчер — точка raise с сортированным списком кандидатов; DispatchError получил машиночитаемый атрибут reason | §6.1, §8.3, §8.4, §8.6.4, §8.6.5, §11 (80-84), §12.11 |
| T-2.1 | Зафиксирован ОБЯЗАТЕЛЬНЫЙ порядок перехвата исключений доставки (§8.3 шаг 3): специальная ветка AmbiguousDispatchError — ПЕРВОЙ (РОВНО один исход AMBIGUOUS_TARGET), общая ветка DispatchError — ЗАТЕМ (NO_INSTANCE_FOR_KEY/NO_ACTIVE_TARGET); причина: AmbiguousDispatchError — подкласс DispatchError (§6.1), общий обработчик «первым» сделал бы специальную ветку недостижимой; порядок проиллюстрирован псевдокодом (имена функций — пример, не требование); эквивалентный механизм допустим только при гарантии, что AMBIGUOUS_TARGET не попадает в общий обработчик; сценарий 84 расширен проверками (e) иерархия подкласса, (f) порядок except-веток, (g) cross-проверка с 80-82 | §8.3, §11 (84), §12.11, Приложение А |

### Реестр коррекций, вошедших в редакцию 3 (серия R)

| ID | Кратко | Разделы |
|---|---|---|
| R-1 | Политика «контролируемый отказ без удержания» для событий до повторной активации; отказ от буферизации (F-1…F-5) | §8.3, §8.6.2, §8.6.3, §2.2 |
| R-2 | Фиксация «сортировка не выполняет lifecycle-переходы»; позиция RESET_REQUESTED в K(e) | §8.2 (свойство 5, tie-break) |
| R-3 | Переработка §8.3: RESET_REQUESTED → RESET → экземпляр не адресуем; разделение вердиктов H.3 и гейта доставки; изоляция RESET | §8.1, §8.3, §8.5, §11 (54/55/63/64) |
| R-4 | Диспетчер: сообщение отказа содержит фактические статусы; диспетчер не выполняет переходов | §8.4, §11 (38, 46) |
| R-5 | RuntimeLifecycleController.reinitialize (RESET→INITIALIZED) как единственное место повторной инициализации; запрет `\.reset\(` в нетестовом коде | §7, §11 (73), §12.10 |
| R-6 | DispatchOutcome: reason_code (закрытый словарь), stream_epoch_after, Optional-поля отказов доставки | §8.3, §8.4, §8.6.4, §11 (40, 44, 52) |
| R-7 | Мандаты: NO AUTOMATIC LIFECYCLE TRANSITIONS, NO EVENT BUFFERING BETWEEN BATCHES | §0, §2.2 |
| R-8 | Критерий приёмки RESET-согласованности | §12.10 |

Коррекции редакции 2 (C-1…C-12) сохранены в силе без изменений.
