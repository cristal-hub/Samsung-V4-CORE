# HE-P16 R1.4 — BASELINE AUDIT (архитектурный аудит ДО изменений; задание §1)

**Дата:** 2026-12-15. **Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION. Аудит выполнялся ТОЛЬКО чтением исходников/отчётов и запуском существующего read-only скрипта `r1_2_protected_audit.py`.

---

## 1. Provenance рабочей точки

| Факт | Значение |
|---|---|
| Локальная ветка | `r1_3_baseline` (принятая поставка R1.2 в main = `6e3c53956b3db3b2cad1c2a98c59a1c9966f2d73`) |
| HEAD | `6e3c53956b3db3b2cad1c2a98c59a1c9966f2d73` |
| Parent | `a42bf41355f292f0061d49303d71c6035ac89084` |
| Заявленный в задании R1.4 HEAD `8b946fea05abfc388b297b60f65cf70e5a65b8df` | **НЕ существует в object database репозитория** (`git cat-file -t` → fatal). Это расхождение задания зафиксировано честно: работа выполняется поверх ФАКТИЧЕСКОГО состояния `main`+принятая R1.2 и рабочего дерева с неприменённой к git-истории поставкой R1.3 (commit/push запрещены заданием §16) |
| git status ДО изменений | `M scripts/run_regression.py` (SHA `844ec1be…`, 2807 строк), `M scripts/tests/test_run_regression.py` (SHA `ea6028b8…`, 3439 строк) — это состояние поставки R1.3; 13 untracked документов `HE_P16_R1_3_*`; `scripts/tests/__pycache__/` |
| Protected SHA (ДО) | 28 файлов; **OK=26; MISMATCH=0; MISSING=0; F1-owned=2**; exit 0 (полный вывод в `HE_P16_R1_4_PROTECTED_SHA_REPORT.md`) |
| Custody gap R1.2 (`carrier_integration.py`) | **сохраняется, искусственно НЕ закрывается** |

Ни один файл, кроме разрешённых `scripts/run_regression.py` и `scripts/tests/test_run_regression.py`, в R1.4 не изменяется.

## 2. Карта текущего Windows process lifecycle (R1.3, строка → функция)

| Этап | Функция/место | Текущее поведение | Риск | Требуемое поведение (R1.4) |
|---|---|---|---|---|
| 1. Создание процесса | `default_exec_fn`, `subprocess.Popen(...)` (стр. 1872) | Процесс создаётся АКТИВНЫМ и **может исполнять пользовательский код немедленно** | **SPAWN RACE**: потомки, порождённые до Assign, вне задания | CREATE_SUSPENDED: первичный поток приостановлен ядром; никакого кода до подтверждённого назначения |
| 2. Создание Job | `_windows_setup_job_object` (стр. 1416) | ПОСЛЕ Popen: CreateJobObjectW → SetInformationJobObject(KILL_ON_JOB_CLOSE) → AssignProcessToJobObject | Отказ создания/настройки уже при живом работающем процессе; процесс начинал работу без контроля | Job создаётся и настраивается ДО spawn; отказ → набор НЕ запускается (fail-closed до создания процесса) |
| 3. Назначение | там же, `assign_process(hjob, proc.handle)` | После начала исполнения; docstring честно документирует race и утверждает «средствами stdlib невозможно» | Утверждение **неверно** (см. §3.1) | Assign выполняется на приостановленном процессе ДО ResumeThread; отказ → terminate suspended + fail-closed |
| 4. Исполнение | `proc.communicate(timeout)` | Штатно; timeout/Ctrl+C/любой BaseException → `_kill_process_tree` | неожиданный отказ communicate ре-рейзится из exec_fn → падение всего runner'а без JSON | Исключение изолируется на уровне набора (INFRASTRUCTURE ERROR), JSON пишется, остальные наборы продолжаются |
| 5. Timeout/прерывание | `_kill_process_tree` → `_windows_kill_tree` (стр. 1631) | TerminateJobObject + опрос ActiveProcesses==0 + пер-PID проба + замыкание снимка; taskkill-fallback при недоступности Job | статус запроса/подтверждения не разделён; accounting-доказательство используется ТОЛЬКО при успешном Terminate | Разделение статусов TERMINATION_REQUESTED/CONFIRMED/UNCONFIRMED; accounting-доказательство независимо от способа запроса завершения |
| 6. Штатное завершение | `_windows_terminate_job_leftovers` (стр. 1778) | Активные члены после выхода дочернего → Terminate + ограниченный опрос | без статусов; нет фиксации времени/длительности подтверждения | Статусы + время/длительность подтверждения; KILL_ON_JOB_CLOSE не является доказательством |
| 7. Fallback taskkill | `_windows_run_taskkill` (стр. 1592) | Полная фиксация rc/tails/timeout/spawn_error; rc==0 не доказательство | **слепое пятно**: сирота с умершим промежуточным звеном невидима замыканию (см. R-24) | Fallback для наборов runner'а становится практически недостижимым (контроль устанавливается до запуска или набор не запускается); для job-контролируемых деревьев доказательство — accounting; для job=None — честный флаг слепого пятна |
| 8. Закрытие Job | `job.close()` в finally `default_exec_fn` (стр. 1953) | Идемпотентно, ровно один CloseHandle | (R1.3 решено) | Сохраняется + HANDLE первичного потока получает явного владельца |
| 9. Пер-PID проба | `_windows_probe_alive` (стр. 1552) | OpenProcess/GetExitCodeProcess, консервативно | (R1.3 решено; PID-reuse caveat задокументирован) | Сохраняется; accounting-путь не зависит от PID |
| 10. Снимки Toolhelp | `_windows_snapshot_process_table` / `_windows_snapshot_descendant_pids` / `_windows_live_tree_closure` | Полное закрытие snapshot-handle, BFS | **R-24**: невидимость сирот с разорванной цепочкой | Дополнительная диагностика (не основное доказательство при задании); флаг `unattributed_orphans` для job=None |

## 3. Таблица рисков (Риск / Причина / Последствия / Решение / Способ доказательства)

| # | Риск | Причина | Возможные последствия | Предлагаемое решение | Способ доказательства |
|---|---|---|---|---|---|
| R-01 | Гонка «создание процесса → назначение» | Popen без CREATE_SUSPENDED; Assign после старта | Дочерний исполняет код до включения в задание; потомки вне задания; TerminateJobObject их не достаёт | CREATE_SUSPENDED + Assign до ResumeThread | W07/W08/W09 (маркер-файл не появляется до Resume; структура `default_exec_fn`) |
| R-02 | Потомок появляется вне задания | Наследование членства работает только для потомков ЧЛЕНА задания | Внук переживает завершение | R-01 + ядерное наследование членства после Resume | W03/W06/W17/W27/W28 |
| R-03 | Наследование членства | Семантика ядра не была доказана | Слепое доверие | Наследование задаётся ядром для потомков члена; не полагаться на «наличие функции» | W03/W04/W17: реальные pid-проверки |
| R-04 | BREAKAWAY / SILENT_BREAKAWAY | LimitFlags содержал бы BREAKAWAY_OK | Потомок покидает задание | Устанавливается ТОЛЬКО KILL_ON_JOB_CLOSE; breakaway-флаги никогда не выставляются | W18: попытка CREATE_BREAKAWAY_FROM_JOB у потомка |
| R-05 | Вложенные задания / внешнее задание | Runner может сам быть в задании среды | ERROR_ACCESS_DENIED при Assign (legacy) или вложенное членство (Win8+) | Win10/11: вложение штатно; отказ Assign → fail-closed | W17: вложенное членство {наш, внешний} не спасает потомка |
| R-06 | Assign недоступен/отказал | adapter None / отказ API | Продолжение без контроля (R1.3: только диагностика + fallback) | Terminate suspended-процесса (код не исполнялся), набор → INFRASTRUCTURE ERROR | W12; fail-closed-тест |
| R-07 | Отказ создания Job | CreateJobObjectW → NULL | то же | Отказ ДО spawn: процесс вообще не создаётся | W10 |
| R-08 | Отказ SetInformationJobObject | отказ API | Задание без KILL_ON_JOB_CLOSE | Отказ ДО spawn: процесс не создаётся | W11 |
| R-09 | Отказ TerminateJobObject | отказ API | Члены живы | taskkill-fallback + accounting/проба/замыкание; честный статус | W14 |
| R-10 | Отказ QueryInformationJobObject | отказ API | Нет accounting-доказательства | Проба+замыкание; статус UNCONFIRMED при недостатке доказательств | W15 |
| R-11 | Ошибки CloseHandle | невалидный/закрытый handle | Утечка/потеря диагностики | Все отказы фиксируются в diag (job, thread, snapshot, probe) | W16; C6/C7 balance |
| R-12 | PID reuse | переиспользование pid | Убийство чужого процесса / ложные выводы | Root-pid защищён открытым proc.handle; accounting по handle; проба консервативна | W04 + документация OI (R1.3 OI-4 сохраняется) |
| R-13 | Родитель умер, потомок жив | штатный выход дочернего pytest | Скрытый живой потомок | `_windows_terminate_job_leftovers`: active>0 → Terminate + подтверждение | W04 |
| R-14 | Потомки, созданные во время завершения | окно Terminate | Переживание завершения | Все потомки — члены задания ДО первого кода; Terminate+KILL_ON_JOB_CLOSE закрывают окно | W28: позднее создание потомка |
| R-15 | Промежуточный launcher | launcher порождает детей | Дети вне контроля? Нет: launcher — член задания | Членство наследуется через launcher | W27 |
| R-16 | Ctrl+C и повторный Ctrl+C | KeyboardInterrupt в cleanup | Потеря первичного исключения / недоведённый cleanup | Cleanup продолжается по шагам; первичное исключение сохраняется; job закрывается в finally | W20/W21 |
| R-17 | Таймаут/зависание syscall | бесконечное ожидание | Зависший runner | Все ожидания ограничены (grace/poll/reap/timeout) | W19 |
| R-18 | Ошибки сбора stdout/stderr | OSError на пайпах | Падение runner'а без JSON (сейчас) | Изоляция на уровне набора: INFRASTRUCTURE ERROR + завершение дерева + JSON | W22 |
| R-19 | Исключения Python в lifecycle | любое место | Потеря исключения / утечка ресурсов | Fail-closed на каждом шаге; finally-закрытие; первичное исключение главнее вторичного | W21/W22/W29 |
| R-20 | Утечка процессов/HANDLE при повторных запусках | накопление | Деградация среды | Владелец+идемпотентность+счётчики (fake) + реальные повторные циклы | W25/W26/W30 |
| R-21 | Тавтологические тесты | `assert X or True`; `assert x in (True, False)`; `hjob_broken` без моделирования отказа | Ложноположительная матрица | Переписать на реальные контракты (§8.1 задания) | W09/W11 переписаны; аудит W00–W18 |
| R-22 | Зависший suspended-процесс | отказ до Resume | Вечный процесс | Terminate suspended по любому отказу до Resume; bounded wait | W12/W13 |
| R-23 | ResumeThread: некорректное значение | предыдущий счётчик !=1 | Поток не возобновлён / уже исполнялся | Строгая проверка возврата (ожидается 1); иначе terminate + fail-closed | W13; unit C8 |
| R-24 | Слепое пятно fallback: сирота с разорванной цепочкой ParentProcessId | умерший промежуточный узел вне снимка | `group_terminated=True` при живом процессе (ложное доказательство) | Флаг `unattributed_orphans` для job=None; для job-контролируемых — accounting как доказательство | W24 |

## 3.1 Опровержение архитектурного утверждения R1.3

Docstring `_windows_setup_job_object` (строки 1425–1429) и `HE_P16_R1_3_CORRECTION_REPORT.md` §1.2 утверждают: «Закрыть race средствами stdlib невозможно (`CREATE_SUSPENDED` бесполезен: Popen не возвращает дескриптор главного потока для ResumeThread)».

**Это утверждение неверно.** `subprocess.Popen(..., creationflags=subprocess.CREATE_SUSPENDED)` (Windows, stdlib) создаёт процесс с приостановленным первичным потоком. Дескриптор первичного потока извлекается stdlib+kernel32: `CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD)` → `Thread32FirstW/Thread32NextW` (фильтр `th32OwnerProcessID == proc.pid`; у приостановленного процесса ровно один поток) → `OpenThread(THREAD_SUSPEND_RESUME, FALSE, tid)` → `ResumeThread(hThread)` → `CloseHandle(hThread)`. Переиспользование PID исключено, пока runner держит `proc.handle`. Таким образом контракт «первичный поток не исполняет пользовательский код до подтверждённого включения в Job Object» достижим средствами stdlib + уже имеющегося адаптера kernel32.

## 4. Дефекты существующей W-матрицы (задание §8.1)

| Тест | Дефект | Исправление (R1.4) |
|---|---|---|
| W09 (строка 3192) | `assert diag["job"] is not None or True` — всегда истинно | Реальные проверки diag/статусов |
| W11 (строка 3265) | `job.hjob_broken = True` — атрибут-заглушка, отказ Assign НЕ моделируется | Реальный отказ через управляемый адаптер + проверка «код не исполнялся» |
| W11 (строки 3267–3268) | `assert mechanism in (…)` и `assert group_terminated in (True, False)` — тавтологии | Конкретные контракты fail-closed |
| W06 | Не проверяет «потомок создаётся сразу после старта» (проверяет только diag) | Новый сценарий с немедленным потомком |
| W07 (старый) | Проверяет Ctrl+C, а имя W07 в новой матрице — «потомок до назначения» | Перенумерация по новой матрице |
| W00–W18 | Нет проверки suspended-семантики, breakaway, вложенных заданий, повторного Ctrl+C, ошибки communicate, параллельных runner'ов | Новая обязательная матрица W01–W30 |

## 5. Контракты runner'а, подтверждённые аудитом (сохраняются)

`schema_version=3`; discovery test_*.py/*_test.py; REPORT ERROR (exit 4); registry drift (exit 3); pass floors (не изменяются); JSON вне репозитория + --overwrite-report; PYTHONDONTWRITEBYTECODE/-p no:cacheprovider; защита кешей; exit-коды runner'а; классификация `classify_suite_exit` (коды >5 → INFRASTRUCTURE ERROR — существующий fail-closed путь, используется для нового fail-closed-до-spawn без изменения схемы).

## 6. Вывод

Дефекты конкретны и воспроизводимы (spawn race — первичный; см. таблицу R-01…R-24). Исправление начинается ТОЛЬКО в `scripts/run_regression.py` + `scripts/tests/test_run_regression.py`. Полная архитектурная коррекция — `HE_P16_R1_4_ARCHITECTURE_DECISION.md`.
