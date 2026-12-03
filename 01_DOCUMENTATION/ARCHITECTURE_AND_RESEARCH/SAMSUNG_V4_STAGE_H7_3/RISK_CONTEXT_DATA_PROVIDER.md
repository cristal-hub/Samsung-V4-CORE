# SAMSUNG V4 — STAGE H.7.3.1
# RISK_CONTEXT_DATA_PROVIDER — ПОСТАВЩИК ДАННЫХ ДЛЯ RISKCONTEXT

**Дата:** 2026-12-02 (редакция H.7.3.1 — Architecture Decision
Resolution & Consistency Finalization; DOCUMENTATION ONLY).
**База:** `1237f7e62176250809e82dee9fe887dfb92bdfdd`.
**Статус:** реализует РЕШЁННЫЕ решения владельца PD-9/PD-10/PD-14/
PD-16/PD-20 (протокол — `H7_3_1_OWNER_DECISIONS.md`). Граница
ответственности зафиксирована upstream [ФАКТ]: контекст собирает
glue-оркестрация (RQ-4 A H.7.2.3); «Risk Gate читает H.3/H.7.3 сам»
ЗАПРЕЩЁН (S-12). PD-16 RESOLVED: VPM — состояние/переходы/учёт/
snapshots/read-only views; RiskContext строит ВНЕШНИЙ адаптер.

---

## 1. Разделение ответственности (PD-16 — RESOLVED)

| Роль | Кто | Что делает |
|---|---|---|
| **Ведение состояния позиций** | VPM (H.7.3) | FSM, переходы, журналы, идемпотентность, агрегаты, watermark'и (PD-20) |
| **Предоставление read-only снимков** | VPM (`PortfolioView`/`PositionView`) | детерминированные снимки с якорями свежести (freshness) и полноты (completeness); None ≠ 0 |
| **Построение RiskContext** | ВНЕШНИЙ glue/orchestration adapter (PD-16) | собирает DC-6 RiskContext H.7.2.3 из PortfolioView + ReferencePrice ПОД КАЖДЫЙ сигнал; только после PD-20-подтверждения префикса |
| **Проверка контекста** | Risk Gate (H.7.2.3) — НЕ меняется | класс A структурная; класс B связка/свежесть; F-1 строгое равенство |

VPM НЕ строит RiskContext и не является поставщиком контекста в
смысле вызова Risk Gate — он поставщик СОСТОЯНИЯ. Адаптер — часть
glue-контура владельца (PD-16; в H.7.3 отдельный компонент-адаптер
не создаётся).

## 2. Механика свежести (PD-20 — строгая per-event advancement)

Протокол — `EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md` (обязательное
дополнение). Сводка для адаптера:

1. VPM ведёт `confirmed_watermark` (сплошной подтверждённый префикс
   событий; растёт ТОЛЬКО явными advance()-вызовами glue; правило
   «confirmed+1» без дыр — GAP_DETECTED иначе) и `applied_watermark`
   (последний применённый переход; растёт только после успешного
   применения — шаг 8 протокола).
2. **Префикс для сигнала S подтверждён ⇔
   `confirmed_watermark ≥ (S.stream_epoch, S.state_version_after − 1)`**
   (модель сплошного префикса; событие S подтверждается confirm-
   вызовом после apply-исхода).
3. Адаптер строит RiskContext для S ТОЛЬКО при подтверждённом
   префиксе; контекст получает СТРОГО якоря сигнала (F-1):
   `context.stream_epoch = S.stream_epoch`;
   `context.state_version = S.state_version_after`.
4. Текущий сигнал S НЕ применяется до вердикта (шаги 5–6 протокола):
   снимок для контекста S отражает состояние «все события до S
   обработаны; переход S ещё не применён» — причинная корректность
   без look-ahead.
5. Любое нарушение (gap/out-of-order/epoch mismatch/duplicate/
   incomplete replay/watermark-несогласованность) → адаптер НЕ
   строит контекст (разделы не объявлены → Risk Gate INDETERMINATE
   для включённых групп [ФАКТ H7.2.3 класс C]); НИКАКОГО фиктивно
   свежего контекста; причина — в диагностику (PD-20 failure cases).

**Запрет ослабления F-1 (задание §4.4):** адаптеру запрещено
присваивать контексту state_version сигнала, если префикс не
подтверждён VPM («нельзя просто присвоить RiskContext текущий
state_version сигнала, если внутреннее состояние VPM фактически не
соответствует необходимой последовательности» — PD-20). VPM никогда
не сообщает «актуально» без подтверждения.

## 3. Шесть групп H.7.2.3 — полная карта (PD-10/PD-14)

Разделы `RISK_CONTEXT_SECTIONS` [ФАКТ RISK_CONTEXT_MODEL §2 H.7.2.3];
поля DC-6 [ФАКТ DATA_CONTRACTS_H7_2 §5.1]: active_positions_count,
instrument_positions_count, instrument_exposure, total_exposure,
period_pnl, consecutive_losses.

### 3.1. `active_positions_count` (PORTFOLIO_POSITIONS)

* Источник: **VPM** — счёт активных (status=OPEN) вхождений slot.
* Расчёт: len(OPEN); v1 ∈ {0, 1} (PD-2 — одна активная позиция).
* Триггер: OPENED/CLOSED/RESET_CLEARING.
* Полнота/свежесть: собственное состояние; всегда определено (int,
  не None); 0 при FLAT — ИСТИННОЕ значение.
* Отсутствие данных: не бывает для живого экземпляра; неподтверждённый
  префикс → адаптер не строит контекст (§2 п.5).
* RESET: 0 (позиции CLEARED; FLAT-истина).
* Доступно в H.7.3.1: **ДА, полностью**.

### 3.2. `instrument_positions_count` (PORTFOLIO_POSITIONS)

* Источник: **VPM** (scope экземпляра): счёт по instrument_id
  экземпляра [ФАКТ: экземпляр связан с одним instrument_id]; v1 ==
  active_positions_count.
* Остальное — как §3.1. Кросс-экземплярный счёт — НЕ реализуется
  (PD-10: отдельная будущая задача).
* Доступно: **ДА** (instance-scope).

### 3.3. `instrument_exposure` (INSTRUMENT_EXPOSURE)

* Источник: **VPM (qty) + ReferencePrice (mark)** — PD-10
  mark-based: remaining_qty × mark × direction_sign.
* Триггер: вычисляется на запрос (снимок); не хранится.
* Полнота: qty — собственное состояние; mark — только валидный
  (якоря PD-20); иначе None + причина.
* Свежесть: mark на версию, требуемую адаптером (снимок под сигнал);
  stale/чужая эпоха mark → None (MARK_STALE/MARK_EPOCH_MISMATCH).
* Отсутствие данных: None + причина; НИКОГДА не 0 (PD-15).
* FLAT: 0 — истинное значение при подтверждённом состоянии (PD-10
  ZERO_WHEN_CONFIRMED).
* RESET: 0 (FLAT-истина новой эпохи).
* Доступно: **ДА при валидном mark** (PD-10).

### 3.4. `total_exposure` (TOTAL_EXPOSURE)

* Источник: **VPM** — Σ instrument_exposure по инструментам
  ЭКЗЕМПЛЯРА (scope = runtime_instance_id — PD-10: «совокупная
  экспозиция внутри данного runtime instance, не глобальная»).
* Мульти-инструментный инстанс: агрегирование только в пределах
  инстанса И при совместимых единицах (units_policy — PD-12);
  несовместимость → None + UNITS_INCOMPATIBLE (не ноль, не сумма).
* Кросс-инстансное (портфель приложения/счёта): **НЕ реализуется**
  (PD-10 — отдельная будущая задача; адаптер не заявляет кросс-
  значение).
* FLAT: 0 при подтверждении (как §3.3).
* Доступно: **ДА** (instance-scope при валидных mark/единицах).

### 3.5. `period_pnl` (CUMULATIVE_RESULT)

* Источник: **VPM** — Σ realized_pnl_delta переходов CLOSED текущей
  эпохи (PD-14: период = stream_epoch; RESET разделяет эпохи, PnL
  не смешиваются).
* Расчёт: собственное состояние; ВСЕГДА определено (float, не None):
  0 — истинное значение (новая эпоха/нет закрытий). RESET_CLEARING
  НЕ входит (PD-11); unrealized НЕ входит (PD-9).
* Полнота: полная; наличие CLEARED-вхождений в истории НЕ делает
  значение None (результат определён: незавершённые позиции не
  начисляют PnL), но отражается в completeness (PNL_UNRESOLVED_PRESENT)
  для диагностики адаптера/владельца.
* Свежесть: собственное состояние + PD-20-префикс.
* RESET: агрегат новой эпохи = 0 (истина); история — в журнале.
* Доступно: **ДА, полностью**.

### 3.6. `consecutive_losses` (CONSECUTIVE_LOSSES)

* Источник: **VPM** — счётчик исходов (PD-14): LOSS (CLOSED,
  delta<0) → +1; WIN (delta>0) → сброс 0; BREAKEVEN (delta==0) →
  без изменения; RESET_CLEARING → без изменения (не обычный торговый
  результат — PD-11/PD-14).
* Всегда определено (int, не None); scoped на эпоху; RESET → 0
  (очистка состояния DC-2(а) [ФАКТ]).
* Доступно: **ДА, полностью**.

## 4. Сводная матрица «раздел → доступность»

| Раздел H.7.2.3 | VPM v1 (H.7.3.1) | Зависимость |
|---|---|---|
| PORTFOLIO_POSITIONS (оба поля) | ДА (int; всегда) | — |
| INSTRUMENT_EXPOSURE | ДА при валидном mark; иначе None+причина | ReferencePrice (PD-10/PD-20) |
| TOTAL_EXPOSURE | ДА (instance-scope) при валидных mark+единицах | PD-10/PD-12 |
| CUMULATIVE_RESULT | ДА (float; всегда) | PD-14 |
| CONSECUTIVE_LOSSES | ДА (int; всегда) | PD-14 |
| unrealized (вне шести групп) | диагностическое поле снимка; None без mark | PD-9 (schema НЕ расширяется) |

## 5. Интерфейс поставщика

`PortfolioView` (DATA_CONTRACTS §7.2) — единственный канал: адаптер
запрашивает снимок экземпляра (опционально передавая
ReferencePrice), получает значения/None + freshness {stream_epoch,
confirmed/applied watermark'ы, reset_seen} + completeness (причины
закрытым словарём); строит RiskContext с якорями ТЕКУЩЕГО сигнала
(F-1) после проверки префикса (§2). VPM не знает о RiskContext и
не зависит от risk_gate при построении снимка (PD-16).
