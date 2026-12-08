# SAMSUNG V4 CORE — H7.6 — STAGE 0 — CORRECTION A
# JOURNAL_OWNERSHIP_AND_DATA_MODEL.md — ВЛАДЕЛЬЦЫ И ФОРМАТЫ
# ДОЛГОВРЕМЕННЫХ ДАННЫХ; ПЕРВИЧНЫЕ ИСТОЧНИКИ И ПРОИЗВОДНЫЕ ПРЕДСТАВЛЕНИЯ
# (ИСПРАВЛЕННАЯ РЕДАКЦИЯ: Correction A — фазовая классификация EJ;
#  Correction B — RESET_CLEARING-факты; Correction D — metadata-ack)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Stage 0 — Architecture Design — **CORRECTION A**
(документ 3 из 14)
**Базовый commit:** `0d29299fd57bbbe8eeb6bfd1f3908dadf1aebe46` (main)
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
| Recovery metadata (metadata-ack) | H7.6 (новый слой) | долговременные metadata-документы (§5) |
| Конфигурационная идентичность | владельческая композиция (RunSpec/policies) | metadata-якоря (запись) + владелец (значения при старте) |

Правило: **долговременное хранилище хранит verbatim-записи журналов —
оно является ДОЛГОВРЕМЕННЫМ ПЕРВИЧНЫМ ИСТОЧНИКОМ для восстановления
после перезапуска процесса, но НЕ становится новым «источником истины»
для работающего процесса**: во время работы источник истины — живые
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
  `canonical_sha256(список identity-форм в порядке record_index)`.
* **(Correction A) Фазовая классификация (storage-правило, не изменение
  семантики EJ):**
  * `EJ_SUFFIX`-класс — записи, payload которых содержит
    `transition_binding`: РОВНО kind `fill_applied` (штатный:
    `{fill_sha256, order_sha256, transition_binding:<10 полей>}`
    [ФАКТ engine.py:2182-2187]; recovery-вариант того же kind с
    `{recovery: true, classification, k2a}`). Эти записи ссылаются на
    PJ-переход через `transition_binding.transition_sha256` и пишутся
    в фазе 3 flush-цикла — ПОСЛЕ PJ-фазы.
  * `EJ_PREFIX`-класс — остальные 10 kinds. Они не ссылаются на
    PJ-переходы и пишутся в фазе 1 — ДО PJ-фазы. Сюда входят и записи
    RESET-протокола движка (`order_cancelled(RESET)`,
    `reset_cancelled`), которые фактически аппендятся ДО `vpm.on_reset`
    [ФАКТ engine.py:2265-2322; composition.py:730→744].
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
  РОВНО {OPENED, CLOSED, RESET_CLEARING} [ФАКТ dictionaries.py:53-57].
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

### 2.4 Конфигурационная идентичность — обязательная (metadata)

Хранится в metadata-документе (§5) как ЯКОРЯ (hex64), с которыми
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
| EJ `_records` | ДА (verbatim) | restore API (OD-H76-1) + `verify_digest` |
| PJ `_records` | ДА (verbatim) | restore API + `verify_digest` |
| AJ chain/реестры | ДА (из AJ) | `ledger.recover()` |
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
журнала и СВОЕЙ фазы (Correction A: prefix/suffix — фазы одного
журнала, дублирования не создают: каждая запись попадает РОВНО в одну
фазу РОВНО одного цикла). Metadata НЕ дублирует payload'ы: только
hex64-якоря и slot identities. Снимки VPM (опциональные) —
производное представление, не вторая копия журнала.

## 4. ПЕРВИЧНЫЕ vs ПРОИЗВОДНЫЕ

| Категория | Элементы | Статус |
|---|---|---|
| Первичный durable | verbatim-сегменты EJ/PJ/AJ (по фазам) | единственный источник восстановления |
| Первичная конфигурация | slot identities; значения конфигов у владельца при старте | slot identities невосстановимы из журналов → metadata — их долговременный первичный носитель |
| Первичная граница durable (Correction D) | metadata-ack-цепочка | определяет «последний подтверждённый durable sequence»; сама является первичным storage-артефактом, НЕ бизнес-данными |
| Производное (выводимо, хранится для верификации) | journal digest-якоря, resume-якоря эпох/водяных знаков, checkpoint-ссылки, снимки VPM | ВСЕГДА перепроверяются пересчётом при восстановлении; расхождение → fail-closed, авторитет — verbatim |
| Производное (не хранится) | glue watermark; in-memory реестры; отчёты | восстанавливаются механикой принятых слоёв или честно теряются |

## 5. ФОРМАТ METADATA-ACK (meta-<flush_generation>.json)
(rev. Correction D)

### 5.1 Содержимое

```json
{
  "meta_schema_version": 1,
  "flush_generation": 42,
  "prev_metadata_sha256": "<content_sha256 документа meta-000041 | \"GENESIS\">",
  "flush_phases": ["EJ_PREFIX", "PJ", "EJ_SUFFIX", "AJ", "METADATA_ACK"],
  "journals": {
    "EXECUTION_JOURNAL": {
      "segments_by_phase": {"EJ_PREFIX": [17], "EJ_SUFFIX": [18]},
      "segments_all": [1, 2, 17, 18],
      "last_record_index": 189, "journal_digest": "<ej.digest()>"
    },
    "POSITION_JOURNAL": {
      "segments_by_phase": {"PJ": [17]},
      "segments_all": [1, 2, 17],
      "last_record_index": 96, "journal_digest": "<pj.digest()>"
    },
    "AUDIT_JOURNAL": {
      "segments_by_phase": {"AJ": [17]},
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

### 5.2 Свойства

* write-once (H76-DV-2); metadata пишется ТОЛЬКО после завершения
  фаз 1-4 (полная запись и fsync всех сегментов цикла);
* **cumulative-манифест**: каждая metadata перечисляет ВСЕ
  подтверждённые сегменты всех журналов на момент цикла — одна целая
  metadata полностью описывает подтверждённую историю;
* **цепочка**: `prev_metadata_sha256` — content-хеш предыдущей
  metadata; первый документ ссылается на `"GENESIS"`; порядок
  определяется ТОЛЬКО монотонным `flush_generation` И цепочкой prev-
  ссылок (Correction D ТЗ §6: системное время НЕ используется как
  доказательство порядка записей);
* ВСЕ производные якоря перепроверяются replay'ем при восстановлении;
  slot identities — единственные первичные данные в metadata.

### 5.3 Определение подтверждённой границы и правила fallback
(инвариант H76-DV-9 — Correction D; закрытая таблица D-1…D-8 —
обязательные ответы ТЗ Correction D §6)

**Целостность metadata (INTACT)** — metadata-документ ЦЕЛЫЙ, если
ОДНОВРЕМЕННО:
1. `verify_document_stamp` успешен (content_sha256);
2. структурная форма корректна; `flush_generation` монотонен и
   непрерывен относительно предыдущей целой metadata (+1);
3. `prev_metadata_sha256` == фактический content-хеш предыдущей целой
   metadata (цепочка от GENESIS без разрывов);
4. КАЖДая ссылка манифеста разрешается: сегмент существует, его штамп
   верифицирован, структура корректна, `segment_digest` и
   `prev_segment_digest`-цепочка верифицированы от GENESIS, сквозная
   непрерывность `record_index` каждого журнала сходится с
   `last_record_index` манифеста;
5. не существует ВТОРОЙ целой metadata с тем же `flush_generation`
   (расхождение/ветвление).

**Последний подтверждённый durable sequence** = `flush_generation`
последней ЦЕЛОЙ metadata; per-journal граница —
`last_record_index`/`journal_digest` её манифеста.

**Обнаружение и поведение (закрытая таблица):**

| # | Наблюдение при discovery | Классификация | Поведение |
|---|---|---|---|
| D-1 | Сегменты поколения G присутствуют; metadata G ОТСУТСТВУЕТ; предыдущая целая metadata G−1 верифицируется ПОЛНОСТЬЮ | окно «краш между записью сегмента и ack» ( Correction E сценарий 5) | **fallback ДОПУСТИМ**: подтверждённая граница = G−1; сегменты ≥G — orphan (диагностика; не загружаются; не удаляются) |
| D-2 | Metadata G присутствует, штамп повреждён | пост-ack вмешательство (атомарность rename: присутствующий файл полный) | **RECOVERY_BLOCKED (H76-B-16); fallback ЗАПРЕЩЁН** — ревизия против Stage 0 («использовать предыдущую») |
| D-3 | Целая metadata G ссылается на ОТСУТСТВУЮЩИЙ сегмент | удаление подтверждённого сегмента | **RECOVERY_BLOCKED (H76-B-07); fallback ЗАПРЕЩЁН** — принял бы мы более старое metadata, скрыли бы потерю уже подтверждённых данных |
| D-4 | Целая metadata G, но сегмент не проходит штамп/digest при разрешении ссылок | подмена/повреждение подтверждённого сегмента | RECOVERY_BLOCKED (H76-B-08/12/13) |
| D-5 | Разрыв цепочки prev_metadata_sha256 или пропуск flush_generation между целыми документами | потеря/подмена metadata середины цепочки | RECOVERY_BLOCKED (H76-B-17) |
| D-6 | Две целые metadata с одинаковым flush_generation (ветвление) | подмена | RECOVERY_BLOCKED (H76-B-17) |
| D-7 | Ни одной целой metadata; сегменты есть | неопределённое состояние (нет доказательства полноты) | RECOVERY_BLOCKED (H76-B-17) — Correction D: «нельзя автоматически принимать более старое metadata как доказательство корректности всего хранилища»; деградация Stage 0 §3.1 ОТМЕНЕНА для этого случая |
| D-8 | Ни сегментов, ни metadata | легальный bootstrap | RECOVERED_EMPTY семантика |

**Главное правило (Correction D ТЗ §6):** fallback на предыдущую
metadata допустим РОВНО в одном случае — файл metadata отсутствует
(D-1) И предыдущая целая metadata верифицируется ПОЛНОСТЬЮ (все пять
условий INTACT по всей своей истории от GENESIS). Fallback НИКОГДА не
применяется при повреждённом штампе (D-2), при ссылке на отсутствующий
сегмент (D-3), при повреждении сегмента (D-4), при разрыве/ветвлении
цепочки (D-5/D-6), при отсутствии какой-либо целой metadata при
непустых сегментах (D-7). Если невозможно доказать полноту и
целостность durable history — RECOVERY_BLOCKED.

Orphan-сегменты и orphan `.tmp`-файлы НИКОГДА не подмешиваются в
логическую историю и не используются как «доказательство» чего-либо,
кроме факта прерванной записи (перечисляются в отчёте discovery).

## 6. UPSTREAM-ЖУРНАЛЫ (Reader/Signal/Risk/Decision) — НЕ ПЕРСИСТЕНТЯТСЯ
В v1 (решение Stage 0 сохранено)

Обоснование:
1. Recovery критический путь — EJ/PJ/AJ;
2. Upstream-слои потребляют ВНЕШНИЙ поток событий; их журналы —
   производные от потока;
3. `DecisionJournal` (H.6) структурно не имеет per-record
   `record_sha256` — verbatim-восстановимость с per-record
   tamper-evidence невозможна без изменения защищённого слоя;
4. Ledger-слой DECISION_STREAM/SIGNAL/RISK восстанавливается из AJ.

Риск и компенсация — OPEN_DECISIONS_AND_RISKS.md §7 (R-H76-3).

## 7. ТОЧКА СОГЛАСОВАННОСТИ (CP) — ОПРЕДЕЛЕНИЕ (сохранено; уточнено
Correction A — snapshot-основа)

Flush-цикл разрешён ТОЛЬКО в точке согласованности (H76-DV-4). CP —
момент, когда ОДНОВРЕМЕННО:

1. glue-координатор в состоянии READY и последний `deliver()` завершился
   статусом RECONCILED (или доставка ещё не начиналась);
2. recovery-сессия H7.5 закрыта (`_recovery_session_open == False`);
3. `engine.recovery_status`, `vpm.recovery_status`,
   `ledger.recovery_status` ∈ {RECOVERED, RECOVERED_EMPTY};
4. неактивен незавершённый RESET-протокол (нет unresolved fills без
   открытой сессии — иначе сначала RecoverySession).

В момент начала flush-цикла фиксируется ЕДИНЫЙ snapshot содержимого
трёх журналов; ВСЕ фазы цикла пишут из него (дочитывания запрещены) —
это исключает смешение поколений внутри цикла. Flush вне CP → отказ
(fail-closed, ноль эффектов). Обоснование: в CP состояния трёх
журналов взаимно согласованы (каждый начатый fill-цикл завершён —
`fill_created` → PJ transition → `fill_applied` едины в памяти), и
каждое промежуточное состояние частично завершённого цикла записи
классифицировано и не содержит противоречий (CRASH_CONSISTENCY_MATRIX
§2.2).

## 8. КЕДЕНС FLUSH — РЕШЕНИЕ (сохранено)

Кеденс — владельческий параметр (OD-H76-4). Предложение: flush после
КАЖДОГО успешного `deliver()` с непустым суффиксом и после завершения
каждой RecoverySession; минимум — не реже границы каждого batch. Чем
реже flush, тем шире окно честной потери неподтверждённого хвоста;
семантика безопасности не меняется (хвост никогда не выдумывается).
