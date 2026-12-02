# SAMSUNG V4 — STAGE H.7.3.0
# VIRTUAL_POSITION_MODEL — МОДЕЛЬ ВИРТУАЛЬНОЙ ПОЗИЦИИ (ПРЕДЛОЖЕНИЕ)

**Дата:** 2026-12-02 (стадия H.7.3.0 — Architecture Discovery & Design).
**База:** `b5463a92d3b50c8c38d1e6d19ecf79c6c3864d5e` (H.7.2.3).
**Статус:** [ПРЕДЛОЖЕНИЕ]. Обосновывает каждое поле модели
`VirtualPosition` (`DATA_CONTRACTS_H7_3.md` §3) и его последствия
для идемпотентности, учёта и аудита (§5 задачи). Контракт DC-7
(`DATA_CONTRACTS.md` §9 H.6.2 [ФАКТ документа]) детализируется,
НЕ переопределяется; решения V-1/V-2/V-3/V-6 (H.6.2) и PD-1…PD-15
(`OWNER_DECISION_MATRIX.md`) остаются за владельцем.

---

## 1. Разделение: identity / мутабельное состояние / события / снимки

Задача §5 требует явно различить четыре категории. Модель строго их
разводит:

| Категория | Объекты | Мутабельность | Пример |
|---|---|---|---|
| Immutable identity/provenance | `position_id`, `position_key`-поля, `position_seq`, родословная (decision/signal/verdict sha), `opened_*_anchor` | НИКОГДА не изменяется | вхождение №3 эпохи 2 экземпляра rid-1 |
| Mutable position state | `remaining_qty`, `avg_entry_price`, `realized_pnl`, `fees_paid`, `status`, `last_transition_anchor`, счётчики экземпляра | изменяется ТОЛЬКО транзишнами §4.1 через FSM | remaining_qty 70 после DECREASED |
| Immutable lifecycle events | записи `PositionJournal` (+ все записи upstream-журналов) | append-only; RESET не очищает | CLOSED-запись с before/after |
| Calculated portfolio snapshots | `PositionView` / `PortfolioView` | перегенерируются по запросу; identity-хешей не имеют | exposure на mark версии v |

Правила: мутабельное состояние выводимо из иммутабельной истории
(воспроизведение журнала — детерминированное); снимки никогда не
записываются в журнал как «состояние» (в payload транзишна снимки
before/after входят как данные события, а не как кэш).

## 2. Position identity (V-1 — уточнение для решения владельца)

### 2.1. Slot-ключ (сфера владения и охват)

`position_key` = (execution_run_id, instrument_id, definition_sha256,
profile_hash) [ПРЕДЛОЖЕНИЕ DC-7: «зеркалирует H.3» — ФАКТ
manager.py:194-195: identity_key = (execution_run_id, instrument_id,
identity.definition_hash, validated.profile_hash)].

* Отображение имён: H.3 `definition_hash` и RunSpec
  `definition_sha256` — ОДНО значение (`definition.definition_sha256()`,
  manager.py:188 [ФАКТ]); VPM использует имя `definition_sha256`
  (прецедент RunSpec/DC-конвертов).
* Slot 1:1 к экземпляру H.3: H.3 гарантирует уникальность
  4-составного ключа (InvalidRuntimeIdentity [ФАКТ manager.py:196-206]),
  т.е. `runtime_instance_id` ↔ position_key — биекция в пределах
  активной сборки. Slot изолирован по прогону: позиции разных
  execution_run_id никогда не смешиваются (изоляция экземпляров
  P-24/S-6 [ФАКТ]).
* Следствие: в v1 у slot ОДНО активное вхождение (PD-2) — модель
  «последовательных вхождений»; мульти-позиционность по инструменту
  потребует либо ключа без definition/profile (агрегация по
  инструменту — иной scope, V-10/PD-10), либо списка вхождений в
  slot (решение владельца).

### 2.2. Вхождения (occurrence) и производный position_id

Slot переживает множество вхождений: FLAT → OPEN → CLOSED → OPEN…
Чтобы идемпотентность, учёт и аудит различали вхождения, вводится
монотонный `position_seq` внутри (rid, stream_epoch): инкремент на
каждом OPENED [ПРЕДЛОЖЕНИЕ — уточнение V-1, PD-1].

`position_id = canonical_sha256({execution_run_id, instrument_id,
definition_sha256, profile_hash, stream_epoch, position_seq})`
[ПРЕДЛОЖЕНИЕ]. Свойства: детерминирован (без времени/случайности —
N-23); уникален; привязан к эпохе (старые эпохи структурно
недостижимы — N-14); не содержит `runtime_instance_id` напрямую
(восстановим через position_key→binding — прецедент исключения
rid из state_payload H.3 [ФАКТ state.py:145-154]; значение rid
учитывается опосредованно через position_key).

Альтернативы для PD-1: (a) составная строка-ключ вместо хеша
(читаемость в аудит-логах); (b) только slot+seq без хеша; (c)
position_id на весь slot (не различает вхождения — отвергнута:
ломает учёт закрытий). Рекомендация — хеш (прецедент identity-хешей
DC-5/DC-6/DC-7).

### 2.3. Инструмент

`instrument_id` — snake_case идентификатор [ФАКТ identity.py:59-64;
`^[a-z][a-z0-9_]{2,63}$`]; VPM НЕ интерпретирует его как figi/ticker
(figi/ticker существуют только в Stage A/H.2 selection-слое [ФАКТ
model.py:51; strategy_api.py:881-882] и в downstream-контракты не
передаются). Позиция наследует instrument_id из SignalRecord
(DC-5 [ФАКТ]) — instrument identity задаётся upstream, не VPM.

## 3. Направление/сторона (обязательный пробел upstream)

**[ФАКТ] Пробел:** ни DecisionResult (decision_model.py:281-306), ни
DC-5, ни DC-6 не несут side/direction; SignalDirection BUY|SELL|HOLD
существует только в Stage A (`strategy_api.py:588-592`) и НЕ
потребляется H.2+ (compat-документ Stage A: только configuration
plumbing). Эквивалента «шорт/лонг» в принятых контрактах нет.

**Следствие:** VPM не может вывести направление из upstream-данных и
НЕ ИЗОБРЕТАЕТ его. Направление вхождения задаёт владелец через
`PositionOperationPolicy.direction_policy` (PD-3):
* `LONG_ONLY` — явная конфигурация «только длинные» (v1-минимум;
  каждый ENTRY открывает LONG);
* `OWNER_MAPPING` — явное правило владельца (per definition/profile/
  instance) со значениями {LONG, SHORT}.
Отсутствие/неполнота политики направления → `PositionConfigError`
(слой не активируется; fail-closed N-20) либо диагностическая запись
DIRECTION_UNAVAILABLE на apply (PD-15) — НЕ молчаливый LONG.

«Реверс» (EXIT сверх remaining → SHORT) в v1 ЗАПРЕЩЁН: EXIT закрывает
не более remaining_qty (PD-5); инвариант `remaining_qty ≥ 0`.

## 4. Количество, цены, fees — только данные владельца

* **Количество** (`opened_qty`, `remaining_qty`, `qty_delta`): число
  (float; bool запрещён; конечное; >0 для открытия; ≥0 для остатка).
  Источник — `quantity_policy` [V-2, PD-4]: фиксированное значение
  владельца или правило; sizing-слой upstream отсутствует [ФАКТ —
  ни H.2, ни H.3, ни H.6 не содержат quantity]; единицы — метка
  владельца (прецедент RISK_POLICY_MODEL §1.5 H.7.2). Лоты/дробность
  не проверяются VPM (проверка делимости — ответственность
  политики владельца; PD-4).
* **Entry price** (`avg_entry_price`): ТОЛЬКО из `MarketDataView` по
  `price_basis` (V-3, PD-6) [ФАКТ: state_payload().last_bar.close /
  last_price — единственные публичные источники цен]. OPENED без
  цены невозможен (POSITION_DATA_UNAVAILABLE; ноль запрещён).
* **Exit price**: аналогично entry — из view применяющего события
  (PD-6); для DECREASED/CLOSED обязательна.
* **Fees/slippage** (`fees_paid`, `fees_amount`): ТОЛЬКО явная
  модель владельца `fees_policy` [V-4, PD-8]; «комиссия = 0» —
  допустимое ЯВНОЕ значение (не умолчание); представление —
  сумма за применение или ставка от notional (выбирает владелец).
  Проскальзывание v1 — только как явная коррекция цены в политике
  владельца (виртуальная «цена исполнения» после slip), без
  имитации рынка (PD-8).
* Все числовые поля: JSON-безопасность (NaN/±Infinity запрещены
  [ФАКТ конвенции]); порядок операций фиксируется порядком потока
  (T-1) → побитовая воспроизводимость IEEE-754 вычислений при
  повторном прогоне (N-23; правила округления — PD-7: v1 без
  молчаливого округления).

## 5. Статусы и timestamps

* `POSITION_STATUS_VALUES` = {FLAT, OPEN, CLOSED} — закрытый словарь;
  FLAT — состояние slot «вхождения нет»; CLOSED — терминальный статус
  ВХОЖДЕНИЯ (occurrence закрыт и неизменяем; reopen запрещён — новое
  вхождение получает новый position_id/seq).
* «Timestamps» жизненного цикла — ТОЛЬКО event-time якоря из данных
  событий: `opened_event_anchor.event_time`, `closed_event_anchor.event_time`
  (ISO-8601 UTC из RuntimeEvent [ФАКТ]); системное время в
  вычислительных полях запрещено (§1 конвенций [ФАКТ]); processing
  timestamp — не-identity поле записи журнала (V-9=B [ПРИНЯТО]).
  Полей «длительность» v1 не содержит (вычислимо из якорей владельцем
  вне слоя).

## 6. Родословная (ancestry) к SignalRecord и RiskVerdict

Каждое вхождение и каждый транзишн хранят:
`decision_sha256` → `signal_sha256` → `verdict_sha256` + полный блок
привязки события (event_id/event_type/sequence_number/stream_epoch/
state_version_after) [N-15; зеркала DC-6 §2.1 H.7.2 — «полный блок
события», S-4].

Открытие: opened_signal_sha256 — DC-5 с signal_kind=ENTRY_SIGNAL,
verdict которого allowed=True [ФАКТ: glue вызывает apply() только при
allowed]. Закрытие: closed_signal_sha256 — EXIT_SIGNAL
(PERMITTED integrity-only pass-through H.7.2). RESET_CLEARING:
родословная — ResetNotice (trigger, stream_epoch_after; event_id
nullable при trigger="api" [ФАКТ notices.py:134-143]) —
`closed_by=RESET_CLEARING`.

VPM НЕ хранит full DecisionResult/RiskVerdict-объекты (только хеши +
якоря; полные записи лежат в журналах upstream-слоёв и Audit Ledger
DC-9 — единственный записывающий в общий аудит [ФАКТ DC-9]).

## 7. Учёт и аудит: последствия схемы

* Идемпотентность привязана к вхождению через decision_sha256: повтор
  применённого решения невозможен без `PositionStateError` — двойное
  открытие/двойная реализация PnL структурно исключены (§9
  ARCHITECTURE; PD-17).
* Частичное закрытие не «двойно-считается»: realized_pnl вхождения —
  кумулятивная сумма realized_pnl_delta транзишнов DECREASED/CLOSED
  (avg-cost метод; PD-5); remaining_qty уменьшается на ту же часть —
  инвариант согласованности проверяется при сборке транзишна
  (`PositionEvaluationError` при расхождении).
* Аудит: каждая запись журнала самоверифицируема (record_sha256) и
  несёт полную родословную — трассировка «сделка → вердикт → сигнал →
  решение → событие» без обращения к приватным полям слоёв (S-4;
  сверка digest'ов Ledger'ом — DC-9 [ФАКТ]).
* «Неудаляемая» история: journal append-only, RESET не очищает
  [ФАКТ DC-2(б)]; учётные агрегаты эпохи пересчитываются из журнала
  при восстановлении (§10 IDEMPOTENCY_REPLAY_AND_RESET.md).
