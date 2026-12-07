# SAMSUNG V4 — H7.4 / H7.5 PHASE 1
# EXECUTION_RECORD_MAPPING — 11 kind ExecutionJournal и mapping payload/anchors

**Дата:** 2026-12-07. ARCHITECTURE ONLY. **База:** `546c326…` (main).
**Источники фактов:** закрытый словарь `EXECUTION_RECORD_KINDS` —
`virtual_execution/dictionaries.py:44-56` (РОВНО 11, «расширение словаря —
отдельное решение владельца; N-20» — `journal.py:66-70`); сборщики payload —
`virtual_execution/engine.py` (строки указаны в таблице); формы вложенных
объектов подтверждены эмпирическим прогоном реальных сценариев (entry+exit,
RESET, recovery) на базе 546c326 и формами `as_dict()` моделей
(`models.py:281-285` order — 21 поле, `models.py:376-389` fill — 9 полей,
`models.py:432+` snapshot — 10 полей; `virtual_position/pricing.py:205-208`
execution_price — 15 полей).

**Ни один kind не придуман и не переименован.** Ровно тот же список дословно
переиспользуется в будущем в `LAYER_RECORD_KINDS[EXECUTION]` (EI-3,
EXECUTION_LAYER_CONTRACT §2.1).

---

## 1. Полная таблица 11 kind

Колонки якорей показывают, ДОСТУПЕН ли якорь `extract_anchors` H7.4
(`model.py:504-536` — только payload-ключи ВЕРХНЕГО уровня). «NOT PRESENT» =
поля нет в payload (ни на верхнем уровне; для справки указан вложенный
носитель, если он существует). Никакие отсутствующие якоря НЕ выводятся из
предположений (ТЗ §5).

| Kind | Фактический payload (builder, engine.py) | RID | Event anchor | Decision anchor | Order anchor | Fill anchor | Transition anchor | Audit relevance |
|---|---|---|---|---|---|---|---|---|
| `order_created` | `{order: <21 поле: 19 ORDER_IDENTITY_FIELDS (identity.py:36-56) + state + order_sha256>, position_snapshot: <10 полей>}` (L507/L532) | да (`order.runtime_instance_id`; поле записи тоже) | NOT PRESENT (влож.: `order.event_id`) | NOT PRESENT (влож.: `order.decision_sha256`) | **да** (влож.: `order.order_sha256`) | NOT PRESENT | NOT PRESENT | изменение состояния (PENDING-ордер создан; append-before-state) |
| `fill_created` | `{fill: <9 полей>, execution_price: <15 полей>, recovery_inputs: {signal, verdict, execution_price}, position_snapshot: <10 полей>, before_advance: true, window_confirmed: [epoch, state_version]}` (L1887-1899) | да | NOT PRESENT (влож.: `execution_price.event_id`) | NOT PRESENT (влож.: `fill.decision_sha256`) | да (влож.: `fill.order_sha256`) | **да** (влож.: `fill.fill_sha256`) | NOT PRESENT | изменение состояния (PENDING→FILLED; обязательство vpm.apply у glue) |
| `fill_applied` | `{fill_sha256, order_sha256, transition_binding: <10 полей: applied_watermark, decision_sha256, execution_price_sha256, position_id, signal_sha256, state_version_after, stream_epoch, transition_kind, transition_sha256, verdict_sha256>}`; recovery-вариант дополнительно `{recovery: true, classification, k2a}` (L2182-2187; L2803-2809) | да | NOT PRESENT (влож. события нет вовсе) | NOT PRESENT (влож.: `transition_binding.decision_sha256`) | да (`order_sha256`, верхний уровень — но НЕ под ключом-якорем extract_anchors) | **да** (`fill_sha256`) | **да** (влож.: `transition_binding.transition_sha256` — привязка к РЕАЛЬНОМУ PJ-переходу) | изменение состояния (FILLED→APPLIED; EXG-3-гейт пройден) |
| `order_cancelled` | `{order_sha256, cancellation_reason ∈ CANCELLATION_REASONS, state: "CANCELLED", reset_anchors: {stream_epoch_after, state_version_after, trigger, event_id, sequence_number}}` (L2265-2275) | да | NOT PRESENT (влож.: `reset_anchors.event_id` — только для RESET) | NOT PRESENT | **да** (`order_sha256`) | NOT PRESENT | NOT PRESENT | изменение состояния (PENDING→CANCELLED) / отказ (PRICE_EVIDENCE_*); RESET-связано при reason=RESET |
| `reset_cancelled` | `{runtime_instance_id, stream_epoch_after, state_version_after, trigger, cancelled_orders: [order_sha256…], voided_fills: [fill_sha256…], applied_fills_recovery: [fill_sha256…], digest: <digest_for(rid) EJ>}` (L2320-2331) | да | NOT PRESENT (ключ `stream_epoch_after` ≠ контрактный якорный ключ) | NOT PRESENT | косвенно (список `cancelled_orders`) | косвенно (списки `voided_fills`/`applied_fills_recovery`) | NOT PRESENT | **RESET-запись** (сводная: DC-2(а) — реестры очищены, история сохранена); изменение состояния |
| `recovery_ack` | `{recovery_status ∈ {RECOVERED_EMPTY, RECOVERED}, replayed_records, orders, fills, blocked_rids: […], note}` (L3021-3030); **rid записи = None** (сервисная запись без экземпляра) | **None** | NOT PRESENT | NOT PRESENT | NOT PRESENT | NOT PRESENT | NOT PRESENT | audit-only **recovery-маркер** (ED-11: replay СОБСТВЕННОГО журнала) |
| `order_not_created` | стандарт: `{reason ∈ EXECUTION_REASON_CODES, decision_sha256, signal_sha256, position_snapshot: <10>, detail}` (L412; dump подтверждён); risk-фаза composition root: `{reason ∈ POSITION_VIEW_REASONS, decision_sha256, signal_sha256, stream_epoch, state_version_after, event_id, sequence_number, stage, detail}` (L405-414) | да | частично: NOT PRESENT в стандартном; **да** в risk-варианте (`event_id` верхний уровень) | **да** (`decision_sha256` верхний уровень — ОБА варианта) | NOT PRESENT (ордер не создан) | NOT PRESENT | NOT PRESENT | **отказ/блокировка** (audit-only: ордер не создан; доказательство отказа) |
| `fill_voided` | `{fill_sha256, order_sha256, reason: "VERIFIED_NON_APPLICATION", evidence: <джоинт-доказательства>, classification, note: "ордер заморожен FILLED (LIFECYCLE §1.3; ED-3)"}` (L2818-2826) | да | NOT PRESENT | NOT PRESENT (влож. в evidence, форма контекстная) | да (`order_sha256`) | **да** (`fill_sha256`) | NOT PRESENT | **отказ** (Outcome 2 трёх-исходного протокола; изменение состояния CREATED→VOIDED) |
| `execution_blocked` | `{runtime_instance_id, reason, anchors: <контекстный Mapping>}` (L342-350; карантин экземпляра — L349-350) | да | NOT PRESENT (контекстно в `anchors`) | NOT PRESENT | контекстно (в `anchors`: order_sha256 при оконных нарушениях — L2170-2177) | контекстно | NOT PRESENT | **отказ/блокировка** (fail-closed, R §9; экземпляр в карантине) |
| `execution_protocol_violation` | `{reason: "PROTOCOL_VIOLATION", operation, detail: <Mapping>}` (L355-360) | да | NOT PRESENT | NOT PRESENT | контекстно (в `detail`) | контекстно | NOT PRESENT | **отказ/блокировка** (audit-only; нарушение протокола glue/движка) |
| `execution_evaluation_error` | `{stage, detail: <Mapping>}` (L364-369) | да | NOT PRESENT | NOT PRESENT | контекстно | контекстно | NOT PRESENT | **отказ/блокировка** (audit-only; дефект сборки/ошибка provider'а, ED-8/U-5) |

## 2. Классификация записей (ТЗ §5)

| Категория | Kind |
|---|---|
| **Изменяющие состояние** | `order_created`, `fill_created`, `fill_applied`, `order_cancelled`, `fill_voided`, `reset_cancelled` (реестры очищаются, DC-2(а)) |
| **Audit-only** (состояние не меняют) | `order_not_created`, `execution_protocol_violation`, `execution_evaluation_error`; `recovery_ack` — audit-only маркер завершения replay |
| **Отказ или блокировка** | `order_not_created` (16 причин EXECUTION_REASON_CODES), `order_cancelled` (причины EXECUTION_WINDOW_EXPIRED/PRICE_EVIDENCE_*), `fill_voided` (VERIFIED_NON_APPLICATION), `execution_blocked`, `execution_protocol_violation`, `execution_evaluation_error` |
| **RESET-связанные** | `order_cancelled` (reason=RESET), `reset_cancelled` |
| **Необходимые для восстановления H7.5** | ВСЕ записи EJ: `recover()` replay-ит полный журнал (`engine.py:2853+`; «реконструкция исходных входов apply() — ТОЛЬКО из canonical payload'ов собственного EJ» — `validation.py:12-19`); сводная роль у `reset_cancelled` (digest_for(rid) — контрольная точка) и `recovery_ack` |
| **Дословно в Audit Ledger** | **ВСЕ 11 kind** — Ledger получает полные verbatim-записи `ExecutionJournal.all_records()` (ТЗ §5; glue-обязательство №4 DOWNSTREAM §2:102-103); переформированные GLUE-объекты запрещены |

## 3. Якоря и текущий API extract_anchors — архитектурное ограничение (честно)

Текущий `extract_anchors` H7.4 (`model.py:504-536`) извлекает якоря ТОЛЬКО по
payload-ключам верхнего уровня по закрытой таблице `ANCHOR_EXTRACTION`
(`dictionaries.py:249-296`). Для EXECUTION:

- только `order_not_created` несёт `decision_sha256` на верхнем уровне (оба
  варианта); `event_id`/`stream_epoch` верхнего уровня — только risk-вариант;
- ключевые якоря ордера/филла/перехода (`order_sha256`, `fill_sha256`,
  `transition_sha256`) лежат ВЛОЖЕННО (`payload.order.*`, `payload.fill.*`,
  `payload.transition_binding.*`) — текущим API извлекаются как None
  (честный None, инвариант None ≠ 0 — `model.py:509-511`);
- добавление nested-path-извлечения = НОВОЙ семантики API (сейчас отсутствует)
  = изменение публичного контракта — отдельно от базовой активации
  (EI-7/EI-8; рекомендация — базовая активация с честными None-якорями,
  nested-extraction — отдельное опциональное расширение).

DC-8-якоря, предписанные DOWNSTREAM §4 п.3 («DC-8-якоря order_sha256/
fill_sha256 добавляются в per-kind таблицу извлечения»), при текущей
архитектуре extract_anchors доступны только как вложенные значения payload —
что сама цепочка сохраняет verbatim: НИКАКОЙ потери якорей нет, вопрос лишь в
плоских колонках AuditRecord. Это решение владельца (EI-8), не техническая
необходимость для целостности.

## 4. Вариантность payload внутри одного kind (N-20-совместимо)

Новые kind НЕ создаются для вариантов: шести-состояный протокол доказательств
фиксируется существующими `execution_blocked`/`fill_applied`/`fill_voided`
(`dictionaries.py:130-133`, комментарий SIX_STATE_CLASSES). Задокументированные
варианты payload: `fill_applied` (норма/`recovery: true`), `order_not_created`
(стандарт/risk-фаза), `order_cancelled` (RESET/штатные причины). Для
`LAYER_RECORD_KINDS` это прозрачного влияния не имеет (11 kind остаются 11);
для будущего анализа chain — учёт варианта по полям payload, не по kind.
