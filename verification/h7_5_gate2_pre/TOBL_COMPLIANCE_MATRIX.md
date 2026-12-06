# SAMSUNG V4 — STAGE H7.5. GATE-2 PRE — матрица соответствия тестов архитектурным требованиям

Матрица связывает каждое обязательство §5.7.1 (TOBL-H5-1…9) с
фактическими тестами harness, корпусами, публичными API и критериями.
Статусы — ФАКТИЧЕСКИЕ результаты последнего полного прогона
(REPORT.md §3; `python -m pytest -q verification/h7_5_gate2_pre/tests`
— 89 passed).

Легенда: PASS — тест реально выполнен, все assertions прошли.

## 1. Сводная матрица TOBL

| ID | Обязательство §5.7.1 | Тестовый файл | Тестов | Корпуса | Статус |
|---|---|---|---|---|---|
| TOBL-H5-1 | Эквивалентность порядка: run(B) vs interleaved run([e_i]) на корпусах 1-3 потоков/1-3 экземпляров; кортежи DispatchOutcome побитово равны | tests/test_tobl_h5_1_dispatch_order.py | 24 | singleton (1/1); 2 потока/2 экз. (инструменты); 3/3 (инструменты); 2/2 (один инструмент, разные прогоны); 2 потока/1 экз. (две эпохи через RESET); отказный батч | **PASS (24/24)** |
| TOBL-H5-2 | Эквивалентность H.3-эволюции: state_version/дедуп/trace; state_payload/trace идентичны | tests/test_tobl_h5_2_h3_evolution.py | 9 | singleton; две эпохи; два экземпляра; дедуп (DuplicateEvent) | **PASS (9/9)** |
| TOBL-H5-3 | Эквивалентность H.6: DecisionResult/journal побитово равны (+ align/build_input, позиционные привязки) | tests/test_tobl_h5_3_h6_equivalence.py | 9 | singleton; сквозной смешанный (2 экз., тик, RESET, эпоха 2) | **PASS (9/9)** |
| TOBL-H5-4 (пере-скоуплен PHASE 1.7) | Эквивалентность downstream-журналов ПРИНЯТЫХ слоёв (SignalJournal/RiskJournal/PositionJournal); EJ НЕ требуется | tests/test_tobl_h5_4_downstream_journals.py | 10 | singleton; сквозной смешанный; окно S→T | **PASS (10/10)** |
| TOBL-H5-5 | Отказ-ветки: H3_REJECTED/AMBIGUOUS/NO_INSTANCE в обоих режимах; исходы и последующее поведение равны | tests/test_tobl_h5_5_failure_branches.py | 5 | отказный батч; api-RESET (NO_ACTIVE_TARGET); двойной экземпляр (AMBIGUOUS_TARGET) | **PASS (5/5)** |
| TOBL-H5-6 | RESET внутри/на границе батча; контракт §5.5 выполнен | tests/test_tobl_h5_6_reset_semantics.py | 6 | RESET в батче; RESET на границе (2 батча); изоляция 2 экз.; RESET-протокол cancel-до-on_reset; RESET_CLEARING | **PASS (6/6)** |
| TOBL-H5-7 (PHASE 1.1) | Частичная доставка: останов ПОСЛЕ подмножества; состояние == run(batch)-базлайну на том же подмножестве; никаких скрытых догоняющих доставок; явное продолжение | tests/test_tobl_h5_7_partial_delivery.py | 6 | singleton (останов после 3/6); окно S→T (останов после 3/6) | **PASS (6/6)** |
| TOBL-H5-8 (PHASE 1.1) | Детерминированный replay: повтор singleton-последовательности == run(batch) побитово (журналы всех слоёв, watermark, позиционные переходы, результаты событий) | tests/test_tobl_h5_8_replay.py | 10 | singleton; сквозной смешанный; окно S→тик→T | **PASS (10/10)** |
| TOBL-H5-9 (PHASE 1.2; пере-скоуплен PHASE 1.7) | Эквивалентность политики ОКНА ИСПОЛНЕНИЯ (ED-27): fill-before-advance + cancel-before-advance идентичны в run(batch)-post-pass и interleaved; watermark-трассировки §3.1.1 и PJ побитово равны на корпусах (i)-(v) | tests/test_tobl_h5_9_execution_window.py | 10 | (i) S→T; (ii) S→тик→T; (iii) S→U1→U2→T; (iv) RESET следующим событием; (v) multi-instance; (F) нарушение окна (негатив, fail-closed); (g) скоуп per rid | **PASS (10/10)** |

ИТОГО: 89 тестов / 89 passed / 0 failed / 0 blocked / 0 not run.

## 2. Матрица «тест → сценарий → публичные API»

### TOBL-H5-1 (24 теста = 4 проверки × 6 корпусов)

| Проверка | Критерий | API |
|---|---|---|
| outcome_tuples_bitwise_equal | кортежи DispatchOutcome (все 7 полей) побитово; затем ПОЛНЫЙ snapshot побитово | `SequentialEventLoop.run`, `EventLoopResult`, `deterministic_stream_merge`, `DecisionInputAdapter.align` |
| aggregate_event_loop_result_reconstructed | processed_count = Σ; failed_count = Σ; has_failures; outcomes в порядке (§5.3 D4) | `EventLoopResult` поля |
| h5_guarantees_t1_p7_p8 | T-1: порядок dispatch == merge (через execution_trace); P-7: ровно один исход/событие; P-8: processed_count == len(batch) при отказах | `RuntimeInstance.execution_trace`, `EventLoopResult` |
| r1_mirror_fresh_replay | повтор на свежем окружении == побитово | полная сборка HarnessEnv |

### TOBL-H5-2 (9 тестов)

| Проверка | Критерий | API |
|---|---|---|
| h3_state_identity | state_version/state_payload/execution_trace/state_sha256/lifecycle_status идентичны после обоих режимов | `state_version`, `state_payload()`, `execution_trace()`, `state_sha256()` |
| state_version_and_trace_contents | эволюция per-событие: state_version ≥ числа accepted; payload непуст | те же |
| dedup_identical | дубликат event_id → H3_REJECTED в обоих режимах; РОВНО одна trace-запись на event_id | dispatch outcomes; `execution_trace()` |
| h5_guarantees_preserved / r1_mirror | T-1/P-7/P-8/R-1 | obligations.py |

### TOBL-H5-3 (9 тестов)

| Проверка | Критерий | API |
|---|---|---|
| decision_results_bitwise | DecisionResult.as_dict побитово per-событие (вкл. NO_DECISION/cadence) | `DecisionEngine.decide` |
| align_build_input_bitwise | пары align 1:1; DecisionInput.as_dict побитово; привязка (event_id, state_version_after) | `align`, `build_input` |
| h6_journal_bitwise | DecisionJournal.all_records/digest побитово (DecisionJournal БЕЗ processing_timestamp [ФАКТ]) | `journal.all_records`, `journal.digest` |
| event_decision_binding | позиционные привязки событий и решений в merge-порядке | per-event records |
| h5_guarantees_and_r1 | T-1/P-7/R-1 | obligations.py |

### TOBL-H5-4 (10 тестов)

| Проверка | Критерий | API |
|---|---|---|
| signal_journal_bitwise | SignalJournal побитово + digest; ENTRY_SIGNAL присутствует | `SignalInterpreter.interpret`, `SignalJournal` |
| risk_journal_bitwise | RiskJournal побитово + digest + state; PERMITTED присутствует (F-1 контекст) | `RiskGate.check`, `RiskJournal`, `RiskContext` |
| position_journal_bitwise | PositionJournal побитово + digest; verify_continuity в ОБОИХ режимах; OPENED-переходы присутствуют | `PositionJournal.all_records/digest/verify_continuity`, `vpm.apply` |
| processing_timestamp_exclusion_contract | исключение НЕ-identity поля реализовано и идемпотентно (V-9=B) | strip_non_identity |
| no_h7_5_engine_journal | ExecutionJournal НЕ создан; исходы окна — книга harness; побитово | книга окна |
| h5_guarantees_and_r1 | T-1/P-7/P-8/R-1 (digests всех журналов) | obligations.py |

### TOBL-H5-5 (5 тестов)

| Проверка | Критерий | API |
|---|---|---|
| h3_rejected_branch | точный детерминированный порядок отказов (DuplicateEvent/OutOfOrderEvent/NO_INSTANCE_FOR_KEY); продолжение после отказов | dispatch outcomes; H3 reject-пути |
| no_active_target_branch | api-RESET владельцем (граница батчей); R-4-диагностика в error | `RuntimeInstance.reset()` |
| ambiguous_target_branch | 2 ACTIVE на одном ключе → РОВНО один AMBIGUOUS_TARGET; оба кандидата в диагностике; состояния кандидатов не изменились | `AmbiguousDispatchError` (T-2.1 порядок веток) |
| delivery_failure_journals | delivery_failure в журнале H.6 (P-22); DC-4 Reader'а | `journal.append_delivery_failure`, ReaderJournal |
| h5_guarantees_and_r1 | P-7/R-1 на отказном корпусе | obligations.py |

### TOBL-H5-6 (6 тестов)

| Проверка | Критерий | API |
|---|---|---|
| reset_inside_batch | исход kind='reset'; cancel(RESET) ДО on_reset; события новой эпохи в том же батче NO_ACTIVE_TARGET в ОБОИХ режимах (политика границы батчей); reactivation ровно 1 | `journal.append`, `vpm.on_reset`, `interpreter.apply_reset`, `gate.apply_reset` |
| reset_at_batch_boundary | полная post-reset обработка после границы побитово | + `reinitialize/activate` |
| reset_isolation_between_instances | P-5/P-6: RESET x не трогает y; reactivation per-rid | per-rid реестры |
| reset_pending_order_cancelled_before_on_reset | РОВНО одна cancel(RESET); нет fill; on_reset в трассе | книга окна + wm_trace |
| vpm_reset_clearing_state | RESET_CLEARING без цены; FLAT после; OPENED был до | `position_view`, PJ records |
| h5_guarantees_and_r1 | P-7/R-1 | obligations.py |

### TOBL-H5-7 (6 тестов)

| Проверка | Критерий | API |
|---|---|---|
| abort_stops_after_delivered_subset | HarnessAbort; РОВНО N доставлено; префикс merge-порядка | interleaved run(abort_after) |
| prefix_state_equals_batch_baseline_on_subset | состояние префикса == run(batch) на том же подмножестве (побитово) | полная сборка |
| explicit_continuation_no_hidden_catch_up | продолжение доставляет РОВНО остаток; итог == run(batch) на полном корпусе | повторный run() |
| continuation_outcomes_equal_baseline_outcomes | последующие исходы + окно == базлайн (побитово) | — |
| no_repeat_delivery_of_delivered_events | повтор префикса → H3_REJECTED (никакой тихой идемпотентности) | dispatch outcomes |
| r1_mirror_fresh_replay | цикл останов+продолжение воспроизводим побитово | obligations.py |

### TOBL-H5-8 (10 тестов)

| Проверка | Критерий | API |
|---|---|---|
| replay_reproduces_final_state | 2 независимых interleaved-прогона == побитово | полная сборка |
| replay_matches_run_batch_baseline | replay == run(batch) побитово | — |
| watermark_trace_replayed_bitwise | wm-трассировка §3.1.1 == в replay и базлайне; ops полны | wm_trace |
| position_transitions_replayed_bitwise | PJ == побитово; continuity | PositionJournal |
| event_results_replayed_bitwise | DispatchOutcome + DecisionResult == | — |
| h5_guarantees | T-1/P-7/P-8/T-2 в replay | obligations.py |

### TOBL-H5-9 (10 тестов)

| Проверка | Сценарий | Критерий | API |
|---|---|---|---|
| a_fill_before_advance_adjacent | (i) S→T | fill_created→apply→fill_applied ДО advance(T); apply_index < advance_index в трассе; confirmed/applied якоря §3.1.1 | `vpm.apply`, `confirmed_watermark`, `applied_watermark`, PJ |
| a_watermark_trace_bitwise | (i) | трасса побитово в обоих режимах | wm_trace |
| b_cancel_before_advance_on_tick | (ii) S→тик→T | cancel(EXECUTION_WINDOW_EXPIRED) ДО advance(тика); поздний T не исполняет старый; новый ордер на T | `confirmed_watermark`, книга окна |
| c_order_cancelled_at_first_next_accepted | (iii) S→U1→U2→T | отмена на U1; T не исполняет старый ордер | — |
| d_reset_as_next_event | (iv) | cancel(RESET) до on_reset; никаких fill; пост-reset == | `vpm.on_reset` |
| e_multi_instance_interleaving | (v) | изоляция per-rid; каждый watermark корректен | per-rid watermarks |
| f_window_violation_fail_closed | (F) негатив | execution_blocked + protocol_violation; apply отклонён РЕАЛЬНЫМ guard 3 (PositionStateError); ордер заморожен; карантин; ретро-cancel/fill отсутствуют | `vpm.apply` (ожидаемый отказ), `applied_watermark`, PJ protocol_violation |
| g_window_scope_per_rid | (g) ED-28 | ≤1 outstanding на rid во всех корпусах/режимах | книга окна |
| pd20_no_watermark_weakening | все | РОВНО один advance на accepted; confirmed == (epoch, sv) РОВНО; окно до advance | `vpm.advance`, `confirmed_watermark` |
| h5_guarantees_and_r1 | — | T-1/P-7/R-1 | obligations.py |

## 3. Обязательные проверки §6 ТЗ гейта (во всех девяти TOBL)

| Гарантия H5 | Где проверяется | Способ |
|---|---|---|
| T-1 — порядок | check_t1_dispatch_order (H5-1/2/3/4/8/9) | execution_trace порядок == merge-порядок доставленных |
| P-7 — exactly-one-outcome-per-event | check_p7_exactly_one_outcome (все TOBL) | len(records) == len(batch); delivered == merge |
| R-1 — без-памяти-между-вызовами | check_r1_fresh_replay (H5-1/2/3/4/5/6/7/9) + сам TOBL-H5-8 | повтор на свежем окружении == побитово |
| T-2/T-2.1 — отказные ветки | TOBL-H5-5 (полностью); H5-8 (replay отказов); отказные корпуса в H5-1 P-8 | точные исходы/порядок перехвата (AMBIGUOUS первой веткой) |
| P-8 — batch-атомарность | check_p8_batch_atomicity (H5-1/2/4/8) на отказных корпусах | processed_count == len(batch) при failed>0; has_failures; failed_count |

Сравнение НЕ ограничивается итоговым количеством событий: побитово
сравниваются фактические исходы (все 7 полей DispatchOutcome),
DecisionResult, DecisionInput, элементы потока (DC-1…DC-4),
SignalRecord/RiskVerdict, журналы H.6/H.7.0/H.7.1/H.7.2.5/H.7.3.1
(вкл. digest), H.3 state_payload/execution_trace/state_version,
watermark-трассировки §3.1.1 (confirmed/applied до/после каждой
операции), книга исходов окна, карантин execution_blocked и
reactivations (в пределах соответствующего TOBL).

## 4. Границы покрытия (честно)

1. **EXIT-филлы**: не воспроизводимы на реальной собранной цепочке —
   fixture-каталог H.3 содержит ТОЛЬКО исполняемые entry-блоки;
   exit-блоки начального каталога SPECIFIED ONLY (не исполняются в
   Runtime). Ордера harness — ENTRY; PJ-переходы — OPENED/
   RESET_CLEARING/diagnostic. Путь EXIT использует тот же код окна;
   полное exit-покрытие — Post-implementation proof (§5.7.2).
2. **Мульти-инструментальный FILL в одном rid**: заблокирован по
   построению (ED-28/PHASE 1.3: ≤1 outstanding на rid; событие несёт
   РОВНО ОДИН instrument_id) — сценарий E-T23(f) проверяется
   изоляцией квалификации (BAR_CLOSED чужого инструмента не
   квалифицирует ордер) и корпусом двух прогонов одного инструмента.
3. **provider-отказы цены** (PRICE_EVIDENCE_UNAVAILABLE/INVALID):
   ветка кода окна присутствует (PriceRejection → order_cancelled),
   но dedicated-корпус не выполняется — все provider-вызовы harness
   валидны по построению (evidence — verbatim payload принятого
   события). Отказные ветки цены относятся к слою исполнения и
   полностью покрываются TOBL-PI-1…4 (§5.7.2) на фактическом движке.
4. **D2/D3 (честные различия)**: смешанные корпуса с RESET'ом внутри
   батча проверяют политику границы батчей (NO_ACTIVE_TARGET для
   событий новой эпохи в обоих режимах — D3 не маскируется); отказ
   downstream в run(batch) (D2) вне скоупа harness — это семантика
   post-pass §5.7.3, фиксируемая на интеграции.
