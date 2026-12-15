# HE-P17 R1 — G01: HISTORICAL CONTEXT INTEGRATION BOUNDARY (TC-2 / Stage D ↔ production pipeline)

**Задание:** HE-P17 R1 (§10). **База:** `3d8b3e6f0db377e0f0c7a8ab97cf65651eb56c5c` (origin/main).
**Предыдущее заключение (отчёт HE-P17):** «Historical Context / TC-2 и Stage D wiring существуют, но не подключены к production pipeline».
**Метод:** непосредственная проверка ПО КОДУ — полнотекстовый поиск импортов/вызовов, разбор production call graph, проверка альтернативных путей, feature flags и адаптеров. Тестовые файлы рассматривались отдельно от production-кода. Ничего не подключалось (запрещено §10 R1).

---

## 1. Кто фактически импортирует TC-2 / Stage D (полный список по коду)

`HistoricalContextWiring` / `historical_context_wiring` — все места упоминания в *.py:

| Файл | Роль | Production? |
|---|---|---|
| exit_glue/historical_context_wiring.py | сам модуль Stage D | (определение) |
| exit_glue/tests/test_historical_context_wiring.py | unit-тесты Stage D | НЕТ (тест) |
| exit_contracts/tests/test_historical_context_provider.py | unit-тесты провайдера (используют duck-typed источник) | НЕТ (тест) |
| historical_engine/tests/test_hep17_end_to_end_integration.py | интеграционные тесты HE-P17 (S04–S08, S11, S18) | НЕТ (тест) |
| scripts/run_regression.py | реестр наборов регрессии (строки-имена) | НЕТ (инфраструктура запусков) |
| r1_2_protected_audit.py | манифест protected-SHA аудита | НЕТ (инфраструктура аудита) |

`HistoricalContextFactory` / `HistoricalContext` / provider — все места: exit_contracts (контракт+провайдер), exit_glue (wiring), их тесты, тесты HE-P17. **Ни один production-модуль исторического контура их не импортирует**: в `historical_engine/virtual_integration.py`, `historical_engine/event_driver.py`, `historical_engine/results.py`, `virtual_execution/composition.py`, `runtime_orchestration/*`, `decision_engine/*`, `decision_stream/*`, `signal_interpretation/*`, `risk_gate/*` упоминаний HistoricalContext/Wiring/Provider нет (полотекстовый поиск по production-каталогам: 0 hits).

## 2. Где заканчивается фактический исторический production flow

```
HistoricalDataSource.load (HE-1) → HistoricalDataset
VirtualIntegrationBuilder.build(VirtualRunConfig)        [HE-3]
VirtualHistoryRunner.run()
  └─ HistoricalEventDriver.run()                          [HE-2]
       └─ HistoricalExecutionSink.__call__ (на каждое событие)
            ├─ ExecutionCompositionRoot.run(interleaved)   [H5/H6/H7.0-7.2.5]
            ├─ engine.process_allowed_decision:
            │    execution_enabled=False → OrderNotCreatedOutcome
            │      (EXECUTION_NOT_PERMITTED) + order_not_created запись
            ├─ observe_layer_records → AuditLedger.observe_many (4 слоя)
            └─ coordinator.deliver() → reconcile (H7.4)
  └─ finalize_audit() → reconcile всех 5 слоёв == RECONCILED
  └─ HistoricalRunResultsCollector.collect() → result_sha256  [HE-4]
```

Точки передачи событий → HistoricalContext НЕ существует: ни `sink`, ни `composition`, ни движок не вызывают `wiring.provision(...)`/`HistoricalContextProvider.build_for_event()`/`HistoricalContextFactory.build(...)`. BlockExecutionContext v1 не расширялся каналом HistoricalContext (контракт не изменялся). Финальная ступень живого контура — HE-4 result + Audit Ledger.

## 3. Ответы на обязательные вопросы §10

**1) Действительно ли TC-2 не подключён к production pipeline?**
ДА, подтверждено по коду: 0 импортов/вызовов TC-2/Stage D из любого production-модуля; тесты HE-P17 вызывают wiring как ОТДЕЛЬНЫЙ механизм поверх завершённого прогона (dataset + DeliveryReport → provisioning), что не является частью живого pipeline.

**2) Где заканчивается фактический исторический production flow?**
На `finalize_audit()` (reconcile всех слоёв) и `HistoricalRunResultsCollector.collect()` (HE-4). Доставка событий в runtime-слои и аудиту — полная; окно HistoricalContext в живом пути не формируется и никому не передаётся.

**3) Какие компоненты используются в реальном запуске?**
HE-1 (DataSource/Clock), HE-2 (Driver/DeliveryReport), HE-3 (VirtualIntegrationBuilder/Runner/HistoricalExecutionSink), H5/H6/H7.0/H7.1/H7.2.5/H7.3.1 (reader/interpreter/gate/VPM), H7.5 ExecutionCompositionRoot+ExecutionEngine в режиме audit-only (execution_enabled=False), H7.4 AuditLedger+ExecutionAuditCoordinator, HE-4 Results.

**4) Какие компоненты тестируются отдельно?**
TC-2 HistoricalContext (exit_contracts, 445 тестов suite'а), провайдер окна и Stage D wiring (exit_contracts/exit_glue suites), а также поверх — тесты HE-P17 (S04–S08/S11/S18) на РЕАЛЬНОМ dataset+DeliveryReport, собранных полным production-pipeline. Отдельно (не в живом контуре) также H7.5 fills-стек (см. G02) и Stage F1 carrier-контур.

**5) Является ли разделение сознательной архитектурной границей?**
ДА. Признаки: (а) Stage D спроектирован как provisioning-glue ВНЕ защищённых пакетов (спецификация HE-P16 §15.2 row D: exit_glue вне защищённых файлов; направление зависимостей §15.3 — провайдер не импортирует historical_engine); (b) wiring требует ЯВНОГО вызова provision() с identity вызова — точки вызова в живом контуре не предусмотрены текущими контрактами (BlockExecutionContext v1 без HistoricalContext-канала); (c) в коде есть явные пометки об отложенном подключении (carrier_integration.py:177-179: «PositionContextWiring НЕ подключается… отложено на F2»; ARCHITECTURE_MAP предыдущей поставки: «реализация F2 не начата»); (d) ни одного частичного/скрытого подключения не найдено. Подключение TC-2 к живому pipeline — вопрос будущего этапа (F2-реализация) и владельческих решений (F0-OD-A); НЕ выполнялось в R1.

## 4. Альтернативные пути / feature flags / скрытые адаптеры — проверка

- Feature flags: отсутствуют (grep по production: нет flag-констант, управляющих HistoricalContext).
- Скрытый адаптер: нет классов-обёрток, проксирующих wiring в исторический путь (единственные вызовы provision — тестовые).
- Дублирующие реализации окна: нет; единственный путь построения HistoricalContext — фабрика TC-2 (создание конверта извне фабрики запрещено _creation_token, historical_context.py:279-283).
- Монkey-patch'ей production в production-коде нет; патч в тестах (счётчик провайдера) — тестовая инструментальная надстройка, удаляется pytest'ом.

## 5. Статус доказательства

| Утверждение | Статус |
|---|---|
| TC-2/Stage D существуют и контрактно полны | CODE-VERIFIED (+ собственные suite'ы TEST-VERIFIED) |
| TC-2/Stage D НЕ вызываются из production pipeline | CODE-VERIFIED (полнотекстовый поиск импортов/вызовов: 0) |
| Пара «production-pipeline → wiring → HistoricalContext» проверяется тестами HE-P17 как целое | TEST-VERIFIED (S05–S08/S11/S18 на реальных dataset+report) — НО это проверка ПАРЫ, а не живой интеграции |
| Подключение TC-2 к живому pipeline | **NOT PROVEN** (не существует; осознанная граница; подключение — отдельный этап/владелец) |

## 6. Разметка тестов HE-P17 по уровням (для §12 задания)

- LEVEL A — S01–S03, S09, S12, S19, S20 (Data/Delivery/identity/ordering) + D1–D5 (детерминизм) — REAL_INTEGRATION живого контура;
- LEVEL B — S04–S08, S10, S11, S18: TC-2/Stage D проверены как принятые контракты и как ПАРА с живым pipeline (реальные dataset/DeliveryReport), но производство-подключения нет — все LEVEL B-утверждения сформулированы как «на принятом provisioning-механизме», не как «в production run».
