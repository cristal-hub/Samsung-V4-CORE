# SAMSUNG V4 CORE — H7.6 — IMPLEMENTATION SPECIFICATION
# H7_6_PRE_R2_READINESS_REPORT.md — ИТОГОВЫЙ PRE-R2 ОТЧЁТ GLM
# (ДОКУМЕНТ 10 ИЗ 10 + МАНИФЕСТ)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Implementation Specification (документ 10 из 10 +
манифест)
**Дата:** 2026-12-09.
**Основание:** ратификация владельца 2026-12-09 (документ 9), §4 —
обязательный итоговый отчёт GLM перед R2 по шести пунктам.
**Статус:** **H7.6 IMPLEMENTATION SPECIFICATION — OWNER RATIFIED
WITH LIMITATIONS — R2 NOT YET AUTHORIZED.** Настоящий отчёт —
предварительное условие R2, но НЕ разрешение: начало R2 — только
после отдельного явного разрешения владельца.
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.

---

## 1. Перечень принятых решений

### 1.1 Ратификация спецификации (документ 9)

* H7.6 Implementation Specification, включая Correction E, —
  **ACCEPTED WITH LIMITATIONS**; утверждение распространяется на
  архитектуру, контракты, ограничения и план реализации в текущей
  ревизии. База регистрации — commit `5519add` (поставка Correction E,
  загруженная владельцем).
* Утверждение НЕ является автоматическим разрешением начать R2–R9.

### 1.2 OD-NEW-1…5 (закрыты ратификацией, §2 документа 9)

* **OD-NEW-1 — ACCEPT.** Нумерация поколений Mode N = позиция
  ACK-цепочки: следующее поколение = последний подтверждённый ACK + 1;
  после предусмотренного владельцем ручного усечения допускается
  повторное использование позиции согласно утверждённому протоколу;
  автоматическое усечение запрещено. Следствие: PROPOSAL док.2 §4
  утверждён; ND-1 для будущего Mode F остаётся отдельным будущим
  решением владельца.
* **OD-NEW-2 — ACCEPT OPTION α.** Согласованная потеря целого
  последнего поколения — фундаментальное ограничение Mode N v1;
  обязательный вне-полосный журнал поколений НЕ вводится; все
  ограничения L-9 сохраняются; отсутствие хвоста не доказывает
  отсутствие потери истории; RECOVERY_COMPLETE на K−1 подтверждает
  только верифицированную границу доступных артефактов. Следствия:
  док.5 §10.3, док.6 R5/R9 — ветка (β) не применяется.
* **OD-NEW-3 — ACCEPT WITH STRICT SCOPE.** В рамках R6(a) разрешены
  РОВНО restore_records (контракт C-1/док.4 §4) и
  register_slot_identity (C-2/док.4 §5); никаких иных изменений
  защищённых пакетов, публичных API, схем и логики; каждое изменение —
  отдельный аудит, тесты и SHA-256-проверка защищённых файлов.
* **OD-NEW-4 — ACCEPT.** Примитив
  CreateFileW(CREATE_NEW) → WriteFile → FlushFileBuffers → CloseHandle;
  MOVEFILE_REPLACE_EXISTING, os.replace, temp+rename и смешивание
  HANDLE/fd не допускаются; U9 остаётся UNPROVEN; никакие
  универсальные гарантии долговечности не заявляются.
* **OD-NEW-5 — ACCEPT.** pytest; subprocess/TerminateProcess fault
  injection для R8-A; отдельная владельческая процедура реального
  power-loss для R8-B; R8-A и R8-B — разные классы доказательств;
  R8-B проводится только на выделенном тестовом хранилище, без риска
  повреждения рабочих данных.

### 1.3 Неизменяемые ограничения (§3 ратификации)

READ ONLY DATA; RESEARCH ONLY; VIRTUAL EXECUTION ONLY; NO LIVE ORDERS;
NO REAL MONEY; NO BROKER EXECUTION; NO AUTOMATIC EXECUTION ACTIVATION;
Mode N, Windows + локальная NTFS; отсутствие независимого Witness;
ACK_COMMIT — единственная точка подтверждения; запрет автоматического
удаления подтверждённых записей; PI-2 — NOT COVERED; fail-closed для
обнаруживаемых нарушений; **L-1…L-22 сохраняются.**

### 1.4 Ранее ратифицированная основа (не переоткрывается)

Owner Decision Record 2026-12-09: B-1…B-6, C-1…C-11 (включая C-1/C-2
как утверждённую АРХИТЕКТУРУ restore_records/register_slot_identity —
реализация разрешена теперь только через OD-NEW-3), BL-1…BL-10,
ND-2/ND-4, OD-H76-8 (Windows + локальная NTFS для v1), L-1…L-22 с
уточнениями применимости §G. Итоговый статус Stage 0 —
RATIFIED_WITH_LIMITATIONS (чек-лист F-1…F-6; базовый commit 1080748).

## 2. Актуальная матрица разрешений

| Объект | Статус | Основание |
|---|---|---|
| Implementation Specification H7.6 (Correction E) | **ACCEPTED WITH LIMITATIONS** | ратификация §1 (документ 9); MASTER §11.5 RAT-1 |
| OD-NEW-1…5 | **ЗАКРЫТЫ** — решены владельцем | ратификация §2; док.8 §3 |
| R1 (контрактная подготовка и владельческие решения) | **ЗАКРЫТ** — RATIFIED_WITH_LIMITATIONS (чек-лист F-1…F-6) | док.6 §R1 |
| R2–R9 (все этапы реализации) | **NOT AUTHORIZED** — не начаты и не разрешены | ратификация §4; L-20; док.6 §0 |
| R6(a) — защищённые методы | **РАЗРЕШЕНО В ПРЕДЕЛАХ SCOPE**: ровно restore_records + register_slot_identity по утверждённым контрактам, без правок существующих строк | OD-NEW-3; док.4 §4/§5; док.6 §R6 — исполнение только при авторизованном достижении R6 |
| R8-A (process-kill fault injection) | методология утверждена (OD-NEW-5); исполнение — после авторизации цепочки этапов | док.6 §R8 |
| R8-B (real power-loss) | **владельческая процедура** на выделенном тестовом хранилище; GLM не проводит; без него R9 не принимается | OD-NEW-5; док.3 §7; BL-5 |
| Порядок запуска R2–R9 | поэтапный, линейный граф R2→R3→R4→R5→R6→R7→R8→R9 без объединения/перестановок; каждый запуск — отдельное явное разрешение владельца | док.6 «Граф зависимостей»; L-20 |
| Защищённые пакеты (Stage A, H2, H3, H5, H6, H7.0–H7.5, execution_audit_glue, risk_gate, decision_*, signal_interpretation, runtime_orchestration) | **НЕИЗМЕНЯЕМЫЕ**, кроме разрешённого scope R6(a) | док.6 §0 |
| Stage 0 (SAMSUNG_V4_STAGE_H7_6_PERSISTENCE/**), пакет Owner Ratification (SAMSUNG_V4_STAGE_H7_6_OWNER_RATIFICATION/**), FINAL_DOSSIER_AUDIT, корневой SHA256_MANIFEST.txt | **НЕИЗМЕНЯЕМЫЕ** | док.6 §0 |
| Ограничения §3 ратификации и L-1…L-22 | **ДЕЙСТВУЮТ на всех этапах** | документ 9 §3 |

## 3. Перечень файлов, которые будут затронуты

Единый разрешённый список (док.6 §0): новый пакет
`durable_persistence/**` и новые тесты
`verification/h7_6_<stage>/**` — НИЧЕГО сверх него.

| Этап | Файлы |
|---|---|
| R2 | `durable_persistence/platform/**` — примитив durable_write_once (CreateFileW(CREATE_NEW) → WriteFile с проверкой полноты записи → FlushFileBuffers → CloseHandle; GetVolumeInformation-проверка NTFS; retry/deadline-адаптер; классификация ошибок; запрет смешивания HANDLE/fd); `verification/h7_6_r2/**` — T-W1…T-W9 + fault-injection seam-тесты |
| R3 | `durable_persistence/storage/**` — StorageRoot, init_storage, open_storage, storage_format.json, discovery-инвентаризация; `verification/h7_6_r3/**` |
| R4 | `durable_persistence/flush/**` — SegmentStore, MetadataStore, AckStore, FlushCoordinator, VERIFY-0; `verification/h7_6_r4/**` |
| R5 | `durable_persistence/recovery/**` — алгоритм док.5 §3, гейты N0-N4, классификация N-01…N-17, BLOCKED-диагностика; `verification/h7_6_r5/**` |
| R6 | `durable_persistence/recovery/replay.py`; `verification/h7_6_r6/**`; + R6(a): ТОЛЬКО добавление публичных методов restore_records в ExecutionJournal/PositionJournal/AuditJournal и register_slot_identity в VPM (файлы защищённых пакетов — см. §4; без правки существующих строк) |
| R7 | `durable_persistence/recovery/crosslayer.py`; `verification/h7_6_r7/**` |
| R8 | `verification/h7_6_r8/**` — process-kill матрица R8-A + evidence-отчёт; R8-B — владельческая процедура (чек-лист док.3 §7), файлов GLM не создаёт |
| R9 | `verification/h7_6_r9/**` — энд-ту-энд, прогон RB-1…RB-7, acceptance-записи |

Каждая поставка сопровождается обновлением документационного пакета и
SHA256_MANIFEST.txt по установленной практике (ZIP с repo-relative
путями; без commit/push/PR).

## 4. Перечень защищённых контрактов, требующих изменения

По OD-NEW-3 — РОВНО ДВА, оба в рамках R6(a), оба «только добавление
публичного метода по утверждённому контракту»:

1. **restore_records** — контракт C-1 / документ 4 §4:
   * сигнатура:
     `restore_records(journal, records, *, expected_digest=None) -> None`;
   * семантика: восстановление записей на ПУСТОЙ журнал (непустой →
     RestoreRefusedError, никакого слияния); форма записи —
     8-полевая контрактная огибающая (record_index, kind, source,
     runtime_instance_id, event_time, payload, record_sha256,
     processing_timestamp); record_index строго смежный 0..n−1;
     record_sha256 пересчитывается и сверяется (несовпадение →
     RestoreDigestError); expected_digest — опциональная сверка
     journal.digest() после восстановления; deep-freeze;
     processing_timestamp принимается verbatim;
   * классы-цели (защищённые): ExecutionJournal
     (virtual_execution/journal.py), PositionJournal
     (virtual_position/journal.py), AuditJournal
     (audit_ledger/journal.py);
   * порядок: отдельный аудит + тесты + SHA-256-проверка защищённых
     файлов на каждую поставку; контроль git diff построчно — ровно
     добавленный метод, ноль правок существующих строк/формул.
2. **register_slot_identity** — контракт C-2 / документ 4 §5:
   * сигнатура:
     `register_slot_identity(vpm_view, *, runtime_instance_id, identity) -> None`;
   * семантика: публичная регистрация слота VPM по identity;
     SlotIdentity = {instrument_id, execution_run_id, stream_epoch,
     definition_sha256, profile_hash}; отказ на дубликат с РАЗНЫМ
     identity; идемпотентен на идентичный;
   * цель (защищённая): VPM — virtual_position/** (journal.py —
     PositionJournal; model.py — SlotIdentity; приватный
     _register_slot_identity в manager.py сохраняется как есть);
   * порядок: как в п.1.

ВСЕ остальные защищённые контракты, публичные API, схемы и логика —
БЕЗ ИЗМЕНЕНИЙ (запрещённый перечень док.6 §0; §10 ТЗ; ратификация
§2 OD-NEW-3).

## 5. Тестовый и SHA-256 план

### 5.1 Тестовый план (OD-NEW-5 ACCEPT)

* Стек: pytest; команда этапа:
  `python -m pytest verification/h7_6_<stage> -q`; без sleep/сетевых
  зависимостей (детерминированность B-2).
* Покрытие: 57 требований → тесты (документ 7); T-W1…T-W9 (док.3 §6);
  матрица состояний N-01…N-17 (док.2 §8/док.5 §3) — для каждого
  состояния синтезированное хранилище → РОВНО предсказанный исход
  (COMPLETE-граница или код BLOCKED); негативные тесты каждого класса
  (B-26N/B-28N/B-31N/B-32N/B-33N/B-34N/B-37N и журнальный словарь).
* R8-A: subprocess/TerminateProcess fault injection — kill в точках K
  по всем фазам цикла PJ→EJ→AJ→METADATA→ACK_COMMIT и на каждом шаге
  примитива (после CreateFileW, после WriteFile, после
  FlushFileBuffers, до/после CloseHandle); после каждого kill — запуск
  recovery и сверка исхода с N-01…N-17; каждая точка останова × ≥3
  повторов; исходы РОВНО матричные. Формулировка результата: успех
  R8-A — свидетельство потери процесса, НЕ durability и НЕ namespace
  durability (U9).
* R8-B: отдельная владельческая процедура реального power-loss
  (чек-лист док.3 §7) ТОЛЬКО на выделенном тестовом хранилище (без
  риска повреждения рабочих данных); результат — эмпирические
  свидетельства НА ПРОВЕРЕННОЙ КОНФИГУРАЦИИ (железо/диск/драйверы
  фиксируются в отчёте), НЕ универсальная гарантия для всех устройств
  NTFS; U9 остаётся UNPROVEN даже после успешного R8-B; без R8-B R9
  не принимается (BL-5/L-16).
* Stop-условия: любой отказ acceptance → этап не принят; rollback =
  удаление новых файлов этапа (без изменения чужих); любое
  расхождение фактов кода со спецификацией → stop + отчёт владельцу
  (не «тихая» правка).

### 5.2 SHA-256 план

* Манифест каждой поставки документации: SHA-256 по точным байтам
  (без нормализации LF/CRLF); собственный хеш манифеста в список не
  включается; независимая проверка `sha256sum -c`; манифест
  сопровождает ZIP-поставку (repo-relative пути, без wrapper-папки).
* Защищённые пакеты: перед каждым этапом фиксируется sha256
  защищённых пакетов; после этапа — byte-identical проверка (diff
  пуст), кроме разрешённого scope R6(a); для R6(a) — SHA-256-проверка
  защищённых файлов обязательна на каждую поставку (OD-NEW-3) вместе
  с построчным контролем git diff.
* Commit/push/PR не выполняются на любом шаге.

## 6. Подтверждение отсутствия изменений вне утверждённой области

Проверено фактически инструментами git на базе ратификации — commit
`5519addfb4affb3981186b42badec18cae19a1e0` (поставка Correction E,
загруженная владельцем):

* Изменённые файлы при регистрации ратификации — РОВНО пакет
  спецификации H7.6 (SAMSUNG_V4_STAGE_H7_6_IMPLEMENTATION_SPEC/):
  8 документов пакета (шапки/статусы; в док.4/5/6/8 — также отметки
  о решениях OD-NEW-1…5; в MASTER — матрица §11.5), 2 НОВЫХ документа
  (документ 9 — дословная запись ратификации; документ 10 — этот
  отчёт), SHA256_MANIFEST.txt (пересчёт на 10 документов).
* Вне указанной папки: 0 изменений (git status --porcelain по всему
  репозиторию, исключая папку — пусто).
* Production-код: 0 изменений. Тесты: 0 изменений. Файлы *.py в пакете
  спецификации: 0.
* Защищённые пакеты (Stage A, Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED,
  Samsung_V4_STAGE_H3, H5, H6, H7.0–H7.5, execution_audit_glue,
  risk_gate, decision_engine, decision_stream, signal_interpretation,
  runtime_orchestration, verification, virtual_position,
  virtual_execution, audit_ledger, virtual_position/manager.py),
  документы Stage 0 (SAMSUNG_V4_STAGE_H7_6_PERSISTENCE/**), пакет
  Owner Ratification (SAMSUNG_V4_STAGE_H7_6_OWNER_RATIFICATION/**),
  FINAL_DOSSIER_AUDIT, корневой SHA256_MANIFEST.txt: НЕ изменены.
* Commit/push/PR: не выполнялись. R2–R9: не начаты.

## 7. Статус

**H7.6 IMPLEMENTATION SPECIFICATION — OWNER RATIFIED WITH
LIMITATIONS — R2 NOT YET AUTHORIZED.**

Начало R2 допускается только после отдельного явного разрешения
владельца. Настоящий отчёт — предварительное условие (§4 ратификации),
не разрешение. R2–R9 остаются запрещёнными до явного разрешения.
Ограничения §3 ратификации и L-1…L-22 действуют в полном объёме на
всех этапах.
