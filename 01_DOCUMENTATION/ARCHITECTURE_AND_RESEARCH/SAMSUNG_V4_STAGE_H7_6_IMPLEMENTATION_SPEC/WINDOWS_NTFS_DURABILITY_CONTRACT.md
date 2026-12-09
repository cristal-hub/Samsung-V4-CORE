# SAMSUNG V4 CORE — H7.6 — IMPLEMENTATION SPECIFICATION
# WINDOWS_NTFS_DURABILITY_CONTRACT.md — КОНТРАКТ ДОЛГОВЕЧНОСТИ
# ЗАПИСИ ДЛЯ WINDOWS + ЛОКАЛЬНАЯ NTFS (MODE N)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Implementation Specification (документ 3 из 8 + манифест)
**Базовый commit:** `9eee2b1e7c812bb9ff2f7bd690800e1bc826893a`
**Ревизия:** **CORRECTION A** (A-1: write-once примитив без
`MOVEFILE_REPLACE_EXISTING`; A-5: retry/deadline-семантика).
**Дата:** 2026-12-09. **Статус:** ПРОЕКТ СПЕЦИФИКАЦИИ — READY FOR
OWNER RE-AUDIT. Реализация НЕ начинается до явного утверждения
спецификации владельцем.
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
долговечной write-once записи (с точными цитатами первоисточников и
ЯВНЫМ РАЗДЕЛЕНИЕМ гарантий API / свойств ФС / экспериментов);
(б) рекомендуемую реализацию примитива `durable_write_once` для
`durable_persistence/`; (в) ограничения и UNPROVEN-свойства;
(г) retry/deadline-семантику; (д) критерии непринятия R2/R8.

Главный принцип: **Mode N не может ДОКАЗАТЬ долговечность средствами
приложения — он может ГАРАНТИРОВАННО ОБНАРУЖИТЬ её нарушение**.
Каждый артефакт содержит content-хеши; восстановление пересчитывает
их и fail-closed останавливается при любом несоответствии.

## 2. ВЕРИФИЦИРОВАННЫЕ МЕХАНИЗМЫ WINDOWS — ТРИ УРОВНЯ ГАРАНТИЙ

### 2.1 УРОВЕНЬ API — документированные контракты Microsoft (норматив)

Источник: learn.microsoft.com/en-us/windows/win32/api/fileapi/
nf-fileapi-createfilea (проверено 2026-12-09).

* **CREATE_NEW (dwCreationDisposition = 1)** — дословно:
  «Creates a new file, **only if it does not already exist**. If the
  specified file exists, the function fails and the last-error code is
  set to **ERROR_FILE_EXISTS** (80). If the specified file does not
  exist and is a valid path to a writable location, a new file is
  created.» Это ДОКУМЕНТИРОВАННЫЙ атомарный контракт
  «создать-только-если-нет»: ни один путь по CREATE_NEW не может
  создать или заменить существующий объект. Значения
  dwCreationDisposition «cannot be combined».
* Связанное документированное поведение (CreateFile): конфликт
  sharing-режимов → «CreateFile would fail and GetLastError would
  return **ERROR_SHARING_VIOLATION**»; файл, ожидающий удаления:
  «CreateFile on a file that is pending deletion… the function fails…
  returns **ERROR_ACCESS_DENIED**» — обе ошибки могут быть
  ТРАНЗИЕНТНЫМИ при наличии внешних держателей handle (§3.4).
* **FlushFileBuffers** (…nf-fileapi-flushfilebuffers): «Flushes the
  buffers of a specified file and causes all buffered data to be
  written to a file»; «writes all the buffered information for a
  specified file to the device»; требует handle с **GENERIC_WRITE**;
  по замечанию CreateFile: metadata может кэшироваться («the file
  metadata may still be cached, for example, when creating an empty
  file. **To ensure that the metadata is flushed to disk, use the
  FlushFileBuffers function**») — т.е. FlushFileBuffers —
  документированный механизм flush и данных, и metadata файла (включая
  сам факт его создания). Volume-flush требует прав администратора —
  в v1 НЕ используется.
* **FILE_FLAG_WRITE_THROUGH (0x80000000)** — «Write operations will
  not go through any intermediate cache, they will go directly to
  disk»; с системным кэшем — «data is written to the system cache but
  is flushed to disk without delay»; «also causes NTFS to flush any
  metadata changes, such as a time stamp update or a rename operation,
  that result from processing the request». В v1-протоколе §3 —
  ОПЦИОНАЛЬНОЕ усиление, не обязательный элемент (§3.1).
* **MoveFileEx / MOVEFILE_REPLACE_EXISTING (0x1)** (…winbase/
  nf-winbase-movefileexa): «If a file named lpNewFileName exists, the
  function **replaces its contents**…». Страница «Moving and Replacing
  Files» описывает замену ТОЛЬКО в связке с этим флагом. **В v1
  ЗАПРЕЩЁН для всех write-once объектов (Correction A-1)** — §3.6.
* **MOVEFILE_WRITE_THROUGH (0x8)**: «The function does not return
  until the file is actually moved on the disk…». В v1 не используется
  (rename отсутствует в протоколе §3); сохранено для истории ревизии.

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
  эмпирика write-through-хвостов (медианы ~0.52 мс равны; p99-хвосты
  шире), delete-pending окна (>9 с под нагрузкой), dir-handle flush
  (read-only → error 5; read-write+BACKUP_SEMANTICS → success).
  Использован ТОЛЬКО как инженерный ориентир оценки риска; все
  нормативные формулировки — из §2.1.

### 2.4 Python-уровень

* `os.fsync(fd)`: официальная документация (docs.python.org/3/library/
  os.html): «on Windows, the MS _commit() function» — обёртка
  FlushFileBuffers; для буферизованного объекта сначала `f.flush()`,
  затем `os.fsync(f.fileno())`. `flush()` буферизованного файла сам по
  себе — ТОЛЬКО пользовательский буфер, НЕ FlushFileBuffers.
* `os.replace` на Windows: CPython вызывает `MoveFileExW` с
  MOVEFILE_REPLACE_EXISTING (CPython issue #90161, bpo-1704547) —
  поэтому `os.replace` **запрещён** для write-once объектов H7.6
  (§3.5): он может заменить существующий артефакт и не является
  маркером долговечной фиксации.
* Эквивалент CREATE_NEW средствами stdlib: `os.open(path, O_WRONLY |
  O_CREAT | O_EXCL | O_BINARY)` — CPython на Windows маппирует
  O_CREAT+O_EXCL в CREATE_NEW и поднимает `FileExistsError` на
  ERROR_FILE_EXISTS [REF-4: факт исходного кода CPython,
  Modules/posixmodule.c os_open_impl]. Примитив §3 использует прямой
  ctypes-вызов CreateFileW(CREATE_NEW) как НОРМАТИВНЫЙ путь
  (документированный контракт §2.1 без промежуточных слоёв); os.open-
  вариант допускается как эквивалент с той же семантикой отказа.

## 3. РЕКОМЕНДУЕМАЯ РЕАЛИЗАЦИЯ: `durable_write_once` (Correction A-1)

Имя примитива сохранено; внутренний механизм заменён: вместо
«temp + атомарная замена» — «**атомарное долговечное создание** через
CREATE_NEW, перезапись невозможна по построению».

### 3.1 Протокол (порядок обязателен)

```
durable_write_once(directory, filename, payload_bytes):
  1. directory существует и является каталогом; иначе отказ.
  2. ДИАГНОСТИЧЕСКАЯ предпроверка существования target.
     ЯВНО: она НЕ является защитой от гонки — только быстрая
     диагностика. Единственная защита — контракт CREATE_NEW (шаг 3).
  3. fd = CreateFileW(target, GENERIC_WRITE, share=0,
       dwCreationDisposition=CREATE_NEW, …)   # атомарно
     ERROR_FILE_EXISTS → WriteOnceViolationError
       (write-once отказ; включает проигранную гонку двух создателей —
       документированная API-гарантия §2.1, НЕ предпроверка §2);
     ERROR_SHARING_VIOLATION / ERROR_ACCESS_DENIED → §3.4
       (единственные транзиентные ошибки, ограниченный ретрай);
     любой другой код → StorageIOError (fail-closed, БЕЗ ретрая).
  4. write(fd, payload_bytes); f.flush(); os.fsync(fd)
       # FlushFileBuffers: данные + metadata файла (включая факт
       # создания) — документировано §2.1
  5. close(fd)
```

* Опциональное усиление (не обязательное для корректности):
  dwFlagsAndAttributes |= FILE_FLAG_WRITE_THROUGH (§2.1) — данные идут
  мимо промежуточного кэша; НЕ заменяет и не отменяет шаг 4.
* TEMP-ФАЙЛЫ В ПРОТОКОЛЕ ОТСУТСТВУЮТ: никакой путь v1 не создаёт
  `.tmp`-объектов и не выполняет rename (следствия для discovery —
  документ 2 §1.2, Correction A-2).

### 3.2 Crash-window семантика (имя-раньше-содержимого)

CREATE_NEW создаёт целевое имя СРАЗУ, содержимое появляется позже.
Свойство «финальное имя = полный артефакт» из temp+rename-схемы
утрачено; взамен действует правило **верификации по содержимому**:

* Восстановление никогда не доверяет имени файла — только
  пересчитанным content-хешам (гейты N2–N5, документ 2 §7).
* Окна одного durable_write_once:
  * W-α: до шага 3 — артефакта нет; наблюдатель не видит имени.
  * W-β: между шагами 3 и 5 — файл С ФИНАЛЬНЫМ ИМЕНЕМ, возможно
    неполный (partial). Классификация при recovery: имя принадлежит
    подтверждённому диапазону (≤ K, ссылка из acked metadata/ack) →
    хеш-несовпадение → **H76-B-33N → BLOCKED**; имя принадлежит
    неподтверждённому поколению (> K) → часть неподтверждённого хвоста
    → **H76-B-31N → BLOCKED** (документ 2 §8, Correction A-2).
    Содержимое частичного файла НЕВЕРИФИЦИРУЕМО и подтверждением стать
    не может: сегмент — по segment_digest, metadata — по
    metadata_content_sha256, ack — по §3.2.1.
  * W-γ: после шага 5 — полный durable артефакт (шаг 4 вернул успех).

3.2.1 **Частичный ACK (специальный случай W-β).** Канонический
документ — одна строка JSON + `\n`; усечение даёт валидный JSON
только если утрачен исключительно финальный `\n`. Такой ack проходит
parse, но recovery принимает его ТОЛЬКО после полного каскада N2–N6:
цепочка prev, bind metadata (content-hash), все сегменты и все записи
верифицированы. В этом случае подтверждение основано на ФАКТИЧЕСКИ
верифицированном содержимом, а не на факте возврата вызова; ни один
объект, на который он ссылается, не принят без сверки хешей →
«ложной» подтверждённой истории не возникает ни в одном окне. Если
усечение задело хоть один байт содержимого — parse или bind отказывают
(H76-B-33N).

### 3.3 Точная сигнатура WinAPI/Python

```python
CreateFileW ctypes.WINFUNCTYPE(HANDLE, LPCWSTR, DWORD, DWORD,
                               LPVOID, DWORD, DWORD, HANDLE)
  dwDesiredAccess       = GENERIC_WRITE (0x40000000)
  dwShareMode           = 0 (эксклюзивно; однописатель L-19)
  dwCreationDisposition = CREATE_NEW (1)
  dwFlagsAndAttributes  = FILE_ATTRIBUTE_NORMAL (| FILE_FLAG_WRITE_THROUGH
                          опционально)
```
* Эквивалент stdlib: `os.open(target, os.O_WRONLY | os.O_CREAT |
  os.O_EXCL | os.O_BINARY, 0o600)` → `FileExistsError` при
  ERROR_FILE_EXISTS (§2.4, [REF-4]).
* Запрещено в сигнатуре: CREATE_ALWAYS, OPEN_ALWAYS, TRUNCATE_EXISTING,
  запись через OPEN_EXISTING, GENERIC_READ-дескриптор для записи.

### 3.4 Retry/deadline-семантика (Correction A-5)

| Код ошибки CREATE_NEW | Классификация | Действие |
|---|---|---|
| ERROR_FILE_EXISTS (80) | ПОСТОЯННАЯ: write-once нарушение (в т.ч. проигранная гонка) | отказ WriteOnceViolationError, БЕЗ ретрая; конфликт имён — сигнал нарушения инвариантов, не «погодить» |
| ERROR_SHARING_VIOLATION | ТРАНЗИЕНТНАЯ (внешний держатель handle) | ограниченный ретрай, серия A (ниже) |
| ERROR_ACCESS_DENIED (контекст delete-pending/внешних блокировок) | ТРАНЗИЕНТНАЯ | серия A |
| любой другой код | ПОСТОЯННАЯ | StorageIOError, fail-closed, БЕЗ ретрая |

Серия ретраев (строго детерминированная):
1. **Число попыток: максимум 3** (1 начальная + 2 повторных) —
   счётчик попыток, безусловный предел; **бесконечные повторы
   отсутствуют по построению**.
2. **Backoff-расписание: фиксированные константы** {50 ms, 200 ms}
   между попытками (не зависит от измерений и состояния).
3. **Общий deadline серии: 15 с wall-clock**, измеряется ТОЛЬКО
   платформенным адаптером внутри одного вызова durable_write_once;
   исчерпание → отказ StorageIOError. Wall-clock допустим исключительно
   в этом месте: он НЕ попадает в артефакты, НЕ участвует в порядке
   поколений, НЕ участвует в подтверждениях и НЕ служит доказательством
   порядка долговечных записей (B-2: порядок — только
   generation/record_index и фактические возвраты вызовов).
4. Ретраи применимы ТОЛЬКО к шагу 3 (CREATE_NEW). Ошибка записи или
   шага 4 (fsync) — fail-closed немедленно: частичный файл
   классифицируется при recovery (§3.2), а повторная запись в тот же
   target невозможна (CREATE_NEW откажет — ERROR_FILE_EXISTS).

### 3.5 Запрещённые конструкции (негативные требования, Correction A-1)

1. **MOVEFILE_REPLACE_EXISTING для любых write-once объектов H7.6** —
   запрещён во всех путях записи (флаг позволяет заменить содержимое
   существующего файла — §2.1).
2. `os.replace` в путях H7.6 (реализует REPLACE_EXISTING; §2.4).
3. Temp+rename-паттерн для артефактов v1 (создание `.tmp`-объектов и
   rename в целевое имя) — исключён из протокола; §3.6.
4. Любой путь записи, допускающий замену/усечение существующего
   артефакта (CREATE_ALWAYS / TRUNCATE_EXISTING / запись через
   OPEN_EXISTING).
5. `open(...).flush()` без последующего `os.fsync` как маркер
   долговечности.
6. «Эквивалент fsync(directory)» на Windows — не существует в
   публичном API; полагаться запрещено. Dir-handle flush (эмпирика
   [REF-2]) — допустим КАК ИЗБЫТОК, корректность НЕ должна опираться.
7. Файлы данных с FILE_ATTRIBUTE_TEMPORARY; Alternate Data Streams
   для данных H7.6.
8. Использование системного времени для порядка/подтверждения
   (B-2); wall-clock — только deadline-ограничитель §3.4(3).
9. Бесконечные или несчётные повторные попытки любой операции.

### 3.6 Оценённые альтернативы и причины отклонения (Correction A-1)

| Вариант | Решение | Обоснование |
|---|---|---|
| temp + MoveFileEx(REPLACE_EXISTING) | ОТКЛОНЁН | флаг допускает замену содержимого существующего артефакта — прямое нарушение write-once (A-1); также сам по себе не является долговечным маркером |
| temp + MoveFileEx БЕЗ REPLACE (fail-if-exists) | ОТКЛОНЁН | документация MoveFileExA определяет поведение замены только для случая с флагом; явная документированная формулировка отказа при существующем назначении в отсутствие флага на референсной странице отсутствует, а race-семантика проверки существования внутри rename нигде не документирована — требуемая гарантия НЕ подтверждена документированным механизмом (иначе — UNPROVEN + стоп R2 до решения) |
| **CREATE_NEW (CreateFileW / O_CREAT\|O_EXCL)** | **ВЫБРАН** | единственный документированный API-контракт «создать, только если не существует» с явным кодом отказа ERROR_FILE_EXISTS (§2.1, дословная цитата); отсутствие перезаписи — свойство самого вызова, а не предпроверки |
| Прямая запись в CREATE_NEW без fsync | ОТКЛОНЁН | metadata/данные могут кэшироваться; FlushFileBuffers обязателен (шаг 4) |

## 4. ТРЕБОВАНИЯ К СРЕДЕ ХРАНЕНИЯ (проверка при init)

* Файловая система тома хранилища — **NTFS** (FAT32/exFAT отвергнуты:
  нет journaling-семантик, требуемых контрактом); проверка при
  init_storage через GetVolumeInformation (R2-тест).
* Один локальный том; сетевые диски, USB-removable, RAM-диски — вне
  v1-доказательств; BitLocker/сжатые каталоги — U5.
* Длина путей артефактов < MAX_PATH (260); `\\?\` не используется.
* Имена артефактов фиксированного формата — исключают case-коллизии
  NTFS и 8.3-конфликты. Каталог `incidents/` подчиняется тем же
  правилам (документ 5 §9.1, Correction A-3).

## 5. UNPROVEN-СВОЙСТВА (явный реестр; не заявлять доказанными)

| ID | Свойство | Статус | Следствие для дизайна |
|---|---|---|---|
| U1 | Hardware disk cache отрабатывает flush-запросы ОС | UNPROVEN (Microsoft: «Not all hard disk hardware supports this») | recovery не доверяет «успеху», всегда пересчитывает хеши; R8-B обязателен |
| U2 | Окно W-β (между CREATE_NEW и завершением FlushFileBuffers) при РЕАЛЬНОМ отключении питания: какие байты/имя выживают | UNPROVEN до R8-B | выживший частичный/полный артефакт классифицируется по содержимому (§3.2); ложного подтверждения неверного содержимого нет по построению |
| U3 | FlushFileBuffers на каталоге — недокументировано для каталогов | UNPROVEN / недокументировано | запрещено опираться для корректности; избыточно-допустимо |
| U4 | $LogFile/NTFS self-healing сохраняет metadata при hard crash | UNPROVEN средствами H7.6 | хеш-верификация всех артефактов обязательна (N2–N5) |
| U5 | Поведение на BitLocker/сжатых/зашифрованных каталогах, SSD с нестабильным write cache, нестандартные секторы | UNPROVEN | environment_attestation — декларация (зеркало L-10); R8-B на целевой конфигурации |
| U6 | Отсутствие вмешательства третьих процессов в диапазоне между фазами | UNPROVEN | однописатель + §3.4; внешняя подмена обнаруживается хешами → BLOCKED |
| U7 | Долговечность при отказе самого устройства (bad blocks, SMART) | UNPROVEN | вне средств приложения; компенсация — владельческие BK-копии (BL-6) |
| U8 | Эксклюзивность CREATE_NEW при одновременных создателях вне локальной NTFS | n/a для v1 | v1 ограничен локальной NTFS (OD-H76-8); вне v1 не заявляется |

## 6. ДЕТЕРМИНИРОВАННЫЕ ТЕСТЫ (R2; проверки без sleep-зависимостей)

* **T-W1 happy path:** durable_write_once создаёт артефакт; повторный
  вызов с тем же именем → WriteOnceViolationError (ERROR_FILE_EXISTS
  по документированному контракту CREATE_NEW, НЕ по предпроверке).
* **T-W2 отказ fsync (шаг 4):** инъекция ошибки → исключение; остаётся
  частичный файл с финальным именем (W-β); recovery-связка: имя > K →
  хвост H76-B-31N; имя ≤ K → H76-B-33N; повторный вызов того же имени →
  WriteOnceViolationError (ничем не перезаписывается).
* **T-W3 race двух создателей:** два одновременных
  durable_write_once одного имени → ровно один успех, второй →
  WriteOnceViolationError (документированный контракт CREATE_NEW;
  проверяется на реальном API, не на предпроверке).
* **T-W4 retry-серия (A-5):** инъекция ERROR_SHARING_VIOLATION на
  первых k<2 CREATE-попытках → успех; k≥2 → fail-closed
  StorageIOError; счётчик попыток ≤ 3; ERROR_ACCESS_DENIED → та же
  серия; обычный IO-код → отказ немедленно без ретрая;
  ERROR_FILE_EXISTS → отказ без ретрая; deadline-инъекция
  (адаптерное время) → отказ при исчерпании; backoff-константы
  соблюдены.
* **T-W5 недоступность CREATE_NEW/O_EXCL-пути:** полный отказ
  примитива (никакого fallback на os.replace/temp-rename) —
  негативный тест.
* **T-W6 не-NTFS том:** эмуляция GetVolumeInformation ≠ NTFS → отказ
  init_storage.
* **T-W7 внешняя подмена содержимого существующего артефакта:**
  обнаруживается recovery хеш-сверкой → BLOCKED (write-once после
  создания защищается верификацией содержимого, не API).
* **T-W8 wall-clock-изоляция (A-5):** после серии с ретраями/дедлайном
  в артефактах нет time-полей; порядок/подтверждения не изменились
  (grep-контроль + schema-контроль).
* Все T-W* — процесс-локальные, детерминированные (fault points через
  явные seam-параметры теста); проверки по счётчикам попыток, НЕ по
  sleep-времени.

## 7. РЕАЛЬНЫЕ CRASH-ТЕСТЫ (R8) — КЛАССЫ СВИДЕТЕЛЬСТВ

* **R8-A process-kill matrix:** дочерний процесс выполняет flush-цикл
  с инструментированными точками останова (после каждой фазы 1–5 и
  внутри durable_write_once между шагами 3–5); родитель завершает его
  TerminateProcess в точке K, перезапускает recovery и сверяет исход с
  N-01…N-17. **Явно (Correction A-1): успех R8-A — свидетельство о
  потере ПРОЦЕССА (OS-кэш выживает); он НЕ доказывает защиту от потери
  питания и НЕ может предъявляться как durability-доказательство.**
* **R8-B real power-loss (обязательный, владельческий):** целевая
  машина + целевой диск; отключение питания в каждом окне W-α/W-β/W-γ
  каждой фазы (классы × ≥10 повторов); после каждого — cold boot,
  recovery, инвентаризация, сверка исхода с матрицей. **ТОЛЬКО R8-B
  даёт durability-доказательства.** Признак приёмки: ни один исход не
  противоречит классификации; ни одно «подтверждённое» состояние не
  читается с нарушенными хешами; ни один BLOCKED-случай не показывает
  «тихого» fallback.
* **R8-C evidence class:** результаты R8-B — обязательное приложение
  к R8-acceptance; без R8-B никакие durability-формулировки не
  принимаются (BL-5; L-16; документ 1 §12).

## 8. КРИТЕРИИ НЕПРИНЯТИЯ R2/R8 (stop conditions)

1. Любой тест R8-B, где «подтверждённая» история прочитана с
   нарушенным хешем (тихая порча) — НЕПРИНЯТИЕ и возврат на R2.
2. Любой случай, когда recovery «подтвердил» поколение без полной
   проверки цепочки и bind-хешей — НЕПРИНЯТИЕ.
3. Обнаружение MOVEFILE_REPLACE_EXISTING / os.replace / temp+rename в
   любом пути записи write-once объектов — НЕПРИНЯТИЕ (Correction A-1).
4. Зависимость корректности от недокументированных API (U3-опора) или
   от свойств ФС вместо контракта CREATE_NEW.
5. Отсутствие R8-B на целевой конфигурации — durability-заявления
   запрещены; R9 не может быть принят.
6. Расхождение фактических исходов с матрицей N-01…N-17 (документ 5) —
   обязательный расхождение-отчёт и пересмотр.

## 9. ИСТОЧНИКИ

* [REF-1, первичный] Microsoft Learn: CreateFile (dwCreationDisposition
  CREATE_NEW; Caching Behavior; FILE_FLAG_WRITE_THROUGH /
  NO_BUFFERING / BACKUP_SEMANTICS; delete-pending поведение);
  FlushFileBuffers; MoveFileExA/MoveFileExW; «Moving and Replacing
  Files». URL в §2. Проверены 2026-12-09. Нормативные формулировки —
  только дословные цитаты §2.1.
* [REF-2, вторичный, эмпирика] L. Monson, luth.io, 2026-08 — §2.3;
  ненормативный.
* [REF-3] Python docs os.fsync (Windows → _commit); CPython issues
  #90161, bpo-1704547 (os.replace → MoveFileExW REPLACE_EXISTING).
* [REF-4] CPython Modules/posixmodule.c (os_open_impl): маппинг
  O_CREAT|O_EXCL → CREATE_NEW, FileExistsError на ERROR_FILE_EXISTS;
  факт исходного кода CPython. Корректность примитива не зависит от
  деталей маппинга: нормативный путь — прямой ctypes CreateFileW
  (§2.4).
