# SAMSUNG V4 — STAGE H.7.3.3
# VIRTUAL_POSITION_MODEL — МОДЕЛЬ ВИРТУАЛЬНОЙ ПОЗИЦИИ

**Дата:** 2026-12-02 (редакция H.7.3.3 — Targeted Critical Corrections
& Protocol Consistency Verification; DOCUMENTATION ONLY).
**База:** `b90e2f79d41c9dc7e6d95ddc282854a5f90b43c8` (H.7.3.2).
**Статус:** модель реализует РЕШЁННЫЕ решения владельца PD-1…PD-20
с коррекциями H.7.3.2 (Блокер №3 — accrued_entry_fee). Контракт
DC-7 (§9 H.6.2 [ФАКТ документа]) детализируется, НЕ переопределяется.
Обосновывает каждое поле `VirtualPosition` (DATA_CONTRACTS §3) и его
последствия для идемпотентности, учёта и аудита.

---

## 1. Разделение: identity / мутабельное состояние / события / снимки

| Категория | Объекты | Мутабельность |
|---|---|---|
| Immutable identity/provenance | `position_id`, slot-поля, `position_seq`, родословная (decision/signal/verdict/execution_price sha), `opened_*_anchor` | НИКОГДА не изменяется |
| Mutable position state | `remaining_qty`, `avg_entry_price`, `accrued_entry_fee`, `fees_paid_total`, `realized_pnl`, `status`, `pnl_unresolved`, `last_transition_anchor`, watermark'и + reset_version_anchor (PD-20; CORRECTION-1), счётчики экземпляра | изменяется ТОЛЬКО переходами через FSM |
| Immutable lifecycle events | записи `PositionJournal` | append-only; RESET не очищает [ФАКТ DC-2(б)] |
| Calculated snapshots | `PositionView`/`PortfolioView` | перегенерируются; identity-хешей не имеют |

Правила: мутабельное состояние выводимо из иммутабельной истории
(детерминированный replay — PD-13); снимки никогда не записываются
в журнал как «состояние».

## 2. Position identity (PD-1 — RESOLVED)

### 2.1. Slot-ключ

`position_key` = (execution_run_id, instrument_id, definition_sha256,
profile_hash) — зеркало 4-составного ключа экземпляра H.3 [ФАКТ
manager.py:194-195]. Slot 1:1 к экземпляру H.3; изолирован по
прогону (P-24/S-6 [ФАКТ]).

### 2.2. Вхождения и производный position_id (PD-1)

`position_seq` — монотонный номер вхождения внутри (rid,
stream_epoch); инкремент на каждом OPENED.
`position_id = canonical_sha256({runtime_instance_id,
execution_run_id, instrument_id, definition_sha256, profile_hash,
stream_epoch, position_seq})` [PD-1: rid включён явно].

RESET-устойчивость: (1) `stream_epoch` в payload — идентичности
разных эпох различаются битово; (2) терминальные вхождения
(CLOSED/CLEARED) не переоткрываются — новый seq → новый
position_id; (3) никаких UUID/часов/случайных счётчиков (N-23).
**Position ID не повторяется после RESET** (инвариант ТЗ §6).

### 2.3. Инструмент

`instrument_id` — snake_case [ФАКТ identity.py:59-64]; наследуется
из SignalRecord (DC-5 [ФАКТ]).

## 3. Направление (PD-3 — только явный OWNER_MAPPING)

**[ФАКТ] Пробел upstream:** ни DecisionResult, ни DC-5, ни DC-6 не
несут side/direction.

**Решение владельца (PD-3):** направление — ТОЛЬКО явный
OWNER_MAPPING {LONG, SHORT} по slot-scope. Автопредположение LONG и
вывод из типа сигнала ЗАПРЕЩЕНЫ. Внедрение: direction_policy;
отсутствие/противоречивость → позиция НЕ открывается
(POSITION_DATA_UNAVAILABLE / DIRECTION_UNAVAILABLE). LONG_ONLY
удалён (H.7.3.1). «Реверс» в v1 не существует (partial нет — PD-5).

## 4. Количество (PD-4 — только явная конфигурация)

quantity_policy {OWNER_FIXED_VALUE | OWNER_MAPPING}; конечное
float > 0; `FORBIDDEN_QUANTITY_SOURCES` {CANDLE_VOLUME,
ACCOUNT_BALANCE, CAPITAL_PERCENT, RISK_PER_TRADE, ATR, VOLATILITY,
STOP_SIZE, COMPUTED_METRIC} — реализация не содержит ни одного.
Недоступность → POSITION_DATA_UNAVAILABLE /
QUANTITY_UNAVAILABLE. Лоты/делимость — не проверяются VPM (единицы
— units_policy PD-12).

## 5. Цены и fees в модели (PD-6/PD-7/PD-8; H.7.3.2)

* **Entry price** (`avg_entry_price`): ТОЛЬКО `ExecutionPrice.price`
  открытия (OWNER_EXPLICIT; полный контракт —
  EXECUTION_PRICE_PROVENANCE_CONTRACT.md; причинность — по якорям
  сигнала, БЕЗ watermark-зависимости — Блокер №2). OPENED без
  валидной цены НЕВОЗМОЖЕН (FORBIDDEN_PRICE_FALLBACKS).
* **Exit price**: из ExecutionPrice закрывающего сигнала; CLOSED без
  валидной цены невозможен. RESET_CLEARING — БЕЗ цены (PD-11).
* **Fees** (CORRECTION-3 — модель v1.3, три раздельных понятия):
  * `accrued_entry_fee` — НЕПОГАШЕННАЯ entry fee, ожидающая
    включения в результат закрытия;
  * `fees_paid_total` — ИСТОРИЧЕСКАЯ сумма фактически начисленных
    комиссий за весь жизненный цикл вхождения (никогда не
    уменьшается);
  * `exit_fee_amount` — комиссия конкретного закрывающего перехода;
  * OPENED: `fees_amount = entry_fee_amount`;
    `accrued_entry_fee = entry_fee_amount`;
    `fees_paid_total = 0 + entry_fee_amount`; НИКАКОГО
    realized-результата (OPENED — не торговый исход);
  * CLOSED: `fees_amount = exit_fee_amount`;
    `fees_paid_total += exit_fee_amount` (== entry + exit; СОХРАНЯЕТ
    обе); `realized_pnl_delta = gross − accrued_entry_fee −
    exit_fee_amount` — ОБЕ комиссии, РОВНО один раз; accrued
    погашается (→ 0; инвариант DATA_CONTRACTS §3: CLOSED ⇒
    accrued == 0 И fees_paid_total == entry + exit И realized ==
    gross − fees_paid_total);
  * RESET_CLEARING: fees_amount=None; accrued_entry_fee и
    fees_paid_total СОХРАНЯЮТСЯ (accrued — неразрешённый остаток в
    pre-reset снимке; fees_paid_total — исторический факт: entry fee
    УЖЕ учтена при OPENED; без повторного начисления и без двойного
    списания; PD-11);
  * recover(): fees_paid_total восстанавливается из журнала
    бит-в-бит;
  * обе суммы — ОБЯЗАТЕЛЬНЫЕ поля политики (отсутствие ≠ 0 →
    PositionConfigError; явный 0 допустим; PD-8).
* Точность (PD-7): ROUNDING_POLICY=NONE; несоответствие
  tick_size/price_precision → PRICE_PRECISION_MISMATCH; нормализация
  — только upstream с provenance.

## 6. Статусы и timestamps

`POSITION_STATUS_VALUES` = {FLAT, OPEN, CLOSED, CLEARED} (PD-11):

* FLAT — состояние slot (0 позиций — истина);
* OPEN — активное вхождение;
* CLOSED — терминальный: обычная сделка; accrued_entry_fee == 0;
* CLEARED — терминальный: сброшенная RESET'ом незавершённая позиция
  (pnl_unresolved=True; вне win/loss статистики; НЕ-погашенный
  accrued — sunk cost в снимке).

Переоткрытие под старым position_id НЕВОЗМОЖНО (терминальность +
новый seq/id). Timestamps — только event-time якоря из данных;
processing timestamp — не-identity (V-9=B [ПРИНЯТО]).

## 7. Родословная (ancestry) — N-15 + provenance цены

Каждое вхождение и переход хранят: `decision_sha256` →
`signal_sha256` → `verdict_sha256` + блок привязки события
(event_id/event_type/sequence_number/stream_epoch/
state_version_after) + `execution_price_sha256` (PD-6; с
price_source_policy в объекте цены) + `position_config_sha256`
(N-22).

Открытие: ENTRY_SIGNAL + verdict.allowed=True. Закрытие: EXIT_SIGNAL
(PERMITTED integrity-only pass-through H7.2.3). RESET_CLEARING:
родословная — ResetNotice (state_version_after — якорь baseline
новой эпохи — Блокер №1); closed_by=RESET_CLEARING;
pnl_unresolved=True. VPM НЕ хранит полные объекты DC-5/DC-6 (только
хеши+якоря; полные записи — в журналах upstream и будущем Ledger
DC-9 [ФАКТ]).

## 8. Учёт и аудит: последствия схемы

* Идемпотентность: state-registry по (rid, epoch, decision_sha256)
  для {OPENED, CLOSED, RESET_CLEARING} (RESET_CLEARING — synthetic
  decision-ключ из якоря ResetNotice); повтор → PositionStateError
  (PD-17); диагностические исходы — отдельный dedup-реестр.
* Двойной счёт исключён структурно: v1 без partial; realized
  вхождения = единственный член CLOSED; **entry fee вычитается
  РОВНО один раз (погашение accrued при CLOSED; повторное CLOSED
  невозможно — state-registry + терминальность)** — CORRECTION-3;
  fees_paid_total сохраняет обе комиссии после закрытия и при
  RESET_CLEARING.
* Аудит: каждая запись самоверифицируема (record_sha256) и несёт
  полную родословную + provenance цены; трассировка «сделка →
  вердикт → сигнал → решение → событие + цена» без приватных полей.
* Неудаляемая история: journal append-only; RESET не очищает [ФАКТ
  DC-2(б)]; CLEARED-вхождения сохраняют полный pre-reset снимок
  (вкл. accrued_entry_fee) в записи RESET_CLEARING (PD-11).
