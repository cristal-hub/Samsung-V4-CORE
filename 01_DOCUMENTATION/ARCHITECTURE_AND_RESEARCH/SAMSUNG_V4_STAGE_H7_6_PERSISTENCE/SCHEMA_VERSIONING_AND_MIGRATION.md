# SAMSUNG V4 CORE — H7.6 — STAGE 0 — CORRECTION D
# SCHEMA_VERSIONING_AND_MIGRATION.md — ВЕРСИОНИРОВАНИЕ ФОРМАТА
# ХРАНИЛИЩА И ПРАВИЛА МИГРАЦИЙ
# (ИСПРАВЛЕННАЯ РЕДАКЦИЯ: Correction D — storage_format.json rev. D:
#  обязательный блок witness_config режима F (witness_root,
#  идентификаторы доменов отказа, владельческая аттестация
#  независимости — H76-DV-14); хранилища rev. C без блока witness_config
#  несовместимы с rev. D; Correction C — модель цикла
#  WITNESS_PREPARE → ACK_COMMIT, связка witness_content_sha256 в ack,
#  независимая witness-цепочка (prev_witness_sha256) с
#  инициализационной записью witness-000000, версия 1 переопределена
#  ревизией C; Correction B — ack-запись/witness-запись, словарь
#  flush_phase {EJ, PJ, AJ}; Correction A — унаследовано)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Stage 0 — Architecture Design — **CORRECTION D**
(документ 7 из 14)
**Базовый commit:** `1ce30304b1bea101bba8b118fe04d5ad4a5340eb` (main;
поставка Correction C — `984995f4910ca7bd3fd9ba56a0a55d7556724fc2`;
поставка Correction B — `94ebe54a01ac925615109bf63cc147c4d0484bce`)
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION.
**Дата:** 2026-12-08. **Статус:** ПРОЕКТ (не реализация).

---

## 1. ОБЪЕКТЫ ВЕРСИОНИРОВАНИЯ

| Поле | Где | Начало | Что определяет |
|---|---|---|---|
| `storage_schema_version` | `storage_format.json` | 1 (rev. D) | раскладка каталогов, набор журналов, шестифазная модель цикла (`flush_cycle_phases` = PJ, EJ, AJ, METADATA, WITNESS_PREPARE, ACK_COMMIT — rev. C), словарь `segment_flush_phase_enum` = {EJ, PJ, AJ}, флаги ack_journal_enabled/witness_mode, **блок `witness_config` режима F (rev. D — Correction D): witness_root, идентификаторы доменов отказа (failure_domain_main/failure_domain_witness — РАЗЛИЧНЫЕ), владельческая аттестация независимости доменов (H76-DV-14)** |
| `segment_schema_version` | каждый сегмент | 1 (rev. B) | форма огибающей сегмента (поля §3.2 STORAGE_DESIGN, включая `flush_phase` ∈ {EJ, PJ, AJ} — Correction B), определение `segment_digest`/`prev_segment_digest` |
| `meta_schema_version` | metadata-манифест | 1 (rev. B) | форма манифеста (JOURNAL_OWNERSHIP §5.1, включая `prev_metadata_sha256`, per-journal `segments`; БЕЗ `segments_by_phase` — Correction B) |
| `ack_schema_version` | ack-запись ACK-журнала | 1 (rev. C) | форма ack-записи (JOURNAL_OWNERSHIP §5.3: `ack_index`, `flush_generation`, `metadata_content_sha256`, **`witness_content_sha256` — NEW rev. C**, `confirmed_boundary`, `prev_ack_sha256`) |
| `witness_schema_version` | witness-запись (режим F) | 1 (rev. C) | форма witness-записи WITNESS_PREPARE (JOURNAL_OWNERSHIP §5.4: `record_type`, `flush_generation`, `metadata_content_sha256`, `confirmed_boundary`, `prev_witness_sha256` — rev. C; `ack_content_sha256` ревизии B УДАЛЕН — witness предшествует ack) и инициализационной записи witness-000000 (§5.5: `record_type` = INIT, `flush_generation` = 0, сентинелы) |
| `snapshot_schema_version` | снимок VPM | 1 | форма снимка (SNAPSHOT §2.2) |

Версии — целые, монотонные. Внутри одной версии формат НЕ меняется
никогда; любое изменение — новая версия. Версии записей журналов НЕ
вводятся: verbatim-записи принадлежат слоям-владельцам, их форма
определяется принятыми контрактами (H7.4/H7.5/H7.3.1), а не хранилищем.
Записи EJ не несут НИКАКИХ storage-полей — исходный порядок
воспроизводится КОНКАТЕНАЦИЕЙ сегментов в порядке поколений
(Correction B), фазовая классификация prefix/suffix Correction A
УДАЛЕНА.

**Примечание Correction B/C:** документы Correction A использовали
`flush_phases` = {EJ_PREFIX, PJ, EJ_SUFFIX, AJ, METADATA_ACK}. Ревизия
B вводила `flush_cycle_phases` = {PJ, EJ, AJ, METADATA, ACK, WITNESS}.
Ревизия C изменяет порядок хвостовых фаз (WITNESS_PREPARE — пятая,
ACK_COMMIT — шестая: блокер C-1) и формы ack/witness-записей. Поскольку
реализация НЕ начиналась (все стадии — ПРОЕКТ), это изменение формата
ЗАФИКСИРОВАНО как базовое определение версии 1 rev. C; исходные
формулировки сохранены в поставках Stage 0/Correction A/Correction B
(git-история; ZIP-поставки) и в CHANGELOG
(ARCHITECTURE_AUDIT_REPORT §0/§0.1/§0.2). Смешение фазовых моделей
Correction A (prefix/suffix-сегменты), Correction B ({…, ACK, WITNESS})
и rev. C ({…, WITNESS_PREPARE, ACK_COMMIT}) в одном хранилище → BLOCKED
(SCHEMA_VERSION_CONFLICT) — см. §3.

**Примечание Correction D:** ревизия D добавляет в
`storage_format.json` обязательный блок `witness_config` режима F
(witness_root; РАЗЛИЧНЫЕ идентификаторы доменов отказа;
владельческая аттестация независимости — H76-DV-14, гейт H76-C-16).
Поскольку реализация НЕ начиналась, это зафиксировано как базовое
определение версии 1 rev. D. Хранилище с `witness_mode = "F"` без
целого блока `witness_config` (документы rev. C), с совпадающими или
неизвестными идентификаторами доменов или без аттестации →
SCHEMA_VERSION_CONFLICT / H76-B-36 (отказ конфигурации до запуска —
гейт H76-C-16). Идентификаторы доменов и аттестация — метаданные
владельца вне identity-хешей источников (H76-DV-7).

## 2. ОБНАРУЖЕНИЕ НЕИЗВЕСТНОЙ ВЕРСИИ

При загрузке:

1. `version > SUPPORTED_*_SCHEMA_VERSION` текущего кода →
   RECOVERY_BLOCKED, причина `SCHEMA_VERSION_UNSUPPORTED`;
   никакой «best-effort» интерпретации неизвестных форматов;
2. `version` не целое/отрицательное/нулевое → BLOCKED
   (STORAGE_FORMAT_INVALID);
3. смешение версий сегментов одного журнала допускается ТОЛЬКО если
   каждая в `SUPPORTED_INPUT_VERSIONS` (§4); иначе BLOCKED;
4. версия metadata НИЖЕ версии сегментов в пределах одного
   flush_generation → BLOCKED (SCHEMA_VERSION_CONFLICT);
5. **(Correction B, rev. C)** сегмент с `flush_phase` вне закрытого
   словаря {EJ, PJ, AJ} или несогласованной с journal_id → BLOCKED
   (SEGMENT_STRUCTURAL_INVALID); ack-запись/witness-запись неизвестной
   или нецелой версии → BLOCKED (H76-B-33/SCHEMA_VERSION_UNSUPPORTED);
6. **(Correction B/C)** наличие сегментов класса EJ_PREFIX/EJ_SUFFIX
   (артефакты модели Correction A) в хранилище версии 1 rev. C →
   BLOCKED (SCHEMA_VERSION_CONFLICT) — модели несовместимы;
7. **(Correction C)** наличие ack-записей ревизии B (без
   `witness_content_sha256`) или witness-записей ревизии B (с
   `ack_content_sha256` вместо `prev_witness_sha256`) в хранилище
   версии 1 rev. C → BLOCKED (SCHEMA_VERSION_CONFLICT) — модель
   ACK → WITNESS ревизии B несовместима с моделью
   WITNESS_PREPARE → ACK_COMMIT; отсутствие инициализационной записи
   witness-000000 в режиме F (witness-цепочка начинается с witness-000001)
   → BLOCKED (H76-B-33 — разрыв witness-цепочки от якоря);
8. **(Correction D)** `witness_mode = "F"` при отсутствии/нечелости
   блока `witness_config` (документ rev. C), совпадающих или
   неизвестных идентификаторах доменов отказа или отсутствии
   владельческой аттестации → BLOCKED / отказ конфигурации
   (H76-B-36; гейт H76-C-16 — проверяется РАНЬШЕ содержательных
   проверок).

Проверка выполняется РАНЬШЕ любых содержательных проверок
(FORMAT_VALIDATION предшествует INTEGRITY_VALIDATION).

## 3. СОВМЕСТИМОСТЬ СТАРЫХ ФОРМАТОВ

* Читатель версии N поддерживает входные версии из явно объявленного
  закрытого списка `SUPPORTED_INPUT_VERSIONS` (например, версия 2
  читает {1, 2}); чтение более старой версии, не входящей в список,
  — BLOCKED, а не «чтение с оговорками».
* Старые версии читаются БЕЗ конвертации: verbatim-записи инжектируются
  как есть; storage-поля пересчитываются по правилам ТЕХ версий, к
  которым сегмент относится (определение segment_digest зафиксировано
  per segment_schema_version).
* Понижение версии хранилища (запись в более старый формат) ЗАПРЕЩЕНО.
* **(Correction B/C)** если когда-либо будет ратифицирована фазовая
  модель Correction A (prefix/suffix) как отдельная версия — она обязана
  читаться через ЯВНО объявленный список входных версий; смешение
  моделей rev. A, rev. B и rev. C в одном хранилище → BLOCKED
  (SCHEMA_VERSION_CONFLICT). **ВНИМАНИЕ (Correction B): модель rev. A
  НЕ может читаться «как есть» ревизией B без конвертации** —
  реконструкция исходного порядка EJ из prefix/suffix-конкатенации
  запрещена (перестановка). **ВНИМАНИЕ (Correction C): модель rev. B
  (ACK → WITNESS) НЕ может читаться «как есть» ревизией C без
  конвертации** — семантика fallback ревизии B (witness-доказательство
  после ack) несовместима с Case-семантикой rev. C; конвертация
  возможна ТОЛЬКО владельческой миграцией (§4) с полной верификацией
  источника и записью инцидента.

## 4. ПРАВИЛА МИГРАЦИЙ (ТЗ §4.6)

1. **Миграция = добавление, не переписывание.** Новая версия формата
   влечёт НОВЫЕ сегменты (новые поколения) с новым
   `segment_schema_version`; существующие сегменты остаются verbatim
   и никогда не перезаписываются (H76-DV-2/3).
2. **Связь поколений.** Metadata новой версии содержит
   `supersedes_storage_schema_version` (и список унаследованных
   сегментных диапазонов) — явная цепочка преемственности; молчаливая
   смена формата без связи → SCHEMA_VERSION_CONFLICT.
3. **Запрет молчаливого изменения исторических записей**:
   * записи журналов при миграции НЕ изменяются, НЕ дополняются,
     НЕ пересчитываются (в т.ч. `record_sha256`);
   * verbatim остаётся verbatim; пересортировка записей при миграции
     запрещена.
4. **Миграции НЕ меняют принятые identity/digest формулы** (ТЗ §4.6):
   формулы принадлежат слоям-владельцам (six-field EJ/PJ;
   journal_record_identity_payload AJ; P-ID AuditLedger; order/fill/
   transition-формулы H7.5/H7.3.1, включая синтетический
   `reset_clearing_decision_key`) и вне юрисдикции H7.6.
5. **Отказ при неподдерживаемой версии** — см. §2 (fail-closed).
6. Миграция выполняется владельческой командой в CP с полной
   верификацией источника ДО и результата ПОСЛЕ; авто-миграций при
   старте НЕ существует.
7. **(Correction B)** миграция к rev. B из модели Correction A
   (если когда-либо потребуется) обязана: (а) верифицировать источник
   полностью; (б) реконструировать порядок EJ ТОЛЬКО по
   `record_index` (единственный авторитетный порядок) с непрерывностью
   0..n−1; (в) создать НОВЫЕ сегменты/ack-журнал, не перезаписывая
   старые; (г) быть владельческой операцией с инцидент-записью.
8. **(Correction C)** миграция к rev. C из модели rev. B (если
   когда-либо потребуется) обязана: (а) верифицировать источник
   полностью (включая witness-следы ревизии B); (б) создать НОВЫЕ
   witness-цепочку (с witness-000000) и ack-журнал rev. C, не
   перезаписывая старые артефакты; (в) быть владельческой операцией с
   инцидент-записью; (г) НЕ реконструировать «утраченные» ack/witness
   постфактум — неподтверждённые хвосты ревизии B классифицируются по
   правилам rev. C (fail-closed по умолчанию).

## 5. МАТРИЦА «ВЕРСИЯ → ПОВЕДЕНИЕ»

| Ситуация | Поведение |
|---|---|
| все версии поддерживаемы, совпадают с кодом | нормальное восстановление |
| сегмент версии ниже, но в SUPPORTED_INPUT_VERSIONS | читается без конвертации; штампы/digest по правилам его версии |
| сегмент версии выше поддерживаемой | RECOVERY_BLOCKED (SCHEMA_VERSION_UNSUPPORTED) |
| сегмент версии ниже и НЕ в SUPPORTED_INPUT_VERSIONS | RECOVERY_BLOCKED (SCHEMA_VERSION_UNSUPPORTED) |
| смесь несовместимых версий в одном журнале | RECOVERY_BLOCKED (SCHEMA_VERSION_CONFLICT) |
| storage_format.json версии выше | RECOVERY_BLOCKED (SCHEMA_VERSION_UNSUPPORTED) |
| поле версии отсутствует/повреждено | RECOVERY_BLOCKED (STORAGE_FORMAT_INVALID) |
| `flush_phase` неизвестен/несогласован (Correction B: вне {EJ, PJ, AJ}) | RECOVERY_BLOCKED (SEGMENT_STRUCTURAL_INVALID) |
| ack/witness запись неизвестной версии (Correction B/C) | RECOVERY_BLOCKED (SCHEMA_VERSION_UNSUPPORTED / H76-B-33) |
| артефакты модели Correction A (prefix/suffix) в хранилище rev. B/C (Correction B) | RECOVERY_BLOCKED (SCHEMA_VERSION_CONFLICT) |
| артефакты модели Correction B (ack без witness_content_sha256 / witness с ack_content_sha256; фазы {…, ACK, WITNESS}) в хранилище rev. C (Correction C) | RECOVERY_BLOCKED (SCHEMA_VERSION_CONFLICT) |
| witness-цепочка без инициализационной записи witness-000000 в режиме F (Correction C) | RECOVERY_BLOCKED (H76-B-33 — разрыв witness-цепочки от якоря) |

## 6. ЭВОЛЮЦИЯ ФОРМАТА — ОЖИДАЕМЫЕ СЦЕНАРИИ (ПРОЕКТНЫЕ)

| Сценарий | Версионное следствие |
|---|---|
| добавление опционального поля metadata | в v1 принято СТРОГОЕ правило: любое изменение формы = новая версия (никаких «опциональных расширений» без смены версии) |
| добавление нового durable-журнала (напр., upstream) | новая storage_schema_version + журнал добавляется в journal_ids/flush_cycle_phases; старые сегменты не трогаются |
| **(Correction B/C)** добавление witness-режима R (внеузловой anchor) | новая storage_schema_version; witness_schema_version новый; режим N/F остаётся поддерживаемым входом |
| **(Correction C)** переключение witness-режима N ↔ F на существующем хранилище | НЕ поддерживается автоматически (режим фиксируется при инициализации, write-once storage_format.json); переход — владельческая миграция с инцидент-записью (OD-H76-9/11) |
| изменение формы ack-записи / witness-записи | новая ack_schema_version / witness_schema_version; старые записи остаются verbatim; цепочки верифицируются по правилам своих версий (mixing rev. B и rev. C форм в одном хранилище — SCHEMA_VERSION_CONFLICT) |
| изменение определения segment_digest (крайне нежелательно) | новая segment_schema_version; old segment_digest остаётся валидным для своих сегментов |
| смена корня/раскладки (в т.ч. перенос witness-каталога) | новая storage_schema_version; физический перенос — владельческая операция с верификацией |

## 7. ЗАКРЫТИЕ ТРЕБОВАНИЙ ТЗ §4.6

| Требование | Механизм |
|---|---|
| версионирование формата | §1 |
| обнаружение неизвестной версии | §2 (fail-closed) |
| совместимость старых форматов | §3 (явный SUPPORTED_INPUT_VERSIONS, без конвертации) |
| правила миграции | §4 (additive, связанность поколений, владельческая операция) |
| запрет молчаливого изменения исторических записей | §4.3 + H76-DV-3 |
| отказ при неподдерживаемой версии | §2, §5 |
| миграции не меняют identity/digest формулы | §4.4 |
