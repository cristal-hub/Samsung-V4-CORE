# SAMSUNG V4 CORE — H7.6 — R4 — НОРМАТИВНАЯ СВЕРКА (ПРЕДРЕАЛИЗАЦИОННЫЙ ОТЧЁТ)
# R4_NORMATIVE_RECONCILIATION_REPORT.md
# Статус: СВЕРКА ВЫПОЛНЕНА — ОБНАРУЖЕНЫ РАЗВИЛИЯ НОРМЫ И НЕСОВМЕСТИМОСТИ
# С ПОСТАВЛЕННЫМ R3 — РЕАЛИЗАЦИЯ R4 НЕ НАЧИНАЛАСЬ — WAITING FOR OWNER

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 / R4 (подготовка; нормативная сверка по §0.2 ТЗ R4)
**Дата:** 2026-12-10 (Europe/Moscow)
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.
**Результат сверки:** нормативные документы R4 НАЙДЕНЫ и ПРОЧИТАНЫ
целиком; противоречия между нормативными документами и поставленным
R3 ОБНАРУЖЕНЫ (F-1…F-4); по правилу ТЗ R4 §0.2 («Если нормативные
документы противоречат друг другу — STOP») и §14 (stop-conditions 2,
10) — **GLM останавливается до владельческих решений D-1…D-4**.
Реализация R4 (код, тесты, отчёт) НЕ начиналась. R5–R9 не затронуты.
commit/push/PR/merge не выполнялись.

---

## 1. БАЗА СВЕРКИ (фактическое состояние)

### 1.1 HEAD-состояния

| Объект | Значение | Проверка |
|---|---|---|
| HEAD, указанный в ТЗ R4 | `6b88f562fd5ddcac84499832ee302c55fa7d573b` | — |
| Фактический текущий HEAD `origin/main` на момент сверки | `f014c3d9ef427115dc01d93d273b1f869a9b9cb7` | `git fetch` 2026-12-10; `git log --oneline 9ab1385..origin/main` = {`6b88f56`, `f014c3d`} |
| Содержимое `6b88f56` | R3-B исходный код: `root.py`, `initialize.py`, `discovery.py`, `errors.py` (+48/34/53/159 строк) + `verification/h7_6_r3/test_reparse_boundary.py` (744 строки) | diff-stat |
| Содержимое `f014c3d` | РОВНО один новый файл относительно `6b88f56`: `R3-B_CORRECTION_AUDIT_REPORT.md` в КОРНЕ репозитория | `git diff --name-only 6b88f56 f014c3d` |
| Рабочее дерево сверки | чистое, checkout `f014c3d` (detached), `git status --porcelain` = пусто | выполнено |

* Байт-идентичность проверена: все 5 файлов R3-B в `6b88f56` идентичны
  исполнительской копии предыдущего этапа (SHA-256 попарно совпали).
* Файл `R3-B_CORRECTION_AUDIT_REPORT.md` из `f014c3d` байт-идентичен
  (SHA-256 `4e197931…`) отчёту, сгенерированному исполнителем в R3-B и
  переданному владельцу; загрузка выполнена владельцем. Исполнитель
  НИКАКОЙ ретроспективный отчёт задним числом не создавал и в дерево
  ничего не добавлял: дерево сверки чистое.

### 1.2 Фиксация по п. 0.1 ТЗ R4 (R3-B report в GitHub HEAD)

* В HEAD `6b88f56` (указан в ТЗ R4) отдельного R3-B correction report
  НЕТ — подтверждено деревом коммита.
* В фактическом текущем HEAD `f014c3d` отчёт ЕСТЬ, но (а) расположен
  в корне репозитория, а не в `verification/h7_6_r3/` (место по
  конвенции предыдущих этапов), и (б) загружен владельцем (провenance
  доказан байт-идентичностью). Факт зафиксирован как есть; перенос
  файла внутрь `verification/h7_6_r3/` был бы изменением дерева и
  БЕЗ отдельного разрешения не выполнялся.
* Реальные Windows-проверки R2/R3/R3-B остаются обязательными для
  владельца; НЕ заявляются выполненными.

### 1.3 Среда и команды сверки (исполнительская, Linux)

* Python 3.12.16; pytest 9.0.2; Linux x86_64 (исполнительская среда,
  НЕ целевая Windows).
* Репозиторий восстановлен клонированием канонического источника
  `cristal-hub/Samsung-V4-CORE`; `git fetch origin` — чтение;
  push/PR не выполнялись.

---

## 2. ИНВЕНТАРЬ НОРМАТИВНЫХ ДОКУМЕНТОВ (п. 1–9 §0.2 ТЗ R4)

Все перечисленные документы найдены в дереве `f014c3d`, прочитаны
целиком (для объёмных — по существенным разделам, с указанием), их
SHA-256-манифесты проверены командой `sha256sum -c`:

| Набор | Документы | Манифест |
|---|---|---|
| Stage 0 (`01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_6_PERSISTENCE/`) — ратифицированная основа | 14 док.: ARCHITECTURE_AUDIT_REPORT, CRASH_CONSISTENCY_MATRIX, FAILURE_AND_CORRUPTION_MATRIX, H7_6_ARCHITECTURE_OVERVIEW, H7_6_STAGE_0_FINAL_AUDIT_REPORT, IMPLEMENTATION_ROADMAP, JOURNAL_OWNERSHIP_AND_DATA_MODEL, OPEN_DECISIONS_AND_RISKS, RECOVERY_PROTOCOL, RECOVERY_STATE_MACHINE, SCHEMA_VERSIONING_AND_MIGRATION, SECURITY_AND_SAFETY_BOUNDARIES, SNAPSHOT_AND_REPLAY_DESIGN, STORAGE_DESIGN | `SHA256_MANIFEST.txt` — OK (exit 0) |
| Implementation Specification (`…/SAMSUNG_V4_STAGE_H7_6_IMPLEMENTATION_SPEC/`) — OWNER RATIFIED WITH LIMITATIONS 2026-12-09 | док. 1 MASTER; док. 2 MODE_N_ACK_AND_METADATA_PROTOCOL; док. 3 WINDOWS_NTFS_DURABILITY_CONTRACT; док. 4 H7_6_API_AND_DATA_CONTRACTS; док. 5 H7_6_FAILURE_AND_RECOVERY_SPEC; док. 6 H7_6_IMPLEMENTATION_ROADMAP_R1_R9; док. 7 H7_6_ACCEPTANCE_AND_TEST_MATRIX; док. 8 H7_6_OPEN_DECISIONS_AND_IMPLEMENTATION_RISKS; док. 9 H7_6_OWNER_RATIFICATION_IMPL_SPEC_2026-12-09; док. 10 H7_6_PRE_R2_READINESS_REPORT (+2 отчёта Correction G/H) | `SHA256_MANIFEST.txt` — OK (exit 0) |
| Owner Ratification package | 9 док. (Decision Record, Decision Register, Ratification Checklist, Limitations, Evidence Matrix, независимые аудиты и пр.) | `SHA256_MANIFEST.txt` — OK (exit 0) |
| FINAL_DOSSIER_AUDIT | 4 док. + манифест | OK (exit 0) |
| Корневой манифест поставки H7.5 | `SHA256_MANIFEST.txt` (42 записи) | OK — 42/42 (exit 0) |

Отображение пунктов §0.2 ТЗ R4 на документы:

1. Исходные Stage 0 нормативные документы — найдены (14 док., таблица выше).
2. Документы, определяющие R4 — док. 6 §R4 (дорожная карта, ратифицирована); док. 2 §1–§9 (протокол ACK/metadata Mode N, ратифицирован B-1); док. 4 §2/§3/§6/§9/§10 (API-контракты и модель ошибок); док. 5 §1/§8 (crash-модель и точки вызова); док. 7 §1/§6/§7 (матрица приёмки, строки R4); док. 3 (примитив записи); док. 1 §2–§6 (архитектура Mode N).
3. Утверждённые контракты EJ/PJ/AJ — Stage 0 `JOURNAL_OWNERSHIP_AND_DATA_MODEL.md` §1–§2 (владельцы: EJ — H7.5 virtual_execution, PJ — H7.3.1 virtual_position, AJ — H7.4 audit_ledger; 8-полевая verbatim-огибающая; словари kinds 11/7; identity-формулы; AJ нереконструируем из EJ — L-21) + док. 4 §4 (контракт огибающей restore — R6, НЕ R4).
4. Нормативный контракт FlushCoordinator — док. 4 §3 (конструктор, `flush(suffix_pj/suffix_ej/suffix_aj) -> FlushResult`, `flush_after_recovery`, UnfinishedCycleError, JournalSources — read-only адаптеры); док. 1 §3 (компонентная схема); док. 6 §R4 (VERIFY-0 в составе этапа).
5. Правила ACK_COMMIT — док. 2 §3 (ack-схема v1: ack_index == flush_generation, metadata_content_sha256, confirmed_boundary{pj,ej,aj}, prev_ack_sha256; БЕЗ witness-полей и time-полей); док. 2 §6 фаза 5 (5a VERIFY-0 → 5b запись ack; завершение = успешный возврат 5b); док. 2 §4 (нумерация по позиции ack-цепочки — OD-NEW-1 ACCEPT); док. 4 §2 (`AckStore.commit_ack`); док. 5 §10 (наблюдаемость утраты ack; L-9; OD-NEW-2 ACCEPT OPTION α).
6. Правила канонизации / record identity / sequence / timestamp — H2 validators (`canonical_json`, `canonical_sha256`, `stamp_document`, `verify_document_stamp`, `require_iso_utc`; `jsonable_copy`/`deep_freeze` — в submodule `validators.immutability`); Stage 0 H76-DV-7 (identity-формы источников не затрагиваются; storage-штампы — отдельный уровень); B-2/док. 2 §9 п.2 (системное время НЕ участвует в порядке/подтверждении); док. 4 §9 (storage_identity; запрет путей/env/времени в identity); порядок = generation/record_index.
7. Crash consistency matrix — док. 2 §8 (Mode N: N-01…N-17 — ратифицированная матрица цикла R4/R5) + док. 5 §1/§4 + Stage 0 CRASH_CONSISTENCY_MATRIX (шестифазный режим F — для Mode N применим через сужение док. 2 §10; окна W-α/W-β/W-γ — док. 3 §3.2).
8. Security / schema versioning — Stage 0 SECURITY_AND_SAFETY_BOUNDARIES §1–§8 (режим, направление импортов, белый список действий, white-list H7.6: read-only интеграция, собственный storage, recovery-оркестрация); SCHEMA_VERSIONING_AND_MIGRATION §2–§6 (версии storage/segment/metadata/ack-схем; проверка версии раньше содержательных проверок; unknown version → несовместимость); док. 2 §2–§3 (`meta_schema_version = 1`, `ack_schema_version = 1`).
9. Ограничения R2/R3 — док. 6 §0 (разрешённые файлы: `durable_persistence/**` + `verification/h7_6_<stage>/**`, НИЧЕГО больше; защищённый перечень; L-20 — поэтапный явный запуск); факт поставленных поверхностей R2 (`durable_persistence/platform/`, 7 production-файлов) и R3 (`durable_persistence/storage/`, 6 production-файлов) сверен.
10. Таблица соответствия — §4 настоящего отчёта.

---

## 3. НОРМАТИВНЫЙ SCOPE R4 (сводка ратифицированных требований)

**R4 = «Flush-координатор Mode N (цикл + ACK-протокол)»** (док. 6 §R4):

* Разрешённые файлы: `durable_persistence/flush/**` (SegmentStore,
  MetadataStore, AckStore, FlushCoordinator, VERIFY-0, каноническая
  сериализация) + `verification/h7_6_r4/**`. НИЧЕГО сверх (док. 6 §0;
  док. 10 §3).
* Цикл (ратифицирован B-1, док. 2 §6): **Фаза 1 PJ → Фаза 2 EJ
  (ЕДИНЫЙ сегмент на цикл, исходный порядок record_index) → Фаза 3 AJ
  → Фаза 4 METADATA → Фаза 5 ACK_COMMIT (5a VERIFY-0: перечитывание
  всех артефактов фаз 1–4, сверка хешей и boundary-цифр; 5b запись
  ack-\<G\>.json)**. ACK_COMMIT завершён ТОЛЬКО после успешного
  возврата 5b. Следующий цикл НЕ начинается до завершения ACK_COMMIT
  предыдущего (конвейеризация запрещена).
* WITNESS_PREPARE в Mode N ОТСУТСТВУЕТ (B-1; witness-артефакты →
  H76-B-28N); ACK_COMMIT — единственная точка durable-подтверждения;
  metadata — манифест, НЕ подтверждение.
* Все артефакты — canonical JSON + `\n`, ТОЛЬКО через примитив R2
  `durable_write_once` (CreateFileW(CREATE_NEW) → WriteFile с проверкой
  written==len → FlushFileBuffers → CloseHandle; temp/rename/os.replace
  запрещены; U9 остаётся UNPROVEN).
* Пустая дельта журнала в цикле → сегмент НЕ создаётся; в metadata —
  пустой перечень; boundary указывает на последний артефакт предыдущего
  поколения (G=1 с пустым суффиксом невозможен по построению).
* Ошибки: закрытая модель док. 4 §6 (13 исключений ↔ H76-B-xxN);
  любой отказ фазы → цикл не завершён (UnfinishedCycleError для
  повторного flush до recovery-разбора); fail-closed, никаких
  auto-recovery/auto-retry/auto-delete (RT-01/RT-02).
* Каденс (C-4): flush после каждого `deliver()` с непустым suffix и
  после каждой RecoverySession — точка вызова определяется glue
  (док. 5 §8); FlushCoordinator каденс не решает. S-02: однописатель.
* Запреты (док. 2 §9, 11 пунктов; док. 4 §10, 11 инвариантов): никаких
  witness-полей/файлов/состояний; никаких time-полей; никаких
  UUID/случайных имён; никакого авто-отбрасывания хвоста; никаких
  «транзакций» между журналами (L-3: storage-механизм, не транзакция);
  никаких temp-файлов; никакого повторного init; никаких
  durability-заявлений до R8-B.
* Acceptance R4 (док. 6 §R4): полный цикл по док. 2 §6; блокировка
  следующего цикла до ACK (UnfinishedCycleError — негативный тест);
  пустые дельты; ack-цепочка валидна после N ≥ 50 циклов; VERIFY-0
  обнаруживает подмену любого артефакта между фазами (fault-injection
  перед 5a); попытка ack без metadata → отказ; metadata с
  несуществующим prev (G>1) → ChainCorruptionError; write-once
  нарушения; witness-поля структурно невозможны.
* Строки матрицы приёмки, закреплённые за R4 (док. 7): A-01, A-03,
  M-04, RT-01, RT-02, S-02, S-07 (плюс доли A-02 с R5).
* НЕ входит в R4 (док. 6): recovery-движок N0-N7/N-01…N-17 (R5),
  restore_records/replay (R6, OD-NEW-3 stop-gate), cross-layer (R7),
  process-kill/power-loss (R8), acceptance (R9), snapshots
  (опциональные якоря — док. 4 §8, вне scope R4), incidents
  (владельческий путь runbook'ов, R9/IR-*).

**Компоненты из §2 ТЗ R4 → ратифицированные модули R4:**

| Компонент из ТЗ R4 | Ратифицированный носитель | Комментарий |
|---|---|---|
| Execution Journal / Position Journal / Audit Journal | УЖЕ СУЩЕСТВУЮТ — защищённые слои H7.5/H7.3.1/H7.4 | R4 НЕ создаёт журналы и НЕ пишет в слои; чтение suffix-дельт через публичные API/read-only адаптеры (JournalSources) |
| Journal Record | verbatim-записи (8-полевая огибающая, JOURNAL_OWNERSHIP §2) | обрабатываются SegmentStore verbatim, без интерпретации |
| Journal Writer | SegmentStore (док. 4 §2) | пишет ТОЛЬКО в собственное хранилище, одним примитивом R2 |
| Flush Coordinator | FlushCoordinator (док. 4 §3) | фазы 1-5, один цикл за раз, VERIFY-0 |
| Commit Metadata | MetadataStore (док. 4 §2, схема док. 2 §2) | манифест, не подтверждение |
| ACK Commit | AckStore.commit_ack (док. 4 §2, схема док. 2 §3) | единственная точка подтверждения |

---

## 4. ТАБЛИЦА СООТВЕТСТВИЯ: нормативное требование → будущий модуль R4 → тест

| # | Нормативное требование (источник) | Модуль R4 | Тест (план R4; детализация — в ТЗ реализации) |
|---|---|---|---|
| 1 | Цикл Фаза 1 PJ → 2 EJ → 3 AJ → 4 METADATA → 5 ACK_COMMIT (док. 2 §6, B-1; док. 6 §R4; Stage 0 H76-DV-1 rev. C) | `FlushCoordinator.flush` | полный цикл: ack-\<G\> записан последним; порядок файлов по mtime-не-зависимым признакам (наличие артефактов после каждой фазы при fault-инъекции); A-01 |
| 2 | ACK_COMMIT — единственная точка подтверждения; metadata — манифест (док. 1 §2; док. 2 §2/§6; док. 4 §10 п.4) | `AckStore.commit_ack`, `MetadataStore` | отсутствие ack → граница не сдвигается (позитив через API координатора: FlushResult не выдаётся при отказе 5a/5b); A-02/R4-доля |
| 3 | ACK-схема v1 без witness/time-полей; ack_index==flush_generation (док. 2 §3) | `AckStore` | структурная сверка полей записанного ack; негатив: попытка добавить witness-поле → структурно невозможна (фиксированная схема); A-03 |
| 4 | VERIFY-0 до 5b: перечитывание артефактов фаз 1-4, хеши, boundary-цифры (док. 2 §6 5a; док. 4 §2) | `FlushCoordinator` (VERIFY-0) | fault-injection порчи каждого артефакта перед 5a → отказ цикла ДО ack; acceptance док. 6 §R4 |
| 5 | Секвенционное правило: следующий цикл не начинается до завершения ACK_COMMIT (док. 2 §6; док. 4 §10 п.3) | `FlushCoordinator` | повторный flush после отказавшего цикла → UnfinishedCycleError; негативный тест док. 6 §R4 |
| 6 | Write-once: все артефакты через durable_write_once; CREATE_NEW; запрет os.replace/temp/rename (док. 3 §3.1/§3.5; док. 2 §1) | SegmentStore/MetadataStore/AckStore | повторная запись существующего имени → WriteOnceViolationError; grep-контроль запрещённых конструкций; W-01-связка |
| 7 | Canonical JSON + `\n`; детерминированные байты (док. 2 §1; B-6) | сериализация R4 | побайтная детерминированность при повторном цикле на тех же входах (без перезаписи — на отдельном экземпляре хранилища) |
| 8 | Единый EJ-сегмент в исходном порядке record_index; verbatim (док. 2 §6 фаза 2; JOURNAL_OWNERSHIP §2.1; M-04) | `SegmentStore.write_segment` | перестановка входной последовательности → SegmentOrderError (H76-B-21N); сортировка-маскировка запрещена |
| 9 | Несмежные record_index → отказ (док. 4 §2) | `SegmentStore` | негатив: разрыв/перестановка индексов → SegmentOrderError |
| 10 | prev-цепочки: prev_metadata_sha256 (док. 2 §2), prev_ack_sha256 (док. 2 §3), prev_segment_digest (док. 4 §2; ацикличность док. 2 §5) | MetadataStore/AckStore/SegmentStore | цепочка валидна после N ≥ 50 циклов (док. 6 §R4); metadata с несуществующим prev (G>1) → ChainCorruptionError |
| 11 | Пустая дельта → сегмент не создаётся; boundary на предыдущее поколение; G=1 нулевая граница (док. 2 §6) | FlushCoordinator/Stores | позитив на трёх комбинациях пустых дельт; сверка boundary-цифр |
| 12 | Ошибки fail-closed: StorageIOError (disk-full, RT-02), VerifyFailedError, WriteOnceViolationError, SegmentOrderError, ChainCorruptionError, UnfinishedCycleError (док. 4 §6) | все модули | эмуляция IO-отказа на каждой фазе → отказ цикла до ACK; частичный хвост не маскируется |
| 13 | Никаких авто-повторов/авто-удаления/auto-fallback (RT-01; док. 2 §9 п.3/10; B-2E) | все модули | негатив: отсутствие путей удаления/ретрая записей в коде (структурный аудит); отказ → остановка без действий |
| 14 | Однописатель (L-19; S-02) | FlushCoordinator | документированный контракт + тест-предусловие одновременного координатора |
| 15 | Нет time-полей; порядок только generation/record_index (B-2; S-07) | все модули | grep-контроль схем артефактов; тест отсутствия time-полей |
| 16 | Storage identity без путей/env/времени в identity-формах (док. 4 §9) | FlushCoordinator/отчёт цикла | тест состава FlushResult/identity |
| 17 | Формат имён: закрытый перечень шаблонов (док. 2 §1.2) | SegmentStore/MetadataStore/AckStore | тест имён: segment-\<G:06d\>-\<n:04d\>.json / metadata-\<G:06d\>.json / ack-\<G:06d\>.json; НО см. находку F-2 (конфликт с раскладкой R3) |
| 18 | Импорты: только stdlib + H2 validators; чтение публичных API слоёв; никаких мутаций защищённых пакетов (док. 4 §0; Stage 0 SECURITY §2) | весь пакет | структурный аудит импортов; SHA-256 защищённых пакетов diff = 0 |
| 19 | Windows + локальная NTFS (OD-H76-8; док. 3 §4) | весь пакет | Windows-интеграционные тесты — ТОЛЬКО на реальном Windows у владельца; Linux — NOT RUN с маркером REAL_WINDOWS_ONLY |

---

## 5. СООТВЕТСТВИЕ ТЕСТОВОГО ПЕРЕЧНЯ ТЗ R4 (§10) РАТИФИЦИРОВАННОЙ МАТРИЦЕ

| П. ТЗ R4 | Покрытие в ратифицированных документах | Статус плана |
|---|---|---|
| 1 позитив каждого журнала | док. 6 §R4 acceptance; док. 7 A-01/M-04 | покрывается |
| 2 негатив типов/схем | док. 4 §6 (закрытая модель ошибок); док. 2 §7 | покрывается |
| 3 каноническое представление | док. 2 §1 (canonical JSON + `\n`); B-6 | покрывается |
| 4 write-once | док. 3 §3.1/§3.5; W-01; док. 2 §9 п.9 | покрывается |
| 5 порядок сброса | док. 2 §6 (B-1) | покрывается (см. F-1 — порядок фаз PJ/EJ требует владельческого подтверждения) |
| 6 отказ на каждом шаге | док. 2 §8 (N-02…N-07 — R8-A/R5-сверка); RT-02 | для R4 — fault-injection по фазам внутри flush; полная матрица N — R5/R8 |
| 7 запрет ACK при частичной фиксации | док. 2 §6 5a; док. 4 §2 (commit_ack после VERIFY-0) | покрывается |
| 8 запрет перезаписи | док. 3 §3.1 (B-2D/B-2E); W-01 | покрывается |
| 9 запрет авто-повторов | док. 3 §3.4 (ретрай ТОЛЬКО шага 1 примитива, ≤3); B-2E; док. 2 §9 | покрывается |
| 10 запрет авто-удаления | RT-01; док. 2 §9 п.10; C-5 | покрывается |
| 11 детерминированность | B-2; OD-NEW-5; док. 6 §0 (без sleep/сети/часов) | покрывается |
| 12 fault injection | док. 6 §R4 (инъекция порчи перед 5a); OD-NEW-5 (pytest; subprocess/TerminateProcess — R8) | покрывается (в R4 — seam-инъекции; process-kill — R8) |
| 13 Windows + локальная NTFS | док. 3 §4/§7; маркер REAL_WINDOWS_ONLY (конвенция R2/R3) | Linux: NOT RUN для реальных Windows-тестов; прогон владельцем обязателен |
| 14 регрессия R2+R3 | команда `python -m pytest verification/h7_6_r3 verification/h7_6_r2 -q` (конвенция R3-отчёта + ТЗ R4 §10) | baseline до R4: **318 passed, 18 skipped** (все skips — REAL_WINDOWS_ONLY; Python 3.12.16/pytest 9.0.2, Linux) |
| 15 структурный аудит отсутствия R5–R9 | док. 6 §R4 scope; S-01 (grep-контроль L-17) | покрывается |

---

## 6. НАХОДКИ СВЕРКИ (F-1…F-6) — факты и точные ссылки

### F-1. Порядок фаз PJ/EJ: норматив = PJ → EJ; формулировка §1/§5 ТЗ R4 (EJ → PJ) нормативному тексту противоречит; в паспорте R3 остаётся residue-константа

**Нормативные источники, все согласны: PJ первый.**

1. Stage 0 `H7_6_ARCHITECTURE_OVERVIEW.md`, решение H76-DV-1 rev. C:
   «Шестифазный flush-цикл … **(1) PJ** → **(2) EJ** — ЕДИНЫЙ сегмент …
   → **(3) AJ** → **(4) METADATA** → (5) WITNESS_PREPARE →
   (6) ACK_COMMIT».
2. Stage 0 `JOURNAL_OWNERSHIP_AND_DATA_MODEL.md` §2.1: «Причинный
   порядок **PJ → EJ** обеспечивается порядком фаз flush-цикла
   (PJ-сегмент durable РАНЬШЕ EJ-сегмента — STORAGE_DESIGN §3.3)».
3. Stage 0 `STORAGE_DESIGN.md` §3.1/§3.3: «PJ → EJ обеспечивается
   порядком ФАЗ (PJ-сегмент durable РАНЬШЕ …)»; «порядок фаз
   PJ → EJ → AJ, воспроизводящий …».
4. Stage 0 `STORAGE_DESIGN.md` §3.7: паспорт
   `"flush_cycle_phases": ["PJ", "EJ", "AJ", "METADATA", "WITNESS_PREPARE", "ACK_COMMIT"]`.
5. Implementation Spec (ратифицировано B-1): док. 1 §2 «Цикл записи
   (ратифицирован B-1): PJ → EJ → AJ → METADATA → ACK_COMMIT»;
   док. 2 §6 «ПОРЯДОК ЗАПИСИ ЦИКЛА G (ратифицированный, B-1)» — Фаза 1
   PJ … Фаза 5 ACK_COMMIT; док. 2 §1.1
   `"flush_cycle_phases": ["PJ","EJ","AJ","METADATA","ACK_COMMIT"]`;
   док. 6 §R4 acceptance: «полный цикл PJ→EJ→AJ→METADATA→ACK_COMMIT».
6. История вопроса (Stage 0 `ARCHITECTURE_AUDIT_REPORT.md` CA-1):
   исходный порядок Stage 0 «EJ → PJ → AJ» был ЗАМЕНЁН Correction
   A/B на PJ → EJ («Было (Stage 0): H76-DV-1 — порядок сброса
   EJ → PJ → AJ → metadata»; «порядок сброса EJ → PJ порождал
   неразрешимое окно “EJ fill_applied без PJ-перехода”»).
   Все вхождения «EJ → PJ» в текущем дереве Stage 0 — исторические
   описания «Было» в аудите либо НЕупорядоченный словарь
   `segment_flush_phase_enum = {EJ, PJ, AJ}` (множество, не порядок).

**Residue в поставленном R3:** `verification/h7_6_r3/R3_AUDIT_REPORT.md`
§19 «Открытые вопросы» п.1 фиксирует, что ТЗ R3 §1.1 давало
«PJ → EJ → AJ → METADATA → ACK_COMMIT», а «Stage 0 в трёх местах
фиксирует EJ → PJ → AJ», и что «по решению владельца Q1 (приоритет
Stage 0) в паспорт записана нормативная константа
`flush_order = [EJ, PJ, AJ]`; реальный flush-цикл ратифицируется на
R4». Фактически в текущем дереве Stage 0 ни одна из трёх цитированных
позиций (STORAGE_DESIGN §3.4; JOURNAL_OWNERSHIP §4; ARCH_OVERVIEW
H76-DV-1) не содержит упорядоченного «EJ → PJ» — цитирование отчёта
R3 с текущим текстом Stage 0 не сходится (вероятно, за порядок была
принята последовательность в перечне-множестве {EJ, PJ, AJ} либо
историческая формулировка CA-1). Следствия:

* паспорт R3 содержит поле `flush_order = [EXECUTION_JOURNAL,
  POSITION_JOURNAL, AUDIT_JOURNAL]` (т.е. EJ первым) —
  `durable_persistence/storage/format_manifest.py:108-109,180-181`;
* это поле НЕ существует ни в схеме Stage 0 §3.7, ни в схеме док. 2
  §1.1 (см. F-3), и его порядок противоречит ратифицированному циклу;
* файл R3 защищён: без владельческого решения поле не изменяется.

**Требуемое решение D-1 (владелец):** подтвердить, что нормативный
порядок фаз для R4 = **PJ → EJ → AJ → METADATA → ACK_COMMIT**
(по Stage 0 H76-DV-1 rev. C и ратифицированному B-1), тем самым
сознательно отклонив формулировку §1/§5 ТЗ R4 (EJ → PJ) как
предположение, не прошедшее сверку; и решить судьбу residue-константы
`flush_order` в паспорте R3: (а) оставить как есть (защищённая
поверхность, поле — декларативный атрибут паспорта, НЕ участвует в
порядке фаз R4), либо (б) выровнять отдельной коррекцией R3 (вне R4).

### F-2. Раскладка каталогов: тройное расхождение Stage 0 §3.1 ↔ док. 2 §1 ↔ поставленный R3; R4 не может записать ack-артефакты в созданное R3 хранилище без владельческого решения

**Stage 0 `STORAGE_DESIGN.md` §3.1 (раскладка, ратифицированная
основа):** `journals/execution_journal|position_journal|audit_journal`
(сегменты `seg-000NNN.json`, per-journal сквозная нумерация);
`metadata/meta-000001.json…`; `acks/ack-000001.json…`;
`snapshots/vpm-state-000001.json…`; правило: «корень и подкаталоги
создаются РОВНО ОДИН РАЗ явной владельческой командой инициализации
(init_storage, §3.8); runtime-код H7.6 каталогов не создаёт
(fail-closed: „структура не создаётся молча“)».

**Implementation Spec док. 2 §1/§1.2 (Mode N v1, ратифицировано):**
`segments/pj|ej|aj/segment-<G>-<n>.json`; `metadata/metadata-<G>.json`;
`acks/ack-<G>.json`; `incidents/incident-<n>.json` (лениво, док. 4 §2:
«Каталог создаётся лениво первым incident record — init_storage его НЕ
создаёт»); `snapshots/snapshot-<G>.json` (опционально); ЗАКРЫТЫЙ
перечень шаблонов N0-гейта: ЛЮБОЙ другой файл/каталог в дерево-зоне →
H76-B-28N → RECOVERY_BLOCKED.

**Поставленный R3 (`durable_persistence/storage/format_manifest.py`
`STORAGE_LAYOUT_DIRECTORIES`):** создаёт РОВНО 6 каталогов —
`journals`, `journals/{execution_journal, position_journal,
audit_journal}`, `metadata`, `snapshots`. НЕ создаёт: `acks/`,
`incidents/`, `segments/`. Обнаружение (`discovery.py`): допустимые
записи корня = `{storage_format.json, journals, metadata, snapshots}`
(`ROOT_ALLOWED_ENTRIES`), ЛЮБАЯ иная запись корня →
`ArtifactConflictError` («unknown conflicting artifacts … discovery
does not modify them»); допустимые записи `journals/` =
`{execution_journal, position_journal, audit_journal}`.

**Конфликт для R4 (жёсткий, механический):**

1. Примитив R2 `durable_write_once` (шаг 0) требует, чтобы каталог
   назначения СУЩЕСТВОВАЛ, и НЕ создаёт его. После init R3 каталога
   `acks/` НЕ существует → запись `ack-<G>.json` невозможна.
2. Создание `acks/` runtime-кодом R4 прямо запрещено Stage 0 §3.1
   («runtime-код H7.6 каталогов не создаёт») — ратифицированная норма.
3. Даже если `acks/` создать, discovery R3 отклонит хранилище
   (`acks` ∉ `ROOT_ALLOWED_ENTRIES`); то же относится к лениво
   создаваемому `incidents/` (док. 4 §2) и к любому дереву
   `segments/` по док. 2 §1.
4. Схемы имён несовместимы: Stage 0 — `seg-000NNN.json` (per-journal
   сквозная нумерация), `meta-000001.json`; док. 2 §1 (Mode N) —
   `segment-<G>-<n>.json` (поколение + per-journal индекс внутри
   поколения), `metadata-<G>.json`, `ack-<G>.json`; каталоги
   `journals/execution_journal…` vs `segments/pj…`.

Дополнительно: ратифицированный scope R3 (док. 6 §R3) требовал
«discovery-инвентаризацию по ЗАКРЫТОМУ перечню шаблонов — Correction
A-2, включая incidents (A-3)» и функцию `open_storage` — поставленный
R3 (перескоупированный ТЗ R3, решения владельца Q1–Q6) реализовал
иную поверхность (`discover_storage`, раскладка Stage 0 §3.1, паспорт
§3.4/§3.7-семейства). Согласованного (ратифицированного) документа,
отображающего схему док. 2 §1 на поставленное дерево R3, в репозитории
НЕТ.

**Требуемое решение D-2 (владелец)** — один из вариантов:
(а) ратифицировать отображение: артефакты R4 пишутся в СУЩЕСТВУЮЩУЮ
раскладку R3 (`journals/<journal>/`, `metadata/`) с явным владельческим
решением по именам файлов (`seg-…`/`meta-…` Stage 0 §3.1 против
`segment-…`/`metadata-…` док. 2 §1), месте ack-цепочки (создание
`acks/` отдельной владельческой операцией инициализации — новая
мини-команда, либо включение `acks/`/`incidents/` в раскладку init
коррекцией R3-C), и обновлением закрытого перечня discovery
(коррекция R3-C);
(б) коррекция R3-C ДО R4: добавить `acks/` (+ допустимость
`incidents/` в discovery) в `init_storage`/discovery, после чего R4
следует док. 2 §1 в части ack/metadata;
(в) иное владельческое отображение с явным ратификационным документом.
Без D-2 реализация R4 механически невозможна без нарушения либо
Stage 0 §3.1, либо док. 2 §1/§1.2, либо поверхности R3.

### F-3. Схема storage_format.json: тройное расхождение (Stage 0 §3.7 ↔ поставленный R3 ↔ док. 2 §1.1)

* Stage 0 §3.7: `storage_schema_version, journal_ids, flush_cycle_phases,
  segment_flush_phase_enum, ack_journal_enabled, witness_mode,
  witness_config, stamp_algorithm, canonicalizer, storage_created_at_utc,
  content_sha256` (H2-штамп).
* Поставленный R3 (`build_manifest_document`): ровно 7 полей —
  `storage_schema_version, journal_ids, flush_order, stamp_algorithm,
  canonicalizer, storage_created_at_utc, content_sha256` (строгая
  проверка точного набора ключей; неизвестные поля →
  `StorageFormatInvalidError`). Поля `flush_cycle_phases`,
  `segment_flush_phase_enum`, `ack_journal_enabled`, `witness_mode`,
  `witness_config`, `profile` — ОТСУТСТВУЮТ; поле `flush_order`
  отсутствует в обеих нормативных схемах (см. F-1).
* Док. 2 §1.1 (Mode N v1): `storage_schema_version, profile="MODE_N_V1",
  flush_cycle_phases=[PJ,EJ,AJ,METADATA,ACK_COMMIT],
  segment_flush_phase_enum=[EJ,PJ,AJ], ack_journal_enabled=true,
  witness_mode="none", journals=["pj","ej","aj"], identity_contract_refs,
  created_by, environment_attestation` — без H2-штампа content_sha256.

Следствия: (1) паспорт Mode N v1 по док. 2 §1.1 был бы ОТКЛОНЁН
строгой валидацией R3 (неизвестные поля); (2) паспорт R3 не содержит
полей, на которые опираются док. 4 §9 (`storage_identity` включает
`profile`) и N0/FORMAT_VALIDATION (R5: профиль MODE_N_V1);
(3) R4 сам паспорт не строит и не меняет (это поверхность R3), но
VERIFY-0/координатор опираются на хранилище как на Mode N v1 —
формальное несоответствие паспорта профилю Mode N остаётся.

**Требуемое решение D-3 (владелец):** признать паспорт R3 действующей
поверхностью v1 (R4 не зависит от полей профиля; профильные поля
Mode N — предмет коррекции R3/версии схемы 2 в будущем), либо
ратифицировать коррекцию R3-C, приводящую паспорт к док. 2 §1.1
(изменение защищённой поверхности — отдельный аудит по образцу
R3-A/R3-B).

### F-4. API-формы док. 4 §1–§3 против поставленного R3

| Пункт док. 4 | Поставлено R3 | Расхождение |
|---|---|---|
| `StorageRoot{root_path, profile, format_document}` | `StorageRoot{path, volume_root, file_system}` (иммутабельная модель R3-A/R3-B) | имена/состав атрибутов |
| `open_storage(root_path) -> StorageRoot` | отсутствует; есть `discover_storage(directory, *, api=None) -> DiscoveredStorage` | функция с нормативным именем не существует |
| `init_storage(root_path, *, owner_declaration)` | `init_storage(directory, *, mode, api=None)`, mode=константа `INITIALIZE_NEW`; owner_declaration встроен в паспорт как метка `created_by` (решение Q1/Q3) | сигнатура |
| `SegmentStore/MetadataStore/AckStore/FlushCoordinator` | отсутствуют (scope R4) | соответствует плану — создаются в R4 |
| JournalSources | отсутствует (R4) | интерфейс уточняется в ТЗ R4: read-only адаптеры, `flush(suffix_pj/suffix_ej/suffix_aj)` |

**Требуемое решение D-4 (владелец):** подтвердить, что R4
использует поставленную поверхность R3 КАК ЕСТЬ (обёртки в слое
`durable_persistence/flush/`: корень — через `StorageRoot.from_path`/
`discover_storage`; профиль/формат-документ — из
`DiscoveredStorage.manifest`), а формулы док. 4 §1 читаются в
R4-адаптации, зафиксированной в ТЗ R4; ЛИБО ратифицировать коррекцию
R3-C по API-формам. Изменение R3 без отдельного разрешения запрещено
(§8 ТЗ R4).

### F-5. Статус R3 и регрессионная база

* R3 НЕ ПРИНЯТ (приёмка — только после реального Windows-прогона
  владельца; R3_AUDIT_REPORT §0/§20). Это НЕ блокирует сверку, но
  acceptance R4 (Windows-строки) наследует ту же границу.
* Регрессионная база до R4 (команда ТЗ R4 §10.14):
  `python -m pytest verification/h7_6_r3 verification/h7_6_r2 -q` →
  **318 passed, 18 skipped** (18 = REAL_WINDOWS_ONLY: реальные вызовы
  kernel32/GetVolumeInformation только на Windows; Linux не заменяет).
  Python 3.12.16, pytest 9.0.2, Linux x86_64.
* Защищённая поверхность: корневой манифест 42/42; манифесты Stage 0,
  Implementation Spec, Owner Ratification, FINAL_DOSSIER_AUDIT — OK;
  полное дерево `f014c3d` (852 файла) снято на SHA-256 снапшот
  исполнителя (baseline до R4; файл вне репозитория).

### F-6. Прочие зафиксированные факты (без действий)

* `jsonable_copy`/`deep_freeze` (док. 4 §0) находятся в submodule
  `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.immutability`
  (в верхнеуровневом `validators.__init__` не ре-экспортированы);
  R3 их не использует; для R4 путь импорта — submodule (отклонение от
  буквального прочтения док. 4 §0 отсутствует: тот же принятый
  публичный модуль H2).
* R3-B: заголовок файла `root.py` честно фиксирует ограничения
  (TOCTOU-неатомарность проверки компонентов, subst-редирект не
  обнаруживается, U9 UNPROVEN) — для R4 это готовый seam:
  `ensure_no_path_redirection(root, relative_parts=…)` покрывает
  префиксы нормативных подкаталогов, которые R4 будет адресовать.
* Документ Stage 0 IMPLEMENTATION_ROADMAP.md (Correction E) описывает
  R3/R4 в Mode F-редакции (R3 = журналы+координатор, R4 =
  WITNESS_PREPARE/ACK). Позднее ратифицированная дорожная карта док. 6
  (Mode N) переопределила содержание этапов (R3 = раскладка/init,
  R4 = flush-координатор). Фактические поставки R2/R3 следуют док. 6.
  Противоречия СУБСТАНЦИИ (порядок PJ→EJ, ACK-семантика, write-once)
  между обеими дорожными картами НЕТ; расхождение — в привязке
  объёмов к номерам этапов, закрыто ратификацией док. 6 и фактом
  поставок. Зафиксировано, чтобы владелец мог при желании выпустить
  уточнение Stage 0 (документ защищён — самовольно не меняется).

---

## 7. РЕШЕНИЯ, ТРЕБУЕМЫЕ ОТ ВЛАДЕЛЬЦА (блокируют старт R4)

| ID | Вопрос | Варианты (владелец решает) | Затрагиваемые документы/поверхности |
|---|---|---|---|
| **D-1** | Порядок фаз цикла | (а) подтвердить нормативный **PJ → EJ → AJ → METADATA → ACK_COMMIT** (Stage 0 H76-DV-1 rev. C; ратифицированный B-1) и отклонить формулировку §1/§5 ТЗ R4; судьба residue `flush_order=[EJ,PJ,AJ]` в паспорте R3: оставить (рекомендация — поле декларативное) или выровнять коррекцией R3-C | ТЗ R4 (формулировка владельца); R3-файл (только при выборе выравнивания) |
| **D-2** | Раскладка артефактов R4 | (а) писать в существующую раскладку R3 + влад. решение по именам файлов и размещению ack-цепочки + коррекция R3-C (discovery-перечень); (б) коррекция R3-C ДО R4 (acks/ в init + incidents/ в discovery) и далее строго док. 2 §1; (в) иное явное ратификационное отображение | Stage 0 §3.1; док. 2 §1/§1.2; R3 (`initialize.py`, `discovery.py`, `format_manifest.py`) — при коррекции |
| **D-3** | Паспорт storage_format.json | (а) признать паспорт R3 действующим v1; профильные поля Mode N отложить к версии схемы 2 / будущей коррекции (рекомендация: R4 не зависит от профиля); (б) коррекция R3-C к док. 2 §1.1 до R4 | R3 (`format_manifest.py`); док. 2 §1.1; SCHEMA_VERSIONING |
| **D-4** | API-формы стыковки R4↔R3 | (а) R4 адаптирует поставленную поверхность R3 в слое flush (рекомендация: ноль изменений защищённых пакетов), док. 4 §1 читается в R4-адаптации, фиксируемой ТЗ R4; (б) коррекция R3-C (open_storage/profile/format_document) до R4 | док. 4 §1; R3-поверхность |

Все четыре решения — владельческие (GLM не принимает их сам:
L-20; правила док. 8 §6 п.4 «любое расхождение фактов кода со
спецификацией → stop + отчёт владельцу»).

---

## 8. ПОЛНЫЙ ПЕРЕЧЕНЬ ИЗМЕНЁННЫХ/СОЗДАННЫХ ФАЙЛОВ ЭТОЙ СВЕРКИ

* В дереве репозитория (checkout `f014c3d`): **0 файлов** создано,
  изменено, удалено. `git status --porcelain` = пусто (дважды: до и
  после сверки).
* Вне репозитория (исполнительская среда): настоящий отчёт
  `download/R4_NORMATIVE_RECONCILIATION_REPORT.md`; снапшот хешей
  дерева `r4_pre_reconciliation_hashes.txt` (852 файла); скрипт снятия
  снапшота. В поставку R4 не входят.

---

## 9. ПРОВЕРКИ ЗАЩИЩЁННОЙ ПОВЕРХНОСТИ (выполнены в ходе сверки)

* `sha256sum -c SHA256_MANIFEST.txt` (корень): 42/42 OK.
* Манифест Stage 0: OK. Манифест Implementation Spec: OK. Манифест
  Owner Ratification: OK. Манифест FINAL_DOSSIER_AUDIT: OK.
* Байт-идентичность R3-B (`6b88f56`) исполнительской копии: 5/5 файлов.
* Регрессия R2+R3: 318 passed / 18 skipped (REAL_WINDOWS_ONLY) —
  baseline зафиксирован до начала R4.

---

## 10. ЧЕСТНЫЙ ИТОГОВЫЙ СТАТУС

```
R4 НОРМАТИВНАЯ СВЕРКА ВЫПОЛНЕНА — КОД НЕ ПИСАЛСЯ — ТЕСТЫ НЕ ПИСАЛИСЬ —
НОРМАТИВНЫЕ ДОКУМЕНТЫ R4 НАЙДЕНЫ И ПРОЧИТЕНЫ (Stage 0 × 14 + Implementation
Spec × 11 + Ratification + Dossier) — ВСЕ МАНИФЕСТЫ OK —
ОБНАРУЖЕНЫ: F-1 (порядок PJ/EJ: норматив PJ→EJ; формулировка ТЗ R4 EJ→PJ
не подтверждается; residue flush_order в паспорте R3),
F-2 (раскладка: R3 не создаёт acks/; discovery-перечень не допускает
acks/segments/incidents; имена Stage 0 §3.1 ≠ док. 2 §1),
F-3 (три разные схемы паспорта storage_format.json),
F-4 (API-формы док. 4 §1 ≠ поставленный R3) —
4 ВЛАДЕЛЬЧЕСКИХ РЕШЕНИЯ (D-1…D-4) ТРЕБУЮТСЯ ДО СТАРТА РЕАЛИЗАЦИИ —
STOP ПО §0.2/§14 ТЗ R4 СОБЛЮДЁН — R2/R3/H2/Stage 0 НЕ ТРОНУТЫ (0 diff) —
R5–R9 ОТСУТСТВУЮТ — WINDOWS-ПРИЁМКА R3 НЕ ЗАЯВЛЯЕТСЯ —
DURABILITY-ЗАЯВЛЕНИЙ НЕТ (U1/U2/U9 UNPROVEN ДО R8-B)
```

**Рекомендация исполнителя** (не решение): варианту (а) в D-1 (подтвердить
PJ → EJ по ратифицированной норме); D-2 — минимальная коррекция R3-C
(acks/ в init-раскладку + incidents/ в допустимых записях discovery +
явное ратификационное отображение имён артефактов на док. 2 §1) ПО
ОТДЕЛЬНОМУ разрешению владельца до старта R4; D-3 — вариант (а); D-4 —
вариант (а). Все коррекции R3 — отдельные поставки с собственными
аудитами, тестами и SHA-256-проверками, по образцу R3-A/R3-B.

После получения решений D-1…D-4 GLM готов выпустить ТЗ-совместимый
план реализации R4 (модули, тесты, матрица соответствия, ZIP-поставка)
и — только после отдельного явного разрешения владельца — начать
реализацию.
