# SAMSUNG V4 CORE — H7.6 — STAGE 0 — CORRECTION C
# H7_6_ARCHITECTURE_OVERVIEW.md — ОБЗОР АРХИТЕКТУРЫ ДОЛГОВРЕМЕННОЙ
# ПЕРСИСТЕНТНОСТИ И ВОССТАНОВЛЕНИЯ ПОСЛЕ ПОЛНОГО ПЕРЕЗАПУСКА ПРОЦЕССА
# (DURABLE PERSISTENCE & PROCESS RESTART RECOVERY — ARCHITECTURE DESIGN,
#  ИСПРАВЛЕННАЯ РЕДАКЦИЯ CORRECTION C — ACK COMMIT ORDER, WITNESS
#  PROTOCOL & EMPTY-STORE BOOTSTRAP)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Stage 0 — Architecture Research / Design Specification —
**CORRECTION C** (исправление двух архитектурных блокеров, выявленных
независимым аудитом Correction B — опасное окно ACK → WITNESS и
неоднозначность пустого хранилища; общая концепция сохранена; история
Correction A/B сохранена)
**Базовый commit:** `984995f4910ca7bd3fd9ba56a0a55d7556724fc2` (main;
поставка Correction B — `94ebe54a01ac925615109bf63cc147c4d0484bce`;
поставка Correction A — `0d29299fd57bbbe8eeb6bfd1f3908dadf1aebe46`;
исходная поставка Stage 0 — `709343c83c2d15b8b32f6d68782ddbf61826cffb`).
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.
**Дата:** 2026-12-08.
**Статус:** ПРОЕКТ (DESIGN ONLY — CORRECTION C). Это архитектурное
проектирование. Production-код НЕ пишется, персистентность НЕ
внедряется, существующие компоненты НЕ изменяются.
READY FOR H7.6 CORRECTION C AUDIT означает готовность исправленного
проекта к независимому аудиту, НЕ разрешение на реализацию.

---

## 0. ЧТО ИСПРАВЛЯЮТ CORRECTION A, B И C — СВОДКА И CHANGELOG

Полные перечни исправленных решений — разделы «CORRECTION A —
CHANGELOG» (§0), «CORRECTION B — CHANGELOG» (§0.1) и «CORRECTION C —
CHANGELOG» (§0.2) в `ARCHITECTURE_AUDIT_REPORT.md`. Сводка Correction B
(история сохранена):

| ID | Блокер (аудит Correction A) | Исправление Correction B |
|---|---|---|
| CB-1 (ТЗ §2) | Фазовое разбиение EJ на EJ_PREFIX/EJ_SUFFIX по типу записи нарушало исходный порядок записей: при нескольких Fill/RESET-записях в одном цикле конкатенация prefix→suffix давала перестановку (пример ТЗ §2.2: 1,2,4,5,7,3,6 вместо 1,2,3,4,5,6,7) | **Единый сегмент EJ на flush-цикл** — ВСЕ новые записи в РОВНО исходном порядке `record_index` (порядок журнала [ФАКТ journal.py:110-112]); классификация PREFIX/SUFFIX УДАЛЕНА (H76-DV-1 rev. B); причинный порядок PJ → EJ для каждого Fill обеспечен порядком ФАЗ (PJ-сегмент durable раньше EJ-сегмента), verify-гейтом H76-DV-12 и совместной точкой подтверждения |
| CB-2 (ТЗ §3) | Правило fallback D-1 (отсутствие metadata G → «краш до ack» → fallback на G−1) смешивало «краш до записи metadata» и «metadata подтверждена, затем удалена» — отсутствие подтверждения принималось за доказательство его отсутствия | **Provable acknowledgement**: ACK-журнал (независимая append-only цепочка write-once записей — новая точка подтверждения, H76-DV-9 rev. B); verify-then-commit (H76-DV-12: EXG-3 в обе стороны поверх записанных файлов ДО ack); строгое правило fallback (H76-DV-10: отсутствие ack НИКОГДА не доказательство never-acked; fallback только при witness-доказательстве, иначе RECOVERY_BLOCKED H76-B-31); witness (H76-DV-11) — независимый след во втором месте хранения; закрытая таблица D-B B1-B11 (замена D-1…D-8, без «?»); новые коды H76-B-31/32/33 |
| CB-3 | Сопутствующие несогласованности | Сквозной исходный порядок EJ в гейтах C-4/C-12; нереконструируемость AJ из EJ; witness-секвенция в CP; девять этапов roadmap R1-R9; OD-H76-9/10; SUPERSEDED OD-H76-7 |

Сводка Correction C (настоящая ревизия):

| ID | Блокер (аудит Correction B) | Исправление Correction C |
|---|---|---|
| CC-1 (ТЗ §2) | **Блокер C-1 — опасное окно ACK → WITNESS:** в ревизии Correction B порядок хвостовых фаз был METADATA → ACK → WITNESS: ACK — точка durable-подтверждения, независимая witness-запись появлялась ТОЛЬКО после него. Сценарий: ACK G записан и durable → краш до WITNESS G → ACK G впоследствии утрачен → witness показывает G−1 → прежняя таблица D-B классифицирует G как «никогда не подтверждённое» и молчаливо откатывает границу — хотя ACK G мог существовать и подтвердить цикл | **Порядок фаз изменён на METADATA → WITNESS_PREPARE → ACK_COMMIT** (H76-DV-1/9/10/11/12 rev. C): независимая запись-предшественник создаётся во ВТОРОМ месте хранения ДО окончательного ACK commit; ack содержит связку `witness_content_sha256` и записывается ТОЛЬКО после успешной проверки сегментов, metadata и WITNESS_PREPARE (двухстадийный verify-гейт); witness-запись НЕ подтверждает цикл; Case-семантика восстановления A–F (закрытая таблица D-C DC-1…DC-16): witness G без ack G → Case B → RECOVERY_BLOCKED (утрата ack после commit НЕ маскируется); отсутствие witness G при целой цепочке ⇒ ack не мог быть записан (Case A/E — доказуемый fallback); направление хеш-связок ациклично: сегменты → metadata → witness → ack |
| CC-2 (ТЗ §5) | **Блокер C-2 — пустое хранилище и потеря всей истории:** B11 ревизии Correction B допускала RECOVERED_EMPTY для полностью пустого хранилища, не отличая «действительно первое создание», «полное удаление ранее существовавшего хранилища» и «потерю всех локальных артефактов»; в режиме N неоднозначность особенно опасна | **Пустое хранилище НЕ считается новым автоматически**: явная владельческая процедура первичной инициализации (init_storage, intent INITIALIZE_NEW — OD-H76-11) с верифицируемым инициализационным свидетельством (witness-000000 в режиме F); гейт H76-C-15; отсутствие артефактов при неизвестной истории → RECOVERY_BLOCKED (H76-B-34); пустой корень при живой witness-цепочке → RECOVERY_BLOCKED (H76-B-35); описаны режимы N и F (в N различение недоказуемо — честно зафиксировано, только владельческая декларация); поведение при потере обоих мест; автоматическая переинициализация запрещена |
| CC-3 | Сопутствующие несогласованности | Серия W1–W9 в crash-матрице (окна WITNESS_PREPARE/ACK_COMMIT, утрата подтверждения, witness-аномалии, жизненный цикл хранилища); гейты H76-C-13/14 ревизированы, новый H76-C-15; коды H76-B-34/35; SCHEMA_VERSIONING rev. C (несовместимость моделей rev. A/B/C); OD-H76-6/9/10 ревизированы, новый OD-H76-11; риски R-H76-17…19; расхождение D-13 |

Наследуется из Correction A/Stage 0 БЕЗ изменений (проверено — не
противоречит исправлениям): вариант хранения A (сегментное write-once
хранилище канонического JSON с content_sha256), verbatim-принцип
записей (H76-DV-3), отказ от SQLite/снимков-как-источника/бинарных
форматов, не-персистентность glue-watermark (H76-DV-5), ten-state
recovery машина, двусторонняя сверка EJ↔PJ (Correction C), RESET-
классификация (Correction B ТЗ §4), ограничения PI-2 NOT COVERED и H5
NOT PROVEN, верхнеуровневые ограничения безопасности.

## 0.1. НАЗНАЧЕНИЕ ДОКУМЕНТА

Этот документ — сводка архитектуры H7.6 (ревизия Correction B) и карта
остальных документов стадии. Полные контракты живут в профильных
документах:

| Документ | Содержание |
|---|---|
| `STORAGE_DESIGN.md` | архитектура хранения: сегментное write-once хранилище, сравнение альтернатив, формат сегмента, ШЕСТИФАЗНЫЙ flush-цикл (ревизия Correction C: WITNESS_PREPARE → ACK_COMMIT), двухстадийный verify-then-commit, ACK-журнал, witness-цепочка, первичная инициализация и пустое хранилище (§3.8) |
| `JOURNAL_OWNERSHIP_AND_DATA_MODEL.md` | владельцы и форматы долговременных данных: EJ / PJ / AJ / metadata-манифест / ACK-журнал / witness-цепочка (вкл. witness-000000); первичные источники и производные представления; закрытая таблица D-C DC-1…DC-16 (Case-семантика A–F) |
| `CRASH_CONSISTENCY_MATRIX.md` | 19 сценариев аварийного завершения × 7 обязательных полей + серия A1-A10 Correction B + серия W1-W9 Correction C |
| `RECOVERY_PROTOCOL.md` | протокол восстановления после полного перезапуска; двусторонняя сверка EJ↔PJ; RESET-матрица; E2/E4; гейты H76-C-* |
| `SNAPSHOT_AND_REPLAY_DESIGN.md` | роль снимков: внешний якорь и верификация, НЕ источник истины; привязка к границе confirmed_boundary |
| `SCHEMA_VERSIONING_AND_MIGRATION.md` | версионирование формата (5 классов версий), обнаружение неизвестной версии, правила миграций |
| `FAILURE_AND_CORRUPTION_MATRIX.md` | классы повреждений/несогласованности → поведение fail-closed; словарь H76-B-01…B-35 (вкл. B-31/32/33 Correction B; B-34/35 Correction C) |
| `RECOVERY_STATE_MACHINE.md` | машина состояний восстановления (10 состояний), гейты H76-C-4…C-15 (H76-C-15 — инициализация, Correction C) |
| `SECURITY_AND_SAFETY_BOUNDARIES.md` | границы безопасности, угрозы, запреты; теорема локальной неразличимости |
| `OPEN_DECISIONS_AND_RISKS.md` | нерешённые вопросы, несовместимости, риски, расхождения документ↔код; OD-H76-1…OD-H76-11 (OD-H76-11 — первичная инициализация, Correction C) |
| `IMPLEMENTATION_ROADMAP.md` | поэтапный план будущей реализации (R1…R9), БЕЗ начала реализации |
| `ARCHITECTURE_AUDIT_REPORT.md` | самоаудит + CORRECTION A — CHANGELOG + CORRECTION B — CHANGELOG + CORRECTION C — CHANGELOG + отчёт по обязательным пунктам ТЗ + доказательства ТЗ Correction C §9 |

## 1. ЧТО ТАКОЕ H7.6 (ПОСТАВЛЕННАЯ ГРАНИЦА)

H7.6 — следующий архитектурный слой после H7.4/H7.5 интеграции. Его
назначение:

* долговременное хранение критически важных журналов;
* восстановление состояния после полного завершения процесса;
* обнаружение повреждения, потери или несогласованности сохранённых
  данных;
* доказуемое durable-подтверждение (Correction B: отсутствие
  подтверждения не принимается за доказательство его отсутствия;
  Correction C: подтверждение невозможно до записи верифицированной
  независимой записи-предшественника WITNESS_PREPARE; утрата
  подтверждения после commit не маскируется fallback'ом);
* безопасное продолжение работы после успешного восстановления;
* сохранение идентичности и целостности исторических записей — ВКЛЮЧАЯ
  ИСХОДНЫЙ ПОРЯДОК записей каждого журнала (Correction B).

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
подтверждено на baseline `94ebe54` (production-код идентичен — см.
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

## 3. ГЛАВНОЕ АРХИТЕКТУРНОЕ РЕШЕНИЕ (сохранено, уточнено Correction B)

**H7.6 = сегментное write-once хранилище канонических JSON-документов
с штампами `content_sha256` + протокол восстановления, который
ПОЛНОСТЬЮ переиспользует уже ратифицированные recovery-механики
принятых слоёв (PD-13 replay, K2a/ED-29/ED-30/ED-31, дедуп Ledger,
reconcile), добавляя ТОЛЬКО: (а) долговременное хранение verbatim-
записей В ИСХОДНОМ ПОРЯДКЕ (Correction B: единый сегмент EJ на цикл);
(б) порядок сброса, при котором PJ-сегмент durable РАНЬШЕ EJ-сегмента
(зеркалит фактический порядок операций); (в) provable acknowledgement
rev. C: ACK-журнал как точку durable-подтверждения (ACK_COMMIT) с
двухстадийным verify-гейтом, независимой witness-записью-предшественником
WITNESS_PREPARE во втором месте хранения ДО ack (Correction C —
устранение опасного окна ACK → WITNESS ревизии B) и строгим правилом
fallback по Case-семантике (Correction B + C); (г) загрузку/верификацию
при старте с явным владельческим намерением и закрытой семантикой
пустого хранилища (Correction C); (д) recovery metadata для
невосстановимых из журналов данных (slot identities, якоря
конфигурационной идентичности).**

H7.6 НЕ изобретает новых recovery-семантик. Классифицированные
состояния аварийного завершения отображаются на уже ратифицированные
состояния существующего протокола `RecoverySession`
(E1/E2/E3/E4/E6, Outcomes 1/2/3) — см. `CRASH_CONSISTENCY_MATRIX.md`.

Три долговременных журнала (первичные источники истины) + три storage-
класса подтверждения:

| Идентификатор | Слой | Роль |
|---|---|---|
| `EXECUTION_JOURNAL` (EJ) | H7.5 | восстановление движка; источник доставки glue; audit-источник слоя EXECUTION |
| `POSITION_JOURNAL` (PJ) | H7.3.1 | восстановление VPM (positions, watermarks, epoch anchors) |
| `AUDIT_JOURNAL` (AJ) | H7.4 | восстановление AuditLedger (chain от genesis, реестры дедупа и LEDGER-операций) |
| metadata-манифесты (Correction B: НЕ точка подтверждения) | H7.6 | cumulative-бухгалтерия, config anchors, slot identities, resume-якоря |
| **ACK-журнал (Correction B, rev. C)** | H7.6 | ЕДИНСТВЕННАЯ точка durable-подтверждения (ACK_COMMIT — последняя фаза); цепочка ack-записей со связками metadata_content_sha256 И witness_content_sha256 |
| **witness-записи WITNESS_PREPARE (Correction B, rev. C: фаза 5 ДО ack; режим F)** | H7.6/владелец | независимый след ПОДГОТОВКИ поколений вне корня хранилища (второе место): отсутствие witness при целой цепочке доказывает never-acked (Case A/E); witness G без ack — Case B (fail-closed); НЕ подтверждение; инициализационная запись witness-000000 — верифицируемое свидетельство создания хранилища |

Upstream-журналы (Reader/Signal/Risk/Decision) НЕ персистентятся в v1
H7.6 — обоснование и риск в `JOURNAL_OWNERSHIP_AND_DATA_MODEL.md` §7
и `OPEN_DECISIONS_AND_RISKS.md`.

### 3.1 ФАКТИЧЕСКИЙ ПОРЯДОК ОПЕРАЦИЙ (фундамент Corrections A/B)

Доказано по исходникам baseline `94ebe54` (полное доказательство —
`ARCHITECTURE_AUDIT_REPORT.md` §4):

* **Fill-цикл (окно исполнения):** `engine.fill_outstanding_orders()`
  аппендит EJ `order_created` (при создании ордера) и EJ `fill_created`
  [ФАКТ engine.py:1875-1899]; затем glue `_execute_apply()` вызывает
  `vpm.apply(...)` — **PJ-переход (OPENED/CLOSED) записывается РАНЬШЕ**
  [ФАКТ composition.py:607], и только после верификации якорей
  перехода движок аппендит EJ `fill_applied` с 10-полевым
  `transition_binding` [ФАКТ composition.py:624; engine.py:2181-2187].
  **Фактический порядок: PJ transition → EJ fill_applied.**
  `confirm_fill_applied` допускает ТОЛЬКО state-changing переходы
  kind ∈ {OPENED, CLOSED} [ФАКТ engine.py:2160-2167] — EJ
  `fill_applied` никогда не ссылается на RESET_CLEARING.
* **EJ упорядочен РОВНО по `record_index`** [ФАКТ journal.py:110-112,
  182-193] — исходный порядок журнала является его собственным
  контрактом; никакая storage-схема не вправе его менять (Correction B).
* **RESET-протокол:** шаги 1-3 движок (EJ `order_cancelled` per
  PENDING-ордер [ФАКТ engine.py:2265-2277], затем сводная EJ
  `reset_cancelled` [ФАКТ engine.py:2320-2322]; подвешенная форма при
  unresolved fills — 2294-2301) — ДО шага 4 `vpm.on_reset` (glue,
  composition.py:730→743), который аппендит в PJ СНАЧАЛА
  `position_reset_observation` [ФАКТ manager.py:1264-1278], ЗАТЕМ
  `RESET_CLEARING` (только при открытой позиции; флаг
  `position_cleared` в payload наблюдения — дискриминатор)
  [ФАКТ manager.py:1281-1284]; затем шаг 5 `verify_reset_consistency`
  (composition.py:752).
* **Несколько Fill на цикл — ШТАТНО:** ратифицированные режимы
  драйвера `batch_post_pass`/`interleaved` [ФАКТ composition.py:373-432];
  последовательность ТЗ Correction B §2.2 (два Fill + reset_cancelled
  в одном CP-снимке) реализуема и ОБЯЗАТЕЛЬНА к разбору.

Из этих фактов следует ВСЯ ревизия flush-порядка (§4, H76-DV-1 rev. C)
и provable acknowledgement (H76-DV-9/10/11/12 rev. C — порядок
WITNESS_PREPARE → ACK_COMMIT).

## 4. КЛЮЧЕВЫЕ ИНВАРИАНТЫ ХРАНИЛИЩА (H76-DV-*)

| ID | Инвариант | Обоснование |
|---|---|---|
| **H76-DV-1 (rev. C — Correction C; база Correction B)** | Шестифазный flush-цикл из единого CP-снимка: **(1) PJ** → **(2) EJ** — ЕДИНЫЙ сегмент, ВСЕ новые записи в исходном порядке record_index, БЕЗ какой-либо фильтрации по типу → **(3) AJ** → **(4) METADATA** (манифест) → **(5) WITNESS_PREPARE** (режим F: witness-запись-предшественник во ВТОРОМ месте хранения, ДО ack; НЕ подтверждение) → **(6) ACK_COMMIT** (ack-запись ACK-журнала — точка подтверждения; записывается только после успешной проверки сегментов, metadata и WITNESS_PREPARE; следующий цикл не начинается до завершения фазы 6). Инварианты направления: долговременный PJ FILL-переход никогда не появляется в подтверждённой истории без долговременного EJ fill_created; EJ fill_applied становится durable ТОЛЬКО в подтверждённом цикле с верифицированной парой; AJ никогда не обгоняет EJ; **исходный порядок EJ сохраняется verbatim — никакой перестановки ни при записи, ни при восстановлении**; **(rev. C) форма «ack без witness» структурно недостижима** | пара (PJ transition → EJ fill_applied) пишется движком именно в таком порядке [ФАКТ composition.py:607→624]; порядок фаз переносит это в durable-мир буквально (ТЗ Correction B §2.3 п.3); подтверждение — ЦЕЛИКОМ по ACK_COMMIT; двухстадийный verify-гейт H76-DV-12 rev. C проверяет EXG-3 в обе стороны поверх записанных файлов (VERIFY-1) и witness-запись (VERIFY-2); конкатенация сегментов в порядке поколений воспроизводит РОВНО исходную последовательность record_index (ТЗ §2.2 пример 1..7); порядок фаз 5-6 закрывает блокер C-1 (ТЗ Correction C §2) |
| H76-DV-2 | Write-once: сегменты, metadata, ack-записи, witness-записи, снимки пишутся РОВНО один раз (tempfile + fsync + os.replace + dir-fsync; перезапись запрещена) | прецедент H2 persistence.py; «изменение задним числом не может быть скрыто» |
| H76-DV-3 | Записи сохраняются и восстанавливаются VERBATIM (все поля, включая record_sha256 и processing_timestamp); записи НЕ пересчитываются, НЕ пересортируются, НЕ дописываются; **(Correction B) порядок EJ = конкатенация сегментов в порядке поколений** | §5.5 «Исторические записи не переписываются»; ТЗ Correction B §2.2 |
| H76-DV-4 | Flush выполняется ТОЛЬКО в точке согласованности (CP — JOURNAL_OWNERSHIP §8): glue READY и последняя сверка RECONCILED; recovery-сессия закрыта; VPM/движок/Ledger RECOVERED; **(Correction B) witness предыдущего цикла завершён (режим F)**; все фазы одного цикла пишут из ОДНОГО snapshot'а состояния CP | сужает класс состояний до классифицированных; snapshot-основа исключает смешение поколений (ТЗ §2.3 п.7) |
| H76-DV-5 | Glue-watermark НЕ персистентится (восстанавливается полным replay + dedup при первом deliver()) | EI-T1b=A: watermark — состояние glue, НЕ источник истины; replay доказан EI-GATE-6 |
| H76-DV-6 | Никакой авто-коррекции: повреждение/несогласованность → RECOVERY_BLOCKED, диагностика владельцу; сортировка для сокрытия ошибки, дописывание, «тихий ремонт» запрещены | §5.9; PD-13; AL-TF-серия |
| H76-DV-7 | Identity-хеши источников НЕ включают ничего из storage-уровня (имена файлов, штампы, метки времени записи) | V-9=B/PD-19; storage-штампы — собственный уровень хранилища |
| H76-DV-8 | RESET/epoch границы сохраняются: журналы НИКОГДА не усечены (DC-2(б)); эпохи живут в payload-якорях; синтетический decision-ключ RESET_CLEARING — часть существующего контракта, НЕ новый identity contract | сохранение идентичности исторических записей |
| **H76-DV-9 (rev. C — Correction C; база Correction B)** | **ACK-журнал — единственная точка durable-подтверждения (ACK_COMMIT, последняя фаза).** Логическая durable-история = РОВНО сегменты, на которые ссылается последняя ЦЕЛАЯ ack-запись (связка metadata_content_sha256; **связка witness_content_sha256 — rev. C**; confirmed_boundary; цепочка prev_ack_sha256 от GENESIS). Metadata — манифест, НЕ точка подтверждения; witness-запись — доказательство подготовки, НЕ подтверждение. Артефакты вне границы = неподтверждённый хвост: НЕ загружаются в логическую историю, НЕ удаляются, попадают в diagnostics. Порядок подтверждений определяется ТОЛЬКО flush_generation и content-хеш цепочками из содержимого; системное время/mtime НИКОГДА не используются как доказательство порядка | Correction B ТЗ §3 + Correction C ТЗ §3: подтверждение невозможно до верифицированной witness-записи-предшественника; связка witness_content_sha256 делает форму «ack без witness» недостижимой по построению |
| **H76-DV-10 (rev. C — Correction C; база Correction B)** | **Строгое правило fallback:** отбрасывание неподтверждённого хвоста (fallback на G−1) разрешено ТОЛЬКО при доказательстве, что ACK G не был записан: witness-цепочка верифицирована непрерывной (от witness-000000) до G−1 И witness-запись G ОТСУТСТВУЕТ (Case A/E — по порядку записи ACK_COMMIT невозможен без WITNESS_PREPARE; режим F) ИЛИ отсутствие артефактов за границей. Отсутствие ack-записи/metadata само по себе НЕ является доказательством; witness G ПРИСУТСТВУЕТ без ack → Case B → RECOVERY_BLOCKED (H76-B-31) — автоматический fallback ЗАПРЕЩЁН | Correction B ТЗ §3.4 + Correction C ТЗ §4 (Cases A–F) |
| **H76-DV-11 (rev. C — Correction C; база Correction B)** | **Witness WITNESS_PREPARE (режим F):** witness-запись — ПЯТАЯ фаза цикла, пишется ДО ACK_COMMIT ВНЕ корня хранилища (второе место хранения, OD-H76-9); write-once, атомарная запись, fsync файла и каталога; непрерывная проверяемая witness-цепочка (prev_witness_sha256) от инициализационной записи witness-000000; witness-запись НЕ считается подтверждением цикла; секвенционное правило: следующий flush-цикл не начинается до завершения ACK_COMMIT предыдущего поколения; witness-записи не удаляются | Correction C ТЗ §3 дословно (рекомендованная структура witness: flush_generation; metadata_content_sha256; confirmed_boundary; prev_witness_sha256; content_sha256; без взаимной циклической зависимости с ack); теорема локальной неразличимости (STORAGE_DESIGN §3.6.1) |
| **H76-DV-12 (rev. C — Correction C; база Correction B)** | **Двухстадийный verify-then-commit:** ack-запись пишется ТОЛЬКО после VERIFY-1 (штампы, digest'ы, continuity, EXG-3 в обе стороны, RESET-согласованность, голова ack-цепочки — поверх ЗАПИСАННЫХ ФАЙЛОВ сегментов и metadata) И VERIFY-2 (штамп/цепочка witness-записи, связка metadata_content_sha256 — ПОСЛЕ фазы 5). Любой отказ verify → ack не пишется, цикл прерывается fail-closed | ТЗ Correction B §2.3 п.4 + ТЗ Correction C §3: «ACK_COMMIT записывается только после успешной проверки сегментов, metadata и WITNESS_PREPARE» |
| **H76-DV-13 (NEW — Correction C)** | **Инициализационное свидетельство и закрытая семантика пустого хранилища:** пустое хранилище НЕ принимается автоматически за новое; явная владельческая инициализация (intent INITIALIZE_NEW) с инициализационной witness-записью witness-000000 (режим F); RECOVER_EXISTING при пустом корне + witness-цепочке → H76-B-35; пустой корень + пустой witness → H76-B-34; автоматическая переинициализация запрещена | Correction C ТЗ §5: пустое хранилище нельзя автоматически считать новым; явная владельческая процедура первичной инициализации; отсутствие артефактов при неизвестной истории → RECOVERY_BLOCKED |

## 5. ПРОТОКОЛ ВОССТАНОВЛЕНИЯ — КРАТКО

Полная версия: `RECOVERY_PROTOCOL.md`. Машина состояний:
`RECOVERY_STATE_MACHINE.md`. Суть:

```
STARTUP (intent владельца: INITIALIZE_NEW | RECOVER_EXISTING —
          Correction C)
        → STORAGE_DISCOVERY (гейт инициализации H76-C-15: пустое
          хранилище при неизвестной истории → H76-B-34; пустой корень
          при witness-цепочке → H76-B-35; верификация witness-цепочки
          от witness-000000 H76-C-14 и ACK-цепочки H76-C-13 (вкл.
          witness-связки); определение подтверждённой границы;
          разрешение хвоста по ЗАКРЫТОЙ ТАБЛИЦЕ D-C (Case-семантика
          A–F); orphan-хвост — в diagnostics)
        → FORMAT_VALIDATION → INTEGRITY_VALIDATION
        → JOURNAL_RECONSTRUCTION (инжекция ТОЛЬКО подтверждённых
          verbatim-сегментов; EJ — СТРОГО в исходном порядке;
          + engine.recover())
        → POSITION_RECONSTRUCTION (slot re-registration + vpm.recover();
          позиционное состояние — РОВНО из PJ)
        → AUDIT_RECONSTRUCTION (ledger.recover(), chain от genesis;
          AJ НЕ реконструируется из EJ)
        → CROSS_LAYER_VERIFICATION (coordinator replay → RECONCILED;
          verify_chain; ДВУСТОРОННЯЯ классифицированная сверка EJ↔PJ
          H76-C-5a/5b/5c; RESET-матрица; RecoverySession: E1–E6/K2a)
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
(PD-13), затем двусторонняя сверка доказывает согласованность;
RECOVERY_COMPLETE объявляется ТОЛЬКО после успешной двусторонней
проверки EJ/PJ, проверки Audit Ledger и верифицированной ACK-цепочки.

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
восстановления, НЕ подменяет журнал, НЕ скрывает потери, **НЕ является
доказательством подтверждений (Correction B)**: каждый снимок привязан
binding-дайджестами трёх журналов на момент CP и принимается к проверке
только при ссылке из metadata ПОДТВЕРЖДЁННОГО цикла; устаревший снимок
и снимок с несовпадающими якорями → RECOVERY_BLOCKED — снимок ВСКРЫВАЕТ
потерю, не маскирует её.

## 7. ВЕРСИОНИРОВАНИЕ — КРАТКО

Полная версия: `SCHEMA_VERSIONING_AND_MIGRATION.md`. Целочисленные
версии `storage_schema_version` / `segment_schema_version` /
`meta_schema_version` / **`ack_schema_version` / `witness_schema_version`
(Correction B, rev. C)** (старт с 1). Неизвестная версия →
RECOVERY_BLOCKED (UNSUPPORTED_SCHEMA_VERSION). Миграции НЕ переписывают
историю и НЕ изменяют identity/digest формулы. Correction C ревизирует
версию 1 (реализация не начиналась — легитимно, задокументировано):
`flush_cycle_phases` = {PJ, EJ, AJ, METADATA, WITNESS_PREPARE,
ACK_COMMIT}; ack-запись со связкой witness_content_sha256;
witness-запись с prev_witness_sha256 (без ack_content_sha256);
инициализационная запись witness-000000; смешение моделей rev. A
(prefix/suffix), rev. B ({…, ACK, WITNESS}) и rev. C →
SCHEMA_VERSION_CONFLICT.

## 8. FAIL-CLOSED — КРАТКО

Полная версия: `FAILURE_AND_CORRUPTION_MATRIX.md`. Классы повреждений
→ закрытый словарь причин H76-B-*, терминальный RECOVERY_BLOCKED для
данного запуска, диагностика владельцу. Correction A уточнил
B-16/B-21/B-22; **Correction B добавляет РОВНО три кода: H76-B-31
ACK_STATE_UNPROVABLE, H76-B-32 ACK_CONFIRMATION_LOST, H76-B-33
ACK_CHAIN_INVALID; Correction C добавляет РОВНО два кода: H76-B-34
EMPTY_STORE_HISTORY_UNPROVABLE, H76-B-35 STORE_WIPED_AFTER_INIT** (и
расширяет B-32/B-33 на witness-записи/цепочки) — fail-closed ядро
provable acknowledgement и закрытой семантики пустого хранилища.

Отдельно различаются: **неподтверждённый хвост** (артефакты без ack-
записи — легальная граница durable-мира при ДОКАЗАННОМ never-acked;
не загружаются, честно диагностируются; отбрасываются ТОЛЬКО по
правилу H76-DV-10) и **потеря середины подтверждённой истории** (дыра
между подтверждёнными сегментами → RECOVERY_BLOCKED).

## 9. ЧЕГО H7.6 НЕ ДЕЛАЕТ (ГРАНИЦЫ)

* НЕ изменяет production-код Stage A, H2, H3, H5, H6, H7.0, H7.1,
  H7.2.5, H7.3.1, H7.4, H7.5, execution_audit_glue;
* НЕ исправляет обнаруженные недостатки существующих слоёв
  (расхождения зафиксированы в `OPEN_DECISIONS_AND_RISKS.md` §14);
* НЕ включает `execution_enabled`, НЕ создаёт runtime entry points,
  Telegram-команды, брокерские подключения, автоматическую торговую
  логику;
* НЕ персистентит glue-watermark; НЕ имитирует транзакционность
  ИСТОЧНИКОВ (журналы остаются независимыми in-memory объектами
  принятых слоёв); CP-атомарность ПОДТВЕРЖДЕНИЯ обеспечена РЕАЛЬНЫМ
  механизмом ACK-журнала + witness-предшественника + двухстадийного
  verify-гейта (H76-DV-9/12 rev. C) —
  это storage-механизм, а не транзакция между слоями;
* НЕ меняет порядок/семантику/identity/digest существующих journal
  records (исходный порядок EJ = append-порядок = record_index-порядок
  хранится verbatim);
* НЕ закрывает PI-2 (глобальный порядок EJ↔PJ — NOT COVERED) и H5
  singleton-run equivalence (NOT PROVEN) — см. §11;
* НЕ принимает отсутствие подтверждения за доказательство его
  отсутствия (Correction B — главное правило fallback);
* **(Correction C)** НЕ трактовает witness-запись как подтверждение
  (Case B — fail-closed) и НЕ принимает пустое хранилище автоматически
  за первое создание (H76-B-34/35; только явная владельческая
  инициализация);
* НЕ начинает реализацию (Stage 0 Correction C — только
  проектирование).

## 10. ПОРЯДОК БУДУЩЕЙ РЕАЛИЗАЦИИ — КРАТКО

Полная версия: `IMPLEMENTATION_ROADMAP.md`. **Девять этапов (ТЗ
Correction B §8, ревизия Correction C):** R1 Contract Preparation /
Owner Decisions (вкл. OD-H76-11 — первичная инициализация) → R2
Storage Abstraction → R3 Durable Journal Implementation (фазы PJ/EJ/AJ
+ METADATA; gated sub-scope restore API) → R4 Durable Acknowledgement
Implementation (rev. C: WITNESS_PREPARE → ACK_COMMIT; двухстадийный
verify-then-commit; ACK-журнал; witness-цепочка от witness-000000) →
R5 Snapshot and Replay → R6 Recovery Engine (Case-семантика D-C, гейт
H76-C-15) → R7 Cross-Layer Verification → R8 Crash Injection Testing
(19 + A1-A10 + W1-W9) → R9 Full Process Restart Acceptance Gate.
Каждый этап: scope / разрешённые файлы / запрещённые изменения /
acceptance criteria / negative tests / fail-closed outcomes.
Архитектурная документация и реализация НЕ объединяются.

## 11. ОБЯЗАТЕЛЬНЫЕ НАСЛЕДУЕМЫЕ ОГРАНИЧЕНИЯ (НЕ ЗАКРЫВАЮТСЯ H7.6)

* **PI-2 global EJ↔PJ ordering — NOT COVERED**: связность EJ↔PJ в
  H7.6 проверяется на уровне СОДЕРЖАТЕЛЬНЫХ якорей (гейты
  H76-C-5a/5b/5c), что НЕ является доказательством глобального
  межжурнального порядка и НЕ маскируется под его закрытие.
* **H5 singleton-run equivalence — NOT PROVEN** (TOBL-гейты не
  пройдены).
* **Атомарность транзакций ИСТОЧНИКОВ EJ↔PJ↔AJ — ОТСУТСТВУЕТ и не
  заявляется** на уровне слоёв; CP-атомарность подтверждения
  хранилища — storage-механизм H7.6 с явным определением (ACK-журнал +
  verify-гейт); окна между фазами — неподтверждённый хвост.
* **EI-T1b=A**: watermark остаётся in-memory состоянием glue (H76-DV-5).

## 12. БЕЗОПАСНОСТЬ

Все верхнеуровневые ограничения сохраняются дословно: READ ONLY DATA;
RESEARCH ONLY; VIRTUAL EXECUTION ONLY; NO LIVE ORDERS; NO REAL MONEY;
NO BROKER EXECUTION. Дополнительно: NO AUTOMATIC EXECUTION ACTIVATION.
Хранилище — только локальная файловая система, только явно переданные
пути (включая witness-каталог), без сети/окружения/секретов/
субпроцессов/потоков. Полная модель: `SECURITY_AND_SAFETY_BOUNDARIES.md`.
