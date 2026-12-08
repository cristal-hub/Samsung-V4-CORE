# SAMSUNG V4 CORE — H7.6 — STAGE 0 — CORRECTION A
# RECOVERY_PROTOCOL.md — ПРОТОКОЛ ВОССТАНОВЛЕНИЯ ПОСЛЕ ПОЛНОГО
# ПЕРЕЗАПУСКА ПРОЦЕССА
# (ИСПРАВЛЕННАЯ РЕДАКЦИЯ: Correction B — RESET_CLEARING-семантика и
#  RESET-матрица; Correction C — двусторонняя сверка EJ↔PJ;
#  Correction D — подтверждённая граница)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Stage 0 — Architecture Design — **CORRECTION A**
(документ 5 из 14)
**Базовый commit:** `0d29299fd57bbbe8eeb6bfd1f3908dadf1aebe46` (main)
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.
**Дата:** 2026-12-08. **Статус:** ПРОЕКТ (не реализация).

---

## 0. НАЗНАЧЕНИЕ И ПРИНЦИПЫ

Протокол определяет детерминированную последовательность восстановления
после полного завершения процесса. Принципы:

1. **Никаких новых recovery-семантик.** Используются РОВНО принятые
   механизмы: replay собственных журналов (PD-13), `RecoverySession`
   с E1–E6/Outcomes/K2a (ED-29/ED-30/ED-31 — без изменений), дедуп
   Ledger, `reconcile(ej)`, `verify_chain()`. H7.6 НЕ создаёт
   механизм восстановления, конфликтующий с принятым протоколом:
   E2 обрабатывается РОВНО ратифицированным семишаговым K2a; E4 —
   РОВНО Outcome 3 EXECUTION_BLOCKED в v1; повторная доставка
   ResetNotice НЕ добавляется; существующий порядок recovery НЕ
   меняется.
2. **Fail-closed везде**: любая неоднозначность → RECOVERY_BLOCKED
   (RECOVERY_STATE_MACHINE.md); переход BLOCKED → COMPLETE запрещён.
3. **Восстановление идемпотентно** и не оставляет durable-мусора.
4. **Без автоматического включения EXECUTION.**
5. **(Correction C) EXG-3 — обязательный ориентир в его ПОЛНОЙ
   (двусторонней) семантике** [ФАКТ RECOVERY_AND_RESET_PROTOCOL H7.5
   §4 п.3]: (а) для каждого `fill_applied` существует PJ-переход с
   совпадающими ВСЕМИ якорями (EVENT_ORDERING §3.3); (б) для каждого
   PJ-перехода решения, созданного в FILL-режиме, существует
   `fill_created`. Односторонняя проверка НЕ допускается. Для
   PJ-переходов НЕ FILL-режима действуют классифицированные правила
   §8.1 (Correction B/C) — правило `fill_created` к ним НЕ применяется.

## 1. ПОСЛЕДОВАТЕЛЬНОСТЬ ВОССТАНОВЛЕНИЯ (МАСТЕР-ПЛАН) — 10 СТАДИЙ
(обязательный состав ТЗ §8; зависимости уточнены Correction A)

```
[0] STARTUP
    (владелец: путь хранилища, конфигурации, решение о восстановлении)
[1] STORAGE_DISCOVERY      — обнаружение хранилища; ОПРЕДЕЛЕНИЕ
                             ПОДТВЕРЖДЁННОЙ ГРАНИЦЫ (metadata-ack,
                             Correction D); orphan-хвост — в отчёт
[2] FORMAT_VALIDATION      — версии формата, фазовый словарь,
                             journal_id/каталог, огибающие
[3] INTEGRITY_VALIDATION   — штампы, record_sha256, continuity,
                             digest'ы, сегментные цепочки, фазовая
                             принадлежность записей, верификация ВСЕЙ
                             целой metadata-истории
[4] JOURNAL_RECONSTRUCTION — инжекция ТОЛЬКО подтверждённых verbatim-
                             записей в EJ/PJ/AJ + engine.recover()
[5] POSITION_RECONSTRUCTION— slot re-registration + vpm.recover()
                             (позиционное состояние — РОВНО из PJ)
[6] AUDIT_RECONSTRUCTION   — ledger.recover() (chain от genesis)
[7] CROSS_LAYER_VERIFICATION — glue-реплей → RECONCILED; verify_chain;
                             ДВУСТОРОННЯЯ классифицированная сверка
                             EJ↔PJ (H76-C-5a/5b/5c — §8); RESET-
                             классификация (§9); RecoverySession
                             (E1–E6/K2a); сверка снимков/якорей
[8] RECOVERY_COMPLETE | RECOVERY_BLOCKED
```

Зависимости стадий (Correction A ТЗ §8):
* [1] определяет подтверждённую границу ДО любых загрузок — [3]-[4]
  оперируют ТОЛЬКО подтверждёнными сегментами;
* [4] (движок из EJ) и [5] (VPM из PJ) независимы друг от друга по
  входам, но ОБЕ обязаны завершиться до [7]; позиционное состояние НЕ
  восстанавливается по EJ, исполнительное — НЕ по PJ (принцип
  собственного replay PD-13/ED-11 + перекрёстная сверка в [7]);
* [7] не может начаться до успешных [4][5][6]; RECOVERY_COMPLETE не
  объявляется до успешной ДВУСТОРОННЕЙ проверки EJ/PJ и проверки
  Audit Ledger (H76-C-5a/5b/5c + verify_chain + RECONCILED).

## 2. ШАГ 1 — STORAGE_DISCOVERY

Входные действия (только чтение):

1. проверить `<H76_STORAGE_ROOT>` и `storage_format.json`
   (отсутствие при наличии сегментов → RECOVERY_BLOCKED
   STORAGE_FORMAT_MISSING; отсутствие всего → легальный bootstrap →
   пустой мир, ветка RECOVERED_EMPTY);
2. перечислить сегменты каждого журнала по монотонной
   `journal_local_generation` И по `flush_generation`/`flush_phase`
   (Correction A); обнаружить пропуски нумерации (SEGMENT_GAP →
   BLOCKED);
3. обнаружить orphan `.tmp` — в отчёт discovery (НЕ читаются, НЕ
   удаляются);
4. **(Correction D) определить подтверждённую границу по закрытой
   таблице JOURNAL_OWNERSHIP §5.3 (D-1…D-8):** последняя ЦЕЛАЯ
   metadata (пять условий целостности); порядок — ТОЛЬКО по
   `flush_generation` И prev-цепочке из содержимого, НИКОГДА по
   системному времени; fallback — ТОЛЬКО подслучай D-1 (файл
   отсутствует, предыдущая целая верифицируется полностью); остальные
   подслучаи → RECOVERY_BLOCKED; сегменты за границей — orphan-хвост
   (в отчёт; не загружаются).

Запрещено: чтение файлов вне хранилища, авто-создание каталогов,
исправление имён, «подбор» подходящих файлов, загрузка orphan'ов.

## 3. ШАГ 2 — FORMAT_VALIDATION

1. `storage_schema_version`, `segment_schema_version`,
   `meta_schema_version` — по правилам
   SCHEMA_VERSIONING_AND_MIGRATION.md: версия выше поддерживаемой →
   RECOVERY_BLOCKED (SCHEMA_VERSION_UNSUPPORTED); неподдерживаемая
   старая (не в SUPPORTED_INPUT_VERSIONS) → BLOCKED;
2. `journal_id` сегмента ∈ {EXECUTION_JOURNAL, POSITION_JOURNAL,
   AUDIT_JOURNAL} и совпадает с каталогом; `flush_phase` ∈ {EJ_PREFIX,
   PJ, EJ_SUFFIX, AJ} (Correction A) и согласован с journal_id
   (EJ_PREFIX/EJ_SUFFIX — только EXECUTION_JOURNAL); несовпадение →
   BLOCKED (SEGMENT_STRUCTURAL_INVALID);
3. закрытые словари записей (kinds/sources) проверяются при инжекции
   средствами СООТВЕТСТВУЮЩИХ журналов (restore API, OD-H76-1) —
   хранилище НЕ дублирует словари источников.

## 4. ШАГ 3 — INTEGRITY_VALIDATION (проверка SHA/digest/continuity)

Для КАЖДОГО ПОДТВЕРЖДЁННОГО сегмента (в порядке поколений; orphan'ы
НЕ проверяются как история — только перечисляются):

1. `verify_document_stamp` (H2 content_sha256) → иначе BLOCKED
   (SEGMENT_STAMP_MISMATCH);
2. parse + структурная форма сегмента (поля STORAGE_DESIGN §3.2,
   включая `flush_phase`; `record_count == len(records)`;
   `last_record_index == first_record_index + record_count − 1`) →
   иначе BLOCKED (SEGMENT_STRUCTURAL_INVALID);
3. **(Correction A) фазовая принадлежность:** каждая запись EJ-
   сегмента соответствует своему классу (fill_applied ⇔ EJ_SUFFIX;
   остальные kinds ⇔ EJ_PREFIX) → иначе BLOCKED (H76-B-22);
4. для каждой verbatim-записи: перерасчёт `record_sha256` по
   identity-формуле СВОЕГО слоя (six-field для EJ/PJ;
   journal_record_identity_payload для AJ) → расхождение → BLOCKED
   (RECORD_SHA_MISMATCH);
5. пересчёт `segment_digest` по композиции `digest()` источника →
   иначе BLOCKED (SEGMENT_DIGEST_MISMATCH);
6. сегментная цепочка: `prev_segment_digest` == segment_digest
   предыдущего сегмента СВОЕГО журнала (первый — "GENESIS") → иначе
   BLOCKED (SEGMENT_CHAIN_MISMATCH);
7. кросс-сегментная непрерывность `record_index` каждого журнала:
   сквозная 0..n−1 без дыр/дублей/убываний при конкатенации
   prefix→suffix внутри циклов и циклов по возрастанию
   flush_generation → иначе BLOCKED (INDEX_DISCONTINUITY);
8. сквозной digest журнала: сравнение с `journal_digest` целой
   metadata → иначе BLOCKED (JOURNAL_DIGEST_MISMATCH);
9. **(Correction D) полная верификация целой metadata-истории**:
   штамп, структура, монотонность flush_generation, prev-цепочка от
   GENESIS, разрешение всех ссылок манифеста — по JOURNAL_OWNERSHIP
   §5.3; любой отказ → BLOCKED (H76-B-07/16/17) с правилами fallback
   той же таблицы.

## 5. ШАГ 4 — JOURNAL_RECONSTRUCTION

1. инжекция verbatim-записей ТОЛЬКО подтверждённых сегментов в
   СОЗДАННЫЕ пустыми объекты журналов через ратифицируемый restore API
   (OD-H76-1 — открытый контракт; БЕЗ него шаг 4 невозможен):
   * restore допускается ТОЛЬКО в пустой журнал; валидирует огибающую,
     словари, `record_sha256`, continuity, опциональный expected_digest;
     аппендит verbatim (deep_freeze), НЕ пересчитывая identity;
2. пост-инжекционная перепроверка публичными API: `verify_continuity()`
   (весь журнал — ED-31), `verify_digest(anchor)`, для EJ полный
   проход `verify_record`;
3. **восстановление движка H7.5** (исполнительное состояние — РОВНО
   из EJ, НЕ из PJ): владелец создаёт композицию с конфигурацией,
   чей `execution_config_sha256` РОВНО равен metadata-якорю
   (CONFIG_IDENTITY_MISMATCH → BLOCKED); затем публичный
   `engine.recover()` — replay СОБСТВЕННОГО EJ:
   * ожидаемый результат: `recovery_status == RECOVERED` (или
     RECOVERED_EMPTY при пустом EJ);
   * смена конфигурации при непустом журнале отклоняется самим
     движком [ФАКТ engine.py:2915-2921] — дубль-защита;
   * `recovery_ack` дописывается движком (попадёт в следующий CP).

Запрещено: инжекция мимо restore API; частичная инжекция; re-index;
пересборка записей; загрузка orphan-сегментов.

## 6. ШАГ 5 — POSITION_RECONSTRUCTION

1. **re-registration slot identities** из metadata (OD-H76-2): без
   metadata slot identities отсутствуют → rids честно блокированы для
   функционального продолжения (`_require_registered`); деградация
   фиксируется в отчёте.
2. публичный `vpm.recover()` — replay ТОЛЬКО СОБСТВЕННОГО PJ
   (позиционное состояние — РОВНО из PJ, НЕ из EJ):
   * `verify_continuity()` + `verify_record` каждого записывающего
     прохода — внутри самого recover();
   * результат: `recovery_status ∈ {RECOVERED, RECOVERED_EMPTY}`;
     дефект → UNRECOVERED и RECOVERY_BLOCKED (VPM_RECOVERY_FAILED);
   * ОБА водяных знака восстанавливаются НЕЗАВИСИМО (R11),
     `reset_version_anchor`, `stream_epoch`, реестры,
     position_seq_counter, period PnL;
   * RESET-переходы/наблюдения реплеируются детерминированно
     (синтетический decision-ключ воспроизводим [ФАКТ
     canonical.py:113-123]); повторный RESET в replay — no-op.
3. сверка resume-якорей metadata против публичных геттеров VPM →
   расхождение → BLOCKED (METADATA_ANCHOR_MISMATCH). Авторитет —
   журналы; metadata — только якорь.
4. (опционально) сверка снимка VPM (H76-C-8).

## 7. ШАГ 6 — AUDIT_RECONSTRUCTION

1. владелец создаёт `AuditLedger` с run_identity и политикой РОВНО
   `ap_v2_execution`; якорное равенство `audit_config_sha256` и
   `run_spec_sha256` с metadata → иначе BLOCKED;
2. публичный `ledger.recover()` — replay СОБСТВЕННОГО AJ:
   непрерывность `audit_index`, genesis-сцепка, prev-сцепка,
   пересчёт `audit_sha256` по единой проекции P-ID, run_identity
   бит-в-бит, пересборка реестров дедупа и LEDGER-операций; дефект →
   UNRECOVERED → BLOCKED (AUDIT_CHAIN_BROKEN);
3. пост-проверка: `verify_chain() == VERIFIED` (гейт H76-C-7);
   `last_audit_sha256` сверить с metadata-якорем при наличии.

## 8. ШАГ 7 — CROSS_LAYER_VERIFICATION — ДВУСТОРОННЯЯ СВЕРКА EJ↔PJ
(Correction C; замена одностороннего H76-C-5)

### 8.0 Гейты доставки/chain/конфигурации (сохранены)

* **H76-C-6 (Audit Ledger ↔ EJ):** новый `ExecutionAuditCoordinator`
  (READY, watermark −1) над восстановленными EJ/Ledger; публичный
  `deliver()`: `all_records()` → структурная проверка →
  `observe_many("EXECUTION", суффикс)` → `reconcile(ej)` → РОВНО
  RECONCILED. Повторная доставка безопасна (дедуп). Статус !=
  RECONCILED → QUARANTINED + RECOVERY_BLOCKED (RECONCILE_NOT_RECONCILED).
* **H76-C-7:** `verify_chain() == VERIFIED`.
* **H76-C-9:** resume-якоря metadata vs восстановленные водяные
  знаки/эпохи.
* **H76-C-10/11/12:** recovery-статусы и RecoverySession; config
  identity; порядок сброса (монотонность flush_generation, фазовая
  корректность, AJ-покрытие ≤ EJ).
* **RecoverySession по незавершённым fill'ам** — РОВНО ратифицированный
  протокол (см. §10).

### 8.1 ОБЯЗАТЕЛЬНАЯ ТАБЛИЦА 1 (Correction C ТЗ §5):
**PJ transition kind → required EJ evidence → identity anchors →
recovery decision**

| PJ transition kind | Обязательные EJ-свидетельства | Identity-якоря | Recovery decision |
|---|---|---|---|
| **OPENED** (FILL-класс) | EJ `order_created` + `fill_created` с тем же (rid, stream_epoch, decision_sha256); далее: если `fill_applied` есть — transition_binding обязан быть identity-равен переходу; если нет — филл незавершён | decision_sha256, signal_sha256, verdict_sha256, stream_epoch, state_version_after, event_id, sequence_number, execution_price_sha256; position_id; fill_sha256 через order-lineage | полный якорный матч → применён (EXG-3(б) закрыт); незавершён → РОВНО RecoverySession: E2→K2a (Outcome 1/3), E3→Outcome 1, E1 (доказанное отсутствие)→Outcome 2 VOIDED, E4→Outcome 3, E6/непоказуемость→Outcome 3; противоречие якорей → BLOCKED (H76-B-21) |
| **CLOSED** (FILL-класс) | РОВНО как OPENED | РОВНО как OPENED | РОВНО как OPENED |
| **RESET_CLEARING** (RESET-класс) | EJ `reset_cancelled` (rid, stream_epoch_after) — ЕСЛИ предусмотрен фактическим сценарием (полный протокол движка пишет сводку ДО vpm.on_reset [ФАКТ engine.py:2303-2322; composition.py:730→744]). **НЕ fill_created / НЕ fill_applied — синтетический decision-ключ НЕ связывается с fill-свидетельствами (Correction B)** | синтетический decision_sha256 = reset_clearing_decision_key(rid, stream_epoch_after) [ФАКТ canonical.py:113-123]; notice-якоря (event_id, sequence_number, stream_epoch_after, state_version_after); before_state (pre-reset снимок); связка с PJ `position_reset_observation` (`position_cleared=true`, pre_reset_slot) | reset_cancelled присутствует + observation подтверждена → очищенное состояние восстановлено; проверка неретроактивности (post-reset watermark applied=None, confirmed="OPEN"); reset_cancelled ОТСУТСТВУЕТ → BLOCKED (H76-B-21 RESET-класс — сценарий 13-г) |
| **ENTRY_IGNORED_POSITION_OPEN** (диагностический) | НЕ требуются (state НЕ меняется; VPM diag-dedup реестр) | decision_sha256ignored-сигнала; definition/profile якоря | восстановить как диагностическую запись (verbatim); отсутствие EJ-свидетельств — НЕ дефект |
| **EXIT_IGNORED_NO_POSITION** (диагностический) | НЕ требуются | как выше | как выше |
| **EXECUTION_PRICE_REJECTED** (диагностический) | НЕ требуются (цена отвергнута ДО создания филла) | decision-якоря; rejection_reason | как выше |
| **POSITION_DATA_UNAVAILABLE** (диагностический) | НЕ требуются | decision-якоря; data_unavailable_reason | как выше |
| **UNSUPPORTED_OPERATION** (диагностический) | НЕ требуются | rejection_reason | как выше |

Не-transition kinds PJ (`advance_confirmation`, `protocol_violation`,
`position_data_violation`, `position_evaluation_error`,
`position_recovery_completed`): EJ-свидетельства НЕ требуются
(audit-only/внутренние); verbatim-целостность — общими гейтами.
PJ `position_reset_observation` — кросс-сверка с EJ `reset_cancelled`
по якорям notice (§9).

### 8.2 ОБЯЗАТЕЛЬНАЯ ТАБЛИЦА 2 (Correction C ТЗ §5):
**EJ record kind → required PJ evidence → identity anchors →
recovery decision**

| EJ record kind | Обязательные PJ-свидетельства | Identity-якоря | Recovery decision |
|---|---|---|---|
| **fill_applied** (штатный и recovery-вариант) | PJ `transition` с `transition_sha256 == payload.transition_binding.transition_sha256`, kind ∈ {OPENED, CLOSED} [ФАКТ engine.py:2160-2167], ПОЛНАЯ якорная сверка 10 полей binding (§3.3 EVENT_ORDERING) | transition_sha256, position_id, transition_kind, decision_sha256, signal_sha256, verdict_sha256, stream_epoch, state_version_after, execution_price_sha256, applied_watermark | матч → филл APPLIED, позиция согласована; переход ОТСУТСТВУЕТ/НЕ совпадает → **RECOVERY_BLOCKED (H76-B-21)** — СТРОГО ЗАПРЕЩЕНО восстанавливать позицию «как применённую» по одному EJ (Correction A ТЗ §3.3) |
| **fill_created** | PJ transition решения FILL-режима с тем же decision_sha256 (EXG-3(б) обратное направление); при отсутствии — ТОЛЬКО через RecoverySession | order_sha256, fill_sha256, decision_sha256, stream_epoch, state_version_after, execution_price_sha256 | E2→K2a (Outcome 1/3); E3→Outcome 1; E1 (zero-candidates при верифицированной continuity — полное независимое доказательство отсутствия)→Outcome 2 VOIDED; E4→Outcome 3; E6→Outcome 3; AMBIGUOUS_PJ_CANDIDATES→Outcome 3 |
| **order_created** | НЕ требуются напрямую (ордер может остаться PENDING; PJ-свидетельство приходит через его филлы) | order_sha256, (rid, stream_epoch, decision_sha256) дедуп-ключ | PENDING → честная post-restart семантика (закрытое окно без RESET → EXECUTION_BLOCKED/CLOSED_WINDOW_K1_UNRESOLVED; никакого ретроспективного Fill) |
| **order_cancelled** | НЕ требуются; при `cancellation_reason="RESET"` — кросс-сверка с RESET-набором (§9) | order_sha256; reset_anchors | CANCELLED восстановлен |
| **reset_cancelled** | PJ `position_reset_observation` (rid, stream_epoch_after) обязан присутствовать в подтверждённой истории (механизм: prefix-фаза пишется до PJ-фазы; CP-снимок подтверждает всё или ничего) | stream_epoch_after, state_version_after, trigger; digest_for(rid) | observation есть → согласовано (позиция была открыта → требуется и RESET_CLEARING, §9; не была → легально); observation ОТСУТСТВУЕТ → BLOCKED (H76-B-21 RESET-класс; механизм делает это недостижимым — наблюдение = дефект/подмена) |
| **fill_voided** | доказанное ОТСУТСТВИЕ PJ-перехода решения (R §6.4: zero verified candidates при успешной PJ-continuity) | fill_sha256, order_sha256 | VOIDED восстановлен; если переход для того же decision НАЙДЕН → противоречие → Outcome 3 / BLOCKED |
| **execution_blocked** | контекстно: для E4-классификации — PJ reset-window записи присутствуют и СОГЛАСОВАНЫ (EXG-5(B): допустимый терминальный исход, НЕ дефект) | incident-якоря (reason, fill/order_sha256) | rid остаётся заблокированным (честный исход; доставка не возобновляется); несогласованные E4-свидетельства → E6 → BLOCKED |
| **order_not_created** | НЕ требуются | decision-якоря | диагностическая |
| **recovery_ack** | НЕ требуются (EJ-внутренняя) | recovery_status, replayed_records | replay-noop |
| **execution_protocol_violation** | НЕ требуются | violation-якоря | диагностическая (fail-closed маркер) |
| **execution_evaluation_error** | НЕ требуются | error-якоря | диагностическая |

### 8.3 Правила двусторонней сверки

1. Сверка выполняется в ОБЕ стороны по таблицам 8.1/8.2; каждая пара
   (EJ-запись ↔ PJ-запись) обязана закрыться в обе стороны.
2. Если соответствие не может быть доказано — **RECOVERY_BLOCKED**
   (никаких эвристик, никаких «объяснений» расхождений).
3. EXG-3 сохранён как обязательный ориентир; гейты H76-C-5a
   (FILL-класс), H76-C-5b (RESET-класс), H76-C-5c (диагностический
   класс) — его классифицированная реализация в H7.6; замена
   односторонней проверкой ЗАПРЕЩЕНА (Correction C ТЗ §5).
4. Сверка НЕ является доказательством PI-2 (глобальный межжурнальный
   порядок) — только содержательная якорная связность.

## 9. RESET-КЛАССИФИКАЦИЯ И RESET RECOVERY MATRIX (Correction B ТЗ §4.3)

Категории проверок разделены ЯВНО:

* **Обычные Fill:** EJ fill lifecycle (order_created → fill_created →
  fill_applied [+ fill_voided]); соответствующий PJ transition
  (OPENED/CLOSED); проверка EXG-3 в обе стороны; проверка идентичности
  и digest.
* **RESET_CLEARING:** PJ RESET_CLEARING; соответствующая EJ
  `reset_cancelled`, ЕСЛИ предусмотрена фактическим сценарием (полный
  протокол движка); PJ position_reset_observation; reset epoch anchors
  (reset_version_anchor = notice.state_version_after [CORRECTION-1]);
  связь с исходным состоянием позиции (before_state/pre_reset_slot);
  проверка отсутствия ретроактивного восстановления старой позиции.
  Синтетический decision-ключ НЕ связывается с обычным fill_created;
  payloads и identity-формулы НЕ изменяются.

**RESET recovery matrix (7 сценариев):**

| # | Сценарий | Достоверно известные факты | Какие записи должны существовать | Восстановимо? | Повторная обработка | Итог |
|---|---|---|---|---|---|---|
| R1 | RESET observation сохранён, RESET_CLEARING отсутствует | observation-якоря (epoch_after, state_version_after, trigger, position_cleared, pre_reset_slot) | при `position_cleared=false` — РОВНО наблюдение (очистки и не было: открытой позиции не было); при `position_cleared=true` — также RESET_CLEARING | ДА при position_cleared=false; НЕТ при true | не требуется (RESET уже в ДМ) | RECOVERY_COMPLETE / **BLOCKED (H76-B-21)** при position_cleared=true без перехода (fabricate ЗАПРЕЩЁН) |
| R2 | RESET_CLEARING сохранён, EJ reset_cancelled отсутствует | подтверждённый переход очищения | EJ reset_cancelled (rid, epoch) [фактический порядок: сводка движка ДО vpm.on_reset] + observation position_cleared=true | НЕТ | — | **RECOVERY_BLOCKED** (инвариант порядка фаз/CP-снимка нарушен — дефект/подмена; сценарий 13-г) |
| R3 | EJ reset_cancelled сохранён, PJ RESET_CLEARING отсутствует | подтверждённая сводка движка | PJ observation (rid, epoch); при position_cleared=true — также RESET_CLEARING | ДА при position_cleared=false (очистки не было); НЕТ при true | H7.6 notice НЕ пере-доставляет; повторная доставка — владелец/источник (идемпотентность DC-2(б)) | RECOVERY_COMPLETE / **BLOCKED** (сценарий 13-в) |
| R4 | Все RESET-записи сохранены | полный RESET-набор | observation (+RESET_CLEARING при position_cleared=true) + reset_cancelled | ДА | повторный notice той же эпохи → no-op (DC-2(б)); повторное чтение восстановленного RESET — идемпотентно | RECOVERY_COMPLETE |
| R5 | Сохранена только часть записей из разных журналов (в ПОДТВЕРЖДЁННОМ CP) | каждая присутствующая запись | по таблицам 8.1/8.2 и R1-R3 | по классификации | запрещено придумывать отсутствующие записи | RECOVERY_COMPLETE (легальные комбинации) / **BLOCKED** (любая непоказуемая комбинация) |
| R6 | Повторный RESET в новой эпохе | adjacency: epoch_after = текущая + 1 [ФАКТ manager.py:1165-1179] | observation новой эпохи; anchor новой эпохи | ДА | та же эпоха + тот же anchor → observation no-op (reset_repeat=true); та же эпоха + другой anchor → CONFLICTING_RESET (F-11/R13, владелец NQ-7) | RECOVERY_COMPLETE / **BLOCKED** при конфликте якорей (две observation одной эпохи с разными anchors) |
| R7 | Повторное чтение уже восстановленного RESET | детерминированный replay | — | ДА | идемпотентно (recover() replay; повторный notice → no-op) | RECOVERY_COMPLETE |

Запрещено придумывать отсутствующие RESET-записи; НЕ связывать
синтетический RESET_CLEARING decision key с обычным fill_created.

## 10. E2/E4 ПОСЛЕ ПОЛНОГО ПЕРЕЗАПУСКА (сохранено Stage 0 — без изменений)

* **E2 после рестарта**: РОВНО семь шагов K2a; РОВНО ОДИН глобальный
  `vpm.recover()` на сессию (ED-30/INV-21/22); публичная перепроверка
  (`recovery_status == RECOVERED`, `is_applied()`, `transition_for()`
  identity-равен PJ-записи, якоря/watermarks) ДО ack; ack =
  `fill_applied(recovery)` ТОЛЬКО после шагов 1–6 без единого отказа.
* **E4 после рестарта**: Outcome 3 EXECUTION_BLOCKED — единственное
  поведение v1 (ED-29): НИ повторной доставки ResetNotice, НИ
  реконструкции RESET через VPM recover; состояние незавершённых
  order/fill СОХРАНЯЕТСЯ; E4 не авторизует глобальный проход.
* **Повторное применение Fill исключено** механизмами принятых слоёв:
  (1) VPM state_registry (PD-17); (2) `is_applied()`/`transition_for()`;
  (3) дедуп-ключ движка `(rid, stream_epoch, decision_sha256)`;
  (4) K2a-перепроверка перед ack + EXG-гейты. Exactly-once заявляется
  ТОЛЬКО в этом доказанном объёме.
* **Повторное создание виртуальной позиции** из-за ошибочного replay
  исключено: `vpm.recover()` восстанавливает occurrences из
  OPENED-переходов PJ; повторный apply на том же ключе отклоняется
  реестром.
* **RESET-границы сохраняются**: журналы не усечены; epoch floor,
  reset anchors, pre_reset_slot восстанавливаются replay'ем; старые
  эпохи отклоняются (EPOCH_MISMATCH).

## 11. МОМЕНТ, КОГДА СИСТЕМА СЧИТАЕТСЯ ВОССТАНОВЛЕННОЙ

**RECOVERY_COMPLETE** объявляется РОВНО при одновременном выполнении:

1. все три журнала восстановлены verbatim из ПОДТВЕРЖДЁННОЙ границы
   и прошли §4-§5;
2. `engine.recovery_status` / `vpm.recovery_status` /
   `ledger.recovery_status` ∈ {RECOVERED, RECOVERED_EMPTY};
3. `verify_chain() == VERIFIED`; glue `deliver()` → RECONCILED;
4. **ДВУСТОРОННЯЯ сверка EJ↔PJ успешна в обе стороны** (таблицы
   8.1/8.2; гейты H76-C-5a/5b/5c) — Correction C;
5. RESET-классификация §9 завершена без непоказуемых комбинаций;
6. RecoverySession завершена: SESSION_PASSED, либо все незавершённые
   fill'ы получили документированные исходы (Outcome 1/2; rids с
   Outcome 3 остаются заблокированными — честный результат, не
   препятствие COMPLETE других rids);
7. все применимые якоря metadata сошлись (или metadata отсутствовала
   легально — деградация зафиксирована в отчёте);
8. ни один гейт H76-C-* не провален.

Пост-Recovery flush-цикл: recovery-записи попадают в хранилище при
следующем CP.

**Деградация без slot identities** (metadata отсутствовала легально —
только подслучай D-1 с последующей полной верификацией): восстановление
завершается в режиме «верификация» — все гейты целостности выполняются,
функциональное продолжение восстановленных rids блокируется до
владельческой регистрации; в отчёте фиксируется
RECOVERY_COMPLETE_WITH_DEGRADATION (внутренний подстатус отчёта, НЕ
третье состояние машины).

## 12. ЗАПРЕЩЁННЫЕ ДЕЙСТВИЯ ПРОТОКОЛА (сводка)

1. auto-переход BLOCKED → COMPLETE;
2. любые мутации verbatim-записей, re-index, пересчёт record_sha256;
3. сортировка/переупорядочивание для скрытия ошибок порядка;
4. дописывание «недостающих» записей (в т.ч. потерянного хвоста,
   отсутствующих RESET-записей, PJ-переходов под fill_applied);
5. восстановление позиции «как применённой» по EJ без PJ-перехода;
   восстановление исполнительного состояния по PJ; позиционного — по
   EJ;
6. приватные мутации VPM/движка/Ledger (только публичные API);
7. автоматическая повторная доставка/восстановление после отказа;
   повторная доставка ResetNotice со стороны H7.6;
8. включение `execution_enabled` и любая активация исполнения;
9. чтение окружения/сети/секретов; системные часы в вычислениях и в
   определении порядка подтверждений;
10. fallback metadata вне единственного допустимого подслучая D-1.
