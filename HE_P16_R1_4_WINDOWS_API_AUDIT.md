# HE-P16 R1.4 — WINDOWS API AUDIT

**Дата:** 2026-12-15. Предмет: полнота и корректность WinAPI-поверхности R1.4 (объявления, структуры, коды ошибок, семантика возвратов). База: R1.3-адаптер (11 функций) + R1.4 (+4 функции Thread-API).

---

## 1. Полная таблица прототипов kernel32 (R1.4: 15 функций)

Единственное место объявлений — `_KERNEL32_PROTOTYPES` (`scripts/run_regression.py`); применяются адаптером РОВНО ОДИН раз при создании (синглтон `_kernel32()`); HANDLE — `wintypes.HANDLE` (c_void_p, pointer-sized): усечение на x64 исключено.

| Функция | argtypes | restype | Назначение в lifecycle | Семантика отказа |
|---|---|---|---|---|
| CreateJobObjectW | (LPVOID, LPWSTR) | HANDLE | создание задания ДО spawn | NULL (0) + GetLastError |
| SetInformationJobObject | (HANDLE, DWORD, LPVOID, DWORD) | BOOL | KILL_ON_JOB_CLOSE до spawn | FALSE + GetLastError |
| AssignProcessToJobObject | (HANDLE, HANDLE) | BOOL | назначение SUSPENDED-процесса до Resume | FALSE + GetLastError |
| TerminateJobObject | (HANDLE, UINT) | BOOL | запрос завершения членов | FALSE + GetLastError (TRUE ≠ подтверждение смерти) |
| QueryInformationJobObject | (HANDLE, DWORD, LPVOID, DWORD, LPDWORD) | BOOL | ActiveProcesses (доказательство) | FALSE + GetLastError; None-канал в diag |
| CloseHandle | (HANDLE,) | BOOL | закрытие job/thread/snapshot/probe | FALSE + GetLastError (фиксируется, не глотается) |
| OpenProcess | (DWORD, BOOL, DWORD) | HANDLE | пер-PID проба | NULL; ERROR_ACCESS_DENIED (5) = «существование не опровергнуто» |
| GetExitCodeProcess | (HANDLE, DWORD*) | BOOL | STILL_ACTIVE-проверка | FALSE + GetLastError |
| CreateToolhelp32Snapshot | (DWORD, DWORD) | HANDLE | снимки процессов (0x2) и потоков (0x4) | INVALID_HANDLE_VALUE (0xFFFFFFFF…) — правило этого API |
| Process32FirstW / Process32NextW | (HANDLE, PROCESSENTRY32W*) | BOOL | перечисление процессов | FALSE; ERROR_NO_MORE_FILES — норма |
| **OpenThread (R1.4)** | (DWORD, BOOL, DWORD) | HANDLE | доступ к первичному потоку (THREAD_SUSPEND_RESUME=0x2) | NULL + GetLastError |
| **ResumeThread (R1.4)** | (HANDLE,) | DWORD | возобновление первичного потока | **(DWORD)-1** = отказ (не NULL!); успех — предыдущий счётчик приостановок (свежий CREATE_SUSPENDED: ожидается ровно 1) |
| **Thread32FirstW / Thread32NextW (R1.4)** | (HANDLE, THREADENTRY32W*) | BOOL | поиск первичного потока по th32OwnerProcessID | FALSE; ERROR_NO_MORE_FILES — норма |

Канал ошибок: `ctypes.WinDLL("kernel32", use_last_error=True)`; GetLastError снимается НЕМЕДЛЕННО после вызова (`_winapi_get_last_error`); код `_WINAPI_ERROR_EXCEPTION = -1` — отказ уровня ctypes (API не выполнен), никогда не маскируется; `_winapi_format_error` даёт человекочитаемую форму (nt: FormatError; POSIX: без RuntimeException).

## 2. Структуры

| Структура | sizeof (x64) | Критичные поля |
|---|---|---|
| JOBOBJECT_BASIC_LIMIT_INFORMATION | 64 | LimitFlags (DWORD) — ТОЛЬКО JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE (0x2000) |
| IO_COUNTERS | 48 | — |
| JOBOBJECT_EXTENDED_LIMIT_INFORMATION | 144 | передаётся SetInformationJobObject(9) |
| JOBOBJECT_BASIC_ACCOUNTING_INFORMATION | 48 | **ActiveProcesses (DWORD)** — источник доказательства; TotalProcesses/TotalTerminatedProcesses — диагностика |
| PROCESSENTRY32W | 568 | th32ProcessID/th32ParentProcessID (DWORD); th32DefaultHeapID — ULONG_PTR (c_size_t, pointer-sized) |
| **THREADENTRY32W (R1.4)** | **28** | dwSize/cntUsage/th32ThreadID/th32OwnerProcessID (DWORD), tpBasePri/tpDeltaPri (LONG), dwFlags (DWORD); dwSize обязан инициализироваться sizeof перед каждым вызовом |

## 3. Ключевые семантические решения R1.4 (с обоснованием)

1. **ResumeThread возвращает DWORD, а не HANDLE.** Отказ — (DWORD)-1 (0xFFFFFFFF), а не NULL; адаптер возвращает (None, GetLastError) при 0xFFFFFFFF и (prev_count, 0) иначе. Значение prev_count проверяется на ==1: у свежего CREATE_SUSPENDED-процесса счётчик приостановок первичного потока равен 1; 0 или >1 означает нарушение модели (поток уже исполнялся / лишние приостановки) → fail-closed (terminate suspended). Сравнение `prev == 0xFFFFFFFF` корректно: restype DWORD не даёт знаковой интерпретации.
2. **Поиск первичного потока однозначен.** У процесса, созданного с CREATE_SUSPENDED, до ResumeThread существует РОВНО ОДИН поток (первичный). Snapshot(TH32CS_SNAPTHREAD) + фильтр `th32OwnerProcessID == pid`: 0 найденных — процесс уже не существует; >1 — нарушение модели → отказ. Переиспользование PID в окне невозможно: runner держит process-handle.
3. **CreateToolhelp32Snapshot возвращает INVALID_HANDLE_VALUE, CreateJobObjectW — NULL.** Разные правила одного семейства — учтены раздельно (`create_snapshot` возвращает _INVALID_HANDLE_VALUE при отказе; `create_job` — 0).
4. **OpenThread-доступ.** THREAD_SUSPEND_RESUME (0x0002) достаточно для ResumeThread; процесс потомка того же пользователя — отказ не ожидается; любой отказ → terminate suspended + fail-closed (без исполнения кода).
5. **AssignProcessToJobObject на suspended-процессе.** Ядро добавляет процесс в задание независимо от состояния первичного потока; на Win8+ вложенное членство (runner во внешнем задании) поддержано; отказ (например, несовместимое внешнее задание на legacy) → fail-closed до Resume.
6. **ActiveProcesses — доказательство, не зависящее от PID.** Счётчик членов задания, хранится в ядре по handle задания; 0 после TerminateJobObject (или taskkill при назначенном задании) в пределах ограниченного опроса = TERMINATION_CONFIRMED; время подтверждения фиксируется (`confirmation_wait_sec`).
7. **BREAKAWAY_OK / SILENT_BREAKAWAY_OK никогда не устанавливаются.** LimitFlags = только KILL_ON_JOB_CLOSE: попытка потомка CreateProcess(CREATE_BREAKAWAY_FROM_JOB) отклоняется ядром (W18 — реальная проверка); потомок не может покинуть задание штатно.

## 4. Проверка объявлений (исполнение/тесты)

* **Статика (обе платформы):** C5 — полнота таблицы (15 функций), pointer-sized HANDLE (`wt.HANDLE is c_void_p`), запрет неявного c_int/c_uint для restype, ResumeThread → DWORD, состав THREADENTRY32W; применение объявлений к библиотеке ровно один раз.
* **Двойник (Linux-стенд, оркестрация):** C6/C7/C8 — вызовы через адаптер с точными аргументами, коды ошибок в диагностике, баланс HANDLE.
* **Реальное исполнение x64 Windows (структуры/ABI/вызовы/потоки):** W00 (sizeof), W01–W30 — **NOT RUN** в среде поставки (Linux; Windows недоступна) — см. WINDOWS_ACCEPTANCE_REPORT. Никакие Linux/mock результаты не заявлены как платформенная приёмка.
