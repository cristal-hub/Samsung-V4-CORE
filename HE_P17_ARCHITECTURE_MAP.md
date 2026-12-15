# HE-P17 — ARCHITECTURE MAP (инвентаризация и архитектурная карта)

**Этап:** HE-P17 — HISTORICAL ENGINE END-TO-END INTEGRATION & DETERMINISM.
**ОБНОВЛЕНО R1 (EVIDENCE CORRECTION):** база поставки в main — `3d8b3e6f0db377e0f0c7a8ab97cf65651eb56c5c` (исходная база этапа: `ea4aff79d3bb746003a3edbf5e75088f488cb196`); тесты S05–S08/S11/S18 усилены (см. HE_P17_R1_TEST_QUALITY_AUDIT.md), границы G01/G02 подтверждены непосредственно по коду (HE_P17_R1_G01_BOUNDARY.md / HE_P17_R1_G02_BOUNDARY.md); утверждения настоящего документа размечены по уровням LEVEL A–D (§ LEVEL-структура в конце).
**Дата:** 2026-12-15. **Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION.
**Верификация базовой точки:** `git rev-parse HEAD` == 3d8b3e6f… == базе задания R1 (включает принятую поставку HE-P17); protected SHA baseline 28/28 OK до изменений; исходная регрессия 23/23 PASS (см. HE_P17_R1_REGRESSION_REPORT.txt).

Статусные метки: VERIFIED (подтверждено исполнением) / CODE-VERIFIED (чтением production-кода) / TEST-VERIFIED (исполненными тестами) / MOCK-ONLY / NOT RUN / NOT PROVEN.

---

## 1. Факты базовой точки

| Факт | Значение | Статус |
|---|---|---|
| Ветка/HEAD | detached @ ea4aff79 (== ожиданию задания) | VERIFIED |
| Protected SHA baseline (28 файлов, манифест R1.2 §2) | 26 OK + 2 F1-owned, 0 mismatch, 0 missing | VERIFIED |
| Исходная регрессия до изменений | 23/23 PASS, exit 0, production passed 3825 | VERIFIED |
| Интерпретатор | 3.12.16 (задание: 3.11; 3.11 недоступен) — NOT RUN для 3.11 | VERIFIED (факт) |
| Состояние рабочего дерева до изменений | чистое (clone без правок tracked) | VERIFIED |

## 2. Архитектурная таблица исторического движка

| Компонент | Ответственность | Вход | Выход | Реально интегрирован | Тесты |
|---|---|---|---|---|---|
| HE-1 HistoricalDataSource (data_source.py) | безопасное чтение/строгая валидация CSV; манифест dataset_sha256; ХРОНОЛОГИЯ СОХРАНЯЕТСЯ, не сортируется; дубликаты/назад/нулевые — fail-closed | specs (figi/ticker/uid/path) | HistoricalDataset + Manifest | ДА (вход HE-2; CODE-VERIFIED event_driver.py:141-144) | 766-набор HE (TEST-VERIFIED) |
| HE-1 SimulationClock (clock.py) | детерминированное время ТОЛЬКО из event_time; назад — отказ | ISO-8601 UTC | current_time | ДА (event_driver.run шаг 1) | TEST-VERIFIED (test_clock, test_safety) |
| HE-2 HistoricalEventDriver (event_driver.py) | транспорт BAR_CLOSED: план (parse_event_time, FIGI); синглтон-батчи; fail-closed статусы | dataset+clock+sink+directory | DeliveryReport/DeliveryRecord | ДА (единственный вход в runtime; CODE-VERIFIED) | TEST-VERIFIED |
| HE-3 VirtualIntegration (virtual_integration.py) | сборка РЕАЛЬНОГО контура H2→H3→H5→H6→H7.0→H7.1→H7.2.5→H7.3.1→H7.5→H7.4; sink fail-closed; EXECUTION_DISABLED=True | VirtualRunConfig | VirtualIntegration/Runner/Sink | ДА (единственная production-сборка composition root) | TEST-VERIFIED (HE3-T01..T12 + HE-P17 S*) |
| H7.5 ExecutionCompositionRoot/Engine | обработка события: H6→reader→interpreter→gate→(orders) ; execution_enabled=False → audit-only (INV-1/ED-18) | RuntimeEvent батчи | ExecutionEngineResult | ДА (вызывается из HE-3 sink) | TEST-VERIFIED (312) |
| H7.4 AuditLedger/Coordinator/journal | chain records, record_sha256-верификация, reconcile, watermark | layer-записи | AuditRecord chain | ДА (observe_many + coordinator.deliver на каждом событии) | TEST-VERIFIED (145) |
| HE-4 Results (results.py) | read-only детерминированный сборщик результата; result_sha256 | публичные источники HE-1/2/3 | HistoricalRunResult | ДА (HistoricalRunSources.from_virtual_integration) | TEST-VERIFIED (test_he4 + HE-P17 D4) |
| Stage F1 carrier contour (carrier_integration.py + event_certification.py) | сертификация принятых BAR_CLOSED + parity-контур носителя | DeliveryReport/sink | certification/parity ленты | НЕТ — тестово-достижим; к composition НЕ подключён (Q-3 owner) | TEST-VERIFIED (F1 suite) |
| TC-2 HistoricalContext (exit_contracts/historical_context.py) | конверт окна закрытых баров; строгое `<`; provenance sha256 | ClosedBarRecords+BoundEvent | HistoricalContext | НЕТ — production-потребитель отсутствует (см. §3; ПОДТВЕРЖДЕНО R1 по коду — G01) | TEST-VERIFIED (exit_contracts 445) |
| Stage D HistoricalContextWiring (exit_glue) | provisioning окна из dataset+DeliveryReport; доказательство подлинности bound event | dataset+report | ProvisioningOutcome | НЕТ — только тесты (см. §3; ПОДТВЕРЖДЕНО R1 — G01) | TEST-VERIFIED (exit_glue 85 + усиленные S05–S08/S11/S18) |
| TC-1/TC-3/TC-4 (position_context/state_document/exit_result) | контракты exit-семейства | — | — | НЕТ — test-only | TEST-VERIFIED |
| H7.6 durable_persistence | снапшоты/восстановление | — | — | исследовательские раунды (verification/h7_6_r2..r8) | TEST-VERIFIED (изолированные) |

## 3. Существующие, но НЕ подключённые компоненты (границы ответственности)

1. **TC-2 HistoricalContext + provider + Stage D wiring** — код complete, AST-firewall, SHA-pinned, 445+85 теста; НО ни один production-модуль не импортирует exit_glue/exit_contracts (проверено grep: 0 hits в virtual_execution/composition.py, historical_engine/virtual_integration.py, runtime_orchestration/*). Точка подключения спроектирована (F2 closure: wiring-параметр в composition.py + сборка в virtual_integration.py) и ОЖИДАЕТ owner-решений (F0-OD-A, OD-RT-1/3, Q-6) — реализация F2 не начата. Классификация: **протяжённая, но НЕ подключённая ветка** (не дефект — задокументированная граница стадии; carrier_integration.py:177-179: «PositionContextWiring НЕ подключается… отложено на F2»).
2. **Virtual execution с fills (order→fill→VPM)** — код полный и многократно доказанный, НО исторический production-вход СТРУКТУРНО зафиксирован на execution_enabled=False (EXECUTION_DISABLED=True, virtual_integration.py:160-163; VirtualRunConfig не содержит поля execution_enabled; тест hep12 доказывает TypeError при попытке). Цепь fills достижима ТОЛЬКО через принятый тестовый стек H75Stack (virtual_execution/tests/stack.py) и потребители (virtual_execution/audit_ledger/glue/h7_6 тесты). Классификация: **сознательная стадийная граница HE-3** (ТЗ §7 HE-3), не дефект.
3. **Stage F1 carrier contour** — связка driver→CertifiedProgressionSink существует, но Q-3 (контур→composition) не решён; в regression — отдельный набор historical_engine, реального runtime-провижининга не делает.
4. **Дублирующие реализации / альтернативные продюсеры событий — НЕ обнаружены**: единственный продюсер BAR_CLOSED в production — InMemoryBarSource (bar_source.py); RuntimeEvent.from_mapping в production вызывается только им; других классов driver/runner/sink вне принятых трёх не существует. Классификация: VERIFIED (grep по production-каталогам).
5. **Циклические зависимости** — не обнаружены; направления импортов строго вниз (AST-тесты границ пакетов: test_import_boundaries в exit_contracts/historical_engine/F1). VERIFIED.
6. **Временные адаптеры**: _risk_context_factory/_build_reactivator/_SequentialRunIds в virtual_integration.py — документированные glue-адаптеры публичных API (PD-16/R-5), не «временные подмены».

## 4. Фактический call graph production-пути

```
HistoricalDataSource.load (CSV -> HistoricalDataset, dataset_sha256)
  └─> VirtualIntegrationBuilder.build(VirtualRunConfig)           [HE-3]
        ├─ H.2: DefinitionDocument/ParameterProfile/Selection
        ├─ H.5: InstrumentDirectory/RuntimeAssembler/Lifecycle.activate
        ├─ H.6/H7.0/H7.1/H7.2.5/H7.3.1/H7.5: реальные экземпляры
        └─ H7.4: AuditLedger(ap_v2_execution) + ExecutionAuditCoordinator
VirtualHistoryRunner.run()                                         [HE-2]
  └─> HistoricalEventDriver.run(): план (parse_event_time, FIGI),
        clock.advance_to(event_time), sink((event,)) по одному
          └─ HistoricalExecutionSink.__call__                      [HE-3]
                ├─ ExecutionCompositionRoot.run(events, interleaved)
                │    ├─ dispatcher → RuntimeInstance.process_event
                │    ├─ DecisionEngine.decide (H6)
                │    ├─ DecisionStreamReader/Interpreter/RiskGate
                │    ├─ engine.process_allowed_decision
                │    │    └─ execution_enabled=False →
                │    │         OrderNotCreatedOutcome(EXECUTION_NOT_PERMITTED)
                │    └─ vpm.advance (PD-20 watermark)
                ├─ observe_layer_records → ledger.observe_many (4 слоя)
                └─ coordinator.deliver() → reconcile → watermark
  └─> finalize_audit() → ledger.reconcile(каждый слой) == RECONCILED
  └─> HistoricalRunResultsCollector.collect() → result_sha256      [HE-4]
```

## 5. Публичные контракты, передаваемые между компонентами

| Граница | Контракт | Доказательство идентичности |
|---|---|---|
| HE-1 → HE-2 | HistoricalDataset (frozen bars, manifest.dataset_sha256) | dataset_sha256 в DeliveryReport; manifest в HE-4 result |
| HE-2 → runtime | RuntimeEvent (frozen, deep-frozen payload; H.3) | event_id = `<type>-<seq:06d>-<hash16(stream identity)>` |
| runtime → sink | ExecutionEngineResult (delivered/halted/…) | event_id ∈ delivered проверяется sink'ом |
| H6/H7 журналы → H7.4 | layer-записи (record_sha256) | пересчёт sha256 при observe (fail-closed LEDGER-инцидент при подмене) |
| H7.5 → H7.4 | ExecutionJournal verbatim suffix | coordinator: структурная проверка + reconcile после каждой порции |
| всё → HE-4 | публичные снапшоты/отчёты | result_sha256 = canonical_sha256(payload без хеша) |

## 6. Скрытые обходные пути — результат проверки

- Альтернативных продюсеров RuntimeEvent BAR_CLOSED вне InMemoryBarSource: **0** (grep production-каталогов).
- Копий runtime/драйвера/альтернативных движков: **0**.
- Обходов fail-closed (присвоение статусов без подтверждения): **0** найдено; все статусы DeliveryReport задаются только в run() после/при факте отказа.
- Фиктивных интеграционных тестов: HE3/HE4/HE-P17 тесты используют реальные компоненты; mock-допустим только у изолирования внешних отказов (документировано в докстрингах S12/S17).

## 7. LEVEL-структура доказательств (добавлено R1, §12 задания)

| Уровень | Что доказано | Статус | Тесты |
|---|---|---|---|
| LEVEL A — Historical Data & Event Delivery | загрузка/события/identity/ordering живого контура | TEST-VERIFIED (REAL_INTEGRATION) | S01–S03, S09, S12, S19, S20; D1–D5 |
| LEVEL B — Historical Context | TC-2 + Stage D wiring контрактно полны и корректны на реальных dataset+DeliveryReport; **в production pipeline НЕ подключены (G01)** | TEST-VERIFIED на принятом provisioning-механизме; production-интеграция — NOT PROVEN | S04–S08, S10, S11, S18 |
| LEVEL C — Virtual Execution | H7.5 контракты/fills — реальный стек, ОТДЕЛЬНЫЙ контур (G02); историческое исполнение — audit-only | TEST-VERIFIED (контур H7.5) + TEST-VERIFIED (audit-only); соединение — NOT PROVEN | S13–S15; S01/S16 |
| LEVEL D — Audit & Determinism | воспроизводимость и Audit Ledger | TEST-VERIFIED | S16, S17, S09, D1–D5 |

Запрещено объединять уровни в одно утверждение о «полном сквозном production execution» — реальной интеграции LEVEL B/C в живой pipeline нет (G01/G02).
