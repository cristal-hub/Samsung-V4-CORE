# SAMSUNG V4 — STAGE H.7.3.1
# PUBLIC_API_AND_DEPENDENCIES — ПУБЛИЧНЫЙ API И ЗАВИСИМОСТИ

**Дата:** 2026-12-02 (редакция H.7.3.1 — Architecture Decision
Resolution & Consistency Finalization; DOCUMENTATION ONLY).
**База:** `1237f7e62176250809e82dee9fe887dfb92bdfdd`.
**Статус:** API реализует РЕШЁННЫЕ решения владельца PD-1…PD-20
(протокол — `H7_3_1_OWNER_DECISIONS.md`); реализация появится в ТЗ
реализации H.7.3 после приёмки архитектуры H.7.3.1. Зеркало
структуры PUBLIC_API H.7.2.3. Протокол порядка —
`EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md`; ценовой контракт —
`EXECUTION_PRICE_PROVENANCE_CONTRACT.md`.

---

## 1. Структура пакета `virtual_position/` [для ТЗ реализации]

```
virtual_position/
    __init__.py      — публичные экспорты (единственная точка импорта;
                       mirror decision_stream/__init__.py [ФАКТ])
    manager.py       — VirtualPositionManager: apply()/advance()/
                       confirm_transition_applied()/on_reset()/recover(),
                       два реестра, watermark'ы, views
    state_machine.py — PositionStateMachine: переходы slot/вхождения
    policy.py        — PositionOperationPolicy (+units/precision/
                       fees/period-блоки PD-3/4/7/8/12/14)
    pricing.py       — ExecutionPrice, ReferencePrice, MarketDataView
                       (валидация + identity-хеши)
    model.py         — VirtualPosition, PositionTransition, Views,
                       словари, canonical-хеши
    journal.py       — PositionJournal (append-only, digest)
    views.py         — сборка PortfolioView/PositionView
    errors.py        — иерархия PositionError
    tests/           — только в ТЗ РЕАЛИЗАЦИИ (запрещено до него)
```

## 2. Направления зависимостей (без циклов; S-12)

```
virtual_position/ ──импортирует──▶ signal_interpretation (DC-5 [ПРИНЯТО])
                   ──импортирует──▶ risk_gate (публичный RiskVerdict DC-6)
                   ──импортирует──▶ decision_stream (публичный ResetNotice)
virtual_position/ ──НЕ импортирует──▶ decision_engine (родословная — хеши;
                                      N-11-аналог)
                   ──НЕ импортирует──▶ runtime_orchestration, H.3
                                      strategy_runtime (данные — только
                                      через glue-объекты VP-1/VP-5/VP-6;
                                      запрет N-8 [ФАКТ])
все upstream-пакеты ──НЕ импортируют──▶ virtual_position (НИКОГДА;
                                      AST-гейт — прецеденты групп F/J)
audit_ledger/ (H.7.4) ──читает──▶ публичные записи/журнал/digest VPM
virtual_execution/ (H.7.5) ──шов──▶ future fill→transition (§4 DOWNSTREAM)
```

До реализации `risk_gate/` (пакета ещё нет [ФАКТ состава репозитория])
реализация H.7.3 не стартует (ROADMAP §1). Только публичные API;
приватные поля запрещены (§13/§16 ТЗ-прецедентов).

## 3. Публичный API VirtualPositionManager [PD-6/PD-13/PD-17/PD-20]

```python
class VirtualPositionManager:
    def __init__(self, *, policy: PositionOperationPolicy,
                 journal: PositionJournal | None = None) -> None:
        """fail-closed: неполная/некорректная политика →
        PositionConfigError (Q-1-прецедент [ФАКТ]); policy frozen,
        position_config_sha256 вычисляется и верифицируется.
        При переданном непустом журнале стартует в статусе
        UNRECOVERED (PD-13): до recover() операции недоступны."""

    # --- протокол порядка (PD-20; обязателен для glue) -----------
    def advance(self, runtime_instance_id: str, stream_epoch: int,
                state_version: int) -> None:
        """Подтверждение обработки события БЕЗ позиционных действий.
        Инвариант сплошного префикса: state_version ==
        confirmed+1 (той же эпохи) → confirmed_watermark += 1;
        повтор == confirmed → no-op (dedup подтверждений);
        пропуск/отставание/чужая эпоха → PositionStateError
        (GAP_DETECTED / OUT_OF_ORDER / EPOCH_MISMATCH) +
        журнальная protocol_violation; слой экземпляра
        приостанавливается до RESET (P-24)."""

    def confirm_transition_applied(self, runtime_instance_id: str,
                                   stream_epoch: int,
                                   state_version_after: int) -> None:
        """Шаг 8 протокола: фиксирует полную обработку события сигнала
        (переход применён ИЛИ диагностический исход зафиксирован) —
        продвигает confirmed_watermark до state_version_after сигнала.
        applied_watermark продвигается самим apply() только после
        успешного state-changing перехода (инвариант applied ≤
        confirmed проверяется)."""

    # --- основная операция ----------------------------------------
    def apply(self, signal: SignalRecord, verdict: RiskVerdict,
              execution_price: ExecutionPrice | None, *,
              view: MarketDataView | None = None,
              processing_timestamp: str | None = None
              ) -> PositionTransition:
        """Применение разрешённого кандидата (стражи 0–9 —
        POSITION_LIFECYCLE §3; все проверки ДО мутаций — PD-17).
        Требования: verdict.allowed=True (иначе PositionStateError —
        протокол DC-7 [ФАКТ]); signal_kind ∈ {ENTRY_SIGNAL,
        EXIT_SIGNAL}; связка пары; подтверждённый префикс (иначе
        PREFIX_NOT_CONFIRMED — PD-20); decision_sha256 не в
        state-registry (иначе PositionStateError); execution_price —
        ОБЯЗАТЕЛЕН для OPENED/CLOSED (PD-6: его отсутствие/
        невалидность → диагностический EXECUTION_PRICE_REJECTED,
        повтор допустим); direction/qty из политики (отсутствие →
        POSITION_DATA_UNAVAILABLE). Возврат — frozen
        PositionTransition (state-changing ИЛИ диагностический);
        диагностические повторы управляются diag dedup (PD-17)."""

    # --- RESET ------------------------------------------------------
    def on_reset(self, notice: ResetNotice, *,
                 processing_timestamp: str | None = None
                 ) -> PositionTransition | None:
        """DC-2 (а)(б)(в): очистка мутабельного состояния + оба
        watermark'а → (epoch_after, 0); при OPEN — RESET_CLEARING
        (PD-11: без цены/комиссии/PnL; pnl_unresolved=True; pre-reset
        снимок в payload); журнал сохраняется; повтор (rid,
        epoch_after) → no-op+observation; устаревший →
        PositionStateError. Возврат: RESET_CLEARING-переход | None."""

    # --- восстановление (PD-13) -------------------------------------
    def recover(self) -> None:
        """Детерминированный replay журнала (record_index-порядок;
        перепроверка хешей/инвариантов; восстановление slot-состояний,
        агрегатов, ОБОИХ watermark'ов, двух реестров). Успех →
        позиция manager RECOVERED + запись position_recovery_completed
        (digest-якорь); дефект журнала → PositionStateError (статус
        остаётся UNRECOVERED; fail-closed)."""

    # --- чтение состояния -------------------------------------------
    def is_applied(self, rid: str, decision_sha256: str) -> bool: ...
    def transition_for(self, rid: str,
                       decision_sha256: str) -> PositionTransition | None: ...
    def epoch_floor(self, rid: str) -> int | None: ...
    def confirmed_watermark(self, rid: str) -> tuple[int, int] | None: ...
    def applied_watermark(self, rid: str) -> tuple[int, int] | None: ...
    def position_view(self, rid: str) -> PositionView | None: ...
    def portfolio_view(self, rid: str, *,
                       mark: ReferencePrice | None = None,
                       ) -> PortfolioView:
        """Read-only снимок для адаптера RiskContext (PD-16).
        mark-зависимые поля — только от валидной ReferencePrice
        (якоря проверяются); иначе None + completeness-причина
        (PD-9/PD-10/PD-15). VPM НЕ строит RiskContext."""

    def state_snapshot(self) -> Mapping[str, Any]:
        """Детерминированный JSON-снимок (реестры, watermark'ы,
        slot-состояния, статус восстановления) — прецедент
        state_snapshot H.7.0/H.7.1 [ФАКТ]."""

    @property
    def journal(self) -> PositionJournal: ...
    @property
    def config_sha256(self) -> str: ...
    @property
    def recovery_status(self) -> str:
        """UNRECOVERED | RECOVERED_EMPTY | RECOVERED (PD-13)."""
```

Замечания: keyword-only стиль — прецеденты `risk_gate.check(signal,
context, *, processing_timestamp)` [архитектура H.7.2.3] и
`reader.consume(*, ...)` [ФАКТ H.7.0]; `execution_price` —
позиционный обязательный контекст с None-допуском для будущих
неценовых операций (v1: OPENED/CLOSED требуют не-None; передача
None для них → EXECUTION_PRICE_REJECTED/PRICE_UNAVAILABLE —
диагностика, не исключение, чтобы retry после получения цены был
возможен); никакой перегрузки режимов (DIRECT единственный; FILL —
H.7.5).

## 4. Объекты контрактов

`VirtualPosition`, `PositionTransition`, `ExecutionPrice`,
`ReferencePrice`, `MarketDataView`, `PositionOperationPolicy`,
`PositionView`, `PortfolioView` + закрытые словари
(DATA_CONTRACTS §9) — frozen dataclass с валидацией при
конструировании, as_dict(), canonical identity-хеши (прецеденты
DC-5/RiskProfile [ФАКТ]).

## 5. Иерархия ошибок (зеркало P-23; S-8)

```
PositionError(Exception)
 ├─ PositionConfigError        — политика: неполнота (включая
 │                               отсутствие обязательных fees-
 │                               сумм — PD-8, units — PD-12),
 │                               невалидные значения, смена
 │                               policy_sha256 при непустом реестре
 ├─ PositionInputError         — структурная некорректность входа
 │                               (класс A-аналог): типы/поля,
 │                               self-hash, RESET неизвестного rid;
 │                               НОЛЬ побочных эффектов
 ├─ PositionStateError         — протокол/состояние: allowed=False;
 │                               невязка пары; повтор state-changing
 │                               (PD-17); чужая/старая эпоха;
 │                               PREFIX_NOT_CONFIRMED / GAP_DETECTED
 │                               / OUT_OF_ORDER / EPOCH_MISMATCH /
 │                               WATERMARK_INCONSISTENT (PD-20);
 │                               UNRECOVERED-операции (PD-13);
 │                               устаревший RESET; приостанавливает
 │                               слой экземпляра до ResetNotice
 │                               (P-24-прецедент)
 └─ PositionEvaluationError    — дефект сборки одного элемента
                                 (инварианты перехода); audit-only;
                                 обработка продолжается; маскирование
                                 запрещено (прецедент коррекций
                                 H.6.1.x [ПРИНЯТО])
```

Retryable vs fail-closed (задание §4.6): **retryable** —
диагностические исходы apply (EXECUTION_PRICE_REJECTED /
POSITION_DATA_UNAVAILABLE / UNSUPPORTED_OPERATION / *_IGNORED):
состояние не менялось, повтор после исправления данных допустим
(diag dedup разрешает новый вид исхода); **fail-closed (до RESET)** —
PositionStateError: экземпляр приостановлен на слое; **fail-closed
(до recover)** — UNRECOVERED-отказы; **изолированные** —
PositionEvaluationError (один элемент, обработка продолжается).

## 6. Ограничения зависимостей

### 6.1. Разрешённые импорты

stdlib (dataclasses, typing, math, functools, hashlib [ФАКТ-прецеденты])
+ публичные API signal_interpretation/, risk_gate/, decision_stream/.
Никаких сторонних библиотек, I/O, времени, случайности, потоков в
ядре [ФАКТ конвенций/AST-гейты].

### 6.2. Запрещённые (AST-гейт будущей реализации; ROADMAP группа F)

Импорты decision_engine, runtime_orchestration, H.3 strategy_runtime,
Stage A candidate; сетевые/брокерские библиотеки; файловая система;
datetime.now/time.* в identity-путях; order-like объекты; любые
механизмы из FORBIDDEN_PRICE_FALLBACKS / FORBIDDEN_QUANTITY_SOURCES
(PD-6/PD-4); RiskContext-конструирование (PD-16); запись DC-9.

### 6.3. Кто что вызывает (задание §4.6 — фиксация)

| Вопрос | Ответ |
|---|---|
| кто вызывает VPM | glue/оркестрация владельца (единственный вызывающий контур) |
| когда вызывается Risk Gate | glue: ПОСЛЕ build_context и ДО apply (шаги 4–6 протокола PD-20) |
| кто формирует RiskContext | внешний glue-адаптер (PD-16) из PortfolioView + ReferencePrice |
| когда применяется переход | glue: apply() только после RiskVerdict с allowed=True (шаг 6) |
| кто предоставляет execution price | доверенный orchestration/execution-price provider (glue-контур; PD-6) |
| кто управляет event ordering | glue: advance()/confirm_transition_applied() по протоколу PD-20 |
| кто обрабатывает RESET | glue доставляет ResetNotice → VPM.on_reset() |
| какие ошибки retryable | диагностические исходы apply (§5) |
| какие требуют остановки | PositionStateError (до RESET), UNRECOVERED (до recover) |

### 6.4. Bootstrap-паттерн

Конфигурация glue: PositionOperationPolicy (данные владельца) →
конструктор (валидация, position_config_sha256, статус RECOVERED_EMPTY
при пустом журнале / UNRECOVERED при непустом) → при необходимости
recover() → только после этого apply/advance легальны. Зеркало
bootstrap Risk Gate H.7.2.3 (профиль до check).
