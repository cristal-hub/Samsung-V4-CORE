# HE-P18 F2 — DATAFLOW

**Задание:** HE-P18 / F2. Компонент: `historical_engine/context_integration.py` (F2-owned). Существующие production-файлы не изменяются.

## 1. Поток данных F2-прогона (все стрелки — фактические вызовы кода)

```
[0] HistoricalDataSource.load (HE-1)                       [protected]
      └─ HistoricalDataset (manifest.dataset_sha256; бары per figi)

[1] VirtualRunConfig                                        [protected]
      └─ HistoricalContextProductionPipeline(config, min_bars_required=None)

[2] VirtualIntegrationBuilder.build(config)                 [protected]
      └─ VirtualIntegration: instances{rid→RuntimeInstance},
         EventDispatcher/SequentialEventLoop, H6/H7.0/H7.1/H7.2.5/H7.3.1,
         H7.5 ExecutionEngine(execution_enabled=False), H7.4 AuditLedger

[3] VirtualHistoryRunner.run()                              [protected]
      └─ HistoricalEventDriver.run()                        [protected]
           ├─ план (InMemoryBarSource per figi; порядок (event_time, FIGI))
           ├─ на каждое событие: clock.advance_to → sink((event,))
           │    └─ HistoricalExecutionSink                   [protected]
           │         ├─ composition.run(interleaved) → DispatchOutcome
           │         ├─ observe_layer_records → AuditLedger
           │         └─ coordinator.deliver() → RECONCILED
           │    → DeliveryRecord appended ТОЛЬКО после подтверждения (шаг 4)
           └─ DeliveryReport (status="DELIVERED", events[])

[4] runner.finalize_audit() → reconcile_layers() == RECONCILED (все 5 слоёв)

[5] HistoricalRunSources.from_virtual_integration
    HistoricalRunResultsCollector.collect → HistoricalRunResult (HE-4)

[6] HistoricalContextProductionIntegrator.provision_all()   [F2, new]
      на КАЖДУЮ DeliveryRecord (порядок доставки отчёта):
      (a) resolve rid: integration.instances → РОВНО 1 по
          (instrument_id, execution_run_id)        [INSTANCE_UNRESOLVED]
      (b) RUNTIME WITNESS: reader.journal kind="decision"
          payload DC-1: event_id/rid/run/instrument/sequence/epoch
          сверка с (a) и DeliveryRecord            [RUNTIME_WITNESS_MISMATCH]
      (c) дедуп: (instrument,event_id,sequence)    [PROVISIONING_DUPLICATE]
      (d) HistoricalContextWiring(dataset, report).provision(...)  [protected]
            ├─ identity/структура запроса          [WIRING_* typed]
            ├─ CORRECTION-01: подлинность bound event по report.events
            ├─ HistoricalDatasetDeliveryWindowSource.read_accepted_records
            │    (DELIVERED; dataset_sha256; счётчики; отсутствие stop-
            │     артефактов; identity/BAR_CLOSED/epoch/binding по записям;
            │     OHLCV+event_time == HistoricalBar набора; полнота
            │     per-instrument == manifest.bar_count)
            ├─ HistoricalContextProvider.build_for_event()  [protected]
            │    правила окна §7; фильтр строго `<`; сборка ТОЛЬКО
            │    HistoricalContextFactory.build (хеш/INSUFFICIENT_HISTORY)
            └─ приёмка wiring: identity + пересчёт self-hash
          → HistoricalProvisioningOutcome
      (e) F2-приёмка: 8 identity-полей + статус контекста +
          self-hash + per-bar provenance (бар == принятая запись отчёта)
          [IDENTITY_MISMATCH_* / CONTEXT_STATUS_INVALID /
           CONTEXT_INTEGRITY_FAILED / BAR_PROVENANCE_MISMATCH]
      (f) HistoricalContextDeliveryLedger.deliver(HistoricalContextDelivery)
          [HANDOFF_* typed; append-only]
      (g) HistoricalProvisioningEvidenceRow (детерминированная)

[7] HistoricalContextIntegrationReport (canonical_sha256; report_sha256)
    HistoricalContextProductionRunOutcome{delivery_report, reconcile_summary,
    historical_run_result, context_integration_report, delivery_ledger}
```

## 2. Каналы передачи

| Канал | Форма | Граница |
|---|---|---|
| принятые события | `DeliveryReport.events` (frozen) | HE-2 → Stage D wiring (duck-typed) + F2 witness |
| identity-запрос | kwargs `provision(runtime_instance_id, execution_run_id, instrument_id, stream_epoch, bound_event_id, bound_event_sequence, min_bars_required)` | F2 → wiring |
| окно контекста | `HistoricalContext` (frozen, factory-only) | wiring → F2 приёмка → конверт доставки |
| typed handoff | `HistoricalContextDelivery` (frozen) → `HistoricalContextDeliveryLedger` | F2 → consumer-канал следующего этапа |
| evidence | `HistoricalProvisioningEvidenceRow` + `HistoricalContextIntegrationReport` | F2 → владелец/документация |

## 3. Дeterminism

Никакого wall-clock/случайности/окружения во всём пути F2 (AST-тест F2-S26; test_f2_s24: два независимых прогона — бит-в-бит identical canonical_json). Порядок provisioning = порядок `DeliveryReport.events` (детерминированный порядок HE-2).

## 4. Что НЕ входит в поток

Исполнение (EXECUTION_DISABLED=True; execution_enabled=False), брокеры, стратегические пересчёты, мутации dataset/report/runtime, FIGI внутри TC-2 (owner decision), PositionContext (F0-OD-A), изменение защищённых контрактов.
