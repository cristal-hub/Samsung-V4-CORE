# SAMSUNG V4 — STAGE H.7.4 (PHASE 1.3: NUMERICAL EXAMPLES & DOCUMENT CONSISTENCY CORRECTION)
# README_H7_4 — AUDIT & ACCOUNTING LEDGER (ARCHITECTURE PACKAGE)

**Дата:** 2026-12-04.
**Тип стадии:** ARCHITECTURE ONLY / DOCUMENTATION ONLY / READ ONLY /
RESEARCH ONLY / VIRTUAL EXECUTION ONLY. Реализация Python-кода
ЗАПРЕЩЕНА (ноль файлов кода, ноль тестов, ноль исполняемых
артефактов).
**База:** текущий базлайн репозитория PHASE 1.3 —
`a470c5f09a501c7378cb253370fc7b9cc3a9390f` (main; = пакет PHASE 1.2
интегрирован владельцем). ПРЕДЫДУЩИЙ базлайн документации H7.4
PHASE 1.2 — `48a3da1eed4f80b19c947af133b391de6f53b076` (НЕ текущий
HEAD). ПРЕДЫДУЩИЙ базлайн документации H7.4 PHASE 1 —
`1af7d383c5fd1c0409d4e93ef463a38ee505ef94` (НЕ текущий HEAD).
Дерево КОДА идентично `9659dec…` — diff 9659dec..a470c5f0 содержит
ТОЛЬКО каталог SAMSUNG_V4_STAGE_H7_4/ (проверено git diff).
**Статус поставки:** READY FOR OWNER REVIEW — H7.4 PHASE 1.3
(воспроизводимость числовых примеров восстановлена РОВНО из
документированных входов; см. §6.3).
Реализация H.7.4 НЕ начинается без отдельного согласования владельца
(критерий завершения задания §9; решения OD-1…OD-16 — PROPOSED).

---

## 1. Назначение

H.7.4 Audit & Accounting Ledger — единый владелец глобального аудита
(N-10 [ФАКТ]): append-only регистрация фактов всех слоёв в единую
tamper-evident hash-chain (DC-9 [ФАКТ]), целостность записей,
проверяемая связь событий разных слоёв, сверка digest'ов слой-журналов
через принятые публичные API, минимальные сводки учёта по записанным
фактам (v1 — РОВНО audit_summary(), OD-13=B). Ledger — пассивный
наблюдатель: не источник решений, не торговые вычисления, не записи в
другие слои, без брокеров/ордеров/реальных денег.

**PHASE 1.1:** исправлены четыре противоречия,
выявленные проверкой PHASE 1: №1 — processing_timestamp/детерминизм
hash chain (правило P-ID + примеры A/B/C); №2 — OD-13: v1 API без
position_accounting_summary; №3 — H.6 DecisionJournal как внешний
digest-only источник (не слой AUDIT_LAYERS); №4 — отдельная
идемпотентность LEDGER-операций (OD-15).

**PHASE 1.2:** исправлены четыре замечания
проверки PHASE 1.1: №1 — processing_timestamp: разделены три понятия
identity (source record identity / AuditRecord identity projection /
evidence payload — AUDIT_RECORD_MODEL §3.4), граница правила P-ID
(рекурсивное исключение из проекции ≠ identity-нейтральность меток,
покрытых source identity), пример B разделён на B1/B2, примеры §10
переопределены на полностью заданные валидные входы с независимо
вычисленными SHA-256; №2 — event_time: точная семантика относительно
source identity (входит в контрактные композиции Reader/Position
[ФАКТ кода]; V-9=B — про identity СОБЫТИЯ, не про контрактные
композиции журналов); №3 — LEDGER Сценарий 2: статус MISMATCH_DIGEST
при различных digest (вариант A владельца), kind ledger_digest_mismatch,
op_id пересчитан; №4 — базлайны: 48a3da1 = текущая база PHASE 1.2,
1af7d383 = предыдущая база документации PHASE 1 (НЕ HEAD). Добавлено
решение OD-16; открытые вопросы перенумерованы (№1–№9). Проверка
исправлений — ARCHITECTURE_REVIEW_REPORT §7.

**PHASE 1.3 (настоящая поставка):** исправлена воспроизводимость
числового примера AUDIT_RECORD_MODEL §10 (задание PHASE 1.3 §3–§6):
№1 — position_id пересчитан РОВНО по формуле PD-1 из НЕИЗМЕНЁННЫХ
identity-полей примера (прежний якорь fe5b52fe… формуле не
соответствовал: PD-1 даёт a1fbf9a5…725f); №2 — run_identity заменён
ПОЛНЫМ объектом AL-1 из 13 полей (DATA_CONTRACTS §3) вместо
сокращённой формы из 2 полей; run_identity_sha256 вычислен по
контракту (f77278cf…5453) и genesis (OD-2) пересчитан; №1-с —
source записи журнала примера исправлен на «SIGNAL» (закрытый
словарь JOURNAL_SOURCES [ФАКТ dictionaries.py]; «VPM» не существует
— выявлено обязательной проверкой числового сценария §6); ВСЕ
производные хеши (transition_sha256/record_sha256/audit_sha256
A/B1/B2/C) пересчитаны и согласованы между документами; №3 — даты
поставки приведены к дате подготовки PHASE 1.3 (2026-12-04);
исторические даты предыдущих поставок сохранены. Проверка —
ARCHITECTURE_REVIEW_REPORT §8.

## 2. Карта документов

| Документ | Что фиксирует |
|---|---|
| ARCHITECTURE_H7_4.md | назначение, позиция в конвейере, границы слоёв, инварианты AL-1…AL-14, семантика времени/P-ID (§6), «что НЕ делает» |
| DATA_CONTRACTS_H7_4.md | контракты (DC-9-конкретизация, RunIdentity, AuditJournal, отчёты вкл. digest-only вариант, конфигурация), закрытые словари (вкл. DIGEST_ONLY_SOURCES/LEDGER_OP_MARKER), таблица конкретизации DC-9 |
| AUDIT_RECORD_MODEL.md | модель AuditRecord (14 полей), доказательный payload vs identity projection (правило P-ID §3), три понятия identity и граница правила (§3.4), примеры A/B1/B2/C (§10 — полностью заданные входы, вычисленные SHA-256; PHASE 1.3 — position_id по PD-1 и ПОЛНЫЙ run_identity AL-1), per-kind таблица извлечения якорей, LEDGER_RECORD_KINDS + ledger_operation_id (§6) |
| HASH_CHAIN_AND_INTEGRITY.md | genesis, сцепка prev/audit, verify_chain, append-only, сверка digest()/digest_for() с точными контрактными композициями источников (§6.1 — event_time включён явно), трёхсущностное разграничение и контракт digest-only H.6 (§6.2), checkpoint |
| IDEMPOTENCY_AND_REPLAY.md | три реестра: дедуп слой-записей (§1.1), LEDGER-операции по ledger_operation_id (§1.2, OD-15), ключ chain (§1.3); матрицы повторов; сценарии §7.1–§7.3 (Сценарий 2 в редакции PHASE 1.2: MISMATCH_DIGEST/ledger_digest_mismatch); replay bit-for-bit |
| RESET_AND_RECOVERY.md | RESET-семантика (audit не очищается), recover() (восстановление обоих реестров; сверка op_id), матрица повреждений, разграничение с C-1…C-10 |
| PUBLIC_API_AND_DEPENDENCIES.md | структура пакета audit_ledger/, API AuditLedger (вкл. audit_summary — единственная сводка v1; observe("LEDGER") запрещён), JournalDigestSource + digest-only протокол, ошибки, запреты импортов |
| DOWNSTREAM_INTEGRATION.md | glue-интеграция (пассивный наблюдатель в каноническом цикле), границы слоёв, трёхсущностное разграничение H.6/H.7.0/H.7.4 (§1), сводки v1 (§3 — OD-13=B), швы H.7.5/H.7.6 |
| FAILURE_AND_THREAT_ANALYSIS.md | AL-TF-01…22, классы отказов, остаточные риски |
| OWNER_DECISION_MATRIX.md | OD-1…OD-16 PROPOSED (OD-13=B — направление задано владельцем; OD-16 — рекомендация варианта A); унаследованные ratified-ограничения (V-9=B в точной формулировке); открытые вопросы §3 №1–№9 |
| IMPLEMENTATION_ROADMAP.md | blueprint будущего ТЗ реализации: модули, тест-группы A–I (вкл. P-ID и реестры), критерии приёмки |
| TRACEABILITY_MATRIX.md | требование → документ → контракт (двусторонне) + трассировка корректировок PHASE 1.1 (§5) и PHASE 1.2 (§6) |
| ARCHITECTURE_REVIEW_REPORT.md | перекрёстный аудит: согласованность/совместимость/полнота + PHASE 1.1 CORRECTION VERIFICATION (§6) + PHASE 1.2 CORRECTION VERIFICATION (§7) + PHASE 1.3 CORRECTION VERIFICATION (§8) |
| CHANGE_REPORT.md | состав поставки, метод сверки, изменения PHASE 1.3 (история PHASE 1.1/1.2 — §8) |
| SHA256_MANIFEST.txt | SHA-256 всех .md пакета (сам себя не содержит) |

## 3. Формат поставки

ZIP с repo-relative путями (без внешней wrapper-папки), готовый к
распаковке непосредственно в корень репозитория; внутри — РОВНО
каталог `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_4/`
(15 .md + manifest). Хеши — SHA-256 raw bytes, UTF-8, LF; независимая
перепроверка владельцем обязательна (sha256sum).

## 4. Критерий завершения и следующий шаг

PHASE 1.3 завершена: числовые примеры воспроизводимы РОВНО из
документированных входов (position_id — по формуле PD-1;
run_identity — полный объект AL-1; source — из закрытого словаря
JOURNAL_SOURCES; все производные хеши пересчитаны и согласованы —
ARCHITECTURE_REVIEW_REPORT §8), документы пакета взаимно согласованы.
Следующий шаг — РЕШЕНИЕ ВЛАДЕЛЬЦА по OD-1…OD-16 и открытым вопросам
№1–№9 (OWNER_DECISION_MATRIX §3) и выдача ТЗ реализации H.7.4
(IMPLEMENTATION_ROADMAP — заготовка). Без отдельного согласования
владельца реализация не начинается.

## 5. Ключевые ссылки [ФАКТ], на которых построен пакет

* DC-9 AuditRecord: `SAMSUNG_V4_STAGE_H6_2_ARCHITECTURE/DATA_CONTRACTS.md` §11–§12.
* N-10 / §4.6: `SAMSUNG_V4_STAGE_H6_2_ARCHITECTURE/README_H6_2_ARCHITECTURE.md`;
  `DOWNSTREAM_ARCHITECTURE.md` §4.6; `IMPLEMENTATION_ROADMAP.md` (H.7.4).
* V-9=B (точная формулировка): `OWNER_DECISIONS_H6_2_1.md` §1/§2 —
  «event time и processing timestamp … не участвующие в идентичности
  СОБЫТИЯ» (прецедент decision_model.py:488-490 — оба поля вне
  decision_sha256); интерпретация для identity-представления
  AuditRecord — правило P-ID (AUDIT_RECORD_MODEL §3) с границей
  PHASE 1.2 (§3.4), подтверждение — открытый вопрос №4; семантика
  source identity (event_time/вложенные метки в контрактных
  композициях журналов) — OD-16 (вопрос №5).
* Граница H.7.3→H.7.4: `SAMSUNG_V4_STAGE_H7_3/DOWNSTREAM_INTEGRATION.md` §3;
  `AUDIT_AND_EVENT_MODEL.md` §5–§7.
* Код базы a470c5f0 (текущий базлайн PHASE 1.3; дерево кода идентично
  9659dec — проверено git diff 9659dec..a470c5f0):
  `virtual_position/journal.py` (record_identity_payload — ЯВНАЯ
  6-полевая композиция, digest()/digest_for() БЕЗ record_sha256;
  verify_*, 7 kinds вкл. advance_confirmation),
  `virtual_position/model.py` (PositionTransition.as_dict ВКЛЮЧАЕТ
  processing_timestamp — факт глубины вложенности меток),
  `decision_stream/journal.py` (record_identity_payload = полная
  запись минус processing_timestamp — digest ВКЛЮЧАЕТ record_sha256;
  7 kinds), `signal_interpretation/journal.py` (4 kinds),
  `risk_gate/journal.py` (5 kinds), `decision_engine/decision_journal.py`
  (публичный API: all_records/journal_for/count/count_for/digest/
  digest_for; записи БЕЗ per-record record_sha256; digest = хеш полных
  записей), `runtime_orchestration/run_registry.py` (RunSpec),
  `virtual_position/canonical.py` (PD-1: position_identity_payload/
  position_id_from — 7-полевая композиция position_id),
  `virtual_position/dictionaries.py` (JOURNAL_SOURCES — закрытый
  словарь источников записи журнала; «VPM» в словаре отсутствует),
  `virtual_position/manager.py` (OPENED-переходы записываются с
  source=D.JOURNAL_SOURCE_SIGNAL),
  `decision_stream/notices.py` (DC-2/3/4),
  `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/validators/canonical.py`
  (canonical_json: sort_keys, separators (",",":"), ensure_ascii,
  allow_nan=False).

## 6. Что исправлено (сводка)

### 6.1. PHASE 1.1

| № | Замечание проверки PHASE 1 | Где исправлено |
|---|---|---|
| 1 | processing_timestamp/детерминизм hash chain | правило P-ID: AUDIT_RECORD_MODEL §3 (доказательный payload vs identity projection; рекурсивное исключение) + примеры A/B/C §10; HASH_CHAIN §3/§4/§6.1; ARCHITECTURE §6; интерпретация V-9=B зафиксирована, подтверждение — вопрос №4 |
| 2 | OD-13: состав v1 публичного API | вариант B во всех документах: v1 = audit_summary() только (PUBLIC_API §3); position_accounting_summary — deferred (DOWNSTREAM §3); согласованы OWNER_DECISION_MATRIX/PUBLIC_API/DOWNSTREAM/ARCHITECTURE/DATA_CONTRACTS/IMPLEMENTATION_ROADMAP |
| 3 | H6 DecisionJournal и границы AUDIT_LAYERS | трёхсущностное разграничение (H.6 — внешний digest-only источник; DECISION_STREAM — слой H.7.0; H.7.4 — владелец chain): HASH_CHAIN §6.2, DOWNSTREAM §1, AUDIT_RECORD_MODEL §7, ARCHITECTURE §4; контракт результата digest-only (source_id/scope/counts/статус/структурное расхождение); реальные публичные методы H.6 [ФАКТ]; ограничение базлайна — вопрос №6 |
| 4 | собственные LEDGER-записи и idempotency | разделение реестров: §1.1 слой-записи (ключ (layer, record_sha256 hex64); None — не идентификатор) и §1.2 LEDGER-операции (ledger_operation_id по закрытым op_scope; восстановление replay'ем; без фиктивного record_sha256); сценарии §7.1–§7.3; OD-15 |

### 6.2. PHASE 1.2

| № | Замечание проверки PHASE 1.1 | Где исправлено |
|---|---|---|
| 1 | processing_timestamp: рекурсивное исключение заявлялось как универсальный гарант; примеры не воспроизводились из документированных входов (payload не соответствовал ни одному валидному transition_kind) | три понятия identity + граница правила: AUDIT_RECORD_MODEL §3.3 (уточнение)/§3.4 (новый); пример B → B1/B2; примеры §10 полностью переписаны (валидный OPENED-переход; все хеши независимо вычислены; иллюстративные входы помечены); HASH_CHAIN §1; DATA_CONTRACTS §2; ARCHITECTURE §6; FAILURE AL-TF-12/AL-TF-21; RESET_AND_RECOVERY §3.4 №2; IMPLEMENTATION_ROADMAP группа A; OD-16; ARCHITECTURE_REVIEW_REPORT §7.1 |
| 2 | event_time описывался как исключённый из identity вопреки принятому коду | точная семантика в AUDIT_RECORD_MODEL §2 (строка event_time)/§3.3/§4 п.2; HASH_CHAIN §6.1; DATA_CONTRACTS §2/§9 (time_policy); ARCHITECTURE §6; OWNER_DECISION_MATRIX §2 (V-9=B — точная формулировка)/§3 №4/OD-16; ARCHITECTURE_REVIEW_REPORT §7.2 |
| 3 | LEDGER Сценарий 2: RECONCILED при различных expected/actual digest | вариант A владельца: статус MISMATCH_DIGEST + kind ledger_digest_mismatch + op_id пересчитан (52a4fb21…); согласованность статус/kind/count проверена; иллюстративные входы vs вычисленные значения разделены; IDEMPOTENCY §7; ARCHITECTURE_REVIEW_REPORT §7.3 |
| 4 | 1af7d383 ошибочно назывался текущим HEAD | единая двухбазлайнная формулировка (48a3da1 = текущая база PHASE 1.2; 1af7d383 = предыдущая база PHASE 1) во всех 15 документах и манифесте; база инспекции кода — 48a3da1; ARCHITECTURE_REVIEW_REPORT §7.4 |

### 6.3. PHASE 1.3 (настоящая поставка)

| № | Исправление (задание PHASE 1.3) | Где исправлено |
|---|---|---|
| 1 | position_id числового примера не соответствовал формуле PD-1 | пересчитан РОВНО по PD-1 [ФАКТ virtual_position/canonical.py position_id_from] из НЕИЗМЕНЁННЫХ identity-полей примера: a1fbf9a5…725f; полный 7-полевый payload приведён в §10; все производные хеши (transition_sha256/record_sha256/audit_sha256 A/B1/B2/C, genesis) пересчитаны; формула PD-1 не переопределялась — AUDIT_RECORD_MODEL §10; ARCHITECTURE_REVIEW_REPORT §8.1/§8.5; CHANGE_REPORT §2 |
| 2 | run_identity в примере — сокращённая форма (2 поля) при участии в расчёте audit_sha256 | заменён ПОЛНЫМ объектом AL-1 из 13 полей (DATA_CONTRACTS §3), значения заданы явно без сокращений; run_identity_sha256 вычислен по контракту (f77278cf…5453); genesis (OD-2) и все audit_sha256 пересчитаны — AUDIT_RECORD_MODEL §10; DATA_CONTRACTS шапка; ARCHITECTURE_REVIEW_REPORT §8.2/§8.5 |
| 1-с | source записи журнала примера «VPM» вне закрытого словаря JOURNAL_SOURCES | исправлен на «SIGNAL» [ФАКТ dictionaries.py; manager.py: OPENED — source=SIGNAL]; выявлено обязательной проверкой числового сценария (задание §6); record_sha256(R) и зависимые хеши пересчитаны — AUDIT_RECORD_MODEL §10; ARCHITECTURE_REVIEW_REPORT §8.3 |
| 3 | даты поставки | даты корректировки PHASE 1.3 = 2026-12-04 (фактическая дата подготовки); исторические даты предыдущих поставок сохранены; даты-события примеров — СОДЕРЖИМОЕ ДАННЫХ; дата коммита не подменялась — все 15 .md (шапки); SHA256_MANIFEST.txt; CHANGE_REPORT §2 |
| С | междокументная согласованность | проверка задания PHASE 1.3 §7 (PD-1/V-9=B/P-ID/LEDGER-ключ/H6/OD-13/базлайны — без переопределений); трассировка — TRACEABILITY §7; ARCHITECTURE_REVIEW_REPORT §8.6 |
