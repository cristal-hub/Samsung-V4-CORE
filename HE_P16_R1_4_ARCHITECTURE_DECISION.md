# HE-P16 R1.4 — ARCHITECTURE DECISION (Windows process lifecycle)

**Дата:** 2026-12-15. Основание: `HE_P16_R1_4_BASELINE_AUDIT.md` (таблица R-01…R-24). Задание §2: «Сравни оба варианта … Самостоятельно выбери лучший вариант. Не перекладывай архитектурное решение на владельца».

---

## 1. Сравнение вариантов устранения spawn race

### Вариант A — Popen(CREATE_SUSPENDED) → Assign → ResumeThread

Последовательность: создание Job+Set ДО spawn → `subprocess.Popen(..., creationflags=CREATE_SUSPENDED)` → подтверждённый `AssignProcessToJobObject` → извлечение HANDLE первичного потока (Toolhelp32 thread-snapshot + `OpenThread`) → `ResumeThread` → штатный `communicate()`.

* **Контракт «код не исполняется до назначения»**: CREATE_SUSPENDED останавливает первичный поток ЯДРОМ; до `ResumeThread` пользовательский код невозможен в принципе; Assign подтверждён ДО Resume → свойство доказано порядком операций, а не надеждой на планировщик.
* **Windows 10/11**: CREATE_SUSPENDED поддерживается всеми NT-версиями; вложенные задания (Win8+) позволяют Assign при нахождении runner'а во внешнем задании.
* **Python 3.11**: `subprocess.CREATE_SUSPENDED` — stdlib с 3.7; `Popen` сохраняет пайпы/наследование/`communicate(timeout)`/текстовый режим/Ctrl+C-семантику БЕЗ изменений.
* **Новая WinAPI-поверхность**: OpenThread, ResumeThread, Thread32FirstW, Thread32NextW (+структура THREADENTRY32W) — 4 функции kernel32.
* **HANDLE**: процесс — владелец `Popen` (как в R1.2/R1.3); первичный поток — владелец helper спавна, закрывается в его finally ровно один раз; снимок потоков — владелец helper перечисления.
* **Частичные отказы**: любой отказ до Resume (create/set/assign/снапшот потоков/OpenThread/Resume) → `TerminateProcess` на ещё приостановленном процессе (код пользователя НЕ исполнялся) → закрытие job → fail-closed статус набора. Зависших suspended-процессов нет: terminate+bounded-wait на каждом отказе.
* **Тестируемость**: реальный subprocess + управляемые инъекции отказа на границе адаптера; маркер-файлы доказывают «код не исполнялся до Resume».

### Вариант B — STARTUPINFOEX + PROC_THREAD_ATTRIBUTE_JOB_LIST

* **Контракт**: назначение атомарно при создании — формально сильнейший вариант.
* **НО**: `subprocess.Popen` не принимает attribute list → требуется ПОЛНОСТЬЮ собственная обёртка `CreateProcessW`: ручные CreatePipe/SECURITY_ATTRIBUTES/SetHandleInformation/STARTF_USESTDHANDLES, ограничение наследования через PROC_THREAD_ATTRIBUTE_HANDLE_LIST, собственные потоки-читатели или ReadFile-цикл, собственный `communicate(timeout)` с text/errors="replace", собственная обработка Ctrl+C. Это реимплементация критического I/O-слоя subprocess — именно та зона, где ошибка стоила бы дороже выигранного атомарного окна.
* **Новая WinAPI-поверхность**: InitializeProcThreadAttributeList, UpdateProcThreadAttribute, DeleteProcThreadAttributeList, STARTUPINFOEXW, 2 атрибута — плюс весь I/O-слой.
* **Частичные отказы**: отказ после CreateProcess (пайпы/наследование) требует ручного каскадного cleanup 6+ HANDLE.
* **Тестируемость**: mock-слой вынужден эмулировать пайп-механику; реальная приёмка сложнее и рискованнее.

### Решение: **Вариант A**

Обоснование: оба варианта устраняют гонку, но A достигает ТОГО ЖЕ наблюдаемого контракта («код не исполняется до подтверждённого назначения») при сохранении боевого I/O-слоя subprocess, минимальной новой WinAPI-поверхности и проcтейших частичных отказах (все отказы ДО Resume имеют нулевое исполнение пользовательского кода). Атомарное преимущество B относится к окну между созданием и назначением, которое в A занято приостановкой ядра — т.е. B не даёт дополнительной гарантии для данного контракта. Риск B (собственный I/O-слой) несопоставимо выше.

CREATE_SUSPENDED — отдельно проверенные подпункты задания §2:

| Подпункт | Решение |
|---|---|
| Извлечение HANDLE первичного потока | Toolhelp32 thread-snapshot (`TH32CS_SNAPTHREAD`) → Thread32FirstW/NextW по `th32OwnerProcessID == pid` (у suspended-процесса ровно 1 поток) → `OpenThread(THREAD_SUSPEND_RESUME)` |
| Исключение преждевременного выполнения | CREATE_SUSPENDED + подтверждённый Assign до ResumeThread; порядок операций зашит в `default_exec_fn` |
| Отказ AssignProcessToJobObject | Terminate suspended (код не исполнялся), bounded wait, закрытие job, набор → INFRASTRUCTURE ERROR (fail-closed) |
| Отказ ResumeThread | То же: terminate suspended + fail-closed; проверка возврата (ожидается предыдущий счётчик ==1; 0 или >1 → отказ) |
| Завершение ещё не запущенного процесса | `TerminateProcess` по process-handle (Popen.kill()) корректно завершает suspended-процесс; bounded reap |
| Закрытие обоих HANDLE | process-handle — владелец Popen (закрывается им; runner не дублирует); thread-handle — владелец helper, закрытие в finally, отказ фиксируется |
| Исключение зависшего suspended-процесса | Terminate на КАЖДОМ отказе до Resume; бесконечных ожиданий нет |

## 2. Полный контракт Job Object (задание §3)

1. Job создаётся и настраивается **до** создания процесса: отказ → набор не запускается.
2. `LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` ТОЛЬКО. `BREAKAWAY_OK`/`SILENT_BREAKAWAY_OK` никогда не устанавливаются → потомки не могут покинуть задание (CreateProcess с CREATE_BREAKAWAY_FROM_JOB у члена задания завершается ошибкой).
3. Назначение подтверждено только `AssignProcessToJobObject == TRUE`, выполненным на приостановленном процессе до ResumeThread.
4. Наследование членства — ядерное для всех потомков, созданных после Resume (launcher/внук/параллельные включительно).
5. Внешнее/вложенное задание: на Win8+ членство вложенное; отказ Assign (несовместимое внешнее задание) → fail-closed. Терминируем СВОЁ задание; внешние задания не трогаем.
6. Завершение: `TerminateJobObject` (запрос) → ограниченный опрос `QueryInformationJobObject(ActiveProcesses)` до 0 (подтверждение) → фиксация времени/длительности. **KILL_ON_JOB_CLOSE — рубеж, а не доказательство.**
7. `ActiveProcesses` читается из `_JOBOBJECT_BASIC_ACCOUNTING_INFORMATION` (корректная структура; DWORD-поле; опрос с дедлайном).
8. Закрытие job-handle — ровно один раз, владельцем `_WindowsJob`, на любом пути (сохранено из R1.3).

## 3. Машина состояний lifecycle (задание §4.2)

`_WindowsLifecycle`: последовательность стадий с результатом/ошибкой/монотонным временем:

```
NOT_ATTEMPTED → ADAPTER_UNAVAILABLE                        (kernel32 недоступен; spawn запрещён)
             → JOB_CREATED                                 (CreateJobObjectW+Set OK)
             → PROCESS_CREATED_SUSPENDED                   (Popen CREATE_SUSPENDED)
             → JOB_ASSIGNED                                (Assign==TRUE подтверждён до Resume)
             → PROCESS_RESUMED                             (ResumeThread==1; код начал исполняться)
             → TERMINATION_REQUESTED                       (TerminateJobObject TRUE или fallback запросил)
             → TERMINATION_CONFIRMED | TERMINATION_UNCONFIRMED   (ActiveProcesses==0 в лимите | нет доказательства)
             → JOB_CLOSED                                  (CloseHandle ok)
CLEANUP_FAILED                                             (любой шаг cleanup не смог — фиксируется, не маскирует)
```

* Спавн-ветка останавливается ДО `PROCESS_RESUMED` при любом отказе → fail-closed без исполнения кода.
* `group_terminated=True` разрешён ТОЛЬКО при TERMINATION_CONFIRMED-эквивалентном доказательстве (accounting==0 И замыкание чисто) либо чистой пробе+замыкании.
* Разные события НЕ смешиваются: запрос завершения ≠ успешный возврат TerminateJobObject ≠ ActiveProcesses==0 ≠ закрытие handle.

## 4. Fail-closed матрица отказов спавна (задание §3.1)

| Отказ | Процесс | Действие | Статус набора |
|---|---|---|---|
| adapter недоступен | не создаётся | diag + возврат без spawn | INFRASTRUCTURE ERROR (rc 6, существующий классификационный путь «>5») |
| CreateJobObjectW | не создаётся | то же | INFRASTRUCTURE ERROR |
| SetInformationJobObject | не создаётся | job закрыт | INFRASTRUCTURE ERROR |
| Popen | не создан/частично | cleanup пайпов — subprocess; job закрыт | INFRASTRUCTURE ERROR |
| AssignProcessToJobObject | suspended | terminate suspended + bounded reap + job закрыт | INFRASTRUCTURE ERROR |
| thread-snapshot/OpenThread | suspended | terminate suspended + job закрыт | INFRASTRUCTURE ERROR |
| ResumeThread (отказ/счётчик≠1) | suspended | terminate suspended + job закрыт | INFRASTRUCTURE ERROR |
| TerminateJobObject при cleanup | живой | taskkill fallback + accounting/проба/замыкание; честный статус | статус по доказательствам (не PASS без доказательства) |
| CloseHandle (любой) | — | отказ фиксируется в diag, не глотается | влияет только на диагностику/cleanup-статус |

taskkill не является заменой Job Object: для наборов runner'а недоконтролируемый спавн невозможен (запуск либо под подтверждённым контролем, либо не происходит). Fallback сохраняется (задание §5: «Не удаляй fallback только ради упрощения») для деревьев с назначенным заданием при отказе TerminateJobObject — доказательство в этом случае даёт accounting того же задания (члены задания умирают от taskkill → ActiveProcesses→0) и/или проба+замыкание. Для вызовов без задания (`job=None`) вводится флаг `unattributed_orphans`/`proof_blind_spot`: живые процессы с ParentProcessId, не разрешаемым ни в дерево, ни в живую таблицу, запрещают заявление полного доказательства (закрытие слепого пятна R-24).

## 5. Владение ресурсами (HANDLE lifecycle, сводка; полный реестр — HANDLE_LIFECYCLE_REPORT)

| Ресурс | Создаёт | Владелец | Передача | Закрытие | Двойное закрытие |
|---|---|---|---|---|---|
| Job HANDLE | adapter.create_job | `_WindowsJob` | нет | close() идемпотентно, finally | исключено (closed-флаг) |
| Process HANDLE | Popen | `subprocess.Popen` | нет (runner заимствует proc.handle) | Popen при сборке | исключено (не runner'ом) |
| Primary thread HANDLE | OpenThread в spawn-helper | spawn-helper | НЕТ (никогда не передаётся) | finally helper, ровно один | исключено |
| Thread snapshot HANDLE | adapter.create_snapshot(TH32CS_SNAPTHREAD) | helper перечисления | нет | finally | исключено |
| Process snapshot HANDLE | adapter.create_snapshot(TH32CS_SNAPPROCESS) | `_windows_snapshot_process_table` | нет | finally | исключено |
| OpenProcess HANDLE (проба) | adapter.open_process | `_windows_probe_alive` | нет | немедленно после GetExitCodeProcess | исключено |
| taskkill child | subprocess.run (self-contained) | `_windows_run_taskkill` | нет | само (run) | n/a |

## 6. Оценка необходимости taskkill (задание §5) — РЕШЕНИЕ: СОХРАНИТЬ как документированный fallback

Гарантии: отсутствие задания → замыкание по снимку НЕ доказывает полноту дерева (сироты с разорванной цепочкой невидимы) → для job=None возможен только best-effort статус с флагом слепого пятна. Для job-контролируемых деревьев fallback сохраняет доказательность через accounting. Все аргументы/timeout/rc/tails/ошибка запуска фиксируются (сохранено из R1.3). rc==0 никогда не является доказательством.

## 7. Контрактные изменения (задание §10 — явный список)

1. **Внутреннее поведение `default_exec_fn` (Windows)**: спавн под контролем или отказ до запуска. Не внешний контракт runner'а (CLI/JSON/exit-коды не изменяются).
2. **Изоляция неожиданных исключений exec_fn**: неожиданный отказ communicate/любой BaseException (кроме KeyboardInterrupt) больше НЕ пробрасывается наружу набора — набор получает INFRASTRUCTURE ERROR, runner продолжает остальные наборы и пишет JSON. Обоснование: существующая гарантия «JSON всегда пишется» и «один отказ набора не блокирует прогон»; текущее поведение (ре-рейз → падение runner'а без JSON) противоречит собственному контракту runner'а. Статусы/exit-коды runner'а не меняются.
3. **Новые diag-поля** (аддитивно,向后 совместимо): lifecycle, statuses, accounting proof timing, unattributed_orphans. JSON-схема v3 не меняется (диагностика идёт в stderr-хвосты, как в R1.2/R1.3).
4. Торговая логика/стратегии/сигналы/пороги/фильтры/параметры/Historical Engine/F2/F3/floors/schema/exit-коды/discovery/REPORT ERROR/registry/drift — БЕЗ ИЗМЕНЕНИЙ.

## 8. POSIX (задание §9)

`_posix_kill_tree`/`_posix_resolve_pgid`/`_posix_group_alive`/start_new_session/reap — НЕ ИЗМЕНЯЮТСЯ. Единственная правка в общем коде — изоляция неожиданных исключений в `default_exec_fn`, действующая одинаково на обеих платформах и описанная в §7.2; собственно POSIX-механика завершения не затронута. POSIX-регрессия — полный прогон R1.2/R1.3-матриц.
