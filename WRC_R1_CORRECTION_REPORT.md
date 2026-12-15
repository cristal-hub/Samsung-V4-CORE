# WRC-R1 — WINDOWS REGRESSION CORRECTION PACKAGE R1 — CORRECTION REPORT

**Дата:** 2026-12-15.
**База:** актуальный HEAD `main` = `e647920111cb4cf8067b36982851965eda937958` (проверен клонированием перед работой; совпадает с SHA в задании).
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION. EXECUTION_DISABLED не затронут; торговые стратегии/сигналы/фильтры/пороги не изменялись; контракты DC-8/DC-9, H7.3, H7.4, H7.5, H7.6, HE-P16/P17/P18 не изменялись.
**Git:** commit / push / merge / rebase / reset / создание веток НЕ выполнялись. Поставка — файлы для независимой установки владельцем.

---

## A. Executive result

**Итог: PARTIAL — все четыре workstream'а выполнены и верифицированы на POSIX; Windows-приёмка остаётся за владельцем (NOT RUN в данной среде).**

«PARTIAL», а не «COMPLETE» — только по одной причине: настоящая среда исполнения — Linux (POSIX), и честная маркировка запрещает называть Linux-прогоны Windows-acceptance. По существу все четыре дефекта, наблюдённые в Windows-прогоне, устранены в коде; каждый из них верифицирован на той платформе, которая была доступна:

| Дефект Windows-прогона | Статус устранения | Верификация |
|---|---|---|
| `h7_6_r3`: Runner объявлял FAIL (257 passed < floor 259) без единого провалившегося теста | УСТРАНЁН: платформенная карта floors {nt: 257, posix: 259} | POSIX floor 259 — TEST-VERIFIED (прогон); Windows floor 257 — CODE-VERIFIED + воспроизведён матрицей маркеров; Windows-прогон — NOT RUN (за владельцем) |
| `h7_6_r5`: 3 failed — тесты создают `C:\r5-*` в корне диска | УСТРАНЁН: 7 дефектных мест (4 из ТЗ + 3 найденных аудитом) переведены в изолированное создание внутри `tmp_path` | POSIX — TEST-VERIFIED (128 passed, 7 skipped, бит-в-бит baseline, 3 прогона подряд); Windows — CODE-VERIFIED (пути POSIX байт-в-бит идентичны, Windows-пути гарантированно внутри tmp_path); Windows-прогон — NOT RUN |
| `audit_ledger`: `test_G6` падает на `__pycache__` | УСТРАНЁН: строгое трёхстороннее разделение source/cache/unknown | TEST-VERIFIED, включая эмуляцию точного сценария (реальный `__pycache__` в пакете → G6 проходит; посторонний файл → нарушение) |
| `scripts_selftest`: 32 errors (CREATE_SUSPENDED) + 1 failed + 21 failed | УСТРАНЁН: (а) фикс e647920 подтверждён в HEAD — 5 обращений `rr._WIN_SPAWN_CREATIONFLAGS`; (б) дополнительно исправлены 2 pre-existing дефекта HEAD, делавшие selftest невыполнимым на ЛЮБОЙ платформе (stale-имена Toolhelp-двойников; Windows-only `proc._handle` в POSIX-дублях) | Linux — TEST-VERIFIED: 170 passed, 36 skipped, 0 failed, 0 errors (было: 1 failed + 32 errors). Windows W-тесты (19 шт.) — NOT RUN на POSIX, исполняются у владельца |

**Что действительно проверено (см. §G):** полный regression runner на Linux/Python 3.12 — PASS (23 набора PASS, 1 SKIP candidate_legacy по конструкции), selftest runner'а 170/0/0, protected SHA 28/28 до и после, git diff — ровно 7 файлов, все в scope задания.

---

## B. Изменённые файлы (полный перечень, 7 файлов)

### B1. `scripts/run_regression.py` (+165/−47)

* **Причина:** Workstream A (platform-aware pass floor) + документация схемы.
* **Дефект:** `h7_6_r3` был STABLE с floor=259, откалиброванным только по Linux-прогону (R1.1/R1.2, честно зафиксировано в политике §8). Первый реальный Windows-прогон дал 257 passed + 13 skipped при нулевом числе failed — Runner обязан был объявить FAIL (floor-гейт корректен), но отказ был ложным по природе: закономерная платформенная дельта skip-маркеров, а не потеря тестов.
* **Исправление:**
  1. Новое опциональное поле `Suite.platform_min_expected_passed: Optional[Dict[str, int]]` — карта `{os.name → floor}`.
  2. `resolve_suite_floor(suite, platform_name=None)` — резолв фактического floor: STABLE/LEGACY — без изменений (и карта у них запрещена → `RegressionConfigError`, fail-closed); PLATFORM_VARIABLE без карты — прежний режим (минимум по платформам, поведение scripts_selftest сохранено); с картой — значение по `os.name`; НЕИЗВЕСТНАЯ платформа — строгий (максимальный) floor карты (PASS невозможен без положительного доказательства).
  3. `h7_6_r3` → PLATFORM_VARIABLE, карта `{nt: 257, posix: 259}`, `min_expected_passed=257` (минимум карты; инвариант закреплён тестом).
  4. Run-loop использует резолвленный floor (classify_suite_exit сигнатура НЕ изменена); `SuiteResult.floor_platform` фиксирует платформу резолва в JSON.
  5. План JSON дополнен `platform_min_expected_passed` (аддитивно); SCHEMA_VERSION 3→4 (прецедент R1.2: аддитивное поле → бамп версии); `--list`/`--dry-run` показывают карту платформ.
* **Почему не ослабление:** floor каждой платформы = точное число passed принятого прогона ЭТОЙ платформы (257 на Windows — не «прощённые» тесты, а 13 закономерных skip'ов, каждый из которых имеет имя и маркер в исходниках). POSIX floor остался 259. Любая потеря теста на любой платформе по-прежнему обнаруживается (см. §C-тесты). Общего снижения floor не существует: для остальных 22 наборов не изменилось ничего (тесты `test_registry_floors_match_r1_2_pass_floor_policy` + `test_wsa_stable_suites_floor_independent_of_platform`).

### B2. `scripts/tests/test_run_regression.py` (+254/−…)

* **Причина:** Workstream A (обязательные тесты классификатора) + Workstream D (исправление двух pre-existing дефектов самотестов).
* **Дефект 1 (WS-A):** тест политики floors требовал STABLE/259 для `h7_6_r3` — противоречил фактической платформенной матрице.
* **Дефект 2 (WS-D, pre-existing на HEAD e647920, независимо от платформы):** коммиты `e08819e`/`678bc7d` исправили имена Toolhelp API в Runner на реальные экспорты `Thread32First`/`Thread32Next` (W-вариантов этих функций в kernel32 НЕ существует), но тест-двойник `_FakeKernel32` и C5-таблица прототипов остались со stale-именами `Thread32FirstW/NextW` → `_Kernel32Adapter` падал при конструировании: **32 ERROR самотестов (C5–C8) на любой платформе**.
* **Дефект 3 (WS-D, pre-existing на HEAD):** коммит `278952c9` перевёл назначение задания на `proc._handle` (реальный Windows HANDLE объекта Popen), но фикстура `fake_win_env` и C8-фабрика предоставляли только `proc.handle` → **15 FAIL на POSIX** (на Windows атрибут `_handle` у Popen есть; тесты при этом на POSIX падали гарантированно).
* **Исправление:**
  1. WS-A: обновлён `test_registry_floors_match_r1_2_pass_floor_policy` (r3 → PLATFORM_VARIABLE/карта; сумма STABLE 3825→3566) и добавлен блок из **13 тестов `test_wsa_*`** (перечень в §C).
  2. WS-D: `_FakeKernel32._API_POINTS` и C5-таблица приведены к реальным экспортам `Thread32First`/`Thread32Next` (имена вызовов в `calls` двойника — тоже); фикстура `fake_win_env` и C8-фабрика предоставляют `proc._handle` (Windows-эквивалент, как читает Runner) с сохранением `proc.handle` для существующих assert-сверок.
  3. Helper `suite()` расширен параметрами `floor_class`/`platform_floors` (обратно совместим).
* **Почему не ослабление:** ни один ассерт безопасности не удалён; двойники приведены к РЕАЛЬНОЙ поверхности Windows API (это усиливает достоверность, а не ослабляет); W-тесты (реальный Windows) сохранены без изменений — 19 шт., исполняются на Windows.

### B3. `verification/h7_6_r5/test_correction_r5b.py` (+28/−6)

* **Причина:** Workstream B (файловая изоляция).
* **Дефект:** строки 319 и 462: `link = tmp_path / ("C:\\r5-rb5-link")` и `("C:\\r5-wj5-link")`. На Windows drive-qualified строка — АБСОЛЮТНЫЙ путь: `Path.__truediv__` отбрасывает `tmp_path`, symlink/junction создавался в КОРНЕ диска (`C:\r5-rb5-link`, `C:\r5-wj5-link` — подтверждено фактическим состоянием Windows ФС владельцем).
* **Исправление:** новый модульный helper `_isolated_entry_path(tmp_path, windows_style_name)` — прецедент `test_harness_isolation.py` (basename ДО join): POSIX — путь создания байт-в-бит идентичен прежнему (`tmp_path/C:\r5-rb5-link`, Windows-стиль имя как относительное); Windows — basename отсекает диск, объект создаётся под обычным именем ВНУТРИ `tmp_path`. Оба места переведены на helper.
* **Почему не ослабление:** семантика тестов не изменена — проверяется по-прежнему «symlink/junction в позиции storage root не листится и не читается»; имя ссылки в ассертах не участвует; `_skip_if_no_symlinks` и `_junction` не изменены.

### B4. `verification/h7_6_r5/test_correction_r5c.py` (+9/−4)

* **Причина/дефект/исправление:** строки 250 и 345 — тот же дефект (`C:\r5-rc6-link` — подтверждён владельцем; `C:\r5-rc9-empty` — созданный пустой каталог в корне диска). Оба места переведены на `_isolated_entry_path` (импорт из r5b — модуль уже импортирует `_dir_digest`/`_two_cycle` оттуда).

### B5. `verification/h7_6_r5/test_correction_r5d.py` (+16/−3)

* **Причина/дефект:** строки 71, 73, 109 — ТА ЖЕ хрупкая конструкция `tmp_path / "C:\\..."`, НЕ указанная в ТЗ, найдена полным аудитом WS-B. Тесты RD1/RD3 помечены POSIX-only (`skipif not POSIX_ABS`), поэтому на Windows они skip до тела и корень диска НЕ пострадал; но паттерн обязан быть безопасным безусловно (защита от будущей смены маркера / копипасты).
* **Исправление:** RD1 (строки 71/73) и RD3 (строка 109) — через `_isolated_entry_path`: POSIX-поведение байт-в-бит неизменно (в RD1 проверяемая строка `absolute` строится тем же helper'ом — согласованность ассертов сохранена); в RD3 проверяемая СТРОКА-аргумент `"C:\\r5-rd3"` (лексический контракт «Windows-стиль строка на POSIX — относительное имя») сохранена буквально, изолировано только физическое создание каталога.

### B6. `audit_ledger/tests/test_group_g_boundaries_ast.py` (+110/−9)

* **Причина:** Workstream C.
* **Дефект:** `test_G6_package_composition` — точное равенство `set(os.listdir(_PACKAGE_DIR))`; `__pycache__` (автогенерируемый Python-кеш; Runner задаёт детям PYTHONDONTWRITEBYTECODE=1, но по политике НЕ чистит существующие кеш-каталоги) вызывал ложный FAIL (первый Windows-прогон: audit_ledger 1 failed).
* **Исправление:** трёхсторонняя классификация: `_EXPECTED_PACKAGE_ENTRIES` (source, точное множество — строгость сохранена), `PYTHON_CACHE_PACKAGE_ENTRIES = {"__pycache__"}` (единственное строго определённое исключение, PEP 3147), всё остальное — нарушение (лишние и отсутствующие перечисляются явно). G6 переписан на `_composition_violations()` + добавлены 7 негативных тестов (§E).
* **Почему не ослабление:** произвольные неизвестные файлы/каталоги по-прежнему FAIL; `.pyc` на верхнем уровне пакета НЕ exempt (тест `test_G6_top_level_bytecode_file_is_not_exempt`); потеря source-файла обнаруживается (тест `test_G6_missing_source_entry_fails_composition`). Аудит подтвердил: остальные composition-проверки репозитория (exit_contracts, decision_stream, signal_interpretation, risk_gate, runtime_orchestration, decision_engine, virtual_execution, historical_engine, virtual_position) фильтруют `.py` или используют `in`-семантику и к кешу устойчивы — они не изменялись.

### B7. `HE_P16_R1_1_PASS_FLOOR_POLICY.md` (+31)

* **Причина:** §7 политики предписывает фиксировать каждую перекалибровку в этом документе (причина + источник значений).
* **Исправление:** добавлен §10 «WRC-R1: перекалибровка h7_6_r3 — платформенная карта floors»: таблица источников (Windows-прогон runner'а, целевой -rs прогон владельца, POSIX-воспроизведение), полная матрица skip-маркеров, решение и границы (POSIX floor 259 не изменён; сумма STABLE 3566).

---

## C. R3 platform floor (Workstream A)

* **Windows floor: 257** — точное число passed Windows-прогона (257 passed + 13 skipped; regression_report_20261215T191638Z_pid11284.json + целевой прогон владельца `py -3.11 -m pytest -q -rs verification/h7_6_r3`).
* **POSIX floor: 259** — точное число passed POSIX-прогона (259 passed + 11 skipped; воспроизведено в настоящей среде: TEST-VERIFIED).
* **Обоснование чисел:** итого 270 собранных тестов на ОБЕИХ платформах; расхождение passed (−2 на Windows) объясняется матрицей маркеров: на Windows skip 2×POSIX_ONLY (test_harness_isolation: Windows-стиль строки на POSIX — относительные имена) + 11×POSIX_REAL_SYMLINK_ONLY (TestRealSymlinkRejectionPosix 9 + TestRaceSubstitutionDeterministic 2: Windows не выполняет POSIX-семантику symlink; реальная Windows reparse-семантика покрывается TestRealWindowsReparseBoundary); на POSIX skip 2×WINDOWS_ONLY + 9×REAL_WINDOWS_ONLY. Каждый floor — точное число passed СВОЕЙ платформы; это НЕ «снижение 259→257 для всех»: POSIX floor не изменился.
* **Реализация:** `Suite.platform_min_expected_passed` + `resolve_suite_floor()`; полная семантика — §B1. Неизвестная платформа (не nt/posix) → строгий floor 259, fail-closed.
* **Тесты классификатора (13, блок WRC-R1 WS-A в scripts/tests/test_run_regression.py):** Windows floor; POSIX floor; неизвестная платформа (java/unknown_os/cygwin → 259); согласованность резолва с фактической платформой; точная граница floor'а платформы (257 passed/13 skipped → PASS, 256 → FAIL с min_pass_violation); сквозной прогон набора с картой через execute_plan (граница и JSON-поля); JSON v4 аддитивность (`floor_platform`, `platform_min_expected_passed`); неожиданный рост skip'ов обнаруживается через floor (257+13 при POSIX floor 259 → FAIL); реальная потеря тестов на каждой платформе; неизменность STABLE floors на любой платформе; карта у STABLE — RegressionConfigError; LEGACY — floor 1 на любой платформе; инварианты реестра по картам. Результат: 13/13 PASS (Linux).
* **Подтверждение отсутствия изменения остальных floors:** `test_registry_floors_match_r1_2_pass_floor_policy` (21 STABLE-набор: точные значения baseline, отсутствие карт) + `test_wsa_stable_suites_floor_independent_of_platform` (nt/posix/unknown → floor без изменений) + полный regression (все floors совпали с baseline, §G).
* **Документация:** HE_P16_R1_1_PASS_FLOOR_POLICY.md §10 (§7-процедура перекалибровки выполнена дословно).

---

## D. R5 filesystem isolation (Workstream B)

* **Перечень ВСЕХ проверенных файлов (13):** `conftest.py`, `test_ack_chain.py`, `test_correction_r5a.py`, `test_correction_r5b.py`, `test_correction_r5c.py`, `test_correction_r5d.py`, `test_failclosed_readonly.py`, `test_format_validation.py`, `test_harness_isolation.py`, `test_metadata_bind.py`, `test_segment_inventory.py`, `test_startup_discovery.py`, `test_tail_classification.py`. (РPT-отчёты `R5_*.md` — документация, кода не содержат.)
* **Метод аудита:** скрипт-аудит паттернов (все конструкции `tmp_path / ...`, `Path(tmp_path, ...)`, `os.path.join(tmp_path/base_dir/root_path, ...)`, все drive-qualified литералы, все вызовы os.symlink/os.link/mkdir/makedirs/mklink/junction/rename/remove/rmtree) по каждой строке каждого файла.
* **Найденные небезопасные конструкции (7, все исправлены):**
  1. test_correction_r5b.py:319 — `tmp_path / ("C:\\r5-rb5-link")` — symlink в корне диска Windows (C:\r5-rb5-link подтверждён владельцем);
  2. test_correction_r5b.py:462 — `tmp_path / ("C:\\r5-wj5-link")` — junction в корне диска;
  3. test_correction_r5c.py:250 — `tmp_path / ("C:\\r5-rc6-link")` — symlink в корне диска (C:\r5-rc6-link подтверждён владельцем);
  4. test_correction_r5c.py:345 — `tmp_path / ("C:\\r5-rc9-empty")` — mkdir в корне диска (C:\r5-rc9-empty подтверждён владельцем);
  5. test_correction_r5d.py:71 — `tmp_path / "C:\\r5-rd1"` — та же конструкция (POSIX-only тест; на Windows skip до тела, но паттерн устранён);
  6. test_correction_r5d.py:73 — `str(tmp_path / "C:\\r5-rd1")` — та же конструкция;
  7. test_correction_r5d.py:109 — `tmp_path / "C:\\r5-rd3"` — та же конструкция (строка-аргумент "C:\\r5-rd3" как проверяемое значение сохранена, изолировано только создание).
* **Проверены и признаны БЕЗОПАСНЫМИ (не изменялись):** все `os.path.join(cycle.root_path, "acks"/"journals"/...)` (корень из санкционированного `storage_scope`, компоненты относительные); RC4/RC5/RD6 (`tmp_path / "outer-real"`, `tmp_path / "R1"/"R2"/"st"`, `tmp_path / "outer-link"` и аналоги — относительные имена внутри tmp_path); test_harness_isolation.py (уже содержит корректный паттерн basename-до-join — он и взят как прецедент); test_tail_classification.py:290 `run_recovery("C:\\r5-f-n17-missing", ...)` — несуществующий путь БЕЗ создания (проверка «корень отсутствует» → H76-B-37N; на Windows лексически абсолютен, но ничего не создаёт и не читает); conftest-стратегия `_isolated_storage_root` (единая R3/R4/R5, сознательно не тронута — нулевой дрейф между наборами).
* **Подтверждение отсутствия записи в корень диска:** на POSIX все пути создания байт-в-бит идентичны прежним (проверено кодом: `str(tmp_path / "C:\\x") == os.path.join(str(tmp_path), os.path.basename("C:\\x"))` на posixpath); на Windows helper выдаёт `tmp_path\r5-*` (ntpath-проверка: `ntpath.join(base, ntpath.basename("C:\\r5-x")) == base + "\\r5-x"`). После фикса в коде R5 не осталось ни одной конструкции «tmp_path / drive-qualified строка» (grep-проверка; единственное упоминание — docstring helper'а).
* **Очистка:** все создаваемые объекты (symlink/junction/каталоги) теперь гарантированно внутри `tmp_path` конкретного теста → очистка pytest гарантирована и после успеха, и после исключения. Существующие объекты владельца в корне диска (`C:\r5-rb5-link`, `C:\r5-rc6-link`, `C:\r5-rc9-empty`) НЕ удалялись и НЕ изменялись (указание ТЗ соблюдено).
* **Повторный/параллельный запуск:** R5 прогнан 3 раза подряд — 128 passed, 7 skipped, бит-в-бит стабильно; parallel-инфраструктуры (xdist) в наборе/репозитории нет — параллельность не заявляется.
* **Маркировка:** POSIX — TEST-VERIFIED; Windows-поведение путей — CODE-VERIFIED (ntpath-симуляция + гарантия helper'а); полный R5 на реальном Windows — NOT RUN (за владельцем).
* **Production-код R5 (durable_persistence) не изменялся** — исправлена только тестовая изоляция.

---

## E. audit_ledger package composition (Workstream C)

* **Точный список допустимых source-записей** (строгое множество `_EXPECTED_PACKAGE_ENTRIES`): `__init__.py`, `dictionaries.py`, `errors.py`, `journal.py`, `ledger.py`, `model.py`, `reconcile.py`, `tests` (каталог). Исходная проверка G6 — то же множество; строгость сохранена.
* **Правила исключения cache-артефактов:** исключается ЕДИНСТВЕННОЕ строго определённое имя — каталог `__pycache__` (PEP 3147; `PYTHON_CACHE_PACKAGE_ENTRIES`). НЕ исключаются: `.pyc`/`.pyo` на верхнем уровне (тест-негатив), `.pytest_cache`, IDE-артефакты, файлы редакторов, любые пользовательские файлы — всё это по-прежнему нарушение. Отсутствие любой source-записи — нарушение.
* **Тесты (8 всего: переписанный G6 + 7 негативов):** состав без cache — точное совпадение; наличие `__pycache__` — не нарушение; неизвестный посторонний файл (`stray_notes.txt`) — нарушение; неожиданный каталог (`extra_dir`) — нарушение; недопустимый исходный файл (`extra_module.py`) — нарушение; `.pyc` на верхнем уровне — нарушение; отсутствие source-записи (`reconcile.py`) — нарушение.
* **Эмпирическое подтверждение сценария Windows:** `python -m compileall audit_ledger` (создан реальный `__pycache__` с 7 `.pyc`) → `test_G6_package_composition` PASSED; артефакт удалён (собственный артефакт сессии, дерево восстановлено). Кроме того, полный regression-прогон настоящей поставки выполнялся при фактически существовавших `__pycache__` (зафиксировано в environment_notes JSON-отчёта; Runner их не чистил) — audit_ledger: 152 passed.
* **Runner не изменялся в сторону удаления чужих кешей** — политика кеша (PYTHONDONTWRITEBYTECODE=1 + `-p no:cacheprovider`, «никогда не удалять существующие») сохранена дословно.

---

## F. scripts_selftest (Workstream D)

* **Проверка commit e647920:** ПОДТВЕРЖДЕНО в актуальном HEAD — 5 обращений `subprocess.CREATE_SUSPENDED` в `scripts/tests/test_run_regression.py` заменены на `rr._WIN_SPAWN_CREATIONFLAGS` (строки 3580, 3970, 4012, 4046, 4730); константа Runner — `getattr(subprocess, "CREATE_SUSPENDED", 0x00000004) if os.name == "nt" else 0` (строка 1056): портативна и на Windows Python 3.11 (где публичного `subprocess.CREATE_SUSPENDED` нет), и на POSIX (0). Откат не производился.
* **Windows API audit:**
  * `subprocess.CREATE_SUSPENDED` — в самотестах больше не упоминается ни в одной форме, кроме portable-константы Runner; прямых обращений к несуществующим публичным атрибутам subprocess в коде, исполняемом на Windows, нет.
  * `subprocess.CREATE_NEW_PROCESS_GROUP` — единственное прямое использование (строка 4357, W20 Ctrl+C-матрица): существует как публичная константа subprocess на Windows-сборках Python; тест помечен Windows-only (на POSIX skip до тела) — легитимно. POSIX-ветка Runner использует `start_new_session=(os.name == "posix")` и не использует creationflags (0).
  * ctypes-прототипы kernel32 (15 точек: Job Object, OpenProcess/GetExitCodeProcess, Toolhelp32, OpenThread/ResumeThread) — pointer-sized HANDLE (c_void_p), корректные restype; C5-тест таблицы прототипов приведён к РЕАЛЬНЫМ экспортам `Thread32First`/`Thread32Next` (W-вариантов Toolhelp32 не существует — коммиты e08819e/678bc7d в Runner'е были правы, тест-дубли отставали).
  * Popen-хэндл: `_windows_assign_suspended` читает `proc._handle` (реальный HANDLE Popen на Windows; коммит 278952c9). POSIX-дубли стенда предоставляют `proc._handle` (Windows-эквивалент) — расхождение «Runner/двойник» устранено; на реальном Windows значение — настоящий process HANDLE (AssignProcessToJobObject по pid был бы некорректен).
* **CREATE_SUSPENDED → Assign Job Object → ResumeThread:** последовательность покрыта W07 (нет потомков до назначения), W08 (suspended не исполняет пользовательский код), W09 (назначение подтверждено до Resume) — на Linux MOCK-ONLY (двойник kernel32 + реальный POSIX-Popen), на Windows исполняются как РЕАЛЬНЫЕ API-тесты (NOT RUN в настоящей среде, за владельцем).
* **Исключения на этапах create/set/assign/OpenThread/Resume → безопасная очистка:** C8-блок (create failure / set failure / assign failure → terminate suspended без исполнения кода; OpenThread failure; Resume failure; неверный suspend count; ровно один CloseHandle; fallback-аккаунтинг; изоляция отказа communicate) — 15 тестов, PASS на стенде (MOCK-ONLY относительно kernel32; оркестрация и cleanup-пути — реальный код Runner).
* **Timeout и tree-kill:** C2-блок POSIX (SIGTERM→grace→SIGKILL группы, эскалация, сироты, повторная идемпотентность) — TEST-VERIFIED на Linux; W19/W23/W24/W25 (таймаут-граница, taskkill-диагностика, rc0-не-доказательство, циклы spawn/terminate) — Windows-only, NOT RUN на POSIX; C6/C7 — гибрид (двойник kernel32 + реальный taskkill-argv-контракты).
* **POSIX fallback не сломан:** полный selftest на Linux 170 passed / 36 skipped / 0 failed / 0 errors (до исправлений на том же HEAD: 1 failed + 32 errors). Windows-only W-тесты (19: W00–W30-матрица, включая требуемые W00, W04, W07–W09, W12, W14–W18, W20–W22, W29) — присутствуют, на Linux skip с явной причиной, на Windows — NOT RUN (за владельцем).
* **Mock-only vs реальные:** Mock-only — C5/C6/C7/C8 (двойник kernel32; реальная оркестрация Runner); реальные Windows checks — W-матрица (исполняется только на настоящем Windows). В отчёте и тестах разделение сохранено и промаркировано.

---

## G. Regression results (фактические прогоны настоящей поставки)

### G1. Полный regression runner (после всех изменений)

* Команда: `python scripts/run_regression.py --json-out /tmp/wrc_r1_regression_linux.json` (из корня репозитория)
* Платформа: Linux (POSIX), ядро 5.10; Python: **3.12.16** (базовый интерпретатор задания — 3.11; Runner честно фиксирует интерпретатор в JSON: `interpreter_note`; прецедент принятых прогонов, запуск не блокируется)
* git_head: `e647920111cb4cf8067b36982851965eda937958` + изменения поставки (не закоммичены)
* Длительность: 163.0 с. **Итог: final_status PASS; наборов: PASS 23 / FAIL 0 / TIMEOUT 0 / NOT RUN 0 / SKIP 1 (candidate_legacy, вне production regression по конструкции) / INFRA 0 / INTERRUPTED 0.**

| Suite | Статус | passed | failed | skipped | floor (резолв) |
|---|---|---|---|---|---|
| h3_strategy_runtime | PASS | 150 | 0 | 0 | 150 |
| h2_integrated_verified | PASS | 159 | 0 | 1 | 159 |
| exit_contracts | PASS | 445 | 0 | 0 | 445 |
| exit_glue | PASS | 85 | 0 | 0 | 85 |
| runtime_orchestration | PASS | 85 | 0 | 0 | 85 |
| virtual_execution | PASS | 312 | 0 | 0 | 312 |
| virtual_position | PASS | 207 | 0 | 0 | 207 |
| decision_engine | PASS | 180 | 0 | 0 | 180 |
| decision_stream | PASS | 62 | 0 | 0 | 62 |
| signal_interpretation | PASS | 53 | 0 | 0 | 53 |
| risk_gate | PASS | 93 | 0 | 0 | 93 |
| audit_ledger | PASS | 152 | 0 | 0 | 145 (рост +7 новых тестов WS-C — floor не ограничивает рост) |
| execution_audit_glue | PASS | 54 | 0 | 0 (3 warnings — пре-существующие) | 54 |
| historical_engine | PASS | 818 | 0 | 0 | 766 |
| h7_5_gate2_pre | PASS | 89 | 0 | 0 | 89 |
| h7_6_r2 | PASS | 108 | 0 | 9 | 108 |
| **h7_6_r3** | **PASS** | **259** | 0 | **11** | **259 [posix] (карта {nt:257, posix:259})** |
| h7_6_r4 | PASS | 218 | 0 | 5 | 218 |
| **h7_6_r5** | **PASS** | **128** | 0 | **7** | 128 |
| h7_6_r6 | PASS | 106 | 0 | 2 | 106 |
| h7_6_r7 | PASS | 82 | 0 | 1 | 82 |
| h7_6_r8 | PASS | 39 | 0 | 0 | 39 |
| **scripts_selftest** | **PASS** | **170** | 0 | 36 | 119 [posix] (PLATFORM_VARIABLE без карты) |
| candidate_legacy | SKIP | — | — | — | вне дефолтного regression |

**Причины всех skip'ов (полный перечень):**
* h2_integrated_verified (1 skipped) — пре-существующий baseline-skip набора (политика §5);
* h7_6_r2 (9), h7_6_r4 (5), h7_6_r6 (2), h7_6_r7 (1), h7_6_r5 (7) — пре-существующие baseline-skip'ы, бит-в-бит равные принятым профилям политики §5;
* h7_6_r3 (11): 2× WINDOWS_ONLY (test_harness_isolation.py:146, :200 — физическая изоляция абсолютных путей только на реальном Windows) + 9× REAL_WINDOWS_ONLY (test_initialization.py:310; test_reparse_boundary.py:617/639/652/664/679/689/703/734 — junction/mount-point/symlink требуют реального Windows + локальной NTFS);
* scripts_selftest (36): Windows-only W-матрица и Windows-only ветки самотестов (skip с явными причинами «Windows-only»);
* candidate_legacy (SKIP уровня набора) — LEGACY-стек вне дефолтного regression.

### G2. Целевые прогоны (до полного regression, той же рабочей точкой)

| Команда | Результат |
|---|---|
| `python -m pytest -q -rs verification/h7_6_r3` | 259 passed, 11 skipped (маркеры см. §G1) — TEST-VERIFIED POSIX |
| `python -m pytest -q verification/h7_6_r5` (×3 подряд) | 128 passed, 7 skipped — стабильно |
| `python -m pytest -q audit_ledger/tests` | 152 passed (145 прежних + 7 новых негативов G6) |
| `python -m pytest -q scripts/tests/test_run_regression.py` | 170 passed, 36 skipped, 0 failed, 0 errors (до поставки на этом HEAD: 1 failed + 32 errors) |
| `python -m compileall audit_ledger` + `pytest -k G6_package_composition` | PASSED при реальном `__pycache__` (эмуляция Windows-сценария); артефакт удалён |

### G3. Windows-приёмка

**NOT RUN / за владельцем.** Настоящая среда — Linux; Windows-прогоны (полный `py -3.11 scripts/run_regression.py`, самотесты с реальным kernel32, W-матрица) не выполнялись и не заявляются. Ожидаемые Windows-счётчики с обоснованием: см. §C/§D; сопоставление per-suite passed с §5/§10 политики — за владельцем.

---

## H. Protected SHA

* Метод: in-repo read-only скрипт `r1_2_protected_audit.py` (владелец; НЕ изменялся) — сверка 28 защищённых файлов по 4 контрольным точкам (26-эталон F1 / R1-манифест §2 / дерево 654796da / рабочее дерево).
* **Исходное количество protected files: 28.**
* ДО изменений: OK=26, MISMATCH=0, MISSING=0, F1-owned=2 (carrier_integration.py, event_certification.py — сверены по R1-манифесту/654796da/текущему дереву).
* **ПОСЛЕ изменений: OK=26, MISMATCH=0, MISSING=0, F1-owned=2 — бит-в-бит идентично ДО.**
* Доказательство неизменности protected content: (1) результат аудита после; (2) `git diff --stat` не содержит ни одного из 28 защищённых путей; (3) ни один защищённый файл не входит в поставку (ZIP-манифест §I.2 не содержит защищённых путей).
* Манифесты/registry обновлялись самостоятельно? НЕТ: ни один *MANIFEST.txt / *SHA* файл не изменён (git diff это подтверждает); единственный документ — дополнение §10 в политике floors, прямо предписанное её §7.

---

## I. Остаточные риски (конкретные, без общих фраз)

1. **Windows-приёмка не выполнена (NOT RUN):** полная Windows-валидация `py -3.11 scripts/run_regression.py` — за владельцем. Конкретная непроверенная точка: фактический счётчик scripts_selftest на Windows Python 3.11 после поставки (ожидание ≥ 189 = 170 Linux-passed минус POSIX-only плюс реальные W-тесты; точное число владельцу неизвестно до прогона — floor 119 PLATFORM_VARIABLE не ограничивает рост).
2. **W-матрица (19 тестов, W00–W30)** — реальные kernel32-проверки на Windows: в настоящей среде NOT RUN; их корректность опирается на двойник стенда (C5–C8) и на то, что Runner-код этих путей не изменялся настоящей поставкой (кроме резолва floor'а, к процессной механике отношения не имеющего).
3. **Существующие объекты владельца в корне диска Windows** (`C:\r5-rb5-link`, `C:\r5-rc6-link` — symlinks; `C:\r5-rc9-empty` — пустой каталог) не удалялись (указание ТЗ). Они остаются вне юрисдикции pytest; после установки поставки повторные прогоны R5 их больше не создают, но решение об удалении существующих — только владельца (ссылки ведут внутрь временных каталогов pytest, которые уже могли быть очищены).
4. **Python 3.11 vs 3.12:** Linux-прогоны настоящей поставки выполнены на 3.12.16 (Runner зафиксировал это в interpreter_note; прецедент принятых прогонов). Полный Linux-прогон на 3.11 точно не выполнялся (NOT RUN); ограничение признано, код использует только stdlib-поверхность, идентичную на 3.11/3.12 (нет 3.12-only API).
5. **h7_6_r3 Windows floor 257 — одно свидетельство:** число 257 подтверждено одним Windows-прогоном владельца (плюс целевой -rs прогон). Если в Windows-прогоне поставки счётчик отличается — это сигнал реального изменения набора (fail-closed сработает), а не ошибка гейта; перекалибровка — только по §7/§10.
6. **Сумма STABLE 3566** больше не равна историческим 3825 (r3 выведен из STABLE); тесты политики обновлены согласованно (3566 = сумма 21 STABLE floors, проверено арифметикой кода).
7. **Custody gap R1.2** (provenance `historical_engine/carrier_integration.py`, OI-2) — пре-существующий статус, сохраняется; настоящая поставка файл не трогала и gap не закрывала.
8. **Фикстура `fake_win_env` предоставляет `proc._handle = proc.pid`:** на реальном Windows `proc._handle` — настоящий HANDLE; стенд имитирует лишь наличие атрибута. Это Mock-область; реальная Assign-семантика проверяется W07–W09/W12 на Windows (NOT RUN здесь).

---

## J. Маркировка результатов (сводка)

| Пункт | Классификация |
|---|---|
| POSIX floor r3 = 259, матрица маркеров, полный regression Linux PASS | TEST-VERIFIED |
| R5: 128 passed/7 skipped ×3, пути POSIX идентичны, ntpath-симуляция | TEST-VERIFIED (POSIX) / CODE-VERIFIED (Windows-пути) |
| G6 с реальным `__pycache__` + негативы | TEST-VERIFIED |
| Selftest 170/36/0/0 (было 1F+32E) | TEST-VERIFIED |
| C5–C8 (двойник kernel32) | MOCK-ONLY (API-поверхность) |
| W-матрица, полный Windows regression, Windows floor 257 в реальном прогоне поставки | NOT RUN (владелец) |
| Windows-поведение `_isolated_entry_path`, ожидаемые Windows-счётчики | CODE-VERIFIED / NOT PROVEN до приёмки |
