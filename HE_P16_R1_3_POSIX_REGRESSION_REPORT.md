# HE-P16 R1.3 — POSIX REGRESSION REPORT (FIX-06)

**Дата:** 2026-12-15. База: `6e3c539…`. Требование задания §7: Linux/POSIX-реализация R1.2 не переписывается ради унификации с Windows; изменения — только при доказанном дефекте.

---

## 1. Что НЕ изменено в POSIX-реализации (проверка байт-в-байт)

| Функция | Статус |
|---|---|
| `_posix_resolve_pgid()` | НЕ изменена (докстринг и тело без правок — diff не содержит её строк) |
| `_posix_group_alive()` | НЕ изменена |
| `_posix_kill_tree()` | НЕ изменена (TERM группы → ограниченное ожидание → SIGKILL → ограниченное ожидание → диагностика; защита `os.getpgrp()`; idempotent no-op) |
| `classify_suite_exit()` | НЕ изменена |
| диспетчер `_kill_process_tree()` | эквивалентен старому: на всех реальных платформах та же ветка POSIX; изменён только механизм выбора ветки (`not _IS_WINDOWS` вместо `os.name == "posix"`) и добавлен проброс `grace_sec` (дефолт прежний) |
| `default_exec_fn()` POSIX-путь | `start_new_session=(os.name == "posix")`, communicate/timeout/KeyboardInterrupt-механика сохранены |

## 2. Единственное изменение, затрагивающее POSIX (доказанный дефект D-06)

**Дефект:** при НЕОЖИДАННОМ исключении `communicate()` (не TimeoutExpired, не KeyboardInterrupt — например OSError на пайпах) R1.2 оставлял живое дочернее дерево И (на Windows) job-handle без контроля; исключение улетало вверх, cleanup не выполнялся. Это дефект того же класса, что FIX-02 (процесс без контроля), — допустим к исправлению по §6 задания.

**Исправление:** ветка `except BaseException` в `default_exec_fn` — завершение дерева (платформенный `_kill_process_tree`) до проброса исходного исключения; вторичный отказ cleanup не вытесняет исходное исключение. На POSIX это `_posix_kill_tree` (неизменная механика).

**Доказательство:** `test_c6_posix_communicate_failure_kills_tree_posix` — реальный subprocess, точечная инъекция отказа communicate → дерево подтверждённо мертво (`_assert_pid_dead`), исключение проброшено (`pytest.raises(OSError)`).

## 3. Повторное выполнение POSIX-тестов R1.2 (задание §7)

| Проверка §7 | Результат |
|---|---|
| SIGTERM | `test_c2_posix_parent_and_child_terminate_after_sigterm` — PASS |
| ограниченное ожидание | `test_c2_posix_child_ignoring_sigterm_escalates_to_sigkill` (elapsed<15) — PASS; `test_c2_posix_whole_group_force_killed_via_default_exec_timeout` (elapsed<30) — PASS |
| SIGKILL | `test_posix_tree_kill_terminates_sleeper` — PASS |
| завершение всей process group | `test_c2_posix_whole_group_force_killed_via_default_exec_timeout`, `test_c2_posix_parent_exits_before_child_group_still_killed` — PASS |
| reap родителя | `diag["parent_reaped"]` во всех C2-сценариях — PASS |
| сбор stdout/stderr | `test_default_exec_fn_real_subprocess_completes/nonzero_exit` — PASS |
| повторный cleanup | `test_c2_posix_repeated_cleanup_is_idempotent` — PASS |
| диагностика неполного завершения | `test_c2_posix_group_probe_permission_error_is_conservative` — PASS |
| Ctrl+C e2e (реальный runner) | `test_real_subprocess_ctrl_c_end_to_end` — PASS (exit 130, INTERRUPTED, JSON, внук мёртв) |

Все существующие POSIX-тесты СОХРАНЕНЫ (0 удалений, 0 изменений семантики; diff тест-файла содержит только ДОБАВЛЕНИЯ C5/C6/C7/W + докстринг + комментарии).

## 4. Полные POSIX-прогоны (входит в общую регрессию, ×2)

23/23 PASS, exit 0 в обоих прогонах; production passed 3825 — бит-в-бит счётчик принятого R1.2-бейслайна (0 регрессий R1.2). Подробности и счётчики — `HE_P16_R1_3_REGRESSION_LOG.txt`; JSON — `r1_3_official.json`, `r1_3_confirmation.json`.

## 5. Вывод

POSIX-механика R1.2 сохранена без ухудшений (G8): 0 правок POSIX-функций, все POSIX-тесты R1.2 зелёные ×3 прогона, полная регрессия ×2 идентична базовому счётчику; единственное дополнение (D-06) закрывает доказанный дефект безопасности и проверено отдельным тестом.
