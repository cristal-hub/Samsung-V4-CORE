# SAMSUNG V4 — STAGE H.7.4 (PHASE 1.3: NUMERICAL EXAMPLES & DOCUMENT CONSISTENCY CORRECTION)
# IMPLEMENTATION_ROADMAP — ПЛАН РЕАЛИЗАЦИИ H.7.4 (BLUEPRINT ДЛЯ ТЗ РЕАЛИЗАЦИИ)

**Дата:** 2026-12-05. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**PHASE 1.2:** план согласован с корректировками PHASE 1.2 —
№1/№2 (группа A: тест-набор примеров P-ID переопределён — A/B1
метки вне источник-identity, B2 метка внутри source identity,
C изменение identity-поля; убрать некорректную формулировку «все
уровни вложенности → одинаковый audit_sha256»), prerequisite —
OD-1…OD-16. Корректировки PHASE 1.1 (№1–№4) сохранены.
**PHASE 1.3:** группа A — тест-набор примеров §10 остаётся
ОБЯЗАТЕЛЬНЫМ; примеры пересчитаны (position_id — РОВНО по PD-1;
run_identity — ПОЛНЫЙ объект AL-1; source=SIGNAL); ожидаемые
значения тест-набора берутся из §10 в редакции PHASE 1.3.
Корректировки PHASE 1.1/1.2 сохранены.
**База:** текущий базлайн репозитория PHASE 1.3 —
`a470c5f09a501c7378cb253370fc7b9cc3a9390f` (main; = пакет PHASE 1.2
интегрирован владельцем). ПРЕДЫДУЩИЙ базлайн документации H7.4
PHASE 1.2 — `48a3da1eed4f80b19c947af133b391de6f53b076` (НЕ текущий
HEAD). ПРЕДЫДУЩИЙ базлайн документации H7.4 PHASE 1 —
`1af7d383c5fd1c0409d4e93ef463a38ee505ef94` (НЕ текущий HEAD).
Дерево КОДА идентично `9659dec…` — diff 9659dec..a470c5f0 содержит
ТОЛЬКО каталог SAMSUNG_V4_STAGE_H7_4/ (проверено git diff).
**Статус:** roadmap для БУДУЩЕГО ТЗ реализации H.7.4 (создаётся ТОЛЬКО
после ратификации владельцем OD-1…OD-16 — задание §9: «Не начинать
реализацию H.7.4 без отдельного согласования владельца»). Зеркало
структуры roadmap upstream [ФАКТ H6_2 IMPLEMENTATION_ROADMAP
«H.7.4 — Audit & Accounting Ledger»].

---

## 1. Назначение стадии (upstream [ФАКТ])

| Атрибут | Содержание |
|---|---|
| Назначение | единый append-only аудит DC-9; сверка digest'ов журналов всех слоёв (+ digest-only внешний источник H.6 — OD-10); сводки учёта (v1 — РОВНО audit_summary(), OD-13=B; accounting — deferred, OWNER_DECISION_MATRIX §3 №6) |
| Входные контракты | записи layer-журналов (ReaderJournal/SignalJournal/RiskJournal/PositionJournal [ФАКТ]) + digest API; RunIdentity (публичные поля RunSpec [ФАКТ run_registry.py:109-127]) |
| Выходные контракты | DC-9 AuditRecord; AuditJournal; ReconciliationReport (вкл. digest-only вариант с source_id); ChainVerificationReport; audit_summary() (единственная сводка v1 — OD-13=B) |
| Новые модули | пакет `audit_ledger/`: ledger.py, journal.py, model.py, dictionaries.py, reconcile.py, errors.py, tests/ (upstream предложение [ФАКТ] расширено на journal/model/dictionaries по прецеденту virtual_position/) |
| Зависимости | H.2 validators (canonical_sha256, immutability); layer-журналы через структурный протокол (PUBLIC_API §4); decision_stream-классы НЕ требуются в v1 (N-18 [ФАКТ]) |
| Предварительные решения владельца | V-9=B, V-12=A [ПРИНЯТЫ H.6.2.1 — ФАКТ]; OD-1…OD-16 — ратификация ТРЕБУЕТСЯ до старта (OD-13=B — направление задано корректировкой PHASE 1.1 №2; P-ID — закреплён корректировкой №1 с границей PHASE 1.2 №1; OD-16 — рекомендация варианта A) |

## 2. Группы тестов будущей реализации (расширение upstream-матрицы [ФАКТ])

| Группа | Сценарии (blueprint) | Источник требований |
|---|---|---|
| A — chain (tamper-evident) | genesis-детерминизм; сцепка prev/audit; verify_chain VERIFIED/BROKEN по каждой причине CHAIN_VIOLATION_REASONS; append O(1); вилка chain невозможна; P-ID (примеры AUDIT_RECORD_MODEL §10 — ОБЯЗАТЕЛЬНЫЙ тест-набор, переопределён PHASE 1.2 №1): A — разные processing_timestamp уровня Ledger → одинаковый audit_sha256; B1 — метки вне источник-identity (уровень Ledger + уровень записи журнала слоя) → одинаковый audit_sha256/chain; B2 — метка ВНУТРИ source identity (уровень перехода POSITION) → иной source record_sha256 → иной audit_sha256 (H7.4 сохраняет различие); C — изменение настоящего identity-поля (event_id) → иные слой-хеш/audit_sha256 + PREV_LINK_MISMATCH при подмене | HASH_CHAIN §2–§5; AUDIT_RECORD_MODEL §3/§3.4/§10 |
| B — сверка digest | RECONCILED по каждому слою (пересчёт ожидаемого digest РОВНО по контрактным композициям HASH_CHAIN §6.1); искусственное расхождение → MISMATCH_DIGEST + инцидент-запись (без «тихого исправления»; согласованность статус/digest — Сценарий 2 IDEMPOTENCY §7, исправлен PHASE 1.2 №3); digest_for(rid) по каждому rid; SOURCE_UNAVAILABLE; digest-only H.6: ВНЕШНИЙ источник, layer=None/source_id, source_count из count()/count_for() [ФАКТ], без выдуманных значений | HASH_CHAIN §6 |
| C — полнота и идемпотентность | каждый доставленный элемент отражён; MISMATCH_COUNT при пропуске; дедуп слой-записей: повтор → no-op (без дубликата); РЕЕСТР LEDGER-операций: две разные операции → две записи; РОВНО идентичный повтор (в т.ч. после restart/recover) → no-op с возвратом существующей записи; сценарии IDEMPOTENCY §7.1–§7.3 (Сценарий 2 в редакции PHASE 1.2 №3: MISMATCH_DIGEST/ledger_digest_mismatch) — ОБЯЗАТЕЛЬНЫЙ тест-набор | IDEMPOTENCY §1–§3, §7 |
| D — RESET/приостановка/сервисные события | RESET-записи всех слоёв в chain; chain непрерывна сквозь RESET; реестр дедупа переживает RESET; suspension/delivery_failure/evaluation-error verbatim | RESET_AND_RECOVERY §1–§2 |
| E — независимость v1 | Ledger работает на журналах DECISION_STREAM+SIGNAL до приёмки иных слоёв (N-18 [ФАКТ]); layer=EXECUTION → fail-closed | upstream группа E [ФАКТ]; DOWNSTREAM §4 |
| F — recovery | recover() из собственного журнала: статусы UNRECOVERED/RECOVERED_EMPTY/RECOVERED; матрица повреждений §3.4 (дыра/правка/разрыв/чужой run_identity/обрыв); повторный recover — no-op | RESET_AND_RECOVERY §3 |
| G — boundaries/AST | запрет импортов decision_engine/H.5/сети/I/O/времени в identity; запрет записи в слой-журналы; observe("LEDGER",…) → AuditInputError; закрытые словари (unknown → fail-closed); None-семантика; record_sha256=None для LEDGER без подстановок | PUBLIC_API §5; AUDIT_RECORD_MODEL §9; IDEMPOTENCY §2 №7 |
| H — determinism/N-23 | повторный прогон одного потока записей → chain бит-в-бит; audit_summary детерминирован; пересчёт хешей при recover() идентичен созданию (P-ID — единое правило) | IDEMPOTENCY §5–§6; AUDIT_RECORD_MODEL §3 |
| I — публичный API | контракты §3 PUBLIC_API: сигнатуры, ошибки (AuditError-иерархия), frozen-объекты, UNRECOVERED-гейты | PUBLIC_API §3/§7 |

## 3. Критерии приёмки (upstream [ФАКТ] + конкретизация)

1. аудит полон и воспроизводим (группы C/H);
2. повторный прогон → тот же digest (N-23);
3. ни одна запись не изменяется (группа A; append-only проверяется
   API-поверхностью);
4. расхождение digest — инцидент, не молчаливая поправка (группа B);
5. интеграция НЕ требует изменений H.2/H.3/H.5/H.6/H.7.0/H.7.1/
   H.7.2.5/H.7.3.1 (границы — DOWNSTREAM §6);
6. RECOVERY: все статусы и fail-closed сценарии (группа F);
7. AST-гейты (группа G) — ноль запрещённых импортов/операций.

## 4. Порядок реализации (предлагаемый; для ТЗ реализации)

1. dictionaries.py + model.py (AuditRecord/RunIdentity/отчёты;
   словари вкл. DIGEST_ONLY_SOURCES/LEDGER_OP_MARKER; P-ID —
   единая функция проекции) — после ратификации OD-1/OD-3/OD-5;
2. journal.py (AuditJournal — зеркало PositionJournal; record_sha256
   с P-ID по payload-компоненту);
3. ledger.py (observe/dedup §1.1/реестр LEDGER-операций §1.2 —
   OD-2/OD-4/OD-15);
4. reconcile.py (HASH_CHAIN §6 — OD-8/OD-9/OD-10; контрактные
   композиции digest() источников §6.1);
5. errors.py + __init__.py экспорты;
6. группы тестов A→B→C→D→E→F→G→H→I (каждая — отдельно прогоняемая;
   repo-wide pytest известен конфликтами сбора — прецедент H.7.3.1).

## 5. Риски стадии

| Риск | Митигирование |
|---|---|
| R-25 объём chain [ФАКТ] | append O(1); полные проходы только явные; экспорт — H.7.6 |
| недисциплина glue (пропуски/перестановки доставки) | reconcile-сверка (полнота/digest); инциденты |
| эволюция layer-журналов (новые kinds) | закрытые per-kind таблицы; расширение — решение владельца (N-20); unknown → fail-closed |
| зависимость от ратификации OD-1…OD-16 | реализация блокирована до приёмки (задание §9) |

## 6. Защищённые компоненты

`candidate/` (Stage A), H.2, H.3, H.5, H.6, H.7.0, H.7.1, H.7.2
(вкл. H.7.2.5), H.7.3 (вкл. H.7.3.1) — ЗАЩИЩЕНЫ: ноль изменений кода,
тестов, API, хешей, конфигураций (прецедент COMPATIBILITY_AND_PROTECTED_FILES
H.7.3.4.2 [ФАКТ]). Реализация H.7.4 — ТОЛЬКО новый пакет `audit_ledger/`
+ тесты пакета.
