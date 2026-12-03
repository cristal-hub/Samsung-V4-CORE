# SAMSUNG V4 — STAGE H.7.3.4
# IMPLEMENTATION_ROADMAP — ПЛАН РЕАЛИЗАЦИИ (АРХИТЕКТУРА ФИНАЛИЗИРОВАНА)

**Дата:** 2026-12-02 (редакция H.7.3.4 — RESET / Snapshot-Restore / VPM
Recovery Consistency; DOCUMENTATION ONLY).
**База:** `b8d7314d3ba01ba9b75c13edab6058009bc73b7f` (H.7.3.3).
**Статус:** решения PD-1…PD-20 — RESOLVED; коррекции H.7.3.3
(CORRECTION-1…4) завершают адресную доводку H.7.3.2. План отражает
ФИНАЛЬНУЮ архитектуру H.7.3.3. Предусловия запуска: реализация и приёмка H.7.2 Risk Gate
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
   RiskContext, advance-only-оркестрацию (протокол §3) с
   ОБЯЗАТЕЛЬНОЙ цепочкой reinitialize()+activate() после RESET (H.5
   R-5); РЕКОМЕНДАЦИИ: передавать state_version_after в api-ResetNotice
   (иначе BASELINE_UNRESOLVED — fail-closed); фиксировать
   bootstrap-версию состояния эпохи 1 (H7_3_3_RESET_VERSION_TRACE
   §5.2).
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
| 6 | state_machine.py: FSM (FLAT/OPEN/CLOSED/CLEARED; 8 kinds; начисление accrued + fees_paid_total; погашение accrued при CLOSED) + стражи 0–9 | PD-2/5/8/11/17/18 (CORRECTION-3) |
| 7 | manager.py: фасад (apply/advance/on_reset/recover — advance-only; ДВА реестра; watermark'и + reset_version_anchor; UNRECOVERED/BASELINE_UNRESOLVED) | PD-13/17/20 (CORRECTION-1/2) |
| 8 | views.py: PortfolioView builder (freshness с reset_version_anchor; completeness) | PD-9/10/14/16 |
| 9 | интеграционная стыковка glue (provider/адаптер/advance-оркестрация — вне пакета) | PD-6/16/20 |
| 10 | тесты (группы A–G ниже) + регресс принятых стадий | все |

## 3. Матрица тестов (план; H.7.3.2)

| Группа | Сценарии | Решения |
|---|---|---|
| **A. Протокол и маршрутизация** | apply только при allowed=True; signal_kind ∈ {ENTRY, EXIT}; связка пары; self-hash верификация DC-5/DC-6/ExecutionPrice; UNSUPPORTED_OPERATION при partial/increase-маркерах | PD-5/6/17 |
| **B. Жизненный цикл** | ENTRY@FLAT→OPENED (accrued=entry; fees_paid_total=entry; realized=None); ENTRY@OPEN→ENTRY_IGNORED (состояние не меняется; повтор — без новой строки); EXIT@OPEN→CLOSED (fees_paid_total == entry+exit; accrued → 0; realized == gross − fees_paid_total); EXIT@FLAT→EXIT_IGNORED; терминальность; повтор решения→StateError | PD-1/2/5/8/17/18 (CORRECTION-3) |
| **C. Цена и данные** | ExecutionPrice: отсутствует/невалидна/чужая эпоха/чужой сигнал/причинность (state_version < signal.state_version_after; предшествующее событие; несогласованная price_source_policy) → EXECUTION_PRICE_REJECTED (reason-словарь, вкл. PRICE_CAUSALITY_REJECTED); direction/qty недоступны → POSITION_DATA_UNAVAILABLE; отсутствие fees-сумм → ConfigError; ЦЕНА НЕ ЗАВИСИТ ОТ WATERMARK'ОВ (регресс Блокера №2) | PD-3/4/6/7/8/15 (Блокер №2) |
| **D. Учёт и детерминизм** | Сценарии A–E с checkpoints fees_paid_total (до открытия/после OPENED/после CLOSED/после RESET_CLEARING/после recover()); CLOSED ⇒ fees_paid_total == entry+exit И realized == gross − fees_paid_total; CLEARED ⇒ accrued == fees_paid_total == entry (сохранены); period_pnl=Σ CLOSED-delta; streak-правила; unrealized только с mark; exposure; replay бит-в-бит; recovery из журнала | PD-8/9/10/12/13/14 (CORRECTION-3) |
| **E. Идемпотентность/RESET** | RESET@OPEN→RESET_CLEARING (без цены/fees/PnL; pnl_unresolved; pre-reset снимок с accrued — sunk cost; CLEARED); RESET@FLAT→observation; повторный RESET→no-op; устаревший→StateError; RESET «вперёд» (≥+2)→StateError; старая эпоха→StateError; изоляция экземпляров; полная матрица S-1…S-11 (IDEMPOTENCY §5.3) | PD-11/17 |
| **F. Протокол порядка (PD-20; CORRECTION-1/2 + H.7.3.4)** | advance: ПЕРВОЕ событие эпохи == A+2 РОВНО ТОЛЬКО в сценарии A (A = ResetNotice.state_version_after; напр. A=5 → первое событие 7 — трассировка H7_3_3_RESET_VERSION_TRACE); далее confirmed+1 (GAP при нарушении); СЦЕНАРИЙ B (snapshot/restore): следующее событие == K+1 от ВОССТАНОВЛЕННОГО watermark (K == J строго; J<K и K<J — BLOCK без автоподгонки; гейт C-1…C-10 — протокол H7_3_4 §2); RECOVERY_CONSISTENCY_UNPROVEN (доставка запрещена); CONFLICTING_RESET (повтор той же эпохи, другой якорь); явный start()/activate() обязателен после restore (restore НЕ активирует; событие в INITIALIZED → InvalidLifecycleTransition; повторный start → InvalidLifecycleTransition — N1/N2); ПОВТОРНЫЙ advance (v ≤ confirmed) → идемпотентный no-op; дубли после recovery — no-op; начальная эпоха: first-observation, v ≥ 2; api-RESET без якоря → BASELINE_UNRESOLVED (fail-closed); смежность эпох (+1); apply при confirmed ≠ (S.epoch, S.version_after) → PREFIX_NOT_CONFIRMED; applied продвигается ТОЛЬКО успешным state-changing переходом и восстанавливается независимо; recover: полный/дефектный журнал/мультиэпохальный replay/якорь и статус OPEN; матрица R1…R16 — H7_3_4_RECOVERY_SCENARIO_MATRIX | PD-13/20 (CORRECTION-1/2 + H.7.3.4) |
| **G. Границы/безопасность** | AST-гейты: импорты только разрешённые; отсутствие I/O/часов/случайности/order-like/FORBIDDEN-механизмов/RiskContext-конструирования/DC-9-записей/watermark-зависимости цены | PD-4/6/16/19 (Блокер №2-регресс) |

## 4. Критерии приёмки

1. Группы A–G зелёные; полный регресс принятых стадий без изменений
   (защищённые пакеты не затронуты).
2. Детерминизм: повторный прогон → бит-в-бит журнал и digest (N-23).
3. PD-проверки: каждый RESOLVED-вердикт имеет подтверждающий тест
   (трассировка PD → группы A–G).
4. Коррекция-регрессы: (CORRECTION-1) после RESET первое событие
   == A+2 (сценарий A) — ложный GAP отсутствует; versions A/A+1 не
   подтверждаются как события; (CORRECTION-2) контекст строится только при confirmed
   == (S.epoch, S.version_after); applied двигается только успешным
   state-changing apply; (CORRECTION-3) сценарии A–E дают ровно
   значения ACCOUNTING §11 (вкл. fees_paid_total checkpoints);
   period_pnl == Σ CLOSED-delta; fees_paid_total монотонна и
   восстанавливается recover() бит-в-бит.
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
