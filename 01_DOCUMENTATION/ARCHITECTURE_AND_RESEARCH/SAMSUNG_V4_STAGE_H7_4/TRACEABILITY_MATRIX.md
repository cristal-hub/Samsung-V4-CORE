# SAMSUNG V4 — STAGE H.7.4 (PHASE 1.3: NUMERICAL EXAMPLES & DOCUMENT CONSISTENCY CORRECTION)
# TRACEABILITY_MATRIX — МАТРИЦА ТРАССИРУЕМОСТИ

**Дата:** 2026-12-04. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**PHASE 1.2:** добавлен раздел §6 — трассировка четырёх корректировок
PHASE 1.2 (замечание → исправление → документы); в §3 добавлена
строка OD-16. Раздел §5 (трассировка PHASE 1.1) сохранён.
**PHASE 1.3:** добавлен раздел §7 — трассировка исправлений PHASE 1.3
(position_id по PD-1; полный run_identity AL-1; source=SIGNAL;
даты поставки). Разделы §5/§6 сохранены.
**База:** текущий базлайн репозитория PHASE 1.3 —
`a470c5f09a501c7378cb253370fc7b9cc3a9390f` (main; = пакет PHASE 1.2
интегрирован владельцем). ПРЕДЫДУЩИЙ базлайн документации H7.4
PHASE 1.2 — `48a3da1eed4f80b19c947af133b391de6f53b076` (НЕ текущий
HEAD). ПРЕДЫДУЩИЙ базлайн документации H7.4 PHASE 1 —
`1af7d383c5fd1c0409d4e93ef463a38ee505ef94` (НЕ текущий HEAD).
Дерево КОДА идентично `9659dec…` — diff 9659dec..a470c5f0 содержит
ТОЛЬКО каталог SAMSUNG_V4_STAGE_H7_4/ (проверено git diff).
**Назначение:** двусторонняя трассируемость «требование ТЗ H.7.4 →
документ пакета → решение/контракт → вышестоящий контракт», проверка
направления зависимостей и запретных зон (прецедент TRACEABILITY_MATRIX
H.7.3 [ФАКТ документа]).

---

## 1. Требования задания H.7.4 → документы пакета

| Требование (раздел задания) | Документ(ы) пакета | Раздел |
|---|---|---|
| §1 цель (единый владелец глобального аудита; append-only; целостность; связь событий слоёв) | README §1; ARCHITECTURE §1–§3 | — |
| §2 исследование DC-9 и N-10 | DATA_CONTRACTS §9; AUDIT_RECORD_MODEL §1–§2; OWNER_DECISION_MATRIX §2 | — |
| §2 PositionJournal публичные API; record_sha256/transition_sha256; digest()/digest_for(rid) | AUDIT_RECORD_MODEL §4/§8; HASH_CHAIN §6–§7; DOWNSTREAM §1 | — |
| §2 модели событий и идентичности слоёв | AUDIT_RECORD_MODEL §5 (per-kind таблица); DOWNSTREAM §1 | — |
| §2 RESET, recovery, повторная доставка | RESET_AND_RECOVERY; IDEMPOTENCY | — |
| §2 границы ответственности слоёв | DOWNSTREAM §1–§2/§6–§7; ARCHITECTURE §4 | — |
| §3.1 модель AuditRecord и закрытые словари полей | AUDIT_RECORD_MODEL §2/§6; DATA_CONTRACTS §8 | — |
| §3.2 единая последовательность глобальных audit-записей | AUDIT_RECORD_MODEL §2 (audit_index); HASH_CHAIN §3; IDEMPOTENCY §1.3 | — |
| §3.3 hash-chain с проверяемой связью prev/current | HASH_CHAIN §2–§5 | — |
| §3.4 каноническая сериализация и детерминированный SHA-256 | AUDIT_RECORD_MODEL §3 (правило P-ID: доказательный payload vs identity projection) и §10 (примеры A/B/C); HASH_CHAIN §2/§3 | — |
| §3.5 append-only и защита от изменения истории | HASH_CHAIN §5; IDEMPOTENCY §3 №8 | — |
| §3.6 идемпотентность и обнаружение дубликатов | IDEMPOTENCY §1–§3, §7 (дедуп слой-записей §1.1; реестр LEDGER-операций §1.2; сценарии §7) | — |
| §3.7 проверка целостности PositionJournal через digest/digest_for | HASH_CHAIN §6–§7 | — |
| §3.8 обработка расхождений и повреждённых записей | AUDIT_RECORD_MODEL §4 п.2; HASH_CHAIN §6.3; IDEMPOTENCY §2 №3; RESET_AND_RECOVERY §3.4 | — |
| §3.9 RESET и recovery-сценарии | RESET_AND_RECOVERY §1–§5 | — |
| §3.10 изоляция runtime_instance_id; системные события без экземпляра | AUDIT_RECORD_MODEL §2 (None-семантика)/§5; IDEMPOTENCY §2 №7 | — |
| §3.11 публичный API Ledger | PUBLIC_API §3–§9 | — |
| §3.12 границы будущей интеграции с H.7.5 и H.7.6 | DOWNSTREAM §4–§5 | — |
| §4 инварианты (единственный писатель; VPM не пишет chain; публичные API; неизменность принятых стадий; None≠0; fail-closed; история не переписывается; повторы без дубликатов; без брокера) | ARCHITECTURE §5 (AL-1…AL-14); FAILURE §1 | — |
| §5 обязательные результаты (15 документов) | весь пакет; SHA256_MANIFEST.txt | — |
| §6 проверка перед сдачей | ARCHITECTURE_REVIEW_REPORT §1–§4 | — |
| §6 открытые вопросы владельца | OWNER_DECISION_MATRIX §3 | — |
| §7 строгие ограничения поставки | CHANGE_REPORT §1–§4 | — |
| §8 формат поставки (ZIP, repo-relative) | SHA256_MANIFEST.txt; README §3 | — |
| §9 критерий завершения | README §4; OWNER_DECISION_MATRIX §4 | — |

## 2. Вышестоящие контракты → документы пакета

| Вышестоящий источник [ФАКТ] | Документ(ы), где реализовано |
|---|---|
| DC-9 AuditRecord (H.6.2 `DATA_CONTRACTS.md` §11) | AUDIT_RECORD_MODEL §1–§9; DATA_CONTRACTS §2/§9 |
| N-10 Audit & Accounting Ledger (H.6.2 README §3/§4.6) | ARCHITECTURE §1; DOWNSTREAM §1/§3; IMPLEMENTATION_ROADMAP §1 |
| N-18 (v1 независимо; только журналы) | PUBLIC_API §2; IMPLEMENTATION_ROADMAP §1 |
| N-15/N-4 (родословная; decision_sha256) | AUDIT_RECORD_MODEL §5/§8 |
| N-14 (эпоха в ключах) | AUDIT_RECORD_MODEL §5 (stream_epoch_after) |
| N-20/N-21/N-22/N-23 (конвенции/журналы/config/det) | DATA_CONTRACTS §7 (N-22); IDEMPOTENCY §6; FAILURE AL-TF-12 |
| V-9=B / V-12=A [ПРИНЯТО] | AUDIT_RECORD_MODEL §2–§3; FAILURE §3 |
| PD-13 / PD-17 / PD-19 / PD-20 [RESOLVED] | RESET_AND_RECOVERY §3; IDEMPOTENCY §1.1; AUDIT_RECORD_MODEL §8; HASH_CHAIN §6 |
| Граница H.7.3→H.7.4 (DOWNSTREAM_INTEGRATION §3 H.7.3) | DOWNSTREAM §1/§6 |
| RECOVERY_CONSISTENCY gate C-1…C-10 (H7_3_4 протокол §2) | RESET_AND_RECOVERY §4 |
| RunSpec run identity [ФАКТ run_registry.py:109-127] | DATA_CONTRACTS §3 |
| ReaderJournal/SignalJournal/RiskJournal/PositionJournal формы и kinds [ФАКТ] | AUDIT_RECORD_MODEL §5/§7; HASH_CHAIN §6.2 |
| DecisionJournal.digest() [ФАКТ decision_journal.py:199-205] | HASH_CHAIN §6.2 (OD-10) |

## 3. Решения владельца → документы пакета

| Решение | Документ(ы), где реализовано |
|---|---|
| OD-1 (audit_sha256) | AUDIT_RECORD_MODEL §2; HASH_CHAIN §3; DATA_CONTRACTS §9 |
| OD-2 (genesis) | HASH_CHAIN §2 |
| OD-3 (record_sha256=None для LEDGER) | AUDIT_RECORD_MODEL §2/§7 |
| OD-4 (dedup key/no-op) | IDEMPOTENCY §1.1/§2 |
| OD-5 (audit_index 0-based) | AUDIT_RECORD_MODEL §2; DATA_CONTRACTS §9 |
| OD-6 (RunIdentity из публичных полей RunSpec) | DATA_CONTRACTS §3; PUBLIC_API §2/§5 |
| OD-7 (LEDGER_RECORD_KINDS) | AUDIT_RECORD_MODEL §6 |
| OD-8 (триггер сверок) | HASH_CHAIN §6; DOWNSTREAM §2 |
| OD-9 (MISMATCH → инцидент+отчёт) | HASH_CHAIN §6.3; OWNER_DECISION_MATRIX §1 |
| OD-10 (digest-only H.6) | HASH_CHAIN §6.2 (контракт результата; ВНЕШНИЙ источник — НЕ слой AUDIT_LAYERS); DOWNSTREAM §1 |
| OD-11 (checkpoint) | HASH_CHAIN §8; AUDIT_RECORD_MODEL §6 |
| OD-12 (имя пакета) | PUBLIC_API §1 |
| OD-13 (сводки v1 — вариант B) | DOWNSTREAM §3; PUBLIC_API §3 (audit_summary единственная сводка v1) |
| OD-14 (смена config при непустом журнале) | DATA_CONTRACTS §7 |
| OD-15 (идемпотентность LEDGER-операций) | AUDIT_RECORD_MODEL §6.1–§6.2; IDEMPOTENCY §1.2/§7; PUBLIC_API §3; OWNER_DECISION_MATRIX §1 |
| OD-16 (семантика source identity — PHASE 1.2 №1/№2) | AUDIT_RECORD_MODEL §3.3/§3.4/§10; HASH_CHAIN §1/§6.1; ARCHITECTURE §6; FAILURE AL-TF-12/AL-TF-21; OWNER_DECISION_MATRIX §1/§3 №4–№5 |

## 4. Проверка направления зависимостей и запретных зон

| Проверка | Результат | Документ |
|---|---|---|
| audit_ledger не импортирует decision_engine/H.5/H.3/candidate | зафиксировано; AST-гейт в ТЗ реализации | PUBLIC_API §5.2 |
| upstream никогда не импортирует audit_ledger | зафиксировано | PUBLIC_API §2 |
| Ledger не пишет в слой-журналы | зафиксировано (READ ONLY к слоям) | DOWNSTREAM §7; FAILURE AL-TF-16 |
| VPM не изменяется ради Ledger | зафиксировано | DOWNSTREAM §6/§7 |
| слои H.2/H.3/H.5/H.6/H.7.0/H.7.1/H.7.2.5/H.7.3.1 без изменений | зафиксировано | IMPLEMENTATION_ROADMAP §6; CHANGE_REPORT §3 |
| ноль кода/тестов в поставке фазы 1 | зафиксировано | CHANGE_REPORT §1 |

## 5. Корректировки PHASE 1.1 → документы пакета (двусторонняя трассировка)

| Замечание PHASE 1.1 | Исправление | Документ(ы) |
|---|---|---|
| №1 processing_timestamp/детерминизм hash chain | правило P-ID (рекурсивное исключение processing_timestamp; доказательный payload без потерь; разделение слой-проверка vs audit-identity) | AUDIT_RECORD_MODEL §2/§3/§4/§10; HASH_CHAIN §1/§3/§4/§6.1; DATA_CONTRACTS §2/§4/§9; ARCHITECTURE §6; FAILURE AL-TF-12/AL-TF-21; RESET_AND_RECOVERY §3.3/§3.4 №2; IDEMPOTENCY §6 |
| №2 OD-13: состав v1 публичного API | variant B зафиксирован во всех документах: v1 = audit_summary() только; position_accounting_summary — deferred | OWNER_DECISION_MATRIX §1/§3/§4; PUBLIC_API §3; DOWNSTREAM §3; ARCHITECTURE §1 п.5; IMPLEMENTATION_ROADMAP §1/§2; TRACEABILITY §3 |
| №3 H6 DecisionJournal и границы AUDIT_LAYERS | трёхсущностное разграничение; DIGEST_ONLY_SOURCES; контракт результата digest-only (source_id/scope/expected-actual/count/статус/структурное расхождение) | HASH_CHAIN §6.2; DOWNSTREAM §1/§6; AUDIT_RECORD_MODEL §7; DATA_CONTRACTS §5/§8/§9; ARCHITECTURE §4; PUBLIC_API §3/§4; RESET_AND_RECOVERY §2; FAILURE AL-TF-22; OWNER_DECISION_MATRIX §3 №5; TRACEABILITY §3 |
| №4 собственные LEDGER-записи и idempotency | разделение реестров (§1.1 слой-записи vs §1.2 LEDGER-операции); ledger_operation_id + op_scope; запрет (LEDGER, None) и фиктивного record_sha256; сценарии §7.1–§7.3 | IDEMPOTENCY §1/§2/§3/§4/§7; AUDIT_RECORD_MODEL §2/§6/§9; DATA_CONTRACTS §1/§8; ARCHITECTURE §5 AL-9/§8; PUBLIC_API §3; RESET_AND_RECOVERY §3.3/§3.4 №8; FAILURE AL-TF-03/10/17/20; OWNER_DECISION_MATRIX §1 OD-15; IMPLEMENTATION_ROADMAP §2/§4; TRACEABILITY §3 |
| Междокументная согласованность | сквозной поиск старых формулировок и синхронизация | все 15 .md; ARCHITECTURE_REVIEW_REPORT §6 (PHASE 1.1 CORRECTION VERIFICATION); README §2/§6; CHANGE_REPORT §2 |

## 6. Корректировки PHASE 1.2 → документы пакета (двусторонняя трассировка)

| Замечание PHASE 1.2 | Исправление | Документ(ы) |
|---|---|---|
| №1 processing_timestamp: неопределённость source identity / рекурсивное исключение как универсальный гарант | три понятия identity (source record identity / AuditRecord identity projection / evidence payload — §3.4); граница правила P-ID (исключение ключа из проекции ≠ identity-нейтральность меток, покрытых source identity); пример B разделён на B1/B2; примеры §10 переопределены на ПОЛНОСТЬЮ заданные валидные входы с независимо вычисленными SHA-256; OD-16 (вариант A — рекомендация) | AUDIT_RECORD_MODEL §2/§3.3/§3.4/§10; HASH_CHAIN §1/§6.1; DATA_CONTRACTS §2; ARCHITECTURE §6; FAILURE AL-TF-12/AL-TF-21; RESET_AND_RECOVERY §3.4 №2; IMPLEMENTATION_ROADMAP §2 группа A; OWNER_DECISION_MATRIX OD-16; TRACEABILITY §3 |
| №2 event_time: противоречие «V-9=B = event_time вне identity» против source identity | точная семантика: V-9=B — identity СОБЫТИЯ (родословная decision_sha256 [ФАКТ decision_model.py:488-490]); source identity Reader/Position ВКЛЮЧАЕТ event_time [ФАКТ кода, база 48a3da1] — H7.4 сохраняет/верифицирует, identity-нейтральность НЕ заявляется; в проекции AuditRecord event_time не исключается (identity-ЗНАЧИМО); изменение source identity — OD-16/вариант B | AUDIT_RECORD_MODEL §2 (строка event_time)/§3.3/§4 п.2; HASH_CHAIN §6.1; DATA_CONTRACTS §2/§9 (time_policy); ARCHITECTURE §6; OWNER_DECISION_MATRIX §2/§3 №4/OD-16; TRACEABILITY §3 |
| №3 LEDGER Сценарий 2: RECONCILED при различных digest'ах | вариант A владельца: сохранены оба digest, статус MISMATCH_DIGEST, kind ledger_digest_mismatch, op_id пересчитан (52a4fb21…0ad); согласованность статус/kind/op_scope проверена; иллюстративные входы vs вычисленные значения явно разделены; все прочие числовые примеры перепроверены пересчётом | IDEMPOTENCY §7 (Сценарии 1–3); IMPLEMENTATION_ROADMAP §2 группы B/C; CHANGE_REPORT §2 |
| №4 базлайны: 1af7d383 ошибочно описывался как текущий HEAD | единая двухбазлайнная формулировка во всех 15 документах и манифесте: 48a3da1 — текущий базлайн PHASE 1.2; 1af7d383 — предыдущий базлайн документации PHASE 1; источник-поведение инспектировано по коду базы 48a3da1 (дерево кода идентично 9659dec — проверено git diff 9659dec..48a3da1: только каталог H7_4) | все 15 .md (шапки «База»); AUDIT_RECORD_MODEL §5 (примечание таблицы); README §5; CHANGE_REPORT §1/§3; SHA256_MANIFEST.txt |
| Междокументная согласованность | сквозной поиск по ключевым шаблонам (processing_timestamp, event_time, record_sha256, audit_sha256, RECONCILED, MISMATCH_DIGEST, 1af7d383, 48a3da1 и др.) и синхронизация РОВНО во всех местах; перенумерация открытых вопросов (№4 переформулирован; №5–№9) с обновлением перекрёстных ссылок | все 15 .md; ARCHITECTURE_REVIEW_REPORT §7 (PHASE 1.2 CORRECTION VERIFICATION); README §1/§2/§6 |

## 7. Исправления PHASE 1.3 → документы пакета (двусторонняя трассировка)

| Исправление PHASE 1.3 | Содержание | Документ(ы) |
|---|---|---|
| №1 position_id числового примера — РОВНО по PD-1 | пересчитан из НЕИЗМЕНЁННЫХ identity-полей примера (7-полевая композиция [ФАКТ virtual_position/canonical.py position_id_from]): a1fbf9a5…725f; прежний якорь fe5b52fe…986 формуле не соответствовал (аннулирован); все производные хеши (transition_sha256, record_sha256(R), audit_sha256 A/B1/B2/C, genesis) пересчитаны; формула PD-1 не переопределялась | AUDIT_RECORD_MODEL §10; ARCHITECTURE_REVIEW_REPORT §8.1/§8.5; README §1/§6.3; CHANGE_REPORT §2; SHA256_MANIFEST.txt |
| №2 run_identity — ПОЛНЫЙ объект AL-1 | сокращённая форма (2 поля) заменена ПОЛНЫМ объектом из 13 полей (DATA_CONTRACTS §3), все значения заданы явно, без сокращений в хешируемых payload; run_identity_sha256 пересчитан: f77278cf…5453 (canonical_sha256 12 upstream-полей [ФАКТ run_registry.py identity_payload()/run_spec_sha256()]); genesis (OD-2) fd178e29…2ba и все audit_sha256 пересчитаны | AUDIT_RECORD_MODEL §10; DATA_CONTRACTS §3 (применение, шапка); ARCHITECTURE_REVIEW_REPORT §8.2/§8.5; README §1/§6.3; CHANGE_REPORT §2; SHA256_MANIFEST.txt |
| №1-с source записи журнала примера | source="VPM" вне закрытого словаря JOURNAL_SOURCES [ФАКТ virtual_position/dictionaries.py; append() fail-closed] → source="SIGNAL" [ФАКТ virtual_position/manager.py: OPENED-переходы]; выявлено обязательной проверкой числового сценария (задание PHASE 1.3 §6); record_sha256(R) и зависимые хеши пересчитаны | AUDIT_RECORD_MODEL §10; ARCHITECTURE_REVIEW_REPORT §8.3; CHANGE_REPORT §2; SHA256_MANIFEST.txt |
| №3 даты поставки | даты корректировки PHASE 1.3 = 2026-12-04 (фактическая дата подготовки поставки); исторические даты предыдущих поставок сохранены; даты-события примеров (2026-12-04T10:00:0xZ) — СОДЕРЖИМОЕ ДАННЫХ, не даты документов; дата коммита не подменялась | все 15 .md (шапки «Дата»); SHA256_MANIFEST.txt (дата корректировки добавлена); CHANGE_REPORT §2 |
| Междокументная согласованность | проверка задания PHASE 1.3 §7: PD-1/V-9=B/P-ID/LEDGER-ключ/H6/OD-13/базлайны — БЕЗ переопределений; результаты — ARCHITECTURE_REVIEW_REPORT §8.6 | все 15 .md; ARCHITECTURE_REVIEW_REPORT §8; CHANGE_REPORT §3 |
