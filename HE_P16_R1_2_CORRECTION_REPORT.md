# HE-P16 R1.2 — CORRECTION REPORT (фактическая реализация пяти исправлений)

**Пакет:** HE_P16_R1_2 — ACTUAL SOURCE CORRECTION. База: текущий HEAD `3c0f3fd6fc16790e628e8e5ee175f10bfe66bc76` (фактические исходники = поставка R1, SHA `8f8d14f6…` / `926c2a2a…`; заявленные в R1.1 SHA никогда не загружались — см. `HE_P16_R1_2_BASELINE_AUDIT.md` §2).
**Дата:** 2026-12-15. Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY — соблюдён; git-операций записи нет.
**Scope:** только `scripts/run_regression.py`, `scripts/tests/test_run_regression.py`, новые документы R1.2 в корне. Production-код, защищённые файлы (28), стратегическая семантика — не изменены (доказательство: `HE_P16_R1_2_SHA256_MANIFEST.txt` §2, `HE_P16_R1_2_PROTECTED_SHA_RECONCILIATION.md`).

---

## 1. Сводная таблица: дефект → фактическое исправление → доказательство

| # | Дефект | Фактическое исправление в исходнике (R1.2) | Тестовое доказательство |
|---|---|---|---|
| FIX-01 | discovery только `test_*.py` (строка 1385 старого кода) | Константа `TEST_FILE_PATTERNS = ("test_*.py", "*_test.py")` + функция `is_test_filename()` (fnmatch, семантика python_files pytest); `discover_test_roots()` использует `any(is_test_filename(f) ...)`; неиспользуемый `TEST_FILE_GLOB` заменён; докстринги (модуль §Registry drift, функции) обновлены | 11 тестов C1 (unit-матрица, оба шаблона, без дублей, негативные, legacy-исключение, drift/CLI fail-closed на suffix-only корне, интеграция с реальным pytest 9.0.2) |
| FIX-02 | `_posix_kill_tree()` ждал ТОЛЬКО родителя; гонка getpgid; Windows только taskkill | Полностью новый `_posix_kill_tree(proc, grace_sec, final_sec) -> dict` с `_posix_resolve_pgid()` (getpgid → проба killpg(pid,0) для мёртвого лидера) и `_posix_group_alive()` (консервативная трактовка PermissionError); TERM всей группе → ограниченное ожидание исчезновения ВСЕЙ группы → SIGKILL → ограниченное ожидание → диагностика {pgid, sigterm_group, sigkill_group, group_terminated, parent_reaped}; защита `os.getpgrp()`; idempotent no-op при отсутствии группы; Windows: `_windows_setup_job_object` / `_windows_terminate_job` / `_windows_close_job` (Job Object, KILL_ON_JOB_CLOSE, ctypes) как первичный механизм, taskkill /F /T — fallback; `default_exec_fn` назначает Job сразу после Popen, при timeout/прерывании завершает дерево и при неподтверждённой очистке пишет явное предупреждение в stderr-хвост | 11 тестов C2 на РЕАЛЬНЫХ subprocess-деревьях (7 POSIX: TERM-пара, SIG_IGN-эскалация, сирота-родитель — регрессия дефекта v2, group-kill через default_exec timeout, отсутствие группы, повторный вызов, /proc-обход сирот + консервативный probe; 3 Windows-only владельцу + честные skip на Linux) |
| FIX-03 | ошибка записи drift-отчёта маскировалась (`return EXIT_REGISTRY_DRIFT` всегда) | `_write_drift_only_report(...)` возвращает `None` при успехе или точное сообщение об ошибке; новая `_write_drift_fallback_evidence()` — тот же состав фактов + `report_error/report_error_message/requested_path` в system temp; `main()`: при ошибке записи — `EXIT_REPORT_ERROR` (4) с явным сообщением «REGISTRY DRIFT + ОШИБКА СОХРАНЕНИЯ ОТЧЁТА -> итоговый статус REPORT ERROR»; сообщение об успехе печатается только после `os.replace`; приоритет 130 > 4 > 3 сохранён; защита перезаписи пользовательских отчётов (EXIT_USAGE) сохранена | 8 тестов C3 через настоящий `rr.main()` (drift+успех exit 3; parent-файл exit 4; ошибка os.replace на существующем пути exit 4; read-only каталог exit 4; код возврата однозначен; drift-факты в консоли и fallback; запуск не начинается; нет ложного «успешно сохранено») |
| FIX-04 | floor = ceil(0.75×baseline) допускал незаметную потерю до 25% passed | Модель классов: `FLOOR_CLASS_STABLE`/`FLOOR_CLASS_PLATFORM_VARIABLE`/`FLOOR_CLASS_LEGACY`; поле `floor_class` в `Suite`; floors REGISTRY = точные accepted passed (22 STABLE, сумма ровно 3825 — подтверждено независимым pre-hardening прогоном R1.2 бит-в-бит); scripts_selftest = 119 (PLATFORM_VARIABLE, калибровочный прогон R1.2 Linux); candidate_legacy = 1; SCHEMA_VERSION 3 (аддитивно: floor_class в план JSON, `--list`); fail-closed инварианты R1 (exit 0 при passed=0, непарсируемая summary, exit 5) сохранены без изменений | 9 тестов C4 (граница floor включена; ниже floor — violation; полный skip; ноль собранных; одиночный failed; рост не ограничен; PLATFORM_VARIABLE vs STABLE дельта; 5 вариантов повреждённой summary) + воспроизводимый policy-тест `test_registry_floors_match_r1_2_pass_floor_policy` |
| FIX-05 | 26 vs 28; происхождение эталонов | Независимая сверка 28 защищённых файлов по 4 контрольным точкам (26-эталон F1 / R1-манифест §2 / дерево 654796da / текущее дерево) ДО и ПОСЛЕ изменений: 28/28 hash-совпадение; 26 файлов подтверждены по всем точкам, 2 F1-owned (carrier_integration.py, event_certification.py) — по C/D/worktree; **custody gap** происхождения `carrier_integration.py = bd1527c9…` между F1-C02 и R1 сохранён честно (не закрывался подменой) | `HE_P16_R1_2_PROTECTED_SHA_RECONCILIATION.md` + воспроизводимый read-only скрипт сверки (вне репозитория); прогон до/после |

## 2. Изменённые файлы (точная статистика)

| Файл | Было (HEAD 3c0f3fd = 654796da) | Стало | Git diff |
|---|---|---|---|
| `scripts/run_regression.py` | 1658 строк, SHA `8f8d14f6f2aa63ed5048b564b73a598f93069022e576bb168a6ae1fbcece5a72` | 2058 строк, SHA `63975a10c03d7e456dd3994f2f14ef3708019e144ffe4dfbb29bd39f5c031143` | +489 / −89 |
| `scripts/tests/test_run_regression.py` | 1403 строки, 82 теста, SHA `926c2a2a28bee17573a3dfc0100f37053fbc4313ab3b387a6d8901c4a9edcd9b` | 2141 строки, 124 теста, SHA `afd17aee199dbcb87a7cdd36a313f7d09081033bbe1a2139084d4daae6a5dac1` | +753 / −15 |

Новых каталогов-обёрток нет; документы — в корне; удалений файлов нет. Полный diff: evidence-файл `r1_2_git_diff.patch` (1801 строка, прилагается к поставке).

### 2.1. Затронутые участки `scripts/run_regression.py` (по функциям/объектам)

| FIX | Изменено |
|---|---|
| докстринг модуля | история схемы: добавлен schema_version=3; разделы «Минимальный проход», «Registry drift», «Таймаут» обновлены |
| FIX-01 | `TEST_FILE_GLOB` → `TEST_FILE_PATTERNS` + `is_test_filename()` (новая); `discover_test_roots()` (докстринг + критерий has_tests); комментарий корневых файлов |
| FIX-02 | константы `TREE_KILL_FINAL_SEC`, `TREE_KILL_POLL_SEC` (новые); `_posix_resolve_pgid()`, `_posix_group_alive()`, `_posix_kill_tree()` (новые/переписаны); `_windows_setup_job_object()`, `_windows_terminate_job()`, `_windows_close_job()` (новые); `_windows_kill_tree()` (переписана: Job Object + fallback + диагностика); `_kill_process_tree()` (диспетчеризация + возврат dict); `default_exec_fn()` (Job-назначение, диагностика, предупреждение) |
| FIX-03 | `_write_drift_fallback_evidence()` (новая); `_write_drift_only_report()` (переписана: возврат ошибки, fallback, чистое сообщение успеха); `main()` drift-ветка (приоритет REPORT ERROR) |
| FIX-04 | константы `FLOOR_CLASS_*` (новые); `Suite` (поле `floor_class`, докстринг); все записи `REGISTRY` (floors, классы, комментарий калибровки scripts_selftest); `execute_plan()` (floor_class в план); `_print_plan()` (floor=…[CLASS]); `SCHEMA_VERSION = 3` |
| FIX-04 (диагностика) | `classify_suite_exit()` — логика НЕ изменена (gate R1 B3 сохранён), ссылка на политику в докстрингах |

### 2.2. Затронутые участки `scripts/tests/test_run_regression.py`

| Тип | Состав |
|---|---|
| Обновлены (3) | `test_registry_floors_match_documented_baseline` → заменён на `test_registry_floors_match_r1_2_pass_floor_policy` (точные floors, классы, калибровка); `test_json_report_written_and_valid` (schema 3 + floor_class в плане); `test_suite_timeout_default_is_documented` (schema 3); `test_json_schema_v2_additive_vs_v1` — расширен проверкой floor_class в плане (проверки v1/v2 сохранены) |
| Новые C1 (11) | discovery: unit-матрица `is_test_filename`; `test_*`-каталог; suffix-каталог (дефект); оба шаблона = один корень; нерелевантный python; legacy-исключение; drift suffix-only; CLI fail-closed; согласованное состояние; переименование/удаление; реальный pytest 9.0.2 |
| Новые C2 (11) | реальные деревья процессов: 7 POSIX-сценариев + консервативный probe + 3 Windows-only (skip на Linux) |
| Новые C3 (8) | drift-запись: успех/ошибка/существующий путь/read-only/код возврата/сохранение фактов/fail-closed/без ложного успеха |
| Новые C4 (9) | политика floors: граница, ниже floor, полный skip, exit 5, одиночный failed, рост, PLATFORM_VARIABLE/STABLE, 5 повреждённых summary; policy-тест REGISTRY |
| Хелперы (9) | `_spawn_tree`, `_kill_leftovers`, `_alive_pids`, `_assert_no_stray_processes`, `_mkroot_with_pkg`, `_setup_drift_cli`, `_read_console`, `_windows_pid_alive`, константа `SELFTEST_ACCEPTED_PASSED_LINUX = 119`, тела subprocess-сценариев |

## 3. Обязательное доказательство новизны исходников (задание §7)

| Требование | run_regression.py | test_run_regression.py |
|---|---|---|
| SHA-256 до изменения (HEAD 3c0f3fd) | `8f8d14f6f2aa63ed5048b564b73a598f93069022e576bb168a6ae1fbcece5a72` | `926c2a2a28bee17573a3dfc0100f37053fbc4313ab3b387a6d8901c4a9edcd9b` |
| SHA-256 после изменения | `63975a10c03d7e456dd3994f2f14ef3708019e144ffe4dfbb29bd39f5c031143` | `afd17aee199dbcb87a7cdd36a313f7d09081033bbe1a2139084d4daae6a5dac1` |
| Git diff | `git diff HEAD -- scripts/run_regression.py` (+489/−89) | `git diff HEAD -- scripts/tests/test_run_regression.py` (+753/−15) |
| Кол-во изменённых строк | 578 | 768 |
| Изменённые функции | см. §2.1 | см. §2.2 |
| Привязка к FIX | FIX-01..04 (+ FIX-04 schema) | FIX-01..04 (тесты C1-C4) |
| Тесты изменений | 39 новых тестов (C1: 11, C2: 11, C3: 8, C4: 9), 3 обновлённых | — |

Совпадение нового SHA со старым: **исключено** (хеши различаются; файлы физически содержат исправления — каждый FIX привязан к конкретным функциям §2.1/§2.2). Подгонка под заранее объявленный SHA не производилась: SHA вычислен ПОСЛЕ финального формирования файлов и независимо перепроверен (см. `HE_P16_R1_2_SHA256_MANIFEST.txt` и SELF_AUDIT §5).

## 4. FIX-04: анализ политики pass floor (доказательство → варианты → риски → решение)

**Доказательство проблемы (факт):** floor `ceil(0.75×baseline)` допускал потерю до 25% passed-тестов набора без нарушения PASS: historical_engine до 191, exit_contracts до 111, virtual_execution до 78, decision_engine до 45. Фактические данные всех принятых прогонов (T-0, R1 pre/post-hardening, R1 official, R1.1 official, pre-hardening R1.2) показывают: passed всех 22 production-наборов **бит-в-бит детерминирован** (сумма ровно 3825), skipped-профиль стабилен (h2=1, r2=9, r3=11, r4=5, r5=7, r6=2, r7=1) — буфер 25% защищал от несуществующей нестабильности и одновременно скрывал реальную крупную потерю.

**Варианты решения и риски:**

| Вариант | Суть | Риск |
|---|---|---|
| A. Оставить ceil(0.75×baseline) | без изменений | не удовлетворяет заданию («исключить маскирование значительного падения») — отклонён |
| B. Точный floor для всех наборов без классов | floor = accepted для всех, включая selftest | ломается на закономерной платформенной дельте (Windows-only тесты самотестов: Linux 119 vs Windows 124) — ложный FAIL на целевой среде — отклонён |
| C. Модель классов STABLE/PLATFORM_VARIABLE/LEGACY с точными floors (политика `HE_P16_R1_1_PASS_FLOOR_POLICY.md` §3/§5, in-repo) | STABLE: floor = точное accepted passed; PLATFORM_VARIABLE: минимум по платформам; LEGACY: 1 | контролируемое удаление тестов владельцем требует явной перекалибровки (§7) — это особенность, а не риск: тихая автокоррекция отсутствует; принят |
| D. Произвольный tighter % (например 90%) | floor = ceil(0.90×baseline) | число не выведено из свойств наборов — произвольный порог, запрещено заданием («Не менять пороги произвольно») — отклонён |

**Реализация:** вариант C. Основание — он однозначно следует из существующего контракта: политика документирована в in-repo `HE_P16_R1_1_PASS_FLOOR_POLICY.md` (загружен владельцем, коммит 4b16f60), а её числовые значения подтверждены фактическими данными (независимый pre-hardening прогон R1.2 дал бит-в-бит те же 22 счётчика, сумма 3825). Никаких новых порогов не изобреталось.

**Калибровка scripts_selftest (протокол §6 политики):** реализация → калибровочный прогон самотестов → 119 passed + 5 skipped (Linux; все skipped Windows-only: 2 R1-эра + 5 R1.2) → фиксация floor=119 и `SELFTEST_ACCEPTED_PASSED_LINUX=119` → официальный прогон подтвердил 119 passed (3 независимых прогона самотестов подряд — идентичный счётчик). Ожидание на Windows: 124 passed (дельта +5 Windows-only) — floor 119 корректен на обеих платформах.

**Совместимость:** SCHEMA_VERSION 2→3 аддитивно (все поля v1/v2 сохранены; новое — `floor_class` в плане); JSON-потребители v2 совместимы; рост наборов floor не ограничивает; exit-коды и классификация статусов не изменялись.

**Граница (честно):** финальная ратификация floor-значений при приёмке R1.2 и Windows-перекалибровка по протоколу §8 (при первом прогоне владельцем сверить per-suite passed с таблицей; известная единственная платформенная зависимость — Windows-only тесты самотестов) — остаются за владельцем (перечислено в `HE_P16_R1_2_OPEN_ISSUES.md`). Это НЕ нерешённый дефект кода: поведение реализовано и протестировано на Linux; решение владельца касается подтверждения политики, а не её реализации.

## 5. Полная тестовая матрица R1.2 (124 теста)

Запуск: `python3 -m pytest scripts/tests/test_run_regression.py -q -p no:cacheprovider` (из корня).
Результат (Linux, песочница): **119 passed, 5 skipped (все Windows-only: 2 R1-эра + 3 Job Object R1.2 + …; выполняются владельцем), 0 failed** — три независимых прогона подряд дали идентичный счётчик; в официальном regression-прогоне — тот же счётчик 119 passed.

Распределение: R1-наследие 78 passed + 2 Windows-skip (обе политики/классификации R1 сохранены); обновлённых 3 (floors/schema); новые R1.2: C1 = 11, C2 = 7 POSIX passed + 1 POSIX (консервативный probe) + 3 Windows-skip, C3 = 8, C4 = 9 + policy-тест. Итого collected 124 = 119 passed + 5 skipped.

Принципы соблюдены: mocked exec_fn — только для ветвей оркестрации; все новые process-тесты — на РЕАЛЬНЫХ subprocess (pid-файлы, /proc-обход сирот); файловые ошибки C3 — на реальной файловой системе (parent-файл, существующий каталог, read-only chmod); mock не используется там, где требуется реальное поведение.

## 6. Общая регрессия (задание §5)

| Пункт | Результат |
|---|---|
| 1. Self-tests Runner | 119 passed + 5 skipped (трижды идентично; exit 0) |
| 2. `--list` | 24 набора в реестре, 23 выбрано, 1 SKIP (candidate_legacy); floors с классами `floor=150[STABLE]`; exit 0 |
| 3. `--dry-run` | Точные команды без запуска; exit 0 |
| 4. Registry drift | `drift=False` на фактическом дереве (24 корня, 0 uncovered, excluded=[candidate]); suffix-only корней нет |
| 5. Все зарегистрированные suite | официальный прогон: **23/23 PASS, exit 0**; подтверждённый прогон №2: **23/23 PASS, exit 0** |
| 6. Полный JSON | `work/r1_2_official.json`, `work/r1_2_confirmation.json` (песочница, вне репозитория); schema_version=3; floor_class в плане |
| 7. Полный текстовый лог | `HE_P16_R1_2_REGRESSION_LOG.txt` (в корне репозитория) |
| 8. Итоговые счётчики | selected=23, PASS=23, FAIL=0, TIMEOUT=0, NOT RUN=0, SKIP=1 (legacy), COLL.ERR=0, INFRA=0, INTERRUPTED=0, min_pass_violations=0; всего 3944 passed + 41 skipped (3825 production + 119 selftest) |
| 9. Exit code | 0 (оба полных прогона) |
| 10. Candidate legacy | из cwd=candidate: 9 failed / 549 passed / 35 skipped, exit 1 — бит-в-бит пре-существующее environmental-состояние (F0 §4.6), Runner-набор не изменялся |
| 11. Повторный SHA audit | 28/28 VERIFIED UNCHANGED после всех изменений (манифест §2; reconciliation §2-§3) |
| 12. Вне согласованной области | `git status`: изменены только 2 разрешённых .py; незатреканных артефактов в дереве нет (собственный py_compile-артефакт __pycache__ удалён; .pytest_cache не создавался: -p no:cacheprovider) |

Прогоны №1 и №2 идентичны 23/23 — детерминизм подтверждён; в отличие от R1.1-прогона №2, transient-FAIL decision_engine (L-06) не воспроизвёлся ни в одном из двух прогонов R1.2 (находка L-06 остаётся в силе как пре-существующая нестабильность production-эталона H.6 — см. OPEN ISSUES).

## 7. Среда

| Параметр | Значение |
|---|---|
| ОС прогона | Linux (песочница поставки) — **НЕ Windows** |
| Python | 3.12.16 (базовая версия задания 3.11; прецедент принятых прогонов, факт фиксируется Runner'ом в отчёте) |
| pytest | 9.0.2; только stdlib в runner |
| Целевая среда владельца | Windows + Python 3.11 + PowerShell — **acceptance за владельцем** (чек-лист — `HE_P16_R1_2_FINAL_DELIVERY_REPORT.md` §Windows) |

## 8. Границы R1.2

F2/F3 не перепроектировались; PositionContext/parity не реализовывались; Historical Engine не менялся; торговая стратегия, условия, сигналы, параметры и пороги не изменялись; защищённые предыдущие этапы не тронуты (28/28); новых архитектурных слоёв нет. Все изменения ограничены `scripts/` и корневыми документами R1.2.
