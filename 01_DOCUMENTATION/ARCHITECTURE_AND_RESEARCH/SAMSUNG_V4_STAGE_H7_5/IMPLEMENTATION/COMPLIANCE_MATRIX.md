# SAMSUNG V4 — STAGE H7.5 IMPLEMENTATION V1 — COMPLIANCE MATRIX (ED-1…ED-31)

**Дата:** 2026-12-06. Трассируемая матрица «ратифицированное решение →
реализация → тест». Условие приёмки №14 ТЗ (финальная самопроверка:
«Сверить каждое решение с ED-1…ED-31»).

| ED | Решение (PHASE 1.7) | Реализация | Тесты |
|---|---|---|---|
| ED-1 | Компоновка virtual_execution/ (model/dictionaries/journal/engine/errors) | `__init__.py`, `errors.py`, `dictionaries.py`, `models.py`, `identity.py`, `validation.py`, `journal.py`, `engine.py`, `pricing.py`, `lifecycle.py`, `composition.py` (ТЗ GROUP A добавляет identity/validation; соответствие §3 ARCH документировано в PUBLIC_API_REFERENCE §1) | test_foundation |
| ED-2 | ORDER_SIDE_VALUES={BUY,SELL} + детерминированный маппинг (ENTRY LONG→BUY; ENTRY SHORT→SELL; EXIT LONG→SELL; EXIT SHORT→BUY) | `engine.process_allowed_decision` (side-маппинг §4.3), `dictionaries.ORDER_SIDE_VALUES` | test_foundation::TestClosedDictionaries; test_order_lifecycle |
| ED-3 | Автомат PENDING→FILLED→APPLIED / PENDING→CANCELLED; без FILLED→CANCELLED; fill-level VOIDED | `lifecycle.ORDER_TRANSITIONS/FILL_TRANSITIONS`; заморозка FILLED при Outcome 2 | test_order_lifecycle::TestStateMachine; test_reset_protocol::test_fills_resolved_via_outcome_protocol |
| ED-4 | Идемпотентность: content-dedup + конфликт ключа (ExecutionStateError) | `engine.process_allowed_decision` (дедуп/конфликт); идемпотентный confirm | test_order_lifecycle::TestDedupAndConflict; test_fill_handoff::test_confirm_idempotent |
| ED-5 | Кардинальность: 1 decision→≤1 ордер; 1 ордер→1 полный филл; ≤1 outstanding на rid; EXIT = весь remaining | движок (state-registry, OUTSTANDING_ORDER_EXISTS; quantity = remaining_qty) | test_order_lifecycle::TestCardinalityAndEligibility; test_fill_handoff::test_scenario_12 |
| ED-6 | ELIGIBLE_PRICE_EVENT_KINDS={BAR_CLOSED}; определение допустимого бара; не-accepted — skip | `dictionaries.ELIGIBLE_PRICE_EVENT_KINDS`; `lifecycle.qualification_matches`; окно не потребляется не-accepted | test_execution_window::test_scenario_7 |
| ED-7 | NEXT_BAR_OPEN: price == bar["open"] payload T; price_source_policy=LATER_EVENT | `pricing.build_execution_price/next_bar_open_price_payload` | test_bar_evidence; test_execution_price |
| ED-8 | Отказ цены допустимого бара → ORDER_CANCELLED без fallback; НОЛЬ retries provider | `engine.fill_outstanding_orders` (provider-ветки) | test_execution_price::test_scenario_23/test_zero_retries/test_no_fallback |
| ED-9 | Количество: ENTRY=policy.quantity_for(); EXIT=remaining_qty; quantity_basis словарь | движок (quantity_basis POLICY_FIXED_VALUE/POLICY_MAPPING/EXIT_REMAINING_POSITION) | test_order_lifecycle |
| ED-10 | Протокол двух журналов glue-исполнимый (fill_created → vpm.apply → fill_applied); append-before-state | `engine.fill_outstanding_orders` (шаг 1) + `composition._execute_apply` (шаг 2 glue) + `engine.confirm_fill_applied` (шаг 3) | test_fill_handoff::TestTwoJournalProtocol |
| ED-11 | Recovery: UNRECOVERED→recover(свой EJ)→RECOVERY_ACK; EXG-1…6; K1 fail-closed | `engine.recover()`; `RecoverySession._exg_gate` | test_recovery (12 тестов); test_execution_journal::test_scenario_13 |
| ED-12 | RESET-порядок: отмены ДО vpm.on_reset; RESET_CANCELLED; verify после | `engine.on_reset` + `composition._reset_protocol` (шаги 1-6) | test_reset_protocol (8 тестов) |
| ED-13 | ExecutionJournal: композиция-зеркало; 11 kind'ов; API JournalDigestSource+verify_* | `journal.py` (точная семантика verify_continuity/verify_record) | test_execution_journal (20 тестов) |
| ED-14 | H7.5 не пишет в H7.4; активация EXECUTION — отдельная фаза | импорт-запрет audit_ledger (AST-тест); движок не вызывает Ledger | test_fail_closed::test_engine_does_not_touch_audit_ledger |
| ED-15 | FILL-конвейер: fill-фаза до advance; PD-20 сохранён | композиция (окно до advance; проверка PD-20 шаг 4) | test_execution_window::TestFillBeforeAdvance |
| ED-16 | H5 singleton-run — только с публичным merge; api-RESET на границах батчей | composition: stream_merge — ПУБЛИЧНАЯ функция H.5 (инъекция); реактивация только на границах батчей | test_execution_window; composition tests |
| ED-17 | Приостановка H6: существующие ордера продолжают; новых нет | ордера ведутся движком независимо от suspension; окна разрешаются | test_execution_window (окна не зависят от decision-потока) |
| ED-18 | Наблюдаемость отказа: каждый allowed-вердикт → движок; execution_enabled=False → order_not_created(EXECUTION_NOT_PERMITTED) audit-only | `engine.process_allowed_decision` | test_execution_config::TestExecutionDisabled |
| ED-19 | Импорт-белый список (8 позиций вкл. PositionTransition; НЕ manager) | фактические импорты пакета; ПРИМЕЧАНИЕ: из virtual_position дополнительно потребляются словарная константа `EVENT_TIME_ABSENT_DECLARED` (`virtual_position.dictionaries`) и контрактный тип отказа `PriceRejection` (`virtual_position.pricing`) — РОВНО те же точки импорта, что в ПРИНЯТОМ GATE-2 harness (`verification/h7_5_gate2_pre/gate2_harness/driver.py`: `from virtual_position.dictionaries import EVENT_TIME_ABSENT_DECLARED`, `from virtual_position.pricing import PriceRejection`); это словарные/контрактные поверхности цены (validate_execution_price_causality РОВНО её возбуждает), НЕ приватные структуры; класс VirtualPositionManager и модуль virtual_position.manager НЕ импортируются | test_fail_closed::test_engine_does_not_touch_audit_ledger (AST); test_execution_price (PriceRejection-ветки) |
| ED-20 | Pre-flight полный ДО fill_created; VPM-отказ после pre-flight = протокол-нарушение | `engine._preflight_and_fill` (п.1-8 LIFECYCLE §6) | test_fill_handoff; test_execution_price; test_recovery::test_k1_resume_closed_window |
| ED-21 | PositionStateSource + PositionSnapshot + staleness + POSITION_VIEW_* причины | `engine.PositionStateSource`; `composition.VpmPositionStateSource`; `_capture_snapshot` | test_execution_config::TestPolicyBinding; test_fail_closed |
| ED-22 | Recovery input-resolution: Option A (recovery_inputs в fill_created) основной; lineage-сверка | `engine._preflight_and_fill` (payload recovery_inputs); `_reconstruct_apply_inputs` | test_recovery::TestK1Resume (4 теста) |
| ED-23 | BarEvidence handoff: frozen Mapping, provider-верификация, signature price_for(*, order, bar_evidence) | `pricing.BarEvidence`; `NextBarOpenPriceProvider.price_for` | test_bar_evidence (16 тестов) |
| ED-24 | price_time: EVENT_TIME_ABSENT_DECLARED (price_time=None); price_time/time_policy в identity; фабрикация запрещена | `pricing` (payload); pre-flight движка требует РОВНО эту конвенцию | test_execution_price::TestPriceIdentity; test_fail_closed::test_price_time_never_fabricated |
| ED-25 | RESET/K2 — РОВНО три исхода; СОВМЕСТНОЕ доказательство (реестры И PJ); fill_voided НИКОГДА поверх перехода | `engine.resolve_incomplete_fill` (`_six_state_decision`) | test_reset_protocol::test_fills_resolved_via_outcome_protocol; test_recovery::TestOutcomeProtocol |
| ED-26 | H5 singleton-run — жёсткий гейт TOBL-H5-1…9 (GATE-2 PRE) | harness принят владельцем (baseline baadaa3); композиция использует РОВНО публичный merge | verification/h7_5_gate2_pre (89 PASS; не изменён) |
| ED-27 | Окно исполнения: T = РОВНО следующее accepted-событие; cancel-before-advance; уже закрытое окно → EXECUTION_BLOCKED | `engine.fill_outstanding_orders` (гейт 2.0-а/2.0-б); `WindowEventAnchors` | test_execution_window (11 тестов) |
| ED-28 | Один instrument_id на runtime_instance_id; мульти-инструментальный FILL в одном rid ЗАПРЕЩЁН; >1 слотов → POSITION_VIEW_AMBIGUOUS | движок (ED-28-реестр; ExecutionStateError); VpmPositionStateSource (AMBIGUOUS-отображение) | test_execution_config::test_ed28/test_scenario_21 |
| ED-29 | E4 (окно append-before-state RESET-пути) → Outcome 3 — ЕДИНСТВЕННОЕ поведение v1; альтернативы DEFERRED | `_six_state_decision` (E4 → Outcome 3; НИ fill_applied, НИ fill_voided); deferred-пути НЕ реализованы | test_recovery::test_scenario_18/test_scenario_19 |
| ED-30 | K2a: РОВНО семь шагов до ack; РОВНО ОДИН глобальный vpm.recover() на сессию (glue) | `RecoverySession._execute` (шаги 6-9); `engine._six_state_decision` (шаги 4-6 движка) | test_recovery::test_scenario_17 |
| ED-31 | Точный API PJ-верификации; recovery-сессия формально (12 шагов; запреты); E1 — только при полном независимом доказательстве | `gather_joint_fill_evidence` (verify_continuity всего журнала + verify_record); `RecoverySession` (12 шагов; реестр сессии) | test_recovery (12 тестов); test_execution_journal |

## Отложенные позиции (DEFERRED — сознательно НЕ реализованы)

| Позиция | Статус | Подтверждение |
|---|---|---|
| U-8: активация слоя EXECUTION H7.4 | DEFERRED (отдельная фаза) | движок не вызывает audit_ledger; JournalDigestSource-совместимость подготовлена |
| U-9: multi-slot selector | DEFERRED | >1 слотов → POSITION_VIEW_AMBIGUOUS (fail-closed) |
| U-10: wall-clock expiry | DEFERRED | никаких таймеров; ядро без времени (N-20) |
| ED-29 альтернативы: re-delivery ResetNotice (TOBL-R1(a)) / реконструкция RESET через vpm.recover() (TOBL-R1(b)) | DEFERRED за пределы v1 | в коде НЕТ ни одного пути re-delivery/реконструкции для E4; тесты подтверждают Outcome 3 |
| L3: рестарт ОС-процесса (durable) | DEFERRED (H7.6) | in-memory журналы; реинжекция — glue (L2 реализована) |

## Границы реализации против ТЗ GROUP G

* Псевдоним `VirtualExecutionEngine = ExecutionEngine` (BOUNDARIES §3
  blueprint и ТЗ GROUP G — РОВНО один класс).
* `fill_outstanding_orders` принимает `window_event` (BarEvidence |
  WindowEventAnchors): BarEvidence — ED-23 для BAR_CLOSED;
  WindowEventAnchors — якоря не-барового accepted-события (окно ED-27
  разрешается ЛЮБЫМ следующим accepted-событием). Blueprint-подпись
  (BOUNDARIES §3) дополнена без изменения семантики окна; отклонение
  задокументировано в IMPLEMENTATION_REPORT §«Отклонения от blueprint».
* `on_reset` принимает keyword-only `fill_evidence` (R §5.2: решение о
  филле CREATED-без-ack — ВСЕГДА через протокол трёх исходов ДО
  vpm.on_reset; доказательство — glue). Отсутствие доказательства при
  незавершённых филлах → RESET приостанавливается fail-closed (RK1:
  повторная доставка разрешена).
* `resolve_incomplete_fill`, `bind_order_context`, `fill_for`,
  `incomplete_fills`, `blocked_runtime_instances`, `snapshot` —
  публичные примитивы GROUP F/G (R §3.3.1 шаг 3; ED-22; инспекция).


---

## GATE-9 POST — ЗАКРЫТИЕ TOBL-PI-1…4 (2026-12-07; база f7c85fb6)

Финальное интеграционное закрытие — `virtual_execution/tests/
test_gate9_post.py` (27 тестов; H7.5 suite 303 passed; полный отчёт —
`GATE_9_POST_ACCEPTANCE_REPORT.md`). Замороженные компоненты не
изменены. Статусы PI:

| PI | Требование (E §5.7.2) | Доказательство (тест) | Статус |
|---|---|---|---|
| PI-1 | Эквивалентность batch_post_pass ↔ interleaved: EJ, fills, PJ, переходы VPM, identity bindings, wm_trace, итоговые позиции, статусы ордеров | TestGate9PI1ModeEquivalence::test_full_equivalence_across_modes[entry_corpus/entry_exit_corpus] (побитово, исключение — processing_timestamp V-9=B) | PASS |
| PI-2 | Порядок fill_created→fill_applied→transition→advance; watermark до apply/после apply/после advance; signal/price/fill/transition-якоря; отсутствие ретроактивного исполнения; каузальные нарушения → fail-closed | TestGate9PI2CausalOrder (3 теста; реальные EJ+PJ+wm_trace, ОБА режима; ED-8-отмена окна; отказ apply → halt) | PASS |
| PI-3 | RESET в обоих режимах (отмены ДО VPM RESET; pending не исполняются; якоря EE↔VPM; verify; идемпотентность; карантинный RID; независимые RID) + RecoverySession E2/E4 (РОВНО ОДИН recover при E2; НОЛЬ при E4-only; K2a; EXG; ED-31(B)) | TestGate9PI3Reset (3 теста × 2 режима) + TestGate9PI3Recovery (3 теста; composition-bound сессии; пост-сессионное продолжение) | PASS |
| PI-4 | Сквозная цепочка decision→order→fill→price→transition по РЕАЛЬНЫМ журналам для КАЖДОГО применённого филла; exactly-once; без сирот/дубликатов | TestGate9PI4CrossJournalChain (2 теста; ENTRY+EXIT филлы; оба режима) | PASS |
| EXIT | Сквозной ENTRY→EXIT (ТЗ §3 шаги 1-14; PD-5; PD-2/PD-18-зеркала; идемпотентность) | TestGate9ExitEndToEnd (4 теста; fixture-стратегия — санкционирована ТЗ §3; находка о upstream-недостижимости EXIT задокументирована в отчёте) | PASS (fixture-стратегия) / ARCH-FINDING (upstream) |
| Детерминизм/негативы | ТЗ §8 | TestGate9DeterminismNegatives (6 тестов) | PASS |


---

## CORRECTION A — устранение нерабочих assertions PI-2/PI-4 (2026-12-07; база 692ae15)

Аудит владельца выявил два всегда-PASS assertions в `test_gate9_post.py`
(PI-2: placeholder-assert; PI-4: `or True`). Оба устранены: PI-2 — реальные
проверки конкретных `fill_sha256` (fill_created→fill_applied по record_index
внутри EJ) и порядок apply→advance по позициям единого пространства
`wm_trace` (верификатор `_apply_advance_order_defect`); порядок МЕЖДУ
журналами (EJ↔PJ) — **NOT COVERED** (нет общего witness — намеренно не
утверждается). PI-4 — тест-онли верификатор `_fill_chain_defect` на реальных
журналах обоих режимов: число/уникальность fill_created, ровно одно
подтверждение, ровно один PJ-переход, сироты/дубликаты, ENTRY/EXIT отдельно
(BUY/SELL) и вместе. Добавлены мутационные негативы
(`TestGate9ChainDefectDetection`, 7 дефектов + позитивный контроль) —
доказательство живости проверок. Раскрыто и исправлено: заголовок класса
`TestGate9PI4CrossJournalChain` был утрачен при сборке предыдущей поставки
(тесты выполнялись в классе PI3Recovery) — восстановлен, покрытие не
уменьшено. Итог: H7.5 311 passed ×2, GATE-2 89, защищённая регрессия 1105.
Статусы: PI-2 PASS (с NOT COVERED под-пунктом), PI-4 PASS.


---

## CORRECTION B — диагностика ошибки и строгий порядок apply/advance (2026-12-07; база a4a219d)

Исправление №1 (PI-4): диагностическое сообщение assert'а watermark использовало
несуществующую переменную `order` (NameError при провале маскировал причину) —
заменено на находящуюся в scope `order_payload`; смысл проверки не изменён,
failure-путь проверен пробой (AssertionError, не NameError). Исправление №2
(PI-2): `_apply_advance_order_defect` переведён с min/max-проверки (ловила
только полный разворот) на строгую per-event проверку связанных пар
event_id по фактическому контракту wm_trace (≤1 apply + ≤1 advance на
событие, exactly-once): любой apply после своего advance обнаруживается,
дубликаты — отдельные маркеры; никаких утверждений между независимыми
событиями и кросс-журнально EJ/PJ. Новый regression-тест
`test_negative_partial_apply_after_advance` (частичное нарушение g9-5 при
корректной g9-3; прежняя логика на этих данных дефект НЕ находила — доказано
пробой); негатив полного разворота сохранён. Always-pass паттерны — 0;
AST-аудит имён диагностик — 0 undefined. Прогоны GLM (3.12.16): 312 passed ×2,
89 passed, защищённая регрессия 1105 passed. Статус: READY FOR OWNER REVIEW.
