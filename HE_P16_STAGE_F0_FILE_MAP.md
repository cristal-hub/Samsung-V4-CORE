# HE-P16 — STAGE F0 FILE MAP
# Карта файлов репозитория Samsung-V4-CORE @ HEAD `0c838fdea5b931438c37a8ce10ba681a8a1d13f2`

**Статусы:**
* `PROTECTED-STAGE-X` — файл принятой стадии Stage X (blob SHA зафиксирован аудитом F0); изменение — только по явному owner-allowlist нового этапа с дифф-обоснованием (метод Stage E Correction 01 §7).
* `STABLE` — файл принятой стадии вне HE-P16 (H.2/H.3/H.5/H.6/H.7.x/HE-1..4); byte-identical подтверждено дифф-окнами `3ff3326..HEAD` и `523d999..HEAD`.
* `CANDIDATE-F` — существующий файл, в который Stage F МОЖЕТ потребовать изменения (только по owner-allowlist; критичность указана).
* `NEW-F` — ожидаемое место НОВЫХ файлов Stage F (предложение, финализируется allowlist'ом этапа).
* `LEGACY` — `candidate/` (легаси-стек, защищён, с движком не связан).

Колонка «Менять в будущих этапах?» — «нет» (без явного owner-allowlist), «только F2» и т.п.

---

## 1. exit_contracts (Stage B/C/D/E — TC-контракты)

| Файл | Назначение | Связанные компоненты | Статус | Менять? | Почему |
|---|---|---|---|---|---|
| `exit_contracts/__init__.py` | Публичная поверхность Stage B (surface-pin: ровно 8 модулей корня — `test_import_surface_no_stray_package_files`) | все TC | PROTECTED-STAGE-B (blob = `c512967`) | нет | Stage B pin; новый файл в корне сломает pin |
| `exit_contracts/errors.py` | Словарь ошибок exit-контрактов | все | PROTECTED-STAGE-B | нет | принят Stage B, blob-идентичен |
| `exit_contracts/versioning.py` | Версии контрактов; `MAPPING_TABLE_VERSION_UNRATIFIED` = `exit_bool_mapping_v0_empty` | adapter, carrier | PROTECTED-STAGE-B | нет | OD-2: маппинг не ратифицирован |
| `exit_contracts/exit_result.py` | ExitResult envelope (TC-4/OD-2): EvaluationStatus, TradingOutcome, EventBinding, self-hash | adapter | PROTECTED-STAGE-B | нет | OD-2 Variant B |
| `exit_contracts/exit_result_adapter.py` | `MappingRules` (защитная копия + `MappingProxyType`, :225), `PolicyBinding` (запрет EVALUATED, :271-275), `ExitResultAdapter.adapt` (fail-closed, пустая таблица обязательна до ратификации, :299-307) | ExitResult | PROTECTED-STAGE-B | нет | OD-2 §2.2: mapping — отдельное owner-решение; внедрение блокировано конструктором |
| `exit_contracts/state_document.py` | TC-3 StateDocument: строгий порядок version→identity→schema; Stage E добавил `persist()`/`load()` (:336-374) | carrier, H.3 block state | PROTECTED-STAGE-E (= Stage B + санкционированное расширение E01 на `523d999`) | нет | TC-3 + OD-10; byte-identical с `523d999` |
| `exit_contracts/position_context.py` | TC-1 PositionContext (OD-2b): immutable, self-verifying, 6-компонентный якорь, `verify_fresh` exact equality | provider C, wiring C | PROTECTED-STAGE-C (blob = `46ce677`) | нет | OD-2b |
| `exit_contracts/historical_context.py` | TC-2 HistoricalContext: `ClosedBarRecord`, `BoundEvent`, lookahead-отказ (`bar(offset>=0)` → `HistoricalContextLookaheadError`, :321-346), строгий порядок oldest→newest | provider D, wiring D | PROTECTED-STAGE-B | нет | no-lookahead контракт |
| `exit_contracts/providers/__init__.py` | Экспорт провайдеров | C/D | PROTECTED-STAGE-C | нет | — |
| `exit_contracts/providers/position_context_provider.py` | `PositionContextProvider.build_for_event` (:393/:455), `VirtualPositionReadFacade` ABC, `ProviderStatus` OPEN/FLAT/MISSING/INVALID, `ExpectedAnchor.pinned_from` | wiring C, VPM-чтения | PROTECTED-STAGE-C | нет | OD-2b |
| `exit_contracts/providers/historical_context_provider.py` | `HistoricalContextProvider.build_for_event` (:392-505), `BarWindowSource` ABC (:183-206), фильтр `sequence < bound` (:452-459), REASON_* словари | wiring D, TC-2 | PROTECTED-STAGE-D | нет | no-lookahead/accepted-only |
| `exit_contracts/carriers/__init__.py` | Реэкспорт ровно 8 имён носителя | carrier | PROTECTED-STAGE-E (sha256 `38dd4aed…`) | нет | Stage E Correction 01 allowlist |
| `exit_contracts/carriers/bar_progression.py` | FR-1 носитель: `CertifiedAcceptedEvent`, `BarProgressionIdentity`, `BarProgressionState`, `BarProgressionCodec` (build_initial/advance/persist/restore); `bar_progression_state_v2`; идемпотентность FR-4; OD-3-нейтральность (`test_s24`) | StateDocument, будущий F1 | PROTECTED-STAGE-E (sha256 `b955e9af…`) | нет | Stage E Correction 01 |
| `exit_contracts/tests/*` (9 файлов + `hep16b_fixtures.py`, `conftest.py`) | Контрактные/AST/негативные тесты; `test_import_boundaries.py` включает проверку exit_glue (:616-628; изменён Stage C Correction 01 — санкционировано) | соответствующие модули | PROTECTED (blob = `46ce677`+Stage E allowlist) | нет | ослаблять проверки запрещено |

## 2. exit_glue (Stage C/D — provisioning glue)

| Файл | Назначение | Связанные компоненты | Статус | Менять? | Почему |
|---|---|---|---|---|---|
| `exit_glue/__init__.py` | Экспорт wiring | C/D | PROTECTED-STAGE-C | нет | — |
| `exit_glue/position_context_wiring.py` | Stage C: `VpmPositionReadFacade` (:113) поверх публичных VPM-чтений; `PositionContextWiring.provision` (:312/:331) — N-1-семантика, перекрёстные сверки (:374-388), class-B приём (:420-440); докстринг точки вызова (:35-41) | provider C, VPM, будущий F2 | PROTECTED-STAGE-C | нет (в F2 только ВЫЗЫВАЕТСЯ) | принято; граница импорта запрещает самоподключение |
| `exit_glue/historical_context_wiring.py` | Stage D: `HistoricalDatasetDeliveryWindowSource` (:205-547) — полный provenance-конвейер отчёта; `HistoricalContextWiring.provision` (:632-729); CORRECTION-01 `_verify_bound_event_authenticity` (:733-856) | provider D, TC-2, DeliveryReport | PROTECTED-STAGE-D (blob `586ee824…`) | нет (в F3 вызывается пост-фактум) | принят Stage D Correction 01; работает ТОЛЬКО на завершённом отчёте (:314-330) |
| `exit_glue/tests/*` (2 файла + conftest) | 85 тестов (62 Stage D adversarial A-J + 23 Stage C) | — | PROTECTED-STAGE-D/C | нет | — |

## 3. historical_engine (HE-1..HE-4 + композиция)

| Файл | Назначение | Связанные компоненты | Статус | Менять? | Почему |
|---|---|---|---|---|---|
| `historical_engine/data_source.py` | HE-1: CSV → `HistoricalDataset` (проверка без сортировки :954-970; is_complete :530-552; canonical sha256 :792) | driver | STABLE (HE-1) | нет | принятая стадия |
| `historical_engine/clock.py` | `SimulationClock` — монотонные часы без wall-clock (:119-152) | driver | STABLE | нет | no-lookahead |
| `historical_engine/event_driver.py` | HE-2: `HistoricalEventDriver` (:287), план (event_time, FIGI) (:438-447), fail-closed delivery (:620-657), `DeliveryReport` (:257-283) | sink, wiring D (пост-фактум) | STABLE | нет | принятая стадия |
| `historical_engine/results.py` | HE-4: `HistoricalRunResultsCollector` (:1001), `HistoricalRunSources` (:939-989), MetricValue-статусы | runner | STABLE | нет | — |
| `historical_engine/production_blocks/*.py` | Точка регистрации production-блоков (реальных исполнителей нет) | builder | STABLE | нет | Exit-блоки — будущие этапы G/H, не Stage F |
| `historical_engine/virtual_integration.py` | `VirtualIntegrationBuilder.build` (:496) — ЕДИНСТВЕННЫЙ полный composition root; `EXECUTION_DISABLED=True` (:160); sink (:851); runner (:926) | всё | STABLE | **CANDIDATE-F (только F2, по F0-OD-A)** | сборка wiring и интеграция сертификации требуют изменения именно здесь; иначе — без изменений |
| `historical_engine/tests/*` (21 файл, 553 passed) | Включая ordering/no-lookahead/fail-closed (см. TEST_MATRIX §существующее покрытие) | — | STABLE | нет | — |

## 4. runtime_orchestration (H.5)

| Файл | Назначение | Статус | Менять? | Почему |
|---|---|---|---|---|
| `assembler.py` | `RuntimeAssembler.assemble` (:173): выбор стратегии/профиля → паспорт → инстанс → RunSpec; start() запрещён (CORRECTION C-3) | STABLE | нет | принятая стадия |
| `lifecycle_controller.py` | `RuntimeLifecycleController.activate/reinitialize` (:83/:106) — единственное место активации | STABLE | нет | — |
| `event_loop.py` | `SequentialEventLoop.run` (:198), `deterministic_stream_merge` (:124-178) | STABLE | нет | T-1/T-2.1 порядок отказов |
| `dispatcher.py` | `EventDispatcher.dispatch` (:150): ACTIVE-гейт, AmbiguousDispatchError, единственная точка `process_event` (:206) | STABLE | нет | — |
| `bar_source.py` | `InMemoryBarSource` (:76), `_make_event_id` (:197-212), sequence 1..N | STABLE | нет | — |
| `run_registry.py` | `RunSpecBuilder` (:192), `ExecutionRunRegistry` (:238, write-once) | STABLE | нет | — |
| `instrument_directory.py` | 1:1 (figi,ticker)↔instrument_id (:42) | STABLE | нет | — |
| `tests/*` (85 passed) | ordering/ambiguity/determinism | STABLE | нет | — |

## 5. Samsung_V4_STAGE_H3 (H.3 strategy_runtime)

| Файл | Назначение | Статус | Менять? | Почему |
|---|---|---|---|---|
| `strategy_runtime/identity.py` | `RuntimeInstanceIdentity` (8 полей, :91-107) | STABLE | нет | — |
| `strategy_runtime/events.py` | `RuntimeEvent` (9 полей), BAR_CLOSED payload {:bar} (:88-100) | STABLE | нет | — |
| `strategy_runtime/state.py` | `RuntimeState` (9 полей), `with_committed_event` (:180), `with_reset` (:221), `integrity_check` (:248), snapshot envelope (:356-374) | STABLE | нет | OD-10 базис |
| `strategy_runtime/instance.py` | `RuntimeInstance.process_event` (:395; проверки :414-471; коммит state_version+1 :504), `_execute_blocks` (:601-670), snapshot/restore (:674/:688) | STABLE | нет | F1 использует публичные API, не меняет |
| `strategy_runtime/persistence.py` | `SnapshotStore` (write-once, strict load, :48-110) | STABLE | нет | — |
| `strategy_runtime/blocks.py` | `BlockExecutionContext v1` (5 полей, :61-69), `BlockExecutor`, `ExecutiveBlockRegistry` | STABLE | **НИКОГДА (OD-2b)** | v1 не изменяется по ратификации |
| `strategy_runtime/manager.py`, `lifecycle.py` | `RuntimeManager` (:68/:80), lifecycle (:89-161) | STABLE | нет | — |
| `tests/*` (150 passed) | — | STABLE | нет | — |

## 6. decision_engine / decision_stream / signal_interpretation / risk_gate (H.6/H.7.0/H.7.1/H.7.2.5)

| Файл | Назначение | Статус | Менять? | Почему |
|---|---|---|---|---|
| `decision_engine/decision_engine.py` | `DecisionEngine.decide` (:428); exit-оценка стратегии через внутренний `ExitLogicEvaluator` (:520-524) | STABLE | **НИКОГДА (Часть 8 задания)** | Decision Engine/DecisionInput/DecisionResult защищены |
| `decision_engine/decision_input.py` | `DecisionInputAdapter.align/build_input` (:142/:192) — state_version_after ТОЛЬКО из DispatchOutcome (:230-231) | STABLE | нет | — |
| `decision_stream/reader.py` | `DecisionStreamReader.consume`; ResetNotice (:963-964) | STABLE | нет | — |
| `signal_interpretation/interpreter.py` | `SignalInterpreter.interpret` (:208) | STABLE | нет | — |
| `risk_gate/gate.py` | `RiskGate.check` (:294), `_exit_verdict` (:497) | STABLE | нет | — |
| tests (180/62/53/93 passed) | — | STABLE | нет | — |

## 7. virtual_position (VPM, H.7.3.1)

| Файл | Назначение | Статус | Менять? | Почему |
|---|---|---|---|---|
| `manager.py` | `VirtualPositionManager`: advance (:458, PD-20), apply (:594), on_reset (:1134), recover (:1341), position_view (:1755), portfolio_view (:1784), confirmed/applied_watermark (:1735/:1741), state_snapshot (:1837) | STABLE | нет | VPM — единственный владелец lifecycle (OD-2b); wiring C читает только публичные API |
| `views.py` | `build_position_view` (:43), freshness (:80), `evaluate_mark` (:99) | STABLE | нет | — |
| `journal.py` | `PositionJournal`: verify_record (:161), verify_digest (:174), verify_continuity (:186), restore_records (:201, только пустой журнал) | STABLE | нет | OD-10 |
| `model.py`, `state_machine.py`, `policy.py`, `canonical.py`, `pricing.py`, `dictionaries.py`, `errors.py` | Контракты/FSM/политики | STABLE | нет | — |
| `__init__.py` | 79 экспортов; bootstrap H.2/H.3; запрет импорта strategy_runtime (:29-31) | STABLE | нет | — |
| `tests/*` (207 passed) | — | STABLE | нет | — |

## 8. virtual_execution (H.7.5) + audit

| Файл | Назначение | Статус | Менять? | Почему |
|---|---|---|---|---|
| `composition.py` | `ExecutionCompositionRoot` (:269), `_walk_event` (:471-528) — канонический per-event протокол; fill-путь (:597-632); advance (:785-795); `_halt` (:1086); `RecoverySession` (:1284); `VpmPositionStateSource` (:99-267) | STABLE | **CANDIDATE-F (только F2, по F0-OD-A; wrapper-вариант предпочтителен)** | N-1-точка вызова PositionContextWiring находится здесь; любое изменение — по явному allowlist |
| `engine.py` | `ExecutionEngine`; `PositionStateSource` протокол (:91-124, ED-21); `fill_outstanding_orders` (:1185); `process_allowed_decision` (:469) | STABLE | нет | — |
| `models.py`, `lifecycle.py`, `pricing.py`, `validation.py`, `journal.py`, `identity.py`, `dictionaries.py`, `errors.py` | VirtualOrder/VirtualFill/AuditRecord-механика; qualification (:139-156) | STABLE | нет | — |
| `tests/*` (312 passed; `stack.py` — «НЕ production-код») | — | STABLE | нет | — |
| `audit_ledger/*` (H.7.4) | `AuditLedger`, `RunIdentity` (AL-1, 12 полей), reconcile | STABLE | нет | — |
| `execution_audit_glue/coordinator.py` | Watermark после RECONCILED (:250-373) | STABLE | нет | — |

## 9. Прочее ядро

| Файл/пакет | Назначение | Статус | Менять? | Почему |
|---|---|---|---|---|
| `durable_persistence/**` | flush/recovery платформа | STABLE | нет | Stage F не требует |
| `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/**` | H.2 (определения/профили/паспорта/selection) | STABLE | нет | — |
| `verification/h7_5_gate2_pre/**`, `verification/h7_6_r2..r8/**` | TOBL-эквивалентность, crash-matrix, recovery | STABLE | нет | — |
| `historical_engine/tests/test_hep15_contract_architecture.py` | Архитектурные contract-симуляции (в т.ч. T4/T5 прогрессии — собственная симуляция, не настоящий класс) | STABLE | нет | — |

## 10. Документация (не код; менять не требуется)

| Файл | Роль |
|---|---|
| `01_DOCUMENTATION/…/HE_P16_IMPLEMENTATION_SPECIFICATION.md` | Норматив: §15.2/§15.3 зависимости, §16.2 row-allowlist'ы B/C/D/E(/F), §17 порядок, §18 тест-архитектура (HC-P-1..8 :1053), §19 инварианты I-1…I-20, §21 gates |
| `01_DOCUMENTATION/…/HE_P16_OWNER_DECISION_RATIFICATION_OD2_OD2B_OD10.md` | Ратификация OD-2/2b/OD-10 (ACCEPTED, 2026-12-13) |
| `01_DOCUMENTATION/…/HE_P16_STAGE_{B,C,D,E}_*_REPORT.md` + `HE_P16_STAGE_E_CORRECTION_01_EVIDENCE/**` | Принятые отчёты поставок и evidence (SHA-манифесты, логи) |
| `HE_P16_STAGE_D_CORRECTION_01_REPORT.md` | PROTECTED-STAGE-D (blob `da942f9a…`) |
| `IMPLEMENTATION_CHANGELOG.md`, `README_CORE_BASELINE.md`, `REGRESSION_REPORT_H2_H3_2026-11-30.txt` | История/базовый регресс (Windows 3.11.6; 397+1 skipped-набор) |

## 11. candidate/ (LEGACY — не трогать)

| Файл | Примечание |
|---|---|
| `candidate/main.py` | Entry `if __name__ == "__main__"` (:5732); импортирует только легаси-модули + брокерский SDK; НОЛЬ импортов движка |
| `candidate/conftest.py` | `_install_stubs()` (:65-172) → `import main` (:174) — источник pre-existing collection error при запуске из корня |
| `candidate/tests/*` | 9 файлов с top-level `import main`; при запуске из `candidate/` — 549 passed/35 skipped/9 failed (env: pandas_ta_classic-заглушка) |
| `candidate/requirements.txt` | pandas/t-tech/grpcio/telegram — только для легаси |

## 12. Ожидаемые НОВЫЕ файлы Stage F (NEW-F; финализируется allowlist'ом этапа)

| Путь (предложение) | Этап | Содержание |
|---|---|---|
| `historical_engine/event_certification.py` (имя может быть изменено owner'ом) | F1 | Адаптер `DispatchOutcome/RuntimeEvent → CertifiedAcceptedEvent` (по F0-OD-B); никакого состояния |
| `historical_engine/carrier_integration.py` (или в составе выше) | F1 | Контур носителя: build_initial/advance/persist/restore через публичные RuntimeState API; block_instance_id-владелец |
| `historical_engine/tests/test_event_certification.py`, `test_carrier_integration.py` | F1 | T-01..T-12 |
| диффы `historical_engine/virtual_integration.py` и/или `virtual_execution/composition.py` (только по F0-OD-A) | F2 | N-1-точка вызова `PositionContextWiring`; сборка wiring; отдельный канал конверта; provenance в ledger |
| `historical_engine/tests/test_composition_exit_wiring.py` | F2 | T-13..T-18 |
| `verification/he_p16_stage_f3/parity_harness.py` + `tests/` (пакет NEW-F; либо `historical_engine/parity/`) | F3 | Пост-фактум parity-харнесс (категории 1-4, 6, 8а, 9, 10) + adversarial T-19..T-25 |
| `01_DOCUMENTATION/…/HE_P16_STAGE_F*_REPORT.md` | каждый этап | Отчёт поставки + SHA-манифесты (метод Stage E) |

**Правило**: никакой новый файл не размещается в корне `exit_contracts` (surface-pin Stage B); никаких дублей carrier; ни один новый модуль не импортирует запрещённые корни (AST-тест обязателен для каждого нового пакета).
