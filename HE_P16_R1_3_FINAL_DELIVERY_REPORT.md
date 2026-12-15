# HE-P16 R1.3 — FINAL DELIVERY REPORT

**Пакет:** HE_P16_R1_3 — WINDOWS PROCESS TREE TERMINATION HARDENING.
**Дата:** 2026-12-15. База: `main` @ `6e3c53956b3db3b2cad1c2a98c59a1c9966f2d73` (принятая поставка R1.2, загружена владельцем в main).
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION — соблюдено. Торговые операции, стратегии, сигналы, пороги, фильтры, параметры НЕ затронуты. Git-запись не создавалась (commit/push/merge/rebase/reset/force-push не выполнялись).

---

## 1. ИТОГОВЫЙ СТАТУС

## **PARTIAL — WINDOWS ACCEPTANCE NOT RUN**

Исходники исправлены и все Linux-проверки пройдены (143 passed selftest ×3; полная регрессия 23/23 PASS exit 0 ×2; protected 28/28; gейты G1–G4, G6–G14 — PASS/PARTIAL по коду и тестам), однако реальная Windows-приёмка не проводилась: Windows в песочнице поставки недоступна. По заданию §15 это ровно статус «PARTIAL — WINDOWS ACCEPTANCE NOT RUN»: G5 и полноценная Windows-приёмка — NOT RUN; никакие Linux/mock результаты не заявлены платформенной приёмкой.

Обоснование выбора статуса (а не PASS/FAIL):
* PASS требует «все применимые технические и платформенные проверки, включая реальную Windows acceptance» — последняя NOT RUN;
* FAIL требует дефекта (неподтверждённое завершение/ложный статус/регрессия) — таких не найдено: все POSIX-контракты зелёные ×3, полная регрессия ×2 бит-в-бит базовым счётчикам R1.2, protected 28/28;
* PARTIAL — OWNER DECISION REQUIRED не выбран: открытые вопросы (OI-3-R13 перекалибровка floor) опциональны и не блокируют техническую корректность реализации.

## 2. Поставленные исправления (FIX-01..FIX-07 — сводка)

| FIX | Содержание | Доказательства |
|---|---|---|
| FIX-01 | Единый WinAPI-адаптер: 11 прототипов kernel32 (argtypes/restype до первого вызова), pointer-sized HANDLE, GetLastError-канал, синглтон DLL, коды ошибок в диагностике стадий | C5 ×5 тестов; WINDOWS_API_AUDIT; diff |
| FIX-02 | Job Object lifecycle: явные стадии create/set_limits/assign, `_WindowsJob`-владелец, Terminate+подтверждение ActiveProcesses==0, замыкание по снимку (сироты/поздние потомки), штатное завершение с явными leftovers | C6 ×10; W02–W09/W17 владельцем |
| FIX-03 | Fallback-контракт: полная фиксация taskkill (rc/tails/timeout/spawn_error), rc==0 НЕ доказательство, доказательства — снимок+проба+замыкание; честный False при недоступности доказательств | C7 ×9; W10–W14/W18 владельцем |
| FIX-04 | Матрица W00–W18: 19 РЕАЛЬНЫХ Windows integration tests (skipif не-nt) + уникальные идентификаторы запусков + Windows-native проверка живости | PROCESS_TREE_TEST_MATRIX |
| FIX-05 | HANDLE-гигиена: реестр владения, идемпотентное close, автозакрытие при частичных отказах, счётчики открытых/закрытых в тестах, протокол реального замера | HANDLE_LIFECYCLE_REPORT; C6/C7 balance |
| FIX-06 | POSIX без ухудшений: функции не тронуты; закрыт доказанный дефект D-06 (утечка дерева при неожиданном отказе communicate) | POSIX_REGRESSION_REPORT; test_c6_posix_communicate_failure… |
| FIX-07 | Контракт runner'а сохранён: discovery/REPORT ERROR/floors/schema v3/drift/timeout/Ctrl+C/exit codes/защита отчётов/кешей — без изменений (floors НЕ изменены) | прогоны ×2; --list; diff |

## 3. Состав поставки (корень репозитория)

**Документы (13):** `HE_P16_R1_3_BASELINE_AUDIT.md`, `HE_P16_R1_3_WINDOWS_API_AUDIT.md`, `HE_P16_R1_3_CORRECTION_REPORT.md`, `HE_P16_R1_3_PROCESS_TREE_TEST_MATRIX.md`, `HE_P16_R1_3_HANDLE_LIFECYCLE_REPORT.md`, `HE_P16_R1_3_WINDOWS_ACCEPTANCE_REPORT.md`, `HE_P16_R1_3_POSIX_REGRESSION_REPORT.md`, `HE_P16_R1_3_REGRESSION_LOG.txt`, `HE_P16_R1_3_PROTECTED_SHA_REPORT.md`, `HE_P16_R1_3_SELF_AUDIT.md`, `HE_P16_R1_3_FINAL_DELIVERY_REPORT.md` (настоящий), `HE_P16_R1_3_SHA256_MANIFEST.txt`, `HE_P16_R1_3_OPEN_ISSUES.md`.

**Исходники (2):** `scripts/run_regression.py` (2807 строк; SHA `844ec1be…`), `scripts/tests/test_run_regression.py` (3439 строк; SHA `ea6028b8…`).

**Evidence:** `r1_3_git_diff.patch` (2483 строки) — прилагается к поставке (вне репозитория, копия в архиве поставки); JSON обеих полных регрессий — вне репозитория по политике runner (console-выводы — in-repo в REGRESSION_LOG).

Обёрток-каталогов нет; альтернативных копий runner нет; удалений существующих файлов нет.

## 4. Сводка проверок

| Проверка | Результат |
|---|---|
| Самотесты (Linux) ×3 | 143 passed, 24 skipped, 0 failed — идентично |
| Полная regression №1 / №2 (Linux) | 23/23 PASS, exit 0; счётчики бит-в-бит; production 3825 = R1.2-бейслайн |
| --list / --dry-run | 24 корня / 23 выбрано / 1 SKIP; floors подтверждены; exit 0 |
| Registry drift | 0 uncovered, 0 missing (обе регрессии без drift) |
| Protected SHA (до/после) | 28/28 OK; 0 mismatch; 0 missing |
| Git scope | только 2 разрешённых исходника; документы R1.3 untracked; истории git не касались |
| Windows acceptance | **NOT RUN** (честно; чек-лист готов) |
| Живые процессы после прогонов | 0 (проверка ps) |

## 5. Что делает владелец дальше (минимум)

1. Выполнить чек-лист Windows-приёмки (11 шагов) — `HE_P16_R1_3_WINDOWS_ACCEPTANCE_REPORT.md` §3; результаты вписать в §5 того же отчёта.
2. При расхождениях — диагностика уже в runner'е (diag stages/probe/job) ускорит коррекцию.
3. Опционально: перекалибровка floor selftest по §7 политики (OI-3-R13).
4. Загрузить поставку в main (по прецеденту R1.2) — custody этой поставки фиксируется актом загрузки.

## 6. Границы R1.3

F2/F3 не перепроектировались; Historical Engine не менялся; торговая семантика не затронута; защищённые этапы не тронуты (28/28); новых зависимостей нет (только stdlib); архитектурные изменения ограничены Windows process-tree lifecycle `scripts/run_regression.py` и его тестами.
