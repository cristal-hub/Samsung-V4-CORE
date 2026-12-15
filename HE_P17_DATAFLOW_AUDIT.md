# HE-P17 — DATAFLOW AUDIT (Event Delivery и идентичность событий, §3)

**ОБНОВЛЕНО R1:** база поставки в main — `3d8b3e6f0db377e0f0c7a8ab97cf65651eb56c5c`; проверки S06/S07/S08/S11 заменены на точные typed-отказы контракта wiring (закрытый словарь reason'ов + счётчик вызовов провайдера); метки уровня — LEVEL A/B (см. ARCHITECTURE_MAP §7).

## 1. Полный путь исторического события (CODE-VERIFIED)

| Шаг | Где | Факт | Ссылка |
|---|---|---|---|
| 1. Создание события | InMemoryBarSource.events() | BAR_CLOSED из проверенных баров HE-1; payload deep-frozen | bar_source.py:214-270 |
| 2. Event ID | InMemoryBarSource._make_event_id | `<type>-<seq:06d>-<sha256(instrument_id|execution_run_id|stream_epoch)[:16]>`; детерминирован, без часов | bar_source.py:197-212 |
| 3. Sequence | InMemoryBarSource.events() | 1..N непрерывно ВНУТРИ потока; внутренняя проверка нумерации (fail-closed) | bar_source.py:227-247 |
| 4. Связь ID↔sequence | событие frozen; ID содержит seq+stream-identity | подмена seq без смены ID невозможна в рамках объекта | events.py:180+ |
| 5. Instrument | instrument_id — валидатор H.3; FIGI-привязка — InstrumentDirectory.require_instrument_id | figi НЕ выводится из имени файла | event_driver.py:411-425 |
| 6. Epoch | stream_epoch явный аргумент (>=1) | бар/событие несут его в полях | bar_source.py:91-95 |
| 7. Event type | RuntimeEventType enum, закрытый набор | неизвестный тип → InvalidEvent | events.py:from_mapping |
| 8. Момент «принято» | DispatchOutcome accepted (H.5 dispatcher) + HE-2-A проверка результата | «успешный возврат ≠ успешная обработка» | event_driver.py:581-598 |
| 9. DeliveryReport | DeliveryRecord (frozen) добавляется ТОЛЬКО после подтверждения обработки | delivered_count — обработанные без отказа | event_driver.py:599-610 |
| 10. Подтверждение идентичности получателем | sink: event.event_id ∈ result.delivered; DecisionJournal delivery_failure-дельта; H7.4 record_sha256 | тройная проверка | virtual_integration.py:866-908 |

## 2. Проверки невозможности подмен (все — CODE-VERIFIED + TEST-VERIFIED)

| Угроза | Защита | Тест |
|---|---|---|
| Подмена события другим с похожими параметрами | RuntimeEvent frozen + payload deep-frozen (TypeError при мутации); parity-контур F1 пересчитывает дайджест | TEST (F1 correction03r; events deep_freeze) |
| Повторное использование event ID | ID детерминирован от (stream identity, seq); повторная доставка → H.3 отклоняет устаревшую последовательность → sink EventSinkRuntimeRejectionError(H3_REJECTED) | TEST: HE-P17 S09 (TEST-VERIFIED) |
| Использование sequence другого события | sequence принадлежит потоку; TC-2 фабрика: строгое `<` bound.sequence_number | TEST: HE-P17 S08 — ОБА направления подмены (реальный ID + чужой sequence; чужой ID + sequence исходного), typed `BOUND_EVENT_SEQUENCE_MISMATCH` + провайдер не вызван (R1-усиление) |
| Событие другого инструмента | окна провижинятся ТОЛЬКО по instrument_id запроса; привязка FIGI проверена directory; принадлежность баров provenance доказана значениями против dataset (R1) | TEST: HE-P17 S05 (реальный HistoricalContext: identity/bound event/sequence-префикс/совпадение значений с барами FIGI_A и несовпадение с FIGI_B) |
| Событие другой эпохи | wiring: report_epoch != request → typed отказ ДО провайдера (`HistoricalContextProvisioningError`, reason == STREAM_EPOCH_MISMATCH — R1: точный код вместо строкового поиска; провайдер не вызван) | TEST: HE-P17 S06 |
| Подмена типа события | закрытый enum RuntimeEventType; InMemoryBarSource фильтрует BAR_CLOSED; не-бар события не дают баров (TC-2) | CODE + TEST |
| Отсутствующее/неоднозначное событие как bound event | Stage D `_verify_bound_event_authenticity`: (id, seq) == ровно одно принятое событие DeliveryReport; отказ до провайдера | TEST: HE-P17 S07 (typed BOUND_EVENT_NOT_FOUND) / S11 (6 ветвей: NOT_FOUND/SEQUENCE_MISMATCH/чужая epoch записи → typed INVALID провайдера/INSTRUMENT_MISMATCH/пустая история → 'empty_dataset' — R1) |

## 3. bound_event_id + bound_event_sequence (особое внимание §3)

- Требование задания: пара обязана соответствовать ОДНОМУ реально принятому событию, а не просто присутствовать в envelope.
- Факт: доказательство подлинности реализовано в HistoricalContextWiring._verify_bound_event_authenticity (exit_glue/historical_context_wiring.py:733-848) — точное совпадение ОДНОЙ записи DeliveryReport.events по id+seq+instrument+epoch.
- Статус: **TEST-VERIFIED** (HE-P17 S07/S08/S11 — усилены R1: точные закрытые reason-коды + счётчик вызовов провайдера; exit_glue suite 85 тестов). Граница: сам wiring пока НЕ подключён к production pipeline (см. ARCHITECTURE_MAP §3.1, подтверждено R1 — HE_P17_R1_G01_BOUNDARY.md) — т.е. в текущем production-пути bound-event потребителя нет; контракт и его подлинность доказаны на принятом provisioning-механизме (LEVEL B, не production-integration). В реестре: H-P17-G01.

## 4. Проверки идентичности по ФАКТИЧЕСКИМ контрактам (не по упрощённым объектам)

- Все проверки идут через публичные классы H.3/H.5/H.7 (RuntimeEvent, DispatchOutcome, ExecutionEngineResult, DeliveryReport, journal-записи) — упрощённых тестовых объектов в production-пути нет. VERIFIED.
- Ledger-граница: подмена record_sha256 слоя → AuditEvaluationError + LEDGER-инцидент, дефектная запись НЕ входит в chain (TEST-VERIFIED: HE3-T09; HE-P17 S17 — цепь остаётся VERIFIED).

## 5. Итог раздела

Идентичность событий сохраняется на всём пути: Data → (файл sha256, dataset_sha256) → RuntimeEvent (stream-identity hash + seq) → DeliveryRecord → journal-записи (record_sha256) → AuditRecord (record_sha256 слоя, event_id, stream_epoch) → HE-4 result (dataset_provenance, result_sha256). Разрыв канала провенанса на любом участке обнаруживается fail-closed (reconcile/verify_chain/record_sha256-пересчёт).
