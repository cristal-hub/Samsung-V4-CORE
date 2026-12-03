# SAMSUNG V4 — STAGE H.7.3.1
# ARCHITECTURE — VIRTUAL POSITION MANAGER (RESEARCH ONLY / ARCHITECTURE ONLY)

**Дата:** 2026-12-02 (редакция H.7.3.1 — Architecture Decision
Resolution & Consistency Finalization; документация, ноль кода,
ноль тестов).
**База:** коммит `1237f7e62176250809e82dee9fe887dfb92bdfdd`
(= H.7.2.3 `b5463a92` + 20 файлов H.7.3.0; проверено: других
изменений нет).
**Стадия:** H.7.3 — Virtual Position Manager (VPM) — архитектура
ФИНАЛИЗИРОВАНА решениями владельца PD-1…PD-20 (RESOLVED; протокол —
`H7_3_1_OWNER_DECISIONS.md`).
**Тип стадии:** RESEARCH ONLY / ARCHITECTURE ONLY. Реализация кода
запрещена. В поставке — ТОЛЬКО документы.
**Архитектурная основа (проверена по фактическому коду, [ФАКТ]):**
H.6.2+H.6.2.1 (DC-5…DC-9; N-1…N-24; S-1…S-12; V-8/V-9/V-11/V-12
УТВЕРЖДЕНЫ), H.5 (пакет `runtime_orchestration/`), H.6
(`decision_engine/`), H.7.0 (`decision_stream/`), H.7.1
(`signal_interpretation/`), H.7.2.3 (архитектура Risk Gate; DC-6,
F-1, классы A/B, канонический порядок). Пакет `risk_gate/` ещё не
реализован [ФАКТ состава репозитория] — реализация H.7.3 стартует
после H.7.2 (ROADMAP §1).
**Статус:** архитектура — [ФИНАЛИЗИРОВАНА РЕШЕНИЯМИ ВЛАДЕЛЬЦА
PD-1…PD-20]; документы описывают одну архитектуру H.7.3.1.

---

## 1. Место VPM в конвейере

Virtual Position Manager — ПЯТЫЙ функциональный слой downstream-конвейера
(`DOWNSTREAM_ARCHITECTURE.md` H.6.2 §2/§3 [ФАКТ документа]):

```
Decision Engine (H.6)                       [ПРИНЯТО]
   │  DecisionJournal
   ▼
Decision Stream Reader (H.7.0)              [ПРИНЯТО]
   │  DC-1 DecisionEvent │ DC-2 ResetNotice
   │  DC-3 SuspensionNotice │ DC-4 DeliveryFailureNotice
   ▼
Signal Interpreter (H.7.1)                  [ПРИНЯТО]
   │  DC-5 SignalRecord (signal_sha256)
   ▼
Risk Gate (H.7.2.3 — архитектура принята)   [check(signal, context)]
   │  DC-6 RiskVerdict (verdict_sha256, allowed, signal_kind)
   ▼
**Virtual Position Manager (H.7.3, virtual_position/)**  ← ЭТА СТАДИЯ
   │  DC-7 PositionTransition / VirtualPosition (+ ExecutionPrice provenance)
   ▼
Audit & Accounting Ledger (H.7.4 — будущая) │ Virtual Execution (H.7.5 — опц.)
```

* VPM потребляет пару (DC-5, DC-6), связанную по `signal_sha256`,
  и DC-2 ResetNotice — через glue-оркестрацию владельца; плюс
  ОБЯЗАТЕЛЬНУЮ `ExecutionPrice` от доверенного provider (PD-6).
* VPM НИКОГДА не переоценивает риск: apply() только при
  `verdict.allowed=True`; иначе `PositionStateError` (протокол DC-7
  [ФАКТ]).
* `PERMITTED` — ТОЛЬКО «кандидат прошёл проверки и передан дальше»
  (§2 ТЗ H.7.2.1 [ФАКТ]); для EXIT — integrity-only pass-through;
  решение «что делать» — домен VPM по политике владельца.
* VPM не знает брокера/сети/реальных денег; order-like объекты —
  только H.7.5 (N-12 [ФАКТ]).

## 2. Компоненты пакета `virtual_position/`

Имя пакета УТВЕРЖДЕНО (V-11=ACCEPT [ФАКТ]). Декомпозиция:

| Компонент | Суть | Что НЕ делает |
|---|---|---|
| **VirtualPositionManager** (manager.py) | фасад: apply()/advance()/confirm_transition_applied()/on_reset()/recover(); ДВА реестра (PD-17); watermark'и (PD-20); views | не вычисляет сигналы; не читает H.3/H.5 |
| **PositionStateMachine** (state_machine.py) | FSM slot/вхождения (FLAT/OPEN/CLOSED/CLEARED; 8 kinds) | не хранит историю; не решает политику |
| **PositionOperationPolicy** (policy.py) | frozen-данные владельца: direction (OWNER_MAPPING), quantity, price (OWNER_EXPLICIT), precision (NONE), fees (PER_TRANSITION_AMOUNT), units, period/streak, RESET-политика | без эвристик; все значения явные |
| **pricing.py** | ExecutionPrice, ReferencePrice, MarketDataView: валидация + identity-хеши + причинность | не выбирает цену; без fallback |
| **model.py** | VirtualPosition, PositionTransition, Views, словари | — |
| **PositionJournal** (journal.py) | append-only; digest()/digest_for() — зеркало ReaderJournal [ФАКТ] | никогда не изменяет/не удаляет записи |
| **views.py** | PositionView/PortfolioView builder (freshness/completeness) | не строит RiskContext (PD-16) |
| **errors.py** | иерархия §9 | — |

## 3. Входы и выходы

### 3.1. Входы

| Вход | Контракт | От кого | Примечание |
|---|---|---|---|
| `SignalRecord` | DC-5 [ФАКТ H7.1] | glue | frozen; signal_kind ∈ {ENTRY_SIGNAL, EXIT_SIGNAL} |
| `RiskVerdict` | DC-6 [ФАКТ H7.2.3] | glue | allowed=True — обязательное условие apply |
| `ExecutionPrice` | VP-5 (PD-6) | доверенный provider (через glue) | ОБЯЗАТЕЛЕН для OPENED/CLOSED; OWNER_EXPLICIT; без fallback |
| `ReferencePrice` | VP-6 (PD-9/PD-10) | provider → снимки | mark; никогда не цена перехода |
| `ResetNotice` | DC-2 [ФАКТ] | glue | единственный управляющий элемент |
| `MarketDataView` | VP-1 | glue | справочный контекст; НЕ источник цены (PD-6) |
| `PositionOperationPolicy` | VP-2 | владелец | frozen; все правила явные |
| `processing_timestamp` | V-9=B [ПРИНЯТО] | glue | НЕ-identity |

Не получает и не запрашивает: DecisionResult напрямую (родословная
— хеши, N-15); события H.3/H.5; DC-3/DC-4 (Ledger only [ФАКТ]);
приватные поля любых пакетов (S-12).

### 3.2. Выходы

`PositionTransition` (DC-7/T), `VirtualPosition` (DC-7/V), записи
`PositionJournal` (VP-3) + digest, `PositionView`/`PortfolioView`
(VP-4), `position_state_snapshot()`. Ошибки — §9; verdict-подобных
объектов VPM не создаёт.

## 4. Политика операции (PositionOperationPolicy; PD-3/4/6/7/8/12/14)

Все блоки — frozen-данные владельца (состав — DATA_CONTRACTS §6):
direction_policy (OWNER_MAPPING — только явный mapping {LONG, SHORT};
LONG_ONLY удалён — PD-3); quantity_policy (OWNER_FIXED_VALUE/
OWNER_MAPPING; FORBIDDEN_QUANTITY_SOURCES — PD-4); price_policy
(basis=OWNER_EXPLICIT; доверенные provider-метки — PD-6);
precision_policy (rounding=NONE; tick_size/price_precision —
проверка без округления — PD-7); fees_policy (PER_TRANSITION_AMOUNT;
обязательные entry/exit суммы; явный 0 допустим — PD-8);
units_policy (quantity_unit/price_currency/value_unit — PD-12);
open_position_policy (ENTRY_IGNORED_POSITION_OPEN — PD-2);
reset_clearing_policy (WITHOUT_REALIZATION — PD-11);
valuation_policy (MARK_PRICE; RUNTIME_INSTANCE; ZERO_WHEN_CONFIRMED
— PD-10); period_policy (STREAM_EPOCH; streak-правила — PD-14).

Инварианты: неполная политика → `PositionConfigError` при
конструировании (fail-closed; Q-1 [ФАКТ]); политика frozen;
position_config_sha256 в identity каждого перехода (N-22); смена
при непустом state-registry → `PositionConfigError` (PD-17).

## 5. Канонический сценарий обработки (PD-20 протокол)

```
glue-оркестрация (полная последовательность —
EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md §3):
  for item in reader_stream:
      if item is DecisionEvent:
          signal = interpreter.interpret(item.decision)      # H.7.1
          vpm.advance(rid, epoch, state_version_after(E))    # PD-20 шаг 2
          if prefix_incomplete(vpm, signal):                 # §4 протокола
              continue_without_context()                     # fail-closed:
                                                             # разделы не объявлены
          mark   = provider.reference_price(...)             # VP-6 (для снимка)
          view   = vpm.portfolio_view(rid, mark=mark)        # VP-4
          context = adapter.build_context(view, signal)      # PD-16; F-1 якоря сигнала
          verdict = risk_gate.check(signal, context)         # H.7.2.3 (шаг 5)
          if verdict.allowed:
              price = provider.execution_price(signal, ...)  # PD-6 (шаг 6)
              t = vpm.apply(signal, verdict, price, view=..., ts=...)
          vpm.confirm_transition_applied(rid, epoch,
              signal.state_version_after)                    # шаг 8
          ledger.record_all(...)
      elif item is ResetNotice:
          interpreter.on_reset(item); risk_gate.on_reset(item)
          vpm.on_reset(item); ledger.record_reset(item)      # PD-11
      elif SuspensionNotice: ... (DC-3: glue прекращает apply экземпляра)
      elif DeliveryFailureNotice: ledger.record_delivery_failure(item)
```

Инварианты: VPM вызывается только для элементов потока; порядок —
T-1 [ФАКТ]; apply только после вердикта (шаг 6); watermark
подтверждается после применения (шаг 8); SuspensionNotice →
применения прекращаются до ResetNotice (DC-3 [ФАКТ]); нет
буферизации между батчами (R-1 [ПРИНЯТО]).

## 6. Модель цены (PD-6 — сводка)

Единственная цена перехода — `ExecutionPrice` (OWNER_EXPLICIT) от
доверенного provider: price, basis, source, time+time_policy,
epoch, state_version, event-якоря, signal_decision_sha256,
causality_token, slippage/normalization provenance, identity-хеш.
VPM НЕ выбирает цену; все fallback запрещены
(FORBIDDEN_PRICE_FALLBACKS); look-ahead контролируется причинной
валидацией (§4 VIRTUAL_EXECUTION_AND_PRICE_MODEL; полный контракт —
EXECUTION_PRICE_PROVENANCE_CONTRACT.md). MARK (ReferencePrice) —
только снимки; MarketDataView — только диагностика.

## 7. Состояние позиции и портфельный снимок

* Позиция — вхождение: position_id = canonical_sha256({rid,
  run, instrument, definition_sha256, profile_hash, epoch, seq})
  (PD-1); slot-ключ — зеркало H.3 [ФАКТ manager.py:194-195].
* Мутабельное состояние экземпляра: slot (FLAT/OPEN), активное
  вхождение (remaining_qty, avg_entry_price, realized_pnl, fees_paid,
  pnl_unresolved), агрегаты эпохи (period_pnl, streak), ДВА реестра
  (PD-17), ДВА watermark'а (PD-20). Всё очищается при RESET.
* Иммутабельная история: PositionJournal (append-only; RESET не
  очищает [ФАКТ DC-2(б)]).
* PortfolioView — read-only снимок для адаптера: значения/None +
  freshness + completeness (None ≠ 0).

## 8. Граница с RiskContext-адаптером (PD-16)

VPM НЕ строит RiskContext: адаптер glue строит DC-6 H.7.2.3 из
PortfolioView + ReferencePrice под каждый сигнал; ПРЕДУСЛОВИЕ —
подтверждённый префикс (PD-20: confirmed_watermark ≥ (epoch,
signal.state_version_after − 1)); контекст — строго якоря сигнала
(F-1 H7.2.3, не ослабляется). Недоступное значение → раздел не
объявлен → INDETERMINATE (класс C [ФАКТ]). Полная карта шести групп
— RISK_CONTEXT_DATA_PROVIDER.md.

## 9. Модель ошибок (зеркало P-23)

```
PositionError(Exception)
 ├─ PositionConfigError        — дефект/неполнота политики; смена при
 │                               непустом реестре; ДО любых мутаций
 ├─ PositionInputError         — структурно некорректный вход (класс A):
 │                               ноль побочных эффектов
 ├─ PositionStateError         — протокол/состояние: allowed=False;
 │                               невязка пары; повтор state-changing
 │                               (PD-17); эпоха; PD-20-нарушения
 │                               (GAP/OUT_OF_ORDER/EPOCH_MISMATCH/
 │                               PREFIX_NOT_CONFIRMED/WATERMARK_);
 │                               UNRECOVERED-операции (PD-13);
 │                               приостанавливает слой экземпляра до
 │                               RESET (P-24)
 └─ PositionEvaluationError    — дефект сборки ОДНОГО элемента;
                                 audit-only; обработка продолжается
```

Разведение: структурные дефекты → InputError (ноль эффектов);
семантические ценовые/данные-отказы → диагностические ПЕРЕХОДЫ
(EXECUTION_PRICE_REJECTED / POSITION_DATA_UNAVAILABLE — состояние
не меняется, повтор допустим — PD-15/PD-17); протокол → StateError.
Полная таблица исходов — POSITION_LIFECYCLE_MODEL §2–3.

## 10. Идемпотентность, RESET, recovery — сводка

(Pолные модели — IDEMPOTENCY_REPLAY_AND_RESET.md;
EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md.)

* ДВА реестра (PD-17): state-registry (rid, epoch,
  decision_sha256) — только успешные state-changing; повтор →
  PositionStateError; diagnostic dedup (rid, epoch,
  decision_sha256, kind) — повторная доставка без новой строки.
* RESET (DC-2 (а)(б)(в) [ФАКТ]): очистка мутабельного состояния и
  watermark'ов; RESET_CLEARING при OPEN — БЕЗ цены/комиссии/PnL,
  pnl_unresolved=True, pre-reset снимок в payload, статус CLEARED
  (PD-11); журнал сохраняется; повтор → no-op+observation;
  устаревший → StateError.
* Recovery (PD-13): in-memory + append-only журнал; recover() =
  детерминированный replay; до завершения — UNRECOVERED
  (fail-closed); snapshot restoration — H.7.6.
* Порядок (PD-20): advance() на каждый event (сплошной префикс,
  confirmed+1); confirm_transition_applied() после apply-исхода;
  applied ≤ confirmed; все нарушения — StateError +
  protocol_violation.

## 11. Явные не-цели (§12 задачи; §8 DOWNSTREAM_ARCHITECTURE [ФАКТ])

VPM не делает и не содержит: торговую стратегию/индикаторы;
entry/exit-решения стратегии; оптимизацию порогов; изменение
решений Risk Gate; брокерное исполнение/сеть/ордера (N-12 — H.7.5);
RiskContext-конструирование (PD-16); DC-9-записи (H.7.4);
sizing-решения (PD-4: только явные данные); partial close/пирамидинг
(PD-2/PD-5); slippage-моделирование (PD-8); кросс-экземплярное
агрегирование (PD-10); конвертацию валют (PD-12); backtest-движок;
исторические загрузки.
