# HE-P16 R1.4 — FINAL DELIVERY REPORT

**Пакет:** HE_P16_R1_4 — WINDOWS PROCESS LIFECYCLE ARCHITECTURE.
**Дата:** 2026-12-15. База: рабочее дерево поставки R1.3 (branch `r1_3_baseline` @ `6e3c53956b3db3b2cad1c2a98c59a1c9966f2d73`; заявленный в задании HEAD `8b946fea…` в репозитории отсутствует — см. PROTECTED_SHA_REPORT §3 / OI-2-R14).
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION — соблюдено. Торговые операции, стратегии, сигналы, пороги, фильтры, параметры НЕ затронуты. Git-запись не создавалась (commit/push/merge/pull/rebase/reset/force-push не выполнялись).

---

## 1. ИТОГОВЫЙ СТАТУС

## **PARTIAL — WINDOWS ACCEPTANCE NOT RUN**

Реализация завершена полностью (architectural contract §0.1–0.7), все доступные в среде поставки проверки пройдены (selftest 157/36/0 ×3; полные регрессии 23/23 PASS ×2 бит-в-бит; protected 28/28; 0 оставшихся процессов), однако реальная Windows-приёмка не проводилась: Windows в песочнице недоступна. По заданию §17 это ровно статус «PARTIAL — WINDOWS ACCEPTANCE NOT RUN»: реализация и доступные проверки завершены; Windows отсутствует; никакая платформенная приёмка не выдумана; подготовлен полный воспроизводимый пакет (чек-лист 14 шагов).

Не PASS, потому что «реальная Windows acceptance выполнена» — не выполнено. Не FAIL, потому что неустранённых дефектов/нарушений fail-closed/ложноположительных тестов/protected-нарушений не обнаружено. Не PARTIAL — OWNER DECISION REQUIRED, потому что архитектурных вопросов, которые нельзя решить самостоятельно, нет (выбор Variant A сделан и обоснован; открытые вопросы OI — приёмочные/опциональные).

## 2. Что было архитектурно неверно в R1.3 → как устранено (кратко)

1. **Spawn race «Popen → Assign»** (R1.3 считала неустранимой) — устранена: Job создаётся ДО spawn → `Popen(CREATE_SUSPENDED)` → подтверждённый Assign → Toolhelp-thread-snapshot → `ResumeThread` → только затем communicate. Код пользователя невозможен до подтверждённого включения в задание (W07/W08/W09).
2. **Отказы контроля при живом процессе** — fail-closed: отказ create/set → набор НЕ запускается (без процесса); отказ Assign/Resume/счётчик → terminate SUSPENDED (код никогда не исполнялся) + INFRASTRUCTURE ERROR (W10–W13).
3. **Ложное доказательство fallback (слепое пятно сирот)** — accounting-доказательство распространено на fallback при назначенном задании; для job=None введён `proof_blind_spot` (W24; C7/C8).
4. **Падение runner'а без JSON при неожиданном отказе communicate** — изоляция на уровне набора (rc 6, существующая классификация >5; W22).
5. **Статусы завершения не разделялись** — машина `_WindowsLifecycle` (10 стадий; TERMINATION_REQUESTED ≠ TerminateJobObject TRUE ≠ ActiveProcesses==0 ≠ JOB_CLOSED).
6. **Тавтологические тесты W09/W11** — матрица переписана W00–W30 (31 тест), все проверки фактические.
7. **Ложное предупреждение NO_LEFTOVERS на штатном пути** (latent R1.3) — исправлено (C8 success-flow вскрыл).

Полная карта — CORRECTION_REPORT; таблица рисков R-01…R-24 — BASELINE_AUDIT.

## 3. Состав поставки (ZIP: HE_P16_R1_4_WINDOWS_PROCESS_LIFECYCLE.zip)

Файлы лежат в КОРНЕ архива / по точным путям репозитория (без wrapper-каталогов):

**Исходники (2):** `scripts/run_regression.py` (3348 строк; SHA `a0cb3c88…`), `scripts/tests/test_run_regression.py` (4569 строк после owner correction; SHA-256 `40982031ad202f1f050df890166550ea9d8018c57de027ab6e15f9a89a24ff01`).

**Документы исходной поставки (14):** `HE_P16_R1_4_BASELINE_AUDIT.md`, `HE_P16_R1_4_ARCHITECTURE_DECISION.md`, `HE_P16_R1_4_WINDOWS_API_AUDIT.md`, `HE_P16_R1_4_CORRECTION_REPORT.md`, `HE_P16_R1_4_PROCESS_LIFECYCLE_MATRIX.md`, `HE_P16_R1_4_HANDLE_LIFECYCLE_REPORT.md`, `HE_P16_R1_4_WINDOWS_ACCEPTANCE_REPORT.md`, `HE_P16_R1_4_POSIX_REGRESSION_REPORT.md`, `HE_P16_R1_4_REGRESSION_LOG.txt`, `HE_P16_R1_4_PROTECTED_SHA_REPORT.md`, `HE_P16_R1_4_SELF_AUDIT.md`, `HE_P16_R1_4_FINAL_DELIVERY_REPORT.md` (настоящий), `HE_P16_R1_4_SHA256_MANIFEST.txt`, `HE_P16_R1_4_OPEN_ISSUES.md`.

**Вне ZIP (evidence в среде поставки):** `r1_4_git_diff.patch` (3243 строки; +2049/−457 — фактический diff обоих исходников относительно R1.3), JSON обеих регрессий (политика runner — вне репозитория; сводка — в REGRESSION_LOG).

Не включены: `.git`, `__pycache__`, `.pytest_cache`, старые версии исходников, документы прошлых поставок, временные копии. Владелец может распаковать архив поверх корня репозитория с сохранением путей.

## 4. Сводка проверок

| Проверка | Результат |
|---|---|
| Самотесты (Linux) — финальные | **157 passed, 36 skipped, 0 failed** (31 W-тест — честный SKIP не-nt + 5 прежних Windows-only) |
| Самотесты в составе регрессий ×2 | идентично 157/36/0 |
| Полная regression №1 / №2 (Linux) | 23/23 PASS, exit 0, final_status=PASS; счётчики бит-в-бит |
| Production passed | 3825 = бейслайн R1.2 (бит-в-бит), оба прогона |
| --list/--dry-run, floors | floors подтверждены; selftest floor 119 сохранён (PLATFORM_VARIABLE); exit 0 |
| Registry drift | clean (0 uncovered, 0 missing), оба прогона |
| Protected SHA (до/после) | 28/28 OK; 0 mismatch; 0 missing |
| Git scope | только 2 разрешённых исходника изменены; истории git не касались |
| Живые процессы после прогонов | 0 (ps-проверка) |
| Windows acceptance | **NOT RUN** (честно; чек-лист 14 шагов готов) |

## 5. Что делает владелец дальше (минимум)

1. Распаковать ZIP в корень репозитория (пути сохранены), выполнить чек-лист `HE_P16_R1_4_WINDOWS_ACCEPTANCE_REPORT.md` §3 (14 шагов), результаты внести в §4 того же отчёта.
2. При расхождениях — diag-поля runner'а (lifecycle/job/resume/termination_status/probe/proof_blind_spot) локализуют стадию отказа.
3. Опционально: перекалибровка floor selftest (OI-3-R14), HANDLE smoke (OI-4-R14).
4. Загрузить поставку в main (по прецеденту R1.2) — custody фиксируется актом загрузки.

## 6. Границы R1.4

F2/F3 не перепроектировались; Historical Engine не менялся; торговая семантика не затронута; защищённые этапы не тронуты (28/28); новых зависимостей нет (только stdlib); архитектурные изменения ограничены Windows process lifecycle `scripts/run_regression.py` и его тестами + задокументированная изоляция неожиданных исключений exec_fn (ARCHITECTURE_DECISION §7).


---

## 7. OWNER CORRECTION — W25 / W29 (2026-12-15)

После загрузки распакованной поставки владелец запросил прямое исправление двух некорректных Windows integration tests. В main выполнены отдельные correction commits:

- `ab28e524d7f548221d13e1af7c785f62533bdf24` — W25/W29 rewritten.
- `8f15de239205d79e46d6db7a06eb320a0a6d66b5` — W29 cleanup hardened.
- `8ee19364358981724e563a193d428b1ee44f5e62` — lifecycle matrix updated.
- `774aa7853e8360a9fba707df234a69adfa509d65` — owner correction note added.
- `00143c58c9f7028a53a3324d46c993b8061bbd55` — W25 made robust to Windows HANDLE value reuse.
- `e8bcc8bd5a6403b73ededce5bc1203d5e75a9c1c` — matrix wording clarified.
- `ed707164faab3746a2de3051d3cdb270ccccd16f` — correction note amended.

W25 now performs five sequential production `default_exec_fn` runs and tracks creation/closure of Job HANDLEs without assuming Windows allocates numerically unique handle values. W29 now follows Job creation → suspended process creation → Assign → Resume and verifies injected Job HANDLE close failure, accounting confirmation, process death, and real handle closure in cleanup.

Only `scripts/tests/test_run_regression.py` and R1.4 documentation were changed by these correction commits. `scripts/run_regression.py` and protected project files were not changed. Current test source SHA-256: `40982031ad202f1f050df890166550ea9d8018c57de027ab6e15f9a89a24ff01`.

**Verification boundary:** these edits have been statically reviewed, but neither Windows API acceptance nor full regression has been run after correction. The status remains **PARTIAL — WINDOWS ACCEPTANCE NOT RUN**. See `HE_P16_R1_4_OWNER_CORRECTION_NOTE.md`.
