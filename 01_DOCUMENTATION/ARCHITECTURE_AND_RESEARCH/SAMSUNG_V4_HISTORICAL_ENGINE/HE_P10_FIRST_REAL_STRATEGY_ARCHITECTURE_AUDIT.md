# SAMSUNG V4 CORE — HISTORICAL ENGINE
# HE-P10 — FIRST REAL STRATEGY ARCHITECTURE AUDIT
## Полный архитектурный аудит для подготовки первой настоящей стратегии

Статус документа: READ-ONLY аудиторский отчёт (исходники проверены,
код/тесты/каталоги НЕ изменялись). Каждое существенное утверждение
снабжено путём к файлу, символом и (где возможно) номерами строк и
ссылкой на подтверждающий тест. Статусы проверки: **VERIFIED IN
SOURCE** (прочитано в исходнике при этом аудите), **VERIFIED BY TEST**
(поведение покрыто существующим тестом), **DOCUMENTED ONLY**
(заявлено документацией без прямой проверки в этом аудите), **INFERRED**
(вывод из нескольких проверенных фактов), **NOT VERIFIED**.

---

## 1. Executive Summary

1. **Инфраструктура для первой стратегии существует полностью.** Все
   звенья цепочки «исторический бар → блоки → решение → сигнал →
   риск-вердикт → результат» реализованы настоящими компонентами и
   соединены штатным composition root
   (`virtual_execution/composition.py::ExecutionCompositionRoot`,
   сборка — `historical_engine/virtual_integration.py:496-703`).
   Никакого нового «движка стратегии» писать не требуется.
2. **Первая стратегия описывается ДАННЫМИ, а не кодом**:
   `DefinitionDocument` (schema `strategy_definition_v1`) задаёт блоки,
   entry/exit-логику и домены параметров; `ParameterProfile`
   (schema `parameter_profile_v1`) задаёт значения параметров
   (`strategy_definitions/model.py`, `parameter_profiles/model.py`).
   Литеральные пороги в definition запрещены
   (`strategy_definitions/model.py:575-578`) — значения живут только в
   профилях, что делает сравнение профилей A/B штатным механизмом.
3. **Главное архитектурное ограничение первой стратегии**:
   `exit_logic.rules` ссылаются только на блоки семейства
   `position_management_exit`
   (`strategy_definitions/validate.py:180-191`), а все семь блоков этого
   семейства каталога не реализованы (категория D аудита HE-P8). Четыре
   production computation blocks (families
   `volatility`/`volume`/`momentum`) могут быть условиями ВХОДА, но не
   правилами ВЫХОДА. Первая стратегия — **entry-only**:
   `ENTRY_CANDIDATE`/`ENTRY_REJECTED`/`NO_DECISION` при отсутствующей
   exit-логике (штатная семантика, `decision_engine.py:752-760`).
4. **Сырые outputs блоков доходят до DecisionEngine** — через публичный
   trace readback `RuntimeInstance.execution_trace()`
   (`decision_engine/decision_input.py:244-292`), а также дублируются в
   записи журналов H6 (`decision_input` в `detailed_report()`
   composition). При этом **HE-4 сырые outputs автоматически не
   сохраняет** в результат (граница известна с HE-P2; подтверждена
   `historical_engine/results.py` — секции A-G их не содержат).
5. **No-look-ahead обеспечен на нескольких независимых уровнях**:
   строгий монотонный порядок и непрерывность sequence внутри потока
   (`instance.py:440-471`), синглтон-доставка HE-2 в порядке
   (event_time, FIGI) (`event_driver.py:32-64`), отсутствие у блоков
   доступа к чему-либо кроме текущего события и собственного состояния
   (`instance.py:611-620`), cross-оператор читает только предыдущие
   наблюдения того же условия (`condition_evaluator.py:313-359`).
   Look-ahead возможен только через внесение его в данные или
   stateful-блок владельцем — системного канала «подглядывания вперёд»
   не существует (**INFERRED** из перечисленных VERIFIED фактов).
6. **Доходность (PnL и т.п.) недостижима при выключенном исполнении по
   построению**: HE-3 фиксирует `execution_enabled=False` константой
   модуля и отсутствием поля в конфигурации
   (`virtual_integration.py:160-163, :627-634`); ноль VirtualOrder/
   VirtualFill; HE-4 честно помечает profitability-метрики
   UNAVAILABLE/NOT_COLLECTED (`results.py:838-856`). Исследовательские
   метрики (количество решений/сигналов/вердиктов, распределения)
   измеряются уже сейчас (§14, группа G1/G2).
7. **Вердикт: READY WITH OWNER DECISIONS** (§22). Минимальный набор
   решений владельца — §17: торговая идея (пороги условий), профиль
   параметров, риск-лимиты, конфигурация позиционной политики,
   instrument bindings, стратегия разрешения risk-групп HE-3.

## 2. Baseline and Audit Scope

| Параметр | Значение |
| --- | --- |
| Репозиторий | `cristal-hub/Samsung-V4-CORE`, ветка `main` |
| Требуемая база | `5a1b8075800caecf915d67e23632b12f088e33f1` |
| Фактический HEAD | `5a1b8075800caecf915d67e23632b12f088e33f1` — **совпадает** (VERIFIED IN SOURCE: `git rev-parse HEAD`) |
| Рабочее дерево | чистое по проектным файлам; неопровержимые артефакты окружения — только `__pycache__/` каталоги (не являются изменениями исходников; в поставку не входят) |
| Diff e924d882 → 5a1b8075 | ровно 2 пути: загрузка владельцем поставки HE-P9 (отчёт + независимый аудит) — посторонних изменений нет |
| Изменения этим аудитом | НЕТ (единственный новый файл — этот документ) |

Метод аудита: чтение фактических исходников (не документации) всех
звеньев цепочки: H2 (strategy_definitions, parameter_profiles,
strategy_passports, block_registry, compat/validators), H3
(strategy_runtime), H5 (runtime_orchestration), H6 (decision_engine),
H7.0 (decision_stream), H7.1 (signal_interpretation), H7.2.5 (risk_gate),
H7.3.1 (virtual_position), H7.4 (audit_ledger), H7.5 (virtual_execution),
glue (execution_audit_glue), HE-1..HE-4 (historical_engine).
Команды запускались только для чтения (grep/sed/wc/git). Тесты в этом
аудите НЕ запускались (режим NO CODE CHANGES; запуск тестов создаёт
pycache-артефакты, а результаты уже независимо воспроизведены в аудите
HE-P9: 497/150/159+1 skipped — см. `historical_engine/
HE_P9_INDEPENDENT_AUDIT_REPORT.md` §8). Ограничение среды: Linux,
Python 3.12.16 (присутствует только чтение исходников, поэтому версия
на выводы не влияет).

## 3. Current Historical Engine Capability

Подтверждённый состав принятых частей (все — VERIFIED IN SOURCE по
заголовкам и коду модулей):

| Часть | Файл | Ключевые публичные контракты |
| --- | --- | --- |
| HE-1 data source | `historical_engine/data_source.py` | `HistoricalDataSource.load(specs, ...)` (:670-679); `HistoricalDataset`; `HistoricalDatasetManifest.dataset_sha256` (:573-596); `InstrumentFileSpec` (:236-292); нормализация и проверка баров, детерминированный manifest, SHA-256 файлов |
| HE-1 clock | `historical_engine/clock.py` | `SimulationClock.advance_to(event_time)` — единственная операция (:119-152); монотонность (:143-149); никаких системных часов (:21-23) |
| HE-2 driver | `historical_engine/event_driver.py` | `HistoricalEventDriver` (:287+); порядок (event_time, FIGI) (:32-56); синглтон-батчи (:58-64); fail-closed доставка HE-2-A (:93-118); `DeliveryReport` (:257-283) со статусами DELIVERED/STOPPED_* |
| HE-3 integration | `historical_engine/virtual_integration.py` | `VirtualRunConfig` (без поля execution_enabled, :205-356); `VirtualIntegrationBuilder.build` (:496-703); `HistoricalExecutionSink` (:816-921); `VirtualHistoryRunner` (:926-988); `layer_journals` (:415-427) |
| HE-4 results | `historical_engine/results.py` | `HistoricalRunResultsCollector.collect(sources)` (:1001); секции A-G (:539-857); статусы MetricValue (:163-175); `result_sha256` |
| HE-P1 foundation | `historical_engine/production_blocks/registration.py` | `register_production_executors(...)` — обвязка над `ExecutiveBlockRegistry.register` |
| HE-P3/P5/P7/P9 blocks | `historical_engine/production_blocks/{bar_range,candle_body,volume_value,candle_direction}.py` | четыре production `BlockExecutor` (§8) |

Проверенные инварианты HE-3 (VERIFIED BY TEST —
`historical_engine/tests/test_he3_virtual_integration.py`,
`test_hep9_computation_pack.py::test_hep9_pack_09/10/11`,
`test_hep1_production_blocks.py`):
`integration.execution_enabled is False`; `order_count == 0`;
`fill_count == 0`; в журнале отсутствуют kinds `order_created`/
`fill_created`/`fill_applied`; только `order_not_created` с причиной
`EXECUTION_NOT_PERMITTED`; audit finalize — ровно RECONCILED по всем
пяти слоям; два полных прогона одного набора дают идентичные digests
decision-журнала и всех слой-журналов; одинаковый вход на двух свежих
инстансах даёт побитово идентичные block_outputs.

## 4. Full Runtime Data Flow

Карта переходов (все — VERIFIED IN SOURCE; номера строк актуальны для
базы 5a1b8075). Сквозной путь одного исторического BAR_CLOSED:

### 4.1 HistoricalDataset → HistoricalEventDriver

- **Кто создаёт**: владелец через `HistoricalDataSource.load(specs)`
  (`data_source.py:679`); потребляет — `HistoricalEventDriver` и
  `VirtualRunConfig.dataset` (`virtual_integration.py:272-276`).
- **Тип входа driver**: только `HistoricalDataset` +
  `SimulationClock` + callable sink + `InstrumentDirectory` +
  `execution_run_id` + `stream_epoch` + `source_label`
  (`event_driver.py:297-315`); не-HistoricalDataset —
  `EventDriverInputError` (:317-320).
- **Что передаётся дальше**: события BAR_CLOSED с payload
  `{"bar": {open, high, low, close, volume}}`, собранные штатным
  `InMemoryBarSource` H.5; сессионные события НЕ формируются
  (`open_session=False/close_session=False`, :311-314).
- **Что НЕ передаётся**: имена файлов, пути, тики, любые будущие бары.
- **Ошибки fail-closed**: `STOPPED_CLOCK_ERROR` /
  `STOPPED_DELIVERY_ERROR` / `STOPPED_RUNTIME_REJECTION`
  (`event_driver.py:264-266`); повторная доставка не выполняется.

### 4.2 HistoricalEventDriver → RuntimeEvent(BAR_CLOSED)

- **Создание**: `RuntimeEvent.from_mapping` (строгая сборка;
  `strategy_runtime/events.py:224-355`); convenience — `make_event`
  (:358-379). Обязательные поля: event_id (≤128), event_type,
  instrument_id, event_time (ISO-8601 UTC), sequence_number ≥ 1,
  payload, source, execution_run_id (snake_case), stream_epoch ≥ 1
  (:234-314).
- **Валидация payload BAR_CLOSED**: ровно ключ `bar` с ровно
  {open, high, low, close, volume}; цена — конечное число > 0.0, bool
  запрещён (:118-130); OHLC-геометрия (:169-174); NaN/Inf/ноль цены —
  `InvalidEvent`. Payload рекурсивно заморожен (:351).
- **Кто потребляет**: `SequentialEventLoop` через `EventDispatcher`
  (H.5) — внутрь `RuntimeInstance.process_event`.
- **Тесты**: `test_c_events.py` (H3), `test_he2_a_figi_tiebreaker.py`,
  `test_event_ordering.py`, `test_event_driver_determinism.py` (HE).

### 4.3 RuntimeEvent → RuntimeInstance.process_event → BlockExecutor

- **Гварды до исполнения** (`instance.py:395-471`): только ACTIVE
  (:405-409); `RuntimeEvent` тип (:410-413); instrument (:414-419);
  execution_run (:423-429); stream_epoch == текущий (:440-446);
  event_id не дубликат (:447-452); sequence == last+1 (:453-461);
  event_time не меньше предыдущего (:462-471); RESET_REQUESTED —
  отдельный протокол (:473-474).
- **Исполнение блоков** `_execute_blocks` (:601-670): **строго в
  порядке `definition.blocks`** (:611); каждому блоку — свой
  `BlockExecutionContext(block_instance, role, params, event, state)`
  (`blocks.py:61-70`), где params — из профиля (префикс
  `<instance_id>.`), state — ТОЛЬКО собственный блок состояния
  экземпляра (:613-620). Контракт результата — `BlockExecutionResult`
  (`blocks.py:72-82`); выходные ключи обязаны совпасть с заявленными
  `executor.outputs` (:635-641), JSON-safe (:642-648); stateful обязан
  вернуть next_state, stateless — НЕ имеет права (:649-668).
- **Транзакционность**: любое отклонение — `BlockExecutionError`,
  состояние не меняется; фиксация — одним новым `RuntimeState`
  через `with_committed_event` + `integrity_check` (:501-519).
- **Кто создаёт контекст**: `RuntimeInstance._execute_blocks`; кто
  потребляет результат: экземпляр (состояние) и ЖУРНАЛ исполнения.
- **Важное НЕ-передавание**: блок НЕ видит `RuntimeState` целиком
  (last_bar/last_price/session_open недоступны блоку), НЕ видит outputs
  других блоков, НЕ видит будущих событий.

### 4.4 BlockExecutionResult → EventProcessingResult → trace → DecisionInput

- `EventProcessingResult.block_outputs` — {instance_id: {output:
  value}} (`instance.py:111-126`, :531-541); та же запись (kind="event",
  block_outputs) append-only попадает в `execution_trace()`
  (:520-530, :773-788).
- **DecisionInputAdapter.build_input** НЕ использует
  EventProcessingResult напрямую: он читает публичный trace вперёд по
  курсору per runtime_instance_id, находя запись по ключу
  (event_id, stream_epoch, state_version_after)
  (`decision_engine/decision_input.py:244-292`) — и строит иммутабельный
  `DecisionInput` (:84-124) с block_outputs. Расстройка курсора —
  `DecisionStateError` + приостановка решений экземпляра (:283-292).
- Ответ на вопрос ТЗ: **сырые outputs блоков ДОСТИГАЮТ DecisionEngine**
  (VERIFIED IN SOURCE + `decision_engine/tests/test_i_h5_integration.py`,
  composition step 1 `composition.py:484-493`).

### 4.5 EventLoop/Dispatcher (H.5) — порядок и исходы доставки

- `deterministic_stream_merge` (`runtime_orchestration/event_loop.py:124-178`):
  группировка по (instrument_id, execution_run_id, stream_epoch);
  внутрипотоковый порядок (sequence_number, event_id) — НЕ переставляется
  по времени; межпотоковый выбор минимальной головы по
  M=(parse_event_time, instrument_id, execution_run_id, stream_epoch,
  sequence_number, event_id) + fallback canonical_json (:100-121).
- `SequentialEventLoop.run` (:198-293): каждое событие даёт РОВНО один
  `DispatchOutcome` (reason codes: OK / H3_REJECTED /
  NO_INSTANCE_FOR_KEY / NO_ACTIVE_TARGET / AMBIGUOUS_TARGET);
  отказ одного события не прерывает батч; H3-исключение фиксируется как
  исход, а не исключение.
- В HE-3 используется режим **interleaved** с синглтон-батчами от HE-2
  (`composition.py:458-467`), поэтому merge вырождается в
  последовательность драйвера.

### 4.6 DecisionEngine (H.6) — §9 этого документа

Вход: `DecisionInput` (block_outputs + identity). Выход: `DecisionResult`
или None (reset/cadence). Связь с блоками — через
`DecisionOutputBinding` (condition_id/rule_id → output_name) +
`definition.entry_logic/exit_logic`.

### 4.7 decision_stream (H.7.0) → SignalInterpreter (H.7.1)

- `DecisionStreamReader.consume(event, outcome, result, engine,
  decide_error)` (`decision_stream/reader.py:558`) выдаёт потоковые
  элементы: DC-1 `DecisionEvent` (конверт решения), DC-2 `ResetNotice`,
  DC-3 SuspensionNotice, DC-4 DeliveryFailureNotice.
- `SignalInterpreter.interpret(DC-1) → SignalRecord` (DC-5) по закрытой
  таблице (`signal_interpretation/policy.py:118-125`); идемпотентность
  по decision_sha256 в пределах (экземпляр, эпоха)
  (`interpreter.py:29-37, :230-239`); DECISION_ERROR → ERROR_SIGNAL
  (V-12=A), а не NO_SIGNAL.
- SignalRecord — иммутабельный, самоверифицируемый (signal_sha256 —
  canonical hash identity payload, `signal_interpretation/model.py:186-246`).

### 4.8 RiskGate (H.7.2.5) — §11

Вход: SignalRecord (+ опциональный RiskContext). Выход: RiskVerdict
(PERMITTED/BLOCKED/INDETERMINATE или ERROR-исход). NO_SIGNAL/
ERROR_SIGNAL до Risk Gate не доводятся (`gate.py:324-331`).

### 4.9 VirtualPosition / Execution boundary (H.7.3.1 + H7.5) — §12

- Верdict.allowed → `ExecutionEngine.process_allowed_decision(signal,
  verdict)` (`composition.py:858-867`): при `execution_enabled=False` —
  `OrderNotCreatedOutcome(EXECUTION_NOT_PERMITTED)` + audit-only запись
  `order_not_created`; VirtualOrder/VirtualFill не создаются.
- `VirtualPositionManager` — состояние слота позиции; в HE-3 достижим
  только `advance()` (PD-20) и RESET-протокол; `vpm.apply` — только в
  fill-протоколе, недостижим при выключенном исполнении
  (`virtual_integration.py:23-29`).

### 4.10 Audit Ledger (H7.4) → HE-4

- Слой-журналы DECISION_STREAM/SIGNAL/RISK/POSITION доставляются в
  реальный `AuditLedger` через `observe_many` (идемпотентно,
  дедуп (layer, record_sha256)); EXECUTION — через
  `ExecutionAuditCoordinator.deliver()` с итогом РОВНО READY+RECONCILED
  (`virtual_integration.py:431-449, :895-908`).
- `VirtualHistoryRunner.finalize_audit()` — финальная сверка всех
  слоёв, fail-closed при не-RECONCILED (:976-988).
- HE-4 читает ТОЛЬКО публичные снимки: манифест HE-1, DeliveryReport,
  layer_journals, DecisionJournal, ExecutionEngine.snapshot(),
  position_view(), RunIdentity (`results.py:12-23`) — и строит
  `HistoricalRunResult` с `result_sha256`.

### 4.11 Сводная таблица переходов

| # | Переход | Точный символ | Вход | Выход | Fail-closed |
| --- | --- | --- | --- | --- | --- |
| 1 | dataset→driver | `HistoricalEventDriver.__init__/run` | HistoricalDataset+clock+sink | DeliveryReport | EventDriver*Error |
| 2 | driver→runtime | `RuntimeEvent.from_mapping` | bar-mapping | frozen RuntimeEvent | InvalidEvent |
| 3 | dispatch | `EventDispatcher.dispatch` | RuntimeEvent | DispatchOutcome | NO_INSTANCE_FOR_KEY/NO_ACTIVE_TARGET/AMBIGUOUS_TARGET |
| 4 | instance | `RuntimeInstance.process_event` | RuntimeEvent | EventProcessingResult | Invalid/Duplicate/OutOfOrder/Instrument/ExecutionRun/BlockExecution |
| 5 | blocks | `executor.execute(context)` | BlockExecutionContext | BlockExecutionResult | BlockExecutionError |
| 6 | trace readback | `DecisionInputAdapter.build_input/_read_trace` | instance+event+outcome | DecisionInput | DecisionInputError/DecisionStateError |
| 7 | decision | `DecisionEngine.decide` | DecisionInput | DecisionResult/None | DECISION_ERROR внутри результата; DecisionStateError — приостановка |
| 8 | stream | `DecisionStreamReader.consume` | event+outcome+result | DC-1/DC-2/DC-3/DC-4 | Reader*Error |
| 9 | signal | `SignalInterpreter.interpret` | DC-1 | DC-5 SignalRecord | Interpreter*Error |
| 10 | risk | `RiskGate.check` | SignalRecord+RiskContext | RiskVerdict | RiskGate*Error |
| 11 | execution | `ExecutionEngine.process_allowed_decision` | SignalRecord+verdict | VirtualOrder/OrderNotCreatedOutcome | EXECUTION_NOT_PERMITTED (HE-3) |
| 12 | audit | `observe_layer_records`+`coordinator.deliver` | layer journals | RECONCILED/READY | VirtualIntegrationStateError |
| 13 | results | `HistoricalRunResultsCollector.collect` | sources | HistoricalRunResult | HistoricalRun*Error |

## 5. H2 DefinitionDocument Audit

**Где хранится определение.** Определение — JSON-совместимый документ
schema `strategy_definition_v1` в руках владельца. В HE-3 он передаётся
как `VirtualRunConfig.definition_mapping` (`virtual_integration.py:221,
:299-308`: schema_version проверяется) и регистрируется в
`DefinitionStore` на время прогона (`virtual_integration.py:514-519`).
Файловая persistence — write-once со штампом content_sha256:
`DefinitionStore.save_definition/load_definition_file`
(`strategy_definitions/store.py:83-102`); store сам файлы не сканирует
(:7-10). Аналогично профиль: `ProfileStore` + файловая persistence
(H2 tests `test_j_persistence_examples.py` — VERIFIED BY TEST
существования механизма).

**Модель** (`strategy_definitions/model.py`, класс
`DefinitionDocument` :159-256; сборка только `from_mapping` :259-381):

| Поле | Тип/границы | Смысл |
| --- | --- | --- |
| schema_version | ровно `strategy_definition_v1` (:281-287) | версия схемы |
| strategy_id | snake_case id | идентичность стратегии |
| strategy_version | SemVer | версия (изменение логики = новая версия, :43-46) |
| family | id | метаданные владельца |
| name / description | str ≤128 / ≤512 | отображение |
| blocks | 1..64 `BlockInstance{instance_id, block_id, block_version, role}` (:98, :144-156, :300-343) | экземпляры блоков; **порядок в этом списке = порядок исполнения** (instance.py:611) |
| parameters | 0..64 ParamSpec-dict (:496-534) | ТОЛЬКО домены, без значений; поля Stage A: name, param_type (int/float/string/bool), description, required, default, minimum, maximum, exclusive_maximum (`compat/stage_a_bridge.py:218-222`) |
| entry_logic | {mandatory, veto, scoring_groups} (:635-717) | mandatory/veto: 1..32 узлов; scoring_groups: 1..8 групп, плоские условия 1..16, weight_param — definition-level float с minimum ≥ 0 |
| exit_logic | {rules: 1..32} (:720-778) | правило: {rule_id, instance_id, priority 0..1000}; **одно правило на экземпляр** (:752-756) |
| constraints | {long_only, requires_calendar} (bool) | декларации |
| data_requirements | {min_history_candles ≥ 1} | требование к данным |
| display_metadata | per-param метаданные (не входит в material payload) | отображение |

Границы логики: глубина групп ≤ 4, ширина группы ≤ 16
(`MAX_LOGIC_DEPTH/MAX_GROUP_WIDTH`, :88-89). Операторы — закрытый
`ConditionOperator` из 10 значений (:120-130). Условие:
{condition_id, instance_id, operator, operand_param?} (:106-107);
**литеральные значения запрещены** — operand_param обязан ссылаться на
объявленный параметр (:575-578); условия входа ссылаются только на
экземпляры ролей `entry_filter`/`entry_confirmation` (:558-563,
`_LOGIC_SUBJECT_ROLES` :139-141).

**Связь с BlockExecutor и валидация ссылок.**
`validate_references` (`strategy_definitions/validate.py:80-223`):
каждый (block_id, block_version) обязан быть зарегистрирован в
BlockRegistry (:41-53); role `risk_declaration` требует family
`risk_declaration` (:100-111); role `exit_rule` требует family
`position_management_exit` (:180-191); operand_param — параметр уровня
definition или ТОГО ЖЕ экземпляра блока, межэкземплярные ссылки
запрещены (:113-141); weight_param — definition-level float с
minimum ≥ 0 (:149-173); display_metadata — только объявленные параметры
(:193-200). Union-набор параметров строится
`collect_param_universe` (:30-68): `<instance_id>.<param>` для
параметров блоков + definition-level имена без точек.

**Версия блока** указывается в `BlockInstance.block_version` (SemVer);
регистрация исполнителя привязывается к паре (block_id, block_version)
(`blocks.py:130-198`); несовпадение stateful/outputs/params со
спецификацией — `ExecutiveBlockRegistrationError` (:170-189); повторная
регистрация — отказ, тихой замены нет (:190-195).

**implementation_ref** проверяется при регистрации спецификации:
статусы IMPLEMENTED/TESTED/ENGINE_SUPPORTED требуют заполненного ref
(`block_registry/model.py:318-325`); содержимое ref ядром при
регистрации исполнителя НЕ сверяется (граница model.py:312-315,
задокументирована в HE-P9) — резолюция выполняется владельческой
процедурой/тестами (cd_26, pack_07).

**Один блок в нескольких стратегиях**: возможно — DefinitionDocument
создаёт ЭКЗЕМПЛЯРЫ блоков (instance_id уникален внутри документа,
:321-325); два документа могут ссылаться на один (block_id, version),
каждый со своим instance_id и параметрами профиля. Глобального
конфликта нет: параметры неймспейсируются префиксом instance_id
(`validate.py:5-17`).

**Неизменность на протяжении прогона**: DefinitionDocument
deep-frozen (`__post_init__` :383-407; blocks нормализуются в
неизменяемый tuple при любом пути создания, :410-482);
`definition_sha256` — canonical hash материальной части (:223-225,
display исключён); вход в `RunSpec`/`RunIdentity` и в
`decision_config_sha256` (`decision_config.py:138-170`); паспорт
фиксирует `definition_sha256` + `block_catalog_sha256`
(`strategy_passports/builder.py:165-194`). Дубликат регистрации в
store — ошибка (`store.py:42-46`). Изменить определение «на лету»
нельзя: объект иммутабелен, а identity-хеши связывают экземпляр,
движок и аудит; несогласованность — DecisionConfigError
(`decision_engine.py:406-424`).

**StrategyPassport** (`strategy_passports/builder.py:108-195`):
детерминированный паспорт с blocks_payload (per-instance family/
status/stateful), полным union param_specs, required/optional params,
`activation_mode="REGRESSION_ONLY"` (:185), supported_engines =
пересечение endorsements (пусто в H2 → NOT_PROVEN :142-151),
`passport_sha256` — canonical hash (:194).

### 5.1 Конкретный пример структуры (только существующие поля)

Пример валидного definition (структура проверена по схеме; поля и
допустимые значения взяты из модели; **пороги-значения здесь не
указаны принципиально** — они в профиле):

```json
{
  "schema_version": "strategy_definition_v1",
  "strategy_id": "first_strategy_audit",
  "strategy_version": "0.1.0",
  "family": "example_family",
  "name": "First strategy (audit example)",
  "description": "Entry-only: направление дня и положение диапазона",
  "blocks": [
    {"instance_id": "dir_block", "block_id": "candle_direction",
     "block_version": "1.0.0", "role": "entry_filter"},
    {"instance_id": "body_block", "block_id": "candle_body",
     "block_version": "1.0.0", "role": "entry_filter"}
  ],
  "parameters": [
    {"name": "condition_A_operand", "param_type": "float",
     "description": "порог условия A (значение в профиле)",
     "required": true},
    {"name": "parameter_X", "param_type": "float",
     "description": "порог условия B (значение в профиле)",
     "required": true}
  ],
  "entry_logic": {
    "mandatory": [
      {"condition_id": "cond_dir_up",
       "instance_id": "dir_block",
       "operator": "gt",
       "operand_param": "condition_A_operand"},
      {"condition_id": "cond_body_min",
       "instance_id": "body_block",
       "operator": "ge",
       "operand_param": "parameter_X"}
    ]
  },
  "constraints": {"long_only": true, "requires_calendar": false},
  "data_requirements": {"min_history_candles": 1}
}
```

Примечания честности: (а) имя семейства/стратегии — пример владельца;
(б) в примере ОДНОНОЖНЫЙ mandatory-гейт; (в) scoring/veto/exit в
примере отсутствуют — все три секции entry_logic опциональны, но
пустой объект entry_logic запрещён (`model.py:712-716`); (г)
`operand_param` может ссылаться и на параметр блока (`dir_block.x`),
если блок объявляет param_specs — у четырёх production блоков
param_names=(), поэтому только definition-level; (д) оператор `gt` над
`candle_direction` классифицирует направление через порог владельца
(например, > 0.5 — только рост; само значение порога НЕ выбирается
аудитом — решение владельца §17).

## 6. H6 DecisionConfig and DecisionOutputBinding Audit

**DecisionOutputBinding** (`decision_engine/decision_config.py:36-98`):
карта {condition_id|rule_id → output_name}, поставляется владельцем
ЯВНО (`condition_bindings`/`rule_bindings`; from_mapping :70-98).
Валидация против `BlockRegistration.outputs` выполняется при
конструировании DecisionEngine: `_resolve_output` (:305-325) —
явная привязка обязана входить в outputs блока-субъекта (:312-319);
**одновыходный блок — привязка опциональна** (P-2: единственный output,
:320-321); многовыходный без привязки — `DecisionConfigError` (:322-325).
Конфликтующие привязки одного condition_id — отказ (:344-352). Все
четыре production блока одновыходные → `decision_condition_bindings`
может быть пустым `DecisionOutputBinding()` — но
`VirtualRunConfig.decision_condition_bindings` требует НЕПУСТОЙ Mapping
(`virtual_integration.py:336-340`), поэтому в HE-3 явная привязка
передаётся хотя бы для одного условия.

**DecisionConfig** (:101-135): output_bindings;
`scoring_threshold_param` (явное имя параметра порога, Q-1 — никакого
глобального имени и умолчания, :9-14, :121-127); `cadence_mode`
(BAR_ONLY умолчание | BAR_AND_TICKS, Q-5 :114-131); `policy_version`
("h6_policy_v1"). `decision_config_sha256` вычисляется из
definition_sha256 + profile_hash + config_hash + эффективных привязок +
threshold_param + cadence + policy_version (:138-170) — любые различия
профилей/привязок дают разную идентичность конфигурации решений.

**Как выбирается конкретный decision output**: условия читают
`block_outputs[instance_id][output_name]`
(`condition_evaluator.py:209-218`); привязка condition_id → output_name
фиксируется при конструировании; exit-правила — аналогично
(`decision_engine.py:367-381`). Итоговый `DecisionResult` — по
приоритету первичного поля (§9).

**Как задаются параметры блоков**: значения из
`ValidatedProfile.normalized_params`; `RuntimeInstance` раздаёт блокам
только `<instance_id>.<param>` (`instance.py:177-198`); параметры без
точки (definition-level) блокам НЕ передаются — они принадлежат
логике входа/выхода (комментарий `instance.py:183-185`) и доступны
DecisionEngine как операнды условий и веса/порог scoring
(`condition_evaluator.py:220-232`, `scoring_evaluator.py:121-154`).
**Ответ на вопрос ТЗ B.4/B.5**: параметр привязывается к
`param_names`/`param_specs` так: блок-параметр обязан быть объявлен в
`BlockRegistration.param_specs` блока (union-universe), definition-level
— в `parameters` definition; профиль обязан покрыть union 1:1 в обе
стороны (`parameter_profiles/validate.py:83-104`); тип/диапазон
проверяет Stage A (:106-119); у четырёх production блоков param_names=(),
поэтому им профиль параметров не поставляет ничего.

## 7. ParameterProfile Audit

**Модель** (`parameter_profiles/model.py`, class `ParameterProfile`
:59-244; сборка только `from_mapping` :114-232):

| Поле | Тип | Смысл |
| --- | --- | --- |
| schema_version | ровно `parameter_profile_v1` (:129-135) | |
| profile_id | snake_case id | идентичность профиля |
| profile_version | SemVer | версия |
| strategy_id + strategy_version | должны СОВПАДАТЬ с definition (validate.py:66-77) | жёсткая привязка к конкретной версии стратегии; профиль другой версии не применяется автоматически |
| param_spec_bindings | список {param_name, source:{kind: block_instance\|definition, instance_id?}} (:155-212) | ЯВНЫЕ ссылки на ParamSpec-источники; kind=block_instance требует имя `<instance_id>.<param>` и совпадение instance_id (:189-199); kind=definition — имя без точки (:200-208) |
| params | Mapping имя → значение; **пустой профиль недопустим** (:214-220) | ЗНАЧЕНИЯ параметров — только здесь |
| created_at_utc / notes | метаданные; НЕ входят в profile_hash/config_hash (:17-23, identity_payload :96-112) | |

**Профиль валидации** (`parameter_profiles/validate.py`):
`validate_profile(profile, definition, registry) → ValidatedProfile
{profile, profile_hash, config_hash, normalized_params}` (:38-132):
1) strategy_id+strategy_version совпадение (:66-77);
2) union-universe из definition+registry (:79-80);
3) привязки 1:1 с params в обе стороны (:83-104) — неизвестные и
непривязанные параметры — ошибки;
4) валидация значений публичным API Stage A (:106-119) — тип,
minimum/maximum, required; никаких скрытых подстановок;
5) нормализация + `config_hash` через Stage A (:121-125).

**Пустой профиль**: НЕ допускается (`model.py:216-220`) — если у
стратегии нет параметров вообще, у неё не может быть профиля? **Уточнение
по коду**: definition без parameters и без block-параметров даёт пустой
union-universe; профиль обязан иметь непустой params и непустые
привязки, значит стратегия без параметров не имеет валидного профиля.
Для первой стратегии это не проблема (условия требуют operand_param →
параметры обязательны). Обязательность параметров per-block: если
`BlockRegistration.param_specs[i].required=true` (Stage A default true)
— значение обязательно; у production блоков param_specs пусты.

**Где хранятся значения**: только в `params` профиля. **Как меняются
без кода**: новый `ParameterProfile` (другой profile_id или версия) с
теми же bindings → validate_profile → ValidatedProfile → новая сборка
интеграции. **Связь с DefinitionDocument**: через strategy_id+
strategy_version + param_spec_bindings (kind/имя). **Как проверить, что
профиль применён**: `profile_hash`/`config_hash` входят в identity
экземпляра (`instance.py:224-230`), в `RunSpec`/`RunIdentity`
(`virtual_integration.py:795-811`), в decision_config_sha256
(`decision_config.py:156-170`) и в каждое решение
(`decision_model.py:306` — decision_config_sha256) — прогон
криптографически связан с точным профилем.

**Версия профиля и идентификация**: profile_hash = canonical_sha256
identity_payload (schema/profile_id/profile_version/strategy_id/
strategy_version/bindings/params; created_at/notes исключены,
`validate.py:47-50`); config_hash (Stage A) — hash
(strategy_id, strategy_version, normalized_params) — изменённое
значение параметра создаёт другую идентичность конфигурации.

**Безопасно менять между экспериментами**: значения в `params` (при
фиксированных bindings), `profile_version`, `profile_id`, notes,
created_at_utc. НЕ менять между экспериментами: bindings (меняют
identity структуры), strategy_version (отцепит профиль от definition),
schema_version.

### 7.1 Конкретный пример профиля (только существующие поля)

```json
{
  "schema_version": "parameter_profile_v1",
  "profile_id": "profile_a_baseline",
  "profile_version": "1.0.0",
  "strategy_id": "first_strategy_audit",
  "strategy_version": "0.1.0",
  "param_spec_bindings": [
    {"param_name": "condition_A_operand",
     "source": {"kind": "definition"}},
    {"param_name": "parameter_X",
     "source": {"kind": "definition"}}
  ],
  "params": {
    "condition_A_operand": 0.5,
    "parameter_X": 0.0
  },
  "created_at_utc": "2026-12-12T00:00:00Z",
  "notes": "Profile A (baseline) — значения-пример, владелец заменяет"
}
```

Значения 0.5/0.0 — **примеры-заполнители нейтральной формы**, не
торговые пороги аудита; владелец выбирает реальные (§17). Profile B —
тот же документ с иным profile_id/версией и другими значениями params.

## 8. Four Production Computation Blocks Audit

Контракты (VERIFIED IN SOURCE — исходники блоков + каталог владельца
`PRODUCTION_BLOCK_CATALOG.md` §5-§8; H2-записи 16 ключей равны
`_ENTRY_KEYS` — проверено программно в аудите HE-P9):

| Свойство | bar_range | candle_body | volume_value | candle_direction |
| --- | --- | --- | --- | --- |
| block_id / version | bar_range / 1.0.0 | candle_body / 1.0.0 | volume_value / 1.0.0 | candle_direction / 1.0.0 |
| family | volatility | volatility | volume | momentum (решение владельца ТЗ HE-P9 §0.1) |
| outputs | ("bar_range",) | ("candle_body",) | ("volume_value",) | ("candle_direction",) |
| param_names | () | () | () | () |
| stateful | false | false | false | false |
| required_history_hint | 0 | 0 | 0 | 0 |
| входные event types | только BAR_CLOSED | только BAR_CLOSED | только BAR_CLOSED | только BAR_CLOSED |
| формула | `high − low` (bar_range.py:94) | `abs(close − open)` (candle_body.py:118) | `float(volume)` (volume_value.py:126-137) | знак(close−open): +1.0/−1.0/0.0 (candle_direction.py:164-169) |
| output key | "bar_range" | "candle_body" | "volume_value" | "candle_direction" |
| ограничения | guard конечности/неотрицательности | guard конечности/неотрицательности | guard isfinite + ≥0 (:134); PRESERVES_NEGATIVE_ZERO | точное сравнение без epsilon; 0.0 = геометрический doji; EXACT_EQUALITY_NO_TOLERANCE |
| implementation_ref | …/bar_range.py::BAR_RANGE_EXECUTOR | …/candle_body.py::CANDLE_BODY_EXECUTOR | …/volume_value.py::VOLUME_VALUE_EXECUTOR | …/candle_direction.py::CANDLE_DIRECTION_EXECUTOR |
| статус H2 | IMPLEMENTED, fixture=false | IMPLEMENTED, fixture=false | IMPLEMENTED, fixture=false | IMPLEMENTED, fixture=false |
| historical_engine_compatibility | supported=false (promote — отдельное решение владельца) | supported=false | supported=false | supported=false |

Регистрация исполнителей — только публичные API
(`register_production_executors` + `ExecutiveBlockRegistry.register`,
проверено тестами pack_03-pack_06; тесты:
`test_hep1_production_blocks.py` — инвентарь РОВНО 6 файлов, AST-правила
на всех шести; `test_hep3_bar_range.py`, `test_hep5_candle_body.py`,
`test_hep7_volume_value.py`, `test_hep9_candle_direction.py` (45
тестов), `test_hep9_computation_pack.py` (12 тестов)).

**Совместное выполнение** (вопросы ТЗ §7):

1. **Один BAR_CLOSED** — да: все четыре блоки интерпретируют один и тот
   же тип события и выполняются на каждом BAR_CLOSED в одном
   RuntimeInstance (pack_01/pack_08: все четыре значения на одном
   событии).
2./3. **Порядок**: последовательный, строго в порядке `definition.blocks`
   (`instance.py:611`); порядок гарантирован, детерминирован и равен
   порядку объявления. Механизма параллельного исполнения нет.
4. **Зависимость блоков друг от друга**: НЕТ — контекст блока содержит
   только своё состояние; outputs соседей не передаются
   (`instance.py:613-620`); независимость значений доказана
   вариационным тестом pack_02.
5. **Все четыре outputs в DecisionEngine одновременно** — да: условия
   ссылаются на разные instance_id; каждый condition_id привязывается к
   output своего блока (§6); приоритет и полнота оценки — §9.
6. **Один output несколько раз** — да: несколько условий могут
   ссылаться на один и тот же (instance_id, output) с разными
   операторами/операндами; дубликат ПОЛНОГО condition_key
   (condition_id, instance_id, output, operator, operand) допустим и
   идемпотентен (P-13.9, `condition_evaluator.py:50-67`,
   `decision_engine.py:383-385`).
7. **Конфликт имён outputs**: внутри одного блока — keys обязаны
   точно совпасть с заявленными (`instance.py:635-641`); между блоками
   конфликта нет — outputs namespace-ированы instance_id в
   block_outputs; в DecisionEngine конфликтующие привязки одного
   condition_id/rule_id отклоняются (`decision_engine.py:344-352,
   :376-380`).
8. **Ошибка одного блока** — `BlockExecutionError`, событие
   отклоняется ЦЕЛИКОМ, состояние не меняется (транзакционность,
   `instance.py:601-670`; fail-closed `composition.py` sink +
   `event_driver.py` STOPPED_RUNTIME_REJECTION); runtime-инъекция
   исключения — cd_39.
9. **Транзакционность события** — да (см. 8; фиксация одним
   `with_committed_event` + integrity_check, `instance.py:501-519`).
10. **Проверка результатов до DecisionEngine** — да: (а) валидация
    outputs блоков в `instance.py:635-648`; (б)
    `EventProcessingResult.block_outputs` (напрямую, без решения);
    (в) trace-записи с block_outputs (`execution_trace()`);
    (г) сырые DC-1 конверты и decision_input с block_outputs в
    `detailed_report()` composition (`composition.py:439-442`,
    :490-493, :662-664). Pack-тесты pack_01/pack_11 проверяют
    значения без DecisionEngine.

**НЕ предполагается**, что четыре блока автоматически образуют
стратегию: стратегия существует только как DefinitionDocument +
профиль + DecisionConfig (§5-§7, §16).

## 9. DecisionEngine Audit

**Публичная точка**: `DecisionEngine(config, definition, profile,
specification_registry, *, instance=None, state=None, journal=None).decide(DecisionInput)
→ Optional[DecisionResult]` (`decision_engine.py:121-208, :428-592`).

**Конструктор** (порядок неизменен): типовые проверки (:139-150) →
`validate_profile` РОВНО ОДИН раз (:158-167, P-17) → кросс-проверка
identity/hash с экземпляром, если передан (:170-171, :406-424) →
проверка порога Q-1 при наличии scoring_groups: имя обязано существовать
в normalized_params, быть конечным числом, никакого умолчания
(:263-292) → резолюция привязок (:180-183, :327-386) →
`decision_config_sha256` (:186-195) → фиксация множества condition_key
(:197-198) → вычислители (:200-208).

**Поддерживаемые типы DecisionConfig** (вопрос ТЗ §8): единственный
тип — `DecisionConfig` с entry/exit логикой из definition. Операторы —
10 закрытых (`is_true, is_false, eq, ne, gt, ge, lt, le,
crosses_above, crosses_below`); объединение условий — вложенные группы
AND/OR (depth ≤ 4, width ≤ 16) + плоский mandatory/veto список +
scoring-группы (конъюнкции). **AND/OR есть; NOT как оператор ОТСУТСТВУЕТ**
— отрицание выражается: (а) для числовых сравнений сменой оператора
(gt ↔ le и т.п.); (б) для bool-выходов — is_true ↔ is_false. Прямого
«NOT (группа)» нет — зафиксировано как пробел выразительности (§18,
LOW/MEDIUM). Отсутствующие значения: value=None → INDETERMINATE с
причиной CONDITION_VALUE_MISSING — не подменяется дефолтом
(`condition_evaluator.py:209-218`, :258-265); NaN/Inf →
CONDITION_NON_FINITE; типовые несоответствия (bool vs число, строка vs
число) → CONDITION_TYPE_MISMATCH. Граничные значения: сравнения
строгие gt/lt и нестрогие ge/le — как задано; eq/ne — точные (числа
через float, строки через ==; :267-282). CROSSES: prev(v) ≤ prev(o) AND
v > o (above); prev(v) ≥ prev(o) AND v < o (below); первое наблюдение
без истории → FALSE с маркером PRIOR_STATE_MISSING, наблюдение
записывается (:313-359, P-14). Клини-логика: AND — FALSE доминирует,
OR — TRUE доминирует, INDETERMINATE воздержание (`and3/or3` :70-89);
short-circuit разрешён только там, где не меняет результат
(`evaluate_node` :363-384), невычисленные листья — NOT_EVALUATED в
trace (полнота диагностики).

**Порядок decide()**: identity cross-check (:451-452) → согласованность
входа (:455, :596-636) → kind="reset" → сброс DecisionState + None
(:457-464) → приостановка (P-24, :466-471) → SESSION_* →
NO_DECISION/SESSION_BOUNDARY (:475-480) → каденция BAR_ONLY:
MARKET_DATA_UPDATE — cadence-запись, решения нет (:483-487) →
дедупликация P-19 (:490-498) → entry-гейты mandatory → veto → scoring
(:507-517) → exit-правила, каждое решение независимо от entry (:519-524)
→ применение CROSSES-наблюдений (:532-537) → сборка результата
(:539-543) → запись в журнал (:591).

**Гейты entry** (`logic_evaluator.py`): mandatory — AND всех узлов,
FALSE → BLOCKED (причина MANDATORY_NOT_TRUE + blocking node), fail-fast
с NOT_EVALUATED для остальных (:128-177); veto — OR всех узлов, TRUE →
BLOCKED (VETO_TRUE), INDETERMINATE → воздержание Q-2 (:179-213);
scoring — score = Σ weight×group_value в порядке определения, порог
из `scoring_threshold_param`, score ≥ threshold → PASSED, INDETERMINATE
группа останавливает scoring (воздержание, D-05), веса неотрицательны
(`scoring_evaluator.py:35-154`).

**Exit** (`logic_evaluator.py:373-476`): все применимые правила; порядок
оценки (priority asc, rule_id lex asc) — Q-4 (:387-392); предикат —
достоверный bool-true привязанного выхода (P-15); value None →
INDETERMINATE EXIT_VALUE_MISSING; не-bool → EXIT_TYPE_MISMATCH;
EXIT_REJECTED — только при полном достоверном вычислении без
срабатываний (Q-7, :463-476); primary_rule — первый в порядке оценки
(:454-462).

**Итоговый выбор** `_primary_decision` (`decision_engine.py:721-771`):
приоритет EXIT_CANDIDATE → EXIT_REJECTED → NO_DECISION(EXIT_INDETERMINATE,
Q-7: неопределённый exit имеет приоритет над ЛЮБЫМ entry) →
ENTRY_REJECTED → ENTRY_CANDIDATE (при exit NOT_EVALUATED —
exit-логики нет) → NO_DECISION (агрегация причин). Закрытая таксономия
6 значений + 20 reason codes (`decision_model.py:39-100`); сборка
только через `build_decision_result` с fail-closed инвариантами
(:341-478). `DecisionResult` иммутабелен, содержит
decision_sha256 + decision_config_sha256 + conditions_trace (и entry,
и exit записи, Blocker №2) (:281-328, :836-883).

**Как стратегия может отличаться только профилем**: definition и
DecisionConfig одинаковы; profile_hash/config_hash входят в
decision_config_sha256; операнды/веса/порог читаются из
normalized_params — смена профиля меняет исходы условий без изменения
кода и definition (G-04/G-09, `decision_config.py:149-155`). При
различных профилях DecisionEngine — РАЗНЫЕ экземпляры движка (каждая
сборка интеграции строит свой).

**Журнал**: `DecisionJournal` append-only (kinds: decision*, reset,
delivery_failure, cadence_not_selected — `decision_journal.py:37-40,
:137-175`); DecisionStateError приостанавливает экземпляр без записи
решения и без DECISION_ERROR (`decision_engine.py:544-554`); обычная
ошибка вычисления → DECISION_ERROR, обработка продолжается (:555-588).
Тесты: decision_engine/tests test_a..test_l (включая test_e_crosses_state,
test_k_determinism, test_l_end_to_end, test_i_h5_integration).

## 10. SignalInterpreter Audit

**Контракт**: `SignalInterpreter().interpret(DC-1 DecisionEvent,
processing_timestamp=None) → DC-5 SignalRecord`
(`signal_interpretation/interpreter.py:122-239`). Конструктор без
параметров — никаких настраиваемых торговых параметров (:134-137).

**Закрытая таблица интерпретации v1** (`policy.py:118-125`):

| Decision (H6) | signal_kind |
| --- | --- |
| ENTRY_CANDIDATE | ENTRY_SIGNAL |
| EXIT_CANDIDATE | EXIT_SIGNAL |
| NO_DECISION | NO_SIGNAL |
| ENTRY_REJECTED | NO_SIGNAL |
| EXIT_REJECTED | NO_SIGNAL |
| DECISION_ERROR | ERROR_SIGNAL |

Signal Dictionary закрыт — ровно 4 значения (:99-111). Ограничения
политики v1 — 10 правил «не изменяет решение / не вычисляет новые
условия / не вводит пороги / не оценивает допустимость / не анализирует
позиции / не считает sizing / цены / индикаторы / риск / score»
(:136-147). score/threshold переносятся verbatim; strength_basis при
v1 всегда None (`model.py:221-228`). Зеркало инвариантов H6:
`check_status_consistency` (:168-255) отклоняет противоречивые
decision↔статусы комбинации до сборки. Идемпотентность по
decision_sha256 в пределах (instance, эпоха) — повтор →
InterpreterStateError (`interpreter.py:29-37, :230-239`); RESET (DC-2)
очищает реестр только указанного экземпляра, floor эпохи, повтор RESET —
no-op (:39-47). Родословная наследуется из DC-1 без пересчёта;
signal_sha256 — canonical hash identity payload (18 полей,
`model.py:65-83, :238-246`). Что фиксируется: SignalJournal append-only
(kinds signal/reset/reset_repeat/interpreter_evaluation_error).
Тесты: signal_interpretation/tests test_a..test_f.

**Ограничения текущей версии** (для первой стратегии): Interpreter не
вычисляет силу сигнала (strength_basis=None), не добавляет контекст,
не отличает «первый сигнал подряд»; NO_SIGNAL для ENTRY_REJECTED —
информация о блокировке живёт в decision-журнале, не в сигнале.

## 11. RiskGate Audit

**Контракт**: `RiskGate().set_profile(rid, RiskProfile)`,
`RiskGate().check(SignalRecord, Optional[RiskContext]) → RiskVerdict`
(`risk_gate/gate.py:201-373`). Конструктор без параметров (:213-216).

**RiskProfile** (`risk_gate/policy.py:183-285`): данные владельца;
закрытый реестр РОВНО шести групп v1 (:57-71):
MAX_ACTIVE_POSITIONS, MAX_POSITIONS_PER_INSTRUMENT (counting, int ≥ 0),
MAX_INSTRUMENT_EXPOSURE, MAX_TOTAL_EXPOSURE (exposure, конечное ≥ 0),
MIN_PERIOD_PNL (любое конечное), MAX_CONSECUTIVE_LOSSES (counting);
каждая группа {enabled: bool, limit}; **пустой constraints запрещён**
(RQ-2, :219-223); отсутствующая группа = ограничения не существует
(никаких умолчаний, :11-26); risk_policy_sha256 самоверифицируется
(:265-273). Обязательный раздел контекста per группа (:89-96):
PORTFOLIO_POSITIONS / INSTRUMENT_EXPOSURE / TOTAL_EXPOSURE /
CUMULATIVE_RESULT / CONSECUTIVE_LOSSES; наблюдаемое поле (:100-107).

**Канонический порядок check()** (`gate.py:21-106` — заголовок;
реализация :294-373+): 1) типовая валидация; 2) маршрутизация: только
ENTRY_SIGNAL/EXIT_SIGNAL — NO_SIGNAL/ERROR_SIGNAL → RiskGateInputError
(до Risk Gate не доводятся, :324-331); 3) guard-ы: floor эпохи,
идемпотентность по signal_sha256 для финальных вердиктов (:333-352);
4) структурная проверка переданного контекста (класс A); 5) связка и
СВЕЖЕСТЬ контекста (класс B): stream_epoch == signal.stream_epoch И
state_version == signal.state_version_after — строгое равенство,
нарушение → ERROR-исход RISK_INTEGRITY_VIOLATION (look-ahead исключён,
:52-65); 6) EXIT — integrity-only pass-through: PERMITTED (RISK_ALLOWED)
без оценки групп, профиль/контекст не требуются (RQ-1, :66-73); 7) ENTRY
без профиля → финальный BLOCKED (RISK_POLICY_ABSENT, fail-closed,
:75-78); 8) ENTRY: включённая группа без данных → INDETERMINATE
(RISK_STATE_UNAVAILABLE; данные НИКОГДА не интерпретируются как ноль);
observed ≥ limit (MAX_*) / observed < limit (MIN_PERIOD_PNL) → BLOCKED
(RISK_LIMIT_EXCEEDED, triggered_constraints); все пройдены → PERMITTED
(RISK_ALLOWED); полнота: хотя бы одна невалидируемая включённая группа
→ INDETERMINATE, allowed=False (:80-98); 9) мутации состояния только
после успешной оценки (:99-106).

**При PERMITTED**: сигнал может быть передан следующему
инфраструктурному слою (в HE-3 — ExecutionEngine); это НЕ разрешение
сделки и не создание позиции (`gate.py:12-19`). **При REJECTED
(BLOCKED)**: ордер не создаётся; событие уже обработано runtime;
факт фиксируется в RiskJournal + ExecutionJournal
(order_not_created при allowed=False — см. composition:858-859:
`if not verdict.allowed: return`). Данные и журналы: RiskJournal
append-only (verdict/reset/reset_repeat/risk_gate_integrity_violation/
risk_gate_evaluation_error). Смена профиля — только при пустом реестре
эпохи (RQ-9, :249-285). Тесты: risk_gate/tests test_a..test_i
(включая test_h_deterministic_replay, test_e_verdict).

**Где граница «разрешение риска» vs «фактическое исполнение»**:
PERMITTED-вердикт потребляет `ExecutionEngine.process_allowed_decision`
(`composition.py:858-867`) — создание ордера находится ТОЛЬКО там и
управляется `ExecutionConfig.execution_enabled` (§12).

## 12. Virtual Execution Boundary

**Фиксация выключенного исполнения** (тройная защита, VERIFIED IN
SOURCE): 1) константа `EXECUTION_DISABLED = True` модуля HE-3 +
проверка в `VirtualRunConfig.__post_init__` (`virtual_integration.py:160-163,
:350-355`); 2) у `VirtualRunConfig` НЕТ поля execution_enabled —
включить исполнение конфигурацией невозможно (:210-212); 3)
`ExecutionConfig(execution_enabled=False)` с post-check
(:627-634). **VERIFIED BY TEST**: pack_09 (ноль order/fill/fill_applied,
только EXECUTION_NOT_PERMITTED), pack_12 (frozen BlockExecutor, поля
нет), `candidate/test_v4_safety_build.py`.

**Что происходит при PERMITTED при выключенном исполнении**:
`ExecutionEngine.process_allowed_decision(signal, verdict)` возвращает
`OrderNotCreatedOutcome` с публичной причиной EXECUTION_NOT_PERMITTED
(закрытый словарь H7.5 ED-18) и пишет audit-only запись
`order_not_created`; `composition.py:858-867` увеличивает
`orders_not_created`. VirtualOrder/VirtualFill/fill_applied не
существуют; `vpm.apply` достижим только в fill-протоколе (ED-10),
который при выключенном исполнении недостижим (`virtual_integration.py:23-29`).

**Что изменяется в позиции**: только watermark-операции `advance`
(PD-20: подтверждение epoch/state_version после каждого события,
`composition.py:520-523, :785-804`) и RESET-протокол (:674-759).
Позиционные переходы OPEN/CLOSE — только через fills.

**RiskContext в HE-3** (важно для владельца): glue-фабрика строит
контекст с РОВНО разделом PORTFOLIO_POSITIONS
(active_positions_count / instrument_positions_count из fail-closed
PositionView; instrument_exposure / total_exposure / period_pnl /
consecutive_losses = None) (`composition.py:833-851`). Следствие:
включённые группы MAX_INSTRUMENT_EXPOSURE / MAX_TOTAL_EXPOSURE /
MIN_PERIOD_PNL / MAX_CONSECUTIVE_LOSSES при текущем HE-3-контексте дадут
INDETERMINATE (RISK_STATE_UNAVAILABLE, allowed=False) — для первой
стратегии осмысленны только MAX_ACTIVE_POSITIONS и/или
MAX_POSITIONS_PER_INSTRUMENT (§17, решение владельца + §18 RISK-CTX).

**Свежесть позиции**: подтверждённый watermark обязан ТОЧНО равняться
сигнальному (epoch, state_version) — `composition.py:932-993`
(CORRECTION C/E: strict int, strict equality, no fail-open zero).

**ЖурналыExecution**: ExecutionJournal append-only
(order_created/fill_created/fill_applied/order_cancelled/
order_not_created/…); доставка в Audit Ledger — только через
координатор с итогом READY+RECONCILED
(`virtual_integration.py:895-908`).

## 13. No-Look-Ahead Audit

**Ответы на вопросы ТЗ §9** (все VERIFIED IN SOURCE, кроме отдельно
помеченных):

1. **Доступные данные на текущем событии**: блоку — payload текущего
   RuntimeEvent (только BAR_CLOSED для production блоков) + собственное
   committed-состояние блока (ПРЕДЫДУЩЕЕ — новое состояние коммитится
   после всех блоков, `instance.py:487-519`); DecisionEngine —
   block_outputs текущего события (trace readback) + DecisionState
   (предыдущие наблюдения CROSSES того же условия) + normalized_params;
   SignalInterpreter/RiskGate — только lineage текущего решения.
2. **Прямой доступ к будущим барам**: НЕТ. Driver передаёт события
   по одному строго последовательно (синглтон-батчи,
   `event_driver.py:58-64`); dataset НЕ выдаёт компонентам итератор
   вперёд; единственный способ получить будущие данные — владелец
   положит их в параметры/состояние заранее (вне контура).
3. **Общий history buffer**: НЕТ. RuntimeState хранит last_bar/
   last_price/session_open/processed_event_ids (`instance.py:497-499`)
   — но блокам НЕ передаётся (`:613-620` передаёт только
   block_states[instance_id]). Доступ к last_bar снаружи — только
   snapshot() (read-only, diagnostics).
4. **Собственное состояние блока**: возможно ТОЛЬКО для stateful-блоков
   через `next_state` (`blocks.py:72-82`); у четырёх production блоков
   stateful=false и next_state запрещён ядром (`instance.py:663-668`).
   Накопление истории в context.state возможно только новым stateful
   блоком (новая запись каталога + реализация — отдельное решение).
5. **Обновление state только после успешной обработки**: да —
   `with_committed_event` + integrity_check выполняются после
   `_execute_blocks` всех блоков; любое отклонение оставляет
   состояние ровно прежним (`instance.py:487-519`; docstring
   process_event :396-404).
6. **Прочесть результат будущего события**: нет канала: trace-курсор
   DecisionInputAdapter читает ТОЛЬКО вперёд до текущей записи и
   останавливается на записях с большим sequence_number
   (`decision_input.py:269-282`); DecisionState хранит предыдущие
   наблюдения только после их вычисления (updates применяются после
   оценки, `decision_engine.py:532-537`).
7. **Риск использовать close текущего бара до закрытия**: НЕТ на уровне
   контура: события BAR_CLOSED формируются драйвером только по
   закрытым барам HE-1 (строгая хронология dataset,
   `event_driver.py:68-73`); MARKET_DATA_UPDATE (тик) в историческом
   контуре не генерируется (open_session=False). Условия по close
   текущего бара легальны — это данные ЗАКРЫТОГО бара. Семантика
   «сигнал по незакрытому бару» в контуре не существует.
8. **Как гарантируется отсутствие look-ahead**: комбинацией: (а)
   синглтон-последовательная доставка в порядке (event_time, FIGI)
   (`event_driver.py:32-64`); (б) монотонность времени + непрерывность
   sequence внутри потока в RuntimeInstance (`instance.py:440-471`);
   (в) отсутствие у блоков доступа к чему-либо кроме текущего события
   и собственного состояния; (г) prev-семантика CROSSES строго из
   DecisionState (`condition_evaluator.py:338-347`); (д) свежесть
   RiskContext — точное равенство якорям сигнала (`composition.py:932-993`,
   `gate.py:52-65`); (е) детерминированный merge без look-ahead и
   буферизации (`event_loop.py:124-178`, G-3). — **INFERRED** как
   системное свойство: доказана последовательная доставка + отсутствие
   каналов доступа; полное доказательство «look-ahead невозможен ни при
   каких будущих изменениях» не заявляется (см. риски §18).
9. **Какие тесты доказывают**: H3 test_c_events (payload/порядок),
   test_g_determinism, test_f_isolation; HE test_event_ordering.py,
   test_event_driver_determinism.py, test_event_driver.py, test_determinism.py
   (полные прогоны — идентичные digests), test_he2_a_figi_tiebreaker.py;
   decision_engine test_e_crosses_state.py (prev-семантика CROSSES),
   test_k_determinism.py; HE-P9 pack_10/pack_11 (побитовая
   детерминированность двух инстансов/прогонов).
10. **Дополнительные тесты для первой стратегии** — §20 (группы 10,
    11, 12): no-look-ahead на реальном definition (условия CROSSES по
    двум соседним барам), сравнение профилей на одном dataset,
    инвариант «решение зависит только от [0..t] данных» (replay
    суффикса набора даёт идентичный префикс решений — новый
    интеграционный тест HE-P13/HE-P15).

**Разделение доказанного и рисков**: доказано — последовательность,
транзакционность, отсутствие системных каналов к будущему. Остаточный
риск — только владелец-уровень: (а) operand_param, вычисленный вне
контура на всей истории (владелец кладёт «порог из будущего» в профиль
— контур не может это обнаружить); (б) будущий stateful-блок с
неправильной семантикой next_state (контролируется транзакционностью,
но не содержанием). Оба риска фиксируются в §18 и не являются
дефектами ядра.

## 14. HE-4 Results and Metrics Audit

**Модель результата**: `HistoricalRunResult` (schema
`historical_run_result_v1`, `results.py:159-175`), секции A-G
(:539-857), `result_sha256` = canonical hash полного payload без самого
хеша (:859-868). Источники — только публичные API (заголовок :12-23).
Каждая скалярная метрика — `MetricValue` с состоянием из закрытого
набора MEASURED / UNAVAILABLE / NOT_APPLICABLE / NOT_COLLECTED
(:163-175): ноль данных НЕ выдается за нулевое значение.

### G1. Уже реально измеряются (VERIFIED BY TEST — test_he4_results.py)

| Метрика | Раздел | Источник |
| --- | --- | --- |
| dataset provenance (dataset_sha256, интервал, число баров, per-instrument SHA) | A DatasetProvenanceSection | HE-1 manifest |
| delivery_status, events_submitted/processed/not_processed/rejected, dispatch_failures, delivery_failures, processing_errors, first/last_processed_event_time, clock_final_time, stop_error, rejected_event_id/reason_codes | B EventProcessingSection | HE-2 DeliveryReport + журналы H6/H7.0 |
| decisions_total/permitted/rejected/no_decision/errors; entry_candidates, exit_candidates, entry_rejected, exit_rejected; by_kind; non_decision_records; decision_stream records | C DecisionStatisticsSection | DecisionJournal + ReaderJournal (all_records()) |
| signals_total, entry/exit/no/error_signals, by_signal_kind, reset/repeat/error records | D SignalStatisticsSection | SignalJournal |
| verdicts_total, permitted/blocked/indeterminate/errors, by_verdict_status, integrity_violations | E RiskStatisticsSection | RiskJournal |
| execution_enabled/disabled, order_creation_permission (EXECUTION_NOT_PERMITTED / PERMITTED_BY_CONFIG_GATE), orders_created, fills_created/applied, orders_cancelled, pending_orders, blocked_runtime_instances, order_not_created_by_reason | F ExecutionStatisticsSection | ExecutionEngineSnapshot + ExecutionJournal |
| position_views (open/flat), by_view_status, transitions_by_kind, completed_trades (NOT_COLLECTED) | G PositionStatisticsSection | VPM.position_view() + PositionJournal |

### G2. Доступны из существующих журналов, но ещё не собираются

Источники присутствуют и читаемы, HE-4 их не агрегирует (изменение
HE-4 — отдельное решение владельца, в этом задании НЕ выполняется):

1. **Сырые outputs блоков**: `integration.instances[rid].execution_trace()`
   (каждая event-запись содержит block_outputs, `instance.py:520-530`)
   и `composition.detailed_report()["event_records"][i]["decision_input"]
   ["block_outputs"]` (`composition.py:439-442, :490-491`). Способ
   извлечения: пост-обработка после прогона read-only скриптом
   владельца; в результат HE-4 не попадает (известная граница).
2. **Распределение значений признаков** (гистограммы bar_range/
   candle_body/candle_direction): из тех же trace/block_outputs.
3. **Полные conditions_trace решений** (значения/операнды/исходы
   условий): в каждой записи DecisionJournal (`DecisionResult.as_dict()`,
   `decision_model.py:308-328`) — источник для аналитики причин
   блокировок.
4. **score/threshold распределения**: там же (поля result).
5. **Сигналы в хронологии с event_time**: SignalJournal + decision
   records (event_id связка); composition detailed_report["signals"].
6. **wm_trace/эволюция watermark**: composition detailed_report.

### G3. Невозможно достоверно рассчитать без виртуальных сделок

HE-3 с execution_enabled=False даёт РОВНО НОЛЬ VirtualFill
(§12) — therefore:

| Метрика | Почему невозможна |
| --- | --- |
| net PnL | нет сделок: нет цен входа/выхода, нет объёмов; fees не применяются |
| gross PnL | то же — нет операций |
| win rate | нет завершённых сделок; completed_trades = NOT_COLLECTED даже при наличии fills (нет ратифицированного интерфейса, `results.py:239-241, :810-812`) |
| profit factor | деление на нулевые/отсутствующие PnL |
| maximum drawdown | нет кривой капитала |
| average trade return | нет сделок |
| Sharpe ratio | нет серии доходностей |

HE-4 честно помечает все шесть profitability-метрик UNAVAILABLE (HE-3
конфигурация) / NOT_COLLECTED (определения не ратифицированы) —
`ProfitabilityMetricsSection` (`results.py:838-856`). Любое значение
PnL, выданное вне этого контура, не является результатом прогонa HE.

### G4. Будущие исследовательские метрики (доступны сейчас через журналы)

| Метрика | Источник | Формула | Требуется изменение HE-4? |
| --- | --- | --- | --- |
| количество сигналов по kind | SignalJournal | count(kind) | нет — уже в G1 (D) |
| количество PERMITTED/BLOCKED/INDETERMINATE | RiskJournal | count(status) | нет — уже в G1 (E) |
| распределение признаков | trace block_outputs | histogram per instance/output | пост-обработка; в HE-4 — нет (граница) |
| частота смены решения | DecisionJournal по времени | count(transitions in decision sequence) | нет — пост-обработка |
| число событий / покрытие данных | DeliveryReport | counts + first/last time | нет — уже в G1 (B) |
| сравнение профилей A/B | result_sha256 + sections | diff секций C/D/E двух результатов | нет — см. §15 |

Запрещено придумывать значения метрик: любое число в будущих
отчётах — только из этих закрытых источников.

## 15. Strategy Profile Comparison Architecture

Схема A/B-эксперимента, полностью на существующих API (все шаги
VERIFIED IN SOURCE):

```
DefinitionDocument D (фиксирован; definition_sha256 h_D)
  ├─ ParameterProfile A (profile_id=…A, params_A) → validate_profile → hash_A, config_hash_A
  │    → VirtualRunConfig A (definition_mapping=D, profile_mapping=A,
  │         execution_run_id="run_a_…", data_source_id=…)
  │    → VirtualIntegrationBuilder.build → runner.run → DeliveryReport
  │    → finalize_audit (RECONCILED) → collector.collect → Result A (result_sha256_A)
  └─ ParameterProfile B (профиль B) → … → Result B (result_sha256_B)
Deterministic comparison: diff(Result A.sections, Result B.sections)
```

1. **Как отличать два профиля**: profile_id/profile_version +
   profile_hash + config_hash (§7); профиль A/B обязан иметь РАЗНЫЙ
   identity (иначе validate/store отклонит).
2. **Точные значения параметров**: `params` входят в profile_hash и в
   config_hash; запечены в RunIdentity (profile_hash, config_hash) —
   `virtual_integration.py:795-811`.
3. **Версия стратегии**: strategy_version + definition_sha256 (в
   RunIdentity и decision_config_sha256); профиль обязан совпадать с
   версией (validate.py:66-77).
4. **Dataset hash**: `dataset.manifest.dataset_sha256` → DeliveryReport.
   dataset_sha256 → Result A/B (секция A) — VERIFIED.
5. **Версия каждого BlockExecutor**: паспорт (blocks_payload: block_id,
   block_version per instance) + block_catalog_sha256; в RunIdentity
   (`builder.py:117-128, :172`).
6. **Конфигурация DecisionEngine**: decision_config_sha256 (включает
   definition/profile/config_hash/привязки/порог/cadence) — в каждом
   DecisionResult (`decision_model.py:306`).
7. **Настройки SignalInterpreter/RiskGate**:
   interpretation_policy_version (в signal_sha256) и
   risk_policy_version + risk_policy_sha256 (в профиле и вердиктах) —
   фиксируются автоматически.
8. **Доказательство «отличаются только параметрами»**: equal
   definition_mapping (definition_sha256 идентичен) + equal bindings/
   bindings-структура + равные execution_policy_version/
   risk-параметры/position_policy + равный dataset; различие — только
   profile_hash/config_hash. Сравнение RunIdentity двух прогонов
   показывает РОВНО различающиеся поля.
9. **Исключение случайного изменения definition между прогонами**:
   (а) иммутабельность объекта + definition_sha256 в паспорте и
   RunIdentity; (б) write-once файловое хранение с content_sha256
   (`store.py:83-102`) — файл перезаписать нельзя, загрузка проверяет
   штамп; (в) сборка должна использовать ЗАГРУЖЕННЫЙ из файла документ,
   а не пере-редактируемый dict.
10. **Повторяемость**: два прогона одинаковых (dataset, definition,
    профиль, конфигурация) дают идентичные result_sha256 —
    VERIFIED BY TEST (HE test_determinism.py, pack_10: идентичные
    digests decision-журнала и слой-журналов). Смена execution_run_id
    меняет identity прогона, но не детерминированность значений
    (identity-поля входят в вердикты/сигналы, поэтому result_sha256
    двух прогонов с разными run_id может отличаться в identity-полях —
    для сравнения профилей использовать РАЗДЕЛЫ статистики, а не
    полный hash; либо одинаковый run_id на двух сборках — но он должен
    быть уникален по контракту identity; корректный путь сравнения —
    по секциям C/D/E и по журнальным digests, как в pack_10).

**HE-4 умеет/не умеет** (сводка): умеет — все счётчики G1, provenance,
result_sha256; не умеет — сырые block_outputs, гистограммы признаков,
per-event выборки, profitability (G3). Всё недостающее добывается
пост-обработкой журналов (G2) без изменения HE-4.

## 16. First Strategy Minimal Architecture

Минимальная архитектурная форма первой стратегии (НЕ торговые правила;
имена нейтральные). Все элементы существуют и проверены:

```
УРОВЕНЬ 1 — Market feature computation (уже есть, НЕ меняется):
  bar_range (volatility)   → {"bar_range": float ≥ 0}
  candle_body (volatility) → {"candle_body": float ≥ 0}
  volume_value (volume)    → {"volume_value": float ≥ 0}
  candle_direction (momentum) → {"candle_direction": +1.0/0.0/−1.0}
  (все: BAR_CLOSED-only, stateless, без параметров; роли в definition:
   entry_filter / entry_confirmation — семейство для входных ролей не
   ограничено, проверка ролей только для risk_declaration/exit_rule)

УРОВЕНЬ 2 — Strategy decision logic (владелец описывает данными):
  definition.entry_logic.mandatory: condition_A, condition_B, …
    — операторы gt/ge/lt/le/eq/ne/crosses_* над outputs уровня 1;
    operand_param → параметры профиля (parameter_X, condition_A_operand);
  definition.entry_logic.veto (опционально): OR-условия, TRUE блокирует;
  definition.entry_logic.scoring_groups (опционально):
    Σ weight_i × group_i ≥ threshold_param (веса/порог в профиле);
  definition.exit_logic: НЕ включать (см. ограничение §18 GAP-1);
  DecisionConfig: output_bindings (или пусто — блоки одновыходные),
    scoring_threshold_param (если scoring), cadence_mode=BAR_ONLY.

УРОВЕНЬ 3 — Signal interpretation and risk (НЕ меняется):
  ENTRY_CANDIDATE → ENTRY_SIGNAL → RiskGate.check:
    контекст PORTFOLIO_POSITIONS (FLAT → 0 позиций; OPEN → 1);
    MAX_ACTIVE_POSITIONS: enabled=true, limit=1 → FLAT: 0≥1 false
      → PERMITTED (передаётся execution-границе);
    limit=0 → 0≥0 true → BLOCKED всегда (владелец выбирает осознанно);
  PERMITTED + execution_enabled=False → order_not_created
    (EXECUTION_NOT_PERMITTED) — исполнение НЕ включается;
  BLOCKED → возврат, событие завершено, позиция не меняется.
```

**Что фиксировано архитектурой, что заполняет владелец**:

| Элемент | Кто определяет | Свобода владельца |
| --- | --- | --- |
| состав блоков и ролей | definition (данные) | полный (в рамках каталога: пока только 4 implemented блока) |
| операторы/структура условий | definition | полный (10 операторов, AND/OR-дерево ≤4/≤16, mandatory/veto/scoring) |
| значения порогов/весов | ParameterProfile | полный; литералы в definition запрещены |
| выбор итогового decision | DecisionEngine (фиксирован) | НЕТ — только через структуру definition |
| decision→signal | policy v1 (фиксирован) | НЕТ |
| сигналы→риск | RiskProfile (данные владельца) | значения групп; состав включённых |
| ордера/fills | execution_enabled=False (фиксирован) | НЕТ (до отдельного разрешения владельца) |

**Выразительность текущей модели** (границы для первой стратегии):
выражаемы — любые покоординатные сравнения признаков с порогами,
конъюнкции/дизъюнкции до глубины 4, голосование scoring, пересечение
признаком порога между барами (crosses_*) при одновыходном признаке;
НЕ выражаемы — NOT-группы, сравнение признаков МЕЖДУ экземплярами
(operand_param только свой/definition-level — межэкземплярные ссылки
запрещены `validate.py:131-137`; сравнение двух блоков потребовало бы
нового оператора/фичи H2 — отдельное решение владельца), оконные
средние/максимумы (нет stateful признаков; sma/atr блокированы
контрактом — HE-P8 §10.1 B), position-aware вход (RiskContext знает
только количество позиций).

**Если требуемая логика не выражается** — не создавать новую модель
мысленно: фиксировать пробел (§18) и выносить на отдельный этап
(HE-P11/HE-P12 — §19).

## 17. Owner Decisions Required

Минимальный список. Разделение: **[ОБЯЗАТЕЛЬНО]** — без решения
реализация неоднозначна; **[АРХИТЕКТУРНО]** — можно принять без
изменения торговой логики; **[ОТЛОЖЕНО]** — нужно позже; **[НЕ НУЖНО]**
— для первого прогона.

**[ОБЯЗАТЕЛЬНО]**
1. Торговая идея первой стратегии: какие условия и в какой структуре
   (mandatory/veto/scoring) приводят к ENTRY_CANDIDATE. Аудит не
   выбирает пороги.
2. Значения ParameterProfile A (и, если сравнение нужно сразу, B).
3. Риск-ограничения RiskProfile: какие группы включены и лимиты. При
   текущем HE-3-контексте осмысленны MAX_ACTIVE_POSITIONS и
   MAX_POSITIONS_PER_INSTRUMENT (§12; прочие дадут INDETERMINATE —
   либо владелец осознанно их включит, либо останется на двух
   counting-группах).
4. Конфигурация `PositionOperationPolicy` (vp.build_policy — 11
   блоков: direction, quantity, price, precision, fees, units,
   open_position, reset_clearing, valuation, period + version,
   `virtual_position/policy.py:628-655`): он обязателен для
   VirtualRunConfig, хотя fills не создаются.
5. Инструмент(ы) и привязки bindings (figi, ticker, instrument_id) +
   исторические файлы (InstrumentFileSpec) и таймфрейм данных.
6. strategy_id / strategy_version / profile_id / execution_run_id /
   data_source_id / risk_profile_id / execution_policy_version —
   идентификация прогона (snake_case/SemVer по валидаторам).

**[АРХИТЕКТУРНО, без торговой логики]**
7. Имя/описание/family definition, display_metadata (можно минимально).
8. instance_id имена блоков (dir_block/body_block/… — нейтральные).
9. Хранение definition/profile: файлы write-once (рекомендация §15.9).
10. Каденция: BAR_ONLY (умолчание; исторический контур подаёт только
    BAR_CLOSED — BAR_AND_TICKS не имеет эффекта в HE-3).

**[ОТЛОЖЕНО]**
11. Реализация exit-блоков семейства position_management_exit (GAP-1)
    и вторая стратегия с exit.
12. Дополнительные признаки (stateful/оконные) — новая запись каталога.
13. Сбор сырых outputs/гистограмм в HE-4 (отдельный этап с минимальным
    вмешательством, §14 G2).
14. Включение исполнения (VirtualOrder/Fill) — отдельное разрешение
    владельца, НЕ в этом этапе.

**[НЕ НУЖНО для первого прогона]**
15. promote() блоков на TESTED/ENGINE_SUPPORTED; engine endorsements.
16. Изменения H2/H3/H6/H7 контрактов; новые операторы; NOT-группы.
17. Profitability-метрики (недостижимы без исполнения, §14 G3).

## 18. Architecture Gaps and Risks

| # | Категория | Файл/символ | Причина | Доказательство | Влияние на первую стратегию | Минимальное устранение | Отложить? | Затрагивает защищённые файлы | Авторизация владельца |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GAP-1 | **HIGH** | `strategy_definitions/validate.py:180-191` + каталог (все 7 position_management_exit блоков — SPECIFIED, категория D) | exit-правила требуют family=position_management_exit; реализованных блоков семейства нет | попытка exit_logic с candle_direction → DefinitionError («семейство… а роль exit_rule требует») | первая стратегия entry-only; EXIT_CANDIDATE недостижим | реализовать exit-блок (новая запись каталога + BlockExecutor + владелец) — будущий этап | да | да (каталог + новый production-модуль) | да (новая запись каталога) |
| GAP-2 | **MEDIUM** | `decision_engine/condition_evaluator.py:41-44`; `model.py:120-130` | нет оператора NOT / «not-group»; отрицание только сменой оператора | структура KNOWN_OPERATORS | сложные отрицания многословны, но выразимы | добавить оператор = изменение схемы H2 (закрытый список) | да | да | да |
| GAP-3 | **MEDIUM** | `virtual_execution/composition.py:833-851` | RiskContext HE-3 предоставляет только PORTFOLIO_POSITIONS; exposure/pnl/losses = None | поля None в фабрике | включённые группы без контекстных данных дают INDETERMINATE (allowed=False) — не дефект, но сюрприз для владельца | владелец включает только counting-группы (рекомендация §17.3); расширение контекста — отдельный этап | да | да (composition/glue) | да (для расширения) |
| GAP-4 | **MEDIUM** | `strategy_definitions/validate.py:131-137` | межэкземплярные operand-ссылки запрещены в условиях | проверка ref_instance != instance_id | сравнение признаков двух блоков (напр. body vs range) не выражается одним условием | новый оператор/механизм в H2 — отдельное решение; workaround: definition-level параметр не может быть «значением признака» — только порог | да (для первой стратегии) | да | да |
| GAP-5 | **LOW** | `historical_engine/results.py` (секции A-G) | HE-4 не собирает сырые block_outputs/гистограммы | отсутствуют в секциях | анализ признаков — пост-обработкой журналов (§14 G2) | будущий этап HE-P14 с минимальным вмешательством | да | да (HE-4) | да |
| GAP-6 | **LOW** | `strategy_definitions/model.py:712-716` + `parameter_profiles/model.py:216-220` | стратегия без параметров не имеет валидного профиля (пустые params запрещены) | fail-closed правила | первая стратегия всегда имеет operand-параметры → неприменимо | нет действия | — | нет | нет |
| GAP-7 | **LOW** | `decision_engine/decision_input.py:244-292` | trace readback держит курсор в памяти адаптера; при нештатной последовательности вызовов — DecisionStateError и приостановка | курсорная логика | безопасно: fail-closed + RESET восстанавливает | нет действия | — | нет | нет |
| GAP-8 | **NOT A PROBLEM** | `instance.py:611` | порядок блоков = порядок definition: детерминирован, но не «приоритет» | код | соответствует архитектуре | — | — | нет | нет |
| GAP-9 | **NOT A PROBLEM** | `blocks.py:61-70` | блок не видит чужих outputs — «изоляция», не дефект | код | — | — | — | нет | нет |
| GAP-10 | **NOT A PROBLEM** | profitability UNAVAILABLE | конституционное свойство READ-ONLY HE-3 | §14 G3 | — | — | — | нет | нет |

Риски no-look-ahead владельческого уровня (см. §13): «порог из
будущего» в профиле; будущий stateful-блок с неверной prev-семантикой.
Контур обнаружить не может; контроль — процессный (ревью профиля).

## 19. Future Stage Roadmap

Предварительные имена; разделение скорректировано аудитом (HE-P11
нужен только как «readiness», реализация definition/профиля уже
существует — предлагается объединить подготовку артефактов и стратегию).

### HE-P11 — Strategy artifacts readiness (owner + исполнитель)
- **Цель**: подготовить и валидировать definition + профиль(и) +
  risk/position-конфигурацию как файлы write-once.
- **Файлы**: НОВЫЕ артефакты владельца (JSON definition/profile),
  НОВЫЙ тест-модуль `historical_engine/tests/test_hep11_strategy_artifacts.py`.
- **Разрешено**: создавать артефакты и тесты; НЕ менять защищённые
  модули.
- **Публичные API**: `DefinitionDocument.from_mapping`,
  `validate_references`, `ParameterProfile.from_mapping`,
  `validate_profile`, `build_passport`, `vp.build_policy`,
  `RiskProfile`+`canonical_sha256`, `store.save_definition/
  load_definition_file`.
- **Тесты**: схема-валидация definition/profile; union-universe;
  отрицательные ветки (неизвестный блок/версия, чужой strategy_version,
  пустые params, литералы в conditions, межэкземплярный operand).
- **Критерий приёмки**: definition+профиль проходят
  validate_profile/validate_references; паспорт строится; файлы
  write-once проверены (повторная запись отклонена, загрузка
  верифицирует content_sha256).
- **Готово до HE-P12**: все артефакты валидированы и захешированы.

### HE-P12 — First strategy integration (исполнитель)
- **Цель**: собрать конфигурацию HE-3 из артефактов и выполнить первый
  исторический прогон на малом наборе.
- **Файлы**: НОВЫЙ `historical_engine/tests/test_hep12_first_strategy.py`
  (+ фикстуры данных); НЕ менять `virtual_integration.py` (конфигурация
  передаётся через VirtualRunConfig как есть).
- **Публичные API**: `HistoricalDataSource.load`, `VirtualRunConfig`,
  `VirtualIntegrationBuilder.build`, `VirtualHistoryRunner.run/
  finalize_audit`, `HistoricalRunResultsCollector.collect`.
- **Тесты**: полный прогон DELIVERED; N решений ≥ 0 с ожидаемым
  распределением по закрытым kind'ам; execution disabled; RECONCILED;
  result_sha256 детерминирован.
- **Критерий**: первый осмысленный сигнал (ENTRY_SIGNAL или
  ENTRY_REJECTED с корректной причиной) появляется ЗДЕСЬ — это первый
  этап, где решение реально вычисляется на исторических данных.
- **Запрещено**: включать execution; менять журналы; фильтровать
  результаты.

### HE-P13 — Profile comparison A/B
- **Цель**: два профиля → два прогона → детерминированное сравнение.
- **Файлы**: НОВЫЙ `historical/tests/test_hep13_profile_comparison.py`.
- **Тесты**: RunIdentity различается РОВНО профилем; definition_sha256
  одинаков; секции C/D/E сравнимы; повторные прогоны идентичны.

### HE-P14 — Research metrics (опционально, требует авторизации)
- **Цель**: собрать сырые outputs/гистограммы. Минимальное
  вмешательство: НЕ менять HE-4 — либо пост-обработка журналов, либо
  (по отдельному решению владельца) расширение HE-4 новой секцией.

### HE-P15 — Reproducibility & regression acceptance
- **Цель**: зафиксировать result_sha256/паспорты как регрессионные
  якоря; полный suite зелёный (базовый уровень: 497/150/159+1 —
  воспроизведён в аудите HE-P9).

**Хронология появления возможностей**: осмысленные сигналы — впервые
HE-P12; сравнение профилей — HE-P13; достоверный разговор о доходности
— ТОЛЬКО после отдельного разрешения владельца на виртуальное
исполнение (после HE-P15; в текущих этапах не планируется).

## 20. Test Matrix (для будущей первой стратегии)

| # | Группа | Что проверяется | Расположение | Публичные API | Ожидаемый результат | Дефект, который ловит |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Strategy Definition validation | from_mapping: схема, границы, роли, операторы, литералы запрещены | test_hep11_* | DefinitionDocument.from_mapping, validate_references | DefinitionError на все отрицательные ветки | невалидное определение прошло сборку |
| 2 | ParameterProfile validation | version-match, 1:1 bindings, Stage A типы/диапазоны | test_hep11_* | ParameterProfile.from_mapping, validate_profile | ProfileError | профиль чужой версии применён |
| 3 | Block registration | 4 production executor'а + fixture-каталог в одном реестре | test_hep12_* | ExecutiveBlockRegistry.register, register_production_executors | 7 исполнителей; дубликат/несовместимый — отказ | тихая замена исполнителя |
| 4 | Block output correctness | значения 4 блоков на валидированных барах (прецедент pack_01) | test_hep12_* | executor.execute(make_event…) | точные формулы | смещённая формула |
| 5 | DecisionEngine mapping | условия читают правильные outputs; привязки одновыходных блоков | test_hep12_* | DecisionEngine(DecisionConfig…), DecisionOutputBinding | корректные TRUE/FALSE/INDETERMINATE | перепутанная привязка |
| 6 | DecisionOutput determinism | одинаковый вход → бит-в-бит decision_sha256 | test_hep12/15 | decide() ×2 | идентичность | недетерминизм решения |
| 7 | SignalInterpreter mapping | decision→signal_kind по закрытой таблице | test_hep12_* | SignalInterpreter.interpret | ENTRY_SIGNAL и др. по таблице | подмена сигнала |
| 8 | RiskGate allow/reject | FLAT→PERMITTED при limit=1; лимит превышен→BLOCKED; без профиля→BLOCKED | test_hep12_* | RiskGate.check + RiskContext | вердикты по каноническому порядку | fail-open риск |
| 9 | Runtime event ordering | sequence/time-гварды instance + порядок драйвера | test_hep12_* | process_event, DeliveryReport | OutOfOrderEvent/монотонность | нарушение порядка |
| 10 | No-look-ahead | решение зависит только от [0..t]: прогон суффикса с того же начала даёт идентичный префикс решений; CROSSES не видит будущего | test_hep12/13/15 | full run + decision digests | идентичные digests | look-ahead канал |
| 11 | Repeated run determinism | два прогона — идентичные digests (прецедент pack_10) | test_hep15_* | builder+runner ×2 | равенство digests | скрытая изменяемость |
| 12 | Different profile comparison | A/B: различие РОВНО профилем | test_hep13_* | RunIdentity/секции | определённый diff | протекание definition в профиль |
| 13 | Audit Ledger reconciliation | все слои RECONCILED, координатор READY | test_hep12_* | finalize_audit | RECONCILED ×5 | потеря аудита |
| 14 | HE-4 results consistency | result_sha256 воспроизводим; секции согласованы с журналами | test_hep15_* | collector.collect | консистентность | двойной счёт/выдуманные метрики |
| 15 | Execution disabled | integration.execution_enabled False | test_hep12_* | VirtualRunConfig, integration.execution_enabled | False + отказ при попытке | включение исполнения |
| 16 | Zero VirtualOrder/Fill | snapshot.order_count==0, fill_count==0, kinds отсутствуют | test_hep12_* | engine.snapshot, journal.all_records | нули/отсутствие | утечка исполнения |
| 17 | No broker/network access | AST: импорты сокета/брокера запрещены в новых модулях | test_hep11/12_* | ast-скан (прецедент test_safety.py, test_i_ast_security.py) | отказ на запрещённый импорт | сетевой доступ |
| 18 | No filesystem mutation | прогон не пишет вне разрешённых артефактов | test_hep15_* | временные каталоги | нет посторонних записей | побочные записи |

Не писать сами тесты в этом аудите — только требования к ним.

## 21. Protected Surface Verification

Проверено по git (VERIFIED IN SOURCE):

- HEAD = `5a1b8075800caecf915d67e23632b12f088e33f1` (требуемая база);
- diff `e924d882..5a1b8075` — ровно 2 пути (загрузка поставки HE-P9
  владельцем): посторонних изменений защищённой поверхности нет;
- этим аудитом НЕ изменены: HE-1..HE-4 (`historical_engine/*.py`),
  HE-P1..HE-P9 (`production_blocks/*`, `tests/test_hep*`),
  H2 (`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/**` — включая каталог
  `data/block_catalog_initial_v1.json` и fixture-каталог H3),
  H3 (`strategy_runtime/**`), H4–H7.5 (`decision_engine/`,
  `decision_stream/`, `signal_interpretation/`, `risk_gate/`,
  `virtual_position/`, `virtual_execution/`), H7.4 (`audit_ledger/`),
  glue (`execution_audit_glue/`), H5 (`runtime_orchestration/`),
  H7.6/R2-R8 (`durable_persistence/`), стратегии/`candidate/`,
  все ранее принятые документы;
- единственный новый файл — этот документ;
- commit/push/PR/merge не выполнялись; рабочее дерево не коммитится.

## 22. Final Acceptance Verdict

**READY WITH OWNER DECISIONS**

Обоснование: архитектура, контракты и интеграционный путь первой
стратегии полностью реализованы и соединены (§4); expressiveness
DecisionEngine достаточна для entry-only стратегии с любыми
покоординатными условиями и scoring (§9, §16); no-look-ahead
обеспечен на уровне контура (§13); исполнение конституционно
выключено (§12); HE-4 измеряет исследовательские метрики честно
(§14). Критических архитектурных пробелов (BLOCKER), блокирующих
первый безопасный исторический прогон, не обнаружено. Реализация
заблокирована ТОЛЬКО на решениях владельца, которые невозможно вывести
из контрактов (§17 п.1-6): торговая идея и пороги, значения профилей,
риск-лимиты, позиционная политика, инструменты/данные, идентификация
прогона. Ключевые ограничения, которые владелец должен принять к
сведению: entry-only (GAP-1), рисковые группы HE-3 — counting-only
(GAP-3), без NOT (GAP-2) и без межэкземплярных сравнений (GAP-4).

## 23. Source Evidence Index

Каждая строка: символ — файл:строки — статус — подтверждающие тесты.

**H2 (определения/профили/паспорта/реестр)**
- DefinitionDocument (поля, from_mapping, иммутабельность,
  definition_sha256) — `strategy_definitions/model.py:93-107, 159-256,
  259-407` — VERIFIED IN SOURCE — `test_a_definitions.py`
- BlockRole / ConditionOperator / границы логики — `model.py:86-141` —
  VERIFIED IN SOURCE — `test_a_definitions.py`
- запрет литералов / роли условий — `model.py:537-593` — VERIFIED IN
  SOURCE — `test_a_definitions.py`
- validate_references / collect_param_universe / family-правила —
  `strategy_definitions/validate.py:30-223` — VERIFIED IN SOURCE —
  `test_a_definitions.py`
- ParameterProfile (модель, bindings, пустой params запрещён) —
  `parameter_profiles/model.py:49-232` — VERIFIED IN SOURCE —
  `test_b_profiles.py`
- validate_profile / ValidatedProfile / profile_hash / config_hash —
  `parameter_profiles/validate.py:38-132` — VERIFIED IN SOURCE —
  `test_b_profiles.py`
- StrategyPassport (детерминированная сборка, REGRESSION_ONLY,
  supported_engines) — `strategy_passports/builder.py:108-195` —
  VERIFIED IN SOURCE — `test_d_passports.py`
- BlockRegistration / BlockStatus / BlockFamily / _ENTRY_KEYS (16) —
  `block_registry/model.py:58-94, 140-360` — VERIFIED IN SOURCE —
  `test_c_registry.py`
- DefinitionStore (дубликат запрещён, write-once файлы) —
  `strategy_definitions/store.py:28-102` — VERIFIED IN SOURCE —
  `test_j_persistence_examples.py`
- ParamSpec поля Stage A — `compat/stage_a_bridge.py:218-222,
  245-294` — VERIFIED IN SOURCE — `test_b_profiles.py`

**H3 (runtime)**
- RuntimeEvent (схема, валидация цен/OHLC, freeze) —
  `strategy_runtime/events.py:72-130, 133-174, 182-379` — VERIFIED IN
  SOURCE — `test_c_events.py`
- BlockExecutionContext/Result/Executor + ExecutiveBlockRegistry —
  `strategy_runtime/blocks.py:61-219` — VERIFIED IN SOURCE —
  `test_e_registry.py`, `test_hep1_production_blocks.py`
- RuntimeInstance (гварды, транзакционность, порядок blocks, params,
  trace, snapshot/restore) — `strategy_runtime/instance.py:111-126,
  132-198, 258-283, 395-541, 601-670, 674-800` — VERIFIED IN SOURCE —
  `test_b_lifecycle.py`, `test_d_state.py`, `test_f_isolation.py`,
  `test_g_determinism.py`

**H5 (orchestration)**
- deterministic_stream_merge / SequentialEventLoop / EventLoopResult —
  `runtime_orchestration/event_loop.py:89-293` — VERIFIED IN SOURCE —
  `test_g_determinism.py` (H3), `decision_engine/tests/
  test_i_h5_integration.py`
- RuntimeAssembler.assemble (explicit path, validate_profile при
  сборке) — `runtime_orchestration/assembler.py:105-299` — VERIFIED IN
  SOURCE — `runtime_orchestration/tests` (через HE-3 тесты)

**H6 (decision engine)**
- DecisionInput/Adapter/trace readback — `decision_engine/
  decision_input.py:34-124, 127-297` — VERIFIED IN SOURCE —
  `test_i_h5_integration.py`
- DecisionOutputBinding / DecisionConfig / decision_config_sha256 —
  `decision_engine/decision_config.py:36-170` — VERIFIED IN SOURCE —
  `test_g_params_profiles.py`
- 10 операторов, Клини-логика, CROSSES prev-семантика —
  `decision_engine/condition_evaluator.py:41-89, 156-484` — VERIFIED
  IN SOURCE — `test_a_condition_evaluator.py`, `test_e_crosses_state.py`
- mandatory/veto/scoring/exit вычислители —
  `decision_engine/logic_evaluator.py:92-476` +
  `decision_engine/scoring_evaluator.py:35-154` — VERIFIED IN SOURCE —
  `test_b_mandatory.py`, `test_c_veto.py`, `test_d_scoring.py`,
  `test_f_exit_rules.py`
- DecisionEngine (конструктор, decide, приоритет, изоляция ошибок,
  suspension) — `decision_engine/decision_engine.py:121-592, 721-833` —
  VERIFIED IN SOURCE — `test_h611_corrections.py`,
  `test_h612_corrections.py`, `test_h613_corrections.py`,
  `test_l_end_to_end.py`
- DecisionKind/причины/DecisionResult/build_decision_result —
  `decision_engine/decision_model.py:39-115, 129-200, 281-490` —
  VERIFIED IN SOURCE — `test_matrix_completeness.py`
- DecisionState (prev-наблюдения, dedup, suspension) —
  `decision_engine/decision_state.py:30-177` — VERIFIED IN SOURCE —
  `test_e_crosses_state.py`

**H7.0/H7.1/H7.2.5**
- DecisionStreamReader.consume / DC-1 — `decision_stream/reader.py:262,
  558` — VERIFIED IN SOURCE — `decision_stream/tests`
- Таблица сигналов / политика v1 / зеркала инвариантов —
  `signal_interpretation/policy.py:95-165, 168-255` — VERIFIED IN
  SOURCE — `test_a_decision_signal_mapping.py`
- SignalRecord (self-hash, lineage) — `signal_interpretation/
  model.py:65-83, 153-273` — VERIFIED IN SOURCE —
  `test_b_determinism_sha256.py`
- SignalInterpreter (идемпотентность, RESET, epoch floor) —
  `signal_interpretation/interpreter.py:122-239` — VERIFIED IN SOURCE —
  `test_c_idempotency.py`, `test_d_reset_isolation.py`
- RiskProfile (6 групп, пустой запрещён, self-hash) —
  `risk_gate/policy.py:57-107, 141-285` — VERIFIED IN SOURCE —
  `test_a_profile.py`
- RiskGate.check (9 шагов, EXIT pass-through, fresh-равенство) —
  `risk_gate/gate.py:21-106, 218-373` — VERIFIED IN SOURCE —
  `test_c_entry.py`, `test_d_exit.py`, `test_e_verdict.py`,
  `test_h_deterministic_replay.py`

**H7.3.1/H7.5/H7.4/glue**
- build_policy (11 блоков) — `virtual_position/policy.py:518, 628-655`
  — VERIFIED IN SOURCE — `virtual_position/tests`
- PositionView FLAT/OPEN-инварианты — `virtual_position/model.py
  (ссылки composition.py:895-931)` — VERIFIED IN SOURCE (через
  composition) — `virtual_position/tests`
- ExecutionCompositionRoot.run/_walk_event/_risk_phase —
  `virtual_execution/composition.py:269-372, 372-528, 636-672,
  806-867` — VERIFIED IN SOURCE — `virtual_execution/tests`,
  `test_he3_virtual_integration.py`
- AuditLedger/RunIdentity/координатор — `audit_ledger/ledger.py`,
  `execution_audit_glue/coordinator.py` — VERIFIED IN SOURCE (через
  virtual_integration :663-685) — `test_he3_virtual_integration.py`

**HE-1..HE-4**
- SimulationClock — `historical_engine/clock.py:82-152` — VERIFIED IN
  SOURCE — `test_clock.py`
- HistoricalDataSource/Dataset/Manifest — `historical_engine/
  data_source.py:236-292, 557-679` — VERIFIED IN SOURCE —
  `test_data_source.py`
- HistoricalEventDriver (порядок, синглтоны, sink-контракт,
  DeliveryReport) — `historical_engine/event_driver.py:32-118, 237-330`
  — VERIFIED IN SOURCE — `test_event_driver.py`,
  `test_event_ordering.py`, `test_event_driver_determinism.py`,
  `test_event_driver_safety.py`, `test_he2_a_figi_tiebreaker.py`,
  `test_he2_a_fail_closed_delivery.py`
- VirtualRunConfig/builder/sink/runner — `historical_engine/
  virtual_integration.py:160-356, 486-703, 816-988` — VERIFIED IN
  SOURCE — `test_he3_virtual_integration.py`,
  `test_hep9_computation_pack.py`
- HE-4 секции/статусы/результат — `historical_engine/results.py:159-237,
  539-868, 1001` — VERIFIED IN SOURCE — `test_he4_results.py`
- 4 production blocks — `historical_engine/production_blocks/
  {bar_range,candle_body,volume_value,candle_direction}.py` — VERIFIED
  IN SOURCE (аудит HE-P9 + этот аудит) — `test_hep3/5/7/9*.py`,
  `test_hep1_production_blocks.py`

**Инвентарь тестов, на которые ссылаются статусы** (все существуют на
базе 5a1b8075): historical_engine/tests — 19 файлов; H3 tests — 9;
decision_engine/tests — 16; signal_interpretation/tests — 6;
risk_gate/tests — 9; virtual_execution/tests — 19; virtual_position/
tests — 13; decision_stream/tests — 8; H2 tests — 10. Ранее
воспроизведённый полный прогон: 497 + 150 + 159+1 skipped (аудит
HE-P9, Linux/Python 3.12.16).

**DOCUMENTED ONLY / NOT VERIFIED**: параметры данных владельца
(конкретные инструменты/файлы/таймфрейм) — NOT VERIFIED (не
предоставлены в этом задании); точные стратегии активации
ActiveSelectionManager через путь выбора — VERIFIED IN SOURCE
(assembler.py:253-278), но не покрыты отдельным прогоном этого аудита;
поведение durable_persistence (H7.6) — за границей этого аудита
(известно из принятых отчётов R2-R8, DOCUMENTED ONLY).
