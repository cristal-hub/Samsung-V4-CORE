# SAMSUNG V4 — STAGE H.7.0 / H.7.0.1
# CHANGE REPORT — DECISION STREAM READER

**Дата:** 2026-12-02. Стадия H.7.0 добавляет ТОЛЬКО новые файлы в два
каталога; существующие файлы репозитория не изменены и не заменены
(подтверждение — PREVIOUS_STAGES_IMMUTABILITY_REPORT.md, 269 файлов
защищённой базы до/после идентичны).
**H.7.0.1 (целевые коррекции, раздел 8 этого документа):** изменены
ТОЛЬКО `decision_stream/reader.py`, новый тестовый файл группы H и
документы стадии SAMSUNG_V4_STAGE_H7_0 (разрешённые пути ТЗ H.7.0.1
§6); защищённая база повторно верифицирована (269 файлов — без
изменений).

## 1. Созданные файлы — package decision_stream/ (15 файлов)

| Файл | Назначение |
| --- | --- |
| `decision_stream/__init__.py` | публичный API пакета, bootstrap, ограничители (117 строк) |
| `decision_stream/reader.py` | DecisionStreamReader: INLINE, replay, идемпотентность, RESET, курсоры, привязки |
| `decision_stream/events.py` | DC-1 DecisionEvent (допустимое внутреннее разделение, ТЗ §2) |
| `decision_stream/notices.py` | DC-2 ResetNotice, DC-3 SuspensionNotice, DC-4 DeliveryFailureNotice |
| `decision_stream/journal.py` | ReaderJournal — append-only журнал потребления |
| `decision_stream/errors.py` | иерархия ReaderError → Config/Input/State/Evaluation |
| `decision_stream/tests/conftest.py` | bootstrap путей, SHA-гейт принятой базы H.2.1.1, фикстуры |
| `decision_stream/tests/h7_test_fixtures.py` | тестовые фабрики Reader-сред (make_env, make_two_instance_env, feed, feed_instance, glue) |
| `decision_stream/tests/test_a_inline_typing.py` | группа A — INLINE и типизация (11) |
| `decision_stream/tests/test_b_journal_replay.py` | группа B — Journal replay (8) |
| `decision_stream/tests/test_c_idempotency.py` | группа C — Идемпотентность (8) |
| `decision_stream/tests/test_d_reset_isolation.py` | группа D — RESET и изоляция (6) |
| `decision_stream/tests/test_e_errors.py` | группа E — Ошибки (10) |
| `decision_stream/tests/test_f_reproducibility.py` | группа F — Воспроизводимость (4) |
| `decision_stream/tests/test_g_ast_security.py` | группа G — AST и безопасность (8) |

## 2.1. Добавленный файл — H.7.0.1

| Файл | Назначение |
| --- | --- |
| `decision_stream/tests/test_h_replay_source_binding.py` | группа H — изоляция replay-источника (7 тестов H-1…H-7; обязательные тесты ТЗ H.7.0.1 §2: 1–6 + проверка «RESET не очищает привязку» требования §1) |

## 2. Созданные файлы — документация (7 файлов)

`01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_0/`:
README_H7_0.md, IMPLEMENTATION_REPORT.md, TEST_RESULTS.md,
PREVIOUS_STAGES_IMMUTABILITY_REPORT.md, TEST_RUN_INSTRUCTIONS.md,
CHANGE_REPORT.md (этот документ), SHA256_MANIFEST.txt.

## 3. Реализованные требования ТЗ — сводка

* §2 состав пакета — минимум выполнен + events.py (допустимое
  разделение); **§3** два режима INLINE/JOURNAL, Reader не вызывает
  decide() и не запускает EventLoop, только публичные методы журнала
  H.6; **§4** DC-1…DC-4 с фиксированными полями, state_version_after
  только из DispatchOutcome, decision_sha256 — ключ идемпотентности;
  **§5** разрешение identity только через привязку владельца,
  fail-closed для неизвестной/неоднозначной привязки, nullable rid для
  NO_INSTANCE_FOR_KEY; **§6** дедупликации, курсоры, изоляция по
  экземпляру, append-only журнал, локальная приостановка Reader'а;
  **§7** V-9=B: event_time из события, processing_timestamp вне
  identity, без системных часов, воспроизводимый replay; **§8** журнал
  Reader'а с canonical SHA-256, digest и по экземпляру, cadence
  audit-only; **§9** закрытая иерархия ошибок, fail-closed, без
  маскирования StateError, DECISION_ERROR — обычный результат
  (V-12=A); **§10** только stdlib, без I/O/сети/lifecycle/приватных
  полей/LIVE/FORCE_TRADE; **§11** реальные тесты групп A–H (55 в
  H.7.0 + 7 добавлено H.7.0.1);
  **§12** регрессии на эталоне (повторены фактическим прогоном в
  H.7.0.1).

## 4. Инструменты стадии (вне ZIP, внутренний контроль)

* `scripts/h70_baseline_capture.py` — снятие SHA-256 защищённых корней
  (decision_engine, runtime_orchestration, H.2, H.3,
  01_DOCUMENTATION, корневые baseline-файлы) до/после стадии.
* `work/h70_ws/smoke_test.py` — временный сквозной smoke (не входит в
  поставку).

## 5. Коррекция внутри поставки

* `reader.py`: `sorted(bindings.items())` → сортировка по ключу
  (`key=lambda item: item[0]`) — устранён TypeError, который не позволял
  защитной проверке неоднозначности привязок выдать ReaderConfigError
  (обнаружено тестом E-2; детали — IMPLEMENTATION_REPORT.md §3).

## 6. Предварительные проверки перед выдачей (7 из ТЗ)

1. Взаимная согласованность документов стадии — проверена (имена,
   счётчики 55/180/159+1/150/85, ссылки на решения V-8/V-9/V-11/V-12).
2. Решения владельца V-8=A, V-9=B, V-12=A, V-11=ACCEPT реализованы и
   зафиксированы (таблица соответствия — IMPLEMENTATION_REPORT.md §2).
3. Противоречий OPEN_DECISIONS/IMPLEMENTATION_ROADMAP стадии H.7.0 нет
   (состояния решений владельца унаследованы от принятого H.6.2.1 без
   переоткрытия).
4. В поставке нет исходников вне decision_stream/, тестов вне
   decision_stream/tests/ и чужих файлов.
5. Все пути поставки начинаются с `decision_stream/` или
   `01_DOCUMENTATION/` — распаковка в корень репозитория без ручного
   переноса.
6. SHA-256 пересчитаны по фактическим файлам поставки
   (SHA256_MANIFEST.txt).
7. CHANGE_REPORT (этот документ) содержит перечень изменений и
   результаты проверок.

## 7. Изменённые файлы существующей базы

**Пусто.** Ни один существующий файл репозитория вне поставки стадии
не изменён (PREVIOUS_STAGES_IMMUTABILITY_REPORT.md, приложение с 269
SHA-256; повторная верификация H.7.0.1 — те же 269 файлов без
изменений).

## 8. Целевые коррекции H.7.0.1 (перечень изменений поставки)

Разрешённые пути ТЗ H.7.0.1 §6; никакие иные файлы не изменялись.

### 8.1. Изменённые файлы

| Файл | Изменение |
| --- | --- |
| `decision_stream/reader.py` | Блокер ТЗ H.7.0.1 §1: привязка replay к объекту-источнику — поле `_replay_source`, метод `_bind_replay_source()` (ReaderInputError при подмене объекта ДО обработки и продвижения курсоров), вызов в `replay()`/`replay_instance()` после проверки типа; булев факт `replay_source_bound` в `reader_state_snapshot()`; обновлены docstring'и replay-методов и шапка модуля (изоляция источника + уточнение V-9=B). DC-1…DC-4, таксономии, семантика DECISION_ERROR/DecisionStateError/RESET не изменены |
| `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_0/README_H7_0.md` | §3 — режим B дополнен привязкой replay-источника; §5 — примечание API; §8 — V-9=B переформулирован (метка при replay НЕ восстанавливается из H.6 — поле отсутствует; только метка владельца данного вызова или None; системное время не генерируется; не-identity и вне record_sha256/digest()/digest_for()); §2 — состав и счётчики 62 теста (группы A–H), назначение events.py; шапка — H.7.0.1 |
| `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_0/IMPLEMENTATION_REPORT.md` | §1.2 — назначение events.py; §1.5 — привязка replay-источника; §2 — строка V-9=B уточнена; новый §4 «Целевые коррекции H.7.0.1» (4.1 блокер, 4.2 V-9=B, 4.3 перечень неизменённого) |
| `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_0/TEST_RESULTS.md` | Фактический прогон H.7.0.1: 62 passed; группа H в таблице; полный листинг; регрессии H.6/H.2/H.3/H.5 повторены свежим прогоном (180 / 159+1 / 150 / 85); §4 AST повторены; §5 smoke дополнен поведением привязки источника |
| `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_0/TEST_RUN_INSTRUCTIONS.md` | Счётчики 55→62, группа H; требование фактического прогона (не перенос предыдущих результатов); примечание об h701_baseline_capture.py |
| `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_0/CHANGE_REPORT.md` | Этот раздел 8 и шапка; §2.1 — новый файл группы H |
| `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_0/PREVIOUS_STAGES_IMMUTABILITY_REPORT.md` | Раздел 8 — повторная верификация H.7.0.1 (269 файлов до/после; контрольные SHA защищённых компонентов — совпадение) |
| `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_0/SHA256_MANIFEST.txt` | Пересчитан по фактическим файлам поставки H.7.0.1 (8 файлов: decision_stream/reader.py, новый тест группы H, 6 документов стадии; сам манифест исключён — прецедент H.7.0/H.6.2; неизменённые файлы пакета H.7.0 сохраняют контрольные суммы принятого манифеста H.7.0) |

### 8.2. Новый файл

| Файл | Назначение |
| --- | --- |
| `decision_stream/tests/test_h_replay_source_binding.py` | Группа H: H-1 журнал той же длины отклоняется; H-2 более длинный отклоняется; H-3 подмена через replay_instance отклоняется; H-4 переключение replay_instance→replay одного объекта разрешено; H-5 дополнение того же журнала обрабатывается; H-6 при отказе курсоры/журнал Reader'а не меняются; H-7 RESET экземпляра не очищает привязку |

### 8.3. Результаты прогонов H.7.0.1 (кратко)

* H.7.0.1 матрица: **62 passed** (55 H.7.0 + 7 новых, без потерь);
* регрессии свежим прогоном: H.6 — 180 passed; H.2 — 159 passed,
  1 skipped; H.3 — 150 passed; H.5 — 85 passed (эталон сохранён);
* защищённая база: 269 файлов — 0 изменённых (раздел 8
  PREVIOUS_STAGES_IMMUTABILITY_REPORT.md).

### 8.4. Предварительные проверки перед выдачей H.7.0.1 (ТЗ §6)

1. Внутренняя структура архива: пути начинаются с `decision_stream/`
   или `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_0/`;
   лишняя вложенная папка отсутствует; распаковка прямо в корень
   репозитория.
2. Файлы вне разрешённых путей — отсутствуют (проверено diff-сравнением
   с поставкой H.7.0 и снимками защищённой базы).
3. SHA-256 всех файлов поставки пересчитаны (SHA256_MANIFEST.txt
   соответствует фактическим файлам).
4. Защищённые файлы не перезаписывались (см. п. 3; 18 контрольных
   SHA-256 защищённых компонентов совпадают).
