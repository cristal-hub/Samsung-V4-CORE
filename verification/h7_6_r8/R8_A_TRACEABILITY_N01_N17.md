# SAMSUNG V4 CORE — H7.6 — R8-A
# R8_A_TRACEABILITY_N01_N17.md
# ТАБЛИЦА ТРАССИРУЕМОСТИ МАТРИЦЫ КРАШ-ОКОН N-01…N-17 К СЦЕНАРИЯМ
# PROCESS-KILL R8-A

**Режим проекта:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
ONLY / NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO
AUTOMATIC EXECUTION ACTIVATION.

**Статус N-07(v):** решение владельцем НЕ принято; варианты A/B/C1/C2
НЕ выбраны (досье §9.4); ни одна ветка не реализована; кандидат
частичного ACK остаётся задокументированным объектом, подтверждённая
граница K не двигается.

**Нормативная таблица:** MODE_N_ACK_AND_METADATA_PROTOCOL.md §8
(документ 2); кодировка исходов —
`durable_persistence/recovery/tail_classification.py` (_CASE_TABLE,
дословно документ 2 §8). Никаких новых N-кодов не вводится.

**Метод чтения таблицы.** Колонка «process-kill?» отвечает на вопрос,
может ли состояние окна быть получено НАСТОЯЩИМ принудительным
завершением процесса в контрольных точках R8-A. Состояния, требующие
внешней порчи, удаления или потери байтов/домена, через process-kill
НЕ воспроизводятся (process-kill сохраняет OS-кэш и не удаляет
артефакты) — для них указан существующий R5/R6/R7-тест, подтверждающий
покрытие. Фактические исходы сняты прогоном
`verification/h7_6_r8` (каждая точка × 3 повтора; 78 kill-сценариев).

Recovery API: **R5** = `durable_persistence.recovery.run_recovery`
(гейты N0–N4, read-only); **полный протокол** = run_recovery →
`run_replay` (R6, N5) → `run_crosslayer` (R7, N6+N7, RecoverySession
КАК ЕСТЬ). BLOCKED — терминальное состояние машины восстановления:
R6/R7 по контракту не исполняются.

| N-код | Сценарий (документ 2 §8) | Может быть получен process-kill? | Контрольная точка R8-A | Recovery API | Ожидаемый исход | Фактический исход | Повторов | PASS/FAIL |
|---|---|---|---|---|---|---|---|---|
| N-01 | до начала записи артефактов G (чистая граница K) | Да — как применимое окно: после полного ACK окна N-01/N-08/N-16 локально неразличимы (L-9); отдельная точка «до начала записи» совпадает по состоянию диска с чистой границей и классифицируется вместе | `phase_5b_ack_commit_after_commit_ack`; `ack.after_write_file`; `ack.after_flush_file_buffers`; `ack.after_close_handle` | полный протокол | COMPLETE на G (совместно с N-08/N-16) | RECOVERY_COMPLETE, confirmed=2, next=3 | 12 (4 точки × 3) | PASS |
| N-02 | после PJ-сегмента, до EJ | Да | `phase_1_pj_after_write_segment`; `pj_segment.after_create_file_w` / `.after_write_file` / `.after_flush_file_buffers` / `.after_close_handle` | R5 | H76-B-31N → RECOVERY_BLOCKED; K=1 не двигается | RECOVERY_BLOCKED, H76-B-31N, cases N-02+N-15, K'=1 | 15 (5 точек × 3) | PASS |
| N-03 | после EJ-сегмента, до AJ | Да | `phase_2_ej_after_write_segment`; `ej_segment.*` (4 шага) | R5 | H76-B-31N → BLOCKED | RECOVERY_BLOCKED, H76-B-31N, cases N-03+N-15, K'=1 | 15 | PASS |
| N-04 | после AJ-сегмента, до METADATA | Да | `phase_3_aj_after_write_segment`; `aj_segment.*` (4 шага); (состав хвоста N-04 также во всех metadata-точках) | R5 | H76-B-31N → BLOCKED | RECOVERY_BLOCKED, H76-B-31N, cases N-04(+N-05/N-06/N-07/N-09)+N-15, K'=1 | 15 (AJ-точки × 3; состав также в 15 metadata-точках) | PASS |
| N-05 | во время записи metadata (W-β: имя создано, содержимое неполно) | Да — точка `metadata.after_create_file_w` (имя создано CreateFileW, содержимое отсутствует) | `metadata.after_create_file_w` | R5 | H76-B-31N → BLOCKED (частичный/пустой metadata не верифицируется) | RECOVERY_BLOCKED, H76-B-31N, cases N-04+N-05+N-15, K'=1 | 3 | PASS |
| N-06 | после METADATA, до ACK-записи | Да | `phase_4_metadata_after_write_metadata`; `phase_5a_verify0_after_verify`; `metadata.after_write_file` / `.after_flush_file_buffers` / `.after_close_handle` | R5 | H76-B-31N → BLOCKED (metadata НЕ подтверждение) | RECOVERY_BLOCKED, H76-B-31N, cases N-04+N-06+N-07(а)+N-09+N-15, K'=1 | 15 (5 точек × 3) | PASS |
| N-07 | во время записи ACK (W-β ACK): (а) ack отсутствует / (б) частичный-невалидный / (в) полный валидный без `\n` | (а) Да — как применимое окно в точках полного metadata без ack (неразличимо с N-06/N-09); (б) Да — `ack.after_create_file_w` (пустой ack-файл, зонд частичной формы отказывает); (в) НЕТ — не воспроизводится process-kill (один WriteFile полного payload включая `\n`; частичная форма требует torn write при потере питания — U2, R8-B) | (а) metadata-точки после записи; (б) `ack.after_create_file_w`; (в) — см. существующие тесты | (а)/(б) R5; (в) R5+R6/R7 | (а) H76-B-31N → BLOCKED; (б) H76-B-33N → BLOCKED; (в) только полный каскад N2–N6, кандидат НЕ двигает K | (а) BLOCKED B-31N, N-07 applicable, K'=1; (б) BLOCKED B-33N, case N-07, K'=None (гейт N2 не завершён — честно); (в) не воспроизводился | (а) 15; (б) 3; (в) 0 | PASS |
| N-08 | после ACK_COMMIT, до следующего цикла | Да | `phase_5b_ack_commit_after_commit_ack`; `ack.after_write_file` / `.after_flush_file_buffers` / `.after_close_handle` | полный протокол | RECOVERY_COMPLETE на G; next=G+1 | RECOVERY_COMPLETE, confirmed=2, next=3, subsequent_flush_permitted=True | 12 | PASS |
| N-09 | ACK-файл отсутствует (G), прочее на месте (= N-06) | Да — как применимое окно вместе с N-06 (L-9) | те же точки, что N-06 | R5 | H76-B-31N → BLOCKED | RECOVERY_BLOCKED, H76-B-31N, N-09 applicable, K'=1 | 15 | PASS |
| N-10 | ACK-файл существует, повреждён | НЕТ — process-kill не портит байты: после CreateFileW ACK пуст (→ N-07(б)), после WriteFile — полный валидный (→ N-08); повреждение содержимого — внешняя подмена/потеря байтов | — (см. существующие тесты) | R5 (существующий) | H76-B-33N → BLOCKED | не воспроизводился process-kill | 0 | PASS (покрытие существующим тестом) |
| N-11 | разрыв ACK-цепочки (нет ack j, j<K) | НЕТ — имена детерминированы, write-once; удаление подтверждённого артефакта после kill запрещено (ТЗ §3/§4.3) | — | R5 (существующий) | H76-B-33N → BLOCKED | не воспроизводился | 0 | PASS (покрытие существующим тестом) |
| N-12 | ветвление ACK (два файла G) | НЕТ — структурно невозможно (CREATE_NEW, write-once); конфликт имён — внешнее вмешательство (L-14) | — | R5 (существующий) | H76-B-33N → BLOCKED | не воспроизводился | 0 | PASS (покрытие существующим тестом) |
| N-13 | ACK указывает на отсутствующую metadata | НЕТ — удаление подтверждённого объекта после kill запрещено | — | R5 (существующий) | H76-B-32N → BLOCKED | не воспроизводился | 0 | PASS (покрытие существующим тестом) |
| N-14 | metadata существует, digest не совпадает | НЕТ через process-kill (process-kill не меняет содержимое); воспроизводится ТОЛЬКО внешней подменой — выполнен ОТДЕЛЬНЫЙ негативный тест R8-A (ТЗ §7) подменой подтверждённого metadata-000001.json до recovery | негативный тест `test_external_tamper_of_confirmed_metadata_after_kill_is_blocked` (подмена, НЕ kill) | R5 | H76-B-33N → BLOCKED; никакого тихого восстановления | BLOCKED, H76-B-33N, case N-14; подменённые байты не изменены recovery; COMPLETE отсутствует | 1 | PASS |
| N-15 | сегменты G без ACK (хвост) | Да — применимо ко всем точкам хвоста с сегментами | все tail-точки (phase_1/2/3, `pj_segment.*`, `ej_segment.*`, `aj_segment.*`, metadata-точки) | R5 | H76-B-31N → BLOCKED | RECOVERY_BLOCKED, H76-B-31N, N-15 applicable во всех tail-исходах, K'=1 | 45 tail-точек × 3 | PASS |
| N-16 | предыдущий ACK есть, следующий отсутствует, НЕТ артефактов сверх — чистая граница | Да — как применимое окно вместе с N-01/N-08 | те же точки, что N-01/N-08 | полный протокол | RECOVERY_COMPLETE на K | RECOVERY_COMPLETE, confirmed=2, next=3 | 12 | PASS |
| N-17 | повреждение/потеря единственного домена целиком | НЕТ — process-kill не удаляет домен; потеря/пустота неотличима от нового хранилища (L-11) | — | R5 (существующий) | H76-B-37N / H76-B-34N → BLOCKED | не воспроизводился | 0 | PASS (покрытие существующим тестом) |

## Существующие тесты, подтверждающие покрытие вне process-kill

Не изменялись (защищённая область):

| N-код / подслучай | Существующий тест | Что подтверждает |
|---|---|---|
| N-01 / N-08 / N-16 (чистые границы) | `verification/h7_6_r5/test_tail_classification.py::test_F_N01_clean_boundary_before_next_cycle`, `::test_F_N08_full_cycle_confirmed`, `::test_F_N16_clean_boundary_after_last_ack` | R5-классификация чистых границ |
| N-07(в) — кандидат частичного ACK (тело без финального `\n`) | `verification/h7_6_r5/test_ack_chain.py::test_C24_partial_ack_only_final_newline_lost`, `::test_C28_n07_cascade_passed_but_no_recovery_complete`; `verification/h7_6_r5/test_correction_r5a.py::test_CA1_candidate_G_not_confirmed_boundary`, `::test_CA3_candidate_cascade_failure_still_blocked`; `verification/h7_6_r7/test_crosslayer.py::test_candidate_not_becomes_k_not_restored_no_branch_terminal` | частичная форма признаётся ТОЛЬКО зондом строгого парсера R4-A; кандидат НЕ двигает K; RECOVERY_COMPLETE от одного кандидата не эмитируется; полный протокол не принимает кандидата; никакая ветка N-07(v) не реализована |
| N-07(б)-класс (невалидный ack) | `test_ack_chain.py::test_C25_partial_ack_body_byte_changed_b33n`, `::test_C26_partial_ack_embedded_newline_b33n`, `::test_C27_partial_ack_duplicate_keys_and_nan_b33n` | отказ зонда → H76-B-33N → BLOCKED |
| N-10 | `test_tail_classification.py::test_F_N10_damaged_ack_b33n`; `test_ack_chain.py::test_C23_non_canonical_bytes_b33n`, `::test_C22_ack_schema_extra_field_b33n`, `::test_C20_wrong_prev_ack_sha256_b33n` | повреждённый ACK → H76-B-33N → BLOCKED |
| N-11 | `test_tail_classification.py::test_F_N11_chain_gap_b33n`; `test_ack_chain.py::test_C18_missing_intermediate_ack_gap_b33n` | разрыв серии → H76-B-33N → BLOCKED |
| N-12 | `test_tail_classification.py::test_F_N12_branching_write_once_conflict`; `test_ack_chain.py::test_C19_branching_prevented_by_write_once` | ветвление/конфликт write-once → H76-B-33N |
| N-13 | `test_tail_classification.py::test_F_N13_missing_metadata_b32n`; `verification/h7_6_r5/test_metadata_bind.py::test_D30_missing_metadata_b32n` | ACK без metadata → H76-B-32N → BLOCKED |
| N-14 | `test_tail_classification.py::test_F_N14_metadata_digest_mismatch_b33n`; `test_metadata_bind.py::test_D31_wrong_bind_hash_b33n`; **плюс негативный тест R8-A** (внешняя подмена подтверждённого metadata до recovery → BLOCKED) | digest-несовпадение → H76-B-33N → BLOCKED |
| N-17 | `test_tail_classification.py::test_F_N17_domain_and_empty_semantics`; `verification/h7_6_r5/test_startup_discovery.py` | недоступный/пустой домен → H76-B-37N / H76-B-34N → BLOCKED; L-11 |
| read-only инвариант recovery (все N) | `verification/h7_6_r5/test_failclosed_readonly.py::test_G58_storage_hash_identical_before_after`, `::test_G59_no_new_files_or_directories`, `::test_G55_no_blocked_to_complete_transition`, `::test_G56_no_recovery_complete_in_r5` | recovery не изменяет хранилище; BLOCKED→COMPLETE нет; ложного COMPLETE нет |

## Сводка

* Воспроизведено настоящим process-kill (26 точек × 3 повтора = 78
  kill-сценариев): окна N-01/N-08/N-16 (полный ACK), N-02, N-03, N-04,
  N-05, N-06, N-07(а), N-07(б), N-09, N-15.
* Воспроизведено внешней подменой по ТЗ §7 (отдельный негативный тест,
  не process-kill): N-14.
* НЕ воспроизводится средствами R8-A (нормативно требует внешней
  порчи/удаления/потери или структурно невозможно): N-07(в), N-10,
  N-11, N-12, N-13, N-17 — покрытие подтверждено существующими
  R5/R6/R7-тестами (не изменялись).
* Ложных подтверждений поколения: 0. «Тихих» искажений истории: 0.
  Автоматического исправления/удаления: 0.
