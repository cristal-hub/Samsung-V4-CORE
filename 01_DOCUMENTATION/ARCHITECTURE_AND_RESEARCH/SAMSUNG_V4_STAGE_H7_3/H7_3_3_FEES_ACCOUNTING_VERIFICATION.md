# SAMSUNG V4 — STAGE H.7.3.3
# H7_3_3_FEES_ACCOUNTING_VERIFICATION — ПРОВЕРКА МОДЕЛИ КОМИССИЙ (CORRECTION-3)

**Дата:** 2026-12-02 (стадия H.7.3.3 — Targeted Critical Corrections &
Protocol Consistency Verification; DOCUMENTATION ONLY).
**База:** `b90e2f79d41c9dc7e6d95ddc282854a5f90b43c8` (H.7.3.2).
**Назначение:** математическая проверка разделения трёх понятий
(accrued_entry_fee / fees_paid_total / exit_fee_amount), инвариантов
статусов, поведения при RESET_CLEARING и восстановимости после
recover(). Все значения вычислены кодом (scripts/h733_fees_examples.py
у исполнителя; assertions пройдены; в поставку не входит — не документ
стадии). Полная модель — ACCOUNTING_AND_PNL_MODEL.md §2 (редакция
H.7.3.3).

---

## 1. Модель v1.3 (сводка правил)

| Переход | fees_amount (перехода) | accrued_entry_fee | fees_paid_total | realized_pnl_delta |
|---|---|---|---|---|
| OPENED | entry_fee_amount (РОВНО ОДИН раз) | := entry_fee_amount | + entry_fee_amount (= entry) | None |
| CLOSED | exit_fee_amount (конкретного перехода) | − accrued (погашение) → 0 | + exit_fee_amount (== entry + exit; СОХРАНЯЕТ ОБЕ) | gross − accrued − exit == gross − fees_paid_total |
| RESET_CLEARING | None (фиктивной exit fee НЕТ) | БЕЗ ИЗМЕНЕНИЙ (неразрешённый остаток, pre-reset снимок) | БЕЗ ИЗМЕНЕНИЙ (историческая сумма; без повторного начисления и без двойного списания) | None |
| recover() | — | из журнала | из журнала (сумма fees_amount journaled OPENED/CLOSED) — бит-в-бит | из журнала |

Инварианты статусов:

1. `OPEN ⇒ accrued_entry_fee == fees_paid_total == entry_fee_amount`.
2. `CLOSED ⇒ accrued_entry_fee == 0 И fees_paid_total ==
   entry_fee_amount + exit_fee_amount И realized_pnl_delta ==
   gross − fees_paid_total`.
3. `CLEARED ⇒ accrued_entry_fee == fees_paid_total ==
   entry_fee_amount` (сохранены; нереализованы; pnl_unresolved=True).
4. `fees_paid_total` монотонно не убывает (никогда не уменьшается).
5. Нулевая комиссия легальна (ЯВНЫЙ 0 в политике); отсутствие
   обязательного поля ≠ 0 → PositionConfigError (fail-closed).
6. Повторные OPENED/CLOSED/RESET не начисляют комиссию повторно
   (state-registry / терминальность / diag dedup — PD-17).

## 2. Числовые примеры A–E (проверяемые)

### Сценарий A — LONG с прибылью (qty=10; entry=100; exit=110; fees 2/3)

| Checkpoint | accrued_entry_fee | fees_paid_total | realized | period_pnl Δ | streak |
|---|---|---|---|---|---|
| до открытия | — (вхождения нет) | — (вхождения нет) | — | 0 | — |
| после OPENED | **2** | **2** (0→2) | None | 0 | без изменений |
| после CLOSED | **0** (погашено) | **5** (2+3; сохраняет обе) | **+95** = gross − fees_paid_total = 100−5 | **+95** | WIN → 0 |
| после recover() | 0 | **5** (бит-в-бит из журнала) | +95 | +95 | WIN → 0 |

### Сценарий B — LONG с убытком (100→95; fees 2/3)

| Checkpoint | accrued | fees_paid_total | realized | period_pnl Δ | streak |
|---|---|---|---|---|---|
| после OPENED | 2 | 2 | None | 0 | — |
| после CLOSED | 0 | **5** | **−55** = −50−5 | **−55** | LOSS → +1 |
| после recover() | 0 | **5** | −55 | −55 | LOSS → +1 |

### Сценарий C — SHORT с прибылью (100→90; fees 2/3)

| Checkpoint | accrued | fees_paid_total | realized | period_pnl Δ | streak |
|---|---|---|---|---|---|
| после OPENED | 2 | 2 | None | 0 | — |
| после CLOSED | 0 | **5** | **+95** = +100−5 | **+95** | WIN → 0 |
| после recover() | 0 | **5** | +95 | +95 | WIN → 0 |

### Сценарий D — нулевые комиссии (100→110; fees 0/0)

| Checkpoint | accrued | fees_paid_total | realized | period_pnl Δ | streak |
|---|---|---|---|---|---|
| после OPENED | **0** (явный 0 легален) | **0** | None | 0 | — |
| после CLOSED | 0 | **0** | **+100** | **+100** | WIN → 0 |
| после recover() | 0 | **0** | +100 | +100 | WIN → 0 |

### Сценарий E — RESET при открытой позиции (LONG 10 @100; accrued 2)

| Checkpoint | accrued | fees_paid_total | realized | period_pnl Δ | streak |
|---|---|---|---|---|---|
| после OPENED | 2 | 2 | None | 0 | — |
| **после RESET_CLEARING** | **2 — СОХРАНЕН** (неразрешённый остаток в pre-reset снимке; НЕ обнуляется и НЕ реализуется) | **2 — СОХРАНЕН** (историческая сумма; entry fee УЖЕ учтена при OPENED; без повторного начисления и без двойного списания) | **None** (PnL не выдумывается) | **0** | unchanged |
| статус | CLEARED (терминальный; pnl_unresolved=True; дальнейших движений комиссий НЕТ) | CLEARED | — | — | — |
| после recover() | 2 (из журнала) | **2** (бит-в-бит из журнала) | None | 0 | unchanged |

Ответ на обязательный вопрос ТЗ (учёт accrued_entry_fee в
историческом агрегате после RESET): fees_paid_total УЖЕ включает
entry fee с момента OPENED; RESET_CLEARING ничего не добавляет и не
удаляет; accrued_entry_fee остаётся в снимке как неразрешённый
остаток (никогда не реализуется в period_pnl — PD-11); двойного
списания нет, т.к. fees_paid_total — СЧЁТЧИК исторических
начислений, а не производная от accrued.

## 3. Контроль double-counting / double-charge (матрица)

| Риск | Механизм защиты | Проверка |
|---|---|---|
| entry fee дважды в realized | realized вычисляется ОДИН раз при CLOSED из текущего accrued (который тут же обнуляется погашением); повторное CLOSED невозможно (state-registry + терминальность) | инвариант CLOSED; строка CLOSED таблиц §2 |
| entry fee дважды в fees_paid_total | fees_paid_total — монотонный счётчик начислений: +entry только на OPENED (+exit только на CLOSED); повторный OPENED невозможен (state-registry; ENTRY при OPEN → ENTRY_IGNORED) | сценарии A–D |
| exit fee дважды | exit fee входит только в CLOSED-переход; RESET_CLEARING не создаёт exit fee (fees_amount=None) | сценарий E |
| потеря entry fee при закрытии (проблема H.7.3.2) | fees_paid_total != accrued: CLOSED сохраняет fees_paid_total == entry+exit, хотя accrued → 0 | инвариант CLOSED; сценарии A–C |
| потеря комиссий при RESET | accrued и fees_paid_total СОХРАНЕНЫ в CLEARED-снимке (не обнуляются) | сценарий E |
| потеря комиссий при replay/recover | fees_paid_total восстанавливается из journaled fees_amount (сумма OPENED/CLOSED) бит-в-бит | строки «после recover()» всех сценариев |
| «отсутствующая комиссия == 0» | обязательные поля fees_policy; отсутствие → PositionConfigError; явный 0 — отдельный легальный случай | сценарий D |

## 4. Связь с другими документами

* Полная модель и правила — ACCOUNTING_AND_PNL_MODEL.md §2 (v1.3).
* Контракт полей — DATA_CONTRACTS_H7_3.md §3 (accrued_entry_fee,
  fees_paid_total) и §4.2 (before/after_state, правила переходов).
* Матрица протокола — H7_3_3_ADVANCE_APPLY_SCENARIO_MATRIX.md
  (строки 1/3/12: apply-исходы и RESET_CLEARING).
* Аудит согласованности — H7_3_3_CROSS_DOCUMENT_AUDIT.md
  (проверка Fees/PnL).
