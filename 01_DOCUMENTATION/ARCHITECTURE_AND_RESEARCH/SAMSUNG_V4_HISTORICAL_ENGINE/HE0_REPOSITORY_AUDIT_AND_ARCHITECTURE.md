# SAMSUNG V4 HISTORICAL ENGINE — TASK HE-0
# REPOSITORY FACT AUDIT & TARGET ARCHITECTURE

# РЕЖИМ ПРОЕКТА

READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS /
NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC EXECUTION ACTIVATION /
STRATEGY LOGIC: UNCHANGED / NO THRESHOLD IS OPTIMIZED / NO FILTER IS INSTALLED.

Настоящий документ — исключительно архитектурный аудит (TASK HE-0).
Ни один файл production-кода, ни один существующий тест и ни один принятый
документ не изменялись. Создан ровно один новый файл — настоящий документ.
pytest не запускался; commit/push/PR/merge не выполнялись.

---

## 0. BASELINE И МЕТОД АУДИТА

### 0.1. Baseline

[ФАКТ] Проверка выполнена на клоне репозитория `cristal-hub/Samsung-V4-CORE`,
ветка `main`:

| Параметр | Значение |
|---|---|
| Required baseline HEAD | `d2d0e1360fbb66b9a694876810d123989925ae78` |
| Фактический HEAD | `d2d0e1360fbb66b9a694876810d123989925ae78` |
| Совпадение | ДА — baseline подтверждён |
| Ветка | `main` |
| `git status` до анализа | чистое дерево (0 записей) |
| Дата HEAD | 2026-12-11 («Add files via upload») |
| Предыдущие коммиты | `0755f7b` (Restore accepted H7.4/H7.5 files; preserve R8-A delivery), `62ead8e`, `d3f0148`, `9b1585a`, `aa5e7fc` |

Baseline совпадает с требуемым; все факты ниже действительны для
`d2d0e1360fbb66b9a694876810d123989925ae78`.

### 0.2. Метод

- Проверялись реальные исходники, публичные API, зависимости и тесты;
  выводы не делаются по комментариям без подтверждения кодом.
- Везде, где это существенно, указаны файл и строка в формате
  `путь:строка` (номер строки действителен для baseline-HEAD).
- Маркировка фактов: **[ФАКТ]** — подтверждено исходниками/тестами;
  **[ПРЕДЛОЖЕНИЕ]** — архитектурное предложение настоящего документа,
  требующее отдельного решения владельца; **[СТАТУС ДОКУМЕНТА]** —
  статус, зафиксированный самим проверенным документом.
- Тесты не запускались (read-only аудит); тестовая база оценивалась
  по содержимому тестовых файлов.

### 0.3. Сокращения слоёв

| Слой | Пакет(ы) в репозитории | Стадия |
|---|---|---|
| H.2 | `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/` (подпакеты `strategy_definitions`, `parameter_profiles`, `strategy_passports`, `active_selection`, `block_registry`, `validators`, `compat`, `schemas`, `examples`) | Identity/конфигурация стратегий |
| H.3 | `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/` (+ `runtime_test_blocks/`) | Strategy Runtime |
| H.5 | `runtime_orchestration/` | Runtime assembly & event orchestration |
| H.6 | `decision_engine/` | Decision Engine |
| H.7.0 | `decision_stream/` | Decision Stream Reader |
| H.7.1 | `signal_interpretation/` | Signal Interpreter |
| H.7.2.5 | `risk_gate/` | Risk Gate |
| H.7.3.1 | `virtual_position/` | Virtual Position Manager (VPM) |
| H.7.4 | `audit_ledger/` | Audit & Accounting Ledger |
| H.7.5 | `virtual_execution/` | Virtual Execution Engine (режим FILL) |
| Stage 3 | `execution_audit_glue/` | External Execution Audit Glue |
| R2–R8 | `durable_persistence/`, `verification/h7_6_r2…r8/` | Windows/NTFS durability line (защищённая; вне скоупа HE-0) |
| Legacy | `candidate/` | Прежний консольный контур (sandbox, regression) |

---

## 1. КАРТА РЕПОЗИТОРИЯ (ПРОВЕРЕНО)

[ФАКТ] Верхний уровень (git-дерево baseline): `01_DOCUMENTATION/`,
`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/`, `Samsung_V4_STAGE_H3/`,
`audit_ledger/`, `candidate/`, `decision_engine/`, `decision_stream/`,
`durable_persistence/`, `execution_audit_glue/`, `risk_gate/`,
`runtime_orchestration/`, `signal_interpretation/`, `verification/`,
`virtual_execution/`, `virtual_position/` + корневые отчётные файлы.

[ФАКТ] Объём ключевых production-пакетов (строк `.py`, без тестов):
`runtime_orchestration` 2241; `decision_engine` 3633;
`signal_interpretation` 1451; `decision_stream` 2466; `risk_gate` 2379;
`virtual_position` 5737; `virtual_execution` 7099; `execution_audit_glue`
557; `audit_ledger` 3593; `strategy_runtime` (H3) 3081; H2-пакеты 7058;
`candidate/strategy_api.py` + `candidate/strategies/legacy_samsung_v4/` 1922.

[ФАКТ] Bootstrap путей: `runtime_orchestration/__init__.py:112-144`
(`_bootstrap_base_paths`) детерминированно ищет корни H.2/H.3 по предкам
каталога пакета и добавляет их в `sys.path` — раскладка
`<корень>/runtime_orchestration` рядом с
`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/` и `Samsung_V4_STAGE_H3/`.
Тот же трёхраскладочный поиск в `runtime_orchestration/tests/conftest.py:122-130`
и в `decision_engine/__init__.py:64-89`. Никакого чтения окружения.

---

## 2. АУДИТ ИСХОДНОГО КОДА

## 2.1. Стратегия и конфигурация

### 2.1.1. Где фактически находится исполняемая логика принятия решений

[ФАКТ] Цепочка принятия решений (полностью верифицирована):

1. **Формулировка стратегии** — H.2 `DefinitionDocument`
   (`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/strategy_definitions/model.py:159-381`):
   `strategy_id`, `strategy_version` (строгий SemVer), `blocks`
   (1..64 `BlockInstance{instance_id, block_id, block_version, role}`,
   роли `entry_filter | entry_confirmation | exit_rule | risk_declaration`),
   `entry_logic` (mandatory/scoring_groups/veto, глубина ≤4), `exit_logic.rules`,
   `constraints`, `data_requirements`. Сборка только через
   `from_mapping` (fail-closed, неизвестные ключи отклоняются).
2. **Параметры** — H.2 `ParameterProfile`
   (`parameter_profiles/model.py:59-75`): `param_spec_bindings`
   (binding ↔ params 1:1 в обе стороны, `validate.py:94-104`),
   пустой профиль запрещён (`model.py:216-220`).
3. **Сырые вычисления индикаторов** — исполнения блоков (executors):
   H.3 `BlockExecutor` (`strategy_runtime/blocks.py:86-116`) —
   детерминированная чистая функция `(BlockExecutionContext) -> BlockExecutionResult`;
   регистрация в `ExecutiveBlockRegistry` с проверкой против спецификации
   (`blocks.py:119-198`); SPECIFIED ONLY блокам исполнение запрещено
   (`blocks.py:158-163`, `UnsupportedBlock`).
   **Ключевой факт:** в репозитории зарегистрированы только ТРИ тестовых
   исполнителя — `runtime_test_blocks/technical.py:51` (`test_const_output`),
   `:91` (`test_linear_counter`), `:146` (`test_last_price_delta`);
   производственный каталог 31 блока
   (`block_registry/data/block_catalog_initial_v1.json`: ema, sma, ma_slope,
   adx_regime, macd, rsi, bollinger, atr, relative_volume, initial_stop,
   fixed_target, atr_stop, trailing_stop, break_even, time_exit,
   risk_per_trade, exposure_limit, …) — весь в статусе SPECIFIED
   (исполнителей НЕТ). Значит исполняемая торговая логика нового стека
   сегодня ограничена тестовыми блоками; реальная стратегия требует
   регистрации исполнителей блоков (см. §9, риски).
4. **Решение** — H.6 `DecisionEngine.decide(decision_input) -> Optional[DecisionResult]`
   (`decision_engine/decision_engine.py:121`, `:428-592`):
   семантика условий — `condition_evaluator.py:160-256` (10 закрытых
   операторов `eq/ne/gt/ge/lt/le/crosses_above/crosses_below/is_true/is_false`,
   трёхзначная логика Клина `and3/or3`); вход — mandatory (AND) → veto (OR,
   неопределённость = воздержание, Q-2) → scoring
   (`logic_evaluator.py:100-254`, `scoring_evaluator.py:47-117`);
   exit-правила все оцениваются, порядок `(priority asc, rule_id lex asc)`
   (Q-4); приоритет исходов: DECISION_ERROR > EXIT_* > NO_DECISION/EXIT_INDETERMINATE
   > ENTRY_* (`decision_engine.py:44-50,721-771`); вход считывается из
   append-only `instance.execution_trace()` через `DecisionInputAdapter`
   (`decision_input.py:127-292`, курсор forward-only).
5. **Интерпретация в сигнал** — H.7.1 `SignalInterpreter.interpret(DC-1) -> SignalRecord`
   (`signal_interpretation/interpreter.py:208-262`): закрытая таблица
   `DECISION_TO_SIGNAL_KIND` (`policy.py:118-125`): ENTRY_CANDIDATE→ENTRY_SIGNAL,
   EXIT_CANDIDATE→EXIT_SIGNAL, NO_DECISION/ENTRY_REJECTED/EXIT_REJECTED→NO_SIGNAL,
   DECISION_ERROR→ERROR_SIGNAL. Сигналы «НЕ означают разрешения на
   исполнение» (`signal_interpretation/__init__.py:25-27`).

[ФАКТ] Legacy-логика прежней стратегии (MA/BB/RSI/ADX, `StrategyManager.get_signal`)
находится в `candidate/strategy.py` и НОВЫМ стеком не используется:
grep по всем `candidate/**/*.py` на импорты
`runtime_orchestration|decision_engine|risk_gate|virtual_position|virtual_execution|…`
— 0 попаданий; единственная связь — файловый мост с закреплённым SHA-256:
`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/compat/stage_a_bridge.py:52-55`
(`ACCEPTED_STRATEGY_API_SHA256 = "94330280…3ee"` — фактический хеш
`candidate/strategy_api.py` совпадает; расхождение → `BridgeError`).

### 2.1.2. Инфраструктура vs вычисление сигналов

[ФАКТ] Инфраструктурные (не вычисляют торговых сигналов):
H.5 `runtime_orchestration` (самоописание в заголовке
`runtime_orchestration/__init__.py:25-28`: «H.5 — связующий
инфраструктурный слой…: нет Decision Engine, Portfolio/Risk/Position/Order,
брокерского исполнения, сети, исторического загрузчика и Backtest Engine»),
H.2 хранилища/паспорта/реестр, H.7.0 Reader, H.7.4 Ledger,
`execution_audit_glue`, `durable_persistence`.
Вычисляющие: H.3 block executors, H.6 evaluators + `DecisionEngine`,
H.7.1 `SignalInterpreter` (закрытая таблица отображения, не вычисление
новой логики). H.7.2 `RiskGate` — только сравнение наблюдаемых значений
с лимитами владельца (`gate.py:585-588`), формулы не вычисляет.

### 2.1.3. Контракты переключения стратегий и параметров

[ФАКТ] Два пути сборки экземпляра — `RuntimeAssembler.assemble(...)`
(`runtime_orchestration/assembler.py:173-385`):
- **Явный путь**: все три идентификатора `strategy_id + profile_id +
  profile_version` (частичная явность → `AssemblyError`, `assembler.py:242-252`;
  несколько версий definition у strategy_id → отказ, «молчаливый выбор
  версии запрещён», `assembler.py:211-224`).
- **Путь выбора**: `ActiveSelectionManager.current_for_instrument(figi, ticker)`
  (`active_selection/log.py:58-72`) — приоритет «точная запись INSTRUMENT →
  последняя GLOBAL», иначе `NoActiveSelectionError`; защита глубины:
  `record.profile_hash/config_hash` обязаны совпасть со свежей валидацией
  (`assembler.py:294-305`).
[ФАКТ] Активация владельцем — отдельный слой:
`RuntimeLifecycleController.activate(instance)` (`lifecycle_controller.py:78-105`);
сборщик `start()` не выполняет (CORRECTION C-3, `assembler.py:369-377`).

### 2.1.4. Идентичность стратегии, версия, профиль, config_hash

[ФАКТ] Цепочка идентичности (все хеши — `canonical_sha256` из
`validators/canonical.py`, детерминированный canonical JSON):

| Хеш | Где вычисляется | Что покрывает |
|---|---|---|
| `definition_sha256` | `validators/materiality.py:48-64` (документ без верхнеуровневого `display_metadata`) | формула стратегии + блоки + логика |
| `passport_sha256` | `strategy_passports/builder.py:194` (payload без хеша; проверка `verify.py:22-50` — побайтовое сравнение перестроенного паспорта) | definition_sha256 + catalog + param_specs + activation_mode |
| `profile_hash` | `parameter_profiles/model.py:96-112` + `validate.py:47-50` (payload без `created_at_utc`/`notes`) | привязки + значения параметров |
| `config_hash` | Stage A `compute_config_hash` через `compat/stage_a_bridge.py` (`parameter_profiles/validate.py:121-125`): canonical JSON `{config_hash_version, hash_algorithm, strategy_id, strategy_version, params}` (`candidate/strategy_api.py:502-553`) | нормализованные параметры |
| `block_catalog_sha256` | `block_registry/registry.py:173-180` | весь каталог спецификаций |
| `decision_config_sha256` | `decision_engine/decision_config.py:138-170` | definition/profile/config + bindings + threshold + cadence + policy_version |
| `run_spec_sha256` | `runtime_orchestration/run_registry.py:175-183` (без `created_at_utc`) | идентичность прогона целиком |

[ФАКТ] Итоговый паспорт прогона — `RunSpec`
(`runtime_orchestration/run_registry.py:108-223`): 12 идентификационных
полей + `data_source_id` (идентификатор набора данных, Q-04) + `assembler_version`;
реестр write-once с присоединением при полном совпадении хешей и
`RunIdentityError` при расхождении (`run_registry.py:269-316`);
наследник в H.7.4 — `RunIdentity` (`audit_ledger/model.py:199-264`, 13 полей).

### 2.1.5. Сериализуемое состояние и изоляция по инструментам

[ФАКТ] H.3 `RuntimeState` (`strategy_runtime/state.py:124-355`):
`payload()`, `state_sha256()`, `with_committed_event`, `with_reset`,
`integrity_check`; snapshot-конверт `build_snapshot_envelope`/`validate_snapshot_envelope`
(`state.py:356-599`), `rebuild_state_from_payload` (`state.py:600`);
`RuntimeInstance.restore_snapshot` восстанавливает состояние ТОЛЬКО в
заранее подготовленный INITIALIZED-экземпляр совместимой identity и
НИКОГДА не меняет `lifecycle_status` (`instance.py`, комментарии при
restore: «восстановление чужого/изменённого состояния запрещено»).
Изоляция: ключ экземпляра четырёхсоставный (instrument_id,
execution_run_id, strategy identity, runtime_instance_id)
(`strategy_runtime/identity.py:92-170`); события чужого прогона/инструмента
отклоняются (`instance.py:414-429`); H.6 `DecisionState` keyed
`(runtime_instance_id, stream_epoch, …)` («Изоляция по runtime_instance_id —
первый уровень внешнего ключа», `decision_state.py:31-45`); H.7.2/H.7.3
registries keyed `runtime_instance_id` (`gate.py:222-234`, `manager.py:125-190`).

### 2.1.6. Один и тот же код решений в историческом и обычном контуре

[ФАКТ] ДА, тот же экземпляр логики: все пакеты решений — pure stdlib,
без системного времени, случайности, сети, файлов; AST-тесты запрещают
`socket/ssl/urllib/http/asyncio/threading/random/uuid/datetime.now/open`
(`decision_engine/tests/test_j_errors_safety.py:206-241`,
`signal_interpretation/tests/test_f_ast_security.py`,
`decision_stream/tests/test_g_ast_security.py`, `test_f_reproducibility.py:169-187`);
`processing_timestamp` — опциональная метка владельца, исключённая из всех
хешей (V-9=B). Побитовая воспроизводимость доказана тестами:
`decision_engine/tests/test_k_determinism.py:212` (K-07 массовый replay),
`risk_gate/tests/test_h_deterministic_replay.py`,
`virtual_position/tests/test_group_g2_audit_determinism.py`,
`audit_ledger/tests/test_group_h_determinism.py`, `decision_stream` F1/F2.
Гипотеза «исторический контур = тот же стек + другой источник событий»
подтверждена архитектурой H.3: набор `RuntimeEventType` создан под оба
режима — «MARKET_DATA_UPDATE + BAR_CLOSED покрывают два режима будущего
использования (исторический — BAR_CLOSED, виртуальный — оба)»
(`strategy_runtime/events.py:27-33`).

### 2.1.7. Роль candidate/

[ФАКТ] `candidate/` — прежний контур: полный торговый цикл
(`main.py:5626 async def main()`, цикл 30 сек), скринер MOEX, Telegram-бот,
Tinkoff API. Жёстко ограничен песочницей: `tinkoff_client.py:182-184`
(`if not use_sandbox: raise SandboxRequiredError`), `config.py:162-163`
(`if not USE_SANDBOX: raise RuntimeError`), guard заявок
`build_safety.py:41-113` (`GUARDED_METHODS = ("post_market_order",
"cancel_order")` → `OrderSubmissionDisabledError` ДО сети), флаг
`trading.flag` (`main.py:596,847-848`). Заголовки: RESEARCH ONLY /
NO LIVE ORDERS (`strategy.py:16-19`, `strategy_api.py:95-96`).
Исторического/бэктест-режима внутри candidate НЕТ: «исторический симулятор —
Этап E» явно вне контракта (`strategy_api.py:17`); `candidate/engine.py`
не существует (только `engine_config.py` + `engine.json` с
`ACTIVE_STRATEGY: null`); локального хранилища свечей нет (данные каждый
цикл из API). `legacy_samsung_v4` зарегистрирован `activatable=False,
regression_only=True` (`candidate/strategies/__init__.py`,
`legacy_samsung_v4/__init__.py:28-33`), `evaluate_entry` требует
`origin == "regression_harness"` (`strategy.py:186-194`).
**Вывод: candidate/ — legacy/regression-слой и hash-pinned источник
Stage-A контракта параметров; в исторический движок не входит.**

## 2.2. Runtime и обработка событий

### 2.2.1. Можно ли подавать исторические бары через существующий RuntimeEvent

[ФАКТ] ДА. `RuntimeEvent` (`strategy_runtime/events.py:182-355`) —
иммутабельное событие с закрытым набором типов (`events.py:72-79`):
`MARKET_DATA_UPDATE`, `BAR_CLOSED`, `SESSION_STARTED`, `SESSION_ENDED`,
`RESET_REQUESTED`. Payload `BAR_CLOSED` = ровно `{"bar": {open, high, low,
close, volume}}` (`events.py:88,137-174`): цены — конечные положительные
числа, volume — конечный неотрицательный, OHLC-геометрия
(high ≥ max(open,close), low ≤ min(open,close), high ≥ low) — иначе
`InvalidEvent` (fail-closed, бар не «чинится»).

### 2.2.2. InMemoryBarSource как основа исторического event driver

[ФАКТ] ДА, это и есть заготовленный исторический источник:
`runtime_orchestration/bar_source.py:76-280` — «Детерминированный источник
событий одного потока (instrument_id, execution_run_id, stream_epoch) из
явно переданных баров. Без сети, без системных часов, без загрузки данных».
- Вход: последовательность записей ровно
  `{"event_time": "<ISO-8601 UTC>", "bar": {...}}` (неизвестные ключи →
  `BarSourceError`, `bar_source.py:154-162`).
- `load_bars` (`:128-193`): валидация каждого бара ПРИНЯТЫМИ функциями H.3
  (`validate_bar_payload`, `parse_event_time`); строго возрастающие
  `event_time` внутри набора (`:183-187`); пустой набор → `BarSourceError`.
- `events()` (`:214-270`): `SESSION_STARTED` (время первого бара) + по
  `BAR_CLOSED` на каждый бар + `SESSION_ENDED` (время последнего бара);
  `sequence_number = 1..N` непрерывно внутри источника; event_id —
  детерминированный `'<type>-<seq:06d>-<hash16>'` от идентичности потока
  (`:197-212`); «идентичный вызов → побитово идентичный кортеж событий».
- Заголовок (`:32-35`): «никаких чтений файлов/сети; никаких часов;
  никаких "поправок" OHLC/времени».

### 2.2.3. Ограничения sequence_number, event_time, stream_epoch, execution_run_id

[ФАКТ] Проверки приёма события экземпляром (`strategy_runtime/instance.py:395-471`):
- только статус ACTIVE (`:405-409`);
- `instrument_id` совпадает (`:414-419`), `execution_run_id` совпадает
  («событие одного прогона не принимается экземпляром другого прогона»,
  `:423-429`), `stream_epoch` == текущий поток (`:440-446`);
- `sequence_number == last_sequence + 1` — непрерывность внутри потока,
  пропуски/повторы назад отклоняются (`:453-461`);
- `event_time` НЕ МЕНЬШЕ времени предыдущего события (равенство допустимо,
  `:462-471`);
- повтор `event_id` → `DuplicateEvent` (`:447-452`).
Любое нарушение — состояние экземпляра не меняется (транзакционность H.3).

[ФАКТ] Слияние нескольких потоков (`event_loop.py:100-178`,
CORRECTION T-1): группировка по `S(e) = (instrument_id, execution_run_id,
stream_epoch)`; внутрипотоковый порядок ЖЁСТКО `(sequence_number, event_id)`
— «поток не переставляется по времени НИКОГДА» (G-1); межпотоковое слияние
— голова с минимальным `M(h) = (parse_event_time(event_time), instrument_id,
execution_run_id, stream_epoch, sequence_number, event_id)` с fallback
`canonical_json(event.as_dict())` (тотальный порядок). Без look-ahead,
без скрытой буферизации (G-3), «каждый шаг потребляет РОВНО одну голову».

### 2.2.4. Гарантия порядка нескольких инструментов

[ФАКТ] Порядок доставки нескольких инструментов задаётся
`deterministic_stream_merge` (выше) и не зависит от порядка подачи:
очереди сортируются по S(e), головы выбираются по M(h);
при одинаковых данных — одинаковый глобальный порядок (G-2, G-6).
Диспетчер (`dispatcher.py:90-227`): адресат = экземпляр с совпадающим
`(instrument_id, execution_run_id)` в статусе ACTIVE; 0 адресатов →
`DispatchError(NO_INSTANCE_FOR_KEY | NO_ACTIVE_TARGET)`; >1 →
`AmbiguousDispatchError` (конфликт не «разрешается» выбором кандидата);
обход адресатов отсортирован по `runtime_instance_id`.

### 2.2.5. Как исключён look-ahead

[ФАКТ] Многоуровнево:
- источник подаёт только загруженные (прошлые) бары; будущего доступа нет
  (`bar_source.py:32-35`);
- батч — неизменяемый снимок; между `run()` ничего не хранится (R-1,
  `event_loop.py:58-63,230-232`);
- состояние экземпляра — функция прошлых событий; H.6: «Нет look-ahead:
  состояние — функция прошлых событий» (H6 TZ §7);
- Risk Gate: свежесть контекста — строгое равенство F-1
  `context.stream_epoch == signal.stream_epoch AND context.state_version ==
  signal.state_version_after` («несвежий/опережающий контекст… look-ahead
  исключён», `gate.py:453-479`);
- цена исполнения: `validate_execution_price_causality`
  (`virtual_position/pricing.py:360-448`) — «не-раньше-сигнала:
  state_version ≥ signal.state_version_after… цена до сигнала = look-ahead»;
  `LATER_EVENT` = строго последующее событие той же эпохи;
- заполнение: цена РОВНО `bar["open"]` следующего accepted-события
  (NEXT_BAR_OPEN, ED-7; `virtual_execution/pricing.py:188-225`);
  «не придумывать цену при отсутствии доказательств» —
  `FORBIDDEN_PRICE_FALLBACKS` (`virtual_position/dictionaries.py:104-118`).

### 2.2.6. API воспроизведения одной и той же последовательности

[ФАКТ] `InMemoryBarSource.events()` побитово идентичен при одинаковых
входах; `deterministic_stream_merge` — чистая функция снимка;
`DecisionInputAdapter.align(batch, result)` (1:1 с исходами цикла,
`decision_input.py:142-179`); `DecisionJournal/SignalJournal/RiskJournal/
PositionJournal/ExecutionJournal` имеют `digest()`/`digest_for()`
(canonical_sha256); `RuntimeState.state_sha256()`; `RunSpec.run_spec_sha256()`;
детерминированные инъекции: `SequentialIdGenerator` (`identity.py:182-207`),
`ExecutionRunRegistry(id_generator=…)` (`run_registry.py:239-259`) —
прецедент воспроизводимого прогона (сценарий 67), использован в полной
сборке `virtual_execution/tests/stack.py:381-470` (`H75Stack`).

### 2.2.7. Что нельзя использовать без изменения контрактов

[ФАКТ] Ограничения (важно для драйвера истории):
1. `InMemoryBarSource` всегда нумерует `sequence_number с 1` и не имеет
   параметра смещения: порционная подача истории через несколько источников
   даст конфликт непрерывности на экземпляре. Варианты без изменения кода:
   (а) один источник на весь набор (полная загрузка) + нарезка кортежа
   `events()` на батчи; (б) построение событий порций через публичный
   `make_event` (`strategy_runtime/events.py:358-379`) с непрерывной
   нумерацией. Оба варианта — обязанности драйвера-владельца.
2. `SequentialEventLoop.run([])` отклоняет пустой батч
   (`event_loop.py:220-223`) — драйвер обязан не подавать пустые окна.
3. Активация/реинициализация — только владелец через
   `RuntimeLifecycleController` (цикл/диспетчер lifecycle-переходов не
   выполняют, `event_loop.py:58-63`, `dispatcher.py:33`).
4. Между вызовами `run()` цикл ничего не хранит — вся память прогресса
   находится в экземплярах и журналах слоёв (для длинной истории это
   требование управления окнами — см. §10, риск R-3).
5. Сам по себе стек H.5 не содержит исторического загрузчика файлов и
   Backtest Engine (явная граница, `runtime_orchestration/__init__.py:25-28`) —
   их создание не правка контрактов, а НОВЫЙ слой (см. §5).

## 2.3. Риск, позиции и виртуальное исполнение

### 2.3.1. Как сигнал проходит риск-проверку

[ФАКТ] `RiskGate.check(signal, context)` (`risk_gate/gate.py:294-...`),
канонический конвейер (9 шагов, `gate.py:21-106`):
валидация типа → маршрутизация (только ENTRY_SIGNAL/EXIT_SIGNAL,
`gate.py:324-331`; `ROUTABLE_SIGNAL_KINDS`) → state-guards (epoch floor,
идемпотентность по `signal_sha256`, `gate.py:333-352`) → структурная
валидация `RiskContext` (класс A) → связывание/свежесть (класс B,
строгое равенство F-1, `gate.py:453-479`) → EXIT-ветка → наличие профиля
для ENTRY → оценка включённых групп в лексикографическом порядке →
фиксация (journal-append ДО регистрации).
[ФАКТ] Реестр ограничений v1 — ровно 6 групп (`policy.py:57-71`):
`MAX_ACTIVE_POSITIONS`, `MAX_POSITIONS_PER_INSTRUMENT`,
`MAX_INSTRUMENT_EXPOSURE`, `MAX_TOTAL_EXPOSURE`, `MIN_PERIOD_PNL`,
`MAX_CONSECUTIVE_LOSSES`; только сравнение, без вычислений.
EXIT — integrity-only pass-through (RQ-1, `gate.py:497-518`).
[ФАКТ] Fail-closed: ENTRY при отсутствующем контексте/секции → финальный
`INDETERMINATE / RISK_STATE_UNAVAILABLE` («отсутствующие данные НИКОГДА
не интерпретируются как ноль», `gate.py:84-86,553-574`); ENTRY без профиля →
`BLOCKED / RISK_POLICY_ABSENT` (`gate.py:528-544`); битый контекст →
исключение, вердикт не создаётся, реестр не мутирует (`gate.py:383-390`).
Вердикт — `RiskVerdict` (`verdict.py:146-189`, 13 инвариантов §2.3,
`allowed ⇔ PERMITTED`).

### 2.3.2. Как формируется и подтверждается виртуальная позиция

[ФАКТ] `VirtualPositionManager` (`virtual_position/manager.py:192-...`),
одна замороженная политика на конструкцию (`set_policy` отсутствует —
H7.3.1, `manager.py:1894-1912`):
- протокол advance-first (PD-20): `advance(runtime_instance_id, stream_epoch,
  state_version)` (`manager.py:458-577`) — единственный канал подтверждения
  события; правила: после RESET первое событие = ровно `anchor+2`,
  bootstrap `v ≥ 2`, внутри эпохи `v == confirmed+1`, `v ≤ confirmed` —
  идемпотентный no-op, разрыв → `GAP_DETECTED` (P-24 suspension);
- `apply(signal, verdict, execution_price, *, view=None)` (`manager.py:594-...`)
  guards 0–9: привязка пары DC-5/DC-6 field-by-field, `verdict.allowed is
  True`, подтверждение `confirmed == (signal.stream_epoch,
  signal.state_version_after)`, валидация цены, разрешение FSM;
- автомат: слот `FLAT|OPEN|CLOSED|CLEARED` (`state_machine.py:48-62`;
  `OPENED: FLAT→OPEN`, `CLOSED: OPEN→CLOSED`, `RESET_CLEARING: OPEN→CLEARED`);
  частичных закрытий/переоткрытий НЕ существует (`state_machine.py:17-18`);
- идентичность: `position_id = canonical_sha256({rid, run, instrument,
  definition_sha256, profile_hash, stream_epoch, position_seq})` (PD-1,
  `model.py:186-197`); `SlotIdentity = {definition_sha256, profile_hash}`;
- учёт: `realized = (exit_price − avg_entry_price) × qty × direction − fees`
  (`state_machine.py:237-294`); экспозиция — GROSS неотрицательная (PD-10,
  `views.py:17-19,175-192`); RESET при открытой позиции → `RESET_CLEARING`
  без цены/комиссии/PnL, `pnl_unresolved=True` (PD-11, `manager.py:1246-1316`);
- восстановление — replay только СВОЕГО журнала (`manager.py:1341`).

### 2.3.3. Обязательные правила причинности цены

[ФАКТ] `validate_execution_price_causality` (`virtual_position/pricing.py:360-448`),
6 правил: (1) совпадение эпохи; (2) привязка к исходному решению
(`signal_decision_sha256`); (3) не-раньше-сигнала — `state_version ≥
signal.state_version_after` (верхней границы НЕТ; нарушение →
`PRICE_CAUSALITY_REJECTED`, «цена до сигнала = look-ahead»);
(4) согласованность `price_source_policy`: `SAME_EVENT_LATER_POINT` =
тот же `event_id`/`sequence_number`; `LATER_EVENT` = СТРОГО последующее
событие той же эпохи; (5) провайдер зарегистрирован в
`price_policy.provider_versions` (NQ-5); (6) tick_size/precision (PD-7).
Отказ → `PriceRejection` → диагностический переход `EXECUTION_PRICE_REJECTED`
(`manager.py:748-772`).

### 2.3.4. Ограничения ExecutionPrice

[ФАКТ] `ExecutionPrice` (VP-5, `virtual_position/pricing.py:95-208`) —
ЕДИНСТВЕННАЯ цена перехода: цена конечная > 0, без округления со стороны
VPM; `price_basis` обязан быть `OWNER_EXPLICIT` (единственное допустимое
значение, `dictionaries.py:90`); `time_policy ∈ {EVENT_TIME_PROVIDED,
EVENT_TIME_ABSENT_DECLARED}`; `price_source_policy ∈ {SAME_EVENT_LATER_POINT,
LATER_EVENT}`; якоря ≥ 1; `signal_decision_sha256` hex64; `causality_token`
непустой; provenance-мэппинги slippage/normalization (`{applied, method,
provider_version[, tick_size]}`). Конструируется ТОЛЬКО доверенным
провайдером через glue, никогда самим VPM (`pricing.py:12-15`).
Запрещённые fallback-цены перечислены и НЕдостижимы
(`dictionaries.py:102-118`: `LAST_KNOWN_PRICE`, `PREVIOUS_CANDLE_CLOSE`,
`CURRENT_CANDLE_CLOSE`, `ARBITRARY_MARKET_DATA_VIEW`, `ZERO_PRICE`,
`PREVIOUS_OPERATION_PRICE`).
[ФАКТ] `ReferencePrice` — mark ТОЛЬКО для снимков (unrealized PnL/экспозиция),
конвертация в ExecutionPrice запрещена (PD-6, `pricing.py:20-22,230-281`);
`MarketDataView` — «НЕ источник цены перехода» (`pricing.py:296-343`).

### 2.3.5. Где допустимо использовать исторические OHLC-цены

[ФАКТ] Три легальных места:
1. payload `BAR_CLOSED`-события (вход стратегии; валидация H.3);
2. `BarEvidence` (`virtual_execution/pricing.py:53-105`) — доказательство
   окна исполнения, строится glue из исходного `RuntimeEvent` +
   `DispatchOutcome`; цена филла — РОВНО `bar["open"]` квалифицированного
   события (`pricing.py:188-225`); «high/low/close/volume НЕ копируются
   в доказательства» цены (`pricing.py:272-277`);
3. `ReferencePrice` (mark) для снимков — любая явная историческая цена,
   поданная владельцем, НИКОГДА не цена перехода.
Использование intrabar high/low/close как цены сделки текущими
контрактами не предусмотрено (см. §5.4, решение владельца).

### 2.3.6. Контракты виртуального исполнения, пригодные для backtest

[ФАКТ] `virtual_execution` (H7.5) — именно модель виртуального заполнения
(не только аудит): заголовок `virtual_execution/__init__.py:9-15` —
«принимает разрешённые к исполнению сигналы, создаёт виртуальные заявки,
определяет возможность их исполнения на РОВНО следующем accepted-событии
(окно ED-27), формирует виртуальные Fill и согласованно применяет их к VPM…
H7.5 НЕ является историческим бэктестером; НЕ отправляет реальные заявки
брокеру». Ратифицированная семантика v1:
- `ExecutionConfig`: `execution_enabled` по умолчанию False (ED-18;
  никаких env/скрытых переключателей), `price_event_kinds = ("BAR_CLOSED",)`
  (ED-6, `models.py:78-92`);
- заявка → РОВНО ОДИН полный филл (без частичных, ED-5/INV-3);
  ≤1 PENDING-заявка на `runtime_instance_id` (ED-5);
- окно исполнения ED-27: филл возможен ТОЛЬКО на следующем accepted-событии;
  если оно не квалифицированный `BAR_CLOSED` — заявка отменяется ДО его
  advance (`EXECUTION_WINDOW_EXPIRED`); fill-before-advance (INV-4);
- цена = NEXT_BAR_OPEN (`price_source_policy=LATER_EVENT`,
  `time_policy=EVENT_TIME_ABSENT_DECLARED` — ED-24);
- провайдер цены вызывается РОВНО один раз, ноль retries; явный отказ
  провайдера → отмена заявки; никаких фабрикаций (`pricing.py:22-25`);
- FSM: заявка `PENDING→FILLED→APPLIED|CANCELLED`, филл `CREATED→APPLIED|VOIDED`;
  недопустимый переход — громкий отказ (`lifecycle.py:27-68`);
- двухжурнальный протокол handoff: `fill_created` → `vpm.apply` →
  `fill_applied` (после проверок якорей, `engine.py:2065`).

### 2.3.7. Только инфраструктура (не моделируют заполнение)

[ФАКТ] `risk_gate` (сравнение с лимитами), `decision_engine`,
`signal_interpretation` (закрытая таблица), `decision_stream` (доставка),
`audit_ledger` (цепочка аудита), `execution_audit_glue` (доставка записей
`ExecutionJournal` → `AuditLedger`, единственная операция `deliver()`,
`coordinator.py:250-368`), H.3/H.5 runtime. Сам `ExecutionEngine`
моделирует окно/филл, но НЕ моделирует: slippage, spread, частичные филлы,
стоп-заявки, liquidity, intrabar-траектории, lot-округление (округление —
зона политики владельца), тайм-экспирацию по wall-clock (U-10 отложено).

### 2.3.8. Где должна находиться отдельная модель исторического заполнения

[ФАКТ + ПРЕДЛОЖЕНИЕ] Граница: расчёт сигналов (H.2→H.3→H.6→H.7.0/H.7.1),
риск (H.7.2) и учёт позиции (H.7.3) — общие; модель заполнения —
сторона «цена/филл». В текущем репозитории ratified-модель заполнения уже
существует (H7.5, NEXT_BAR_OPEN, окно ED-27) и является детерминированной
моделью, пригодной для истории v1 — см. §5.E. Если владельцу потребуется
иная конвенция (intrabar SL/TP, slippage, частичные филлы), отдельная
модель должна жить в НОВОМ пакете (предлагается `historical_engine/`,
см. §5) и НЕ изменять ратифицированные пакеты; точка композиции —
собственные `ExecutionPrice` (OWNER_EXPLICIT) + `VPM.apply` как контрактная
граница; менять `ExecutionEngine` для другого окна запрещено без решения
владельца (окно — логика движка, `engine.py:1185-1408`).

### 2.3.9. Полная цепочка координации (факт)

[ФАКТ] `ExecutionCompositionRoot` (`virtual_execution/composition.py:269-...`)
— готовый composition root всей цепочки: конструктор принимает
position_policy, execution_config, position_manager, event_loop,
decision_input_adapter, decision_engine, stream_reader, signal_interpreter,
risk_gate, risk_context_factory (PD-16), stream_merge
(= публичная `deterministic_stream_merge` H.5), instance_reactivator
(владельческий цикл `RuntimeLifecycleController: reinitialize → activate`),
instance_resolver, price_provider, engine, journal.
`run(batch, mode="interleaved"|"batch_post_pass")` (`:372-437`) на батч:
шаг 1 решение (H.6 decide); шаг 2 фаза окна заполнения ДО advance
(на `APPLY_OBLIGATION` glue выполняет `vpm.apply(исходный signal,
исходный verdict, ExecutionPrice, view=None)` и `confirm_fill_applied`);
шаги 3–5 reader/interpret/RESET-протокол (engine.on_reset →
interpreter.apply_reset → gate.apply_reset → vpm.on_reset →
verify_reset_consistency); шаг 6 advance; шаг 7 risk-фаза (фабрика
RiskContext по precedent `composition.py:833-852`, `gate.check`, затем
`engine.process_allowed_decision`). Ошибка чтения position-view ДО
Risk Gate — «Risk Gate НЕ вызывается вовсе (никакого фиктивного нуля)»
(`composition.py:820-829`).
[ФАКТ] Эталон сборки всей цепочки: `virtual_execution/tests/stack.py::H75Stack`
(`:381-515`) — fixture-реестр + `RUNTIME_TEST_EXECUTORS` + H.2-артефакты +
`InstrumentDirectory` + `ExecutionRunRegistry(SequentialRunIds())` +
`RuntimeManager(SequentialIdGenerator(...))` + `RuntimeAssembler` +
`RuntimeLifecycleController.activate` + `EventDispatcher`/`SequentialEventLoop`
+ `DecisionEngine`/`DecisionInputAdapter` + `DecisionStreamReader` +
`SignalInterpreter` + `RiskGate` + `VirtualPositionManager` +
`ExecutionCompositionRoot`.

---

## 3. АУДИТ СУЩЕСТВУЮЩИХ ДОКУМЕНТОВ

### 3.1. Документы Stage 1.1 — статус

[СТАТУС ДОКУМЕНТА] Все четыре документа Stage 1.1 сами себя объявляют
ПРЕДЛОЖЕНИЯМИ, не реализованной архитектурой:
- `STAGE1_1_CORRECTED_BACKTEST_COMPATIBILITY_REQUIREMENTS.md:15-17`:
  «Статус: требования — **ПРЕДЛОЖЕНИЕ** (этап 1 ничего не реализует,
  backtest-движок не разрабатывается — §5 ТЗ)»; `:20-22`:
  `STAGE 1.1 — DOCUMENTATION ONLY / SOURCE CODE UNCHANGED`.
- `STAGE1_1_CORRECTED_STRATEGY_SWITCH_ARCHITECTURE.md:15-18`: «всё
  содержимое разделов 2-9 — **ПРЕДЛОЖЕНИЕ**… Реализация — предмет
  отдельного одобрения»; §9: «Backtest-движок не проектируется — только
  требования к совместимости».
- `STAGE1_1_ADDENDUM.md:15-26`: `STAGE 1.1 — DOCUMENTATION ONLY`;
  таксономия доказательств FACT/INFERENCE/PROPOSAL/UNKNOWN; §9:
  вердикт «NOT READY FOR IMPLEMENTATION PLANNING», условия C-1…C-7.
- `STAGE1_1_CORRECTED_PARAMETER_USAGE_MAP.md:15-18`: DOCUMENTATION ONLY
  (исправлена только формула per_share_risk в §3.1).
[СТАТУС ДОКУМЕНТА] `STRATEGY_PARAMETERS_INVENTORY.md:15-17` —
«ФАКТ-ориентированная инвентаризация» параметров commit `main@884cefd`
(инвентаризация legacy-конфигурации, ничего не предлагала).

### 3.2. Сопоставление предложений Stage 1.1 с актуальным кодом H2–H7

| # | Предложение Stage 1.1 | Статус в коде baseline | Комментарий |
|---|---|---|---|
| A1 | Слой `ExecutionAdapter` с двумя реализациями (BACKTEST EXECUTION MODEL / T-Invest sandbox) (BACKTEST §1, T-4) | **Нет в коде.** Имени `ExecutionAdapter` не существует; аналог со стороны исполнения — `virtual_execution` (PriceEvidenceProvider/NextBarOpenPriceProvider) | Устарело: концепция сменилась на ratified H7.5 FILL-режим |
| A2 | Отдельная детерминированная event-driven модель исполнения; допущения A-1…A-13 в config_hash; консервативное intrabar SL/TP правило (T-8, T-8.3, ADDENDUM §6.3) | **Не реализовано.** Backtest-пакета нет; H6/H7.1 прямо запрещают себе backtest (H6 TZ §1.3; H7_1 §9) | Действующее ПРЕДЛОЖЕНИЕ; частично конфликтует с ратифицированным ED-5 (см. A12) |
| A3 | Сериализуемое per-(strategy_id, FIGI) состояние | **Реализовано под другими именами**: H.3 изоляция по (instrument_id, execution_run_id) + snapshot-конверты | Совпадает по существу, имена другие |
| A4 | `StrategyBase` c `get_signal/compute_exit_levels/evaluate_exit/on_extremes` | **Нет в коде** (grep 0); слой стратегии = H.2 DefinitionDocument + блоки + H.6 | Устарело: новая архитектура — блоки, не класс-стратегия |
| A5 | `STRATEGY_REGISTRY` + `ACTIVE_STRATEGY` одной настройкой | **Частично, другая ветка**: в candidate — `register_strategy/StrategyRegistration` (legacy), в новом стеке — H.2 stores + ActiveSelection + явная тройка в `RuntimeAssembler` | Функциональный эквивалент есть; имя — нет |
| A6 | `config_hash` в каждой записи; `config_snapshot_<hash>.json` | `config_hash` реализован (H.2); журнал — hash-цепочки lineage (decision_sha256→signal_sha256→verdict_sha256→order/fill→audit) вместо CSV-снапшота | Развито дальше Stage 1.1 |
| A7 | Инъекция `clock()` вместо `datetime.now` (T-1.3) | **Заменено более сильным правилом**: системное время отсутствует вообще; время только из `event_time`; единственная точка `datetime.now` — метаданные `active_selection/log.py:136-141` | Stage 1.1-механизм не нужен и был бы нарушением AST-правил H6/H7 |
| A8 | Таблица операций брокерского адаптера (get_positions, post_market_order…) | Существует только в legacy `candidate/` (tinkoff_client) | К новому стеку отношения не имеет |
| A9 | Воспроизведение сделки из CSV-строки | Реализовано иначе: journals + digests + canonical JSON, write-once дампы (`RunSpec.save_directory`) | Развито |
| A10 | SL/TP внутрь стратегии; движок хранит жёсткие капсы | В новом стеке SL/TP-домена нет вообще: выходы только EXIT-сигналы H.6; sizing — политика владельца (PD-3/PD-4) | Требует решения владельца (см. §11) |
| A11 | Симулятор на 5-мин свечах, MAE/MFE от 5-мин high/low | Echo: v1 H7.5 — ровно `{BAR_CLOSED}`-цены и BAR_ONLY cadence; MAE/MFE нигде нет | Legacy-специфика, не перенесена |
| A12 | Безопасность параметров: нет silent defaults | **Реализовано культурой fail-closed**: Q-1 threshold без дефолта (`decision_engine.py:264-292`), bindings fail-closed, `validate_profile` 1:1, пустой профиль запрещён, `default_params()` legacy-класса бросает исключение | Подтверждено кодом |
| A13 | Частичное заполнение как допущение A-5 | **Конфликт**: ратифицировано противоположное — ED-5/INV-3 «без частичных филлов»; slippage-моделирование — non-goal (PD-8) | Прямой конфликт предложений Stage 1.1 с ratified H7.5 — требуется решение владельца |
| A14 | Инвентаризация параметров legacy (INVENTORY) | Факты верны для candidate; к новому стеку применимы только принципы | Справочный документ |

### 3.3. HISTORICAL_COMPATIBILITY.md (H.2)

[СТАТУС ДОКУМЕНТА] Описательный документ принятого слоя H.2 (не proposal).
Ключевые подтверждённые кодом положения:
- «все сущности H.2 спроектированы для последующего использования при
  историческом тестировании» (`HISTORICAL_COMPATIBILITY.md:3-4`);
- время не входит ни в один хеш; единственная точка `datetime.now` —
  `active_selection.log.now_utc_iso` (`:18`; проверено `log.py:136-141`);
- «Исторический движок НЕ трогается… H.2 не исполняет торговую логику» (`:47-49`);
- look-ahead-наследование: срез `[0..i]` и решения на закрытии
  (`close_candle_confirmation` — блок каталога, инвариант «решения на
  закрытии свечи»), `:76-79`; блок подтверждён в каталоге
  (`block_registry/data/block_catalog_initial_v1.json:828`);
- «полноценная изоляция экземпляров — будущий Strategy Runtime, H.3» (`:87-90`)
  — реализовано H.3 (см. §2.1.5).

### 3.4. Контракты H6/H7 (нормативные для исторического движка)

[СТАТУС ДОКУМЕНТА] H6 TZ — «ФИНАЛЬНАЯ РЕДАКЦИЯ H.6.0.1» с маркировкой
[ФАКТ]/[ПРИНЯТО]/[ПРЕДЛОЖЕНИЕ]/[ЗАФИКСИРОВАНО]; H7.2 — «УТВЕРЖДЕНА
ВЛАДЕЛЬЦЕМ» (RQ-1…RQ-12); H7.3 — PD-1…PD-20 RESOLVED; H7.4 — architecture
only фаза; H7.5 — «Все ED-1…ED-31 РАТИФИЦИРОВАНЫ» (PHASE 1.7).
Нормативные для исторического контура правила (все подтверждены кодом,
см. §2):
1. время — только `event_time` из данных; `processing_timestamp` —
   метка владельца вне идентичности (V-9=B);
2. no look-ahead (срез прошлого, свежесть F-1, причинность цены по якорям);
3. побитовая воспроизводимость повторного прогона (hash-цепочки + тесты);
4. append-only журналы, RESET не очищает историю (AL-8/AL-11);
5. fail-closed: отсутствующие данные ≠ ноль; ошибки не дают «одобрений»
   (DECISION_ERROR несовместим с ENTRY_*/EXIT_*);
6. события: BAR_CLOSED — главное решающее событие; MARKET_DATA_UPDATE —
   только при cadence BAR_AND_TICKS; SESSION_*/RESET_REQUESTED — без
   торговых решений (Q-5, `decision_engine.py:476-487`);
7. исполнение v1: NEXT_BAR_OPEN, окно ED-27, полные филлы, один ордер
   на экземпляр, `execution_enabled=False` по умолчанию.
[СТАТУС ДОКУМЕНТА] Мелкие расхождения документ-код: ARCHITECTURE_H7_5.md §3
называет фасад `VirtualExecutionEngine`, код-класс — `ExecutionEngine`
(`engine.py:167`; публичный алиас `VirtualExecutionEngine = ExecutionEngine`
есть в `virtual_execution/__init__.py`) — устаревание имени, не конфликт.
Документ H7_2 в момент написания говорил «risk_gate ещё не реализован» —
ныне реализован. Ни одно из этих расхождений не меняет контрактов.

### 3.5. Итог сопоставления документов

- **Подтверждено кодом**: изоляция состояния (A3), отсутствие silent
  defaults (A12), no-system-time (сильнее A7), identity-цепочка хешей,
  детерминированное слияние потоков, fail-closed partout, NEXT_BAR_OPEN
  модель (v1), ветирование ENTRY/EXIT, каденция BAR_ONLY.
- **Подтверждено только документацией (предложения)**: ExecutionAdapter,
  StrategyBase, A-1…A-13, intrabar SL/TP правило, 5-мин MAE/MFE,
  config_snapshot-механика, STRATEGY_REGISTRY-имя.
- **Устарело/конфликтует**: частичные филлы (A13 против ED-5),
  slippage/spread моделирование (против PD-8/non-goals H7.5),
  clock()-инъекция (против AST-правил), intrabar исполнение стопов
  (в H7.5 нет стоп-домена), ExitDecision-таксономия Stage 1.1
  (против закрытой таксономии H.6 Q-6).
- **Можно использовать без изменений**: весь стек H.2–H.7.5 +
  execution_audit_glue как общий контур решений/риска/позиции/аудита.
- **Требует отдельного решения владельца**: модель заполнения для истории
  (H7.5 как v1 vs отдельная модель Stage-1.1-стиля), реализация
  production-исполнителей блоков реальной стратегии, формат/источник
  файлов исторических данных, verbose-трассировка, поведение при
  остановке/возобновлении прогона (см. §11).

---

## 4. ЦЕЛЕВАЯ АРХИТЕКТУРА ИСТОРИЧЕСКОГО ДВИЖКА

### 4.1. Принцип

[ПРЕДЛОЖЕНИЕ] Исторический движок — тонкий владельческий слой НАД
существующим стеком, а не второй движок. Стратегические формулы, риск,
позиции и аудит переиспользуются без изменений; новыми являются только:
источник подготовленных исторических данных, драйвер окон, часы-обёртка
(тривиальная), сборщик результатов. Никакого второго набора стратегических
правил не создаётся.

### 4.2. Схема (архитектурная)

```
              ┌─────────────────────────────── НОВОЕ (владельческий слой) ──────────────────────────────┐
              │                                                                                          │
 данные(файлы)│  A. HistoricalDataSource                                                                 │
 ────────────►│  • читает подготовленные файлы (CSV/JSON), НЕ брокер, НЕ сеть                            │
              │  • строгая валидация формата/порядка/полноты (fail-closed)                               │
              │  • отдаёт записи {"event_time","bar"}; не смотрит в будущие бары (окно [0..i])           │
              │                                                                                          │
              │  B. HistoricalEventDriver                                                                │
              │  • 1 InMemoryBarSource на (instrument, run, epoch) с ПОЛНЫМ набором баров                │
              │    (или make_event-порции с непрерывной нумерацией)                                      │
              │  • нарезка events() на окна; батчи без пустых; RESET-протокол по требованию              │
              │                                                                                          │
              │  C. SimulationClock (тонкая обёртка)                                                     │
              │  • текущее время = event_time последнего доставленного события (из данных)               │
              │  • datetime.now() для торговых решений отсутствует по построению                         │
              │                                                                                          │
              │  F. ResultsCollector                                                                     │
              │  • читает ПУБЛИЧНЫЕ API журналов и ledger (digest/all_records/audit_summary)             │
              │  • компактные артефакты: итоги + trade journal; подробная трассировка — opt-in           │
              └──────────────────────────────────────────────────────────────────────────────────────────┘
                                                │RuntimeEvent(батч)                  ▲ публичные read-API
                                                ▼                                    │
   ┌────────────────────────── СУЩЕСТВУЮЩИЙ СТЕК (без изменений) ──────────────────────────────────────┐
   │ H.5 runtime_orchestration: SequentialEventLoop ── EventDispatcher ──► RuntimeInstance (H.3)       │
   │      ▲ RunSpec/ExecutionRunRegistry ◄── RuntimeAssembler ◄── H.2 (definitions/profiles/passports/ │
   │      │                                                        selection/block_registry/validators)│
   │      │ RuntimeLifecycleController (activate/reinitialize — владелец)                              │
   │ H.6 decision_engine: DecisionInputAdapter.align → decide (BAR_ONLY) ── DecisionJournal            │
   │ H.7.0 decision_stream: Reader.consume → DC-1/DC-2/DC-3/DC-4 ── ReaderJournal                      │
   │ H.7.1 signal_interpretation: interpret(DC-1) → SignalRecord ── SignalJournal                      │
   │ H.7.2 risk_gate: check(SignalRecord, RiskContext) → RiskVerdict ── RiskJournal                    │
   │ H.7.5 virtual_execution: process_allowed_decision → VirtualOrder; fill_outstanding_orders →      │
   │      NextBarOpenPriceProvider (BarEvidence) → VirtualFill; ExecutionJournal                       │
   │ H.7.3 virtual_position: advance/apply(signal,verdict,ExecutionPrice) → PositionJournal            │
   │ execution_audit_glue: ExecutionJournal → AuditLedger.observe_many/reconcile (ap_v2_execution)     │
   │ H.7.4 audit_ledger: AuditRecord chain (RunIdentity, P-ID) ── AuditJournal                         │
   └───────────────────────────────────────────────────────────────────────────────────────────────────┘
```

### 4.3. Ответственности компонентов

**A. HistoricalDataSource** [ПРЕДЛОЖЕНИЕ]
- принимает уже подготовленные исторические данные (файлы владельца);
  не подключается к брокеру; не изменяет исходные данные;
- проверяет формат (ровно `{"event_time","bar"}`), строго возрастающее
  время, полноту набора; невалидное — отказ (fail-closed, бар не чинится);
- не заглядывает в будущие бары: выдаёт только срез до текущего окна;
- НЕ дублирует `validate_bar_payload` своей логикой — бары передаются
  `InMemoryBarSource.load_bars`, который валидирует принятыми функциями H.3
  (повторное использование проверки, ТЗ §3 правило 2).

**B. HistoricalEventDriver** [ПРЕДЛОЖЕНИЕ]
- последовательно подаёт бары; один непрерывный поток на
  (instrument_id, execution_run_id, stream_epoch);
- несколько инструментов — через детерминированное слияние H.5
  (одинаковые данные → одинаковый порядок);
- детерминированные события: `InMemoryBarSource.events()` (или
  `make_event`-порции при порционной подаче с непрерывной нумерацией);
- НЕ использует системное время для торговых решений;
- управляет окнами (батчи без пустых), RESET-протоколом и реактивацией
  через `RuntimeLifecycleController`.

**C. SimulationClock** [ПРЕДЛОЖЕНИЕ]
- время исключительно из исторического набора: значение компонента —
  `event_time` последнего доставленного события; никаких `datetime.now()`
  для моделирования времени сделки; все временные переходы воспроизводимы;
- используется только для меток артефактов и диагностики; в identity-хеши
  не попадает (прецедент V-9=B: `processing_timestamp` вне хешей).

**D. Shared Decision / Risk Layer** [ФАКТ — уже существует]
- H.2→H.3→H.6→H.7.0→H.7.1→H.7.2 переиспользуются БЕЗ изменений и БЕЗ
  дублирования формул; параметры — только через `DefinitionStore`/
  `ProfileStore`/`validate_profile`; отсутствие данных → fail-closed
  (INDETERMINATE / BLOCKED / suspension, см. §2.3.1).

**E. HistoricalExecutionModel** [ПРЕДЛОЖЕНИЕ с вариантом по умолчанию]
- **Вариант 1 (рекомендуемый для v1)**: ратифицированный FILL-режим H7.5
  как и есть — NEXT_BAR_OPEN, окно ED-27, полные филлы, комиссии —
  `FeesPolicy` владельца (PER_TRANSITION_AMOUNT), slippage/spread —
  `{applied: False}` с явным provenance. Это детерминированная
  историческая модель заполнения «по открытию следующего бара» с явной
  фиксацией допущений; ноль изменений production-кода.
- **Вариант 2 (только по решению владельца)**: отдельная модель
  (Stage-1.1-стиль: intrabar SL/TP, slippage/спред/ликвидность, частичные
  филлы) — НОВЫЙ пакет (предлагается `historical_engine/`), не изменяющий
  ратифицированные H7.3/H7.5; цены подаются как `ExecutionPrice`
  (OWNER_EXPLICIT, LATER_EVENT) в `VPM.apply` с обязательной
  `validate_execution_price_causality`. Требует нового ratification-цикла
  (допущения A-1…A-13 Stage 1.1 — действующие ПРЕДЛОЖЕНИЯ, не принятые
  требования).
- Явные допущения v1 (документируются в RunSpec/артефактах):
  комиссия — фикс на переход (политика владельца); проскальзывание/спред
  отсутствуют (`applied: False`); ликвидность/объёмы не ограничивают
  (полный филл); лоты/тики — только precision-поля политики; сессии —
  границами SESSION_STARTED/ENDED из данных; гэп — заполнение по open
  следующего бара (естественно консервативно для входа); одновременное
  SL/TP касание — неприменимо в v1 (нет стоп-домена; выходы только
  EXIT-сигналами на закрытии бара).

**F. ResultsCollector** [ПРЕДЛОЖЕНИЕ]
- входы — ПУБЛИЧНЫЕ read-API: `DecisionJournal/SignalJournal/RiskJournal/
  PositionJournal/ExecutionJournal` (`all_records`, `digest`),
  `AuditLedger.audit_summary/audit_digest`, `VPM.position_view/
  portfolio_view/state_snapshot`, `ExecutionEngine.snapshot()`,
  `RunSpec.save_directory` (write-once);
- выходы: итоговые метрики (число сделок, win/loss, profit factor,
  max drawdown, equity curve по закрытиям позиций), журнал сделок с
  причинами входа/выхода (lineage decision→signal→verdict→order→fill→
  position→audit), комиссии/модельные издержки, полная идентичность
  прогона (RunSpec + config_hash + модель исполнения);
- компактный режим по умолчанию (см. §4.4).

### 4.4. Компактное хранение результатов

[ПРЕДЛОЖЕНИЕ] Урок прошлого прогона (~660 МБ текстового лога и очень
долгое выполнение) фиксируется как архитектурное ограничение:
- основной режим — компактные итоги: ОДИН JSON-итог + JSONL-журнал сделок
  (по записи на сделку/переход позиции) + дайджесты журналов слоёв;
- НИКАКОЙ записи «строки на каждое внутреннее действие» по умолчанию;
  структурные журналы слоёв остаются в памяти и не сериализуются целиком;
- подробная трассировка (по-событийная) — ТОЛЬКО явный opt-in флаг
  владельца, отдельным артефактом, с ожидаемым предупреждением о размере;
- подробная трассировка по-событийная, если включена, читается из
  append-only `instance.execution_trace()` и журналов слоёв (уже
  deep-frozen, dedup) — никакой новой текстовой печати не создаётся;
- дамп RunSpec — write-once каталог (прецедент `run_registry.save_directory`),
  `data_source_id` фиксирует набор данных в идентичности прогона;
- оценка памяти: append-only `execution_trace` экземпляра и журналы растут
  линейно по событиям — для длинных историй это главный лимит (см. §10, R-3).

---

## 5. ОБЯЗАТЕЛЬНЫЕ ИССЛЕДОВАТЕЛЬСКИЕ ИНВАРИАНТЫ

[ПРЕДЛОЖЕНИЕ — фиксация; каждый пункт уже подкреплён существующими
контрактами, ссылки в скобках]

1. **No look-ahead** — срез прошлого, детерминированное слияние без
   буферизации, свежесть F-1, причинность цены по якорям
   (§2.2.5, §2.3.3).
2. **Детерминированность повторного прогона** — побитовая идентичность
   событий, решений, вердиктов, позиций и аудита (§2.2.6; тесты K-07, N-23).
3. **Одинаковые конфигурация и данные → одинаковый результат** —
   детерминированные генераторы id + canonical JSON + чистые функции.
4. **Идентичность конфигурации и версии модели исполнения** — RunSpec
   (definition/profile/config/passport/catalog + `data_source_id`) +
   `decision_config_sha256` + `execution_config_sha256`
   (`virtual_execution/models.py`, ExecutionConfig входит в identity);
   [ПРЕДЛОЖЕНИЕ] в артефактах ResultsCollector дополнительно фиксировать
   `execution_config_sha256` как «версию модели заполнения».
5. **Стратегические параметры не меняются незаметно между прогонами** —
   `profile_hash`/`config_hash` в RunSpec и в каждом
   DecisionResult/SignalRecord/Verdict (сквозная сверка P-17/G-05).
6. **Нет неявных значений по умолчанию для торговых параметров** —
   Q-1 threshold fail-closed, bindings 1:1, пустой профиль запрещён,
   `default_params()` запрещает автоподстановку (§2.1.3-2.1.4, A12).
7. **Ошибка/недостаточность данных ≠ успешный результат** — fail-closed
   во всех слоях: `BarSourceError`, `InvalidEvent`, `OutOfOrderEvent`,
   `INDETERMINATE/RISK_STATE_UNAVAILABLE`, `GAP_DETECTED`,
   `DECISION_ERROR` не может выглядеть как вход (§2.2-2.3).
8. **Виртуальные позиции/исполнения не смешиваются с брокерскими заявками** —
   стек не имеет брокерского интерфейса вовсе; candidate изолирован
   (0 импортов; §2.1.7); исторический прогон по построению не создаёт
   заявок.
9. **Исторический прогон не вызывает live/sandbox API** — H.2–H.7.5
   без сети (AST-тесты); HistoricalDataSource читает только подготовленные
   файлы.
10. **Никакой автоматической оптимизации параметров** — контракты не
    содержат ни одного пути подбора параметров; profiles — только
    данные владельца; [ПРЕДЛОЖЕНИЕ] зафиксировать в HE-1..HE-7 как
    запрет на любые переборы в коде движка.

### 5.1. Поведение на краевых случаях

| Случай | Поведение (по существующим контрактам) |
|---|---|
| Пропущенные бары | Не достраиваются: поток валидируется как есть; разрыв `sequence_number` → `OutOfOrderEvent`/`GAP_DETECTED` (suspension до RESET); [ПРЕДЛОЖЕНИЕ] владелец решает формат календарных дыр ДО подачи (fail-closed: неполный день не «чинится») |
| Дубликаты | `DuplicateEvent` на экземпляре; дедуп по `signal_sha256`, `(layer, record_sha256)`, ED-4 — повтор сигнала не даёт второй позиции |
| Неупорядоченные данные | `load_bars` требует строгого возрастания времени внутри источника; внутрипотоковый порядок фиксируется `(sequence_number, event_id)` и не переставляется по времени |
| Неполный OHLC | `InvalidEvent`/`BarSourceError` (OHLC-геометрия, NaN/Inf/неположительные цены) — fail-closed |
| Несколько инструментов с одинаковым временем | Легально: слияние по M(h) — детерминированный порядок `(event_time, instrument_id, execution_run_id, stream_epoch, sequence_number, event_id)`; равенство времени внутри ОДНОГО источника запрещено |
| Одновременное касание SL и TP | v1 неприменимо: стоп/тейк-заявки отсутствуют (выходы только EXIT-сигналами на закрытии бара). [ПРЕДЛОЖЕНИЕ] при появлении стоп-домена — консервативное правило «неблагоприятный уровень первым» (Stage 1.1 T-8.3/6.3.3 — действующее предложение, требует ratification) |
| Гэп через уровень | v1: филл по `open` следующего бара (гэп учитывается ценой открытия естественно); no fallback |
| Отсутствие ликвидности | v1: полный филл, объём не ограничивает (явное допущение модели; верификация ликвидности — возможный вариант 2 по решению владельца) |
| Остановка и повторный запуск | Гарантированно воспроизводимый путь — полный повторный прогон с нуля (детерминизм). Частичное возобновление технически существует (H.3 snapshot-restore в подготовленный INITIALIZED-экземпляр + `recover()` каждого слоя из своего журнала + cross-layer consistency gates), но это отдельный механизм с J≠K-проверками; [ПРЕДЛОЖЕНИЕ] для HE-5/HE-6 использовать полный повторный прогон; resume — отдельное решение владельца |

---

## 6. ПЛАН РЕАЛИЗАЦИИ ПО ЭТАПАМ (ПРЕДЛОЖЕНИЕ)

Ни один этап не начинается в рамках HE-0. Каждый этап — отдельное ТЗ
владельца с собственным ratification-циклом, ограниченное НОВЫМИ файлами
(прецедент: каждый слой H добавлял пакеты, не изменяя принятые).

| Этап | Цель | Файлы/модули (новые) | Разрешённые изменения | Защищённые API | Тесты | Критерии приёмки | Зависимости |
|---|---|---|---|---|---|---|---|
| **HE-1** | Контракты HistoricalDataSource и SimulationClock | `historical_engine/data_source.py`, `historical_engine/clock.py`, `historical_engine/tests/` | только новые файлы пакета `historical_engine/` | ничего не менять; использование публичных `validate_bar_payload/parse_event_time` (H.3), `require_iso_utc` (H.2 validators) | валидация формата/порядка/полноты; строгое возрастание; отказ пустых/битых наборов; no-look-ahead (окно среза); AST-тесты (без сети/времени/IO кроме явного чтения файлов источника) | одинаковый файл → побитово одинаковый список баров; битый бар → отказ с точной локализацией; часы не знают wall-clock | — |
| **HE-2** | HistoricalEventDriver и интеграция с существующим runtime | `historical_engine/driver.py` (+ wiring-фабрика по precedent `H75Stack`) | только новые файлы | `InMemoryBarSource`, `deterministic_stream_merge`, `SequentialEventLoop`, `RuntimeAssembler`, `RuntimeLifecycleController`, `RuntimeManager` — только вызовы | непрерывность sequence между окнами; одинаковый порядок слияния при перестановке подачи; реактивация после RESET; отказ пустого батча | два прогона одинаковых данных → побитово одинаковые трассы экземпляров (`state_sha256`, trace digest) | HE-1 |
| **HE-3** | HistoricalExecutionModel на виртуальных контрактах | вариант 1: только wiring (H7.5 как есть) + документ допущений; вариант 2: `historical_engine/fill_model.py` (только по решению владельца) | вариант 1: ничего; вариант 2: только новый пакет | `ExecutionConfig`, `ExecutionEngine`, `VPM.apply/advance`, `validate_execution_price_causality` — без изменений | causality-тесты цен; окно ED-27; отказ при отсутствии квалифицированного бара; комиссия = политика владельца | каждая сделка имеет валидный ExecutionPrice с пройденной причинностью; ни одного `applied: True` в slippage-provenance без решения владельца | HE-2 |
| **HE-4** | ResultsCollector и компактные артефакты | `historical_engine/results.py` | только новые файлы | публичные read-API журналов/ledger; `RunSpec.save_directory` | метрики воспроизводимы из journals; компактный артефакт < заданного лимита; opt-in verbose | повторный прогон даёт байт-идентичные артефакты; метрики совпадают с независимым пересчётом из журнала сделок | HE-3 |
| **HE-5** | Первый end-to-end прогон на ограниченном наборе данных | конфиг запуска владельца; датасет-фикстуры владельца | только новые файлы | весь стек — вызовы | e2e на тестовых исполнителях блоков (3 доступных) или на исполнителях, добавленных владельцем к этому моменту | полный прогон завершается; артефакты полны; ни одного обращения к сети/брокеру; journals digest зафиксированы | HE-1..HE-4 |
| **HE-6** | Проверка воспроизводимости и сравнение прогонов | `historical_engine/compare.py` | только новые файлы | публичные digest/identity API | двойной прогон → побитовая идентичность; смена одного параметра → предсказуемо другой config_hash и иные результаты | равенство RunSpec-хешей при одинаковой конфигурации; различие хешей при любом изменении параметров/данных | HE-5 |
| **HE-7** | Удобное переключение стратегии и профиля перед запуском | CLI/конфиг владельца (JSON), выбор явной тройки или ActiveSelection | только новые файлы | `RuntimeAssembler.assemble` (оба пути), `ActiveSelectionManager` | отказ при частичной явности; отказ при отсутствии выбора; защита глубины записи выбора | запуск одной командой с (strategy_id, profile_id, profile_version) или по выбору; неверное имя → fail-closed отказ | HE-6 |

---

## 7. ОБЯЗАТЕЛЬНЫЕ ВЫВОДЫ

**1. Можно ли использовать существующий runtime как основу исторического движка?**
ДА. [ФАКТ] Полная цепочка от баров до аудита существует и координируется
`ExecutionCompositionRoot` (`virtual_execution/composition.py:269,372`);
исторический режим поддержан по построению: `RuntimeEventType` создан для
«исторического — BAR_CLOSED» (`strategy_runtime/events.py:27-33`),
`InMemoryBarSource` — детерминированный источник из явно переданных баров
без часов/сети, вся цепочка pure/deterministic с AST-запретами времени/
сети/IO и тестами побитового replay. Историческому движку нужно только
новое владельческое окружение (источник данных, окна, результаты).

**2. Какие именно компоненты повторно используются без изменений?**
[ФАКТ] Весь стек: H.2 (definition/profile/passport/selection/registry/
validators/bridge), H.3 (`RuntimeEvent`, `RuntimeInstance`, `RuntimeManager`,
lifecycle-таблица, snapshot-механика), H.5 (все 8 модулей
`runtime_orchestration`), H.6 (`DecisionEngine` + adapter + journals),
H.7.0 (`DecisionStreamReader`, DC-1..DC-4), H.7.1 (`SignalInterpreter`,
DC-5), H.7.2 (`RiskGate`, DC-6), H.7.3 (`VirtualPositionManager`, политики,
`ExecutionPrice`), H.7.4 (`AuditLedger`, `RunIdentity`), H.7.5
(`ExecutionEngine`, `ExecutionCompositionRoot`, `NextBarOpenPriceProvider`),
`execution_audit_glue` (`ExecutionAuditCoordinator`), а также `candidate/
strategy_api.py` через hash-pinned мост (источник Stage-A контракта
параметров/config_hash).

**3. Какие адаптеры необходимо добавить?**
[ПРЕДЛОЖЕНИЕ] Ровно четыре новых владельческих компонента (§4): A.
HistoricalDataSource (файлы → валидированные бары); B. HistoricalEventDriver
(окна, непрерывность sequence, RESET-протокол, реактивация);
C. SimulationClock (тонкая обёртка event_time; по существу — дисциплина,
а не вычисление); F. ResultsCollector (компактные артефакты из публичных
read-API). Плюс glue-фабрика сборки (precedent `H75Stack`):
RiskContext-фабрика уже имеет прецедент (`composition.py:833-852`),
`stream_merge`/`instance_reactivator`/`instance_resolver` — явные
инъекции composition root.

**4. Где проходит граница между общей логикой решений и отдельной
исторической моделью исполнения?**
[ФАКТ+ПРЕДЛОЖЕНИЕ] Граница проходит по цене/заполнению: всё до
`RiskVerdict` — общее; контрактная граница исполнения — `VPM.apply(signal,
verdict, ExecutionPrice)` + `validate_execution_price_causality`.
Ратифицированная модель v1 (NEXT_BAR_OPEN, окно ED-27) уже является
детерминированной исторической моделью заполнения; всё, что богаче
(intrabar/slippage/частичные филлы), — отдельная модель в новом пакете по
решению владельца, без изменения ратифицированных пакетов (§2.3.8, §4.3.E).

**5. Какие части старого candidate/ допустимо использовать?**
[ФАКТ] Только два канала: (а) `candidate/strategy_api.py` как hash-pinned
Stage-A контракт (валидация параметров + `compute_config_hash`) — уже
используется H.2 через `compat/stage_a_bridge.py` (шаг валидации профиля,
`parameter_profiles/validate.py:106-125`); (б) `legacy_samsung_v4` —
исключительно как regression/golden-эталон (`regression_only=True`,
`origin="regression_harness"`), торговую логику в исторический движок он
не передаёт. Требовать от candidate исполнения/данных в рантайме движка
нельзя: сandbox-бот с API-данными, не исторический слой.

**6. Как будет выглядеть один полный исторический прогон?**
[ПРЕДЛОЖЕНИЕ, опирается на верифицированные API] (1) Владелец готовит
файлы данных; HistoricalDataSource валидирует и загружает бары по
инструментам. (2) Сборка артефактов H.2 (stores/passport/selection) и
`RuntimeAssembler.assemble` с детерминированными id (`SequentialIdGenerator`,
`SequentialRunIds`) → `initialize()` → `RuntimeLifecycleController.activate()`.
(3) На каждый инструмент — `InMemoryBarSource(instrument_id,
execution_run_id, stream_epoch=1)` + `load_bars(...)`; события сливаются
`deterministic_stream_merge`. (4) Окна батчей подаются в
`ExecutionCompositionRoot.run(batch, mode)` (или в ручную цепочку
loop→align→decide→reader→interpret→advance→risk→order/fill) — компонент
выполняет фазы окна заполнения, advance, risk, ордера/филлы, apply.
(5) RESET — по `RESET_REQUESTED`-событию/владельческому решению через
протокол composition root. (6) ResultsCollector читает journals/ledger
через публичные API и пишет компактные артефакты + write-once RunSpec-дамп
с `data_source_id`. (7) Повторный прогон на тех же данных/конфиге даёт
байт-идентичные дайджесты.

**7. Как пользователь выбирает стратегию и профиль перед прогоном?**
[ФАКТ] Два поддержанных контрактом пути: (а) явная тройка
`(strategy_id, profile_id, profile_version)` в `RuntimeAssembler.assemble`
(частичная явность запрещена); (б) пред-активация выбора
`ActiveSelectionManager.activate(...)` (GLOBAL или INSTRUMENT-scope) с
последующим `current_for_instrument` в assemble — с защитой глубины
(profile_hash/config_hash записи против свежей валидации). Идентичность
выбора фиксируется в RunSpec/RunIdentity артефактов прогона.

**8. Как исключить повторное создание огромных логов?**
[ПРЕДЛОЖЕНИЕ, опирается на факты] (а) по умолчанию — компактные артефакты
(итоговый JSON + JSONL сделок + digests), никакой по-событийной печати;
(б) подробная трассировка — только opt-in отдельным артефактом;
(в) журналы слоёв структурны, deep-frozen, с дедупликацией и усечением
диагностики (прецеденты `_short` 400 симв. в reader.py:257-259) и не
сериализуются целиком; (г) дамп RunSpec — write-once; (д) лимит памяти —
см. риск R-3 (append-only трассы), требующий явного окна/стратегии
владельца, не «молчаливого» роста.

**9. Какие технические риски могут помешать первому end-to-end прогону?**
См. §10 (R-1..R-9). Главные: отсутствие production-исполнителей блоков
(реальная стратегия не вычислима — только тестовые блоки), непрерывность
sequence при порционной подаче, рост памяти append-only трасс,
корректная сборка `ExecutionPrice` провайдером, fail-closed suspension-
каскад при любом разрыве данных.

**10. Какой следующий этап можно реализовать с минимальным риском для
принятых контрактов?**
[ПРЕДЛОЖЕНИЕ] **HE-1** — контракты `HistoricalDataSource` и
`SimulationClock`: чисто новый пакет, ноль касаний защищённых API,
естественные тесты (валидация/детерминизм/отказы), минимальная
поверхность интеграции. HE-2 уже опирается на готовый composition root,
но требует решения по окнам/памяти, поэтому второй по очереди.

---

## 8. МАТРИЦА ПОВТОРНОГО ИСПОЛЬЗОВАНИЯ КОМПОНЕНТОВ

| Компонент (пакет) | Роль в историческом движке | Повторное использование | Примечание |
|---|---|---|---|
| `strategy_definitions` (H.2) | формулировка стратегии/блоков/логики | **без изменений** | definition_sha256 в RunSpec |
| `parameter_profiles` (H.2) | параметры | **без изменений** | profile_hash/config_hash; fail-closed 1:1 |
| `strategy_passports` (H.2) | паспорт стратегии | **без изменений** | verify_passport при сборке |
| `active_selection` (H.2) | выбор стратегии/профиля | **без изменений** | INSTRUMENT→GLOBAL приоритет |
| `block_registry` (H.2) | спецификации блоков | **без изменений** | catalog_sha256; блоки SPECIFIED — не исполнимы |
| `validators` (H.2) | canonical/ids/immutability/persistence | **без изменений** | |
| `compat/stage_a_bridge` | config_hash через Stage A | **без изменений** | SHA-256-якорь на candidate/strategy_api.py |
| `strategy_runtime` (H.3) | исполнение экземпляра стратегии | **без изменений** | events/instance/manager/state/blocks |
| `runtime_test_blocks` (H.3) | 3 тестовых исполнителя | **как есть** (e2e-фикстуры) | производственных исполнителей нет |
| `runtime_orchestration` (H.5) | сборка/порядок/доставка | **без изменений** | bar_source/event_loop/dispatcher/assembler/run_registry/instrument_directory/lifecycle_controller |
| `decision_engine` (H.6) | решения | **без изменений** | BAR_ONLY cadence по умолчанию |
| `decision_stream` (H.7.0) | доставка решений | **без изменений** | DC-1..DC-4; INLINE и replay |
| `signal_interpretation` (H.7.1) | сигнал | **без изменений** | закрытая таблица 4 исходов |
| `risk_gate` (H.7.2.5) | риск-проверка | **без изменений** | 6 групп; контекст — фабрика владельца |
| `virtual_position` (H.7.3.1) | позиции/учёт | **без изменений** | advance-first; ExecutionPrice OWNER_EXPLICIT |
| `audit_ledger` (H.7.4) | цепочка аудита | **без изменений** | RunIdentity; политика ap_v2_execution |
| `virtual_execution` (H.7.5) | модель заполнения v1 | **без изменений** | NEXT_BAR_OPEN; окно ED-27; composition root |
| `execution_audit_glue` | аудит-доставка | **без изменений** | deliver() после прогона/по периодам |
| `durable_persistence` (R2–R8) | вне скоупа HE-0 | не используется | защищённая линия Windows/NTFS |
| `candidate/` (legacy) | Stage-A контракт параметров (мост), regression-эталон | **только мост по хешу** | в рантайм движка не входит |
| HistoricalDataSource | источник данных | **НОВЫЙ** (HE-1) | |
| HistoricalEventDriver | окна/порядок/RESET | **НОВЫЙ** (HE-2) | |
| SimulationClock | время из данных | **НОВЫЙ** (HE-1) | тонкая обёртка |
| ResultsCollector | артефакты/метрики | **НОВЫЙ** (HE-4) | компактный режим по умолчанию |
| Исполнители блоков реальной стратегии | вычисление индикаторов | **ОТСУТСТВУЮТ** — решение владельца | см. §9 |

## 8.1. Список отсутствующих компонентов

[ФАКТ — отсутствует в baseline; ПРЕДЛОЖЕНИЕ — как закрыть]
1. **Production-исполнители блоков** — нет ни одного исполнителя каталога
   31 блока (все SPECIFIED ONLY); реальные индикаторы (ema, adx, macd, rsi,
   bollinger, relative_volume, initial_stop, risk_per_trade…) не
   вычислимы. Закрытие: отдельное ТЗ владельца (регистрация `BlockExecutor`
   через `ExecutiveBlockRegistry.register` с fixture/implementation_ref и
   promote статусов в реестре). Это НОВЫЙ код, не изменение принятого.
2. **HistoricalDataSource** — нет никакого загрузчика исторических файлов.
3. **HistoricalEventDriver / окна** — batching-стратегии нет (цикл принимает
   батч, не управляет окнами).
4. **ResultsCollector/метрики** — метрик (equity, drawdown, PF) нет нигде;
   есть только журналы/цепочка аудита.
5. **SimulationClock-обёртка** — тривиальна, отсутствует как компонент.
6. **Опциональная verbose-экспорт-механика** — трассы есть, экспорта нет.
7. **Формат данных/календарь** — не определён владельцем (какие файлы,
   какие интервалы, календарные дыры).
8. [Опционально, по решению владельца] отдельная модель заполнения
   Stage-1.1-стиля (intrabar SL/TP, slippage) — сейчас отсутствует и
   конфликтует с ратифицированным ED-5/PD-8 без нового ratification.

---

## 9. РИСКИ ПЕРВОГО END-TO-END ПРОГОНА И КРИТЕРИИ ПРИЁМКИ

| ID | Риск | Обоснование (факт) | Митигация |
|---|---|---|---|
| R-1 | Нет production-исполнителей блоков → «реальный» сигнал не вычислим | 31 блок SPECIFIED; `UnsupportedBlock` на исполнение (`blocks.py:158-163`); зарегистрированы только 3 тестовых исполнителя | HE-5 выполняется на тестовых блоках/фикстурных definitions; реальные блоки — отдельное ТЗ (§8.1.1) |
| R-2 | Непрерывность sequence при порционной подаче | `InMemoryBarSource` всегда нумерует с 1; экземпляр требует `last+1` (`instance.py:453-461`) | один источник на полный набор + нарезка кортежа событий, либо `make_event`-порции с непрерывной нумерацией (без изменений кода) |
| R-3 | Рост памяти append-only трасс/журналов на длинной истории | trace/journals append-only, не очищаются RESET | окна в HE-2; для очень длинных историй — решение владельца (полный прогон за сегменты с независимыми RunSpec, или отказ от удержания трасс после снятия digest — только новыми средствами, не правкой H.3) |
| R-4 | Сложность корректной сборки ExecutionPrice | OWNER_EXPLICIT + causality_token + provider_versions + anchors (`pricing.py:95-208,360-448`) | переиспользовать `NextBarOpenPriceProvider` (готовый провайдер, `pricing.py:259-332`) вместо самодельного |
| R-5 | Fail-closed suspension-каскад на любом разрыве | GAP_DETECTED (P-24), DecisionStateError suspension, delivery halts | драйвер подаёт только валидированные полные окна; RESET-протокол и реактивация — через composition root (готовы) |
| R-6 | Неоднозначность «какой бар следующий» при нескольких инструментах | слияние по M(h) может чередовать инструменты в пределах одной метки времени | это ратифицированная детерминированная семантика; межинструментальные задержки фиксируются как допущение модели в артефактах |
| R-7 | Комиссии/издержки не должны появиться «из воздуха» | VPM не округляет и не вычисляет издержки сам; fees — политика владельца | FeesPolicy владельца явно в политике + provenance в артефактах |
| R-8 | Незамеченная подмена данных между прогонами | RunSpec фиксирует только `data_source_id` строкой | [ПРЕДЛОЖЕНИЕ] ResultsCollector дополнительно записывает SHA-256 файлов данных (новое поле артефакта, не RunSpec) |
| R-9 | Случайный wall-clock в артефактах метаданных | `created_at_utc` RunSpec — метаданные вне хеша; journals — `processing_timestamp` вне identity | держать вне identity-сравнений; сравнивать только identity-хеши/digests |

**Критерии приёмки первого e2e (HE-5, ПРЕДЛОЖЕНИЕ):**
прогон завершается без halt; все события батчей дают ровно один исход;
в каждой сделке lineage decision_sha256→…→audit_sha256 полон и валиден;
дайджесты всех шести журналов + audit digest зафиксированы; повторный
прогон байт-идентичен по всем identity-хешам; в артефактах нет
wall-clock-зависимых полей вне `created_at_utc`/`processing_timestamp`;
ни одного сетевого/брокерского вызова (AST/импорт-контроль сохраняется).

---

## 10. ЯВНЫЕ ОГРАНИЧЕНИЯ И НЕРЕШЁННЫЕ ВОПРОСЫ

**Ограничения настоящего аудита:**
1. Тесты не запускались (read-only): утверждения о тестах — по содержимому
   тестовых файлов, не по прогону.
2. Аудит ограничен baseline-HEAD; любые изменения после `d2d0e136` требуют
   перепроверки.
3. `verification/` и `durable_persistence/` (линия R2–R8, Windows/NTFS)
   не входили в задачи HE-0 и не анализировались глубже перечня каталогов.
4. Производительность (время прогона на реальных объёмах) не измерялась —
   оценки памяти/времени в §9 являются качественными.
5. Проверка «всех» тестов выполнена по перечню файлов и ключевым тестам;
   построчный аудит каждого теста не проводился.

**Нерешённые вопросы (требуют решения владельца; HE-0 их не решает):**
1. **Модель заполнения истории**: вариант 1 (ратифицированный H7.5
   NEXT_BAR_OPEN как v1 — рекомендуется) или вариант 2 (отдельная модель
   Stage-1.1-стиля с intrabar SL/TP/slippage — требует нового
   ratification-цикла и конфликтует с ED-5/PD-8 в текущей редакции).
2. **Реализация production-исполнителей блоков** и для какой стратегии
   (переформулировка legacy-стратегии в блоки каталога или новая
   block-стратегия).
3. **Формат и источник исторических данных** (файлы, интервалы, календарь,
   правила календарных дыр), а также фиксирование SHA-256 данных в
   артефактах.
4. **Память/окна** для длинных историй (полный прогон vs сегменты;
   политика удержания трасс).
5. **Возможность остановки/возобновления** прогона (рекомендация HE-0:
   полный повторный прогон; resume — отдельный механизм).
6. **Verbose-трассировка**: нужен ли opt-in по-событийный экспорт и в
   каком формате.
7. **Одновременное SL/TP/гэп-правила** — актуальны только при выборе
   варианта 2 модели заполнения.

---

## 11. ПРОВЕРКА ПОСТАВКИ (HE-0)

[ФАКТ — заполняется фактическими результатами проверки]
- `git status` до анализа: чистое дерево (0 записей) на HEAD
  `d2d0e1360fbb66b9a694876810d123989925ae78`.
- `git status` после анализа: ровно ОДИН новый untracked-файл —
  `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/HE0_REPOSITORY_AUDIT_AND_ARCHITECTURE.md`;
  изменённых файлов нет.
- Production-код R2–R8 не изменён; существующие тесты не изменены;
  существующие документы не изменены.
- pytest не запускался; commit/push/PR/merge не выполнялись.
- Поставка: ZIP, содержащий только настоящий файл, без родительской
  папки-обёртки (распаковывается непосредственно в корень репозитория),
  без `__pycache__`/`.pyc`/временных файлов.

---

## 12. ЗАКЛЮЧЕНИЕ

HE-0 завершён: архитектура исторического движка подготовлена на проверяемых
фактах текущего репозитория. Ключевой результат: существующий стек
H.2–H.7.5 (identity → runtime → решения → сигналы → риск → позиции →
исполнение → аудит) полностью пригоден как общий контур исторического
движка БЕЗ изменения принятых контрактов; недостающие компоненты —
источник данных, драйвер окон, часы-обёртка, сборщик результатов и (для
реальной стратегии) production-исполнители блоков. Владелец получает
основание для решения о запуске HE-1.
