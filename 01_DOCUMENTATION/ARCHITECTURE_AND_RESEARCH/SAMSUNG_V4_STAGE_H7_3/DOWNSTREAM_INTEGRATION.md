# SAMSUNG V4 — STAGE H.7.3.1
# DOWNSTREAM_INTEGRATION — ИНТЕГРАЦИЯ СО СЛОЯМИ НИЖЕ И ПРЕДЫДУЩИМИ

**Дата:** 2026-12-02 (редакция H.7.3.1 — Architecture Decision
Resolution & Consistency Finalization; DOCUMENTATION ONLY).
**База:** `1237f7e62176250809e82dee9fe887dfb92bdfdd`.
**Статус:** границы реализуют РЕШЁННЫЕ решения владельца PD-6/PD-13/
PD-16/PD-20 (протокол — `H7_3_1_OWNER_DECISIONS.md`). Границы: Risk
Gate (сверху), glue-протокол порядка (PD-20), Audit Ledger H.7.4
(снизу), Virtual Execution H.7.5 (шов), персистентность H.7.6 (шов),
адаптер RiskContext (PD-16). Принятые документы предыдущих стадий
не изменяются.

---

## 1. Граница сверху: Risk Gate (H.7.2.3) — НЕ меняется

Зафиксировано upstream [ФАКТ DOWNSTREAM_INTEGRATION_H7_3.md H.7.2];
VPM соблюдает:

1. Потребление ТОЛЬКО пары (DC-5, DC-6) по `signal_sha256`;
   маршрутизация по signal_kind (инвариант §2.3.13 H.7.2.3 [ФАКТ]).
2. apply() только при `allowed=True`; иначе `PositionStateError`
   (протокол DC-7 [ФАКТ]).
3. PERMITTED ≠ приказ (§2 ТЗ H.7.2.1 [ФАКТ]); для EXIT —
   integrity-only pass-through; семантика операции — домен VPM по
   политике владельца (PD-2/PD-5/PD-18).
4. Запреты: не вызывать check() (домен glue); не проверять
   NO_SIGNAL/ERROR_SIGNAL; не перезапрашивать вердикты; не мутировать
   RiskProfile/RiskContext.
5. Обновления H.7.2.3 не требуются: signal_kind в DC-6, канонический
   порядок, EXIT-семантика, F-1, классы A/B — всё уже в контракте
   [ФАКТ]. Никакие документы H.7.2 не правятся.
6. Зависимость — только публичный экспорт `risk_gate/` (пакет ещё не
   реализован [ФАКТ]; реализация H.7.3 стартует после H.7.2 —
   ROADMAP §1).

## 2. Граница сверху: glue-протокол порядка и цены (PD-6/PD-20)

Обязательства glue (полный протокол —
EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md):

1. **Порядок:** glue доставляет элементы H.7.0 в T-1-порядке и
   подтверждает КАЖДОЕ обработанное событие через
   `vpm.advance(rid, epoch, state_version_after)` ДО Risk Gate
   evaluation следующего сигнала; после apply-исхода —
   `confirm_transition_applied(...)`. Сплошной префикс (confirmed+1);
   нарушение → PositionStateError (fail-closed).
2. **Цена:** glue получает от доверенного execution-price provider
   ОБЯЗАТЕЛЬНЫЙ `ExecutionPrice` (OWNER_EXPLICIT) для каждого
   apply(OPENED/CLOSED) — с полной provenance (provenance-контракт).
   VPM цену не выбирает; fallback запрещены (PD-6).
3. **Контекст:** адаптер glue строит RiskContext ТОЛЬКО при
   подтверждённом префиксе; строго якоря сигнала (F-1 — не
   ослабляется); mark для снимков — ReferencePrice от provider
   (PD-9/PD-10).
4. **RESET:** glue доставляет ResetNotice до элементов новой эпохи
   (иначе epoch-страж VPM отклонит — штатная защита).
5. **Приостановка:** SuspensionNotice → glue прекращает apply()
   экземпляра до ResetNotice (DC-3 [ФАКТ]); VPM не получает DC-3/DC-4.

## 3. Граница снизу: Audit & Accounting Ledger (H.7.4)

Уже запроектировано upstream (DC-9, N-10 [ФАКТ]). Требования H.7.3.1:

1. Ledger читает ПУБЛИЧНЫЕ записи PositionJournal (all_records/
   journal_for) и transition-объекты; пишет DC-9 AuditRecord
   (layer=POSITION; record_kind=transition_kind/журнальному kind;
   record_sha256).
2. Сверка digest: digest()/digest_for(rid) против записей Ledger;
   расхождение — аудит-инцидент (не молчаливая поправка) [ФАКТ DC-9].
3. Ledger — единственный писатель общего аудита; VPM не создаёт
   глобальной цепочки (PD-19) и не знает о Ledger (без импорта).
4. Новые журнальные kind H.7.3.1 (protocol_violation,
   position_recovery_completed) передаются Ledger'у как обычные
   записи source=PROTOCOL/RECOVERY.

## 4. Шов: Virtual Execution Engine (H.7.5, FILL-режим)

**Сейчас (v1, DIRECT — PD-6):** переходы применяются VPM напрямую от
(SignalRecord, RiskVerdict) + ОБЯЗАТЕЛЬНОЙ ExecutionPrice от
провайдера + политики. Порядок: вердикт → цена → apply (шаги 5–6
протокола PD-20).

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
   VPM и в FILL-режиме только потребляет проверенную цену.
3. Активация режима — конфигурация прогона в config_sha256
   соответствующего слоя; по умолчанию DIRECT (fail-closed аудит
   EXECUTION_NOT_PERMITTED — прецедент N-12 [ФАКТ]).
4. Идемпотентность FILL-режима — по order_sha256/fill_sha256
   [ФАКТ DC-8]; state-registry VPM по decision_sha256 сохраняется
   для протокольного контроля.
5. RESET в FILL-режиме — отмена незавершённых ордеров служебной
   записью [ФАКТ DC-8]; VPM получает итоговые переходы от исполнителя.
6. Расширение словаря kinds под fill-семантику — решение владельца
   в ТЗ H.7.5; v1-словарь не содержит ордерных kinds.

## 5. Шов: персистентность/восстановление (H.7.6)

* PD-13 RESOLVED: v1 — in-memory + append-only журналы +
  детерминированный replay (recover(); UNRECOVERED-статус до
  завершения); snapshot restoration — H.7.6 (не реализуется).
* Требования к будущим адаптерам H.7.6: (а) экспорт/восстановление
  только через публичные API (journal/state_snapshot); (b) write-once
  файлы с content_sha256 (прецеденты H.3 SnapshotStore/RunSpec-дампов
  [ФАКТ persistence.py:48-101; run_registry.py:345-404]); (c)
  восстановимость бит-в-бит (digest-контроль); (d) persistence не
  входит в identity-хеши (V-9=B).
* Реализация формы — H.7.6; в H.7.3 не создаётся.

## 6. Шов: адаптер RiskContext (PD-16 — RESOLVED)

* Внешний glue/orchestration adapter строит RiskContext из
  PortfolioView + ReferencePrice; VPM — состояние/переходы/учёт/
  snapshots/read-only views (PD-16).
* Протокол: подтверждённый префикс (PD-20) → снимок → контекст с
  якорями сигнала (F-1) → check(). Risk Gate остаётся независимым
  проверяющим (класс A/B — H.7.2.3).
* Выделенный компонент-адаптер — НЕ создаётся в H.7.3 (адаптер =
  часть glue; PD-16); при росте потребителей снимков — будущая
  стадия по решению владельца.

## 7. Совместимость с решениями V-1…V-12 (H.6.2)

| V-x | Статус в H.7.3.1 |
|---|---|
| V-1 (identity) | ЗАКРЫТО решением PD-1 (rid+epoch+seq+sha256) |
| V-2 (sizing) | ЗАКРЫТО PD-4 (только явные значения) |
| V-3 (цена) | ЗАКРЫТО PD-6 (OWNER_EXPLICIT ExecutionPrice) |
| V-4 (fees) | ЗАКРЫТО PD-8 (PER_TRANSITION_AMOUNT) |
| V-6 (краевые политики) | ЗАКРЫТО PD-2/PD-5/PD-15/PD-17 |
| V-7 (персистенция) | ЗАКРЫТО PD-13 (in-memory+journal+replay; H.7.6 — будущее) |
| V-10 (портфель) | ПОДТВЕРЖДЕНО отложенным PD-10 (instance-scope; кросс-инстанс — будущая задача) |
| V-5/V-8/V-9/V-11/V-12 | затронуты только принятыми значениями (V-9=B; V-11) [ФАКТ] |

Формальное снятие V-x — в реестре владельца; H.7.3.1 документы
принятых стадий не изменяют.

## 8. Изоляция и запреты (сводка)

VPM не: генерирует сигналы; считает индикаторы; принимает стратег-
решения; оптимизирует пороги; меняет решения Risk Gate; исполняет
брокерски; подключается к T-Invest/брокеру; скачивает историю;
реализует backtest; создаёт order-like объекты; строит RiskContext;
пишет DC-9; моделирует slippage; конвертирует валюты; агрегирует
кросс-экземплярно. Полный перечень — SAFETY_AND_SECURITY_REVIEW §2.
