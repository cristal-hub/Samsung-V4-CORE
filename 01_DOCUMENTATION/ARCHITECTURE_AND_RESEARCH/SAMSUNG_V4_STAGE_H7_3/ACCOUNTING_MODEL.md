# SAMSUNG V4 — STAGE H.7.3
# ACCOUNTING_MODEL — МОДЕЛЬ ВИРТУАЛЬНОГО УЧЁТА ПОЗИЦИИ

**Дата:** 2026-12-03. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**Решения:** PD-4 (количество), PD-6 (цена), PD-7 (округление),
PD-8 (комиссии), PD-9 (unrealized), PD-10 (экспозиция), PD-12
(единицы), PD-14 (period/streak) — RESOLVED, приняты как
действующие; fees-модель v1.3 (CORRECTION-3) — принята.
**Запрет задания:** не вводить торговую стратегию, расчёт сигналов
или оптимизацию параметров; для расчётов без утверждённого
источника данных — помечать ОТКРЫТЫМ РЕШЕНИЕМ, не придумывать
значения (§9).
**Коррекция H.7.3.5 (2026-12-03):** владелец утвердил новую
семантику PD-10 — GROSS NON-NEGATIVE EXPOSURE
(`instrument_exposure = remaining_qty × mark`; `total_exposure
= Σ instrument_exposure`; без знака направления; взаимозачёт
LONG/SHORT запрещён; направление сохранено в PnL-модели).
Нормативная запись —
H7_3_5_PD10_GROSS_EXPOSURE_OWNER_DECISION.md; историческая
формула со `sign(direction)` — SUPERSEDED. §6 приведён к новой
формуле; разделы PnL (§2–§5), комиссии, RESET, единицы — БЕЗ
изменений.

---

## 1. Составляющие виртуального состояния

| Составляющая | Поле/правило | Источник значения |
|---|---|---|
| виртуальное количество | `opened_qty` (float > 0, finite), `remaining_qty` (float ≥ 0) | ТОЛЬКО quantity_policy владельца (PD-4): OWNER_FIXED_VALUE или OWNER_MAPPING; запрещённые источники — закрытый словарь FORBIDDEN_QUANTITY_SOURCES = {CANDLE_VOLUME, ACCOUNT_BALANCE, CAPITAL_PERCENT, RISK_PER_TRADE, ATR, VOLATILITY, STOP_SIZE, COMPUTED_METRIC} |
| направление позиции | `direction` ∈ {LONG, SHORT} | ТОЛЬКО direction_policy OWNER_MAPPING (PD-3); auto-LONG/вывод из типа сигнала ЗАПРЕЩЕНЫ; недоступно → POSITION_DATA_UNAVAILABLE/DIRECTION_UNAVAILABLE |
| средняя цена | `avg_entry_price` (float > 0) | ТОЛЬКО ExecutionPrice открытия; НИКОГДА не пересчитывается (нет усреднения — нет пересчёта; PD-2) |
| изменения количества | v1: ТОЛЬКО 0 → opened_qty → 0 | PD-5: частичные операции UNSUPPORTED_IN_V1 |
| частичные сокращения | не поддерживаются | PD-5; явный диагностический отказ |
| полное закрытие | remaining_qty → 0, статус CLOSED | EXIT@OPEN + валидная ExecutionPrice |
| накопленные изменения | `realized_pnl` (кумулятив CLOSED-дельт), `fees_paid_total` (монотонно неубывает) | только из переходов журнала |
| идентичность операций | transition_sha256 / position_id / реестры PD-17 | EVENT_PROCESSING_AND_IDEMPOTENCY §8 |
| согласованность после повторных событий | инварианты PD-17 + advance no-op + терминальность | VIRTUAL_POSITION_LIFECYCLE §5 |

## 2. Модель комиссий v1.3 (PD-8; CORRECTION-3)

Три РАЗДЕЛЬНЫХ понятия — не смешивать:

1. **`accrued_entry_fee`** — непогашенная ВХОДНАЯ комиссия,
   «ожидает закрытия»: начисляется при OPENED; списывается из
   результата РОВНО ОДИН РАЗ при CLOSED (затем == 0); при
   RESET_CLEARING СОХРАНЯЕТСЯ (нереализованный остаток — sunk cost
   в pre-reset снимке).
2. **`fees_paid_total`** — ИСТОРИЧЕСКАЯ сумма фактически
   начисленных комиссий за всю жизнь вхождения: монотонно неубывает;
   +entry_fee при OPENED, +exit_fee_amount при CLOSED; при
   RESET_CLEARING СОХРАНЯЕТСЯ (без повторного начисления и без
   двойного списания); восстанавливается recover() бит-в-бит.
3. **`exit_fee_amount`** — комиссия КОНКРЕТНОГО закрывающего
   перехода (поле fees_amount перехода CLOSED).

Политика (fees_policy, VP-2): `mode: PER_TRANSITION_AMOUNT`;
`entry_fee_amount: float ≥ 0` — ОБЯЗАТЕЛЬНОЕ поле;
`exit_fee_amount: float ≥ 0` — ОБЯЗАТЕЛЬНОЕ поле; явный 0
допустим; ОТСУТСТВИЕ поля ≠ 0 → `PositionConfigError` при
конструировании (fail-closed, PD-8).

## 3. Формулы переходов

```
OPENED:
  fees_amount           = entry_fee_amount
  accrued_entry_fee     = entry_fee_amount
  fees_paid_total       = 0 + entry_fee_amount
  realized_pnl_delta    = None

CLOSED:
  gross                 = (execution_price − avg_entry_price) × opened_qty × d
                          d = +1 (LONG); d = −1 (SHORT)
  fees_amount           = exit_fee_amount
  fees_paid_total      += exit_fee_amount        # == entry + exit (сохраняются обе)
  realized_pnl_delta    = gross − accrued_entry_fee − exit_fee_amount
                          # ОБЕ комиссии, КАЖДАЯ РОВНО ОДИН РАЗ
  accrued_entry_fee     → 0 (погашена)

RESET_CLEARING:
  fees_amount = None; realized_pnl_delta = None
  accrued_entry_fee — БЕЗ ИЗМЕНЕНИЙ; fees_paid_total — БЕЗ ИЗМЕНЕНИЙ
```

Инварианты статусов:
`OPEN ⇒ accrued_entry_fee == fees_paid_total == entry_fee_amount`;
`CLOSED ⇒ accrued_entry_fee == 0 AND fees_paid_total == entry + exit
AND realized == gross − fees_paid_total`;
`CLEARED ⇒ accrued_entry_fee == fees_paid_total == entry_fee_amount
(сохранены, не реализованы)`.

## 4. Realized PnL и период

* `realized_pnl` вхождения — кумулятив realized_pnl_delta по
  CLOSED-переходам; v1: один терм (одно вхождение = одно закрытие).
* `period_pnl` (группа CUMULATIVE_RESULT RiskContext) = Σ
  realized_pnl_delta CLOSED-переходов ТЕКУЩЕЙ эпохи; период =
  `stream_epoch` (PD-14; wall-clock НЕ используется); RESET_CLEARING
  и unrealized исключены; новая эпоха начинается с 0 (0 — истинное
  значение); история эпох — в append-only журнале.
* Нулевой PnL (delta == 0) — легальный BREAKEVEN (streak без
  изменений).
* Проверенные числовые примеры A–E (референс:
  ACCOUNTING_AND_PNL_MODEL.md §11 существующего набора): пример A —
  qty=10, entry=100, exit=110, fees 2/3 → gross +100,
  realized = 100 − 2 − 3 = +95, fees_paid_total 2→5; пример E —
  RESET при открытой позиции → все денежные поля перехода None,
  accrued=2 и fees_paid_total=2 СОХРАНЕНЫ.

## 5. Unrealized PnL — только диагностика (PD-9)

`unrealized_pnl = (mark − avg_entry_price) × remaining_qty × d −
accrued_entry_fee − exit_fee_amount` — вычисляется ТОЛЬКО в
PortfolioView при валидном ReferencePrice; НЕ входит в
RISK_CONTEXT_SECTIONS (schema Risk Gate не расширяется); без
mark/stale/чужой-эпохи mark → None + причина
{MARK_NOT_PROVIDED | MARK_STALE | MARK_EPOCH_MISMATCH}; никакой
автоматической связи unrealized → переходы.

## 6. Экспозиция (PD-10)

* База — MARK_PRICE (`valuation_policy.exposure_basis =
  MARK_PRICE`); scope — ОДИН `runtime_instance_id`
  (`valuation_policy.scope = RUNTIME_INSTANCE`); кросс-экземплярное
  агрегирование НЕ реализовано (V-10 подтверждено отложенным).
* НОРМАТИВНАЯ формула (утверждена владельцем, H.7.3.5; запись
  решения — H7_3_5_PD10_GROSS_EXPOSURE_OWNER_DECISION.md):
  `instrument_exposure = remaining_qty × mark`;
  `total_exposure = Σ instrument_exposure` по инструментам
  экземпляра.
* GROSS-свойства: `instrument_exposure ≥ 0` и `total_exposure
  ≥ 0`; LONG и SHORT формируют ПОЛОЖИТЕЛЬНУЮ валовую
  экспозицию; взаимозачёт LONG и SHORT ЗАПРЕЩЁН; направление
  НЕ участвует в знаке экспозиции; направление ПО-ПРЕЖНЕМУ
  участвует в realized/unrealized PnL (§2–§5 — без изменений).
* Числовые проверки (утверждены владельцем): LONG 10 × 100 →
  1000; SHORT 10 × 100 → 1000; LONG 5 × 200 → 1000; SHORT
  5 × 200 → 1000; одновременные LONG 10 × 100 и SHORT 10 × 100
  → total_exposure = 2000 (НЕ 0).
* Историческая формула `instrument_exposure = remaining_qty ×
  mark × sign(direction)` — SUPERSEDED (H.7.3.5): знак SHORT
  давал отрицательное значение и нарушал контракт RiskContext
  H.7.2 (конечное ≥ 0 | None). В активной документации не
  применяется.
* FLAT ⇒ 0 ТОЛЬКО при подтверждённых данных
  (`ZERO_WHEN_CONFIRMED`); нет валидного mark → None + причина
  (MARK_NOT_PROVIDED | MARK_STALE | MARK_EPOCH_MISMATCH);
  ноль вместо отсутствующей цены запрещён; ExecutionPrice НЕ
  заменяет ReferencePrice; несовместимые единицы → None +
  UNITS_INCOMPATIBLE (PD-12).
* Экспозиции — вход группы INSTRUMENT_EXPOSURE / TOTAL_EXPOSURE
  RiskContext (RISK_GATE_INTEGRATION_CONTRACT §2); лимиты — домен
  RiskProfile (Risk Gate), VPM лимитов не содержит.

## 7. Единицы измерения (PD-12)

Арифметика безразмерная; `units_policy {quantity_unit,
price_currency, value_unit}` — явные метки владельца в рамках
политики VPM (НЕ в upstream-контрактах); автоконвертация валют
отсутствует; несовместимость → агрегат недоступен (None + причина),
никогда «пересчёт по курсу».

## 8. Детерминизм арифметики

IEEE-754 double; ФИКСИРОВАННЫЙ порядок операций (см. §3) →
бит-в-бит воспроизводимость (N-23); NaN/±Infinity/bool запрещены во
всех числовых полях (fail-closed при конструировании); округление
цены — ROUNDING_POLICY = NONE (PD-7): несоответствие tick_size/
price_precision → PRICE_PRECISION_MISMATCH / EXECUTION_PRICE_REJECTED
или явная upstream-нормализация с отражением в normalization-
провенансе; никаких молчаливых round()/quantize() в VPM.

## 9. Открытые решения по источникам данных (не придумывать значения)

| Что | Статус | Кому принадлежит |
|---|---|---|
| конкретные значения quantity_policy/direction_mapping/fees/units | ДАННЫЕ ВЛАДЕЛЬЦА (конфигурация реализации) | владелец; VPM только валидирует |
| доверенный provider ExecutionPrice и его price_source_policy | ОБЯЗАТЕЛЬСТВО GLUE/ВЛАДЕЛЬЦА (PD-6) | владелец; VPM только валидирует причинность по якорям |
| provider ReferencePrice (mark) для снимков | ОБЯЗАТЕЛЬСТВО GLUE/ВЛАДЕЛЬЦА | владелец |
| правила выбора цены следующего бара/тика (LATER_EVENT) | БУДУЩАЯ СТАДИЯ (H.7.5/provider; PD-6) | вне H.7.3 |
| кросс-экземплярное агрегирование экспозиции | ОТЛОЖЕНО (PD-10/V-10) | отдельное решение владельца |
| period = stream_epoch вместо wall-clock | РЕШЕНО (PD-14) | — |

Ни один из открытых пунктов не заполняется VPM значениями по
умолчанию: недоступность данных → явный диагностический отказ с
причиной (PD-15), а не вычисленное «приближение».
