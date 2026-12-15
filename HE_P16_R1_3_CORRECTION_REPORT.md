# HE-P16 R1.3 — CORRECTION REPORT (Windows process-tree termination hardening)

**Пакет:** HE_P16_R1_3. Дата: 2026-12-15. База: `main` @ `6e3c53956b3db3b2cad1c2a98c59a1c9966f2d73` (принятая поставка R1.2).
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY — соблюдён; git-операций записи нет (коммит/push/merge/rebase/reset не выполнялись; локальный клон синхронизирован только чтением через fetch + checkout новой локальной ветки `r1_3_baseline` на `origin/main`).
**Scope:** `scripts/run_regression.py`, `scripts/tests/test_run_regression.py`, документы R1.3 в корне. Production-код и защищённые файлы (28) не изменены (`HE_P16_R1_3_PROTECTED_SHA_REPORT.md`: 0 mismatch / 0 missing).

---

## 1. Архитектура (PHASE B)

### 1.1 Выбранная схема

1. **Единый WinAPI-адаптер (FIX-01)** — `_Kernel32Adapter` + таблица `_KERNEL32_PROTOTYPES` (ЕДИНСТВЕННОЕ место объявлений kernel32 в репозитории). argtypes/restype применяются ровно один раз при создании адаптера; DLL открывается ОДИН раз (`ctypes.WinDLL("kernel32", use_last_error=True)`, синглтон `_kernel32()`); HANDLE — `wintypes.HANDLE` (`c_void_p`, pointer-sized, x64-safe); GetLastError снимается немедленно после каждого вызова через инъекционный hook `_winapi_get_last_error()` (существует только на Windows — на POSIX hook возвращает 0 и подменяется тестами).
2. **Явный владелец HANDLE задания (FIX-02/FIX-05)** — `_WindowsJob` (dataclass): единственный владелец hjob, идемпотентный `close()` (ровно один фактический CloseHandle за жизнь), фиксация стадии отказа (`create`/`set_limits`/`assign`) с кодом WinAPI, автозакрытие при частичном отказе создания (без утечки). Владельцы остальных HANDLE: `proc.handle` — `subprocess.Popen` (адаптер только заимствует для Assign); handle снимка Toolhelp — локальный try/finally в `_windows_snapshot_process_table`; probe-handle — открывается/закрывается внутри одного вызова `_windows_probe_alive` (отказ CloseHandle учитывается счётчиком).
3. **Доказательное завершение (FIX-02)** — `_windows_kill_tree`: снимок дерева Toolhelp32 ДО завершения (`_windows_snapshot_descendant_pids`, BFS по ParentProcessId) → механизм 1: `TerminateJobObject` + ограниченный опрос `QueryInformationJobObject(JobObjectBasicAccountingInformation)` до `ActiveProcesses==0` → механизм 2 (fallback): `taskkill /F /T /PID` с полной фиксацией (rc, tails, timeout, ошибка запуска) → родитель `proc.kill()` + ограниченный сбор → доказательства: пер-PID проба `OpenProcess/GetExitCodeProcess` (ACCESS_DENIED консервативно «жив») + пост-замыкание по снимку (`_windows_live_tree_closure` — поздние потомки и сироты; Windows не пере-родительит). `group_terminated=True` ТОЛЬКО при `job_proof` (счётчик==0 И замыкание чисто) ИЛИ `probe_proof` (все пробы мертвы И замыкание чисто И механизмы снимка/пробы работали). Приоритет при противоречии: счётчик задания авторитетнее пер-PID пробы (проба после reap может захватить переиспользованный PID) — задокументировано, `pid_reuse_caveat=true` в диагностике.
4. **Fallback-контракт (FIX-03)** — taskkill выполняется ТОЛЬКО при недоступности/отказе Job-механизма (в этот момент родитель ещё жив: pid не переиспользуем — риск попадания taskkill в чужой процесс исключён); rc/stdout/stderr/timeout/ошибка запуска фиксируются в `diag["taskkill"]`; rc==0 НЕ является доказательством — только пер-PID-проба + замыкание дают право на `group_terminated=True`; при недоступности доказательств — честный `False` + предупреждение в stderr-хвост.
5. **Штатное завершение (§3.5)** — `_windows_terminate_job_leftovers`: после выхода дочернего pytest члены задания проверяются счётчиком; пережившие члены завершаются ЯВНО с диагностикой и предупреждением в stderr-хвост (никаких скрытых kill через KILL_ON_JOB_CLOSE); CloseHandle — явный, с диагностикой отказа.
6. **Гарантированный cleanup (FIX-05)** — `default_exec_fn`: `finally: job.close()` на ЛЮБОМ пути (timeout / Ctrl+C / неожиданный отказ / нормальный выход); закрытие идемпотентно; неожиданный отказ `communicate()` (не Timeout/Interrupt) больше не оставляет дерево и HANDLE без контроля — дерево завершается, исходное исключение пробрасывается (D-06).

### 1.2 Остаточный race «Popen → Assign» — решение

Закрыть race средствами stdlib невозможно (`CREATE_SUSPENDED` бесполезен: Popen не возвращает дескриптор главного потока для ResumeThread). Компенсация: немедленное назначение после Popen (окно — микросекунды) + **пост-замыкание по снимку** после завершения: любой живой процесс с `ParentProcessId` в множестве дерева (корень + captured) фиксируется как сбежавший → `group_terminated=False` + диагностика. Документировано в докстринге `_windows_setup_job_object` и в W04/W18-тестах.

### 1.3 Диагностика (additive)

diag `_windows_kill_tree` сохраняет 5 ключей R1.2 (`pgid`, `sigterm_group`, `sigkill_group`, `group_terminated`, `parent_reaped`) и добавляет: `platform`, `mechanism`, `pid_reuse_caveat`, `captured_pids`, `capture_error`, `taskkill{attempted,rc,timed_out,spawn_error,stdout_tail,stderr_tail}`, `probe{alive_pids,inconclusive,close_failures,error,live_descendants,closure_error}`, `job{hjob,assigned,stage,win32_error,error,closed,close_ok,close_error,terminate,terminate_error,active_count_after,active_query_error,active_confirmed}`. JSON-схема отчёта НЕ изменяется (schema v3; diag попадает в stderr-хвост, как в R1.2).

---

## 2. Сводная таблица: дефект → фактическое исправление → доказательство

| # | Дефект (BASELINE_AUDIT §5) | Фактическое исправление (R1.3) | Тестовое доказательство |
|---|---|---|---|
| D-01 | argtypes/restype отсутствовали; HANDLE усечён до c_int на x64 | `_KERNEL32_PROTOTYPES` (11 функций), `wintypes.HANDLE` для pointer-sized, применение до первого вызова, запрет c_int | C5: `test_c5_prototype_table_complete_and_pointer_sized`, `test_c5_adapter_applies_declarations_once_to_lib`; W00 (размеры ABI на Windows) |
| D-02 | use_last_error задан, код ошибки никогда не снимался | `_winapi_get_last_error()` снимается немедленно после каждого вызова; коды в diag стадий | C5: `test_c5_get_last_error_channel_recorded`; C7: сценарии с кодами 5/87 |
| D-03 | kernel32 переоткрывался в каждом вызове | синглтон `_kernel32()`; DLL открыта один раз | C5: `test_c5_kernel32_access_platform_contract`; W-прогоны владельца |
| D-04 | TerminateJobObject TRUE → `group_terminated=True` без подтверждения | ограниченный опрос ActiveProcesses==0; `job_proof`/`probe_proof` правила; противоречие — консервативно | C6: `test_c6_terminate_confirmed_via_accounting_poll`, `test_c6_terminate_true_but_members_alive_no_false_confirmation`; W06, W12 |
| D-05 | отказы Create/Set/Assign/Terminate/Close молча понижались до fallback | стадии + коды + сообщения в `_WindowsJob`; diag["job"] | C6: create/set_limits/assign/close-failure тесты; W10, W11, W15 |
| D-06 | неожиданный отказ communicate оставлял дерево+HANDLE без контроля | ветка `except BaseException`: kill дерева + `finally` close; исключение пробрасывается | C6: `test_c6_posix_communicate_failure_kills_tree_posix` |
| D-07 | KILL_ON_JOB_CLOSE тихо убивал переживших членов при штатном выходе | `_windows_terminate_job_leftovers`: явная проверка + явное завершение + предупреждение | C6 e2e; W01 (штатный выход без членов — без предупреждений) |
| D-08 | CloseHandle без проверки/идемпотентности | `_WindowsJob.close()`: идемпотентный владелец; отказ → close_ok/close_error | C6: `test_c6_close_handle_failure_recorded_not_swallowed`, `test_c6_setup_success_flow_and_single_close` (ровно один CloseHandle); W08 |
| D-09 | taskkill rc/stderr/timeout выбрасывались; rc=0 не проверялся как доказательство | `_windows_run_taskkill`: полная фиксация; доказательства — снимок+проба+замыкание | C7: `test_c7_taskkill_rc0_is_not_proof`, spawn_error/timeout тесты; W13, W14 |
| D-10 | сироты с умершим промежуточным звеном не подтверждаемы | BFS-снимок по parent-pid (не пере-родительится) + транзитивное пост-замыкание | C7: BFS/closure unit-тесты; W04, W18 (реальные Windows-сироты) |
| D-11 | повторный cleanup не защищён | идемпотентный владелец; повторные kill/close безопасны | C6: `test_c6_repeated_cleanup_is_safe_and_idempotent`; W08, W09 |
| D-12 | тестов объявлений/lifecycle/fallback не было | 24 новых POSIX-runnable теста (C5/C6/C7) + 19 реальных Windows W-тестов | полный список — PROCESS_TREE_TEST_MATRIX |

## 3. Изменённые файлы (точная статистика, задание §13)

| Файл | Было (baseline `6e3c539`) | Стало | Git diff |
|---|---|---|---|
| `scripts/run_regression.py` | 2058 строк, SHA `63975a10c03d7e456dd3994f2f14ef3708019e144ffe4dfbb29bd39f5c031143` | 2807 строк, SHA `844ec1be1d229c88499e5f78dd8d631333142b299e0de667ea8d686488dfbdeb` | +911 / −162 (см. `r1_3_git_diff.patch`, 2483 строки) |
| `scripts/tests/test_run_regression.py` | 2141 строк, 124 collected, SHA `afd17aee199dbcb87a7cdd36a313f7d09081033bbe1a2139084d4daae6a5dac1` | 3439 строк, 167 collected, SHA `ea6028b8b0891d22546d81c5b4aa06f0c0ab9a2878466201fee5d8df334bec44` | +1246 / −48 |

Полный diff: evidence-файл `r1_3_git_diff.patch` (2483 строки, приложен к поставке). SHA пересчитан ПОСЛЕ последней правки и подтверждён прогонами (обе полные регрессии выполнялись на финальных байтах).

### 3.1 Затронутые участки `scripts/run_regression.py` (функции/объекты)

| FIX | Изменено |
|---|---|
| докстринг модуля | история схемы: добавлен раздел R1.3 (schema v3 не изменяется); Ctrl+C-контракт Windows обновлён (Job Object + доказательства) |
| FIX-01 | НОВЫЕ: `_IS_WINDOWS`, `_winapi_get_last_error()`, `_winapi_format_error()`, структуры `_IO_COUNTERS`/`_JOBOBJECT_BASIC_LIMIT_INFORMATION`/`_JOBOBJECT_EXTENDED_LIMIT_INFORMATION`/`_JOBOBJECT_BASIC_ACCOUNTING_INFORMATION`/`_PROCESSENTRY32W`, таблица `_KERNEL32_PROTOTYPES` (11 функций), класс `_Kernel32Adapter`, синглтон `_kernel32()`; константы (`_TASKKILL_ARGV_BASE`, `_TASKKILL_TIMEOUT_SEC`, `_JOB_*`, `_PROCESS_QUERY_LIMITED_INFORMATION`, `_STILL_ACTIVE_EXIT_CODE`, `_TH32CS_SNAPPROCESS`, `_INVALID_HANDLE_VALUE`, `_WINAPI_ERROR_EXCEPTION`) |
| FIX-02 | ПЕРЕПИСАНЫ: `_windows_setup_job_object()` (→ `_WindowsJob`, явные стадии), `_windows_kill_tree()` (доказательное завершение); НОВЫЕ: `_WindowsJob`, `_windows_snapshot_process_table()`, `_windows_snapshot_descendant_pids()`, `_windows_live_tree_closure()`, `_windows_terminate_job_leftovers()`; `_kill_process_tree()` (диспетчер: `_IS_WINDOWS` + проброс grace_sec); УДАЛЕНЫ: `_windows_terminate_job()`, `_windows_close_job()` (заменены адаптером/владельцем) |
| FIX-03 | НОВЫЕ: `_windows_run_taskkill()` (полная фиксация), проба `_windows_probe_alive()`, замыкание `_windows_live_tree_closure()`, снимок потомков; contract: rc==0 не доказательство |
| FIX-05 | НОВЫЙ владелец `_WindowsJob.close()`; `default_exec_fn()` — `finally`-закрытие, явные leftovers, безопасный Ctrl+C (вторичный отказ не вытесняет KeyboardInterrupt), BaseException-ветка |
| FIX-06 | POSIX-функции НЕ изменены (`_posix_resolve_pgid`/`_posix_group_alive`/`_posix_kill_tree` — байт-в-байт); `_kill_process_tree` диспетчер эквивалентен старому на всех реальных платформах; `default_exec_fn` POSIX-путь сохранён (start_new_session, timeout/interrupt механика), добавлена только BaseException-ветка (D-06) |
| FIX-04 | REGISTRY: только КОММЕНТАРИЙ калибровки scripts_selftest обновлён (floor=119 и класс НЕ изменены — задание §8) |

### 3.2 Затронутые участки `scripts/tests/test_run_regression.py`

| Тип | Состав |
|---|---|
| НОВЫЕ C5 (5) | `test_c5_prototype_table_complete_and_pointer_sized`, `test_c5_adapter_applies_declarations_once_to_lib`, `test_c5_kernel32_access_platform_contract`, `test_c5_job_struct_layout_and_kill_on_job_close_flag`, `test_c5_get_last_error_channel_recorded` |
| НОВЫЕ C6 (10) | setup success/args/single-close; create-fail; set_limits-fail+close; assign-fail+fallback; terminate+accounting confirm; terminate-TRUE-but-alive (нет ложного подтверждения); close-failure; повторный cleanup; e2e timeout на двойнике; POSIX communicate-failure |
| НОВЫЕ C7 (9) | taskkill spawn-error; taskkill timeout; rc0-not-proof; tree-capture; snapshot-failure honest; BFS unit; closure unit; probe access-denied; probe close-failure |
| НОВЫЕ W (19) | W00..W18 — РЕАЛЬНЫЕ Windows integration tests (skipif не-nt, выполняются владельцем) |
| Хелперы | `_FakeApi`, `_FakeKernel32` (11 API-точек, запись вызовов, баланс HANDLE), `_StubFunc`/`_StubLib`, фикстура `fake_win_env`, `_spawn_sleeper`, `_win_tmp`/`_WIN_RUN_TAG` |
| Обновлены | докстринг модуля (блоки R1.3); комментарий калибровки floor (значение `SELFTEST_ACCEPTED_PASSED_LINUX=119` НЕ изменено) |
| Сохранены | ВСЕ 124 collected-теста R1.2 без изменений семантики (включая 3 Windows-only и Ctrl+C e2e) |

## 4. Совместимость контракта (FIX-07, проверено прогонами)

| Пункт | Результат |
|---|---|
| FIX-01 discovery (test_*.py + *_test.py) | без изменений; drift-проверка обоих прогонов: 24 корня, 0 uncovered |
| FIX-03 REPORT ERROR | логика не тронута; коды 4/3/130/1/0 — как в R1.2 |
| FIX-04 pass-floor | значения и классы НЕ изменены (119/PLATFORM_VARIABLE подтверждён --list); рост selftest 119→143 floor не нарушает |
| schema_version 3 | JSON обеих регрессий: schema_version=3, floor_class в плане |
| JSON / registry drift / timeout / exit codes | без изменений (23/23 PASS, exit 0 ×2) |
| защита отчётов / запрет удаления кешей | без изменений; `__pycache__`-артефакт собственного py_compile удалён (прецедент R1.2), кеш тестов не создавался (-p no:cacheprovider) |
| диагностические поля | additive только в stderr-хвост (не в JSON-схему) |

## 5. Python-совместимость

Проверено: Python 3.12.16 / pytest 9.0.2 (Linux, песочница) — базовая версия задания 3.11; прецедент принятых прогонов (факт фиксируется runner'ом в JSON: interpreter_note). Требования задания по 3.11: код совместим (используются только stdlib-конструкции, доступные в 3.11: ctypes/wintypes, dataclasses, subprocess; f-строки не введены, стиль %s сохранён). Проверка на реальном 3.11 — за владельцем (Windows-приёмка, checklist).
