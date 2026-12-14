# HE-P16 — STAGE D — HISTORICALCONTEXT PROVIDER — REPORT

**Task:** HE-P16 — Stage D — TASK D-01 — Deterministic accepted closed-bar window provider
**Deliverable:** `exit_contracts/providers/historical_context_provider.py` + dataset-window glue + тестовые матрицы + настоящий отчёт
**Режим проекта:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC EXECUTION ACTIVATION / STRATEGY LOGIC: UNCHANGED / NO THRESHOLD IS OPTIMIZED / NO FILTER IS INSTALLED

---

## 0. Обязательное заявление (ТЗ §14)

**Production composition call site не интегрирован. Stage D wiring остаётся standalone/testable component. Никакая часть Stage D не подключена к работающему runtime; integration в production composition root не выполнялась и прямо запрещена ТЗ (§9: «не интегрировать вызов в production composition root»; §16: No production composition integration).**

---

## 1. Baseline и фактический source snapshot

| Параметр | Значение |
| --- | --- |
| Репозиторий | `cristal-hub/Samsung-V4-CORE`, branch `main` |
| Требуемый baseline (ТЗ §1) | `46ce6771660d77f63b5d6cd1bef6d719cb8d3a40` |
| Фактический HEAD после `git fetch origin main` | `46ce6771660d77f63b5d6cd1bef6d719cb8d3a40` — **точное совпадение** |
| `git status` перед работой | чистый (0 изменений) |
| Source snapshot (git archive HEAD) | byte-exact; верифицирован против worktree: 1048/1048 tracked-файлов идентичны, 0 расхождений (метод `git archive HEAD` + побайтовое сравнение) |
| Окружение | Python 3.12.16, pytest 9.0.2, git 2.47.3, Linux 5.10.134 (`x86_64`) |
| Дата выполнения | 2026-12-14 |

Примечание к протоколу: ТЗ §13 использует `py -m pytest` (Windows-launcher). В среде выполнения (Linux) использован точный эквивалент `python3 -m pytest` (тот же модуль и аргументы; прецедент Stage B/Stage C отчётов).

Замечание о clone: локальный workdir был утерян при пересоздании среды выполнения; выполнен свежий `git clone` с GitHub, затем `git fetch origin main` и побайтовая верификация `git archive HEAD` против worktree. Старые snapshot/ZIP не использовались (ТЗ §1(4)).

## 2. Точный перечень файлов (allowlist; ТЗ §3)

Разрешено добавлять ровно 5 файлов — добавлено ровно 5:

| # | Файл | Статус | Строк | SHA-256 |
| --- | --- | --- | --- | --- |
| 1 | `exit_contracts/providers/historical_context_provider.py` | NEW | 605 | `7de69a7449739c524160c94e1c64f706c5005ca7624b3b5899b6ce88eeab0d3f` |
| 2 | `exit_contracts/tests/test_historical_context_provider.py` | NEW | 1054 | `74c45476a95d33c0753a1ad1c37d6d501ef06cb9f882c2d8a2d2301cffaa8d18` |
| 3 | `exit_glue/historical_context_wiring.py` | NEW | 819 | `1bd5f5f5668bbae8d299b83f1b5920ecafa01795a6cd7baa1531d93b67708ec7` |
| 4 | `exit_glue/tests/test_historical_context_wiring.py` | NEW | 1097 | `8db08485ebc5c3be301766cd677ef125b426ff2b8dcde1877c999e7d74652bd0` |
| 5 | `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/HE_P16_STAGE_D_HISTORICAL_CONTEXT_PROVIDER_REPORT.md` | NEW | — | новый (этот документ; hash зафиксирован в manifest'е поставки) |

**Изменённых существующих файлов: 0. Удалённых: 0.** Вне allowlist ничего не добавлено и не изменено (верификация — §9).

## 3. Архитектура provider / source / wiring (ТЗ §4, §6, §9)

### 3.1. Provider — `exit_contracts/providers/historical_context_provider.py`

Только stdlib + контракт TC-2 (`exit_contracts.historical_context`). Публичная поверхность (спецификация §15.2 row D):

- `HistoricalContextProvider(bar_window_source, request)` — read-only провайдер окна; конструируется НА КАЖДЫЙ вызов wiring'ом (P-11: никакого кэша конвертов); `build_for_event() -> HistoricalContextResult`;
- `BarWindowSource` (ABC) — узкий read-only интерфейс ЭТОГО модуля: единственный метод `read_accepted_records(*, instrument_id, stream_epoch) -> Tuple[Mapping, ...]` (кортеж принятых BAR_CLOSED записей одного потока в порядке доставки);
- `HistoricalWindowRequest` — явная identity (ТЗ §6): `runtime_instance_id`, `execution_run_id`, `instrument_id`, `stream_epoch`, `bound_event_id`, `bound_event_sequence`, `min_bars_required: Optional[int]`; строгая валидация (bool не int, пустые идентификаторы запрещены, никаких умолчаний);
- `HistoricalContextResult` — неизменяемый типизированный результат: `PROVISIONED` (конверт обязателен, reason=None) / `MISSING` (источник недоступен; никогда не подменяется пустым окном) / `INVALID` (данные противоречивы; fail-closed);
- `SourceReadError` — типизированный отказ источника с закрытым словарём причин (`SOURCE_UNAVAILABLE` / `SOURCE_PROVENANCE_INVALID` / `SOURCE_RECORDS_INVALID`), прецедент `FacadeReadError` Stage C;
- закрытый словарь причин результатов + публичные литералы контракта (`EVENT_TYPE_BAR_CLOSED = "BAR_CLOSED"`, `RECORD_FIELDS` — ровно 11 подтверждённых полей).

Правила окна (ТЗ §7, non-negotiable) — реализованы в `build_for_event()`:
1. только принятые `BAR_CLOSED` (event_type каждой записи проверяется; не-барная запись → typed refusal `RECORD_NOT_BAR_CLOSED`);
2. тот же `instrument_id` и тот же `stream_epoch` на каждой записи (`RECORD_IDENTITY_MISMATCH`);
3. только строго предшествующие: фильтр `record.sequence_number < request.bound_event_sequence` (строгое `<`; I-2);
4. текущий и будущие бары никогда не включаются (легитимное исключение префиксом, не отказ);
5. порядок oldest → newest как ПРИБЫЛ источник: строгое возрастание `sequence_number` по доставке; нарушение — `RECORD_ORDER_VIOLATION`, **никакой тихой сортировки**;
6. дубликаты запрещены: дубликат `event_id` и коллизия `sequence_number` → `RECORD_DUPLICATE` (I-6);
7. отсутствующие бары остаются отсутствующими: никаких интерполяций/заполнения/синтетики;
8. `sequence_number` — порядок СОБСТВЕННОГО BAR_CLOSED события, не номер бара (I-4);
9. конверт строит ТОЛЬКО `HistoricalContextFactory.build` TC-2 (хеш/валидация/статус `INSUFFICIENT_HISTORY` — фабрика; никакого второго хеша, никакой дублированной валидации);
10. детерминизм: одинаковый источник + одинаковый bound event + одинаковые identity/параметры → идентичный `historical_context_sha256` (нет часов/случая/глобального состояния/mutable cache);
11. `min_bars_required=None` — обязательный безопасный режим до OD-4 (собственного минимума у провайдера НЕТ; вырожденный порог 0/bool/float отклоняется структурно).

### 3.2. Source (glue) — `HistoricalDatasetDeliveryWindowSource` в `exit_glue/historical_context_wiring.py`

Реализация `BarWindowSource` РОВНО поверх публичных объектов HE-1/HE-2, **duck-typed** (классы HE-1/HE-2 не импортируются — прецедент `VpmPositionReadFacade` Stage C): потребляются только задокументированные публичные атрибуты (`dataset.manifest.dataset_sha256`, `dataset.manifest.instruments[]`, `dataset.bars(figi)`, `report.status/.dataset_sha256/.bindings/.execution_run_id/.stream_epoch/.prepared_event_count/.delivered_count/.events/.stop_error/.rejected_event_id/.rejected_reason_codes`, поля `DeliveryRecord`).

Acceptance provenance (ТЗ §5) выполняется НА КАЖДОЕ чтение (никакого кэша), конвейер:
1. `report.status == "DELIVERED"` — иначе typed refusal (`REPORT_NOT_DELIVERED`); окно из неполного отчёта не строится;
2. `report.dataset_sha256 == dataset.manifest.dataset_sha256` точно (`DATASET_SHA256_MISMATCH`);
3. отчёт одного `execution_run_id`/`stream_epoch`: wiring сверяет отчёт с явной identity запроса ДО провайдера (typed отказы `RUN_IDENTITY_MISMATCH`/`STREAM_EPOCH_MISMATCH`); источник сверяет `stream_epoch` каждой записи и запрошенную эпоху с отчётом;
4. согласованность счётчиков: `prepared_event_count == delivered_count == len(events)` (`DELIVERY_COUNT_MISMATCH`) + отсутствие артефактов остановки (`stop_error is None`, `rejected_event_id is None`, `rejected_reason_codes == ()`) при DELIVERED;
5. каждая запись — `BAR_CLOSED` (`RECORD_NOT_BAR_CLOSED`);
6. identity FIGI/ticker/instrument_id: привязки `report.bindings` формы `"figi|ticker|instrument_id"` защищённо парсятся, уникальны, разрешаются в manifest набора (figi+ticker; `BINDINGS_MALFORMED`/`AMBIGUOUS_INSTRUMENT`/`BINDING_DATASET_MISMATCH`); каждая запись сверяется со своей привязкой (`RECORD_BINDING_MISMATCH`);
7. OHLCV/event_time каждой записи ТОЧНО совпадают с соответствующим `HistoricalBar` набора (lookup по event_time; `MISSING_BAR`/`OHLCV_MISMATCH`/`DATASET_AMBIGUOUS_BAR`);
8. дубликаты/порядок на уровне отчёта: уникальность `event_id` глобально, строгое возрастание `sequence_number` per-instrument в порядке доставки (`DUPLICATE_EVENT`/`SEQUENCE_COLLISION`/`ORDER_VIOLATION`);
9. полнота per-instrument DELIVERED-отчёта: записей == `manifest.bar_count` (`INSTRUMENT_COUNT_MISMATCH`).

Выдача — кортеж fresh `MappingProxyType` записей ровно с 11 подтверждёнными полями `RECORD_FIELDS` (мутация выданной записи → TypeError; разделяемого мутируемого состояния нет).

### 3.3. Wiring — `HistoricalContextWiring`

- принимает явные identity/bound event (`provision(*, runtime_instance_id, execution_run_id, instrument_id, stream_epoch, bound_event_id, bound_event_sequence, min_bars_required)`);
- отказы ДО провайдера — typed exception `HistoricalContextProvisioningError` (закрытый словарь: `WIRING_SOURCE_STRUCTURE_INVALID`, `WIRING_IDENTITY_STRUCTURE_INVALID`, `WIRING_RUN_IDENTITY_MISMATCH`, `WIRING_STREAM_EPOCH_MISMATCH`; валидация identity переиспствует строгие правила `HistoricalWindowRequest`, никакого дублирования);
- после провайдера: защитная проверка инвариантов результата (`PROVIDER_RESULT_INVARIANT_VIOLATED`) и приёмка конверта (`CONTEXT_RECEPTION_FAILED`): точное равенство identity конверта против запроса (7 полей) + `recomputed_historical_context_sha256(context) == context.historical_context_sha256` (tamper detection; ATD-9; прецедент класса B Stage C);
- результат — `HistoricalProvisioningOutcome` (status/context/reason/provenance) + `HistoricalProvisioningProvenance` (детерминированный: identity запроса, параметры отчёта, статус провайдера, статус/хеш/границы конверта, typed reason; никаких часов/случая/environment — G-5);
- конверт идёт ОТДЕЛЬНЫМ каналом в outcome: **BlockExecutionContext v1 не импортируется и не упоминается** (AST-тест закрепляет);
- HistoricalContext НЕ смешивается с PositionContext: Stage C wiring (`position_context_wiring.py`) не тронут, отдельные модули/поверхности; `exit_glue/__init__.py` (ленивая поверхность Stage C) не изменялся — потребители импортируют `exit_glue.historical_context_wiring` по полному пути (прецедент `exit_contracts.providers.position_context_provider`).

## 4. Доказательство accepted-event provenance (ТЗ §5)

Ключевой факт [FACT, `historical_engine/event_driver.py`, `run()` шаг 4]: запись `DeliveryRecord` попадает в `DeliveryReport.events` ТОЛЬКО после подтверждённой успешной обработки события runtime (HE-2-A fail-closed: успешный возврат sink'а сам по себе НЕ доказательство — результат проверяется по штатным публичным контрактам `EventLoopResult`/`ExecutionEngineResult`; при отрицательном результате статус DELIVERED не выставляется).

Stage D НЕ считает `HistoricalDataset` автоматически доказательством приёмки: единственный путь к окну — успешный DELIVERED-отчёт, прошедший полный конвейер §3.2 (статус → hash набора → счётчики → BAR_CLOSED-only → identity/привязки → точная сверка каждой записи с HistoricalBar → дубликаты/порядок → полнота). Каждая ветка отказа — типизированный `SourceReadError` → `INVALID`/`MISSING` результат; «частичного окна» из неполного отчёта не существует (интеграционный тест `test_integration_eligibility_after_acceptance_only` — реальный STOPPED_DELIVERY_ERROR → INVALID).

Обращений к приватным полям runtime нет (проверено AST-allowlist'ами и рантайм-пробами: `historical_engine`, `strategy_runtime`, `runtime_orchestration`, `virtual_position` не импортируются ни провайдером, ни glue).

## 5. Доказательство отсутствия lookahead (ТЗ §7(3)-(5), §10)

Три структурных слоя (спецификация §9.2(9)):
1. **Данные**: источник отдаёт только записи успешного DELIVERED-отчёта — события, уже обработанные runtime (будущих событий в отчёте не существует);
2. **Provider**: фильтр строго `record.sequence_number < request.bound_event_sequence`; запись текущего события (`==`) и будущие (`>`) исключаются; тесты HC-P-6/HC-P-8 на обоих уровнях ([NEW-UNIT] `test_prov_hc_no_current_event_duplication`, `test_prov_hc_future_records_never_included`, `test_prov_hc_no_lookahead_invariant`; [INTEGRATION] `test_integration_no_current_event_duplication`, `test_integration_no_lookahead_invariant`);
3. **Фабрика TC-2**: `HistoricalContextFactory.build` повторно отклоняет `sequence >= bound` (`HistoricalContextLookaheadError`); доступ `bar(offset >= 0)` к конверту — typed lookahead-отказ (тестировано на реальном конверте из реального отчёта).

## 6. Тестовая матрица (ТЗ §10; спецификация §18.4)

Уровни (§18.8 — анти-конфляция): [NEW-UNIT] — замороженные fixture-источники + реальная фабрика TC-2 (53 теста, `exit_contracts/tests/test_historical_context_provider.py`); [INTEGRATION] — реальные HE-1/HE-2: `HistoricalDataSource` на временных CSV, `InstrumentDirectory`, `SimulationClock`, `HistoricalEventDriver` → настоящий `DeliveryReport` (24 теста, `exit_glue/tests/test_historical_context_wiring.py`); [CONTRACT-SIM] — duck-typed симуляции формы для adversarial-ветвей provenance (17 тестов, явно помечены, за production-интеграцию не выдаются); AST/рантайм — границы импорта (14 тестов).

| ТЗ §10 / §18.4 пункт | Тесты (примеры) | Уровень |
| --- | --- | --- |
| HC-P-1 Window из accepted dataset/report | `test_prov_hc_window_from_dataset`; `test_integration_window_from_dataset`; `test_integration_served_window_matches_accepted_stream`; `test_integration_multi_instrument_isolated_windows` | NEW-UNIT + INTEGRATION |
| HC-P-2 Eligibility только после подтверждённой приёмки | `test_prov_hc_eligibility_after_acceptance_only`, `test_prov_hc_unavailable_source_is_missing_not_empty_window`, `test_prov_hc_non_bar_closed_record_refused`; `test_integration_eligibility_after_acceptance_only` (реальный STOPPED_DELIVERY_ERROR) | NEW-UNIT + INTEGRATION |
| HC-P-3 Strict ordering | `test_prov_hc_ordering_strict`, `test_prov_hc_ordering_strict_equal_sequence_collision`, `test_prov_hc_duplicate_event_id_refused`, `test_prov_hc_duplicate_never_counted_twice_in_window`; sim: `test_contract_sim_order_violation`, `test_contract_sim_sequence_collision`, `test_contract_sim_duplicate_event` | NEW-UNIT + CONTRACT-SIM |
| HC-P-4 min_bars_required=None до OD-4 | `test_prov_hc_min_bars_none_until_od4`, `test_prov_hc_min_bars_passed_through_unchanged`, `test_prov_hc_min_bars_zero_and_negative_refused`, `test_prov_hc_min_bars_wrong_types_refused`; `test_integration_min_bars_none_default_safe_mode` | NEW-UNIT + INTEGRATION |
| HC-P-5 Typed insufficient history | `test_prov_hc_insufficient_history_typed` (+`require_complete`→DATA_INSUFFICIENT), `test_prov_hc_insufficient_empty_window_with_threshold`, `test_prov_hc_insufficient_never_becomes_signal`; `test_integration_insufficient_history_typed` | NEW-UNIT + INTEGRATION |
| HC-P-6 Current-event exclusion | `test_prov_hc_no_current_event_duplication`, `test_prov_hc_future_records_never_included`; `test_integration_no_current_event_duplication` | NEW-UNIT + INTEGRATION |
| HC-P-7 Deterministic replay / identical hash | `test_prov_hc_deterministic_replay`, `test_prov_hc_repeated_call_identical_output`, `test_prov_hc_different_identity_different_hash`, `test_prov_hc_no_clock_no_random_in_envelope`; `test_integration_deterministic_replay` (два реальных прогона), `test_integration_provenance_deterministic` | NEW-UNIT + INTEGRATION |
| HC-P-8 No-lookahead | `test_prov_hc_no_lookahead_invariant` (3 слоя); `test_integration_no_lookahead_invariant` | NEW-UNIT + INTEGRATION |
| wrong dataset hash | `test_integration_wrong_dataset_sha256_invalid` + sim `DATASET_SHA256_MISMATCH`-ветвь | INTEGRATION |
| incomplete/failed DeliveryReport | `test_integration_eligibility_after_acceptance_only`; `test_contract_sim_report_not_delivered`, `test_contract_sim_delivery_count_mismatch`, `test_contract_sim_stop_artifacts_present`, `test_contract_sim_instrument_count_mismatch` | INTEGRATION + CONTRACT-SIM |
| wrong execution_run_id / wrong stream_epoch | `test_integration_wrong_execution_run_id_typed_refusal`, `test_integration_wrong_stream_epoch_typed_refusal` | INTEGRATION |
| wrong instrument / wrong stream_epoch (records) | `test_integration_wrong_instrument_invalid`, `test_prov_hc_wrong_instrument_identity_in_request`; `test_prov_hc_wrong_instrument_record_refused`, `test_prov_hc_wrong_stream_epoch_record_refused`; sim `RECORD_EPOCH_MISMATCH` | NEW-UNIT + INTEGRATION + CONTRACT-SIM |
| non-BAR_CLOSED record | `test_prov_hc_non_bar_closed_record_refused`; `test_contract_sim_record_not_bar_closed` | NEW-UNIT + CONTRACT-SIM |
| duplicate event / sequence collision | см. HC-P-3 | NEW-UNIT + CONTRACT-SIM |
| missing bar | `test_contract_sim_missing_bar`; `test_contract_sim_timestamp_mismatch` | CONTRACT-SIM |
| empty prior window | `test_prov_hc_empty_prior_window`, `test_prov_hc_insufficient_empty_window_with_threshold`; `test_integration_min_bars_none_until_od4` (seq=1 → пустое окно COMPLETE) | NEW-UNIT + INTEGRATION |
| malformed OHLCV / timestamp | `test_prov_hc_malformed_ohlcv_refused`, `test_prov_hc_malformed_event_time_refused`, `test_prov_hc_missing_field_refused`; `test_contract_sim_ohlcv_mismatch` | NEW-UNIT + CONTRACT-SIM |
| source mutation after construction / dict-list mutation | `test_prov_hc_source_dict_mutation_does_not_leak`, `test_prov_hc_no_caching_fresh_read_each_call`, `test_prov_hc_source_mutation_never_mutates_envelope`, `test_prov_hc_source_records_not_tuple_refused`, `test_prov_hc_source_non_mapping_record_refused`; `test_contract_sim_served_mapping_is_immutable` | NEW-UNIT + CONTRACT-SIM |
| repeated call identical | `test_prov_hc_repeated_call_identical_output`, `test_prov_hc_no_caching_fresh_read_each_call`; `test_contract_sim_repeated_provision_identical` | NEW-UNIT + CONTRACT-SIM |
| unknown/malformed source fails closed | `test_prov_hc_unknown_source_fails_closed`, `test_prov_hc_malformed_request_fails_closed`, `test_prov_hc_result_invariants_pinned`, `test_prov_hc_unexpected_source_exception_not_masked`; `test_contract_sim_malformed_source_structure`, `test_contract_sim_report_identity_fields_validated`, `test_contract_sim_unexpected_dataset_read_failure` | NEW-UNIT + CONTRACT-SIM |
| no filesystem/network access | `test_prov_hc_p12d_no_filesystem_network_calls`, `test_wiring_ast_no_broker_network_io` (AST: ни open/Path/urlopen/getenv, ни запрещённых импортов) | AST |
| import allowlist + acyclicity | `test_prov_hc_p12_provider_imports_contract_only`, `test_prov_hc_p12b_no_forbidden_roots`, `test_prov_hc_p12c_no_broker_network_tokens`, `test_prov_hc_p12e_no_clock_no_random_imports`, `test_prov_hc_p12f_source_surface_readonly`, `test_prov_hc_p12g_no_runtime_event_creation`, `test_prov_hc_p12h_stage_d_graph_acyclic_no_upward_edges`, `test_prov_hc_p12i_runtime_fresh_import_direction`, `test_prov_hc_p12j_no_pycache_side_effects`; `test_wiring_ast_import_allowlist`, `test_wiring_ast_no_forbidden_roots`, `test_wiring_ast_no_clock_no_random_no_bec`, `test_wiring_ast_stage_d_graph_acyclic`, `test_wiring_runtime_fresh_import_direction` | AST + рантайм-проба |
| I-4 sequence ≠ bar counter | `test_prov_hc_sequence_number_is_event_order_not_bar_counter` | NEW-UNIT |
| консистентность литерала BAR_CLOSED | `test_integration_event_type_literal_consistency` (против реального `RuntimeEventType.BAR_CLOSED.value`) | INTEGRATION |
| BlockExecutionContext v1 / Stage C не затронуты | `test_wiring_ast_no_clock_no_random_no_bec` (идентификатор отсутствует); `test_integration_stage_c_surface_untouched`; `test_integration_outcome_frozen_separate_channel` | INTEGRATION + AST |

Итого новых тестов: **101** (53 provider + 48 wiring); полный прогон — §7.

## 7. Команды тестирования и полная регрессия (ТЗ §13)

Команды (ТЗ §13; `py -m pytest` → `python3 -m pytest`, эквивалент; форма протокола: `python3 -B -m pytest <target> -q --no-header -p no:cacheprovider`):

| # | Команда | Результат |
| --- | --- | --- |
| 1 | `python3 -B -m pytest exit_contracts/tests/test_historical_context_provider.py -q --no-header -p no:cacheprovider` | **53 passed**, exit 0 |
| 2 | `python3 -B -m pytest exit_glue/tests/test_historical_context_wiring.py -q --no-header -p no:cacheprovider` | **48 passed**, exit 0 |
| 3 | `python3 -B -m pytest exit_contracts/tests exit_glue/tests -q --no-header -p no:cacheprovider` | **425 passed** (301+53 и 23+48 — согласовано с базой Correction 01), exit 0 |
| 4 | Полная per-package регрессия — 15 пакетов РАЗДЕЛЬНО (протокол Stage B §14.3/Correction 01 §6: merged sessions падают на conftest-коллизиях) | см. ниже, **2519 passed + 1 skipped**, все exit 0 |

| # | Пакет | Результат | exit |
| --- | --- | --- | --- |
| 1 | `exit_contracts/tests` | **354 passed** (базовые 301 + 53 Stage D) | 0 |
| 2 | `exit_glue/tests` | **71 passed** (базовые 23 + 48 Stage D) | 0 |
| 3 | `historical_engine/tests/test_hep15_contract_architecture.py` | 41 passed | 0 |
| 4 | `historical_engine/tests` | 553 passed | 0 |
| 5 | `decision_engine/tests` | 180 passed | 0 |
| 6 | `decision_stream/tests` | 62 passed | 0 |
| 7 | `signal_interpretation/tests` | 53 passed | 0 |
| 8 | `risk_gate/tests` | 93 passed | 0 |
| 9 | `virtual_position/tests` | 207 passed | 0 |
| 10 | `virtual_execution/tests` | 312 passed | 0 |
| 11 | `audit_ledger/tests` | 145 passed | 0 |
| 12 | `execution_audit_glue/tests` | 54 passed, 3 warnings | 0 |
| 13 | `runtime_orchestration/tests` | 85 passed | 0 |
| 14 | `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests` | 159 passed, 1 skipped | 0 |
| 15 | `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests` | 150 passed | 0 |

**Итого: 2519 passed + 1 skipped, 0 failed, 0 errors.** Дельта к принятой базе Correction 01 (2418 passed + 1 skipped): +101 — ровно новые Stage D тесты (53+48); счётчики всех защищённых пакетов идентичны базе. Все защищённые regression suites (включая Stage B contract tests, Stage C provider/wiring tests, import-boundary tests, HE-1/HE-2 suites) — green; fail-closed поведение, immutable context, anchor identity, FLAT/OPEN/MISSING/INVALID, отсутствие доступа к VPM internals и циклических импортов — подтверждены существующими матрицами без единого регресса.

## 8. Границы импорта (ТЗ §11) — доказательства

- **Provider** (`exit_contracts/providers/historical_context_provider.py`): AST-allowlist — только `__future__, abc, enum, dataclasses, typing` + `exit_contracts.historical_context`; никаких H.2-импортов у провайдера не нужно (хеширование — фабрика TC-2); запрещённые корни (decision_engine, decision_stream, signal_interpretation, risk_gate, virtual_execution, execution_audit_glue, strategy_runtime, virtual_position, runtime_orchestration, historical_engine, exit_glue, candidate/*, broker/network, IO/часы/случайность) — не импортируются (defense in depth поверх allowlist); поверхность источника read-only (единственный вызов `read_accepted_records`); RuntimeEvent не создаётся (AST по идентификаторам).
- **Glue** (`exit_glue/historical_context_wiring.py`): AST-allowlist — только `__future__, dataclasses, types, typing` + `exit_contracts.historical_context` + `exit_contracts.providers.historical_context_provider`; `historical_engine`/`strategy_runtime`/`runtime_orchestration`/`virtual_position` не импортируются вовсе (объекты потребляются duck-typed); BlockExecutionContext не упоминается.
- **Граф ацикличен и направлен строго вниз**: glue → provider → TC-2 → {errors, versioning}; провайдер не импортирует `exit_glue` и Stage C provider (тесты `test_prov_hc_p12h_*`, `test_wiring_ast_stage_d_graph_acyclic`).
- **Рантайм-пробы в чистых интерпретаторах (subprocess)**: (а) `import exit_contracts.providers.historical_context_provider` — тяжёлые пакеты (`historical_engine`, `strategy_runtime`, `virtual_position`, `decision_engine`, `runtime_orchestration`, `virtual_execution`, `exit_glue`) НЕ попадают в `sys.modules`, корневой namespace Stage B не мутируется; (б) `import exit_glue.historical_context_wiring` — те же пакеты отсутствуют в `sys.modules` (duck-typed границы доказаны импортом), `STAGE_D_WIRING_RUNTIME_BOUNDARY_OK`.
- Существующие защищённые import-boundary тесты Stage B/C (`test_import_boundaries.py`) не изменялись и проходят в составе пакета 1 (354 passed): Stage D-фасады не просачиваются в корневой export surface `exit_contracts` и в `providers.__all__` (Stage C) — `test_import_surface_no_provider_facades`, `test_stage_c_provider_package_import_boundary` green без изменений.

## 9. SHA-256 scope verification (ТЗ §12)

Метод (прецедент Stage B/C): `git archive HEAD` → побайтовое извлечение → SHA-256 каждого tracked-файла → сравнение с worktree (кириллические имена — с `core.quotepath=false`; 1048 файлов).

- **Pre-work**: 1048/1048 файлов идентичны архиву HEAD `46ce6771660d77f63b5d6cd1bef6d719cb8d3a40`; archive_only=[], worktree_only=[], differing=0.
- **Post-work**: 1048/1048 pre-existing tracked файлов **byte-identical** базовой линии; archive_only=[], worktree_only=[], differing=0. **Изменений/удалений существующих файлов: 0.** Неожиданных additions/modifications/deletions: нет.
- `git status --porcelain`: ровно 4 untracked новых файла (перечень §2); после добавления отчёта — ровно 5. `git diff --check`: чисто (0 whitespace-ошибок), exit 0.
- Временные артефакты (`__pycache__/`, `*.pyc`, `.pytest_cache/`) не созданы (прогоны `-B -p no:cacheprovider`; `git status` чист).

Контрольные SHA-256 защищённых репрезентативных файлов (полные 1048 — в manifest'ах поставки; pre == post для каждого, проверено diff'ом manifest'ов):

| Файл | SHA-256 |
| --- | --- |
| `exit_contracts/historical_context.py` | `d934467f7e474f289aa4f91d33930f22527d7f466913442c18087bc9b5f8a93f` |
| `exit_contracts/__init__.py` | `49df5b767907fc9ee450fb79e77acb3bd465f2f9ee0cd76ad5c1e553c310f9a0` |
| `exit_contracts/providers/__init__.py` | `ddbda3ce22b882b4132f2ea5768de0c5878ee5dff57d3080f36ed37d85c1654e` |
| `exit_contracts/providers/position_context_provider.py` | `4f6a124b37a9ef51ae0de59308853cc875d1580eaf95a9827a970104da5c953e` |
| `exit_glue/__init__.py` | `52a96f5550b3780bbbf11d6b5e711c591c9704d97bdfc63af94b7df6d9ee94db` |
| `exit_glue/position_context_wiring.py` | `ccf8726f14997256134bbb7fe81ef3a54b6a286d318e6564e81603bf1e41c62e` |
| `exit_contracts/tests/test_import_boundaries.py` | `c268c9799cf7446cb730da466dc3b036d1ca6eb64a7834643cb143e03150b2cb` |
| `historical_engine/data_source.py` | `b9d94558db8f9c47fe0eebe9491496801ff6a9652d8ddb1c56c6dbc9eb336f93` |
| `historical_engine/event_driver.py` | `002d9afd4cd1cded07cdc1dd5a62517550003fddb6d596b3a66a10fc5a5830b8` |

Полные manifest'ы поставлены в артефакты поставки: `HE_P16_STAGE_D_BASELINE_SHA256_MANIFEST.txt`, `HE_P16_STAGE_D_POST_CHANGE_SHA256_MANIFEST.txt`, `HE_P16_STAGE_D_ARCHIVE_VS_WORKTREE.txt` (см. §12).

## 10. Известные ограничения

1. **Production call-site не интегрирован** (см. §0): wiring — standalone/testable компонент; интеграция в composition root — отдельное решение владельца (и вне allowlist Stage D).
2. **OD-4 не реализован**: `min_bars_required=None` — безопасный режим; провайдер/wiring не выбирают пороги; механизм порога несёт только фабрика TC-2.
3. **Не-барные события не дают баров** (по контракту); carrier/counter-семантика (FR-1) — Stage E, не Stage D.
4. Перекрестная сверка record↔dataset основана на точном равенстве (float) значений, прошедших штатный путь HE-1 → InMemoryBarSource → DeliveryRecord — детерминированный путь без преобразований значений ([FACT] event_driver.py: значения берутся из `bar["open"]` и т.д. напрямую); любое отклонение → typed refusal, а не допуск.
5. `DeliveryRecord` не несёт `execution_run_id` на уровне записи — привязка отчёта к прогону выполняется на уровне `DeliveryReport.execution_run_id` (сверка wiring'ом с явной identity) и через `stream_epoch` записей; это форма публичного контракта HE-2 [FACT].
6. Рантайм-пробы AST/рантайм выполняются в собственных новых тестовых файлах (ТЗ §11: «Добавить собственные AST-проверки в новых тестовых файлах. Не менять существующие protected import-boundary tests») — существующие protected тесты не расширены.
7. ТЗ §13 использует `py -m pytest`; в Linux-среде выполнен точный эквивалент `python3 -m pytest` (прецедент Stage B/C отчётов).

## 11. Production call-site status

**НЕ ИНТЕГРИРОВАН.** Композиционный вызов `HistoricalContextWiring.provision(...)` в production composition root не выполнялся и не выполнялся бы без изменения защищённых файлов (STOP-условие ТЗ §9 соблюдено: standalone/testable wiring; blocker не возник — защищённые файлы не требовались). Никаких Stage E/F/G/H файлов, executors, ATR/trailing-вычислений, порогов, решений OD-4, изменений стратегии, live/broker/order/fill-путей не создано.

## 12. Артефакты поставки

- `HE_P16_STAGE_D_DELIVERY.zip` — извлекается прямо в корень репозитория (без wrapper-каталога; ровно 5 файлов allowlist; без `.git`/`__pycache__`/`.pytest_cache`/временных файлов);
- `HE_P16_STAGE_D_BASELINE_SHA256_MANIFEST.txt` — SHA-256 всех 1048 tracked-файлов на baseline;
- `HE_P16_STAGE_D_POST_CHANGE_SHA256_MANIFEST.txt` — SHA-256 всех 1048 tracked-файлов после работы (+5 новых);
- `HE_P16_STAGE_D_ARCHIVE_VS_WORKTREE.txt` — протокол побайтового сравнения archive↔worktree (pre и post);
- `HE_P16_STAGE_D_FULL_REGRESSION_LOG.txt` — полный лог per-package регрессии.

---

**Финальный статус: Stage D delivery подготовлен. Stage D НЕ объявляется принятым; финальная приёмка — за владельцем после независимой проверки delivery и GitHub diff.**
