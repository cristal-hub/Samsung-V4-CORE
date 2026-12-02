# SAMSUNG V4 — STAGE H.7.0 / H.7.0.1
# TEST RESULTS — DECISION STREAM READER

**Дата прогона:** 2026-12-02 — ФАКТИЧЕСКИЙ ПРОГОН H.7.0.1 (повтор
всей матрицы после целевых коррекций; результаты предыдущего запуска
H.7.0 не переносились). Прогон выполнен на дереве с
`decision_stream/reader.py` после добавления привязки replay-источника
и с новым тестовым файлом `test_h_replay_source_binding.py`.
**Среда:** Python 3.12.16, Linux (pytest, только stdlib-зависимости
поставки; движки собираются принятой fixture-фабрикой H.6).
**Команда:** `python -m pytest decision_stream/tests -q --no-header`
(из корня репозитория Samsung-V4-CORE).

## 1. Итог матрицы H.7.0 (+H.7.0.1)

```
decision_stream/tests — 62 passed (0.97s)
```

| Группа | Файл | Тестов | Содержание |
| --- | --- | --- | --- |
| A — INLINE и типизация | test_a_inline_typing.py | 11 | DC-1…DC-4 типизация, разрешение identity, порядок источника (T-1), cadence audit-only, SESSION-границы, отказ несовместимого конверта |
| B — Journal replay | test_b_journal_replay.py | 8 | все 4 вида записей, эквивалентность INLINE/JOURNAL, повторный replay без дублирования, курсоры, replay_instance, source_digest |
| C — Идемпотентность | test_c_idempotency.py | 8 | повтор decision_sha256/RESET/Suspension, повторное чтение диапазона, переключение режимов INLINE↔JOURNAL, история переживает RESET |
| D — RESET и изоляция | test_d_reset_isolation.py | 6 | очистка состояния только целевого экземпляра, append-only история, новая эпоха + защита старой эпохи, соседние экземпляры не затронуты, снятие приостановки только RESET'ом |
| E — Ошибки | test_e_errors.py | 10 | неизвестный rid, неоднозначная привязка, RunSpec-привязка, повреждённая запись, неизвестный kind, недопустимый reason_code, DECISION_ERROR без приостановки (V-12=A), семантика DecisionStateError, fail-closed без маскирования StateError, InputError без приостановки |
| F — Воспроизводимость | test_f_reproducibility.py | 4 | идентичные записи/digest повторного replay, processing_timestamp вне identity (V-9=B), event_time verbatim, запрет системного времени (AST) |
| G — AST и безопасность | test_g_ast_security.py | 8 | нет сетевых/брокерских импортов, нет файлового I/O, нет lifecycle-вызовов, нет приватных обращений к H.5/H.6, нет обратных импортов, только stdlib+принятые пакеты, нет LIVE/FORCE_TRADE/sandbox, состав пакета и ограничители |
| **H — Изоляция replay-источника (H.7.0.1)** | test_h_replay_source_binding.py | **7** | привязка replay к ОБЪЕКТУ DecisionJournal: подмена журналом той же длины (H-1) и более длинным (H-2) отклоняется; подмена через replay_instance (H-3); переключение replay_instance→replay одного источника разрешено (H-4); рост того же append-only журнала обрабатывается (H-5); при отказе курсоры/реестры/журнал Reader'а не меняются (H-6); привязка переживает RESET экземпляра (H-7) |

## 2. Фактический листинг прогона H.7.0.1

`python -m pytest decision_stream/tests -v --no-header`:

```
decision_stream/tests/test_a_inline_typing.py::test_A1_dc1_decision_event_typing PASSED
decision_stream/tests/test_a_inline_typing.py::test_A2_reset_notice_typing PASSED
decision_stream/tests/test_a_inline_typing.py::test_A3_suspension_notice_decide_raised PASSED
decision_stream/tests/test_a_inline_typing.py::test_A4_suspension_notice_state_flag PASSED
decision_stream/tests/test_a_inline_typing.py::test_A5_delivery_failure_notice_typing PASSED
decision_stream/tests/test_a_inline_typing.py::test_A5b_no_instance_for_key_nullable_rid PASSED
decision_stream/tests/test_a_inline_typing.py::test_A6_identity_resolution_for_service_records PASSED
decision_stream/tests/test_a_inline_typing.py::test_A7_source_order_preserved PASSED
decision_stream/tests/test_a_inline_typing.py::test_A8_cadence_audit_only PASSED
decision_stream/tests/test_a_inline_typing.py::test_A9_session_boundary_is_decision_event PASSED
decision_stream/tests/test_a_inline_typing.py::test_A10_dc1_rejects_inconsistent_envelope PASSED
decision_stream/tests/test_b_journal_replay.py::test_B1_all_four_record_kinds_read PASSED
decision_stream/tests/test_b_journal_replay.py::test_B2_inline_and_journal_equivalence PASSED
decision_stream/tests/test_b_journal_replay.py::test_B3_repeated_replay_no_duplicates PASSED
decision_stream/tests/test_b_journal_replay.py::test_B4_cursor_incremental_replay PASSED
decision_stream/tests/test_b_journal_replay.py::test_B5_replay_instance_and_visibility PASSED
decision_stream/tests/test_b_journal_replay.py::test_B6_source_digest_public_api PASSED
decision_stream/tests/test_b_journal_replay.py::test_B7_replay_after_reset_no_reemission PASSED
decision_stream/tests/test_b_journal_replay.py::test_B8_unknown_instance_record_fails_closed PASSED
decision_stream/tests/test_c_idempotency.py::test_C1_duplicate_decision_sha256_rejected PASSED
decision_stream/tests/test_c_idempotency.py::test_C2_duplicate_reset_rejected PASSED
decision_stream/tests/test_c_idempotency.py::test_C3_repeated_suspension_notice_no_duplicate PASSED
decision_stream/tests/test_c_idempotency.py::test_C4_repeated_range_replay PASSED
decision_stream/tests/test_c_idempotency.py::test_C5_mode_switch_inline_to_journal PASSED
decision_stream/tests/test_c_idempotency.py::test_C6_mode_switch_journal_to_inline_strict PASSED
decision_stream/tests/test_c_idempotency.py::test_C7_history_survives_reset_on_replay PASSED
decision_stream/tests/test_c_idempotency.py::test_C8_registry_cleared_by_reset_allows_new_decisions PASSED
decision_stream/tests/test_d_reset_isolation.py::test_D1_reset_clears_only_target_instance_state PASSED
decision_stream/tests/test_d_reset_isolation.py::test_D2_append_only_history_survives_reset PASSED
decision_stream/tests/test_d_reset_isolation.py::test_D3_new_reader_epoch_and_stale_epoch_protection PASSED
decision_stream/tests/test_d_reset_isolation.py::test_D4_neighbours_unaffected_by_reset PASSED
decision_stream/tests/test_d_reset_isolation.py::test_D5_suspension_isolation_and_reset_release PASSED
decision_stream/tests/test_d_reset_isolation.py::test_D6_reader_reset_does_not_touch_history_or_neighbours PASSED
decision_stream/tests/test_e_errors.py::test_E1_unknown_runtime_instance_id_inline PASSED
decision_stream/tests/test_e_errors.py::test_E2_ambiguous_binding_rejected PASSED
decision_stream/tests/test_e_errors.py::test_E2b_run_spec_binding_rejects_service_records PASSED
decision_stream/tests/test_e_errors.py::test_E3_corrupted_record_fails_closed PASSED
decision_stream/tests/test_e_errors.py::test_E3b_unknown_record_kind_fails_closed PASSED
decision_stream/tests/test_e_errors.py::test_E4_invalid_reason_code_rejected PASSED
decision_stream/tests/test_e_errors.py::test_E5_decision_error_no_automatic_suspension PASSED
decision_stream/tests/test_e_errors.py::test_E6_decision_state_error_semantics_preserved PASSED
decision_stream/tests/test_e_errors.py::test_E7_fail_closed_state_error_not_masked PASSED
decision_stream/tests/test_e_errors.py::test_E8_input_error_does_not_suspend PASSED
decision_stream/tests/test_f_reproducibility.py::test_F1_repeated_replay_identical_records_and_digest PASSED
decision_stream/tests/test_f_reproducibility.py::test_F2_processing_timestamp_not_in_identity PASSED
decision_stream/tests/test_f_reproducibility.py::test_F3_event_time_preserved_from_source_event PASSED
decision_stream/tests/test_f_reproducibility.py::test_F4_no_system_time_in_computational_paths PASSED
decision_stream/tests/test_g_ast_security.py::test_G1_no_network_or_broker_imports PASSED
decision_stream/tests/test_g_ast_security.py::test_G2_no_file_io_or_external_operations PASSED
decision_stream/tests/test_g_ast_security.py::test_G3_no_lifecycle_calls PASSED
decision_stream/tests/test_g_ast_security.py::test_G4_no_private_access_to_accepted_components PASSED
decision_stream/tests/test_g_ast_security.py::test_G5_no_reverse_imports_from_accepted_packages PASSED
decision_stream/tests/test_g_ast_security.py::test_G6_no_third_party_dependencies PASSED
decision_stream/tests/test_g_ast_security.py::test_G7_no_live_sandbox_forcetrade_markers PASSED
decision_stream/tests/test_g_ast_security.py::test_G8_package_composition_and_header_guards PASSED
decision_stream/tests/test_h_replay_source_binding.py::test_H1_replay_rejects_other_journal_same_length PASSED
decision_stream/tests/test_h_replay_source_binding.py::test_H2_replay_rejects_other_journal_longer PASSED
decision_stream/tests/test_h_replay_source_binding.py::test_H3_replay_instance_source_substitution_rejected PASSED
decision_stream/tests/test_h_replay_source_binding.py::test_H4_replay_instance_then_replay_same_object_allowed PASSED
decision_stream/tests/test_h_replay_source_binding.py::test_H5_same_journal_growth_continues PASSED
decision_stream/tests/test_h_replay_source_binding.py::test_H6_rejection_leaves_cursors_and_journal_untouched PASSED
decision_stream/tests/test_h_replay_source_binding.py::test_H7_reset_does_not_clear_source_binding PASSED

62 passed in 0.97s
```

## 3. Регрессионные прогоны H.7.0.1 (эталонные показатели сохранены)

Все прогоны — ФАКТИЧЕСКИЕ, выполнены ПОСЛЕ коррекций H.7.0.1 в
`decision_stream/` (не перенос результатов предыдущего запуска).

| Сьют | Команда | Эталон | Факт (прогон H.7.0.1) | Статус |
| --- | --- | --- | --- | --- |
| H.6 Decision Engine | `python -m pytest decision_engine/tests -q --no-header` | 180 passed | **180 passed (12.01s)** | OK |
| H.2 Integrated | `python -m pytest Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests -q --no-header` | 159 passed, 1 skipped | **159 passed, 1 skipped (0.95s)** | OK |
| H.3 Strategy Runtime | `python -m pytest Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests -q --no-header` | 150 passed | **150 passed (1.62s)** | OK |
| H.5 Runtime Orchestration | `python -m pytest runtime_orchestration/tests -q --no-header` | 85 passed | **85 passed (0.97s)** | OK |

Расхождений от эталона нет; регрессия пройдена ПОСЛЕ добавления всех
коррекций и тестов H.7.0.1 — тесты H.7.0/H.7.0.1 не влияют на принятые
сьюты (пакет `decision_stream` не импортируется принятыми компонентами
— G-5 повторно подтверждён прогоном H.7.0.1).

## 4. AST-проверки (группа G — фактические результаты прогона H.7.0.1)

Объект скана: 6 пакетных модулей `__init__.py, errors.py, events.py,
journal.py, notices.py, reader.py` (исполнительный код поставки).

* G-1 сетевые/брокерские импорты (socket/ssl/urllib/http/asyncio/…):
  **нарушений 0**;
* G-2 файловый I/O и внешние операции (os/pathlib/shutil/subprocess/
  open()/eval/exec/…): **нарушений 0**;
* G-3 lifecycle-вызовы (reinitialize/activate/deactivate/dispose):
  **нарушений 0**;
* G-4 приватные обращения к H.5/H.6 (attr `_…` вне self, кроме
  встроенных `__init__/__setattr__/__name__/__class__/__dict__`):
  **нарушений 0** (фактические dunder-использования: `super().__init__`,
  `object.__setattr__`, `type(exc).__name__` — встроенные); привязка
  replay-источника (H.7.0.1) сравнением ссылок `is` приватных полей
  H.6 не читает;
* G-5 обратные импорты decision_stream из decision_engine/
  runtime_orchestration/H.2/H.3: **нарушений 0**;
* G-6 сторонние зависимости: все корни импортов ∈ stdlib ∪ {принятые
  пакеты базы}: **нарушений 0** (фактические: `__future__, re,
  dataclasses, typing` + `validators.*`, `decision_engine.*`,
  `runtime_orchestration.*`, `strategy_runtime.events`);
* G-7 маркеры LIVE / sandbox execution / FORCE_TRADE / place_order /
  submit_order / broker в функциональных литералах: **нарушений 0**;
* G-8 состав пакета и ограничители NOT_TRADING_LOGIC/READ_ONLY/
  RESEARCH_ONLY/NOT_A_PROFITABLE_STRATEGY во всех модулях,
  `__all__` экспортирует DC-1…DC-4, Reader, журнал, ошибки: **OK**.

Импорты пакетных модулей (факт): `__future__`, `re`, `dataclasses`,
`typing`; `validators.canonical`, `validators.immutability`;
`decision_engine.decision_engine/.decision_journal/.decision_model/.errors`;
`runtime_orchestration.dispatcher/.run_registry`;
`strategy_runtime.events`.

## 5. Дополнительный smoke-контроль сквозного сценария (H.7.0.1)

Сквозной smoke-сценарий H.7.0 повторён на скорректированном коде;
выход идентичен принятому H.7.0 (те же решения, те же digest) +
новое поведение привязки источника:

```
decide1: DecisionResult ENTRY_CANDIDATE
items: ['DecisionEvent']  DC-1 source: INLINE
dedup ok: повтор уже выданного решения decision_sha256=… → ReaderStateError
reader suspended: True → RESET → ResetNotice(trigger=event, epoch_after=2) → suspended: False
cadence → audit-only: journal kinds ['cadence_not_selected'], поток пуст
delivery failure → DeliveryFailureNotice(H3_REJECTED, rid=…)
replay: [('DecisionEvent','JOURNAL'), ('ResetNotice',None)]; повторный replay: ()
reader journal digest: f874b8cd2e87…, records: 2
— H.7.0.1: подмена источника другим объектом DecisionJournal той же
длины и с тем же содержимым → ReaderInputError «источник replay не
совпадает с привязанным объектом DecisionJournal…»;
после отказа: global_cursor без изменений (2), журнал Reader'а без
изменений (records: 2); тот же исходный журнал продолжает
обрабатываться; reader_state_snapshot()['replay_source_bound'] = True
OK
```

Все обязательные тесты — реальные исполняемые тесты на принятой
fixture-фабрике H.6 (никаких заглушек). Обязательные тесты
H.7.0.1 §2 (1–6) покрыты группой H (H-1…H-6); дополнительно H-7 —
привязка источника переживает RESET отдельного экземпляра
(требование ТЗ H.7.0.1 §1 «не очищать привязку при RESET»).
