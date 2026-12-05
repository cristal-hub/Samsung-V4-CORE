# SAMSUNG V4 — STAGE H.7.4 PHASE 2 IMPLEMENTATION
# API_REFERENCE — ПУБЛИЧНЫЙ API AUDIT LEDGER (ФАКТИЧЕСКАЯ РЕАЛИЗАЦИЯ)

**Дата:** 2026-12-04. Документ описывает ФАКТИЧЕСКИ реализованный
публичный API пакета `audit_ledger/` (не обещанные возможности).
Сигнатуры РОВНО соответствуют PUBLIC_API_AND_DEPENDENCIES_H7_4 §3
(проверено inspect-гейтом теста I1).

---

## 1. Точка импорта

```python
import audit_ledger  # единственная точка импорта; bootstrap корня H.2
```

Экспорты: `AuditLedger`, `AuditJournal`, `AuditRecord`, `RunIdentity`,
`AuditOperationPolicy`, `ReconciliationReport`, `ChainVerificationReport`,
`AuditError`, `AuditConfigError`, `AuditInputError`, `AuditStateError`,
`AuditEvaluationError`, закрытые словари
(AUDIT_LAYERS/SOURCE_LAYERS/DIGEST_ONLY_SOURCES/LEDGER_RECORD_KINDS/
AUDIT_JOURNAL_SOURCES/RECONCILIATION_STATUSES/CHAIN_VIOLATION_REASONS/
AUDIT_INTEGRITY_VIOLATION_REASONS/RECOVERY_STATUSES/GENESIS_MARKER/
LEDGER_OP_MARKER/V1_ENABLED_LAYERS/LAYER_RECORD_KINDS/ANCHOR_EXTRACTION/
LEDGER_OP_SCOPE_FIELDS/LEDGER_OP_EVIDENCE_FIELDS), константы слоёв/kind'ов,
хелперы (is_hex64/project_identity/compute_audit_sha256/
validate_run_identity_mapping/validate_layer_record/
recompute_source_record_sha256/extract_anchors/op_scope_of/
ledger_operation_id/record_identity_for_digest/expected_layer_digest/
infer_source_layer/REAL_JOURNAL_CLASS_NAMES/journal_record_identity_payload).

## 2. Bootstrap-паттерн (PUBLIC_API §8)

```python
identity = audit_ledger.RunIdentity(execution_run_id=..., ...)  # 12 полей
policy = audit_ledger.AuditOperationPolicy(
    audit_policy_version="...",            # непустая метка владельца
    enabled_layers=audit_ledger.V1_ENABLED_LAYERS)  # v1 РОВНО этот набор

ledger = audit_ledger.AuditLedger(run_identity=identity, policy=policy)
# пустой журнал  → recovery_status == "RECOVERED_EMPTY" (все операции легальны)
# непустой журнал → recovery_status == "UNRECOVERED" (только recover())
#   чужой run_identity → AuditStateError на конструкторе
#   другая версия политики → AuditConfigError на конструкторе (OD-14)
if ledger.recovery_status == "UNRECOVERED":
    ledger.recover()      # fail-closed; дефект → AuditStateError, UNRECOVERED
```

## 3. AuditLedger — публичные методы (сигнатуры РОВНО §3)

```python
class AuditLedger:
    def __init__(self, *, run_identity, policy, journal=None) -> None
    def recover(self) -> None
    def observe(self, layer, record, *, processing_timestamp=None)
    def observe_many(self, layer, records, *, processing_timestamp=None)
    def reconcile(self, source, *, runtime_instance_id=None)
    def reconcile_digest_only(self, source, *, expected_digest,
                              runtime_instance_id=None)
    def audit_records(self) -> tuple      # tuple[AuditRecord]
    def audit_for(self, runtime_instance_id) -> tuple
    def audit_count(self) -> int
    def audit_count_for(self, runtime_instance_id) -> int
    def audit_digest(self) -> str         # == journal.digest()
    def audit_digest_for(self, runtime_instance_id) -> str
    def last_audit_sha256(self) -> str    # genesis при пустой chain
    def audit_summary(self) -> Mapping    # единственная сводка v1 (OD-13=B)
    def verify_chain(self) -> ChainVerificationReport
    def checkpoint(self) -> AuditRecord
    def observed_count(self, layer) -> int
    def observed_count_for(self, layer, runtime_instance_id) -> int
    @property journal -> AuditJournal
    @property config_sha256 -> str        # audit_config_sha256 (N-22)
    @property recovery_status -> str      # UNRECOVERED|RECOVERED_EMPTY|RECOVERED
```

### 3.1. observe / observe_many

* `layer` — ТОЛЬКО {DECISION_STREAM, SIGNAL, RISK, POSITION};
  layer="LEDGER" → AuditInputError (AL-TF-10); layer="EXECUTION" →
  AuditInputError (v1); unknown/disabled → AuditInputError.
* `record` — verbatim-элемент all_records() слоя (Mapping);
  структурная валидация per-layer (класс A) → пересчёт record_sha256
  РОВНО по композиции ИСТОЧНИКА → дедуп (layer, record_sha256) →
  append chain.
* `processing_timestamp` — метка владельца (строка или None); Ledger
  сам метки не вычисляет; в identity-проекцию P-ID не входит.
* Возврат: AuditRecord новой записи или РОВНО ранее записанная
  (дедуп no-op; детерминированный ответ).
* Дефект record_sha256 → LEDGER-инцидент
  ledger_integrity_violation (LAYER_RECORD_SHA_MISMATCH; заявленный/
  пересчитанный хеш без внедрения дефектного payload) +
  AuditEvaluationError; дефектная запись в chain НЕ попадает; ключ
  дедупа НЕ занимает; РОВНО тот же дефект повторно → no-op инцидента.
* Структурно некорректный вход → AuditInputError, НОЛЬ эффектов.

### 3.2. reconcile (HASH_CHAIN §6.1)

Порядок: атрибуция слоя → доингест хвоста (observe_many) → полнота
(count) → digest. Ожидаемый digest — пересчёт Ledger'ом по СВОИМ
наблюдённым записям РОВНО по контрактной композиции источника
(Reader/Signal/Risk — «полная запись минус processing_timestamp»,
включая record_sha256 и event_time; Position — явная 6-полевая форма
без record_sha256), БЕЗ P-ID; сравнение bit-for-bit в порядке chain.

| Статус | LEDGER-записи | Отчёт |
|---|---|---|
| RECONCILED | ledger_reconciliation | expected==actual, counts заполнены |
| MISMATCH_DIGEST | ledger_reconciliation + ledger_digest_mismatch | пара expected/actual + counts |
| MISMATCH_COUNT | ledger_reconciliation + ledger_completeness_violation | counts + оба digest |
| SOURCE_UNAVAILABLE | ledger_reconciliation (статус-инцидент) | expected/actual/source_count = None |

Идемпотентность: РОВНО идентичный повтор результата — no-op по реестру
ledger_operation_id (возвращается существующая запись; отчёт — свежий
снимок текущего вызова); РАЗНЫЙ результат — новая запись (маскировка
невозможна).

Атрибуция слоя (закрытая процедура, reconcile.py):
1. имя типа РЕАЛЬНОГО журнала — ReaderJournal→DECISION_STREAM,
   SignalJournal→SIGNAL, RiskJournal→RISK, PositionJournal→POSITION
   (реестр имён закрыт; расширение — решение владельца);
2. иначе — структурная классификация каждой записи (six-field с
   source+event_time → DECISION_STREAM/POSITION по kind-наборам;
   four-field → SIGNAL/RISK по уникальным kind'ам); смешанные наборы
   и four-field reset/reset_repeat-наборы (структурно совпадают у
   SIGNAL и RISK [ФАКТ журналов]) → AuditInputError (retryable).
Отказ all_records() (корректировка PHASE 2.1 №2 — отказ НЕ подменяется
пустым журналом):
- у РЕАЛЬНОГО журнала (имя класса в закрытом реестре, слой
  атрибутируем однозначно) → инцидент-запись ledger_reconciliation со
  статусом SOURCE_UNAVAILABLE ПОСЛЕ атрибуции (граница №1 §8):
  expected/actual/source_count = None, observed_count — РЕАЛЬНОЕ число
  записей слоя, уже отражённых в chain; никакого фиктивного доингеста,
  никакого ложного RECONCILED/MISMATCH_COUNT; count()/digest()
  источника не вызываются (процедура прервана на шаге доингеста);
- у неатрибутируемого источника → AuditInputError с нулём побочных
  эффектов (инцидент по закрытой форме честно не заполняется — layer
  неизвестен; «успех по умолчанию» отсутствует).
Некорректный результат all_records() (None вместо Sequence) →
AuditInputError — нарушение контрактной формы входа; None НЕ трактуется
как пустой журнал (fail-closed). Пустой журнал РЕАЛЬНОГО класса
(легальная пустая Sequence) → RECONCILED (0==0) — поведение
сохранено.

### 3.3. reconcile_digest_only (H.6 DecisionJournal; OD-10; §6.2)

* `source` — объект с публичными digest()/digest_for(rid)/count()/
  count_for(rid) (структурное подмножество §4; all_records НЕ требуется).
* `expected_digest` — ОБЯЗАТЕЛЬНЫЙ hex64, предоставленный владельцем;
  отсутствие/невалидность → AuditInputError (Ledger не выдумывает
  базлайн — AL-6).
* Отчёт: layer=None, source_id="DECISION_JOURNAL"; observed_count=None;
  source_count из count()/count_for(); MISMATCH_COUNT не применим.
* Статусы: RECONCILED / MISMATCH_DIGEST (+ ledger_digest_mismatch после
  ledger_reconciliation) / SOURCE_UNAVAILABLE.
* Идемпотентность — как у всех LEDGER-операций.

### 3.4. checkpoint (OD-11; HASH_CHAIN §8)

LEDGER-запись ledger_chain_checkpoint {audit_index, audit_digest} —
снимок ФАКТОВОЙ chain (записи ledger_chain_checkpoint исключены из
снимка — иначе повтор операции после restart/recover не мог бы быть
no-op'ом по Сценарию 3 IDEMPOTENCY §7.3). audit_index — ФАКТИЧЕСКИЙ
audit_index последней фактовой AuditRecord в ОБЩЕЙ chain, а НЕ
количество фактовых записей (между фактами могут находиться
предыдущие checkpoint-записи — корректировка PHASE 2.1 №1); −1 ТОЛЬКО
при пустой фактовой chain;
audit_digest — canonical digest фактовой последовательности identity-форм
журнала. Верификация снимка владельцем: genesis → chain до audit_index
(checkpoint-записи пропускаются) → сравнение audit_digest. Повтор при
неизменной фактовой chain → no-op; новые фактовые записи → новый
корректный факт с корректным фактическим индексом.

### 3.5. audit_summary (OD-13=B)

```python
{
  "audit_count": int,
  "by_layer": {layer: count},                      # ключи отсортированы
  "by_record_kind": {layer: {kind: count}},        # отсортированы
  "by_runtime_instance_id": {rid: count},          # отсортированы
  "count_without_instance": int,                   # runtime_instance_id=None
}
```
Никаких торговых вычислений (N-10); фиктивный ключ-заменитель не
вводится; position_accounting_summary отсутствует в v1.

## 4. AuditJournal (AL-2)

```python
journal = audit_ledger.AuditJournal()
journal.append(*, kind, runtime_instance_id, event_time, payload,
               processing_timestamp=None)   # внутренняя операция Ledger'а
journal.all_records() -> tuple          # tuple[Mapping]; append-only
journal.journal_for(rid) -> tuple
journal.count() / journal.count_for(rid) -> int
journal.digest() / journal.digest_for(rid) -> str   # P-ID-проекция payload
journal.verify_record(record) -> None   # несовпадение → AuditStateError
journal.verify_digest(expected, *, runtime_instance_id=None) -> None
journal.verify_continuity() -> None     # дыра → AuditStateError
journal.last_record() -> Mapping | None
journal.last_audit_sha256() / journal.chain_anchor() -> str | None
```
record_sha256 записи журнала = canonical_sha256({record_index, kind,
source="LEDGER", runtime_instance_id, event_time,
project_identity(payload)}). Нет публичных API update/delete/truncate.
RESET не очищает. recover() Ledger'а читает ТОЛЬКО этот протокол.

## 5. Контрактные объекты (frozen; as_dict())

* **RunIdentity** — 12 upstream-полей (AL-1 [ФАКТ run_registry.py]) +
  run_identity_sha256 (вычисляется конструктором; переданное значение
  верифицируется). Валидация паттернов как RunSpec.__post_init__
  (ID_PATTERN/SEMVER/hex64/data_source_id ≤128). `from_mapping()` —
  сборка из 13-полевой Mapping-формы с верификацией.
* **AuditOperationPolicy** — audit_policy_version (непустая строка);
  enabled_layers (v1 РОВНО {DECISION_STREAM, SIGNAL, RISK, POSITION,
  LEDGER}; канонический порядок AUDIT_LAYERS); verify_layer_record_
  sha256=True (False запрещён в v1); audit_config_sha256 (N-22,
  вычисляется/верифицируется). `from_mapping()`.
* **AuditRecord** — 14 полей DC-9 (закрытый состав); LEDGER-записи:
  record_sha256 РОВНО None; слой-записи: hex64; конструктор
  вычисляет/верифицирует audit_sha256 по P-ID. `from_mapping()` —
  валидирующая сборка для recover() (отказы → AuditStateError).
* **ReconciliationReport** — layer|source_id (РОВНО одно задано),
  runtime_instance_id, status (закрытый словарь), expected_digest/
  actual_digest (hex64|None; SOURCE_UNAVAILABLE → оба None),
  observed_count/source_count (int|None; digest-only → observed_count
  None), checked_at_audit_index (int ≥ −1).
* **ChainVerificationReport** — status ∈ {VERIFIED, BROKEN};
  broken_audit_index (int|None); reason_code ∈ CHAIN_VIOLATION_REASONS.
  VERIFIED → index/reason = None; BROKEN → оба заполнены.

## 6. LEDGER-записи (закрытые формы payload; AUDIT_RECORD_MODEL §6)

| kind | payload (закрытая форма) |
|---|---|
| ledger_reconciliation / ledger_digest_mismatch / ledger_completeness_violation | {layer\|source_id, runtime_instance_id, status, expected_digest, actual_digest, observed_count, source_count, checked_at_audit_index, ledger_operation_id} |
| ledger_integrity_violation | {reason_code, subject_layer, subject_record_sha256, recomputed_record_sha256, runtime_instance_id, detected_at_audit_index, ledger_operation_id} |
| ledger_chain_checkpoint | {audit_index, audit_digest, ledger_operation_id} |

op_scope (identity операции, §6.2) — закрытое подмножество без
evidence-полей (checked_at_audit_index / detected_at_audit_index).
record_sha256 LEDGER-записей = None (OD-3); дедуп-реестр слой-записей
LEDGER-ключей не содержит; ключ (LEDGER, None) структурно невозможен.

## 7. Ошибки (PUBLIC_API §7)

| Класс | Когда | Эффекты |
|---|---|---|
| AuditConfigError | дефект RunIdentity/политики; смена config при непустом журнале (OD-14) | ноль; журнал не пишется |
| AuditInputError (класс A, retryable) | неизвестный layer/kind; disabled-слой; EXECUTION в v1; observe("LEDGER"); нарушение формы записи; неатрибутируемый источник; невалидный expected_digest | НОЛЬ эффектов |
| AuditStateError (fail-closed) | UNRECOVERED-операции; дефект журнала/chain при recover(); чужой run_identity; конфликт дедупа; JOURNAL_DEFECT | состояние не меняется частично; до расследования владельцем |
| AuditEvaluationError (изолированный) | дефект record_sha256 слой-записи | инцидент ledger_integrity_violation записан; дефектная запись в chain НЕ попала; обработка независимых элементов продолжается |

## 8. Реализационные границы v1 (зафиксировано; см. IMPLEMENTATION_REPORT §3)

1. reconcile-инцидент невозможен ДО атрибуции слоя (закрытая форма
   отчёта не заполняется честно) → громкий AuditInputError;
   SOURCE_UNAVAILABLE инцидентится после атрибуции.
2. checked_at_audit_index = −1 — маркер пустой chain.
3. Снимок checkpoint — фактовой chain (без checkpoint-записей);
   audit_index снимка — ФАКТИЧЕСКИЙ audit_index последней фактовой
   записи в общей chain (корректировка PHASE 2.1 №1).
4. MISMATCH_COUNT несёт оба digest.
5. Digest-only SOURCE_UNAVAILABLE → expected/actual/source_count = None.
6. LEDGER-записи: processing_timestamp/event_time/event_id/stream_epoch
   = None.
7. verify_chain при UNRECOVERED → AuditStateError (§3.2); BROKEN-ветка
   легитимна на RECOVERED-состоянии (контролируемые тестовые источники
   протокола AuditJournal).
8. Привязка конфигурации __init__ применяется только к
   самосогласованной первой записи (повреждённая → recover с точной
   причиной).
