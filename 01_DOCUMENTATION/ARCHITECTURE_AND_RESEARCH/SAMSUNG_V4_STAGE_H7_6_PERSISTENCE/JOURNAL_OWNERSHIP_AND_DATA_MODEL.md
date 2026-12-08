# SAMSUNG V4 CORE — H7.6 — STAGE 0 — CORRECTION D
# JOURNAL_OWNERSHIP_AND_DATA_MODEL.md — ВЛАДЕЛЬЦЫ И ФОРМАТЫ
# ДОЛГОВРЕМЕННЫХ ДАННЫХ; ПЕРВИЧНЫЕ ИСТОЧНИКИ И ПРОИЗВОДНЫЕ ПРЕДСТАВЛЕНИЯ
# (ИСПРАВЛЕННАЯ РЕДАКЦИЯ: Correction D — witness-хранилище в
#  НЕЗАВИСИМОМ ДОМЕНЕ ОТКАЗА (H76-DV-14): «вне корня» недостаточно,
#  требуется подтверждённая владельцем независимость доменов (гейт
#  H76-C-16, witness_config в storage_format.json rev. D); уточнение
#  DC-6 (недоступность witness-домена — H76-B-37); Correction C —
#  порядок WITNESS_PREPARE →
#  ACK_COMMIT, связка witness_content_sha256 в ack, независимая
#  witness-цепочка с инициализационной записью witness-000000, закрытая
#  таблица D-C (Case-семантика) вместо D-B — унаследовано;
#  Correction B — единый
#  сегмент EJ (исходный порядок), ACK-журнал, witness — унаследовано и
#  ревизировано; Correction A/B/D — унаследованные факты сохранены)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Stage 0 — Architecture Design — **CORRECTION D**
(документ 3 из 14)
**Базовый commit:** `1ce30304b1bea101bba8b118fe04d5ad4a5340eb` (main;
поставка Correction C — `984995f4910ca7bd3fd9ba56a0a55d7556724fc2`;
поставка Correction B — `94ebe54a01ac925615109bf63cc147c4d0484bce`)
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION.
**Дата:** 2026-12-08. **Статус:** ПРОЕКТ (не реализация).

---

## 1. ПРИНЦИП ВЛАДЕЛЬЦА И ИСТИНЫ

H7.6 — НЕ владелец бизнес-данных. Владельцы контрактов остаются
принятыми слоями:

| Данные | Владелец (принятый слой) | Первичный источник истины |
|---|---|---|
| ExecutionJournal (EJ) | H7.5 `virtual_execution` | in-memory EJ во время работы процесса; долговременно — verbatim-сегменты EJ |
| PositionJournal (PJ) | H7.3.1 `virtual_position` | in-memory PJ; долговременно — verbatim-сегменты PJ |
| AuditJournal (AJ) | H7.4 `audit_ledger` | in-memory AJ; долговременно — verbatim-сегменты AJ |
| Recovery metadata (манифест) | H7.6 (новый слой) | долговременные metadata-документы (§5.1) |
| **(Correction B)** ACK-журнал (точка подтверждения) | H7.6 (новый слой) | долговременные ack-записи (§5.3) |
| **(Correction B, rev. C/D)** Witness WITNESS_PREPARE (независимая запись-предшественник подтверждения) | владелец + H7.6 (режим F) | witness-записи ВНЕ корня хранилища И В НЕЗАВИСИМОМ ДОМЕНЕ ОТКАЗА (§5.4-5.5; rev. D: H76-DV-14 — независимость доменов подтверждается владельцем, гейт H76-C-16; «вне корня» недостаточно); инициализационная запись witness-000000 — якорь цепочки |
| Конфигурационная идентичность | владельческая композиция (RunSpec/policies) | metadata-якоря (запись) + владелец (значения при старте) |

Правило: **долговременное хранилище хранит verbatim-записи журналов —
оно является ДОЛГОВРЕМЕННЫМ ПЕРВИЧНЫМ ИСТОЧНИКОМ для восстановления
после перезапуска процесса, но НЕ становится новым «источником истины»
для работающего процесса**: во время работы источник истина — живые
объекты журналов и их публичные API. H7.6 в runtime НЕ кеширует записи
и НЕ обслуживает чтения в обход публичных API.

## 2. ЧТО ПОДЛЕЖИТ ДОЛГОВРЕМЕННОМУ ХРАНЕНИЮ — ПОЛНЫЙ ПЕРЕЧЕНЬ

### 2.1 EXECUTION_JOURNAL (EJ) — обязательный

* **Поля записи (8, verbatim):** `record_index`, `kind`, `source`
  ("EXECUTION"), `runtime_instance_id`, `event_time`, `payload`,
  `record_sha256`, `processing_timestamp`
  [ФАКТ virtual_execution/journal.py:92-103].
* **Kinds (закрытый словарь, 11):** `order_created`, `fill_created`,
  `fill_applied`, `order_cancelled`, `reset_cancelled`, `recovery_ack`,
  `order_not_created`, `fill_voided`, `execution_blocked`,
  `execution_protocol_violation`, `execution_evaluation_error`
  [ФАКТ virtual_execution/dictionaries.py:44-56].
* **Identity-формула (не изменяется):** `record_sha256 =
  canonical_sha256({record_index, kind, source, runtime_instance_id,
  event_time, payload})`; `processing_timestamp` и сам `record_sha256`
  вне identity (V-9=B) [ФАКТ identity.py:69-76, 142-144]. `digest()` =
  `canonical_sha256(список identity-форм в порядке record_index)`;
  `all_records()` возвращает записи в порядке record_index
  [ФАКТ journal.py:110-112]; `verify_continuity()` проверяет сквозную
  непрерывность 0..n−1 ВСЕГО журнала [ФАКТ journal.py:182-193].
* **(Correction B — ревизия Correction A) ПОРЯДОК И ХРАНЕНИЕ:**
  фазовая классификация EJ_PREFIX/EJ_SUFFIX (Correction A) **УДАЛЕНА**.
  EJ хранится как ОДНА логическая последовательность: один EJ-сегмент
  на flush-цикл, содержащий ВСЕ новые записи — РОВНО в исходном
  порядке `record_index`, включая `fill_applied` вперемешку с прочими
  kinds. Никакой фильтрации по kind/payload; никакой пересортировки
  (запрещено ТЗ Correction B §2.2). Причинный порядок PJ → EJ
  обеспечивается порядком фаз flush-цикла (PJ-сегмент durable РАНЬШЕ
  EJ-сегмента — STORAGE_DESIGN §3.3) и verify-гейтом подтверждения
  (H76-DV-12 rev. C), а НЕ разбиением журнала.
* **Зачем:** восстановление движка (`engine.recover()` — replay
  собственного EJ), источник доставки glue (audit-слой EXECUTION),
  инвентаризация незавершённых fill'ов для RecoverySession.

### 2.2 POSITION_JOURNAL (PJ) — обязательный

* **Поля записи (8, verbatim):** та же огибающая, source ∈
  {SIGNAL, RESET, EVALUATION, PROTOCOL, RECOVERY}
  [ФАКТ virtual_position/journal.py:106-121].
* **Kinds (7):** `transition`, `advance_confirmation`,
  `position_data_violation`, `position_evaluation_error`,
  `position_reset_observation`, `protocol_violation`,
  `position_recovery_completed` [ФАКТ dictionaries.py:213-229].
  Переходы — закрытый словарь 8 видов
  {OPENED, CLOSED, RESET_CLEARING, ENTRY_IGNORED_POSITION_OPEN,
  EXIT_IGNORED_NO_POSITION, EXECUTION_PRICE_REJECTED,
  POSITION_DATA_UNAVAILABLE, UNSUPPORTED_OPERATION}; state-changing —
  РОВНО {OPENED, CLOSED, RESET_CLEARING} [ФАКТ dictionaries.py:39-48,
  53-57].
* **Identity-формула:** six-field (совместимость EXECUTION ≡ POSITION
  доказана Stage 1/3); identity перехода — `transition_sha256` по
  TRANSITION_IDENTITY_FIELDS [ФАКТ model.py:343-359].
* **(Correction B) RESET-факты PJ:** `position_reset_observation` несёт
  `{reset_repeat, stream_epoch_after, state_version_after, trigger,
  position_cleared, pre_reset_slot}` [ФАКТ manager.py:1264-1278] —
  поле `position_cleared` — дискриминатор «была ли открыта позиция на
  момент RESET» (обязательный для recovery-классификации —
  RECOVERY_PROTOCOL §9). `RESET_CLEARING`-переход несёт СИНТЕТИЧЕСКИЙ
  `decision_sha256 = reset_clearing_decision_key(rid, stream_epoch_after)
  = canonical_sha256({rid, stream_epoch_after, reset_clearing: True})`
  [ФАКТ canonical.py:113-123], `signal_sha256=None`, `verdict_sha256=None`,
  `execution_price_sha256=None`, `pnl_unresolved=True`.
  RESET_CLEARING — НЕ обычный Fill: НЕ требует fill_created/fill_applied
  (класс H76-C-5b).
* **Зачем:** восстановление VPM (`vpm.recover()` — replay ТОЛЬКО
  собственного журнала; PD-13/I-6): позиции, ОБА водяных знака
  (независимо — R11), `reset_version_anchor`, `stream_epoch`, реестры
  state/diag, `position_seq_counter`, period PnL/loss-streak текущей
  эпохи.

### 2.3 AUDIT_JOURNAL (AJ) — обязательный

* **Записи:** AuditJournal H7.4 (огибающая + payload-AuditRecord с
  `audit_index`, `prev_audit_sha256`, `audit_sha256`, run_identity,
  anchors).
* **Зачем:** восстановление AuditLedger (`ledger.recover()` — replay
  СОБСТВЕННОГО журнала, верификация chain от genesis, пересборка
  реестров дедупа `(layer, record_sha256)` и LEDGER-операций
  `ledger_operation_id`) [ФАКТ audit_ledger/ledger.py:211-300].
* **(Correction B) НЕРЕКОНСТРУИРУЕМОСТЬ AJ ИЗ EJ:** AJ НЕ
  пересобирается из подтверждённых source records EJ. Основания:
  (а) AJ покрывает НЕСКОЛЬКО слоёв (V2_ENABLED_LAYERS — не только
  EXECUTION), записи которых отсутствуют в EJ; (б) chain-identity AJ
  (`audit_sha256` от genesis) — собственный контракт AuditLedger;
  «пересборка» породила бы НОВУЮ chain, не совпадающую с
  подтверждённой историей; (в) реестры дедупа/LEDGER-операций
  восстанавливаются только полным replay СОБСТВЕННОГО журнала.
  Точный протокол пересборки из EJ НЕ определяется и НЕ определяется
  как RECOVERY_BLOCKED: потеря подтверждённого AJ-сегмента —
  H76-B-07/H76-B-23 → RECOVERY_BLOCKED (fail-closed; fabrication
  запрещён). Легальная ДОГОНКА живого процесса (re-delivery
  координатора) — не reconstruction и не меняется.

### 2.4 Конфигурационная идентичность — обязательная (metadata)

Хранится в metadata-манифесте (§5.1) как ЯКОРЯ (hex64), с которыми
сравниваются фактически сконфигурированные при старте объекты:

| Якорь | Источник значения | Публичный API сравнения |
|---|---|---|
| `execution_run_id`, `run_spec_sha256` | RunSpec (H3/H5) | `run_registry` / RunSpec.identity |
| `execution_config_sha256` | ExecutionConfig H7.5 | `execution_config_sha256` (models.py) |
| `position_config_sha256` | PositionOperationPolicy H7.3.1 | `vpm.config_sha256` |
| `audit_config_sha256` + метка `ap_v2_execution` | AuditOperationPolicy H7.4 | `ledger.config_sha256` |
| slot identities (`rid → SlotIdentity.as_dict()`) | владельческая регистрация | `SlotIdentity.as_dict()` |

Расхождение любого якоря с фактической конфигурацией →
RECOVERY_BLOCKED (CONFIG_IDENTITY_MISMATCH).

### 2.5 Stream epoch / RESET boundaries — БЕЗ отдельного хранилища

Эпохи и RESET-границы НЕ дублируются в отдельный store: они уже
закодированы в verbatim-записях журналов:

* EJ: `order_cancelled(RESET)` с `reset_anchors`; `reset_cancelled` с
  `{runtime_instance_id, stream_epoch_after, state_version_after,
  trigger, cancelled_orders, voided_fills, applied_fills_recovery,
  digest: digest_for(rid)}` [ФАКТ engine.py:2310-2322];
* PJ: `position_reset_observation` с
  `{reset_repeat, stream_epoch_after, state_version_after, trigger,
  position_cleared, pre_reset_slot}`; `RESET_CLEARING`-переход с
  `before_state` (pre-reset снимок) и синтетическим decision-ключом
  [ФАКТ manager.py:1230-1262];
* AJ: RESET-факты как обычные записи слоёв; chain не разрывается.

Metadata несёт ТОЛЬКО производные resume-якоря (последняя эпоха per
rid и водяные знаки на момент flush) — для кросс-верификации и гейта
продолжения эпох (H76-C-9); их авторитет всегда ниже verbatim журналов:
при расхождении metadata с replay-результатом → RECOVERY_BLOCKED
(METADATA_ANCHOR_MISMATCH).

### 2.6 Состояние, необходимое для безопасного восстановления —
инвентаризация in-memory контейнеров (сохранено Stage 0)

| Контейнер | Восстановимость из durable-журналов | Механизм |
|---|---|---|
| EJ `_records` | ДА (verbatim, исходный порядок) | restore API (OD-H76-1) + `verify_digest` |
| PJ `_records` | ДА (verbatim) | restore API + `verify_digest` |
| AJ chain/реестры | ДА (из AJ; **НЕ из EJ** — §2.3) | `ledger.recover()` |
| Движок: `_orders`, `_decisions`, `_fills`, `_fills_by_order`, `_instruments_by_rid`, `_blocked_rids` | ДА | `engine.recover()` replay EJ |
| Движок: `_order_context` | НЕТ из EJ; НЕ требуется | apply-pair восстановление через `fill_created.recovery_inputs`; `bind_order_context` H7.6 v1 не использует |
| Движок: `_view_read_failures` | НЕТ; сброс в 0 | честное ограничение (OPEN_DECISIONS §7) |
| `_recovery_status` движка/VPM/Ledger | воспроизводится | `recover()`-методы |
| Окно EXECUTION_WINDOW (per-rid) | НЕТ (процесс-локально) | честно: закрытое окно без RESET → `EXECUTION_BLOCKED/CLOSED_WINDOW_K1_UNRESOLVED` — ожидаемая post-restart семантика |
| VPM slots (`rid → SlotIdentity`) | НЕТ из журналов | metadata slot_identities + re-registration (OD-H76-2) |
| VPM `_instances` | ДА | `vpm.recover()` replay PJ |
| Glue watermark | НЕ восстанавливается (H76-DV-5) | новый координатор, watermark −1; дедуп делает повторы no-op |
| Glue QUARANTINED / `_delivery_stopped` / `_recovery_session_open` | НЕТ (процесс-локально) | честный сброс; конфликт выявляется протоколом заново |
| Отчёты/счётчики composition root | НЕТ | вне скоупа восстановления |

## 3. ЗАПРЕТ ДУБЛИРОВАНИЯ

Каждая verbatim-запись хранится РОВНО ОДИН РАЗ — в сегменте СВОЕГО
журнала (Correction B: EJ-записи — в ЕДИНСТВЕННОМ EJ-сегменте своего
цикла; prefix/suffix-дублирования Correction A не существуют).
Metadata НЕ дублирует payload'ы: только hex64-якоря и slot identities.
ACK-запись НЕ дублирует манифест: она несёт СВЯЗКИ (generation,
metadata_content_sha256, witness_content_sha256, границы) —
доказательство, а не вторую копию данных. Witness-запись несёт ТОЛЬКО
связки ПОДГОТОВКИ поколения (metadata_content_sha256,
confirmed_boundary, prev_witness_sha256) — доказательство подготовки,
не копию данных и не подтверждение. Снимки VPM (опциональные) —
производное представление, не вторая копия журнала.

## 4. ПЕРВИЧНЫЕ vs ПРОИЗВОДНЫЕ

| Категория | Элементы | Статус |
|---|---|---|
| Первичный durable | verbatim-сегменты EJ/PJ/AJ | единственный источник восстановления |
| Первичная конфигурация | slot identities; значения конфигов у владельца при старте | slot identities невосстановимы из журналов → metadata — их долговременный первичный носитель |
| **Первичная граница durable (Correction B)** | **ACK-журнал (цепочка ack-записей)** | ЕДИНСТВЕННАЯ точка durable-подтверждения (H76-DV-9 rev. C); сам является первичным storage-артефактом, НЕ бизнес-данными |
| **Первичное доказательство fallback/подготовки (Correction B, rev. C/D)** | witness-записи WITNESS_PREPARE (режим F, вне корня, в независимом домене отказа — rev. D; инициализационная запись witness-000000) | независимый след ПОДГОТОВКИ поколений: witness G отсутствует при верифицированной целой witness-цепочке до G−1 ⇒ ACK G не был записан (Case A/E, H76-DV-10 rev. C); witness G присутствует без ack G ⇒ Case B (fail-closed); witness НЕ подтверждение; доказательная сила witness ОПИРАЕТСЯ на независимый домен отказа (rev. D: H76-DV-14 — при возможном общем носителе с корнем witness-доказательство теряет физическую силу) |
| Манифест (производные якоря + первичные slot identities) | metadata-документы | ЧЕТВЁРТАЯ фаза цикла; НЕ точка подтверждения; все производные якоря перепроверяются пересчётом; НЕ содержит ссылок на witness/ack (ацикличность) |
| Производное (выводимо, хранится для верификации) | journal digest-якоря, resume-якоря эпох/водяных знаков, checkpoint-ссылки, снимки VPM | ВСЕГДА перепроверяются пересчётом при восстановлении; расхождение → fail-closed, авторитет — verbatim |
| Производное (не хранится) | glue watermark; in-memory реестры; отчёты | восстанавливаются механикой принятых слоёв или честно теряются |

## 5. ФОРМАТЫ АРТЕФАКТОВ (rev. Correction C)

### 5.1 Metadata-манифест (meta-<flush_generation>.json)

```json
{
  "meta_schema_version": 1,
  "flush_generation": 42,
  "prev_metadata_sha256": "<content_sha256 документа meta-000041 | \"GENESIS\">",
  "journals": {
    "EXECUTION_JOURNAL": {
      "segments": [17],
      "segments_all": [1, 2, 17],
      "last_record_index": 189, "journal_digest": "<ej.digest()>"
    },
    "POSITION_JOURNAL": {
      "segments": [17],
      "segments_all": [1, 2, 17],
      "last_record_index": 96, "journal_digest": "<pj.digest()>"
    },
    "AUDIT_JOURNAL": {
      "segments": [17],
      "segments_all": [1, 2, 17],
      "last_record_index": 311, "journal_digest": "<aj.digest()>"
    }
  },
  "config_identity": {
    "execution_run_id": "...", "run_spec_sha256": "...",
    "execution_config_sha256": "...",
    "position_config_sha256": "...",
    "audit_config_sha256": "...", "audit_policy_label": "ap_v2_execution"
  },
  "slot_identities": [{"runtime_instance_id": "...", "slot_identity": {...}}],
  "resume_anchors": {
    "<rid>": {"last_stream_epoch": 7, "reset_version_anchor": 10,
               "confirmed_watermark": [7, 25], "applied_watermark": [7, 24],
               "next_expected_epoch": 8}
  },
  "ledger_checkpoint_ref": {"audit_index": 298, "audit_digest": "..."},
  "vpm_snapshot_ref": "snapshots/vpm-state-000042.json",
  "storage_created_at_utc": "<метка владельца; вне identity>",
  "content_sha256": "<штамп H2>"
}
```

(Rev. Correction B: поле `segments_by_phase` Correction A удалено —
фаз EJ_PREFIX/EJ_SUFFIX не существует; per-journal `segments` — список
номеров сегментов цикла в порядке `journal_local_generation`.
Rev. Correction C: состав полей НЕ изменён; ЯВНО зафиксировано —
metadata НЕ содержит ссылок на witness/ack-записи: она пишется в фазе 4,
раньше WITNESS_PREPARE (фаза 5) и ACK_COMMIT (фаза 6), — материальная
гарантия ацикличности хеш-связок.)

Свойства:
* write-once (H76-DV-2); metadata пишется ТОЛЬКО после завершения фаз
  1-3 (полная запись и fsync всех сегментов цикла);
* **cumulative-манифест**: каждая metadata перечисляет ВСЕ
  подтверждённые сегменты всех журналов на момент цикла;
* **цепочка**: `prev_metadata_sha256` — content-хеш предыдущей
  metadata; первый документ ссылается на `"GENESIS"`; порядок
  определяется ТОЛЬКО монотонным `flush_generation` И цепочкой prev-
  ссылок (системное время НЕ используется — ТЗ Correction B §2.3 п.8);
* **НЕ точка подтверждения** (Correction B): metadata G без ack-записи
  G — часть неподтверждённого хвоста (D-C DC-1/DC-5);
* ВСЕ производные якоря перепроверяются replay'ем при восстановлении;
  slot identities — единственные первичные данные в metadata.

### 5.2 Целостность metadata (INTACT) — ревизия Correction B (без
изменений Correction C)

Metadata-документ ЦЕЛЫЙ, если ОДНОВРЕМЕННО:
1. `verify_document_stamp` успешен (content_sha256);
2. структурная форма корректна; `flush_generation` монотонен и
   непрерывен относительно предыдущей целой metadata (+1);
3. `prev_metadata_sha256` == фактический content-хеш предыдущей целой
   metadata (цепочка от GENESIS без разрывов);
4. КАЖДАЯ ссылка манифеста разрешается: сегмент существует, его штамп
   верифицирован, структура корректна, `segment_digest` и
   `prev_segment_digest`-цепочка верифицированы от GENESIS, сквозная
   непрерывность `record_index` каждого журнала сходится с
   `last_record_index` манифеста;
5. не существует ВТОРОЙ целой metadata с тем же `flush_generation`
   (расхождение/ветвление);
6. **(Correction B)** существует ЦЕЛАЯ ack-запись этого поколения
   (§5.3), чей `metadata_content_sha256` == content-хешу документа
   (связка подтверждения с версией манифеста).

### 5.3 Формат ACK-записи (acks/ack-<flush_generation>.json) — rev.
Correction C (Correction B — NEW)

```json
{
  "ack_schema_version": 1,
  "ack_index": 42,                          // монотонный номер подтверждения (== flush_generation)
  "flush_generation": 42,
  "metadata_content_sha256": "<content_sha256 meta-000042.json>",
  "witness_content_sha256": "<content_sha256 witness-000042.json>",   // NEW — Correction C
  "confirmed_boundary": {
    "EXECUTION_JOURNAL": {"last_record_index": 189, "journal_digest": "..."},
    "POSITION_JOURNAL": {"last_record_index": 96, "journal_digest": "..."},
    "AUDIT_JOURNAL": {"last_record_index": 311, "journal_digest": "..."}
  },
  "prev_ack_sha256": "<content_sha256 ack-000041.json | \"GENESIS\">",
  "storage_created_at_utc": "<метка владельца; вне identity>",
  "content_sha256": "<штамп H2>"
}
```

(Состав полей ТЗ Correction C §3: `flush_generation`;
`metadata_content_sha256`; `witness_content_sha256`;
`confirmed_boundary`; `prev_ack_sha256`; `content_sha256`. В режиме N
поле `witness_content_sha256` принимает закрытый сентинел
`"MODE_N_NO_WITNESS"` и верифицируется как РОВНО он; в режиме F поле
обязано быть hex64-штампом, разрешающимся в целую witness-запись G.)

Свойства:
* write-once; атомарный rename; **ШЕСТАЯ (последняя) фаза цикла**
  (rev. C: в ревизии Correction B ack был пятой фазой ПЕРЕД witness —
  порядок отменён как небезопасный, блокер C-1); пишется ТОЛЬКО после
  двухстадийного verify-гейта H76-DV-12 rev. C (VERIFY-1: сегменты +
  metadata; VERIFY-2: WITNESS_PREPARE — STORAGE_DESIGN §3.4);
* **единственная точка durable-подтверждения** (H76-DV-9 rev. C):
  цикл G подтверждён ⟺ ack-запись G целая (штамп; цепочка
  `prev_ack_sha256` верифицируется от GENESIS; связка
  `metadata_content_sha256` разрешается в целую metadata G; связка
  `witness_content_sha256` разрешается в целую witness-запись G —
  режим F; witness-цепочка верифицирована);
* **связка witness_content_sha256 (Correction C):** ack ссылается на
  witness-запись ПОДГОТОВКИ, созданную ДО ack; направление связок
  СТРОГО АЦИКЛИЧНО (сегменты → metadata → witness → ack): witness-запись
  НЕ содержит `ack_content_sha256` (взаимная циклическая зависимость
  запрещена ТЗ Correction C §3);
* цепочка `prev_ack_sha256`: удаление/подмена НЕ-последней ack-записи
  обнаруживается (разрыв) — H76-B-33; две ack-записи одного поколения —
  H76-B-33; удаление ПОСЛЕДНЕЙ ack-записи локально необнаружимо
  (теорема STORAGE_DESIGN §3.6.1) — НО (rev. C) witness-запись G того
  же поколения остаётся во втором месте хранения → Case B →
  RECOVERY_BLOCKED: утрата ack после commit НЕ маскируется fallback'ом;
* `confirmed_boundary` — независимая копия совместной границы
  (EJ/PJ/AJ подтверждаются РОВНО вместе); сверяется с манифестом И с
  witness-записью (расхождение → H76-B-33/H76-B-18).

### 5.4 Формат witness-записи WITNESS_PREPARE (witness-<flush_generation>.json, вне корня хранилища, в независимом домене отказа; режим F) — rev. Correction C/D

```json
{
  "witness_schema_version": 1,
  "record_type": "PREPARE",
  "flush_generation": 42,
  "metadata_content_sha256": "<content_sha256 meta-000042.json>",
  "confirmed_boundary": {
    "EXECUTION_JOURNAL": {"last_record_index": 189, "journal_digest": "..."},
    "POSITION_JOURNAL": {"last_record_index": 96, "journal_digest": "..."},
    "AUDIT_JOURNAL": {"last_record_index": 311, "journal_digest": "..."}
  },
  "prev_witness_sha256": "<content_sha256 witness-000041.json | content_sha256 witness-000000.json | \"GENESIS\">",
  "storage_created_at_utc": "<метка владельца; вне identity>",
  "content_sha256": "<штамп H2>"
}
```

(Состав полей ТЗ Correction C §3: `flush_generation`;
`metadata_content_sha256`; `confirmed_boundary`; `prev_witness_sha256`;
`content_sha256`. Rev. C: witness-запись БОЛЬШЕ НЕ содержит
`ack_content_sha256` — она пишется ДО ack; вместо этого ack содержит
`witness_content_sha256`. Взаимная циклическая зависимость
witness_content_sha256 ↔ ack_content_sha256 ОТСУТСТВУЕТ ПО
ПОСТРОЕНИЮ: witness зависит только от metadata и предыдущей witness-
записи; ack — от metadata, witness и предыдущей ack.)

Свойства:
* write-once; **ПЯТАЯ фаза цикла — ДО ACK_COMMIT** (rev. C: в ревизии
  Correction B witness был шестой (последней) фазой ПОСЛЕ ack — этот
  порядок ОТМЕНЁН как небезопасный); каталог — ВНЕ
  `<H76_STORAGE_ROOT>` (владельческий параметр, OD-H76-9) И — **(rev.
  Correction D, H76-DV-14)** — В НЕЗАВИСИМОМ ДОМЕНЕ ОТКАЗА (два
  каталога одного физического диска НЕ образуют независимые домены
  отказа; вариант размещения — закрытая таблица STORAGE_DESIGN §3.10;
  независимость подтверждается владельческой аттестацией, гейт
  H76-C-16); запись
  атомарна, fsync файла И каталога witness-каталога (ТЗ Correction C
  §3; rev. D: fsync выполняется и проверяется В ДОМЕНЕ witness —
  долговечность witness-домена НЕ выводится из долговечности
  основного);
* **НЕ является точкой подтверждения** (ТЗ Correction C §3/§4):
  подтверждение — ТОЛЬКО ACK_COMMIT; witness-запись без ack-записи
  (Case B) → RECOVERY_BLOCKED (H76-B-31), НИКОГДА не трактуется как
  «подтверждено»; witness-запись НЕ запускает никакой функциональной
  семантики подтверждения;
* **независимая непрерывная цепочка**: `prev_witness_sha256` — content-
  хеш предыдущей witness-записи (для первого цикла —
  инициализационной записи `witness-000000`, §5.5); цепочка
  верифицируется от `witness-000000`/`"GENESIS"` без разрывов,
  ветвлений и дублей поколения (H76-C-14 rev. C; H76-B-33);
* по набору witness-записей определяется witness-граница = наибольший G
  с целой witness-записью G (штамп + связка `metadata_content_sha256`
  разрешается в целую metadata G);
* witness-записи НЕ удаляются и НЕ перезаписываются никогда (владелец
  обязан включить каталог в резервное копирование; рекомендации
  SECURITY §4; в режиме F witness-каталог — обязательный элемент
  восстановления: верификация ack-цепочки включает разрешение
  `witness_content_sha256`);
* **Case-семантика (rev. C):** witness G присутствует + ack G
  присутствует (все связки/цепочки корректны) → поколение G
  подтверждено (Case D); witness G присутствует + ack G отсутствует →
  Case B → RECOVERY_BLOCKED; witness G отсутствует (при целой цепочке
  до G−1) + ack G отсутствует → Case A/E → ACK G не мог быть записан →
  доказуемый fallback; ack G присутствует + witness G отсутствует →
  Case C → RECOVERY_BLOCKED (H76-B-32).

### 5.5 Инициализационная witness-запись (witness-000000.json) — NEW
Correction C (блокер C-2)

```json
{
  "witness_schema_version": 1,
  "record_type": "INIT",
  "flush_generation": 0,
  "metadata_content_sha256": "GENESIS_INIT",
  "confirmed_boundary": {
    "EXECUTION_JOURNAL": {"last_record_index": -1, "journal_digest": "GENESIS"},
    "POSITION_JOURNAL": {"last_record_index": -1, "journal_digest": "GENESIS"},
    "AUDIT_JOURNAL": {"last_record_index": -1, "journal_digest": "GENESIS"}
  },
  "prev_witness_sha256": "GENESIS",
  "storage_created_at_utc": "<метка владельца; вне identity>",
  "content_sha256": "<штамп H2>"
}
```

Свойства:
* создаётся РОВНО ОДИН РАЗ владельческой командой `init_storage`
  (intent INITIALIZE_NEW) в режиме F, ДО первого flush-цикла;
* `record_type = "INIT"` и `flush_generation = 0` — закрытые
  сентинелы; `metadata_content_sha256 = "GENESIS_INIT"` — закрытый
  сентинел (не ссылка на реальный манифест);
* верифицируемое свидетельство факта создания хранилища во ВТОРОМ
  месте хранения: пустой корень + присутствующая witness-цепочка
  (начиная с `witness-000000`) → доказано, что хранилище
  инициализировалось → RECOVERY_BLOCKED (H76-B-35
  STORE_WIPED_AFTER_INIT) — пустое хранилище НЕ принимается за новое;
* якорь непрерывности witness-цепочки: witness-000001 (первый цикл)
  ссылается `prev_witness_sha256` на `witness-000000`; цепочка от
  INIT не имеет «доистории» — удаление/подмена любой witness-записи,
  КРОМЕ последней, обнаружимо разрывом;
* в режиме N инициализационная запись НЕВОЗМОЖНА (нет второго места) —
  ограничение честно зафиксировано (STORAGE_DESIGN §3.8; различение
  «новое/стёртое» — ТОЛЬКО владельческая декларация);
* write-once; НИКОГДА не удаляется и не перезаписывается.

## 6. ОПРЕДЕЛЕНИЕ ПОДТВЕРЖДЁННОЙ ГРАНИЦЫ И ЗАКРЫТАЯ ТАБЛИЦА D-C
(rev. Correction C — ЗАМЕНА таблицы D-B B1-B11 ревизии Correction B;
«?» в итоговой версии ЗАПРЕЩЕНЫ; правило: отсутствие подтверждения
НИКОГДА не трактуется как доказательство того, что подтверждения
никогда не было; НЕ трактовать наличие/отсутствие файла само по себе
как доказательство, если это не следует из нового порядка записи и
независимой цепочки — ТЗ Correction C §4)

**Подтверждённая граница** = наибольший `flush_generation` G, для
которого ОДНОВРЕМЕННО: ack-запись G целая (§5.3: штамп; цепочка
`prev_ack_sha256` от GENESIS; связка `metadata_content_sha256` → целая
metadata G (§5.2); связка `witness_content_sha256` → целая witness-
запись G (§5.4) — режим F), metadata G целая (§5.2),
witness-цепочка верифицирована от `witness-000000`/`"GENESIS"`
(H76-C-14 rev. C). Per-journal граница —
`last_record_index`/`journal_digest` из `confirmed_boundary`
ack-записи (совместная: EJ/PJ/AJ подтверждаются РОВНО вместе).

**Закрытая таблица D-C (DC-1…DC-16) — Case-семантика ТЗ Correction C
§4 (Cases A–F) + перенесённые аномалии:**

| # | Наблюдаемое состояние при discovery | Можно ли доказать, что ACK никогда не существовал? | Recovery |
|---|---|---|---|
| DC-1 | **Case A:** сегменты G И metadata G существуют; witness-запись G ОТСУТСТВУЕТ; ack-запись G ОТСУТСТВУЕТ; предыдущая witness-цепочка цела и заканчивается G−1 (режим F) | ДА (доказательство по НОВОМУ ПОРЯДКУ ЗАПИСИ): ACK_COMMIT невозможен без верифицированной WITNESS_PREPARE G; witness-цепочка непрерывна до G−1 и write-once ⇒ witness G не был записан (краш не удаляет записанный fsync-файл) ⇒ ACK G не мог быть записан → fallback разрешён (H76-DV-10 rev. C) | RECOVERY_COMPLETE (хвост = сегменты G + metadata G — orphan, в отчёт) |
| DC-2 | **Case B:** witness-запись G существует; ack-запись G ОТСУТСТВУЕТ (сегменты/metadata G — присутствуют по построению фаз 1-4) | НЕТ и НЕДОКАЗУЕМО: невозможно отличить «краш до ACK_COMMIT» от «ACK записан и впоследствии утрачен» (теорема локальной неразличимости для ack как последнего артефакта) → автоматический fallback ЗАПРЕЩЁН (ТЗ Correction C §4 Case B) | **RECOVERY_BLOCKED (H76-B-31)**; владелец: расследование, резервная копия или явное усечение (OD-H76-10) |
| DC-3 | **Case C:** ack-запись G существует; witness-запись G ОТСУТСТВУЕТ (режим F) | Не требуется: ack содержит `witness_content_sha256`, который не разрешается → нарушение протокола или потеря доказательства (по протоколу ack не мог быть записан без witness) | **RECOVERY_BLOCKED (H76-B-32)** — доказанная потеря witness-записи подтверждённого поколения |
| DC-4 | **Case D:** ack-запись G И witness-запись G существуют; все хеши и цепочки корректны (witness_content_sha256 разрешается; metadata_content_sha256 разрешается; prev-цепочки от GENESIS/INIT без разрывов) | Не требуется: подтверждение ДОКАЗАНО позитивно | Поколение G ПОДТВЕРЖДЕНО → RECOVERY_COMPLETE (штатное восстановление) |
| DC-5 | **Case E:** ack G отсутствует; witness G отсутствует; есть ЧАСТИЧНЫЕ артефакты G (любое подмножество сегментов/метаданных — хвост неполон); witness-цепочка цела до G−1 (режим F) | ДА — ТОЛЬКО при доказуемой непрерывности witness-цепочки и соблюдении нового порядка записи (тот же аргумент, что DC-1; неполнота хвоста — следствие краша в фазах 1-4, ДО witness) → fallback разрешён | RECOVERY_COMPLETE (orphan-хвост в отчёт; НИКАКАЯ часть хвоста не загружается) |
| DC-6 | **Case F:** witness недоступен / повреждён / имеет разрыв или ветвление (режим F) | Не требуется: доказательный механизм неполон. При наличии неподтверждённого хвоста — fail-closed. В режиме F witness-каталог обязателен для верификации ack-цепочки (связки witness_content_sha256) → недоступность блокирует определение подтверждённой границы | **RECOVERY_BLOCKED (H76-B-33 при повреждении/разрыве/ветвлении; rev. D: недоступность witness-ДОМЕНА целиком — H76-B-37 STORAGE_DOMAIN_UNAVAILABLE, уточнение прежнего H76-B-31; отказ witness-носителя/потеря каталога — disaster-серия X2/X4(б)/X8)**; владелец восстанавливает witness-домен из резервной копии (риск устаревшей копии — X11); автоматическая деградация режима ЗАПРЕЩЕНА |
| DC-7 | Metadata G существует; штамп повреждён; ack-запись G есть | Не требуется: связка `metadata_content_sha256` не разрешается → файл МОДИФИЦИРОВАН после ack → tamper доказан позитивно | **RECOVERY_BLOCKED (H76-B-16)**, fallback ЗАПРЕЩЁН |
| DC-8 | Metadata G существует; штамп повреждён; ack G И witness G отсутствуют; witness-цепочка цела до G−1 | ДА (как DC-1/DC-5: metadata G — часть неподтверждённого хвоста) → правило DC-1/DC-5 | RECOVERY_COMPLETE (fallback, режим F) или **RECOVERY_BLOCKED (H76-B-31)** (режим N / нет доказательства) |
| DC-9 | Metadata G была подтверждена, затем удалена (ack-запись G ЦЕЛА; witness-запись G цела; связки указывают на несуществующий документ) | Не требуется: СУЩЕСТВОВАНИЕ ack G доказано ПОЛОЖИТЕЛЬНО (целая запись + witness-связка) → потеря подтверждённого манифеста | **RECOVERY_BLOCKED (H76-B-32)**; fallback ЗАПРЕЩЁН (откат границы маскировал бы потерю) |
| DC-10 | ACK-запись G существует; metadata G ОТСУТСТВУЕТ | Не требуется: ack-запись ЦЕЛА и ЦЕПОЧКА от GENESIS верифицирована → ack G СУЩЕСТВОВАЛ (положительное доказательство) | **RECOVERY_BLOCKED (H76-B-32)**; fallback ЗАПРЕЩЁН |
| DC-11 | Witness-запись G существует; metadata G ОТСУТСТВУЕТ; ack G отсутствует | Не требуется: связка `metadata_content_sha256` witness-записи не разрешается → протокольное нарушение/потеря (подготовка не может ссылаться на несуществующий манифест — фаза 4 предшествует фазе 5) | **RECOVERY_BLOCKED (H76-B-32)** |
| DC-12 | Две РАЗНЫХ ack-записи одного generation / две witness-записи одного generation | Не требуется: ветвление цепочки → подмена | **RECOVERY_BLOCKED (H76-B-33)**; определение «какой из двух настоящий» НЕ выполняется (fail-closed, владелец) |
| DC-13 | Ack-запись или witness-запись повреждена при присутствии; разрыв prev_ack_sha256 / prev_witness_sha256 | Не требуется: присутствующий полный файл при атомарном rename не может быть «недописанным» → повреждение = пост-записное вмешательство → tamper | **RECOVERY_BLOCKED (H76-B-33)**; fallback ЗАПРЕЩЁН (повреждение последнего ack нельзя «обойти» fallback'ом — это скрыло бы инцидент) |
| DC-14 | Witness-граница и ack-граница расходятся: (а) witness показывает G+1, ack-цепочка заканчивается G (Case B по форме); (б) ack-цепочка показывает G, witness-граница G−1 (Case C по форме) | (а) witness G+1 целая, ack G+1 отсутствует → Case B (недоказуемо) → fail-closed; (б) ack G целая, witness G отсутствует → Case C (нарушение протокола/потеря доказательства) | (а) **RECOVERY_BLOCKED (H76-B-31)**; (б) **RECOVERY_BLOCKED (H76-B-32)** |
| DC-15 | Пустой корень (нет storage_format.json/сегментов/metadata/ack): (а) witness-цепочка присутствует (режим F: witness-000000 или далее); (б) witness-каталог пуст/отсутствует; (в) witness-записи циклов (G ≥ 1) при пустом корне | (а) хранилище СУЩЕСТВОВАЛО — доказано независимым следом → пустое хранилище НЕ принимается за новое; (б) история НЕИЗВЕСТНА (первое создание / полное удаление / потеря всего — неразличимы; в режиме N ограничение честно зафиксировано) → без явной владельческой декларации RECOVERED_EMPTY запрещён; (в) протокольное нарушение — следы циклов без хранилища | (а) **RECOVERY_BLOCKED (H76-B-35 STORE_WIPED_AFTER_INIT)**; (б) **RECOVERY_BLOCKED (H76-B-34 EMPTY_STORE_HISTORY_UNPROVABLE)** при intent RECOVER_EXISTING; переход в RECOVERED_EMPTY — ТОЛЬКО через явную владельческую инициализацию (intent INITIALIZE_NEW; STORAGE_DESIGN §3.8); (в) **RECOVERY_BLOCKED (H76-B-35)** |
| DC-16 | Сегменты «из будущего» / цепочки: сегмент подтверждённой истории отсутствует при целых metadata+ack; разрыв metadata-цепочки; конфликт sequence (дыры/дубли record_index, пропуски поколений) | Не требуется | **RECOVERY_BLOCKED (H76-B-07/H76-B-17/H76-B-14/H76-B-30/H76-B-29)**; fallback ЗАПРЕЩЁН (удаление подтверждённого сегмента/истории нельзя маскировать) |

**Главное правило fallback (rev. C — ТЗ Correction C §4; замена
правила ревизии Correction B):** fallback на G−1 разрешён ТОЛЬКО при
наличии доказательства, что ACK G не был записан: (i) witness-цепочка
верифицирована непрерывной от `witness-000000` до G−1 И witness-запись
G ОТСУТСТВУЕТ (режим F; Case A/E — по новому порядку записи
ACK_COMMIT невозможен без WITNESS_PREPARE); (ii) вырожденный случай —
артефактов за границей нет физически. Простого отсутствия metadata/ack
НЕДОСТАТНО. Witness-запись G ПРИСУТСТВУЕТ без ack-записи G → Case B →
RECOVERY_BLOCKED (H76-B-31) — автоматический fallback ЗАПРЕЩЁН.
Если такого доказательства нет — RECOVERY_BLOCKED (H76-B-31).
Orphan-сегменты НЕ удаляются автоматически; НЕ подмешиваются в
историю; timestamp НЕ используется как доказательство порядка (только
flush_generation и content-хеш-цепочки из содержимого).

**Ревизия формулировок Correction B (история):** таблица D-B B1-B11
ревизии Correction B заменена D-C. Изменения семантики: B1/B5
(отсутствие metadata/ack при witness-доказательстве) → DC-1/DC-5 —
доказательство теперь ОСНОВАНО НА НОВОМ ПОРЯДКЕ (отсутствие witness G
при целой цепочке ⇒ ack не записан), а не на «witness-границе ==
подтверждённой» после ack; B8 (witness выше локальной границы —
доказательство утраты ack) → DC-14(а) — в новом порядке witness выше
ack-границы — это Case B (недоказуемо, fail-closed), а не позитивное
доказательство утраты; B9(i) (легальное окно «ack без witness»)
→ УДАЛЕНО: окно ack→witness больше не существует (witness предшествует
ack); вместо него легальное окно witness→ack (Case B) — fail-closed;
B11 (легальный bootstrap пустого хранилища) → DC-15 — заменён явной
владельческой инициализацией и кодами H76-B-34/35 (блокер C-2).
B2/B3/B4/B6/B7/B10 семантически сохранены и включены в
DC-7/DC-8/DC-9/DC-10/DC-13/DC-6/DC-12 (B7 переопределён: в режиме F
witness-каталог обязателен для верификации ack-цепочки — его
недоступность блокирует восстановление при любом хвосте и при
неверифицируемой ack-цепочке). Список «?» запрещён — все ячейки
определены.

**Примечание о нумерации коррекций (Correction C):** маркеры
«Correction C ТЗ §5» в исторических разделах Stage 0/Correction A
(двусторонняя сверка EJ↔PJ, гейты H76-C-5a/5b/5c) относятся к
ИСХОДНОЙ серии коррекций Stage 0 и сохранены дословно как история;
настоящая поставка — CORRECTION C (ACK COMMIT ORDER, WITNESS PROTOCOL
& EMPTY-STORE BOOTSTRAP, базовый commit `984995f`) — отдельное
последующее событие истории поставок.

## 7. UPSTREAM-ЖУРНАЛЫ (Reader/Signal/Risk/Decision) — НЕ ПЕРСИСТЕНТЯТСЯ
В v1 (решение Stage 0 сохранено)

Обоснование:
1. Recovery критический путь — EJ/PJ/AJ;
2. Upstream-слои потребляют ВНЕШНИЙ поток событий; их журналы —
   производные от потока;
3. `DecisionJournal` (H.6) структурно не имеет per-record
   `record_sha256` — verbatim-восстановимость с per-record
   tamper-evidence невозможна без изменения защищённого слоя;
4. Ledger-слой DECISION_STREAM/SIGNAL/RISK восстанавливается из AJ.

Риск и компенсация — OPEN_DECISIONS_AND_RISKS.md §13 (R-H76-3).

## 8. ТОЧКА СОГЛАСОВАННОСТИ (CP) — ОПРЕДЕЛЕНИЕ (сохранено; уточнено
Correction A/B — snapshot-основа; ревизия Correction C — секвенционное
правило)

Flush-цикл разрешён ТОЛЬКО в точке согласованности (H76-DV-4). CP —
момент, когда ОДНОВРЕМЕННО:

1. glue-координатор в состоянии READY и последний `deliver()` завершился
   статусом RECONCILED (или доставка ещё не начиналась);
2. recovery-сессия H7.5 закрыта (`_recovery_session_open == False`);
3. `engine.recovery_status`, `vpm.recovery_status`,
   `ledger.recovery_status` ∈ {RECOVERED, RECOVERED_EMPTY};
4. неактивен незавершённый RESET-протокол (нет unresolved fills без
   открытой сессии — иначе сначала RecoverySession);
5. **(rev. C)** ACK_COMMIT предыдущего цикла завершён (фаза 6
   предыдущего flush-цикла) — секвенционное правило H76-DV-11 rev. C:
   следующий flush-цикл не начинается до завершения ACK_COMMIT
   предыдущего поколения (ТЗ Correction C §3).

В момент начала flush-цикла фиксируется ЕДИНЫЙ snapshot содержимого
трёх журналов; ВСЕ фазы цикла пишут из него (дочитывания запрещены) —
это исключает смешение поколений внутри цикла (ТЗ Correction B §2.3
п.7). Flush вне CP → отказ (fail-closed, ноль эффектов). Обоснование:
в CP состояния трёх журналов взаимно согласованы (каждый начатый
fill-цикл завершён — `fill_created` → PJ transition → `fill_applied`
едины в памяти), поэтому подтверждение цикла ЦЕЛИКОМ переносит в
durable-мир согласованную пару (PJ transition, EJ fill_applied);
каждое промежуточное состояние частично завершённого цикла записи
классифицировано как НЕПОДТВЕРЖДАЕМЫЙ хвост и НИКОГДА не загружается
(CRASH_CONSISTENCY_MATRIX §2.2, §5, §6).

## 9. КЕДЕНС FLUSH — РЕШЕНИЕ (сохранено; уточнено Correction B;
ревизия Correction C)

Кеденс — владельческий параметр (OD-H76-4). Предложение: flush после
КАЖДОГО успешного `deliver()` с непустым суффиксом и после завершения
каждой RecoverySession; минимум — не реже границы каждого batch. Чем
реже flush, тем шире окно честной потери неподтверждённого хвоста;
семантика безопасности не меняется (хвост никогда не выдумывается).
**(Correction B)** в режиме F кеденс дополнительно определяет частоту
witness-записей. **(Correction C — ревизия)** окно краша между фазами
5-6 (WITNESS_PREPARE → ACK_COMMIT) легально по записи, но создаёт
Case B — fail-closed состояние (RECOVERY_BLOCKED при рестарте):
кеденс определяет частоту ПОТЕНЦИАЛЬНЫХ Case B-состояний так же, как и
частоту окон потери хвоста; секвенционное правило «следующий цикл не
начинается до завершения ACK_COMMIT предыдущего» — часть протокола,
не параметр.
