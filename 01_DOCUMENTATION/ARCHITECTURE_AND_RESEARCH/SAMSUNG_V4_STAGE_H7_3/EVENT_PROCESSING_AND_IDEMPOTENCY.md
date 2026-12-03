# SAMSUNG V4 — STAGE H.7.3
# EVENT_PROCESSING_AND_IDEMPOTENCY — ОБРАБОТКА СОБЫТИЙ И ИДЕМПОТЕНТНОСТЬ

**Дата:** 2026-12-03. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**Решения:** PD-17 (два реестра), PD-19 (хеши/аудит), PD-20
(строгая per-event модель; advance-only; якорная модель) — RESOLVED,
приняты как действующие; CORRECTION-1/CORRECTION-2 — приняты.

---

## 1. Идентификаторы событий и производных фактов

| Идентификатор | Слой | Роль в H.7.3 |
|---|---|---|
| `event_id` | H.3 RuntimeEvent | провенанс события; участвует в якорях и причинности цены SAME_EVENT_LATER_POINT |
| `sequence_number` | H.3 | монотонный номер в потоке; причинность LATER_EVENT (`sequence_number > S.sequence_number`) |
| `stream_epoch` | H.3 | эпоха потока; +1 на каждом RESET; входит во все ключи нового состояния (N-14) |
| `state_version_after` | H.3 → DispatchOutcome → DC-1 → DC-5 (P-20, verbatim) | якорь версии состояния события; основа F-1 и водяных знаков |
| `decision_sha256` | H.6 | ключ state-реестра H.7.3 (PD-17) |
| `signal_sha256` | H.7.1 | ключ связки пары (DC-5, DC-6); ключ реестра Risk Gate; родословная |
| `verdict_sha256` | H.7.2 | родословная перехода |
| `transition_sha256` | H.7.3 | identity перехода (canonical payload без самого хеша и без processing_timestamp — PD-19) |
| `position_id` | H.7.3 | identity позиции (PD-1) |
| `record_sha256` | журналы | identity записи журнала (без processing_timestamp — V-9=B) |

## 2. Последовательность обработки: канонические 10 шагов

```
Шаг 1   glue: получение SignalRecord S (элемент потока H.7.0)
Шаг 2   glue: структурная валидация S (DC-5; self-хеш; signal_kind)
Шаг 3   glue: vpm.advance(rid, S.stream_epoch, S.state_version_after)
        — ЕДИНСТВЕННОЕ подтверждение события (первое событие эпохи:
          v == A+2 в сценарии A; далее v == confirmed+1; сценарий B —
          K+1 от восстановленного watermark; повтор — no-op)
Шаг 4   glue: проверка confirmed == (S.stream_epoch, S.state_version_after)
        РОВНО (выполняется по построению после шага 3); иначе —
        нарушение протокола glue, контекст не строится
Шаг 5   адаптер: RiskContext (F-1 СТРОГО; только после подтверждения
        префикса) → risk_gate.check(signal, context) → RiskVerdict
Шаг 6   verdict.allowed == False → позиционных изменений нет
        (отказ аудируется Ledger'ом); событие уже подтверждено (шаг 3)
Шаг 7   verdict.allowed == True: glue получает ExecutionPrice у
        доверенного provider → vpm.apply(signal, verdict,
        execution_price, view, ts): guards 0–9
Шаг 8   apply внутри: переход или диагностический исход
Шаг 9   успешный state-changing переход → applied_watermark :=
        (S.epoch, S.state_version_after) РОВНО НА ЭТОМ ШАГЕ
        (внутри apply; диагностические исходы applied НЕ двигают)
Шаг 10  инвариантность водяных знаков (applied ≤ confirmed);
        событие S подтверждено РОВНО ОДИН РАЗ (шаг 3; повторный
        advance — no-op); следующий сигнал — с шага 1
```

Четыре независимых понятия (без цикличности): **A** подтверждение
события (advance); **B** причинная валидность ExecutionPrice (по
якорям сигнала); **C** подтверждение обработки ТЕКУЩЕГО сигнала
(тот же advance(S) до контекста); **D** применение перехода
(applied_watermark — только внутри успешного state-changing
apply()).

## 3. Водяные знаки и якорная модель (per-instance состояние VPM)

```
confirmed_watermark:  (stream_epoch, state_version) | "OPEN"
    — якорь последнего ПОДТВЕРЖДЁННОГО события текущей эпохи;
      "OPEN" = эпоха открыта (RESET подтверждён), но ни одно
      обычное событие ещё не подтверждено
applied_watermark:    (stream_epoch, state_version) | None
    — якорь последнего события с успешным state-changing переходом
reset_version_anchor: int | None
    — A = ResetNotice.state_version_after (версия САМОГО СБРОСА);
      None только при недоступности якоря (BASELINE_UNRESOLVED)
```

Инварианты:
* I-1: `applied ≤ confirmed` всегда.
* I-2: непрерывность от A+2 (сценарий A) / от восстановленного
  watermark (сценарий B) / нижняя граница v ≥ 2 для bootstrap
  эпохи 1.
* I-3: событие подтверждается РОВНО ОДИН РАЗ.
* I-4: applied движется ТОЛЬКО успешным state-changing переходом.
* I-5: водяные знаки/якорь восстанавливаются бит-в-бит из журнала.
* I-6: каждая сторона (H.3 snapshot ↔ VPM journal) восстанавливается
  ТОЛЬКО из своих данных; подмена запрещена.
* I-7: восстановленный watermark НИКОГДА не «подгоняется»
  автоматически (J ≠ K → fail-closed).

**Якорная модель (CORRECTION-1):** `reset_version_anchor A =
ResetNotice.state_version_after`; первое ОБЫЧНОЕ событие новой
эпохи == **A+2 РОВНО** — ТОЛЬКО сценарий A (обычный RESET без
snapshot-восстановления). Доказательная база [ФАКТ]: RESET
потребляет A (H.3 instance.py:577-579/379-383); ЕДИНСТВЕННЫЙ выход
из RESET — initialize() (lifecycle.py:70-71), потребляющий ровно
A+1 с сохранением эпохи (instance.py:307-311); process_event
потребляет +1; версии A и A+1 не порождают DecisionEvent;
подтверждено тестами принятых стадий (test_b_lifecycle.py,
test_f_event_loop.py) и динамической трассировкой. Сценарий B
(snapshot после K событий новой эпохи): следующее событие == K+1 от
ВОССТАНОВЛЕННОГО watermark при строгом равенстве K == J (гейт
RECOVERY_CONSISTENCY C-1…C-10; явный start() обязателен). Bootstrap
эпохи 1: first-observation с нижней границей v ≥ 2 — документированная
зависимость от glue (открытое обязательство).

## 4. Повторная доставка

| Повтор | Механизм | Исход |
|---|---|---|
| повторный advance того же события | F-2: v ≤ confirmed (та же эпоха, после открытия) | идемпотентный no-op; БЕЗ записи журнала; состояние не меняется |
| повторная подача пары (DC-5, DC-6) того же решения | state-реестр: (rid, epoch, decision_sha256) уже занят | PositionStateError ДО мутаций (PD-17) |
| повтор той же диагностики (decision × kind) | diag-дедуп-реестр | no-op БЕЗ новой строки журнала |
| повтор RESET той же эпохи (тот же якорь) | ключ (rid, stream_epoch_after) | no-op + reset_observation (audit-only) |
| дубликат события после восстановления | I-3 + advance no-op | no-op |

Ни один механизм повтора не создаёт вторую позицию, не дублирует
учёт и не занимает слот успеха диагностикой.

## 5. Конфликтующие события

| Конфликт | Обнаружение | Исход |
|---|---|---|
| событие с пропуском версий (v > confirmed+1 или v ≠ A+2 при открытии) | advance() | PositionStateError (GAP_DETECTED) + protocol_violation в журнале; слой приостановлен до RESET (P-24); «угадывать» GAP запрещено |
| чужая эпоха (advance/apply/RESET) | epoch guards | PositionStateError (EPOCH_MISMATCH) |
| повтор RESET той же эпохи с ДРУГИМ якорем (A' ≠ A) | on_reset() | PositionStateError (CONFLICTING_RESET; F-11/R13) — fail-closed; разрешение конфликта — владелец |
| пара с рассинхронизированными хешами (signal_sha256/decision_sha256/signal_kind) | guard 2 | PositionStateError (зеркало P-23) |
| conflicting input (structural) | guards 1 | PositionInputError; ноль побочных эффектов |
| вердикт, «прибывший» без сигнала/с чужим signal_sha256 | glue + guard 2 | не применяется; аудируется |

## 6. Атомарность изменений состояния

* Все проверки (guards 0–6) ДО мутаций; мутации — только шаг 9.
* Переход атомарен внутри apply(): либо запись журнала с полным
  переходом, либо ничего (PD-13; R15: «in-flight» состояние по
  построению невозможно).
* Диагностические исходы не меняют состояние позиции и не двигают
  applied (CORRECTION-2).
* Дефект сборки ПОСЛЕ успешного применения (шаг 8) →
  PositionEvaluationError (audit-only): переход уже применён и
  applied уже сдвинут — это допустимое разъединение, фиксируемое
  аудитом; «откат» не выполняется (журнал append-only).
* После любого отказа состояние, водяные знаки и реестры строго
  согласованы (I-1…I-4); «частичной мутации» не существует.

## 7. Два реестра идемпотентности (PD-17)

* **State-реестр (state-changing):** ключ
  `(runtime_instance_id, stream_epoch, decision_sha256)`;
  занимают ТОЛЬКО успешные {OPENED, CLOSED, RESET_CLEARING};
  RESET_CLEARING использует синтетический ключ
  `canonical_sha256({rid, epoch_after, "reset_clearing"})`
  (детерминированный, replay-устойчивый); повтор применённого
  решения → PositionStateError; проверка ДО мутаций.
* **Диагностический дедуп-реестр:** ключ
  `(runtime_instance_id, stream_epoch, decision_sha256,
  diagnostic_kind)`; первое появление (decision × kind) → запись
  журнала; повтор → no-op без новой строки; другой kind того же
  решения → новый ключ.
* Реестры НИКОГДА не смешиваются; оба очищаются при RESET
  (DC-2(а)); оба восстанавливаются replay'ем; ENTRY_IGNORED_
  POSITION_OPEN никогда не занимает state-слот.
* Дополнительно: advance-подтверждение идемпотентно через
  confirmed-watermark (не отдельный реестр).

## 8. Аудит

* Append-only `PositionJournal` (VP-3): 6 kinds
  {transition, position_data_violation, position_evaluation_error,
  position_reset_observation, protocol_violation,
  position_recovery_completed}; источники {SIGNAL, RESET,
  EVALUATION, PROTOCOL, RECOVERY}.
* Каждая запись: record_index (монотонный, непрерывный), payload
  (frozen, полный as_dict()), record_sha256
  (= canonical_sha256({record_index, kind, source, rid, event_time,
  payload}); processing_timestamp вне хеша), processing_timestamp.
* Родословная каждого перехода: transition_sha256 → verdict_sha256
  → signal_sha256 → decision_sha256 (+ event-блок + цена +
  position_config_sha256) — PD-19/N-15.
* `digest()` / `digest_for(rid)` — для сверки с Ledger H.7.4;
  расхождение дайджеста = аудиторский инцидент, не «тихое
  исправление».
* VPM НЕ пишет DC-9 (единственный автор глобального аудита —
  Ledger H.7.4); глобальной цепи хешей внутри VPM нет (PD-19).

## 9. Воспроизводимость и поведение при сбоях

* Replay: одна и та же последовательность входов → бит-в-бит те же
  переходы, записи журнала, дайджесты, снимки (детерминизм §AI-14;
  никакой системной времени/случайности).
* Сбой процесса: in-memory состояние теряется; журнал (в v1 —
  в памяти процесса; персистентность — H.7.6) — источник
  восстановления: `recover()` (RESET_AND_RECOVERY §6); до
  успешного recover() — статус UNRECOVERED, все операции
  PositionStateError (fail-closed; «притворяться, что состояние
  пережило сбой», структурно невозможно — PD-13).
* Сбой ПОСЛЕ записи журнала, до ответа caller'у: повтор apply того
  же решения → state-реестр → PositionStateError; состояние
  корректно; glue интерпретирует повтор как «уже применено» через
  `is_applied()`/`transition_for()` — БЕЗ повторного применения.
* Сбои UPSTREAM (RiskGateStateError и т.п.): сигналы экземпляра
  приостанавливаются upstream-семантикой (P-24/V-12=A); VPM
  подтверждённых событий по этому экземпляру не получает; после
  RESET владелец — новая эпоха.
