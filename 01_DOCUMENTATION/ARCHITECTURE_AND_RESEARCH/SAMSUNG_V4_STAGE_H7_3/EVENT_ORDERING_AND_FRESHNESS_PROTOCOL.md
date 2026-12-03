# SAMSUNG V4 — STAGE H.7.3.2
# EVENT_ORDERING_AND_FRESHNESS_PROTOCOL — СТРОГИЙ ПРОТОКОЛ ПОРЯДКА СОБЫТИЙ И СВЕЖЕСТИ (PD-20)

**Дата:** 2026-12-02 (редакция H.7.3.2 — Critical Architecture
Corrections & Cross-Document Consistency Audit; DOCUMENTATION ONLY /
ARCHITECTURE ONLY).
**База:** `5f91686a47f54b006c650aa6037394a83c6bfebe` (H.7.3.1).
**Статус:** [УТВЕРЖДЕНО РЕШЕНИЕМ ВЛАДЕЛЬЦА PD-20; редакция H.7.3.2
устраняет Блокер №1 (watermark/RESET) и Блокер №2 (циклическая
зависимость ExecutionPrice)]. Реализует строгую per-event advancement
model. НЕ ослабляет H7.2.3 (F-1: строгое равенство
`context.stream_epoch == signal.stream_epoch` И
`context.state_version == signal.state_version_after` [ФАКТ
DATA_CONTRACTS_H7_2 §F-1]). Изменения против H.7.3.1 — §9; полный
протокол коррекции — `H7_3_2_CORRECTION_REPORT.md`.

---

## 0. Ключевые факты H.3, на которых построен протокол [ФАКТ]

1. `state_version` монотонен +1 на КАЖДОЕ обработанное событие
   (instance.py:504,576) — БЕЗ обнуления.
2. RESET (event-триггер): `state_version_after = old + 1`,
   `stream_epoch_after = old_epoch + 1`; `EventProcessingResult`
   несёт НОВУЮ эпоху и версию (instance.py:575-596).
3. RESET (api-триггер): те же инварианты (instance.py:386-389,
   355-364).
4. `ResetNotice` (DC-2) — публичный контракт с полями
   `stream_epoch_after: int` и **`state_version_after:
   Optional[int]`** [ФАКТ notices.py:108-115]; Reader заполняет
   `state_version_after` из DispatchOutcome H.3 [ФАКТ
   reader.py:961-968]; для trigger="api" поле может быть None
   (nullable by contract).
5. DC-5 SignalRecord несёт `event_id`, `sequence_number`,
   `stream_epoch`, `state_version_after` [ФАКТ model.py:173-177].

## 1. Модель watermark (исправление Блокера №1)

### 1.1. Структура

Состояние VPM на экземпляр:

```
confirmed_watermark: (stream_epoch, state_version)
    — последний ПОДТВЕРЖДЁННЫЙ событийный якорь: все события H.3
      со state_version ≤ confirmed.state_version (в пределах
      confirmed.stream_epoch и всех предыдущих эпох) обработаны
      конвейером и отражены в состоянии VPM
applied_watermark: (stream_epoch, state_version) | None
    — событийный якорь последнего события, породившего успешный
      state-changing позиционный переход (OPENED/CLOSED/RESET_CLEARING)
epoch_baseline_version: int | None
    — для КАЖДОЙ текущей эпохи: state_version ПОСЛЕДНЕГО события
      предыдущей эпохи (= baseline, с которого начинается отсчёт
      подтверждений новой эпохи); None только для первой эпохи
      (baseline = 0: отсчёт с 1)
```

### 1.2. Правило непрерывности (сплошной префикс)

Для события E с якорем `(E.stream_epoch, E.state_version_after)`
внутри текущей эпохи подтверждение сплошное ⇔:

```
E.stream_epoch == confirmed.stream_epoch  (та же эпоха)
И E.state_version_after == confirmed.state_version + 1
```

Для ПЕРВОГО события новой эпохи (см. §1.3): continuity-порог —
`epoch_baseline_version`, а не `confirmed.state_version` (значение
предыдущей эпохи не сравнивается напрямую: версии сквозные, эпохи
раздельные).

**Монотонность state_version сохраняется** (H.3 не меняется):
после RESET с baseline=153 первым событием новой эпохи будет
version 154 — протокол принимает 154 (НЕ 1). Ложный GAP_DETECTED
исключён.

### 1.3. Смена эпох: RESET и epoch baseline (ответ на §3.3 ТЗ)

1. **Как VPM узнаёт начальную версию новой эпохи.** Из
   `ResetNotice.state_version_after` — публичного якоря DC-2
   [ФАКТ]: Reader заполняет его H.3-значением версии ПОСЛЕ сброса
   (= последней версии предыдущей эпохи + 1; H.3 reset: new =
   old+1). VPM вычисляет:
   `epoch_baseline_version = notice.state_version_after - 1`
   (версия последнего события старой эпохи). Обоснование корректно
   для обоих триггеров: event-reset несёт new=old+1 [ФАКТ
   instance.py:576]; api-reset — те же инварианты [ФАКТ 386-389].
2. **Как ResetNotice связывается с новой эпохой и состоянием H.3.**
   `notice.stream_epoch_after` — новая эпоха [ФАКТ];
   `notice.state_version_after` — версия после сброса. on_reset()
   устанавливает: `epoch_baseline_version =
   notice.state_version_after − 1`; watermark'и →
   `(notice.stream_epoch_after, epoch_baseline_version)` —
   «в новой эпохе пока не подтверждено НИЧЕГО после baseline».
   applied_watermark → None (новая эпоха — переходов нет).
3. **Как устанавливается начальная точка подтверждения.** Первое
   подтверждение новой эпохи обязано быть
   `advance(rid, epoch_after, v)`, где
   `v == epoch_baseline_version + 1` — первый СТРОГО следующий
   событийный якорь новой эпохи. Сравнение с confirmed предыдущей
   эпохи НЕ выполняется (baseline — единая опорная точка).
4. **Как проверяется последовательность первых и последующих
   событий.** Первое событие: `v == epoch_baseline_version + 1`;
   каждое следующее: `v == confirmed.state_version + 1` (§1.2).
   Сквозная монотонность H.3 гарантирует, что baseline+1, +2, …
   последовательны.
5. **Как отличить переход между эпохами от пропуска внутри эпохи.**
   Смена эпох легальна ТОЛЬКО через on_reset(ResetNotice) с
   `stream_epoch_after == confirmed.stream_epoch + 1` (следующая
   эпоха; смежность обязательна — «перепрыгивание» эпох через
   ResetNotice с stream_epoch_after ≥ +2 отклоняется как
   EPOCH_MISMATCH: H.3 инкрементирует эпоху строго на 1 [ФАКТ]).
   Любое advance/apply с `stream_epoch != текущей` отклоняется
   (EPOCH_MISMATCH) — событие «чужой» эпохи не может ни подтвердить
   префикс, ни притвориться сменой эпохи. Пропуск внутри эпохи
   (advance с v > confirmed+1) — GAP_DETECTED (fail-closed).
6. **Как восстанавливаются watermark после replay.** recover()
   восстанавливает state-changing переходы, диагностические записи,
   ОБА watermark'а И `epoch_baseline_version` каждой встреченной
   эпохи: replay on_reset-записей журнала восстанавливает baseline
   по той же формуле §1.3.2 (запись содержит полный ResetNotice
   payload [ФАКТ-прецедент journal.as_dict]); state-changing
   переходы восстанавливают applied/confirmed. Итоговое состояние
   бит-в-бит идентично состоянию до перезапуска (N-23).
7. **Повторные RESET и устаревшие ResetNotice.** Повтор
   (rid, stream_epoch_after) — no-op + `position_reset_observation`
   (Reader выдаёт RESET ровно один раз [ФАКТ reader.py:956-960];
   no-op — защита глубины). Устаревший (`stream_epoch_after ≤
   текущей эпохи`) — `PositionStateError` (EPOCH_MISMATCH;
   зеркало H.7.0/H.7.2.3). RESET «вперёд» (≥ +2) — PositionStateError
   (см. п.5).
8. **Как исключается принятие произвольной начальной версии.**
   baseline выводится ТОЛЬКО из публичного якоря DC-2
   (`ResetNotice.state_version_after`), заполненного Reader'ом из
   DispatchOutcome H.3 [ФАКТ reader.py:964]; VPM не принимает
   версию «со слов» glue. Если `notice.state_version_after is None`
   (trigger="api" без якоря) — **fail-closed ветка** §1.4.

### 1.4. Api-reset без state_version_after (fail-closed ветка)

`ResetNotice.state_version_after` nullable by contract для
trigger="api" [ФАКТ notices.py]. Правила:

* `state_version_after` передан (не None): baseline =
  значение − 1 (§1.3.1) — штатный путь.
* `state_version_after is None`: VPM НЕ может вычислить baseline из
  доверенного источника. Экземпляр переводится в статус
  **BASELINE_UNRESOLVED** (под-статус UNRECOVERED-семантики):
  все advance/apply возвращают `PositionStateError`
  (BASELINE_UNRESOLVED); контексты не строятся; диагностика
  `protocol_violation / BASELINE_UNRESOLVED` в журнал. Выход —
  ТОЛЬКО следующий RESET с полным якорем (владелец повторяет сброс
  через событийный путь, где исход всегда несёт версию [ФАКТ]) или
  полный recover() из журнала с последующим событийным RESET.
  Недостающая зависимость зафиксирована: **для полного покрытия
  api-RESET'ов полезно, чтобы glue-контур владельца передавал в
  ResetNotice фактическую H.3-версию** (данные есть в DispatchOutcome
  api-сброса [ФАКТ instance.py:386-389]); это обязательство glue, НЕ
  изменение контракта DC-2 (поле уже существует и Optional).
  VPM никогда не угадывает baseline (никаких «confirmed+1»,
  «1», «с предыдущей эпохи» — все эти пути = GAP-риск/подмена).

### 1.5. Инварианты watermark

1. `applied ≤ confirmed` (лексикография (epoch, version)); переход
   применяется только к подтверждённому событию (§3 шаг 6).
2. Watermark'и и baseline — мутабельное состояние: очищаются при
   RESET, восстанавливаются replay'ем, входят в state_snapshot().
3. Никаких значений «по умолчанию»: до первого события эпохи
   confirmed = (epoch, baseline) — «ничего после baseline не
   подтверждено».
4. RESET не обходит контроль последовательности: (а) смена эпох
   только через валидный ResetNotice (смежность +1); (б) внутри
   новой эпохи сплошность от baseline; (в) baseline сам — из
   доверенного якоря H.3 (§1.3.8); (г) все события старой эпохи
   после RESET отклоняются (EPOCH_MISMATCH) — повторная доставка
   старых событий ничего не подтверждает.

## 2. Роли и обязанности

| Участник | Обязанность (PD-20) |
|---|---|
| **Glue/оркестрация** | единственный владелец порядка: доставляет элементы потока H.7.0 в T-1-порядке; подтверждает КАЖДОЕ обработанное событие через `advance()` (включая события, породившие сигналы без вердикта); вызывает `apply()` ТОЛЬКО после RiskVerdict; доставляет ResetNotice ДО элементов новой эпохи; получает ExecutionPrice от доверенного provider и передаёт в apply() |
| **VPM** | ведёт watermark'и + baseline; подтверждает префикс только по явным advance(); применяет переходы только после вердикта и только к подтверждённым событиям; валидирует причинность цены по якорям СИГНАЛА (не по watermark'ам — §4); fail-closed на все нарушения |
| **RiskContext adapter (glue)** | строит контекст ТОЛЬКО при подтверждённом префиксе; строго якоря текущего сигнала (F-1) |
| **Risk Gate (H7.2.3)** | проверяет переданный контекст (класс A/B; F-1) — НЕ меняется |

## 3. Канонический конвейер (ответ на §4.3 ТЗ; 10 шагов)

Разделены четыре независимых понятия (§4.2 ТЗ): **A** подтверждение
предшествующего префикса (advance для событий ДО S); **B** происхождение
и причинная валидность ExecutionPrice (проверка по якорям сигнала —
§4); **C** подтверждение обработки текущего сигнала S (advance(S));
**D** подтверждение применения перехода (applied_watermark — внутри
apply()). Никакой цикличности: цена не зависит от watermark'ов;
advance(S) не требуется до apply(S) — наоборот, apply сам требует
`confirmed == S.state_version_after − 1` (префикс до S), а advance(S)
приходит ПОСЛЕ.

```
Шаг 1  glue: получить следующий элемент потока (T-1) — DecisionEvent(S)
Шаг 2  glue: interpreter.interpret(S) → SignalRecord (DC-5)
Шаг 3  glue: для события S вызвать vpm.advance(rid, S.stream_epoch,
           S.state_version_after)  ← подтверждение полноты ПРЕФИКСА
           (все события ДО S уже подтверждены предыдущими шагами 3/8)
Шаг 4  (проверка префикса для контекста — §3.1) если префикс неполон —
           контекст НЕ строится (fail-closed; разделы не объявлены)
Шаг 5  adapter: build RiskContext для S (якоря сигнала: F-1 строго)
       risk_gate.check(signal, context) → RiskVerdict (H7.2.3)
Шаг 6  если verdict.allowed:
           glue получает ExecutionPrice от доверенного provider
           (ссылка на сигнал: signal_decision_sha256; причинность — §4)
           vpm.apply(signal, verdict, execution_price, view, ts)
           — apply требует confirmed == S.state_version_after − 1
             (префикс до S подтверждён; само S ещё НЕ подтверждено —
             оно и не должно быть: переход S применяется ПОСЛЕ вердикта)
           — успешный state-changing переход продвигает
             applied_watermark → (S.epoch, S.state_version_after)
       иначе (allowed=False): переход запрещён (Ledger фиксирует);
           событие S уже подтверждено шагом 3 — префикс полон
Шаг 7  apply внутренне: все проверки (стражи §5) → переход или
           диагностический исход (без изменения состояния)
Шаг 8  glue: если шаг 3 НЕ был выполнен для S (порядок «apply-первым»
           не используется в v1 — см. примечание), подтвердить S
           отдельным advance(S) — идемпотентно (§5 F-2)
Шаг 9  (итоговая последовательность) подтверждённый префикс теперь
           включает S: confirmed == (S.epoch, S.state_version_after)
Шаг 10 watermark'и согласованы: applied ≤ confirmed; следующий
           сигнал начинает с шага 1
```

**Примечание к шагам 3/8 (канонический порядок v1).** glue ПОДТВЕРЖДАЕТ
событие S (шаг 3) сразу после его интерпретации, ДО построения
контекста: это гарантирует, что состояние VPM при построении
контекста отражает «все события до S обработаны; S обработан
конвейером, но переход S ещё НЕ применён к позиции» — именно
состояние, корректное для F-1-контекста сигнала S. Переход S
применяется на шаге 6 ПОСЛЕ вердикта (PD-20: «текущий сигнал не
должен предварительно применяться до Risk Gate evaluation» —
позиционного применения нет; advance НЕ является позиционным
применением: он подтверждает ОБРАБОТКУ СОБЫТИЯ конвейером H.3–H.6,
а не позиционный переход VPM). Ключевое разделение: confirmed —
событийная обработка; applied — позиционные эффекты. Ниже §5-инвариант
I-3 фиксирует согласованность.

### 3.1. Полнота префикса для построения контекста

Префикс для сигнала S подтверждён ⇔
`confirmed ≥ (S.stream_epoch, S.state_version_after)` (лексикография
(epoch, version)) И `confirmed.stream_epoch == S.stream_epoch`.

Арифметика: state_version растёт +1 на событие [ФАКТ]; advance(S)
подтверждает обработку S; поэтому после шага 3 confirmed == (epoch_S,
version_S) и контекст строится на состоянии «все события до S
включительно обработаны конвейером; позиционный переход S не
применён» (применение — после вердикта, шаг 6). Эквивалентная
формулировка для apply(): `confirmed == (S.epoch, S.version_after)`
ДО вызова apply — префикс полон (advance(S) уже выполнен шагом 3).

Совместимость с H.7.3.1-формулой «confirmed ≥ S.version_after − 1»:
H.7.3.1 подтверждал S ПОСЛЕ apply; H.7.3.2 подтверждает ДО контекста
(шаг 3) — оба порядка дают одно и то же инвариантное состояние на
момент построения контекста («переход S не применён»), но порядок
H.7.3.2 устраняет циклическую зависимость (цена/apply больше не
зависят от «подтверждения S после apply») и упрощает шаг 6.

## 4. Причинность ExecutionPrice — БЕЗ watermark-зависимости (Блокер №2)

Валидность цены — НЕВЗАИМНО независимое понятие (§4.2 ТЗ, пункт B),
проверяемое ТОЛЬКО против публичных якорей сигнала (DC-5 [ФАКТ]) и
эпохи — НЕ против confirmed/applied watermark'ов:

1. `execution_price.stream_epoch == S.stream_epoch` (строго; иначе
   PRICE_EPOCH_MISMATCH);
2. `execution_price.signal_decision_sha256 == S.decision_sha256`
   (цена принадлежит именно этому сигналу; иначе
   PRICE_SIGNAL_MISMATCH);
3. `execution_price.state_version ≥ S.state_version_after` — цена
   сформирована на состоянии, достигнутом не раньше формирования
   сигнала (цена «до сигнала» = look-ahead-класс;
   PRICE_CAUSALITY_REJECTED);
4. **price_source_policy** (поле ExecutionPrice, закрытый словарь):
   * `SAME_EVENT_LATER_POINT` — цена из того же события, что и
     сигнал (event_id/sequence_number цены == событию сигнала),
     но в более поздней точке принятия решения (например, close
     свечи, ПО КОТОРОМУ сформирован сигнал — допустимо ТОЛЬКО
     если сигнал не использует сам close в предикатах; политика
     принадлежит provider, VPM только фиксирует метку);
   * `LATER_EVENT` — цена из события, СТРОГО ПОСЛЕДУЮЩЕГО за
     событием сигнала в той же эпохе:
     `execution_price.event_id != S.event_id` И
     `execution_price.sequence_number > S.sequence_number` И
     `execution_price.state_version > S.state_version_after`
     (next-bar-open/next-tick — домен provider/H.7.5; H.7.3 цену
     не выбирает, только проверяет заявленную причинность).
     Нарушение заявленной политики → PRICE_CAUSALITY_REJECTED.
   Запрещённые сочетания (любое → отказ): цена из события,
   ПРЕДШЕСТВУЮЩЕГО сигналу; произвольное событие без declared
   policy; MARK_PRICE как execution; цена «из будущего», не
   связанная с сигналом (нет signal_decision_sha256-связи).
5. Верхней границы по state_version НЕТ (цена будущего события
   легальна как LATER_EVENT; контроль — только «не раньше сигнала»
   + declared policy). Watermark'и в проверке цены НЕ участвуют
   (устранена циклическая зависимость H.7.3.1: «state_version ≤
   confirmed_after_S» удалено — см. §9).

Отсутствие/невалидность цены → диагностический отказ
(EXECUTION_PRICE_REJECTED / PRICE_*): состояние не меняется,
state-changing idempotency slot НЕ занимается, повтор после
получения корректной цены допустим (PD-6/PD-15/PD-17). Никаких
fallback (FORBIDDEN_PRICE_FALLBACKS — provenance-контракт §5).

Полный контракт полей цены (включая price_time/time_policy,
slippage/normalization provenance, identity-хеш) —
`EXECUTION_PRICE_PROVENANCE_CONTRACT.md` (редакция H.7.3.2).

## 5. Failure cases (детерминированные исходы)

| # | Случай | Обнаружение | Исход |
|---|---|---|---|
| F-1 | GAP_DETECTED: advance(v) с v > confirmed+1 (та же эпоха) | advance() | `PositionStateError`; layer-экземпляр приостанавливается до RESET; protocol_violation в журнал |
| F-2 | Повтор/отставание: advance(v) с v ≤ confirmed | advance() | ИДЕМПОТЕНТНЫЙ no-op (повторная доставка подтверждения — не ошибка; журнальной записи НЕТ; состояние не меняется) — защита от дублей доставки glue |
| F-3 | EPOCH_MISMATCH: advance/apply/RESET с чужой эпохой; RESET со stream_epoch_after ≥ confirmed+2; событие старой эпохи после RESET | advance()/apply()/on_reset() | `PositionStateError` (EPOCH_MISMATCH); fail-closed |
| F-4 | BASELINE_UNRESOLVED: api-RESET без state_version_after | on_reset()/advance()/apply() | `PositionStateError` (BASELINE_UNRESOLVED); экземпляр блокирован до RESET с якорем/recover (§1.4) |
| F-5 | DUPLICATE_EVENT (повторная доставка элемента потока) | upstream-дедуп (H.3 event_id; Reader decision_sha256) + F-2 (advance no-op) + PD-17 (state-registry) | no-op / PositionStateError — без двойных эффектов |
| F-6 | REPLAY_INCOMPLETE: восстановление без полного журнала | recover() | UNRECOVERED: apply/advance → PositionStateError; контексты не строятся; fail-closed |
| F-7 | WATERMARK_INCONSISTENT: applied > confirmed (дефект сборки) | инвариант после каждого перехода | `PositionEvaluationError`; слой приостанавливается |
| F-8 | apply при неподтверждённом префиксе: confirmed < (S.epoch, S.version_after) | apply(): префикс-страж | `PositionStateError` (PREFIX_NOT_CONFIRMED); переход не применяется; glue исправляет порядок (advance) и повторяет |
| F-9 | RESET в середине последовательности | on_reset() | RESET_CLEARING при OPEN (PD-11); watermark'и → (epoch_after, baseline); сплошность новой эпохи от baseline (§1.3) |
| F-10 | Цена: причинность нарушена (§4) | apply(), страж цены | диагностический EXECUTION_PRICE_REJECTED (PRICE_EPOCH_MISMATCH / PRICE_SIGNAL_MISMATCH / PRICE_CAUSALITY_REJECTED); состояние не меняется; retry допустим |

Инварианты согласованности (проверяются после каждой операции):

* I-1: `applied ≤ confirmed` (F-7 иначе);
* I-2: внутри эпохи confirmed растёт строго по +1 от baseline
  (F-1 иначе);
* I-3: если по событию S существует успешный state-changing переход,
  то confirmed ≥ (S.epoch, S.version_after) (apply требует
  подтверждённый префикс; подтверждение S — шаг 3/8);
* I-4: watermark'и/baseline восстановимы из журнала бит-в-бит
  (replay; PD-13).

## 6. RESET-взаимодействие (сводка; полная модель — IDEMPOTENCY §5)

1. ResetNotice → on_reset(): (а) при OPEN — RESET_CLEARING (PD-11);
   (б) валидация эпохи (F-3: смежность +1; устаревший — StateError;
   повтор — no-op+observation); (в) baseline =
   `state_version_after − 1` (или BASELINE_UNRESOLVED — §1.4);
   (г) watermark'и → (epoch_after, baseline); applied → None;
   (д) мутабельное состояние очищается (DC-2(а) [ФАКТ]); журнал
   сохраняется (DC-2(б) [ФАКТ]); новые ключи — с epoch_after
   (DC-2(в) [ФАКТ]).
2. Первое событие новой эпохи подтверждается advance с
   `state_version_after == baseline + 1` (§1.3.3).
3. RESET не обходит контроль последовательности (§1.5.4): все
   события старой эпохи после RESET отклоняются (F-3); сплошность
   новой эпохи от baseline; baseline — из доверенного якоря.

## 7. Восстановление после ошибки (recovery)

1. После PositionStateError (F-1/F-3/F-4/F-7/F-8): обработка
   экземпляра приостановлена; штатный выход — RESET через владельца
   (P-24-прецедент).
2. Диагностические отказы (цена/данные — F-10, PD-15): слой жив;
   повтор после исправления допустим.
3. Перезапуск: recover() — replay восстанавливает watermark'и +
   baseline + реестры (§1.3.6); до завершения — UNRECOVERED.
4. Восстановление НЕ «додумывает» пропущенные подтверждения: дыры
   остаются дырами → GAP_DETECTED при следующем advance.

## 8. Контрактные гарантии (итог)

1. Водяной знак никогда не перескакивает через неподтверждённые
   события (сплошность от baseline; I-2).
2. RESET совместим с монотонным state_version H.3 (baseline-модель;
   ложный GAP после RESET исключён — Блокер №1 устранён).
3. Никакой циклической зависимости watermark ↔ цена ↔ apply (цена
   валидируется по якорям сигнала; apply требует только префикс до
   S — Блокер №2 устранён).
4. RiskContext строится только при подтверждённом префиксе с якорями
   сигнала — F-1 H7.2.3 строго (не ослаблен).
5. Текущий сигнал не применяется к позиции до вердикта (шаги 5–6);
   applied растёт только после успешного применения перехода.
6. Все нарушения — детерминированные fail-closed исходы (§5).

## 9. Изменения против H.7.3.1 (сводка; полное обоснование — H7_3_2_CORRECTION_REPORT)

| # | H.7.3.1 | H.7.3.2 | Блокер |
|---|---|---|---|
| 1 | После RESET watermark → (epoch_after, 0); первый advance обязан быть 1 (или «по сквозной монотонности» без опорной точки) | Baseline-модель: epoch_baseline_version = ResetNotice.state_version_after − 1; первый advance = baseline+1; monotonic H.3 сохранена | №1 |
| 2 | Правило advance «confirmed+1» без различения повторов | Повторная доставка (v ≤ confirmed) — идемпотентный no-op (F-2); GAP только при v > confirmed+1 | №1 (надёжность) |
| 3 | Смена эпохи не проверяла смежность | stream_epoch_after обязан быть confirmed.epoch+1 (смежность; F-3) | №1 |
| 4 | Цена проверялась по `state_version ≤ confirmed_watermark_after_S` при том, что подтверждение S происходило ПОСЛЕ apply → цикл | Цена валидируется ТОЛЬКО по якорям сигнала (epoch, decision, ≥ version_after, declared price_source_policy SAME_EVENT_LATER_POINT/LATER_EVENT); watermark'и из проверки цены удалены | №2 |
| 5 | confirm_transition_applied() — отдельный публичный метод (шаг 8) | Удалён: подтверждение события S выполняется единым advance(S) (шаг 3) ДО контекста; applied_watermark продвигается самим apply() | №2 (упрощение API; сигнатуры синхронизированы в PUBLIC_API) |
| 6 | Полнота префикса: confirmed ≥ S.version_after − 1 (до apply) | confirmed ≥ S.version_after (advance(S) до контекста); эквивалентное состояние на момент контекста, без цикла | №2 |
| 7 | BASELINE_UNRESOLVED-статуса не было | Явная fail-closed ветка для api-RESET без state_version_after (F-4) | №1 |
| 8 | Watermark-восстановление: «replay восстанавливает оба watermark'а» | + явное восстановление epoch_baseline_version каждой эпохи (I-4) | №1 |
