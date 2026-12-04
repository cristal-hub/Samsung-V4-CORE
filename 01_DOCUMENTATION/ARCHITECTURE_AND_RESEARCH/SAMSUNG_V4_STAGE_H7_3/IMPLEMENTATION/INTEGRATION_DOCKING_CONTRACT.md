# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION
# INTEGRATION_DOCKING_CONTRACT — КОНТРАКТ СТЫКОВКИ С GLUE/ПРИНЯТЫМИ КОМПОНЕНТАМИ

**Дата:** 2026-12-03. Назначение: точные обязательства owner-glue
(оркестрации владельца) и доверенных provider'ов при стыковке
virtual_position/ с принятыми стадиями H.3/H.5/H.6/H.7.0/H.7.1/H.7.2 —
как требует PUBLIC_API_AND_DEPENDENCIES §6.3/§6.5 и NQ-6 («контракт
адаптера будет ЯВНО описан в implementation SOW H.7.3»).

---

## 1. Единственный вызывающий контур и канонический цикл (шаги 1–10)

```text
for item in reader_stream:                       # glue (T-1 порядок, H.5)
    if isinstance(item, DecisionEvent):          # DC-1 (H.7.0)
        signal = interpreter.interpret(item)     # DC-5 (H.7.1)   — шаг 1–2
        vpm.advance(rid, signal.stream_epoch,    # ШАГ 3 — ДО контекста
                    signal.state_version_after)
        confirmed = vpm.confirmed_watermark(rid) # ШАГ 4 — РОВНО
        if confirmed != (signal.stream_epoch,
                         signal.state_version_after):
            continue_without_context()           # fail-closed glue
        view = vpm.portfolio_view(rid, mark=reference_price)   # VP-4
        context = adapter.build_context(view, signal)          # PD-16 (ШАГ 5)
        verdict = risk_gate.check(signal, context)             # ШАГ 5
        if verdict.allowed:
            price = provider.execution_price(signal, ...)      # ШАГ 7 (PD-6)
            transition = vpm.apply(signal, verdict, price,
                                   view=market_data_view,
                                   processing_timestamp=owner_label)
        # NO_SIGNAL/ERROR_SIGNAL: ТОЛЬКО advance (шаг 3); check/apply
        # НЕ вызываются (SIGNAL_INTEGRATION §1; ROUTABLE_SIGNAL_KINDS)
    elif isinstance(item, ResetNotice):          # DC-2
        interpreter.on_reset(item); risk_gate.apply_reset(item)
        vpm.on_reset(item)                       # baseline-модель
    elif isinstance(item, SuspensionNotice):     # DC-3: glue прекращает
        pass                                     #   apply экземпляра
    elif isinstance(item, DeliveryFailureNotice):
        pass                                     # ledger (вне VPM)
```

## 2. Обязательства glue (вне VPM; OWNER DECISIONS NQ-3…NQ-6)

| # | Обязательство | Проверка на публичных API |
|---|---|---|
| 1 | T-1 детерминированный порядок доставки; advance() на КАЖДОЕ обработанное обычное событие (вкл. NO_SIGNAL/ERROR_SIGNAL) ДО контекста следующего сигнала | vpm.confirmed_watermark(rid) |
| 2 | После RESET — обязательная цепочка reinitialize()+activate() (H.5 R-5) ДО первого события | событие эпохи несёт v == A+2 |
| 3 | Bootstrap-якорь эпохи 1: фиксация публичного state_payload H.3 до первого события (NQ-3); VPM требует v ≥ 2 | vpm.confirmed_watermark(rid) после первого advance |
| 4 | api-ResetNotice: передавать фактическое state_version_after (NQ-4); None → BASELINE_UNRESOLVED у VPM (fail-closed) | vpm.reset_version_anchor(rid) |
| 5 | Доверенный provider ExecutionPrice/ReferencePrice с ЯВНОЙ регистрацией (NQ-5): source ∈ price_policy.provider_versions; price_source_policy {SAME_EVENT_LATER_POINT, LATER_EVENT}; normalization/slippage — provenance | применённая цена в journal payload |
| 6 | RiskContext-адаптер (PD-16/NQ-6): строит risk_gate.RiskContext из portfolio_view + ReferencePrice СТРОГО по F-1 (context.stream_epoch == S.stream_epoch; context.state_version == S.state_version_after), ТОЛЬКО при подтверждённом префиксе; None-разделы → INDETERMINATE (класс C — легально) | шаг 5 выше |
| 7 | RECOVERY_CONSISTENCY gate (H.7.3.4 §2; C-1…C-10) на ПУБЛИЧНЫХ API обеих сторон ПОСЛЕ restore+recover и ЯВНОГО start() H.3; успех → RECOVERY_CONSISTENCY_PASSED; иначе UNPROVEN (доставка запрещена) | см. §4 |
| 8 | CONFLICTING_RESET — эскалация владельцу (NQ-7); VPM fail-closed | vpm.on_reset → StateError |
| 9 | Не вызывать apply при allowed=False; не вызывать apply для NO_SIGNAL/ERROR_SIGNAL; не «добирать» вердикты по обработанным сигналам | guard-ы VPM продублируют отказ |

## 3. Контракт адаптера RiskContext (PD-16) — минимальная спецификация

Вход адаптера: `vpm.portfolio_view(rid, mark=ReferencePrice)` (VP-4) +
DC-5 SignalRecord. Требования:

1. identity-поля контекста ИЗ СИГНАЛА: runtime_instance_id/
   execution_run_id/instrument_id; якоря stream_epoch/state_version ==
   якоря сигнала (F-1; класс B Risk Gate).
2. Шесть групп (RISK_GATE_INTEGRATION_CONTRACT §2):
   PORTFOLIO_POSITIONS (active/instrument_positions_count — всегда
   определены; FLAT ⇒ 0 — ИСТИННОЕ значение); INSTRUMENT_EXPOSURE
   (remaining_qty × mark — GROSS; None+причина из completeness);
   TOTAL_EXPOSURE (Σ GROSS по экземпляру); CUMULATIVE_RESULT (period_pnl
   — всегда определён); CONSECUTIVE_LOSSES (всегда определён).
3. provided_sections — только группы с достоверными значениями; незаполненные
   значения → раздел не объявляется → INDETERMINATE/RISK_STATE_UNAVAILABLE
   (класс C; RQ-6: финальный, занимает слот).
4. risk_context_version/context_id/state_sha256 — данные glue;
   risk_context_sha256 верифицируется Risk Gate.

ПРИМЕЧАНИЕ (v1-практика): H.5 dispatch гарантирует один активный слот
на rid [ФАКТ]; при гипотетическом >1 открытом слоте view-методы VPM
возвращают PositionInputError (документированное ограничение —
conformance matrix; селектор слота — будущее решение владельца).

## 4. RECOVERY_CONSISTENCY gate (C-1…C-10) — рабочая процедура glue

```python
# после restore_snapshot() H.3 + ЯВНОГО start() → ACTIVE
# и vpm.recover() → RECOVERED:
snap = vpm.state_snapshot()                      # публичный снимок VPM
inst = snap["instances"][rid]
c1_c3 = snap["slot_identities"][rid] == h3_identity_8_fields_slice
c4    = inst["stream_epoch"] == h3_state_payload["event_stream_epoch"]
c5    = inst["confirmed_watermark"] == [epoch, h3_state_payload[
        "state_version"]]                        # K == J РОВНО
c6    = vpm.recovery_status == "RECOVERED"
c7    = h3_lifecycle_status == "ACTIVE"          # после явного start()
c8_c10 = нет дыр/конфликтных RESET/незавершённых операций
# все условия → RECOVERY_CONSISTENCY_PASSED; любое недоказанное →
# RECOVERY_CONSISTENCY_UNPROVEN (fail-closed; доставка запрещена).
# K > J → BLOCK (автоперескок запрещён); K < J → BLOCK (автооткат
# запрещён). Рабочий пример — тест F16 и RESTORE_trace_14_steps.
```

## 5. Что VPM ожидает от принятых компонентов (НЕ меняя их)

| Стадия | Публичный контракт | Использование |
|---|---|---|
| H.7.0 | DC-1 DecisionEvent; DC-2 ResetNotice (state_version_after: Optional); floor-семантика reader'а | источник DC-1; якорь A |
| H.7.1 | DC-5 SignalRecord (18 полей; self-verifying sha) | вход apply; якоря причинности цены |
| H.7.2 | DC-6 RiskVerdict (allowed/verdict_sha256/signal_kind); RiskGate.check | протокол apply; только публичные поля |
| H.5 | DispatchOutcome.state_version_after; R-5; T-1 | якорь версии; glue-цепочка после RESET |
| H.2 | validators.canonical/immutability | канонизация/иммутабельность |

Если фактический публичный API какой-либо стадии не соответствует
архитектурному ожиданию — BLOCKER (не «исправление соседнего компонента»):
в реализации таких расхождений НЕ обнаружено (см.
IMPLEMENTATION_DELIVERY_REPORT §«Регрессии»).

## 6. Запреты стыковки

Не оборачивать/не маскировать исключения VPM; не вызывать apply до
advance; не делить один RiskContext между сигналами с разными якорями;
не ослаблять F-1; не подменять отсутствующие значения нулями; не
мутировать frozen-объекты контрактов; не читать приватные поля
`_InstanceState` в production-glue (для диагностики — только
state_snapshot()).
