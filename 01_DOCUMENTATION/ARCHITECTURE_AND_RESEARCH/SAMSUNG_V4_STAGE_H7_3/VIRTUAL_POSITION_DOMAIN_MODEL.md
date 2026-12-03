# SAMSUNG V4 — STAGE H.7.3
# VIRTUAL_POSITION_DOMAIN_MODEL — ДОМЕННАЯ МОДЕЛЬ ВИРТУАЛЬНОЙ ПОЗИЦИИ

**Дата:** 2026-12-03. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**Решения:** PD-1 (identity), PD-2 (одна активная на слот), PD-3
(направление), PD-4 (количество), PD-5 (без частичных), PD-10
(scope экспозиции), PD-12 (единицы) — RESOLVED, приняты как
действующие (H.7.3.1).

---

## 1. Определения

**Слот (slot)** — область уникальности и сопровождения виртуальной
позиции с ключом-зеркалом 4-частного ключа экземпляра H.3 [ФАКТ
manager.py:193-207]:

```
slot_key = (runtime_instance_id, execution_run_id, instrument_id,
            definition_sha256, profile_hash)
```

У одного слота РОВНО ОДНО активное вхождение в любой момент
(PD-2): активные (OPEN) вхождения ∈ {0, 1}.

**Вхождение (occurrence)** — один жизненный цикл позиции внутри
слота: открытие (OPENED) → закрытие (CLOSED по EXIT-кандидату) или
служебная очистка (CLEARED по RESET_CLEARING). Вхождение
идентифицируется парой (slot_key, stream_epoch, position_seq) и
терминально: повторное открытие под тем же `position_id`
невозможно.

**Виртуальная позиция (VirtualPosition, DC-7/V)** — иммутабельный
снимок текущего состояния вхождения: количество, направление,
средняя цена, комиссии, realized PnL, статус, якоря событий,
родословная. Позиция — НЕ контейнер действий и НЕ стратегический
объект: она только отражает факт применённых переходов.

## 2. Отличие виртуальной позиции от сигнала и решения

| Аспект | Решение (H.6/DC-1) | Сигнал (H.7.1/DC-5) | Виртуальная позиция (H.7.3/DC-7) |
|---|---|---|---|
| природа | результат оценки стратегии в момент события | интерпретация решения в закрытый словарь kind | сопровождаемое во времени состояние |
| идентичность | `decision_sha256` | `signal_sha256` | `position_id` (PD-1) |
| жизненный цикл | мгновенный факт | мгновенный факт | длительный: OPEN → CLOSED/CLEARED |
| изменяемость | нет (frozen) | нет (frozen) | изменяется ТОЛЬКО переходами DC-7; каждый снимок frozen |
| связь с риском | не знает о риске | не знает о риске | поставляет данные RiskContext-адаптеру (6 групп) |
| количество/цена | отсутствуют [ФАКТ: DecisionResult не содержит цен] | отсутствуют | ДА — из данных владельца (PD-3/PD-4/PD-6) |
| допускает ли действие | НЕТ (кандидат) | НЕТ (кандидат) | переход — уже применённый факт, но НЕ ордер/исполнение |

Ключевое следствие: сигнал/решение отвечают на вопрос «что
предлагается», вердикт — «что допускается риск-политикой», позиция —
«что фактически стало с виртуальным состоянием». Смешение этих
сущностей (например, трактовка ENTRY_SIGNAL как «позиция открыта»)
— архитектурная ошибка; защита — AI-1/AI-2/AI-3 и guards 0–9.

## 3. Идентичность позиции (PD-1)

```
position_id = canonical_sha256({
    "runtime_instance_id": ...,      # rid входит В PAYLOAD явно
    "execution_run_id": ...,
    "instrument_id": ...,
    "definition_sha256": ...,
    "profile_hash": ...,
    "stream_epoch": <int ≥ 1>,       # эпоха вхождения
    "position_seq": <int ≥ 1>        # номер вхождения в (rid, epoch)
})
```

Свойства:
1. **Детерминированность:** без UUID, часов, случайных счётчиков
   (PD-1; V-9=B). Одинаковый payload → одинаковый id.
2. **RESET-устойчивость:** эпоха и seq в payload структурно
   отличают вхождения разных эпох; после RESET создаётся НОВОЕ
   вхождение с новым seq и новым id — старый id не переиспользуется
   (терминальность CLOSED/CLEARED).
3. **Область уникальности:** `position_id` уникален глобально по
   построению канонического payload (все компоненты slot_key +
   epoch + seq); позиционная диагностика уровня слота (без seq)
   использует `position_key_sha256` = canonical_sha256(slot_key
   + current epoch scope) — отдельное поле, не путать с
   `position_id`.
4. **Инкремент seq:** увеличивается на 1 при КАЖДОМ OPENED в
   пределах (rid, stream_epoch); значение 1 — первое вхождение
   эпохи.

## 4. Идентификаторы scope

* `runtime_instance_id` — масштаб одного экземпляра (PD-10: все
  агрегаты — в пределах ОДНОГО rid; кросс-экземплярное
  агрегирование вне v1).
* `execution_run_id` — масштаб execution run; входит в slot_key.
* `instrument_id` — инструмент (никогда не выводится из figi/ticker
  — только из InstrumentDirectory H.5 [ФАКТ C-1]); входит в
  slot_key и во все якоря.
* `definition_sha256`, `profile_hash` — стратегическая
  идентичность; смена `profile_hash` создаёт новый слот; смена
  `position_config_sha256` (политика VPM) при непустом
  state-реестре запрещена (PD-17; `PositionConfigError`).
* `stream_epoch` — эпоха потока; все ключи нового состояния
  включают epoch (DC-2(в), N-14).
* `position_seq` — номер вхождения.

## 5. Связь с исходным сигналом (родословная, PD-19/N-15)

Каждый переход несёт полную родословную:

```
transition_sha256 → verdict_sha256 → signal_sha256 → decision_sha256
   (+ event_id, event_type, sequence_number, stream_epoch,
      state_version_after, position_config_sha256,
      execution_price_sha256)
```

VPM ВЕРИФИЦИРУЕТ: (а) self-хеши DC-5 (`signal_sha256`) и DC-6
(`verdict_sha256`) при структурной валидации; (б) связку
`verdict.signal_sha256 == signal.signal_sha256` (AI-3); (в) для
цены — `execution_price.signal_decision_sha256 ==
signal.decision_sha256`. `event_id` — провенанс, не ключ
идемпотентности; ключи — PD-17 (EVENT_PROCESSING_AND_IDEMPOTENCY §8).

## 6. Связь с Risk Gate

VPM импортирует публичный `RiskVerdict` и применяет сигнал ТОЛЬКО
при `allowed=True` + связке signal_sha256 (AI-2/AI-3). Обратная
связь: VPM — источник данных шести групп RiskContext через
PortfolioView → glue-адаптер (PD-16). Полный публичный контракт —
`RISK_GATE_INTEGRATION_CONTRACT.md`. VPM НЕ переоценивает вердикты,
НЕ кэширует их для «перезапуска» и НЕ запрашивает вердикт повторно
по обработанному signal_sha256.

## 7. Несколько виртуальных позиций

* **В пределах одного rid** — количество слотов определяется
  количеством пар (execution_run_id, instrument_id,
  definition_sha256, profile_hash); в v1 конвейер H.5 dispatch
  гарантирует ровно один ACTIVE-экземпляр на ключ доставки, поэтому
  практическая модель v1 — один активный слот на rid [ФАКТ
  dispatcher: AMBIGUOUS_TARGET при >1]. VPM хранит состояние ПО
  СЛОТАМ и допускает несколько слотов в структуре данных.
* **ENTRY при открытом вхождении слота** — диагностический no-op
  `ENTRY_IGNORED_POSITION_OPEN` (PD-2; без пирамидинга/усреднения).
* **Кросс-экземплярное агрегирование** (суммарная экспозиция по
  нескольким rid) — НЕ реализуется (PD-10; отдельное решение
  владельца в будущем).

## 8. Состояние позиции: поля VirtualPosition (DC-7/V)

| Поле | Тип | Правило |
|---|---|---|
| `position_id` | str hex64 | §3 |
| `runtime_instance_id` | str | scope |
| `execution_run_id`, `instrument_id`, `definition_sha256`, `profile_hash` | str | slot_key |
| `stream_epoch` | int ≥ 1 | эпоха вхождения |
| `position_seq` | int ≥ 1 | номер вхождения |
| `direction` | str {LONG, SHORT} | ТОЛЬКО из direction_policy OWNER_MAPPING (PD-3) |
| `opened_qty` | float > 0, finite | из quantity_policy (PD-4) |
| `remaining_qty` | float ≥ 0 | v1: == opened_qty до закрытия; 0 после CLOSED/CLEARED (PD-5) |
| `avg_entry_price` | float > 0 | цена открытия (ExecutionPrice); НИКОГДА не пересчитывается |
| `accrued_entry_fee` | float ≥ 0 | непогашенная входная комиссия: начислена при OPENED, списана РОВНО ОДИН РАЗ при CLOSED (→0); при RESET_CLEARING СОХРАНЯЕТСЯ (PD-11; CORRECTION-3) |
| `realized_pnl` | float | кумулятив по CLOSED-переходам вхождения; v1: один терм |
| `fees_paid_total` | float ≥ 0 | ИСТОРИЧЕСКАЯ сумма фактически начисленных комиссий за всю жизнь вхождения; монотонно неубывает; при RESET_CLEARING сохраняется; восстанавливается recover() бит-в-бит (CORRECTION-3) |
| `status` | str {FLAT, OPEN, CLOSED, CLEARED} | FLAT — статус слота; вхождение: OPEN/CLOSED/CLEARED (PD-11) |
| `closed_by` | str {SIGNAL, RESET_CLEARING} \| None | None для OPEN |
| `pnl_unresolved` | bool | True ТОЛЬКО для CLEARED |
| `opened_event_anchor` | Mapping | {event_id, event_type, sequence_number, stream_epoch, state_version_after, event_time} |
| `closed_event_anchor` | Mapping \| None | якорь закрывающего события (SIGNAL или ResetNotice) |
| `opened_signal_sha256` / `closed_signal_sha256` | hex64 \| None | родословная |
| `opened_verdict_sha256` / `closed_verdict_sha256` | hex64 \| None | родословная |
| `opened_execution_price_sha256` / `closed_execution_price_sha256` | hex64 \| None | провенанс цены; closed=None при CLEARED |
| `last_decision_sha256` | hex64 | последнее применённое решение |
| `position_config_sha256` | hex64 | identity политики (N-22) |

Инварианты согласованности (fail-closed при построении):
`CLOSED ⇒ closed_* ≠ None, pnl_unresolved=False, accrued_entry_fee
== 0, fees_paid_total == entry_fee + exit_fee_amount`;
`CLEARED ⇒ closed_by=RESET_CLEARING, pnl_unresolved=True,
closed_execution_price_sha256=None, accrued_entry_fee ==
fees_paid_total == entry_fee_amount (сохранены, не реализованы)`;
`OPEN ⇒ accrued_entry_fee == fees_paid_total == entry_fee_amount`;
`remaining_qty ≤ opened_qty`. NaN/±Infinity/bool запрещены.

## 9. Иммутабельность и хеши

* Все объекты контрактов — frozen dataclass с валидацией при
  конструировании + deep-freeze (прецедент H.2
  validators/immutability.py; `jsonable_copy` для сериализации).
* `transition_sha256 = canonical_sha256(identity_payload)` — все
  поля перехода, кроме самого хеша и `processing_timestamp` (PD-19).
* Никаких «тихих» преобразований форм полей (прецедент H.7.2
  context.py: provided_sections-list отклоняется, а не
  канонизируется).
* Словари значений закрытые; расширение — отдельное решение
  владельца.
