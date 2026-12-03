# SAMSUNG V4 — STAGE H.7.3.1
# IDEMPOTENCY_REPLAY_AND_RESET — ИДЕМПОТЕНТНОСТЬ, ПОВТОРЫ, RESET

**Дата:** 2026-12-02 (редакция H.7.3.1 — Architecture Decision
Resolution & Consistency Finalization; DOCUMENTATION ONLY).
**База:** `1237f7e62176250809e82dee9fe887dfb92bdfdd`.
**Статус:** реализует РЕШЁННЫЕ решения владельца PD-13/PD-17/PD-20
(протокол — `H7_3_1_OWNER_DECISIONS.md`). Прецеденты [ФАКТ]: P-19
(реестр (instance, epoch, event_id) H.6), реестр Reader'а по
decision_sha256 с очисткой при RESET (reader.py:979-996),
идемпотентность финальных вердиктов H.7.2.3, DC-2 правила (а)(б)(в),
DC-7 RESET_CLEARING. Протокол порядка/водяных знаков —
`EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md`.

---

## 1. Два реестра идемпотентности (PD-17 — RESOLVED)

### 1.1. State-registry (state-changing outcomes)

* Ключ: `(runtime_instance_id, stream_epoch, decision_sha256)`.
* Занимают ТОЛЬКО успешные state-changing переходы {OPENED, CLOSED,
  RESET_CLEARING} — «ошибочная операция, не изменившая состояние,
  не занимает успешный idempotency slot» (PD-17).
* Повтор уже обработанного state-changing решения →
  **`PositionStateError`** (детерминированный громкий отказ; зеркало
  H7.2.3 RiskGateStateError — решение владельца: «использовать
  согласованную ошибку PositionStateError, если это соответствует
  принятому контракту» — соответствует). Повторная подача НЕ меняет
  состояние повторно.
* Проверка реестра — ДО мутации (шаг 4 стражей; PD-17: «все проверки
  до мутации состояния и записи успешного перехода»).

### 1.2. Diagnostic dedup registry (diagnostic/no-op outcomes)

* Ключ: `(runtime_instance_id, stream_epoch, decision_sha256,
  diagnostic_kind)` — детерминированный diagnostic deduplication
  key (PD-17).
* Первый приход (решение × вид диагностики) → журнальная запись.
  Повторная доставка ТОГО ЖЕ (решение × вид) → **no-op БЕЗ новой
  журнальной строки** (защита от «бесконечных одинаковых строк
  журнала» при повторной доставке одного события).
* Другой вид диагностики по тому же решению (например, сначала
  PRICE_UNAVAILABLE, после исправления — ENTRY_IGNORED…) → новый
  ключ → новая запись: диагностика не «пожизненно» привязана к
  решению; повтор после исправления данных допустим (PD-15).
* Реестры НЕ смешиваются (PD-17); оба очищаются при RESET (DC-2(а)
  [ФАКТ]); оба восстанавливаются replay (PD-13).
* `ENTRY_IGNORED_POSITION_OPEN` НЕ занимает state-changing slot
  (PD-17 явно) — только diagnostic dedup.

### 1.3. Ключи идемпотентности upstream (не переопределяются)

| Ключ | Слой | Что защищает |
|---|---|---|
| `event_id` | H.3 дедуп [ФАКТ] | повторное событие в экземпляре |
| `decision_sha256` (Reader) | H.7.0 реестр [ФАКТ] | повторная выдача элемента |
| `signal_sha256` (финальные вердикты) | H.7.2.3 [ФАКТ] | повторная проверка сигнала |
| `(rid, epoch_after)` (RESET) | H.7.0 [ФАКТ] | повторный RESET |
| `(rid, epoch, decision_sha256)` | **VPM state-registry** | двойное применение перехода |
| `(rid, epoch, decision_sha256, kind)` | **VPM diag dedup** | журнальные дубли диагностики |

`event_id` сам по себе НЕ ключ VPM (один event → максимум одно
решение; identity — decision_sha256; NO/ERROR вердиктов не создают
[ФАКТ §13 H.7.2.3]); event_id — provenance в каждом переходе.

## 2. Матрица повторов и конфликтных входов (задача §9; H.7.3.1)

| # | Ситуация | Поведение VPM |
|---|---|---|
| 1 | duplicate SignalRecord (тот же signal_sha256) | штатно отсечён upstream (Reader/RiskGate [ФАКТ]); glue-дефект доставки → связка-проверка шага 2: невязка → PositionStateError; повтор применённого → state-registry → PositionStateError |
| 2 | duplicate RiskVerdict | пара связывается по signal_sha256; «старый вердикт + новый сигнал» → невязка → PositionStateError |
| 3 | повтор event_id | дедуп H.3 [ФАКТ]; в VPM коллизий нет (ключ — decision_sha256) |
| 4 | duplicate ENTRY (повтор решения) | state-registry → PositionStateError (без новой записи; PD-17) |
| 5 | duplicate EXIT (повтор решения) | аналогично №4 |
| 6 | повторная подача уже проигнорированного ENTRY_IGNORED (при OPEN) | diag dedup: (решение × ENTRY_IGNORED_POSITION_OPEN) → no-op БЕЗ новой строки |
| 7 | out-of-order events | поток T-1 [ФАКТ]; PD-20: GAP_DETECTED/OUT_OF_ORDER → PositionStateError (advance-инвариант «confirmed+1») |
| 8 | replay after interruption | Reader.replay (курсоры/fingerprints [ФАКТ]) → VPM: recover(journal) — §4; до полного replay — UNRECOVERED fail-closed (PD-13) |
| 9 | RESET | §5 (ниже) |
| 10 | old-epoch events | epoch-страж (шаг 4а) → PositionStateError; события старой эпохи структурно недостижимы (N-14 [ФАКТ]) |
| 11 | conflicting input (невязка пары/хешей) | шаги 1–2 стражей: структурные дефекты → PositionInputError (ноль эффектов); протокольные → PositionStateError |
| 12 | incomplete state reconstruction | recover() до полной последовательности: UNRECOVERED; дыры подтверждений не «додумываются» — GAP_DETECTED при следующем advance (сплошной префикс не нарушается восстановлением) |

## 3. Предотвращение критических дефектов (задача §9)

* **duplicate position creation:** OPENED только при FLAT (PD-2) +
  state-registry; ENTRY при OPEN → ENTRY_IGNORED (никогда вторая
  позиция).
* **duplicate PnL realization:** realized_pnl_delta входит в
  CLOSED-переход, применяемый ровно один раз (state-registry);
  v1 без partial — Σ-инвариант тривиален (один член).
* **double closing:** первый CLOSED → терминальный статус; повтор
  решения → state-registry; новый EXIT при FLAT →
  EXIT_IGNORED_NO_POSITION (PD-18).
* **position resurrection после RESET:** (а) slot новой эпохи FLAT;
  (б) вхождения ключуются эпохой (PD-1: position_id включает
  stream_epoch); (в) epoch-страж; (г) CLEARED-вхождения терминальны
  и не переоткрываются. Реестры очищены (DC-2(а)), журнал сохранён
  (DC-2(б)) — «воскреснуть» из аудита состояние не может: аудит не
  источник состояния.
* **old events на новую эпоху:** epoch-страж + watermark'и новой
  эпохи (PD-20 §7).

## 4. Восстановление и replay (PD-13 — RESOLVED)

1. **v1-модель:** in-memory состояние + append-only PositionJournal;
   восстановление — ТОЛЬКО детерминированный replay; snapshot
   restoration — H.7.6 (не реализуется).
2. **Процедура recover(journal):** последовательное применение
   записей в record_index-порядке: state-changing переходы (с
   перепроверкой transition_sha256/record_sha256 и инвариантов)
   восстанавливают slot-состояния, агрегаты, ОБА watermark'а,
   state-registry; диагностические записи — diag dedup; завершение →
   запись `position_recovery_completed` (digest-якорь).
3. **Fail-closed перезапуск (PD-13: «нельзя притворяться, что
   состояние сохранилось»):** после создания manager находится в
   статусе `UNRECOVERED` — все apply()/advance()/снимки для
   восстановления состояния → `PositionStateError`; переход в
   рабочий статус — ТОЛЬКО успешный recover(). Исключение —
   конструирование на пустом журнале (новая сессия): статус
   RECOVERED_EMPTY (журнал пуст — нечего восстанавливать; никакой
   «памяти» нет по построению).
4. **Связка с upstream-replay:** glue восстанавливает конвейер
   (Reader.replay → Interpreter → RiskGate → VPM recover); уже
   применённые решения повторно НЕ применяются (state-registry
   восстановлен); идемпотентная стыковка без двойного учёта.
5. **Детерминизм:** replay без часов/сети/случайности (N-23);
   digest(journal) до/после — бит-в-бит совпадает (контроль).
6. **Недостроенный replay:** дыры подтверждений остаются дырами
   (GAP_DETECTED на следующем advance); недостающие upstream-записи
   — задача восстановления glue, не VPM.

## 5. RESET — модель VPM (задача §10; PD-11/PD-20)

### 5.1. Что означает RESET

ResetNotice (DC-2 [ФАКТ]) — единственный управляющий элемент VPM.
Обязательства downstream [ФАКТ DC-2 (а)(б)(в)]:

1. **(а)** Очистить ВСЁ мутабельное состояние экземпляра:
   state-registry, diag dedup registry, счётчики (period_pnl,
   streak), slot-состояние, ОБА watermark'а → (epoch_after, 0).
2. **(б)** Append-only аудит сохраняется: журнал НЕ очищается;
   RESET-факт — запись `position_reset_observation` + (при OPEN)
   переход RESET_CLEARING с полным pre-reset снимком вхождения.
3. **(в)** Новые ключи включают stream_epoch_after (N-14).

### 5.2. Судьба открытых позиций (PD-11 — без фиктивного закрытия)

* Открытая позиция НЕ переживает RESET и НЕ закрывается «фиктивно»:
  служебный переход RESET_CLEARING: exit_price=None; fees_amount=None;
  realized_pnl_delta=None; pnl_unresolved=True; статус вхождения →
  **CLEARED** (не «обычная закрытая сделка» — PD-11); slot → FLAT.
* Никакой искусственной execution price, фиктивной комиссии,
  вымышленного realized PnL (все поля None, не ноль).
* Диагностическая информация о незавершённой позиции сохраняется в
  payload (remaining_qty, avg_entry_price, direction, opened-якоря,
  родословная, provenance входа) — навсегда (append-only).
* Статистика: RESET_CLEARING не входит в streak (UNCHANGED) и не
  меняет period_pnl (§4 ACCOUNTING); RiskContext новой эпохи — с
  нуля (FLAT-истина; PNL_UNRESOLVED_PRESENT в completeness-диагностике).
* «Очистка реестра ≠ удаление позиций/истории» (задача §10):
  удаляется ТОЛЬКО мутабельное оперативное состояние; immutable
  история — журнал + будущий Ledger (DC-9); «архив» как отдельное
  хранилище не создаётся.

### 5.3. Межслойная согласованность RESET

| Слой | RESET-поведение [ФАКТ] | Согласование |
|---|---|---|
| H.3 | RESET_REQUESTED: состояние сброшено, epoch+1, state_version продолжает монотонно [ФАКТ instance.py:375-381] | первый advance новой эпохи — по сквозной монотонности версии (PD-20 §7 примечание) |
| H.6 | decide(kind="reset") → запись reset | источник DC-2 |
| H.7.0 Reader | очистка реестров экземпляра; floor=epoch_after; журнал сохранён | зеркально VPM |
| H.7.1 Interpreter | очистка реестра сигналов; аудит сохранён | зеркально |
| H.7.2 Risk Gate | очистка реестров; floor; повтор → no-op+audit; устаревший → StateError | VPM зеркалит оба |
| H.7.3 VPM | §5.1–5.2 | — |
| H.7.4 Ledger | record_reset; аудит не очищается [ФАКТ DC-9] | сверка digest после RESET |

### 5.4. RESET во время «неполной операции»

Атомарность apply() (шаги 0–9 без прерываний; однопоточная
топология [ФАКТ]) исключает RESET «в середине» операции: ResetNotice
— следующий элемент потока. Диагностические незавершённости не
«доигрываются»: повтор того же решения после RESET отклоняется
epoch-стражем (чужая эпоха). Для будущего FILL-режима H.7.5: RESET
отменяет незавершённые ордера служебной записью [ФАКТ DC-8].

### 5.5. Повторные/устаревшие RESET

* Повтор (rid, stream_epoch_after): штатно исключён Reader'ом
  [ФАКТ]; защита глубины VPM — no-op + `position_reset_observation`.
* Устаревший (epoch_after ≤ floor): `PositionStateError` (зеркало
  H.7.2.3).
* RESET неизвестного rid: `PositionInputError` (не угадывает
  identity; Reader требует binding [ФАКТ]).

## 6. Детерминизм (N-23)

Все правила детерминированы: исходы зависят только от (политика,
входы, состояние); повтор прогона → бит-в-бит состояние и журнал;
матрица §2 полна — каждой ситуации один детерминированный исход;
никаких часов/сети/случайности (запрещены AST-гейтами [ФАКТ]).
