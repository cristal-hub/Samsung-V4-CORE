# HE-P18 F2 — ARCHITECTURE AUDIT (PHASE A)

**Задание:** HE-P18 / F2 — HISTORICAL CONTEXT PRODUCTION INTEGRATION.
**Базовая reconstruction:** рабочее дерево побитово соответствует поставке HE-P17 R1 (ZIP `HE_P17_R1_EVIDENCE_CORRECTION.zip` == worktree, проверено diff по всем 16 файлам), загруженной владельцем в main как `d466c88b7cc63012d99c71b1f50e4541414f1eda`. Локальный git HEAD копии F2: `3d8b3e6f0db377e0f0c7a8ab97cf65651eb56c5c` + uncommitted R1-изменения (точная копия загруженного содержимого). Факт зафиксирован в `HE_P18_F2_PROTECTED_SHA_REPORT.txt` §0.
**Статус Phase A:** ЗАВЕРШЕНА. Безопасная точка интеграции НАЙДЕНА (§5). Реализация разрешена.

---

## 1. Фактическая текущая схема (production call graph, подтверждено по коду)

```
HistoricalDataSource.load (HE-1) → HistoricalDataset (manifest.dataset_sha256)
        │
VirtualRunConfig → VirtualIntegrationBuilder.build()            [HE-3, protected]
        │   RuntimeAssembler → RuntimeInstance (по одному на инструмент,
        │   ключ (instrument_id, execution_run_id); InstrumentDirectory H.5;
        │   EventDispatcher + SequentialEventLoop; H6 DecisionEngine;
        │   H7.0 DecisionStreamReader; H7.1 SignalInterpreter; H7.2.5 RiskGate;
        │   H7.3.1 VirtualPositionManager; H7.5 ExecutionEngine
        │   (ExecutionConfig.execution_enabled=False ЖЁСТКО);
        │   H7.4 AuditLedger + ExecutionAuditCoordinator)
        │
VirtualHistoryRunner.run()                                      [HE-3, protected]
        └─ HistoricalEventDriver.run()                          [HE-2, protected]
             ├─ план: по каждому figi потока штатный InMemoryBarSource
             │   (open_session=False) → RuntimeEvent BAR_CLOSED;
             │   глобальный порядок (parse_event_time, FIGI); HE-2 не менялся
             ├─ на каждое событие (синглтон-батч):
             │   clock.advance_to(event_time) → runtime_sink((event,))
             │       └─ HistoricalExecutionSink.__call__               [protected]
             │            ├─ composition.run([event], mode="interleaved")
             │            │    └─ SequentialEventLoop → EventDispatcher
             │            │       (адресат РОВНО один: instrument_id +
             │            │        execution_run_id, гейт ACTIVE)
             │            │       → RuntimeInstance.process_event
             │            │       → decision_stream → signal → risk → position
             │            │       (audit-only: execution_enabled=False →
             │            │        OrderNotCreatedOutcome EXECUTION_NOT_PERMITTED)
             │            ├─ observe_layer_records → AuditLedger.observe_many
             │            └─ coordinator.deliver() → RECONCILED + STATE_READY
             │   → DispatchOutcome привязан к событию; DeliveryRecord
             │     appended ТОЛЬКО после подтверждённой обработки (шаг 4 run())
             └─ DeliveryReport (status="DELIVERED", events=Tuple[DeliveryRecord])
        │
finalize_audit() → reconcile_layers() == RECONCILED по всем 5 слоям     [protected]
        │
HistoricalRunSources.from_virtual_integration()
HistoricalRunResultsCollector.collect() → HistoricalRunResult           [HE-4]
```

**Identity принятого события.** Авторитетный журнал принятых событий — `DeliveryReport.events` (`DeliveryRecord`: event_id, event_type, figi, ticker, instrument_id, event_time, sequence_number, stream_epoch + OHLCV). Связь события с runtime-экземпляром фиксируется production-аудитом: слой DECISION_STREAM (`ReaderJournal`, kind="decision") несёт payload DC-1 `DecisionEvent` (decision_sha256, runtime_instance_id, execution_run_id, instrument_id, event_id, event_type, sequence_number, stream_epoch, state_version_after, decision, result, decision_config_sha256) — конверт перекрёстно сверяется Reader'ом с result на сборке (fail-closed). Диспетчер гарантирует РОВНО один экземпляр на ключ (instrument_id, execution_run_id) — иначе AMBIGUOUS_TARGET.

**EXECUTION_DISABLED (G02, НЕ затрагивается F2):** `historical_engine/virtual_integration.py:160 EXECUTION_DISABLED = True` (модульная константа); `VirtualRunConfig` физически не содержит поля execution_enabled; `ExecutionConfig(execution_enabled=False)`; `HistoricalExecutionSink` отказывает при `execution_enabled is not False`.

## 2. TC-2 / Stage D — фактические контракты (существующие, защищённые/неизменяемые для F2)

| Компонент | Файл | Роль | Статус для F2 |
|---|---|---|---|
| TC-2 `HistoricalContext`, `ClosedBarRecord`, `BoundEvent`, `HistoricalContextFactory` | exit_contracts/historical_context.py | Конверт окна; создание ТОЛЬКО фабрикой (`_FACTORY_TOKEN`); no-lookahead СТРОГОЕ `<` (§6.2.2(3)); порядок строго возрастающий, дубликаты/нарушение — typed refusal; `min_bars_required=None` = порог не заявлен (OD-4 — owner), статус COMPLETE при любой длине; INSUFFICIENT_HISTORY — typed статус; пустое окно легитимно (oldest/newest = None); `historical_context_sha256` (ATD-9, canonical payload без hash-поля) | PROTECTED — не изменяется |
| Stage D provider `HistoricalContextProvider`, `BarWindowSource`, `HistoricalWindowRequest`, `HistoricalContextResult` | exit_contracts/providers/historical_context_provider.py | Одно чтение источника → правила окна §7 → сборка ТОЛЬКО фабрикой TC-2; статусы PROVISIONED/MISSING/INVALID + закрытый словарь REASON_*; SourceReadError(SOURCE_UNAVAILABLE/SOURCE_PROVENANCE_INVALID/SOURCE_RECORDS_INVALID) | PROTECTED — не изменяется |
| Stage D wiring `HistoricalContextWiring`, `HistoricalDatasetDeliveryWindowSource`, `HistoricalProvisioningOutcome`, `HistoricalProvisioningProvenance` | exit_glue/historical_context_wiring.py | Конкретный источник поверх (dataset, DeliveryReport); полный acceptance-provenance конвейер на КАЖДОЕ чтение: report.status=="DELIVERED", dataset_sha256 отчёта == manifest, prepared==delivered==len(events), отсутствие stop-артефактов, построчная identity/BAR_CLOSED/epoch/binding-сверка, сверка каждой записи с HistoricalBar набора (OHLCV+event_time), per-instrument полнота (records == manifest.bar_count); CORRECTION-01 — доказательство подлинности bound event (event_id, sequence) ДО провайдера; приёмка результата (identity + пересчёт self-hash); детерминированный provenance | PROTECTED — не изменяется |

**Критическое свойство Stage D:** provisioning ТРЕБУЕТ успешно завершённый полный DeliveryReport (status DELIVERED, все счётчики согласованы, полная доставка per-instrument == manifest.bar_count). Следствие: in-run provisioning (после каждого события ДО завершения прогона) НЕВОЗМОЖЕН без ослабления fail-closed проверок Stage D (§2.1.9 запрещено) или без подмены отчёта инкрементальным адаптером (§2.1.11 запрещено). Это НЕ предположение, а факт кода: `HistoricalDatasetDeliveryWindowSource._verify_acceptance_provenance` (строки 311-347) и `_verify_records_against_dataset` (строки 518-524).

## 3. Потребители HistoricalContext — исследование (§4.4 задания)

Полный поиск по production-код (`historical_engine/`, `virtual_execution/`, `runtime_orchestration/`, `decision_engine/`, `decision_stream/`, `signal_interpretation/`, `risk_gate/`, `Samsung_V4_STAGE_H3/**/strategy_runtime/`):

* `BlockExecutionContext v1` (H.3 strategy_runtime/blocks.py:62) — поля {block_instance, role, params, event, state}; HistoricalContext-канала НЕТ. Файл входит в 28-эталон protected — расширение запрещено.
* `ExecutionCompositionRoot` (virtual_execution/composition.py) — 0 упоминаний HistoricalContext/PositionContext.
* `PositionContextWiring` (Stage C) — тоже НЕ подключён к production (carrier_integration.py:177-179: «PositionContextWiring НЕ подключается, composition root НЕ изменяется (F0-OD-A — отложено на F2)»); F2 не меняет это (задание F2 — только G01 Historical Context, позиционный контекст не входит).
* Слои H6/H7.0/H7.1/H7.2.5/H7.3.1 — 0 импортов TC-2.

**Вывод:** безопасного downstream trading-потребителя HistoricalContext в текущей архитектуре НЕТ. По §4.4 задания реализуется provisioning integration + typed handoff; дальнейшее использование контекста (exit-блоки, оркестрация) — ОТДЕЛЬНЫЙ этап и владельческие решения. Фиктивный consumer не создаётся; typed handoff выполняет реальную работу (валидация identity/целостности/дедупликация/детерминированное свидетельство) и не притворяется торговой логикой.

## 4. Точка интеграции и обоснование

**Точка: ПОСЛЕДОВАТЕЛЬНАЯ production-стадия сразу после завершения успешного исторического прогона и его штатного финала (finalize_audit → results collect), внутри нового F2-интеграционного компонента, который КОМПОЗИРУЕТ существующий production путь как есть.**

Обоснование:
1. Stage D контракт требует завершённый DELIVERED-отчёт (§2) — единственная точка, не требующая ни ослабления fail-closed, ни подмены объектов. In-run вариант отвергнут документально (не «не подумали», а доказанная невозможность в текущих контрактах).
2. Окончательная identity принятого события формируется в `DeliveryReport.events` (шаг 4 `run()`, protected HE-2) — provisioning привязывается ИМЕННО к ней (CORRECTION-01 сканирует report.events).
3. Содержимое окна для события N детерминировано принятой историей: фильтр Stage D строго `< bound_event.sequence_number` по принятому потоку. Принятый поток в любой момент прогона — префикс финального report.events (append-only, шаг 4). Следовательно post-run provisioning для N даёт БИТ-В-БИТ то же окно, что гипотетический in-run provisioning в момент принятия N (одно чтение того же замороженного источника, тот же фильтр, та же фабрика). Доказывается тестом F2-S-DET-01/02 (пересборка + hash-равенство) и временной матрицей.
4. Цепочка §1 задания соблюдается буквально: HistoricalDataset → HistoricalEventDriver → HistoricalExecutionSink → HistoricalContextWiring → HistoricalContextProvider → HistoricalContext → downstream consumer (typed handoff).
5. Компонент размещается в историческом production-слое `historical_engine/` (прецедент направления зависимостей: carrier_integration.py импортирует exit_contracts.*; F2-модуль импортирует exit_glue.historical_context_wiring — то же направление, ациклично; проверка §6).

## 5. Целевая схема

```
HistoricalContextProductionPipeline (НОВЫЙ F2-компонент, historical_engine/context_integration.py)
  1. VirtualIntegrationBuilder.build(config)                    — существующий production вход [protected]
  2. VirtualHistoryRunner.run()                                 — существующий production прогон [protected]
  3. runner.finalize_audit()                                    — существующий production финал [protected]
  4. HistoricalRunResultsCollector.collect(...)                 — существующий production сбор результатов [protected]
  5. HistoricalContextProductionIntegrator.provision_all():     — НОВАЯ стадия F2
       для каждого DeliveryRecord отчёта (порядок доставки):
         a. резолв runtime_instance_id: РОВНО один экземпляр
            integration.instances с instrument_id == record.instrument_id
            и execution_run_id == report.execution_run_id (typed refusal при 0/>1)
         b. RUNTIME WITNESS: в слое DECISION_STREAM (reader.journal) РОВНО одна
            kind="decision" запись с payload.event_id == record.event_id; сверка
            runtime_instance_id/execution_run_id/instrument_id/sequence_number/
            stream_epoch с (a) и DeliveryRecord (fail-closed RUNTIME_WITNESS_MISMATCH)
         c. дедупликация provisioning: (instrument_id, event_id, sequence)
            уже provisioned → typed refusal PROVISIONING_DUPLICATE
         d. HistoricalContextWiring(dataset, report).provision(...)   — СУЩЕСТВУЮЩИЙ Stage D [protected]
            (провайдер на каждый вызов; min_bars_required=None передаётся БЕЗ изменений)
         e. identity validation результата (§5.1 задания: 8 полей + статус
            провайдера + статус контекста + пересчёт self-hash + per-bar
            provenance: каждый бар окна == принятый DeliveryRecord того же
            инструмента/эпохи с той же sequence/event_time/OHLCV)
         f. typed handoff → HistoricalContextDeliveryLedger (F2 consumer-канал:
            валидация конверта, отказ дубликату, отказ устаревшему/чужому контексту,
            детерминированное свидетельство доставки)
         g. детерминированное evidence-row provisioning
  6. HistoricalContextIntegrationReport (детерминированный, canonical_sha256)
```

## 6. Циклические зависимости — проверка

Направление импортов нового модуля: `historical_engine.context_integration` → {stdlib, historical_engine (virtual_integration, event_driver, results), exit_contracts.* (historical_context, provider), exit_glue.historical_context_wiring (прямой подмодуль; пакетный __init__ ленивый, PEP 562, импорт-сайд-эффектов нет)}.

* exit_glue НЕ импортирует historical_engine (duck-typed; AST+runtime-пруф test_historical_context_wiring.py) — цикла нет.
* exit_contracts НЕ импортирует historical_engine/exit_glue — цикла нет.
* AST-скан пакетов (test_hep15_contract_architecture.py: `AST_SCAN_PACKAGES` включает historical_engine) запрещает сетевые/брокерские top-модули (socket/ssl/http/urllib/tinkoff/grpc/...) — новый модуль их не импортирует.
* Прямое ограничение carrier_integration.py («ЗАПРЕЩЕНЫ: … exit_glue») — граница ЭТОГО защищённого модуля; F2-модуль — отдельный новый файл, его граница задаётся его собственной документацией и тестами; protected файлы не изменяются.

Циклов не обнаружено.

## 7. Потенциальные нарушения временного порядка — риски и закрытие

| # | Риск | Закрытие |
|---|---|---|
| R1 | Lookahead: попадание бара текущего/будущего события в окно | Фабрика TC-2: СТРОГОЕ `<` + повторная реконструкция ClosedBarRecord; wiring: фильтр `<` + валидация порядка; F2: per-bar сверка окна с report.events (каждый бар — принятая запись с sequence < bound) |
| R2 | Перенос контекста предыдущего события на следующее | Провайдер без кэша (новый на каждый provisioning); ledger отказывает дубликату (event_id, sequence); frozen конверты |
| R3 | Перенос контекста между инструментами | Фильтр wiring по instrument_id+stream_epoch; per-bar сверка инструмента; identity-приёмка |
| R4 | Перенос между execution_run_id / runtime_instance_id | wiring: report.execution_run_id == request; F2: witness сверка rid; identity-приёмка 8 полей |
| R5 | Смешение sequence разных инструментов | Accepted-поток per-instrument; сверка per-bar с записями СВОЕГО instrument_id |
| R6 | INSUFFICIENT_HISTORY подменён COMPLETE | min_bars_required=None передаётся БЕЗ изменений (порог не заявлен — OD-4 owner); статус контекста фиксируется в evidence как есть; тест на оба статуса через механизм фабрики (значение порога в тестах — тестовая identity владельческого вызова, НЕ новый production порог) |
| R7 | In-run/in-post расхождение окон | Один источник, один фильтр, одна фабрика; тесты bit-identical replay (§Phase F) |

## 8. Файлы, которые потребуется изменить/создать

**Создаются (F2-owned):**
1. `historical_engine/context_integration.py` — production-интеграционный компонент (pipeline, integrator, handoff ledger, typed errors, evidence).
2. `historical_engine/tests/test_hep18_f2_context_integration.py` — тестовый набор F2 (LEVEL A-E, F2-S01…).
3. Документы HE_P18_F2_* (13 шт., перечень Phase K) — корень репозитория.

**Изменяются:** НИКАКИЕ существующие production-файлы. `historical_engine/__init__.py` НЕ изменяется (экспортная поверхность HE-1 не расширяется; импорт нового модуля — прямой `from historical_engine.context_integration import ...`, прецедент virtual_integration.py, который в __init__ тоже не экспортирован).

**Protected (28-эталон + контракты, запрещено §2.1.6/2.1.7/2.1.13):** exit_contracts/historical_context.py, exit_contracts/providers/historical_context_provider.py, exit_glue/historical_context_wiring.py, exit_glue/position_context_wiring.py, exit_contracts/position_context.py, historical_engine/{virtual_integration,event_driver,carrier_integration,event_certification}.py, virtual_execution/composition.py, strategy_runtime (H.3), DC-8/DC-9, H7.3/H7.4/H7.5. Полный манифест и SHA — в HE_P18_F2_PROTECTED_SHA_REPORT.txt.

## 9. Вопросы, требующие отдельного владельческого решения (вне F2)

1. **FIGI в TC-2** — HistoricalContext не несёт FIGI (инструментальная принадлежность доказывается instrument_id + привязкой report.bindings/manifest на уровне provisioning evidence). Добавление FIGI в immutable контракт — §2.1.8, только отдельное владельческое решение.
2. **OD-4: значение min_bars_required** — F2 передаёт None (порог не заявлен). Выбор торгового порога — owner decision, не задаётся в F2.
3. **Реальный downstream trading-потребитель** — потребует расширения orchestration-модели (BlockExecutionContext v1 — protected H.3) или отдельного канала в composition root (virtual_execution — protected). Отдельный этап после F2.
4. **PositionContextWiring в живой контур** — F0-OD-A, вне скоупа F2.
5. **Windows acceptance HE-P16** — остаётся NOT RUN до реальной проверки на целевой Windows-среде.

## 10. Вывод Phase A

Безопасная точка интеграции существует: post-delivery provisioning-стадия, композирующая существующий production путь без изменения какого-либо существующего файла. In-run интеграция невозможна в текущих защищённых контрактах (доказано §2) и не выполняется. Реализация продолжается в границах §2.2 задания.
