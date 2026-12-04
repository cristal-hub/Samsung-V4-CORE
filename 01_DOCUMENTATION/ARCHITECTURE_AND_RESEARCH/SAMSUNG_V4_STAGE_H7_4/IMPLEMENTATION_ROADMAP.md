# SAMSUNG V4 — STAGE H.7.4 (PHASE 1: ARCHITECTURE)
# IMPLEMENTATION_ROADMAP — ПЛАН РЕАЛИЗАЦИИ H.7.4 (BLUEPRINT ДЛЯ ТЗ РЕАЛИЗАЦИИ)

**Дата:** 2026-12-04. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**База:** `9659deccef9ae173b68a3744070da09b42f1443d`.
**Статус:** roadmap для БУДУЩЕГО ТЗ реализации H.7.4 (создаётся ТОЛЬКО
после ратификации владельцем OD-1…OD-14 — задание §9: «Не начинать
реализацию H.7.4 без отдельного согласования владельца»). Зеркало
структуры roadmap upstream [ФАКТ H6_2 IMPLEMENTATION_ROADMAP
«H.7.4 — Audit & Accounting Ledger»].

---

## 1. Назначение стадии (upstream [ФАКТ])

| Атрибут | Содержание |
|---|---|
| Назначение | единый append-only аудит DC-9; сверка digest'ов журналов всех слоёв; сводки учёта (минимальные — OD-13) |
| Входные контракты | записи layer-журналов (ReaderJournal/SignalJournal/RiskJournal/PositionJournal [ФАКТ]) + digest API; RunIdentity (публичные поля RunSpec [ФАКТ run_registry.py:109-127]) |
| Выходные контракты | DC-9 AuditRecord; AuditJournal; ReconciliationReport; ChainVerificationReport; сводные summary |
| Новые модули | пакет `audit_ledger/`: ledger.py, journal.py, model.py, dictionaries.py, reconcile.py, errors.py, tests/ (upstream предложение [ФАКТ] расширено на journal/model/dictionaries по прецеденту virtual_position/) |
| Зависимости | H.2 validators (canonical_sha256, immutability); layer-журналы через структурный протокол (PUBLIC_API §4); decision_stream-классы НЕ требуются в v1 (N-18 [ФАКТ]) |
| Предварительные решения владельца | V-9=B, V-12=A [ПРИНЯТЫ H.6.2.1 — ФАКТ]; OD-1…OD-14 — ратификация ТРЕБУЕТСЯ до старта |

## 2. Группы тестов будущей реализации (расширение upstream-матрицы [ФАКТ])

| Группа | Сценарии (blueprint) | Источник требований |
|---|---|---|
| A — chain (tamper-evident) | genesis-детерминизм; сцепка prev/audit; verify_chain VERIFIED/BROKEN по каждой причине CHAIN_VIOLATION_REASONS; append O(1); вилка chain невозможна | HASH_CHAIN §2–§5 |
| B — сверка digest | RECONCILED по каждому слою; искусственное расхождение → MISMATCH_DIGEST + инцидент-запись (без «тихого исправления»); digest_for(rid) по каждому rid; SOURCE_UNAVAILABLE | HASH_CHAIN §6 |
| C — полнота | каждый доставленный элемент отражён; MISMATCH_COUNT при пропуске; дедуп: повтор → no-op (без дубликата) | IDEMPOTENCY §2–§3; upstream группа C [ФАКТ] |
| D — RESET/приостановка/сервисные события | RESET-записи всех слоёв в chain; chain непрерывна сквозь RESET; реестр дедупа переживает RESET; suspension/delivery_failure/evaluation-error verbatim | RESET_AND_RECOVERY §1–§2 |
| E — независимость v1 | Ledger работает на журналах DECISION_STREAM+SIGNAL до приёмки иных слоёв (N-18 [ФАКТ]); layer=EXECUTION → fail-closed | upstream группа E [ФАКТ]; DOWNSTREAM §4 |
| F — recovery | recover() из собственного журнала: статусы UNRECOVERED/RECOVERED_EMPTY/RECOVERED; матрица повреждений §3.4 (дыра/правка/разрыв/чужой run_identity/обрыв); повторный recover — no-op | RESET_AND_RECOVERY §3 |
| G — boundaries/AST | запрет импортов decision_engine/H.5/сети/I/O/времени в identity; запрет записи в слой-журналы; закрытые словари (unknown → fail-closed); None-семантика | PUBLIC_API §5; прецедент групп G виртуальной позиции [ФАКТ] |
| H — determinism/N-23 | повторный прогон одного потока записей → chain бит-в-бит; ledger_summary детерминирован | IDEMPOTENCY §5–§6 |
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

1. dictionaries.py + model.py (AuditRecord/RunIdentity/отчёты) —
   после ратификации OD-1/OD-3/OD-5;
2. journal.py (AuditJournal — зеркало PositionJournal) ;
3. ledger.py (observe/dedup/chain — OD-2/OD-4);
4. reconcile.py (HASH_CHAIN §6 — OD-8/OD-9/OD-10);
5. errors.py + __init__.py экспорты;
6. группы тестов A→B→C→D→E→F→G→H→I (каждая — отдельно прогоняемая;
   repo-wide pytest известен конфликтами сбора — прецедент H.7.3.1).

## 5. Риски стадии

| Риск | Митигирование |
|---|---|
| R-25 объём chain [ФАКТ] | append O(1); полные проходы только явные; экспорт — H.7.6 |
| недисциплина glue (пропуски/перестановки доставки) | reconcile-сверка (полнота/digest); инциденты |
| эволюция layer-журналов (новые kinds) | закрытые per-kind таблицы; расширение — решение владельца (N-20); unknown → fail-closed |
| зависимость от ратификации OD-1…OD-14 | реализация блокирована до приёмки (задание §9) |

## 6. Защищённые компоненты

`candidate/` (Stage A), H.2, H.3, H.5, H.6, H.7.0, H.7.1, H.7.2
(вкл. H.7.2.5), H.7.3 (вкл. H.7.3.1) — ЗАЩИЩЕНЫ: ноль изменений кода,
тестов, API, хешей, конфигураций (прецедент COMPATIBILITY_AND_PROTECTED_FILES
H.7.3.4.2 [ФАКТ]). Реализация H.7.4 — ТОЛЬКО новый пакет `audit_ledger/`
+ тесты пакета.
