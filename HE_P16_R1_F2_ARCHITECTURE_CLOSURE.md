# HE-P16 R1 — STAGE F2 ARCHITECTURE CLOSURE (Phase E)

**Статус результата:** READY FOR OWNER REVIEW. **НЕ** READY FOR PRODUCTION IMPLEMENTATION — обязательные решения владельца (см. `HE_P16_R1_F2_OWNER_DECISIONS.md`).
**Метод:** каждое утверждение проверено по коду HEAD с точными позициями файл:строка; гипотезы GLM-3 (D-F2-1..D-F2-4) воспроизведены и уточнены; production-код не изменялся.

---

## 1. Сводка изменений рекомендаций относительно прошлой поставки

| ID | Прошлая формулировка | Уточнение R1 (по коду) |
|---|---|---|
| D-F2-1 | Bootstrap-окно: первое событие → watermark None → provider MISSING | Подтверждено и уточнено: None — sentinel `_CONFIRMINED_OPEN` (`manager.py:118,151,169`); окно возникает **дважды**: до первого advance И после каждого `on_reset` (:1254 — `confirmed=_CONFIRMINED_OPEN`). Полная таблица состояний — §2 |
| D-F2-2 | Reset: decision intake исполняется, provisioning — нет; семантика не определена | Подтверждено; добавлена механика: fill/advance гейтируются `outcome.kind == "event"` (`composition.py:506-508,520-522`); `vpm.on_reset` — в RESET-протоколе шаг 4 (:744); карантинный skip — audit-only (:692-713). Точная таблица — §3 |
| D-F2-3 | S-B: capture в той же итерации `_run_interleaved` до dispatch | Подтверждено; **закрыта неопределённость разрешения rid до dispatch**: существующий публичный read-only API `EventDispatcher.targets_for(event)` (`dispatcher.py:139-143`) позволяет получить единственного ACTIVE-адресата БЕЗ изменения H.5; диспетчер инъецируется сборщиком (`virtual_integration.py:584-586`). Sequence + псевдокод — §4 |
| D-F2-4 | 0a vs 1b: порядок ключей record различается | Подтверждено; рекомендация зафиксировать 1b (§6, Q-1) |
| Q-6 | typed refusal в batch_post_pass для S-B | Уточнено: в batch_post_pass S-A сохраняет N-1 семантику (walk выполняется после H.3-коммитов, но fill/advance — в том же per-event walk ⇒ watermark для события i == N-1); typed refusal требуется ТОЛЬКО для S-B в batch-режиме (§5) |

Рекомендация прошлой поставки **A1 + S-B** подтверждена независимо (аргументы red team §5.2/§11: дублирование A2, drift-риск, стоимость для F3) и не пересматривается. F3-перспектива усиливает A1: provenance provisioning попадает в канонический `record["position_context"]` — один источник parity.

## 2. E1 — Bootstrap semantics (watermark=None)

### 2.1. Что означает `confirmed_watermark(rid) == None`

```python
# virtual_position/manager.py:1734-1739
def confirmed_watermark(self, rid: str) -> Optional[Tuple[int, int]]:
    instance = self._instances.get(rid)
    if instance is None or instance.confirmed == _CONFIRMINED_OPEN:
        return None          # _CONFIRMINED_OPEN = "OPEN" (:118)
```

`None` — единственный смысл: **«эпоха открыта, ни одного committed-состояния в VPM этой эпохи ещё нет»** (нет ни advance, ни apply; после `on_reset` — `confirmed=_CONFIRMINED_OPEN` снова, `manager.py:1254`). Это НЕ «FLAT» и не «позиция пуста» — это отсутствие закоммиченного состояния как такового.

### 2.2. Отличие отсутствия состояния от подтверждённого FLAT

| Аспект | FLAT | Отсутствие состояния (bootstrap) |
|---|---|---|
| Статус конверта | валидный конверт без позиционной секции | **MISSING** — конверт невозможен |
| Механический гейт | якорь 6 компонент + watermark валидны | provider: `STATE_WATERMARK_UNAVAILABLE` → `_missing(...)` — «источник недоступен/данных нет -> MISSING (никогда не FLAT)» (`position_context_provider.py:444-451`) |
| Anchor | `position_state_sha256` от реального view | отсутствует — сравнивать не с чем |
| Ложное признание FLAT | — | механически исключено (прямая ветка `_missing`; тест exit_contracts) |

### 2.3. Данные, доступные до первого события

`register_slot_identity` выполняется на этапе сборки (`virtual_integration.py:612-623`), поэтому до первого события существуют: rid, identity (execution_run_id/instrument_id), пустой `_InstanceState` (slots пусты), пустой журнал, `reset_version_anchor=None`, `applied=None`, `confirmed=OPEN`. Не существует: watermark, state_version, позиционные слоты. Фасад возвращает `read_state_watermark → None` как честный результат (не исключение — `position_context_wiring.py:165-180`).

### 2.4. Таблица состояний и переходов (per rid)

| Состояние | Условие (код) | `confirmed_watermark` | Возможный provisioning (S-B) | Статус PositionContext |
|---|---|---|---|---|
| **BOOTSTRAP-PRE-FIRST** | epoch открыта, advance не выполнялся | None | якоря нет → провижинить нечего | **MISSING** (`STATE_WATERMARK_UNAVAILABLE`) |
| COMMITTED-N | после advance события N (N ≥ 1) | (epoch, N) | да: маркер == (epoch, N-1) до dispatch | FLAT / OPEN (валидный конверт) |
| **POST-RESET-WINDOW** | после `vpm.on_reset` (:1254: confirmed=OPEN, reset_version_anchor=notice.state_version_after) | None | нет | **MISSING** (до первого advance новой эпохи) |
| QUARANTINE-SKIP | rid в INV-20 карантине; RESET audit-only skip | без изменений | RESET-событие: provisioning NOT_APPLICABLE (§3) | NOT_APPLICABLE |

Переходы: BOOTSTRAP-PRE-FIRST → COMMITTED-1 (первый advance); COMMITTED-N → POST-RESET-WINDOW (on_reset) → COMMITTED-N+1 (первый advance новой эпохи). Bootstrap-окно — ожидаемое, короткое, явное; НЕ дефект.

### 2.5. Варианты поведения и рекомендация

| Вариант | Суть | Оценка |
|---|---|---|
| **OD-RT-3-A (рекомендация)** | MISSING на событиях до первого advance — **ожидаемое поведение**: провижининг выполняется, провайдер честно возвращает MISSING, wiring записывает в `record["position_context"]`: `{"status": "MISSING", "reason_code": "STATE_WATERMARK_UNAVAILABLE", "bootstrap_window": true}`; тест-требование T-F2-BST: первое событие прогона и первое событие после reset дают MISSING, никогда не FLAT | не изобретает новой семантики VPM (запрещено заданием); провайдер уже возвращает ровно это; добавляется только маркер `bootstrap_window` в provenance wiring'а (call-site знает позицию события: sequence_number == первый в эпохе) |
| OD-RT-3-B | Синтезировать «bootstrap-конверт» FLAT без watermark | **отклонено**: изобретает семантику VPM, нарушает exact-anchor-equality, создаёт ложное доказательство |
| OD-RT-3-C | Молча пропускать провижининг в bootstrap-окне | **отклонено**: потеря audit-видимости; «отсутствие записи» неотличимо от «забытого provisioning» в parity |

Bootstrap-информация формируется в call-site (шаг 1b `_walk_event`), попадает в event record через тот же `record["position_context"]` (A1), исключение ложного FLAT — механическое (§2.2). Это и есть OD-RT-3 red team — вынесена владельцу с обоснованием (не выбирается молча).

## 3. E2 — Reset semantics

### 3.1. Фактическая механика reset-события в per-event протоколе

| Шаг `_walk_event` | kind == "reset" | Доказательство |
|---|---|---|
| шаг 0: delivered | выполняется | `composition.py:482` — без гейта по kind |
| шаг 1: decision intake | **выполняется**: `build_input` + `decide()` вызываются; `record["decision"] = None` | `composition.py:490-496` (`elif outcome.kind == "reset"`) |
| шаг 2: fill-фаза | **не выполняется** (гейт `accepted and kind == "event"`) | `composition.py:506-508` |
| шаги 3-5: reader/RESET | RESET-протокол: карантинный rid → **audit-only skip** (никаких мутаций, `reset_skips` + `record["reset_skipped"]`, `composition.py:692-713`); иначе `engine.on_reset` → `interpreter.apply_reset` → `gate.apply_reset` → `vpm.on_reset` → wm_trace `{"op": "on_reset", confirmed_before, confirmed_after}` → verify_reset_consistency | `composition.py:674-760` |
| шаг 6: advance | **не выполняется** (тот же гейт) | `composition.py:520-522` |
| шаг 7: risk | сигнал обычно None | — |

`vpm.on_reset`: открытый слот → RESET_CLEARING, `applied=None, confirmed=_CONFIRMINED_OPEN, reset_version_anchor=notice.state_version_after` (`manager.py:1235-1260`) ⇒ старое состояние не восстанавливается, а **сбрасывается в epoch-open**; позиционная запись `position_reset_observation` пишется в журнал VPM.

### 3.2. Ответы на вопросы задания

* **Запускается ли provisioning на reset?** В текущем коде provisioning-точки не существует (F2 не реализован). В A1-плане гейт `outcome.accepted and outcome.kind == "event"` — **provisioning на reset не выполняется**.
* **Допустимо ли это?** Да — и это единственная безопасная семантика: decision intake исполняется ДО RESET-протокола, т.е. в момент шага 1 позиция ещё «доресетная», а решение по reset-событию всё равно `None` (intake механический); предоставление доресетного контекста будущему exit-решению на reset-событии ввело бы в работу состояние, которое немедленно аннулируется `on_reset` (D-F2-2 red team).
* **Что считается отсутствующим состоянием / как фиксируется?** `record["position_context"] = {"status": "NOT_APPLICABLE", "reason_code": "RESET_EVENT_NO_PROVISIONING", "reset_skipped": <bool>}` — явная запись; отсутствие записи недопустимо (audit-видимость parity).
* **Как различаются reset и обычное событие?** `outcome.kind` из DispatchOutcome — механический, single-source.
* **Влияние на anchor:** `on_reset` → `confirmed=OPEN` ⇒ следующее событие — POST-RESET-WINDOW (MISSING, §2.4); `reset_version_anchor` фиксирует версию сброса и доступна wiring'у (`composition.py:243-251, 997-1004`).
* **Влияние на последующие события:** новая эпоха начинается с bootstrap-окна; никаких старых якорей.
* **Исключение случайного восстановления старого состояния:** `on_reset` не восстанавливает, а очищает; strict restore не затронут; F1-контур вообще отказывается следовать сбросам (`CONTOUR_RESET_NOT_SUPPORTED`, `carrier_integration.py:1038-1046`).

### 3.3. Конфликт контрактов

Конфликта нет: семантика выводится из существующих контрактов (DispatchOutcome.kind, гейты композиции, RESET-протокол R §5.1, Correction E). Решение владельца — подтвердить NOT_APPLICABLE-модель (OD-RT-1), не менять производственный код.

## 4. E3 — S-B capture point (доказано по коду)

### 4.1. Фактическая точка

```python
# virtual_execution/composition.py:458-469 (сейчас)
def _run_interleaved(self, batch: Sequence[Any]) -> None:
    ordered = self._stream_merge(tuple(batch))
    for index, event in enumerate(ordered):
        singleton = self._loop.run([event])          # dispatch+commit №1 ЗДЕСЬ
        outcomes = list(getattr(singleton, "outcomes", []))
        ...
        self._walk_event(event, outcomes[0], index)  # per-event протокол
```

Требования задания (§7 E3) выполняются: маркер обязан захватываться **РОВНО в той же итерации** цикла, **до** `loop.run([event])`, передаваться **параметром** в `_walk_event`; mutable root state как неявный источник — запрещён; чтение маркера «от предыдущего события» — исключено (одна итерация = один маркер = одно использование).

### 4.2. Разрешение rid до dispatch — закрытая неопределённость

Досье S-B фиксирует точку захвата, но не механизм получения `instance` до dispatch (`rid` появляется только в DispatchOutcome — post-commit). R1 находит решение **без изменения защищённого H.5**:

```python
# runtime_orchestration/dispatcher.py:139-143 — СУЩЕСТВУЮЩИЙ публичный read-only API
def targets_for(self, event) -> "tuple[str, ...]":
    """Сортированный кортеж runtime_instance_id ВСЕХ ACTIVE-адресатов..."""
```

Диспетчер создаётся сборщиком (`virtual_integration.py:584-586`) и передаётся в loop; сборщик может инъецировать его же (duck-typed) в композицию как новый параметр `dispatch_target_resolver` (в пределах allowlist A1). H.5 не меняется вовсе.

### 4.3. Sequence diagram (S-B, interleaved, A1)

```
_run_interleaved(batch):
  ordered = stream_merge(batch)
  for event in ordered:                          # одна итерация = одно событие
    targets = dispatcher.targets_for(event)      # публичный read-only H.5 API
    marker = h3_marker(resolver(targets[0]))     # (stream_epoch, state_version) ДО коммита N
        │                                        # len(targets) != 1 → marker=None
        │                                        #   (0 → dispatch откажет; >1 → AmbiguousDispatchError;
        │                                        #    оба — provisioning не выполняется, fail-closed)
    singleton = loop.run([event])                # dispatch: коммит №1 (state_version N)
    outcome = singleton.outcomes[0]
    _walk_event(event, outcome, index, sb_marker=marker)
        │ шаг 0: delivered
        │ шаг 1: intake (rid известен из outcome)
        │ шаг 1b: если accepted и kind=="event" и wiring есть:
        │    anchor_source = sb_marker if state_source=="S-B" else vpm.confirmed_watermark(rid)
        │    outcome_pc = wiring.provision(identity, state=anchor_source, event)
        │    record["position_context"] = provenance(outcome_pc)   # включая bootstrap_window/NOT_APPLICABLE
        │ шаг 2: fill (ДО advance)         ← VPM == N-1 весь интервал [начало, fill)
        │ шаги 3-5: reader/RESET
        │ шаг 6: advance (VPM → N)
        │ шаг 7: risk
```

### 4.4. Жизненный цикл маркера (исключение race-like семантики)

1. **Создание:** локальная переменная итерации; ровно одно значение на событие; вычисляется до dispatch (версия N-1 гарантирована).
2. **Передача:** параметр `_walk_event(event, outcome, index, sb_marker=...)` — не mutable-поле композиции; параллельные/повторные вызовы невозможны (последовательный протокол).
3. **Использование:** шаг 1b; после шага 2 маркер невалиден по определению (fill меняет VPM) — код не должен читать его позже (проверка lint-уровня в тесте).
4. **Уничтожение:** конец итерации; в record попадает только производная provenance.

Порядок вызовов зафиксирован: `targets_for → marker → loop.run → _walk_event(…, sb_marker)`. Независимость якоря S-B сохранена: маркер H.3 (версия N-1) ≠ источник VPM; провайдер сравнивает якорь с `confirmed_watermark` на точное равенство (`PRV:775-786`) — равенство (epoch, N-1) == (epoch, N-1) доказывает согласованность H.3↔VPM (аргумент досье Q-2 сохранён).

## 5. E4 — Unsupported batch_post_pass: модель отказа

### 5.1. Факты

* HE-3 использует `composition.run(events, mode="interleaved")` (`virtual_integration.py:866-867`); batch-режим существует (`_run_batch_post_pass`, `composition.py:446-456`).
* В batch-режиме H.3-коммиты ВСЕХ событий происходят в `loop.run(batch)` до walk'ов ⇒ **pre-dispatch H.3-маркер отдельного события не существует** ⇒ S-B невозможен.
* S-A (watermark) в batch-режиме: walk события i выполняет fill/advance для i, но watermark на момент шага 1b события i == состояние после advance события i-1 == N-1 — семантика точка-вызова сохраняется (уточнение против текста Q-6 прошлой поставки: отказ нужен не всему batch-режиму, а S-B в нём).

### 5.2. Модель отказа (fail-closed, typed)

```
ExecutionCompositionRoot.run(mode="batch_post_pass")
  при position_context_wiring is not None И state_source == "S-B":
    raise PositionContextProvisioningError(
        reason_code="POSITION_WIRING_SB_MODE_UNSUPPORTED",
        detail="S-B требует pre-dispatch H.3-маркер; режим batch_post_pass "
               "исполняет H.3-коммиты всего батча до per-event walk — "
               "маркер отдельного события не существует; используйте "
               "mode='interleaved' или state_source='S-A'")
  до loop.run(batch) — отказ ДО любой обработки (никакого частичного прогона)
```

* **Почему нельзя молча пропускать:** отсутствие `record["position_context"]` неотличимо в audit от забытого provisioning; silent-skip нарушает fail-closed doctrine проекта.
* **Почему именно исключение:** существующий класс `PositionContextProvisioningError` (wiring) уже является typed refusal-каналом; composition-уровень поднимает его же (или `ExecutionStateError` с reason_code — точный класс — часть решения Q-6 у владельца).
* **Audit evidence:** отказ фиксируется в логе runner'а (прогон останавливается fail-closed); в JSON DeliveryReport он не попадает (report строится после walk'ов — отказ до их начала).

## 6. E5 — F2 dependency boundaries

| Компонент | Текущая ответственность | Допустимая зависимость | Запрещённая зависимость |
|---|---|---|---|
| `virtual_execution/composition.py` (H7.5, защищён) | per-event протокол, fill-before-advance, report | duck-typed `position_context_wiring: Any = None` (прецедент: position_manager, event_loop, :277-291); duck-typed `dispatch_target_resolver: Any = None`; запись provenance в record | импорт `exit_glue`/`exit_contracts`/`historical_engine`; вызов мутаций VPM; знание внутренней структуры wiring'а |
| `historical_engine/virtual_integration.py` (защищён) | сборка HE-3 | импорт `exit_glue` (конструирование wiring'а + фасада); передача композиции; диспетчер уже создаётся здесь (:584) | изменение семантики `EXECUTION_DISABLED` (:160, guard :352) |
| VPM (H7.3.1) | единственный владелец позиции/PnL | ничего нового — только существующие публичные чтения (`position_view`/`confirmed_watermark`/`journal_for`) | любой вызов provisioning; любые новые методы |
| H.3 (RuntimeInstance) | коммит №1, execution_trace | ничего нового — маркер S-B читает `instance.state` через существующий resolver | любые записи со стороны wiring'а |
| `exit_glue` (wiring, stateless) | сборка конверта, provenance, typed refusals | импорт только `exit_contracts` (границы закреплены AST-тестами) | импорт runtime-пакетов (virtual_execution/virtual_position/historical_engine) — VPM передаётся duck-typed |
| PositionContext provider | N-1 снапшот, exact anchor equality, FLAT/OPEN/INVALID/MISSING | ничего нового | становится вторым владельцем позиции/PnL; кэш (P-11 запрещён) |
| carrier (F1 контур) | коммит №2, сертификация | ничего — F2 не затрагивает контур | provisioning внутри контура |
| runtime lifecycle (H.5) | dispatch, адресация | ничего — S-B использует существующий `targets_for` | новые публичные API H.5 в R1-плане не требуются |

### 6.1. Доказательство неизменности VPM N-1 semantics

1. Точка вызова 1b лежит в интервале [начало `_walk_event`, fill-фаза) — до `_advance_event` (:520-522, единственный `vpm.advance` :789-790) и до fill-apply (`vpm.apply` :607); watermark == N-1 во всём интервале (доказано в досье §1.4, воспроизведено red team §5.1).
2. Провижининг read-only: wiring stateless (WIR:26-30), фасад — 3 read-only метода, провайдер без кэша (P-11); мутации VPM из wiring запрещены AST-тестом.
3. N-1-докстринг wiring'а (:35-41) описывает ровно реализуемую точку (после A1 — шаг 1b).
4. S-B маркер (версия N-1 H.3) вычисляется ДО коммита N; кросс-сверка якоря с VPM watermark — точное равенство (epoch, N-1) — не ослабляется.
5. Порядок фаз 0→1→1b→2→…→7; fill-before-advance сохранён; никаких новых мутаций.

### 6.2. Отсутствие циклической зависимости

`composition.py` → (ничего из exit-зон); `virtual_integration.py` → `exit_glue` (новый импорт), `exit_glue` → `exit_contracts` только; `exit_contracts` → ничего из runtime-пакетов. Грейф-отрицания red team (P-9) подтверждались на HEAD; после A1 циклов не возникает (направление рёбер строго «вниз» к контрактам).

## 7. Тест-требования будущей реализации F2 (передаются без ослабления)

* T-F2-BST: bootstrap — первое событие прогона и первое после reset → MISSING + `bootstrap_window=true`; никогда FLAT.
* T-F2-RST: reset-событие → `position_context.status == NOT_APPLICABLE` + `reset_skipped`-факт; intake исполняется; fill/advance не исполняются.
* T-F2-SB1: маркер == (epoch, N-1) на каждом событии; кросс-сверка с watermark — точное равенство.
* T-F2-SB2: `targets_for` возвращает >1/0 → провижининг не выполняется; исход dispatch типирован.
* T-F2-SB3: batch_post_pass + wiring + S-B → typed refusal ДО обработки.
* T-F2-IDX: двойной provisioning на событии → идентичный fresh конверт.
* T-F2-KEY: порядок ключей record соответствует выбранной точке (1b — рекомендация) и стабилен между прогонами.
* T-F2-NOOP: wiring=None → бит-в-бит идентичное поведение и report (регресс-гейт).
