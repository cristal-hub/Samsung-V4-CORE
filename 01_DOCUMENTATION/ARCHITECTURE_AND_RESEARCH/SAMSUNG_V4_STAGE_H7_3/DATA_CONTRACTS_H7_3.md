# SAMSUNG V4 — STAGE H.7.3.4
# DATA_CONTRACTS_H7_3 — КОНТРАКТЫ ДАННЫХ VIRTUAL POSITION MANAGER

**Дата:** 2026-12-02 (редакция H.7.3.4 — RESET / Snapshot-Restore / VPM
Recovery Consistency; DOCUMENTATION ONLY / ARCHITECTURE ONLY — только
документы; ноль кода, ноль тестов).
**База:** `b8d7314d3ba01ba9b75c13edab6058009bc73b7f` (H.7.3.3).
**Статус:** контракты детализируют DC-7 (`DATA_CONTRACTS.md` §9
H.6.2 [ФАКТ документа]) с учётом РЕШЁННЫХ решений владельца
PD-1…PD-20 и коррекций H.7.3.3 (CORRECTION-1…CORRECTION-4 —
`H7_3_3_CORRECTION_REPORT.md`; трассировка baseline —
`H7_3_3_RESET_VERSION_TRACE.md`). Ценовые контракты —
`EXECUTION_PRICE_PROVENANCE_CONTRACT.md`; протокол порядка —
`EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md`. Конвенции наследуются
[ФАКТ]: deep-frozen объекты; canonical_json/canonical_sha256
(sort_keys, allow_nan=False); закрытые словари; время — только
event-time из данных; processing timestamp — НЕ-identity (V-9=B
[ПРИНЯТО ВЛАДЕЛЬЦЕМ]); `<layer>_config_sha256` (N-22).

---

## 1. Сводка контрактов H.7.3.2

| ID | Объект | Источник → Потребитель | Идемпотентность | RESET |
|---|---|---|---|---|
| DC-7/V | `VirtualPosition` | VPM → glue, Ledger H.7.4, адаптер RiskContext | position_id (производный) | CLEARED-закрытие, аудит сохраняется |
| DC-7/T | `PositionTransition` | VPM → glue, Ledger H.7.4 | state-registry по decision_sha256 (PD-17) | RESET_CLEARING — служебный |
| DC-7/D | диагностическая запись | VPM → журнал, Ledger | diagnostic dedup key (PD-17) | аудит сохраняется |
| VP-1 | `MarketDataView` | glue → VPM | справочный контекст; НЕ источник цены перехода (PD-6) | диагностический |
| VP-2 | `PositionOperationPolicy` | владелец → VPM | position_config_sha256 | смена — PD-17/§6 |
| VP-3 | записи `PositionJournal` | VPM → Ledger H.7.4 | record_sha256 | журнал НЕ очищается [ФАКТ DC-2(б)] |
| VP-4 | `PositionView` / `PortfolioView` | VPM → glue/адаптер | производные снимки | перегенерируются |
| VP-5 | `ExecutionPrice` | доверенный provider → VPM (через glue) | execution_price_sha256; связка с сигналом | только в своей эпохе |
| VP-6 | `ReferencePrice` (mark) | provider → адаптер/VPM-снимки | reference_price_sha256 | только в своей эпохе |

Неизменяемые upstream-контракты (без переопределения): DC-5
SignalRecord [ФАКТ H7.1], DC-6 RiskVerdict [ФАКТ H7.2.3 §2.1], DC-2
ResetNotice (включая `state_version_after: Optional[int]` — публичный
якорь baseline-модели H.7.3.2 [ФАКТ notices.py:108-115; reader.py:964]),
DC-1 DecisionEvent [ФАКТ events.py]. VPM НЕ создаёт объектов
DC-3/DC-4/DC-8/DC-9.

## 2. Родословная (N-15) — обязательная цепочка

```
transition_sha256 → verdict_sha256 → signal_sha256 → decision_sha256
     (+ event_id/event_type/sequence_number/stream_epoch/state_version_after
      + position_config_sha256 + execution_price_sha256)
```

* `decision_sha256` — ключ state-registry [ФАКТ DC-7]; `event_id` —
  provenance.
* VPM ВЕРИФИЦИРУЕТ self-hash DC-5/DC-6 и связку
  `verdict.signal_sha256 == signal.signal_sha256` (защита глубины;
  прецедент Reader [ФАКТ events.py:149-176]).
* `transition_sha256 = canonical_sha256(identity_payload)` — payload
  всех полей перехода, кроме самого `transition_sha256` и
  `processing_timestamp` (V-9=B; PD-19).

## 3. VirtualPosition — модель вхождения

Frozen dataclass; снимок вхождения на момент события. Обоснования —
`VIRTUAL_POSITION_MODEL.md`.

| Поле | Тип | Правило (H.7.3.2) |
|---|---|---|
| `position_id` | str hex64 | `canonical_sha256({runtime_instance_id, execution_run_id, instrument_id, definition_sha256, profile_hash, stream_epoch, position_seq})` (PD-1; rid включён явно) |
| `runtime_instance_id` | str | scope экземпляра |
| `execution_run_id`, `instrument_id`, `definition_sha256`, `profile_hash` | str | slot-ключ (зеркало H.3 [ФАКТ manager.py:194-195]) |
| `stream_epoch` | int ≥ 1 | эпоха вхождения |
| `position_seq` | int ≥ 1 | номер вхождения внутри (rid, stream_epoch); инкремент на каждом OPENED |
| `direction` | str {LONG, SHORT} | ТОЛЬКО из direction_policy OWNER_MAPPING (PD-3) |
| `opened_qty` | float > 0, конечное | из quantity_policy (PD-4); bool/NaN/±Inf запрещены |
| `remaining_qty` | float ≥ 0 | v1: == opened_qty до закрытия; 0 после CLOSED/CLEARED (PD-5) |
| `avg_entry_price` | float > 0 | цена ExecutionPrice открытия; не пересчитывается (PD-2/PD-5) |
| `accrued_entry_fee` | float ≥ 0 | НЕПОГАШЕННАЯ entry fee, ожидающая включения в результат закрытия: начисляется при OPENED, вычитается из realized РОВНО ОДИН раз при CLOSED и обнуляется погашением; после RESET_CLEARING СОХРАНЯЕТСЯ (неразрешённый остаток в pre-reset снимке); отсутствие в политике → ConfigError (CORRECTION-3) |
| `realized_pnl` | float | кумулятив по CLOSED-переходам вхождения; v1: один член (gross − обе комиссии) |
| `fees_paid_total` | float ≥ 0 | ИСТОРИЧЕСКАЯ сумма фактически начисленных комиссий за весь жизненный цикл вхождения (никогда не уменьшается): +entry_fee при OPENED, +exit_fee_amount при CLOSED; при RESET_CLEARING СОХРАНЯЕТСЯ (исторический факт; без повторного начисления и без двойного списания — CORRECTION-3); восстановляется replay/recover бит-в-бит |
| `status` | str {FLAT*, OPEN, CLOSED, CLEARED} | *FLAT — статус slot; вхождение: OPEN/CLOSED/CLEARED (PD-11) |
| `closed_by` | str {SIGNAL, RESET_CLEARING} \| None | None для OPEN |
| `pnl_unresolved` | bool | True только для CLEARED (PD-11) |
| `opened_event_anchor` | Mapping | {event_id, event_type, sequence_number, stream_epoch, state_version_after, event_time} |
| `closed_event_anchor` | Mapping \| None | якорь закрытия (SIGNAL или ResetNotice) |
| `opened_signal_sha256` / `closed_signal_sha256` | str hex64 \| None | родословная |
| `opened_verdict_sha256` / `closed_verdict_sha256` | str hex64 \| None | родословная |
| `opened_execution_price_sha256` / `closed_execution_price_sha256` | str hex64 \| None | provenance цены (PD-6); closed=None при CLEARED |
| `last_decision_sha256` | str hex64 | последнее применившее решение |
| `position_config_sha256` | str hex64 | identity политики (N-22) |

Валидация: hex64 — regex; NaN/±Infinity запрещены; `status=CLOSED ⇒
closed_*` не None, `pnl_unresolved=False`, `accrued_entry_fee == 0`
(погашено), `fees_paid_total == entry_fee + exit_fee_amount`;
`status=CLEARED ⇒ closed_by=RESET_CLEARING,
pnl_unresolved=True, closed_execution_price_sha256=None,
accrued_entry_fee == fees_paid_total == entry_fee_amount (сохранены,
нереализованы)`; `status=OPEN ⇒ accrued_entry_fee ==
fees_paid_total == entry_fee_amount`;
`remaining_qty ≤ opened_qty`; deep-frozen.

## 4. PositionTransition — переход (DC-7 детализация)

### 4.1. Закрытый словарь `POSITION_TRANSITION_KINDS` (v1.2 — PD-2/PD-5/PD-11/PD-15/PD-17)

| kind | Изменяет состояние | State-registry | Смысл |
|---|---|---|---|
| `OPENED` | ДА | ДА | открытие вхождения (ENTRY при FLAT; qty/цена/направление из политики+ExecutionPrice; начисление accrued_entry_fee И fees_paid_total += entry_fee; БЕЗ realized-результата) |
| `CLOSED` | ДА | ДА | полное закрытие по EXIT (весь остаток; realized = gross − обе комиссии — Блокер №3) |
| `RESET_CLEARING` | ДА | ДА | служебное закрытие по ResetNotice БЕЗ цены/комиссии/PnL; pnl_unresolved=True (PD-11) |
| `ENTRY_IGNORED_POSITION_OPEN` | НЕТ | НЕТ (diagnostic dedup) | ENTRY при OPEN — игнорируется, состояние не меняется (PD-2) |
| `EXIT_IGNORED_NO_POSITION` | НЕТ | НЕТ (diagnostic dedup) | EXIT при FLAT — диагностический no-op (PD-18) |
| `EXECUTION_PRICE_REJECTED` | НЕТ | НЕТ (diagnostic dedup) | цена отсутствует/невалидна/причинность нарушена — переход отклонён (PD-6/PD-15) |
| `POSITION_DATA_UNAVAILABLE` | НЕТ | НЕТ (diagnostic dedup) | direction/qty недоступны (PD-3/PD-4/PD-15) |
| `UNSUPPORTED_OPERATION` | НЕТ | НЕТ (diagnostic dedup) | неподдерживаемая v1 операция (partial/increase) — явное отклонение (PD-5) |

INCREASED/DECREASED — **UNSUPPORTED_IN_V1** (PD-5); `REJECTED_DUPLICATE`
не существует (повтор применённого → PositionStateError — PD-17).

### 4.2. Поля перехода

| Поле | Тип | Правило |
|---|---|---|
| `transition_sha256` | str hex64 | identity (§2) |
| `transition_kind` | str §4.1 | закрытый словарь |
| `runtime_instance_id`, `execution_run_id`, `instrument_id` | str | slot/scope |
| `definition_sha256`, `profile_hash` | str hex64 | slot-ключ |
| `position_id` | str hex64 | производный (§3); slot-level диагностик — `position_key_sha256` |
| `position_seq` | int \| None | None для slot-level диагностик |
| `decision_sha256`, `signal_sha256`, `verdict_sha256` | str hex64 | родословная N-15 |
| `event_id`, `event_type`, `sequence_number`, `stream_epoch`, `state_version_after` | как DC-5 | привязка к событию |
| `before_state` / `after_state` | Mapping \| None | {status, remaining_qty, avg_entry_price, accrued_entry_fee, fees_paid_total, realized_pnl} |
| `qty_delta` | float \| None | signed Δ; None для диагностических |
| `price` | float > 0 \| None | ТОЛЬКО из ExecutionPrice (PD-6); None для диагностических и RESET_CLEARING |
| `price_basis` | str \| None | v1: OWNER_EXPLICIT — единственный |
| `execution_price_sha256` | str hex64 \| None | provenance (полный объект — в payload) |
| `fees_amount` | float ≥ 0 \| None | OPENED: entry_fee_amount (начисление); CLOSED: exit_fee_amount; RESET_CLEARING/диагностики: None |
| `realized_pnl_delta` | float \| None | ТОЛЬКО CLOSED: gross − accrued_entry_fee − exit_fee_amount; None для OPENED/RESET_CLEARING/диагностик |
| `pnl_unresolved` | bool | True только RESET_CLEARING |
| `position_policy_version` | str | метка владельца |
| `position_config_sha256` | str hex64 | N-22 |
| `data_unavailable_reason` / `rejection_reason` | str \| None | закрытые словари (PD-15; PD-5) |
| `watermark_after` | Mapping | {applied: (epoch, version) \| None, confirmed: (epoch, version) \| "OPEN", reset_version_anchor: int \| None} — watermark'ы и якорь сброса A на момент перехода (PD-20; CORRECTION-1: confirmed="OPEN" — эпоха открыта, обычных подтверждений ещё нет; первое событие эпохи == A+2 ТОЛЬКО в сценарии A — H7_3_3_RESET_VERSION_TRACE §5.1; сценарий B — K+1 от восстановленного watermark, H.7.3.4) |
| `processing_timestamp` | str \| None | НЕ-identity (V-9=B) |

Правила (нарушение → `PositionEvaluationError`): диагностические
kinds: `before_state == after_state`, `qty_delta is None`,
`price is None`; `OPENED`: before_state=None,
after.accrued_entry_fee == entry_fee_amount,
after.fees_paid_total == entry_fee_amount, realized_pnl_delta is
None; `CLOSED`: after.status == CLOSED, after.remaining_qty == 0,
after.accrued_entry_fee == 0 (погашено),
after.fees_paid_total == entry_fee_amount + exit_fee_amount (CORRECTION-3),
realized_pnl_delta == gross − fees_paid_total;
realized_pnl_delta == gross − entry − exit fees (Блокер №3);
`RESET_CLEARING`: price=None, fees_amount=None,
realized_pnl_delta=None, after.status == CLEARED,
pnl_unresolved=True.

## 5. VP-5 ExecutionPrice / VP-6 ReferencePrice / VP-1 MarketDataView

Полные контракты — `EXECUTION_PRICE_PROVENANCE_CONTRACT.md` (редакция
H.7.3.2). Сводка:

* **ExecutionPrice** — единственная цена переходов OPENED/CLOSED;
  OWNER_EXPLICIT; поля: price, price_basis, source, price_time+
  time_policy, stream_epoch, state_version, event_id,
  sequence_number, signal_decision_sha256, **price_source_policy**
  {SAME_EVENT_LATER_POINT, LATER_EVENT}, causality_token,
  slippage, normalization, execution_price_sha256. Причинность
  проверяется ТОЛЬКО по якорям сигнала (БЕЗ watermark-зависимости —
  Блокер №2).
* **ReferencePrice** — mark для снимков; никогда не цена перехода.
* **MarketDataView** — ТОЛЬКО диагностический контекст; VPM НЕ
  выбирает из него цену; неполнота фотографируется, не заполняется.

## 6. PositionOperationPolicy (VP-2) — frozen-данные владельца

| Блок | Содержание | Решение |
|---|---|---|
| `position_policy_version` | str (непустой) | метка владельца |
| `direction_policy` | {mode: OWNER_MAPPING, mappings, direction_policy_version} | PD-3 |
| `quantity_policy` | {mode: OWNER_FIXED_VALUE \| OWNER_MAPPING, fixed_value \| mappings, quantity_policy_version} | PD-4 |
| `price_policy` | {basis: OWNER_EXPLICIT, provider_versions: [str]} | PD-6 |
| `precision_policy` | {rounding: NONE, tick_size, price_precision, precision_policy_version} | PD-7 |
| `fees_policy` | {mode: PER_TRANSITION_AMOUNT, entry_fee_amount: float ≥ 0 (ОБЯЗАТЕЛЬНО), exit_fee_amount: float ≥ 0 (ОБЯЗАТЕЛЬНО), fee_policy_version} | PD-8: обе суммы обязательны; отсутствие ≠ 0 → ConfigError; учёт — начисление entry при OPENED, погашение в CLOSED (ACCOUNTING §2) |
| `units_policy` | {quantity_unit, price_currency, value_unit, units_policy_version} | PD-12 |
| `open_position_policy` | {mode: ENTRY_IGNORED_POSITION_OPEN} | PD-2 |
| `reset_clearing_policy` | {mode: WITHOUT_REALIZATION} | PD-11 |
| `valuation_policy` | {exposure_basis: MARK_PRICE, scope: RUNTIME_INSTANCE, flat_exposure: ZERO_WHEN_CONFIRMED} | PD-10 |
| `period_policy` | {period: STREAM_EPOCH, streak_rules: {LOSS: INCREMENT, WIN: RESET_TO_ZERO, BREAKEVEN: UNCHANGED, RESET_CLEARING: UNCHANGED}} | PD-14 |
| `position_config_sha256` | str hex64 | canonical_sha256(payload без самого поля) |

Правила: неполная/некорректная политика → `PositionConfigError`
при конструировании (fail-closed); frozen; смена policy_sha256 при
непустом state-registry эпохи → `PositionConfigError` (PD-17).

## 7. PositionView / PortfolioView (VP-4)

### 7.1. PositionView (одно вхождение)

`position_id`, `direction`, `status`, `opened_qty`, `remaining_qty`,
`avg_entry_price`, `accrued_entry_fee`, `fees_paid_total`, `realized_pnl`,
`opened_event_anchor`, `stream_epoch`, `last_transition_anchor`,
`pnl_unresolved`, `closed_by`.

### 7.2. PortfolioView (экземпляр; вход для адаптера RiskContext)

| Поле | Тип | Раздел H7.2.3 | Правило |
|---|---|---|---|
| `active_positions_count` | int | PORTFOLIO_POSITIONS | 0 или 1 (PD-2); всегда определено |
| `instrument_positions_count` | int | PORTFOLIO_POSITIONS | scope экземпляра (PD-10) |
| `instrument_exposure` | float \| None | INSTRUMENT_EXPOSURE | remaining_qty × mark × sign; None без валидного mark |
| `total_exposure` | float \| None | TOTAL_EXPOSURE | Σ по инструментам инстанса; None при несовместимых единицах/missing mark |
| `period_pnl` | float | CUMULATIVE_RESULT | Σ realized_pnl_delta CLOSED-переходов текущей эпохи (обе комиссии внутри delta — Блокер №3); всегда определено |
| `consecutive_losses` | int | CONSECUTIVE_LOSSES | правила PD-14 |
| `unrealized_pnl` | float \| None | — (диагностика; PD-9) | только при валидном mark; формула с обеими комиссиями (ACCOUNTING §3) |
| `freshness` | Mapping | — | {stream_epoch, confirmed_watermark: (epoch, version) \| "OPEN", applied_watermark: (epoch, version) \| None, reset_version_anchor: int \| None, reset_seen: bool} — якоря PD-20 (CORRECTION-1: confirmed="OPEN" до первого события эпохи; первое событие == A+2 ТОЛЬКО в сценарии A; сценарий B — K+1 от восстановленного watermark) |
| `completeness` | Mapping | — | закрытый словарь причин {MARK_NOT_PROVIDED, MARK_STALE, MARK_EPOCH_MISMATCH, UNITS_INCOMPATIBLE, NO_OPEN_POSITION, PNL_UNRESOLVED_PRESENT} |

Инварианты: значение либо надёжно вычислено, либо None с причиной
(никогда ноль вместо missing); `period_pnl`/
`consecutive_losses` — всегда определены; `pnl_unresolved`-вхождения
не влияют на них, но отражаются в completeness.

## 8. PositionJournal — записи (VP-3)

| Поле | Тип | Правило |
|---|---|---|
| `record_index` | int | монотонный сквозной |
| `kind` | str, закрытый словарь | `transition` \| `position_data_violation` \| `position_evaluation_error` \| `position_reset_observation` \| `protocol_violation` \| `position_recovery_completed` |
| `source` | str | SIGNAL \| RESET \| EVALUATION \| PROTOCOL \| RECOVERY |
| `runtime_instance_id` | str \| None | None только для безынстансных дефектов сборки |
| `event_time` | str \| None | verbatim из данных (V-9=B) |
| `payload` | Mapping (frozen) | полный as_dict() перехода/диагностики (RESET_CLEARING — с pre-reset снимком, включая accrued_entry_fee и fees_paid_total) |
| `record_sha256` | str hex64 | canonical {record_index, kind, source, runtime_instance_id, event_time, payload} [ФАКТ-прецедент journal.py:121-129] |
| `processing_timestamp` | str \| None | НЕ-identity (V-9=B) |

API (прецеденты [ФАКТ]): append, all_records, journal_for, count,
count_for, digest, digest_for. RESET журнал НЕ очищает [ФАКТ
DC-2(б)]. `protocol_violation`-reasons H.7.3.2: {GAP_DETECTED,
OUT_OF_ORDER, EPOCH_MISMATCH, BASELINE_UNRESOLVED,
PREFIX_NOT_CONFIRMED, WATERMARK_INCONSISTENT} (PROTOCOL-протокол §5).

## 9. Словари H.7.3.2 (закрытые)

* `POSITION_TRANSITION_KINDS` — §4.1 (8 значений v1.2).
* `POSITION_STATUS_VALUES` — {FLAT, OPEN, CLOSED, CLEARED} (PD-11).
* `POSITION_DIRECTION_VALUES` — {LONG, SHORT} (PD-3).
* `PRICE_BASIS_VALUES` — {OWNER_EXPLICIT} (PD-6).
* `PRICE_SOURCE_POLICY_VALUES` — {SAME_EVENT_LATER_POINT,
  LATER_EVENT} (H.7.3.2; provenance-контракт §3.4).
* `POSITION_DATA_UNAVAILABLE_REASONS` — {PRICE_UNAVAILABLE,
  PRICE_STALE, PRICE_EPOCH_MISMATCH, PRICE_SIGNAL_MISMATCH,
  PRICE_CAUSALITY_REJECTED, PRICE_VALIDATION_FAILED,
  PRICE_PRECISION_MISMATCH, DIRECTION_UNAVAILABLE,
  QUANTITY_UNAVAILABLE, MARK_UNAVAILABLE} (PD-15; H.7.3.2:
  PRICE_CAUSALITY_REJECTED заменил PRICE_STALE-класс нарушений
  причинности — stale-семантика без watermark-верхней границы
  устарела).
* `UNSUPPORTED_OPERATION_REASONS` — {PARTIAL_CLOSE_UNSUPPORTED,
  INCREASE_UNSUPPORTED, PARTIAL_EXECUTION_UNSUPPORTED,
  QUANTITY_DISTRIBUTION_UNSUPPORTED} (PD-5).
* `PORTFOLIO_VIEW_COMPLETENESS_REASONS` — §7.2.
* `POSITION_JOURNAL_KINDS` — §8.
* `FORBIDDEN_PRICE_FALLBACKS` — {LAST_KNOWN_PRICE,
  PREVIOUS_CANDLE_CLOSE, CURRENT_CANDLE_CLOSE,
  ARBITRARY_MARKET_DATA_VIEW, ZERO_PRICE, PREVIOUS_OPERATION_PRICE}
  (PD-6).
* `FORBIDDEN_QUANTITY_SOURCES` — {CANDLE_VOLUME, ACCOUNT_BALANCE,
  CAPITAL_PERCENT, RISK_PER_TRADE, ATR, VOLATILITY, STOP_SIZE,
  COMPUTED_METRIC} (PD-4).
* `STREAK_OUTCOME_VALUES` — {LOSS, WIN, BREAKEVEN, RESET_CLEARING}
  (PD-14).
* `PROTOCOL_VIOLATION_REASONS` — {GAP_DETECTED, OUT_OF_ORDER,
  EPOCH_MISMATCH, BASELINE_UNRESOLVED, PREFIX_NOT_CONFIRMED,
  WATERMARK_INCONSISTENT} (PD-20; H.7.3.2: +BASELINE_UNRESOLVED;
  OUT_OF_ORDER — только для аномалий ниже confirmed при
  идемпотентном no-op-повторе — см. PROTOCOL §5 F-2/F-3).

Расширение любого словаря — отдельное решение владельца.

## 10. Отличия от H.7.3.1 (сводка; полное обоснование — H7_3_2_CORRECTION_REPORT)

| Аспект | H.7.3.1 | H.7.3.2 (коррекция) | Блокер |
|---|---|---|---|
| watermark после RESET | (epoch_after, 0); первый advance «1» | H.7.3.2: baseline = A−1, первый advance = A (НЕВЕРНО — A потреблён сбросом); **H.7.3.3 (CORRECTION-1)**: reset_version_anchor = A = ResetNotice.state_version_after; первое событие эпохи == A+2 РОВНО (обязательный initialize потребляет A+1, эпоху сохраняет — доказано кодом/тестами/трассировкой: H7_3_3_RESET_VERSION_TRACE); confirmed="OPEN" до первого события; BASELINE_UNRESOLVED-ветка сохранена | №1 → CORRECTION-1 |
| причинность цены | state_version ≤ confirmed_watermark_after_S (цикл) | только якоря сигнала + price_source_policy {SAME_EVENT_LATER_POINT, LATER_EVENT}; watermark'и удалены из проверки | №2 |
| протокол подтверждения | advance + confirm_transition_applied | единый advance() (подтверждение до контекста); applied продвигается apply(); повторный advance — идемпотентный no-op | №2 |
| entry fee | вычиталась только exit в realized | accrued_entry_fee на позиции (OPENED); realized = gross − entry − exit (обе, РОВНО один раз; погашение при CLOSED); **H.7.3.3 (CORRECTION-3)**: разделены accrued_entry_fee (непогашенная), fees_paid_total (историческая сумма, никогда не уменьшается; сохраняется при RESET_CLEARING) и exit_fee_amount (конкретного перехода); fees_paid удалён | №3 → CORRECTION-3 |
| VirtualPosition | без accrued_entry_fee | + accrued_entry_fee (валидация: CLOSED ⇒ 0) | №3 |
| watermark_after | {applied, confirmed} | + reset_version_anchor (A); confirmed допускает "OPEN" | CORRECTION-1 |
| recovery-гейт | — | H.7.3.4: согласование H3 restored (K, эпоха, identity) ↔ VPM journal (J) — ТОЧНОЕ равенство K == J при совпадении identity/epoch; J≠K → fail-closed (без автоподгонки); статус RECOVERY_CONSISTENCY_UNPROVEN; данные через публичные state_snapshot()/recover() | CORRECTION-2 H.7.3.4 |
| словарь причин цены | PRICE_STALE-класс | + PRICE_CAUSALITY_REJECTED (точная семантика) | №2 |
| словарь protocol_violation | 5 причин | + BASELINE_UNRESOLVED | №1 |
