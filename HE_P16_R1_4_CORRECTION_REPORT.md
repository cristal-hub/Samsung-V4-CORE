# HE-P16 R1.4 — CORRECTION REPORT (полная архитектурная коррекция)

**Дата:** 2026-12-15. База: рабочее дерево поставки R1.3 (branch `r1_3_baseline` @ `6e3c539`; защищённые этапы не тронуты — 28/28). Режим READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY — торговая семантика не затронута; Git-запись не создавалась.

---

## 1. Что было архитектурно неверно в R1.3 (и исправлено)

| # | Дефект R1.3 | Доказательство дефекта | Решение R1.4 | Тест-доказательство |
|---|---|---|---|---|
| A-1 | **Spawn race «Popen → Assign»**: процесс мог исполнять пользовательский код до назначения в задание; R1.3 утверждала «средствами stdlib невозможно» | Docstring `_windows_setup_job_object` (строки 1425–1429); CORRECTION_REPORT R1.3 §1.2 | Последовательность: Job создаётся ДО spawn → `Popen(CREATE_SUSPENDED)` → подтверждённый Assign → Toolhelp-thread-snapshot → `OpenThread` → `ResumeThread` → только после этого communicate. Утверждение R1.3 опровергнуто (см. BASELINE_AUDIT §3.1) | W07/W08/W09 (реальные маркер-файлы); C8 (порядок Create→spawn→Assign→Resume на двойнике) |
| A-2 | Job создавался ПОСЛЕ старта процесса: отказ create/set при уже исполняющемся процессе | `_windows_setup_job_object(proc)` вызывался после Popen | `_windows_create_job_pre_spawn()`: отказ → набор НЕ запускается (rc 6 → существующая классификация INFRASTRUCTURE ERROR) | C8 create/set failure tests; W10/W11 |
| A-3 | Отказ Assign оставлял живой НЕконтролируемый процесс (fallback taskkill с «документированными слабыми гарантиями») | тест R1.3 W11: `hjob_broken`-заглушка | Отказ Assign/Resume → terminate SUSPENDED-процесса (код никогда не исполнялся) + закрытие задания + INFRA. Fallback для собственных наборов runner'а становится структурно недостижимым | C8 assign/open-thread/resume failures; W12/W13 |
| A-4 | `group_terminated=True` по probe-доказательству с **слепым пятном**: сирота с разорванной цепочкой ParentProcessId (промежуточное звено умерло до снимка) невидима → ложное подтверждение | Аудит R1.4 (R-24); сценарий W24 | (а) для job-контролируемых деревьев — accounting-доказательство (ActiveProcesses==0) теперь применяется и после taskkill-fallback; (б) для job=None — флаг `proof_blind_spot` + `unattributed_orphans` запрещают заявление доказательства | C8 fallback-accounting; C7 blind-spot; W24 (реальный сценарий rc==0 + живой процесс) |
| A-5 | Неожиданный отказ communicate ре-рейзился из `default_exec_fn` → падение ВСЕГО runner'а без JSON — противоречие собственному контракту «JSON всегда пишется / один отказ не блокирует прогон» | Аудит R1.4 (R-18); поведение `except BaseException: raise` | Исключение изолируется на уровне набора: дерево завершается, набор → INFRASTRUCTURE ERROR (rc 6), runner продолжает остальные наборы и пишет JSON; первичное исключение фиксируется в диагностике (`primary_exception`) | C6/C8 communicate-failure tests; W22 |
| A-6 | Ложное предупреждение на пути штатного завершения (NO_LEFTOVERS трактовался как «состояние членов зафиксировано») —latent R1.3-дефект, вскрыт новым e2e-тестом нормального завершения | C8 success-flow (упал на R1.4-коде первого кандидата) | Условие предупреждения: только при членах/завершении/отказе/неподтверждённости; NO_LEFTOVERS — штатное состояние | C8 success-flow; W01 |
| A-7 | Статусы завершения не разделялись (запрос ≠ возврат Terminate ≠ ActiveProcesses==0 ≠ CloseHandle) | Задание §4.2 | Машина `_WindowsLifecycle` (NOT_ATTEMPTED→…→TERMINATION_CONFIRMED/UNCONFIRMED→JOB_CLOSED; CLEANUP_FAILED отдельно); diag-поля `termination_status/termination_requested/accounting_confirmed/confirmation_wait_sec` | C6/C8; W02–W30 |
| A-8 | Тавтологические тесты: `assert diag["job"] is not None or True` (W09), `job.hjob_broken = True` без моделирования отказа (W11), `assert x in (True, False)` | Строки 3192/3265 старого файла | W-матрица переписана полностью (W00–W30, 31 тест); все asserts проверяют фактическое поведение (смерть потомков, отсутствие маркеров, статусы) | Новый W-блок; C8 |

## 2. Изменённые функции/места (точная карта)

### scripts/run_regression.py (2807 → 3348 строк; SHA `a0cb3c88…`)

| Функция/объект | Статус | Содержание изменения |
|---|---|---|
| Docstring модуля | дополнен | параграф R1.4 (архитектура suspended-спавна, статусы, fail-closed) |
| Константы | добавлены | `_TH32CS_SNAPTHREAD`, `_THREAD_SUSPEND_RESUME`, `_EXPECTED_SUSPEND_COUNT`, `_INFRA_FAIL_EXIT_CODE=6`, `_LC_*` (10 стадий), `_WIN_SPAWN_CREATIONFLAGS` |
| `_THREADENTRY32W` | НОВАЯ | структура Toolhelp-снимка потоков |
| `_KERNEL32_PROTOTYPES` | +4 | OpenThread, ResumeThread, Thread32FirstW, Thread32NextW |
| `_Kernel32Adapter` | +4 метода | `open_thread`, `resume_thread` ((DWORD)-1→None), `thread32_first`, `thread32_next` |
| `_WindowsLifecycle` | НОВАЯ | машина состояний (stage/failed_stage/cleanup_failed/events; describe() JSON-сериализуем) |
| `_WindowsJob` | сохранена | stage-значения переименованы (`created_pre_spawn`, `assigned_pre_resume`); инварианты владельца без изменений |
| `_windows_setup_job_object` | УДАЛЕНА | заменена на `_windows_create_job_pre_spawn` + `_windows_assign_suspended` (старый механизм не оставлен «половиной lifecycle») |
| `_windows_create_job_pre_spawn` | НОВАЯ | Job+Set ДО spawn; отказ → без запуска процесса |
| `_windows_assign_suspended` | НОВАЯ | назначение suspended-процесса до Resume; без самовольного закрытия (владелец — exec_fn) |
| `_windows_find_primary_thread_id` | НОВАЯ | TH32CS_SNAPTHREAD; ровно 1 поток у suspended-процесса; snapshot-handle закрывается ровно один раз |
| `_windows_resume_primary_process` | НОВАЯ | OpenThread→ResumeThread→CloseHandle; prev_count==1; thread-handle закрывается в finally ровно один раз |
| `_windows_terminate_suspended` | НОВАЯ | terminate ещё не запущенного процесса + bounded reap |
| `_windows_live_tree_closure` | изменена | возвращает также `unattributed_orphans` (3-значение) |
| `_windows_kill_tree` | изменена | статусы TERMINATION_*; accounting-подтверждение ПОСЛЕ taskkill при назначенном задании; `proof_blind_spot` для job=None; время подтверждения |
| `_windows_terminate_job_leftovers` | изменена | статусы + `confirmation_wait_sec`; NO_LEFTOVERS |
| `_reap_output` | изменена | OSError → best-effort (не маскирует первичную диагностику) |
| `_infra_fail_result` | НОВАЯ | fail-closed результат exec_fn (rc 6 + диагностика) |
| `_safe_kill_tree` | НОВАЯ | cleanup, устойчивый к исключениям (BaseException на каждом шаге не обрывает семантику; CLEANUP_FAILED фиксируется; первичное исключение сохраняется) |
| `default_exec_fn` | ПЕРЕПИСАНА | pre-spawn Job → CREATE_SUSPENDED → Assign → thread-snapshot → Resume → communicate; все пути исключений/timeout/Ctrl+C изолированы; finally-закрытие задания на любом пути |
| `_posix_*` (kill_tree/resolve_pgid/group_alive) | НЕ ИЗМЕНЕНЫ | POSIX-механика R1.2/R1.3 сохранена (FIX-06/§9) |

### scripts/tests/test_run_regression.py (3439 → 4490 строк; SHA `a725506a…`)

| Блок | Статус | Содержание |
|---|---|---|
| `_FakeKernel32` | расширен | двойники Thread-API (thread_table, OpenThread/ResumeThread/Thread32*/snapthread), флаги `fail_open_thread/fail_resume/resume_prev_count`, запись Popen в calls |
| `fake_win_env` | расширен | изъятие creationflags (POSIX-Popen), регистрация первичного потока spawned-pid, порядок вызовов для C8 |
| C5 | обновлён | 15 прототипов; ResumeThread→DWORD; THREADENTRY32W |
| C6 | переписан | новый API (create pre-spawn/assign); порядок Create→Popen→Assign; статусы; NO_LEFTOVERS-исправление |
| C7 | дополнен | замыкание → 3-значение; `test_c7_unattributed_orphan_blocks_fallback_proof` (НОВЫЙ) |
| **C8** | **НОВЫЙ (14 тестов)** | fail-closed до spawn (create/set), terminate suspended при отказах assign/open-thread/resume/счётчике, успешный полный порядок, поток-handle ровно один раз ×3 цикла, классификация rc 6, fallback-accounting, отсутствие ложных подтверждений без доказательств, изоляция communicate-отказа, машина статусов |
| **W-матрица** | **ПЕРЕПИСАНА (W00–W30, 31 тест)** | см. PROCESS_LIFECYCLE_MATRIX |

Контракты НЕ изменены: schema_version=3; discovery; REPORT ERROR; registry drift; pass floors (selftest floor=119 PLATFORM_VARIABLE сохранён — рост набора floor не ограничивает); exit-коды runner'а; JSON вне репозитория; защита отчётов/кешей; `--overwrite-report`.

## 3. Сводка проверок (Linux, фактическая среда)

| Проверка | Результат |
|---|---|
| Самотесты (после всех правок) | **157 passed, 36 skipped, 0 failed** (31 W-тест честно SKIP на Linux + 5 прежних Windows-only) |
| Полная regression №1 | 23/23 PASS, exit 0, final_status=PASS, drift clean |
| Полная regression №2 | 23/23 PASS, exit 0; счётчики бит-в-бит идентичны №1 |
| Production passed (обе) | 3825 = бейслайн R1.2 (бит-в-бит) |
| scripts_selftest (обе) | 157 passed, 36 skipped |
| Protected SHA до/после | 28/28; 0 mismatch; 0 missing (обе точки) |
| Живые процессы после прогонов | 0 |
| git scope | только 2 разрешённых исходника; истории git не касались |

Статус поставки и Windows-приёмка — FINAL_DELIVERY_REPORT; полный лог — REGRESSION_LOG.txt.
