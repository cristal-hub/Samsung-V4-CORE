# SAMSUNG V4 — STAGE H.7.5 (PHASE 1: ARCHITECTURE SPECIFICATION)
# RECOVERY_AND_RESET_PROTOCOL — ПРОТОКОЛ ДВУХ ЖУРНАЛОВ, ТОЧКИ СБОЯ, RESET

**Дата:** 2026-12-05. ARCHITECTURE ONLY / DOCUMENTATION ONLY.
**База:** `b111f384b1f95bef523d1d44a89f7aceb0d3b6fb` (main).
**Статус:** [ПРЕДЛОЖЕНИЕ ED-10/ED-11/ED-12] — ратификация в ТЗ
реализации. Используются ТОЛЬКО публичные API VPM, включая
`is_applied()` и `transition_for()` [ФАКТ manager.py:1675-1695].
Все [ФАКТ] — по базлайну `b111f384…`. Граница честности: v1 H.7.5 —
in-memory; durable restart/snapshot — H.7.6 (§7); in-memory журнал
НЕ переживает завершение процесса.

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
| K2 | после перехода VPM, до fill_applied | ордер FILLED; EJ: fill_created; PJ: переход ЕСТЬ | replay EJ: FILLED без fill_applied; is_applied()==True; transition_for() возвращает переход | верификация якорей (EVENT_ORDERING §3.3) → append fill_applied (recovery-завершение; ордер FILLED→APPLIED) |
| K3 | после fill_applied | ордер APPLIED; EJ: полная тройка; PJ: переход | replay: всё согласовано | НЕТ действий (K3 — чистое завершение) |
| KA | ВНУТРИ append (частичная/дефектная запись) | журнал дефектен | verify_continuity()/verify_record() при replay [ED-13; прецедент PositionJournal verify_continuity [ФАКТ journal.py:186]] | UNRECOVERED fail-closed (PD-13-зеркало); владелец |
| KB | сбой glue ПОСЛЕ apply-исключения (диагностика цены не должна существовать после pre-flight — §LIFECYCLE 6) | ордер FILLED; перехода нет; EJ: fill_created | apply-исключение = протокольное нарушение | execution_blocked; владелец (автомата ордера не нарушаем — §LIFECYCLE 1.3) |

Все точки K0-K3 — идемпотентно возобновляемые: повторная доставка
события T glue (или продолжение протокола) не создаёт дублей
(pre-checks §3.2). Кросс-журнальные RESET-точки — §5.4.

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
       при доставке события T' eligible-класса — штатный протокол;
       если допустимый бар уже прошёл (T был до сбоя) и затем был RESET
       — §5 (отмена/вуалирование); если допустимый бар прошёл без RESET —
       кросс-журнальный гейт решает (§4: продолжение невозможно без
       повторной доставки события — правило ниже)
3. if transition_exists:
       # K2: verify якорей transition_for(rid, decision_sha256)
       совпали → append fill_applied (FILLED→APPLIED)
       не совпали → execution_blocked (§4)
```

Правило «пропущенного бара»: если K1-ордер остался незавершённым, а
событие T (его допустимый бар) было обработано до сбоя и НОВАЯ
доставка T невозможна (события не ретранслируются — R-1-зеркало
[ФАКТ DOWNSTREAM §6]), то завершение K1 невозможно БЕЗ повторной
доставки: гейт §4 фиксирует несогласованность и — по умолчанию —
блокирует исполнение экземпляра до вмешательства владельца
(fail-closed; автоматического «применения по следующему бару» НЕТ —
это был бы fallback цены, запрещённый §6.5 задания). Альтернативная
политика (вуалирование fill_voided + продолжение) — решение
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

## 5. RESET-протокол (ED-12; сценарии 9/10)

### 5.1. Точный порядок (§6.9 задания)

```
Шаг 1  обнаружение и валидация ResetNotice (DC-2 [ФАКТ]; glue
       доставляет notice ДО элементов новой эпохи [ФАКТ DOWNSTREAM §2 п.4])
Шаг 2  engine.on_reset(notice): отмена ВСЕХ outstanding (PENDING)
       old-epoch ордеров экземпляра rid:
       PENDING→CANCELLED (reason=RESET) + order_cancelled
Шаг 3  append служебных записей:
       - fill_voided для филлов CREATED-без-APPLIED (окна сбоев K1/K2;
         ордер остаётся FILLED — §LIFECYCLE 1.3)
       - reset_cancelled {rid, stream_epoch_after, state_version_after,
         trigger, cancelled_orders[], voided_fills[], digest}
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
* Никакой журнальной истории не удаляется и не сбрасывается:
  append-only сохраняется (DC-2(б) [ФАКТ]); old-epoch записи
  структурно недостижимы (ключи с stream_epoch; N-14 [ФАКТ]).

### 5.3. Инварианты

1. PENDING-ордера old-epoch: РОВНО один исход — CANCELLED(RESET).
2. FILLED-ордера old-epoch (окна сбоев): филл → VOIDED; ордер
   заморожен FILLED (переходов из FILLED нет); применение
   невозможно.
3. APPLIED-ордера: не затрагиваются (переход уже в PJ — история).
4. Реестры движка rid: очищаются для новой эпохи (DC-2(а) [ФАКТ]);
   журналы сохраняются.
5. RESET в середине fill-фазы невозможен структурно: fill-фаза и
   RESET-обработка — последовательные фазы одного однопоточного
   цикла; событие не может быть одновременно баром и reset-событием
   (RESET_REQUESTED — отдельный event_type [ФАКТ events.py:79]).

### 5.4. Точки сбоя RESET-протокола

| Точка | Состояние | Recovery |
|---|---|---|
| RK1: после шагов 2-3, до vpm.on_reset | EJ: отмены/вуали зафиксированы; PJ: сброса нет | повторная доставка ResetNotice glue → vpm.on_reset (повтор notice — no-op/observation [ФАКТ]; первый ПОЛНЫЙ reset выполняется); порядок шагов сохраняется |
| RK2: после vpm.on_reset, до verify | оба журнала согласованы | verify перезапускается (идемпотентные публичные чтения) |
| RK3: verify зафиксировал расхождение | execution_blocked | вмешательство владельца; автоматической разблокировки нет |

## 6. Fail-closed условия (полный список EXECUTION_BLOCKED)

Движок фиксирует `execution_blocked` (и блокирует протокольные
операции экземпляра) при:

1. расхождении якорей confirm (сценарий 12; EVENT_ORDERING §3.3);
2. PJ-переходе решения без fill_created (нарушение N-12-монополии;
   EXG-3);
3. fill_applied без PJ-перехода (EXG-3);
4. K1-ордере с пропущенным допустимым баром без RESET (§3.2 правило
   по умолчанию);
5. конфликтном confirm (LIFECYCLE §3);
6. несогласованности RESET-верификации (§5.1 шаг 6);
7. дефекте журнала при replay (KA);
8. расхождении execution_config_sha256 при recovery (§3.1 п.4).

Разблокировка — ТОЛЬКО вмешательство владельца (RESET нового
цикла/новый прогон); автоматической разблокировки не существует
(прецедент P-24-модель «снимается только внешним сбросом владельца»
[ФАКТ DC-3]).

## 7. Граница персистентности H.7.6 (§6.8 задания — честность)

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
