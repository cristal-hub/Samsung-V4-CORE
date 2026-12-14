# HE-P16 — STAGE F0 TEST MATRIX
# Полная тестовая матрица для будущего Stage F (сценарии, а не список названий)

**Контекст:** HEAD `0c838fdea5b931438c37a8ce10ba681a8a1d13f2`. Существующее покрытие — 3612 passed + 36 skipped (22 набора, воспроизведено лично, см. PREFLIGHT_REPORT §4.6). Матрица определяет НОВЫЕ тесты Stage F и сопоставляет их с уже существующими.

**Обозначения слоёв:** UNIT — изолированный модуль; CONTRACT — контракт между принятыми пакетами; INTEGRATION — реальная композиция (RuntimeState/композиция); REGRESSION — полный per-package прогон; ADVERSARIAL — намеренно некорректные входы/порядки.

**Пути тестов** (`proposed path`) — предложения, финализируются allowlist'ом этапа. Существующие тесты указаны как `файл::тест` (проверены существованием при аудите).

---

## Раздел A. Существующее покрытие, на которое опирается Stage F (не дублировать, только ссылаться)

| Сценарий | Уже покрыто (примеры) |
|---|---|
| Хронологический replay детерминирован | `historical_engine/tests/test_event_driver_determinism.py::test_two_runs_identical_stream_and_count`, `::test_two_runs_order_identical`; `runtime_orchestration/tests/test_i_determinism.py::…(bitwise rerun :84)` |
| Дубликат accepted event (runtime) | `runtime_orchestration/tests/test_f_event_loop.py` сценарий 52 (:258) |
| Sequence gap (runtime) | `test_f_event_loop.py` сценарий 53 (:284) |
| Out-of-order / инверсия времени | `test_k_ordering_ambiguity.py` сценарий 75 (:161); H.3 `instance.py:453-471` |
| Equal timestamps tie-break | `test_k_ordering_ambiguity.py` сценарий 77 (:284); `test_he2_a_figi_tiebreaker.py::test_equal_time_sorted_by_figi_against_instrument_id` |
| Fail-closed delivery | `test_he2_a_fail_closed_delivery.py` (12 тестов, :114-346); `test_event_driver_safety.py::test_sink_exception_fails_closed_no_retry` |
| Lookahead на уровне окна/TC-2 | `exit_contracts/tests/test_historical_context.py::test_hc_future_event_rejected`, `::test_hc_lookahead_error_category_and_semantics`; `test_historical_context_provider.py::test_prov_hc_no_lookahead_invariant` (:440), `::test_prov_hc_future_records_never_included` (:431) |
| Stage D provenance/adversarial | `exit_glue/tests/test_historical_context_wiring.py` (:219-871: eligibility/ordering/no-lookahead/duplication + контракт-симуляции отчёта) |
| Носитель: idempotency/identity/certification | `exit_contracts/tests/test_bar_progression.py` (84; группы A-G) |
| TC-3 lifecycle | `exit_contracts/tests/test_state_document.py` (37; S-13…S-16, c01_b1…b6) |
| H.3 snapshot/restore strict | H.3 `tests/test_d_state.py`; Stage E `test_s22/s23` (реальный RuntimeState round-trip) |
| VPM recovery/reset | `virtual_position/tests/test_group_f3_reset_recovery.py`, `test_group_h3_recovery_identity.py` |
| Execution disabled | `historical_engine/tests/test_he3_virtual_integration.py::test_he3_t06_execution_disabled_semantics` (:549) |
| Audit determinism | `audit_ledger/tests/test_group_h_determinism.py`; `execution_audit_glue/tests/test_glue_stage3_delivery.py` |

---

## Раздел B. Новые тесты F1 — Event certification + carrier integration (по сертифицированной ленте через RuntimeState)

| ID | Сценарий | Входное состояние | Последовательность событий | Ожидаемый результат | Ожидаемая ошибка/typed refusal | Контракт | Слой | Proposed path |
|---|---|---|---|---|---|---|---|---|
| T-01 | Нормальная сертификация chronology | initial носитель (build_initial с полной identity) | 5 × CertifiedAcceptedEvent(BAR_CLOSED, accepted, seq 1..5, одна identity) | progression_count 5; last_bar_* = событие 5; persist-форма deep-frozen | — | carriers/bar_progression.py advance | UNIT | `…/test_carrier_integration.py::t01_chronology` |
| T-02 | Сертификация отражает ленту DeliveryReport | прогон HE-2→H.3 на фиксированном датасете | for each record of `DeliveryReport.events` (BAR_CLOSED, DELIVERED) → certify → advance | лента сертификации побитово == records отчёта (event_id/seq/instrument/epoch/OHLCV-время) | расхождение любого поля → отказ с равенством | Parity категория 1 | INTEGRATION | `…/test_carrier_integration.py::t02_certified_stream_equals_report` |
| T-03 | Duplicate accepted event (точный повтор) | носитель после события N | повтор последнего события | идемпотентный no-op; тот же документ; count не растёт | — | FR-4 | UNIT | `test_bar_progression.py` (существует) + link-тест |
| T-04 | Conflicting duplicate | носитель после N | событие с event_id=N, sequence≠N | отказ | StateDocumentInvalidError | каузальность | UNIT | существует (`test_c01_c_*`) |
| T-05 | Missing event (gap) | носитель после seq=3 | событие seq=7 (4-6 отсутствуют) | принято; count +1 (gaps разрешены) | — | OD-3-нейтральность; HE-P15 §6.8.4 | UNIT | существует (`test_s21_*`) |
| T-06 | Out-of-order | носитель после seq=7 | событие seq=5 (другой event_id) | отказ, документ не изменён | InvalidError (out-of-order) | каузальный порядок | UNIT | существует |
| T-07 | Wrong instrument / wrong epoch / wrong run identity | носитель identity A | событие с одним чужим полем identity (×4 параметризации) | отказ | StateDocumentIdentityError | полная identity-привязка | UNIT | существует (`test_c01_a_*`) |
| T-08 | Uncertified / malformed certification | носитель | dict/None/str вместо CertifiedAcceptedEvent; rejected-статус; non-BAR_CLOSED | отказ | InvalidError | caller certification граница | UNIT | существует (`test_c01_b_*`) |
| T-09 | Persist в RuntimeState.blocks + restore | реальный `RuntimeState` | build → persist → `with_committed_event` циклы → snapshot envelope → rebuild → restore с полным expected_* | payload/state_sha256 побитово равны; count сохранён без пересчёта | tamper → StateIntegrityError | OD-10; TC-3; H.3 storage | INTEGRATION | существует частично (`test_s23_*`); F1 добавляет многособытийный вариант |
| T-10 | Restore после interrupted replay | носитель v2 после k событий | снапшот/восстановление → продолжение ленты | продолжение корректно; повтор последнего — no-op | — | Parity категория 10 | INTEGRATION | `…/test_carrier_integration.py::t10_restore_continue` |
| T-11 | Repeated replay идемпотентен | завершённый прогон | повторное воспроизведение ленты на восстановленном носителе | каждый шаг — no-op; итоговый документ идентичен | — | FR-4/replay | INTEGRATION | `…::t11_replay_idempotent` |
| T-12 | Не-барные события не двигают прогрессию | носитель | certified MARKET_DATA_UPDATE / RESET_REQUESTED-эпоха | отказ advance (event_type ≠ BAR_CLOSED); после явного with_reset — новая эпоха носителя отказывает старым событиям | InvalidError / IdentityError | §6.8.4; stream_epoch | UNIT/INTEGRATION | существует (`test_c01_b_*`, `test_s23_*` reset) |

## Раздел C. Новые тесты F2 — Composition call sites (N-1-точка; требуют F0-OD-A и allowlist)

| ID | Сценарий | Входное состояние | Последовательность | Ожидаемый результат | Ожидаемая ошибка/refusal | Контракт | Слой | Proposed path |
|---|---|---|---|---|---|---|---|---|
| T-13 | N-1-якорь конверта | композиция с wiring; VPM с позицией | событие N: provision ДО блоков | context.position_state_sha256 == hash committed N-1 view; якорь (epoch, state_version_N-1) | — | OD-2b; Parity 5 | INTEGRATION | `…/test_composition_exit_wiring.py::t13_n_minus_1_anchor` |
| T-14 | Stale PositionContext | подменённый committed state (state_version+1) до provision | provision | INVALID-исход, конверт не доставлен | WIRING_CONTEXT_RECEPTION_FAILED / INVALID | exact anchor equality | ADVERSARIAL | `…::t14_stale_anchor_refused` |
| T-15 | Mismatched anchor (чужая identity) | событие чужого run/instrument/epoch | provision | typed отказ ДО провайдера | RUN_IDENTITY/INSTRUMENT/STREAM_EPOCH_MISMATCH | G-3 | ADVERSARIAL | существует на уровне wiring; F2 — интеграционный повтор |
| T-16 | Двойной provisioning на событии | — | provision × 2 на N | второй вызов — fresh конверт, идентичный первому (провайдер без кэша, P-11); никакого двойного эффекта | — | детерминизм | INTEGRATION | `…::t16_double_provision_deterministic` |
| T-17 | Провижининг на FLAT/OPEN/MISSING/INVALID | VPM в каждом из 4 состояний | provision | 4 различимых статуса; MISSING/INVALID без конверта и с reason; никакой конвертации между статусами | — | OD-2b §3.1(6) | CONTRACT | `…::t17_position_states_distinguishable` |
| T-18 | BlockExecutionContext v1 нетронут | интеграционный прогон | сверка поверхности | блок-контекст 5-полевой, byte-identical; конверт идёт отдельным каналом | любое поле v1 → отказ теста | G-1 | CONTRACT/REGRESSION | `…::t18_bec_v1_untouched` |

## Раздел D. Новые тесты F3 — Parity harness, restore/restart, adversarial (пост-фактум)

| ID | Сценарий | Входное состояние | Последовательность | Ожидаемый результат | Ожидаемая ошибка/refusal | Контракт | Слой | Proposed path |
|---|---|---|---|---|---|---|---|---|
| T-19 | Normal chronological replay (полный) | фиксированный dataset | полный прогон → парсинг DeliveryReport + journals | parity-отчёт: категории 1-4, 6, 8(а), 9, 10 = PASS | любое расхождение → FAIL с точным полем | Parity §8 | INTEGRATION | `verification/he_p16_stage_f3/tests/test_parity_full.py::t19` |
| T-20 | Corrupted StateDocument | блок-состояние с битым payload | load | typed refusal, частичное восстановление запрещено | StateDocumentInvalidError / VersionError / IdentityError | OD-10 | ADVERSARIAL | существует (TC-3); F3 повторяет на H.3-тропе |
| T-21 | Unknown schema/version | документ v0/v1/v3 | load | отказ без миграции | VersionError | OD-10 | ADVERSARIAL | существует (`test_s22_*`) |
| T-22 | Restart/restore parity (H.3+VPM+carrier) | прогон до события k → снапшоты всех слоёв | restore → продолжение до конца | лента/водяные знаки/ledger digest == непрерывному прогону | расхождение → FAIL | Parity 10 | INTEGRATION | `…::t22_restart_parity` |
| T-23 | Interrupted replay (crash между событиями) | прогон с остановом на k | повтор с нуля | побитово идентичный результат (детерминизм) | — | Parity 2/8/10 | INTEGRATION | `…::t23_interrupted_replay` |
| T-24 | No-lookahead adversarial: событие будущего в ленте сертификации | лента с событием seq > bound | provisioning/provider | окно строго `< bound`; lookahead-отказ | HistoricalContextLookaheadError | TC-2/Stage D | ADVERSARIAL | существует на контракте; F3 — end-to-end вариант |
| T-25 | Same timestamp / different event identity | два события с одинаковым event_time | прогон | tie-break FIGI/M(h) детерминирован; оба приняты в порядке tie-break | — | HE-2-A; T-1 merge | ADVERSARIAL | существует (`test_k_*`); F3 повторяет в parity-отчёте |
| T-26 | Event acceptance failure propagation | runtime отвергает событие (гэп) | прогон | STOPPED_RUNTIME_REJECTION; wiring на таком отчёте отказывает provenance-конвейер | typed refusal источника | Stage D :311-370 | ADVERSARIAL | существует (`test_he2_a_fail_closed_*` + wiring-симуляции); F3 сквозной |
| T-27 | Provider failure | BarWindowSource → SourceReadError | provisioning | MISSING/INVALID без конверта; NO retries | SOURCE_UNAVAILABLE/… | ED-8 | ADVERSARIAL | существует (`test_prov_*`); F3 — через wiring |
| T-28 | Typed refusal propagation до audit | любой отказ wiring/provision | прогон | refusal фиксируется в provenance/ledger; не превращается в bool/0/None-подмену | — | Parity 9 | CONTRACT | `…::t28_refusal_in_provenance` |
| T-29 | Audit provenance consistency | завершённый прогон | сверка provenance wiring ↔ лента отчёта ↔ layer journals | идентичные event_id/seq/identity; без wall-clock | расхождение → FAIL | Parity 9 | INTEGRATION | `…::t29_provenance_consistency` |
| T-30 | Deterministic replay (полный, побитовый) | — | два прогона | идентичные DeliveryReport + journals + parity-отчёты | — | Parity 2/8 | REGRESSION | `…::t30_bitwise_two_runs` |

---

## Раздел E. Разделение по слоям (итог)

* **UNIT**: T-01, T-03…T-08, T-12 (часть), T-20, T-21 — в основном уже существуют (84 теста носителя + 37 TC-3); F1 добавляет только обвязку.
* **CONTRACT**: T-17, T-18, T-28 — контракты между принятыми пакетами без запуска всей композиции.
* **INTEGRATION**: T-02, T-09…T-11, T-13…T-16, T-19, T-22, T-23, T-29, T-30 — реальные RuntimeState/композиция/VPM.
* **REGRESSION**: полный per-package прогон (22 набора ≥ 3612+36) после каждого этапа + T-30 в CI-последовательности.
* **ADVERSARIAL**: T-14, T-15, T-24, T-26, T-27 (+ существующие adversarial A-J Stage D).

## Раздел F. Правила матрицы

1. Каждый тест обязан фиксировать: входное состояние, ленту событий, ожидаемый результат, ожидаемую ошибку (typed) и проверяемый контракт — свободных «смоук»-тестов нет.
2. Ни один новый тест не ослабляет существующий; изменения существующих тестов запрещены (кроме явного owner-allowlist, как Stage E Correction 01 §6.7).
3. Каждый тест детерминирован: без wall-clock, случайности, сети, брокера.
4. AST-тесты обязательны для каждого нового модуля (прецедент `test_stage_e_ast_*`, `test_import_boundaries.py`).
5. Провал любого typed-refusal теста = stop gate этапа.
