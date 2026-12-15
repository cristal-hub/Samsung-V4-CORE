# HE-P18 F2 — FAILURE INJECTION REPORT

**Задание:** HE-P18 F2 §9. Свойство: FAIL-CLOSED — при ошибке НЕТ ложного COMPLETE, частично валидного контекста, передачи неподтверждённого контекста, создания VirtualOrder/VirtualFill/VirtualPosition, изменения торгового состояния, обхода EXECUTION_DISABLED. Сбой Historical Context не меняет исторический результат (provisioning — read-only стадия ПОСЛЕ уже завершённого и зафиксированного production прогона).

Обозначения как в TEST_MATRIX. Все инъекции — duck-typed тестовые объекты ЯВНО помечены MOCK-ONLY (docstring тестов); production-доказательство — REAL_INTEGRATION тесты S05/S06/S11.

| # | Отказ (§9) | Инъекция | Фактический результат | FAIL-CLOSED доказательство | TEST |
|---|---|---|---|---|---|
| 1 | provider exception | dataset.bars() RuntimeError (MOCK-ONLY) | CONTEXT_NOT_PROVISIONED; provider INVALID; вербатим «injected dataset read failure» + DATASET_READ_FAILED | 0 доставок; evidence HANDOFF_REFUSED приложена; исключение наружу | F2-S17 |
| 2 | invalid provider output | приёмка wiring: PROVISIONED без конверта невозможна (инвариант конструктора результата); F2 требует isinstance HistoricalContext | недостижимо через публичный API (защита двух слоёв) | инварианты Stage D + F2 isinstance guard | SD suite + F2-приёмка |
| 3 | missing event | view отчёта с ghost event_id (счётчики консистентны) | wiring BOUND_EVENT_NOT_FOUND → F2 CONTEXT_NOT_PROVISIONED (вербатим) | 0 доставок | F2-S21(1) |
| 4 | corrupted identity (instance) | rid удалён / задублирован | INSTANCE_UNRESOLVED (0 и >1) | provisioning не начинается | F2-S20(1,2) |
| 5 | corrupted identity (witness) | decision-запись снята / rid подменён | RUNTIME_WITNESS_MISMATCH | provisioning не начинается | F2-S20(3,4) |
| 6 | malformed dataset | dataset.bars raising (как #1) | DATASET_READ_FAILED → INVALID → typed refusal | 0 доставок | F2-S17 |
| 7 | empty dataset | пустой CSV | DataSourceRecordError reason_code='empty_dataset' на самом раннем production гейте (HE-1); второй слой HE-2 (total_bar_count<1) не достигается | набор не существует — provisioning невозможен | F2-S23 |
| 8 | stale bound event | конверт старого события в журнал с более новым | HANDOFF_STALE_CONTEXT_REFUSED | append-only; отказ не изменяет журнал | F2-S13(1) |
| 9 | consumer exception | ledger.deliver_many RuntimeError (MOCK-ONLY) | HANDOFF_DELIVERY_FAILED (не маскируется) | batch не подтверждается; ledger без новых доставок | F2-S19(1) |
| 10 | duplicate request | тот же конверт повторно | HANDOFF_DUPLICATE_REFUSED | журнал неизменен | F2-S12 |
| 11 | повторное использование старого контекста | foreign rid / чужая sequence в конверте | IDENTITY_MISMATCH_RUNTIME_INSTANCE / _BOUND_EVENT_SEQUENCE | отказ до принятия | F2-S13(2) |
| 12 | partial provisioning | poison источника на 7-м вызове bars() | отказ на 2-м событии ДО handoff; 0 новых доставок; исключение наружу; НЕТ ложного COMPLETE | evidence события #2 в исключении; batch не публикуется | F2-S18 |
| 13 | нарушение epoch | чужая эпоха в identity/записях | wiring REASON_RECORD_IDENTITY_MISMATCH / STREAM_EPOCH_MISMATCH (SD) + приёмка F2 | отказ | SD suite + F2-приёмка |
| 14 | нарушение sequence | подмена sequence в конверте | IDENTITY_MISMATCH_BOUND_EVENT_SEQUENCE | отказ до принятия | F2-S13(2); SD CORRECTION-01 |
| 15 | повреждение provenance | подмена self-hash контекста (deepcopy+object.__setattr__); подмена полей сводного отчёта | CONTEXT_INTEGRITY_FAILED; пересчёт report_sha256 обнаруживает | конверт/отчёт не принимаются | F2-S14, F2-S22 |
| 16 | сбой audit recording | consumer exception (журнал доставки = audit F2) | HANDOFF_DELIVERY_FAILED | доставка не подтверждается | F2-S19(1) |
| 17 | не-DELIVERED прогон | реальный DeliveryReport status=STOPPED_DELIVERY_ERROR | PIPELINE_REPORT_NOT_DELIVERED (вербатим статуса) | provisioning не выполняется | F2-S16 |
| 18 | отчёт чужого набора | dataset ≠ dataset отчёта | PIPELINE_DATASET_MISMATCH (вербатим dataset_sha256) | provisioning не выполняется | F2-S16 |
| 19 | порог вне контракта | 0/True/-2/"3" | MIN_BARS_INVALID | provisioning не выполняется | F2-S16 |
| 20 | попытка включить исполнение | duck integration execution_enabled=True (MOCK-ONLY) | EXECUTION_ENABLED_VIOLATION (guard) | интеграция запрещена | F2-S26-контур + guard кода; EXECUTION_DISABLED=True зафиксирован AST-тестом HE-P15 (protected) |

**Коррекция атомарности:** S18 теперь требует 0 опубликованных доставок при ошибке provisioning; S27 проверяет, что ошибка на втором элементе batch не публикует первый. Повторный запуск S18/S19/S27 и общей матрицы после коррекции ожидает локальной проверки.

**Итог первоначального прогона:** 20/20 отказов — typed refusal с вербатимом причины из закрытых словарей; ни один путь не даёт ложного COMPLETE или частично валидного контекста; side effects ограничены append-only evidence/ledger; исполнение не затронуто ни одним сценарием (см. HE_P18_F2_EXECUTION_BOUNDARY.md).
