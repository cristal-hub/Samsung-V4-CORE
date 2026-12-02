# SAMSUNG V4 — STAGE H.7.3.0
# POSITION_LIFECYCLE_MODEL — МОДЕЛЬ ЖИЗНЕННОГО ЦИКЛА ПОЗИЦИИ (ПРЕДЛОЖЕНИЕ)

**Дата:** 2026-12-02 (стадия H.7.3.0 — Architecture Discovery & Design).
**База:** `b5463a92d3b50c8c38d1e6d19ecf79c6c3864d5e` (H.7.2.3).
**Статус:** [ПРЕДЛОЖЕНИЕ]. Конечный автомат slot/вхождения, полный
перечень ситуаций жизненного цикла (§5 задачи), границы политик
V-6/PD-2/PD-5/PD-11/PD-15. Словари транзишнов —
`DATA_CONTRACTS_H7_3.md` §4.1; ошибки — ARCHITECTURE_H7_3.md §9.

---

## 1. Состояния

Два уровня состояний (не смешивать):

```
SLOT (экземпляр):   FLAT ────────────────────────▶ FLAT (новое вхождение)
                      │ OPENED                        ▲ CLOSED / RESET_CLEARING
                      ▼                               │
ВХОЖДЕНИЕ (occurrence):   OPEN ── INCREASED/DECREASED (loop) ──▶ CLOSED (TERMINAL)
```

* `FLAT` — состояние slot: активного вхождения нет. Это ШТАТНОЕ
  состояние (после RESET, после закрытия, до первого ENTRY), а не
  «отсутствие данных»: `active_positions_count = 0` в FLAT — истинное
  значение, не подмена нулём (различие «0 позиций» vs «данные
  недоступны» — зеркала None ≠ 0 H.7.2).
* `OPEN` — активное вхождение; допускает INCREASED/DECREASED (loop)
  при разрешении политик (PD-2/PD-5).
* `CLOSED` — терминальное состояние ВХОЖДЕНИЯ. Переходов из CLOSED
  НЕТ: повторный вход создаёт НОВОЕ вхождение (новый position_seq/
  position_id) — «position resurrection» в рамках того же вхождения
  невозможна (§6); resurrection после RESET невозможна по эпохе (§7).

Инвариант slot: число активных (status=OPEN) вхождений ∈ {0, 1} в v1
(PD-2 может разрешить >1 только вместе с INCREASED-семантикой
pyramid — тогда «активных вхождений» может быть несколько, а
`active_positions_count` считает их все; правило — решение владельца).

## 2. Ситуации жизненного цикла (полный перечень задачи §5)

| # | Ситуация | Условие | Результат | kind транзишна | Реестр |
|---|---|---|---|---|---|
| 1 | Создание позиции (entry open) | ENTRY_SIGNAL; verdict.allowed=True; slot FLAT; политика/данные полны | новое вхождение OPEN; qty/цена/направление — из политики+view | `OPENED` | ДА |
| 2 | Активация | немедленно в v1 DIRECT-режиме | OPENED = activation (отдельного pending-состояния нет; FILL-режим H.7.5 — DOWNSTREAM_INTEGRATION.md §4) | `OPENED` | ДА |
| 3 | Обновление (increase) | ENTRY при OPEN; PD-2=PYRAMID | qty увеличивается; avg_entry пересчитывается (avg-cost) | `INCREASED` | ДА |
| 4 | Обновление (decrease/partial close) | EXIT/политика частичного закрытия при OPEN; PD-5 enabled; доля/объём от владельца | remaining_qty ↓; realized_pnl += delta; avg_entry НЕ меняется | `DECREASED` | ДА |
| 5 | Полное закрытие | EXIT при OPEN (v1: полный остаток; PD-5 может определить иную политику) | remaining=0; realized_pnl финализируется; status CLOSED | `CLOSED` | ДА |
| 6 | Отказ операции (rejected operation) | EXIT при FLAT | диагностическая запись; состояние без изменений | `REJECTED_SIGNAL_WITHOUT_POSITION` | НЕТ (PD-17) |
| 7 | Отказ операции (entry при позиции) | ENTRY при OPEN; PD-2=DIAGNOSTIC_IGNORE/REJECT | диагностическая запись; состояние без изменений | `REJECTED_ENTRY_OPEN_POSITION` | НЕТ (PD-17) |
| 8 | Дубликат операции | decision_sha256 уже в реестре | `PositionStateError` (громкий отказ; зеркало RiskGateStateError) — альтернатива «тихая REJECTED_DUPLICATE» PD-17 | — (без записи, mirror H.7.2) | — |
| 9 | Неопределённая/неполная операция | цена/qty/направление недоступны (view без базиса, политика неполна) | диагностическая запись с reason из закрытого словаря; состояние без изменений; повтор допустим | `POSITION_DATA_UNAVAILABLE` | НЕТ |
| 10 | Невязка данных (binding) | view↔signal не совпали (epoch/state_version) | audit-only запись kind=`position_data_violation`; состояние без изменений; повтор допустим | (журнальный kind, не транзишн) | НЕТ |
| 11 | RESET при открытой позиции | ResetNotice | служебное закрытие вхождения; PnL-политика PD-11 (v1: без реализации, `pnl_unresolved=True`) | `RESET_CLEARING` | ДА |
| 12 | RESET при FLAT | ResetNotice | очистка мутабельного состояния; аудит сохранён; без транзишна закрытия | — (reset-наблюдение в журнале) | — |
| 13 | Протокольное нарушение | apply() при allowed=False; старая эпоха; устаревший RESET | `PositionStateError`; приостановка слоя до ResetNotice (P-24) | — | — |
| 14 | Дефект сборки элемента | инвариант транзишна нарушен (§4.2 DATA_CONTRACTS) | `PositionEvaluationError`; audit-only запись; дальнейшие элементы продолжаются | `position_evaluation_error` | НЕТ |

Замечания к строкам 6/7: EXIT-кандидат при FLAT — ШТАТНАЯ
диагностическая категория, НЕ ошибка [ФАКТ DC-7: «EXIT_SIGNAL при
отсутствующей позиции — не ошибка, а фиксируемая диагностическая
категория [ОТКРЫТО V-6]»]; рекомендации v1 — запись в журнал, ноль
действий (H.6.2 OPEN_DECISIONS V-6 recommendation). Строка 8:
вход «дубликат» в v1 не порождает записи (mirror повтор-финальных
H.7.2) — финальное слово PD-17.

## 3. Стражи конвейера apply() (порядок обязателен)

Порядок стражей — зеркало канонического порядка H.7.2.3 (там:
SignalRecord → словарь → guard-ы → класс A → класс B → ветвление;
здесь — вход слоя):

```
1. Структурная валидация входа (класс A-аналог):
   типы/поля DC-5 и DC-6; self-hash signal_sha256/verdict_sha256;
   signal_kind ∈ {ENTRY_SIGNAL, EXIT_SIGNAL} (NO_SIGNAL/ERROR_SIGNAL
   вердиктов не создают — §13 H.7.2; их появление — протокольный
   дефект glue → PositionInputError);
   сбой → PositionInputError; НОЛЬ побочных эффектов.
2. Связка пары: verdict.signal_sha256 == signal.signal_sha256;
   verdict.decision_sha256 == signal.decision_sha256; identity-поля
   (rid/run/instrument/epoch/state_version) совпадают; verdict.signal_kind
   == signal.signal_kind (инвариант §2.3.13 H.7.2).
   сбой → PositionStateError (протокол; зеркало защиты глубины
   Reader events.py:149-176 — конверт/содержимое).
   ПРИМЕЧАНИЕ: H.7.2 относит связку signal↔verdict к своим стражам;
   VPM перепроверяет как защиту глубины (Reader-прецедент), не
   переоценивая риск.
3. Протокол применения: verdict.allowed == True ИНАЧЕ
   PositionStateError [ФАКТ DC-7].
4. Guard-ы состояния: (a) stream_epoch ≥ floor экземпляра (иначе
   PositionStateError — запись старой эпохи; N-14; зеркала S-3 и
   RiskGate шаг 3); (b) decision_sha256 не в реестре применённых
   (иначе PositionStateError — дубликат, строка 8).
5. Проверка связки MarketDataView (класс B-аналог): view обязателен
   для state-changing kinds; view.stream_epoch == signal.stream_epoch
   И view.state_version == signal.state_version_after; невязка →
   audit-only `position_data_violation`, транзишна нет, реестр не
   занимается, повтор допустим (mirror ERROR H.7.2.3).
6. Ветвление по signal_kind:
   EXIT_SIGNAL → строки 5/6/4/11 (FLAT/OPEN/data);
   ENTRY_SIGNAL → строки 7/1/3/9 (OPEN/policy/data).
   Диагностические исходы (строки 6/7/9) — запись журнала + возврат
   транзишна-диагностики; БЕЗ изменения состояния.
7. Сборка и применение транзишна: инварианты §4.2 DATA_CONTRACTS;
   сбой сборки → PositionEvaluationError (audit-only, без мутаций).
8. Фиксация: append записи журнала; state-changing kind → реестр
   += (rid, stream_epoch, decision_sha256) → transition_sha256;
   возврат frozen PositionTransition.
```

Инвариант побочных эффектов: отказ-исключение на шагах 1–4 не
производит НИКАКИХ мутаций (реестры, журнал, floor неизменны —
прецедент SignalInterpreter.interpret [ФАКТ]); диагностические
исходы шагов 5–6 пишут ТОЛЬКО audit-запись и не занимают реестр
(PD-17); мутации состояния возможны только на шаге 8 и только для
state-changing kinds.

## 4. Порядок оценки групп политики при ветвлении (детализация)

ENTRY при OPEN: политика PD-2 применяется ДО проверки данных (нет
смысла запрашивать qty для diagnostic-ignore) → диагностический
выход. ENTRY при FLAT: direction_policy → quantity_policy →
price_basis: НЕТ значения по любой ступени → `POSITION_DATA_UNAVAILABLE`
с соответствующим reason (PD-15) — порядок проверки ступеней
фиксирован (direction → quantity → price) для детерминизма
диагностики (N-23).

EXIT при OPEN: partial_close_policy (PD-5) определяет объём закрытия
(v1: весь remaining) → price_basis → fees: недоступность цены —
`POSITION_DATA_UNAVAILABLE` (ПРИМЕЧАНИЕ: EXIT-кандидат при этом
«теряется» для закрытия — он останется в журнале как диагностика;
повтор невозможен — decision одноразовый upstream. Это осознанное
fail-closed следствие: закрытие без надёжной цены НЕ выполняется
(«не превращать missing в сделку по нулевой цене»); альтернативу
«закрыть по последней известной цене» фиксирует PD-15 для владельца).

RESET при OPEN (строка 11): reset_clearing_policy (PD-11): v1
WITHOUT_REALIZATION — вхождение закрывается, realized_pnl НЕ
меняется, `pnl_unresolved=True` (никакой синтетической оценки);
MARK_REALIZATION — владелец явно разрешает оценку по переданной
mark-оценке ResetNotice-обработки (механизм передачи — glue).

## 5. Повторы, частичное закрытие, «uncertain» — согласование с задачей §5

* «Repeated partial close»: повтор того же decision_sha256 → строка 8
  (StateError); НОВОЕ решение с той же долей → штатный DECREASED
  (реестр по decision, не по qty) — двойного учёта нет: каждый
  DECREASED уменьшает remaining и добавляет realized_delta ровно
  один раз (инвариант §4.2).
* «Uncertain/incomplete operation»: два механизма — (a)
  POSITION_DATA_UNAVAILABLE (данные владельца недоступны; повтор
  допустим), (b) pending-операции FILL-режима H.7.5 (вне v1;
  DOWNSTREAM_INTEGRATION.md §4; RESET отменяет незавершённые
  виртуальные ордера служебной записью [ФАКТ DC-8]).
* «Terminal position state»: CLOSED терминален; учётные агрегаты
  (cumulative PnL, consecutive-счётчик) считаются ПО ЗАКРЫТЫМ
  вхождениям эпохи из мутабельного списка закрытых (пересчитываемого
  из журнала; PD-14 определяет включение partial-закрытий).

## 6. Что НЕ входит в жизненный цикл v1

Ордероподобные состояния (CREATED/ACCEPTED/REJECTED/CANCELLED
VirtualOrder), тайминг исполнения, удержание pending-fills — домен
H.7.5 (DC-8 [ФАКТ; N-12]); VPM v1 не содержит их и не резервирует
поля «под ордер» (чистое расширение впоследствии через отдельный
контракт fill→transition, DOWNSTREAM_INTEGRATION.md §4). Никаких
«ожидающих подтверждения» позиций в DIRECT-режиме: транзишн атомарен
в рамках вызова apply() (однопоточная детерминированная топология —
§6 DOWNSTREAM_ARCHITECTURE.md [ФАКТ документа]).

## 7. RESET и lifecycle (сводка; полная модель — IDEMPOTENCY_REPLAY_AND_RESET.md)

1. ResetNotice → (если OPEN) `RESET_CLEARING` → slot FLAT; вхождение
   остаётся в журнале как закрытое (closed_by=RESET_CLEARING,
   pnl_unresolved по PD-11) — история НЕ стирается [ФАКТ DC-2(б),
   DC-7].
2. Мутабельное состояние экземпляра (реестры, счётчики, список
   закрытых эпохи, watermark) очищается; новые ключи включают
   stream_epoch_after (N-14) — записи старой эпохи структурно
   недостижимы [ФАКТ DC-2(в)].
3. Реестр применённых эпохи очищается: решения НОВОЙ эпохи
   обрабатываются с чистого листа (decision_sha256 старой эпохи не
   может коллидировать — floor-страж отклоняет старые записи).
4. При RESET во время «неполной операции» (диагностические исходы):
   RESET их не «доигрывает» — диагностические записи уже в журнале,
   повтор того же решения после RESET отклоняется floor-стражем
   (старая эпоха).
5. Новый прогон экземпляра (reinitialize/activate владельцем —
   lifecycle-граница §5.3 DOWNSTREAM_ARCHITECTURE.md) продолжает
   НОВУЮ эпоху; доступ к позициям старой эпохи — ТОЛЬКО через журнал
   (append-only), не через активное состояние.
