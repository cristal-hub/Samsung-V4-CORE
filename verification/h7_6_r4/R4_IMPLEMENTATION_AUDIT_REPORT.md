# SAMSUNG V4 CORE — H7.6 / R4 — ОТЧЁТ О РЕАЛИЗАЦИИ И АУДИТЕ
# R4_IMPLEMENTATION_AUDIT_REPORT.md
# FlushCoordinator + ACK_COMMIT (реализация R4 по принятому плану
# R4_IMPLEMENTATION_PLAN.md, ревизия Task 0B) + CORRECTION R4-A
# (СТРОГИЕ CANONICAL BYTES + ЗАКРЫТЫЕ СХЕМЫ MODE N v1)

**Проект:** SAMSUNG V4 CORE — H7.6
**Стадия:** R4 — Production implementation + isolated tests +
architecture verification (TASK R4-IMPLEMENTATION-01);
ЧАСТЬ II — CORRECTION R4-A (см. §20–§30 ниже)
**Дата:** 2026-12-10 (Europe/Moscow)
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.
**Статус:** РЕАЛИЗАЦИЯ ВЫПОЛНЕНА; CORRECTION R4-A ВЫПОЛНЕНА;
собственный набор R4 зелёный (210 passed + 45 новых тестов R4-A);
защищённые поверхности НЕ изменены (SHA-256-доказательство, §10/§29);
регрессия R2/R3 зелёная КРОМЕ тех же трёх структурных whitelist-тестов,
коллидирующих с владелец-авторизованным scope R4 (блокеры B-1/B-2/B-3
— §8/§17; отделённый владельческий вопрос по ТЗ R4-A §9).
**Исполнение:** GLM НЕ выполнял commit/push/PR/merge; все изменения
передаются владельцу (ZIP + перечень файлов — §13/§30).

---

## 1. BASELINE И GIT-СОСТОЯНИЕ

| Объект | Значение | Проверка |
|---|---|---|
| Ожидаемый владельцем baseline HEAD | `3406b39e635514ddd679f3f04944aef306e69a4d` | ТЗ R4-IMPLEMENTATION-01 |
| Фактический HEAD локального клона | `d06e6ed5469695e8671a01fd6ebf85f14182e58e` | `git rev-parse HEAD` |
| Единственное отличие рабочей копии от HEAD | `M verification/h7_6_r4/R4_IMPLEMENTATION_PLAN.md` (+261/−99) | `git status --short` — ровно один файл |
| Идентичность плана | план в рабочей копии ПОБАЙТОВО идентичен поставке `SAMSUNG_V4_H7_6_R4_TASK_0B_PLAN_CORRECTION.zip` (проверено diff — IDENTICAL) | побайтовое сравнение 2026-12-10 |

**Разрешение отклонения baseline (п. 1.3 ТЗ: «документально объяснить
безопасное отклонение»):** ожидаемый `3406b39` = `d06e6ed` + коммит
исправленной ревизии Task 0B плана (единственный файл). GLM не имеет
права создавать коммиты; локальная рабочая копия содержит РОВНО тот же
контент (`d06e6ed` + план Task 0B, побайтово = владельческой поставке).
Содержание деревьев ИДЕНТИЧНО; отличие — только метаданные коммита,
создать которые GLM запрещено. Производственный код, тесты и
нормативные документы между `d06e6ed` и ожидаемой базой не изменялись
(дельта `e8ad900 → d06e6ed` — ровно один файл плана, §1.1 плана).
**Конфликтующих изменений НЕТ; реализация построена на содержании,
идентичном `3406b39`.**

Прочие проверки п. 1 ТЗ:

| Проверка | Результат |
|---|---|
| `git status` до начала | чисто, кроме единственного файла плана (ревизия Task 0B, переданная владельцем ранее) |
| Чтение нормативных источников ПОЛНОСТЬЮ | R4_IMPLEMENTATION_PLAN.md (1499 строк); Stage 0 STORAGE_DESIGN §3.1–3.10; JOURNAL_OWNERSHIP §2/§8; SCHEMA_VERSIONING; SECURITY_AND_SAFETY_BOUNDARIES; CRASH_CONSISTENCY_MATRIX; Документы 1–8; Owner Ratification (док. 9); R2/R3 аудит-отчёты; R3-B/R3-C correction reports; R4_NORMATIVE_RECONCILIATION_REPORT |
| Фактические интерфейсы R2 по исходному коду | `durable_write_once(directory, filename, payload_bytes, *, _api=None, _clock=None) -> WriteOnceResult`; ошибки R2: `PersistenceError`/`StorageIOError(api_name, win32_code, target, step, attempts)`/`WriteOnceViolationError(win32_code, target)`; retry: транзиентные {32, 5}, backoff {50ms, 200ms}, deadline 15s; ERROR_FILE_EXISTS → WriteOnceViolationError без ретрая — подтверждено чтением `platform/durable_write_once.py`, `platform/errors.py`, `platform/retry.py`, `platform/ntfs.py` |
| Фактические интерфейсы R3 | `StorageRoot.from_path(directory, *, api=None)` (иммутабельная модель .path/.volume_root/.file_system; R3-A/R3-B границы); `discover_storage`; `DiscoveredStorage.manifest`; `init_storage(directory, *, mode, api=None)` (создаёт РОВНО 7 каталогов + паспорт; R3-C раскладка с acks/) — подтверждено чтением `storage/root.py`, `storage/discovery.py`, `storage/initialize.py`, `storage/format_manifest.py`, `storage/errors.py` |
| Композиции digest() источников | PJ/EJ — `record_identity_for_digest(LAYER_POSITION|LAYER_EXECUTION, r)` six-field (audit_ledger/reconcile.py); AJ — `journal_record_identity_payload(r)` (audit_ledger/journal.py); LAYER_* — audit_ledger/dictionaries.py; подтверждено чтением фактического кода |
| Канонизация/штамп H2 | `canonical_json` (sort_keys, компактные разделители, ensure_ascii, allow_nan=False); `stamp_document`/`verify_document_stamp` (content_sha256 = SHA-256 canonical JSON без штампа); `deep_freeze`/`jsonable_copy` — подтверждено чтением validators/canonical.py, persistence.py, immutability.py |
| Противоречие план ↔ нормативные документы | НЕ обнаружено (план ревизии 0B согласован; решения D1–D4, Q1–Q4, 0B применены как есть) |
| `durable_persistence/flush/` до начала | НЕ существовал (`git ls-tree HEAD durable_persistence/` = {__init__.py, platform/, storage/}) |

---

## 2. СОЗДАННЫЕ ФАЙЛЫ (РОВНО 25; перечень §12 плана + имя отчёта ТЗ)

Production-пакет `durable_persistence/flush/` (10 файлов):

| Файл | Компонент (план §3.1) |
|---|---|
| `durable_persistence/flush/__init__.py` | экспорт публичной поверхности; без side-effects |
| `durable_persistence/flush/serialization.py` | `canonical_bytes` (H2 canonical_json + `\n`, UTF-8); `parse_canonical_bytes` — строгий парсер (запрет дублей ключей, NaN/Infinity, trailing-данных; `\n`-терминатор обязателен) |
| `durable_persistence/flush/errors.py` | 11 классов = ДОБАВЛЕНИЯ закрытой модели документа 4 §6 (наследование PersistenceError R2) |
| `durable_persistence/flush/boundaries.py` | имена артефактов (закрытый перечень док. 2 §1.2); нулевая граница Q2; `resolve_confirmed_state` (ack K + metadata(K), hash-bind); `resolve_prev_segment_state` (Q1 + привязка к metadata(K)) |
| `durable_persistence/flush/journal_sources.py` | JournalSources (read-only; all_records/suffix_after, исходный порядок); 8-полевой валидатор огибающей; `deep_frozen_suffix` (snapshot) |
| `durable_persistence/flush/segment_store.py` | SegmentStore (фазы 1–3; РОВНО 14 полей сегмента; prev-цепочка "GENESIS"; journal_local_generation по Q1) |
| `durable_persistence/flush/metadata_store.py` | MetadataStore (фаза 4; схема док. 2 §2; carry-forward; prev_metadata_sha256 по фактическому файлу) |
| `durable_persistence/flush/ack_store.py` | AckStore: `read_head` (OD-NEW-1), `commit_ack` (фаза 5b; схема док. 2 §3; prev_ack_sha256) |
| `durable_persistence/flush/verify0.py` | VERIFY-0 (фаза 5a; перечитывание С ДИСКА; чек-лист §8.6 плана) |
| `durable_persistence/flush/coordinator.py` | FlushCoordinator: PRE-FLIGHT §8.1 п.1–8 (0B); фазы; in-process состояние; проверка паспорта при конструировании |

Тесты `verification/h7_6_r4/` (15 файлов):

`__init__.py`, `conftest.py` (harness: bootstrap sys.path; маркеры
`h7_6_r4`/`windows_integration`; переиспользование `FakeWindowsApi` из
`verification/h7_6_r2/conftest.py` через importlib — единый источник,
нулевой дрейф; изоляция tmp_path; фабрики хранилища/journal-double'ов/
координатора; честные формулы record_sha256 слоёв),
`test_serialization.py`, `test_journal_sources.py`,
`test_segment_store.py`, `test_metadata_store.py`,
`test_ack_store.py`, `test_verify0.py`, `test_coordinator_cycle.py`,
`test_empty_deltas.py`, `test_chains.py`, `test_fault_injection.py`,
`test_unfinished_cycle.py`, `test_negative_constraints.py`,
`test_windows_integration.py`, и настоящий отчёт
`R4_IMPLEMENTATION_AUDIT_REPORT.md` (имя по ТЗ §18; план §12 именовал
его `R4_AUDIT_REPORT.md` — применено имя ТЗ как приоритетное).

**Больше НИКАКИХ файлов не создано и не изменено** — SHA-256-доказательство §4.

---

## 3. АРХИТЕКТУРА РЕАЛИЗОВАННОГО R4

### 3.1 Схема полного flush-цикла (план §3.2/§8.1–8.2; документ 2 §6; B-1)

```
             suffix_pj / suffix_ej / suffix_aj (verbatim-аргументы flush)
                              │
        ┌─────────────────────▼───────────────────────────┐
        │ FlushCoordinator.flush(...)                     │
        │ PRE-FLIGHT VALIDATION (0B; §8.1 п.1–8, порядок  │
        │ фиксирован, отказ ЛЮБОЙ проверки — ноль         │
        │ эффектов, in-process флаг НЕ ставится):         │
        │  п.1 объединённый suffix непуст → иначе         │
        │     стандартный ValueError (Q4)                 │
        │  п.2 нет незавершённого цикла экземпляра →      │
        │     иначе UnfinishedCycleError                  │
        │  п.3 нет артефактов-кандидатов поколения        │
        │     G = read_head().last_ack_index + 1 → иначе  │
        │     AckStateUnprovableError (по именам, без     │
        │     чтения содержимого; R5 разбирает)           │
        │  п.4 фиксация ЕДИНОГО deep-frozen snapshot      │
        │  п.5 контрактная форма ВСЕХ записей (8-полевая  │
        │     огибающая) → иначе ValueError               │
        │  п.6 исходный порядок/смежность record_index    │
        │     ВСЕХ трёх suffix → иначе SegmentOrderError  │
        │  п.7 границы suffix vs подтверждённые границы   │
        │     (ack K + metadata(K), hash-bind; prev-      │
        │     связи сегментов к metadata(K)) → иначе      │
        │     SegmentOrderError / ChainCorruptionError    │
        │  п.8 только после всех проверок — фаза 1        │
        └───┬──────────┬──────────┬──────────┬───────────┘
            ▼          ▼          ▼          ▼
      Фаза 1 PJ   Фаза 2 EJ  Фаза 3 AJ  Фаза 4 METADATA
      SegmentStore SegmentStore SegmentStore MetadataStore
      (0/1 сегмент) (0/1, исходный (0/1)      (ВСЕГДА)
      journals/     порядок)                   metadata/
      position_journal/ journals/              metadata-<G>.json
      segment-<G>-0001.json execution_journal/ audit_journal/
            │           │           │           │
            └───────────┴─────┬─────┴───────────┘
                              ▼
        Фаза 5a VERIFY-0 (перечитывание С ДИСКА всех артефактов
        фаз 1–4: строгий парс canonical+\n; штамп H2 каждого
        сегмента; пересчёт segment_digest по композиции digest()
        ИСТОЧНИКА; boundary-цифры; carry-forward; prev-связи
        prev_metadata_sha256/prev_segment_digest/prev_ack_sha256;
        принадлежность циклу flush_generation == G; согласованность
        будущего ACK с metadata(G)) → отказ = VerifyFailedError
        (отсутствие артефакта цепочки = ConfirmedArtifactMissingError)
                              ▼
        Фаза 5b AckStore.commit_ack → acks/ack-<G:06d>.json через
        durable_write_once (CreateFileW(CREATE_NEW) → WriteFile
        (written==len) → FlushFileBuffers → CloseHandle)
        УСПЕШНЫЙ ВОЗВРАТ 5b = ЕДИНСТВЕННАЯ точка подтверждения
                              ▼
        FlushResult(generation, segments{pj,ej,aj}, ack_name)
        — возвращается ТОЛЬКО здесь; до этого успех НЕ заявляется
```

Каждый артефакт — canonical JSON + `\n`, UTF-8, write-once через
примитив R2; никакого rename/replace/temp/повторов (ТЗ §6.2/§8.3 плана);
конвейеризация фаз и циклов запрещена; следующий flush начинается
только после завершения ACK_COMMIT предыдущего (B-1).

### 3.2 Ключевые реализационные решения (прослежены к плану)

| Решение | Реализация | Основание |
|---|---|---|
| G = позиция ACK-цепочки | `AckStore.read_head()`: max по замкнутому шаблону `ack-<G:06d>.json`; пусто → 0; G = K+1 | док. 2 §4; OD-NEW-1 |
| prev-связи по фактическим файлам | `prev_metadata_sha256` = canonical_sha256(metadata-<G-1>.json с диска); `prev_ack_sha256` = hash ack-<G-1>.json; G=1 → null | док. 2 §2/§3; план §7.2 |
| `<n>` и journal_local_generation (Q1) | имя `segment-<G:06d>-0001.json`; `journal_local_generation` = предыдущий номер сегмента журнала + 1 (или 1), пустая дельта НЕ увеличивает; привязка к metadata(K).last_segment_digest | Q1; Stage 0 §3.1–3.2; план §6.5 |
| Сегмент РОВНО 14 полей | закрытый перечень SEGMENT_FIELDS; `storage_created_at_utc` ПОЛНОСТЬЮ ОТСУТСТВУЕТ; никаких time-полей | Q3; док. 2 §9 п.2; план §6.1 |
| Нулевая граница (Q2) | Metadata `{segments: [], last_record_index: -1, last_segment_digest: null}`; ACK `{last_record_index: -1, last_segment_name: null, last_segment_digest: null}`; "GENESIS" в metadata/ACK НЕ используется (только prev_segment_digest первого сегмента журнала) | Q2; план §6.6 |
| Пустой объединённый suffix (Q4) | стандартный ValueError в pre-flight п.1 ДО фазы 1; ноль эффектов | Q4; план §8.1 п.1 |
| segment_digest | PJ/EJ: `canonical_sha256([record_identity_for_digest(LAYER_POSITION|LAYER_EXECUTION, r)])`; AJ: `canonical_sha256([journal_record_identity_payload(r)])` — композиции digest() ИСТОЧНИКОВ, не изменены | Stage 0 §3.2 п.5; план §7.2 |
| Верbatim-записи | jsonable_copy разворачивает deep-frozen контейнеры слоёв без изменения содержимого/порядка; record_sha256/processing_timestamp не пересчитываются | B-2; план §6.1 п.1 |
| Snapshot (0B п.4) | `deep_frozen_suffix` = jsonable_copy + deep_freeze; все проверки п.5–7 и фазы 1–4 читают ТОЛЬКО snapshot | план §8.1 п.4; Stage 0 §3.3 |
| VERIFY-0 читает диск | Verify0.verify перечитывает metadata(G), metadata(G−1), ack(G−1), сегменты по перечню metadata(G); НОЛЬ записей (проверено тестом tree_snapshot до/после) | док. 2 §6 5a; план §8.6 |
| Однописатель (L-19) | без блокировок (никакой ложной видимости безопасности); конкурентный доступ вне v1; два экземпляра различаются через состояние диска (п.3 pre-flight) | план §3.4 п.1; S-02 |
| Паспорт при конструировании | `FlushCoordinator.__init__` читает/проверяет storage_format.json существующим слоем R3 (parse_manifest_bytes + validate_manifest_document); повреждение/несовместимость → PersistenceFormatError | план §9 (H76-B-01N) |

### 3.3 Поведение ACK_COMMIT

* ACK собирается строго по схеме документа 2 §3 (6 полей;
  `ack_index == flush_generation == G` — тождество при сборке;
  `metadata_content_sha256`; `confirmed_boundary` pj/ej/aj;
  `prev_ack_sha256`; witness_content_sha256 ОТСУТСТВУЕТ структурно;
  собственного хеша в документе нет).
* ACK записывается ТОЛЬКО после успешного возврата VERIFY-0.
* ACK_COMMIT считается завершённым ТОЛЬКО после успешного возврата
  `durable_write_once`; до этого: FlushResult не возвращается, успех
  не объявляется, следующий цикл не начинается.
* После успеха: `_unfinished_cycle` сброшен; FlushResult возвращён.

### 3.4 Реализация VERIFY-0 (чек-лист §8.6 плана — весь объём)

1. Существование + строгий парс всех артефактов фаз 1–4 поколения G
   (metadata(G) по обязательности; сегменты по перечню metadata(G);
   metadata(G−1), ack(G−1) по prev-связям; байты = canonical + `\n`).
2. `verify_document_stamp` каждого сегмента (H2; tamper-evidence).
3. Пересчёт `segment_digest` каждого сегмента по композиции digest()
   ИСТОЧНИКА; сверка с документом сегмента и с перечнем metadata(G);
   prev_segment_digest-цепочка с разрешением предыдущего сегмента
   журнала при G>1 (с привязкой к metadata(G−1).last_segment_digest;
   "GENESIS" для первого сегмента журнала).
4. Boundary-сверка: first_record_index сегмента == last_confirmed+1
   (по фактическому metadata(G−1); 0 при нулевой границе);
   смежность records внутри сегмента; last_record_index/
   last_segment_digest metadata(G) == фактическим цифрам сегмента;
   carry-forward пустых журналов == metadata(G−1) (или нулевая форма
   Q2 при G=1); согласованность будущего ACK с metadata(G) и
   carry-forward из ack(G−1).
5. Связи поколений: prev_metadata_sha256 == hash metadata(G−1)
   (null при G=1); prev_ack_sha256 будущего ACK == hash ack(G−1)
   (null при G=1); тождества ack_index == flush_generation.
6. Принадлежность циклу: все артефакты несут flush_generation == G.
7. ЛЮБОЙ отказ → VerifyFailedError (IO/неожиданный отказ →
   VerifyFailedError с сохранением причины); отсутствие артефакта, на
   который ссылается цепочка текущего цикла →
   ConfirmedArtifactMissingError (план §9: «одна ошибка — один смысл»).

ЗА пределами VERIFY-0 (не реализовано — вне объёма R4): EXG-3/
fill-пары/RESET-тройки (N6/R7), гейты N0–N7 (R5), per-record
record_sha256-сверка (N5/R6).

### 3.5 Обработка ошибок (закрытая модель документа 4 §6; план §9)

Классы `flush/errors.py` (все — наследники `PersistenceError` R2;
существующие классы R2/R3 НЕ изменены):

| Класс | Код | Где возникает в R4 |
|---|---|---|
| `SegmentOrderError` | H76-B-21N/22N | ТОЛЬКО pre-flight п.6–7 (+ defense-in-depth в SegmentStore) |
| `UnfinishedCycleError` | fail-closed | ТОЛЬКО pre-flight п.2 (повторный flush поверх незавершённого цикла) |
| `VerifyFailedError` | H76-B-33N-контекст | ТОЛЬКО фаза 5a |
| `ChainCorruptionError` | H76-B-33N | pre-flight п.7 / сборка prev-связей (metadata(G−1)/ack(G−1) отсутствуют/не читаются) |
| `ChainGapError` | H76-B-33N | read_head: разрыв на уровне головы |
| `ChainBranchError` | H76-B-33N | класс закрытой модели; в Mode N ветвление структурно невозможно (write-once имена) |
| `AckStateUnprovableError` | H76-B-31N | ТОЛЬКО pre-flight п.3 (хвост неподтверждённого поколения) |
| `UnknownArtifactError` | H76-B-28N | read_head: имя в acks/ вне шаблона/не-файл |
| `ConfirmedArtifactMissingError` | H76-B-32N | VERIFY-0/сборка prev: артефакт цепочки текущего цикла отсутствует |
| `PersistenceFormatError` | H76-B-01N | сверка паспорта при конструировании координатора |
| `StorageUnavailableError` | H76-B-37N | первый доступ к домену: нормативный каталог раскладки отсутствует/не каталог |

`ValueError` (стандартный Python) — ТОЛЬКО нарушения предусловия
ВЫЗОВА (Q4 пустой suffix; нарушение 8-полевой формы) — pre-flight,
ноль эффектов. `WriteOnceViolationError`/`StorageIOError` — передаются
из R2 как есть. Новых публичных исключений и новых H76-кодов НЕТ
(0A-2.5/0B). Restore*/StorageInitRefused в R4 НЕ создаются (план §9).

### 3.6 PRE-FLIGHT и нулевые побочные эффекты (0B)

* Все проверки п.1–7 выполняются ДО ПЕРВОЙ ЗАПИСИ одним блоком в
  фиксированном порядке; валидация ТОЛЬКО читает (никакой сортировки,
  фильтрации, переупорядочивания — тесты фиксируют отказ на
  несортированном входе).
* Отказ ЛЮБОЙ проверки: ни один сегмент/metadata/ACK не записан;
  generation не увеличивается; in-process флаг НЕ ставится; повторный
  flush после исправления входа ЛЕГАЛЕН и завершает цикл тем же G
  (тесты: tree_snapshot до/после — идентичен).
* Различение (а)/(б)/(в) блокировок — тест-группа 18: (а) in-process
  незавершённый цикл → UnfinishedCycleError; (б) хвост после рестарта →
  AckStateUnprovableError (ноль эффектов, содержимое не читается,
  ничего не удаляется/не перезаписывается); (в) pre-flight отказ
  валидации НЕ блокирует следующий цикл.
* Кейс 0B-регрессии: PJ корректен, EJ с ошибкой порядка, AJ корректен →
  PJ-сегмент НЕ записан (все три suffix проверены до первой записи).

---

## 4. ДОКАЗАТЕЛЬСТВО НЕИЗМЕННОСТИ ЗАЩИЩЁННЫХ ПОВЕРХНОСТЕЙ

Метод: SHA-256-снимок всех файлов `durable_persistence/**`,
`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/**`, `audit_ledger/**`,
`virtual_execution/**`, `virtual_position/**`, `verification/**`
(исключая __pycache__) ДО и ПОСЛЕ реализации.

| Метрика | Результат |
|---|---|
| Изменённые защищённые файлы | **0** |
| Удалённые защищённые файлы | **0** |
| Добавленные файлы | РОВНО 25 = перечень §2 (flush/ 10 + verification/h7_6_r4/ 15) |
| Stage 0 документы (14 файлов) | без изменений |
| Implementation Spec (документы 1–8 + манифест) | без изменений |
| Owner Ratification package | без изменений |
| Корневой SHA256_MANIFEST.txt | без изменений |
| Паспорт storage_format.json (семиполевая схема v1) | R4 читает, НЕ пишет (тест фиксирует байтовую идентичность паспорта до/после циклов) |
| `durable_persistence/platform/**` (R2) | побайтово идентичен |
| `durable_persistence/storage/**` (R3/R3-B/R3-C) | побайтово идентичен |
| H2 validators | побайтово идентичны |
| H7.3/H7.3.1/H7.4/H7.5 | побайтово идентичны |

---

## 5. РЕЗУЛЬТАТЫ ТЕСТОВЫХ ГРУПП (план §10, группы 1–24)

Прогон: Linux (POSIX), Python 3.12.16, pytest 9.0.2; seam R2 =
FakeWindowsApi (единый источник с R2/R3 harness — importlib по явному
пути); никакой случайности; системное время не используется; порядок
доказывается СОСТАВОМ артефактов (mtime не читается — B-2).

| # | Группа (план §10) | Тест-файл(ы) | Результат |
|---|---|---|---|
| 1 | Позитивная запись каждого типа журнала | test_segment_store (pj/ej/aj individually) | PASS |
| 2 | Полный цикл PJ→EJ→AJ→METADATA→ACK; ACK последним | test_coordinator_cycle (full_cycle, ack_is_written_last) | PASS |
| 3 | Единственный ACK; он же единственное подтверждение | test_coordinator_cycle; test_ack_store | PASS |
| 4 | Канонический JSON + `\n`; отказ на не-канонических байтах | test_serialization (13), test_segment_store (bytes) | PASS |
| 5 | Детерминизм байтов при идентичных условиях (0A-2.1); ЗАПРЕЩЕНО сравнивать разные поколения | test_coordinator_cycle (determinism), test_metadata_store, test_ack_store | PASS |
| 6 | Write-once: повторная запись → WriteOnceViolationError; гонка → ровно один успех | test_segment_store, test_metadata_store, test_ack_store, test_chains (branch-impossible) | PASS |
| 7 | Запрет перезаписи/замены: структурный grep + поведение | test_negative_constraints (AST/grep), test_fault_injection (no-rewrite) | PASS |
| 8 | Исходный порядок EJ ({1..7}-пример Correction B) | test_segment_store (verbatim_in_original_order) | PASS |
| 9 | PRE-FLIGHT отказы (0B): несмежные/несортированные ЛЮБОГО suffix; граница vs подтверждённая; форма → ValueError; ключевой кейс PJ-корректен/EJ-ошибка → PJ НЕ записан; ноль эффектов; флаг НЕ ставится; повторный flush легален | test_unfinished_cycle (группа 9, параметризовано pj/ej/aj) | PASS |
| 10 | Все 7 комбинаций пустых дельт + отказ {∅,∅,∅} (Q4): ValueError ДО фазы 1, ноль эффектов, generation не увеличен | test_empty_deltas (параметризовано 7 комбинаций) | PASS |
| 11 | Цепочка metadata: prev-хеши по фактическим файлам; G=1 → null | test_metadata_store, test_coordinator_cycle (chain_integrity) | PASS |
| 12 | Цепочка ACK: prev_ack_sha256 == hash(G−1); G=1 → null | test_ack_store, test_coordinator_cycle | PASS |
| 13 | Отсутствующий metadata(G−1) при G>1 → ChainCorruptionError до записей | test_chains, test_metadata_store | PASS |
| 14 | Отсутствующий ack(G−1) при G>1 → ChainCorruptionError/ChainGapError | test_chains (gap_at_head_level), test_ack_store | PASS |
| 15 | VERIFY-0: подмена КАЖДОГО артефакта (pj/ej/aj segment, metadata, prev metadata, ack predecessor, digest, boundary, generation, canonical bytes) → VerifyFailedError, ACK отсутствует; удалённый артефакт цепочки → ConfirmedArtifactMissingError | test_verify0 (12) | PASS |
| 16 | Fault injection каждой фазы (PJ/EJ/AJ/metadata/ACK write; VERIFY-0 read/digest) → fail-closed; in-process флаг; повтор → UnfinishedCycleError | test_fault_injection (параметризовано 5 фаз + VERIFY-0 ×2) | PASS |
| 17 | Отсутствие ACK после ЛЮБОГО отказа до успешного VERIFY-0+5b; pre-flight отказы: acks/journals/metadata без изменений | test_fault_injection (no_false_success), test_unfinished_cycle (tree_snapshot) | PASS |
| 18 | Блокировка следующего цикла — три различаемых случая (а)/(б)/(в) | test_unfinished_cycle (case_a/b/c), test_chains (tail) | PASS |
| 19 | ≥50 последовательных поколений: монотонность G; локальные счётчики; цепочки; без overwrite; без неучтённых артефактов | test_coordinator_cycle (long_run_fifty_generations) | PASS |
| 20 | Отсутствие witness/time-полей: segment РОВНО 14 полей; storage_created_at_utc ПОЛНОСТЬЮ отсутствует (Q3); "GENESIS" только в prev_segment_digest | test_negative_constraints (writers, genesis), test_verify0 (negative в VERIFY-0) | PASS |
| 21 | Структурный аудит запретов (grep-контроль поставки R4: код без комментариев/docstrings) | test_negative_constraints (13 паттернов) | PASS |
| 22 | Защита от импортов R5–R9; закрытый список импортов плана §11; никаких приватных API слоёв | test_negative_constraints (imports) | PASS |
| 23 | Регрессия R2+R3 | см. §7 | 353 passed, 3 failed (блокеры B-1/B-2/B-3 §8/§17), 18 skipped |
| 24 | Windows-only (REAL_WINDOWS_ONLY, маркер windows_integration) | test_windows_integration (3) | SKIP на Linux — честный NOT RUN (§6) |

Дополнительные инвариантные тесты плана: S-02 (однописатель: без
блокировок; различение экземпляров через состояние диска) — PASS;
RT-01 (нет API-путей удаления подтверждённых) — PASS (grep os.remove/
unlink/rmtree в коде — 0); S-07 (time-функции не влияют на порядок —
grep datetime/time в коде — 0) — PASS; RT-02 (disk-full эмуляция →
StorageIOError, fail-closed до ACK) — PASS (fault injection write_file).

---

## 6. LINUX И WINDOWS РЕЗУЛЬТАТЫ (честное разделение; ТЗ §15)

| Набор | Linux | REAL Windows |
|---|---|---|
| R4 функциональные тесты (165) | **165 passed** (FakeWindowsApi fault-injection seam — детерминированная модель kernel32 поверх реальной локальной ФС) | NOT RUN |
| R4 windows_integration (3: полный цикл, write-once отказ, цепочка двух поколений через реальный kernel32) | **3 SKIP** с явной причиной REAL_WINDOWS_ONLY | NOT RUN (требуется запуск владельцем на Windows) |
| R2/R3 (374) | 353 passed / 3 failed (блокеры §17) / 18 SKIP (REAL_WINDOWS_ONLY) | NOT RUN — отдельное обязательство владельца (Q-5 плана) |

**Никакой Linux-прогон не выдаётся за Windows-приёмку.** Windows-only
тесты R4 помечены `windows_integration` + `skipif(os.name != "nt")` и
доступны владельцу для запуска; mock НЕ подменяет реальную Windows-
интеграцию. R2/R3 Windows acceptance остаётся отдельным обязательным
условием (план §15.2 Q-5).

---

## 7. РЕГРЕССИЯ ЗАЩИЩЁННЫХ НАБОРОВ (Phase F)

| Набор | Результат |
|---|---|
| `verification/h7_6_r3` + `verification/h7_6_r2` | **353 passed, 3 failed, 18 skipped** (baseline плана §1.3: 356 passed, 18 skipped — дельта РОВНО 3 структурных теста, §8) |
| H2 `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests` | **159 passed, 1 skipped** |
| audit_ledger/tests | **145 passed** |
| virtual_execution/tests | **312 passed** |
| virtual_position/tests | **207 passed** |
| decision_stream/tests | **62 passed** |
| signal_interpretation/tests | **53 passed** |
| risk_gate/tests | **93 passed** |
| decision_engine/tests | **180 passed** |
| runtime_orchestration/tests | **85 passed** |
| execution_audit_glue/tests | **54 passed** |
| verification/h7_5_gate2_pre/tests | **89 passed** |
| candidate/tests | collection error `ModuleNotFoundError: No module named 'main'` — ПРЕДВАРУЮЩИЙ отказ, НЕ связан с R4 (воспроизводится на нетронутой базе `h76_r4b_ws`; suite ссылается на отсутствующий в репозитории модуль `main` — кандидат-эпоха) |

Итого по доступным наборам: **1739 passed, 4 skipped/1 skipped-H2**;
единственные отказы — 3 структурных whitelist-теста R2/R3 (§8) и
предварительный collection-отказ candidate (вне R4).

---

## 8. АНАЛИЗ ТРЁХ ОТКАЗОВ РЕГРЕССИИ R2/R3 (полные блокеры — §17)

Каждый отказ — структурный whitelist-тест, зафиксировавший состояние
пакета `durable_persistence/` НА МОМЕНТ R3. R4 владелец-авторизован
добавить `durable_persistence/flush/**` (план §12; документ 6 §0:
«новый пакет durable_persistence/** (только если этап его касается)»).
Тесты НЕ изменялись (запрещено ТЗ §2.2/§16); коллизия задокументирована.

| Тест | Ожидание теста | Факт после R4 | Намерение теста | Коллизия |
|---|---|---|---|---|
| `h7_6_r3 ... test_no_future_stage_directories_created` | `os.listdir(durable_persistence)` == `["platform", "storage"]` | `["flush", "platform", "storage"]` | «R3 не создал каталогов будущих стадий (recovery/restore/...)» | whitelist заморожен на R3-эпоху; `flush/` — НЕ будущая стадия, а владелец-авторизованный пакет R4 (план §12). Намерение НЕ нарушено: никаких recovery/restore/rotation-каталогов не создано |
| `h7_6_r3 ... test_no_trading_or_broker_imports` | durable_persistence НЕ импортирует `audit_ledger` (в списке FORBIDDEN_TRADING_IMPORT_ROOTS) | `flush/segment_store.py`, `flush/verify0.py` импортируют `audit_ledger.dictionaries/reconcile/journal` | «durable_persistence не содержит торговой логики» | план §11 (закрытый список импортов R4) ЯВНО предписывает импорт композиций digest() ИСТОЧНИКОВ из audit_ledger (Stage 0 §3.2 п.5: segment_digest по композиции digest() источника; формулы не изменяются). Импорты — read-only публичные функции хеширования, НЕ торговая логика. Намерение НЕ нарушено |
| `h7_6_r2 ... test_boundary_no_recovery_in_r2` | durable_persistence НЕ содержит токены RECOVERY_COMPLETE/RECOVERY_BLOCKED/recovery_session/H76-B-33N/H76-B-31N/verify_gate | `flush/errors.py` (docstrings классов закрытой модели), `flush/boundaries.py`, `flush/coordinator.py`, `flush/ack_store.py` содержат коды H76-B-31N/33N как НОРМАТИВНУЮ трассировку закрытой модели документа 4 §6 и плана §9 | «R2 не содержит recovery-механики и её имитации» | коды — ДОКУМЕНТАЦИЯ закрытой модели ошибок (владелец-ратифицированной), а не recovery-механика; recovery-классификации/авто-исправления в R4 НЕТ (тесты групп 16–18 фиксируют отсутствие любого авто-поведения). Намерение НЕ нарушено |

Демонстрация сохранности НАМЕРЕНИЙ (все три негативных инварианта
проверены собственными тестами R4): никаких каталогов/модулей
recovery/replay/restore не создано (grep импортов — 0); торговых
импортов нет (только 4 read-only композиции digest из audit_ledger);
recovery-механики нет (никаких auto-retry/auto-delete/auto-repair —
fault-injection тесты). Коллизия — ТОЛЬКО в буквальных whitelist,
замороженных до появления R4.

---

## 9. СТРУКТУРНЫЙ / SECURITY AUDIT (ТЗ §14 — все 16 пунктов)

| # | Проверка | Результат |
|---|---|---|
| 1 | Нет live-order API | PASS: grep place_order/execute_order/broker/live_order/trading_api — 0 |
| 2 | Нет broker execution | PASS (то же) |
| 3 | Нет автозапуска торговли | PASS: пакет не имеет входных точек запуска; импорт без side-effects |
| 4 | Нет импортов R5–R9 | PASS: grep recovery/replay/crosslayer/acceptance/virtual_*/execution_audit_glue в import-строках — 0 (тест 22) |
| 5 | Нет recovery-классификации | PASS: хвост → AckStateUnprovableError без чтения содержимого/классификации (тест 18(б), chains) |
| 6 | Нет удаления частичных артефактов | PASS: grep os.remove/os.unlink/rmtree в коде — 0; fault-тесты: частичные файлы остаются |
| 7 | Нет overwrite | PASS: R2 CREATE_NEW; тест write-once/гонка; AST-запрет вызовов replace/rename/remove/unlink/truncate |
| 8 | Нет обхода R2 write-once | PASS: все записи — ТОЛЬКО durable_write_once (3 writer-модуля); AST: open() только с mode "rb" |
| 9 | Нет изменения R3 | PASS: SHA-256 §4 |
| 10 | Нет изменения H2 | PASS: SHA-256 §4 |
| 11 | Нет изменения защищённых стадий | PASS: SHA-256 §4 |
| 12 | Нет Witness | PASS: witness-подобные имена в acks/ → UnknownArtifactError; witness-полей в схемах нет структурно; grep witness в writer-модулях — 0 |
| 13 | Нет временных полей в сегментах (Mode N) | PASS: segment РОВНО 14 полей; storage_created_at_utc отсутствует (Q3); VERIFY-0 отклоняет появление поля |
| 14 | Нет недокументированных полей manifest | PASS: паспорт не изменяется; семиполевая схема R3-C валидируется при конструировании |
| 15 | Нет сортировки входных suffix | PASS: pre-flight отклоняет несортированный вход (SegmentOrderError); jsonable_copy/deep_freeze сохраняют порядок; sorted() в коде — только для имён файлов/составов Mapping |
| 16 | Нет выдачи успеха до ACK | PASS: FlushResult возвращается только после успешного 5b (тест); fault-тесты: ни один отказ не вернул результат |

Дополнительно: R2 negative structural tests продолжают проходить для
platform/** (R2-запреты recovery-поверхности не нарушены — отказ
test_boundary_no_recovery_in_r2 вызван ТОЛЬКО документационными кодами
H76-B-31N/33N в НОВЫХ файлах flush/, см. §8); RT-02 disk-full →
StorageIOError; S-02 однописатель без ложных блокировок.

---

## 10. ИЗВЕСТНЫЕ ОГРАНИЧЕНИЯ

1. **Windows-only тесты NOT RUN** (3 теста R4 + 18 R2/R3) — требуется
   реальный запуск владельцем на Windows (Q-5 плана; честный SKIP).
2. **Namespace durability — UNPROVEN (U9)**: R4 никаких durability-
   заявлений не делает; запись через R2 как есть (W-γ; R8-B вне scope).
3. **Однописатель (L-19/S-02)**: конкурентный доступ вне v1; R4 не
   реализует блокировки (документировано тестом); защита от
   проигранных гонок — write-once (CREATE_NEW) как последний рубеж.
4. **Объём pre-flight п.3**: проверка кандидатов — ПО ИМЕНАМ поколения
   G = head+1; артефакты поколений > G (внешняя порча) выявляются
   гейтом N4 при recovery (R5) — узкий scope по плану §8.1 п.3.
5. **Полная непрерывность ACK-цепочки 1..K** — гейт N2 (R5); R4
   проверяет голову и её непосредственного предшественника
   (read_head; разрыв на уровне головы → ChainGapError).
6. **VERIFY-0 не проверяет существование ВСЕХ исторических сегментов**
   (только цикла G + разрешение prev-сегмента каждого журнала) — полная
   инвентаризация — N4 (R5).
7. **flush_after_recovery НЕ реализован** (требует RecoveryOutcome —
   R5; план §4.2 примечание).
8. **Имя отчёта**: план §12 — `R4_AUDIT_REPORT.md`; ТЗ §18 —
   `R4_IMPLEMENTATION_AUDIT_REPORT.md`; применено имя ТЗ.

---

## 11. НЕУСТРАНЁННЫЕ БЛОКЕРЫ (честный отчёт владельцу)

**B-1 — `h7_6_r3/test_negative_constraints.py::
TestStructuralNoFutureStages::test_no_future_stage_directories_created`**
 whitelist `["platform", "storage"]` vs владелец-авторизованный пакет
 `flush/`. Рекомендация владельцу: владелец-коррекция whitelist до
 `["flush", "platform", "storage"]` (или фильтрация будущих стадий по
 явному закрытому перечню будущих имён: recovery/restore/rotation/
 truncation/witness) — следующим авторизованным correction-этапом; GLM
 тест не менял (запрещено).

**B-2 — `h7_6_r3/test_negative_constraints.py::
TestStructuralNoFutureStages::test_no_trading_or_broker_imports`**
 `audit_ledger` в FORBIDDEN_TRADING_IMPORT_ROOTS vs план §11 (закрытый
 список импортов R4: композиции digest() ИСТОЧНИКОВ). Рекомендация:
 исключение для read-only композиций `audit_ledger.dictionaries/
 reconcile/journal/model` (не торговая логика; формулы источников не
 изменяются — Stage 0 §3.2 п.5) — владелец-коррекцией.

**B-3 — `h7_6_r2/test_negative_constraints.py::
TestTW7ExternalModificationContext::test_boundary_no_recovery_in_r2`**
 grep-токены H76-B-31N/H76-B-33N/RECOVERY_* vs документация закрытой
 модели ошибок (документ 4 §6) в docstrings `flush/**`. Рекомендация:
 сузить скан токенов до `durable_persistence/platform/**` (исходное
 намерение «R2 не содержит recovery-механики») либо исключить
 документационные коды закрытой модели — владелец-коррекцией.

Все три коллизии НЕ нарушают намерений тестов (§8); функциональная
регрессия R2/R3 (353 теста) зелёная. Изменение любого из трёх тестов
самим GLM ЗАПРЕЩЕНО ТЗ (§2.2/§16) — решения за владельцем.

---

## 12. СООТВЕТСТВИЕ КРИТЕРИЯМ ЗАВЕРШЕНИЯ (ТЗ §20)

| Критерий | Статус |
|---|---|
| Полный цикл работает | ДА (тесты групп 1–3, 19) |
| ACK всегда последний | ДА (фазовый порядок; тест ack_is_written_last) |
| ACK отсутствует при любом отказе до успешного commit | ДА (группа 17: 5 фаз отказа + VERIFY-0 ×2) |
| VERIFY-0 действительно проверяет записанные байты | ДА (перечитывание с диска; tamper-тесты группы 15; read-only-тест) |
| PRE-FLIGHT выполняет все проверки до первой записи | ДА (группа 9 + ключевой кейс PJ/EJ/AJ; ноль эффектов tree_snapshot) |
| Нет частичного успеха | ДА (FlushResult только после 5b) |
| Нет overwrite | ДА (CREATE_NEW; тесты 6/7) |
| Нет автоматического recovery | ДА (группы 16–18: никаких auto-retry/delete/repair) |
| R2/R3 не изменены | ДА (SHA-256 §4) |
| Защищённые регрессии зелёные | ЧАСТИЧНО: 353/356 функциональных зелёные; 3 структурных whitelist-теста коллидируют с владелец-авторизованным scope R4 — блокеры B-1/B-2/B-3 (§11), тесты GLM не менял |
| Все тесты честно классифицированы по платформам | ДА (§6; Windows NOT RUN явно) |

**Итоговый статус: R4 реализован и проверен в полном объёме ТЗ;
завершение требует владельческого разбора трёх структурных whitelist-
блокеров (§11) и реального Windows-прогона. Главный принцип соблюдён:
честный отчёт вместо формально зелёных тестов.**

---

## 13. GIT / ПОСТАВКА

* commit/push/PR/merge НЕ выполнялись.
* Изменения передаются владельцем через ZIP (только новые файлы R4,
  без .git/__pycache__/.pytest_cache/venv; архив распаковывается
  непосредственно в корень репозитория) + перечень файлов архива.
* Рабочая копия исполнителя: `/home/z/my-project/work/h76_r4_impl_ws`
  (HEAD `d06e6ed` + план Task 0B + 25 новых файлов).

---
---

# ЧАСТЬ II — CORRECTION R4-A: СТРОГИЕ CANONICAL BYTES + ЗАКРЫТЫЕ СХЕМЫ
# MODE N v1 (ТЗ CORRECTION R4-A, baseline 127ee6b1)

## 20. BASELINE И ИТОГОВЫЙ HEAD РАБОЧЕЙ КОПИИ (ТЗ R4-A §10 п.1)

| Объект | Значение | Проверка |
|---|---|---|
| Ожидаемый владельцем baseline HEAD | `127ee6b1e58ee3c2fdfa97cae1c074a8f1151ab5` | ТЗ CORRECTION R4-A §1 |
| Фактический HEAD рабочей копии | `127ee6b1e58ee3c2fdfa97cae1c074a8f1151ab5` | `git rev-parse HEAD` — СОВПАДАЕТ ПОБАЙТОВО |
| Происхождение рабочей копии | свежий клон `https://github.com/cristal-hub/Samsung-V4-CORE.git` + checkout `127ee6b1`; `git status --porcelain` до начала работ — ЧИСТ | 2026-12-10 |
| Реконсиляция с предыдущей реализацией | дельта `d06e6ed → 127ee6b1` (локально измеренная) = РОВНО поставка R4-IMPLEMENTATION-01: 10 модулей `durable_persistence/flush/`, `R4_IMPLEMENTATION_AUDIT_REPORT.md`, ревизия `R4_IMPLEMENTATION_PLAN.md`, 14 тестовых файлов + conftest + `__init__` — все файлы ПОБАЙТОВО идентичны локальной поставке R4-01 (`diff -r --brief` — 0 расхождений) | ТЗ R4-A §1 п.3: отклонений baseline НЕТ — сверка выполнена ДО начала работ |
| Итоговое состояние рабочей копии | HEAD `127ee6b1` (не изменялся) + 10 изменённых/новых файлов в разрешённых путях (§21) | `git status --porcelain` |

Прочие проверки ТЗ R4-A §1:

| Проверка | Результат |
|---|---|
| Текущая реализация R4 прочитана ПОЛНОСТЬЮ | все 10 модулей `durable_persistence/flush/`; тестовый набор `verification/h7_6_r4/` |
| Нормативные источники прочитаны ПОЛНОСТЬЮ | MODE_N_ACK_AND_METADATA_PROTOCOL.md (документ 2, §1–§10); H7_6_API_AND_DATA_CONTRACTS.md (документ 4, §6 — закрытая модель ошибок); R4_IMPLEMENTATION_PLAN.md §6 (схемы), §7.1 (canonical bytes), §8.6 (VERIFY-0), §9 (модель ошибок); H2 validators/canonical.py + validators/persistence.py (по исходному коду) |
| Нормативных противоречий НЕ обнаружено | STOP-условие §11 ТЗ R4-A не активировалось; архитектурные решения за владельца вне объёма НЕ принимались |

## 21. ТОЧНЫЙ СПИСОК ИЗМЕНЁННЫХ ФАЙЛОВ (ТЗ R4-A §10 п.2)

Ровно 11 файлов (10 в ZIP поставки + 1 отчёт; НИКАКИЕ другие пути не
затронуты — `git status --porcelain` + SHA-256-доказательство §29):

| # | Файл | Статус | Суть изменения |
|---|---|---|---|
| 1 | `durable_persistence/flush/serialization.py` | изменён (+53/−7) | ЗАДАЧА A: побайтовая проверка каноничности в `parse_canonical_bytes` (§22) |
| 2 | `durable_persistence/flush/schemas.py` | НОВЫЙ (397 строк) | внутренний модуль закрытых схем Mode N v1 (разрешён ТЗ R4-A §2 п.4): константы полей + три валидатора (§23) |
| 3 | `durable_persistence/flush/verify0.py` | изменён (+119/−34) | ЗАДАЧИ B/C/D: закрытые схемы segment/metadata/ack во всех точках VERIFY-0 (§23) |
| 4 | `durable_persistence/flush/boundaries.py` | изменён (+45/−2) | ЗАДАЧИ C/D: закрытые схемы для ПРЕДЫДУЩИХ подтверждённых документов (§24) |
| 5 | `durable_persistence/flush/ack_store.py` | изменён (+84/−12) | ЗАДАЧА D: закрытая схема ACK во ВСЕХ точках чтения + defense-in-depth перед записью (§23.4) |
| 6 | `durable_persistence/flush/metadata_store.py` | изменён (+51/−21) | ЗАДАЧА C: единый источник METADATA_FIELDS (реэкспорт, публичный API сохранён) + defense-in-depth перед записью |
| 7 | `verification/h7_6_r4/test_canonical_strictness.py` | НОВЫЙ (12 тестов) | ТЗ R4-A §8.1 |
| 8 | `verification/h7_6_r4/test_closed_schemas.py` | НОВЫЙ (33 теста) | ТЗ R4-A §8.2–8.4 + дрейф-гварды |
| 9 | `verification/h7_6_r4/test_ack_store.py` | изменён (1 тест) | механическая адаптация байтов `test_read_head_gap_visible_at_head_level` к строгому парсеру (§26.4) |
| 10 | `verification/h7_6_r4/test_negative_constraints.py` | изменён (+1 строка) | `"schemas.py"` добавлен в `PRODUCTION_FILES` структурного grep-аудита — новый модуль под тем же структурным контролем |
| 11 | `verification/h7_6_r4/R4_IMPLEMENTATION_AUDIT_REPORT.md` | изменён | настоящий отчёт (ЧАСТЬ II) |

Публичный API R4 НЕ изменён: `flush/__init__.py` не тронут (`__all__`
— те же 28 имён; тест `test_flush_surface_exports_only_documented_api`
зелёный); константы `METADATA_FIELDS`/`ACK_FIELDS` остаются
импортируемыми из `metadata_store`/`ack_store` (теперь реэкспорт из
`schemas.py` — единственный источник); перечни полей сегмента остаются
в `segment_store.py` (файл ЗАЩИЩЁН и не изменялся).

## 22. ЧТО ИЗМЕНЕНО В CANONICAL PARSER (ТЗ R4-A §10 п.3)

`durable_persistence/flush/serialization.py::parse_canonical_bytes` —
после ВСЕХ прежних строгих проверок (вход bytes; UTF-8; ровно один
финальный `\n`; запрет внутренних `\n`; запрет дублирующихся ключей;
запрет NaN/Infinity; отказ на trailing-данных; корневой JSON-объект)
добавлена финальная ПОБАЙТОВАЯ проверка каноничности
(ТЗ R4-A §3):

```
canonical = canonical_bytes(document)   # существующий H2 canonical_json + "\n"
if canonical != bytes(raw):
    raise ValueError("artifact bytes are not the exact H2 canonical encoding ...")
```

* Сравнение ПОБАЙТОВОЕ: `canonical_bytes(parsed_document) ==
  original_raw_bytes` — дословно формула ТЗ R4-A §3.
* Используется СУЩЕСТВУЮЩИЙ `canonical_bytes` (H2
  `canonical_json`: sort_keys, компактные разделители, ensure_ascii,
  allow_nan=False) — алгоритм H2 НЕ копируется, собственной
  альтернативной канонизации НЕ вводится (ТЗ R4-A §3 «Не копировать
  алгоритм H2. Использовать существующий canonical_json через текущий
  canonical_bytes»).
* Отказ повторной сериализации (напр., переполнение float → inf,
  отбракованный validate_json_value) — тоже ValueError (fail-closed).
* Тем самым парсер ОБЯЗАН отклонять: пробелы/отступы, отсутствующие
  в H2 canonical JSON; неправильный порядок ключей; неканонические
  разделители; альтернативное представление Unicode (литеральный
  UTF-8 вне \uXXXX-экранирования ensure_ascii); иные формы чисел
  (`1e2`, `1.50`, `-0`, `0.10`); leading/trailing whitespace;
  любые другие parseable-но-неканонические байты.
* Все прежние ограничения СОХРАНЕНЫ (перечень выше); все прежние
  точки вызова получают строгость автоматически (verify0, boundaries,
  ack_store — единственные потребители `parse_canonical_bytes`,
  ВНЕ flush-пакета потребителей НЕТ — проверено grep по репозиторию).

## 23. ГДЕ ПРОВЕРЯЕТСЯ ТОЧНАЯ СХЕМА SEGMENT/METADATA/ACK (ТЗ R4-A §10 п.4)

Единый источник — внутренний модуль `durable_persistence/flush/schemas.py`
(листовой; НЕ импортирует другие модули flush-пакета — циклы импорта
исключены; константы `SEGMENT_FIELDS` остаются в защищённом
`segment_store.py` и передаются валидатору параметром `segment_fields`).
Каждый валидатор поднимает ValueError с точным описанием нарушения;
перевод в закрытую модель ошибок — обязанность вызывающего (план §9;
новых публичных исключений НЕТ — ТЗ R4-A §7).

### 23.1 Segment v1 — ЗАКРЫТАЯ 14-полевая схема (ТЗ R4-A §4, ЗАДАЧА B)

Точка: `Verify0._verify_journal` (verify0.py) — СРАЗУ ПОСЛЕ строгого
парса, ДО любой дальнейшей проверки документа (до H2-штампа):
`validate_segment_schema(document, segment_fields=SEGMENT_FIELDS)` →
отказ → `VerifyFailedError` («segment violates the closed segment v1
schema (exactly 14 fields): …»).

Проверяется:
* точное совпадение множества ключей с `SEGMENT_FIELDS` (РОВНО 14) —
  отсутствие ЛЮБЫХ дополнительных и пропущенных полей (включая
  `storage_created_at_utc` и любые time/UUID/witness-поля — их
  появление структурно невозможно);
* `segment_schema_version == 1` (int, bool НЕ маскирует);
* корректные типы и положительные значения generation-счётчиков:
  `journal_local_generation` ≥ 1, `flush_generation` ≥ 1 (int, без
  bool);
* типы границ: `first_record_index`/`last_record_index` ≥ 0 (int,
  без bool); `record_count` ≥ 1; `records` — непустой список объектов;
* закрытые словари `journal_id` ∈ {POSITION_JOURNAL, EXECUTION_JOURNAL,
  AUDIT_JOURNAL}, `flush_phase` ∈ {PJ, EJ, AJ};
* digest-поля: `first/last_record_sha256`, `segment_digest`,
  `content_sha256` — hex64; `prev_segment_digest` — «GENESIS» или
  hex64 (Stage 0 §3.2 п.6; единственное использование «GENESIS»);
* 8-полевая verbatim-огибающая КАЖДОЙ записи (JOURNAL_OWNERSHIP §2):
  прежняя проверка точного состава заменена на ПОЛНУЮ
  `validate_record_envelope` (та же проверка состава + типы значений:
  record_index — int без bool, kind/source — str,
  runtime_instance_id/event_time/processing_timestamp — str или None,
  record_sha256 — hex64 слоя, payload — JSON-значение).
* ВСЕ прежние проверки СОХРАНЕНЫ (H2-штамп verify_document_stamp,
  пересчёт segment_digest по композиции digest() ИСТОЧНИКА,
  envelope/границы/смежность, prev_segment_digest-цепочка,
  carry-forward, принадлежность циклу) — ничего не удалено.
* Дополнительно (ТЗ R4-A §11 «все предыдущие подтверждённые документы
  проходят те же строгие проверки»): предыдущий ПОДТВЕРЖДЁННЫЙ сегмент
  цепочки журнала проверяется той же закрытой схемой в
  `boundaries.resolve_prev_segment_state` → `ChainCorruptionError`.

### 23.2 Metadata v1 — ЗАКРЫТАЯ 4-полевая схема (ТЗ R4-A §5, ЗАДАЧА C)

Валидатор `validate_metadata_schema` (schemas.py). Точки применения:
1. Новый metadata(G) в VERIFY-0: `Verify0._verify` — сразу после
   парса, ДО дальнейших проверок → `VerifyFailedError`.
2. ПРЕДЫДУЩИЙ подтверждённый metadata(K) при разрешении цепочки:
   `boundaries.read_confirmed_metadata_document` → `ChainCorruptionError`
   (через него читаются: pre-flight резолюция границ
   `resolve_confirmed_state`, prev-связь `MetadataStore.write_metadata`,
   резолюция prev-сегментов `resolve_prev_segment_state`).
3. VERIFY-0 читает metadata(G-1) собственной точкой
   `Verify0._read_previous_metadata` → `VerifyFailedError`.
4. Defense-in-depth записи: `MetadataStore.write_metadata` проверяет
   собранный документ ДО `durable_write_once` → ValueError (R4 никогда
   не записывает schema-невалидный metadata; запись НЕ выполняется).

Проверяется: ровно 4 поля верхнего уровня (`meta_schema_version`,
`flush_generation`, `prev_metadata_sha256`, `journals`) — точное
множество, никаких дополнительных/пропущенных; `meta_schema_version ==
1` (без bool); `flush_generation` — положительный int (без bool);
`prev_metadata_sha256` — null при G=1 / hex64 при G>1; `journals` —
РОВНО ключи pj/ej/aj; запись журнала — РОВНО {segments,
last_record_index, last_segment_digest}; segments — список 0/1
элементов (D1); `last_record_index` — int без bool, ≥ -1;
`last_segment_digest` — null ТОГДА И ТОЛЬКО ТОГДА, когда граница
нулевая (−1, Q2), иначе hex64 (carry-forward/сегмент цикла); перечень
сегмента при нулевой границе — противоречие → отказ; запись сегмента
— РОВНО {segment_name, segment_digest, first_record_index,
last_record_index} с типами (name — непустая строка, digest — hex64,
границы — int ≥ 0 без bool). ВСЕ правила carry-forward и нулевой
границы Q2 СОХРАНЕНЫ (проверки `_verify_carry_forward`,
`zero_metadata_journal_entry` — без изменений).

### 23.3 ACK v1 — ЗАКРЫТАЯ 6-полевая схема (ТЗ R4-A §6, ЗАДАЧА D)

Валидатор `validate_ack_schema(document, expected_generation)`
(schemas.py). Применяется во ВСЕХ точках, где R4 использует ранее
записанный ACK как подтверждённый артефакт:

| # | Точка | Файл | Ожидаемое поколение | Ошибка |
|---|---|---|---|---|
| 1 | `AckStore.read_head()` (голова цепочки) | ack_store.py | head_index (из имени файла) | ChainCorruptionError — ПОСЛЕ проверки разрыва по именам (ChainGapError сохраняет приоритет) |
| 2 | Чтение предыдущего ACK для `prev_ack_sha256`: `AckStore.resolve_prev_ack_sha256` | ack_store.py | generation − 1 | ChainCorruptionError |
| 3 | Чтение предыдущего ACK при сборке ACK_COMMIT: `AckStore.commit_ack` | ack_store.py | generation − 1 | ChainCorruptionError |
| 4 | `resolve_confirmed_state()` (резолюция подтверждённого состояния, pre-flight §8.1 п.7) | boundaries.py | last_ack_index | ChainCorruptionError |
| 5 | Проверка предыдущего ACK в VERIFY-0: `Verify0._verify_prev_ack` | verify0.py | generation − 1 | VerifyFailedError |
| 6 | Carry-forward имён сегментов в VERIFY-0: `Verify0._carried_segment_names` (читает ack(G−1)) | verify0.py | generation − 1 | VerifyFailedError |
| 7 | Defense-in-depth записи: собранный ACK перед `durable_write_once` | ack_store.py | generation | ValueError (ничего не записывается) |

Обязательные инварианты (ТЗ R4-A §6): точное множество РОВНО 6 полей
(`ack_schema_version`, `ack_index`, `flush_generation`,
`metadata_content_sha256`, `confirmed_boundary`, `prev_ack_sha256`) —
дополнительные поля (включая witness-подобные) не принимаются даже
при корректных остальных значениях; `ack_schema_version == 1` (без
bool); `ack_index == flush_generation == expected_generation`
(тождество документ 2 §3); `metadata_content_sha256` — hex64;
`prev_ack_sha256` — null для G=1, hex64 для G>1; `confirmed_boundary`
— РОВНО ключи pj/ej/aj; запись границы — РОВНО {last_record_index,
last_segment_name, last_segment_digest}; `last_record_index` — int
(bool НЕ допускается), ≥ −1; `last_segment_name`/`last_segment_digest`
— строка или null СОГЛАСНО правилам Q2/carry-forward: null тогда и
только тогда, когда `last_record_index == −1` (нулевая граница), иначе
имя — непустая строка, digest — hex64. Witness НЕ введён.

## 24. ГДЕ ПРОВЕРЯЕТСЯ СХЕМА ПРЕДЫДУЩИХ ПОДТВЕРЖДЁННЫХ ДОКУМЕНТОВ (ТЗ R4-A §10 п.5)

| Документ | Точки чтения | Валидатор | Ошибка |
|---|---|---|---|
| metadata(K) подтверждённый | `read_confirmed_metadata_document` (boundaries.py) — потребители: pre-flight `resolve_confirmed_state`; prev-связь `MetadataStore.write_metadata`; `resolve_prev_segment_state` (confirmed_metadata=None) | `validate_metadata_schema` | ChainCorruptionError |
| metadata(G−1) в VERIFY-0 | `Verify0._read_previous_metadata` | `validate_metadata_schema` | VerifyFailedError |
| ACK-голова K | `AckStore.read_head`; `resolve_confirmed_state` | `validate_ack_schema` | ChainCorruptionError |
| ACK(G−1) предыдущий | `resolve_prev_ack_sha256`; `commit_ack`; `Verify0._verify_prev_ack`; `Verify0._carried_segment_names` | `validate_ack_schema` | ChainCorruptionError / VerifyFailedError |
| предыдущий ПОДТВЕРЖДЁННЫЙ сегмент журнала | `resolve_prev_segment_state` (boundaries.py) | `validate_segment_schema` | ChainCorruptionError |

Принцип: НИ ОДИН ранее записанный артефакт не используется как
подтверждённое состояние без прохождения закрытой схемы своего
поколения v1.

## 25. ЕДИНАЯ КЛАССИФИКАЦИЯ ОТКАЗОВ (ТЗ R4-A §7 — СОХРАНЕНА)

Закрытая модель ошибок R4 НЕ расширена:
* ValueError — нарушение предусловия вызова (как прежде; плюс новый
  случай: defense-in-depth отказ сборки segment/metadata/ACK перед
  записью — R4 никогда не записывает schema-невалидный артефакт);
* ChainCorruptionError — неразрешимая/повреждённая предыдущая
  подтверждённая цепочка (теперь и при нарушении ЗАКРЫТОЙ СХЕМЫ
  подтверждённых metadata/ACK/segment предыдущих поколений —
  «предыдущая цепочка не разрешается», план §9);
* VerifyFailedError — нарушение схемы/canonical bytes при VERIFY-0
  (текущий цикл и предыдущие документы в фазе 5a);
* ConfirmedArtifactMissingError — без изменений;
* НИКАКИХ новых публичных исключений, НИКАКИХ новых H76-кодов;
  `flush/errors.py` НЕ изменялся; ошибка схемы НИКОГДА не маскируется
  как успешная проверка; auto-retry/auto-repair/auto-delete/rename/
  overwrite/recovery НЕ добавлены (проверено структурным grep-набором —
  §9 плана, тесты группы 21 зелёные).

## 26. НОВЫЕ ТЕСТЫ И ИХ РЕЗУЛЬТАТЫ (ТЗ R4-A §10 п.6; §8 ТЗ)

### 26.1 `test_canonical_strictness.py` — 12 тестов (ТЗ R4-A §8.1)

| Тест | Покрывает |
|---|---|
| `test_canonical_bytes_pass_the_strict_parser` | ПОЗИТИВ: корректные байты canonical_bytes (unicode, вложенность, float, bool, big int) проходят парсер |
| `test_full_artifact_bytes_from_real_flush_pass_parser` | байты РЕАЛЬНЫХ артефактов цикла (metadata/ack/сегмент) проходят строгий парсер |
| `test_parser_rejects_space_after_separator` | JSON с пробелами в разделителях |
| `test_parser_rejects_indentation_and_multiline` | JSON с отступами/переносами/табуляциями |
| `test_parser_rejects_wrong_key_order` | неправильный порядок ключей (+ позитив: каноническая форма того же документа проходит) |
| `test_parser_rejects_alternative_unicode_representation` | альтернативное Unicode-представление (литеральный UTF-8) |
| `test_parser_rejects_alternative_unicode_escaped_vs_literal_nested` | смешанный документ: не-ASCII в одном поле |
| `test_parser_rejects_non_canonical_numeric_forms` | `1e2`, `1E2`, `1.50`, `-0`, `0.10`, `100.000` |
| `test_parser_rejects_leading_and_trailing_whitespace` | пробельные обрамления |
| `test_parser_rejects_parseable_but_non_canonical_nested_forms` | `{ }`, `[1, 2]`, `\/`, `\u0061` |
| `test_parser_byte_comparison_is_exact_even_for_equal_semantics` | побайтовая точность при семантическом равенстве |
| `test_strict_parser_rejects_non_canonical_bytes_of_tampered_artifact` | подмена неканоническими байтами |

### 26.2 `test_closed_schemas.py` — 33 теста (ТЗ R4-A §8.2–8.4)

Дрейф-гварды и позитив (5): идентичность перечней schemas↔stores;
ровно 14 нормативных полей сегмента; закрытые словари journal_id/
flush_phase; закрытые составы записей; РЕАЛЬНЫЕ документы циклов G=1..2
проходят все три закрытые схемы.

Segment v1 (7): дополнительное поле + ПРАВИЛЬНО пересчитанный H2-штамп →
VerifyFailedError по СХЕМЕ (§8.2 ключевой сценарий); отсутствие
обязательного поля (journal_local_generation) с пересчитанным штампом;
time-поле storage_created_at_utc; witness-подобное поле; дополнительное
поле внутри verbatim-записи (8-полевая огибающая); матрица типов
валидатора (24 случая: bool-маскировка int, неположительные счётчики,
не-hex64 digest-поля, GENESIS-форма prev_segment_digest, лишнее/
пропущенное поле, неполный segment_fields).

Metadata v1 (8): §8.3 ключевой сценарий — дополнительное поле с
РАССЧАННЫМ ДЛЯ ИЗМЕНЁННОГО ДОКУМЕНТА ожидаемым canonical content hash →
VERIFY-0 всё равно отклоняет ПО СХЕМЕ; предыдущий подтверждённый
metadata с дополнительным полем → ChainCorruptionError в pre-flight
(ноль эффектов, флаг НЕ ставится); схема предыдущего metadata во ВСЕХ
точках чтения (read_confirmed_metadata_document, write_metadata
prev-связь, resolve_prev_segment_state); неизвестный/отсутствующий
ключ journals; лишнее/отсутствующее поле записи журнала; лишнее поле
записи сегмента; матрица типов (bool-маскировка, Q2-согласованность
нулевой границы, −1 с перечнем сегментов, 2 записи в segments);
prev_metadata_sha256 не-hex64 при G>1.

ACK v1 (13): §8.4 ключевой сценарий — дополнительное поле ACK, когда
hash предыдущего ACK рассчитан УЖЕ для изменённого документа →
VerifyFailedError по СХЕМЕ; дополнительное поле (witness-подобное) на
read_head; отсутствующее обязательное поле; неверный ack_schema_version
(2/True/"1"/null); нарушение тождества ack_index == flush_generation;
лишний ключ confirmed_boundary («xj»); дополнительное поле записи
границы; матрица типов (bool-маскировка last_record_index, «0»-строка,
не-строка last_segment_name, не-hex64 digest, null-имя при index ≥ 0,
не-null имя при нулевой границе, не-hex64 metadata_content_sha256,
не-hex64/null prev_ack_sha256, hex64 prev при G=1); prev_ack_sha256
null при G>1; схема ACK во ВСЕХ точках подтверждённого состояния
(read_head, resolve_prev_ack_sha256, resolve_confirmed_state, flush
pre-flight с нулём эффектов, commit_ack prev-чтение); prev-ACK в
VERIFY-0; write-side защита commit_ack (Q2-нарушающая граница не
записывается); сводка «НИ ОДИН schema-нарушающий ACK не становится
подтверждённым состоянием» (4 мутации × 3 точки потребления).

### 26.3 Результат

`verification/h7_6_r4/test_canonical_strictness.py` — 12 passed;
`verification/h7_6_r4/test_closed_schemas.py` — 33 passed.

### 26.4 Механическая адаптация одного прежнего теста (задокументирована)

`test_ack_store.py::test_read_head_gap_visible_at_head_level` — тест
писал головной ACK-файл РУЧНО сконструированными байтами
`{"ack_schema_version":1,"ack_index":2,"flush_generation":2}` (порядок
ключей НЕ канонический). Новый строгий парсер (ТЗ R4-A §3) отклоняет
эти байты ДО проверки разрыва. Цель теста (ChainGapError — разрыв
серии, видимый на уровне головы) СОХРАНЕНА: байты заменены на ТОЧНО
канонические `{"ack_index":2,"ack_schema_version":1,"flush_generation":2}`
(тот же документ; sort_keys-порядок H2); семантика «разрыв по именам
проверяется read_head до schema-проверки содержимого головы» — без
изменений производства. Ни один другой прежний тест не требовал
изменений; ВСЕ прежние позитивные тесты зелёные (§27).

## 27. ПОЛНЫЙ РЕЗУЛЬТАТ НАБОРА R4 (ТЗ R4-A §10 п.7)

```
python3 -m pytest verification/h7_6_r4 -q
210 passed, 3 skipped in 2.23s
```

* 165 прежних тестов R4-01 — ВСЕ зелёные (сохранены: PRE-FLIGHT,
  fault injection, write-once, цепочки, VERIFY-0, 50 поколений,
  незавершённые циклы, пустые дельты, негативные структурные
  ограничения);
* 45 новых тестов R4-A (§26) — ВСЕ зелёные;
* 3 skipped — ТОЛЬКО `test_windows_integration.py` (REAL_WINDOWS_ONLY;
  §28).

## 28. РЕГРЕССИЯ R2/R3 И REAL_WINDOWS_ONLY (ТЗ R4-A §10 п.8–9)

R2/R3 regression (ТЗ R4-A §10 п.8):

```
python3 -m pytest verification/h7_6_r2 verification/h7_6_r3 -q
3 failed, 353 passed, 18 skipped in 1.18s
```

ЕДИНСТВЕННЫЕ 3 отказа — ТЕ ЖЕ САМЫЕ структурные whitelist-коллизии
B-1/B-2/B-3, зафиксированные в ЧАСТИ I (§8/§17) и ПРИЗНАННЫЕ владельцем
отдельным владельческим вопросом (ТЗ R4-A §9: «Три уже зафиксированных
структурных whitelist-коллизии остаются отдельным владельческим
вопросом»). Сверка с baseline: ПОБАЙТОВО тот же набор из 3 тестов
(`test_boundary_no_recovery_in_r2`; `test_no_future_stage_directories_
created`; `test_no_trading_or_broker_imports`) — НИ ОДНОГО нового
отказа регрессия R4-A не принесла. Детальный разбор (намерение
whitelist-тестов НЕ нарушено) — ЧАСТЬ I §8/§17 без изменений.

Полное дерево верификации (дополнительно, сверх ТЗ):

```
python3 -m pytest verification/h7_6_r2 verification/h7_6_r3 \
                   verification/h7_6_r4 verification/h7_5_gate2_pre -q
3 failed, 652 passed, 21 skipped in 9.09s
```

(те же 3 известных отказа; h7_5_gate2_pre — 42 passed, 0 failed).

REAL_WINDOWS_ONLY (ТЗ R4-A §10 п.9): **NOT RUN** — исполнение на
Linux (Python 3.12.16); 3 теста
`verification/h7_6_r4/test_windows_integration.py` пропущены маркером
`windows_integration` (os.name != 'nt') с явной причиной
REAL_WINDOWS_ONLY; фактический результат на реальном Windows —
отдельное обязательство владельца (прецедент ЧАСТИ I §6).

## 29. ПОДТВЕРЖДЕНИЕ НЕИЗМЕННОСТИ ЗАЩИЩЁННЫХ ФАЙЛОВ (ТЗ R4-A §10 п.10)

Механическая побайтовая сверка РАБОЧЕЙ КОПИИ с git HEAD
`127ee6b1e58ee3c2fdfa97cae1c074a8f1151ab5` (скрипт-доказательство:
git ls-tree HEAD + git hash-object каждого файла):

| Поверхность | Файлов сверено | Расхождений |
|---|---|---|
| `durable_persistence/platform/**` (R2) | в составе 784 | 0 |
| `durable_persistence/storage/**` (R3) | в составе 784 | 0 |
| `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/**` (H2 validators — не изменяются) | в составе 784 | 0 |
| `01_DOCUMENTATION/**` (Stage 0, Implementation Specification, Owner Ratification, H2–H7.5) | в составе 784 | 0 |
| `verification/h7_6_r2/**`, `verification/h7_6_r3/**`, `verification/h7_5_gate2_pre/**` (старые тесты) | в составе 784 | 0 |
| `audit_ledger/**`, `virtual_execution/**`, `virtual_position/**`, `decision_engine/**`, `decision_stream/**`, `risk_gate/**`, `signal_interpretation/**`, `runtime_orchestration/**`, `execution_audit_glue/**`, `candidate/**` (стратегическая/торговая логика и слои) | в составе 784 | 0 |
| **ИТОГО защищённых файлов сверено с HEAD** | **784** | **0** |

Изменённые/новые файлы рабочей копии — РОВНО 10 из перечня §21
(отчёт — 11-й, обновлён этим же изменением); файлов вне разрешённого
списка ТЗ R4-A §2 — 0. `flush/coordinator.py`, `flush/segment_store.py`,
`flush/journal_sources.py`, `flush/errors.py`, `flush/__init__.py` —
НЕ изменялись.

## 30. ПОСТАВКА (ТЗ R4-A §10; ZIP)

* commit/push/PR/merge НЕ выполнялись.
* ZIP: `SAMSUNG_V4_H7_6_R4_CORRECTION_A.zip` — ТОЛЬКО новые/изменённые
  файлы R4 (РОВНО 11 файлов §21, включая обновлённый настоящий отчёт;
  полный перечень архива — `R4_A_CORRECTION_ZIP_FILELIST.txt`); БЕЗ полного
  репозитория; БЕЗ `.git`, `__pycache__`, `.pytest_cache`, `venv`;
  архив распаковывается НЕПОСРЕДСТВЕННО в корень репозитория; БЕЗ
  wrapper-папок; НЕИЗМЕНЁННЫЕ файлы в архив НЕ включены.
* Рабочая копия исполнителя: `/home/z/my-project/work/h76_r4a_ws`
  (HEAD `127ee6b1` + перечисленные изменения).

## 31. СООТВЕТСТВИЕ КРИТЕРИЯМ ЗАВЕРШЕНИЯ (ТЗ R4-A §11)

| Критерий | Статус |
|---|---|
| Парсер действительно принимает только точные H2 canonical bytes | ВЫПОЛНЕНО (§22; 12 тестов §26.1) |
| Segment v1 проверяется по закрытой 14-полевой схеме | ВЫПОЛНЕНО (§23.1) |
| Metadata v1 проверяется по закрытой 4-полевой схеме | ВЫПОЛНЕНО (§23.2) |
| ACK v1 проверяется по закрытой 6-полевой схеме | ВЫПОЛНЕНО (§23.3) |
| Все предыдущие подтверждённые документы проходят те же строгие проверки | ВЫПОЛНЕНО (§24) |
| Тесты доказывают отказ даже при корректно пересчитанных хешах изменённых документов | ВЫПОЛНЕНО (§26.2: пересчитанный H2-штамп сегмента; пересчитанный canonical content hash metadata; пересчитанный hash предыдущего ACK) |
| Существующий протокол flush и ACK_COMMIT НЕ изменён | ВЫПОЛНЕНО: `coordinator.py` НЕ изменялся; порядок фаз/PRE-FLIGHT/VERIFY-0/ACK_COMMIT — прежние; публичный API прежний |
| R2/R3 и все защищённые стадии нетронуты | ВЫПОЛНЕНО (§29: 784 файла, 0 расхождений) |
| Нормативных противоречий НЕ обнаружено / R5 не начата | ВЫПОЛНЕНО; recovery/replay/restore/retention/rotation/truncation/Witness НЕ добавлены |
