# HE-P16 R1 — T0 TEST MATRIX (Phase C)

**Объект:** `scripts/tests/test_run_regression.py` v2 — 82 теста (80 passed + 2 skipped на Linux; 2 skipped — Windows-only, выполняются владельцем).
**Соответствие 22 категориям задания (§5 Phase C):**

| # | Категория | Тесты | Тип |
|---|---|---|---|
| 1 | CLI parsing | `test_cli_list_and_dry_run_mutually_exclusive`, `test_cli_rejects_non_positive_suite_timeout`, `test_cli_json_out_existing_file_requires_overwrite` | in-process CLI (main) |
| 2 | Registry integrity | `test_registry_ids_unique_and_roles_valid`, `test_registry_default_selection_23_core_plus_legacy_skip`, `test_registry_targets_exist_in_real_repo`, `test_registry_floors_match_documented_baseline`, `test_pytest_base_args_have_no_hidden_skips`, `test_suite_timeout_default_is_documented` | статические |
| 3 | Registry drift | `test_drift_detects_new_test_root`, `test_drift_detects_missing_registered_root`, `test_drift_detects_rename_as_missing_plus_new`, `test_drift_ignores_legacy_candidate_root`, `test_drift_ignores_inbox_copies`, `test_drift_ignores_irrelevant_directories`, `test_drift_detects_root_level_test_file`, `test_drift_no_drift_on_consistent_state`, `test_cli_drift_fail_closed_refuses_to_run`, `test_cli_drift_allow_flag_runs_but_not_clean_pass`, `test_cli_list_shows_drift_warning_but_exits_zero` | прямые + CLI |
| 4 | Suite discovery | `test_drift_*` (discovery-правила) + `check_registry_drift` покрытие subtree | прямые |
| 5 | Dry run | `test_cli_dry_run_shows_exact_commands_without_running` | CLI |
| 6 | List mode | `test_cli_list_mode_shows_plan_and_floors` | CLI |
| 7 | Normal subprocess execution | `test_default_exec_fn_real_subprocess_completes`, `test_default_exec_fn_real_subprocess_nonzero_exit` | **реальный subprocess** |
| 8 | Non-zero exit | `test_pass_and_fail_classification`, `test_default_exec_fn_real_subprocess_nonzero_exit`, параметризованная матрица exit-кодов | mocked + реальный |
| 9 | Empty suite | `test_empty_suite_cannot_pass` (pytest exit 5) | mocked |
| 10 | Fully skipped suite | `test_fully_skipped_suite_cannot_pass`, `test_classify_exit_zero_gate[0 passed, 5 skipped]` | mocked |
| 11 | Minimum pass count | `test_floor_violation_detected`, `test_registry_floors_match_documented_baseline`, `test_classify_exit_zero_gate[5 passed/floor 10]` | mocked + статический |
| 12 | Collection error | `test_collection_error_via_exit_two_marker`, `test_empty_suite_cannot_pass`, `test_classify_non_zero_and_special_exit_codes[exit 2+marker]` | mocked |
| 13 | Timeout | `test_default_exec_fn_timeout_kills_hung_child` (реальный), `test_timeout_status_not_pass_and_next_suite_runs`, `test_timeout_respected_per_suite_override`, `test_classify_...[rc None → TIMEOUT]` | **реальный + mocked** |
| 14 | Real subprocess interruption | `test_real_subprocess_ctrl_c_end_to_end` (POSIX): настоящий runner + настоящий pytest + SIGINT; `test_interrupt_marks_current_interrupted_and_remaining_not_run`, `test_interrupt_still_writes_json` (оркестрационная ветка) | **реальный e2e + mocked** |
| 15 | Windows-specific process handling | `test_windows_taskkill_tree_kill_on_timeout`, `test_windows_taskkill_direct_call` (skipif не-Windows → выполняются владельцем); POSIX-аналоги: `test_posix_tree_kill_terminates_sleeper`, `test_posix_child_runs_in_own_session` | **реальный, платформенно-разделённый** |
| 16 | JSON output | `test_json_report_written_and_valid`, `test_json_report_is_stable_sorted`, `test_json_schema_v2_additive_vs_v1`, `test_default_json_out_goes_outside_repo`, `test_json_write_failure_yields_report_error_not_pass` | прямые |
| 17 | JSON write failure | `test_json_write_failure_yields_report_error_not_pass` (parent — файл → mkdir невозможен) | прямые |
| 18 | Invalid subprocess output | `test_unparseable_summary_at_exit_zero_fails_closed` (пустой stdout, мусор), `test_parse_pytest_summary_various_formats`, `test_parse_pytest_summary_last_meaningful_line_wins`, exit 0 + мусор в матрице классификации | mocked |
| 19 | Multiple sequential suites | `test_multiple_sequential_suites_order_preserved` (PASS→FAIL→PASS→TIMEOUT→PASS) | mocked |
| 20 | Failure isolation | `test_execution_continues_after_failed_suite`, `test_timeout_status_not_pass_and_next_suite_runs`, `test_no_false_pass_when_suite_not_run` | mocked |
| 21 | Deterministic output | `test_two_runs_produce_identical_normalized_json`, `test_results_order_follows_registry_order`, `test_json_report_is_stable_sorted` | прямые |
| 22 | Regression compatibility | `test_json_schema_v2_additive_vs_v1` (v1-ключи сохранены), `test_report_exit_code_precedence`, `test_git_head_detected_in_real_repo` | прямые |

## Дополнительные гарантии

* Прерывание runner'а (130): `test_interrupt_*` + e2e.
* Кеш-политика: `test_existing_cache_dirs_never_deleted`, `test_no_side_effects_in_repo_tree`.
* Root guard: `test_root_guard_rejects_wrong_cwd`, `test_root_guard_rejects_missing_markers`.
* Quoting: `test_plan_command_display_quotes_spaces_windows_style` (пробелы в путях — Windows-CRT кавычки; argv без shell).
* Отсутствие скрытых фильтров pytest: `test_pytest_base_args_have_no_hidden_skips`.

## Принципы (задание §5)

* Mock-тесты — только для внутренних ветвей оркестрации; **поведение ОС доказано реальными процессами** (7 реальных subprocess-тестов, из них 1 e2e SIGINT).
* Все subprocess-тесты локальные, короткие (sleep 60с убивается timeout 2с; e2e завершается за ~5с), детерминированные, без сети/брокера/торговых сценариев.
* Каждая категория задания покрыта отдельными тестами; замены интеграционных проверок mock'ами нет.

## Результаты исполнения (Python 3.12.16, Linux)

```
80 passed, 2 skipped in 6.75s       # self-тесты standalone
scripts_selftest: 80 passed, 2 skipped in 6.78s (в составе official regression)
```

2 skipped = `test_windows_taskkill_tree_kill_on_timeout`, `test_windows_taskkill_direct_call` — выполняются на Windows (Phase D).

## Запуск

```bat
cd C:\путь\к\Samsung-V4-CORE
py -3.11 -m pytest scripts\tests\test_run_regression.py
```
