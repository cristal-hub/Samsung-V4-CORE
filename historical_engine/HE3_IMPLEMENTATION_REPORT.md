# historical_engine/HE3_IMPLEMENTATION_REPORT.md
# SAMSUNG V4 — HISTORICAL ENGINE, TASK HE-3-IMPLEMENTATION-01
# HISTORICAL -> EXISTING SAMSUNG RUNTIME INTEGRATION.
# IMPLEMENTATION — VIRTUAL EXECUTION DISABLED.
# РЕВИЗИЯ: HE-3-A2 (PUBLIC API COMPLIANCE CORRECTION).

Базовая линия: `03ddd542b028409c94f4a6004515dfac524b9298` (ветка main;
исходная реализация — базовая линия `659b9a8cf2872e0d6ca25cb1c3638b5e53b12065`,
основание — принятый аудит
`01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/
HE3_VIRTUAL_EXECUTION_INTEGRATION_AUDIT.md`, редакция HE-3-A1).
Дата отчёта: 2026-12-11.

КОРРЕКЦИЯ HE-3-A2 (настоящая редакция): устранено единственное найденное
нарушение публичного API — сборка slot-identity VPM переведена с
приватного `vpm._register_slot_identity(rid, identity)` на ПУБЛИЧНЫЙ
`vpm.register_slot_identity(runtime_instance_id=rid, identity=identity)`
(контракт C-2, virtual_position/manager.py:262-296; R6-IMPLEMENTATION-01,
OD-NEW-3 ACCEPT WITH STRICT SCOPE — ратификация 2026-12-09). Тот же
runtime_instance_id, тот же объект SlotIdentity, прежний
детерминированный порядок регистрации (по FIGI), прежняя fail-closed
семантика. Добавлена обязательная проверка
`test_he3_a2_public_slot_identity_api` (AST: ни одного обращения к
приватному методу в коде модуля; поведенчески: сборка вызывает РОВНО
публичный метод по одному разу на каждый rid; no-op при идентичной
identity и PositionConfigError при отличающейся). H7.3.1 и его
приватный метод не изменены.

Ограничения проекта подтверждены и не нарушены: READ ONLY DATA /
RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY /
NO BROKER EXECUTION / NO AUTOMATIC EXECUTION ACTIVATION / STRATEGY LOGIC
UNCHANGED / NO THRESHOLD OPTIMIZATION / NO FILTER INSTALLATION.
Не выполнены commit/push/PR/merge.

---

## 1. Реализованные файлы

Только НОВЫЕ файлы (существующие файлы HE-1/HE-2/HE-2-A, H2–H7.5,
R2–R8 и нормативная документация не изменены — подтверждение в §9):

| Файл | Назначение | Размер |
|---|---|---|
| `historical_engine/virtual_integration.py` | Единственный production-модуль HE-3: VirtualRunConfig, VirtualIntegrationBuilder, VirtualIntegration, HistoricalExecutionSink, VirtualHistoryRunner | 995 строк |
| `historical_engine/tests/test_he3_virtual_integration.py` | Обязательные тесты HE3-T01..T12 (ТЗ §9) + HE-3-A2 compliance | 892 строки |
| `historical_engine/HE3_IMPLEMENTATION_REPORT.md` | Этот отчёт | — |

Никаких дополнительных production-модулей не потребовалось: интеграция
реализована одним основным модулем (ТЗ §5).

## 2. Архитектура интеграции

HE-3 — тонкий интеграционный слой, соединяющий исторический источник
HE-1/HE-2 с СУЩЕСТВУЮЩИМ ядром Samsung. Ни один защищённый пакет не
изменяется и не дублируется; все компоненты — настоящие экземпляры
существующих публичных классов.

**VirtualRunConfig** (frozen dataclass): исторический набор HE-1,
привязки (figi, ticker, instrument_id) с обязательным точным покрытием
figi набора (fail-closed), документ стратегии/профиль H.2,
execution_run_id (валидация штатной `validate_execution_run_id` H.3),
data_source_id, метка execution_policy_version, ограничения RiskGate
владельца, связки условий H6, политика позиций VP-2 (готовый публичный
тип из `vp.build_policy`). **Поля `execution_enabled` НЕ существует** —
режим исполнения зафиксирован на уровне модуля константой
`EXECUTION_DISABLED`; у вызывающего кода нет способа незаметно включить
исполнение (ТЗ §6.1).

**VirtualIntegrationBuilder.build(config) → VirtualIntegration** —
детерминированная сборка (порядок инструментов — по FIGI):
1. Реестры H.2/H.3: по умолчанию ПРИНЯТЫЙ каталог fixture-блоков H.3
   (`runtime_test_blocks/data/runtime_test_fixture_catalog_v1.json`,
   `allow_fixtures=True`) + штатные тестовые исполнители
   `RUNTIME_TEST_EXECUTORS`; владелец может передать производственные
   реестры через параметры конфигурации `specification_registry` /
   `executive_registry` без изменения модуля (производственных
   исполнителей в репозитории нет — BLOCKER аудита HE-3-A1 §5).
2. `InstrumentDirectory.bind`, `ExecutionRunRegistry` с
   детерминированным генератором, `RuntimeManager` с
   `SequentialIdGenerator`, `RuntimeAssembler.assemble` для каждого
   инструмента → **явная активация** `RuntimeLifecycleController.activate`
   с проверкой `to_status == "ACTIVE"` (никакой скрытой активации).
3. Fail-closed проверка ЕДИНОЙ RunSpec-идентичности всех инструментов
   (`run_spec_sha256()` побитово равен).
4. Полный downstream: `EventDispatcher` + `SequentialEventLoop` (H5),
   `DecisionEngine` + `DecisionInputAdapter` (H6), `DecisionStreamReader`
   (H7.0), `SignalInterpreter` (H7.1), `RiskGate` + `RiskProfile` из
   конфигурационных ограничений владельца (H7.2.5), `VirtualPositionManager`
   + slot-identity через ПУБЛИЧНЫЙ `vpm.register_slot_identity
   (runtime_instance_id=…, identity=…)` — контракт C-2
   (virtual_position/manager.py:262-296); коррекция HE-3-A2,
   приватный канал регистрации не используется (H7.3.1),
   `ExecutionEngine` + `NextBarOpenPriceProvider` +
   `VpmPositionStateSource` (H7.5), `ExecutionCompositionRoot` с
   владельческими колбэками `risk_context_factory` (PD-16,
   PORTFOLIO_POSITIONS из публичного position_view), `stream_merge =
   deterministic_stream_merge`, `instance_reactivator` (R-5 полный
   публичный цикл reinitialize→activate), `instance_resolver`.
5. Реальный Audit Ledger (§6 отчёта) + glue-координатор.

**HistoricalExecutionSink** — адаптер `HistoricalEventDriver.runtime_sink`
(ТЗ §6.3): синглтон-батч HE-2 → `ExecutionCompositionRoot.run(batch,
mode="interleaved")` → fail-closed проверки фактической обработки →
доставка журналов в реальный Audit Ledger → возврат фактического
`ExecutionEngineResult` драйверу (семантика проверки HE-2-A сохранена).

**VirtualHistoryRunner** — соединяет интеграцию с штатным
`HistoricalEventDriver(dataset, SimulationClock, runtime_sink=sink,
instrument_directory, execution_run_id, stream_epoch, source_label)`;
`run()` → штатный `DeliveryReport`; `finalize_audit()` — финальная
сверка всех слой-журналов с chain Ledger.

## 3. Использованные реальные публичные API (без изменения контрактов)

* HE-1/HE-2: `HistoricalDataSource.load`, `HistoricalDataset`,
  `SimulationClock`, `HistoricalEventDriver`, `DeliveryReport`
  (historical_engine/data_source.py, clock.py, event_driver.py);
* H.3: `ExecutiveBlockRegistry.register`, `RuntimeManager`,
  `SequentialIdGenerator`, `validate_execution_run_id`,
  `RuntimeEvent/make_event` (strategy_runtime);
* H.2: `BlockRegistry` + `load_catalog_document/load_catalog_into_registry`,
  `DefinitionStore/DefinitionDocument`, `ProfileStore/ParameterProfile`,
  `ActiveSelectionManager`, `validators.canonical.canonical_sha256`;
* H.5: `InstrumentDirectory.bind`, `RuntimeAssembler.assemble`
  (assembler.py:105-385), `RuntimeLifecycleController.activate/reinitialize`
  (lifecycle_controller.py:83), `EventDispatcher`, `SequentialEventLoop`,
  `ExecutionRunRegistry`, `deterministic_stream_merge`;
* H.6: `DecisionEngine(DecisionConfig(output_bindings=…,
  scoring_threshold_param=…), definition, profile, specification_registry)`,
  `DecisionInputAdapter(state=…)`, `DecisionJournal` (чтение
  `all_records()/digest()`);
* H7.0/H7.1: `DecisionStreamReader(bindings={rid: instance})`,
  `ReaderJournal`; `SignalInterpreter()`, `SignalJournal`;
* H7.2.5: `RiskGate()`, `gate.set_profile(rid, RiskProfile)`,
  `ConstraintSpec`, `RiskContext` (PD-16 glue-фабрика), `RiskJournal`;
* H7.3.1: `VirtualPositionManager(policy=…)`, `vp.build_policy`,
  `SlotIdentity`, `PositionJournal`;
* H7.5: `ExecutionConfig(execution_policy_version=…,
  execution_enabled=False)`, `ExecutionEngine(policy, config,
  state_source=VpmPositionStateSource(vpm))`, `engine.journal`,
  `engine.pending_orders()`, `NextBarOpenPriceProvider(source=…)`,
  `ExecutionCompositionRoot.run(batch, mode="interleaved")`;
* H7.4: `RunIdentity` (AL-1, из публичных полей `RunSpec`),
  `AuditOperationPolicy` (публичный конструктор), `AuditJournal`,
  `AuditLedger(run_identity, policy, journal)`, `observe_many`,
  `reconcile`, `recovery_status`, `audit_records`;
* glue: `ExecutionAuditCoordinator(execution_journal=engine.journal,
  ledger=…)` (coordinator.py:171-215), `deliver()` (250-380).

## 4. Последовательность исторического события

1. `VirtualHistoryRunner.run()` → штатный `HistoricalEventDriver`
   строит план событий из HistoricalDataset (порядок
   `(event_time UTC, FIGI)` — HE-2-A) и продвигает `SimulationClock`.
2. Драйвер передаёт КАЖДЫЙ BAR_CLOSED синглтон-батчем в
   `HistoricalExecutionSink`.
3. Sink: `composition.run((event,), mode="interleaved")` → штатная
   цепочка `_walk_event`: H3 `RuntimeInstance.process_event` (ACTIVE) →
   H6 `decide` → H7.5 FILL-фаза окна (пусто — ордеров нет) → H7.0
   reader → H7.1 interpreter → H7.5 advance (PD-20) → Risk-фаза:
   fail-closed чтение Position View → `risk_gate.check` → при allowed
   `engine.process_allowed_decision` → `OrderNotCreatedOutcome
   (EXECUTION_NOT_PERMITTED)` + audit-only `order_not_created`.
4. Sink fail-closed проверяет фактическую обработку:
   `event_id in result.delivered` И отсутствие НОВЫХ записей
   `delivery_failure` в реальном DecisionJournal (H7.5 помечает
   rejected-исходы audit-only и всё равно включает event_id в
   delivered [ФАКТ composition.py:482], поэтому sink обязан проверять
   rejection по журналу — при обнаружении поднимается
   `EventSinkRuntimeRejectionError`, прогон останавливается, повторов
   нет).
5. Доставка аудита: слой-записи DECISION_STREAM/SIGNAL/RISK/POSITION →
   `ledger.observe_many` (идемпотентно, verbatim `all_records()`),
   ExecutionJournal → `coordinator.deliver()`; требование РОВНО
   `RECONCILED` + `state == READY`; только затем возврат
   `ExecutionEngineResult` драйверу. `processing_timestamp` —
   исторический `event_time` события (метка владельца из контекста
   данных; никаких системных часов).
6. После прогона: `finalize_audit()` — `ledger.reconcile` по всем пяти
   слой-журналам, требование РОВНО `RECONCILED` по каждому.

## 5. Семантика execution_enabled=False (ТЗ §7)

`ExecutionConfig.execution_enabled` жёстко False
(virtual_integration.py: сборка `ExecutionConfig(…,
execution_enabled=False)` + монитор `EXECUTION_DISABLED`; в
VirtualRunConfig поля нет). Фактически подтверждено тестами HE3-T06:

* DecisionEngine/Reader/Interpreter/RiskGate продолжают работать:
  16/16 событий обработаны, 14 решений `ENTRY_CANDIDATE` + 2
  `NO_DECISION`, вердикты `PERMITTED` выдаются;
* ExecutionEngine возвращает `OrderNotCreatedOutcome` с причиной
  `EXECUTION_NOT_PERMITTED`; в ExecutionJournal — ровно 14 audit-only
  записей `order_not_created` (по одной на каждый PERMITTED);
* `VirtualOrder` НЕ создан (kind `order_created` отсутствует),
  `VirtualFill` НЕ создан (`pending_orders() == ()`);
* новых переходов позиций нет: в PositionJournal ТОЛЬКО 16
  `advance_confirmation` (PD-20), позиция FLAT для обоих rid;
* `EXECUTION_NOT_PERMITTED` НЕ трактуется как ошибка интеграции —
  это нормальный ожидаемый исход HE-3.

**Явно зафиксировано: HE-3 проверяет работоспособность контура
принятия решений и аудит. HE-3 НЕ открывает виртуальные позиции, НЕ
проверяет исполнение ордеров и НЕ является проверкой прибыльности
стратегии. Production BlockExecutors отсутствуют — контур проверяется
на принятых тестовых исполнителях каталога H.3 (не торговая стратегия).**

## 6. Результаты Audit Ledger

Реальные `RunIdentity` (AL-1 из публичных полей RunSpec) →
`AuditOperationPolicy` РОВНО `ap_v2_execution` + `V2_ENABLED_LAYERS` +
`verify_layer_record_sha256=True` (бит-в-бит `audit_config_sha256`
с референсной политикой, собранной публичным конструктором — тест
HE3-T01) → реальный `AuditJournal` (свежий, тот же identity) →
`AuditLedger` (`recovery_status == "RECOVERED_EMPTY"` на свежем пустом
журнале; при `UNRECOVERED` HE-3 fail-closed останавливается и НЕ
вызывает `recover()` автоматически — действие владельца) →
`ExecutionAuditCoordinator(execution_journal=engine.journal, ledger)`
(состояние READY).

Фактические результаты прогона (16 событий, 2 инструмента):
* 16 порций `deliver()`, каждая — РОВНО `RECONCILED` / `READY`;
  watermark координатора = `len(engine.journal) - 1`;
* повторная безопасная доставка: `delivered_records == 0` — уже
  подтверждённый суффикс НЕ дублируется (HE3-T07);
* слои DECISION_STREAM/SIGNAL/RISK/POSITION/EXECUTION наблюдались
  реальным Ledger'ом (`audit_records()` содержит все слои + LEDGER);
* `finalize_audit()`: reconcile всех пяти слой-журналов — РОВНО
  `RECONCILED` по каждому;
* отказ Ledger (дефектная слой-запись): `AuditEvaluationError`
  распространяется без скрытия, дефектная запись в chain НЕ попадает,
  фиксируется ТОЛЬКО LEDGER-инцидент `ledger_integrity_violation`,
  watermark не двигается, автоматического retry нет (HE3-T09);
  v1-политика отвергается координатором при связке
  (`GlueCompatibilityError`) — подмены журналов не используются.

## 7. Результаты тестов

### 7.1 Окружение (фактическое)

* ОС: Linux 5.10.134-013.15.kangaroo.al8.x86_64 (x86_64).
* Python: **3.12.16** (CPython, uv-дистрибуция).
* Команда из ТЗ §12 `py -3.11 -m pytest …` — Windows-лаунчер; в данной
  среде (Linux) фактическая эквивалентная команда:
  `python3 -m pytest historical_engine/tests -q`. Это известное
  ограничение среды: версия 3.11 недоступна в песочнице, тесты
  выполнены на 3.12.16 (синтаксис проекта совместим).

### 7.2 Новые тесты HE-3 (обязательные, ТЗ §9)

`python3 -m pytest historical_engine/tests/test_he3_virtual_integration.py -q`
→ **13 passed** (тесты ТЗ §9 сопоставлены 1:1; HE-3-A2 — коррекция):

| Тест | Проверка | Результат |
|---|---|---|
| HE3-T01 | сборка через реальные публичные API; политика РОВНО ap_v2_execution (бит-в-бит config_sha256); RECOVERED_EMPTY; READY | passed |
| HE3-T02 | явная активация: независимо собранный экземпляр INITIALIZED до `RuntimeLifecycleController.activate`; после — ACTIVE и принимает BAR_CLOSED (реальный loop, reason_code OK) | passed |
| HE3-T03 | РОВНО два инструмента; обе привязки в DeliveryReport; оба rid реально обработали по 8 решений | passed |
| HE3-T04 | одинаковые timestamps всех баров; порядок обработки РОВНО (event_time, FIGI) по накопительному DecisionJournal | passed |
| HE3-T05 | полный event flow на РЕАЛЬНЫХ компонентах: 16 решений с decision_sha256, записи reader/signal/risk/execution журналов | passed |
| HE3-T06 | execution disabled: PERMITTED есть, 14× order_not_created(EXECUTION_NOT_PERMITTED), order_created отсутствует, pending_orders пуст, в PositionJournal только advance_confirmation, позиции FLAT | passed |
| HE3-T07 | реальный Ledger+Coordinator: 16× RECONCILED/READY; повторная доставка delivered_records==0 (без дублей суффикса); finalize_audit — все слои RECONCILED | passed |
| HE3-T08 | отказ Runtime (реальный dispatcher, NO_INSTANCE_FOR_KEY): EventSinkRuntimeRejectionError с event_id/reason_codes; доставка не подтверждается; watermark не двигается; retry нет | passed |
| HE3-T09 | отказ Ledger: AuditEvaluationError распространяется; дефектная запись не в chain; LEDGER-инцидент ledger_integrity_violation; watermark прежний; v1-политика координатором отвергается | passed |
| HE3-T10 | два независимых прогона: побитово одинаковые digest'ы всех журналов, audit-chain (audit_sha256), отчёты, порядок событий | passed |
| HE3-T11 | AST: нет time/datetime/random/uuid/потоков/subprocess/сети; все event_time в audit-chain — только метки набора | passed |
| HE3-T12 | AST/структура: нет брокерских/сетевых импортов; поля execution_enabled в конфигурации нет; EXECUTION_DISABLED; литерал execution_enabled=True отсутствует; файловых записей нет; только принятые тестовые исполнители; торговой логики в модуле нет | passed |
| HE3-A2 | публичный slot-identity API: AST — ни одного обращения к приватному методу в коде модуля; сборка вызывает РОВНО публичный `register_slot_identity(runtime_instance_id=…, identity=…)` по одному разу на каждый rid (детерминированный порядок); no-op при идентичной identity; `PositionConfigError` при отличающейся | passed |

### 7.3 Регрессия существующих стадий (все фактически запущены)

| Набор | Команда | Результат |
|---|---|---|
| historical_engine (HE-1/HE-2/HE-2-A + HE-3 + HE-3-A2) | `python3 -m pytest historical_engine/tests -q` | **279 passed** |
| H7.5 virtual_execution | `python3 -m pytest virtual_execution/tests -q` | **312 passed** |
| H7.4 audit_ledger | `python3 -m pytest audit_ledger/tests -q` | **144 passed, 1 failed** (см. §10) |
| glue execution_audit_glue | `python3 -m pytest execution_audit_glue/tests -q` | **54 passed** |
| H6 decision_engine | `python3 -m pytest decision_engine/tests -q` | **180 passed** |
| H7.1 signal_interpretation | `python3 -m pytest signal_interpretation/tests -q` | **53 passed** |
| H7.2.5 risk_gate | `python3 -m pytest risk_gate/tests -q` | **93 passed** |
| H7.3.1 virtual_position | `python3 -m pytest virtual_position/tests -q` | **207 passed** |
| H7.0 decision_stream | `python3 -m pytest decision_stream/tests -q` | **62 passed** |
| H.5 runtime_orchestration | `python3 -m pytest runtime_orchestration/tests -q` | **85 passed** |

Итого: **1469 passed, 0 failed в затронутых зависимостях**, кроме
одного ПРЕДСУЩЕСТВУЮЩЕГО отказа на базовой линии (§10). Skipped: 0.
О тестах, которые не запускались, заявлений нет: suites H2/H3/R2–R8 не
входили в команду ТЗ §12 и не запускались (затронутые зависимости
проверены по списку §12).

## 8. Подтверждение детерминизма

* HE3-T10: два независимых прогона одного набора с одинаковой
  конфигурацией → побитово одинаковые: `DeliveryReport.dataset_sha256`,
  delivered_count, порядок событий, digest'ы DecisionJournal и всех
  пяти слой-журналов, audit-chain Ledger (audit_sha256 каждой записи),
  сводка `audit_summary()` (chain count, watermark, счётчики).
* Детерминированные источники: программные генераторы
  (`SequentialIdGenerator`, фиксированный execution_run_id), порядок
  сборки по FIGI, `deterministic_stream_merge` H.5, фиксированные
  fixture-константы, `processing_timestamp` = исторический event_time.
* Запрещённые источники недетерминизма отсутствуют в коде модуля
  (AST-проверки HE3-T11/T12: нет wall-clock/random/потоков/окружения).

## 9. Подтверждение отсутствия изменений защищённых стадий

`git status --porcelain` на базовой линии 659b9a8 содержит ТОЛЬКО новые
файлы HE-3 (untracked):

```
?? historical_engine/tests/test_he3_virtual_integration.py
?? historical_engine/virtual_integration.py
```

(`historical_engine/HE3_IMPLEMENTATION_REPORT.md` добавляется этим
отчётом.) Ни один файл H2–H7.5, R2–R8, HE-1/HE-2/HE-2-A и нормативной
документации не изменён; существующие тесты не изменены; commit/push/
PR/merge не выполнялись.

## 10. Известные ограничения

1. **Production BlockExecutors отсутствуют** (BLOCKER аудита HE-3-A1
   §5): контур собран на принятых тестовых исполнителях каталога H.3
   (`RUNTIME_TEST_EXECUTORS`, fixture-catalog v1). Это проверка
   ПРОВОДКИ контура, не торговой результативности; производственные
   реестры подключаются через параметры конфигурации без изменения
   модуля (отдельная авторизованная стадия).
2. **Предсуществующий отказ на базовой линии, вне scope HE-3**:
   `audit_ledger/tests/test_group_g_boundaries_ast.py::
   test_G6_package_composition` падает и на ЧИСТОЙ базовой линии
   659b9a8 (проверено в отдельном worktree; причина — расхождение
   фиксируемого набора файлов пакета audit_ledger с фактическим).
   Изменять защищённый тест HE-3 не имеет права — зафиксировано
   как есть; на результаты HE-3 не влияет (144 остальных теста H7.4
   проходят, включая group_k_policy_v2).
3. **Версия Python**: ТЗ предписывает `py -3.11` (Windows); в среде
   доступен только CPython 3.12.16 — использован он (см. §7.1).
4. **Sink fail-closed расширение**: H7.5 помечает rejected-исходы
   Runtime audit-only и включает event_id в `delivered`
   (composition.py:482). Чтобы гарантировать «нельзя считать событие
   обработанным, если Runtime отверг» (ТЗ §6.3), sink дополнительно
   проверяет реальные записи `delivery_failure` DecisionJournal и
   поднимает `EventSinkRuntimeRejectionError` (драйвер фиксирует
   STOPPED_DELIVERY_ERROR без ложного DELIVERED). Существующие
   контракты не изменяются; штатные halted-исходы возвращаются
   драйверу как есть (STOPPED_RUNTIME_REJECTION по HE-2-A).
5. **Recovery-режимы вне HE-3**: `durable_persistence`/RecoverySession,
   восстановление после QUARANTINED координатора (новый экземпляр —
   действие владельца), `recover()` при непустом журнале — владельческие
   действия, не автоматизированы (по контракту и ТЗ §6.5).

## 11. Что остаётся для следующих стадий

* Производственные BlockExecutor-реализации (индикаторы/логика
  стратегии) и регистрация против спецификаций H2 — отдельная
  авторизованная стадия; после неё тот же контур HE-3 прогоняет
  реальную стратегию без изменения интеграционного слоя.
* Явное владельческое решение и отдельная авторизация для
  `execution_enabled=True` (U-7) — НЕ входит в HE-3.
* Комиссии/PnL/метрики/TOP10/оптимизация, SL/TP — отдельные стадии.
* Persistence/checkpoints/resume/recovery (`durable_persistence`) —
  вне HE-3.
* Интеграция R2–R8 — вне HE-3.
* Владельческая политика обработки QUARANTINED координатора и
  recover() при реинжекции журналов — по контракту владельца.
