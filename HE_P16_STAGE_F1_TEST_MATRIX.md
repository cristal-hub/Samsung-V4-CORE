# HE-P16 — STAGE F1 TEST MATRIX (ВЫПОЛНЕНА)
# Сценарии Раздела B матрицы F0 + adversarial/AST-слой этапа; результаты прогона прилагаются.

**Контекст:** HEAD `a747ab68dcf0587df845b9db629cc23011b76a26` — baseline поставки F1 (HEAD на момент выполнения работ F1). Существующее покрытие на старте — 3612 passed + 36 skipped (воспроизведено F0). Итог после F1 — **3699 passed + 36 skipped + 0 failed** (3612 + ровно 87 новых F1-тестов). [Correction 02, 2026-12-14: baseline сохранён как исторический; актуальный HEAD на момент проверки Correction 02 — `237f82df03a3c8516d63807ad1766741adfdf70e`; актуальные счётчики — `HE_P16_STAGE_F1_CORRECTION_02_TEST_REPORT.md` (3745 passed + 36 skipped + 0 failed).]

**Правила матрицы F0 соблюдены:** каждый тест фиксирует вход, ленту, ожидаемый результат, typed-отказ и контракт; ни один существующий тест не изменён; детерминизм (без wall-clock/случайности/сети); AST-тесты на каждый новый модуль; провал typed-refusal теста = stop gate.

---

## Раздел 1. Сценарии T-01…T-12 матрицы F0 (Раздел B) — реализация в F1

| ID | Сценарий | Реализация (тест) | Результат | Слой |
|---|---|---|---|---|
| T-01 | Нормальная сертификация chronology | `test_stage_f1_certification.py::test_f1_certification_of_real_accepted_bar_closed`, `::test_f1_certification_chronology_tape`, `test_stage_f1_carrier_runtime.py::test_f1_t01_chronology_six_real_bars` | PASS | UNIT/INTEGRATION |
| T-02 | Сертификация отражает ленту DeliveryReport | `test_stage_f1_delivery_correlation.py::test_f1_t02_certified_stream_equals_delivery_report`, `::test_f1_two_instrument_run_each_carrier_correlates_own_stream`, `test_stage_f1_driver_end_to_end.py::test_f1_full_chain_real_processing_to_correlation` | PASS | INTEGRATION |
| T-03 | Duplicate accepted (точный повтор) — link | Stage E 84 теста носителя (без изменений) + `test_stage_f1_restore_tampering.py::test_f1_t11_repeat_of_last_event_idempotent_after_restore` (через РЕАЛЬНЫЙ runtime: DuplicateEvent → H3_REJECTED, carrier побитово не меняется; прямой advance в codec — тот же документ) | PASS | UNIT |
| T-04 | Conflicting duplicate | Существует (`test_c01_c_*` Stage E, без изменений); через runtime: повтор → H3_REJECTED, сертификат не существует (`test_f1_rejected_event_never_certified_and_never_in_trace`) | PASS (существующий + link) | UNIT |
| T-05 | Missing event (gap) | Существует (`test_s21_*` Stage E) + `test_f1_rejected_event_never_certified_and_never_in_trace` (gap через РЕАЛЬНЫЙ loop: H3_REJECTED, транзакционность журнала) | PASS | UNIT |
| T-06 | Out-of-order | Существует (Stage E) + runtime-уровень: `test_f1_sink_rejected_event_returns_result_carrier_untouched` | PASS | UNIT |
| T-07 | Wrong instrument / epoch / run identity | Существует (`test_c01_a_*`) + producer/контур: `test_f1_instrument_and_run_mismatch_refused`, `test_f1_stream_epoch_mismatch_refused`, `test_f1_cross_instance_outcome_refused`, `test_f1_instrument_mismatch_refused_by_contour` | PASS | UNIT |
| T-08 | Uncertified / malformed certification | Существует (`test_c01_b_*`) + producer: `test_f1_surrogates_refused_dict_json_report_shapes` (dict/JSON-суррогаты), монополия AST (`test_stage_f1_import_boundaries.py`) | PASS | UNIT/AST |
| T-09 | Persist в RuntimeState.blocks + restore | `test_stage_f1_restore_tampering.py::test_f1_t09_persist_snapshot_restore_roundtrip_multi_event` (многособытийный вариант F1) + `test_stage_f1_carrier_runtime.py` (атомарный коммит каждого события) | PASS | INTEGRATION |
| T-10 | Restore после interrupted replay | `::test_f1_t10_restore_continue_tape_matches_uninterrupted_run`, `test_stage_f1_driver_end_to_end.py::test_f1_interrupted_run_restore_parity_wrapped_sink` | PASS | INTEGRATION |
| T-11 | Repeated replay идемпотентен | `::test_f1_t11_repeat_of_last_event_idempotent_after_restore` | PASS | INTEGRATION |
| T-12 | Не-барные события не двигают прогрессию | Существует (`test_c01_b_*`) + F1: `test_f1_non_bar_event_commits_without_progression` (РЕАЛЬНЫЙ MARKET_DATA_UPDATE), `test_f1_market_data_event_not_qualifying` (producer), `test_f1_reset_refusal_real_reset_event` (РЕАЛЬНЫЙ RESET_REQUESTED → CONTOUR_RESET_NOT_SUPPORTED) | PASS | UNIT/INTEGRATION |

## Раздел 2. Новые F1-гейты, добавленные этапом (обязательные по правилу 4 матрицы F0)

| Группа | Тесты | Результат |
|---|---|---|
| AST/импорт-границы (2 модуля × allowlist/forbidden roots/nondeterminism) | `test_stage_f1_import_boundaries.py` (16) | PASS |
| Монополия producer'а (F0-OD-B) | `::test_stage_f1_certificate_construction_token_single_site`, `::test_stage_f1_producer_imported_only_by_integration`, `::test_stage_f1_certify_call_only_from_integration`, `::test_stage_f1_producer_public_surface_minimal`, `::test_stage_f1_producer_refuses_every_non_function_attribute`, `::test_stage_f1_integration_does_not_construct_certificates`, `::test_stage_f1_no_second_bar_progression_engine` | PASS |
| Связка DispatchOutcome ↔ RuntimeEvent (журнал, полный набор полей) | `test_stage_f1_certification.py::test_f1_trace_record_exists_and_binds_outcome`, `::test_f1_fabricated_perfect_outcome_without_trace_refused`, `::test_f1_outcome_of_another_event_refused`, `::test_f1_substituted_event_same_id_other_event_time_refused`, `::test_f1_substituted_event_same_id_other_source_refused`, `::test_f1_honest_boundary_payload_only_substitute_same_certificate` | PASS |
| Атомарность/согласованность контура | `test_stage_f1_carrier_runtime.py::test_f1_state_version_and_cursor_mirror_instance`, `::test_f1_failed_observe_leaves_state_bitwise_identical`, `::test_f1_two_runs_bitwise_identical_state`, `::test_f1_state_payload_read_only`, `::test_f1_certificates_derived_from_real_outcomes_only`, `::test_f1_sink_returns_real_loop_result` | PASS |
| Строгий restore + tampering | `test_stage_f1_restore_tampering.py::test_f1_tampered_state_payload_detected_by_stamp`, `::test_f1_tampered_identity_detected_by_stamp`, `::test_f1_foreign_identity_envelope_with_valid_stamp_refused`, `::test_f1_non_active_status_refused`, `::test_f1_restore_wrong_stream_epoch_state_refused`, `::test_f1_restore_tampered_carrier_identity_refused_by_codec`, `::test_f1_restore_tampered_cursor_caught_by_mirror_check`, `::test_f1_restore_last_event_mismatch_caught_by_mirror_check`, `::test_f1_restore_on_instance_behind_cursor_refused`, `::test_f1_restore_on_reset_instance_refused` | PASS |
| Корреляция (пропуски/лишние/identity/останов) | `test_stage_f1_delivery_correlation.py` (17 тестов, включая `::test_f1_real_stopped_run_report_refused`, `::test_f1_correlation_detects_progression_mismatch`) | PASS |
| Протокол sink HE-2 (синглтон-батч, unbound, fail-closed сборка) | `test_stage_f1_carrier_runtime.py::test_f1_sink_singleton_batch_protocol`, `::test_f1_sink_unbound_instance_refused`, `::test_f1_sink_construction_fail_closed`, `::test_f1_contour_construction_fail_closed` | PASS |
| Закрытые словари причин (14 producer / 22 контур) | `test_stage_f1_certification.py::test_f1_error_reason_codes_closed_dictionary`, `test_stage_f1_carrier_runtime.py::test_f1_reason_codes_closed_dictionary` | PASS |

## Раздел 3. Итог прогона

* F1-набор: **87 passed / 0 failed** (16+20+16+15+17+3).
* Полный per-package regression: **3699 passed + 36 skipped + 0 failed** — лог в `HE_P16_STAGE_F1_REGRESSION_LOG.txt`.
* Провалов typed-refusal тестов нет → stop gate не сработал.
