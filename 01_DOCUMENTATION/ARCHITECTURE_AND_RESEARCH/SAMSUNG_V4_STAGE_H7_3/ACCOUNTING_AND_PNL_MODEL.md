# SAMSUNG V4 — STAGE H.7.3.3
# ACCOUNTING_AND_PNL_MODEL — ДЕТЕРМИНИРОВАННАЯ МОДЕЛЬ УЧЁТА И PNL

**Дата:** 2026-12-02 (редакция H.7.3.3 — Targeted Critical Corrections
& Protocol Consistency Verification; DOCUMENTATION ONLY).
**База:** `b90e2f79d41c9dc7e6d95ddc282854a5f90b43c8` (H.7.3.2).
**Статус:** реализует РЕШЁННЫЕ решения владельца PD-4/PD-5/PD-8/
PD-9/PD-10/PD-11/PD-12/PD-14/PD-15 (протокол —
`H7_3_1_OWNER_DECISIONS.md`); редакции H.7.3.2/H.7.3.3 устраняют
**Блокер №3 / CORRECTION-3** (комиссия за вход в realized/period_pnl;
разделение непогашенной и исторической комиссий — проверка:
`H7_3_3_FEES_ACCOUNTING_VERIFICATION.md`). Принципы: missing ≠ 0; никакого двойного счёта;
никакого скрытого sizing/partial mechanics; никакой маржи/левериджа.

---

## 1. Инвентаризация учётных величин (v1.2)

| Величина | Где | Как считается | Решение |
|---|---|---|---|
| `opened_qty`, `remaining_qty` | вхождение | политика (PD-4); v1: remaining == opened до CLOSED/CLEARED → 0 | PD-5 |
| `avg_entry_price` | вхождение | цена ExecutionPrice открытия; НЕ пересчитывается (нет INCREASED) | PD-2/PD-5 |
| `accrued_entry_fee` | вхождение | НЕПОГАШЕННАЯ entry fee, ожидающая включения в результат закрытия: начисляется при OPENED, вычитается из realized РОВНО ОДИН раз при CLOSED (погашение → 0); после RESET_CLEARING СОХРАНЯЕТСЯ как неразрешённый остаток | PD-8 (CORRECTION-3) |
| `realized_pnl` (вхождение) | вхождение | единственный член CLOSED-перехода (v1 без partial) | PD-5 |
| `fees_paid_total` | вхождение | ИСТОРИЧЕСКАЯ сумма начисленных комиссий за весь жизненный цикл вхождения (никогда не уменьшается): +entry при OPENED, +exit при CLOSED; сохраняется при RESET_CLEARING; восстанавливается replay/recover бит-в-бит | PD-8 (CORRECTION-3) |
| `period_pnl` (экземпляр) | мутабельный агрегат эпохи | Σ realized_pnl_delta CLOSED-переходов текущей эпохи (обе комиссии уже внутри каждого delta) | PD-14 (Блокер №3) |
| `consecutive_losses` | мутабельный агрегат эпохи | правила исходов PD-14 | PD-14 |
| `instrument_exposure` | снимок | remaining_qty × mark × sign — при валидном mark | PD-10 |
| `total_exposure` | снимок | Σ по инструментам инстанса; совместимость единиц обязательна | PD-10/PD-12 |
| `unrealized_pnl` | снимок (не хранится) | (mark − avg_entry) × remaining_qty × sign − accrued_entry_fee − exit_fee_amount | PD-8/PD-9 |
| entry/current notional | снимок | qty × цена (entry или mark) | PD-10 |

## 2. Реализованный PnL — строгое определение (Блокер №3 — РЕШЕНИЕ)

**Модель учёта комиссий v1.3 (CORRECTION-3 — три раздельных
понятия):** (1) `accrued_entry_fee` — НЕПОГАШЕННАЯ entry fee,
ожидающая включения в результат закрытия; (2) `fees_paid_total` —
ИСТОРИЧЕСКАЯ сумма фактически начисленных комиссий за весь жизненный
цикл вхождения (никогда не уменьшается); (3) `exit_fee_amount` —
комиссия конкретного закрывающего перехода. Entry fee начисляется
на ПОЗИЦИЮ при OPENED (НЕ как реализованный убыток — OPENED не
создаёт торгового результата); при CLOSED обе комиссии вычитаются из
gross РОВНО ОДИН раз, accrued_entry_fee обнуляется погашением, а
fees_paid_total СОХРАНЯЕТ обе комиссии. Повторное вычитание
структурно невозможно (v1: одно открытие ↔ одно закрытие; PD-2/PD-5).

Для вхождения p с направлением d ∈ {LONG=+1, SHORT=−1} (d — только
из direction_policy OWNER_MAPPING, PD-3):

```
OPENED-переход:
  fees_amount(перехода) = entry_fee_amount (policy)  # начисление РОВНО ОДИН РАЗ
  accrued_entry_fee     = entry_fee_amount           # НЕПОГАШЕННАЯ (ожидает закрытия)
  fees_paid_total       = 0 + entry_fee_amount       # ИСТОРИЧЕСКАЯ сумма
  realized_pnl_delta    = None                       # НЕТ торгового результата

CLOSED-переход:
  gross = (execution_price − avg_entry_price) × opened_qty × d
  fees_amount(перехода)        = exit_fee_amount (policy)   # exit_fee конкретного перехода
  fees_paid_total              = fees_paid_total + exit_fee_amount
                               (= entry_fee_amount + exit_fee_amount — СОХРАНЯЕТ ОБЕ)
  realized_pnl_delta           = gross − accrued_entry_fee − exit_fee_amount
                               # ОБЕ комиссии, РОВНО ОДИН РАЗ
  accrued_entry_fee            → 0 (погашено закрытием)

RESET_CLEARING-переход:
  fees_amount(перехода)        = None (фиктивной exit fee НЕТ)
  realized_pnl_delta           = None
  accrued_entry_fee            = БЕЗ ИЗМЕНЕНИЙ (неразрешённый остаток; в pre-reset снимке)
  fees_paid_total              = БЕЗ ИЗМЕНЕНИЙ (историческая сумма; entry fee УЖЕ
                                 учтена при OPENED — без повторного начисления
                                 и без двойного списания; CORRECTION-3)
```

Свойства модели (все 10 требований §5.2 ТЗ):

1. Entry fee учитывается ровно один раз (начислен при OPENED,
   вычтен при CLOSED; погашение закрывает начисление).
2. Exit fee учитывается ровно один раз (в CLOSED-переходе).
3. OPENED не создаёт ложного реализованного результата
   (realized_pnl_delta=None; period_pnl не меняется; в журнале —
   факт начисления комиссии, не убыток).
4. CLOSED содержит итоговый realized PnL с ОБЕИМИ комиссиями
   (формула выше).
5. `period_pnl` == Σ realized_pnl_delta CLOSED-переходов эпохи —
   точно соответствует CLOSED-результатам (тождество по построению).
6. Replay восстанавливает те же значения (журнал содержит оба
   перехода с fees_amount и delta; порядок операций фиксирован;
   N-23; контрольная сверка — ROADMAP группа D).
7. RESET_CLEARING — без фиктивных комиссий/PnL: fees_amount=None,
   realized_pnl_delta=None; НЕ-погашенный accrued_entry_fee
   фиксируется в pre-reset снимке как sunk cost (не реализуется);
   pnl_unresolved=True (PD-11).
8. Явная комиссия 0 допустима (fees_policy допускает 0.0).
9. Отсутствующая комиссия ≠ нулю: отсутствие обязательного поля
   fees_policy (entry/exit) → PositionConfigError (fail-closed;
   PD-8).
10. Никаких скрытых ставок/автотарифов (единственный режим
    PER_TRANSITION_AMOUNT; RATE_OF_NOTIONAL удалён решением PD-8).

* `execution_price` закрытия — ТОЛЬКО из валидной ExecutionPrice
  (PD-6); CLOSED без валидной цены невозможен.
* **Zero PnL** (delta == 0): законное значение — BREAKEVEN (streak
  не меняется — PD-14); НЕ «нет данных».
* Направление d: LONG → +1, SHORT → −1 (формула симметрична через
  множитель d; SHORT: gross = (avg_entry − execution_price) × qty).
* Инварианты статусов (CORRECTION-3): `OPEN ⇒ accrued_entry_fee ==
  fees_paid_total == entry_fee_amount`; `CLOSED ⇒ accrued_entry_fee
  == 0 И fees_paid_total == entry + exit И realized ==
  gross − fees_paid_total`; `CLEARED ⇒ accrued_entry_fee ==
  fees_paid_total == entry_fee_amount (сохранены, нереализованы)`.
* recover(): `fees_paid_total` восстанавливается из журнала
  (сумма fees_amount по journaled OPENED/CLOSED-переходам
  вхождения) бит-в-бит; повторного начисления нет.
* `fees_amount` перехода — КОПИЯ явной суммы политики (данные
  владельца, не расчёт VPM).

## 3. Нереализованный PnL (PD-9 — только диагностика)

```
unrealized_pnl = (mark − avg_entry_price) × remaining_qty × d
                 − accrued_entry_fee − exit_fee_amount
```

Оценка «если закрыть сейчас по mark»: обе комиссии вычитаются
(entry — начисленная, exit — текущая сумма политики). mark —
ТОЛЬКО валидная ReferencePrice (VP-6) с корректными якорями.
Вычисляется ТОЛЬКО в PortfolioView; НЕ входит в RISK_CONTEXT_SECTIONS
[ФАКТ H7.2.3 — шесть групп фиксированы]; schema не расширяется
(PD-9); НЕ используется для решений. Mark отсутствует/устарел/чужая
эпоха → None + причина {MARK_NOT_PROVIDED | MARK_STALE |
MARK_EPOCH_MISMATCH} — ЯВНЫЙ unavailable, НЕ ноль.

## 4. Period PnL и loss streak (PD-14)

### 4.1. Period PnL

* Период = `stream_epoch` (PD-14): RESET разделяет эпохи; PnL разных
  эпох НЕ смешиваются; агрегат новой эпохи стартует с 0 (истина).
* `period_pnl` = Σ realized_pnl_delta CLOSED-переходов текущей эпохи
  (обе комиссии внутри каждого delta — Блокер №3). RESET_CLEARING
  НЕ входит; unrealized НЕ входит; OPENED-комиссии НЕ входят как
  самостоятельные члены (только внутри CLOSED-delta).
* История прошлых эпох — в append-only journal; wall-clock периоды
  отсутствуют.

### 4.2. Loss streak (закрытый словарь исходов)

| Исход (переход) | Условие | streak |
|---|---|---|
| `LOSS` | CLOSED с realized_pnl_delta < 0 | +1 |
| `WIN` | CLOSED с realized_pnl_delta > 0 | сброс в 0 |
| `BREAKEVEN` | CLOSED с realized_pnl_delta == 0 | БЕЗ изменения |
| `RESET_CLEARING` | любой | БЕЗ изменения (не обычный торговый результат — PD-11/PD-14) |

Streak увеличивается ТОЛЬКО после ПОЛНОГО закрытия с отрицательным
realized; scoped на эпоху; счётчик очищается при RESET.

## 5. RESET-учёт (PD-11)

При RESET с открытой позицией — БЕЗ фиктивного закрытия:

1. RESET_CLEARING: exit_price=None; fees_amount=None;
   realized_pnl_delta=None; pnl_unresolved=True; статус вхождения →
   CLEARED. accrued_entry_fee НЕ реализуется (sunk cost) и
   фиксируется в pre-reset снимке записи (диагностическая информация
   о незавершённой позиции — PD-11).
2. period_pnl/streak НЕ меняются (не начисляется ничего).
3. RiskContext новой эпохи: счётчики с нуля (FLAT-истина;
   PNL_UNRESOLVED_PRESENT в completeness-диагностике информирует
   адаптер о незавершённых вхождениях в истории).

## 6. Экспозиция (PD-10) — без изменений против H.7.3.1

MARK_PRICE-базис: remaining_qty × mark × sign; scope = один
runtime_instance_id; FLAT ⇒ 0 при подтверждённых данных; missing
mark → None + причина (не ноль); несовместимые единицы → None +
UNITS_INCOMPATIBLE; кросс-инстанс — вне v1.

## 7. Комиссии и проскальзывание (PD-8)

fees_policy = {mode: PER_TRANSITION_AMOUNT, entry_fee_amount:
float ≥ 0 (ОБЯЗАТЕЛЬНО), exit_fee_amount: float ≥ 0 (ОБЯЗАТЕЛЬНО),
fee_policy_version}. Отсутствие поля ≠ 0 → PositionConfigError.
Модель начисления/погашения — §2. RESET_CLEARING — без комиссии.
Slippage — только provenance-поле ExecutionPrice (VPM не применяет);
никаких скрытых ставок/тарифов/автомоделей.

## 8. Единицы и валюта (PD-12) — без изменений против H.7.3.1

unitless-арифметика; units_policy {quantity_unit, price_currency,
value_unit} в policy scope; без конвертации; несовместимость →
агрегат недоступен (UNITS_INCOMPATIBLE); upstream-поля не тронуты.

## 9. Точность и детерминизм (PD-7)

IEEE-754 double; фиксированный порядок операций (§2 формулы +
порядок потока) → побитовая воспроизводимость (N-23). Округления
НЕТ (ROUNDING_POLICY=NONE); NaN/±Infinity запрещены; валидация
чисел: конечные float; bool запрещён; qty > 0; price > 0; fees ≥ 0.

## 10. Отсутствующие данные (PD-15; сводка)

| Данные | Ситуация | Поведение | Запрещено |
|---|---|---|---|
| execution price | нет/невалидна/причинность нарушена | переход отклонён (EXECUTION_PRICE_REJECTED + reason) | сделка по 0/last-known/авто-цене |
| direction/qty | политика неполна | POSITION_DATA_UNAVAILABLE; позиция не открывается | молчаливый LONG/расчётный qty |
| fees (политика) | поле отсутствует | PositionConfigError | молчаливый 0 |
| mark (снимки) | нет/stale/чужая эпоха | unrealized=None, exposure=None + причина | подстановка 0 |
| единицы | несовместимы | total_exposure=None + UNITS_INCOMPATIBLE | суммирование |

## 11. Числовые примеры (обязательные проверочные; §5.3 ТЗ)

Все значения вычислены и проверены кодом (scripts/h733_fees_examples.py
у исполнителя; assertions пройдены). Общие параметры: qty=10, если не
указано иное; d — знак направления; checkpoints fees_paid_total — до
открытия / после OPENED / после CLOSED / после RESET_CLEARING / после
recover() (CORRECTION-3).

### Сценарий A — LONG с прибылью

| Величина | Значение |
|---|---|
| Параметры | qty=10; entry=100; exit=110; entry_fee=2; exit_fee=3; d=+1 |
| OPENED | fees_amount=2 (accrued=2; fees_paid_total: 0→**2**); realized_pnl_delta=None; period_pnl Δ=0; streak без изменений |
| gross PnL | (110−100)×10×(+1) = **+100** |
| entry fee | **2** |
| exit fee | **3** |
| итоговый realized PnL (CLOSED) | 100 − 2 − 3 = **+95** (== gross − fees_paid_total) |
| fees_paid_total после CLOSED | **5** (= entry 2 + exit 3; сохраняет обе) |
| fees_paid_total после recover() | **5** (bit-identical; из журнала) |
| period_pnl Δ | **+95** |
| consecutive_losses Δ | WIN → сброс в **0** |
| unrealized на mark=110 (до закрытия) | (110−100)×10 −2 −3 = +95 (диагностика) |

### Сценарий B — LONG с убытком

| Величина | Значение |
|---|---|
| Параметры | qty=10; entry=100; exit=95; entry_fee=2; exit_fee=3; d=+1 |
| fees_paid_total | после OPENED **2** → после CLOSED **5** → после recover() **5** |
| gross PnL | (95−100)×10×(+1) = **−50** |
| entry fee | **2** |
| exit fee | **3** |
| итоговый realized PnL | −50 − 2 − 3 = **−55** |
| period_pnl Δ | **−55** |
| consecutive_losses Δ | LOSS → streak **+1** |

### Сценарий C — SHORT с прибылью

| Величина | Значение |
|---|---|
| Параметры | qty=10; entry=100; exit=90; entry_fee=2; exit_fee=3; d=−1 |
| fees_paid_total | после OPENED **2** → после CLOSED **5** → после recover() **5** |
| gross PnL | (90−100)×10×(−1) = **+100** |
| entry fee | **2** |
| exit fee | **3** |
| итоговый realized PnL | 100 − 2 − 3 = **+95** |
| period_pnl Δ | **+95** |
| consecutive_losses Δ | WIN → сброс в **0** |

### Сценарий D — нулевые комиссии

| Величина | Значение |
|---|---|
| Параметры | qty=10; entry=100; exit=110; entry_fee=0; exit_fee=0; d=+1 (LONG) |
| fees_paid_total | после OPENED **0** → после CLOSED **0** (нулевые комиссии легальны; «нет комиссии» == явный 0 здесь, т.к. суммы ЯВНО заданы политикой) |
| gross PnL | **+100** |
| entry fee | **0** |
| exit fee | **0** |
| итоговый realized PnL | 100 − 0 − 0 = **+100** |
| period_pnl Δ | **+100** |
| consecutive_losses Δ | WIN → сброс в **0** |

### Сценарий E — RESET при открытой позиции

| Величина | Значение |
|---|---|
| Параметры | позиция LONG qty=10 @100; accrued_entry_fee=2; RESET до закрытия |
| RESET_CLEARING | exit_price=**None** (фиктивной цены НЕТ); fees_amount=**None** (фиктивной комиссии НЕТ); realized_pnl_delta=**None** (PnL не выдумывается) |
| accrued_entry_fee | **2 — СОХРАНЯЕТСЯ** (неразрешённый остаток в pre-reset снимке; НЕ обнуляется и НЕ реализуется) |
| fees_paid_total | **2 — СОХРАНЯЕТСЯ** (историческая сумма; entry fee УЖЕ учтена при OPENED; без повторного начисления и без двойного списания) |
| fees_paid_total после recover() | **2** (bit-identical; из журнала) |
| pnl_unresolved | **true**; статус вхождения → CLEARED (не «обычная закрытая сделка») |
| period_pnl Δ | **0** (ничего не начисляется) |
| consecutive_losses Δ | БЕЗ изменения (RESET_CLEARING — не торговый результат) |
| диагностика | pre-reset снимок {qty=10, entry=100, accrued_entry_fee=2, якоря} — в append-only журнале навсегда |

### Сводная таблица (A–D)

| Сценарий | entry | exit | entry_fee | exit_fee | gross | realized | fees_paid_total @OPEN/@CLOSED | period_pnl Δ | streak |
|---|---|---|---|---|---|---|---|---|---|
| A LONG прибыль | 100 | 110 | 2 | 3 | +100 | **+95** | 2 / **5** | +95 | WIN → 0 |
| B LONG убыток | 100 | 95 | 2 | 3 | −50 | **−55** | 2 / **5** | −55 | LOSS → +1 |
| C SHORT прибыль | 100 | 90 | 2 | 3 | +100 | **+95** | 2 / **5** | +95 | WIN → 0 |
| D нулевые комиссии | 100 | 110 | 0 | 0 | +100 | **+100** | 0 / **0** | +100 | WIN → 0 |
| E RESET при открытой | 100 | — | 2 | — | — | **None** | 2 / **2 (сохранены)** | 0 | unchanged |

Инварианты двойного счёта (проверяются replay'ем и тестами группы D;
подтверждение — H7_3_3_FEES_ACCOUNTING_VERIFICATION.md):
`realized_pnl(CLOSED) == gross − fees_paid_total` (ровно один вычет
каждой комиссии; accrued обнулён погашением, историческая сумма
сохраняет обе); `period_pnl == Σ CLOSED-delta` (бит-в-бит; N-23);
`fees_paid_total` монотонно не убывает и восстанавливается
recover() бит-в-бит.
