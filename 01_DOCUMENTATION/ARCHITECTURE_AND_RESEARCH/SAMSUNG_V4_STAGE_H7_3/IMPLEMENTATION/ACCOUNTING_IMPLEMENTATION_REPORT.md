# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION
# ACCOUNTING_IMPLEMENTATION_REPORT — ОТЧЁТ РЕАЛИЗАЦИИ УЧЁТА

**Дата:** 2026-12-03. Норматив: ACCOUNTING_MODEL §1–§9 (действующая
редакция с коррекцией H.7.3.5); fees-модель v1.3 (CORRECTION-3);
ACCOUNTING_AND_PNL_MODEL §11 (эталонные числовые примеры A–E);
PD-3/PD-4/PD-6/PD-7/PD-8/PD-9/PD-10/PD-12/PD-14.

---

## 1. Реализованные расчёты (ТЗ §9.3)

| Величина | Формула/правило | Где | Тест |
|---|---|---|---|
| quantity | ТОЛЬКО quantity_policy (OWNER_FIXED_VALUE/OWNER_MAPPING); FORBIDDEN_QUANTITY_SOURCES недостижимы | policy.QuantityPolicy; manager guard 6 | B7, E10/E11 |
| average price | avg_entry_price = ExecutionPrice открытия; НИКОГДА не пересчитывается (нет усреднения — PD-2) | state_machine.build_opened_occurrence | E3, ACC3 |
| entry fees | OPENED: fees_amount=entry_fee_amount; accrued_entry_fee := entry; fees_paid_total := 0+entry | build_opened_occurrence | E3, ACC1 |
| exit fees | CLOSED: fees_amount=exit_fee_amount; fees_paid_total += exit (== entry+exit); accrued → 0 (погашена РОВНО ОДИН РАЗ) | build_closed_occurrence | E6, ACC1 |
| accrued fees | раздельное понятие: непогашенная входная комиссия; при RESET_CLEARING СОХРАНЯЕТСЯ (sunk cost) | модель v1.3 | ACC5, S1 |
| fees_paid_total | ИСТОРИЧЕСКАЯ сумма; монотонно не убывает; восстанавливается recover() бит-в-бит | модель v1.3; replay after_state | ACC1–ACC5, DET2 |
| realized PnL | CLOSED: gross = (execution_price − avg_entry) × opened_qty × d; realized_delta = gross − accrued − exit; кумулятив вхождения | build_closed_occurrence (DIRECTION_SIGN) | ACC1–ACC4, ACC6 |
| unrealized PnL | ТОЛЬКО диагностика (PD-9; вне schema Risk Gate): (mark − avg_entry) × remaining × d − accrued − exit_fee_amount | views.build_portfolio_view | ACC1, PD10_6 |
| period PnL | Σ realized_pnl_delta CLOSED-переходов ТЕКУЩЕЙ эпохи; период = stream_epoch (PD-14); RESET_CLEARING исключён; новая эпоха = 0 (истинное значение) | manager._apply_closed; on_reset | ACC1/ACC2, S5, ACC5 |
| win/loss | streak: LOSS(delta<0)→+1; WIN(delta>0)→0; BREAKEVEN(delta==0)→без изменений; RESET_CLEARING→без изменений | manager._apply_closed | ACC1–ACC3, ACC6 |
| gross exposure | PD-10 (H.7.3.5): instrument_exposure = remaining_qty × mark; total = Σ (GROSS, ≥0; взаимозачёт запрещён; scope=один rid) | views.build_portfolio_view | PD10_1–PD10_8 |

## 2. Эталонные числовые примеры A–E — точное воспроизведение

| Сценарий | Параметры | Ожидание (документ) | Факт теста |
|---|---|---|---|
| A — LONG прибыль | qty=10; 100→110; fees 2/3 | gross +100; realized +95; fees_paid_total 0→2→5; period Δ+95; streak→0; unrealized@110 = +95 | ACC1: ВСЁ СОВПАЛО |
| B — LONG убыток | 100→95; fees 2/3 | realized −55; fees 2→5; streak+1 | ACC2: СОВПАЛО |
| C — SHORT прибыль | 100→90; fees 2/3; d=−1 | gross +100; realized +95; streak→0; GROSS-экспозиция 10×100 = 1000 (НЕ −1000) | ACC3: СОВПАЛО |
| D — нулевые комиссии | fees 0/0 | realized +100; fees_paid_total 0→0 | ACC4: СОВПАЛО |
| E — RESET при OPEN | LONG qty=10@100; accrued=2 | price/fees/realized = None; accrued=2 и fees_paid_total=2 СОХРАНЕНЫ; pnl_unresolved=True; вне win/loss; recover бит-в-бит | ACC5: СОВПАЛО |

Дополнительно: BREAKEVEN (0 → realized −5 при комиссиях 2/3; streak+1;
без двойного списания — ACC6).

## 3. PD-10 GROSS NON-NEGATIVE EXPOSURE (H.7.3.5) — проверенные значения

* LONG 10×100 → 1000; SHORT 10×100 → 1000; LONG 5×200 → 1000;
  SHORT 5×200 → 1000 (PD10_1).
* Одновременные LONG 10×100 и SHORT 10×100 → total = 2000, НЕ 0
  (PD10_2; один экземпляр, два инструмента).
* Нормативная формула в коде — ЧИСТОЕ произведение
  remaining_qty × mark.price; знаковый множитель направления в
  экспозиции ОТСУТСТВУЕТ (PD10_3 — AST-проверка BinOp-узлов модуля
  views.py; историческая формула SUPERSEDED).
* FLAT ⇒ 0 при подтверждении; после RESET ⇒ 0 (PD10_4).
* Нет mark → None + {MARK_NOT_PROVIDED|MARK_STALE|MARK_EPOCH_MISMATCH};
  ноль вместо отсутствующей цены запрещён; ExecutionPrice не заменяет
  ReferencePrice (PD10_5).
* Направление сохранено в PnL: SHORT unrealized при mark 90 =
  (90−100)×10×(−1) − 2 − 3 = +95 (PD10_6).
* UNITS_INCOMPATIBLE — причина закрытого словаря; v1: одна units_policy
  на экземпляр → runtime-ветка недостижима (документировано; расширение
  кросс-инструментного суммирования — отдельное решение владельца)
  (PD10_7).
* Scope = ОДИН runtime_instance_id; кросс-instance API отсутствует;
  V-10 отложено (PD10_8).

## 4. Детерминизм арифметики (ACCOUNTING §8)

IEEE-754 double; ФИКСИРОВАННЫЙ порядок операций формул §3
(gross → вычитание комиссий; fees_paid_total += exit) → бит-в-бит
воспроизводимость (DET1/DET2). NaN/±Infinity/bool запрещены во всех
числовых полях (fail-closed конструкторов — D3). Округление цены —
NONE (PD-7): только валидация tick_size/price_precision (C17/C18),
никаких молчаливых round()/quantize() (G7).

## 5. Правила «не списывать дважды» и «RESET не создаёт фиктивный PnL»

* Повторное применение CLOSED невозможно (state-реестр PD-17 +
  терминальность) — ACC6 проверяет period_pnl без дубля.
* Entry fee списывается из результата РОВНО ОДИН РАЗ (погашение accrued
  при CLOSED); при RESET_CLEARING — сохраняется вместе с fees_paid_total
  (ACC5: after_state accrued==2, fees==2).
* recover() восстанавливает fees_paid_total бит-в-бит из after_state
  (DET2).
* period_pnl новой эпохи начинается с 0 — истинное значение (PD-14;
  AUD8/S5).
