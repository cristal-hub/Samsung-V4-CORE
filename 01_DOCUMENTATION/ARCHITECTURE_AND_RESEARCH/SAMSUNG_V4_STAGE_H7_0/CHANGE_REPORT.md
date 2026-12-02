# SAMSUNG V4 — STAGE H.7.0
# CHANGE REPORT — DECISION STREAM READER

**Дата:** 2026-12-02. Стадия добавляет ТОЛЬКО новые файлы в два
каталога; существующие файлы репозитория не изменены и не заменены
(подтверждение — PREVIOUS_STAGES_IMMUTABILITY_REPORT.md, 269 файлов
защищённой базы до/после идентичны).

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
  полей/LIVE/FORCE_TRADE; **§11** 55 реальных тестов групп A–G;
  **§12** регрессии на эталоне.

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

**Пусто.** Ни один существующий файл репозитория не изменён
(PREVIOUS_STAGES_IMMUTABILITY_REPORT.md, приложение с 269 SHA-256).
