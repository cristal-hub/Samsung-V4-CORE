# HE-P16 R1.3 — PROCESS TREE TEST MATRIX (FIX-04, задание §5)

**Дата:** 2026-12-15. База: `6e3c539…`. Среда исполнения POSIX-части: Linux (песочница), Python 3.12.16, pytest 9.0.2.
**Среда исполнения W-части:** Windows 10/11 x64 + Python 3.11 — **владелец** (песочница поставки — Linux; Windows недоступна: статус NOT RUN, см. WINDOWS_ACCEPTANCE_REPORT).

Принципы матрицы:
* POSIX-runnable блоки C5/C6/C7 проверяют оркестрацию через контролируемый двойник kernel32 на РЕАЛЬНЫХ subprocess-деревьях — двойник фиксирует передачу аргументов, сценарии отказов и баланс HANDLE, но НЕ выдаётся за платформенную приёмку (задание §0.11);
* блок W — РЕАЛЬНЫЕ Windows integration tests (`skipif(os.name != "nt")`); на Linux честно SKIPPED (24-й skip в счётчике самотестов = 19 новых W + 5 прежних);
* каждый тест использует уникальный идентификатор запуска (`_WIN_RUN_TAG = r1_3_wmatrix_<pid>`); посторонние процессы не затрагиваются; проверка живости — Windows-native `OpenProcess/GetExitCodeProcess` (`_windows_pid_alive`), PID повторного использования исключается проверкой exit-code, а не только отсутствием в списке.

---

## 1. Обязательная Windows-матрица задания §5 → реализация

| ID | Сценарий | Ожидаемый результат (задание) | Реализация (test) | Статус в песочнице | Чего ждёт владелец на Windows |
|---|---|---|---|---|---|
| W01 | Простой дочерний процесс | Корректное завершение | `test_w01_simple_child_normal_completion` | SKIP (Linux) | rc=0; без предупреждений; job закрыт |
| W02 | Родитель + один потомок | Завершены оба | `test_w02_parent_plus_child_timeout_both_dead` | SKIP | rc None; оба pid мертвы (OpenProcess-проба); предупреждений нет |
| W03 | Родитель + потомок + внук | Завершены все | `test_w03_parent_child_grandchild_all_dead` | SKIP | все 3 pid мертвы; mechanism=job_object |
| W04 | Потомок переживает родителя | Потомок не остаётся жив | `test_w04_grandchild_survives_parent_death` | SKIP | сирота в captured_pids; мёртв после cleanup; group_terminated=True |
| W05 | Несколько параллельных потомков | Все завершены | `test_w05_parallel_children_all_dead` | SKIP | parent + 3 потомка мертвы |
| W06 | Timeout pytest-процесса | Всё дерево завершено | `test_w06_timeout_diag_confirmed_job_mechanism` | SKIP | diag: mechanism=job_object, active_confirmed=True, captured≥1, parent_reaped=True |
| W07 | Ctrl+C | Дерево завершено, runner прерывается корректно | `test_w07_ctrl_c_interrupts_runner_and_tree` | SKIP | CTRL_BREAK группе → exit 130 или честная классификация (1); потомок мёртв; JSON записан |
| W08 | Повторный cleanup | Нет аварии и утечки HANDLE | `test_w08_repeated_cleanup_no_handle_leak` | SKIP | оба diag group_terminated=True; второй CloseHandle не выполняется (идемпотентность) |
| W09 | Процесс завершился до cleanup | Безопасная обработка | `test_w09_process_exited_before_cleanup` | SKIP | без исключений; group_terminated=True |
| W10 | Job Object недоступен | Честный fallback | `test_w10_job_unavailable_honest_fallback` | SKIP | fallback завершает дерево; при недоступности доказательств — явное предупреждение |
| W11 | AssignProcessToJobObject отказал | Ошибка диагностируется | `test_w11_assign_refused_diagnosed_and_fallback` | SKIP | стадия assign + код ошибки в diag["job"]; fallback работает |
| W12 | TerminateJobObject отказал | Нет ложного PASS | `test_w12_terminate_refused_no_false_pass` | SKIP | mechanism=taskkill_fallback; terminate_error=5; подтверждение только по пробам |
| W13 | taskkill отсутствует | Ошибка диагностируется | `test_w13_taskkill_missing_diagnosed` + C7-оркестрация | SKIP | spawn_error зафиксирован; runner не падает |
| W14 | taskkill timeout | Ошибка диагностируется | `test_w14_taskkill_timeout_diagnosed` + C7-оркестрация | SKIP | timed_out=True, rc=None; статус честный |
| W15 | Ошибка CloseHandle | Диагностика сохраняется | `test_w15_close_handle_error_preserved_in_diagnostics` + C6 | SKIP | err=6; close_ok=False; сообщение не потеряно |
| W16 | Два независимых запуска | Нет взаимного воздействия | `test_w16_two_independent_runs_no_cross_impact` | SKIP | A завершён и подтверждён ДО старта B; B не затронут |
| W17 | Дочерний с собственным subprocess | Проверяется всё дерево | `test_w17_child_with_own_subprocess_full_tree` | SKIP | captured содержит потомка; всё дерево мертво |
| W18 | Частичное завершение | Нет ложного подтверждения | `test_w18_partial_termination_no_false_confirmation` | SKIP | сирота жив после taskkill по мёртвому родителю → group_terminated=False; потомок в probe.alive_pids |

**Примечание W07:** консольная механика CTRL_BREAK/Ctrl+C на Windows зависит от среды (консоль, группы процессов); тест помечает environment-ограничения честным skip с причиной и НЕ подменяет их mock'ом. Финальная приёмка W07 — чек-лист владельца (WINDOWS_ACCEPTANCE_REPORT §3, пункт 8).

## 2. Фиксируемые поля каждого W-теста (задание §5)

Каждый W-тест фиксирует внутри asserts: PID родителя (pid-файл), PID потомков/внуков (pid-файлы), время запуска/завершения (неявно через timeout-контракты и `duration`), способ завершения (diag["mechanism"]/job-стадии), результат проверки существования процессов (`_windows_pid_alive` → OpenProcess/GetExitCodeProcess), cleanup-диагностику (diag: captured_pids/probe/taskkill/job) и итоговый статус. Для W06/W08/W09/W17/W18 diag доступен напрямую (вызов `_kill_process_tree`); для default_exec_fn-сценариев — через отсутствие/наличие `[RUNNER WARNING]` в stderr-хвосте. Полные diag-JSON по желанию владельца можно получить, запустив W-тесты с `-s` (диагностика в предупреждениях) — JSON-схема runner'а при этом не меняется.

## 3. POSIX-runnable доказательства (выполнены в песочнице: 143 passed)

### 3.1 C5 — объявления WinAPI (FIX-01), Linux-runnable

| Тест | Что доказывает |
|---|---|
| `test_c5_prototype_table_complete_and_pointer_sized` | 11 прототипов; restype HANDLE-возвратов — wintypes.HANDLE (c_void_p), НЕ c_int/c_uint; pointer-sized |
| `test_c5_adapter_applies_declarations_once_to_lib` | argtypes/restype применяются к библиотеке ровно один раз; declared == таблица |
| `test_c5_kernel32_access_platform_contract` | POSIX: _kernel32()==None (честно); Windows: синглтон кешируется |
| `test_c5_job_struct_layout_and_kill_on_job_close_flag` | поля структур по WinAPI; SetInformationJobObject получает infoclass=9 и LimitFlags=0x2000 |
| `test_c5_get_last_error_channel_recorded` | отказ CreateJobObjectW → код 87 доходит до стадии create (канал не мёртв) |

### 3.2 C6 — Job Object lifecycle (FIX-02/FIX-05), реальный subprocess + двойник

| Тест | Что доказывает |
|---|---|
| `test_c6_setup_success_flow_and_single_close` | точные аргументы Assign (hjob, proc.handle); HANDLE > 2^31 без усечения; ровно один CloseHandle |
| `test_c6_create_failure_diagnosed_no_handle_leak` | стадия create + win32_error; fallback без ложного job-статуса |
| `test_c6_set_limits_failure_closes_handle_immediately` | автозакрытие при частичном отказе — без утечки |
| `test_c6_assign_failure_closes_handle_and_falls_back` | назначение не подтверждено → stage=assign → документированный fallback |
| `test_c6_terminate_confirmed_via_accounting_poll` | Terminate + опрос ActiveProcesses 3→1→0 → подтверждение; HANDLE-баланс 0 |
| `test_c6_terminate_true_but_members_alive_no_false_confirmation` | TRUE + счётчик застрял + живой процесс → БЕЗ ложного group_terminated |
| `test_c6_close_handle_failure_recorded_not_swallowed` | отказ CloseHandle: close_ok=False, код сохранён, без двойного закрытия |
| `test_c6_repeated_cleanup_is_safe_and_idempotent` | повторные kill/close безопасны; CloseHandle ровно один |
| `test_c6_default_exec_fn_timeout_fake_windows_end_to_end` | e2e timeout: rc None, доказательства собраны, без предупреждений, баланс HANDLE |
| `test_c6_posix_communicate_failure_kills_tree_posix` | D-06: отказ communicate → дерево убито, исключение пробрасывается (реальный POSIX) |

### 3.3 C7 — fallback-контракт (FIX-03), реальный subprocess + двойник

| Тест | Что доказывает |
|---|---|
| `test_c7_taskkill_missing_spawn_error_diagnosed` | отсутствие taskkill → spawn_error (реальный FileNotFoundError), runner не падает |
| `test_c7_taskkill_timeout_diagnosed` | timeout taskkill ограничен, timed_out=True, rc=None |
| `test_c7_taskkill_rc0_is_not_proof` | **rc==0 + живой процесс по пробе → group_terminated=False** (ключевой контракт) |
| `test_c7_tree_capture_in_diagnostics` | captured_pids = [потомок, внук]; состав дерева зафиксирован до завершения |
| `test_c7_snapshot_machinery_failure_is_honest` | отказ снимка → capture/closure_error; подтверждение НЕ заявляется даже при Terminate=TRUE |
| `test_c7_descendant_snapshot_bfs_unit` | BFS: прямые дети/внуки/сироты; посторонние не захватываются |
| `test_c7_live_closure_unit_transitive_orphans` | замыкание: поздние потомки и сироты (родитель мёртв) — транзитивно |
| `test_c7_probe_conservative_access_denied` | ACCESS_DENIED → консервативно «жив»; каждый probe-handle закрыт |
| `test_c7_probe_close_failure_counted` | отказ CloseHandle пробы → close_failures=1 (не исчезает) |

## 4. Итог счётчиков

| Прогон (Linux) | collected | passed | skipped | failed |
|---|---|---|---|---|
| №1 | 167 | 143 | 24 | 0 |
| №2 | 167 | 143 | 24 | 0 |
| №3 | 167 | 143 | 24 | 0 |

skip-состав (24): 19 новых W-тестов (Windows-only, FIX-04) + 5 прежних Windows-only R1/R1.2-эры (2 R1 + 3 R1.2 Job/taskkill). passed-состав (143): наследие R1.2 = 119 passed (R1-матрица + блоки C1–C4, сохранены бит-в-бит — счётчик наследия идентичен принятому прогону R1.2) + новые R1.3: C5 (5) + C6 (10) + C7 (9) = 24.

**Windows-статус матрицы: NOT RUN** — W-блок выполняется владельцем; никакие Linux/mock результаты его не заменяют (задание §10.1/§14 G5).
