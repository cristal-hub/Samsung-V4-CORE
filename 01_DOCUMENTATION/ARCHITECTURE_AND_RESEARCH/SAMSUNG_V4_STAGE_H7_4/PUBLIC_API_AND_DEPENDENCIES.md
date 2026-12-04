# SAMSUNG V4 — STAGE H.7.4 (PHASE 1.3: NUMERICAL EXAMPLES & DOCUMENT CONSISTENCY CORRECTION)
# PUBLIC_API_AND_DEPENDENCIES — ПУБЛИЧНЫЙ API И ЗАВИСИМОСТИ AUDIT LEDGER

**Дата:** 2026-12-04. ARCHITECTURE ONLY / DOCUMENTATION ONLY / ZERO
CODE CHANGES.
**PHASE 1.2:** изменений сигнатур НЕТ; документ пересогласован с
корректировками PHASE 1.2 №1/№2 (граница правила P-ID и семантика
event_time — AUDIT_RECORD_MODEL §3.4; примеры §10 обновлены).
Корректировки PHASE 1.1 (№2 — v1-состав сводок: audit_summary()
единственная обязательная сводка OD-13=B, position_accounting_summary
в v1 ОТСУТСТВУЕТ — deferred scope; №3/№4 — reconcile_digest_only и
реестры идемпотентности в §3) сохранены.
**PHASE 1.3:** изменений сигнатур НЕТ; документ пересогласован с
исправленным числовым примером AUDIT_RECORD_MODEL §10 (position_id
по PD-1; run_identity — ПОЛНЫЙ объект AL-1, РОВНО состав §3
DATA_CONTRACTS_H7_4). Корректировки PHASE 1.1/1.2 сохранены.
**База:** текущий базлайн репозитория PHASE 1.3 —
`a470c5f09a501c7378cb253370fc7b9cc3a9390f` (main; = пакет PHASE 1.2
интегрирован владельцем). ПРЕДЫДУЩИЙ базлайн документации H7.4
PHASE 1.2 — `48a3da1eed4f80b19c947af133b391de6f53b076` (НЕ текущий
HEAD). ПРЕДЫДУЩИЙ базлайн документации H7.4 PHASE 1 —
`1af7d383c5fd1c0409d4e93ef463a38ee505ef94` (НЕ текущий HEAD).
Дерево КОДА идентично `9659dec…` — diff 9659dec..a470c5f0 содержит
ТОЛЬКО каталог SAMSUNG_V4_STAGE_H7_4/ (проверено git diff).
**Статус:** blueprint публичного API для будущего ТЗ РЕАЛИЗАЦИИ
H.7.4. Зеркало структуры PUBLIC_API_AND_DEPENDENCIES H.7.3.4.2
[ФАКТ документа] и конвенций принятых пакетов (keyword-only стиль,
frozen-объекты, закрытые словари, fail-closed). Реализация появится
в ТЗ реализации H.7.4 после приёмки архитектуры владельцем.

---

## 1. Структура пакета `audit_ledger/` [для ТЗ реализации]

```
audit_ledger/
    __init__.py      — публичные экспорты (единственная точка импорта;
                       mirror decision_stream/__init__.py [ФАКТ])
    ledger.py        — AuditLedger: observe()/reconcile()/recover()/
                       verify_chain()/checkpoint(), реестр дедупа,
                       chain-якорь
    journal.py       — AuditJournal (append-only, digest, verify_* —
                       зеркало PositionJournal [ФАКТ])
    model.py         — AuditRecord (сборка/валидация), RunIdentity,
                       ReconciliationReport, ChainVerificationReport,
                       canonical-хеши
    dictionaries.py  — закрытые словари (DATA_CONTRACTS §8)
    reconcile.py     — сверка digest слой-журналов (HASH_CHAIN §6)
    errors.py        — иерархия AuditError
    tests/           — только в ТЗ РЕАЛИЗАЦИИ (запрещено до него)
```

Имя пакета `audit_ledger/` — [ПРЕДЛОЖЕНИЕ upstream H6_2 ROADMAP
«Новые модули: пакет audit_ledger/»]; ратификация имени —
[ПРЕДЛОЖЕНИЕ OD-12] (N-2: имена пакетов — решения владельца).

## 2. Направления зависимостей (без циклов; N-11; S-12-зеркало)

```
audit_ledger/ ──импортирует──▶ Samsung_V4_STAGE_H2 (validators:
│                              canonical_sha256, immutability — [ФАКТ]
│                              прецедент всех downstream-пакетов)
audit_ledger/ ──НЕ импортирует──▶ decision_engine, runtime_orchestration,
│                                H.3 strategy_runtime, Stage A candidate
audit_ledger/ ──читает──▶ публичные записи/журналы/digest'ы слоёв,
│                         переданные glue (структурный протокол
│                         JournalDigestSource §4; РЕАЛЬНЫЕ типы
│                         РОВНО принятые [ФАКТ])
все upstream-пакеты ──НЕ импортируют──▶ audit_ledger (НИКОГДА)
virtual_execution/ (H.7.5) ──будущее──▶ запись слоя EXECUTION (через
                                        glue; Ledger не знает H.7.5)
```

Зависимость от decision_stream типизированными классами (DC-1…DC-4)
НЕ требуется в v1: ингест — слой-ЗАПИСИ журналов (Mappings из
all_records()), якоря извлекаются по закрытой per-kind таблице
[ФАКТ-полей]. Это делает v1 независимым от порядка приёмки H.7.2/H.7.3
(N-18 [ФАКТ]: «Audit Ledger v1 реализуем независимо и параллельно —
зависит только от журналов»).

## 3. Публичный API AuditLedger

```python
class AuditLedger:
    def __init__(self, *, run_identity: RunIdentity,
                 policy: AuditOperationPolicy,
                 journal: AuditJournal | None = None) -> None:
        """fail-closed: некорректная RunIdentity/политика →
        AuditConfigError; policy frozen; audit_config_sha256
        верифицируется. При непустом журнале стартует в статусе
        UNRECOVERED (PD-13-зеркало): до recover() операции записи
        недоступны. Пустой журнал — RECOVERED_EMPTY. run_identity
        журнала сверяется бит-в-бит (чужой прогон → AuditStateError)."""

    # --- восстановление (PD-13-зеркало) ------------------------------
    def recover(self) -> None:
        """Детерминированный replay СОБСТВЕННОГО AuditJournal:
        непрерывность record_index, верификация chain от genesis,
        пересборка реестра дедупа; дефект → AuditStateError
        (UNRECOVERED; fail-closed; RESET_AND_RECOVERY §3)."""

    # --- ингест (единственный канал записи chain) ---------------------
    def observe(self, layer: str, record: Mapping[str, Any], *,
                processing_timestamp: str | None = None) -> AuditRecord:
        """Наблюдение ОДНОЙ слой-записи (порядок — T-1 glue
        [DOWNSTREAM §2]). layer — ТОЛЬКО слой-источники
        {DECISION_STREAM, SIGNAL, RISK, POSITION}; layer="LEDGER"
        → AuditInputError (LEDGER-записи создаются ТОЛЬКО операциями
        Ledger'а — AL-TF-10; корректировка PHASE 1.1 №4). Валидация
        per-layer (AUDIT_RECORD_MODEL §4) → дедуп (layer,
        record_sha256 hex64; реестр §1.1 IDEMPOTENCY) → append chain.
        Повтор →
        no-op (None-возврат невозможен: возвращает AuditRecord новой
        записи или РОВНО ту же ранее записанную AuditRecord —
        детерминированный ответ, без второй записи)."""

    def observe_many(self, layer: str, records: Sequence[Mapping], *,
                     processing_timestamp: str | None = None) -> tuple:
        """Пакетное наблюдение (типично: all_records() слоя);
         идемпотентно; порядок сохраняется."""

    # --- сверка (N-10; DC-9 [ФАКТ]) ------------------------------------
    def reconcile(self, source, *, runtime_instance_id: str | None = None
                  ) -> ReconciliationReport:
        """Сверка слой-журнала с chain (доингест хвоста → полнота →
        digest; HASH_CHAIN §6.1). source — объект публичного
        журнального протокола §4. Итог — ReconciliationReport +
        LEDGER-записи (факт/инциденты — с идемпотентностью §1.2
        IDEMPOTENCY, OD-15). НИКАКОЙ авто-коррекции."""

    def reconcile_digest_only(self, source, *,
                              expected_digest: str,
                              runtime_instance_id: str | None = None
                              ) -> ReconciliationReport:
        """Digest-only сверка ВНЕШНЕГО источника без per-record
        identity (H.6 DecisionJournal [ФАКТ]; OD-10). Отчёт:
        layer=None, source_id="DECISION_JOURNAL" (DIGEST_ONLY_SOURCES);
        scope — digest()/digest_for(runtime_instance_id) источника;
        source_count из count()/count_for() [ФАКТ]; MISMATCH_COUNT
        не применим (нет входного счётчика — не выдумывается).
        Контракт результата — HASH_CHAIN §6.2. Идемпотентность —
        §1.2 IDEMPOTENCY (OD-15)."""

    # --- чтение chain ---------------------------------------------------
    def audit_records(self) -> tuple: ...
    def audit_for(self, runtime_instance_id: str) -> tuple: ...
    def audit_count(self) -> int: ...
    def audit_count_for(self, runtime_instance_id: str) -> int: ...
    def audit_digest(self) -> str:
        """canonical digest всей chain (mirror journal.digest())."""
    def audit_digest_for(self, runtime_instance_id: str) -> str: ...
    def last_audit_sha256(self) -> str:
        """Текущий якорь chain (genesis при пустой chain)."""

    # --- сводки (N-10; OD-13=B — единственная обязательная сводка v1) ---
    def audit_summary(self) -> Mapping:
        """Детерминированная READ-ONLY сводка по СОБСТВЕННОЙ chain:
        {audit_count, by_layer: {layer: count},
         by_record_kind: {layer: {kind: count}},
         by_runtime_instance_id: {rid: count},
         count_without_instance: int}.
        Никаких торговых вычислений (N-10); отсутствующее значение не
        подменяется (None-семантика: безынстансные записи — в
        count_without_instance, фиктивный ключ-заменитель НЕ вводится).
        position_accounting_summary в v1 ОТСУТСТВУЕТ (deferred scope —
        DOWNSTREAM §3, OD-13=B; корректировка PHASE 1.1 №2)."""

    # --- целостность ------------------------------------------------------
    def verify_chain(self) -> ChainVerificationReport:
        """Полная проверка chain (HASH_CHAIN §4); BROKEN — тоже
        возвращает отчёт + LEDGER-инцидент (не «тихо»)."""

    def checkpoint(self) -> AuditRecord:
        """LEDGER-запись ledger_chain_checkpoint {audit_index,
        audit_digest} (OD-11)."""

    def observed_count(self, layer: str) -> int: ...
    def observed_count_for(self, layer: str,
                           runtime_instance_id: str) -> int: ...

    @property
    def journal(self) -> AuditJournal: ...
    @property
    def config_sha256(self) -> str: ...
    @property
    def recovery_status(self) -> str:
        """UNRECOVERED | RECOVERED_EMPTY | RECOVERED
        (RESET_AND_RECOVERY §3.2)."""
```

## 4. Структурный протокол JournalDigestSource (тип источника сверки)

Ledger v1 НЕ импортирует классы слоёв; источник сверки — объект,
предоставляющий ДОКУМЕНТИРОВАННЫЕ публичные методы принятых журналов
[ФАКТ — РОВНО этот набор существует у всех четырёх журналов]:

```python
class JournalDigestSource(Protocol):   # структурный контракт; не класс-наследник
    def all_records(self) -> tuple: ...      # tuple[Mapping, ...]
    def count(self) -> int: ...
    def count_for(self, runtime_instance_id: str) -> int: ...
    def digest(self) -> str: ...
    def digest_for(self, runtime_instance_id: str) -> str: ...
```

Правила: glue передаёт РЕАЛЬНЫЕ журналы принятых пакетов (ReaderJournal/
SignalJournal/RiskJournal/PositionJournal); Ledger вызывает ТОЛЬКО
перечисленные методы (S-12: приватные поля/методы запрещены);
SOURCE_UNAVAILABLE — любой отказ вызова (fail-closed инцидент). Для
POSITION дополнительно используются record-поля записи слоя
(record_index/kind/source/runtime_instance_id/event_time/payload/
record_sha256) — они входят в Mapping из all_records() [ФАКТ].

**Digest-only источник (H.6 DecisionJournal):** для
reconcile_digest_only источник обязан предоставлять ЛИШЬ публичные
методы, РЕАЛЬНО существующие у DecisionJournal [ФАКТ
decision_journal.py]: digest() / digest_for(runtime_instance_id) /
count() / count_for(runtime_instance_id) (структурное подмножество
§4; все_records() НЕ требуется — записи не ингестируются). Требовать
от H.6 новых публичных методов запрещено (AL-4/AL-5; корректировка
PHASE 1.1 №3); недоступность метода → SOURCE_UNAVAILABLE (fail-closed
инцидент, не «успех по умолчанию»).

## 5. Ограничения зависимостей

### 5.1. Разрешённые импорты ядра

stdlib (dataclasses, typing, hashlib-обёртки через H.2 validators
[ФАКТ]) + публичные API H.2 validators (canonical_sha256,
immutability). Никаких сторонних библиотек, I/O, времени, случайности,
потоков в ядре (N-20; AST-гейт реализации).

### 5.2. Запрещённые (AST-гейт будущей реализации; ROADMAP группа G)

Импорты decision_engine, runtime_orchestration, H.3 strategy_runtime,
Stage A candidate, signal_interpretation/risk_gate/decision_stream/
virtual_position КЛАССОВ в ядре (интерфейс — структурный протокол §4);
сетевые/брокерские библиотеки; файловая система; datetime.now/time.*
в identity-путях; order-like объекты; ЗАПИСЬ в слой-журналы
(Ledger — READ ONLY к слоям); конструирование объектов DC-1…DC-8;
конструирование RiskContext (PD-16-зеркало).

### 5.3. Кто что вызывает (фиксация границ)

| Вопрос | Ответ |
|---|---|
| кто вызывает Ledger | glue/оркестрация владельца (единственный вызывающий контур — прецедент INTEGRATION_DOCKING_CONTRACT §1 H.7.3 [ФАКТ]) |
| когда observe | glue: после КАЖДОГО обработанного элемента/записи слоя (T-1 порядок); NO_SIGNAL/ERROR_SIGNAL/диагностики слоёв — тоже наблюдаются (они — записи слоёв) |
| когда reconcile | владелец: периодически/по требованию (DC-9 [ФАКТ]; OD-8); Ledger сам не планирует |
| кто доставляет журнал сверки | glue: передаёт РЕАЛЬНЫЙ журнал слоя (JournalDigestSource §4) |
| кто обрабатывает RESET | слои — по своим контрактам; Ledger — только аудирует RESET-записи (§1 RESET_AND_RECOVERY) |
| кто реагирует на инциденты | владелец (эскалация NQ-7-зеркало); Ledger только фиксирует |
| какие ошибки retryable | AuditInputError (повтор после исправления входа); SOURCE_UNAVAILABLE (повтор после восстановления источника) |
| какие требуют остановки | AuditStateError (fail-closed; chain/состояние подозрительны) — владелец |

## 6. Объекты контрактов

`AuditRecord` (frozen; AUDIT_RECORD_MODEL §2), `RunIdentity` (frozen;
DATA_CONTRACTS §3), `AuditJournal`-записи (AL-2), `ReconciliationReport`
(AL-3), `ChainVerificationReport` (AL-4), `AuditOperationPolicy` (AL-5)
— frozen, валидация при конструировании, as_dict(), canonical
identity-хеши [ФАКТ-прецеденты].

## 7. Иерархия ошибок (зеркало P-23; S-8)

```
AuditError(Exception)
 ├─ AuditConfigError        — конфигурация/RunIdentity: неполнота,
 │                            невалидные значения, смена config_sha256
 │                            при непустом журнале
 ├─ AuditInputError         — структурно некорректный вход (класс A):
 │                            неизвестный layer/kind, disabled-слой,
 │                            EXECUTION в v1, нарушение формы записи
 │                            слоя; НОЛЬ побочных эффектов
 ├─ AuditStateError         — протокол/состояние: UNRECOVERED-операции;
 │                            разрыв сцепки chain; чужой run_identity;
 │                            конфликт дедуп-ключа (fail-closed)
 └─ AuditEvaluationError    — изолированный дефект СБОРКИ одной
                              audit-записи (audit-only LEDGER-инцидент;
                              обработка независимых элементов
                              продолжается)
```

Retryable vs fail-closed: **retryable** — класс A (AuditInputError),
SOURCE_UNAVAILABLE; **fail-closed** — AuditStateError (до
расследования владельцем); **изолированные** — AuditEvaluationError.

## 8. Bootstrap-паттерн

Конфигурация glue: RunIdentity + AuditOperationPolicy → конструктор
(валидация; audit_config_sha256; RECOVERED_EMPTY при пустом журнале /
UNRECOVERED при непустом) → при необходимости recover() → только
после этого observe/reconcile/checkpoint легальны. Зеркало bootstrap
VPM/Risk Gate [ФАКТ PUBLIC_API H.7.3 §6.4].

## 9. Согласованность сигнатур

Сигнатуры §3 согласованы с: AUDIT_RECORD_MODEL §2–§10 (поля/таблицы/
ledger_operation_id/примеры P-ID);
HASH_CHAIN_AND_INTEGRITY §2–§8 (genesis/сцепка/верификация/сверка,
в т.ч. контракт digest-only §6.2);
IDEMPOTENCY_AND_REPLAY §1–§7 (реестры §1.1/§1.2/правила observe/
сценарии);
RESET_AND_RECOVERY §3 (статусы); DATA_CONTRACTS §1–§8 (контракты/
словари, вкл. DIGEST_ONLY_SOURCES).
Полная таблица сверки — ARCHITECTURE_REVIEW_REPORT §1–§6.
