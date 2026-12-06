# SAMSUNG V4 — STAGE H7.5. GATE-2 PRE — независимый доказательный тестовый harness

**TOBL-H5-1…9 — Pre-implementation proof** (EVENT_ORDERING_AND_VPM_INTEGRATION.md
§5.7.1; IMPLEMENTATION_ROADMAP.md — GATE-2 PRE).

ONLY_FOR_PRE_IMPLEMENTATION_PROOF / NOT_TRADING_LOGIC /
NOT_A_PROFITABLE_STRATEGY / ARCHITECTURE_ONLY / NO_PRODUCTION_CHANGES.

## 1. Назначение

Каталог содержит независимый harness фактического выполнения
Pre-implementation gate GATE-2: девять обязательств TOBL-H5-1…9
проверяются на РЕАЛЬНЫХ публичных API уже принятых компонентов
(H5 `runtime_orchestration`, H3 `strategy_runtime`, H6 `decision_engine`,
H7.0 `decision_stream`, H7.1 `signal_interpretation`, H7.2.5 `risk_gate`,
H7.3.1 `virtual_position`).

Это подготовительная доказательная работа: H7.5 Virtual Execution
Engine НЕ реализуется. В каталоге НЕ создаются `virtual_execution/`,
`ExecutionEngine`, `ExecutionJournal`, `VirtualOrder`, `VirtualFill`,
H7.5 composition root, интеграционные адаптеры, изменения H7.4/H5.

Главный результат: возможность объективно установить, проходит ли
существующая архитектура обязательный pre-implementation gate, без
предположений об эквивалентности режимов обработки событий.

## 2. Команда запуска

Из КОРНЯ репозитория (Samsung-V4-CORE; harness ищет принятые поставки
по раскладке репозитория — fail-closed):

```
python -m pytest -q verification/h7_5_gate2_pre/tests
```

Команда запускает ТОЛЬКО GATE-2 PRE harness (никаких исторических
stage suites). Проверено на Python 3.12.16 / pytest 9.0.2; полный
прогон — 89 тестов, ≈5 сек. Требования к окружению: stdlib + pytest;
никакой сети, никакого системного времени, никакой случайности
(детерминизм — ТЗ §7.1–7.4).

Запуск одного TOBL (пример):

```
python -m pytest -q verification/h7_5_gate2_pre/tests/test_tobl_h5_9_execution_window.py
```

Изоляция имён модулей: тестовые файлы имеют уникальные имена
(`test_tobl_h5_*`); helper-пакет `gate2_harness` уникален; проверено
совместное выполнение с историческими suites
(`runtime_orchestration/tests`, `decision_engine/tests`,
`virtual_position/tests` — 124 теста вместе, без конфликтов).

## 3. Структура каталога

```
verification/h7_5_gate2_pre/
├── README.md                        этот файл (команды запуска)
├── REPORT.md                        отчёт о фактических результатах запуска
├── TOBL_COMPLIANCE_MATRIX.md        матрица соответствия тестов требованиям
├── SHA256_MANIFEST.txt              SHA-256 всех файлов поставки
├── conftest.py                      bootstrap sys.path (H.2/H.3/корень), маркер gate2_pre
├── gate2_harness/                   код harness (пакет)
│   ├── __init__.py
│   ├── fixtures_data.py             детерминированные fixture-данные (блоки каталога H.3)
│   ├── env.py                       сборка полной цепочки H.2→H.3→H.5→H.6→H.7.0→H.7.1→H.7.2.5→H.7.3.1
│   ├── scenarios.py                 детерминированные корпуса событий (S/T, тики, RESET, мульти-инстанс)
│   ├── driver.py                    два режима dispatch + окно ED-27 + книга ордеров окна
│   ├── comparison.py                snapshots, побитовое сравнение, диагностический diff
│   └── obligations.py               проверки гарантий H5 (T-1, P-7, P-8, R-1-зеркало, T-2)
└── tests/                           девять TOBL (уникальные имена модулей)
    ├── test_tobl_h5_1_dispatch_order.py
    ├── test_tobl_h5_2_h3_evolution.py
    ├── test_tobl_h5_3_h6_equivalence.py
    ├── test_tobl_h5_4_downstream_journals.py
    ├── test_tobl_h5_5_failure_branches.py
    ├── test_tobl_h5_6_reset_semantics.py
    ├── test_tobl_h5_7_partial_delivery.py
    ├── test_tobl_h5_8_replay.py
    └── test_tobl_h5_9_execution_window.py
```

## 4. Два режима обработки событий (гипотеза H5 singleton-run; §5.7.1)

* **A. `batch_post_pass` (базлайн)** — H5: РОВНО ОДИН вызов
  `SequentialEventLoop.run(batch)` (весь батч диспетчируется до
  первого downstream-шага, §5.7.3 п.1); затем post-pass —
  последовательный проход по парам `adapter.align()` В merge-порядке
  с разрешением окна каждого события ДО его advance (§5.7.3 п.4).
* **B. `interleaved`** — пособытийные вызовы `run([event_i])` в
  детерминированном merge-порядке ПУБЛИЧНОЙ функции
  `deterministic_stream_merge(batch)` (обязательство §5.6 п.1:
  ре-имплементация порядка запрещена; порядок драйвера == порядку
  `align()` — проверяется в каждом прогоне).

Пер-событийный downstream-протокол одинаков в обоих режимах
(канонический конвейер §3.1): decide → окно ED-27 → consume/interpret
(или RESET-протокол) → advance → risk gate → создание ордера.

## 5. Используемые публичные API принятых компонентов

* H5: `SequentialEventLoop.run`, `EventDispatcher`, `DispatchOutcome`,
  `EventLoopResult`, `deterministic_stream_merge`, `InMemoryBarSource`,
  `RuntimeAssembler`, `RuntimeLifecycleController`,
  `ExecutionRunRegistry`, `InstrumentDirectory`.
* H3: `RuntimeManager.create_instance`, `RuntimeInstance`
  (`process_event`, `execution_trace`, `state_payload`, `state_sha256`,
  `state_version`, `lifecycle_status`, `initialize`, `reset`),
  `RuntimeEvent`/`make_event`, `LifecycleStatus`.
* H6: `DecisionEngine.decide`, `DecisionInputAdapter.align/build_input`,
  `DecisionJournal.all_records/digest`, `DecisionState`,
  `DecisionConfig`, `DecisionOutputBinding`.
* H7.0: `DecisionStreamReader.consume`, `ReaderJournal`,
  `DecisionEvent`, `ResetNotice`, `reader_state_snapshot`.
* H7.1: `SignalInterpreter.interpret/apply_reset`, `SignalJournal`,
  `SignalRecord`, `state_snapshot`.
* H7.2.5: `RiskGate.set_profile/check/apply_reset`, `RiskJournal`,
  `RiskProfile`, `ConstraintSpec`, `RiskContext`, `state_snapshot`.
* H7.3.1: `VirtualPositionManager.apply/advance/on_reset/
  confirmed_watermark/applied_watermark/position_view/is_applied/
  transition_for/epoch_floor/reset_version_anchor/recovery_status/
  state_snapshot/journal`, `PositionJournal`
  (`all_records/digest/verify_continuity/verify_record`),
  `ExecutionPrice`, `validate_execution_price_causality`,
  `execution_price_sha256_of`, `PositionOperationPolicy`,
  `build_policy`, `SlotIdentity`, `PositionTransition`.
* H.2: `canonical_json/canonical_sha256`, `jsonable_copy`,
  `BlockRegistry`, `DefinitionStore`, `ProfileStore`,
  `DefinitionDocument`, `ParameterProfile`, `validate_profile`,
  `build_passport/verify_passport`.

### Задокументированное исключение (единственное)

`VirtualPositionManager._register_slot_identity(rid, identity)` —
ВНУТРЕННИЙ механизм регистрации slot-identity. ПУБЛИЧНОГО канала
регистрации слотов в H7.3.1 НЕ существует (PUBLIC_API §3; параметр
`slots` не утверждён владельцем). Прецедент — принятые тест-фабрики
VPM (`virtual_position/tests/vpm_test_helpers.py::make_manager`,
строки 193–204). Значения identity берутся ТОЛЬКО из публичных данных
(`engine.definition_sha256` / `engine.profile_hash` — реальные хеши
definition/profile, а не заглушки). Для соответствующих проверок
(watermark'ы, apply/advance/on_reset, view, journals) используется
ТОЛЬКО публичный API.

## 6. Ключевые проектные решения harness (соответствие ТЗ §7)

1. **Детерминизм**: все метки времени фиксированы; генераторы
   runtime_instance_id/execution_run_id — программные инъекции с
   последовательными значениями; никакой wall-clock, случайности,
   сетевых обращений (проверка: R-1-зеркало в каждом TOBL — повтор
   на свежем окружении воспроизводит snapshot побитово).
2. **Идентичные начальные состояния**: каждое сравнение выполняется
   на ДВУХ независимых окружениях, собранных ЗАНОВО из идентичных
   fixture-данных; «один и тот же уже изменённый runtime» между
   режимами не используется (ТЗ §7.5).
3. **Реальные журналы**: сравниваются настоящие SignalJournal,
   RiskJournal, PositionJournal (плюс журналы H.6 и Reader'а);
   подмена журналов принятых компонентов исключена по построению.
4. **Окно ED-27 без H7.5**: книга ордеров окна — собственная
   bookkeeping-структура harness, фиксирующая исходы окна вне H7.5
   (§5.7.1: «harness-драйвер фиксирует исходы окна вне H7.5»); позиционные
   переходы фиксирует РЕАЛЬНЫЙ VPM/PositionJournal. ExecutionEngine /
   ExecutionJournal не создаются и не эмулируются.
5. **Цена**: provider harness строит `ExecutionPrice` из verbatim
   bar-payload квалифицирующего события (ED-23; цена РОВНО `bar["open"]`,
   PD-7 без округления; ED-24: `price_time=None` +
   `EVENT_TIME_ABSENT_DECLARED`; `price_source_policy=LATER_EVENT`);
   pre-flight вызывает публичную `validate_execution_price_causality`
   (та же функция, что у VPM — согласование исходов pre-flight↔apply).
6. **Политика ре-активации после RESET** (зеркало §5.6 п.4): полная
   адресуемость экземпляра восстанавливается владельцем (R-5:
   `reinitialize()` + `activate()` — публичный API
   RuntimeLifecycleController) ТОЛЬКО на границах батчей (в конце
   `run()`); внутри батча события новой эпохи не доставляются
   (NO_ACTIVE_TARGET) — ИДЕНТИЧНО в обоих режимах (честное различие
   D3 не маскируется: интерлевинг не получает преимущества за счёт
   скрытых lifecycle-интервенций между dispatch-ами).
7. **Диагностика отказов**: `comparison.diff_snapshot` возвращает
   структурированный отчёт (путь в snapshot, ожидаемое/фактическое);
   `assert_bitwise_equal` печатает TOBL ID, контекст и первые
   расхождения (ТЗ §7.7). Исключения не проглатываются: ожидаемые
   отказы (например, PositionStateError в негативе F) фиксируются
   явной записью с error_class/error_detail и НЕ превращаются в
   успешные результаты (ТЗ §7.8).

## 7. Сценарии окна ED-27 (TOBL-H5-9)

| Сценарий | Поток | Проверка |
|---|---|---|
| A | S→T соседние (BAR_CLOSED квалифицирует) | fill_created → apply(S) → fill_applied ДО advance(T); applied == S-якорь; §3.1.1-трасса побитово |
| B | S→тик→T | order_cancelled(EXECUTION_WINDOW_EXPIRED) ДО advance(тика); поздний T не исполняет старый ордер; T создаёт новый |
| C | S→U1→U2→T | ордер отменён на U1 (первом следующем accepted-событии); T не исполняет старый ордер |
| D | RESET следующим событием | отмена PENDING по RESET-протоколу ДО on_reset; никаких fill/EXECUTION_WINDOW_EXPIRED; пост-reset обработка после границы батча |
| E | multi-instance интерливинг | изоляция per-rid; каждый watermark корректен; PJ побитово |
| F | нарушение окна (негатив) | advance-до-окна (явное воспроизведение дефекта glue, идентично в обоих режимах) → execution_blocked + execution_protocol_violation; попытка apply отклонена РЕАЛЬНЫМ guard 3 (PositionStateError); ордер заморожен PENDING; никаких ретро-cancel/fill |
| G | скоуп окна per rid (ED-28) | ≤1 outstanding на rid в любой момент — проверено на всех окно-корпусах обоих режимов |

Покрытие E-T23 (a)–(g): (a) тест A; (b) тест B; (c) тест C; (d)
watermark-трассировка побитово (тесты A/трасса + full_mixed в H5-8);
(e) негатив F; (f) S_A→BAR_CLOSED_B→BAR_CLOSED_A покрывается
corpus_window_multi_instance/изоляцией и negative-веткой провайдера
чужого инструмента (квалификация `_qualifies` по instrument_id); (g)
тест G. Примечание: мульти-инструментальный FILL в одном rid
заблокирован ED-28/PHASE 1.3 (≤1 outstanding на rid; событие несёт
РОВНО ОДИН instrument_id) — сценарий E-T23(f) на корпусе «два
инструмента/один rid» не воспроизводим по построению; изоляция по
инструментам покрыта through `_qualifies` (BAR_CLOSED чужого
инструмента не квалифицирует ордер) и corpus_same_instrument_two_runs.

Ограничение покрытия (честно, ТЗ §8): EXIT_CANDIDATE/EXIT-филлы не
воспроизводимы на реальной собранной цепочке — единственные
исполняемые блоки fixture-каталога H.3 — entry-блоки
(test_const_output/test_linear_counter/test_last_price_delta);
exit-правила требуют блоков семейства position_management_exit
начального каталога (SPECIFIED ONLY — не исполняются в Runtime,
UnsupportedBlock при сборке экземпляра H.3). Поэтому все ордера
harness — ENTRY-ордера; позиционные переходы PJ — OPENED /
RESET_CLEARING / diagnostic. Это ограничение fixture-среды, а не
драйвера окна: путь EXIT в окне (cancel/fill EXIT-ордера) использует
тот же код окна (симметрия входа/выхода — параметр side), а full
exit-покрытие входит в Post-implementation proof (TOBL-PI-1…4,
§5.7.2) на фактическом движке.
