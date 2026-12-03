# SAMSUNG V4 — STAGE H.7.3.3
# RISK_CONTEXT_DATA_PROVIDER — ПОСТАВЩИК ДАННЫХ ДЛЯ RISKCONTEXT

**Дата:** 2026-12-02 (редакция H.7.3.3 — Targeted Critical Corrections
& Protocol Consistency Verification; DOCUMENTATION ONLY).
**База:** `b90e2f79d41c9dc7e6d95ddc282854a5f90b43c8` (H.7.3.2).
**Статус:** реализует РЕШЁННЫЕ решения владельца PD-9/PD-10/PD-14/
PD-16/PD-20 с коррекциями H.7.3.2 (Блокеры №1/№2). Граница
ответственности зафиксирована upstream [ФАКТ]: контекст собирает
glue-оркестрация (RQ-4 A H.7.2.3); PD-16: VPM — состояние/переходы/
учёт/snapshots/read-only views; RiskContext строит ВНЕШНИЙ адаптер.

---

## 1. Разделение ответственности (PD-16)

| Роль | Кто | Что делает |
|---|---|---|
| **Ведение состояния позиций** | VPM (H.7.3) | FSM, переходы (вкл. accrued_entry_fee-учёт), журналы, идемпотентность, агрегаты, watermark'и + epoch_baseline (PD-20) |
| **Предоставление read-only снимков** | VPM (`PortfolioView`/`PositionView`) | детерминированные снимки с якорями свежести (freshness) и полноты (completeness); None ≠ 0 |
| **Построение RiskContext** | ВНЕШНИЙ glue/orchestration adapter (PD-16) | собирает DC-6 RiskContext H.7.2.3 из PortfolioView + ReferencePrice ПОД КАЖДЫЙ сигнал; только после PD-20-подтверждения префикса |
| **Проверка контекста** | Risk Gate (H.7.2.3) — НЕ меняется | класс A структурная; класс B связка/свежесть; F-1 строгое равенство |

VPM НЕ строит RiskContext; адаптер — часть glue-контура владельца.

## 2. Механика свежести (PD-20; baseline-модель H.7.3.2)

Протокол — `EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md` (обязательное
дополнение). Сводка для адаптера:

1. VPM ведёт `confirmed_watermark` (первое событие эпохи == A+2, где
   A = ResetNotice.state_version_after; далее строго +1; повторная
   доставка — идемпотентный no-op; GAP при нарушении — CORRECTION-1),
   `applied_watermark` (последний успешный state-changing переход;
   растёт ТОЛЬКО внутри успешного apply — CORRECTION-2) и
   `reset_version_anchor` (A = якорь сброса, открывшего эпоху).
2. **Префикс для сигнала S подтверждён ⇔ confirmed ==
   (S.stream_epoch, S.state_version_after) РОВНО** (advance(S)
   выполняется ДО построения контекста — канонический шаг 3;
   CORRECTION-2; неравенства «≥»/«−1» удалены из всех редакций;
   состояние на момент контекста: «все события до S включительно
   обработаны конвейером; позиционный переход S не применён»).
3. Адаптер строит RiskContext для S ТОЛЬКО при подтверждённом
   префиксе; контекст получает СТРОГО якоря сигнала (F-1):
   `context.stream_epoch = S.stream_epoch`;
   `context.state_version = S.state_version_after`.
4. Текущий сигнал S НЕ применяется до вердикта: снимок для
   контекста S отражает состояние без перехода S.
5. Нарушения (GAP/чужая эпоха/BASELINE_UNRESOLVED/неполный replay/
   watermark-несогласованность) → адаптер НЕ строит контекст
   (разделы не объявлены → Risk Gate INDETERMINATE [ФАКТ H7.2.3
   класс C]); НИКАКОГО фиктивно свежего контекста; причина — в
   диагностику.

**Запрет ослабления F-1:** адаптеру запрещено присваивать контексту
state_version сигнала, если префикс не подтверждён VPM (PD-20).
Причинность ExecutionPrice при этом НЕ зависит от watermark'ов
(Блокер №2 устранён: цена проверяется по якорям сигнала —
provenance-контракт §3).

## 3. Шесть групп H.7.2.3 — полная карта (PD-10/PD-14; H.7.3.2)

Разделы `RISK_CONTEXT_SECTIONS` [ФАКТ RISK_CONTEXT_MODEL §2 H.7.2.3];
поля DC-6 [ФАКТ DATA_CONTRACTS_H7_2 §5.1].

### 3.1. `active_positions_count` (PORTFOLIO_POSITIONS)

VPM; len(OPEN); v1 ∈ {0, 1} (PD-2); всегда определено; 0 при FLAT —
ИСТИННОЕ значение; после RESET — 0 (CLEARED). Доступно: **ДА**.

### 3.2. `instrument_positions_count` (PORTFOLIO_POSITIONS)

VPM (scope экземпляра); v1 == active_positions_count. Кросс-
экземплярный счёт — НЕ реализуется (PD-10). Доступно: **ДА**.

### 3.3. `instrument_exposure` (INSTRUMENT_EXPOSURE)

VPM (qty) + ReferencePrice (mark): remaining_qty × mark × sign;
только при валидном mark, иначе None + причина (PD-10/PD-15);
FLAT ⇒ 0 при подтверждении; после RESET — 0. Доступно: **ДА при
валидном mark**.

### 3.4. `total_exposure` (TOTAL_EXPOSURE)

VPM: Σ instrument_exposure по инструментам ЭКЗЕМПЛЯРА (scope =
runtime_instance_id — PD-10); при несовместимых единицах → None +
UNITS_INCOMPATIBLE; кросс-инстанс — вне v1. Доступно: **ДА**
(instance-scope при валидных mark/единицах).

### 3.5. `period_pnl` (CUMULATIVE_RESULT)

VPM: Σ realized_pnl_delta CLOSED-переходов текущей эпохи. **Каждый
delta включает ОБЕ комиссии (gross − accrued_entry_fee −
exit_fee_amount — Блокер №3)**: период точно соответствует
CLOSED-результатам. Всегда определено (0 — истинное значение новой
эпохи). RESET_CLEARING не входит; unrealized не входит (PD-9).
После RESET — агрегат новой эпохи с 0. Доступно: **ДА, полностью**.

### 3.6. `consecutive_losses` (CONSECUTIVE_LOSSES)

VPM: правила PD-14 (LOSS/WIN/BREAKEVEN/RESET_CLEARING); всегда
определено; scoped на эпоху; после RESET — 0. Доступно: **ДА,
полностью**.

## 4. Сводная матрица «раздел → доступность»

| Раздел H7.2.3 | VPM v1.2 (H.7.3.2) | Зависимость |
|---|---|---|
| PORTFOLIO_POSITIONS (оба поля) | ДА (int; всегда) | — |
| INSTRUMENT_EXPOSURE | ДА при валидном mark; иначе None+причина | ReferencePrice (PD-10/PD-20) |
| TOTAL_EXPOSURE | ДА (instance-scope) при валидных mark+единицах | PD-10/PD-12 |
| CUMULATIVE_RESULT | ДА (float; всегда; обе комиссии внутри delta) | PD-14 (Блокер №3) |
| CONSECUTIVE_LOSSES | ДА (int; всегда) | PD-14 |
| unrealized (вне шести групп) | диагностическое поле снимка; None без mark | PD-9 (schema НЕ расширяется) |

## 5. Интерфейс поставщика

`PortfolioView` (DATA_CONTRACTS §7.2) — единственный канал: адаптер
запрашивает снимок экземпляра (опционально с ReferencePrice),
получает значения/None + freshness {stream_epoch, confirmed/applied watermark'и, reset_version_anchor, reset_seen} +
completeness; строит RiskContext с якорями ТЕКУЩЕГО сигнала (F-1)
после проверки префикса (§2). VPM не знает о RiskContext (PD-16).
