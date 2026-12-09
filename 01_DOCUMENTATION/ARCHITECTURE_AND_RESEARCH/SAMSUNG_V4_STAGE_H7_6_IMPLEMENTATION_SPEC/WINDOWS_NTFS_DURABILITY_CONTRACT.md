# SAMSUNG V4 CORE — H7.6 — IMPLEMENTATION SPECIFICATION
# WINDOWS_NTFS_DURABILITY_CONTRACT.md — КОНТРАКТ ДОЛГОВЕЧНОСТИ
# ЗАПИСИ ДЛЯ WINDOWS + ЛОКАЛЬНАЯ NTFS (MODE N)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Implementation Specification (документ 3 из 8 + манифест)
**Базовый commit:** `5519addfb4affb3981186b42badec18cae19a1e0`
**Ревизия:** **OWNER RATIFICATION** (ратификация владельца
2026-12-09: спецификация утверждена — ACCEPTED WITH LIMITATIONS;
OD-NEW-4 ACCEPT утверждает нормативный примитив §3.1
CreateFileW(CREATE_NEW) → WriteFile → FlushFileBuffers → CloseHandle;
содержание спецификации не изменялось — обновлены только шапки/статусы).
История ревизий: Correction A (CREATE_NEW-примитив,
retry/deadline), Correction B (разделение долговечности файла и
namespace; точная WinAPI-последовательность), Correction C (точная
семантика шагов; сквозной аудит формулировок), Correction D (статусы
U1…U9 синхронизированы) и Correction E («Главный принцип» §1
согласован с L-9/OD-NEW-2) сохранены.
**Дата:** 2026-12-09. **Статус:** **OWNER RATIFIED WITH LIMITATIONS —
R2 NOT YET AUTHORIZED.** Спецификация утверждена владельцем
(ACCEPTED WITH LIMITATIONS); U9 остаётся UNPROVEN; никакие
универсальные гарантии долговечности не заявляются; начало R2 —
только после отдельного явного разрешения владельца.
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.

**Ратифицированная основа:** OD-H76-8 / ND-4 / C-6 / C-12 (Owner
Decision Record §A/§C: Windows для разработки и использования,
локальная NTFS для v1; Linux/POSIX вне v1; выбор платформы НЕ является
доказательством долговечности; Windows-specific durable-write поведение
и crash-восстановление обязательны к проверке в R2/R8; POSIX
dir-fsync-семантика НЕ переносится; никакие durability-гарантии до
доказательств), BL-5 (Windows durability evidence — жёсткая
предпосылка R2/R8), L-16 (с уточнением §G Decision Record: выбор
Windows+NTFS заменяет старую формулировку «платформа не выбрана»;
субстантивное ограничение сохраняется: долговечность НЕ доказана).

---

## 1. НАЗНАЧЕНИЕ

Документ определяет: (а) какие Windows-механизмы доступны для
write-once записи (с точными цитатами первоисточников и ЯВНЫМ
РАЗДЕЛЕНИЕМ пяти независимых свойств записи — §2.5); (б) точную
последовательность вызовов примитива `durable_write_once` для
`durable_persistence/` (B-2); (в) ограничения и UNPROVEN-свойства
(§5); (г) retry/deadline-семантику; (д) критерии непринятия R2/R8.

Главный принцип (Correction E-1): **Mode N не может доказать
долговечность средствами приложения. Recovery проверяет доступные
артефакты по content-хешам и fail-closed останавливается при
обнаруженном несоответствии, повреждении или неоднозначности. Однако
локальная проверка принципиально не может обнаружить согласованную
утрату целого последнего поколения K (ACK + metadata + segments),
если хранилище после утраты выглядит как корректная граница K−1
(L-9, OD-NEW-2, документ 5 §10.2). Поэтому успешное восстановление на
K−1 подтверждает только верифицированную границу доступной истории,
но НЕ доказывает, что более поздняя история никогда не существовала
и не была утрачена. Namespace durability остаётся U9 UNPROVEN.**

**Правило формулировок (B-1C):** «документированной гарантией»
называется ТОЛЬКО то, что дословно присутствует в публичном контракте
Microsoft Learn. Всё остальное — свойство ФС (контекст) или
UNPROVEN. Возврат FlushFileBuffers для файла НЕ выводится в
гарантию долговечности directory entry / namespace (U9) и НЕ выводится
в полную durability-гарантию артефакта.

## 2. ВЕРИФИЦИРОВАННЫЕ МЕХАНИЗМЫ WINDOWS — ТРИ УРОВНЯ ГАРАНТИЙ

### 2.1 УРОВЕНЬ API — документированные контракты Microsoft (норматив)

Источники (проверено 2026-12-09): learn.microsoft.com/en-us/windows/
win32/api/fileapi/nf-fileapi-createfilea, …nf-fileapi-writefile,
…nf-fileapi-flushfilebuffers, …/api/handleapi/nf-handleapi-closehandle,
…/fileio/file-caching.

* **CREATE_NEW (dwCreationDisposition = 1, CreateFileA/W)** —
  дословно: «Creates a new file, **only if it does not already
  exist**. If the specified file exists, the function fails and the
  last-error code is set to **ERROR_FILE_EXISTS** (80). If the
  specified file does not exist and is a valid path to a writable
  location, a new file is created.» Это ДОКУМЕНТИРОВАННЫЙ контракт
  атомарности ОТНОСИТЕЛЬНО КОНКУРИРУЮЩЕГО СОЗДАНИЯ ИМЕНИ: ни один
  путь по CREATE_NEW не может создать или заменить существующий
  объект. Значения dwCreationDisposition «cannot be combined».
* **WriteFile** — дословно (Return value): «If the function succeeds,
  the return value is nonzero (**TRUE**)»; «If the function fails… the
  return value is zero (**FALSE**)». Параметр *lpNumberOfBytesWritten*:
  «A pointer to the variable that receives **the number of bytes
  written** when using a synchronous *hFile* parameter. WriteFile sets
  this value to zero before doing any work or error checking.»
  Remarks: «The **WriteFile** function returns when one of the
  following conditions occur: — **The number of bytes requested is
  written.** — … — **An error occurs.» Правило проверки полного
  количества байтов основано на этой документации. Связанное
  документированное поведение: «If part of the file is locked by
  another process and the write operation overlaps the locked portion,
  WriteFile fails.»
* **Атомарность содержимого — ограничение, задокументированное самим
  Microsoft (WriteFile Remarks):** «Although **a single-sector write
  is atomic, a multi-sector write is not guaranteed to be atomic**
  unless you are using a transaction… Multi-sector writes that are
  cached may not always be written to the disk right away; therefore,
  specify **FILE_FLAG_WRITE_THROUGH** in CreateFile to ensure that an
  entire multi-sector write is written to the disk without potential
  caching delays.» Следствие для H7.6: порванное содержимое при
  power-loss НЕ исключается API-контрактом — обнаруживается
  пересчётом content-хешей (fail-closed), не «гарантией».
* **FlushFileBuffers** — дословно: «Flushes the buffers of a specified
  file and causes all buffered data to be written to a file.»
  «The file handle must have the **GENERIC_WRITE** access right.»
  Remarks: «Typically the WriteFile and WriteFileEx functions write
  data to an internal buffer that the operating system writes to a
  disk… on a regular basis. **The FlushFileBuffers function writes all
  the buffered information for a specified file to the device** or
  pipe.» Связанная формулировка CreateFile (Caching Behavior): metadata
  может кэшироваться («the file metadata may still be cached, for
  example, when creating an empty file. **To ensure that the metadata
  is flushed to disk, use the FlushFileBuffers function**») — т.е.
  FlushFileBuffers — документированный механизм сброса данных И
  metadata ФАЙЛА. **Страница FlushFileBuffers НЕ содержит никакого
  заявления о долговечности directory entry / имени файла в
  родительском каталоге при потере питания** — это свойство
  классифицируется UNPROVEN (U9, §5), а не выводится.
  Volume-вариант («To flush all open files on a volume… administrative
  privileges») в v1 НЕ используется.
* **File Caching** (…/fileio/file-caching) — дословно: «write
  operations write file data to the system file cache rather than to
  the disk… write-back cache»; «**File system metadata is always
  cached.** Therefore, to store any metadata changes to disk, the file
  must either be flushed or be opened with FILE_FLAG_WRITE_THROUGH»;
  и ЯВНОЕ признание окна потери: «…or a sudden system failure (such as
  **a loss of power** to the computer) will happen **before the
  flush**. In the latter instance, **the cached data will be lost**».
  Это документированное обоснование того, что между записью и flush
  существует окно потери данных (W-β) — не вывод GLM.
* **CloseHandle** — дословно: «Closes an open object handle»; «In
  general, CloseHandle invalidates the specified object handle,
  decrements the object's handle count, and performs object retention
  checks». Страница НЕ содержит НИКАКИХ заявлений о долговечности,
  сбросе или персистентности данных. Роль в последовательности §3.1 —
  гигиена handle; смежное документированное обоснование
  своевременного закрытия (WriteFile Remarks): «When writing to a
  file, the last write time is not fully updated until all handles
  used for writing have been closed. Therefore, to ensure an accurate
  last write time, close the file handle immediately after writing to
  the file.» **CloseHandle НЕ является маркером долговечности (B-2G).**
* **FILE_FLAG_WRITE_THROUGH (0x80000000)** — «Write operations will
  not go through any intermediate cache, they will go directly to
  disk»; с системным кэшем — «data is still written into the cache,
  but the cache manager writes the data immediately to disk» (File
  Caching); «also causes NTFS to flush any metadata changes, such as a
  time stamp update or a rename operation, that result from processing
  the request». В v1-протоколе §3 — ОПЦИОНАЛЬНОЕ усиление, не
  обязательный элемент (§3.1).
* **MoveFileEx / MOVEFILE_REPLACE_EXISTING (0x1)** (…winbase/
  nf-winbase-movefileexa): «If a file named lpNewFileName exists, the
  function **replaces its contents**…». **В v1 ЗАПРЕЩЁН для всех
  write-once объектов (Correction A-1)**; в последовательности §3.1
  rename отсутствует. MOVEFILE_WRITE_THROUGH (0x8) — сохранено в
  истории ревизии, не используется.
* Транзиентные ошибки CreateFile: конфликт sharing-режимов →
  ERROR_SHARING_VIOLATION; файл, ожидающий удаления (delete-pending) →
  ERROR_ACCESS_DENIED — единственные классы для ограниченного ретрая
  (§3.4).

### 2.2 УРОВЕНЬ ФАЙЛОВОЙ СИСТЕМЫ — свойства NTFS (контекст, НЕ опора)

* NTFS выполняет rename внутри тома как одну журналируемую metadata-
  операцию; $LogFile обеспечивает восстановление metadata после краша
  силами ОС. Эти свойства — поведение ФС, а НЕ контракт API: H7.6 НЕ
  полагается на них ни в одном verify-гейте; вся верификация строится
  на пересчёте content-хешей (документ 2 §7). Отказ этого уровня
  обнаруживается и классифицируется (BLOCKED), не маскируется.
* Требование NTFS-тома (FAT32/exFAT отвергнуты) и проверка при init —
  §4.

### 2.3 ЭКСПЕРИМЕНТАЛЬНЫЕ РЕЗУЛЬТАТЫ (ненормативные)

* [REF-2] L. Monson, «Atomic File Replacement on NTFS Is Not rename +
  fsync», luth.io, 2026-08 (Go 1.26.5, Windows 11 Pro, NTFS SSD):
  эмпирика write-through-хвостов, delete-pending окон, dir-handle
  flush. Использован ТОЛЬКО как инженерный ориентир оценки риска; все
  нормативные формулировки — из §2.1.

### 2.4 Python-уровень (без смешивания с WinAPI-путём)

* Нормативный путь примитива — ЧИСТЫЙ WinAPI (§3.1, вариант A):
  CreateFileW → WriteFile → FlushFileBuffers → CloseHandle, работа
  ТОЛЬКО с HANDLE; file descriptor в этом пути НЕ создаётся.
* Допустимый stdlib-вариант (B, отдельная функция, fd-владение):
  `os.open(path, O_WRONLY | O_CREAT | O_EXCL | O_BINARY)` →
  `os.write` в цикле до полной записи → `os.fsync(fd)` (официальная
  документация Python: «on Windows, the MS _commit() function» —
  обёртка FlushFileBuffers) → `os.close(fd)`. CPython маппирует
  O_CREAT+O_EXCL в CREATE_NEW и поднимает `FileExistsError` на
  ERROR_FILE_EXISTS [REF-4: факт исходного кода CPython,
  Modules/posixmodule.c os_open_impl].
* **Правило владения дескриптором (B-2B):** в варианте A дескриптор
  fd не создаётся; в варианте B HANDLE не вскрывается (msvcrt.
  get_osfhandle/`_open_osfhandle` в v1-путях записи ЗАПРЕЩЕНЫ —
  запрет двойного владения и двойного закрытия). Экземпляр примитива
  реализует РОВНО ОДИН вариант; смешивание HANDLE↔fd внутри одного
  пути записи запрещено (§3.5).
* `os.replace` на Windows реализует MoveFileExW(REPLACE_EXISTING)
  (CPython issue #90161) — запрещён в путях H7.6 (§3.5).
* `flush()` буферизованного Python-файла — ТОЛЬКО пользовательский
  буфер, НЕ FlushFileBuffers.

### 2.5 ПЯТЬ РАЗДЕЛЬНЫХ СВОЙСТВ ЗАПИСИ (B-1B — не объединять)

| # | Свойство | Документированный контракт | Статус |
|---|---|---|---|
| 1 | Атомарность создания ИМЕНИ относительно конкурирующего создания | CreateFile CREATE_NEW: fail ERROR_FILE_EXISTS, если существует (§2.1, цитата) | ДОКУМЕНТИРОВАНО |
| 2 | Запись содержимого в файл | WriteFile: возврат после записи запрошенных байтов либо ошибки; проверка lpNumberOfBytesWritten (§2.1) | ДОКУМЕНТИРОВАНО (протокол проверки) |
| 3 | Сброс данных и metadata ФАЙЛА | FlushFileBuffers: «writes all the buffered information for a specified file to the device» (§2.1) | ДОКУМЕНТИРОВАНО (для файла) |
| 4 | Долговечность directory entry / namespace (имени в родительском каталоге) при потере питания | НЕ Заявлено ни на одной из страниц CreateFile/WriteFile/FlushFileBuffers/CloseHandle/File Caching | **UNPROVEN (U9)** |
| 5 | Фактическая сохранность содержимого после power-loss (включая torn multi-sector) | Microsoft: multi-sector write атомарен только с транзакцией (§2.1); File Caching: данные до flush могут быть потеряны | **UNPROVEN (U1/U2)**; эмпирика — только R8-B |

Правило: подтверждением свойства 1–3 является фактический возврат
соответствующего вызова; свойства 4–5 ДОКАЗАТЬ вызовами нельзя —
только R8-B (эмпирическое свидетельство на проверенной конфигурации).

## 3. РЕКОМЕНДУЕМАЯ РЕАЛИЗАЦИЯ: `durable_write_once` (Correction A-1/B-2/C-1)

**Имя примитива — историческое/API-имя.** `durable_write_once` НЕ
означает доказанную namespace durability и НЕ является заявлением
«гарантированно долговечного создания»: последовательность §3.1
воспроизводит документированные шаги ниже, но свойства 4–5 из §2.5
(namespace durability; сохранность после power-loss) остаются UNPROVEN
и проверяются только R8-B эмпирически. Точная семантика шагов:

* **CreateFileW(CREATE_NEW)** — создание ИМЕНИ без перезаписи
  существующего объекта: документированная атомарность ОТНОСИТЕЛЬНО
  КОНКУРИРУЮЩЕГО СОЗДАНИЯ (ERROR_FILE_EXISTS при существующем имени);
  это НЕ гарантия сохранности имени после потери питания (U9);
* **WriteFile** — запись запрошенных байтов с проверкой количества
  (written == len; неполная запись — отказ, §3.1);
* **FlushFileBuffers** — сброс данных и метаданных ФАЙЛА (для файла,
  §2.5 свойство 3); НЕ гарантия namespace durability;
* **CloseHandle** — закрытие HANDLE, НЕ доказательство долговечности
  (B-2G);
* **namespace durability** — UNPROVEN (U9, §5);
* **фактическая сохранность после power-loss** — UNPROVEN до R8-B;
  после R8-B — только эмпирическое свидетельство проверенной
  конфигурации (§2.5/§7, U1/U2).

Перезапись невозможна по построению: CREATE_NEW отказывает при
существующем имени; никакая часть последовательности не открывает
существующий артефакт на запись.

### 3.1 Точная последовательность (B-2A: нормативный WinAPI-вариант A)

Все шаги работают с одним и тем же HANDLE, полученным на шаге 1.
HANDLE не преобразуется в file descriptor; никаких CRT/Python-вызовов
на этом HANDLE (§2.4). dwFlagsAndAttributes без FILE_FLAG_OVERLAPPED
(синхронный handle — предпосылка документированной семантики
lpNumberOfBytesWritten, §2.1).

```
durable_write_once(directory, filename, payload_bytes):   # вариант A — НОРМАТИВНЫЙ
  0. directory существует и является каталогом; иначе отказ.
     ДИАГНОСТИЧЕСКАЯ предпроверка target — НЕ защита от гонки,
     только быстрая диагностика; защита — контракт CREATE_NEW (шаг 1).
  1. h = CreateFileW(target, GENERIC_WRITE, dwShareMode=0,
        lpSecurityAttributes=NULL,
        dwCreationDisposition=CREATE_NEW,
        dwFlagsAndAttributes=FILE_ATTRIBUTE_NORMAL (| FILE_FLAG_WRITE_THROUGH
            — опциональное усиление, не обязательное),
        hTemplateFile=NULL)
     h == INVALID_HANDLE_VALUE → GetLastError():
       ERROR_FILE_EXISTS (80)   → WriteOnceViolationError — write-once
                                  отказ (включая проигранную гонку
                                  создателей), БЕЗ ретрая;
       ERROR_SHARING_VIOLATION / ERROR_ACCESS_DENIED
                                → транзиентные: серия §3.4 (≤3 попытки,
                                  deadline 15 с);
       любой другой код        → StorageIOError, fail-closed, БЕЗ ретрая.
  2. ok = WriteFile(h, payload_bytes, len(payload_bytes), &written, NULL)
     ok == FALSE        → StorageIOError (fail-closed; handle закрыть
                          на выходе — шаг 4-правило; частичный файл
                          остаётся, классификация W-β при recovery);
     ok == TRUE и written != len(payload_bytes)
                        → StorageIOError (НЕДОПУСТИМАЯ неполная запись:
                          документированная семантика синхронного
                          дискового handle — «returns when The number
                          of bytes requested is written»; расхождение —
                          нарушение контракта, fail-closed);
     ok == TRUE и written == len → шаг 3.
     ПОВТОРНАЯ ЗАПИСЬ НЕ ВЫПОЛНЯЕТСЯ ни при каком исходе (B-2E):
     позиция файла не контролируется, дублирование запрещено.
  3. ok = FlushFileBuffers(h)
     ok == FALSE → StorageIOError (fail-closed);
     ok == TRUE  → документированный сброс данных+metadata ФАЙЛА
                   выполнен (§2.5 свойство 3). НЕ заявлять namespace
                   durability (U9) и полную durability артефакта.
  4. ok = CloseHandle(h)
     ok == FALSE → диагностическая запись + StorageIOError (fail-closed
                   цикла; содержимое уже сброшено шагом 3, но возврат
                   ошибки закрытия НЕ маскируется; handle считается
                   потенциально незакрытым и повторно не используется);
     ok == TRUE  → handle закрыт. CloseHandle — гигиена handle
                   (и last-write-time по WriteFile Remarks);
                   НЕ маркер долговечности (B-2G).
  5. Возврат успеха вызывающему ТОЛЬКО если шаги 1-3 вернули успех
     И шаг 4 не вернул ошибку. Любой отказ любого шага — отказ
     примитива без повторных попыток записи (частичный файл
     классифицируется recovery по содержимому, W-β).
```

Допустимый stdlib-вариант B (§2.4) обязан воспроизводить ту же
семантику: fd = os.open(O_WRONLY|O_CREAT|O_EXCL|O_BINARY) →
os.write в цикле до полной записи → os.fsync(fd) → os.close(fd);
FileExistsError → WriteOnceViolationError; любая ошибка/неполная
запись → fail-closed; правила ретрая §3.4 применяются к os.open.

**Поведение при повторной попытке создания того же имени (B-2D):**
повторный вызов durable_write_once для существующего target (полного
или частичного) — ВСЕГДА ERROR_FILE_EXISTS → WriteOnceViolationError
(B-2E: никакая повторная запись поверх частичного файла невозможна).

**TEMP/rename отсутствуют (B-2F):** никаких temp-файлов, rename,
os.replace, MOVEFILE_REPLACE_EXISTING в любом варианте пути.

### 3.2 Crash-window семантика (уточнение Correction B-1G)

CREATE_NEW создаёт целевое имя СРАЗУ, содержимое появляется позже.
Восстановление никогда не доверяет имени файла — только пересчитанным
content-хешам (гейты N2–N5, документ 2 §7). Окна одного вызова:

* **W-α** — до шага 1: артефакта нет; наблюдатель не видит имени.
* **W-β** — от успешного CreateFileW до завершения FlushFileBuffers
  (включая частичную запись/отказ WriteFile/отказ flush): файл С
  ФИНАЛЬНЫМ ИМЕНЕМ, содержимое неполное или не сброшено. Здесь
  действует документированное признание Microsoft об окне кэша
  («loss of power … before the flush … the cached data will be
  lost», §2.1 File Caching). Классификация при recovery: имя ≤ K
  (ссылка из acked metadata/ack) → хеш-несовпадение → **H76-B-33N →
  BLOCKED**; имя > K → часть неподтверждённого хвоста → **H76-B-31N →
  BLOCKED** (документ 2 §8, Correction A-2). Частичное содержимое
  НЕВЕРИФИЦИРУЕМО и подтверждением стать не может.
* **W-γ** — после успешного возврата FlushFileBuffers. **Честная
  формулировка (B-1G):** на этом окне заявляется РОВНО следующее:
  (i) шаги 1–3 документированного контракта выполнены — имя создано
  без перезаписи, запрошенные байты записаны, данные и metadata ФАЙЛА
  сброшены на устройство (§2.5, свойства 1–3); (ii) долговечность
  directory entry / namespace при потере питания НЕ заявляется (U9);
  (iii) фактическая сохранность после power-loss — эмпирический
  вопрос, проверяемый ТОЛЬКО R8-B, и даже успешный R8-B — свидетельство
  на проверенной конфигурации, а не универсальная гарантия для всех
  устройств NTFS (U1). Формулировка «артефакт durable» без этих
  оговорок ЗАПРЕЩЕНА в любом документе пакета и в отчётах R2–R9.
* 3.2.1 **Частичный ACK (специальный случай W-β).** Канонический
  документ — одна строка JSON + `\n`; усечение даёт валидный JSON
  только если утрачен исключительно финальный `\n`. Такой ack проходит
  parse, но recovery принимает его ТОЛЬКО после полного каскада N2–N6:
  цепочка prev, bind metadata (content-hash), все сегменты и все
  записи верифицированы. Подтверждение основано на ФАКТИЧЕСКИ
  верифицированном содержимом, а не на факте возврата вызова;
  «ложной» подтверждённой истории не возникает ни в одном окне. Если
  усечение задело хоть один байт содержимого — parse или bind
  отказывают (H76-B-33N).

### 3.3 Точная сигнатура WinAPI (вариант A)

```python
# ctypes, без преобразований HANDLE↔fd
CreateFileW      = kernel32.CreateFileW
  # → HANDLE (h) ; h == INVALID_HANDLE_VALUE (-1) → GetLastError()
WriteFile        = kernel32.WriteFile
  # BOOL WriteFile(HANDLE hFile, LPCVOID lpBuffer,
  #                DWORD nNumberOfBytesToWrite,
  #                LPDWORD lpNumberOfBytesWritten, HANDLE hOverlapped=NULL)
  # hOverlapped = NULL (синхронный handle, без FILE_FLAG_OVERLAPPED)
FlushFileBuffers = kernel32.FlushFileBuffers   # BOOL FlushFileBuffers(HANDLE hFile)
CloseHandle      = kernel32.CloseHandle        # BOOL CloseHandle(HANDLE hObject)
dwDesiredAccess       = GENERIC_WRITE (0x40000000)
dwShareMode           = 0 (эксклюзивно; однописатель L-19)
dwCreationDisposition = CREATE_NEW (1)
dwFlagsAndAttributes  = FILE_ATTRIBUTE_NORMAL (0x80);
                        | FILE_FLAG_WRITE_THROUGH (0x80000000) — опция
```
* Запрещено в сигнатуре: CREATE_ALWAYS, OPEN_ALWAYS, TRUNCATE_EXISTING,
  запись через OPEN_EXISTING, GENERIC_READ-дескриптор для записи,
  FILE_FLAG_OVERLAPPED, FILE_FLAG_DELETE_ON_CLOSE.
* Вариант B (stdlib) — §2.4/§3.1; смешивание вариантов внутри одного
  пути записи запрещено (§3.5).

### 3.4 Retry/deadline-семантика (Correction A-5; применяется только к шагу 1)

| Код ошибки CreateFileW | Классификация | Действие |
|---|---|---|
| ERROR_FILE_EXISTS (80) | ПОСТОЯННАЯ: write-once нарушение (в т.ч. проигранная гонка) | отказ WriteOnceViolationError, БЕЗ ретрая |
| ERROR_SHARING_VIOLATION | ТРАНЗИЕНТНАЯ (внешний держатель handle) | ограниченный ретрай, серия A |
| ERROR_ACCESS_DENIED (контекст delete-pending/внешних блокировок) | ТРАНЗИЕНТНАЯ | серия A |
| любой другой код | ПОСТОЯННАЯ | StorageIOError, fail-closed, БЕЗ ретрая |

Серия ретраев (детерминированная):
1. **Максимум 3 попытки** (1 начальная + 2 повторных) — счётчик, безусловный предел; бесконечные повторы отсутствуют.
2. **Backoff-константы** {50 ms, 200 ms}.
3. **Deadline серии: 15 с wall-clock** — измеряется ТОЛЬКО платформенным адаптером внутри одного вызова; исчерпание → StorageIOError. Wall-clock НЕ попадает в артефакты, НЕ участвует в порядке поколений/подтверждений и НЕ служит доказательством порядка долговечных записей (B-2).
4. Ретраи применимы ТОЛЬКО к шагу 1 (CreateFileW). Ошибки WriteFile/FlushFileBuffers/CloseHandle — fail-closed немедленно (частичный файл классифицируется при recovery; повторная запись в тот же target невозможна — CREATE_NEW откажет, §3.1).

### 3.5 Запрещённые конструкции (негативные требования)

1. **MOVEFILE_REPLACE_EXISTING для любых write-once объектов H7.6**; `os.replace` в путях H7.6 (реализует REPLACE_EXISTING).
2. Temp+rename-паттерн для артефактов v1 (создание `.tmp`-объектов и rename в целевое имя); Correction A-2: протокол не создаёт temp-файлов.
3. Любой путь записи, допускающий замену/усечение существующего артефакта (CREATE_ALWAYS / TRUNCATE_EXISTING / запись через OPEN_EXISTING); повторная запись поверх частичного файла (B-2E).
4. Смешивание HANDLE и file descriptor в одном пути записи; msvcrt.get_osfhandle / _open_osfhandle в путях v1 (двойное владение/закрытие) (B-2B).
5. Заявление CloseHandle как маркера долговечности (B-2G); заяв FlushFileBuffers как полной durability артефакта или namespace durability (B-1C, U9).
6. `open(...).flush()` без последующего os.fsync как маркер долговечности.
7. «Эквивалент fsync(directory)» на Windows — не существует в публичном API; полагаться запрещено; dir-handle flush — избыток, не опора (U-класс).
8. Файлы данных с FILE_ATTRIBUTE_TEMPORARY; Alternate Data Streams для данных H7.6.
9. Системное время для порядка/подтверждения (B-2); wall-clock — только deadline-ограничитель §3.4(3).
10. Бесконечные или несчётные повторные попытки любой операции.
11. Повторное открытие/дозапись открытого примитивом HANDLE (позиция не контролируется).

### 3.6 Оценённые альтернативы и причины отклонения (Correction A-1)

| Вариант | Решение | Обоснование |
|---|---|---|
| temp + MoveFileEx(REPLACE_EXISTING) | ОТКЛОНЁН | флаг допускает замену содержимого существующего артефакта — прямое нарушение write-once; сам по себе не долговечный маркер |
| temp + MoveFileEx БЕЗ REPLACE | ОТКЛОНЁН | документация MoveFileExA описывает замену только с флагом; race-семантика проверки существования внутри rename не документирована — гарантия НЕ подтверждена документированным механизмом (иначе — UNPROVEN + стоп R2) |
| **CREATE_NEW (CreateFileW / O_CREAT\|O_EXCL)** | **ВЫБРАН** | документированный контракт «создать, только если не существует» с явным ERROR_FILE_EXISTS (§2.1); отсутствие перезаписи — свойство самого вызова |
| Прямая запись без FlushFileBuffers | ОТКЛОНЁН | File Caching: write-back cache; metadata всегда кэшируется; данные до flush могут быть потеряны (§2.1) |
| FILE_FLAG_NO_BUFFERING + WRITE_THROUGH как основной путь | ОТКЛОНЁН для v1 | жёсткие требования выравнивания (File Buffering); усложнение без изменения статуса U9/U1; допустим как избыточный вариант R8-B-исследований |

## 4. ТРЕБОВАНИЯ К СРЕДЕ ХРАНЕНИЯ (проверка при init)

* Файловая система тома хранилища — **NTFS** (FAT32/exFAT отвергнуты);
  проверка при init_storage через GetVolumeInformation (R2-тест).
* Один локальный том; сетевые диски, USB-removable, RAM-диски — вне
  v1-доказательств; BitLocker/сжатые каталоги — U5.
* Длина путей артефактов < MAX_PATH (260); `\\?\` не используется.
* Имена артефактов фиксированного формата — исключают case-коллизии
  NTFS и 8.3-конфликты. Каталог `incidents/` подчиняется тем же
  правилам (документ 5 §9.1, Correction A-3).

## 5. UNPROVEN-СВОЙСТВА (явный реестр; не заявлять доказанными)

| ID | Свойство | Статус | Следствие для дизайна |
|---|---|---|---|
| U1 | Hardware disk cache отрабатывает flush-запросы ОС | UNPROVEN (Microsoft: «Not all hard disk hardware supports this») | recovery не доверяет «успеху», всегда пересчитывает хеши; R8-B обязателен; успех R8-B — свидетельство на проверенной конфигурации, не универсальная гарантия |
| U2 | Сохранность содержимого в окне W-β (CreateFileW → завершение FlushFileBuffers) при РЕАЛЬНОМ отключении питания; включая torn multi-sector writes (WriteFile: multi-sector атомарен только с транзакцией) | UNPROVEN до R8-B | выживший частичный/полный артефакт классифицируется по содержимому (§3.2); ложного подтверждения неверного содержимого нет по построению |
| U3 | FlushFileBuffers на каталоге — недокументировано для каталогов | UNPROVEN / недокументировано | запрещено опираться для корректности; избыточно-допустимо |
| U4 | $LogFile/NTFS self-healing сохраняет metadata при hard crash | UNPROVEN средствами H7.6 | хеш-верификация всех артефактов обязательна (N2–N5) |
| U5 | Поведение на BitLocker/сжатых/зашифрованных каталогах, SSD с нестабильным write cache, нестандартные секторы | UNPROVEN | environment_attestation — декларация (зеркало L-10); R8-B на целевой конфигурации |
| U6 | Отсутствие вмешательства третьих процессов в диапазоне между фазами | UNPROVEN | однописатель + §3.4; внешняя подмена обнаруживается хешами → BLOCKED |
| U7 | Долговечность при отказе самого устройства (bad blocks, SMART) | UNPROVEN | вне средств приложения; компенсация — владельческие BK-копии (BL-6) |
| U8 | Эксклюзивность CREATE_NEW при одновременных создателях вне локальной NTFS | n/a для v1 | v1 ограничен локальной NTFS (OD-H76-8); вне v1 не заявляется |
| U9 | **Долговечность directory entry / namespace** (имени файла в родительском каталоге) после реальной потери питания — в т.ч. после успешного возврата FlushFileBuffers для файла | **UNPROVEN (B-1D)**: страницы CreateFile/WriteFile/FlushFileBuffers/CloseHandle/File Caching НЕ содержат заявления о гарантии | последовательность §3.1 — лучшая доступная документированная практика; свойство проверяется ТОЛЬКО R8-B (эмпирически, per-конфигурация); в формулировках W-γ и отчётах — никогда не заявляется как гарантия |

## 6. ДЕТЕРМИНИРОВАННЫЕ ТЕСТЫ (R2; проверки без sleep-зависимостей)

* **T-W1 happy path + повтор:** последовательность §3.1 создаёт
  артефакт; повторный вызов с тем же именем → WriteOnceViolationError
  (ERROR_FILE_EXISTS по документированному контракту CREATE_NEW, НЕ по
  предпроверке).
* **T-W2 отказы записи/flush (шаги 2-3):** инъекция ошибки WriteFile
  (FALSE) → StorageIOError + закрытие handle + W-β-классификация;
  инъекция written < len → StorageIOError; инъекция ошибки
  FlushFileBuffers → StorageIOError; повторный вызов того же имени →
  WriteOnceViolationError (поверх частичного файла записи нет — B-2E).
* **T-W3 race двух создателей:** два одновременных durable_write_once
  одного имени → ровно один успех, второй → WriteOnceViolationError
  (контракт CREATE_NEW; на реальном API, не на предпроверке).
* **T-W4 retry-серия (A-5):** ERROR_SHARING_VIOLATION на первых k<2
  Create-попытках → успех; k≥2 → fail-closed; счётчик ≤3;
  ERROR_ACCESS_DENIED → та же серия; ERROR_FILE_EXISTS и обычные
  IO-коды → без ретрая; deadline-инъекция → отказ при исчерпании;
  backoff-константы соблюдены.
* **T-W5 недоступность CREATE_NEW/O_EXCL-пути:** полный отказ
  примитива (никакого fallback на os.replace/temp-rename) — негативный
  тест.
* **T-W6 не-NTFS том:** эмуляция GetVolumeInformation ≠ NTFS → отказ
  init_storage.
* **T-W7 внешняя подмена содержимого существующего артефакта:**
  обнаруживается recovery хеш-сверкой → BLOCKED (write-once после
  создания защищается верификацией содержимого, не API).
* **T-W8 wall-clock-изоляция (A-5):** после серии с ретраями/дедлайном
  в артефактах нет time-полей; порядок/подтверждения не изменились.
* **T-W9 гигиена последовательности (B-2):** инъекция отказа
  CloseHandle → StorageIOError + диагностическая запись; handle не
  переиспользуется; структурный grep-контроль отсутствия
  fd/HANDLE-смешивания (get_osfhandle/_open_osfhandle в путях записи);
  отсутствие temp/rename путей (B-2F).
* Все T-W* — процесс-локальные, детерминированные (fault points через
  явные seam-параметры теста); проверки по счётчикам/флагам, НЕ по
  sleep-времени.

## 7. РЕАЛЬНЫЕ CRASH-ТЕСТЫ (R8) — КЛАССЫ СВИДЕТЕЛЬСТВ

* **R8-A process-kill matrix:** дочерний процесс выполняет flush-цикл
  с инструментированными точками останова (после каждой фазы 1–5 и
  на каждом шаге §3.1 внутри durable_write_once); родитель завершает
  его TerminateProcess в точке K, перезапускает recovery и сверяет
  исход с N-01…N-17. **Явно (Correction A-1 + B-1E): успех R8-A —
  свидетельство о потере ПРОЦЕССА (OS-кэш выживает); он НЕ доказывает
  ни защиту от потери питания, ни namespace durability после потери
  питания (U9), и НЕ может предъявляться как durability-доказательство.**
* **R8-B real power-loss (обязательный, владельческий):** целевая
  машина + целевой диск; отключение питания в каждом окне W-α/W-β/W-γ
  каждой фазы (классы × ≥10 повторов); после каждого — cold boot,
  recovery, инвентаризация, сверка исхода с матрицей. **Результаты
  R8-B — эмпирические свидетельства НА ПРОВЕРЕННОЙ КОНФИГУРАЦИИ
  (B-1F); они НЕ обобщаются автоматически на все устройства NTFS
  (U1/U9); только R8-B даёт durability-свидетельства, и только в
  объёме проверенных конфигураций.** Признак приёмки: ни один исход не
  противоречит классификации; ни одно «подтверждённое» состояние не
  читается с нарушенными хешами; ни один BLOCKED-случай не показывает
  «тихого» fallback.
* **R8-C evidence class:** результаты R8-B — обязательное приложение к
  R8-acceptance с явной фиксацией конфигурации (железо, диск,
  драйверы, firmware); без R8-B никакие durability-формулировки не
  принимаются (BL-5; L-16; документ 1 §13).

## 8. КРИТЕРИИ НЕПРИНЯТИЯ R2/R8 (stop conditions)

1. Любой тест R8-B, где «подтверждённая» история прочитана с
   нарушенным хешем (тихая порча) — НЕПРИНЯТИЕ и возврат на R2.
2. Любой случай, когда recovery «подтвердил» поколение без полной
   проверки цепочки и bind-хешей — НЕПРИНЯТИЕ.
3. MOVEFILE_REPLACE_EXISTING / os.replace / temp+rename / fd-HANDLE
   смешивание в любом пути записи write-once объектов — НЕПРИНЯТИЕ
   (Correction A-1/B-2).
4. Зависимость корректности от недокументированных API (U3-опора) или
   от свойств ФС вместо контракта CREATE_NEW — НЕПРИНЯТИЕ.
5. Заявление namespace durability (U9) или полной durability артефакта
   на основании возврата FlushFileBuffers/CloseHandle — НЕПРИНЯТИЕ
   (B-1C/G); durability-формулировки без R8-B и без оговорки
   «per-конфигурация» — НЕПРИНЯТИЕ.
6. Отсутствие R8-B на целевой конфигурации — durability-заявления
   запрещены; R9 не может быть принят.
7. Расхождение фактических исходов с матрицей N-01…N-17 (документ 5) —
   обязательный расхождение-отчёт и пересмотр.

## 9. ИСТОЧНИКИ (первоисточники Microsoft Learn; проверены 2026-12-09)

* [REF-1a] CreateFileA/W (dwCreationDisposition CREATE_NEW;
  Caching Behavior — metadata и FlushFileBuffers; FILE_FLAG_WRITE_THROUGH/
  NO_BUFFERING/BACKUP_SEMANTICS; delete-pending) — learn.microsoft.com/
  en-us/windows/win32/api/fileapi/nf-fileapi-createfilea.
* [REF-1b] WriteFile (return values; lpNumberOfBytesWritten; «returns
  when…»; locked portion; last write time / close; single/multi-sector
  atomicity) — …/nf-fileapi-writefile.
* [REF-1c] FlushFileBuffers («Flushes the buffers of a specified
  file…»; GENERIC_WRITE; «writes all the buffered information for a
  specified file to the device»; volume-вариант) — …/nf-fileapi-
  flushfilebuffers. Отсутствие заявления о directory entry durability —
  факт страницы (U9).
* [REF-1d] CloseHandle («Closes an open object handle»; нет заявлений
  о долговечности) — …/api/handleapi/nf-handleapi-closehandle.
* [REF-1e] File Caching (write-back cache; metadata always cached;
  loss-of-power окно; FILE_FLAG_WRITE_THROUGH) — …/win32/fileio/
  file-caching.
* [REF-1f] MoveFileExA/W; «Moving and Replacing Files» — фон ревизии A.
* [REF-2, вторичный, эмпирика] L. Monson, luth.io, 2026-08 — §2.3;
  ненормативный.
* [REF-3] Python docs os.fsync (Windows → _commit); CPython issues
  #90161, bpo-1704547 (os.replace → MoveFileExW REPLACE_EXISTING).
* [REF-4] CPython Modules/posixmodule.c (os_open_impl): маппинг
  O_CREAT|O_EXCL → CREATE_NEW, FileExistsError на ERROR_FILE_EXISTS;
  факт исходного кода CPython; корректность примитива не зависит от
  деталей маппинга (нормативный путь — вариант A, §2.4/§3.1).
