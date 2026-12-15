# HE-P17 — AUDIT LEDGER AUDIT (целостность результатов, §8)

**База:** ea4aff79. Метки: VERIFIED / CODE-VERIFIED / TEST-VERIFIED / MOCK-ONLY / NOT RUN / NOT PROVEN.

## 1. Путь результатов в Audit Ledger

HistoricalExecutionSink на каждом событии: observe_layer_records() → ledger.observe_many (DECISION_STREAM/SIGNAL/RISK/POSITION verbatim all_records(), дедуп (layer, record_sha256)) → coordinator.deliver() → suffix ExecutionJournal → observe_many("EXECUTION") → reconcile() == RECONCILED → watermark++ (virtual_integration.py:895-908; coordinator.py:250-377). CODE-VERIFIED.

## 2. Полнота AuditRecord и связи

| Требование | Факт | Статус |
|---|---|---|
| Полнота записи | DC-9: 14 полей закрытого состава; audit_sha256 пересчитывается по P-ID проекции (fail-closed) | CODE-VERIFIED (model.py:580-600) |
| Связь с исходными объектами | record_sha256 слоя (подтверждён пересчётом при observe), event_id, stream_epoch, runtime_instance_id, decision_sha256 | CODE-VERIFIED |
| Сохранение event ID/sequence/instrument/epoch | layer-записи payload несут identity (S20 проверяет по факту chain) | TEST-VERIFIED |
| Временные данные | processing_timestamp = исторический event_time события (V-9=B; без системных часов) | CODE+TEST-VERIFIED |
| Provenance | RunIdentity AL-1 (12 полей) бит-в-бит для всех записей; genesis binding | CODE-VERIFIED |
| Последовательность записей | audit_index 0..n-1 непрерывный; prev_audit_sha256 цепочка от genesis; verify_chain → VERIFIED | TEST-VERIFIED (S01/S16/S17; все HE-P17 прогоны) |
| Дубликаты | дедуп (layer, record_sha256) — no-op при повторе; chain не растёт | TEST-VERIFIED (S09) |
| Пропуски | reconcile сравнивает count+digest слоя с журналом → MISMATCH_COUNT/MISMATCH_DIGEST | TEST-VERIFIED (S17) |
| Частичный отказ | observe_many валидирует ВСЕ записи ДО первого append (ноль эффектов при отказе); coordinator: watermark двигается ТОЛЬКО после успешного reconcile; отказ → quarantine (terminal для инстанса), без retry/repair | CODE-VERIFIED |
| Невозможность незаметно изменить запись | журналы append-only; record_sha256/audit_sha256 пересчитываются; verify_chain/verify_continuity | CODE+TEST-VERIFIED |

## 3. Итоговый результат восстановим по журналу

S20 (TEST-VERIFIED): dataset_sha256 → DeliveryReport.events (id/seq/instrument) → layer-журналы (payload identity) → chain (record_sha256 слоёв == журнальным) → HE-4 result (dataset_provenance + result_sha256). Дополнительно ledger.audit_records() + слоевые журналы + DeliveryReport покрывают весь прогон.

## 4. Execution succeeded → Audit write failed (особый случай задания)

Факт (TEST-VERIFIED, HE-P17 S17 + evidence FI-5):
1. Событие №6 ОБРАБАТЫВАЕТСЯ runtime (журналы слоёв получают записи);
2. инъекция отказа записи аудита (внешний I/O-аналог на границе observe_many) → исключение распространяется КАК ЕСТЬ: sink не подтверждает доставку, драйвер завершает отчёт статусом **STOPPED_DELIVERY_ERROR** (НЕ DELIVERED);
3. chain остаётся **VERIFIED** (консистентен на подтверждённой границе);
4. **finalize_audit() отказывает** (VirtualIntegrationStateError; reconcile ловит рассогласование MISMATCH_COUNT) — «полностью успешный запуск» НЕ объявляется: ложный PASS невозможен;
5. повторный запуск на новой сборке — независимый и успешный (DELIVERED).

Находка H-P17-F07 (minor, диагностическая): при отказе драйвера VirtualHistoryRunner.report недоступен (runner._report присваивается только при успешном возврате driver.run()); честный отчёт финализирован внутри драйвера, наружу доставляется типизированное исключение. Файл protected (virtual_integration.py в 28-манифесте) — НЕ исправлялось; см. DEFECT_REGISTER.

## 5. Единый источник истины

Единственный владелец audit-истины — AuditLedger (единственный конструктор AuditRecord DC-9); слоевые журналы — единственные источники слоевых записей; reconcile — единственная точка сверки (закрытый реестр REAL_JOURNAL_CLASS_NAMES). Нет второго ledger/копий chain. CODE-VERIFIED.
