# SAMSUNG V4 — STAGE H.7.4 (PHASE 1: ARCHITECTURE)
# HASH_CHAIN_AND_INTEGRITY — HASH-CHAIN, ЦЕЛОСТНОСТЬ, СВЕРКА DIGEST

**Дата:** 2026-12-04. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**База:** `9659deccef9ae173b68a3744070da09b42f1443d`.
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
| Детерминизм | genesis и все хеши — чистые функции содержимого + run_identity; никаких часов/случайности/UUID (V-9=B, PD-19, N-20) |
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
record[k].audit_sha256 == canonical_sha256(identity_payload(record[k]))
```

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
   chain (dedup по (layer, record_sha256)), наблюдаются через
   observe_many (IDEMPOTENCY §2) — устраняет ложные расхождения из-за
   простого отставания наблюдения.
2. **Проверка полноты:** source.count() (или count_for(rid)) ==
   observed_count Ledger'а; расхождение → MISMATCH_COUNT +
   `ledger_completeness_violation`.
3. **Проверка digest:** source.digest() (или digest_for(rid)) ==
   canonical_sha256 последовательности identity-форм наблюдённых
   записей слоя, хранимых Ledger'ом (bit-for-bit порядок). Расхождение
   → MISMATCH_DIGEST + `ledger_digest_mismatch` — аудит-инцидент
   [ФАКТ DC-9]; никакого «тихого исправления» ни в одну сторону
   (Ledger не правит слой-журнал, слой-журнал не правит Ledger).
4. Результат — ReconciliationReport (AL-3) + LEDGER-запись
   `ledger_reconciliation` (факт сверки аудируется всегда — и успех
   тоже).

### 6.2. Scope сверки

| Слой | Источник | digest-метод [ФАКТ] |
|---|---|---|
| DECISION_STREAM | ReaderJournal | digest()/digest_for(rid) (journal.py:159-172) |
| SIGNAL | SignalJournal | digest()/digest_for(rid) (journal.py:156-165) |
| RISK | RiskJournal | digest()/digest_for(rid) (journal.py:176-185) |
| POSITION | PositionJournal | digest()/digest_for(rid) (journal.py:149-159) |
| EXECUTION | — | резерв H.7.5 |
| LEDGER | AuditJournal | digest() — самосверка chain (verify_chain §4) |

Digest-only источник: H.6 DecisionJournal (digest()
[ФАКТ decision_journal.py:199-205]) — сверка БЕЗ ингеста записей
(reconcile_digest_only: сравнение digest источника с digest,
предоставленным владельцем/из отчёта прогона) — [ПРЕДЛОЖЕНИЕ OD-10].
Причина: записи DecisionJournal не несут per-record record_sha256
[ФАКТ], verbatim-ингест нарушил бы модель §4 AUDIT_RECORD_MODEL.

### 6.3. Правила отказа сверки

* SOURCE_UNAVAILABLE (исключение/недоступность публичного API
  источника) → инцидент-запись + статус SOURCE_UNAVAILABLE;
  продолжение обработки НЕ запрещено (Ledger — пассивный наблюдатель),
  но инцидент не «тихо» исчезает — он в chain навсегда.
* Повторная сверка после инцидента: новая LEDGER-запись; старые записи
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
