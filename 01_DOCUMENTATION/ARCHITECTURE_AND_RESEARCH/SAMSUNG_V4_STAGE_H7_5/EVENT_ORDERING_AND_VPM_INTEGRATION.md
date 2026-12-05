# SAMSUNG V4 — STAGE H.7.5 (PHASE 1.2: EVENT ORDERING, PRICE-TIME AND RESET CONSISTENCY)
# EVENT_ORDERING_AND_VPM_INTEGRATION — ПОРЯДОК СОБЫТИЙ S/T, WATERMARK VPM, ГИПОТЕЗА H5

**Дата:** 2026-12-05. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**База:** `44c1bf72d2e96384754138ad12c4e757d4e3f5cb` (main; родитель
`9045939…` — коммит интеграции владельцем PHASE 1.1; дед `9045939…` →
`44c1bf7…` = только 9 файлов настоящего пакета H7.5, ни один принятый
файл не изменён — все [ФАКТ] базлайна PHASE 1 действительны без
переинспекции).
**Статус:** протокол PD-20 (advance-only; CORRECTION-2) и все
watermark-контракты VPM — [ФАКТ] и НЕ ослабляются. FILL-режим
[ПРЕДЛОЖЕНИЕ/PROPOSED ED-15] — надстройка glue-протокола. Гипотеза H5
singleton-run (§5) — ЯВНО ГИПОТЕЗА, НЕ принятый факт; ЖЁСТКИЙ ГЕЙТ:
реализация НЕ стартует без выполнения доказательных обязательств
§5.7 (TOBL-H5-1…9), провал ЛЮБОГО из них — **[БЛОКИРОВАНО]**
эскалация владельцу; предложение изменить принятое поведение H5
КАК «автоматическое решение» ЗАПРЕЩЕНО (§9 задания PHASE 1.1).
**PHASE 1.1:** шаг 2/2b — bar_evidence (ED-23; P §1.4) и позиционный
handoff через PositionStateSource (ED-21; ARCH §4.7); §5.7 дополнен
TOBL-H5-7/8 (частичная доставка батча; детерминированный replay);
§9 дополнен сценариями E-T17…E-T22.
**PHASE 1.2 (CORRECTION A — событийный порядок и watermark VPM):**
устранено противоречие PHASE 1.1 между «первым ДОПУСТИМЫМ баром строго
после S» и обязательством PD-20 подтверждать КАЖДОЕ processed
accepted-событие advance(): промежуточное accepted-событие U сдвигает
confirmed watermark ЗАЯКОРЬ S, после чего apply(S) структурно невозможен
(guard 3 PREFIX_NOT_CONFIRMED [ФАКТ manager.py:645-679]). Введена
политика ОКНА ИСПОЛНЕНИЯ — [ПРЕДЛОЖЕНИЕ ED-27] (§1.3): событие
исполнения T обязано быть РОВНО следующим accepted-событием после S;
не-квалифицирующее следующее accepted-событие отменяет ордер ДО его
advance (новая причина EXECUTION_WINDOW_EXPIRED); ОЖИДАНИЕ
ПРОИЗВОЛЬНО ПОЗДНЕГО BAR_CLOSED — **[БЛОКИРОВАНО]** для H7.5 v1.
Канонический конвейер дополнен гейтом окна (шаг 2.0) и полной
watermark-трассировкой (§3.1.1); TOBL-гейт расширен до TOBL-H5-1…9
(§5.7-§5.8 — переоценка против политики окна); §9 дополнен E-T23.
Все [ФАКТ] — по базлайну `44c1bf7…` (дерево принятых файлов идентично
`b111f384…`/`9045939…`).
**Метки (легенда пакета — полная в ARCHITECTURE_H7_5.md):** [ФАКТ] ≡ [UPSTREAM FACT]; [ПРЕДЛОЖЕНИЕ] ≡ [PROPOSED]; [ВОПРОС ВЛАДЕЛЬЦУ] ≡ [OWNER DECISION REQUIRED]; [БЛОКИРОВАНО] ≡ [BLOCKED]; [ОТЛОЖЕНО] ≡ [DEFERRED].

---

## 1. Модель S/T и инвариант fill-before-advance

### 1.1. Определения

* **S (сигнальное событие)** — событие, чья обработка породила
  DecisionEvent D_S → SignalRecord S_rec → RiskVerdict V_S →
  VirtualOrder O. Якоря S: (stream_epoch, state_version_after,
  event_id, sequence_number) [ФАКТ DC-5].
* **T (событие исполнения)** — РОВНО СЛЕДУЮЩЕЕ accepted-событие после
  S в T-1-порядке потока rid, ПРИ УСЛОВИИ что оно квалифицирует как
  допустимый бар ордера (BAR_CLOSED, та же эпоха, seq строго после S,
  инструмент/прогон ордера — P §2.2); поставщик цены филла.
  **PHASE 1.2 (ED-27):** если следующее accepted-событие после S НЕ
  квалифицирует — ордер отменяется ДО advance этого события
  (EXECUTION_WINDOW_EXPIRED); ожидание более позднего qualifying-бара
  невозможно: промежуточные accepted-события сдвигают watermark
  (§1.3); отложенное исполнение — [БЛОКИРОВАНО] v1.

### 1.2. Инвариант fill-before-advance (INV-4) и инварианты окна (INV-17)

[ФАКТ precondition] `vpm.apply()` требует
`confirmed == (signal.stream_epoch, signal.state_version_after)` РОВНО
(guard 3; нарушение → PositionStateError PREFIX_NOT_CONFIRMED +
protocol_violation [ФАКТ manager.py:645-679]).

Следствие для филла, основанного на T: применение филла к ИСХОДНОМУ
сигналу S_rec/V_S должно произойти ДО advance(T); после успешного
apply(S) glue подтверждает T (advance(T)); только затем обрабатывается
текущий сигнал события T. Точная последовательность — §3.

**[PHASE 1.2 — INV-17, окно исполнения (ED-27)]** — два дополняющих
инварианта, делающих fill-before-advance РЕАЛИЗУЕМЫМ при произвольном
потоке событий:

* **INV-17a (окно = одно accepted-событие):** ордер, созданный из
  сигнала S, разрешается (fill или cancel) ДО advance первого
  accepted-события, следующего за S; ни одно accepted-событие не
  подтверждается advance() при открытом окне PENDING-ордера того же
  экземпляра. Enforcement: гейт окна шага 2.0 конвейера (§3.1) —
  публичная проверка `confirmed_watermark(rid) ==
  (S.stream_epoch, S.state_version_after)` ДО fill_created/cancel;
  структурный бэкстоп — guard 3 [ФАКТ].
* **INV-17b (пост-advance корректность):** после advance(E) НЕ
  существует PENDING-ордера, чей signal-якорь != confirmed watermark
  экземпляра. Нарушение (детекция на любом шаге) = дефект glue →
  execution_blocked (fail-closed; E §8); штатно невозможно по
  построению (гейт 2.0).

Не-accepted исходы доставки (H3_REJECTED / NO_INSTANCE_FOR_KEY /
NO_ACTIVE_TARGET / AMBIGUOUS_TARGET), DeliveryFailureNotice и
не-событийные уведомления НЕ двигают watermark (нет
state_version_after — подтверждать нечего [ФАКТ PD-20]) и окно НЕ
закрывают: окно потребляется ТОЛЬКО accepted-событиями.

[ФАКТ] повтор `advance(v ≤ confirmed)` — идемпотентный no-op;
`advance(v > confirmed+1)` → GAP_DETECTED; чужая эпоха →
EPOCH_MISMATCH [ФАКТ manager.py advance docstring]. Эти правила —
структурный бэкстоп порядка.

### 1.3. PHASE 1.2 CORRECTION A: анализ последовательности с промежуточными событиями (обязательный анализ §3.2-§3.3 задания)

**Анализируемая последовательность (пример задания):**

```
S → VPM.advance(S) → create order → U1 → VPM.advance(U1)
  → U2 → VPM.advance(U2) → T → Fill(S,T) → VPM.apply(S, …)
```

где S — сигнальное событие; U1, U2 — промежуточные accepted-события
(например MARKET_DATA_UPDATE); T — первый элигибильный BAR_CLOSED.

**Вердикт: ПОСЛЕДОВАТЕЛЬНОСТЬ НЕВАЛИДНА.** Побитовая трассировка
watermark'а [ФАКТ]:

| Момент | confirmed watermark (rid) | Обоснование |
|---|---|---|
| после advance(S) | (S.epoch, S.state_version_after) | PD-20 [ФАКТ] |
| после advance(U1) | (U1.epoch, U1.state_version_after) | PD-20: КАЖДОЕ processed событие подтверждается [ФАКТ EVENT_ORDERING_AND_FRESHNESS_PROTOCOL §3 таблица: «подтверждает КАЖДОЕ обработанное обычное событие через advance()»] |
| после advance(U2) | (U2.epoch, U2.state_version_after) | то же |
| в момент VPM.apply(S,…) | (U2.epoch, U2.state_version_after) ≠ (S.epoch, S.state_version_after) | guard 3: точное равенство обязательно → PositionStateError PREFIX_NOT_CONFIRMED + protocol_violation в PJ [ФАКТ manager.py:645-679] |

Иными словами: ЛЮБОЕ промежуточное accepted-событие между S и T,
обработанное по обязательному протоколу PD-20, необратимо сдвигает
confirmed watermark ЗАКЯКОРЬ S; позднейший apply(S) не проходит guard 3.
Формулировка PHASE 1.1 «первый допустимый бар строго после S»
(неявно допускавшая промежуточные не-баровые события, ср. прежний
E-T6) — НЕСОВМЕСТИМА с принятым watermark-контрактом и снимается
настоящей корректировкой.

**Обязательная оценка политик (§3.3 задания):**

| Вариант | Содержание | Совместимость с [ФАКТ] VPM | Вердикт |
|---|---|---|---|
| A | Первое accepted-событие после S обязано быть событием исполнения; если нет — отмена/истечение ордера ДО advance этого события | ДА: окно разрешается до сдвига watermark; apply либо выполняется в окне (guard 3 пройден), либо никогда не требуется; никакой очереди/буфера | ВАЛИДНА — принята за основу [ПРЕДЛОЖЕНИЕ ED-27] |
| B | Событие исполнения — только конкретное немедленно-следующее событие, со строгими проверками kind/causality | ДА: это binding-форма того же окна (BAR_CLOSED + инструмент + эпоха + seq > after_seq + accepted + якорная причинность P §3); без правила отмены A — неполна (что происходит при не-квалификации?) | ВАЛИДНА — сливается с A в единую политику [ПРЕДЛОЖЕНИЕ ED-27] |
| C-1 | Не advance'ить промежуточные события до филла (заморозка подтверждений) | НЕТ: нарушает PD-20 (advance — обязательное подтверждение КАЖДОГО processed события [ФАКТ]); следующий advance → GAP_DETECTED [ФАКТ] | ОТВЕРГНУТА |
| C-2 | Буферизация исходов в glue с задержкой advance до прихода T | НЕТ: это и есть «очередь, молча ждущая через сдвиги watermark» — прямо запрещена заданием; нарушает PD-20 и R-1-зеркало (ноль буферизации событий glue — §5.6 п.5) | ОТВЕРГНУТА |
| C-3 | Пере-анкорировка филла на «текущий» сигнал/решение по позиции watermark'а | НЕТ: меняет decision identity перехода (lineage ордера↔решения; PD-17 state-registry по decision) | ОТВЕРГНУТА |
| C-4 | Ретроактивное применение через реконструкцию watermark-состояния VPM | НЕТ: приватные структуры VPM; переписывание применённой истории; S-12/N-10-запреты [ФАКТ] | ОТВЕРГНУТА |

**Обязательное объявление (§3.3 задания):** политика «ожидать
произвольно поздний BAR_CLOSED» (отложенное исполнение через
промежуточные accepted-события) — **[БЛОКИРОВАНО / BLOCKED] для H7.5
v1**: ни один вариант, не изобретающий deferred-fill-возможность в
VPM (запрещено: VPM не изменяется), не совместим с guard 3 + PD-20.
Единственная валидная детерминированная политика — ОКНО ИСПОЛНЕНИЯ
(A+B, [ПРЕДЛОЖЕНИЕ ED-27]):

1. Окно ордера O(S) = ровно одно accepted-событие — первое после S.
2. В этом слоте ордер разрешается: fill+apply (если событие
   квалифицирует и цена/pre-flight прошли) ЛИБО cancel ДО advance
   (EXECUTION_WINDOW_EXPIRED / PRICE_EVIDENCE_*).
3. Не-accepted исходы окно не потребляют (§1.2); RESET-событие
   разрешает ордер по RESET-протоколу (R §5 — отмена PENDING до
   vpm.on_reset).
4. Следствие (честно): в потоке со тиками (MARKET_DATA_UPDATE между
   бар) ордер, созданный на закрытии бара, будет отменён на первом
   же промежуточном тике; филлы возможны только когда следующее
   accepted-событие экземпляра — квалифицирующий BAR_CLOSED того же
   инструмента/эпохи (например, бар-ориентированный поток экземпляра
   — операционный выбор владельца, не изменение контрактов).
   Ратификация ED-27 обязательна (U-17).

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
T-1-порядке — §5). **PHASE 1.2:** добавлен гейт окна (шаг 2.0,
[ПРЕДЛОЖЕНИЕ ED-27]) и watermark-трассировка (§3.1.1):

```
 Шаг 0  [H5] event_loop.run([E]) → DispatchOutcome (§5; singleton-вызов)
        [H3] state update E выполняется ВНУТРИ dispatch (payload→
        state_version_after; событие принято или отклонено)
 Шаг 1  [H6] adapter.build_input(E, outcome) → decide(inp) → result_E | None
        (reset-исход → RESET-протокол R §5; fill-фаза/шаги 5-7 на
        reset-событии не выполняются)

 --- FILL-ФАЗА (до advance!; окно INV-17a) ---
 Шаг 2  engine.fill_outstanding_orders(rid, bar_evidence(E), provider,
        state_source):
  2.0   ГЕЙТ ОКНА (ED-27): для КАЖДОГО PENDING-ордера O экземпляра rid
        (в порядке создания — record_index):
        окно открыто ⟺ confirmed_watermark(rid) ==
        (S_O.epoch, S_O.state_version_after) РОВНО [публичная проверка;
        advance(E) ещё НЕ выполнен];
        - E квалифицирует O (BAR_CLOSED; инструмент/прогон ордера;
          та же эпоха; seq > after_seq; accepted) → путь филла 2a-2c;
        - E НЕ квалифицирует (не-бар / чужой инструмент / чужая эпоха /
          seq ≤ after_seq) ИЛИ окно закрыто (дефект — §8) →
          append order_cancelled (reason=EXECUTION_WINDOW_EXPIRED;
          PENDING→CANCELLED) ДО advance(E); fill-путь не выполняется;
        - квалифицирует, но provider/pre-flight отказал →
          order_cancelled (PRICE_EVIDENCE_*) ДО advance(E) (ED-8).
   2a   provider.price_for(O, bar_evidence(E)) → ExecutionPrice | отказ
        [PHASE 1.1 ED-23: evidence несёт payload {bar: OHLCV}; P §1.4]
   2b   pre-flight (LIFECYCLE §6: структура; pair-binding; is_applied()
        == False [через PositionStateSource — ED-21; ARCH §4.7];
        элигибильность + ОКНО (§1.2 INV-17a); СВЕЖИЙ снимок позиции
        (PositionSnapshot); quantity-сверка; причинность цены публичной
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
        после fill-фазы → fill-before-advance И окно INV-17a выполнены)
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
          S_rec_E.sequence_number}; окно исполнения INV-17a открыто —
          разрешается на СЛЕДУЮЩЕМ accepted-событии, ED-27)
 Шаг 12 наблюдения аудита (glue; будущее — §11 ARCHITECTURE)
```

#### 3.1.1. Полная watermark-трассировка канонического конвейера (§3.4 задания PHASE 1.2)

Точная относительная позиция КАЖДОЙ операции к watermark'у VPM
(канонический случай: событие E = T — квалифицирующий бар ордера O(S);
confirmed до шага 0 == (S.epoch, S.state_version_after)):

| Шаг | Операция | confirmed до | confirmed после | applied после | Комментарий |
|---|---|---|---|---|---|
| 0 | доставка события E в run([E]); H3 state update; H5 dispatch | (S.epoch, S.ver) | (S.epoch, S.ver) | без изменений | watermark НЕ двигается диспетчеризацией; двигает ТОЛЬКО advance [ФАКТ PD-20] |
| 1 | decision construction: build_input(E,outcome) → decide(E) | (S.epoch, S.ver) | (S.epoch, S.ver) | — | чтения позиционно-якорены [ФАКТ decision_input.py:260-290] |
| 2.0 | гейт окна: confirmed == (S.epoch, S.ver)? для всех PENDING-ордеров rid | (S.epoch, S.ver) | (S.epoch, S.ver) | — | публичное чтение confirmed_watermark(rid) [ФАКТ manager.py:1709-1713]; cancel-ветка НЕ двигает watermark |
| 2a | price evidence acquisition: provider.price_for(O, BarEvidence(E)) | (S.epoch, S.ver) | (S.epoch, S.ver) | — | якоря цены == якоря E; без VPM-взаимодействия |
| 2b/2c | pre-flight; append fill_created (PENDING→FILLED) | (S.epoch, S.ver) | (S.epoch, S.ver) | — | append-before-state EJ; watermark не трогается филлом |
| 3 | VPM apply(S_rec, V, price) | (S.epoch, S.ver) — РОВНО ⇒ guard 3 пройден | (S.epoch, S.ver) | (S.epoch, S.ver) — РОВНО | ЕДИНСТВЕННАЯ точка сдвига applied; переход appended в PJ до мутации [ФАКТ apply docstring] |
| 4 | confirm_fill_applied → append fill_applied (FILLED→APPLIED) | (S.epoch, S.ver) | (S.epoch, S.ver) | (S.epoch, S.ver) | верификация якорей §3.3; watermark не двигается |
| 5-6 | Reader consume; SignalRecord создания события E | (S.epoch, S.ver) | (S.epoch, S.ver) | — | fill-фаза не создаёт элементов потока [ФАКТ consume docstring] |
| 7 | VPM advance(rid, E.epoch, E.ver) | (S.epoch, S.ver) | (E.epoch, E.ver) | (S.epoch, S.ver) | ЕДИНСТВЕННОЕ подтверждение E; выполняется ПОСЛЕ разрешения окна |
| 8 | проверка confirmed == (E.epoch, E.ver) РОВНО | (E.epoch, E.ver) | (E.epoch, E.ver) | — | PD-20 шаг 4 [ФАКТ] |
| 9 | RiskContext build + risk_gate.check(S_rec_E, …) | (E.epoch, E.ver) | (E.epoch, E.ver) | — | F-1 СТРОГО: контекст == якоря E; видит post-fill позицию |
| 10-11 | process_allowed_decision(S_rec_E, V_E) → order_created (новый ордер PENDING; окно открыто) | (E.epoch, E.ver) | (E.epoch, E.ver) | — | новый ордер разрешается на следующем accepted-событии (INV-17a) |
| 12 | аудит-наблюдения; следующий сигнал события E обрабатывается; следующий цикл начинается с шага 0 уже для события E+1 | (E.epoch, E.ver) | — | — | последующая обработка сигнала — шаги 5-11 того же цикла |

Инвариант трассировки: между шагами 0 и 7 confirmed НЕИЗМЕНЕН
(== якоря S); сдвиг confirmed — ровно один, в шаге 7; сдвиг applied —
ровно один, в шаге 3; cancel-ветка шага 2.0 не двигает ни один
watermark.

RESET-события (outcome.kind == "reset" / ResetNotice) обрабатываются
по RESET-протоколу (`RECOVERY_AND_RESET_PROTOCOL.md` §5) — fill-фаза
на reset-событии НЕ выполняется.

### 3.2. Соответствие PD-20 (доказательство нерасшения)

| Правило PD-20 [ФАКТ] | Сохранение в FILL-конвейере |
|---|---|
| подтверждение КАЖДОГО processed обычного события через advance | шаг 7 выполняется для КАЖДОГО accepted-события; fill-фаза/окно разрешаются ДО advance (шаг 2) — ни одно событие не остаётся неподтверждённым |
| advance ДО Risk Gate evaluation (шаг 3 → шаг 5) | шаг 7 перед шагом 9 — выполнено |
| confirmed == S-якоря РОВНО перед apply (шаг 4) | шаг 3 выполняется до шага 7 — инвариант INV-4 |
| ровно одно подтверждение на событие; повтор — no-op | шаг 7 один; fill-фаза не подтверждает события (применяет СТАРЫЙ сигнал) |
| applied — только внутри успешного apply (шаг 9 PD-20) | шаг 3 — штатный apply; ничего другого applied не двигает |
| F-1 строгое равенство контекста | шаг 9 после шага 7 — равенство выполнено по построению |
| glue получает ExecutionPrice от доверенного provider (PD-20 шаг 7) | шаг 2a — тот же домен доверия (EXECUTION_PRICE_POLICY §1) |
| порядок элементов потока Reader = порядок журнала H.6 = порядок доставки H.5 (T-1) | §4 — consume не перемещается |

Канонический 10-шаговый DIRECT-конвейер PD-20 не модифицируется:
FILL-конвейер — надстройка glue (гейт окна и шаги 2-4 вставлены до
шага 3 PD-20 для события T; шаг 7 PD-20 для сигнала S выполняется
в шаге 3 конвейера как apply исходного сигнала). Документ PD-20 не
изменяется.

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
| TOBL-H5-9 (PHASE 1.2) | Эквивалентность политики ОКНА ИСПОЛНЕНИЯ (ED-27): fill-before-advance + cancel-before-advance ведут себя ИДЕНТИЧНО в run(batch)-post-pass (последовательный проход по парам align() в merge-порядке: разрешение окна каждого события ДО его advance) и в interleaved run([e]) | журналы EJ/PJ и watermark-трассировки §3.1.1 побитово равны на корпусах: (i) S→T соседние; (ii) S→тик→T (cancel-ветка); (iii) S→несколько accepted→T; (iv) RESET следующим событием; (v) multi-instance интерливинг |

Каждое обязательство включает проверку сохранения ВСЕХ исходных
гарантий H5 (T-1 порядок, exactly-one-outcome-per-event P-7, R-1
без-памяти-между-вызовами, T-2 отказ-ветки, P-8 batch-атомарность
измеримо на корпусах) — ответ на §9 задания PHASE 1.1.

**Вердикт (PHASE 1.2):** гипотеза совместима со всеми [ФАКТ]-
контрактами H5/H6 и предварительно не противоречит ни одному принятому
правилу; НО она остаётся гипотезой до выполнения TOBL-H5-1…9.
Провал ЛЮБОГО обязательства — **БЛОКИРУЮЩАЯ архитектурная проблема**
([БЛОКИРОВАНО]): singleton-run отвергается, интеграция возвращается на
run(batch)-базлайн (fill-фаза/окно выполняются на post-batch проходе
glue по парам align() В merge-порядке: разрешение окна (fill или
cancel) ДО advance каждого события — TOBL-H5-9 фиксирует эквивалентность
этой формы interleaved-режиму; меняется мгновенность реакции —
отдельная ревизия), проблема эскалируется владельцу. Не скрывать
(§6.6 задания PHASE 1). **[ЗАПРЕЩЕНО]** предлагать изменение принятого
поведения H5 как «автоматическое решение» проблемы — H5 не
модифицируется (§9 задания PHASE 1.1).

### 5.8. PHASE 1.2 переоценка TOBL-H5-1…9 против политики окна (§3.5 задания)

Обязательное разделение уровней знания:

**[ФАКТ] — proven upstream facts (не пересматриваются):**
run(batch) обрабатывает полный батч без callback/interleaving-хука
[ФАКТ event_loop.py:198-293]; deterministic_stream_merge — публичная
чистая функция, тот же алгоритм, что внутри run() [ФАКТ
event_loop.py:124-178/230-232]; exactly-one-outcome-per-event P-7;
отказ-ветки T-2/T-2.1; R-1 без-памяти-между-вызовами; H6
align/build_input позиционно-якорены [ФАКТ decision_input.py:142-181/260-290].

**Логические аргументы (следуют из [ФАКТ], но не тождественны
эмпирической проверке):** порядок dispatch при merge-вычисленном
singleton-порядке == порядку run(batch) (та же чистая функция);
эволюция H3 пер-событие, без батч-зависимого состояния между
событиями; агрегация EventLoopResult восстанавливает контрактные поля
(§5.3); политика окна ED-27 выражается в обеих модах (разрешение окна
до advance каждого события в merge-порядке).

**Гипотезы (НЕ доказаны):** полная эквивалентность singleton-run
vs run(batch) по ВСЕМ наблюдаемым исходам (TOBL-H5-1…9);
отсутствие скрытых семантических различий сверх честного списка D1-D5.

**Тесты всё ещё требуются:** весь перечень TOBL-H5-1…9 (группа
E-T11/E-T22/E-T23). Ни один не выполнен на базлайне — это
архитектурный план доказательства, НЕ доказательство.

Покрытие обязательных случаев задания (§3.5):

| Случай | Покрытие | Статус |
|---|---|---|
| batch failure (отказ внутри/после батча) | D2 → обязательство §5.6 п.3 (fail-closed останов) + TOBL-H5-1/5/7 | тест требуется |
| RESET-границы (event-triggered внутри батча/на границе) | TOBL-H5-6; R §5 | тест требуется |
| API-RESET | D3 → §5.6 п.4 (только границы батчей; mid-batch — fail-closed) + TOBL-H5-6 | тест требуется |
| несколько runtime-инстансов | TOBL-H5-1 (корпуса 1-3 экземпляров); E-T8; §6 | тест требуется |
| отказы доставки (T-2/T-2.1 ветки) | TOBL-H5-5 | тест требуется |
| точная агрегация исходов (EventLoopResult) | D4 → §5.3 аргумент агрегации + TOBL-H5-1 | тест требуется |
| политика окна ED-27 в обеих модах | TOBL-H5-9 (новый, PHASE 1.2) | тест требуется |

Отличие singleton-merge (сохранение порядка) НЕ считается
доказательством эквивалентности: merge покрывает ТОЛЬКО порядок
dispatch, тогда как TOBL-H5-1…9 требуют побитового равенства исходов
всех слоёв, отказ-веток, RESET-семантики и агрегатов. Доказательство
не выполнено ⇒ интеграционный путь singleton-run остаётся
**[БЛОКИРОВАНО]** до прохождения гейта (U-2/U-16/B-2; TOBL-H5-1…9);
изменение H5 запрещено (§9 задания PHASE 1.1).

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
| advance(T) до fill-фазы (glue-дефект) | VPM guard 3: confirmed != S-якоря → PositionStateError PREFIX_NOT_CONFIRMED + protocol_violation [ФАКТ manager.py:645-679]; PHASE 1.2: гейт окна 2.0 предотвращает ДО fill_created (проверка confirmed == S-якорей публично) | переход НЕ применён; H.7.5: fill_created был → ордер заморожен FILLED + execution_blocked; владелец |
| apply(S) ПОСЛЕ advance(T) (то же, в другом порядке; PHASE 1.2: невозможно для PENDING-ордера штатно — окно разрешается до advance, INV-17a/17b; возникает только как дефект glue или аномалия recovery) | тот же guard 3; гейт окна 2.0 закрывает ордер ДО fill_created при сдвинутом watermark | то же |
| PENDING-ордер, переживший advance (нарушение INV-17b) | пост-проверка шага 8/гейт окна следующего события | execution_blocked (дефект glue; никакой тихой отмены задним числом); владелец |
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
| E-T6 | **(переписан PHASE 1.2)** Промежуточные события между S и T: (i) не-accepted исход между S и следующим accepted-событием — окно НЕ закрывается (нет advance); (ii) следующий accepted-событие — не-бар (SESSION_*/MARKET_DATA_UPDATE) → order_cancelled(EXECUTION_WINDOW_EXPIRED) ДО advance; (iii) следующий accepted-событие — BAR_CLOSED чужого инструмента → cancel ДО advance; (iv) sequence S→U1→U2→T (пример задания §3.2) НЕВАЛИДЕН по построению — apply(S) не выполняется ни в какой точке | гейт окна ED-27: cancel-before-advance; INV-17a/17b |
| E-T7 | Негатив: advance-до-филла; apply-после-advance | §8 |
| E-T8 | Мульти-инстанс: 2 rid, чередование M(h) | §6 |
| E-T9 | RESET при outstanding-ордере / при FILLED-не-apply | R §5-§7; сценарии 14-19 |
| E-T10 | Крэш-точки K0-K3 + восстановление | R §2 |
| E-T11 | H5 singleton-run TOBL-H5-1…9 (жёсткий гейт; PHASE 1.2: +TOBL-H5-9 окно) | §5.7-§5.8 |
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
| E-T23 (PHASE 1.2) | Окно исполнения ED-27 сквозно: (a) S→T-соседние: fill+apply до advance(T); (b) S→тик→T: cancel(EXECUTION_WINDOW_EXPIRED) до advance(тика); (c) S→U1→U2→T: ордер отменён на U1, T ничего не заполняет; (d) watermark-трассировка §3.1.1 побитово в run(batch)-post-pass и interleaved (TOBL-H5-9); (e) негатив: PENDING-ордер, переживший advance → execution_blocked | §1.2-§1.3; §3.1.1; E §5.8; ARCH §12.4 сценарии 1-3/8 |
