# SAMSUNG V4 — STAGE H.7.5 (PHASE 1.2: EVENT ORDERING, PRICE-TIME AND RESET CONSISTENCY)
# RECOVERY_AND_RESET_PROTOCOL — ПРОТОКОЛ ДВУХ ЖУРНАЛОВ, ТОЧКИ СБОЯ, RESET, РЕКОНСТРУКЦИЯ ВХОДОВ

**Дата:** 2026-12-05. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**База:** `44c1bf72d2e96384754138ad12c4e757d4e3f5cb` (main; родитель
`9045939…` — коммит интеграции PHASE 1.1; дед `9045939…` → `44c1bf7…`
= только 9 файлов пакета H7.5; все [ФАКТ] действительны без
переинспекции). **PHASE 1.1:** добавлены §6 (RESET и
окно K2 — РОВНО три исхода; ED-25), §7 (RESET-согласование при
несимметричных сбоях и рестарте с непустым журналом), §8
(восстановление исходных входных объектов apply(); ED-22).
Используются ТОЛЬКО публичные API VPM, включая `is_applied()` и
`transition_for()` [ФАКТ manager.py:1675-1695]. Все [ФАКТ] — по
базлайну `44c1bf7…` (дерево принятых файлов идентично
`b111f384…`/`9045939…`). Граница честности: v1 H.7.5 — in-memory;
durable restart/snapshot — H.7.6 (§10); in-memory журнал НЕ переживает
завершение процесса.
**Фундаментальный принцип PHASE 1.1 (INV-15):** отсутствие
`fill_applied` в ExecutionJournal НИКОГДА не доказывает, что VPM не
применил филл. [ПРЕДЛОЖЕНИЕ/PROPOSED — ратификация ED-22/ED-25 в ТЗ.]
**PHASE 1.2 (CORRECTION C — RESET/K2-согласованность, §5 задания):**
(а) §5.3 пере-формулирован: БЕЗУСЛОВНОЕ правило «FILLED old-epoch →
VOIDED» СНЯТО — все FILLED-без-ack ордера старой эпохи разрешаются
ИСКЛЮЧИТЕЛЬНО протоколом трёх исходов §6 (RESET не перезаписывает
историю применений VPM — INV-18); определены раздельные поведения
для всех пяти состояний (§5.3); (б) §2 расширена до полной матрицы
сбоев шести именованных точек мутации с колонками
доказательства/публичные API/разрешено/запрещено/исход (§2.1-§2.2);
(в) §3.2 уточнён условием открытого окна (ED-27); (г) §6.6 дополнен
явным инвариантом неизменности истории применений VPM.
**Метки (легенда пакета — полная в ARCHITECTURE_H7_5.md):** [ФАКТ] ≡ [UPSTREAM FACT]; [ПРЕДЛОЖЕНИЕ] ≡ [PROPOSED]; [ВОПРОС ВЛАДЕЛЬЦУ] ≡ [OWNER DECISION REQUIRED]; [БЛОКИРОВАНО] ≡ [BLOCKED]; [ОТЛОЖЕНО] ≡ [DEFERRED].

---

## 1. Протокол двух журналов (кросс-журнальное применение)

### 1.1. Канонические шаги (ED-10)

```
Шаг 1  EJ: append fill_created            (ордер PENDING→FILLED)
Шаг 2  glue: vpm.apply(S_rec, V_S, ExecutionPrice)
       PJ: VPM append-ит PositionTransition (свой журнал, свой хеш)
Шаг 3  EJ: append fill_applied            (ордер FILLED→APPLIED)
       — СТРОГО ПОСЛЕ верификации якорей через is_applied()/transition_for()
         (полный список якорей — EVENT_ORDERING §3.3)
```

* Единый писатель EJ — движок; единственный писатель PJ — VPM
  [ФАКТ PD-19]; H.7.5 НИКОГДА не пишет в PJ и не мутирует VPM вне
  штатного apply, выполняемого glue (§4 задания).
* Append-before-state на ОБЕИХ сторонах: EJ-запись до мутации
  реестров движка (INV-6); VPM append-before-state — принятый
  контракт [ФАКТ manager.py advance/apply docstrings].
* Слепой повторный apply ЗАПРЕЩЁН: повторный apply VPM —
  PositionStateError (state-registry) [ФАКТ manager.py guard 4b] —
  это НЕ успешный идемпотентный replay (§6.8 задания); идемпотентность
  достигается pre-checks (§3.2), а не повторами apply.

### 1.2. Свойства протокола

1. РОВНО ОДНОКРАТНОСТЬ: между fill_created и fill_applied существует
   максимум один успешный переход; состояние «fill_applied без
   перехода»/«переход без fill_created» — протокол-инцидент (§4).
2. Атомарность отсутствует BY DESIGN (два независимых append-only
   журнала): согласованность достигается точками сбоя §2 и
   завершением §3, а не транзакциями.
3. Идемпотентность каждого шага: fill_created — no-op при повторе
   (content-dedup); apply — выполняется один раз, pre-check
   is_applied(); fill_applied — no-op при повторе (same
   transition_binding), конфликт — fail-closed.

## 2. Матрица точек сбоя (крэш между каждой парой шагов)

Обозначения: EJ = ExecutionJournal; PJ = PositionJournal; «переход» =
PositionTransition для decision_sha256 сигнала S.

| Точка | Момент сбоя | Состояние после сбоя | Детекция при recovery | Действие восстановления |
|---|---|---|---|---|
| K0 | после order_created, до fill-фазы | ордер PENDING; EJ: order_created; PJ: нет перехода | replay EJ: ордер PENDING; is_applied()==False | продолжение штатного протокола на допустимом баре (или отмена по RESET-протоколу) |
| K1 | после fill_created, до vpm.apply | ордер FILLED; EJ: fill_created; PJ: НЕТ перехода | replay EJ: FILLED без fill_applied; is_applied()==False | завершение: glue выполняет vpm.apply → confirm (шаги 2-3) |
| K2 | после перехода VPM, до fill_applied | ордер FILLED; EJ: fill_created; PJ: переход ЕСТЬ | replay EJ: FILLED без fill_applied; is_applied()==True; transition_for() возвращает переход | верификация якорей (EVENT_ORDERING §3.3) → append fill_applied (recovery-завершение; ордер FILLED→APPLIED). **PHASE 1.1:** если за окном K2 последовал RESET — решение ТОЛЬКО по протоколу трёх исходов §6 (отсутствие ack НЕ доказывает неприменение); после VPM-reset реестры очищены — доказательство ищется в PJ (§6.2 п.3) |
| K3 | после fill_applied | ордер APPLIED; EJ: полная тройка; PJ: переход | replay: всё согласовано | НЕТ действий (K3 — чистое завершение) |
| KA | ВНУТРИ append (частичная/дефектная запись) | журнал дефектен | verify_continuity()/verify_record() при replay [ED-13; прецедент PositionJournal verify_continuity [ФАКТ journal.py:186]] | UNRECOVERED fail-closed (PD-13-зеркало); владелец |
| KB | сбой glue ПОСЛЕ apply-исключения (диагностика цены не должна существовать после pre-flight — §LIFECYCLE 6) | ордер FILLED; перехода нет; EJ: fill_created | apply-исключение = протокольное нарушение | execution_blocked; владелец (автомата ордера не нарушаем — §LIFECYCLE 1.3) |

Все точки K0-K3 — идемпотентно возобновляемые: повторная доставка
события T glue (или продолжение протокола) не создаёт дублей
(pre-checks §3.2). Кросс-журнальные RESET-точки — §5.4.

### 2.1. Полная матрица точек сбоя шести именованных мутаций (§5.4 задания PHASE 1.2)

Обязательные точки: до/после КАЖДОГО append/мутации из списка
{ORDER_CREATED; FILL_CREATED; VPM PositionTransition; FILL_APPLIED;
RESET_CANCELLED; VPM RESET}. Колонки: доказательства восстановления;
публичные API; разрешённое действие; ЗАПРЕЩЁННОЕ действие; исход
(recoverable / terminal / blocked). K-имена §2 соответствуют
«после»-вариантам точек.

| # | Точка сбоя | EJ после сбоя | VPM/PJ после сбоя | Доказательства восстановления | Публичные API | Разрешено | Запрещено | Исход |
|---|---|---|---|---|---|---|---|---|
| M1a | ДО append order_created | записи ордера нет; (upstream-журналы SignalJournal/RiskJournal могли уже содержать signal/verdict) | без изменений | EJ-записи ордера НЕТ ⇒ ордер не существовал | is_applied (False авторитетно при живой эпохе); journal_for | НЕТ действий: ордер не восстанавливается; решение остаётся неисполненным (audit-only) | реконструировать ордер из upstream-журналов (фантомный ордер; нарушение N-12-монополии события создания) | recoverable-no-op: продолжение потока; окно ещё не открывалось |
| M1b | ПОСЛЕ order_created (= K0) | order_created; ордер PENDING | без изменений | order_created payload (родословная, binding, конфиг) | replay EJ; confirmed/applied_watermark; is_applied | recover() → ордер PENDING восстановлен; окно разрешается следующим accepted-событием (ED-27: fill или EXECUTION_WINDOW_EXPIRED-cancel) или RESET-отмена | применение филла без события-окна; fabricating fill | recoverable |
| M2a | ДО append fill_created | order_created; ордер PENDING | без изменений | ордер PENDING; is_applied==False | confirmed_watermark (проверка окна); is_applied | повтор fill-фазы при открытом окне на продолжении обработки T (идемпотентно, pre-checks §3.2) | заполнение по чужому бару; fallback цены | recoverable (при открытом окне); при закрытом окне — ED-27/§4 |
| M2b | ПОСЛЕ fill_created, ДО VPM-перехода (= K1) | fill_created (+recovery_inputs ED-22); ордер FILLED | перехода НЕТ; is_applied==False (авторитетно при живой pre-reset эпохе) | fill_created payload; recovery_inputs | is_applied; transition_for; confirmed_watermark | завершение шагов 2-3 (apply из recovery_inputs → confirm) при ОТКРЫТОМ окне (§3.2); при закрытом окне/RESET — §5-§6 | повторный вызов provider (P §1.3); применение после сдвига watermark; слепой reapply | recoverable при открытом окне; иначе blocked/Outcome-протокол |
| M3a | ВНУТРИ VPM-перехода (apply упал до собственного append) | fill_created; ордер FILLED | перехода НЕТ (VPM append-before-state [ФАКТ]) | fill_created; is_applied==False | is_applied; transition_for | повторный штатный apply (идемпотентно по pre-check §3.2 п.2; guard-и VPM — бэкстоп [ФАКТ]) | интерпретация отказа apply как «применено» | recoverable |
| M3b | ПОСЛЕ VPM PositionTransition, ДО fill_applied (= K2 — критическое окно) | fill_created; fill_applied ОТСУТСТВУЕТ | переход ЕСТЬ (реестры или PJ) | PJ-переход: transition_for(rid, decision_sha256); is_applied==True | is_applied; transition_for; (после VPM-reset) публичное чтение vpm.journal glue | Outcome 1 §6.3: verify ВСЕХ якорей → append fill_applied (recovery) | **отсутствие fill_applied как доказательство неприменения (INV-15)**; авто-VOID; повторный apply | recoverable (Outcome 1); после RESET — ТОЛЬКО §6 |
| M4a | ДО append fill_applied | fill_created; ack нет | переход ЕСТЬ | то же M3b | то же M3b | то же M3b (Outcome 1) | то же M3b | recoverable |
| M4b | ПОСЛЕ fill_applied (= K3) | полная тройка fill_created/apply + ack; ордер APPLIED | переход ЕСТЬ | согласовано | verify-чтения | НЕТ действий (чистое завершение) | любая ретро-обработка APPLIED | terminal-complete |
| M5a | ДО append reset_cancelled (шаги 2-3 RESET не записаны; vpm.on_reset не выполнен) | old-epoch ордера без reset-записей | сброса нет; реестры авторитетны | признаки: reset_version_anchor прежний; confirmed != "OPEN" новой эпохи | reset_version_anchor; confirmed_watermark; epoch_floor | штатное начало RESET-протокола §5.1 (шаги 2-3 с Outcome-инспекцией §6) | vpm.on_reset ДО отмен/инспекции (нарушение порядка шагов) | recoverable |
| M5b | ПОСЛЕ append reset_cancelled, ДО vpm.on_reset (= RK1) | reset_cancelled; отмены/Outcome-записи зафиксированы | сброса нет | EJ reset-записи + признаки VPM «сброс не выполнен» | те же | повторная доставка ResetNotice → vpm.on_reset (первый полный сброс); §7.2 | дублирование EJ-шагов 2-3 | recoverable (§7.2) |
| M5c | ПОСЛЕ vpm.on_reset, ДО reset-записей EJ (= RK1b / §7.1) | old-epoch ордера БЕЗ reset-записей | VPM в новой эпохе (anchor == notice.state_version_after; epoch_floor продвинут) | публичные признаки VPM-сброса при отсутствии EJ reset_cancelled | reset_version_anchor; confirmed_watermark; epoch_floor; vpm.journal (PJ-инспекция glue) | late-ack §7.1: ретро-шаги 2-3 + Outcome-инспекция (реестры пусты ⇒ PJ) + append reset_cancelled(late) | дублирование vpm.on_reset; реконструкция по памяти (мимо журналов) | recoverable по §7.1; расхождение — blocked |
| M6a | ВНУТРИ vpm.on_reset (до/после внутреннего append RESET_CLEARING) | по позиции: M5a/M5b-подобные | VPM-состояние либо старое, либо новая эпоха (частичность исключена append-before-state VPM [ФАКТ]) | комбинация признаков M5a/M5b | те же | разбор по §7.4 сводной матрице (каждая ветка РОВНО один раз) | «дочистка» VPM напрямую (H.7.5 не пишет VPM) | recoverable/по §7.4 |
| M6b | ПОСЛЕ VPM RESET, ДО verify_reset_consistency (= RK2) | reset-записи (если шаги 2-3 успели) | новая эпоха | — | verify-чтения (шаг 5) | перезапуск verify (идемпотентные публичные чтения) | мутации | recoverable |
| KA | дефект записи ЛЮБОГО EJ-append (частичная/дефектная запись) | журнал дефектен | — | verify_record/verify_continuity/rebuild_payload [ED-13] | verify-функции EJ | НЕТ: UNRECOVERED fail-closed (PD-13-зеркало); владелец | молчаливая починка журнала; пропуск дефектной записи | blocked-terminal (владелец) |
| KB | отказ glue ПОСЛЕ apply-исключения (диагностика цены не существует после pre-flight) | fill_created | перехода нет | apply-исключение = протокольное нарушение | is_applied (False) | execution_blocked; владелец (автомат ордера не нарушается — LIFECYCLE §1.3) | повтор apply без разбора; тихое продолжение | blocked |

Правила чтения матрицы: (i) во ВСЕХ строках отсутствие `fill_applied`
НЕ является доказательством неприменения (INV-15) — доказательство
только VPM/PJ через публичные API; (ii) append-before-state
(INV-6/EJ; [ФАКТ] VPM) исключает «мутация без записи» внутри одного
слоя — несимметрия возможна ТОЛЬКО МЕЖДУ слоями (EJ↔VPM) или при
сбое glue-порядка; (iii) любая ветка, чья согласованность непоказуема,
— Outcome 3/EXECUTION_BLOCKED (§9), разблокировка — только владелец.

## 3. Recovery движка (replay собственного журнала)

### 3.1. Модель (PD-13-зеркало [ФАКТ])

1. Движок стартует в статусе UNRECOVERED: все протокольные операции
   → ExecutionStateError (fail-closed; «притворяться, что состояние
   сохранилось» структурно невозможно — нет snapshot-механизма).
2. `recover()` = детерминированный replay ТОЛЬКО СОБСТВЕННОГО
   ExecutionJournal (восстановление из чужих данных запрещено;
   прецедент AL-2 [ФАКТ audit_ledger/journal.py:77-86]):
   * валидация каждой записи (verify_record; порядок record_index;
     непрерывность);
   * восстановление реестров: ордера/филлы и их состояния,
     content-dedup, конфликт-реестр, state-registry применённых
     решений, voided-филлы, блокировки;
   * пер-записная сверка с PJ НЕ входит в собственный replay —
     выполняется кросс-журнальным гейтом (§4).
3. Успех → append `recovery_ack` {recovered_record_count,
   journal_digest, execution_config_sha256} → статус RECOVERED
   (RECOVERED_EMPTY для пустого журнала; None-реестр не создаётся —
   прецедент H7.3.1 корректировки №3 [ФАКТ manager.py docstring]).
4. Расхождение конфигурации (execution_config_sha256 реинжектированного
   журнала != текущей конфигурации) → UNRECOVERED fail-closed
   (чужой прогон не «продолжается»; прецедент AL-1 recovery-правила
   [ФАКТ DATA_CONTRACTS_H7_4 §3(в)]).

### 3.2. Идемпотентные pre-checks завершения протокола (алгоритм)

Для каждого FILLED-без-fill_applied ордера после recover():

```
1. transition_exists = is_applied(rid, decision_sha256)  [ФАКТ публично]
2. if not transition_exists:
       # K1: обязательство живо; glue завершает шаги 2-3
       ПРЕДПОСЫЛКА (PHASE 1.2, ED-27): ОКНО ИСПОЛНЕНИЯ открыто —
       confirmed_watermark(rid) == (S.epoch, S.state_version_after)
       РОВНО (публичная проверка; advance(T) не выполнялся — иначе
       guard 3 отвергнет apply). Цена — ИСКЛЮЧИТЕЛЬНО из
       recovery_inputs fill_created (ED-22; повторный вызов provider
       ЗАПРЕЩЕН — P §1.3).
       при доставке/продолжении события T' eligible-класса при
       открытом окне — штатный протокол;
       если окно закрылось без применения (advance(T) уже выполнен
       или эпоха сменилась) и затем был RESET — §5/§6 (отмена/
       вуалирование ТОЛЬКО по трём исходам); если окно закрылось
       без RESET — кросс-журнальный гейт решает (§4: продолжение
       невозможно без повторной доставки события — правило ниже)
3. if transition_exists:
       # K2: verify якорей transition_for(rid, decision_sha256)
       совпали → append fill_applied (FILLED→APPLIED)
       не совпали → execution_blocked (§4)
```

Правило «пропущенного бара» (PHASE 1.2: правило «закрытого окна»):
если K1-ордер остался незавершённым, а окно исполнения закрылось без
применения (событие T было обработано до сбоя с последующим advance,
либо поток не возобновляется), и НОВАЯ доставка T невозможна
(события не ретранслируются — R-1-зеркало
[ФАКТ DOWNSTREAM §6]), то завершение K1 невозможно БЕЗ повторной
доставки: гейт §4 фиксирует несогласованность и — по умолчанию —
блокирует исполнение экземпляра до вмешательства владельца
(fail-closed; автоматического «применения по следующему бару» НЕТ —
это был бы fallback цены, запрещённый §6.5 задания). Альтернативная
политика (вуалирование fill_voided + продолжение — ТОЛЬКО после
Outcome-инспекции §6, доказавшей неприменённость) — решение
владельца (ED-11; рекомендация — fail-closed по умолчанию).

## 4. Кросс-журнальный гейт согласованности (ED-11; зеркала C-1…C-10)

Glue-исполняемый гейт (прецедент RECOVERY_CONSISTENCY gate H.7.3.4
[ФАКТ manager.py module docstring; `H7_3_4_CROSS_RECOVERY_CONSISTENCY_PROTOCOL.md`])
— до возобновления доставки событий после любого recovery/restore:

1. **EXG-1 identity**: реинжектированный EJ принадлежит тому же
   прогону (execution_config_sha256; per-record сверка верифицирована).
2. **EXG-2 epochs**: максимальная эпоха EJ-ордеров rid ≤ текущей
   эпохи экземпляра; old-epoch FILLED-не-apply ордера — только через
   RESET-протокол (§5).
3. **EXG-3 exactly-once**: для каждого fill_applied существует
   переход PJ с совпадающими ВСЕМИ якорями (EVENT_ORDERING §3.3);
   для каждого PJ-перехода решения, созданного в FILL-режиме,
   существует fill_created (переход без ордера = нарушение границы
   «ордера создаёт только H.7.5» N-12 [ФАКТ]).
4. **EXG-4 watermark**: applied_watermark(rid) согласован с
   APPLIED-ордерами (последний apply); confirmed_watermark(rid) —
   с delivered-событиями (граница glue).
5. **EXG-5 no-blind-reapply**: незавершённые K1/K2 — только через
   §3.2; повторных apply нет.
6. **EXG-6 digest**: digest()/digest_for(rid) EJ верифицированы
   (verify_digest/verify_continuity).

Исход гейта: `EXECUTION_RECOVERY_CONSISTENCY_PASSED` | `_UNPROVEN`
(fail-closed: доставка запрещена; прецедент RECOVERY_CONSISTENCY_
UNPROVEN [ФАКТ DOWNSTREAM §2 п.4b H.7.3.4]). Несогласованность НИКОГДА
не «чинится» движком: инцидент владельцу (зеркало N-10-запрета
молчаливой поправки [ФАКТ DC-9]).

## 5. RESET-протокол (ED-12/ED-25; сценарии 14-19)

### 5.1. Точный порядок (§6.9 задания)

```
Шаг 1  обнаружение и валидация ResetNotice (DC-2 [ФАКТ]; glue
       доставляет notice ДО элементов новой эпохи [ФАКТ DOWNSTREAM §2 п.4])
Шаг 2  engine.on_reset(notice): отмена ВСЕХ outstanding (PENDING)
       old-epoch ордеров экземпляра rid:
       PENDING→CANCELLED (reason=RESET) + order_cancelled
Шаг 3  append служебных записей:
       - reset_cancelled {rid, stream_epoch_after, state_version_after,
         trigger, cancelled_orders[], voided_fills[], digest}
       - fill_voided — ТОЛЬКО для филлов, чья НЕПРИМЕНЁННОСТЬ
         ВЕРИФИЦИРОВАНА по протоколу трёх исходов §6 (ED-25):
         отсутствие fill_applied НЕ является доказательством
         неприменения (INV-15); ордер остаётся FILLED — §LIFECYCLE 1.3
       - fill_applied (recovery) — для Outcome 1 (переход существует)
Шаг 4  glue: vpm.on_reset(notice) — СУЩЕСТВУЮЩИЙ RESET-контракт VPM
       (RESET_CLEARING при открытой позиции; PD-11 [ФАКТ]; семантика
       VPM НЕ изменяется; повтор notice → no-op+observation [ФАКТ])
Шаг 5  engine.verify_reset_consistency(rid): публичные проверки —
       reset_version_anchor(rid) == notice.state_version_after;
       confirmed == OPEN; отсутствуют outstanding old-epoch ордера;
       новые реестры эпохи пусты
Шаг 6  расхождение любой стороны → execution_blocked (fail-closed;
       исполнение экземпляра блокировано до вмешательства владельца)
```

### 5.2. Приоритет RESET над pending-филлами (INV-10)

* Шаги 2-3 выполняются ДО шага 4 (vpm.on_reset): ни один old-epoch
  филл не может быть применён после RESET — реестр voided/cancelled
  + эпохальные проверки binding'а + структурный бэкстоп guard 4
  EPOCH_MISMATCH VPM [ФАКТ manager.py:681-690].
* Решение о филле CREATED-без-ack (окно K1/K2) — ВСЕГДА через
  протокол трёх исходов §6 (ED-25) ДО vpm.on_reset; после vpm.on_reset
  реестры VPM очищены и Outcome 1/2 различимы ТОЛЬКО через PJ
  (§6.2 п.3) — поэтому инспекция выполняется на шаге 3, не позже.
* Никакой журнальной истории не удаляется и не сбрасывается:
  append-only сохраняется (DC-2(б) [ФАКТ]); old-epoch записи
  структурно недостижимы (ключи с stream_epoch; N-14 [ФАКТ]).

### 5.3. Инварианты RESET — раздельные состояния (ПЕРЕ-ФОРМУЛИРОВАНО PHASE 1.2, §5.3 задания)

**PHASE 1.2:** прежний п.2 (безусловное «FILLED-ордера old-epoch:
филл → VOIDED») СНЯТ как противоречащий протоколу трёх исходов §6:
отсутствие ack НЕ доказывает неприменение (INV-15), и безусловное
вуалирование могло бы замолчать РЕАЛЬНО применённый филл. RESET
НИКОГДА не перезаписывает фактическую историю применений VPM (INV-18:
никакого удаления/перезаписи журналов, никакого VOIDED поверх
существующего/непоказуемого перехода).

Раздельные поведения по состояниям:

| Состояние ордера/филла old-epoch на RESET | Единственное допустимое поведение | Записи EJ | Ссылка |
|---|---|---|---|
| PENDING (филла нет) | РОВНО один исход: отмена ДО vpm.on_reset | order_cancelled(RESET); reset_cancelled | §5.1 шаг 2; INV-10 |
| FILLED, филл НЕ применён (верифицировано по §6: Outcome 2) | вуалирование филла с записью доказательств неприменённости; ордер заморожен FILLED | fill_voided (доказательства); reset_cancelled | §6.4 |
| FILLED, VPM ПРИМЕНИЛ, ack отсутствует (K2; Outcome 1) | восстановление ack: verify якорей → append fill_applied (late-recovery); НЕ вуалируется, НЕ повторно применяется | fill_applied (recovery); reset_cancelled | §6.3 |
| APPLIED (ack зафиксирован) | не затрагивается: переход уже в PJ — история; никакой ретро-обработки | reset_cancelled (сводная) | §5.1 |
| Состояние непоказуемо/несогласовано (Outcome 3) | EXECUTION_BLOCKED; без авто-VOID, без повторного apply, без молчаливой починки; обязательное разрешение владельца | execution_blocked; reset_cancelled (если остальная часть RESET выполнима — РЕШЕНИЕ владельца; иначе RESET останавливается до вмешательства) | §6.5 |

Прочие инварианты (не изменяются):

1. PENDING-ордера old-epoch: РОВНО один исход — CANCELLED(RESET).
2. FILLED-ордера old-epoch: РОВНО через протокол трёх исходов §6
   (Outcome 1 → восстановление ack; Outcome 2 → верифицированный
   VOIDED; Outcome 3 → EXECUTION_BLOCKED) — никакой другой путь.
3. APPLIED-ордера: не затрагиваются (переход уже в PJ — история).
4. Реестры движка rid: очищаются для новой эпохи (DC-2(а) [ФАКТ]);
   журналы сохраняются (DC-2(б) [ФАКТ]; append-only).
5. RESET в середине fill-фазы невозможен структурно: fill-фаза и
   RESET-обработка — последовательные фазы одного однопоточного
   цикла; событие не может быть одновременно баром и reset-событием
   (RESET_REQUESTED — отдельный event_type [ФАКТ events.py:79]).
6. **[INV-18, PHASE 1.2]** RESET не перезаписывает историю применений
   VPM: ни один журнал не урезается/не переписывается; VOIDED
   записывается ТОЛЬКО при Outcome 2 (верифицированная
   неприменённость); Outcome 1 восстанавливает ack ПОСЛЕ факта
   применения; после vpm.on_reset единственное доказательство — PJ
   (§6.2 п.3), никогда — отсутствие ack.

### 5.4. Точки сбоя RESET-протокола

Согласовано с полной матрицей §2.1 (точки M5a/M5b/M5c/M6a/M6b —
RESET-мутации RESET_CANCELLED/VPM RESET с колонками
разрешено/запрещено/исход):

| Точка | Состояние | Recovery |
|---|---|---|
| RK0: до шагов 2-3 | EJ: ничего reset-связанного; PJ: сброса нет | штатное начало RESET-протокола |
| RK1: после шагов 2-3, до vpm.on_reset | EJ: отмены/вуали/Outcome-записи зафиксированы; PJ: сброса нет | повторная доставка ResetNotice glue → vpm.on_reset (повтор notice — no-op/observation [ФАКТ]; первый ПОЛНЫЙ reset выполняется); порядок шагов сохраняется (см. также §7.2 — несимметричный случай) |
| RK1b: vpm.on_reset выполнен, EJ-шаги 2-3 НЕ записаны (api-reset вне потока / дефект порядка glue) | VPM в новой эпохе; EJ: old-epoch ордера без reset-записей | §7.1 — поздняя ретро-фиксация шагов 2-3 с Outcome-инспекцией через PJ |
| RK2: после vpm.on_reset, до verify | оба журнала согласованы | verify перезапускается (идемпотентные публичные чтения) |
| RK3: verify зафиксировал расхождение | execution_blocked | вмешательство владельца; автоматической разблокировки нет |

## 6. RESET и кросс-журнальное окно K2 — РОВНО три исхода (CORRECTION C; ED-25)

**[ПРЕДЛОЖЕНИЕ / PROPOSED ED-25]** — переработка PHASE 1-правила
«created-без-APPLIED → fill_voided»: служебное вуалирование РАНЕЕ
допускалось РОВНО из-за отсутствия ack — это неверно (INV-15).

### 6.1. Критический случай (§6 задания)

```
1. H7.5 append fill_created
2. VPM успешно применяет филл (гвард 3 пройден; переход в PJ)
3. процесс падает ДО append fill_applied
4. приходит RESET
```

Отсутствие fill_applied в EJ НЕ доказывает, что VPM не применил филл.
Любое решение о таком филле — ТОЛЬКО после инспекции VPM через
принятые публичные API: `is_applied(rid, decision_sha256)` и
`transition_for(rid, decision_sha256)` [ФАКТ manager.py:1675-1695].

### 6.2. Обязательная инспекция VPM (до любого VOIDED)

1. `is_applied(rid, decision_sha256)` — сканирует state_registry ВСЕХ
   эпох [ФАКТ manager.py:1675-1682]; `transition_for(rid,
   decision_sha256)` — переход из transition_map [ФАКТ :1684-1695].
2. Если RESET ЕЩЁ НЕ выполнялся vpm.on_reset (reset_version_anchor
   прежний / confirmed != "OPEN" новой эпохи): значения реестров
   авторитетны: True/переход ⟺ применён; False/None ⟺ не применён
   (для этого decision; дедуп-реестры VPM ведутся РОВНО для applied
   решений [ФАКТ PD-17]).
3. **Если VPM reset УЖЕ выполнен:** reset_ephemeral очищает
   state_registry/transition_map [ФАКТ manager.py:166-176] —
   is_applied()==False/transition_for()==None НЕ доказывают
   неприменение. Доказательство ищется в PositionJournal (журнал НЕ
   очищается — DC-2(б) [ФАКТ]): glue выполняет публичное чтение
   `vpm.journal.all_records()`/`journal_for(rid)` [ФАКТ
   manager.py:266-268; journal.py:56-199] и ищет PositionTransition
   для decision_sha256 по ВСЕМ identity-якорям (EVENT_ORDERING §3.3).
   Инспекция PJ выполняется GLUE (H7.5-движок сам PositionJournal не
   открывает — BOUNDARIES §2.1) и передаёт движку верифицированный
   результат/копию перехода.
4. Согласованность реестров и PJ: PJ-запись перехода при пустых
   реестрах — норма после RESET; наоборот (реестр есть, PJ-записи
   нет) — дефект журнала → Outcome 3.

### 6.3. Outcome 1 — переход VPM СУЩЕСТВУЕТ

Условия: переход найден (реестры или PJ) и СОВПАДАЕТ по ВСЕМ якорям
(EVENT_ORDERING §3.3 — полный список: rid/execution_run_id/
decision/signal/verdict identity, epoch, state_version, event
anchors, execution_price_sha256, transition kind, transition_sha256,
position_id, applied watermark).
Действия: append fill_applied (recovery-ack; fill CREATED→APPLIED;
ордер FILLED→APPLIED; transition_binding заполняется из
верифицированного перехода) — только затем продолжается RESET-процедура
(шаг 3 сводка + шаг 4 vpm.on_reset). Если VPM reset уже был —
fill_applied append-ится с признаком late-recovery
(Outcome-1-после-RESET); старо-эпохальное применение НЕ повторяется
(никакого повторного apply [ФАКТ guard 4b]).

### 6.4. Outcome 2 — перехода НЕТ (верифицировано)

Условия (ВСЕ обязательны): (а) is_applied==False И transition_for==None
(при живой pre-reset эпохе), ЛИБО (после RESET) PJ-инспекция не нашла
перехода для decision_sha256; (б) якоря эпохи согласованы: decision
принадлежит old-epoch, reset_version_anchor/эпоха новой эпохи
согласованы с notice [ФАКТ DC-2]; (в) watermark-условия: применение
сейчас невозможно (старо-эпохальный сигнал → guard 4 EPOCH_MISMATCH
[ФАКТ]).
Действия: fill_voided с ЗАПИСЬЮ ПРИЧИНЫ И ДОКАЗАТЕЛЬСТВ (payload:
какие проверки выполнены: is_applied/transition_for/PJ-инспекция,
reset-якоря, digest PJ-выборки); ордер заморожен FILLED (§LIFECYCLE
1.3); затем штатное продолжение RESET (reset_cancelled, шаг 4-6).

### 6.5. Outcome 3 — VPM-состояние непоказуемо/несогласовано

Триггеры: PJ-запись перехода найдена, но якоря НЕ совпали; реестр
есть — PJ-записи нет (дефект PJ); PJ недоступен/verify_continuity
падает; несколько переходов одного decision (неоднозначность);
конфликтный confirm; любой иной случай, когда согласованность
не доказуема.
Действия: EXECUTION_BLOCKED (fail-closed-инцидент; запись
execution_blocked с якорями инцидента); fill НЕ вуалируется
автоматически; повторный apply НЕ выполняется; ни один журнал НЕ
«чинится» молча; обязательное разрешение владельцем (прецедент
N-10-запрета молчаливой поправки [ФАКТ DC-9]).

### 6.6. Свойства протокола исходов

* Идемпотентность: повторное применение того же Outcome-1-ack
  (тот же transition_binding) — no-op (LIFECYCLE §3); повторный
  Outcome-2-void того же филла — no-op (запись уже есть).
* Никакого слепого reapply: повторный apply() того же decision —
  PositionStateError [ФАКТ guard 4b], не успешный replay (§6.8
  задания PHASE 1).
* Никакой молчаливой починки: каждый исход журналируется; Outcome 3
  требует владельца.
* Приоритет RESET сохраняется: Outcome-инспекция — ЧАСТЬ шага 3
  RESET-протокола (§5.1), выполняется ДО vpm.on_reset (когда реестры
  ещё авторитетны); несимметричные случаи — §7.
* **[PHASE 1.2 / INV-18]** RESET не перезаписывает историю применений
  VPM: решение о филле — только по фактическому состоянию VPM/PJ
  (Outcome-инспекция), никогда — по отсутствию ack; факт применения,
  установленный Outcome 1, фиксируется late-recovery fill_applied и
  остаётся в журналах; никакая RESET-запись не «перекрывает» переход
  PJ (переходы PJ неизменяемы и не удаляются [ФАКТ DC-2(б);
  append-only]).

## 7. RESET-согласование при несимметричных сбоях и рестарте (ED-25)

### 7.1. VPM reset СУЩЕСТВУЕТ; EJ reset-ack ОТСУТСТВУЕТ

Возможные причины: api-RESET владельца вне потока событий; дефект
порядка glue; сбой RK1b (шаг 4 выполнен, шаги 2-3 не записаны).
Детекция при recovery/verify: публичные признаки VPM-сброса
(reset_version_anchor(rid) == notice.state_version_after; confirmed ==
"OPEN" новой эпохи; epoch_floor продвинут [ФАКТ manager.py:1697-1719])
при отсутствии в EJ reset_cancelled для этого (rid, epoch).
Действия (late acknowledgment): (1) для КАЖДОГО old-epoch ордера —
ретро-выполнение шагов 2-3: PENDING → CANCELLED(RESET) сейчас;
филлы CREATED-без-ack — Outcome-инспекция §6 (реестры уже пусты →
PJ-инспекция glue обязательна); (2) append reset_cancelled с
trigger=late_ack_after_vpm_reset и полным перечнем; (3) verify (шаг 5);
расхождение → blocked. Протокол НЕ дублирует vpm.on_reset (повтор
notice — no-op+observation [ФАКТ manager.py:1129-1148]; если полный
сброс ещё не выполнялся в этой VPM-эпохе — glue выполняет его
штатно).

### 7.2. EJ reset-записи СУЩЕСТВУЮТ; VPM reset ОТСУТСТВУЕТ

Возможная причина: RK1 (сбой после шагов 2-3 до vpm.on_reset) при
in-memory VPM без сброса. Детекция: EJ reset_cancelled для (rid,
epoch_after) есть; публичные признаки VPM: reset_version_anchor прежний/
None, epoch_floor == старой эпохе. Действия: glue доставляет ResetNotice
повторно → vpm.on_reset выполняет ПЕРВЫЙ полный сброс (повтор notice
после этого — no-op+observation [ФАКТ]); далее шаг 5 verify. EJ-записи
шагов 2-3 НЕ дублируются (идемпотентность §5.2/§6.6); расхождение
после verify → blocked.

### 7.3. Рестарт с непустым ExecutionJournal (общий алгоритм)

1. recover() — replay ТОЛЬКО собственного EJ (§3.1; реинжекция — glue).
2. Кросс-журнальный гейт EXG-1…EXG-6 (§4).
3. RESET-сверка: для каждой эпохи EJ, где есть reset-записи —
   сверка с публичными VPM-признаками сброса; каждая из
   несимметричных веток §7.1/§7.2 выполняется РОВНО один раз
   (идемпотентность по записям журнала).
4. Для каждого FILLED-без-ack — протокол §6 (три исхода).
5. Любая непоказуемая согласованность → EXECUTION_BLOCKED (§9).

### 7.4. Сводная матрица несимметричных окон

| Состояние EJ | Состояние VPM (публичные признаки) | Ветка |
|---|---|---|
| reset_cancelled есть | сброс НЕ выполнен (anchor прежний) | §7.2: доставить notice → первый полный reset |
| reset_cancelled отсутствует | сброс ВЫПОЛНЕН (anchor == notice.state_version_after) | §7.1: late-ack шагов 2-3 + PJ-инспекция филлов |
| reset_cancelled есть | сброс выполнен, но якоря РАЗЛИЧАЮТСЯ | Outcome 3: CONFLICTING_RESET-зеркало [ФАКТ manager.py:1150-1167]; blocked |
| reset-записей нет, old-epoch ордеров нет | любая | НЕТ действий |

## 8. Восстановление исходных входных объектов apply() (CORRECTION B; ED-22)

**[ПРЕДЛОЖЕНИЕ / PROPOSED ED-22].**

### 8.1. Проблема (§5 задания)

`vpm.apply()` требует ФАКТИЧЕСКИЕ объекты: SignalRecord, RiskVerdict,
ExecutionPrice (guard 1 — isinstance-проверки [ФАКТ manager.py:578-588];
guard 2 — связка пары по полям [ФАКТ manager.py:627-659]). Хеши сами
по себе объекты не реконструируют: signal_sha256/verdict_sha256/
execution_price_sha256 — ТОЛЬКО identity, НЕ данные.
PHASE 1-протокол K1-завершения (§3.2) предполагал повторный apply с
«исходными» объектами, но не определял их источник при recovery.

### 8.2. Option A — journal-contained reconstruction data (основной)

В момент fill_created (Шаг 1 протокола) EJ фиксирует РОВНО
минимальные иммутабельные канонические валидированные данные,
достаточные для реконструкции: payload блока recovery_inputs =
{signal: SignalRecord.as_dict(), verdict: RiskVerdict.as_dict(),
execution_price: ExecutionPrice.as_dict()} [ФАКТ model.py:248;
verdict.py:417; pricing.py:205 — публичные as_dict()]. Данные
доступны в этот момент по построению (glue держит исходные объекты).
Реконструкция при recovery: сборка frozen-объектов из payload
(tuple-поля вердикта — triggered_constraints/not_evaluated_groups/
not_applicable_groups — восстанавливаются как tuple [ФАКТ
verdict.py:186-188/250-260]); конструкторы fail-closed
верифицируют собственные identity-хеши [ФАКТ model.py:169-172
докстринг «SignalRecord с произвольным sha не существует»;
pricing.py §2.2 п.9; verdict identity [ФАКТ gate.py:693-694]] —
объект, отличный от оригинала, НЕ СОБИРАЕТСЯ.
Identity-верификация против родословной ДО apply: signal_sha256 ==
order_created.signal_sha256; decision_sha256 == order_created.
decision_sha256; verdict_sha256 == order_created.verdict_sha256;
парная связка (guard 2-зеркало); fill_sha256 пересчитывается
(execution_price_sha256 входит в identity филла — §4.4 ARCH) и
сверяется с fill_created.fill_sha256. Любое расхождение → Outcome
EXECUTION_BLOCKED (сценарий 13 ARCH §12.2).

### 8.3. Option B — trusted upstream resolver (строго верификационный)

Glue-резолвер достаёт канонические payload'ы из доверенных upstream
журналов ПУБЛИЧНЫМИ API: SignalJournal (kind=signal, payload =
ПОЛНЫЙ signal.as_dict() [ФАКТ interpreter.py:256-259]; уникальность
per (rid, decision_sha256) — ТЗ H.7.1 §8 [ФАКТ interpreter.py:243-253])
и RiskJournal (kind=verdict, payload = ПОЛНЫЙ verdict.as_dict()
[ФАКТ gate.py:447]); запись ищется по signal_sha256/verdict_sha256
родословной ордера; НЕОДНОЗНАЧНОСТЬ (несколько записей) — отказ.
ExecutionPrice — ТОЛЬКО из EJ fill_created payload (origin — provider;
повторный запрос provider'а на recovery ЗАПРЕЩЕН: единственность
детерминированной оценки — PRICE §1.3).
Ограничения: upstream журналы ТОЖЕ in-memory (та же граница честности
§10) — Option B НЕ решает durable-проблему; заводит кросс-слойную
зависимость recovery от чужих журналов, противоречащую прецеденту
AL-2 «восстановление только из собственного журнала» [ФАКТ
audit_ledger/journal.py:77-86] ЕСЛИ использовать её как основной
источник.

### 8.4. Рекомендация — строго определённый гибрид

**Option A — ЕДИНСТВЕННЫЙ основной механизм** (self-sufficiency
собственного журнала; прецедент AL-2; PD-13-зеркало). **Option B —
ОПЦИОНАЛЬНАЯ owner-glue верификация**: резолвер сверяет payload'ы
upstream с EJ payload'ами (побитово по канонической форме); ЛЮБОЕ
расхождение → EXECUTION_BLOCKED (инцидент владельцу); НЕДОСТУПНОСТЬ
резолвера НЕ фатальна (Option A самодостаточен). Ратификация ED-22
обязательна до ТЗ.

### 8.5. Поведение при отказах

| Случай | Исход |
|---|---|
| Объект отсутствует в recovery_inputs (дефект сборки/старый формат журнала) | K1-завершение невозможно: fail-closed EXECUTION_BLOCKED (сценарии 10-12 ARCH §12.2); RESET-путь — Outcome 2/3 §6 |
| Реконструированный объект != родословной (hash mismatch) | отказ ДО apply; EXECUTION_BLOCKED; никакой тихой подмены (сценарий 13) |
| Upstream журналы недоступны (Option B) | НЕ фатально: Option A продолжает; резолвер-расхождение при доступности — blocked |
| EJ fill_created старого формата (без recovery_inputs) | восстановление входов невозможно → Outcome 3 §6.5 (владелец); никакого fallback к «иному источнику данных» |

### 8.6. Детерминизм и целостность

* Детерминированный replay возможен и детерминирован: канонические
  payload'ы (canonical_json [ФАКТ конвенций]) реконструируют объекты
  РОВНО (float-precision JSON round-trip детерминирован;
  tuple/Mapping-нормализация фиксирована); повторный recovery того же
  журнала даёт идентичный результат; конструкторы делают «чужой»
  объект несобираемым.
* Границы домена соблюдены: реконструкция verbatim frozen-объекта
  УЖЕ СДЕЛАННОГО решения не есть генерация сигналов/вердиктов
  (H.6/H.7.1/H.7.2.5-домены не затрагиваются); identity всех трёх
  объектов верифицируется двойно (конструктор + lineage-сверка);
  append-only EJ сохраняется (recovery_inputs — часть payload
  fill_created; record_sha256 покрывает их целиком [ФАКТ-зеркало
  PD-19]).
* Стоимость: рост размера fill_created-записи (три payload'а); на
  identity/order/fill-хеши НЕ влияет (record payload ≠ identity поля
  ордера/филла §4.4 ARCH).

## 9. Fail-closed условия (полный список EXECUTION_BLOCKED)

Движок фиксирует `execution_blocked` (и блокирует протокольные
операции экземпляра) при:

1. расхождении якорей confirm (R §6.5 Outcome 3; EVENT_ORDERING §3.3);
2. PJ-переходе решения без fill_created (нарушение N-12-монополии;
   EXG-3);
3. fill_applied без PJ-перехода (EXG-3);
4. K1-ордере с пропущенным допустимым баром без RESET (§3.2 правило
   по умолчанию);
5. конфликтном confirm (LIFECYCLE §3);
6. несогласованности RESET-верификации (§5.1 шаг 6);
7. дефекте журнала при replay (KA);
8. расхождении execution_config_sha256 при recovery (§3.1 п.4);
9. Outcome 3 §6.5 (непоказуемая применённость/несогласованность VPM
   и EJ перед VOIDED);
10. отказе реконструкции входов apply() (§8.5: missing/mismatch);
11. расхождении резолвера Option B с EJ payload'ами (§8.4);
12. расхождении policy_config_sha256 (§4.7.6 ARCH; ED-21).

Разблокировка — ТОЛЬКО вмешательство владельца (RESET нового
цикла/новый прогон); автоматической разблокировки не существует
(прецедент P-24-модель «снимается только внешним сбросом владельца»
[ФАКТ DC-3]).

## 10. Граница персистентности H.7.6 (§6.8 задания — честность)

1. v1 H.7.5 — in-memory (состояние + ExecutionJournal в памяти).
2. In-memory журнал НЕ переживает завершение процесса — заявлено
   явно; никакого «притворного выживания» (PD-13-прецедент [ФАКТ]).
3. Recovery v1 использует ТОЛЬКО доступный/реинжектированный glue
   журнал с валидными записями (§3.1): реинжекция — обязанность
   glue/владельца из внешнего хранилища.
4. Durable restart, write-once файлы, snapshot restoration,
   retention — будущая стадия H.7.6 (прецеденты требований [ФАКТ
   DOWNSTREAM_INTEGRATION §5 H.7.3.4; PD-13]).
5. H.7.5 не предъявляет к H.7.6 требований в этой задаче, КРОМЕ
   наследуемого: экспорт/восстановление ТОЛЬКО через публичные API
   журнала (all_records/verify_*), content_sha256 write-once —
   прецеденты [ФАКТ]; никаких собственных файлов в v1 (N-20).
