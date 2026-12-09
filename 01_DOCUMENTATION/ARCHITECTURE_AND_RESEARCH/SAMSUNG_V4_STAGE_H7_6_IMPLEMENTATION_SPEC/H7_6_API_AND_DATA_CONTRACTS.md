# SAMSUNG V4 CORE — H7.6 — IMPLEMENTATION SPECIFICATION
# H7_6_API_AND_DATA_CONTRACTS.md — ПУБЛИЧНЫЕ API И КОНТРАКТЫ ДАННЫХ
# ПАКЕТА durable_persistence/

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Implementation Specification (документ 4 из 8 + манифест)
**Базовый commit:** `5519addfb4affb3981186b42badec18cae19a1e0`
**Ревизия:** **OWNER RATIFICATION** (ратификация владельца
2026-12-09: спецификация утверждена — ACCEPTED WITH LIMITATIONS;
OD-NEW-3 ACCEPT WITH STRICT SCOPE: в рамках R6(a) разрешены РОВНО
restore_records (§4) и register_slot_identity (§5) по утверждённым
контрактам, без иных правок защищённых пакетов; содержание
спецификации не изменялось — обновлены только шапки/статусы и
отметки о выданном разрешении). История: Correction A/B/C/D/E
сохранены (Correction D: инвариант 1 — однозначное определение
атомарности CREATE_NEW: атомарность относится к конкурирующему
созданию имени, не к долговечности namespace).
**Дата:** 2026-12-09. **Статус:** **OWNER RATIFIED WITH LIMITATIONS —
R2 NOT YET AUTHORIZED.** Спецификация утверждена владельцем
(ACCEPTED WITH LIMITATIONS); начало R2 — только после отдельного
явного разрешения владельца (ратификация §4).
**Основа:** C-1 (restore_records утверждён как архитектура; реализация
отдельно, защищённые пакеты не меняются), C-2 (register_slot_identity),
B-6 (вариант A), OD-H76-11 (init_storage), L-19 (однописатель).

---

## 0. ОБЩИЕ ПРАВИЛА КОНТРАКТОВ

1. Пакет `durable_persistence/` — НОВЫЙ пакет в корне репозитория;
   импортирует только stdlib + принятую публичную базу H2
   (validators: canonical_json, canonical_sha256, jsonable_copy,
   deep_freeze) — то же правило зависимостей, что у виртуальных
   слоёв. Импорты из virtual_execution/virtual_position/audit_ledger/
   execution_audit_glue — ТОЛЬКО чтение публичных API и типов
   (создание объектов журналов для restore — см. §4, R6 stop-gate).
2. Никаких мутаций защищённых пакетов (§10 ТЗ). Все «интеграционные»
   контракты — инверсия зависимостей: H7.6 принимает объекты слоёв
   как параметры, слои о H7.6 не знают.
3. Все временные зависимости запрещены: API не принимает и не
   возвращает системное время (B-2); порядок определяется
   generation/record_index.
4. Все методы fail-closed: любые нарушения контракта — исключение из
   §6; никаких «частичных успехов» молча.

## 1. STORAGE ABSTRACTION — StorageRoot

```python
class StorageRoot:
    """Корневой объект хранилища Mode N. Владелец файлового
    представления; инвариант однописателя (L-19)."""
    root_path: str                       # абсолютный путь (NTFS-том)
    profile: Literal["MODE_N_V1"]
    format_document: Mapping             # §1.1 документа 2

def open_storage(root_path: str) -> StorageRoot:
    """READ-ONLY доступ к существующему хранилищу для верификации.
    Требует: каталог существует; storage_format.json валиден
    (MODE_N_V1). Отказ: PersistenceFormatError (H76-B-01N),
    FileNotFoundError→StorageUnavailableError (H76-B-37N)."""

def init_storage(root_path: str, *,
                 owner_declaration: Mapping) -> StorageRoot:
    """ТОЛЬКО явный INITIALIZE_NEW (OD-H76-11/C-9).
    Отказ, если ЛЮБОЙ артефакт существует: каталог не пуст →
    StorageInitRefusedError (H76-B-34N/B-35N-различение — по
    owner_declaration.erasure_record: его отсутствие при артефактах →
    H76-B-34N; присутствие валидной владельческой записи о стирании →
    H76-B-35N-путь RECOVERED_EMPTY).
    Создает РОВНО: storage_format.json (+ директории) примитивом
    durable_write_once; НИКАКИХ witness-артефактов (C-9).
    owner_declaration обязателен и встраивается в
    created_by/environment_attestation."""
```
* Инвариант: пустой каталог сам по себе НЕ доказывает новое
  хранилище — любое создание требует owner_declaration (C-9).

## 2. SEGMENT / METADATA / ACK STORES

```python
class SegmentStore:
    def write_segment(self, journal: Literal["pj","ej","aj"], *,
                      generation: int, records: Sequence[Mapping]) -> SegmentEnvelope:
        """Фаза 1-3 цикла. records — verbatim-записи журнала
        (deep-frozen Mapping-формы). Пишет РОВНО ОДИН сегмент
        segments/<j>/segment-<G:06d>-<n:04d>.json; n = предыдущий
        номер сегмента журнала + 1. Возвращает огибающую:
        {segment_name, journal, generation, first_record_index,
        last_record_index, segment_digest, prev_segment_digest,
        record_count}. Отказ: не смежные record_index →
        SegmentOrderError (H76-B-21N); путь существует →
        WriteOnceViolationError (атомарный отказ CREATE_NEW —
        документ 3 §3.1, Correction A-1; включает гонку создателей);
        disk-full/IO → StorageIOError (fail-closed отказ ЦИКЛА до
        ACK). Механизм: РОВНО durable_write_once — последовательность
        CreateFileW(CREATE_NEW) → WriteFile (с проверкой полного
        количества записанных байтов) → FlushFileBuffers → CloseHandle
        (нормативный WinAPI-вариант A; HANDLE без преобразования в fd);
        никакой замены/усечения существующих файлов; namespace
        durability не заявляется (U9 документа 3 §5)."""

    def read_segment(self, journal: Literal["pj","ej","aj"], *,
                     generation: int, index: int) -> Mapping:
        """Чтение + валидация огибающей (глубокая: segment_digest
        пересчитывается). Отказ: файл отсутствует →
        ConfirmedArtifactMissingError (H76-B-32N только при
        ссылке из подтверждённого metadata; иначе B-31N-контекст);
        digest-несовпадение → ChainCorruptionError (H76-B-33N)."""

class MetadataStore:
    def write_metadata(self, generation: int, *,
                       segment_manifest: Mapping) -> Mapping:
        """Фаза 4. Собирает metadata-<G>.json (§2 документа 2),
        вычисляет prev_metadata_sha256 по фактическому файлу G−1;
        отказ при его отсутствии при G>1 → ChainCorruptionError."""

class AckStore:
    def commit_ack(self, generation: int, *,
                   metadata_content_sha256: str,
                   confirmed_boundary: Mapping) -> Mapping:
        """Фаза 5 (ACK_COMMIT). VERIFY-0 (§6 документа 2) выполняется
        ДО вызова: отказ → VerifyFailedError → цикл fail-closed.
        Пишет ack-<G>.json durable_write_once. Успех ⇔ ACK_COMMIT
        завершён. После этого цикл закрыт; следующая фаза любого
        цикла не начинается ранее (B-1)."""

    def read_chain(self) -> Sequence[Mapping]:
        """Все ack-файлы в порядке G c глубокой проверкой (гейт N2).
        Отказ → ChainCorruptionError / ChainGapError (H76-B-33N)."""

class IncidentRecordStore:
    """Владельческий журнал решений (Correction A-3; документ 5 §9.1).
    ВНЕ ACK-цепочки; вне контура verify-гейтов; подтверждением не
    является; подтверждённую историю изменять не может."""
    def append_incident_record(self, root: StorageRoot, *,
                               record: Mapping) -> str:
        """Только владельческий путь (runbook'ы TRUNC-1/RST-1/INIT-1/BK).
        Пишет incidents/incident-<n:06d>.json примитивом
        durable_write_once (CREATE_NEW) — write-once не обходится.
        n = max(существующие) + 1; конфликт номера (файл существует) →
        WriteOnceViolationError с отчётом о существующей записи
        (перезапись запрещена); «дыры» нумерации допустимы.
        Возвращает имя записанного файла. Никакой авто-очистки/ротации."""
    def read_incidents(self, root: StorageRoot) -> Sequence[Mapping]:
        """Чтение для владельческих отчётов; структурно повреждённые
        записи → помечаются в отчёте (НЕ исключение, НЕ BLOCKED —
        A-3 п.3)."""
```
* `incidents/` — признанный subtree discovery (документ 2 §1.2):
  шаблон `incident-<n:06d>.json`; отклонение от шаблона →
  H76-B-28N. Каталог создаётся лениво первым incident record
  (init_storage его НЕ создаёт).
```

## 3. FLUSH COORDINATOR

```python
class FlushCoordinator:
    """Единственный писатель хранилища (L-19). Один цикл за раз."""
    def __init__(self, root: StorageRoot, *,
                 segment_store: SegmentStore,
                 metadata_store: MetadataStore,
                 ack_store: AckStore,
                 journal_sources: JournalSources): ...

    def flush(self, *, suffix_pj: Sequence[Mapping],
                        suffix_ej: Sequence[Mapping],
                        suffix_aj: Sequence[Mapping]) -> FlushResult:
        """Выполняет РОВНО ОДИН полный цикл §6 документа 2.
        JournalSources — read-only адаптеры над in-memory журналами
        (all_records()/последние N записей; НИКАКИХ записей в слои).
        Возврат FlushResult{generation, segments, ack_name}.
        Любое исключение между фазами → цикл не завершён; состояние
        хранилища классифицируется при recovery (N-02…N-07); поверх
        НЕ допускается повторный flush до recovery-разбора
        (UnfinishedCycleError)."""

    def flush_after_recovery(self, *, …) -> FlushResult:
        """Тот же цикл; допустим ТОЛЬКО после
        RecoveryOutcome.RECOVERY_COMPLETE (B-3)."""
```
* Кеденс (C-4): flush вызывается после каждого deliver() с непустым
  suffix и после каждой RecoverySession — точка вызова определяется
  в glue-интеграции (документ 5 §8); сам FlushCoordinator каденс не
  решает.

## 4. RESTORE_RECORDS (C-1 / OD-H76-1 — утверждённый контракт)

```python
def restore_records(journal: Any, records: Sequence[Mapping], *,
                    expected_digest: Optional[str] = None) -> None
```
* **Семантика (утверждена как архитектура):** восстановление записей
  на ПУСТОЙ журнал: непустой → RestoreRefusedError (никакого слияния);
  каждая запись: форма = контрактная огибающая (8 полей: record_index,
  kind, source, runtime_instance_id, event_time, payload,
  record_sha256, processing_timestamp), record_index строго
  смежный 0..n−1; record_sha256 пересчитывается и сверяется
  (несовпадение → RestoreDigestError); expected_digest — опциональная
  сверка journal.digest() после восстановления; deep-freeze;
  processing_timestamp принимается verbatim (V-9=B — вне identity).
* **R6 stop-gate (разрешение ВЫДАНО ратификацией 2026-12-09 —
  OD-NEW-3 ACCEPT WITH STRICT SCOPE, документ 9):** restore_records
  обязан добавлять публичный метод в классы ExecutionJournal/
  PositionJournal/AuditJournal — ЗАЩИЩЁННЫЙ ПАКЕТ. Разрешение
  охватывает РОВНО этот метод по утверждённому контракту: никаких
  иных изменений защищённых пакетов, публичных API, схем и логики;
  существующие методы/формулы не изменяются; каждая поставка —
  отдельный аудит, тесты и SHA-256-проверка защищённых файлов.
  Исполнение — только при авторизованном достижении R6.
  Альтернатива-заглушка: durable_persistence восстановления через
  конструирование журналов НЕ существует (append — внутренняя
  операция движка); выход за scope → R6+R7+R8+R9 стоят (стоп-условие
  документ 6 §R6).

## 5. REGISTER_SLOT_IDENTITY (C-2 / OD-H76-2 — утверждённый контракт)

```python
def register_slot_identity(vpm_view: Any, *,
                           runtime_instance_id: str,
                           identity: SlotIdentity) -> None
```
* Публичная регистрация слота VPM по identity (интенциональный
  контракт досье): SlotIdentity = {instrument_id, execution_run_id,
  stream_epoch, definition_sha256, profile_hash}; отказ на дубликат
  с РАЗНЫМ identity; идемпотентен на идентичный. R6 stop-gate:
  разрешение ВЫДАНО ратификацией 2026-12-09 (OD-NEW-3 —
  ACCEPT WITH STRICT SCOPE, документ 9) РОВНО для этого метода по
  утверждённому контракту, без иных правок protected VPM
  (virtual_position/**: journal.py — PositionJournal, model.py —
  SlotIdentity, manager.py — приватный _register_slot_identity
  сохраняется как есть); каждая поставка — отдельный аудит, тесты и
  SHA-256-проверка защищённых файлов; исполнение — только при
  авторизованном достижении R6.

## 6. МОДЕЛЬ ОШИБОК (закрытый перечень, привязка к словарю Stage 0)

| Исключение | Смысл | Код |
|---|---|---|
| StorageUnavailableError | домен недоступен (IO-отказ пути) | H76-B-37N |
| StorageInitRefusedError | init при артефактах/пусто+RECOVER_EXISTING | H76-B-34N/B-35N |
| PersistenceFormatError | формат/профиль несовместимы | H76-B-01N |
| UnknownArtifactError | артефакт вне шаблонов/чужой | H76-B-28N |
| WriteOnceViolationError | попытка перезаписи | H76-B-26N |
| SegmentOrderError | порядок/смежность сегментов | H76-B-21N/22N |
| ChainGapError / ChainBranchError / ChainCorruptionError | разрыв/ветвление/повреждение ack/metadata цепочек | H76-B-33N |
| AckStateUnprovableError | неподтверждённый хвост | H76-B-31N |
| ConfirmedArtifactMissingError | подтверждённый объект отсутствует | H76-B-32N |
| VerifyFailedError | VERIFY-0 отказ | H76-B-33N-контекст |
| RestoreRefusedError / RestoreDigestError | restore-контракт | журнальный словарь |
| UnfinishedCycleError | flush поверх незавершённого цикла | fail-closed |
| StorageIOError | IO-отказ (в т.ч. disk-full) | fail-closed отказ цикла до ACK |

* Код суффикс «N» = Mode N-сужение словаря Stage 0 (документ 2 §7);
  никакие новые семантические коды не вводятся.

## 7. RECOVERY SESSION INTEGRATION (существующие протоколы без изменений)

* RecoverySession (ED-29/ED-30/ED-31) используется КАК ЕСТЬ: H7.6
  создаёт сессию при старте, выполняет R-протокол (документ 5 §3),
  E2 → K2a (глобальный recover) — поведение H7.5 не меняется.
* FlushCoordinator.flush_after_recovery — после
  RecoveryOutcome.RECOVERY_COMPLETE; после BLOCKED flush запрещён
  (UnfinishedCycleError/B-3).
* Загрузка восстановленных записей в журналы слоёв — только через
  restore_records (§4) и существующие recovery-пути слоёв
  (engine.recover, manager.recover, ledger.recover) — никакой
  приватной инъекции (`_records.append` запрещён — DOWNSTREAM
  INTEGRATION §5(a)).

## 8. SNAPSHOT / REPLAY (B-4: снимки — только якоря)

```python
def write_verification_snapshot(root: StorageRoot, *,
                                generation: int,
                                vpm_snapshot: Mapping) -> None
def verify_snapshot_against_replay(root: StorageRoot, *,
                                   replayed_vpm_view: Any) -> None
```
* Снимок привязывается к границе ack (generation), пишется write-once
  в segments/../snapshots/snapshot-<G>.json; верифицируется ТОЛЬКО
  поверх полного replay трёх журналов; снимок НИКОГДА не источник
  восстановления и не скрывает потерю записей (B-4; Stage 0
  SNAPSHOT §1). Отказ верификации → SnapshotMismatchError → BLOCKED
  (H76-B-2xN по классу).
* v1-статус: снимки ОПЦИОНАЛЬНЫ; не влияют на обязательные гейты.

## 9. КОНФИГУРАЦИОННАЯ ИДЕНТИЧНОСТЬ

* `storage_identity = canonical_sha256({root_path_norm, profile,
  storage_schema_version})` — вычисляется при open/init; входит в
  отчёты recovery; НЕ входит в identity-формы записей журналов
  (upstream контракты не меняются).
* execution_config_sha256-равенство при восстановлении движка —
  существующий контракт H7.5 (ED-18 п.4); H7.6 только читает.
* Запрещено включать пути/env/время в любые identity-формы (B-2;
  сохранение upstream identity — Stage 0 H76-DV-7).

## 10. ИНВАРИАНТЫ ВСЕХ API (сводно)

1. Write-once: ни один артефакт не перезаписывается и не удаляется
   API-путями (C-5/L-22); все записи — через CreateFileW(CREATE_NEW)
   (Correction A-1/D-2). Точная семантика атомарности: CreateFileW
   (CREATE_NEW) обеспечивает документированное создание нового имени
   ТОЛЬКО при отсутствии существующего объекта; при существующем имени
   операция отказывает (ERROR_FILE_EXISTS); атомарность относится к
   конкурирующему созданию имени и НЕ является доказательством
   долговечности directory entry / namespace после потери питания —
   namespace durability остаётся U9 UNPROVEN; сохранность после
   power-loss остаётся UNPROVEN до R8-B, а после R8-B — только
   эмпирическое свидетельство проверенной конфигурации. Замена
   существующего объекта невозможна по построению
   (MOVEFILE_REPLACE_EXISTING/os.replace запрещены; документ 3 §3.1).
2. Все записи write-once объектов — ТОЛЬКО через durable_write_once
   (документ 3 §3.1; имя — историческое/API-имя, НЕ заявление
   namespace durability). Последовательность: CreateFileW(CREATE_NEW)
   — создание имени без перезаписи → WriteFile — запись запрошенных
   байтов с проверкой количества → FlushFileBuffers — сброс данных и
   метаданных файла → CloseHandle — закрытие HANDLE, не доказательство
   долговечности; namespace durability — U9, UNPROVEN (Correction C-1).
3. Один цикл за раз; следующий не начинается до ACK_COMMIT (B-1).
4. Подтверждение — только ACK_COMMIT; metadata — манифест (§6 док.2).
5. Неоднозначный хвост — всегда BLOCKED; авто-fallback запрещён (B-1).
6. Порядок — только generation/record_index; время — никогда (B-2);
   wall-clock допустим только как deadline-ограничитель платформенного
   адаптера (документ 3 §3.4, Correction A-5) и не входит в артефакты.
7. Однописатель; конкурентный доступ вне v1 (L-19).
8. Никаких witness-артефактов/полей/состояний (B-3/C-9).
9. Импорты вниз по зависимостям; мутации защищённых пакетов
   отсутствуют (§10 ТЗ; C-1/C-2 реализация — только с отдельным
   разрешением).
10. Incident records — вне ACK-цепочки, вне verify-гейтов, вне
    подтверждения; только владельческий write-once путь
    (Correction A-3; документ 5 §9.1).
11. Никаких temp-файлов и rename в путях записи; любой файл вне
    закрытого перечня шаблонов — неизвестный артефакт → H76-B-28N
    (Correction A-2).
