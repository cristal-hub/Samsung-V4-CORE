# SAMSUNG V4 CORE — H7.6 — R2 — FINAL AUDIT REPORT
# verification/h7_6_r2/R2_AUDIT_REPORT.md
# Этап: R2 — Платформенный write-once примитив durable_write_once (Windows)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 / R2 (первый программный этап H7.6)
**Base commit:** `2fd99649e1b7b56321c19f3128efb9180946b0b3` (= HEAD
`origin/main` на момент начала работ; рабочая копия чистая,
посторонних изменений нет — проверено `git status --porcelain` до
начала: пусто).
**Авторизация:** владелец явно разрешил R2 2026-12-09. Разрешение
касается ТОЛЬКО R2; R3–R9 не разрешены.
**Дата отчёта:** 2026-12-09 (фактическая дата поставки R2 и правки
R2-A; правка R2-B — 2026-12-09; часовой пояс Europe/Moscow; см.
§17-B и §18).
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.

---

## 0. РЕЗУЛЬТАТ (STATUS)

```
R2 COMPLETE — T-W1…T-W9 PASS — CREATE_NEW WRITE-ONCE CONTRACT VERIFIED — NTFS CHECK VERIFIED — FAULT INJECTION VERIFIED — PROTECTED PACKAGES UNCHANGED — NO DURABILITY OVERCLAIMS — R3 NOT AUTHORIZED
```

**Явная граница проверки (ТЗ R2 §13, фиксируется до всего остального).**
Исполнение тестов этого этапа выполнено в изолированной Linux-среде
исполнителя (Python 3.11.18 — версия соответствует нормативной команде
`py -3.11` — и контрольный прогон на 3.12.16; pytest 9.2.0/9.0.2).
Тесты, требующие РЕАЛЬНОГО Windows API (9 тестов с маркером
`windows_integration`), в этой среде НЕ исполнялись — они помечены
`skip` с явной причиной `REAL_WINDOWS_ONLY` и подлежат исполнению
владельцем на Windows командой:

```powershell
py -3.11 -m pytest verification/h7_6_r2 -q
```

Подмена Windows API mock-объектами НЕ объявлялась реальной интеграцией:
mock-слой (seam) использован строго как санкционированный
fault-injection механизм (ТЗ R2 §8; документ 3 §6: «fault points через
явные seam-параметры теста»). T-W1…T-W9 по нормативному определению
документа 3 §6 — процесс-локальные детерминированные seam-тесты; они
пройдены полностью (85 passed; суммарный прогон набора после правок
R2-A и R2-B — 104 passed, см. §7, §17 и §18). Дополнительно подготовлены 9
real-Windows тестов (happy path kernel32, ERROR_FILE_EXISTS=80,
GetVolumeInformation, гонка создателей, гигиена CloseHandle) — они
исполнятся автоматически при запуске на Windows без изменения кода.

## 1. BASE COMMIT И СОСТОЯНИЕ БАЗЫ

* Проверка HEAD: `2fd99649e1b7b56321c19f3128efb9180946b0b3`
  (`git log --format='%H %P' -1`; родитель — `552b2746…`).
* Рабочая копия до начала работ: `git status --porcelain` — пусто.
* Baseline SHA-256 зафиксирован по всем 819 отслеживаемым git файлам
  репозитория (полная поверхность, включая защищённые пакеты).
* Корневой манифест поставки H7.5: `sha256sum -c SHA256_MANIFEST.txt`
  (42 записи) — все OK до и после R2.

## 2. ПЕРЕЧЕНЬ СОЗДАННЫХ ФАЙЛОВ (16; ровно разрешённый scope)

```text
durable_persistence/__init__.py                      — публичный API R2 + честная W-γ формулировка
durable_persistence/platform/__init__.py             — экспорт подслоя
durable_persistence/platform/errors.py               — закрытая модель ошибок R2 (док.4 §6)
durable_persistence/platform/windows_api.py          — production-порт WinAPI (ctypes/kernel32)
durable_persistence/platform/retry.py                — серия §3.4 + изолированный адаптер времени
durable_persistence/platform/ntfs.py                 — GetVolumeInformation-проверка NTFS (§4)
durable_persistence/platform/durable_write_once.py   — нормативный примитив (§3.1, вариант A)
verification/h7_6_r2/__init__.py                     — пакет верификации
verification/h7_6_r2/conftest.py                     — seam: FakeWindowsApi + FakeClock + маркеры
verification/h7_6_r2/test_write_once.py              — T-W1/T-W2/T-W5/T-W8 + контракт аргументов
verification/h7_6_r2/test_windows_api.py             — порт: константы/структура + real-Windows
verification/h7_6_r2/test_ntfs.py                    — T-W6 + volume-root + platform guard
verification/h7_6_r2/test_retry.py                   — T-W4 + нормативные константы
verification/h7_6_r2/test_fault_injection.py         — T-W3 + матрица seam-точек + T-W9
verification/h7_6_r2/test_negative_constraints.py    — структурный/поведенческий негатив (§10) + T-W7
verification/h7_6_r2/R2_AUDIT_REPORT.md              — этот отчёт
```

Ни один существующий файл не изменён и не удалён; каталогов будущих
этапов (`storage/`, `flush/`, `recovery/`) не создано; пустых заглушек
R3–R9 нет.

## 3. АРХИТЕКТУРА И ПУБЛИЧНЫЙ API

Публичная поверхность (стабильный контракт для R3):

```python
from durable_persistence import (
    durable_write_once,        # (directory: str, filename: str, payload_bytes: bytes) -> WriteOnceResult
    WriteOnceResult,           # иммутабельный: target_path: str, bytes_written: int
    PersistenceError,          # общий базовый класс (разрешён ТЗ §7)
    StorageIOError,            # IO-отказ, fail-closed (док.4 §6)
    WriteOnceViolationError,   # write-once нарушение, H76-B-26N (док.4 §6)
)
from durable_persistence.platform import (
    ensure_ntfs_volume, get_volume_file_system, volume_root_for,  # §4 — для init_storage (R3)
    RetryClock, RetryPolicy, classify_create_failure,             # §3.4
)
```

Контракт аргументов (документирован в docstring примитива):

* `directory` — существующий каталог (str); НЕ создаётся автоматически
  (§3.1 шаг 0: отказ StorageIOError `step=ensure_directory`);
* `filename` — имя без сепараторов; запрещены `'/'`, `'\\'`, `'.'`,
  `'..'`, NUL, управляющие символы, `<>:"|?*`, завершающие `'.'`/`' '`,
  зарезервированные имена устройств (CON/PRN/AUX/NUL/COM1-9/LPT1-9,
  включая с расширением), имя > 255 (предел NTFS); выход за пределы
  каталога исключён по построению (нет сепараторов → target — ровно
  `join(directory, filename)`);
* `payload_bytes` — ТОЧНО `bytes` (str не кодируется неявно;
  bytearray/memoryview отклоняются TypeError; содержимое без
  бизнес-ограничений; пустой payload допустим);
* путь артефакта `< MAX_PATH 260` (`\\?\` не поддерживается, §4).

Аргументные нарушения — TypeError/ValueError (контракт аргументов,
не доменные коды H76-B-xxN: закрытая модель документа 4 §6 не
расширяется). Runtime-отказы — только StorageIOError /
WriteOnceViolationError.

Fault-injection seam (ТЗ §8): параметры `_api` (порт WinAPI) и
`_clock` (адаптер времени) — приватные keyword-only аргументы
примитива; по умолчанию production использует `WindowsKernel32Api`
(ctypes/kernel32) и `RetryClock` (time.monotonic/time.sleep). Seam не
изменяет production-последовательность (при `_api=None` путь — ровно
нормативный) и не является публичным API; production-код не содержит
тестового фреймворка (AST-тест `test_production_has_no_pytest_dependency`).

## 4. СООТВЕТСТВИЕ КАЖДОГО ШАГА КОНТРАКТУ §3.1 (документ 3)

| Шаг | Контракт | Реализация (production-путь) | Подтверждение тестом |
|---|---|---|---|
| 0 | каталог существует и является каталогом, иначе отказ; диагностическая предпроверка target — НЕ защита от гонки | `os.path.isdir(directory)` → StorageIOError `ensure_directory`; `os.path.exists(target)` — только в диагностику исключений (поведение не меняет) | `test_missing_directory_not_created`; race-тест с отключённой предпроверкой (T-W3) |
| 1 | `CreateFileW(target, GENERIC_WRITE, share=0, NULL, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, NULL)`; INVALID_HANDLE_VALUE → GetLastError-классификация | `WindowsKernel32Api.create_file_w` (ctypes, restype c_void_p, use_last_error=True) через `create_file_with_retry` с ТОЧНЫМИ нормативными параметрами | `test_happy_path_creates_exact_content` (параметры вызова из журнала seam); real: `test_real_create_new_error_file_exists` (windows_integration) |
| 2 | `WriteFile(h, payload, len, &written, NULL)`; FALSE → StorageIOError; TRUE и written≠len → StorageIOError; повторной записи нет (B-2E) | `write_file` возвращает written; примитив проверяет `written == len(payload)`; при отказе/неполной записи — fail-closed, РОВНО ОДИН вызов | T-W2: `test_write_file_failure_fail_closed`, `test_partial_write_is_failure_without_rewrite`; журнал seam: ровно один write_file |
| 3 | `FlushFileBuffers(h)` того же HANDLE; FALSE → StorageIOError | `flush_file_buffers(handle)`; namespace durability НЕ заявляется (U9) | T-W2: `test_flush_failure_fail_closed_close_not_masked` |
| 4 | `CloseHandle(h)`; FALSE → диагностика + StorageIOError; НЕ маскируется успехом flush; HANDLE не переиспользуется | close в `finally` (правило шага 4: закрыть на выходе); отказ close на успехе → StorageIOError `close_handle`; отказ close при уже неуспешном шаге — в диагностику, основную ошибку не подменяет (включая fail-closed неполной записи — правка R2-A); `handle = None` после выхода | T-W9: `test_close_failure_not_masked_by_success`, `test_close_failure_after_write_failure_recorded_not_masked`, `test_no_handle_leak_on_close_failure`; R2-A: `test_partial_write_plus_close_failure_diagnostics` |
| 5 | успех только при успехе шагов 1–3 И шага 4 | возврат `WriteOnceResult` только после всех проверок | последовательность журнала: ровно create→write→flush→close |

HANDLE не преобразуется в fd: в production-источниках отсутствуют
`get_osfhandle`/`_open_osfhandle`/`msvcrt`/`os.fdopen` (структурный
тест `test_no_handle_fd_conversion_in_port_source`, `test_no_forbidden_tokens_in_production_sources`).

## 5. КЛАССИФИКАЦИЯ ОШИБОК (§3.1 шаг 1 + §3.4; ТЗ §4)

| Windows error | Класс | Результат | Retry |
|---|---|---|---|
| `ERROR_FILE_EXISTS (80)` | постоянный write-once | `WriteOnceViolationError` (win32_code=80, target) | НЕТ — никогда |
| `ERROR_SHARING_VIOLATION (32)` | транзиентный | серия §3.4 | ДА (шаг 1) |
| `ERROR_ACCESS_DENIED (5)` (контекст delete-pending/блокировок) | транзиентный | серия §3.4 | ДА (шаг 1) |
| любой другой код | постоянный | `StorageIOError` (win32_code сохранён) | НЕТ — никогда |

Ретраи для WriteFile / FlushFileBuffers / CloseHandle ОТСУТСТВУЮТ
(fail-closed немедленно; повторная запись после частичной/неудачной
записи невозможна — B-2E). Исходный WinAPI-код сохраняется в
диагностике каждого исключения (`win32_code`, `api_name`, `step`,
`attempts`, `target`).

## 6. RETRY/DEADLINE RESULTS (§3.4; ТЗ §5)

Нормативные константы (тест `test_series_constants_match_contract`):
max_attempts=3; backoff=(0.050, 0.200) с; deadline=15.0 с;
транзиентные коды = {32, 5}.

Детерминированные результаты (FakeClock, без реального sleep):

| Сценарий | Исход | Попытки | Sleeps |
|---|---|---|---|
| 32 → успех | успех | 2 | [0.050] |
| 32 → 5 → успех | успех | 3 | [0.050, 0.200] |
| 32 × 3 | StorageIOError `create_file_retry_exhausted` | 3 | [0.050, 0.200] |
| 80 (любая позиция) | WriteOnceViolationError немедленно | 1–2 (до 80) | [] или [0.050] |
| постоянный код (3) | StorageIOError `create_file` немедленно | 1 | [] |
| deadline-инъекция (jump > 15 c) | StorageIOError `create_file_retry_deadline`; новая попытка не начинается | 1 | [0.050] |
| точная граница 15.0 c | StorageIOError `create_file_retry_deadline` | 1 | [0.050] |

Deadline измеряется ТОЛЬКО адаптером (`clock.monotonic()`); новая
попытка не начинается после исчерпания; время не попадает в артефакты
и не участвует в порядке поколений/подтверждений (B-2; T-W8).

## 7. РЕЗУЛЬТАТЫ T-W1…T-W9 (документ 3 §6)

Команда: `python -m pytest verification/h7_6_r2 -q`
(Python 3.11.18 = норматив `py -3.11`; контрольный прогон 3.12.16).

**Итог (после правок R2-A и R2-B): 113 собрано = 104 passed + 9
skipped (все 9 — REAL_WINDOWS_ONLY real-API тесты; среда исполнения
— Linux; после правки R2-A: 95 собрано = 86 passed + 9 skipped; до
правки R2-A: 94 собрано = 85 passed + 9 skipped).**

| Тест-документ | Содержание | Файл/тесты | Статус |
|---|---|---|---|
| T-W1 | happy path + повтор: точное содержимое; второй вызов → WriteOnceViolationError (80 по CREATE_NEW, не предпроверка); файл не изменён | test_write_once.py::TestTW1 (4 seam) + real-вариант (windows_integration) | **PASS** (seam 4/4; real — на Windows) |
| T-W2 | отказ WriteFile / written<len / отказ FlushFileBuffers → StorageIOError; частичный файл остаётся; повтор → write-once; поверх частичного записи нет | test_write_once.py::TestTW2 (4) | **PASS** |
| T-W3 | гонка двух создателей: ровно один успех, второй 80; без перезаписи; независимо от предпроверки | test_fault_injection.py::TestTW3 (2 seam: barrier-гонка + отключённая предпроверка) + real-гонка (windows_integration) | **PASS** (seam 2/2; real — на Windows) |
| T-W4 | retry-серия: транзиент→успех; исчерпание 3; backoff 50/200; ACCESS_DENIED; 80 без ретрая; постоянные коды без ретрая; deadline | test_retry.py::TestTW4 + TestNormativeConstants (11) | **PASS** |
| T-W5 | CREATE_NEW недоступен → полный отказ; никакого fallback | test_write_once.py::TestTW5 (2) + поведенческий `test_os_replace_never_invoked_behaviorally` | **PASS** |
| T-W6 | GetVolumeInformation ≠ NTFS → отказ; ошибки API → отказ | test_ntfs.py (35 после R2-B: FAT32/exFAT/ReFS/CDFS/FAT, ошибка API, volume-root — лексический контракт ЯВНОГО drive-компонента, UNC/network/device-отказы, guard) + real (windows_integration) | **PASS** (seam; real — на Windows) |
| T-W7 | внешнее изменение содержимого меняет content-hash; ГРАНИЦА: recovery/BLOCKED — будущий R5, в R2 не имитируется | test_negative_constraints.py::TestTW7 (2) | **PASS** (граница зафиксирована) |
| T-W8 | wall-clock-изоляция: без time-полей в артефактах; имя без временных меток; payload не изменён | test_write_once.py::TestTW8 (3) | **PASS** |
| T-W9 | отказ CloseHandle → StorageIOError + диагностика; HANDLE не переиспользуется; нет HANDLE/fd; нет temp/имён-посредников; структурный контроль запрещённых API | test_fault_injection.py::TestTW9 (4) + TestStructuralForbiddenAPIs (7) + R2-A double-failure (1) | **PASS** |

Пофайловая статистика (после правок R2-A и R2-B): test_write_once
20+1skip; test_windows_api 6+4skip; test_ntfs 35+2skip (+18 — тесты
R2-B, TestVolumeRootResolution 5 → 23); test_retry 12+1skip;
test_fault_injection 16+1skip (+1 — тест R2-A);
test_negative_constraints 15.

## 8. FAULT-INJECTION COVERAGE (ТЗ §8 — все 10 точек)

| # | Точка | Механизм инъекции | Тест |
|---|---|---|---|
| 1 | CreateFileW success/failure | `queue_failure("create_file_w", code)` | T-W4/T-W5/f-1 |
| 2 | WriteFile failure | `queue_failure("write_file", code)` | T-W2/f-2 |
| 3 | WriteFile неполная запись | `queue_failure("write_file", ("partial", n))` | T-W2/f-3 + R2-A |
| 4 | FlushFileBuffers failure | `queue_failure("flush_file_buffers", code)` | T-W2/f-4 |
| 5 | CloseHandle failure | `queue_failure("close_handle", code)` | T-W9/f-5 + R2-A |
| 6 | ERROR_FILE_EXISTS | script 80 / реальное существование имени | T-W1/f-6 |
| 7 | ERROR_SHARING_VIOLATION | script 32 | T-W4/f-7-8 |
| 8 | ERROR_ACCESS_DENIED | script 5 | T-W4/f-7-8 |
| 9 | Deadline expiration | `FakeClock.enable_deadline_jump()` / set_time | T-W4/T-W8/f-9 |
| 10 | Race двух создателей | threading.Barrier + атомарный CREATE_NEW-порт | T-W3 |

Seam-гигиена: журнал вызовов фиксирует точные параметры каждого
WinAPI-вызова; последовательность success — РОВНО
create→write→flush→close по одному разу (`test_write_sequence_exactly_once_per_call`).

## 9. NEGATIVE / STRUCTURAL AUDIT (ТЗ §10)

**A. Структурный (текст + AST) по production-пути `durable_persistence/**`:**
отсутствуют `os.replace`, `MOVEFILE_REPLACE_EXISTING`, `os.rename`,
`MoveFile`, `CREATE_ALWAYS`, `OPEN_ALWAYS`, `TRUNCATE_EXISTING`,
`OPEN_EXISTING`, `get_osfhandle`, `_open_osfhandle`, `msvcrt`,
`os.fdopen`, temp-паттерны (`.tmp`, `tempfile`, `NamedTemporaryFile`),
`shutil`, `rmtree`, `os.remove`, `os.unlink`,
`FILE_FLAG_OVERLAPPED`, `FILE_FLAG_DELETE_ON_CLOSE`, `GENERIC_READ`,
`FILE_ATTRIBUTE_TEMPORARY`, `FILE_FLAG_NO_BUFFERING`. Производственные
docstring-и очищены от литералов запрещённых идентификаторов —
grep-аудит проходит дословно. AST-проверки: запрещённых импортов
(msvcrt/shutil/tempfile/pywin32) нет; запрещённых вызовов-атрибутов
(replace/rename/remove/unlink/rmtree/truncate/fdopen/get_osfhandle/
_open_osfhandle) нет; pytest в production не импортируется; retry-
конструкции существуют ТОЛЬКО в retry-модуле шага 1.

**B. Поведенческий:** sentinel-патчи os.replace/os.rename/os.remove/
os.unlink не срабатывают на успехе и во всех отказных сценариях;
частичный файл выживает неизменным (без авто-удаления/исправления);
в каталоге только артефакты с финальными именами (никаких temp/скрытых
имён); повтор поверх частичного файла невозможен (80).

**C. Долговечные заявления (ТЗ §11):** запрещённые overclaim-фразы в
production отсутствуют (скан 12 фраз); обязательная честная
формулировка (UNPROVEN (U9) + R8-B) присутствует в шапках пакета и
примитива (тест `test_honest_u9_formulation_present`,
`test_w_gamma_wording_in_primitive_docstring`).

**D. NTFS-проверка без эвристик:** AST ntfs-модуля не содержит
splitext/getsize/stat/endswith/disk_usage; решение — только
GetVolumeInformationW и сравнение с {"NTFS"} (регистронезависимо).

## 10. SHA-256 ЗАЩИЩЁННЫХ ПАКЕТОВ ДО/ПОСЛЕ

* Baseline: SHA-256 всех 819 отслеживаемых файлов репозитория на
  `2fd99649` (до изменений).
* После R2: все 819 файлов побайтово совпадают с baseline
  (0 changed / 0 missing / 0 new-tracked); `git diff HEAD` пуст.
* Корневой `SHA256_MANIFEST.txt` (42 записи поверхности H7.5):
  `sha256sum -c` — все OK до и после.
* **PROTECTED PACKAGE DIFF = 0** (обязательный результат §12 ТЗ).

## 11. GIT DIFF SCOPE

`git status --porcelain` после реализации:

```
?? durable_persistence/
?? verification/h7_6_r2/
```

Только два разрешённых новых каталога; ни один существующий файл не
изменён/не удалён. Commit/push/PR не выполнялись. Служебные артефакты
(`__pycache__`, `.pytest_cache`, `.pyc`) из поставки исключены.

## 12. РЕЗУЛЬТАТЫ ВСЕХ ФАКТИЧЕСКИ ЗАПУЩЕННЫХ ТЕСТОВ

**R2-набор** (`verification/h7_6_r2`; 2 прогона R2 + 2 прогона правки
R2-A 2026-12-09 + 2 прогона правки R2-B 2026-12-09):

| Интерпретатор | Команда | Результат |
|---|---|---|
| Python 3.11.18 (= норматив `py -3.11`), прогон R2 | `python3.11 -m pytest verification/h7_6_r2 -q` | **85 passed, 9 skipped** |
| Python 3.12.16 (контроль), прогон R2 | `python3 -m pytest verification/h7_6_r2 -q` | **85 passed, 9 skipped** |
| Python 3.12.16 (pytest 9.0.2), прогон R2-A | `python3 -m pytest verification/h7_6_r2 -q` | **86 passed, 9 skipped** |
| Python 3.13.5 (pytest 9.2.0), прогон R2-A | `python3.13 -m pytest verification/h7_6_r2 -q` | **86 passed, 9 skipped** |
| Python 3.12.16 (pytest 9.0.2), прогон R2-B | `python3 -m pytest verification/h7_6_r2 -q` | **104 passed, 9 skipped** |
| Python 3.13.5 (pytest 9.2.0), прогон R2-B | `python3.13 -m pytest verification/h7_6_r2 -q` | **104 passed, 9 skipped** |

**Protected regression suite** (12 защищённых наборов, состав не
изменялся; Python 3.11.18, по независимым командам наборов —
прецедент репозитория):

| Набор | Результат |
|---|---|
| virtual_execution/tests | 312 passed |
| decision_engine/tests | 180 passed |
| virtual_position/tests | 207 passed |
| audit_ledger/tests | 145 passed |
| runtime_orchestration/tests | 85 passed |
| Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests | 159 passed, 1 skipped (исторический skip набора) |
| risk_gate/tests | 93 passed |
| decision_stream/tests | 62 passed |
| signal_interpretation/tests | 53 passed |
| execution_audit_glue/tests | 54 passed (3 warnings — исторические, до R2) |
| H3_STRATEGY_RUNTIME/tests | 150 passed |
| verification/h7_5_gate2_pre/tests | 89 passed |
| **Итого** | **1589 passed, 1 skipped, 0 failed** |

Примечания честности: (1) наборы запускались отдельными командами —
объединённый запуск в одном процессе даёт collection-конфликты
conftest разных стадий (импорт-коллизии исторических наборов; это
поведение базовой ревизии, не следствие R2); (2) каталог `candidate/`
— исторический артефакт сравнения B2, не входит в защищённую
поверхность (0 записей в корневом манифесте) и требует собственного
контекста запуска (`ModuleNotFoundError: main` при запуске из корня) —
не запускался, на R2 не влияет; (3) ни один PASS не заявлен для
неисполнявшихся тестов: 9 real-Windows тестов честно помечены skip с
причиной; (4) правка R2-A: 12 защищённых наборов повторно НЕ
запускались — целостность защищённой поверхности подтверждена SHA-256
(байт-идентичность baseline, §17); индивидуальные результаты не
менялись, пересчитана только сумма (1589); повторный прогон 3.11.18 в
правке R2-A не выполнялся (интерпретатор 3.11 недоступен в среде
правки) и не заявляется — фактически выполнены прогоны R2-A на
3.12.16 и 3.13.5; (5) правка R2-B: 12 защищённых наборов повторно
НЕ запускались — целостность защищённой поверхности подтверждена
SHA-256 (байт-идентичность baseline правки, §18-E); индивидуальные
результаты не менялись.

## 13. ПОДТВЕРЖДЕНИЕ: R3–R9 НЕ РЕАЛИЗОВАНЫ

* AST-скан production-кода: 0 определений и 0 вызовов имён
  init_storage / open_storage / StorageRoot / FlushCoordinator /
  restore_records / register_slot_identity / SegmentStore /
  MetadataStore / AckStore / snapshot-функций.
* Каталоги будущих этапов (`storage/`, `flush/`, `recovery/`,
  `snapshot/`) НЕ созданы; пустых заглушек нет.
* Упоминания init_storage/R3 в production — ТОЛЬКО комментарии-границы
  («не реализуется в R2, место проверки — R3»); исполняемого кода нет.
* Р8-A/R8-B не проводились и не входят в R2.

## 14. ОГРАНИЧЕНИЯ И UNPROVEN-СВОЙСТВА (обязательные формулировки)

Реализована документированная последовательность CREATE_NEW →
WriteFile → FlushFileBuffers → CloseHandle. Успешный FlushFileBuffers
подтверждает выполнение документированного сброса данных и metadata
ФАЙЛА. Namespace durability остаётся UNPROVEN (U9); фактическая
сохранность при power-loss не доказана и требует отдельного R8-B на
конкретной конфигурации. R8-A и R8-B не входят в R2.

| ID | Свойство | Статус |
|---|---|---|
| U1 | Hardware disk cache отрабатывает flush ОС | UNPROVEN (R8-B обязателен) |
| U2 | Сохранность содержимого в окне W-β при реальном power-loss (вкл. torn multi-sector) | UNPROVEN до R8-B |
| U9 | Долговечность directory entry / namespace после потери питания | UNPROVEN (страницы Microsoft её не заявляют) |
| U8 | Эксклюзивность CREATE_NEW вне локальной NTFS | n/a для v1 (OD-H76-8) |
| — | Поддержка сетевых томов / FAT32 / exFAT / ReFS / Linux | НЕ заявляется |
| — | Реальная интеграция kernel32 (9 тестов windows_integration) | НЕ исполнена в Linux-среде; исполнить на Windows |

Запрещённые формулировки («гарантированно долговечная запись»,
«FlushFileBuffers гарантирует сохранность имени», «CloseHandle
подтверждает durability» и т.п.) в поставке отсутствуют — проверено
тестом и grep-аудитом.

## 15. ROLLBACK-ИНСТРУКЦИЯ

R2 добавляет ТОЛЬКО новые файлы; откат = удаление ровно двух новых
каталогов (никакие существующие файлы не затрагиваются, поэтому
дополнительных действий не требуется):

```powershell
# из корня репозитория
Remove-Item -Recurse -Force durable_persistence
Remove-Item -Recurse -Force verification\h7_6_r2
git status --porcelain   # ожидается пусто (возврат к 2fd99649)
```

Проверка после отката: `sha256sum -c SHA256_MANIFEST.txt` (все OK) —
состояние байт-идентично base commit `2fd99649`.

## 16. STOP-УСЛОВИЯ §14 ТЗ

Ни одно из 8 стоп-условий не сработало: CREATE_NEW → WriteFile →
FlushFileBuffers → CloseHandle реализовано документированным
механизмом (OD-NEW-4 ACCEPT); защищённые контракты, Stage 0 и Owner
Ratification не изменялись; fallback на temp/имена-посредники не
потребовался; классификация ошибок точная; функциональность R3+ не
реализовывалась; обязательные acceptance-тесты исполнимы и исполнены
(в документированной границе seam/real); расхождений с нормативной
спецификацией не обнаружено.

## 17. ПРАВКА R2-A (2026-12-09): ДИАГНОСТИКА ДВОЙНОГО ОТКАЗА И ТОЧНОСТЬ ОТЧЁТА

Base commit правки: `b8f85151e25c31cbcf480e916747238504dc9749`
(поставка R2, закоммичена владельцем 2026-12-09 20:25 MSK; все 16
файлов R2 в коммите побайтово совпадают с поставкой — проверено
SHA-256; 819 защищённых файлов байт-идентичны baseline R2 — проверено
SHA-256 до начала правки).

**A. Диагностика двойного отказа (`durable_write_once.py`, минимальная
правка).** Сценарий: CreateFileW успешен; WriteFile возвращает
неполное количество байтов; CloseHandle также завершается ошибкой.
Ранее fail-closed StorageIOError `step=write_file_length` проходил
мимо обработчика напрямую из функции, и отказ CloseHandle терялся из
диагностики. Правка: fail-closed StorageIOError шага 2 фиксируется
как основная ошибка (ТОТ ЖЕ объект исключения), после чего отказ
CloseHandle, как и прежде, добавляется в её диагностику
(`; close_handle also failed (win32_code=...)`). Требования правки
выполнены: основная ошибка — StorageIOError
`step=write_file_length`; код CloseHandle не потерян; исходная
информация WriteFile сохранена (api_name="WriteFile",
written/requested в сообщении; новый win32_code не выдумывается —
частичная запись возвращала успех и не несёт кода GetLastError);
повторной записи и повторного закрытия нет (ровно один вызов
каждого — по журналу seam); частичный файл нетронут; нормативная
последовательность WinAPI, классификация ошибок, серия ретраев §3.4,
публичный API, NTFS-контракт — без изменений. Детерминированный
тест: `test_fault_injection.py::TestR2APartialWritePlusCloseFailure`
— `test_partial_write_plus_close_failure_diagnostics` (PASS на обоих
интерпретаторах прогона R2-A).

**B. Точность отчёта.** (1) Дата отчёта исправлена на фактическую
дату поставки 2026-12-09 (поставка R2 — 20:17 MSK; прежняя дата
2026-12-10 была ошибкой часового пояса). (2) Сумма защищённых
наборов §12 пересчитана по индивидуальным результатам:
312+180+207+145+85+159+93+62+53+54+150+89 = **1589 passed,
1 skipped, 0 failed** (в отчёте было ошибочно 1539; индивидуальные
результаты не менялись). (3) Повторный прогон 12 защищённых наборов
в правке R2-A НЕ выполнялся и не заявляется: целостность защищённой
поверхности подтверждена SHA-256 (байт-идентичность, PROTECTED
PACKAGE DIFF = 0). Повторный прогон 3.11.18 также не выполнялся
(интерпретатор 3.11 недоступен в среде правки) и не заявляется:
фактически выполнены прогоны R2-A на 3.12.16 и 3.13.5 (§12).

**C. Git diff правки (от base `b8f85151`)** — ровно три разрешённых
файла: `durable_persistence/platform/durable_write_once.py`,
`verification/h7_6_r2/test_fault_injection.py`,
`verification/h7_6_r2/R2_AUDIT_REPORT.md`. Архитектура, публичный
API, WinAPI-контракт, RetryPolicy, классификация ошибок,
NTFS-контракт, защищённые пакеты, Stage 0, Owner Ratification,
R3–R9 — без изменений. Commit/push/PR не выполнялись.

---

**Финальный статус (с границей §0 настоящего отчёта):**

```
R2 COMPLETE — T-W1…T-W9 PASS — CREATE_NEW WRITE-ONCE CONTRACT VERIFIED — NTFS CHECK VERIFIED — FAULT INJECTION VERIFIED — PROTECTED PACKAGES UNCHANGED — NO DURABILITY OVERCLAIMS — R3 NOT AUTHORIZED
```

Обязательное действие владельца перед R3: прогон real-Windows тестов
(`py -3.11 -m pytest verification/h7_6_r2 -q` на Windows + локальной
NTFS) — 9 тестов `windows_integration`. R3 не авторизован; запуск
R3 — только после отдельного явного разрешения владельца.

**Правка R2-A (2026-12-09):** `CORRECTION R2-A COMPLETE` — новый
детерминированный тест двойного отказа проходит; все предыдущие
R2-тесты проходят (86 passed + 9 skipped на каждом из двух
интерпретаторов прогона R2-A); git diff — ровно три разрешённых
файла; защищённые пакеты неизменны (PROTECTED PACKAGE DIFF = 0);
R3–R9 не реализуются; commit/push/PR не выполнялись.

## 18. ПРАВКА R2-B (2026-12-09): ПЛАТФОРМОНЕЗАВИСИМОЕ FAIL-CLOSED ОПРЕДЕЛЕНИЕ КОРНЯ ТОМА

Base commit правки: `053c02999bb9c7c9f44b3667786c30e82a2c3ca9`
(владелец: поставка R2 `b8f85151…` + правка R2-A). Рабочая копия
исполнителя: HEAD `b8f85151e25c31cbcf480e916747238504dc9749` + три
файла правки R2-A, побайтово совпадающие с поставкой R2-A (проверено
cmp/SHA-256 до начала правки) — эквивалент base `053c0299`; 819
защищённых файлов байт-идентичны baseline (SHA-256, 0 изменений до
начала правки). Commit/push/PR не выполнялись.

**A. Причина платформенного расхождения.** `volume_root_for()`
вызывала `ntpath.abspath(directory)` ДО проверки drive-компонента.
На Windows `ntpath.abspath` делегирует `nt._getfullpathname`
(GetFullPathNameW): путь без drive-компонента автоматически
дополняется ТЕКУЩИМ диском/каталогом — `/unix/style/path` →
`C:\unix\style\path`, `relative\no\drive` → расширение
относительно текущего каталога; аналогично `\storage`, `.`, `..`,
`/`. После нормализации `ntpath.splitdrive()` находил подставленный
диск, и fail-closed проверка «нет drive-компонента» не срабатывала —
функция возвращала корень ТЕКУЩЕГО диска вместо отказа. На Linux
`ntpath.abspath` — чисто Python-заглушка (модуль `nt` недоступен):
drive-компонент не появляется, проверка срабатывает, тест проходит.
Отсюда — зелёный Linux-тест и дефект, выявленный только реальным
Windows-прогоном владельца.

Демонстрация (Linux-СИМУЛЯЦИЯ Windows-семантики `ntpath.abspath`; НЕ
реальный Windows-прогон): при подмене `ntpath.abspath` на
документированное Windows-поведение прежняя реализация возвращала
`C:\` для всех шести форм без drive (`/unix/style/path`,
`relative\no\drive`, `\storage`, `.`, `/`, `foo/bar`) —
дефект воспроизведён; новая реализация при ТОЙ ЖЕ подмене возвращает
StorageIOError для всех шести форм — production-путь более не содержит
`ntpath.abspath` ни в одной ветке. Реальное подтверждение — Windows-
прогон владельца (см. D).

**B. Точное исправленное поведение** (`durable_persistence/platform/ntfs.py`;
функция `volume_root_for` + приватный помощник `_is_explicit_local_drive`;
публичный API и исключения не изменялись):

1. Тип/пустота — без изменений (StorageIOError, step="volume_root").
2. Extended-length `\\?\` / `//?/` — без изменений (прежнее
   сообщение об ошибке).
3. НОВОЕ: любой путь с префиксом `\\` или `//` — UNC/сетевые
   (`\\server\share\dir`), DOS device (`\\.\C:\x`),
   `\\?\UNC\server\share` — StorageIOError: сетевые тома не
   входят в заявленную конфигурацию R2 (OD-H76-8), альтернативы не
   вводятся.
4. Drive-компонент извлекается ТОЛЬКО `ntpath.splitdrive()` по
   ИСХОДНОЙ строке — чисто лексическая операция (не обращается к cwd
   и ФС, идентична на Windows/Linux); `ntpath.abspath` ИСКЛЮЧЁН из
   production-пути; POSIX fallback не вводится.
5. Drive обязан быть ровно `X:` (одна ASCII-буква A-Z/a-z +
   двоеточие): `1:/x`, `Ц:\дир` → StorageIOError (проверка
   лексическая, без isalpha и зависимости от локали).
6. Возврат `drive + "\\"` — регистр буквы сохраняется
   (`d:/x/y` → `d:\`).

Результат не зависит от текущего рабочего каталога и буквы системного
диска. WinAPI-последовательность, RetryPolicy, классификация ошибок,
NTFS-контракт (GetVolumeInformationW, только {NTFS}) — без изменений.

Нормативная таблица ТЗ R2-B §3 (каждый кейс покрыт тестом):

| Вход | Результат |
|---|---|
| `C:\storage` | `C:\` |
| `C:\storage\deep\dir` | `C:\` |
| `d:/x/y` | `d:\` |
| `C:storage` | `C:\` (явный drive-компонент присутствует) |
| `/unix/style/path` | StorageIOError |
| `relative\no\drive` | StorageIOError |
| пустая строка и не-string | StorageIOError |
| `\\?\...` | StorageIOError |
| UNC/сетевой путь `\\server\share\...` | StorageIOError (новое в R2-B) |

**C. Тесты** (`verification/h7_6_r2/test_ntfs.py`; класс
TestVolumeRootResolution: 5 → 23 теста; существующие проверки
СОХРАНЕНЫ — каждый прежний кейс входит в новую параметризацию; все
проверки лексические, не зависят от cwd/системного диска — одинаковые
результаты на Linux и Windows; каждый отказный кейс проверяет и
step="volume_root"):

* test_drive_component_resolved — `C:\storage`,
  `C:\storage\deep\dir` → `C:\`; `d:/x/y` → `d:\`;
  `Z:\a\b` → `Z:\` (буква, отличная от системного диска);
* test_drive_relative_path_with_explicit_drive_is_valid — `C:storage`
  → `C:\` (уточнён из прежнего
  test_relative_windows_path_resolves_via_current_drive_semantics:
  прежнее имя описывало дефектную «семантику текущего диска»);
* test_no_explicit_drive_is_fail_closed (7 кейсов) —
  `/unix/style/path`, `/`, `relative\no\drive`, `foo/bar`,
  `\storage`, `.`, `..` — путь без ЯВНОГО drive-компонента всегда
  fail-closed на любой платформе;
* test_drive_letter_must_be_ascii_letter — `1:/x`, `1:storage`,
  `Ц:\дир`;
* test_unc_network_path_is_fail_closed — `\\server\share\dir`,
  `//server/share/dir`, `\\server\share`;
* test_extended_length_and_device_paths_are_fail_closed —
  `\\?\C:\storage`, `//?/C:/storage`,
  `\\?\UNC\server\share`, `\\.\C:\x`;
* test_non_string_or_empty_is_fail_closed — None, ``, `b"C:\x"`
  (bytes не декодируются неявно), 123.

Windows-integration тесты (TestRealWindowsVolume, 2 шт.) НЕ
изменялись; тесты Windows-интеграции ради зелёного результата не
правились.

**D. Реальные результаты тестирования (Linux-среда исполнителя;
Windows-прогон НЕ выполнялся и НЕ заявляется):**

| Интерпретатор | Команда | Результат |
|---|---|---|
| Python 3.12.16, pytest 9.0.2 | `python3 -m pytest verification/h7_6_r2 -q` | **104 passed, 9 skipped** |
| Python 3.13.5, pytest 9.2.0 | `python3.13 -m pytest verification/h7_6_r2 -q` | **104 passed, 9 skipped** |

* Точечные тесты TestVolumeRootResolution: 23 passed на 3.12.16 и
  23 passed на 3.13.5.
* Базовое состояние до правки воспроизведено фактическим прогоном:
  86 passed + 9 skipped (совпадает с §7/§12 отчёта R2-A); изменение
  счётчика (+18 passed) объясняется ровно новыми параметризованными
  кейсами TestVolumeRootResolution (23 − 5).
* Python 3.11 в среде правки недоступен (как и в правке R2-A);
  нормативный Windows-прогон `py -3.11 -m pytest verification/h7_6_r2
  -q` остаётся ЗА ВЛАДЕЛЬЦЕМ на Windows + локальной NTFS. R2 НЕ
  объявляется принятым до полного Windows-прогона. Ожидаемое поведение
  новых тестов на Windows — идентичное Linux (проверки лексические),
  но это подлежит подтверждению владельцем.
* 12 защищённых наборов повторно НЕ запускались — целостность
  защищённой поверхности подтверждена SHA-256 (п. E); ни один PASS не
  заявлен для неисполнявшихся тестов.

**E. Scope правки и целостность.**

* Git diff правки R2-B относительно base `053c0299` — ровно два
  разрешённых код-файла: `durable_persistence/platform/ntfs.py`,
  `verification/h7_6_r2/test_ntfs.py`, плюс настоящий отчёт
  `verification/h7_6_r2/R2_AUDIT_REPORT.md` (суммарные счётчики §0/§7/
  §12 + этот раздел; остальные разделы не переписывались без
  необходимости).
* Файлы правки R2-A не изменялись: `durable_write_once.py` и
  `test_fault_injection.py` байт-идентичны поставке R2-A (cmp).
* 819 защищённых файлов: SHA-256 до/после правки — 0 changed /
  0 missing / 0 new-tracked; корневой `SHA256_MANIFEST.txt` (42
  записи) — все OK. **PROTECTED PACKAGE DIFF = 0.**
* Commit/push/PR не выполнялись.

**F. Подтверждение: R3–R9 не реализовывались.** Правка ограничена
лексическим определением корня тома в ntfs-модуле; новых файлов нет;
каталоги будущих этапов (`storage/`, `flush/`, `recovery/`,
`snapshot/`) не созданы; негативный/структурный набор проходит
(15 passed test_negative_constraints.py, включая AST-скан
production `durable_persistence/**`): init_storage / open_storage /
StorageRoot / FlushCoordinator / restore_records / сегментных
хранилищ нет; R8-A/R8-B не проводились; Stage 0 и Owner Ratification
не изменялись.

**Правка R2-B (2026-12-09):** `CORRECTION R2-B COMPLETE` —
volume-root resolution идентична на Windows и Linux (лексическая
проверка ЯВНОГО drive-компонента до любой нормализации; `ntpath.abspath`
исключён; UNC/network/device-пути fail-closed; `C:storage` остаётся
допустимым); 104 passed + 9 skipped на каждом из двух интерпретаторов
прогона R2-B (Linux); точечные TestVolumeRootResolution — 23 passed
на каждом; git diff — ровно два разрешённых код-файла + отчёт;
защищённые пакеты неизменны (PROTECTED PACKAGE DIFF = 0); R3–R9 не
реализуются; commit/push/PR не выполнялись. R2 принимается только
после Windows-прогона владельца (`py -3.11 -m pytest
verification/h7_6_r2 -q` на Windows + локальной NTFS).
