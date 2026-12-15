# HE-P16 R1.3 — HANDLE LIFECYCLE REPORT (FIX-05)

**Дата:** 2026-12-15. База: `6e3c539…`. Метод: статический аудит владения + тесты контролируемого счётчика открытых/закрытых HANDLE (двойник kernel32) + реальный Windows smoke test — **NOT RUN** (владелец; см. WINDOWS_ACCEPTANCE_REPORT §4).

---

## 1. Реестр владения HANDLE (каждый HANDLE имеет владельца — требование 1)

| HANDLE | Кто создаёт | Владелец | Освобождение | Гарантия |
|---|---|---|---|---|
| `hjob` (Job Object) | `_Kernel32Adapter.create_job()` из `_windows_setup_job_object` | `_WindowsJob` (единственный) | `close()` — идемпотентно; вызывается из `default_exec_fn` явным путём И `finally` | ровно один фактический CloseHandle; при частичном отказе (Set/Assign) закрывается внутри setup; отказ CloseHandle → close_ok/close_error |
| `hjob` при отказе Set/Assign | там же | `_WindowsJob` | `job.close()` в ветках отказа setup | без утечки (тесты C6 set_limits/assign) |
| handle снимка Toolhelp32 | `_windows_snapshot_process_table` | локальная переменная функции | `finally: close_handle(snapshot)` | закрывается при любом исходе, включая отказ перечисления; отказ CloseHandle → в error-строку (не теряется) |
| probe-handle (`OpenProcess`) | `_windows_probe_alive` | локальная переменная итерации | `finally` внутри той же итерации | каждый открытый закрывается немедленно; отказ → `close_failures` в diag |
| `proc.handle` | `subprocess.Popen` | `subprocess.Popen` | сам Popen | runner ТОЛЬКО заимствует для Assign (int(proc.handle)); не дублирует, не закрывает (документировано в докстринге адаптера) |
| handle taskkill-процесса | `subprocess.run` | subprocess | сам subprocess.run | n/a |

## 2. Порядок освобождения (требование 5 — не раньше завершения зависимой операции)

1. Assign использует `proc.handle` немедленно после создания — до каких-либо освобождений.
2. `TerminateJobObject(hjob)` → опрос счётчика по hjob → пер-PID пробы → пост-замыкание → **только затем** `job.close()` (KILL_ON_JOB_CLOSE — последний рубеж). В timeout/Ctrl+C путях закрытие происходит в `finally` после `_kill_process_tree`, который завершил все hjob-операции.
3. Probe-handle закрывается сразу после `GetExitCodeProcess` того же pid — до следующей пробы.
4. Снимок закрывается до разбора таблицы... точнее: перечисление завершено → `finally` закрывает снимок → таблица возвращается (порядок: close после последнего Process32Next — корректный, документированный порядок Toolhelp32).

## 3. Сценарная проверка утечек (требование: сценарии §6 задания)

| Сценарий | HANDLE-поведение | Тест-доказательство |
|---|---|---|
| Успешное создание Job | open(job) → … → close(job) ×1 | C6 setup_success (balance=0, count CloseHandle==1) |
| Ошибка SetInformationJobObject | open → close внутри setup | C6 set_limits (closed=True, balance=0) |
| Ошибка AssignProcessToJobObject | open → close внутри setup | C6 assign (closed=True, balance=0) |
| Ошибка CreateJobObjectW | открывается НЕЧЕГО закрывать | C6 create (hjob=0; close() no-op) |
| Штатное завершение | явные leftovers-проверка + close | W01 (владелец); C6 e2e: balance=0 |
| timeout | terminate по hjob → пробы → close | C6 e2e (balance=0), W06 |
| Ctrl+C | kill_tree + close в finally; вторичный отказ не вытесняет KeyboardInterrupt | код-ревью + C6 повторный cleanup; Windows-ветка — W-прогоны владельца |
| Ошибка TerminateJobObject | fallback; hjob всё равно закрыт ровно один раз | W12 (владелец) |
| Повторный cleanup | второй close — no-op (closed=True) | C6 repeated (count==1), W08 |
| Отказ CloseHandle | close_error/close_ok зафиксированы; повторное close не выполняется | C6 close-failure; W15 |
| Снимок/пробы | balance проверяется в каждом C6/C7-сценарии | `fake_win_env.handle_balance()` в ассертах |

**Счётчик-тесты:** двойник `_FakeKernel32` ведёт `opened_handles`/`closed_handles`; `handle_balance()` включён в ассерты ключевых сценариев (C6: setup/confirmed/repeated/e2e; C7: probe/balance) — «открыто ровно столько, сколько закрыто» на каждом пути, включая пути отказов.

## 4. Реальный Windows smoke test с измерением количества HANDLE

**Статус: NOT RUN** (песочница — Linux). Протокол для владельца (воспроизводимый):

```powershell
# 1) Базовый счётчик HANDLE процесса Python до серии:
py -3.11 -c "import ctypes,os; print(ctypes.WinDLL('kernel32').GetProcessHandleCount(ctypes.windll.kernel32.GetCurrentProcess()))"
# 2) Серия: 20 повторов default_exec_fn с timeout (деревья parent+child+grandchild):
py -3.11 -m pytest scripts/tests/test_run_regression.py -k "w03 or w06 or w08" -q
# 3) Повторный замер GetProcessHandleCount в НОВОМ процессе не информативен;
#    измерять ВНУТРИ одного процесса вокруг серии (обёртка ниже).
```

Рекомендуемая обёртка (замер до/после серии в одном процессе):

```python
import ctypes
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.GetProcessHandleCount.argtypes = [ctypes.wintypes.HANDLE, ctypes.POINTER(ctypes.wintypes.DWORD)]
k32.GetProcessHandleCount.restype = ctypes.wintypes.BOOL
cnt = ctypes.wintypes.DWORD(0)
k32.GetProcessHandleCount(k32.GetCurrentProcess(), ctypes.byref(cnt))
before = cnt.value
# ... серия default_exec_fn (timeout + штатное завершение + повторный cleanup) ...
k32.GetProcessHandleCount(k32.GetCurrentProcess(), ctypes.byref(cnt))
after = cnt.value
print("handles before=%d after=%d delta=%d" % (before, after, after - before))
```

**Ограничения точности такого измерения (документируются честно):**
1. `GetProcessHandleCount` считает ВСЕ handle процесса (файлы, сокеты, пайпы, загруженные DLL-образы...) — дельта включает не-связанные с Job подсистемы (pytest открывает файлы, импортирует модули); нулевая дельта — сильное свидетельство, но НЕ формальное доказательство отсутствия утечки hjob.
2. Сборщик мусора CPython освобождает объекта-обёртки не немедленно: следите за `gc.collect()` перед замером `after`.
3. Внутренние кеши ctypes/библиотек могут добавлять handle при первом импорте — замерять после прогрева.
4. Критерий приёмки: дельта ≈ 0 (±шум не-связанных подсистем) на серии из ≥20 повторов с mixture timeout/штатный/повторный-cleanup; устойчивый рост — дефект, подлежащий коррекции в следующей поставке.

## 5. Выводы

* Владение HANDLE формализовано (реестр §1); каждый успешно созданный handle имеет единственного владельца и гарантированное освобождение (`finally`/`try-finally`/идемпотентный `close()`).
* Двойное закрытие невозможно (`closed`-флаг); потеря handle при исключении невозможна (`finally` на всех путях `default_exec_fn` + автозакрытие в setup-отказах).
* Отказ CloseHandle не исчезает: фиксируется в `close_ok/close_error` (job), `error` (снимок), `close_failures` (пробы) и попадает в предупреждение stderr-хвоста штатного пути.
* Контролируемые счётчики: во всех POSIX-runnable сценариях balance=0.
* Реальное измерение на Windows — NOT RUN, протокол и ограничения точности задокументированы (§4).
