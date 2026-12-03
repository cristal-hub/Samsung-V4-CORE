# SAMSUNG V4 — STAGE H.7.3.1
# POSITION_LIFECYCLE_MODEL — МОДЕЛЬ ЖИЗНЕННОГО ЦИКЛА ПОЗИЦИИ

**Дата:** 2026-12-02 (редакция H.7.3.1 — Architecture Decision
Resolution & Consistency Finalization; DOCUMENTATION ONLY).
**База:** `1237f7e62176250809e82dee9fe887dfb92bdfdd`.
**Статус:** модель реализует РЕШЁННЫЕ решения владельца PD-2/PD-5/
PD-6/PD-11/PD-15/PD-17/PD-18/PD-20 (протокол —
`H7_3_1_OWNER_DECISIONS.md`). Словари — `DATA_CONTRACTS_H7_3.md` §4;
ошибки — ARCHITECTURE_H7_3.md §9; протокол порядка —
`EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md`.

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

* `FLAT` — состояние slot: активного вхождения нет; ШТАТНОЕ значение
  (0 позиций — истина, не «нет данных»).
* `OPEN` — активное вхождение. В v1 НЕТ переходов INCREASED/DECREASED
  из OPEN (PD-2: одна активная позиция, без пирамидинга/усреднения;
  PD-5: без частичного закрытия) — единственные исходы OPEN: CLOSED
  (EXIT) или CLEARED (RESET).
* `CLOSED` — терминальный: обычная закрытая сделка; участвует в
  period_pnl/streak (PD-14).
* `CLEARED` — терминальный: сброшенная RESET'ом незавершённая
  позиция; pnl_unresolved=True; НЕ обычная сделка; вне win/loss
  статистики (PD-11/PD-14).
* Переоткрытие под старым position_id НЕВОЗМОЖНО: оба терминальных
  статуса не имеют исходящих переходов; новое вхождение — новый
  position_seq → новый position_id (PD-1).

Инвариант slot: активных (status=OPEN) вхождений ∈ {0, 1} — ровно
одна активная позиция на slot (PD-2; мульти-позиционность и
пирамидинг не реализуются).

## 2. Ситуации жизненного цикла (полный перечень; H.7.3.1)

| # | Ситуация | Условие | Результат | kind | Реестр (PD-17) |
|---|---|---|---|---|---|
| 1 | Создание позиции | ENTRY_SIGNAL; allowed=True; slot FLAT; direction/qty из политики; ExecutionPrice валидна | новое вхождение OPEN | `OPENED` | state: ДА |
| 2 | Активация | немедленна (DIRECT v1) | OPENED = открытие+активация; отдельных pending-состояний НЕТ (PD-6: без pending orders/fill engine) | `OPENED` | state: ДА |
| 3 | Обновление (increase) | — | **UNSUPPORTED_IN_V1** (PD-2/PD-5): не увеличивает количество, не меняет среднюю цену, не создаёт позицию | `UNSUPPORTED_OPERATION` (INCREASE_UNSUPPORTED) | diag dedup |
| 4 | Частичное закрытие | — | **UNSUPPORTED_IN_V1** (PD-5): EXIT закрывает всю активную позицию; частичный выход/исполнение/распределение количества не создаются | `UNSUPPORTED_OPERATION` (PARTIAL_CLOSE_UNSUPPORTED и др.) | diag dedup |
| 5 | Полное закрытие | EXIT_SIGNAL; allowed=True; slot OPEN; ExecutionPrice валидна | remaining=0; realized_pnl начислён; CLOSED | `CLOSED` | state: ДА |
| 6 | ENTRY при открытой позиции | ENTRY_SIGNAL; allowed=True; slot OPEN | диагностическое событие; НЕ увеличивает, НЕ создаёт вторую позицию, НЕ меняет среднюю цену, НЕ меняет состояние (PD-2) | `ENTRY_IGNORED_POSITION_OPEN` | diag dedup |
| 7 | EXIT при отсутствии позиции | EXIT_SIGNAL; allowed=True; slot FLAT | диагностический no-op; позиция/фиктивная сделка НЕ создаются (PD-18) | `EXIT_IGNORED_NO_POSITION` | diag dedup |
| 8 | Дубликат операции | decision_sha256 в state-registry | `PositionStateError` (PD-17; громкий отказ, зеркало H7.2.3 RiskGateStateError); повторная подача детерминирована | — (без новой записи) | — |
| 9 | Неопределённая/неполная операция | ExecutionPrice отсутствует/невалидна/устарела/чужая эпоха/нарушена причинность (PD-6); или direction/qty недоступны (PD-3/PD-4) | переход отклонён; состояние не меняется; причина диагностируема (PD-15); повтор после исправления допустим | `EXECUTION_PRICE_REJECTED` / `POSITION_DATA_UNAVAILABLE` | diag dedup |
| 10 | RESET при открытой позиции | ResetNotice | служебное закрытие БЕЗ цены/комиссии/PnL; pnl_unresolved=True; pre-reset снимок в записи; статус CLEARED; slot→FLAT (PD-11) | `RESET_CLEARING` | state: ДА |
| 11 | RESET при FLAT | ResetNotice | очистка мутабельного состояния (реестры, watermark'и, счётчики); аудит сохранён; без перехода закрытия | — (reset_observation) | — |
| 12 | Протокольное нарушение | apply при allowed=False; старая эпоха; префикс не подтверждён (PD-20); устаревший RESET | `PositionStateError`; приостановка слоя для экземпляра до RESET (P-24) | — (protocol_violation) | — |
| 13 | Дефект сборки элемента | инварианты §4.2 DATA_CONTRACTS нарушены | `PositionEvaluationError`; audit-only; обработка продолжается | (position_evaluation_error) | — |

## 3. Стражи конвейера apply() (порядок обязателен; все проверки ДО мутации — PD-17)

```
 0. Статус восстановления: manager в UNRECOVERED →
    PositionStateError (PD-13; recovery не завершён)
 1. Структурная валидация входа (класс A-аналог):
    типы/поля DC-5, DC-6, ExecutionPrice; self-hash
    signal_sha256/verdict_sha256/execution_price_sha256;
    signal_kind ∈ {ENTRY_SIGNAL, EXIT_SIGNAL};
    сбой → PositionInputError; НОЛЬ побочных эффектов
 2. Связка пары: verdict.signal_sha256 == signal.signal_sha256;
    verdict.decision_sha256 == signal.decision_sha256; identity-поля
    совпадают; verdict.signal_kind == signal.signal_kind
    (инвариант §2.3.13 H7.2.3 [ФАКТ]).
    сбой → PositionStateError (протокол; защита глубины)
 3. Протокол применения: verdict.allowed == True ИНАЧЕ
    PositionStateError [ФАКТ DC-7]; подтверждённость префикса:
    confirmed_watermark ≥ (epoch, signal.state_version_after − 1)
    ИНАЧЕ PositionStateError (PREFIX_NOT_CONFIRMED — PD-20 F-7)
 4. Guard-ы состояния: (a) stream_epoch == текущей эпохе экземпляра
    (иначе StateError — чужая/старая эпоха); (b) decision_sha256
    НЕ в state-registry (иначе StateError — дубликат, строка 8)
 5. Валидация ExecutionPrice (PD-6; полные правила —
    EXECUTION_PRICE_PROVENANCE_CONTRACT §2-§3): структурная
    валидность; epoch == signal.stream_epoch;
    signal_decision_sha256 == signal.decision_sha256; причинная
    последовательность (state_version в допустимом диапазоне против
    watermark'ов; событие-источник не предшествует сигналу);
    precision-проверка (PD-7).
    сбой → диагностический EXECUTION_PRICE_REJECTED (reason из
    словаря); состояние не меняется; реестр НЕ занимается; повтор
    допустим. NOTE: структурно невалидный объект цены → шаг 1
    (InputError); семантически невалидный → здесь (диагностика)
 6. Разрешение политики (только для OPEN-пути): direction (PD-3)
    → quantity (PD-4); недоступность → POSITION_DATA_UNAVAILABLE
    (reason DIRECTION_/QUANTITY_UNAVAILABLE); фиксированный порядок
    direction → quantity (детерминизм диагностики)
 7. Ветвление по signal_kind × slot-состоянию:
    ENTRY: slot OPEN → ENTRY_IGNORED_POSITION_OPEN (PD-2);
           slot FLAT → OPENED (полные данные) / POSITION_DATA_UNAVAILABLE
    EXIT:  slot FLAT → EXIT_IGNORED_NO_POSITION (PD-18);
           slot OPEN → CLOSED (ExecutionPrice + fees политики)
    неподдерживаемая операция → UNSUPPORTED_OPERATION (PD-5)
    Диагностические исходы: запись журнала (через diag dedup —
    повторная доставка того же (решение, kind) новой строки НЕ
    создаёт) + возврат frozen перехода-диагностики; БЕЗ изменения
    состояния; state-registry НЕ занимается
 8. Сборка и применение перехода: инварианты §4.2 DATA_CONTRACTS;
    сбой сборки → PositionEvaluationError (audit-only, без мутаций)
 9. Фиксация: append записи журнала; state-changing kind →
    state-registry += (rid, epoch, decision_sha256); обновление
    applied_watermark; возврат frozen PositionTransition
```

Инвариант побочных эффектов (PD-17: «все проверки до мутации»):
шаги 0–6 не производят НИКАКИХ мутаций (реестры/журнал/watermark'ы
неизменны при отказе-исключении); диагностические исходы шага 7
пишут ТОЛЬКО diag dedup + журнальную запись; мутации состояния и
state-registry — только на шаге 9. Ошибочная операция, не изменившая
состояние, НЕ занимает успешный idempotency slot (PD-17).

## 4. RESET в жизненном цикле (сводка; полная модель — IDEMPOTENCY §5)

1. ResetNotice → (если OPEN) `RESET_CLEARING`: вхождение → CLEARED
   (pnl_unresolved=True; price=None; fees=None;
   realized_pnl_delta=None); slot → FLAT; pre-reset снимок — в
   payload записи (PD-11: диагностическая информация о незавершённой
   позиции сохраняется).
2. Мутабельное состояние экземпляра (state-registry, diag dedup
   registry, счётчики, watermark'и) очищается; watermark'и →
   (epoch_after, 0); новые ключи включают stream_epoch_after
   (N-14 [ФАКТ DC-2(в)]).
3. Журнал НЕ очищается [ФАКТ DC-2(б)]; история серии/PnL прошлой
   эпохи — в журнале (PD-14).
4. RESET во время «неполной операции»: атомарность apply() (шаги
   0–9 без прерываний) исключает «середину операции»; диагностические
   незавершённости не «доигрываются»: повтор того же решения после
   RESET отклоняется floor/epoch-стражем (чужая эпоха).
5. Статистика: RESET_CLEARING не входит в streak (UNCHANGED —
   PD-14) и не меняет period_pnl (realized не начисляется — PD-11);
  RiskContext новой эпохи: счётчики с нуля (FLAT-истина).

## 5. Что НЕ входит в жизненный цикл v1

Ордероподобные состояния (VirtualOrder/VirtualFill, pending,
CREATED/ACCEPTED/…), тайминг исполнения, частичные филлы, распределение
количества, пирамидинг/усреднение, INCREASED/DECREASED — всё
UNSUPPORTED_IN_V1 (PD-2/PD-5/PD-6); order-like объекты — домен
будущего H.7.5 за N-12 [ФАКТ]; VPM v1 не резервирует «полей под
ордер» (шов — DOWNSTREAM_INTEGRATION §4). Транзишн атомарен в
рамках вызова apply() (однопоточная детерминированная топология
[ФАКТ §6 DOWNSTREAM_ARCHITECTURE]).

## 6. Согласование с accounting и API (задание §4.1)

| Точка | Согласование |
|---|---|
| lifecycle diagram (§1) ↔ transition table (§2) ↔ kinds (DATA_CONTRACTS §4.1) | один набор: OPENED/CLOSED/RESET_CLEARING + 5 диагностических; INCREASED/DECREASED отсутствуют везде как поддерживаемые |
| public API apply() (PUBLIC_API §3) ↔ стражи §3 | идентичный порядок шагов 0–9; сигнатура включает execution_price (PD-6) |
| accounting (ACCOUNTING §2-§5) | CLOSED — единственный источник realized/streak-исходов; CLEARED — вне статистики; частичных членов нет |
| закрытая позиция под старым id | невозможна (§1: терминальность + новый seq/id — PD-1) |
