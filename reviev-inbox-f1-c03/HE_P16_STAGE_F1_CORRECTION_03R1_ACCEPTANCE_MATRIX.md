# HE-P16 STAGE F1 — CORRECTION 03R.1 — ACCEPTANCE MATRIX
## Требование задания → реализация → тест/red-team → результат → статус

Дата: 2026-12-14. Реализация = `historical_engine/carrier_integration.py`
(review-поставка 03R.1), метод `_verify_runtime_witness`.

---

## 1. Точечное исправление (§3 задания)

| Требование | Реализация | Тест | Red-team | Статус |
|---|---|---|---|---|
| Связка всех ПЯТИ полей last_event для не-барных событий (event_id, event_type, event_time, sequence_number, source) | полный перебор пяти полей в `_verify_runtime_witness` (единый блок для всех событий) | RT-01, RT-02, RT-03, RT-05 (все 5 полей) | RT-58, RT-59, RT-60, RT-62, RT-64 | **ЗАКРЫТО** |
| Сохранить events_processed/cursor/witness-наличие/fail-closed | прежние проверки без изменений | RT-06a/b, RT-07 | RT-63 | **СОХРАНЕНО** |
| Существующий reason code PARITY_RUNTIME_WITNESS_MISMATCH | используется без изменений; словарь 36 не расширялся | все негативы | RT-58…RT-64 | **СОБЛЮДЕНО** |
| Отказ: не менять state/журнал/сертификаты, без скрытого restore | транзакционность observe (отказ до коммита) | каждый негатив проверяет дайджесты | — | **СОБЛЮДЕНО** |
| BAR_CLOSED: сохранить last_bar==payload (5 OHLCV), не ухудшить | bind 5 полей выполняется ДО last_bar-проверки; последняя без изменений | `test_rt01_bar_payload_check_preserved_after_5field_bind` | RT-02 (03R) | **СОХРАНЕНО** |
| Не ослаблять проверку ради тестов | diff старых тестов 03R→03R.1 пуст | — | — | **СОБЛЮДЕНО** |

## 2. Тесты RT-01…RT-07 (§4 задания)

| ID | Сценарий | Тест | Результат |
|---|---|---|---|
| RT-01 | event_type substitution | `test_rt01_nonbar_event_type_substitution_refused` | PASS (refusal + state unchanged) |
| RT-02 | event_time substitution | `test_rt02_nonbar_event_time_substitution_refused` | PASS |
| RT-03 | source substitution | `test_rt03_nonbar_source_substitution_refused` | PASS |
| RT-04 | positive control (подлинное событие) | `test_rt04_nonbar_genuine_observe_accepted` | PASS (commit, ленты не расширяются) |
| RT-05 | field-by-field матрица 5 полей | `test_rt05_nonbar_matrix_event_id_substitution_refused`, `…_event_type_time_source_refused`, `…_sequence_number_refused` + перекрёстные ссылки на RT-01/02/03 и `test_c03r_non_bar_substitution_refused_by_witness` (event_id+payload, 03R) | PASS (все 5 полей) |
| RT-06 | malformed/missing last_event (публичные средства: reset(); инкарнация с тем же rti без коммитов) | `test_rt06_nonbar_missing_last_event_after_reset`, `test_rt06_nonbar_missing_committed_state` | PASS |
| RT-07 | non-bar sequence/cursor mismatch | `test_rt07_nonbar_continuity_cursor_refused`, `test_rt07_nonbar_stale_witness_same_identity_family` | PASS |
| +guard | BAR_CLOSED не ухудшен | `test_rt01_bar_payload_check_preserved_after_5field_bind` | PASS |

## 3. Полная регрессия 03R (§6 задания)

| Требование | Результат | Статус |
|---|---|---|
| Все тесты Correction 03R | 31 passed (correction03r-файл) + 37 (correction03) + C01/C02-наборы | PASS |
| Все тесты Stage F1 | в составе historical_engine 766 passed | PASS |
| Полный пакет historical_engine | 766 passed | PASS |
| Import-boundary | зелёный (в составе пакета) | PASS |
| Protected SHA audit | 26/26 до и после (`…_03R1_PROTECTED_SHA_AUDIT.txt`) | PASS |
| Adversarial B-1…B-8 | red-team 65 кейсов: 56 DETECTED / 8 CONTROL_OK / 1 DOCUMENTED / **0 BYPASS** | PASS |
| Multi-segment/persistence/strict-restore | наборы 03R + C01/C02 зелёные; RT-35…RT-45 | PASS |
| Crash-window Option A | RT-09/RT-35, restore-матрица | PASS |
| Команда/версия/exit/counts/дата | `…_03R1_REGRESSION_LOG.txt` + `…_03R1_TEST_REPORT.md` (Python 3.12.16 честно) | PASS |
| Baseline-отказы не тронуты, доказаны | stash-прогон на чистом 0ba675fd: G6 1 failed, candidate ModuleNotFoundError | PASS |

## 4. Производственные границы (§8 задания)

| Требование | Доказательство | Статус |
|---|---|---|
| Рабочий `historical_engine/carrier_integration.py` не менялся | committed sha @0ba675fd == C02 `034fb54a…`; правки только в review-копии | PASS |
| 03R.1 только в review-поставке | структура ZIP (исторические 03R-документы не тронуты в inbox) | PASS |
| Stage H.3 не изменён | state.py и весь H.3 — protected 26/26 | PASS |
| Stage E / D / B / Composition / публичные поверхности | protected 26/26 | PASS |
| `exit_contracts/carriers/bar_progression.py` не изменён | protected SHA PASS | PASS |
| Стратегия/торговая логика не затронуты | изменения только в witness-методе Stage F1 | PASS |
| Нет live/broker/order-функций | скан: только safety-декларация в шапке (строка 192) | PASS |
| Witness через публичный API без модификации H.3 | используется `state_payload()`; STOP не активирован | PASS |

## 5. Артефакты (§10–11)

10 документов 03R1 + regression log + manifest + ZIP
`SAMSUNG_V4_CORE_STAGE_F1_CORRECTION_03R1_TRUSTED_PARITY.zip`
(root-extractable; проверен распаковкой в чистый клон 0ba675fd →
**766 passed**; manifest `sha256sum -c` — OK после распаковки).
Исторические документы 03R сохранены владельцем в inbox — не
переписаны.

## 6. ИТОГ

Все обязательные пункты выполнены → статус:
**READY FOR INDEPENDENT AUDIT** (решение о приёмке — за владельцем;
внутренний red-team выполнен тем же исполнителем).
