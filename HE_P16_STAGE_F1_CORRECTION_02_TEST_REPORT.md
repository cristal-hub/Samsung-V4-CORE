# HE-P16 — STAGE F1 — CORRECTION 02 — TEST REPORT

**Проверка выполнена на HEAD:** `237f82df03a3c8516d63807ad1766741adfdf70e`
(ветка `main`; владелец закоммитил поставку Correction 01 коммитами
`2b43e68` + `237f82d`). Baseline Correction 01: `a747ab68…` (исторический).
**Команды тестирования** — §5. **Точное число:** 3745 passed + 36 skipped +
0 failed (22 набора) + candidate 549 passed / 35 skipped / 9 failed
(документированный пре-существующий не-зелёный набор, РОВНО состояние
F0/C01 — zero regressions).
**Не писать «все тесты зелёные» без прогонов: все приведённые числа —
фактические прогоны pytest на этой машине; статические проверки
перечислены отдельно (§6).**

---

## 1. Новые тесты Correction 02 — 37

### 1.1 `test_stage_f1_correction02_payload_parity.py` — 31 тест (payload parity)

| Категория | Тесты | Что доказывают |
|---|---|---|
| Позитив | `test_c02_parity_real_run_verified_four_witnesses`, `test_c02_parity_summary_deterministic_with_parity`, `test_c02_parity_observation_immutable_and_raw` | РЕАЛЬНЫЙ прогон: `payload_parity="VERIFIED"`, `parity_fields_compared = 5×N`; наблюдение == запись отчёта == payload принятых событий == `last_bar` committed-состояния ЭКЗЕМПЛЯРА == `last_bar` контейнера контура (четыре независимых свидетельства через публичные API); сводка детерминированна; наблюдение иммутабельно, RAW-значения |
| Frozen payload (runtime-доказательство звена 1 цепочки) | `test_c02_parity_payload_deep_frozen_runtime_backed` | Попытки записи в событие (FrozenInstanceError), payload/вложенный бар (TypeError, MappingProxyType) отклоняются — иммутабельность payload технически enforced, не предположение |
| Негатив per-field | `test_c02_parity_detects_single_field_tampering` ×5 (open/high/low/close/volume) | Подмена РОВНО ОДНОГО OHLCV-поля одной записи (метаданные нетронуты) → `CORRELATION_PAYLOAD_MISMATCH` с именем поля и обоими значениями. Если бы корреляция не читала содержимое — отказов бы не было |
| Некорректные значения | `test_c02_parity_refuses_non_finite_and_non_numeric_record` ×5 (bool/NaN/±Inf/строка) | Отказ БЕЗ сравнения значений и БЕЗ приведения типов |
| Одинаковые метаданные, разный OHLCV | `test_c02_parity_same_metadata_different_ohlcv_detected` | Подменная запись из РЕАЛЬНОГО RuntimeEvent с побитово теми же метаданными (event_id детерминирован identity потока + sequence) и другим ВАЛИДНЫМ payload → детект по содержимому. Прямое доказательство требования «тесты проверяют содержимое принятого события, а не два источника с одинаковыми метаданными» |
| Missing/malformed payload (defensive-слой захвата) | `test_c02_parity_capture_refuses_missing_or_malformed_payload` ×8 | Отказ `PARITY_PAYLOAD_INVALID` (штатный валидатор H.3 `validate_bar_payload` + строгие числовые проверки); никакого молчаливого пропуска/дефолтов |
| Граница реальной операции | `test_c02_parity_h3_never_builds_malformed_bar_events` | RuntimeEvent с malformed payload НЕ СОБИРАЕТСЯ H.3 (InvalidEvent) → capture никогда не видит некорректный payload в реальной операции (defensive-слой, не маскировка) |
| Coverage | `test_c02_parity_refuses_incomplete_parity_tape`, `test_c02_parity_restored_carrier_has_empty_segment_tape`, `test_c02_parity_refuses_unbound_or_forged_observations` ×2 | Неполная/перепутанная/подменная лента наблюдений → `CORRELATION_PARITY_COVERAGE_MISMATCH`; restore очищает сегментную ленту (fail-closed без явных наблюдений; CORRELATED с реальными наблюдениями прогона) |
| RAW capture | `test_c02_parity_capture_positive_returns_raw_values` | Валидный payload → наблюдение с RAW значениями, без преобразований |
| Мульти-сегментный рестарт | `test_c02_parity_multi_segment_restart_correlated` | Окно → согласованная пара → рестарт → повторная доставка 3..6: parity CORRELATED по конкатенированным лентам (сертификаты + наблюдения); подмена volume в любом сегменте ловится и после рестарта |
| Два инструмента | `test_c02_parity_two_instrument_run_per_carrier` | Parity не смешивает потоки: ленты per instrument; оба контура CORRELATED |

### 1.2 `test_stage_f1_correction02_decision_a.py` — 6 тестов (OD-F1-C01-01, вариант A)

| Условие решения A | Тест |
|---|---|
| Штатное обновление RuntimeInstance и carrier | `test_da01_normal_paired_update_cursors_move_together` |
| Моделирование аварии между двумя обновлениями (точное состояние пары, побитовая неизменность контура) | `test_da02_termination_in_window_exact_pair_state` |
| Обнаружение рассогласования при strict restore + никакого частичного restore (побитовый портрет после отказа) | `test_da03_strict_restore_fails_closed_on_desynced_pair` |
| Отсутствие автоматического repair / скрытого догоняющего продвижения | `test_da04_no_auto_repair_no_hidden_catchup` |
| Отсутствие молчаливого принятия после отказа restore | `test_da05_no_silent_acceptance_after_refused_restore` |
| Завершение окна — только с доказательством (подменный исход/событие → `TRACE_RECORD_NOT_FOUND`; реальный исход закрывает окно — дизайн-точка, не repair) | `test_da06_window_completion_is_proof_gated` |

## 2. Регрессия: существующие проверки F1 сохранены

| Файл | Тестов | Изменения Correction 02 |
|---|---|---|
| `test_stage_f1_carrier_runtime.py` | 16 | 1 тест: закреплённая длина закрытого словаря причин 22 → 25 (словарь расширен ровно тремя кодами parity; смысл теста — закрытость и fail-closed конструктора — сохранён; изменение задокументировано в докстринге теста) |
| `test_stage_f1_delivery_correlation.py` | 17 | 1 вызов `correlate_delivery_report` адаптирован к усиленному контракту: восстановленная жертва несёт пустую сегментную parity-ленту → тестовый слой передаёт РЕАЛЬНЫЕ parity-наблюдения прогона (`parity_records=…`); intent теста (прогрессионный mismatch) сохранён |
| `test_stage_f1_restore_tampering.py` | 15 | Аналогично: 1 вызов с `parity_records=…`; fake-отчёт-свидетель теперь собирает OHLCV из payload РЕАЛЬНЫХ событий плана (был константный) — intent теста (пере-штампованный счётчик ловится пост-фактум) сохранён |
| `test_stage_f1_certification.py` | 20 | без изменений |
| `test_stage_f1_import_boundaries.py` | 16 | без изменений (allowlist соблюдён: расширение `from strategy_runtime.events import …` в рамках allowlisted модуля; `dataclasses`/`math` НЕ импортируются в production-модули) |
| `test_stage_f1_driver_end_to_end.py` | 3 | без изменений |
| `test_stage_f1_correction01_audit.py` | 9 | без изменений |
| Прочие пакеты (H2/H3/exit_contracts/…/verification) | 3133 | без изменений, все прогоны идентичны C01 |

Ни один существующий тест не ослаблен: все три правки — адаптация к
СТРОЖЕ контракту корреляции и уточнение закреплённого счётчика,
каждая задокументирована в комментарии на месте и в отчёте.

## 3. Соответствие обязательному перечню тестов ТЗ Correction 02 §4

**Архитектурное решение A** — штатное обновление (DA-01); авария между
обновлениями (DA-02, c01-тесты); обнаружение рассогласования при strict
restore (DA-03, c01 исход B/reverse); отказ восстановления при
несовпадающих состояниях (DA-03/DA-05); отсутствие автоматического
repair (DA-04/DA-05/DA-06); отсутствие скрытого догоняющего продвижения
(DA-04). ✔

**Payload parity** — изменение только open/high/low/close/volume (по
одному тесту на поле); совпадающий payload (позитив); отсутствующий и
некорректный payload (defensive-слой + граница H.3); одинаковые
метаданные при различном OHLCV. ✔

**Регрессия** — существующие проверки F1 сохранены (§2); смешанные
BAR_CLOSED + MARKET_DATA_UPDATE (c01 mixed-report тесты, без изменений);
chronology/identity/duplicates/gaps/non-bar (H.3 suite 150 passed +
F1 restore/driver suites); persistence/restore и fail-closed
(restore_tampering 15 passed); Correction 02 не ломает публичные
контракты (import_boundaries 16 passed; SHA-манифест 26/26 PASS). ✔

## 4. Прогоны: фактические результаты (полный per-package список)

Команда: см. §5. Результаты (pytest -q):

| Набор | Результат |
|---|---|
| Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests | 150 passed |
| Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests | 159 passed, 1 skipped |
| exit_contracts/tests | 445 passed |
| exit_glue/tests | 85 passed |
| runtime_orchestration/tests | 85 passed |
| virtual_execution/tests | 312 passed |
| virtual_position/tests | 207 passed |
| decision_engine/tests | 180 passed |
| decision_stream/tests | 62 passed |
| signal_interpretation/tests | 53 passed |
| risk_gate/tests | 93 passed |
| audit_ledger/tests | 145 passed |
| execution_audit_glue/tests | 54 passed |
| historical_engine/tests | **686 passed** (= 649 на C01 + 37 новых Correction 02) |
| verification/h7_5_gate2_pre | 89 passed |
| verification/h7_6_r2 | 108 passed, 9 skipped |
| verification/h7_6_r3 | 259 passed, 11 skipped |
| verification/h7_6_r4 | 218 passed, 5 skipped |
| verification/h7_6_r5 | 128 passed, 7 skipped |
| verification/h7_6_r6 | 106 passed, 2 skipped |
| verification/h7_6_r7 | 82 passed, 1 skipped |
| verification/h7_6_r8 | 39 passed |
| **ИТОГО 22 набора** | **3745 passed + 36 skipped + 0 failed** |
| candidate/tests (документированный НЕ-зелёный набор, прецедент F0/C01) | 549 passed, 35 skipped, **9 failed** — РОВНО те же 9 (tests/test_screener.py ×6, tests/test_strategy.py ADX ×3; заглушка pandas_ta_classic, окружение legacy-пакета); ноль изменений от Correction 02 |

Сверка с поставками: F0 = 3612 passed + 36 skipped; F1 = 3699 (+87);
C01 = 3708 (+9); C02 = 3745 (+37 = 31 parity + 6 decision A).
Все существующие тесты без изменений по результатам (0 регрессий).

## 5. Команды тестирования

```bash
# Полный per-package прогон (H2/H3 раздельно из-за коллизии basename
# test-модулей — прецедент F0 §4.6; скрипт поставки):
scripts/f1_c01_regression.sh   # тот же протокол; лог Correction 02:
                               # HE_P16_STAGE_F1_CORRECTION_02_REGRESSION_LOG.txt

# Новые наборы Correction 02 (из historical_engine/tests):
python3 -m pytest test_stage_f1_correction02_payload_parity.py -q -p no:cacheprovider   # 31 passed
python3 -m pytest test_stage_f1_correction02_decision_a.py    -q -p no:cacheprovider   # 6 passed

# Полный пакет HE:
cd <repo> && python3 -m pytest historical_engine/tests -q -p no:cacheprovider           # 686 passed

# candidate (документированный обход; пре-существующие 9 failed):
cd candidate && python3 -m pytest tests -q -p no:cacheprovider
```

## 6. Проверки, выполненные ТОЛЬКО статически (не тестами)

1. Трассировка пути события через защищённые файлы (§2 parity-аудита,
   таблица с файлами/строками): `event_driver.py` (план/передача/запись),
   `event_loop.py`, `dispatcher.py`, `instance.py` (коммит, trace-запись,
   last_bar), `events.py:351` (deep_freeze на сборке). Поведение на
   живых прогонах косвенно покрыто end-to-end/parity/DA тестами, но
   построчные ссылки на защищённый код — статический аудит.
2. Контракт trace-записи H.3 (payload в журнал не входит;
   instance.py:520-530) — статический (косвенно: сертификационные
   тесты полного набора полей).
3. Отсутствие мутирования события/payload в protected-слоях —
   статический поиск присваиваний + runtime-доказательство frozen
   (`test_c02_parity_payload_deep_frozen_runtime_backed`) покрывает
   свойства объекта, но не каждый защищённый call-site.
4. Отсутствие альтернативных путей создания сертификатов — AST-тест
   (`test_stage_f1_import_boundaries.py`, 16 тестов, ПРОГОН) +
   статический скан поставки.
5. SHA-256 защищённых файлов до/после — утилитой sha256sum (скрипт
   `scripts/f1_protected_audit.sh`): 26 PASS / 0 FAIL / 0 SKIP и до,
   и после изменений; ключевые файлы байт-идентичны
   (`HE_P16_STAGE_F1_CORRECTION_02_SHA256_MANIFEST.txt`).
6. Текстовый аудит формулировок об атомарности/parity в отчётах
   Correction 01 (какие заявления устарели) — статический.
