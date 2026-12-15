# HE-P17 R1 — TEST QUALITY AUDIT (полный аудит новых тестов S01–S25)

**Задание:** HE-P17 R1 — EVIDENCE CORRECTION & INTEGRATION BOUNDARY VALIDATION (§3).
**База:** origin/main @ `3d8b3e6f0db377e0f0c7a8ab97cf65651eb56c5c` (совпадает с ожидаемой базой задания; рабочее дерево чистое до изменений).
**Объект аудита:** `historical_engine/tests/test_hep17_end_to_end_integration.py` (S01–S20) + `historical_engine/tests/test_hep17_determinism.py` (D1–D5) — РОВНО 25 новых тестов HE-P17 (нумерация S01–S25 задания соответствует 20 E2E-сценариям §9 + 5 сценариям детерминизма §10).
**Метод:** построчное чтение каждого теста + сверка каждого утверждения с фактическим production-контрактом (event_driver.py, virtual_integration.py, data_source.py, results.py, exit_contracts/historical_context.py, exit_contracts/providers/historical_context_provider.py, exit_glue/historical_context_wiring.py, virtual_execution/{engine,composition}.py, runtime_orchestration/bar_source.py) + обязательные поиски §3.

Статусы после R1: **ИСПРАВЛЕН/УСИЛЕН** означает, что тест переписан (см. CORRECTIONS §2), перезапущен и зелёный; **ПОДТВЕРЖДЁН** — аудит дефектов не выявил, тест оставлен без изменений.

---

## 1. Сводная таблица аудита (Test ID → Production component → связь → evidence type → defect → result)

Evidence type (словарь задания §3):
- **REAL_INTEGRATION** — тест исполняет РЕАЛЬНУЮ цепочку production-компонентов и проверяет фактический результат;
- **PRODUCTION_COMPONENT** — вызывается реальный production-компонент (один/несколько), но цепочка не сквозная;
- **MOCK_ONLY** — подмена всей/существенной части цепочки подменами;
- **CONTRACT_ONLY** — проверка контракта на уровне принятого API без живого pipeline;
- **NOT_PROVEN** — утверждение не доказывается тестом.

| Test ID | Production component(s) | Проверяемая связь | Evidence type | Defect (до R1) | Result (после R1) |
|---|---|---|---|---|---|
| S01 (стр. 391) | HistoricalDataSource, VirtualIntegrationBuilder, HistoricalEventDriver, ExecutionCompositionRoot (audit-only), AuditLedger, Coordinator, HistoricalRunResultsCollector | Data → Delivery → Processing → audit-only Execution → Ledger → Result на одном событии | REAL_INTEGRATION | нет | ПОДТВЕРЖДЁН: фактические статусы/счётчики/chain VERIFIED/записи слоёв; отсутствие order_created/fill_created проверено по реальному журналу |
| S02 (стр. 429) | HistoricalEventDriver (план), DeliveryReport | порядок доставки = детерминированный план (event_time монотонный; sequence 1..N по потокам) | REAL_INTEGRATION | нет | ПОДТВЕРЖДЁН (16 событий; проверка фактических sequence) |
| S03 (стр. 450) | HistoricalEventDriver (FIGI tie-break) | равный event_time → лексикографический FIGI-порядок | REAL_INTEGRATION | нет | ПОДТВЕРЖДЁН |
| S04 (стр. 472) | HistoricalContextFactory (TC-2) | строгое `sequence < bound` (no-lookahead), typed refusal | CONTRACT_ONLY (TC-2 не в production pipeline — граница G01) | нет | ПОДТВЕРЖДЁН (typed HistoricalContextLookaheadError; метка честная: не сквозная) |
| S05 (стр. 505) | HistoricalDataSource, VirtualIntegration*, HistoricalEventDriver, HistoricalContextWiring + HistoricalContextProvider + TC-2 | provisioning окна ТОЛЬКО по instrument_id запроса; provenance баров | REAL_INTEGRATION (pipeline+wiring) / граница G01 задокументирована | **ДЕФЕКТ D1:** принадлежность баров инструменту доказывалась только набором figi в report.events и фильтром по instrument_id — сам конверт не проверялся; данные инструментов были неразличимы по значениям | **ИСПРАВЛЕН/УСИЛЕН:** проверяется РЕАЛЬНЫЙ HistoricalContext (provider_status, identity, bound event, sequence-префикс потока, совпадение каждого бара ПО ЗНАЧЕНИЯМ с барами FIGI_A и несовпадение с FIGI_B — набор собран с разными ценовыми уровнями; отсутствие отражения записей другого инструмента). Архитектурное ограничение (нет FIGI-поля в TC-2) зафиксировано в докстринге, контракт не расширялся |
| S06 (стр. 599) | HistoricalContextWiring (+ HistoricalContextProvider) | provisioning под чужой stream_epoch — отказ до провайдера | REAL_INTEGRATION (pipeline+wiring) / граница G01 | **ДЕФЕКТ D2:** `pytest.raises(Exception)` + строковый поиск "STREAM_EPOCH_MISMATCH" в тексте; вызов провайдера не проверялся | **ИСПРАВЛЕН/УСИЛЕН:** `pytest.raises(HistoricalContextProvisioningError)`, точное равенство `reason == WIRING_STREAM_EPOCH_MISMATCH` (закрытый словарь), локализация в detail, счётчик провайдера == 0, outcome не существует |
| S07 (стр. 634) | HistoricalContextWiring (CORRECTION-01 authenticity) | подмена event ID — отказ до провайдера | REAL_INTEGRATION / граница G01 | **ДЕФЕКТ D3:** `pytest.raises(Exception)` + `("AUTHENTICITY" in str) or ("BOUND_EVENT" in str)` — дизъюнкт строк допускал ложный PASS; провайдер/частичный context не проверялись | **ИСПРАВЛЕН/УСИЛЕН:** typed refusal с точным `reason == WIRING_BOUND_EVENT_NOT_FOUND`; forged_id в detail; счётчик провайдера == 0; частичный context невозможен (исключение до outcome) |
| S08 (стр. 668) | HistoricalContextWiring | пара (event_id, sequence) == ровно одно принятое событие | REAL_INTEGRATION / граница G01 | **ДЕФЕКТ D4:** `pytest.raises(Exception)` БЕЗ проверки reason; обратная подмена (чужой ID + sequence исходного) не проверялась | **ИСПРАВЛЕН/УСИЛЕН:** оба направления подмены в пределах одного инструмента; точное `reason == WIRING_BOUND_EVENT_SEQUENCE_MISMATCH` в каждом; счётчик провайдера == 0 |
| S09 (стр. 710) | AuditLedger.observe_many (дедуп), HistoricalExecutionSink (H3_REJECTED) | дубликат не даёт двойного результата | REAL_INTEGRATION | нет | ПОДТВЕРЖДЁН: chain не растёт; повтор через штатный sink отклоняется typed reason (проверяется реальный reason_codes, не строка) |
| S10 (стр. 748) | HistoricalContextFactory (TC-2) | гэпы сохраняются; без сортировки/синтеза; INSUFFICIENT_HISTORY | CONTRACT_ONLY | нет | ПОДТВЕРЖДЁН (typed отказы на нарушение порядка; INSUFFICIENT_HISTORY на заявленный минимум) |
| S11 (стр. 790) | HistoricalContextWiring/Provider, HistoricalDataSource | некорректный bound event → fail-closed; пустая история | REAL_INTEGRATION / граница G01 | **ДЕФЕКТ D5:** `pytest.raises(Exception)` ×2 без reason; **ДЕФЕКТ D6:** мёртвый код `empty = build_dataset(...) if False else None`; ветвь «чужая epoch» не проверялась; ветвь «чужой инструмент» не проверялась; провайдер/context/side effects не проверялись | **ИСПРАВЛЕН/УСИЛЕН:** 6 ветвей с точными typed исходами (1: BOUND_EVENT_NOT_FOUND; 2: BOUND_EVENT_SEQUENCE_MISMATCH; 3: чужая epoch записи → провайдер вызван ровно 1 раз и возвращает typed INVALID SOURCE_PROVENANCE_INVALID/RECORD_EPOCH_MISMATCH, context is None; 4: BOUND_EVENT_INSTRUMENT_MISMATCH; 5: реальный отказ источника reason_code='empty_dataset'; 6: = ветви 1–2), счётчик провайдера по каждой стадии, side-effect гейт (журналы/ledger не менялись) |
| S12 (стр. 923) | HistoricalEventDriver + инъекция отказа на границе sink | ошибка обработки → STOPPED_DELIVERY_ERROR, не ложный DELIVERED | REAL_INTEGRATION (инъекция на границе, помечена) | нет | ПОДТВЕРЖДЁН: фактические статусы/счётчики (5/16), stop_error |
| S13 (стр. 954) | H7.5 стек (H75Stack: ExecutionCompositionRoot/Engine — РЕАЛЬНЫЕ компоненты, execution_enabled=True) | VirtualFill.order_id ↔ реальный VirtualOrder | PRODUCTION_COMPONENT (отдельный тестовый контур H7.5; исторический вход НЕ подключён — граница G02) | нет (в докстринге контур помечен) | ПОДТВЕРЖДЁН: связь проверяется по фактическим записям журнала (order_sha256/runtime_instance_id) |
| S14 (стр. 996) | H7.5 стек | повторный VirtualFill не создаёт двойного исполнения | PRODUCTION_COMPONENT (контур H7.5) | нет | ПОДТВЕРЖДЁН |
| S15 (стр. 1040) | H7.5 стек (ExecutionPrice) | OWNER_EXPLICIT / LATER_EVENT, без slippage/rounding | PRODUCTION_COMPONENT (контур H7.5) | нет | ПОДТВЕРЖДЁН |
| S16 (стр. 1071) | AuditLedger, Coordinator, ExecutionJournal | EXECUTION-записи chain ↔ фактический ExecutionJournal; watermark | REAL_INTEGRATION | нет | ПОДТВЕРЖДЁН: record_sha256-множества равны; повторный deliver пуст; watermark == len-1 |
| S17 (стр. 1096) | AuditLedger (инъекция отказа записи на границе), VirtualHistoryRunner | отказ записи аудита не маскируется | REAL_INTEGRATION (инъекция на границе, помечена) | нет | ПОДТВЕРЖДЁН: chain VERIFIED; finalize_audit отказывается (MISMATCH); повторный прогон на новой сборке успешен |
| S18 (стр. 1146) | HistoricalDataSource, HistoricalContextFactory (TC-2) | пустая история не превращается в фиктивные данные | REAL_INTEGRATION (источник) + CONTRACT_ONLY (TC-2) | **ДЕФЕКТ D7 (критический):** `assert context.status == COMPLETE if False else True` — всегда-истинное утверждение; статус не проверялся вообще; остальные поля конверта не проверялись; некорректный bound event не проверялся | **ИСПРАВЛЕН/УСИЛЕН:** статус = COMPLETE следует ИЗ КОНТРАКТА фабрики (None-порог → COMPLETE при любой длине серии, документировано в HistoricalContextFactory.build); заявленный порог → INSUFFICIENT_HISTORY + require_complete() → HistoricalContextInsufficientError; полный конверт поле-за-полем (identity/bound event/версия/None-границы/self-hash ATD-9); bar(-1) на пустом окне → typed отказ; пустой event_id → typed refusal фабрики |
| S19 (стр. 1222) | полный стек ×2 сборки | независимость прогонов | REAL_INTEGRATION | нет | ПОДТВЕРЖДЁН |
| S20 (стр. 1252) | полный стек + HE-4 | provenance end-to-end (dataset→events→journals→chain→result) | REAL_INTEGRATION | нет | ПОДТВЕРЖДЁН: 5 ступеней сверяются по фактическим хешам/ID |
| D1 (стр. 71 дет.) | полный стек | два прогона бит-в-бит | REAL_INTEGRATION | нет | ПОДТВЕРЖДЁН |
| D2 (стр. 116) | полный стек | разные каталоги → идентичный результат | REAL_INTEGRATION | нет | ПОДТВЕРЖДЁН |
| D3 (стр. 85) | HistoricalDataSource + стек | перестановка spec-порядка → идентичный dataset/report | REAL_INTEGRATION | нет | ПОДТВЕРЖДЁН |
| D4 (стр. 132) | HE-4 collector | пересбор → тот же result_sha256; formula hash | REAL_INTEGRATION | нет | ПОДТВЕРЖДЁН (hash formula — независимый пересчёт canonical_sha256, не «ожидание тем же кодом») |
| D5 (стр. 153) | полный стек | отсутствие wall-clock в business-результате | REAL_INTEGRATION | нет | ПОДТВЕРЖДЁН (закрытый набор из 16 полей DeliveryReport + запрет имён в result payload) |

Итог: **25 тестов; 6 исправлено/усилено (S05, S06, S07, S08, S11, S18); 19 подтверждены без дефектов; MOCK_ONLY — 0; NOT_PROVEN — 0.**

---

## 2. Что именно было исправлено (CORRECTIONS)

| ID | Тест | Дефект до R1 | Исправление после R1 | Почему ожидание следует из контракта (не подобрано под результат) |
|---|---|---|---|---|
| D1 | S05 | принадлежность баров инструменту доказывалась только `report.events` (figi-множество + фильтр instrument_id); сам HistoricalContext не проверялся; данные A/B неразличимы по значениям | полный независимый аудит РЕАЛЬНОГО конверта: provider_status/identity/bound event/sequence-префикс/совпадение значений с барами FIGI_A и несовпадение с FIGI_B (набор с разными ценовыми уровнями); запрет отражения записей другого инструмента | Сверка значений выполняется тестом против dataset.bars(figi) — независимого источника, не против report.events; набор данных собирается тестом локально с разными уровнями цен |
| D2 | S06 | `pytest.raises(Exception)`; строковый поиск в тексте | typed: `HistoricalContextProvisioningError`, `reason == WIRING_STREAM_EPOCH_MISMATCH` | Причина — закрытый словарь wiring (exit_glue/historical_context_wiring.py:111, сверка request vs report epoch в provision, шаг 2, ДО провайдера) |
| D3 | S07 | `pytest.raises(Exception)` + дизъюнкт строк `AUTHENTICITY or BOUND_EVENT` | typed: точный `reason == WIRING_BOUND_EVENT_NOT_FOUND` | CORRECTION-01: ровно одна запись по event_id по всему отчёту; 0 → NOT_FOUND (wiring:781-786) |
| D4 | S08 | `pytest.raises(Exception)` без reason; одно направление подмены | оба направления; точный `reason == WIRING_BOUND_EVENT_SEQUENCE_MISMATCH` | Сверка matched-записи по паре (id→запись→sequence) — wiring:843-850 |
| D5 | S11 | `pytest.raises(Exception)` ×2 без reason; 2 из 6 ветвей отсутствовали | 6 ветвей с точными typed исходами и счётчиком провайдера | Ветвь 3 (чужая epoch записи): контракт wiring — provenance-конвейер fail-closed до scan'а подлинности; провайдер на тех же замороженных объектах возвращает typed INVALID (provider `_source_failure`: SOURCE_PROVENANCE_INVALID → INVALID, context=None) — проверено фактическим исполнением |
| D6 | S11 | мёртвый код `empty = build_dataset(...) if False else None` + мёртвый импорт HistoricalDataset | удалён; пустой dataset создаётся предусмотренным способом (write_csv rows=[] → source.load → DataSourceRecordError reason_code='empty_dataset') | Отказ — фактический production-отказ источника (data_source.py:1021) |
| D7 | S18 | `assert context.status == COMPLETE if False else True` — тавтология; статус не проверялся | прямой assert статуса + INSUFFICIENT_HISTORY-ветка + полный конверт поле-за-полем + typed отказы bar(-1)/пустой event_id | `HistoricalContextFactory.build` docstring: «None = порог ещё не заявлен (статус COMPLETE при любой длине серии)»; INSUFFICIENT_HISTORY только при min_bars_required >= len (historical_context.py:449-515) |
| D8 | S05–S11/S18 (файл) | мёртвые импорты `audit_ledger as al`, `execution_audit_glue as eag` (не использовались) | удалены | — |

Дополнительно: заголовок модуля дополнен разделом «HE-P17 R1 (EVIDENCE CORRECTION)» с перечнем усилений.

---

## 3. Обязательные поиски §3 — результаты (оба файла HE-P17)

| Паттерн | S-файл (после R1) | D-файл | Комментарий |
|---|---|---|---|
| `if False else True` | **0** (было 1 — S18) | 0 | исправлен |
| `if False else None` | **0** (было 1 — S11) | 0 | исправлен |
| `or True` | 0 | 0 | — |
| `assert True` | 0 | 0 | — |
| пустые assertions (`assert <переменная>` без сравнения) | 0 | 0 | все assert-ы — сравнения/типовые проверки |
| `pytest.raises(Exception)` | **0** (было 4) | 0 | заменены на typed |
| `pass` в теле тестов | 0 | 0 | — |
| `xfail` / `pytest.mark.skip` | 0 | 0 | — |
| проверки, не связанные с результатом production-вызова | 0 | 0 | каждый assert относится к фактическому объекту (report/outcome/context/journal/ledger/result) |
| «ожидаемый результат формируется тем же кодом, который проверяется» | 0 | 0 | D4: hash formula проверяется НЕЗАВИСИМЫМ пересчётом canonical_sha256 (тестируемая функция collect не участвует в ожидании); S18 self-hash — независимая функция recomputed_historical_context_sha256 |

Примечание: совпадения в комментариях-докстрингах (описание исправлений) — не код.

---

## 4. Ответы на обязательные вопросы §3 по каждому тесту

- **Что именно доказывает тест / какой production-компонент вызывается / реальная ли интеграция** — колонки 2–4 таблицы §1. Для каждого теста в докстринге указана доказываемая связь (правило файла сохранено).
- **Проверяется ли фактический результат** — да, во всех 25: статусы/счётчики/хеши/записи журналов/typed reasons, а не факт «код не упал».
- **Always-true assertions** — 1 найдена (S18), исправлена; после исправления — 0 (скрипт-проверка §3).
- **Мёртвый код** — 2 находки в S-файле (S11 dead assignment, 2 мёртвых импорта), исправлены; посторонние находки в чужих (предыдущие стадии) наборах — см. HE_P17_R1_ASSERTION_AUDIT.md §3.
- **Широкие исключения** — 4 найдено (S06/S07/S08/S11), заменены на typed; после исправления — 0.
- **Mock-only подмена всей цепочки** — 0: подменяемых объектов нет; инъекции S12/S17 — управляемые отказы НА ГРАНИЦЕ (sink/ledger-носитель), pipeline не подменяется (реальные журналы/chain/сверка). `install_provider_call_counter` — тестовый счётчик-наследник РЕАЛЬНОГО провайдера (поведение делегируется), не подмена.
- **Заявляет ли тест больше, чем проверяет** — исправлено в 6 усиленных тестах: теперь докстринги S05–S11/S18 перечисляют проверяемые утверждения 1-в-1 с assert-ами. Метки «сквозная интеграция» отсутствуют там, где интеграции нет (S04/S10 — CONTRACT_ONLY; S13–S15 — отдельный контур H7.5).

---

## 5. Связь с LEVEL-структурой (§12 задания)

Тесты размечены по уровням доказательств (см. HE_P17_R1_G01_BOUNDARY.md §6 и обновлённый HE_P17_INTEGRATION_TEST_MATRIX.md):
- **LEVEL A** (Data/Delivery/identity/ordering): S01–S03, S09, S12, S19, S20, D1–D5 — REAL_INTEGRATION;
- **LEVEL B** (Historical Context, TC-2/Stage D): S04–S08, S10, S11, S18 — REAL_INTEGRATION для пары «pipeline→wiring», но СА TC-2 в production pipeline не подключён (G01) — все утверждения LEVEL B помечены как проверенные на принятом provisioning-механизме, НЕ как production-интеграцию;
- **LEVEL C** (Virtual Execution): S13–S15 — PRODUCTION_COMPONENT на отдельном тестовом стеке H7.5 (G02); S01/S16/S20 — audit-only исполнение в историческом контуре (без fills);
- **LEVEL D** (Audit/Determinism): S16, S17, S09 (дедуп), D1–D5.
