# HE-P16 R1.1 — CORRECTION REPORT (закрытие пяти замечаний независимого аудита R1)

**Пакет:** HE_P16_R1_1 — Targeted Correction Package. База: `654796daab5bdfe850568863944b06957d75f703` (= поставка R1; локальный HEAD `644e58c9…` — см. `HE_P16_R1_1_BASELINE_AUDIT.md` §1).
**Дата:** 2026-12-15. Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY — соблюдён; git-операций записи нет.
**Scope:** только `scripts/run_regression.py`, `scripts/tests/test_run_regression.py`, новые тесты Runner, новые документы R1.1. Production-код, H.3, VPM, F1 carrier integration, PositionContext production logic, conftest.py, `__stage__`, стратегическая семантика — не изменены (доказательство: `HE_P16_R1_1_SHA256_MANIFEST.txt` §2, 28/28).

---

## 1. Сводная таблица: замечание → исправление → доказательство

| # | Замечание аудита R1 | Исправление (R1.1) | Документ | Тестовое доказательство |
|---|---|---|---|---|
| 1 | Discovery только `test_*.py`; каталог только с `example_test.py` мог остаться незамеченным | `TEST_FILE_PATTERNS = ("test_*.py", "*_test.py")` + `is_test_filename()` (fnmatch-семантики python_files pytest); проект не переопределяет python_files (исследование §1 отчёта) | `HE_P16_R1_1_REGISTRY_DISCOVERY_REPORT.md` | 10 тестов C1, включая обязательные 8 сценариев + интеграцию с реальным pytest 9.0.2 + CLI fail-closed на suffix-only новом корне |
| 2 | `_posix_kill_tree()`: `proc.wait()` после сигнала — завершение родителя не доказывает завершение потомков; гонка getpgid на мёртвом родителе | Завершение = ВСЕЙ process group: TERM → ограниченное ожидание исчезновения ВСЕЙ группы (killpg(pgid,0)-опрос со сбором родителя) → KILL → ограниченное ожидание → диагностический dict; защита «не сигналить свою группу»; idempotent no-op. Windows: Job Object через ctypes (kernel-гарантия TerminateJobObject) как первичный механизм, taskkill /F /T — fallback; НЕ перенос POSIX | `HE_P16_R1_1_PROCESS_TREE_REPORT.md` | 7 обязательных сценариев на РЕАЛЬНЫХ subprocess (родитель+внук, SIG_IGN, сирота-родитель, эскалация, отсутствующая группа, повторный вызов, /proc-обход сирот) + 3 Windows-only теста владельца |
| 3 | Drift-only ветка: ошибка записи JSON только печаталась; exit 3 маскировал REPORT ERROR | Единая модель: `_write_drift_only_report` возвращает ошибку; `main()` → EXIT_REPORT_ERROR (4) при неудаче записи; drift-факты в консоли + fallback-evidence JSON в system temp | `HE_P16_R1_1_REPORT_ERROR_REPORT.md` | 6 обязательных сценариев + fail-closed штатной ветки; все на настоящем `rr.main()` |
| 4 | `ceil(0.75 × baseline)` без обоснования; допускал незаметную потерю до 25% тестов набора | Политика pass floors R1.1: классы STABLE (floor = точное accepted passed; 22 набора, сумма 3825), PLATFORM_VARIABLE (scripts_selftest, floor = минимум по платформам = 114), LEGACY (floor=1); floor_class в JSON; процедура перекалибровки документирована | `HE_P16_R1_1_PASS_FLOOR_POLICY.md` | 8 обязательных тестов C4 + воспроизводимый тест соответствия REGISTRY политике |
| 5 | Прозрачность protected baseline: 26/26 vs 28/28, `work/protected_baseline.json` вне GitHub | Полная сверка по 4 независимым контрольным точкам: 26/26 + 28/28 + R1-манифест 28/28 + дерево 654796da 28/28; происхождение 2 F1-owned файлов задокументировано; единственное недостающее звено (in-repo закрепление `carrier_integration.py` между F1-C02 и R1) честно вынесено владельцу как REQUIRES OWNER DECISION | `HE_P16_R1_1_PROTECTED_SHA_RECONCILIATION.md` | Обязательная таблица 28 файлов (все статусы VERIFIED UNCHANGED / NEWLY PROTECTED с provenance; 0 HASH MISMATCH, 0 BASELINE MISSING) |

## 2. Изменённые файлы (только разрешённый scope)

| Файл | Было (654796da) | Стало | Изменения |
|---|---|---|---|
| `scripts/run_regression.py` | 1658 строк (SHA `8f8d14f6…`) | 2128 строк (SHA — см. манифест §1) | SCHEMA_VERSION 3; оба шаблона discovery; _posix_kill_tree/_posix_resolve_pgid/_posix_group_alive; Job Object (3 функции); _kill_process_tree(job_handle); default_exec_fn интеграция; _write_drift_fallback_evidence + rewrite _write_drift_only_report; main() drift-ветка; REGISTRY floors+floor_class; floor_class в плане JSON; --list с классом |
| `scripts/tests/test_run_regression.py` | 1403 строки, 82 теста (SHA `926c2a2a…`) | 2206 строк, 119 тестов | +34 новых теста (C1: 10, C2: 10, C3: 8, C4: 9, включая 3 Windows-only); обновлены 3 теста под schema v3/политику floors; константа SELFTEST_ACCEPTED_PASSED_LINUX |

Новых каталогов-обёрток нет; все новые документы — в корне репозитория; удалений нет.

## 3. Полная тестовая матрица R1.1 (119 тестов)

Запуск: `python3 -m pytest scripts/tests/test_run_regression.py -q -p no:cacheprovider` (из корня).
Результат (Linux, песочница): **114 passed, 5 skipped (все Windows-only, выполняются владельцем), 0 failed** — два независимых прогона подряд дали идентичный результат; в официальном regression-прогоне — тот же счётчик.

Распределение: R1-наследие 80 passed + 4 Windows-skip; новые R1.1: C1 = 10 (unit discovery 7, drift 3, CLI 1, real-pytest 1 — в сумме с unit-матрицей), C2 = 10 (7 POSIX-обязательных + Windows-only 3), C3 = 8, C4 = 9, policy/schema-обновления 3. Полный перечень по Corrections — в соответствующих отчётах §3 (каждого).

## 4. Общая регрессия (задание §8)

| Пункт | Результат |
|---|---|
| 1. Self-tests Runner | 114 passed + 5 skipped (дважды, идентично) |
| 2. `--list` | 24 набора в реестре, 23 выбрано, 1 SKIP (candidate_legacy); floors с классами; exit 0 |
| 3. `--dry-run` | Точные команды без запуска; exit 0 |
| 4. Registry drift | `drift=False` на фактическом дереве (24 корня, 0 uncovered, excluded=[candidate]) |
| 5. Все зарегистрированные suite | 23/23 PASS (официальный прогон №1); подтверждённый прогон №3 — 23/23 PASS |
| 6. Полный JSON | `work/r1_1_official.json` (+ confirmation JSON) — вне репозитория, дефолтная политика Runner |
| 7. Полный текстовый лог | `HE_P16_R1_1_REGRESSION_LOG.txt` (в корне репозитория) |
| 8. Итоговые счётчики | selected=23, PASS=23, FAIL=0, TIMEOUT=0, NOT RUN=0, SKIP=1 (legacy), COLL.ERR=0, INFRA=0, INTERRUPTED=0, min_pass_violations=0; всего 3939 passed + 41 skipped |
| 9. Exit code | 0 (официальный прогон) |
| 10. Повторный SHA audit | 28/28 VERIFIED UNCHANGED после всех изменений (манифест §2) |

Прогон №2 (подтверждение): 22/23 — transient FAIL `decision_engine` (пре-существующая нестабильность вложенного эталонного теста L-06 стадии H.6; Runner корректно классифицировал FAIL, exit 1 — fail-closed доказан на реальном случае). Подробно: `HE_P16_R1_1_PASS_FLOOR_POLICY.md` §8. Прогон №3: 23/23 PASS. Прогон №2 НЕ скрывается: это честное доказательство и работы fail-closed, и наличия пре-существующей нестабильности production-эталона, не связанной с R1.1 (изменения Runner ограничены `scripts/`; decision_engine/tests не изменялись).

## 5. Среда

| Параметр | Значение |
|---|---|
| ОС прогона | Linux (песочница поставки) — **НЕ Windows** |
| Python | 3.12.16 (базовая версия задания 3.11; прецедент принятых прогонов, факт фиксируется Runner'ом в отчёте) |
| pytest | 9.0.2; только stdlib в runner |
| Целевая среда владельца | Windows + Python 3.11 (`py -3.11`) + PowerShell — **acceptance за владельцем** (чек-лист — `HE_P16_R1_1_FINAL_DELIVERY_REPORT.md` §«Windows») |

## 6. Границы R1.1 (§9 задания — соблюдены)

F2/F3 не перепроектировались; их документы не изменялись; PositionContext и parity harness не реализовывались; Historical Engine не менялся; новых архитектурных слоёв нет; шестое/седьмое направления не добавлялись. Единственное новое направление — находка L-06 (пре-существующая нестабильность) — НЕ расширение scope, а честная фиксация факта прогона с передачей решения владельцу (§8 политики floors).
