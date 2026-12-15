# HE-P16 R1.3 — WINDOWS API AUDIT (полный аудит объявлений kernel32)

**Пакет:** HE_P16_R1_3 (FIX-01, задание §2). Дата: 2026-12-15.
**База:** `6e3c539…` (baseline §1 `HE_P16_R1_3_BASELINE_AUDIT.md`).

---

## 1. Правила, которым обязан следовать адаптер (задание §2)

1. HANDLE — pointer-sized тип (`ctypes.wintypes.HANDLE` == `c_void_p`) на 32- и 64-битной Windows; усечение НЕ допускается; неявный `c_int` для pointer-sized возвращаемых значений ЗАПРЕЩЁН.
2. Все `argtypes` и `restype` объявлены ДО первого вызова соответствующего API.
3. Одно объявление одной функции ровно в одном месте репозитория (единый адаптер), повторных несовместимых объявлений нет.
4. Ошибочные возвращаемые значения обрабатываются явно; диагностика с кодом WinAPI-ошибки сохраняется.
5. Ошибки не подавляются так, чтобы runner объявлял процесс завершённым без подтверждения.
6. `ctypes.WinDLL("kernel32", use_last_error=True)` создаётся ОДИН раз (синглтон); DLL не переоткрывается в каждом вызове.
7. GetLastError: снимается через `ctypes.get_last_error()` НЕМЕДЛЕННО после вызова (до любых промежуточных вызовов ctypes). Ограничение платформы: `ctypes.get_last_error` существует только на Windows — на POSIX адаптер использует инъекционный hook (для контролируемых тестов), и реальный код ошибки возможен только на nt.

## 2. Точные прототипы (по документации WinAPI) и решения адаптера

| Функция | Точный prototype (WinAPI) | argtypes (адаптер R1.3) | restype | NULL / INVALID_HANDLE_VALUE | Правило ошибки |
|---|---|---|---|---|---|
| `CreateJobObjectW` | `HANDLE CreateJobObjectW(LPSECURITY_ATTRIBUTES lpJobAttributes, LPCWSTR lpName)` | `(wintypes.LPVOID, wintypes.LPWSTR)` | `wintypes.HANDLE` | возвращает `NULL` (0) при отказе; `INVALID_HANDLE_VALUE` НЕ возвращает (не применим) | `0` → отказ; код `GetLastError` (типично 87/5) в диагностику стадии `create` |
| `SetInformationJobObject` | `BOOL SetInformationJobObject(HANDLE hJob, JOBOBJECTINFOCLASS JobObjectInformationClass, LPVOID lpJobObjectInformation, DWORD cbJobObjectInformationLength)` | `(wintypes.HANDLE, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD)` | `wintypes.BOOL` | hJob==NULL → отказ (без вызова смысла нет; проверяется на стороне адаптера) | `FALSE` → отказ; код в диагностику стадии `set_limits` |
| `AssignProcessToJobObject` | `BOOL AssignProcessToJobObject(HANDLE hJob, HANDLE hProcess)` | `(wintypes.HANDLE, wintypes.HANDLE)` | `wintypes.BOOL` | оба HANDLE обязательны; NULL недопустим | `FALSE` → отказ; типичные коды: 5 (`ERROR_ACCESS_DENIED`, вложенный Job без `SILENT_BREAKAWAY_OK`), 6 (`ERROR_INVALID_HANDLE`) — фиксируются стадией `assign` |
| `TerminateJobObject` | `BOOL TerminateJobObject(HANDLE hJob, UINT uExitCode)` | `(wintypes.HANDLE, wintypes.UINT)` | `wintypes.BOOL` | NULL → отказ | `FALSE` → отказ (код в диагностику); **TRUE ≠ подтверждение смерти членов** — подтверждение см. §4 |
| `QueryInformationJobObject` | `BOOL QueryInformationJobObject(HANDLE hJob, JOBOBJECTINFOCLASS JobObjectInformationClass, LPVOID lpJobObjectInformation, DWORD cbJobObjectInformationLength, LPDWORD lpReturnLength)` | `(wintypes.HANDLE, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD, wintypes.LPDWORD)` | `wintypes.BOOL` | NULL → отказ; lpReturnLength может быть NULL (обязательный выходной буфер задан) | `FALSE` → механизм подтверждения недоступен (диагностика); подтверждение через счётчик НЕ заявляется |
| `CloseHandle` | `BOOL CloseHandle(HANDLE hObject)` | `(wintypes.HANDLE,)` | `wintypes.BOOL` | NULL → отказ (не вызывается) | `FALSE` → отказ с кодом (типично 6 `ERROR_INVALID_HANDLE`) — НЕ глотается, попадает в `close_error` |
| `OpenProcess` | `HANDLE OpenProcess(DWORD dwDesiredAccess, BOOL bInheritHandle, DWORD dwProcessId)` | `(wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)` | `wintypes.HANDLE` | `NULL` при отказе; `INVALID_HANDLE_VALUE` НЕ возвращает | коды: 87 (нет процесса/невалидный pid), 5 (ACCESS_DENIED — защищённый процесс). Открытый handle закрывается ВСЕГДА (try/finally) |
| `GetExitCodeProcess` | `BOOL GetExitCodeProcess(HANDLE hProcess, LPDWORD lpExitCode)` | `(wintypes.HANDLE, POINTER(wintypes.DWORD))` | `wintypes.BOOL` | NULL → отказ | `FALSE` → «живость недоказуема» → консервативно «жив» |
| `CreateToolhelp32Snapshot` | `HANDLE CreateToolhelp32Snapshot(DWORD dwFlags, DWORD th32ProcessID)` | `(wintypes.DWORD, wintypes.DWORD)` | `wintypes.HANDLE` | **возвращает `INVALID_HANDLE_VALUE`** (= `HANDLE(0xFFFFFFFF_FFFFFFFF)` в x64-интерпретации; сравнение по значению `-1`/`HANDLE(-1).value`) при отказе; `ERROR_NO_MORE_FILES` при пустом снимке — НЕ отказ | отказ → snapshot-механизм недоступен (диагностика), доказательства через снимок НЕ заявляются |
| `Process32FirstW` | `BOOL Process32FirstW(HANDLE hSnapshot, LPPROCESSENTRY32W lppte)` | `(wintypes.HANDLE, POINTER(PROCESSENTRY32W))` | `wintypes.BOOL` | handle снимка обязателен | `FALSE` + `ERROR_NO_MORE_FILES(18)` = конец перечисления (норма); прочие коды — диагностика |
| `Process32NextW` | `BOOL Process32NextW(HANDLE hSnapshot, LPPROCESSENTRY32W lppte)` | `(wintypes.HANDLE, POINTER(PROCESSENTRY32W))` | `wintypes.BOOL` | как выше | как выше |

## 3. Структуры (layouts, размеры по Windows ABI — единственный контекст исполнения)

| Структура | Поля (адаптер) | sizeof x64 (Windows ABI) |
|---|---|---|
| `IO_COUNTERS` | 8 × `c_ulonglong` (Read/Write/Other OperationCount, …TransferCount) | 48 |
| `JOBOBJECT_BASIC_LIMIT_INFORMATION` | `LARGE_INTEGER`×2, `DWORD` LimitFlags, `SIZE_T`×2, `DWORD` ActiveProcessLimit, `SIZE_T` Affinity, `DWORD` PriorityClass, `DWORD` UILimit | 64 |
| `JOBOBJECT_EXTENDED_LIMIT_INFORMATION` | Basic + IO_COUNTERS + `SIZE_T`×4 | 144 |
| `JOBOBJECT_BASIC_ACCOUNTING_INFORMATION` | `LARGE_INTEGER`×4 (TotalUserTime, TotalKernelTime, ThisPeriodTotalUserTime, ThisPeriodTotalKernelTime), `DWORD`×4 (TotalPageFaultCount, TotalProcesses, ActiveProcesses, TotalTerminatedProcesses) | 48 |
| `PROCESSENTRY32W` | `DWORD` dwSize/cntUsage/th32ProcessID/th32ModuleID/cntThreads/th32ParentProcessID/dwFlags, `ULONG_PTR` th32DefaultHeapID (`c_size_t` — pointer-sized), `LONG` pcPriClassBase, `WCHAR[260]` szExeFile | 568 |

Выравнивание — натуральное (ctypes соответствует C-раскладке); `LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE (0x00002000)`; класс информации: `JobObjectExtendedLimitInformation = 9`, `JobObjectBasicAccountingInformation = 1`.

**Ограничение платформы (честно, проверено в песочнице):** ширина `wintypes.DWORD`/`BOOL` (`c_ulong`/`c_long`) и `c_wchar` зависит от хостовой платформы: на Linux (LP64) они 8/8/4 байта, на Windows — 4/4/2 байта. Объявления адаптера корректны ИМЕННО под Windows ABI — единственный контекст, где ctypes-вызовы реально исполняются (`ctypes.sizeof` структур совпадает с WinAPI-размерами только на Windows; это проверяется Windows-тестами W-матрицы). На POSIX таблица объявлений используется как тестовая метадата; типы HANDLE (c_void_p) платформенно-независимы.

## 4. Семантика доказательств (контракт R1.3)

1. `TerminateJobObject == TRUE` — ТОЛЬКО инициация завершения. Подтверждение смерти членов — ограниченный опрос `QueryInformationJobObject(JobObjectBasicAccountingInformation)`, критерий `ActiveProcesses == 0`.
2. Если счётчик недоступен (`FALSE`) или не достигает 0 в лимите — `group_terminated=False` (консервативно) + попытка пер-PID-проверки через `OpenProcess/GetExitCodeProcess` по captured-PID.
3. `taskkill rc==0` — НЕ доказательство. Доказательство — пер-PID-проба + замыкание по снимку Toolhelp (сироты на Windows НЕ пере-родительятся: `th32ParentProcessID` сохраняет исходный PID умершего родителя).
4. `OpenProcess` ACCESS_DENIED → консервативно «жив» (нельзя заявлять смерть без доказательства).
5. PID-reuse: окно верификации — секунды после kill; риск повторного использования PID в этом окне ничтожен, но не нулевой: ограничение документировано в диагностике (`pid_reuse_caveat=true`) и отчётах.
6. Каждый успешно созданный HANDLE имеет единственного владельца: hjob — `_WindowsJob`; handle снимка — локальный owner с `try/finally`; probe-handle — открывается и закрывается внутри одного вызова; `proc.handle` — владелец `subprocess.Popen` (runner только заимствует для Assign, не дублирует и не закрывает).

## 5. Ограничения аудита (честно)

* Аудит выполнен статически (исходники + документация WinAPI) и тестами объявлений на контролируемом адаптере; **реальное поведение kernel32 на x64 Windows не исполнялось в песочнице поставки** (Linux) — прямая приёмка объявлений на Windows остаётся за владельцем (W-матрица, `HE_P16_R1_3_WINDOWS_ACCEPTANCE_REPORT.md`). G2 подтверждается частично (код + тесты), G5 — NOT RUN (допускается заданием §14).
* Значения `sizeof` структур сверены программно в тестах объявлений (независимый пересчёт полей), не «на глаз».
