# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION
# PUBLIC_API_IMPLEMENTATION_REFERENCE — ФАКТИЧЕСКИ РЕАЛИЗОВАННЫЙ ПУБЛИЧНЫЙ API

**Дата:** 2026-12-04 (ред. H7.3.1 — corrective patch). Эталон:
PUBLIC_API_AND_DEPENDENCIES §3 (H.7.3.4.2) + PUBLIC_API_PROPOSAL §2–§6.
**Публичная поверхность — 1:1 по эталону:** отклонения ADDED-1
(set_policy) и ADDED-2 (slots) УДАЛЕНЫ решением владельца (ТЗ H7.3.1
§3; см. H7_3_1_CORRECTIVE_ADDENDUM §2); иных отклонений публичного API
НЕТ.

---

## 1. VirtualPositionManager (`manager.py`)

```python
class VirtualPositionManager:
    def __init__(self, *, policy: PositionOperationPolicy,
                 journal: PositionJournal | None = None) -> None
    # РОВНО по PUBLIC_API §3 (H7.3.1: публичный параметр slots НЕ
    # утверждён и удалён). Slot-identity (rid → SlotIdentity
    # {definition_sha256, profile_hash}; PD-1 требует definition/profile
    # в payload position_id; DC-5 их не несёт [ФАКТ]) регистрируется
    # ВНУТРЕННИМ механизмом manager._register_slot_identity(rid,
    # identity) — внутренней деталью реализации: идентичная повторная
    # регистрация — no-op; отличающаяся → PositionConfigError;
    # незарегистрированный rid при операциях → PositionInputError
    # (fail-closed).
    # Пустой журнал → RECOVERED_EMPTY; непустой → UNRECOVERED (PD-13).

    # --- протокол порядка (PD-20; advance-only; CORRECTION-1/2) -----
    def advance(self, runtime_instance_id: str, stream_epoch: int,
                state_version: int) -> None
    # bootstrap: first-observation, v ≥ 2; сценарий A: v == A+2 РОВНО;
    # далее v == confirmed+1; сценарий B: K+1 от восстановленного
    # watermark; v ≤ confirmed — идемпотентный no-op (без записи журнала);
    # v > confirmed+1 / v ≠ A+2 → PositionStateError(GAP_DETECTED)
    # + protocol_violation; чужая эпоха → EPOCH_MISMATCH;
    # BASELINE_UNRESOLVED → PositionStateError.
    # H7.3.1 (ТЗ §2): КАЖДЫЙ принятый advance, продвигающий confirmed
    # watermark, append-only журналируется записью advance_confirmation
    # (protocol/watermark-запись; НЕ transition/accounting); АТОМАРНОСТЬ:
    # СНАЧАЛА append, ТОЛЬКО ПОТОМ фиксация watermark (отказ append →
    # watermark не продвинут).

    # --- основная операция (guards 0–9) -------------------------------
    def apply(self, signal: SignalRecord, verdict: RiskVerdict,
              execution_price: ExecutionPrice | None, *,
              view: MarketDataView | None = None,
              processing_timestamp: str | None = None
              ) -> PositionTransition
    # verdict.allowed=True обязателен (иначе StateError); связка пары
    # (signal_sha256/decision_sha256/decision_config_sha256/signal_kind/
    # identity-поля); confirmed == (S.epoch, S.version_after) РОВНО;
    # дубликат решения → StateError (PD-17); цена — валидация ТОЛЬКО по
    # якорям сигнала; отсутствие/невалидность → диагностический
    # EXECUTION_PRICE_REJECTED (retry); OPENED/CLOSED/диагностики
    # возвращаются frozen; applied двигает ТОЛЬКО успешный
    # state-changing (РОВНО ОДИН РАЗ, внутри apply).

    # --- RESET ------------------------------------------------------
    def on_reset(self, notice: ResetNotice, *,
                 processing_timestamp: str | None = None
                 ) -> PositionTransition | None
    # смежность +1; устаревший/перепрыгивающий → EPOCH_MISMATCH;
    # повтор (rid, epoch_after) с тем же якорем → no-op + observation;
    # с другим якорем → CONFLICTING_RESET (NQ-7); None-якорь →
    # DC-2(а)(б)(в) применяются + BASELINE_UNRESOLVED (fail-closed;
    # F-4); при OPEN — RESET_CLEARING (PD-11); журнал сохранён.

    # --- восстановление (PD-13) -------------------------------------
    def recover(self) -> None
    # replay СВОЕГО журнала; перепроверка record_sha256/непрерывности
    # индексов/инвариантов переходов; ОБА watermark'а и якорь КАЖДОЙ
    # эпохи — НЕЗАВИСИМО — из ВСЕХ нормативно допустимых источников,
    # ВКЛ. advance_confirmation (H7.3.1: восстановление confirmed
    # watermark после смеси transitions + NO_SIGNAL; повторное
    # проигрывание от bootstrap anchor НЕ требуется); подтверждённые
    # переходы повторно НЕ применяются; успех → RECOVERED +
    # position_recovery_completed (digest-якорь); ПУСТОЙ журнал →
    # RECOVERED_EMPTY БЕЗ completion-записи (H7.3.1 ТЗ §4.1: никакой
    # записи с runtime_instance_id=None; None — резерв дефектов);
    # completion-записи — только с достоверными rid; дефект →
    # PositionStateError, UNRECOVERED.
    # RECOVERED ≠ RECOVERY_CONSISTENCY_PASSED (гейт — glue, §7).

    # --- привязка политики (PD-17; NQ-8; H7.3.1 §3.1) ---------------
    # ПУБЛИЧНОГО МЕТОДА СМЕНЫ ПОЛИТИКИ НЕТ (set_policy удалён по
    # решению владельца; альтернативный публичный канал не вводится).
    # policy привязывается при конструировании (frozen),
    # position_config_sha256 постоянен и переносится каждым переходом;
    # PD-17/NQ-8 окно исполняется владельцем — конструирование нового
    # manager'а с новой политикой после RESET (recover из журнала).

    # --- чтение состояния (read-only) --------------------------------
    def is_applied(self, rid: str, decision_sha256: str) -> bool
    def transition_for(self, rid: str,
                       decision_sha256: str) -> PositionTransition | None
    def epoch_floor(self, rid: str) -> int | None
    def reset_version_anchor(self, rid: str) -> int | None
    def confirmed_watermark(self, rid: str) -> tuple[int, int] | None
        # "OPEN" → None (эпоха открыта, подтверждений нет)
    def applied_watermark(self, rid: str) -> tuple[int, int] | None
    def position_view(self, rid: str) -> PositionView | None
    def portfolio_view(self, rid: str, *,
                       mark: ReferencePrice | None = None) -> PortfolioView
    def state_snapshot(self) -> Mapping[str, Any]

    @property
    def journal(self) -> PositionJournal
    @property
    def config_sha256(self) -> str
    @property
    def recovery_status(self) -> str  # UNRECOVERED|RECOVERED_EMPTY|RECOVERED
```

## 2. Объекты контрактов (frozen dataclass + as_dict + identity-хеш)

| Объект | Модуль | Identity | Примечания |
|---|---|---|---|
| `ExecutionPrice` | pricing.py | execution_price_sha256 (§2.3; БЕЗ processing) | §2.2 fail-closed; PRICE_SOURCE_POLICY_VALUES; slippage/normalization — provenance-only |
| `ReferencePrice` | pricing.py | reference_price_sha256 | mark; НИКОГДА не цена перехода |
| `MarketDataView` | pricing.py | — (диагностика) | БЕЗ ценовых полей (структурный запрет MARK→EXECUTION) |
| `PositionOperationPolicy` | policy.py | position_config_sha256 (11 блоков) | PD-8 обязательные fees; NQ-5 provider_versions (lex-порядок) |
| `SlotIdentity` | model.py | — | definition_sha256 + profile_hash (hex64); данные владельца для ВНУТРЕННЕЙ регистрации слотов (не метод API) |
| `VirtualPosition` | model.py | position_id (PD-1) | инварианты OPEN/CLOSED/CLEARED (§3 DATA_CONTRACTS) |
| `PositionTransition` | model.py | transition_sha256 (PD-19) | position_id XOR position_key_sha256; правила kinds §4.2 |
| `PositionView` / `PortfolioView` | model.py + views.py | — (перегенерируются) | GROSS-экспозиция; None+причина; period_pnl/consecutive_losses всегда определены |
| `PositionJournal` | journal.py | record_sha256; digest() | append-only; verify_*; RESET не очищает |

## 3. Закрытые словари (экспортированы; расширение — решение владельца)

POSITION_TRANSITION_KINDS (8); STATE_CHANGING_KINDS (3);
DIAGNOSTIC_KINDS (5); POSITION_STATUS_VALUES (4);
OCCURRENCE_STATUS_VALUES (3); POSITION_DIRECTION_VALUES (2);
PRICE_BASIS_VALUES (1); PRICE_SOURCE_POLICY_VALUES (2);
TIME_POLICY_VALUES (2); POSITION_DATA_UNAVAILABLE_REASONS (10);
UNSUPPORTED_OPERATION_REASONS (4); PROTOCOL_VIOLATION_REASONS (8);
PORTFOLIO_VIEW_COMPLETENESS_REASONS (6); POSITION_JOURNAL_KINDS (7,
ред. H7.3.1: +advance_confirmation — решение владельца ТЗ §2.2);
JOURNAL_SOURCES (5); FORBIDDEN_PRICE_FALLBACKS (6);
FORBIDDEN_QUANTITY_SOURCES (8); STREAK_OUTCOME_VALUES (4);
RECOVERY_STATUS_VALUES (3); + режимы блоков политики.

## 4. Ошибки (экспортированы)

PositionError; PositionConfigError; PositionInputError;
PositionStateError (атрибут `reason` ∈ PROTOCOL_VIOLATION_REASONS ∪
{None}); PositionEvaluationError. Исключения принятых пакетов
(ReaderInputError, InterpreterInputError, RiskGateInputError,
InvalidLifecycleTransition) пробрасываются как есть (тест A9).

## 5. Соответствие каноническому конвейеру glue (шаги 1–10)

| Шаг | Кто | Реализация VPM |
|---|---|---|
| 1–2 | glue | — (DC-5 приходит готовым) |
| 3 | glue→VPM | advance() (см. §1) |
| 4 | glue | vpm.confirmed_watermark(rid) == (S.epoch, S.version_after) |
| 5 | adapter/glue | build_context (ВНЕ VPM) → RiskGate.check |
| 6 | glue | allowed=False → apply НЕ вызывается |
| 7 | glue→VPM | apply(signal, verdict, execution_price, view, ts) |
| 8 | VPM | guards 0–9 → переход/диагностика |
| 9 | VPM | applied внутри успешного state-changing apply |
| 10 | VPM | пост-инвариант applied ≤ confirmed (F-7) |

Docking-контракт glue (обязательства вне VPM): RECOVERY_CONSISTENCY gate
(C-1…C-10 на state_snapshot()/H3-публичных API), явный start() H.3 до
возобновления доставки (restore ≠ start), bootstrap/api-якоря (NQ-3/NQ-4),
доверенный provider цен (NQ-5), RiskContext-адаптер (NQ-6/PD-16),
T-1-порядок и reinitialize()+activate() после RESET (H.5 R-5).
Рабочий пример glue-гейта — тест F16 (RECOVERY_CONSISTENCY_PASSED
на публичных API) и RESTORE_trace_14_steps.
