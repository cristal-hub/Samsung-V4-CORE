# PRODUCTION BLOCKEXECUTOR ARCHITECTURE AUDIT

# SAMSUNG V4 CORE — HISTORICAL ENGINE — TASK HE-EXECUTOR-AUDIT-01

# READ-ONLY ARCHITECTURE AUDIT — NO IMPLEMENTATION

Базовая линия: `0652fe85148c0f181aae5871cdfef98ce8b93e20` (ветка main;
HEAD верифицирован, рабочее дерево чистое на момент аудита).

Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE
ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC EXECUTION
ACTIVATION.

Настоящий документ — архитектурный аудит. Ни один файл production-кода,
тестов или существующей документации не изменён; изменений контрактов,
стратегии, порогов и фильтров нет. Единственный созданный файл — этот.

---

## 0. Резюме

1. **BlockExecutor — это не класс для наследования, а frozen dataclass с
   callable-полем `execute`**
   (`Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/blocks.py:85-100`).
   В репозитории нет ни одного подкласса; «реализация» = собранный
   экземпляр dataclass, зарегистрированный в `ExecutiveBlockRegistry`.

2. **Production-исполнителей в репозитории нет** — по построению и
   fail-closed дизайну. Единственные реальные реализации — три
   fixture-блока (`runtime_test_blocks/technical.py`), подключённые
   HE-3 по умолчанию исключительно для проверки проводки контура
   (`historical_engine/virtual_integration.py:56-64, 505-512`).

3. **Путь к production-исполнителю протоколом предусмотрен и полностью
   описан существующими контрактами**: запись в каталоге блоков H.2 со
   статусом `IMPLEMENTED`/`TESTED`/`ENGINE_SUPPORTED` и
   `implementation_ref` (`block_registry/model.py:71-76, 23`,
   `blocks.py:22-25, 158-169`) + регистрация экземпляра `BlockExecutor`
   в `ExecutiveBlockRegistry`. Владелец подставляет свои реестры через
   `VirtualRunConfig.specification_registry / executive_registry`
   (`virtual_integration.py:264-270, 501-512`) — без изменения
   защищённых пакетов.

4. **Ключевое архитектурное исправление предлагаемой в задании
   диаграммы**: `RuntimeInstance` и `BlockExecutor` НЕ вызывают и не
   импортируют DecisionEngine/DecisionStream/SignalInterpreter/RiskGate/
   VPM/VirtualExecution/AuditLedger (проверено grep'ом по всем .py
   `Samsung_V4_STAGE_H3`: ноль вхождений). Весь downstream (H.6 →
   H.7.0 → H.7.1 → H.7.2.5 → H.7.3.1 → H.7.5 → H7.4) управляется
   `ExecutionCompositionRoot` (`virtual_execution/composition.py:269,
   _walk_event composition.py:494-532`), который потребляет результат
   `EventDispatcher`/`DispatchOutcome`. Это осознанная граница:
   исполнитель блока физически не может создать ордер или изменить
   позицию.

5. **`ExecutionConfig(execution_enabled=False)`** — единственный
   поведенческий гейт создания ордеров
   (`virtual_execution/engine.py:497-519`); HE-3 фиксирует False
   жёстко на трёх уровнях (`virtual_integration.py:160-163, 627-634,
   843-846, 937-940`), поле `execution_enabled` в `VirtualRunConfig`
   физически отсутствует. Вся предлагаемая работа с production
   executor'ами сохраняет это состояние без изменений.

---

## 1. Метод аудита

Проверялся исходный код (не документация) на базовой линии
`0652fe8`. Полностью прочитаны: `strategy_runtime/blocks.py`,
`strategy_runtime/instance.py`, `strategy_runtime/events.py`,
`strategy_runtime/identity.py`; `historical_engine/virtual_integration.py`
(995 строк); `historical_engine/event_driver.py` (контрактная шапка);
ключевые фрагменты `virtual_execution/composition.py` (run/_walk_event/
_risk_phase), `virtual_execution/models.py`, `block_registry/model.py`.
Слои H.6/H.7.0/H.7.1/H.7.2.5/H.7.3.1/H.7.4/H7.5-glue/H.5 инспектированы
по исходникам с фиксацией сигнатур и точных строк. Инвентарь исполнителей
— grep по всему репозиторию (`BlockExecutor`, `Executor`, `RUNTIME_TEST_
EXECUTORS`, `.register(`, `class .*Block`), исключая `__pycache__`.
Все утверждения снабжены `путь:строка`. То, что не подтверждено
исходниками, помечено UNKNOWN (§10).

---

## 2. §A. Текущая архитектура: фактический сквозной путь исполнения

### 2.1 Исправленная диаграмма

Предложенная в задании линейная цепочка
`HistoricalEventDriver → RuntimeInstance → BlockExecutor → DecisionEngine
→ …` уточняется: **RuntimeInstance/BlockExecutor — только верхний этаж**;
все нижележащие слои управляются `ExecutionCompositionRoot`, а не
runtime'ом:

```
HistoricalDataset (HE-1, только чтение)
        │
        ▼
HistoricalEventDriver (HE-2, historical_engine/event_driver.py)
  * порядок: (event_time UTC-мгновение, FIGI лексикографически) —
    event_driver.py:32-56; события передаются ПО ОДНОМУ
    (синглтон-батч, event_driver.py:58-64)
        │  singleton batch
        ▼
HistoricalExecutionSink (HE-3, virtual_integration.py:816-921)
  * композиция.run(events, mode="interleaved")
  * fail-closed: halted / не-delivered / DecisionJournal delivery_failure
    → остановка прогона (virtual_integration.py:869-893)
        │
        ▼
ExecutionCompositionRoot.run (H.7.5, virtual_execution/composition.py:372-437)
  * _run_interleaved: stream_merge → SequentialEventLoop.run([event])
    → EventDispatcher.dispatch → RuntimeInstance.process_event
        │
        ├─► RuntimeInstance.process_event (strategy_runtime/instance.py:395-541)
  │     * guards: ACTIVE / RuntimeEvent / instrument / execution_run /
  │       stream_epoch / duplicate / sequence / event_time (instance.py:405-471)
  │     * _execute_blocks (instance.py:601-670): ДЛЯ КАЖДОГО блока
  │       definition В ПОРЯДКЕ ОПРЕДЕЛЕНИЯ:
  │           BlockExecutionContext → executor.execute(context)
  │           → BlockExecutionResult(outputs, next_state)
  │       транзакционно: коммит состояния ТОЛЬКО после успеха ВСЕХ блоков
  │       (instance.py:501-519)
  │     → EventProcessingResult(kind, event_id, …, block_outputs)
        │
        ▼
ExecutionCompositionRoot._walk_event (composition.py:494-532) —
владелец ВСЕХ переходов downstream:
  1) DecisionInputAdapter.build_input → DecisionEngine.decide
     → DecisionResult (+DecisionJournal)        [H.6]
  2) _window_phase: fill outstanding-ордеров ПРЕДЫДУЩЕГО окна (ED-27,
     ДО advance)                                [H.7.5]
  3) DecisionStreamReader.consume → DecisionEvent/ResetNotice/…;
     SignalInterpreter.interpret → SignalRecord;
     RESET-протокол: interpreter/gate/vpm.apply_reset [H.7.0 / H.7.1]
  4) _advance_event → VirtualPositionManager.advance
     (ЕДИНСТВЕННОЕ подтверждение, PD-20)        [H.7.3.1]
  5) _risk_phase: fail-closed чтение Position View → RiskContext
     (composition.py:826-851) → RiskGate.check → RiskVerdict;
     при allowed → ExecutionEngine.process_allowed_decision
     → VirtualOrder | OrderNotCreatedOutcome    [H.7.2.5 / H.7.5]
        │  после каждого события
        ▼
observe_layer_records (DECISION_STREAM/SIGNAL/RISK/POSITION →
ledger.observe_many, virtual_integration.py:431-449) +
ExecutionAuditCoordinator.deliver (EXECUTION, ровно RECONCILED) →
AuditLedger (hash-chain)                     [H7.4 / glue]
        │
        ▼
DeliveryReport (HE-2) + finalize_audit() = reconcile_layers()
(virtual_integration.py:976-988)
```

### 2.2 Владение переходами

| Переход | Владелец (источник) |
|---|---|
| бар → RuntimeEvent (BAR_CLOSED) | `HistoricalEventDriver` + `InMemoryBarSource` (event_driver.py:66-77) |
| событие → экземпляр runtime | `EventDispatcher` (runtime_orchestration/dispatcher.py) → `RuntimeInstance.process_event` |
| событие → outputs блоков | `RuntimeInstance._execute_blocks` (instance.py:601-670); исполнители вызываются ЯВНО реестром |
| outputs → DecisionInput | `DecisionInputAdapter.build_input` (composition.py:509-512) |
| DecisionInput → DecisionResult | `DecisionEngine.decide` (decision_engine/decision_engine.py:428) |
| DecisionResult → DecisionEvent/Notice | `DecisionStreamReader.consume` (decision_stream/reader.py:558) |
| DecisionEvent → SignalRecord | `SignalInterpreter.interpret` (signal_interpretation/interpreter.py:208) |
| SignalRecord → RiskVerdict | `RiskGate.check` (risk_gate/gate.py:294) |
| подтверждение окна события | `VPM.advance` (virtual_position/manager.py:458) — единственное подтверждение, PD-20 |
| PERMITTED → ордер | `ExecutionEngine.process_allowed_decision` (virtual_execution/engine.py:469); гейт `execution_enabled` engine.py:497-519 |
| ордер → fill (следующее окно) | `ExecutionEngine.fill_outstanding_orders` (engine.py:1185) — шаг 2 `_walk_event` |
| fill → переход позиции | `VPM.apply` по ED-10 APPLY_OBLIGATION + `engine.confirm_fill_applied` (engine.py:2065) |
| все журналы → chain | `AuditLedger.observe/observe_many/reconcile` (audit_ledger/ledger.py:389, 406, 567) + `ExecutionAuditCoordinator.deliver` (execution_audit_glue/coordinator.py:250) |

**Следствие для production executor'ов**: исполнитель не владеет НИ
ОДНИМ из этих переходов. Его единственная роль — детерминированно
вычислить `outputs` (и `next_state`) для своего блока.

---

## 3. §B. Контракт BlockExecutor

### 3.1 Форма контракта (публичный API)

Источник: `strategy_runtime/blocks.py`. Экспорт:
`strategy_runtime/__init__.py:60-61, 107-108`.

```python
@dataclass(frozen=True)                       # blocks.py:85-100
class BlockExecutor:
    block_id: str
    block_version: str
    outputs: Tuple[str, ...]
    param_names: Tuple[str, ...]
    stateful: bool
    execute: Callable[[BlockExecutionContext], BlockExecutionResult]
    initial_state: Optional[Callable[[], Mapping[str, Any]]] = None
    description: str = ""
```

- Вход `BlockExecutionContext` (blocks.py:61-69): `block_instance`
  (BlockInstance H.2), `role` (BlockRole), `params` (Mapping —
  параметры ЭТОГО экземпляра блока), `event` (RuntimeEvent), `state`
  (Mapping — текущее состояние блока). Все поля иммутабельны.
- Выход `BlockExecutionResult` (blocks.py:72-82): `outputs` (ровно
  заявленные ключи), `next_state` (для stateful обязателен; для
  stateless запрещён).
- `execute` — чистая детерминированная функция (контракт шапки
  blocks.py:27-39): без системного времени, случайности, сети, файлов,
  брокерских обращений. **Ни ABC, ни подклассов**: реализация —
  экземпляр dataclass.

### 3.2 Входное событие (RuntimeEvent, events.py:182-355)

`event_id, event_type, instrument_id, event_time (ISO-8601 UTC),
sequence_number, payload, source, execution_run_id, stream_epoch`
(events.py:197-205). Закрытый набор типов (events.py:72-79):
`MARKET_DATA_UPDATE {price}`, `BAR_CLOSED {bar: open/high/low/close/
volume}` (строгая OHLC-валидация events.py:137-174), `SESSION_STARTED`,
`SESSION_ENDED`, `RESET_REQUESTED`. Payload-схемы строгие, неизвестные
ключи запрещены (events.py:321-343). Исторический режим HE-2/HE-3
доставляет только `BAR_CLOSED`.

### 3.3 Параметры

Параметры берутся из валидированного `ParameterProfile` H.2; ключи вида
`<instance_id>.<param>` группируются по экземпляру блока
(`instance.py:177-198`); параметры уровня definition блокам НЕ
передаются (они принадлежат Decision Engine — instance.py:183-185).
Покрытие `executor.param_names` профилем проверяется при сборке
экземпляра — `DefinitionProfileMismatch` (instance.py:271-278).

### 3.4 Жизненный цикл и владение состоянием

- **Регистрация** (создание): `ExecutiveBlockRegistry.register(executor,
  specification_registry=BlockRegistry)` — blocks.py:130-198 (см. 3.5).
- **Разрешение**: при `initialize()`/`reset()`/`restore_snapshot()`
  `RuntimeInstance._resolve_executors` требует зарегистрированную
  реализацию для КАЖДОГО блока definition (`instance.py:258-283`;
  отсутствие — `UnsupportedBlock`, instance.py:269-270).
- **Начальное состояние**: `executor.make_initial_state()` вызывается
  при `initialize()` (instance.py:301-306) и `reset()` (instance.py:369-
  374); состояние обязано быть безопасным JSON (blocks.py:109-116).
- **Исполнение**: на каждом событии — в порядке блоков definition
  (instance.py:611-622).
- **Владение состоянием**: состояние блока принадлежит
  `RuntimeState.block_states` экземпляра (ключ — `block.instance_id`);
  исполнитель ПОЛУЧАЕТ снимок (`context.state`) и ВОЗВРАЩАЕТ
  `next_state`; мутации состояния исполнителем не существует. Коммит —
  только экземпляром, транзакционно: `new_state.integrity_check` →
  замена (instance.py:501-519); при отказе — состояние ровно прежнее.
- **Снапшот/восстановление**: `snapshot()`/`restore_snapshot()`
  (instance.py:674-754) — состояние исполнителей восстанавливается
  вместе с состоянием экземпляра; restore только в подготовленный
  INITIALIZED-экземпляр, статусы snapshot только INITIALIZED/ACTIVE/
  PAUSED, restore никогда не меняет lifecycle_status.

### 3.5 Регистрация (fail-closed цепочка, blocks.py:130-198)

По порядку: (1) тип — `ExecutiveBlockRegistrationError`; (2) пара
`(block_id, block_version)` обязана существовать в реестре
спецификаций H.2 — иначе `UnsupportedBlock` (150-157); (3) статус
`SPECIFIED` — отказ (158-163); (4) статус `REGISTERED` без
`fixture/implementation_ref` — отказ (164-169); (5) `stateful`
реализации обязан совпадать со спецификацией (170-175); (6) `outputs`
и `param_names` реализации не выходят за объявленные спецификацией
(176-189); (7) повторная регистрация — отказ, «тихой замены не
существует» (190-195); (8) dry-run `make_initial_state()` (196).

**Исполнимые статусы спецификации** (blocks.py:22-25;
`block_registry/model.py:71-83`): `fixture=True` (тестовые) либо
`IMPLEMENTED` / `TESTED` / `ENGINE_SUPPORTED` — статусы требуют
`implementation_ref` (model.py:23, 163-164). Это и есть документом
предусмотренный путь production-блока.

### 3.6 Семантика ошибок

- Любое исключение исполнителя → `BlockExecutionError`
  (instance.py:621-629); не-`BlockExecutionResult`, расхождение ключей
  outputs, не-JSON outputs/next_state, `next_state` у stateless — тоже
  `BlockExecutionError` (instance.py:630-668).
- Следствие: событие отклоняется ЦЕЛИКОМ, состояние/trace/state_version
  остаются прежними, экземпляр остаётся ACTIVE; повторная доставка
  event_id разрешена после устранения причины (шапка instance.py:43-50).
- `StateIntegrityError` при коммите — экземпляр немедленно FAILED
  (instance.py:509-518); продолжение исполнения запрещено.

### 3.7 Детерминизм

Требования контракта (blocks.py:27-36) + механизмы H.3: время только из
`event_time` события (instance.py шапка 53-55); никакой случайности,
файлов, сети, окружения в исполнении; все метки — из контракта события.
Проверка JSON-безопасности outputs/состояния — `validate_json_value`
(instance.py:642-661).

### 3.8 Зависимости исполнителя

Исполнитель видит ТОЛЬКО: payload события, параметры профиля, своё
состояние и метаданные блока. Импортировать decision/risk/position/
execution-слои ему не нужно и протоколом не предусмотрено: реальный
прецедент (`runtime_test_blocks/technical.py:25-26`) — импорт только
`strategy_runtime.blocks`. Границы закреплены AST-тестами
(`runtime_orchestration/tests/test_j_safety_ast.py:51` запрещает
дублирование контрактов; границы слоёв H.7 закреплены аналогичными
тестами в `virtual_position/tests/test_group_g_boundaries_ast.py`,
`audit_ledger/tests/test_group_g_boundaries_ast.py:140`).

### 3.9 Публичное и внутреннее

Публичный API: `BlockExecutor`, `BlockExecutionContext`,
`BlockExecutionResult`, `ExecutiveBlockRegistry` (+ `RuntimeManager`/
`RuntimeInstance`/`RuntimeEvent`/`RuntimeInstanceIdentity`). Внутреннее
(не для исполнителей): структура `RuntimeState.block_states`, формат
append-only trace-журнала экземпляра (instance.py:756-788), механизм
integrity_check, детали restore-политики.

---

## 4. §C. Инвентарь существующих исполнителей

Реальные реализации протокола — **ровно 3** (все — экземпляры
`BlockExecutor`; подклассов нет). Плюс отрицательные тестовые
экземпляры. Классификация проверена по расположению, назначению и
точкам регистрации.

| # | Экземпляр / (block_id) | Путь | Классификация | Назначение | Зависимости | Состояние | Переиспользование в production | Основание |
|---|---|---|---|---|---|---|---|---|
| 1 | `CONST_OUTPUT_EXECUTOR` (`test_const_output` 1.0.0) | `Samsung_V4_STAGE_H3/.../runtime_test_blocks/technical.py:50` (execute `_const_execute` :41-47) | **test-only / fixture** | константный выход `{"value": params["value"]}` — технический блок-проводка | только `strategy_runtime.blocks` (stdlib) | stateless | НЕТ | префикс `test_`, `fixture=true` в каталоге (`runtime_test_blocks/data/runtime_test_fixture_catalog_v1.json:16,51,95`), никакой торговой семантики |
| 2 | `LINEAR_COUNTER_EXECUTOR` (`test_linear_counter` 1.0.0) | technical.py:90 (`_counter_execute` :65-83, initial_state :86-87) | **test-only / fixture** | детерминированный счётчик `count += 1`, выход `{count, linear_value}` | только `strategy_runtime.blocks` | транзакционное `{"count": int}` через context/next_state | НЕТ | то же |
| 3 | `LAST_PRICE_DELTA_EXECUTOR` (`test_last_price_delta` 1.0.0) | technical.py:145 (`_delta_execute` :106-138, initial_state :141-142) | **test-only / fixture** | арифметическая дельта последней нормализованной цены на MARKET_DATA_UPDATE/BAR_CLOSED, выход `{delta}` | только `strategy_runtime.blocks` | `{"last_price", "updates"}` | НЕТ | то же |
| 4 | `phantom` + 6 экземпляров через `dataclasses.replace` | `Samsung_V4_STAGE_H3/.../tests/test_e_registry.py:129-198` | **tests-only** (негативные) | проверка отказов регистрации (без спецификации, SPECIFIED ONLY, REGISTERED-без-fixture, stateful-mismatch, лишние outputs/params, stateful без initial_state) | — | — | НЕТ | используются только этим тестом |

Контекстные объекты, которые НЕ являются исполнителями BlockExecutor
(другой слой, разные контракты): `ExecutionEngine` /
`VirtualExecutionEngine` (`virtual_execution/engine.py:167`,
псевдонимы `virtual_execution/__init__.py:119-120`) — исполнение
ордеров H.7.5; `HistoricalExecutionSink`/`VirtualHistoryRunner`/
`VirtualIntegrationBuilder` (`historical_engine/virtual_integration.py`)
— интеграционный клей HE-3; `HarnessEnv`
(`verification/h7_5_gate2_pre/gate2_harness/env.py:199`) и `H75Stack`
(`virtual_execution/tests/stack.py:381`) — тестовые контейнеры,
собирающие реестры. Протокол и реестр: `BlockExecutor`,
`ExecutiveBlockRegistry` (`strategy_runtime/blocks.py`) — production-
пакет H.3.

**Obsolete/legacy/example-исполнителей не существует**; частичных
реализаций протокола не найдено. Однокопийность: `blocks.py` и
`technical.py` существуют в единственном экземпляре (find по
репозиторию); `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED` не содержит
strategy_runtime (31 блок каталога H.2 — SPECIFIED ONLY,
`tests/test_e_registry.py:89-98`).

**Точки регистрации в production-пути**: HE-3 builder по умолчанию
регистрирует ровно `RUNTIME_TEST_EXECUTORS`
(`virtual_integration.py:505-512`) против принятого fixture-каталога
(`_load_fixture_catalog`, `virtual_integration.py:707-721`,
`BlockRegistry(allow_fixtures=True)`); замещение — только через
`VirtualRunConfig.specification_registry / executive_registry`
(:264-270). Остальные точки регистрации — тестовые (tests/conftest.py,
stack.py, gate2 env, H5/H6 fixtures; полный перечень — в протоколе
аудита). Заметка: в `virtual_integration.py` заведомо нет объявлений
классов `*Executor` — это закреплено тестом
(`historical_engine/tests/test_he3_virtual_integration.py:832`).

---

## 5. §D. Минимальная архитектура production-исполнителя

Принцип: **не дублировать ядро**. Generic-инфраструктура (протокол,
реестр, транзакционное состояние, dispatch) уже существует и защищена;
новых фреймворков/абстракций не требуется.

1. **Generic reusable executor infrastructure — НИЧЕГО нового.**
   `BlockExecutor` + `ExecutiveBlockRegistry` + транзакционность
   `RuntimeInstance` закрывают потребности первого production
   исполнителя. Вспомогательная фабрика «executor из чистой функции» —
   **deferred** (создание экземпляра dataclass вручную/через
   `dataclasses.replace` достаточно и уже прецедентно).
2. **Strategy-specific executor logic** — новый production-пакет (имя и
   расположение — решение владельца; например `production_blocks/`) с
   ЧИСТЫМИ функциями `execute(context) -> BlockExecutionResult` (по
   одной на `(block_id, block_version)`), stdlib-only, без импортов
   trading-слоёв (§3.8). Состояние — только через `next_state`
   (JSON-safe).
3. **Configuration and parameters** — СУЩЕСТВУЮЩИЙ `ParameterProfile`
   H.2 (ключи `<instance_id>.<param>`, instance.py:177-198). Никакой
   новой конфигурационной системы. Пороги/структура решения — не в
   исполнителе: `DecisionConfig.scoring_threshold_param` и
   `condition_bindings` (virtual_integration.py:589-596).
4. **Runtime registration** — два шага, оба через существующие точки:
   (a) спецификация блока: запись каталога со статусом ≥
   `IMPLEMENTED` + `implementation_ref` (block_registry/model.py:23,
   blocks.py:22-25) — в НОВОМ каталоге-документе владельца,
   подставляемом через `VirtualRunConfig.specification_registry`
   (защищённый принятый каталог H.2 не изменяется); (b) исполнитель:
   `ExecutiveBlockRegistry.register(...)` при сборке, передача через
   `VirtualRunConfig.executive_registry`.
5. **Signal generation** — НЕ в исполнителе. Путь сигнала:
   `block_outputs → DecisionInputAdapter.build_input →
   DecisionEngine.decide (условия/правила/scoring/порог) →
   DecisionStreamReader.consume → SignalInterpreter.interpret`
   (композиция §2.2). Исполнитель лишь вычисляет переменные, к которым
   привязаны условия (`DecisionOutputBinding.condition_bindings`).
6. **Risk and execution responsibility** — без изменений:
   `RiskGate.check` — единственный источник разрешения; создание
   ордера — только `ExecutionEngine` (INV-1); применение к позиции —
   только `VPM.apply` по ED-10; аудит — `AuditLedger`/coordinator.
   Исполнители к этим слоям доступа не имеют.

---

## 6. §E. Граница стратегии

**Где живёт стратегия** (все точки — существующие расширяемые контракты):

| Элемент стратегии | Существующий носитель |
|---|---|
| структура решения (условия, вето, скоринг, приоритеты выходов) | `DefinitionDocument` H.2 + `DecisionConfig`/`DecisionOutputBinding` (H.6) |
| значения параметров (в т.ч. порог scoring) | `ParameterProfile` H.2 (`normalized_params`; порог — имя параметра, `virtual_integration.py:594-595`) |
| вычисление признаков/переменных из рынка | **BlockExecutor-реализации** (новые production-блоки, §D.2) |
| интерпретация решения в сигнал | `SignalInterpreter` — ЗАКРЫТАЯ политика v1, 6 решений → 4 типа сигнала (`signal_interpretation/policy.py:118-125`); расширение = новая версия политики, не правка кода стратегии |
| разрешение риска | `RiskGate` — ограничения владельца через `RiskProfile`/`ConstraintSpec` (`virtual_integration.py:723-746`) |

**Что стратегия НЕ может обойти** (подтверждено архитектурой, а не
соглашением): исполнитель не владеет ни одним переходом §2.2 — его
выход попадает в решения ТОЛЬКО через `DecisionEngine.decide`
(composition.py:509-513); сигнал доходит до позиции/ордера ТОЛЬКО через
`RiskGate.check` → `ExecutionEngine.process_allowed_decision` →
`fill_outstanding_orders` → `VPM.apply` (guard 3: `verdict.allowed is
not True` → отказ, virtual_position/manager.py:672-686); журналы всех
слоёв сводятся в `AuditLedger` (chain, §2.2). Обход невозможен
структурно: у executor-функций нет ни ссылки, ни импорта на эти слои.

**Новые публичные интерфейсы НЕ нужны**: расширение выполняется через
(1) записи каталога со статусом ≥ IMPLEMENTED, (2) экземпляры
`BlockExecutor`, (3) параметры профиля, (4) bindings `DecisionConfig`.
Единственная НЕОБХОДИМАЯ новая единица — сам production-пакет с чистыми
функциями блоков (§D.2) и его каталог-документ (§D.4a); расположение —
решение владельца.

---

## 7. §F. Детерминизм и воспроизводимость

Требования к production-исполнителям выводятся из контракта
(blocks.py:27-39) и фактических механизмов:

| Риск | Фактическое состояние ядра | Требование к исполнителю |
|---|---|---|
| wall-clock | время ТОЛЬКО из `event_time` события (instance.py:53-55); `processing_timestamp` — метка владельца, исключена из identity журналов (V-9=B) | запрещено `datetime.now/time.time` внутри `execute` |
| случайность | случайность допустима ТОЛЬКО в генераторах идентификаторов, не влияющих на вычисление: `make_uuid_runtime_instance_id` (identity.py:172-179), дефолт `ExecutionRunRegistry` (runtime_orchestration/run_registry.py:235, инъекция :241-244); HE-3 использует детерминированные `_SequentialRunIds` (virtual_integration.py:749-759) и `SequentialIdGenerator` (identity.py:182-204) | запрещены `random/uuid/secrets` внутри `execute`; воспроизводимость обеспечивается параметрами, а не генераторами |
| скрытое глобальное состояние | единственный import-time эффект — bootstrap `sys.path` (decision_engine/__init__.py:64-89 и зеркала); реестры — атрибуты экземпляров | никаких модульных мутабельных переменных; всё состояние — через `context.state`/`next_state` |
| файловая сеть/ФС | отсутствует в runtime-исполнении (шапки blocks.py:38-39, instance.py:53-55; AST-границы в тестах) | запрещены `open(`, сокеты, subprocess |
| недетерминированная итерация | identity-хеширование — `canonical_sha256` (sort_keys); наборы сортируются (например, enabled-группы RiskGate gate.py:548-550) | не полагаться на порядок dict; фиксированный порядок обхода последовательностей |
| мутабельное разделяемое состояние | `deep_freeze` payload'ов и записей; state транзакционен per-instance per-block | не мутировать `params`/`event`/`state`; не делить объекты состояния между инструментами/прогонами |

**Поставка параметров и их запись**: параметры strategy-блоков — через
`ParameterProfile` (значения попадают в `profile_hash` → `SlotIdentity`
(virtual_position/manager.py:345-352) → `RunIdentity`
(virtual_integration.py:795-811) → `decision_config_sha256`
(decision_config.py:138-170)) и фиксируются в паспорте/RunSpec
(`run_spec_sha256`) и в журналах/ledger. Ограничения риска — через
`risk_constraints` конфигурации (virtual_integration.py:237-239,
723-746). Т.о. воспроизводимость прогона = тот же dataset + те же
definition/profile/конфиг (identity-хеши совпадают побитово —
прецедент проверки HE3-T10). Выбор/оптимизация самих значений параметров
— вне скоупа настоящего аудита.

---

## 8. §G. Безопасность исполнения

**`ExecutionConfig(execution_enabled=False)` — точная семантика**
(`virtual_execution/models.py:57-78`):

- Значение по умолчанию — `False` (models.py:59); включение возможно
  ТОЛЬКО явной конфигурацией composition root владельцем (docstring
  models.py:62-73, U-7: никаких env-переменных/скрытых разрешений).
- Единственный поведенческий гейт — `process_allowed_decision`
  (engine.py:497-519): при False вместо `VirtualOrder` возвращается
  `OrderNotCreatedOutcome(reason="EXECUTION_NOT_PERMITTED")` и
  append'ится audit-only запись `order_not_created`; INV-1: ордер
  создаётся ТОЛЬКО при (allowed verdict) И (execution_enabled=True)
  (engine.py:476-479).
- FILL-генерация прямого флага не проверяет (engine.py:1185-1213), но
  структурно недостижима при False: PENDING-ордеров не существует
  (`pending_orders()` пуст, engine.py:1234-1235); путь к `VPM.apply`
  открывается только ED-10 APPLY_OBLIGATION от созданного fill'а
  (virtual_integration.py:26-28).
- HE-3 фиксирует False жёстко: `EXECUTION_DISABLED = True` — константа,
  «не является настройкой» (virtual_integration.py:160-163);
  `ExecutionConfig(..., execution_enabled=False)` + повторная проверка
  (627-634); guards sink и runner (843-846, 937-940); в
  `VirtualRunConfig` поле `execution_enabled` ОТСУТСТВУЕТ (205-212,
  350-355). `EXECUTION_NOT_PERMITTED` — штатный ожидаемый исход, а не
  ошибка интеграции (шапка 25-29).

**Различение четырёх стадий** (все сохраняются как есть):

1. *Strategy signal generation* — `DecisionEngine.decide` +
   `SignalInterpreter.interpret`: работают полностью, ENTRY/EXIT
   сигналы возникают.
2. *Risk permission* — `RiskGate.check`: работает полностью, вердикт
   `PERMITTED` возможен (semantics: «кандидат прошёл применимые
   проверки и может быть передан следующему слою», risk_gate/verdict.py:162-165).
3. *Order creation* — `ExecutionEngine.process_allowed_decision`:
   ЕДИНСТВЕННАЯ стадия, гейтится `execution_enabled`.
4. *Virtual fill generation* — `fill_outstanding_orders`: без прямого
   флага, структурно недостижим без созданных ордеров.

**Обязательство**: вся предлагаемая работа с production executor'ами
(этапы §9 P-1…P-3) выполняется при `execution_enabled=False`; задача
НЕ содержит рекомендации включать исполнение. Этап P-4 — отдельная
явная авторизация владельца.

---

## 9. §H. Рекомендуемая последовательность реализации

Каждый этап — отдельная задача с собственной приёмкой. Не объединять.

### P-1. Generic production BlockExecutor foundation
- Содержание: каталог-документ владельца для production-блоков (статусы
  ≥ `IMPLEMENTED`, `implementation_ref` на новый пакет) + каркас
  production-пакета (пакет, регистрация через
  `VirtualRunConfig.specification_registry/executive_registry`,
  пример-обвязка сборки). БЕЗ стратегической логики (можно
  нейтральный технический блок, не повторяющий fixture-блоки).
- Зависимости: ничего нового в защищённых пакетах; публичные API §3.
- Приёмка: негативные тесты регистрации (все ветки blocks.py:130-198);
  AST-границы пакета (stdlib-only, запрет trading-импортов);
  детерминизм (два прогона — идентичные `state_sha256`); `Execution
  NotPermitted` подтверждён; журналы/ledger RECONCILED.

### P-2. Первый минимальный strategy executor
- Содержание: ОДИН production-блок, вычисляющий одну детерминированную
  переменную из `BAR_CLOSED`-payload (например, чистая арифметика бара,
  state через `next_state`), параметры — через `ParameterProfile`.
  Значения параметров НЕ выбираются в задаче реализации — поставляются
  владельцем.
- Зависимости: P-1.
- Приёмка: юнит-тесты чистой функции (ключи outputs ровно заявленные,
  JSON-safe, stateless/stateful-семантика, транзакционность при
  исключении); покрытие параметров профилем
  (`DefinitionProfileMismatch` при неполноте); отсутствие
  времени/случайности (AST-тест).

### P-3. Интеграция в исторический runtime
- Содержание: прогон через `VirtualRunConfig` + `VirtualHistoryRunner`
  на реальном dataset HE-1; привязка `decision_condition_bindings` к
  выходу нового блока; наблюдение полного конвейера журналов.
- Зависимости: P-2; owner-конфигурация (definition/profile/bindings/
  risk_constraints).
- Приёмка: детерминизм (два прогона, идентичные digests журналов);
  DeliveryReport fail-closed семантика HE-2-A; finalize_audit —
  RECONCILED по всем слоям; ноль `VirtualOrder`/`VirtualFill` при
  execution_enabled=False; события rejection честно отражены
  (delivery_failure/`EventSinkRuntimeRejectionError`).

### P-4. Виртуальное исполнение (validation) — ОТДЕЛЬНАЯ авторизация владельца
- Содержание: только по явному решению владельца — конфигурация
  composition с `execution_enabled=True` (изменение на уровне
  composition-сборки владельца; `VirtualRunConfig` для этого
  расширять — отдельное решение, т.к. поле сознательно отсутствует).
- Зависимости: P-3; отдельная задача с собственной оценкой рисков.
- Приёмка: полный ED-10 fill-протокол, подтверждённые переходы позиций,
  RECONCILED EXECUTION-слоя, chain `verify_chain()` = VERIFIED.

### P-5. Strategy research и сравнение параметров
- Содержание: несколько profile/definition-вариантов, прогоны по P-3,
  сравнение по журналам/ledger; никакой оптимизации в коде.
- Зависимости: P-3 (и P-4 при включённом исполнении).

---

## 10. Нерешённые вопросы и UNKNOWN

1. **Расположение/версионирование production-каталога блоков** — новый
   документ-каталог владельца vs расширение workflow H.2. Принятый
   каталог H.2 менять нельзя (защищённая поставка). Решение — владелец.
2. **Процесс присвоения `ENGINE_SUPPORTED`** (требует записи `engine`,
   block_registry/model.py:26-28) — вне видимости репозитория.
   UNKNOWN.
3. **Кросс-инструментальная агрегация риска**: текущий composition
   подаёт в `RiskContext` только секцию `PORTFOLIO_POSITIONS`
   (composition.py:833-851); `instrument_exposure/total_exposure/
   period_pnl/consecutive_losses` = None → соответствующие группы
   RiskGate дают `INDETERMINATE/RISK_STATE_UNAVAILABLE` (gate.py:553-
   561, «отсутствие данных не трактуется как ноль»). Какой компонент
   будет обогащать контекст (и должен ли) — решение владельца; задача
   исполнителя этого не касается.
4. **Требования к производительности/latency** production-блоков не
   заданы нигде в репозитории. UNKNOWN.
5. **Политика именования/версионирования production-блоков**
   (`block_id/block_version`) для будущих этапов — не закреплена;
   предлагается follow SemVer по аналогии со strategy_version
   (предложение, не факт). UNKNOWN до решения владельца.

---

## 11. Заявление о неизменности

Настоящая задача — архитектурный аудит. Production-код, тесты,
существующая документация, контракты, `ExecutionConfig`, стратегия,
пороги и фильтры НЕ изменялись; новые файлы, кроме настоящего
документа, не создавались; Git-история не модифицировалась (commit/
push/PR/merge отсутствуют). Все утверждения основаны на инспекции
исходного кода базовой линии `0652fe85148c0f181aae5871cdfef98ce8b93e20`
со ссылками `путь:строка`.
