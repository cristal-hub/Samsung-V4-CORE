# SAMSUNG V4 CORE — H7.6 — IMPLEMENTATION SPECIFICATION
# MODE_N_ACK_AND_METADATA_PROTOCOL.md — ПРОТОКОЛ ACK И METADATA
# ДЛЯ MODE N (ПОДТВЕРЖДЕНИЕ БЕЗ НЕЗАВИСИМОГО WITNESS)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Implementation Specification (документ 2 из 8 + манифест)
**Базовый commit:** `5519addfb4affb3981186b42badec18cae19a1e0`
**Ревизия:** **CORRECTION G** (финальная сверка статусов: §4 и §10 —
однородные с MASTER §2 устаревшие пометки статуса OD-NEW-1
приведены к ратифицированному (OD-NEW-1 ACCEPT, ратификация
2026-12-09; ND-1 — OPEN только для будущего Mode F). Техническая
семантика и механизмы протокола не изменялись. Внесены только
статусные уточнения OD-NEW-1 в §4 и §10 в соответствии с Owner
Ratification от 2026-12-09. История: Correction A/B/C/D/E сохранены
(Correction C: точная семантика шагов записи — устранена
формулировка «атомарное долговечное СОЗДАНИЕ»; C-3: сквозной аудит
формулировок); Owner Ratification 2026-12-09 — документ 9).
**Дата:** 2026-12-09. **Статус:** **OWNER RATIFIED WITH LIMITATIONS —
R2 NOT YET AUTHORIZED.** Спецификация утверждена владельцем
(ACCEPTED WITH LIMITATIONS); OD-NEW-1 — ACCEPT: нумерация поколений
Mode N = позиция ack-цепочки; начало R2 — только после отдельного
явного разрешения владельца (ратификация §4).
**Основа:** B-1 (Owner Decision Record §B: Mode N write path
PJ → EJ → AJ → METADATA → ACK_COMMIT; WITNESS_PREPARE опущен;
N-specific ACK schema без witness_content_sha256 и witness-chain
зависимостей; точные verify gates и crash-классификации; неоднозначный
хвост → RECOVERY_BLOCKED, автоматический fallback запрещён), B-2
(системное время не участвует), B-3 (запрет вымышленных witness-
состояний), B-6 (canonical JSON write-once segments).

---

## 1. СХЕМА КАТАЛОГОВ ХРАНИЛИЩА (Mode N, вариант A)

```
<storage_root>/                       # один локальный NTFS-том (OD-H76-8)
├── storage_format.json               # формат/обнаружение (write-once)
├── segments/
│   ├── pj/segment-<G>-<n>.json       # PositionJournal verbatim-сегменты
│   ├── ej/segment-<G>-<n>.json       # ExecutionJournal verbatim-сегменты
│   └── aj/segment-<G>-<n>.json       # AuditJournal verbatim-сегменты
├── metadata/metadata-<G>.json        # манифест поколения G (write-once)
├── acks/ack-<G>.json                 # ACK-записи (write-once цепочка)
└── incidents/incident-<n>.json       # владельческий журнал решений
                                      # (Correction A-3; вне ACK-цепочки;
                                      # n = 6-значное с нулями, 000001+)
```
* witness-каталог ОТСУТСТВУЕТ; witness-000000 ОТСУТСТВУЕТ (C-9).
  Любой witness-подобный артефакт в Mode N → H76-B-28N (запрет
  вымышленных состояний, B-3) → RECOVERY_BLOCKED.
* Формат имён: `<G>` = `flush_generation`, 6-значное десятичное с
  ведущими нулями (`000001`); `<n>` = 4-значный номер сегмента
  журнала внутри поколения (`0001`).
* Все файлы — canonical JSON + `\n`, записываются ТОЛЬКО примитивом
  `durable_write_once` (документ 3 §3.1) — write-once: создание имени
  без перезаписи существующего объекта (CreateFileW CREATE_NEW;
  отказ ERROR_FILE_EXISTS при существующем имени) → запись запрошенных
  байтов (WriteFile, с проверкой количества записанных байтов) → сброс
  данных и метаданных ФАЙЛА (FlushFileBuffers) → закрытие HANDLE
  (CloseHandle — НЕ доказательство долговечности); никакой путь записи
  не допускает замену/усечение существующего артефакта (Correction
  A-1/B-2; MOVEFILE_REPLACE_EXISTING и os.replace запрещены).
  Namespace durability — UNPROVEN (U9 документа 3 §5); фактическая
  сохранность после power-loss — UNPROVEN до R8-B, после R8-B — только
  эмпирическое свидетельство проверенной конфигурации (Correction
  C-1). Имя `durable_write_once` — историческое/API-имя примитива;
  оно НЕ означает доказанную namespace durability.

### 1.2 Временные файлы (Correction A-2)

* **Протокол v1 НЕ создаёт временных файлов**: durable_write_once
  работает напрямую с целевым именем через CREATE_NEW (документ 3
  §3.1); `.tmp`-объекты и rename в пути записи отсутствуют по
  построению.
* Единственная «незавершённая» форма артефакта — **частичный файл с
  финальным именем** (окно W-β между CREATE_NEW и FlushFileBuffers,
  документ 3 §3.2): классифицируется ТОЛЬКО по содержимому —
  имя ≤ K (подтверждённый диапазон) → H76-B-33N; имя > K → часть
  неподтверждённого хвоста H76-B-31N (см. §8).
* **Допустимые шаблоны имён** (закрытый перечень для гейта N0):
  `storage_format.json`; `segments/{pj,ej,aj}/segment-<G>-<n>.json`;
  `metadata/metadata-<G>.json`; `acks/ack-<G>.json`;
  `snapshots/snapshot-<G>.json` (опционально, B-4);
  `incidents/incident-<n>.json`. ЛЮБОЙ другой файл/имя в дерево-зоне
  хранилища (включая любые `*.tmp`, `*.bak`, `~`-суффиксы и т.п.) —
  **неизвестный артефакт → H76-B-28N → RECOVERY_BLOCKED**;
  автоматическое удаление ЗАПРЕЩЕНО, разбор — владельцем (runbook
  RB-2/TRUNC-1 или RB-5).
* **Классификация частичного файла до ACK_COMMIT** (ack G не
  существует): частичный артефакт поколения G → хвост → H76-B-31N;
  несколько частичных файлов одного поколения — так же, РОВНО ОДИН
  исход на поколение (инвентарь перечисляет все); их содержимое не
  верифицируется и подтверждением стать не может.
* **Классификация частичного файла после ACK_COMMIT** (имя ≤ K,
  ссылается acked metadata/ack): хеш-несовпадение → H76-B-33N
  (повреждение подтверждённого объекта; runbook RB-4).
* **Частичный ACK** — специальный случай (валидный parse возможен
  только при утрате финального `\n`): принимается только при полном
  каскаде N2–N6 (документ 3 §3.2.1); иначе H76-B-33N. Никакой
  частичный файл не может стать подтверждённой записью без
  верифицированного содержимого.
* Никакие временные/частичные файлы не удаляются автоматически —
  только владельцем с incident record (C-8; A-3).

### 1.1 storage_format.json (v1, Mode N)

```json
{
  "storage_schema_version": 1,
  "profile": "MODE_N_V1",
  "flush_cycle_phases": ["PJ", "EJ", "AJ", "METADATA", "ACK_COMMIT"],
  "segment_flush_phase_enum": ["EJ", "PJ", "AJ"],
  "ack_journal_enabled": true,
  "witness_mode": "none",
  "journals": ["pj", "ej", "aj"],
  "identity_contract_refs": {
    "ej_record_identity": "virtual_execution.identity.RECORD_IDENTITY_FIELDS",
    "pj_transition_identity": "virtual_position.model.TRANSITION_IDENTITY_FIELDS",
    "reset_clearing_key": "virtual_position.canonical.reset_clearing_decision_key"
  },
  "created_by": "INITIALIZE_NEW/init_storage (владельческая декларация 2026-12-09; OD-H76-11)",
  "environment_attestation": {
    "filesystem": "NTFS",
    "platform": "Windows (v1; OD-H76-8)",
    "note": "декларация владельца, НЕ техническое доказательство (зеркало L-10/U5)"
  }
}
```
* Блоки witness_config / domain attestation Независимости доменов —
  ОТСУТСТВУЮТ по построению (Mode N); их появление → H76-B-28N.

## 2. METADATA SCHEMA (meta_schema_version = 1)

```json
{
  "meta_schema_version": 1,
  "flush_generation": 7,
  "prev_metadata_sha256": "<canonical content hash metadata-000006.json>",
  "journals": {
    "pj": {"segments": [
      {"segment_name": "segment-000007-0001.json",
       "segment_digest": "<hex64>",
       "first_record_index": 0, "last_record_index": 1214}
    ],
     "last_record_index": 1214, "last_segment_digest": "<hex64>"},
    "ej": {"…та же форма…"},
    "aj": {"…та же форма…"}
  }
}
```
* `prev_metadata_sha256` = canonical_sha256 точного canonical-содержимого
  предыдущего metadata-документа; для G=1 — `null`.
* metadata НЕ содержит ссылок на ACK (см. §5 — ацикличность) и
  witness-полей.
* metadata — МАНИФЕСТ, а НЕ подтверждение (унаследовано Stage 0:
  подтверждение только ACK_COMMIT).

## 3. ACK SCHEMA (ack_schema_version = 1, Mode N)

```json
{
  "ack_schema_version": 1,
  "ack_index": 7,
  "flush_generation": 7,
  "metadata_content_sha256": "<hex64 canonical content hash metadata-000007.json>",
  "confirmed_boundary": {
    "pj": {"last_record_index": 1214,
           "last_segment_name": "segment-000007-0001.json",
           "last_segment_digest": "<hex64>"},
    "ej": {"……"},
    "aj": {"……"}
  },
  "prev_ack_sha256": "<canonical content hash ack-000006.json>"
}
```
* **Поле `witness_content_sha256` ОТСУТСТВУЕТ** (B-1); witness-chain
  зависимостей нет; сентинел-полей нет; time-полей нет (B-2).
* `ack_index == flush_generation == G` (тождество фиксируется гейтом
  N2; расхождение → H76-B-33N).
* `ack_content_sha256(G)` = canonical_sha256(canonical_json(поля
  ack-документа в порядке ключей)) — «canonical content hash»;
  определяется как hash ЗАГРУЖЕННОГО canonical-представления
  документа (без самоссылки: ack-документ не содержит своего хеша).
* `prev_ack_sha256`: для G=1 — `null`; далее —
  `ack_content_sha256(G−1)`.

## 4. ПРАВИЛА ПОКОЛЕНИЙ (Mode N)

* `G` = позиция в ack-цепочке: следующее поколение = last durable
  ack + 1. В Mode N НЕТ внешнего реестра поколений (witness-цепочка
  отсутствует), поэтому нумерация определяется цепочкой ACK.
* После владельческого усечения неподтверждённого хвоста поколения G
  (runbook TRUNC-1, документ 5 §9): все артефакты G удаляются
  владельцем, цепочка заканчивается на G−1, следующий цикл получает
  G (переиспользование позиции цепочки; конфликт имён невозможен —
  write-once на пустом наборе). Это Mode N-консеквент отсутствия
  witness-реестра, НЕ ратификация ND-1-варианта (a) «G+1 + сентинел»
  для будущего Mode F. Формулировка утверждена владельцем
  (OD-NEW-1 ACCEPT, ратификация 2026-12-09 — документ 9; матрица —
  документ 8 §3).
* Автоматическое усечение/удаление подтверждённых артефактов
  ЗАПРЕЩЕНО (C-5; L-22; ND-1 OPEN).

## 5. АЦИКЛИЧНОСТЬ ЗАВИСИМОСТЕЙ (доказательство)

Граф ссылок артефактов (стрелка = «A ссылается на B»):

```
ack(G) → metadata(G)            # metadata_content_sha256
ack(G) → ack(G−1)               # prev_ack_sha256
metadata(G) → metadata(G−1)     # prev_metadata_sha256
metadata(G) → сегменты PJ/EJ/AJ # segment_digest (перечень)
segment(G,n) → segment(G,n−1)   # prev_segment_digest (внутри огибающей)
```

* Ссылки идут ТОЛЬКО «вниз по поколениям» (G → G−1) и «вниз по
  уровням» (ack → metadata → segment). Обратных ссылок (metadata →
  ack, segment → metadata/ack, ack → более новые поколения) НЕ
  существует ни в одной схеме (§1-§3).
* Каждая ссылка — content-хеш конкретного документа; вычисление
  хеша документа не требует существования ссылающихся на него
  артефактов → порядок построения строго возрастает по слоям
  (segment → metadata → ack), и цикл в графе невозможен по
  построению. Формальная проверка: топологическая сортировка узлов
  {segment(G,n), metadata(G), ack(G)} по порождению дает линейный
  порядок; verify-гейты читают только уже существующие нижние слои.
* Практическое следствие: CRC-подобная самоссылка отсутствует, и
  ни один verify-гейт не требует вычисления документа до того, как
  будут верифицированы его входные документы (каскадная верификация
  завершается).

## 6. ПОРЯДОК ЗАПИСИ ЦИКЛА G (ратифицированный, B-1)

```
Для каждого deliver() с непустым suffix (и после каждой
RecoverySession) — РОВНО ОДИН flush-цикл G = last_ack + 1:

  Фаза 1 PJ:    новый verbatim-сегмент PJ (дельта PJ-записей суффикса)
                → durable_write_once(segments/pj/…)
  Фаза 2 EJ:    новый verbatim-сегмент EJ (дельта EJ-записей суффикса,
                исходный record_index порядок; ЕДИНЫЙ сегмент на цикл)
                → durable_write_once(segments/ej/…)
  Фаза 3 AJ:    новый verbatim-сегмент AJ (дельта AJ-записей суффикса)
                → durable_write_once(segments/aj/…)
  Фаза 4 METADATA: metadata-<G>.json (перечень СЕГМЕНТОВ ЦИКЛА G,
                цепочки prev) → durable_write_once(metadata/…)
  Фаза 5 ACK_COMMIT:
      5a VERIFY-0 (пре-коммит проверка): все артефакты фаз 1-4
         прочитаны обратно; хеши совпадают; boundary-цифры согласованы;
      5b запись ack-<G>.json → durable_write_once(acks/…)
  ACK_COMMIT считается ЗАВЕРШЁННЫМ только после успешного возврата
  шага 5b. Следующий flush-цикл НЕ начинается до завершения ACK_COMMIT
  предыдущего (B-1; конвейеризация запрещена).
```
* Пустая дельта какого-то журнала в цикле → сегмент НЕ создаётся;
  в metadata журнала — пустой список сегментов; boundary указывает
  на последний артефакт предыдущего поколения (для G=1 при пустой
  дельте — нулевая граница {last_record_index: −1… НОРМАЛИЗАЦИЯ:
  first цикл с пустым суффиксом невозможен — цикл запускается только
  при непустом suffix}).
* Crash между фазами → частичные артефакты → классификация §7.

## 7. VERIFY-ГЕЙТЫ ВОССТАНОВЛЕНИЯ (Mode N; порядок обязателен)

Выполняются на шаге STORAGE_DISCOVERY…CROSS_LAYER_VERIFICATION
десяти-состояний модели (документ 5 §2).

| Гейт | Проверка | Отказ → код |
|---|---|---|
| **N0 FORMAT/DISCOVERY** | storage_format.json читаем, schema поддерживаемая, профиль MODE_N_V1; инвентаризация артефактов по ЗАКРЫТОМУ перечню шаблонов (§1.2: сегменты, metadata, acks, snapshots, incidents); временных имён в v1 НЕ СУЩЕСТВУЕТ (протокол записи их не создаёт — Correction A-2) | неизвестный/чужой артефакт (в т.ч. любой `*.tmp`/`*.bak`) → H76-B-28N; witness-артефакт → H76-B-28N; формат несовместим → H76-B-01N; повреждённый incident record → диагностика-предупреждение, НЕ BLOCKED (A-3, документ 5 §9.1) |
| **N1 INTENT** | intent RECOVER_EXISTING (авто-выбор запрещён); пустое хранилище + RECOVER_EXISTING → отказ | H76-B-34N (пусто+история неизвестна); H76-B-35N (осознанно стёрто по владельческой записи) |
| **N2 ACK-цепочка** | ack-файлы образуют непрерывную серию 1..K; каждый parse + schema; ack_index==flush_generation==G; prev_ack_sha256 == ack_content_sha256(G−1); G=1 → prev==null | parse/schema → H76-B-33N; разрыв серии → H76-B-33N; ветвление (два файла одного G) → H76-B-33N; hash-несовпадение → H76-B-33N |
| **N3 METADATA-bind** | для каждого ack(G): metadata-<G>.json существует; canonical content hash == metadata_content_sha256; metadata.flush_generation == G; metadata.prev_metadata_sha256 == hash(metadata G−1) | metadata отсутствует → H76-B-32N; hash-несовпадение → H76-B-33N; несогласованность поколений → H76-B-33N |
| **N4 SEGMENT-целостность** | для каждого metadata(G): все перечисленные сегменты существуют; их content-хеши/огибающие валидны (segment_digest, prev_segment_digest, границы record_index); никакие сегменты вне metadata-перечней не существуются за границей K | сегмент отсутствует → H76-B-32N; digest/огибающая → H76-B-33N; артефакты ПОСЛЕ ack K (сегменты/metadata/ack-K+1) → **неподтверждённый хвост → H76-B-31N → RECOVERY_BLOCKED** (Mode N строгий; авто-отбрасывание запрещено — доказательства never-acked в Mode N НЕТ) |
| **N5 REPLAY** | восстановление в памяти: restore_records трёх журналов (контракт документ 4 §4) до границ ack K; verify_continuity каждого журнала; per-record record_sha256; P-ID-проекции | любой отказ → соответствующий H76-B-0xN (журнальный словарь Stage 0) |
| **N6 CROSS-LAYER (якорный)** | гейты H76-C-5a/5b/5c Mode N: fill-пары (fill_created↔PJ-переход↔fill_applied) по таблицам RECOVERY_PROTOCOL §8.1/8.2; RESET-тройки (reset_cancelled↔observation↔RESET_CLEARING c дискриминатором position_cleared); AJ: ledger.recover-эквивалент (verify_chain, дедуп) поверх восстановленного AJ | якорное несоответствие → H76-B-2xN → BLOCKED; **гейты ЯКОРНЫЕ, НЕ порядковые (L-1: PI-2 NOT COVERED)** |
| **N7 COMPLETE** | только после N2-N6 без отказов: RECOVERY_COMPLETE на границе K; next generation = K+1 | — |

* Соглашение суффикса «N»: коды H76-B-xxN семантически соответствуют
  словарю Stage 0 (FAILURE §1) в Mode N-сужении; B-36 в Mode N v1
  НЕ порождается (нет доменной независимости в предмете) и
  резервируется; B-37N — недоступность единственного домена.

## 8. CRASH-ОКНА ЦИКЛА G (полная классификация; все 11 случаев ТЗ)

| # | Состояние при краше | Durable facts | Исход при recovery |
|---|---|---|---|
| N-01 | до начала записи артефактов G | только ack(K=G−1) | RECOVERY_COMPLETE на G−1; next = G. Ничего лишнего → неоднозначности нет |
| N-02 | после PJ-сегмента, до EJ | сегмент PJ G без ack G | неподтверждённый хвост → H76-B-31N → **RECOVERY_BLOCKED**; владелец: runbook TRUNC-1 (усечение) или RST-1 (восстановление из копии) |
| N-03 | после EJ-сегмента, до AJ | PJ+EJ G без ack G | H76-B-31N → BLOCKED (аналогично N-02) |
| N-04 | после AJ-сегмента, до METADATA | PJ+EJ+AJ G без ack G | H76-B-31N → BLOCKED |
| N-05 | во время записи metadata (окно W-β CREATE_NEW, документ 3 §3.2) | сегменты G + metadata частична (финальное имя, неполное содержимое) | ack G отсутствует → хвост → H76-B-31N → BLOCKED (частичный metadata не верифицируется, подтверждением быть не может) |
| N-06 | после METADATA, до ACK-записи | сегменты+metadata G без ack G | H76-B-31N → BLOCKED (metadata НЕ подтверждение) |
| N-07 | во время записи ACK (окно W-β CREATE_NEW, документ 3 §3.2) | артефакты G + ack с финальным именем: отсутствует / частичен / полон (байты дошли до OS-кэша) | (а) ack отсутствует → хвост → H76-B-31N → BLOCKED; (б) частичный/невалидный ack → H76-B-33N → BLOCKED; (в) полный валидный ack (утрачен только финальный `\n`) → каскад N2–N6: если ВСЕ bind-хеши и сегменты верифицированы → RECOVERY_COMPLETE на G (подтверждение по верифицированному содержимому, документ 3 §3.2.1); любой отказ каскада → H76-B-33N → BLOCKED |
| N-08 | после ACK_COMMIT (успешный 5b), до следующего цикла | полный цикл G подтверждён | RECOVERY_COMPLETE на G |
| N-09 | ACK-файл отсутствует (G), прочее на месте | = N-06 | H76-B-31N → BLOCKED (локальная неразличимость «не был записан»/«был и утрачен» — L-9; Mode N строгий) |
| N-10 | ACK-файл существует, повреждён | хвост/содержимое искажено | H76-B-33N → BLOCKED |
| N-11 | цепочка ACK: разрыв (нет ack j, j<K) | дыра в серии | H76-B-33N → BLOCKED |
| N-12 | ветвление ACK (два файла G) | конфликт write-once | H76-B-33N → BLOCKED (внешнее вмешательство — L-14) |
| N-13 | ACK указывает на отсутствующую metadata | подтверждённый объект утрачен | H76-B-32N → BLOCKED (нереконструируемо; RST-1) |
| N-14 | metadata существует, digest не совпадает | доказательство повреждено | H76-B-33N → BLOCKED |
| N-15 | сегменты существуют, ACK отсутствует (хвост), включая случай «сегменты есть, metadata есть» | = N-02/N-06 | H76-B-31N → BLOCKED |
| N-16 | предыдущий ACK существует, следующий отсутствует, НЕТ артефактов сверх него | чистая граница | RECOVERY_COMPLETE на K |
| N-17 | повреждение/потеря ЕДИНОГО storage domain целиком | домен недоступен/пуст | недоступен (IO) → H76-B-37N → BLOCKED; пуст при RECOVER_EXISTING → H76-B-34N → BLOCKED; владельческая запись о стирании → H76-B-35N-семантика (RECOVERED_EMPTY только через INITIALIZE_NEW); **полная потеря неотличима от нового хранилища (L-11) — средства H7.6 не различают** |

* Случаи N-02…N-06, N-09…N-15 — **RECOVERY_BLOCKED по построению**
  (B-1/B-3/L-9); случай N-07 — по подслучаям (строка N-07):
  отсутствие/невалидность ack → BLOCKED, полный верифицированный ack →
  COMPLETE на G. В Mode N доказательство never-acked (witness-Case A/E
  Stage 0) недостижимо, поэтому автоматическое отбрасывание хвоста
  ЗАПРЕЩЕНО; владелец разбирает по runbook'ам (документ 5 §9).
* Единственный легальный путь BLOCKED → COMPLETE — явный допустимый
  recovery path владельца (B-3): TRUNC-1/RST-1/INIT.

## 9. ЗАПРЕТЫ (Mode N ACK — негативные требования)

1. Никаких witness-полей, witness-файлов, witness-состояний,
   сентинелов в ACK/metadata/discovery (B-3; C-9).
2. Никаких time-полей в любом артефакте и в критериях порядка (B-2).
3. Никакого автоматического отбрасывания неподтверждённых артефактов
   (B-1; отличие от witness-Case A/E).
4. Никаких «транзакций» между журналами: подтверждение — свойство
   storage-механизма (ACK), не межслойная транзакция (L-3).
5. Никакой конвейеризации циклов; один цикл за раз (§6).
6. Никаких UUID/случайных имён в артефактах — только детерминированные
   G/n-имена (воспроизводимость).
7. Никакого повторного init на существующем хранилище (C-9).
8. Никаких durability-заявлений до R8-B (документ 3 §7-§8).
9. Никаких temp-файлов и rename в путях записи; никакой замены
   существующих артефактов (CREATE_NEW-only; Correction A-1).
10. Никакого автоматического удаления временных/частичных файлов —
    только владельцем с incident record (Correction A-2; C-8).
11. Incident records не участвуют ни в одном verify-гейте и не могут
    изменять подтверждённую историю (Correction A-3).

## 10. СВОДКА ОТЛИЧИЙ ОТ WITNESS-РЕЖИМА STAGE 0 (для ревью)

| Аспект | Stage 0 режим F | Mode N v1 (этот документ) |
|---|---|---|
| Фазы цикла | PJ→EJ→AJ→METADATA→WITNESS_PREPARE→ACK_COMMIT | PJ→EJ→AJ→METADATA→ACK_COMMIT (B-1) |
| Поля ACK | + witness_content_sha256 | БЕЗ witness-полей (§3) |
| Доказательство never-acked | witness-Case A/E → авто-отброс хвоста | недостижимо; хвост → BLOCKED (§7 N4, §8) |
| Case B/C семантика | witness-связки | не порождаются; вместо них N-09…N-15 |
| witness-000000 / witness-каталог | обязательны | отсутствуют (C-9); присутствие → H76-B-28N |
| Нумерация поколений | witness-цепочка как внешний реестр | позиция ack-цепочки (§4; OD-NEW-1 ACCEPT — ратификация 2026-12-09) |
