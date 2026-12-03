# SAMSUNG V4 — STAGE H.7.3.1
# IMPLEMENTATION_ROADMAP — ПЛАН РЕАЛИЗАЦИИ (АРХИТЕКТУРА ФИНАЛИЗИРОВАНА)

**Дата:** 2026-12-02 (редакция H.7.3.1 — Architecture Decision
Resolution & Consistency Finalization; DOCUMENTATION ONLY).
**База:** `1237f7e62176250809e82dee9fe887dfb92bdfdd`.
**Статус:** решения PD-1…PD-20 — RESOLVED и внедрены в архитектуру;
план отражает ФИНАЛЬНУЮ архитектуру H.7.3.1. Предусловие запуска
остаётся одно: реализация и приёмка H.7.2 Risk Gate (пакет
`risk_gate/` ещё отсутствует [ФАКТ состава репозитория]) + ТЗ
владельца на реализацию H.7.3. Реализация кода в H.7.3.x
документационных стадиях запрещена.

---

## 1. Предусловия реализации

1. Архитектура H.7.3.1 принята владельцем (решения PD-1…PD-20 уже
   RESOLVED — OWNER_DECISION_MATRIX).
2. Реализован и принят H.7.2 Risk Gate (зависимость по публичному
   RiskVerdict — PUBLIC_API §2).
3. ТЗ владельца на реализацию H.7.3 (состав тестов, критерии
   приёмки).
4. Glue-контур владельца обязан обеспечить (PD-6/PD-20):
   доверенный execution-price provider (объекты ExecutionPrice),
   reference-price provider (ReferencePrice), адаптер RiskContext,
   advance/confirm-оркестрацию (протокол
   EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md).
5. Прогон регресса принятых стадий (эталонные метки: H.7.1 = 53
   passed, H.7.0 = 62 passed, H.6 = 180 passed, H.2 = 159 passed +
   1 skipped, H.3 = 150 passed, H.5 = 85 passed [ФАКТ TEST_RESULTS];
   актуальные — по репозиторию на момент ТЗ).

## 2. Порядок работ

| Шаг | Содержание | Решения |
|---|---|---|
| 1 | errors.py + словари (model.py константы: kinds, статусы, причины, FORBIDDEN-словари) | PD-2/5/11/15/17 |
| 2 | policy.py: PositionOperationPolicy со всеми блоками (direction/quantity/price/precision/fees/units/period/reset/valuation) + валидация + position_config_sha256 | PD-3/4/6/7/8/12/14 |
| 3 | pricing.py: ExecutionPrice, ReferencePrice, MarketDataView (валидация, identity-хеши, причинность) | PD-6/7/9 |
| 4 | model.py: VirtualPosition, PositionTransition, Views + canonical-хеши | PD-1/19 |
| 5 | journal.py: PositionJournal (6 kind; digest) | PD-13/19/20 |
| 6 | state_machine.py: FSM (FLAT/OPEN/CLOSED/CLEARED; 8 kinds) + стражи 0–9 | PD-2/5/11/17/18 |
| 7 | manager.py: фасад (apply/advance/confirm_transition_applied/on_reset/recover; два реестра; watermark'и; UNRECOVERED-статусы) | PD-13/17/20 |
| 8 | views.py: PortfolioView builder (freshness/completeness) | PD-9/10/14/16 |
| 9 | интеграционная стыковка glue (provider/адаптер/advance-оркестрация — вне пакета) | PD-6/16/20 |
| 10 | тесты (группы A–G ниже) + регресс принятых стадий | все |

## 3. Матрица тестов (план)

| Группа | Сценарии | Решения |
|---|---|---|
| **A. Протокол и маршрутизация** | apply только при allowed=True (иначе StateError); signal_kind ∈ {ENTRY, EXIT}; связка пары; self-hash верификация DC-5/DC-6/ExecutionPrice; UNSUPPORTED_OPERATION при partial/increase-маркерах | PD-5/6/17 |
| **B. Жизненный цикл** | ENTRY@FLAT→OPENED; ENTRY@OPEN→ENTRY_IGNORED_POSITION_OPEN (состояние не меняется; повтор — без новой строки); EXIT@OPEN→CLOSED; EXIT@FLAT→EXIT_IGNORED_NO_POSITION; терминальность CLOSED/CLEARED; повтор решения→StateError | PD-1/2/5/17/18 |
| **C. Цена и данные** | ExecutionPrice: отсутствует/невалидна/stale/чужая эпоха/чужой сигнал/precision-несоответствие → EXECUTION_PRICE_REJECTED (reason-словарь); направление/qty недоступны → POSITION_DATA_UNAVAILABLE; отсутствие fees-сумм в политике → ConfigError; все FORBIDDEN-механизмы отсутствуют | PD-3/4/6/7/8/15 |
| **D. Учёт и детерминизм** | LONG/SHORT формулы; zero-PnL=BREAKEVEN; period_pnl=Σ CLOSED-эпохи; streak-правила (LOSS/WIN/BREAKEVEN/RESET_CLEARING); unrealized только с mark (None+причина); exposure mark-based/FLAT=0/UNITS_INCOMPATIBLE; replay бит-в-бит; recovery из журнала | PD-9/10/12/13/14 |
| **E. Идемпотентность/RESET** | RESET@OPEN→RESET_CLEARING (без цены/fees/PnL; pnl_unresolved; pre-reset снимок; CLEARED); RESET@FLAT→observation; реестры/watermark'и очищены; журнал сохранён (digest стабилен); повтор RESET→no-op; устаревший→StateError; старая эпоха→StateError; изоляция экземпляров | PD-11/17 |
| **F. Протокол порядка (PD-20)** | advance: confirmed+1 (GAP/OUT_OF_ORDER/EPOCH_MISMATCH→StateError+protocol_violation); повтор advance→no-op; apply без префикса→PREFIX_NOT_CONFIRMED; confirm после apply; applied ≤ confirmed (WATERMARK_INCONSISTENT→EvaluationError); адаптер: контекст не строится без префикса; fail-closed UNRECOVERED до recover; recover: полный/дефектный журнал | PD-13/20 |
| **G. Границы/безопасность** | AST-гейты: импорты только разрешённые; отсутствие I/O/часов/случайности; отсутствие order-like; отсутствие FORBIDDEN_PRICE_FALLBACKS/QUANTITY_SOURCES-механизмов; отсутствие RiskContext-конструирования; отсутствие DC-9-записей | PD-4/6/16/19 |

## 4. Критерии приёмки

1. Группы A–G зелёные; полный регресс принятых стадий без изменений
   (защищённые пакеты не затронуты — PREVIOUS_STAGES_IMMUTABILITY-
   протокол прецедентов H.7.0/H.7.1).
2. Детерминизм: повторный прогон → бит-в-бит журнал и digest (N-23).
3. PD-проверки: каждый RESOLVED-вердикт имеет подтверждающий тест
   (трассировка PD → группы A–G).
4. Протокол PD-20: сценарии «signal → advance → context → verdict →
   apply → confirm» и все failure cases F-1…F-8 покрыты.
5. Отсутствие запрещённой функциональности (SAFETY §2) — листинг/AST.

## 5. Оценка объёма (ориентир)

Сопоставимо с decision_stream (reader/journal/errors ~1.5–2 тыс.
строк + тесты); добавились протоколные методы (advance/confirm/
recover) и pricing-контракты. Точная оценка — в ТЗ реализации.

## 6. Что НЕ входит в реализацию H.7.3

Risk Gate (H.7.2), Audit Ledger (H.7.4), Virtual Execution (H.7.5),
персистентные адаптеры (H.7.6), execution/reference-price provider
и адаптер RiskContext (glue-контур владельца — PD-6/PD-16),
кросс-экземплярный агрегатор (PD-10), любые брокерные/сетевые
компоненты.
