# HE-P16 R1.4 — PROCESS LIFECYCLE MATRIX (W00–W30)

**Дата:** 2026-12-15. Каждая строка новой матрицы: уникальный ID, проверяемый контракт, реальный сценарий (реальные процессы Windows), ожидаемый результат, доказательство отсутствия оставшихся процессов (OpenProcess/GetExitCodeProcess + Toolhelp32-замыкание + pid-файлы/реестр `_W_PID_REGISTRY`), очистка стенда. Среда выполнения: Windows 10/11 x64 + Python 3.11 (владелец); в среде поставки (Linux) — честный SKIP.

---

## 1. Аудит старой матрицы W00–W18 (R1.3) — что исправлено

| Старый тест | Дефект (задание §8.1) | Судьба в R1.4 |
|---|---|---|
| W09 | `assert diag["job"] is not None or True` — всегда истинно | W09 переписан: назначение ДО Resume подтверждается отсутствием маркера кода + статусом `assigned_pre_resume` |
| W11 | `job.hjob_broken = True` — отказ Assign НЕ моделировался; asserts-тавтологии (`in (True, False)`) | W12 (новая нумерация): РЕАЛЬНЫЙ отказ через инъекцию на границе адаптера + проверка «код никогда не исполнялся» |
| W06 | Проверял только diag timeout, не сценарий «потомок сразу после старта» | W06 переписан: немедленный потомок — член задания, мёртв |
| W07 | Проверял Ctrl+C, а в новой матрице W07 — «потомок до назначения» | Ctrl+C перенесён в W20; W07 — suspended-контракт |
| W04/W17/W18 | Содержательны, но без статусов/времени подтверждения | Сохранены и усилены (termination_status, accounting, nested/breakaway-семантика) |
| W00–W18 | Нет suspended-семантики, breakaway, вложенных заданий, повторного Ctrl+C, отказа communicate, параллельных runner'ов, отсутствия сирот после серии | Матрица расширена до W00–W30 |

## 2. Минимальная обязательная матрица (задание §8) — реализация

| ID | Сценарий | Контракт | Ожидаемый результат | Доказательство/очистка |
|---|---|---|---|---|
| W00 | ABI структур | sizeof соответствуют WinAPI (incl. THREADENTRY32W=28) | все sizeof совпадают | assert; skip не-nt |
| W01 | Простой процесс | suspended-спавн → Assign → Resume → штатный выход | rc 0; без предупреждений/INFRA | communicate-вывод; job закрыт |
| W02 | Родитель + один потомок (timeout) | оба мертвы; TERMINATION_CONFIRMED | rc None; оба pid мертвы | OpenProcess-проба + accounting; реестр pids |
| W03 | Родитель + потомок + внук | все три члены задания; все мертвы | rc None; 3 pid мертвы | пробы; captured-снимок |
| W04 | Родитель умер, потомок жив | leftovers-механизм завершает сироту | group_terminated=True; статус CONFIRMED | captured-снимок + проба; страховка taskkill |
| W05 | Несколько параллельных потомков | все мертвы | rc None; 4 pid мертвы | пробы |
| W06 | Потомок создаётся сразу после старта родителя | немедленный потомок — член задания | оба мертвы; без предупреждений | пробы |
| W07 | Попытка создать потомка ДО назначения | suspended не исполняет код: spawn-внука (первый оператор) не происходит до Resume; после Resume внук — член задания | маркер внука отсутствует (1.2s+0.3s ожидания), снапшот потомков пуст; после Resume внук появляется и умирает | snapshot-descendants; captured; пробы |
| W08 | suspended не исполняет пользовательский код | маркер (первый оператор) отсутствует при живом suspended-процессе | маркер отсутствует ≥1.5s; после Resume появляется | OpenProcess (жив) + маркер; kill+проба |
| W09 | Успешное назначение ДО ResumeThread | assigned=True при отсутствии маркера; штатный выход | stage=assigned_pre_resume; rc 0; NO_LEFTOVERS | маркер-время; job close ok |
| W10 | Отказ CreateJobObjectW | fail-closed ДО spawn | rc 6; процесса нет вовсе; failed_stage=JOB_CREATED | маркер отсутствует; lifecycle |
| W11 | Отказ SetInformationJobObject | fail-closed ДО spawn | rc 6; процесса нет; job closed | маркер отсутствует |
| W12 | Отказ AssignProcessToJobObject | suspended terminate, код не исполнялся | rc 6; PROCESS_RESUMED отсутствует в ok-стадиях; маркер отсутствует навсегда | suspended_terminated.reaped; job closed |
| W13 | Отказ ResumeThread | suspended terminate, код не исполнялся | rc 6; resume_error≠0; job closed | маркер отсутствует |
| W14 | Отказ TerminateJobObject | taskkill fallback; accounting назначенного задания — доказательство | rc suite None/завершён; terminate=False; fallback_accounting_confirmed=True; CONFIRMED | accounting+пробы |
| W15 | Отказ QueryInformationJobObject | accounting недоступен: доказательство пробой+замыканием; без выдумывания | active_confirmed=None; group_terminated=True по пробе | пробы+замыкание |
| W16 | Отказ CloseHandle | код 6 (ERROR_INVALID_HANDLE) зафиксирован | ok=False; err=6; человекочитаемая форма | прямой вызов |
| W17 | Внешний Job Object / вложенное задание | вложенное членство не спасает: TerminateJobObject НАШЕГО задания завершает | NESTED_OK; потомок мёртв | маркер+проба |
| W18 | Breakaway-попытка | CREATE_BREAKAWAY_FROM_JOB у члена задания отклонён (нет BREAKAWAY_OK) | REFUSED; потомок мёртв | маркер-файл результата |
| W19 | Timeout | ограниченное ожидание; дерево мертво | rc None; elapsed<40s; без предупреждений | пробы |
| W20 | Ctrl+C (CTRL_BREAK группе runner'а) | runner exit 130/честная классификация; потомок мёртв | rc∈{1,130} | проба потомка; при недоступности консоли — честный skip |
| W21 | Повторный Ctrl+C во время cleanup | первичное исключение сохранено; cleanup доведён (KILL_ON_JOB_CLOSE); дерево мертво; CLEANUP_FAILED зафиксирован | KeyboardInterrupt проброшен; job closed; sleeper мёртв | cleanup_error; проба |
| W22 | Ошибка communicate | изоляция на уровне набора | rc 6; дерево мертво; первичное исключение в diag | проба |
| W23 | taskkill отсутствует | spawn_error зафиксирован; без падения | attempted=False; spawn_error≠"" | вызов точки |
| W24 | taskkill rc==0 при живом процессе | слепое пятно снимка: сирота с разорванной цепочкой → proof_blind_spot=True; БЕЗ group_terminated | rc==0 зафиксирован; живой потомок существует; подтверждения НЕТ | пробы; очистка сироты |
| W25 | Пять последовательных production-запусков через `default_exec_fn` | каждый цикл: Job до spawn → CREATE_SUSPENDED → Assign → Resume → timeout cleanup; отдельный Job HANDLE закрыт ровно один раз | 5× TIMEOUT с подтверждённым accounting; все PID мертвы; 5 уникальных Job HANDLE созданы и закрыты | runner diagnostics + OpenProcess/GetExitCodeProcess + учёт созданных/закрытых Job HANDLE |
| W26 | Два независимых параллельных запуска | нет взаимного воздействия | оба rc None; оба дерева мертвы | пробы |
| W27 | Launcher → child → grandchild | членство наследуется через launcher | все 3 звена мертвы | пробы |
| W28 | Позднее создание потомков | внуки, созданные во время исполнения, — члены задания | все late.pids мертвы; без предупреждений | пробы |
| W29 | Частичный отказ cleanup (CloseHandle задания) после защищённого suspended-spawn | Job создан до spawn; Assign подтверждён до Resume; инъекция затрагивает только CloseHandle собственного Job HANDLE | accounting CONFIRMED; close_ok=False (err 6); процесс мёртв; исходный HANDLE фактически закрыт через реальный адаптер | diag + OpenProcess/GetExitCodeProcess + успешный реальный CloseHandle в finally |
| W30 | Отсутствие оставшихся процессов после всей серии | каждый зарегистрированный pid мёртв | пересечение реестра pids со свежим снимком = ∅ | Toolhelp32 + пробы |

## 3. Дополнительные сценарии, выявленные архитектурным аудитом (добавлены сверх §8)

* **C8-блок** (двойник, Linux-исполнимый): fail-closed до spawn (create/set) — процесс НЕ создаётся; terminate suspended при отказах assign/OpenThread/Resume/счётчике; строгий порядок Create→spawn→Assign→Resume; thread-handle ровно один OpenThread/ResumeThread/CloseHandle ×3 цикла; классификация rc 6; fallback-accounting после taskkill; отсутствие подтверждений без доказательств (снимок отказал + taskkill не пытался); изоляция communicate-отказа; машина статусов (unit).
* **C7-дополнение**: `test_c7_unattributed_orphan_blocks_fallback_proof` — слепое пятно (R-24).
* **C6-исправление**: порядок CreateJobObjectW → Popen → Assign проверяется фактической последовательностью вызовов двойника.

## 4. Запреты §8.1 — соответствие

* «условие всегда истинно» — устранены (W09/W11 старые удалены/переписаны; новых тавтологий нет);
* «assert проверяет только наличие ключа» — нет: проверяются значения/статусы/смерть;
* «mock заменяет реальный Windows API» — на Windows: реальные kernel32-вызовы (инъекция отказа ТОЛЬКО на границе адаптера, всё остальное — реальный API, процессы реальные); двойник используется ТОЛЬКО на Linux-стенде и НЕ выдаётся за платформенную приёмку;
* «тест не проверяет фактическую смерть потомка» — все tree-тесты проверяют смерть каждого участника (OpenProcess/GetExitCodeProcess);
* «завершение родителя = доказательство дерева» — нет: accounting/пробы/замыкание;
* «не проверяет очистку ресурсов» — job close/balance/повторные циклы (W25/W29, C8);
* «удаляет или завершает посторонние процессы» — нет: только pid-реестр собственной серии (уникальный run-tag `_WIN_RUN_TAG`), страховочные taskkill — по собственным pid.
