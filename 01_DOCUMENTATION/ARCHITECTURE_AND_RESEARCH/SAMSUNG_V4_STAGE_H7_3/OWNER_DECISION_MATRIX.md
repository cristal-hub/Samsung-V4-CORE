# SAMSUNG V4 — STAGE H.7.3.3
# OWNER_DECISION_MATRIX — МАТРИЦА РЕШЕНИЙ ВЛАДЕЛЬЦА (PD-1…PD-20) — RESOLVED

**Дата:** 2026-12-02 (редакция H.7.3.3 — Targeted Critical Corrections
& Protocol Consistency Verification; DOCUMENTATION ONLY).
**База:** `b90e2f79d41c9dc7e6d95ddc282854a5f90b43c8` (H.7.3.2).
**Правила:** решения владельца PD-1…PD-20 — RESOLVED (H.7.3.1);
редакции H.7.3.2/H.7.3.3 устраняют блокирующие противоречия ВНУТРИ
принятых решений (значения решений сохранены; уточнена их
непротиворечивая реализация — `H7_3_2_OWNER_DECISION_RESOLUTION.md`
и `H7_3_3_CORRECTION_REPORT.md`).
Открытые решения V-1…V-7/V-10 (H.6.2) закрыты в части H.7.3
соответствующими PD.

---

## 1. Сводная матрица RESOLVED (H.7.3.2 — реализация уточнена)

| ID | Вопрос | Решение владельца (RESOLVED) | Реализация H.7.3.2 | Статус |
|---|---|---|---|---|
| PD-1 | Position identity | Детерминированная идентичность: rid + epoch + seq + canonical SHA-256; RESET-устойчивость; без UUID/часов/случайных счётчиков | position_id = canonical_sha256({rid, run, instrument, definition_sha256, profile_hash, epoch, seq}); терминальность + эпоха в payload — без изменений H.7.3.1 | RESOLVED |
| PD-2 | Одна активная позиция; ENTRY@OPEN | Одна на slot; ENTRY_IGNORED_POSITION_OPEN; без пирамидинга | open_position_policy; словарь kinds — без изменений H.7.3.1 | RESOLVED |
| PD-3 | Направление | Только OWNER_MAPPING {LONG, SHORT} | direction_policy — без изменений H.7.3.1 | RESOLVED |
| PD-4 | Количество | Только явная конфигурация; FORBIDDEN-источники | quantity_policy — без изменений H.7.3.1 | RESOLVED |
| PD-5 | Частичное закрытие | v1: НЕ поддерживается; EXIT закрывает всё | UNSUPPORTED_IN_V1 — без изменений H.7.3.1 | RESOLVED |
| PD-6 | Execution price model | DIRECT + обязательная явно подтверждённая цена (OWNER_EXPLICIT) от доверенного provider; без fallback; look-ahead контроль; без pending/fill engine | ExecutionPrice; причинность ПО ЯКОРЯМ СИГНАЛА + price_source_policy {SAME_EVENT_LATER_POINT, LATER_EVENT} (Блокер №2: watermark-зависимость устранена) | RESOLVED (коррекция реализации) |
| PD-7 | Price rounding | ROUNDING_POLICY=NONE; отклонение или явная upstream-нормализация | precision_policy — без изменений H.7.3.1 | RESOLVED |
| PD-8 | Комиссии/проскальзывание | Явные суммы на переход; PER_TRANSITION_AMOUNT; явный 0 допустим; отсутствие ≠ 0; slippage — provenance | fees_policy (обязательные суммы) + МОДЕЛЬ v1.3 (CORRECTION-3): accrued_entry_fee (непогашенная), fees_paid_total (историческая сумма, монотонна, сохраняется при RESET_CLEARING и восстанавливается recover()), exit_fee_amount (конкретного перехода); realized = gross − accrued − exit (обе РОВНО один раз) | RESOLVED (коррекция реализации) |
| PD-9 | Unrealized PnL | Только диагностика; schema не расширяется; missing → unavailable | PortfolioView.unrealized (с обеими комиссиями в оценке) — без изменений H.7.3.1 по сути | RESOLVED |
| PD-10 | Exposure scope | mark-based; один runtime_instance_id; FLAT⇒0 при подтверждении | valuation_policy — без изменений H.7.3.1 | RESOLVED |
| PD-11 | RESET при открытой позиции | Без фиктивного закрытия; pnl_unresolved; вне win/loss | RESET_CLEARING→CLEARED; pre-reset снимок (вкл. accrued_entry_fee — sunk cost) — без изменений H.7.3.1 по сути | RESOLVED |
| PD-12 | Units/currency | Явные метки; без автоконвертации | units_policy — без изменений H.7.3.1 | RESOLVED |
| PD-13 | Persistence | in-memory + append-only + replay; fail-closed до восстановления | recover() восстанавливает watermark'и, reset_version_anchor эпохи и fees_paid_total всех вхождений (CORRECTION-1/3) | RESOLVED (уточнение) |
| PD-14 | Period PnL / streak | Период=epoch; streak по полным закрытиям; нулевой — без изменения; RESET_CLEARING вне | period_pnl = Σ CLOSED-delta (обе комиссии внутри — CORRECTION-3) | RESOLVED (коррекция реализации) |
| PD-15 | Missing/stale data | Fail-closed / диагностический отказ | Словарь причин (+PRICE_CAUSALITY_REJECTED; stale-семантика по watermark удалена — Блокер №2) | RESOLVED (уточнение) |
| PD-16 | RiskContext adapter | Внешний glue-адаптер | RCP §1 — без изменений H.7.3.1 | RESOLVED |
| PD-17 | Idempotency | Два реестра; проверки до мутации | + идемпотентность advance-подтверждений (повтор — no-op); synthetic decision-ключ RESET_CLEARING | RESOLVED (уточнение) |
| PD-18 | EXIT association | EXIT → активная позиция slot; EXIT@FLAT — no-op | slot-связь — без изменений H.7.3.1 | RESOLVED |
| PD-19 | Hash/audit | Собственные хеши; без глобальных цепочек; ancestry; processing_ts вне identity | + price_source_policy в identity цены — без изменений H.7.3.1 по сути | RESOLVED |
| PD-20 | Event ordering/freshness | Строгая per-event advancement; F-1 не ослабляется; шаги 1–10 | ЯКОРНАЯ модель (CORRECTION-1): reset_version_anchor = ResetNotice.state_version_after; первое событие новой эпохи == A+2 РОВНО (обязательный initialize потребляет A+1, эпоху сохраняет — доказано H7_3_3_RESET_VERSION_TRACE); advance-only (подтверждение ДО контекста; confirmed == (S.epoch, S.version_after) РОВНО — CORRECTION-2); applied — только успешный state-changing переход; BASELINE_UNRESOLVED (fail-closed); смежность эпох +1; цена от watermark'ов не зависит | RESOLVED (коррекция реализации) |

## 2. Статус реализации решений

Все 20 решений внедрены в архитектуру H.7.3.2; ни одно решение не
пересмотрено по существу (§7 ТЗ: «сохранить без изменений» —
выполнено); три блокера устранены ВНУТРИ семантики решений как
уточнения реализации (полное обоснование —
H7_3_2_OWNER_DECISION_RESOLUTION.md; протокол коррекции —
H7_3_2_CORRECTION_REPORT.md). Противоречий между матрицей и
остальными документами нет (проверка — H7_3_2_CROSS_DOCUMENT_AUDIT.md).

## 3. Связь с V-1…V-12 (H.6.2)


| V-x | Закрыто решением | Статус |
|---|---|---|
| V-1 | PD-1 | закрыто в части H.7.3 |
| V-2 | PD-4 | закрыто в части H.7.3 |
| V-3 | PD-6 (+ H.7.3.2 price_source_policy) | закрыто в части H.7.3 |
| V-4 | PD-8 (+ H.7.3.2 accrued-модель) | закрыто в части H.7.3 |
| V-6 | PD-2/PD-5/PD-15/PD-17 | закрыто в части H.7.3 |
| V-7 | PD-13 | закрыто в части H.7.3 (H.7.6 — будущее) |
| V-10 | PD-10 | подтверждено отложенным |
| V-5/V-8/V-9/V-11/V-12 | не переоткрывались; действуют принятые значения [ФАКТ] | — |

## 4. Оставшиеся ограничения v1 (осознанные границы)

Кросс-инстансный портфель; partial close/пирамидинг; pending
orders/fill engine; slippage-моделирование; snapshot restoration;
unrealized в Risk Gate schema; конвертация валют; глобальная audit
chain в VPM; wall-clock периоды. Реализация `virtual_position/` —
следующая стадия (DOCUMENTATION ONLY в H.7.3.x).
