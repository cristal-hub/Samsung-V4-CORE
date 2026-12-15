# HE-P16 R1.1 — PROCESS TREE REPORT (Correction 2)

**Замечание аудита R1 №2:** в `_posix_kill_tree()` после SIGTERM используется `proc.wait()` — завершение родительского процесса само по себе не доказывает завершение всех потомков; процесс группы может продолжить работу после выхода родителя.

**Дата:** 2026-12-15. Режим: только исследование + правки разрешённого scope. Реальные subprocess — короткоживущие локальные процессы без доступа к брокеру/торговым операциям.

---

## 1. Корень дефекта (v2 → R1.1)

Поведение v2 (поставка R1, коммит 654796da):

```
_signal_group(SIGTERM)            # killpg по os.getpgid(proc.pid)
proc.wait(timeout=GRACE)          # ожидается ТОЛЬКО родитель!
...
_signal_group(SIGKILL)
proc.wait(timeout=REAP)           # опять только родитель
```

Два дефекта:
1. **Ожидание только родителя**: `proc.wait()` возвращает управление при завершении прямого потомка; внуки (потомки pytest, если бы pytest порождал процессы) остаются жить в группе. Родитель может завершиться РАНЬШЕ потомков — тогда v2 считал очистку выполненной, а группа продолжала работу.
2. **Гонка getpgid**: `os.getpgid(proc.pid)` у уже собранного (reaped) родителя бросает `ProcessLookupError` → v2 молча выходил, НЕ сигнализируя группу. Сценарий «родитель умер раньше потомка» ⇒ группа вообще не получала сигналов.

## 2. Реализация R1.1 (scripts/run_regression.py)

Новый контракт `_posix_kill_tree(proc, grace_sec=TREE_KILL_GRACE_SEC, final_sec=TREE_KILL_FINAL_SEC) -> Dict`:

| Элемент | Поведение |
|---|---|
| Начальный сигнал | SIGTERM **всей группе** (`os.killpg`); если pgid неопределим — последний рубеж `os.kill(proc.pid)` |
| Разрешение pgid | `_posix_resolve_pgid`: `os.getpgid(proc.pid)` → fallback `os.killpg(proc.pid, 0)` (работает и после смерти лидера, пока группа жива) → None |
| Ожидание | **ОГРАНИЧЕННОЕ ожидание исчезновения ВСЕЙ группы**: цикл опроса `_posix_group_alive(pgid)` (killpg(pgid, 0): ProcessLookupError ⇒ группа пуста; PermissionError ⇒ есть недоступный член — консервативно «жива») с одновременным сбором родителя (`proc.wait(0.05)`, чтобы zombie не держал группу). Лимит фазы TERM — `grace_sec` (дефолт 10с) |
| Эскалация | Если группа жива по истечении grace — SIGKILL **всей группе**, затем ограниченное ожидание `final_sec` (дефолт 5с) |
| Отсутствие группы | Родитель собран + pgid-проба не находит группу ⇒ немедленный no-op, `group_terminated=True`, **без исключений и без сигналов** |
| Повторный вызов | Идемпотентен: второй вызов после очистки — no-op (доказано тестом) |
| Не зависает | Обе фазы ограничены (10с + 5с дефолт); бесконечного ожидания нет |
| Безопасность runner'а | **Группа самого runner'а (`os.getpgrp()`) никогда не сигнализируется** — защита от случая, когда ребёнок остался в нашей группе |
| Честная граница | SIGKILL не может быть перехвачен, но процесс в uninterruptible sleep (state D, напр. блокирующий I/O на NFS) может формально существовать до завершения syscall'а. Если группа не подтверждена умершей в пределах лимитов, в `stderr_tail` отчёта попадает явное предупреждение (тест: fallback-сценарий) |

Возвратный dict: `{pgid, sigterm_group, sigkill_group, group_terminated, parent_reaped}` — используется `default_exec_fn` для проверки и предупреждения.

## 3. Windows-механика (отдельное исследование; НЕ перенос POSIX)

### 3.1 Исследование

| Факт | Следствие |
|---|---|
| На Windows нет process groups/sessions POSIX | `killpg` принципиально непереносим; «Не переносить POSIX-решение на Windows без проверки» — выполнено: реализован Windows-NATIVE механизм |
| `taskkill /F /T` перечисляет потомков по цепочке ParentProcessId через Toolhelp32-снимок | Дерево завершается принудительно; НО если прямой ребёнок уже завершился до вызова, `taskkill /PID <pid>` возвращает «процесс не найден», а потомки, чей ParentProcessId указывает на мёртвый pid, ЭТИМ вызовом не завершаются (сироты вне дерева обхода) |
| **Job Objects** — Windows-native kernel-механизм: `CreateJobObject` + `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` + `AssignProcessToJobObject`; `TerminateJobObject` атомарно завершает ВСЕХ членов задания ядром, включая потомков-сирот | Закрывает race taskkill; доступен через ctypes (stdlib-only, без новых зависимостей) |

### 3.2 Реализация

* `_windows_setup_job_object(proc)`: Job Object с `KILL_ON_JOB_CLOSE`, назначение `proc.handle`. Любая ошибка ctypes ⇒ None ⇒ **fallback на taskkill /F /T** (уровень R1 не ухудшается).
* `default_exec_fn` (Windows): ребёнок назначается заданию сразу после Popen; при timeout/прерывании — `TerminateJobObject` + bounded `proc.wait`; при нормальном завершении — `CloseHandle` (kill-on-close no-op: членов нет). Остаточный race «Popen→Assign» (микросекунды) документирован: потомок, порождённый ДО назначения, не входит в задание.
* `_kill_process_tree(proc, job_handle=None)`: POSIX → `_posix_kill_tree`; Windows → job-путь (гарантия) или taskkill-fallback (гарантии для сирот нет — честно `group_terminated=False` ⇒ предупреждение в evidence).
* **Ограничение честно зафиксировано:** на Linux Windows-путь НЕ исполнялся. Абсолютная гарантия очистки потомков на Windows подтверждается только владельцем (3 Windows-only теста добавлены: `test_c2_windows_job_object_timeout_kills_tree_with_grandchild`, `test_c2_windows_job_object_normal_completion_untouched`, `test_c2_windows_taskkill_fallback_when_job_unavailable`).

## 4. Обязательные тесты (задание §4) → реализация

Все — на РЕАЛЬНЫХ короткоживущих локальных subprocess (родитель+внук; pid-файлы для точных проверок; `/proc`-обход для отсутствия сирот; без доступа к брокеру):

| № | Сценарий | Тест | Результат |
|---|---|---|---|
| 1 | Родитель и потомок завершаются после SIGTERM | `test_c2_posix_parent_and_child_terminate_after_sigterm` | PASS; `sigkill_group=False` (эскалация не понадобилась), `group_terminated=True`, оба pid мертвы |
| 2 | Потомок игнорирует SIGTERM | `test_c2_posix_child_ignoring_sigterm_escalates_to_sigkill` | PASS; эскалация SIGKILL выполнена, группа умерла |
| 3 | Родитель завершается раньше потомка | `test_c2_posix_parent_exits_before_child_group_still_killed` | PASS — **регрессия дефекта v2**: родитель собран, внук жив ⇒ R1.1 завершает группу; v2 оставлял внука жить |
| 4 | Вся группа принудительно завершается | `test_c2_posix_whole_group_force_killed_via_default_exec_timeout` (timeout-путь default_exec_fn, внук SIG_IGN) | PASS; rc=None, elapsed<30s, оба pid мертвы, предупреждения нет |
| 5 | Группа уже отсутствует | `test_c2_posix_group_already_absent_is_safe_noop` | PASS; без исключений, сигналов нет (`sigterm_group=False`) |
| 6 | Повторный вызов cleanup | `test_c2_posix_repeated_cleanup_is_idempotent` | PASS; второй и третий вызовы — no-op |
| 7 | Отсутствие зависших тестовых процессов | `_assert_no_stray_processes` внутри тестов 1-4 (обход /proc по уникальной метке tmp-каталога) | PASS — ни одного живого процесса с меткой |

## 5. Критерий

**Выполнен:** после timeout или interrupt Runner не оставляет управляемые им тестовые subprocess работать бесконтрольными — завершение подтверждается исчезновением ВСЕЙ process group (POSIX, доказано на реальных деревьях процессов) / ядровым TerminateJobObject (Windows, механика реализована и подлежит owner-верификации — см. §3.2), а отсутствие абсолютной гарантии в конкретных ОС прямо описано (state D в POSIX; taskkill-сироты и race назначения задания в Windows) и попадает в evidence при невозможности подтверждения.
