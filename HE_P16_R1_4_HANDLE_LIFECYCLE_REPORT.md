# HE-P16 R1.4 — HANDLE LIFECYCLE REPORT

**Дата:** 2026-12-15. Предмет: полный реестр системных ресурсов Windows-lifecycle (задание §6): владение, передача, условия закрытия, защита от двойного закрытия/утечек.

---

## 1. Реестр ресурсов

| Ресурс | Создаёт | Владелец | Передача владения | Условия закрытия | Повторное закрытие |
|---|---|---|---|---|---|
| **Job HANDLE** | `adapter.create_job` (CreateJobObjectW) | `_WindowsJob` (единственный) | НЕТ (никогда не передаётся) | `close()` идемпотентно; вызывается владельцем на КАЖДОМ пути `default_exec_fn` (нормальный, timeout, Ctrl+C, BaseException, fail-closed до/после Resume — явные закрытия в fail-closed ветках + общий finally) | исключено: `closed`-флаг → фактический CloseHandle ровно один раз |
| **Process HANDLE** | `subprocess.Popen` | `subprocess.Popen` | НЕТ — runner заимствует `proc.handle` для Assign, не дублирует и не закрывает | Popen закрывает при сборке (`communicate`/`wait`/kill-reap); fail-closed путь завершает процесс (`terminate suspended`) до возврата | n/a (не владеем) |
| **Primary Thread HANDLE** | `adapter.open_thread` (OpenThread) | `_windows_resume_primary_process` (spawn-helper) | НЕТ (возвращается только отчёт: tid, счётчик) | finally внутри helper: ровно один CloseHandle на любом исходе (отказ OpenThread → закрытия нет — handle не открыт; отказ Resume → закрытие в finally) | исключено конструкцией try/finally |
| **Thread Snapshot HANDLE** | `adapter.create_snapshot(TH32CS_SNAPTHREAD)` | `_windows_find_primary_thread_id` | НЕТ | finally перечисления; отказ CloseHandle возвращает ошибку (tid=None) | исключено |
| **Process Snapshot HANDLE** | `adapter.create_snapshot(TH32CS_SNAPPROCESS)` | `_windows_snapshot_process_table` | НЕТ | finally перечисления; отказ CloseHandle → error-канал (снимок честно признаётся недоступным) | исключено |
| **OpenProcess HANDLE** (проба) | `adapter.open_process` | `_windows_probe_alive` | НЕТ | немедленно после GetExitCodeProcess (finally); отказ CloseHandle → счётчик close_failures в diag | исключено (по одному на pid) |
| **taskkill child handle** | `subprocess.run` | `_windows_run_taskkill` | НЕТ | сам `run` (self-contained) | n/a |
| **Pipe handles stdout/stderr** | Popen | Popen | НЕТ | Popen при communicate/закрытии | n/a |

## 2. Инварианты (проверяются тестами)

1. **Ровно один владелец на ресурс** — таблица выше; передача владения отсутствует.
2. **Закрытие на всех путях**: нормальное завершение (явный `job.close()`), timeout (`_safe_kill_tree` → `kill_tree` закрывает job в шаге 5; finally — идемпотентно), Ctrl+C (тот же путь), неожиданное исключение (тот же путь), fail-closed до spawn (закрытие внутри `_windows_create_job_pre_spawn` при отказе set; при отказе create закрывать нечего), отказ Assign/Resume (явное `job.close()` перед возвратом), Popen-отказ (закрытие job в except-ветке spawn).
3. **Отсутствие double-close**: `_WindowsJob.close()` — `closed`-флаг; thread-handle — try/finally; snapshot/probe — finally.
4. **Отказ CloseHandle не глотается**: job (close_ok/close_error + error_message), thread (resume_info.close_ok/close_error + error), snapshot (error-канал), probe (close_failures) — W16, C6, C7, W29.
5. **Ctrl+C/исключения**: `_safe_kill_tree` фиксирует вторичный отказ (`cleanup_error`, `CLEANUP_FAILED`), не обрывает доведение cleanup до возможного (KILL_ON_JOB_CLOSE — последний рубеж при отказе terminate: W21).
6. **Идемпотентность**: повторные `job.close()`/повторные kill-tree — no-op/безопасно (C6 repeated cleanup; W25).

## 3. Баланс HANDLE (доказательства)

* **Двойник-стенд (Linux, C5–C8):** `opened_handles == closed_handles` на каждом тесте (job + thread + snapshot + probe handles). Отдельно: `test_c8_thread_handle_closed_exactly_once` — 3 цикла запуска/завершения: ровно 3 OpenThread и 3 ResumeThread, баланс сходится; `test_c6_set_limits_failure...` — закрытие внутри create-pre-spawn без утечки.
* **Реальная Windows:** повторные циклы (W25 — 5 циклов), параллельные запуски (W26), частичный отказ close (W29 — отказ зафиксирован, фактическое закрытие выполнено). Прямого подсчёта системных HANDLE (SystemHandleInformation) runner не выполняет — см. ограничение и smoke-протокол ниже.

## 4. Ограничение измерения и smoke-протокол для владельца

Python/ctypes не даёт надёжного подсчёта HANDLE текущего процесса (Process32Only-counter в PROCESSINFO недоступен без GetProcessHandleCount: `GetProcessHandleCount(GetCurrentProcess(), &count)` — нативный счётчик существует, но не входит в stdlib-поверхность runner'а; включение в адаптер — расширение scope, отнесено в OPEN_ISSUES как опция). Владельцу предлагается smoke-протокол на целевой среде:

1. Запустить `py -3.11 -m pytest scripts/tests/test_run_regression.py -k "w25 or w08 or c8_thread" -v`.
2. Повторить 20 раз; между прогонами фиксировать Private Memory/handle count процесса pytest (Process Explorer: `python.exe` → Handles).
3. Ожидание: дельта handle после серии ≈ 0 (допустимы единичные колебания на системные события).
4. Расхождение → диагностика: diag-поля job/resume/probe закрывают ресурсные состояния каждого запуска.
