# SAMSUNG V4 — STAGE H.7.3.4.2
# PUBLIC_API_AND_DEPENDENCIES — ПУБЛИЧНЫЙ API И ЗАВИСИМОСТИ

**Дата:** 2026-12-03 (редакция H.7.3.4.2 — Final Targeted Documentation
Correction & Delivery Recovery: завершение H.7.3.4.1; DOCUMENTATION
ONLY / ZERO CODE CHANGES).
**База:** `d9aa32e4032a00f2758e1b4c3b320b1cbf757d0b` (фактический HEAD;
= интегрированная поставка H.7.3.4.1). Исходная архитектурная база
H.7.3.4: `0d31d474607f50c91c62e84302e3dee17f7d37d0`. Предыдущая версия
H.7.3.3: `b8d7314d3ba01ba9b75c13edab6058009bc73b7f`.
**Статус:** API реализует РЕШЁННЫЕ решения владельца PD-1…PD-20 с
коррекциями H.7.3.3/H.7.3.4/H.7.3.4.1 (CORRECTION-1 H.7.3.3: якорь
A = ResetNotice.state_version_after, первое событие эпохи == A+2 —
ТОЛЬКО сценарий A; CORRECTION-2 H.7.3.3: единый advance-first порядок;
CORRECTION-3 H.7.3.3: fees_paid_total; H.7.3.4: RECOVERY_CONSISTENCY
gate, сценарии A/B, R1…R16; H.7.3.4.1: lifecycle-цепочка
restore → INITIALIZED → explicit start() → ACTIVE — restore НЕ
активирует экземпляр). Реализация появится в ТЗ реализации H.7.3
после приёмки. Зеркало структуры PUBLIC_API H.7.2.3. Протокол порядка
— `EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md`; ценовой контракт —
`EXECUTION_PRICE_PROVENANCE_CONTRACT.md`; трассировка
snapshot/restore — `H7_3_4_RESET_SNAPSHOT_RESTORE_TRACE.md`.

---

## 1. Структура пакета `virtual_position/` [для ТЗ реализации]

```
virtual_position/
    __init__.py      — публичные экспорты (единственная точка импорта;
                       mirror decision_stream/__init__.py [ФАКТ])
    manager.py       — VirtualPositionManager: apply()/advance()/
                       on_reset()/recover(), два реестра, watermark'и
                       + reset_version_anchor, views
    state_machine.py — PositionStateMachine: переходы slot/вхождения
    policy.py        — PositionOperationPolicy (+units/precision/
                       fees/period-блоки)
    pricing.py       — ExecutionPrice, ReferencePrice, MarketDataView
                       (валидация + identity-хеши + price_source_policy)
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
virtual_position/ ──НЕ импортирует──▶ decision_engine (родословная — хеши)
                   ──НЕ импортирует──▶ runtime_orchestration, H.3
                                      strategy_runtime (данные — только
                                      через glue-объекты VP-1/VP-5/VP-6)
все upstream-пакеты ──НЕ импортируют──▶ virtual_position (НИКОГДА)
audit_ledger/ (H.7.4) ──читает──▶ публичные записи/журнал/digest VPM
virtual_execution/ (H.7.5) ──шов──▶ future fill→transition
```

До реализации `risk_gate/` реализация H.7.3 не стартует (ROADMAP §1).
Только публичные API; приватные поля запрещены.

## 3. Публичный API VirtualPositionManager [H.7.3.2]

```python
class VirtualPositionManager:
    def __init__(self, *, policy: PositionOperationPolicy,
                 journal: PositionJournal | None = None) -> None:
        """fail-closed: неполная/некорректная политика →
        PositionConfigError (вкл. отсутствие обязательных fees-сумм —
        PD-8); policy frozen; position_config_sha256 верифицируется.
        При непустом журнале стартует в статусе UNRECOVERED (PD-13):
        до recover() операции недоступны. Пустой журнал — статус
        RECOVERED_EMPTY."""

    # --- протокол порядка (PD-20; advance-only; Блокеры №1/№2) -----
    def advance(self, runtime_instance_id: str, stream_epoch: int,
                state_version: int) -> None:
        """Подтверждение обработки обычного события конвейером (БЕЗ
        позиционных действий) — ЕДИНСТВЕННЫЙ канал подтверждения
        (CORRECTION-2). Правила (протокол §1/§5):
        - ПЕРВОЕ событие после RESET (сценарий A — обычный RESET без
          snapshot-восстановления; статус эпохи "OPEN"): v ==
          reset_version_anchor + 2 РОВНО, где anchor =
          ResetNotice.state_version_after (доказано: сброс потребил A,
          обязательный initialize — A+1, эпоха сохранена;
          H7_3_3_RESET_VERSION_TRACE §5.1);
        - последующие: v == confirmed+1;
        - СЦЕНАРИЙ B (после snapshot/restore, эпоха уже имеет
          подтверждения): v == confirmed + 1 от ВОССТАНОВЛЕННОГО
          watermark (K+1 при восстановленном K) — НЕ A+2; возобновление
          доставки — только после ЯВНОЙ активации H3 (restore оставляет
          INITIALIZED — явный start()/activate() → подтверждённый
          ACTIVE) И успешного RECOVERY_CONSISTENCY gate
          (результат RECOVERY_CONSISTENCY_PASSED;
          H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL §2/§4);
        - ПЕРВАЯ эпоха (bootstrap, сброса не было): first-observation
          с нижней границей v ≥ 2 (точное значение зависит от
          bootstrap владельца — задокументированная зависимость);
        - v ≤ confirmed (та же эпоха) → ИДЕМПОТЕНТНЫЙ no-op (повторная
          доставка; без журнальной записи);
        - v > confirmed+1 (или v ≠ A+2 на открытии) → PositionStateError
          (GAP_DETECTED) + protocol_violation; слой экземпляра
          приостанавливается до RESET (P-24);
        - чужая эпоха → PositionStateError (EPOCH_MISMATCH);
        - BASELINE_UNRESOLVED-статус → PositionStateError."""

    # --- основная операция ----------------------------------------
    def apply(self, signal: SignalRecord, verdict: RiskVerdict,
              execution_price: ExecutionPrice | None, *,
              view: MarketDataView | None = None,
              processing_timestamp: str | None = None
              ) -> PositionTransition:
        """Применение разрешённого кандидата (стражи 0–9 —
        POSITION_LIFECYCLE §3; все проверки ДО мутаций — PD-17).
        Требования: verdict.allowed=True (иначе StateError —
        протокол DC-7 [ФАКТ]); связка пары; подтверждение события:
        confirmed == (signal.stream_epoch, signal.state_version_after)
        РОВНО (событие подтверждено advance'ем ДО контекста —
        канонический шаг 3; CORRECTION-2; иначе PREFIX_NOT_CONFIRMED);
        decision_sha256 не в state-registry; execution_price —
        ОБЯЗАТЕЛЕН для OPENED/CLOSED (PD-6): валидация ТОЛЬКО по
        якорям сигнала (эпоха, decision-связь, state_version ≥
        signal.state_version_after, price_source_policy-
        согласованность — БЕЗ watermark-зависимости, CORRECTION-2);
        отсутствие/невалидность → диагностический
        EXECUTION_PRICE_REJECTED (retry допустим). Успешный
        state-changing переход продвигает applied_watermark →
        (signal.stream_epoch, signal.state_version_after) РОВНО
        ОДИН РАЗ, внутри apply; диагностические исходы applied НЕ
        двигают (CORRECTION-2). OPENED: fees_amount = entry_fee
        (accrued_entry_fee := entry_fee; fees_paid_total := entry_fee;
        realized = None). CLOSED: fees_amount = exit_fee;
        fees_paid_total += exit_fee (== entry+exit, сохраняет обе);
        realized_pnl_delta = gross − fees_paid_total; accrued → 0
        (CORRECTION-3). Возврат — frozen PositionTransition."""

    # --- RESET ------------------------------------------------------
    def on_reset(self, notice: ResetNotice, *,
                 processing_timestamp: str | None = None
                 ) -> PositionTransition | None:
        """DC-2 (а)(б)(в): валидация эпохи (смежность +1; устаревший
        → StateError; повтор → no-op+observation); якорь новой эпохи:
        reset_version_anchor = notice.state_version_after (None →
        BASELINE_UNRESOLVED — fail-closed; CORRECTION-1: якорь — ВЕРСИЯ
        САМОГО СБРОСА; первое обычное событие эпохи == A+2 ТОЛЬКО в
        сценарии A (обычный RESET), т.к. обязательный initialize()
        потребляет A+1 — доказано H7_3_3_RESET_VERSION_TRACE;
        сценарий B — K+1 от восстановленного watermark,
        H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL); confirmed := "OPEN" (обычных
        подтверждений ещё нет); applied → None; при OPEN —
        RESET_CLEARING (PD-11: без цены/комиссии/PnL;
        pnl_unresolved=True; pre-reset снимок с accrued_entry_fee и
        fees_paid_total — сохранены); журнал сохраняется. Возврат:
        RESET_CLEARING-переход | None."""

    # --- восстановление (PD-13) -------------------------------------
    def recover(self) -> None:
        """Детерминированный replay журнала: state-changing переходы
        (перепроверка хешей/инвариантов; БЕЗ повторного применения
        подтверждённых OPENED/CLOSED/RESET_CLEARING — state-registry),
        диагностические записи, ОБА watermark'а И reset_version_anchor
        каждой эпохи (якорь A = ResetNotice.state_version_after;
        CORRECTION-1; из on_reset-записей — протокол §1.3.6); оба
        watermark восстанавливаются НЕЗАВИСИМО (приравнивание
        applied←confirmed запрещено). Успех → RECOVERED +
        position_recovery_completed; ВОССТАНОВЛЕНИЕ ТОЛЬКО ИЗ
        СОБСТВЕННОГО PositionJournal — H3 snapshot не является
        источником или доказательством восстановления VPM (протокол
        H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL §6). RECOVERED ≠
        RECOVERY_CONSISTENCY_PASSED: восстановление VPM не даёт права
        на обработку. Возобновление доставки событий — только после
        (i) ЯВНОЙ активации H3: restore_snapshot() оставляет
        INITIALIZED — требуется явный start()/activate()
        (INITIALIZED→ACTIVE; lifecycle.py:13/35-46;
        lifecycle_controller.py:79-104) и подтверждения статуса
        ACTIVE; (ii) успешного RECOVERY_CONSISTENCY gate — результат
        RECOVERY_CONSISTENCY_PASSED (C-1…C-10: identity 8 полей; epoch;
        H3 restored state_version == confirmed РОВНО; протокол §2);
        несоответствие или недоступность данных →
        RECOVERY_CONSISTENCY_UNPROVEN (fail-closed).
        Дефект → PositionStateError (UNRECOVERED; fail-closed)."""

    # --- чтение состояния -------------------------------------------
    def is_applied(self, rid: str, decision_sha256: str) -> bool: ...
    def transition_for(self, rid: str,
                       decision_sha256: str) -> PositionTransition | None: ...
    def epoch_floor(self, rid: str) -> int | None: ...
    def reset_version_anchor(self, rid: str) -> int | None: ...
    def confirmed_watermark(self, rid: str) -> tuple[int, int] | None: ...
    def applied_watermark(self, rid: str) -> tuple[int, int] | None: ...
    def position_view(self, rid: str) -> PositionView | None: ...
    def portfolio_view(self, rid: str, *,
                       mark: ReferencePrice | None = None,
                       ) -> PortfolioView:
        """Read-only снимок для адаптера RiskContext (PD-16).
        mark-зависимые поля — только от валидной ReferencePrice;
        иначе None + completeness-причина. VPM НЕ строит RiskContext."""

    def state_snapshot(self) -> Mapping[str, Any]:
        """Детерминированный JSON-снимок (реестры, watermark'и,
        reset_version_anchor, slot-состояния, статус восстановления;
        данные RECOVERY_CONSISTENCY gate — протокол §2)."""

    @property
    def journal(self) -> PositionJournal: ...
    @property
    def config_sha256(self) -> str: ...
    @property
    def recovery_status(self) -> str:
        """UNRECOVERED | RECOVERED_EMPTY | RECOVERED (PD-13);
        RECOVERY_CONSISTENCY_UNPROVEN — гейт согласованности с
        восстановленным H3 state не пройден/невыполним (H.7.3.4:
        протокол §2/§7; доставка запрещена)."""
```

**Изменение H.7.3.3 (CORRECTION-1/2):** якорь новой эпохи —
`reset_version_anchor` = ResetNotice.state_version_after (версия
САМОГО СБРОСА); первое обычное событие эпохи == A+2 (обязательный
initialize потребляет A+1 — доказано H7_3_3_RESET_VERSION_TRACE;
заменяет H.7.3.2-формулу «baseline = A−1, первый advance = A»);
`epoch_baseline()` переименован в `reset_version_anchor()`.
Подтверждение события — единый advance() до контекста; applied
продвигается только успешным state-changing apply. Никакой
цикличности: цена не зависит от watermark'ов.

Замечания: keyword-only стиль — прецеденты [ФАКТ]; `execution_price`
позиционный с None-допуском (отсутствие для OPENED/CLOSED →
диагностика EXECUTION_PRICE_REJECTED, не исключение — retry после
получения цены); DIRECT единственный (FILL — H.7.5).

## 4. Объекты контрактов

`VirtualPosition` (с accrued_entry_fee), `PositionTransition`,
`ExecutionPrice` (с price_source_policy), `ReferencePrice`,
`MarketDataView`, `PositionOperationPolicy`, `PositionView`,
`PortfolioView` + закрытые словари (DATA_CONTRACTS §9) — frozen
dataclass с валидацией при конструировании, as_dict(),
canonical identity-хеши [ФАКТ-прецеденты].

## 5. Иерархия ошибок (зеркало P-23; S-8)

```
PositionError(Exception)
 ├─ PositionConfigError        — политика: неполнота (вкл.
 │                               отсутствие обязательных fees-сумм —
 │                               PD-8), невалидные значения, смена
 │                               policy_sha256 при непустом реестре
 ├─ PositionInputError         — структурно некорректный вход
 │                               (класс A): типы/поля, self-hash,
 │                               RESET неизвестного rid; НОЛЬ
 │                               побочных эффектов
 ├─ PositionStateError         — протокол/состояние: allowed=False;
 │                               невязка пары; повтор state-changing
 │                               (PD-17); EPOCH_MISMATCH /
 │                               GAP_DETECTED / BASELINE_UNRESOLVED /
 │                               PREFIX_NOT_CONFIRMED /
 │                               WATERMARK_INCONSISTENT (PD-20;
 │                               H.7.3.2-словарь); UNRECOVERED-
 │                               операции (PD-13); устаревший RESET;
 │                               приостанавливает слой экземпляра до
 │                               RESET (P-24)
 └─ PositionEvaluationError    — дефект сборки ОДНОГО элемента;
                                 audit-only; обработка продолжается
```

Retryable vs fail-closed (задание §4.6): **retryable** —
диагностические исходы apply (EXECUTION_PRICE_REJECTED /
POSITION_DATA_UNAVAILABLE / UNSUPPORTED_OPERATION / *_IGNORED):
состояние не менялось, повтор после исправления допустим;
**fail-closed (до RESET)** — PositionStateError; **fail-closed (до
recover/RESET с якорем)** — UNRECOVERED / BASELINE_UNRESOLVED;
**изолированные** — PositionEvaluationError.

## 6. Ограничения зависимостей

### 6.1. Разрешённые импорты

stdlib (dataclasses, typing, math, functools, hashlib [ФАКТ]) +
публичные API signal_interpretation/, risk_gate/, decision_stream/.
Никаких сторонних библиотек, I/O, времени, случайности, потоков в
ядре [ФАКТ конвенций/AST-гейты].

### 6.2. Запрещённые (AST-гейт будущей реализации; ROADMAP группа G)

Импорты decision_engine, runtime_orchestration, H.3
strategy_runtime, Stage A candidate; сетевые/брокерские библиотеки;
файловая система; datetime.now/time.* в identity-путях; order-like
объекты; механизмы FORBIDDEN_PRICE_FALLBACKS /
FORBIDDEN_QUANTITY_SOURCES (PD-6/PD-4); RiskContext-конструирование
(PD-16); запись DC-9.

### 6.3. Кто что вызывает (задание §4.6 — фиксация H.7.3.2)

| Вопрос | Ответ |
|---|---|
| кто вызывает VPM | glue/оркестрация владельца (единственный вызывающий контур) |
| когда вызывается Risk Gate | glue: ПОСЛЕ build_context и ДО apply (протокол §3 шаги 4–6) |
| кто формирует RiskContext | внешний glue-адаптер (PD-16) из PortfolioView + ReferencePrice; ТОЛЬКО при подтверждённом префиксе |
| когда применяется переход | glue: apply() только после RiskVerdict с allowed=True (шаг 6) |
| кто предоставляет execution price | доверенный orchestration/execution-price provider (PD-6); цена передаётся В apply() |
| кто управляет event ordering | glue: advance() на каждое обработанное событие (вкл. события без вердикта) до контекста следующего сигнала |
| кто обрабатывает RESET | glue доставляет ResetNotice → VPM.on_reset() (baseline-модель) |
| какие ошибки retryable | диагностические исходы apply (§5) |
| какие требуют остановки | PositionStateError (до RESET); UNRECOVERED (до recover); BASELINE_UNRESOLVED (до RESET с якорем/recover) |

### 6.4. Bootstrap-паттерн

Конфигурация glue: PositionOperationPolicy → конструктор (валидация;
position_config_sha256; RECOVERED_EMPTY при пустом журнале /
UNRECOVERED при непустом) → при необходимости recover() → только
после этого apply/advance легальны. Зеркало bootstrap Risk Gate
H.7.2.3.

### 6.5. Восстановление после сбоя (H.7.3.4.2 — lifecycle и recovery consistency)

**Orchestration requirement (владелец/glue), НЕ публичный API:** сам
гейт и цепочка восстановления выполняются orchestration-уровнем на
существующих публичных API; нового метода не вводится. Обязательная
цепочка: RESTORE_TARGET (CREATED→initialize()) →
restore_snapshot() [возвращает K; экземпляр ОСТАЁТСЯ в INITIALIZED —
АКТИВАЦИИ НЕТ] → явный start()/activate() → подтверждение ACTIVE →
recover() VPM из СВОЕГО PositionJournal (RECOVERED; confirmed/applied
НЕЗАВИСИМО) → RECOVERY_CONSISTENCY gate → при успешном результате
RECOVERY_CONSISTENCY_PASSED → допускается событие K+1. Любое
недоказанное звено → fail-closed (RECOVERY_CONSISTENCY_UNPROVEN;
доставка запрещена). Различение трёх сущностей:

| Сущность | Что делает | Чего НЕ делает |
|---|---|---|
| H3 (публичные API H.3) — `snapshot()` / `restore_snapshot()` / lifecycle / явный `start()` / подтверждение ACTIVE | `snapshot()` — конверт {identity, lifecycle_status, state}; `restore_snapshot()` восстанавливает СОСТОЯНИЕ RuntimeInstance (вербатимно: версия K, эпоха, курсоры, блоки, processed_event_ids; identity 8 полей проверяется побитово) | не восстанавливает VPM; **не запускает экземпляр** (restore ≠ start(): статус остаётся INITIALIZED; продолжение — только явный start() и подтверждение ACTIVE [lifecycle.py:13/35-46]); НЕ является PositionJournal |
| VPM (контракт H.7.3) — СВОЙ PositionJournal / СВОЁ восстановление (`recover()`) / ОТДЕЛЬНЫЙ confirmed watermark / ОТДЕЛЬНЫЙ applied watermark | восстанавливает VPM ТОЛЬКО из СВОЕГО append-only PositionJournal: переходы, диагностики, якорь эпохи, реестры; confirmed watermark и applied watermark — ОТДЕЛЬНЫЕ, НЕЗАВИСИМО восстановленные значения (confirmed=(эпоха, K), applied=(эпоха, M ≤ K); приравнивание запрещено); RECOVERED | не может использовать H3 snapshot как замену журнала; не управляет lifecycle H.3 (не вызывает start()); RECOVERED ≠ RECOVERY_CONSISTENCY_PASSED |
| RECOVERY_CONSISTENCY gate (orchestration requirement) | выполняется ТОЛЬКО после восстановления ОБЕИХ сторон; проверяет согласованность identity (8 полей), epoch, state_version (K == J РОВНО) и watermark (confirmed == (эпоха, K)) и recovery status обеих сторон; успех → RECOVERY_CONSISTENCY_PASSED | НЕ заменяет восстановление H3 или VPM (сам ничего не восстанавливает); НЕ выполняет скрытый lifecycle transition (активация — только явный start()/activate()); не двигает watermark'ы; при неуспехе/недоступности данных — RECOVERY_CONSISTENCY_UNPROVEN (fail-closed) |

## 7. Согласованность сигнатур (H.7.3.2-сверка)

Сигнатуры §3 согласованы с: POSITION_LIFECYCLE §3 (стражи 0–9);
EVENT_ORDERING_AND_FRESHNESS_PROTOCOL §1/§3/§5 (advance-only;
baseline; failure cases); DATA_CONTRACTS §4/§7/§8 (переходы/снимки/
журнал); EXECUTION_PRICE_PROVENANCE_CONTRACT §2-§3 (поля цены).
Полная таблица сверки — H7_3_2_CROSS_DOCUMENT_AUDIT.md.
