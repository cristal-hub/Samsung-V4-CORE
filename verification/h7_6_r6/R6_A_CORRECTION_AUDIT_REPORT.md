# SAMSUNG V4 CORE — H7.6
# R6_A_CORRECTION_AUDIT_REPORT.md
# ОТЧЁТ ПОСТАВКИ R6-A: ТОЧЕЧНАЯ КОРРЕКЦИЯ R6 — ПОВТОРНАЯ ПРОВЕРКА
# СЕГМЕНТОВ + ДОСТОВЕРНОСТЬ STATES_EXECUTED

**Task ID:** TASK R6-A — TARGETED CORRECTION
**Тип задачи:** точечная коррекция реализации R6 (повторная проверка
каждого восстановленного сегмента относительно подтверждённых данных
R5/R4; достоверность отчёта о фактически выполненных состояниях).
**Режим проекта:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
ONLY / NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO
AUTOMATIC EXECUTION ACTIVATION.
**Дата:** 2026-12-11 (Europe/Moscow).
**Baseline HEAD:** `357dacd68d8492daf1327343457984e9417839f9` (ветка
main) — проверен `git rev-parse HEAD` на чистой рабочей копии; дерево
чистое до начала работ; commit/push/PR/merge НЕ выполнялись.
**Базовая поставка:** R6 N5 REPLAY (принята владельцем; её HEAD и есть
`357dacd`).
**Статус:** обе коррекции выполнены в объёме ТЗ; это НЕ новая
реализация R6; архитектура/контракты R2–R5 не менялись; R6 не
расширялась до R7; ветка N-07(v) не выбрана; RESUME не реализован.

---

## 1. ОСНОВНЫЕ ФАКТЫ ПОСТАВКИ

| Пункт | Факт |
|---|---|
| Baseline HEAD | `357dacd68d8492daf1327343457984e9417839f9` — совпадает с ТЗ |
| Изменённые production-файлы | РОВНО один — `durable_persistence/recovery/replay.py` (R6-owned; разрешён ТЗ §5) |
| Характер правок replay.py | +430 / −71 строк; новые приватные функции проверки; правки ветвей отказов и моментов фиксации состояний; публичная поверхность (`__all__ = ["run_replay"]`), классы `ReplayResult`/`JournalReplayEvidence`, закрытые перечни состояний/кодов/ошибок — БЕЗ изменений |
| Новые тестовые файлы | РОВНО один — `verification/h7_6_r6/test_r6a_corrections.py` (656 строк; 14 тестов: 7 Correction A + 7 Correction B) |
| Существующие тесты R6 | НЕ изменены (conftest.py, test_replay.py, test_restore_records.py, test_register_slot_identity.py, test_structural_safety.py — SHA совпадают, §8) |
| Результат набора R6 | **86 passed, 1 skipped** (72 прежних + 14 новых; skip — windows_integration REAL_WINDOWS_ONLY на Linux) |
| Регрессия R2 | 108 passed, 9 skipped — без отказов |
| Регрессия R3 | 257 passed, 2 failed, 11 skipped — оба отказа ПРЕДСУЩЕСТВУЮТ на baseline `357dacd` (доказано чистым прогоном baseline, §7.3) |
| Регрессия R4 | 218 passed, 5 skipped — без отказов |
| Регрессия R5 | 127 passed, 1 failed, 7 skipped — отказ ПРЕДСУЩЕСТВУЕТ на baseline (G63-счётчик модулей recovery: 11 после принятой поставки R6; §7.4) |
| Защищённые файлы | 578 файлов защищённых областей: все байт-идентичны baseline, КРОМЕ единственного разрешённого `replay.py` (§8) |
| Дисковые мутации R6 | Ноль (только чтение; тесты tree_snapshot до/после; AST-тесты R6 не расширяемы — пройдены) |
| N7/R7 | Отсутствуют (структурный тест `test_no_n6_n7_logic_in_replay` пройден на изменённом модуле) |
| STOP-условия §10 | Ни одно не triggered (§12) |

## 2. ОБЯЗАТЕЛЬНЫЙ КОНТЕКСТ (прочитан целиком до изменений)

* `verification/h7_6_r7/R6_R7_ARCHITECTURE_PLAN.md` — §4 (поток
  R6-1..R6-9, read-only граница §4.4, контракт вывода §4.5), §8.3 п.1
  («не дублировать N0–N4»), §10.1 (тесты R6);
* `verification/h7_6_r6/N07V_OWNER_DECISION_DOSSIER.md` — §0, §2.8,
  §3 Q2 (точная граница R5), Q6 (безопаснейшее определение K: парсинг
  никогда не двигает K; авторитетные границы = confirmed_boundary
  ack(K) + metadata(K)), Q7 (обязанности R6/R7), §9.4 (лист решения —
  решение владельцем НЕ принято);
* `durable_persistence/recovery/replay.py` (базовая поставка R6) —
  целиком;
* `durable_persistence/recovery/segment_inventory.py` — гейт N4 R5,
  чек-лист `_verify_listed_segment` (эталон повторной проверки);
* `durable_persistence/recovery/results.py` (закрытые типы),
  `metadata_bind.py` (гейт N3), `ack_chain.py`/`engine.py`/`report.py`
  (формат RecoveryReport: `per_journal_boundaries`, `confirmed_
  generation`, `partial_ack_candidate`);
* существующие тесты `verification/h7_6_r6/` — целиком (conftest,
  4 тестовых модуля, структурные тесты);
* канонические поверхности, ПЕРЕИСПОЛЬЗОВАННЫЕ без изменений:
  `parse_canonical_bytes`/`canonical_bytes` (R4-A serialization),
  `validate_segment_schema`/`validate_ack_schema`/`validate_metadata_
  schema` (R4-A schemas), `compute_segment_digest`/`SEGMENT_FIELDS`/
  `GENESIS` (R4 segment_store), `validate_record_envelope` (R4
  journal_sources), `verify_document_stamp`/`stamp_document`
  (H2 persistence), `canonical_sha256` (H2 canonical),
  `read_confirmed_metadata_document`/`ensure_component_directory`/
  `ack_name`/`parse_segment_name` (R4 boundaries);
* Stage 0 `RECOVERY_STATE_MACHINE.md` §2.5/§2.6/§2.7 (момент
  «Успешный переход» каждого состояния — основание Correction B).

## 3. CORRECTION A — ПОВТОРНАЯ ПРОВЕРКА КАЖДОГО СЕГМЕНТА

### 3.1 Проблема (подтверждена на baseline)

Базовая `_restore_one_journal()` сверяла с R5-границей ТОЛЬКО
последний сегмент журнала (пару «имя + заявленный digest»), а
`journal.digest()` сверялся с пересчётом ИЗ ТЕХ ЖЕ прочитанных записей
(обе стороны производны от одного содержимого). Изменение содержимого
ПЕРВОГО или ПРОМЕЖУТОЧНОГО сегмента между R5 и R6 (даже
самосогласованное: records + огибающая + segment_digest + штамп H2)
проходило бы: записи попадали в restore, in-memory digest совпадал с
пересчётом из тех же (подменённых) записей, а последний сегмент
оставался неизменным. Требование ТЗ §2.1–2.2 подтверждено и устранено.

### 3.2 Реализованное поведение (`_reverify_segment` + `_reverify_confirmed_anchor`)

Для КАЖДОГО сегмента, который R6 использует при восстановлении
(перечни metadata(1..K) — только до границы; кандидат N-07(v) не
читается, K не двигается), ДО передачи любых записей в
`restore_records()`:

1. **Байты с диска** — `open(path, "rb")` (только чтение);
2. **строгий canonical parse** — `parse_canonical_bytes` (R4-A);
3. **закрытая схема сегмента** — `validate_segment_schema`
   (РОВНО 14 полей segment v1; R4-A);
4. **штамп H2** — `verify_document_stamp(content_sha256)`
   (tamper-evidence; пересчёт штампа злоумышленником ловится ниже по
   digest — см. тесты §5 п.4/п.5);
5. **пересчёт segment_digest** — `compute_segment_digest` (композиция
   digest() ИСТОЧНИКА R4; альтернативный алгоритм НЕ создан, R-04) и
   сверка с заявленным в сегменте;
6. **сверка с подтверждённой записью metadata соответствующего
   поколения** — recomputed == `metadata(G).journals.<key>.
   segments[0].segment_digest`;
7. **поколение/journal_id/flush_phase/границы записей** —
   `flush_generation == G`, `journal_id == JOURNAL_ID_BY_KEY`,
   `flush_phase == FLUSH_PHASE_BY_KEY`, закрытый 8-полевой конверт
   каждой записи (`validate_record_envelope`), `record_count`/
   `first/last_record_index` против фактических записей, смежность
   record_index В ИСХОДНОМ ПОРЯДКЕ (никакой сортировки),
   `first/last_record_sha256` против verbatim-значений;
8. **prev_segment_digest и journal_local_generation** — первый
   подтверждённый сегмент журнала: `"GENESIS"`; далее — digest
   предыдущего ПРОВЕРЕННОГО сегмента; `journal_local_generation ==
   позиция+1` (consecutive, Q1);
9. **границы metadata-перечня** — `segments[0].first/last_record_index`
   против фактических границ сегмента; сквозная непрерывность журнала
   (первый сегмент — с record_index 0; следующий — previous.last+1;
   INDEX_DISCONTINUITY-семантика H76-B-14/22);
10. **подтверждённая граница R5** — ПОСЛЕ всех сегментов журнала,
    ПОЛНОЙ тройкой `(last_record_index, имя, digest)` против
    `RecoveryReport.per_journal_boundaries` (базовая версия сверяла
    только пару «имя+digest»); и лишь затем — единственный вызов
    `journal.restore_records(raw_records)`.

Ключевое требование ТЗ выполнено: проверка распространяется на КАЖДЫЙ
сегмент, включая первый и все промежуточные, а не только последний;
при любом несоответствии — fail-closed (`ChainCorruptionError`
H76-B-33N / `ConfirmedArtifactMissingError` H76-B-32N / записи
INDEX_DISCONTINUITY в сообщениях; классы существующей закрытой модели
документ 4 §6 — НИКАКИХ новых ошибок/кодов/enum), никаких частичных
восстановлений на основе непроверенных записей, restore_records не
вызывается для затронутого журнала до завершения ВСЕХ его проверок.

Дополнительно (`_reverify_confirmed_anchor`, один раз на запуск, до
восстановления журналов) — повторная проверка ЯКОРЯ подтверждённых
данных в момент чтения R6, ТОЛЬКО по существующим контрактам:

* prev-связи metadata 2..K: `prev_metadata_sha256 ==
  canonical_sha256(metadata(G−1))` (закрытое поле схемы v1; каноническая
  функция H2; альтернативных вычислений нет);
* ack(K): чтение байтов + строгий parse + закрытая схема ACK v1 с
  тождеством `ack_index == flush_generation == K`
  (`validate_ack_schema` R4-A);
* привязка metadata(K) к голове: `metadata_content_sha256 ==
  canonical_sha256(metadata(K))` (тот же bind, что в
  `resolve_confirmed_state` R4);
* `confirmed_boundary` ack(K) против границ RecoveryReport R5 (полная
  тройка, все три журнала) — отчёт R5 соответствует голове
  подтверждённой цепочки именно ЭТОГО хранилища.

При K=0 — нулевая форма Q2 (metadata/ack отсутствуют), проверка
законно пропускается; при кандидате N-07(v) читается только ack(K)
подтверждённой границы — хвост не классифицируется повторно, K не
двигается (досье §3 Q6).

### 3.3 Источник ожидаемых digest/границ (ТЗ §2.3)

Единственный источник — ПОДТВЕРЖДЁННЫЕ данные: перечни
`metadata(1..K)`, прочитанные по существующему контракту
`read_confirmed_metadata_document` (строгий parse + закрытая схема +
тождество поколения), плюс валидированная граница R5 из отчёта.
Значения, прочитанные из самих СЕГМЕНТОВ, доверию не подлежат — тесты
§5 п.1–п.5 доказывают, что самосогласованный сегмент отвергается
несоответствием подтверждённой metadata. Дополнительные сведения из
R5-отчёта (границы) используются как есть; формат RecoveryReport НЕ
менялся; новые публичные коды/состояния/исключения НЕ вводились.

### 3.4 Соотношение с планом §8.3 п.1 («не дублировать N0–N4»)

Повторная проверка — это НЕ повторное исполнение гейт-структуры N0–N4:
discovery, инвентарь, классификация случаев N-01…N-17, классификация
хвоста, обход ACK-цепочки 1..K−1 в R6 ОТСУТСТВУЮТ. Это точечная
перепроверка содержимого РОВНО тех сегментов, которые R6 восстанавливает,
относительно уже подтверждённых данных — по явному разрешению владельца
(TASK R6-A §0/§2), закрывающему TOCTOU-окно «между R5 и R6». Состав
проверок зеркалит чек-лист N4-верификатора R5
(`segment_inventory._verify_listed_segment`) с теми же каноническими
функциями R4/H2 — нулевой дрейф формул.

## 4. CORRECTION A — ОБЯЗАТЕЛЬНЫЕ НЕГАТИВНЫЕ ТЕСТЫ (ТЗ §2.4)

Файл `verification/h7_6_r6/test_r6a_corrections.py`, класс
`TestR6ACorrectionA`. Хранилище — РОВНО 3 подтверждённых поколения
(K=3; у каждого журнала есть первый/промежуточный/последний сегменты);
R5-отчёт валидируется ДО отравления (честное окно TOCTOU).

| # | Тест | Сценарий | Проверяемые отказы/факты |
|---|---|---|---|
| 1 | `test_first_segment_tampering_detected` | содержимое ПЕРВОГО сегмента PJ изменено после успешного R5 (самосогласованный сегмент: огибающая+digest+штамп пересчитаны; metadata/последний сегмент НЕ тронуты) | BLOCKED; `ChainCorruptionError`/H76-B-33N; сообщение «confirmed metadata-000001»; restore PJ НЕ вызван; PJ/EJ/AJ в памяти — 0 записей; vpm_recover_calls==0; states_executed==(); дерево диска байт-идентично до/после |
| 2 | `test_middle_segment_tampering_detected` | содержимое ПРОМЕЖУТОЧНОГО сегмента EJ (поколение 2) изменено | BLOCKED; «confirmed metadata-000002»; restore EJ НЕ вызван; PJ — восстановлен полностью (существующее кросс-журнальное поведение сохранено, ТЗ §2.4), EJ/AJ — 0 записей; ноль дисковых мутаций |
| 3 | `test_last_segment_tampering_detected` | содержимое ПОСЛЕДНЕГО сегмента AJ (поколение 3) изменено | BLOCKED; «confirmed metadata-000003»; restore AJ НЕ вызван; PJ/EJ восстановлены, AJ — 0 записей |
| 4 | `test_restamped_segment_digest_mismatch_detected` | сегмент с ПЕРЕСЧИТАННЫМ штампом H2, но stale segment_digest | BLOCKED; «segment_digest mismatch: recomputed» (пересчёт композицией источника ловит ДО restore) |
| 5 | `test_first/middle/last…` (сценарии 1–3) | сегмент с пересчитанными штампом И segment_digest, но с несовпадением подтверждённой metadata (ТЗ §2.4 п.5) | BLOCKED; расхождение с подтверждённой записью metadata соответствующего поколения |
| 6 | `test_missing_middle_confirmed_segment_after_r5` | подтверждённый сегмент промежуточного поколения исчез после R5 | BLOCKED; `ConfirmedArtifactMissingError`/H76-B-32N; PJ восстановлен, EJ — 0 записей |
| 7 | `test_unchanged_three_generation_storage_replays_green` | корректный НЕизменённый набор из 3 поколений | replay зелёный; порядок restore PJ→EJ→AJ; `segments_restored` == подтверждённые перечни; все evidence-флаги True; ноль дисковых мутаций |

Для каждого негативного случая подтверждено (ТЗ §2.4): restore_records
затронутого журнала не вызывается до завершения всех его проверок;
непроверенные записи не попадают в восстановленные журналы; R6 не
выполняет запись/удаление/truncation/исправление файлов; отказ
диагностируется существующей моделью ошибок R6/R5. Кросс-журнальное
поведение (ранее восстановленный журнал остаётся в памяти при отказе
следующего) сохранено без изменения — как разрешено ТЗ §2.4.

## 5. CORRECTION B — ДОСТОВЕРНОСТЬ STATES_EXECUTED

### 5.1 Проблема (подтверждена на baseline)

Базовый код добавлял `JOURNAL_RECONSTRUCTION` сразу после restore PJ
(«заранее» — до EJ/AJ/engine.recover()), а `POSITION_RECONSTRUCTION`
и `AUDIT_RECONSTRUCTION` — только в самом конце функции: при отказе
vpm/ledger/verify_chain отчёт терял сведения об уже фактически
завершённых этапах.

### 5.2 Реализованное поведение

Момент фиксации состояния = фактическое завершение операции этапа по
машиине Stage 0 (включая её гейты):

| Состояние | Фиксируется после | Основание |
|---|---|---|
| `JOURNAL_RECONSTRUCTION` | restore PJ+EJ+AJ + пост-проверки N5 + композиция движка + якорь конфигурации + успешный `engine.recover()` + гейт `recovery_status ∈ {RECOVERED, RECOVERED_EMPTY}` | машина §2.5 «Успешный переход» |
| `POSITION_RECONSTRUCTION` | slot re-registration + успешный `vpm.recover()` + гейт статуса | машина §2.6 |
| `AUDIT_RECONSTRUCTION` | якорь конфигурации аудита + `ledger.recover()` + гейт статуса + `verify_chain() == VERIFIED` + run_spec-якорь по chain-записям | машина §2.7 |

Свойства: состояние добавляется ТОЛЬКО после успешного завершения
операции этапа; не добавляется заранее; не добавляется при исключении;
уже выполненные состояния сохраняются при последующем отказе; без
дублирования; нормативный порядок и перечень НЕ изменены;
`CROSS_LAYER_VERIFICATION` и `RECOVERY_COMPLETE` остаются в
`states_pending` (R6 их НЕ выполняет — граница R6/R7 сохранена).

### 5.3 Минимальное совместимое решение по ветви verify_chain() (ТЗ §3.3)

На baseline ветвь `ledger.verify_chain()` была ЕДИНСТВЕННОЙ ветвью
закрытой модели без обработки отказа: контролируемое исключение из
verify_chain() проходило мимо классификации и уничтожало отчёт целиком
(ни состояние, ни статусы, ни evidence не возвращались) — в точности
проблема ТЗ §3.1. Решение: ветвь обёрнута в ТА ЖЕ закрытую модель, что
и соседний `ledger.recover()` (прецедент в том же модуле):
`_is_closed_model_failure` → BLOCKED-инварь с сохранением уже
выполненных этапов/статусов; иные исключения (дефект программирования)
передаются как есть. Новая публичная модель результата НЕ вводилась
(использованы существующие `RecoveryOutcome.RECOVERY_BLOCKED`,
`ErrorEntry`, `ChainCorruptionError`-классификация; код отказа
AuditStateError на этапе 2.7 — H76-B-23, как и у соседнего гейта).
Нормативный перечень состояний/порядок не менялся.

## 6. CORRECTION B — ОБЯЗАТЕЛЬНЫЕ ТЕСТЫ (ТЗ §3.3)

Класс `TestR6ACorrectionB` — контролируемые исключения закрытой модели
(классы словарей слоёв; не-модельные исключения передаются как есть —
прецедент сохранён):

| # | Точка исключения | Ожидаемый `states_executed` | Дополнительно проверено |
|---|---|---|---|
| 1 | restore PJ | `()` | errors[-1]: RestoreDigestError/JOURNAL_RECONSTRUCTION; journals=={}; журналы пусты; vpm_recover_calls==0 |
| 2 | restore EJ | `()` | evidence PJ сохранена (journals==("pj",)); EJ — 0 записей |
| 3 | restore AJ | `()` | evidence PJ/EJ сохранена; AJ — 0 записей |
| 4 | `engine.recover()` | `()` | evidence ВСЕХ ТРЁХ журналов сохранена (под-работа этапа 2.5 не потеряна); engine_status=None |
| 5 | `vpm.recover()` | `(JOURNAL_RECONSTRUCTION,)` | engine RECOVERED; vpm_status=None; vpm_recover_calls==1 (ED-30); slot_registrations полные |
| 6 | `ledger.recover()` | `(JOURNAL_, POSITION_)` | engine/vpm RECOVERED; ledger_status=None |
| 7 | `verify_chain()` | `(JOURNAL_, POSITION_)` | ledger RECOVERED; verify_chain_status=None; run_spec_anchor_check==NOT_CHECKED |

Во всех случаях: `_assert_normative_states` (нормативный порядок, без
дублирования, pending == РОВНО ("CROSS_LAYER_VERIFICATION",
"RECOVERY_COMPLETE")); исход RECOVERY_BLOCKED; точный stage/error_type
в ErrorEntry. Плюс зелёный тест `test_green_path_states_normative_
order_no_duplicates`: (JOURNAL_, POSITION_, AUDIT_), детерминизм
повторного запуска.

## 7. ТЕСТИРОВАНИЕ (ТЗ §6) — фактические команды и полные результаты

Среда: Linux (песочница), Python 3.12.16, pytest 9.0.2; изоляция
тестовых директорий — принятая из harness correction
`3ad17ce10f968a8708849471e36c5f7bed0a2305` (поставлена в baseline
`357dacd`; не изменялась). Windows-приёмка НЕ выполнялась: все
`windows_integration`-тесты честно SKIP на Linux
(`REAL_WINDOWS_ONLY`); пропущенные Windows-only тесты НЕ выдаются за
пройденные; Linux-прогон не является Windows-приёмкой.

| Команда (фактическая) | Результат |
|---|---|
| `python3 -m pytest verification/h7_6_r6 -q` | **86 passed, 1 skipped** (72 прежних R6 + 14 новых R6-A; skip — REAL_WINDOWS_ONLY) |
| `python3 -m pytest verification/h7_6_r2 -q` | 108 passed, 9 skipped — отказов нет |
| `python3 -m pytest verification/h7_6_r3 -q` | 257 passed, **2 failed**, 11 skipped |
| `python3 -m pytest verification/h7_6_r4 -q` | 218 passed, 5 skipped — отказов нет |
| `python3 -m pytest verification/h7_6_r5 -q` | 127 passed, **1 failed**, 7 skipped |

### 7.1 R3 — два отказа ПРЕДСУЩЕСТВУЮТ baseline (не R6-A)

* `test_negative_constraints.py::TestStructuralNoFutureStages::
  test_no_future_stage_directories_created` — структурная проверка
  эпохи R3 ожидает в `durable_persistence/` РОВНО {platform, storage};
  каталоги `flush/` и `recovery/` легитимно появились в ПРИНЯТЫХ
  поставках R4/R5/R6 (присутствуют в baseline `357dacd`).
* `…::test_no_trading_or_broker_imports` — та же проверка эпохи R3:
  флагует легитимные импорты R4 (`flush/segment_store.py →
  audit_ledger.dictionaries` — композиция digest() источника, R-04).
* Доказательство: `git stash -u` → прогон на ЧИСТОМ baseline → те же
  ровно 2 отказа → `git stash pop`. Изменения R6-A (replay.py, новый
  тестовый файл) на эти тесты не влияют; существующие тесты R2–R5 не
  изменялись (ТЗ §4).

### 7.2 R5 — один отказ ПРЕДСУЩЕСТВУЕТ baseline (не R6-A)

* `test_failclosed_readonly.py::test_G63_structural_ast_audit_read_
  only` — ассерт `len(sources) == 10` (счётчик модулей
  `durable_persistence/recovery/`): после ПРИНЯТОЙ поставки R6 модулей
  РОВНО 11 (добавлен `replay.py`); отказ воспроизводится на чистом
  baseline `357dacd` (доказано `git stash -u` → прогон → `git stash
  pop`).
* AST-часть G63 (запрещённые вызовы/импорты/open-режимы/write-атрибуты)
  на ИЗМЕНЁННОМ `replay.py` проверена отдельно тем же чек-листом —
  ЧИСТО (воспроизведение проверок теста на replay.py; счётчик-ассерт —
  единственное расхождение, pre-existing).

### 7.3 Итог по регрессии

Ни один новый отказ не введён R6-A. Все skips —
`windows_integration`/`REAL_WINDOWS_ONLY` или условные маркеры среды;
независимый запуск Windows-наборов НЕ заявляется (анализ вместо
запуска тоже честно не выдаётся за прогон).

## 8. ПРОВЕРКА ЗАЩИЩЁННЫХ ФАЙЛОВ (ТЗ §7) — SHA-256

Метод: SHA-256 каждого файла защищённых областей до и после работ
(скрипт `scripts/r6a_sha256.py`; исключены `__pycache__`/`.pyc`).
Области: `durable_persistence/platform/**`,
`durable_persistence/storage/**`, `durable_persistence/flush/**`,
`durable_persistence/recovery/**` (кроме replay.py), H2
`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/**` (вкл. `validators/**`),
реализации H7.3/H7.3.1/H7.4/H7.5 (`virtual_position/**`,
`audit_ledger/**`, `virtual_execution/**`,
`execution_audit_glue/**`), Stage 0 нормативные документы
(`01_DOCUMENTATION/**`), Owner Ratification, существующие тесты
R2/R3/R4/R5, существующие тесты/отчёт R6, досье
`verification/h7_6_r6/N07V_OWNER_DECISION_DOSSIER.md`, план
`verification/h7_6_r7/R6_R7_ARCHITECTURE_PLAN.md`.

| Факт | Значение |
|---|---|
| Файлов в манифесте ДО | 578 |
| Файлов в манифесте ПОСЛЕ | 579 (+1 разрешённый новый тестовый файл) |
| Изменились | РОВНО 1 разрешённый: `durable_persistence/recovery/replay.py` |
| Добавились | РОВНО 1 разрешённый: `verification/h7_6_r6/test_r6a_corrections.py` |
| Удалились | 0 |
| Все прочие защищённые SHA | СОВПАДАЮТ до/после (577 файлов; полный манифест — `R6_A_SHA256_BEFORE.json` / `R6_A_SHA256_AFTER.json` в поставке) |

Ключевые SHA-256:

| Файл | SHA-256 |
|---|---|
| `durable_persistence/recovery/replay.py` (ДО) | `91563c896a480dd9111adcb87bfc78285a8e53088469e4e8a2af93e8553d2e29` |
| `durable_persistence/recovery/replay.py` (ПОСЛЕ) | `a6b711ce7560a92939d2bac774c911b51a2f867a4589521e772c338f34d66edc` |
| `verification/h7_6_r6/test_r6a_corrections.py` (новый) | `ae23e8c89c3e129ed2131d9dd91d7480271b8b4317170f702dae8fcf9c786c9d` |
| `verification/h7_6_r6/N07V_OWNER_DECISION_DOSSIER.md` | без изменений (совпадает с baseline) |
| `verification/h7_6_r7/R6_R7_ARCHITECTURE_PLAN.md` | без изменений (совпадает с baseline) |
| существующие тесты R6 (conftest + 4 модуля) | без изменений (совпадают с baseline) |

## 9. ПЕРЕЧЕНЬ ИЗМЕНЁННЫХ ФАЙЛОВ (содержимое ZIP)

```
durable_persistence/recovery/replay.py                 (изменён; +430/−71)
verification/h7_6_r6/test_r6a_corrections.py           (новый; 656 строк)
verification/h7_6_r6/R6_A_CORRECTION_AUDIT_REPORT.md   (новый; этот отчёт)
verification/h7_6_r6/R6_A_SHA256_BEFORE.json           (новый; манифест до)
verification/h7_6_r6/R6_A_SHA256_AFTER.json            (новый; манифест после)
```

Структура архива начинается непосредственно с `durable_persistence/` и
`verification/` (без wrapper-папки); `__pycache__`, `.pytest_cache`,
`.pyc`, виртуальные окружения и временные файлы исключены.

## 10. ИЗВЕСТНЫЕ ОГРАНИЧЕНИЯ (честные формулировки)

1. **ACK-цепочка 1..K−1 не обходится повторно** (N2 не дублируется,
   план §8.3 п.1): якорь подтверждённых данных перепроверяется по
   голове — ack(K) + привязка metadata(K) + prev-связи metadata 2..K +
   границы R5-отчёта. Подмена ack(G) при G<K, согласованная со всей
   цепочкой последующих поколений (включая перезапись ack(K)), вне
   модели угроз данной коррекции — её обнаружение требует повторного
   полного обхода ACK-цепочки (структура N2) и/или внешних
   witness-якорей; это нормативно вне объёма R6.
2. **Полностью самосогласованная перезапись набора** (сегмент +
   metadata-перечни + prev-связи + ack-границы + ack(K)) при
   сохранении тройки границы R5-отчёта не обнаруживается per-segment
   проверкой; тестовое отравление такого класса (K=1, уже покрывавшееся
   R5-сверкой последнего сегмента) остаётся пойманным сверкой с
   границей R5 — для K≥2 согласованное отравление хвостовых ack
   эквивалентно ограничению 1.
3. **Кросс-журнальное состояние**: при отказе проверки/restore
   следующего журнала ранее восстановленный журнал остаётся
   восстановленным в памяти (существующее поведение, сохранено по
   разрешению ТЗ §2.4; главное — непроверенные записи не попадают в
   журналы: restore вызывается только после всех проверок журнала).
4. **states_pending в BLOCKED-результатах** остаётся полным
   нормативным перечнем ("CROSS_LAYER_VERIFICATION",
   "RECOVERY_COMPLETE") — перечень/порядок нормативные, динамика не
   вводилась (ТЗ §3.2 «не менять нормативный перечень»).
5. **G63/R3 структурные отказы** — pre-existing на baseline
   `357dacd` (эволюция дерева принятыми поставками R4/R5/R6 vs
   структурные ассерты эпох R3/R5); не являются регрессией R6-A;
   исправление ассертов этих тестов = изменение существующих тестов
   R3/R5 — запрещено ТЗ §4 и потому не выполнялось.
6. **Windows-only тесты** не исполнялись (Linux-среда); их результат
   честно фиксируется как SKIP, а не как успех.
7. Повторная проверка сегментов удваивает чтение содержимого
   сегментов (R5-гейт N4 + R6-перепроверка) — осознанный компромисс
   TOCTOU-безопасности, санкционированный ТЗ §2.

## 11. ПОДТВЕРЖДЕНИЕ ОТСУТСТВИЯ ИЗМЕНЕНИЙ R7 И R2–R5

* R2 `durable_persistence/platform/**` — не изменён (SHA §8);
* R3 `durable_persistence/storage/**` — не изменён (SHA §8);
* R4 `durable_persistence/flush/**` — не изменён (SHA §8);
* R5 `durable_persistence/recovery/**` (кроме разрешённого R6-owned
  replay.py) — не изменён (SHA §8);
* Stage 0 нормативные документы, Owner Ratification, досье N-07(v),
  план R6/R7 — не изменены (SHA §8);
* выбор A/B/C1/C1 не выполнялся; N-07(v) partial ACK не считается
  подтверждённой границей (K не двигается — тесты);
* R7 (cross-journal reconciliation, RESET-матрица, RecoverySession,
  полная приёмка, RESUME) — отсутствует (структурный тест
  `test_no_n6_n7_logic_in_replay` пройден на изменённом модуле);
* стратегическая логика/торговые правила/параметры/пороги/фильтры —
  не затронуты; брокерских вызовов/live execution/реальных ордеров нет;
* дисковая запись/восстановление файлов/truncation/cleanup/migration/
  auto-initialization — отсутствуют (только чтение; AST-тесты и
  runtime tree_snapshot).

## 12. STOP-УСЛОВИЯ (ТЗ §10) — НЕ triggered

* изменения контрактов R2/R3/R4/R5 не потребовались — все проверки
  собраны из существующих публичных поверхностей R4/H2/R5-отчёта;
* сопоставление сегментов с подтверждённой metadata достоверно
  (перечни metadata(1..K) по существующему контракту + граница R5);
* новая публичная модель ошибок/результата не потребовалась — ветвь
  verify_chain() классифицирована СУЩЕСТВУЮЩЕЙ моделью (§5.3);
* противоречий нормативным документам не обнаружено — момент фиксации
  состояний взят из машины §2.5–2.7 «Успешный переход»;
* часть R7 не реализовывалась;
* исходная архитектура R6 fail-closed — подтверждена и усилена
  (per-segment TOCTOU-проверка).

## 13. КРИТЕРИИ ПРИЁМКИ (ТЗ §9) — статусы

| Критерий | Статус |
|---|---|
| Каждый сегмент проверяется повторно относительно подтверждённой metadata | Выполнено (§3; тесты п.4 §1) |
| Изменение любого сегмента между R5 и R6 обнаруживается | Выполнено (первый/промежуточный/последний; штамп-only; полностью пересчитанный; отсутствующий) |
| Непроверенные записи не передаются в восстановленные журналы | Выполнено (restore после всех проверок; счётчики журналов в тестах) |
| states_executed отражает только реально завершённые этапы | Выполнено (7 контролируемых исключений + зелёный путь) |
| R6 не выполняет функции R7 | Выполнено (структурный тест; pending без изменений) |
| Все разрешённые тесты пройдены | Выполнено (R6: 86 passed; R2/R4 — без отказов; R3/R5 — только pre-existing отказы baseline, §7) |
| Защищённые файлы неизменны | Выполнено (§8: 573/578 совпадают; 1 разрешённое изменение; 1 разрешённое добавление) |
| Поставка содержит только разрешённые изменения | Выполнено (§9) |
