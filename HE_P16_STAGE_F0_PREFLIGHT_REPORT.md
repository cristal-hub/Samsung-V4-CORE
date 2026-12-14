# HE-P16 — STAGE F0 PREFLIGHT REPORT
# Historical Engine Integration & Parity Validation — независимый аудит готовности

**Задача:** HE-P16-STAGE-F0-PREFLIGHT (аудит, архитектурная разведка и спецификация; реализация Stage F этим заданием НЕ выполнялась)
**Репозиторий:** `cristal-hub/Samsung-V4-CORE`, ветка `main`
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO BROKER EXECUTION. Ни один production-файл не изменён; ни один защищённый контракт не изменён; коммитов/push/PR не выполнялось.
**Дата аудита:** 2026-12-14
**Аудитор:** независимый GLM-агент (F0), не владелец проекта.

---

## 1. Executive Summary

**Главный ответ: Samsung-V4-CORE ГОТОВ к началу реализации Stage F — но только в форме поэтапной интеграции (F1→F2→F3) и при условии двух owner decisions ДО старта F2.** Блокеров, делающих Stage F невозможным, нет; начинать его «как есть», без решений владельца о точке композиции, нельзя.

Ключевые факты (каждый — с доказательством в соответствующем разделе):

1. **HEAD не изменился** с момента передачи задания: `0c838fdea5b931438c37a8ce10ba681a8a1d13f2` (main, чистое рабочее дерево, `main == origin/main`). [Раздел 2]
2. **Stage B–E целы бит-в-бит.** Все проверенные blob SHA и SHA-256 защищённых файлов совпали с принятыми отчётами Stage D Correction 01 и Stage E Correction 01. Единственные отличия от ранних принятых коммитов — санкционированные: `test_import_boundaries.py` (Stage C Correction 01), `state_document.py` + `test_state_document.py` (добавление `persist()`/`load()`, Stage E Task E01 на recovery-базовой точке `523d999`), три файла Stage E Correction 01. Вне allowlist с `523d999` не изменился ни один production-файл. [Раздел 4]
3. **Regression воспроизведён лично, полностью**: 22 набора, **3612 passed + 36 skipped + 0 failed** — ровно цифры отчёта Stage E Correction 01, теперь независимо подтверждённые на этом HEAD. Pre-existing collection error `candidate/tests` из корня воспроизведён дословно (`ModuleNotFoundError: No module named 'main'`); документированный обход (`cd candidate && python -m pytest tests`) даёт 549 passed / 35 skipped / **9 failed** (окружение: заглушка `pandas_ta_classic` не содержит реального API) — это НЕ зелёный набор и НЕ производственный дефект ядра. [Раздел 4.6, Раздел 18]
4. **Единственный полный composition root — `VirtualIntegrationBuilder.build`** (`historical_engine/virtual_integration.py:496`), и ВСЕ его call sites — тесты. Runnable entry point (main/CLI), соединяющий исторический контур с runtime, отсутствует; `candidate/main.py` — легаси-стек с нулём импортов движка. [Раздел 5]
5. **HE-P16 компоненты (exit_contracts, exit_glue) не подключены ни к чему, кроме собственных тестов** — что соответствует документированному статусу Stage C («инфраструктура, production call site не интегрирован») и Stage D/E. Grep-проверка: ноль импортов `exit_contracts`/`exit_glue` вне их собственных пакетов и тестов. [Раздел 5.3, 7]
6. **Обнаружен архитектурный факт, обязательный для Stage F**: принятый Stage D `HistoricalContextWiring` привязан к **завершённому** `DeliveryReport` (`status == "DELIVERED"`, `prepared == delivered == len(events)`) — то есть работает строго **пост-фактум**. Инлайн-провижининг исторического окна «на событии N» из этого контракта невозможен без нового оконного источника над потоком принятых событий in-flight прогона. Stage F должен либо (a) строить parity-проверки пост-фактум на завершённом отчёте (безопасно, в рамках принятых контрактов), либо (b) запрашивать владельца новый оконный источник (новая инфраструктура). Рекомендация — (a) для F1–F3, (b) — отдельным решением. [Разделы 7, 9, 12]
7. **Переход `RuntimeEvent → CertifiedAcceptedEvent` не существует нигде в коде.** Stage E объявил границу доверия (caller certification), но доверенный производитель не реализован: `BarProgressionCodec.advance` вызывается только собственными тестами носителя и contract-симуляцией. [Разделы 7, 10]
8. **Production Exit Block Executor'ов не существует**: builder использует fixture-каталог H.3 + `RUNTIME_TEST_EXECUTORS` (`virtual_integration.py:501-512`). Реальный exit-путь в runtime — `ExitLogicEvaluator` внутри Decision Engine (`decision_engine/decision_engine.py:520-524`) — часть защищённой стратегии H.6, к HE-P16 Exit Family не относится и Stage F не модифицируется. [Разделы 5.4, 10]
9. **Lookahead-механики полны на каждом существующем слое** (clock, driver, merge, H.3, provider, TC-2, execution window, pricing) — перечислены с точными строками. Новых рисков no-lookahead в принятых HE-P16 контрактах не найдено; риски сосредоточены в будущей точке композиции. [Раздел 9]
10. **Исполнение выключено на уровне конструкции** (`EXECUTION_DISABLED = True` на `virtual_integration.py:160`; `ExecutionConfig(execution_enabled=False)` жёстко на :627-634; поле `execution_enabled` в `VirtualRunConfig` физически отсутствует): в исторической конфигурации HE-3 `VirtualOrder`/`VirtualFill` не создаются вовсе (`OrderNotCreatedOutcome("EXECUTION_NOT_PERMITTED")`, `engine.py:497-519`). [Раздел 10]

**Рекомендуемый следующий шаг:** согласовать у владельца три решения (F0-OD-A «точка и семантика вызова wiring», F0-OD-B «производитель CertifiedAcceptedEvent», F0-OD-C «режим исторического окна для parity»), после чего начать F1 (см. раздел 14) — узкую поставку «только новые файлы», не требующую изменения ни одного защищённого файла.

---

## 2. Audited Repository HEAD

| Параметр | Значение | Метод проверки |
|---|---|---|
| Фактический HEAD | `0c838fdea5b931438c37a8ce10ba681a8a1d13f2` | `git rev-parse HEAD` |
| Ожидаемый HEAD из задания | `0c838fdea5b931438c37a8ce10ba681a8a1d13f2` | полное совпадение |
| Ветка | `main`, `main...origin/main` без расхождений | `git status --short --branch` |
| Рабочее дерево | чистое (0 modified, 0 untracked) на всём протяжении аудита | `git status` |
| Tracked files | 1093 (на baseline `523d999` — 1059; +34 — evidence Stage E Correction 01) | `git ls-files \| wc -l`; `git ls-tree -r 523d999 --name-only \| wc -l` |
| Дата HEAD | 2026-12-14 | `git log --format='%h %ad %s' --date=short` |

### 2.1 Линия принятых поставок (все коммиты датированы 2026-12-13/14; авторские сообщения — «Add files via upload», кроме отмеченных)

| Коммит | Роль |
|---|---|
| `d511faa` | Документ ратификации OD-2/OD-2b/OD-10 (baseline ратификации `a210c2d`) |
| `b860a59` | «Correct HE-P16 stage separation and provider exports» — Stage B baseline |
| `2661431` | Stage B первоначальная поставка |
| `a6e7a7a` | Stage B Correction 01 |
| `c512967` | Stage B evidence report |
| `1c66a53` | Stage C первоначальная поставка |
| `46ce677` | Stage C Correction 01 (принята; включает санкционированное изменение `test_import_boundaries.py` — §4.3) |
| `488bea9` | Stage D первоначальная поставка |
| `3ff3326` | Stage D Correction 01 (ПРИНЯТА) |
| `e27d38b`, `9d61f17` | окно альтернативной, НЕ принятой поставки |
| `523d999` | ПРИНЯТАЯ recovery-базовая точка (Stage D восстановлен бит-в-бит к `3ff3326` + Stage E Task E01) |
| `0c838fd` | Stage E Correction 01 = текущий HEAD (передана на независимый аудит; настоящий документ — такой аудит) |

`git log` линейный, переписывания истории нет.

---

## 3. Current Architecture

### 3.1 Карта пакетов (production-ядро, ноль внешних зависимостей)

Все пакеты ядра используют только stdlib + принятые пакеты-базы (проверено grep'ом импортов `pandas|numpy|requests|aiogram|tinkoff|telegram|t_tech|dotenv|grpc|aiohttp` по production-кодам); внешние зависимости живут только в `candidate/` (`risk_manager.py:29`, `strategy.py:24`, `screener.py:27-30` — pandas; `telegram_bot.py:16-18` — telegram; `safe_start.py:155`, `tinkoff_client.py:84-91` — t_tech).

| Слой/пакет | Назначение | Ключевые публичные символы |
|---|---|---|
| `historical_engine` | HE-1..HE-4: CSV→датасет, драйвер событий, часы, результаты | `HistoricalDataSource`, `HistoricalDataset`, `HistoricalEventDriver`, `DeliveryReport`, `SimulationClock`, `VirtualIntegrationBuilder`, `VirtualIntegration`, `HistoricalExecutionSink`, `VirtualHistoryRunner`, `HistoricalRunResultsCollector` |
| `runtime_orchestration` | H.5: сборка инстансов, диспетчеризация, слияние потоков | `RuntimeAssembler`, `RuntimeLifecycleController`, `EventDispatcher`, `SequentialEventLoop`, `deterministic_stream_merge`, `InMemoryBarSource`, `ExecutionRunRegistry`, `InstrumentDirectory` |
| `Samsung_V4_STAGE_H3/.../strategy_runtime` | H.3: экземпляры, состояние, события, снапшоты | `RuntimeInstanceIdentity`, `RuntimeEvent`, `RuntimeState`, `RuntimeInstance`, `RuntimeManager`, `BlockExecutionContext`, `BlockExecutor`, `ExecutiveBlockRegistry`, `SnapshotStore` |
| `decision_engine` | H.6: оценка стратегии (в т.ч. exit-логика стратегии) | `DecisionEngine`, `DecisionInput`, `DecisionResult`, `DecisionInputAdapter`, внутренний `ExitLogicEvaluator` |
| `decision_stream` | H.7.0: журнал решений + ResetNotice | `DecisionStreamReader`, `DecisionEvent`, `ResetNotice` |
| `signal_interpretation` | H.7.1: решения → сигналы | `SignalInterpreter` |
| `risk_gate` | H.7.2.5: риск-гейт | `RiskGate`, `RiskContext`, `RiskVerdict` |
| `virtual_position` | H.7.3.1: VPM — единственный владелец позиций/PnL | `VirtualPositionManager`, `PositionView`, `PortfolioView`, `PositionJournal`, `SlotIdentity`, `ExecutionPrice` |
| `virtual_execution` | H.7.5: виртуальное исполнение + композиционный корень исполнения | `ExecutionEngine`, `VirtualOrder`, `VirtualFill`, `ExecutionConfig`, `ExecutionCompositionRoot`, `VpmPositionStateSource`, `RecoverySession` |
| `audit_ledger` | H.7.4: межслойный аудит-леджер | `AuditLedger`, `RunIdentity`, `AuditJournal` |
| `execution_audit_glue` | связка execution journal ↔ ledger | `ExecutionAuditCoordinator` |
| `durable_persistence` | flush/recovery платформа (покрытие — verification/h7_6_r2..r8) | `flush.*`, `recovery.*` |
| `exit_contracts` | HE-P16 Stage B/C/D/E: TC-1..TC-4, провайдеры, носитель прогрессии | см. §4 |
| `exit_glue` | HE-P16 Stage C/D: provisioning glue | `PositionContextWiring`, `HistoricalContextWiring` |
| `candidate` | ЛЕГАСИ-стек (sandbox-бот); не связан с движком ни одним импортом | `main.py` (entry `if __name__ == "__main__"`, :5732) |

### 3.2 Runtime lifecycle (проверенный call graph)

```
CSV → HistoricalDataSource.load (data_source.py:679) → HistoricalDataset (:599)
  → VirtualIntegrationBuilder.build (virtual_integration.py:496)      ← ЕДИНСТВЕННЫЙ полный composition root
      H.2: DefinitionStore/ProfileStore/ActiveSelectionManager + BlockRegistry(fixture) + ExecutiveBlockRegistry(RUNTIME_TEST_EXECUTORS) (:501-512)
      H.5: InstrumentDirectory.bind → ExecutionRunRegistry → RuntimeManager → RuntimeAssembler.assemble (:551)
           → RuntimeLifecycleController.activate (:562)  [INITIALIZED→ACTIVE]
      H.5: EventDispatcher + SequentialEventLoop (:584-586)
      H.6/H.7: DecisionEngine(:589) → DecisionStreamReader(:601) → SignalInterpreter(:605) → RiskGate(:605-609)
               → VirtualPositionManager(:617-624) → ExecutionEngine(execution_enabled=False, :627-641)
               → ExecutionCompositionRoot(:643-660) → AuditLedger(:663-672) + ExecutionAuditCoordinator(:684-685)
  → VirtualHistoryRunner.run (:947) → SimulationClock + HistoricalEventDriver.run (event_driver.py:524)
      план BAR_CLOSED по ключу (parse_event_time, FIGI) (:438-447); синглтон-батчи; clock.advance_to per event (:558-567)
      per event: runtime_sink((event,)) (:570) → HistoricalExecutionSink.__call__ (virtual_integration.py:851-913)
        → ExecutionCompositionRoot.run([e], mode="interleaved") (composition.py:372)
           → deterministic_stream_merge → SequentialEventLoop.run → EventDispatcher.dispatch (ACTIVE-гейт)
              → RuntimeInstance.process_event (instance.py:395; epoch/дубликат/sequence/время :414-471)
                 → _execute_blocks (:601-670) → executor.execute(BlockExecutionContext) (:613-622)
           → _walk_event (composition.py:471-528): decide(:491) → fill-окно ДО advance (:574-575)
              → reader.consume (:511) → interpret / RESET-протокол (:636-672; vpm.on_reset :744)
              → vpm.advance(rid, epoch, state_version_after) (:789-790; единственное подтверждение PD-20)
              → risk-фаза: gate.check (:852) → process_allowed_decision (:860) → order_not_created (исполнение выключено)
        → observe_layer_records + coordinator.deliver (virtual_integration.py:898-908)
  → runner.finalize_audit() (:976) → ledger.reconcile (RECONCILED по слоям) → HistoricalRunResultsCollector (results.py:1001)
```

Fail-closed доставка: отказ любого звена (clock, loop, engine halt, dispatch) останавливает прогон без повторов (`event_driver.py:620-657`; ровно один `run()` — `:543-549`).

### 3.3 Связка H.3 ↔ VPM (существенный факт для Stage F)

Импортной связи НЕТ (пакет `virtual_position/__init__.py:29-31` запрещает импорт strategy_runtime; `virtual_execution/composition.py` не импортирует orchestration/strategy_runtime/decision_engine — ED-19, шапка :8-16). Единственная связка — **числовой watermark `(stream_epoch, state_version)`**: H.3 `RuntimeInstance.process_event` коммитит `state_version + 1` (instance.py:504) → `DispatchOutcome.state_version_after` (dispatcher.py:223) → `DecisionInput/DecisionOutcome` (decision_input.py:230-231 — «ТОЛЬКО из DispatchOutcome, не пересчёт») → glue `composition.py:789` → `vpm.advance(rid, stream_epoch_after, state_version_after)` (manager.py:458). Сброс: `ResetNotice.state_version_after` → `vpm.on_reset` (`reset_version_anchor`, manager.py:1134-1144). Snapshot/restore H.3 строгий (`SnapshotStore` write-once; restore только в INITIALIZED; identity-equality; статус не меняется) — H.3-механика, на которую опирается OD-10.

---

## 4. Accepted Stage B–E Integrity (F0.2)

Метод: независимое сравнение git blob SHA-1 между принятыми коммитами и HEAD (`git ls-tree <commit> -- <path>`) + независимый пересчёт SHA-256 содержимого (`sha256sum`) и сверка с цифрами принятых отчётов. Ниже — только проверки, выполненные лично этим аудитом; цифры прежних GLM-отчётов помечены отдельно (§4.6).

### 4.1 Stage D Correction 01 (эталон `3ff3326`) — все три файла бит-в-бит целы

| Файл | blob @3ff3326 | blob @523d999 | blob @HEAD | SHA-256 @HEAD (пересчитан) |
|---|---|---|---|---|
| `exit_glue/historical_context_wiring.py` | `586ee824010b20dc978cd0583b45bf3798a5c4b8` | идентичен | **идентичен** | `c91d468877434e97b938fef7d7805ec66f3f37043a42d62e0d6a39f0bdc4ec3c` (= префикс `c91d4688…` из отчёта Stage E Correction 01 §1) |
| `exit_glue/tests/test_historical_context_wiring.py` | `a8c0be841a20cb897c89d4e17f06ecfba9c153f1` | идентичен | **идентичен** | `eb594c6ccfc889a65387fcb3a5155c285336e5568ec9aea845fb5cbc96e9ce7d` (= `eb594c6c…`) |
| `01_DOCUMENTATION/…/HE_P16_STAGE_D_CORRECTION_01_REPORT.md` | `da942f9a0055d1979b3c28005691ed3a3521838e` | — | **идентичен** | `10fdc0d8ec9b43d6afaee8f7f100ff8fd0861933a7890f4ba5542b4bcd3b98af` (= `10fdc0d8…`) |

### 4.2 Stage E Correction 01 (эталон HEAD `0c838fd`) — все SHA-256 совпали с отчётом §7

| Файл | SHA-256 @HEAD (пересчитан) | Статус в отчёте Correction 01 | Результат |
|---|---|---|---|
| `exit_contracts/carriers/bar_progression.py` | `b955e9af2cc67d0a63c199be970d1fa9ceb0289d4b1bb0d3de58557dd6959e7e` | MODIFIED (allowlist) | СОВПАЛ |
| `exit_contracts/carriers/__init__.py` | `38dd4aed6fbf3d711f66078686ef7cc41c081d4962a516e644140aca69181506` | MODIFIED (allowlist) | СОВПАЛ |
| `exit_contracts/tests/test_bar_progression.py` | `17aaee3b35939e3fc618942cf83df327a99cdd9ea18a983bc51609c5370b45a8` | MODIFIED (allowlist) | СОВПАЛ |
| `exit_contracts/state_document.py` | `59a35434972eeabfbe4d8c1203f30268f3a7704d212a6317f09a06a856acee9b` | UNCHANGED | СОВПАЛ |
| `exit_contracts/tests/test_state_document.py` | `4370e7651a15ff2e457c3a895b4aeff945fd28865c621aedaa2a496f13d9747c` | UNCHANGED | СОВПАЛ |

Дополнительно: `git diff --name-only 523d999..HEAD` содержит **ТОЛЬКО** три файла allowlist Stage E + документацию/evidence Stage E Correction 01 (ARCHIVE_VS_WORKTREE.txt, BASELINE_SHA256_MANIFEST_523d999.txt, EVIDENCE_README.txt, MANIFEST_DIFF.txt, POST_CHANGE_SHA256_MANIFEST.txt, HE_P16_STAGE_E_CORRECTION_01_REPORT.md). Вне этого — ничего.

### 4.3 Stage B (эталон `c512967`) / Stage C (эталон `46ce677`)

| Файл | c512967 (B evidence) vs HEAD | 46ce677 (C corr.01) vs HEAD | Комментарий |
|---|---|---|---|
| `exit_contracts/exit_result.py`, `exit_result_adapter.py`, `versioning.py`, `errors.py`, `__init__.py` | IDENT | — | Stage B артефакты целы |
| `exit_contracts/tests/test_exit_result.py`, `test_exit_result_adapter.py` | IDENT | — | целы |
| `exit_contracts/tests/test_import_boundaries.py` | DIFF (`535ec2f5…` → `d27643f8…`) | IDENT | изменение внесено Stage C Correction 01 (санкционировано: boundary-проверки exit_glue; тест :616-628), стабильно с `46ce677` |
| `exit_contracts/position_context.py`, `providers/__init__.py`, `providers/position_context_provider.py`, `tests/test_position_context.py`, `test_position_context_provider.py`, `tests/conftest.py`, `tests/hep16b_fixtures.py` | — | IDENT | Stage C артефакты целы |
| `exit_glue/__init__.py`, `position_context_wiring.py`, `tests/test_position_context_wiring.py`, `tests/conftest.py`, `tests/__init__.py` | — | IDENT | Stage C glue цел |
| `exit_contracts/state_document.py` | DIFF (Stage B blob `52efc3cc…` → HEAD `9c3816df…`) | DIFF | изменение внесено Stage E Task E01 на `523d999` (санкционировано и документировано в шапке файла :55-64: добавлены РОВНО две lifecycle-операции `StateDocumentCodec.persist()`/`load()` на :336-374; поведение build/encode/decode и порядок version→identity→schema НЕ изменены); стабильно с `523d999` |
| `exit_contracts/tests/test_state_document.py` | DIFF (S-13…S-16 добавлены на E01) | DIFF | то же; стабильно с `523d999` |

### 4.4 Остальные защищённые зоны — не изменялись

`git diff --stat 3ff3326..HEAD` (захватывает всё после Stage D Correction 01): изменения только в `exit_contracts` (Stage E) и документации/evidence. `historical_engine/`, `runtime_orchestration/`, `virtual_execution/`, `virtual_position/`, `decision_engine/`, `decision_stream/`, `signal_interpretation/`, `risk_gate/`, `audit_ledger/`, `execution_audit_glue/`, `durable_persistence/`, H.2, H.3 — byte-identical на всём окне.

### 4.5 Верификация заявленных механик чтением кода (лично)

* **TC-3**: `StateDocumentCodec.load` → `decode` — version gate → block identity → schema; `persist()` — deep-frozen JSON-safe форма (`exit_contracts/state_document.py:336-374`, шапка :55-64). Подтверждено.
* **OD-2-каркас**: `MappingRules` — защитная копия + `MappingProxyType` (`exit_contracts/exit_result_adapter.py:225`; CORRECTION 01 (A) :64-69); `ExitResultAdapter.__init__` отклоняет непустую таблицу версии `exit_bool_mapping_v0_empty` (:299-307) — финальный mapping не внедрён, соответствует OD-2 §2.2; `PolicyBinding.ambiguous_bar_status` запрещает `EVALUATED` (:271-275). Подтверждено.
* **OD-2b**: `PositionContext` immutable self-verifying c 6-компонентным якорем (`ExpectedAnchor.pinned_from`, exact equality в `verify_fresh`); `BlockExecutionContext v1` (5 полей) не изменён (`strategy_runtime/blocks.py:61-69`). Подтверждено.
* **Stage E носитель**: `CertifiedAcceptedEvent` — обязательное `acceptance_status` без дефолта; порядок advance «status → event_type → identity → idempotency»; точный повтор — no-op; счётчик +1 без вычисления разностей; strict restore с полным expected_* набором (`exit_contracts/carriers/bar_progression.py:1-110` + отчёт Correction 01 §3). Подтверждено.
* **Stage D CORRECTION-01**: `_verify_bound_event_authenticity` выполняется ДО провайдера (`historical_context_wiring.py:698-705, 733-856`); механика устранённого дефекта описана в отчёте Stage D Correction 01 (строки 17-51: до исправления `bound_event_id` существовал только в identity-конверте, а провайдер фильтровал окно чисто числовым порогом `record["sequence_number"] < bound_sequence` — `historical_context_provider.py:457-459`). Подтверждено.

### 4.6 Независимо запущенные тесты (лично, этот аудит)

Среда: Python 3.12.16, pytest 9.0.2, Linux (совпадает со средой evidence Stage E: «Python 3.12.16 / pytest 9.0.2», EVIDENCE_README.txt). Команда: `python3 -B -m pytest <pkg>/tests -q --no-header -p no:cacheprovider` из корня (per-package, как требует репозиторий — merged-сессии запрещены коллизиями conftest; см. `TRADING_ENGINE_AND_HISTORICAL_EXECUTION_ARCHITECTURE_AUDIT.md:125`). Репозиторий не изменялся (`-B`, `-p no:cacheprovider`).

| Набор | Результат (лично) | Отчёт Stage E | Сходится |
|---|---|---|---|
| `exit_contracts/tests` | 445 passed (1.83s) | 445 | да |
| `exit_glue/tests` | 85 passed (0.92s) | 85 | да |
| `runtime_orchestration/tests` | 85 passed (1.00s) | 85 | да |
| `virtual_execution/tests` | 312 passed (4.97s) | 312 | да |
| `virtual_position/tests` | 207 passed (2.35s) | 207 | да |
| `decision_engine/tests` | 180 passed (12.01s) | 180 | да |
| `decision_stream/tests` | 62 passed (0.92s) | 62 | да |
| `signal_interpretation/tests` | 53 passed (0.64s) | 53 | да |
| `risk_gate/tests` | 93 passed (1.06s) | 93 | да |
| `audit_ledger/tests` | 145 passed (1.35s) | 145 | да |
| `execution_audit_glue/tests` | 54 passed, 3 warnings (1.97s) | 54, 3 warnings | да |
| `historical_engine/tests` | 553 passed (10.08s) | 553 | да |
| `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests` | 159 passed, 1 skipped (0.85s) | 159+1 | да |
| `Samsung_V4_STAGE_H3/.../tests` | 150 passed (1.55s) | 150 | да |
| `verification/h7_5_gate2_pre/tests` | 89 passed (5.47s) | 89 | да |
| `verification/h7_6_r2` | 108 passed, 9 skipped (0.69s) | 108+9 | да |
| `verification/h7_6_r3` | 259 passed, 11 skipped (0.86s) | 259+11 | да |
| `verification/h7_6_r4` | 218 passed, 5 skipped (2.50s) | 218+5 | да |
| `verification/h7_6_r5` | 128 passed, 7 skipped (1.55s) | 128+7 | да |
| `verification/h7_6_r6` | 106 passed, 2 skipped (3.01s) | 106+2 | да |
| `verification/h7_6_r7` | 82 passed, 1 skipped (3.90s) | 82+1 | да |
| `verification/h7_6_r8` | 39 passed (55.23s) | 39 | да |
| **Итого (22 набора)** | **3612 passed + 36 skipped + 0 failed** | 3612 + 36 | **да** |

Skips документированы и pre-existing: 1 × H.2 (standalone-паранойя детерминизма), 9+11+5+7+2+1 × verification/h7_6_r2…r7 (gating). Warnings: 3 × PytestUnknownMarkWarning (`h75_impl`, pre-existing косметика).

**Candidate (отдельно; никогда не входит в зелёный протокол):**
* Из корня репозитория: `python3 -B -m pytest candidate/tests -q --no-header -p no:cacheprovider` → **collection error при загрузке conftest**: `candidate/conftest.py:174: import main` → `E ModuleNotFoundError: No module named 'main'`. Причина (подтверждена чтением кода): `candidate/__init__.py` и `candidate/tests/__init__.py` существуют → pytest prepend-mode поднимает basedir до корня репозитория; `main.py` лежит в `candidate/main.py`, в корне его нет; `import main` используют 9 тестовых файлов (test_main.py:10, test_main_helpers.py:10, test_fail_closed.py:7, test_trading_flag.py:24, test_persistence.py:30, test_p0_defect_fixes.py:45, test_p0_batch2_late_execution.py:59, test_buy_registration_fix2.py:51, test_buy_registration_fix2_FIX2_snapshot.py:36) и сам conftest. Pre-existing: воспроизводится и в evidence-наборе Stage E (`REGRESSION_LOGS/candidate_tests.log` — идентичная ошибка). Классификация: тестовая инфраструктура legacy-пакета, НЕ production-код ядра. Не исправлялся (candidate защищён).
* Документированный обход (`cd candidate && python3 -B -m pytest tests …`, как в `run_tests.ps1:29`; в песочнице pandas 2.2.3 установлен, брокерские SDK отсутствуют — conftest ставит заглушки): **9 failed, 549 passed, 35 skipped (7.44s)**. Все 9 — `tests/test_screener.py` (6) и `tests/test_strategy.py` ADX-тесты (3); единая причина: `AttributeError: <module 'pandas_ta_classic'> has no attribute 'adx'` — заглушка SDK (`_install_stubs`, sys.modules.setdefault) не воспроизводит реальный API отсутствующей библиотеки. Классификация: окружение/зависимости legacy-пакета. **Не заявляется зелёным.**

**Результаты из прежних отчётов (НЕ запускались мной)**: Stage B «2333 passed + 1 skipped» и Stage D «3521 passed + 36 skipped» + candidate collection error — исторические отчёты GLM, на текущем HEAD не воспроизводились (не запрашивалось); цифра Stage E «3612 + 36» теперь подтверждена независимо (выше).

---

## 5. Production Composition Root Findings (F0.1.4–F0.1.5)

### 5.1 Единственный полный composition root

**`VirtualIntegrationBuilder.build(config: VirtualRunConfig) -> VirtualIntegration`** — `historical_engine/virtual_integration.py:488/:496`. Конструирует весь граф: H.2-стор + block registry (fixture-каталог H.3 + `RUNTIME_TEST_EXECUTORS`, :501-512), H.5 (:525-586), H.6/H.7.0/H.7.1/H.7.2.5 (:589-609), VPM (:617-624), ExecutionEngine c `execution_enabled=False` (:627-641), `ExecutionCompositionRoot` (:643-660), `AuditLedger` + `ExecutionAuditCoordinator` (:663-685).

**Call sites `build(...)`: только тесты** — `historical_engine/tests/test_he3_virtual_integration.py:295,371,709,877`; `test_he4_results.py:308,644,662,1231`; `test_hep1_production_blocks.py:671,695`; `test_hep3_bar_range.py:916,958`; `test_hep5_candle_body.py:1124,1166`; `test_hep7_volume_value.py:1206,1248`; `test_hep9_computation_pack.py:682,732`; `test_hep9_candle_direction.py:1415,1458`; `test_hep12_readiness_harness.py:303,841`.

**Runnable entry point отсутствует**: `**/__main__.py` — 0 файлов; `if __name__ == "__main__"` — только `candidate/main.py:5732`, `candidate/safe_start.py:268`, `candidate/enable_sandbox_execution.py:69`, `verification/h7_6_r8/child_worker.py:333`. `candidate/main.py` импортирует только легаси-модули + брокерский SDK — **ноль импортов движка** (проверено grep по `candidate/*.py`: historical_engine/runtime_orchestration/virtual_execution/virtual_position/decision_engine/exit_contracts — 0 совпадений).

### 5.2 Частичные composition points

| Символ | Файл:строка | Полнота | Production call site |
|---|---|---|---|
| `RuntimeAssembler.assemble` | `runtime_orchestration/assembler.py:173` | H.2+H.3+RunSpec | РОВНО ОДИН: `virtual_integration.py:551`; остальное — тесты/харнессы |
| `ExecutionCompositionRoot.__init__` | `virtual_execution/composition.py:269` | execution-контур из внедрённых зависимостей | `virtual_integration.py:643`; тесты (`virtual_execution/tests/stack.py:499` и др.) |
| `HistoricalExecutionSink.__call__` | `virtual_integration.py:851` | адаптер driver→composition+ledger | `VirtualHistoryRunner.run:958` |
| `H75Stack` | `virtual_execution/tests/stack.py:381` | полный граф, шапка файла: «НЕ является production-кодом» | только тесты |
| `HarnessEnv` | `verification/h7_5_gate2_pre/gate2_harness/env.py:199` | verification harness | только verification |
| `candidate/main.py` | `candidate/main.py:5732` | легаси-стек, не связан с движком | самостоятельный |

### 5.3 Точка композиции для Stage C/D wiring — НЕ СУЩЕСТВУЕТ

* `git grep 'from exit_contracts|import exit_contracts|from exit_glue|import exit_glue'` вне `exit_contracts`/`exit_glue`: **0 совпадений**. Ссылки на `HistoricalContextWiring`/`PositionContextWiring` — только `exit_glue/tests/*`.
* `virtual_execution/composition.py` не содержит ни одного вызова `provision`/wiring (grep); `historical_engine/virtual_integration.py` — тоже.
* Границы импорта самих wiring-модулей (`historical_context_wiring.py:71-77`: запрещено импортировать decision_engine, virtual_execution, historical_engine, runtime_orchestration, strategy_runtime, broker/candidate; AST-тесты закрепляют) **архитектурно исключают** самоподключение wiring в композицию. Требуется внешний владелец вызова — его в репозитории нет. Это точная формулировка ограничения Stage C, зафиксированного при приёмке, и главного вопроса Stage F.

### 5.4 Производственных block executor'ов нет

`historical_engine/production_blocks/registration.py` (1-135) — только точка регистрации; builder использует fixture-каталог H.3 + `RUNTIME_TEST_EXECUTORS`. HE-P13/P14/P15 определили архитектуру Exit Family (контракты TC-1..TC-4), но исполняемых exit-блоков стратегии не существует. Единственный работающий exit-механизм в runtime — внутренний `ExitLogicEvaluator` Decision Engine (`decision_engine/decision_engine.py:520-524`, `decision_engine/logic_evaluator.py:373`) — защищённая часть стратегии H.6, к HE-P16 не относится.

---

## 6. Historical Event Flow (F0.1.6, основа F0.3)

### 6.1 Модель события

* Данные: `HistoricalBar` (frozen, `data_source.py:293-346`: figi/ticker/uid/event_time (канонический UTC-строка), OHLCV, `is_complete_provided`, source_name, line_number, raw_event_time). `HistoricalDataset` (:598-627) + `HistoricalDatasetManifest` (:572-596; `dataset_sha256 = canonical_sha256`, :792 — не зависит от путей/порядка подачи файлов). Порядок строк **проверяется, не сортируется** (`:954-970`: duplicate_event_time / non_increasing_event_time — typed отказы; гэп интервала — не ошибка). Незавершённый бар → отказ всего датасета (`:530-552`, `incomplete_bar_rejected`).
* Событие H.3: `RuntimeEvent` (frozen, ровно 9 полей: event_id, event_type, instrument_id, event_time, sequence_number≥1, payload, source, execution_run_id, stream_epoch≥1; `strategy_runtime/events.py:183-205`; сборка только `from_mapping` :224, fail-closed). Типы: `RuntimeEventType` :72-79; история формирует **только `BAR_CLOSED`** (payload ровно `{"bar": {...}}`, :88-100).
* Идентичность: `InMemoryBarSource._make_event_id` (`runtime_orchestration/bar_source.py:197-212`) = `f"{event_type.value.lower()}-{seq:06d}-{digest}"`, digest = SHA-256(instrument_id|execution_run_id|stream_epoch)[:16] — детерминированная, без системного времени. sequence 1..N внутри потока; HE-2 создаёт источник с `open_session=False, close_session=False` (`event_driver.py:481-487`) → sequence 1..N = бары, ровно BAR_CLOSED.
* Семантика `stream_epoch`: номер потока; после reset — epoch+1, курсор sequence с 1 (`events.py:11-16, 193-195`; `instance.py:440-446` принимает только текущую эпоху).

### 6.2 Доставка

`HistoricalEventDriver` (`event_driver.py:287`; зависимости явные: dataset, clock, runtime_sink, instrument_directory, execution_run_id, stream_epoch, source_label): `_build_plan` (:379-466) — per-FIGI штатный `InMemoryBarSource` после `directory.require_instrument_id(figi, ticker)` (:412-413), фильтр BAR_CLOSED (:498), глобальный ключ `(parse_event_time(event_time), FIGI)` (:438-447; FIGI tie-breaker HE-2-A, не зависит от имён файлов — `test_he2_a_figi_tiebreaker.py:81-105`), защитная проверка монотонности (:448-461; назад — `EventDriverOrderError`, равенство допустимо). `run()` (:524-618, ровно один запуск :543-549): `clock.advance_to(event_time)` (:558-567) → `sink((event,))` синглтон-батч (:570) → fail-closed классификация результата (`_runtime_result_rejections` :620-657: has_failures/reason≠OK → STOPPED_RUNTIME_REJECTION; halted/missing event → STOPPED_DELIVERY_ERROR; clock-отказ → STOPPED_CLOCK_ERROR) — без повторов. `DeliveryReport` (:257-283, frozen): status, dataset_sha256, bindings (отсортированные строки "figi|ticker|instrument_id", :463-466), execution_run_id, stream_epoch, ordering_rule (:715-724), prepared_event_count, delivered_count, first/last_event_time, clock_final_time, stop_error, rejected_event_id, rejected_reason_codes, `events: Tuple[DeliveryRecord, ...]` (:237-254: index, event_id, event_type, figi, ticker, instrument_id, event_time, sequence_number, stream_epoch, OHLCV).

### 6.3 Порядок (4 слоя)

1. Источник HE-1: проверка без сортировки (§6.1).
2. Драйвер HE-2: план-сортировка `(event_time, FIGI)` + monotonic-check — единственный явный sort над событиями (данные датасета не сортируются никогда).
3. H.5 `deterministic_stream_merge` (`event_loop.py:124-178`): группировка `S(e)=(instrument_id, execution_run_id, stream_epoch)`; внутрипотоковый порядок `G(e)=(sequence_number, event_id)` — время поток не переставляет никогда (G-1); межпотоковое слияние минимальной головы `M(h)=(parse_event_time, instrument_id, execution_run_id, stream_epoch, sequence_number, event_id)` + fallback canonical_json для вырожденных повторов. Без look-ahead и буферизации (G-3).
4. H.3 `RuntimeInstance.process_event` (`instance.py:414-471`): чужая эпоха → OutOfOrderEvent (:440-446); повтор event_id → DuplicateEvent (:447-452); `sequence != last+1` → OutOfOrderEvent (:453-461) — пропуски молча не принимаются; `event_time < previous` → OutOfOrderEvent, равенство допустимо (:462-471). Транзакционность: отказ не меняет состояние.

Итоговое поведение по ситуациям: дубликат event_id → первый OK, второй H3_REJECTED, батч продолжается (`test_f_event_loop.py:258-281`); гэп sequence → H3_REJECTED, каскад детерминирован (:284-309); равные timestamps разных потоков → tie-break M(h) (`test_k_ordering_ambiguity.py:284-347`); инверсия времени внутри потока → порядок по sequence, второй отказ (:161-201).

### 6.4 Стыки, где исторические события могут достигать HE-P16

* `DeliveryReport.events` — единственная каноническая лента принятых событий; её требует Stage D wiring (`HistoricalDatasetDeliveryWindowSource`, `exit_glue/historical_context_wiring.py:224-277, 311-370`); runtime её не потребляет.
* `RuntimeInstance.process_event` / `DispatchOutcome` — точка, где событие становится «принятым» с `(stream_epoch_after, state_version_after)` — естественное место сертификации `CertifiedAcceptedEvent` (не реализовано).
* `ExecutionCompositionRoot._walk_event` — точка N-1-семантики, где `PositionContextWiring.provision` документированно должен вызываться (`position_context_wiring.py:35-41`) — вызова нет.
* `RuntimeState.blocks[block_instance_id]` — целевой storage слоя 3 для носителей прогрессии (TC-3 persist/load; Stage E round-trip через реальный RuntimeState — `test_s23_*`), но ни один блок носителем не владеет.

---

## 7. Integration Map (F0.3)

Легенда: [ЕСТЬ] — реализовано; [ЧАСТЬ] — частично; [НЕТ] — не существует. «[ЕСТЬ]» подтверждены кодом и тестами; «[НЕТ]» — grep-отрицаниями (что искали — указано в сносках таблицы).

| # | Переход | Статус | Реализация (файл:символ) | Вход → Выход | Владелец состояния | Проверки | Тесты | Что отсутствует |
|---|---|---|---|---|---|---|---|---|
| 1 | Historical source → accepted dataset | [ЕСТЬ] | `data_source.py:679 HistoricalDataSource.load` → `HistoricalDataset` | CSV specs → immutable dataset | датасет иммутабелен | per-file SHA, порядок без сортировки, is_complete | `test_data_source.py` (52-719), `test_he1_a_underflow.py` | — |
| 2 | Dataset → BAR_CLOSED-события | [ЕСТЬ] | `event_driver.py:472-520 _stream_events` через `InMemoryBarSource.events()` (`bar_source.py:214-270`) | бары → RuntimeEvent(BAR_CLOSED) | driver (план) | tie-breaker, монотонность | `test_event_driver.py`, `test_event_ordering.py`, `test_he2_a_figi_tiebreaker.py`, `test_g_bar_source.py` | — |
| 3 | Событие → принятое в runtime | [ЕСТЬ] | `event_loop.py:198 SequentialEventLoop.run` → `dispatcher.py:150 EventDispatcher.dispatch` → `instance.py:395 RuntimeInstance.process_event` | RuntimeEvent → DispatchOutcome(state_version_after, stream_epoch_after) | RuntimeInstance (H.3) | epoch/dup/sequence/time (:414-471), ACTIVE-гейт (dispatcher.py:164-177) | `test_f_event_loop.py` (сценарии 47-55), `test_e_dispatcher.py`, H.3-тесты | — |
| 4 | Принятые события → DeliveryReport | [ЕСТЬ] | `event_driver.py:681-713 _finalize_report` | DeliveryRecord-лента | driver (frozen отчёт) | status/counts/bindings/ordering_rule | `test_event_driver_determinism.py`, `test_he2_a_fail_closed_delivery.py` (12) | — |
| 5 | (dataset + отчёт) → HistoricalContext (TC-2) | [ЕСТЬ] (standalone) | `exit_glue/historical_context_wiring.py:632 HistoricalContextWiring.provision` → `exit_contracts/providers/historical_context_provider.py:392 HistoricalContextProvider.build_for_event` → `exit_contracts/historical_context.py:429 HistoricalContextFactory.build` | (dataset, DeliveryReport, identity + bound_event) → HistoricalProvisioningOutcome(PROVISIONED/MISSING/INVALID) + provenance | wiring stateless; конверт иммутабелен | provenance-конвейер отчёта (:311-524), bound-event authenticity (:733-856), приёмка identity+self-hash | `exit_glue/tests/test_historical_context_wiring.py` (62), `test_historical_context_provider.py` (53), `test_historical_context.py` | **нет вызова из runtime**; отчёт только ЗАВЕРШЁННЫЙ (status=="DELIVERED", prepared==delivered==len(events)) — инлайн-провижининг невозможен |
| 6 | Runtime composition → PositionContext (OD-2b) | [ЧАСТЬ] | `exit_glue/position_context_wiring.py:312 PositionContextWiring.provision` → `exit_contracts/providers/position_context_provider.py:393 PositionContextProvider.build_for_event`; фасад `VpmPositionReadFacade` (:113) поверх публичных VPM-чтений | (identity, committed N-1 state, event) → ProvisioningOutcome(OPEN/FLAT/MISSING/INVALID) + provenance | VPM; конверт — отдельный канал | duck-typed структура (G-3), перекрёстные сверки run/instrument/epoch (:374-388), class-B verify_fresh exact anchor (:420-440) | `test_position_context_wiring.py`, `test_position_context_provider.py`, `test_position_context.py` | **нет вызова из composition** — N-1-точка между началом события и блоками в коде не существует |
| 7 | Принятое событие → CertifiedAcceptedEvent → BarProgression | [НЕТ] | — | RuntimeEvent/DeliveryRecord → CertifiedAcceptedEvent | носитель в block state (не создан) | носитель сам проверяет всё (`bar_progression.py:412-557`) | 84 теста носителя + contract-симуляция (`test_hep15_contract_architecture.py:477-538` — собственная симуляция, не настоящий класс) | **весь переход**: нет производителя сертификации, нет встраивания носителя в RuntimeState.blocks, нет block_instance_id-владельца, нет конвертера RuntimeEvent→CertifiedAcceptedEvent |
| 8 | Context → Exit Block → ExitResult | [НЕТ] | — | ExitResult envelope (контракт есть: `exit_contracts/exit_result.py`) | — | — | тесты контракта | **нет exit-блоков** (§5.4), нет ExitResult-производителя в runtime |
| 9 | ExitResult → AdaptedExitDecision → торговый bool | [ЧАСТЬ] | `exit_contracts/exit_result_adapter.py:329 ExitResultAdapter.adapt` | ExitResult → AdaptedExitKind (MAPPED_*/NO_BOOL/ADAPTATION_ERROR) | adapter (чистая функция) | fail-closed, без truthiness; таблица обязана быть пустой до ратификации (:299-307) | `test_exit_result_adapter.py` | **нет ратифицированного mapping** (OD-2 §2.2), нет вызова из wiring/runtime, NO_BOOL-путь к Decision Engine (E-47 INDETERMINATE) не соединён |
| 10 | Runtime → virtual execution (ордера/fills) → audit | [ЕСТЬ] (механика) / [НЕ АКТИВНА] (конфигурация HE-3) | `composition.py:471-528 _walk_event` → `engine.py:1185 fill_outstanding_orders` → `_execute_apply :597-632` (vpm.apply + confirm_fill_applied) → `engine.py:469 process_allowed_decision` → ledger/coordinator | DecisionOutcome → VirtualOrder/VirtualFill → PositionTransition → AuditLedger | VPM + ExecutionEngine + AuditLedger | watermark-гейт окна (engine.py:1257-1288), qualification (`lifecycle.py:139-156`), joint evidence, RecoverySession | `test_order_lifecycle.py`, `test_fill_handoff.py`, `test_engine_integration.py`, `test_reset_protocol.py`, `test_recovery.py` | в HE-3 `execution_enabled=False` жёстко: ордера не создаются (`OrderNotCreatedOutcome(EXECUTION_NOT_PERMITTED)`, engine.py:497-519); поле `execution_enabled` в `VirtualRunConfig` отсутствует (virtual_integration.py:160, 205-355) — активация виртуального исполнения — отдельное owner-решение |
| 11 | Прогон → parity/audit-тропа результатов | [ЕСТЬ] | `virtual_integration.py:898-908` → `finalize_audit :976-988` → `results.py:1001 HistoricalRunResultsCollector.collect` (источники только из публичных атрибутов VirtualIntegration, :939-989) | layer journals → reconcile(RECONCILED) → HistoricalRunResult | AuditLedger/HE-4 | verify_layer_record_sha256, watermark после RECONCILED (coordinator.py:250-373) | `test_he4_results.py`, `test_hep12_readiness_harness.py` | HE-P16-компоненты в тропа результатов не представлены (не подключены) |
| 12 | Журналы → durable persistence | [ЕСТЬ] (отдельный контур) | `durable_persistence/flush/*`, `recovery/*` | journals → сегменты → recovery | платформа | R2..R8 | `verification/h7_6_r2..r8` | к HE-P16 не подключён (Stage F не требует) |

Сноска grep-отрицаний: искались и не нашлись — вызовы `BarProgressionCodec.advance`/`build_initial` вне `exit_contracts`; вызовы `ExitResultAdapter.adapt` вне `exit_contracts`; вызовы `provision(` вне `exit_glue`; упоминания `HistoricalContext|PositionContext|BarProgression` в production-коде `runtime_orchestration/`, `virtual_execution/`, `historical_engine/`; конвертация `RuntimeEvent → CertifiedAcceptedEvent`; SESSION-события в историческом прогоне (отключены: `event_driver.py:486-487`, тест `test_event_driver_safety.py:263`); retry-механики (ED-8: «НОЛЬ retries», engine.py:1384-1394).

---

## 8. Parity Contract (F0.4)

Parity = доказуемое совпадение поведения исторического воспроизведения с разрешённой виртуальной механикой **в границах уже принятых контрактов**. Паритет там, где механика ещё не определена (exit-семантика, OD-3), не выдумывается — категория определяется как «не определено, проверяется консервативный инвариант» либо помечается как требующая owner decision.

| # | Категория | Точное определение | Доказуемо автоматически? | Необходимые входы | Тест | Typed refusal (когда) | Нельзя чинить автоматически |
|---|---|---|---|---|---|---|---|
| 1 | Event identity parity | Каждое событие, доставленное runtime, и каждая запись `DeliveryReport.events` имеют одинаковый кортеж `(event_id, event_type, instrument_id, execution_run_id, stream_epoch, sequence_number, event_time, OHLCV)`; идентичность воспроизводима при повторном прогоне | Да (полный перебор ленты) | dataset + DeliveryReport | Stage F parity-харнесс; существующие: `test_event_driver_determinism.py`, `test_i_determinism.py` | 0 или >1 записей с данным event_id; расхождение поля; bool вместо int (Stage D `_verify_bound_event_authenticity` уже делает это для bound-пары) | подмена ID/sequence; выбор «ближайшей» записи |
| 2 | Event ordering parity | Порядок доставки runtime == порядок записей отчёта == правило `(event_time, FIGI)` драйвера и `M(h)` merge; время не убывает | Да | DeliveryReport + outcomes | Stage F; существующие: `test_event_ordering.py`, `test_k_ordering_ambiguity.py` | инверсия; нарушение tie-breaker | любая досортировка задним числом |
| 3 | Event acceptance parity | Событие принято ⇔ DispatchOutcome без отказа И запись в `DeliveryReport.events` И counts согласованы; rejected/stop-артефакты запрещают DELIVERED | Да | DeliveryReport + outcomes | Stage F; существующие: `test_he2_a_fail_closed_delivery.py`, wiring `_verify_acceptance_provenance` (:311-370) | prepared≠delivered≠len(events); stop/rejected при DELIVERED | пересчёт/подавление отказов; silent retry |
| 4 | State snapshot parity | Снапшот H.3 (`runtime_snapshot_v2`, content_sha256, write-once) восстанавливается в state с тем же `state_sha256`; payload не содержит runtime_instance_id (детерминизм §9) | Да | снапшот + identity | существующие H.3-тесты; Stage E `test_s23_*` (реальный RuntimeState round-trip носителя) | повреждение envelope → StateIntegrityError; чужая identity | миграция/repair/пересчёт хеша |
| 5 | Position context parity | PositionContext на событии N несёт якорь `(epoch, state_version)` == committed N-1 watermark VPM; OPEN/FLAT/MISSING/INVALID различимы; exact anchor equality | Да — после подключения wiring (сейчас «не применимо») | композиция с wiring; VPM | Stage F2-тесты; существующие: `test_position_context_provider.py`, `test_position_context_wiring.py` | stale/mismatched anchor; >1 открытых слотов → AMBIGUOUS | сведение FLAT/OPEN/INVALID/MISSING; нулевые подстановки |
| 6 | Bar progression parity | progression_count растёт ровно +1 на каждый caller-certified accepted qualifying BAR_CLOSED; точный повтор — идемпотентный no-op; gaps разрешены; счётчик ≠ f(sequence) | Да (формат — сейчас; runtime — после F1) | лента CertifiedAcceptedEvent | существующие 84 теста носителя; Stage F1 — интеграция через RuntimeState.blocks | чужая identity/эпоха; конфликтующий дубликат; out-of-order; uncertified | пересчёт счётчика из sequence; авто-reset; миграция v1→v2 |
| 7 | Exit-result parity | Выход exit-оценки на событии N детерминированно воспроизводим при replay; ExitResult несёт provenance (sha256, event_binding); адаптация только через ратифицированную таблицу | Частично: детерминизм — да; семантика **не определена** (OD-2 mapping, OD-3) | ExitResult-производитель (не существует) | Stage F3 — контрактная симуляция без runtime | truthiness/coercion; missing→False; NO_POSITION≡NO_EXIT; PROTECTIVE→signal | авто-маппинг в bool |
| 8 | Virtual execution parity | (а) в конфигурации HE-3 (`execution_enabled=False`) прогон не создаёт VirtualOrder/VirtualFill и не мутирует VPM вне advance/on_reset/recover-протокола; (б) при разрешённом владельцем исполнении fills воспроизводимы (same dataset → same orders/fills/watermarks) | (а) — да, сейчас; (б) — только после owner-решения об активации | config + journals | существующие `test_he3_t06_*`, `test_gate9_post.py`; Stage F3 — детерминизм повторного прогона | создание ордера при disabled; расхождение watermark (halt) | ретроспективная отмена; перепроведение fills |
| 9 | Audit/provenance parity | AuditLedger RECONCILED по каждому слою; каждая запись верифицируема (verify_layer_record_sha256); provenance wiring детерминирован (без wall-clock/случайности) | Да | layer journals + ledger | существующие `test_group_h_determinism.py`, `test_glue_stage3_delivery.py`; Stage F3 — консистентность provenance wiring против ленты | не-RECONCILED; tamper; wall-clock в provenance | пересборка журналов «по-новой» |
| 10 | Restore/restart parity | После restore (H.3), recover (VPM) и restore носителя продолжение даёт ту же ленту событий/состояний, что непрерывный прогон; идемпотентные повторы не меняют счётчиков | Да (unit/contract — сейчас; интеграционно — Stage F3) | снапшоты + лента | существующие H.3 restore-тесты, `test_recovery.py`, `test_group_f3_reset_recovery.py`, Stage E S-23; Stage F3 — interrupted/repeated replay | несовпадение ленты/водяных знаков | авто-reset/migration fallback |

**Parity НЕ означает**: совпадение с какой-либо «эталонной» торговой реализацией; прибыльность; трактовки неоднозначных событий (OD-1/OD-3); активацию исполнения.

---

## 9. Temporal Correctness / No-Lookahead (F0.5)

### 9.1 Существующие механизмы (проверены по коду)

| Механизм | Место | Гарантия |
|---|---|---|
| Часы без системного времени, монотонные | `clock.py:119-152`; AST-тесты `test_clock.py:127,163` | назад — ClockBackwardAdvanceError; время события = время доставки |
| План доставки: сортировка + monotonic-check | `event_driver.py:438-461` | порядок (event_time, FIGI); равенство допустимо |
| Слияние потоков без буферизации | `event_loop.py:124-178` | внутрипотоковое время не переставляется; G-3 без look-ahead |
| H.3 приёмка | `instance.py:414-471` | epoch/dup/sequence/time; gaps молча не принимаются |
| BAR_CLOSED только закрытых баров | `data_source.py:530-552`; `events.py:88-100` | незавершённый бар → отказ датасета |
| Провайдер окна строго `< bound_sequence` | `historical_context_provider.py:452-459` | бар текущего события никогда не входит |
| TC-2 фабрика: lookahead-отказ | `historical_context.py:478-485`; `bar(offset>=0)` → `HistoricalContextLookaheadError` (:321-346) | структурный запрет будущего |
| Stage D provenance + bound-event authenticity | `historical_context_wiring.py:311-370, 733-856` | окно только из принятых записей успешного отчёта; пара (id, seq) — ровно одно реальное событие |
| Execution window gate | `engine.py:464-467, 1257-1288` (confirmed_watermark == якорь ордера) | fill только в своём окне; qualification `sequence > after_sequence_number` (`lifecycle.py:139-156`) |
| Цена без заглядывания | `pricing.py:188-225` (open квалифицирующего ПОЗДНЕГО события, `price_source_policy=LATER_EVENT`) | нет использования бара ордера |
| Исполнение выключено | `virtual_integration.py:160, 627-634` | в HE-3 ордера не создаются вовсе |

### 9.2 Специфические ситуации (исследованы)

* **BAR_CLOSED + sequence**: sequence — порядок события в потоке (1..N при HE-2), НЕ бар-счётчик (HE-P15 §6.8.2; OD-10 §4.1(5); носитель конвенционально нейтрален — `test_s24_format_is_convention_neutral_od3_unresolved`).
* **Одна timestamp, разные события**: tie-break FIGI у драйвера; `(instrument_id, execution_run_id, stream_epoch, sequence_number, event_id)` у merge — детерминировано и протестировано. «Атомарность» равных времён не заявляется (докстринг `event_driver.py:58-64`) — документированная конвенция, не дефект.
* **Одинаковые sequence / пропуски**: одинаковое sequence в разных потоках легально (разные потоки); пропуск sequence внутри потока → OutOfOrderEvent (молча не принимается). Носитель: gaps разрешены осознанно (счётчик не зависит от sequence).
* **Повторы**: повтор event_id → DuplicateEvent (H.3); точный повтор последнего события в носителе — идемпотентный no-op; конфликтующий повтор — отказ. Повторное применение в композиции блокируется дедупликацией H.3.
* **Рестарт/восстановление**: restore H.3 строгий (write-once снапшот, identity-equality, статус не повышается автоматически); VPM `recover()` — replay собственного журнала, watermark'ы независимо (H7.3.1, дефект C-5 устранён); носитель — strict restore с полным expected_* набором; события чужой эпохи после явного RESET — отказ.
* **N-1 state anchor**: `provision()` обязан вызываться после начала обработки события N и до блоков (докстринг `position_context_wiring.py:35-41`); VPM-мутации только в fill-пути — интерливинг структурно исключён. **Точка вызова в композиции не существует** (§5.3) — главный temporal-риск Stage F2: вызов после advance/блоков разрушил бы N-1-семантику.
* **Межсобытийное обновление состояния**: коммит только в конце успешного `process_event` (`state_version+1`, транзакционность); «будущее состояние» через PositionContext недостижимо (exact anchor equality против committed watermark).

### 9.3 Риски (все — в будущей точке композиции; в принятом коде рисков не найдено)

1. **Вызов wiring до принятия события** (окно, включающее текущий/будущий бар) — предотвращается точкой вызова + строгим `<` провайдера; требуется Stage F-тест (T-NL-1 матрицы).
2. **Сертификация непринятого события** (CertifiedAcceptedEvent построен до фактического acceptance) — контракт доверия; защита — дисциплина производителя (F0-OD-B) + parity-тест соответствия ленты сертификации ленте DeliveryReport.
3. **Провижининг из чужого/незавершённого отчёта** — уже fail-closed в Stage D; риск возникает только при будущих новых оконных источниках (F0-OD-C).
4. **O(N²) provenance-конвейера**: полная проверка отчёта выполняется на КАЖДОЕ чтение окна (кэширование запрещено контрактом, P-11). Для parity-харнесса на большом датасете — квадратичная стоимость. Не дефект корректности; ограничение масштаба; не обходить без владельца.

---

## 10. Virtual Execution Boundary (F0.6)

### 10.1 Владение и границы ключевых объектов

| Компонент | Создаёт | Имеет право изменять | Identity/provenance | Ошибки, блокирующие исполнение | Исследовательские данные |
|---|---|---|---|---|---|
| `VirtualOrder`/`VirtualFill` (`models.py:117-285/291-389`) | `ExecutionEngine` (только allowed verdict И `execution_enabled=True`) | никто (frozen; state вне identity) | `order_sha256`/`fill_sha256` считаются и верифицируются при конструировании; binding ордера `{event_kind, stream_epoch, after_sequence_number}` (`models.py:193-213`) | создание при disabled → `EXECUTION_NOT_PERMITTED` (audit-only); window gate → `EXECUTION_BLOCKED` (INV-17b/INV-20, без ретроспективной отмены); не-allowed verdict | сами ордера/fills |
| `PositionTransition` | `vpm.apply` (`manager.py:594`) | VPM | PositionJournal (record_sha256 вне processing_timestamp) | guards 0-9 до мутаций (PD-17); apply-отказ после pre-flight → halt композиции (`composition.py:610-615`) | accounting/PnL |
| Layer journal records / AuditLedger | каждый слой | никто (append-only) | record_sha256; политика `ap_v2_execution`, `verify_layer_record_sha256=True` (`virtual_integration.py:664-668`) | tamper → reconcile не проходит | да |
| `DeliveryReport` | `HistoricalEventDriver._finalize_report` | никто (frozen) | dataset_sha256, ordering_rule, counts, stop-артефакты | STOPPED_* останавливают прогон | да |
| `HistoricalContext` (TC-2) | только `HistoricalContextFactory` | никто (frozen + фабричный токен) | `historical_context_sha256` | version/identity/schema/lookahead → typed refusal | да |
| `PositionContext` (TC-1) | только `PositionContextFactory` | никто | `position_state_sha256` + 6-компонентный якорь | `verify_fresh` exact equality | да |
| `CertifiedAcceptedEvent` | должен создавать доверенный слой ПОСЛЕ фактического acceptance (не существует — F0-OD-B) | никто (frozen) | полный identity-набор + `acceptance_status` | носитель отказывает uncertified/чужой | да |

### 10.2 Границы применения

* Виртуальное исполнение НЕ связано с историческим контуром HE-P16: HE-P16 компоненты не создают и не потребляют VirtualOrder/VirtualFill (если компонент не связан с историческим контуром — так и зафиксировано).
* Активация виртуального исполнения на историческом прогоне — отдельное owner-решение (ратификация OD-2/2b/OD-10 §5, последний пункт: «Research-only virtual fills/virtual execution authorization is not granted by this ratification and remains a separate owner decision»). Текущая конструкция делает активацию технически невозможной без изменения `VirtualIntegrationBuilder` — правильный fail-closed дизайн.
* Брокерские объекты/реальные заявки: в ядре отсутствуют (grep broker/network-токенов — только candidate/легаси и AST-запреты; INV-17/18).

---

## 11. State Ownership and Restore

| Состояние | Владелец | Формат | Restore-контракт | Проверки |
|---|---|---|---|---|
| RuntimeState (H.3) | `RuntimeInstance` | `runtime_state_v2`; payload без runtime_instance_id (детерминизм §9); `state_sha256` | strict: `runtime_snapshot_v2` + content_sha256; write-once `SnapshotStore` (tempfile+os.replace, перезапись запрещена); restore только в подготовленный INITIALIZED, только из INITIALIZED/ACTIVE/PAUSED (FAILED/COMPLETED/RESET/CREATED запрещены); identity-equality (вкл. definition_hash/profile/instrument/run); статус не меняется | `instance.py:674-796`, `persistence.py:48-110`, `lifecycle.py:155-161`; тесты `test_d_state.py`; Stage E S-23 |
| Позиции/PnL | `VirtualPositionManager` — ЕДИНСТВЕННЫЙ владелец (OD-2b §3.2) | PositionJournal append-only (8 полей; record_sha256 вне processing_timestamp) | `recover()` — детерминированный replay собственного журнала; watermark'ы + reset-якорь независимо; пустой журнал → `RECOVERED_EMPTY`; восстановление fail-closed (PD-13) | `manager.py:1341`, `journal.py:161-201` (`verify_record/verify_digest/verify_continuity/restore_records`); тесты group F3/H3-recovery |
| Block state (слой 3) | блок-владелец block_instance_id | TC-3 `StateDocument` (4 поля; version→identity→schema) | `persist()`/`load()` — strict, OD-10 (без миграций/repair/defaults/reset-fallback); storage — `RuntimeState.blocks` + снапшот | `state_document.py:336-374`; `test_state_document.py` (37) |
| Bar progression | носитель в block state | `bar_progression_state_v2` (5 ключей payload; v0/v1/v3 — typed отказ без миграции) | strict restore с полным expected_* (block+carrier identity+anchor); reset-fallback невозможен | `bar_progression.py`; 84 теста |
| PositionContext / HistoricalContext | никто (иммутабельные конверты; пересоздаются на каждый provisioning — P-11, никакого кэша) | TC-1/TC-2 | не ресторируются — пересоздаются | provider/wiring тесты |

OD-10 соблюдён на всех уровнях: unknown schema / mismatch hash / identity / поля → typed refusal; никакого silent repair/reset/migration (проверено чтением; носитель не содержит reset-пути — `bar_progression.py:95-97`).

---

## 12. Owner Decisions Register (сводка; полный реестр — `HE_P16_STAGE_F0_DECISION_REGISTER.md`)

**Уже решено (не открывать заново; дефектов не обнаружено)**: OD-2 (Variant B; сам mapping НЕ решён — отдельный пункт), OD-2b, OD-10, приёмки Stage B/C/D/E, TC-1..TC-4, HE-2-A FIGI tie-breaker, ED-1..ED-31 (H7.5), OD-12-shape (`PolicyBinding`), дефолт OD-1 (BLOCKED_EVALUATION, закреплён в `PolicyBinding.ambiguous_bar_status`).

**Не требуется для Stage F (в границах F0-спецификации)**: OD-7 partial close; время-выход G (блокирован до OD-2 mapping + OD-3); активация виртуального исполнения.

**Требуется owner decision ДО реализации Stage F**: F0-OD-A (точка и семантика вызова wiring), F0-OD-B (производитель CertifiedAcceptedEvent), F0-OD-C (режим исторического окна: пост-фактум vs инлайн-источник).

**Можно решить архитектурно (без торговой семантики)**: имена/пути новых файлов Stage F; структура parity-харнесса; порядок F1→F3; AST-границы новых модулей.

**Не решено, Stage F НЕ требует и не должно решать**: финальный OD-2 mapping (внедрение блокировано конструктором адаптера), OD-3 (носитель нейтрален по конструкции — `test_s24`), OD-7.

---

## 13. Test Architecture and Matrix (сводка; полная матрица — `HE_P16_STAGE_F0_TEST_MATRIX.md`)

Существующее покрытие (лично подтверждено прогоном, §4.6): ordering/no-lookahead/fail-closed delivery — `historical_engine` 553 + `runtime_orchestration` 85; HE-P16 контракты — `exit_contracts` 445 + `exit_glue` 85; исполнение — `virtual_execution` 312; VPM — 207; H.3 — 150; verification-харнессы — 1011. Пробелы, которые Stage F обязан закрыть новыми тестами: (1) интеграция носителя с реальным `RuntimeState.blocks` через сертифицированную ленту; (2) N-1-вызов `PositionContextWiring` в композиции; (3) пост-фактум parity-харнесс по категориям §8; (4) adversarial-сценарии точки композиции (двойной provisioning, вызов до acceptance, подмена отчёта между вызовами); (5) interrupted/repeated replay parity. 25 сценариев с входами/ожиданиями/путями и разделением unit/contract/integration/regression/adversarial — в `HE_P16_STAGE_F0_TEST_MATRIX.md`.

---

## 14. Proposed Stage F Breakdown (F0.9)

Монолитная интеграция одним изменением отклоняется: она потребовала бы одновременного изменения принятых файлов H.5/H.7.5/exit_glue без промежуточной проверки слоёв. Предлагается три этапа с независимыми stop gate'ами.

### F1 — Event certification + carrier integration (инфраструктура; композицию не трогает)
* **Содержание**: (а) адаптер `DispatchOutcome/RuntimeEvent → CertifiedAcceptedEvent`, вызываемый ТОЛЬКО после успешного `process_event` (место — по F0-OD-B); (б) интеграционный контур носителя: `build_initial` при открытии блока, `advance` на каждом accepted BAR_CLOSED, `persist` в `RuntimeState.blocks`, `restore` после снапшота — на уровне публичных API RuntimeState (прецедент Stage E S-23), БЕЗ production block executor'а; (в) тесты T-01..T-12 матрицы + обязательный parity-тест «лента сертификации == `DeliveryReport.events` (BAR_CLOSED, DELIVERED)».
* **Файлы**: только НОВЫЕ. Замечание по размещению: `exit_glue` невозможен — AST-границы Stage C/D запрещают импорт strategy_runtime/historical_engine; корректные кандидаты — новый модуль в `historical_engine/` (ему разрешено импортировать runtime_orchestration, а strategy_runtime-пакет импортируется им уже опосредованно через assembler) или новый нейтральный пакет; точное место фиксируется allowlist'ом F1 после F0-OD-B.
* **Зависимости**: F0-OD-B. **Stop gate**: полный regression ≥ 3612+36; новые тесты зелёные; allowlist соблюдён; защищённые файлы byte-identical.
* **Критерий приёмки**: два детерминированных прогона дают побитово одинаковую ленту сертификации; restore-parity на реальном RuntimeState; uncertified/чужая identity отказывают.

### F2 — Composition call sites (единственный этап с изменением существующего production-кода)
* **Содержание**: подключение `PositionContextWiring.provision` в N-1-точку per-event протокола и сборка wiring в `VirtualIntegrationBuilder`; передача конверта отдельным каналом; provenance в ledger. Минимальные диффы в `historical_engine/virtual_integration.py` и/или `virtual_execution/composition.py` (wrapper-вариант без изменения composition.py — выбрать после F0-OD-A).
* **Требует**: F0-OD-A + явное owner-разрешение на конкретные файлы (оба — принятые стадии; изменение только по allowlist с дифф-обоснованием, метод Stage E Correction 01 §7).
* **Критерий приёмки**: 3612+36 без регрессии; N-1-тесты T-13..T-18 зелёные; `BlockExecutionContext v1` byte-identical; AST-границы не нарушены; двойной provisioning/вызов после advance отказывают типизированно.

### F3 — Parity validation harness (пост-фактум, read-only поверх всего)
* **Содержание**: харнесс, доказывающий на завершённом прогоне категории parity 1-4, 6, 8(а), 9, 10 из DeliveryReport + layer journals + ledger + block state; adversarial-сценарии T-19..T-25; interrupted/repeated replay.
* **Файлы**: только новые (харнесс + тесты). Режим — пост-фактум (F0-OD-C вариант (a)), в рамках принятых контрактов.
* **Критерий приёмки**: два идентичных прогона → побитово идентичные parity-отчёты; все typed-refusal сценарии зелёные; харнесс не мутирует исследуемые объекты (AST-тест).

**Обоснование разбиения**: F1 изолирует сертификацию/носитель (новые файлы → нулевой риск регрессии); F2 — единственное точечное изменение живой композиции с отдельным gate; F3 — read-only валидатор, структурно не способный сломать продакшн. Каждый слой проверяется независимо; этапы соответствуют ациклическому порядку §17 спецификации (аналогично B→C→D→E).

---

## 15. Protected Files and Change Boundaries

### 15.1 Защищённые файлы (blob SHA зафиксированы этим аудитом; изменения — только по явному owner-allowlist этапа)

* **Stage D** (эталон `3ff3326` = HEAD): `exit_glue/historical_context_wiring.py` (`586ee824…`), `exit_glue/tests/test_historical_context_wiring.py` (`a8c0be84…`), `01_DOCUMENTATION/…/HE_P16_STAGE_D_CORRECTION_01_REPORT.md` (`da942f9a…`).
* **Stage E** (эталон HEAD): пять файлов §4.2 с SHA-256.
* **Stage B**: `exit_contracts/{__init__,versioning,errors,exit_result,exit_result_adapter}.py` + `test_exit_result.py`, `test_exit_result_adapter.py` (blob-идентичны с `c512967`); surface-pin корня пакета (ровно 8 модулей — `test_import_surface_no_stray_package_files`).
* **Stage C**: `exit_contracts/position_context.py`, `providers/**`, `exit_glue/position_context_wiring.py` + тесты (blob-идентичны с `46ce677`).
* **Вне HE-P16 (byte-identical подтверждено дифф-окнами)**: H.2 (`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/**`), H.3 (`strategy_runtime/**`, вкл. `BlockExecutionContext v1`), H.5 (`runtime_orchestration/**`), H.6 (`decision_engine/**` — Decision Engine/DecisionInput/DecisionResult), H.7.0-H.7.4 (`decision_stream/`, `signal_interpretation/`, `risk_gate/`, `audit_ledger/`, `execution_audit_glue/`), H.7.5 (`virtual_execution/**`), VPM (`virtual_position/**`), `historical_engine/**` (HE-1..HE-4, production_blocks), `durable_persistence/**`, `verification/**`, `candidate/**` (легаси, защищён).

### 15.2 Границы Stage F

* **Допустимые новые файлы** (предложение, финализируется allowlist'ом этапа): F1 — модуль сертификации + интеграционный контур носителя + тесты; F2 — минимальные диффы композиции (по F0-OD-A); F3 — parity-харнесс + тесты. Никаких файлов в корне `exit_contracts` (surface-pin Stage B); никаких дублей carrier в корне.
* **Запрещено всегда** (Часть 8 задания + ратификация §5): брокер/сеть/активация исполнения; изменение стратегии/порогов/фильтров; truthiness-маппинг; NO_POSITION≡NO_EXIT; PROTECTIVE→signal; partial close; OD-3-конвенции; reset/migration fallback; изменение DecisionInput/DecisionResult; удаление/ослабление проверок.

---

## 16. Risks and Blocking Issues

| # | Риск/блокер | Критичность | Обход | Доказательство |
|---|---|---|---|---|
| 1 | Нет санкционированной production-точки композиции для Stage C/D wiring | BLOCKER для F2; не блокирует F1/F3 | F0-OD-A + F2 | §5.3 (grep-отрицания) |
| 2 | Переход RuntimeEvent→CertifiedAcceptedEvent не существует | BLOCKER для carrier-интеграции; не блокирует остальное | F0-OD-B + F1 | §7 переход 7 |
| 3 | Stage D wiring работает только на ЗАВЕРШЁННОМ DeliveryReport — инлайн-окно невозможно без новой инфраструктуры | HIGH (дизайн-решение) | пост-фактум parity в F3; инлайн — F0-OD-C | `historical_context_wiring.py:314-330` (status=="DELIVERED", equality counts), `:311-370` |
| 4 | Production exit block executor'ов не существуют → end-to-end exit-семантика в Stage F недоказуема (и не требуется) | MEDIUM | parity-категория 7 — консервативный режим; exit-механика — будущие этапы G/H | §5.4 |
| 5 | O(N²) provenance-конвейера wiring на каждый вызов (кэш запрещён P-11) | MEDIUM (масштаб) | research-scale датасеты; не обходить без владельца | `historical_context_wiring.py:311-524` |
| 6 | candidate/tests collection error (pre-existing) + 9 env-failures при обходе | LOW (legacy, изолирован) | запуск из `candidate/`; не входит в зелёный протокол | §4.6 |
| 7 | H.3-интеграция Stage E проверена только на уровне RuntimeState, не RuntimeInstance-стенда | MEDIUM (документированное ограничение Stage E, отчёт §6.3) | F1 закрывает на том же уровне + делегирование instance.py:674/688 | Stage E report §6.3 |
| 8 | Целевые версии Python не зафиксированы конфигом (pytest-конфигов нет вовсе); валидировано на 3.11.6 (отчёт H2/H3) и 3.12.16 | LOW | фиксировать окружением; документировать | §4.6; `REGRESSION_REPORT_H2_H3_2026-11-30.txt` |

---

## 17. Acceptance Criteria (для будущих этапов Stage F)

1. Каждый этап имеет явный file allowlist; вне allowlist ни один tracked-файл не изменяется (метод SHA-256 манифеста, как Stage E Correction 01 §7).
2. Полный per-package regression ≥ 3612 passed + 36 skipped, 0 failed; candidate-набор — отдельно и не маскируется.
3. Ни один тест не удалён/ослаблен; skips документированы.
4. Все новые fail-closed пути покрыты typed-refusal тестами (матрица T-01..T-25).
5. `BlockExecutionContext v1`, Decision Engine, VPM lifecycle, Stage B-E файлы — byte-identical (либо в явном owner-allowlist F2 с дифф-обоснованием).
6. Parity-категории 1-4, 6, 8(а), 9, 10 доказаны автоматически; 5 — после F2; 7 — консервативный режим до OD-2 mapping.
7. Новые модули не импортируют запрещённые корни (AST-тесты по прецеденту exit_contracts/exit_glue).
8. Никаких wall-clock/случайности в новых provenance.
9. Stop gate после каждого этапа: поставка на независимый аудит владельца.

---

## 18. Exact Commands for Owner Verification

Выполнены лично из чистого read-only клона на HEAD `0c838fd` (без записи в репозиторий: `-B` не пишет .pyc; `-p no:cacheprovider` отключает кэш pytest):

```bash
git clone https://github.com/cristal-hub/Samsung-V4-CORE.git && cd Samsung-V4-CORE
git rev-parse HEAD                # ожидание: 0c838fdea5b931438c37a8ce10ba681a8a1d13f2
git status --short                # ожидание: пусто

# F0.2 целостность Stage D (blob-сравнение):
git ls-tree 3ff3326 -- exit_glue/historical_context_wiring.py exit_glue/tests/test_historical_context_wiring.py
git ls-tree HEAD   -- exit_glue/historical_context_wiring.py exit_glue/tests/test_historical_context_wiring.py
# ожидание: blob 586ee824… и a8c0be84… совпадают

# F0.2 целостность Stage E (SHA-256 против отчёта Correction 01 §7):
sha256sum exit_contracts/carriers/bar_progression.py exit_contracts/carriers/__init__.py \
          exit_contracts/tests/test_bar_progression.py exit_contracts/state_document.py \
          exit_contracts/tests/test_state_document.py
# ожидание: b955e9af…, 38dd4aed…, 17aaee3b…, 59a35434…, 4370e765…

# Окно изменений с принятой recovery-базовой точки:
git diff --name-only 523d999..HEAD | grep -v REGRESSION_LOGS
# ожидание: ровно 3 файла Stage E allowlist + 6 файлов HE_P16_STAGE_E_CORRECTION_01_*

# Regression (per-package, из корня; суммарно ~110 c):
for p in exit_contracts/tests exit_glue/tests runtime_orchestration/tests virtual_execution/tests \
         virtual_position/tests decision_engine/tests decision_stream/tests signal_interpretation/tests \
         risk_gate/tests audit_ledger/tests execution_audit_glue/tests historical_engine/tests \
         Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests \
         Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests \
         verification/h7_5_gate2_pre/tests verification/h7_6_r2 verification/h7_6_r3 verification/h7_6_r4 \
         verification/h7_6_r5 verification/h7_6_r6 verification/h7_6_r7 verification/h7_6_r8; do
  python3 -B -m pytest "$p" -q --no-header -p no:cacheprovider
done
# ожидание суммарно: 3612 passed, 36 skipped, 0 failed

# Pre-existing candidate collection error (документируется; НЕ регрессия):
python3 -B -m pytest candidate/tests -q --no-header -p no:cacheprovider
# ожидание: ModuleNotFoundError: No module named 'main' (candidate/conftest.py:174)

# (Опционально) legacy candidate из его каталога (нужен pandas; заглушки ставит conftest):
cd candidate && python3 -B -m pytest tests -q --no-header -p no:cacheprovider && cd ..
# наблюдение этого аудита: 9 failed, 549 passed, 35 skipped (pandas 2.2.3; pandas_ta_classic-заглушка без adx)
```

Не выполнено / не входило: перезапуск исторических baseline-коммитов (Stage B/D цифры — отчётные GLM); установка полного `candidate/requirements.txt` (тяжёлые брокерские SDK в аудиторскую среду не требовались); merged pytest-сессия (запрещена протоколом репозитория).

---

## 19. Final Recommendation

**Готовность: ДА — с условиями.** На HEAD `0c838fd` репозиторий архитектурно цел; Stage B–E верифицированы бит-в-бит; regression 3612+36 подтверждён независимо. Ядро исторического контура корректно, fail-closed и полно по no-lookahead на всех существующих слоях.

**Что конкретно мешает начать реализацию немедленно** (обе причины организационные, не кодовые):
1. Не выбрана и не санкционирована точка вызова wiring в композиции (F0-OD-A) — без неё любое подключение было бы самовольным изменением принятых файлов H.5/H.7.5.
2. Не определён производитель `CertifiedAcceptedEvent` (F0-OD-B) — граница доверия Stage E заявлена, но не закреплена кодом.

**Рекомендуемый следующий шаг**: владелец подтверждает F0-OD-A/B/C (реестр решений прилагается), затем — поставка F1 (только новые файлы: сертификация события + интеграция носителя через RuntimeState.blocks; полный allowlist; stop gate). F2/F3 — после приёмки F1, в указанном порядке. Никакой торговой семантики, активации исполнения и решений OD-3 в этих этапах нет и быть не должно.

---

## Приложение A. Чек-лист Части 11 задания

* **Фактический HEAD**: `0c838fdea5b931438c37a8ce10ba681a8a1d13f2` (совпал с ожидаемым; зафиксирован).
* **Проверки, выполненные лично**: клонирование; `git status/log/rev-parse`; blob-SHA сравнения против 4 принятых коммитов (b860a59/2661431/a6e7a7a/c512967 — Stage B; 1c66a53/46ce677 — Stage C; 488bea9/3ff3326/523d999 — Stage D/recovery; 0c838fd — Stage E); sha256sum 5 файлов Stage E + 3 файлов Stage D и сверка с принятыми отчётами; diff-окна 3ff3326→523d999→HEAD; grep-отрицания интеграции (импорты exit_*, вызовы provision/advance/adapt, EXECUTION_DISABLED, broker-токены); чтение ключевых файлов (оба wiring, carrier-шапка, adapter, state_document diff, отчёты Stage D/E, ратификация OD-2/2b/10, спецификация §16.2/§18.4); полный per-package regression 22 набора; воспроизведение candidate collection error + обход с фиксацией 9 failures.
* **Результаты из прежних отчётов (не воспроизводились)**: Stage B «2333 passed + 1 skipped»; Stage D «3521 passed + 36 skipped»; среда Windows из `REGRESSION_REPORT_H2_H3_2026-11-30.txt`.
* **Тесты, которые не удалось/не требовалось выполнить**: candidate/tests из корня (pre-existing collection error — задокументирован дословно); исторические baseline-прогоны; candidate с полными зависимостями requirements.txt.
* **Блокеры**: только организационные (F0-OD-A/B/C); технических блокеров для начала F1 нет.
* **Рекомендуемый следующий шаг**: F0-OD-A/B/C → F1 (§14, §19).
* **Подтверждение**: production-код не изменялся — рабочее дерево клона чистое на всём протяжении аудита (финальный `git status`: 0 modified, 0 untracked); все проверки read-only; коммиты/push/PR не выполнялись.
