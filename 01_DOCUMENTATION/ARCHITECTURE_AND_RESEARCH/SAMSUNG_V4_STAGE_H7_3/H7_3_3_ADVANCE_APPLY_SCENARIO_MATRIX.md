# SAMSUNG V4 — STAGE H.7.3.3
# H7_3_3_ADVANCE_APPLY_SCENARIO_MATRIX — ЕДИНЫЙ КАНОНИЧЕСКИЙ ПОРЯДОК ADVANCE / CONTEXT / RISK GATE / APPLY (CORRECTION-2)

**Дата:** 2026-12-02 (стадия H.7.3.3 — Targeted Critical Corrections &
Protocol Consistency Verification; DOCUMENTATION ONLY).
**База:** `b90e2f79d41c9dc7e6d95ddc282854a5f90b43c8` (H.7.3.2).

> **АННОТАЦИЯ H.7.3.4:** матрица H.7.3.3 действует; УТОЧНЕНИЕ H.7.3.4: правило первого события эпохи «v == A+2» в §1 применяется ТОЛЬКО к сценарию A (обычный RESET без snapshot-восстановления); для восстановления из snapshot после событий новой эпохи действует «K+1 от восстановленного watermark» и RECOVERY_CONSISTENCY gate — H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL.md; recovery-сценарии — H7_3_4_RECOVERY_SCENARIO_MATRIX.md (R1…R16).

**Назначение:** ответ на CORRECTION-2 ТЗ — один канонический порядок,
единые предусловия advance/context/Risk Gate/apply во ВСЕХ документах
пакета и полная матрица сценариев. Канонический текст протокола —
EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md §3 (редакция H.7.3.3).

---

## 1. Каноническая последовательность (единственная; во всех документах)

```
 1. Получить SignalRecord S.
 2. Структурная валидация S (DC-5; self-hash; signal_kind).
 3. advance(rid, S.stream_epoch, S.state_version_after)
    — ЕДИНСТВЕННОЕ подтверждение события (первое событие эпохи:
    v == A+2 [H.7.3.4: только сценарий A]; далее v == confirmed+1;
    повтор — идемпотентный no-op).
 4. confirmed == (S.stream_epoch, S.state_version_after) РОВНО
    (после шага 3 — по построению; проверка «== version − 1»
    ЗАПРЕЩЕНА; неравенства «≥» в адаптере удалены).
 5. RiskContext СТРОГО F-1: context.stream_epoch == S.stream_epoch;
    context.state_version == S.state_version_after. Риск-гейт:
    risk_gate.check(signal, context) → RiskVerdict.
 6. verdict.allowed == False → позиционного изменения НЕТ.
 7. verdict.allowed == True → ExecutionPrice от доверенного provider
    + стражи apply (связка пары; state-registry; подтверждение
    события шагом 3/4; цена ПО ЯКОРЯМ СИГНАЛА — без watermark).
 8. apply() → переход или диагностический исход.
 9. applied_watermark продвигается ТОЛЬКО при успешном
    state-changing переходе, внутри apply, ровно один раз.
10. Событие подтверждено ровно один раз (шаг 3); watermark'и
    согласованы (applied ≤ confirmed).
```

Единая семантика:

| Понятие | Определение | Изменяется |
|---|---|---|
| confirmed_watermark | последний подтверждённый обычный event эпохи (первый — A+2; далее +1; повтор — no-op) | только advance() |
| applied_watermark | якорь последнего успешного state-changing перехода | только успешным state-changing apply() |
| advance() | подтверждение обработки события (НЕ позиционное действие) | confirmed (+1 / no-op) |
| apply() | позиционное применение после вердикта | состояние позиции; applied (при успехе) |
| идемпотентная повторная доставка | advance(v ≤ confirmed) — no-op; повторный apply — state-registry → StateError; повторная диагностика — diag dedup | ничего |
| диагностический отказ | EXECUTION_PRICE_REJECTED / POSITION_DATA_UNAVAILABLE / *_IGNORED / UNSUPPORTED | diag dedup + журнал; applied НЕ меняется |
| retry | повтор apply после диагностического отказа (состояние не менялось) | допустим до RESET |
| replay/recover | восстановление переходов + диагностик + confirmed/applied + якоря A из журнала | бит-в-бит |
| восстановление после ошибки | PositionStateError → слой приостановлен до RESET | — |

## 2. Матрица сценариев (обязательные 12 строк; confirmed/applied — состояние ПОСЛЕ строки)

Предусловия строк: эпоха открыта, якорь A установлен, событие S несёт
v = S.state_version_after, slot FLAT (если не указано).

| Сценарий | advance | RiskContext | Risk Gate | apply | confirmed (после) | applied (после) |
|---|---|---|---|---|---|---|
| 1. Обычный разрешённый ENTRY (FLAT) | advance(S): v == A+2 [H.7.3.4: только сценарий A]/confirmed+1 → подтверждено (no-op при повторе) | построен: F-1 строго (S-якоря); confirmed == v | verdict.allowed = True | OPENED: accrued/fees_paid_total пополнены; applied := (S.epoch, v) внутри apply | (S.epoch, v) | (S.epoch, v) |
| 2. Обычный запрещённый ENTRY (allowed=False) | advance(S): подтверждено | построен: F-1 строго | verdict.allowed = False → БЕЗ apply | НЕ вызывается (вызов → PositionStateError) | (S.epoch, v) | без изменений |
| 3. EXIT при открытой позиции | advance(S): подтверждено | построен (F-1) | allowed = True | CLOSED: realized = gross − accrued − exit_fee; fees_paid_total += exit; accrued → 0; applied := (S.epoch, v) | (S.epoch, v) | (S.epoch, v) |
| 4. EXIT при FLAT | advance(S): подтверждено | построен (F-1) | allowed = True | EXIT_IGNORED_NO_POSITION (диагностика; diag dedup; состояние не меняется; applied НЕ двигается) | (S.epoch, v) | без изменений |
| 5. Повторная доставка (того же S) | advance(v ≤ confirmed) → идемпотентный NO-OP | (glue не переоценивает: S уже обработан) | (upstream-дедуп decision_sha256) | повтор apply → state-registry → PositionStateError; повторная диагностика → diag dedup no-op | без изменений | без изменений |
| 6. GAP_DETECTED (первое событие эпохи v ≠ A+2; или v > confirmed+1) | advance → PositionStateError + protocol_violation; слой экземпляра приостановлен до RESET | НЕ строится (fail-closed) | НЕ вызывается | НЕ вызывается | без изменений (дыра не «додумывается») | без изменений |
| 7. Невалидная цена (нет/структура/эпоха/decision-связь/причинность/precision) | advance(S): подтверждено | построен (F-1) | allowed = True | apply → диагностический EXECUTION_PRICE_REJECTED (reason из словаря); состояние НЕ меняется; state-changing slot НЕ занимается; retry допустим | (S.epoch, v) | без изменений |
| 8. Ошибка RiskContext (префикс нарушен — advance не выполнен glue; чужая эпоха; BASELINE_UNRESOLVED) | (glue обязан был сделать шаг 3; его отсутствие = нарушение glue) | НЕ строится (fail-closed; разделы не объявлены → Risk Gate INDETERMINATE) | check не вызывается / INDETERMINATE | НЕ вызывается | без изменений | без изменений |
| 9. Ошибка Risk Gate (класс A/B вердикта) | advance(S): подтверждено | построен (F-1) | RiskGateStateError → сигналы приостанавливаются upstream (P-24); glue прекращает apply | НЕ вызывается ( SuspensionNotice) | (S.epoch, v) | без изменений |
| 10. Ошибка apply ДО мутации (стражи 0-6: структура/связка/реестр/эпоха/префикс) | advance(S): подтверждено | построен | allowed = True | apply → PositionInputError/PositionStateError; НОЛЬ побочных эффектов; state-changing slot НЕ занят | (S.epoch, v) | без изменений |
| 11. Ошибка ПОСЛЕ успешного перехода (дефект сборки payload) | advance(S): подтверждено | построен | allowed = True | transition собран и применён; сборка payload→ PositionEvaluationError (audit-only; изоляция одного элемента; слой жив) | (S.epoch, v) | (S.epoch, v) — переход уже применён; applied двигался на успехе |
| 12. RESET (при OPEN; при FLAT) | (события новой эпохи после on_reset) | НЕ строится до открытия новой эпохи | — | RESET_CLEARING при OPEN (без цены/fees/realized; pnl_unresolved=True; accrued/fees_paid_total RETAINED в pre-reset снимке; CLEARED); при FLAT — только reset_observation | OPEN:=(epoch_after, «OPEN»), якорь A' = notice.state_version_after; confirmed до первого события эпохи — OPEN | None (новая эпоха без переходов) |

Инварианты матрицы (проверяются в каждой строке):

1. Событие подтверждается ровно ОДИН раз (строка 1/3/7: advance в
   начале; строка 5: повтор — no-op; двойного продвижения нет).
2. confirmed меняется ТОЛЬКО advance'ом (строки 1-12; apply confirmed
   не двигает).
3. applied меняется ТОЛЬКО успешным state-changing apply (строки 1/3/
   11; строки 2/4/5/6/7/8/9/10/12 — без изменений).
4. applied ≤ confirmed всегда (в т.ч. после строки 1/3: applied ==
   confirmed).
5. F-1 строго во всех построенных контекстах (строки 1-4, 7, 9-11).
6. Диагностические/отказные исходы не занимают state-changing slot
   (строки 4/5/7/10) — retry допустим.
7. GAP не «додумывается» (строка 6) — fail-closed до RESET.
8. RESET при OPEN не создаёт фиктивных комиссий/PnL (строка 12;
   PD-11; CORRECTION-3: accrued/fees_paid_total RETAINED).

## 3. Согласование с публичными API (единая сверка)

| Точка | PROTOCOL §3 | PUBLIC_API §3 | LIFECYCLE §3 | MATRIX (этот документ) |
|---|---|---|---|---|
| advance: первое событие эпохи v == A+2 [H.7.3.4: только сценарий A]; далее +1; повтор no-op; чужая эпоха → StateError | §1.2-§1.3, §5 | advance() docstring | страж 3 | строки 1-12 |
| apply предусловие: confirmed == (S.epoch, S.version_after) РОВНО | §3 шаг 4, §3.1 | apply() docstring | страж 3 | строки 1-12 |
| applied: только успешный state-changing, внутри apply | §3 шаг 9 | apply() docstring | страж 9 | строки 1/3/11 |
| цена: без watermark-зависимости; якоря сигнала | §4 | apply() docstring | страж 5 | строка 7 |
| RESET: якорь A'; confirmed := OPEN; applied := None; RESET_CLEARING при OPEN | §1.3, §6 | on_reset() docstring | §4 | строка 12 |
| retry/fail-closed классификация | §5 | §5 | §2 | строки 7/10 vs 6 |

Никаких расхождений: неравенства «confirmed ≥ version_after − 1» и
любые «−1»-формы удалены из ВСЕХ документов пакета (сверка —
H7_3_3_CROSS_DOCUMENT_AUDIT.md).
