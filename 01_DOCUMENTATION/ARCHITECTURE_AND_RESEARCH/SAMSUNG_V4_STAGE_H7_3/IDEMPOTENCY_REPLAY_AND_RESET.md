# SAMSUNG V4 — STAGE H.7.3.4
# IDEMPOTENCY_REPLAY_AND_RESET — ИДЕМПОТЕНТНОСТЬ, ПОВТОРЫ, RESET

**Дата:** 2026-12-02 (редакция H.7.3.4 — RESET / Snapshot-Restore / VPM
Recovery Consistency; DOCUMENTATION ONLY).
**База:** `b8d7314d3ba01ba9b75c13edab6058009bc73b7f` (H.7.3.3).
**Статус:** реализует РЕШЁННЫЕ решения владельца PD-13/PD-17/PD-20
с коррекциями H.7.3.3 (CORRECTION-1/2/3). Прецеденты [ФАКТ]: P-19,
реестр Reader'а по decision_sha256 с очисткой при RESET
(reader.py:979-996), идемпотентность финальных вердиктов H.7.2.3,
DC-2 правила (а)(б)(в), DC-7 RESET_CLEARING. Протокол порядка/
watermark'ов/baseline — `EVENT_ORDERING_AND_FRESHNESS_PROTOCOL.md`.

---

## 1. Два реестра идемпотентности (PD-17)

### 1.1. State-registry (state-changing outcomes)

* Ключ: `(runtime_instance_id, stream_epoch, decision_sha256)`.
* Занимают ТОЛЬКО успешные state-changing переходы {OPENED, CLOSED,
  RESET_CLEARING} (RESET_CLEARING — по якорю ResetNotice:
  synthetic decision-ключ `canonical_sha256({rid, epoch_after,
  "reset_clearing"})` — детерминированный, replay-стабильный).
* Повтор уже обработанного state-changing решения →
  **`PositionStateError`** (PD-17; зеркало H7.2.3
  RiskGateStateError). Повторная подача НЕ меняет состояние.
* Проверка реестра — ДО мутации (шаг 4 стражей).

### 1.2. Diagnostic dedup registry (diagnostic/no-op outcomes)

* Ключ: `(runtime_instance_id, stream_epoch, decision_sha256,
  diagnostic_kind)` — детерминированный diagnostic deduplication
  key (PD-17).
* Первый приход (решение × вид) → журнальная запись; повторная
  доставка ТОГО ЖЕ (решение × вид) → **no-op БЕЗ новой строки**.
* Другой вид диагностики по тому же решению → новый ключ → новая
  запись (повтор после исправления данных допустим — PD-15).
* Реестры НЕ смешиваются; оба очищаются при RESET (DC-2(а) [ФАКТ]);
  оба восстанавливаются replay (PD-13).
* `ENTRY_IGNORED_POSITION_OPEN` НЕ занимает state-changing slot.

### 1.3. Ключи идемпотентности upstream (не переопределяются)

| Ключ | Слой | Что защищает |
|---|---|---|
| `event_id` | H.3 дедуп [ФАКТ] | повторное событие в экземпляре |
| `decision_sha256` (Reader) | H.7.0 [ФАКТ] | повторная выдача элемента |
| `signal_sha256` (финальные вердикты) | H.7.2.3 [ФАКТ] | повторная проверка |
| `(rid, epoch_after)` (RESET) | H.7.0 [ФАКТ] | повторный RESET |
| `(rid, epoch, decision_sha256)` | **VPM state-registry** | двойное применение перехода |
| `(rid, epoch, decision_sha256, kind)` | **VPM diag dedup** | журнальные дубли диагностики |
| `(rid, epoch, v)` advance-подтверждение | **VPM confirmed-watermark** | повторная доставка подтверждения — идемпотентный no-op (протокол §5 F-2); первое событие эпохи == A+2 (CORRECTION-1) |

## 2. Матрица повторов и конфликтных входов (H.7.3.2)

| # | Ситуация | Поведение VPM |
|---|---|---|
| 1 | duplicate SignalRecord | штатно отсечён upstream; glue-дефект → связка-проверка → StateError; повтор применённого → state-registry → StateError |
| 2 | duplicate RiskVerdict | пара связывается по signal_sha256; невязка → StateError |
| 3 | повтор event_id | дедуп H.3 [ФАКТ]; в VPM коллизий нет (ключ — decision_sha256) |
| 4 | duplicate ENTRY (повтор решения) | state-registry → PositionStateError (без новой записи) |
| 5 | duplicate EXIT (повтор решения) | аналогично №4 |
| 6 | повторная подача уже проигнорированного ENTRY_IGNORED | diag dedup → no-op БЕЗ новой строки |
| 7 | out-of-order events | поток T-1 [ФАКТ]; PD-20: первое событие эпохи обязан быть A+2 (CORRECTION-1); далее advance v > confirmed+1 → GAP_DETECTED (StateError); v ≤ confirmed → идемпотентный no-op (повтор доставки); чужая эпоха → EPOCH_MISMATCH |
| 8 | replay after interruption | Reader.replay → VPM recover() (§4); до полного replay — UNRECOVERED |
| 9 | RESET | §5 |
| 10 | old-epoch events после RESET | epoch-страж → StateError; подтверждений старой эпохи не существует (watermark новой эпохи) |
| 11 | conflicting input (невязка пары/хешей) | шаги 1–2 стражей: структурные → InputError (ноль эффектов); протокольные → StateError |
| 12 | incomplete state reconstruction | UNRECOVERED; дыры не «додумываются» → GAP_DETECTED при следующем advance |
| 13 | повторный RESET (rid, epoch_after) | no-op + position_reset_observation (защита глубины; Reader выдаёт RESET один раз [ФАКТ reader.py:956-960]) |
| 14 | устаревший ResetNotice (epoch_after ≤ текущей) | PositionStateError (EPOCH_MISMATCH) |
| 15 | RESET «вперёд» (epoch_after ≥ текущей+2) | PositionStateError (EPOCH_MISMATCH; смежность +1 обязательна — протокол §1.3.5) |
| 16 | api-RESET без state_version_after | BASELINE_UNRESOLVED: экземпляр заблокирован (advance/apply → StateError) до RESET с якорем или recover (протокол §1.4) |

## 3. Предотвращение критических дефектов

* **duplicate position creation:** OPENED только при FLAT (PD-2) +
  state-registry; ENTRY при OPEN → ENTRY_IGNORED.
* **duplicate PnL realization:** realized_pnl_delta входит в
  CLOSED-переход, применяемый ровно один раз; v1 без partial.
* **double fee accounting (CORRECTION-3):** entry fee начисляется
  РОВНО один раз (OPENED: accrued_entry_fee := entry; fees_paid_total
  := entry) и вычитается РОВНО один раз (CLOSED: gross − accrued −
  exit; accrued → 0; fees_paid_total += exit → == entry+exit,
  СОХРАНЯЕТ обе); повторное применение CLOSED невозможно
  (state-registry + терминальность); fees_paid_total монотонна и
  восстанавливается replay/recover бит-в-бит (§4); RESET_CLEARING
  не добавляет и не удаляет комиссии (без двойного списания).
* **double closing:** первый CLOSED → терминальный статус; повтор
  решения → state-registry; новый EXIT при FLAT →
  EXIT_IGNORED_NO_POSITION.
* **position resurrection после RESET:** slot новой эпохи FLAT;
  вхождения ключуются эпохой (PD-1); epoch-страж; CLEARED
  терминален. Реестры очищены, журнал сохранён — аудит не источник
  состояния.
* **old events на новую эпоху:** epoch-страж + watermark'и/baseline
  новой эпохи.
* **ложное подтверждение префикса:** сплошность от baseline (GAP
  только при v > confirmed+1; повтор — no-op, не «продвижение»);
  RESET не обходит контроль (смена эпох только через валидный
  ResetNotice; протокол §1.5.4).

## 4. Восстановление и replay (PD-13)

1. **v1-модель:** in-memory + append-only PositionJournal;
   восстановление — ТОЛЬКО детерминированный replay; snapshot
   restoration — H.7.6.
2. **Процедура recover(journal):** последовательное применение
   записей в record_index-порядке: state-changing переходы (с
   перепроверкой transition_sha256/record_sha256 и инвариантов)
   восстанавливают slot-состояния (вкл. accrued_entry_fee и
   fees_paid_total — CORRECTION-3), агрегаты, ОБА watermark'а
   (НЕЗАВИСИМО — приравнивание applied←confirmed запрещено),
   **reset_version_anchor** (из on_reset-записей: A =
   notice.state_version_after; CORRECTION-1) и статус эпохи
   OPEN/подтверждено, state-registry; диагностические записи — diag
   dedup; RESET-записи — смена эпох по правилам §5. Подтверждённые
   OPENED/CLOSED/RESET_CLEARING НЕ применяются повторно
   (state-registry + терминальность). Восстановление — ТОЛЬКО из
   СВОЕГО append-only PositionJournal: H3 snapshot не является
   источником или доказательством восстановления VPM, а
   execution_trace() H.3 не является заменой PositionJournal
   (разделение ответственности — протокол
   H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL §6). После RECOVERED
   возобновление доставки — только после ЯВНОЙ активации H3
   (restore оставляет INITIALIZED — явный start()/activate() →
   подтверждённый ACTIVE [L-2/L-6]) и RECOVERY_CONSISTENCY gate
   (§2 протокола; успех — RECOVERY_CONSISTENCY_PASSED;
   RECOVERED ≠ PASSED): identity; epoch; H3 restored state_version ==
   confirmed РОВНО (J < K и K < J — BLOCK без автоподгонки;
   противоречие/недоступность данных → RECOVERY_CONSISTENCY_UNPROVEN,
   fail-closed). Матрица сценариев —
   H7_3_4_RECOVERY_SCENARIO_MATRIX.md (R1…R18). Завершение →
   position_recovery_completed (digest-якорь).
3. **Replay нескольких эпох (§8 ТЗ):** журнал содержит все эпохи
   подряд; replay обрабатывает их в порядке записей: каждая
   on_reset-запись переключает эпоху (baseline/watermark'и), каждая
   transition-запись применяется в контексте своей эпохи; итоговое
   состояние == состояние до перезапуска бит-в-бит (N-23).
4. **Replay с отсутствующим фрагментом (§8 ТЗ):** дефект журнала
   (record_index-дыра / hash-невязка) → recover() →
   PositionStateError; статус UNRECOVERED (fail-closed); VPM НЕ
   восстанавливает состояние частично и НЕ «додумывает» дыры.
5. **Перезапуск при неполном журнале:** UNRECOVERED до успешного
   recover(); все apply/advance → StateError; контексты не строятся
   (PD-13: «нельзя притворяться, что состояние сохранилось»).
6. **Связка с upstream-replay:** glue восстанавливает конвейер
   (Reader.replay → Interpreter → RiskGate → VPM recover); уже
   применённые решения повторно НЕ применяются (state-registry
   восстановлен).
7. **Детерминизм:** replay без часов/сети/случайности (N-23);
   digest(journal) до/после — бит-в-бит совпадает.

## 5. RESET — модель VPM (PD-11/PD-20; baseline-модель H.7.3.2)

### 5.1. Что означает RESET

ResetNotice (DC-2 [ФАКТ]) — единственный управляющий элемент VPM.
Обязательства DC-2 (а)(б)(в) [ФАКТ]:

1. **(а)** Очистить ВСЁ мутабельное состояние: state-registry, diag
   dedup, счётчики (period_pnl, streak), slot-состояние, ОБА
   watermark'а (confirmed → "OPEN"; applied → None);
   reset_version_anchor = notice.state_version_after (BASELINE_UNRESOLVED
   при None — CORRECTION-1: якорь = версия самого сброса; первое
   обычное событие эпохи == A+2 ТОЛЬКО в сценарии A — H.7.3.4).
2. **(б)** Append-only аудит сохраняется: журнал НЕ очищается;
   RESET-факт — position_reset_observation + (при OPEN)
   RESET_CLEARING с pre-reset снимком (вкл. accrued_entry_fee —
   sunk cost).
3. **(в)** Новые ключи включают stream_epoch_after (N-14).

### 5.2. Судьба открытых позиций (PD-11)

Без фиктивного закрытия: RESET_CLEARING (exit_price=None;
fees_amount=None; realized_pnl_delta=None; pnl_unresolved=True;
статус CLEARED); pre-reset снимок в payload навсегда; period_pnl/
streak не меняются; RiskContext новой эпохи — с нуля
(PNL_UNRESOLVED_PRESENT в completeness).

### 5.3. Сценарии RESET/replay (§8 ТЗ — полная матрица)

| # | Сценарий | Поведение | Защита от |
|---|---|---|---|
| S-1 | RESET при OPEN | RESET_CLEARING → CLEARED; baseline/watermark'и новой эпохи; pre-reset снимок; аудит сохранён | фиктивный PnL; потеря истории |
| S-2 | RESET при FLAT | только position_reset_observation; очистка состояния; baseline/watermark'и | — |
| S-3 | Повторный RESET (та же эпоха) | no-op + observation | двойная очистка/двойной RESET_CLEARING |
| S-4 | RESET при незавершённом диагностическом отказе (например, цена отклонена, retry ожидается) | RESET_CLEARING при OPEN (позиция сбрасывается); повтор того же решения после RESET → epoch-страж → StateError (диагностика НЕ «доигрывается») | повторное начисление/воскрешение |
| S-5 | RESET после успешного CLOSED | CLOSED-вхождение остаётся в истории (терминальное, эпохи закрытия); статистика старой эпохи — в журнале; новая эпоха — с нуля | смешение эпох PnL |
| S-6 | RESET после нескольких событий одной эпохи | все подтверждения/переходы — в журнале; watermark'и новой эпохи от baseline; события старой эпохи далее отклоняются | ложный префикс |
| S-7 | Replay журнала с несколькими эпохами | §4.3: последовательная обработка on_reset/transition записей; бит-в-бит | потеря эпох |
| S-8 | Replay с отсутствующим фрагментом | §4.4: StateError; UNRECOVERED | частичное «восстановление» |
| S-9 | Повторное получение старого события после RESET | epoch-страж → StateError (EPOCH_MISMATCH); advance старой эпохи не подтверждает ничего | воскресение позиции/ложный префикс |
| S-10 | Перезапуск при неполном журнале | §4.5: UNRECOVERED; все операции → StateError; fees_paid_total восстанавливается только из полного журнала | «притворное» состояние |
| S-12 | Snapshot/restore после событий новой эпохи (сценарий B) | следующий event == K+1 от ВОССТАНОВЛЕННОГО watermark (K == J строго; гейт C-1…C-10 → RECOVERY_CONSISTENCY_PASSED; явный start() до ACTIVE — restore сам НЕ активирует); НЕ A+2 | автоперескок/автооткат watermark (R5/R6); событие без ACTIVE (R17/R18) |
| S-13 | Повторный RESET той же эпохи с другим якорем | CONFLICTING_RESET → PositionStateError (F-11/R13) | «мягкий» no-op по эпохе без проверки якоря |
| S-14 | Дубль последнего event после recovery | идемпотентный no-op (F-2); H3 сам отклоняет дубли (курсоры verbatim [S-5]) | повторный apply через реестр |
| S-15 | Гейт согласованности невыполним (данные недоступны) | RECOVERY_CONSISTENCY_UNPROVEN — доставка запрещена (F-12/R14) | продолжение «по умолчанию» |
| S-16 | restore успешен, start() не выполнен / неуспешен | событие отклоняется InvalidLifecycleTransition (instance.py:405-407; lifecycle.py:13); статус не меняется (R17/R18) | скрытая активация |
| S-11 | api-RESET без state_version_after | BASELINE_UNRESOLVED (fail-closed) до RESET с якорем/recover | произвольный baseline/GAP-риск |

Ни один сценарий не приводит к: восстановлению старой позиции;
двойному закрытию; двойному учёту комиссии; повторному начислению
PnL; ложному подтверждению префикса; принятию устаревшей цены;
пропуску реального разрыва (сплошность от baseline; GAP при
v > confirmed+1).

### 5.4. Межслойная согласованность RESET

| Слой | RESET-поведение [ФАКТ] | Согласование |
|---|---|---|
| H.3 | RESET: состояние сброшено, epoch+1, state_version монотонно (+1; event/api); далее ОБЯЗАТЕЛЬНЫЙ initialize() — version+1, эпоха сохранена [ФАКТ instance.py:307-311,375-381,575-596; lifecycle.py:33-34/70-71] | reset_version_anchor = state_version_after (A); первое обычное событие эпохи == A+2 ТОЛЬКО в сценарии A (CORRECTION-1; протокол §1.3; H.7.3.4) |
| H.6 | decide(kind="reset") → reset_record (state_version_after, stream_epoch_after) [ФАКТ decision_journal.py:84-106] | якорь сохраняется при replay |
| H.7.0 Reader | очистка реестров; floor=epoch_after; журнал сохранён; повторный RESET не выдаётся [ФАКТ] | VPM зеркалит |
| H.7.1/H.7.2 | очистка реестров; floor; повтор → no-op+audit; устаревший → StateError | VPM зеркалит |
| H.7.3 VPM | §5.1–5.3 | — |
| H.7.4 Ledger | record_reset; аудит не очищается [ФАКТ DC-9] | сверка digest после RESET |

### 5.5. RESET во время «неполной операции»

Атомарность apply() (шаги 0–9 без прерываний) исключает RESET
«в середине»: ResetNotice — следующий элемент потока. Для будущего
FILL-режима H.7.5: RESET отменяет незавершённые ордера служебной
записью [ФАКТ DC-8].

## 6. Детерминизм (N-23)

Все правила детерминированы: исходы зависят только от (политика,
входы, состояние); повтор прогона → бит-в-бит состояние и журнал;
матрица §2 полна; никаких часов/сети/случайности (AST-гейты [ФАКТ]).
