# SAMSUNG V4 — STAGE H.7.3.1
# ACCOUNTING_AND_PNL_MODEL — ДЕТЕРМИНИРОВАННАЯ МОДЕЛЬ УЧЁТА И PNL

**Дата:** 2026-12-02 (редакция H.7.3.1 — Architecture Decision
Resolution & Consistency Finalization; DOCUMENTATION ONLY).
**База:** `1237f7e62176250809e82dee9fe887dfb92bdfdd`.
**Статус:** модель реализует РЕШЁННЫЕ решения владельца PD-4/PD-5/
PD-8/PD-9/PD-10/PD-11/PD-12/PD-14/PD-15 (протокол —
`H7_3_1_OWNER_DECISIONS.md`). Принципы: missing ≠ 0; никакого
двойного счёта; никакого скрытого sizing/partial mechanics; никакой
маржи/левериджа.

---

## 1. Инвентаризация учётных величин (v1)

| Величина | Где | Как считается | Решение |
|---|---|---|---|
| `opened_qty`, `remaining_qty` | вхождение | политика (PD-4); v1: remaining == opened до CLOSED/CLEARED → 0 | PD-5 |
| `avg_entry_price` | вхождение | цена ExecutionPrice открытия; НЕ пересчитывается (нет INCREASED) | PD-2/PD-5 |
| `realized_pnl` (вхождение) | вхождение | единственный член CLOSED-перехода (v1 без partial) | PD-5 |
| `fees_paid` | вхождение | entry_fee_amount + exit_fee_amount из политики | PD-8 |
| `period_pnl` (экземпляр) | мутабельный агрегат эпохи | Σ realized_pnl_delta CLOSED-переходов текущей эпохи | PD-14 |
| `consecutive_losses` | мутабельный агрегат эпохи | правила исходов PD-14 | PD-14 |
| `instrument_exposure` | снимок | remaining_qty × mark × sign — при валидном mark | PD-10 |
| `total_exposure` | снимок | Σ по инструментам инстанса; совместимость единиц обязательна | PD-10/PD-12 |
| `unrealized_pnl` | снимок (не хранится) | (mark − avg_entry) × remaining_qty × sign − unpaid_fees_share | PD-9 |
| entry/current notional | снимок | qty × цена (entry или mark) | PD-10 |

## 2. Реализованный PnL (realized) — строгое определение

Для вхождения p с направлением d ∈ {LONG=+1, SHORT=−1} (d — только
из direction_policy OWNER_MAPPING, PD-3):

```
realized_pnl_delta(CLOSED-переход t):
  gross = (execution_price(t) − avg_entry_price(p)) × opened_qty(p) × d
  fees  = exit_fee_amount (policy)      # PD-8: явная сумма; явный 0 допустим
  delta = gross − fees
realized_pnl(p) = delta                 # v1: один член (PD-5 — нет partial)
```

* Полное закрытие — единственный реализующий переход v1 (PD-5:
  EXIT закрывает всё; частичных членов нет — двойной счёт исключён
  структурно).
* `execution_price(t)` — ТОЛЬКО из валидной ExecutionPrice (PD-6);
  CLOSED без валидной цены невозможен (EXECUTION_PRICE_REJECTED);
  нулевая/вымышленная цена запрещена.
* `fees_paid(p) = entry_fee_amount + exit_fee_amount` (обе суммы —
  обязательные явные поля политики; отсутствие → PositionConfigError;
  None ≠ 0 — PD-8).
* **Zero PnL** (delta == 0): законное значение — исход BREAKEVEN
  (streak не меняется — PD-14); НЕ «нет данных».
* **RESET**: RESET_CLEARING НЕ начисляет realized (price=None,
  fees=None, delta=None; pnl_unresolved=True — PD-11); вхождение
  CLEARED не входит в period_pnl и win/loss статистику (PD-14).
* Направление d: LONG → +1, SHORT → −1 (SHORT: gross =
  (avg_entry − execution_price) × qty; формула симметрична через
  множитель d).

## 3. Нереализованный PnL (PD-9 — только диагностика)

```
unrealized_pnl = (mark − avg_entry_price) × remaining_qty × d − unpaid_fees_share
```

* **mark** — ТОЛЬКО валидная `ReferencePrice` (VP-6), явно переданная
  в снимок; якоря (epoch, state_version) обязаны удовлетворять
  PD-20-протоколу свежести.
* Вычисляется ТОЛЬКО в PortfolioView (диагностическое поле); НЕ
  входит в RISK_CONTEXT_SECTIONS [ФАКТ H7.2.3 — шесть групп
  фиксированы]; НЕ расширяет Risk Gate schema (PD-9); НЕ используется
  для автоматических решений (VPM решений не принимает).
* mark отсутствует/устарел/чужая эпоха → `unrealized_pnl=None` +
  причина {MARK_NOT_PROVIDED | MARK_STALE | MARK_EPOCH_MISMATCH} —
  ЯВНЫЙ unavailable/indeterminate, НЕ ноль (PD-9/PD-15).
* fees в unrealized: v1 — gross-вычисление; неоплаченная доля
  комиссий не вычитается (fees учитываются в realized на переходах;
  факт фиксируется в completeness-диагностике; PD-8).

## 4. Period PnL и loss streak (PD-14 — RESOLVED)

### 4.1. Period PnL

* Период = `stream_epoch` (PD-14): RESET начинает новую эпоху; PnL
  разных эпох НЕ смешиваются; агрегат новой эпохи стартует с 0
  (истинное значение, не подстановка).
* `period_pnl` = Σ realized_pnl_delta переходов CLOSED текущей эпохи.
  RESET_CLEARING НЕ входит (не торговый результат — PD-11/PD-14).
  unrealized НЕ входит (диагностика — PD-9).
* История прошлых эпох — в append-only journal (PD-13/DC-2(б));
  кросс-эпохальная кумулятивность — вне v1 (при потребности —
  пересчёт из журнала владельцем вне VPM).
* Wall-clock периоды отсутствуют (если не предусмотрены отдельным
  контрактом — PD-14).

### 4.2. Loss streak (правила — закрытый словарь исходов)

| Исход (переход) | Условие | streak |
|---|---|---|
| `LOSS` | CLOSED с realized_pnl_delta < 0 | +1 |
| `WIN` | CLOSED с realized_pnl_delta > 0 | сброс в 0 |
| `BREAKEVEN` | CLOSED с realized_pnl_delta == 0 | БЕЗ изменения |
| `RESET_CLEARING` | любой | БЕЗ изменения (не обычный торговый результат — PD-11/PD-14) |

* Streak увеличивается ТОЛЬКО после ПОЛНОГО закрытия с отрицательным
  realized (частичных закрытий в v1 нет — PD-5; DECREASED-исходов
  не существует).
* Streak scoped на эпоху (история — в журнале); счётчик — мутабельное
  состояние, очищается при RESET (DC-2(а) [ФАКТ]).

## 5. RESET-учёт (PD-11 — RESOLVED)

При RESET с открытой позицией — БЕЗ фиктивного закрытия:

1. `RESET_CLEARING`: exit_price=None; fees_amount=None;
   realized_pnl_delta=None; pnl_unresolved=True; статус вхождения →
   CLEARED (не CLOSED — «не обычная закрытая сделка»).
2. Никакой искусственной цены, фиктивной комиссии, вымышленного
   realized PnL (все три поля None — не ноль!).
3. Диагностическая информация о незавершённой позиции СОХРАНЯЕТСЯ:
   payload записи RESET_CLEARING содержит полный pre-reset снимок
   {remaining_qty, avg_entry_price, opened_qty, direction,
   opened-якоря, родословная, unrealized на момент сброса (если
   mark передан)} — append-only навсегда.
4. Согласование со статистикой: period_pnl без изменений (не
  начисляется); streak без изменений (RESET_CLEARING-исход);
  RiskContext новой эпохи: active_positions_count=0 (FLAT-истина),
  exposure=0 при подтверждённом FLAT (PD-10), period_pnl=0 (новая
  эпоха), consecutive_losses=0 (сброс при очистке состояния —
  DC-2(а)); completeness-диагностика PNL_UNRESOLVED_PRESENT
  информирует адаптер о наличии незавершённых вхождений в истории.

## 6. Экспозиция (PD-10 — RESOLVED)

| Правило | Значение |
|---|---|
| базис | MARK_PRICE: exposure = remaining_qty × mark × direction_sign |
| scope | один runtime_instance_id (total_exposure = Σ внутри инстанса; НЕ глобальный счёт/приложение) |
| мульти-инструмент | агрегирование только в пределах инстанса И при совместимых единицах (units_policy — PD-12); несовместимость → total_exposure=None + UNITS_INCOMPATIBLE (не ноль) |
| FLAT | exposure = 0 — ИСТИННОЕ значение, только если состояние подтверждает отсутствие активной позиции И данные валидны (PD-10) |
| missing mark | instrument_exposure=None + причина (MARK_NOT_PROVIDED/STALE/EPOCH_MISMATCH); НИКОГДА не ноль |
| кросс-инстанс | НЕ реализуется (PD-10: отдельная будущая задача; V-10 подтверждён отложенным) |

`direction_sign`: LONG → +1; SHORT → −1 (знаковая экспозиция;
нетто-семантика внутри инстанса — PD-10 допускает только при
совместимых единицах).

## 7. Комиссии и проскальзывание (PD-8 — RESOLVED)

* `fees_policy` = {mode: PER_TRANSITION_AMOUNT, entry_fee_amount:
  float ≥ 0 (ОБЯЗАТЕЛЬНО), exit_fee_amount: float ≥ 0 (ОБЯЗАТЕЛЬНО),
  fee_policy_version}. Отсутствие значения ≠ 0: нет поля в
  конфигурации → `PositionConfigError` (fail-closed). Явный 0
  допустим.
* Комиссия применяется в том же переходе, который она сопровождает
  (OPENED — entry_fee; CLOSED — exit_fee); входит в
  realized_pnl_delta CLOSED (§2); RESET_CLEARING — без комиссии.
* Никаких скрытых ставок/тарифов/автомоделей издержек (PD-8);
  RATE_OF_NOTIONAL-режим H.7.3.0 удалён.
* Slippage: НЕ моделируется VPM; только provenance-поле
  ExecutionPrice (provider помечает скорректированную цену — PD-8);
  VPM фиксирует факт в журнале перехода.

## 8. Единицы и валюта (PD-12 — RESOLVED)

* Арифметика unitless (float); единицы/валюта — ЯВНЫЕ метки
  `units_policy` = {quantity_unit, price_currency, value_unit,
  units_policy_version} в policy scope (НЕ в принятых upstream-
  контрактах — задание PD-12 запрещает добавление полей в DC-5/DC-6/
  RiskContext; метаданные — в H.7.3-контракте политики).
* Автоконвертация ЗАПРЕЩЕНА (нет источника курсов [ФАКТ]); суммирование
  несовместимых валют/единиц ЗАПРЕЩЕНО: агрегат → None +
  UNITS_INCOMPATIBLE (или отклонение операции при явном конфликте в
  политике).
* По построению slot-scope единицы всех позиций инстанса идентичны
  (одна политика) — проверка совместимости является контролем
  целостности конфигурации, не расчётом.

## 9. Точность и детерминизм (PD-7)

* IEEE-754 double; порядок операций фиксирован (§2/§3 формулы +
  порядок потока) → побитовая воспроизводимость (N-23).
* Округления НЕТ (ROUNDING_POLICY=NONE — PD-7); квантование —
  только upstream с provenance; хеши — canonical_json
  (allow_nan=False) [ФАКТ].
* Валидация чисел: конечные float; bool запрещён; NaN/±Infinity
  запрещены; qty > 0; price > 0; fees ≥ 0 (нарушение —
  PositionInputError/PositionConfigError по контуру).

## 10. Отсутствующие данные (сводка; PD-15)

| Данные | Ситуация | Поведение | Запрещено |
|---|---|---|---|
| execution price | нет/невалидна/stale/чужая эпоха | переход отклонён (EXECUTION_PRICE_REJECTED + reason) | сделка по 0/last-known/авто-цене |
| direction/qty | политика неполна | POSITION_DATA_UNAVAILABLE + reason; позиция не открывается | молчаливый LONG/расчётный qty |
| mark (снимки) | нет/stale/чужая эпоха | unrealized=None, exposure=None + причина | подстановка 0 |
| единицы | несовместимы | total_exposure=None + UNITS_INCOMPATIBLE | суммирование |

Инвариант: realized_pnl любого вхождения == Σ realized_pnl_delta
его CLOSED-переходов (v1: один член); period_pnl == Σ delta
CLOSED-переходов эпохи; пересчёт из журнала — бит-в-бит тот же
результат (контрольная проверка ROADMAP группа D; PD-13).
