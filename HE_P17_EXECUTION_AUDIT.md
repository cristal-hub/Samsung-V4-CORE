# HE-P17 — EXECUTION AUDIT (Processing pipeline + Virtual execution, §6-§7)

**База:** ea4aff79. Метки: VERIFIED / CODE-VERIFIED / TEST-VERIFIED / MOCK-ONLY / NOT RUN / NOT PROVEN.

## 1. Processing pipeline: реальный call graph и его свойства (§6)

Путь: Event → Context → Processing → Decision/Output:

1. RuntimeInstance.process_event (H.3) → DispatchOutcome (accepted/kind/state_version_after) — единственный источник state_version_after (H6 контракт). CODE-VERIFIED (composition.py:486-493).
2. DecisionEngine.decide (H.6) — изоляция одного решения (P-24), дедуп P-19 (register_event: дубликат → suspend + raise). CODE-VERIFIED (decision_engine.py:489-499) + TEST-VERIFIED (FI-6/S09).
3. DecisionStreamReader (H7.0) → DecisionEvent/ResetNotice; ResetNotice → полный reset-протокол (engine.on_reset → interpreter/gate.apply_reset → vpm.on_reset → verify_reset_consistency). CODE-VERIFIED (composition.py:636-672, 674-759).
4. SignalInterpreter (H7.1) → RiskGate.check (H7.2.5) → engine.process_allowed_decision (H7.5) — только routable сигналы; quarantine — audit-only skip. CODE-VERIFIED (composition.py:806-867).
5. advance (PD-20) — единственное подтверждение watermark; anchors mismatch → halt. CODE-VERIFIED (composition.py:785-804).

Проверенные свойства:
| Свойство | Факт | Статус |
|---|---|---|
| Однократность обработки | interleaved: РОВНО один run([e]) на событие; РОВНО один outcome (P-7) | CODE+TEST-VERIFIED |
| Отсутствие повторной обработки | повтор → H.3 rejection (S09/FI-6); P-19 дедуп H6 | TEST-VERIFIED |
| Отсутствие пропуска принятого события | reader.consume на каждое событие; delivered-список | CODE-VERIFIED |
| Скрытое состояние между запусками | каждый прогон — новая сборка (S19/FI-7); композиция после halt запрещает run() | TEST-VERIFIED |
| Глобальное изменяемое состояние | не обнаружено: состояние принадлежит экземплярам; merge — чистая функция (G-2) | CODE-VERIFIED |
| Обработка исключений | fail-closed: исключение распространяется (composition.run:415-419); никаких глотаний; частично применённых результатов после ошибки — halt до подтверждения | CODE-VERIFIED + TEST (S12/S17) |
| Передача идентификаторов/provenance | record[] в detailed_report; журналы несут event_id/seq/epoch/rid; S20 end-to-end | TEST-VERIFIED |

## 2. Virtual execution: контракты DC-8/DC-9, H7.3/H7.4 (§7)

### 2.1 Конфигурационная граница (главный архитектурный факт)

- В историческом production-входе исполнение ЖЁСТКО выключено: EXECUTION_DISABLED=True; ExecutionConfig(execution_enabled=False) с пост-проверкой; VirtualRunConfig физически не содержит поля execution_enabled (TypeError при попытке — TEST hep12; S01 подтверждает: order_created/fill_created отсутствуют, Journal содержит order_not_created/EXECUTION_NOT_PERMITTED ветку).
- Полная цепь VirtualOrder → VirtualFill → VPM.apply → Audit Ledger доказана на РЕАЛЬНОМ стеке H75Stack (execution_enabled=True) — TEST-VERIFIED (S13-S16; glue conftest h75_corpus: orders_created==1 && fills_applied==1).

### 2.2 Связи объектов и идентичность

| Свойство | Механизм | Статус |
|---|---|---|
| Fill ↔ Order | fill.order_sha256 == order.order_sha256; journal fill_created несёт order_sha256 | TEST-VERIFIED (S13) |
| Идентичность исходного события | BarEvidence (event_id/seq/epoch/instrument/run) обязательна; провайдер проверяет привязку | CODE-VERIFIED (pricing.py:285-332) |
| Отсутствие исполнения без основания | fill только при outstanding PENDING-ордере + валидном окне (S-anchor confirmed == (epoch, state_version_after)) | CODE-VERIFIED (engine.py:1237-1257) |
| Отсутствие двойного исполнения | ED-4 dedup; is_applied pre-check; fill state machine CREATED→APPLIED; confirm idempotent no-op при том же binding; VPM state_registry guard (epoch, decision_sha256) | CODE+TEST-VERIFIED (S14) |
| Потерянное исполнение | ED-10 двухжурнальный протокол: fill_created (EJ) → vpm.apply → fill_applied (EJ); K1-resume FILLED-without-ack; resolve_incomplete_fill (Outcomes 1/2/3) | CODE-VERIFIED (engine.py:24-29, 1225-1233) |
| Ошибки | price provider: одна попытка, отказ → cancel/EXECUTION_BLOCKED + quarantine, ноль ретраев (ED-8/U-5); apply rejection после preflight → halt, ордер заморожен FILLED | CODE-VERIFIED |

### 2.3 ExecutionPrice (OWNER_EXPLICIT)

- ExecutionPrice конструктор: basis ТОЛЬКО OWNER_EXPLICIT (PD-6); price_source_policy ∈ {SAME_EVENT_LATER_POINT, LATER_EVENT}; без slippage/rounding (PD-7: slippage/normalization provenance applied=False). CODE-VERIFIED (virtual_position/pricing.py:96-208).
- NextBarOpenPriceProvider: цена РОВНО bar["open"] следующего квалифицированного события; LATER_EVENT: sequence_number строго после after_sequence_number; MARK_PRICE — только exposure-базис (VALUATION_EXPOSURE_BASIS_VALUES=("MARK_PRICE",)), структурный запрет подмены в MarketDataView/ReferencePrice. CODE+TEST-VERIFIED (S15: price==101.0, price_basis/price_source_policy по факту fill_created записи).
- Causality: validate_execution_price_causality — epoch equality, signal binding, never-before-signal, SAME_EVENT_LATER_POINT/LATER_EVENT правила, provider registered, tick/precision. CODE-VERIFIED.
- Отсутствие допустимой цены не превращается в фиктивное исполнение: cancel PRICE_EVIDENCE_UNAVAILABLE / EXECUTION_BLOCKED. CODE-VERIFIED (engine.py:1323-1352).

### 2.4 Не менялись

DC-8/DC-9, H7.3/H7.4 и предыдущие стадии не изменялись: protected SHA 28/28 (composition.py d5b0cb36… — бит-в-бит), git diff пуст.

## 3. Итог

Processing pipeline и virtual execution соответствуют контрактам; границы честные: fills-цепь доказана на реальном стеке, исторический вход — audit-only по стадии HE-3 (не дефект; в реестре H-P17-G02 с указанием, что перевод в enabled-режим — отдельное решение владельца).
