# SAMSUNG V4 — STAGE H.7.4 (PHASE 1.3: NUMERICAL EXAMPLES & DOCUMENT CONSISTENCY CORRECTION)
# DATA_CONTRACTS_H7_4 — КОНТРАКТЫ ДАННЫХ AUDIT LEDGER

**Дата:** 2026-12-04. ARCHITECTURE ONLY / DOCUMENTATION ONLY —
только документы; ноль кода, ноль тестов.
**PHASE 1.2:** документ согласован с корректировками PHASE 1.2 —
№1 (граница правила P-ID — §2) и №2 (event_time: точная семантика
относительно source identity — §2/§4/§9 time_policy). Корректировки
PHASE 1.1 (правило P-ID — §2/§4; сводки v1 — только audit_summary,
OD-13=B; DIGEST_ONLY_SOURCES, AL-3 для digest-only — §5/§8;
идемпотентность LEDGER-операций — §1/OD-15) сохранены.
**PHASE 1.3:** изменения контрактов НЕТ; контракт §3 (AL-1
RunIdentity) ПРИМЕНЁН в числовом примере AUDIT_RECORD_MODEL §10 В
ПОЛНОЙ форме (13 полей; run_identity_sha256 = canonical_sha256 12
upstream-полей [ФАКТ run_registry.py identity_payload()/
run_spec_sha256()]); формула PD-1 не переопределялась. Корректировки
PHASE 1.1/1.2 сохранены.
**База:** текущий базлайн репозитория PHASE 1.3 —
`a470c5f09a501c7378cb253370fc7b9cc3a9390f` (main; = пакет PHASE 1.2
интегрирован владельцем). ПРЕДЫДУЩИЙ базлайн документации H7.4
PHASE 1.2 — `48a3da1eed4f80b19c947af133b391de6f53b076` (НЕ текущий
HEAD). ПРЕДЫДУЩИЙ базлайн документации H7.4 PHASE 1 —
`1af7d383c5fd1c0409d4e93ef463a38ee505ef94` (НЕ текущий HEAD).
Дерево КОДА идентично `9659dec…` — diff 9659dec..a470c5f0 содержит
ТОЛЬКО каталог SAMSUNG_V4_STAGE_H7_4/ (проверено git diff).
**Статус:** контракты конкретизируют DC-9 (`DATA_CONTRACTS.md` §11
H.6.2 [ФАКТ документа]) и N-10 [ФАКТ README_H6_2 §3/§4.6] с учётом
ратифицированных решений: V-9=B, V-12=A, PD-13, PD-19, N-4, N-11,
N-14, N-15, N-20, N-21, N-22, N-23. Конвенции наследуются [ФАКТ]:
deep-frozen объекты; canonical_json/canonical_sha256 (sort_keys,
allow_nan=False); закрытые словари; время — только event-time из
данных; processing timestamp — вне identity-проекции Ledger'а
(V-9=B/P-ID; при этом event_time входит в контрактные композиции
record_sha256/digest() журналов Reader/Position [ФАКТ кода] —
§2/§9); `<layer>_config_sha256` (N-22). Модель AuditRecord —
`AUDIT_RECORD_MODEL.md`; chain —
`HASH_CHAIN_AND_INTEGRITY.md`.

---

## 1. Сводка контрактов H.7.4

| ID | Объект | Источник → Потребитель | Идемпотентность | RESET |
|---|---|---|---|---|
| DC-9 | `AuditRecord` | AuditLedger → владелец (инспекция), H.7.6 (экспорт), будущие отчётные стадии | audit_index + hash-chain (запись) / (layer, record_sha256 hex64) (вход слой-записей, §1.1 IDEMPOTENCY) / ledger_operation_id (вход LEDGER-операций — OD-15, §1.2 IDEMPOTENCY) | audit НЕ очищается [ФАКТ DC-9] |
| AL-1 | `RunIdentity` | glue (владелец) → AuditLedger | run_identity_sha256 | не применимо (identity прогона) |
| AL-2 | `AuditJournal` (записи) | AuditLedger → владелец/Ledger | record-хеш цепочки | журнал НЕ очищается |
| AL-3 | `ReconciliationReport` | AuditLedger → glue/владелец | производный снимок сверки | не очищается; результат дублируется LEDGER-записью |
| AL-4 | `ChainVerificationReport` | AuditLedger → glue/владелец | производный снимок проверки chain | не применимо |
| AL-5 | `AuditOperationPolicy` (конфигурация) | владелец → AuditLedger | audit_config_sha256 (N-22) | смена — только при пустом журнале (PD-17-зеркало) |

Неизменяемые upstream-контракты (без переопределения): DC-1
DecisionEvent, DC-2 ResetNotice, DC-3 SuspensionNotice, DC-4
DeliveryFailureNotice [ФАКТ decision_stream]; DC-5 SignalRecord [ФАКТ
H7.1]; DC-6 RiskVerdict [ФАКТ H7.2.3 §2.1]; DC-7 PositionTransition /
VP-3 PositionJournal-записи [ФАКТ H7.3 DATA_CONTRACTS §4/§8];
PositionJournal.digest()/digest_for(rid) [ФАКТ journal.py:149-159].
Ledger НЕ создаёт объекты DC-1…DC-8 — только потребляет их verbatim
(в payload) и выпускает DC-9.

## 2. DC-9/AuditRecord — детализация

Полная модель полей, доказательный payload, identity projection
(правило P-ID), закрытая per-kind таблица извлечения якорей и
LEDGER_RECORD_KINDS с ledger_operation_id — `AUDIT_RECORD_MODEL.md`
§2–§10. Кратко: 14 полей (audit_index, layer, record_kind,
record_sha256, decision_sha256, runtime_instance_id, event_id,
stream_epoch, payload, run_identity, event_time, processing_timestamp,
prev_audit_sha256, audit_sha256); identity-payload — все поля, кроме
самого audit_sha256; **audit_sha256 = canonical_sha256(project_identity(identity_payload))**,
где project_identity (правило P-ID — AUDIT_RECORD_MODEL §3)
исключает ключ processing_timestamp РЕКУРСИВНО на всех уровнях
вложенности (иные поля не исключаются — корректировка PHASE 1.1 №1);
исходные значения processing_timestamp сохраняются в доказательном
payload без изменений. Граница (корректировка PHASE 1.2 №1 —
AUDIT_RECORD_MODEL §3.4): рекурсивное исключение — свойство
ПРОЕКЦИИ Ledger'а, не универсальный гарант identity-нейтральности
меток: верифицированное source identity (record_sha256 слоя) входит
в identity_payload; метка уровня перехода (POSITION) покрыта
контрактом источника и её изменение меняет audit_sha256 через
record_sha256 (пример B2 — AUDIT_RECORD_MODEL §10);
identity-нейтральны только метки вне источник-identity (примеры
A/B1).

## 3. AL-1 RunIdentity — идентичность прогона

Frozen Mapping/объект; состав [ФАКТ run_registry.py:109-127 —
публичные поля RunSpec, БЕЗ created_at_utc (метаданные вне identity)]:

| Поле | Тип | Источник значения |
|---|---|---|
| `execution_run_id` | str (snake_case, непустой) | RunSpec.execution_run_id |
| `strategy_id` / `strategy_version` | str | RunSpec |
| `definition_sha256` | hex64 | RunSpec |
| `profile_id` / `profile_version` / `profile_hash` | str / str / hex64 | RunSpec |
| `config_hash` | hex64 | RunSpec |
| `passport_sha256` | hex64 | RunSpec |
| `block_catalog_sha256` | hex64 | RunSpec |
| `assembler_version` | str | RunSpec |
| `data_source_id` | str | RunSpec |
| `run_identity_sha256` | hex64 | canonical_sha256(payload предыдущих полей БЕЗ самого поля) — вычисляется конструктором и верифицируется (fail-closed) |

Правила: (а) RunIdentity ИММУТАБЕЛЕН и един для всей audit-chain;
(б) glue строит его из ПУБЛИЧНЫХ полей RunSpec — прямой импорт
runtime_orchestration ядром Ledger ЗАПРЕЩЁН (N-11-зеркало; PUBLIC_API
§5) — [ПРЕДЛОЖЕНИЕ OD-6]; (в) recovery сверяет run_identity
журнала с конфигурацией бит-в-бит; расхождение → UNRECOVERED
(fail-closed) — чужой прогон не «продолжается».

## 4. AL-2 AuditJournal — собственный append-only журнал Ledger'а

Зеркало принятых журналов (ReaderJournal/PositionJournal precedents
[ФАКТ]):

| Поле записи | Содержание |
|---|---|
| `record_index` | монотонный сквозной int (0..n−1); == audit_index соответствующей AuditRecord (паритет порядка; [ПРЕДЛОЖЕНИЕ OD-5]) |
| `kind` | == record_kind AuditRecord (для слоя-записей — verbatim kind слоя; для LEDGER — LEDGER_RECORD_KINDS) |
| `source` | РОВНО одно значение `LEDGER` (закрытый словарь AUDIT_JOURNAL_SOURCES = {LEDGER}) |
| `runtime_instance_id` | == runtime_instance_id AuditRecord (str \| None; None-семантика сохранена) |
| `event_time` | == event_time AuditRecord (None-правило V-9=B) |
| `payload` | ПОЛНАЯ AuditRecord как Mapping (frozen) — самодостаточность восстановления chain; вложенные метки processing_timestamp сохраняются в доказательном payload |
| `record_sha256` | canonical_sha256({record_index, kind, source, runtime_instance_id, event_time, project_identity(payload)}) — правило P-ID применяется к payload-компоненту (полная AuditRecord несёт вложенные метки); вне хеша processing_timestamp РЕКУРСИВНО (V-9=B; корректировка PHASE 1.1 №1) |
| `processing_timestamp` | НЕ-identity (V-9=B); проекция P-ID исключает её и на верхнем уровне записи журнала |

API (прецеденты [ФАКТ] — РОВНО принятый набор): append (только
внутреннее), all_records(), journal_for(rid), count(), count_for(rid),
digest(), digest_for(rid), verify_record(record), verify_digest(expected),
verify_continuity(); ДОПОЛНИТЕЛЬНО ledger-специфика: last_audit_sha256(),
chain_anchor() (= audit_sha256 последней записи \| genesis-значение).
digest()/digest_for(rid) журнала вычисляются по record_identity_payload
записей С ЕДИНОЙ проекцией P-ID (детерминизм сквозь вложенные метки).
RESET журнал НЕ очищает [ФАКТ DC-2(б)-зеркало]. digest() журнала ==
audit_digest() Ledger'а (одна последовательность).

## 5. AL-3 ReconciliationReport — результат сверки

Frozen Mapping:

| Поле | Тип | Правило |
|---|---|---|
| `layer` | str AUDIT_LAYERS \| None | сверяемый слой; None ТОЛЬКО для digest-only внешнего источника (тогда обязателен source_id) |
| `source_id` | str \| None | идентификатор ВНЕШНЕГО digest-only источника (закрытый словарь DIGEST_ONLY_SOURCES — §8: v1 {DECISION_JOURNAL}); None для слой-сверок; РОВНО одно из layer/source_id задано (корректировка PHASE 1.1 №3: H.6 DecisionJournal — НЕ слой AUDIT_LAYERS) |
| `runtime_instance_id` | str \| None | None — сверка whole-journal digest(); str — digest_for(rid); для digest-only — scope сверки H.6 (digest()/digest_for(rid) [ФАКТ decision_journal.py]) |
| `status` | str, закрытый словарь `RECONCILIATION_STATUSES` | {RECONCILED, MISMATCH_DIGEST, MISMATCH_COUNT, SOURCE_UNAVAILABLE} — расширение = решение владельца; для digest-only в v1 применимы RECONCILED / MISMATCH_DIGEST / SOURCE_UNAVAILABLE (MISMATCH_COUNT не возникает: нет входного ожидаемого счётчика — не выдумывается) |
| `expected_digest` | str hex64 \| None | для слой-сверок — digest, пересчитанный Ledger'ом по СВОИМ наблюдённым записям слоя РОВНО по контрактной композиции источника (HASH_CHAIN §6.1); для digest-only — базлайн, ПРЕДОСТАВЛЕННЫЙ владельцем (Ledger не может пересчитать digest H.6 из chain — не выдумывается); None при SOURCE_UNAVAILABLE |
| `actual_digest` | str hex64 \| None | публичный digest()/digest_for(rid) источника; None при SOURCE_UNAVAILABLE |
| `observed_count` | int \| None | число записей слоя, отражённых в chain; None для digest-only (per-record наблюдения источника не существует) |
| `source_count` | int \| None | публичный count()/count_for(rid) источника; None при SOURCE_UNAVAILABLE; для H.6 — доступен [ФАКТ decision_journal.py:193-197] и РЕПОРТУЕТСЯ |
| `checked_at_audit_index` | int | audit_index последней записи chain на момент сверки |

Описание расхождения — СТРУКТУРНОЕ (без свободного текста, N-20):
(status; expected_digest/actual_digest; observed_count/source_count).
Правила: отчёт НЕ мутирует chain; факт сверки дублируется LEDGER-записью
(`ledger_reconciliation`; инциденты — `ledger_digest_mismatch`/
`ledger_completeness_violation` — AUDIT_RECORD_MODEL §6).
SOURCE_UNAVAILABLE (источник не отвечает публичным API / дефект вызова) — fail-closed
инцидент, НЕ «успех по умолчанию». Идемпотентность результата сверки —
IDEMPOTENCY §1.2 (OD-15).

## 6. AL-4 ChainVerificationReport — результат проверки chain

| Поле | Тип | Правило |
|---|---|---|
| `status` | str {VERIFIED, BROKEN} | закрытый словарь |
| `broken_audit_index` | int \| None | первая позиция, где проверка не сошлась |
| `reason_code` | str \| None | закрытый словарь `CHAIN_VIOLATION_REASONS` = {PREV_LINK_MISMATCH, AUDIT_SHA_MISMATCH, INDEX_DISCONTINUITY, RUN_IDENTITY_MISMATCH, GENESIS_MISMATCH} |

## 7. AL-5 AuditOperationPolicy — конфигурация (N-22)

| Блок | Содержание | Правило |
|---|---|---|
| `audit_policy_version` | str (непустой) | метка владельца |
| `enabled_layers` | кортеж подмножества AUDIT_LAYERS | v1: {DECISION_STREAM, SIGNAL, RISK, POSITION, LEDGER} РОВНО (EXECUTION недоступен до H.7.5); наблюдение disabled-слоя → AuditInputError (fail-closed, не тихий пропуск) |
| `verify_layer_record_sha256` | bool | v1: True (пересчёт хеша записи слоя при наблюдении — AUDIT_RECORD_MODEL §4 п.2); False ЗАПРЕЩЁН в v1 (ослабление целостности — решение владельца при необходимости) |
| `audit_config_sha256` | hex64 | canonical_sha256(payload блоков без самого поля) |

Правила: неполная/некорректная конфигурация → AuditConfigError при
конструировании (fail-closed); frozen; смена audit_config_sha256 при
непустом журнале → AuditConfigError (зеркало PD-17-policy-binding).

## 8. Закрытые словари H.7.4 (сводка)

* `AUDIT_LAYERS` — {DECISION_STREAM, SIGNAL, RISK, POSITION, EXECUTION,
  LEDGER} — РОВНО DC-9 [ФАКТ]. Граница (корректировка PHASE 1.1 №3):
  DECISION_STREAM — слой H.7.0 (ReaderJournal); H.6 DecisionJournal в
  AUDIT_LAYERS НЕ входит и слоем не объявляется — он ВНЕШНИЙ
  digest-only источник (ниже).
* `DIGEST_ONLY_SOURCES` — {DECISION_JOURNAL} — внешние источники
  digest-only сверки (записи НЕ ингестируются, в chain НЕ входят;
  контракт результата — HASH_CHAIN §6.2; [ПРЕДЛОЖЕНИЕ OD-10]);
  расширение — решение владельца (N-20).
* `LEDGER_RECORD_KINDS` — 5 значений (AUDIT_RECORD_MODEL §6);
  payload каждой LEDGER-записи несёт ledger_operation_id (OD-15).
* `AUDIT_JOURNAL_SOURCES` — {LEDGER}.
* `RECONCILIATION_STATUSES` — {RECONCILED, MISMATCH_DIGEST,
  MISMATCH_COUNT, SOURCE_UNAVAILABLE}.
* `CHAIN_VIOLATION_REASONS` — {PREV_LINK_MISMATCH, AUDIT_SHA_MISMATCH,
  INDEX_DISCONTINUITY, RUN_IDENTITY_MISMATCH, GENESIS_MISMATCH}.
* `AUDIT_INTEGRITY_VIOLATION_REASONS` — {LAYER_RECORD_SHA_MISMATCH,
  STRUCTURAL_VALIDATION_FAILED, DUPLICATE_CONFLICT, JOURNAL_DEFECT,
  SOURCE_UNAVAILABLE}.
* `GENESIS_MARKER` — константа "AUDIT_CHAIN_GENESIS" (HASH_CHAIN §2).
* `LEDGER_OP_MARKER` — константа "AUDIT_LEDGER_OPERATION"
  (ledger_operation_id — AUDIT_RECORD_MODEL §6.1, OD-15).

Расширение любого словаря — отдельное решение владельца (N-20).

## 9. Отличия от upstream-формулировки DC-9 (таблица конкретизации)

| Аспект | DC-9 upstream (H.6.2, [ПРЕДЛОЖЕНИЕ]) | H.7.4 конкретизация | Статус |
|---|---|---|---|
| поля | список 11 групп без per-record хеша chain | + audit_sha256 (per-record identity) — chain технически невозможна без него | [ПРЕДЛОЖЕНИЕ OD-1] |
| audit_index | «монотонный int в рамках прогона» | 0-based, непрерывность 0..n−1, паритет record_index собственного журнала | [ПРЕДЛОЖЕНИЕ OD-5] |
| layer | закрытый набор 6 значений | БЕЗ ИЗМЕНЕНИЙ; EXECUTION — резерв до H.7.5 | [ФАКТ] |
| run_identity | «execution_run_id + run_spec-хеши» | контракт AL-1 (публичные поля RunSpec, без created_at_utc) | [ПРЕДЛОЖЕНИЕ OD-6] |
| time_policy | «event time и processing timestamp как отдельные поля вне identity» | точная семантика (корректировка PHASE 1.2 №2): V-9=B касается identity СОБЫТИЯ (родословная decision_sha256 [ФАКТ decision_model.py:488-490]), а не контрактных композиций принятых журналов: ReaderJournal/PositionJournal ВКЛЮЧАЮТ event_time в record_sha256/digest() и исключают processing_timestamp [ФАКТ кода, база 48a3da1] — H7.4 сохраняет source identity БЕЗ изменений и НЕ заявляет identity-нейтральность event_time. Конкретизация уровня Ledger (правило P-ID — PHASE 1.1 №1): processing_timestamp — вне identity-хешей Ledger'а РЕКУРСИВНО (все уровни вложенности), исходные значения сохраняются в доказательном payload; event_time — verbatim-содержимое данных события, входит в identity-представление AuditRecord («остальные поля не исключаются автоматически») — identity-ЗНАЧИМО; граница универсального гаранта — AUDIT_RECORD_MODEL §3.4 (метки уровня перехода покрыты source record_sha256 — пример B2). Подтверждение интерпретации — открытый вопрос №4; изменение source identity — OD-16 | [ФАКТ V-9=B; источник-контракт [ФАКТ кода]; P-ID закреплён корректировкой №1 PHASE 1.1; граница — №1 PHASE 1.2] |
| record_kind | «record_kind» без конкретизации | verbatim kind слоя + LEDGER_RECORD_KINDS | конкретизация |
| сверка digest | «периодическая и по требованию» | reconcile()/reconcile_digest_only() — ВЫЗЫВАЕТСЯ glue (владелец определяет периодичность); Ledger сам не планирует; digest-only результат — AL-3 с source_id (H.6 — внешний digest-only источник, НЕ слой AUDIT_LAYERS) | [ПРЕДЛОЖЕНИЕ OD-8/OD-10; корректировка №3] |
| RESET | «audit не очищается» | БЕЗ ИЗМЕНЕНИЙ (RESET_AND_RECOVERY §2) | [ФАКТ] |
