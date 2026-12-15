# HE-P16 — STAGE F2 PREFLIGHT AND DECISION DOSSIER
# Доказательное досье для решения владельца F0-OD-A (PositionContextWiring в композиции)

**Назначение:** подготовить решение владельца F0-OD-A на доказательствах, а не на предположениях. F2 НЕ реализуется в этом задании. Документ восстанавливает фактическую архитектуру по коду HEAD `644e58c9753b98855bd98285e73cdd8d92a25267`, исследует варианты A1/A2, трассирует PositionContext и HistoricalContext, фиксирует требования durable-persistence по OD-F1-C01-01 и завершается рекомендацией, которая ЯВЛЯЕТСЯ РЕКОМЕНДАЦИЕЙ, а не решением.

**Источники:** код HEAD (все ссылки файл:строка проверены на текущем рабочем дереве), `HE_P16_STAGE_F0_PREFLIGHT_REPORT.md` §5.3/§7/§9/§10/§11/§14/§16, `HE_P16_STAGE_F0_DECISION_REGISTER.md`, `HE_P16_STAGE_F1_API_AND_ARCHITECTURE_MAP.md`, `HE_P16_STAGE_F1_OWNER_DECISION_REGISTER.md` (OD-F1-C01-01), реестр гэпов F1, `01_DOCUMENTATION/.../HE_P16_IMPLEMENTATION_SPECIFICATION.md` (§15-§19), `HE_P15_EXIT_FAMILY_CONTRACT_SPECIFICATION.md` (§6.2/§6.8).

**Полномочия:** документ не выбирает A1 или A2. Рекомендация помечена явно. Ни одно торговое решение не принимается.

---

## 1. Восстановленная фактическая архитектура события (задание §3.1)

### 1.1. Полный путь события в production-сборке HE-3

```
HistoricalDataset (HE-1, иммутабелен, dataset_sha256)
        │  план: sort (event_time, FIGI) + monotonic-check   [event_driver.py:438-461]
        ▼
HistoricalEventDriver.run()  [event_driver.py:524-618; ровно один запуск :543-549]
        │  clock.advance_to(event_time)                      [clock.py:119-152; назад — ClockBackwardAdvanceError]
        │  runtime_sink((event,))  — СИНГЛТОН-БАТЧ, одна попытка  [event_driver.py:568-580]
        ▼
HistoricalExecutionSink.__call__  [virtual_integration.py:851-913]
        │  composition.run(events, mode="interleaved")        [virtual_integration.py:866-867]
        ▼
ExecutionCompositionRoot.run(mode)  [composition.py:372-414]
        │  merge-порядок: deterministic_stream_merge          [event_loop.py:124-178]
        │  на каждое событие: loop.run((event,)) → post-pass  [composition.py:_run_interleaved/_run_batch_post_pass]
        ▼
SequentialEventLoop.run  [event_loop.py:198; батч не прерывается на отказе, failed_count :286-287]
        ▼
EventDispatcher.dispatch  [dispatcher.py:150]
        │  ACTIVE-гейт, AmbiguousDispatchError                 [dispatcher.py:175-189]
        │  ЕДИНСТВЕННЫЙ call-site process_event                [dispatcher.py:206]
        ▼
RuntimeInstance.process_event  [instance.py:395; проверки :414-471; коммит state_version+1 :504]
        │  внутри: _execute_blocks → BlockExecutionContext v1  [instance.py:601-670; blocks.py:61-69]
        │  = КОММИТ №1 (runtime, H.3)
        ▼  (DispatchOutcome: accepted, kind, state_version_after, stream_epoch_after)
ExecutionCompositionRoot._walk_event  [composition.py:471-528] — per-event протокол:
        │  шаг 0: report["delivered"].append(event.event_id)   [composition.py:482]
        │  шаг 1: decision intake (H6): build_input → decide   [composition.py:484-504]
        │          не-accepted: journal.append_delivery_failure [composition.py:502-503]
        │  шаг 2: FILL-фаза ДО advance (fill-before-advance):  [composition.py:506-508]
        │          engine.fill_outstanding_orders → FillOutcome [engine.py:1185-1925]
        │          APPLY_OBLIGATION → vpm.apply + confirm_fill  [composition.py:597-632; apply :607-609]
        │  шаги 3-5: reader.consume → interpreter / RESET      [composition.py:510-518, 636-759]
        │  шаг 6: advance — ЕДИНСТВЕННОЕ подтверждение (PD-20) [composition.py:520-522; vpm.advance :789-790]
        │  шаг 7: Risk Gate → process_allowed_decision         [composition.py:524-526; 806-867]
        │          EXECUTION_DISABLED: EXECUTION_NOT_PERMITTED  [engine.py:496-519]
        ▼
DeliveryReport (frozen, после прогона)                     [event_driver.py:257-283, 681-713]
```

### 1.2. Параллельный путь Stage F1 (контур носителя) — отдельный sink

F1 реализует СОБСТВЕННЫЙ sink, который не использует композицию H7.5:

```
HistoricalEventDriver → CertifiedProgressionSink.__call__  [carrier_integration.py:1456+]
        │  result = SequentialEventLoop.run((event,))          [ПОЛНАЯ обработка runtime, коммит №1]
        │  отказ → результат драйверу как есть (HE-2-A), observe НЕ вызывается
        │  outcome == outcomes[0]; carrier по runtime_instance_id
        ▼
BarProgressionCarrierRuntime.observe_accepted(event, outcome)
        ├─ certify_accepted_bar_closed(...)   [event_certification.py; доказательство по execution_trace]
        ├─ witness last_bar (03R1)             [carrier_integration.py; GAP-AUD-01 ограничение для non-BAR]
        ├─ BarProgressionCodec.advance         [Stage E, не изменён]
        └─ RuntimeState.with_committed_event   = КОММИТ №2 (контур, АТОМАРНО ВНУТРИ контура)
```

**Архитектурно значимый факт (проверен grep на HEAD):** `historical_engine/virtual_integration.py` не содержит ни одного импорта/упоминания `exit_glue`/`exit_contracts`/`Wiring` (0 совпадений), а `CertifiedProgressionSink` вызывает `SequentialEventLoop.run` напрямую, минуя `ExecutionCompositionRoot`. В production-сборке HE-3 F1-контур не подключён (прецедент F1: fixture-сборки `stage_f1_fixtures.assemble_f1_driver`); в композиционном пути F1-наблюдение отсутствует. Следствие для F2: подключение PositionContextWiring в композицию и подключение контура носителя к композиции — ДВА разных вопроса; досье решает только первый (F0-OD-A), второй фиксируется как открытый вопрос владельца (§7, Q-3).

### 1.3. Таблица звеньев (владелец / входы / выходы / фиксация состояния / stale-точка / fail-closed / импортные ограничения / защищённость)

| Звено | Владелец | Входы → Выходы | Момент доступности данных | Точка фиксации состояния | Где возможен stale context | Ошибки / fail-closed | Импортные ограничения | Защищённый файл |
|---|---|---|---|---|---|---|---|---|
| HE-1 dataset | driver | CSV → HistoricalDataset | до прогона | загрузка, иммутабелен навсегда | нет (нет времени) | порядок без сортировки (:954-970); incomplete → отказ всего датасета (:530-552) | stdlib; без сети | STABLE (HE-1) |
| HE-2 план/driver | driver | dataset → RuntimeEvent-план | до sink-вызовов | план фиксирован (:462) | нет | EventDriverOrderError при инверсии | runtime_orchestration, strategy_runtime, virtual_execution.models | STABLE |
| H.5 loop/dispatcher | orchestration | батч → outcomes | внутри run | H.3-коммит внутри dispatch | нет (последовательно) | AmbiguousDispatchError; H3_REJECTED как исход | decision/virtual_execution НЕ импортирует | STABLE |
| H.3 process_event | RuntimeInstance | RuntimeEvent → DispatchOutcome | на событии | `self._state = new_state` (instance.py:504) = КОММИТ №1 | нет | epoch/dup/sequence/time → OutOfOrder/Duplicate; транзакционность | — | STABLE (state.py/instance.py в 26-файловом baseline) |
| H7.5 _walk_event | ExecutionCompositionRoot | outcome → report/fills/advance/risk | после dispatch события | VPM-мутации ТОЛЬКО здесь (apply :607, advance :789) | до шага 2 VPM = N-1; после шага 6 = N | halt → STOPPED_DELIVERY_ERROR; stop-gates ED | НЕ импортирует strategy_runtime/runtime_orchestration/decision_engine | STABLE; **CANDIDATE-F2 (F0-OD-A)** |
| VPM | VirtualPositionManager | advance/apply/on_reset → watermark/журнал | в момент вызова | watermark/журнал после каждой операции | чтение ПОСЛЕ шага 6 даёт пост-эффектное N-состояние | PD-17 guards; recover strict | bootstrap H.6/H.7 пакетов; наружу — публичные чтения | STABLE |
| PositionContextWiring.provision | exit_glue (stateless) | (identity, state, event) → ProvisioningOutcome | в момент вызова; снимок VPM РОВНО один (P-11) | конверт frozen при сборке | если вызвать ПОСЛЕ advance — N-семантика разрушена (F0 §9.2) | PositionContextProvisioningError; class-B verify_fresh; INVALID-исходы | stdlib + exit_contracts + пакетный импорт virtual_position; ЗАПРЕЩЕНО всё остальное | PROTECTED-STAGE-C |
| HistoricalContextWiring.provision | exit_glue (stateless) | (dataset, DeliveryReport, identity, bound) → HistoricalProvisioningOutcome | ТОЛЬКО на завершённом отчёте (status=="DELIVERED", prepared==delivered==len(events), WIR:311-370) | конверт frozen; provenance-конвейер на каждое чтение (без кэша) | окно строго `sequence < bound` — lookahead структурно исключён (3 слоя) | SourceReadError/HistoricalContextProvisioningError; приёмка self-hash | stdlib + exit_contracts; dataset/report duck-typed | PROTECTED-STAGE-D |
| F1 producer | event_certification | (event, outcome, instance) → CertifiedAcceptedEvent | только после фактического принятия | certificate frozen | payload не входит в журнал (GAP-AUD-01 — только для non-BAR; BAR_CLOSED защищён last_bar witness) | 14 reason codes; монополия AST | typing, dispatcher, carriers, strategy_runtime.events/.instance | F1-owned |
| F1 contour | BarProgressionCarrierRuntime | certificate → advance/persist | в observe_accepted | with_committed_event (атомарно внутри контура) = КОММИТ №2 | окно двух коммитов (GAP-F1-C01-01, принято OD-F1-C01-01) | 25 reason codes; strict restore | НЕ импортирует composition/virtual_integration | F1-owned |
| Audit | AuditLedger/Coordinator | layer journals → reconcile | пост-фактум | append-only + record_sha256 | нет | tamper → не RECONCILED | — | STABLE |

### 1.4. Точная семантика N-1 (главный технический факт для F0-OD-A)

Три независимых «часа» состояния события N:

1. **H.3 RuntimeState**: коммитится в конце `process_event` (instance.py:504). К моменту `_walk_event` состояние экземпляра УЖЕ содержит эффекты события N (версия N). Докстринг wiring'а «RuntimeState, переданный в вызов, — committed N-1 состояние: эффекты события N коммитятся в runtime ТОЛЬКО после успеха всех блоков» (position_context_wiring.py:35-41) описывает состояние, которое в текущей композиции существует только ВНУТРИ process_event, до коммита — composition в момент `_walk_event` его уже не имеет.
2. **VPM watermark**: мутируется ТОЛЬКО в композиции (apply :607 в fill-фазе, advance :789 в шаге 6). В момент начала `_walk_event` watermark == состояние после события N-1. **N-1-семантика PositionContext относительно VPM в точке «начало `_walk_event` … до fill-фазы» соблюдена структурно** — это и есть измеримое содержание T-13: `context.position_state_sha256 == hash VPM view до эффектов события N`.
3. **Кросс-сверка якоря**: `ProvisioningAnchor.state_version` (из аргумента `state`) проверяется провайдером на точное равенство с `confirmed_watermark` VPM (PRV:775-786). Отсюда механическое следствие: если composition передаст живое H.3-состояние (версия N), провайдер вернёт INVALID stale (N ≠ N-1) — то есть вариант «передать живое состояние» в текущей точке неработоспособен; аргумент `state` обязан нести версию N-1.

Отсюда три под-варианта источника аргумента `state` для A1 (см. §3.1.4) — выбор между ними и есть содержательное ядро F0-OD-A.

---

## 2. Что существует и чего не существует (grep-отрицания подтверждены на HEAD)

* Вызовы `PositionContextWiring.provision` / `HistoricalContextWiring.provision` вне `exit_glue/tests`: **0** (прецедент F0 §5.3, повторно подтверждён).
* `ExecutionCompositionRoot` не имеет параметра wiring; `VirtualIntegrationBuilder.build` не собирает wiring; границы импорта wiring'а запрещают самоподключение.
* Незавершённый отчёт не может быть источником окна (WIR:314-336) — инлайн-провижининг HistoricalContext невозможен без новой инфраструктуры (F0-OD-C решён как C1 — пост-фактум).
* Production exit-блоков не существует (F0 §5.4); первый кандидат time_exit (Stage G) блокирован OD-2 mapping + OD-3.

---

## 3. F0-OD-A: варианты интеграции (задание §3.2)

### 3.1. Вариант A1 — минимальное изменение защищённой composition.py

**Идея:** вызвать `PositionContextWiring.provision` в N-1-точке per-event протокола `_walk_event`, wiring сконструировать в `VirtualIntegrationBuilder.build` и инъецировать в композицию готовым объектом (composition.py не импортирует exit_glue — граница не расширяется новым ребром в самом защищённом файле).

#### 3.1.1. Точные методы и участки

| Файл | Участок | Изменение |
|---|---|---|
| `virtual_execution/composition.py` | конструктор `__init__` (:277-291) | новый keyword-only параметр `position_context_wiring: Any = None` (duck-typed, как остальные зависимости; None = поведение бит-в-бит идентично текущему) |
| `virtual_execution/composition.py` | `_walk_event` (:471-528), граница шаг 1 → шаг 2 (после :504, до :508), ТОЛЬКО при `outcome.accepted and outcome.kind == "event"` | один блок: `position_outcome = self._position_context_wiring.provision(identity=..., state=..., event=event)`; результат — в `record` (отдельный канал) и provenance; отказ wiring'а — typed, без подмен |
| `historical_engine/virtual_integration.py` | `build` (:496-703), после создания vpm (:617-624) и до ExecutionCompositionRoot (:643-660) | `wiring = PositionContextWiring(VpmPositionReadFacade(vpm))`; передача `position_context_wiring=wiring` в конструктор композиции |

Порядок фаз НЕ меняется: provisioning вставляется как шаг 1b между decision intake и fill-фазой (допустим и шаг 0a до intake — оба лежат в интервале [начало, fill) и дают одно и то же VPM-состояние; выбор — за владельцем).

#### 3.1.2. Какие зависимости инъецируются

* `PositionContextWiring` (exit_glue) — готовый объект; внутри него `VpmPositionReadFacade` (exit_glue) поверх публичных чтений VPM и `PositionContextProvider` (exit_contracts), конструируемый на каждый вызов (P-11).
* composition.py получает wiring как `Any` (прецедент duck-typed зависимостей: position_manager, event_loop и т.д. — composition.py:277-288). Импорт exit_glue появляется ТОЛЬКО в virtual_integration.py (прецедент: HE-P16 spec §15.3 — новый граф «executors/glue ← composition»; F0-реестр A1: «wiring конструируется в VirtualIntegrationBuilder»).

#### 3.1.3. Как сохраняется порядок фаз и fill-before-advance

Provisioning не мутирует ничего (wiring stateless, фасад read-only — WIR:26-30, 319-320; AST-тесты закрепляют). Порядок шагов 0→1→(1b)→2→…→7 сохраняется; fill-фаза по-прежнему до advance (INV-4); единственные VPM-мутации остаются в шаге 2 (apply) и шаге 6 (advance). Поскольку provisioning идёт ДО шага 2, прочитанный VPM view — committed N-1 (T-13).

#### 3.1.4. Аргумент `state`: три под-варианта (ядро решения владельца)

| Под-вариант | Источник `state` | Механический результат | Независимость кросс-сверки якоря |
|---|---|---|---|
| S-A | Duck-typed пара из VPM: `(epoch, version) = vpm.confirmed_watermark(rid)` | якорь == watermark по построению; провайдер проходит; N-1 гарантируется ТОЧКОЙ ВЫЗОВА (до fill/advance) | ослаблена: anchor и watermark из одного источника; эквивалентно «проверке, что чтение консистентно само с собой» |
| S-B | H.3-маркер до dispatch: в `_run_interleaved` ПЕРЕД `loop.run((event,))` зафиксировать `(instance.state.event_stream_epoch, instance.state.state_version)` (версия N-1) и передать в `_walk_event` | якорь (N-1) проверяется против независимого VPM watermark (N-1) — точное равенство СТАНОВИТСЯ доказательством согласованности H.3 и VPM | полная: два независимых источника; расхождение → INVALID stale (поймало бы рассинхрон H.3/VPM) |
| S-C | Живое H.3-состояние экземпляра (версия N) | провайдер вернёт INVALID stale на каждом событии — **механически неработоспособен**, в досье включён как отрицательный контроль | — |

S-B возможен только в режиме `interleaved` (в `batch_post_pass` post-pass идёт после обработки всего батча, pre-dispatch-состояния отдельных событий больше не существуют). HE-3 использует `interleaved` (virtual_integration.py:866-867), поэтому для production-сборки ограничение не активно; но контракт композиции должен зафиксировать требование режима явно (typed refusal или документированная граница) — решение владельца.

#### 3.1.5. Как доказать, что PositionContext относится к правильному событию

* provenance wiring'а несёт event_id/sequence_number/stream_epoch (WIR:445-461) — попадает в `record["position_context"]` события;
* `context_id` конверта детерминирован (posctx-v1 + digest, PC:453-455);
* T-13: на событии N якорь == watermark N-1 и `position_state_sha256 == hash committed N-1 view`;
* T-16: двойной provisioning на событии даёт идентичный fresh конверт (провайдер без кэша);
* F3 parity-категория 5 (пост-фактум): конверт каждого события коррелирует с VPM-водяными знаками трассы.

#### 3.1.6. Как исключается lookahead

* Провижининг происходит после фактического принятия события N и до его позиционных эффектов — VPM не содержит будущего;
* сам конверт не содержит временного окна (это не HistoricalContext); историческое окно — отдельный канал Stage D, работающий только на завершённом отчёте и строго `sequence < bound` (PROV:452-459; HC:478-485; HC:333-339);
* существующие no-lookahead-тесты (exit_contracts/exit_glue) остаются без изменений; F2 добавляет интеграционный тест «провижининг на событии N не включает эффекты N».

#### 3.1.7. Какие существующие тесты затрагиваются

* `virtual_execution/tests` (312): конструирование `ExecutionCompositionRoot` — новый параметр имеет default None; существующие вызовы не меняются; при wiring=None ни один `record`-ключ не добавляется → отчёты бит-в-бит идентичны. Риск оценён как низкий; подтверждается полным regression.
* `historical_engine/tests` (766): F1-модули композицию не используют → не затронуты; `test_he3_virtual_integration` проверяет сборку — при добавлении параметра сборка по умолчанию не меняется.
* Никакой существующий тест не ослабляется и не изменяется (правило §16.1 спецификации).

#### 3.1.8. Минимальный allowlist (предложение; ратифицирует владелец)

Изменяемые (оба — принятые стадии; требуется явное owner-разрешение с дифф-обоснованием, метод Stage E Correction 01 §7):
1. `virtual_execution/composition.py` — ~10-15 строк (параметр + вызов + запись в record);
2. `historical_engine/virtual_integration.py` — ~5-10 строк (сборка wiring + передача).

Новые файлы: `historical_engine/tests/test_composition_exit_wiring.py` (T-13..T-18); при необходимости — обновление SHA-манифестов поставки. Никаких файлов в корне `exit_contracts` (surface-pin Stage B).

#### 3.1.9. Откат A1

Revert диффов двух файлов (или git-проверка SHA против baseline 26-файлового аудита); новые тест-файлы удаляются без следов. Прецедент отката защищённых диффов — Stage E Correction 01 §7.

### 3.2. Вариант A2 — отдельный wrapper/composition в historical_engine (composition.py не трогается)

**Идея:** новый модуль `historical_engine/` (например, `composition_with_exit_context.py`), который повторяет per-event протокол поверх тех же зависимостей и вызывает provisioning между intake и fill.

#### 3.2.1. Какие обязанности придётся повторить

Весь `_walk_event` (:471-528) + `_window_phase` (:561-595) + `_execute_apply` (:597-632) + `_downstream_items`/`_reset_protocol` (:636-759) + `_advance_event` (:785-804) + `_risk_phase` (:806-867) + halt/report-механика + сборку окна ED-27 и подтверждение fill'а (`confirm_fill_applied`, протокол двух журналов ED-10). Это сотни строк протокола, у которого НЕТ публичного расширения для внедрения шага между intake и fill (run() монолитен).

#### 3.2.2. Риск дублирования протокола и расхождения с канонической композицией

* Канонический протокол — защищённый принятый файл H7.5 с историей коррекций (Correction A/C/D/E/F меняли именно эти области). Копия замораживает состояние на момент копирования; любая будущая коррекция H7.5 потребует ручного зеркалирования в wrapper — классический drift-риск (аномалия «двух движков» из §23.3 спецификации).
* Повторение `_execute_apply`/confirm-протокола затрагивает порядок journal-записей (INV-6 append-before-state) и watermark-гейты — дублирование увеличивает поверхность ошибок в наиболее чувствительной части H7.5.

#### 3.2.3. Единственная точка вызова и границы импорта

* Единственность обеспечивается AST-тестом («provision импортируется/вызывается только wrapper'ом») — механически достижимо;
* wrapper в `historical_engine/` может импортировать exit_glue (границы exit_glue запрещают ему импортировать runtime-пакеты, но НЕ запрещают быть импортируемым); wrapper также обязан повторить duck-typed интеграцию VPM/движка — новые рёбра в пределах разрешённых направлений;
* при этом НЕ меняется ни один защищённый файл — allowlist состоит только из новых файлов.

#### 3.2.4. Как доказывается эквивалентность поведения

Дифференциальный харнесс: одинаковые фикстуры → каноническая композиция (без wiring) vs wrapper (с wiring и с вырезанным provisioning'ом) → побитово идентичные отчёты/журналы. Это ДОЛЖНО выполняться на каждом этапе, где меняется H7.5 — постоянная стоимость сопровождения.

#### 3.2.5. Откат A2

Удаление новых файлов (rollback = removal of new files only — самый дешёвый откат).

### 3.3. Сравнительная матрица A1/A2

| Критерий | A1 (дифф composition.py + virtual_integration.py) | A2 (wrapper в historical_engine) |
|---|---|---|
| Безопасность (fail-closed) | вызов в каноническом протоколе; отказы wiring типированы; при wiring=None поведение идентично текущему | эквивалент достижим, но требует доказательства побитового дифф-теста навсегда |
| Изменяемые файлы | 2 защищённых файла (owner-allowlist с дифф-обоснованием) | 0 защищённых; только новые файлы |
| Риск дублирования | нет | высокий: повтор сотен строк протокола, включая journal/watermark-механику |
| Lookahead | структурно исключён (точка до fill/advance; read-only провижининг) | так же исключён, но корректность зависит от корректности копии протокола |
| Детерминизм | не меняется (нет новых источников времени/случайности) | так же, при побитово идентичной копии |
| Тестируемость | T-13..T-18 прямо на канонической композиции | T-13..T-18 на wrapper + постоянный дифференциальный тест эквивалентности |
| Восстановление/restore | wiring stateless (P-11) — в restore не участвует; конверты пересоздаются | так же |
| Сопровождение | будущие коррекции H7.5 автоматически наследуются | каждая коррекция H7.5 требует зеркалирования в wrapper |
| Откат | revert 2 файлов (метод Stage E C01 §7) | удаление новых файлов |

### 3.4. Рекомендация (НЕ решение владельца)

**Рекомендация A1** с инъекцией duck-typed wiring'а (composition.py без импорта exit_glue), условным no-op при wiring=None, под-вариантом S-B для источника `state` в режиме interleaved (якорь из pre-dispatch H.3-маркера — единственный вариант, при котором точное равенство якоря остаётся независимой проверкой согласованности H.3↔VPM и реально доказывает N-1), и обязательными SHA-аудитом до/после + AST/регресс-гейтами. Обоснование: (а) N-1-докстринг Stage C прямо адресует composition; (б) дублирование per-event протокола (A2) создаёт постоянный drift-риск в самой чувствительной части H7.5; (в) прецедент санкционированных диффов защищённых файлов существует (Stage E Correction 01 §7); (г) откат A1 дешёв и проверяем SHA-манифестом.

Рекомендация вступает в силу ТОЛЬКО после явного решения владельца F0-OD-A (включая выбор под-варианта state и точки шага 0a/1b). До решения реализация не начинается.

---

## 4. PositionContext — полная трассировка (задание §3.3)

* **Источник VPM**: провайдер читает РОВНО три публичных чтения через фасад — `position_view(rid)` (manager.py:1755), `confirmed_watermark(rid)` (:1735), `journal.journal_for(rid)` + `verify_record` (journal.py:129,161) — по одному разу на provisioning (PRV:468/480/638; фасад WIR:139-206). Никакого кэша (P-11).
* **Точка снимка**: в момент `build_for_event()` — «одно N-1 чтение; провайдер не читает вперёд и не кэширует» (PRV:456-462). Момент вызова задаётся call-site'ом (§1.4).
* **Связь с event anchor**: якорь конверта — 6 компонент (runtime_instance_id, execution_run_id, instrument_id, stream_epoch, state_version, position_state_sha256) (PC:41-46); точное равенство всех шести в `verify_fresh` (PC:541-609); любой stale → `PositionContextStaleError`; подмена хеша → `PositionContextInvalidError` INVALID_CONTEXT.
* **FLAT / OPEN / INVALID / MISSING**: ровно четыре статуса (PC:102-113; PRV:106-115). FLAT — валидный конверт без секции (позиционные поля None, никогда нули); OPEN — конверт с полной секцией; INVALID/MISSING — конверта НЕ существует (context=None + typed reason); пятый статус не изобретается; взаимные конверсии запрещены (I-13/I-14).
* **Exact anchor equality**: без допусков и bounded-staleness (PC:43-46); bool-vs-int строгость в валидаторах wiring'а (WIR:298-307).
* **Stale context**: обнаруживается на приёме (class-B: `ExpectedAnchor.pinned_from` + `verify_fresh`, WIR:417-443) и на построении (PRV:775-786) — двойной гейт.
* **Immutable envelope**: frozen dataclass + фабричный токен (`_FACTORY_TOKEN`, PC:353-356); глубокая заморозка якоря; self-hash `position_state_sha256` без самого себя и context_id (PC:416-433); повторный пересчёт при приёме (tamper detection, PC:436-450).
* **Provenance**: `ProvisioningProvenance` — событие, якорь, статус, context_id/hash, reason; БЕЗ wall-clock/случайности/environment (WIR:213-216, G-5).
* **Ошибки и typed refusals**: до провайдера — `PositionContextProvisioningError` (структура/кросс-сверки RUN_IDENTITY/INSTRUMENT/STREAM_EPOCH, WIR:374-388); после провайдера — типизированные INVALID-исходы (`WIRING_CONTEXT_RECEPTION_FAILED`, `WIRING_RESULT_INVARIANT_VIOLATED`), не исключения (WIR:100-103, 486-507).
* **Провайдер НЕ второй владелец позиции/PnL**: фасад раскрывает только 3 read-only метода; мутации VPM (apply/close/open/update/mutate/reset/restore/advance) запрещены AST-тестом (PRV:307-325; WIR:130). Единственные вычисления пути — канонический хеш конверта, пересчёт record_sha256 журнальных записей и context_id (§7 отчёта трассировки); PnL/exposure считаются ТОЛЬКО в `build_portfolio_view` (VWS:178-192), который в provisioning-путь не входит. Все позиционные величины переносятся вербатимно из view в секцию (PRV:650-664).

---

## 5. HistoricalContext — полная трассировка (задание §3.4)

* **Только закрытые бары**: семантика TC-2 (HC:9-16); `bar(offset>=0)` → `HistoricalContextLookaheadError` (HC:333-339); незавершённый бар в данных → отказ всего датасета (DS:530-552) — неполные свечи не выдаются и не удаляются молча.
* **Текущее событие не в своём окне**: строгий фильтр `sequence_number < bound_event_sequence` на ТРЁХ уровнях — провайдер (PROV:452-459), фабрика (HC:478-485), доступ по offset (HC:321-346). В коде нигде не допускается `<=`.
* **Отсутствие будущих событий**: то же строгое `<` отсекает все sequence ≥ bound (HC:460-462).
* **`sequence ≤ current event` — только в рамках утверждённого контракта**: sequence_number записи окна — это порядок ЕЁ СОБСТВЕННОГО BAR_CLOSED-события (HC:184-185; PROV:150-151), НЕ бар-счётчик (HE-P15 §6.8.2; I-4; носитель конвенционально нейтрален — test_s24). Количество баров НИГДЕ не выводится из разности sequence — запрет закреплён тестами C-15/C-16 HE-P15 и инвариантом I-4.
* **Недостаточная история**: `min_bars_required=None` (порог не заявлен — OD-4 не решён) → COMPLETE при любой длине; при заявленном пороге — `INSUFFICIENT_HISTORY` без частичного окна (HC:511-515); потребитель обязан пройти `require_complete()` (HC:348-363) → typed `HistoricalContextInsufficientError`, не сигнал (E-47-путь).
* **Порядок баров**: строгое возрастание sequence, дубликаты и нарушения порядка — typed refusal БЕЗ тихой пересортировки (HC:492-502; PROV:426-448; WIR:443-465); гэпы сохраняются, синтез/интерполяция запрещены (HC:425-427).
* **Мультиинструментальность**: конверт одноинструментален (ровно один instrument_id, HC:269); мультиинструментальность живёт выше — dataset мульти-FIGI, драйвер чередует потоки (event_time, FIGI) (DRV:438-447), отчёт покрывает все инструменты; сверка per-instrument в wiring (WIR:466-470, 518-524).
* **Рестарт**: TC-2 конверты не ресторируются — пересоздаются на каждый provisioning (F0 §11); повторная доставка — не поддерживается сознательно на уровне драйвера ( ровно один запуск, ровно одна попытка на событие, без повторов — DRV:29-30, 543-580); идемпотентность повтора последнего события обеспечена H.3 (DuplicateEvent) и носителем (FR-4).
* **Связь с DeliveryReport**: окно строится ИСКЛЮЧИТЕЛЬНО из завершённого DELIVERED-отчёта (status, счётчики prepared==delivered==len(events), отсутствие stop-артефактов — WIR:311-370) с полным provenance-конвейером: сверка с dataset (dataset_sha256, bindings, OHLCV бит-в-бит, полнота per-instrument — WIR:472-524) и подлинностью bound-события (ровно одна запись по event_id, строгая типизация, точные равенства — WIR:733-856).
* **Неполный набор данных**: любой дефект provenance → SourceReadError → MISSING/INVALID-исход (никогда не частичное окно, никогда не ремонт — WIR:60-62, PROV:378-388).

---

## 6. Durable persistence и OD-F1-C01-01 (задание §3.5)

Модель, принятая владельцем (HE_P16_STAGE_F1_OWNER_DECISION_REGISTER.md §2, условия 1-6): коммит №1 (RuntimeInstance, внутри loop.run) и коммит №2 (контур носителя, в `observe_accepted`) — два отдельных коммита разных контейнеров; окно неатомарно и честно задокументировано; strict restore обязан обнаруживать рассогласование и fail-closed; auto-repair/догоняющее продвижение/молчаливое принятие запрещены; будущий durable persistence обязан сохранять пару одной согласованной durable-записью.

* **Кто владеет снимком RuntimeInstance**: сам экземпляр H.3 (`snapshot()` → `runtime_snapshot_v2` + content_sha256; write-once `SnapshotStore`, persistence.py:48-110; restore только в подготовленный INITIALIZED, identity-equality — instance.py:674-796). Протокол восстановления — «владелец прогона»: экземпляр восстанавливается ПЕРВЫМ (API_AND_ARCHITECTURE_MAP §2).
* **Кто владеет снимком carrier**: `BarProgressionCarrierRuntime.snapshot()/restore_snapshot()` — штатный конверт H.3; строгий restore с зеркалом курсора живого экземпляра (CONTOUR_RESTORE_CURSOR_MISMATCH, оба направления) и полным expected_* набором Stage E codec.
* **Согласованность пары**: на живом прогоне пара синхронна вне окна; синхронизация — завершение `observe_accepted` (дизайн-точка, доказательство-гейтованная — DA-06). На границе долговечности согласованность обеспечивает ТОЛЬКО протокол владельца: пара (instance-snapshot, carrier-envelope) сохраняется как одна durable-запись.
* **Где возникает crash-window**: между коммитом №1 и коммитом №2 (GAP-F1-C01-01): терминация в окне оставляет экземпляр продвинутым ровно на одно событие, контур побитово на предыдущей точке, сертификата и parity-наблюдения не существует. Направление единственно («экземпляр впереди»); обратное направление ловится зеркалом курсора.
* **Что произойдёт при рестарте**: согласованная пара — рестарт с побитовым паритетом непрерывного прогона и штатной повторной доставкой последнего события (test_c01_termination_in_window_consistent_pair_restart_resumes); рассогласованная пара — typed refusal restore в ОБЕИХ направлениях, побитовая неизменность контура, pipeline останавливается (test_da03/DA-04/DA-05) — ПРИНЯТОЕ поведение, не дефект.
* **Как исключён silent repair**: все отказы типированы; никаких fallback-путей в коде; доказано тестами DA-01..DA-06 и restore/tampering-набором (15 тестов).
* **Требования к будущему durable-этапу (передаются без ослабления)**: (1) атомарная запись пары (одна durable-запись или эквивалентная транзакционная единица); (2) каденция снапшотов — решение владельца (рассогласованная каденция → рестарт невозможен fail-closed — ПРИНЯТОЕ поведение); (3) strict restore не ослабляется ни в каком направлении; (4) никаких авто-repair/dogonyaniye/silent-acceptance; (5) повтор последнего события после restore обязан быть идемпотентным (FR-4); (6) non-BAR payload witness (GAP-AUD-01) остаётся документированным ограничением до отдельного решения — не закрывать изменением H.3.

**Следствие для F2**: wiring stateless (P-11), конверты PositionContext/HistoricalContext пересоздаются на каждый provisioning и не ресторируются (F0 §11) — F2 НЕ добавляет никакого persistence-состояния и не сужает требования durable-этапа. F2-диффы не должны трогать snapshot/restore-пути экземпляра и контура.

---

## 7. Открытые вопросы владельца (F0-OD-A раскладывается на подпункты)

| ID | Вопрос | Что даёт досье | Что решает владелец |
|---|---|---|---|
| Q-1 (F0-OD-A, точка) | Вызов в `_walk_event` между шагом 1 и шагом 2 (A1) — подтвердить точку или выбрать шаг 0a | механика обоих положений идентична по VPM-состоянию | точка вызова |
| Q-2 (F0-OD-A, семантика state) | Под-вариант S-A (watermark) или S-B (pre-dispatch H.3-маркер, только interleaved) | S-B сохраняет независимость точного равенства якоря (доказательство согласованности H.3↔VPM); S-A проще на 5-10 строк | источник аргумента state |
| Q-3 | Соотношение F2-пути (композиция HE-3) и F1-контура (CertifiedProgressionSink, loop-only): подключать ли контур к композиционному пути (и в каком виде) | факт: пути разделены; F1 не подключён к HE-3-сборке | отдельное решение после F0-OD-A |
| Q-4 | Allowlist диффов: composition.py + virtual_integration.py — ратифицировать состав и объём | §3.1.8 (точные участки и объёмы) | утверждение allowlist |
| Q-5 | Канал доставки конверта к будущей exit-оценке (Stage F exit_result_wiring): composition report + отдельный канал подтверждён wiring'ом (G-1/G-2); BlockExecutionContext v1 не изменяется | граница зафиксирована в коде wiring'а | подтверждение на этапе F |
| Q-6 | Режим композиции для F2: закрепить требование interleaved для S-B (typed refusal в batch_post_pass) или документировать ограничение | HE-3 использует interleaved | решение по режиму |

**F2 готов к реализации после**: Q-1+Q-2 (F0-OD-A), Q-4 (allowlist). Q-3/Q-5/Q-6 не блокируют начало F2, но должны быть решены до приёмки.
