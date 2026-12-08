# SAMSUNG V4 CORE — H7.6 — STAGE 0 — CORRECTION B
# JOURNAL_OWNERSHIP_AND_DATA_MODEL.md — ВЛАДЕЛЬЦЫ И ФОРМАТЫ
# ДОЛГОВРЕМЕННЫХ ДАННЫХ; ПЕРВИЧНЫЕ ИСТОЧНИКИ И ПРОИЗВОДНЫЕ ПРЕДСТАВЛЕНИЯ
# (ИСПРАВЛЕННАЯ РЕДАКЦИЯ: Correction B — единый сегмент EJ (исходный
#  порядок), ACK-журнал, witness, закрытая таблица D-B B1-B11 вместо
#  D-1…D-8; Correction A/B/D — унаследованные факты сохранены)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Stage 0 — Architecture Design — **CORRECTION B**
(документ 3 из 14)
**Базовый commit:** `94ebe54a01ac925615109bf63cc147c4d0484bce` (main;
production-код идентичен `0d29299f`/`709343c`)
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
| Recovery metadata (манифест) | H7.6 (новый слой) | долговременные metadata-документы (§5) |
| **(Correction B)** ACK-журнал (точка подтверждения) | H7.6 (новый слой) | долговременные ack-записи (§5.4) |
| **(Correction B)** Witness (доказательство fallback) | владелец + H7.6 (режим F) | witness-записи ВНЕ корня хранилища (§5.5) |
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
  (H76-DV-12), а НЕ разбиением журнала.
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
  запрещён). Легальная ДОГОНКА (AJ в памяти отстаёт от подтверждённого
  EJ при живом процессе) — ратифицированный протокол re-delivery
  координатора (`observe_many` + `reconcile`, дедуп Ledger) —
  сохраняется без изменений.

### 2.4 Конфигурационная идентичность — обязательная (metadata)

Хранится в metadata-манифесте (§5) как ЯКОРЯ (hex64), с которыми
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
metadata_content_sha256, границы) — доказательство, а не вторую копию
данных. Witness-запись несёт ТОЛЬКО связку на ack-запись. Снимки VPM
(опциональные) — производное представление, не вторая копия журнала.

## 4. ПЕРВИЧНЫЕ vs ПРОИЗВОДНЫЕ

| Категория | Элементы | Статус |
|---|---|---|
| Первичный durable | verbatim-сегменты EJ/PJ/AJ | единственный источник восстановления |
| Первичная конфигурация | slot identities; значения конфигов у владельца при старте | slot identities невосстановимы из журналов → metadata — их долговременный первичный носитель |
| **Первичная граница durable (Correction B)** | **ACK-журнал (цепочка ack-записей)** | ЕДИНСТВЕННАЯ точка durable-подтверждения (H76-DV-9 rev. B); сам является первичным storage-артефактом, НЕ бизнес-данными |
| Первичное доказательство fallback (Correction B) | witness-записи (режим F, вне корня) | независимый след подтверждений; владелец — хозяин каталога |
| Манифест (производные якоря + первичные slot identities) | metadata-документы | ЧЕТВЁРТАЯ фаза цикла; НЕ точка подтверждения; все производные якоря перепроверяются пересчётом |
| Производное (выводимо, хранится для верификации) | journal digest-якоря, resume-якоря эпох/водяных знаков, checkpoint-ссылки, снимки VPM | ВСЕГДА перепроверяются пересчётом при восстановлении; расхождение → fail-closed, авторитет — verbatim |
| Производное (не хранится) | glue watermark; in-memory реестры; отчёты | восстанавливаются механикой принятых слоёв или честно теряются |

## 5. ФОРМАТЫ АРТЕФАКТОВ (rev. Correction B)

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
номеров сегментов цикла в порядке `journal_local_generation`.)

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
  G — часть неподтверждённого хвоста (D-B B5);
* ВСЕ производные якоря перепроверяются replay'ем при восстановлении;
  slot identities — единственные первичные данные в metadata.

### 5.2 Целостность metadata (INTACT) — ревизия Correction B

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
   (§5.4), чей `metadata_content_sha256` == content-хешу документа
   (связка подтверждения с версией манифеста).

### 5.3 Формат ACK-записи (acks/ack-<flush_generation>.json) — NEW
Correction B

```json
{
  "ack_schema_version": 1,
  "ack_index": 42,                          // монотонный номер подтверждения (== flush_generation)
  "flush_generation": 42,
  "metadata_content_sha256": "<content_sha256 meta-000042.json>",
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

Свойства:
* write-once; атомарный rename; ПЯТАЯ фаза цикла; пишется ТОЛЬКО после
  verify-гейта H76-DV-12 (STORAGE_DESIGN §3.4);
* **единственная точка durable-подтверждения** (H76-DV-9 rev. B):
  цикл G подтверждён ⟺ ack-запись G целая (штамп; цепочка
  `prev_ack_sha256` верифицируется от GENESIS; связка
  `metadata_content_sha256` разрешается в целую metadata G);
* цепочка `prev_ack_sha256`: удаление/подмена НЕ-последней ack-записи
  обнаруживается (разрыв) — H76-B-33; две ack-записи одного поколения —
  H76-B-33; удаление ПОСЛЕДНЕЙ ack-записи локально необнаружимо
  (теорема STORAGE_DESIGN §3.6.1) — закрывается witness + строгим
  правилом H76-DV-10;
* `confirmed_boundary` — независимая копия совместной границы
  (EJ/PJ/AJ подтверждаются РОВНО вместе); сверяется с манифестом
  (расхождение → H76-B-33/H76-B-18).

### 5.4 Формат witness-записи (witness-<flush_generation>.json, вне
корня хранилища; режим F) — NEW Correction B

```json
{
  "witness_schema_version": 1,
  "flush_generation": 42,
  "ack_content_sha256": "<content_sha256 ack-000042.json>",
  "storage_created_at_utc": "<метка владельца; вне identity>",
  "content_sha256": "<штамп H2>"
}
```

Свойства:
* write-once; ШЕСТАЯ (последняя) фаза цикла; каталог — ВНЕ
  `<H76_STORAGE_ROOT>` (владельческий параметр, OD-H76-9); по набору
  witness-записей определяется witness-граница = наибольший G с целой
  witness-записью, чей `ack_content_sha256` разрешается в целую
  ack-запись;
* секвенция: следующий flush-цикл не начинается до завершения witness
  предыдущего (режим F) — гарантирует «ack G ⇒ witness G существует
  (или окно краша ровно между фазами 5-6)»;
* witness-записи НЕ удаляются и НЕ перезаписываются никогда (владелец
  обязан включить каталог в резервное копирование; рекомендации
  SECURITY §4);
* witness НЕ является точкой подтверждения: подтверждение — ack;
  witness — доказательный след для строгого правила fallback
  (H76-DV-10).

## 6. ОПРЕДЕЛЕНИЕ ПОДТВЕРЖДЁННОЙ ГРАНИЦЫ И ЗАКРЫТАЯ ТАБЛИЦА D-B
(Correction B — ЗАМЕНА D-1…D-8 Correction A/D; «?» в итоговой версии
ЗАПРЕЩЕНЫ; правило: отсутствие подтверждения НИКОГДА не трактуется как
доказательство того, что подтверждения никогда не было)

**Подтверждённая граница** = наибольший `flush_generation` G, для
которого ОДНОВРЕМЕННО: metadata G целая (§5.2, включая условие 6 —
связка с ack), ack-запись G целая (штамп + цепочка от GENESIS),
witness-условие H76-C-14 выполнено (режим F). Per-journal граница —
`last_record_index`/`journal_digest` из `confirmed_boundary`
ack-записи (совместная: EJ/PJ/AJ подтверждаются РОВНО вместе).

**Закрытая таблица D-B (B1-B11):**

| # | Наблюдаемое состояние при discovery | Можно ли доказать, что ACK никогда не существовал? | Recovery |
|---|---|---|---|
| B1 | Сегменты поколения G есть; metadata G ОТСУТСТВУЕТ; предыдущая граница G−1 верифицируется полностью | ack-запись G отсутствует → отсутствие НЕ доказательство. Доказательство зависит от witness: (i) режим F, witness-граница == G−1, witness-цепочка верифицирована → ДА, доказано (ack G влечёт witness G; witness G нет ⇒ ack G не был записан) → fallback разрешён; (ii) witness-граница ≥ G → ack G СУЩЕСТВОВАЛ → НО (доказательство ПРОТИВНОГО) → RECOVERY_BLOCKED (H76-B-32); (iii) witness отсутствует/недоступен/режим N → НЕДОКАЗИУЕМО → RECOVERY_BLOCKED (H76-B-31) | RECOVERY_COMPLETE (только подслучай (i), хвост = orphan, в отчёт) или **RECOVERY_BLOCKED** (H76-B-31/32) |
| B2 | Metadata G существует; штамп повреждён | ack-запись G есть → связка metadata_content_sha256 не разрешается → файл МОДИФИЦИРОВАН после ack → «ack существовал» доказано ПОЛОЖИТЕЛЬНО → tamper → **RECOVERY_BLOCKED (H76-B-16)**, fallback ЗАПРЕЩЁН. ack-запись G отсутствует → metadata G — часть неподтверждённого хвоста → правило B1 | **RECOVERY_BLOCKED** (при ack G) или правило B1 (без ack G) |
| B3 | Metadata G была подтверждена, затем удалена | ack-запись G ЦЕЛА (связка указывает на несуществующий документ) → СУЩЕСТВОВАНИЕ ack G доказано ПОЛОЖИТЕЛЬНО → потеря подтверждённого манифеста → **RECOVERY_BLOCKED (H76-B-32)**; fallback ЗАПРЕЩЁН (откат границы маскировал бы потерю). Если удалены И metadata G, И ack G (последний цикл) → witness: witness-запись G целая → доказано СУЩЕСТВОВАНИЕ → **RECOVERY_BLOCKED (H76-B-32)**; witness-запись G тоже удалена → согласованное удаление следов последнего цикла — за границей защиты v1 → состояние = B1(iii) → **RECOVERY_BLOCKED (H76-B-31)** | **RECOVERY_BLOCKED** (все подслучаи; H76-B-32 или H76-B-31) |
| B4 | ACK-запись G существует; metadata G ОТСУТСТВУЕТ | ack-запись ЦЕЛА и ЦЕПОЧКА от GENESIS верифицирована → ack G СУЩЕСТВОВАЛ (положительное доказательство) → metadata подтверждённого цикла удалена → **RECOVERY_BLOCKED (H76-B-32)**; fallback ЗАПРЕЩЁН | **RECOVERY_BLOCKED** |
| B5 | Metadata G существует; ack-запись G ОТСУТСТВУЕТ | metadata — НЕ точка подтверждения; это окно «краш между фазой 4 и фазой 5». Доказательство «ack G не существовал» — по witness как в B1: witness-граница == G−1 → ДА (fallback: хвост = сегменты G + metadata G) ; witness-граница ≥ G → ack был → **RECOVERY_BLOCKED (H76-B-32)**; иначе НЕДОКАЗИУЕМО → **RECOVERY_BLOCKED (H76-B-31)** | RECOVERY_COMPLETE (только witness-подслучай) или **RECOVERY_BLOCKED** |
| B6 | ACK-запись (или witness-запись) повреждена при присутствии | присутствующий полный файл при атомарном rename не может быть «недописанным» → повреждение = пост-записное вмешательство → tamper → **RECOVERY_BLOCKED (H76-B-33)**; fallback ЗАПРЕЩЁН (повреждение последнего ack нельзя «обойти» fallback'ом — это скрыло бы инцидент) | **RECOVERY_BLOCKED** |
| B7 | Внешний witness недоступен (каталог не читается; режим F, диск недоступен) | доказательный механизм недоступен. Если хвост (артефакты свыше подтверждённой границы) ОТСУТСТВУЕТ — доказывать нечего → обычное восстановление продолжается (witness-недоступность фиксируется в отчёте; следующий цикл блокирован до восстановления witness). Если хвост ЕСТЬ → НЕДОКАЗИУЕМО → **RECOVERY_BLOCKED (H76-B-31)**; владелец восстанавливает witness или делает владельческое усечение (§6 STORAGE_DESIGN) | RECOVERY_COMPLETE (без хвоста) или **RECOVERY_BLOCKED (H76-B-31)** |
| B8 | Witness показывает БОЛЕЕ ВЫСОКИЙ generation, чем локальная metadata/ACK-журнал | witness-запись G+1 целая и разрешается в ack G+1, которого локально НЕТ → ack G+1 СУЩЕСТВОВАЛ и локально удалён (с metadata/сегментами) → **RECOVERY_BLOCKED (H76-B-32)** — откат подтверждённой границы ОБНАРУЖЕН; fallback ЗАПРЕЩЁН | **RECOVERY_BLOCKED** |
| B9 | Локальная metadata/ACK-журнал НОВЕЕ доверенного witness | подслучаи: (i) witness-граница == локальная граница − 1 И orphan'ов за границей НЕТ → легальное окно «краш между фазами 5-6» (H76-C-14) → RECOVERY_COMPLETE с фиксацией отставания; (ii) witness-граница == локальная − 1 И orphan'ы ЕСТЬ → протокол запрещает начало цикла G+1 без witness G → нарушение/подмена → **RECOVERY_BLOCKED (H76-B-33)**; (iii) witness-граница ≤ локальная − 2 → потеряно более одного witness-обновления → **RECOVERY_BLOCKED (H76-B-33)** | RECOVERY_COMPLETE (только подслучай (i)) или **RECOVERY_BLOCKED** |
| B10 | Два РАЗНЫХ ack для одного generation | ветвление ACK-журнала → подмена → **RECOVERY_BLOCKED (H76-B-33)**; определение «какой из двух настоящий» НЕ выполняется (fail-closed, владелец) | **RECOVERY_BLOCKED** |
| B11 | Легальный пустой bootstrap | сегментов, metadata, ack, witness НЕТ; `storage_format.json` есть или всё пусто → доказывать нечего | RECOVERED_EMPTY (легальный первый запуск). ВНИМАНИЕ: witness-записи при ПУСТОМ хранилище = хранилище стёрто ПОСЛЕ подтверждений → **RECOVERY_BLOCKED (H76-B-31/32)** |

**Главное правило (Correction B ТЗ §3.4):** fallback на G−1 разрешён
ТОЛЬКО при наличии доказательства, что generation G не был
подтверждён: (i) witness-граница == подтверждённая граница (режим F,
witness-цепочка верифицирована); (ii) вырожденный случай — артефактов
за границей нет физически. Простого отсутствия metadata/ack
НЕДОСТАТОЧНО. Если такого доказательства нет — RECOVERY_BLOCKED
(H76-B-31). Orphan-сегменты НЕ удаляются автоматически; НЕ
подмешиваются в историю; timestamp НЕ используется как доказательство
порядка (только flush_generation и content-хеш-цепочки из содержимого).

**Ревизия формулировок Correction A/D:** D-1 («отсутствие metadata при
целой предыдущей → fallback ДОПУСТИМ») **ОТМЕНЕНА**; D-2 уточнена
(повреждённый штамп metadata: при целом ack G — BLOCKED; без ack G —
часть хвоста, правило B1); D-3/D-4/D-5/D-6/D-7/D-8 семантически
сохранены и включены в D-B (B2/B6, D-3 → строка «целая metadata+ack →
отсутствующий сегмент», B10, B9, B11). Список «?» запрещён — все ячейки
определены.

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

Риск и компенсация — OPEN_DECISIONS_AND_RISKS.md §11 (R-H76-3).

## 8. ТОЧКА СОГЛАСОВАННОСТИ (CP) — ОПРЕДЕЛЕНИЕ (сохранено; уточнено
Correction A/B — snapshot-основа)

Flush-цикл разрешён ТОЛЬКО в точке согласованности (H76-DV-4). CP —
момент, когда ОДНОВРЕМЕННО:

1. glue-координатор в состоянии READY и последний `deliver()` завершился
   статусом RECONCILED (или доставка ещё не начиналась);
2. recovery-сессия H7.5 закрыта (`_recovery_session_open == False`);
3. `engine.recovery_status`, `vpm.recovery_status`,
   `ledger.recovery_status` ∈ {RECOVERED, RECOVERED_EMPTY};
4. неактивен незавершённый RESET-протокол (нет unresolved fills без
   открытой сессии — иначе сначала RecoverySession);
5. **(Correction B, режим F)** witness предыдущего цикла завершён
   (фаза 6 предыдущего flush-цикла) — секвенционное правило H76-DV-11.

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
(CRASH_CONSISTENCY_MATRIX §2.2, §5).

## 9. КЕДЕНС FLUSH — РЕШЕНИЕ (сохранено; уточнено Correction B)

Кеденс — владельческий параметр (OD-H76-4). Предложение: flush после
КАЖДОГО успешного `deliver()` с непустым суффиксом и после завершения
каждой RecoverySession; минимум — не реже границы каждого batch. Чем
реже flush, тем шире окно честной потери неподтверждённого хвоста;
семантика безопасности не меняется (хвост никогда не выдумывается).
**(Correction B)** в режиме F кеденс дополнительно определяет частоту
witness-записей; окно краша между фазами 5-6 (ack→witness) легально и
не влияет на подтверждение (H76-C-14).
