# SAMSUNG V4 CORE — H7.6 — STAGE 0
# H7_6_ARCHITECTURE_OVERVIEW.md — ОБЗОР АРХИТЕКТУРЫ ДОЛГОВРЕМЕННОЙ
# ПЕРСИСТЕНТНОСТИ И ВОССТАНОВЛЕНИЯ ПОСЛЕ ПОЛНОГО ПЕРЕЗАПУСКА ПРОЦЕССА
# (DURABLE PERSISTENCE & PROCESS RESTART RECOVERY — ARCHITECTURE DESIGN)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Stage 0 — Architecture Research / Design Specification
**Базовый commit:** `709343c83c2d15b8b32f6d68782ddbf61826cffb` (main;
родитель `df677132911610bcc8135b3ab1e8f93274a5eac3` — результат
H7.4/H7.5 Integration Stage 4 «FULL EI-GATE ACCEPTANCE PROOFS»,
архитектурный аудит PASS). HEAD исполнителя РОВНО равен базовому
commit (проверено `git rev-parse HEAD`; `git log --oneline -2`).
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.
**Дата:** 2026-12-08.
**Статус:** ПРОЕКТ (DESIGN ONLY). Это архитектурное проектирование.
Production-код НЕ пишется, персистентность НЕ внедряется, существующие
компоненты НЕ изменяются. READY FOR H7.6 ARCHITECTURE AUDIT означает
готовность проекта к независимому аудиту, НЕ разрешение на реализацию.

---

## 0. НАЗНАЧЕНИЕ ДОКУМЕНТА

Этот документ — сводка архитектуры H7.6 и карта остальных документов
стадии. Полные контракты живут в профильных документах:

| Документ | Содержание |
|---|---|
| `STORAGE_DESIGN.md` | архитектура хранения: сегментное write-once хранилище, сравнение альтернатив, формат сегмента/метаданных |
| `JOURNAL_OWNERSHIP_AND_DATA_MODEL.md` | владельцы и форматы долговременных данных: EJ / PJ / AJ / recovery metadata; первичные источники и производные представления |
| `CRASH_CONSISTENCY_MATRIX.md` | 9 точек аварийного завершения × 5 обязательных вопросов |
| `RECOVERY_PROTOCOL.md` | протокол восстановления после полного перезапуска; E2/E4; порядок загрузки; гейты H76-C-* |
| `SNAPSHOT_AND_REPLAY_DESIGN.md` | роль снимков: внешний якорь и верификация, НЕ источник истины; replay поверх снимка |
| `SCHEMA_VERSIONING_AND_MIGRATION.md` | версионирование формата, обнаружение неизвестной версии, правила миграций |
| `FAILURE_AND_CORRUPTION_MATRIX.md` | 11 классов повреждений/несогласованности → поведение fail-closed |
| `RECOVERY_STATE_MACHINE.md` | машина состояний восстановления (10 состояний) |
| `SECURITY_AND_SAFETY_BOUNDARIES.md` | границы безопасности, угрозы, запреты |
| `OPEN_DECISIONS_AND_RISKS.md` | нерешённые вопросы, несовместимости, риски, расхождения документ↔код |
| `IMPLEMENTATION_ROADMAP.md` | поэтапный план будущей реализации (R0…R8), БЕЗ начала реализации |
| `ARCHITECTURE_AUDIT_REPORT.md` | самоаудит проекта: изученные источники, выбор, отклонённые альтернативы, подтверждения |

## 1. ЧТО ТАКОЕ H7.6 (ПОСТАВЛЕННАЯ ГРАНИЦА)

H7.6 — следующий архитектурный слой после H7.4/H7.5 интеграции. Его
назначение (ТЗ §1):

* долговременное хранение критически важных журналов;
* восстановление состояния после полного завершения процесса;
* обнаружение повреждения, потери или несогласованности сохранённых
  данных;
* безопасное продолжение работы после успешного восстановления;
* сохранение идентичности и целостности исторических записей.

H7.6 — **внешний слой-обёртка** (прецедент: `execution_audit_glue/`,
Stage 3). Он НЕ входит ни в один защищённый пакет и импортирует их
ТОЛЬКО через публичные API. Наследуемые ратифицированные требования к
адаптерам H7.6 (DOWNSTREAM_INTEGRATION §5 H7.3.4 / H7.4):

1. экспорт/восстановление ТОЛЬКО через публичные API журналов
   (`all_records()`, `digest()`, `verify_*()`, `recover()`,
   `state_snapshot()`);
2. write-once файлы с `content_sha256` (прецеденты [ФАКТ]
   `validators/persistence.py`; `run_registry.py` save/load);
3. восстановимость бит-в-бит: chain + genesis + run_identity
   достаточны для полной верификации восстановленной chain;
4. checkpoint-записи — внешние якоря для верификации без полного
   replay (OD-11);
5. персистентность НЕ входит в identity-хеши (V-9=B, PD-19).

## 2. ИСХОДНЫЙ ФАКТ: ВЕСЬ H-КОНВЕЙЕР — IN-MEMORY

Проверено сканированием всего репозитория на baseline `709343c`
(см. `ARCHITECTURE_AUDIT_REPORT.md` §4): production-код всех
H-пакетов (`decision_stream`, `signal_interpretation`, `risk_gate`,
`decision_engine`, `virtual_position`, `virtual_execution`,
`audit_ledger`, `execution_audit_glue`, `runtime_orchestration`) не
выполняет ни дискового, ни сетевого I/O. Все журналы — in-memory
списки deep-frozen отображений:

* `ExecutionJournal._records` (virtual_execution/journal.py:53);
* `PositionJournal._records` (virtual_position/journal.py:62);
* `AuditJournal` (audit_ledger/journal.py);
* `ReaderJournal` / `SignalJournal` / `RiskJournal` /
  `DecisionJournal` (вышестоящие слои).

Единственный принятый durable-примитив — H.2
`validators/persistence.py` (`write_document_once`: существующий
каталог, запрет перезаписи, tempfile в том же каталоге + `os.fsync` +
`os.replace`; `stamp_document`/`verify_document_stamp` — штамп
`content_sha256`; `load_json_file`). Он уже используется факультативными
владельческими helpers (`run_registry.save_directory/load_directory`,
`SnapshotStore`, `SelectionLogStore`), но НИ ОДИН production-поток
H-конвейера его не вызывает.

Ключевые записи журналов уже являются canonical-JSON-безопасными
(append проходит через `jsonable_copy` + `deep_freeze`; NaN/Infinity
отклоняются), поэтому долговременное хранение возможно БЕЗ какой-либо
перепаковки и БЕЗ изменения формул identity/digest.

## 3. ГЛАВНОЕ АРХИТЕКТУРНОЕ РЕШЕНИЕ

**H7.6 = сегментное write-once хранилище канонических JSON-документов
с штампами `content_sha256` + протокол восстановления, который
ПОЛНОСТЬЮ переиспользует уже ратифицированные recovery-механики
принятых слоёв (PD-13 replay, K2a/ED-29/ED-30/ED-31, дедуп Ledger,
reconcile), добавляя ТОЛЬКО: (а) долговременное хранение verbatim-
записей, (б) порядок сброса (flush ordering), (в) загрузку/верификацию
при старте, (г) recovery metadata для невосстановимых из журналов
данных (slot identities, якоря конфигурационной идентичности).**

H7.6 НЕ изобретает новых recovery-семантик. Окна аварийного завершения
между журналами спроектированы ТАК, чтобы они совпадали с уже
классифицированными состояниями существующего протокола
`RecoverySession` (E1/E2/E3/E4/E6, Outcomes 1/2/3) — см.
`CRASH_CONSISTENCY_MATRIX.md`.

Три долговременных журнала (первичные источники истины):

| Идентификатор | Слой | Роль |
|---|---|---|
| `EXECUTION_JOURNAL` (EJ) | H7.5 | восстановление движка; источник доставки glue; audit-источник слоя EXECUTION |
| `POSITION_JOURNAL` (PJ) | H7.3.1 | восстановление VPM (positions, watermarks, epoch anchors) |
| `AUDIT_JOURNAL` (AJ) | H7.4 | восстановление AuditLedger (chain от genesis, реестры дедупа и LEDGER-операций) |

Upstream-журналы (Reader/Signal/Risk/Decision) НЕ персистентятся в v1
H7.6 — обоснование и риск в `JOURNAL_OWNERSHIP_AND_DATA_MODEL.md` §6
и `OPEN_DECISIONS_AND_RISKS.md`.

## 4. КЛЮЧЕВЫЕ ИНВАРИАНТЫ ХРАНИЛИЩА (H76-DV-*)

| ID | Инвариант | Обоснование |
|---|---|---|
| H76-DV-1 | Порядок сброса цикла: EJ → PJ → AJ → metadata. Долговременное PJ-переход-содержимое никогда не обгоняет долговременный EJ; AJ никогда не обгоняет EJ | делает все межжурнальные окна аварийного завершения разрешимыми существующим протоколом RecoverySession/E1–E6 (см. CRASH_CONSISTENCY_MATRIX, точки 4–5) |
| H76-DV-2 | Write-once: сегменты, metadata, снимки пишутся РОВНО один раз (tempfile + fsync + os.replace; перезапись запрещена) | прецедент H2 persistence.py; «изменение задним числом не может быть скрыто» |
| H76-DV-3 | Записи сохраняются и восстанавливаются VERBATIM (все поля, включая record_sha256 и processing_timestamp); записи НЕ пересчитываются, НЕ пересортируются, НЕ дописываются | §5.5 «Исторические записи не переписываются»; verbatim-обязательство glue |
| H76-DV-4 | Flush выполняется ТОЛЬКО в точке согласованности (CP): glue READY и последняя сверка RECONCILED; recovery-сессия закрыта; VPM/движок/Ledger RECOVERED | сужает класс окон до классифицированных E1–E6 |
| H76-DV-5 | Glue-watermark НЕ персистентится (восстанавливается полным replay + dedup при первом deliver()) | EI-T1b=A: watermark — состояние glue, НЕ источник истины; replay доказан EI-GATE-6 |
| H76-DV-6 | Никакой авто-коррекции: повреждение/несогласованность → RECOVERY_BLOCKED (или QUARANTINED-аналог), диагностика владельцу; сортировка для сокрытия ошибки, дописывание, «тихий ремонт» запрещены | §5.9; PD-13; AL-TF-серия |
| H76-DV-7 | Identity-хеши источников НЕ включают ничего из storage-уровня (имена файлов, штампы, метки времени записи) | V-9=B/PD-19; storage-штампы — собственный уровень хранилища, версионируемый отдельно |
| H76-DV-8 | RESET/epoch границы сохраняются: журналы НИКОГДА не усечены (в т.ч. по RESET — DC-2(б), journal.py:46-50/19-22); эпохи живут в payload-якорях | сохранение идентичности исторических записей |

## 5. ПРОТОКОЛ ВОССТАНОВЛЕНИЯ — КРАТКО

Полная версия: `RECOVERY_PROTOCOL.md`. Машина состояний:
`RECOVERY_STATE_MACHINE.md`. Суть:

```
STARTUP → STORAGE_DISCOVERY → FORMAT_VALIDATION → INTEGRITY_VALIDATION
       → JOURNAL_RECONSTRUCTION (восстановление EJ/PJ/AJ в объекты + engine.recover())
       → POSITION_RECONSTRUCTION (slot re-registration + vpm.recover())
       → AUDIT_RECONSTRUCTION (ledger.recover(), chain от genesis)
       → CROSS_LAYER_VERIFICATION (coordinator replay → RECONCILED; verify_chain;
          EJ↔PJ связность; RecoverySession по незавершённым fill'ам: E1–E6/K2a)
       → RECOVERY_COMPLETE | RECOVERY_BLOCKED
```

Переход RECOVERY_BLOCKED → RECOVERY_COMPLETE запрещён (ТЗ §6).
Восстановление идемпотентно: прерванный recovery не оставляет
долговременных следов, кроме легитимных журнальных записей
(`recovery_ack`, `position_recovery_completed`, Outcome-записи), и
безопасно повторяется с нуля.

E2/E4 после перезапуска обрабатываются РОВНО ратифицированным
протоколом: E2 → РОВНО семь шагов K2a (ED-30, РОВНО ОДИН глобальный
`vpm.recover()` на сессию); E4 → Outcome 3 EXECUTION_BLOCKED, НИ
re-delivery ResetNotice, НИ реконструкция через VPM recover (ED-29).
Правила ED-29/ED-30/ED-31 и K2a НЕ меняются. Повторное применение Fill
или повторное создание виртуальной позиции из-за ошибочного replay
исключается механизмами принятых слоёв: реестр state_registry VPM
(PD-17), `is_applied()`/`transition_for()`, дедуп-ключ движка
`(rid, stream_epoch, decision_sha256)`, дедуп Ledger
`(layer, record_sha256)`, K2a-перепроверка перед ack.

## 6. СНАПШОТЫ — КРАТКО

Полная версия: `SNAPSHOT_AND_REPLAY_DESIGN.md`. Решение: снимки
НУЖНЫ, но ТОЛЬКО как (а) внешний якорь Ledger (`ledger_chain_checkpoint`
— OD-11, существующий публичный API) и (б) документ верификации VPM
(`VirtualPositionManager.state_snapshot()` — детерминированный JSON,
write-once в хранилище). Снимок НЕ источник восстановления (PD-13/I-6:
«H3 snapshot не источник/доказательство»), НЕ подменяет журнал, НЕ
скрывает потери: каждый снимок привязан к digest'ам трёх журналов на
момент CP, и любое расхождение при replay → fail-closed.

## 7. ВЕРСИОНИРОВАНИЕ — КРАТКО

Полная версия: `SCHEMA_VERSIONING_AND_MIGRATION.md`. Целочисленные
версии `storage_schema_version` / `segment_schema_version` /
`meta_schema_version` (старт с 1). Неизвестная версия → RECOVERY_BLOCKED
(UNSUPPORTED_SCHEMA_VERSION). Миграции НЕ переписывают историю:
миграция = новые сегменты в новой версии + metadata-связь со старым
поколением; старые сегменты остаются verbatim. Формулы identity/digest
источников миграциям НЕ подлежат никогда.

## 8. FAIL-CLOSED — КРАТКО

Полная версия: `FAILURE_AND_CORRUPTION_MATRIX.md`. 11 обязательных
классов (повреждённая запись; неверный digest; пропущенный индекс;
дублированная запись; неверный порядок; несовместимый snapshot; потеря
части журнала; несогласованность EJ/PJ; несогласованность Audit Ledger;
неизвестная версия формата; неполное завершение предыдущего recovery)
→ закрытый словарь причин блокировки H76-B-*, терминальный
RECOVERY_BLOCKED для данного запуска, диагностика владельцу.

Отдельно различаются: **потеря хвоста** (краш до flush — легальная
граница durable-мира; записи за ней отсутствуют честно и НЕ
восстанавливаются/НЕ выдумываются) и **потеря середины** (дыра между
сегментами — повреждение/потеря → RECOVERY_BLOCKED).

## 9. ЧЕГО H7.6 НЕ ДЕЛАЕТ (ГРАНИЦЫ)

* НЕ изменяет production-код Stage A, H2, H3, H5, H6, H7.0, H7.1,
  H7.2.5, H7.3.1, H7.4, H7.5, execution_audit_glue (ТЗ §2);
* НЕ исправляет обнаруженные недостатки существующих слоёв
  (расхождения зафиксированы в `OPEN_DECISIONS_AND_RISKS.md` §8);
* НЕ включает `execution_enabled`, НЕ создаёт runtime entry points,
  Telegram-команды, брокерские подключения, автоматическую торговую
  логику (ТЗ §9);
* НЕ персистентит glue-watermark, НЕ создаёт атомарную транзакцию
  EJ↔PJ↔AJ (не заявляется и не имитируется; согласование — replay +
  дедуп + reconcile, как в Stage 3);
* НЕ закрывает PI-2 (глобальный порядок EJ↔PJ — NOT COVERED) и H5
  singleton-run equivalence (NOT PROVEN) — см. §11;
* НЕ начинает реализацию (Stage 0 — только проектирование).

## 10. ПОРЯДОК БУДУЩЕЙ РЕАЛИЗАЦИИ — КРАТКО

Полная версия: `IMPLEMENTATION_ROADMAP.md`. Восемь этапов:
R0 ратификация контрактов → R1 storage abstraction → R2 restore-API
журналов (требует ратификации владельца — БЕЗ неё полная реализация
БЛОКИРОВАНА) → R3 durable journals → R4 snapshot/replay → R5 recovery
engine → R6 cross-layer verification → R7 crash-injection tests →
R8 full restart acceptance gate. Каждый этап: границы изменения,
зависимости, обязательные тесты, acceptance criteria, условия
остановки, перечень защищённых компонентов.

## 11. ОБЯЗАТЕЛЬНЫЕ НАСЛЕДУЕМЫЕ ОГРАНИЧЕНИЯ (НЕ ЗАКРЫВАЮТСЯ H7.6)

* **PI-2 global EJ↔PJ ordering — NOT COVERED** (GATE9_TO_INTEGRATION_GAP
  §2.1): H7.6 сохраняет дословную формулировку; связность EJ↔PJ в
  H7.6 проверяется на уровне СОДЕРЖАТЕЛЬНЫХ якорей (гейт H76-C-5:
  каждый durable PJ state-changing переход имеет EJ fill_created-якорь),
  что НЕ является доказательством глобального межжурнального порядка и
  НЕ маскируется под его закрытие.
* **H5 singleton-run equivalence — NOT PROVEN** (TOBL-гейты не пройдены).
* **Атомарность EJ↔Audit Ledger — ОТСУТСТВУЕТ и не заявляется**
  (FAILURE_AND_RECOVERY_MATRIX, сценарий 15(в)); H7.6 не добавляет
  транзакционность между независимыми журналами — только порядок сброса
  + восстановимость.
* **EI-T1b=A**: watermark остаётся in-memory состоянием glue; H7.6 его
  не персистентит (H76-DV-5).

## 12. БЕЗОПАСНОСТЬ

Все пять верхнеуровневых ограничений сохраняются дословно: READ ONLY
DATA; RESEARCH ONLY; VIRTUAL EXECUTION ONLY; NO LIVE ORDERS; NO REAL
MONEY; NO BROKER EXECUTION. Дополнительно: NO AUTOMATIC EXECUTION
ACTIVATION. Хранилище — только локальная файловая система, только
явно переданные пути, без сети/окружения/секретов/субпроцессов/потоков.
Полная модель: `SECURITY_AND_SAFETY_BOUNDARIES.md`.
