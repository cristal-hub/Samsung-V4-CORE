# SAMSUNG V4 CORE — H7.6
# R6_IMPLEMENTATION_AUDIT_REPORT.md
# ОТЧЁТ ПОСТАВКИ R6: N5 REPLAY — ВОССТАНОВЛЕНИЕ ТРЁХ ЖУРНАЛОВ

**Task ID:** TASK R6-IMPLEMENTATION-01
**Тип задачи:** реализация этапа R6 в строго ограниченном объёме ТЗ
(R6(a) OD-NEW-3 + R6(б) recovery/replay.py + verification/h7_6_r6).
**Режим проекта:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
ONLY / NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO
AUTOMATIC EXECUTION ACTIVATION.
**Дата:** 2026-12-11 (Europe/Moscow).
**Baseline HEAD:** `3ad17ce10f968a8708849471e36c5f7bed0a2305` (ветка
main) — проверен `git rev-parse HEAD`; дерево чистое до начала работ;
commit/push/PR/merge НЕ выполнялись.
**Статус:** поставка выполнена в объёме ТЗ; R7 НЕ реализован; ветка
N-07(v) НЕ выбрана; RESUME не реализован; R6 НЕ завершает H7.6.

---

## 1. ОСНОВНЫЕ ФАКТЫ ПОСТАВКИ

| Пункт | Факт |
|---|---|
| Baseline HEAD | `3ad17ce10f968a8708849471e36c5f7bed0a2305` — совпадает с ТЗ |
| Новые production-файлы | РОВНО один: `durable_persistence/recovery/replay.py` (R6(б), N5-драйвер) |
| Изменённые защищённые файлы | РОВНО четыре (OD-NEW-3, строго добавления): `virtual_position/journal.py`, `virtual_execution/journal.py`, `audit_ledger/journal.py`, `virtual_position/manager.py` |
| Характер правок 4 файлов | ТОЛЬКО добавления: +206/+206/+194/+26 строк, 0 изменённых/удалённых существующих строк (проверено `git diff -U0`: ноль `-`-строк) |
| Новые тестовые файлы | `verification/h7_6_r6/conftest.py`, `test_restore_records.py` (26), `test_register_slot_identity.py` (7), `test_replay.py` (26), `test_structural_safety.py` (14) — РОВНО 73 теста |
| Результат R6-набора | **72 passed, 1 skipped** (skip — windows_integration, REAL_WINDOWS_ONLY; см. §10) |
| Защищённые пакеты | 116 из 120 файлов байт-идентичны baseline; изменены РОВНО 4 разрешённых; добавлен РОВНО 1 новый модуль (§8) |
| N6/N7 | Отсутствуют (структурно доказано, §6) |
| N-07(v) | Не выбран; кандидат не смешивается с границей (тест `test_partial_ack_candidate_documented_not_replayed`) |
| Дисковые мутации | Ноль (AST-тесты + runtime-тест `test_zero_disk_mutations_by_replay`) |

## 2. НОРМАТИВНАЯ ОСНОВА (прочитана целиком до реализации)

* `verification/h7_6_r7/R6_R7_ARCHITECTURE_PLAN.md` — целиком
  (§2.4 деление R6/R7; §3 контракты R2–R5; §4 архитектура R6 и поток
  R6-1..R6-9; §4.4 read-only граница; §4.5 контракт вывода; §6.1 общая
  N-07(v)-независимая часть; §7 краш/рестарт; §8 контроль сложности;
  §9 файловая карта F1/F2/F3/F5; §10.1 R6-тесты; §11 закрытые
  контракты; §12 Phase 1; §13 гейты; §14–§16).
* `verification/h7_6_r6/N07V_OWNER_DECISION_DOSSIER.md` — целиком
  (§0; §1 иерархия; §2 фактический базис; §3 Q1–Q8 — в особенности
  Q2 (граница R5), Q6 (безопаснейшее определение K; кандидат = K+1,
  никогда не двигает K), Q7 (обязанности R6/R7); §4 варианты;
  §9.4 лист решения — решение владельцем НЕ принято).
* Первоисточники: Stage 0 `RECOVERY_PROTOCOL.md` (§5–§7 — шаги 4–6),
  `RECOVERY_STATE_MACHINE.md` (§1 закрытые 10 состояний; §2.5–2.7;
  §3 таблица переходов; §4 гейты H76-C-* и коды; §5 идемпотентность),
  документ 2 `MODE_N_ACK_AND_METADATA_PROTOCOL.md` (§7 гейт N5;
  §8 краш-матрица), документ 3 (контекст), документ 5
  `H7_6_FAILURE_AND_RECOVERY_SPEC.md` (§3 Шаг 4 RECONSTRUCTION/N5;
  §10.2 честные формулировки), документ 4
  `H7_6_API_AND_DATA_CONTRACTS.md` (§0.1 правила зависимостей; §4
  C-1; §5 C-2; §6 ЗАКРЫТАЯ модель ошибок; §7 recover-интеграция),
  документ 6 `H7_6_IMPLEMENTATION_ROADMAP_R1_R9.md` (§0 правила;
  §R6 scope/STOP-GATE/acceptance/negative; таблица стоп-условий),
  документ 7 (матрица приёмки R-01…R-04), Owner Ratification
  (L-лист; реестр OD-H76-1/OD-H76-2; OD-NEW-3 ACCEPT WITH STRICT
  SCOPE — дословная запись разрешения в документе 9), план R5
  §16.2 (распределение состояний/отказов), §19.1 (Mode N-сужения).
* Код baseline изучен перед реализацией: три журнала
  (append/verify/digest), `virtual_position/manager.py`
  (_register_slot_identity:228; recover:1315), `virtual_execution/
  engine.py` (recover:2853, конструктор/PD-13:174-176,
  incomplete_fills:277), `audit_ledger/ledger.py` (recover:211;
  verify_chain:971), R5 `results.py`/`engine.py`/`segment_inventory.py`,
  R4 `segment_store.py`/`boundaries.py`/`schemas.py`/`ack_store.py`,
  glue `coordinator.py`, тестовые механизмы H7.5 (stack.py) и glue
  Stage 3 (источник РЕАЛЬНЫХ verbatim-записей).

## 3. ЧТО РЕАЛИЗОВАНО (состав поставки)

### 3.1 R6(a) — контракт C-1 restore_records (документ 4 §4; OD-NEW-3)

В КАЖДЫЙ из трёх журналов добавлен ОДИН публичный метод
`restore_records(records, *, expected_digest=None) -> None` и РОВНО
два класса исключений — материализация СУЩЕСТВУЮЩИХ позиций закрытого
словаря документ 4 §6 (строка «RestoreRefusedError /
RestoreDigestError | restore-контракт | журнальный словарь»), ранее
не существовавших в коде (см. §5.4 — нормативное обоснование).

Семантика (строго документ 4 §4; OD-H76-1):

1. восстановление ТОЛЬКО на ПУСТОЙ журнал; непустой →
   `RestoreRefusedError` (никакого слияния; повторный restore
   запрещён);
2. ВСЕ записи проверяются ДО изменения состояния (частичная инъекция
   при ошибке запрещена — тесты подтверждают пустой журнал после
   каждого отказа);
3. огибающая — РОВНО 8 полей (record_index, kind, source,
   runtime_instance_id, event_time, payload, record_sha256,
   processing_timestamp); нарушение → `RestoreRefusedError`;
4. kind/source — закрытые словари слоя (валидация identical to
   append: PJ — POSITION_JOURNAL_KINDS/JOURNAL_SOURCES; EJ —
   EXECUTION_RECORD_KINDS и РОВНО source "EXECUTION"; AJ —
   объединённый набор layer_record_kinds и РОВНО source "LEDGER");
5. record_index — строго смежный 0..n−1 (никакой перенумерации,
   никакой пересортировки);
6. record_sha256 КАЖДОЙ записи пересчитывается по формуле слоя и
   СВЕРЯЕТСЯ с исходным значением (исходное значение НЕ подменяется
   пересчитанным; verbatim) — несовпадение → `RestoreDigestError`;
   формулы: PJ — canonical_sha256(record_identity_payload), EJ —
   record_sha256_of, AJ — canonical_sha256(
   journal_record_identity_payload) с единой проекцией P-ID;
7. expected_digest — опциональная сверка с journal.digest() ПОСЛЕ
   восстановления (документ 4 §4); дополнительно восстанавливаемая
   последовательность сверяется с expected_digest ДО инъекции
   (требование ТЗ «входные записи проверяются до изменения
   состояния») — несовпадение → `RestoreDigestError`;
8. порядок записей сохраняется; processing_timestamp принимается
   verbatim (V-9=B — вне identity);
9. инъекция — `deep_freeze(jsonable_copy(...))` — те же
   immutable/deep-freeze семантики, что у append.

Классы наследуют журнальный словарь соответствующего слоя
(PositionStateError/ExecutionStateError/AuditStateError) — семантика
«отказ/дефект журнала при восстановлении, fail-closed (PD-13)»;
НИКАКИХ новых H76-кодов, enum и семантических позиций.

### 3.2 R6(a) — контракт C-2 register_slot_identity (документ 4 §5)

`virtual_position/manager.py`: добавлен публичный
`register_slot_identity(*, runtime_instance_id: str, identity:
SlotIdentity) -> None` — ЧИСТОЕ делегирование существующему приватному
`_register_slot_identity` (приватный метод не изменён ни на строку):
идентичная identity — идемпотентный no-op; отличающаяся — отказ
(PositionConfigError); никаких новых правил регистрации; никакого
обхода существующей проверки. Используется владельческой композицией
R6 для регистрации slot identities ИЗ КОНФИГУРАЦИИ ЗАПУСКА (Mode N:
metadata v1 slot identities не несёт — закрытая схема R4-A не
расширяется; план R5 §19.1 п.2).

### 3.3 R6(б) — durable_persistence/recovery/replay.py (N5-драйвер)

Один новый production-модуль; поток СТРОГО по плану §4.2
(R6-1..R6-9):

* **R6-1 предусловие**: принимается ТОЛЬКО RecoveryReport R5 класса
  «валидированная COMPLETE-граница» (boundary_validated=True,
  outcome=None, confirmed_generation=K). Отчёт RECOVERY_BLOCKED или
  отчёт без валидированной границы → replay НЕ начинается: ни один
  журнал не изменён, recover() слоёв не вызывались, возвращается
  BLOCKED-результат (RecoveryOutcome.RECOVERY_BLOCKED — закрытый enum)
  с полным инвентарём (пасс-сквозь errors R5 + собственная запись).
* **R6-2/R6-3/R6-4**: чтение ПОДТВЕРЖДЁННЫХ перечней сегментов из
  metadata(1..K) через публичную read-поверхность R4
  `read_confirmed_metadata_document` (кандидат N-07(v) поколения K+1
  НЕ читается никогда; только сегменты до границы); минимальное чтение
  содержимого сегмента (публичной read-поверхности содержимого
  сегмента в R3/R4/R5 не существует — см. докстринг модуля; гейты N4
  НЕ повторяются) → restore_records в порядке **PJ → EJ → AJ**
  (vpm.journal → execution_journal → ledger.journal); исходный порядок
  конкатенации поколений сохраняется; никакой сортировки.
* **R6-5 пост-проверки каждого журнала**: verify_continuity();
  счётчик записей == confirmed boundary last_record_index+1
  (H76-B-22-семантика); сверка прочитанного segment-якоря
  (имя+объявленный digest) с границей R5 (TOCTOU-защита;
  H76-B-33N-семантика); дайджест-сверка journal.digest() против
  НЕЗАВИСИМОГО пересчёта из сырых записей подтверждённых сегментов
  через compute_segment_digest (та же функция R4 — композиция
  digest() ИСТОЧНИКА без изменений, R-04; H76-B-11-семантика); для EJ
  — полный проход verify_record по всем записям (Stage 0 §5 п.2).
* **R6-6 машина 2.5**: engine строится владельческой фабрикой НАД
  УЖЕ восстановленным EJ (контракт PD-13/L2 [ФАКТ engine.py:174-176]:
  движок над пустым журналом стартует RECOVERED_EMPTY и его recover()
  идемпотентно no-op; движок над восстановленным непустым EJ стартует
  UNRECOVERED и recover() исполняет полный replay реестров — никакой
  приватной реинъекции); сверка execution_config_sha256 с якорем
  композиции владельца (несовпадение → BLOCKED, H76-B-19; Stage 0 §5
  п.3; Mode N: якорь из конфигурации запуска, план R5 §19.1) →
  публичный engine.recover() → проверка recovery_status ∈
  {RECOVERED, RECOVERED_EMPTY} (H76-B-26-семантика).
* **R6-7 машина 2.6**: регистрация slot identities через новый
  публичный register_slot_identity (sorted(rid) — детерминизм) →
  публичный vpm.recover() — РОВНО ОДИН глобальный вызов за запуск
  (vpm_recover_calls ∈ {0,1}; ED-30/H76-C-10) → проверка
  recovery_status (H76-B-25-семантика). Оба водяных знака
  восстанавливаются независимо слоем (R11); RESET-переходы
  реплеируются детерминировано слоем; повторный RESET не порождает
  записей (тест подтверждает: после recover() в PJ — РОВНО
  восстановленные записи + легитимные position_recovery_completed).
* **R6-8 машина 2.7**: сверка audit_config_sha256 с якорем композиции
  (H76-B-19) → публичный ledger.recover() → verify_chain() == VERIFIED
  (H76-C-7; иначе BLOCKED H76-B-23); last_audit_sha256 фиксируется в
  отчёте; run_spec_sha256 сверяется по run_identity_sha256 записей
  chain (непустой AJ; для пустого AJ — честная фиксация
  NOT_APPLICABLE_EMPTY_JOURNAL: metadata-якорь в Mode N отсутствует).
* **R6-9 результат**: внутренняя frozen-структура `ReplayResult`
  (+ `JournalReplayEvidence`): confirmed_generation (K);
  replay_validated; outcome (None | RECOVERY_BLOCKED —
  RECOVERY_COMPLETE в R6 НЕ эмитируется НИКОГДА); states_executed/
  states_pending (закрытые имена состояний); per-journal evidence
  (количество, digest, continuity, границы, segment-якорь,
  digest-recompute, перечень сегментов); engine/vpm/ledger
  recovery_status; vpm_recover_calls; slot_registrations;
  verify_chain_status; last_audit_sha256; run_spec_anchor_check;
  partial_ack_candidate_generation (задокументирован, НЕ принят);
  mode_n_degradations (честные Mode N-формулировки, §7);
  checks_not_performed (перечень обязанностей R7, §7); errors
  (ErrorEntry R5 — существующий тип: класс закрытой модели + код
  закрытого словаря + состояние машины) ; warnings.
  `RecoveryOutcome`, `RECOVERY_STATES`, `ErrorEntry` — СУЩЕСТВУЮЩИЕ
  закрытые типы results.py. **Ни одного нового публичного кода/enum/
  состояния/класса исключений** (AST-тест: единственные классы модуля —
  два frozen dataclass результата; recovery/__init__.py не расширялся —
  SHA идентичен baseline).

Отказы шагов: классифицируются детерминированно в BLOCKED-результат
(error_type = имя класса закрытой модели; h76_code по карте
RECOVERY_STATE_MACHINE §4 / план R5 §16.2: B-19 config identity,
B-25/B-26/B-23 статусы слоёв, B-33N/B-32N/B-21N потребление границы,
None — журнальный словарь restore-контракта). Исключения вне закрытой
модели НЕ глушатся — передаются как есть (прецедент run_recovery).

## 4. ПОСЛЕДОВАТЕЛЬНОСТЬ N5 И СООТВЕТСТВИЕ ПЕРВОИСТОЧНИКАМ

| Шаг плана §4.2 | Реализация | Первоисточник |
|---|---|---|
| R6-1 предусловие R5 | проверка boundary_validated/outcome/K; BLOCKED → отказ без I/O | документ 4 §7; план §4.2 R6-1 |
| R6-2 PJ | restore_records(PJ) до границы K | Stage 0 §2.5; документ 2 §7 N5 |
| R6-3 EJ | restore_records(EJ), строго исходный порядок конкатенации | Stage 0 §2.5 Correction B; документ 5 §3 Шаг 4 |
| R6-4 AJ | restore_records(AJ); AJ НЕ из EJ (L-21) | Stage 0 §2.7/§7 |
| R6-5 пост-проверки | verify_continuity; per-record record_sha256 (в restore); счётчик vs граница; segment-якорь; digest-recompute; EJ — полный verify_record | Stage 0 §5 п.2; документ 6 §R6 acceptance |
| R6-6 engine | config identity (H76-B-19) → engine.recover() → статус | Stage 0 §5 п.3; машина §2.5 |
| R6-7 VPM | register_slot_identity (C-2) → vpm.recover() РОВНО 1 раз → статус; водяные знаки независимо (R11) | Stage 0 §6; машина §2.6; ED-30; OD-H76-2 |
| R6-8 ledger | audit_config/run_spec якоря → ledger.recover() → verify_chain()==VERIFIED (H76-C-7) | Stage 0 §7; машина §2.7 |
| R6-9 результат | ReplayResult (внутренний; без RECOVERY_COMPLETE) | план §4.5; ТЗ §8 R6-9 |

## 5. КОНТРАКТЫ C-1/C-2 — ПОСТРОЧНАЯ СВЕРКА С ДОКУМЕНТОМ 4

| Пункт документа 4 §4 (C-1) | Реализация | Тест |
|---|---|---|
| непустой журнал → RestoreRefusedError (никакого слияния) | первая проверка метода | test_refusal_on_nonempty_and_repeat (PJ), …_and_dictionary (EJ), test_refusal_on_nonempty (AJ) |
| форма = 8-полевая огибающая | frozenset-проверка РОВНО 8 ключей | test_envelope_and_dictionary_refusals; test_continuity_envelope_dictionary_refused |
| record_index строго смежный 0..n−1 | проверка record_index == позиции | test_continuity_hole_duplicate_and_reorder_refused |
| record_sha256 пересчитывается и сверяется; RestoreDigestError | пересчёт по формуле слоя; исходное значение не подменяется | test_digest_mismatch_payload_substitution…; test_digest_mismatch_record_sha256_field |
| expected_digest — сверка journal.digest() после восстановления | пост-инъекционная сверка + pre-injection сверка входа | test_expected_digest_pre_injection_and_post_restore |
| deep-freeze | deep_freeze(jsonable_copy(...)) как в append | test_restore_deep_freeze_and_immutability |
| processing_timestamp verbatim (V-9=B) | поле проходит verbatim, вне identity | test_processing_timestamp_verbatim_outside_identity |
| порядок сохраняется; verbatim | инъекция в порядке подачи; поля байт-идентичны | test_restore_real_records_verbatim_order_and_count; test_restore_real_chain_verbatim_and_digest |
| повторный restore запрещён | второй вызов → RestoreRefusedError | те же refusal-тесты |
| РОВНО три класса журналов; никаких иных правок защищённых пакетов | git diff -U0: 0 удалённых строк; SHA 116/120 идентичны | §8 настоящего отчёта |

| Пункт документа 4 §5 (C-2) | Реализация | Тест |
|---|---|---|
| публичная регистрация по identity | register_slot_identity(*, runtime_instance_id, identity) | test_first_registration_enables_operations |
| отказ на дубликат с РАЗНЫМ identity | делегирование _register_slot_identity (PositionConfigError) | test_conflicting_identity_refused |
| идемпотентен на идентичный | no-op при as_dict()-равенстве | test_identical_identity_is_idempotent |
| приватный метод сохраняется как есть | 0 изменённых строк (git diff) | test_delegation_private_method_unchanged |
| никакого обхода проверки | валидация identical to private | test_no_bypass_of_existing_validation |
| SlotIdentity = {definition_sha256, profile_hash} | без изменений модели | test_owner_composition_registers_from_launch_configuration |

## 6. READ-ONLY / ОТСУТСТВИЕ N6/N7 / СТРУКТУРНЫЕ ГРАНИЦЫ

* **Read-only**: replay.py — только чтение (AST-тесты: все open() в
  режиме 'rb'; запрещённые вызовы remove/rename/replace/truncate/
  mkdir/init_storage/durable_write_once/write_segment/write_metadata/
  commit_ack отсутствуют; запрещённые импорты сети/процессов/glue
  отсутствуют) + runtime-тест `test_zero_disk_mutations_by_replay`
  (tree_snapshot байт-идентичен до/после; прецедент G57/G58/G59 R5).
* **Отсутствие N6/N7**: AST-контроль отсутствия вызовов deliver/
  reconcile/open_recovery_session/checkpoint; отсутствие токенов
  H76-C-5a/5b/5c/next_generation; RecoverySession/flush_after_recovery
  встречаются ТОЛЬКО в честных декларациях checks_not_performed.
  ReplayResult.states_pending == ("CROSS_LAYER_VERIFICATION",
  "RECOVERY_COMPLETE") на любом исходе.
* **Отсутствие ложного RECOVERY_COMPLETE**: outcome == None (зелёный
  путь) или RECOVERY_BLOCKED; RECOVERY_COMPLETE не эмитируется
  никогда (тест test_no_false_recovery_complete; enum закрыт —
  структурный тест).
* **Broker/live/сеть/секреты**: tokenize-скан NAME-идентификаторов
  replay.py — запрещённые идентификаторы отсутствуют.
* **Публичная поверхность**: пакеты recovery не расширялись
  (__all__ идентичен baseline); RecoveryOutcome закрыт ровно двумя
  значениями; RECOVERY_STATES не расширялись; новые классы исключений
  в replay.py отсутствуют.
* **Slot identities**: только из конфигурации запуска владельца
  (тест: без регистрации rid функциональное продолжение честно
  блокировано PositionInputError — OD-H76-2; никаких выводов identity
  из данных).

## 7. MODE N — ЧЕСТНЫЕ ФОРМУЛИРОВКИ (зашиты в ReplayResult)

`ReplayResult.mode_n_degradations` (всегда заполнен):
H76-C-8 НЕПРИМЕНИМ (нет metadata-ссылок на снимки в закрытой схеме
R4-A); H76-C-9 НЕПРИМЕНИМ (нет resume-якорей); H76-C-11 исполняется
ПО ЯКОРЯМ КОМПОЗИЦИИ владельца (execution/audit/run_spec из
конфигурации запуска); verify_digest(journal-якорь из
confirmed_boundary) НЕ ИСПОЛНЯЕТСЯ — закрытая схема ack/metadata v1
не несёт journal-digest якорей (вместо неё: per-record record_sha256 +
digest-recompute из сырых записей + segment-якорь границы); PI-2 НЕ
заявляется доказанным (L-1); slot identities — из конфигурации
запуска, не из metadata.

`ReplayResult.checks_not_performed` (обязанности R7): N6 двусторонняя
якорная сверка EJ↔PJ (таблицы Stage 0 §8.1/§8.2); RESET-классификация
§9; H76-C-6 deliver → RECONCILED; RecoverySession (E1–E6, K2a,
ED-29/30/31); H76-C-10 сводный; N7 финальная приёмка §11 п.1–9;
отчёт {K, next=K+1} и flush_after_recovery; RESUME-гейт.

Кандидат N-07(v): при наличии фиксируется в warnings и
partial_ack_candidate_generation как ЗАДОКУМЕНТИРОВАННЫЙ, НЕ принятый;
K не двигается; сегменты за границей не читаются (тест с окном W-β на
ack-000003: K=2, кандидат G=3, восстановлены ровно записи границы).

## 8. SHA-256 АУДИТ ЗАЩИЩЁННЫХ ПАКЕТОВ

Метод: SHA-256 каждого файла `durable_persistence/**`,
`virtual_execution/**`, `virtual_position/**`, `audit_ledger/**`,
`execution_audit_glue/**` до/после (120 файлов до; 121 после —
добавлен replay.py).

**Изменены РОВНО 4 разрешённых файла (OD-NEW-3):**

| Файл | SHA-256 до | SHA-256 после |
|---|---|---|
| `audit_ledger/journal.py` | `d7ecc8be052473326cae5f989ad503efdbc0fe26daa060cff6384398a09b1159` | `7d31d5e5f51bed7e1a9b60a0afe21826fcc20d1f50434b6981b5fdcad6f6eb0c` |
| `virtual_execution/journal.py` | `bda06360c22cf9bfc64201fa245849de0c2aba0725a381fee3009660a6d2e6e9` | `accefea2de56dbf1a2b95e0098dc8af21845314ba569b142752e60af6e67574d` |
| `virtual_position/journal.py` | `e9b74dcaf46d33ab79e9aecde0e28bf3b375bcacc8ddc96deebf490e60baf9fe` | `74056ef93ab3c337ccd04f43ea37752dc93362b6d5f003b6cf6202783ba5928b` |
| `virtual_position/manager.py` | `2008fc1233a7bcf259eaee90f917042b200d3b0fa75500278bfea332da62cb37` | `89c526761b9330d894911f822821b414cb5cb5960ea48de10997e3f1086fd1f3` |

**Новый файл:** `durable_persistence/recovery/replay.py` —
SHA-256 `91563c896a480dd9111adcb87bfc78285a8e53088469e4e8a2af93e8553d2e29`.

**Остальные 116 файлов защищённых пакетов — SHA-256 байт-идентичны
baseline** (включая durable_persistence/{platform,storage,flush}/**,
recovery/__init__.py и все прочие модули recovery R5,
execution_audit_glue/**, model/errors/dictionaries/identity слоёв).

**Построчный diff (git diff -U0):**

| Файл | Добавлено строк | Изменено/удалено строк | Позиция вставки |
|---|---|---|---|
| `audit_ledger/journal.py` | +206 | **0** | один hunk после chain_anchor (метод restore_records + 2 класса) |
| `virtual_execution/journal.py` | +206 | **0** | один hunk после rebuild_payload |
| `virtual_position/journal.py` | +194 | **0** | один hunk после rebuild_payload |
| `virtual_position/manager.py` | +26 | **0** | один hunk сразу после _register_slot_identity |

Доказательство «только новые методы/классы»: ноль `-`-строк в diff;
существующие строки байт-идентичны baseline; __all__ всех файлов не
менялись; конструкторы/модели/словари/identity/hashing/append/recover
не изменялись; приватный _register_slot_identity не изменён.

## 9. РЕЗУЛЬТАТЫ ТЕСТОВ

### 9.1 Основной набор R6 (нормативная команда ТЗ §14)

```
python -m pytest verification/h7_6_r6 -q
→ 72 passed, 1 skipped (73 collected)
```

| Файл | Тестов | Покрытие |
|---|---|---|
| test_restore_records.py | 26 | C-1: три журнала на РЕАЛЬНЫХ записях; пустой/непустой; refusal; digest-mismatch (payload/поле sha/перестановка); continuity (дыра/дубль/порядок); отсутствие частичной инъекции; verbatim; deep-freeze; record_index; повторный restore; expected_digest (до/после); closed словари kind/source; hierarchy ошибок |
| test_register_slot_identity.py | 7 | C-2: первая регистрация; идемпотентность; конфликт; делегирование/неизменность приватного метода; отсутствие обхода; владельческая композиция; recovery-путь |
| test_replay.py | 26 | N5: зелёный полный путь; порядок PJ→EJ→AJ и engine→vpm→ledger (инструментация публичных методов); EJ исходный порядок + verbatim + recovery_ack; независимые водяные знаки (R11); K1-окно (incomplete_fills==1); RESET replay без новых записей; детерминизм повторного replay; crash/restart с нуля; ноль дисковых мутаций; K=0 RECOVERED_EMPTY; кандидат N-07(v) задокументирован/не реставрирован; R5 BLOCKED → отказ без I/O; не-валидированный отчёт; отсутствующий сегмент (до R5 и TOCTOU); подмена сегмента (TOCTOU, B-33N); подмена payload через самосогласованную цепочку → R5 зелёный → N5 RestoreDigestError (R-01/R-03); нарушение порядка EJ → N5; дубликат/дыра → R5 BLOCKED (B-14/22) → replay отказывается; config identity mismatch ×3 (H76-B-19); отсутствие ложного RECOVERY_COMPLETE; контракты вызова (ValueError); незарегистрированный slot — честная блокировка продолжения |
| test_structural_safety.py | 14 | AST/tokenize: нет запрещённых вызовов/импортов/идентификаторов; open() только 'rb'; нет новых классов исключений; recovery/__all__ не расширен; RecoveryOutcome закрыт; RECOVERY_STATES закрыты; нет N6/N7-логики; честные Mode N-деградации закреплены; поверхность журналов/VPM РОВНО C-1/C-2; restore-ошибки — материализация закрытого словаря; windows_integration (skip на POSIX) |

### 9.2 Контрольный прогон замороженных наборов R2–R5

По правилам этапа (документ 6 §0; план §10.5) полная регрессия не
является условием поставки; прогон выполнен КОНТРОЛЬНО (защищённые
файлы менялись — ратифицированное исключение OD-NEW-3). Сравнение с
baseline на той же платформе (git stash → baseline-дерево):

| Набор | Baseline | После R6 | Дельта |
|---|---|---|---|
| R2 | 108 passed, 9 skipped | 108 passed, 9 skipped | **без изменений** |
| R3 | 2 failed, 257 passed, 11 skipped | 2 failed, 257 passed, 11 skipped | **без изменений** (те же 2 отказа существуют на baseline-дереве — pre-existing, не вызваны R6; см. §11) |
| R4 | 218 passed, 5 skipped | 218 passed, 5 skipped | **без изменений** |
| R5 | 128 passed, 7 skipped | 127 passed, **1 failed**, 7 skipped | РОВНО один новый отказ: G63 (см. §11.1 — ожидаемое следствие ратифицированного scope R6) |

Единственное изменение замороженных наборов: R5
`test_G63_structural_ast_audit_read_only` — «assert len(sources) ==
10 (РОВНО 10 модулей плана §16.3)» → «assert 11 == 10». Причина:
замороженный R5-тест фиксирует ЧИСЛО МОДУЛЕЙ recovery/ на момент
этапа R5; поставка R6 обязана добавить
`durable_persistence/recovery/replay.py` ИМЕННО в этот каталог
(документ 6 §R6(б); план §3.3/§9 F3; ТЗ §4.2). Устранение отказа без
нарушения ТЗ невозможно (перенос файла запрещён; правка замороженного
теста запрещена ТЗ §12). Классификация: ожидаемое, нормативно
обоснованное следствие ратифицированного scope R6; требует признания
владельцем при аудите поставки (не «поломка» R5-функциональности: все
128 функциональных проверок R5 зелёные; отказывает только счётчик
файлов).

Замечание: R5 G62 (запрет layer-импортов в recovery/) остаётся
зелёным: replay.py НЕ импортирует пакеты слоёв — классификация
отказов слоёв выполняется по именам классов закрытого словаря
(прецедент ErrorEntry.error_type) + PersistenceError-база R2.

## 10. ПЛАТФОРМА И ЧЕСТНОСТЬ ПРОГОНА

* **Платформа исполнения:** Linux (docker-песочница), Python
  3.12.16, pytest 9.0.2. Нормативная команда ТЗ исполнена в форме
  `python -m pytest verification/h7_6_r6 -q`.
* **Windows-only тесты НЕ исполнялись.** Единственный тест с маркером
  `windows_integration` (`test_structural_safety.py::
  TestWindowsIntegration::test_real_windows_isolation_contract`)
  SKIP-нут с явной причиной:
  `REAL_WINDOWS_ONLY: тест исполняется только на Windows
  (os.name == 'nt'); Linux-прогон не является Windows-приёмкой`.
* **ЗАЯВЛЕНИЕ О ЧЕСТНОСТИ: Linux-прогон НЕ является Windows-приёмкой.
  Windows-acceptance (реальные NTFS/kernel32-пути, лексический
  контракт StorageRoot volume_root == "C:\\" внутри tmp_path,
  fault-injection на реальном API) — отдельная приёмка владельцем
  (маркер windows_integration; прецедент R2–R5).** Тест изолированной
  стратегии harness (изоляция tmp_path, fail-closed
  H76_TMP_VOLUME_NOT_C) наследует принятый прецедент
  H76-TEST-HARNESS-CORRECTION-01 (единые тела функций с conftest
  R3/R4/R5 через importlib-переиспользование R5).
* Ни один тест не пропущен «ради зелёного отчёта»: 73 collected,
  72 passed, 1 skipped (единственный skip — REAL_WINDOWS_ONLY).

## 11. КЛАССИФИКАЦИЯ ОСТАЮЩИХСЯ ОТКАЗОВ / ОСОБЕННОСТЕЙ

### 11.1 R5 G63 — ожидаемое следствие scope R6 (не дефект поставки)

`verification/h7_6_r5/test_failclosed_readonly.py::
test_G63_structural_ast_audit_read_only` — assert 11 == 10 (число
.py-модулей recovery/). См. §9.2. Не устраняется в рамках ТЗ
(замороженные наборы R2–R5 и mandated путь replay.py). 116/120
защищённых файлов, все функциональные проверки R5 и все структурные
запреты G62/G57/G58/G59 — зелёные.

### 11.2 R3 — 2 отказа существуют на baseline (pre-existing; не R6)

`test_no_future_stage_directories_created` и
`test_no_trading_or_broker_imports` падают на ЧИСТОМ baseline-дереве
(проверено git stash: 2 failed, 257 passed на baseline; идентичный
результат после R6). Причины — межэтапная эволюция (каталог recovery/
появился в R5; импорты audit_ledger в flush/segment_store.py появились
в R4) против замороженных structural-допущений R3-этапа. R6 не
добавляет ни одного нового нарушения в R3-сканеры (replay.py не
импортирует слои и не создаёт каталогов). Вне scope настоящей задачи.

### 11.3 Особенность материализации restore-ошибок (не отклонение)

Классы RestoreRefusedError/RestoreDigestError не существовали в коде
на baseline, при этом входят в ЗАКРЫТЫЙ словарь документ 4 §6
(строка «RestoreRefusedError / RestoreDigestError | restore-контракт |
журнальный словарь») и прямо требуются утверждённым контрактом C-1
(документ 4 §4: «непустой → RestoreRefusedError», «несовпадение →
RestoreDigestError») и acceptance документ 6 §R6. План R6/R7 §11.2
фиксирует: «новые публичные коды НЕ требуются — закрытый словарь
документ 4 §6 УЖЕ СОДЕРЖИТ RestoreRefusedError/RestoreDigestError».
Реализация материализует РОВНО эти две ратифицированные позиции как
классы слоя (по паре на журнал, наследующие журнальный словарь слоя);
ни одного нового H76-кода/семантики; __all__ не расширялись; включено
в построчный аудит §8. Это исполнение утверждённого контракта, а не
расширение закрытого словаря.

### 11.4 Контракт композиции движка (уточнение поставки)

run_replay принимает владельческую ФАБРИКУ движка
`engine_factory(execution_journal) → ExecutionEngine` (а не готовый
объект движка над пустым журналом). Основание — [ФАКТ
virtual_execution/engine.py:174-176]: движок, созданный над ПУСТЫМ
журналом, стартует в RECOVERED_EMPTY, и его recover() идемпотентно
no-op (engine.py:2873-2877); движок над НЕПУСТЫМ (восстановленным)
журналом стартует UNRECOVERED и recover() исполняет полный replay —
принятый механизм L2-реинжекции H7.5 (прецедент
virtual_execution/tests/test_recovery.py::_reinject_engine). Строить
движок до restore и мутировать его приватно — запрещено (документ 4
§7); строить после restore — единственная легальная последовательность
Stage 0 §5 («в СОЗДАННЫЕ пустыми объекты ЖУРНАЛОВ … затем публичный
engine.recover()»). vpm/ledger передаются готовыми пустыми объектами
(их recover() реплеируют после restore без раннего выхода).
Альтернатива «готовый движок + restore в его журнал» дала бы
ложный RECOVERED_EMPTY при непустом EJ — нарушением PD-13.

## 12. ПОДТВЕРЖДЕНИЯ SCOPE

1. **R7 не реализован**: crosslayer.py не существует; N6/N7-гейты,
   RESET-матрица, deliver, RecoverySession — отсутствуют (структурные
   тесты + перечисление в checks_not_performed).
2. **ACK-протокол не изменён**: flush/** SHA идентичны.
3. **Ветка N-07(v) не выбрана**: A/B/C1/C2 остались открытыми;
   веточной логики/полей нет; кандидат обрабатывается как
   задокументированный (досье §3 Q2/Q6).
4. **R2/R3/R4 не изменялись** (SHA идентичны); существующие наборы
   R2–R5 не изменялись (не тронуты; единственная дельта — счётчик
   модулей в R5 G63, §11.1).
5. **Дисковых мутаций нет**: ни одного write-пути в replay.py;
   runtime-тест байт-идентичности дерева.
6. **Стратегия/торговая логика/пороги/фильтры не изменялись**
   (защищённые пакеты H7.3–H7.5 — только ратифицированные добавления).
7. **No live/broker/activation**: структурно (токен/AST) и по
   составу импортов.
8. **RESUME не реализован** (в checks_not_performed; S-03/L-18).
9. **commit/push/PR/merge не выполнялись.**

## 13. ИЗВЕСТНЫЕ ОГРАНИЧЕНИЯ И ОТКРЫТЫЕ ВОПРОСЫ ДЛЯ ВЛАДЕЛЬЦА

1. **R5 G63** (§11.1): при аудите поставки владелец признаёт
   ожидаемое изменение счётчика модулей recovery/ (10 → 11) как
   следствие ратифицированного scope R6. Возможный будущий шаг (вне
   этой задачи): владельческая ратификация обновления замороженного
   счётчика в R5-наборе или его параметризация.
2. **R3 pre-existing отказы** (§11.2): вне scope R6; существуют на
   baseline; подлежат отдельной владельческой классификации.
3. **Windows-приёмка**: единственный windows_integration-тест и
   полный N5 на реальных NTFS-путях — приёмка владельцем на Windows
   (Python 3.11): `python -m pytest verification/h7_6_r6 -q` и
   `python -m pytest verification/h7_6_r6 -q -m windows_integration`.
4. **RecoverySession/incomplete_fills**: R6 восстанавливает движок и
   ЧЕСТНО фиксирует незавершённые fill'ы (K1-тест); их разбор —
   RecoverySession R7 (E1–E6, K2a) — сознательно не реализован.
5. **verify_digest(journal-якорь)**: в Mode N v1 не исполним (нет
   journal-digest якорей в закрытых схемах); исполнены эквивалентные
   по силе проверки (per-record sha + digest-recompute + segment-якорь
   границы); при будущем расширении закрытых схем владельцем — гейт
   дополняется без изменения контрактов.
6. **run_spec-якорь при пустом AJ**: не сверяем с историей (пустая
   история не несёт run_identity); фиксируется честно; при непустом AJ
   сверяется по run_identity_sha256 записей chain.

## 14. ТОЧНЫЙ ПЕРЕЧЕНЬ ОТКЛОНЕНИЙ ОТ ТЗ

Отклонений от мандата ТЗ НЕТ. Зафиксированные ОСОБЕННОСТИ исполнения
(в пределах ратифицированного scope, с нормативным обоснованием):

1. Материализация двух классов закрытого словаря документ 4 §6 в
   каждом journal.py (§11.3) — исполнение утверждённого контракта C-1.
2. Контракт run_replay: engine_factory вместо готового объекта
   движка (§11.4) — следствие PD-13/L2-механики движка ( иначе —
   ложный RECOVERED_EMPTY).
3. Классификация layer-отказов по именам закрытого словаря без
   импорта классов слоёв (сохранение зелёного статуса замороженного
   R5 G62; соответствие ErrorEntry.error_type-паттерну R5).
4. Ожидаемый отказ замороженного R5 G63 (§11.1) — единственная
   дельта замороженных наборов; устранение вне компетенции R6.

## 15. СОСТАВ ПОСТАВКИ (ZIP)

Архив распаковывается непосредственно в корень репозитория; содержит
ТОЛЬКО изменённые/новые файлы (структура от корня):

```
durable_persistence/recovery/replay.py          (новый, R6(б))
virtual_execution/journal.py                    (+restore_records, +2 класса)
virtual_position/journal.py                     (+restore_records, +2 класса)
virtual_position/manager.py                     (+register_slot_identity)
audit_ledger/journal.py                         (+restore_records, +2 класса)
verification/h7_6_r6/conftest.py                (новый)
verification/h7_6_r6/test_restore_records.py    (новый, 26 тестов)
verification/h7_6_r6/test_register_slot_identity.py (новый, 7 тестов)
verification/h7_6_r6/test_replay.py             (новый, 26 тестов)
verification/h7_6_r6/test_structural_safety.py  (новый, 14 тестов)
verification/h7_6_r6/R6_IMPLEMENTATION_AUDIT_REPORT.md (новый, отчёт)
```

Никаких wrapper-папок, __pycache__, .pyc, временных файлов.

---

*Конец отчёта. Следующий этап — R7 (отдельная задача; в этой поставке
НЕ реализован).*
