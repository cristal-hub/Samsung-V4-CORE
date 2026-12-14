# HE-P16 — STAGE D — CORRECTION 01 — ОТЧЁТ О ПОСТАВКЕ

## BOUND EVENT AUTHENTICITY / DELIVERY REPORT ANCHOR VERIFICATION

**Статус поставки:** DELIVERED — ожидает независимой проверки. Stage D НЕ объявляется принятым (решение владельца).
**Дата поставки:** 2026-12-14 (UTC; среда выполнения — Linux).
**ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.**

---

## 0. Резюме

Исправлен дефект Stage D wiring: пара `(bound_event_id, bound_event_sequence)` ранее **не доказывалась** как одно реально принятое событие успешного `DeliveryReport` — вызывающий код мог передать ID одного события с sequence другого, и окно строилось относительно неверной точки привязки (риск для no-lookahead/причинности: `bound_event_id` идёт в конверт TC-2 как метаданные, `bound_event_sequence` управляет фильтром строгого `<`).

Исправление: **до** вызова `HistoricalContextProvider` и **до** построения `HistoricalContext` wiring выполняет

1. полный provenance-конвейер источника (уже действующие проверки отчёта — условие 6 ТЗ коррекции), отказ проецируется в типизированный outcome **точно** как классификация провайдера (поведение Stage D для отказов конвейера сохранено побайтово в reason-строках);
2. скан подлинности привязки **по `DeliveryReport.events`**: ровно одна запись с `event_id == bound_event_id`; её `sequence_number` — строгий int (**bool запрещён**, `True == 1` не проходит), точно равен `bound_event_sequence`; `instrument_id`, `stream_epoch` точно равны запрошенным; `event_type == BAR_CLOSED`. Любой отказ — typed refusal; никакого выбора «ближайшего» события, никакой подмены ID по sequence и наоборот, никакого автопоиска другого инструмента, никакой пересортировки отчёта, никакой трактовки отсутствия доказательства как разрешения.

Изменения **строго в allowlist** (2 изменённых файла + 1 новый отчёт); все pre-existing tracked-файлы byte-identical базовой линии; полная регрессия — **2535 passed + 1 skipped, 0 failed** (база Stage D 2519 + 1 skipped + ровно 16 новых тестов коррекции). Публичные интерфейсы Stage D сохранены (сигнатура `provision()`, классы источника/outcome/provenance не изменены; 7 новых причин — расширение закрытого словаря, аддитивное). Production composition call-site остаётся **не интегрированным** (без изменений относительно Stage D).

---

## 1. Baseline и фактический снапшот источника

| Параметр | Значение |
| --- | --- |
| Репозиторий | `cristal-hub/Samsung-V4-CORE`, ветка `main` |
| Требуемая baseline (ТЗ §2) | `488bea9551dd3d6ec0e75517def3d16cf2341c51` |
| Фактический HEAD в начале работ | `488bea9551dd3d6ec0e75517def3d16cf2341c51` — **совпадает точно** |
| Проверка | `git ls-remote` → `488bea9551dd3d6ec0e75517def3d16cf2341c51 refs/heads/main`; свежий клон; `git status --porcelain` чист; 1053 tracked-файла |
| Более старая копия Stage D | не использовалась (работа только от свежего клона baseline) |
| Изучены перед началом | `exit_glue/historical_context_wiring.py`, `exit_contracts/providers/historical_context_provider.py`, `exit_contracts/historical_context.py`, `exit_glue/tests/test_historical_context_wiring.py`, `historical_engine/event_driver.py` (форма `DeliveryReport`/`DeliveryRecord`), `historical_engine/data_source.py` |

Базовые прогоны ДО изменений (подтверждение зелёной базы): `exit_glue/tests/test_historical_context_wiring.py` — 48 passed; `exit_contracts/tests` — 354 passed; `exit_glue/tests` — 71 passed.

## 2. Точная инвентаризация файлов

**Изменены (allowlist ТЗ §3):**

| Файл | SHA-256 до | SHA-256 после |
| --- | --- | --- |
| `exit_glue/historical_context_wiring.py` | `1bd5f5f5668bbae8d299b83f1b5920ecafa01795a6cd7baa1531d93b67708ec7` | `846d62d009d7daba3b84b8b8e4b168b8ca2b61168d40fea1e873e79e7e385484` |
| `exit_glue/tests/test_historical_context_wiring.py` | `8db08485ebc5c3be301766cd677ef125b426ff2b8dcde1877c999e7d74652bd0` | `7306e51f63eadd1e09100872edc482b49a9a8d6a903f9d10595c9e3d779f2533` |

**Добавлен (allowlist ТЗ §3):**

| Файл | SHA-256 |
| --- | --- |
| `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/HE_P16_STAGE_D_CORRECTION_01_REPORT.md` | SHA-256 фиксируется в manifest'е поставки после финализации отчёта (само-хеш невозможен; см. `HE_P16_STAGE_D_CORRECTION_01_POST_CHANGE_SHA256_MANIFEST.txt`) |

**Любые другие изменения отсутствуют:** `git status --porcelain` после работ — ровно 2 `M`-записи (выше) и 1 untracked отчёт; кэши (`__pycache__/`, `.pytest_cache/`) не созданы (прогоны `-B -p no:cacheprovider`).

## 3. Архитектура исправления

### 3.1 Дефект (до коррекции)

В Stage D `provision()` проверял только: (a) структурную валидность identity (`HistoricalWindowRequest`), (b) совпадение `execution_run_id`/`stream_epoch` запроса с отчётом. Пара ID/sequence **не связывалась** с конкретной записью `DeliveryReport.events`: провайдер использует `bound_event_sequence` исключительно как границу фильтра `<`, а `bound_event_id` — исключительно как метаданные конверта. Подмена одного из двух полей пары не обнаруживалась.

### 3.2 Исправление (после коррекции)

Порядок `provision()` (нумерация шагов в коде):

1. явная identity → `HistoricalWindowRequest` (структурные/типовые отказы — typed exception `WIRING_IDENTITY_STRUCTURE_INVALID`; bool/строки/float/None/отрицательные `bound_event_sequence` и пустые/нестроковые ID отклоняются валидацией запроса — без изменений);
2. перекрестные сверки identity против отчёта (`WIRING_RUN_IDENTITY_MISMATCH`, `WIRING_STREAM_EPOCH_MISMATCH`) — без изменений;
3. **НОВОЕ (Correction 01) — аутентичность bound event ДО вызова провайдера и до построения контекста:**
   - **3a)** полный provenance-конвейер источника: `self._source.read_accepted_records(instrument_id=..., stream_epoch=...)` — те же «уже действующие проверки» Stage D (status DELIVERED, `dataset_sha256` == manifest, согласованность счётчиков, отсутствие stop-артефактов, форма bindings, BAR_CLOSED-записи, консистентность epoch/binding каждой записи, отсутствие дубликатов event_id/коллизий/нарушений порядка, перекрестная сверка OHLCV/event_time с барами набора, per-instrument полнота). `SourceReadError` проецируется в типизированный outcome методом `_outcome_from_source_error` — **построчная реплика классификации провайдера** (`SOURCE_UNAVAILABLE` → MISSING; `SOURCE_PROVENANCE_INVALID`/`SOURCE_RECORDS_INVALID` → INVALID; неизвестный reason — как есть; detail `"<reason>: read_accepted_records: <error.detail>"`). Провайдер при отказе конвейера **не вызывается**.
   - **3b)** `_verify_bound_event_authenticity(request)` — скан `DeliveryReport.events` (условия 1-5 ТЗ §4; см. §4).
4. провайдер на каждый вызов (без кэша) — без изменений;
5. защитная проверка инвариантов результата — без изменений;
6. приёмка конверта (identity + пересчёт self-hash) — без изменений.

### 3.3 Скан подлинности привязки — условия и тип-строгость

`_verify_bound_event_authenticity` устанавливает ровно и только прямыми сравнениями:

| # | Условие | Отказ (closed dict) | Достижимость |
| --- | --- | --- | --- |
| 1 | существует **ровно одна** запись с `event_id == bound_event_id` (0 → отказ; >1 → отказ) | `BOUND_EVENT_NOT_PROVEN` / `BOUND_EVENT_DUPLICATE` | NOT_PROVEN — единственная защита от отсутствующего ID; DUPLICATE — defense in depth (конвейер глобально запрещает дубликаты `DUPLICATE_EVENT`) |
| 2 | `sequence_number` записи — **строгий int** (bool запрещён; `True == 1` не проходит) и **точно** равен `bound_event_sequence` | `BOUND_EVENT_SEQUENCE_TYPE_INVALID` / `BOUND_EVENT_SEQUENCE_MISMATCH` | единственная проверка равенства ID↔sequence в системе; тип-проверка закрывает `True == 1`-дыру (конвейер проверяет типы только у выданных провайдеру записей) |
| 3 | `instrument_id` записи точно равен запрошенному (непустая строка) | `BOUND_EVENT_INSTRUMENT_MISMATCH` | единственная защита от bound event чужого валидного инструмента (конвейер проверяет запись против ЕЁ привязки, а не против запрошенного инструмента) |
| 4 | `stream_epoch` записи точно равен запрошенному (строгий int, bool запрещён) | `BOUND_EVENT_EPOCH_MISMATCH` | defense in depth + закрывает `True == 1` для epoch записи |
| 5 | `event_type` записи == `BAR_CLOSED` | `BOUND_EVENT_TYPE_NOT_BAR_CLOSED` | defense in depth (конвейер гарантирует BAR_CLOSED) |
| 6 | запись удовлетворяет уже действующим проверкам provenance/identity отчёта | (отказ конвейера — outcome) | устанавливается шагом 3a ДО скана: скан выполняется только после успешного полного конвейера |

Все отказы — `HistoricalContextProvisioningError` (закрытый словарь причин; исходное исключение сохраняется цепочкой `__cause__`); контекст не строится; провайдер не вызывается.

**Запрещённые поведения отсутствуют в коде:** нет выбора «ближайшего» события (только точное равенство по ID), нет подмен ID↔sequence, нет автопоиска другого инструмента/эпохи, нет сортировки/ремонта отчёта, нет построения контекста до завершения проверок, нет трактовки отсутствия доказательства как разрешения (пустой список совпадений → отказ).

### 3.4 Сохранение публичных интерфейсов и поведения Stage D

- Сигнатура `HistoricalContextWiring(dataset, report)` и `provision(...)` — **не изменена**; классы `HistoricalDatasetDeliveryWindowSource`, `HistoricalProvisioningOutcome`, `HistoricalProvisioningProvenance`, `HistoricalContextProvisioningError` — не изменены (у wiring добавлены private-методы и атрибут `self._report` — read-only ссылка на тот же замороженный объект отчёта).
- 7 новых причин — **аддитивное расширение** закрытого словаря wiring (в `__all__` добавлены; существующие имена не тронуты).
- Поведение для всех существующих классов отказов **идентично**: 48 пред-существующих wiring-тестов проходят **без единой правки** (в том числе `REPORT_NOT_DELIVERED` → INVALID outcome, `DATASET_SHA256_MISMATCH` → INVALID outcome, `UNKNOWN_INSTRUMENT` → INVALID outcome, `RUN_IDENTITY_MISMATCH`/`STREAM_EPOCH_MISMATCH` → typed exception — причины и строки detail воспроизводятся проекцией 1:1).
- Двойное выполнение provenance-конвейера (3a + чтение провайдера) — детерминированное read-only перекрестное подтверждение; источнику кэширование запрещено контрактом, расхождение между чтениями невозможно для замороженных объектов, а для adversarial-источника fail-closed сохраняется (провайдер классифицирует собственное чтение; приёмка конверта проверяется независимо).

## 4. Accepted-event provenance и no-lookahead — доказательства

- **Provenance:** окно строится только из записей успешного `DELIVERED`-отчёта после полного конвейера сверок (§3.2/3a). Correction 01 добавляет недостающее звено: точка привязки (bound event) доказана как элемент именно этого проверенного множества — условия 1-5 (§3.3) + условие 6 (скан после конвейера). Т.о. и окно, и якорь окна теперь опираются на одно и то же доказательство приёмки.
- **No-lookahead:** структурно сохранён: окно = строго `record.sequence_number < bound_event_sequence` из уже принятых записей (I-2); после коррекции сама точка `bound_event_sequence` доказана принадлежащей реально принятому событию запрошенного инструмента/эпохи — «окно относительно неверной точки» стало невозможным. Тесты: `test_corr01_integration_no_lookahead_authentic_binding` (все бары `<` bound; `4`/`5` отсутствуют; `bar(0)` — `HistoricalContextLookaheadError`), пред-существующие `test_integration_no_lookahead_invariant`, `test_integration_no_current_event_duplication`, `test_integration_served_window_matches_accepted_stream` — green.
- **AST-доказательство порядка:** новый `test_corr01_ast_authenticity_precedes_provider_call` парсит wiring и доказывает: в теле `provision()` вызов `read_accepted_records` → вызов `_verify_bound_event_authenticity` → конструирование `HistoricalContextProvider` → вызов `build_for_event` именно в этом порядке (контекст не строится до завершения всех проверок).

## 5. Adversarial-тесты (ТЗ §5) — отчёт по каждому

Новые тесты: **16** (8 INTEGRATION на реальных объектах HE-1/HE-2, 6 CONTRACT-SIM, 1 unit защитных ветвей скана, 1 AST). Ниже — вектор, уровень, ожидание, результат.

| ТЗ | Тест | Вектор | Уровень | Ожидание | Результат |
| --- | --- | --- | --- | --- | --- |
| A | `test_corr01_integration_substituted_id_refused` | ID другого принятого события (seq=2) при sequence точки привязки 3 | INTEGRATION | typed refusal, контекст не строится | `HistoricalContextProvisioningError`, reason `BOUND_EVENT_SEQUENCE_MISMATCH` — PASS |
| B | `test_corr01_integration_substituted_sequence_refused` | правильный ID (seq=3) + sequence другого события (2); симметрично ID(seq=2)+seq 4 | INTEGRATION | typed refusal | `BOUND_EVENT_SEQUENCE_MISMATCH` (оба вектора) — PASS |
| C | `test_corr01_integration_foreign_instrument_bound_event_refused` | bound event sber_test при запросе gazp_test (реальный 2-инструментальный стенд, валидные привязки обоих) | INTEGRATION | typed refusal (никакого автопоиска) | `BOUND_EVENT_INSTRUMENT_MISMATCH` — PASS |
| D | `test_corr01_sim_bound_event_foreign_epoch_refused` | (1) запись эпохи 2 в отчёте эпохи 1 + её ID/sequence; (2) запрошенная эпоха ≠ эпохе отчёта | CONTRACT-SIM | typed refusal в обоих вариантах | (1) INVALID outcome, reason содержит `RECORD_EPOCH_MISMATCH`, context None; (2) exception `STREAM_EPOCH_MISMATCH` — PASS |
| E | `test_corr01_integration_absent_bound_event_refused` | ID отсутствует в DeliveryReport.events (конвейер отчёта зелёный) | INTEGRATION | typed refusal; отсутствие доказательства = отказ | `BOUND_EVENT_NOT_PROVEN` — PASS |
| F | `test_corr01_sim_duplicate_bound_event_refused` | две записи с одинаковым event_id (остальные поля совпадают) | CONTRACT-SIM | отказ; никакого ремонта отчёта | INVALID outcome, reason содержит `DUPLICATE_EVENT`, context None — PASS |
| G | `test_corr01_integration_bound_event_type_strictness` | `bound_event_sequence` ∈ {True, False, "3", 3.0, None, -1}; `bound_event_id` ∈ {"", True, 7, None} | INTEGRATION | структурный typed refusal (bool не принимается вместо int) | `WIRING_IDENTITY_STRUCTURE_INVALID` на каждый вариант (10 отказов) — PASS |
| G | `test_corr01_sim_record_sequence_bool_refused` | запись отчёта с `sequence_number=True` + запрос (её ID, 1): `True == 1` прошёл бы равенство молча | CONTRACT-SIM | typed refusal по типу + контраст: та же запись с int sequence → PROVISIONED | `BOUND_EVENT_SEQUENCE_TYPE_INVALID`; контраст PROVISIONED — PASS |
| G | `test_corr01_sim_record_epoch_bool_refused` | запись отчёта с `stream_epoch=True` (проходит конвейер, True==1) | CONTRACT-SIM | typed refusal скана по типу | `BOUND_EVENT_EPOCH_MISMATCH` — PASS |
| H | `test_corr01_integration_positive_control_window` | корректная пара из принятого отчёта | INTEGRATION | PROVISIONED; окно = правила TC-2 | PROVISIONED; bars=(1,2,3); close=[10.0,10.5,11.0]; COMPLETE; bound_event == запросу; self-hash воспроизводится фабрикой TC-2 — PASS |
| H | `test_corr01_sim_positive_control` | корректная пара на sim-форме | CONTRACT-SIM | PROVISIONED; TC-2 соответствие | bars=(1,2); bound_event == запросу; self-hash OK — PASS |
| I | `test_corr01_integration_no_lookahead_authentic_binding` | корректная привязка (seq 4 из 6) | INTEGRATION | ни один бар с sequence ≥ 4 в окне; lookahead-чтение — typed отказ | bars=(1,2,3); 4/5 отсутствуют; `bar(0)` → `HistoricalContextLookaheadError` — PASS |
| J | `test_corr01_integration_no_side_effects_on_refusals` | векторы A/B/E/G подряд на одном wiring | INTEGRATION | контекст не создаётся; отчёт и набор не изменяются; после отказов — детерминированный PROVISIONED | снапшоты отчёта/набора идентичны до/после всех отказов; повторный provision PROVISIONED, bars=(1,2) — PASS |
| J | `test_corr01_sim_no_side_effects_on_refusals` | векторы A/B/E + отказ provenance-конвейера (чужой dataset) | CONTRACT-SIM | то же + INVALID outcome без контекста | exception-отказы ×3; INVALID outcome c `DATASET_SHA256_MISMATCH`, context None; снапшоты идентичны; положительный контроль PROVISIONED — PASS |
| доп. | `test_corr01_sim_scan_defensive_branches_unit` | прямые unit-вызовы скана: дубликат ID; не-BAR_CLOSED запись при совпадающих identity | CONTRACT-SIM (unit) | защитные ветви fail-closed | `BOUND_EVENT_DUPLICATE`; `BOUND_EVENT_TYPE_NOT_BAR_CLOSED` — PASS |
| доп. | `test_corr01_ast_authenticity_precedes_provider_call` | структурный порядок проверок в `provision()` | AST | read → scan → конструктор провайдера → build_for_event | порядок доказан по индексам statements — PASS |

Тесты проверяют **результат/отказ** (тип, reason, состав окна, состояние источника), а не наличие вызова приватной функции (единственный unit-тест защитных ветвей явно помечен как unit-проверка недостижимых через flow ветвей).

## 6. Границы импорта (ТЗ коррекции §7(5))

- Импорты wiring изменены только аддитивно: +3 **публичных** имени (`REASON_SOURCE_PROVENANCE_INVALID`, `REASON_SOURCE_RECORDS_INVALID`, `REASON_SOURCE_UNAVAILABLE`) из уже разрешённого target `exit_contracts.providers.historical_context_provider` (AST-allowlist цели модулей не нарушен: корни — `__future__, dataclasses, types, typing, exit_contracts*`).
- Существующие AST-тесты wiring (`test_wiring_ast_import_allowlist`, `test_wiring_ast_no_forbidden_roots`, `test_wiring_ast_no_broker_network_io`, `test_wiring_ast_no_clock_no_random_no_bec`, `test_wiring_ast_stage_d_graph_acyclic`) проходят на изменённом файле без правок — запрещённые корни (decision_engine, decision_stream, signal_interpretation, risk_gate, virtual_execution, execution_audit_glue, strategy_runtime, historical_engine, runtime_orchestration, virtual_position, candidate, broker/network/IO, часы/случайность, BlockExecutionContext) не импортируются/не упоминаются.
- Рантайм-проба `test_wiring_runtime_fresh_import_direction` (чистый интерпретатор, `STAGE_D_WIRING_RUNTIME_BOUNDARY_OK`) — green: wiring по-прежнему не тянет тяжёлые пакеты.
- Граф Stage D ацикличен и направлен вниз: wiring → provider → TC-2; провайдер и TC-2 не импортируют exit_glue (проверено AST-тестом провайдера/`test_wiring_ast_stage_d_graph_acyclic`).
- Защищённые import-boundary тесты Stage B/C (`exit_contracts/tests/test_import_boundaries.py`) — green без изменений (354 passed пакета).
- Новый AST-тест коррекции (`test_corr01_ast_authenticity_precedes_provider_call`) добавлен в тот же wiring-тестовый файл (allowlist); защищённые AST-тесты не изменялись.

## 7. Команды тестирования и полная регрессия (ТЗ коррекции §7)

Протокол: `py -m pytest` (ТЗ) → точный эквивалент `python3 -m pytest` (Linux; прецедент Stage B/Stage C/Stage D отчётов). Форма: `python3 -B -m pytest <target> -q --no-header -p no:cacheprovider`.

**Версии:** Python 3.12.16; pytest 9.0.2 (plugins: Faker, metadata, asyncio, ddtrace, cov, json-report, anyio — штатная среда; skips/xfail не вносились).

| # | Команда | Результат |
| --- | --- | --- |
| 1 | `python3 -B -m pytest exit_contracts/tests/test_historical_context_provider.py -q --no-header -p no:cacheprovider` | **53 passed**, exit 0 |
| 2 | `python3 -B -m pytest exit_glue/tests/test_historical_context_wiring.py -q --no-header -p no:cacheprovider` | **64 passed** (48 пред-существующих без правок + 16 новых), exit 0 |
| 3 | `python3 -B -m pytest exit_contracts/tests exit_glue/tests -q --no-header -p no:cacheprovider` | **441 passed** (354+87 согласовано), exit 0 |

Полная per-package регрессия — пакеты запускались **РАЗДЕЛЬНО** (протокол Stage B §14.3 / Stage D §7: merged sessions падают на conftest-коллизиях):

| # | Пакет | Результат | exit |
| --- | --- | --- | --- |
| 1 | `exit_contracts/tests` | **354 passed** (идентично базе Stage D) | 0 |
| 2 | `exit_glue/tests` | **87 passed** (база 71 + 16 коррекции) | 0 |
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
| 14 | `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests` | 159 passed, **1 skipped** | 0 |
| 15 | `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests` | 150 passed | 0 |

**Итого per-package: 2535 passed + 1 skipped, 0 failed, 0 errors.** Дельта к базе Stage D (2519 passed + 1 skipped): **+16 — ровно новые тесты Correction 01**; счётчики всех защищённых пакетов идентичны базе.

**Скрытых skips/xfail нет:** единственный skip — пред-существующий skip H.2-набора (идентичен базовой линии Stage D: 159+1); xfail отсутствует во всех наборах; warnings пакета 12 — пред-существующие (идентичны базе).

## 8. Неизменность защищённых файлов (SHA-256 scope verification)

Метод (прецедент Stage B/C/D): полный SHA-256 manifest всех 1053 tracked-файлов ДО и ПОСЛЕ работ + `git archive HEAD` побайтовое сравнение с worktree (`core.quotepath=false` — кириллические имена).

- **Pre:** 1053/1053 файла захешированы на baseline `488bea95…`; `git status` чист.
- **Post:** diff manifest'ов — ровно 4 строки (2 old-хеша удалены, 2 new-хеша добавлены) = **ровно 2 изменённых файла из allowlist**; остальные **1051 tracked-файл byte-identical** (archive-vs-worktree: `checked=1053, differing=2 — только allowlist, missing=0`).
- `git status --porcelain` после работ: ровно 2 `M` + 1 untracked отчёт; никаких additions/modifications/deletions вне allowlist.
- Контрольные SHA-256 защищённых репрезентативных файлов (идентичны Stage D отчёту §9):

| Файл | SHA-256 |
| --- | --- |
| `exit_contracts/historical_context.py` | `d934467f7e474f289aa4f91d33930f22527d7f466913442c18087bc9b5f8a93f` |
| `exit_contracts/__init__.py` | `49df5b767907fc9ee450fb79e77acb3bd465f2f9ee0cd76ad5c1e553c310f9a0` |
| `exit_contracts/providers/__init__.py` | `ddbda3ce22b882b4132f2ea5768de0c5878ee5dff57d3080f36ed37d85c1654e` |
| `exit_contracts/providers/historical_context_provider.py` | (без изменений — см. полный manifest) |
| `exit_contracts/providers/position_context_provider.py` | `4f6a124b37a9ef51ae0de59308853cc875d1580eaf95a9827a970104da5c953e` |
| `exit_glue/__init__.py` | `52a96f5550b3780bbbf11d6b5e711c591c9704d97bdfc63af94b7df6d9ee94db` |
| `exit_glue/position_context_wiring.py` | `ccf8726f14997256134bbb7fe81ef3a54b6a286d318e6564e81603bf1e41c62e` |
| `exit_contracts/tests/test_import_boundaries.py` | `c268c9799cf7446cb730da466dc3b036d1ca6eb64a7834643cb143e03150b2cb` |
| `historical_engine/data_source.py` | `b9d94558db8f9c47fe0eebe9491496801ff6a9652d8ddb1c56c6dbc9eb336f93` |
| `historical_engine/event_driver.py` | `002d9afd4cd1cded07cdc1dd5a62517550003fddb6d596b3a66a10fc5a5830b8` |

Полные manifests поставлены в артефакты поставки: `HE_P16_STAGE_D_CORRECTION_01_BASELINE_SHA256_MANIFEST.txt` (1053 файла на baseline), `HE_P16_STAGE_D_CORRECTION_01_POST_CHANGE_SHA256_MANIFEST.txt` (1053 файла после работ), `HE_P16_STAGE_D_CORRECTION_01_ARCHIVE_VS_WORKTREE.txt` (побайтовое сравнение).

## 9. Production call-site status

**Production composition root НЕ интегрирован** — как и в Stage D: wiring остаётся standalone/testable компонентом; `exit_glue/historical_context_wiring.py` не подключается к production composition; ленивая поверхность `exit_glue/__init__.py` не ре-экспортирует Stage D (AST-тест `test_wiring_ast_stage_d_graph_acyclic` green). Ни одного вызова wiring из runtime/decision/execution/audit цепочек не добавлено. Утверждение «Stage D подключён к работающему runtime» — **не делается**.

## 10. Известные ограничения

1. **Production call-site не интегрирован** (§9) — вне allowlist коррекции; интеграция — отдельное решение владельца.
2. **Защитные ветви скана** (`BOUND_EVENT_DUPLICATE`, `BOUND_EVENT_TYPE_NOT_BAR_CLOSED`) недостижимы через штатный flow после успешного provenance-конвейера (конвейер глобально запрещает дубликаты `event_id` и не-BAR_CLOSED записи). Ветви сохранены как defense in depth (ТЗ §4(1)/(5) требует их установления) и покрыты unit-тестом прямого вызова.
3. **Тип-проверки записей конвейера** для записей, НЕ являющихся bound event и не обслуживаемых провайдером (чужие инструменты), остаются в состоянии Stage D (проверка типов выполняется провайдером только для обслуживаемого потока; скан коррекции закрывает тип-строгость для точки привязки). Расширение типа-проверок конвейера на все записи отчёта — вне allowlist задачи (не расширялось).
4. **OD-4 не реализован**: `min_bars_required=None` — безопасный режим; пороги не выбираются (защищённые файлы провайдера/TC-2 не изменялись).
5. Двойной прогон provenance-конвейера на один provisioning (шаг 3a + чтение провайдера) — осознанный компромисс детерминированного read-only подтверждения; кэширование запрещено контрактом источника.

## 11. Блокеры

**Блокеров нет.** Все условия ТЗ коррекции выполнимы в allowlist; смена публичных интерфейсов не потребовалась.

### 11.1 Наблюдение поставки (факт, не суждение)

Во время финальной приёмочной проверки поставки (свежий клон + извлечение ZIP) зафиксировано: remote `main` продвинулся относительно baseline — новый commit `3ff3326` ("Add files via upload") содержит **параллельную реализацию этой же коррекции** (тот же ТЗ, тот же baseline `488bea95…`, тот же allowlist из 2 файлов + отчёт с тем же именем; реализация/тесты/отчёт отличаются от настоящей поставки). Данная поставка **не привязывается** к `3ff3326` и не оценивает параллельный вариант: ТЗ §2/§9 требуют работы строго от `488bea95…` без переноса исправлений из других веток; выбор принимаемой реализации и разрешение возможного конфликта — решение владельца. Настоящая поставка применяется поверх baseline `488bea95…` побайтово (проверено извлечением ZIP на свежий клон baseline: 64 wiring-тестов + 441 combined + 53 provider — green).

## 12. Артефакты поставки

| Артефакт | Содержимое |
| --- | --- |
| `HE_P16_STAGE_D_CORRECTION_01.zip` | извлекается в корень репозитория (без wrapper-папки): 2 изменённых файла + 1 новый отчёт; без `.git`/`__pycache__`/`.pytest_cache`/временных файлов |
| `HE_P16_STAGE_D_CORRECTION_01_BASELINE_SHA256_MANIFEST.txt` | SHA-256 всех 1053 tracked-файлов baseline `488bea95…` |
| `HE_P16_STAGE_D_CORRECTION_01_POST_CHANGE_SHA256_MANIFEST.txt` | SHA-256 всех 1053 tracked-файлов после работ |
| `HE_P16_STAGE_D_CORRECTION_01_ARCHIVE_VS_WORKTREE.txt` | побайтовое сравнение `git archive HEAD` ↔ worktree (1053 файла) |
| `HE_P16_STAGE_D_CORRECTION_01_REGRESSION_LOGS/` | полные stdout всех команд §7 (per-package) |

## 13. Чек-лист приёмки (ТЗ §10)

| # | Критерий | Статус |
| --- | --- | --- |
| 1 | Подлинность bound event доказана по DeliveryReport.events | ✅ §3-§4 (pipeline + скан, условия 1-6) |
| 2 | Все adversarial-тесты проходят | ✅ §5 (A-J + доп.: 16/16 PASS) |
| 3 | Положительный контроль проходит | ✅ §5-H (INTEGRATION + CONTRACT-SIM) |
| 4 | No-lookahead сохранён | ✅ §4 (структурный `<` + доказанная точка привязки + HC-P-8) |
| 5 | Все существующие Stage D тесты проходят | ✅ §7: 48 wiring Stage D тестов green **без правок**; 53 provider теста green |
| 6 | Stage B/C и защищённые файлы byte-identical | ✅ §8 (1051/1051 вне allowlist) |
| 7 | Изменения строго в allowlist | ✅ §2 (2 изменённых + 1 отчёт) |
| 8 | SHA256 и тестовые доказательства представлены | ✅ §7-§8, §12 |
| 9 | ZIP соответствует правилам упаковки | ✅ §12 (корень репозитория, без wrapper/кэшей) |
