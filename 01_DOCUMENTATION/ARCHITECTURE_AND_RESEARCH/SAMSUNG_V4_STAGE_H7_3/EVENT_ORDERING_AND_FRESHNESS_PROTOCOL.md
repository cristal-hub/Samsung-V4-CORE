# SAMSUNG V4 — STAGE H.7.3.4
# EVENT_ORDERING_AND_FRESHNESS_PROTOCOL — СТРОГИЙ ПРОТОКОЛ ПОРЯДКА СОБЫТИЙ И СВЕЖЕСТИ (PD-20)

**Дата:** 2026-12-02 (редакция H.7.3.4 — RESET / Snapshot-Restore / VPM
Recovery Consistency; DOCUMENTATION ONLY / ARCHITECTURE ONLY).
**База:** `b8d7314d3ba01ba9b75c13edab6058009bc73b7f` (H.7.3.3).
**Статус:** [УТВЕРЖДЕНО РЕШЕНИЕМ ВЛАДЕЛЬЦА PD-20; редакция H.7.3.3
устраняет CORRECTION-1 (baseline новой эпохи подтверждён фактическим
поведением H.3/H.5 — см. `H7_3_3_RESET_VERSION_TRACE.md`) и
CORRECTION-2 (единый канонический порядок advance/context/Risk Gate/
apply — см. `H7_3_3_ADVANCE_APPLY_SCENARIO_MATRIX.md`); редакция
H.7.3.4 разделяет сценарий A (обычный RESET: первое событие == A+2)
и сценарий B (snapshot/restore после событий новой эпохи: следующее
событие == K+1 от восстановленного watermark) — см.
`H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL.md`)]. Реализует
строгую per-event advancement model. НЕ ослабляет H7.2.3 (F-1:
строгое равенство `context.stream_epoch == signal.stream_epoch` И
`context.state_version == signal.state_version_after` [ФАКТ
DATA_CONTRACTS_H7_2 §F-1]). Изменения против H.7.3.2 — §9.

---

## 0. Факты H.3/H.5, на которых построен протокол [ФАКТ, подтверждены кодом, тестами принятых стадий и трассировкой]

Полная трассировка с таблицей переходов, ссылками на код/тесты и
примерами — `H7_3_3_RESET_VERSION_TRACE.md`. Сводка:

1. `state_version` монотонен +1 на КАЖДУЮ операцию, потребляющую
   версию; события обрабатываются только в статусе ACTIVE
   (instance.py:405-407).
2. `initialize()` из CREATED: state_version = 1, epoch = 1
   (instance.py:312-314); из RESET: state_version = prev + 1, epoch
   СОХРАНЯЕТСЯ (instance.py:307-311) — «RESET — поток сохраняется».
3. RESET (api, instance.py:355-391; событие RESET_REQUESTED,
   instance.py:536-597): state_version → prev+1 (ЯКОРЬ СБРОСА, A),
   epoch → prev_epoch+1, статус → RESET; trace-запись и
   EventProcessingResult(kind="reset") несут state_version_after = A,
   stream_epoch_after = E+1.
4. **Единственный выход из RESET — initialize()**
   (lifecycle.py:70-71 LIFECYCLE_TRANSITIONS; lifecycle.py:33-34
   «допускает ровно один выход — initialize()»); docstring
   _process_reset_event: «продолжение — initialize() + start()»
   (instance.py:552-553). H.5 R-5: «RESET -> reinitialize() ->
   INITIALIZED -> activate() -> ACTIVE» (lifecycle_controller.py:35-36);
   reinitialize возвращает ПУБЛИЧНЫЙ ReinitializeResult со
   state_version_after = A+1, stream_epoch_after = E+1
   (lifecycle_controller.py:55-69).
5. Следствие (проверено тестами test_b_lifecycle.py:88-152: init=1,
   событие=2, reset=3, initialize=4, первое событие=5; тестом H.5
   test_f_event_loop.py:393-398: reinit.state_version_after ==
   pre_reset+2; динамической трассировкой
   scripts/h733_reset_trace.py): **первый ОБЫЧНЫЙ event/DecisionEvent
   новой эпохи несёт state_version_after = A + 2, где A =
   ResetNotice.state_version_after — ТОЛЬКО в сценарии A (обычный
   RESET без snapshot-восстановления; правило действует для первого
   OPEN→подтверждение перехода эпохи)**. Версии A (сам сброс) и A+1
   (обязательный initialize) потребляются БЕЗ DecisionEvent — они
   невидимы downstream (сброс виден через ResetNotice; initialize —
   только через ReinitializeResult на стороне glue). После того как
   эпоха имеет хотя бы одно подтверждение, действует правило
   confirmed+1 — в том числе после snapshot/restore (сценарий B:
   следующее событие == K+1 при восстановленном K; §1.3.9).
6. `ResetNotice` (DC-2): `stream_epoch_after: int`,
   `state_version_after: Optional[int]` [ФАКТ notices.py:108-115;
   reader.py:961-968 заполняет из DispatchOutcome]. Для
   trigger="event" якорь присутствует всегда; для trigger="api" —
   nullable.
7. Первый event свежего экземпляра (эпоха 1): state_version_after = 2
   (initialize(CREATED) потребляет 1; трассировка, шаги 2-4) — либо,
   при bootstrap из snapshot-restore, snapshot_version + 1
   (restore заменяет состояние VERBATIM, instance.py:736-742;
   трассировка D: restore=3, первое событие=4).
8. **Snapshot/restore [ФАКТ, H.7.3.4]:** restore_snapshot() заменяет
   состояние VERBATIM и возвращает восстановленную версию
   (instance.py:688-756); identity конверта — 8 иммутабельных полей
   (identity.py:17-23), побитовая проверка restore'ом; снапшоты
   статусов INITIALIZED/ACTIVE/PAUSED; trace H.3 не очищается и
   записи restore не создаёт; restore НЕ вызывается компонентами
   H.5 (уровень владельца/glue); cross-epoch restore откатывает эпоху
   verbatim и H.3 принимает события старой эпохи (опасный путь —
   fail-closed downstream по эпохе). Полная трассировка —
   H7_3_4_RESET_SNAPSHOT_RESTORE_TRACE.md; протокол восстановления —
   H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL.md.
8. start/pause/resume/snapshot состояние НЕ меняют; restore_snapshot
   заменяет состояние verbatim (без потребления версии); fail()
   состояние сохраняет; повторный RESET возможен только через
   initialize (RESET→reset запрещён таблицей); повторный initialize
   из INITIALIZED запрещён (таблица).
9. DC-5 SignalRecord несёт `event_id`, `sequence_number`,
   `stream_epoch`, `state_version_after` [ФАКТ model.py:173-177].

## 1. Модель watermark (CORRECTION-1 — РЕШЕНИЕ)

### 1.1. Структура

Состояние VPM на экземпляр:

```
confirmed_watermark: (stream_epoch, state_version) | OPEN
    — последний ПОДТВЕРЖДЁННЫЙ событийный якорь текущей эпохи;
      OPEN = эпоха открыта (RESET подтверждён), но ни одно обычное
      событие ещё не подтверждено
applied_watermark: (stream_epoch, state_version) | None
    — якорь последнего события с успешным state-changing переходом
reset_version_anchor: int | None
    — A = state_version ПОСЛЕ сброса, открывшего текущую эпоху
      (= ResetNotice.state_version_after); None только если якорь
      недоступен (BASELINE_UNRESOLVED)
```

Внутри эпохи confirmed растёт строго +1 ПО ОБЫЧНЫМ событиям: версии
A (сброс) и A+1 (обязательный initialize) в подтверждениях НЕ
участвуют — они не порождают DecisionEvent (§0.5). Поэтому
**DecisionEvent-цепочка эпохи начинается с A+2**.

### 1.2. Правило непрерывности (сплошной префикс обычных событий)

Для события E текущей эпохи подтверждение сплошное ⇔:

```
E.stream_epoch == confirmed.stream_epoch
И (первое событие эпохи сценария A: E.state_version_after == A + 2,
    см. §1.3; сценарий B — §1.3.9: K+1 от восстановленного watermark)
ИЛИ (последующие:   E.state_version_after == confirmed.version + 1)
```

Монотонность H.3 сохранена; сквозная нумерация между эпохами НЕ
сравнивается напрямую (граница эпохи — через якорь сброса §1.3).

### 1.3. Открытие эпохи: RESET и baseline (CORRECTION-1 — ответ на ТЗ)

1. **Как VPM узнаёт исходную версию первой записи новой эпохи.**
   Из публичного якоря DC-2: `A = ResetNotice.state_version_after`.
   Детерминированное правило сценария A (ДОКАЗАНО, §0.3-§0.5): первое
   обычное событие эпохи несёт `state_version_after == A + 2`
   (сценарий B — §1.3.9). Доказательство:
   (а) сброс потребляет A [instance.py:577-579, 379-383]; (б)
   единственный выход из RESET — initialize() [lifecycle.py:70-71,
   33-34], который потребляет ровно A+1 и сохраняет эпоху
   [instance.py:307-311]; (в) start() состояние не меняет; (г)
   process_event только в ACTIVE [instance.py:405-407] и потребляет
   +1; (д) никакая другая операция не потребляет версию, оставаясь
   в эпохе E+1 ДО ПЕРВОГО СОБЫТИЯ ЭПОХИ (restore заменяет состояние
   verbatim — instance.py:736-742 — и снапшот этой же эпохи, снятый
   до первого события, может иметь версию только A+1 [после
   обязательного initialize]; снапшоты статуса RESET запрещены
   [lifecycle.py:37-40]); (е) подтверждено тестами принятых стадий
   (test_b_lifecycle.py:88-152; test_f_event_loop.py:393-398) и
   динамической трассировкой (H7_3_3_RESET_VERSION_TRACE.md,
   сценарии A/B/C/E). Доказательство охватывает только окно до
   первого события: ПОСЛЕ начала событийной цепочки эпохи снапшоты
   легально несут версии K > A+1 (сценарий B, §1.3.9).
2. **Как ResetNotice связывается с новой эпохой и состоянием H.3.**
   `notice.stream_epoch_after` — новая эпоха [ФАКТ];
   `notice.state_version_after` — якорь A. on_reset(): epoch :=
   stream_epoch_after (смежность +1 обязательна — §1.3.5);
   reset_version_anchor := A; confirmed := OPEN; applied := None.
3. **Как устанавливается начальная точка подтверждения (сценарий
   A).** Первое подтверждение новой эпохи: `advance(rid, epoch_after,
   v)` с `v == A + 2` РОВНО (первый ОБЫЧНЫЙ event). v == A или
   v == A+1
   невозможны от обычного события (эти версии потреблены сбросом и
   initialize и DecisionEvent не порождают) → такое advance
   отклоняется как протокольное нарушение (GAP-класс). Версии
   внутри (A, A+2) между сбросом и первым событием НЕ могут быть
   пропущены обычными событиями (доказательство §1.3.1(д)).
4. **Как проверяется последовательность первых и последующих
   событий.** Первое: v == A+2; каждое следующее:
   v == confirmed + 1 (§1.2). Повторная доставка уже подтверждённого
   v ≤ confirmed — идемпотентный no-op (§5 F-2).
5. **Как отличить переход между эпохами от пропуска внутри эпохи.**
   Смена эпох — ТОЛЬКО через on_reset(ResetNotice) со смежностью
   `stream_epoch_after == текущая + 1` (H.3 инкрементирует эпоху
   строго на 1 за сброс [ФАКТ]; «перепрыгивание» и устаревшие
   notices → EPOCH_MISMATCH). advance/apply с чужой эпохой →
   EPOCH_MISMATCH. Пропуск внутри эпохи (v > confirmed+1 после
   открытия) → GAP_DETECTED. Отдельно: путь «reset → initialize →
   restore_snapshot(чужой эпохи)» меняет эпоху состояния в обход
   notice → первые события придут с чужой эпохой → EPOCH_MISMATCH
   (fail-closed; владелец-restore — вне протокола, §1.3.8).
6. **Как восстанавливаются watermark после replay.** recover()
   восстанавливает переходы, диагностики, ОБА watermark'а, якорь A
   текущей эпохи и статус OPEN/подтверждено — из журнала
   (reset-наблюдения несут якорь; подтверждения обычных событий —
   journaled advance-записи). Бит-в-бит (N-23).
7. **Повторные RESET и устаревшие ResetNotice.** Повтор
   (rid, stream_epoch_after) — no-op + observation; устаревший
   (epoch_after ≤ текущей) и «перепрыгивающий» (≥ +2) →
   EPOCH_MISMATCH. Последовательные сбросы без событий между ними:
   каждая пара reset+initialize потребляет 2 версии; правило
   «первое событие == A+2» (сценарий A) действует для КАЖДОГО notice
   своей эпохи (трассировка C: notice 15 → первое событие 17).
8. **Как исключается принятие произвольной начальной версии.** VPM
   НЕ принимает «первую наблюдённую версию» как baseline в
   пост-reset эпохах СЦЕНАРИЯ A (никакого first-observation-anchoring
   там) —
   правило A+2 детерминировано публичными контрактами H.3/H.5
   (§1.3.1). Если `notice.state_version_after is None` (api-сброс
   без якоря) → **BASELINE_UNRESOLVED**: экземпляр блокирован
   (advance/apply → PositionStateError) до RESET с якорем или
   recover; VPM не угадывает A. Недостающая зависимость: glue-контур
   передаёт state_version_after в api-ResetNotice (данные есть в
   DispatchOutcome api-сброса [ФАКТ instance.py:386-389]; поле DC-2
   существует и Optional — изменение контракта не требуется).
   **Начальная эпоха (эпоха 1, сброса не было):** первого якоря не
   существует; действует first-observation-anchoring С нижней
   границей v ≥ 2 (доказуемо: initialize(CREATED) даёт версию ≥ 1,
   любое событие потребляет +1 → первый event ≥ 2; трассировка A:
   init=1, первое событие=2). Точное значение зависит от bootstrap
   владельца (свежий init → 2; restore из snapshot →
   snapshot_version+1 — трассировка D) и из публичных downstream-
   контрактов невыводимо → зафиксировано как архитектурная
   зависимость (H7_3_3_RESET_VERSION_TRACE §5): окно между началом
   эпохи 1 и первым подтверждённым событием опирается на
   T-1-гарантию glue (та же доверенная граница, что и весь PD-20);
   строгость повышается опциональным bootstrap-якорем glue
   (рекомендация: glue фиксирует версию состояния до первого события
   из публичного state_payload H.3 и передаёт её владельцу/аудиту;
   VPM-параметр не требуется).
9. **Сценарий B — snapshot/restore после событий новой эпохи
   (H.7.3.4, ред. 2 H.7.3.4.1).** Если эпоха открыта on_reset (якорь
   A), получила подтверждения A+2 … K (VPM journal: confirmed =
   (E+1, K)), затем H3 snapshot снят (ACTIVE, версия K) и
   восстановлен verbatim [ФАКТ §0.8; после restore экземпляр
   ОСТАЁТСЯ в INITIALIZED — явный start()/activate() обязателен],
   а VPM восстановлен через recover() из СВОЕГО журнала
   (confirmed = (E+1, K), applied — независимо) — то следующее
   обычное событие проверяется относительно ВОССТАНОВЛЕННОГО
   ПОДТВЕРЖДЁННОГО watermark: **K+1** (НЕ A+2; правило действует
   при любом K > A+1) и допускается ТОЛЬКО после явного start() →
   подтверждённого ACTIVE и успешного RECOVERY_CONSISTENCY gate
   (RECOVERY_CONSISTENCY_PASSED; RECOVERED ≠ PASSED). Возобновление доставки — только после
   RECOVERY_CONSISTENCY gate (identity 8 полей; epoch; **K == J
   точное равенство** H3 restored vs VPM confirmed; оба recovery
   завершены; нет пропусков/конфликтных RESET/незавершённых
   операций): J < K → BLOCK (без автоперескока), K < J → BLOCK
   (без автоотката), противоречие → RECOVERY_CONSISTENCY_UNPROVEN
   (fail-closed). A+2 остаётся правилом ТОЛЬКО сценария A. Полный
   протокол — H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL.md §2-§4;
   матрица R1…R16 — H7_3_4_RECOVERY_SCENARIO_MATRIX.md.

### 1.4. Инварианты watermark

1. `applied ≤ confirmed` (лексикография; переход применяется только
   к подтверждённому событию — §3).
2. Внутри эпохи confirmed растёт строго +1 по обычным событиям от
   A+2 (первое) — иначе fail-closed.
3. Никаких значений «по умолчанию»: до первого события эпохи
   confirmed = OPEN; якорь эпохи 1 — first-observation (§1.3.8).
4. RESET не обходит контроль последовательности: смежность эпох
   +1; правило A+2; якорь — из доверенного публичного источника;
   события старых эпох отклоняются; BASELINE_UNRESOLVED без якоря.

## 2. Роли и обязанности

| Участник | Обязанность (PD-20) |
|---|---|
| **Glue/оркестрация** | T-1-порядок доставки; после RESET — обязательная цепочка reinitialize+activate (H.5 R-5) до первого события; подтверждает КАЖДОЕ обработанное обычное событие через advance(); вызывает apply() только после RiskVerdict; доставляет ResetNotice до событий новой эпохи; получает ExecutionPrice от доверенного provider |
| **VPM** | watermark'и + якорь A; подтверждение только по advance(); переходы только после вердикта; валидация цены по якорям СИГНАЛА (без watermark-зависимости); fail-closed на нарушения |
| **RiskContext adapter (glue)** | контекст только при confirmed == (S.epoch, S.version_after); строго якоря сигнала (F-1) |
| **Risk Gate (H7.2.3)** | проверка переданного контекста — НЕ меняется |

## 3. Канонический конвейер (CORRECTION-2 — единый порядок; 10 шагов)

Четыре независимых понятия: **A** подтверждение события (advance);
**B** причинная валидность ExecutionPrice (по якорям сигнала); **C**
подтверждение обработки ТЕКУЩЕГО сигнала = тот же advance(S) до
контекста; **D** применение перехода (applied_watermark — только
внутри успешного state-changing apply()). Никакой цикличности.

```
Шаг 1  glue: получить SignalRecord S (элемент потока H.7.0)
Шаг 2  glue: структурная валидация S (DC-5; self-hash; signal_kind)
Шаг 3  glue: vpm.advance(rid, S.stream_epoch, S.state_version_after)
           — ЕДИНОЕ подтверждение события (для первого события эпохи
           сценария A: v == A+2; сценарий B — K+1 от восстановленного
           watermark, §1.3.9; далее v == confirmed+1; повтор — no-op)
Шаг 4  glue: проверить confirmed == (S.stream_epoch, S.state_version_after)
           РОВНО (после шага 3 выполнено по построению); иначе —
           протокольное нарушение glue, контекст не строится
Шаг 5  adapter: build RiskContext (F-1 СТРОГО:
           context.stream_epoch == S.stream_epoch;
           context.state_version == S.state_version_after)
       risk_gate.check(signal, context) → RiskVerdict
Шаг 6  verdict.allowed == False → позиционного изменения НЕТ
           (Ledger фиксирует отказ); событие уже подтверждено шагом 3
Шаг 7  verdict.allowed == True:
           glue получает ExecutionPrice от доверенного provider
       vpm.apply(signal, verdict, execution_price, view, ts):
           стражи 0–9 (POSITION_LIFECYCLE §3): связка пары;
           decision не в state-registry; подтверждение события
           (confirmed == S-якоря — шаг 4); валидация цены ПО ЯКОРЯМ
           СИГНАЛА (эпоха; decision-связь; state_version ≥
           S.state_version_after; price_source_policy) — БЕЗ
           watermark-зависимости; precision
Шаг 8  apply внутренне: переход или диагностический исход
Шаг 9  успешный state-changing переход → applied_watermark :=
           (S.epoch, S.state_version_after) РОВНО НА ЭТОМ ШАГЕ
           (внутри apply; диагностические исходы applied НЕ двигают)
Шаг 10 watermark'и согласованы (applied ≤ confirmed; событие S
           подтверждено ОДИН раз — шаг 3; повторный advance(S) —
           no-op); следующий сигнал — с шага 1
```

**Ключевая семантика (CORRECTION-2):**

* `advance()` — ЕДИНСТВЕННЫЙ канал подтверждения событий: вызывается
  ДО построения контекста (шаг 3), для ЛЮБОГО обработанного обычного
  события (с сигналом или без). `confirmed == S.version_after`
  гарантируется самим фактом шага 3 — отдельная проверка
  «confirmed == version − 1» ЗАПРЕЩЕНА (устаревшая семантика
  «confirmed ≥ version_after − 1» удалена из всех документов пакета;
  везде точное равенство после advance).
* Двойное продвижение одного события невозможно: повторный advance —
  no-op (§5 F-2); повторный apply — state-registry (PD-17).
* `applied` продвигается ТОЛЬКО при успешном state-changing переходе
  (шаг 9); при диагностическом/отказном apply applied НЕ меняется.
* Диагностические отказы цены/данных — retry до финального исхода;
  событие остаётся подтверждённым (шаг 3), позиция не меняется.
* Восстановление: replay восстанавливает confirmed/applied/якорь;
  после ошибки слоя — RESET.

### 3.1. Полнота префикса для построения контекста

Контекст для S строится ⇔ `confirmed == (S.stream_epoch,
S.state_version_after)` РОВНО (после advance(S) шага 3). Неравенства
«≥»/«−1» из предыдущих редакций удалены: строгое равенство —
единственная каноническая семантика (последовательный glue делает
равенство достижимым всегда; отклонение — нарушение порядка glue →
fail-closed). Состояние VPM в момент контекста: «все события до S
включительно обработаны конвейером; позиционный переход S не
применён» (применение — после вердикта, шаги 7-9). F-1 не ослаблен.

## 4. Причинность ExecutionPrice — БЕЗ watermark-зависимости

(Без изменений против H.7.3.2; сводка. Полный контракт —
EXECUTION_PRICE_PROVENANCE_CONTRACT.md §3.)

1. `execution_price.stream_epoch == S.stream_epoch` (строго);
2. `signal_decision_sha256 == S.decision_sha256`;
3. `state_version ≥ S.state_version_after` (не раньше формирования
   сигнала; верхней границы НЕТ — будущая цена легальна через
   LATER_EVENT);
4. `price_source_policy` {SAME_EVENT_LATER_POINT: те же event_id/
   sequence_number; LATER_EVENT: строго позже в той же эпохе} —
   согласованность с якорями;
5. все FORBIDDEN_PRICE_FALLBACKS запрещены; отсутствие/невалидность
   цены → EXECUTION_PRICE_REJECTED (диагностика; состояние не
   меняется; state-changing slot НЕ занимается; retry допустим).

## 5. Failure cases (детерминированные исходы)

| # | Случай | Обнаружение | Исход |
|---|---|---|---|
| F-1 | GAP_DETECTED: первое событие эпохи v ≠ A+2; или v > confirmed+1 | advance() | `PositionStateError`; слой приостанавливается до RESET; protocol_violation в журнал |
| F-2 | Повтор/отставание: advance(v) с v ≤ confirmed (та же эпоха, после открытия) | advance() | ИДЕМПОТЕНТНЫЙ no-op (без журнальной записи; состояние не меняется) |
| F-3 | EPOCH_MISMATCH: advance/apply/RESET с чужой эпохой; RESET без смежности +1; событие старой эпохи после RESET | advance()/apply()/on_reset() | `PositionStateError` |
| F-4 | BASELINE_UNRESOLVED: ResetNotice.state_version_after is None | on_reset()/advance()/apply() | `PositionStateError`; блокировка до RESET с якорем/recover |
| F-5 | DUPLICATE_EVENT | upstream-дедуп + F-2 + PD-17 | no-op / PositionStateError |
| F-6 | REPLAY_INCOMPLETE | recover() | UNRECOVERED: fail-closed |
| F-7 | WATERMARK_INCONSISTENT: applied > confirmed | инвариант после перехода | `PositionEvaluationError` |
| F-8 | apply при confirmed ≠ (S.epoch, S.version_after) | apply() страж | `PositionStateError` (PREFIX_NOT_CONFIRMED) |
| F-9 | RESET в середине последовательности | on_reset() | RESET_CLEARING при OPEN; epoch/якорь/watermark'и новой эпохи; сплошность от A+2 (сценарий A) / от восстановленного watermark (сценарий B, §1.3.9) |
| F-10 | Цена: причинность нарушена (§4) | apply() | EXECUTION_PRICE_REJECTED (диагностика; retry допустим) |
| F-11 | CONFLICTING_RESET: повторный notice той же эпохи с ДРУГИМ якорем (A' ≠ A) | on_reset() | `PositionStateError`; fail-closed (две версии одного сброса; R13) |
| F-12 | RECOVERY_CONSISTENCY_UNPROVEN: гейт восстановления не пройден/невыполним (J ≠ K; identity/epoch mismatch; recover не завершён; H3 не приведён в ACTIVE явным start()) | recovery gate (до возобновления доставки) | `PositionStateError`; доставка запрещена до внешнего RESET/нового согласованного восстановления (R4-R8, R12, R14, R17, R18) |

Инварианты: I-1 applied ≤ confirmed; I-2 сплошность от A+2 (сценарий
A) / от восстановленного watermark (сценарий B) / от bootstrap-якоря
эпохи 1; I-3 событие подтверждается ровно один раз (повтор — no-op);
I-4 applied двигается только успешным state-changing переходом;
I-5 watermark'и/якорь восстановимы из журнала бит-в-бит; I-6
восстановление обеих сторон — только из СВОИХ полных данных (H3
snapshot ↔ VPM journal не подменяют друг друга; trace H.3 ≠
PositionJournal); I-7 восстановленный watermark не подгоняется
автоматически (J ≠ K → fail-closed).

## 6. RESET-взаимодействие (сводка)

1. ResetNotice → on_reset(): валидация эпохи (смежность +1;
   устаревший/перепрыгивающий → StateError; повтор → no-op+
   observation); якорь A = notice.state_version_after (None →
   BASELINE_UNRESOLVED, §1.3.8); confirmed := OPEN; applied := None;
   при OPEN — RESET_CLEARING (PD-11); журнал сохранён.
2. glue: обязательная цепочка reinitialize() + activate() (H.5 R-5)
   до первого события новой эпохи.
3. Первое событие эпохи подтверждается advance с v == A+2 РОВНО
   (§1.3.1-§1.3.3; сценарий A); последующие — +1.
4. RESET не обходит контроль последовательности (§1.4.4).
5. После snapshot/restore (сценарий B) возобновление доставки —
   только после RECOVERY_CONSISTENCY gate; следующее событие ==
   восстановленный confirmed + 1 (§1.3.9).
6. Повторный notice той же эпохи с другим якорем → CONFLICTING_RESET
   (F-11) — не является идемпотентным повтором.

## 7. Восстановление после ошибки

1. PositionStateError → слой экземпляра приостановлен до RESET.
2. Диагностики цены/данных — retry (слой жив).
3. recover() — replay журнала: переходы + диагностики + ОБА
   watermark'а + якорь A + статус OPEN/открыто; до завершения —
   UNRECOVERED.
4. Дыры не «додумываются» → GAP_DETECTED при следующем advance.

## 8. Контрактные гарантии (итог)

1. Watermark не перескакивает через неподтверждённые обычные события
   (сплошность от A+2; I-2).
2. Baseline новой эпохи детерминирован публичными контрактами H.3/H.5
   и подтверждён тестами и трассировкой (CORRECTION-1; A+2 — не
   «константа без доказательства»: доказательство §1.3.1).
3. Никакой циклической зависимости watermark ↔ цена ↔ apply; единый
   канонический порядок шагов 1-10 (CORRECTION-2; матрица сценариев —
   H7_3_3_ADVANCE_APPLY_SCENARIO_MATRIX.md).
4. F-1 H7.2.3 строго; контекст только при точном подтверждённом
   событии сигнала.
5. applied продвигается только успешным state-changing переходом.
6. Все нарушения — детерминированный fail-closed.

## 9. Изменения против H.7.3.2 (сводка)

| # | H.7.3.2 | H.7.3.3 | Коррекция |
|---|---|---|---|
| 1 | epoch_baseline_version = ResetNotice.state_version_after − 1; первый advance = baseline+1 (= A) — НЕВЕРНО: A потреблён самим сбросом и обычным событием не порождается | epoch_baseline_version заменён на reset_version_anchor = A; первое событие эпохи == A+2 РОВНО (обязательный initialize потребляет A+1, эпоху сохраняет); доказательство §1.3.1 (код + тесты + трассировка) | CORRECTION-1 |
| 2 | Начальная эпоха: baseline 0 → первый advance «1» | Первый event эпохи 1 == 2 (initialize потребляет 1) или snapshot_version+1 при restore; first-observation anchoring с нижней границей v ≥ 2; зависимость bootstrap задокументирована | CORRECTION-1 |
| 3 | «confirmed ≥ (S.epoch, S.version_after − 1)» в §3.1/адаптере | Точное равенство confirmed == (S.epoch, S.version_after) везде (advance-first); «−1»-семантика удалена из всех документов пакета | CORRECTION-2 |
| 4 | applied продвигается apply() (формулировка) | Явно зафиксировано: applied продвигается ТОЛЬКО успешным state-changing переходом, внутри apply, ровно один раз; диагностические исходы applied не двигают | CORRECTION-2 |
| 5 | BASELINE_UNRESOLVED (было) | Сохранён; условие уточнено (отсутствие якоря A); добавлена явная архитектурная зависимость bootstrap-якоря эпохи 1 | CORRECTION-1 |
| 6 | Правило «первое событие == A+2» без скоупинга; формулировка (д) о снапшотах эпохи чрезмерно широка | A+2 ограничен сценарием A (первый OPEN→подтверждение переход); сценарий B: следующее событие == K+1 от восстановленного watermark (K == J строго; J≠K → fail-closed); RECOVERY_CONSISTENCY gate C-1…C-10; F-11 CONFLICTING_RESET; F-12 UNPROVEN | CORRECTION-1/2 H.7.3.4 |
