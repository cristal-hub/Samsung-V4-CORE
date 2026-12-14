# HE-P16 — STAGE D — CORRECTION 01

# BOUND EVENT AUTHENTICITY / DELIVERY REPORT ANCHOR VERIFICATION

**Task ID:** HE-P16-STAGE-D-CORRECTION-01
**Repository:** `cristal-hub/Samsung-V4-CORE`, branch `main`
**Baseline:** `488bea9551dd3d6ec0e75517def3d16cf2341c51` ("Add files via upload", 2026-12-14 09:20:18 +0300) — текущая поставка Stage D
**Режим:** READ ONLY DATA / VIRTUAL EXECUTION ONLY / без broker/network / без активации исполнения / без изменения торговой семантики
**Изменённые файлы (allowlist, ровно 2):** `exit_glue/historical_context_wiring.py`, `exit_glue/tests/test_historical_context_wiring.py`
**Добавленный файл (ровно 1):** этот отчёт
**Статус:** реализация завершена, вся регрессия зелёная; **Stage D не объявляется принятым самостоятельно** — поставка передана на независимую проверку. Stage E не затронут.

---

## 1. Резюме

До исправления `HistoricalContextWiring.provision()` принимал произвольную пару `(bound_event_id, bound_event_sequence)` и строил историческое окно относительно неё: провайдер использует `bound_event_sequence` как числовой порог фильтра (`exit_contracts/providers/historical_context_provider.py:457-459`, фильтр `record["sequence_number"] < bound_sequence`), а `bound_event_id` попадает только в identity конверта (там же, :487-496). Ни wiring, ни провайдер не доказывали, что переданная пара — РОВНО одно реально принятое событие из соответствующего успешного `DeliveryReport`. Подмена ID при прежнем sequence, подмена sequence при прежнем ID, чужой инструмент, чужая эпоха или полностью сфабрикованная пара давали `PROVISIONED` с окном относительно неверной (или несуществующей) точки привязки — прямой риск для no-lookahead и причинной корректности TC-2.

Исправление: в `provision()` введён шаг 2b — `_verify_bound_event_authenticity(request)` **до вызова `HistoricalContextProvider` и до построения конверта**. Проверка устанавливает, по `DeliveryReport.events`: (1) ровно одна запись с `event_id == bound_event_id` по всему отчёту; (2) её `sequence_number` в точности равен `bound_event_sequence`; (3) её `instrument_id` в точности равен запрошенному; (4) её `stream_epoch` в точности равен запрошенному; (5) её `event_type == BAR_CLOSED`; (6) подлинность доказывается только на отчёте, прошедшем полный provenance-конвейер источника (все действующие проверки приёмки/identity отчёта). Любое нарушение — typed refusal (fail-closed); типы значений проверяются явно (bool не принимается вместо int; `True == 1` не проходит как sequence 1). Публичный интерфейс Stage D не изменён; ни один существующий тест не изменён; полный репозитарный протокол зелёный: **3 521 passed + 36 skipped + 0 failed** (дельта к baseline — ровно 14 новых тестов).

---

## 2. Baseline и среда (проверены перед началом)

| Пункт | Значение |
|---|---|
| HEAD перед изменениями | `488bea9551dd3d6ec0e75517def3d16cf2341c51` [FACT: `git rev-parse HEAD`] |
| origin/main | `488bea9551dd3d6ec0e75517def3d16cf2341c51` [FACT] |
| Ветка | `main` [FACT] |
| Дерево | чистое (0 изменённых, 0 неотслеживаемых) перед изменениями [FACT: `git status --porcelain`] |
| Commit timestamp | 2026-12-14 09:20:18 +0300 [FACT] |
| Python | 3.12.16 [FACT: `python3 --version`] |
| pytest | 9.0.2 [FACT: `pytest --version`] |
| ОС | Linux 5.10.134 x86_64 [FACT] |
| Tracked files | 1 053 [FACT: `git ls-files` count] |

Неиспользованы никакие копии Stage D из других веток/каталогов; работа велась исключительно от HEAD `488bea95`. Изучены текущие `exit_glue/historical_context_wiring.py` (819 строк на baseline), `exit_contracts/providers/historical_context_provider.py` (605 строк), `exit_contracts/historical_context.py` (контракт TC-2, не изменялся), оба тестовых файла exit_glue, conftest (SHA-гейт H.2-якорей baseline `c512967e` — подтверждён при запуске).

---

## 3. Дефект и его доказательство в коде

**[FACT] Механика дефекта (baseline `488bea95`):**

1. `exit_glue/historical_context_wiring.py`, `provision()` (baseline :629-695): явная identity превращалась в `HistoricalWindowRequest` (валидация TC-2 проверяет только *структуру* полей: непустые строки, `int >= 0`, bool-запрет — `historical_context_provider.py:270-279`) и после сверки run/epoch **отчёта** передавалась провайдеру. Никакая проверка не связывала пару `(bound_event_id, bound_event_sequence)` с реальной записью отчёта.
2. `exit_contracts/providers/historical_context_provider.py`, `build_for_event()` :457-459: окно = `[record for record in checked if record["sequence_number"] < bound_sequence]` — порог чисто числовой; `bound_event_id` используется только при сборке конверта (:487-496) и в приёмке wiring (:711-730 — сверка конверта с *запросом*, не с отчётом).
3. `read_accepted_records` (wiring-источник) проверяет provenance отчёта и построчную консистентность, но не выполняет поиска по `event_id` запроса.

**[FACT] Следствие:** сценарии A/B/C/E (подмена ID, подмена sequence, чужой инструмент при валидной привязке, отсутствующий ID) давали `provider_status=PROVISIONED` с окном, якоренным на неверную/несуществующую точку. Это подтверждено на baseline до исправления (наблюдение при подготовке; в поставке дефект зафиксирован тестами A/B/C/E, которые на исправленном коде отказывают).

**Не дефект, а штатный режим:** сценарии D/F (чужая эпоха, дубликат `event_id`) уже отказывали ДО исправления — но через разрушение provenance-конвейера (`RECORD_EPOCH_MISMATCH`/`DUPLICATE_EVENT`), а не как проверка подлинности пары.

---

## 4. Исправление (дизайн)

**Файл:** `exit_glue/historical_context_wiring.py` (единственный production-файл в allowlist).

**1. Новый шаг `provision()` (между сверками run/epoch отчёта и вызовом провайдера):**

```
# 2b) CORRECTION-01: доказательство подлинности bound event —
#     ДО вызова провайдера и до построения конверта (fail-closed)
self._verify_bound_event_authenticity(request)
```

**2. Метод `_verify_bound_event_authenticity(request)` — порядок доказательства:**

- **Шаг 1 — provenance-конвейер источника:** `self._source.read_accepted_records(instrument_id=…, stream_epoch=…)` выполняет ПОЛНЫЙ конвейер приёмки на текущем чтении замороженных объектов (только `DELIVERED`, `dataset_sha256`, счётчики, отсутствие артефактов остановки, bindings, построчная консистентность всех записей отчёта, перекрестная сверка OHLCV/event_time с набором, per-instrument полнота). Подлинность пары доказывается ТОЛЬКО на provenance-чистом отчёте (пункт 6 ТЗ). `SourceReadError` НЕ превращается в разрешение: провайдер на шаге 3 повторяет то же чтение на тех же замороженных объектах (детерминировано, без кэша) и выдаёт тот же typed отказ (MISSING/INVALID) — конверт построен не будет. Этот fall-through сохраняет все режимы отказов Stage D для pre-existing сценариев (см. §5) и сохраняет все 48 существующих wiring-тестов неизменными и зелёными.
- **Шаг 2 — единственность:** ровно одна запись с `event_id == bound_event_id` по ВСЕМУ `report.events` (сканирование duck-typed, с guard'ами на отсутствие/тип атрибута): 0 → `BOUND_EVENT_NOT_FOUND`; >1 → `BOUND_EVENT_DUPLICATE`. Никакой выборки «ближайшего», никакой подмены.
- **Шаг 3 — строгая типизация matched-записи:** `instrument_id` — непустая строка; `stream_epoch` — `int >= 1`; `sequence_number` — `int >= 0`; `bool` запрещён во всех int-полях (`isinstance(value, bool)` отбраковывается раньше `isinstance(value, int)`, поэтому `True` не проходит как `1`); отсутствие обязательных атрибутов → `BOUND_EVENT_MALFORMED`.
- **Шаг 4 — точные равенства:** `instrument_id == request.instrument_id` (иначе `BOUND_EVENT_INSTRUMENT_MISMATCH`); `stream_epoch == request.stream_epoch` (иначе `BOUND_EVENT_EPOCH_MISMATCH`); `sequence_number == request.bound_event_sequence` (иначе `BOUND_EVENT_SEQUENCE_MISMATCH`); `event_type == EVENT_TYPE_BAR_CLOSED` (иначе `BOUND_EVENT_NOT_BAR_CLOSED`).

**3. Закрытый словарь причин wiring дополнен семью typed-причинами** (все экспортированы в `__all__`): `BOUND_EVENT_NOT_FOUND`, `BOUND_EVENT_DUPLICATE`, `BOUND_EVENT_MALFORMED`, `BOUND_EVENT_INSTRUMENT_MISMATCH`, `BOUND_EVENT_EPOCH_MISMATCH`, `BOUND_EVENT_SEQUENCE_MISMATCH`, `BOUND_EVENT_NOT_BAR_CLOSED`. Все отказы — `HistoricalContextProvisioningError` (typed exception ДО провайдера, с закрытой причиной и диагностическим detail).

**4. Заголовочный комментарий модуля дополнен** нормативной записью CORRECTION-01 (что доказывается, что запрещено: подмена ID по sequence и наоборот, автоподмена инструмента, сортировка/ремонт отчёта, построение конверта до завершения проверок, трактовка отсутствия доказательства как разрешения).

**Не изменялось (проверено):** сигнатура `provision()`; `HistoricalProvisioningOutcome/Provenance`/`HistoricalDatasetDeliveryWindowSource` (кроме добавления read-only ссылки `self._report` в конструктор wiring — тот же замороженный объект, который уже удерживает источник); провайдер и контракт TC-2; Stage B/C; все защищённые пакеты.

**Ветви-защитная глубина.** Ветки `BOUND_EVENT_DUPLICATE`, `BOUND_EVENT_EPOCH_MISMATCH`, `BOUND_EVENT_NOT_BAR_CLOSED` при чистом provenance недостижимы [FACT-анализ]: источник проверяет `event_type == BAR_CLOSED` и `stream_epoch == report.stream_epoch` для КАЖДОЙ записи всех инструментов (wiring `_verify_report_records`), а дубликат `event_id` глобально запрещён тем же конвейером; wiring дополнительно сверяет `report.stream_epoch == request.stream_epoch`. Они сохранены как fail-closed-глубина (например, против мутации разделяемых объектов между чтением источника и сканированием). Поэтому сценарии D/F отказывают через provenance-канал (см. §5) — отказ гарантирован, конверт не строится.

---

## 5. Каналы отказов и adversarial-тесты (A–J)

Канал отказа каждого сценария зафиксирован точно; все тесты проверяют результат/отказ (тип исключения и его причину, либо типизированный INVALID-исход и отсутствие конверта), а не вызов приватной функции.

| Сценарий | Канал отказа | Причина |
|---|---|---|
| A: подмена ID (id seq 5, sequence 4) | typed exception wiring, ДО провайдера | `BOUND_EVENT_SEQUENCE_MISMATCH` |
| B: подмена sequence (id seq 4, sequence 5) | typed exception wiring, ДО провайдера | `BOUND_EVENT_SEQUENCE_MISMATCH` |
| C: bound event чужого инструмента (валидная привязка запрошенного) | typed exception wiring, ДО провайдера | `BOUND_EVENT_INSTRUMENT_MISMATCH` |
| C′: чужая identity запроса (unknown instrument; существующий тест Stage D) | provider INVALID (режим Stage D сохранён) | `UNKNOWN_INSTRUMENT` |
| D: bound event чужой эпохи | provider INVALID (provenance-канал) | `RECORD_EPOCH_MISMATCH`; wiring-ветка — защитная глубина |
| E: отсутствующий bound event | typed exception wiring, ДО провайдера | `BOUND_EVENT_NOT_FOUND` |
| F: дубликат event_id (даже при совпадении всех полей) | provider INVALID (provenance-канал, I-6) | `DUPLICATE_EVENT`; wiring-ветка — защитная глубина |
| G1: типы входа (`True`/`"2"`/`2.0`/`-1`/`None`) | typed exception wiring (структурный, TC-2) | `WIRING_IDENTITY_STRUCTURE_INVALID` |
| G2: `sequence_number=True` в matched-записи при чистом provenance | typed exception wiring, ДО провайдера | `BOUND_EVENT_MALFORMED` |
| H: корректная пара | PROVISIONED (положительный контроль) | — |
| I: no-lookahead при корректной привязке | окно = строго `<`; `bar(0)` → `HistoricalContextLookaheadError` | — |
| J: отказы без побочных эффектов | нет конверта; dataset/report байт-неизменны; состояние не отравлено | — |

**Новые тесты (ровно 14, файл `exit_glue/tests/test_historical_context_wiring.py`; счётчик файла: 48 → 62):**

1. `test_correction01_a_substituted_id_refused` [INTEGRATION] — реальные объекты HE-1/HE-2 (dataset из tmp_path CSV + DeliveryReport реального драйвера); подмена ID → отказ, `BOUND_EVENT_SEQUENCE_MISMATCH`; detail содержит упоминание sequence.
2. `test_correction01_b_substituted_sequence_refused` [INTEGRATION] — подмена sequence → `BOUND_EVENT_SEQUENCE_MISMATCH`, detail содержит `repr` реального event_id.
3. `test_correction01_c_foreign_instrument_refused` [INTEGRATION] — двухинструментальный набор (sber/gazp), реальный gazp-event при запросе sber → `BOUND_EVENT_INSTRUMENT_MISMATCH`, detail называет чужой инструмент.
4. `test_correction01_d_foreign_epoch_refused` [CONTRACT-SIM] — запись epoch=2 → INVALID-исход, `RECORD_EPOCH_MISMATCH` в reason, `context is None`.
5. `test_correction01_e_missing_bound_event_refused` [INTEGRATION] — сфабрикованный id → `BOUND_EVENT_NOT_FOUND`, detail содержит id.
6. `test_correction01_e_sim_missing_bound_event_refused` [CONTRACT-SIM] — та же ветка на симуляции формы (provenance чист, пары нет) → `BOUND_EVENT_NOT_FOUND`.
7. `test_correction01_f_duplicate_bound_event_refused` [CONTRACT-SIM] — две ПОЛНОСТЬЮ идентичные записи (один event_id) → INVALID-исход, `DUPLICATE_EVENT`, `context is None`.
8. `test_correction01_g_request_type_refusals` [INTEGRATION] — `bound_event_sequence ∈ {True, "2", 2.0, -1, None}` → пять отказов `WIRING_IDENTITY_STRUCTURE_INVALID` (bool не int; коэрция отсутствует).
9. `test_correction01_g_record_bool_sequence_refused` [CONTRACT-SIM] — `sequence_number=True` в matched-записи при provenance-чистом отчёте (источник не типизирует поля записи) → `BOUND_EVENT_MALFORMED`; `True == 1` не проходит как sequence 1.
10. `test_correction01_h_positive_control_provisioned` [INTEGRATION] — корректная пара (seq 4) → PROVISIONED; окно `(1,2,3)`, закрытие зеркала CSV, `COMPLETE`, identity прогона, self-hash конверта пересчитан.
11. `test_correction01_i_no_lookahead_with_authentic_binding` [INTEGRATION] — при корректной привязке окно `(1,2,3)` при bound seq 4: ни один бар с `sequence >= 4` не включён; все бары `< bound_event.sequence_number`; `context.bar(0)` → `HistoricalContextLookaheadError` (TC-2).
12. `test_correction01_j_no_side_effects_on_refusal` [INTEGRATION] — снапшот `(event_id, sequence_number, instrument_id, stream_epoch, event_type, close)` всех записей + `status` + `dataset_sha256` до отказа; после отказа — байт-равенство; затем корректный provision успешен и provenance равен свежему wiring'у (состояние не отравлено).
13. `test_correction01_j_sim_no_state_poisoning` [CONTRACT-SIM] — отказ → последующий корректный provision идентичен свежему wiring (as_jsonable + provenance).
14. `test_correction01_sim_substituted_pair_refused` [CONTRACT-SIM] — ветка `BOUND_EVENT_SEQUENCE_MISMATCH` на симуляции формы.

Уровни: [INTEGRATION] — реальные `HistoricalDataSource`/`HistoricalEventDriver`/`DeliveryReport`; [CONTRACT-SIM] — duck-typed симуляции формы для adversarial-ветвей (как в существующей матрице Stage D). Ни один существующий тест не изменён и не удалён [FACT: diff тестового файла — только добавление импортов и нового блока].

---

## 6. Регрессия и доказательства

**Команды (все: `python3 -B -m pytest <набор> -q --no-header -p no:cacheprovider`; рабочая директория — корень репозитория):**

1. Целевые наборы:
   - `exit_glue/tests/` → **85 passed** (exit=0): HC wiring 62 (48 существующих + 14 новых) + position wiring 23.
   - `exit_contracts/tests/` → **354 passed** (exit=0) — Stage B/C/D контракты, провайдеры, import-boundaries без изменений.
2. Полная доступная регрессия репозитория (14 принятых наборов + verification):

| Набор | Результат (exit=0) |
|---|---|
| `historical_engine/tests` | 553 passed |
| `decision_engine/tests` | 180 passed |
| `decision_stream/tests` | 62 passed |
| `signal_interpretation/tests` | 53 passed |
| `risk_gate/tests` | 93 passed |
| `virtual_position/tests` | 207 passed |
| `virtual_execution/tests` | 312 passed |
| `audit_ledger/tests` | 145 passed |
| `execution_audit_glue/tests` | 54 passed, 3 warnings (pre-existing) |
| `runtime_orchestration/tests` | 85 passed |
| `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests` | 159 passed, 1 skipped |
| `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests` | 150 passed |
| `exit_contracts/tests` | 354 passed |
| `exit_glue/tests` | 85 passed |
| `verification/h7_5_gate2_pre/tests` | 89 passed |
| `verification/h7_6_r2` | 108 passed, 9 skipped |
| `verification/h7_6_r3` | 259 passed, 11 skipped |
| `verification/h7_6_r4` | 218 passed, 5 skipped |
| `verification/h7_6_r5` | 128 passed, 7 skipped |
| `verification/h7_6_r6` | 106 passed, 2 skipped |
| `verification/h7_6_r7` | 82 passed, 1 skipped |
| `verification/h7_6_r8` | 39 passed |
| **Итого** | **3 521 passed + 36 skipped + 0 failed, 0 errors** |

3. **Delta к baseline `488bea95`:** ровно **+14 passed** (новые CORRECTION-01 тесты); все прочие счётчики идентичны baseline (12 принятых пакетов: 2 053+1skipped — совпадает с записью HE-P15/Stage D; exit_contracts 354 — без изменений; exit_glue 71 → 85). Ни один тест не изменён, не удалён, не помечен skip/xfail.
4. **Скрытых skipped нет:** 36 skips раскрыты — 35 Windows-gated (`REAL_WINDOWS_ONLY`) в `verification/h7_6_r2..r7` и 1 в H.2-пакете; xfail отсутствует. `durable_persistence` in-package тестов не имеет (защита — в `verification/h7_6_r2..r8`, выполнены выше).
5. **Импортные и AST boundary проверки:** выполнены в составе наборов — `exit_glue/tests/test_historical_context_wiring.py::test_wiring_ast_import_allowlist / test_wiring_ast_no_forbidden_roots / test_wiring_ast_no_broker_network_io / test_wiring_ast_no_clock_no_random_no_bec / test_wiring_ast_stage_d_graph_acyclic / test_wiring_runtime_fresh_import_direction` (модуль не получил ни одного нового импорта; рантайм-проба чистого интерпретатора зелёная) + полный `exit_contracts/tests/test_import_boundaries.py` (в составе 354).
6. **No-lookahead и provenance:** HC-P-2/HC-P-8-линейка (существующая) + новые I-тесты — зелёные; provenance-конвейер источника выполняется на каждом provisioning (шаг 1 проверки) и повторно провайдером.
7. Логи прогонов: `/home/z/my-project/scripts/out/hep16d_correction01_regression.txt` (вне репозитория; сводка — в этом отчёте).

---

## 7. Манифесты SHA-256 и неизменность вне allowlist

Метод: `sha256sum` всех 1 053 tracked-файлов рабочего дерева; для двух allowlist-файлов "before" взят из blob коммита `488bea95` (`git show`), для остальных рабочий файл байт-идентичен baseline (`git status --porcelain` показывает ровно 2 изменённых файла — машинная проверка совпадает с allowlist). "After" — то же дерево + новый отчёт. Полные манифесты: `manifest_before.txt` / `manifest_after.txt` (вне репозитория; каждый — 1 053/1 054 строки).

**Изменённые (ровно allowlist):**

| Файл | SHA-256 (после; baseline-значение — в manifest_before.txt) |
|---|---|
| `exit_glue/historical_context_wiring.py` | `c91d468877434e97b938fef7d7805ec66f3f37043a42d62e0d6a39f0bdc4ec3c` |
| `exit_glue/tests/test_historical_context_wiring.py` | `eb594c6ccfc889a65387fcb3a5155c285336e5568ec9aea845fb5cbc96e9ce7d` |

**Добавлен (ровно 1):** `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/HE_P16_STAGE_D_CORRECTION_01_REPORT.md` (этот файл; собственный SHA-256 фиксируется в сопроводительном ответе поставки — само-хеш недостижим: любая правка текста меняет значение).

**Удалены:** 0. **Изменения вне allowlist:** 0 (машинная проверка `changed == allowlist, added == [report], deleted == []` — зелёная).

Машинный вывод проверки области (финальные SHA трёх файлов поставки приводятся в сопроводительном ответе и в manifest_after.txt).

---

## 8. Соблюдение ограничений

- Не изменены: `exit_contracts/historical_context.py`, `exit_contracts/providers/historical_context_provider.py`, Stage B/C файлы, `HistoricalEventDriver`, `HistoricalDataset`, `DeliveryReport/DeliveryRecord`, VPM, Decision Engine, стратегические блоки, H.2/H.3/H.5, execution/audit, production composition roots [FACT: манифесты §7].
- Не создано: новый контракт HistoricalContext, альтернативная модель DeliveryReport, Stage E/F/G файлы, торговая семантика/пороги/условия, порядок обработки событий.
- Публичные интерфейсы Stage D сохранены: сигнатура `provision()` не менялась (новые причины отказа — расширение закрытого словаря диагностики, не изменение интерфейса; необходимость — требование ТЗ «typed refusal»).
- No-lookahead/причинность: окно строится только по строго предшествующим принятым записям provenance-чистого отчёта; якорь теперь доказан как реальное принятое событие.
- Не выполнялись: commit/push/PR/merge; Stage E/F/G не начинались; Stage D самостоятельно не объявляется принятым; baseline не менялся; allowlist не расширялся.
- Тесты и типизация: bool не принимается вместо int на входе запроса (TC-2) и в matched-записи отчёта (новый guard); пустые ID и некорректные значения → отказ.

**Статус: COMPLETE — поставка готова к независимой проверке.**
