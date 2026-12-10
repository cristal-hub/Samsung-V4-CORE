# SAMSUNG V4 CORE — H7.6
# R6_R7_ARCHITECTURE_PLAN.md
# ПОЛНЫЙ АРХИТЕКТУРНЫЙ ПЛАН R6 И R7

**Task ID:** TASK H76-R6R7-ARCH-PLAN-01
**Тип задачи:** архитектурное планирование и нормативная сверка.
ТОЛЬКО ПЛАН — БЕЗ РЕАЛИЗАЦИИ — БЕЗ РЕШЕНИЯ ВЛАДЕЛЬЦА.
**Режим проекта:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
ONLY / NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO
AUTOMATIC EXECUTION ACTIVATION. Никакой подачи ордеров, отмен на
стороне брокера, активации исполнения — структурно и по плану.
**Дата:** 2026-12-10 (Europe/Moscow).
**Требуемый baseline HEAD:** `052f7b24b7f157ff647778ab89398dc3df2092bc`
(ветка main) — проверен `git cat-file -t` и `git checkout`; дерево
чистое. Baseline = предыдущий baseline досье `0c7c949…` + РОВНО один
новый файл — принятое досье
`verification/h7_6_r6/N07V_OWNER_DECISION_DOSSIER.md` (байт-идентично
поставленному, SHA-256 `ee546d84fb596009bb37356067fac8163d3b5b20eff4e387de2fc6087549939b`
— совпадает с delivery report задачи N07V-OWNER-DECISION-01).
**Предшествующий аналитический документ:**
`verification/h7_6_r6/N07V_OWNER_DECISION_DOSSIER.md` — прочитан
целиком; использован КАК ИСТОЧНИК РЕШЕНИЯ (не переписан, не
дополнен, не заменён). Ни один вариант A/B/C1/C2 в настоящем плане
не выбран.
**Статус реализации:** не авторизована. План готовит независимые
будущие задачи R6 и R7; см. §14 (последовательность) и §15 (гейты
одобрения). План — НЕ разрешение.

---

## 1. БАЗА, ОБЪЁМ И НАЗНАЧЕНИЕ ПЛАНА

### 1.1 Что план определяет

* Минимальную, реализационно-готовую архитектуру оставшихся этапов
  H7.6: **R6** и **R7**, с точным разделением обязанностей ПО
  ПЕРВОИСТОЧНИКАМ (не по ожиданиям формулировки задачи — см. §2.4).
* Общую (независимую от N-07(v)) часть архитектуры и ЧЕТЫРЕ
  условные ветки A/B/C1/C2 без дублирования общих компонентов (§5).
* Матрицу краша/рестарта всего recovery-потока (§6).
* Контроль сложности и упрощения под персональную
  исследовательскую модель (§7).
* Файловую карту реализации, тестовую архитектуру, инвентарь
  публичных контрактов, последовательность работ, гейты одобрения
  владельца, перечень нерешённых нормативных вопросов и оценку
  готовности к реализации (§8–§12, §14–§16).

### 1.2 Чего план НЕ делает

* Не создаёт файлов реализации, тестов, публичных API, ошибок,
  кодов H76, enum-значений.
* Не изменяет защищённые пути: `durable_persistence/platform/**`,
  `durable_persistence/storage/**`, `durable_persistence/flush/**`,
  `durable_persistence/recovery/**`, `virtual_position/**`,
  `virtual_execution/**`, `audit_ledger/**`, `execution_audit_glue/**`,
  `validators/**`, H7.3/H7.3.1/H7.4/H7.5 реализацию, существующие
  тесты R2–R5, нормативные документы, Owner Ratification, досье
  N-07(v). (Планируемая поставка R6(a) ДОБАВЛЯЕТ ровно два
  публичных метода в защищённые журналы/VPM — это ратифицированное
  ИСКЛЮЧЕНИЕ OD-NEW-3, отдельный гейт одобрения, §15; в план
  реализации входит как отдельный аудируемый шаг, не как правка
  существующих строк.)
* Не выполняет storage-операций: init/repair/truncation/deletion/
  migration/automatic recovery/RESUME.
* Не делает commit/push/PR/merge/branch-операций.

### 1.3 Границы честности

* Windows-специфичные свойства приняты по документированным
  контрактам документ 3; реальные Windows-приёмки — R8-B/владелец
  (вне настоящего плана, кроме их места в последовательности §14).
* Прогон тестов в этой плановой задаче не выполнялся и не
  заявляется («No tests are required for this plan-only task»).
* Если норматив формулирует исход, но не механику — в плане стоит
  «НЕ УСТАНОВЛЕНО ИСТОЧНИКАМИ» или явный гейт владельца, а не
  домысел.

---

## 2. ИНВЕНТАРЬ ПЕРВИЧНЫХ ИСТОЧНИКОВ И РАЗДЕЛЕНИЕ R6/R7 ПО ИСТОЧНИКАМ

### 2.1 Инвентарь (пути от корня репозитория; все прочитаны по существенным разделам на baseline `052f7b24`)

| # | Источник | Использовано в плане |
|---|---|---|
| 1 | Stage 0: `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_6_PERSISTENCE/RECOVERY_PROTOCOL.md` (Correction E + FINAL DOC CONSISTENCY AUDIT) | §1 (мастер-план 10 стадий [0]–[8] + зависимости), §5 (JOURNAL_RECONSTRUCTION), §6 (POSITION_RECONSTRUCTION), §7 (AUDIT_RECONSTRUCTION), §8.0–8.3 (двусторонняя сверка EJ↔PJ, таблицы 8.1/8.2), §9 (RESET-матрица R1–R7), §10 (E2/E4, K2a, ED-29/30/31), §11 (условия RECOVERY_COMPLETE п.1–9; RECOVERY_COMPLETE_WITH_DEGRADATION), §12 (запрещённые действия 1–10) |
| 2 | Stage 0: `…/SAMSUNG_V4_STAGE_H7_6_PERSISTENCE/RECOVERY_STATE_MACHINE.md` (Correction E) | §1 (закрытые 10 состояний + граф переходов), §2.1–2.10 (таблица состояний), §3 (сводная таблица переходов), §4 (гейты H76-C-4…C-16), §5 (идемпотентность: детерминированность, рестарт крашнутого recovery с нуля, BLOCKED→владелец→STARTUP) |
| 3 | Stage 0: `…/SAMSUNG_V4_STAGE_H7_6_PERSISTENCE/STORAGE_DESIGN.md` | фаза 6/секвенционное правило; §3.8 (владельческая инициализация) |
| 4 | Stage 0: `…/SAMSUNG_V4_STAGE_H7_6_PERSISTENCE/JOURNAL_OWNERSHIP_AND_DATA_MODEL.md` | §2.3 (AJ нереконструируем из EJ), §5.1 (metadata-якоря Stage 0 — см. Mode N-сужение §19.1 плана R5) |
| 5 | Impl Spec (ратифицирован): `…/SAMSUNG_V4_STAGE_H7_6_IMPLEMENTATION_SPEC/MODE_N_ACK_AND_METADATA_PROTOCOL.md` (документ 2) | §1/§1.2 (каноническая форма, write-once), §4 (нумерация, TRUNC-1), §6 (цикл/ACK_COMMIT), §7 (гейты N0–N7: N5 REPLAY, N6 CROSS-LAYER, N7 COMPLETE), §8 (краш-матрица N-01…N-17), §9 (запреты), §10 (Mode N-сводка) |
| 6 | Impl Spec: `…/WINDOWS_NTFS_DURABILITY_CONTRACT.md` (документ 3) | §3.1–3.6 (примитив), §3.2/§3.2.1 (W-β, частичный ACK), §5 (U1/U2/U9), §7–§8 (R8-A/R8-B) |
| 7 | Impl Spec: `…/H7_6_FAILURE_AND_RECOVERY_SPEC.md` (документ 5) | §2 (машина состояний Mode N), §3 (алгоритм шаг 0–6: Шаг 4 RECONSTRUCTION (N5) — «R6-гейт» restore_records pj→ej→aj; Шаг 5 CROSS_LAYER (N6); Шаг 6 отчёт {K, next=K+1}, flush_after_recovery разрешён, RESUME-гейт), §4 (классификация состояний), §5 (RESET/FILL Mode N), §6 (потеря AJ/хранилища), §7 (TRUNC-1/RST-1/INIT-1), §9 (RB-1…RB-7), §9.1 (incident records), §10 (A-4/OD-NEW-2 α) |
| 8 | Impl Spec: `…/H7_6_API_AND_DATA_CONTRACTS.md` (документ 4) | §0 (правила зависимостей: инверсия — слои не знают о H7.6), §4 (C-1 restore_records — полный контракт), §5 (C-2 register_slot_identity), §6 (ЗАКРЫТАЯ модель ошибок, вкл. RestoreRefusedError/RestoreDigestError), §7 (RECOVERY SESSION INTEGRATION: сессия как есть ED-29/30/31; flush_after_recovery после COMPLETE; после BLOCKED flush запрещён), §8 (снимки — опциональные якоря), §9 (config identity), §10 (инварианты API) |
| 9 | Impl Spec: `…/H7_6_IMPLEMENTATION_ROADMAP_R1_R9.md` (документ 6) | §0 (единые правила этапов: разрешённые/запрещённые файлы, SHA-контроль, команда pytest, fail-closed, ЕДИНСТВЕННОЕ исключение R6(a) + OD-NEW-3 выдан), §R5 (acceptance: «restore — их полный путь в R7»), §R6 (scope (а)/(б), STOP-GATE выдан, acceptance), §R7 (scope, зависимости R5+R6, acceptance, negative: полный набор §8.1/8.2), §R8/§R9 (место в графе), граф зависимостей R1→…→R9 (линейный), таблица стоп-условий (R6: выход за scope; R7: якорная сверка немоделируема через публичные API) |
| 10 | Impl Spec: `…/H7_6_ACCEPTANCE_AND_TEST_MATRIX.md` (документ 7) | 57 требований: R-01…R-04 → R6; R-05/R-06, F-01…F-03, S-03/S-04/S-08 → R7; M-04/M-05 → R4/R6/R7; RC-01 (R5), RC-02/IR-* (R9); OD-NEW-5 ACCEPT (pytest-методология) |
| 11 | Owner Ratification: `…/SAMSUNG_V4_STAGE_H7_6_OWNER_RATIFICATION/H7_6_RATIFICATION_LIMITATIONS.md` (документ 6 пакета) | L-1 (якорные гейты, PI-2 NOT COVERED), L-4/L-5 (upstream/watermark), L-9 (координированная утрата — α), L-11 (новое vs стёртое), L-17 (NO EXECUTION), L-18 (RESUME/OD-H76-3), L-19 (однописатель), L-20 (поэтапный запуск), L-21 (AJ), L-22 (монотонный рост) + правило применения |
| 12 | Owner Ratification: `…/H7_6_OWNER_DECISION_REGISTER.md` | OD-H76-1 (restore API), OD-H76-2 (re-registration), OD-H76-3 (RESUME — DEFER_PENDING_EVIDENCE), OD-H76-10 (TRUNC-1/инциденты); OD-NEW-1…5 (документ 9): OD-NEW-2 α, OD-NEW-3 ACCEPT WITH STRICT SCOPE (ВЫДАНО), OD-NEW-5 (pytest) |
| 13 | `verification/h7_6_r6/N07V_OWNER_DECISION_DOSSIER.md` (ПРИНЯТОЕ досье) | §2 (нормативный базис), §3 (Q1–Q8), §4 (варианты A/B/C1/C2), §9.4 (лист решения; решение НЕ принято) |
| 14 | `verification/h7_6_r5/R5_ARCHITECTURE_PLAN.md` | §16.2 (таблица состояний: строки 2.5–2.8 помечены (R6)/(R7)), §19.1 (Mode N: metadata-якорные гейты C-8/C-9/C-11 неисполнимы; slot re-registration через владельческую композицию), §19.6/§19.7 (N-07(v); отсылка к досье), строки 1094–1096 (модульная карта: replay.py→R6, crosslayer.py→R7, RecoverySession как есть) |
| 15 | H2/слои (переиспользуемые контракты; CODE-VERIFIED по факту кода на baseline): `virtual_execution/engine.py` (recover:2853, recovery_status:251, incomplete_fills:277), `virtual_position/manager.py` (recover:1315, recovery_status:275, приватный _register_slot_identity:228 — сохраняется как есть), `audit_ledger/ledger.py` (recover:211, verify_chain:971, recovery_status:1115), `audit_ledger/journal.py` (all_records:146, digest:170, digest_for:178, verify_record:185, verify_digest:199, verify_continuity:211), `audit_ledger/reconcile.py` (six-field композиция), `execution_audit_glue/coordinator.py` (ExecutionAuditCoordinator:133, deliver:250), `virtual_execution/composition.py` (open_recovery_session:1098, RecoverySession:1284) | §8 (карта переиспользования) |
| 16 | Реализация R5: `durable_persistence/recovery/**` (engine.py, discovery.py, ack_chain.py, metadata_bind.py, segment_inventory.py, tail_classification.py, report.py, results.py, errors.py) | §3 (передний контракт R5→R6/R7) |
| 17 | Тесты R2–R5: `verification/h7_6_r2…r5/**` (вкл. conftest.py R5: bootstrap sys.path, маркеры h7_6_r5/windows_integration, переиспользование FakeWindowsApi R2, фабрики хранилища/flush, коррупторы) | §9 (тестовая архитектура) |

### 2.2 Иерархия источников

1. Норматив Stage 0 (RECOVERY_PROTOCOL, RECOVERY_STATE_MACHINE,
   STORAGE_DESIGN, JOURNAL_OWNERSHIP) — ратифицирован владельцем.
2. Ратифицированные решения/ограничения: Owner Ratification
   2026-12-09 (документ 9: OD-NEW-1…5), OD-H76-1…11, документ 6
   пакета (L-лист + правило «не противоречить ни одной строке»),
   ратифицированные закрытые схемы Mode N (R4-A).
3. Ратифицированный Impl Spec (документы 2–8) — реализационные
   контракты владельца (статус ACCEPTED WITH LIMITATIONS).
4. Принятое досье N-07(v) — анализ, решение НЕ содержит.
5. Архитектурные планы принятых поставок (R4/R5) — контракты
   поставок.
6. Текущее поведение реализации (код) и тесты.
7. Настоящий план — предлагаемая архитектура (помечена
   «план», НЕ норматив).

### 2.3 Явно зафиксированные нормативные конфликты/неоднозначности

Каждый переносится в §16 как нерешённый вопрос, НЕ замалчивается:

* **C-1. Mode N против Stage 0 metadata-якорей.** Stage 0 §5/§6 и
  гейты H76-C-8/C-9/C-11 опираются на slot identities/resume-якоря/
  config_identity/vpm_snapshot_ref/ledger_checkpoint_ref в metadata;
  ратифицированная закрытая схема metadata v1 Mode N (документ 2 §2)
  этих полей не содержит, расширение запрещено. Разрешено планом R5
  §19.1 (Mode N-специализация нормативно старше для Mode N): гейты
  C-8/C-9/C-11 в Mode N НЕИСПОЛНИМЫ, фиксируются в отчёте как
  деградация/неприменимость (прецедент
  RECOVERY_COMPLETE_WITH_DEGRADATION — внутренний подстатус отчёта,
  НЕ третье состояние машины, Stage 0 §11).
* **C-2. R6-стоп-гейт против «защищённости» журналов/VPM.** Класс
  журналов/VPM — защищённые пакеты H7.3–H7.5; R6(a) ДОБАВЛЯЕТ два
  публичных метода. Конфликт разрешён ратификацией OD-NEW-3 (ACCEPT
  WITH STRICT SCOPE, документ 9): ровно restore_records (C-1) +
  register_slot_identity (C-2), без правок существующих строк, с
  отдельным аудитом и SHA-256-контролем на поставку. Статус
  разрешения: ВЫДАНО. Любой выход за scope — stop (документ 6,
  таблица остановочных условий, строка R6).
* **C-3. N-07(v).** Принятое досье: межэтапная несовместимость
  «принят → неразрешим для следующего flush» не устранена; четыре
  варианта; решение НЕ принято (досье §9.4). План обязан сохранять
  все четыре ветки (§5) и НЕ реализовывать ни одну до решения.

### 2.4 Сверка ожидаемого деления задачи с первоисточниками

Ожидание задачи: R6 ≈ «межжурнальная сверка», R7 ≈ «оркестрация,
RecoverySession, финальная приёмка». Первоисточники дают ИНОЕ
деление, которое план принимает как авторитетное:

| Нормативный элемент | Источник | Этап |
|---|---|---|
| [1] STORAGE_DISCOVERY, [2] FORMAT_VALIDATION, [3] INTEGRITY_VALIDATION (N0–N4) | Stage 0 §1; документ 5 §3 шаги 1–3; документ 6 §R5 | **R5 — поставлено** |
| [4] JOURNAL_RECONSTRUCTION, [5] POSITION_RECONSTRUCTION, [6] AUDIT_RECONSTRUCTION = **N5 REPLAY** | Stage 0 §1/§5–§7; машина §2.5–2.7; документ 5 §3 Шаг 4 («restore_records — R6-гейт»); документ 2 §7 N5; документ 6 §R6; матрица приёмки R-01…R-04 | **R6** |
| [7] CROSS_LAYER_VERIFICATION = **N6** (двусторонняя сверка EJ↔PJ, RESET-матрица, glue deliver, RecoverySession-интеграция) | Stage 0 §1/§8–§10; машина §2.8; документ 5 §3 Шаг 5; документ 2 §7 N6; документ 6 §R7; матрица приёмки F-01…F-03, R-05/R-06 | **R7** |
| [8] RECOVERY_COMPLETE/RECOVERY_BLOCKED (N7; финальная приёмка, отчёт, flush_after_recovery, RESUME-гейт) | машина §2.8→2.9; Stage 0 §11; документ 5 §3 Шаг 6; документ 2 §7 N7; матрица S-03/S-04/S-08 | **R7** |

Итог: межжурнальная (якорная) сверка — R7, не R6; R6 —
восстановление журналов (restore/replay N5). RecoverySession и
финальная приёмка — R7 (интеграция §3 документа 5, шаги 0–6).
«Сквозная сверка» и «оркестрация» не разделяются на два этапа:
roadmap R7 прямо называется «Сквозная свёрка и полный recovery-путь».
Никакое требование при этом не теряется: полный список обязанностей
R6/R7 — §3–§4.

---

## 3. ГРАНИЦА СУЩЕСТВУЮЩЕГО (R2–R5) — ЧТО УЖЕ ЕСТЬ, ЧТО ОТСУТСТВУЕТ

### 3.1 Поставлено и защищено (переиспользовать, не трогать)

* **R2** `durable_persistence/platform/**`: durable_write_once
  (CreateFileW(CREATE_NEW) → WriteFile(проверка written==len) →
  FlushFileBuffers → CloseHandle), NTFS-проверка, retry/deadline,
  закрытая классификация ошибок (документ 3 §3.1–3.6). R6/R7 не
  пишут на диск вовсе → примитив не используется напрямую.
* **R3** `durable_persistence/storage/**`: StorageRoot, init/open,
  storage_format.json, discovery-инвентаризация по закрытому перечню
  шаблонов (документ 4 §1–§2).
* **R4** `durable_persistence/flush/**`: SegmentStore/MetadataStore/
  AckStore/FlushCoordinator/VERIFY-0/строгая каноническая
  сериализация R4-A (план R4 §7.1; код serialization.py:81).
  R6/R7 ЧИТАЮТ через публичные read-поверхности
  (AckStore.read_head/read_ack_document, boundaries) — без правок.
* **R5** `durable_persistence/recovery/**`: гейты N0–N4, зонд
  N-07(в) (ack_chain.py:113–175), tail-классификация, отчёт
  «валидированная COMPLETE-граница | RECOVERY_BLOCKED»
  (report.py), закрытый RecoveryOutcome {RECOVERY_COMPLETE,
  RECOVERY_BLOCKED} (results.py:51–70; в R5 эмитируется только
  BLOCKED), машина остановлена в INTEGRITY_VALIDATION до поставки
  R6/R7 (план R5 §16.2 прим.; строки 255–264).

### 3.2 Переиспользуемые контракты слоёв H7.5/H7.4/H7.3 (существуют, поведение не меняется)

| Контракт | Где | Роль в R6/R7 |
|---|---|---|
| `ExecutionJournal`/`PositionJournal`/`AuditJournal` публичные верификации: all_records/digest/digest_for/verify_record/verify_digest/verify_continuity | audit_ledger/journal.py:146–211 | пост-restore проверки N5 (R6); повторная сверка R7 |
| `engine.recover()` / `engine.recovery_status` / `engine.incomplete_fills()` | virtual_execution/engine.py:2853/251/277 | шаг [4] (EJ) — R6; сессии — R7 |
| `vpm.recover()` / `vpm.recovery_status` | virtual_position/manager.py:1315/275 | шаг [5] (PJ) — R6 |
| `ledger.recover()` / `verify_chain()` / `ledger.recovery_status` | audit_ledger/ledger.py:211/971/1115 | шаг [6] (AJ) — R6; H76-C-7 — R7 |
| `ExecutionAuditCoordinator.deliver()` → DeliveryResult | execution_audit_glue/coordinator.py:133/250 | H76-C-6 (deliver → РОВНО RECONCILED) — R7 |
| `RecoverySession` + `open_recovery_session()` (E1–E6, K2a, ED-29/30/31) | virtual_execution/composition.py:1284/1098 | R7 — ВЫЗЫВАЕТ как есть; НЕ переизбирает (документ 4 §7) |
| six-field identity/digest композиции | audit_ledger/reconcile.py; validators H2 (canonical_json, canonical_sha256, deep_freeze) | R-04: формулы НЕ меняются (R6) |
| `_register_slot_identity` (приватный) | virtual_position/manager.py:228 | сохраняется как есть; R6(a) добавляет публичный register_slot_identity поверх (C-2) |

### 3.3 Отсутствует и входит в R6/R7

* R6: публичный `restore_records` в трёх журналах (C-1) и
  `register_slot_identity` в VPM (C-2) — OD-NEW-3 выдан; модуль
  `durable_persistence/recovery/replay.py` (N5-драйвер: порядок
  pj→ej→aj, verify_continuity, per-record record_sha256, P-ID-
  проекции, дайджест-сверки, вызовы engine/vpm/ledger.recover()).
* R7: модуль `durable_persistence/recovery/crosslayer.py` (N6: якорные
  гейты H76-C-5a/5b/5c Mode N — fill-пары по Stage 0 §8.1/8.2,
  RESET-тройки §9 R1–R7, AJ verify_chain+дедуп поверх
  восстановленного AJ), интеграция шага 7 (glue deliver → RECONCILED),
  вызов RecoverySession при непустых incomplete_fills(), финальная
  приёмка §11 п.1–9, отчёт {confirmed_generation=K, next=K+1},
  RESUME-гейт (EPOCH_CONTINUATION_UNAVAILABLE), продолжение машины
  состояний R5 2.8→2.9.

### 3.4 Что НЕ входит ни в R6, ни в R7

* R8 (краш-валидация R8-A/R8-B) и R9 (e2e-приёмка, runbooks
  RB-1…RB-7) — следующие этапы графа (документ 6 §R8/§R9);
  план их только упоминает в последовательности §14.
* RESUME (OD-H76-3 DEFER_PENDING_EVIDENCE; L-18; S-03) — блокируется
  честно, не реализуется.
* Снимки (документ 4 §8) — опциональны, не влияют на обязательные
  гейты; в минимальный R7 НЕ включаются (§7.2).

---

## 4. АРХИТЕКТУРА R6 — ВОССТАНОВЛЕНИЕ ЖУРНАЛОВ (N5 REPLAY; состояния машины 2.5–2.7)

### 4.1 Нормативное основание R6 (сводка)

| Требование | Источник |
|---|---|
| Scope R6: (а) restore_records + register_slot_identity — РОВНО OD-NEW-3; (б) recovery/replay.py (N5) | документ 6 §R6; документ 9 (OD-NEW-3 ACCEPT WITH STRICT SCOPE — ВЫДАНО) |
| Гейт N5 REPLAY: restore_records трёх журналов до границ ack K; verify_continuity; per-record record_sha256; P-ID-проекции | документ 2 §7 (строка N5); документ 5 §3 Шаг 4 |
| Машина 2.5 JOURNAL_RECONSTRUCTION: инжекция verbatim ТОЛЬКО подтверждённых записей; EJ СТРОГО в исходном порядке; engine.recover() | Stage 0 машина §2.5; Stage 0 §5 |
| Машина 2.6 POSITION_RECONSTRUCTION: re-registration слотов (Mode N — через владельческую композицию, НЕ из metadata); vpm.recover() (позиционное — РОВНО из PJ) | Stage 0 машина §2.6; Stage 0 §6; план R5 §19.1 |
| Машина 2.7 AUDIT_RECONSTRUCTION: ledger.recover(); verify_chain()==VERIFIED (H76-C-7); AJ НЕ из EJ (L-21) | Stage 0 машина §2.7; Stage 0 §7 |
| Контракты restore: только на пустой журнал; огибающая 8 полей; смежный record_index; перерасчёт record_sha256; expected_digest; deep-freeze; refusal/digest-ошибки | документ 4 §4 (C-1), §5 (C-2), §6 (закрытые RestoreRefusedError/RestoreDigestError) |
| Запреты: инжекция мимо restore API; частичная инжекция; re-index; пересортировка; догрузка orphan'ов; приватные мутации | Stage 0 §5 «Запрещено»; машина §2.5–2.7; Stage 0 §12 п.2/5/6 |
| Формулы identity (6 полей, без processing_timestamp) НЕ меняются | R-03/R-04 матрицы приёмки (CODE-VERIFIED reconcile.py, identity.py) |

### 4.2 Компонентная архитектура (план, не реализация)

**Новые файлы (ровно два места изменений):**

1. **R6(a) — защищённые пакеты, ратифицированное исключение:**
   `ExecutionJournal.restore_records` / `PositionJournal.restore_records` /
   `AuditJournal.restore_records` (audit_ledger/journal.py;
   virtual_execution — ExecutionJournal; virtual_position —
   PositionJournal) и `virtual_position/manager.py`:
   публичный `register_slot_identity` (поверх сохраняемого приватного
   `_register_slot_identity`; дубликат с иным identity → отказ;
   идемпотентен на идентичный — документ 4 §5). Контроль поставки:
   git diff построчно = ТОЛЬКО добавленные методы; SHA-256 защищённых
   пакетов до/после; отдельный аудит (документ 6 §0/§R6).
2. **R6(б) — новый модуль `durable_persistence/recovery/replay.py`:**
   драйвер N5. НЕ выполняет дискового I/O (только чтение через
   публичные read-поверхности R5/R4/R3 и вызовы слоёв). Зависимости:
   только stdlib + durable_persistence.{recovery,flush,storage} +
   публичные API слоёв (правило документ 4 §0.1). Ведёт
   внутреннюю (непубличную) структуру результатов.

**Поток replay.py (детерминированный порядок; источник — Stage 0
машина §2.5–2.7, документ 5 §3 Шаг 4):**

```
ВХОД: RecoveryReport R5 (валидированная COMPLETE-граница; граница K;
       confirmed_boundary; при наличии — кандидат N-07(в) как
       ЗАДОКУМЕНТИРОВАННЫЙ, НЕ принятый) + созданные владельцем
       пустые объекты слоёв (композиция H7.5/H7.4/H7.3).

R6-1  ПРЕДУСЛОВИЕ: R5-отчёт класса «валидированная COMPLETE-граница»
      (RecoveryOutcome.RECOVERY_BLOCKED → R6 не запускается:
      после BLOCKED flush/recovery-продолжение запрещены — документ 4 §7;
      BLOCKED→COMPLETE только владельческий путь).
R6-2  restore_records(PJ, сегменты PJ до границы K)   ← порядок pj→ej→aj
R6-3  restore_records(EJ, сегменты EJ до границы K, СТРОГО исходный
      порядок record_index конкатенации поколений)   (документ 5 §3 Шаг 4;
      Stage 0 §5 Correction B)
R6-4  restore_records(AJ, сегменты AJ до границы K)
R6-5  Пост-проверки каждого журнала публичными API:
      verify_continuity(); verify_digest(якорь confirmed_boundary);
      для EJ полный проход verify_record (Stage 0 §5 п.2);
      дайджест-сверка journal.digest() (документ 6 §R6 acceptance).
R6-6  Машина 2.5: проверка execution_config_sha256 якоря композиции
      (CONFIG_IDENTITY_MISMATCH → BLOCKED — Stage 0 §5 п.3; Mode N:
      якорь — из композиции владельца, НЕ из metadata — §19.1) →
      публичный engine.recover() (РОВНО replay собственного EJ;
      ожидание recovery_status ∈ {RECOVERED, RECOVERED_EMPTY}).
R6-7  Машина 2.6: re-registration slot identities владельческой
      композицией через register_slot_identity (Mode N: идентичности —
      из конфигурации запуска, НЕ из metadata v1 — план R5 §19.1 п.2) →
      публичный vpm.recover() (РОВНО replay собственного PJ; оба
      водяных знака независимо — R11; RESET-переходы детерминированно;
      повторный RESET — no-op; reset_version_anchor; DC-2(б)).
      РОВНО ОДИН глобальный vpm.recover() на сессию (ED-30;
      vpm_recover_calls ∈ {0,1} — гейт H76-C-10).
R6-8  Машина 2.7: якорное равенство audit_config_sha256/run_spec_sha256
      композиции → публичный ledger.recover() (пересборка реестров
      дедупа и LEDGER-операций — Stage 0 §7 п.2) → пост-проверка
      verify_chain() == VERIFIED (H76-C-7); last_audit_sha256 vs якорь
      при наличии.
R6-9  РЕЗУЛЬТАТ: внутренняя структура ReplayResult (НЕ публичный тип;
      см. §4.5) либо детерминированный переход в BLOCKED-семантику
      существующими ошибками закрытого словаря (RestoreRefusedError /
      RestoreDigestError / H76-B-19 CONFIG_IDENTITY_MISMATCH /
      H76-B-10/11/14/22/23/25/26/28 — по распределению машины §2.5–2.7).
```

**Режимы_Mode N-сужения (обязательные честные формулировки):**
* witness-элементы Stage 0 (witness-цепочка, H76-C-14/16, Case-таблица
  D-C по witness) в Mode N НЕПРИМЕНИМЫ: witness-каталог отсутствует,
  witness-артефакт → H76-B-28N (документ 2 §1; документ 5 §3 Шаг 2).
  Граница K в Mode N — по ack-цепочке (R5 N2/N3).
* metadata-якорные гейты H76-C-8/C-9/C-11 НЕИСПОЛНИМЫ в Mode N v1 —
  фиксируются в отчёте как деградация/неприменимость (план R5 §19.1;
  прецедент подстатуса RECOVERY_COMPLETE_WITH_DEGRADATION).
  Гейт H76-C-11 (config identity) исполняется ПО ЯКОРЯМ КОМПОЗИЦИИ
  владельца (execution_config_sha256/audit_config_sha256/
  run_spec_sha256 из конфигурации запуска), не из metadata.

### 4.3 Обязательные случаи (задача §5.1) → владелец проверки → результат

Каждая строка: нормативный гейт, стадия-владелец, требуемый исход.
Дублирование R5 исключено: N0–N4-случай (артефакты вне границ,
сегментные разрывы, digest-порча НА ДИСКЕ) уже закрыт R5 и здесь
потребляется как предусловие.

| Случай (задача §5.1) | Гейт/стадия-владелец | Требуемый результат |
|---|---|---|
| Записи вне подтверждённых границ (за ack K) | N4 — **R5, выполнено**; R6 потребляет | хвост → BLOCKED (H76-B-31N); R6 не стартует |
| Частичный/неполный сегмент на диске | N4/W-β — **R5, выполнено** | по диапазону имени B-31N/B-33N; R6 не стартует |
| Дыра record_index внутри подтверждённой истории | N5 verify_continuity / restore-смежность — **R6** | RestoreDigestError/отказ restore → BLOCKED (R-02; документ 6 §R6 negative) |
| Подмена payload записи | per-record record_sha256 — **R6** | RestoreDigestError → BLOCKED (R-01/R-03) |
| Отсутствующая запись подтверждённого поколения (утрачена при целой цепочке) | N4-N5 — **R6** | digest/continuity отказ → BLOCKED (H76-B-32N-семантика по классу объекта) |
| Дубликат записи | смежность record_index + digest — **R6** | отказ смежности/дайджеста → BLOCKED; никакого дедупа «молчком» (Stage 0 §12 п.2) |
| Противоречащие записи (один ключ — разное содержимое) | digest/identity — **R6**; содержательный якорный конфликт пар — **R7 N6** | R6: digest-отказ; R7: H76-B-21/22 |
| Нарушение исходного порядка EJ (конкатенации поколений) | N5 (Stage 0 §2.4/§5 Correction B) — **R6** | отказ → BLOCKED (H76-B-21N/22N); никакой пересортировки (Stage 0 §12 п.3) |
| Невозможный переход состояния / якорное несоответствие пар | N6 — **R7** (см. §5.3) | H76-B-21/22 → BLOCKED |
| Повторный restore на непустой журнал | C-1 refusal — **R6** | RestoreRefusedError (ED-30-совместимо: восстановление идёт в созданные ПУСТЫМИ журналы) |
| Метка времени в identity | V-9=B — **R6 (запрет)** | identity 6 полей; processing_timestamp verbatim вне identity (R-03) |

### 4.4 R6 read-only граница (задача §5.5)

* Дисковое I/O: НОЛЬ операций записи/удаления/переименования в R6.
  restore_records аппендит verbatim в ИН-МЕМОРИ объекты журналов
  (глубоко замороженные после инжекции) — это НЕ дисковая операция;
  единственные sanctioned записи в пакете остаются в R2/R4.
  Structural-тесты §10.4 закрепляют ноль write-путей в replay.py.
* Разделение обязанностей: детекция (R5/R6-проверки) → классификация
  (закрытый словарь ошибок) → рекомендация (текст отчёта) → фактическая
  мутация диска (НИКОГДА в R6; только владельческие runbooks вне
  движка). Никакого объединения (Stage 0 §12; документ 5 §7).
* Публичная поверхность: R6(a) добавляет РОВНО два метода (OD-NEW-3);
  R6(б) — один новый модуль с непубличными типами результата.

### 4.5 Контракт вывода R6 (задача §5.4)

Внутренняя (непубличная) структура `ReplayResult` — поля, каждое с
источником; НОВЫХ публичных кодов/enum НЕ создаётся:

| Поле | Источник/норма |
|---|---|
| восстановлены ли три журнала до границы K (per-journal: количество записей, digest, continuity-статус) | документ 6 §R6 acceptance; Stage 0 §5–§7 |
| recovery_status слоёв: engine/vpm/ledger ∈ {RECOVERED, RECOVERED_EMPTY} | Stage 0 §11 п.2; машина §2.5–2.7 |
| slot re-registration: сколько/какие rid зарегистрированы владельческой композицией | документ 4 §5; план R5 §19.1 п.2 |
| verify_chain() == VERIFIED (H76-C-7) | Stage 0 §7 п.3 |
| деградации: неприменимые в Mode N metadata-якорные гейты C-8/C-9/C-11 | план R5 §19.1; Stage 0 §11 (подстатус деградации) |
| ссылки-доказательства: digest, границы, количество записей per journal | Stage 0 §5–§7 |
| явный перечень «проверок не выполнено здесь» (C-9/C-11 metadata-якоря; PI-2 — L-1) | L-1; §19.1 |
| vpm_recover_calls ∈ {0,1} | ED-30; гейт H76-C-10 |

Статусы сверки/RESET в R6-отчёт НЕ входят — их вычисляет R7 (N6).
Ошибки — только из закрытого словаря (документ 4 §6); расширение
словаря НЕ требуется и НЕ предлагается (§11).

---

## 5. АРХИТЕКТУРА R7 — СКВОЗНАЯ СВЁРКА И ПОЛНЫЙ RECOVERY-ПУТЬ (N6; состояния машины 2.8–2.9)

### 5.1 Нормативное основание R7 (сводка)

| Требование | Источник |
|---|---|
| Scope R7: recovery/crosslayer.py (N6-гейты: fill-пары, RESET-тройки, ledger verify+дедуп через публичные API слоёв), полная интеграция §3 документа 5 (шаги 0–6) | документ 6 §R7; документ 5 §3 Шаг 5 |
| N6: H76-C-5a FILL-класс / 5b RESET-класс / 5c диагностический; якорные, НЕ порядковые (L-1) | документ 2 §7 (строка N6); Stage 0 §8.0–8.3 |
| Двусторонняя сверка по ОБЕИМ таблицам 8.1/8.2; недоказуемое соответствие → BLOCKED; замена односторонней проверкой ЗАПРЕЩЕНА | Stage 0 §8.3 п.1–3 |
| glue deliver() → РОВНО RECONCILED (H76-C-6); статус != RECONCILED → QUARANTINED + BLOCKED | Stage 0 §8.0 |
| RESET-матрица R1–R7 (вкл. дискриминатор position_cleared; запрет придумывать записи) | Stage 0 §9 |
| RecoverySession КАК ЕСТЬ (E1–E6, K2a, ED-29/30/31); при непустых incomplete_fills() — владельческая open_recovery_session()+run() | Stage 0 машина §2.8; Stage 0 §10; документ 4 §7 |
| RECOVERY_COMPLETE — условия §11 п.1–9 (Mode N: witness-связки неприменимы; C-15 пройден в R5-стадии discovery) | Stage 0 §11; машина §2.8→2.9; документ 2 §7 N7 |
| Отчёт {confirmed_generation=K, next=K+1, восстановленные счётчики}; flush_after_recovery разрешён; RESUME-гейт EPOCH_CONTINUATION_UNAVAILABLE | документ 5 §3 Шаг 6; машина §2.9; S-03/S-04/S-08 |
| Запреты: обработка НОВЫХ событий до COMPLETE; автоповтор deliver/session; односторонняя сверка; авто-переход BLOCKED→COMPLETE | машина §2.8 «Запрещённые переходы»; Stage 0 §12 п.1 |

### 5.2 Компонентная архитектура (план)

**Новый файл: `durable_persistence/recovery/crosslayer.py`** —
драйвер N6 + финальной приёмки. Дискового I/O НЕТ. Входы: ReplayResult
R6 + восстановленные объекты слоёв (публичные API) + отчёт R5.
Зависимости: как R6 + execution_audit_glue (создание НОВОГО
ExecutionAuditCoordinator READY/watermark −1 — Stage 0 §8.0) и
владельческая композиция (RecoverySession вызов). Публичные типы
результата — НЕ вводятся (см. §11).

**Поток crosslayer.py:**

```
R7-1  ПРЕДУСЛОВИЯ: R6 ReplayResult зелёный (2.5–2.7 пройдены);
      иначе BLOCKED-семантика без запуска N6.
R7-2  Гейт H76-C-6: новый ExecutionAuditCoordinator(READY, watermark −1)
      над восстановленными EJ/Ledger; публичный deliver():
      all_records() → структурная проверка → observe_many("EXECUTION",
      суффикс) → reconcile(ej) → РОВНО RECONCILED. Повторная доставка
      безопасна (дедуп). Иначе QUARANTINED + BLOCKED
      (RECONCILE_NOT_RECONCILED — существующая семантика B-24).
R7-3  Гейт H76-C-5a (FILL-класс): ДВУСТОРОННЯЯ сверка по таблицам
      Stage 0 §8.1 (PJ transition kind → требуемые EJ-свидетельства,
      identity-якоря, решение) и §8.2 (EJ record kind → требуемые
      PJ-свидетельства). Каждая пара закрывается в ОБЕ стороны;
      недоказуемое соответствие → BLOCKED (H76-B-21/22). Никаких
      эвристик и «объяснений» расхождений (Stage 0 §8.3 п.2).
R7-4  Гейт H76-C-5b (RESET-класс): RESET-тройки
      (reset_cancelled ↔ observation ↔ RESET_CLEARING) с
      дискриминатором position_cleared по матрице §9 R1–R7;
      синтетический decision-ключ НЕ связывается с fill_created;
      reset-якоря согласованы; неретроактивность (post-reset watermark
      applied=None, confirmed="OPEN"); повторная эпоха — adjacency
      epoch_after = текущая + 1; CONFLICTING_RESET → BLOCKED.
R7-5  Гейт H76-C-5c (диагностический класс): EJ-свидетельства НЕ
      требуются; verbatim-целостность общими гейтами; ложных отказов
      нет (Stage 0 §4 таблица гейтов).
R7-6  Гейты H76-C-10/11/12 (сводно): recovery-статусы слоёв;
      RecoverySession завершён документированными исходами;
      vpm_recover_calls ∈ {0,1}; config identity ПО ЯКОРЯМ КОМПОЗИЦИИ
      (Mode N); порядок сброса: монотонность flush_generation,
      корректность циклов, AJ-покрытие ≤ EJ, сквозной исходный порядок
      EJ, RESET-набор одного CP (H76-C-12).
      Деградация Mode N: metadata-якорные C-8/C-9/C-11 —
      «НЕПРИМЕНИМО (Mode N v1)» в отчёте, не провал (§19.1; C-1 §2.3).
R7-7  RecoverySession: если engine.incomplete_fills() непуст —
      H7.6 ОРКЕСТРИРУЕТ владельческую open_recovery_session() + run()
      (E1–E6, K2a; ED-29/30/31 БЕЗ ИЗМЕНЕНИЙ — документ 4 §7).
      Исходы: SESSION_PASSED; либо все незавершённые fill'ы получили
      документированные исходы (Outcome 1/2); rids с Outcome 3
      остаются заблокированными — ЧЕСТНЫЙ исход, НЕ провал гейта,
      фиксируется в отчёте (Stage 0 §11 п.6; машина §2.8).
      Никакого автоповтора сессии после отказа (машина §2.8).
R7-8  N7 ФИНАЛЬНАЯ ПРИЁМКА: RECOVERY_COMPLETE объявляется РОВНО при
      одновременном выполнении Stage 0 §11 п.1–9 в Mode N-сужении:
      п.1 журналы восстановлены verbatim из подтверждённой границы
      (EJ в исходном порядке) и прошли §4–§5 → РЕЗУЛЬТАТ R6;
      п.2 статусы слоёв → R6; п.3 verify_chain VERIFIED (R6) +
      deliver RECONCILED (R7-2); п.4 двусторонняя сверка (R7-3);
      п.5 RESET без непоказуемых комбинаций (R7-4); п.6 RecoverySession
      (R7-7); п.7 якоря сошлись / metadata отсутствовала легально —
      Mode N: якоря композиции (R6-6/R6-8) + фиксация деградации;
      п.8 ACK-цепочка верифицирована (Mode N: witness-связки
      неприменимы — R5 N2/N3), гейт C-15 пройден (R5 discovery);
      п.9 ни один гейт H76-C-* не провален.
      ИНАЧЕ → RECOVERY_BLOCKED (существующий код) с полным инвентарём.
R7-9  ОТЧЁТ (см. §5.5): {confirmed_generation=K, next=K+1, счётчики};
      flush_after_recovery РАЗРЕШЁН ТОЛЬКО при COMPLETE (документ 4 §7;
      документ 5 §3 Шаг 6); RESUME-гейт: продолжение эпох честно
      БЛОКИРОВАНО (EPOCH_CONTINUATION_UNAVAILABLE — OD-H76-3/L-18);
      автоматическая активация исполнения ЗАПРЕЩЕНА (машина §2.9;
      S-01/L-17).
```

### 5.3 RESET-классификация (задача §5.2) — детализация

* **Что такое RESET в recovery:** PJ RESET_CLEARING + PJ
  position_reset_observation + EJ reset_cancelled (ЕСЛИ предусмотрен
  фактическим сценарием полного протокола движка; порядок: сводка
  ДО vpm.on_reset) — Stage 0 §9 «RESET_CLEARING»; синтетический ключ
  reset_clearing_decision_key (canonical.py:113-123, CODE-VERIFIED).
* **Проверяемые записи/отношения:** тройка + якоря эпохи
  (reset_version_anchor = notice.state_version_after); связь с
  исходным состоянием (before_state/pre_reset_slot); неретроактивность;
  adjacency повторных эпох; DC-2(б) идемпотентность повторного notice.
* **RESET vs missing/corrupt:** отличие — по дискриминатору
  position_cleared и полноте тройки в ПОДТВЕРЖДЁННОМ CP-снимке:
  легальные подмножества (R1 position_cleared=false; R3;
  R4 полный набор; R6/R7 повторы) → COMPLETE; непоказуемые
  комбинации (R2 — CLEARING без reset_cancelled; R1/R3 при
  position_cleared=true без перехода; конфликт якорей) → BLOCKED
  (H76-B-21 RESET-класс). Единый CP-снимок делает набор совместным —
  непоказуемость = дефект/подмена (Stage 0 §9 R2).
* **Влияние на границы:** RESET не меняет подтверждённую границу K;
  он классифицирует содержимое внутри границы. Гейт даёт
  «RECOVERY_COMPLETE / BLOCKED» — НЕ «продолжение».
* **Может ли RESET авторизовать продолжение:** НЕТ сам по себе;
  продолжение записи авторизуется ТОЛЬКО терминальным
  RECOVERY_COMPLETE (§5.5/§6.4) + владельческим flush_after_recovery.
* **Обычная RESET-классификация vs владельческая процедура:**
  матрица §9 — программная проверка R7; никакие удаления/дописывания
  не выполняются; владельческие пути (TRUNC-1/RST-1/INIT-1) — вне
  движка (документ 5 §7; машина §2.10).
* **Распределение случаев §9 R1–R7:** таблица переносится в план
  тестов §10.1 построчно (каждая строка матрицы — тест, требование
  документ 6 §R7 negative «каждое нарушение-строка представлено
  тестом»).

### 5.4 RECOVERY_COMPLETE: результат ИЛИ разрешение писать? (задача §6.2)

Разведено явно (не смешивать — требование задачи):

1. **R5 validated storage boundary** — граница K верифицирована N0–N4
   (R5; отчёт). НЕ приёмка recovery и НЕ разрешение писать.
2. **R6 validated replay** — журналы/движки восстановлены до K,
   внутренние проверки зелёные. НЕ приёмка.
3. **R7 validated cross-layer consistency** — якорная связность
   EJ↔PJ/AJ/RESET/green deliver. НЕ приёмка сама по себе.
4. **Финальная приёмка (RECOVERY_COMPLETE)** — ИСТИННАЯ терминальная
   точка: одновременно Stage 0 §11 п.1–9 (R7-8). Это recovery-результат.
5. **Разрешение последующего flush** — ОТДЕЛЬНОЕ следствие:
   flush_after_recovery разрешён при COMPLETE (документ 4 §7;
   документ 5 §3 Шаг 6), выполняется владельцем через СУЩЕСТВУЮЩИЙ
   FlushCoordinator (нового write-API нет). COMPLETE ≠ автоматическое
   продолжение: никакая автоподача событий не допускается (машина
   §2.9 «Запрещённые переходы»); после BLOCKED flush запрещён
   (документ 4 §7; B-3).

Вывод: RECOVERY_COMPLETE — recovery-результат, который в
ратифицированном протоколе является НЕОБХОДИМЫМ условием разрешения
последующего flush, но НЕ самим flush-действием и не автоматической
активацией чего-либо. N-07(в) ветка A — единственное ратифицированное
исключение-кандидат (cascade-приём без продолжения записи — см. §6).

### 5.5 Контракт вывода R7 (задача §6.5)

Внутренняя структура `FinalRecoveryReport` (НЕ новый публичный тип;
публичным остаётся ТОЛЬКО RecoveryOutcome из закрытого enum):

| Поле | Источник |
|---|---|
| исход: RecoveryOutcome.RECOVERY_COMPLETE | RECOVERY_BLOCKED (существующий закрытый enum; документ 4 §3; results.py:51–70) |
| confirmed_generation = K; next = K+1 | документ 5 §3 Шаг 6; OD-NEW-1 |
| per-journal границы (first/last_record_index, digest) | confirmed_boundary ack K; R6 |
| R6-доказательства: ReplayResult (digest, continuity, статусы слоёв, vpm_recover_calls) | §4.5 |
| R5-доказательства: ссылка на отчёт R5 (граница, кандидат N-07(в) при наличии — задокументирован, НЕ принят) | досье §4; R5 report.py |
| классификации несоответствий (если BLOCKED): по закрытому словарю H76-B-2xN | документ 4 §6; Stage 0 §8–§9 |
| RESET-классификация: результат матрицы §9 (легальные комбинации/непоказуемые) | Stage 0 §9 |
| RecoverySession: исходы по rid (Outcome 1/2/3) | Stage 0 §10/§11 п.6 |
| деградации Mode N: C-8/C-9/C-11 НЕПРИМЕНИМЫ; подстатус RECOVERY_COMPLETE_WITH_DEGRADATION при легальном отсутствии metadata | Stage 0 §11; план R5 §19.1 |
| RESUME: остаётся заблокированным (EPOCH_CONTINUATION_UNAVAILABLE) | OD-H76-3; L-18; S-03 |
| последующий R4 flush: разрешён при COMPLETE / запрещён при BLOCKED | документ 4 §7; S-08 |
| нерешённые владельческие вопросы (N-07(v) вариант не выбран; при кандидате — явная ссылка на досье §9.4) | досье §9.4 |

### 5.6 RecoverySession (задача §6.1)

| Вопрос | Ответ (по источникам) |
|---|---|
| Жизненный цикл | Существующий механизм H7.5: open_recovery_session() → run() (E1–E6, K2a) — virtual_execution/composition.py:1098/1284; R7 ТОЛЬКО вызывает при непустых incomplete_fills() (машина §2.8; документ 4 §7 «поведение H7.5 не меняется») |
| Условия старта | R7-7; только в состоянии CROSS_LAYER_VERIFICATION после зелёных R7-2…R7-6 |
| Входные доказательства | восстановленные EJ/PJ + incomplete_fills() движка + якоря подтверждённой границы |
| Зависимости | R5 (граница), R6 (восстановленные слои), движок (E2/E4-правила) |
| Переходы | SESSION_PASSED / документированные исходы Outcome 1/2/3 (Stage 0 §10/§11 п.6); отказ сессии → BLOCKED (машина §2.8) |
| Повторяемость | один вызов на recovery; автоповтор после отказа ЗАПРЕЩЁН (машина §2.8 «Запрещённые переходы») |
| Идентичность сессии | программная (в-памяти), не персистентится |
| Состояние сессии | НЕ персистентится: durable-следы — только легитимные recovery-записи в журналах (recovery_ack и т.п.) (машина §5 «Идемпотентность») |
| Возобновление после завершения процесса | НЕТ: «Прерванный (краш) recovery перезапускается с нуля» (машина §5); «продолжить с места отказа» НЕ существует (машина §5 п.3) |
| Повторная валидация | полный проход гейтов заново при новом запуске (детерминирован: те же сегменты → те же результаты — машина §5 п.1) |
| Персистентный RecoverySession-журнал | НЕ ТРЕБУЕТСЯ источниками → НЕ создаётся (задача §6.1; простейший безопасный дизайн) |

---

## 6. N-07(v): ОБЩАЯ АРХИТЕКТУРА И ЧЕТЫРЕ УСЛОВНЫЕ ВЕТКИ (A/B/C1/C2)

Источник решений: принятое досье
`verification/h7_6_r6/N07V_OWNER_DECISION_DOSSIER.md` (§4 — варианты,
§9.4 — лист решения; решение НЕ принято). План НЕ повторяет досье,
НЕ выбирает вариант и НЕ реализует ни одну ветку до выбора владельца.
Все компоненты ниже — планировочные описания, не код.

### 6.1 Общая (независимая от N-07(v)) архитектура — планируется ОДИН РАЗ

| Компонент | Почему независим от N-07(v) | Основание |
|---|---|---|
| R5-потребление (отчёт, граница K, задокументированный кандидат) | во всех ветках R6/R7 стартуют от валидированной границы R5; кандидат остаётся задокументированным кандидатом до полного каскадного приёма | досье §3 Q2; план R5 §7.3 |
| restore_records/register_slot_identity (R6(a)) — OD-NEW-3 уже выдан | приём кандидата не меняет контракт восстановления: restore идёт до границы K | документ 4 §4–§5; OD-NEW-3 |
| replay.py (N5: 2.5–2.7) | идентичен во всех ветках | документ 6 §R6 |
| crosslayer.py N6-гейты (fill-пары, RESET-тройки, deliver, ledger verify+дедуп) | якорные проверки содержимого не зависят от судьбы кандидата | Stage 0 §8–§9 |
| RecoverySession-интеграция (как есть H7.5) | E1–E6/K2a не зависят от N-07(v) | документ 4 §7 |
| Гейты H76-C-10/11/12 (Mode N-сужение) | независимы | машина §4 |
| Отчёт R7 базовой структуры {K, next, счётчики, деградации} | независим | документ 5 §3 Шаг 6 |
| RESUME-гейт (EPOCH_CONTINUATION_UNAVAILABLE) | заблокирован во всех ветках | L-18; OD-H76-3 |
| Structural/тестовая инфраструктура (conftest, фабрики, коррупторы, маркеры) | общая | §10 |
| Полная классификация BLOCKED-случаев N-01…N-17 (кроме (в)-специфики терминала) | независима | документ 2 §8; документ 6 §R5 |

### 6.2 Ветка A — строгий R4-A сохраняется; терминал «COMPLETE на G без продолжения»

* **Суть** (досье §4.1): зелёный полный каскад N-07(в) → RECOVERY_COMPLETE
  на G (K=G), запись на данном хранилище невозможна; состояние —
  архив/только чтение.
* **Что добавляет R6/R7:** РОВНО одна ветка финальной приёмки R7-8:
  при кандидате в голове и зелёном полном каскаде (N2–N6 завершён
  полным протоколом) терминальный исход «COMPLETE на G» с явным
  полем отчёта «последующий flush на этом корне: НЕВОЗМОЖЕН
  (голова частично-каноническая; R4 prev-резолюция fail-closed)».
* **Чего план НЕ делает:** не предполагает возможность записи; не
  меняет R4; не придумывает представление терминала без владельца.
* **Гейт владельца (НЕ УСТАНОВЛЕНО ИСТОЧНИКАМИ):** терминальный исход
  «подтверждён и неразрешим» протоколом не описан — требуется
  ратификация его представления в отчёте (досье §4.1 п.8; §2.3 C-3).
  До ратификации ветка A НЕ реализуема (отчётное поле не имеет
  санкционированной формы).
* Взаимодействие с R6: restore до границы K=G легален (кандидат —
  валидированная форма; каскад completes in R7); отличий в R6 нет,
  кроме значения K.

### 6.3 Ветка B — будущая отдельно-авторизованная коррекция R4 prev-резолюции

* **Суть** (досье §4.2): prev-резолюция R4 допускает нормативного
  кандидата §7.3 через ТОТ ЖЕ строгий парсер над raw+b"\n"; запись
  продолжается на том же хранилище.
* **Зависимость плана R6/R7:** НЕТ прямой зависимости — R6/R7 не
  трогают prev-резолюцию. Влияние одно: в отчёте R7 поле
  «последующий flush: разрешён» становится достижимым на хранилище с
  принятым кандидатом.
* **Гейт владельца:** изменение защищённого `flush/` (ack_store.py,
  возможно serialization.py) + тесты R4 + аудит-дополнение R4-A —
  ОБЯЗАТЕЛЬНОЕ отдельное решение (досье §4.2 п.8; план R4 §14).
  Настоящий план это изменение НЕ содержит и НЕ авторизует; в
  последовательности §12 оно присутствует только как внешнее
  предусловие ветки B.

### 6.4 Ветка C1 — владельческая процедура ДО приёма (вне движка)

* **Суть** (досье §4.3): владелец фиксирует инцидент → удаляет
  частичный ack G по применимому runbook → артефакты G без ack →
  B-31N → TRUNC-1 по своим предпосылкам → цикл G переисполняется.
* **Анализ задачи (нужен ли код R6/R7):** НЕТ. Процедура полностью
  вне recovery-движка: все шаги — существующие владельческие runbooks
  (RB-2/TRUNC-1, документ 5 §9) + incident records (§9.1). R6/R7
  видят ТОЛЬКО результат: чистая граница G−1 (или заново
  исполненный цикл G с полным ack). Никакой код C1-пути в
  replay.py/crosslayer.py не планируется; автоматизация ЗАПРЕЩЕНА
  (документ 5 §7: «Автоматические/программные пути… ЗАПРЕЩЕНЫ»).
* **Границы, которые план закрепляет:** TRUNC-1 не расширяется за
  предпосылки (неподтверждённость удаляемых артефактов — документ 5
  §7 п.1; после каскадного приёма путь несанкционирован — досье §4.3
  п.12); никаких дисковых операций движком.
* **Гейт владельца:** исполнение runbook — владельческое действие
  (уже ратифицировано как класс операций OD-H76-10/C-8; отдельного
  нового разрешения не требуется ДО приёма).

### 6.5 Ветка C2 — abandonment старого корня; новый корень INIT-1

* **Суть** (досье §4.4): активная запись переносится в новый корень
  (RB-6/RB-7/INIT-1); старое хранилище — верифицируемый read-only
  архив.
* **Что R6/R7 обязаны делать:** (i) старый корень: обычная read-only
  валидация (R5) — остаётся ИММУТАБЕЛЬНЫМ; R6/R7 не предпринимают
  к нему никаких действий; в отчёте — статус «архив: граница K
  (кандидат при наличии) задокументирован»; (ii) новый корень:
  независимая история с нумерацией с 1 (документ 2 §4 — нумерация =
  позиция ack-цепочки ДАННОГО хранилища); никакой автоматической
  миграции данных (прогон перезапускается владельцем или
  восстанавливается из внешней копии по RB-6 — решение владельца);
  (iii) различение «новая история» vs «продолжение старой» — по
  отдельному корню и владельческой записи (L-11: новое vs стёртое
  средствами H7.6 неразличимы — инцидент/запись владельца);
  provenance — содержимое старого корня сохраняется байт-в-байт;
  владелец ведёт связь архив↔новый корень вне H7.6 (записи
  инцидентов — §9.1 док. 5, owner_decision=INIT-1/OTHER).
* **Гейт владельца:** существующие ратифицированные runbooks
  (документ 5 §7 п.3, §9 RB-6/RB-7; C-9); применим всегда.

### 6.6 ОБЯЗАТЕЛЬНАЯ УСЛОВНАЯ МАТРИЦА (задача §7.6)

Значения: ДА / НЕТ / УСЛОВНО / НЕ ВЫБРАНО (вопрос в ожидании
владельца). Никакой пункт не помечен одобренным без явного
разрешения в репозитории.

| Архитектурный компонент | Общий | A | B | C1 | C2 | Требуется ли одобрение владельца |
|---|---|---|---|---|---|---|
| Потребление R5 (отчёт/граница/кандидат) | ДА | ДА | ДА | ДА | ДА | НЕТ (существующий контракт) |
| EJ↔PJ сверка (N6, якорная, двусторонняя) | ДА | ДА | ДА | ДА | ДА | НЕТ |
| RESET-верификация (§9 R1–R7) | ДА | ДА | ДА | ДА | ДА | НЕТ |
| RecoverySession (как есть H7.5) | ДА | ДА | ДА | ДА | ДА | НЕТ |
| Финальная приёмка RECOVERY_COMPLETE §11 | ДА | УСЛОВНО (терминал «без продолжения» — форма отчёта не ратифицирована) | ДА | ДА | ДА | A: ДА (форма терминала); прочие: НЕТ |
| Подтверждённое поколение K | ДА | K=G при приёме кандидата | K=G | K=G−1 до переисполнения → K=G | старый: K=G−1+кандидат; новый: с 1 | НЕТ (семантика одна) |
| Разрешение последующего flush | — (поле отчёта) | НЕТ (терминал) | ДА (после отдельной коррекции R4) | ДА (после переисполнения G) | ДА (в новом корне) | B: ДА (коррекция R4); прочие: НЕТ |
| RESUME | — | заблокирован | заблокирован | заблокирован | заблокирован | OD-H76-3 (НЕ в этом плане) |
| Обращение со старым хранилищем | — | архив навсегда | продолжает жить | продолжает жить после усечения | архив навсегда | C1/C2: владельческие runbooks (ратифицированы) |
| Владельческие операции на диске | НЕТ в коде | НЕТ | НЕТ | ДА (runbook, вне движка) | ДА (INIT-1, вне движка) | исполнение — владелец; код — не требуется |
| Изменения R4 | НЕТ | НЕТ | ДА (отдельная задача-предусловие) | НЕТ | НЕТ | B: ДА |
| Изменения R5 | НЕТ | НЕТ | НЕТ | НЕТ | НЕТ | — |
| Изменения R6 | ДА (replay.py + R6(a)) | ДА | ДА | ДА | ДА | R6(a): разрешение УЖЕ ВЫДАНО (OD-NEW-3); поставка — отдельный аудит |
| Изменения R7 | ДА (crosslayer.py) | ДА | ДА | ДА | ДА | НЕТ (новый пакет recovery — разрешён документом 6 §0) |

Примечание к «Изменения R6/R7»: в ветках B/C1/C2 состав R6/R7-кода
ИДЕНТИЧЕН общей архитектуре; различается только окружение
(разрешён ли flush; где K; статус старого корня) и содержимое
отчётных полей. Это и есть цель §6.1: условная часть — отчётные
поля и гейты, не компоненты.

---

## 7. МАТРИЦА КРАША, РЕСТАРТА И ОТКАЗА (fail-closed)

Общие принципы всех строк: детерминированность (те же сегменты →
тот же результат — машина §5 п.1); прерванный recovery
перезапускается с нуля (машина §5 п.2); завершение процесса НЕ
доказательство порчи; рестарт НЕ разрешение двигать поколение;
BLOCKED предпочтительнее ложного подтверждения (B-1/B-3; L-12).
Каждая строка: состояние на диске; K; кандидат; что завершено; что
повторяется; мутация диска; блокировка; безопасен ли повтор
валидации; владелец классификации.

| # | Сценарий | Состояние | K / кандидат | Завершено / повторить | Мутация | Блок | Повтор валидации | Классифицирует |
|---|---|---|---|---|---|---|---|---|
| 1 | Останов ДО старта R5 | нетронутое хранилище (или хвост прошлого цикла — уже классифицирован R5 ранее) | K; кандидат если был | ничего; повторяется всё | НЕТ | как у прошлого разбора (детерминировано) | ДА | R5 |
| 2 | Останов во время R5 discovery | без изменений (R5 read-only) | K; кандидат если был | N0 не завершён → повторяется весь N0–N4 | НЕТ | по итогу повторного прохода | ДА | R5 |
| 3 | Останов во время R5 integrity | без изменений | как выше | N2–N4 не завершены → полный повтор | НЕТ | как выше | ДА | R5 |
| 4 | Останов ПОСЛЕ валидированной границы R5 | без изменений | K; кандидат задокументирован | N0–N4 завершены; R6 не начат → повторяется с R6-1 (R5-отчёт детерминированно воспроизводится) | НЕТ | НЕТ (отчёт валиден) | ДА | R5 → R6 |
| 5 | Останов во время EJ↔PJ сверки (R7-3) | без изменений (N6 read-only, in-memory объекты теряются с процессом) | K | R6-результаты теряются (in-memory) → повторяется R6+R7 с нуля | НЕТ | по итогу повторного прохода | ДА | R7 |
| 6 | Останов во время RESET-верификации (R7-4) | без изменений | K | как п.5 | НЕТ | как выше | ДА | R7 |
| 7 | Останов во время RecoverySession (R7-7) | восстановленные in-memory объекты потеряны; durable-следы — только легитимные recovery-записи в журналах (машина §5) | K | сессия НЕ возобновляется; полный повтор R6+R7 (сессия перезапускается в новом процессе) | НЕТ | по итогу повторного прохода | ДА | R7 |
| 8 | Останов после R6 до приёмки R7 | без изменений | K | 2.5–2.7 были зелёными, но результат in-memory → полный повтор R6+R7 | НЕТ | НЕТ до исхода N6 | ДА | R6→R7 |
| 9 | Останов ПОСЛЕ полной приёмки (RECOVERY_COMPLETE объявлен) | без изменений; отчёт не персистентится движком — повторный запуск снова детерминированно приходит к COMPLETE на K | K; next=K+1 | всё завершено; при новом процессе — полный повтор валидации (машина §5) | НЕТ | НЕТ | ДА | R7 (повторно) |
| 10 | Останов ПЕРЕД последующим R4 flush | хранилище в состоянии «граница K; COMPLETE-отчёт получен в прошлом запуске» | K | flush не начат; новый запуск валидации → COMPLETE; flush затем владельцем | НЕТ | НЕТ | ДА | R5→R7→(владелец flush) |
| 11 | Останов во время владельческой C1-процедуры | промежуточные состояния (см. досье §4.3 п.11): частичный ack на месте → B-31N-хвост; ack удалён, артефакты на месте → B-31N; после усечения — чистая граница | K=G−1 (кандидат НЕ принят) | шаги runbook повторяются владельцем; каждый промежуточный классифицируем R5 | только руками владельца по runbook | до завершения процедуры | ДА | владелец (runbook) → R5 |
| 12 | Останов во время владельческой C2-процедуры | старый корень нетронут; новый корень пустой/частично инициализирован | старый: K (или K−1+кандидат); новый: н/д | INIT-1 повторяется на новом корне; L-11: новое vs стёртое — владельческая запись | только руками владельца | старый: нет (архив); новый: до завершения init | ДА | владелец → R3 (init) → R5 |

Специфика кандидата N-07(в) во всех строках: кандидат присутствует
в «Состояние/кандидат» как ЗАДОКУМЕНТИРОВАННЫЙ; K НЕ двигается от
факта кандидата (досье §3 Q6; ack_chain.py:268–269); терминальный
приём — только ветки A/B и только полным протоколом R7-8.

---

## 8. КОНТРОЛЬ СЛОЖНОСТИ И УПРОЩЕНИЕ (задача §9)

### 8.1 Строго требуемое первоисточниками (минимум)

1. R6(a): ровно два публичных метода по утверждённым контрактам
   (документ 4 §4/§5; OD-NEW-3).
2. R6(б): replay.py — N5-драйвер (документ 6 §R6; документ 2 §7 N5).
3. R7: crosslayer.py — N6-гейты + интеграция шагов 0–6
   (документ 6 §R7; документ 5 §3).
4. Вызовы существующих recovery-методов слоёв (engine/vpm/ledger) и
   RecoverySession (документ 4 §7).
5. Отчёт R6/R7 внутренней структуры (§4.5/§5.5); публичный исход —
   только закрытый RecoveryOutcome.
6. Тесты verification/h7_6_r6/ и verification/h7_6_r7/ по §10.
7. SHA-256-контроль защищённых пакетов до/после каждой поставки
   (документ 6 §0).

### 8.2 Явно НЕ требуемое — исключается из плана (опциональная сложность)

| Механизм | Почему исключён | Источник запрета/не-требования |
|---|---|---|
| Персистентное RecoverySession-состояние / session-journal | сессия в-памяти; крашнутый recovery — рестарт с нуля | машина §5; задача §6.1 |
| Чекпоинты recovery | «продолжить с места отказа» не существует | машина §5 п.3 |
| Авто-retry recovery-циклов | автоповтор deliver/session после отказа запрещён | машина §2.8; Stage 0 §12 п.7 |
| Автоочистка/автоусечение/авто-INIT | запрещены (авто-переход BLOCKED→COMPLETE запрещён) | машина §2.10; документ 5 §7; документ 2 §9 |
| Migration machinery / secondary storage / репликация | вне v1; персональная среда; владелец перезапускает прогоны | документ 6 §0 (разрешённые файлы); задача §1 |
| Дополнительные индексы/кэши | не требуются ни одним гейтом; объёмы персональные | отсутствие требования в Stage 0 |
| Фоновый recovery / многопроцессность | однописатель; конкурентность вне v1 | L-19; S-02 |
| Снимки в минимальном R7 | опциональны, не влияют на гейты | документ 4 §8; §3.4 |
| Metadata-якорные проверки C-8/C-9/C-11 (Mode N) | неисполнимы — деградация в отчёте | план R5 §19.1 |
| Персистентный watermark | запрещён (L-5; S-04) | матрица приёмки S-04 |

### 8.3 Возможности упрощения (без ослабления корректности)

1. **Не дублировать N0–N4:** R6/R7 потребляют R5-отчёт; второй
   независимой копии проверок нет (задача §5.3; план R5 §16.2).
   Инвариант-защита: граница K и целостность до R6 приходят
   ТОЛЬКО из R5; tests §10 закрепляют (попытка запустить R6 от
   BLOCKED-отчёта → отказ).
2. **Не переизбирать RecoverySession:** вызов как есть; E1–E6/K2a
   остаются в защищённой композиции. Инвариант: ED-29/30/31
   не меняются (документ 4 §7).
3. **Не расширять публичные контракты:** закрытый словарь ошибок
   документ 4 §6 уже содержит RestoreRefusedError/RestoreDigestError;
   RecoveryOutcome покрывает исход; H76-словарь Mode N закрыт
   (документ 4 §6 прим.). Ноль новых кодов (§11).
4. **Не писать на диск в R6/R7 вообще:** проверка/классификация —
   код; мутация — только владельческие runbooks вне движка.
5. **Не персистентить recovery-артефакты:** durable-следы — только
   легитимные recovery-записи в журналах (машина §5).
   Требует одобрения владельца: НЕТ (это уже норма).
6. **Отчёт как возвращаемое значение, не файл:** повторная
   детерминированная вычислимость делает персистентность отчёта
   ненужной (машина §5 п.1; задача §6.4).
   Требует одобрения: НЕТ.
7. **Отказ от witness-компонентов в Mode N:** witness-каталог
   отсутствует структурно (документ 2 §1); Stage 0 witness-гейты
   помечены НЕПРИМЕНИМЫ в Mode N (документ 2 §10; §19.1).
   Требует одобрения: НЕТ (ратифицированное сужение).

### 8.4 Персональная исследовательская модель (задача §9.4)

Минимальная операционная модель, сохраняющая все гарантии:
* валидация fail-closed; при отказе — ТОЧНОЕ блокирующее условие в
  отчёте (код закрытого словаря + инвентарь);
* хранилище сохраняется; авто-ремонт отсутствует;
* оператор может прекратить/перезапустить прогон ратифицированными
  процедурами (RB-1…RB-7; TRUNC-1/RST-1/INIT-1 — документ 5 §7/§9);
* никакое ложное продолжение и никакой ложный backtest-результат:
  ложное подтверждение исключено каскадом гейтов (Stage 0 §11; §12).
* Остающиеся необходимыми гарантии при этой модели:
  (i) детерминированность повторной валидации; (ii) Exactly-once в
  доказанном объёме (Stage 0 §10); (iii) verbatim-инжекция без
  пересборки; (iv) якорная двусторонняя сверка; (v) честная
  блокировка RESUME; (vi) ноль дисковых мутаций движком.
* Что допустимо НЕ строить при этой модели: HA-механики, дежурные
  watchdog'и, репарационные job'ы, распределённую координацию.

---

## 9. ФАЙЛОВАЯ КАРТА РЕАЛИЗАЦИИ (задача §10; план, НЕ создание файлов)

Существующая структура пакета достаточна; НИКАКИХ новых каталогов,
никаких placeholder-модулей, никакого резервирования имён.

| # | Путь | Ответственность | Публ./прив. | Зависимости | Разрешённые импорты | Запрещённые импорты | Состояние | I/O | Read-only | Тест-файл | Статус |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | `audit_ledger/journal.py` (+ виртуальные журналы слоёв) | R6(a): публичный метод restore_records — РОВНО контракт C-1 | публичный метод | существующий класс | существующие | новые внешние | состояние журнала (существующее) | НЕТ дискового | Н/Д (мутация in-memory журнала — ратифицированная) | verification/h7_6_r6/test_restore_records.py | ОБЯЗАТЕЛЬНО (OD-NEW-3) |
| F2 | `virtual_position/manager.py` | R6(a): публичный register_slot_identity — РОВНО C-2; приватный _register_slot_identity не меняется | публичный метод | существующий класс | существующие | новые внешние | реестр слотов (существующий) | НЕТ | Н/Д | verification/h7_6_r6/test_register_slot_identity.py | ОБЯЗАТЕЛЬНО (OD-NEW-3) |
| F3 | `durable_persistence/recovery/replay.py` | R6(б): N5-драйвер (порядок pj→ej→aj; post-проверки; 2.5–2.7; ReplayResult) | внутренний модуль пакета; типы результата — непубличные | F1/F2, R5-отчёт, слои | stdlib + durable_persistence.{recovery,flush,storage} + публичные API слоёв (документ 4 §0.1) | broker/live/execution-активация; сеть/секреты; время | без сохраняемого состояния | ТОЛЬКО чтение | ДА (диск) | verification/h7_6_r6/test_replay.py | ОБЯЗАТЕЛЬНО |
| F4 | `durable_persistence/recovery/crosslayer.py` | R7: N6-гейты 5a/5b/5c; C-6 deliver; RecoverySession-оркестрация; N7 приёмка; FinalRecoveryReport | внутренний модуль; публичный исход — только RecoveryOutcome | F3, glue, слои | как F3 + execution_audit_glue (публичный Coordinator) | как F3 | без сохраняемого состояния | ТОЛЬКО чтение | ДА (диск) | verification/h7_6_r7/test_crosslayer.py | ОБЯЗАТЕЛЬНО |
| F5 | `verification/h7_6_r6/conftest.py` | harness R6: bootstrap sys.path; маркеры h7_6_r6/windows_integration; переиспользование фабрик/коррупторов R5 | тестовая инфраструктура | R5 conftest-прецедент | pytest, importlib | — | нет | tmp_path-изоляция | — | — | ОБЯЗАТЕЛЬНО |
| F6 | `verification/h7_6_r7/conftest.py` | harness R7 (тот же прецедент) | тестовая инфраструктура | R5/R6 conftest | как F5 | — | нет | tmp_path | — | — | ОБЯЗАТЕЛЬНО |
| F7 | Тест-файлы §10.1/§10.2/§10.3/§10.4 | см. §10 | — | — | — | — | — | — | — | — | ОБЯЗАТЕЛЬНО по списку §10 |

Правила карты:
* F3/F4 не создают НИКАКИХ новых публичных типов/ошибок; результат —
  внутренние структуры; наружу — только закрытый RecoveryOutcome и
  существующие ошибки словаря (§11).
* F1/F2 — единственные изменения защищённых пакетов; построчный
  git-контроль «только добавленные методы»; SHA-256 до/после
  (документ 6 §0/§R6); отдельный аудит поставки.
* Никаких изменений в `durable_persistence/{platform,storage,flush}/`
  — их read-поверхности потребляются как есть.
* Если владелец выберет ветку A с ратификацией формы терминала —
  добавляется ТОЛЬКО поле отчёта F4 (без нового кода статуса).

---

## 10. ТЕСТОВАЯ АРХИТЕКТУРА (задача §11; тесты НЕ создаются в этой задаче)

Конвенции (прецедент R2–R5; OD-NEW-5 pytest): conftest с детерминированным
bootstrap sys.path; маркеры `<stage>`/windows_integration; переиспользование
FakeWindowsApi из conftest R2 (importlib, единый источник); tmp_path-изоляция
с Windows-стилем путей; фабрики хранилища (init_storage R3) и flush-циклов
(публичный FlushCoordinator R4) с честными формулами record_sha256 слоёв;
коррупторы — ТОЛЬКО тестовый код над синтетическими хранилищами
(production read-only проверяется структурно). Никакой случайности;
системное время не используется (фиксированные строки времени — данные).

### 10.1 R6-тесты (verification/h7_6_r6/)

| Требование задачи §11.1 | Тест (план) | Ожидание | Источник нормы |
|---|---|---|---|
| Соответствующие EJ/PJ записи | test_replay::restore_full_history | restore до границы K; continuity/digest зелёные | Stage 0 §5 |
| Отсутствующая EJ-запись (дыра) | test_replay::hole_in_confirmed_history | отказ смежности/continuity → BLOCKED-класс | R-02; документ 6 §R6 negative |
| Отсутствующая PJ-запись | аналогично PJ | отказ → BLOCKED | Stage 0 §6 |
| Дубликат записи | test_replay::duplicate_record_index | отказ смежности | Stage 0 §12 п.2 |
| Противоречащая запись (payload-подмена) | test_replay::payload_substitution | RestoreDigestError | R-01/R-03 |
| Нарушение порядка EJ | test_replay::ej_original_order_violation | отказ; никакой пересортировки | Stage 0 §2.4/§5 |
| Неверное identity-отношение (6 полей) | test_replay::identity_formula_unchanged | R-04: дайджест-композиции == audit_ledger.reconcile; формулы не менялись | R-04 CODE-VERIFIED |
| Непустой журнал → refusal | test_restore_records::refusal_on_nonempty | RestoreRefusedError | документ 4 §4 |
| register_slot_identity: дубликат с иным identity | test_register_slot_identity::duplicate_conflict | отказ; идентичный — идемпотентен | документ 4 §5 |
| Границы подтверждения: restore за K | test_replay::no_restore_beyond_confirmed_boundary | R6 не загружает ничего за границей R5 | N4; досье §3 Q6 |
| Изоляция кандидата частичного ACK | test_replay::candidate_not_accepted_not_replayed | кандидат задокументирован; K=G−1; в restore не входит | досье §3 Q2/Q6; ack_chain.py:268–269 |
| Fail-closed исходы | test_replay::blocked_report_input_refused | запуск от R5 BLOCKED-отчёта → отказ без I/O | документ 4 §7 |
| Read-only гарантии | test_replay::zero_disk_writes (структурный: grep/AST-контроль + tmp_path-мониторинг) | ноль записей в дерево-зону | Stage 0 §12; §4.4 |
| Защищённые пакеты: построчный diff | test_restore_records::only_added_methods | git diff = только добавленные методы (поставка-аудит) | документ 6 §R6 |

### 10.2 R7-тесты (verification/h7_6_r7/)

| Требование задачи §11.2 | Тест (план) | Ожидание | Источник |
|---|---|---|---|
| Валидный R5+R6 вход → полный путь | test_crosslayer::complete_recovery_green | RECOVERY_COMPLETE на K; next=K+1 | Stage 0 §11; документ 5 §3 Шаг 6 |
| Заблокированный R5-вход | test_crosslayer::r5_blocked_refused | отказ до N6 | документ 4 §7 |
| Заблокированный R6-вход | test_crosslayer::r6_failed_refused | отказ | машина §2.8 |
| Неполные доказательства | test_crosslayer::incomplete_evidence | BLOCKED; ничего не додумывается | Stage 0 §8.3 п.2 |
| Повторяемая RecoverySession | test_crosslayer::session_repeatable_on_same_storage | детерминированный исход при повторе | машина §5 |
| Прерванная сессия | test_crosslayer::interrupted_session_restarts_from_zero | полный повтор; нет «продолжить с места отказа» | машина §5 |
| Рестарт на неизменённом хранилище | test_crosslayer::same_bytes_same_verdict | тот же исход | машина §5 п.1 |
| Финальная приёмка — все условия §11 | test_crosslayer::acceptance_conditions_1_to_9 | каждый пункт как отдельная проверка | Stage 0 §11 |
| НЕТ ложного RECOVERY_COMPLETE | test_crosslayer::no_false_complete (пер-класс нарушений) | каждое нарушение-строка таблиц 8.1/8.2 и матрицы §9 → BLOCKED | документ 6 §R7 negative |
| RESUME остаётся заблокированным | test_crosslayer::resume_epoch_continuation_unavailable | EPOCH_CONTINUATION_UNAVAILABLE; верификации доступны | S-03; L-18 |
| flush-разрешение ≠ recovery-результат | test_crosslayer::flush_permission_distinct | после COMPLETE flush разрешён владельцем; после BLOCKED запрещён; авто-подача отсутствует | документ 4 §7; машина §2.9 |

### 10.3 N-07(v) веточные тесты (УСЛОВНЫЕ — реализуются только для выбранной владельцем ветки)

| Ветка | Условный тест (план) | Примечание |
|---|---|---|
| A | test_crosslayer::branch_a_terminal_complete_no_flush | требует ратификации формы терминала (гейт §13); до ратификации НЕ пишется |
| B | test_r4_correction::prev_resolution_accepts_candidate (в verification/h7_6_r4-расширении или новой задаче) | требует отдельного владельческого разрешения на R4; вне дефолтного плана |
| C1 | веточно-специфичного кода НЕТ; тест существующей классификации B-31N/TRUNC-1-предпосылок уже покрыт R5 | процедура вне движка |
| C2 | test_recovery::old_root_archive_readonly + обычный init-путь R3 | существующие ратифицированные процедуры |

### 10.4 Структурные тесты и тесты безопасности (в обоих наборах)

* Записи из R6/R7 в дерево-зону — структурный запрет (AST/grep +
  runtime-мониторинг tmp_path; прецедент G57/G63 R5).
* Отсутствие broker-API/ордеров/отмен/активации исполнения
  (grep-контроль поставки; S-01/L-17).
* Неизменность контрактов защищённых пакетов (SHA-256; R-05).
* Неослабление R4-A: строгий парсер не вызывается ни с чем, кроме
  байт-в-байт канонических данных; зонд-путь — только §7.3-форма
  (досье §3 Q4; план R5 §7.3).
* Скрытая дисковая мутация — отсутствует (§10.1 read-only тест).
* Молчаливое продвижение поколения — отсутствует (next=K+1 только в
  отчёте COMPLETE; N4/hвост-логика R5 не трогается).
* Молчаливая активация RESUME — отсутствует (S-03 тест).
* Якорные формулировки: диагностики не заявляют глобальный порядок
  (F-03 текст-контроль; L-1).

### 10.5 Команды выполнения (PowerShell, для будущих задач приёмки; СЕЙЧАС НЕ выполняются)

```powershell
# R6
python -m pytest verification\h7_6_r6 -q
# R7
python -m pytest verification\h7_6_r7 -q
# Регрессия смежных принятых наборов (контрольный, не обязательный для этапа):
python -m pytest verification\h7_6_r5 -q
python -m pytest verification\h7_6_r4 -q
# Windows-интеграционные маркеры (только на Windows-машине владельца):
python -m pytest verification\h7_6_r6 -q -m windows_integration
python -m pytest verification\h7_6_r7 -q -m windows_integration
# Контроль защищённых пакетов (до/после поставки R6):
Get-ChildItem -Recurse durable_persistence, virtual_position, virtual_execution, audit_ledger, execution_audit_glue -Filter *.py | Get-FileHash -Algorithm SHA256
```
Конвенция команды этапа: `python -m pytest verification/h7_6_<stage> -q`
(документ 6 §0; OD-NEW-5 pytest). Полная регрессия существующих
наборов НЕ запускается по правилам этапа (код защищённых пакетов не
менялся — но контрольный diff обязателен).

---

## 11. ПУБЛИЧНЫЕ КОНТРАКТЫ, ОШИБКИ И СОСТОЯНИЯ — ИНВЕНТАРЬ (задача §12)

### 11.1 Переиспользуется как есть

| Категория | Перечень | Источник |
|---|---|---|
| Recovery-исход | RecoveryOutcome {RECOVERY_COMPLETE, RECOVERY_BLOCKED} — закрытый enum | results.py:51–70; документ 4 §3 |
| Состояния | закрытые 10 RECOVERY_STATES + переходная таблица | машина §1/§3 |
| Ошибки | закрытый словарь документ 4 §6: StorageUnavailable/StorageInitRefused/PersistenceFormat/UnknownArtifact/WriteOnceViolation/SegmentOrder/ChainGap/Branch/Corruption/AckStateUnprovable/ConfirmedArtifactMissing/VerifyFailed/**RestoreRefused/RestoreDigest**/UnfinishedCycle/StorageIO + журнальный словарь Stage 0 | документ 4 §6 |
| Гейты | H76-C-4…C-16 (Mode N-сужение: C-13 без witness-связок; C-14/C-16 НЕПРИМЕНИМЫ) | машина §4; §19.1 |
| Блокирующие коды | H76-B-01…B-37N (Mode N) | документ 2 §7/§8; документ 4 §6 |
| Слой-API | recover()/recovery_status/incomplete_fills/verify_chain/deliver/RecoverySession — §3.2 таблица | код baseline |
| Restore-контракты | C-1 restore_records, C-2 register_slot_identity | документ 4 §4/§5 |

### 11.2 Требуются ли новые публичные коды/enum/состояния: НЕТ

Проверено по каждому новому результату R6/R7: исход — RecoveryOutcome;
ошибки — закрытый словарь; состояния — закрытая машина; RESET-исходы
— текст отчёта; деградация — подстатус отчёта
(RECOVERY_COMPLETE_WITH_DEGRADATION — внутренний, Stage 0 §11 прямо
запрещает третье состояние машины); диагностический класс 5c —
«ложных отказов нет» (машина §4). ГЭЙТОВ-ИСКЛЮЧЕНИЙ НЕТ.

**Гэп, требующий ТОЛЬКО ратификации формы (не кода):** ветка A —
поле терминального отчёта «COMPLETE на G без продолжения записи»
(§6.2): источник-требование — досье §4.1; существующие контракты не
выражают исход (RecoveryOutcome не имеет третьего значения и
добавлять его запрещено); минимальное предложение — текстовое поле
отчёта R7 + владельческая ратификация формулировки; решение за
владельцем (§13, строка 1a).

---

## 12. ПОСЛЕДОВАТЕЛЬНОСТЬ РЕАЛИЗАЦИИ (задача §14; план, НЕ авторизация)

### Phase 0 — Владельческие решения (ДО любой реализации)

1. N-07(v): выбор A/B/C1/C2 (досье §9.4) — обязателен ДО терминальных
   полей R7 и ДО любых путей продолжения записи на хранилище с
   кандидатом; C1/C2-процедуры и базовая R6/R7-архитектура от выбора
   НЕ зависят (§6.1) — т.е. R6/R7 можно реализовывать при любом
   невыбранном статусе, но веточно-специфичные тесты/поля — только
   после выбора.
2. Ветка A: ратификация формы терминального отчёта (§11.2 гэп).
3. Подтверждение деградационных формулировок Mode N (C-8/C-9/C-11
   НЕПРИМЕНИМЫ; подстатус деградации) — уже норма плана R5 §19.1;
   требуется только признание в приёмке R7.
4. Разрешение НАЧАЛА этапа R6 (L-20: ратификация ≠ разрешение
   реализации; поэтапный явный запуск) — отдельное владельческое
   «R6 authorized».

### Phase 1 — R6 реализация (минимальная независимо тестируемая поставка)

* Предпосылки: Phase 0 п.4; baseline фиксируется; SHA защищённых
  пакетов снимается до.
* Объём: F1+F2 (ровно OD-NEW-3) + F3 + F5 + тесты §10.1.
* Allowed paths: только §9 карта; stop-условие этапа: выход за scope
  R6(a) (документ 6 таблица).
* Acceptance (документ 6 §R6): восстановление 3 журналов до границы
  K; verify_continuity зелёный; per-record digest зелёный;
  дайджест-сверка digest(); refusal на непустой; digest-mismatch →
  RestoreDigestError; структурные тесты read-only; построчный git diff
  защищённых пакетов = только добавленные методы.
* Команда приёмки: §10.5 R6-блок.

### Phase 2 — R6 аудит и приёмка

* Исходный аудит по образцу принятых коррекций (прецедент
  R5_CORRECTION_R5D_AUDIT_REPORT.md): построчная сверка с
  документ 4 §4/§5 и документ 6 §R6; SHA-256-сравнение защищённых
  пакетов; структурные проверки (ноль записей, ноль новых публичных
  кодов, якорные формулировки); Windows-приёмка владельцем
  (маркер windows_integration) — владелец решает.
* Регрессия: контрольный diff; тестовые наборы R5/R4 — без изменений
  файлов.

### Phase 3 — R7 реализация (минимальная независимо тестируемая поставка)

* Предпосылки: R6 принят; ветка N-07(v) известна для веточных полей
  (базовая архитектура — известна и без неё, §6.1).
* Объём: F4 + F6 + тесты §10.2 (+ веточные §10.3 только для
  выбранной ветки).
* Acceptance (документ 6 §R7): синтетическая история
  fill/reset/AJ → COMPLETE; каждое нарушение-строка таблиц 8.1/8.2 и
  матрицы §9 → BLOCKED; якорные формулировки (L-1 текст-контроль);
  RESUME заблокирован; flush-разрешение различено; повторяемость.
* Команда приёмки: §10.5 R7-блок.

### Phase 4 — R7 аудит и приёмка

* Аудит: полный источник-сверка (Stage 0 §8–§11 против кода);
  структурные тесты; «каждое нарушение-строка представлено тестом»
  (документ 6 §R7 negative) — построчная трассировка.
* Финальные условия: ноль новых публичных кодов; read-only;
  RESUME-гейт; отчётные поля §5.5; приёмка владельцем.
* Далее по графу: R8 (краш-валидация; зависимость R7 — документ 6
  §R8) → R9 (e2e + runbooks) — вне настоящего плана.

Правила: R6 и R7 НЕ объединяются в один пакет (задача §14);
реализация НЕ авторизуется настоящим планом.

---

## 13. ГЕЙТЫ ОДОБРЕНИЯ ВЛАДЕЛЬЦА (задача §15)

Ни один гейт не помечен одобренным без явного разрешения в
репозитории. План — НЕ разрешение; ратифицированное ограничение —
НЕ разрешение реализации (L-20).

| # | Решение | Требуется ДО | Причина | Затронутая защищённая стадия | Статус одобрения |
|---|---|---|---|---|---|
| 1 | N-07(v): выбор A/B/C1/C2 | Веточные поля отчёта R7; любые пути продолжения записи на хранилище с кандидатом; веточные тесты §10.3 | Межэтапная несовместимость не устранена; досье §9.4 — решение НЕ принято | R4 (в ветке B); семантика ACK_COMMIT | НЕ одобрено (досье §9.4; настоящий план не выбирает) |
| 1a | Ветка A: ратификация формы терминального отчёта «COMPLETE на G без продолжения» | Реализация ветки A | Протокол исход не описывает (досье §4.1 п.8) | Отчётность R7 | НЕ одобрено |
| 1b | Ветка B: коррекция prev-резолюции R4 (файлы, тесты, аудит-дополнение R4-A) | Любое изменение `flush/**` | Защищённая стадия; план R4 §14 | R4/R4-A | НЕ одобрено (досье §4.2) |
| 2 | Старт этапа R6 (авторизация реализации) | Phase 1 | L-20: поэтапный явный запуск; ратификация ≠ разрешение | — (поставка R6(a) затрагивает журналы/VPM в ратифицированном исключении) | НЕ одобрено |
| 3 | R6(a): добавление restore_records/register_slot_identity | Phase 1 (внутри авторизованного R6) | OD-NEW-3 ACCEPT WITH STRICT SCOPE — РАЗРЕШЕНИЕ УЖЕ ВЫДАНО ратификацией 2026-12-09 (документ 9); поставка требует отдельного аудита + SHA-контроля | journals/VPM (H7.3–H7.5 пакеты) | РАЗРЕШЕНИЕ ВЫДАНО (OD-NEW-3); исполнение — только при авторизованном достижении R6 |
| 4 | R5 изменения | — | Не требуются ни одной веткой (§6.6) | R5 | Н/П — не запрашивается |
| 5 | Новые публичные ошибки/коды H76/состояния/enum | — | Закрытые контракты достаточны (§11.2) | документ 4 §6; машина §1 | Н/П — не запрашивается |
| 6 | Владельческие дисковые процедуры (C1: удаление частичного ack + TRUNC-1; исполнение runbooks) | При встрече состояния (до каскадного приёма) | Существующие ратифицированные runbooks — документ 5 §7/§9; OD-H76-10/C-8 | — (вне движка) | Класс операций ратифицирован; конкретное исполнение — владелец |
| 7 | Storage-root abandonment/reinit (C2) | При решении владельца о новом корне | RB-6/RB-7/INIT-1 ратифицированы; L-11 — владельческая запись | — | Класс операций ратифицирован; исполнение — владелец |
| 8 | RESUME (продолжение эпох) | Вне H7.6 v1 | OD-H76-3 DEFER_PENDING_EVIDENCE; L-18; S-03 | RESUME-семантика слоёв | НЕ одобрено; план блокирует честно |
| 9 | Любое отклонение от L-1…L-22 | — | Правило документ 6 (лист ограничений): удаление/смягчение — только отдельной ратификацией | весь лист | НЕ одобрено; план не отклоняется |
| 10 | Ретроспективные правки принятых поставок R2–R5 или досье N-07(v) | — | Защищённые поверхности; досье принято | R2/R3/R4/R5; досье | НЕ одобрено; план не запрашивает |

---

## 14. ЯВНЫЙ ПЕРЕЧЕНЬ НЕРЕШЁННЫХ НОРМАТИВНЫХ ВОПРОСОВ (задача §13 п.15)

1. **N-07(v) выбор ветки** — за владельцем (досье §9.4; §13 строка 1).
2. **Форма терминального отчёта ветки A** — НЕ УСТАНОВЛЕНО
   ИСТОЧНИКАМИ; требуется ратификация (§11.2; §13 строка 1a).
3. **Mode N metadata-якорная деградация** — ратифицированное сужение
   (план R5 §19.1); владелец может дополнительно запросить
   metadata-якорные проверки в Mode N — тогда это расширение
   закрытой схемы metadata v1 = отдельное владельческое решение
   (схема ратифицирована R4-A; расширение запрещено без ревизии).
4. **RECOVERY_COMPLETE_WITH_DEGRADATION** — внутренний подстатус
   отчёта (не третье состояние): подтверждение владельцем в приёмке
   R7 (Stage 0 §11; §2.3 C-1).
5. **Протокольная легализация C1 ПОСЛЕ каскадного приёма** —
   отсутствует (досье §4.3 п.12); вопрос остаётся в листе досье.
6. **R8-B (real power-loss) evidence** — вне этого плана; R9 не
   принимается без него (документ 6 §R8; U9 UNPROVEN).
7. **Позиция досье/плана в реестре владельца** — вопрос N-07(v) в
   OD-H76-реестре отсутствует; внесение выбранного решения —
   владельческая операция (досье §1.3).

## 15. ФИНАЛЬНАЯ ОЦЕНКА ГОТОВНОСТИ К РЕАЛИЗАЦИИ (задача §13 п.16 / §16)

**Готовность: РЕАЛИЗАЦИОННО-ГОТОВ после Phase 0 гейтов.** Для выдачи
будущих задач R6/R7 нового архитектурного расследования НЕ требуется
(цель задачи §0 достигнута): все обязанности распределены по
первоисточникам (§2.4), компоненты и контракты поименованы (§4/§5/§9),
тесты спланированы построчно (§10), ошибки/состояния закрыты
существующими типами (§11), последовательность и гейты явные (§12/§13).

* **R6 без вскрытия R2–R5:** ДА — R6(б) целиком в новом модуле
  recovery/; R6(a) — единственное ратифицированное исключение
  (добавление двух методов; существующие строки не меняются).
* **R7 без вскрытия R2–R5:** ДА — целиком новый модуль recovery/
  + вызовы существующих публичных API (включая RecoverySession).
* **Независимо от N-07(v):** вся общая архитектура §6.1 (R6 целиком;
  N6-гейты; сессия; приёмка; отчёт) — реализуема при невыбранном
  N-07(v).
* **Ожидает владельца:** веточные поля (A-терминал), любые
  изменения R4 (B), дисковые процедуры (C1/C2 — исполнение), RESUME.
* **Простейшая корректная операционная модель:** §8.4 — fail-closed
  отчёт + сохранение хранилища + владельческие runbooks + детерминированный
  повтор.
* **Перманентно fail-closed:** авто-переход BLOCKED→COMPLETE; любые
  мутации verbatim; re-index/пересортировка; дописывание
  недостающих записей; восстановление позиции «как применённой» по
  одному EJ; реконструкция AJ из EJ; приватные мутации слоёв;
  авто-повторы delivery/session; активация исполнения; время в
  порядке/подтверждении; принятие пустого хранилища за новое
  (Stage 0 §12 п.1–10; машина §2.10).
* **Самая ранняя безопасная точка возврата фокуса к историческому
  бэктестингу/исследованиям:** после приёмки R7 (Phase 4) система
  уже умеет: durable запись (R2–R4), truthful-валидацию границы
  (R5), восстановление слоёв (R6) и полную приёмку recovery с
  разрешением flush_after_recovery (R7). R8/R9 закрывают
  evidence-классы (краш-валидация, e2e-приёмка runbooks) — они
  обязательны для финального принятия v1 (документ 6 §R9), но
  исследовательские прогоны на новом корне с полным recovery-путём
  возможны сразу после R7-приёмки при условии принятия владельцем
  остаточных ограничений (L-лист: U9 UNPROVEN до R8-B; PI-2 NOT
  COVERED; RESUME заблокирован; OD-NEW-2 α — координированная утрата
  поколения необнаружима). Рекомендация плана: не переносить фокус
  ДО приёмки R7; после — R8-A можно исполнять параллельно
  исследовательским прогонам, R8-B — по чек-листу владельца.

**ЯВНЫЕ ЗАЯВЛЕНИЯ:** вариант N-07(v) НЕ выбран; реализация НЕ
авторизована; ратифицированные ограничения не изменены; RESUME не
реализуется; новые публичные коды/состояния не изобретены; защищённые
пути не изменены; ни один файл реализации/тестов не создан.

---

## 16. САМОАУДИТ (задача §18 — 23 пункта; все выполнены)

1. Baseline `052f7b24b7f157ff647778ab89398dc3df2092bc` совпадает
   (checkout, чистое дерево) — §1. 2. Досье N-07(v) прочитано
   полностью (байт-идентично поставленному; использовано как источник
   решений) — §1/§6. 3. Первоисточники инспектированы (§2.1, 17
   позиций). 4. Контракты R2–R5 инспектированы (§3.1–3.2, код-строки).
   5. R6/R7 разделены по источникам (§2.4 — развилка 2.5–2.7 vs
   2.8–2.9). 6. N0–N4 не дублируется (§4.2 R6-1; §8.3 п.1).
   7. Все четыре ветки сохранены (§6.2–6.5). 8. Общая архитектура
   отделена (§6.1/§6.6). 9. Решение владельца НЕ принято (§6, §15).
   10. RESUME не авторизован (§5.6/§6.6/§13 строка 8). 11. Новые
   публичные коды/состояния не изобретены (§11.2 — вывод НЕТ; гэп
   ветки A описан как ратификация формы, не код). 12. Защищённые
   файлы не изменены (git status: только новый настоящий файл).
   13. Реализация/тесты не созданы. 14. Краш/рестарт-сценарии покрыты
   (§7, 12 строк). 15. Read-only гарантии явные (§4.4, §9 F3/F4,
   §10.4). 16. Рекомендации по упрощению обоснованы (§8.2/8.3 —
   каждая с источником). 17. Файловая карта реалистична (§9 — 7
   позиций, без placeholder). 18. Тест-стратегия полна (§10.1–10.5,
   все категории задачи). 19. Последовательность независимо
   исполнима (§12, Phase 0–4). 20. Гейты владельца явные (§13, 10
   строк; «РАЗРЕШЕНИЕ ВЫДАНО» только для OD-NEW-3 — подтверждено
   документом 9/документ 6 §R6). 21. Каждый нормативный тезис имеет
   точную ссылку (по всему документу). 22. Ни один конфликт не
   скрыт (§2.3 C-1/C-2/C-3; §14). 23. Документ достаточен для выдачи
   будущих задач R6/R7 без нового архитектурного расследования (§15).

*Конец плана. Разделы 14–16 (нерешённые вопросы, готовность,
самоаудит) — финальные.*
