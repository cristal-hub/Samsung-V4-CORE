# HE-P16 STAGE F1 — CORRECTION 03R.1 — CHANGELOG
## Полный список изменений и причина каждого

Дата: 2026-12-14. Базис: чистый клон `0ba675fd9a1f0a9777db3e45af2a093a9da3de61`
+ применённая поставка Correction 03R из `reviev-inbox-f1-c03/`
(манифест 17/17 OK). Рабочий корень репозитория НЕ редактировался.

---

## historical_engine/carrier_integration.py

| # | Изменение | Причина |
|---|---|---|
| 1 | `_verify_runtime_witness`: блок связки last_event — прежняя проверка двух полей (event_id, sequence_number) заменена полным перебором ПЯТИ полей: event_id, event_type (`event.event_type.value`), event_time, sequence_number, source; расхождение любого — `PARITY_RUNTIME_WITNESS_MISMATCH` (существующий код) с именем поля и обоими значениями | Дефект 03R: `with_committed_event` (H.3 state.py) формирует last_event из пяти полей; проверка двух не доказывала соответствие остальных — для не-барных событий witness единственный слой связки (сертификация не вызывается). §3 задания: «Не ограничивайся проверкой event_id и sequence_number» |
| 2 | Связка применена к ЛЮБОМУ событию (bar_payload=True проходит перебор до last_bar-проверки) | Строгое усиление барного пути без ослабления; для баров после перебора полей работает прежняя проверка `last_bar == payload["bar"]` (5 OHLCV) |
| 3 | Docstring метода — пункт (2) переписан на пять полей, помечен Correction 03R.1 | Документация на месте (§10) |
| 4 | Формулировка отказа сохраняет подстроки прежних утверждений («последний коммит», «last_event», имя поля) | Совместимость: прежние тесты 03R/C02/C03 остались зелёными БЕЗ правок |

НЕ изменено: H.3, Stage E/D/B, Composition, reason codes (36),
контракты observe/correlation/restore, охрана полей, транзакционность.

## historical_engine/tests/test_stage_f1_correction03r1_nonbar_witness.py

| # | Изменение | Причина |
|---|---|---|
| 5 | НОВЫЙ файл, 12 тестов: RT-01 (event_type), RT-02 (event_time), RT-03 (source), RT-04 (positive control), RT-05 (field-by-field матрица: event_id / event_type+time+source / sequence_number через «легитимный коммит → та же identity seq+1»), RT-06a/b (missing last_event: reset(); инкарнация с тем же rti без коммитов), RT-07a/b (cursor continuity; stale при подлинной идентичности), regression guard (BAR_CLOSED payload-проверка сохранена; позитив после отказа) | §4 задания: обязательные отдельные негативы; §5: атаки через реальную границу observe_accepted с реальным outcome и доказательством побитовой неизменности |

## Прочие файлы

| # | Изменение | Причина |
|---|---|---|
| 6 | 10 документов `HE_P16_STAGE_F1_CORRECTION_03R1_*` + regression log + SHA manifest | §10–11 задания |
| 7 | Исторические документы 03R в inbox НЕ тронуты | §10: не переписывать историю |

## Прогон (сводка; детали в TEST REPORT)

* 03R.1 suite: 12 passed. historical_engine: 766 passed (ни один
  прежний тест не изменён). Полный per-package: все наборы зелёные;
  audit_ledger G6 (1 failed) и candidate collection — предсуществующие,
  доказаны на чистом `0ba675fd` (stash).
* Red-team: 65 кейсов — 56 DETECTED / 8 CONTROL_OK / 1 DOCUMENTED /
  0 BYPASS (exit 0).
* Protected SHA: 26/26 до и после. ZIP: распакован в чистый клон →
  766 passed; manifest `sha256sum -c` OK.
