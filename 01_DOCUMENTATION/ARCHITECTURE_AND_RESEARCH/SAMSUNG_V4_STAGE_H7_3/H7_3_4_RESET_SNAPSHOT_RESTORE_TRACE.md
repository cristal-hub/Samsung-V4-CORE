# SAMSUNG V4 — STAGE H.7.3.4
# H7_3_4_RESET_SNAPSHOT_RESTORE_TRACE — ФАКТИЧЕСКАЯ ТРАССИРОВКА RESET / SNAPSHOT / RESTORE В H.3 (CORRECTION-1)

**Дата:** 2026-12-02 (стадия H.7.3.4 — RESET / Snapshot-Restore / VPM
Recovery Consistency — Targeted Architecture Correction; DOCUMENTATION
ONLY / ARCHITECTURE ONLY — только документы; ноль кода, ноль тестов).
**База:** `b8d7314d3ba01ba9b75c13edab6058009bc73b7f` (= b90e2f79 +
ровно 31 файл H.7.3.3 — поставка H.7.3.3, загруженная владельцем).
**Назначение:** фактическое поведение H.3 `snapshot()` /
`restore_snapshot()` и его взаимодействие с RESET/initialize — по
реальному коду и динамической трассировке (не по архитектурным
описаниям). Исправляет неполноту доказательства H.7.3.3: правило
«первое событие эпохи == A+2» подтверждено ТОЛЬКО для сценария A
(обычный RESET без snapshot-восстановления); для сценария B
(snapshot после нескольких событий новой эпохи) действует правило
восстановленного watermark — H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL.md.

---

## 1. Метод исследования

1. Чтение кода принятых стадий на базе b8d7314 (координаты — §2).
2. Динамическая трассировка: скрипт импортирует ПРИНЯТЫЙ H.3
   `RuntimeInstance` (фикстуры H.3), прогоняет сценарии A/B/C/D/E и
   печатает (state_version, stream_epoch, статус) после каждой
   операции; все инварианты проверены assert'ами. Скрипт сохранён вне
   репозитория (scripts/h734_snapshot_trace.py у исполнителя; в
   поставку не входит — не документ стадии).

## 2. Факты кода (база b8d7314)

Факты жизненного цикла K-1…K-15 — без изменений против
`H7_3_3_RESET_VERSION_TRACE.md` §2 (код базы идентичен; координаты
сохраняются). Новые факты snapshot/restore:

| # | Факт | Координата |
|---|---|---|
| S-1 | `snapshot()` возвращает замороженный конверт {snapshot_schema_version, identity, lifecycle_status, state} со штампом целостности; identity — 8 ИММУТАБЕЛЬНЫХ полей: runtime_instance_id, strategy_id, strategy_version, definition_hash, profile_id, profile_version, instrument_id, execution_run_id | strategy_runtime/instance.py:674-685; strategy_runtime/identity.py:17-23; strategy_runtime/state.py:356-376 |
| S-2 | state-payload конверта несёт: state_version, event_stream_epoch, events_processed, last_event, session_open, last_price, last_bar, blocks (состояния stateful-блоков), processed_event_ids; плюс детерминированный отпечаток `state_sha256()` (канонический JSON) | strategy_runtime/state.py:145-178; instance.py:826-830 |
| S-3 | `restore_snapshot(envelope)`: (а) только в заранее подготовленный экземпляр статуса INITIALIZED; (б) snapshot_status строго из {INITIALIZED, ACTIVE, PAUSED} (FAILED/COMPLETED/RESET/CREATED запрещены); (в) identity payload обязан ПОБИТОВО совпадать с identity экземпляра (все 8 полей, вкл. definition_hash и profile identity) — иначе StateIntegrityError; (г) состояние собирается VERBATIM из payload (state_version, event_stream_epoch, курсоры, блоки, processed_event_ids); (д) **возвращает восстановленный state_version** | instance.py:688-756 (валидация 695-746; verbatim-сборка 747-751; return 755); state.py:600-628 |
| S-4 | restore НЕ добавляет запись в execution_trace и НЕ очищает журнал (append-only); журнал H3 ведётся весь срок жизни объекта; initialize()/restore_snapshot() журнал не очищают | instance.py:747-754, 758-786 |
| S-5 | Курсоры и processed_event_ids восстанавливаются verbatim → повторная доставка event_id, обработанного ДО snapshot, отклоняется H3 (DuplicateEvent) после restore | state.py:620-628 (frozenset processed_event_ids); динамическая трассировка §4-C |
| S-6 | Эпоха восстанавливается verbatim: restore снапшота ДРУГОЙ эпохи возвращает экземпляр в старый поток, и H3 ПРИНИМАЕТ события старой эпохи (в H.3 нет guard'а «эпоха против истории») — ОПАСНЫЙ путь: downstream обязан fail-closed по проверке эпохи | динамическая трассировка §4-D; instance.py:747-751 |
| S-7 | НИ ОДИН компонент runtime_orchestration (H.5) не вызывает restore_snapshot/save/load: восстановление — уровень владельца/glue; RuntimeLifecycleController выполняет только activate()/reinitialize() (R-5) | grep по runtime_orchestration/*.py — 0 вхождений; runtime_orchestration/lifecycle_controller.py:79-135 |
| S-8 | `persistence.SnapshotStore` — write-once файловое сохранение конвертов (атомарно; перезапись запрещена) и строгая загрузка (fail-closed); отдельный уровень, wire'ится glue | strategy_runtime/persistence.py:72-110 |
| S-9 | `execution_trace()` H.3 — append-only журнал ИСПОЛНЕНИЯ экземпляра (записи событий/сбросов); НЕ является и не может служить заменой VPM PositionJournal (другая сущность: позиционные переходы, watermark'и, реестры VPM) | instance.py:771-786; контраст — IDEMPOTENCY_REPLAY_AND_RESET.md §3/§4 |
| S-10 | `state_sha256()` и `state_payload()` — ПУБЛИЧНЫЕ читатели состояния экземпляра (для диагностики/replay): glue может получить восстановленные (state_version, event_stream_epoch) напрямую | instance.py:816-830 |

## 3. Ключевое следствие для протокола версий

`restore_snapshot` заменяет состояние VERBATIM (S-3(г)): если snapshot
снят в новой эпохе ПОСЛЕ нескольких обычных событий (версия
K ≥ A+2), восстановленный экземпляр продолжает с версии K, и
следующее событие несёт **K+1** — НЕ A+2. Формула H.7.3.3
«первое событие эпохи == A+2» описывает ТОЛЬКО первый
OPEN→первое-подтверждение переход эпохи (сценарий A). Уточнённая
формулировка H.7.3.3-факта (д) (TRACE H.7.3.3 §5.1): «до первого
события эпохи никакая операция, кроме обязательного initialize(),
не потребляет версию, а restore-снапшот этой же эпохи может нести
только версию A+1» — верно ТОЛЬКО для окна до первого события;
после начала событийной цепочки эпохи снапшоты легально несут
версии K > A+1 (S-2/S-3; трассировка §4-B). Протокол —
H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL.md §2-§4.

## 4. Динамическая трассировка (фактические переходы)

Результат прогона scripts/h734_snapshot_trace.py (все assert'ы
пройдены):

| # | Операция | state_version | Эпоха | Статус |
|---|---|---|---|---|
| 1 | обычное событие seq=1 | 2 | 1 | ACTIVE |
| 2 | обычное событие seq=2 | 3 | 1 | ACTIVE |
| 3 | обычное событие seq=3 | 4 | 1 | ACTIVE |
| 4 | **A: api reset — ЯКОРЬ A=5** | **5** | 2 | RESET |
| 5 | A: initialize() (обязательный, A+1) | 6 | 2 | INITIALIZED |
| 6 | **A: первое событие эпохи = A+2 = 7** | **7** | 2 | ACTIVE |
| 7 | обычное событие seq=2 | 8 | 2 | ACTIVE |
| 8 | обычное событие seq=3 | 9 | 2 | ACTIVE |
| 9 | **B: событие seq=4 → K=10; snapshot снят (ACTIVE)** | **10** | 2 | ACTIVE |
| 10 | B: свежий экземпляр initialize() | 1 | 1 | INITIALIZED |
| 11 | **B: restore_snapshot → VERBATIM (K=10, эпоха сохранена)** | **10** | 2 | INITIALIZED |
| 12 | **B: следующее событие = K+1 = 11 (НЕ A+2 = 7)** | **11** | 2 | ACTIVE |
| 13 | C: дубль event_id (обработан до snapshot) → DuplicateEvent, отклонён | 11 | 2 | ACTIVE |
| 14 | D: (новый экземпляр) события эпохи 1 | 2 | 1 | ACTIVE |
| 15 | D: событие seq=2 | 3 | 1 | ACTIVE |
| 16 | D: pre-RESET snapshot (эпоха 1, J=3) | 3 | 1 | ACTIVE |
| 17 | D: reset → новая эпоха | 4 | 2 | RESET |
| 18 | D: initialize() (A+1) | 5 | 2 | INITIALIZED |
| 19 | **D: restore СТАРОГО снапшота → эпоха ОТКАТИЛАСЬ verbatim** | **3** | 1 | INITIALIZED |
| 20 | D: событие СТАРОЙ эпохи ПРИНЯТО H.3 (опасный путь) | 4 | 1 | ACTIVE |

## 5. Разделение сценариев (результат CORRECTION-1)

**Сценарий A — обычный RESET без snapshot-восстановления** (трасса
шаги 1-6): текущая эпоха E → RESET (якорь A = state_version_after,
эпоха E+1) → обязательный initialize (A+1) → ПЕРВОЕ обычное событие
**A+2** → далее confirmed+1. Формула H.7.3.3 сохраняется для ЭТОГО
сценария.

**Сценарий B — snapshot после нескольких событий новой эпохи**
(шаги 4-12): RESET (A) → initialize (A+1) → обычные события
A+2 … K → snapshot (ACTIVE, версия K, эпоха E+1) → restore
(VERBATIM: K, эпоха E+1; возвращает K) → следующее событие **K+1**.
Требовать A+2 здесь НЕЛЬЗЯ. Валидация следующего события —
относительно ВОССТАНОВЛЕННОГО ПОДТВЕРЖДЁННОГО watermark VPM (K),
не относительно reset-якоря. Допустимо только при доказанной
согласованности H3 snapshot ↔ VPM journal (identity + epoch +
version: K == J) — H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL.md.

**Сценарий C** (шаг 13): дубликаты после restore отклоняются самим
H.3 (курсоры verbatim) — на стороне VPM дубль остаётся
идемпотентным no-op (F-2)/state-registry.

**Сценарий D** (шаги 14-20): cross-epoch restore (снапшот ДО сброса
после сброса) откатывает эпоху verbatim, и H.3 принимает события
старой эпохи. VPM обязан отклонить (EPOCH_MISMATCH — проверка эпохи
advance/on_reset); путь вне протокола, требует внешнего
владелец-решения.

## 6. Связь с другими документами

* Протокол согласования трёх состояний и условие восстановления —
  `H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL.md`.
* Сценарная матрица и 16 fail-closed сценариев —
  `H7_3_4_RECOVERY_SCENARIO_MATRIX.md`.
* Сводка коррекции — `H7_3_4_CORRECTION_REPORT.md`;
  аудит — `H7_3_4_CROSS_DOCUMENT_AUDIT.md`.
* Предыдущая трассировка (жизненный цикл) —
  `H7_3_3_RESET_VERSION_TRACE.md` (факты K-1…K-15 действуют).
