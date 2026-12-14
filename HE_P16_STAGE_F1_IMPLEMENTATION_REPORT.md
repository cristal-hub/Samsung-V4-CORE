# HE-P16 — STAGE F1 IMPLEMENTATION REPORT
# EVENT CERTIFICATION + BAR PROGRESSION INTEGRATION

**Статус: ВЫПОЛНЕНО И ПРОВЕРЕНО (не объявляется «завершённым» без приложенных доказательств: тесты и аудит приложены, все гейты пройдены).**
**HEAD на начало и конец работ: `a747ab68dcf0587df845b9db629cc23011b76a26` (не менялся; commit/push/PR/merge не выполнялись — по ТЗ).**
[Correction 02: значение — baseline поставки F1 (историческое); текущий HEAD на момент проверки Correction 02 — `237f82df03a3c8516d63807ad1766741adfdf70e` — см. HE_P16_STAGE_F1_CORRECTION_02_REPORT.md.]
**Режим проекта: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY.**

---

## 1. Объём работ (строго по ТЗ Stage F1)

Реализован ТОЛЬКО Stage F1 — минимальный интеграционный слой «событие → сертификат → носитель → RuntimeState → строгий restore → пост-фактум сверка». F2 (Composition Call Sites / PositionContextWiring) и F3 (Post-run Parity Harness) НЕ реализованы, композиция не тронута.

### 1.1 Поставляемые файлы (ровно 9 новых; ни один существующий файл не изменён)

| Файл | Назначение |
|---|---|
| `historical_engine/event_certification.py` | ЕДИНСТВЕННЫЙ доверенный producer `CertifiedAcceptedEvent` (F0-OD-B): `certify_accepted_bar_closed` + закрытый словарь 14 причин отказа |
| `historical_engine/carrier_integration.py` | Контур носителя `BarProgressionCarrierRuntime` (build_initial / advance через Stage E codec / persist в RuntimeState.blocks / строгий restore), `CertifiedProgressionSink` (sink штатного HE-2 драйвера), `correlate_delivery_report` (F0-OD-C вариант C1); закрытый словарь 22 причин отказа |
| `historical_engine/tests/stage_f1_fixtures.py` | Детерминированные фабрики реального контура ([FIXTURE], прецедент Stage B) |
| `historical_engine/tests/test_stage_f1_import_boundaries.py` | AST-границы импорта + монополия producer'а (16 тестов) |
| `historical_engine/tests/test_stage_f1_certification.py` | Producer: связка DispatchOutcome ↔ RuntimeEvent + adversarial (20 тестов) |
| `historical_engine/tests/test_stage_f1_carrier_runtime.py` | Контур: атомарность/согласованность (16 тестов) |
| `historical_engine/tests/test_stage_f1_restore_tampering.py` | Строгий restore + tampering (15 тестов) |
| `historical_engine/tests/test_stage_f1_delivery_correlation.py` | Корреляция: пропуски/лишние/identity (17 тестов) |
| `historical_engine/tests/test_stage_f1_driver_end_to_end.py` | Полная цепочка §15, детерминизм, рестарт (3 теста) |

**Итого: 87 новых тестов.** Имена файлов закреплены allowlist'ом этапа (прецедент Stage E: потребители импортируют подмодуль напрямую; `historical_engine/__init__.py` НЕ расширялся — protected surface HE-1 сохранена).

---

## 2. Главная доказуемая цепочка (ТЗ §15) — поузловая карта доказательств

| Звено | Доказательство |
|---|---|
| ① Фактический RuntimeEvent | События порождает штатный `InMemoryBarSource`/план HE-2 драйвера; тесты не конструируют события для «самоподачи» в carrier |
| ② Успешный DispatchOutcome | РЕАЛЬНАЯ обработка `SequentialEventLoop.run` → `EventDispatcher.dispatch` → `RuntimeInstance.process_event` (dispatcher.py: значения принимаются, не пересчитываются — R-6) |
| ③ Доверенный producer | `certify_accepted_bar_closed` — единственный сайт конструирования `CertifiedAcceptedEvent` во всей production-поставке (AST-тест по всем production-деревьям); принимает только реальные RuntimeEvent/DispatchOutcome/RuntimeInstance |
| ④ Неизменённый Stage E carrier | `BarProgressionCodec.advance` — без изменений (защищённый файл, SHA подтверждён); инкремент/identity/идемпотентность — внутри носителя |
| ⑤ RuntimeState persistence | `with_committed_event` с persisted-формой документа в `blocks[block_instance_id]` — атомарный коммит «событие ↔ carrier state» (прецедент S-23) |
| ⑥ Строгий restore | `validate_snapshot_envelope` (штамп H.2) → status ACTIVE → identity равенство → rebuild + integrity_check → эпоха → зеркало курсора H.3 → `BarProgressionCodec.restore` с полным expected_* → `StateDocumentCodec.load` |
| ⑦ Совпадение сертифицированного потока с фактическим | `correlate_delivery_report`: лента побитово == записи DELIVERED-отчёта (event_id/sequence/instrument/epoch/type, порядок = порядок сертификации) |
| ⑧ Пост-фактум сверка с DeliveryReport | T-02 + корреляционные adversarial-тесты (см. §4, п.5) |

---

## 3. Связка DispatchOutcome ↔ RuntimeEvent (главное техническое решение)

По прецеденту H.6 (`DecisionInputAdapter._read_trace`, decision_input.py) успешный исход обязан быть подтверждён append-only журналом экземпляра (`execution_trace`, instance.py:756-788; запись дописывается ТОЛЬКО после фактического коммита — instance.py:520-530):

* producer требует РОВНО ОДНУ запись журнала с ПОЛНЫМ набором журнальных полей события: **(kind="event", event_id, sequence_number, event_type, event_time, source, stream_epoch, state_version_after == outcome.state_version_after)**;
* это связывает исход с **ТЕМ ЖЕ САМЫМ событием**, а не с «похожей записью»: подмена с тем же event_id/sequence, но другим `event_time`/`source`, совпадения не даёт (тесты `test_f1_substituted_event_same_id_other_event_time_refused`, `..._other_source_refused`; с 6-польной сверкой такие подмены проходили бы — усиление внесено в F1);
* рукотворный «идеальный» `DispatchOutcome` без журнальной записи — отказ `TRACE_RECORD_NOT_FOUND` (тест `test_f1_fabricated_perfect_outcome_without_trace_refused`);
* отклонённое событие журнальной записи не оставляет (транзакционность H.3) — тест `test_f1_rejected_event_never_certified_and_never_in_trace`.

**Честная граница доверия (унаследована от Stage E, задокументирована в шапке producer'а и в тестах):** certification остаётся КОНТРАКТОМ ДОВЕРИЯ, а НЕ криптографическим доказательством. (a) Побитовая подделка `DispatchOutcome` под значения реального коммита неотличима. (b) payload события в журнальную запись не входит (контракт записи H.3) — событие, отличающееся ТОЛЬКО payload при совпадающих журнальных полях, на слое trace неразличимо; сертификат payload не переносит (только identity), а расхождение payload ловится пост-фактум сверкой с DeliveryReport (OHLCV каждой записи) — тест `test_f1_honest_boundary_payload_only_substitute_same_certificate`. Никакой криптографии/подписей не вводится.

---

## 4. Спец-пункты аудита (шесть требований) — где доказано

1. **Связка конкретного успешного DispatchOutcome с тем же RuntimeEvent** — §3 + `test_stage_f1_certification.py` (тесты trace-привязки: полный журнальный набор; исход другого события; подмены event_time/source; рукотворный исход без записи; перекрёстные экземпляры).
2. **Producer нельзя обойти** — `test_stage_f1_import_boundaries.py`: токен `CertifiedAcceptedEvent(` существует ТОЛЬКО в producer'е (скан всех production-деревьев: historical_engine, exit_contracts, exit_glue, runtime_orchestration, decision_engine, decision_stream, signal_interpretation, risk_gate, virtual_position, virtual_execution, audit_ledger, execution_audit_glue); импорт producer'а и вызов `certify_accepted_bar_closed(` — только в carrier_integration; публичная поверхность producer'а ровно {reason codes, error, единственная функция}; динамическая проверка отсутствия альтернативных фабрик; контур не конструирует сертификаты; дубли Stage E классов запрещены; `StateDocumentCodec.build`/хардкод версии схемы в F1-коде запрещены; тестовый слой (tests/) конструирует сертификаты легально — метка тестовой архитектуры.
3. **Атомарность/согласованность carrier state и RuntimeState persistence** — `test_stage_f1_carrier_runtime.py`: после КАЖДОГО события persisted-форма в blocks == строгий restore == лента сертификации (`assert_state_document_consistency`); отказы observe (эпоха/последовательность/инструмент/не-accepted исход/reset) оставляют `state_sha256` побитово тем же и ленту неизменной; состояние контура зеркалит курсор реального экземпляра (events_processed/state_version/last_event/last_bar); два прогона побитово идентичны; payload() отдаёт независимую копию; РОВНО ОДИН блок-владелец (F0-AR-3).
4. **Строгий restore и tampering** — `test_stage_f1_restore_tampering.py`: tamper state/identity → `StateIntegrityError` (штамп H.2); чужой валидный конверт → `CONTOUR_RESTORE_IDENTITY_MISMATCH`; статус ≠ ACTIVE → отказ; другая эпоха → отказ (без миграции); tamper carrier_identity при пере-штамповке → `StateDocumentIdentityError` от полного expected_* набора; подмена курсора (внутренне-консистентная, пере-штампованная) → `CONTOUR_RESTORE_CURSOR_MISMATCH` зеркалом курсора экземпляра (независимо от штампа); экземпляр ушёл вперёд мимо контура → отказ; сброс → отказ по эпохе; частичный restore невозможен (при всех отказах контур побитово тот же); T-10/T-11: restore-продолжение == непрерывный прогон побитово, повтор последнего — no-op.
5. **Корреляция обнаруживает пропуски/лишние/identity** — `test_stage_f1_delivery_correlation.py`: T-02 (лента == отчёт побитово, 1 и 2 инструмента); пропуск сертификата → «пропущенные»; лишний → «лишние»; run/epoch отчёта → CORRELATION_RUN/STREAM_EPOCH_MISMATCH; позиционные event_id/sequence/epoch/event_type → mismatch; чужой instrument_id в записи → mismatch; STOPPED-статус (подмена и РЕАЛЬНО остановленный прогон) → отказ; счётчики prepared/delivered/len → отказ; не-отчёт → отказ; расхождение носителя с лентой (пере-штампованный last_bar) → CORRELATION_PROGRESSION_MISMATCH. Задокументированное ограничение: `DeliveryRecord` не несёт `runtime_instance_id` — поуровневая сверка по run-level `execution_run_id` (честно в докстринге функции).
6. **Защищённые файлы по baseline SHA-256** — `HE_P16_STAGE_F1_PROTECTED_FILES_AUDIT.txt`: **26 PASS / 0 FAIL** (все защищённые файлы побайтно идентичны baseline; одна дефектная строка самого baseline-файла — артефакт генерации F0, соответствующий файл покрыт корректной строкой baseline и PASSED). Дополнительно: `git status` — ноль модификаций отслеживаемых файлов; HEAD не менялся.

---

## 5. Принятые owner-решения — соблюдены

* **F0-OD-B (ACCEPTED)**: сертификат создаётся только producer'ом, только после доказанного принятия; identity только из реального экземпляра/события; caller-supplied identity отсутствует BY DESIGN; граница доверия сужена технически (монополия + AST + перекрёстная сверка), криптографических заявлений нет.
* **F0-OD-C (ACCEPTED, вариант C1)**: паритет пост-фактум на завершённом DeliveryReport; ни inline BarWindowSource, ни in-flight provenance pipeline, ни изменений Stage D/DeliveryReport не создано.
* **F0-OD-A (DEFERRED TO F2)**: `virtual_execution/composition.py`, `historical_engine/virtual_integration.py`, wiring-вызовы, EXECUTION_DISABLED — не тронуты (AST-тесты закрепляют); контур подготовлен к подключению F2 без переписывания (якорь — явный аргумент сборки; семантика якоря OD-3/F2 не кодируется).
* **OD-10**: ни миграций, ни repair, ни reset-fallback; reset — typed refusal `CONTOUR_RESET_NOT_SUPPORTED` (продолжение требует явной пересборки контура новой эпохи — owner action).
* **Прецедент Stage E S-23 / OD-10-restore / H.6 trace-readback** использованы как нормативные образцы; код Stage B–E не изменён.

---

## 6. Ограничения Stage F1 (не выдавать за большее — честно)

1. Контур ведёт СОБСТВЕННЫЙ контейнер состояния на публичных классах H.3 (`RuntimeState`) с РОВНО ОДНИМ block_instance_id, принадлежащим контуру; состояние ЖИВОГО RuntimeInstance не модифицируется (для этого требовались бы production block executor и изменение Definition — вне скоупа F1).
2. `PositionContextWiring.provision` не подключён (F2); композит не собран; runnable entry point по-прежнему отсутствует (подтверждено F0 §5).
3. Лента сертификации контура после restore начинается заново (восстановленный payload несёт счётчик и provenance последнего инкремента, но не runtime-объекты прежних сертификатов); для корреляции логического прогона передаётся конкатенация лент сегментов (контракт корреляции, докстринг).
4. Граница доверия certification — §3 (b).
5. `DeliveryRecord` не несёт `runtime_instance_id` (см. §4 п.5).

---

## 7. Результаты верификации (все гейты пройдены)

| Гейт | Результат |
|---|---|
| Новые F1-тесты | **87 passed / 0 failed** (16 AST + 20 producer + 16 контур + 15 restore/tamper + 17 корреляция + 3 сквозных) |
| Полный per-package regression (22 набора) | **3699 passed + 36 skipped + 0 failed** = F0-базлайн 3612 + 36 **плюс ровно 87 новых F1-тестов**; каждый набор воспроизведён (лог: `HE_P16_STAGE_F1_REGRESSION_LOG.txt`) |
| candidate (документированный обход) | 549 passed / 35 skipped / **9 failed** — РОВНО пре-существующее состояние F0 (окружение legacy-пакета, заглушка pandas_ta_classic; не производственный дефект ядра; не маскируется) |
| Защищённые файлы (baseline SHA-256) | **26 PASS / 0 FAIL** |
| git | HEAD `a747ab6` неизменен; 9 новых untracked файлов; 0 модификаций отслеживаемых |

**STOP CONDITION не сработал ни разу**: каждое звено цепочки доказано кодом и тестами; разрывов нет.

---

## 8. Что НЕ сделано (явно, вне скоупа F1)

* F2: подключение `PositionContextWiring.provision` в защищённой композиции, выбор точки вызова (N-1-якорь конверта), composition diffs.
* F3: полный post-run parity harness (категории 1–10), restart parity H.3+VPM+carrier, bitwise two-runs на уровне всего ядра.
* Любые изменения семантики стратегии, порогов, фильтров, брокерских поверхностей — не производились.
