# HE-P16 R1.3 — BASELINE AUDIT (Windows process-tree termination hardening)

**Пакет:** HE_P16_R1_3 — WINDOWS PROCESS TREE TERMINATION HARDENING.
**Дата:** 2026-12-15. Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY — соблюдён.
**Предыдущая поставка:** HE-P16 R1.2 (принята владельцем и загружена в main).
**Задание:** полный аудит Windows process lifecycle → исправление → проверка платформенного контракта.

---

## 1. Базовая версия (фактическая)

| Параметр | Значение |
|---|---|
| Репозиторий | `cristal-hub/Samsung-V4-CORE`, ветка `main` |
| HEAD на момент начала работ R1.3 | `6e3c53956b3db3b2cad1c2a98c59a1c9966f2d73` (2026-12-15 14:19:03 +0300, "Add files via upload") |
| HEAD на момент завершения работ R1.2 | `3c0f3fd6fc16790e628e8e5ee175f10bfe66bc76` — **main ушёл вперёд во время работы** |
| Что появилось в новых коммитах (`3c0f3fd..6e3c539`, 3 коммита) | Вся поставка R1.2 принята владельцем: `HE_P16_R1_2_*.md` (8 документов), `r1_2_confirmation.json`, `r1_2_git_diff.patch`, `r1_2_official.json`, `r1_2_prehardening.json`, `r1_2_protected_audit.py` и ОБА исходника R1.2 |
| SHA `scripts/run_regression.py` на baseline R1.3 | `63975a10c03d7e456dd3994f2f14ef3708019e144ffe4dfbb29bd39f5c031143` (2058 строк) |
| SHA `scripts/tests/test_run_regression.py` на baseline R1.3 | `afd17aee199dbcb87a7cdd36a313f7d09081033bbe1a2139084d4daae6a5dac1` (2141 строка) |
| Состояние рабочего дерева | Чистое (единственный untracked: `scripts/tests/__pycache__/,` — кеш Python, runner'ом не создаётся и не удаляется) |

**Факт принятости R1.2:** SHA-256 обоих исходников, загруженных владельцем в main `6e3c539`, бит-в-бит совпадают с SHA поставки R1.2 (`63975a10…` / `afd17aee…`) — сверено `git show origin/main:scripts/run_regression.py | sha256sum` против локального дерева и копий поставки. Это закрывает вопрос «фиктивных SHA» из R1.1/R1.2: версия R1.2 теперь ОФИЦИАЛЬНО в дереве main.

**Custody gap R1.2 (OI-2):** сохраняет статус; R1.3 не закрывает его искусственно (задание §11). Пересчёт защищённых файлов выполняется по эталонам R1.2 (§11 задания).

**Синхронизация локального клона (прозрачность):** работа ведётся на локальной ветке `r1_3_baseline`, созданной на `origin/main` (`git checkout -B r1_3_baseline origin/main`). Коммиты НЕ создавались, история НЕ переписывалась, push НЕ выполнялся (запрещено §0). Перед checkout 8 untracked-копий документов R1.2 (бит-в-бит идентичных блобам main) были перемещены во внешний backup-каталог песочницы (не удалены); после checkout main восстановил те же файлы как tracked. Временный stash локальной копии исходников (содержимое бит-в-бит идентично версии в main, SHA сверены) удалён после проверки идентичности.

---

## 2. Изученные материалы (задание §1.4)

Полностью прочитаны: `scripts/run_regression.py` (2058 строк, все функции), `scripts/tests/test_run_regression.py` (2141 строка, 124 теста), `HE_P16_R1_2_CORRECTION_REPORT.md`, `HE_P16_R1_2_FINAL_DELIVERY_REPORT.md`, `HE_P16_R1_2_OPEN_ISSUES.md`, `HE_P16_R1_2_REGRESSION_LOG.txt`, `HE_P16_R1_2_SHA256_MANIFEST.txt`, `r1_2_git_diff.patch`, `r1_2_official.json`, `r1_2_confirmation.json`, `r1_2_protected_audit.py`.

Открытые вопросы R1.2, входящие в контур R1.3: **OI-1** (Windows-acceptance FIX-02 не выполнена — основной предмет R1.3), OI-2 (custody gap — вне scope, статус сохраняется), OI-3 (ратификация floors — владелец; значения не изменяются), OI-4 (нестабильность L-06 — вне scope).

---

## 3. Карта текущего Windows process lifecycle (задание §1)

### 3.1 Таблица: этап → функция → текущее поведение → риск → требуемое поведение

| Этап | Функция (строки baseline) | Текущее поведение | Риск | Требуемое поведение (R1.3) |
|---|---|---|---|---|
| Загрузка kernel32 | локальные `import ctypes` внутри `_windows_setup_job_object` / `_windows_terminate_job` / `_windows_close_job` | `ctypes.WinDLL("kernel32", use_last_error=True)` открывается ЗАНОВО в каждом вызове (3 точки) | Дублирующие, независимые объявления одной DLL; нет единой точки контроля | Единый адаптер-синглтон: DLL открыта один раз, кеширована |
| Объявления WinAPI | все 5 функций (см. §4) | argtypes/restype НЕ объявлены нигде → restype по умолчанию `c_int` (32-бит) | **HANDLE усекается до 32 бит** на x64 → потеря handle / ложные ошибки / утечки kernel-объектов | Полные прототипы с `wintypes.HANDLE` (pointer-sized) до первого вызова; запрет `c_int` для pointer-sized |
| GetLastError | нигде | `use_last_error=True` задан, но `ctypes.get_last_error()` ни разу не вызывается | Код ошибки WinAPI теряется полностью; диагностика невозможна | Код ошибки снимается сразу после каждого API-вызова и сохраняется в диагностике |
| Создание Job | `_windows_setup_job_object` (L983-1054) | `CreateJobObjectW(None, None)`; `if not hjob: return None` — молча | Ошибка создания неотличима от «не Windows» и от отказа Assign; диагностика нулевая | Явная фиксация стадии отказа (`create`) + win32-код + сообщение |
| KILL_ON_JOB_CLOSE | там же | `SetInformationJobObject(hjob, 9, byref(info), sizeof(info))`; при отказе `CloseHandle(hjob); return None` | Отказ Set не фиксируется (нет кода ошибки); CloseHandle без проверки результата | Отказ фиксируется (`set_limits`); CloseHandle проверяется |
| Назначение процесса | там же, `AssignProcessToJobObject(hjob, proc.handle)` | при отказе `CloseHandle; return None` | Отказ Assign неотличим от прочих; вложенные Job / breakaway-ограничения не исследуются явно; race «Popen→Assign» задокументирован в R1.1 §3.2, но закрытие не предпринималось | Отказ фиксируется (`assign`), изоляция fallback явная; race устраняется пост-проверкой замыкания потомков (см. ниже) |
| Диагностика setup | `except Exception: return None` (L1051-1054) | ЛЮБОЕ исключение ctypes → молчаливый `None` | Runner не может сообщить, ПОЧЕМУ Job недоступен; «job unavailable» без причины | Ошибки сохраняются (стадия + код + сообщение); исключение не маскирует статус |
| Живость дерева (снимок) | отсутствует | Runner НЕ знает PID потомков | Fallback не имеет доказательной базы: «процесс завершён» не проверяется | Toolhelp32-снимок потомков ДО завершения (для проверки и замыкания) |
| Завершение (первичное) | `_windows_terminate_job` (L1057-1067) | `TerminateJobObject(job_handle, 1) -> bool`; при False вызывающий код падает в fallback без диагностики; при True — `group_terminated=True` СРАЗУ | **Ложное `group_terminated=True`:** факт возврата TRUE ≠ подтверждение смерти всех членов; ошибка вызова теряется без кода | Terminate → ограниченный опрос `QueryInformationJobObject(ActiveProcesses==0)`; TRUE только при подтверждении; отказ фиксируется с кодом |
| Завершение (fallback) | `_windows_kill_tree` (L1083-1120) | `taskkill /F /T /PID` через `subprocess.run(check=False)`; rc/stdout/stderr ВЫБРАСЫВАЮТСЯ; timeout=30s исключение молча глотается | rc=0 принимался бы как успех, если бы проверялся; частичное завершение дерева невидимо; отсутствие taskkill невидимо | Полная фиксация: rc, tails, timeout-факт, ошибка запуска; НО rc=0 НЕ является доказательством — завершение подтверждается только OpenProcess-пробой captured-PID + замыканием |
| Родитель | `proc.kill()` + `proc.wait(30s)` | `proc.kill()` = TerminateProcess только родителя; wait ограничен 30с | Если TerminateJobObject True, но родитель не собран за 30с — `group_terminated` остаётся True (ложное подтверждение) | Подтверждение родителя (`parent_reaped`) отделено от `group_terminated`; группа подтверждается только доказательствами |
| Штатное завершение | `default_exec_fn` L1197-1204: `communicate()` → `_windows_close_job(job_handle)` → return | CloseHandle → KILL_ON_JOB_CLOSE ТИХО убивает оставшихся членов | **Скрытый kill:** grandchildren, пережившие pytest, убиваются молча, НИКАКАЯ диагностика не пишется; «suite корректен» маскирует утечку процессов | Явная проверка ActiveProcesses при штатном выходе; если остались члены — явное завершение + предупреждение в stderr-хвост; CloseHandle после подтверждения |
| Закрытие HANDLE | `_windows_close_job` (L1070-1080) | `CloseHandle` без проверки, `except Exception: pass`; повторный вызов не защищён (нет состояния closed) | Двойное закрытие возможно при ошибках потока выполнения; отказ CloseHandle теряется (handle/job-объект может остаться в ядре) | Идемпотентный владелец (`_WindowsJob.closed`): ровно один фактический CloseHandle; отказ с кодом в диагностике |
| Ошибочные ветки `communicate()` | `default_exec_fn` | Обработаны только TimeoutExpired и KeyboardInterrupt; прочие исключения (OSError на пайпах) → **job и дерево БЕЗ контроля**, исключение летит вверх | Утечка job-handle и живого дерева при неожиданном отказе | Гарантированный cleanup: kill дерева + close в `finally` на ВСЕХ путях |
| Ctrl+C | `except KeyboardInterrupt` L1192-1196 | kill tree + close + re-raise | Если kill/close бросит исключение — вытеснит KeyboardInterrupt (прерывание потеряется) | Исходное прерывание всегда пробрасывается; диагностика cleanup не маскирует |
| Повторный cleanup | отсутствует | `_kill_process_tree` второй раз: Job handle уже закрыт → `TerminateJobObject(0/invalid)` → False → taskkill по мёртвому pid (rc 128) — без аварии, но бессмысленно и без диагностики | Небезопасность «повторного вызова» не доказана | Идемпотентность: повторные kill/close безопасны и диагностичны (no-op фиксируется) |
| Отказ WinAPI | повсеместно `except Exception: pass/None` | Любой отказ API/ctypes понижает механизм до fallback МОЛЧА | Диагностика нулевая; «завершено» может быть заявлено без оснований (см. terminate) | Каждый отказ: стадия, win32-код, сообщение; `group_terminated` только по доказательству |

### 3.2 Дополнительные факты аудита

* **POSIX-механика (R1.2 FIX-02) аудирована и НЕ трогается**: `_posix_resolve_pgid` / `_posix_group_alive` / `_posix_kill_tree` (L850-980) корректны (ограниченные фазы, консервативный PermissionError, защита `os.getpgrp()`, idempotent no-op). Единственный общий участок — `default_exec_fn` (см. D-06 ниже) и диспетчер `_kill_process_tree`.
* **Контракт EXIT-кодов / классификация** (`classify_suite_exit`, `report_exit_code`, `_final_status`) — вне изменений R1.3 (задание FIX-07).
* **JSON-схема** (schema_version=3) не изменяется: диагностика cleanup попадает только в stderr-хвост (текст), как в R1.2.

---

## 4. FIX-01 аудит: все используемые функции kernel32 (baseline)

| Функция | Где вызывается | Объявление argtypes/restype | Фактический prototype (WinAPI) | Дефект |
|---|---|---|---|---|
| `CreateJobObjectW` | `_windows_setup_job_object` L1036 | ОТСУТСТВУЕТ → restype `c_int` | `HANDLE CreateJobObjectW(LPSECURITY_ATTRIBUTES, LPCWSTR)` | **HANDLE (pointer-sized) усечён до 32 бит**; NULL-проверка `if not hjob` корректна по смыслу, но на x64 неполный handle уже потерян |
| `SetInformationJobObject` | L1041 | ОТСУТСТВУЕТ → аргументы через implicit-конверсию | `BOOL SetInformationJobObject(HANDLE, JOBOBJECTINFOCLASS, LPVOID, DWORD)` | hjob передаётся как усечённый int; ошибка без кода |
| `AssignProcessToJobObject` | L1047 | ОТСУТСТВУЕТ | `BOOL AssignProcessToJobObject(HANDLE, HANDLE)` | `proc.handle` (pointer-sized) усечён; отказ ACCESS_DENIED (вложенный job без breakaway) не диагностируется |
| `TerminateJobObject` | `_windows_terminate_job` L1065 | ОТСУТСТВУЕТ → restype `c_int` | `BOOL TerminateJobObject(HANDLE, UINT)` | усечение handle; bool-приведение только кода возврата |
| `CloseHandle` | L1045/L1048/L1078 | ОТСУТСТВУЕТ | `BOOL CloseHandle(HANDLE)` | результат игнорируется — отказ закрытия невидим (потенциальная утечка kernel-объекта) |
| `QueryInformationJobObject` | НЕ ИСПОЛЬЗУЕТСЯ | — | `BOOL QueryInformationJobObject(HANDLE, JOBOBJECTINFOCLASS, LPVOID, DWORD, LPDWORD)` | отсутствует → невозможно подтвердить смерть членов задания (требование §3.4) |
| `OpenProcess` / `GetExitCodeProcess` | только в тестах R1.2 (L1855-1873) | тестовый код объявляет ad-hoc без argtypes | `HANDLE OpenProcess(DWORD, BOOL, DWORD)` / `BOOL GetExitCodeProcess(HANDLE, LPDWORD)` | runner не имеет собственного механизма проверки живости (нужен для fallback-контракта) |
| Toolhelp32 (`CreateToolhelp32Snapshot`, `Process32FirstW`, `Process32NextW`) | НЕ ИСПОЛЬЗУЕТСЯ | — | `HANDLE CreateToolhelp32Snapshot(DWORD, DWORD)`; `BOOL Process32FirstW/NextW(HANDLE, LPPROCESSENTRY32W)` | отсутствует → невозможно установить состав дерева для доказательства завершения |

**INVALID_HANDLE_VALUE:** `CreateJobObjectW` при отказе возвращает `NULL` (не `INVALID_HANDLE_VALUE`); `CreateToolhelp32Snapshot` возвращает `INVALID_HANDLE_VALUE` (`-1` как HANDLE) при отказе — оба правила фиксируются в адаптере (§ WINDOWS_API_AUDIT).

**use_last_error:** флаг установлен, но `ctypes.get_last_error()` не вызывается НИ РАЗУ во всём runner'е — диагностический канал мёртв. Плюс: `ctypes.get_last_error` существует ТОЛЬКО на Windows (в `Lib/ctypes/__init__.py` импортируется внутри `if _os.name == "nt"`) — адаптер обязан маршрутизировать его через инъекционный hook (проверено в песочнице: на POSIX 3.12.16 `hasattr(ctypes, "get_last_error") == False`).

---

## 5. Перечень конкретных дефектов R1.3 (следствие аудита)

| ID | Дефект | FIX | Серьёзность |
|---|---|---|---|
| D-01 | Отсутствуют argtypes/restype всех kernel32-вызовов; HANDLE `c_int`-усечение на x64 (потеря handle, ложные NULL, утечки) | FIX-01 | CRITICAL |
| D-02 | `use_last_error=True` задан, но код ошибки никогда не снимается — диагностика невозможна | FIX-01 | HIGH |
| D-03 | kernel32 открывается заново в каждом вызове; объявления дублируются/рассыпаны | FIX-01 | MEDIUM |
| D-04 | `_windows_terminate_job` True → `group_terminated=True` БЕЗ подтверждения смерти членов (ложное подтверждение) | FIX-02 | CRITICAL |
| D-05 | Отказы Create/Set/Assign/Terminate/Close молча понижаются до fallback/None — «job unavailable» без причины и кода | FIX-01/02 | HIGH |
| D-06 | `default_exec_fn`: неожиданное исключение `communicate()` (не Timeout/Interrupt) оставляет живое дерево И job-handle без контроля (утечка HANDLE) | FIX-02/05 | HIGH |
| D-07 | Штатное завершение: KILL_ON_JOB_CLOSE тихо убивает переживших pytest членов — скрытый kill без диагностики | FIX-02 | MEDIUM |
| D-08 | `CloseHandle` без проверки и без идемпотентности — двойное закрытие возможно, отказ невидим | FIX-05 | HIGH |
| D-09 | Fallback taskkill: rc/stdout/stderr/timeout/ошибка запуска выбрасываются; «rc=0» не является доказательством смерти дерева; отсутствие механизма проверки живости | FIX-03 | CRITICAL |
| D-10 | Нет подтверждения смерти сирот, чей промежуточный родитель умер до снимка (W04/W18) | FIX-02/04 | HIGH |
| D-11 | Повторный cleanup не защищён (нет идемпотентного владельца job-handle) | FIX-05 | MEDIUM |
| D-12 | Тестов объявлений/ lifecycle/ fallback-диагностики нет вовсе (mock-двойников адаптера нет) | FIX-01/02/03/05 | HIGH |

## 6. Что НЕ является дефектом и не меняется

* POSIX-механика групп (см. §3.2) — проходит собственные тесты, не переписывается (FIX-06).
* Pass-floor значения и классы — не изменяются (FIX-07, OI-3).
* SCHEMA_VERSION=3, статусы, exit-коды, приоритеты — не изменяются (FIX-07).
* Контракт ExecFn (`returncode None == TIMEOUT`) — сохраняется.
* Политика кешей/отчётов (не удалять, не перезаписывать, писать вне дерева) — сохраняется.

## 7. Вывод PHASE A

Windows process lifecycle в baseline реализован на «минимальном» ctypes без объявлений, без диагностики и без доказательств завершения: восемь подтверждённых дефектов (D-01..D-12), три из них критические. Требуется точечная переработка Windows-контура (`default_exec_fn` + функции `_windows_*`) с сохранением POSIX-механики и всего контракта runner'а. Полный аудит WinAPI-объявлений — `HE_P16_R1_3_WINDOWS_API_AUDIT.md`; выбранная архитектура — §PHASE B в `HE_P16_R1_3_CORRECTION_REPORT.md`.
