# HE-P16 R1.4 — POSIX REGRESSION REPORT

**Дата:** 2026-12-15. Предмет: подтверждение, что Windows-коррекция R1.4 НЕ ухудшила POSIX-механику (задание §9): process group / TERM → bounded wait → KILL / reaping / timeout / Ctrl+C / неожиданные исключения / сбор stdout+stderr.

---

## 1. Принцип: POSIX-код не переписывался

Проверка построчно: `_posix_resolve_pgid`, `_posix_group_alive`, `_posix_kill_tree` (SIGTERM группы → ограниченное ожидание → SIGKILL группы → ограниченное ожидание; защита собственной группы; no-op при отсутствии группы; консервативная трактовка PermissionError) — **не изменены** относительно принятой поставки R1.3 (подтверждено diff `r1_4_git_diff.patch`: правки POSIX-функций отсутствуют).

Единственное изменение в ОБЩЕМ коде: изоляция неожиданных исключений в `default_exec_fn` (R1.4 §7): неожиданный отказ communicate больше не ре-рейзится наружу набора — набор получает INFRASTRUCTURE ERROR, дерево завершается, JSON пишется. Это изменение действует одинаково на обеих платформах, описано в ARCHITECTURE_DECISION §7.2 и покрыто собственными тестами; само поведение завершения группы (SIGTERM/killpg/reap) не тронуто.

## 2. POSIX-матрица R1.2/R1.3 — повторный прогон в составе R1.4

Все POSIX-тесты исполняются в самотестах (Linux, фактический прогон R1.4 — 157 passed / 36 skipped / 0 failed ×3 прогона: самотест + две полные регрессии):

| Контракт | Тесты (реальные процессы) | Статус |
|---|---|---|
| SIGTERM группе → исчезновение | test_c2_posix_parent_and_child_terminate_after_sigterm | PASS |
| Игнор SIGTERM → эскалация SIGKILL | test_c2_posix_child_ignoring_sigterm_escalates_to_sigkill | PASS |
| Смерть родителя → группа добивается (сироты) | test_c2_posix_parent_exits_before_child_group_still_killed | PASS |
| Принудительное завершение группы через default_exec timeout | test_c2_posix_whole_group_force_killed_via_default_exec_timeout | PASS |
| Отсутствие группы — безопасный no-op | test_c2_posix_group_already_absent_is_safe_noop | PASS |
| Повторный cleanup — идемпотентен | test_c2_posix_repeated_cleanup_is_idempotent | PASS |
| PermissionError — консервативно «жива» | test_c2_posix_group_probe_permission_error_is_conservative | PASS |
| Дочерний в собственной сессии (Ctrl+C терминала не доставляется) | test_posix_child_runs_in_own_session | PASS |
| Реальное завершение спящего дерева (taskkill-независимый путь POSIX) | test_posix_tree_kill_terminates_sleeper | PASS |
| Timeout реального subprocess | test_default_exec_fn_timeout_kills_hung_child | PASS |
| Ctrl+C end-to-end (НАСТОЯЩИЙ runner-потомок, SIGINT: статус INTERRUPTED, exit 130, JSON, гибель pytest-внука) | test_real_subprocess_ctrl_c_end_to_end | PASS |
| Неожиданный отказ communicate — изоляция (R1.4 §7) | test_c6_posix_communicate_failure_kills_tree_posix | PASS (обновлён под изоляцию) |
| Сбор stdout/stderr, полные наборы floors, drift, REPORT ERROR, JSON — вся остальная матрица | 157 passed всего | PASS |

## 3. Полные регрессии (POSIX-среда, Linux)

* Прогон №1: 23/23 PASS, exit 0, final_status=PASS; production 3825 (= бейслайн R1.2 бит-в-бит).
* Прогон №2: 23/23 PASS, exit 0; счётчики всех наборов бит-в-бит идентичны №1.
* Registry drift: clean в обоих прогонах (discovery обоих шаблонов не затронут).
* Защита кешей/отчётов: существующие `__pycache__/.pytest_cache` не удалялись/не изменялись; JSON-отчёты — вне репозитория.

## 4. Вывод

POSIX-механика завершения групп, reaping, timeout, Ctrl+C, сбор вывода — БЕЗ РЕГРЕССИИ (все тесты зелёные в трёх прогонах). Изменение изоляции исключений — общий, задокументированный контракт усиления fail-closed (набор не может уронить runner); собственно POSIX-поведение завершения не менялось и не требует отдельного технического обоснования сверх приведённого в ARCHITECTURE_DECISION §7.
