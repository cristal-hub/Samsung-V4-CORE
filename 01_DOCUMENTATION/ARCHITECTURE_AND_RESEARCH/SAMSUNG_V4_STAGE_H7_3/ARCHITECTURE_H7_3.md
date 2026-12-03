# SAMSUNG V4 — STAGE H.7.3.4
# ARCHITECTURE — VIRTUAL POSITION MANAGER (RESEARCH ONLY / ARCHITECTURE ONLY)

**Дата:** 2026-12-02 (редакция H.7.3.4 — RESET / Snapshot-Restore / VPM
Recovery Consistency; документация, ноль кода, ноль тестов).
**База:** коммит `b8d7314d3ba01ba9b75c13edab6058009bc73b7f` (H.7.3.4;
проверено: = b90e2f79 + 31 файл H.7.3.3).
**Стадия:** H.7.3 — Virtual Position Manager (VPM) — архитектура
H.7.3.2: решения PD-1…PD-20 RESOLVED (H.7.3.1) + устранены три
блокирующих противоречия (watermark/RESET; циклическая зависимость
ExecutionPrice; учёт entry fee в realized PnL/period_pnl —
`H7_3_2_CORRECTION_REPORT.md`).
**Тип стадии:** RESEARCH ONLY / ARCHITECTURE ONLY. Реализация кода
запрещена. В поставке — ТОЛЬКО документы.
**Архитектурная основа (проверена по фактическому коду, [ФАКТ]):**
H.6.2+H.6.2.1 (DC-5…DC-9; N-1…N-24; S-1…S-12), H.5
(`runtime_orchestration/`), H.6 (`decision_engine/`), H.7.0
(`decision_stream/`), H.7.1 (`signal_interpretation/`), H.7.2.3
(архитектура Risk Gate; DC-6, F-1, классы A/B). Пакет `risk_gate/`
ещё не реализован [ФАКТ состава репозитория] — реализация H.7.3
стартует после H.7.2 (ROADMAP §1).
**Статус:** архитектура — [ФИНАЛИЗИРОВАНА: PD-1…PD-20 RESOLVED +
коррекции H.7.3.3]; документы описывают одну архитектуру H.7.3.3.

---

## 1. Место VPM в конвейере

Virtual Position Manager — ПЯТЫЙ функциональный слой downstream-конвейера
(`DOWNSTREAM_ARCHITECTURE.md` H.6.2 §2/§3 [ФАКТ документа]):

```
Decision Engine (H.6)                       [ПРИНЯТО]
   │  DecisionJournal
   ▼
Decision Stream Reader (H.7.0)              [ПРИНЯТО]
   │  DC-1 DecisionEvent │ DC-2 ResetNotice (state_version_after — якорь baseline)
   ▼
Signal Interpreter (H.7.1)                  [ПРИНЯТО]
   │  DC-5 SignalRecord (signal_sha256; event-якоря)
   ▼
Risk Gate (H.7.2.3 — архитектура принята)   [check(signal, context)]
   │  DC-6 RiskVerdict (verdict_sha256, allowed, signal_kind)
   ▼
**Virtual Position Manager (H.7.3, virtual_position/)**  ← ЭТА СТАДИЯ
   │  DC-7 PositionTransition / VirtualPosition (+ ExecutionPrice provenance)
   ▼
Audit & Accounting Ledger (H.7.4 — будущая) │ Virtual Execution (H.7.5 — опц.)
```

* VPM потребляет пару (DC-5, DC-6), связанную по `signal_sha256`, и
  DC-2 ResetNotice — через glue-оркестрацию владельца; плюс
  ОБЯЗАТЕЛЬНУЮ `ExecutionPrice` от доверенного provider (PD-6).
* VPM НИКОГДА не переоценивает риск: apply() только при
  `verdict.allowed=True`; иначе `PositionStateError` (протокол DC-7
  [ФАКТ]).
* `PERMITTED` — ТОЛЬКО «кандидат прошёл проверки и передан дальше»;
  для EXIT — integrity-only pass-through; решение «что делать» —
  домен VPM по политике владельца.
* VPM не знает брокера/сети/реальных денег; order-like объекты —
  только H.7.5 (N-12 [ФАКТ]).

## 2. Компоненты пакета `virtual_position/`

Имя пакета УТВЕРЖДЕНО (V-11=ACCEPT [ФАКТ]). Декомпозиция:

| Компонент | Суть | Что НЕ делает |
|---|---|---|
| **VirtualPositionManager** (manager.py) | фасад: apply()/advance()/on_reset()/recover() (advance-only протокол; CORRECTION-2); ДВА реестра (PD-17); watermark'и + reset_version_anchor (PD-20; CORRECTION-1); views | не вычисляет сигналы; не читает H.3/H.5 |
| **PositionStateMachine** (state_machine.py) | FSM slot/вхождения (FLAT/OPEN/CLOSED/CLEARED; 8 kinds; accrued_entry_fee-переходы) | не хранит историю; не решает политику |
| **PositionOperationPolicy** (policy.py) | frozen-данные владельца: direction, quantity, price, precision, fees (обязательные суммы), units, period/streak, RESET | без эвристик; все значения явные |
| **pricing.py** | ExecutionPrice (с price_source_policy), ReferencePrice, MarketDataView: валидация + identity-хеши + причинность по якорям сигнала (Блокер №2) | не выбирает цену; без fallback; без watermark-зависимости |
| **model.py** | VirtualPosition (с accrued_entry_fee), PositionTransition, Views, словари | — |
| **PositionJournal** (journal.py) | append-only; digest()/digest_for() — зеркало ReaderJournal [ФАКТ] | никогда не изменяет/не удаляет записи |
| **views.py** | PositionView/PortfolioView builder (freshness с reset_version_anchor; completeness) | не строит RiskContext (PD-16) |
| **errors.py** | иерархия §9 | — |

## 3. Входы и выходы

### 3.1. Входы

| Вход | Контракт | От кого | Примечание |
|---|---|---|---|
| `SignalRecord` | DC-5 [ФАКТ H7.1] | glue | frozen; signal_kind ∈ {ENTRY_SIGNAL, EXIT_SIGNAL}; event-якоря — основа причинности цены |
| `RiskVerdict` | DC-6 [ФАКТ H7.2.3] | glue | allowed=True — обязательное условие apply |
| `ExecutionPrice` | VP-5 (PD-6) | доверенный provider (через glue) | ОБЯЗАТЕЛЕН для OPENED/CLOSED; OWNER_EXPLICIT; price_source_policy {SAME_EVENT_LATER_POINT, LATER_EVENT}; причинность — по якорям сигнала (Блокер №2) |
| `ReferencePrice` | VP-6 (PD-9/PD-10) | provider → снимки | mark; никогда не цена перехода |
| `ResetNotice` | DC-2 [ФАКТ] | glue | единственный управляющий элемент; state_version_after — якорь reset_version_anchor (Блокер №1) |
| `MarketDataView` | VP-1 | glue | справочный контекст; НЕ источник цены |
| `PositionOperationPolicy` | VP-2 | владелец | frozen; все правила явные |
| `processing_timestamp` | V-9=B [ПРИНЯТО] | glue | НЕ-identity |

Не получает и не запрашивает: DecisionResult напрямую (родословная
— хеши, N-15); события H.3/H.5; DC-3/DC-4 (Ledger only [ФАКТ]);
приватные поля любых пакетов (S-12).

### 3.2. Выходы

`PositionTransition` (DC-7/T), `VirtualPosition` (DC-7/V), записи
`PositionJournal` (VP-3) + digest, `PositionView`/`PortfolioView`
(VP-4), `state_snapshot()`. Ошибки — §9; verdict-подобных объектов
VPM не создаёт.

## 4. Политика операции (PositionOperationPolicy)

Все блоки — frozen-данные владельца (состав — DATA_CONTRACTS §6):
direction_policy (OWNER_MAPPING — PD-3); quantity_policy (PD-4);
price_policy (OWNER_EXPLICIT — PD-6); precision_policy (NONE —
PD-7); fees_policy (PER_TRANSITION_AMOUNT; ОБЯЗАТЕЛЬНЫЕ
entry/exit суммы; учёт: начисление entry при OPENED → погашение в
CLOSED — Блокер №3); units_policy (PD-12);
open_position_policy (ENTRY_IGNORED_POSITION_OPEN — PD-2);
reset_clearing_policy (WITHOUT_REALIZATION — PD-11);
valuation_policy (PD-10); period_policy (PD-14).

Инварианты: неполная политика → `PositionConfigError` (fail-closed);
frozen; position_config_sha256 в identity каждого перехода (N-22);
смена при непустом state-registry → `PositionConfigError` (PD-17).

## 5. Канонический сценарий обработки (PD-20; advance-only протокол H.7.3.2)

```
glue-оркестрация (полная последовательность —
EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md §3, шаги 1–10):
  for item in reader_stream:
      if item is DecisionEvent:
          signal = interpreter.interpret(item.decision)      # шаг 2
          vpm.advance(rid, epoch, signal.state_version_after) # шаг 3:
                                                             # ПОДТВЕРЖДЕНИЕ
                                                             # ДО контекста
          if confirmed != (epoch, signal.state_version_after):
              continue_without_context()                     # fail-closed
          mark    = provider.reference_price(...)            # VP-6 (снимок)
          view    = vpm.portfolio_view(rid, mark=mark)       # VP-4
          context = adapter.build_context(view, signal)      # PD-16; F-1
          verdict = risk_gate.check(signal, context)         # шаг 5
          if verdict.allowed:
              price = provider.execution_price(signal, ...)  # шаг 6 (PD-6)
              t = vpm.apply(signal, verdict, price, view=..., ts=...)
                                                             # префикс-страж:
                                                             # confirmed ==
                                                             # (epoch, ver_S)
          # событие уже подтверждено шагом 3 (advance-only; повторный
          # advance — идемпотентный no-op)
          ledger.record_all(...)
      elif item is ResetNotice:
          interpreter.on_reset(item); risk_gate.on_reset(item)
          vpm.on_reset(item)          # baseline-модель (Блокер №1);
                                      # BASELINE_UNRESOLVED при None
          ledger.record_reset(item)
      elif SuspensionNotice: ... (DC-3: glue прекращает apply экземпляра)
      elif DeliveryFailureNotice: ledger.record_delivery_failure(item)
```

Инварианты: apply только после вердикта; причинность цены — по
якорям сигнала (БЕЗ watermark-зависимости — Блокер №2); applied
растёт только внутри успешного apply; SuspensionNotice → применения
прекращаются до ResetNotice (DC-3 [ФАКТ]); нет буферизации между
батчами (R-1 [ПРИНЯТО]).

## 6. Модель цены (PD-6 — сводка H.7.3.2)

Единственная цена перехода — `ExecutionPrice` (OWNER_EXPLICIT) от
доверенного provider: price, basis, source, time+time_policy,
epoch, state_version, event-якоря, signal_decision_sha256,
**price_source_policy** {SAME_EVENT_LATER_POINT, LATER_EVENT},
causality_token, slippage/normalization provenance, identity-хеш.
VPM НЕ выбирает цену; все fallback запрещены; look-ahead
контролируется причинной валидацией ПО ЯКОРЯМ СИГНАЛА
(state_version ≥ signal.state_version_after; согласованность
event-якорей с заявленной политикой — Блокер №2: циклическая
зависимость от watermark'ов устранена). MARK (ReferencePrice) —
только снимки; MarketDataView — только диагностика.

## 7. Состояние позиции и портфельный снимок

* Позиция — вхождение: position_id = canonical_sha256({rid, run,
  instrument, definition_sha256, profile_hash, epoch, seq}) (PD-1);
  slot-ключ — зеркало H.3 [ФАКТ manager.py:194-195].
* Мутабельное состояние экземпляра: slot (FLAT/OPEN), активное
  вхождение (remaining_qty, avg_entry_price, **accrued_entry_fee**,
  **fees_paid_total**, realized_pnl, pnl_unresolved — CORRECTION-3),
  агрегаты эпохи (period_pnl, streak), ДВА реестра (PD-17), ДВА
  watermark'а + reset_version_anchor (PD-20; CORRECTION-1). Всё
  очищается при RESET (confirmed := "OPEN" с якорем A).
* Иммутабельная история: PositionJournal (append-only; RESET не
  очищает [ФАКТ DC-2(б)]).
* PortfolioView — read-only снимок: значения/None + freshness
  (вкл. reset_version_anchor — CORRECTION-1) + completeness (None ≠ 0).

## 8. Граница с RiskContext-адаптером (PD-16)

VPM НЕ строит RiskContext: адаптер glue строит DC-6 H7.2.3 из
PortfolioView + ReferencePrice под каждый сигнал; ПРЕДУСЛОВИЕ —
подтверждённый префикс (advance(S) до контекста — протокол §3);
контекст — строго якоря сигнала (F-1 H7.2.3, не ослабляется).
Недоступное значение → раздел не объявлен → INDETERMINATE (класс C
[ФАКТ]). Полная карта шести групп — RISK_CONTEXT_DATA_PROVIDER.md.

## 9. Модель ошибок (зеркало P-23)

```
PositionError(Exception)
 ├─ PositionConfigError        — дефект/неполнота политики (вкл.
 │                               отсутствие обязательных fees-сумм);
 │                               смена при непустом реестре; ДО мутаций
 ├─ PositionInputError         — структурно некорректный вход (класс A):
 │                               ноль побочных эффектов
 ├─ PositionStateError         — протокол/состояние: allowed=False;
 │                               невязка пары; повтор state-changing
 │                               (PD-17); эпоха; PD-20-нарушения
 │                               (GAP_DETECTED / EPOCH_MISMATCH /
 │                               BASELINE_UNRESOLVED /
 │                               PREFIX_NOT_CONFIRMED /
 │                               WATERMARK_INCONSISTENT);
 │                               UNRECOVERED-операции (PD-13);
 │                               приостанавливает слой экземпляра до
 │                               RESET (P-24)
 └─ PositionEvaluationError    — дефект сборки ОДНОГО элемента;
                                 audit-only; обработка продолжается
```

Разведение: структурные дефекты → InputError (ноль эффектов);
семантические ценовые/данные-отказы → диагностические ПЕРЕХОДЫ
(EXECUTION_PRICE_REJECTED / POSITION_DATA_UNAVAILABLE — состояние
не меняется, повтор допустим); протокол → StateError. Полная
таблица исходов — POSITION_LIFECYCLE_MODEL §2–3.

## 10. Идемпотентность, RESET, recovery, порядок — сводка

(Полные модели — IDEMPOTENCY_REPLAY_AND_RESET.md;
EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md.)

* ДВА реестра (PD-17): state-registry (повтор → StateError) +
  diagnostic dedup (повторная доставка без новой строки);
  advance-подтверждения идемпотентны (повтор — no-op).
* RESET (DC-2 (а)(б)(в) [ФАКТ]): валидация эпохи (смежность +1;
  устаревший → StateError; повтор → no-op+observation); якорь A =
  ResetNotice.state_version_after (None → BASELINE_UNRESOLVED —
  fail-closed; CORRECTION-1: первое обычное событие эпохи == A+2 —
  ТОЛЬКО сценарий A (обычный RESET; обязательный initialize потребляет
  A+1; доказано H7_3_3_RESET_VERSION_TRACE); confirmed := "OPEN";
  RESET_CLEARING при OPEN — без цены/комиссии/PnL,
  pnl_unresolved=True, pre-reset снимок (вкл. accrued_entry_fee и
  fees_paid_total), CLEARED; журнал сохраняется.
* Recovery (PD-13): replay восстанавливает состояния/агрегаты/
  реестры/водяные знаки/якорь всех эпох (ОБА watermark НЕЗАВИСИМО;
  подтверждённые переходы повторно не применяются); дефект журнала →
  UNRECOVERED; «притворное» состояние невозможно; восстановление
  ТОЛЬКО из СВОЕГО PositionJournal (H3 snapshot не источник/доказательство;
  trace H.3 ≠ PositionJournal). После RECOVERED возобновление доставки —
  только после RECOVERY_CONSISTENCY gate (identity; epoch; H3 restored
  version == confirmed РОВНО; J≠K → fail-closed без автоподгонки;
  RECOVERY_CONSISTENCY_UNPROVEN при недоступности данных) —
  H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL §2; сценарии R1…R16 —
  H7_3_4_RECOVERY_SCENARIO_MATRIX. Сценарий B (snapshot/restore после
  событий новой эпохи): следующее событие == K+1 от восстановленного
  watermark — НЕ A+2.
* Порядок (PD-20, H.7.3.4): advance-only (подтверждение события —
  до контекста; повтор — идемпотентный no-op; первое событие эпохи
  == A+2 ТОЛЬКО в сценарии A; GAP при нарушении); applied продвигается
  ТОЛЬКО успешным state-changing переходом (CORRECTION-2); applied ≤
  confirmed; цена от watermark'ов не зависит.

## 11. Явные не-цели

VPM не делает и не содержит: торговую стратегию/индикаторы;
entry/exit-решения стратегии; оптимизацию порогов; изменение
решений Risk Gate; брокерное исполнение/сеть/ордера (N-12 — H.7.5);
RiskContext-конструирование (PD-16); DC-9-записи (H.7.4);
sizing-решения (PD-4); partial close/пирамидинг (PD-2/PD-5);
slippage-моделирование (PD-8); кросс-экземплярное агрегирование
(PD-10); конвертацию валют (PD-12); backtest-движок; исторические
загрузки.
