# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION
# PD_TRACEABILITY_MATRIX — ТРАССИРУЕМОСТЬ РЕШЕНИЙ ВЛАДЕЛЬЦА PD-1…PD-20
# (ПЛЮС NQ-1…NQ-9 И КОРРЕКЦИЯ H.7.3.5)

**Дата:** 2026-12-03. Источник решений:
OWNER_DECISION_MATRIX_SUPPLEMENT_20261203 §1/§5;
NQ_OWNER_DECISION_RATIFICATION_20261203;
H7_3_5_PD10_GROSS_EXPOSURE_OWNER_DECISION. Формат: PD | РЕШЕНИЕ |
РЕАЛИЗАЦИЯ (модуль/механизм) | ТЕСТ(Ы).

---

## 1. PD-1…PD-20

| PD | Решение | Реализация | Тест(ы) |
|---|---|---|---|
| PD-1 | Identity позиции: rid+epoch+seq+canonical SHA-256; RESET-устойчивость; без UUID/часов/счётчиков | canonical.position_id_from; model.VirtualPosition (верификация в конструкторе); SlotIdentity | D2, E18 |
| PD-2 | Одна активная на слот; ENTRY@OPEN → ENTRY_IGNORED_POSITION_OPEN; без пирамидинга | state_machine.resolve_transition_kind; manager (ветвление шаг 7) | E2, E5, D11 |
| PD-3 | Направление ТОЛЬКО OWNER_MAPPING {LONG, SHORT} | policy.DirectionPolicy + direction_for (None→DIRECTION_UNAVAILABLE) | B8, E10 |
| PD-4 | Количество ТОЛЬКО явная конфигурация; FORBIDDEN-источники недостижимы | policy.QuantityPolicy (OWNER_FIXED_VALUE/OWNER_MAPPING); quantity_for | B7, E11 |
| PD-5 | Частичное закрытие НЕ поддерживается; EXIT закрывает всё; UNSUPPORTED_OPERATION | dictionaries.UNSUPPORTED_OPERATION_REASONS; state_machine (kind поддержан, канал отсутствует); model (CLOSED ⇒ remaining==0) | E9, E22, D11, E6 |
| PD-6 | DIRECT + обязательная OWNER_EXPLICIT цена доверенного provider; без fallback; причинность по якорям; price_source_policy | pricing.ExecutionPrice + validate_execution_price_causality; dictionaries.FORBIDDEN_PRICE_FALLBACKS (недостижимы) | C1, C3, C5–C15, C16 |
| PD-7 | ROUNDING_POLICY=NONE | canonical.tick_size_violation/price_precision_violation (только валидация) | C17, C18, B6 |
| PD-8 | PER_TRANSITION_AMOUNT; обязательные суммы; отсутствие ≠ 0; fees-модель v1.3 | policy.FeesPolicy; state_machine.build_opened/closed/cleared_occurrence (accrued/fees_paid_total/exit_fee_amount) | B5, ACC1–ACC6, D11 |
| PD-9 | Unrealized PnL — только диагностика (schema Risk Gate не расширяется) | views.build_portfolio_view (unrealized_pnl вне 6 групп) | ACC1, PD10_6 |
| PD-10 | GROSS NON-NEGATIVE EXPOSURE (редакция H.7.3.5): remaining_qty×mark; Σ; без знака направления; взаимозачёт запрещён; scope=rid; FLAT⇒0 при подтверждении; None+причина; PD-12-единицы | views.build_portfolio_view; dictionaries.DIRECTION_SIGN (только PnL); valuation_policy | PD10_1…PD10_8, ACC3 |
| PD-11 | RESET при OPEN → RESET_CLEARING→CLEARED; без фиктивного закрытия; pnl_unresolved; вне win/loss | manager.on_reset; state_machine.build_cleared_occurrence | S1, ACC5, AUD8 |
| PD-12 | Единицы/валюта: явные метки; без автоконвертации | policy.UnitsPolicy (непустые метки); views (UNITS_INCOMPATIBLE зарезервирован) | B6, C19, PD10_7 |
| PD-13 | in-memory + append-only + replay; fail-closed до восстановления | manager.recover/_replay_* (H7.3.1: источники watermark вкл. advance_confirmation); recovery_status; journal.verify_* | R12, S8/S10, DET2, AUD10, B12, H1_10–H1_12, H3_1–H3_6 |
| PD-14 | period=stream_epoch; streak LOSS+1/WIN→0/BREAKEVEN=unchanged/RESET_CLEARING=unchanged | policy.PeriodPolicy/StreakRules; manager._apply_closed/on_reset (агрегаты) | B6, ACC1–ACC5 |
| PD-15 | Missing/stale data → fail-closed/диагностика; без fallback | dictionaries.POSITION_DATA_UNAVAILABLE_REASONS; views.evaluate_mark; pricing | C16, PD10_5, E10/E11 |
| PD-16 | RiskContext adapter — внешний glue | VPM НЕ строит RiskContext (G3); portfolio_view — единственный канал | G3, F17 |
| PD-17 | Два реестра; проверки до мутаций; advance-no-op; смена config при непустом реестре запрещена | manager._InstanceState (state/diag); политика привязана при конструировании (H7.3.1: set_policy удалён — публичного канала смены нет; PD-17/NQ-8 на уровне владельца — H7_3_1_CORRECTIVE_ADDENDUM §2.1); guards | F12, F13, B10/B11, E19 |
| PD-18 | EXIT → активная позиция слота; EXIT@FLAT — no-op | resolve_transition_kind; EXIT_IGNORED_NO_POSITION | E7, E2 |
| PD-19 | Собственные хеши; без глобальных цепочек; ancestry; processing_ts вне identity | canonical/TRANSITION_IDENTITY_FIELDS; journal (V-9=B) | D10, DET3 |
| PD-20 | Строгая per-event модель; advance-only; якорная модель (A+2/K+1/bootstrap); BASELINE_UNRESOLVED fail-closed | manager.advance/on_reset/apply (H7.3.1: journaled advance_confirmation — append-before-state); PROTOCOL_VIOLATION_REASONS | F1–F4, F15, S11, S14, RESTORE-trace, H1_1–H1_9, H1_14–H1_16 |

## 2. NQ-1…NQ-9 (ратификация H.7.3.2) — как соблюдены реализацией

| NQ | Решение | Реализация |
|---|---|---|
| NQ-1 | OPTION B — MERGE | Реализация добавляет ТОЛЬКО virtual_position/ и IMPLEMENTATION/; исходный набор 61 файл не тронут (проверка защищённых — delivery report; G13) |
| NQ-2 | risk_gate/ — reference | Только публичный API risk_gate (RiskVerdict/константы); спецификация H.7.2 — норматив (см. conformance §4) |
| NQ-3 | Обязательный bootstrap-якорь | Нижняя граница v ≥ 2 (bootstrap); отсутствие якоря → BASELINE_UNRESOLVED fail-closed | 
| NQ-4 | api-ResetNotice: glue передаёт state_version_after | None-якорь → DC-2 применяется + BASELINE_UNRESOLVED (F-4); лечение смежным RESET с якорем | 
| NQ-5 | Явная регистрация provider'а | policy.price_policy.provider_versions (непустой lex-отсортированный кортеж); проверка на apply → PRICE_VALIDATION_FAILED | 
| NQ-6 | Адаптер — внешний owner-glue | PD-16 не менялся; docking-контракт — INTEGRATION_DOCKING_CONTRACT.md; тест-гейт F16 на публичных API | 
| NQ-7 | CONFLICTING_RESET fail-closed/owner resolution | manager.on_reset (та же эпоха, другой якорь → StateError; без авто-выбора) | 
| NQ-8 | Общее окно конфигураций после RESET | H7.3.1: окно исполняется владельцем — конструирование нового manager'а с новой политикой при пустом state-реестре после подтверждённого RESET (recover из журнала; B11); у активного manager'а публичного канала смены политики нет (set_policy удалён по решению владельца); окно RiskProfile — не действие VPM |
| NQ-9 | Локальная приёмка H7.2.5 выполнена → статус LOCAL_ACCEPTANCE_GATE_SATISFIED | Настоящая реализация запущена ОТДЕЛЬНЫМ ТЗ владельца (SOW) — данная поставка и есть исполнение этого решения |

## 3. Коррекция H.7.3.5 (PD-10 GROSS)

| Пункт H7_3_5 | Реализация | Тест |
|---|---|---|
| §5 формула remaining_qty × mark; Σ | views.build_portfolio_view | PD10_1, PD10_3 |
| §6 числовые примеры (LONG/SHORT 10×100→1000; 5×200→1000; LONG+SHORT→2000 не 0) | — | PD10_1, PD10_2 |
| §7 fail-closed отсутствие цены (None+причина; не ноль; ExecutionPrice ≠ mark) | views.evaluate_mark | PD10_5, C16 |
| §8 FLAT⇒0 только при подтверждении (ZERO_WHEN_CONFIRMED) | views | PD10_4 |
| §9 единицы (UNITS_INCOMPATIBLE) | policy + views | PD10_7 |
| §10 scope = один runtime_instance_id | views + отсутствие кросс-API | PD10_8 |
| §11 направление в PnL, не в экспозиции | DIRECTION_SIGN только в PnL-формулах | PD10_6, ACC3, PD10_3 |
| Историческая формула SUPERSEDED — не в активном коде | AST-проверка views | PD10_3 |

## 4. RQ-1…RQ-12 (H.7.2.4) и V-инварианты — смежные обязательства

| Контракт | Соблюдение | Тест |
|---|---|---|
| RQ-1 (EXIT integrity-only) | VPM не дублирует Risk Gate; EXIT@OPEN → CLOSED по allowed=True; BLOCKED-EXIT не существует у Risk Gate | G4, E6 |
| RQ-3/RQ-12 (обязательность/acceptance контекста) | домен glue/адаптера; VPM отдаёт PortfolioView | F17, PD10_* |
| RQ-5 (F-1 строгое равенство) | advance-first + apply PREFIX РОВНО; F-1 не ослаблен | F4, E16 |
| RQ-6 (INDETERMINATE финален) | не доходит до apply; прямой вызов → StateError | F14 |
| RQ-9 (окно профиля) | NQ-8-окно VPM согласовано | B10/B11 |
| RQ-10 (никаких собственных приостановок сверх принятых) | приостановка слоя — ТОЛЬКО по собственным протокольным нарушениям (GAP/EPOCH/BASELINE); ERROR_SIGNAL/диагностики не приостанавливают | E19, F11 |
| RQ-11 (направление зависимостей) | risk_gate не импортирует VPM | G9 |
| V-5 (fail-closed) | None≠0; закрытые словари; неизвестные значения → отказ | A7, PD10_5 |
| V-9=B (processing вне identity) | все хеши; тест | D4, D10, DET3 |
| V-11 (имя пакета) | virtual_position/ | — |
| V-12=A (ERROR_SIGNAL без автоприостановки) | guard 1 отсекает kind; приостановка не инициируется | E13, A-словари |
