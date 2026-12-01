# SAMSUNG V4 — STAGE H.6.0 / H.6.0.1
# H6_SOURCE_CONTRACT_MAP — КАРТА «КОНТРАКТ → ИСТОЧНИК В ПРИНЯТОМ КОДЕ»

**Дата:** 2026-12-01 (редакция H.6.0.1).
**База:** репозиторий `cristal-hub/Samsung-V4-CORE`, ветка `main`,
HEAD `a86a1142c459a95a60146fdc0bb489aa7dec2dd9` (рабочее дерево чистое,
`git status --porcelain` — 0 строк).
**H.6.0.1:** коррекция — ТОЛЬКО документы; исходный код не менялся.
Проверено `git diff a86a1142…c32aadbe`: изменены ровно 7 документов
H.6 в целевой папке, код идентичен; все ссылки файл:строки и SHA-256
якоря (раздел 7) действительны и на HEAD `c32aadbe…` (раздел 9
`H6_PROTECTED_BASELINE_REPORT.md`).
**Назначение документа:** зафиксировать, какие публичные API принятых
этапов Stage A / H.2 / H.3 / H.5 подтверждены НЕПОСРЕДСТВЕННО чтением
кода и будут использованы (или учтены) проектом H.6 Decision Engine.
Ссылки вида `файл:строки` проверены на указанном HEAD.

**Правило маркировки:**
* **[ФАКТ]** — свойство подтверждено кодом (цитируемый файл/строки);
* **[ПРИНЯТО]** — уже принятое решение H.2/H.3/H.5, зафиксированное в
  коде/документации принятых этапов;
* **[ПРЕДЛОЖЕНИЕ]** — новое предложение H.6, требует утверждения;
* **[ОТКРЫТ]** — открытый вопрос/пробел (см. H6_GAP_AND_RISK_REGISTER.md).

---

## 1. Stage A (candidate/) — API мост параметров

| Контракт | Источник | Статус |
|---|---|---|
| `ParamType`: `int`, `float`, `string`, `bool` (float — `int \| float`, NaN/Infinity запрещены) | `candidate/strategy_api.py:606-613` | [ФАКТ] |
| `ParamSpec` (name, param_type, description, required, default, minimum, maximum, exclusive_maximum) | `candidate/strategy_api.py:615+` (см. мост `compat/stage_a_bridge.py:276-299`) | [ФАКТ] |
| `validate_params_against_specs` / `normalize_params_by_specs` / `compute_config_hash` — ЕДИНСТВЕННАЯ система валидации/нормализации значений | `candidate/strategy_api.py` (делегирование из `compat/stage_a_bridge.py:351-384`) | [ФАКТ] |
| Запрет второй системы описания параметров (второе ТЗ H.2 §5) | `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/parameter_profiles/validate.py:5-8` | [ПРИНЯТО] |
| `ActivationMode.REGRESSION_ONLY` (умолчание, запрещающее торговлю) | `candidate/strategy_api.py:596-604` | [ФАКТ] |

H.6 НЕ создаёт второй механизм валидации профилей (задание §6.7): все
значения параметров H.6 получает из `ValidatedProfile.normalized_params`
— результата принятого `validate_profile`.

## 2. H.2 (`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/`)

### 2.1 Definition (`strategy_definitions/model.py`)

| Контракт | Источник | Статус |
|---|---|---|
| `DefinitionDocument` (frozen): schema_version, strategy_id, strategy_version, family, name, description, blocks, parameters, entry_logic, exit_logic, constraints, data_requirements, display_metadata | `strategy_definitions/model.py:159-179` | [ФАКТ] |
| `DOCUMENT_KEYS` — закрытый набор ключей; неизвестные ключи — `DefinitionError` | `model.py:93-102`; `from_mapping` `model.py:196+` | [ФАКТ] |
| `BlockInstance` (frozen): instance_id, block_id, block_version, role | `model.py:144-157` | [ФАКТ] |
| `BlockRole`: ENTRY_FILTER, ENTRY_CONFIRMATION, EXIT_RULE, RISK_DECLARATION | `model.py:110-118` | [ФАКТ] |
| `ConditionOperator`: IS_TRUE, IS_FALSE, EQ, NE, GT, GE, LT, LE, CROSSES_ABOVE, CROSSES_BELOW (закрытый словарь; добавление оператора = изменение схемы) | `model.py:120-130`, комментарий `model.py:117-119`; `STRATEGY_DEFINITION_SCHEMA.md:88-89` | [ФАКТ] |
| Операторы EQ/NE/GT/GE/LT/LE/CROSSES_ABOVE/CROSSES_BELOW ОБЯЗАТЕЛЬНО требуют `operand_param`; IS_TRUE/IS_FALSE — запрещено иметь `operand_param` | `_OPERATORS_REQUIRING_OPERAND` `model.py:132-138`; проверка `_validate_condition` `model.py:563-583` | [ФАКТ] |
| `operand_param` — имя объявленного параметра (литеральные значения в definition запрещены; значения — ТОЛЬКО в профилях) | `model.py:567-572`; `STRATEGY_DEFINITION_SCHEMA.md:90-92` | [ПРИНЯТО] |
| Условия входа ссылаются ТОЛЬКО на экземпляры ролей entry_filter/entry_confirmation | `_LOGIC_SUBJECT_ROLES` `model.py:140-142`; проверка `model.py:555-561` | [ФАКТ] |
| Условие: ровно `{condition_id, instance_id, operator, operand_param?}` — **поля выбора конкретного output блока в схеме НЕТ** | `CONDITION_KEYS` `model.py:106-109`; `_validate_condition` `model.py:537-594` | [ФАКТ] — основа пробела G-1 |
| **Уникальность condition_id схемой НЕ проверяется** (проверено H.6.0.1): уникальны только instance_id блоков (`model.py:308-325`), group_id scoring-групп (`model.py:670-685`) и rule_id exit-правил (`model.py:733-748`); для condition_id аналогичного реестра нет | `model.py` (отсутствие проверки — установлено чтением `_validate_condition`/`_validate_logic_node`/`_validate_entry_logic`) | [ФАКТ] — основа ключа состояния P-13.0: идентичность CROSSES-состояния строится по ПОЛНОМУ кортежу `(condition_id, instance_id, output_name, operator, operand_param)`, не по condition_id в одиночку |
| `entry_logic` — ровно `{mandatory?, scoring_groups?, veto?}`; пустой объект запрещён | `ENTRY_LOGIC_KEYS` `model.py:103`; `_validate_entry_logic` `model.py:635-718` (ошибка пустоты: `model.py:714-718`) | [ФАКТ] |
| `mandatory` — список 1..32 узлов; узел = условие ИЛИ группа AND/OR (группа: `group_id`, `type` in {and,or}, >=2 детей, ширина <=16, глубина <=4) | `_validate_entry_logic:643-656`; `_validate_logic_node` `model.py:596-634`; константы `model.py:88-91` | [ФАКТ] |
| `veto` — список 1..32 узлов той же структуры | `model.py:657-668` | [ФАКТ] |
| `scoring_groups` — список 1..8 групп; группа = ровно `{group_id, conditions, weight_param}`; `conditions` — ПЛОСКИЙ список 1..16 условий (вложенные группы запрещены); **порога в схеме НЕТ** | `SCORING_GROUP_KEYS` `model.py:107-108`; `model.py:669-711` | [ФАКТ] — основа пробелов G-2/G-3 |
| `weight_param` — ТОЛЬКО параметр УРОВНЯ definition (без точки), тип float, `minimum >= 0` (веса отрицательными не бывают) | `strategy_definitions/validate.py:13-18` (решение имён); проверка `validate.py:147-168` | [ПРИНЯТО] |
| `operand_param` ссылается на параметр уровня definition ЛИБО параметр ТОГО ЖЕ экземпляра (`<instance_id>.<param>`); межэкземплярные ссылки отклоняются H.2 («межэкземплярные сравнения — задача Decision Engine») | `validate.py:117-136` | [ПРИНЯТО] |
| `exit_logic` — ровно `{rules}`; правило = `{rule_id, instance_id, priority}`; priority int 0..1000; **в правиле НЕТ оператора/условия — только ссылка на экземпляр** | `EXIT_LOGIC_KEYS` `model.py:104`; `RULE_KEYS` `model.py:105`; `_validate_exit_logic` `model.py:720-779` | [ФАКТ] — основа пробела G-4 |
| Правила выхода: уникальные rule_id; один экземпляр = ровно одно правило; роль экземпляра обязана быть EXIT_RULE, семейство блока — `position_management_exit` | `model.py:730-762`; `validate.py:170-181` | [ФАКТ] |
| `constraints`: long_only, requires_calendar; `data_requirements`: min_history_candles | `model.py:781-812` | [ФАКТ] |
| `parameters` — список объявлений ParamSpec (ЗНАЧЕНИЙ НЕТ; значения только в профилях); <=64 объявлений | `_validate_parameters` `model.py:496-535` | [ФАКТ] |
| `definition_sha256()` — детерминированный hash материальной части | `model.py` (`definition_sha256`, см. также `STRATEGY_DEFINITION_SCHEMA.md:119`) | [ФАКТ] |
| `entry_exit_summary()` — структурная сводка (counts) | `model.py` (метод перед `from_mapping`) | [ФАКТ] |
| Глубокая иммутабельность (H.2.1/H.2.1.1): blocks нормализуются в tuple, вложенные dict заморожены | заголовок `model.py:1-85`; `validators/immutability.py` | [ПРИНЯТО] |

### 2.2 Параметры и профили (`parameter_profiles/`, `compat/`)

| Контракт | Источник | Статус |
|---|---|---|
| `ParameterProfile` (frozen): schema_version, profile_id, profile_version, strategy_id, strategy_version, param_spec_bindings, params, created_at_utc, notes | `parameter_profiles/model.py:59-75` | [ФАКТ] |
| `params` — ЗНАЧЕНИЯ параметров (только здесь, не в definition) | `model.py:61-66` | [ПРИНЯТО] |
| `param_spec_bindings`: kind ∈ {block_instance, definition}; kind=block_instance требует имени `<instance_id>.<param>` и совпадения `source.instance_id` с префиксом | `model.py:54-56, 189-208` | [ФАКТ] |
| `ValidatedProfile` (frozen): profile, profile_hash, config_hash, normalized_params | `parameter_profiles/validate.py:38-44` | [ФАКТ] |
| `validate_profile(profile, definition, registry) -> ValidatedProfile`: версия профиля обязана совпадать с версией definition; привязки 1:1 к params в обе стороны; значения — публичным API Stage A; нормализация и config_hash — Stage A | `validate.py:53-132` | [ФАКТ] |
| `profile_hash` не зависит от created_at_utc/notes (identity_payload) | `model.py:96-112`; `validate.py:47-50` | [ФАКТ] |
| Имя параметра стратегии: без точек (definition) или ровно `<instance_id>.<param>`; разбор — `split_strategy_param_name` | `validators/ids.py:17-19, 111-126` | [ФАКТ] |
| `normalized_params` — ключи union-имён: определение-уровень (без точки) и `<instance_id>.<param>` | `validate.py:121-124`; `strategy_definitions/validate.py:40-71` | [ФАКТ] |

### 2.3 Реестр блоков (`block_registry/`)

| Контракт | Источник | Статус |
|---|---|---|
| `BlockRegistration` (frozen): block_id, block_version, family, purpose, inputs, **outputs (Tuple[str, ...])**, param_specs, required_history_hint, stateful, state_requirements, engine_*, usage_constraints, status, fixture, implementation_ref | `block_registry/model.py:140-166` | [ФАКТ] |
| Блоки могут объявлять НЕСКОЛЬКО outputs (примеры каталога: `macd` → macd_line/signal_line/histogram; `adx_regime` → regime/confirmation_counter; `ma_slope` → slope_value/slope_sign; `bollinger` → 3; `stochastic` → 2) | `block_registry/data/block_catalog_initial_v1.json` (entries) | [ФАКТ] — основа пробела G-1 |
| `BlockStatus`: SPECIFIED → REGISTERED → IMPLEMENTED → TESTED → ENGINE_SUPPORTED; в H.2 все 31 блок каталога SPECIFIED ONLY | `model.py:71-85`; `strategy_runtime/blocks.py:5-9` | [ПРИНЯТО] |
| `BlockRegistry(allow_fixtures=False)` — умолчание запрещает fixture-каталоги; `get`/`require`/`entries`/`versions_of`/`catalog_versions`/`catalog_sha256` | `block_registry/registry.py:36-184` | [ФАКТ] |
| Fixture-каталог H.3 принимается ТОЛЬКО с `allow_fixtures=True`; рабочие и тестовые каталоги не смешиваются | `registry.py:46-53`; `runtime_test_blocks/technical.py:19-23` | [ПРИНЯТО] |

### 2.4 Паспорт (`strategy_passports/`)

| Контракт | Источник | Статус |
|---|---|---|
| `StrategyPassport` (frozen): payload; `passport_sha256`; `definition_sha256` | `strategy_passports/builder.py:63-95` | [ФАКТ] |
| `build_passport(document, registry)` — обязательный `validate_references`; payload содержит blocks (по instance_id), param_specs (union, sorted), required/optional_params, `activation_mode: "REGRESSION_ONLY"`, `entry_exit_summary`, `engine_support_status` (NOT_PROVEN без общих engines) | `builder.py:108-195` | [ФАКТ] |
| `verify_passport(passport, definition, registry)` — обязательная проверка перед использованием | `strategy_passports/verify.py` (используется H.5 assembler шаг 6) | [ФАКТ] |

### 2.5 Active Selection (`active_selection/`)

| Контракт | Источник | Статус |
|---|---|---|
| `SelectionRecord` (frozen): selection_id, selection_mode ("MANUAL"), strategy_id, strategy_version, profile_id, profile_version, scope, profile_hash, config_hash, activated_at_utc, activated_by | `active_selection/model.py:85-98` | [ФАКТ] |
| `current_for_instrument(figi, ticker)` — приоритет «INSTRUMENT точное → последнее GLOBAL» | `active_selection/manager.py` (используется H.5 assembler; приоритет реализован в `log.py:58-81`) | [ФАКТ] |

## 3. H.3 (`Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/`)

### 3.1 События (`strategy_runtime/events.py`)

| Контракт | Источник | Статус |
|---|---|---|
| `RuntimeEventType`: MARKET_DATA_UPDATE, BAR_CLOSED, SESSION_STARTED, SESSION_ENDED, RESET_REQUESTED (закрытый набор; неизвестный тип отклоняется) | `events.py:72-79, 262-269` | [ФАКТ] |
| Payload-схемы: MARKET_DATA_UPDATE → {price}; BAR_CLOSED → {bar}; SESSION_* и RESET_REQUESTED → {} (строгие, неизвестные ключи запрещены) | `events.py:84-100, 316-331` | [ФАКТ] |
| `RuntimeEvent` (frozen, 9 полей): event_id, event_type, instrument_id, event_time, sequence_number, payload, source, execution_run_id, stream_epoch | `events.py:182-205` | [ФАКТ] |
| Цена: конечное положительное число (NaN/Infinity/<=0 запрещены); бар: строгая OHLC-геометрия + volume >= 0 | `events.py:118-174` | [ФАКТ] |
| `parse_event_time` → timezone-aware UTC datetime | `events.py:103-115` | [ФАКТ] |
| sequence_number >= 1; stream_epoch >= 1; event_time — ISO-8601 UTC "Z" | `events.py:281-314` | [ФАКТ] |
| payload глубоко заморожен (`deep_freeze`) | `events.py:351` | [ФАКТ] |

### 3.2 Экземпляр (`strategy_runtime/instance.py`)

| Контракт | Источник | Статус |
|---|---|---|
| `EventProcessingResult` (frozen): kind ("event"\|"reset"), event_id, event_type, sequence_number, state_version_after, stream_epoch, **block_outputs: Mapping[instance_id, Mapping[output, value]]** | `instance.py:111-124` | [ФАКТ] |
| `process_event` — только в ACTIVE; 10 проверок в строгом порядке: статус → тип → instrument_id → execution_run_id → state существование → stream_epoch → дубликат event_id (`DuplicateEvent`) → непрерывность sequence (`OutOfOrderEvent`) → немонотонность времени → payload/сессия | `instance.py:395-470` | [ФАКТ] |
| Транзакционность: любое отклонение оставляет state/trace/state_version прежними; фиксация через `with_committed_event` + `integrity_check` (ошибка целостности → instance → FAILED) | `instance.py:470-541` (заголовок 15-19) | [ФАКТ] |
| `_execute_blocks` — исполнение ВСЕХ блоков события; outputs реализации обязаны РОВНО совпадать с заявленными ключами; outputs обязаны быть безопасным JSON (`validate_json_value`); stateful-блок обязан вернуть next_state | `instance.py:601-672` | [ФАКТ] |
| **NaN/Infinity в block_outputs невозможны через принятый путь**: `validate_json_value` отклоняет не-конечные float | `instance.py:645-649`; `validators/canonical.py:34-72` | [ФАКТ] |
| `_resolve_block_params` — группировка `<instance_id>.<param>` из `validated.normalized_params`; **параметры уровня definition блокам НЕ передаются («они принадлежат логике входа/выхода — Decision Engine, будущий этап»)** | `instance.py:177-199` (цитата 188-191) | [ПРИНЯТО] — прямое резервирование Decision Engine в принятом коде |
| Публичные свойства: runtime_instance_id, instrument_id, execution_run_id, strategy_id, definition_hash, profile_hash, config_hash, definition, passport, lifecycle_status, fail_reason, state_version | `instance.py:201-252` | [ФАКТ] |
| `execution_trace()` — append-only кортеж замороженных записей; запись события: {kind:"event", event_id, event_type, sequence_number, event_time, source, stream_epoch, state_version_after, **block_outputs**}; запись сброса: {kind:"reset", trigger, event_id, sequence_number, state_version_after, stream_epoch_after}; журнал НЕ очищается никогда | `instance.py:756-788`; записи создаются в `process_event:514-527` и `_process_reset_event:588-596` | [ФАКТ] — основа интеграции H.6→H.3 (вариант «trace readback») |
| `state_payload()` — read-only canonical payload: {schema_version, state_version, event_stream_epoch, events_processed, last_event, session_open, last_price, last_bar, blocks: {instance_id: state}, processed_event_ids: sorted}; **runtime_instance_id сознательно не входит** | `instance.py:790-794`; `state.py:145-172` (комментарий 148-152) | [ФАКТ] |
| `snapshot()` / `restore_snapshot()` — конверты runtime_snapshot_v2; restore только в INITIALIZED, из INITIALIZED/ACTIVE/PAUSED; restore никогда не меняет lifecycle_status | `instance.py:674-754`; `lifecycle.py:151-181` | [ФАКТ] |
| `state_sha256()` — детерминированный отпечаток состояния | `instance.py:796-800`; `state.py:174-177` | [ФАКТ] |
| RESET_REQUESTED обрабатывается ВНУТРИ process_event (из ACTIVE): состояние пересоздаётся, **event_stream_epoch + 1**, курсор sequence перезапускается с 1, статус → RESET, запись «reset» ДОБАВЛЯЕТСЯ в журнал, `block_outputs={}` | `_process_reset_event` `instance.py:543-599` | [ФАКТ] |
| События старого потока после сброса отклоняются по stream_epoch (`OutOfOrderEvent`), даже при совпадающем sequence_number | `instance.py:423-431`, докстринг `543-561` | [ФАКТ] |
| `RuntimeState` (frozen): state_version, events_processed, last_event, session_open, last_price, last_bar, block_states, processed_event_ids, event_stream_epoch; обновления — всегда новый объект | `state.py:123-142` | [ФАКТ] |
| `lifecycle_status`: CREATED, INITIALIZED, ACTIVE, PAUSED, COMPLETED, FAILED, RESET; 15 пар переходов в единственной таблице `LIFECYCLE_TRANSITIONS`; неявные переходы запрещены | `lifecycle.py:89-148` | [ФАКТ] |
| RESET → единственный выход initialize() (→ INITIALIZED); активация — отдельный start() | `lifecycle.py:112-113, 21-33` | [ПРИНЯТО] |

### 3.3 Исполнительный слой (`strategy_runtime/blocks.py`)

| Контракт | Источник | Статус |
|---|---|---|
| `BlockExecutionContext` (frozen): block_instance, role, params, event, state | `blocks.py:61-69` | [ФАКТ] |
| `BlockExecutionResult` (frozen): outputs (ровно заявленные ключи), next_state (обязателен для stateful) | `blocks.py:72-82` | [ФАКТ] |
| `BlockExecutor` (frozen): block_id, block_version, outputs, param_names, stateful, execute (чистая функция), initial_state | `blocks.py:85-116` | [ФАКТ] |
| `ExecutiveBlockRegistry.register` — проверка совместимости со спецификацией; SPECIFIED ONLY не исполняются (`UnsupportedBlock`); повторная регистрация запрещена | `blocks.py:119-219` | [ФАКТ] |
| Технические fixture-блоки (единственные исполнимые): test_const_output → {value: float}; test_linear_counter → {count: int, linear_value: float} (stateful); test_last_price_delta → {delta: float \| None} (stateful; delta=None на первом наблюдении и на SESSION_*) | `runtime_test_blocks/technical.py:39-165` | [ФАКТ] |

### 3.4 Менеджер (`strategy_runtime/manager.py`)

| Контракт | Источник | Статус |
|---|---|---|
| `RuntimeManager.create_instance(...)` — 5 шагов проверок (типы → паспорт → профиль → исполнимость → identity); `UnsupportedBlock` для неисполнимых блоков | `manager.py:80-217` | [ФАКТ] |
| Ключ уникальности экземпляра — **4-составный**: (execution_run_id, instrument_id, definition_hash, profile_hash); один Definition+Profile на SBER/RunA, SBER/RunB, GAZP/RunA, GAZP/RunB — ЧЕТЫРЕ независимых экземпляра | `manager.py:193-207` | [ФАКТ] |
| `find(execution_run_id=..., instrument_id=...)` → ВСЕ подходящие экземпляры (sorted) | `manager.py:233-243` | [ФАКТ] |
| `RuntimeInstanceIdentity` (frozen, 8 полей) | `identity.py:91-107` | [ФАКТ] |

## 4. H.5 (`runtime_orchestration/`)

| Контракт | Источник | Статус |
|---|---|---|
| `RuntimeOrchestrationError` — база иерархии H.5; H.3-ошибки пробрасываются без обёртки | `errors.py:47-48, 6-16` | [ФАКТ] |
| `DispatchError(message, reason)`; reason — машиночитаемый атрибут из закрытого словаря: NO_INSTANCE_FOR_KEY \| NO_ACTIVE_TARGET (+AMBIGUOUS_TARGET) | `errors.py:34-44, 83-101` | [ФАКТ] |
| `AmbiguousDispatchError(DispatchError)` — ПОДКЛАСС; reason == "AMBIGUOUS_TARGET" | `errors.py:104-119` | [ФАКТ] |
| `DispatchOutcome` (frozen): runtime_instance_id (None при отказе доставки), accepted, kind ("event"\|"reset"\|None), state_version_after, stream_epoch_after, reason_code (закрытый словарь: OK, H3_REJECTED, NO_INSTANCE_FOR_KEY, NO_ACTIVE_TARGET, AMBIGUOUS_TARGET), error | `dispatcher.py:64-87` | [ФАКТ] |
| `EventDispatcher.dispatch(event)`: 0 экземпляров по ключу → DispatchError(NO_INSTANCE_FOR_KEY); >1 ACTIVE → **raise AmbiguousDispatchError** (точка raise, НЕ исход); 0 ACTIVE → DispatchError(NO_ACTIVE_TARGET) с фактическими статусами; 1 ACTIVE → instance.process_event; H.3-ошибка → исход H3_REJECTED (состояние экземпляра не изменилось) | `dispatcher.py:150-227` | [ФАКТ] |
| Гейт адресуемости: instrument_id == event.instrument_id AND execution_run_id == event.execution_run_id AND lifecycle_status == ACTIVE | `dispatcher.py:8-14, 122-143` | [ФАКТ] |
| `deterministic_stream_merge(events)` — алгоритм T-1: группировка по S(e)=(instrument_id, execution_run_id, stream_epoch); внутрипотоковый порядок G(e)=(sequence_number, event_id) — event_time ВНУТРИ потока не переупорядочивает НИКОГДА; слияние по минимальной голове M(h)=(parse_event_time, instrument_id, execution_run_id, stream_epoch, sequence_number, event_id, canonical_json); чистая функция снимка | `event_loop.py:100-178` | [ФАКТ] |
| `SequentialEventLoop.run(events)`: пустой батч → OrchestrationStateError; типовая проверка; слияние T-1; на каждое событие — ровно один DispatchOutcome в порядке обработки; порядок except: **(3a) AmbiguousDispatchError СНАЧАЛА → ровно один исход AMBIGUOUS_TARGET; (3b) затем общий DispatchError → NO_INSTANCE_FOR_KEY/NO_ACTIVE_TARGET** (T-2.1) | `event_loop.py:198-293` (ветки 252-280) | [ФАКТ] |
| `EventLoopResult` (frozen): outcomes (в порядке обработки), processed_count == len(outcomes), failed_count, has_failures | `event_loop.py:89-97, 286-293` | [ФАКТ] |
| **Соответствие «событие ↔ исход» 1:1 и по порядку**: outcomes.append в порядке `ordered`; `ordered = deterministic_stream_merge(snapshot)` — детерминированная чистая функция; поэтому `zip(deterministic_stream_merge(снимок_батча), result.outcomes)` восстанавливает пары БЕЗ изменения H.5 | `event_loop.py:230-281` | [ФАКТ] — основа интеграции H.6→H.5 |
| `RuntimeLifecycleController.activate/reinitialize` — ЕДИНСТВЕННОЕ место orchestration со start()/initialize(); ошибки H.3 пробрасываются; активация никогда не входит в reinitialize | `lifecycle_controller.py:78-132` | [ФАКТ] |
| `RuntimeAssembler.assemble(...)` → `AssemblyResult` (instance [INITIALIZED], run_spec, instrument_ref, instrument_id, selection); шаг 4 — полная `validate_profile` в момент сборки; **start() внутри сборщика запрещён**; **AssemblyResult НЕ содержит ValidatedProfile** | `assembler.py:7-55, 94-103, 280-291, 369-377` | [ФАКТ] — основа пробела G-7 |
| `RunSpec` (frozen, 13 полей): execution_run_id, strategy_id, strategy_version, definition_sha256, profile_id, profile_version, profile_hash, config_hash, passport_sha256, block_catalog_sha256, assembler_version, data_source_id, created_at_utc (метаданные) | `run_registry.py:109-127` | [ФАКТ] |
| `InMemoryBarSource` — по одному на инструмент; явная загрузка баров; `events` — RuntimeEvent-поток с sequence с 1 и stream_epoch | `bar_source.py:76-276` | [ФАКТ] |
| Границы H.5: **Decision Engine сознательно НЕ входит в H.5** («нет Decision Engine, Portfolio/Risk/Position/Order...») | `__init__.py:25-28`; `README_STAGE_H5.md` §1 | [ПРИНЯТО] |
| Запреты enforced AST-тестами группы J: `.start(` только в lifecycle_controller; `.initialize(` только в assembler+lifecycle_controller; единственная точка datetime.now — метаданные RunRegistry | `README_STAGE_H5.md` §1; `tests/test_j_safety_ast.py` | [ПРИНЯТО] |

## 5. Общие примитивы (использование в H.6 — без переизобретения)

| Примитив | Источник | Статус |
|---|---|---|
| `canonical_json` / `canonical_sha256` (sort_keys, allow_nan=False) | `validators/canonical.py:75-93` | [ФАКТ] |
| `validate_json_value` — NaN/Infinity/не-JSON запрещены | `validators/canonical.py:34-72` | [ФАКТ] |
| `deep_freeze` / `jsonable_copy` | `validators/immutability.py` | [ФАКТ] |
| `ID_PATTERN`, `require_id`, `require_semver`, `split_strategy_param_name` | `validators/ids.py` | [ФАКТ] |
| Fixture-каталог H.3 `runtime_test_blocks/data/runtime_test_fixture_catalog_v1.json` + `BlockRegistry(allow_fixtures=True)` — единственная разрешённая fixture-среда для E2E-тестов H.6 (прецедент H.5 CORRECTION C-4) | `runtime_test_blocks/technical.py:19-23`; `runtime_orchestration/tests/conftest.py:31-37` | [ПРИНЯТО] |

## 6. Контракты, которые H.6 ОБЯЗАН НЕ нарушать (сводка)

1. `validate_profile` — единственная валидация/нормализация профилей
   (второй механизм запрещён, задание §6.7).
2. Иммутабельность выданных объектов: DispatchOutcome,
   EventProcessingResult, block_outputs, execution_trace,
   state_payload, RuntimeEvent — все глубоко заморожены [ФАКТ]; H.6
   выдаёт свои результаты в том же стиле (deep-freeze).
3. exactly-one-outcome-per-event в H.5 и порядок except T-2.1 — не
   изменяются и не обходятся (задание §6.9).
4. Никаких вызовов initialize()/start()/reset()/pause()/resume()/
   complete()/fail() из Decision Engine: lifecycle — только H.3 API,
   инициируемый владельцем через RuntimeLifecycleController (H.5 §7).
5. Никаких обращений к private-полям (`_state`, `_trace`,
   `_validated`, `_block_params` и т.п.) — только публичный API
   (задание §6.9).
6. Никакой буферизации событий между батчами и никакого look-ahead:
   решение принимается только по данным, уже обработанным H.3 на
   момент текущего события.
7. Force-trade/обходы условий запрещены политикой проекта
   (README_CORE_BASELINE.md: «FORCE_TRADE не используется»).

## 7. Подтверждённые SHA-256 якоря изученных файлов

См. полный список в `H6_PROTECTED_BASELINE_REPORT.md` (раздел 6;
H.6.0.1: все якоря повторно вычислены на HEAD `c32aadbe…` —
побитово совпадают, раздел 9 того же отчёта).
Ключевые якоря, проверенные в этой карте:

```
41da257508c9867862f36947e54f93f9d095202a768cd3250cb3222020871090  H.2 strategy_definitions/model.py
94330280e6c64c84aad8c75f1c4bd2099624b8b477e4e7682646ad266b33d3ee  Stage A candidate/strategy_api.py
f614a0d38be184595c2581559fb6f051b59f4e14a95e7832584b3c05bc1770fb  H.3 strategy_runtime/instance.py
d0d6d1197ea4e03f0a98dcee9a4237e814372ec72f129bf6e67a45d590b6df19  H.3 strategy_runtime/events.py
f27019535a5dbda06e2ae186f1aa6841208eb83181b866a2d26ba0a995578c2a  H.5 runtime_orchestration/dispatcher.py
5e412a27146086a8b15702a543b898d313df72bc11893da5e74dd7150abf237a  H.5 runtime_orchestration/event_loop.py
```
