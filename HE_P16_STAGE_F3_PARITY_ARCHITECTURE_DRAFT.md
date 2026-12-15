# HE-P16 — STAGE F3 PARITY ARCHITECTURE DRAFT
# Проект пост-фактум parity-протокола (RESEARCH ONLY; код F3 не реализуется)

**Назначение:** спецификация-проект будущего этапа F3 — независимого проверочного слоя поверх завершённого прогона. F3 — НЕ торговая логика, НЕ второй accounting path, НЕ оценка прибыльности. Документ не вводит ложной атомарности между компонентами: каждый раздел parity доказывает ровно то, что может доказать его источник.

**Базис:** F0-OD-C решён владельцем как вариант C1 — parity пост-фактум на завершённом прогоне (`HE_P16_STAGE_F0_DECISION_REGISTER.md` §3); F0 §8 (категории parity 1-10); F1-инфраструктура корреляции (`correlate_delivery_report`, `certification_log`, `parity_log`, ленты сегментной семантики — L-1/L-5); находки независимого аудита 03R1/Correction 04 (остаточные B-4..B-8); GAP-AUD-01; ограничения L-1..L-5 (принятые).

---

## 1. Авторитетные источники (вопрос 1)

Каждый факт в parity-протоколе имеет ровно один авторитетный источник. Сравниваемые представления не «пересчитываются», а сверяются с источником.

| # | Факт | Авторитетный источник | Что источник гарантирует |
|---|---|---|---|
| A1 | Состав и порядок принятых событий | `DeliveryReport.events` + `status=="DELIVERED"` + `prepared_event_count == delivered_count == len(events)` (event_driver.py:257-283, 681-713; WIR:311-370) | лента реально обработанных runtime событий; stop-артефакты запрещают DELIVERED |
| A2 | Факты принятия на уровне H.3 | `RuntimeInstance.execution_trace()` (append-only журнал) | доказательство принятия для сертификации (F0-OD-B) |
| A3 | Сертификационная лента BAR_CLOSED | `carrier.certification_log` (сегментная лента контура) | 1:1 с сертификацией producer'а |
| A4 | Payload-наблюдения принятых BAR_CLOSED | `carrier.parity_log` (`AcceptedBarParity`, снимается ТОЛЬКО в observe_accepted с объекта события, обработанного runtime — Correction 02) | OHLCV- witness 1:1 с сертификационной лентой |
| A5 | Прогрессия носителя | `carrier.progression_view()` / `state_payload()` (Stage E codec, strict) | счётчик + last_bar; не зависит от sequence (OD-3-нейтральность) |
| A6 | Состояние VPM/позиций | VPM watermark'ы + PositionJournal (append-only, record_sha256) | единственный владелец позиции/PnL (OD-2b, I-8/I-9) |
| A7 | Независимый OHLCV- witness H.3 | `instance.state_payload()["last_bar"]` (instance.py:497-507, 790) — копия payload последнего фактически закоммиченного BAR_CLOSED | не зависит от аргументов вызывающего (дизайн Correction 04 §4.2) |
| A8 | Audit/provenance | AuditLedger layer journals (append-only, verify_layer_record_sha256), reconcile → RECONCILED | целостность журналов и watermark после RECONCILED |
| A9 | Контексты (TC-1/TC-2) | сами frozen конверты + self-hash; provenance wiring'ов | пересоздаются, не ресторируются (F0 §11) |
| A10 | Результат прогона | `HistoricalRunResultsCollector` из публичных атрибутов VirtualIntegration (results.py:939-1001) | только RECONCILED-журналы, PnL verbatim (I-10/I-11) |

**Чего в списке НЕТ сознательно:** «эталонной» реализации для сравнения (parity ≠ соответствие внешнему эталону — F0 §8); второго счётчика баров; производных от sequence (I-4).

---

## 2. Типы сравнений (вопросы 2-5)

| Тип | Определение | Применение |
|---|---|---|
| **Побитовый (bitwise)** | точное равенство байтов/значений без допусков, округлений, нормализации (прецедент Correction 02 payload parity) | OHLCV всех пяти полей (A4 против отчёта и A7); dataset_sha256; state_payload/state_sha256 контура; content_sha256 снапшотов; sha256-дайджесты журналов |
| **Структурный** | равенство состава и типов полей + допустимые значения (закрытые словари, конечность, bool-запреты) | DeliveryRecord-поля; parity-отчёты двух прогонов; provenance-структуры wiring |
| **Identity** | точное равенство identity-наборов (runtime_instance_id, execution_run_id, instrument_id, stream_epoch [+ event_id/sequence]) | сертификаты ↔ записи отчёта (Correction 01/02); сертификат ↔ контур (C04-D, закрывает B-7); отчёт ↔ проводка audit |
| **Порядковый** | равенство ПОРЯДКА лент (элемент в элемент) | лента сертификации ↔ BAR_CLOSED-записи отчёта ↔ progression; порядок DeliveryReport.events ↔ merge-правило (event_time, FIGI / M(h)) |

---

## 3. Обнаружение пропусков, лишних записей и подмен payload (вопросы 6-7)

1. **Пропуски/лишние**: сравнение лент выполняется как строгое поэлементное слияние по (event_id, sequence_number) с выводом `missing` / `unexpected` списков; неполное/перепутанное покрытие наблюдений — fail-closed `CORRELATION_PARITY_COVERAGE_MISMATCH` (прецедент Correction 02); повтор event_id — `DUPLICATE` (I-6); расхождение счётчиков prepared/delivered/len(events) — refuse источника A1 (WIR:328-336).
2. **Подмена payload при совпадающих metadata**: пять OHLCV-полей каждой записи отчёта сравниваются с parity-наблюдением (A4) и с независимым witness H.3 (A7) — строго, без допусков; подмена при совпадающих метаданных ловится пост-фактум (механизм Correction 02) и хвостовым witness-сравнением (C04-B/V7).
3. **Подмена после создания evidence**: лента контура защищена integrity digest и `__setattr__`-гейтом (03R1: закрыто B-2/B-3); остаточные риски B-4 (произвольная лента через `parity_records`), B-5 (прямой observe с подменённым payload), B-6 (чужая genuine-лента), B-7 (чужие certificates), B-8 (пустые ленты → VERIFIED при 0 сравнений) — ПРИЗНАНЫ остаточными (Correction 04 §1) и передаются F3 как обязательные кейсы проектирования (см. §7/§8); их закрытие не ослабляет strict restore и не меняет H.3.
4. **Честные границы модели доверия** (не ослаблять, не скрывать): certification — контракт доверия, не криптография (L-3); witness доказывает согласованность с последним коммитом экземпляра в момент observe, не является подписью; произвольный контроль процесса (слой 3) — вне модели доверия (Correction 04 §4.2(3)).

---

## 4. Многосегментный рестарт и детерминизм двух прогонов (вопросы 8-9)

* **Мульти-сегмент**: после strict restore ленты сертификации/parity начинаются заново (L-1/L-5) — логический прогон коррелируется по ЯВНОЙ конкатенации лент сегментов (`certificates=[...]`, `parity_records=[...]`); корреляция с восстановленным контуром без явных наблюдений — fail-closed `CORRELATION_PARITY_COVERAGE_MISMATCH` («пустая лента ≠ пустая проверка»); поуровневая привязка — run-level `execution_run_id` (L-2). Проверка рестарта: concat(сегментов) == ленте непрерывного прогона (та же identity, тот же порядок, те же payload).
* **Детерминизм двух прогонов**: два одинаковых прогона → побитово идентичные DeliveryReport + layer journals + ленты сертификации/parity + parity-отчёт (без wall-clock-полей; provenance без времени/случайности — G-5; `processing_timestamp` журналов VPM исключается из сравнения по правилу master-roadmap §12.4); restore-путь: interrupted replay → продолжение == непрерывный прогон (прецеденты: test_f1_t10, test_two_runs_bitwise_identical_state).

---

## 5. Допустимое ограничение vs дефект; полный отказ parity (вопросы 10-11)

* **Допустимое ограничение** — задокументированное до прогона поведение с принятым статусом (L-1..L-5; GAP-AUD-01; конвенции OD-1/OD-3 не решены; non-BAR записи видны в сводке `non_bar_closed_records_skipped`, не являются parity-отказом — R-1). Ограничение никогда не «закрывается» обходом и не маскируется зелёным статусом.
* **Дефект** — любое расхождение внутри заявленного объёма сравнения: несоответствие identity/payload/порядка/счётчиков, refuse авторитетного источника, tamper-детект. Дефект → parity-отказ с точным полем и reason-кодом; автоматическое исправление запрещено.
* **Полный отказ parity**: невозможность установить хотя бы один авторитетный источник (нет отчёта/не DELIVERED/журнал не RECONCILED/контур несогласован) → итоговый статус `UNAVAILABLE`/`NOT_COLLECTED` по затронутым разделам (см. §6), отчёт всё равно выпускается с полным перечнем причин — «нет данных» не кодируется как PASS.

---

## 6. Статусы результатов (вопрос 12)

| Статус | Критерий |
|---|---|
| `VERIFIED` | сравнение выполнено на полном заявленном объёме; 0 расхождений; авторитетный источник установлен и refuse-проверен |
| `PARTIAL` | сравнение выполнено на подмножестве объёма с явным перечнем непроверенного и причиной (например, ограничения L-1/L-2); не допускается без перечня |
| `UNAVAILABLE` | источник недоступен/не удовлетворяет precondition (не DELIVERED, не RECONCILED) — сравнение не начиналось |
| `NOT_COLLECTED` | источник не собирался данным прогоном по конструктивной причине (например, F1-контур не подключён к HE-3-сборке — Q-3 досье F2) |

**Запрещено**: превращать NOT_COLLECTED/UNAVAILABLE в VERIFIED; агрегировать разделы в один «общий VERIFIED» (ложная атомарность).

---

## 7. Схема данных parity-отчёта (F0-AR-4: формат решается в спецификации F3; предложение)

```json
{
  "schema_version": 1,
  "parity_protocol": "he_p16_f3_parity_v1",
  "run": {
    "git_head": "...", "execution_run_id": "...", "stream_epoch": 1,
    "runtime_instance_ids": ["..."], "dataset_sha256": "...",
    "delivery_status": "DELIVERED", "prepared_event_count": 0, "delivered_count": 0
  },
  "sections": {
    "event_identity":   { "status": "VERIFIED|PARTIAL|UNAVAILABLE|NOT_COLLECTED",
                          "compared_count": 0, "missing": [], "unexpected": [], "duplicate": [],
                          "fields": ["event_id","event_type","instrument_id","execution_run_id",
                                     "stream_epoch","sequence_number","event_time"],
                          "reason_codes": [] },
    "event_order":      { "status": "...", "ordering_rule": "event_time,figi", "inversions": [] },
    "event_acceptance": { "status": "...", "counters_consistent": true, "stop_artifacts": {} },
    "payload_ohlcv":    { "status": "...", "compared_fields": 5,
                          "vs_parity_log": {"compared": 0}, "vs_runtime_witness_last_bar": {"compared": 0} },
    "progression":      { "status": "...", "progression_count": 0,
                          "segments": [{"segment_index": 0, "certificates": 0, "parity_records": 0}] },
    "position_context": { "status": "...", "note": "после F2; до F2 = NOT_COLLECTED" },
    "historical_context": { "status": "...", "min_bars_required": null },
    "restore_restart":  { "status": "...", "segments_concat_matches_continuous": true,
                          "cursor_mirror": "OK|CONTOUR_RESTORE_CURSOR_MISMATCH" },
    "audit_provenance": { "status": "...", "reconciled_layers": [], "wall_clock_fields_excluded":
                          ["processing_timestamp"] },
    "determinism":      { "status": "...", "runs_compared": 2,
                          "bitwise_equal": {"delivery_report": true, "journals": true,
                                            "parity_report": true} }
  },
  "accepted_limitations_applied": ["L-1", "L-2", "L-3", "L-5", "GAP-AUD-01"],
  "findings": [ { "section": "...", "severity": "DEFECT|LIMITATION|INFO",
                  "reason_code": "...", "detail": {...} } ],
  "final_status": "PASS|FAIL",   // FAIL при любом severity=DEFECT
  "wall_clock_used": false, "random_used": false, "network_used": false
}
```

Правила: отчёт выпускается ВСЕГДА (даже при UNAVAILABLE); каждый `status` обоснован; поля без wall-clock/случайности/environment (G-5); никаких агрегированных «VERIFIED» поверх разделов.

---

## 8. Reason-code taxonomy (предложение; закрытый словарь)

| Группа | Коды |
|---|---|
| Источники | `SOURCE_REPORT_NOT_DELIVERED`, `SOURCE_COUNTERS_MISMATCH`, `SOURCE_STOP_ARTIFACTS_PRESENT`, `SOURCE_LEDGER_NOT_RECONCILED`, `SOURCE_CONTOUR_STATE_INCONSISTENT` |
| Identity | `IDENTITY_MISMATCH`, `IDENTITY_DUPLICATE`, `CERTIFICATE_CARRIER_MISMATCH` (C04-D/B-7), `RUN_BINDING_MISMATCH` (C04-C/B-6) |
| Payload | `PAYLOAD_FIELD_MISMATCH`, `PAYLOAD_TYPE_INVALID`, `PAYLOAD_NON_FINITE`, `PAYLOAD_COVERAGE_MISMATCH`, `RUNTIME_WITNESS_MISMATCH` (C04-B/B-5), `PARITY_INTEGRITY_MISMATCH` (B-3), `PARITY_TRUST_TOKEN_INVALID` (B-1) |
| Порядок | `ORDER_INVERSION`, `ORDER_TIEBREAK_VIOLATION` |
| Сегменты/рестарт | `SEGMENT_CONCAT_MISMATCH`, `SEGMENT_FOREIGN` (§6 Correction 04), `SEGMENT_REORDERED`, `SEGMENT_DUPLICATED`, `SEGMENT_REMOVED`, `RESTORE_CURSOR_MISMATCH` |
| Детерминизм | `DETERMINISM_RUNS_DIVERGE`, `DETERMINISM_WALL_CLOCK_DETECTED` |
| Режим | `EMPTY_PARITY_SET_REFUSED` (C04-E/B-8: 0 фактических сравнений не есть VERIFIED), `SECTION_NOT_COLLECTED` |
| Инфра | `HARNESS_MUTATION_ATTEMPTED` (AST-гейт read-only), `SOURCE_READ_FAILED` |

Каждый код — typed refusal с точным полем; никаких кодов «warning» и никаких молчаливых отклонений.

---

## 9. Тестовая матрица F3 (наследует T-19..T-30 матрицы F0 + Correction 04 §6/§8)

| ID | Сценарий | Ожидаемый результат |
|---|---|---|
| T-19 | полный нормальный прогон → все разделы VERIFIED (позиционные — NOT_COLLECTED до F2) | final PASS |
| T-20/21 | corrupted StateDocument / unknown schema → typed refusal | раздел progression UNAVAILABLE + reason |
| T-22 | restart/restore parity (H.3 + VPM + carrier) | concat(сегментов) == непрерывный прогон; cursor mirror OK |
| T-23 | interrupted replay → повтор с нуля | побитово идентичный результат |
| T-24 | no-lookahead: будущее событие в ленте | lookahead-отказ, раздел помечен |
| T-25 | равные timestamps, разные identity | tie-break детерминирован, порядок сохранён |
| T-26 | acceptance failure propagation | STOPPED_* → UNAVAILABLE с причиной |
| T-28 | refusal фиксируется в provenance, не превращается в bool/None | раздел audit VERIFIED |
| T-29 | provenance consistency wiring ↔ ленты ↔ journals | identity совпадает |
| T-30 | два прогона побитово | DETERMINISM VERIFIED |
| F3-B4 | подмена `parity_records` без сверки с живым журналом | typed refusal (проект C04-A) |
| F3-B5 | payload A обработан runtime, B передан в observe | RUNTIME_WITNESS_MISMATCH до добавления в ленту |
| F3-B6 | genuine-лента другого прогона | RUN_BINDING_MISMATCH |
| F3-B7 | certificates чужого контура | CERTIFICATE_CARRIER_MISMATCH |
| F3-B8 | пустой DELIVERED-отчёт + пустые ленты | EMPTY_PARITY_SET_REFUSED (не VERIFIED) |
| F3-G01 | non-BAR payload подмена при совпадающих 5 журнальных полях | задокументированное ограничение GAP-AUD-01: зеркальное расхождение last_price фиксируется как LIMITATION, сертификация/parity/progression не затронуты; закрытие — только отдельное решение владельца (не в F3) |
| F3-MS | чужой/переставленный/удублированный/удалённый сегмент | соответствующие SEGMENT_* отказы |

---

## 10. Adversarial-сценарии (сводка; полная таблица с угрозами — HE_P16_WORK_PACKAGE_SELF_AUDIT.md)

Неправильный event anchor; stale PositionContext; отсутствие позиции; неверная identity инструмента/эпохи; повтор/пропуск/перестановка события; подмена payload при совпадающих metadata и после создания evidence; отставание carrier/RuntimeInstance в обоих направлениях; restore на несовпадающей паре и чужой эпохе; повтор последнего события после restore; несколько инструментов; неполная история; попытка передать текущий/будущий бар; попытка получить PositionContext после изменения состояния; runner-сценарии. Каждому — существующий тест или явный остаточный статус.

---

## 11. Требования к evidence

1. Точные команды воспроизведения (версия Python, commit), окружение — в отчёте поставки;
2. parity-отчёт как файл поставки + его SHA-256;
3. для каждого DEFECT-поиска — минимальный воспроизводимый вход;
4. два прогона детерминизма — обоими запусками runner'а T-0;
5. SHA-манифест до/после (метод Stage E Correction 01 §7);
6. лог per-package regression runner'ом (доказательство, что F3 ничего не сломал).

---

## 12. Acceptance gate F3 (предложение)

1. Только новые файлы (харнесс + тесты); защищённые файлы byte-identical до/после;
2. полный per-package regression runner'ом — PASS (без маскировки candidate);
3. все typed-refusal сценарии §9 зелёные; stop gate при провале любого;
4. харнесс read-only: AST-тест «не мутирует исследуемые объекты, не открывает сеть/брокера, не читает wall-clock»;
5. два идентичных прогона → побитово идентичные parity-отчёты;
6. все разделы со статусом ≠ VERIFIED имеют явное обоснование (ограничение/NOT_COLLECTED) — никакого тихого PARTIAL;
7. никаких изменений торговых правил, EXECUTION_DISABLED, VirtualRunConfig, BlockExecutionContext v1.

---

## 13. Зависимости F3 от F2

| Зависимость | Характер |
|---|---|
| parity-раздел `position_context` | требует F2: до подключения wiring раздел = NOT_COLLECTED (честный статус, не блокирует остальные разделы) |
| parity-раздел `historical_context` | возможен БЕЗ F2 (wiring работает standalone на завершённом отчёте), но полнота (per-event привязка) — после F2 |
| все прочие разделы (identity/order/acceptance/payload/progression/restore/audit/determinism) | НЕ зависят от F2 — F3 реализуем до F2 в этом объёме (F0 §14: F3 не блокируется F2) |
| OD-F1-C01-01 | протокол рестарта F3 обязан использовать пара-snapshot-протокол владельца без ослабления strict restore (§4) |

**Порядковая оговорка (PART 6 задания):** canonical порядок T-0 → F2 → F3 сохраняется; возможность технической параллельности части F3 с F2 не меняет порядок поставки и не создаёт конфликтов по контрактам (F3 — read-only, не импортирует composition).
