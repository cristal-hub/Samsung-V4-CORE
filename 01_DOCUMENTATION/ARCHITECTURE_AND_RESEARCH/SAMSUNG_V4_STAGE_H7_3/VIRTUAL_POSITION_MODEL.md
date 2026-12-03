# SAMSUNG V4 — STAGE H.7.3.1
# VIRTUAL_POSITION_MODEL — МОДЕЛЬ ВИРТУАЛЬНОЙ ПОЗИЦИИ

**Дата:** 2026-12-02 (редакция H.7.3.1 — Architecture Decision
Resolution & Consistency Finalization; DOCUMENTATION ONLY).
**База:** `1237f7e62176250809e82dee9fe887dfb92bdfdd`.
**Статус:** модель реализует РЕШЁННЫЕ решения владельца PD-1…PD-20
(протокол — `H7_3_1_OWNER_DECISIONS.md`). Контракт DC-7 (§9 H.6.2
[ФАКТ документа]) детализируется, НЕ переопределяется. Обосновывает
каждое поле `VirtualPosition` (`DATA_CONTRACTS_H7_3.md` §3) и его
последствия для идемпотентности, учёта и аудита.

---

## 1. Разделение: identity / мутабельное состояние / события / снимки

| Категория | Объекты | Мутабельность |
|---|---|---|
| Immutable identity/provenance | `position_id`, slot-поля, `position_seq`, родословная (decision/signal/verdict/execution_price sha), `opened_*_anchor` | НИКОГДА не изменяется |
| Mutable position state | `remaining_qty`, `avg_entry_price`, `realized_pnl`, `fees_paid`, `status`, `pnl_unresolved`, `last_transition_anchor`, watermark'и (PD-20), счётчики экземпляра | изменяется ТОЛЬКО переходами через FSM |
| Immutable lifecycle events | записи `PositionJournal` | append-only; RESET не очищает [ФАКТ DC-2(б)] |
| Calculated snapshots | `PositionView`/`PortfolioView` | перегенерируются; identity-хешей не имеют |

Правила: мутабельное состояние выводимо из иммутабельной истории
(детерминированный replay — PD-13); снимки никогда не записываются
в журнал как «состояние» (before/after в payload — данные события).

## 2. Position identity (PD-1 — RESOLVED)

### 2.1. Slot-ключ

`position_key` = (execution_run_id, instrument_id, definition_sha256,
profile_hash) — зеркало 4-составного ключа экземпляра H.3 [ФАКТ
manager.py:194-195; name mapping: H.3 `definition_hash` ≡
`definition.definition_sha256()` — одно значение, manager.py:188].
Slot 1:1 к экземпляру H.3; изолирован по прогону (P-24/S-6 [ФАКТ]).
`runtime_instance_id` ↔ position_key — биекция в пределах активной
сборки.

### 2.2. Вхождения и производный position_id (PD-1)

`position_seq` — монотонный номер вхождения внутри (rid,
stream_epoch); инкремент на каждом OPENED.
`position_id = canonical_sha256({runtime_instance_id,
execution_run_id, instrument_id, definition_sha256, profile_hash,
stream_epoch, position_seq})` [PD-1 RESOLVED: rid включён явно].

RESET-устойчивость (требование PD-1 «позиция после RESET не может
получить идентичность предыдущей») обеспечена структурно:

1. `stream_epoch` входит в payload — идентичности разных эпох
   различаются битово;
2. терминальные вхождения (CLOSED/CLEARED) не переоткрываются:
   новое вхождение получает новый `position_seq` → новый
   `position_id` (никакого «переиспользования» старой идентичности);
3. никаких случайных UUID / системного времени / случайных счётчиков
   (детерминизм: тот же вход → тот же position_id — N-23).

### 2.3. Инструмент

`instrument_id` — snake_case идентификатор [ФАКТ identity.py:59-64;
`^[a-z][a-z0-9_]{2,63}$`]; НЕ figi/ticker (figi/ticker — только
Stage A/H.2 selection-слой [ФАКТ]; в downstream-контракты не
передаются). Позиция наследует instrument_id из SignalRecord (DC-5
[ФАКТ]).

## 3. Направление (PD-3 — RESOLVED: только явный OWNER_MAPPING)

**[ФАКТ] Пробел upstream:** ни DecisionResult, ни DC-5, ни DC-6 не
несут side/direction; SignalDirection Stage A не потребляется H.2+.

**Решение владельца (PD-3):** направление определяется ТОЛЬКО явным
OWNER_MAPPING {LONG, SHORT}, привязанным к runtime/instrument/config
scope. Автопредположение LONG и вывод из типа сигнала ЗАПРЕЩЕНЫ.

Внедрение: `direction_policy = {mode: OWNER_MAPPING, mappings:
{slot-scope → LONG|SHORT}, direction_policy_version}`. Валидация
при конструировании политики: mappings непусты; значения из
`POSITION_DIRECTION_VALUES`; уникальность scope-ключей. На apply:
отсутствие/противоречивость/невалидность mapping → позиция НЕ
открывается: диагностический `POSITION_DATA_UNAVAILABLE /
DIRECTION_UNAVAILABLE` (состояние не меняется; PD-15). H.7.3.0-режим
LONG_ONLY УДАЛЁН (автопуть запрещён решением). «Реверс» (EXIT сверх
остатка) в v1 не существует (partial отсутствует — PD-5).

## 4. Количество (PD-4 — RESOLVED: только явная конфигурация)

`quantity_policy = {mode: OWNER_FIXED_VALUE | OWNER_MAPPING,
fixed_value | mappings, quantity_policy_version}`. Значение:
конечное float > 0 (bool/NaN/±Infinity запрещены). Запрещённые
источники — закрытый словарь `FORBIDDEN_QUANTITY_SOURCES`
{CANDLE_VOLUME, ACCOUNT_BALANCE, CAPITAL_PERCENT, RISK_PER_TRADE,
ATR, VOLATILITY, STOP_SIZE, COMPUTED_METRIC} (решение PD-4
перечисляет: объём свечи, баланс, процент капитала, риск на сделку,
ATR, волатильность, размер стопа, другие расчётные показатели) —
реализация обязана не содержать ни одного (ROADMAP группа F).
Недоступность значения → `POSITION_DATA_UNAVAILABLE /
QUANTITY_UNAVAILABLE`. Лоты/делимость — не проверяются VPM (нет
данных; единицы — units_policy PD-12).

## 5. Цены и fees в модели (PD-6/PD-7/PD-8 — RESOLVED)

* **Entry price** (`avg_entry_price`): ТОЛЬКО `ExecutionPrice.price`
  открытия (OWNER_EXPLICIT; полный контракт —
  `EXECUTION_PRICE_PROVENANCE_CONTRACT.md`). VPM не выбирает цену:
  отсутствие/невалидность/устаревание/чужая эпоха/нарушение
  причинности → `EXECUTION_PRICE_REJECTED` с reason из
  `POSITION_DATA_UNAVAILABLE_REASONS` (переход отклонён; PD-6/PD-15).
  OPENED без валидной ExecutionPrice НЕВОЗМОЖЕН (никаких fallback —
  `FORBIDDEN_PRICE_FALLBACKS`).
* **Exit price**: аналогично — из ExecutionPrice закрывающего
  сигнала; CLOSED без валидной цены невозможен. RESET_CLEARING —
  БЕЗ цены (PD-11: exit_price=None).
* **Fees** (`fees_paid`, `fees_amount`): `fees_policy` PD-8 —
  единственный режим PER_TRANSITION_AMOUNT; обязательные явные суммы
  entry_fee_amount/exit_fee_amount (отсутствие поля в конфигурации →
  `PositionConfigError`; None ≠ 0; явный 0 допустим); RESET_CLEARING
  — fees_amount=None. Slippage — только provenance-поле
  ExecutionPrice (VPM не моделирует).
* Точность (PD-7): ROUNDING_POLICY=NONE — VPM не округляет/не
  квантует; несоответствие tick_size/price_precision (если заданы) →
  `EXECUTION_PRICE_REJECTED / PRICE_PRECISION_MISMATCH`; нормализация
  — только upstream с отражением в provenance.

## 6. Статусы и timestamps

`POSITION_STATUS_VALUES` = {FLAT, OPEN, CLOSED, CLEARED} (PD-11):

* FLAT — состояние slot «активного вхождения нет» (штатное; 0
  позиций — истинное значение, не «нет данных»);
* OPEN — активное вхождение;
* CLOSED — терминальный статус вхождения, закрытого по сигналу
  (обычная закрытая сделка — участвует в PnL/streak);
* CLEARED — терминальный статус вхождения, сброшенного RESET'ом
  (pnl_unresolved=True; НЕ обычная закрытая сделка; не участвует в
  win/loss-статистике — PD-11/PD-14).

Переоткрытие под старым position_id НЕВОЗМОЖНО (задание §4.1: «в v1
не должно оставаться неоднозначности»): CLOSED/CLEARED — терминальны;
новое вхождение — новый seq → новый position_id (PD-1).

Timestamps — только event-time якоря из данных событий (ISO-8601
UTC); системное время в вычислительных полях запрещено [ФАКТ
конвенций]; processing timestamp — не-identity (V-9=B [ПРИНЯТО]).

## 7. Родословная (ancestry) — N-15 + provenance цены

Каждое вхождение и переход хранят: `decision_sha256` →
`signal_sha256` → `verdict_sha256` + блок привязки события
(event_id/event_type/sequence_number/stream_epoch/
state_version_after) + `execution_price_sha256` (PD-6) +
`position_config_sha256` (N-22).

Открытие: opened_signal_sha256 — DC-5 с signal_kind=ENTRY_SIGNAL и
verdict.allowed=True. Закрытие: closed_signal_sha256 — EXIT_SIGNAL
(PERMITTED integrity-only pass-through H7.2.3). RESET_CLEARING:
родословная — ResetNotice (trigger, stream_epoch_after; event_id
nullable при trigger="api" [ФАКТ notices.py:134-143]);
closed_by=RESET_CLEARING; pnl_unresolved=True.

VPM НЕ хранит полные объекты DC-5/DC-6 (только хеши+якоря; полные
записи — в журналах upstream и будущем Ledger DC-9 [ФАКТ]).

## 8. Учёт и аудит: последствия схемы

* Идемпотентность: state-registry по (rid, epoch, decision_sha256)
  для {OPENED, CLOSED, RESET_CLEARING}; повтор → `PositionStateError`
  (PD-17); диагностические исходы — отдельный dedup-реестр
  (rid, epoch, decision_sha256, diagnostic_kind) — повторная
  доставка одного события не плодит журнальные строки.
* Двойной счёт исключён структурно: v1 без partial (PD-5) —
  realized_pnl вхождения = единственный член CLOSED-перехода;
  remaining_qty: opened_qty → 0 одним переходом.
* Аудит: каждая запись самоверифицируема (record_sha256) и несёт
  полную родословную + provenance цены; трассировка «сделка →
  вердикт → сигнал → решение → событие + цена» без приватных полей.
* Неудаляемая история: journal append-only; RESET не очищает [ФАКТ
  DC-2(б)]; CLEARED-вхождения сохраняют полный pre-reset снимок в
  записи RESET_CLEARING (диагностическая информация о незавершённой
  позиции — PD-11).
