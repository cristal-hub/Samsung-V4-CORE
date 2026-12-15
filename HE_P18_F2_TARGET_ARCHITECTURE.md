# HE-P18 F2 — TARGET ARCHITECTURE (PHASE B)

**Задание:** HE-P18 / F2. **Основа:** HE_P18_F2_ARCHITECTURE_AUDIT.md (Phase A).
**Принцип:** только provisioning integration + typed handoff; защищённые контракты не изменяются; торговая логика не изменяется; execution не активируется.

---

## 1. Event-bound context (§4.1 задания)

Контекст создаётся ТОЛЬКО на основании фактически принятого события `DeliveryReport.events` (authoritative журнал принятых событий HE-2, шаг 4 `run()`), а НЕ произвольных параметров, переданных вызывающим.

Обязательная identity-связка (все шесть полей проверяются ДО передачи контекста потребителю):

```
(execution_run_id, runtime_instance_id, instrument_id, stream_epoch,
 bound_event_id, bound_event_sequence)
```

* `execution_run_id`, `stream_epoch`, `instrument_id`, `bound_event_id`, `bound_event_sequence` — из `DeliveryRecord` записи принятого события + `DeliveryReport` (execution_run_id/stream_epoch отчёта сверяются wiring'ом с запросом — fail-closed).
* `runtime_instance_id` — резолвится ИЗ production-свидетельств того же прогона, двумя независимыми источниками с обязательным согласием:
  1. `integration.instances`: РОВНО один экземпляр с `instrument_id == record.instrument_id` и `execution_run_id == report.execution_run_id` (диспетчер H.5 гарантирует единственность ключа — AMBIGUOUS_TARGET иначе);
  2. production-аудит слоя DECISION_STREAM: РОВНО одна запись `kind="decision"` в `reader.journal.all_records()` с `payload.event_id == record.event_id`; её `runtime_instance_id`, `execution_run_id`, `instrument_id`, `sequence_number`, `stream_epoch` сверяются с (1) и с DeliveryRecord.
  Расхождение любого поля — typed refusal RUNTIME_WITNESS_MISMATCH (fail-closed).
* Одного `bound_event_id` недостаточно; одной sequence недостаточно — доказывается wiring'ом (CORRECTION-01: единственность event_id по ВСЕМУ отчёту + точные равенства пары) и F2-приёмкой (§3 ниже).

## 2. Event ordering / точка формирования bound event (§4.2)

* Bound event формируется в момент шага 4 `run()` (protected HE-2): DeliveryRecord appended ТОЛЬКО после подтверждённой успешной обработки runtime (синглтон-батч → sink → DispatchOutcome → RECONCILED). Отчёт финализируется в конце прогона.
* Provisioning выполняется ПОСЛЕ успешного завершения прогона (status=="DELIVERED") — единственная точка, удовлетворяющая fail-closed контракту Stage D (см. Architecture Audit §2). Событие уже принято; принадлежит правильному execution run; sequence принадлежит этому событию (CORRECTION-01); instrument identity совпадает; stream epoch совпадает; контекст строится только из допустимого исторического префикса.
* Правила сортировки HE-2 НЕ изменяются ((event_time, FIGI)); FIGI tie-break НЕ изменяется; event delivery semantics НЕ изменяется. F2 не участвует в порядке доставки — она уже зафиксирована в отчёте.

## 3. Identity validation перед handoff (§5.1 задания)

Перед передачей контекста потребителю F2-приёмка проверяет ВСЕ поля:

| Проверка | Источник ожидания | Отказ |
|---|---|---|
| provider status == PROVISIONED | outcome.provider_status | CONTEXT_NOT_PROVISIONED (typed, с reason) |
| context present | outcome.context | CONTEXT_NOT_PROVISIONED |
| context.runtime_instance_id == resolved rid | witness | IDENTITY_MISMATCH_RUNTIME_INSTANCE |
| context.execution_run_id == report.execution_run_id | отчёт | IDENTITY_MISMATCH_EXECUTION_RUN |
| context.instrument_id == record.instrument_id | record | IDENTITY_MISMATCH_INSTRUMENT |
| context.stream_epoch == record.stream_epoch | record | IDENTITY_MISMATCH_STREAM_EPOCH |
| context.bound_event.event_id == record.event_id | record | IDENTITY_MISMATCH_BOUND_EVENT_ID |
| context.bound_event.sequence_number == record.sequence_number | record | IDENTITY_MISMATCH_BOUND_EVENT_SEQUENCE |
| context status ∈ {COMPLETE, INSUFFICIENT_HISTORY} (как есть, без ремапа) | фабрика TC-2 | CONTEXT_STATUS_INVALID |
| self-hash: recomputed_historical_context_sha256(context) == context.historical_context_sha256 | ATD-9 | CONTEXT_INTEGRITY_FAILED |
| per-bar provenance: каждый бар окна — принятый DeliveryRecord того же instrument_id/stream_epoch с той же sequence_number/event_time и OHLCV | отчёт | BAR_PROVENANCE_MISMATCH |

Хотя бы одно несоответствие → typed failure; частично валидный контекст НЕ возвращается (frozen outcome не собирается).

## 4. Context lifecycle (§4.3)

* **Создание:** на каждый bound event — новый `HistoricalContextProvider` (wiring создаёт его на каждый `provision()`; никакого кэша конвертов).
* **Доступность downstream:** сразу после успешной F2-приёмки — через typed handoff в `HistoricalContextDeliveryLedger` (append-only, deep-frozen свидетельства).
* **Передача:** иммутабельный конверт-доставки `HistoricalContextDelivery` (frozen dataclass: 6 identity-полей + context + figi/ticker provenance + provider/context статусы + context sha256 + self-hash приёмки).
* **Актуальность:** конверт привязан к своему bound event пожизненно; контекст одного события НЕ считается контекстом следующего.
* **Исключение повторного использования:** ledger отказывает дубликату (event_id, sequence) — PROVISIONING_DUPLICATE; повторная доставка того же события в тот же ledger — typed refusal (детерминизм replay проверяется НОВЫМ прогоном/новым ledger: hash-равенство конвертов, а не переиспользование объектов).
* **Перенос между инструментами/прогонами исключён:** identity-приёмка 8 полей + witness; ledger дополнительно проверяет согласованность identity-полей конверта с самим контекстом (STALE_CONTEXT_REFUSED при любом несоответствии).
* Устаревший контекст (stale): конверт, чьи identity-поля не совпадают с ожидаемыми полями доставки (например, context.bound_event ≠ envelope.bound_event) — typed refusal, доставка запрещена.

## 5. Context consumer (§4.4 задания)

**Факт:** реального downstream trading-потребителя HistoricalContext в текущей архитектуре НЕТ (Architecture Audit §3). Фиктивный consumer запрещён.

**Реализация:** typed handoff consumer `HistoricalContextDeliveryLedger` — F2-owned, делает РЕАЛЬНУЮ работу, не притворяется торговой логикой:
1. валидирует конверт доставки (структура, identity-согласованность внутренних полей, self-hash контекста);
2. отказывает дубликату bound event (идемпотентность доставки, детерминированное состояние);
3. отказывает stale/чужому контексту;
4. фиксирует append-only deep-frozen свидетельство доставки (identity + статусы + sha256, без wall-clock);
5. предоставляет typed read-only доступ `deliveries()`/`count()`/`digest()` для следующего этапа.

**Честная граница (публично фиксируется):** дальнейшее использование контекста торговой логикой (exit-блоки/оркестрация) — ОТДЕЛЬНЫЙ этап и владельческие решения (BlockExecutionContext v1 — protected H.3). Результат приёмки F2 — PARTIAL — PROVISIONING INTEGRATED, CONSUMER NOT READY (если Stage D реально подключён и handoff доказан).

## 6. Empty / insufficient history (§4.5 задания)

* Существующая семантика сохраняется БЕЗ изменений: `min_bars_required=None` (порог не заявлен; безопасный режим до OD-4) передаётся в wiring/fабрику БЕЗ изменений; пустое окно → COMPLETE при None-пороге (легитимное состояние фабрики, oldest/newest = None); при заявленном пороге → INSUFFICIENT_HISTORY (typed статус конверта, НЕ отказ провайдера).
* Новый порог НЕ вводится; существующие значения НЕ меняются; INSUFFICIENT_HISTORY никогда не подменяется COMPLETE (статус фиксируется в evidence как есть).
* Тесты покрывают оба статуса ЧЕРЕЗ СУЩЕСТВУЮЩИЙ механизм (значение порога в тестах — параметр владельческого вызова провайдера, не production-конфигурация F2).

## 7. Provenance (§5.2 задания)

| Уровень | Доказательство | Механизм |
|---|---|---|
| Dataset | manifest.dataset_sha256 == report.dataset_sha256 | Stage D wiring (fail-closed на каждое чтение) |
| Принятие события | DeliveryRecord в DELIVERED-отчёте (шаг 4 HE-2) | HE-2 + wiring (prepared==delivered==len(events), отсутствие stop-артефактов) |
| Принадлежность бара набору | OHLCV+event_time записи == HistoricalBar набора | Stage D wiring (_verify_records_against_dataset) |
| Принадлежность бара окну инструмента | per-bar сверка F2: каждый бар окна == принятый DeliveryRecord того же instrument_id/stream_epoch, sequence < bound | F2-приёмка BAR_PROVENANCE_MISMATCH |
| Инструментальная identity | instrument_id через проверенную привязку figi→ticker→instrument_id (InstrumentDirectory → report.bindings → manifest) | HE-2 (require_instrument_id) + wiring (_resolve_binding) |
| FIGI | НЕ входит в immutable HistoricalContext (PROTECTED); фигс/ticker фиксируются в F2 evidence-rows на уровне provisioning | Ограничение задокументировано; §2.1.8 — только владельческое решение |
| Audit chain | layer-журналы + AuditLedger реального прогона | H7.4 (protected) |

Если provenance конкретного бара нельзя доказать — приёмка отказывает (BAR_PROVENANCE_MISMATCH), бар не объявляется подтверждённым.

## 8. Error handling — закрытый словарь typed failures F2 (§5.3 задания)

Модуль `historical_engine/context_integration.py`:

```
HistoricalContextIntegrationError(reason_code, detail [, evidence])
```

| Reason code | Покрывает (§5.3) | Механизм отказа |
|---|---|---|
| PIPELINE_REPORT_NOT_DELIVERED | неполный/остановленный прогон | ДО provisioning |
| PIPELINE_DATASET_MISMATCH | чужой dataset | ДО provisioning |
| EXECUTION_ENABLED_VIOLATION | попытка активации исполнения | ДО provisioning (guard) |
| INSTANCE_UNRESOLVED | instrument без экземпляра / >1 | witness (1) |
| RUNTIME_WITNESS_MISMATCH | расхождение rid/identity с аудитом DECISION_STREAM | witness (2) |
| PROVISIONING_DUPLICATE | duplicate provisioning / повторный запрос | дедупликация |
| CONTEXT_NOT_PROVISIONED | provider MISSING/INVALID (event not found, malformed source, insufficient acceptance и т.п. — причина сохраняется verbatim) | приёмка |
| IDENTITY_MISMATCH_* (6 кодов) | sequence/epoch/instrument/run/instance/bound mismatch | приёмка (§3) |
| CONTEXT_STATUS_INVALID | статус вне закрытого словаря | приёмка |
| CONTEXT_INTEGRITY_FAILED | tamper/self-hash | приёмка |
| BAR_PROVENANCE_MISMATCH | повреждение provenance бара | приёмка |
| HANDOFF_DUPLICATE_REFUSED | duplicate request к consumer | ledger |
| HANDOFF_STALE_CONTEXT_REFUSED | повторное использование старого контекста | ledger |
| HANDOFF_DELIVERY_FAILED | consumer exception / сбой записи свидетельства | ledger + integrator |
| PIPELINE_PROVISIONING_FAILURE | агрегированный fail-closed итог pipeline | pipeline |

Эквивалентные typed failures Stage D НЕ дублируются: причины провайдера/wiring (WIRING_*, REASON_*) сохраняются verbatim внутри CONTEXT_NOT_PROVISIONED/PROVENANCE evidence. Искусственные ошибки не создаются.

## 9. Fail-closed обязательства (Phase G)

При любом отказе: НЕТ ложного COMPLETE; НЕТ частично валидного контекста; НЕТ передачи неподтверждённого контекста; НЕТ создания VirtualOrder/VirtualFill/VirtualPosition; НЕТ изменения торгового состояния; НЕТ обхода EXECUTION_DISABLED. Сбой Historical Context НЕ меняет исторический результат: pipeline выполняет существующий production прогон и результат (report/result_sha256/audit) ДО provisioning'а; provisioning-стадия добавляет evidence, но не может изменить уже собранный production результат (read-only потребление замороженных объектов).

## 10. Состав реализации

* `historical_engine/context_integration.py` (новый, F2-owned):
  - `HistoricalContextIntegrationError`, закрытый словарь причин;
  - `HistoricalContextDelivery` (frozen конверт handoff);
  - `HistoricalContextDeliveryLedger` (typed handoff consumer);
  - `HistoricalContextProductionIntegrator` (per-event provisioning: witness → wiring → приёмка → handoff → evidence);
  - `HistoricalContextProductionPipeline` (композиция существующего production пути + provisioning; возврат детерминированного совокупного отчёта);
  - `HistoricalProvisioningEvidenceRow`, `HistoricalContextIntegrationReport` (детерминированные, canonical_sha256).
* Границы импорта модуля: stdlib, historical_engine.{virtual_integration,event_driver,results}, exit_contracts.* (исторический контракт+провайдер), exit_glue.historical_context_wiring. ЗАПРЕЩЕНЫ: сетевые/брокерские модули, candidate, случайность, wall-clock, окружение, приватные атрибуты чужих модулей.
