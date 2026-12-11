# SAMSUNG V4 CORE — HISTORICAL ENGINE
# HE3_VIRTUAL_EXECUTION_INTEGRATION_AUDIT.md
# TASK HE-3-AUDIT — VIRTUAL EXECUTION INTEGRATION ARCHITECTURE
# READ-ONLY ARCHITECTURE AUDIT — NO IMPLEMENTATION

Дата аудита: 2026-12-11. Репозиторий: cristal-hub/Samsung-V4-CORE.
Ограничения проекта подтверждены и не нарушены: READ ONLY DATA /
RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY /
NO BROKER EXECUTION / NO AUTOMATIC EXECUTION ACTIVATION / STRATEGY LOGIC
UNCHANGED / NO THRESHOLD OPTIMIZATION / NO FILTER INSTALLATION.
В рамках аудита не создано production-кода, не изменены тесты, не
изменены HE-1/HE-2/HE-2-A, H2–H7.5, R2–R8, стратегии, RiskGate, правила
цены/комиссий/исполнения; не добавлены Backtest Engine, PnL/метрики,
persistence/checkpoints/recovery. Никаких commit/push/PR/merge.

---

## 1. Фактический HEAD и метод аудита

**VERIFIED FACT.** Фактический HEAD `main`: `6a03a938cc8fc8090f6380bcee850df86b969736`
(совпадает с указанной базой; предыдущий `c1628be3` — принятая HE-2-A).
Рабочее дерево чистое, конфликтующих изменений нет.

**VERIFIED FACT.** Защищённые стадии в репозитории:
* HE-1: `historical_engine/data_source.py`, `historical_engine/clock.py`;
* HE-2/HE-2-A: `historical_engine/event_driver.py` (шапка «TASK HE-2
  (+ TARGETED CORRECTION HE-2-A…)»); тесты
  `historical_engine/tests/test_he2_a_fail_closed_delivery.py`,
  `test_he2_a_figi_tiebreaker.py`, отчёты
  `HE1_A_CORRECTION_REPORT.md`, `HE1_B_CORRECTION_REPORT.md`,
  `HE2_IMPLEMENTATION_REPORT.md`, `HE2_A_CORRECTION_REPORT.md`.

**Метод аудита** (read-only): (1) инвентаризация пакетов репозитория;
(2) чтение исходников защищённых стадий с фиксацией классов/методов/
строк; (3) трассировка одного BAR_CLOSED по цепочке; (4) сверка
прецедентов сквозного прогона в `verification/h7_5_gate2_pre/` и
`virtual_execution/tests/`; (5) явная маркировка каждого вывода.
Всё, что не проверено запуском или исходником, помечено NOT VERIFIED.

**Карта пакетов (VERIFIED FACT, фактическая раскладка репозитория):**
`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/` (H2), `Samsung_V4_STAGE_H3/
SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/` (H3),
`runtime_orchestration/` (H.5), `decision_engine/` (H6),
`decision_stream/` (H7.0), `signal_interpretation/` (H7.1),
`risk_gate/` (H7.2.5), `virtual_position/` (H7.3.1), `audit_ledger/`
(H7.4), `virtual_execution/` (H7.5), `execution_audit_glue/` (мост
H7.5→H7.4), `historical_engine/` (HE-1/HE-2), `durable_persistence/`,
`verification/`.

## 2. Карта реальных публичных API (по исходникам)

### 2.1 Runtime и сборка (H3 / H.5)

| Компонент | Путь | Публичный контракт |
|---|---|---|
| `BlockExecutor` (ABC, frozen) | `strategy_runtime/blocks.py:86-105` | `block_id, block_version, outputs, param_names, stateful, execute(BlockExecutionContext)->BlockExecutionResult, initial_state` |
| `ExecutiveBlockRegistry.register` | `strategy_runtime/blocks.py:118+` | регистрация ТОЛЬКО при совместимости со спецификацией (fail-closed: UnsupportedBlock для SPECIFIED ONLY) |
| `RuntimeInstance.process_event` | `strategy_runtime/instance.py:395-541` | только ACTIVE (405-409); instrument/run/stream-epoch/duplicate/sequence/time проверки (414-471); транзакционная фиксация состояния (501-508) |
| `RuntimeInstance.execution_trace()` | `strategy_runtime/instance.py:773` | append-only кортеж замороженных записей (766-773) |
| lifecycle | `strategy_runtime/lifecycle.py:102-114` | CREATED→(initialize)→INITIALIZED→(start)→ACTIVE; RESET→(initialize)→INITIALIZED |
| `RuntimeLifecycleController.activate` | `runtime_orchestration/lifecycle_controller.py:83` | ЕДИНСТВЕННОЕ место `start()` в orchestration (C-3/R-5) |
| `RuntimeAssembler.assemble` | `runtime_orchestration/assembler.py:105-385` | figi/ticker→instrument_id через `InstrumentDirectory.require_instrument_id` (197); явный/выборный путь стратегии/профиля (203-278); `validate_profile` (283); `build_passport`+`verify_passport` (311-324); `manager.create_instance` (334-342); `RunSpecBuilder.build`+`run_registry.register` (348-365); `initialize()` (377); **активацию НЕ выполняет** (106-108) |
| `EventDispatcher(instances, run_registry)` | `runtime_orchestration/dispatcher.py:94-106` | instances — Mapping[rid→RuntimeInstance]; результат `DispatchOutcome` (65-76): `accepted, kind, reason_code (закрытый словарь, 79-86), …` |
| `SequentialEventLoop.run(batch)` | `runtime_orchestration/event_loop.py:90-98` | → `EventLoopResult(outcomes, processed_count, failed_count, has_failures)`; `deterministic_stream_merge` (event_loop.py:124) |
| `InMemoryBarSource` | `runtime_orchestration/bar_source.py` | штатный источник RuntimeEvent (использован HE-2) |

### 2.2 Решения и сигналы (H6 / H7.0 / H7.1)

| Компонент | Путь | Публичный контракт |
|---|---|---|
| `DecisionEngine.decide(DecisionInput)` | `decision_engine/decision_engine.py:428-560+` | → `Optional[DecisionResult]`; `kind="reset"`→None (457-464); приостановка `DecisionStateError` (466-473, P-24); SESSION_*→SESSION_BOUNDARY (475-477); каденция BAR_ONLY (482-487); дедупликация `self._state.register_event` (489-494, P-19: дубликат→приостановка) |
| `DecisionInputAdapter.align(batch, EventLoopResult)` | `decision_engine/decision_input.py:142-180` | пары (event, outcome) 1:1 в порядке `deterministic_stream_merge`; рассинхронизация→`DecisionInputError` |
| `DecisionInputAdapter.build_input(instance, event, outcome)` | `decision_engine/decision_input.py:183+,200-291` | читает `instance.execution_trace()` курсором по runtime_instance_id ТОЛЬКО вперёд; несовпадение→`DecisionStateError` (fail-closed) |
| `DecisionResult` (frozen) | `decision_engine/decision_model.py:282-310` | `decision, reasons, entry_part, exit_part, score, threshold, conditions_trace, decision_sha256, runtime_instance_id, execution_run_id, instrument_id, event_id, event_type, sequence_number, stream_epoch, state_version_after, decision_config_sha256`; создаётся только через `build_decision_result()` |
| `DecisionJournal.append_decision/reset/delivery_failure/cadence_not_selected` | `decision_engine/decision_journal.py:150-175` | append-only журнал решений |
| `DecisionStreamReader.consume(event, outcome, result, engine, …)` | `decision_stream/reader.py:558-600+` | → кортеж 0/1 элементов: DC-1 `DecisionEvent` / DC-2 `ResetNotice` / DC-3 `SuspensionNotice` / DC-4 `DeliveryFailureNotice`; bindings `InstanceBinding` (reader.py:166-192); курсоры/эпохи/приостановки; `source_digest(journal)` (reader.py:374) |
| `DecisionEvent` (frozen) | `decision_stream/events.py:97-126` | `decision_sha256` — первичный ключ (hex64) |
| `SignalInterpreter.interpret(DecisionEvent)` | `signal_interpretation/interpreter.py:208-263` | → `SignalRecord`; `is_processed` (163), `signal_for` (170), `apply_reset` (407) |
| `SignalRecord` (frozen) | `signal_interpretation/model.py:154-248` | DC-5; `as_dict()` (248) |

### 2.3 Риск, позиции, исполнение, журнал (H7.2.5 / H7.3.1 / H7.4 / H7.5)

| Компонент | Путь | Публичный контракт |
|---|---|---|
| `RiskGate.check(signal, context=None, *, processing_timestamp=None)` | `risk_gate/gate.py:294-378` | → `RiskVerdict`; EXIT без контекста (integrity-only, RQ-1); ENTRY без контекста при включённых группах→INDETERMINATE (RQ-3/RQ-6); повтор `signal_sha256` с финальным вердиктом→`RiskGateStateError`; fail-closed до успешной оценки; часы НЕ читает (V-9=B) |
| `RiskGate.set_profile / profile_for` | `risk_gate/gate.py:245/287` | профиль риска по runtime_instance_id |
| `RiskContext` | `risk_gate/context.py:311-353` | поставляется владельцем (PD-16 glue-адаптер; composition сам RiskContext НЕ конструирует) |
| `RiskVerdict` | `risk_gate/verdict.py:147-294` | `verdict_status`/`allowed` — инвариант `allowed ⇔ PERMITTED` (291-294) |
| `VirtualPositionManager(policy)` | `virtual_position/manager.py:192-199` | `register_slot_identity` (262); `apply(signal, verdict)` (594) → переходы `OPENED/CLOSED` (963/1036); `advance(rid, stream_epoch, …)` (458, PD-20 — единственное подтверждение); `on_reset` (1134); watermark-инвариант (1106) |
| VPM views | `virtual_position/views.py:43,80,99,126` | `build_position_view`, `freshness_snapshot`, `evaluate_mark`, `build_portfolio_view` — чтение открытых позиций |
| `AuditLedger(run_identity)` | `audit_ledger/ledger.py:75-88` | `observe(layer, record)` (389), `observe_many` (406); слои `DECISION_STREAM/SIGNAL/RISK/POSITION/EXECUTION/LEDGER` (`audit_ledger/dictionaries.py:34-39`); `reconcile` (567); genesis-хеш (145); `recover` (211); `processing_timestamp` — метка владельца (372) |
| `ExecutionConfig` | `virtual_execution/models.py:58-98` | `execution_policy_version`, `execution_enabled=False` (по умолчанию; включение ТОЛЬКО явной конфигурацией, U-7), `price_event_kinds` v1 — РОВНО `{BAR_CLOSED}` (ED-6, 87-92); frozen; `execution_config_sha256` (94-98) |
| `VirtualOrder` / `VirtualFill` | `virtual_execution/models.py:118/292` | frozen; identity из `ORDER_IDENTITY_FIELDS`; полная цепочка sha256: `decision_sha256, signal_sha256, verdict_sha256, execution_config_sha256` (137-160) |
| `ExecutionEngine(policy, …)` | `virtual_execution/engine.py:167+` | `PositionStateSource` Protocol (91-123); `pending_orders` (257); `blocked_runtime_instances` (254); `config_sha256` (247); recovery (251) |
| `NextBarOpenPriceProvider`, `next_bar_open_price_payload`, `build_execution_price` | `virtual_execution/pricing.py:188-260` | правило цены v1: NEXT-BAR-OPEN с causality-токеном (событие-основание — цена закрытия ПРЕДЫДУЩЕГО бара; исполнение по open ПОСЛЕДУЮЩЕГО бара) |
| `ExecutionCompositionRoot` | `virtual_execution/composition.py:269-295,372-436` | ЯВНО принимает: `position_policy, execution_config, position_manager, event_loop, decision_input_adapter, decision_engine, stream_reader, signal_interpreter, risk_gate, risk_context_factory, stream_merge, instance_reactivator, instance_resolver, price_provider, engine, journal` (277-295); `run(batch, mode="interleaved"|"batch_post_pass")` → `ExecutionEngineResult` (372); `detailed_report()` (440) |
| `_walk_event` (цепочка) | `virtual_execution/composition.py:471-530+` | шаг 1 H6 decide → шаг 2 FILL-фаза окна (ED-27) до advance → шаги 3-5 Reader+Interpreter/RESET-протокол → шаг 6 VPM advance (PD-20) |
| `ExecutionAuditCoordinator` | `execution_audit_glue/coordinator.py:133-250` | мост `ExecutionJournal`→`AuditLedger`: `deliver()` (250), карантин (381), reconcile-статусы |

## 3. Последовательность прохождения одного BAR_CLOSED

**VERIFIED FACT** (составлено из исходников; сквозной прецедент — GATE-2
harness `verification/h7_5_gate2_pre/gate2_harness/` и
`virtual_execution/tests/`):

1. HE-2 `HistoricalEventDriver` продвигает `SimulationClock` к времени
   бара и передаёт синглтон `(RuntimeEvent(BAR_CLOSED),)` в sink
   (`historical_engine/event_driver.py`, план: порядок
   `(event_time UTC, FIGI)`; fail-closed при отказе — HE-2-A).
2. Sink — штатная точка входа H7.5: `ExecutionCompositionRoot.run`
   (composition.py:372-436) → `event_loop.run(batch)`
   (`SequentialEventLoop`) → `EventDispatcher` →
   `RuntimeInstance.process_event` (требование ACTIVE,
   instance.py:405-409).
3. Runtime: проверки принадлежности/дубликата/последовательности/времени
   (414-471) → `_execute_blocks` (487) → фиксация нового состояния
   (`last_bar` обновляется payload'ом бара, 497-508) → integrity_check
   (510-518: ошибка → instance FAILED) → запись в `execution_trace`
   (520-530) → `EventProcessingResult` (531-541).
4. `DispatchOutcome` (dispatcher.py:65-76) возвращается в
   `EventLoopResult` → composition `_walk_event` (471+):
   `decision_input_adapter.build_input(instance_resolver(rid), event,
   outcome)` читает `execution_trace()` → `decision_engine.decide(...)`
   → `Optional[DecisionResult]`.
5. `stream_reader.consume(...)` → DC-1 `DecisionEvent` →
   `signal_interpreter.interpret(...)` → `SignalRecord`
   (`_downstream_items`, composition.py:521+).
6. `risk_gate.check(signal, risk_context_factory(...))` →
   `RiskVerdict`; при `allowed` → `position_manager.apply(signal,
   verdict)` (H7.3.1: транзицин OPEN/CLOSE виртуальной позиции).
7. FILL-фаза окна (шаг 2, ED-27): `ExecutionEngine` на price-событии
   (`price_event_kinds == {"BAR_CLOSED"}`) формирует `VirtualOrder`/
   `VirtualFill` по правилу NEXT-BAR-OPEN (pricing.py:188-260).
8. VPM `advance` (PD-20) подтверждает переходы; журналы H6/H7.0/H7.1/
   H7.2.5/H7.3/H7.5 поставляются в `AuditLedger` слоями (H7.4), мост —
   `ExecutionAuditCoordinator` (execution_audit_glue).

## 4. Точная схема связей между компонентами

```
HistoricalDataset(HE-1) ──> HistoricalEventDriver(HE-2) ──sink──>
ExecutionCompositionRoot(H7.5, composition.py:269)
  ├── SequentialEventLoop(H5) ──> EventDispatcher(H5) ──>
  │     RuntimeInstance(H3, ACTIVE) ──process_event──> RuntimeState +
  │     execution_trace ──> DispatchOutcome/EventLoopResult
  ├── DecisionInputAdapter(H6) ──> DecisionEngine(H6).decide ──>
  │     DecisionResult ──> DecisionJournal(H6)
  ├── DecisionStreamReader(H7.0).consume ──> DecisionEvent/Notices
  ├── SignalInterpreter(H7.1).interpret ──> SignalRecord
  ├── RiskGate(H7.2.5).check(SignalRecord, RiskContext) ──> RiskVerdict
  ├── VirtualPositionManager(H7.3.1).apply / .advance ──> позиции
  ├── ExecutionEngine(H7.5) + NextBarOpenPriceProvider ──>
  │     VirtualOrder / VirtualFill ──> ExecutionJournal
  └── ExecutionAuditCoordinator(glue) ──> AuditLedger(H7.4, слои)
```

Все стрелки — существующие публичные вызовы; ни одна связь не требует
изменения защищённых пакетов.

## 5. Существующие ограничения и блокеры

**BLOCKER (для полноценного backtest стратегии, НЕ для HE-3 как слоя):**
Производственные `BlockExecutor`-реализации В РЕПОЗИТОРИИ ОТСУТСТВУЮТ.
Единственные реализации — тестовые
(`runtime_test_blocks/technical.py`: `CONST_OUTPUT_EXECUTOR` :50,
`LINEAR_COUNTER_EXECUTOR` :90, `LAST_PRICE_DELTA_EXECUTOR` :145,
агрегат `RUNTIME_TEST_EXECUTORS` :161; назначение зафиксировано в
заголовке файла :1-16 — «исключительно для доказательства работы
Runtime… НЕ торговая стратегия»). Пакет `candidate/` не содержит
исполнителей (только документы/аудиты/патчи; `strategies/__init__.py`
пуст). `ExecutiveBlockRegistry.register` fail-closed отклонит любую
реализацию без совместимой спецификации (blocks.py:118+). **Последствие:**
`DecisionEngine` вычисляет условия по `block_outputs`
(decision_engine.py:305-387) — без производственных исполнителей
реальные индикаторы стратегии не производятся, и прогон показывает
работоспособность КОНТУРА, а не торговую результативность стратегии.
Создание production-executors — отдельная авторизованная стадия, НЕ HE-3.

**Ограничения (VERIFIED FACT):**
* `process_event` требует ACTIVE — сборка (assembler) активацию не
  выполняет; активация — явный шаг владельца
  (`RuntimeLifecycleController.activate`, lifecycle_controller.py:83).
* `ExecutionConfig.execution_enabled=False` по умолчанию; включение —
  только явная конфигурация composition root владельцем (U-7,
  models.py:70-73). HE-3 не имеет права включать его автоматически.
* Комиссии/PnL в H7.5 отсутствуют по построению (grep по
  `virtual_execution/` — совпадений нет): VirtualOrder/VirtualFill —
  виртуальные конструкции без денежного слоя. Придумывать комиссии в
  HE-3 запрещено (ТЗ §6).
* `price_event_kinds` v1 — только `BAR_CLOSED` (ED-6): историческая
  5M-сетка HE-1 совместима без изменений.

## 6. Production executors vs test executors

**VERIFIED FACT.**
* Production executors: **0** (отсутствуют во всём репозитории; grep
  `class .*Executor` — только `BlockExecutor` ABC и тестовые константы).
* Test executors (исключительно тестовые, нейтральные, без торговой
  логики): `test_const_output`, `test_linear_counter`,
  `test_last_price_delta` — `runtime_test_blocks/technical.py:50/90/145`.
* Тестовые не выдавать за производственные: их outputs годятся для
  проверки проводки контура (GATE-2 harness так и делает), но НЕ для
  воспроизведения решений реальной стратегии.

## 7. Возможность повторного использования ExecutionCompositionRoot

**VERIFIED FACT — ДА.** `ExecutionCompositionRoot.__init__`
(composition.py:277-295) принимает ВСЕ компоненты цепочки как явные
зависимости (никакого service-locator): `event_loop`,
`decision_input_adapter`, `decision_engine`, `stream_reader`,
`signal_interpreter`, `risk_gate`, `position_manager`, `engine`,
`execution_config` + владелец-колбэки `risk_context_factory`,
`stream_merge`, `instance_reactivator`, `instance_resolver`,
`price_provider`. Режим драйвера по умолчанию — `interleaved`
(composition.py:372-436; совпадает с HE-2 sink-семантикой). Прецедент
сквозного прогона — GATE-2 harness (verification/h7_5_gate2_pre) и
`virtual_execution/tests/` (test_correction_b_contract.py,
test_gate9_post.py и др. конструируют корень с реальными компонентами).

## 8. Необходимые конфигурации виртуального режима

**ARCHITECTURAL PROPOSAL** (всё — существующие публичные параметры):
1. Экземпляры: `RuntimeAssembler.assemble(figi, ticker, …,
   data_source_id=<id исторического набора>)` (assembler.py:173-185,
   data_source_id фиксируется в RunSpec) на каждый инструмент набора;
   инъекция `RuntimeManager` с детерминированным
   `SequentialIdGenerator` для воспроизводимости (assembler.py:118-125).
2. Активация: `RuntimeLifecycleController.activate(instance)` для
   каждого экземпляра — явный шаг HE-3-конфигурации (не скрывается).
3. `ExecutionConfig(execution_policy_version=<фиксированная v1>,
   execution_enabled=False)` — значение по умолчанию; включение True —
   ТОЛЬКО явным решением владельца (U-7), HE-3 не активирует.
4. `risk_context_factory` — glue-фабрика `RiskContext` из данных бара
   (PD-16; класс `RiskContext` — context.py:311).
5. `instance_resolver` / `instance_reactivator` — отображения rid→
   RuntimeInstance и reinitialize→activate (R-5) на границах батчей.
6. `price_provider` — `NextBarOpenPriceProvider` (pricing.py:259) над
   историческими барами HE-1.
7. `stream_merge` — ровно `deterministic_stream_merge` H.5
   (composition.py:290-292).
8. Аудит: `AuditLedger(run_identity=…)` + `ExecutionAuditCoordinator`
   (coordinator.py:171) с journal'ами стадий.
9. Время: только `SimulationClock` (HE-1) и `event_time` событий;
   `processing_timestamp` — метка владельца из исторического контекста
   (risk gate/ledger часы не читают: gate.py:294-330 «Risk Gate часы не
   читает», ledger.py:372). Системное время в исторических решениях не
   используется.

## 9. API, используемые без изменений (итог)

**VERIFIED FACT — без изменений защищённых стадий используются:**
RuntimeAssembler, RuntimeLifecycleController, EventDispatcher,
SequentialEventLoop, InMemoryBarSource, DecisionInputAdapter,
DecisionEngine, DecisionStreamReader, SignalInterpreter, RiskGate,
VirtualPositionManager (+views), AuditLedger, ExecutionEngine,
ExecutionCompositionRoot, ExecutionAuditCoordinator, все журналы.
Изменений контрактов H2–H7.5, R2–R8 не требуется.

## 10. API, требующие отдельной авторизации

**ARCHITECTURAL PROPOSAL / NOT VERIFIED (вне HE-3):**
1. Производственные `BlockExecutor`-реализации (индикаторы/логика
   стратегии) — их создание и регистрация против спецификаций H2;
   без них backtest стратегии не воспроизводит торговую логику
   (см. §5 BLOCKER). Требует отдельного ТЗ и авторизации владельца.
2. `ExecutionConfig.execution_enabled=True` — явная авторизация
   владельца (U-7). Для виртуального прогона с фиксацией ордеров без
   исполнения достаточно False.
3. Комиссии/PnL/метрики — отсутствуют в H7.5 по построению; добавление
   — новая стадия, не HE-3.
4. Persistence/recovery (`durable_persistence`, RecoverySession —
   composition.py:1284) — вне HE-3.

## 11. Предлагаемая архитектура HE-3

**ARCHITECTURAL PROPOSAL.** HE-3 = тонкий интеграционный слой
`historical_engine/` (новый модуль, например `virtual_integration.py`,
+ адресные тесты) без изменения защищённых пакетов:

1. **VirtualRunConfig** (владелец): list инструментов (figi/ticker),
   идентификаторы стратегии/профиля, `ExecutionConfig` (False по
   умолчанию), флаг явного включения исполнения (владелец).
2. **VirtualIntegrationBuilder**: собирает stores H2 + реестры +
   `InstrumentDirectory` + `RuntimeAssembler` (детерминированный
   id-generator) → `AssemblyResult` на инструмент → явная активация
   через `RuntimeLifecycleController` → реестр rid→instance.
3. **HistoricalExecutionSink** (адаптер для HE-2 `runtime_sink`):
   singleton-батч HE-2 → `ExecutionCompositionRoot.run(batch,
   mode="interleaved")`; результат (`EventLoopResult` от штатного
   loop'а корня) возвращается драйверу — HE-2-A контракт проверки
   отрицательных результатов сохраняется.
4. **Компоненты контура**: один набор `DecisionEngine`,
   `SignalInterpreter`, `RiskGate`, `VirtualPositionManager`,
   `ExecutionEngine`, `AuditLedger` на прогон; привязка по
   `runtime_instance_id` (все API уже per-rid).
5. **Отчёт**: `ExecutionEngineResult` + `detailed_report()` + сводки
   журналов (без PnL/метрик).
6. **Fail-closed**: любая ошибка компонента пробрасывается (HE-2-A
   остановит прогон); повторов нет; DELIVERED не маскирует отказ.

## 12. Чёткий scope следующего implementation task (HE-3)

В HE-3 ВХОДИТ: модуль интеграции в `historical_engine/` (конфиг,
builder, sink-адаптер, отчёт); адресные тесты (сквозной прогон
исторического набора через composition root с тестовыми блоками;
fail-closed при отказе контура; отсутствие активации execution по
умолчанию; отсутствие системного времени); отчёт стадии.
В HE-3 НЕ ВХОДИТ: production executors (отдельная стадия), стратегии/
параметры, комиссии/PnL/метрики, TOP10, оптимизация, persistence/
recovery, включение `execution_enabled`, любые изменения H2–H7.5/R8 и
HE-1/HE-2/HE-2-A.

## 13. Критерии приёмки HE-3

1. Сквозной прогон исторического набора (≥2 инструмента, равные
   времена — FIGI-порядок) через `ExecutionCompositionRoot` без
   изменения защищённых файлов (git diff пуст вне `historical_engine/`).
2. Для каждого BAR_CLOSED: ровно один вызов `decide`; дубликат события
   → приостановка instance (P-19/P-24), прогон fail-closed останавливается
   честным статусом (HE-2-A `STOPPED_RUNTIME_REJECTION` при отказе
   контура).
3. `ExecutionConfig.execution_enabled` не включается кодом HE-3;
   price-события — только BAR_CLOSED (ED-6).
4. `SimulationClock` = времени события на каждом шаге; в журналах нет
   системного времени (только owner-метки `processing_timestamp`).
5. Все журналы (H6/H7.0/H7.1/H7.2.5/H7.3/H7.5) доставлены в
   `AuditLedger` (слои §2.3); reconcile без ошибок целостности.
6. Повторный прогон того же набора → побитово одинаковые
   decision_sha256/порядок событий/отчёты (детерминизм).
7. Полный pytest существующих стадий — без регрессий; новые тесты HE-3
   зелёные; OS/Python указаны честно.

## 14. Что должно остаться за пределами HE-3

* Создание/регистрация производственных BlockExecutors (индикаторы,
  торговая логика) — отдельная авторизованная стадия (BLOCKER §5).
* Включение `execution_enabled=True`, комиссии, PnL, SL/TP, метрики,
  TOP10, оптимизация параметров.
* Persistence/resume/recovery (`durable_persistence`, RecoverySession).
* Изменения HE-1/HE-2/HE-2-A, H2–H7.5, R2–R8, нормативных документов.
* Любые брокерские/сетевые/живые функции; системное время в решениях.

---

## Краткий ответ

**Можно ли реализовать HE-3 без изменения защищённых стадий?**

### YES — можно

Обоснование фактами: `ExecutionCompositionRoot`
(virtual_execution/composition.py:269-295) спроектирован как явная
композиция ВСЕХ компонентов цепочки — H3 loop/dispatcher, H6
adapter+engine, H7.0 reader, H7.1 interpreter, H7.2.5 RiskGate,
H7.3.1 VPM, H7.5 engine — и уже соединяет их в `_walk_event`
(composition.py:471+) без участия интеграционного кода. HE-3 сводится
к: сборке/активации экземпляров существующими `RuntimeAssembler`
+ `RuntimeLifecycleController`, подстановке исторического источника
(HE-2 driver → sink → `run()`), владелец-колбэкам
(`instance_resolver`, `instance_reactivator`, `risk_context_factory`,
`price_provider`) и доставке журналов в `AuditLedger` через
`ExecutionAuditCoordinator`. Ни один из этих шагов не требует правки
защищённых контрактов.

Ограничения (чётко указанные, не влияющие на интеграцию):
(1) производственные executors отсутствуют — контур проверяется на
тестовых блоках, торговая результативность стратегии требует
отдельной авторизованной стадии (§5 BLOCKER, §10 п.1);
(2) `execution_enabled` остаётся False без явной авторизации владельца;
(3) комиссии/PnL в H7.5 отсутствуют по построению и не входят в HE-3.
