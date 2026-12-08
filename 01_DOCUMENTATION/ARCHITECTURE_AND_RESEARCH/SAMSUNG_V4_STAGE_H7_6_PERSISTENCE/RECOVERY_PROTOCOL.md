# SAMSUNG V4 CORE — H7.6 — STAGE 0
# RECOVERY_PROTOCOL.md — ПРОТОКОЛ ВОССТАНОВЛЕНИЯ ПОСЛЕ ПОЛНОГО
# ПЕРЕЗАПУСКА ПРОЦЕССА

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Stage 0 — Architecture Design (документ 5 из 14)
**Базовый commit:** `709343c83c2d15b8b32f6d68782ddbf61826cffb` (main)
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.
**Дата:** 2026-12-08. **Статус:** ПРОЕКТ (не реализация).

---

## 0. НАЗНАЧЕНИЕ И ПРИНЦИПЫ

Протокол определяет детерминированную последовательность восстановления
после полного завершения процесса (уровень L3 по глоссарию H7.5 —
именно его H7.6 и закрывает). Принципы:

1. **Никаких новых recovery-семантик.** Используются РОВНО принятые
   механизмы: replay собственных журналов (PD-13), `RecoverySession`
   с E1–E6/Outcomes/K2a (ED-29/ED-30/ED-31 — без изменений), дедуп
   Ledger, `reconcile(ej)`, `verify_chain()`.
2. **Fail-closed везде**: любая неоднозначность → RECOVERY_BLOCKED
   (машина состояний — RECOVERY_STATE_MACHINE.md); переход
   BLOCKED → COMPLETE запрещён.
3. **Восстановление идемпотентно** и не оставляет durable-мусора
   (CRASH_CONSISTENCY_MATRIX §4, точка 9).
4. **Без автоматического включения EXECUTION**: восстановленный
   composition root конфигурируется владельцем; H7.6 проверяет якорное
   равенство `execution_config_sha256` и НИКОГДА не включает исполнение
   само.

## 1. ПОСЛЕДОВАТЕЛЬНОСТЬ ВОССТАНОВЛЕНИЯ (МАСТЕР-ПЛАН)

```
[0] STARTUP
    (владелец: путь хранилища, конфигурации, решение о восстановлении)
[1] STORAGE_DISCOVERY      — обнаружение хранилища, сегментов, metadata, orphan tmp
[2] FORMAT_VALIDATION      — версии формата, закрытые словари, огибающие
[3] INTEGRITY_VALIDATION   — штампы, record_sha256, continuity, digest'ы, сегментная цепочка
[4] JOURNAL_RECONSTRUCTION — инжекция verbatim в EJ/PJ/AJ + engine.recover()
[5] POSITION_RECONSTRUCTION— slot re-registration + vpm.recover()
[6] AUDIT_RECONSTRUCTION   — ledger.recover() (chain от genesis)
[7] CROSS_LAYER_VERIFICATION — glue-реплей → RECONCILED; verify_chain; EJ↔PJ
                               связность (H76-C-5); RecoverySession (E1–E6/K2a);
                               сверка снимков/якорей
[8] RECOVERY_COMPLETE | RECOVERY_BLOCKED
```

Каждый шаг соответствует состоянию машины (RECOVERY_STATE_MACHINE.md);
ниже — контракты шагов.

## 2. ШАГ 1 — STORAGE_DISCOVERY

Входные действия (только чтение):

1. проверить `<H76_STORAGE_ROOT>` и `storage_format.json`
   (отсутствие при наличии сегментов → RECOVERY_BLOCKED
   STORAGE_FORMAT_MISSING; отсутствие всего → легальный bootstrap →
   пустой мир, ветка RECOVERED_EMPTY);
2. перечислить сегменты каждого журнала по монотонной
   `journal_local_generation`; обнаружить пропуски нумерации
   (SEGMENT_GAP → BLOCKED);
3. обнаружить orphan `.tmp` — в отчёт discovery (НЕ читаются, НЕ
   удаляются);
4. выбрать последнюю валидную metadata по `flush_generation`
   (невалидный штамп последней → попытка предыдущей; ни одной валидной
   при наличии сегментов → продолжение без якорей metadata, slot
   identities отсутствуют — честная деградация, §9).

Запрещено: чтение файлов вне хранилища, авто-создание каталогов,
исправление имён, «подбор» подходящих файлов.

## 3. ШАГ 2 — FORMAT_VALIDATION

1. `storage_schema_version`, `segment_schema_version`,
   `meta_schema_version` — по правилам
   SCHEMA_VERSIONING_AND_MIGRATION.md: версия выше поддерживаемой →
   RECOVERY_BLOCKED (SCHEMA_VERSION_UNSUPPORTED); неподдерживаемая
   старая (не в SUPPORTED_INPUT_VERSIONS) → BLOCKED;
2. `journal_id` сегмента ∈ {EXECUTION_JOURNAL, POSITION_JOURNAL,
   AUDIT_JOURNAL} и совпадает с каталогом; несовпадение → BLOCKED
   (SEGMENT_STRUCTURAL_INVALID);
3. закрытые словари записей (kinds/sources) проверяются при инжекции
   средствами СООТВЕТСТВУЮЩИХ журналов (restore API, OD-H76-1) —
   хранилище НЕ дублирует словари источников (единственный источник
   словарей — принятый слой).

## 4. ШАГ 3 — INTEGRITY_VALIDATION (проверка SHA/digest/continuity)

Для каждого сегмента, по порядку поколений:

1. `verify_document_stamp` (H2 content_sha256) → иначе BLOCKED
   (SEGMENT_STAMP_MISMATCH);
2. parse + структурная форма сегмента (поля §3.2 STORAGE_DESIGN,
   `record_count == len(records)`, `last_record_index ==
   first_record_index + record_count − 1`) → иначе BLOCKED
   (SEGMENT_STRUCTURAL_INVALID);
3. для каждой verbatim-записи: перерасчёт `record_sha256` по
   identity-формуле СВОЕГО слоя (six-field для EJ/PJ;
   journal_record_identity_payload для AJ) → расхождение → BLOCKED
   (RECORD_SHA_MISMATCH) — это независимый от штампа tamper-чек;
4. пересчёт `segment_digest` по композиции `digest()` источника →
   иначе BLOCKED (SEGMENT_DIGEST_MISMATCH);
5. сегментная цепочка: `prev_segment_digest` == segment_digest
   предыдущего сегмента (первый — "GENESIS") → иначе BLOCKED
   (SEGMENT_CHAIN_MISMATCH);
6. кросс-сегментная непрерывность `record_index`: сквозная 0..n−1
   без дыр/дублей/убываний → иначе BLOCKED (INDEX_DISCONTINUITY);
7. сквозной digest журнала: `canonical_sha256(список identity-форм
   всех записей)` — при наличии metadata-якоря сравнить → иначе
   BLOCKED (JOURNAL_DIGEST_MISMATCH); без metadata — просто
   зафиксировать вычисленный якорь для следующих шагов.

Отдельно для metadata: штамп, структура, монотонность
`flush_generation`, соответствие перечисленным сегментам → иначе
metadata отбраковывается (используется предыдущая валидная; ни одной
— честная деградация §9).

## 5. ШАГ 4 — JOURNAL_RECONSTRUCTION

1. инжекция verbatim-записей в СОЗДАННЫЕ пустыми объекты журналов
   через ратифицируемый restore API (OD-H76-1 — открытый контракт;
   БЕЗ него шаг 4 невозможен: публичного API загрузки у принятых
   журналов нет — несовместимость зафиксирована в
   OPEN_DECISIONS_AND_RISKS §2 OD-H76-1):
   * restore допускается ТОЛЬКО в пустой журнал; валидирует огибающую,
     словари, `record_sha256`, continuity, опциональный expected_digest;
     аппендит verbatim (deep_freeze), НЕ пересчитывая identity;
2. пост-инжекционная перепроверка публичными API: `verify_continuity()`
   (без аргументов, весь журнал — ED-31), `verify_digest(anchor)`,
   для EJ дополнительно `verify_record` выборочно-полный проход
   (стоимость линейна — выполняется полностью);
3. **восстановление движка H7.5**: владелец создаёт
   `ExecutionCompositionRoot`/`ExecutionEngine` с конфигурацией,
   чей `execution_config_sha256` РОВНО равен metadata-якорю
   (CONFIG_IDENTITY_MISMATCH → BLOCKED); затем публичный
   `engine.recover()` — replay СОБСТВЕННОГО EJ:
   * ожидаемый результат: `recovery_status == RECOVERED` (или
     RECOVERED_EMPTY при пустом EJ);
   * смена конфигурации при непустом журнале отклоняется самим
     движком [ФАКТ engine.py:2915-2921] — дубль-защита;
   * `recovery_ack`-запись дописывается движком (verbatim-семантика
     сохраняется; она попадёт в следующий flush-цикл).

Запрещено: инжекция мимо restore API (приватные `_records`), частичная
инжекция, re-index, пересборка записей.

## 6. ШАГ 5 — POSITION_RECONSTRUCTION

1. **re-registration slot identities**: для каждой записи
   `slot_identities` из metadata владелец регистрирует идентичность
   через ратифицируемый публичный метод VPM (OD-H76-2; сегодня —
   задокументированное приватное исключение `_register_slot_identity`,
   прецедент tests/stack.py:20-24). Без metadata slot identities
   отсутствуют → восстановленные rids остаются незарегистрированными —
   VPM честно отклонит advance/apply/portfolio_view для них
   (`_require_registered`); функциональное продолжение для таких rids
   невозможно до владельческой регистрации.
2. публичный `vpm.recover()` — replay СОБСТВЕННОГО PJ:
   * `verify_continuity()` + `verify_record` каждого записывающего
     прохода — внутри самого recover() [ФАКТ manager.py:1340-1344];
   * результат: `recovery_status ∈ {RECOVERED, RECOVERED_EMPTY}`;
     дефект → UNRECOVERED и RECOVERY_BLOCKED (VPM_RECOVERY_FAILED);
   * ОБА водяных знака восстанавливаются НЕЗАВИСИМО (R11 — запрет
     приравнивания applied←confirmed), `reset_version_anchor`,
     `stream_epoch`, реестры, position_seq_counter, period PnL.
3. сверка resume-якорей metadata: `stream_epoch`,
   `reset_version_anchor`, `confirmed_watermark`, `applied_watermark`
   per rid против публичных `vpm.epoch_floor/confirmed_watermark/
   applied_watermark/reset_version_anchor` → расхождение → BLOCKED
   (METADATA_ANCHOR_MISMATCH). Авторитет — журналы; metadata — только
   якорь.
4. (опционально) сверка снимка VPM: перерасчёт `state_snapshot()` и
   сравнение digest'а с `vpm_snapshot_ref` → расхождение → BLOCKED
   (SNAPSHOT_INCOMPATIBLE).

## 7. ШАГ 6 — AUDIT_RECONSTRUCTION

1. владелец создаёт `AuditLedger` с run_identity и политикой РОВНО
   `ap_v2_execution`; якорное равенство `audit_config_sha256` и
   `run_spec_sha256` с metadata → иначе BLOCKED
   (CONFIG_IDENTITY_MISMATCH / RUN_IDENTITY_MISMATCH);
2. публичный `ledger.recover()` — replay СОБСТВЕННОГО AJ:
   непрерывность `audit_index`, genesis-сцепка, prev-сцепка,
   пересчёт `audit_sha256` по единой проекции P-ID, run_identity
   всех записей бит-в-бит, пересборка реестров дедупа и LEDGER-операций
   [ФАКТ ledger.py:211-300]; дефект → UNRECOVERED → BLOCKED
   (AUDIT_CHAIN_BROKEN);
3. пост-проверка: `verify_chain() == VERIFIED` (гейт H76-C-7);
   `last_audit_sha256` сверить с metadata-якорем при наличии.

## 8. ШАГ 7 — CROSS_LAYER_VERIFICATION

Гейты H76-C-* (полный перечень — RECOVERY_STATE_MACHINE.md §4):

* **H76-C-6/H76-C-7 (Audit Ledger ↔ EJ):** владелец создаёт НОВЫЙ
  `ExecutionAuditCoordinator` (state READY, watermark −1) над
  восстановленными EJ и Ledger; публичный `deliver()`:
  `all_records()` → структурная проверка → `observe_many("EXECUTION",
  суффикс)` → `reconcile(ej)` → РОВНО RECONCILED → watermark.
  Повторная доставка всего журнала безопасна (дедуп). Статус != RECONCILED
  → QUARANTINED + RECOVERY_BLOCKED (RECONCILE_NOT_RECONCILED).
* **H76-C-5 (EJ ↔ PJ связность):** каждый durable state-changing
  переход PJ (`transition` с `transition_kind ∈ {OPENED, CLOSED,
  RESET_CLEARING}`) имеет якорь в durable EJ — запись `fill_created`,
  чей payload несёт тот же `decision_sha256` и `stream_epoch`
  (инверсия окнаappend-before-state; нарушение → BLOCKED
  CROSS_JOURNAL_ANCHOR_MISSING). Гейт — СОДЕРЖАТЕЛЬНЫЙ якорный, и он
  НЕ является доказательством PI-2 глобального порядка (см. OVERVIEW §11).
* **H76-C-9 (якоря эпох/RESET):** resume-якоря metadata vs
  восстановленные VPM-водяные знаки/эпохи (выполнен на шаге 5; здесь
  повторно включён в отчёт).
* **RecoverySession по незавершённым fill'ам:** если
  `engine.incomplete_fills()` непуст — владелец открывает
  `open_recovery_session()` и запускает `run()`; классификации E1–E6 и
  Outcomes 1/2/3 — РОВНО ратифицированный протокол:
  * **E2** (PJ-переход есть, реестры пусты — окно append-before-state):
    РОВНО семь шагов K2a; РОВНО ОДИН глобальный `vpm.recover()` на
    сессию (ED-30/INV-22); публичная перепроверка
    (`recovery_status == RECOVERED`, `is_applied()`, `transition_for()`
    identity-равен PJ-записи, якоря/watermarks) ДО ack; ack =
    `fill_applied(recovery)` ТОЛЬКО после шагов 1–6 без единого отказа
    (INV-21);
  * **E4** (reset-окно незавершено): Outcome 3 EXECUTION_BLOCKED —
    единственное поведение v1 (ED-29): НИ re-delivery ResetNotice, НИ
    реконструкция через VPM recover; E4 НЕ авторизует глобальный
    проход;
  * **E1** → Outcome 2 (fill_voided) при полном независимом
    доказательстве неприменения; **E3** → Outcome 1 по якорям; **E6**
    → Outcome 3;
  * любой отказ шага → Outcome 3; повторных автоматических попыток
    нет.
* **Гейт восстановления результата публичными API (сводный):**
  `ej.verify_continuity()`/`verify_digest(anchor)`; `pj` — то же;
  `vpm.recovery_status`; `engine.recovery_status`;
  `ledger.recovery_status`; `verify_chain() == VERIFIED`;
  coordinator: `state == READY`, `last_reconcile_status ==
  RECONCILED`; отчёт RecoverySession: `session_result`,
  `vpm_recover_calls ∈ {0,1}` по ED-30; отсутствие unresolved fills
  после сессии (или документированные блокировки rids).

## 9. МОМЕНТ, КОГДА СИСТЕМА СЧИТАЕТСЯ ВОССТАНОВЛЕННОЙ

**RECOVERY_COMPLETE** объявляется РОВНО при одновременном выполнении:

1. все три журнала восстановлены verbatim и прошли §4–§5;
2. `engine.recovery_status` / `vpm.recovery_status` /
   `ledger.recovery_status` ∈ {RECOVERED, RECOVERED_EMPTY};
3. `verify_chain() == VERIFIED`; glue `deliver()` → RECONCILED;
4. RecoverySession завершена: SESSION_PASSED, либо все незавершённые
   fill'ы получили документированные исходы (Outcome 1/2; rids с
   Outcome 3 остаются заблокированными — это ЧЕСТНЫЙ результат, не
   препятствие для RECOVERY_COMPLETE других rids);
5. все применимые якоря metadata сошлись (или metadata отсутствовала —
   деградация зафиксирована в отчёте восстановления);
6. ни один гейт H76-C-* не провален.

Пост-Recovery flush-цикл: RecoverySession/recovery-записи попадают в
хранилище при следующем CP.

**Деградация без metadata** (slot identities недоступны): восстановление
завершается в режиме «верификация» — все гейты целостности выполняются,
но функциональное продолжение работы восстановленных rids блокируется
до владельческой регистрации; в отчёте восстановления фиксируется
RECOVERY_COMPLETE_WITH_DEGRADATION (внутренний подстатус отчёта,
НЕ третье состояние машины).

## 10. E2/E4 ПОСЛЕ ПОЛНОГО ПЕРЕЗАПУСКА — СПЕЦИАЛЬНОЕ РАЗЪЯСНЕНИЕ

Окна аварийного завершения отображаются на уже классифицированные
состояния (CRASH_CONSISTENCY_MATRIX §2), поэтому после рестарта
возможны ровно те же E-состояния, что и в L1/L2 — обработка
ИДЕНТИЧНА ратифицированной:

* **E2 после рестарта**: тот же K2a (7 шагов, РОВНО ОДИН глобальный
  `vpm.recover()` на сессию, публичная перепроверка до ack). Правила
  ED-29/ED-30/ED-31 и K2a НЕ меняются и НЕ дублируются H7.6.
* **E4 после рестарта**: Outcome 3 EXECUTION_BLOCKED; НИ повторной
  доставки ResetNotice, НИ реконструкции RESET через VPM recover;
  состояние незавершённых order/fill СОХРАНЯЕТСЯ; E4 не авторизует
  глобальный проход даже при смешанной сессии с E2.
* **Повторное применение Fill исключено** четырьмя независимыми
  механизмами принятых слоёв: (1) VPM state_registry — повторный apply
  того же (epoch, decision_sha256) → PositionStateError (PD-17);
  (2) `is_applied()`/`transition_for()`; (3) dedup-ключ движка
  `(rid, stream_epoch, decision_sha256)` — повторное создание ордера
  отклонено (CONFLICTING_REQUEST на другое содержимое / идемпотентный
  возврат на то же); (4) K2a-перепроверка перед ack + EXG-гейты.
  **Повторное создание виртуальной позиции из-за ошибочного replay
  исключено**: `vpm.recover()` восстанавливает occurrences из
  OPENED-переходов PJ; повторный apply на том же ключе отклоняется
  реестром.
* **RESET-границы сохраняются**: журналы не усечены; epoch floor,
  reset anchors и `pre_reset_slot` восстанавливаются replay'ем;
  старые эпохи после восстановления отклоняются (EPOCH_MISMATCH) —
  как в in-process сценариях R7/S-6.

## 11. ЗАПРЕЩЁННЫЕ ДЕЙСТВИЯ ПРОТОКОЛА (сводка)

1. auto-переход BLOCKED → COMPLETE (запрещён ТЗ §6);
2. любые мутации verbatim-записей, re-index, пересчёт record_sha256;
3. сортировка/переупорядочивание для скрытия ошибок порядка;
4. дописывание «недостающих» записей (в т.ч. потерянного хвоста);
5. приватные мутации VPM/движка/Ledger (всё — только публичные API);
6. автоматическая повторная доставка/восстановление после отказа;
7. включение `execution_enabled` и любая активация исполнения;
8. чтение окружения/сети/секретов; системные часы в вычислениях.
