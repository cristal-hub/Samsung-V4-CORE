# SAMSUNG V4 — STAGE H.7.3.1
# DATA_CONTRACTS_H7_3 — КОНТРАКТЫ ДАННЫХ VIRTUAL POSITION MANAGER

**Дата:** 2026-12-02 (редакция H.7.3.1 — Architecture Decision
Resolution & Consistency Finalization; DOCUMENTATION ONLY /
ARCHITECTURE ONLY — только документы; ноль кода, ноль тестов).
**База:** `1237f7e62176250809e82dee9fe887dfb92bdfdd`.
**Статус:** контракты детализируют DC-7 (`DATA_CONTRACTS.md` §9
H.6.2 [ФАКТ документа]) с учётом РЕШЁННЫХ решений владельца
PD-1…PD-20 (H.7.3.1; протокол — `H7_3_1_OWNER_DECISIONS.md`).
Открытые решения V-1…V-7/V-10 (H.6.2) закрыты в части H.7.3
решениями PD-1…PD-20; формальное снятие V-x — в реестре владельца.
Ценовые контракты — `EXECUTION_PRICE_PROVENANCE_CONTRACT.md`;
протокол порядка — `EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md`.
Конвенции наследуются [ФАКТ]: deep-frozen объекты; canonical_json/
canonical_sha256 (sort_keys, allow_nan=False); JSON-безопасные
значения; закрытые словари; время — только event-time из данных;
processing timestamp — НЕ-identity (V-9=B [ПРИНЯТО ВЛАДЕЛЬЦЕМ]);
`<layer>_config_sha256` (N-22).

---

## 1. Сводка контрактов H.7.3.1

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
ResetNotice [ФАКТ H7.0 notices.py:108-115]. VPM НЕ создаёт объектов
DC-1/DC-3/DC-4/DC-8/DC-9.

## 2. Родословная (N-15) — обязательная цепочка

```
transition_sha256 → verdict_sha256 → signal_sha256 → decision_sha256
     (+ event_id/event_type/sequence_number/stream_epoch/state_version_after
      + position_config_sha256 + execution_price_sha256)
```

* `decision_sha256` — ключ state-registry [ФАКТ DC-7: «ровно один
  раз на decision_sha256»]; `event_id` — provenance.
* VPM ВЕРИФИЦИРУЕТ self-hash DC-5 (`signal_sha256`) и DC-6
  (`verdict_sha256`) и связку `verdict.signal_sha256 ==
  signal.signal_sha256` (защита глубины; прецедент Reader [ФАКТ
  events.py:149-176]); хеши upstream не пересчитывает для замены.
* `transition_sha256 = canonical_sha256(identity_payload)` — payload
  всех полей перехода, кроме самого `transition_sha256` и
  `processing_timestamp` (V-9=B; прецедент decision_sha256 [ФАКТ
  decision_model.py:481-490]). Processing timestamp в identity
  отсутствует (PD-19).

## 3. VirtualPosition — модель вхождения

Frozen dataclass; снимок вхождения на момент события. Обоснования —
`VIRTUAL_POSITION_MODEL.md`.

| Поле | Тип | Правило (H7.3.1) |
|---|---|---|
| `position_id` | str hex64 | `canonical_sha256({runtime_instance_id, execution_run_id, instrument_id, definition_sha256, profile_hash, stream_epoch, position_seq})` (PD-1; rid включён явно) |
| `runtime_instance_id` | str | scope экземпляра |
| `execution_run_id`, `instrument_id`, `definition_sha256`, `profile_hash` | str | slot-ключ (зеркало H.3 [ФАКТ manager.py:194-195]) |
| `stream_epoch` | int ≥ 1 | эпоха вхождения |
| `position_seq` | int ≥ 1 | номер вхождения внутри (rid, stream_epoch); инкремент на каждом OPENED |
| `direction` | str {LONG, SHORT} | ТОЛЬКО из direction_policy OWNER_MAPPING (PD-3); автопредположение запрещено |
| `opened_qty` | float > 0, конечное | из quantity_policy (PD-4); bool/NaN/±Inf запрещены |
| `remaining_qty` | float ≥ 0 | v1: == opened_qty до закрытия; 0 после CLOSED/CLEARED (partial нет — PD-5) |
| `avg_entry_price` | float > 0 | цена ExecutionPrice открытия; v1 без INCREASED — не пересчитывается (PD-2/PD-5) |
| `realized_pnl` | float | кумулятив по CLOSED-переходам вхождения; v1: один член (PD-5) |
| `fees_paid` | float ≥ 0 | Σ fees_amount (entry+exit из политики; PD-8) |
| `status` | str {FLAT*, OPEN, CLOSED, CLEARED} | *FLAT — статус slot; вхождение: OPEN/CLOSED/CLEARED (PD-11: CLEARED ≠ «обычная закрытая») |
| `closed_by` | str {SIGNAL, RESET_CLEARING} \| None | None для OPEN |
| `pnl_unresolved` | bool | True только для CLEARED (PD-11) |
| `opened_event_anchor` | Mapping | {event_id, event_type, sequence_number, stream_epoch, state_version_after, event_time} |
| `closed_event_anchor` | Mapping \| None | якорь закрытия (SIGNAL или ResetNotice: event_id nullable при trigger="api" [ФАКТ notices.py:134-143]) |
| `opened_signal_sha256` / `closed_signal_sha256` | str hex64 \| None | родословная |
| `opened_verdict_sha256` / `closed_verdict_sha256` | str hex64 \| None | родословная |
| `opened_execution_price_sha256` / `closed_execution_price_sha256` | str hex64 \| None | provenance цены (PD-6); closed=None при CLEARED |
| `last_decision_sha256` | str hex64 | последнее применившее решение |
| `position_config_sha256` | str hex64 | identity политики (N-22) |

Валидация: hex64 — regex; NaN/±Infinity запрещены; `status=CLOSED ⇒
closed_*` не None и `pnl_unresolved=False`; `status=CLEARED ⇒
closed_by=RESET_CLEARING, pnl_unresolved=True,
closed_execution_price_sha256=None`; `remaining_qty ≤ opened_qty`;
`direction` из закрытого словаря; deep-frozen.

## 4. PositionTransition — переход (DC-7 детализация)

### 4.1. Закрытый словарь `POSITION_TRANSITION_KINDS` (v1 — УТВЕРЖДЕНО PD-2/PD-5/PD-11/PD-15/PD-17)

| kind | Изменяет состояние | State-registry | Смысл |
|---|---|---|---|
| `OPENED` | ДА | ДА | открытие вхождения (ENTRY при FLAT; qty/цена/направление из политики+ExecutionPrice) |
| `CLOSED` | ДА | ДА | полное закрытие по EXIT (v1 — весь остаток; PD-5) |
| `RESET_CLEARING` | ДА | ДА | служебное закрытие по ResetNotice БЕЗ цены/комиссии/PnL; pnl_unresolved=True (PD-11) |
| `ENTRY_IGNORED_POSITION_OPEN` | НЕТ | НЕТ (diagnostic dedup) | ENTRY при OPEN — игнорируется, состояние не меняется (PD-2) |
| `EXIT_IGNORED_NO_POSITION` | НЕТ | НЕТ (diagnostic dedup) | EXIT при FLAT — диагностический no-op (PD-18) |
| `EXECUTION_PRICE_REJECTED` | НЕТ | НЕТ (diagnostic dedup) | ExecutionPrice отсутствует/невалидна/устарела/чужая — переход отклонён (PD-6/PD-15) |
| `POSITION_DATA_UNAVAILABLE` | НЕТ | НЕТ (diagnostic dedup) | обязательные данные владельца (direction/qty) недоступны (PD-3/PD-4/PD-15) |
| `UNSUPPORTED_OPERATION` | НЕТ | НЕТ (diagnostic dedup) | неподдерживаемая в v1 операция (partial close/increase/распределение) — явное отклонение (PD-5) |

Примечания: (1) INCREASED/DECREASED из DC-7-заготовки H.6.2 —
**UNSUPPORTED_IN_V1** (PD-5): не входят в словарь v1; появление
такой операции от downstream → `UNSUPPORTED_OPERATION` с reason
из `UNSUPPORTED_OPERATION_REASONS`. (2) `REJECTED_DUPLICATE` не
существует: повтор применённого решения — `PositionStateError`
(PD-17, зеркало H7.2.3 RiskGateStateError). (3) Имена H.7.3.0
`REJECTED_ENTRY_OPEN_POSITION`/`REJECTED_SIGNAL_WITHOUT_POSITION`
переименованы в соответствии с PD-2/PD-18.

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
| `before_state` / `after_state` | Mapping \| None | {status, remaining_qty, avg_entry_price, realized_pnl, fees_paid}; None-правила ниже |
| `qty_delta` | float \| None | signed Δ; None для диагностических |
| `price` | float > 0 \| None | ТОЛЬКО из ExecutionPrice (PD-6); None для диагностических и RESET_CLEARING |
| `price_basis` | str \| None | v1: OWNER_EXPLICIT — единственный (PD-6) |
| `execution_price_sha256` | str hex64 \| None | provenance (полный объект ExecutionPrice — в payload) |
| `fees_amount` | float ≥ 0 \| None | из fees_policy (PD-8); None для RESET_CLEARING и диагностик |
| `realized_pnl_delta` | float \| None | только CLOSED; None для OPENED/RESET_CLEARING/диагностик |
| `pnl_unresolved` | bool | True только RESET_CLEARING |
| `position_policy_version` | str | метка владельца |
| `position_config_sha256` | str hex64 | N-22 |
| `data_unavailable_reason` / `rejection_reason` | str \| None | закрытые словари (PD-15; PD-5) |
| `watermark_after` | Mapping | {applied: (epoch, version) \| None, confirmed: (epoch, version)} — watermark'ы на момент перехода (PD-20) |
| `processing_timestamp` | str \| None | НЕ-identity (V-9=B) |

Правила (нарушение → `PositionEvaluationError` — дефект сборки):
диагностические kinds: `before_state == after_state`, `qty_delta is
None`, `price is None`; `OPENED`: before_state=None; `CLOSED`:
after.status == CLOSED, after.remaining_qty == 0,
realized_pnl_delta не None; `RESET_CLEARING`: price=None,
fees_amount=None, realized_pnl_delta=None, after.status == CLEARED,
pnl_unresolved=True.

## 5. VP-5 ExecutionPrice / VP-6 ReferencePrice / VP-1 MarketDataView

Полные контракты — `EXECUTION_PRICE_PROVENANCE_CONTRACT.md`. Сводка:

* **ExecutionPrice** — единственная цена переходов OPENED/CLOSED;
  OWNER_EXPLICIT; поля: price, price_basis, source, price_time+
  time_policy, stream_epoch, state_version, event_id,
  sequence_number, signal_decision_sha256, causality_token,
  slippage, normalization, execution_price_sha256. Причинность —
  §3 provenance-контракта + PD-20-протокол.
* **ReferencePrice** — mark для снимков (unrealized/exposure);
  никогда не цена перехода (PD-9).
* **MarketDataView** (справочный): {stream_epoch, state_version,
  last_price, last_bar, source} — ТОЛЬКО диагностический контекст;
  VPM НЕ выбирает из него цену (PD-6); неполнота фотографируется,
  не заполняется (PD-15).

## 6. PositionOperationPolicy (VP-2) — frozen-данные владельца

| Блок | Содержание | Решение |
|---|---|---|
| `position_policy_version` | str (непустой) | метка владельца |
| `direction_policy` | {mode: OWNER_MAPPING, mappings: {slot-scope → LONG\|SHORT}, direction_policy_version} | PD-3: только явный mapping; LONG_ONLY-режим удалён; отсутствие/противоречие → позиция не открывается |
| `quantity_policy` | {mode: OWNER_FIXED_VALUE \| OWNER_MAPPING, fixed_value \| mappings, quantity_policy_version}; `FORBIDDEN_QUANTITY_SOURCES` — документируемый запрет | PD-4: только явные значения; candle volume/balance/capital%/risk-per-trade/ATR/volatility/stop size/расчётные — запрещены |
| `price_policy` | {basis: OWNER_EXPLICIT, provider_versions: [str]} | PD-6: единственный базис; доверенные provider-метки |
| `precision_policy` | {rounding: NONE, tick_size: float>0 \| None, price_precision: int \| None, precision_policy_version} | PD-7: NONE; несоответствие → отклонение; нормализация — только upstream с provenance |
| `fees_policy` | {mode: PER_TRANSITION_AMOUNT, entry_fee_amount: float ≥ 0 (обязательное), exit_fee_amount: float ≥ 0 (обязательное), fee_policy_version} | PD-8: явные суммы; отсутствие поля ≠ 0 → ConfigError; явный 0 допустим |
| `units_policy` | {quantity_unit: str, price_currency: str, value_unit: str, units_policy_version} | PD-12: явные единицы в policy scope; без конвертации; несовместимость → агрегат недоступен |
| `open_position_policy` | {mode: ENTRY_IGNORED_POSITION_OPEN} | PD-2: единственный режим v1 (pyramid удалён) |
| `reset_clearing_policy` | {mode: WITHOUT_REALIZATION} | PD-11: без цены/комиссии/PnL; pnl_unresolved |
| `valuation_policy` | {exposure_basis: MARK_PRICE, scope: RUNTIME_INSTANCE, flat_exposure: ZERO_WHEN_CONFIRMED} | PD-10 |
| `period_policy` | {period: STREAM_EPOCH, streak_rules: {LOSS: INCREMENT, WIN: RESET_TO_ZERO, BREAKEVEN: UNCHANGED, RESET_CLEARING: UNCHANGED}} | PD-14 |
| `position_config_sha256` | str hex64 | canonical_sha256(payload без самого поля); верифицируется при конструировании |

Правила: неполная/некорректная политика → `PositionConfigError`
при конструировании (fail-closed; прецедент Q-1 [ФАКТ H.6]);
политика frozen; смена policy_sha256 при непустом state-registry
эпохи → `PositionConfigError` (PD-17); FORBIDDEN-словари —
документируемые запреты (реализация не содержит перечисленных
механизмов; проверка — ROADMAP группа F).

## 7. PositionView / PortfolioView (VP-4)

### 7.1. PositionView (одно вхождение)

`position_id`, `direction`, `status`, `opened_qty`, `remaining_qty`,
`avg_entry_price`, `realized_pnl`, `fees_paid`, `opened_event_anchor`,
`stream_epoch`, `last_transition_anchor`, `pnl_unresolved`,
`closed_by`.

### 7.2. PortfolioView (экземпляр; вход для адаптера RiskContext)

| Поле | Тип | Раздел H7.2.3 | Правило |
|---|---|---|---|
| `active_positions_count` | int | PORTFOLIO_POSITIONS | 0 или 1 (PD-2); 0 при FLAT — истинное значение |
| `instrument_positions_count` | int | PORTFOLIO_POSITIONS | scope экземпляра (PD-10) |
| `instrument_exposure` | float \| None | INSTRUMENT_EXPOSURE | remaining_qty × mark × sign; None без валидного mark (PD-10) |
| `total_exposure` | float \| None | TOTAL_EXPOSURE | Σ по инструментам инстанса; None при несовместимых единицах (PD-12) или missing mark |
| `period_pnl` | float | CUMULATIVE_RESULT | Σ realized CLOSED-переходов текущей эпохи (PD-14); RESET_CLEARING не входит; всегда вычислимо (0 — истинное значение новой эпохи) |
| `consecutive_losses` | int | CONSECUTIVE_LOSSES | правила PD-14 (LOSS/WIN/BREAKEVEN/RESET_CLEARING) |
| `unrealized_pnl` | float \| None | — (диагностика; PD-9) | только при валидном mark; иначе None + причина |
| `freshness` | Mapping | — | {stream_epoch, confirmed_watermark: (epoch, version), applied_watermark: (epoch, version) \| None, reset_seen: bool} — якоря PD-20 |
| `completeness` | Mapping | — | закрытый словарь причин {MARK_NOT_PROVIDED, MARK_STALE, MARK_EPOCH_MISMATCH, UNITS_INCOMPATIBLE, NO_OPEN_POSITION, PNL_UNRESOLVED_PRESENT} |

Инварианты: каждое значение — либо надёжно вычислено, либо None с
причиной (никогда ноль вместо missing — PD-9/PD-10/PD-15);
RiskContext-разделы из этого view строит адаптер (PD-16);
`period_pnl`/`consecutive_losses` — всегда определены (собственное
состояние, не None): `pnl_unresolved`-вхождения НЕ влияют на них
(PD-11/PD-14), но отражаются в completeness (PNL_UNRESOLVED_PRESENT)
для диагностики адаптера.

## 8. PositionJournal — записи (VP-3)

| Поле | Тип | Правило |
|---|---|---|
| `record_index` | int | монотонный сквозной |
| `kind` | str, закрытый словарь | `transition` \| `position_data_violation` \| `position_evaluation_error` \| `position_reset_observation` \| `protocol_violation` \| `position_recovery_completed` |
| `source` | str | SIGNAL \| RESET \| EVALUATION \| PROTOCOL \| RECOVERY |
| `runtime_instance_id` | str \| None | None только для безынстансных дефектов сборки |
| `event_time` | str \| None | verbatim из данных (V-9=B) |
| `payload` | Mapping (frozen) | полный as_dict() перехода/диагностики |
| `record_sha256` | str hex64 | canonical {record_index, kind, source, runtime_instance_id, event_time, payload} [ФАКТ-прецедент journal.py:121-129] |
| `processing_timestamp` | str \| None | НЕ-identity (V-9=B) |

API (прецеденты [ФАКТ DecisionJournal/ReaderJournal]): append,
all_records, journal_for, count, count_for, digest, digest_for.
RESET журнал НЕ очищает [ФАКТ DC-2(б)]. Новые kind H.7.3.1:
`protocol_violation` (нарушения PD-20-протокола), 
`position_recovery_completed` (PD-13 recovery; source=RECOVERY).

## 9. Словари H.7.3.1 (закрытые; УТВЕРЖДЕНЫ решениями PD)

* `POSITION_TRANSITION_KINDS` — §4.1 (8 значений v1).
* `POSITION_STATUS_VALUES` — {FLAT, OPEN, CLOSED, CLEARED} (PD-11).
* `POSITION_DIRECTION_VALUES` — {LONG, SHORT} (PD-3).
* `PRICE_BASIS_VALUES` — {OWNER_EXPLICIT} (PD-6; единственный
  базис перехода v1).
* `POSITION_DATA_UNAVAILABLE_REASONS` — {PRICE_UNAVAILABLE,
  PRICE_STALE, PRICE_EPOCH_MISMATCH, PRICE_SIGNAL_MISMATCH,
  PRICE_VALIDATION_FAILED, PRICE_PRECISION_MISMATCH,
  DIRECTION_UNAVAILABLE, QUANTITY_UNAVAILABLE, MARK_UNAVAILABLE}
  (PD-15).
* `UNSUPPORTED_OPERATION_REASONS` — {PARTIAL_CLOSE_UNSUPPORTED,
  INCREASE_UNSUPPORTED, PARTIAL_EXECUTION_UNSUPPORTED,
  QUANTITY_DISTRIBUTION_UNSUPPORTED} (PD-5).
* `PORTFOLIO_VIEW_COMPLETENESS_REASONS` — §7.2 (PD-9/PD-10/PD-12).
* `POSITION_JOURNAL_KINDS` — §8 (PD-13/PD-20 расширения).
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
  EPOCH_MISMATCH, PREFIX_NOT_CONFIRMED, WATERMARK_INCONSISTENT}
  (PD-20).

Расширение любого словаря — отдельное решение владельца.

## 10. Отличия от H.7.3.0 (сводка; полный перечень — H7_3_1_OWNER_DECISIONS §2)

| Аспект | H.7.3.0 | H.7.3.1 (решения владельца) |
|---|---|---|
| базис цены перехода | CURRENT_BAR_CLOSE / LAST_PRICE / OWNER_EXPLICIT по политике | ТОЛЬКО OWNER_EXPLICIT через обязательный ExecutionPrice (PD-6) |
| kinds | 7 (вкл. INCREASED/DECREASED, REJECTED_*) | 8: без INCREASED/DECREASED (UNSUPPORTED_IN_V1); ENTRY_IGNORED_POSITION_OPEN / EXIT_IGNORED_NO_POSITION / EXECUTION_PRICE_REJECTED / UNSUPPORTED_OPERATION (PD-2/PD-5/PD-18) |
| статусы | {FLAT, OPEN, CLOSED} | + CLEARED (PD-11) |
| position_id payload | без явного rid | rid включён явно (PD-1) |
| fees | 3 режима | PER_TRANSITION_AMOUNT с обязательными явными суммами (PD-8) |
| direction | LONG_ONLY допустим | только OWNER_MAPPING (PD-3) |
| идемпотентность | один реестр | state-registry + diagnostic dedup (PD-17) |
| период/streak | рекомендации | правила PD-14 зафиксированы |
| units | метка владельца без структуры | units_policy с правилами совместимости (PD-12) |
| journal kinds | 4 | + protocol_violation, position_recovery_completed (PD-13/PD-20) |
