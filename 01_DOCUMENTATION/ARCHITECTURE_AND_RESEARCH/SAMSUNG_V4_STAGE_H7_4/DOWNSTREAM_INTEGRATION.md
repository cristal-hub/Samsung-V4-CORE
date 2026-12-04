# SAMSUNG V4 — STAGE H.7.4 (PHASE 1: ARCHITECTURE)
# DOWNSTREAM_INTEGRATION — ИНТЕГРАЦИЯ И ГРАНИЦЫ С H.7.5 / H.7.6

**Дата:** 2026-12-04. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**База:** `9659deccef9ae173b68a3744070da09b42f1443d`.
**Статус:** фиксирует границы Ledger'а с glue-оркестрацией владельца,
принятыми слоями (H.7.0/H.7.1/H.7.2.5/H.7.3.1), будущими H.7.5
(Virtual Execution Engine, DC-8 [ФАКТ]) и H.7.6 (персистентность/
экспорт, PD-13 [ФАКТ]). Наследует требования H.7.3 к Ledger'у
[ФАКТ DOWNSTREAM_INTEGRATION §3 H.7.3]. N-10 [ФАКТ]: Ledger ничего
не вычисляет торгово, ничего не пишет в другие слои, не является
источником решений.

---

## 1. Верхняя граница: принятые слои (Ledger читает ТОЛЬКО публичные API)

| Слой | Что Ledger потребляет | Публичный API [ФАКТ] | Чего Ledger НЕ делает со слоем |
|---|---|---|---|
| H.7.0 Reader | записи ReaderJournal (DC-1…DC-4 + audit-only kinds) | all_records()/count()/count_for()/digest()/digest_for() [ФАКТ journal.py:150-172] | не вызывает consume()/replay(); не влияет на floor/dedup реестры |
| H.7.1 Interpreter | записи SignalJournal (DC-5 в payload signal-записей) | все_records()/digest()/digest_for() [ФАКТ journal.py:156-165] | не вызывает interpret()/on_reset() |
| H.7.2.5 Risk Gate | записи RiskJournal (DC-6 в payload verdict-записей) | all_records()/digest()/digest_for() [ФАКТ journal.py:176-185] | не вызывает check()/apply_reset(); не читает RiskProfile |
| H.7.3.1 VPM | записи PositionJournal (DC-7 transitions, advance_confirmation, диагностики, recovery-факты) | all_records()/journal_for()/count()/count_for()/digest()/digest_for()/verify_record()/verify_digest() [ФАКТ journal.py:67-199] | не вызывает advance/apply/on_reset/recover; не читает приватные структуры (_InstanceState — S-12 [ФАКТ]); не «чинит» VPM при расхождении digest (инцидент — владельцу) |
| H.6 Decision Engine | digest-only сверка DecisionJournal [ФАКТ decision_journal.py:199-205] | digest() | не ингестирует записи (нет per-record record_sha256 [ФАКТ]); не вызывает decide() |

Ledger НЕ верифицирует самосвязанность слоя глубже пересчёта
record_sha256 доставленной записи (AUDIT_RECORD_MODEL §4 п.2) —
внутрислойная целостность (transition_sha256-родословная, verify_record)
— зона слоя; Ledger потребляет её РЕЗУЛЬТАТЫ verbatim (PD-19: слои —
владельцы собственных хешей).

## 2. Граница с glue-оркестрацией владельца

Ledger включается в канонический цикл glue КАК ПАССИВНЫЙ наблюдатель
(дополнение шагов 1–10 INTEGRATION_DOCKING_CONTRACT §1 [ФАКТ] — без
изменения самих шагов):

```text
for item in reader_stream:
    if isinstance(item, DecisionEvent):
        signal = interpreter.interpret(item)          # шаг 1–2
        vpm.advance(...)                              # шаг 3 (БЕЗ изменений)
        ...  # шаги 4–10 — БЕЗ изменений
    # Ledger-наблюдение (добавка glue, НЕ шаг VPM-протокола):
    ledger.observe("DECISION_STREAM", <новые записи ReaderJournal>)
    ledger.observe("SIGNAL", <новые записи SignalJournal>)
    ledger.observe("RISK", <новые записи RiskJournal>)
    ledger.observe("POSITION", <новые записи PositionJournal>)
elif isinstance(item, ResetNotice):
    ...                                               # без изменений
    ledger.observe(...)                               # RESET-записи слоёв
# периодически/по требованию (владелец):
report = ledger.reconcile(reader.journal)             # N-10/DC-9 [ФАКТ]
...
```

Обязательства glue:
1. T-1-порядок доставки записей в observe (записи слоя — в порядке их
   появления в layer-журнале; порядок chain = порядок доставки).
2. Полность: каждая слой-запись доставляется Ledger'у РОВНО один раз
   фактически (повторы легальны — дедуп); пропуск элемента выявляет
   reconcile (MISMATCH_COUNT/DIGEST).
3. processing_timestamp — метка владельца (V-9=B), None допустим.
4. НЕ подменять слой-записи производными объектами: observe принимает
   ТОЛЬКО verbatim all_records()-элементы.
5. Инциденты (MISMATCH_*/BROKEN/UNRECOVERED) — эскалация владельцу
   (NQ-7-зеркало); НЕ «тихое продолжение».

Ledger НЕ является вызывающим контуром: не вызывает VPM/RiskGate/
Interpreter/Reader ни одним методом, кроме документированных
JournalDigestSource-методов чтения (PUBLIC_API §4).

## 3. Сводки учёта (N-10 [ФАКТ: «сводки учёта результатов ТОЛЬКО по
уже записанным событиям»])

v1 scope: Ledger предоставляет производные READ-ONLY сводки ИСКЛЮЧИТЕЛЬНО
по записям собственной chain (никаких внешних источников):

* `audit_summary()` — счётчики по (layer, record_kind), по
  runtime_instance_id, по stream_epoch (детерминированно);
* `position_accounting_summary(rid)` — агрегаты по payload
  transition-записей слоя POSITION (число OPENED/CLOSED/RESET_CLEARING,
  Σ realized_pnl_delta закрытий, Σ fees_amount) — ТОЛЬКО пересчёт
  уже записанных фактов, БЕЗ торговых вычислений «для прибыли»
  (N-10 [ФАКТ]); отсутствующие значения → None/пусто с причиной,
  никакой подмены нулём.

Расширение состава сводок — решение владельца ([ПРЕДЛОЖЕНИЕ OD-13]).
Сводки НЕ являются новым источником истины: истина — chain; расхождение
сводки с chain невозможно по построению (одна последовательность).

## 4. Шов: Virtual Execution Engine (H.7.5, FILL-режим)

1. Слой EXECUTION зарезервирован в AUDIT_LAYERS [ФАКТ DC-9]; в v1
   observe("EXECUTION", …) → AuditInputError (fail-closed; слой не
   принят владельцем).
2. При приёмке H.7.5: слой-журнал H.7.5 (VirtualOrder/VirtualFill,
   DC-8 [ФАКТ]) становится ЧЕТВЁРТЫМ+1 источником — при условии, что
   его записи несут per-record identity-хеш (record_sha256) и
   digest()/digest_for() [требование к ТЗ H.7.5 — прецедент принятых
   журналов]; иначе — digest-only сверка (OD-10-прецедент).
3. DC-8-якоря (order_sha256/fill_sha256 [ФАКТ]) добавляются в
   per-kind таблицу извлечения (расширение закрытой таблицы —
   решение владельца в ТЗ H.7.5).
4. RESET в FILL-режиме: отмена незавершённых ордеров служебной
   записью [ФАКТ DC-8] — наблюдается Ledger'ом как обычная запись
   слоя EXECUTION.
5. Ledger НЕ зависит от H.7.5 структурно: активация слоя = расширение
   enabled_layers конфигурации владельцем (ничего в ядре Ledger не
   меняется).

## 5. Шов: персистентность/экспорт (H.7.6)

* PD-13 [ФАКТ]: v1 — in-memory + append-only журналы + детерминированный
  replay; экспорт файлов — H.7.6 (AUDIT_AND_EVENT_MODEL §7 [ФАКТ];
  не в v1).
* Требования к будущим адаптерам H.7.6: (а) экспорт/восстановление
  ТОЛЬКО через публичные API (audit_records()/journal/audit_digest()/
  recover()); (б) write-once файлы с content_sha256 (прецеденты
  [ФАКТ persistence.py; run_registry.py]); (в) восстановимость
  бит-в-бит: chain + genesis + run_identity достаточны для полной
  верификации восстановленной chain; (г) checkpoint-записи
  (HASH_CHAIN §8) — внешние якоря для верификации без полного replay.
* Ledger v1 НЕ выполняет I/O (N-20; AST-гейт).

## 6. Совместимость с принятыми стадиями (проверка границ)

| Стадия | Контактная точка | Совместимость |
|---|---|---|
| H.2 | validators.canonical/immutability | использование по [ФАКТ] публичному API; без изменений |
| H.3 | run identity (RunSpec поля) | только публичные поля через glue (OD-6); без изменений H.3 |
| H.5 | dispatch порядок (T-1) | Ledger не импортирует H.5; порядок обеспечивает glue |
| H.6 | DecisionJournal.digest() [ФАКТ] | digest-only сверка (OD-10); без изменений H.6 |
| H.7.0 | ReaderJournal записи/digest | read-only; без изменений |
| H.7.1 | SignalJournal записи/digest | read-only; без изменений |
| H.7.2.5 | RiskJournal записи/digest | read-only; без изменений |
| H.7.3.1 | PositionJournal записи/digest; DC-9 граница [ФАКТ] | read-only; VPM не изменяется РАДИ Ledger (инвариант задания §4); VPM не знает о Ledger [ФАКТ DOWNSTREAM_INTEGRATION §3.3 H.7.3] |

## 7. Запреты стыковки

Не мутировать слой-журналы и их записи; не фильтровать/переупаковывать
payload; не заменять отсутствующие якоря нулями/фиктивными значениями;
не допускать второго писателя chain; не вызывать слой-операции,
меняющие состояние; не читать приватные поля принятых пакетов; не
маскировать инциденты; не встраивать H.7.4-семантику в H.7.3
(изменения H.7.3 ради Ledger запрещены — инвариант задания §4).
