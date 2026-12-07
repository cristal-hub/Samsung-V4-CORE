# SAMSUNG V4 — H7.4 / H7.5 PHASE 1
# INTEGRATION_ARCHITECTURE — целевая архитектура интеграции Audit Ledger (H7.4) и Virtual Execution Engine (H7.5)

**Дата:** 2026-12-07. ARCHITECTURE ONLY / DOCUMENTATION ONLY / NO CODE CHANGES.
**База:** `f706678fe7d006c592c0790d58ddb75ed81be4df` (main; = применение
поставок CORRECTION B/C владельцем; исполнимый код идентичен 546c326 —
CORRECTION C изменила ТОЛЬКО комментарий `ledger.py`, AST проверен; ссылки
на строки `ledger.py` актуализированы: строки ≥635 сдвинуты на +5).
**CORRECTION A:** уточнено glue-обязательство №2 (полнота) — семантика
доингеста reconcile (см. FAILURE_AND_RECOVERY_MATRIX, CORRECTION A.1).
**CORRECTION D:** семантика MISMATCH_COUNT в обязательстве №2 согласована с
ратифицированным комментарием `ledger.py:631-639` (условие без единственной
причины); границы ратифицированного EI-T1b (in-memory watermark) добавлены
в обязательство №2.
**Статус:** РАТИФИЦИРОВАНО владельцем (OWNER_RATIFICATION_RECORD.md);
реализация не начинается до отдельного ТЗ (EI-PRE-3).
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY.

---

## 1. Назначение и границы фазы

Настоящий пакет документов определяет, КАК именно слой EXECUTION (H7.5 Virtual
Execution) будет подключён к H7.4 Audit Ledger в будущем, и что для этого
потребуется согласовать. Фаза — архитектурная: **ни один Python-файл, ни один
тест, ни один принятый документ в пакете не изменяются**; вся поставка — новая
папка `SAMSUNG_V4_STAGE_H7_4_H7_5_INTEGRATION/`. Включение EXECUTION в
действующие словари H7.4, активация observe("EXECUTION"), создание работающего
адаптера и любое изменение публичных API — запрещены и вынесены в матрицу
решений владельца.

Главный принцип фазы: **НЕ МЕНЯТЬ РАБОЧУЮ СИСТЕМУ, ПОКА НЕ ДОКАЗАНО, КАК
ИМЕННО ЕЁ РАСШИРЯТЬ** (ТЗ §17). Сначала доказательства (настоящий пакет),
затем решение владельца, затем отдельное ТЗ на реализацию.

## 2. Компоненты и их текущее состояние ([ФАКТ] по базе 546c326)

| Компонент | Пакет | Роль в интеграции | Ключевые факты |
|---|---|---|---|
| H7.4 Audit Ledger | `audit_ledger/` | единственный писатель глобальной audit-chain; пассивный наблюдатель | `ledger.py:75-86` (AuditLedger — AL-1); observe/observe_many — `ledger.py:385-427`; дедуп `(layer, record_sha256)` — `ledger.py:456-461`; reconcile — `ledger.py:563-683`; audit_summary — `ledger.py:910-945` |
| H7.5 Virtual Execution | `virtual_execution/` | слой исполнения; источник будущих записей EXECUTION | ExecutionJournal — `journal.py:45-199`; движок — `engine.py` (единственный писатель журнала, append-before-state); composition root — `composition.py:372-439` |
| ExecutionJournal | `virtual_execution/journal.py` | будущий ЧЕТВЁРТЫЙ+1 источник Audit Ledger | per-record `record_sha256` — `journal.py:92-100`; `digest()/digest_for()` — `journal.py:144-154`; API-протокол — `journal.py:110-140` |
| glue-оркестрация владельца | ВНЕ пакетов (будущий код) | ЕДИНСТВЕННОЕ место встречи H7.4 и H7.5 | прецедент цикла — DOWNSTREAM_INTEGRATION §2 `…/SAMSUNG_V4_STAGE_H7_4/DOWNSTREAM_INTEGRATION.md:76-93` |
| H7.6 persistence | будущая стадия | вне настоящей фазы | DOWNSTREAM_INTEGRATION §5:96-174; PD-13 in-memory |

**Структурная изоляция — доказанная ([ФАКТ]):**
- H7.5 НЕ импортирует audit_ledger: импорт-белый список ED-19 —
  `virtual_execution/__init__.py:17-27` («НЕ импортируются: … audit_ledger/»).
- H7.4 НЕ импортирует H7.5: ядро Ledger импортирует только stdlib + validators
  H.2 — `audit_ledger/__init__.py:23-30`; журналы слоёв распознаются ПО
  публичному имени класса через закрытый реестр `REAL_JOURNAL_CLASS_NAMES` —
  `audit_ledger/reconcile.py:47-52` (без импорта классов слоёв).
- Следствие: интеграция возможна ТОЛЬКО через glue-слой владельца, без
  взаимных импортов. Это не предложение, а свойство принятой системы.

## 3. Целевая архитектура (РАТИФИЦИРОВАНО — реализация после отдельного ТЗ EI-PRE-3)

```text
                 ┌───────────────────────── glue владельца (единственный контакт) ─────────────────────────┐
                 │                                                                                          │
 H7.5: ExecutionCompositionRoot.run(batch, mode)  ──новые записи EJ──▶  glue: ledger.observe("EXECUTION",   │
   └─ engine: ExecutionEngine.append (единственный писатель EJ)           <verbatim new EJ records>)          │
   └─ EJ: all_records()/count()/digest() …          ──публичный API──▶   glue: ledger.reconcile(ej) (периодичность —   │
                                                                        владелец; OD-8-прецедент)            │
 H7.4: AuditLedger.observe → validate → recompute record_sha256 → dedup → AuditRecord → append chain          │
   └─ reconcile(EXECUTION-журнал) → доингест хвоста → count → digest → RECONCILED / MISMATCH_* / UNAVAILABLE   │
   └─ verify_chain / checkpoint / audit_summary — без изменений                                                │
```

Обязательства glue (наследуются дословно из DOWNSTREAM_INTEGRATION §2,
`…/SAMSUNG_V4_STAGE_H7_4/DOWNSTREAM_INTEGRATION.md:95-105`):
1. **T-1-порядок** доставки: записи EJ — в порядке их появления в журнале
   (`record_index`); порядок chain = порядок доставки. Анализ порядка —
   T1_ORDERING_ANALYSIS.md.
2. **Полнота:** каждая запись EJ доставляется РОВНО один раз фактически
   (повторы легальны — дедуп `ledger.py:456-461`; CORRECTION A: пропуск
   ДОСТАВКИ закрывается доингестом сверки — RECONCILED при суффикс-пропуске,
   MISMATCH_DIGEST перманентно при дыре в середине; MISMATCH_COUNT — при
   расхождении счётчиков ПОСЛЕ успешного доингеста, в частности при дефиците
   источника; условие причину однозначно НЕ определяет — CORRECTION D,
   семантика ратифицированного комментария `ledger.py:631-639`;
   `ledger.py:607-683`, FAILURE_AND_RECOVERY_MATRIX CORRECTION A.1).
   Восстановление после сбоя доставки glue: повторное чтение
   `ExecutionJournal.all_records()` и повторная доставка безопасны (дедуп +
   доингест `reconcile(ej)`); водяной знак glue — EI-T1b, РАТИФИЦИРОВАНО
   Вариант A (in-memory watermark + replay/bulk recovery): знак хранится В
   ПАМЯТИ glue и НЕ является долговременным хранилищем; восстановление после
   перезапуска всего процесса, файловое хранение и persistence — H7.6.
3. **processing_timestamp** — метка владельца (V-9=B), None допустим
   (`ledger.py:367-373`).
4. **Только verbatim:** observe принимает ТОЛЬКО элементы
   `ExecutionJournal.all_records()` — никаких GLUE-объектов, переупаковок,
   фильтрации (`ledger.py:437` — валидация требует форму all_records()).
5. **Эскалация инцидентов** владельцу; никакого «тихого продолжения».

## 4. Что НЕ меняется (инварианты интеграции)

| Инвариант | Основание [ФАКТ] |
|---|---|
| Ни одна формула identity/digest ни в H7.4, ни в H7.5 | identity.py:36-76; audit_ledger/model.py:60-83; journal.py:45-62 (AuditJournal) |
| Ни один закрытый словарь H7.4 (расширение — отдельное решение владельца, N-20) | dictionaries.py:10-13; DATA_CONTRACTS_H7_4 §8 «Расширение любого словаря — отдельное решение владельца» |
| Публичный API обоих пакетов | audit_ledger/__init__.py:152-220; virtual_execution/__init__.py:122-156 |
| Порядок и состав уже принятых слоёв (DECISION_STREAM/SIGNAL/RISK/POSITION) | dedup-ключ и композиции источников не затрагиваются новыми значениями (см. EXECUTION_LAYER_CONTRACT §4) |
| Запрет observe("LEDGER") и fail-closed EXECUTION в v1 | ledger.py:352-360 |
| Импорт-границы обоих направлений | virtual_execution/__init__.py:17-27; audit_ledger/__init__.py:23-30 |
| Ledger не читает приватные структуры H7.5; H7.5 не знает о Ledger | DOWNSTREAM_INTEGRATION §1:64-68 (PD-19); BOUNDARIES_AND_DEPENDENCIES §1.2 |

## 5. Потоки данных при интеграции (после ратификации)

### 5.1 Ингест записи
`ExecutionJournal.append` (`virtual_execution/journal.py:57-106`) создаёт
deep-frozen запись `{record_index, kind, source="EXECUTION",
runtime_instance_id, event_time, payload, record_sha256, processing_timestamp}`.
Glue доставляет её verbatim в `observe("EXECUTION", record)`. Ledger:
валидация per-layer (`model.py:431-468`) → пересчёт record_sha256 по
композиции источника (`model.py:471-501`) → дедуп → AuditRecord → append.
Эскиз пути верифицирован: состав полей записи EJ точно совпадает с
`SIX_FIELD_REQUIRED_FIELDS` (`model.py:388-391`) — доказательство в
IDENTITY_AND_DIGEST_COMPATIBILITY.md §3.

### 5.2 Сверка
`reconcile(ej)` (`ledger.py:563-683`): доингест хвоста через
`observe_many(layer, records)` → полнота (`count()` vs observed) → digest
(`R.expected_layer_digest` — `reconcile.py:84-91` — против публичного
`ej.digest()`). Для этого требуется закрытая атрибуция источника: имя класса
`ExecutionJournal` отсутствует в `REAL_JOURNAL_CLASS_NAMES`
(`reconcile.py:47-52`) — расширение реестра — ратифицированная строка матрицы
решений (EI-12 = A: добавить `ExecutionJournal` в закрытый реестр;
«Не простое включение одной строкой» — ТЗ §4).

### 5.3 RESET и recovery
RESET в FILL-режиме наблюдается как обычные записи слоя (DOWNSTREAM §4 п.4):
`order_cancelled` → `reset_cancelled` попадают в chain verbatim; RESET не
очищает ни EJ (`journal.py:48-50`), ни AuditJournal (`journal.py:27`
AuditJournal-заголовок «RESET журнал НЕ очищает»). Recovery EJ
(`engine.py:2853+`, `recovery_ack` — `engine.py:3021-3030`) доставляется как
audit-only запись; Ledger НЕ участвует в восстановлении H7.5 (собственный
replay — `engine.py:2853+`; Ledger восстанавливается только из собственного
журнала — `ledger.py:211-218`).

## 6. Согласованность пакета

Настоящий документ — входная точка. Детализация:
- контракт будущего слоя EXECUTION и таблица расширений — EXECUTION_LAYER_CONTRACT.md;
- 11 kind и anchors — EXECUTION_RECORD_MAPPING.md;
- identity/digest — IDENTITY_AND_DIGEST_COMPATIBILITY.md;
- порядок доставки — T1_ORDERING_ANALYSIS.md;
- сбои/дедуп — FAILURE_AND_RECOVERY_MATRIX.md;
- связь с GATE-9 — GATE9_TO_INTEGRATION_GAP.md;
- решения владельца — OWNER_DECISION_MATRIX.md;
- этапы реализации — IMPLEMENTATION_ROADMAP.md;
- итоговый аудит — INTEGRATION_AUDIT_REPORT.md.

Все ссылки на исходники в пакете даны по базе `546c326…`; при изменении базы
ссылки подлежат перепроверке до реализации.
