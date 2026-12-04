# SAMSUNG V4 — STAGE H.7.4 (PHASE 1.3: NUMERICAL EXAMPLES & DOCUMENT CONSISTENCY CORRECTION)
# HASH_CHAIN_AND_INTEGRITY — HASH-CHAIN, ЦЕЛОСТНОСТЬ, СВЕРКА DIGEST

**Дата:** 2026-12-05. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**PHASE 1.2:** документ согласован с корректировками PHASE 1.2 —
№1 (граница правила P-ID: рекурсивное исключение метки из проекции
≠ identity-нейтральность меток, покрытых source identity — §1
уточнён; подробнее AUDIT_RECORD_MODEL §3.4, примеры B1/B2 §10) и
№2 (event_time: входит в контрактные композиции
ReaderJournal/PositionJournal [ФАКТ кода] — §6.1 отмечено явно).
Корректировки PHASE 1.1 (P-ID как единое правило identity-хешей
Ledger'а; контрактные композиции digest() — §6.1; H6 digest-only —
§6.2; OD-15) сохранены.
**PHASE 1.3:** изменения правил chain НЕТ (genesis-формула §2,
сцепка §3, verify_chain §4 — без изменений); значения числового
примера AUDIT_RECORD_MODEL §10 пересчитаны (position_id по PD-1;
полный run_identity AL-1; source=SIGNAL) — genesis примера
вычислен от нового run_identity_sha256. Корректировки PHASE 1.1/1.2
сохранены.
**База:** текущий базлайн репозитория PHASE 1.3 —
`a470c5f09a501c7378cb253370fc7b9cc3a9390f` (main; = пакет PHASE 1.2
интегрирован владельцем). ПРЕДЫДУЩИЙ базлайн документации H7.4
PHASE 1.2 — `48a3da1eed4f80b19c947af133b391de6f53b076` (НЕ текущий
HEAD). ПРЕДЫДУЩИЙ базлайн документации H7.4 PHASE 1 —
`1af7d383c5fd1c0409d4e93ef463a38ee505ef94` (НЕ текущий HEAD).
Дерево КОДА идентично `9659dec…` — diff 9659dec..a470c5f0 содержит
ТОЛЬКО каталог SAMSUNG_V4_STAGE_H7_4/ (проверено git diff).
[ФАКТ] источник-поведение инспектировано по коду базы a470c5f0 (дерево кода идентично 9659dec/48a3da1 — изменения кода между базлайнами отсутствуют).
**Статус:** реализует DC-9 [ФАКТ: «prev_audit_sha256 — цепочка хешей
(tamper-evident)»] и N-10 [ФАКТ: «сверяет digest'ы журналов слоёв»];
PD-19 (глобальная цепочка — собственность ТОЛЬКО Ledger'а; слои
сохраняют собственные плоские хеши), N-20/N-23 (детерминизм,
bit-for-bit replay). Прецеденты [ФАКТ]: canonical_sha256
(validators/canonical.py), record_sha256/digest()/digest_for()/verify_*
всех четырёх принятых журналов.

---

## 1. Свойства chain

| Свойство | Обеспечение |
|---|---|
| Tamper-evident | каждая запись несёт prev_audit_sha256 (= audit_sha256 предыдущей) и собственный audit_sha256; изменение ЛЮБОГО исторического поля ломает ВСЮ последующую chain |
| Append-only | AuditJournal не предоставляет ни одной операции изменения/удаления (mirror [ФАКТ] принятых журналов: приватный список, наружу — только tuple-копии) |
| Детерминизм | genesis и все хеши — чистые функции содержимого + run_identity; никаких часов/случайности/UUID (V-9=B, PD-19, N-20); identity-хеши Ledger'а вычисляются ТОЛЬКО через проекцию P-ID (AUDIT_RECORD_MODEL §3) — ключ "processing_timestamp" исключается рекурсивно. Граница (корректировка PHASE 1.2 №1): гарантия детерминизма охватывает метки ВНЕ источник-identity (AuditRecord-уровень; уровень записи журнала слоя — AUDIT_RECORD_MODEL §10 A/B1); метка уровня ПЕРЕХОДА (POSITION) покрыта source record_sha256 — её изменение меняет слой-хеш и через него chain (пример B2 §10), что и должно выявляться как различие identity |
| Bit-for-bit replay (N-23) | повторный прогон одного и того же потока слой-записей воспроизводит chain бит-в-бит (включая genesis) |
| Single-writer | единственный писатель chain — AuditLedger (DC-9 [ФАКТ]); «вторая цепочка» того же прогона = инцидент (FAILURE AL-TF-11) |

## 2. Genesis (детерминированное начало chain)

```
genesis_sha256 = canonical_sha256({
    "genesis": GENESIS_MARKER,                # константа "AUDIT_CHAIN_GENESIS"
    "run_identity_sha256": run_identity.run_identity_sha256,
    "audit_policy_version": policy.audit_policy_version,
})
```

* genesis_sha256 — prev_audit_sha256 ПЕРВОЙ записи chain.
* Детерминирован (без времени/случайности) → replay воспроизводит
  genesis бит-в-бит; два Ledger'а с разными run_identity/политикой
  дают РАЗНЫЙ genesis (структурное разведение чужих прогонов —
  fail-closed при recovery: GENESIS_MISMATCH).
* [ПРЕДЛОЖЕНИЕ OD-2: формула genesis; альтернатива «нулевая цепочка
  0x00…00» ОТКЛОНЕНА как подмена отсутствия значения фиктивным
  якорем-константой без привязки к прогону].

## 3. Правило сцепки записей

Для каждой AuditRecord с audit_index = k (k ≥ 1):

```
record[k].prev_audit_sha256 == record[k-1].audit_sha256   (РОВНО)
record[0].prev_audit_sha256 == genesis_sha256             (РОВНО)
record[k].audit_sha256 == canonical_sha256(project_identity(identity_payload(record[k])))
```

(корректировка PHASE 1.1 №1: audit_sha256 каждой записи
вычисляется ТОЛЬКО по проекции P-ID — AUDIT_RECORD_MODEL §3;
prev_audit_sha256 следующей записи = РОВНО этому значению, поэтому
детерминизм хешей распространяется на всю chain — метки
наблюдения не «протекают» в сцепку.)

Никаких исключений и «перепрыгиваний»: любая невязка =
CHAIN_VIOLATION_REASONS-код (DATA_CONTRACTS §6) → fail-closed.

## 4. Верификация chain (verify_chain)

Алгоритм (полный проход; O(n)):

1. audit_index непрерывен 0..n−1 (иначе INDEX_DISCONTINUITY).
2. run_identity каждой записи == конфигурации бит-в-бит (иначе
   RUN_IDENTITY_MISMATCH).
3. record[0].prev_audit_sha256 == genesis_sha256 (иначе
   GENESIS_MISMATCH).
4. Для k ≥ 1: prev-сцепка (иначе PREV_LINK_MISMATCH на позиции k).
5. audit_sha256 каждой записи пересчитывается по identity-payload
   через ЕДИНУЮ проекцию P-ID (AUDIT_RECORD_MODEL §3; то же правило,
   что при создании — иначе невозможно однозначное восстановление)
   (иначе AUDIT_SHA_MISMATCH на позиции k).
6. Всё сошлось → ChainVerificationReport{status=VERIFIED}.

Результаты: отчёт AL-4 (DATA_CONTRACTS §6) + при BROKEN —
LEDGER-запись `ledger_integrity_violation` (причина/позиция БЕЗ
внедрения подозрительного содержимого). verify_chain вызывается
явно владельцем/glue и автоматически при recover(); никакой
авто-коррекции chain не существует.

## 5. Append-only и защита от ретроспективного изменения

* Запись в chain — РОВНО один append в AuditJournal; после append
  запись deep-frozen и недоступна для изменения (mirror [ФАКТ]
  PositionJournal._records — приватный список).
* AuditLedger не expose никаких API вида update/delete/truncate.
* Исторические записи не переписываются при RESET/recovery/расхождении
  digest (DC-9 [ФАКТ]; инциденты ДОПОЛНЯЮТ chain, а не правят её).
* Защита глубины: проверка сцепки выполняется ДО append (новая запись
  с prev ≠ текущему якорю chain → AuditStateError; «вилка» chain
  невозможна внутри одного Ledger'а).

## 6. Сверка digest слой-журналов (N-10; DC-9 [ФАКТ])

### 6.1. Метод

Для каждого источника (layer-журнал с публичными API all_records()/
count()/count_for(rid)/digest()/digest_for(rid) [ФАКТ — все четыре
журнала]):

1. **Доингест хвоста:** все записи источника, ещё не отражённые в
   chain (dedup по (layer, record_sha256) — реестр ТОЛЬКО слой-
   записей, IDEMPOTENCY §1.1), наблюдаются через
   observe_many (IDEMPOTENCY §2) — устраняет ложные расхождения из-за
   простого отставания наблюдения.
2. **Проверка полноты:** source.count() (или count_for(rid)) ==
   observed_count Ledger'а; расхождение → MISMATCH_COUNT +
   `ledger_completeness_violation`.
3. **Проверка digest:** source.digest() (или digest_for(rid)) ==
   digest, пересчитанный Ledger'ом по СВОИМ наблюдённым записям
   слоя РОВНО по контрактной композиции digest() ИСТОЧНИКА
   (таблица ниже; bit-for-bit порядок). Применение проекции P-ID
   к этой сверке ЗАПРЕЩЕНО (корректировка PHASE 1.1 №1 п.4 —
   проверка источника идёт по контракту источника). Расхождение
   → MISMATCH_DIGEST + `ledger_digest_mismatch` — аудит-инцидент
   [ФАКТ DC-9]; никакого «тихого исправления» ни в одну сторону
   (Ledger не правит слой-журнал, слой-журнал не правит Ledger).
4. Результат — ReconciliationReport (AL-3) + LEDGER-запись
   `ledger_reconciliation` (факт сверки аудируется — успех и
   инцидент; РОВНО идентичный повтор результата сверки — no-op
   по реестру LEDGER-операций, IDEMPOTENCY §1.2 — [ПРЕДЛОЖЕНИЕ
   OD-15]).

**Точные контрактные композиции digest() источников** (Ledger
пересчитывает ожидаемый digest ТОЛЬКО так, по verbatim-записям,
хранённым в AuditRecord.payload [ФАКТ record_identity_payload
соответствующих журналов]):

| Источник | Композиция record_identity_payload (элемента последовательности) | Вход в digest? |
|---|---|---|
| ReaderJournal (DECISION_STREAM) | ПОЛНАЯ запись минус ключ processing_timestamp: {record_index, kind, source, runtime_instance_id, event_time, payload, record_sha256} — record_sha256 ВХОДИТ, event_time ВХОДИТ (корректировка PHASE 1.2 №2: identity-нейтральность event_time на уровне источника НЕ заявляется) [ФАКТ decision_stream/journal.py:74-80,159-166] | да |
| SignalJournal | полная запись минус processing_timestamp: {record_index, kind, runtime_instance_id, payload, record_sha256} [ФАКТ signal_interpretation/journal.py] | да |
| RiskJournal | полная запись минус processing_timestamp: {record_index, kind, runtime_instance_id, payload, record_sha256} [ФАКТ risk_gate/journal.py] | да |
| PositionJournal | ЯВНАЯ 6-полевая форма: {record_index, kind, source, runtime_instance_id, event_time, payload} — record_sha256 НЕ входит; event_time ВХОДИТ (корректировка PHASE 1.2 №2), payload VERBATIM — включая вложенную метку уровня перехода (ее изменение меняет digest — AUDIT_RECORD_MODEL §3.4/§10 B2) [ФАКТ virtual_position/journal.py:40-53,149-159] | нет |

digest = canonical_sha256(список identity-форм записей в порядке
record_index); digest_for(rid) — то же по записям экземпляра.
Композиции включают event_time и (для Reader/Signal/Risk)
record_sha256 записей и НЕ зависят от верхнеуровневых меток
processing_timestamp [ФАКТ record_identity_payload журналов]; для
POSITION/Reader digest зависит от VERBATIM-содержимого payload
(включая метку уровня перехода, входящую в контрактный состав слоя
[ФАКТ model.py as_dict] — корректировка PHASE 1.2 №1) — при
наблюдении той же layer-последовательности бит-в-бит digest
совпадает bit-for-bit; расхождение хранимых данных и источника
выявляется как MISMATCH_DIGEST.

### 6.2. Scope сверки

| Слой/источник | Статус | digest-метод [ФАКТ] |
|---|---|---|
| DECISION_STREAM (H.7.0 ReaderJournal) | слой AUDIT_LAYERS — полный ингест | digest()/digest_for(rid) (journal.py:159-172) |
| SIGNAL (H.7.1 SignalJournal) | слой AUDIT_LAYERS — полный ингест | digest()/digest_for(rid) (journal.py:156-165) |
| RISK (H.7.2.5 RiskJournal) | слой AUDIT_LAYERS — полный ингест | digest()/digest_for(rid) (journal.py:176-185) |
| POSITION (H.7.3.1 PositionJournal) | слой AUDIT_LAYERS — полный ингест | digest()/digest_for(rid) (journal.py:149-159) |
| EXECUTION | резерв H.7.5 | — |
| LEDGER | AuditJournal | digest() — самосверка chain (verify_chain §4) |
| H.6 DecisionJournal | ВНЕШНИЙ digest-only источник — НЕ слой AUDIT_LAYERS, записи в chain НЕ входят | digest()/digest_for(rid) (decision_journal.py:199-205) — сверка БЕЗ ингеста |

**Корректировка PHASE 1.1 №3 — три РАЗЛИЧНЫЕ сущности:**
(а) H.6 DecisionJournal — ВНЕШНИЙ digest-only источник проверки
(вне AUDIT_LAYERS; идентификация в отчётах/LEDGER-записях —
source_id="DECISION_JOURNAL", закрытый словарь DIGEST_ONLY_SOURCES
— DATA_CONTRACTS §8); (б) H.7.0 Decision Stream Reader —
ПОЛНОЦЕННЫЙ слой AUDIT_LAYERS под именем DECISION_STREAM (его
записи ингестируются verbatim — AUDIT_RECORD_MODEL §7); (в) H.7.4
Audit Ledger — единственный владелец глобальной chain. Смешение
этих ролей запрещено: H.6 не объявляется слоем AUDIT_LAYERS и
его записи не попадают в chain; слой DECISION_STREAM относится
только к H.7.0.

**Документальный контракт результата digest-only сверки H.6
(reconcile_digest_only — [ПРЕДЛОЖЕНИЕ OD-10]):**

* Идентификация источника: source_id="DECISION_JOURNAL";
  layer отчёта = None (НЕ значение AUDIT_LAYERS).
* Scope: runtime_instance_id — str → digest_for(rid)
  [ФАКТ decision_journal.py:203-205]; None → digest() всего
  журнала [ФАКТ :199-201].
* expected_digest — hex64, ПРЕДОСТАВЛЯЕТСЯ владельцем (базлайн
  из отчёта прогона/ранее зафиксированной сверки); Ledger НЕ может
  пересчитать ожидаемый digest H.6 из своей chain (записи H.6 не
  ингестируются) — подмена/выдумывание значения запрещены
  (AL-6); отсутствие базлайна → вызов невозможен (AuditInputError,
  fail-closed; открытый вопрос №5 — OWNER_DECISION_MATRIX §3).
* actual_digest — публичный digest()/digest_for(rid) источника;
  None при SOURCE_UNAVAILABLE.
* source_count — публичный count()/count_for(rid) [ФАКТ
  decision_journal.py:193-197] — доступен и РЕПОРТУЕТСЯ всегда,
  кроме SOURCE_UNAVAILABLE (None).
* observed_count — None (per-record наблюдения H.6 не существует);
  проверка MISMATCH_COUNT для digest-only в v1 НЕ применима (нет
  входного ожидаемого счётчика; не выдумывается).
* status ∈ RECONCILIATION_STATUSES: RECONCILED / MISMATCH_DIGEST /
  SOURCE_UNAVAILABLE.
* Описание расхождения — СТРУКТУРНОЕ (без свободного текста,
  N-20): пара (expected_digest, actual_digest) + source_count +
  статус; инцидент дублируется LEDGER-записью ledger_reconciliation
  (layer=None, source_id="DECISION_JOURNAL") и — при MISMATCH —
  ledger_digest_mismatch (AUDIT_RECORD_MODEL §6).
* Идемпотентность результата — как у всех LEDGER-операций
  (IDEMPOTENCY §1.2, OD-15).

Причина digest-only: записи DecisionJournal не несут per-record
record_sha256 [ФАКТ], verbatim-ингест нарушил бы модель
§4 AUDIT_RECORD_MODEL; H.6 НЕ изменяется ради Ledger (AL-4/AL-5).

### 6.3. Правила отказа сверки

* SOURCE_UNAVAILABLE (исключение/недоступность публичного API
  источника) → инцидент-запись + статус SOURCE_UNAVAILABLE;
  продолжение обработки НЕ запрещено (Ledger — пассивный наблюдатель),
  но инцидент не «тихо» исчезает — он в chain навсегда.
* Повторная сверка после инцидента: новый РЕЗУЛЬТАТ (изменившиеся
  digest'ы/статусы/счётчики) → новая LEDGER-запись; РОВНО
  идентичный повтор результата — no-op (реестр LEDGER-операций,
  IDEMPOTENCY §1.2 — OD-15); старые записи
  не переписываются (история инцидентов сохраняется).
* Ledger НИКОГДА не подменяет digest значением-заглушкой и не
  «заполняет» недоступность нулём (None ≠ 0).

## 7. Позиционные digest-связки (интеграция с H.7.3)

* PositionJournal.digest()/digest_for(rid) [ФАКТ journal.py:149-159] —
  канонический сверочный якорь слоя POSITION (DC-9 [ФАКТ]:
  «digest()/digest_for(rid) для сверки»).
* Расхождение digest POSITION — аудит-инцидент [ФАКТ
  DOWNSTREAM_INTEGRATION §3.2]; Ledger фиксирует инцидент,
  диагностику ведёт владелец; сам VPM узнаёт о сверке ТОЛЬКО через
  свои публичные verify-методы, если владелец вызовет их (Ledger не
  вызывает мутации и не «чинит» VPM).
* transition_sha256/record_sha256 слоя POSITION переносятся verbatim
  (AUDIT_RECORD_MODEL §8) — двойное хеширование исключено: Ledger
  НЕ создаёт «своего» хеша слойной записи.

## 8. Экспорт внешних якорей

* checkpoint() → LEDGER-запись `ledger_chain_checkpoint`
  {audit_index, audit_digest} — снимок chain на момент вызова;
  владелец может верифицировать внешний снимок без полного replay
  (последовательность: genesis → цепочка до audit_index → сравнение
  audit_digest).
* checkpoint() НЕ мутирует существующие записи; это обычный append
  LEDGER-записи ([ПРЕДЛОЖЕНИЕ OD-11]).
* Экспорт ФАЙЛОВ — H.7.6 (PD-13 [ФАКТ]; не в v1): Ledger v1 не
  выполняет I/O.

## 9. Производительность (риск R-25 [ФАКТ H6_2 ROADMAP])

* observe — O(1) (append + одна canonical-хеш-операция).
* verify_chain/reconcile — O(n) ТОЛЬКО по явному вызову владельца;
  автоматических полных проходов в observe нет.
* Полномасштабная сверка всех слоёв — явная операция владельца;
  никакой фоновой активности (запрет потоков/планировщиков — N-20).
