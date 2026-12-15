# HE-P18 F2 — IDENTITY & PROVENANCE

**Задание:** HE-P18 F2 §4.1/§5.1/§5.2. Все утверждения подтверждены тестами F2 (`historical_engine/tests/test_hep18_f2_context_integration.py`) и кодом компонента.

## 1. Обязательная identity-связка (6 полей + 2 статуса)

Каждый доставленный контекст связан с событием ОДНОЙ связкой, проверяемой в ТРЁХ независимых местах:

| Поле | Источник значения | Проверки |
|---|---|---|
| execution_run_id | DeliveryReport.execution_run_id | wiring (report==request, fail-closed) → F2-приёмка (context==report) → ledger (envelope==context) |
| runtime_instance_id | witness-резолв F2 (instances + DECISION_STREAM аудит, согласие обязательно) | F2-приёмка (context==rid) → ledger |
| instrument_id | DeliveryRecord.instrument_id | wiring (binding+записи) → F2-приёмка → ledger |
| stream_epoch | DeliveryRecord.stream_epoch | wiring (report/записи) → F2-приёмка → ledger |
| bound_event_id | DeliveryRecord.event_id | wiring CORRECTION-01 (единственность по ВСЕМУ отчёту) → F2-приёмка → ledger |
| bound_event_sequence | DeliveryRecord.sequence_number | wiring CORRECTION-01 (точное равенство пары) → F2-приёмка → ledger |
| provider status | HistoricalProviderStatus | F2-приёмка: только PROVISIONED доставляется |
| context status | HistoricalContextStatus (COMPLETE/INSUFFICIENT_HISTORY, без ремапа) | F2-приёмка: закрытый словарь; evidence как есть |

Одного bound_event_id недостаточно и одной sequence недостаточно: wiring CORRECTION-01 требует РОВНО одну запись с данным event_id по всему отчёту И точные равенства sequence/instrument/epoch — подмена ID по sequence и наоборот отказывается (fail-closed; F2-S21, SD suite).

**Witness ( двойное независимое доказательство rid):** (1) `integration.instances` — РОВНО один экземпляр ключа (instrument_id, execution_run_id) [INSTANCE_UNRESOLVED при 0/>1]; (2) production-аудит DECISION_STREAM — РОВНО одна kind="decision" запись с payload DC-1 по event_id, её rid/run/instrument/sequence/epoch сверяются с (1) и DeliveryRecord [RUNTIME_WITNESS_MISMATCH]. Тесты: F2-S05(5), F2-S20.

## 2. Provenance баров (в пределах существующих контрактов)

| Уровень | Доказательство | Где проверяется | TEST |
|---|---|---|---|
| Dataset | manifest.dataset_sha256 == report.dataset_sha256 | wiring (на каждое чтение) + F2 PIPELINE_DATASET_MISMATCH | F2-S16 |
| Принятие события | DeliveryRecord в DELIVERED-отчёте (append-only шаг 4 HE-2; prepared==delivered==len(events); без stop-артефактов) | wiring + F2 PIPELINE_REPORT_NOT_DELIVERED | F2-S05, F2-S16 |
| Бар ↔ набор | OHLCV+event_time записи == HistoricalBar набора (per-instrument полнота == manifest.bar_count) | wiring _verify_records_against_dataset | SD suite |
| Бар ↔ принятый поток | каждый бар окна == принятая DeliveryRecord того же instrument/epoch (sequence/event_time/OHLCV по всем полям; sequence < bound) | F2 _verify_bar_provenance [BAR_PROVENANCE_MISMATCH] | F2-S06 |
| Инструментальная identity | figi→ticker→instrument_id через require_instrument_id (HE-2) → report.bindings → manifest | HE-2 + wiring _resolve_binding | SD suite, F2-S05 |
| Self-hash конверта | canonical_sha256 payload без hash-поля; пересчёт при приёмке | wiring приёмка + F2 CONTEXT_INTEGRITY_FAILED + ledger | F2-S14, F2-S22 |
| Audit chain | layer-журналы → AuditLedger → reconcile RECONCILED | H7.4 (protected) | F2-S05(2) |

**FIGI — честная граница:** immutable HistoricalContext не несёт FIGI (PROTECTED контракт; §2.1.8 задания запрещает расширение без владельческого решения). Инструментальная принадлежность каждого бара доказывается цепочкой instrument_id: фильтр wiring по instrument_id + per-bar сверка с DeliveryRecord (record.figi/ticker ↔ report.bindings ↔ manifest). FIGI/ticker фиксируются в F2 evidence-строках и конверте доставки (уровень provisioning, не TC-2). Добавление FIGI в TC-2 — отдельное владельческое решение.

**Недоказуемый бар не объявляется подтверждённым:** любое расхождение per-bar сверки → BAR_PROVENANCE_MISMATCH, доставка запрещена (F2-приёмка; тест S06 фиксирует bit-equality 12/12 контекстов, S22 — tamper detection сводного отчёта).
