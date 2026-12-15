# HE-P16 R1.1 — MINIMUM PASS FLOOR POLICY (Correction 4)

**Замечание аудита R1 №4:** политика `ceil(0.75 × baseline)` позволяет потерять до 25% исторического количества тестов и всё ещё получить PASS; вычисление корректно, но выбор 75% не имеет достаточного обоснования.

**Дата:** 2026-12-15. Режим: анализ фактических данных всех принятых прогонов + правки разрешённого scope (REGISTRY в runner + self-тесты). Production-тесты не изменялись.

---

## 1. Данные: фактические baseline'ы suite

Источники (все прогоны воспроизводимы, JSON сохранён в песочнице поставки):

| Прогон | Состав | Свидетельство |
|---|---|---|
| T-0 поставки 9e326b4 (schema v1) | 22 production набора, 3825 passed | `HE_P16_T0_REGRESSION_RUNNER_REPORT.md` §4.2; `work/regression_official.json` |
| R1 pre-hardening (schema v2) | те же 22 | `work/r1_prehardening_regression.json` |
| R1 post-hardening (schema v2) | 22 + scripts_selftest | `work/r1_posthardening_regression.json` |
| R1 official (schema v2) | 23 + SKIP candidate | `work/r1_official.json` |
| **R1.1 official (schema v3)** | **23, 3939 passed + 41 skipped** | `work/r1_1_official.json`; `HE_P16_R1_1_REGRESSION_LOG.txt` |
| R1.1 confirmation ×2 | 23 (1 transient FAIL — см. §8) | `work/r1_1_confirmation*.json` |

**Ключевые факты:**
1. Во ВСЕХ принятых прогонах число passed каждого из 22 production-наборов **бит-в-бит идентично** (150/159/445/85/85/312/207/180/62/53/93/145/54/766/89/108/259/218/128/106/82/39; сумма ровно 3825 — подтверждено арифметикой).
2. Профиль skipped стабилен и принадлежит принятому baseline: h2=1, h7_6_r2=9, r3=11, r4=5, r5=7, r6=2, r7=1; прочие 0.
3. Единственный набор, у которого число passed закономерно различается по платформам — `scripts_selftest`: 2 Windows-only теста на Linux skipped (accepted: 80 passed Linux в R1). В R1.1 состав самотестов расширен: **114 passed + 5 skipped на Linux (все 5 — Windows-only)**; на Windows ожидается 119 passed. Платформенная дельта: +5.
4. `candidate_legacy` (LEGACY, вне дефолтного regression): состав нестабилен по своей природе — 549 passed + 35 skipped + 9 environmental failed на всех прогонах.

## 2. Анализ риска модели 75%

* Допуск 25% означал: historical_engine мог незаметно потерять до 191 passed, exit_contracts — до 111, virtual_execution — до 78, и всё равно PASS. Это прямо противоречит критерию «ни один suite не должен получить PASS при существенном незаметном выпадении тестов».
* Число 75% не выведено из свойств наборов: у всех production-наборов passed детерминирован (факт 1), платформенно-зависимых тестов нет (факты 2-3), т.е. буфер защищал от несуществующей нестабильности и одновременно скрывал реальную крупную потерю.
* Допустимость изменения числа тестов: floor — **нижняя граница passed**, не требование точного общего количества: рост suite (контролируемое добавление тестов владельцем) не ограничен; падение passed ловится. Общего количества collected-тестов floor не требует.

## 3. Предложенная устойчивая модель

Классификация suite (поле `floor_class` в `Suite`, попадает в план JSON аддитивно):

| Класс | Правило floor | Обоснование |
|---|---|---|
| **STABLE** (22 production-набора) | `floor = точное число passed принятого прогона` | Состав набора полностью контролируется репозиторием; passed детерминирован во всех принятых прогонах; skips фиксированы и являются частью accepted baseline. Любая потеря теста обнаруживается (гарантия максимальная из достижимых без требования равенства общего числа); добавление тестов свободно; контролируемое удаление тестов владельцем требует явной перекалибровки (§7) — тихо потерять тесты невозможно |
| **PLATFORM_VARIABLE** (`scripts_selftest`) | `floor = минимум passed по платформам` = 114 (Linux) | Число passed закономерно меняется от платформы (5 Windows-only тестов): Linux 114, Windows 119; floor=114 корректен на обеих платформах; дельта задокументирована и фиксирована тестом |
| **LEGACY** (`candidate_legacy`) | `floor = 1` | Состав легаси нестабилен по своей природе; сохраняется единственный инвариант «полный skip/пустой набор — не PASS»; набор вне дефолтного regression |

Дополнительные fail-closed инварианты сохранены из R1 (не изменялись): exit 0 при passed=0 — ВСЕГДА FAIL; exit 0 без распознаваемой summary — FAIL; exit 5 — COLLECTION ERROR.

## 4. Обязательные тесты (задание §6) → реализация

| № | Сценарий | Тест | Результат |
|---|---|---|---|
| 1 | Нормальное прохождение (граница passed == floor) | `test_c4_exact_floor_boundary_passes` | PASS (граница включена: floor — нижняя граница) |
| 2 | Прохождение ниже минимального порога | `test_c4_below_floor_fails_with_violation` | FAIL + min_pass_violation |
| 3 | Полностью skipped suite | `test_c4_fully_skipped_suite_fails_with_exact_floor` (+ сохранённый `test_fully_skipped_suite_cannot_pass`) | FAIL |
| 4 | Ноль собранных тестов | `test_c4_zero_collected_is_collection_error` (+ сохранённый `test_empty_suite_cannot_pass`) | COLLECTION ERROR |
| 5 | Один failure | `test_c4_single_failure_fails_whole_suite` | FAIL (exit 1, floor-гейт не участвует) |
| 6 | Увеличение числа тестов | `test_c4_increase_of_tests_passes` | PASS (floor не ограничивает рост) |
| 7 | Уменьшение числа тестов в допустимых пределах | `test_c4_decrease_within_documented_tolerance_passes` (PLATFORM_VARIABLE: passed == floor при дельте −2 от платформенного максимума → PASS; STABLE: потеря даже 1 теста → FAIL) | PASS / FAIL — по классу |
| 8 | Отсутствие или повреждение pytest summary | `test_c4_missing_or_damaged_summary_fails_closed` (5 вариантов повреждённых summary при exit 0) | FAIL fail-closed |

Политика закреплена воспроизводимым тестом `test_registry_floors_match_r1_1_pass_floor_policy`: каждый floor REGISTRY == точное accepted passed, классификация полная, сумма STABLE floors == 3825, scripts_selftest == SELFTEST_ACCEPTED_PASSED_LINUX (константа в тестах), legacy == 1.

## 5. Значения floors R1.1 (REGISTRY)

| Suite | floor | класс | skips baseline |
|---|---|---|---|
| h3_strategy_runtime | 150 | STABLE | — |
| h2_integrated_verified | 159 | STABLE | 1 |
| exit_contracts | 445 | STABLE | — |
| exit_glue | 85 | STABLE | — |
| runtime_orchestration | 85 | STABLE | — |
| virtual_execution | 312 | STABLE | — |
| virtual_position | 207 | STABLE | — |
| decision_engine | 180 | STABLE | — |
| decision_stream | 62 | STABLE | — |
| signal_interpretation | 53 | STABLE | — |
| risk_gate | 93 | STABLE | — |
| audit_ledger | 145 | STABLE | — |
| execution_audit_glue | 54 | STABLE | — |
| historical_engine | 766 | STABLE | — |
| h7_5_gate2_pre | 89 | STABLE | — |
| h7_6_r2 | 108 | STABLE | 9 |
| h7_6_r3 | 259 | STABLE | 11 |
| h7_6_r4 | 218 | STABLE | 5 |
| h7_6_r5 | 128 | STABLE | 7 |
| h7_6_r6 | 106 | STABLE | 2 |
| h7_6_r7 | 82 | STABLE | 1 |
| h7_6_r8 | 39 | STABLE | — |
| scripts_selftest | 114 | PLATFORM_VARIABLE | 5 (Windows-only) |
| candidate_legacy | 1 | LEGACY | 35 |

## 6. Калибровка scripts_selftest в R1.1 (протокол)

Состав самотестов изменён в R1.1 (новые тесты Corrections 1-3) ⇒ прежний floor 60 не соответствовал новой композиции. Протокол: (1) реализация исправлений; (2) калибровочный прогон self-тестов → 114 passed + 5 skipped (Linux); (3) фиксация floor=114 в REGISTRY и константы `SELFTEST_ACCEPTED_PASSED_LINUX=114` в тестах; (4) официальный regression-прогон подтвердил 114 passed (два независимых прогона дали идентичный счётчик).

## 7. Процедура перекалибровки (для владельца, документированная)

Перекалибровка floor — ТОЛЬКО явное контролируемое действие: (1) изменить `min_expected_passed` в `REGISTRY` (и при необходимости класс/константу в self-тесте); (2) указать причину и источник нового значения в этом документе (новая строка таблицы §5 или примечание); (3) прогон self-тестов + regression для подтверждения. Тихих автокоррекций floor не существует.

## 8. Честное ограничение и находка полных прогонов R1.1

* Флооры откалиброваны по Linux-доказательствам (песочница). **Windows-приёмка за владельцем**: при первом прогоне на Windows сравнить per-suite passed с §5; если какой-либо STABLE-набор покажет иную платформенную дельту (аналог Windows-only тестов) — классифицировать и перекалибровать по §7. В кодовой базе единственная известная платформенная зависимость — Windows-only тесты самотестов.
* **Находка подтверждённых прогонов:** в подтверждённом прогоне №2 из трёх полных прогонов R1.1 production-набор `decision_engine` получил 1 failed в `test_L06_regression_reference_counts` — вложенный эталонный перезапуск H.5 внутри этого теста единожды показал `1 failed, 84 passed` вместо `85 passed`. В прогонах №1 и №3 и в 3 standalone-прогонах decision_engine / 5 прогонах runtime_orchestration — PASS (180/85). Это **пре-существующая нестабильность production-эталонного теста стадии H.6** (не связана с изменениями runner'а — они ограничены `scripts/`); Runner корректно классифицировал FAIL (exit 1, fail-closed). Владельцу рекомендуется владельческая проверка стабильности L-06 (файл production-тестов защищён и не изменялся).

## 9. Критерий

**Выполнен:** ни один suite не может получить PASS при существенном незаметном выпадении тестов (для STABLE — при ЛЮБОЙ потере passed-теста); порог объясним (§3), воспроизводим (тест §4 + данные §1) и документирован (§5-§7).

## 10. WRC-R1: перекалибровка h7_6_r3 — платформенная карта floors (§7-процедура)

**Дата:** 2026-12-15. Поставка: Windows Regression Correction Package R1 (WS-A). Триггер — пункт §8 «Windows-приёмка за владельцем»: первый реальный Windows-прогон показал платформенную дельту STABLE-набора.

### 10.1 Факты (источники значений)

| Прогон | Платформа | Результат | Свидетельство |
|---|---|---|---|
| Regression runner, полный набор | Windows, Python 3.11 | h7_6_r3: 257 passed, 13 skipped, 0 failed → Runner объявил FAIL из-за floor=259 | `C:\Temp\samsung_v4_regression_reports\regression_report_20261215T191638Z_pid11284.json` |
| Целевой прогон владельца | Windows, Python 3.11 | `py -3.11 -m pytest -q -rs verification/h7_6_r3` → 257 passed, 13 skipped in 2.62s; pytest не нашёл ни одного провалившегося теста | вывод -rs (причины skip'ов) |
| Воспроизведение исполнителя | POSIX (Linux), Python 3.12 | `python -m pytest -q -rs verification/h7_6_r3` → 259 passed, 11 skipped | воспроизводим |

Матрица skip-маркеров (сумма собранных тестов — 270 на ОБЕИХ платформах):

| Маркер | Файл/класс | POSIX | Windows |
|---|---|---|---|
| WINDOWS_ONLY | test_harness_isolation.py (2 теста) | skip | run |
| REAL_WINDOWS_ONLY | test_initialization.py (1) + TestRealWindowsReparseBoundary (8) | skip | run |
| POSIX_ONLY | test_harness_isolation.py (2 теста) | run | skip |
| POSIX_REAL_SYMLINK_ONLY | @_POSIX_GATE: TestRealSymlinkRejectionPosix (9) + TestRaceSubstitutionDeterministic (2) | run | skip |

Итого skipped: POSIX 11 (2+9), Windows 13 (2+11); passed: POSIX 259, Windows 257.

### 10.2 Решение

`h7_6_r3` переклассифицирован STABLE → PLATFORM_VARIABLE с ЯВНОЙ картой платформенных floors: **nt: 257, posix: 259**; `min_expected_passed` = 257 (минимум карты). На каждой платформе floor остаётся ТОЧНЫМ числом passed принятого прогона этой платформы — чувствительность к потере тестов максимальна на каждой платформе; общего ослабления нет (прошлый единый floor 259 на Windows был ложным отказом без единого провалившегося теста; снижение 259→257 для POSIX НЕ производилось — POSIX floor остался 259). Неизвестная платформа получает строгий (максимальный) floor карты 259 — fail-closed.

Реализация: поле `Suite.platform_min_expected_passed` ({os.name → floor}) + `resolve_suite_floor()` (scripts/run_regression.py, schema v4, аддитивно); тесты классификатора — блок WRC-R1 WS-A в scripts/tests/test_run_regression.py (`test_wsa_*`, 13 тестов, включая тесты Windows floor, POSIX floor, неизвестной платформы, неожиданного числа skip'ов, потери тестов и неизменности STABLE floors).

Сумма STABLE floors после вывода r3 из STABLE: 3825 − 259 = 3566 (21 набор). Остальные floors НЕ изменены (закреплено тестом `test_registry_floors_match_r1_2_pass_floor_policy` + `test_wsa_stable_suites_floor_independent_of_platform`).
