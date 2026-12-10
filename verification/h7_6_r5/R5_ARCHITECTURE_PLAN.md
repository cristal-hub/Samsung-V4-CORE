# SAMSUNG V4 CORE — H7.6 — R5 — TASK R5-0 — RECOVERY ENGINE ARCHITECTURE
# PLAN & NORMATIVE RECONCILIATION
# R5_ARCHITECTURE_PLAN.md — АРХИТЕКТУРНЫЙ ПЛАН RECOVERY-ДВИЖКА MODE N
# (ПЛАНИРОВАНИЕ ТОЛЬКО: КОД R5 НЕ ПИШЕТСЯ; НИКАКИХ ИЗМЕНЕНИЙ
#  PRODUCTION-КОДА И ТЕСТОВ)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 / R5 — Task R5-0 (архитектурное планирование и
нормативная сверка; реализация — будущий этап только после отдельного
разрешения владельца)
**Ожидаемый baseline HEAD:** `5610b06f4e54a6852ad4f19461cea95a8a61fbf0`
(branch `main`, cristal-hub/Samsung-V4-CORE) — подтверждён
`git rev-parse HEAD` (см. §1)
**Ревизия R5-0A:** корректировка плана по трём нормативным
неоднозначностям независимого аудита (ТЗ R5-0A): ISSUE A — граница
терминального исхода R5 (валидированная COMPLETE-граница, НЕ
RecoveryOutcome.RECOVERY_COMPLETE); ISSUE B — частичный ACK N-07(в)
без ослабления строгого парсера R4-A (новый §7.3); ISSUE C —
INITIALIZE_NEW вне read-only recovery-движка (новый §14.3).
Baseline R5-0A: `59b5a201680426f3c2f6f72a405b75861822b863` (§1).
Изменённые разделы: шапка, §0, §1, §3.3, §4, §5, §7.1, §7.3 (новый),
§14.3 (новый), §15, §16.2–§16.5, §17, §19.6 (новый), §20, §21, §22.
**Ревизия R5-0B:** N-07(v) ACK protocol compatibility review (ТЗ
R5-0B, ANALYSIS-ONLY): проверка совместимости нормативного приёма
частичного ACK (N-07(в), §7.3) с контрактами R4/R4-A. Ответы Q1–Q5,
таблица вариантов A/B/C и декларация «N-07(v) ACCEPTANCE vs R4-A
STRICT ACK RESOLUTION — NORMATIVE/IMPLEMENTATION INCOMPATIBILITY» —
новый §19.7; отзыв предложения TRUNC-1 в §19.6 (законность не
доказана); редакционные правки §16.2/§16.3 (отчёт R5-поставки —
валидированная COMPLETE-граница \| RECOVERY_BLOCKED). Семантика
N-07(в) НЕ изменена. Baseline R5-0B:
`98f020f5d6d08388bd0b51df91af90d197474e5d` (§1).
Изменённые разделы: шапка, §0, §1, §16.2, §16.3, §19.6, §19.7 (новый),
§20, §21, §22.
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.
**Дата:** 2026-12-10 (Europe/Moscow).
**Статус:** ПРОЕКТ (планирование; РЕАЛИЗАЦИЯ НЕ НАЧАТА; R6 и далее —
вне задачи; commit/push/PR/merge не выполнялись).

---

## 0. РЕЗЮМЕ И СТАТУС ОСТАНОВОЧНЫХ УСЛОВИЙ

Настоящий план свёрстан ТОЛЬКО после полного прочтения нормативных
источников (Stage 0 — 14 документов, Implementation Specification —
документы 1–8, Owner Ratification, решения владельца OD-NEW-1…5) и
фактического кода R2/R3/R4 (проверено по исходникам, не по отчётам).
Ревизия R5-0A (2026-12-10): повторная нормативная сверка по трём issues
независимого аудита — ISSUE A (терминальный исход R5), ISSUE B
(частичный ACK N-07(в)), ISSUE C (INITIALIZE_NEW вне движка); новые
прочтения — документ 6 §R5/§R6/§R7, документ 5 §2/§3/§7, документ 2
§1.2/§8 N-07, документ 3 §3.2/§3.2.1, RECOVERY_STATE_MACHINE §1/§2.9,
RECOVERY_PROTOCOL §11, STORAGE_DESIGN §3.8, C-9 (Owner Ratification
Checklist), serialization.py/ack_store.py/verify0.py (R4-A),
initialize.py/discovery.py (R3); выводы — §3.3 прим. 1, §7.3, §14.3,
§16.5, §19.6. Ревизия R5-0B (2026-12-10): N-07(v) compatibility review
(ТЗ R5-0B) — повторное независимое прочтение документ 2 §1/§1.2/§3/
§4/§8/§9, документ 3 §3.2/§3.2.1, документ 5 §2/§3/§7/§9 (RB-1…RB-7),
Owner Ratification Checklist (B-1/B-3/C-9), план R4 и отчёт аудита
R4-A, кода serialization.py/ack_store.py/verify0.py/coordinator.py/
schemas.py; выводы — §19.6 (уточнение: TRUNC-1 НЕ УСТАНОВЛЕН, отзыв),
§19.7 (новый: декларация несовместимости + варианты A/B/C); семантика
N-07(в) не изменена.

Все остановочные условия ТЗ R5-0 §12 проверены — НИ ОДНО НЕ СРАБОТАЛО:

| # | Остановочное условие ТЗ §12 | Результат проверки |
|---|---|---|
| 1 | Нормативная 10-состояний модель не найдена | **НЕ СРАБОТАЛО**: модель найдена — `RECOVERY_STATE_MACHINE.md` §1/§2 (Stage 0, Correction E, закрытый набор из 10 состояний), сохранена решением B-3 (Owner Decision Record 2026-12-09 §B: «Retain ten-state fail-closed model»), Mode N-заполнение — документ 5 §2. Воспроизведена дословно в §3 настоящего плана |
| 2 | Нормативные документы противоречат друг другу в recovery-решениях | **НЕ СРАБОТАЛО**: противоречий, блокирующих планирование, нет; специализация Stage 0 → Mode N является РАТИФИЦИРОВАННОЙ (B-1/B-3; документ 2 §10 — сводная таблица отличий; документ 5 §2 — Mode N-заполнение состояний). Выявленные уточнения (якорные гейты H76-C-8/9/11 Stage 0 не имеют источника данных в закрытой схеме metadata v1 Mode N; принадлежность incident-персистентности) задокументированы в §19 как СВЕДЕННЫЕ К ОГРАНИЧЕНИЯМ/ЗАМЕЧАНИЯМ, НЕ как неразрешимые конфликты — они не влияют ни на одно решение гейтов N0–N4 |
| 3 | ACK/metadata-цепочка неинтерпретируема согласованно | **НЕ СРАБОТАЛО**: семантика цепочки полностью определена (документ 2 §3/§4/§5; закрытые схемы R4-A; OD-NEW-1 — нумерация = позиция ack-цепочки); R4 реализовал голову цепочки; полная непрерывность 1..K — гейт N2 (R5) по документу 2 §7 N2 |
| 4 | Существующий R4 API недостаточен и требует защищённых правок | **НЕ СРАБОТАЛО**: публичная поверхность R2/R3/R4 достаточна для всего объёма R5 (см. §16.3); план НЕ требует ни одной правки защищённых файлов и ни одной правки уже поставленных пакетов R2/R3/R4 |
| 5 | PI-2 требуется для решения, недоказуемого в v1 | **НЕ СРАБОТАЛО**: ни одно recovery-решение гейтов N0–N6 не опирается на глобальный межжурнальный порядок (L-1; документ 2 §7 N6 — «гейты ЯКОРНЫЕ, НЕ порядковые»); все случаи, где вывод без PI-2 невозможен, определены как fail-closed (§9) |
| 6 | Предлагаемое recovery-действие мутирует/отбрасывает подтверждённые данные | **НЕ СРАБОТАЛО**: R5 — read-only классификация; вся планируемая поверхность не содержит ни одной операции записи/удаления/переименования (§16) |
| 7 | Граница пакета требует модификации R2/R3/R4 | **НЕ СРАБОТАЛО**: `durable_persistence/recovery/` — НОВЫЙ пакет; нормативный scope R5 документ 6 §R5; существующие пакеты не трогаются |
| 8 | Требуется владельческое решение | **НЕ СРАБОТАЛО**: все необходимые решения уже выданы владельцем и зафиксированы (B-1…B-6; OD-H76-1…11; OD-NEW-1…5; Q1–Q4/0B/R4-A; D1–D4); новые решения не требуются. Перечень УЖЕ находящихся у владельца вопросов (не новых) — §19 |

Вывод: планирование R5 выполнимо в полном объёме на нормативной базе
без остановки. Код и тесты НЕ создаются настоящей задачей.

---

## 1. BASELINE HEAD

| Объект | Значение | Проверка |
|---|---|---|
| Ожидаемый владельцем baseline HEAD (ТЗ R5-0B §10) | `98f020f5d6d08388bd0b51df91af90d197474e5d` | ТЗ R5-0B §10 |
| Фактический HEAD локального клона | `98f020f5d6d08388bd0b51df91af90d197474e5d` | `git rev-parse HEAD` — ТОЧНОЕ СОВПАДЕНИЕ; отклонение baseline отсутствует |
| Родительские коммиты | `59b5a20f` (R5-0A) → `98f020f5` (текущий HEAD) | `git log --oneline`: 98f020f → 59b5a20 → 5610b06 → 127ee6b |
| Рабочее дерево | чистое | `git status --porcelain` = пусто (до начала правок R5-0B) |
| Файлы, изменённые задачей R5-0B | РОВНО ОДИН: `verification/h7_6_r5/R5_ARCHITECTURE_PLAN.md` | `git status --porcelain` после правок: единственная запись ` M verification/h7_6_r5/R5_ARCHITECTURE_PLAN.md` |
| Коммиты | 0 | commit/push/PR/merge запрещены и не выполнялись |

Происхождение baseline: `127ee6b1` — поставка CORRECTION R4-A (строгие
canonical bytes + закрытые схемы Mode N v1, отчёт ЧАСТЬ II
`R4_IMPLEMENTATION_AUDIT_REPORT.md`); `5610b06f` — план R5-0;
`59b5a20f` — загрузка владельцем исходного плана R5-0; `98f020f5` —
загрузка владельцем плана с ПРИМЕНЁННОЙ ревизией R5-0A (содержимое
плана побайтово равно поставке R5-0A; diff 59b5a20→98f020f5 затрагивает
только план, +363/−57). Задача R5-0B правит ЭТОТ файл, иные файлы не
создаются и не изменяются.

---

## 2. ИНВЕНТАРЬ НОРМАТИВНЫХ ИСТОЧНИКОВ (прочитаны ПОЛНОСТЬЮ)

### 2.1 Stage 0 — SAMSUNG_V4_STAGE_H7_6_PERSISTENCE (14 документов)

| Документ | Прочитанные разделы | Роль для R5 |
|---|---|---|
| `RECOVERY_STATE_MACHINE.md` (док. 9/14, Correction E) | §1 набор состояний (закрытый, 10), §2 таблица состояний 2.1–2.10, §3 сводная таблица переходов, §4 гейты H76-C-4…C-16, §5 идемпотентность | ПЕРВИЧНЫЙ источник 10-состояний модели (§3 настоящего плана) |
| `RECOVERY_PROTOCOL.md` (док. 5/14, Correction E + FINAL DOC CONSISTENCY AUDIT) | §0 принципы 1–9, §1 10 стадий, §2 STORAGE_DISCOVERY, §3 FORMAT_VALIDATION, §4 INTEGRITY_VALIDATION, §5 JOURNAL_RECONSTRUCTION, §6 POSITION_RECONSTRUCTION, §7 AUDIT_RECONSTRUCTION, §8 двусторонняя сверка EJ↔PJ (8.0–8.3, таблицы 8.1/8.2), §9 RESET-матрица R1–R7, §10 E2/E4, §11 условия RECOVERY_COMPLETE (п.1–9), §12 запрещённые действия 1–10 | ПЕРВИЧНЫЙ источник recovery-алгоритма, сверки PJ/EJ, RESET-классификации (§6, §8, §10 настоящего плана) |
| `STORAGE_DESIGN.md` (док. 2/14, Correction E) | §0, §1 требования 1–13, §2 сравнение вариантов, §3.1 раскладка, §3.2 формат сегмента, §3.3 фазы цикла + таблица состояний 1–10, §3.4 verify-then-commit, §3.5 metadata, §3.6 ACK/witness (3.6.1 теорема неразличимости, 3.6.2 трёхуровневое подтверждение, 3.6.3 альтернативы, 3.6.4 fallback), §3.7 storage_format.json, §3.8 инициализация/пустое хранилище, §3.9 перезапись/retention, §3.10 домены отказа, §4 атомарность, §5 обнаружение частичной записи, §6 восстановление после повреждения, §7 сложность/детерминизм | Источник семантики write-once, provable acknowledgement, строгого fallback, пустого хранилища; база Mode N-специализации (§7 настоящего плана) |
| `JOURNAL_OWNERSHIP_AND_DATA_MODEL.md` (док. 3/14, Correction D) | §1 принцип владельца, §2 (2.1 EJ, 2.2 PJ, 2.3 AJ нереконструируем, 2.4 конфиг-идентичность, 2.5 epoch/RESET, 2.6 состояние для восстановления), §3 запрет дублирования, §4 первичные/производные, §5 форматы артефактов (5.1 metadata, 5.2 INTACT — шесть условий, 5.3 ACK, 5.4 witness, 5.5 witness-000000), §6 закрытая таблица D-C (DC-1…DC-16) + главное правило fallback, §7 upstream-журналы не персистентятся, §8 точка согласованности (CP), §9 кеденс flush | Источник владельцев данных, шести условий целостности metadata, D-C-семантики (предка Mode N-классификации), запрета реконструкции AJ из EJ (L-21) |
| `SNAPSHOT_AND_REPLAY_DESIGN.md` (док. 6/14, Correction D) | §1–§8 полностью | Источник правил снимков (§13 настоящего плана) |
| `SCHEMA_VERSIONING_AND_MIGRATION.md` (док. 8/14) | §1 версии, §2 обнаружение неизвестной версии (п.1–8), §3 совместимость, §4 правила миграций | Источник правил FORMAT_VALIDATION (несовместимые версии → BLOCKED) |
| `SECURITY_AND_SAFETY_BOUNDARIES.md` (док. 7/14) | шапка + границы безопасности | Контекст ограничений (нет сети/секретов/времени) |
| `CRASH_CONSISTENCY_MATRIX.md` (док. 4/14, Correction D) | сценарии 1–19 + серия A1–A10 + W1–W9 + X1–X12 (все Mode N-исходы) | Предок классификации; в Mode N действует закрытая матрица N-01…N-17 (документ 2 §8) |
| `FAILURE_AND_CORRUPTION_MATRIX.md` (док. 10/14) | словарь H76-B-* | Источник кодов (Mode N-суффикс — документ 2 §7) |
| `H7_6_ARCHITECTURE_OVERVIEW.md`, `ARCHITECTURE_AUDIT_REPORT.md`, `IMPLEMENTATION_ROADMAP.md`, `OPEN_DECISIONS_AND_RISKS.md`, `H7_6_STAGE_0_FINAL_AUDIT_REPORT.md` | обзорно (шапки + релевантные разделы H76-DV-*) | Контекст; границы v1 |

### 2.2 Implementation Specification (документы 1–9)

| Документ | Прочитано | Роль для R5 |
|---|---|---|
| Документ 1 `H7_6_IMPLEMENTATION_SPEC_MASTER.md` (Correction G) | §1–§9, §10 (L-1…L-22), §11 (матрицы A-1…F-4, RAT-1…RAT-8), §12–§13 | Сводная архитектура Mode N; полный реестр L-1…L-22 |
| Документ 2 `MODE_N_ACK_AND_METADATA_PROTOCOL.md` (Correction G) | §1 раскладка, §1.1 паспорт, §1.2 временные файлы/закрытый перечень имён/классификация частичных файлов, §2 metadata schema, §3 ACK schema, §4 правила поколений (OD-NEW-1), §5 ацикличность, §6 порядок цикла, §7 гейты N0–N7, §8 crash-окна N-01…N-17, §9 запреты 1–11, §10 отличия от Stage 0 | ПЕРВИЧНЫЙ источник Mode N-классификации и гейтов восстановления (§5, §7 настоящего плана) |
| Документ 3 `WINDOWS_NTFS_DURABILITY_CONTRACT.md` | §2.5 пять свойств записи, §3.1 примитив, §3.2 crash-window семантика (W-α/W-β/W-γ; 3.2.1 частичный ACK — каскад N2–N6), §3.4 retry, §3.5 запреты, §5 U1…U9, §7 классы свидетельств R8 | Источник классификации частичных файлов (граница «имя ≤ K / имя > K») |
| Документ 4 `H7_6_API_AND_DATA_CONTRACTS.md` (Owner Ratification) | §0–§10 полностью | Источник API-контрактов, которые R5 переиспользует (§16.3), и типа RecoveryOutcome (док. 4 §3) |
| Документ 5 `H7_6_FAILURE_AND_RECOVERY_SPEC.md` (Correction F) | §1–§10 полностью: crash-модель, машина 10 состояний Mode N, пошаговый алгоритм §3, классификация §4, RESET/FILL §5, потеря AJ/домена §6, владельческое вмешательство §7 (TRUNC-1/RST-1/INIT-1), интеграция с glue §8, runbooks RB-1…RB-7 + incident records §9.1, наблюдаемость утраты последнего ACK §10 + OD-NEW-2 §10.3 | ПЕРВИЧНЫЙ источник Mode N recovery-алгоритма и владельческих путей (§5, §7, §14 настоящего плана) |
| Документ 6 `H7_6_IMPLEMENTATION_ROADMAP_R1_R9.md` (Owner Ratification) | §0 общие правила, R1–R9, граф зависимостей, таблица остановочных условий | НОРМАТИВНАЯ граница этапа R5: `durable_persistence/recovery/`, гейты N0–N4, классификация N-01…N-17, BLOCKED-диагностика с инвентарём; N5 — R6, N6 — R7 |
| Документ 7 `H7_6_ACCEPTANCE_AND_TEST_MATRIX.md` (Correction F) | строки A-04…A-08, S-01…S-06, I-01…I-03, RC-01/RC-02 (по индексу) | Требования приёмки, затрагивающие R5 |
| Документ 8 `H7_6_OPEN_DECISIONS_AND_IMPLEMENTATION_RISKS.md` (Owner Ratification) | §1 ND-1…ND-4, §2 BL-1…BL-10, §3 OD-NEW-1…5 + разборы, §4 TR-1…TR-8, §5 U1…U9, §6–§7 | Реестр решений владельца (все РЕШЕНЫ); U1…U9 — durability не заявлять |
| Документ 9 `H7_6_OWNER_RATIFICATION_IMPL_SPEC_2026-12-09.md` + `SAMSUNG_V4_STAGE_H7_6_OWNER_RATIFICATION/H7_6_OWNER_DECISION_RECORD_2026-12-09.md` | полностью | Ратифицированная основа: B-1…B-6, C-1…C-11, OD-H76-1…11, BL-1…10, L-1…L-22 с Mode N-уточнениями §G |

### 2.3 Существующая реализация (проверено по ИСХОДНОМУ КОДУ, не по отчётам)

| Поверхность | Файлы (прочитаны) | Факты, подтверждённые кодом |
|---|---|---|
| R2 платформа | `durable_persistence/platform/*.py` (6 файлов) | `durable_write_once(directory, filename, payload_bytes, *, _api=None, _clock=None)`; CREATE_NEW → WriteFile (проверка количества) → FlushFileBuffers → CloseHandle; `WriteOnceViolationError` на ERROR_FILE_EXISTS без ретрая; retry только для транзиентных {32, 5} |
| R3 хранилище | `durable_persistence/storage/*.py` (6 файлов) | `StorageRoot.from_path(directory, *, api=None)`; `discover_storage()` — read-only: паспорт, закрытые перечни записей корня/journals, reparse-граница (R3-B), обязательные каталоги R3-C (journals/{position_journal,execution_journal,audit_journal}, metadata, acks, snapshots; incidents — необязательная владельческая область, содержимое НЕ инспектируется R3); `init_storage(directory, *, mode, api=None)`; паспорт v1 — 7 обязательных ключей |
| R4 flush | `durable_persistence/flush/*.py` (11 файлов, полные тексты) | `canonical_bytes`/`parse_canonical_bytes` (R4-A: строгий canonical-парсер + побайтовая сверка `canonical_bytes(parsed) == raw`); закрытые схемы (`schemas.py`: SEGMENT_FIELDS — РОВНО 14 полей; METADATA_FIELDS — РОВНО 4; ACK_FIELDS — РОВНО 6; `validate_segment_schema`/`validate_metadata_schema`/`validate_ack_schema`); `AckStore.read_head()` (голова K; разрыв на уровне головы → ChainGapError; полная непрерывность 1..K — отложена к N2/R5 по docstring); `AckStore.resolve_prev_ack_sha256(generation)`; `read_ack_document(path)`; `resolve_confirmed_state(root_path, head)` (K=0 → нулевые границы Q2; K>0 → ack(K)+metadata(K)+hash-bind+cross-check границы); `resolve_prev_segment_state` (Q1 + привязка к metadata(K), "GENESIS" — единственное использование строки GENESIS в Mode N); `Verify0.verify(...)`; `FlushCoordinator.flush` (PRE-FLIGHT 0B п.1–8; `_check_no_unconfirmed_tail` — ТОЛЬКО по именам поколения G=head+1, содержимое не читается, recovery-разбор явно отнесён к R5); `flush_after_recovery` НЕ реализован (требует RecoveryOutcome — отчёт R4 §10 п.7) |
| H2 canonicalization | `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/validators/canonical.py`, `persistence.py`, `immutability.py` | `canonical_json` (sort_keys, компактные разделители, ensure_ascii, allow_nan=False), `canonical_sha256`, `deep_freeze`, `jsonable_copy` |
| Слои-владельцы (read-only поверхности) | `virtual_execution/engine.py` (`recover()`, `recovery_status`), `virtual_execution/journal.py` (verify_record/verify_digest/verify_continuity/digest), `virtual_execution/composition.py` (`RecoverySession`, ED-29/30/31), `virtual_position/manager.py` (`recover()`, `recovery_status`, `state_snapshot()`), `virtual_position/journal.py`, `audit_ledger/journal.py` (`verify_record/verify_digest/verify_continuity/last_audit_sha256/chain_anchor`), `audit_ledger/reconcile.py` (`record_identity_for_digest`, `reconcile(ej)`), `audit_ledger/ledger.py` (`verify_chain()`), `execution_audit_glue/coordinator.py` (`deliver()` → RECONCILED) | Публичные recovery-пути слоёв существуют и защищены; R5 использует ТОЛЬКО публичные API |
| Отчёты предыдущих стадий | `R2_AUDIT_REPORT.md`, `R3_AUDIT_REPORT.md`, `R3-A_CORRECTION_AUDIT_REPORT.md`, `R3_C_CORRECTION_AUDIT_REPORT.md`, `R4_IMPLEMENTATION_PLAN.md` (ревизия 0B), `R4_IMPLEMENTATION_AUDIT_REPORT.md` (ЧАСТИ I/II), корневой `R4_NORMATIVE_RECONCILIATION_REPORT.md` (находки F-1…F-6, решения D1–D4) | R4-A ЧАСТЬ II §24: закрытые схемы применяются также к предыдущим подтверждённым документам; §25 — единая классификация отказов без новых исключений; §11 — три whitelist-коллизии (у владельца); Q-5 — Windows-only NOT RUN |


---

## 3. НОРМАТИВНАЯ 10-СОСТОЯННАЯ МОДЕЛЬ ВОССТАНОВЛЕНИЯ
(воспроизведена дословно из первоисточника; НИКАКИХ новых состояний)

### 3.1 Точное нормативное местоположение

Первичный источник — Stage 0 документ
`01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/
SAMSUNG_V4_STAGE_H7_6_PERSISTENCE/RECOVERY_STATE_MACHINE.md`
(Stage 0 — Architecture Design — CORRECTION E, документ 9 из 14):

* §1 «НАБОР СОСТОЯНИЙ (минимум 10, закрытый — сохранён)» — закрытый
  перечень; граф легальных переходов; bootstrap-ветка только через
  явную владельческую инициализацию (Correction C).
* §2 «ТАБЛИЦА СОСТОЯНИЙ» — 2.1 STARTUP … 2.10 RECOVERY_BLOCKED.
* §3 «СВОДНАЯ ТАБЛИЦА ПЕРЕХОДОВ»; §4 гейты H76-C-4…C-16;
  §5 идемпотентность и повторные попытки.

Подтверждение сохранности модели для Mode N:

* Owner Decision Record 2026-12-09 §B **B-3 RATIFY WITH LIMITATIONS**:
  «Retain ten-state fail-closed model; prohibit BLOCKED → COMPLETE
  without a valid explicit recovery path. Mode N cases must not invent
  witness states or evidence».
* Документ 1 (MASTER) §2/§6: «Восстановление: десять состояний
  fail-closed (B-3)»; «Состояния: десять, как в Stage 0 (B-3)».
* Документ 5 §2: машина состояний Mode N с N-заполнением состояний
  (N0/N1 → STORAGE_DISCOVERY; формат/версии → FORMAT_VALIDATION;
  N2/N3/N4 → INTEGRITY_VALIDATION; N5 → JOURNAL/POSITION/AUDIT_
  RECONSTRUCTION; N6 → CROSS_LAYER_VERIFICATION; RESUME-гейт
  EPOCH_CONTINUATION_UNAVAILABLE в RECOVERY_COMPLETE).
* Документ 6 §R5: «Recovery-движок Mode N (10 состояний)».

### 3.2 Закрытый набор состояний (дословно, RECOVERY_STATE_MACHINE §1)

```
STARTUP
STORAGE_DISCOVERY
FORMAT_VALIDATION
INTEGRITY_VALIDATION
JOURNAL_RECONSTRUCTION
POSITION_RECONSTRUCTION
AUDIT_RECONSTRUCTION
CROSS_LAYER_VERIFICATION
RECOVERY_COMPLETE
RECOVERY_BLOCKED
```

Граф легальных переходов (RECOVERY_STATE_MACHINE §1, дословно):

```
STARTUP → STORAGE_DISCOVERY → FORMAT_VALIDATION → INTEGRITY_VALIDATION
        → JOURNAL_RECONSTRUCTION → POSITION_RECONSTRUCTION
        → AUDIT_RECONSTRUCTION → CROSS_LAYER_VERIFICATION
        → RECOVERY_COMPLETE
 Любое состояние (кроме STARTUP/RECOVERY_COMPLETE) → RECOVERY_BLOCKED
 RECOVERY_BLOCKED → (только владелец) → STARTUP  [новая попытка с нуля]
 RECOVERY_BLOCKED → RECOVERY_COMPLETE  — ЗАПРЕЩЁН
```

Mode N-уточнение перехода BLOCKED → COMPLETE (документ 5 §2, B-3):
«RECOVERY_BLOCKED → RECOVERY_COMPLETE — ЗАПРЕЩЁН без допустимого
явного recovery path»; закрытый перечень явных путей: TRUNC-1 / RST-1 /
INIT-1 (документ 5 §7) + incident record (документ 5 §9.1).
Bootstrap-ветка Mode N (STARTUP intent INITIALIZE_NEW →
STORAGE_DISCOVERY пусто → владельческая инициализация →
RECOVERY_COMPLETE с семантикой RECOVERED_EMPTY) —
RECOVERY_STATE_MACHINE §1 bootstrap-ветка + документ 4 §1
`init_storage` + документ 5 §3 Шаг 0; witness-000000 в Mode N НЕ
существует (C-9); его появление → H76-B-28N. [R5-0A, ISSUE C]:
инициализация выполняется ТОЛЬКО явной владельческой командой
`init_storage` (R3; mode ОБЯЗАН быть РАВЕН INITIALIZE_NEW; отказ при
любых существующих артефактах) ВНЕ recovery-движка; «пустое
хранилище само по себе не считается новым» (C-9, Owner Ratification
Checklist); recovery-движок НИКОГДА не вызывает init_storage и НЕ
создаёт/не изменяет файлы (§14.3). Терминальный RECOVERY_COMPLETE
этой ветки достигается полным протоколом (RECOVERY_PROTOCOL §11
п.1–6: слои recover() → RECOVERED_EMPTY — этап R6; сверка — R7); в
R5-поставке движок завершает read-only валидацию инициализированного
хранилища (валидированная COMPLETE-граница K=0) и НЕ эмитирует
RecoveryOutcome.RECOVERY_COMPLETE (прим. 1).

### 3.3 Таблица состояний Mode N (нормативное заполнение)

Источники: RECOVERY_STATE_MACHINE §2.1–2.10 + документ 5 §2 +
документ 2 §7. Для каждого состояния: входные условия; требуемые
доказательства; разрешённые read-only операции; RESUME; владельческое
вмешательство; терминальность; переходы; типизированный исход.

| Состояние | Входные условия | Требуемые доказательства | Разрешённые операции (read-only) | RESUME | Владелец | Терминальность | Переходы | Типизированный исход |
|---|---|---|---|---|---|---|---|---|
| **STARTUP** (2.1) | Явный intent владельца `bootstrap_intent ∈ {INITIALIZE_NEW, RECOVER_EXISTING}` (Correction C; авто-выбор запрещён — C-9); путь хранилища; конфигурации | Аргументы владельца полны | Валидация аргументов; ЗАПРЕЩЕНО касаться хранилища, читать окружение/сеть, включать execution_enabled, авто-инициализация | нет | да (intent обязателен) | нетерм. | → STORAGE_DISCOVERY; дефект аргументов → завершение с диагностикой ДО входа в протокол | диагностика запуска (вне H76-кодов) |
| **STORAGE_DISCOVERY** (2.2; гейты N0/N1) | STARTUP пройден | Инвентаризация по ЗАКРЫТОМУ перечню шаблонов (документ 2 §1.2); паспорт MODE_N_V1; witness-артефакт → H76-B-28N; intent RECOVER_EXISTING + пусто → H76-B-34N/35N; голова ACK-цепочки | Чтение каталогов/имён; отчёт discovery с перечнем orphan-хвоста; СОЗДАНИЕ/УДАЛЕНИЕ/ПЕРЕИМЕНОВАНИЕ ЗАПРЕЩЕНЫ (Stage 0 §2.2) | нет | нет (автоматически) | нетерм. | [R5-0A] → FORMAT_VALIDATION (непустое хранилище; включая повторный recovery после явной владельческой инициализации, K=0); пусто + RECOVER_EXISTING → RECOVERY_BLOCKED (H76-B-34N/35N); пусто + intent INITIALIZE_NEW → владельческая диагностика ДО входа в протокол (инициализация — отдельная команда владельца `init_storage`, R3; движок НЕ мутирует — §14.3); переход в RECOVERY_COMPLETE из DISCOVERY в R5-поставке НЕ выполняется (терминальный исход — полный протокол, прим. 1); отказы H76-B-01/02/06/07/16/17/28/29/31/32/33/34/35/37 → RECOVERY_BLOCKED | UnknownArtifactError (B-28N), PersistenceFormatError (B-01N), StorageInitRefusedError-семантика (B-34N/35N), AckStateUnprovableError (B-31N) |
| **FORMAT_VALIDATION** (2.3) | discovery получен; граница определена | Версии: storage_schema_version=1, профиль MODE_N_V1, segment/meta/ack schema_version=1; journal_id согласован с каталогом; flush_phase ∈ {EJ, PJ, AJ}; SUPPORTED_INPUT_VERSIONS (SCHEMA_VERSIONING §2) | Чтение полей версий/фаз; содержимое записей НЕ читается (кроме версий) | нет | нет | нетерм. | → INTEGRITY_VALIDATION; H76-B-03/04/05/09 → RECOVERY_BLOCKED | PersistenceFormatError (B-01N); структурный отказ — ChainCorruptionError-семантика |
| **INTEGRITY_VALIDATION** (2.4; гейты N2/N3/N4) | версии поддерживаемы | N2: ack-цепочка 1..K непрерывна; каждый ack — строгий canonical parse + ЗАКРЫТАЯ схема ACK v1 (6 полей), ack_index==flush_generation==G, prev_ack_sha256 == ack_content_sha256(G−1), G=1 → prev==null; N3: metadata-bind каждого ack (существование, canonical content hash == metadata_content_sha256, flush_generation==G, prev_metadata_sha256); N4: все сегменты metadata-перечней существуют, огибающие/segment_digest/prev_segment_digest валидны, record_index-границы непрерывны, ЗАКРЫТАЯ схема segment v1 (14 полей); никаких перечневых артефактов сверх границ K | Чтение + перерасчёт хешей/digest'ов; мутаций нет; «продолжить с повреждённой части» ЗАПРЕЩЕНО (Stage 0 §2.4) | нет | нет | нетерм. | → JOURNAL_RECONSTRUCTION; H76-B-08…18/22/31/32/33 → RECOVERY_BLOCKED | ChainCorruptionError / ChainGapError / ChainBranchError (B-33N), ConfirmedArtifactMissingError (B-32N), AckStateUnprovableError (B-31N) |
| **JOURNAL_RECONSTRUCTION** (2.5; N5 — реализация R6) | все ПОДТВЕРЖДЁННЫЕ сегменты валидны | restore_records (OD-H76-1; контракт документ 4 §4; разрешение OD-NEW-3 выдано — исполнение ТОЛЬКО на этапе R6) трёх журналов до границ K в порядке pj→ej→aj; verify_continuity; per-record record_sha256; дайджест-сверка digest() | Инжекция ТОЛЬКО подтверждённых verbatim-записей в СОЗДАННЫЕ ПУСТЫМИ журналы через restore API; re-index/пересортировка/догрузка orphan'ов ЗАПРЕЩЕНЫ (Stage 0 §2.5) | нет | нет | нетерм. | → POSITION_RECONSTRUCTION при `engine.recovery_status ∈ {RECOVERED, RECOVERED_EMPTY}`; H76-B-10/11/19/26 → RECOVERY_BLOCKED | RestoreRefusedError / RestoreDigestError (журнальный словарь) |
| **POSITION_RECONSTRUCTION** (2.6; N5 — R6) | EJ/PJ/AJ восстановлены; движок RECOVERED | публичный `vpm.recover()` — replay ТОЛЬКО собственного PJ; оба водяных знака независимо (R11); reset anchors; slot re-registration (OD-H76-2; OD-NEW-3; R6) — в Mode N slot identities НЕ читаются из metadata v1 (см. §19.1) | re-registration + публичный recover; приватные мутации VPM ЗАПРЕЩЕНЫ; приравнивание applied←confirmed ЗАПРЕЩЕНО (R11) | нет | нет | нетерм. | → AUDIT_RECONSTRUCTION при `vpm.recovery_status ∈ {RECOVERED, RECOVERED_EMPTY}`; H76-B-18/20/25/28 → RECOVERY_BLOCKED | журнальный словарь ошибок |
| **AUDIT_RECONSTRUCTION** (2.7; N5/ledger — R6) | VPM RECOVERED | публичный `ledger.recover()` — replay собственного AJ; `verify_chain() == VERIFIED` (H76-C-7); AJ НЕ реконструируется из EJ (L-21, JOURNAL_OWNERSHIP §2.3) | публичный recover; пересборка chain мимо recover() ЗАПРЕЩЕНА | нет | нет | нетерм. | → CROSS_LAYER_VERIFICATION; H76-B-19/23 → RECOVERY_BLOCKED | AUDIT_CHAIN_BROKEN-семантика (H76-B-23) |
| **CROSS_LAYER_VERIFICATION** (2.8; N6 — R7) | все три слоя восстановлены независимо | glue `deliver()` → РОВНО RECONCILED (H76-C-6); ДВУСТОРОННЯЯ классифицированная сверка EJ↔PJ по таблицам RECOVERY_PROTOCOL §8.1/8.2 (гейты H76-C-5a FILL / 5b RESET / 5c диагностический); RESET-классификация §9; RecoverySession E1–E6/K2a при непустых incomplete_fills; гейты ЯКОРНЫЕ, НЕ порядковые (L-1) | полный replay + reconcile; односторонняя сверка ЗАПРЕЩЕНА; обработка НОВЫХ событий до COMPLETE ЗАПРЕЩЕНА | нет | RecoverySession — программный; исходы E4 (Outcome 3) — честные | нетерм. | → RECOVERY_COMPLETE при условиях RECOVERY_PROTOCOL §11 п.1–9; H76-B-21/22/24/27 → RECOVERY_BLOCKED; rids с Outcome 3 остаются заблокированными (честный исход, НЕ провал гейта) | RECONCILE_NOT_RECONCILED (B-24), якорные H76-B-21/22 |
| **RECOVERY_COMPLETE** (2.9) | все гейты зелёные; отчёт сформирован | условия RECOVERY_PROTOCOL §11 п.1–9 (Mode N: ACK-цепочка верифицирована — witness-связки неприменимы; гейт инициализации H76-C-15 пройден) | все публичные верификационные API; владельческий flush-цикл (flush_after_recovery — C-4); создание снимков; продолжение через СУЩЕСТВУЮЩИЕ механизмы | **RESUME-гейт честно БЛОКИРУЕТ продолжение эпох (EPOCH_CONTINUATION_UNAVAILABLE — OD-H76-3 DEFER_PENDING_EVIDENCE; C-3; L-18); верификационные и audit-функции полностью доступны** | да (владелец продолжает) | ТЕРМИНАЛЬНОЕ (успех) | автоматическая активация исполнения ЗАПРЕЩЕНА | RecoveryOutcome.RECOVERY_COMPLETE (документ 4 §3) + отчёт {confirmed_generation=K, next=K+1, счётчики} (документ 5 §3 Шаг 6). [R5-0A] Состояние НЕ достижимо в R5-поставке (прим. 1): условия §11 п.1–6 требуют этапы R6/R7 |
| **RECOVERY_BLOCKED** (2.10) | ЛЮБАЯ причина H76-B-* в состояниях 2.2–2.8 (включая B-34N/B-35N) | полный инвентарь артефактов в диагностике (документ 5 §3; документ 6 §R5 «BLOCKED-диагностика с инвентарём») | диагностический отчёт; владельческий разбор; НОВОЕ восстановление с нуля (владелец → STARTUP с ЯВНЫМ intent); TRUNC-1 (усечение хвоста, ЯВНО, с incident record); RST-1; INIT-1 | нет | ДА (единственный путь разблокировки) | ТЕРМИНАЛЬНОЕ (до владельческого действия) | → STARTUP (только владелец, новая попытка с нуля); → RECOVERY_COMPLETE ЗАПРЕЩЁН без явного recovery path (B-3); авто-ретраи/авто-исправления/частичное восстановление ЗАПРЕЩЕНЫ | типизированная ошибка закрытой модели (H76-B-xxN) + диагностический отчёт; RecoveryOutcome-семантика BLOCKED |

Примечания:

1. Пункты restore/recover Stage 0 §2.5–2.7 реализуются этапами R6
   (N5: restore_records + register_slot_identity — OD-NEW-3) и R7
   (N6: crosslayer.py) — документ 6 §R5/§R6/§R7. Движок R5 выполняет
   состояния STARTUP, STORAGE_DISCOVERY, FORMAT_VALIDATION,
   INTEGRITY_VALIDATION и подготовку классификации; переходы в
   состояния 2.5–2.8 возможны только после поставки R6/R7 (§16.2).
   **[R5-0A, ISSUE A — семантика результата R5]** Терминальное
   состояние RECOVERY_COMPLETE требует РОВНО условий RECOVERY_PROTOCOL
   §11 п.1–9 — включая восстановление трёх журналов и статусы слоёв
   {RECOVERED, RECOVERED_EMPTY} (п.1–2, этап R6) и двустороннюю
   сверку/RecoverySession (п.3–6, этап R7). Поэтому R5-поставка НЕ
   эмитирует RecoveryOutcome.RECOVERY_COMPLETE НИ В ОДНОМ случае —
   включая чистую границу, координированную утрату поколения (случай
   (b) A-4), пустое инициализированное хранилище и N-07(в). Успешный
   результат R5 — **валидированная COMPLETE-граница** (термин
   acceptance документ 6 §R5: «РОВНО предсказанный исход
   (COMPLETE-граница/код BLOCKED)»; «полный путь» restore-требующих
   состояний — R7): машина остановлена в состоянии INTEGRITY_VALIDATION
   (пройдено) с верифицированной границей K; отчёт несёт классификацию
   N-01…N-17 и нормативный исход ПОЛНОГО протокола как отложенное поле
   («после поставки R6/R7»). RecoveryOutcome (документ 4 §3) эмитируется
   R5-поставкой ТОЛЬКО значением RECOVERY_BLOCKED. flush_after_recovery
   остаётся недоступным до поставки полного протокола (документ 4 §3:
   «допустим ТОЛЬКО после RecoveryOutcome.RECOVERY_COMPLETE»); первый
   flush на свежем хранилище — обычный цикл FlushCoordinator, НЕ
   flush_after_recovery. Никаких новых состояний/исключений/H76-кодов
   не вводится: позиция машины выражается СУЩЕСТВУЮЩИМИ нормативными
   именами состояний (§3.2), результат — отчётная структура (§16.3).
2. RECOVERY_COMPLETE с деградацией: Stage 0 RECOVERY_PROTOCOL §11 —
   подстатус отчёта RECOVERY_COMPLETE_WITH_DEGRADATION (НЕ третье
   состояние машины); в Mode N применяется как честная фиксация
   отсутствия metadata-якорей (см. §19.1).
3. RECOVERY_STATE_MACHINE §5: вся машина детерминирована; прерванный
   recovery перезапускается с нуля; «продолжить с места отказа» не
   существует.

---

## 4. БЛОК-СХЕМА ПОТОКА ВОССТАНОВЛЕНИЯ (Mermaid)

Нормативные источники схемы: RECOVERY_PROTOCOL §1 (10 стадий),
документ 5 §3 (пошаговый алгоритм Mode N), документ 2 §7 (гейты
N0–N7), RECOVERY_STATE_MACHINE §1/§3 (граф переходов). Блоки,
помеченные (R6)/(R7), — поставки будущих этапов; в этапе R5 они
НЕ реализуются (граница — §16.2).

```mermaid
flowchart TD
    A["STARTUP<br/>intent: INITIALIZE_NEW / RECOVER_EXISTING (C-9)"] -->|"аргументы валидны"| B["STORAGE_DISCOVERY<br/>N0: закрытый перечень имён; witness-артефакт → B-28N<br/>N1: пустое хранилище + RECOVER_EXISTING → B-34N/35N"]
    B -->|"инвентарь + голова ACK K"| C["FORMAT_VALIDATION<br/>версии/профиль MODE_N_V1; flush_phase ∈ {EJ,PJ,AJ}"]
    B -->|"пусто + RECOVER_EXISTING"| X7["RECOVERY_BLOCKED<br/>H76-B-34N («пустое ≠ новое» — C-9; §14.3)"]
    B -->|"пусто + intent INITIALIZE_NEW"| BO["владельческая диагностика ДО входа в протокол:<br/>инициализация — ЯВНАЯ отдельная команда init_storage (R3, C-9)<br/>движок НЕ мутирует; повторный recovery после инициализации"]
    BO -.->|"повторный запуск (новая попытка)"| A
    X7 --> O
    C -->|"версии поддерживаемы"| D["INTEGRITY_VALIDATION"]
    D --> D2["N2: ACK-цепочка 1..K непрерывна<br/>закрытая схема ACK v1 (6 полей)<br/>ack_index == flush_generation; prev_ack_sha256"]
    D2 --> D3["N3: metadata-bind каждого ack<br/>canonical content hash; prev_metadata_sha256"]
    D3 --> D4["N4: сегменты metadata-перечней существуют<br/>огибающие/digest/prev-цепочки; границы record_index<br/>артефакты сверх границ K → неподтверждённый хвост"]
    D4 -->|"хвост G=K+1 (сегменты/metadata/ack G без ack G)"| X1["RECOVERY_BLOCKED<br/>H76-B-31N (Mode N строгий; авто-отбрасывание запрещено)<br/>полный инвентарь артефактов в диагностике"]
    D4 -->|"все границы чисты — R5-поставка<br/>(гейты N0–N4 зелёные)"| R5RES["R5-РЕЗУЛЬТАТ: валидированная COMPLETE-граница K<br/>машина в INTEGRITY_VALIDATION (пройдено)<br/>классификация N-01…N-17 + отчёт с инвентарём<br/>RecoveryOutcome.RECOVERY_COMPLETE НЕ эмитируется<br/>flush_after_recovery не разблокирован (док.4 §3)"]
    R5RES -.->|"после поставки R6/R7 — продолжение машины<br/>(новый запуск полного протокола)"| E
    D4 -->|"полный протокол (после поставки R6/R7)"| E["JOURNAL_RECONSTRUCTION (N5 — R6)<br/>restore_records pj→ej→aj до границ K<br/>verify_continuity; per-record record_sha256"]
    E --> F["POSITION_RECONSTRUCTION (N5 — R6)<br/>vpm.recover() — позиционное состояние РОВНО из PJ"]
    F --> G["AUDIT_RECONSTRUCTION (N5 — R6)<br/>ledger.recover(); verify_chain() == VERIFIED"]
    G --> H["CROSS_LAYER_VERIFICATION (N6 — R7)<br/>deliver() → РОВНО RECONCILED<br/>ДВУСТОРОННЯЯ сверка EJ↔PJ (8.1/8.2; H76-C-5a/5b/5c)<br/>RESET-классификация R1–R7; RecoverySession E1–E6/K2a<br/>гейты ЯКОРНЫЕ, НЕ порядковые (L-1)"]
    H -->|"все гейты зелёные — полный протокол<br/>(после поставки R6/R7)"| I["RECOVERY_COMPLETE на границе K<br/>next = K+1; flush_after_recovery разрешён (C-4)<br/>RESUME-гейт: EPOCH_CONTINUATION_UNAVAILABLE (L-18)"]
    B -->|"неизвестный/чужой артефакт"| X2["RECOVERY_BLOCKED<br/>H76-B-28N / B-01N / B-37N"]
    C -->|"версия не поддерживается"| X2
    D2 -->|"разрыв/ветвление/невалидный ack"| X3["RECOVERY_BLOCKED<br/>H76-B-33N"]
    D3 -->|"metadata отсутствует / hash не разрешается"| X4["RECOVERY_BLOCKED<br/>H76-B-32N / B-33N"]
    D4 -->|"подтверждённый сегмент отсутствует / digest не сходится"| X4
    E -->|"restore отказал"| X5["RECOVERY_BLOCKED<br/>журнальный словарь H76-B-2xN"]
    F -->|"vpm UNRECOVERED"| X5
    G -->|"verify_chain != VERIFIED"| X5
    H -->|"якорное несоответствие / != RECONCILED"| X6["RECOVERY_BLOCKED<br/>H76-B-21/22/24"]
    X1 --> O["RECOVERY_BLOCKED → (ТОЛЬКО владелец) → STARTUP<br/>ЯВНЫЕ recovery paths: TRUNC-1 / RST-1 / INIT-1<br/>+ incident record (документ 5 §9.1)"]
    X2 --> O
    X3 --> O
    X4 --> O
    X5 --> O
    X6 --> O
    O -.->|"новая попытка с нуля"| A
    O -.->|"BLOCKED → COMPLETE: ЗАПРЕЩЁН без явного recovery path (B-3)"| I
    I --> J["продолжение работы через СУЩЕСТВУЮЩИЕ механизмы<br/>RESUME заблокирован (OD-H76-3 DEFER_PENDING_EVIDENCE)<br/>исполнение НЕ активируется автоматически"]
```

Честные недоказуемые случаи, отражённые на схеме (документ 5 §10,
OD-NEW-2 ACCEPT OPTION α):

* Случай (a) — утрачен ТОЛЬКО ack K → артефакты K становятся
  неподтверждённым хвостом → N4 → H76-B-31N → BLOCKED
  (ТЕХНИЧЕСКИ ОБНАРУЖИМ).
* Случай (b) — поколение K утрачено КООРДИНИРОВАННО (ack + metadata +
  сегменты вместе) → хранилище выглядит как чистая граница K−1 →
  [R5-0A] валидированная COMPLETE-граница K−1 (ПРИНЦИПИАЛЬНО
  НЕОБНАРУЖИМ, L-9); нормативный исход ПОЛНОГО протокола —
  RECOVERY_COMPLETE на K−1 (после R6/R7). Формулировка отчёта
  обязательна: «граница верифицирована», а НЕ «история не утрачивалась»
  (документ 5 §10.2; документ 6 §R5 acceptance).

---

## 5. RECOVERY DISCOVERY (ТЗ R5-0 §5.A)

Нормативные источники: документ 2 §7 гейты N0/N1, §1.2 закрытый
перечень имён; документ 5 §3 Шаги 0–2; Stage 0 RECOVERY_PROTOCOL §2;
RECOVERY_STATE_MACHINE §2.2. Принцип: discovery НИКОГДА не мутирует
хранилище (Stage 0 §2.2: «Создание/удаление/переименование файлов
ЗАПРЕЩЕНО»; документ 5 §3: только чтение; R3 `discover_storage` —
read-only прецедент).

| Что обнаруживает R5 | Как (нормативный механизм) | Источник |
|---|---|---|
| Последний подтверждённый ACK (голова K) | `AckStore.read_head()` — голова по фактическим именам acks/ (OD-NEW-1: нумерация = позиция цепочки); K=0 → пустая цепочка; затем ПОЛНАЯ непрерывность 1..K — гейт N2 (R4 проверяет только голову; docstring read_head и отчёт R4 §10 п.5 явно откладывают N2 к R5); [R5-0A] если голова существует, но строгий parse отказал, read_head поднимает ChainCorruptionError (ack_store.py) — R5 различает нормативного кандидата частичного ACK (§7.3) и повреждение (B-33N) по raw-байтам головы; голова-кандидат определяется инвентарём имён N0 | документ 2 §4, §7 N2; OD-NEW-1 |
| Последний подтверждённый metadata | metadata-bind гейт N3: для каждого ack(G) существует metadata-<G>.json; canonical content hash == metadata_content_sha256; flush_generation==G; prev_metadata_sha256 == hash(G−1) | документ 2 §7 N3 |
| Все сегменты, на которые ссылается подтверждённый metadata | N4: каждый сегмент metadata-перечня существует; content/огибающие/segment_digest/prev_segment_digest валидны; record_index-границы непрерывны (сквозная непрерывность каждого журнала — Stage 0 RECOVERY_PROTOCOL §4 п.3–7 в Mode N-сужении) | документ 2 §7 N4; Stage 0 §4 |
| Неподтверждённые артефакты-кандидаты после последнего ACK | Инвентаризация по именам: любые сегменты/metadata/ack поколения G=K+1 (и выше — внешняя порча выявляется N4-инвентарём) при голове K → неподтверждённый хвост. ЧАСТИЧНЫЕ файлы финальных имён (окно W-β): имя ≤ K → hash-несовпадение → H76-B-33N; имя > K → часть хвоста → H76-B-31N; частичный ACK — только через полный каскад N2–N6 | документ 2 §1.2, §7 N4, §8; документ 3 §3.2/3.2.1 |
| Отсутствующие артефакты по ссылкам | Разрыв связки ack→metadata → H76-B-32N; metadata→сегмент → H76-B-32N; разрыв ack-цепочки (нет ack j, j≤K) → H76-B-33N (ChainGapError) | документ 2 §7 N2/N3/N4; N-11/N-13 |
| Лишние артефакты, не подтверждённые текущим состоянием | Любой перечневый артефакт вне metadata-перечней за границей K → хвост B-31N; ЛЮБОЙ файл вне ЗАКРЫТОГО перечня шаблонов (включая *.tmp/*.bak/witness-подобные) → UnknownArtifactError H76-B-28N | документ 2 §1.2, §7 N0/N4 |
| Разрывы ACK/metadata-цепей | N2: серия 1..K непрерывна; ветвление (два файла одного G) → ChainBranchError; hash-несовпадение → ChainCorruptionError | документ 2 §7 N2; N-11/N-12 |
| Нарушения canonical bytes / закрытых схем | Каждое чтение ack/metadata/segment — через `parse_canonical_bytes` (строгий canonical-парсер R4-A с побайтовой сверкой) + `validate_ack_schema`/`validate_metadata_schema`/`validate_segment_schema` (закрытые схемы применяются и к предыдущим подтверждённым документам — R4-A ЧАСТЬ II §24) | R4-A; документ 2 §7 N2–N4 |

Правила discovery (обязательные):

1. Порядок артефактов — ТОЛЬКО по `flush_generation` и content-hash
   цепочкам из содержимого; системное время НЕ используется (B-2;
   Stage 0 RECOVERY_PROTOCOL §2 п.6).
2. Отсутствие ack НЕ выводится как «ack никогда не существовал» —
   только классификация по фактическим артефактам (в Mode N
   witness-доказательство never-acked недостижимо → любой хвост →
   BLOCKED; документ 2 §7 N4, §8).
3. Orphan-хвост перечисляется в отчёте discovery; НЕ читается как
   история; НЕ удаляется; НЕ подмешивается (Stage 0 §2.2/§12).
4. Incident records: шаблон `incidents/incident-<n:06d>.json`
   распознаётся N0; повреждённый incident record → ПРЕДУПРЕЖДЕНИЕ в
   диагностике, НЕ BLOCKED (Correction A-3; документ 5 §9.1 п.3).
5. Повторный discovery детерминирован (RECOVERY_STATE_MACHINE §5;
   тест-требование 27 §17 настоящего плана).

---

## 6. АЛГОРИТМ РЕКОНСТРУКЦИИ ПОДТВЕРЖДЁННОГО СОСТОЯНИЯ (ТЗ R5-0 §5.B)

Нормативный порядок: ACK_COMMIT → METADATA → PJ/EJ/AJ-сегменты
(документ 5 §3; документ 2 §7 N2→N3→N4; Stage 0 RECOVERY_PROTOCOL §2
п.6/§4). Подтверждение — ТОЛЬКО ACK_COMMIT; metadata — манифест
(B-1). Граница — СОВМЕСТНАЯ для трёх журналов (один ack подтверждает
EJ/PJ/AJ РОВНО вместе; Stage 0 RECOVERY_PROTOCOL §1 зависимости).

### 6.1 Порядок верификации (фиксированный; R5 — гейты N2–N4)

```
Шаг 1 (N2): ACK-цепочка 1..K
  для G = 1..K: strict parse (parse_canonical_bytes, побайтовая
  canonical-сверка) → validate_ack_schema (РОВНО 6 полей;
  ack_schema_version == 1; ack_index == flush_generation == G;
  metadata_content_sha256 hex64; prev_ack_sha256 == null при G==1,
  иначе == ack_content_sha256(G−1); confirmed_boundary: РОВНО
  {pj, ej, aj}, каждый entry РОВНО {last_record_index, last_segment_name,
  last_segment_digest}; last_record_index int (bool не принимается);
  last_segment_name/digest — string|null по Q2/carry-forward)
  → fail: ChainCorruptionError/ChainGapError/ChainBranchError (B-33N)

Шаг 2 (N3): metadata-bind
  для G = 1..K: metadata-<G>.json существует (иначе ConfirmedArtifactMissingError,
  B-32N) → strict parse → validate_metadata_schema (РОВНО 4 поля;
  meta_schema_version==1; journals РОВНО {pj, ej, aj}; journal entry РОВНО
  {segments, last_record_index, last_segment_digest}; segment entry РОВНО
  {segment_name, segment_digest, first_record_index, last_record_index})
  → canonical_sha256(metadata) == ack.metadata_content_sha256 (иначе
  ChainCorruptionError) → metadata.flush_generation == G →
  metadata.prev_metadata_sha256 == hash(metadata(G−1)) (G=1 → null)
  → cross-check confirmed_boundary ack(G) против metadata(G)

Шаг 3 (N4): сегменты и границы
  для каждого журнала key ∈ {pj, ej, aj}:
    3a. полная история сегментов = конкатенация перечней metadata(1..K);
        для каждого segment_name: strict parse → validate_segment_schema
        (РОВНО 14 полей; segment_schema_version==1; journal_id согласован;
        flush_phase ∈ {EJ,PJ,AJ} согласован; generation-счётчики int>0)
        → content_sha256-штамп сегмента (H2 verify_document_stamp — R4
        формула) → segment_digest пересчитан по композиции digest()
        ИСТОЧНИКА (EJ/PJ: record_identity_for_digest six-field; AJ:
        journal_record_identity_payload) → prev_segment_digest ==
        segment_digest предыдущего сегмента ЭТОГО журнала (первый —
        "GENESIS"; Q2: нулевой журнал — сегментов нет)
    3b. сквозная непрерывность record_index журнала: конкатенация
        сегментов в порядке journal_local_generation даёт 0..n−1 без
        дыр/дублей/перестановок (Stage 0 §4 п.3; НЕ сортировать)
    3c. финальные границы == confirmed_boundary(K).<key>
        (last_record_index/last_segment_name/last_segment_digest)
        → несовпадение: ChainCorruptionError (B-33N)
    3d. отсутствие подтверждённого сегмента → ConfirmedArtifactMissingError
        (B-32N; fallback ЗАПРЕЩЁН — DC-16-семантика)
    3e. инвентарь «лишних» файлов: перечневые сегменты за границей K →
        хвост B-31N; файлы вне перечней/шаблонов → B-28N

Шаг 4: классификация итогового состояния (§7 настоящего плана)
```

### 6.2 Generation consistency

* ack_index == flush_generation == позиция цепочки (документ 2 §3/§4;
  OD-NEW-1). Расхождение → H76-B-33N.
* metadata.flush_generation == G; цепочка prev_metadata_sha256 от
  G=1 (null) без разрывов (документ 2 §2/§7 N3).
* Сегменты: flush_generation сегмента согласован с поколением
  перечня; journal_local_generation — сквозной монотонный номер
  журнала (Q1: увеличивается только при фактическом создании).
* Монотонность поколений и корректность циклов — Stage 0 гейт
  H76-C-12-семантика (монотонность flush_generation; AJ-покрытие ≤ EJ
  — проверяется на шаге N6/R7; Stage 0 RECOVERY_PROTOCOL §8.0).

### 6.3 Journal boundary reconstruction и record-index continuity

* Per-journal границы — ТОЛЬКО из `confirmed_boundary` ack(K)
  (документ 2 §3; Stage 0 JOURNAL_OWNERSHIP §6).
* Continuity: каждая запись подтверждённой истории перечитывается
  verbatim; per-record `record_sha256` пересчитывается по identity-
  формуле СВОЕГО слоя (Stage 0 RECOVERY_PROTOCOL §4 п.4); EJ — строго
  в исходном порядке (Correction B); нулевой журнал (без
  подтверждённых сегментов) — граница Q2: last_record_index = −1,
  last_segment_name/digest = null.
* Дыры/дубли/перестановки record_index → H76-B-14/22-семантика
  (INDEX_DISCONTINUITY) → BLOCKED.

### 6.4 Классификация отсутствующих и противоречивых ссылок

| Наблюдение | Классификация | Исход |
|---|---|---|
| ack(G) ссылается на отсутствующий metadata(G) | доказанная потеря подтверждённого манифеста | ConfirmedArtifactMissingError → BLOCKED (H76-B-32N); fallback ЗАПРЕЩЁН (N-13; DC-10-семантика) |
| metadata(G) ссылается на отсутствующий сегмент | потеря подтверждённого сегмента | ConfirmedArtifactMissingError → BLOCKED (H76-B-32N; DC-16) |
| hash не разрешается при присутствующем документе | пост-подтверждённая модификация | ChainCorruptionError → BLOCKED (H76-B-33N; N-14; DC-7-семантика) |
| разрыв/ветвление цепей при доступном хранилище | повреждение цепочки | ChainGapError / ChainBranchError / ChainCorruptionError → BLOCKED (H76-B-33N; N-11/N-12; DC-12/DC-13) |
| противоречие confirmed_boundary ↔ metadata | подмена | ChainCorruptionError → BLOCKED (H76-B-33N) |

### 6.5 Повторное использование R4/H2 (запрет дублирования)

R5 НЕ копирует и НЕ переопределяет: (а) H2 canonicalization —
`canonical_json`/`canonical_sha256` через существующий
`canonical_bytes`/`parse_canonical_bytes` R4; (б) закрытые схемы —
`schemas.py` R4; (в) резолюцию головы/границ —
`resolve_confirmed_state`/`resolve_prev_segment_state` R4; (г) формулы
digest'ов — публичные композиции слоёв-владельцев
(`record_identity_for_digest`, `journal_record_identity_payload`);
(д) штамп сегмента — H2-форма content_sha256 (формула R4). R5 добавляет
ТОЛЬКО оркестрацию N2–N4 над этими поверхностями (полная непрерывность
1..K — единственный функциональный пробел R4, явно отложенный к N2/R5:
docstring `AckStore.read_head`, отчёт R4 §10 п.5/п.6).

---

## 7. КЛАССИФИКАЦИЯ НЕПОДТВЕРЖДЁННОГО ХВОСТА (ТЗ R5-0 §5.D)

Нормативные источники: документ 2 §8 (N-01…N-17 — закрытая
классификация Mode N), §7 N4; документ 5 §4 (сводная классификация
состояний), §10 (наблюдаемость утраты последнего ACK; OD-NEW-2);
Stage 0 STORAGE_DESIGN §3.6.4/§5, JOURNAL_OWNERSHIP §6 (D-C —
семантический предок); B-1 («Any ambiguous unconfirmed tail is
RECOVERY_BLOCKED; automatic fallback is prohibited»).

Ключевое различение (нормативно зафиксировано):

* **Артефакт, существующий на диске, НЕ делает поколение
  подтверждённым** — подтверждение только ACK_COMMIT (B-1; документ 2
  §2: «metadata — МАНИФЕСТ, а НЕ подтверждение»).
* **Неполное поколение НЕ продвигается молча** (B-3: Mode N cases
  must not invent witness states or evidence; документ 2 §8).
* **Неподтверждённый хвост НЕ удаляется и НЕ переписывается R5**
  (документ 2 §9 п.3: «Никакого автоматического отбрасывания
  неподтверждённых артефактов»; документ 5 §7: TRUNC-1 — только
  вручную владельцем).
* **R5 НЕ создаёт ACK для завершения прерванного flush** (документ 2
  §6: ACK_COMMIT только фазой 5b цикла FlushCoordinator; документ 4
  §3: flush поверх незавершённого цикла запрещён).
* **R5 НЕ выводит, что частично записанное поколение безопасно
  возобновляемо** (документ 2 §1.2: частичное содержимое
  НЕВЕРИФИЦИРУЕМО и подтверждением стать не может).

### 7.1 Закрытая таблица классификации хвоста (документ 2 §8, N-01…N-17)

| # | Состояние при краше | Durable факты | Нормативный исход полного протокола (документ 2 §8) → R5-результат [R5-0A] |
|---|---|---|---|
| N-01 | до начала записи артефактов G | только ack(K=G−1) | полный протокол: RECOVERY_COMPLETE на G−1; R5-результат: валидированная COMPLETE-граница G−1, next = G (RecoveryOutcome.RECOVERY_COMPLETE не эмитируется — прим. 1 §3.3) |
| N-02 | после PJ-сегмента, до EJ | сегмент PJ G без ack G | хвост → H76-B-31N → BLOCKED; владелец: TRUNC-1/RST-1 |
| N-03 | после EJ-сегмента, до AJ | PJ+EJ G без ack G | H76-B-31N → BLOCKED |
| N-04 | после AJ-сегмента, до METADATA | PJ+EJ+AJ G без ack G | H76-B-31N → BLOCKED |
| N-05 | во время записи metadata (W-β) | сегменты G + metadata частична (финальное имя) | ack G отсутствует → хвост → H76-B-31N → BLOCKED |
| N-06 | после METADATA, до ACK | сегменты+metadata G без ack G | H76-B-31N → BLOCKED (metadata НЕ подтверждение) |
| N-07 | во время записи ACK (W-β) | артефакты G + ack с финальным именем: отсутствует / частичен / полон | (а) ack отсутствует → хвост → H76-B-31N → BLOCKED; (б) частичный/невалидный ack → H76-B-33N → BLOCKED; (в) полный валидный ack (утрачен только финальный `\n`) → полный каскад N2–N6 [R5-0A: в R5-поставке выполняется N2–N4-часть каскада по кандидату §7.3; терминальное принятие (RECOVERY_COMPLETE на G) — полный протокол после R6/R7, т.к. «все записи верифицированы» — RECOVERY_PROTOCOL §11 п.1; любой отказ уже на N2–N4 → H76-B-33N → BLOCKED] |
| N-08 | после ACK_COMMIT, до следующего цикла | полный цикл G подтверждён | полный протокол: RECOVERY_COMPLETE на G; R5-результат: валидированная COMPLETE-граница G (RecoveryOutcome.RECOVERY_COMPLETE не эмитируется) |
| N-09 | ACK-файл G отсутствует, прочее на месте | = N-06 | H76-B-31N → BLOCKED (локальная неразличимость «не был записан»/«был и утрачен» — L-9; Mode N строгий) |
| N-10 | ACK существует, повреждён | хвост/содержимое искажено | H76-B-33N → BLOCKED |
| N-11 | разрыв ACK-цепочки (нет ack j, j<K) | дыра в серии | H76-B-33N → BLOCKED |
| N-12 | ветвление ACK (два файла G) | конфликт write-once | H76-B-33N → BLOCKED (внешнее вмешательство — L-14) |
| N-13 | ACK указывает на отсутствующую metadata | подтверждённый объект утрачен | H76-B-32N → BLOCKED (нереконструируемо; RST-1) |
| N-14 | metadata существует, digest не совпадает | доказательство повреждено | H76-B-33N → BLOCKED |
| N-15 | сегменты G без ACK (в т.ч. «сегменты+metadata есть») | = N-02/N-06 | H76-B-31N → BLOCKED |
| N-16 | предыдущий ACK есть, следующий отсутствует, артефактов сверх него НЕТ | чистая граница | полный протокол: RECOVERY_COMPLETE на K; R5-результат: валидированная COMPLETE-граница K (RecoveryOutcome.RECOVERY_COMPLETE не эмитируется) |
| N-17 | повреждение/потеря единственного storage domain целиком | домен недоступен/пуст | IO-отказ → H76-B-37N → BLOCKED; пуст при RECOVER_EXISTING → H76-B-34N → BLOCKED; владельческая запись о стирании → H76-B-35N-путь (RECOVERED_EMPTY только через INITIALIZE_NEW); полная потеря НЕОТЛИЧИМА от нового хранилища (L-11) |

Дополнительная строка документ 5 §4 (координированная утрата
поколения K: ack+metadata+сегменты удалены согласованно) — локально
НЕОТЛИЧИМА от чистой границы K−1 → полный протокол: RECOVERY_COMPLETE
на K−1; R5-результат: валидированная COMPLETE-граница K−1
(OD-NEW-2 ACCEPT OPTION α: фундаментальное ограничение Mode N v1;
вне-полосный журнал поколений НЕ вводится; формулировки отчёта —
документ 5 §10.2: «граница верифицирована», НЕ «история не
утрачивалась»).

### 7.2 Owner-facing исходы хвоста (закрытый перечень)

При H76-B-31N владелец получает: диагностический отчёт с ПОЛНЫМ
инвентарём артефактов хвоста + закрытый перечень допустимых путей
(документ 5 §7): TRUNC-1 (удалить ТОЛЬКО артефакты generation==G,
включая частичные файлы финальных имён; проверка, что удаляемое НЕ
подтверждено — нет ссылки из ack ≤ K; перезапуск; incident record),
RST-1 (восстановление из внешней копии с ЦЕЛИКОМ валидацией копии
recovery-алгоритмом до применения), INIT-1 (только для нового
хранилища или после владельческой записи о стирании). Никаких
автоматических/программных путей (кроме перезапуска recovery с нуля)
— документ 5 §7.

### 7.3 Частичный ACK без финального `\n` — нормативный специальный случай и совместимость со строгим парсером R4-A (ISSUE B, R5-0A)

**1. Нормативные тексты (цитаты по существу).**

* Документ 2 §1: «Все файлы — canonical JSON + `\n`, записываются
  ТОЛЬКО примитивом» — каноническая форма ВКЛЮЧАЕТ финальный `\n`.
* Документ 2 §1.2: «**Частичный ACK** — специальный случай (валидный
  parse возможен только при утрате финального `\n`): принимается
  только при полном каскаде N2–N6 (документ 3 §3.2.1); иначе
  H76-B-33N. Никакой частичный файл не может стать подтверждённой
  записью без верифицированного содержимого».
* Документ 2 §8 N-07(в): «полный валидный ack (утрачен только
  финальный `\n`) → каскад N2–N6: если ВСЕ bind-хеши и сегменты
  верифицированы → RECOVERY_COMPLETE на G (подтверждение по
  верифицированному содержимому, документ 3 §3.2.1); любой отказ
  каскада → H76-B-33N → BLOCKED».
* Документ 3 §3.2.1: «Канонический документ — одна строка JSON + `\n`;
  усечение даёт валидный JSON только если утрачен исключительно
  финальный `\n`. Такой ack проходит parse, но recovery принимает его
  ТОЛЬКО после полного каскада N2–N6: цепочка prev, bind metadata
  (content-hash), все сегменты и все записи верифицированы.
  Подтверждение основано на ФАКТИЧЕСКИ верифицированном содержимом, а
  не на факте возврата вызова; «ложной» подтверждённой истории не
  возникает ни в одном окне».

Вывод: нормативный текст ТРЕБУЕТ специального пути приёма для ACK,
у которого утрачен исключительно финальный `\n` — при условии полного
каскада. Это НЕ другой crash-window случай: N-07 — окно W-β записи
ACK (документ 3 §3.2), подслучай (в).

**2. Факт R4-A (проверено по исходникам).** `serialization.py`
`parse_canonical_bytes`: требует РОВНО один финальный `\n`
(«artifact does not end with the normative '\n' terminator (partial
file semantics; classification is R5)»), запрет внутренних `\n`,
строгий JSON без дубликатов/NaN, ПОБАЙТОВАЯ каноничность
`canonical_bytes(parsed) == raw` (ТЗ CORRECTION R4-A §3). Докстринг
(шапка файла, описание и текст отказа) ТРИ раза фиксирует делегирование:
«утрата финального "\n" = частичный файл (классификация — R5, не
R4)». `AckStore.read_head`/`read_ack_document`/`resolve_prev_ack_sha256`
и `verify0.py` читают ТОЛЬКО через строгий парсер — отказ головы →
ChainCorruptionError. Т.е. R4-A НЕ ослаблен и R5-путём не ослабляется:
классификация частичного файла нормативно и архитектурно принадлежит
R5.

**3. Решение R5 — нормативный специальный путь БЕЗ ослабления и БЕЗ
обхода строгого парсера.**

1. Обычный путь: каждое чтение ack/metadata/segment —
   `parse_canonical_bytes` как есть (§6.5).
2. Специальный путь N-07: если строгий parse ack-файла отказал, R5
   проверяет нормативное условие кандидата: raw — bytes, декодируется
   UTF-8, НЕ заканчивается `\n`, не содержит внутренних `\n`, И
   `parse_canonical_bytes(raw + b"\n")` УСПЕШЕН. Зонд использует РОВНО
   тот же строгий парсер R4-A над дополненной формой: успех возможен
   ТОЛЬКО если тело — байт-в-байт точная H2-каноническая форма
   документа (canonical_json(doc) == raw), т.е. никакая более слабая
   канонизация не вводится, ни один байт содержимого не прощается.
3. Принятие кандидата — ТОЛЬКО через полный каскад (документ 2 §1.2;
   документ 3 §3.2.1): цепочка prev, закрытая схема ACK v1, bind
   metadata, все сегменты и все записи верифицированы. В R5-поставке
   выполняется N2–N4-часть каскада; терминальное принятие
   (RECOVERY_COMPLETE на G) — полный протокол после R6/R7 (ISSUE A,
   §3.3 прим. 1); любой отказ уже на N2–N4 → H76-B-33N → BLOCKED.
4. Любой иной отказ parse (усечённое содержимое, неканоничные байты,
   лишний/внутренний `\n`, дубликаты, NaN) → H76-B-33N → BLOCKED.
5. Никаких новых исключений, H76-кодов, ослабления `flush/errors.py`,
   правок R4-A/R4-тестов; ни один ACK не «чинится» и не переписывается.

Механика discovery: `AckStore.read_head()` при частичной голове
поднимает ChainCorruptionError — R5 различает кандидата §7.3 и
повреждение по raw-байтам головы (инвентарь имён N0 даёт
голову-кандидат; §5 строка 1).

**4. Сфера действия.** Специальный путь применяется ТОЛЬКО к
ack-файлам в recovery-классификации R5 и ТОЛЬКО к форме «точная
каноническая форма минус финальный `\n`»; поверх кандидата стоят ВСЕ
обычные гейты. Подтверждение — исключительно по верифицированному
содержимому (документ 3 §3.2.1); «ложной» подтверждённой истории не
возникает.

Следствие для владельца после приёма частичного ACK (не блокер R5) —
§19.6.

---

## 8. ДВУСТОРОННЯЯ СВЕРКА PJ/EJ (ТЗ R5-0 §5.E)

Нормативные источники: RECOVERY_PROTOCOL §8 (таблицы 8.1/8.2; правила
8.3), §9; B-5 RATIFY WITH LIMITATIONS («Retain two-way EJ↔PJ
reconciliation and RESET classification; PI-2 remains NOT COVERED»);
документ 5 §5; документ 2 §7 N6; документ 6 §R7.

Реализационная граница: сверка — этап R7 (`recovery/crosslayer.py`);
R5 планирует модель, НЕ реализует её. Модель ниже — точное
воспроизведение нормы, НЕ новая схема.

### 8.1 Направление PJ → EJ (обязательная таблица 1, RECOVERY_PROTOCOL §8.1)

| PJ transition kind | Требуемые EJ-свидетельства | Recovery decision |
|---|---|---|
| OPENED (FILL-класс) | EJ `order_created` + `fill_created` с тем же (rid, stream_epoch, decision_sha256); при наличии fill_applied — transition_binding обязан быть identity-равен переходу (полная сверка 10 полей binding) | полный якорный матч → применён; незавершён → RecoverySession: E2→K2a (Outcome 1/3), E3→Outcome 1, E1 (доказанное отсутствие)→Outcome 2 VOIDED, E4→Outcome 3, E6/непоказуемость→Outcome 3; противоречие якорей → BLOCKED (H76-B-21) |
| CLOSED (FILL-класс) | РОВНО как OPENED | РОВНО как OPENED |
| RESET_CLEARING (RESET-класс) | EJ `reset_cancelled` (rid, stream_epoch_after) ЕСЛИ предусмотрен фактическим сценарием; НЕ fill_created/fill_applied — синтетический ключ НЕ связывается с fill-свидетельствами | reset_cancelled присутствует + observation подтверждена → очищенное состояние восстановлено; проверка неретроактивности; reset_cancelled ОТСУТСТВУЕТ → BLOCKED (H76-B-21 RESET-класс) |
| ENTRY_IGNORED_POSITION_OPEN / EXIT_IGNORED_NO_POSITION / EXECUTION_PRICE_REJECTED / POSITION_DATA_UNAVAILABLE / UNSUPPORTED_OPERATION (диагностический класс, H76-C-5c) | НЕ требуются | восстановить как диагностическую запись (verbatim); отсутствие EJ-свидетельств — НЕ дефект |
| Не-transition kinds (advance_confirmation, protocol_violation, position_data_violation, position_evaluation_error, position_recovery_completed) | НЕ требуются | verbatim-целостность общими гейтами |
| position_reset_observation | кросс-сверка с EJ reset_cancelled по якорям notice (§9) | по RESET-матрице |

### 8.2 Направление EJ → PJ (обязательная таблица 2, RECOVERY_PROTOCOL §8.2)

| EJ record kind | Требуемые PJ-свидетельства | Recovery decision |
|---|---|---|
| fill_applied (штатный и recovery) | PJ transition с transition_sha256 == payload.transition_binding.transition_sha256, kind ∈ {OPENED, CLOSED}, ПОЛНАЯ якорная сверка 10 полей binding | матч → филл APPLIED; переход ОТСУТСТВУЕТ/НЕ совпадает → RECOVERY_BLOCKED (H76-B-21) — СТРОГО ЗАПРЕЩЕНО восстанавливать позицию «как применённую» по одному EJ |
| fill_created | PJ transition решения FILL-режима с тем же decision_sha256 (EXG-3(б)); при отсутствии — ТОЛЬКО через RecoverySession | E2→K2a; E3→Outcome 1; E1 (zero-candidates при верифицированной continuity)→Outcome 2 VOIDED; E4→Outcome 3; E6→Outcome 3; AMBIGUOUS_PJ_CANDIDATES→Outcome 3 |
| order_created | НЕ требуются напрямую | PENDING → честная post-restart семантика (никакого ретроспективного Fill) |
| order_cancelled | НЕ требуются; при cancellation_reason="RESET" — кросс-сверка с RESET-набором | CANCELLED восстановлен; изолированная форма — легальная подвешенная форма RESET или часть согласованного E4 |
| reset_cancelled | PJ position_reset_observation (rid, stream_epoch_after) обязан присутствовать | observation есть → согласовано; ОТСУТСТВУЕТ → BLOCKED (H76-B-21 RESET-класс) |
| fill_voided | доказанное ОТСУТСТВИЕ PJ-перехода решения (zero verified candidates) | VOIDED восстановлен; найденный переход → противоречие → Outcome 3 / BLOCKED |
| execution_blocked | контекстно: для E4 — PJ reset-window записи присутствуют и СОГЛАСОВАНЫ | rid остаётся заблокированным (честный исход); несогласованные свидетельства → E6 → BLOCKED |
| order_not_created / recovery_ack / execution_protocol_violation / execution_evaluation_error | НЕ требуются | диагностические / replay-noop |

### 8.3 Правила сверки (RECOVERY_PROTOCOL §8.3, дословная суть)

1. Сверка выполняется В ОБЕ стороны; каждая пара (EJ ↔ PJ) обязана
   закрыться в обе стороны.
2. Если соответствие не может быть доказано — RECOVERY_BLOCKED
   (никаких эвристик, никаких «объяснений» расхождений).
3. EXG-3 сохранён как обязательный ориентир; гейты H76-C-5a/5b/5c —
   его классифицированная реализация; замена односторонней проверкой
   ЗАПРЕЩЕНА.
4. Сверка НЕ является доказательством PI-2 — только содержательная
   якорная связность.

### 8.4 Классификация случаев ТЗ §5.E

| Случай | Нормативное правило | Исход |
|---|---|---|
| Position change без execution evidence | PJ FILL-переход без fill_created → RecoverySession E1/E3-путь (Outcome 1/2) при доказуемости; иначе BLOCKED | §8.1 |
| Execution evidence без position transition | fill_applied без identity-равного PJ-перехода → СТРОГО BLOCKED (H76-B-21) | §8.2 |
| Дублирующие/конфликтные ссылки записей | дедуп-ключи слоёв (rid, stream_epoch, decision_sha256); AMBIGUOUS_PJ_CANDIDATES → Outcome 3 | §8.2 |
| Отсутствующие записи | никогда не додумываются (RECOVERY_PROTOCOL §12 п.4) | fail-closed |
| Нарушения порядка | исходный порядок verbatim; «продолжить с перестановкой» запрещено; глобальный порядок — вне v1 (PI-2, §9) | fail-closed |
| Boundary mismatches | граница suffix/журнала против confirmed_boundary → SegmentOrderError-семантика/ChainCorruptionError | PRE-FLIGHT R4 + N4 |
| Невозможность установить уникальное состояние | RecoverySession E2/E4/E6 → Outcome 3 EXECUTION_BLOCKED; неоднозначность без исхода → BLOCKED | RECOVERY_PROTOCOL §10 |

---

## 9. PI-2 — ГЛОБАЛЬНЫЙ МЕЖЖУРНАЛЬНЫЙ ПОРЯДОК (ТЗ R5-0 §5.F)

Нормативный статус: **L-1 — PI-2 global EJ↔PJ ordering NOT COVERED**
(документ 1 §10; RATIFICATION_LIMITATIONS; Owner Decision Record §G:
«PI-2 remains NOT COVERED»); B-5: «PI-2 global cross-journal EJ/PJ
ordering remains NOT COVERED»; документ 5 §5: «Гейты ЯКОРНЫЕ —
связность содержимого; глобальный порядок EJ↔PJ (PI-2) НЕ проверяется
и НЕ заявляется (L-1)»; документ 2 §7 N6: «гейты ЯКОРНЫЕ, НЕ
порядковые (L-1: PI-2 NOT COVERED)».

### 9.1 Какие порядковые гарантии R5 МОЖЕТ доказать

| Гарантия | Источник доказательства | Статус |
|---|---|---|
| Внутрижурнальный исходный порядок EJ (и PJ, AJ): конкатенация сегментов в порядке journal_local_generation даёт record_index 0..n−1 без дыр/дублей/перестановок | N4 (3b §6.1); Stage 0 RECOVERY_PROTOCOL §4 п.3 | ДОКАЗУЕМО (обязательный гейт) |
| Порядок подтверждений поколений: ack-цепочка 1..K монотонна; generation consistency | N2; OD-NEW-1 | ДОКАЗУЕМО |
| Ацикличность ссылок артефактов (ack → metadata → сегмент; ссылки только «вниз») | документ 2 §5 (доказательство) | ДОКАЗУЕМО структурно |
| Парность PJ ↔ EJ по ЯКОРАМ в подтверждённой совместной истории (граница ack) | таблицы §8.1/8.2; механизм-примечание Correction B (совместность границ: один ack на цикл) | ДОКАЗУЕМО как якорная связность; НЕ как порядок |
| AJ не обгоняет EJ (AJ-покрытие ≤ EJ) | Stage 0 гейт H76-C-12-семантика (N6/R7) | ДОКАЗУЕМО в объёме якорной сверки |
| Причинность «PJ-сегмент durable раньше EJ-сегмента того же цикла» | структура фаз (B-1) | НЕ проверяется по артефактам как порядок; наблюдаема ТОЛЬКО через якорную парность (A4-нарушение → H76-B-22 при якорном противоречии) |

### 9.2 Какие заявления остаются вне v1

* Глобальный межжурнальный порядок событий EJ↔PJ (PI-2) — НЕ
  доказывается, НЕ заявляется, НЕ проверяется (L-1). Никакой
  recovery-вывод вида «событие X журнала EJ произошло до события Y
  журнала PJ» не делается.
* R5 НЕ решает PI-2 и не «закрывает» его: задачи ТЗ §5.F отвечают
  явно — PI-2 остаётся вне v1; все гейты именуются якорными,
  не порядковыми (текст-контроль L-1 — документ 1 §10, требование
  F-03/S-01-ряд документ 7).

### 9.3 Зависимость recovery-решений от PI-2 и поведение при невозможности вывода

Ни одно решение гейтов N0–N6 не зависит от PI-2: подтверждённая
граница определяется цепочкой ACK; реконструкция — якорной сверкой
внутри подтверждённой совместной истории. Случай «требуемый вывод
недоказуем без PI-2» определён нормативно как fail-closed:
RECOVERY_PROTOCOL §8.3 п.2 («Если соответствие не может быть доказано
— RECOVERY_BLOCKED») и документ 6 §R5 fail-closed («любой
неопределённый случай → BLOCKED, запрещено „по умолчанию COMPLETE“»).
Дополнительный честный канал: RecoverySession Outcome 3
EXECUTION_BLOCKED (E4/AMBIGUOUS) — rids остаются заблокированными
(документ 5 §5; RECOVERY_PROTOCOL §10).

---

## 10. RESET — КЛАССИФИКАЦИЯ И ПОВЕДЕНИЕ ПРИ ВОССТАНОВЛЕНИИ (ТЗ R5-0 §5.G)

Нормативный источник: RECOVERY_PROTOCOL §9 («RESET-КЛАССИФИКАЦИЯ И
RESET RECOVERY MATRIX — 7 сценариев R1–R7») + документ 5 §5 +
Stage 0 JOURNAL_OWNERSHIP §2.5. RESET НЕ преобразуется в обычное
позиционное событие и НЕ игнорируется (прямой запрет
RECOVERY_PROTOCOL §9: «Синтетический decision-ключ НЕ связывается с
обычным fill_created; RESET_CLEARING — НЕ обычный Fill»).

| # | Сценарий | Восстановимо? | Итог |
|---|---|---|---|
| R1 | observation сохранён, RESET_CLEARING отсутствует | ДА при position_cleared=false; НЕТ при true | RECOVERY_COMPLETE / BLOCKED (H76-B-21) при position_cleared=true без перехода (fabricate ЗАПРЕЩЁН) |
| R2 | RESET_CLEARING сохранён, EJ reset_cancelled отсутствует | НЕТ | RECOVERY_BLOCKED (сценарий 13-г) |
| R3 | EJ reset_cancelled сохранён, PJ RESET_CLEARING отсутствует | ДА при position_cleared=false; НЕТ при true | RECOVERY_COMPLETE / BLOCKED (сценарий 13-в) |
| R4 | Все RESET-записи сохранены | ДА | RECOVERY_COMPLETE |
| R5 | Сохранена только часть записей из разных журналов (в ПОДТВЕРЖДЁННОМ CP) | по классификации R1–R3 | RECOVERY_COMPLETE (легальные комбинации) / BLOCKED (любая непоказуемая) |
| R6 | Повторный RESET в новой эпохе | ДА | та же эпоха + тот же anchor → no-op; та же эпоха + другой anchor → CONFLICTING_RESET (F-11/R13, владелец NQ-7) → BLOCKED при конфликте |
| R7 | Повторное чтение уже восстановленного RESET | ДА | идемпотентно |

Обязательные дополнительные проверки (RECOVERY_PROTOCOL §9):
RESET без открытой позиции (position_cleared=false — легально);
RESET с открытой позицией (полный набор); RESET с незавершённым Fill
(RESET приостанавливается fail-closed → подвешенная форма 13-е /
RecoverySession E4-путь); повторный ResetNotice (R6/R7, DC-2(б));
crash-формы 13-а/13-б (в памяти / хвост {PJ} / хвост до ACK →
классификация хвоста §7). Дискриминатор — position_cleared;
reset_version_anchor = notice.state_version_after. Реализация гейта —
N6/R7 (документ 5 §5: «Recovery-гейт N6 проверяет RESET-тройки;
fill_created НЕ требуется для RESET_CLEARING»); R5 фиксирует модель,
не код.

---

## 11. ЭПОХИ И ЭЛИГИБНОСТЬ RESUME (ТЗ R5-0 §5.H)

Нормативные источники: OD-H76-3 DEFER_PENDING_EVIDENCE (Owner Decision
Record §C: «v1 blocks RESUME when epoch continuation cannot be proven.
Alternatives A/B remain future work»); C-3; L-18 («RESUME заблокирован
→ EPOCH_CONTINUATION_UNAVAILABLE»); RECOVERY_STATE_MACHINE §2.9
(«Особое условие продолжения (гейт RESUME): продолжение эпох требует
OD-H76-3; до ратификации RESUME для продолжающих инстансов честно
БЛОКИРУЕТСЯ (EPOCH_CONTINUATION_UNAVAILABLE), верификационные и
audit-функции полностью доступны»); документ 5 §2 (RESUME-гейт);
BL-3 («RESUME заблокирован без доказательства эпохи; вариантов A/B
касаться нельзя»).

Точные доказательства, которые НОРМАТИВНО определяют продолжение
эпохи (из Stage 0 RECOVERY_PROTOCOL §6 — сверка resume-якорей:
эпохи, оба водяных знака, reset anchors; JOURNAL_OWNERSHIP §2.5):

1. stream_epoch продолжающей сессии == восстановленному
   last_stream_epoch соответствующего rid;
2. reset_version_anchor совпадает;
3. оба водяных знака (confirmed/applied) согласованы с восстановленными
   (R11: applied НЕ приравнивается к confirmed);
4. конфигурационная идентичность не менялась (execution_config_sha256
   — существующий контракт H7.5 ED-18 п.4; в Mode N сравнение
   выполняется против конфигурации композиции, НЕ против metadata v1 —
   см. §19.1).

Решение R5 (нормативное, НЕ новое): **даже при ПОЛНОМ наборе
доказательств RESUME в v1 запрещён** — гейт честно блокирует
продолжение (EPOCH_CONTINUATION_UNAVAILABLE). Следствия:

* RESUME запрещён при непоказуемости продолжения — безусловно;
* НИКАКАЯ новая эпоха не создаётся молча (нет пути создания эпох в
  recovery-поверхности);
* НИКАКАЯ реинициализация хранилища не выполняется (INIT-1 — только
  владельческая команда C-9; документ 2 §9 п.7);
* НИКАКИЕ существующие записи не отбрасываются;
* владельческое вмешательство — явное и единственный путь (OD-H76-3
  остаётся DEFER_PENDING_EVIDENCE; варианты A/B — будущая работа).

---

## 12. RECOVERYSESSION — ЖИЗНЕННЫЙ ЦИКЛ (ТЗ R5-0 §5.I)

Нормативные источники: RECOVERY_PROTOCOL §0 п.1 («Используются РОВНО
принятые механизмы: … RecoverySession с E1–E6/Outcomes/K2a
(ED-29/ED-30/ED-31 — без изменений)»); §8.1/§8.2 (вызов при
незавершённых fill'ах); §11 п.6 (условие COMPLETE); документ 4 §7
(«RecoverySession (ED-29/ED-30/ED-31) используется КАК ЕСТЬ: H7.6
создаёт сессию при старте, выполняет R-протокол, E2 → K2a (глобальный
recover) — поведение H7.5 не меняется»); документ 5 §8 (flush после
каждой RecoverySession — C-4); документ 4 §3 (flush_after_recovery
допустим ТОЛЬКО после RecoveryOutcome.RECOVERY_COMPLETE); Stage 0
RECOVERY_STATE_MACHINE §2.8/§2.9; факт кода: класс RecoverySession в
`virtual_execution/composition.py` (ED-31: максимум один глобальный
VPM-проход на сессию; новая сессия до завершения предыдущей запрещена).

| Фаза жизненного цикла | Нормативное содержание | Источник |
|---|---|---|
| Создание | RecoverySession создаётся при CROSS_LAYER_VERIFICATION (N6/R7) при наличии незавершённых fill'ах (incomplete_fills); владелец `open_recovery_session()` + `run()` — Stage 0 §2.8; H7.6 НЕ изменяет протокол | RECOVERY_PROTOCOL §8.0; документ 4 §7 |
| Собранные доказательства | непарные/незавершённые fill-кандидаты (E1–E6); per-rid EXG-результаты; K2a-перепроверка (7 шагов) перед ack | RECOVERY_PROTOCOL §10 |
| Переходы состояний | РОВНО ОДИН глобальный vpm.recover() на сессию (ED-30/INV-21/22); повторный проход — только по новым доказательствам после завершённой сессии или явному владельческому решению; новая сессия до завершения предыдущей ЗАПРЕЩЕНА (ED-31(B)) | composition.py ED-31; RECOVERY_PROTOCOL §10 |
| Успешное завершение | SESSION_PASSED, либо все незавершённые fill'ы получили документированные исходы (Outcome 1/2; rids с Outcome 3 остаются заблокированными — честный результат, не препятствие COMPLETE других rids) | RECOVERY_PROTOCOL §11 п.6 |
| Отказ | SESSION_FAILED / несогласованные E4-свидетельства → E6 → BLOCKED (H76-B-25/27) | RECOVERY_STATE_MACHINE §2.8; гейт H76-C-10 |
| Взаимодействие с R4 | flush_after_recovery (тот же цикл FlushCoordinator) допустим ТОЛЬКО после RecoveryOutcome.RECOVERY_COMPLETE; после BLOCKED flush запрещён (UnfinishedCycleError/B-3) | документ 4 §3/§7 |
| Обязательный durable flush | после КАЖДОЙ RecoverySession — flush-цикл (C-4; OD-H76-4 RATIFY: «Flush after every deliver() with nonempty suffix and after every RecoverySession»); recovery-записи (recovery_ack) попадают в хранилище при следующем CP | документ 5 §8; Stage 0 RECOVERY_PROTOCOL §11 |
| Запрет нового ACK-протокола | RecoverySession НЕ создаёт нового протокола подтверждения; ACK-протокол — РОВНО R4 (фазы 1–5b); повторная доставка ResetNotice НЕ добавляется | RECOVERY_PROTOCOL §0 п.1; ТЗ R5-0 §5.I |

---

## 13. СНИМКИ — ПРАВИЛА (ТЗ R5-0 §5.J)

Нормативные источники: B-4 RATIFY («Snapshots are verification anchors
only, never source of truth»); SNAPSHOT_AND_REPLAY_DESIGN §1–§8;
документ 4 §8 (Mode N snapshot API); документ 2 §1.2
(`snapshots/snapshot-<G>.json` — опционально в закрытом перечне);
Stage 0 гейт H76-C-8-семантика.

| Правило | Содержание | Источник |
|---|---|---|
| Роль | снимок — ТОЛЬКО верификационный якорь; никогда не источник восстановления; не заменяет replay; не скрывает потерю записей | B-4; SNAPSHOT §1/§8 |
| Никогда не заменяет журнал | источник восстановления — только verbatim-журналы (PD-13/I-6) | SNAPSHOT §8 |
| Никогда не переопределяет ACK_COMMIT | подтверждение — только ACK; снимок НЕ доказательство подтверждения; НЕ используется в определении границы/fallback | SNAPSHOT §8; документ 5 §4 |
| Не устанавливает подтверждение сам по себе | orphan-снимок (нет подтверждающей привязки подтверждённого цикла) — НЕ проверяется, НЕ загружается, перечисляется в отчёте | SNAPSHOT §2.2/§5 |
| Не чинит отсутствующие данные журналов | «исправление» снимка или журнала под снимок запрещено | SNAPSHOT §7 |
| Не авторизует состояние, противоречащее подтверждённым записям | binding не совпадает с восстановленными (ПОДТВЕРЖДЁННЫМИ) журналами → SnapshotMismatchError → BLOCKED | документ 4 §8; SNAPSHOT §5 |
| Целостность | штамп + структурная форма + верификация ТОЛЬКО поверх полного replay трёх журналов + binding-сверка против confirmed_boundary своего журнала (пораздельно) | SNAPSHOT §3/§7; документ 4 §8 |
| Устаревший/«из будущего» снимок | binding длиннее/короче подтверждённой границы → BLOCKED (вскрывает расхождение, не маскирует) | SNAPSHOT §5 |
| Отсутствие снимка | ЛЕГАЛЬНО: снимки опциональны; не влияют на обязательные гейты (v1-статус) | документ 4 §8; документ 2 §1.2 |
| Повреждённый снимок | штамп не сходится → BLOCKED (SNAPSHOT_INCOMPATIBLE); авто-пересоздание запрещено | SNAPSHOT §5 |
| Mode N-привязка | снимок привязывается к границе ack (generation в имени snapshot-<G>.json); верифицируется ТОЛЬКО поверх полного replay; снимок никогда не источник | документ 4 §8 |

Реализация проверки снимка — этап R7 (после полного replay); R5 в
гейтах N0–N4 только распознаёт имя по закрытому шаблону (B-28N при
отклонении) и НЕ использует снимок ни в одном решении.

---

## 14. ВЛАДЕЛЬЧЕСКОЕ ВМЕШАТЕЛЬСТВО И ИНЦИДЕНТЫ (ТЗ R5-0 §5.K)

Нормативные источники: документ 5 §7 (закрытый перечень допустимых
путей), §9 (runbooks RB-1…RB-7), §9.1 (incident records); документ 4
§2 (IncidentRecordStore); Stage 0 STORAGE_DESIGN §6 (усечение хвоста —
владельческая операция с записью инцидента); OD-H76-10/BL-8 (ручное
усечение; никогда не автоматическое).

### 14.1 Разграничение уровней

| Уровень | Операции | Ограничение |
|---|---|---|
| Автоматическая read-only классификация | все гейты N0–N4 R5; отчёты discovery/BLOCKED; инвентарь артефактов | ноль мутаций; детерминизм; никакие решения «за владельца» |
| Явное владельческое решение | TRUNC-1 (усечение неподтверждённого хвоста + incident record); RST-1 (восстановление из внешней копии с полной валидацией); INIT-1 (INITIALIZE_NEW после владельческой записи о стирании); выбор действия по runbook RB-2…RB-7 | ТОЛЬКО вручную; только по закрытому перечню; каждый шаг runbookа: триггер → безопасность → шаги → верификация → incident record |
| Остающееся запрещённым в R5 | любые автоматические усечение/удаление/переименование/перезапись; авто-INIT; авто-ретрай; восстановление «как есть»; подмешивание orphan'ов; подтверждение хвоста; создание ACK вне фазы 5b; конвейеризация | документ 2 §9; документ 5 §7; Stage 0 RECOVERY_PROTOCOL §12 |

Ручное усечение и его incident record НИКОГДА не становятся
автоматическим recovery-поведением (BL-8; OD-H76-10; документ 5 §7:
«Автоматические/программные пути (кроме перезапуска recovery с нуля)
ЗАПРЕЩЕНЫ»).

### 14.2 Принадлежность incident-персистентности (определение ТЗ §5.K)

* Формат и расположение incident records НОРМАТИВНО зафиксированы
  (документ 5 §9.1: `<storage_root>/incidents/incident-<n:06d>.json`,
  write-once, только владельцем, вне ACK-цепочки, вне verify-гейтов,
  не может изменять подтверждённую историю; повреждённый incident →
  предупреждение, НЕ BLOCKED).
* API-слот `IncidentRecordStore` определён документом 4 §2 в составе
  публичной поверхности durable_persistence.
* НОРМАТИВНЫЙ scope этапа R5 (документ 6 §R5: «durable_persistence/
  recovery/ (алгоритм §3 документа 5, гейты N0-N4, классификация
  N-01…N-17, BLOCKED-диагностика с инвентарём)») НЕ включает
  IncidentRecordStore; запуск runbook'ов и их воспроизводимость
  (включая запись инцидентов) — условие приёмки R9 (ND-3; документ 6
  §R9).
**Определение R5-плана:** incident-персистентность (реализация
IncidentRecordStore и запись инцидентов) НЕ принадлежит R5-движку —
R5 выполняет ТОЛЬКО read-only N0-классификацию шаблона incidents/.
Реализация IncidentRecordStore — отдельная поставка в окне R6–R9
(последний нормативный срок — R9, условие ND-3); расширение scope R5
на неё без отдельного разрешения владельца НЕ выполняется (L-20).
Это определение выведено из нормативных текстов; новых владельческих
решений не требует (замечание владельцу — §19.5).

### 14.3 INITIALIZE_NEW и read-only recovery-движок — разделение операций (ISSUE C, R5-0A)

Нормативные источники: C-9 (Owner Ratification Checklist: «Явная
INITIALIZE_NEW / init_storage, отказ при любых существующих артефактах,
запрет авто-переинициализации. … Пустое хранилище само по себе не
считается новым»); документ 4 §1 (`init_storage`); документ 5 §3
Шаг 0 (intent обязателен; авто-выбор запрещён) и §7 п.3 (INIT-1 —
только для реально нового хранилища или после владельческой записи о
стирании); RECOVERY_STATE_MACHINE §1 bootstrap-ветка (rev. Correction
C: ТОЛЬКО через явную владельческую инициализацию; автоматический
bootstrap удалён) + §2.1/§2.2; Stage 0 STORAGE_DESIGN §3.8 п.1–2;
факт кода R3: `durable_persistence/storage/initialize.py` —
`init_storage(directory, *, mode, api=None)`, mode ОБЯЗАН быть РАВЕН
константе INITIALIZE_NEW, отказ при любых существующих артефактах
(«initialization refuses and does not modify existing artifacts»).

| Операция | Кто исполняет | Поверхность | Мутации хранилища |
|---|---|---|---|
| Создание нового хранилища (INITIALIZE_NEW) | ТОЛЬКО владелец, ЯВНО | `init_storage(directory, mode="INITIALIZE_NEW")` — R3 API, отдельная команда ВНЕ recovery-движка | да — ТОЛЬКО этой командой |
| Read-only discovery/recovery существующего хранилища | recovery-движок R5 | `durable_persistence/recovery/` (гейты N0–N4) | НЕТ — ноль мутаций (§16.4 п.1) |
| Отказ RECOVER_EXISTING при пустом корне | recovery-движок R5 (гейт N1) | H76-B-34N → RECOVERY_BLOCKED | нет |
| Повторный recovery после явной инициализации | владелец запускает повторно | гейты N0–N4 вакуумно (K=0) → валидированная COMPLETE-граница (§3.3 прим. 1) | нет |

Правила (обязательные):

1. Recovery Engine НИКОГДА не вызывает `init_storage`; НИКАКОГО
   авто-INIT, авто-создания каталогов/паспорта (C-9; документ 5 §7:
   «Автоматические/программные пути (кроме перезапуска recovery с
   нуля) ЗАПРЕЩЕНЫ»; §16.4 п.1).
2. intent INITIALIZE_NEW в recovery-движке НЕ превращается в скрытый
   побочный эффект recover(): пусто → владельческая диагностика до
   входа в протокол («инициализация — явная команда init_storage»);
   НЕ пусто → отказ bootstrap-ветки («инициализация запрещена при
   существующих артефактах» — C-9). В обоих случаях хранилище
   байт-идентично.
3. «Пустое хранилище само по себе не считается новым» (C-9): движок
   никогда не ВЫВОДИТ «новое хранилище» из пустоты — решение только
   за явной владельческой командой.
4. Команда инициализации вынесена ЗА пределы read-only классификатора
   структурно: `init_storage` принадлежит `durable_persistence/storage/`
   (R3, поставлен); recovery-движок — новый субпакет
   `durable_persistence/recovery/` без вызовов write-поверхностей
   (§16.4 п.1–2).
5. Тест-матрица проверяет все случаи раздельно (§17 строки 1a–1d),
   включая байт-идентичность при read-only recovery (строка 26).

---

## 15. ТИПИЗИРОВАННАЯ КАРТА ОТКАЗОВ/РЕЗУЛЬТАТОВ (ТЗ R5-0 §9)

Закрытая модель ошибок — документ 4 §6 (13 исключений); Mode N-суффикс
кодов H76-B-xxN — документ 2 §7. R5 НЕ изобретает публичных
исключений и НЕ добавляет H76-кодов (ТЗ §9; прецедент R4-A §25).
Каждый отказ ниже отображён на СУЩЕСТВУЮЩИЙ тип.

| Отказ (нормативный случай) | Точка обнаружения (гейт/состояние) | Доказательство | Существующий типизированный исход | RESUME запрещён? | Владелец требуется? | Хранилище неизменно? |
|---|---|---|---|---|---|---|
| Домен недоступен (IO-отказ пути/тома) | STARTUP/DISCOVERY (N0) | первый доступ к домену не удаётся | StorageUnavailableError → BLOCKED (H76-B-37N) | да | да (RB-5/RB-6) | да |
| Пустое хранилище при RECOVER_EXISTING | DISCOVERY (N1) | пустой корень | StorageInitRefusedError-семантика → BLOCKED (H76-B-34N) | да | да (INIT-1/владельческая запись) | да |
| Осознанно стёртое хранилище (владельческая запись) | DISCOVERY (N1) | владельческая запись о стирании | H76-B-35N-путь → только INIT-1 | да | да | да |
| Несовместимый формат/профиль/версия | FORMAT_VALIDATION | паспорт/версии вне SUPPORTED_INPUT_VERSIONS | PersistenceFormatError → BLOCKED (H76-B-01N) | да | да | да |
| Неизвестный/чужой артефакт (в т.ч. *.tmp/*.bak/witness-подобный) | DISCOVERY (N0) | имя вне закрытого перечня | UnknownArtifactError → BLOCKED (H76-B-28N) | да | да (RB-2-разбор владельцем) | да |
| Повреждённый incident record | DISCOVERY (N0) | отклонение структуры шаблона | ПРЕДУПРЕЖДЕНИЕ в отчёте — НЕ BLOCKED (A-3, документ 5 §9.1 п.3) | н/д | да (владелец решает) | да |
| Разрыв ACK-цепочки 1..K | INTEGRITY_VALIDATION (N2) | отсутствует ack j, j ≤ K | ChainGapError → BLOCKED (H76-B-33N) | да | да (RB-3/RST-1) | да |
| Ветвление ACK (два файла одного G) | INTEGRITY_VALIDATION (N2) | конфликт write-once | ChainBranchError → BLOCKED (H76-B-33N) | да | да | да |
| Невалидный/частичный ack (имя ≤ K) | INTEGRITY_VALIDATION (N2) | parse/schema/hash отказ | ChainCorruptionError → BLOCKED (H76-B-33N); частичный ack (утрачен только финальный `\n`) — нормативный специальный случай: ТОЛЬКО полный каскад N2–N6 (документ 2 §1.2; документ 3 §3.2.1); в R5-поставке — N2–N4-часть каскада (§7.3), терминальное принятие — полный протокол | да | да (RB-3) | да |
| ack_index != flush_generation | INTEGRITY_VALIDATION (N2) | тождество документа | ChainCorruptionError → BLOCKED (H76-B-33N) | да | да | да |
| prev_ack_sha256 не разрешается (G>1) / не null (G=1) | INTEGRITY_VALIDATION (N2) | hash-сверка | ChainCorruptionError → BLOCKED (H76-B-33N) | да | да | да |
| metadata G отсутствует при целом ack G | INTEGRITY_VALIDATION (N3) | ссылка ack не разрешается | ConfirmedArtifactMissingError → BLOCKED (H76-B-32N) | да | да (RB-4/RST-1; потеря неисправима без копии) | да |
| canonical content hash metadata != metadata_content_sha256 | INTEGRITY_VALIDATION (N3) | hash-сверка присутствующего документа | ChainCorruptionError → BLOCKED (H76-B-33N; пост-ack модификация) | да | да | да |
| prev_metadata_sha256 не разрешается | INTEGRITY_VALIDATION (N3) | hash-сверка | ChainCorruptionError → BLOCKED (H76-B-33N) | да | да | да |
| Нарушение ЗАКРЫТОЙ схемы ACK v1 / metadata v1 / segment v1 (лишние/недостающие поля, типы) | INTEGRITY_VALIDATION (N2/N3/N4) | validate_*_schema | ChainCorruptionError (подтверждённые документы) / VerifyFailedError-семантика → BLOCKED (H76-B-33N) | да | да | да |
| Нестрогие canonical bytes | INTEGRITY_VALIDATION (N2–N4) | parse_canonical_bytes (побайтовая canonical-сверка R4-A) | ChainCorruptionError → BLOCKED (H76-B-33N) | да | да | да |
| Подтверждённый сегмент отсутствует | INTEGRITY_VALIDATION (N4) | ссылка metadata не разрешается | ConfirmedArtifactMissingError → BLOCKED (H76-B-32N) | да | да (RB-4) | да |
| segment_digest/штамп не сходятся | INTEGRITY_VALIDATION (N4) | перерасчёт digest()/штампа | ChainCorruptionError → BLOCKED (H76-B-33N) | да | да | да |
| Дыра/дубль/перестановка record_index | INTEGRITY_VALIDATION (N4) | сквозная непрерывность | ChainCorruptionError-семантика (INDEX_DISCONTINUITY) → BLOCKED (H76-B-14/22) | да | да | да |
| Границы != confirmed_boundary | INTEGRITY_VALIDATION (N4) | cross-check | ChainCorruptionError → BLOCKED (H76-B-33N) | да | да | да |
| Неподтверждённый хвост (сегменты/metadata/ack G=K+1 без ack G; частичный файл имени > K) | INTEGRITY_VALIDATION (N4) | инвентарь за границей K | AckStateUnprovableError → BLOCKED (H76-B-31N; Mode N строгий — авто-отбрасывание запрещено) | да | ДА — TRUNC-1/RST-1 (RB-2) | да |
| flush поверх неподтверждённого хвоста (попытка) | PRE-FLIGHT R4 (уже реализовано) | имена кандидатов поколения G | AckStateUnprovableError → отказ цикла (H76-B-31N) | да | да | да |
| Якорное несоответствие EJ↔PJ (fill/reset классы) | CROSS_LAYER_VERIFICATION (N6 — R7) | таблицы §8.1/8.2 | якорная семантика H76-B-21/22 → BLOCKED | да | да | да |
| glue deliver() != RECONCILED | CROSS_LAYER_VERIFICATION (N6 — R7) | last_reconcile_status | RECONCILE_NOT_RECONCILED → QUARANTINED + BLOCKED (H76-B-24) | да | да | да |
| verify_chain() != VERIFIED | AUDIT_RECONSTRUCTION (R6) | ledger публичный API | AUDIT_CHAIN_BROKEN-семантика → BLOCKED (H76-B-23) | да | да | да |
| AJ-сегмент утрачен при подтверждённой границе | INTEGRITY_VALIDATION (N4) | ссылка metadata | ConfirmedArtifactMissingError → BLOCKED (H76-B-32N; L-21 — нереконструируем) | да | да (RB-4) | да |
| Snapshot несовместим с подтверждённой историей | снимок-гейт (R7, поверх полного replay) | binding/state сверка | SnapshotMismatchError → BLOCKED (H76-B-2xN по классу) | да | да | да |
| Snapshot отсутствует | — | опциональность | ЛЕГАЛЬНО (v1-статус; не влияет на гейты) | — | нет | да |
| Snapshot повреждён | снимок-гейт (R7) | штамп | SnapshotMismatchError → BLOCKED | да | да | да |
| Продолжение эпохи непоказуемо | RECOVERY_COMPLETE (RESUME-гейт) | OD-H76-3 DEFER_PENDING_EVIDENCE | EPOCH_CONTINUATION_UNAVAILABLE — RESUME заблокирован честно (L-18/C-3); верификационные функции доступны | да (безусловно в v1) | да (явное владельческое решение) | да |
| Незавершённые fill'ы после восстановления | CROSS_LAYER_VERIFICATION (R7) | incomplete_fills | RecoverySession: Outcome 1 (пере-доставлен/подтверждён) / Outcome 2 (VOIDED) / Outcome 3 (EXECUTION_BLOCKED — честный исход, rids остаются заблокированными) | E4/E6-rids — да | Outcome 3 — владельческий разбор | да |
| Незавершённый in-process цикл (повторный flush) | FlushCoordinator PRE-FLIGHT (R4, реализовано) | флаг незавершённого цикла | UnfinishedCycleError → отказ | да | да (recovery-разбор хвоста) | да (до фаз цикла) |
| Нарушение предусловия вызова API | любая точка входа | аргументы | стандартный ValueError (прецедент Q4/R4-A §25) | н/д | нет | да |

Правила карты (обязательные):

1. Никакое schema-/canonical-нарушение не маскируется как
   успешная проверка (R4-A §25 — сохранено).
2. Никаких auto-retry/auto-repair/auto-delete/rename/overwrite/
   recovery в любом отказе (R4-A §25; документ 2 §9).
3. Хранилище остаётся байт-идентичным во ВСЕХ строках классификации —
   R5 read-only (тест-требование 26 §17).
4. RESUME запрещён в каждой строке, где состояние не достигло
   RECOVERY_COMPLETE; при достижении COMPLETE — RESUME остаётся
   заблокированным гейтом L-18 (см. §11).
5. [R5-0A, ISSUE A] RecoveryOutcome.RECOVERY_COMPLETE НЕ входит в
   результаты R5-поставки ни в одной строке: терминальный исход
   полного протокола (RECOVERY_PROTOCOL §11 п.1–6) эмитируется только
   после поставки R6/R7. Строки с исходом BLOCKED — R5-исполнимы;
   строки с терминальным «полный протокол» — R5-результат
   «валидированная COMPLETE-граница» (§3.3 прим. 1); строки
   CROSS_LAYER_VERIFICATION / AUDIT_RECONSTRUCTION / снимки /
   RecoverySession — проверки этапов R6/R7 (§17).
6. [R5-0A, ISSUE B] Частичный ACK (утрачен ТОЛЬКО финальный `\n`) —
   нормативный специальный случай (документ 2 §1.2; документ 3
   §3.2.1): ТОЛЬКО через полный каскад N2–N6; в R5-поставке
   выполняется N2–N4-часть (§7.3); ЛЮБОЕ иное байтовое отклонение →
   ChainCorruptionError → BLOCKED (H76-B-33N). Строгий парсер R4-A не
   ослабляется и не обходится (§7.3 п.3).

---

## 16. ПРЕДЛАГАЕМАЯ АРХИТЕКТУРА ПАКЕТА И ФАЙЛОВАЯ ГРАНИЦА (ТЗ R5-0 §6)

### 16.1 Целевой пакет

`durable_persistence/recovery/` — НОВЫЙ пакет; имя и место
соответствуют репозиторию: пакет `durable_persistence/` выбран
владельцем (Owner Decision Record §C «Package name: owner selected
durable_persistence/»); нормативный scope R5 — документ 6 §R5
(«durable_persistence/recovery/ (алгоритм §3 документа 5, гейты N0-N4,
классификация N-01…N-17, BLOCKED-диагностика с инвентарём);
verification/h7_6_r5/»). Согласованность с существующей структурой
(durable_persistence/{platform,storage,flush}) — да: новый субпакет
того же корневого пакета; импортирует существующие поверхности,
НИЧЕГО в них не меняет.

### 16.2 Разделение ответственности по этапам (нормативное, документ 6)

| Обязанность | Этап | Модули (предложение) |
|---|---|---|
| Read-only discovery (N0/N1): закрытый перечень имён, инвентарь, голова ACK, пустое хранилище | **R5** | `discovery.py` (оркестрация над `discover_storage` R3 + `AckStore.read_head` R4) |
| Полная непрерывность ACK-цепочки (N2) | **R5** | `ack_chain.py` |
| Metadata-bind (N3) | **R5** | `metadata_bind.py` |
| Сегментная целостность/инвентарь/границы (N4) | **R5** | `segment_inventory.py` |
| Классификация хвоста N-01…N-17 + сводная классификация | **R5** | `tail_classification.py` |
| Recovery state machine (STARTUP/DISCOVERY/FORMAT/INTEGRITY; результат R5-поставки: валидированная COMPLETE-граница \| RECOVERY_BLOCKED; передача в R6/R7-состояния — после их поставки) | **R5** | `engine.py` (машина состояний, переходы, отчёт) |
| BLOCKED-диагностика с инвентарём; отчёт R5-поставки: валидированная COMPLETE-граница \| RECOVERY_BLOCKED [R5-0B — никакого отчёта терминального RECOVERY_COMPLETE в R5, §3.3 прим. 1] | **R5** | `report.py` |
| Типизированные РЕЗУЛЬТАТЫ (RecoveryOutcome и отчётные структуры — dataclass, НЕ исключения) | **R5** | `results.py` |
| RESUME-гейт (EPOCH_CONTINUATION_UNAVAILABLE) | R6/R7 [R5-0B — согласовано с §16.3/§16.5 п.8(i): терминальное состояние в R5 недостижимо] | `resume_gate.py` |
| N5: restore_records + register_slot_identity + replay | **R6** (OD-NEW-3 исполнение) | `replay.py` (документ 6 §R6) |
| N6: crosslayer (fill-пары, RESET-тройки, ledger verify+дедуп) | **R7** | `crosslayer.py` (документ 6 §R7) |
| RecoverySession — используется КАК ЕСТЬ из H7.5 | без изменений | `virtual_execution/composition.py` (защищён) |
| IncidentRecordStore (запись инцидентов владельцем) | окно R6–R9 (нормативный срок — R9, ND-3) | per документ 4 §2 |

### 16.3 Предлагаемые модули и их ответственность (файловая граница будущего R5)

```
durable_persistence/recovery/
  __init__.py            # публичная поверхность R5; без side-effects
                         # (прецедент flush/__init__.py)
  errors.py              # РЕЭКСПОРТ закрытой модели (flush.errors +
                         # storage.errors); НИ ОДНОГО нового класса
                         # исключений (ТЗ §9; R4-A §25)
  results.py             # типизированные РЕЗУЛЬТАТЫ (frozen dataclass):
                         # RecoveryOutcome — ЗАКРЫТЫЙ тип полного протокола
                         # (документ 4 §3); [R5-0A] в R5-поставке
                         # эмитируется ТОЛЬКО RECOVERY_BLOCKED;
                         # RECOVERY_COMPLETE не эмитируется (терминальное
                         # — после R6/R7, §3.3 прим. 1). DiscoveryReport,
                         # RecoveryReport {confirmed_generation,
                         #  next_generation, счётчики, классификация
                         #  N-01…N-17, states_executed, states_pending
                         #  (R6/R7), full_protocol_outcome — отложенное
                         #  нормативное поле, degradation-пометки,
                         #  inventory, честные формулировки документ 5
                         #  §10.2}; НЕ исключения; НИКАКИХ новых публичных
                         #  состояний/enum-значений
  discovery.py           # N0/N1: read-only инвентаризация по закрытому
                         # перечню документ 2 §1.2; голова ACK; пустое
                         # хранилище/Intent; переиспользует
                         # discover_storage (R3) и AckStore.read_head (R4)
  ack_chain.py           # N2: полная непрерывность 1..K; строгий parse +
                         # validate_ack_schema + hash-цепочка prev_ack_sha256;
                         # переиспользует read_ack_document/
                         # resolve_prev_ack_sha256/canonical_sha256
  metadata_bind.py       # N3: существование/hash/поколения/prev_metadata_sha256
                         # + cross-check confirmed_boundary ↔ metadata;
                         # переиспользует validate_metadata_schema,
                         # read_confirmed_metadata_document
  segment_inventory.py   # N4: сегменты metadata-перечней; штамп/огибающие/
                         # segment_digest/prev-цепочки; сквозная continuity
                         # record_index; инвентарь лишних/частичных файлов;
                         # переиспользует validate_segment_schema,
                         # resolve_prev_segment_state, list_segment_names
  tail_classification.py # закрытая классификация N-01…N-17 + частичные
                         # файлы (имя ≤ K / имя > K; документ 3 §3.2/3.2.1)
  engine.py              # машина состояний [R5-0A]: STARTUP →
                         # STORAGE_DISCOVERY → FORMAT_VALIDATION →
                         # INTEGRITY_VALIDATION → результат R5-поставки:
                         # валидированная COMPLETE-граница |
                         # RECOVERY_BLOCKED; переход в состояния 2.5–2.8
                         # и терминальный RECOVERY_COMPLETE — ТОЛЬКО в
                         # полном протоколе после поставки R6/R7
                         # (RECOVERY_PROTOCOL §11); детерминизм;
                         # прерванный recovery — с нуля
                         # (RECOVERY_STATE_MACHINE §5)
  report.py              # BLOCKED-диагностика с ПОЛНЫМ инвентарём
                         # артефактов; отчёт R5-поставки [R5-0B]:
                         # валидированная COMPLETE-граница {K, next=K+1,
                         # классификация N-01…N-17, states_executed/
                         # pending, full_protocol_outcome (отложенное
                         # поле), счётчики, честные формулировки
                         # документ 5 §10.2} \| RECOVERY_BLOCKED;
                         # НИКАКОГО отчёта терминального
                         # RECOVERY_COMPLETE в R5 (§3.3 прим. 1)
  resume_gate.py         # [R5-0A упрощение — §16.5 п.8(i)] переносится в
                         # этап, впервые достигающий RECOVERY_COMPLETE
                         # (R6/R7): RESUME-гейт исполняется в терминальном
                         # состоянии (RECOVERY_STATE_MACHINE §2.9),
                         # которого R5-поставка не достигает; в R5 RESUME
                         # недоступен по построению; исход v1 —
                         # EPOCH_CONTINUATION_UNAVAILABLE (L-18)
```

Тесты будущего этапа: `verification/h7_6_r5/` (документ 6 §R5) —
создаются ТОЛЬКО на этапе реализации R5, НЕ настоящей задачей.

### 16.4 Запреты архитектуры (проверяемые структурно)

1. Ноль операций записи/удаления/переименования/замены: ни
   `durable_write_once`, ни `open(..., "w")`, ни os.replace/rename —
   read-only классификация (ТЗ §5.A/§12 п.6; негативные тесты §17).
2. Ноль импортов broker/live/execution-активации; импорты — только
   stdlib + durable_persistence.{platform,storage,flush} + публичные
   read-only API слоёв (правило зависимостей документ 4 §0.1).
3. Ноль новых публичных исключений и H76-кодов; ноль изменений
   flush/errors.py (закрытая модель).
4. Ноль дублирования H2/R4-логики: canonicalization, схемы,
   резолюция границ — только переиспользование (§6.5).
5. Ноль мутаций защищённых пакетов (roadmap §0; R6-исключение
   касаются ТОЛЬКО этапа R6 при его авторизованном запуске).

### 16.5 Проверка простоты и отсутствия лишней сложности (ТЗ R5-0A §3) [R5-0A]

Сверка после трёх исправлений (ответы — по пунктам; ни одно
упрощение не меняет нормативных контрактов и не касается R2/R3/R4):

1. Дублирование функций R3/R4 — НЕТ: все модули — оркестрация над
   существующими поверхностями (§6.5); единственный функциональный
   пробел R4 (полная непрерывность 1..K) нормативно отложен к N2/R5
   (docstring `read_head`; отчёт R4 §10 п.5).
2. Новые классы/исключения вне закрытой модели — НЕТ: errors.py —
   РЕЭКСПОРТ; результаты — frozen dataclass-отчёты (не состояния
   машины, не исключения); RecoveryOutcome переиспользуется как
   закрытый тип (документ 4 §3) без новых значений.
3. R5 реализует функции R6/R7 — НЕТ: N5/N6 — только модель и границы
   передачи (§16.2); никакой restore/reconcile-логики (прим. 1 §3.3).
4. Автоматическая починка/восстановление хвоста — НЕТ (§7.2, §14.1,
   §16.4 п.1; авто-INIT запрещён — §14.3).
5. IncidentRecordStore — НЕ создаётся (§14.2; нормативный срок —
   R9/ND-3).
6. Новый ACK-протокол — НЕТ (§12, последняя строка таблицы).
7. Расширение закрытой схемы Mode N v1 — НЕТ (§19.1 п.3).
8. Необязательные абстракции — предложения по упрощению реализации:
   (i) resume_gate.py переносится в этап, впервые достигающий
   COMPLETE (§16.3) — в R5-поставке он был бы мёртвым кодом (машина
   не достигает терминального состояния); (ii) tail_classification.py
   допускается реализовать как часть report.py (классификация
   потребляется только отчётом) — решение этапа реализации,
   нормативных возражений нет; (iii) errors.py допускается заменить
   прямыми импортами из flush.errors/storage.errors (прецедент —
   прямые импорты в ack_store.py); (iv) DiscoveryReport/RecoveryReport
   — РОВНО поля acceptance документ 6 §R5 + честные формулировки
   документ 5 §10.2, никаких телеметрий и plugin-точек;
   последовательность гейтов фиксированная (RECOVERY_STATE_MACHINE §5:
   детерминизм, никаких «стратегий классификации»).

---

## 17. ТЕСТ-МАТРИЦА (ТЗ R5-0 §10) — ДИЗАЙН, БЕЗ РЕАЛИЗАЦИИ

Нормативные источники ожиданий: документ 2 §7/§8; документ 5 §3/§4;
документ 6 §R5 (acceptance: для КАЖДОГО состояния N-01…N-17 —
синтезированное хранилище → РОВНО предсказанный исход; N-07 по всем
трём подслучаям; BLOCKED→COMPLETE без явного path невозможен;
случай (b) A-4 → COMPLETE на K−1 с формулировкой «граница
верифицирована»). ФАЙЛЫ ТЕСТОВ НЕ СОЗДАЮТСЯ настоящей задачей.
[R5-0A, ISSUE A] «Предсказанный исход» R5-поставки — РОВНО ОДИН из:
валидированная COMPLETE-граница (машина в INTEGRITY_VALIDATION;
классификация + нормативный исход полного протокола как отложенное
поле) ИЛИ RECOVERY_BLOCKED (код + инвентарь). RecoveryOutcome.
RECOVERY_COMPLETE не утверждается ни одним тестом R5 (§3.3 прим. 1);
«полный путь» restore-требующих состояний — R7 (документ 6 §R5).

| # | Тест (ТЗ §10) | Синтез состояния | Ожидаемое состояние/результат/ошибка | Может ли измениться хранилище? |
|---|---|---|---|---|
| 1a | Пустой корень + RECOVER_EXISTING | пустой корень (нет storage_format.json) | H76-B-34N → RECOVERY_BLOCKED (roadmap §R5; «пустое ≠ новое» — C-9); хранилище байт-идентично | нет |
| 1b | Пустой корень + intent INITIALIZE_NEW в recovery-движке | пустой корень | НИКАКОЙ инициализации движком (C-9; §14.3): владельческая диагностика до входа в протокол — «инициализация — явная команда init_storage (R3)»; хранилище байт-идентично | нет |
| 1c | Явная владельческая init_storage (R3, ВНЕ движка) | (i) пустой корень → создание (initialize.py: mode РАВЕН INITIALIZE_NEW); (ii) непустой корень → отказ без модификаций (C-9) | (i) хранилище создано; (ii) отказ init, артефакты нетронуты | да — ТОЛЬКО явной владельческой init-командой R3 (вне recovery-движка) |
| 1d | Повторный recovery после инициализации | intent RECOVER_EXISTING на инициализированном хранилище | гейты N0–N4 вакуумно (K=0) → валидированная COMPLETE-граница K=0, классификация N-17 (RECOVERED_EMPTY-семантика); RecoveryOutcome.RECOVERY_COMPLETE НЕ эмитируется (полный протокол — R6/R7); witness-артефактов нет (C-9) | нет |
| 2 | Валидное подтверждённое поколение | полный цикл G=1 через FlushCoordinator | гейты N0–N4 зелёные → валидированная COMPLETE-граница K=1, next=2; нормативный исход полного протокола (после R6/R7): RECOVERY_COMPLETE на K=1; RecoveryOutcome.RECOVERY_COMPLETE НЕ эмитируется | нет |
| 3 | Несколько валидных поколений | циклы G=1..3 | валидированная COMPLETE-граница K=3, next=4; N2-цепочка 1..3 зелёная; терминальный исход — полный протокол (R6/R7) | нет |
| 4 | Отсутствует ACK | ack-000002.json удалён владельцем в синтетике | N2 разрыв → ChainGapError → BLOCKED (H76-B-33N) | нет |
| 5 | Отсутствует metadata, на которую ссылается ACK | metadata-000002.json отсутствует | N3 → ConfirmedArtifactMissingError → BLOCKED (H76-B-32N) | нет |
| 6 | Отсутствует сегмент, на который ссылается metadata | сегмент удалён | N4 → ConfirmedArtifactMissingError → BLOCKED (H76-B-32N) | нет |
| 7 | Невалидные canonical bytes | отступы/перестановка ключей/альтернативный Unicode в подтверждённом артефакте | parse_canonical_bytes отказ → BLOCKED (H76-B-33N) | нет |
| 8 | Лишние поля в подтверждённых артефактах | +1 поле в ack/metadata/segment (хэши по необходимости пересчитаны) | validate_*_schema отказ → BLOCKED (H76-B-33N) — даже при пересчитанных хэшах (R4-A §8) | нет |
| 9 | Разрыв prev-цепочки ACK | prev_ack_sha256 G указывает на чужой hash | N2 → ChainCorruptionError → BLOCKED (H76-B-33N) | нет |
| 10 | Разрыв prev-цепочки metadata | prev_metadata_sha256 не разрешается | N3 → ChainCorruptionError → BLOCKED (H76-B-33N) | нет |
| 11 | Несовпадение segment_digest | изменён records-состав (по необходимости пересчитан content_sha256) | N4 → ChainCorruptionError → BLOCKED (H76-B-33N) | нет |
| 12 | Неподтверждённый хвост после валидного ACK (= N-07(а)/N-02/N-06) | сегменты/metadata G=K+1 без ack G | N4 → AckStateUnprovableError → BLOCKED (H76-B-31N); хвост в отчёте | нет |
| 13 | Частичные артефакты следующего поколения | частичный файл финального имени имени > K | H76-B-31N → BLOCKED; имя ≤ K с битым содержимым → H76-B-33N → BLOCKED (документ 3 §3.2) | нет |
| 14 | Конфликтующие истории PJ/EJ | fill_applied без identity-равного PJ-перехода (в подтверждённой истории) | N6/R7 → H76-B-21 → BLOCKED | нет |
| 15 | Несмежные record_index | дыра в середине EJ-истории | N4 → INDEX_DISCONTINUITY-семантика → BLOCKED (H76-B-14/22) | нет |
| 16 | Дублирующие ссылки | два PJ-кандидата под один fill_created | RecoverySession AMBIGUOUS_PJ_CANDIDATES → Outcome 3 (R7); без уникальности → BLOCKED | нет |
| 17 | Обработка RESET | R1–R7 синтетика (в т.ч. position_cleared=true без RESET_CLEARING) | по матрице §10: COMPLETE или BLOCKED (H76-B-21); fabricate запрещён | нет |
| 18 | Snapshot противоречит подтверждённой истории | binding смещён | снимок-гейт (R7) → SnapshotMismatchError → BLOCKED | нет |
| 19 | Snapshot отсутствует | snapshots/ пуст | ЛЕГАЛЬНО — не влияет на гейты | нет |
| 20 | Snapshot повреждён | штамп не сходится | SnapshotMismatchError → BLOCKED | нет |
| 21 | Продолжение эпохи доказано | resume-якоря согласованы с восстановленным | верификация зелёная, НО RESUME-гейт честно блокирует: EPOCH_CONTINUATION_UNAVAILABLE (L-18) | нет |
| 22 | Продолжение эпохи непоказуемо | несогласованные якоря | RESUME запрещён; расхождение якорей → BLOCKED-семантика соответствующего класса | нет |
| 23 | PI-2-зависимая неоднозначность | случай, где вывод требует глобального порядка | НЕ утверждается; fail-closed: BLOCKED или RecoverySession Outcome 3; НИКАКИХ порядковых заявлений (L-1) | нет |
| 24 | RecoverySession успешна | incomplete fills с доказуемыми исходами | SESSION_PASSED/Outcome 1/2 → RECOVERY_COMPLETE допустим; flush_after_recovery после COMPLETE | да — flush-циклом C-4 (legitimate, вне R5-движка) |
| 25 | RecoverySession прервана | сбой сессии | SESSION_FAILED/E6 → BLOCKED (H76-B-27); повторная сессия — только по новым доказательствам (ED-31(B)) | нет |
| 26 | Хранилище байт-идентично после read-only классификации | любой из тестов 1–23 | SHA-256 всего дерева до/после идентичны (read-only proof) | нет |
| 27 | Повторный discovery детерминирован | два запуска на одном синтетике | идентичные отчёты/классификации (RECOVERY_STATE_MACHINE §5) | нет |
| 28 | Нет live/broker/execution API | структурный скан | ни одного импорта/вызова broker/live/execution-активации; EXECUTION не активируется | нет |
| 29 | N-07(б): частичный/невалидный ack G | усечение задело содержимое ack G (байты кроме финального `\n` искажены) | строгий parse отказ; зонд §7.3 не проходит (тело не канонично) → H76-B-33N → BLOCKED | нет |
| 30 | N-07(в): ack G полный валидный, утрачен ТОЛЬКО финальный `\n` | артефакты G + ack G без последнего `\n` (байт-в-байт каноничное тело) | кандидат частичного ACK (§7.3: зонд parse_canonical_bytes(raw+b"\n") успешен) → каскад N2–N4 зелёный → валидированная COMPLETE-граница (нормативный полный протокол после R6/R7: RECOVERY_COMPLETE на G); RecoveryOutcome.RECOVERY_COMPLETE НЕ эмитируется | нет |
| 31 | N-07(в) с отказом каскада | ack G без `\n`, но metadata-bind/сегменты G повреждены | кандидат → каскад N2–N4 отказывает → H76-B-33N → BLOCKED («принимается только при полном каскаде» — документ 2 §1.2) | нет |

Дополнительные нормативные acceptance-пункты R5 (документ 6 §R5),
покрываемые матрицей: BLOCKED→COMPLETE без явного path невозможен
(негативный тест к строкам 4–23); пустое хранилище + RECOVER_EXISTING
→ B-34N (строка 1a); недоступный том → B-37N (эмуляция IO-отказа);
случай (b) A-4 → валидированная COMPLETE-граница K−1 с формулировкой
«граница верифицирована»; нормативный исход полного протокола —
RECOVERY_COMPLETE на K−1 после R6/R7 (документ 5 §10.2); частичные
файлы финальных имён → B-31N/B-33N по диапазону имени (строка 13);
N-07 по ВСЕМ трём подслучаям — строки 12 (а), 29 (б), 30/31 (в)
(roadmap §R5); witness-артефакт → B-28N; ветвление ack → B-33N;
подмена сегмента под валидным metadata → B-33N на N4; unknown-имя →
B-28N.

[R5-0A] Исполнимость строк матрицы по этапам: строки 1a–1d, 2–13, 15,
19, 26–31 — R5-исполнимы (гейты N0–N4 + read-only инварианты); строки
14, 16, 17, 18, 20, 21, 22, 23, 24, 25 — проверки этапов R6/R7
(поверх восстановленного состояния: restore, cross-layer, снимки,
RESUME-якоря, RecoverySession); их нормативные ожидания не изменены —
этап исполнения следует документу 6 §R5 («кроме требующих restore —
их полный путь в R7»). Хранилище байт-идентично во ВСЕХ строках,
исполняемых R5 (строка 26 — read-only proof).

---

## 18. ГРАНИЦЫ СТАДИЙ И ЗАЩИЩЁННЫЕ ПУТИ (ТЗ R5-0 §7)

### 18.1 Граница этапа R5 (нормативная, документ 6 §R5 + ТЗ §6/§8)

* Разрешённые будущие файлы реализации: `durable_persistence/recovery/**`
  + `verification/h7_6_r5/**`. НИЧЕГО больше.
* R5 НЕ реализует: retention, rotation, авто-усечение, авто-удаление,
  авто-починку, авто-откат, мутирующий replay, witness, второй домен,
  брокер-интеграцию, live trading, изменения стратегии, новый формат,
  новый ACK-протокол, R6/R7/R8/R9 (ТЗ §8). Необходимые для будущих
  свойств зависимости фиксируются как зависимости/блокеры (§19), не
  реализуются.
* Нумерация поколений после усечения: OD-NEW-1 ACCEPT (переиспользование
  позиции G по утверждённому протоколу TRUNC-1); ND-1 остаётся OPEN
  ТОЛЬКО для будущего Mode F — на Mode N v1 не влияет.

### 18.2 Защищённые пути (ТЗ §7; roadmap §0) — ноль изменений

`durable_persistence/platform/**`; `durable_persistence/storage/**`;
`durable_persistence/flush/**`; `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/**`
(H2 validators); `virtual_position/**` (H7.3/H7.3.1); `audit_ledger/**`
(H7.4); `virtual_execution/**` (H7.5); `execution_audit_glue/**`;
`risk_gate/**`; `decision_*/**`; `signal_interpretation/**`;
`runtime_orchestration/**`; `candidate/**`; вся Stage 0 документация
(`SAMSUNG_V4_STAGE_H7_6_PERSISTENCE/**`); пакет Owner Ratification;
каталог FINAL_DOSSIER_AUDIT; каталог IMPLEMENTATION_SPEC; корневой
SHA256_MANIFEST.txt; все существующие тесты и baseline'ы;
`verification/h7_6_r2/**`; `verification/h7_6_r3/**`;
`verification/h7_6_r4/**`; `verification/h7_5_gate2_pre/**`.

R5-планирование ссылается на них, но НЕ изменяет: доказательство —
§20 (git status/diff).

---

## 19. НЕРАЗРЕШЁННЫЕ НОРМАТИВНЫЕ КОНФЛИКТЫ И БЛОКЕРЫ (ТЗ R5-0 §17)

### 19.1 Сведённое к ограничению расхождение: якорные гейты Stage 0 без источника данных в Mode N

**Факт.** Stage 0 RECOVERY_PROTOCOL §5/§6 и гейты H76-C-8/C-9/C-11
опираются на metadata-якоря: slot identities (OD-H76-2), resume-якоря
(эпохи/водяные знаки/reset anchors), config_identity,
vpm_snapshot_ref, ledger_checkpoint_ref (Stage 0 JOURNAL_OWNERSHIP
§5.1). Ратифицированная владельцем ЗАКРЫТАЯ схема metadata v1 Mode N
(документ 2 §2; ТЗ CORRECTION R4-A §5, ЗАДАЧА C — РОВНО 4
верх-уровневых поля) этих полей НЕ содержит; её расширение
запрещено (лишние поля → отказ схемы). Гейты N0–N7 Mode N (документ 2
§7; документ 5 §2) эти metadata-якорные проверки сознательно НЕ
включают.

**Классификация.** Это НЕ неразрешимый конфликт: специализация
Mode N ратифицирована ПОЗЖЕ Stage 0 (B-1/B-3, ратификация 2026-12-09;
закрытые схемы — R4-A, ратификация владельцем 2026-12-10) и является
нормативно старшей для Mode N; Stage 0 остаётся источником
непереведённых семантик. Следствия для R5–R7 (обязательные честные
формулировки):

1. В Mode N v1 сверка «metadata-якоря ↔ восстановленное состояние»
   (Stage 0 H76-C-9/C-11 и частично H76-C-8 в части metadata-ссылки)
   НЕИСПОЛНИМА — источник данных отсутствует; recovery-отчёт
   фиксирует деградацию/неприменимость (прецедент подстатуса
   RECOVERY_COMPLETE_WITH_DEGRADATION — Stage 0 RECOVERY_PROTOCOL §11;
   НЕ третье состояние машины).
2. Slot re-registration в Mode N выполняется рантайм-композицией
   владельца через register_slot_identity (OD-NEW-3, этап R6), НЕ из
   metadata.
3. Если владелец захочет metadata-якорные проверки в Mode N — это
   ТРЕБУЕТ новой версии схемы metadata (SCHEMA_VERSIONING §4:
   миграция = добавление; отдельная владельческая ратификация). R5
   это НЕ инициирует (вне scope; ТЗ §8).

**Статус:** ограничение задокументировано; новые владельческие решения
для R5-планирования НЕ требуются. Включено в тест-требования как
честная формулировка отчётов (строка 21/22 §17 — RESUME-якоря
сверяются против восстановленного состояния и конфигурации композиции,
НЕ против metadata v1).

### 19.2 Уже находящиеся у владельца вопросы (НЕ новые; преемственность)

| ID | Содержание | Источник | Влияние на R5 |
|---|---|---|---|
| Whitelist-коллизия B-1 | `h7_6_r3/test_negative_constraints.py::test_no_future_stage_directories_created` — whitelist `["platform", "storage"]` против авторизованных `flush/` (уже 3 известных отказа регрессии) и БУДУЩЕГО `recovery/` | R4 отчёт §11 B-1 | Создание `durable_persistence/recovery/` на этапе R5 добавит ту же структурную коллизию. Решение — владельческая коррекция whitelist (рекомендация R4: `["flush", "platform", "storage", "recovery"]` либо фильтрация по закрытому перечню будущих имён). GLM тест не меняет (запрещено) |
| Whitelist-коллизия B-2 | `audit_ledger` в FORBIDDEN_TRADING_IMPORT_ROOTS против read-only композиций digest() (план R4 §11) | R4 отчёт §11 B-2 | R5/R6/R7 используют те же read-only композиции; коллизия сохранится до владельческой коррекции |
| Whitelist-коллизия B-3 | grep-токены RECOVERY_*/H76-B-31N/33N в docstrings flush/** против теста «R2 без recovery» | R4 отчёт §11 B-3 | R5-пакет будет содержать легитимные recovery-модули; скан токенов нуждается в сужении (рекомендация R4: только platform/**) — владельческая коррекция |
| Q-5 | Windows-приёмка R3/R4 (Windows-only тесты NOT RUN на Linux) | R4-A §28; план R4 §15.2 | Принятие R5 как стадии — только после Windows-прогона владельцем (прецедент поэтапной приёмки) |
| ND-1 | Возобновление нумерации поколений после усечения (G+1/sentinel) | документ 8 §1 | OPEN только для будущего Mode F; Mode N использует OD-NEW-1 (позиция ack-цепочки) — не блокирует R5 |
| R8-B | Durability-свидетельства (real power-loss) — обязательное условие R9 | документ 3 §7; BL-5 | Не блокирует R5; запрещает durability-заявления в отчётах R5 |

### 19.3 Специализированные семантики, зафиксированные как Mode N-замена (не конфликты)

* Stage 0 witness-механика (WITNESS_PREPARE, witness-цепочка, связка
  witness_content_sha256, Case A–F D-C-таблицы, witness-000000) —
  НЕПРИМЕНИМА в Mode N (B-1/B-3; C-9; документ 2 §10): witness-артефакт
  в Mode N → H76-B-28N; доказательство never-acked недостижимо →
  строгий режим хвоста (N-09…N-15 → BLOCKED); H76-B-36 в Mode N не
  порождается (зарезервирован); H76-B-37N — недоступность единственного
  домена.
* Stage 0-порядок фаз с WITNESS_PREPARE (6 фаз) заменён ратифицированным
  Mode N-циклом PJ→EJ→AJ→METADATA→ACK_COMMIT (B-1; R4 реализация).
* Stage 0-форматы metadata/ACK (с конфиг-якорями/штампами) заменены
  закрытыми схемами R4-A (документ 2 §2/§3 + ТЗ R4-A): metadata v1 —
  4 поля без штампа; ACK v1 — 6 полей без штампа и без
  witness_content_sha256; segment v1 — РОВНО 14 полей со штампом
  content_sha256.

### 19.4 Блокеров, требующих остановки R5-планирования, НЕТ

Ни один из пунктов §19.1–§19.3 не влияет на решения гейтов N0–N4,
классификацию N-01…N-17, архитектуру пакета или тест-матрицу R5.
Пункты §19.2 — существующие владельческие вопросы, не созданные
настоящей задачей.

### 19.5 Замечание владельцу (не блокирует)

Incident-персистентность: определение принадлежности дано в §14.2
(вне R5-движка; нормативный срок — R9/ND-3). Если владелец желает
реализовать IncidentRecordStore ранее (например, вместе с R5) — это
расширение scope этапа R5 и требует отдельного явного разрешения
владельца (L-20; roadmap §0: перечень разрешённых файлов этапа).

### 19.6 Следствие ратифицированных текстов после приёма частичного ACK (ISSUE B; уточнено R5-0B)

Если частичный ACK (N-07(в), §7.3) принят ПОЛНЫМ протоколом (после
R6/R7), файл ack-<G>.json остаётся на диске без финального `\n`
(write-once; recovery не переписывает — §16.4 п.1). Последующий
flush-цикл поколения G+1 разрешает предыдущий ACK ТОЛЬКО строгим
чтением файла (PRE-FLIGHT: `AckStore.read_head` →
`parse_canonical_bytes`; чтение prev для commit —
`resolve_prev_ack_sha256`) → отказ «artifact does not end with the
normative '\n' terminator» → ChainCorruptionError («голова ACK
нечитаема») → «НИЧЕГО (отказ ДО фазы 1)… цикл не начат;
recovery-разбор (R5); владелец» (план R4 §9, модель ошибок). Повторный
recovery при этом вернёт RECOVERY_COMPLETE на G — предписанный R4 путь
«recovery-разбор» зацикливается и продолжения записи не даёт. Это
СТРОГОЕ следствие ратифицированных текстов (документ 3 §3.2.1 —
«подтверждение основано на ФАКТИЧЕСКИ верифицированном содержимом»;
документ 2 §9 — никакого автоматического отбрасывания/переписывания;
R4-A заморожен), а НЕ дефект R5-плана: R5 read-only и не затрагивает
write-путь.

[Уточнение R5-0B] Предложенный в ревизии R5-0A владельческий путь
«TRUNC-1 поколения G» для этого сценария ПРИЗНАЁТСЯ НЕ УСТАНОВЛЕННЫМ
И ОТЗЫВАЕТСЯ: определение TRUNC-1 (документ 5 §7 п.1) требует, чтобы
удаляемые артефакты были НЕ подтверждены («верификация, что удаляемые
артефакты НЕ подтверждены (нет ссылки из ack ≤ K)»), а каскадно
принятый ack G — это голова (K=G), ссылающаяся на артефакты поколения
G; документ 2 §4 описывает TRUNC-1 только для НЕПОДТВЕРЖДЁННОГО
хвоста; RB-2 привязан к H76-B-31N. Считать принятый ACK
«неподтверждённым» без нормативного основания запрещено (RB-3:
«потеря подтверждённого поколения невосполнима средствами H7.6»).
Полный разбор законности путей, ответы на вопросы Q1–Q5 и варианты
решения владельца — §19.7. Семантика N-07(в) (§7.3, §7.1, §15, §17)
настоящей ревизией НЕ изменяется (ТЗ R5-0B §7).

### 19.7 N-07(v) ACK PROTOCOL COMPATIBILITY REVIEW (ТЗ R5-0B; ANALYSIS-ONLY)

Вопрос: совместима ли нормативная семантика N-07(в) (§7.3) с уже
реализованными контрактами R4/R4-A. Проверка выполнена ЗАНОВО по
исходным документам и коду (не по отчёту R5-0A): документ 2 §1/§1.2/
§3/§4/§8 N-07/§9; документ 3 §3.2/§3.2.1; документ 5 §2/§3/§7/§9
(RB-1…RB-7); Owner Ratification Checklist B-1 (строка 35)/B-3
(строка 37)/C-9 (строка 54); план R4 (§7, §9 — модель ошибок, строка
1205); отчёт аудита R4-A; код serialization.py/ack_store.py/verify0.py/
coordinator.py/schemas.py (baseline 98f020f5; код идентичен R4-A
поставке — diff 59b5a20→98f020f5 затрагивает только план).

**ИТОГ (Q5): N-07(v) ACCEPTANCE vs R4-A STRICT ACK RESOLUTION —
NORMATIVE/IMPLEMENTATION INCOMPATIBILITY.** В случае, когда полный
протокол (после R6/R7) принял частичный ACK (каскад N2–N6 зелёный),
ратифицированное восстановление завершается RECOVERY_COMPLETE на G,
но НИ ОДИН ратифицированный механизм не позволяет следующему
flush-циклу поколения G+1 разрешить предыдущий ACK. Несовместимость:
(а) НЕ блокирует планирование и реализацию R5 (R5 read-only; до
поставки R6/R7 ни один полный каскад не исполняется и ничего не
принимается); (б) НЕ устраняется настоящей задачей (правки
защищённых пакетов запрещены); (в) требует ОТДЕЛЬНОГО решения
владельца (вариант B или C таблицы ниже) ДО поставки полного
протокола и ДО продолжения записи на хранилище с принятым частичным
ACK.

**Q1 — что именно подтверждает N-07(в)** (пять утверждений НЕ
эквивалентны; разделены по ТЗ R5-0B §5):

| # | Утверждение | Следует из N-07(в)? | Основание |
|---|---|---|---|
| 1 | Валидность содержимого ACK | ДА: тело байт-в-байт канонично (зонд §7.3), схема ACK v1 закрыта, цепочка/bind/сегменты/записи верифицированы каскадом | документ 3 §3.2.1; документ 2 §1.2; §7.3 п.3 |
| 2 | Подтверждение поколения G | ДА (полным протоколом): «RECOVERY_COMPLETE на G (подтверждение по верифицированному содержимому)» | документ 2 §8 N-07(в); документ 3 §3.2.1 |
| 3 | Статус предшественника для G+1 | Нормативно ДА: prev_ack_sha256(G+1) = «canonical content hash ack-…json» (документ 2 §3, строки 173/184; §7 N2), следующее поколение = last durable ack + 1 (§4, OD-NEW-1). Механически НЕТ: значение хеша вычислимо из документа, но строгий парсер R4-A не может прочитать файл | документ 2 §3/§4; код ack_store.py/serialization.py |
| 4 | Разрешение завершить полный recovery | ДА | документ 2 §8 N-07(в); RECOVERY_PROTOCOL §11 |
| 5 | Возможность дальнейшей записи через R4 | НЕТ: N-07(в) не предоставляет и не обещает продолжение записи; R4 останавливает цикл fail-closed ДО фазы 1 | план R4 §9 (строка 1205); код coordinator.py (PRE-FLIGHT: expected_prev_ack_sha256 = head.ack_content_sha256 из read_head) |

**Q2 — «подтверждён, но неразрешим для следующего flush»: ДА, такое
состояние возможно, и протоколом оно НЕ спроектировано.**
Основания: (i) подтверждение — по верифицированному содержимому,
независимо от байт-полноты файла (документ 3 §3.2.1; документ 2 §8
N-07(в)); (ii) резолюция prev в R4 — ТОЛЬКО строгое чтение файла:
`parse_canonical_bytes` требует РОВНО один финальный `\n`
(serialization.py: «artifact does not end with the normative '\n'
terminator (partial file semantics; classification is R5)»), и
координатор получает prev из головы цепочки до фазы 1
(coordinator.py; PRE-FLIGHT) → ChainCorruptionError («голова ACK
нечитаема») → «НИЧЕГО (отказ ДО фазы 1)… цикл не начат;
recovery-разбор (R5); владелец» (план R4 §9, строка 1205); (iii)
повторный recovery возвращает RECOVERY_COMPLETE на G (§19.6) —
предписанный R4 путь «recovery-разбор» зацикливается. Ни один
ратифицированный текст не определяет переход от «RECOVERY_COMPLETE на
G с байт-неполной головой» к успешному циклу G+1: состояние не
запрещено, но и не предусмотрено; поведение системы в нём —
fail-closed (корректное, но тупиковое без владельческого действия).
Примечание: значение prev_ack_sha256(G+1) как canonical content hash
ДОКУМЕНТА (документ 2 §3) известно точно — препятствие чисто
механическое (строгий парсер над ФАЙЛОМ), что и делает вариант B
минимальным (см. таблицу).

**Q3 — TRUNC-1 для такого ACK: НЕ УСТАНОВЛЕН (не рекомендуется).**
Проверены: определение confirmed/unconfirmed (подтверждение — ack
цепочки; документ 2 §4/§6, OD-NEW-1), условия TRUNC-1 (документ 5 §7
п.1: «верификация, что удаляемые артефакты НЕ подтверждены (нет
ссылки из ack ≤ K)»), запрет авто-удалений (документ 2 §1.2: «никакие
временные/частичные файлы не удаляются автоматически — только
владельцем с incident record (C-8; A-3)»; документ 2 §9 п.3/п.10),
RB-2 (H76-B-31N; документ 5 §9), RB-3 («потеря подтверждённого
поколения невосполнима средствами H7.6»). Вывод: каскадно принятый
ack G — голова (K=G), ссылающаяся на артефакты поколения G;
precondition TRUNC-1 НЕ выполнен; документ 2 §4 описывает TRUNC-1
только как переиспользование позиции G НЕПОДТВЕРЖДЁННОГО хвоста;
RB-2 неприменим (классификация не B-31N). Объявление принятого ACK
«неподтверждённым» нормативного основания не имеет. ЛЕГАЛЬНАЯ
последовательность существует в R5-стадии (до поставки R6/R7, когда
принятие ещё НЕ состоялось): владелец удаляет частичный файл с
incident record (право прямо дано документом 2 §1.2) → свежий
recovery классифицирует артефакты G без ack G как B-31N → TRUNC-1
становится легальным → чистая граница G−1 → цикл G переисполняется
(документ 2 §4: «конфликт имён невозможен — write-once на пустом
наборе»). После ПОЛНОГО каскадного принятия эта последовательность
превращает подтверждённое поколение в удалённое — санкционирования
как протокольный путь не имеет (формат инцидента допускает
owner_decision=OTHER(описание) — документ 5 §9.1, но это регистрация
владельческого действия, а не протокольный путь).

**Q4 — нормативный путь продолжения записи на ТОМ ЖЕ хранилище без
изменения R4-A: ОТСУТСТВУЕТ** (для случая состоявшегося каскадного
принятия). Проверены только существующие механизмы: (i) резолюция
prev/read_head — только строгий парсер (заморожен); (ii) TRUNC-1 —
precondition не выполнен (Q3); (iii) RST-1 — scoped «BLOCKED →
COMPLETE» (документ 5 §7), хранилище в этом состоянии НЕ BLOCKED;
копия, предшествующая дефекту, уничтожает подтверждённое поколение G
(RB-3/RB-4: «невосполнима»/«владельческое решение»); (iv) INIT-1 /
RB-6 / RB-7 — легальны, но это НОВОЕ хранилище (после владельческой
записи о стирании / на новом корне), а не продолжение на том же;
(v) пропуск позиции (next = G+2) запрещён документом 2 §4/OD-NEW-1
(нумерация = позиция ack-цепочки). Обход строгого парсера не
предлагается (ТЗ R5-0B §8).

**Таблица вариантов** (выбор — ТОЛЬКО за владельцем; документы не
дают однозначного предписания):

| Вариант | Суть | Нормативное основание | Изменяемые файлы | Подтверждённая история | Write-once | Следующие поколения | Решение владельца |
|---|---|---|---|---|---|---|---|
| A | Оставить строгий R4-A; зелёный каскад N-07(в) → терминальное состояние «COMPLETE на G без продолжения записи» (только чтение) | Документ 2 §8 N-07(в) даёт COMPLETE, но НЕ даёт продолжения записи; классификация «BLOCKED» для зелёного каскада текстами НЕ предусмотрена — вариант A в чистом виде нормативно НЕ выводится и сам является отклонением, требующим ратификации | НЕТ (статус-кво) | сохраняется | не затрагивается | запись на данном хранилище невозможна (fail-closed) | ДА — признать состояние приемлемым (чтение/архив/новый корень) |
| B | Будущая минимальная коррекция R4/R4-A: prev-резолюция допускает нормативного кандидата §7.3 (тот же строгий зонд raw+`\n`, байт-в-байт каноничное тело; только для ack-файлов в prev-резолюции) | Единственный путь, устраняющий несовместимость без потери данных; зеркально повторяет §7.3; R2/R3/R4/R4-A защищены — без отдельного разрешения ЗАПРЕЩЕНО | `durable_persistence/flush/ack_store.py` (+ при выделении нормативного варианта парса — `serialization.py`), тесты R4, аудит-дополнение R4-A | не меняется: prev = canonical content hash ДОКУМЕНТА (документ 2 §3) — значение совпадает для принятого кандидата | не затрагивается (изменение read-path) | разблокирует G+1 на том же хранилище | ДА — ОБЯЗАТЕЛЬНО (изменение защищённых файлов) |
| C | Без правки R4-A: (C1 — только до состоявшегося принятия) удаление частичного ack G с incident record → B-31N → TRUNC-1 → переисполнение цикла G (документ 2 §1.2/§4; документ 5 §7/§9); (C2 — всегда) новый корень RB-6/RB-7 (INIT-1), старое хранилище остаётся верифицируемым архивом | C1: компоненты нормативны, но как путь ПОСЛЕ принятия НЕ подтверждён (превращает принятое поколение в удалённое); C2: прямо подтверждён (документ 5 §7 п.3; RB-6/RB-7; C-9) | НЕТ производственного кода; владельческие действия + incident records | C1: удаляет поколение G, цикл G переисполняется; C2: история старого хранилища сохраняется как архив | C1: имена свободны после удаления (документ 2 §4); C2: новый write-once домен | C1: цикл G переисполняется; C2: нумерация с 1 в новом хранилище | ДА — ОБЯЗАТЕЛЬНО (выбор C1/C2/A/B/отказ) |

Рекомендация плана (НЕ выбор за владельца): не опираться на
N-07(в)-принятие в сценариях, где после него ожидается запись на том
же хранилище, до выдачи владельческого решения (B или C2); в
R5-стадии нормативно корректной остаётся последовательность C1.
Семантика N-07(в) в §7.3/§7.1/§15/§17 настоящей ревизией НЕ
изменяется (ТЗ R5-0B §7). Новых H76-кодов, исключений, схем и правок
защищённых пакетов настоящая ревизия не вводит.

---

## 20. ЯВНОЕ ЗАЯВЛЕНИЕ О НЕИЗМЕННОСТИ PRODUCTION-КОДА И ТЕСТОВ
(ТЗ R5-0 §11 п.18)

Задача R5-0 создала; задачи R5-0A и R5-0B изменяют РОВНО ОДИН файл:
`verification/h7_6_r5/R5_ARCHITECTURE_PLAN.md` (план; НИКАКОГО кода и
НИКАКИХ тестов).

* Производственный код НЕ изменялся и НЕ создавался: ни один файл в
  `durable_persistence/**`, `virtual_execution/**`,
  `virtual_position/**`, `audit_ledger/**`, `execution_audit_glue/**`,
  `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/**` и прочих пакетах не
  затронут.
* Тесты НЕ изменялись и НЕ создавались: `verification/h7_6_r2/**`,
  `verification/h7_6_r3/**`, `verification/h7_6_r4/**`,
  `verification/h7_5_gate2_pre/**` — нетронуты; `verification/h7_6_r5/`
  содержит ТОЛЬКО настоящий план (никаких тестовых файлов).
* Нормативные документы (Stage 0, Implementation Spec, Owner
  Ratification, корневой SHA256_MANIFEST.txt) НЕ изменялись.
* НИКАКИХ commit/push/PR/merge; поставка — файл + ZIP владельцу
  (§22).

Механическое доказательство: `git status --porcelain` после правок
R5-0B показывает единственную запись ` M verification/h7_6_r5/
R5_ARCHITECTURE_PLAN.md`; `git diff --name-only` не содержит ничего
другого; `git diff --check` чист. Полная побайтовая сверка защищённых
поверхностей с HEAD `98f020f5…` (baseline R5-0B) выполняется скриптом
доказательства при поставке (git ls-tree + hash-object) — итог в
протоколе поставки.

---

## 21. СООТВЕТСТВИЕ ОСТАНОВОЧНЫМ УСЛОВИЯМ (ТЗ §12) — ИТОГ

| Условие | Статус | Обоснование |
|---|---|---|
| 10-состояний модель не найдена | не сработало | §3 (RECOVERY_STATE_MACHINE §1/§2 + B-3 + документ 5 §2) |
| Межэтапная несовместимость N-07(v)/R4-A | выявлена, не устранена; R5 BLOCKER отсутствует (R5 read-only) | §19.7. Отдельное решение владельца обязательно до поставки полного протокола R6/R7 и продолжения записи после принятия частичного ACK. |
| ACK/metadata-цепочка неинтерпретируема | не сработало | §6 (полный алгоритм на ратифицированных схемах) |
| R4 API недостаточен, нужны защищённые правки | не сработало | §16.3 — все модули строятся на существующей публичной поверхности |
| PI-2 необходим для недоказуемого решения | не сработало | §9.3 — fail-closed без опоры на PI-2 |
| Recovery-действие мутирует подтверждённые данные | не сработало | §16.4 п.1 — read-only |
| Граница пакета требует правки R2/R3/R4 | не сработало | §16.1 — новый субпакет |
| Требуется владельческое решение | не сработало (для планирования R5) | §0 п.8; §19.5 — только необязательное замечание. [R5-0B] §19.7 фиксирует НОВЫЙ вопрос владельцу (N-07(v)/R4-A совместимость): НЕ блокирует планирование и реализацию R5 (read-only), решение требуется ДО поставки полного протокола и ДО продолжения записи на хранилище с принятым частичным ACK |

Планирование R5-0 ЗАВЕРШЕНО и скорректировано задачами R5-0A и R5-0B
(ISSUE A/B/C — §3.3 прим. 1, §7.3, §14.3, §16.5, §19.6; N-07(v)
compatibility review — §19.7); реализация НЕ начата; R6/R7 НЕ
начинаются.

---

## 22. ПОСТАВКА (ТЗ R5-0B §10)

1. `verification/h7_6_r5/R5_ARCHITECTURE_PLAN.md` — настоящий файл
   (единственный ИЗМЕНЁННЫЙ файл задачи R5-0B).
2. ZIP `SAMSUNG_V4_H7_6_R5_0B_N07_COMPAT_REVIEW.zip` — содержит
   ТОЛЬКО настоящий файл; путь внутри архива — от корня репозитория
   (`verification/h7_6_r5/R5_ARCHITECTURE_PLAN.md`); без wrapper-папки;
   без кэшей/venv/`.git`/`__pycache__`/`.pytest_cache`; без полного
   репозитория; без неизменённых файлов.
3. Пermalinks владельцу: файл копируется в `download/` вне репозитория
   для передачи; commit/push/PR/merge НЕ выполняются.
