# SAMSUNG V4 CORE — H7.6 — STAGE 0
# JOURNAL_OWNERSHIP_AND_DATA_MODEL.md — ВЛАДЕЛЬЦЫ И ФОРМАТЫ
# ДОЛГОВРЕМЕННЫХ ДАННЫХ; ПЕРВИЧНЫЕ ИСТОЧНИКИ И ПРОИЗВОДНЫЕ ПРЕДСТАВЛЕНИЯ

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Stage 0 — Architecture Design (документ 3 из 14)
**Базовый commit:** `709343c83c2d15b8b32f6d68782ddbf61826cffb` (main)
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
| Recovery metadata | H7.6 (новый слой) | долговременные metadata-документы (§5) |
| Конфигурационная идентичность | владельческая композиция (RunSpec/policies) | metadata-якоря (запись) + владелец (значения при старте) |

Правило: **долговременное хранилище хранит verbatim-записи журналов —
оно является ДОЛГОВРЕМЕННЫМ ПЕРВИЧНЫМ ИСТОЧНИКОМ для восстановления
после перезапуска процесса, но НЕ становится новым «источником истины»
для работающего процесса**: во время работы источник истины — живые
объекты журналов и их публичные API (то же правило, что у glue Stage 3:
«источник — all_records(), glue не хранит копию журнала»). H7.6 в
runtime НЕ кеширует записи и НЕ обслуживает чтения в обход публичных
API.

## 2. ЧТО ПОДЛЕЖИТ ДОЛГОВРЕМЕННОМУ ХРАНЕНИЮ (ТЗ §4.2) — ПОЛНЫЙ ПЕРЕЧЕНЬ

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
  event_time, payload})` — 6 identity-полей; `processing_timestamp` и
  сам `record_sha256` вне identity (V-9=B) [ФАКТ identity.py:69-76,
  142-144]. `digest()` = `canonical_sha256(список identity-форм в
  порядке record_index)` [ФАКТ journal.py:144-154].
* **Зачем:** восстановление движка (`engine.recover()` — replay
  собственного EJ), источник доставки glue (audit-слой EXECUTION),
  инвентаризация незавершённых fill'ов для RecoverySession.

### 2.2 POSITION_JOURNAL (PJ) — обязательный

* **Поля записи (8, verbatim):** та же огибающая, source ∈
  {SIGNAL, RESET, EVALUATION, PROTOCOL, RECOVERY}
  [ФАКТ virtual_position/journal.py:106-121; dictionaries.py:237-243].
* **Kinds (7):** `transition`, `advance_confirmation`,
  `position_data_violation`, `position_evaluation_error`,
  `position_reset_observation`, `protocol_violation`,
  `position_recovery_completed` [ФАКТ dictionaries.py:213-229].
* **Identity-формула:** six-field, идентичная семейству EJ
  (совместимость доказана Stage 1/3: EXECUTION ≡ POSITION six-field —
  IDENTITY_AND_DIGEST_COMPATIBILITY.md §2).
* **Зачем:** восстановление VPM (`vpm.recover()` — replay только
  СОБСТВЕННОГО журнала; PD-13/I-6): позиции, ОБА водяных знака
  (независимо — R11), `reset_version_anchor`, `stream_epoch`,
  реестры state/diag, `position_seq_counter`, period PnL/loss-streak
  текущей эпохи.

### 2.3 AUDIT_JOURNAL (AJ) — обязательный

* **Записи:** AuditJournal H7.4 (ogibающая + payload-AuditRecord с
  `audit_index`, `prev_audit_sha256`, `audit_sha256`, run_identity,
  anchors).
* **Зачем:** восстановление AuditLedger (`ledger.recover()` — replay
  СОБСТВЕННОГО журнала, верификация chain от genesis, пересборка
  реестров дедупа `(layer, record_sha256)` и LEDGER-операций
  `ledger_operation_id`) [ФАКТ audit_ledger/ledger.py:211-300].
  Chain + genesis + run_identity достаточны для бит-в-бит
  верификации восстановленной chain (DOWNSTREAM §5(в)).

### 2.4 Конфигурационная идентичность — обязательная (metadata)

Хранится в metadata-документе (§5) как ЯКОРЯ (hex64), с которыми
сравниваются фактически сконфигурированные при старте объекты:

| Якорь | Источник значения | Публичный API сравнения |
|---|---|---|
| `execution_run_id`, `run_spec_sha256` | RunSpec (H3/H5) | `run_registry` / RunSpec.identity |
| `execution_config_sha256` | ExecutionConfig H7.5 | `execution_config_sha256` (models.py:94-103) |
| `position_config_sha256` | PositionOperationPolicy H7.3.1 | `vpm.config_sha256` (manager.py:266-279) |
| `audit_config_sha256` + метка `ap_v2_execution` | AuditOperationPolicy H7.4 | `ledger.config_sha256` |
| slot identities (`rid → SlotIdentity.as_dict()`) | владельческая регистрация | `SlotIdentity.as_dict()` [ФАКТ model.py:136-140] |

Расхождение любого якоря с фактической конфигурацией →
RECOVERY_BLOCKED (CONFIG_IDENTITY_MISMATCH). Это закрывает риск
«перезапуск с другой конфигурацией поверх старой истории»
(OD-14-преемственность: смена конфигурации при непустом журнале
запрещена и в H7.5 — engine.py:2915-2921).

### 2.5 Stream epoch / RESET boundaries — БЕЗ отдельного хранилища

Эпохи и RESET-границы НЕ дублируются в отдельный store: они уже
закодированы в verbatim-записях журналов:

* EJ: `order_cancelled(RESET)` с `reset_anchors`,
  `reset_cancelled` с `stream_epoch_after`/`state_version_after`/
  `digest: digest_for(rid)` [ФАКТ engine.py:2258-2322];
* PJ: `position_reset_observation` с
  `{reset_repeat, stream_epoch_after, state_version_after, trigger,
  position_cleared, pre_reset_slot}` [ФАКТ manager.py:1264-1278];
* AJ: RESET-факты как обычные записи слоёв; chain не разрывается
  (RESET_AND_RECOVERY H7.4 §1-§2).

Metadata несёт ТОЛЬКО производные resume-якоря (последняя эпоха per
rid и водяные знаки на момент flush) — для кросс-верификации и
гейта продолжения эпох (H76-C-9); их авторитет всегда ниже verbatim
журналов: при расхождении metadata с replay-результатом →
RECOVERY_BLOCKED (METADATA_ANCHOR_MISMATCH).

### 2.6 Состояние, необходимое для безопасного восстановления —
инвентаризация in-memory контейнеров

| Контейнер | Восстановимость из durable-журналов | Механизм |
|---|---|---|
| EJ `_records` | ДА (verbatim) | restore API (OD-H76-1) + `verify_digest` |
| PJ `_records` | ДА (verbatim) | restore API + `verify_digest` |
| AJ chain/реестры | ДА (из AJ) | `ledger.recover()` |
| Движок: `_orders`, `_decisions`, `_fills`, `_fills_by_order`, `_instruments_by_rid`, `_blocked_rids` | ДА | `engine.recover()` replay EJ [ФАКТ engine.py:2871-3029] |
| Движок: `_order_context` | НЕТ из EJ; НЕ требуется для recovery-протокола | apply-pair восстановление идёт через `fill_created.recovery_inputs` (`_reconstruct_apply_inputs`, engine.py:2014-2061); `bind_order_context` H7.6 v1 не использует — фиксируется как граница |
| Движок: `_view_read_failures` (счётчики consecutive view failures) | НЕТ; сброс в 0 после рестарта | ЧЕСТНОЕ ограничение: порог quarantines по view-failures после рестарта начинает отсчёт заново; риск задокументирован (OPEN_DECISIONS §7) |
| `_recovery_status` движка/VPM/Ledger | воспроизводится | `recover()`-методы |
| Окно EXECUTION_WINDOW (per-rid) | НЕТ (процесс-локально) | ЧЕСТНО: pending-ордер после рестарта не может быть заполнен ретроспективно; закрытое окно без RESET → `EXECUTION_BLOCKED/CLOSED_WINDOW_K1_UNRESOLVED` [ФАКТ test_recovery.py:238-256]; это ожидаемая post-restart семантика, не дефект |
| VPM slots (`_slots: rid → SlotIdentity`) | НЕТ из журналов (не журналируется) | metadata slot_identities + re-registration через ратифицируемый публичный метод (OD-H76-2) |
| VPM `_instances` | ДА | `vpm.recover()` replay PJ |
| Glue watermark | НЕ ВОССТАНАВЛИВАЕТСЯ (и не персистентится — H76-DV-5) | новый координатор, watermark −1; первый `deliver()` доставляет весь журнал повторно; дедуп Ledger делает повторы no-op (EI-GATE-6) |
| Glue QUARANTINED / `_delivery_stopped` / `_recovery_session_open` | НЕТ (процесс-локально) | честный сброс; конфликтное состояние при старте выявляется протоколом восстановления заново |
| Отчёты/счётчики composition root (`_report`, `_counters`) | НЕТ (last-run only и в норме) | вне скоупа восстановления |

## 3. ЗАПРЕТ ДУБЛИРОВАНИЯ (ТЗ §4.2)

Каждая verbatim-запись хранится РОВНО ОДИН РАЗ — в сегменте
СВОЕГО журнала. Metadata НЕ дублирует payload'ы: только hex64-якоря
(digest'ы, индексы) и slot identities. Снимки VPM (опциональные) несут
детерминированную сводку состояния — производное представление, а не
вторая копия журнала; их расхождение с replay — инцидент, а не истина.

## 4. ПЕРВИЧНЫЕ vs ПРОИЗВОДНЫЕ (ТЗ §4.2)

| Категория | Элементы | Статус |
|---|---|---|
| Первичный durable | verbatim-сегменты EJ/PJ/AJ | единственный источник восстановления |
| Первичная конфигурация | slot identities; значения конфигов у владельца при старте | slot identities невосстановимы из журналов → metadata — их долговременный первичный носитель |
| Производное (выводимо, хранится для верификации) | journal digest-якоря, resume-якоря эпох/водяных знаков, checkpoint-ссылки, снимки VPM | ВСЕГДА перепроверяются пересчётом при восстановлении; расхождение → fail-closed, авторитет — verbatim |
| Производное (не хранится) | glue watermark; in-memory реестры; отчёты | восстанавливаются механикой принятых слоёв или честно теряются |

## 5. ФОРМАТ METADATA-ДОКУМЕНТА (meta-<flush_generation>.json)

```json
{
  "meta_schema_version": 1,
  "flush_generation": 42,
  "flush_order": ["EXECUTION_JOURNAL", "POSITION_JOURNAL", "AUDIT_JOURNAL"],
  "journals": {
    "EXECUTION_JOURNAL": {"segments": [1, 2, 17],
      "last_record_index": 189, "journal_digest": "<ej.digest()>"},
    "POSITION_JOURNAL": {"segments": [1, 2, 17],
      "last_record_index": 96, "journal_digest": "<pj.digest()>"},
    "AUDIT_JOURNAL": {"segments": [1, 2, 17],
      "last_record_index": 311, "journal_digest": "<aj.digest()>"}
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

Свойства: write-once (H76-DV-2); последняя по `flush_generation`
валидная metadata — текущая бухгалтерия; ВСЕ производные якоря
перепроверяются replay'ем при восстановлении; slot identities —
единственные первичные данные в metadata.

## 6. UPSTREAM-ЖУРНАЛЫ (Reader/Signal/Risk/Decision) — НЕ ПЕРСИСТЕНТЯТСЯ В v1

Обоснование:
1. Recovery критический путь (ТЗ §4.2) — EJ/PJ/AJ: VPM, движок, Ledger
   и glue восстанавливаются ТОЛЬКО из них;
2. Upstream-слои потребляют ВНЕШНИЙ поток событий; после перезапуска
   владелец пересоздаёт их объекты и повторно подаёт события; их
   журналы — производные от потока, а не источники безопасного
   восстановления;
3. `DecisionJournal` (H.6) структурно не имеет per-record
   `record_sha256` [ФАКТ decision_engine/decision_journal.py] — его
   verbatim-восстановимость с per-record tamper-evidence невозможна без
   изменения защищённого слоя;
4. Ледger-слой DECISION_STREAM/SIGNAL/RISK восстанавливается из AJ
   (chain самодостаточна); сверка этих слоёв с источниками после
   рестарта возможна только при повторной подаче потока владельцем.

Риск и компенсация — OPEN_DECISIONS_AND_RISKS.md §7 (R-H76-3).

## 7. ТОЧКА СОГЛАСОВАННОСТИ (CP) — ОПРЕДЕЛЕНИЕ

Flush-цикл разрешён ТОЛЬКО в точке согласованности (H76-DV-4). CP —
момент, когда ОДНОВРЕМЕННО:

1. glue-координатор в состоянии READY и последний `deliver()` завершился
   статусом RECONCILED (или доставка ещё не начиналась);
2. recovery-сессия H7.5 закрыта (`_recovery_session_open == False`);
3. `engine.recovery_status`, `vpm.recovery_status`,
   `ledger.recovery_status` ∈ {RECOVERED, RECOVERED_EMPTY};
4. неактивен незавершённый RESET-протокол (нет unresolved fills без
   открытой сессии — иначе сначала RecoverySession).

Flush вне CP → отказ (fail-closed, ноль эффектов). Обоснование: в CP
состояния трёх журналов взаимно согласованы, поэтому любая точка краша
внутри flush-цикла оставляет durable-мир в состоянии, разрешимом
существующим протоколом RecoverySession (E1–E6) или replay-догонкой
(CRASH_CONSISTENCY_MATRIX точки 3–5).

## 8. КЕДЕНС FLUSH — РЕШЕНИЕ

Кеденс — владельческий параметр (OD-H76-4). Предложение: flush после
КАЖДОГО успешного `deliver()` с непустым суффиксом и после завершения
каждой RecoverySession; минимум — не реже границы каждого batch.
Чем реже flush, тем шире окно честной потери хвоста; семантика
безопасности не меняется (хвост никогда не выдумывается).
