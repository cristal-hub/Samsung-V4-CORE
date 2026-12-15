> **Пост-поставка correction:** F2-S18 изменён с ожидания частичной публикации на нулевую публикацию при сбое до batch handoff. Добавлен F2-S27 для атомарности ledger. Эти тесты и полная регрессия после коррекции ещё не запускались локально.

# HE-P18 F2 — TEST MATRIX

**Задание:** HE-P18 F2 §11. Набор: `historical_engine/tests/test_hep18_f2_context_integration.py` (27 тестов после добавления S27; 26 тестов первоначального прогона, идентификаторы F2-S01…F2-S27). Фактический результат первоначального прогона: **PASSED** (26/26; прогоны: одиночный набор 3.7s; полный historical_engine suite 817 passed; полная регрессия дважды PASS — см. HE_P18_F2_REGRESSION_REPORT.txt).

Типы доказательств: REAL_INTEGRATION — реальные компоненты (HE-1/HE-2/HE-3/Stage D/protected composition) без подмен; CONTRACT — прямой контракт protected-компонента; MOCK-ONLY-INJECTION — тестовый duck-typed объект ТОЛЬКО для инъекции отказа (production-доказательство этим тестом не является; помечено в docstring).

| ID | Уровень | Цель / проверяемый контракт | Сценарий | Ожидаемый результат | Фактический | Тип доказательства |
|---|---|---|---|---|---|---|
| F2-S01 | A | TC-2 no-lookahead: СТРОГОЕ `<` | бары seq==N, seq==N+1, seq==N-1 | lookahead-отказ ×2; префикс принят | как ожидается (2 × HistoricalContextLookaheadError; COMPLETE для N-1) | CONTRACT |
| F2-S02 | A | механизм порога TC-2 (min_bars_required=None/значение) | пустое окно None → COMPLETE; порог 3 при 2 барах → INSUFFICIENT; require_complete отказ | typed статусы без подмен | как ожидается (границы None; HistoricalContextInsufficientError) | CONTRACT |
| F2-S03 | A | порядок/дубликаты фабрики TC-2 | перемешанные seq; дубликат seq | typed refusal без пересортировки | как ожидается («нарушение порядка oldest -> newest»; «дубликат») | CONTRACT |
| F2-S04 | A | правила окна §7 провайдера | static fixture-источник: future-бары, чужой instrument/epoch, не-BAR_CLOSED | фильтр `<`; MISSING/INVALID | как ожидается (окно [1,2,3]; MISSING+SOURCE_UNAVAILABLE; RECORD_NOT_BAR_CLOSED; RECORD_FIELDS закрыт) | CONTRACT (+MOCK-ONLY источник, помечен) |
| F2-S05 | B | полная production интеграция | pipeline: build→run→finalize→HE-4→provision_all | 12/12 provisioned+handoff; RECONCILED; identity строк == отчёту; 2 rid; self-hash ок; HE-4 собран | как ожидается | REAL_INTEGRATION |
| F2-S06 | B/D | окно == принятый префикс (no-lookahead производственный) | 12 контекстов реального прогона | bit-equality с DeliveryRecords (seq<bound); bound/будущие отсутствуют | как ожидается | REAL_INTEGRATION |
| F2-S07 | B | пустая история (первое событие) | окна первых событий | window_size=0, COMPLETE, None-границы, доставлены; bar(-1) отказ | как ожидается | REAL_INTEGRATION |
| F2-S08 | B | INSUFFICIENT_HISTORY при заявленном пороге | 4 события, порог 5 (вызов владельца) | 4×INSUFFICIENT_HISTORY доставлено как есть; не отказ, не COMPLETE | как ожидается | REAL_INTEGRATION |
| F2-S09 | B | multi-instrument изоляция (Phase E 1-8) | 2 инструмента, общие метки, разные цены, interleaved | чередование A/B; окна только своего уровня цен; seq не смешаны; разные rid; run один | как ожидается | REAL_INTEGRATION |
| F2-S10 | B | multi-bound-event на инструмент | 6 событий/инструмент | окна строго растут (k-1 баров), oldest const, newest == prev seq | как ожидается | REAL_INTEGRATION |
| F2-S11 | C | consumer получает РОВНО контекст своего события | journal vs evidence vs report | 3-way identity (6 полей+figi/ticker+sha) для всех 12; digest стабилен | как ожидается | REAL_INTEGRATION |
| F2-S12 | C | дубликат доставки | тот же конверт повторно | HANDOFF_DUPLICATE_REFUSED; журнал неизменен | как ожидается | REAL_INTEGRATION |
| F2-S13 | C | stale/чужой контекст | старый конверт в свежий журнал; чужой rid; чужая sequence | STALE_REFUSED; IDENTITY_MISMATCH_RUNTIME_INSTANCE/_BOUND_EVENT_SEQUENCE; append-only | как ожидается | REAL_INTEGRATION |
| F2-S14 | C | целостность конверта (tamper) | подмена self-hash (deepcopy) и статуса | CONTEXT_INTEGRITY_FAILED; CONTEXT_STATUS_INVALID | как ожидается | REAL_INTEGRATION |
| F2-S15 | D | G02 не затронут (Phase H) | EXECUTION_DISABLED; HE-4 execution statistics | константа True; enabled False; 0 orders/fills; EXECUTION_NOT_PERMITTED; метрики UNAVAILABLE | как ожидается | REAL_INTEGRATION |
| F2-S16 | D | guards pipeline | STOPPED-отчёт; чужой dataset; порог 0/True/-2/"3" | PIPELINE_REPORT_NOT_DELIVERED; PIPELINE_DATASET_MISMATCH; MIN_BARS_INVALID | как ожидается | REAL_INTEGRATION (+реальный DeliveryReport со статусом останова) |
| F2-S17 | D | provider exception / malformed dataset | adversarial dataset bars() raising (MOCK-ONLY) | CONTEXT_NOT_PROVISIONED, вербатим «injected dataset read failure» + DATASET_READ_FAILED; 0 доставок; evidence отказа | как ожидается | MOCK-ONLY-INJECTION (поверх реальных report/Stage D) |
| F2-S18 | D | частичный provisioning | poison источника на середине (MOCK-ONLY) | отказ на 2-м событии до batch handoff; ledger count=0; evidence события #2 | ожидает повторного прогона после атомарной коррекции | MOCK-ONLY-INJECTION |
| F2-S19 | D | consumer exception / passthrough | ledger с RuntimeError; ledger с typed отказом | HANDOFF_DELIVERY_FAILED; HANDOFF_DUPLICATE_REFUSED verbatim | как ожидается | MOCK-ONLY-INJECTION |
| F2-S20 | D | witness отказы (corrupted identity) | rid удалён; rid задублирован; decision-запись снята; rid подменён в payload | INSTANCE_UNRESOLVED ×2; RUNTIME_WITNESS_MISMATCH ×2 | как ожидается | MOCK-ONLY-INJECTION (view поверх реального аудита) |
| F2-S21 | D | маппинг typed отказов Stage D | ghost event_id; чужой run id | CONTEXT_NOT_PROVISIONED с вербатимом WIRING_BOUND_EVENT_NOT_FOUND / RUN_IDENTITY_MISMATCH; 0 доставок | как ожидается | MOCK-ONLY-INJECTION (view) |
| F2-S27 | D | атомарность batch ledger | валидный первый envelope + дубликат/повреждённый второй | typed refusal; ledger остаётся пустым | ожидает локального прогона | REAL_COMPONENT_CONTRACT |
| F2-S22 | D | tamper detection сводного отчёта | подмена provisioned_count / ledger_digest | пересчёт self-hash обнаруживает | как ожидается | REAL_INTEGRATION |
| F2-S23 | B | empty dataset | пустой CSV | DataSourceRecordError reason_code='empty_dataset' (ранний production гейт HE-1) | как ожидается | REAL_INTEGRATION |
| F2-S24 | E | replay двух независимых прогонов | 2 полных pipeline | events/хеши/canonical_json/HE-4 бит-в-бит | как ожидается | REAL_INTEGRATION |
| F2-S25 | E | повторный provisioning | 2 интегратора на той же (dataset, report); повтор provision_all | идентичные хеши/canonical_json; PROVISIONING_DUPLICATE на повторе | как ожидается | REAL_INTEGRATION |
| F2-S26 | E/D | AST allowlist модуля | импорты context_integration.py | banned (сеть/брокер/random/wall-clock) отсутствуют; только разрешённые корни; словарь причин закрыт | как ожидается | CONTRACT (AST) |

Запрещённые паттерны отсутствуют — см. HE_P18_F2_ASSERTION_AUDIT.md. Защищённые тесты предыдущих стадий не изменялись (SHA-аудит).
