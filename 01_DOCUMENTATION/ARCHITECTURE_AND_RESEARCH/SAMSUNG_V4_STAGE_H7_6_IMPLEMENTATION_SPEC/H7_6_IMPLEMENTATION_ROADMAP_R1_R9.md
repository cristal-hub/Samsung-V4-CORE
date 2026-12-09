# SAMSUNG V4 CORE — H7.6 — IMPLEMENTATION SPECIFICATION
# H7_6_IMPLEMENTATION_ROADMAP_R1_R9.md — ДОРОЖНАЯ КАРТА РЕАЛИЗАЦИИ
# MODE N (R1 ЗАКРЫТ РАТИФИКАЦИЕЙ; R2–R9 ПОДРОБНО)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Implementation Specification (документ 6 из 8 + манифест)
**Базовый commit:** `10807484873f6663d3812238e99a6a963febfac3`
**Дата:** 2026-12-09. **Статус:** ПРОЕКТ СПЕЦИФИКАЦИИ — READY FOR
OWNER REVIEW. **НИ ОДИН этап R2–R9 не разрешён настоящим документом:**
разрешение — только после утверждения спецификации владельцем и
поэтапного явного запуска (L-20).

---

## 0. ОБЩИЕ ПРАВИЛА (для ВСЕХ этапов)

* **Разрешённые файлы (единый список):** новый пакет
  `durable_persistence/**` (только если этап его касается); новые
  тесты `verification/h7_6_<stage>/**`; НИЧЕГО больше.
* **Запрещённые файлы (все этапы):** Stage A, H2
  (Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/**), H3, H5, H6, H7.0,
  H7.1, H7.2.5, H7.3.1 (virtual_position/**), H7.4 (audit_ledger/**),
  H7.5 (virtual_execution/**), execution_audit_glue/**,
  risk_gate/**, decision_*/**, signal_interpretation/**,
  runtime_orchestration/**, validators вне H2-публичного
  использования; все 14 документов Stage 0
  (SAMSUNG_V4_STAGE_H7_6_PERSISTENCE/**); все документы пакета
  Owner Ratification; каталог FINAL_DOSSIER_AUDIT; каталог
  IMPLEMENTATION_SPEC (этот пакет); корневой SHA256_MANIFEST.txt;
  все существующие тесты и baseline'ы.
* **Защищённые SHA:** перед каждым этапом фиксируется sha256
  защищённых пакетов; после — byte-identical проверка (diff пуст).
* **Команды:** `python -m pytest verification/h7_6_<stage> -q`;
  полная регрессия существующих наборов НЕ запускается (код не
  менялся — но контрольный diff обязателен).
* **Fail-closed правило:** любой отказ acceptance → этап не принят;
  rollback = удаление новых файлов этапа (без изменения чужих);
  stop-conditions этапа обязательны.
* **Исключение (единственное):** R6 может, ПРИ ОТДЕЛЬНОМ
  владельческом разрешении, добавить публичные методы
  restore_records/register_slot_identity в защищённые журналы/VPM
  (утверждённые контракты C-1/C-2). Без разрешения — стоп (§R6).

## R1 — Контрактная подготовка и владельческие решения — ЗАКРЫТ

* Содержание: архитектура Stage 0 (14 доков), досье ратификации,
  решения владельца (Owner Decision Record 2026-12-09: B-1…B-6,
  C-1…C-11, BL-1…BL-10, L-1…L-22 с Mode N-уточнениями §G).
* Статус: **RATIFIED_WITH_LIMITATIONS** (чек-лист F-1…F-6;
  базовый commit 1080748). Повторного принятия решений НЕ требуется.
* Артефакт-ссылка: `…/SAMSUNG_V4_STAGE_H7_6_OWNER_RATIFICATION/
  H7_6_OWNER_DECISION_RECORD_2026-12-09.md`.

## R2 — Платформенный примитив долговечной записи (Windows)

* **Scope:** durable_persistence/platform/ (durable_write_once,
  MoveFileExW-примитив, GetVolumeInformation-проверка NTFS,
  sharing-violation ретрай §3.4 док.3, классификация ошибок);
  verification/h7_6_r2/ (T-W1…T-W7 док.3 §6 + fault-injection
  seam-тесты).
* **Разрешено:** durable_persistence/platform/**,
  verification/h7_6_r2/**. Запрещено: всё из §0.
* **Зависимости:** нет (первый этап).
* **Acceptance:** T-W1…T-W7 зелёные; при отказе ctypes/WinAPI —
  полный отказ примитива (никакого fallback); NTFS-проверка работает;
  публичный контракт примитива соответствует документу 3 §3.1-3.4.
* **Negative tests:** T-W2/T-W3/T-W5/T-W6; попытка os.replace без
  WRITE_THROUGH в примитиве — запрещена структурно (нет такого пути).
* **Fault injection:** все seam-точки (fsync/rename/io) с
  детерминированными инъекциями, без sleep.
* **Fail-closed:** любой неотклассифицированный IO-отказ →
  StorageIOError, цикл не фиксируется.
* **Rollback/stop:** удаление каталогов этапа; стоп — при
  невозможности реализовать write-through rename без недокументиро-
  ванных зависимостей (обязательство владельцу, продолжение после
  решения).
* **Protected integrity:** sha256diff защищённых пакетов = 0.
* **UNPROVEN-напоминание:** R2 НЕ делает durability-заявлений
  (документ 3 §5; доказательства — только R8).

## R3 — Раскладка хранилища и init/open

* **Scope:** durable_persistence/storage/ (StorageRoot, init_storage,
  open_storage, storage_format.json-сборка/валидация, discovery-
  инвентаризация с точными шаблонами имён); verification/h7_6_r3/.
* **Acceptance:** init на пустом каталоге создаёт РОВНО формат-
  документ (никаких witness-артефактов — C-9); init при ЛЮБЫХ
  артефактах → StorageInitRefusedError; open валидирует профиль;
  discovery классифицирует: чистое/хвост/чужое/пустое; owner_declaration
  обязателен.
* **Negative:** пустой каталог + RECOVER_EXISTING → H76-B-34N;
  witness-подобный файл → H76-B-28N; не-NTFS → отказ (T-W6-связка);
  путь >MAX_PATH → отказ init.
* **Fail-closed:** любые сомнения в принадлежности артефакта →
  BLOCKED-классификация (не игнор).
* **Stop:** расхождение раскладки с документом 2 §1 → правка
  спецификации владельцем, не «на месте».

## R4 — Flush-координатор Mode N (цикл + ACK-протокол)

* **Scope:** durable_persistence/flush/ (SegmentStore, MetadataStore,
  AckStore, FlushCoordinator, VERIFY-0,canonical-сериализация);
  verification/h7_6_r4/.
* **Зависимости:** R2 (примитив), R3 (раскладка).
* **Acceptance:** полный цикл PJ→EJ→AJ→METADATA→ACK_COMMIT по
  документу 2 §6; следующий цикл блокируется до завершения ACK
  (UnfinishedCycleError — негативный тест); пустые дельты → сегмент
  не создаётся, boundary корректен; ack-цепочка валидна после N
  циклов (N ≥ 50 в тесте); VERIFY-0 обнаруживает подмену любого
  артефакта между фазами (fault-injection: инъекция порчи перед 5a →
  отказ цикла до ACK).
* **Negative:** попытка ack без metadata → отказ; попытка metadata с
  несуществующим prev (G>1) → ChainCorruptionError; write-once
  нарушения; witness-поля в любой схеме — невозможны структурно
  (схемы фиксированы).
* **Fail-closed:** любой отказ фазы → UnfinishedCycleError; повторный
  flush до recovery — запрещён.
* **Stop:** невозможность соблюсти порядок фаз или ацикличность
  (документ 2 §5) — эскалация владельцу.

## R5 — Recovery-движок Mode N (10 состояний)

* **Scope:** durable_persistence/recovery/ (алгоритм §3 документа 5,
  гейты N0-N4, классификация N-01…N-17, BLOCKED-диагностика с
  инвентарём); verification/h7_6_r5/.
* **Зависимости:** R4.
* **Acceptance:** для КАЖДОГО состояния N-01…N-17 (кроме требующих
  restore — их полный путь в R7): синтезированное хранилище →
  РОВНО предсказанный исход (COMPLETE-граница/код BLOCKED); десять
  состояний достижимы, BLOCKED→COMPLETE без явного path невозможен
  (тест негативный); пустое хранилище + RECOVER_EXISTING → B-34N;
  недоступный том (эмуляция IO-отказа) → B-37N.
* **Negative:** артефакт-имитация witness → B-28N; ветвление ack →
  B-33N; подмена сегмента под валидным metadata → B-33N на N4.
* **Fail-closed:** любой неопределённый случай → BLOCKED (запрещено
  «по умолчанию COMPLETE»).

## R6 — Восстановление журналов (restore) — с владельческим
stop-gate

* **Scope:** (а) при отдельном разрешении владельца: публичный
  restore_records в ExecutionJournal/PositionJournal/AuditJournal
  (ровно контракт C-1/документ 4 §4) + register_slot_identity в VPM
  (C-2) — МИНУС любые изменения существующих методов/формул; (б)
  durable_persistence/recovery/replay.py (N5-шаг: вызов restore +
  verify_continuity + per-record hash + P-ID-проекции);
  verification/h7_6_r6/.
* **STOP-GATE (обязателен):** без отдельного владельческого
  разрешения на изменение защищённых журналов пункт (а) НЕ
  выполняется и R6-R9 СТОЯТ (это явное stop-условие, не «обход»).
  Требуемое разрешение сформулировано в документе 8 (OD-NEW-3).
* **Acceptance:** восстановление 3 журналов до границы K; verify_continuity
  зелёный; per-record digest зелёный; дайджест-сверка journal.digest()
  после restore; refusal на непустой журнал; digest-mismatch →
  RestoreDigestError.
* **Negative:** пропущенная запись (дыра) → отказ; подмена payload
  → RestoreDigestError; попытка приватной инъекции — отсутствует
  структурно.
* **Protected integrity:** diff защищённых пакетов = РОВНО добавленные
  публичные методы (никаких правок существующих строк — контроль
  git diff построчно).

## R7 — Сквозная свёрка и полный recovery-путь

* **Scope:** durable_persistence/recovery/crosslayer.py (N6-гейты:
  fill-пары, RESET-тройки, ledger verify+дедуп через публичные API
  слоёв), полная интеграция §3 документа 5 (шаги 0-6);
  verification/h7_6_r7/.
* **Зависимости:** R5, R6.
* **Acceptance:** синтетическая история с fill/reset/AJ-записями
  → COMPLETE; все якорные гейты дают отказ при синтезированных
  нарушениях каждого класса (недостающая fill_applied-связка →
  BLOCKED; RESET без observation → BLOCKED; AJ-дайджест-порча →
  BLOCKED); **формулировки гейтов — якорные, не порядковые
  (L-1: PI-2 NOT COVERED — проверка текста диагностик и документации
  тестов).**
* **Negative:** полный набор из RECOVERY_PROTOCOL §8.1/8.2 Stage 0
  (таблицы якорей) — каждое нарушение-строка представлено тестом.
* **Fail-closed:** якорный отказ любого журнала → BLOCKED; никакой
  частичной загрузки.

## R8 — Краш-валидация платформы

* **Scope:** verification/h7_6_r8/ (process-kill матрица R8-A
  док.3 §7: TerminateProcess в точках K по всем фазам и внутри
  примитива; после каждого kill — запуск recovery и сверка с N-01…N-17);
  протокол R8-B (real power-loss) — владельческая процедура (чек-лист
  в документе 3 §7); отчет evidence.
* **Зависимости:** R7 (полный путь recovery).
* **Acceptance R8-A:** каждая точка останова × ≥3 повторов → исходы
  РОВНО матричные; R8-B выполнен владельцем на целевой конфигурации;
  все исходы согласованы; ни одного «тихого» искажения (stop-conditions
  док.3 §8).
* **Negative:** инъекция внешней подмены после kill → BLOCKED
  (детекция хешами), не COMPLETE.
* **Stop:** R8-B не выполнен → R9 НЕ принимается (durability-
  заявления запрещены; BL-5/L-16).

## R9 — Приёмка v1 end-to-end

* **Scope:** verification/h7_6_r9/ (энд-ту-энд: рабочие сценарии
  через deliver-интеграцию (слои без изменений), рестарт-циклы,
  RB-1…RB-7 прогон runbook'ов); финальные acceptance-записи.
* **Зависимости:** R8 (включая R8-B evidence).
* **Acceptance:** (1) полный поток «нагрузка → рестарт → COMPLETE →
  продолжение записи» × N; (2) runbook'и RB-1…RB-7 выполнены и
  воспроизводимы (ND-3 — обязательное условие); (3) L-1…L-22
  перечислены в acceptance-записи с Mode N-уточнениями (§G Decision
  Record); (4) EXECUTION не активирован; (5) protected integrity =
  0 diff (кроме ратифицированных исключений R6, если применимы);
  (6) crash-матрица N-01…N-17 закрыта evidence R8.
* **Negative:** любая попытка авто-усечения/авто-INIT/witness-обхода
  — тест ожидает BLOCKED/отказ.
* **Итог:** R9 принят → H7.6 v1 готов к эксплуатационному обзору
  владельца; РЕАЛИЗАЦИЯ СЛЕДУЮЩИХ ВОЗМОЖНОСТЕЙ (retention, Mode F,
  RESUME-варианты) — отдельные стадии.

## Граф зависимостей

```
R1 (закрыт) → R2 → R3 → R4 → R5 → R6 → R7 → R8 (A+B) → R9
```
Линейный; этапы не объединяются и не переставляются.

## Условия остановки (сводка этапов)

| Этап | Стоп-условие |
|---|---|
| R2 | недокументированная зависимость для write-through rename |
| R3 | расхождение раскладки со спецификацией |
| R4 | нарушение ацикличности/порядка фаз |
| R5 | неполнота классификации N-01…N-17 |
| R6 | ОТСУТСТВИЕ отдельного разрешения владельца на защищённые методы |
| R7 | якорная сверка немоделируема через публичные API |
| R8 | R8-B не выполнен/противоречит матрице |
| R9 | невыполнение RB-1…RB-7 или L-листа |
