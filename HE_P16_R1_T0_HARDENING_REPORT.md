# HE-P16 R1 — T0 HARDENING REPORT (Phase B)

**Объект:** `scripts/run_regression.py` (v1 → v2), `scripts/tests/test_run_regression.py` (21 → 82 теста).
**Границы:** только два разрешённых файла; production-пакеты не изменялись; защищённые SHA 28/28 сохранены.
**Verdict по Gate B:** выполнен полностью (детали и ограничения — §9).

---

## 1. Закрытые находки независимого аудита (D-T0-*)

| ID | Серьёзность | Суть находки | Закрытие в R1 |
|---|---|---|---|
| D-T0-1 | MEDIUM | self-тесты не покрывают `default_exec_fn`; реальный subprocess-путь и Ctrl+C не доказаны | **B1**: 6 реальных subprocess-интеграционных тестов, включая end-to-end SIGINT в настоящий runner-процесс с настоящим pytest-внуком (§2) |
| D-T0-2 | MEDIUM | нет per-suite timeout — зависший набор подвешивает весь gate | **B2**: `--suite-timeout` (дефолт 900с), завершение дерева процессов (POSIX killpg / Windows taskkill /F /T), статус TIMEOUT (§3) |
| D-T0-3 | MEDIUM | нет сверки счётчиков — all-skip → PASS не детектируется | **B3**: `min_expected_passed` у каждого набора + fail-closed гейты exit 0 (§4) |
| D-T0-4 | MEDIUM | REGISTRY заморожен и не знает о новых тестовых деревьях | **B4**: registry drift detection, fail-closed exit 3 (§5) + набор `scripts_selftest` добавлен в реестр (самотест стал частью regression) |
| D-T0-5 | LOW | SKIP/NOT RUN семантика корректна | сохранена; SKIP не участвует в all_passed (регресс-тест) |
| D-T0-6 | LOW | парсер last-line-only; JSON по умолчанию в дереве репозитория | парсер усилен (параметризованные форматы, §4.4); **B5**: дефолт JSON — вне репозитория (§6) |
| D-DOC-1 | MEDIUM | roadmap «T-0 ЗАВЕРШЁН, остаточное: ни одного» | Phase H: `HE_P16_R1_G19_ROADMAP_CORRECTION.md` |

## 2. B1 — Реальный subprocess Ctrl+C (пatform-корректный контракт)

### 2.1. Контракт (докстринг модуля, версия v2)

* **POSIX:** дочерний pytest стартует в собственной сессии (`Popen(start_new_session=True)`); Ctrl+C терминала доставляет SIGINT только runner'у; runner завершает **дерево процессов набора** (SIGTERM группе → grace 10с → SIGKILL группе), помечает текущий набор `INTERRUPTED`, остальные `NOT RUN`, пишет JSON, exit 130.
* **Windows:** CTRL_C_EVENT консоли доставляется всем процессам консоли, включая pytest-внука; возможны оба исхода (внок завершается сам с exit 2 — классифицируется как `INTERRUPTED`, либо runner завершает дерево `taskkill /F /T`). Гарантии «нет ложного PASS», «JSON пишется», «exit 130» одинаковы; механика доставки — различна и **не переносится** с POSIX на Windows.
* Платформенная граница честно отражена: end-to-end SIGINT-тест — POSIX-only (`skipif os.name != "posix"`); Windows-механика покрывается taskkill-тестами (`skipif os.name != "nt"`) и подлежит верификации владельцем (Phase D).

### 2.2. Реальные интеграционные тесты (не mock)

| Тест | Что реально происходит | Проверяет |
|---|---|---|
| `test_default_exec_fn_real_subprocess_completes` | Popen настоящего `python -c` | exit 0, вывод парсится, duration > 0 |
| `test_default_exec_fn_real_subprocess_nonzero_exit` | настоящий дочерний процесс с exit 1 | rc=1, счётчики passed/failed |
| `test_default_exec_fn_timeout_kills_hung_child` | настоящий sleeper (60с), timeout=2с | rc=None (контракт TIMEOUT), elapsed < 30с, **pid внука мёртв** (`os.kill(pid,0)` → ProcessLookupError) |
| `test_posix_tree_kill_terminates_sleeper` | `_kill_process_tree` на реальном процессе (own session) | процесс убит |
| `test_posix_child_runs_in_own_session` | `os.getsid(0)` родителя vs ребёнка | ребёнок в отдельной сессии — Ctrl+C терминала не идёт внуку напрямую (инвариант контракта) |
| `test_real_subprocess_ctrl_c_end_to_end` | **полный e2e**: настоящий runner (`rr.main()` в дочернем процессе) обрабатывает настоящий pytest-набор со сном 60с; после старта внука в группу runner'а отправляется SIGINT | runner exit 130; текущий набор `INTERRUPTED`, следующий `NOT RUN`; JSON записан; **0 PASS в отчёте**; pytest-внок убит (не висит) |
| `test_windows_taskkill_tree_kill_on_timeout` / `test_windows_taskkill_direct_call` | Windows-only (выполняются владельцем) | taskkill-механика на целевой среде |

Отличие от прошлой поставки: ранее единственным «доказательством» Ctrl+C были инъекции `KeyboardInterrupt` в fake exec_fn — такие тесты сохранены только для оркестрационной ветки (`test_interrupt_marks_current_interrupted_and_remaining_not_run`), а поведение ОС теперь доказано реальными процессами.

## 3. B2 — Per-suite timeout

* CLI: `--suite-timeout SECONDS` (дефолт `DEFAULT_SUITE_TIMEOUT_SEC = 900.0`; максимальное наблюдаемое время набора на принятых прогонах ~55с → запас >16×; значение >0 валидируется, exit 2 при нарушении). Per-suite override — поле `Suite.timeout_sec` (механика покрыта тестом `test_timeout_respected_per_suite_override`).
* Механика: `communicate(timeout=...)`; на `TimeoutExpired` — завершение дерева (POSIX: `killpg(SIGTERM)` → grace → `killpg(SIGKILL)`; Windows: `taskkill /F /T /PID` + fallback `kill()`), сбор остаточного вывода, `returncode=None` (контракт ExecFn: None ⇒ TIMEOUT).
* Семантика: TIMEOUT — отдельный статус; **никогда не PASS**; не повреждет другие наборы (регресс-тест `test_timeout_status_not_pass_and_next_suite_runs`); в JSON: `status`, `reason`, `timeout_sec`, `duration_sec`, tails.
* Отсутствие «бесконтрольно работающих дочерних процессов» доказано проверкой гибели pid в тестах; решение завершает ДЕРЕВО, а не только родительский pytest.

## 4. B3 — Minimum expected pass count

### 4.1. Модель порогов

`Suite.min_expected_passed` — floor фактического числа passed:

* **выведение:** `floor = ceil(0.75 × baseline)`, baseline = принятая регрессия поставки 9e326b4 (3825 passed; независимое воспроизведение GLM-3 бит-в-бит; документированная таблица — `HE_P16_T0_REGRESSION_RUNNER_REPORT.md` §4.2). Целостность выведения закреплена регресс-тестом `test_registry_floors_match_documented_baseline` (сравнивает реестр с зашитой baseline-таблицей, sum=3825).
* **мотивация:** допуск штатного удаления до ~25% тестов; ловля массового skip / пустого набора / потери коллекции. Расширение наборов floor не ограничивает (больше — всегда PASS).
* **калибровка scripts_selftest:** 80 passed в первом принятом прогоне R1 → floor 60.
* **LEGACY (`candidate_legacy`):** floor=1 (состав легаси нестабилен; полный skip не может быть PASS); набор вне дефолтного regression, включается только `--include-legacy`, FAIL не маскируется.

### 4.2. Fail-closed гейты exit 0 (классификация `classify_suite_exit`)

| Ситуация | Статус | Обоснование |
|---|---|---|
| exit 0, passed ≥ floor, passed ≥ 1 | PASS | положительное доказательство |
| exit 0, passed = 0, skipped > 0 | **FAIL** (min_pass_violation) | полностью skipped набор не может быть PASS (задание B3 п.4) |
| exit 0, passed = 0 (пустой вывод счётчиков) | **FAIL** | пустой набор не может быть PASS (п.5) |
| exit 0, 0 < passed < floor | **FAIL** (min_pass_violation) | внутри-наборная потеря тестов |
| exit 0, summary не распознан / пустой stdout | **FAIL** | нет положительного доказательства — fail-closed |
| exit 5 («no tests collected») | **COLLECTION ERROR** | pytest: нет собранных тестов |
| exit 2 + маркер «errors collected during collection» | **COLLECTION ERROR** | pytest использует код 2 и для collection errors; различаем по выводу |
| exit 2 без маркера | **INTERRUPTED** | дочерний pytest прерван |
| exit 3/4, <0 (сигнал ОС), >5 (неизвестный) | **INFRASTRUCTURE ERROR** | не является результатом тестов |
| exit 1 | FAIL | тестовые отказы |
| rc=None (timeout runner'а) | TIMEOUT | B2 |

Счётчики parsed отдельно: passed / failed / skipped / errors / warnings / deselected (п.6 задания: «отдельно учитывать»).

### 4.3. Тесты B3

`test_fully_skipped_suite_cannot_pass`, `test_empty_suite_cannot_pass`, `test_floor_violation_detected`, `test_unparseable_summary_at_exit_zero_fails_closed` (включая пустой stdout и произвольный мусор), параметризованная матрица `test_classify_non_zero_and_special_exit_codes` (9 случаев) и `test_classify_exit_zero_gate` (6 случаев). Повреждённый/неполный JSON-результат дочернего процесса смоделирован как непарсируемый stdout при exit 0 → FAIL (парсер не потребляет child JSON; формат отчёта runner'а — собственный, стабильный).

## 5. B4 — Registry drift detection

* **Discovery:** обход дерева (без `.git`/кешей/venv/node_modules); тестовый корень = каталог, непосредственно содержащий `test_*.py`. Корень репозитория тоже учитывается (test_*.py в корне не остаётся незаметным — тест `test_drift_detects_root_level_test_file`).
* **Явные исключения** (поимённые, с причиной в коде и в отчёте): `reviev-inbox-f1-c03/**` (inbox-копии интегрированных поставок, T-0 §1.3); `candidate` — корневые test_*.py легаси-стека (сам `candidate/tests` зарегистрирован).
* **Сопоставление с покрытием REGISTRY:** корень покрыт, если он равен цели набора или лежит под ней (subtree). Отсутствующий зарегистрированный корень → MISSING (удалён/переименован). Новый непокрытый корень → NEW.
* **Fail-closed:** drift → **отказ запуска** (exit 3), ни один набор не исполняется (доказано spy-тестом `test_cli_drift_fail_closed_refuses_to_run`), JSON drift-отчёта всё равно пишется (`kind: registry_drift`). Состав регрессии runner'ом НИКОГДА не меняется автоматически (задание B4: ручная классификация владельцем).
* **`--allow-registry-drift`:** диагностический запуск при drift; итог всё равно не эквивалентен чистой полной регрессии: `summary.registry_drift` в JSON, `final_status="REGISTRY DRIFT"`, exit 3 (тест `test_cli_drift_allow_flag_runs_but_not_clean_pass`).
* **Просмотр:** `--list`/`--dry-run` показывают drift-секцию как предупреждение, exit 0 (режим просмотра; execution остаётся fail-closed).
* Покрытие тестами: новый корень, удалённый, переименованный (missing+new), legacy candidate, нерелевантный каталог, согласованный состояние, inbox-копия, корневой test_файл.
* **D-T0-4 закрыт также организационно:** набор `scripts_selftest` добавлен в REGISTRY (24-й набор; в дефолтном regression — 23); самотест runner'а теперь выполняется каждым полным прогоном.

## 6. B5 — JSON report location

* **Дефолт:** `Path(tempfile.gettempdir())/samsung_v4_regression_reports/regression_report_<UTC-метка>_pid<PID>.json` — **вне репозитория**: в рабочем дереве не создаётся мусора (регресс-тест `test_no_side_effects_in_repo_tree` + факт: `scripts/artifacts` не создан после официального прогона), повторные прогоны не перезаписывают друг друга (метка времени + PID), старые отчёты никогда не удаляются runner'ом.
* **`--json-out PATH`:** явный путь оператора; родительские каталоги создаются; **перезапись существующего файла требует `--overwrite-report`** (иначе exit 2 ДО запуска, файл пользователя не изменяется — тест `test_cli_json_out_existing_file_requires_overwrite`).
* **Отказ записи:** `REPORT ERROR` — `summary.report_error=true`, `final_status="REPORT ERROR"`, exit 4; реальный итог наборов не маскируется (консольная сводка печатается всегда); «нет ложного PASS при ошибке записи» доказано тестом `test_json_write_failure_yields_report_error_not_pass` (suite прошли → exit всё равно 4).
* Прежний дефолт `scripts/artifacts/regression_report.json` (v1) заменён — изменение CLI задокументировано (B5 требовал безопасную модель; совместимость `--json-out` сохранена).

## 7. B6 — Result semantics (таблица переходов)

**Статусы набора:** PASS / FAIL / TIMEOUT / SKIP / NOT RUN / COLLECTION ERROR / INFRASTRUCTURE ERROR / INTERRUPTED (закрытый словарь `SUITE_STATUSES`).

**Итоговые статусы runner'а:** PASS / FAIL / INTERRUPTED / REGISTRY DRIFT / REPORT ERROR / USAGE ERROR (argparse/конфигурация).

**Коды возврата:** 0 OK; 1 — любой провал уровня набора (FAIL/TIMEOUT/NOT RUN/COLL/INFRA/INTERRUPTED-child); 2 — конфигурация/аргументы/отказ перезаписи; 3 — REGISTRY DRIFT (fail-closed; в т.ч. после acknowledged-прогона); 4 — REPORT ERROR; 130 — Ctrl+C.

**Приоритет кодов:** INTERRUPTED(130) > REPORT ERROR(4) > REGISTRY DRIFT(3) > all_passed(0) > FAILURES(1) — закреплён тестом `test_report_exit_code_precedence`.

**Запреты (каждое — регресс-тест):** timeout ≠ PASS; interrupt ≠ PASS; drift ≠ PASS; отсутствие тестов ≠ PASS; ошибка записи не скрывает реальную ошибку; skipped ≠ passed; провал набора не маскируется ошибкой runner'а (статусы раздельны в JSON и сводке).

## 8. B7 — Determinism and report integrity

* `schema_version=2` (аддитивные поля; в докстринге — changelog; ключ v1-полей сохранён — регресс-тест `test_json_schema_v2_additive_vs_v1`); `sort_keys=True`; порядок results = порядок REGISTRY (тест `test_results_order_follows_registry_order`); два прогона → идентичный нормализованный JSON (`test_two_runs_produce_identical_normalized_json`).
* Некорректный subprocess output: `errors="replace"` + typed FAIL при непарсируемом summary при exit 0; фактический exit code всегда отражён в `results[].exit_code`.
* Ошибка runner'а vs ошибка набора различимы: USAGE/CONFIG (exit 2 до прогона) vs статусы наборов; INFRASTRUCTURE ERROR — код выхода самого pytest.
* **Исправлен дефект тестопригодности v1:** `execute_plan(..., stream=sys.stdout)` захватывал stdout в момент определения функции — подмена sys.stdout тестовыми фиксатурами не работала; в v2 stream=None разрешается в момент вызова. (Найдено самим R1-тестированием; задокументировано как побочное улучшение B7.)

## 9. Что осталось вне R1 (честно)

1. Windows не исполнялась (среда Linux): taskkill-ветка, консольная кодировка, `py -3.11` launcher — проверяются владельцем; 2 Windows-only теста готовы и будут выполнены на целевой среде.
2. Floor'ы выведены из baseline 9e326b4; после принятия R1-регрессии владельцем рекомендуется перекалибровка от новых baseline (включая scripts_selftest: текущий floor 60 от 80 passed).
3. Парсер остаётся best-effort по последней значимой строке (документировано); классификация по exit code — единственный источник статуса, счётчики — гейт PASS и диагностика.

## 10. Официальные прогоны (Phase C1)

| Прогон | Результат | Exit |
|---|---|---|
| Pre-hardening (v1, до изменений) | 22/22 PASS, 3825 passed + 36 skipped | 0 |
| **Официальный R1 (v2)** | **23/23 PASS (3825+80 passed, 36+2 skipped), 0 failed, TIMEOUT/COLL/INFRA/NOT RUN = 0, drift = 0, min_pass_violations = 0** | **0** |
| Self-тесты v2 | 80 passed, 2 skipped (Windows-only на Linux) | 0 |
| candidate (standalone) | 9 failed / 549 passed / 35 skipped | 1 |
| candidate (`--include-legacy`) | честный FAIL candidate_legacy в сводке runner'а | 1 |

Полный лог — `HE_P16_R1_REGRESSION_LOG.txt`; JSON — `HE_P16_R1_SHA256_MANIFEST.txt` (ссылки на файлы evidence вне репозитория).
