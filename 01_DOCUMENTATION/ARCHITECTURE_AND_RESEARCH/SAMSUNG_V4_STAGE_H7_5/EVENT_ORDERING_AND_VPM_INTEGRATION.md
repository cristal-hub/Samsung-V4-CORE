# SAMSUNG V4 — STAGE H.7.5 (PHASE 1.1: TARGETED ARCHITECTURE CORRECTIONS)
# EVENT_ORDERING_AND_VPM_INTEGRATION — ПОРЯДОК СОБЫТИЙ S/T, WATERMARK VPM, ГИПОТЕЗА H5

**Дата:** 2026-12-05. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**База:** `904593999c6dc6e9f2df4c1a3b8e091d12ac6f72` (main; родитель
`b111f384…` — базлайн PHASE 1).
**Статус:** протокол PD-20 (advance-only; CORRECTION-2) и все
watermark-контракты VPM — [ФАКТ] и НЕ ослабляются. FILL-режим
[ПРЕДЛОЖЕНИЕ/PROPOSED ED-15] — надстройка glue-протокола. Гипотеза H5
singleton-run (§5) — ЯВНО ГИПОТЕЗА, НЕ принятый факт; ЖЁСТКИЙ ГЕЙТ:
реализация НЕ стартует без выполнения доказательных обязательств
§5.7 (TOBL-H5-1…8), провал ЛЮБОГО из них — **[БЛОКИРОВАНО]**
эскалация владельцу; предложение изменить принятое поведение H5
КАК «автоматическое решение» ЗАПРЕЩЕНО (§9 задания PHASE 1.1).
**PHASE 1.1:** шаг 2/2b — bar_evidence (ED-23; P §1.4) и позиционный
handoff через PositionStateSource (ED-21; ARCH §4.7); §5.7 дополнен
TOBL-H5-7/8 (частичная доставка батча; детерминированный replay);
§9 дополнен сценариями E-T17…E-T22. Все [ФАКТ] — по базлайну
`9045939…`.
**Метки (легенда пакета — полная в ARCHITECTURE_H7_5.md):** [ФАКТ] ≡ [UPSTREAM FACT]; [ПРЕДЛОЖЕНИЕ] ≡ [PROPOSED]; [ВОПРОС ВЛАДЕЛЬЦУ] ≡ [OWNER DECISION REQUIRED]; [БЛОКИРОВАНО] ≡ [BLOCKED]; [ОТЛОЖЕНО] ≡ [DEFERRED].

---

## 1. Модель S/T и инвариант fill-before-advance

### 1.1. Определения

* **S (сигнальное событие)** — событие, чья обработка породила
  DecisionEvent D_S → SignalRecord S_rec → RiskVerdict V_S →
  VirtualOrder O. Якоря S: (stream_epoch, state_version_after,
  event_id, sequence_number) [ФАКТ DC-5].
* **T (событие исполнения)** — первый допустимый бар (BAR_CLOSED,
  accepted) строго после S той же эпохи (`EXECUTION_PRICE_POLICY.md`
  §2.2); поставщик цены филла.

### 1.2. Инвариант fill-before-advance (INV-4)

[ФАКТ precondition] `vpm.apply()` требует
`confirmed == (signal.stream_epoch, signal.state_version_after)` РОВНО
(guard 3; нарушение → PositionStateError PREFIX_NOT_CONFIRMED +
protocol_violation [ФАКТ manager.py:645-679]).

Следствие для филла, основанного на T: применение филла к ИСХОДНОМУ
сигналу S_rec/V_S должно произойти ДО advance(T); после успешного
apply(S) glue подтверждает T (advance(T)); только затем обрабатывается
текущий сигнал события T. Точная последовательность — §3.

[ФАКТ] повтор `advance(v ≤ confirmed)` — идемпотентный no-op;
`advance(v > confirmed+1)` → GAP_DETECTED; чужая эпоха →
EPOCH_MISMATCH [ФАКТ manager.py advance docstring]. Эти правила —
структурный бэкстоп порядка.

## 2. Watermark-контракты VPM (не изменяются)

| Контракт | Содержание | Ссылка [ФАКТ] |
|---|---|---|
| advance — единственный канал подтверждения | до контекста; для ЛЮБОГО обработанного обычного события | EVENT_ORDERING §3 шаг 3; CORRECTION-2 |
| открытие эпохи (сценарий A) | первое событие == A+2 РОВНО; A = ResetNotice.state_version_after | EVENT_ORDERING §1.3 (доказано H7_3_3_RESET_VERSION_TRACE) |
| сценарий B (после snapshot/restore) | следующее событие == K+1 от восстановленного watermark; только после start()+RECOVERY_CONSISTENCY gate | EVENT_ORDERING §1.3.9 |
| bootstrap эпохи 1 | first-observation, нижняя граница v ≥ 2 | EVENT_ORDERING §1.3.8 |
| applied продвигается | ТОЛЬКО успешным state-changing переходом, ровно один раз, внутри apply | EVENT_ORDERING §3 шаг 9 |
| F-1 (Risk Gate) | context.epoch == signal.stream_epoch И context.state_version == signal.state_version_after СТРОГО | [ФАКТ DATA_CONTRACTS_H7_2 §F-1] |
| диагностика/отказ apply | applied НЕ двигают; событие уже подтверждено advance | EVENT_ORDERING §3 |

H.7.5 не добавляет и не изменяет ни одного watermark-правила: все
подтверждения выполняет glue существующим `advance()`; H.7.5 читает
watermark'ы через публичные `confirmed_watermark(rid)`/
`applied_watermark(rid)` [ФАКТ manager.py:1709-1719].

## 3. Канонический FILL-конвейер (ED-15)

### 3.1. Последовательность на одно событие (accepted, kind="event")

Пер-событийный цикл glue в FILL-режиме (однопоточный; события в
T-1-порядке — §5):

```
 Шаг 0  [H5] event_loop.run([E]) → DispatchOutcome (§5; singleton-вызов)
 Шаг 1  [H6] adapter.build_input(E, outcome) → decide(inp) → result_E | None
        (при None — сброс/каденция: шаги 3-7 пропускаются, см. §4)

 --- FILL-ФАЗА (до advance!) ---
 Шаг 2  engine.fill_outstanding_orders(rid, bar_evidence(E), provider,
        state_source):
        для КАЖДОГО outstanding-ордера O экземпляра rid, чей
        eligible_bar_binding квалифицирует E (BAR_CLOSED, accepted,
        та же эпоха, seq строго после binding) — в порядке создания
        (record_index журнала; детерминизм):
   2a   provider.price_for(O, bar_evidence(E)) → ExecutionPrice | отказ
        [PHASE 1.1 ED-23: evidence несёт payload {bar: OHLCV}; P §1.4]
   2b   pre-flight (LIFECYCLE §6: структура; pair-binding; is_applied()
        == False [через PositionStateSource — ED-21; ARCH §4.7];
        элигибильность; СВЕЖИЙ снимок позиции (PositionSnapshot);
        quantity-сверка; причинность цены публичной
        validate_execution_price_causality)
   2c   append fill_created (ордер PENDING→FILLED; append-before-state)
        → возврат fill-обязательства glue
 Шаг 3  glue: vpm.apply(S_rec_исходный, V_исходный, execution_price)
        — confirmed всё ещё == (S.epoch, S.state_version_after) РОВНО
        (advance(E) ещё НЕ выполнен) → guard 3 выполнен
        → VPM append-ит собственный PositionTransition
        (OPENED/CLOSED; applied := якорь S внутри apply [ФАКТ шаг 9])
 Шаг 4  engine.confirm_fill_applied(fill_sha256, transition):
        верификация якорей (§3.3) → append fill_applied
        (ордер FILLED→APPLIED)

 --- ОБРАБОТКА ТЕКУЩЕГО СОБЫТИЯ (PD-20 без изменений) ---
 Шаг 5  reader.consume(event=E, outcome, result_E, engine) → элемент
        потока (0 или 1) [ФАКТ consume:558-586]
 Шаг 6  если DecisionEvent D_E: interpreter.interpret(D_E) → S_rec_E
 Шаг 7  glue: vpm.advance(rid, E.stream_epoch, E.state_version_after)
        — ЕДИНСТВЕННОЕ подтверждение события E (PD-20 шаг 3;
        после fill-фазы → fill-before-advance выполнен)
 Шаг 8  glue: проверка confirmed == (E.epoch, E.state_version_after)
        РОВНО (PD-20 шаг 4)
 Шаг 9  adapter: build RiskContext (F-1 СТРОГО; контекст видит
        post-fill состояние позиции — филлы шага 2 уже применены)
        risk_gate.check(S_rec_E, context) → V_E
 Шаг 10 V_E.allowed == False → позиционных действий нет (PD-20 шаг 6)
 Шаг 11 V_E.allowed == True:
        engine.process_allowed_decision(S_rec_E, V_E):
        - execution_enabled=False → order_not_created
          (EXECUTION_NOT_PERMITTED; audit-only; ED-18)
        - ENTRY при OPEN / EXIT при FLAT / outstanding-ордер слота /
          недоступное количество/направление → order_not_created
          (закрытые причины; LIFECYCLE §6/§7)
        - иначе → append order_created (ордер PENDING;
          eligible_bar_binding = {BAR_CLOSED, epoch, after_seq =
          S_rec_E.sequence_number})
 Шаг 12 наблюдения аудита (glue; будущее — §11 ARCHITECTURE)
```

RESET-события (outcome.kind == "reset" / ResetNotice) обрабатываются
по RESET-протоколу (`RECOVERY_AND_RESET_PROTOCOL.md` §5) — fill-фаза
на reset-событии НЕ выполняется.

### 3.2. Соответствие PD-20 (доказательство нерасшения)

| Правило PD-20 [ФАКТ] | Сохранение в FILL-конвейере |
|---|---|
| advance ДО Risk Gate evaluation (шаг 3 → шаг 5) | шаг 7 перед шагом 9 — выполнено |
| confirmed == S-якоря РОВНО перед apply (шаг 4) | шаг 3 выполняется до шага 7 — инвариант INV-4 |
| ровно одно подтверждение на событие; повтор — no-op | шаг 7 один; fill-фаза не подтверждает события (применяет СТАРЫЙ сигнал) |
| applied — только внутри успешного apply (шаг 9 PD-20) | шаг 3 — штатный apply; ничего другого applied не двигает |
| F-1 строгое равенство контекста | шаг 9 после шага 7 — равенство выполнено по построению |
| glue получает ExecutionPrice от доверенного provider (PD-20 шаг 7) | шаг 2a — тот же домен доверия (EXECUTION_PRICE_POLICY §1) |
| порядок элементов потока Reader = порядок журнала H.6 = порядок доставки H.5 (T-1) | §4 — consume не перемещается |

Канонический 10-шаговый DIRECT-конвейер PD-20 не модифицируется:
FILL-конвейер — надстройка glue (шаги 2-4 вставлены до шага 3 PD-20
для события T; шаг 7 PD-20 для сигнала S заменён отложенным
шагом 3). Документ PD-20 не изменяется.

### 3.3. Верификация якорей confirm_fill_applied (полный список; §6.8 задания)

Перед append fill_applied сравниваются ВСЕ доступные якоря:

| Якорь | Источник сравнения |
|---|---|
| runtime_instance_id | transition.runtime_instance_id == order.runtime_instance_id |
| execution_run_id | transition.execution_run_id == order.execution_run_id |
| decision_sha256 | transition.decision_sha256 == order.decision_sha256 |
| signal_sha256 | transition.signal_sha256 == order.signal_sha256 |
| verdict identity | transition.verdict_sha256 == order.verdict_sha256 |
| stream_epoch | transition.stream_epoch == order.stream_epoch |
| state_version | transition.state_version_after == order.state_version_after |
| event anchors | transition.event_id == S.event_id; sequence_number == S.sequence_number |
| execution_price_sha256 | transition.execution_price_sha256 == fill.execution_price.execution_price_sha256 |
| transition kind | OPENED (ENTRY-ордер) / CLOSED (EXIT-ордер) |
| transition identity | transition_sha256 присутствует; position_id согласован (OPENED → новый, CLOSED → закрываемый) |
| watermark | applied_watermark(rid) == (S.epoch, S.state_version_after) после apply |

Любое расхождение → ExecutionStateError + `execution_blocked`
(fail-closed; R §6.5 Outcome 3). Предварительный фильтр —
`is_applied(rid, decision_sha256)` [ФАКТ]: True до confirm → конфликт
применения (протокол); False после успешного apply → дефект glue.

## 4. Интеграция Reader (H.7.0)

* `reader.consume()` вызывается glue РОВНО на фактических вызовах
  decide() [ФАКТ consume docstring:558-586]; fill-фаза НЕ создаёт
  элементов потока Reader'а — порядок элементов DC-1/DC-2/DC-3/DC-4
  и их привязка к решениям не меняются.
* Порядок элементов потока = порядок записей журнала H.6 = порядок
  доставки H.5 (T-1) [ФАКТ DOWNSTREAM §3 инварианты] — сохранён
  (fill-фаза находится МЕЖДУ decide(E) и consume(E), не между
  элементами потока).
* ResetNotice обрабатывается glue по RESET-протоколу ДО любых
  событий новой эпохи [ФАКТ DOWNSTREAM §2 п.4 H.7.3.4].
* SuspensionNotice: glue прекращает действия по РЕШЕНИЯМ экземпляра
  (DC-3 [ФАКТ]); взаимодействие с уже созданными ордерами — §7.
* DeliveryFailureNotice: audit-only; fill-фаза/ордера не затрагиваются
  (ARCH §12.3 доп. сценарии).

## 5. Гипотеза H5 singleton-run (оценка; §6.6 задания)

### 5.1. Формулировка гипотезы

H5 `SequentialEventLoop.run(events)` обрабатывает ПОЛНЫЙ батч и не
имеет callback/interleaving-хука [ФАКТ event_loop.py:198-293: батч —
неизменяемый снимок; шаг 3 — последовательный dispatch без точек
входа; никаких lifecycle-переходов; R-1 — ничего не хранится между
вызовами run()]. ГИПОТЕЗА: pre-слияние детерминированной
последовательности событий и пособытийные вызовы `run([e])`
сохраняют ВСЕ семантики H5.

### 5.2. Факты, на которых построена оценка [ФАКТ]

1. `deterministic_stream_merge(events)` — ПУБЛИЧНАЯ чистая функция
   H.5 (event_loop.py:124-178; экспортируется) — РОВНО тот алгоритм
   T-1, который run() применяет к снимку (event_loop.py:230-232).
2. run() для singleton-батча: merge одного события == само событие;
   dispatch единственного события; РОВНО один исход.
3. H6-адаптер: `align(batch, result)` сам пере-вычисляет порядок
   через `deterministic_stream_merge` [ФАКТ decision_input.py:142-181]
   и требует пары (событие, исход) 1:1.
4. `build_input` читает execution_trace H.3 курсором, ЗАЯКОРЕННЫМ на
   (event_id, stream_epoch, state_version_after) — позиционно, а не
   по «живому» состоянию [ФАКТ decision_input.py:260-290]; никакой
   downstream-модуль не читает state_payload (проверено grep по
   decision_engine/decision_stream/signal_interpretation/risk_gate/
   virtual_position — единственное упоминание: docstring
   virtual_position/pricing.py:298, glue-источник).

### 5.3. Аргументы эквивалентности (не доказательство — план доказательства)

* **Порядок dispatch**: если glue вычисляет порядок РОВНО публичной
  `deterministic_stream_merge(batch)` и вызывает run([e]) в этом
  порядке, то порядок dispatch == порядку run(batch) (та же чистая
  функция над тем же множеством; singleton-merge тождественен).
* **Исходы H.3/H.5**: события доставляются диспетчеру в том же
  порядке; H.3 не хранит состояния МЕЖДУ событиями, зависящего от
  границ батча (state эволюционирует пер-событие) → эволюция
  состояния и исходы (в т.ч. дедуп, H3_REJECTED, state_version_after)
  идентичны.
* **Результат run()**: EventLoopResult пер-вызова агрегируется glue
  (processed_count = Σ; failed_count = Σ; has_failures; outcomes в
  порядке) — контрактные поля восстанавливаются точно.
* **H6**: build_input позиционно-якорен (5.2.4) → DecisionInput
  идентичен в обоих режимах; курсор чтения per-instance вперёд —
  порядок чтения сохранён.
* **exactly-one-outcome-per-event** [ФАКТ] сохраняется пер-вызов;
  повторных доставок/вторых исходов не существует (P-7/T-2 [ФАКТ]).

### 5.4. Возможные семантические различия (честный список)

| # | Различие | Оценка |
|---|---|---|
| D1 | Момент обработки downstream: run(batch) диспетчирует ВЕСЬ батч ДО первого decide; interleaved — decide(S) ДО dispatch(T) | Для H.3/H.6 различия НЕТ (чтения позиционно-якорены; downstream не пишет H.3). Различие наблюдаемо ТОЛЬКО для «живых» наблюдателей состояния H.3 (их в принятых слоях нет) |
| D2 | Окно отказа: исключение downstream после run(batch) оставляет H.3 продвинутым на весь батч; interleaved останавливает dispatch на текущем событии | Реально; требует явной fail-closed политики glue (§5.6 п.3) |
| D3 | Окно api-RESET: interleaved допускает api-сброс владельца МЕЖДУ событиями батча (H.3 в середине батча); run(batch) диспетчирует батч атомарно | Реально; политика glue: api-RESET обрабатывается ТОЛЬКО на границах батчей (§5.6 п.4); сброс в середине — fail-closed останов |
| D4 | Агрегат EventLoopResult: N singleton-результатов вместо одного | Форма, не семантика; glue агрегирует (5.3) |
| D5 | Ошибочный порядок при отказе glue использовать merge-функцию | Риск реализации; смягчение: обязательный запрет ре-имплементации порядка (§5.6 п.1) + интеграционный тест vs run(batch)-базлайн |

### 5.5. Поведение при RESET и отказах доставки

* RESET (event-triggered): ResetNotice — элемент потока; в
  interleaved-режиме обрабатывается на СВОЁМ событии (до событий
  новой эпохи) — идентично run(batch)-режиму; pending-ордера
  отменяются по RESET-протоколу (R §5).
* api-RESET: вне потока событий; только границы батчей (D3).
* Отказы доставки (T-2/T-2.1 [ФАКТ]): пер-событийные ветки
  AMBIGUOUS_TARGET/NO_INSTANCE_FOR_KEY/NO_ACTIVE_TARGET — семантика
  веток не зависит от размера батча; исход — РОВНО один DispatchOutcome.

### 5.6. Обязательства glue при singleton-run (ED-16)

1. Порядок — ТОЛЬКО публичная `deterministic_stream_merge(batch)`;
   ре-имплементация порядка glue ЗАПРЕЩЕНА.
2. Всякое событие батча должно быть dispatch-нуто (никаких пропусков
   без исхода — зеркально «каждое событие батча даёт исход» [ФАКТ]).
3. Отказ/исключение downstream → немедленный fail-closed останов
   цикла (никаких дальнейших run()-вызовов до вмешательства
   владельца; состояние H.3 «заморожено» на текущей точке — честная
   точка восстановления).
4. api-RESET — только на границах батчей; обнаруженный mid-batch
   сброс → fail-closed останов.
5. Ноль буферизации событий glue между событиями (зеркало R-1;
   pending-ордера H.7.5 — НЕ буферизация событий: это собственные
   объекты слоя, события не задерживаются и не ретранслируются —
   различие зафиксировано явно против формулировки «буферизация
   событий между батчами запрещена» [ФАКТ DOWNSTREAM §6]).

### 5.7. Доказательные обязательства (ЖЁСТКИЙ ГЕЙТ: реализация НЕ стартует без них)

| ID | Обязательство | Критерий |
|---|---|---|
| TOBL-H5-1 | Эквивалентность порядка: run(B) vs interleaved run([e_i]) на корпусах 1-3 потоков/1-3 экземпляров | кортежи DispatchOutcome побитово равны |
| TOBL-H5-2 | Эквивалентность H.3-эволюции: state_version/дедуп/trace | state_payload/trace идентичны после обоих режимов |
| TOBL-H5-3 | Эквивалентность H.6: DecisionResult/journal | побитово равны |
| TOBL-H5-4 | Эквивалентность downstream-слоёв (интерпретация/риск/позиция/исполнение) | journals побитово равны (с точностью до processing_timestamp вне identity) |
| TOBL-H5-5 | Отказ-ветки: H3_REJECTED/AMBIGUOUS/NO_INSTANCE в обоих режимах | исходы и последующее поведение равны |
| TOBL-H5-6 | RESET внутри/на границе батча | контракт §5.5 выполнен |
| TOBL-H5-7 (PHASE 1.1) | Частичная доставка батча: останов/отказ ПОСЛЕ доставки подмножества батча в interleaved-режиме; продолжение/восстановление | состояние и последующие исходы идентичны run(batch)-базлайну с тем же подмножеством; никаких скрытых догоняющих доставок |
| TOBL-H5-8 (PHASE 1.1) | Детерминированный replay: повтор singleton-последовательности воспроизводит конечное состояние run(batch) | побитовая идентичность журналов всех слоёв (кроме не-identity меток) |

Каждое обязательство включает проверку сохранения ВСЕХ исходных
гарантий H5 (T-1 порядок, exactly-one-outcome-per-event P-7, R-1
без-памяти-между-вызовами, T-2 отказ-ветки, P-8 batch-атомарность
измеримо на корпусах) — ответ на §9 задания PHASE 1.1.

**Вердикт (PHASE 1.1):** гипотеза совместима со всеми [ФАКТ]-
контрактами H5/H6 и предварительно не противоречит ни одному принятому
правилу; НО она остаётся гипотезой до выполнения TOBL-H5-1…8.
Провал ЛЮБОГО обязательства — **БЛОКИРУЮЩАЯ архитектурная проблема**
([БЛОКИРОВАНО]): singleton-run отвергается, интеграция возвращается на
run(batch)-базлайн (fill-фаза тогда выполняется на post-batch проходе
glue по парам align(), что сохраняет fill-before-advance ОТНОСИТЕЛЬНО
watermark-протокола, но меняет мгновенность реакции — отдельная
ревизия), проблема эскалируется владельцу. Не скрывать (§6.6 задания
PHASE 1). **[ЗАПРЕЩЕНО]** предлагать изменение принятого поведения H5
как «автоматическое решение» проблемы — H5 не модифицируется
(§9 задания PHASE 1.1).

## 6. Мульти-инстансное упорядочение (ARCH §12.3 доп. сценарии; E-T8)

* Порядок меж-поточного слияния M(h) интерливит экземпляры по
  event_time/instrument/run/epoch/seq [ФАКТ event_loop.py:100-121] —
  glue сохраняет ЕДИНЫЙ merged-порядок для dispatch И downstream.
* Fill-фаза события E касается ТОЛЬКО outstanding-ордеров
  `outcome.runtime_instance_id` (изоляция S-5 [ФАКТ]); ордера других
  экземпляров не затрагиваются.
* Реестры движка/журнал ключуются rid; `journal_for(rid)` —
  пер-экземплярная выборка [ED-13].
* RESET-протокол — пер-экземплярный: отменяются только ордера
  notice.runtime_instance_id; другие экземпляры продолжают (P-5/P-6
  изоляция [ФАКТ event_loop.py:51-56]).
* Приостановка одного экземпляра не останавливает другие (P-24
  [ФАКТ]).

### 6.2. Несколько событий/ордеров на одном событии

Разные инструменты одного rid → разные слоты → несколько
outstanding-ордеров могут квалифицировать ОДИН бар T: fill-фаза
обрабатывает их в порядке создания (record_index) — детерминировано;
после каждого apply watermark якоря РАЗНЫЙ (каждый apply — свой
сигнал) — конфликта watermark нет (INV-4 формулируется ПЕР-ОРДЕР:
apply(S_i) до advance(T); все apply(S_i) — до advance(T)).

## 7. Взаимодействие с приостановкой H.6 (P-24; ОТКРЫТЫЙ вопрос ED-17)

[ФАКТ] DC-3: downstream НЕ выполняет НИКАКИХ действий по решениям
экземпляра до ResetNotice; изоляция — другие экземпляры продолжают.

* Новые ордера: невозможны (решения экземпляра не поступают — decide
  приостановлен; Reader не выдаёт DecisionEvent) — автоматически.
* Уже созданные outstanding-ордера приостановленного экземпляра:
  [ПРЕДЛОЖЕНИЕ ED-17] филлы ПРОДОЛЖАЮТ применяться — ордер создан ДО
  приостановки; применение филла — действие по ОРДЕРУ (исполнение
  уже разрешённого обязательства), а не «действие по решению»;
  отмена уже созданного обязательства задним числом отсутствует в
  контрактах. Evidence-preserving альтернатива — заморозить fill-фазу
  suspended-экземпляра (ордера зависают до RESET; после RESET они
  старо-эпохальные → отменяются по RESET-протоколу). Выбор — владелец
  (ED-17; рекомендация — продолжение филлов, т.к. заморозка
  превращает каждый suspend в отложенную массовую отмену без
  контрактного основания).
* advance приостановленного экземпляра: протокол PD-20 подтверждает
  события независимо от решений (advance — не решение [ФАКТ]); glue
  продолжает advance — иначе GAP. Fill-фаза/advance не нарушают
  DC-3 (не являются действиями по решениям).

## 8. Нарушения порядка и их защита (ARCH §12.3 доп. сценарии; E-T7)

| Нарушение | Детекция | Исход |
|---|---|---|
| advance(T) до fill-фазы (glue-дефект) | VPM guard 3: confirmed != S-якоря → PositionStateError PREFIX_NOT_CONFIRMED + protocol_violation [ФАКТ manager.py:645-679] | переход НЕ применён; H.7.5: fill_created был → ордер заморожен FILLED + execution_blocked; владелец |
| apply(S) ПОСЛЕ advance(T) (то же, в другом порядке) | тот же guard 3 | то же |
| Повторный apply(S) (blind reapply) | state-registry guard 4b → PositionStateError [ФАКТ manager.py:691-707] | громкий отказ; НЕ считается идемпотентным успехом; fill_applied НЕ создаётся |
| Confirm без перехода | is_applied == False | ExecutionStateError + execution_blocked |
| Переход без fill_created (чужой apply в FILL-режиме) | confirm-протокол: order_for() не находит ордер; кросс-журнальный гейт (R §4) | execution_blocked; инцидент владельцу |

Превентивные требования к glue: порядок §3 обязателен; интеграционные
тесты E §9 (включая негативный E-T7) фиксируют поведение.

## 9. Интеграционные тестовые сценарии (план; детализация — ROADMAP §3)

| ID | Сценарий | Проверяет |
|---|---|---|
| E-T1 | Канонический FILL-конвейер: S (BAR_CLOSED i) → T (BAR_CLOSED i+1) | порядок шагов; watermark; EJ/PJ согласованы |
| E-T2 | ENTRY LONG/SHORT side-маппинг | ED-2 |
| E-T3 | EXIT полный remaining_qty | ED-9; PD-5 |
| E-T4 | fill-before-advance: сдвиг advance(T) на шаг раньше → PREFIX_NOT_CONFIRMED | §8; ARCH §12.3 доп. |
| E-T5 | Два ордера (разные инструменты) на одном баре T | §6.2 порядок создания |
| E-T6 | Non-bar события между S и T (SESSION_*) | элигибильность: ожидание BAR_CLOSED |
| E-T7 | Негатив: advance-до-филла; apply-после-advance | §8 |
| E-T8 | Мульти-инстанс: 2 rid, чередование M(h) | §6 |
| E-T9 | RESET при outstanding-ордере / при FILLED-не-apply | R §5-§7; сценарии 14-19 |
| E-T10 | Крэш-точки K0-K3 + восстановление | R §2 |
| E-T11 | H5 singleton-run TOBL-H5-1…8 (жёсткий гейт) | §5.7 |
| E-T12 | Не-accepted бар → skip-политика (и альтернатива cancel) | ED-6 |
| E-T13 | Ценовые отказы → ORDER_CANCELLED, без fallback | ED-8; P §4 |
| E-T14 | Дубликат сигнала / конфликт | LIFECYCLE §3 |
| E-T15 | Приостановка: новые ордера невозможны; политика ED-17 | §7 |
| E-T16 | execution_enabled=False: сквозной порядок | ED-18; сценарий 21 |
| E-T17 (PHASE 1.1) | Позиционный handoff: свежий/устаревший/отсутствующий/неоднозначный снимок; policy-сверка | ED-21; ARCH §4.7; сценарии 1-9 |
| E-T18 (PHASE 1.1) | Реконструкция входов: recovery_inputs полны/неполны/искажены; Option B-резолвер согласен/расходится/недоступен | ED-22; R §8; сценарии 10-13 |
| E-T19 (PHASE 1.1) | Окно K2 + RESET: РОВНО три исхода (Outcome 1/2/3); late-ack ветки §7.1/§7.2 | ED-25; R §6-§7; сценарии 15-19 |
| E-T20 (PHASE 1.1) | BarEvidence: полный payload / голый anchor / чужой payload / пропущенный open / чужая эпоха | ED-23; P §1.4; сценарии 22-24 |
| E-T21 (PHASE 1.1) | Рестарт с непустым EJ: recover + EXG + RESET-сверка §7.3 | R §7.3; сценарий 18 |
| E-T22 (PHASE 1.1) | Частичная доставка батча и детерминированный replay (интерфейс TOBL-H5-7/8) | E §5.7 |
