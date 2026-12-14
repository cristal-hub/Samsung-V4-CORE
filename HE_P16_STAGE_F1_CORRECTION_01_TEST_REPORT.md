# HE-P16 — STAGE F1 CORRECTION 01 TEST REPORT
# ОТДЕЛЬНЫЙ ТЕСТОВЫЙ ОТЧЁТ (дополнение к CORRECTION_01_REPORT)

**HEAD: `a747ab68dcf0587df845b9db629cc23011b76a26` (не менялся).**
[Correction 02: значение относится к моменту выполнения работ Correction 01 (baseline C01); текущий HEAD на момент проверки Correction 02 — `237f82df03a3c8516d63807ad1766741adfdf70e` — см. HE_P16_STAGE_F1_CORRECTION_02_TEST_REPORT.md.]
**Дата прогона: 2026-12-14. Окружение: локальный python3/pytest, без сети/wall-clock в тестируемом коде.**
**Прежние тесты не изменялись; новые тесты — отдельным файлом.**

---

## 1. Итоги per-package регрессии (22 набора, раздельные запуски — прецедент F0 §4.6 / F1)

| Набор | Результат |
|---|---|
| Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests | 150 passed (1.53s) |
| Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests | 159 passed, 1 skipped (0.91s) |
| exit_contracts/tests | 445 passed (1.70s) |
| exit_glue/tests | 85 passed (0.88s) |
| runtime_orchestration/tests | 85 passed (0.99s) |
| virtual_execution/tests | 312 passed (4.83s) |
| virtual_position/tests | 207 passed (2.48s) |
| decision_engine/tests | 180 passed (12.12s) |
| decision_stream/tests | 62 passed (0.90s) |
| signal_interpretation/tests | 53 passed (0.66s) |
| risk_gate/tests | 93 passed (1.08s) |
| audit_ledger/tests | 145 passed (1.31s) |
| execution_audit_glue/tests | 54 passed, 3 warnings (2.24s) |
| historical_engine/tests | **649 passed** (11.25s) |
| verification/h7_5_gate2_pre | 89 passed (5.29s) |
| verification/h7_6_r2 | 108 passed, 9 skipped (0.73s) |
| verification/h7_6_r3 | 259 passed, 11 skipped (1.03s) |
| verification/h7_6_r4 | 218 passed, 5 skipped (2.24s) |
| verification/h7_6_r5 | 128 passed, 7 skipped (1.56s) |
| verification/h7_6_r6 | 106 passed, 2 skipped (2.78s) |
| verification/h7_6_r7 | 82 passed, 1 skipped (3.99s) |
| verification/h7_6_r8 | 39 passed (55.13s) |

**Итого: 3708 passed + 36 skipped + 0 failed.**
Сверка с поставкой F1: 3699 passed + 36 skipped; Correction 01 добавляет
ровно 9 новых тестов (3699 + 9 = 3708). historical_engine: 649 = 553 (F0)
+ 87 (F1) + 9 (Correction 01) — все существующие без изменений.

**candidate (документированный НЕ-зелёный набор, НЕ маскируется):**
`cd candidate && python -m pytest tests` → **9 failed, 549 passed,
35 skipped** — РОВНО пре-существующее состояние F0 и F1 (9 отказов —
tests/test_screener.py (6) и tests/test_strategy.py ADX (3); причина —
заглушка pandas_ta_classic без реального API в legacy-окружении пакета;
кандидат защищён, не исправлялся, к Stage F1 отношения не имеет).

---

## 2. Новые тесты Correction 01 (файл
`historical_engine/tests/test_stage_f1_correction01_audit.py`, 9 тестов)

### 2.1 Замечание 1 — атомарность (5 тестов)

| Тест | Что доказывает | Результат |
|---|---|---|
| `test_c01_commits_are_separate_and_ordered_runtime_first_carrier_second` | Два коммита раздельны и упорядочены (runtime → carrier); в окне курсоры `(экземпляр=3, контур=2)`; завершение observe синхронизирует `(3,3)` | passed |
| `test_c01_termination_in_window_runtime_ahead_carrier_unchanged` | Точное состояние при терминации в окне: экземпляр +1 событие (trace-запись есть), контур побитово прежний, сертификат N не существует | passed |
| `test_c01_termination_in_window_consistent_pair_restart_resumes` | Исход рестарта A (согласуемая пара): instance-first restore, зеркало проходит, повторная доставка события N штатна, финал ПОБИТОВО равен непрерывному прогону | passed |
| `test_c01_termination_in_window_desynced_pair_restore_refused` | Исход рестарта B (рассогласованная пара): `CONTOUR_RESTORE_CURSOR_MISMATCH`, fail-closed, частичного restore нет | passed |
| `test_c01_owner_snapshot_misalignment_reverse_direction_refused` | Зеркало курсора выявляет рассогласование и в направлении «контур впереди» (перекрёстная каденция снапшотов владельца) | passed |

### 2.2 Замечание 2 — sequence gaps (2 теста)

| Тест | Что доказывает | Результат |
|---|---|---|
| `test_c01_real_runtime_rejects_sequence_gap_before_carrier` | РЕАЛЬНЫЙ H.3 runtime отклоняет gap (`OutOfOrderEvent` → `H3_REJECTED`) ДО контура; контур и экземпляр побитово не изменены; штатное событие 3 после попытки gap принимается | passed |
| `test_c01_stage_e_codec_gap_tolerance_unchanged` | НЕИЗМЕНЁННЫЙ Stage E codec принимает последовательность сертификатов 2, 5 (gap 3..4): `progression_count == 2`, `last_bar_sequence_number == 5` — семантика Stage E не тронута | passed |

### 2.3 Замечание 3 — корреляция (2 теста)

| Тест | Что доказывает | Результат |
|---|---|---|
| `test_c01_mixed_report_non_bar_record_not_missing_certificate` | Смешанный отчёт (BAR_CLOSED + ПРИНЯТЫЙ non-BAR): non-BAR не пропущенный сертификат (`CORRELATED`, `record_count == 5`, `non_bar_closed_records_skipped == 1`), не двигает прогрессию (`progression_count == 5`); отрицательный контроль: пропуск сертификата обнаруживается и на смешанном отчёте | passed (после исправления) |
| `test_c01_mixed_report_progression_view_untouched_by_non_bar` | Носитель после принятого не-барного события реставрируется строгим restore; корреляция с чистым отчётом CORRELATED | passed |

**Хронология дефекта (честно, без подгонки):**
1. Прогон новых тестов на коде ДО исправления корреляции:
   **8 passed, 1 failed** — `test_c01_mixed_report_non_bar_record_not_
   missing_certificate` падал с `CorrelationMismatchError: лента
   сертификации (5) != принятый поток отчёта (6) — есть пропущенные
   сертификаты` (точное воспроизведение замечания 3).
2. (Три рестарт-теста на этом этапе требовали сборки неактивированного
   экземпляра — в фабрику `assemble_f1_instance` добавлен аддитивный
   параметр `activate: bool = True`; прежние вызовы идентичны.)
3. После исправления `correlate_delivery_report` — **9 passed**; все
   87 прежних тестов зелёные без единой правки.

---

## 3. Прежние наборы Stage F1 (без изменений, SHA байт-в-байт)

| Файл | Тестов | SHA-256 (манифест F1 → факт) |
|---|---|---|
| test_stage_f1_import_boundaries.py | 16 | `0c7e86ba…` = `0c7e86ba…` ✓ |
| test_stage_f1_certification.py | 20 | `99a31432…` = `99a31432…` ✓ |
| test_stage_f1_carrier_runtime.py | 16 | `5efc9e26…` = `5efc9e26…` ✓ |
| test_stage_f1_restore_tampering.py | 15 | `f0f61e04…` = `f0f61e04…` ✓ |
| test_stage_f1_delivery_correlation.py | 17 | `ec151618…` = `ec151618…` ✓ |
| test_stage_f1_driver_end_to_end.py | 3 | `491d558d…` = `491d558d…` ✓ |

Совместный прогон прежних + новых: **96 passed** (87 + 9).

---

## 4. Дополнительные проверки (вне pytest)

| Проверка | Результат |
|---|---|
| Скан альтернативных путей сертификата (все .py деревьев поставки, включая candidate/verification/H.2/H.3/durable_persistence) | `CertifiedAcceptedEvent(` — только producer; `certify_accepted_bar_closed(` — producer + контур; импорт `event_certification` — только контур. Нарушений: 0 |
| Защищённые файлы против baseline SHA-256 (после исправления пути) | **26 PASS / 0 FAIL / 0 SKIP** |
| git | HEAD `a747ab6` неизменен; 0 модификаций tracked-файлов; untracked: F1-файлы + файлы Correction 01 |

---

## 5. Инструкции воспроизведения для владельца

```
# 1. Манифест поставки (из корня репозитория после распаковки ZIP)
sha256sum -c HE_P16_STAGE_F1_SHA256_MANIFEST.txt

# 2. Только набор Correction 01 + прежний F1-набор
python -m pytest historical_engine/tests/test_stage_f1_correction01_audit.py \
  historical_engine/tests/test_stage_f1_import_boundaries.py \
  historical_engine/tests/test_stage_f1_certification.py \
  historical_engine/tests/test_stage_f1_carrier_runtime.py \
  historical_engine/tests/test_stage_f1_restore_tampering.py \
  historical_engine/tests/test_stage_f1_delivery_correlation.py \
  historical_engine/tests/test_stage_f1_driver_end_to_end.py -q
# ожидание: 96 passed

# 3. Полный регресс (наборы запускаются РАЗДЕЛЬНО — прецедент F0/F1;
#    полный список и ожидания — §1 этого отчёта)
# ожидание суммарно: 3708 passed, 36 skipped, 0 failed

# 4. candidate — отдельным документированным обходом:
#    9 failed / 549 passed / 35 skipped (пре-существующее, не маскируется)

# 5. Защищённые файлы: см. HE_P16_STAGE_F1_PROTECTED_FILES_AUDIT.txt
#    (26 PASS / 0 FAIL / 0 SKIP; пути от корня репозитория)
```

## 6. Известные ограничения тестовой базы (честно)

* Сценарии «терминации в окне» моделируются штатными публичными
  вызовами (`loop.run` без последующего `observe_accepted`) в той же
  последовательности, что и в `CertifiedProgressionSink.__call__` —
  реальное уничтожение процесса ОС-уровня не подменяет тестов (протест
  симулирует ТОЧКУ отказа, а не способ её достижения).
* DeliveryRecord не-барного события в смешанном отчёте строится тестовым
  слоем ([FIXTURE]): контракт HE-2 драйвера формирует только BAR_CLOSED
  записи (доказано кодом драйвера); само не-барное событие в тесте
  РЕАЛЬНО принято runtime (sink → loop → dispatcher → process_event).
* Полный post-run parity harness (F3) и подключение композиции (F2) —
  вне скоупа F1 и Correction 01.
