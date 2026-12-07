# SAMSUNG V4 — STAGE H7.5 IMPLEMENTATION V1 — PUBLIC API REFERENCE

**Дата:** 2026-12-06. **Поставка:** H7.5 PHASE 2 — IMPLEMENTATION V1
(Virtual Execution Engine). **Статус:** PRODUCTION PACKAGE
`virtual_execution/` (пакет только добавлен; ни один принятый файл не
изменён).

Этот документ — публичная документация API реализации (условие приёмки
№2 ТЗ: «Все публичные API документированы»). Нормативные источники:
`BOUNDARIES_AND_DEPENDENCIES.md` §3 (blueprint), `IMPLEMENTATION_ROADMAP.md`
§2.2, `ARCHITECTURE_H7_5.md` §3/§4/§8. Все ратифицированные решения
ED-1…ED-31 соблюдены; отложенные альтернативы ED-29 не реализованы.

---

## 1. Модули пакета (ED-1)

| Модуль | Содержание | Прецедент |
|---|---|---|
| `virtual_execution/__init__.py` | экспорт публичной поверхности; псевдоним `VirtualExecutionEngine = ExecutionEngine` | `virtual_position/__init__.py` |
| `errors.py` | `ExecutionError`, `ExecutionConfigError`, `ExecutionInputError`, `ExecutionStateError`, `ExecutionEvaluationError`, `PriceEvidenceUnavailable` | `virtual_position/errors.py` |
| `dictionaries.py` | закрытые словари §8.2 (11 kind'ов журнала; причины отмены; статусы; R §4.1/§6.2 словари классификации) | `virtual_position/dictionaries.py` |
| `models.py` | frozen `VirtualOrder`, `VirtualFill`, `ExecutionConfig`, `PositionSnapshot`, `OrderNotCreatedOutcome`, `FillOutcome`, `JointFillEvidence`, `ExecutionEngineResult`, `ExecutionEngineSnapshot` | `virtual_position/model.py` |
| `identity.py` | `order_sha256_of`, `fill_sha256_of`, `record_sha256_of`, `ORDER_IDENTITY_FIELDS`, `FILL_IDENTITY_FIELDS`, `RECORD_IDENTITY_FIELDS`, `is_hex64` | `virtual_position/canonical.py` |
| `validation.py` | структурная валидация (закрытые словари, пары signal↔verdict, BarEvidence); реконструкция ED-22 (`reconstruct_signal/verdict/execution_price`) | guards 0-9 VPM |
| `journal.py` | `ExecutionJournal` (ED-13) | `virtual_position/journal.py` |
| `pricing.py` | `BarEvidence` (ED-23), `WindowEventAnchors`, `PriceEvidenceProvider` (протокол), `NextBarOpenPriceProvider` (референсный glue-provider), `build_execution_price` | `EXECUTION_PRICE_POLICY.md` |
| `lifecycle.py` | закрытый автомат ордера/филла (ED-3); `qualification_matches` | `VIRTUAL_ORDER_LIFECYCLE.md` |
| `engine.py` | `ExecutionEngine` (фасад), `PositionStateSource` (протокол ED-21), `PositionStateSourceUnavailable` | `virtual_position/manager.py` |
| `composition.py` | `ExecutionCompositionRoot` (composition root + координатор), `RecoverySession`, `VpmPositionStateSource`, `gather_joint_fill_evidence`, `detect_reset_window` | glue-прецеденты PD-20/C-1…C-10 |

Импорт-белый список (ED-19; AST-проверка в `test_fail_closed.py`):
`validators/` (H.2), `decision_stream.ResetNotice`, `signal_interpretation.SignalRecord`,
`risk_gate.RiskVerdict`, контрактные объекты/функции `virtual_position/`
(`ExecutionPrice`, `PositionOperationPolicy`, `PositionView`,
`PositionTransition`, `validate_execution_price_causality`,
`execution_price_sha256_of`, словарные константы). ЗАПРЕЩЕНО и ОТСУТСТВУЕТ:
`runtime_orchestration`, `virtual_position.manager`, `audit_ledger`,
`strategy_runtime`.

## 2. ExecutionConfig (ED-18/U-7)

```python
ExecutionConfig(execution_policy_version: str,
                execution_enabled: bool = False,
                price_event_kinds: ("BAR_CLOSED",))   # frozen
  .execution_config_sha256 -> str      # canonical payload без самого поля
  .as_dict() -> Mapping
```

* умолчание `execution_enabled=False` (fail-closed; N-12);
* включение — ТОЛЬКО явной конфигурацией composition root; никаких
  env/Telegram/скрытых переключателей;
* смена config identity при непустом EJ запрещена (проверяется в
  `recover()`; зеркала PD-17-policy-binding/OD-14).

## 3. ExecutionEngine (фасад; BOUNDARIES §3; ROADMAP §2.2)

```python
ExecutionEngine(*, policy: PositionOperationPolicy,
                config: ExecutionConfig,
                state_source: PositionStateSource,
                journal: ExecutionJournal | None = None)
  .journal -> ExecutionJournal           # read-only доступ к журналу
  .config -> ExecutionConfig
  .config_sha256 -> str
  .recovery_status -> str                # UNRECOVERED | RECOVERED_EMPTY | RECOVERED
  .blocked_runtime_instances() -> tuple[str, ...]
  .pending_orders(rid=None) -> tuple[VirtualOrder, ...]
  .order_for(rid, decision_sha256) -> VirtualOrder | None
  .fill_for(fill_sha256) -> VirtualFill | None          (read-only инспекция)
  .incomplete_fills() -> tuple[VirtualFill, ...]        (R §3.3.1 шаг 3)
  .snapshot() -> ExecutionEngineSnapshot                (read-only)

  .process_allowed_decision(signal, verdict, *, processing_timestamp=None)
      -> VirtualOrder | OrderNotCreatedOutcome
  .fill_outstanding_orders(rid, window_event, price_provider, *,
                           processing_timestamp=None)
      -> tuple[FillOutcome, ...]
  .confirm_fill_applied(fill_sha256, transition, *, processing_timestamp=None)
      -> Mapping
  .on_reset(notice, *, processing_timestamp=None,
            fill_evidence: Mapping[str, JointFillEvidence] | None = None)
      -> Mapping
  .verify_reset_consistency(rid) -> Mapping
  .record_risk_phase_view_failure(signal, reason, detail) -> Mapping
      # CORRECTION A: диагностическая order_not_created(POSITION_VIEW_*)
  .resolve_incomplete_fill(fill_sha256, *, joint_evidence,
                           processing_timestamp=None) -> Mapping
  .recover() -> None
  .bind_order_context(order_sha256, signal, verdict) -> None
```

### 3.1. `process_allowed_decision`

DC-8 точка входа. INV-1: создание ТОЛЬКО при (allowed verdict) И
`execution_enabled=True`. Отказ наблюдаем: `OrderNotCreatedOutcome` +
audit-only запись `order_not_created` (ED-18). Причины закрытого словаря:
`EXECUTION_NOT_PERMITTED`, `OUTSTANDING_ORDER_EXISTS` (ED-5 п.6),
`POSITION_OPEN_ENTRY_IGNORED` (PD-2-зеркало), `NO_OPEN_POSITION_EXIT`
(PD-18-зеркало), `DIRECTION_UNAVAILABLE` (PD-3), `QUANTITY_UNAVAILABLE`
(PD-4/PD-5), `POSITION_VIEW_UNAVAILABLE/STALE/AMBIGUOUS/INVALID`
(ED-21/U-11). Дедуп ED-4 (content no-op / конфликт →
`ExecutionStateError` + `execution_protocol_violation`). ED-28: один
instrument_id на rid (нарушение — громко).

### 3.2. `fill_outstanding_orders`

Гейт окна ED-27 (шаг 2.0 конвейера §3.1) ДО advance window-события:
* 2.0-а: не-квалификация при ОТКРЫТОМ окне → cancel-before-advance
  (`EXECUTION_WINDOW_EXPIRED`);
* 2.0-б: УЖЕ ЗАКРЫТОЕ окно (confirmed != S-якоря) → `execution_blocked` +
  `execution_protocol_violation`, ордер заморожен PENDING (INV-20);
* квалификация → provider РОВНО ОДИН раз (ED-8/U-5, ноль retries);
  явный отказ → cancel `PRICE_EVIDENCE_UNAVAILABLE`; неожиданное
  исключение → `execution_evaluation_error` + fail-closed; pre-flight
  (ED-20; LIFECYCLE §6 п.1-8) → `fill_created` (append-before-state,
  INV-6) с `recovery_inputs` (ED-22);
* K1-resume: FILLED-ордер без ack при открытом окне — завершение шагов
  2-3 из reconstruction-данных (БЕЗ вызова provider); закрытое окно —
  fail-closed (R §3.2);
* возврат — `tuple[FillOutcome, ...]`: обязательства apply для glue
  (ED-10). `window_event` — `BarEvidence` (BAR_CLOSED с OHLC) или
  `WindowEventAnchors` (не-баровое событие / «голый» anchor — отмена по
  ED-8, никакой фабрикации OHLC).

### 3.3. `confirm_fill_applied`

Шаг 3 протокола двух журналов: верификация якорей перехода (§3.3
E-документа: rid/decision/signal/verdict identity, epoch,
state_version, event anchors, execution_price_sha256, state-changing
kind) + `applied_watermark == S-якорь` → append `fill_applied` с
`transition_binding` (§4.6). Идемпотентный повтор с РОВНО тем же
binding — no-op; конфликт — `ExecutionStateError` + blocked.

### 3.4. `on_reset` / `verify_reset_consistency`

Шаги 1-3 RESET-протокола (R §5.1): валидация DC-2; отмена ВСЕХ PENDING
ордеров rid причиной `RESET` (НЕ `EXECUTION_WINDOW_EXPIRED`) ДО
vpm.on_reset; разрешение незавершённых филлов ТОЛЬКО через протокол
трёх исходов с СОВМЕСТНЫМ доказательством (fill_evidence); сводная
`reset_cancelled`; повтор notice — no-op (DC-2(б)); реестры старой
эпохи очищаются (DC-2(а)); журнал сохраняется. Шаг 4 (vpm.on_reset) —
glue. `verify_reset_consistency` — шаг 5: reset_version_anchor ==
notice.state_version_after; confirmed == "OPEN"; epoch_floor; нет
outstanding; расхождение → `execution_blocked` (шаг 6).

**CORRECTION B (контракт fill_evidence):** параметр — keyword-only,
умолчание None; blueprint-форма вызова РОВНО `on_reset(notice)`
(R §5.1 шаг 2) сохраняется. fill_evidence — glue-переданное СОВМЕСТНОЕ
доказательство (реестры И PositionJournal из публичных API; R §6.2/§6.7
шаги 1-2) для протокола трёх исходов ШАГА 3, который обязан выполняться
ДО vpm.on_reset (R §5.2 INV-10); движок не имеет доступа к
PositionJournal по конструкции (PositionStateSource без журнала —
ED-21/§4.7.1(г)). Параметр НЕ создаёт альтернативного пути
подтверждения Fill: разрешение — РОВНО `resolve_incomplete_fill`
(ED-25) с identity-сверкой доказательства с реестрами (fail-closed);
движок в on_reset НИКОГДА не мутирует VPM (ретроспективное применение
исключено; `fill_applied(recovery)` — ack верифицированного СУЩЕСТВУЮЩЕГО
перехода). Отсутствие доказательства для незавершённого филла →
RESET приостанавливается fail-closed (RK1 — повторная доставка
разрешена). Доказательства: `test_correction_b_contract.py
(TestOnResetFillEvidenceContract)`.

### 3.5. `resolve_incomplete_fill` (протокол трёх исходов; ED-25)

Шести-состояное решение (R §6.2) по СОВМЕСТНОМУ доказательству glue:
* E4 (reset-окно M6a) → **Outcome 3** — единственное поведение v1
  (ED-29: ни re-delivery, ни реконструкция);
* E3 (реестры+PJ) → verify якорей → **Outcome 1** (`fill_applied`,
  recovery);
* E2 (переход только в PJ) → K2a (РОВНО семь шагов §6.7; ED-30):
  реконструкция glue (`vpm.recover()`) + перепроверка
  (recovery_status==RECOVERED; is_applied; transition_for identity-равен
  PJ; watermark) → Outcome 1; любой отказ → Outcome 3 (INV-21);
* E1 (СОВМЕСТНОЕ доказательство отсутствия: реестры пусты И PJ чист
  — verify_continuity всего журнала + verify_record) → **Outcome 2**
  (`fill_voided` с доказательствами);
* E6/непоказуемость → Outcome 3.

### 3.6. `recover()`

Replay СОБСТВЕННОГО ExecutionJournal (ED-11; исправление 6.3 —
параметр reset_state отсутствует; внешний источник состояния не
вводится). verify_continuity() всего журнала + verify_record каждой
записи; реинжекция config-identity проверяется; rebuild реестров;
recovery_ack; повторный recover() — no-op (recovery-цикл запрещён).
Движок vpm.recover() НЕ вызывает (BOUNDARIES §2.1).

### 3.7. `record_risk_phase_view_failure` (CORRECTION A)

Публичный диагностический метод (§4.7.7): append audit-only записи
`order_not_created(POSITION_VIEW_*)` для отказа чтения Position View на
risk-фазе composition root — ДО Risk Gate (вердикта не существует;
Risk Gate НЕ получает фиктивный ноль; ордер/филл НЕ создаются).
Причина — закрытый словарь `POSITION_VIEW_REASONS` (подмножество
ратифицированного EXECUTION_REASON_CODES; N-20 без новых значений).
ЕДИНСТВЕННЫЙ писатель журнала остаётся движок — glue вызывает РОВНО
этот метод (никаких прямых append). audit-only: НИКАКИХ мутаций
реестров/автомата.

## 4. PositionStateSource (протокол ED-21; реализует glue)

```python
position_view(rid) -> PositionView | None
portfolio_freshness(rid) -> Mapping          # PortfolioView.freshness
is_applied(rid, decision_sha256) -> bool
transition_for(rid, decision_sha256) -> PositionTransition | None
confirmed_watermark(rid) -> tuple | None
applied_watermark(rid) -> tuple | None
reset_version_anchor(rid) -> int | None
epoch_floor(rid) -> int | None
policy_config_sha256() -> str
```

Референсная реализация glue — `VpmPositionStateSource` (поверх РОВНО
публичных API VPM; **CORRECTION A — ЕДИНООБРАЗНЫЙ typed fail-closed
маппинг для ВСЕХ чтений источника**: view==None →
POSITION_VIEW_UNAVAILABLE; исключение position_view/portfolio_freshness
(v1 cut >1 слота; структурные отказы) → POSITION_VIEW_AMBIGUOUS;
исключение прочих публичных чтений (is_applied/transition_for/
watermark-геттеры/anchor-геттеры) → POSITION_VIEW_UNAVAILABLE; исходное
исключение сохраняется цепочкой `__cause__`). Кэширование снимка между
шагами запрещено (fresh-by-construction; staleness-правило §4.7.5).
Ни одно чтение не может дать fail-open результат: исключение VPM
НИКОГДА не превращается в «нет позиции»/«0»/валидный ответ.

## 5. PriceEvidenceProvider (протокол ED-23) и price policy

```python
price_for(*, order: VirtualOrder, bar_evidence: BarEvidence)
    -> ExecutionPrice        # или raise PriceEvidenceUnavailable(reason)
```

`BarEvidence` — frozen, РОВНО поля P §1.4.1 (event_id, event_type,
instrument_id, execution_run_id, stream_epoch, sequence_number,
event_time, source, state_version_after, bar{open,high,low,close,volume}).
`WindowEventAnchors` — те же якоря БЕЗ bar-payload (не-баровые accepted-
события; «голый» anchor → отмена по ED-8).

**CORRECTION B (контракт WindowEventAnchors):** внутренний
вспомогательный тип ГЕЙТА ОКНА (ED-27), публичный по сигнатуре
`fill_outstanding_orders`; НЕ публичная альтернатива BarEvidence:
несёт РОВНО якоря (никаких полей OHLC); из него принципиально
невозможно собрать ExecutionPrice — provider отвергает anchors-only
evidence типизированным отказом INVALID_STRUCTURE (P §1.4.2 п.6);
provider вызывается движком ТОЛЬКО при `isinstance(window_event,
BarEvidence)`; обязательная валидация BarEvidence НЕ обходится
(конструктор + повторная валидация в provider; P §1.4.2 п.1). Полный
OHLC и причинная связь с исходным сигналом сохраняются ТОЛЬКО через
BarEvidence из ИСХОДНОГО RuntimeEvent + DispatchOutcome (P §1.4.1).
Доказательства: `test_correction_b_contract.py
(TestWindowEventAnchorsContract)`.

`NextBarOpenPriceProvider` — референсный доверенный provider:
цена РОВНО `bar["open"]` без округления (PD-7); `price_time=None`,
`time_policy=EVENT_TIME_ABSENT_DECLARED` (ED-24); `price_source_policy=
LATER_EVENT`; `causality_token` — детерминированная canonical_sha256
метка; slippage/normalization — provenance `{applied: False}`. Source
обязан быть в реестре `policy.price_policy.provider_versions`
(`provider_registered` — NQ-5). Проверка ОКНА НЕ входит в provider-
контракт (окно — гейт движка; P §1.4.2 п.2).

## 6. ExecutionJournal (ED-13)

Композиция-зеркало PositionJournal: `record_index` (0-based сквозной),
`kind` (закрытый словарь — РОВНО 11), `source` (РОВНО "EXECUTION"),
`runtime_instance_id` (str|None), `event_time` (verbatim, V-9=B),
`payload` (deep-frozen), `record_sha256` (identity без
processing_timestamp), `processing_timestamp` (не-identity метка
владельца).

API: `append` (единственный писатель — движок; append-before-state
INV-6), `all_records`, `journal_for`, `records_of_kind`, `count`,
`count_for`, `last_record`, `digest`, `digest_for`, `verify_record`,
`verify_digest`, `verify_continuity` (БЕЗ аргументов — весь журнал;
ED-31), `rebuild_payload`. JournalDigestSource-совместимость H7.4
выполнена заранее (ED-13); запись в audit_ledger ОТСУТСТВУЕТ (INV-11).

## 7. ExecutionCompositionRoot (GROUP G)

```python
ExecutionCompositionRoot(*, position_policy, execution_config,
                         position_manager,            # duck-typed VPM
                         event_loop,                  # H.5 loop
                         decision_input_adapter,      # H.6 align/build_input
                         decision_engine,             # H.6 decide
                         stream_reader,               # H.7.0 consume
                         signal_interpreter,          # H.7.1 interpret
                         risk_gate,                   # H.7.2.5 check
                         risk_context_factory,        # PD-16 glue-адаптер
                         stream_merge,                # ПУБЛИЧНАЯ функция H.5
                         instance_reactivator,        # R-5 (граница батча)
                         instance_resolver,           # rid -> instance H.3
                         price_provider=None, engine=None, journal=None)
  .run(batch, *, mode="interleaved"|"batch_post_pass") -> ExecutionEngineResult
  .detailed_report() -> Mapping            # wm_trace §3.1.1, per-event записи
  .engine / .journal / .snapshot()         # read-only
  .open_recovery_session() -> RecoverySession
  .resume_delivery_after_owner_review()    # ЯВНОЕ владельческое разрешение
```

Все upstream-зависимости — явная инъекция (import whitelist ED-19 не
нарушается). Пер-событийный протокол — канонический конвейер §3.1
(идентичен GATE-2 PRE harness). Режимы — РОВНО два подтверждённых
(`batch_post_pass` — loop.run(batch) + align() post-pass в merge-порядке,
окно каждого события ДО его advance; `interleaved` — пособытийные
run([e]) в merge-порядке той же публичной функции). Fail-closed останов
при любой критической ошибке; никаких скрытых повторов.

**CORRECTION A (risk-фаза):** построение RiskContext (PD-16) выполняется
ТОЛЬКО после ПОДТВЕРЖДЁННОГО fail-closed чтения Position View через
`VpmPositionStateSource` (`_open_positions_count`): валидный FLAT-view →
подтверждённый 0 («истинное значение», RISK_GATE_INTEGRATION_CONTRACT
§2); валидный OPEN-view → 1; ЛЮБОЙ отказ канала (unavailable/ambiguous/
stale/invalid/неожиданное исключение) → типизированный
`PositionStateSourceUnavailable(POSITION_VIEW_*)` — Risk Gate НЕ
вызывается вовсе (никакого фиктивного нуля), ордер/филл НЕ создаются,
append'ится диагностическая запись `order_not_created` через
`record_risk_phase_view_failure`. Второй подряд отказ того же rid без
успешного чтения между ними = «систематический отказ» → fail-closed
halt доставки (EXECUTION_BLOCKED-семантика §4.7.7; ED-26); успешное
чтение сбрасывает счётчик. Доказательства:
`test_position_view_fail_closed.py`.

## 8. RecoverySession (R §3.3.1 — РОВНО двенадцать шагов; ED-30/ED-31)

```python
RecoverySession(*, engine, position_manager,
                joint_evidence_gatherer=None, session_registry=None)
  .run() -> Mapping    # steps[], classifications{}, outcomes[],
                       # vpm_recover_calls, exg_rid_results{},
                       # session_result (SESSION_PASSED|SESSION_FAILED),
                       # resumed_rids, blocked_rids
```

Кардинальность: МАКСИМУМ ОДИН глобальный vpm.recover() на сессию;
РОВНО ОДИН при ≥1 E2; НОЛЬ при отсутствии E2 независимо от E4 (ED-29);
per-ордерный проход запрещён; новая сессия до завершения предыдущей —
fail-closed; повтор — только по новым доказательствам после завершённой
сессии. EXG-гейт per-rid (EXG_RID_PASSED/EXG_RID_FAILED; EXG-5(A)/(B) —
E4 — допустимый терминальный fail-closed исход, НЕ EXG_RID_FAILED).
Возобновление доставки — только для EXG_RID_PASSED вне
EXECUTION_BLOCKED.

## 9. Identity-контракты (§4.4; ТЗ §8)

```
order_sha256  = canonical_sha256(ORDER_IDENTITY_FIELDS)   # state НЕ входит
fill_sha256   = canonical_sha256({order_sha256, quantity,
                execution_price_sha256, execution_config_sha256})
record_sha256 = canonical_sha256({record_index, kind, source,
                runtime_instance_id, event_time, payload})
```

Обязательная связь: `decision_sha256 → order_sha256 → fill_sha256 →
execution_price_sha256 → transition_sha256` (проверяется тестами
`test_fill_handoff.py::test_identity_chain_*`). VPM не знает
fill_sha256/order_sha256 (DC-7 payload не содержит этих полей).
processing_timestamp вне ВСЕХ identity-форм (V-9=B).


## 10. Систематическая политика отказа Position View (CORRECTION C; ТЗ §4)

Per-rid счётчик ПОСЛЕДОВАТЕЛЬНЫХ отказов чтения Position View ведёт
ЕДИНСТВЕННО `ExecutionEngine`. Публичные методы (GROUP G):

```
note_position_view_success(rid)            # успешное чтение → counter[rid] = 0
note_position_view_failure(rid, reason)    # отказ POSITION_VIEW_* → counter+1;
                                           # counter >= 2 → execution_blocked(
                                           # SYSTEMATIC_POSITION_VIEW_FAILURE)
                                           # + карантин rid (INV-20) + glue halt
view_read_failure_counts() -> Mapping      # read-only инспекция (аудит)
```

Контракт: reason — закрытый набор `POSITION_VIEW_REASONS` (N-20);
 isolation per rid (отказ одного rid НЕ блокирует независимый rid);
 сброс ТОЛЬКО успешным чтением между отказами; порог 2 = «систематический
 отказ» §4.7.7 строка 5; НИКАКИХ retry/timeout/авто-восстановления (ТЗ §4.3);
 карантин восстанавливается `recover()` из журнала и НЕ сбрасывается им;
 выход из карантина — только вмешательство владельца.
Инкремент из `record_risk_phase_view_failure` встроен (risk-фаза glue
 вызова не требуется отдельно).

**CORRECTION D (2026-12-06):** систематический отказ Position View
(порог 2, note_position_view_failure) ставит ЛОКАЛЬНЫЙ карантин rid —
глобальный halt композиции / delivery_stopped НЕ выполняется: доставка
и run() последующих батчей продолжаются; независимые rid обслуживаются;
события карантинного rid — audit-only (window_skips /
order_creation_blocked). Сигнатуры НЕ изменены; наблюдение карантина —
`blocked_runtime_instances()` /
`detailed_report()["position_view_quarantines"]`. Глобальный `_halt`
сохранён РОВНО для нарушений целостности композиции (ED-26).

**CORRECTION E (2026-12-06):** (1) строгие формы всех обязательных
freshness-якорей РОВНО одинаковы во всех путях (НАСТОЯЩИЙ int, bool НЕ
является int; числовые строки не принимаются; никакой int()-нормализации;
reset_seen — обязательный настоящий bool; reset_version_anchor — None |
int; applied_watermark — None | [int, int]); (2) RESET для rid в
INV-20-карантине — ранний audit-only skip РОВНО до шага 1 RESET-протокола
(никакого частичного RESET; карантин сохранён; новое поле детального
отчёта `reset_skips` с причиной EXECUTION_BLOCKED_QUARANTINE); независимые
rid продолжают обработку; глобальный halt — РОВНО для настоящих нарушений
целостности.

**CORRECTION F (2026-12-07):** (1) публичный `ExecutionEngine.on_reset()`
для RID в INV-20-карантине возвращает КОНТРОЛИРУЕМЫЙ audit-only Mapping
РОВНО до любых мутаций, до поиска существующей RESET-сводки и до
обработки филлов: `skipped=True`, `reason=EXECUTION_BLOCKED_QUARANTINE`,
`runtime_instance_id`, `reset_anchors` (stream_epoch_after /
state_version_after / trigger / event_id / sequence_number); ни отмен
PENDING-ордеров, ни order_cancelled, ни reset_cancelled, ни очистки
реестров; карантин не снимается; сигнатура метода прежняя (возврат
Mapping — как штатная сводка); glue-путь (reset_skips) не изменён.
(2) `verify_reset_consistency()`: ВСЕ сравнения только ПОСЛЕ строгих
проверок типов (никаких int()-преобразований; bool НЕ является int;
числовые строки не принимаются): reset_version_anchor — None | int;
epoch_floor — int (None = поле необязательно в данном RESET-контексте);
notice.stream_epoch_after — int >= 1; notice.state_version_after —
None | int; некорректный тип → типовой mismatch (`*_type`) →
действующий fail-closed путь `_block_instance(PROTOCOL_VIOLATION,
RESET_CONSISTENCY_MISMATCH)` — некорректный якорь никогда не
подтверждает RESET; семантика корректных значений сохранена.
