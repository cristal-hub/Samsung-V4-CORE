# SAMSUNG V4 — STAGE H.7.3
# VIRTUAL_POSITION_LIFECYCLE — ЖИЗНЕННЫЙ ЦИКЛ ВИРТУАЛЬНОЙ ПОЗИЦИИ

**Дата:** 2026-12-03. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**Решения:** PD-2, PD-5, PD-11, PD-17, PD-18, PD-20 — RESOLVED,
приняты как действующие (H.7.3.1).

---

## 1. Полный конечный автомат состояний

Два уровня: СЛОТ (есть ли активное вхождение) и ВХОЖДЕНИЕ
(occurrence, один жизненный цикл).

```
СЛОТ (instance):
   FLAT ──OPENED──▶ (вхождение OPEN) ──CLOSED / CLEARED──▶ FLAT
    ▲                                                      │
    └──────────── новое вхождение (новые seq и id) ◀───────┘

ВХОЖДЕНИЕ:
   OPEN ──CLOSED (EXIT-кандидат, allowed=True, валидная цена)──▶ CLOSED  [терминально]
   OPEN ──RESET_CLEARING (ResetNotice)───────────────────────▶ CLEARED  [терминально]
```

Обоснование каждого статуса (ни один статус не вводится «для
симметрии»):

* **FLAT** — нормальное значение «позиции нет»; нужен как явный
  статус слота, чтобы EXIT@FLAT и ENTRY@OPEN были
  ЗАФИКСИРОВАННЫМИ диагностическими ситуациями (PD-2/PD-18), а не
  молчаливыми пропусками. FLAT — не «пустое значение», а
  подтверждённое состояние (экспозиция 0 ТОЛЬКО при подтверждении —
  PD-10).
* **OPEN** — активное вхождение. Единственные исходы: CLOSED или
  CLEARED. Увеличение/частичное сокращение НЕ меняют статус — они
  UNSUPPORTED_IN_V1 (PD-5), явный диагностический отказ.
* **CLOSED** — терминальный статус нормальной закрытой сделки:
  участвует в period_pnl/streak (PD-14); accrued_entry_fee
  погашена (== 0); fees_paid_total == entry + exit. Введение
  отдельного статуса «закрыта, но не учтена» не требуется — учёт
  атомарен с переходом.
* **CLEARED** — терминальный статус вхождения, очищенного RESET:
  pnl_unresolved=True; вне win/loss-статистики; непогашенная
  accrued_entry_fee — sunk cost в pre-reset снимке (PD-11).
  Отдельный статус ОБЯЗАТЕЛЕН: смешение CLEARED с CLOSED привело бы
  к фиктивному PnL.
* Повторное открытие под старым `position_id` невозможно
  СТРУКТУРНО: терминальность + новый seq → новый id (PD-1).
* Инвариант слота: активные (OPEN) вхождения ∈ {0, 1} (PD-2).
* Order-подобные состояния (CREATED/PENDING/FILLED...) вне v1:
  DIRECT-исполнение мгновенно и атомарно; pending-семантика —
  H.7.5 (N-12). Отсутствие таких состояний — следствие PD-6, а не
  упрощение: без него потребовался бы fill-engine, запрещённый на
  этой стадии.

## 2. Переходы и их обоснование

| Переход | Триггер | Обоснование |
|---|---|---|
| FLAT → OPEN (`OPENED`) | ENTRY_SIGNAL + allowed=True + валидная ExecutionPrice + направление/количество доступны | единственная точка создания позиции; вся партия проверок до мутации |
| OPEN → CLOSED (`CLOSED`) | EXIT_SIGNAL + allowed=True + валидная ExecutionPrice | полное закрытие (PD-5); realized фиксируется РОВНО ОДИН РАЗ |
| OPEN → CLEARED (`RESET_CLEARING`) | ResetNotice (новая эпоха, adjacency +1) | служебная очистка без цены/комиссий/PnL (PD-11) |
| FLAT → FLAT (`ENTRY_IGNORED_POSITION_OPEN`) | ENTRY при OPEN | диагностический no-op (PD-2) — аудируемый факт, не ошибка |
| OPEN → OPEN (`UNSUPPORTED_OPERATION`) | запрос увеличения/частичного закрытия | явный отказ PD-5; расширение — будущая стадия |
| FLAT → FLAT (`EXIT_IGNORED_NO_POSITION`) | EXIT при FLAT | диагностический no-op (PD-18) |
| любой → без изменения (`EXECUTION_PRICE_REJECTED` / `POSITION_DATA_UNAVAILABLE`) | цена/данные недоступны или невалидны | повтор разрешён после исправления; слот не занят (PD-15/PD-17) |

Небылицы, которых в FSM НЕТ и не должно быть: REOPENED
(терминальность), PENDING/FILLED (H.7.5), PARTIALLY_CLOSED (PD-5),
INCREASED/DECREASED (PD-5), REJECTED_DUPLICATE (повтор применённого
решения — `PositionStateError`, PD-17, а не переход).

## 3. Конвейер apply(): guards 0–9 (все проверки ДО мутаций)

```
 0. Recovery-статус: UNRECOVERED / BASELINE_UNRESOLVED → PositionStateError
    (PD-13/протокол; операции до восстановления запрещены)
 1. Структурная валидация входа (аналог класса A): типы/поля DC-5,
    DC-6, ExecutionPrice; self-хеши signal_sha256/verdict_sha256/
    execution_price_sha256; signal_kind ∈ {ENTRY_SIGNAL, EXIT_SIGNAL}.
    Отказ → PositionInputError; НОЛЬ побочных эффектов
 2. Связка пары: verdict.signal_sha256 == signal.signal_sha256;
    verdict.decision_sha256 == signal.decision_sha256; поля identity
    совпадают; verdict.signal_kind == signal.signal_kind.
    Отказ → PositionStateError
 3. Протокол применения: verdict.allowed == True — ИНАЧЕ
    PositionStateError (DC-7 протокол H.6.2; попытка применить
    allowed=False — ошибка СОСТОЯНИЯ, не переход);
    подтверждение события: confirmed == (signal.stream_epoch,
    signal.state_version_after) РОВНО (advance выполнен ДО —
    канонический шаг 3; CORRECTION-2); иначе PositionStateError
    (PREFIX_NOT_CONFIRMED)
 4. Статусные guard'ы: (a) signal.stream_epoch == текущая эпоха
    (иначе EPOCH_MISMATCH); (б) decision_sha256 НЕ в state-реестре
    (иначе PositionStateError — дубликат, PD-17)
 5. Валидация ExecutionPrice (PD-6; БЕЗ зависимости от водяных
    знаков — Блокер №2): структурная валидность (шаг 1);
    stream_epoch == signal.stream_epoch; signal_decision_sha256 ==
    signal.decision_sha256; state_version ≥ signal.state_version_after;
    согласованность price_source_policy с якорями события
    (SAME_EVENT_LATER_POINT: тот же event_id/sequence_number;
     LATER_EVENT: строго позже в той же эпохе); точность (PD-7).
    Отказ → диагностический EXECUTION_PRICE_REJECTED (причина из
    закрытого словаря, вкл. PRICE_CAUSALITY_REJECTED); состояние не
    меняется; реестр НЕ занимается; повтор разрешён
 6. Резолюция политики (только ветка OPENED): направление (PD-3) →
    количество (PD-4); недоступность → POSITION_DATA_UNAVAILABLE
 7. Ветвление signal_kind × статус слота:
    ENTRY: слот OPEN → ENTRY_IGNORED_POSITION_OPEN (PD-2);
           слот FLAT → OPENED (полные данные; начисление
                      accrued_entry_fee; fees_amount=entry_fee)
                   / POSITION_DATA_UNAVAILABLE
    EXIT:  слот FLAT → EXIT_IGNORED_NO_POSITION (PD-18);
           слот OPEN → CLOSED (ExecutionPrice; fees_amount=exit_fee;
                       realized = gross − accrued − exit;
                       погашение accrued)
    неподдерживаемая операция → UNSUPPORTED_OPERATION (PD-5)
    Диагностические исходы: diag-дедуп + запись журнала + frozen
    диагностический переход; БЕЗ изменения состояния
 8. Сборка перехода: инварианты DATA_CONTRACTS §4.2; дефект сборки →
    PositionEvaluationError (audit-only, без мутаций)
 9. Фиксация: append записи журнала; state-changing kind →
    state-реестр += (rid, epoch, decision_sha256); applied_watermark
    → (S.epoch, S.state_version_after) — ТОЛЬКО здесь, РОВНО ОДИН
    РАЗ (CORRECTION-2); возврат frozen PositionTransition
```

Инвариант побочных эффектов (PD-17): шаги 0–6 не мутируют ничего;
шаг 7 (диагностика) пишет ТОЛЬКО diag-дедуп + запись журнала;
мутации состояния и реестра — только шаг 9. Неудачная операция
никогда не занимает слот успешной идемпотентности.

## 4. Таблица жизненных ситуаций (14)

1. Создание позиции (ENTRY@FLAT, allowed=True, валидная цена) →
   `OPENED`. 2. Активация немедленная (DIRECT v1; pending-статусов
   нет). 3. Увеличение → `UNSUPPORTED_OPERATION`
   (INCREASE_UNSUPPORTED). 4. Частичное закрытие →
   `UNSUPPORTED_OPERATION` (PARTIAL_CLOSE_UNSUPPORTED). 5. Полное
   закрытие (EXIT@OPEN) → `CLOSED` (accrued→0; fees_paid_total += exit;
   realized = gross − fees_paid_total). 6. ENTRY@OPEN →
   `ENTRY_IGNORED_POSITION_OPEN`. 7. EXIT@FLAT →
   `EXIT_IGNORED_NO_POSITION`. 8. Дубликат операции →
   `PositionStateError` (PD-17). 9. Неопределённая операция (цена/
   данные недоступны) → `EXECUTION_PRICE_REJECTED` /
   `POSITION_DATA_UNAVAILABLE` (повтор разрешён). 10. RESET при OPEN
   → `RESET_CLEARING` (без цены/комиссий/PnL; pnl_unresolved=True;
   CLEARED; слот→FLAT; confirmed := "OPEN" с якорем A). 11. RESET при
   FLAT → только reset_observation. 12. RESET без якоря
   (state_version_after=None) → BASELINE_UNRESOLVED (fail-closed).
   13. Нарушение протокола (apply при allowed=False; чужая эпоха;
   префикс не подтверждён; GAP) → `PositionStateError`, слой
   приостановлен до RESET (P-24). 14. Дефект сборки →
   `PositionEvaluationError` (audit-only).

## 5. Защита от повторного открытия из-за повторной доставки

Требование задания: «Предусмотреть защиту от повторного открытия
уже открытой позиции из-за повторной доставки одного и того же
события». Механизмы (четыре независимых уровня):

1. **advance-подтверждение (уровень события):** повторный
   `advance(rid, epoch, v)` при v ≤ confirmed — идемпотентный no-op
   без записи журнала (F-2); событие не может быть «подтверждено
   дважды».
2. **state-реестр (уровень решения):** повторный apply того же
   `decision_sha256` в (rid, epoch) → `PositionStateError` ДО
   мутаций (guard 4б; PD-17). Даже если glue ошибочно передал пару
   повторно, состояние не изменится.
3. **Диагностический дедуп (уровень диагностики):** повтор доставки
   того же (decision × diagnostic_kind) → no-op без новой строки
   журнала (PD-17); разные kind одного решения — разные ключи.
4. **Терминальность + якорная модель (уровень идентичности):**
   повторное OPENED того же решения невозможно (реестр); открытие
   «под старую позицию» невозможно (новый seq/id); события старой
   эпохи отклоняются epoch-guard'ом (S-3/N-14); GAP-контроль
   запрещает обработку неотсортированной последовательности.

Комбинация гарантирует: одно событие → РОВНО ОДНО подтверждение →
РОВНО ОДИН state-changing переход; повторная доставка любого уровня
не создаёт вторую позицию и не дублирует учёт.

## 6. Частичные изменения виртуальной позиции (PD-5)

v1: частичное сокращение НЕ поддерживается; EXIT закрывает ВСЁ
(remaining_qty → 0). Запросы на частичные операции → явный
диагностический отказ `UNSUPPORTED_OPERATION` с причиной из
`UNSUPPORTED_OPERATION_REASONS = {PARTIAL_CLOSE_UNSUPPORTED,
INCREASE_UNSUPPORTED, PARTIAL_EXECUTION_UNSUPPORTED,
QUANTITY_DISTRIBUTION_UNSUPPORTED}`. Обоснование: (а) закрытый
словарь переходов и инварианты accounting (аккуратное списание
accrued_entry_fee РОВНО ОДИН РАЗ) тривиальны только при полном
закрытии; (б) частичное закрытие требует правил распределения
количества и комиссий — данных владельца, которых нет в контрактах
(H.6 DC-7 оставлял их [ПРЕДЛОЖЕНИЕ]); (в) расширение аддитивно:
закрытые словари расширяются отдельным решением владельца, политика
quantity_policy допускает будущие режимы без изменения контрактов.

Это НЕ «упрощение ради удобства»: попытка ввести частичное закрытие
«молча» (без утверждённых правил распределения) нарушила бы главный
принцип — отсутствие скрытых решений.

## 7. Вне scope v1

Order-подобные состояния, время исполнения, частичные заполнения,
распределение количества, пирамидинг — UNSUPPORTED_IN_V1; ордероподобные объекты — только H.7.5 (N-12). Переход атомарен внутри
apply(): либо запись журнала с полным переходом, либо ничего
(PD-13; R15 «in-flight» невозможен).
