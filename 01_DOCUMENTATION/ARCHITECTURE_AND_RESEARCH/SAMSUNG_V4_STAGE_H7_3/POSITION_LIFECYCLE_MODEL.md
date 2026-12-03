# SAMSUNG V4 — STAGE H.7.3.4
# POSITION_LIFECYCLE_MODEL — МОДЕЛЬ ЖИЗНЕННОГО ЦИКЛА ПОЗИЦИИ

**Дата:** 2026-12-02 (редакция H.7.3.4 — RESET / Snapshot-Restore / VPM
Recovery Consistency; DOCUMENTATION ONLY).
**База:** `b8d7314d3ba01ba9b75c13edab6058009bc73b7f` (H.7.3.3).
**Статус:** модель реализует РЕШЁННЫЕ решения владельца PD-2/PD-5/
PD-6/PD-11/PD-15/PD-17/PD-18/PD-20 с коррекциями H.7.3.3
(CORRECTION-1/2/3). Словари — `DATA_CONTRACTS_H7_3.md` §4; ошибки —
ARCHITECTURE_H7_3.md §9; протокол порядка —
`EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md` (baseline-модель).

---

## 1. Состояния

```
SLOT (экземпляр):   FLAT ──OPENED──▶ (вхождение OPEN) ──CLOSED/CLEARED──▶ FLAT
                         ▲                                          │
                         └──────── новое вхождение (новый seq/id) ◀──┘

ВХОЖДЕНИЕ (occurrence):
    OPEN ──CLOSED (по EXIT-сигналу)──▶ CLOSED   (терминальный; обычная сделка)
    OPEN ──RESET_CLEARING (ResetNotice)──▶ CLEARED (терминальный; pnl_unresolved)
```

* `FLAT` — состояние slot: активного вхождения нет; ШТАТНОЕ значение.
* `OPEN` — активное вхождение. Единственные исходы: CLOSED (EXIT)
  или CLEARED (RESET); INCREASED/DECREASED — UNSUPPORTED_IN_V1
  (PD-2/PD-5).
* `CLOSED` — терминальный: обычная закрытая сделка; участвует в
  period_pnl/streak (PD-14); accrued_entry_fee погашен (== 0).
* `CLEARED` — терминальный: сброшенная RESET'ом незавершённая
  позиция; pnl_unresolved=True; вне win/loss статистики (PD-11);
  НЕ-погашенный accrued_entry_fee — sunk cost в pre-reset снимке.
* Переоткрытие под старым position_id НЕВОЗМОЖНО: терминальность +
  новый seq → новый position_id (PD-1).

Инвариант slot: активных (OPEN) вхождений ∈ {0, 1} (PD-2).

## 2. Ситуации жизненного цикла (полный перечень; H.7.3.2)

| # | Ситуация | Условие | Результат | kind | Реестр (PD-17) |
|---|---|---|---|---|---|
| 1 | Создание позиции | ENTRY_SIGNAL; allowed=True; slot FLAT; direction/qty из политики; ExecutionPrice валидна | новое вхождение OPEN; начисление accrued_entry_fee И fees_paid_total += entry_fee; БЕЗ realized-результата | `OPENED` | state: ДА |
| 2 | Активация | немедленна (DIRECT v1) | OPENED = открытие+активация; pending-состояний НЕТ (PD-6) | `OPENED` | state: ДА |
| 3 | Обновление (increase) | — | **UNSUPPORTED_IN_V1** (PD-2/PD-5): не увеличивает, не меняет среднюю цену | `UNSUPPORTED_OPERATION` (INCREASE_UNSUPPORTED) | diag dedup |
| 4 | Частичное закрытие | — | **UNSUPPORTED_IN_V1** (PD-5): EXIT закрывает всю позицию | `UNSUPPORTED_OPERATION` | diag dedup |
| 5 | Полное закрытие | EXIT_SIGNAL; allowed=True; slot OPEN; ExecutionPrice валидна | remaining=0; accrued_entry_fee погашен (→0); fees_paid_total += exit_fee (== entry+exit, сохраняет обе); realized = gross − fees_paid_total; CLOSED | `CLOSED` | state: ДА |
| 6 | ENTRY при открытой позиции | ENTRY_SIGNAL; allowed=True; slot OPEN | диагностическое событие; состояние/qty/средняя цена НЕ меняются (PD-2) | `ENTRY_IGNORED_POSITION_OPEN` | diag dedup |
| 7 | EXIT при отсутствии позиции | EXIT_SIGNAL; allowed=True; slot FLAT | диагностический no-op; позиция/фиктивная сделка НЕ создаются (PD-18) | `EXIT_IGNORED_NO_POSITION` | diag dedup |
| 8 | Дубликат операции | decision_sha256 в state-registry | `PositionStateError` (PD-17); повторная подача детерминирована | — | — |
| 9 | Неопределённая/неполная операция | цена отсутствует/невалидна/причинность нарушена (PD-6; якоря сигнала — без watermark-зависимости); direction/qty недоступны | переход отклонён; состояние не меняется; причина диагностируема (PD-15); повтор допустим | `EXECUTION_PRICE_REJECTED` / `POSITION_DATA_UNAVAILABLE` | diag dedup |
| 10 | RESET при открытой позиции | ResetNotice (валидная эпоха; якорь A передан) | служебное закрытие БЕЗ цены/комиссии/PnL; pnl_unresolved=True; accrued_entry_fee и fees_paid_total СОХРАНЕНЫ (неразрешённый остаток / историческая сумма) в снимке; CLEARED; slot→FLAT; confirmed:="OPEN" с якорем A (CORRECTION-1) | `RESET_CLEARING` | state: ДА |
| 11 | RESET при FLAT | ResetNotice | очистка мутабельного состояния; watermark'и → (epoch_after, baseline); аудит сохранён | — (reset_observation) | — |
| 12 | RESET без baseline (api, state_version_after=None) | ResetNotice с None | BASELINE_UNRESOLVED: экземпляр заблокирован (fail-closed) до RESET с якорем/recover | — (protocol_violation) | — |
| 13 | Протокольное нарушение | apply при allowed=False; чужая эпоха; префикс не подтверждён (confirmed < (S.epoch, S.version_after)); GAP | `PositionStateError`; приостановка слоя до RESET (P-24) | — (protocol_violation) | — |
| 14 | Дефект сборки элемента | инварианты §4.2 DATA_CONTRACTS нарушены | `PositionEvaluationError`; audit-only; обработка продолжается | (position_evaluation_error) | — |

## 3. Стражи конвейера apply() (порядок обязателен; все проверки ДО мутации — PD-17)

```
 0. Статус восстановления: UNRECOVERED/BASELINE_UNRESOLVED →
    PositionStateError (PD-13/протокол §1.4)
 1. Структурная валидация входа (класс A-аналог):
    типы/поля DC-5, DC-6, ExecutionPrice; self-hash
    signal_sha256/verdict_sha256/execution_price_sha256;
    signal_kind ∈ {ENTRY_SIGNAL, EXIT_SIGNAL};
    сбой → PositionInputError; НОЛЬ побочных эффектов
 2. Связка пары: verdict.signal_sha256 == signal.signal_sha256;
    verdict.decision_sha256 == signal.decision_sha256; identity-поля
    совпадают; verdict.signal_kind == signal.signal_kind [ФАКТ
    §2.3.13 H7.2.3]. сбой → PositionStateError
 3. Протокол применения: verdict.allowed == True ИНАЧЕ
    PositionStateError [ФАКТ DC-7]; подтверждение события: confirmed
    == (signal.stream_epoch, signal.state_version_after) РОВНО —
    выполнено advance'ем ДО контекста (канонический шаг 3; CORRECTION-2);
    иначе PositionStateError (PREFIX_NOT_CONFIRMED — F-8)
 4. Guard-ы состояния: (a) stream_epoch == текущей эпохе (иначе
    EPOCH_MISMATCH); (b) decision_sha256 НЕ в state-registry
    (иначе StateError — дубликат)
 5. Валидация ExecutionPrice (PD-6; БЕЗ watermark-зависимости —
    Блокер №2): структурная валидность (шаг 1);
    stream_epoch == signal.stream_epoch;
    signal_decision_sha256 == signal.decision_sha256;
    state_version ≥ signal.state_version_after;
    price_source_policy-согласованность с event-якорями
    (SAME_EVENT_LATER_POINT: те же event_id/sequence_number;
    LATER_EVENT: строго позже в той же эпохе) —
    provenance-контракт §3; precision-проверка (PD-7).
    сбой → диагностический EXECUTION_PRICE_REJECTED (reason из
    словаря, вкл. PRICE_CAUSALITY_REJECTED); состояние не меняется;
    реестр НЕ занимается; повтор допустим
 6. Разрешение политики (только для OPEN-пути): direction (PD-3)
    → quantity (PD-4); недоступность → POSITION_DATA_UNAVAILABLE;
    фиксированный порядок direction → quantity
 7. Ветвление по signal_kind × slot-состоянию:
    ENTRY: slot OPEN → ENTRY_IGNORED_POSITION_OPEN (PD-2);
           slot FLAT → OPENED (полные данные; начисление
                       accrued_entry_fee; fees_amount=entry_fee)
                  / POSITION_DATA_UNAVAILABLE
    EXIT:  slot FLAT → EXIT_IGNORED_NO_POSITION (PD-18);
           slot OPEN → CLOSED (ExecutionPrice; fees_amount=
                       exit_fee; realized = gross − accrued −
                       exit — Блокер №3; погашение accrued)
    неподдерживаемая операция → UNSUPPORTED_OPERATION (PD-5)
    Диагностические исходы: diag dedup + журнальная запись +
    возврат frozen перехода-диагностики; БЕЗ изменения состояния
 8. Сборка и применение перехода: инварианты §4.2 DATA_CONTRACTS;
    сбой сборки → PositionEvaluationError (audit-only, без мутаций)
 9. Фиксация: append записи журнала; state-changing kind →
    state-registry += (rid, epoch, decision_sha256);
    applied_watermark → (S.epoch, S.state_version_after) — ТОЛЬКО
    при успешном state-changing переходе, РОВНО один раз (CORRECTION-2:
    диагностические исходы applied НЕ двигают); возврат frozen
    PositionTransition
```

Инвариант побочных эффектов (PD-17): шаги 0–6 не производят НИКАКИХ
мутаций; диагностические исходы шага 7 пишут ТОЛЬКО diag dedup +
журнальную запись; мутации и state-registry — только на шаге 9.
Ошибочная операция НЕ занимает успешный idempotency slot.

## 4. RESET в жизненном цикле (сводка; полная модель — IDEMPOTENCY §5)

1. ResetNotice → валидация эпохи (смежность +1; устаревший →
   StateError; повтор → no-op+observation; без baseline →
   BASELINE_UNRESOLVED — протокол §1.4).
2. При OPEN — `RESET_CLEARING`: вхождение → CLEARED
   (pnl_unresolved=True; price/fees/delta=None; accrued_entry_fee —
   sunk cost в pre-reset снимке); slot → FLAT.
3. Мутабельное состояние (реестры, счётчики, watermark'и) очищается;
   watermark'и → (epoch_after, baseline); applied → None; новые
   ключи — с epoch_after (N-14 [ФАКТ DC-2(в)]).
4. Журнал НЕ очищается [ФАКТ DC-2(б)].
5. Статистика: RESET_CLEARING вне streak (UNCHANGED) и не меняет
   period_pnl; RiskContext новой эпохи — с нуля.

## 5. Что НЕ входит в жизненный цикл v1

Ордероподобные состояния (pending, CREATED/…), тайминг исполнения,
частичные филлы, распределение количества, пирамидинг —
UNSUPPORTED_IN_V1 (PD-2/PD-5/PD-6); order-like — домен H.7.5 (N-12
[ФАКТ]). Транзишн атомарен в рамках apply() (однопоточная
детерминированная топология [ФАКТ]).

## 6. Согласование с accounting и API

| Точка | Согласование |
|---|---|
| lifecycle (§1) ↔ transition table (§2) ↔ kinds (DATA_CONTRACTS §4.1) | один набор: OPENED/CLOSED/RESET_CLEARING + 5 диагностических |
| apply() (PUBLIC_API §3) ↔ стражи §3 | идентичный порядок шагов 0–9; advance-only протокол (confirm_transition_applied удалён — Блокер №2) |
| accounting (ACCOUNTING §2) | OPENED — начисление accrued_entry_fee и fees_paid_total без realized; CLOSED — обе комиссии РОВНО один раз (fees_paid_total == entry+exit сохраняет обе); CLEARED — вне статистики, accrued/fees_paid_total сохранены |
| закрытая позиция под старым id | невозможна (терминальность + новый seq/id — PD-1) |
| watermark/baseline (протокол §1) | advance-подтверждение до контекста (первое событие эпохи == A+2 — ТОЛЬКО сценарий A; сценарий B — K+1 от восстановленного watermark, H.7.3.4); applied — только успешный state-changing переход (CORRECTION-2); BASELINE_UNRESOLVED — fail-closed |
| recovery (протокол H7_3_4 §2) | recover() из СВОЕГО журнала; оба watermark независимо; возобновление доставки — только после RECOVERY_CONSISTENCY gate (K == J; J≠K → fail-closed) |
