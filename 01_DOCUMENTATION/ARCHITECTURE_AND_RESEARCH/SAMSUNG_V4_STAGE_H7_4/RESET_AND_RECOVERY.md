# SAMSUNG V4 — STAGE H.7.4 (PHASE 1.3: NUMERICAL EXAMPLES & DOCUMENT CONSISTENCY CORRECTION)
# RESET_AND_RECOVERY — RESET И ВОССТАНОВЛЕНИЕ AUDIT LEDGER

**Дата:** 2026-12-04. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**PHASE 1.2:** документ согласован с корректировкой PHASE 1.2 №1
(§3.4 №2 — точная формулировка: рекурсивное исключение метки из
проекции P-ID ≠ identity-нейтральность меток, покрытых source
identity). Корректировки PHASE 1.1 (пересчёт хешей при recover() —
только через P-ID; восстановление РЕЕСТРОВ §1.1/§1.2 — вкл. сверку
ledger_operation_id) сохранены.
**PHASE 1.3:** изменения правил recovery НЕТ; документ пересогласован
с исправленным числовым примером AUDIT_RECORD_MODEL §10 (position_id
РОВНО по PD-1; run_identity — ПОЛНЫЙ объект AL-1; source=SIGNAL).
Корректировки PHASE 1.1/1.2 сохранены.
**База:** текущий базлайн репозитория PHASE 1.3 —
`a470c5f09a501c7378cb253370fc7b9cc3a9390f` (main; = пакет PHASE 1.2
интегрирован владельцем). ПРЕДЫДУЩИЙ базлайн документации H7.4
PHASE 1.2 — `48a3da1eed4f80b19c947af133b391de6f53b076` (НЕ текущий
HEAD). ПРЕДЫДУЩИЙ базлайн документации H7.4 PHASE 1 —
`1af7d383c5fd1c0409d4e93ef463a38ee505ef94` (НЕ текущий HEAD).
Дерево КОДА идентично `9659dec…` — diff 9659dec..a470c5f0 содержит
ТОЛЬКО каталог SAMSUNG_V4_STAGE_H7_4/ (проверено git diff).
**Статус:** реализует DC-9 [ФАКТ: «RESET: audit не очищается»] и
DC-2 (а)(б)(в) зеркала [ФАКТ IDEMPOTENCY_REPLAY_AND_RESET §5 H.7.3];
PD-13 (in-memory + append-only + replay; fail-closed до
восстановления); согласовано с RECOVERY_CONSISTENCY gate C-1…C-10
[ФАКТ H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL §2] и сценариями
A/B (первое событие эпохи A+2 / K+1). Ledger НЕ управляет lifecycle
никаких слоёв (граница — DOWNSTREAM_INTEGRATION §2).

---

## 1. Что RESET означает для Ledger'а

ResetNotice (DC-2 [ФАКТ]) — управляет СЛОЯМИ, не Ledger'ом. Ledger:

1. НЕ очищает audit-chain (DC-9 [ФАКТ]); НЕ очищает собственный
   AuditJournal; НЕ очищает реестр дедупа (IDEMPOTENCY §1.1).
2. Аудирует RESET-факты КАК ОБЫЧНЫЕ записи слоёв:
   * layer=DECISION_STREAM: ReaderJournal-записи kind=reset
     (payload = DC-2 ResetNotice.as_dict());
   * layer=SIGNAL: kind=reset / reset_repeat (payload якорь DC-2);
   * layer=RISK: kind=reset / reset_repeat;
   * layer=POSITION: kind=position_reset_observation и (при открытой
     позиции) transition kind=RESET_CLEARING с pre-reset снимком
     [ФАКТ H7.3 RESET_AND_RECOVERY §5].
   Извлечение якорей — закрытая per-kind таблица (AUDIT_RECORD_MODEL
   §5): stream_epoch = stream_epoch_after новой эпохи [ФАКТ
   notices.py:110]; event_id nullable при trigger="api" [ФАКТ
   notices.py:134-143] → None сохраняется без подмены.
3. После RESET chain продолжается БЕЗ специальной обработки: эпохи
   живут в payload слой-записей (N-14: якоря включают эпоху);
   глобальная chain эпох не разрывается — audit_index и prev-сцепка
   непрерывны сквозь RESET [ФАКТ DC-9: audit не очищается].

## 2. Межслойная согласованность RESET (позиция Ledger'а)

| Слой | RESET-поведение [ФАКТ] | Ledger |
|---|---|---|
| H.3 | состояние сброшено, epoch+1, anchor A | (безынстансно для Ledger; виден через записи слоёв) |
| H.6 | reset_record (state_version_after, stream_epoch_after) | digest-only сверка ВНЕШНЕГО источника [ПРЕДЛОЖЕНИЕ OD-10; HASH_CHAIN §6.2; НЕ слой AUDIT_LAYERS] |
| H.7.0 Reader | очистка реестров; floor=epoch_after; журнал сохранён | ингест kind=reset |
| H.7.1/H.7.2 | очистка реестров; повтор → no-op+audit | ингест reset/reset_repeat |
| H.7.3 VPM | §5 H7.3 IDEMPOTENCY: observation (+ RESET_CLEARING при OPEN) | ингест как обычные записи |
| **H.7.4 Ledger** | **audit не очищается; chain непрерывна; реестр дедупа сохраняется** [ФАКТ DC-9] | — |

Сверка digest после RESET — предусмотрена upstream [ФАКТ
IDEMPOTENCY_REPLAY_AND_RESET §5.4: «H.7.4 Ledger — сверка digest
после RESET»]: reconcile() вызывается владельцем после завершения
RESET-цепочки (периодичность — решение владельца, OD-8).

## 3. Восстановление Ledger'а (recover)

### 3.1. Модель

* v1: in-memory + append-only AuditJournal (PD-13-зеркало); snapshot
  restoration — H.7.6 (вне v1).
* Восстановление — ТОЛЬКО детерминированный replay СОБСТВЕННОГО
  AuditJournal (mirror TF-11 H.7.3: восстановление из чужих данных
  запрещено). H3 snapshot, слой-журналы и внешние файлы НЕ являются
  источником или доказательством восстановления Ledger'а.

### 3.2. Статусы (зеркало VPM recovery_status [ФАКТ])

| Статус | Условие | Доступные операции |
|---|---|---|
| `UNRECOVERED` | журнал непустой и recover() не завершён / завершился отказом | только recover(); observe/reconcile/checkpoint/чтение chain → AuditStateError |
| `RECOVERED_EMPTY` | журнал пустой (новый прогон) | все операции |
| `RECOVERED` | replay успешно завершён | все операции |

### 3.3. Процедура recover()

1. Последовательное чтение записей журнала в record_index-порядке:
   verify_continuity() (дыра → AuditStateError; «додумывание» дыр
   запрещено — PD-13-зеркало).
2. Верификация chain от genesis: prev-сцепка + пересчёт audit_sha256
   каждой записи по ЕДИНОЙ проекции P-ID (HASH_CHAIN §4;
   AUDIT_RECORD_MODEL §3); любая невязка → AuditStateError +
   LEDGER-инцидент невозможен (сам журнал дефектен) — статус
   UNRECOVERED, fail-closed.
3. run_identity всех записей == конфигурации бит-в-бит (иначе
   RUN_IDENTITY_MISMATCH → UNRECOVERED).
4. Пересборка реестра дедупа слой-записей из записей chain
   (детерминированно, IDEMPOTENCY §1.1) И реестра LEDGER-операций
   (IDEMPOTENCY §1.2 — для каждой chain-записи layer=LEDGER
   ledger_operation_id пересчитывается из payload по закрытым формам
   AUDIT_RECORD_MODEL §6.2 и сверяется со значением в payload;
   несовпадение → JOURNAL_DEFECT → AuditStateError/UNRECOVERED —
   fail-closed; корректировка PHASE 1.1 №4).
5. Успех → RECOVERED (+ повторный verify_chain — идемпотентная
   перепроверка).

### 3.4. Матрица повреждений

| # | Сценарий | Поведение |
|---|---|---|
| 1 | дыра record_index | UNRECOVERED (fail-closed) |
| 2 | изменено identity-содержимое исторической записи (любое identity-поле; при этом ТОЛЬКО метки ВНЕ источник-identity — AuditRecord-уровень processing_timestamp — исключены проекцией) | AUDIT_SHA_MISMATCH → UNRECOVERED. Примечание (V-9=B/P-ID; уточнено корректировкой PHASE 1.2 №1): изменение ТОЛЬКО processing_timestamp УРОВНЯ AuditRecord не меняет audit_sha256 (метка вне identity-проекции); изменение ЛЮБОГО identity-поля — вкл. вложенную метку уровня перехода POSITION (покрыта source record_sha256) и event_time (входит в источник-композицию и в проекцию) — меняет audit_sha256 и выявляется (примеры B2/C — AUDIT_RECORD_MODEL §10); tamper-evidence меток вне источник-identity — внешние процедуры владельца (FAILURE AL-TF-21; остаточный риск §4 п.6) |
| 3 | разрыв prev-сцепки | PREV_LINK_MISMATCH → UNRECOVERED |
| 4 | чужой run_identity в журнале | RUN_IDENTITY_MISMATCH → UNRECOVERED (чужой прогон не «продолжается») |
| 5 | пустой журнал при непустой конфигурации | RECOVERED_EMPTY — легальное начало прогона |
| 6 | частичный журнал (обрыв процесса) | recover() успешен на доступном префиксе, ЕСЛИ chain префикса целая: восстановленное состояние честно отражает записанный префикс; инцидентом НЕ считается (append-only журнал = фактическая история), но факт «обрыва» виден внешне (audit_digest отличается от внешних якорей checkpoint — если ведутся) |
| 7 | подмена «journal = слой-журнал» (попытка восстановления из чужого журнала) | контрактно невозможна: recover() не принимает источников; AL-TF-11 |
| 8 | ledger_operation_id в payload LEDGER-записи не сходится с пересчётом из op_scope (дефект/подмена payload) | JOURNAL_DEFECT → AuditStateError → UNRECOVERED (fail-closed; IDEMPOTENCY §1.2; AUDIT_RECORD_MODEL §6.1) — корректировка PHASE 1.1 №4 |

## 4. Recovery слоёв и Ledger (разграничение)

| Сущность | Восстанавливает | НЕ делает |
|---|---|---|
| VPM recover() [ФАКТ] | позиционное состояние из СВОЕГО PositionJournal | не восстанавливает Ledger; не пишет chain (PD-19: VPM не создаёт глобальной цепочки) |
| Ledger recover() | chain + реестр дедупа из СВОЕГО AuditJournal | не восстанавливает слои; не вызывает recover() слоёв; не двигает watermark'ы |
| RECOVERY_CONSISTENCY gate C-1…C-10 [ФАКТ] | glue-процедура согласования H3↔VPM на публичных API | Ledger НЕ выполняет gate; Ledger не является участником C-1…C-10 (gate сравнивает H3 и VPM, не audit-chain) |

После успешного recovery слоёв Ledger продолжает chain обычными
операциями observe/reconcile; RECOVERED Ledger'а ≠ «доставка
разрешена» (право доставки определяется glue; Ledger — пассивный
наблюдатель).

## 5. Согласование ledger-recovery с процессом владельца

Рекомендуемая цепочка восстановления (все вызовы — владелец/glue на
публичных API; НИКАКОЙ неявной автоматике):

```
Reader.replay → Interpreter → RiskGate → VPM.recover()
→ (RECOVERY_CONSISTENCY gate → PASSED)
→ AuditLedger.recover()        # из СВОЕГО журнала
→ AuditLedger.reconcile(<каждый слой>)   # сверка: слой-журналы ↔ chain
→ возобновление доставки (решение владельца)
```

Любое звено, доказательство которого недоступно, — fail-closed у
СВОЕГО владельца; Ledger не «компенсирует» отсутствие доказательств
у слоёв и наоборот (расхождение digest после recovery — аудит-инцидент
[ФАКТ DC-9]).

## 6. Инварианты (сводка)

* audit-chain непрерывна сквозь RESET и recovery (audit_index не
  сбрасывается никогда в рамках прогона).
* audit НЕ очищается (DC-9 [ФАКТ]); «очистка» = новый прогон с новым
  RunIdentity и новой chain.
* Исторические записи (включая инциденты и старые эпохи) не
  переписываются и не удаляются.
* Ledger не участвует в lifecycle-переходах слоёв и не инициирует
  RESET.
* Никаких брокерских/исполнительских семантик; RESET в Ledger —
  только факт в chain, не действие.
