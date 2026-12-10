# SAMSUNG V4 CORE — H7.6 / R4 — ЗАДАЧА 0B — КОРРЕКЦИЯ СОГЛАСОВАННОСТИ
# ПЛАНА РЕАЛИЗАЦИИ (PRE-FLIGHT VALIDATION до фазы 1; решения владельца
# Q1–Q4 и коррекции 2.1–2.5 ТЗ 0A сохранены)
# R4_IMPLEMENTATION_PLAN.md — Flush-координатор Mode N (цикл + ACK-протокол)

**Проект:** SAMSUNG V4 CORE — H7.6
**Стадия:** R4 (Task 0B — коррекция согласованности плана ДО
кодирования; реализация НЕ начата)
**История документа:** базовая версия — Task 0 (2026-12-10, commit
базы e8ad900); ревизия Task 0A (2026-12-10, Europe/Moscow): применены
РЕШЁННЫЕ владельцем вопросы Q1–Q4 (окончательные, дополнительного
подтверждения не требуют) и обязательные коррекции 2.1–2.5 ТЗ 0A;
настоящая ревизия — Task 0B (2026-12-10, Europe/Moscow, база d06e6ed):
PRE-FLIGHT VALIDATION — единый блок обязательных проверок координатора
до фазы 1 (решение владельца ТЗ 0B); устранена несогласованность
§8.2 / §9 / §10-9 (первая проверка порядка EJ «после записи PJ»).
**Дата:** 2026-12-10 (Europe/Moscow)
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.
**Статус документа:** ПЛАН (корректированная ревизия). Единственный
файл, изменённый настоящей задачей:
`verification/h7_6_r4/R4_IMPLEMENTATION_PLAN.md`. Производственный
код R4, тесты реализации и любые иные изменения НЕ создавались;
существующие файлы НЕ изменялись. `commit/push/PR/merge` не
выполнялись. Начало реализации R4 — ТОЛЬКО после отдельного
аудита исправленного плана и явного разрешения владельца
(L-20; док. 6 §0; ратификация §4).

---

## 1. ФАКТИЧЕСКИЙ BASELINE

### 1.1 HEAD-состояние

| Объект | Значение | Проверка |
|---|---|---|
| База, ожидаемая ТЗ R4 (после Correction R3-C) | `50c52878e36ff058acea9e2977423d817fa1c459` | существует в `origin/main`; «Add files via upload» — загрузка R3-C владельцем |
| Фактический HEAD `origin/main` на момент базовой ревизии (Task 0) | `6af94335cc15729825894c3a895cc43609ae63ed` | `git ls-remote` 2026-12-10; клон `cristal-hub/Samsung-V4-CORE` (blobless, только чтение) |
| Дельта `50c5287 → 6af9433` | РОВНО один файл: `D R3_C_CORRECTION_AUDIT_REPORT.md` (корень репозитория) | `git diff --name-status 50c5287 6af9433` |
| Дельта `317aa16 → 50c5287` | РОВНО 9 файлов = поставка R3-C (6 изменённых production/тестов + 3 новых, включая дубликат отчёта в корне, удалённый затем в HEAD) | `git diff --name-status 317aa16 50c5287` |
| **База ревизии Task 0A (указана владельцем в ТЗ 0A)** | **`e8ad900e075719e5b8e4af9ae90ebc3d7933e319`** | `git ls-remote` + `git fetch` 2026-12-10 (клон `/tmp/r4_baseline`, вне репозитория, только чтение) |
| Дельта `6af9433 → e8ad900` (net) | РОВНО один файл: `A verification/h7_6_r4/R4_IMPLEMENTATION_PLAN.md` — добавление настоящего плана (история: cf544c5 upload, 7a8619a delete, e8ad900 upload на штатное место) | `git diff --name-status 6af9433 e8ad900`; `git log --oneline 6af9433..e8ad900` |
| Идентичность базы Task 0A | план в дереве `e8ad900` побайтово идентичен базовой ревизии Task 0; production-код R2/R3 в дереве `e8ad900` побайтово идентичен рабочей копии исполнителя (sha256 сверён: discovery/format_manifest/initialize/root/durable_write_once/errors) | `sha256sum`; `git show e8ad900:verification/h7_6_r4/R4_IMPLEMENTATION_PLAN.md` |
| **База ревизии Task 0B (указана владельцем в ТЗ 0B)** | **`d06e6ed5469695e8671a01fd6ebf85f14182e58e`** | `git fetch origin main` 2026-12-10; `d06e6ed` = фактический HEAD `origin/main` («Add files via upload» — загрузка владельцем ревизии Task 0A настоящего плана) |
| Дельта `e8ad900 → d06e6ed` | РОВНО один файл: `M verification/h7_6_r4/R4_IMPLEMENTATION_PLAN.md`; production-код, тесты, нормативные документы НЕ изменялись | `git diff --name-status e8ad900 d06e6ed`; регрессия R2/R3 на базе `d06e6ed`: 356 passed, 18 skipped (§1.3) |

**Разрешение отклонения HEAD (п. 1 ТЗ: «зафиксировать фактический SHA
и продолжить только при отсутствии конфликтующих изменений»):**
фактический HEAD отличается от ожидаемой базы ТОЛЬКО удалением
случайного дубликата отчёта в корне репозитория; production-код,
тесты, документы и манифесты между `50c5287` и `6af9433` НЕ
изменялись → **конфликтующих изменений НЕТ, план строится на
фактическом HEAD `6af9433`** (далее — «база R4»). Отчёт
`R3_C_CORRECTION_AUDIT_REPORT.md` сохранён в штатном месте
`verification/h7_6_r3/R3_C_CORRECTION_AUDIT_REPORT.md` и прочитан
оттуда; в корне репозитория его дубль на базе R4 отсутствует.

### 1.2 Проверки, требуемые п. 1 ТЗ

| Проверка | Результат |
|---|---|
| R3-C присутствует | ДА: `format_manifest.py`: `FLUSH_ORDER = ("POSITION_JOURNAL", "EXECUTION_JOURNAL", "AUDIT_JOURNAL")`; `JOURNAL_IDS` не менялся; `ACKS_DIRNAME`/`INCIDENTS_DIRNAME`; `STORAGE_LAYOUT_DIRECTORIES` включает `(acks,)` между metadata и snapshots; `ROOT_ALLOWED_ENTRIES` включает `acks` и `incidents`; тест `verification/h7_6_r3/test_r3c_normative_alignment.py` присутствует |
| `durable_persistence/flush/` свободен | ДА: `git ls-tree HEAD durable_persistence/` = `{__init__.py, platform/, storage/}` — каталога `flush/` НЕ существует, посторонней реализации R4 нет |
| Фиксация Git | клон в `/tmp/r4_baseline` (вне репозитория); рабочая копия исполнителя побайтово идентична дереву `6af9433` (`diff -r --exclude=.git` — пусто); репозиторий НЕ изменялся |
| Манифесты нормативных документов | Stage 0 `SHA256_MANIFEST.txt` — OK; Implementation Spec `SHA256_MANIFEST.txt` — OK; Owner Ratification `SHA256_MANIFEST.txt` — OK; корневой `SHA256_MANIFEST.txt` — OK (`sha256sum -c`, exit 0) |

### 1.3 Тестовая база на момент плана

`python -m pytest verification/h7_6_r3 verification/h7_6_r2 -q`
на базе R4 (Linux, Python 3.12): **356 passed, 18 skipped** (18 —
`REAL_WINDOWS_ONLY`, реальный kernel32/GetVolumeInformation только на
Windows; Linux их НЕ заменяет — см. §10 группа 24). Windows-only
приёмка остаётся обязательством владельца и планом НЕ заявляется
выполненной. Коррекция 0A не затрагивает тестовую базу: план не
создаёт тестов реализации; прогон на базе `e8ad900` даёт тот же
результат (производственные файлы между `6af9433` и `e8ad900`
не изменялись — §1.1). Коррекция 0B тестовую базу также не затрагивает:
производственные файлы между `e8ad900` и `d06e6ed` не изменялись
(§1.1); на базе `d06e6ed` прогнано при коррекции 0B: 356 passed,
18 skipped.

---

## 2. НОРМАТИВНЫЕ ИСТОЧНИКИ И ПРИМЕНЁННЫЕ РАЗДЕЛЫ

Прочитаны целиком либо по всем применимым разделам; манифесты
проверены (§1.2). Отчёты GLM НЕ заменяют первичные источники — все
решения ниже снабжены ссылками на них.

| Источник | Применённые разделы | Для чего использованы в плане |
|---|---|---|
| **Stage 0** `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_6_PERSISTENCE/` | `STORAGE_DESIGN.md` §3.1 (раскладка, правила однократного создания каталогов), §3.2 (формат сегмента — базовые 15 полей Stage 0; в Mode N v1 применяется в сужении Q3 — 14 полей, без `storage_created_at_utc`, см. §6.1 плана; verbatim; сквозная нумерация; digest-композиции), §3.3 (цикл, CP, секвенционное правило), §3.4 (verify-then-commit), §3.5–3.6 (metadata/ACK как классы артефактов), §7.1 (discovery); `JOURNAL_OWNERSHIP_AND_DATA_MODEL.md` §2 (8-полевая огибающая записи), §8 (CP-определение, snapshot-основа), §5 (формы Stage 0 — вытеснены док. 2 для Mode N, см. §6.4 настоящего плана); `SCHEMA_VERSIONING_AND_MIGRATION.md` §1 (версии схем: segment/meta/ack = 1); `SECURITY_AND_SAFETY_BOUNDARIES.md` §1–§8; `CRASH_CONSISTENCY_MATRIX.md` §5–§6 (хвостовые состояния, окна) | сегментная схема, verbatim-принцип, CP, запреты |
| **Документ 1** `H7_6_IMPLEMENTATION_SPEC_MASTER.md` | §1–§5 (назначение, архитектура Mode N, компоненты, поток записи), §10 (L-1…L-22), §11.5 (RAT-1…RAT-8), §13 | границы R4, запреты, L-ограничения |
| **Документ 2** `MODE_N_ACK_AND_METADATA_PROTOCOL.md` | §1 (каталоги Mode N), §1.2 (закрытый перечень имён, temp-правила), §2 (metadata schema v1), §3 (ACK schema v1), §4 (правила поколений; OD-NEW-1), §5 (ацикличность), §6 (порядок цикла; пустые дельты; нулевая граница), §7 (гейты N0–N7 — контекст R5), §8 (N-01…N-17 — контекст R5), §9 (запреты, 11 пунктов), §10 (отличия от Stage 0) | ЯДРО плана: схемы, имена, фазы, VERIFY-0, цепочки |
| **Документ 3** `WINDOWS_NTFS_DURABILITY_CONTRACT.md` | §3.1 (нормативная последовательность write-once), §3.2/§3.2.1 (окно W-β, частичный ACK), §3.3 (точная WinAPI-сигнатура), §3.4 (retry/deadline), §5 (U1…U9) | контракт записи всех артефактов R4 |
| **Документ 4** `H7_6_API_AND_DATA_CONTRACTS.md` | §0 (правила контрактов), §2 (SegmentStore/MetadataStore/AckStore), §3 (FlushCoordinator, JournalSources), §6 (закрытая модель ошибок — закрытый перечень 13 позиций, вкл. `AckStateUnprovableError`/H76-B-31N), §10 (11 инвариантов) | публичные API R4, модель ошибок |
| **Документ 5** `H7_6_FAILURE_AND_RECOVERY_SPEC.md` | §8 (glue-точки вызова, C-4), §9 (runbooks — контекст, вне R4) | каденс, граница «R4 не делает recovery» |
| **Документ 6** `H7_6_IMPLEMENTATION_ROADMAP_R1_R9.md` | §0 (правила этапов, разрешённые/запрещённые файлы), §R4 (scope/acceptance/negative/fail-closed/stop), таблица стоп-условий | границы и приёмка R4 |
| **Документ 7** `H7_6_ACCEPTANCE_AND_TEST_MATRIX.md` | A-01…A-08, M-01…M-06, W-*, RT-01/RT-02, S-01…S-08, T-01…T-03 (строки, закреплённые за R4: A-01, A-03, M-04, RT-01, RT-02, S-02, S-07; доли A-02 с R5) | привязка тестов R4 к 57 требованиям |
| **Документ 8** `H7_6_OPEN_DECISIONS_AND_IMPLEMENTATION_RISKS.md` | §3 (OD-NEW-1…5 — РЕШЕНЫ), §4 (TR-1…TR-8), §5 (U1…U9), §6 | нумерация поколений, примитив, риски |
| **Документ 9** `H7_6_OWNER_RATIFICATION_IMPL_SPEC_2026-12-09.md` | ратификация ACCEPTED WITH LIMITATIONS; OD-NEW-1…5 | статусное основание |
| **Owner Ratification package** | `H7_6_OWNER_DECISION_RECORD_2026-12-09.md` §B (B-1…B-6), §C (C-1…C-11); Limitations; Decision Register | B-1 (порядок фаз Mode N), B-2 (EJ-порядок, verbatim), B-6 (вариант A), C-4 (каденс), C-5 (запрет авто-удаления), C-9 (init) |
| **R4_NORMATIVE_RECONCILIATION_REPORT.md** | §3 (scope R4), §6 находки F-1…F-6 | происхождение решений владельца D1–D4 |
| **Аудиты R3/R3-B/R3-C** | `R3_AUDIT_REPORT.md`, `R3-B_CORRECTION_AUDIT_REPORT.md`, `verification/h7_6_r3/R3_C_CORRECTION_AUDIT_REPORT.md` | фактическая поверхность R3, гарантии init/discovery |
| **Фактический код R2** | `durable_persistence/platform/*` | сигнатура `durable_write_once`, ошибки, retry |
| **Фактический код R3** | `durable_persistence/storage/*` | `StorageRoot.from_path`, `discover_storage`, `DiscoveredStorage.manifest`, `init_storage`, паспорт §3.4 v1 |
| **Публичный код слоёв** | `virtual_execution/journal.py`, `virtual_position/journal.py`, `audit_ledger/journal.py`, `audit_ledger/reconcile.py`, `validators/*` (H2) | read-only источники, digest-композиции, канонизация |

**Решения владельца D1–D4 (ТЗ R4) приняты как исходные
архитектурные ограничения** и применены в §5–§8; каждое прослежено к
закрытию соответствующей находки: D1→F-1, D2→F-2, D3→F-3, D4→F-4.

**Решения владельца Q1–Q4 (ТЗ 0A, 2026-12-10) — ОКОНЧАТЕЛЬНЫЕ,**
закрывают открытые вопросы Q-1–Q-4 базовой ревизии и применены в
§4.2, §5.1, §6.1, §6.5, §6.6, §8.1, §8.4, §8.5, §9, §10, §15:
Q1 (семантика `<n>` = 0001 + сквозной `journal_local_generation`),
Q2 (точная форма нулевой границы), Q3 (`storage_created_at_utc`
полностью отсутствует в segment v1 Mode N), Q4 (полностью пустой
suffix → стандартный `ValueError` до фазы 1). Плюс обязательные
коррекции 2.1–2.5 ТЗ 0A: 2.1 (критерий детерминизма теста §10-5),
2.2 (fail-closed предусловие хвоста неподтверждённого поколения +
различение «в процессе»/«после рестарта», §8.1/§8.4/§9), 2.3 (полные
примеры JSON §6.2/§6.3), 2.4 (точный перечень каталогов §5.1),
2.5 (сверка закрытой модели ошибок §9 — без новых публичных
исключений и H76-кодов).

**Решение владельца ТЗ 0B (2026-12-10) — PRE-FLIGHT VALIDATION:**
единый блок обязательных проверок координатора ДО фазы 1 в фиксированном
порядке (§8.1 п.1–8): 1) непустой объединённый suffix (Q4); 2)
отсутствие незавершённого in-process цикла; 3) отсутствие
неподтверждённого хвоста на диске; 4) фиксация единого неизменяемого
snapshot всех трёх suffix; 5) контрактная форма всех записей PJ/EJ/AJ;
6) исходный порядок и смежность record_index во всех трёх suffix;
7) согласованность границ suffix с последними подтверждёнными
границами; 8) только после успешного прохождения всех проверок —
фаза 1. Обязательная проверка ВСЕХ трёх suffix выполняется ДО ЛЮБОЙ
записи; в фазах 1–3 новых обязательных проверок входа НЕТ
(SegmentStore — только defense-in-depth повторная проверка локальных
инвариантов). Никакая сортировка, фильтрация или переупорядочивание
записей не допускаются. Отказ любой pre-flight проверки:
`SegmentOrderError` или соответствующая существующая ошибка контракта;
ни один сегмент/metadata/ACK не записан; generation не увеличивается;
in-process состояние незавершённого цикла НЕ устанавливается;
повторный вызов после исправления входных данных разрешён.
`UnfinishedCycleError` — ТОЛЬКО если запись цикла уже началась и затем
произошёл отказ. Применено в §3.2, §3.3, §4.2, §8.1, §8.2, §8.4, §9,
§10 (группы 9, 16, 17, 18).

---

## 3. АРХИТЕКТУРА КОМПОНЕНТОВ (пакет `durable_persistence/flush/`)

### 3.1 Состав пакета (файлы будущей реализации)

```
durable_persistence/flush/
├── __init__.py               # экспорт публичной поверхности R4; без side-effects
├── serialization.py          # каноническая сериализация R4 (компонент 6 ТЗ):
│                             #   canonical_bytes(doc), parse_canonical_bytes(),
│                             #   строгий JSON-парсер без дублей ключей
├── errors.py                 # типизированные ошибки R4 (расширение закрытой
│                             #   модели док. 4 §6; только ДОБАВЛЕНИЕ классов,
│                             #   наследующих PersistenceError; §9 плана)
├── boundaries.py             # confirmed-boundary модель: чтение головы ACK-
│                             #   цепочки, нулевая граница, carry-forward
├── journal_sources.py        # JournalSources — read-only адаптеры трёх
│                             #   журналов (компонент 7 ТЗ)
├── segment_store.py          # SegmentStore (фазы 1–3)
├── metadata_store.py         # MetadataStore (фаза 4)
├── ack_store.py              # AckStore + VERIFY-0 (фаза 5a) и запись ACK (5b)
├── coordinator.py            # FlushCoordinator (оркестрация, L-19)
└── verify0.py                # VERIFY-0: перечитывание артефактов фаз 1–4
                              #   с диска, сверка хешей/boundary/связей
```

Новых корневых пакетов нет; никаких файлов вне `durable_persistence/
flush/**` и `verification/h7_6_r4/**` (док. 6 §0; §12 плана).

### 3.2 Поток данных цикла (соответствует док. 1 §3 с уточнением D2)

```
                 suffix_pj / suffix_ej / suffix_aj (verbatim Mappings)
                                │
        ┌───────────────────────▼────────────────────────┐
        │ FlushCoordinator.flush(...)                    │
        │  PRE-FLIGHT VALIDATION §8.1 п.1–8 (0B):        │
        │  непустота → нет незаверш. цикла → нет хвоста  │
        │  → snapshot → форма → порядок/смежность →      │
        │  границы; G = last_durable_ack + 1             │
        │  (док. 2 §4; OD-NEW-1); CP/C-4                 │
        └───┬──────────┬──────────┬──────────┬───────────┘
            ▼          ▼          ▼          ▼
      Фаза 1 PJ   Фаза 2 EJ  Фаза 3 AJ  Фаза 4 METADATA
      SegmentStore (единый  SegmentStore MetadataStore
      (0/1 сегмент) сегмент,  (0/1 сегмент) (всегда)
            │      исходный   │           │
            │      порядок)    │           │
            └──────────┴───────┴───────────┘
                                ▼
                  Фаза 5a VERIFY-0 (перечитывание с диска:
                  штампы, segment_digest, boundary, связи
                  prev_*; отказ → VerifyFailedError)
                                ▼
                  Фаза 5b AckStore.commit_ack → durable_write_once
                  (успешный возврат 5b = ЕДИНСТВЕННАЯ точка
                  подтверждения; до него успех НЕ заявляется)
```

### 3.3 Ответственность компонентов

| Компонент | Ответственность | Явно НЕ делает |
|---|---|---|
| **SegmentStore** | сборка сегментного документа по Stage 0 §3.2 в Mode N-сужении Q3 (14 полей — без `storage_created_at_utc`; §6.1), verbatim-записи, defense-in-depth повторная проверка локальных инвариантов входа (не сортирует, не фильтрует; ОБЯЗАТЕЛЬНАЯ проверка формы/порядка/границ ВСЕХ suffix — pre-flight координатора §8.1 п.5–7, до первой записи; 0B), `segment_digest`/`prev_segment_digest` от фактических файлов, запись РОВНО ОДНОГО сегмента журнала через `durable_write_once` | не создаёт каталогов; не пишет в слои; не интерпретирует payload; не создаёт сегмент при пустой дельте; не добавляет time-полей (Q3; док. 2 §9 п.2) |
| **MetadataStore** | сборка `metadata-<G>.json` по док. 2 §2 (перечень СЕГМЕНТОВ ЦИКЛА G, boundary per-journal, `prev_metadata_sha256` по фактическому файлу G−1), запись write-once | не является подтверждением; не содержит ссылок на ACK; не делает cumulative-перечень всех прошлых сегментов (Mode N: только цикл G — док. 2 §6 фаза 4) |
| **AckStore** | сборка `ack-<G>.json` строго по док. 2 §3; `ack_index == flush_generation == G`; `prev_ack_sha256`; запись через R2; `read_head` для определения G | не пишет ACK до успешного VERIFY-0; не ретраит; не удаляет |
| **VERIFY-0 (`verify0.py`)** | перечитывает С ДИСКА все артефакты фаз 1–4 поколения G; `verify_document_stamp` сегментов; пересчёт `segment_digest` по составу digest() источника; сверка boundary-цифр metadata ↔ фактическим сегментам ↔ будущему ACK; разрешение связей поколений (`prev_metadata_sha256`, `prev_segment_digest`, `prev_ack_sha256`); детекция подмены ЛЮБОГО артефакта до ACK | не выполняет cross-layer якорные гейты (EXG-3, RESET-тройки — это N6/R7); не выполняет гейты N0–N7 (R5); не лечит/не удаляет обнаруженное — только отказ |
| **FlushCoordinator** | единственный писатель (L-19); PRE-FLIGHT VALIDATION — единый блок обязательных проверок ДО фазы 1 в фиксированном порядке §8.1 п.1–8 (0B): непустой suffix → `ValueError`, отсутствие незавершённого цикла, отсутствие хвоста неподтверждённого поколения на диске, фиксация snapshot, контрактная форма/порядок/смежность/границы ВСЕХ трёх suffix — всё до первой записи; порядок фаз строго §6 док. 2; in-process состояние «незавершённый цикл» ставится ТОЛЬКО при отказе после начала записи (pre-flight отказы флаг НЕ ставят — 0B); `UnfinishedCycleError` на повторный flush в том же экземпляре/процессе; возврат `FlushResult` только после успеха 5b | не решает каденс (C-4 — glue, док. 5 §8); не делает recovery и recovery-классификацию хвоста (R5) — хвост после рестарта обнаруживается pre-flight проверкой и даёт fail-closed отказ (§8.4); не конвейеризует |
| **JournalSources** | read-only обёртки публичных API трёх журналов (`all_records()`); вычисление suffix-дельты от confirmed-boundary (`records_after(boundary)`, исходный порядок); verbatim-передача записей координатору (контрактная форма/порядок/границы проверяются PRE-FLIGHT координатора — §8.1 п.5–7; 0B) | ЛЮБАЯ запись в слои; приватная инъекция; сортировка/фильтрация/переинтерпретация; персистентность watermark (L-5) |
| **serialization** | `canonical_json` + `\n` + UTF-8; строгий парсер (запрет дублей ключей, NaN/Infinity); повторное использование принятого H2 | не изобретает новую канонизацию |
| **boundaries** | модель confirmed-boundary: нулевая граница G=1, carry-forward при пустой дельте, значения для metadata/ACK | не валидирует цепочку глубже головы (R5) |
| **errors** | классы ошибок R4 | не изменяет `platform/errors.py`, `storage/errors.py` |

### 3.4 Ключевые архитектурные решения (с основаниями)

1. **Однописатель (L-19, S-02):** экземпляр `FlushCoordinator` —
   единственный писатель хранилища; конкурентный доступ вне v1;
   методы не реентерабельны; тест-документация фиксирует отказ
   конкурентного использования.
2. **Определение поколения G:** при КАЖДОМ цикле — из фактического
   состояния `acks/` (детерминированные имена): G = (максимальный
   существующий ack) + 1; пусто → G = 1 (док. 2 §4: «следующее
   поколение = last durable ack + 1»; OD-NEW-1 ACCEPT). Имена
   `ack-<G>.json` вне закрытого шаблона/не-каталог `acks/` →
   fail-closed `UnknownArtifactError` (закрытый перечень док. 2 §1.2).
3. **Prev-связи по фактическим файлам:** `prev_metadata_sha256` и
   `prev_ack_sha256` вычисляются из фактических файлов G−1 (док. 4 §2:
   «по фактическому файлу»; отсутствие при G>1 → `ChainCorruptionError`).
   Полную непрерывность цепочки 1..K проверяет R5 (гейт N2); R4
   гарантирует корректность СВОЕЙ записи и разрешение головы.
4. **VERIFY-0 — только нормативный объём док. 2 §6 5a** (байты/хеши/
   boundary/связи поколений/детекция подмены). Якорные cross-layer
   проверки (EXG-3, fill-пары, RESET) — НЕ входят: док. 2 относит их к
   N6 (R7), Stage 0 §3.4(в) — к режиму F с WITNESS_PREPARE; объём 5a
   в док. 2 §6 и ТЗ R4 §5 совпадает.
5. **Отсутствие `storage_created_at_utc` в сегменте (Q3, РЕШЕНО
   владельцем):** сегмент v1 Mode N НЕ содержит поле
   `storage_created_at_utc` — применяется более специальная схема
   Mode N (док. 2 §9 п.2: «никаких time-полей в любом артефакте»),
   которая вытесняет общую схему Stage 0 §3.2 в этой части (специальный
   протокол устанавливает более узкое ограничение). Поле НЕ копируется
   из паспорта; другие time-поля НЕ добавляются. Сегмент v1 Mode N =
   14 полей (§6.1). `storage_created_at_utc` остаётся ТОЛЬКО в паспорте
   R3 (семиполевая схема v1 — факт. код `format_manifest.py`,
   `_REQUIRED_KEYS`; D3 — паспорт не меняется). Никакое API R4 не
   принимает и не возвращает системное время (док. 4 §0.3; B-2).
6. **Запрет каталогов runtime-кодом:** все каталоги созданы init R3-C;
   R4 каталоги НЕ создаёт (Stage 0 §3.1 «runtime-код H7.6 каталогов
   не создаёт»; `durable_write_once` шаг 0 требует существования
   каталога — выполнение гарантировано раскладкой R3-C, §5.2).

---

## 4. ТОЧНЫЕ ПУБЛИЧНЫЕ API И СИГНАТУРЫ (адаптация D4 док. 4 §1–§3)

**D4 (владелец):** R4 использует фактическую поверхность R3 КАК ЕСТЬ:
`StorageRoot.from_path(...)`, `discover_storage(...)`,
`DiscoveredStorage.manifest`, `init_storage(...)` (только существующая
операция явной инициализации, НЕ вызывается R4 автоматически). Формы
док. 4 §1 (`open_storage`, `profile`, `format_document`) НЕ создаются;
адаптация — только внутри `durable_persistence/flush/`.

### 4.1 Используемая поверхность R3 (без изменений; фактические сигнатуры)

```python
# durable_persistence/storage/root.py
StorageRoot.from_path(directory: str, *, api=None) -> StorageRoot
#   хранит: .path, .volume_root, .file_system (иммутабельная модель R3)

# durable_persistence/storage/discovery.py
discover_storage(directory: str, *, api=None) -> DiscoveredStorage
#   DiscoveredStorage: .storage_root, .schema_version,
#   .storage_created_at_utc, .manifest (проверенный паспорт §3.4 v1)

# durable_persistence/storage/initialize.py
init_storage(directory: str, *, mode, api=None)   # mode = INITIALIZE_NEW
#   R4 НЕ вызывает: инициализация — отдельная явная операция владельца
```

### 4.2 Публичная поверхность R4 (новый пакет `durable_persistence/flush/`)

Сигнатуры следуют док. 4 §2–§3 с точными уточнениями раскладки D2 и
фактических типов R3. Системное время в API не принимается и не
возвращается (док. 4 §0.3; B-2).

```python
class JournalSources:
    """Read-only адаптеры трёх журналов (док. 4 §3: «НИКАКИХ записей
    в слои»). Источник записей — ТОЛЬКО публичные all_records()."""
    def __init__(self, *, pj: Any, ej: Any, aj: Any) -> None:
        """pj/ej/aj — экземпляры PositionJournal/ExecutionJournal/
        AuditJournal (или совместимые read-only double в тестах)."""

    def all_records(self, journal: Literal["pj", "ej", "aj"]
                    ) -> Tuple[Mapping, ...]:
        """Verbatim-копии всех записей журнала (порядок источника)."""

    def suffix_after(self, journal: Literal["pj", "ej", "aj"], *,
                     last_confirmed_index: int) -> Tuple[Mapping, ...]:
        """Дельта после подтверждённой границы: записи с record_index
        > last_confirmed_index в ИСХОДНОМ порядке. Граница -1 (G=1,
        журнал пуст/не подтверждался) → suffix с record_index от 0.
        Контрактная форма/порядок/границы suffix'ов ОБЯЗАТЕЛЬНО
        проверяются координатором в PRE-FLIGHT VALIDATION до фазы 1
        (0B; §8.1 п.5–7); suffix_after только вычисляет дельту в
        исходном порядке (без сортировки/переупорядочивания);
        несмежность suffix → SegmentOrderError в pre-flight."""


class SegmentStore:
    def __init__(self, root: StorageRoot, *, api=None) -> None: ...
        # api — fault-injection seam, прозрачно в R2 (прецедент R3)

    def write_segment(self, journal: Literal["pj", "ej", "aj"], *,
                      generation: int,
                      records: Sequence[Mapping]) -> SegmentEnvelope:
        """Фаза 1/2/3. records — verbatim deep-frozen Mapping-формы.
        Пишет РОВНО ОДИН сегмент
          journals/<journal_dir>/segment-<G:06d>-<n:04d>.json
        (отображение D2, §5.1). Семантика имён — Q1 (РЕШЕНО владельцем,
        ТЗ 0A; док. 2 §1/§6; Stage 0 §3.1–3.2): <G> — номер
        flush_generation (6 цифр); <n> — номер сегмента журнала ВНУТРИ
        поколения (4 цифры); R4 создаёт максимум ОДИН сегмент каждого
        журнала за поколение → <n> = 0001 для каждого непустого сегмента
        каждого поколения (segment-000007-0001.json → segment-000008-
        0001.json). Поле файла journal_local_generation ведёт СКВОЗНУЮ
        монотонную нумерацию сегмента соответствующего журнала
        (предыдущий номер сегмента журнала + 1; Stage 0 §3.1–3.2);
        пустая дельта journal_local_generation НЕ увеличивает —
        см. §6.5 плана. prev_segment_digest — из фактического
        предыдущего сегмента ЭТОГО журнала; первый сегмент журнала —
        "GENESIS" (Stage 0 §3.2 п.6).
        Отказы (defense-in-depth — обязательная проверка формы/порядка
        ВСЕХ suffix выполнена координатором в PRE-FLIGHT VALIDATION до
        фазы 1, 0B §8.1 п.5–7): несмежные record_index →
        SegmentOrderError (H76-B-21N); имя существует →
        WriteOnceViolationError (ERROR_FILE_EXISTS, без ретрая);
        IO/disk-full → StorageIOError (fail-closed отказ ЦИКЛА до ACK).
        Пустая records → ValueError контракта вызова (сегмент не
        создаётся — решение empty-дельте принимает координатор ДО
        вызова)."""


class MetadataStore:
    def __init__(self, root: StorageRoot, *, api=None) -> None: ...

    def write_metadata(self, generation: int, *,
                       segment_manifest: Mapping) -> Mapping:
        """Фаза 4. Собирает metadata-<G>.json по док. 2 §2;
        prev_metadata_sha256 — canonical content hash фактического
        файла metadata-<G-1>.json; G>1 и файл отсутствует →
        ChainCorruptionError; G=1 → null (док. 2 §2)."""


class AckStore:
    def __init__(self, root: StorageRoot, *, api=None) -> None: ...

    def read_head(self) -> BoundaryHead:
        """Голова ACK-цепочки из фактических имён acks/:
        last_ack_index (0 при пустой цепочке), имена вне шаблона
        ack-<G:06d>.json / не-файлы → UnknownArtifactError."""

    def commit_ack(self, generation: int, *,
                   metadata_content_sha256: str,
                   confirmed_boundary: Mapping) -> Mapping:
        """Фаза 5b. VERIFY-0 выполняется ДО вызова (§8.6); отказ →
        VerifyFailedError → цикл fail-closed. ack_index ==
        flush_generation == generation (тождество гейта N2 —
        проверяется при сборке). Пишет acks/ack-<G:06d>.json
        durable_write_once. Успех ⇔ ACK_COMMIT завершён (док. 4 §2)."""


class FlushCoordinator:
    """Единственный писатель хранилища (L-19). Один цикл за раз."""
    def __init__(self, root: StorageRoot, *,
                 segment_store: SegmentStore,
                 metadata_store: MetadataStore,
                 ack_store: AckStore,
                 journal_sources: JournalSources,
                 verify0: Verify0 | None = None) -> None: ...
        # verify0 — нормативная реализация; параметр для
        # fault-injection тестов (инъекция порчи перед 5a)

    def flush(self, *, suffix_pj: Sequence[Mapping],
                        suffix_ej: Sequence[Mapping],
                        suffix_aj: Sequence[Mapping]) -> FlushResult:
        """РОВНО ОДИН полный цикл §6 док. 2. PRE-FLIGHT VALIDATION —
        единый блок обязательных проверок ДО фазы 1 (0B; fail-closed,
        ноль эффектов, порядок фиксирован §8.1 п.1–8):
        1) объединённый suffix непуст — иначе стандартный Python
           ValueError (нарушение предусловия вызова; Q4 владельца,
           ТЗ 0A; НИКАКИХ новых публичных типов и H76-кодов;
           generation НЕ увеличивается);
        2) незавершённого цикла НЕТ у ЭТОГО экземпляра/процесса —
           иначе UnfinishedCycleError (док. 4 §3; только исходный смысл:
           повторный flush поверх незавершённого цикла);
        3) на диске НЕТ артефактов-кандидатов следующего
           неподтверждённого поколения G (сегменты/metadata/ack при
           голове ACK K=G−1) — иначе AckStateUnprovableError
           (H76-B-31N; fail-closed pre-flight 0A-2.2, §8.4; без чтения
           содержимого, без изменения/удаления — recovery-разбор R5);
        4) фиксация единого неизменяемого snapshot всех трёх suffix
           (verbatim, deep-frozen; все проверки п.5–7 и все фазы —
           только из него);
        5) контрактная форма ВСЕХ записей PJ/EJ/AJ (8-полевая
           огибающая, JOURNAL_OWNERSHIP §2) — иначе стандартный
           ValueError (нарушение предусловия вызова; НЕ новый
           публичный тип);
        6) исходный порядок и смежность record_index ВСЕХ трёх suffix
           — иначе SegmentOrderError (H76-B-21N/22N);
        7) согласованность границ suffix с последними
           подтверждёнными границами — иначе SegmentOrderError
           (несмежность от границы) / ChainCorruptionError
           (подтверждённый хвост цепочки не разрешается);
        8) только после успешного прохождения всех проверок — фаза 1.
        G = read_head().last_ack_index + 1 (док. 2 §4; определяется
        в pre-flight п.3).
        Отказ ЛЮБОЙ pre-flight проверки: ни один сегмент/metadata/ACK
        не записан; generation НЕ увеличивается; in-process флаг НЕ
        ставится; повторный flush после исправления входных данных
        ЛЕГАЛЕН (0B). Любое исключение ПОСЛЕ начала записи (первой
        записи артефакта фаз 1–5b) → цикл не завершён, флаг ставится;
        повторный flush → UnfinishedCycleError (док. 4 §3).
        Возврат FlushResult ТОЛЬКО после успешного возврата записи
        ACK."""


@dataclass(frozen=True)
class SegmentEnvelope:
    journal: str            # "pj" | "ej" | "aj"
    generation: int
    segment_name: str
    first_record_index: int
    last_record_index: int
    record_count: int
    segment_digest: str
    prev_segment_digest: str

@dataclass(frozen=True)
class FlushResult:
    generation: int
    segments: Mapping[str, Tuple[SegmentEnvelope, ...]]  # ключи pj/ej/aj
    ack_name: str           # "ack-000000G.json"

@dataclass(frozen=True)
class BoundaryHead:
    last_ack_index: int     # 0, если цепочка пуста (следующий G = 1)
    ack_name: str | None    # имя головного ack-файла
    ack_content_sha256: str | None
```

Примечание о `flush_after_recovery` (док. 4 §3): метод требует
`RecoveryOutcome.RECOVERY_COMPLETE` — результат R5. **В R4 НЕ
реализуется** (док. 6 §R4 не включает его; наличие потребовало бы
recovery-типов R5). Точка интеграции C-4 после RecoverySession —
предмет R5/R7.

---

## 5. ФИЗИЧЕСКОЕ ОТОБРАЖЕНИЕ АРТЕФАКТОВ НА РАСКЛАДКУ R3-C (D2)

### 5.1 Отображение (ратифицировано владельцем, D2; закрывает F-2)

| Логический объект Mode N | Физическое расположение на базе R4 | Имя файла |
|---|---|---|
| PJ segment поколения G | `<root>/journals/position_journal/` | `segment-<G:06d>-<n:04d>.json` |
| EJ segment поколения G | `<root>/journals/execution_journal/` | `segment-<G:06d>-<n:04d>.json` |
| AJ segment поколения G | `<root>/journals/audit_journal/` | `segment-<G:06d>-<n:04d>.json` |
| Metadata поколения G | `<root>/metadata/` | `metadata-<G:06d>.json` |
| ACK поколения G | `<root>/acks/` | `ack-<G:06d>.json` |
| incidents/ | НЕ создаётся R4 | ленивая владельческая область (док. 4 §2; документ 4 §2: init её не создаёт; discovery R3-C допускает её наличие) |
| snapshots/ | НЕ пишется R4 | опциональные якоря B-4 — вне scope R4 (док. 4 §8 v1) |
| паспорт | `<root>/storage_format.json` | создан init R3-C; R4 читает, НЕ пишет |

* `<G:06d>` — `flush_generation`, 6-значное с ведущими нулями;
  `<n:04d>` — номер сегмента журнала ВНУТРИ поколения (Q1: всегда
  0001 в R4; §6.5); формат имён — док. 2 §1/§1.2 без изменений.
* Новый корневой каталог `segments/` НЕ создаётся (D2). Существующие
  каталоги R3 НЕ переименовываются (D2). Каталоги R4 не создаёт —
  все каталоги записи R4 существуют после init_storage R3-C (§5.2).

#### 5.1.1 Точный перечень физических каталогов, используемых R4
(коррекция 0A-2.4; сверено с фактическим R3-C — `format_manifest.py`:
`STORAGE_LAYOUT_DIRECTORIES`, `ROOT_ALLOWED_ENTRIES`)

**A. Каталоги, создаваемые `init_storage` R3-C — РОВНО 7**
(`STORAGE_LAYOUT_DIRECTORIES`, каждый создаётся строго один раз;
runtime-код H7.6 каталоги не создаёт — Stage 0 §3.1):

| # | Каталог | Роль в R4 |
|---|---|---|
| 1 | `journals/` | родительский; R4 в него сам не пишет (только в подкаталоги) |
| 2 | `journals/execution_journal/` | цель записи R4 — EJ-сегменты |
| 3 | `journals/position_journal/` | цель записи R4 — PJ-сегменты |
| 4 | `journals/audit_journal/` | цель записи R4 — AJ-сегменты |
| 5 | `metadata/` | цель записи R4 — `metadata-<G>.json` |
| 6 | `acks/` | цель записи R4 — `ack-<G>.json` |
| 7 | `snapshots/` | R4 НЕ использует (опциональные якоря B-4 — вне scope R4, док. 4 §8 v1); создан init, остаётся пустым |

**B. Каталоги, в которые R4 ПИШЕТ файлы — РОВНО 5** (все из перечня A;
никаких других путей записи в R4 нет):
`journals/position_journal/`, `journals/execution_journal/`,
`journals/audit_journal/`, `metadata/`, `acks/`.
Формулировка «шесть целевых каталогов» базовой ревизии НЕВЕРНА —
целей записи РОВНО 5; исправлено настоящей коррекцией (0A-2.4).

**C. Каталоги/файлы, которые R4 только ДОПУСКАЕТ, но не создаёт
и не использует:**

| Объект | Кто создаёт | Отношение R4 |
|---|---|---|
| `incidents/` | НЕ создаётся init (док. 4 §2: ленивое создание первой incident-записью — вне R4); discovery R3-C допускает его наличие (`ROOT_ALLOWED_ENTRIES`) | R4 не создаёт, не пишет, не читает; появление — владельческая область (A-3), гейты N0/N4-разбора — R5 |
| `snapshots/` | создаётся init (перечень A №7) | R4 не пишет и не читает (B-4 вне scope R4) |
| `storage_format.json` | создан init R3-C | R4 читает (проверка паспорта при конструировании), НЕ пишет |

Итого: создаётся init — 7 каталогов; целей записи R4 — 5; терпимых
без использования — 2 каталога (`incidents/` — без создания,
`snapshots/` — без записи) + 1 read-only файл паспорта. Перечень
замкнут; любой иной путь записи в R4 запрещён (§11–§12).

### 5.2 Доказательство совместимости отображения (проверено по факту R3-C)

1. **Существование каталогов:** `STORAGE_LAYOUT_DIRECTORIES`
   R3-C = `{(journals,), (journals, execution_journal), (journals,
   position_journal), (journals, audit_journal), (metadata,), (acks,),
   (snapshots,)}` — все каталоги записи R4 существуют после init;
   `durable_write_once` шаг 0 (существование каталога, без создания)
   выполним (отчёт R3-C; фактический код `initialize.py`).
2. **Discovery R3 не конфликтует:** `ROOT_ALLOWED_ENTRIES` R3-C =
   `{storage_format.json, journals, metadata, acks, snapshots,
   incidents}`; записи `journals/` = три журнальных каталога;
   СОДЕРЖИМОЕ каталогов журналов, metadata, acks, snapshots и
   incidents R3-discovery НЕ инспектирует (семантика R4–R5) → файлы
   сегментов/metadata/ack в этих каталогах не нарушают discovery.
   Проверено по фактическому `discovery.py` R3-C.
3. **Закрытый перечень имён (док. 2 §1.2):** шаблоны имён ФАЙЛОВ
   сохранены дословно (`segment-<G>-<n>.json`, `metadata-<G>.json`,
   `ack-<G>.json`); отображение D2 заменяет только ПРЕФИКСЫ-каталоги
   (`segments/{pj,ej,aj}/` док. 2 §1 → `journals/<journal>/`).
   Буквальные пути док. 2 §1 superseded владельческим решением D2
   (иерархия норм: решение владельца — верхний уровень; F-2 закрыт
   ратификацией, не «тихой» правкой). Гейт N0 (R5) проверяет имена
   по шаблонам — совместим; инвентаризация путей R5 должна
   использовать отображение настоящего раздела (зафиксировано как
   входящее требование к R5).
4. **Reparse-граница R3-B:** все пути записи лежат внутри компонентов,
   уже покрытых `ensure_no_path_redirection` (STORAGE_LAYOUT_DIRECTORIES
   + incidents-if-present в discovery R3-C); R4 строит пути
   `os.path.join(root.path, ...)` из проверенной модели StorageRoot
   и не вводит новых корневых компонентов.
5. **S-05 (upstream-журналы не персистентятся):** в хранилище попадают
   ТОЛЬКО verbatim-записи PJ/EJ/AJ внутри их сегментов; никаких
   «upstream-сегментов», watermark'ов, glue-состояний.

---

## 6. ПОЛНЫЕ СХЕМЫ АРТЕФАКТОВ

### 6.1 Сегмент (Stage 0 §3.2 в Mode N-сужении Q3; segment_schema_version = 1; РОВНО 14 полей)

```json
{
  "segment_schema_version": 1,
  "journal_id": "EXECUTION_JOURNAL",
  "flush_phase": "EJ",
  "journal_local_generation": 3,
  "flush_generation": 7,
  "first_record_index": 120,
  "last_record_index": 189,
  "record_count": 70,
  "records": [ { "...verbatim-запись журнала, ВСЕ поля..." } ],
  "first_record_sha256": "<records[0].record_sha256>",
  "last_record_sha256": "<records[-1].record_sha256>",
  "segment_digest": "<см. §7.2>",
  "prev_segment_digest": "<segment_digest предыдущего сегмента ЭТОГО журнала | \"GENESIS\">",
  "content_sha256": "<H2 stamp_document поверх документа без штампа>"
}
```

Поля: `segment_schema_version`, `journal_id`, `flush_phase`,
`journal_local_generation`, `flush_generation`, `first_record_index`,
`last_record_index`, `record_count`, `records`,
`first_record_sha256`, `last_record_sha256`, `segment_digest`,
`prev_segment_digest`, `content_sha256` — РОВНО 14; закрытый перечень
(перечень Stage 0 §3.2 из 15 полей в Mode N сужён решением Q3: поле
`storage_created_at_utc` ПОЛНОСТЬЮ ОТСУТСТВУЕТ; появление ЛЮБОГО иного
поля, дубликата ключа или не-канонического порядка ключей — отказ
strict-парсера/схемы; §10 гр. 20).

Контрактные свойства (Stage 0 §3.2, дословно применённые к R4):
1. `records` — VERBATIM (все поля, включая `record_sha256` и
   `processing_timestamp`); переинтерпретация/подгонка формы запрещены
   (B-2; M-05).
2. `flush_phase` ∈ {`"EJ"`, `"PJ"`, `"AJ"`} — закрытый словарь;
   EJ-сегмент содержит ВСЕ новые записи EJ цикла в исходном порядке
   `record_index`, без фильтрации по kind/payload (Correction B;
   D1 владельца; M-04).
3. Порядок и смежность: сегменты одного журнала — подряд идущие
   диапазоны `record_index`; конкатенация сегментов журнала в порядке
   `journal_local_generation` воспроизводит исходную
   последовательность 0..n−1 без дыр/дублей/перестановок (H76-C-4).
4. `journal_id` ∈ {`"EXECUTION_JOURNAL"`, `"POSITION_JOURNAL"`,
   `"AUDIT_JOURNAL"`} — полное идентификатор-пространство Stage 0
   (внутри файла сегмента); API-ключи R4 — `"pj"|"ej"|"aj"`
   (док. 4 §2); соответствие зафиксировано в §5.1.
5. Сквозная нумерация и `<n>` — см. §6.5 (семантика РЕШЕНА
   владельцем — Q1, ТЗ 0A).
6. `prev_segment_digest` — цепочка внутри СВОЕГО журнала от
   `"GENESIS"` (Stage 0 §3.2 п.6); это единственное использование
   `"GENESIS"` в Mode N-артефактах (сегментная схема — Stage 0;
   metadata/ACK используют `null`, док. 2 §2/§3 — см. §6.4; Q2:
   строка `"GENESIS"` НЕ используется в metadata/ACK и в нулевой
   границе).
7. `content_sha256` — штамп H2 `stamp_document` (tamper-evidence
   файла, гейт H76-C-4b); порядок ключей в байтах — канонический
   (§7.1), позиция штампа в документе не влияет на хеш.
8. Все артефакты ОДНОГО цикла несут ОДИН `flush_generation`
   (H76-C-12, материальная принадлежность циклу).
9. Пустая дельта журнала — сегмент НЕ создаётся (никаких пустых
   артефактов; Stage 0 §3.2 п.9; док. 2 §6).
10. **Time-поля отсутствуют структурно (Q3, РЕШЕНО владельцем):**
    `storage_created_at_utc` НЕ включается в segment v1 Mode N
    (не копируется из паспорта); другие time-поля НЕ добавляются;
    применение более специального запрета док. 2 §9 п.2
    («никаких time-полей в любом артефакте») вытесняет общую схему
    Stage 0 §3.2 в этой части; `storage_created_at_utc` остаётся
    только в паспорте R3, где предусмотрено его семиполевой схемой v1
    (факт. `_REQUIRED_KEYS` в `format_manifest.py`; D3). Появление
    любого time-поля в сегменте — отказ схемы/strict-парсера
    (§10 гр. 20).

### 6.2 Metadata (док. 2 §2; meta_schema_version = 1; БЕЗ штампа)

Полный корректный пример (коррекция 0A-2.3 — вместо неполных заглушек
базовой ревизии; форма и поля РОВНО по док. 2 §2; иллюстрирует ТРИ
состояния журналов: непустая дельта (pj), пустая дельта с
carry-forward (ej), нулевая граница (aj — ещё ни одного
подтверждённого сегмента; Q2). G = 7:

```json
{
  "meta_schema_version": 1,
  "flush_generation": 7,
  "prev_metadata_sha256": "<hex64 canonical content hash metadata-000006.json> (G>1; для G=1 — null)",
  "journals": {
    "pj": {
      "segments": [
        {"segment_name": "segment-000007-0001.json",
         "segment_digest": "<hex64>",
         "first_record_index": 0,
         "last_record_index": 1214}
      ],
      "last_record_index": 1214,
      "last_segment_digest": "<hex64: segment_digest segment-000007-0001.json>"
    },
    "ej": {
      "segments": [],
      "last_record_index": 900,
      "last_segment_digest": "<hex64: segment_digest последнего существующего сегмента EJ (carry-forward из metadata-000006)>"
    },
    "aj": {
      "segments": [],
      "last_record_index": -1,
      "last_segment_digest": null
    }
  }
}
```

Пустая дельта НЕ создаёт сегмента: в metadata журнала — пустой список
`segments` (док. 2 §6); `last_record_index`/`last_segment_digest` —
перенос предыдущего значения (carry-forward) либо нулевая граница
(Q2: −1 / null) для журнала без подтверждённых сегментов. Фиктивные
сегменты не создаются; строка "GENESIS" в metadata НЕ используется.

Правила Mode N (док. 2 §2, §6):
* `journals` — ключи РОВНО `"pj"`, `"ej"`, `"aj"` (схема док. 2
  вытесняет полные ID Stage 0 §5.1 для Mode N; док. 2 §10).
* `segments` — перечень СЕГМЕНТОВ ЦИКЛА G этого журнала (0 или 1
  элемент при D1; док. 2 §6 фаза 4: «перечень СЕГМЕНТОВ ЦИКЛА G»);
  НЕ cumulative-перечень всех прошлых поколений (Stage 0 §3.5
  вытеснен для Mode N; кумулятивное состояние выражается
  per-journal `last_record_index`/`last_segment_digest`).
* `last_record_index` — кумулятивная подтверждённая граница журнала
  ПОСЛЕ цикла G; пустая дельта → перенос предыдущего значения
  (carry-forward, док. 2 §6: «boundary указывает на последний
  артефакт предыдущего поколения»).
* `last_segment_digest` — segment_digest последнего существующего
  сегмента журнала (этого цикла при непустой дельте, иначе
  carry-forward).
* `prev_metadata_sha256` = canonical content hash предыдущего
  metadata-документа; **G=1 → `null`** (док. 2 §2; НЕ строка
  `"GENESIS"` Stage 0).
* metadata НЕ содержит ссылок на ACK (ацикличность, док. 2 §5) и
  witness-полей; metadata — МАНИФЕСТ, НЕ подтверждение.
* Поля времени/профиля/witness в схеме отсутствуют — появление любого
  такого поля → отклонение схемы (strict parse R4; структурная
  невозможность witness-полей — negative док. 6 §R4).

### 6.3 ACK (док. 2 §3; ack_schema_version = 1; БЕЗ штампа)

Полный корректный пример (коррекция 0A-2.3 — вместо неполных заглушек;
форма и поля РОВНО по док. 2 §3; значения согласованы с примером §6.2:
pj — граница цикла 7; ej — carry-forward; aj — нулевая граница (Q2).
G = 7:

```json
{
  "ack_schema_version": 1,
  "ack_index": 7,
  "flush_generation": 7,
  "metadata_content_sha256": "<hex64 canonical content hash metadata-000007.json>",
  "confirmed_boundary": {
    "pj": {"last_record_index": 1214,
           "last_segment_name": "segment-000007-0001.json",
           "last_segment_digest": "<hex64: segment_digest segment-000007-0001.json>"},
    "ej": {"last_record_index": 900,
           "last_segment_name": "<имя последнего существующего сегмента EJ предыдущего поколения>",
           "last_segment_digest": "<hex64: тот же, что metadata.journals.ej.last_segment_digest>"},
    "aj": {"last_record_index": -1,
           "last_segment_name": null,
           "last_segment_digest": null}
  },
  "prev_ack_sha256": "<hex64 canonical content hash ack-000006.json> (G>1; для G=1 — null)"
}
```

Правила Mode N (док. 2 §3):
* `ack_index == flush_generation == G` — тождество фиксируется при
  сборке; расхождение → H76-B-33N-класс (гейт N2 при recovery).
* `metadata_content_sha256` — canonical content hash РОВНО этого
  metadata-документа G.
* `confirmed_boundary.<j>` — {`last_record_index`, `last_segment_name`,
  `last_segment_digest`} журнала после цикла G; согласован с
  metadata(G) и фактическими сегментами (проверка VERIFY-0, §8.6).
* `prev_ack_sha256` = `ack_content_sha256(G−1)`; **G=1 → `null`**
  (док. 2 §3).
* Поле `witness_content_sha256` ОТСУТСТВУЕТ структурно; сентинел- и
  time-полей нет (B-1/B-2/B-3; A-03).
* ACK-документ не содержит собственного хеша (без самоссылки;
  `ack_content_sha256(G)` определяется как hash загруженного
  canonical-представления — док. 2 §3).

### 6.4 Сводка конвенций Mode N против Stage 0 (устраняет коллизии F-2/F-3-класса)

| Аспект | Stage 0 (режим F) | Mode N v1 (норматив R4) | Основание |
|---|---|---|---|
| Каталоги сегментов | `journals/<journal>/` (имена `seg-000NNN.json`) | `journals/<journal>/` (имена `segment-<G>-<n>.json`) по D2 | D2 владельца; док. 2 §1.2 |
| Семантика номера в имени сегмента | сквозной per-journal номер (`seg-000NNN`) | `<n>` — ВНУТРИ поколения (в R4 всегда 0001); сквозной номер — в поле `journal_local_generation` | Q1 владельца (ТЗ 0A); док. 2 §1/§6; Stage 0 §3.1 |
| `storage_created_at_utc` в сегменте | есть (Stage 0 §3.2 — 15 полей) | ОТСУТСТВУЕТ (segment v1 Mode N — РОВНО 14 полей; никаких time-полей) | Q3 владельца (ТЗ 0A); док. 2 §9 п.2; поле остаётся только в паспорте R3 |
| Корневой `segments/` | нет | НЕ создаётся | D2 |
| Ключи журналов в metadata/ACK | `EXECUTION_JOURNAL`/… | `pj`/`ej`/`aj` | док. 2 §2/§3, §10 |
| prev при первом элементе цепочки | строка `"GENESIS"` | `null` (metadata/ACK); `"GENESIS"` ТОЛЬКО в `prev_segment_digest` сегментов | док. 2 §2/§3; Stage 0 §3.2 п.6 |
| Состав metadata | cumulative-манифест + slot identities + resume-якоря | перечень СЕГМЕНТОВ ЦИКЛА G + boundary + prev-цепочка | док. 2 §2, §6 фаза 4 |
| Фаза WITNESS_PREPARE | есть | ОТСУТСТВУЕТ | B-1; док. 2 §10 |
| witness_content_sha256 в ACK | есть | отсутствует структурно | док. 2 §3 |
| `journal_digest` в metadata/ACK | есть | отсутствует (границы через `last_record_index`/`last_segment_digest`) | док. 2 §2/§3 |
| Нумерация поколений | witness-цепочка | позиция ACK-цепочки | док. 2 §4; OD-NEW-1 ACCEPT |

### 6.5 Семантика `<n>` и `journal_local_generation` (РЕШЕНО владельцем — Q1, ТЗ 0A, 2026-12-10)

**Утверждённая семантика (окончательная; дополнительного подтверждения
не требует):**

* `G` в имени — номер `flush_generation`, 6 цифр.
* `n` в имени — номер сегмента журнала ВНУТРИ поколения, 4 цифры.
* В R4 создаётся максимум ОДИН сегмент каждого журнала за поколение
  (D1; док. 2 §6 фазы 1–3), поэтому `n = 0001` для каждого непустого
  сегмента каждого поколения:
  `segment-000007-0001.json` → следующее поколение →
  `segment-000008-0001.json`.
* Поле файла `journal_local_generation` — ОТДЕЛЬНЫЙ сквозной монотонный
  номер сегмента соответствующего журнала (Stage 0 §3.1: нумерация
  сегментов per-journal сквозная и монотонная (1, 2, 3…); Stage 0 §3.2
  п.3: сегменты одного журнала образуют подряд идущие диапазоны в
  порядке `journal_local_generation`). Значение: количество ранее
  записанных сегментов этого журнала + 1 (предыдущий номер сегмента
  журнала + 1). Увеличивается НЕЗАВИСИМО от номера поколения и ТОЛЬКО
  при фактическом создании сегмента; пустая дельта
  `journal_local_generation` НЕ увеличивает.
* Пример: в поколении 7 записан третий по счёту сегмент EJ → файл
  `segment-000007-0001.json` с полем `journal_local_generation: 3`;
  в поколении 8 дельта EJ пуста → сегмент не создаётся,
  `journal_local_generation` остаётся 3; в поколении 9 дельта EJ
  непуста → `segment-000009-0001.json` с
  `journal_local_generation: 4`.
* Основание: Mode N Document 2 §1 и §6; Stage 0 §3.1–3.2; решение
  владельца Q1 (ТЗ 0A).

**Зафиксированное расхождение чтений — ЗАКРЫТО решением Q1:** док. 4
§2 формулирует «n = предыдущий номер сегмента журнала + 1» (читаемо
как сквозная нумерация — конвенция Stage 0 `seg-000NNN.json`), тогда
как док. 2 §1 определяет `<n>` «внутри поколения». Владелец утвердил
букву док. 2 §1: `<n>` — внутри поколения (= 0001 в R4);
сквозная нумерация переносится в поле `journal_local_generation`.
Иерархия норм: решение владельца — верхний уровень (прецедент D2 —
§5.2 п.3); имена постоянны (write-once), выбор зафиксирован ДО
кодирования.

### 6.6 Нулевая граница и carry-forward (пустые дельты; форма нулевой границы — РЕШЕНО владельцем Q2, ТЗ 0A)

* Цикл запускается ТОЛЬКО при непустом объединённом suffix (док. 2 §6
  нормализация: «первый цикл с пустым суффиксом невозможен»);
  полностью пустой flush → отказ ДО фазы 1 стандартным `ValueError`
  (Q4; §8.1).
* Журнал с пустой дельтой в цикле: сегмент не создаётся;
  `metadata.journals.<j>.segments = []`; `last_record_index`/
  `last_segment_digest` — carry-forward предыдущего поколения.
* **Нулевая граница** (журнал, у которого ещё НЕТ ни одного
  подтверждённого сегмента) — УТВЕРЖДЁННАЯ форма (Q2; применяется к
  любому такому журналу в любом поколении):

  Metadata:

  ```json
  "<j>": {"segments": [], "last_record_index": -1,
           "last_segment_digest": null}
  ```

  ACK confirmed_boundary:

  ```json
  "<j>": {"last_record_index": -1, "last_segment_name": null,
           "last_segment_digest": null}
  ```

  Фиктивные сегменты НЕ создаются; строка `"GENESIS"` в metadata или
  ACK НЕ используется (в Mode N `"GENESIS"` остаётся исключительно
  значением `prev_segment_digest` ПЕРВОГО сегмента конкретного
  журнала — сегментная схема Stage 0 §3.2 п.6; metadata/ACK используют
  `null` — док. 2 §2/§3). Числовая граница −1 задана док. 2 §6
  («{last_record_index: −1…»); остальные поля нулевой границы —
  единственная схема-согласованная достройка, утверждённая Q2:
  поля обязательны (схемы §6.2/§6.3), артефакта не существует → `null`.
* Допустимые комбинации дельт цикла G (перечень ТЗ R4 §6):
  {PJ!,EJ!,AJ!}, {PJ∅,EJ!,AJ!}, {PJ!,EJ∅,AJ!}, {PJ!,EJ!,AJ∅},
  {PJ∅,EJ∅,AJ!}, {PJ∅,EJ!,AJ∅}, {PJ!,EJ∅,AJ∅}; {∅,∅,∅} — запрещено
  (§8.1, Q4). Символы: `!` непустая дельта (0/1 сегмент), `∅` пустая.
* Первое поколение с нулевыми границами непустых журналов невозможно
  (цикл запускается только при непустом suffix), но нулевая граница
  ОТДЕЛЬНОГО журнала в любом поколении (в т.ч. G=1) легальна и имеет
  утверждённую форму выше (примеры — §6.2/§6.3: журнал `aj`).

---

## 7. ФОРМУЛЫ ХЕШЕЙ И ЦЕПОЧЕК (со ссылками на нормативные документы)

### 7.1 Каноническая сериализация (компонент 6 ТЗ; B-6; док. 2 §1)

* Байты артефакта = `canonical_json(document).encode("utf-8") + b"\n"`
  — canonical JSON + `\n` (док. 2 §1: «Все файлы — canonical JSON +
  `\n`»); `canonical_json` — принятый H2
  `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical.canonical_json`
  (sort_keys, компактные разделители, ensure_ascii, запрет
  NaN/Infinity — fail-closed).
* Парсинг при VERIFY-0 — строгий: запрет дублирующихся ключей
  (`object_pairs_hook`), запрет NaN/Infinity, отказ на trailing-данных;
  `\n`-суффикс обязателен (его утрата = частичный файл — классификация
  док. 2 §1.2/док. 3 §3.2.1, R5).
* Никакой собственной канонизации R4 не вводит; никакого пере-
  кодирования payload записей (verbatim).

### 7.2 Формулы артефактов

| Величина | Формула | Основание |
|---|---|---|
| `content_sha256` сегмента | `stamp_document(doc_without_stamp)["content_sha256"]`, где внутри — SHA-256 canonical JSON документа БЕЗ штампа | H2 `validators.persistence.stamp_document`; Stage 0 §3.2 п.7 |
| `segment_digest` (EJ/PJ) | `canonical_sha256([record_identity_for_digest(LAYER_POSITION\|LAYER_EXECUTION, r) for r in records])` — six-field форма {record_index, kind, source, runtime_instance_id, event_time, payload} | Stage 0 §3.2 п.5; `audit_ledger/reconcile.py:61-85`; композиция digest() ИСТОЧНИКА, формулы не изменяются |
| `segment_digest` (AJ) | `canonical_sha256([journal_record_identity_payload(r) for r in records])` | Stage 0 §3.2 п.5; `audit_ledger/journal.py:45-60` |
| `prev_segment_digest` | `segment_digest` предыдущего сегмента ЭТОГО журнала; первый — строка `"GENESIS"` | Stage 0 §3.2 п.6 |
| `metadata_content_sha256` (в ACK) | `canonical_sha256(parse(metadata-<G>.json))` — hash загруженного canonical-представления (без самоссылки) | док. 2 §3; док. 2 §2 |
| `prev_metadata_sha256` | `canonical_sha256(parse(metadata-<G−1>.json))`; G=1 → `null` | док. 2 §2 |
| `ack_content_sha256(G)` | `canonical_sha256(parse(ack-<G>.json))` | док. 2 §3 |
| `prev_ack_sha256` | `ack_content_sha256(G−1)`; G=1 → `null` | док. 2 §3 |
| `first_record_sha256` / `last_record_sha256` | `records[0]["record_sha256"]` / `records[-1]["record_sha256"]` — verbatim-значения записей, НЕ пересчитываются R4 | Stage 0 §3.2 (поле = records-значения); record_sha256 принадлежит слою |

### 7.3 Граф зависимостей артефактов (ацикличность — док. 2 §5)

```
ack(G) → metadata(G)            # metadata_content_sha256
ack(G) → ack(G−1)               # prev_ack_sha256
metadata(G) → metadata(G−1)     # prev_metadata_sha256
metadata(G) → сегменты цикла G  # segment_digest (перечень)
segment(G,n) → segment(G,n−1)   # prev_segment_digest (внутри журнала)
```
Ссылки только «вниз» (G→G−1, ack→metadata→segment); обратных нет;
порядок построения строго возрастает по слоям — R4 не создаёт ни
одной ссылки, нарушающей ацикличность (stop-условие R4: её нарушение).

---

## 8. ПОСЛЕДОВАТЕЛЬНОСТЬ ФАЗ (док. 2 §6; B-1; D1)

### 8.1 PRE-FLIGHT VALIDATION — единый блок обязательных проверок ДО
фазы 1 (решение владельца ТЗ 0B; порядок проверок фиксирован п.1–8;
отказ любой проверки — ноль эффектов)

Единый PRE-FLIGHT VALIDATION координатор выполняет ДО ПЕРВОЙ ЗАПИСИ.
Обязательная проверка ВСЕХ трёх suffix (PJ, EJ, AJ) — форма, порядок,
границы — выполняется ЗДЕСЬ, одним блоком; внутри фаз 1–3 новых
обязательных проверок входа НЕТ (§8.2). Никакая сортировка, фильтрация
или переупорядочивание записей не допускаются (валидация только
читает). Отказ ЛЮБОЙ проверки pre-flight: `SegmentOrderError` или
соответствующая существующая ошибка контракта (распределение — §9);
ни один сегмент не записан; metadata не записана; ACK не записан;
generation не увеличивается; in-process состояние незавершённого цикла
НЕ устанавливается; повторный вызов после исправления входных данных
разрешён. `UnfinishedCycleError` применяется ТОЛЬКО если запись цикла
уже началась и затем произошёл отказ (§8.4 (а)).

1. **Непустой объединённый suffix** (Q4, РЕШЕНО владельцем; док. 2 §6
   нормализация): если ОДНОВРЕМЕННО suffix_pj, suffix_ej и suffix_aj
   пусты, flush() отклоняет вызов ДО фазы 1; не создаёт сегментов;
   не создаёт metadata; не создаёт ACK; не изменяет состояние
   хранилища; не увеличивает generation. Ошибка — стандартный Python
   `ValueError` как нарушение предусловия ВЫЗОВА. `UnfinishedCycleError`
   для пустого suffix НЕ используется (Q4); новый публичный тип ошибки
   и новый H76-код НЕ вводятся (закрытая модель док. 4 §6 не
   расширяется).
2. **Незавершённого цикла НЕТ в текущем процессе:** у экземпляра
   координатора нет активного/провалившегося цикла — иначе
   `UnfinishedCycleError` (док. 4 §3; ТОЛЬКО исходный смысл: повторный
   flush поверх незавершённого цикла; Q4).
3. **На диске НЕТ артефактов-кандидатов следующего неподтверждённого
   поколения (fail-closed pre-flight 0A-2.2; после рестарта/нового
   экземпляра):** вычисляется G = read_head().last_ack_index + 1
   (док. 2 §4; OD-NEW-1) и проверяется ТОЛЬКО СУЩЕСТВОВАНИЕ (по именам,
   без чтения содержимого для восстановления) артефактов-кандидатов
   поколения G: `segment-<G:06d>-*.json` в трёх журнальных каталогах,
   `metadata-<G:06d>.json`, `ack-<G:06d>.json`. Если обнаружен хотя бы
   один (сегменты, metadata или ACK следующего неподтверждённого
   поколения) → остановка БЕЗ каких-либо новых записей:
   `AckStateUnprovableError` (H76-B-31N — закрытая модель док. 4 §6
   «неподтверждённый хвост»; N-02…N-15 — RECOVERY_BLOCKED-класс).
   R4: не читает содержимое для восстановления; не удаляет, не
   исправляет, не переименовывает и не перезаписывает артефакты; не
   выполняет recovery-классификацию — сообщает о необходимости
   R5 recovery-разбора.
4. **Фиксация ЕДИНОГО неизменяемого snapshot всех трёх suffix:**
   координатор фиксирует verbatim-snapshot suffix_pj/suffix_ej/
   suffix_aj, полученных аргументами (deep-frozen; Stage 0 §3.3; ТЗ R4
   Correction B §2.3 п.7-аналог); ВСЕ проверки п.5–7 и ВСЕ фазы 1–4
   читают записи ТОЛЬКО из snapshot (никаких дочитываний из журналов
   после фиксации); snapshot иммутабелен на весь цикл G.
5. **Контрактная форма всех записей PJ, EJ, AJ** (JOURNAL_OWNERSHIP
   §2, 8-полевая огибающая: record_index, kind, source,
   runtime_instance_id, event_time, payload, record_sha256,
   processing_timestamp): каждая запись КАЖДОГО suffix проверяется на
   контрактную форму; нарушение → стандартный Python `ValueError`
   как нарушение предусловия ВЫЗОВА (существующий стандартный тип;
   НЕ новый публичный класс R4, НЕ новый H76-код, закрытая модель
   док. 4 §6 НЕ расширяется — та же семантика «некорректный ВЫЗОВ»,
   что и у Q4 в п.1).
6. **Исходный порядок и смежность record_index во всех трёх suffix**
   (M-04; не сортировать для маскировки ошибки): для каждого непустого
   suffix — строгая смежность record_index (n, n+1, n+2, …) в
   ИСХОДНОМ порядке следования записей; нарушение
   (несмежность/несортированность) ЛЮБОГО из трёх suffix →
   `SegmentOrderError` (H76-B-21N/22N). Проверка выполняется для PJ,
   EJ и AJ ОДИНАКОВО здесь, до фазы 1 — ни один suffix не проверяется
   «впервые после записи предыдущего» (0B; устранение
   несогласованности ревизии 0A §8.2/§9/§10-9).
7. **Согласованность границ suffix с последними подтверждёнными
   границами:** подтверждённые границы разрешаются из головы
   подтверждённой цепочки (ack K + metadata(K), K = G−1 из п.3;
   модель confirmed-boundary — компонент boundaries; чтение
   содержимого metadata(K) — подтверждённого артефакта ПРЕДЫДУЩЕГО
   поколения — легитимно и не является recovery-чтением
   неподтверждённого хвоста из п.3); для каждого непустого suffix
   first record_index == last_confirmed_index + 1 (при нулевой
   границе журнала — 0; §6.6); несогласованность границы suffix с
   подтверждённой → `SegmentOrderError` (нарушение смежности от
   границы); невозможность разрешить подтверждённый хвост цепочки
   (metadata(K) отсутствует при G>1; hash не разрешается; голова ACK
   нечитаема) → `ChainCorruptionError` (H76-B-33N). Пустой suffix
   границу цикла не двигает (carry-forward, §6.6/§8.5) — проверка
   п.7 к нему не применяется.
8. **Только после успешного прохождения ВСЕХ проверок п.1–7** фаза 1
   разрешена; фазы §8.2 выполняются над snapshot п.4 с G из п.3.

Постоянные условия контекста вызова (не проверки данных; без
изменений): C-4/L-19 — каденс решает glue (док. 5 §8), координатор
каденс не выбирает; однописатель — ответственность владельца процесса
(S-02, тест-документация); CP (JOURNAL_OWNERSHIP §8) — flush разрешён
ТОЛЬКО в точке согласованности: состояние трёх журналов согласовано,
recovery-сессии закрыты; контроль состояния слоёв — обязанность glue.

### 8.2 Фазы цикла G

PRE-FLIGHT VALIDATION (§8.1 п.1–8) завершён ДО фазы 1: все три suffix
зафиксированы (snapshot) и проверены (контрактная форма, исходный
порядок/смежность, границы). Внутри фаз 1–3 НОВЫХ обязательных
проверок входа НЕТ; SegmentStore может повторно проверять локальные
инварианты как defense-in-depth, но обязательная проверка всех входных
suffix выполнена до первой записи (0B). Никакая проверка порядка EJ
не происходит «впервые после PJ»: порядок/смежность EJ проверены
pre-flight наравне с PJ и AJ.

```
Фаза 1 — PJ:
  suffix_pj (из snapshot §8.1 п.4): пуст → сегмент НЕ создаётся;
  непуст → SegmentStore.write_segment("pj", G, records)
  → journals/position_journal/segment-<G:06d>-0001.json
Фаза 2 — EJ:
  suffix_ej (из snapshot; исходный порядок и смежность УЖЕ проверены
  pre-flight ДО фазы 1 — 0B): запись в ИСХОДНОМ порядке (не
  сортировать для маскировки ошибки; M-04); РОВНО ОДИН сегмент EJ
  на цикл (D1); пуст → без сегмента
Фаза 3 — AJ:
  suffix_aj (из snapshot): непуст → сегмент; пуст → без сегмента
Фаза 4 — METADATA (ВСЕГДА):
  MetadataStore.write_metadata(G, segment_manifest) — перечень
  сегментов цикла G по трём журналам, boundary per-journal,
  prev_metadata_sha256 по фактическому файлу G−1 →
  metadata/metadata-<G:06d>.json; metadata НЕ подтверждение
Фаза 5 — ACK_COMMIT:
  5a VERIFY-0 (§8.6): перечитывание С ДИСКА всех артефактов фаз 1–4;
     штампы сегментов; segment_digest; boundary-цифры; связи
     поколений; детекция подмены ЛЮБОГО артефакта; отказ →
     VerifyFailedError → цикл не завершён, ACK НЕ пишется
  5b AckStore.commit_ack(G, metadata_content_sha256,
     confirmed_boundary) → acks/ack-<G:06d>.json через
     durable_write_once
ACK_COMMIT завершён ТОЛЬКО после успешного возврата 5b.
FlushResult возвращается ТОЛЬКО после этого. До этого момента успех
НЕ заявляется (док. 2 §6; док. 4 §2/§3).
Следующий цикл НЕ начинается до завершения ACK_COMMIT предыдущего
(B-1; секвенционное правило; конвейеризация запрещена).
```

Отказ ЛЮБОЙ фазы (1–5b) возможен ТОЛЬКО после начала записи (первой
записи артефакта цикла) → in-process флаг незавершённого цикла
ставится (§8.4 (а)); в отличие от pre-flight отказов §8.1, повторный
flush после отказа фазы → `UnfinishedCycleError` (0B §3).

### 8.3 Запись каждого артефакта (док. 3 §3.1; RAT-5/OD-NEW-4)

Только `durable_write_once(directory, filename, payload_bytes)` —
CreateFileW(CREATE_NEW) → WriteFile (written==len) →
FlushFileBuffers → CloseHandle; без ретрая на ERROR_FILE_EXISTS
(→ `WriteOnceViolationError`), retry ≤3 только транзиентные коды
{ERROR_SHARING_VIOLATION, ERROR_ACCESS_DENIED} с backoff {50 ms,
200 ms} и deadline 15 с в платформенном адаптере (док. 3 §3.4;
wall-clock НЕ попадает в артефакты/порядок). Запрещены: `open(...,"w")`
для артефактов, `os.replace`, rename, temp-файлы, перезапись,
авто-удаление, авто-повтор записи, авто-восстановление (ТЗ R4 §7;
док. 2 §9; A-1/A-2). Реализация R2 НЕ копируется — вызывается;
namespace durability НЕ заявляется (U9; W-11).

### 8.4 Незавершённый цикл и хвост неподтверждённого поколения
(ТЗ R4 §8; ТЗ 0A коррекция 2.2; ТЗ 0B §3; док. 4 §3; закрытая модель
док. 4 §6)

R4 НЕ реализует recovery (ответственность R5). Но R4 НЕ начинает запись
нового цикла поверх уже существующих артефактов неподтверждённого
поколения. Различаются ДВА состояния и ДВА механизма обнаружения;
дополнительно 0B фиксирует: отказ ЛЮБОЙ pre-flight проверки §8.1
п.1–7 (ДО первой записи) НЕ создаёт in-process состояние
незавершённого цикла.

**(a) Незавершённый цикл в текущем процессе** (in-process):

* Любое исключение ПОСЛЕ начала записи цикла (первой записи артефакта
  фаз 1–5b) → цикл не завершён; ACK не появился; координатор фиксирует
  in-process флаг; повторный `flush()` у ТОГО ЖЕ экземпляра/процесса →
  `UnfinishedCycleError` (fail-closed; никакого auto-retry,
  auto-recovery, авто-удаления частичного хвоста; док. 4 §3; док. 6
  §R4 fail-closed).
* ТОЛЬКО исходный смысл класса: повторный flush поверх незавершённого
  цикла (Q4 — пустой suffix под этот класс НЕ подпадает, §8.1 п.1).
* Отличие от PRE-FLIGHT отказов (0B §3): отказ ЛЮБОЙ проверки §8.1
  п.1–7 происходит ДО первой записи — in-process флаг НЕ ставится;
  повторный вызов после исправления входных данных разрешён.
  `UnfinishedCycleError` применяется ТОЛЬКО если запись цикла уже
  началась и затем произошёл отказ.

**(b) Незавершённый хвост, обнаруженный после нового запуска процесса
(или в новом экземпляре координатора):**

* In-process флага нет — обнаружение ТОЛЬКО по состоянию хранилища:
  обязательная fail-closed pre-flight проверка §8.1 п.3. До фазы 1
  проверяется
  отсутствие артефактов-кандидатов следующего поколения G
  (= голова ACK + 1): сегменты, metadata или ACK поколения G уже
  существуют при отсутствии ack-<G> в голове цепочки →
  `AckStateUnprovableError` (H76-B-31N; закрытая модель —
  «неподтверждённый хвост»; N-02…N-15 — RECOVERY_BLOCKED-класс док. 2
  §8).
* Остановка БЕЗ каких-либо новых записей; содержимое НЕ читается для
  восстановления; артефакты НЕ удаляются, не исправляются, не
  переименовываются и не перезаписываются (C-5/C-8; док. 2 §9 п.3/п.10);
  результат — сообщение о необходимости R5 recovery-разбора.
* Recovery-классификация (N-02…N-15, различение частичных/полных
  форм, runbook TRUNC-1/RST-1) в R4 НЕ реализуется — это R5
  (док. 2 §7–§8; док. 5 §9).

**Defense-in-depth:** механический отказ write-once
(`WriteOnceViolationError` на CREATE_NEW существующего имени) остаётся
последним рубежом для проигранных гонок/внешних вмешательств, но
нормативный путь — pre-flight проверка §8.1 п.3, срабатывающая ДО
любой попытки записи (ноль эффектов). Аналогично (0B): повторная
проверка локальных инвариантов входа в SegmentStore —
defense-in-depth; обязательная проверка всех входных suffix —
pre-flight координатора (§8.1 п.5–7), до первой записи.

* R5 будет отвечать за recovery; `flush_after_recovery` — после R5
  (§4.2 примечание).

### 8.5 Пустые дельты (ТЗ R4 §6) — сводка поведения

| Комбинация (PJ/EJ/AJ) | Сегменты цикла G | metadata.journals | confirmed_boundary |
|---|---|---|---|
| !/!/! | pj+ej+aj | все segments по 1 | все границы цикла G |
| ∅/!/! | ej+aj | pj: [], carry-forward | pj carry-forward |
| !/∅/! | pj+aj | ej: [], carry-forward | ej carry-forward |
| !/!/∅ | pj+ej | aj: [], carry-forward | aj carry-forward |
| ∅/∅/! | aj | pj, ej: [] carry-forward | pj, ej carry-forward |
| ∅/!/∅ | ej | pj, aj carry-forward | pj, aj carry-forward |
| !/∅/∅ | pj | ej, aj carry-forward | ej, aj carry-forward |
| ∅/∅/∅ | ЗАПРЕЩЕНО | отказ до фазы 1: стандартный `ValueError` (Q4) — ноль эффектов, generation не увеличивается | — |

G=1 с нулевой границей непустых журналов невозможен (цикл запускается
только при непустом suffix), но нулевая граница ОТДЕЛЬНОГО журнала в
любом поколении (в т.ч. G=1) легальна и имеет утверждённую форму §6.6
(Q2, РЕШЕНО владельцем).

### 8.6 Чек-лист VERIFY-0 (док. 2 §6 5a; точный объём R4)

1. Существование и строгий парс всех артефактов фаз 1–4 поколения G
   (сегменты по перечню metadata; metadata; байты = canonical + `\n`).
2. `verify_document_stamp` каждого сегмента (H2; tamper-evidence).
3. Пересчёт `segment_digest` каждого записанного сегмента по
   композиции digest() источника; сверка с metadata-перечнем и с
   `prev_segment_digest`-цепочкой (включая разрешение предыдущего
   сегмента журнала при G>1).
4. Сверка boundary: `first_record_index` сегмента ==
   last_confirmed+1 (или 0 при нулевой границе); `last_record_index`
   сегмента == metadata.journals.<j>.last_record_index; carry-forward
   журналов == границам metadata(G−1); `last_segment_digest` ==
   фактическому digest последнего сегмента; согласованность будущего
   `confirmed_boundary` ACK с metadata(G) (побайтово-логическая
   идентичность значений).
5. Связи поколений: `prev_metadata_sha256` == фактический hash
   metadata(G−1) (или `null` при G=1); голова ACK-цепочки:
   `prev_ack_sha256` готовящегося ACK == `ack_content_sha256(G−1)`
   (или `null` при G=1) — Stage 0 §3.4(д)-аналог без witness.
6. Принадлежность циклу: все артефакты несут `flush_generation == G`.
7. ЛЮБОЙ отказ → `VerifyFailedError` (H76-B-33N-контекст) → цикл
   не завершён; ACK не пишется; ничего не исправляется/не удаляется.

ЗА пределами VERIFY-0 (не входит в R4): EXG-3/fill-пары/RESET-тройки
(N6/R7), гейты N0–N7 (R5), per-record record_sha256 сверка записей
(N5/R6 — R4 принимает verbatim и не пересчитывает layer-композиции
ЗА пределами segment_digest).

---

## 9. ТАБЛИЦА ОШИБОК И ЧАСТИЧНЫХ СОСТОЯНИЙ (закрытая модель док. 4 §6;
сверена коррекцией 0A-2.5, дополнена коррекцией 0B)

Колонки по ТЗ R4 §9. «ACK разрешён?» — может ли цикл продолжиться к
фазе 5b после данной ошибки: **НЕТ для всех** (fail-closed; док. 4 §6:
«никаких частичных успехов молча»; RT-02). Дополнительных публичных
исключений R4 НЕ вводит; классы ниже создаются в `flush/errors.py`
КАК ДОБАВЛЕНИЯ (наследование от `PersistenceError` R2), существующие
классы R2/R3 не изменяются. Сверка 0A-2.5 (дополнена коррекцией 0B) —
распределение «одна ошибка — один смысл»:
`ValueError` — ТОЛЬКО нарушения предусловия ВЫЗОВА flush (стандартный
тип Python, НЕ новый публичный класс R4 и НЕ расширение закрытой
модели): (1) полностью пустой вызов (Q4; pre-flight §8.1 п.1);
(2) записи suffix не удовлетворяют контрактной форме 8-полевой
огибающей (0B; pre-flight §8.1 п.5);
`UnfinishedCycleError` — ТОЛЬКО незавершённый цикл (повторный flush
поверх него; флаг ставится ТОЛЬКО при отказе ПОСЛЕ начала записи —
pre-flight отказы флаг НЕ ставят, 0B);
`SegmentOrderError` — ТОЛЬКО нарушение порядка/смежности (pre-flight
§8.1 п.6–7: внутри suffix в исходном порядке; несогласованность
границы suffix с подтверждённой границей);
`WriteOnceViolationError` — ТОЛЬКО существующее write-once имя;
`VerifyFailedError` — ТОЛЬКО провал VERIFY-0;
`ChainCorruptionError` — ТОЛЬКО невозможность разрешить предыдущую
цепочку (в т.ч. подтверждённые границы pre-flight §8.1 п.7);
`AckStateUnprovableError` (существующий класс закрытой модели
док. 4 §6, H76-B-31N «неподтверждённый хвост»; НЕ новый) — ТОЛЬКО
неподтверждённый хвост, обнаруженный pre-flight §8.1 п.3.
Никаких новых публичных исключений и H76-кодов (0A-2.5; 0B).

| Ошибка | Где возникает | Что уже могло быть записано | ACK разрешён? | Следующее действие |
|---|---|---|---|---|
| `ValueError` (стандартный Python; Q4 + 0B) | ТОЛЬКО PRE-FLIGHT (§8.1): п.1 — объединённый suffix полностью пуст (Q4); п.5 — записи suffix не удовлетворяют контрактной форме 8-полевой огибающей (0B) | НИЧЕГО (pre-flight ДО фазы 1; ноль эффектов; generation не увеличивается) | НЕТ | flush отклонён как некорректный ВЫЗОВ; владелец исправляет вызов; повторный flush ЛЕГАЛЕН (in-process флаг НЕ ставится; состояние цикла не создавалось — 0B) |
| `SegmentOrderError` (H76-B-21N/22N) | ТОЛЬКО PRE-FLIGHT (0B §8.1 п.6–7): несмежные/несортированные `record_index` ЛЮБОГО из трёх suffix (PJ/EJ/AJ) в исходном порядке; несогласованность границы suffix с последними подтверждёнными границами | НИЧЕГО (вся валидация ДО первой записи; ноль эффектов) | НЕТ | цикл НЕ начат (ни одного артефакта нет); in-process флаг НЕ ставится (0B); владелец исправляет входные данные; повторный flush ЛЕГАЛЕН |
| `WriteOnceViolationError` (H76-B-26N; ERROR_FILE_EXISTS) | любой шаг записи сегмента/metadata/ACK при существующем имени (в т.ч. проигранная гонка, частичный файл финального имени, поверх-хвост после рестарта) | предыдущие артефакты фаз текущего цикла (0..3 шт.) + возможно частичный файл текущей фазы | НЕТ | цикл не завершён; хвост классифицирует R5 (N-02…N-15); авто-удаление/повтор ЗАПРЕЩЕНЫ |
| `StorageIOError` (IO/disk-full/WriteFile< len/FlushFileBuffers/CloseHandle) | любой шаг записи; чтения PRE-FLIGHT (голова ACK, metadata(K) для границ — §8.1 п.3/п.7) и чтения VERIFY-0 при IO-отказе | предыдущие артефакты фаз + возможно частичный файл финального имени (окно W-β, док. 3 §3.2) | НЕТ | fail-closed отказ цикла до ACK (RT-02); частичный файл остаётся; R5/BLOCKED-классификация; runbook RB-2 (владелец) |
| `VerifyFailedError` (H76-B-33N-контекст) | ТОЛЬКО фаза 5a: штамп/segment_digest/boundary/связи prev_* не сошлись; подмена любого артефакта до ACK | ВСЕ артефакты фаз 1–4 (сегменты, metadata) | НЕТ | ACK не пишется; цикл не завершён; подмена не исправляется и не удаляется (доказательство владельцу); R5/BLOCKED |
| `ChainCorruptionError` (H76-B-33N) | ТОЛЬКО невозможность разрешить предыдущую цепочку: PRE-FLIGHT резолюция подтверждённых границ (0B §8.1 п.7) / сборка prev-связей — metadata(G−1) отсутствует при G>1; его hash не разрешается; голова ACK нечитаема | НИЧЕГО (отказ ДО фазы 1) | НЕТ | цикл не начат; recovery-разбор (R5); владелец |
| `ChainGapError` / `ChainBranchError` (H76-B-33N) | `read_head`: разрыв/ветвление имен ACK-файлов, видимые на уровне головы (полная цепочка — R5) | НИЧЕГО | НЕТ | цикл не начат; R5; владелец |
| `AckStateUnprovableError` (H76-B-31N; существующий класс закрытой модели док. 4 §6 — «неподтверждённый хвост»; НЕ новый) | ТОЛЬКО pre-flight flush п.3 (0A-2.2): обнаружены артефакты-кандидаты следующего неподтверждённого поколения G (сегменты/metadata/ack G при голове K=G−1) — после рестарта/нового экземпляра | НИЧЕГО (остановка ДО любых записей) | НЕТ | остановка без записей; содержимое не читается для восстановления; ничего не удаляется/не исправляется/не переименовывается/не перезаписывается; сообщение о необходимости R5 recovery-разбора (N-02…N-15-класс док. 2 §8) |
| `UnfinishedCycleError` | ТОЛЬКО pre-flight flush п.2: повторный flush поверх незавершённого цикла текущего процесса/экземпляра (док. 4 §3; Q4 — пустой suffix под класс НЕ подпадает; флаг ставится ТОЛЬКО при отказе ПОСЛЕ начала записи цикла — pre-flight отказы флаг НЕ ставят, 0B §3) | состояние предыдущего незавершённого цикла (без изменений) | НЕТ | flush отклонён до фазы 1; recovery-разбор (R5) / корректный вызов владельцем |
| `UnknownArtifactError` (H76-B-28N) | `read_head`/пути записи: имя в `acks/` вне шаблона `ack-<G:06d>.json`, не-файл; witness-подобное имя | НИЧЕГО | НЕТ | цикл не начат; инвентарь владельцу (никакого авто-удаления; A-2/T-02) |
| `ConfirmedArtifactMissingError` (H76-B-32N) | VERIFY-0/сборка prev: артефакт, на который ссылается цепочка текущего цикла, отсутствует | предыдущие артефакты текущего цикла | НЕТ | цикл не завершён; R5 (N-13-класс); владелец |
| `PersistenceFormatError` (H76-B-01N) | сверка паспорта при построении пути (несовместимая schema_version/формат R3-C) | НИЧЕГО | НЕТ | отказ координатора при конструировании |
| `StorageUnavailableError` / домен недоступен (H76-B-37N) | любой первый доступ к том/путям | НИЧЕГО | НЕТ | отказ до фазы 1 |
| `RestoreRefusedError` / `RestoreDigestError` | НЕ возникают в R4 (restore-контракт R6) | — | — | зафиксированы для полноты закрытой модели |
| `StorageInitRefusedError` (H76-B-34N/B-35N) | НЕ возникает в R4 (R4 не инициализирует) | — | — | — |

Частичные состояния цикла (синтез док. 2 §8 N-01…N-17 к внутрицикловым
точкам; полная recovery-классификация — R5):

| Точка отказа | Артефакты G на диске | ACK | In-process R4 | При рестарте (R5-перспектива) |
|---|---|---|---|---|
| до фазы 1 (PRE-FLIGHT отказ — 0B) | нет | нет | цикл не начат; флаг НЕ ставится; повторный flush после исправления входа легален | N-01 (чистая граница) |
| до фазы 1 (PRE-FLIGHT хвост 0A-2.2, после рестарта) | артефакты-кандидаты G существовали ДО вызова (не созданы этим вызовом) | нет (новых записей нет) | цикл не начат; флаг НЕ ставится (0B) | pre-flight §8.1 п.3 → `AckStateUnprovableError` (H76-B-31N); классификация хвоста — R5 (N-02…N-15 → BLOCKED) |
| фаза 1/2/3 упала | 0..2 сегмента | нет | флаг; повтор → UnfinishedCycleError | N-02/N-03/N-04 → BLOCKED |
| фаза 4 упала | сегменты (0..3) | нет | флаг | N-05/N-06-класс → BLOCKED |
| 5a отклонил | сегменты+metadata | нет | флаг | N-06 → BLOCKED (metadata НЕ подтверждение) |
| 5b упал (частичный ack) | сегменты+metadata+частичный ack | нет | флаг | N-07(б) → BLOCKED |
| 5b успех | полный набор | ДА | FlushResult; флаг сброшен | N-08 → COMPLETE на G |

Никакой автоматической транзакции между журналами (L-3): подтверждение
— свойство storage-механизма (ACK), не межслойная транзакция.

---

## 10. ПОЛНЫЙ ТЕСТ-ПЛАН (`verification/h7_6_r4/`; pytest; привязка к требованиям)

Harness-конвенции — по прецеденту R3 (`verification/h7_6_r3/conftest.py`):
bootstrap sys.path; регистрация маркеров `h7_6_r4` и
`windows_integration`; переиспользование fault-injection seam R2
(`FakeWindowsApi` из `verification/h7_6_r2/conftest.py` через importlib
по явному пути — единый источник, нулевой дрейф); изоляция tmp_path;
никакой случайности; системное время тестами не используется. Нумерация
групп — по ТЗ R4 §10; для каждой группы указаны нормативное основание и
строки матрицы док. 7.

| # | Группа тестов | Нормативное основание | Требования док. 7 / ключевые ожидания |
|---|---|---|---|
| 1 | Позитивная запись каждого типа журнала (pj/ej/aj по отдельности) | док. 2 §6 фазы 1–3; Stage 0 §3.2 | M-04 (EJ-часть), M-05; verbatim-сегмент, корректные first/last/digest |
| 2 | Полный цикл PJ→EJ→AJ→METADATA→ACK (все три непустые) | B-1; док. 2 §6 | A-01; ack записан последним; порядок файлов по фазам (через состав артефактов, НЕ по mtime) |
| 3 | Единственный ACK в конце цикла; он же — единственное подтверждение | B-1; док. 2 §6 | A-01/A-02(R4-доля); ровно один ack-<G> за цикл; metadata не подтверждение (M-01-предпосылка) |
| 4 | Канонический JSON + `\n` | B-6; док. 2 §1 | байтовая проверка: canonical_json+«\n»; отказ на не-канонических байтах при перечитывании |
| 5 | Детерминированность байтов — ИСПРАВЛЕНО коррекцией 0A-2.1: сравниваются ТОЛЬКО артефакты, построенные ПРИ ИДЕНТИЧНЫХ условиях: одинаковый вход (те же verbatim-записи); одинаковое состояние предыдущей подтверждённой цепочки (те же фактические metadata(G−1)/ack(G−1)/предыдущие сегменты журнала); одинаковая generation; одинаковая конфигурация (та же раскладка D2, те же паспорта) — повторное построение документов в ИЗОЛИРОВАННЫХ тестовых хранилищах → канонические байты совпадают | B-2; док. 2 §9 п.6; ТЗ 0A 2.1 | отсутствие time/UUID-полей делает байты воспроизводимыми; ЗАПРЕЩЕНО сравнивать байты РАЗНЫХ поколений как условие детерминированности (разные G содержат разные flush_generation, prev-ссылки и границы — различия законны) |
| 6 | Write-once: повторная запись того же имени → `WriteOnceViolationError`; гонка двух создателей → ровно один успех | док. 3 §3.1; RAT-5 | W-01; T-W3-связка; CREATE_NEW-семантика |
| 7 | Запрет перезаписи/замены: нет путей os.replace/rename/temp в поставке (структурный grep + поведение) | A-1/A-2; док. 2 §9 п.9–10 | W-01 негатив; grep-контроль |
| 8 | Исходный порядок EJ: {1..7}-пример Correction B → конкатенация ровно 1..7 | B-2; Stage 0 §3.2 п.3 | M-04; перестановка не существует ни на шаге записи, ни чтения |
| 9 | PRE-FLIGHT отказы валидации входа (0B) — ДО любых записей, ноль эффектов, in-process флаг НЕ ставится, повторный flush после исправления входа ЛЕГАЛЕН: несмежные/несортированные record_index ЛЮБОГО suffix (PJ/EJ/AJ) → `SegmentOrderError`; несогласованность границы suffix с подтверждённой границей → `SegmentOrderError`; нарушение контрактной формы 8-полевой огибающей → `ValueError` | док. 4 §2; H76-B-21N; ТЗ 0B | M-06-предпосылка; fail-closed; ключевой кейс: нарушение порядка EJ при непустом suffix_pj обнаруживается pre-flight → PJ-сегмент НЕ записан (регрессия несогласованности ревизии 0A §8.2/§9) |
| 10 | Все допустимые варианты пустых дельт (7 комбинаций §8.5; каждая — с проверкой carry-forward/нулевой границы по утверждённой форме Q2 §6.6) + отказ {∅,∅,∅}: стандартный `ValueError` ДО фазы 1, ноль эффектов (нет сегментов/metadata/ACK), generation не увеличен, повторный flush после отказа легален (Q4) | док. 2 §6; ТЗ R4 §6; ТЗ 0A Q4/2.2-связь | пустая дельта → сегмента нет; boundary carry-forward/нулевая; фиктивных сегментов нет; для пустого вызова НЕ `UnfinishedCycleError` и НЕ новый тип |
| 11 | Цепочка metadata: prev-хеши разрешаются по фактическим файлам; G=1 → null | док. 2 §2 | M-02-предпосылка (полный гейт — R5) |
| 12 | Цепочка ACK: prev_ack_sha256 == ack_content_sha256(G−1); G=1 → null | док. 2 §3 | A-04-предпосылка (полный гейт — R5) |
| 13 | Отсутствующий предыдущий metadata при G>1 → `ChainCorruptionError` до записей | док. 4 §2; док. 6 §R4 negative | негатив док. 6 R4 |
| 14 | Отсутствующий предыдущий ACK при G>1 → `ChainCorruptionError` | док. 4 §2 | то же |
| 15 | VERIFY-0: подмена КАЖДОГО артефакта фаз 1–4 (сегмент pj/ej/aj, metadata) перед 5a → `VerifyFailedError`, ACK отсутствует | док. 2 §6 5a; док. 6 §R4 acceptance | fault-injection; подмена = байтовая правка файла между фазой и 5a |
| 16 | Отказ каждой фазы через fault injection (WriteFile< len, FlushFileBuffers-ошибка, ERROR_FILE_EXISTS, CloseHandle-ошибка — seam R2) | док. 3 §3.1; док. 6 §R4; ТЗ 0B | fail-closed; классификация ошибок §9 плана; отказ фазы происходит ПОСЛЕ начала записи → in-process флаг ставится, повторный flush → `UnfinishedCycleError` (явное отличие от pre-flight отказов группы 9 — 0B) |
| 17 | Отсутствие ACK после ЛЮБОГО отказа до успешного VERIFY-0+5b | док. 4 §2/§3; A-02; ТЗ 0B | группа 16×проверка acks/ пуст; pre-flight отказы (группы 9/10): acks/, journals/, metadata/ полностью без изменений (ноль эффектов — 0B) |
| 18 | Блокировка следующего цикла — ТРИ различаемых случая (0A-2.2 + 0B): (а) незавершённый цикл в текущем процессе → повторный flush `UnfinishedCycleError`; (б) незавершённый хвост после рестарта (новый экземпляр координатора поверх хранилища с артефактами-кандидатами G без ack-<G>) → pre-flight §8.1 п.3: `AckStateUnprovableError` ДО любых записей (acks/, journals/, metadata/ не изменяются; содержимое не читается; ничего не удаляется/не перезаписывается); (в) pre-flight отказ валидации входа (группа 9/10) НЕ блокирует следующий цикл: in-process флаг НЕ ставится, немедленный повторный flush с исправленными входными данными ЛЕГАЛЕН и завершает цикл (0B); write-once-отказ — только как defense-in-depth | док. 4 §3/§6; ТЗ R4 §8; ТЗ 0A 2.2; ТЗ 0B §3 | док. 6 §R4 negative; различение (а)/(б)/(в) проверяется явно |
| 19 | ≥50 последовательных циклов с валидацией цепочек (ack/metadata/segment, boundary монотонен) | док. 6 §R4 acceptance | «ack-цепочка валидна после N ≥ 50» |
| 20 | Отсутствие witness-полей и time-полей: схемы фиксированы; структурная невозможность (strict-парсер + схемы-контракты); segment v1 Mode N содержит РОВНО 14 полей — `storage_created_at_utc` ПОЛНОСТЬЮ ОТСУТСТВУЕТ (Q3, РЕШЕНО владельцем): не копируется из паспорта, появление любого time-поля в сегменте/metadata/ACK → отказ схемы/парсера; поле остаётся только в паспорте R3 (семиполевая схема v1, D3 — не меняется) | B-2/B-3; док. 2 §9 п.1–2; ТЗ 0A Q3; A-03 | S-07; witness-артефакт в дерево-зоне — вне R4-записи, тест структурного запрета |
| 21 | Структурный аудит запретов (grep-контроль поставки R4): нет open("w")/os.replace/rename/temp/uuid/random/time в путях артефактов; нет SQL; нет сети; нет брокера/исполнения | док. 2 §9; S-01/L-17 | negative док. 6 §R4; grep-набор как в R3-C |
| 22 | Защита от случайных импортов R5–R9: в `durable_persistence/flush/**` отсутствуют импорты recovery/replay/crosslayer/acceptance-модулей; токены R5 в production-коде отсутствуют | док. 6 §0; прецедент R3 | границы пакета |
| 23 | Регрессия R2 и R3: `python -m pytest verification/h7_6_r3 verification/h7_6_r2 -q` — все зелёные, число skipped без изменений | док. 6 §0 | protected integrity R2/R3 |
| 24 | Windows-only: реальные kernel32-интеграции с маркером `windows_integration` (REAL_WINDOWS_ONLY — SKIP вне Windows с явной причиной) | RAT-5; прецедент R2/R3 | W-01/W-04-связки; Linux-результаты НЕ заменяют (честный NOT RUN) |

Дополнительные инвариантные тесты (сквозные): S-02 (документация
однописателя; двойной координатор → отказ), RT-01 (нет API-путей
удаления подтверждённых), S-07 (grep: time-функции не влияют на
порядок/подтверждение), RT-02 (disk-full эмуляция → `StorageIOError`,
fail-closed до ACK). Запрет доказательства порядка по mtime: тесты
группы 2/19 сверяют состав и содержимое артефактов, mtime не читается
(B-2; док. 2 §9 п.2).

Критерии приёмки R4 (док. 6 §R4) покрыты группами: полный цикл — 2;
блокировка следующего цикла — 18; пустые дельты — 10; цепочка N≥50 —
19; VERIFY-0 fault-injection — 15; негативы (ack без metadata
структурно невозможен — фазовый порядок; metadata с несуществующим
prev — 13; write-once — 6/7; witness-поля невозможны структурно — 20).

---

## 11. ПЕРЕЧЕНЬ ИМПОРТОВ (закрытый список для `durable_persistence/flush/**`)

```python
# --- stdlib ---
import json, os
from typing import Any, Literal, Mapping, Optional, Sequence, Tuple

# --- принятый публичный базовый слой H2 (прецедент импортов R3) ---
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical import (
    canonical_json, canonical_sha256)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.persistence import (
    stamp_document, verify_document_stamp)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.immutability import (
    jsonable_copy)          # submodule-путь (F-6 сверки; верхний validators
                            # его не ре-экспортирует) — ТОЛЬКО если требуется
                            # разворачивание deep-frozen контейнеров

# --- R2 (платформа; только публичное использование) ---
from durable_persistence.platform.durable_write_once import durable_write_once
from durable_persistence.platform.errors import (
    PersistenceError, StorageIOError, WriteOnceViolationError)

# --- R3 (поверхность хранилища; D4 — без изменений) ---
from durable_persistence.storage.root import StorageRoot
from durable_persistence.storage.discovery import (
    DiscoveredStorage, discover_storage)
from durable_persistence.storage.errors import StorageError
from durable_persistence.storage.format_manifest import (
    ACKS_DIRNAME, INCIDENTS_DIRNAME, JOURNALS_DIRNAME, METADATA_DIRNAME,
    EXECUTION_JOURNAL_DIRNAME, POSITION_JOURNAL_DIRNAME,
    AUDIT_JOURNAL_DIRNAME)          # каталог-константы раскладки R3-C

# --- публичные read-only API слоёв-владельцев (композиции digest()) ---
from audit_ledger.dictionaries import LAYER_POSITION, LAYER_EXECUTION
from audit_ledger.reconcile import record_identity_for_digest
from audit_ledger.journal import journal_record_identity_payload
```

Запрещены (нормативное основание): любые импорты
`durable_persistence.recovery/**` (R5 не существует), replay/crosslayer
(R6/R7), любых приватных имён слоёв (`_records`, внутренние движки),
SQLite/бинарных форматов, сети, системного времени в артефактных путях
(B-2), `virtual_execution/virtual_position` ЗА пределами публичных
read-only (`all_records`) — записи в слои запрещены (док. 4 §0.2;
инверсия зависимостей).

---

## 12. СПИСОК РАЗРЕШЁННЫХ ФАЙЛОВ БУДУЩЕЙ РЕАЛИЗАЦИИ R4

```
durable_persistence/flush/__init__.py
durable_persistence/flush/serialization.py
durable_persistence/flush/errors.py
durable_persistence/flush/boundaries.py
durable_persistence/flush/journal_sources.py
durable_persistence/flush/segment_store.py
durable_persistence/flush/metadata_store.py
durable_persistence/flush/ack_store.py
durable_persistence/flush/verify0.py
durable_persistence/flush/coordinator.py
verification/h7_6_r4/__init__.py
verification/h7_6_r4/conftest.py
verification/h7_6_r4/test_serialization.py
verification/h7_6_r4/test_journal_sources.py
verification/h7_6_r4/test_segment_store.py
verification/h7_6_r4/test_metadata_store.py
verification/h7_6_r4/test_ack_store.py
verification/h7_6_r4/test_verify0.py
verification/h7_6_r4/test_coordinator_cycle.py
verification/h7_6_r4/test_empty_deltas.py
verification/h7_6_r4/test_chains.py
verification/h7_6_r4/test_fault_injection.py
verification/h7_6_r4/test_unfinished_cycle.py
verification/h7_6_r4/test_negative_constraints.py
verification/h7_6_r4/test_windows_integration.py
verification/h7_6_r4/R4_AUDIT_REPORT.md        (итоговый отчёт этапа)
```

Ничего сверх перечня (док. 6 §0: «новый пакет durable_persistence/**
(только если этап его касается); новые тесты
verification/h7_6_<stage>/**; НИЧЕГО больше»). Разбивка тест-файлов —
рабочая декомпозиция плана; нормативно обязательны группы §10.

---

## 13. ЗАЩИЩЁННЫЕ ПОВЕРХНОСТИ (не меняются РОВНО НИЧЕМ)

| Поверхность | Основание |
|---|---|
| `durable_persistence/platform/**` (R2) | док. 6 §0; ТЗ R4 §11 |
| `durable_persistence/storage/**` (R3/R3-B/R3-C) | док. 6 §0; D2/D3/D4 |
| `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/**` (H2 validators) | док. 6 §0 |
| `virtual_execution/**` (H7.5) | док. 6 §0; B-2 |
| `virtual_position/**` (H7.3.1) | док. 6 §0 |
| `audit_ledger/**` (H7.4) | док. 6 §0 |
| `execution_audit_glue/**`, `risk_gate/**`, `decision_*/**`, `signal_interpretation/**`, `runtime_orchestration/**` | док. 6 §0 |
| Stage 0 (14 документов `SAMSUNG_V4_STAGE_H7_6_PERSISTENCE/**`) | док. 6 §0 |
| Implementation Spec (пакет `SAMSUNG_V4_STAGE_H7_6_IMPLEMENTATION_SPEC/**`) | док. 6 §0 |
| Owner Ratification package | док. 6 §0 |
| Все существующие тесты и baseline'ы (`verification/h7_6_r2/**`, `verification/h7_6_r3/**`, h7_5 и ранее) | док. 6 §0 |
| Корневой `SHA256_MANIFEST.txt` и манифесты наборов | док. 6 §0 |
| Паспорт `storage_format.json` (семь полей, версия 1) | D3 владельца |

Контроль: до/после реализации — SHA-256 снимок защищённых поверхностей;
byte-identical проверка (diff пуст), кроме РОВНО новых файлов §12.
Изменение любого защищённого файла даже «ради удобства» — stop (§14).

---

## 14. STOP-CONDITIONS (ТЗ R4 §13; док. 6 таблица стоп-условий)

Реализация НЕ пишется и владелец получает точный конфликт, если:

1. обнаружено неразрешённое противоречие нормативных документов
   (неразрешённое = не закрыто решением владельца D1–D4 или
   ратификацией 2026-12-09);
2. невозможно однозначно определить схему segment/metadata/ACK
   (сейчас: схемы однозначны — док. 2 §2/§3, Stage 0 §3.2; открытые
   вопросы §15 НЕ затрагивают обязательные поля);
3. невозможно однозначно определить физическое отображение
   (сейчас: однозначно — D2 + §5);
4. R3 API не обеспечивает необходимую операцию без изменения
   защищённых файлов (сейчас: обеспечивает — §4.1);
5. невозможно реализовать VERIFY-0 без нарушения write-once
   (сейчас: VERIFY-0 — чтения и вычисления, ноль записей);
6. для реализации требуется R5–R9 (сейчас: не требуется; границы §3.3);
7. требуется изменение H2/R2/R3 (сейчас: не требуется);
8. обнаружено расхождение с решениями владельца D1–D4 или Q1–Q4
   (сейчас: не обнаружено; отображение, порядок, имена, нулевая
   граница, отсутствие time-полей и модель отказа на пустой suffix
   согласованы).
9. нарушение порядка фаз или ацикличности в ходе реализации
   (стоп-условие R4 док. 6).
10. любое фактическое расхождение кода с этой спецификацией,
    найденное при реализации → stop + отчёт владельцу (док. 8 §6.4;
    никакой «тихой» правки).

Действие по stop: остановка, точное описание конфликта со ссылками,
ожидание владельческого решения. Самостоятельное устранение запрещено.

---

## 15. ВОПРОСЫ ВЛАДЕЛЬЦА: РЕШЁННЫЕ (Q1–Q4 ТЗ 0A; решение 0B ТЗ 0B) И ОСТАЮЩИЕСЯ

### 15.1 Решены владельцем ОКОНЧАТЕЛЬНО (ТЗ 0A и ТЗ 0B, 2026-12-10;
дополнительного подтверждения не требуют; применены в тексте плана)

| # | Решение владельца (формулировка ТЗ 0A / ТЗ 0B) | Куда применено в плане |
|---|---|---|
| Q1 | `G` — номер flush generation, 6 цифр; `n` — номер сегмента журнала внутри поколения, 4 цифры; максимум один сегмент каждого журнала за поколение → `n = 0001` для каждого непустого сегмента; `journal_local_generation` — отдельный сквозной монотонный номер сегмента соответствующего журнала, увеличивается независимо от номера поколения и только при фактическом создании сегмента; пустая дельта НЕ увеличивает. Пример: `segment-000007-0001.json` → `segment-000008-0001.json`. Основание: Mode N Document 2 §1 и §6; Stage 0 §3.1–3.2 | §4.2 (write_segment), §5.1, §6.1 (п.5), §6.5, §10 гр. 1/8/19 (имена файлов и сквозная нумерация в ожиданиях) |
| Q2 | Нулевая граница журнала без единого подтверждённого сегмента — Metadata: `last_record_index = -1`, `last_segment_digest = null`; ACK confirmed_boundary: `last_record_index = -1`, `last_segment_name = null`, `last_segment_digest = null`; фиктивные сегменты НЕ создаются; строка `"GENESIS"` в metadata/ACK НЕ используется — она остаётся исключительно значением `prev_segment_digest` первого сегмента конкретного журнала | §6.1 (п.6), §6.2 (пример aj), §6.3 (пример aj), §6.6, §8.5, §10 гр. 10 |
| Q3 | Поле `storage_created_at_utc` ПОЛНОСТЬЮ ОТСУТСТВУЕТ в segment v1 Mode N: не копировать из паспорта, другие time-поля не добавлять; применяется более конкретная схема Mode N из Implementation Specification Document 2 (запрет временных полей в артефактах), общая схема Stage 0 в этой части НЕ применяется; `storage_created_at_utc` остаётся только в паспорте R3, если предусмотрено его семиполевой схемой (предусмотрено — факт. `_REQUIRED_KEYS`) | §2, §3.3, §3.4 (п.5), §6.1 (схема 14 полей + п.10), §10 гр. 20, §15.1 |
| Q4 | Полностью пустой suffix (все три дельты пусты): flush() отклоняет вызов ДО фазы 1; не создаёт сегментов/metadata/ACK; не изменяет состояние хранилища; не увеличивает generation. Ошибка — стандартный Python `ValueError` (нарушение предусловия вызова). `UnfinishedCycleError` для пустого suffix НЕ используется — он сохраняет исключительно исходный смысл (повторный flush поверх незавершённого цикла). Новый публичный тип ошибки и новый H76-код НЕ вводятся | §4.2 (flush), §8.1 (п.1), §8.4 (а), §8.5, §9, §10 гр. 10 |
| 0B | PRE-FLIGHT VALIDATION — единый блок обязательных проверок координатора ДО фазы 1 в фиксированном порядке: 1) непустой объединённый suffix (Q4); 2) отсутствие незавершённого in-process цикла; 3) отсутствие неподтверждённого хвоста на диске; 4) фиксация единого неизменяемого snapshot всех трёх suffix; 5) контрактная форма всех записей PJ/EJ/AJ; 6) исходный порядок и смежность record_index во всех трёх suffix; 7) согласованность границ suffix с последними подтверждёнными границами; 8) только после успешного прохождения всех проверок — фаза 1. Никакая сортировка/фильтрация/переупорядочивание записей не допускаются. Отказ любой pre-flight проверки: `SegmentOrderError` или соответствующая существующая ошибка контракта; ни один сегмент не записан; metadata не записана; ACK не записан; generation не увеличивается; in-process состояние незавершённого цикла НЕ устанавливается; повторный вызов после исправления входных данных разрешён. `UnfinishedCycleError` — только если запись цикла уже началась и затем произошёл отказ. SegmentStore может повторно проверять локальные инварианты как defense-in-depth, но обязательная проверка всех входных suffix — до первой записи | §3.2, §3.3, §4.2, §8.1, §8.2, §8.4, §9, §10 (гр. 9, 16, 17, 18), §15.1, §16 |

### 15.2 Остаются (зафиксированы; НЕ блокируют кодирование)

| # | Вопрос | Точная формулировка | Статус/действие |
|---|---|---|---|
| Q-5 | Приёмка наследует границу R3 | R3/R3-C не приняты до реального Windows-прогона владельца (R3-C audit; F-5 сверки); Windows-only тесты R4 останутся NOT RUN вне Windows | R4-отчёт фиксирует «Windows-only NOT RUN»; приёмка R4 — только после Windows-прогона владельцем |

Прочее зафиксировано без действий: удаление корневого дубликата отчёта
R3-C в HEAD `6af9433` (provenance — загрузка владельца; не влияет на код);
U1/U2/U9 остаются UNPROVEN (R4 никаких durability-заявлений не делает);
L-1 (PI-2 NOT COVERED) — гейты R4 не заявляют глобальный порядок.

---

## 16. ИТОГОВЫЙ СТАТУС ПЛАНА (после Task 0B)

* База ревизии Task 0B: `d06e6ed5469695e8671a01fd6ebf85f14182e58e`
  (фактический HEAD `origin/main`, подтверждён `git fetch` 2026-12-10;
  дельта к `e8ad900` — только загрузка владельцем ревизии Task 0A
  настоящего плана; production-код побайтово идентичен; регрессия
  R2/R3 на базе: 356 passed, 18 skipped; конфликтов нет — §1.1).
* Нормативные источники прочитаны, манифесты OK; решения владельца
  D1–D4 применены и прослежены к находкам F-1…F-4 сверки; решения
  владельца Q1–Q4 (ТЗ 0A) применены окончательно и прослежены в
  §15.1; обязательные коррекции 2.1–2.5 ТЗ 0A внесены (детерминизм
  теста §10-5; fail-closed pre-flight хвоста неподтверждённого
  поколения §8.1 п.3/§8.4/§9; полные примеры JSON §6.2/§6.3; точный
  перечень каталогов §5.1.1 — init 7 / целей записи R4 5 / терпимых 2;
  сверка закрытой модели ошибок §9 без новых публичных исключений и
  H76-кодов).
* Решение владельца ТЗ 0B — PRE-FLIGHT VALIDATION — применено
  СОГЛАСОВАННО во всех разделах плана: единый блок обязательных
  проверок всех трёх suffix до фазы 1 в фиксированном порядке
  (§8.1 п.1–8); фазы 1–3 пишут из зафиксированного snapshot без новых
  обязательных проверок входа, SegmentStore — только defense-in-depth
  (§8.2); проверка порядка EJ более НЕ описывается как происходящая
  «впервые после PJ»; отказы pre-flight — ноль эффектов, без
  установки in-process флага, с легальным повторным flush после
  исправления входа; `UnfinishedCycleError` — только после начала
  записи (§8.4; §9 — ValueError/SegmentOrderError/UnfinishedCycleError
  выверены; §10 гр. 9/16/17/18 согласованы, вкл. различение (а)/(б)/(в);
  §3.2, §3.3, §4.2 — ответственность координатора и API-докстринги).
* Архитектура, API, отображение, схемы, формулы, фазы, ошибки,
  тест-план, импорты, границы, стоп-условия — согласованы с
  первичными источниками И внутренне согласованы (несогласованность
  §8.2/§9/§10-9 устранена коррекцией 0B); STOP-условий на этапе
  плана НЕТ.
* Открытых вопросов, блокирующих кодирование, НЕТ (Q1–Q4 и 0B решены
  владельцем — §15.1; Q-5 — статусная фиксация приёмки, не
  архитектурный вопрос — §15.2).
* Код R4 НЕ написан; производственные файлы не изменялись; единственный
  изменённый файл настоящей задачи — настоящий план; реализационные
  тесты не создавались; commit/push/PR/merge не выполнялись.
* Главное правило соблюдено: сначала полностью согласованный план R4,
  затем отдельный аудит исправленного плана и отдельное разрешение
  владельца на реализацию.
