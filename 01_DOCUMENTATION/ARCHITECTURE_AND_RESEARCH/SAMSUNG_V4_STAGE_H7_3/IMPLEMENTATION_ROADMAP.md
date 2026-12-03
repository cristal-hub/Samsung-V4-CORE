# SAMSUNG V4 — STAGE H.7.3.2
# IMPLEMENTATION_ROADMAP — ПЛАН РЕАЛИЗАЦИИ (АРХИТЕКТУРА ФИНАЛИЗИРОВАНА)

**Дата:** 2026-12-02 (редакция H.7.3.2 — Critical Architecture
Corrections & Cross-Document Consistency Audit; DOCUMENTATION ONLY).
**База:** `5f91686a47f54b006c650aa6037394a83c6bfebe` (H.7.3.1).
**Статус:** решения PD-1…PD-20 — RESOLVED; коррекции H.7.3.2
устраняют три блокера (watermark/RESET; циклическая зависимость
ExecutionPrice; учёт entry fee). План отражает ФИНАЛЬНУЮ архитектуру
H.7.3.2. Предусловия запуска: реализация и приёмка H.7.2 Risk Gate
(пакет `risk_gate/` ещё отсутствует [ФАКТ состава репозитория]) + ТЗ
владельца на реализацию H.7.3. Реализация кода в документационных
стадиях H.7.3.x запрещена.

---

## 1. Предусловия реализации

1. Архитектура H.7.3.2 принята владельцем (PD-1…PD-20 RESOLVED +
   коррекции трёх блокеров — H7_3_2_CORRECTION_REPORT).
2. Реализован и принят H.7.2 Risk Gate (зависимость по публичному
   RiskVerdict — PUBLIC_API §2).
3. ТЗ владельца на реализацию H.7.3 (состав тестов, критерии
   приёмки).
4. Glue-контур владельца обязан обеспечить (PD-6/PD-20):
   доверенный execution-price provider (объекты ExecutionPrice с
   price_source_policy), reference-price provider, адаптер
   RiskContext, advance-only-оркестрацию (протокол
   EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md); РЕКОМЕНДАЦИЯ: передавать
   state_version_after в api-ResetNotice (иначе BASELINE_UNRESOLVED —
   fail-closed; протокол §1.4).
5. Прогон регресса принятых стадий (эталонные метки [ФАКТ
   TEST_RESULTS]; актуальные — по репозиторию на момент ТЗ).

## 2. Порядок работ

| Шаг | Содержание | Решения |
|---|---|---|
| 1 | errors.py + словари (kinds, статусы, причины, FORBIDDEN-словари, PROTOCOL_VIOLATION_REASONS с BASELINE_UNRESOLVED) | PD-2/5/11/15/17/20 |
| 2 | policy.py: PositionOperationPolicy (все блоки; обязательные fees-суммы) + валидация + position_config_sha256 | PD-3/4/6/7/8/12/14 |
| 3 | pricing.py: ExecutionPrice (с price_source_policy; причинность ПО ЯКОРЯМ СИГНАЛА — без watermark-зависимости), ReferencePrice, MarketDataView | PD-6/7/9 (Блокер №2) |
| 4 | model.py: VirtualPosition (с accrued_entry_fee), PositionTransition, Views + canonical-хеши | PD-1/8/19 (Блокер №3) |
| 5 | journal.py: PositionJournal (6 kind; digest) | PD-13/19/20 |
| 6 | state_machine.py: FSM (FLAT/OPEN/CLOSED/CLEARED; 8 kinds; начисление/погашение accrued_entry_fee) + стражи 0–9 | PD-2/5/8/11/17/18 (Блокер №3) |
| 7 | manager.py: фасад (apply/advance/on_reset/recover — advance-only; ДВА реестра; watermark'и + epoch_baseline; UNRECOVERED/BASELINE_UNRESOLVED) | PD-13/17/20 (Блокеры №1/№2) |
| 8 | views.py: PortfolioView builder (freshness с epoch_baseline; completeness) | PD-9/10/14/16 |
| 9 | интеграционная стыковка glue (provider/адаптер/advance-оркестрация — вне пакета) | PD-6/16/20 |
| 10 | тесты (группы A–G ниже) + регресс принятых стадий | все |

## 3. Матрица тестов (план; H.7.3.2)

| Группа | Сценарии | Решения |
|---|---|---|
| **A. Протокол и маршрутизация** | apply только при allowed=True; signal_kind ∈ {ENTRY, EXIT}; связка пары; self-hash верификация DC-5/DC-6/ExecutionPrice; UNSUPPORTED_OPERATION при partial/increase-маркерах | PD-5/6/17 |
| **B. Жизненный цикл** | ENTRY@FLAT→OPENED (accrued_entry_fee начислен; realized=None); ENTRY@OPEN→ENTRY_IGNORED (состояние не меняется; повтор — без новой строки); EXIT@OPEN→CLOSED (обе комиссии; accrued погашен); EXIT@FLAT→EXIT_IGNORED; терминальность; повтор решения→StateError | PD-1/2/5/8/17/18 (Блокер №3) |
| **C. Цена и данные** | ExecutionPrice: отсутствует/невалидна/чужая эпоха/чужой сигнал/причинность (state_version < signal.state_version_after; предшествующее событие; несогласованная price_source_policy) → EXECUTION_PRICE_REJECTED (reason-словарь, вкл. PRICE_CAUSALITY_REJECTED); direction/qty недоступны → POSITION_DATA_UNAVAILABLE; отсутствие fees-сумм → ConfigError; ЦЕНА НЕ ЗАВИСИТ ОТ WATERMARK'ОВ (регресс Блокера №2) | PD-3/4/6/7/8/15 (Блокер №2) |
| **D. Учёт и детерминизм** | Сценарии A–E (ACCOUNTING §11: LONG/SHORT прибыль, LONG убыток, нулевые комиссии, RESET@open); LONG/SHORT формулы; zero-PnL=BREAKEVEN; period_pnl=Σ CLOSED-delta (обе комиссии внутри); streak-правила; unrealized только с mark (None+причина); exposure; replay бит-в-бит (вкл. accrued-погашение); recovery из журнала | PD-8/9/10/12/13/14 (Блокер №3) |
| **E. Идемпотентность/RESET** | RESET@OPEN→RESET_CLEARING (без цены/fees/PnL; pnl_unresolved; pre-reset снимок с accrued — sunk cost; CLEARED); RESET@FLAT→observation; повторный RESET→no-op; устаревший→StateError; RESET «вперёд» (≥+2)→StateError; старая эпоха→StateError; изоляция экземпляров; полная матрица S-1…S-11 (IDEMPOTENCY §5.3) | PD-11/17 |
| **F. Протокол порядка (PD-20; Блокер №1)** | advance: confirmed+1 (GAP при v > confirmed+1 → StateError+protocol_violation); ПОВТОРНЫЙ advance (v ≤ confirmed) → идемпотентный no-op; первый advance после RESET = baseline+1 (baseline из ResetNotice.state_version_after − 1; напр. baseline=153 → первый advance 154, НЕ 1); api-RESET без state_version_after → BASELINE_UNRESOLVED (fail-closed); смежность эпох (+1); apply без подтверждённого префикса → PREFIX_NOT_CONFIRMED; applied ≤ confirmed (WATERMARK_INCONSISTENT); recover: полный/дефектный журнал/мультиэпохальный replay/восстановление baseline | PD-13/20 (Блокер №1) |
| **G. Границы/безопасность** | AST-гейты: импорты только разрешённые; отсутствие I/O/часов/случайности/order-like/FORBIDDEN-механизмов/RiskContext-конструирования/DC-9-записей/watermark-зависимости цены | PD-4/6/16/19 (Блокер №2-регресс) |

## 4. Критерии приёмки

1. Группы A–G зелёные; полный регресс принятых стадий без изменений
   (защищённые пакеты не затронуты).
2. Детерминизм: повторный прогон → бит-в-бит журнал и digest (N-23).
3. PD-проверки: каждый RESOLVED-вердикт имеет подтверждающий тест
   (трассировка PD → группы A–G).
4. Блокер-регрессы: (№1) после RESET первый advance = baseline+1 —
   ложный GAP отсутствует; (№2) валидация цены проходит при любом
   состоянии watermark'ов (зависимость отсутствует); (№3) сценарии
   A–E дают ровно значения ACCOUNTING §11; period_pnl == Σ
   CLOSED-delta.
5. Отсутствие запрещённой функциональности (SAFETY §2) — листинг/AST.

## 5. Оценка объёма (ориентир)

Сопоставимо с decision_stream (~1.5–2 тыс. строк + тесты);
добавились baseline-модель протокола, price_source_policy-валидация
и accrued-fee-механика. Точная оценка — в ТЗ реализации.

## 6. Что НЕ входит в реализацию H.7.3

Risk Gate (H.7.2), Audit Ledger (H.7.4), Virtual Execution (H.7.5),
персистентные адаптеры (H.7.6), execution/reference-price provider
и адаптер RiskContext (glue-контур владельца — PD-6/PD-16),
кросс-экземплярный агрегатор (PD-10), любые брокерные/сетевые
компоненты.
