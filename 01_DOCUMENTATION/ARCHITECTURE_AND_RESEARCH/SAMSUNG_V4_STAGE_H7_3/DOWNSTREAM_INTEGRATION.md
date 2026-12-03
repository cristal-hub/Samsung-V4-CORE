# SAMSUNG V4 — STAGE H.7.3.4
# DOWNSTREAM_INTEGRATION — ИНТЕГРАЦИЯ СО СЛОЯМИ НИЖЕ И ПРЕДЫДУЩИМИ

**Дата:** 2026-12-02 (редакция H.7.3.4 — RESET / Snapshot-Restore / VPM
Recovery Consistency; DOCUMENTATION ONLY).
**База:** `b8d7314d3ba01ba9b75c13edab6058009bc73b7f` (H.7.3.3).
**Статус:** границы реализуют РЕШЁННЫЕ решения владельца PD-6/PD-13/
PD-16/PD-20 с коррекциями H.7.3.2 (Блокеры №1/№2). Границы: Risk
Gate (сверху), glue-протокол порядка (PD-20), Audit Ledger H.7.4
(снизу), Virtual Execution H.7.5 (шов), персистентность H.7.6 (шов),
адаптер RiskContext (PD-16). Принятые документы предыдущих стадий
не изменяются.

---

## 1. Граница сверху: Risk Gate (H.7.2.3) — НЕ меняется

Зафиксировано upstream [ФАКТ]; VPM соблюдает:

1. Потребление ТОЛЬКО пары (DC-5, DC-6) по `signal_sha256`;
   маршрутизация по signal_kind (инвариант §2.3.13 H7.2.3 [ФАКТ]).
2. apply() только при `allowed=True`; иначе `PositionStateError`
   (протокол DC-7 [ФАКТ]).
3. PERMITTED ≠ приказ (§2 ТЗ H.7.2.1 [ФАКТ]); для EXIT —
   integrity-only pass-through; семантика операции — домен VPM по
   политике владельца (PD-2/PD-5/PD-18).
4. Запреты: не вызывать check() (домен glue); не проверять
   NO_SIGNAL/ERROR_SIGNAL; не перезапрашивать вердикты; не мутировать
   RiskProfile/RiskContext.
5. Обновления H.7.2.3 не требуются. Никакие документы H.7.2 не
   правятся.
6. Зависимость — только публичный экспорт `risk_gate/` (пакет ещё не
   реализован [ФАКТ]; реализация H.7.3 стартует после H.7.2).

## 2. Граница сверху: glue-протокол порядка и цены (PD-6/PD-20; H.7.3.2)

Обязательства glue (полный протокол —
EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md):

1. **Порядок (advance-only; CORRECTION-2):** glue доставляет
   элементы H.7.0 в T-1-порядке и подтверждает КАЖДОЕ обработанное
   событие через `vpm.advance(rid, epoch, state_version_after)`
   ДО Risk Gate evaluation (канонически — сразу после интерпретации,
   шаг 3). Повторная доставка подтверждения — идемпотентный no-op;
   нарушение — GAP (fail-closed). После RESET glue выполняет
   ОБЯЗАТЕЛЬНУЮ цепочку reinitialize() + activate() (H.5 R-5) до
   первого события; ПЕРВОЕ событие новой эпохи несёт
   state_version_after == ResetNotice.state_version_after + 2
   (якорь сброса + обязательный initialize — доказано
   H7_3_3_RESET_VERSION_TRACE; CORRECTION-1).
2. **Цена:** glue получает от доверенного execution-price provider
   ОБЯЗАТЕЛЬНЫЙ `ExecutionPrice` (OWNER_EXPLICIT; с
   price_source_policy) для каждого apply(OPENED/CLOSED). Причинность
   цены проверяется VPM по якорям сигнала (не по watermark'ам —
   Блокер №2). VPM цену не выбирает; fallback запрещены (PD-6).
3. **Контекст:** адаптер glue строит RiskContext ТОЛЬКО при
   подтверждённом префиксе; строго якоря сигнала (F-1 — не
   ослабляется); mark для снимков — ReferencePrice (PD-9/PD-10).
4. **RESET:** glue доставляет ResetNotice до элементов новой эпохи;
   ОБЯЗАТЕЛЬНО выполняет reinitialize() + activate() (H.5 R-5) до
   первого события.
4b. **Восстановление snapshot/restore (H.7.3.4 — ОБЯЗАТЕЛЬСТВО GLUE):
   RECOVERY_CONSISTENCY gate.** Restore H3 и recover() VPM — решения
   владельца/glue (restore НЕ входит в orchestration H.5 [ФАКТ S-7]).
   До возобновления доставки событий glue обязан на ПУБЛИЧНЫХ API
   доказать согласованность (C-1…C-10 — протокол
   H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL §2): identity (8 полей
   конверта; H3 restore сам отклоняет чужой identity [S-3]); epoch
   (state_payload()/state_sha256() H3 [S-10] ↔ state_snapshot() VPM);
   **H3 restored state_version (возвращаемое значение
   restore_snapshot() [S-3]) == VPM confirmed watermark РОВНО**;
   оба recovery завершены (RECOVERED); нет пропусков/конфликтных
   RESET/незавершённых операций. H3 restored K > VPM confirmed J →
   BLOCK (без автоперескока VPM); K < J → BLOCK (без автоотката;
   snapshot устарел); данные недоступны/противоречивы →
   RECOVERY_CONSISTENCY_UNPROVEN (fail-closed; доставка запрещена).
   Подмены запрещены: H3 snapshot не восстанавливает VPM; VPM journal
   не восстанавливает H3; execution_trace() H.3 не заменяет
   PositionJournal. **Lifecycle-цепочка (H.7.3.4.1):** restore_snapshot()
   НЕ активирует экземпляр — после restore статус INITIALIZED; glue
   обязан выполнить явный start()/activate() (INITIALIZED→ACTIVE;
   lifecycle.py:13/35-46; lifecycle_controller.py:79-104) и
   подтвердить ACTIVE ДО возобновления доставки; успешный результат
   гейта — RECOVERY_CONSISTENCY_PASSED (≠ RECOVERED). Сценарии —
   H7_3_4_RECOVERY_SCENARIO_MATRIX (R1…R18). НАСТОЯТЕЛЬНАЯ РЕКОМЕНДАЦИЯ H.7.3.3: для api-сбросов
   передавать в ResetNotice фактическую H.3-версию (поле
   state_version_after существует и Optional [ФАКТ notices.py];
   данные есть в DispatchOutcome api-сброса [ФАКТ
   instance.py:386-389]) — иначе VPM переводит экземпляр в
   BASELINE_UNRESOLVED (fail-closed). Дополнительно рекомендация
   H.7.3.3: фиксировать bootstrap-версию состояния эпохи 1 (публичный
   state_payload до первого события) для аудита (зависимость
   documented в H7_3_3_RESET_VERSION_TRACE §5.2). Это обязательства
   glue, НЕ изменение контракта DC-2.
5. **Приостановка:** SuspensionNotice → glue прекращает apply()
   экземпляра до ResetNotice (DC-3 [ФАКТ]); VPM не получает DC-3/DC-4.

## 3. Граница снизу: Audit & Accounting Ledger (H.7.4)

Уже запроектировано upstream (DC-9, N-10 [ФАКТ]). Требования H.7.3.2:

1. Ledger читает ПУБЛИЧНЫЕ записи PositionJournal и
   transition-объекты; пишет DC-9 AuditRecord (layer=POSITION;
   record_kind=transition_kind/журнальному kind; record_sha256).
2. Сверка digest: digest()/digest_for(rid) против записей Ledger;
   расхождение — аудит-инцидент [ФАКТ DC-9].
3. Ledger — единственный писатель общего аудита; VPM не создаёт
   глобальной цепочки (PD-19) и не знает о Ledger.
4. Новые журнальные kind (protocol_violation с H.7.3.2-причинами,
   position_recovery_completed) передаются Ledger'у как обычные
   записи source=PROTOCOL/RECOVERY.

## 4. Шов: Virtual Execution Engine (H.7.5, FILL-режим)

**Сейчас (v1, DIRECT — PD-6):** переходы применяются VPM напрямую от
(SignalRecord, RiskVerdict) + ОБЯЗАТЕЛЬНОЙ ExecutionPrice + политики.

**Будущее (опционально):** при активации Execution Permission
Boundary N-12 [ФАКТ] между вердиктом и VPM встаёт H.7.5
(VirtualOrder → VirtualFill, DC-8 [ФАКТ]) — VPM переходит в
FILL-режим: переходы применяются ТОЛЬКО по VirtualFill (цена филла —
по политике владельца; без них fill не собирается — fail-closed
[ФАКТ DC-8]).

Границы шва:

1. Order-like объекты создаёт ТОЛЬКО H.7.5 (N-12 [ФАКТ]); VPM v1 не
   создаёт и не резервирует полей под них.
2. Правила выбора цены (next-bar-open/tick) — provider/H.7.5 (PD-6);
   VPM и в FILL-режиме только потребляет проверенную цену
   (причинность — по якорям сигнала/филла).
3. Активация режима — конфигурация прогона в config_sha256
   соответствующего слоя; по умолчанию DIRECT (fail-closed аудит
   EXECUTION_NOT_PERMITTED — прецедент N-12 [ФАКТ]).
4. Идемпотентность FILL-режима — по order_sha256/fill_sha256
   [ФАКТ DC-8]; state-registry VPM по decision_sha256 сохраняется.
5. RESET в FILL-режиме — отмена незавершённых ордеров служебной
   записью [ФАКТ DC-8].
6. Расширение словаря kinds под fill-семантику — решение владельца
   в ТЗ H.7.5.

## 5. Шов: персистентность/восстановление (H.7.6)

* PD-13: v1 — in-memory + append-only журналы + детерминированный
  replay (recover(); UNRECOVERED-статус до завершения); snapshot
  restoration — H.7.6.
* Требования к будущим адаптерам H.7.6: (а) экспорт/восстановление
  только через публичные API (journal/state_snapshot); (b)
  write-once файлы с content_sha256 (прецеденты [ФАКТ persistence.py;
  run_registry.py]); (c) восстановимость бит-в-бит (digest-контроль;
  вкл. reset_version_anchor всех эпох — CORRECTION-1); (d) persistence
  не входит в identity-хеши (V-9=B).

## 6. Шов: адаптер RiskContext (PD-16)

* Внешний glue/orchestration adapter строит RiskContext из
  PortfolioView + ReferencePrice; VPM — состояние/переходы/учёт/
  snapshots/read-only views (PD-16).
* Протокол: подтверждённый префикс (advance(S) до контекста) →
  снимок → контекст с якорями сигнала (F-1) → check(). Risk Gate —
  независимый проверяющий (класс A/B — H7.2.3).
* Выделенный компонент-адаптер — НЕ создаётся в H.7.3 (адаптер =
  часть glue; PD-16).

## 7. Совместимость с решениями V-1…V-12 (H.6.2)

| V-x | Статус в H.7.3.2 |
|---|---|
| V-1 (identity) | ЗАКРЫТО PD-1 (rid+epoch+seq+sha256) |
| V-2 (sizing) | ЗАКРЫТО PD-4 |
| V-3 (цена) | ЗАКРЫТО PD-6 (+ H.7.3.2: price_source_policy; без watermark-зависимости) |
| V-4 (fees) | ЗАКРЫТО PD-8 (+ H.7.3.2: модель начисления/погашения — Блокер №3) |
| V-6 (краевые политики) | ЗАКРЫТО PD-2/PD-5/PD-15/PD-17 |
| V-7 (персистенция) | ЗАКРЫТО PD-13 |
| V-10 (портфель) | ПОДТВЕРЖДЕНО отложенным PD-10 |
| V-5/V-8/V-9/V-11/V-12 | действуют принятые значения [ФАКТ] |

Формальное снятие V-x — в реестре владельца; документы принятых
стадий не изменяются.

## 8. Изоляция и запреты (сводка)

VPM не: генерирует сигналы; считает индикаторы; принимает стратег-
решения; оптимизирует пороги; меняет решения Risk Gate; исполняет
брокерски; подключается к T-Invest/брокеру; скачивает историю;
реализует backtest; создаёт order-like объекты; строит RiskContext;
пишет DC-9; моделирует slippage; конвертирует валюты; агрегирует
кросс-экземплярно. Полный перечень — SAFETY_AND_SECURITY_REVIEW §2.
