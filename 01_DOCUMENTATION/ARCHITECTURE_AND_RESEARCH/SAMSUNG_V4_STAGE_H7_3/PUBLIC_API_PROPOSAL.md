# SAMSUNG V4 — STAGE H.7.3
# PUBLIC_API_PROPOSAL — ПРЕДЛОЖЕНИЕ ПУБЛИЧНОГО API virtual_position/

**Дата:** 2026-12-03. ARCHITECTURE ONLY / DOCUMENTATION ONLY —
ПРЕДЛОЖЕНИЕ для ТЗ реализации (ноль кода в этой стадии).
**Прецеденты стиля:** advance-only API и экспорт «дословно через
__init__.py» (прецедент signal_interpretation/__init__.py,
risk_gate/__init__.py); keyword-only параметры; frozen dataclass с
валидацией при конструировании; закрытые словари.

---

## 1. Состав пакета (предложение)

```
virtual_position/
    __init__.py        — единственная точка импорта; bootstrap принятых
                         путей (decision_engine → decision_stream →
                         signal_interpretation → risk_gate ДО
                         собственных импортов; прецедент risk_gate)
    errors.py          — иерархия PositionError
    dictionaries.py    — закрытые словари (kinds, statuses, reasons)
    policy.py          — PositionOperationPolicy (VP-2) + валидация
    pricing.py         — ExecutionPrice (VP-5), ReferencePrice (VP-6),
                         MarketDataView (VP-1); причинность по якорям
    model.py           — VirtualPosition (DC-7/V), PositionTransition
                         (DC-7/T), PositionView, PortfolioView (VP-4)
    state_machine.py   — FSM слота/вхождений; guards 0–9
    journal.py         — PositionJournal (VP-3), append-only
    manager.py         — VirtualPositionManager: фасад
    tests/             — ТОЛЬКО в ТЗ реализации (в архитектурной
                         стадии запрещено)
```

## 2. Публичная поверхность VirtualPositionManager

```python
class VirtualPositionManager:
    def __init__(self, *, policy: PositionOperationPolicy,
                 journal: PositionJournal | None = None) -> None:
        """fail-closed: неполная/некорректная политика →
        PositionConfigError (вкл. ОБЯЗАТЕЛЬНЫЕ fees-суммы — их
        отсутствие ≠ 0, PD-8); политика frozen; position_config_sha256
        верифицируется. Пустой журнал → RECOVERED_EMPTY; непустой →
        UNRECOVERED (PD-13): до recover() операции недоступны."""

    def advance(self, runtime_instance_id: str, stream_epoch: int,
                state_version: int) -> None:
        """ЕДИНСТВЕННОЕ подтверждение обработки обычного события
        (без позиционного действия) — PD-20/CORRECTION-2.
        Первое событие после RESET (сценарий A; статус "OPEN"):
        v == reset_version_anchor + 2 РОВНО; далее v == confirmed + 1;
        сценарий B (после snapshot/restore): v == confirmed + 1 от
        ВОССТАНОВЛЕННОГО watermark (K+1 при K) — только после явного
        start() H.3 (подтверждённый ACTIVE) и успешного гейта
        RECOVERY_CONSISTENCY (RECOVERY_CONSISTENCY_PASSED);
        bootstrap эпохи 1: first-observation, нижняя граница v ≥ 2;
        v ≤ confirmed (та же эпоха) → идемпотентный no-op (без записи
        журнала); v > confirmed+1 (или v ≠ A+2 при открытии) →
        PositionStateError (GAP_DETECTED) + protocol_violation;
        чужая эпоха → PositionStateError (EPOCH_MISMATCH);
        BASELINE_UNRESOLVED → PositionStateError."""

    def apply(self, signal: SignalRecord, verdict: RiskVerdict,
              execution_price: ExecutionPrice | None, *,
              view: MarketDataView | None = None,
              processing_timestamp: str | None = None
              ) -> PositionTransition:
        """Guards 0–9 (все проверки ДО мутаций; PD-17).
        Требует verdict.allowed=True (иначе PositionStateError —
        DC-7 протокол); связка пары (signal_sha256/decision_sha256/
        signal_kind); confirmed == (signal.stream_epoch,
        signal.state_version_after) РОВНО (иначе PREFIX_NOT_CONFIRMED);
        decision_sha256 не в state-реестре.
        execution_price ОБЯЗАТЕЛЕН для OPENED/CLOSED (PD-6):
        валидация ТОЛЬКО по якорям сигнала (эпоха; привязка решения;
        state_version ≥ signal.state_version_after;
        price_source_policy) — БЕЗ зависимости от водяных знаков;
        отсутствие/невалидность → диагностический
        EXECUTION_PRICE_REJECTED (повтор разрешён; не исключение).
        Успешный state-changing переход двигает applied_watermark →
        (signal.stream_epoch, signal.state_version_after) РОВНО ОДИН
        РАЗ, внутри apply. Возвращает frozen PositionTransition."""

    def on_reset(self, notice: ResetNotice, *,
                 processing_timestamp: str | None = None
                 ) -> PositionTransition | None:
        """DC-2 (а)(б)(в): валидация эпохи (adjacency +1; stale →
        StateError; повтор → no-op + observation); новый якорь:
        reset_version_anchor = notice.state_version_after (None →
        BASELINE_UNRESOLVED — fail-closed); confirmed := "OPEN";
        applied → None; при OPEN — RESET_CLEARING (PD-11: без цены/
        комиссий/PnL; pnl_unresolved=True; pre-reset снимок с
        accrued_entry_fee и fees_paid_total — сохранены); журнал
        сохранён. Возвращает RESET_CLEARING | None."""

    def recover(self) -> None:
        """Детерминированный replay СОБСТВЕННОГО журнала (PD-13):
        state-changing переходы (с реверификацией хешей/инвариантов;
        подтверждённые НЕ пере-применяются — state-реестр),
        диагностические записи, ОБА водяных знака И reset_version_anchor
        каждой эпохи; водяные знаки восстанавливаются НЕЗАВИСИМО.
        Успех → RECOVERED (+ position_recovery_completed).
        Восстановление ТОЛЬКО из СВОЕГО журнала (H.3-snapshot не
        источник/доказательство). RECOVERED ≠ RECOVERY_CONSISTENCY_PASSED.
        Дефект журнала → PositionStateError (UNRECOVERED)."""

    # --- чтение состояния (read-only) --------------------------------
    def is_applied(self, rid: str, decision_sha256: str) -> bool: ...
    def transition_for(self, rid: str,
                       decision_sha256: str) -> PositionTransition | None: ...
    def reset_version_anchor(self, rid: str) -> int | None: ...
    def confirmed_watermark(self, rid: str) -> tuple[int, int] | None: ...
    def applied_watermark(self, rid: str) -> tuple[int, int] | None: ...
    def position_view(self, rid: str) -> PositionView | None: ...
    def portfolio_view(self, rid: str, *,
                       mark: ReferencePrice | None = None
                       ) -> PortfolioView: ...
    def state_snapshot(self) -> Mapping[str, Any]: ...
    @property
    def journal(self) -> PositionJournal: ...
    @property
    def config_sha256(self) -> str: ...
    @property
    def recovery_status(self) -> str: ...
    # recovery_status ∈ {UNRECOVERED, RECOVERED_EMPTY, RECOVERED}
    # (+ внешняя резолюция гейта RECOVERY_CONSISTENCY_PASSED /
    #  RECOVERY_CONSISTENCY_UNPROVEN — фиксируется glue)
```

Примечания: `execution_price` — позиционный с None-допустимостью
(отсутствие цены для OPENED/CLOSED — диагностический исход, не
исключение: повтор после получения цены); DIRECT — единственный
режим v1 (FILL — H.7.5); `epoch_baseline()` переименован в
`reset_version_anchor()` (CORRECTION-1).

## 3. Объекты контрактов (frozen dataclass + as_dict + identity-хеш)

* `PositionOperationPolicy` (VP-2): блоки position_policy_version,
  direction_policy {mode: OWNER_MAPPING, mappings, …_version},
  quantity_policy {mode: OWNER_FIXED_VALUE | OWNER_MAPPING, …},
  price_policy {basis: OWNER_EXPLICIT, provider_versions},
  precision_policy {rounding: NONE, tick_size, price_precision,
  …_version}, fees_policy {mode: PER_TRANSITION_AMOUNT,
  entry_fee_amount ≥ 0 (ОБЯЗАТЕЛЬНО), exit_fee_amount ≥ 0
  (ОБЯЗАТЕЛЬНО), …_version}, units_policy {quantity_unit,
  price_currency, value_unit, …_version}, open_position_policy
  {mode: ENTRY_IGNORED_POSITION_OPEN}, reset_clearing_policy
  {mode: WITHOUT_REALIZATION}, valuation_policy {exposure_basis:
  MARK_PRICE, scope: RUNTIME_INSTANCE, flat_exposure:
  ZERO_WHEN_CONFIRMED}, period_policy {period: STREAM_EPOCH,
  streak_rules {LOSS: INCREMENT, WIN: RESET_TO_ZERO, BREAKEVEN:
  UNCHANGED, RESET_CLEARING: UNCHANGED}}, position_config_sha256.
* `ExecutionPrice` (VP-5): price (float > 0), price_basis (v1:
  OWNER_EXPLICIT), source, price_time (ISO-8601 UTC | None;
  None только при time_policy=EVENT_TIME_ABSENT_DECLARED),
  time_policy {EVENT_TIME_PROVIDED | EVENT_TIME_ABSENT_DECLARED},
  stream_epoch, state_version, event_id, sequence_number,
  signal_decision_sha256, price_source_policy
  {SAME_EVENT_LATER_POINT | LATER_EVENT}, causality_token,
  slippage (provenance-only), normalization (provenance-only),
  execution_price_sha256.
* `ReferencePrice` (VP-6): mark для снимков; никогда — цена перехода.
* `MarketDataView` (VP-1): справочный контекст; НЕ источник цены.
* `VirtualPosition` (DC-7/V): поля — VIRTUAL_POSITION_DOMAIN_MODEL §8.
* `PositionTransition` (DC-7/T): transition_sha256, transition_kind
  (8 значений), slot-поля, родословная (decision/signal/verdict),
  event-блок, before_state/after_state {status, remaining_qty,
  avg_entry_price, accrued_entry_fee, fees_paid_total,
  realized_pnl}, qty_delta, price, price_basis,
  execution_price_sha256, fees_amount, realized_pnl_delta,
  pnl_unresolved, position_policy_version, position_config_sha256,
  data_unavailable_reason/rejection_reason, watermark_after
  {applied, confirmed, reset_version_anchor}, processing_timestamp.
* `PositionView` / `PortfolioView` (VP-4):
  RISK_GATE_INTEGRATION_CONTRACT §3.

## 4. Закрытые словари (экспортируются)

POSITION_TRANSITION_KINDS = (OPENED, CLOSED, RESET_CLEARING,
ENTRY_IGNORED_POSITION_OPEN, EXIT_IGNORED_NO_POSITION,
EXECUTION_PRICE_REJECTED, POSITION_DATA_UNAVAILABLE,
UNSUPPORTED_OPERATION); POSITION_STATUS_VALUES = (FLAT, OPEN,
CLOSED, CLEARED); POSITION_DIRECTION_VALUES = (LONG, SHORT);
PRICE_BASIS_VALUES = (OWNER_EXPLICIT); PRICE_SOURCE_POLICY_VALUES =
(SAME_EVENT_LATER_POINT, LATER_EVENT); POSITION_DATA_UNAVAILABLE_REASONS;
UNSUPPORTED_OPERATION_REASONS; PORTFOLIO_VIEW_COMPLETENESS_REASONS;
POSITION_JOURNAL_KINDS = (transition, position_data_violation,
position_evaluation_error, position_reset_observation,
protocol_violation, position_recovery_completed); JOURNAL_SOURCES =
(SIGNAL, RESET, EVALUATION, PROTOCOL, RECOVERY);
PROTOCOL_VIOLATION_REASONS; FORBIDDEN_PRICE_FALLBACKS;
FORBIDDEN_QUANTITY_SOURCES; STREAK_OUTCOME_VALUES = (LOSS, WIN,
BREAKEVEN, RESET_CLEARING); TIME_POLICY_VALUES. Расширение —
отдельное решение владельца.

## 5. Ошибки (экспортируются)

PositionError, PositionConfigError, PositionInputError,
PositionStateError, PositionEvaluationError (смысловое наполнение —
ERROR_MODEL §1).

## 6. Направление импортов и bootstrap

`virtual_position/__init__.py` импортирует (в порядке): decision_engine
(bootstrap H.2/H.3), decision_stream (DC-2), signal_interpretation
(DC-5), risk_gate (публичный RiskVerdict) — ДО собственных модулей
(прецедент risk_gate/__init__.py:48-50). Запрещены импорты:
decision_engine в собственных модулях (только bootstrap-эффект),
runtime_orchestration, strategy_runtime (H.3), candidate (Stage A),
виртуальное исполнение/аудит-леджер (будущие), сети/файлов/окружения.

## 7. Кто кого вызывает (сводка)

| Вопрос | Ответ |
|---|---|
| кто вызывает VPM | owner-glue/оркестрация (единый вызывающий цикл) |
| когда вызывается Risk Gate | glue: ПОСЛЕ advance и построения контекста, ДО apply (канонический шаг 5) |
| кто строит RiskContext | внешний glue-адаптер (PD-16) из portfolio_view + ReferencePrice; ТОЛЬКО при подтверждённом префиксе |
| когда применяется переход | glue: apply() только после RiskVerdict с allowed=True |
| кто поставляет цену исполнения | доверенный provider (обязательство glue/владельца, PD-6); цена передаётся В apply() |
| кто управляет порядком событий | glue: advance() на КАЖДОЕ обработанное событие (вкл. без сигнала) ДО контекста следующего сигнала |
| кто обрабатывает RESET | glue доставляет ResetNotice → VPM.on_reset() |
| какие ошибки повторяемы | диагностические apply-исходы |
| какие требуют остановки | PositionStateError (до RESET); UNRECOVERED (до recover); BASELINE_UNRESOLVED (до RESET с якорем/recover) |
| кто исполняет гейт RECOVERY_CONSISTENCY | glue на публичных API обеих сторон (обязательство владельца; не метод VPM) |
