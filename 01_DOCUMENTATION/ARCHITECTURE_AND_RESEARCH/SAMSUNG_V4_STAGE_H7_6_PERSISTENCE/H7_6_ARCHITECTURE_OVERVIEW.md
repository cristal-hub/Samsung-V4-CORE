# SAMSUNG V4 CORE — H7.6 — STAGE 0 — CORRECTION A
# H7_6_ARCHITECTURE_OVERVIEW.md — ОБЗОР АРХИТЕКТУРЫ ДОЛГОВРЕМЕННОЙ
# ПЕРСИСТЕНТНОСТИ И ВОССТАНОВЛЕНИЯ ПОСЛЕ ПОЛНОГО ПЕРЕЗАПУСКА ПРОЦЕССА
# (DURABLE PERSISTENCE & PROCESS RESTART RECOVERY — ARCHITECTURE DESIGN,
#  ИСПРАВЛЕННАЯ РЕДАКЦИЯ CORRECTION A)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Stage 0 — Architecture Research / Design Specification —
**CORRECTION A** (исправление архитектурных противоречий, выявленных
аудитом Stage 0; общая концепция сохранена)
**Базовый commit:** `0d29299fd57bbbe8eeb6bfd1f3908dadf1aebe46` (main;
родитель `709343c83c2d15b8b32f6d68782ddbf61826cffb` — исходная поставка
Stage 0; production-код между `709343c` и `0d29299f` НЕ изменялся —
коммит `0d29299f` добавляет в репозиторий только саму документацию
Stage 0, проверено `git diff --stat 709343c 0d29299f`: 14 файлов
документации, 0 файлов кода). HEAD исполнителя РОВНО равен базовому
commit (проверено `git rev-parse HEAD` в рабочем дереве baseline).
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.
**Дата:** 2026-12-08.
**Статус:** ПРОЕКТ (DESIGN ONLY — CORRECTION A). Это архитектурное
проектирование. Production-код НЕ пишется, персистентность НЕ
внедряется, существующие компоненты НЕ изменяются.
READY FOR H7.6 CORRECTION A AUDIT означает готовность исправленного
проекта к независимому аудиту, НЕ разрешение на реализацию.

---

## 0. ЧТО ИСПРАВЛЯЕТ CORRECTION A — СВОДКА И CHANGELOG

Полный перечень исправленных решений — раздел
«CORRECTION A — CHANGELOG» в `ARCHITECTURE_AUDIT_REPORT.md` §0. Сводка:

| ID | Противоречие Stage 0 | Исправление Correction A |
|---|---|---|
| CA-1 (Correction A ТЗ §3) | H76-DV-1 задавал порядок сброса EJ → PJ → AJ и инвариант «долговременный PJ-переход подразумевает долговременный EJ-якорь». Фактический порядок операций РОВНО обратный для пары (PJ transition, EJ fill_applied): `vpm.apply()` пишет PJ-переход ДО `engine.confirm_fill_applied()` [ФАКТ composition.py:597-632]. Порядок EJ→PJ порождал бы долговременное окно «EJ fill_applied есть, PJ-перехода нет» — неразрешимое (EXG-3 прямое направление нарушено; позицию запрещено восстанавливать «как применённую» без PJ-перехода) | Ревизия H76-DV-1: порядок фаз flush-цикла зеркалирует ратифицированный порядок операций — EJ-prefix → PJ → EJ-suffix(fill_applied) → AJ → metadata-ack (STORAGE_DESIGN §3.3; CRASH_CONSISTENCY_MATRIX §2) |
| CA-2 (Correction B ТЗ §4) | Гейт H76-C-5 требовал EJ `fill_created`-якорь для КАЖДОГО state-changing PJ-перехода, включая RESET_CLEARING. Фактический контракт: RESET_CLEARING несёт СИНТЕТИЧЕСКИЙ decision_sha256 = `reset_clearing_decision_key(rid, epoch_after)` [ФАКТ canonical.py:113-123] и никогда не имеет fill_created; требовать его — гарантированный ложный отказ | Разделение проверки на классы: H76-C-5a (FILL: OPENED/CLOSED), H76-C-5b (RESET_CLEARING — reset-свидетельства), H76-C-5c (диагностические kinds — без EJ-свидетельств); синтетический ключ НЕ связывается с fill_created (RECOVERY_PROTOCOL §8; CROSS-ТАБЛИЦЫ §8.1-8.2) |
| CA-3 (Correction C ТЗ §5) | Проверка EJ↔PJ была односторонней (PJ → EJ-якорь); EXG-3 использован не полностью | Двусторонняя сверка: таблица PJ-kind → EJ-evidence и таблица EJ-kind → PJ-evidence (RECOVERY_PROTOCOL §8.1/8.2); EXG-3 сохранён как обязательный ориентир в его полной (двусторонней) семантике [ФАКТ RECOVERY_AND_RESET_PROTOCOL H7.5 §4 п.3] |
| CA-4 (Correction D ТЗ §6) | Stage 0 трактовал metadata как «вспомогательную бухгалтерию»: сегмент без metadata «остаётся валидным и восстанавливаемым», повреждение штампа metadata → «используется предыдущая валидная». Это допускало fallback, скрывающий потерю уже записанных сегментов, и не определяло «последний подтверждённый durable sequence» | Metadata-ack = точка durable-подтверждения (H76-DV-9, новый инвариант): логическая durable-история = РОВНО сегменты, на которые ссылается последняя ЦЕЛАЯ metadata; fallback — ТОЛЬКО при отсутствующем файле metadata (окно «краш до ack») и ТОЛЬКО после полной верификации всей предыдущей истории; повреждённый штамп/цепочка/ссылка на отсутствующий сегмент → RECOVERY_BLOCKED (JOURNAL_OWNERSHIP §5.3; STORAGE_DESIGN §3.5; FAILURE §3.1 ревизия) |
| CA-5 (Correction E ТЗ §7) | Матрица crash-точек Stage 0 (9 точек) анализировала межжурнальные окна в терминах порядка записи сегментов как ДОЛГОВРЕМЕННЫХ состояний и не покрывала RESET/E2/E4/reconciliation-окна | Полная ревизия: 19 обязательных сценариев × 7 обязательных полей (durable facts; EJ; PJ; AJ; разрешено; запрещено; итоговое состояние) — CRASH_CONSISTENCY_MATRIX (полностью переписан) |

Наследуется из Stage 0 БЕЗ изменений (проверено — не противоречит
исправлениям): вариант хранения A (сегментное write-once хранилище
канонического JSON с content_sha256), verbatim-принцип записей
(H76-DV-3), отказ от SQLite/снимков-как-источника/бинарных форматов,
не-персистентность glue-watermark (H76-DV-5), ten-state recovery
машина, восемь стадий roadmap, ограничения PI-2 NOT COVERED и H5 NOT
PROVEN, верхнеуровневые ограничения безопасности.

## 0.1. НАЗНАЧЕНИЕ ДОКУМЕНТА

Этот документ — сводка архитектуры H7.6 (ревизия Correction A) и карта
остальных документов стадии. Полные контракты живут в профильных
документах:

| Документ | Содержание |
|---|---|
| `STORAGE_DESIGN.md` | архитектура хранения: сегментное write-once хранилище, сравнение альтернатив, формат сегмента, фазы flush-цикла (ревизия Correction A), metadata-ack (Correction D) |
| `JOURNAL_OWNERSHIP_AND_DATA_MODEL.md` | владельцы и форматы долговременных данных: EJ / PJ / AJ / recovery metadata; первичные источники и производные представления; классификация EJ-записей prefix/suffix (Correction A) |
| `CRASH_CONSISTENCY_MATRIX.md` | 19 сценариев аварийного завершения × 7 обязательных полей (Correction E; ревизия Correction A) |
| `RECOVERY_PROTOCOL.md` | протокол восстановления после полного перезапуска; двусторонняя сверка EJ↔PJ (Correction C); RESET-матрица (Correction B); E2/E4; гейты H76-C-* |
| `SNAPSHOT_AND_REPLAY_DESIGN.md` | роль снимков: внешний якорь и верификация, НЕ источник истины; привязка к подтверждённой границе |
| `SCHEMA_VERSIONING_AND_MIGRATION.md` | версионирование формата, обнаружение неизвестной версии, правила миграций |
| `FAILURE_AND_CORRUPTION_MATRIX.md` | классы повреждений/несогласованности → поведение fail-closed; уточнённые коды B-16/B-21/B-22 (Corrections B/C/D) |
| `RECOVERY_STATE_MACHINE.md` | машина состояний восстановления (10 состояний) |
| `SECURITY_AND_SAFETY_BOUNDARIES.md` | границы безопасности, угрозы, запреты |
| `OPEN_DECISIONS_AND_RISKS.md` | нерешённые вопросы, несовместимости, риски, расхождения документ↔код; новые OD Correction A |
| `IMPLEMENTATION_ROADMAP.md` | поэтапный план будущей реализации (R0…R8), БЕЗ начала реализации |
| `ARCHITECTURE_AUDIT_REPORT.md` | самоаудит + CORRECTION A — CHANGELOG + отчёт по 10 обязательным пунктам ТЗ §14 |

## 1. ЧТО ТАКОЕ H7.6 (ПОСТАВЛЕННАЯ ГРАНИЦА)

H7.6 — следующий архитектурный слой после H7.4/H7.5 интеграции. Его
назначение:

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

Проверено сканированием репозитория на baseline `709343c` и
подтверждено на baseline `0d29299f` (production-код идентичен — см.
шапку): production-код всех H-пакетов (`decision_stream`,
`signal_interpretation`, `risk_gate`, `decision_engine`,
`virtual_position`, `virtual_execution`, `audit_ledger`,
`execution_audit_glue`, `runtime_orchestration`) не выполняет ни
дискового, ни сетевого I/O. Все журналы — in-memory списки deep-frozen
отображений:

* `ExecutionJournal._records` (virtual_execution/journal.py:53);
* `PositionJournal._records` (virtual_position/journal.py:62);
* `AuditJournal` (audit_ledger/journal.py);
* `ReaderJournal` / `SignalJournal` / `RiskJournal` /
  `DecisionJournal` (вышестоящие слои).

Единственный принятый durable-примитив — H.2
`validators/persistence.py` (`write_document_once`: существующий
каталог, запрет перезаписи, tempfile в том же каталоге + `os.fsync` +
`os.replace`; `stamp_document`/`verify_document_stamp` — штамп
`content_sha256`; `load_json_file`).

Ключевые записи журналов уже являются canonical-JSON-безопасными
(append проходит через `jsonable_copy` + `deep_freeze`; NaN/Infinity
отклоняются), поэтому долговременное хранение возможно БЕЗ какой-либо
перепаковки и БЕЗ изменения формул identity/digest.

## 3. ГЛАВНОЕ АРХИТЕКТУРНОЕ РЕШЕНИЕ (сохранено, уточнено Correction A)

**H7.6 = сегментное write-once хранилище канонических JSON-документов
с штампами `content_sha256` + протокол восстановления, который
ПОЛНОСТЬЮ переиспользует уже ратифицированные recovery-механики
принятых слоёв (PD-13 replay, K2a/ED-29/ED-30/ED-31, дедуп Ledger,
reconcile), добавляя ТОЛЬКО: (а) долговременное хранение verbatim-
записей, (б) порядок сброса, ЗЕРКАЛЯЩИЙ фактический порядок операций
(Correction A), (в) metadata-ack как точку durable-подтверждения
(Correction D), (г) загрузку/верификацию при старте, (д) recovery
metadata для невосстановимых из журналов данных (slot identities,
якоря конфигурационной идентичности).**

H7.6 НЕ изобретает новых recovery-семантик. Классифицированные
состояния аварийного завершения отображаются на уже ратифицированные
состояния существующего протокола `RecoverySession`
(E1/E2/E3/E4/E6, Outcomes 1/2/3) — см. `CRASH_CONSISTENCY_MATRIX.md`.

Три долговременных журнала (первичные источники истины):

| Идентификатор | Слой | Роль |
|---|---|---|
| `EXECUTION_JOURNAL` (EJ) | H7.5 | восстановление движка; источник доставки glue; audit-источник слоя EXECUTION |
| `POSITION_JOURNAL` (PJ) | H7.3.1 | восстановление VPM (positions, watermarks, epoch anchors) |
| `AUDIT_JOURNAL` (AJ) | H7.4 | восстановление AuditLedger (chain от genesis, реестры дедупа и LEDGER-операций) |

Upstream-журналы (Reader/Signal/Risk/Decision) НЕ персистентятся в v1
H7.6 — обоснование и риск в `JOURNAL_OWNERSHIP_AND_DATA_MODEL.md` §6
и `OPEN_DECISIONS_AND_RISKS.md`.

### 3.1 ФАКТИЧЕСКИЙ ПОРЯДОК ОПЕРАЦИЙ (фундамент Correction A)

Доказано по исходникам baseline `0d29299f` (полное доказательство —
`ARCHITECTURE_AUDIT_REPORT.md` §4.1):

* **Fill-цикл (окно исполнения):** `engine.fill_outstanding_orders()`
  аппендит EJ `order_created` (при создании ордера) и EJ `fill_created`
  [ФАКТ engine.py:1875-1899]; затем glue `_execute_apply()` вызывает
  `vpm.apply(...)` — **PJ-переход (OPENED/CLOSED) записывается РАНЬШЕ**
  [ФАКТ composition.py:607], и только после верификации якорей
  перехода движок аппендит EJ `fill_applied` с 10-полевым
  `transition_binding` [ФАКТ composition.py:624; engine.py:2182-2187].
  **Фактический порядок: PJ transition → EJ fill_applied.**
  `confirm_fill_applied` допускает ТОЛЬКО state-changing переходы
  kind ∈ {OPENED, CLOSED} [ФАКТ engine.py:2160-2167] — EJ
  `fill_applied` никогда не ссылается на RESET_CLEARING.
* **RESET-протокол:** шаги 1-3 движок (EJ `order_cancelled` per
  PENDING-ордер [ФАКТ engine.py:2265-2277], затем сводная EJ
  `reset_cancelled` [ФАКТ engine.py:2303-2322]) — ДО шага 4
  `vpm.on_reset` (glue, composition.py:730→744), который аппендит в PJ
  СНАЧАЛА `position_reset_observation` [ФАКТ manager.py:1264-1278],
  ЗАТЕМ `RESET_CLEARING` (только при открытой позиции; флаг
  `position_cleared` в payload наблюдения — дискриминатор)
  [ФАКТ manager.py:1281-1284]; затем шаг 5 `verify_reset_consistency`
  (composition.py:752).

Из этого факта следует ВСЯ ревизия flush-порядка (§4, H76-DV-1 rev. A)
и классификация cross-journal проверки (Correction B/C).

## 4. КЛЮЧЕВЫЕ ИНВАРИАНТЫ ХРАНИЛИЩА (H76-DV-*)

| ID | Инвариант | Обоснование |
|---|---|---|
| H76-DV-1 (rev. A — Correction A) | Порядок фаз flush-цикла ЗЕРКАЛИТ фактический порядок операций: **(1) EJ-prefix** (EJ-записи без transition_binding: order_created, fill_created, order_cancelled, reset_cancelled, fill_voided, order_not_created, recovery_ack, execution_blocked, execution_protocol_violation, execution_evaluation_error) → **(2) PJ** (все записи) → **(3) EJ-suffix** (EJ-записи с transition_binding: РОВНО fill_applied, штатный и recovery-вариант) → **(4) AJ** → **(5) metadata-ack**. Инварианты направления: долговременный EJ fill_applied никогда не появляется без своего долговременного PJ-перехода; долговременный PJ FILL-переход (OPENED/CLOSED) никогда не появляется без своего долговременного EJ fill_created; AJ никогда не обгоняет EJ | пара (PJ transition → EJ fill_applied) пишется движком именно в таком порядке [ФАКТ composition.py:607→624]; fill_created (prefix-класс) всегда предшествует PJ-переходу в памяти того же цикла — порядок фаз воспроизводит это в durable-мире; все промежуточные состояния частично завершённых фаз классифицированы и не содержат EXG-3-противоречий (CRASH_CONSISTENCY_MATRIX §2.2) |
| H76-DV-2 | Write-once: сегменты, metadata, снимки пишутся РОВНО один раз (tempfile + fsync + os.replace + dir-fsync; перезапись запрещена) | прецедент H2 persistence.py; «изменение задним числом не может быть скрыто» |
| H76-DV-3 | Записи сохраняются и восстанавливаются VERBATIM (все поля, включая record_sha256 и processing_timestamp); записи НЕ пересчитываются, НЕ пересортируются, НЕ дописываются; фазовое разбиение EJ на prefix/suffix — РАЗБИЕНИЕ ПО СЕГМЕНТАМ, НЕ изменение порядка записей журнала | §5.5 «Исторические записи не переписываются»; конкатенация prefix+suffix воспроизводит точный порядок record_index |
| H76-DV-4 | Flush выполняется ТОЛЬКО в точке согласованности (CP — JOURNAL_OWNERSHIP §7): glue READY и последняя сверка RECONCILED; recovery-сессия закрыта; VPM/движок/Ledger RECOVERED; все фазы одного цикла пишут из ОДНОГО snapshot'а состояния CP | сужает класс состояний до классифицированных; snapshot-основа исключает смешение поколений |
| H76-DV-5 | Glue-watermark НЕ персистентится (восстанавливается полным replay + dedup при первом deliver()) | EI-T1b=A: watermark — состояние glue, НЕ источник истины; replay доказан EI-GATE-6 |
| H76-DV-6 | Никакой авто-коррекции: повреждение/несогласованность → RECOVERY_BLOCKED, диагностика владельцу; сортировка для сокрытия ошибки, дописывание, «тихий ремонт» запрещены | §5.9; PD-13; AL-TF-серия |
| H76-DV-7 | Identity-хеши источников НЕ включают ничего из storage-уровня (имена файлов, штампы, метки времени записи) | V-9=B/PD-19; storage-штампы — собственный уровень хранилища |
| H76-DV-8 | RESET/epoch границы сохраняются: журналы НИКОГДА не усечены (DC-2(б)); эпохи живут в payload-якорях; синтетический decision-ключ RESET_CLEARING — часть существующего контракта, НЕ новый identity contract | сохранение идентичности исторических записей |
| H76-DV-9 (НОВЫЙ — Correction D) | **Metadata-ack — единственная точка durable-подтверждения.** Логическая durable-история = РОВНО сегменты, на которые ссылается последняя ЦЕЛАЯ metadata-цепочка (определение целостности — JOURNAL_OWNERSHIP §5.3). Сегменты вне этой ссылки = неподтверждённый хвост: НЕ загружаются в логическую историю, НЕ удаляются, попадают в diagnostics. Порядок metadata определяется ТОЛЬКО полным flush_generation из содержимого; системное время/mtime НИКОГДА не используются как доказательство порядка | Correction D ТЗ §6: «нельзя автоматически принимать более старое metadata как доказательство корректности всего хранилища»; «если невозможно доказать полноту и целостность durable history — RECOVERY_BLOCKED» |

## 5. ПРОТОКОЛ ВОССТАНОВЛЕНИЯ — КРАТКО

Полная версия: `RECOVERY_PROTOCOL.md`. Машина состояний:
`RECOVERY_STATE_MACHINE.md`. Суть:

```
STARTUP → STORAGE_DISCOVERY (определение подтверждённой границы
          metadata-ack; orphan-хвост — в diagnostics)
        → FORMAT_VALIDATION → INTEGRITY_VALIDATION
        → JOURNAL_RECONSTRUCTION (инжекция ТОЛЬКО подтверждённых
          verbatim-сегментов в EJ/PJ/AJ + engine.recover())
        → POSITION_RECONSTRUCTION (slot re-registration + vpm.recover();
          позиционное состояние — РОВНО из PJ)
        → AUDIT_RECONSTRUCTION (ledger.recover(), chain от genesis)
        → CROSS_LAYER_VERIFICATION (coordinator replay → RECONCILED;
          verify_chain; ДВУСТОРОННЯЯ классифицированная сверка EJ↔PJ
          H76-C-5a/5b/5c — Correction C; RESET-матрица — Correction B;
          RecoverySession по незавершённым fill'ам: E1–E6/K2a)
        → RECOVERY_COMPLETE | RECOVERY_BLOCKED
```

Переход RECOVERY_BLOCKED → RECOVERY_COMPLETE запрещён. Восстановление
идемпотентно: прерванный recovery не оставляет долговременных следов,
кроме легитимных журнальных записей (`recovery_ack`,
`position_recovery_completed`, Outcome-записи), и безопасно повторяется
с нуля.

Восстановление позиционного состояния ТОЛЬКО по EJ и исполнительного
состояния ТОЛЬКО по PJ ЗАПРЕЩЕНЫ: движок восстанавливается РОВНО
replay собственного EJ (ED-11), VPM — РОВНО replay собственного PJ
(PD-13), затем двусторонняя сверка доказывает согласованность; RECOVERY
_COMPLETE объявляется ТОЛЬКО после успешной двусторонней проверки EJ/PJ
и проверки Audit Ledger.

E2/E4 после перезапуска обрабатываются РОВНО ратифицированным
протоколом: E2 → РОВНО семь шагов K2a (ED-30, РОВНО ОДИН глобальный
`vpm.recover()` на сессию); E4 → Outcome 3 EXECUTION_BLOCKED, НИ
re-delivery ResetNotice, НИ реконструкция через VPM recover (ED-29).
Правила ED-29/ED-30/ED-31 и K2a НЕ меняются. Повторное применение Fill
или повторное создание виртуальной позиции из-за ошибочного replay
исключается механизмами принятых слоёв: реестр state_registry VPM
(PD-17), `is_applied()`/`transition_for()`, дедуп-ключ движка
`(rid, stream_epoch, decision_sha256)`, дедуп Ledger
`(layer, record_sha256)`, K2a-перепроверка перед ack. Exactly-once
ЗАЯВЛЯЕТСЯ только в объёме, доказанном этими механизмами; всё, что не
доказуемо, → fail-closed.

## 6. СНАПШОТЫ — КРАТКО

Полная версия: `SNAPSHOT_AND_REPLAY_DESIGN.md`. Решение сохранено:
снимки НУЖНЫ, но ТОЛЬКО как (а) внешний якорь Ledger
(`ledger_chain_checkpoint` — OD-11) и (б) документ верификации VPM
(`VirtualPositionManager.state_snapshot()`). Снимок НЕ источник
восстановления, НЕ подменяет журнал, НЕ скрывает потери: каждый снимок
привязан binding-дайджестами трёх журналов на момент CP; устаревший
снимок (binding указывает на более длинную историю, чем подтверждена
metadata-ack) и снимок с несовпадающими EJ/PJ якорями →
RECOVERY_BLOCKED — снимок ВСКРЫВАЕТ потерю, не маскирует её.

## 7. ВЕРСИОНИРОВАНИЕ — КРАТКО

Полная версия: `SCHEMA_VERSIONING_AND_MIGRATION.md`. Целочисленные
версии `storage_schema_version` / `segment_schema_version` /
`meta_schema_version` (старт с 1). Неизвестная версия → RECOVERY_BLOCKED
(UNSUPPORTED_SCHEMA_VERSION). Миграции НЕ переписывают историю и НЕ
изменяют identity/digest формулы. Correction A добавляет storage-уровня
поля (`flush_phase`, `prev_metadata_sha256`) — эволюция в рамках
`meta_schema_version`/`segment_schema_version` (SCHEMA_VERSIONING §6).

## 8. FAIL-CLOSED — КРАТКО

Полная версия: `FAILURE_AND_CORRUPTION_MATRIX.md`. Классы повреждений
→ закрытый словарь причин H76-B-*, терминальный RECOVERY_BLOCKED для
данного запуска, диагностика владельцу. Correction A уточняет
поведение: H76-B-16 (повреждение штампа metadata) — теперь
RECOVERY_BLOCKED, а не «использовать предыдущую»; H76-B-21 —
двусторонняя якорная сверка по классам (Correction C); H76-B-22 —
нарушение порядка фаз (Correction A). Словарь кодов НЕ расширялся.

Отдельно различаются: **неподтверждённый хвост** (записанные, но не
подтверждённые metadata-ack сегменты — легальная граница durable-мира;
не загружаются, честно диагностируются, НЕ восстанавливаются/НЕ
выдумываются) и **потеря середины подтверждённой истории** (дыра между
подтверждёнными сегментами → RECOVERY_BLOCKED).

## 9. ЧЕГО H7.6 НЕ ДЕЛАЕТ (ГРАНИЦЫ)

* НЕ изменяет production-код Stage A, H2, H3, H5, H6, H7.0, H7.1,
  H7.2.5, H7.3.1, H7.4, H7.5, execution_audit_glue;
* НЕ исправляет обнаруженные недостатки существующих слоёв
  (расхождения зафиксированы в `OPEN_DECISIONS_AND_RISKS.md` §8);
* НЕ включает `execution_enabled`, НЕ создаёт runtime entry points,
  Telegram-команды, брокерские подключения, автоматическую торговую
  логику;
* НЕ персистентит glue-watermark; НЕ имитирует транзакционность
  ИСТОЧНИКОВ (журналы остаются независимыми in-memory объектами
  принятых слоёв); CP-атомарность ПОДТВЕРЖДЕНИЯ обеспечена РЕАЛЬНЫМ
  механизмом metadata-ack (H76-DV-9) — это storage-механизм, а не
  транзакция между слоями;
* НЕ меняет порядок/семантику существующих journal records и payloads
  (фазовое разбиение EJ — разбиение ПО СЕГМЕНТАМ ХРАНИЛИЩА);
* НЕ закрывает PI-2 (глобальный порядок EJ↔PJ — NOT COVERED) и H5
  singleton-run equivalence (NOT PROVEN) — см. §11;
* НЕ начинает реализацию (Stage 0 Correction A — только проектирование).

## 10. ПОРЯДОК БУДУЩЕЙ РЕАЛИЗАЦИИ — КРАТКО

Полная версия: `IMPLEMENTATION_ROADMAP.md`. Восемь этапов:
R0 ратификация контрактов (включая новые OD Correction A) → R1 storage
abstraction → R2 restore-API журналов → R3 durable journals (фазы
flush + metadata-ack) → R4 snapshot/replay → R5 recovery engine →
R6 cross-layer verification (H76-C-5a/5b/5c) → R7 crash-injection
(19 сценариев) → R8 full restart acceptance gate.

## 11. ОБЯЗАТЕЛЬНЫЕ НАСЛЕДУЕМЫЕ ОГРАНИЧЕНИЯ (НЕ ЗАКРЫВАЮТСЯ H7.6)

* **PI-2 global EJ↔PJ ordering — NOT COVERED**: связность EJ↔PJ в
  H7.6 проверяется на уровне СОДЕРЖАТЕЛЬНЫХ якорей (гейты
  H76-C-5a/5b/5c), что НЕ является доказательством глобального
  межжурнального порядка и НЕ маскируется под его закрытие.
* **H5 singleton-run equivalence — NOT PROVEN** (TOBL-гейты не
  пройдены).
* **Атомарность транзакций ИСТОЧНИКОВ EJ↔PJ↔AJ — ОТСУТСТВУЕТ и не
  заявляется** на уровне слоёв; CP-атомарность подтверждения
  хранилища (metadata-ack) — storage-механизм H7.6 с явным
  определением (H76-DV-9); окна между фазами — неподтверждённый хвост.
* **EI-T1b=A**: watermark остаётся in-memory состоянием glue (H76-DV-5).

## 12. БЕЗОПАСНОСТЬ

Все верхнеуровневые ограничения сохраняются дословно: READ ONLY DATA;
RESEARCH ONLY; VIRTUAL EXECUTION ONLY; NO LIVE ORDERS; NO REAL MONEY;
NO BROKER EXECUTION. Дополнительно: NO AUTOMATIC EXECUTION ACTIVATION.
Хранилище — только локальная файловая система, только явно переданные
пути, без сети/окружения/секретов/субпроцессов/потоков. Полная модель:
`SECURITY_AND_SAFETY_BOUNDARIES.md`.
