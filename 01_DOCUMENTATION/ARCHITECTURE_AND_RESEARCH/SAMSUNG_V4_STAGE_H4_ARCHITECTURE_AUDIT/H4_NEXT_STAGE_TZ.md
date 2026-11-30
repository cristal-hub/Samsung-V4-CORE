# SAMSUNG V4 — STAGE H.5
# RUNTIME ASSEMBLY & EVENT ORCHESTRATION
## Техническое задание для исполнителя

**Основание:** H4_ARCHITECTURE_AUDIT.md (2026-12-01), H4_NEXT_STAGE_RECOMMENDATION.md, H4_IMPLEMENTATION_GAP_MATRIX.md.
**База:** репозиторий Samsung-V4-CORE, commit `7f69fbac6c0dc6b762716010beb955f0f450b92e` (H.2 integration `4df57c1b…`, H.3 final trace correction `e85f40e2…`, Stage A bridge SHA `94330280…` — все три якоря проверены аудитом).
**Тип:** реализация (ZIP-поставка). **GitHub не трогать: никаких коммитов/веток/загрузок.**

---

## 0. ГЛАВНЫЕ МАНДАТЫ

```text
NO STRATEGY LOGIC CHANGES
NO NEW INDICATORS / FILTERS
NO PARAMETER OPTIMIZATION
NO PORTFOLIO / RISK / POSITION / ORDER / EXECUTION LOGIC
NO NETWORK / BROKER / LIVE ORDERS / REAL MONEY
NO FORCE_TRADE
NO MODIFICATION OF ACCEPTED PACKAGES (candidate/, H.2, H.3, 01_DOCUMENTATION)
FAIL-CLOSED EVERYWHERE
DETERMINISM ONLY (no system time, no randomness in execution)
```

## 1. ЦЕЛЬ

Создать интеграционный слой, который соединяет принятые компоненты H.2 (Definition/Profile/Passport/Registry/ActiveSelection) и H.3 (RuntimeManager/RuntimeInstance/RuntimeEvent) в исполняемую цепочку «выбор → сборка → идентичность прогона → доставка событий → изолированное исполнение», не изменив ни одного принятого файла и не дублировав ни одного принятого контракта.

## 2. SCOPE

### 2.1. Входит (создаётся)

1. **RunSpec + ExecutionRunRegistry** — документ идентичности прогона и write-once реестр прогонов.
2. **RuntimeAssembler** — сборка RuntimeInstance из артефактов H.2 и H.3 по выбору профиля (ActiveSelection) с полным использованием принятых проверок.
3. **EventDispatcher (MultiInstanceCoordinator)** — детерминированная маршрутизация RuntimeEvent к экземплярам по (instrument_id, execution_run_id).
4. **InMemoryBarSource** — минимальный детерминированный источник событий из переданной последовательности баров (без сети, без часов).
5. **Package `runtime_orchestration`** (новый, единственный новый код-пакет) + тесты + документация + манифесты.

### 2.2. НЕ входит (явные запреты)

- Исполнение entry/exit-логики definition (Decision Engine) — следующий этап.
- Portfolio, Risk, позиции, ордера, исполнение заявлений, комиссии/спред/проскальзывание.
- Реальные провайдеры данных, загрузка исторических данных, парсеры внешних форматов (CSV/API).
- Изменение `candidate/`, H.2, H.3, 01_DOCUMENTATION (в т.ч. «улучшающая» правка замеченного аудитом `validators/__init__.py` — не делать).
- Перенос кода из legacy-монолита; переписывание H.2/H.3 «ради стиля».
- Любые абстракции без конкретного назначения из этого ТЗ.
- Асинхронность/потоки: всё синхронно и однопоточно (соответствует модели H.3).

## 3. АРХИТЕКТУРНЫЕ ТРЕБОВАНИЯ

1. **Только stdlib** в новом коде (прецеденты H.2/H.3; AST-тест обязателен).
2. **Повторное использование, не дублирование:** сборка обязана пройти через `verify_passport` (H.2), `validate_profile` (H.2), `RuntimeManager.create_instance` (H.3). Запрещено копировать/повторно реализовывать любые проверки — контролируется AST-тестом по образцу `test_no_duplicate_contract_classes_in_h3_sources`.
3. **Fail-closed:** неизвестная стратегия/профиль/инструмент, отсутствие активного выбора (NoActiveSelectionError), недоступный паспорт/реестр, неразрешённый адресат события — контролируемые ошибки, никакой молчаливой подстановки дефолтов.
4. **Детерминизм:** никаких datetime.now/random в коде исполнения; все метки — из данных (event_time баров) или из явных аргументов. Допустимая точка системного времени — одна функция метаданных RunRegistry (по прецеденту active_selection/log.py), НЕ участвующая в исполнении.
5. **Изоляция:** диспетчер не хранит общего изменяемого состояния стратегий; состояние живёт в экземплярах. Маршрутизация — по ключам identity, порядок обхода инструментов не влияет на результат любого экземпляра (тест).
6. **append-only/write-once:** реестр прогонов и его артефакты не перезаписываются (validators.persistence H.2 повторно использовать).
7. **Иммутабельность:** все наружные структуры — deep_freeze (validators.immutability H.2).
8. **Раскладка:** новый пакет `runtime_orchestration/` кладётся в КОРЕНЬ репозитория рядом с `candidate/` и `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/`; импорты H.2/H.3 — абсолютные, как в H.3 (путь разрешения через корень базы — тот же контракт conftest/предков; conftest нового пакета повторяет трёхраскладочный поиск H.3 и SHA-гейт `41da2575…`).

## 4. ТОЧНЫЕ КОНТРАКТЫ (обязательные сигнатуры)

### 4.1. Ошибки (`runtime_orchestration/errors.py`)

База `RuntimeOrchestrationError(Exception)`. Классы (минимум):
- `AssemblyError` — сборка невозможна (артефакты несовместимы/неполны);
- `RunIdentityError` — невалидный/конфликтующий execution_run_id/RunSpec;
- `RunNotFoundError` — прогон не зарегистрирован;
- `DispatchError` — доставка невозможна (нет экземпляра для адресата);
- `AmbiguousDispatchError(DispatchError)` — несколько экземпляров под один ключ без явного выбора;
- `BarSourceError` — источник баров невалиден (структура/геометрия/пустота);
- `OrchestrationStateError` — операция в недопустимом состоянии реестра/диспетчера.
Все сообщения — с причиной и контекстом (прецедент H.3 errors.py).

### 4.2. RunSpec (`runtime_orchestration/run_registry.py`)

```python
@dataclass(frozen=True)
class RunSpec:                       # сборка только через RunSpecBuilder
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
    data_source_id: str              # идентификатор набора данных/источника
    created_at_utc: str              # метаданные (не входит в run identity payload)

    def identity_payload(self) -> dict       # без created_at_utc (прецедент profile_hash)
    def run_spec_sha256(self) -> str         # canonical_sha256(identity_payload())
```

```python
class ExecutionRunRegistry:
    def __init__(self, *, id_generator: Callable[[], str] | None = None) -> None
        # по умолчанию uuid4-based "run_"-генератор; допускается SequentialIdGenerator-аналог H.3
    def register(self, spec: RunSpec) -> str              # уникальность execution_run_id обязательна
    def require(self, execution_run_id: str) -> RunSpec   # RunNotFoundError
    def has(self, execution_run_id: str) -> bool
    def snapshot(self) -> Mapping[str, Mapping[str, Any]] # read-only deep-frozen копия
    def save_directory(self, directory: str) -> list[str] # write-once дамп через validators.persistence
```

**Правило уникальности:** `execution_run_id` уникален в реестре; повторная регистрация — RunIdentityError. RunSpec можно собрать ТОЛЬКО из фактических артефактов (см. 4.3) — расхождение любого хеша с артефактом = AssemblyError.

### 4.3. RuntimeAssembler (`runtime_orchestration/assembler.py`)

```python
class RuntimeAssembler:
    def __init__(self, *, definitions: DefinitionStore,
                 profiles: ProfileStore,
                 selection: ActiveSelectionManager,
                 specification_registry: BlockRegistry,
                 executive_registry: ExecutiveBlockRegistry,
                 run_registry: ExecutionRunRegistry) -> None: ...

    def assemble(self, *, instrument_id: str,
                 execution_run_id: str | None = None,
                 strategy_id: str | None = None,
                 profile_id: str | None = None,
                 profile_version: str | None = None,
                 scope: str = "INSTRUMENT") -> AssemblyResult:
        """Порядок (fail-closed, каждый шаг через ПРИНЯТЫЙ контракт):
        1) разрешение выбора: profile_id задан явно ИЛИ ActiveSelectionManager
           current_for_instrument(instrument)/current_global(scope=GLOBAL);
           отсутствие выбора -> NoActiveSelectionError (проброс);
        2) definition = DefinitionStore.require(strategy_id выбранного профиля,
           точная версия; несовпадение -> AssemblyError);
        3) profile = ProfileStore.require(...); ПОЛНАЯ validate_profile
           В МОМЕНТ СБОРКИ (прецедент ActiveSelectionManager.activate);
        4) passport = build_passport(definition, specification_registry) —
           сборка заново из definition+реестра (никаких «принесённых» паспортов);
           verify_passport обязателен;
        5) instance = RuntimeManager.create_instance(...) — все проверки H.3;
        6) RunSpec из фактических хешей (definition_sha256(),
           validated.profile_hash, validated.config_hash,
           passport.passport_sha256, specification_registry.catalog_sha256())
           + регистрация в run_registry (execution_run_id: явный или
           сгенерированный; конфликт -> RunIdentityError);
        7) instance.initialize() — сборщик возвращает экземпляр в INITIALIZED
           (активация start() — решение владельца цепочки, НЕ сборщика)."""

@dataclass(frozen=True)
class AssemblyResult:
    instance: RuntimeInstance
    run_spec: RunSpec
    selection: SelectionRecord | None      # если выбор пришёл из ActiveSelection
```

**Запрет:** Assembler НЕ принимает готовый passport как аргумент (только строит), НЕ вычисляет хеши самостоятельно (только из артефактов), НЕ меняет lifecycle дальше initialize().

### 4.4. EventDispatcher (`runtime_orchestration/dispatcher.py`)

```python
class EventDispatcher:
    def __init__(self, *, instances: Mapping[str, RuntimeInstance],
                 run_registry: ExecutionRunRegistry) -> None: ...
        # instances: ключ = runtime_instance_id

    def dispatch(self, event: RuntimeEvent) -> "list[DispatchOutcome]":
        """Адресаты = все экземпляры, у которых instrument_id == event.instrument_id
        И execution_run_id == event.execution_run_id (реестр+instance identity).
        Правила:
        - 0 адресатов -> DispatchError (fail-closed; событие НЕ отбрасывается молча);
        - 1 адресат -> instance.process_event(event); отказ -> DispatchOutcome(failed, error);
        - >1 адресатов -> AmbiguousDispatchError (конфликт идентичности не маскируется);
        - порядок обхода адресатов — отсортированный по runtime_instance_id (детерминизм);
        - диспетчер НЕ изменяет событие и НЕ хранит его."""

@dataclass(frozen=True)
class DispatchOutcome:
    runtime_instance_id: str
    accepted: bool
    kind: str                  # "event" | "reset"
    state_version_after: int
    error: str | None
```

Методы запроса: `targets_for(event) -> tuple[str, ...]` (сортированный кортеж), `instance_ids() -> tuple[str, ...]`.

### 4.5. InMemoryBarSource (`runtime_orchestration/bar_source.py`)

```python
class InMemoryBarSource:
    def __init__(self, *, instrument_id: str, execution_run_id: str,
                 stream_epoch: int = 1,
                 source: str = "in_memory_bars",
                 open_session: bool = True,
                 close_session: bool = True) -> None: ...

    def load_bars(self, bars: Sequence[Mapping[str, Any]]) -> None
        # строгая валидация КАЖДОГО бара схемой validate_bar_payload (events.py H.3),
        # дополнительное требование: строго возрастающие event_time (ISO-8601 UTC)
        # внутри набора; пустой набор -> BarSourceError

    def events(self) -> tuple[RuntimeEvent, ...]:
        """SESSION_STARTED (если open_session) + по BAR_CLOSED на каждый бар
        + SESSION_ENDED (если close_session); sequence_number = 1..N непрерывно;
        event_time = время бара (из данных); payload баров — точно по схеме H.3;
        instrumentation: instrument_id/execution_run_id/stream_epoch — как в __init__;
        идентичный вызов -> побитово идентичный кортеж событий."""
```

**Запреты:** никаких чтений файлов/сети; никаких часов; бар не «чинится» (fail-closed).

## 5. СПИСОК ФАЙЛОВ

### 5.1. Создаваемые (код)

```
runtime_orchestration/__init__.py          — экспорты публичного API
runtime_orchestration/errors.py
runtime_orchestration/run_registry.py      — RunSpec + ExecutionRunRegistry
runtime_orchestration/assembler.py         — RuntimeAssembler + AssemblyResult
runtime_orchestration/dispatcher.py        — EventDispatcher + DispatchOutcome
runtime_orchestration/bar_source.py        — InMemoryBarSource
runtime_orchestration/tests/__init__.py
runtime_orchestration/tests/conftest.py    — поиск базы H.2/H.3 (прецедент H.3 conftest) + SHA-гейт 41da2575… + fixture-среда (реестры/definition/profile/passport из примеров H.2 или canonical-фикстур H.3)
runtime_orchestration/tests/test_a_run_registry.py
runtime_orchestration/tests/test_b_assembler.py
runtime_orchestration/tests/test_c_dispatcher.py
runtime_orchestration/tests/test_d_bar_source.py
runtime_orchestration/tests/test_e_end_to_end.py
runtime_orchestration/tests/test_f_safety_ast.py
```

### 5.2. Создаваемые (документация/отчёты)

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

### 5.3. Изменяемые файлы

**НИ ОДНОГО.** Этап строго аддитивен. Если потребуется изменение принятого файла — BLOCKER, зафиксировать в отчёте, не реализовывать.

## 6. ТЕСТОВЫЕ СЦЕНАРИИ (минимальный защищаемый набор, ~34)

**A. RunRegistry (test_a):**
1. Регистрация/require/has; 2. дубликат execution_run_id → RunIdentityError; 3. неизвестный run → RunNotFoundError; 4. run_spec_sha256 детерминирован и не зависит от created_at_utc; 5. изменение любого хеш-поля меняет run_spec_sha256; 6. snapshot read-only (мутация → TypeError); 7. write-once дамп в каталог + перезагрузка; 8. невалидный execution_run_id (не snake_case) → RunIdentityError.

**B. Assembler (test_b):**
9. Полная сборка по явному profile_id: instance.lifecycle_status == INITIALIZED; RunSpec зарегистрирован; все 5 хешей RunSpec == фактическим хешам артефактов; 10. сборка через ActiveSelection (INSTRUMENT-выбор) — профиль разрешён из записи выбора; 11. отсутствие выбора → NoActiveSelectionError; 12. неизвестная стратегия/профиль/версия → AssemblyError (обёртка ошибок хранилищ); 13. несогласованный definition↔profile (чужая версия) → AssemblyError; 14. SPECIFIED-ONLY definition (без исполнительных реализаций) → UnsupportedBlock (проброс H.3); 15. конфликт execution_run_id (явный повтор) → RunIdentityError; 16. повторная сборка того же (definition, profile, instrument, run) → InvalidRuntimeIdentity (проброс H.3); 17. two instruments × two runs = 4 независимых экземпляра, у каждого свой RunSpec; 18. сборщик НЕ мутирует входные артефакты (deep-freeze проверка); 19. сборщик возвращает INITIALIZED, а не ACTIVE (start() вне сборщика).

**C. Dispatcher (test_c):**
20. Доставка к единственному адресату; outcome.accepted == True; state_version_after == 2 (после первого события); 21. неразрешённый адресат (чужой instrument/run) → DispatchError, событие не потеряно (исключение с event_id); 22. события run_a не доставляются экземпляру run_b и наоборот (по одному вызову dispatch на каждое событие — «диспетчер не broadcasting»); 23. порядок обхода не влияет на результат: dispatch(bars в разном порядке инструментов) — побитово те же state_sha256 каждого экземпляра, что и при solo-прогоне; 24. два экземпляра с одинаковым (instrument, run) → AmbiguousDispatchError (конструирование такого конфликта через прямую регистрацию — тест доказывает отказ); 25. отказ process_event (например DuplicateEvent) → DispatchOutcome(failed) с текстом ошибки, состояние экземпляра не изменилось.

**D. BarSource (test_d):**
26. Канонический набор 5 баров → ровно 7 событий (SESSION_STARTED + 5 BAR_CLOSED + SESSION_ENDED), sequence 1..7; 27. побитовая повторяемость events(); 28. бар с нарушенной OHLC-геометрией → BarSourceError; 29. немонотонное время баров → BarSourceError; 30. пустой набор → BarSourceError; 31. open_session=False/close_session=False убирают SESSION-события; 32. события проходят валидацию RuntimeEvent.from_mapping (совместимость со схемой H.3 — все 9 полей).

**E. End-to-end (test_e):**
33. Сборка 2 экземпляров (SBER/RunA, GAZP/RunB) → загрузка 2 независимых наборов баров → dispatch всех событий → у обоих экземпляров: lifecycle ACTIVE, state_version == N+1, trace длины N+2 (init-записей нет — только event-записи), побитовый replay второго прогона == первый (те же state_sha256 и trace); 34. snapshot→restore roundtrip: snapshot обоих экземпляров до dispatch, restore в заранее подготовленные копии, продолжение dispatch — идентичные результаты (инвариант «восстановление для правильной пары»).

**F. Safety AST (test_f):**
35. AST-скан `runtime_orchestration/`: запрещены импорты сети/процессов/брокера/pandas/numpy/threading, вызовы open/eval/exec/system/popen/environ, FORCE_TRADE-токен; 36. отсутствие дублирования контрактов: ни один класс/функция H.2/H.3 не переопределён в новом пакете (AST по образцу H.3); 37. единственная точка datetime.now (если используется) — функция метаданных RunRegistry; 38. исполнительная цепочка не содержит ордерных символов (order/sell/buy/position в API — запрет по образцу test_h_safety H.3).

## 7. ACCEPTANCE CRITERIA

1. Все 38 сценариев §6 зелёные (артефакт TEST_RESULTS_H5.txt с полными протоколами).
2. Прогон регрессии без изменений: H.2 = 159 passed + 1 skipped; H.3 = 150 passed (пути запуска — TEST_RUN_INSTRUCTIONS.md H.3).
3. Прогоны выполняются на **обоих** Python: 3.11.6 и 3.12.16 (минимум 3.12.16 + второй по доступности; недоступность версии фиксируется в отчёте честно).
4. `git status` исходного репозитория чист; SHA-256 всех файлов candidate/ + H.2 + H.3 совпадают с манифестами поставки (отчёт PREVIOUS_STAGES_IMMUTABILITY_REPORT_H5.txt: 0 расхождений).
5. SHA-256 якорей не изменились: strategy_api.py `94330280…`, strategy_definitions/model.py `41da2575…`.
6. Ни один принятый файл не изменён и не удалён; новые файлы — только из §5.
7. Все наружные структуры нового пакета deep-frozen; write-once соблюдён; fail-closed проверен негативными тестами.
8. README_STAGE_H5.md фиксирует: назначение, границы (что сознательно НЕ сделано), таблицу «контракт → источник», совместимость с коллизией нумерации (см. RECOMMENDATION §7).

## 8. SHA-256 / РЕГРЕССИЯ / ПОСТАВКА

- **SHA-256:** манифест всех новых файлов (пути относительно корня поставки); контроль неизменности базы — полный diff-список с 0 расхождений (как в PREVIOUS_STAGES_IMMUTABILITY_REPORT.txt H.3).
- **Regression requirements:** H.2 (159+1), H.3 (150) — неизменные результаты; новый suite — зелёный; никаких «известных падений» не допускается.
- **Формат поставки:** ОДИН ZIP в чат: папка `SAMSUNG_V4_STAGE_H5_RUNTIME_ORCHESTRATION/` с новым пакетом + все отчёты; GitHub не загружать, коммиты не создавать, исходный репозиторий не изменять.
- **Отчёт об изменениях:** список созданных файлов + подтверждение «0 изменённых/удалённых принятых файлов» + протоколы обеих версий Python.

## 9. ПОСЛЕДОВАТЕЛЬНОСТЬ РЕАЛИЗАЦИИ (рекомендуемая)

1. errors.py + run_registry.py + тесты A. 2. assembler.py + тесты B (сначала явный profile_id, затем ActiveSelection-путь). 3. bar_source.py + тесты D. 4. dispatcher.py + тесты C. 5. End-to-end E. 6. AST-безопасность F. 7. Документация + манифесты + отчёты. 8. Полная регрессия + неизменность базы + упаковка ZIP.
