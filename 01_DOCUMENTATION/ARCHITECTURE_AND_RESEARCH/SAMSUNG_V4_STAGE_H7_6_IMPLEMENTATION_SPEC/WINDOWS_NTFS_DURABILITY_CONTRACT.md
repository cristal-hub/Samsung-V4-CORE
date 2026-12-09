# SAMSUNG V4 CORE — H7.6 — IMPLEMENTATION SPECIFICATION
# WINDOWS_NTFS_DURABILITY_CONTRACT.md — КОНТРАКТ ДОЛГОВЕЧНОСТИ
# ЗАПИСИ ДЛЯ WINDOWS + ЛОКАЛЬНАЯ NTFS (MODE N)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Implementation Specification (документ 3 из 8 + манифест)
**Базовый commit:** `10807484873f6663d3812238e99a6a963febfac3`
**Дата:** 2026-12-09. **Статус:** ПРОЕКТ СПЕЦИФИКАЦИИ — READY FOR
OWNER REVIEW. Реализация НЕ начинается до явного утверждения
спецификации владельцем.
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.

**Ратифицированная основа:** OD-H76-8 / ND-4 / C-6 / C-12 (Owner
Decision Record §A/§C: Windows для разработки и использования,
локальная NTFS для v1; Linux/POSIX вне v1; выбор платформы НЕ является
доказательством долговечности; Windows-specific durable-write/replace
поведение и crash-восстановление обязательны к проверке в R2/R8;
POSIX dir-fsync-семантика НЕ переносится; никакие durability-гарантии
до доказательств), BL-5 (Windows durability evidence — жёсткая
предпосылка R2/R8), L-16 (с уточнением §G Decision Record: выбор
Windows+NTFS заменяет старую формулировку «платформа не выбрана»;
субстантивное ограничение сохраняется: долговечность НЕ доказана).

---

## 1. НАЗНАЧЕНИЕ

Документ определяет: (а) какие Windows-механизмы доступны для
долговечной записи и атомарной замены файлов (с цитатами
первоисточников); (б) рекомендуемую реализацию примитива
`durable_write_once` для `durable_persistence/`; (в) ограничения
NTFS/Windows и свойства, которые НЕВОЗМОЖНО доказать на уровне
приложения; (г) критерии непринятия R2/R8; (д) детерминированные
fault-injection тесты и протокол реальных crash-тестов.

Главный принцип: **Mode N не может ДОКАЗАТЬ долговечность средствами
приложения — он может ГАРАНТИРОВАННО ОБНАРУЖИТЬ её нарушение**.
Каждый записанный артефакт содержит content-хеши; восстановление
пересчитывает их и fail-closed останавливается при любом
несоответствии. Потеря долговечности превращается в
RECOVERY_BLOCKED (никогда — в «тихую» порчу подтверждённой истории).

## 2. ВЕРИФИЦИРОВАННЫЕ МЕХАНИЗМЫ WINDOWS (первоисточники)

### 2.1 FlushFileBuffers (Kernel32)

Источник: learn.microsoft.com/en-us/windows/win32/api/fileapi/
nf-fileapi-flushfilebuffers (проверено 2026-12-09).

* «Flushes the buffers of a specified file and causes all buffered
  data to be written to a file»; «writes all the buffered information
  for a specified file to the device».
* Требует handle с правом **GENERIC_WRITE** (handle только для чтения
  → функция не гарантируется; эмпирика: ERROR_ACCESS_DENIED).
* Документированное замечание о цене: функция «can be inefficient
  when used after every write»; Microsoft рекомендует для частых
  записей буферизованный ввод-вывод запрещающий кэш
  (FILE_FLAG_NO_BUFFERING + FILE_FLAG_WRITE_THROUGH).
* Flush всего тома: handle тома + административные права (вне v1 —
  не используется, право администратора не требуется).
* Поведение на handle каталога **документацией НЕ определено**
  (см. §5 UNPROVEN-U3).

### 2.2 CreateFile — флаги кэширования

Источник: learn.microsoft.com/en-us/windows/win32/api/fileapi/
nf-fileapi-createfilea (проверено 2026-12-09).

* **FILE_FLAG_WRITE_THROUGH (0x80000000):** «Write operations will
  not go through any intermediate cache, they will go directly to
  disk»; с системным кэшем — «data is written to the system cache but
  is flushed to disk without delay». **Критично для Mode N:**
  «A write-through request via FILE_FLAG_WRITE_THROUGH also causes
  NTFS to flush any metadata changes, such as a time stamp update or
  a **rename operation**, that result from processing the request» —
  write-through-запрос сбрасывает на диск metadata-изменения NTFS,
  включая rename.
* **FILE_FLAG_NO_BUFFERING (0x20000000):** отключает системный кэш
  данных; «There are strict requirements» (выравнивание буфера,
  смещения и размера — File Buffering); вместе с WRITE_THROUGH —
  «The operating system also requests a write-through of the hard
  disk's local hardware cache to persistent media» с оговоркой
  «**Not all hard disk hardware supports this write-through
  capability**»; metadata при этом всё равно может кэшироваться
  («the file metadata may still be cached, for example, when creating
  an empty file. To ensure that the metadata is flushed to disk, use
  the FlushFileBuffers function»).
* **FILE_FLAG_BACKUP_SEMANTICS (0x02000000):** «You must set this
  flag to obtain a handle to a directory».
* Флаги WRITE_THROUGH и NO_BUFFERING независимы и комбинируемы.

### 2.3 MoveFileEx / MoveFileExW — атомарная замена

Источник: learn.microsoft.com/en-us/windows/win32/api/winbase/
nf-winbase-movefileexa (проверено 2026-12-09).

* **MOVEFILE_REPLACE_EXISTING (0x1):** «If a file named
  lpNewFileName exists, the function replaces its contents with the
  contents of the lpExistingFileName file»; «If lpNewFileName names an
  existing directory, an error is reported».
* **MOVEFILE_WRITE_THROUGH (0x8):** «The function does not return
  until the file is actually moved on the disk. Setting this value
  guarantees that a move performed as a copy and delete operation is
  flushed to disk before the function returns. The flush occurs at
  the end of the copy operation.» Для перемещения В ПРЕДЕЛАХ ОДНОГО
  тома операция является переименованием (copy не выполняется);
  документированная формулировка «does not return until the file is
  actually moved on the disk» применяется безусловно, гарантия же
  flush сформулирована для copy+delete — эта разница учтена в §4
  (design не полагается на недокументированные детали).
* Перемещение между томами деградирует в copy+delete только с
  MOVEFILE_COPY_ALLOWED и НЕ атомарно → **temp-файл обязан
  создаваться в том же каталоге (тот же том)** — hard requirement.
* MAX_PATH: по умолчанию 260 символов; расширение через префикс
  `\\?\` или opt-in длинных путей (Windows 10 1607+).

### 2.4 Python-уровень (CPython)

* `os.fsync(fd)`: официальная документация (docs.python.org/3/
  library/os.html): «on Windows, the MS _commit() function» —
  обёртка FlushFileBuffers; для буферизованного объекта сначала
  `f.flush()`, затем `os.fsync(f.fileno())` (требование docs).
  `flush()` буферизованного файла сами по себе — ТОЛЬКО пользовательский
  буфер уровня процесса, НЕ FlushFileBuffers.
* `os.replace(src, dst)` на Windows: CPython вызывает
  `MoveFileExW(src, dst, MOVEFILE_REPLACE_EXISTING)` (подтверждено
  CPython issue tracker #90161 и bpo-1704547, Modules/posixmodule.c).
  **MOVEFILE_WRITE_THROUGH НЕ передаётся** → `os.replace` сам по себе
  НЕ является маркером долговечной фиксации (rename может достичь
  диска позже возврата; при краше до записи metadata NTFS rename
  может быть утрачен).
* `tempfile.mkstemp(dir=...)`: создаёт файл O_CREAT|O_EXCL|O_BINARY
  в заданном каталоге (тот же том — hard requirement §2.3).

## 3. РЕКОМЕНДУЕМАЯ РЕАЛИЗАЦИЯ: `durable_write_once` (R2)

### 3.1 Протокол (порядок обязателен)

```
durable_write_once(directory, filename, payload_bytes):
  1. directory существует и является каталогом; иначе отказ
     (структура не создаётся молча).
  2. target = directory\filename; если target существует → отказ
     (write-once; перезапись запрещена).
  3. fd, tmp = tempfile.mkstemp(prefix=filename + ".", suffix=".tmp",
       dir=directory)                    # тот же том (§2.3)
  4. write(fd, payload_bytes); f.flush(); os.fsync(fd)   # FlushFileBuffers
  5. close(fd)
  6. атомарная долговечная замена: MoveFileExW(tmp, target,
       MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)
       — ctypes-вызов (WinAPI-примитив ниже); при недоступности
       ctypes/WinAPI → отказ fail-closed (НИКАКОГО «тихого» fallback
       на os.replace без WRITE_THROUGH).
  7. cleanup: если операция упала и tmp существует → unlink(tmp)
     (лучше-усилие; остаток классифицируется recovery как артефакт
     неподтверждённого хвоста → BLOCKED, см. протокол ACK §7).
```

### 3.2 Почему именно эта последовательность

* Шаг 4 (fsync файла) делает **данные файла** durable до появления
  целевого имени: наблюдаемое имя никогда не ссылается на недописанные
  данные.
* Шаг 6 (WRITE_THROUGH rename) делает durable **саму замену
  (directory entry)**: FILE_FLAG_WRITE_THROUGH-dокументация прямо
  заявляет сброс NTFS metadata (включая rename) при write-through-
  обработке запроса, а MOVEFILE_WRITE_THROUGH — «does not return
  until the file is actually moved on the disk».
* Пара (шаг 4 + шаг 6) не полагается ни на dir-fsync (его POSIX
  эквивалента в v1 нет), ни на недокументированное поведение.
* Даже при отказе оборудования/драйвера (ложный успех шага 6)
  восстановление (документ 5) пересчитывает content-хеши и fail-closed
  останавливается: «тихая» порча подтверждённой истории невозможна
  без дефекта в самих механизмах хеширования.

### 3.3 WinAPI-примитив (ctypes), точная сигнатура

```python
MoveFileExW ctypes.WINFUNCTYPE(BOOL, LPCWSTR, LPCWSTR, DWORD)
flags = MOVEFILE_REPLACE_EXISTING (0x1) | MOVEFILE_WRITE_THROUGH (0x8)
```
* Запрещено: MOVEFILE_COPY_ALLOWED (межтомная деградация),
  MOVEFILE_DELAY_UNTIL_REBOOT, MOVEFILE_WRITE_THROUGH без REPLACE
  (в нашем сценарии target не существует → rename без замены; REPLACE
  флаг сохраняется как защита от race с leftover-артефактом).
* Ошибки: неуспех MoveFileExW → PersistenceError с GetLastError;
  частичные состояния классифицируются протоколом ACK.
* Кросс-платформенный guard: функция возвращает отказ на не-Windows
  (v1 не поддерживает иные платформы — OD-H76-8).

### 3.4 Транзиентные ошибки замены (спецификация поведения)

Эмпирический источник [REF-2, luth.io 2026-08, вторичный]: во время
in-flight замены конкурентный заменитель получает
ERROR_ACCESS_DENIED / ERROR_SHARING_VIOLATION; «delete-pending» окно
под нагрузкой превышало 9 секунд. Mode N однописателен (L-19), но
внешние держатели handle возможны (антивирус, индексатор, архиватор).

* Спецификация: РОВНО ОДНА ограниченная повторная попытка серии
  ТОЛЬКО для ERROR_ACCESS_DENIED / ERROR_SHARING_VIOLATION при
  Replace-шаге, bounded (deadline 15 с, детерминированные интервалы
  НЕ на sleep-времени — счётчик попыток, без использования
  системного времени для порядка), затем fail-closed отказ цикла ДО
  ACK_COMMIT (цикл повторится при следующем deliver(); неподтверждённый
  хвост BLOCKED-семантики не возникает, если ни один артефакт цикла
  не был заменён… NOTE: артефакты фаз 1-4 уже могли быть записаны —
  тогда это «неоднозначный неподтверждённый хвост» → RECOVERY_BLOCKED
  при рестарте; владелец решает через runbook TRUNC-1).
* Никакие другие ошибки не ретраятся.

### 3.5 Запрещённые конструкции (негативные требования)

1. `os.replace` без WRITE_THROUGH как маркер фиксации ACK (разрешён
   ТОЛЬКО внутри durable_write_once как часть шага 6, который
   реализуется write-through-вызовом).
2. `open(...).flush()` без последующего `os.fsync` как маркер
   долговечности.
3. «Эквивалент fsync(directory)» на Windows — не существует в
   публичном API; полагаться на него запрещено. Необязательная
   дополнительная операция ( FlushFileBuffers на каталоге,
   открытому с GENERIC_READ|GENERIC_WRITE|FILE_FLAG_BACKUP_SEMANTICS,
   эмпирически работает [REF-2]) — допустима КАК ИЗБЫТОК, но
   корректность протокола НЕ ДОЛЖНА на неё опираться (см. U3).
4. Файлы данных с FILE_ATTRIBUTE_TEMPORARY (система может вообще не
   записывать такие файлы).
5. Alternate Data Streams для данных H7.6.
6. Запись вне каталога целевого файла; prefetch-кэши или memmap
   вместо FlushFileBuffers для фиксации.
7. Использование системного времени для порядка или подтверждения
   (B-2; `GetSystemTime`/`time.time` НЕ входят ни в один артефакт).

## 4. ТРЕБОВАНИЯ К СРЕДЕ ХРАНЕНИЯ (проверка при init)

* Файловая система тома хранилища — **NTFS** (FAT32/exFAT отвергнуты:
  нет journaling-семантик, требуемых контрактом; проверка при
  init_storage через GetVolumeInformation — cross-check R2-теста).
* Один локальный том; сетевые диски, USB-removable, RAM-диски,
  BitLocker-тома поверх — вне v1-доказательств (маркируются
  окружением, не проверяются функционально; см. U5).
* Длина путей артефактов < MAX_PATH (260) — контроль при init;
  `\\?\`-префиксы не используются (короткие имена фиксированного
  формата).
* Имена артефактов фиксированного формата (`segment-…json`,
  `metadata-000001.json`, `ack-000001.json`) — исключают
  case-коллизии NTFS (регистронезависимость) и 8.3-конфликты.

## 5. UNPROVEN-СВОЙСТВА (явный реестр; не заявлять доказанными)

| ID | Свойство | Статус | Следствие для дизайна |
|---|---|---|---|
| U1 | Hardware disk cache отрабатывает write-through-запрос ОС | UNPROVEN (Microsoft: «Not all hard disk hardware supports this») | recovery не доверяет «успеху», всегда пересчитывает хеши; R8 power-loss обязателен |
| U2 | Оконный интервал между fsync(файл) и write-through-rename при реальном отключении питания | UNPROVEN до R8 | потеря rename → артефакт с новым именем отсутствует → tail/BLOCKED-семантика; ложного подтверждения нет |
| U3 | FlushFileBuffers на каталоге (BACKUP_SEMANTICS + GENERIC_WRITE) — работает эмпирически [REF-2], но НЕ документировано Microsoft для каталогов | UNPROVEN / недокументировано | запрещено опираться для корректности; допускается как belt-and-braces с пометкой |
| U4 | $LogFile/NTFS self-healing сохраняет все metadata при hard crash | UNPROVEN средствами H7.6 | хеш-верификация всех артефактов обязательна (GATE-N2…N5) |
| U5 | Поведение на BitLocker/сжатых/зашифрованных каталогах, SSD с нестабильным write cache, NTFS на нестандартных размерах сектора | UNPROVEN | окружение фиксируется в storage_format.json как `environment_attestation` (декларация, не доказательство — зеркало L-10); R8 — на целевой конфигурации |
| U6 | Отсутствие вмешательства третьих процессов (антивирус/индексация) в диапазоне между фазами | UNPROVEN | однописатель + sharing-violation-обработка §3.4; любое внешнее изменение обнаруживается хешами → BLOCKED |
| U7 | Долговечность данных при отказе самого устройства (bad blocks, SMART-события) | UNPROVEN | вне средств приложения; компенсация — владельческие резервные копии (runbook BK-1; BL-6) |

## 6. ДЕТЕРМИНИРОВАННЫЕ ТЕСТЫ (R2; без sleep/сети/системного времени)

* **T-W1 happy path:** durable_write_once создаёт файл; повторный вызов
  с тем же именем → отказ write-once.
* **T-W2 отказ fsync:** инъекция ошибки os.fsync → исключение,
  tmp удалён/остаток классифицирован, target НЕ создан.
* **T-W3 отказ rename:** инъекция ошибки MoveFileExW → исключение,
  классификация §3.4, target НЕ создан (или leftover-tmp фиксируется
  discovery как хвост).
* **T-W4 sharing-violation:** эмуляция ERROR_ACCESS_DENIED на первом
  Replace → единственная ретрия → успех; при истечении deadline →
  fail-closed отказ цикла.
* **T-W5 недоступность ctypes/WinAPI:** полный отказ durable_write_once
  (никакого silent fallback на os.replace) — негативный тест.
* **T-W6 не-NTFS том:** эмуляция GetVolumeInformation ≠ NTFS → отказ
  init_storage.
* **T-W7 write-once через сущности:** попытка os.replace поверх
  существующего артефакта вне примитива → обнаруживается при recovery
  хеш-сверкой (негативный тест порчи).
* Все T-W* — процесс-локальные, детерминированные (fault points
  через явные seam-параметры теста, без sleep).

## 7. РЕАЛЬНЫЕ CRASH-ТЕСТЫ (R8; протокол)

* **R8-A process-kill matrix (детерминированная автоматизация):**
  дочерний процесс выполняет flush-цикл с инструментированными
  точками останова (после каждой фазы 1-5 и внутри durable_write_once
  между шагами 3-6); родитель завершает его TerminateProcess в
  точке K, перезапускает recovery и сверяет исход с классификацией
  протокола ACK (документ 5, матрица N-01…N-14). Это покрывает
  ПОТЕРЮ ПРОЦЕССА, но не потерю питания.
* **R8-B real power-loss (обязательный, владельческий):** целевая
  машина + целевой диск; сценарии: отключение питания в каждой фазе
  (5 классов × N повторов ≥ 10), после каждого — cold boot, запуск
  recovery, инвентаризация артефактов, сверка исхода с матрицей.
  Признак приёмки: ни один исход не противоречит классификации;
  ни одно «подтверждённое» состояние не читается с нарушенными
  хешами; ни один BLOCKED-случай не показывает «тихого» fallback.
* **R8-C evidence class:** результаты R8-B — обязательное приложение
  к R8-acceptance; без R8-B никакие durability-формулировки не
  принимаются (BL-5; L-16; §12 Master).

## 8. КРИТЕРИИ НЕПРИНЯТИЯ R2/R8 (stop conditions)

1. Любой тест R8-B, где «подтверждённая» история прочитана с
   нарушенным хешем (тихая порча) — НЕПРИНЯТИЕ и возврат на R2.
2. Любой случай, когда recovery «подтвердил» поколение без успешной
   полной проверки цепочки — НЕПРИНЯТИЕ.
3. Зависимость корректности от недокументированных API (U3-опора).
4. Отсутствие R8-B на целевой конфигурации — durability-заявления
   запрещены; R9 не может быть принят.
5. Расхождение между фактическим поведением и матрицей N-01…N-14
   (документ 5) — обязательное расхождение-отчёт и пересмотр.

## 9. ИСТОЧНИКИ

* [REF-1, первичный] Microsoft Learn: FlushFileBuffers;
  CreateFile (Caching Behavior; флаги FILE_FLAG_WRITE_THROUGH /
  FILE_FLAG_NO_BUFFERING / FILE_FLAG_BACKUP_SEMANTICS);
  MoveFileExA/MoveFileExW (флаги MOVEFILE_REPLACE_EXISTING /
  MOVEFILE_WRITE_THROUGH). URL в §2. Проверены 2026-12-09.
* [REF-2, вторичный, эмпирика] L. Monson, «Atomic File Replacement
  on NTFS Is Not rename + fsync», luth.io, 2026-08 (Go 1.26.5,
  Windows 11 Pro, NTFS SSD): MoveFileEx(REPLACE|WRITE_THROUGH) как
  durable replace; dir-handle flush (error 5 read-only / success
  read-write+BACKUP_SEMANTICS); delete-pending окно и ретраи;
  хвосты WRITE_THROUGH. Использован как инженерный ориентир; все
  нормативные формулировки — только из [REF-1].
* [REF-3] Python docs os.fsync (Windows → _commit); CPython issues
  #90161, bpo-1704547 (os.replace → MoveFileExW REPLACE_EXISTING).
