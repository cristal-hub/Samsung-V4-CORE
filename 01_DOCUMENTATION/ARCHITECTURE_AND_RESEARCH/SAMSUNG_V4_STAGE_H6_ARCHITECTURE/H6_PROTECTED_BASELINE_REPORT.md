# SAMSUNG V4 — STAGE H.6.0 / H.6.0.1
# H6_PROTECTED_BASELINE_REPORT — ОТЧЁТ О ПРОВЕРКЕ ЗАЩИЩЁННОЙ БАЗЫ

**Дата:** 2026-12-01 (редакция H.6.0.1).
**Репозиторий:** `https://github.com/cristal-hub/Samsung-V4-CORE`,
ветка `main`.
**Актуальный HEAD на момент постановки задачи H.6.0:**
`a86a1142c459a95a60146fdc0bb489aa7dec2dd9` — получен точной копией
(git clone + checkout на указанный коммит).
**Исходный HEAD задачи H.6.0.1:**
`c32aadbe842ae5cb5a35f48532ecec25c7525ef2` — получен точной копией
(git fetch + checkout; см. раздел 9).

## 1. Зафиксированное исходное состояние

* `git log -1` → `a86a1142c459a95a60146fdc0bb489aa7dec2dd9`
  («Add files via upload»).
* `git status --porcelain` → **0 строк** (рабочее дерево чистое;
  никаких изменений, удалений или новых файлов в принятой базе).
* В ходе H.6.0 исходный код НЕ изменялся: никаких правок, никаких
  новых файлов в дереве репозитория; работа велась только чтением.
  Документы H.6.0 поставляются отдельным ZIP и не входят в дерево.

## 2. Какие файлы изучены (по реальному содержимому, не по README)

### Stage A
* `candidate/strategy_api.py` — ParamType, ParamSpec,
  validate_params_against_specs, normalize_params_by_specs,
  compute_config_hash, ActivationMode.

### H.2 (`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/`)
* `strategy_definitions/model.py` (полностью, 868 строк) —
  DefinitionDocument, BlockInstance, BlockRole, ConditionOperator,
  все _validate_*; константы схемы; entry_exit_summary.
* `strategy_definitions/validate.py` — collect_param_universe,
  validate_references (правила operand_param/weight_param/exit-семейств),
  stage_a_specs.
* `strategy_definitions/store.py` — API DefinitionStore.
* `parameter_profiles/model.py`, `validate.py`, `store.py` —
  ParameterProfile, ValidatedProfile, validate_profile, привязки.
* `block_registry/model.py` (полностью) — BlockRegistration,
  BlockFamily, BlockStatus, EngineEndorsement; `registry.py` —
  BlockRegistry (allow_fixtures, promote, catalog_sha256).
* `block_registry/data/block_catalog_initial_v1.json` — 31 блок,
  SPECIFIED,outputs/param_specs каждого (многовыходность доказана).
* `strategy_passports/builder.py`, `verify.py` — StrategyPassport,
  build_passport, payload, verify_passport.
* `active_selection/model.py`, `manager.py`, `log.py` (приоритет
  INSTRUMENT→GLOBAL).
* `validators/` — ids.py (шаблоны имён), canonical.py (JSON/NaN),
  immutability.py, require.py, errors.py.
* `compat/stage_a_bridge.py` — param_spec_from_dict(s),
  validate_params, normalize_params, compute_config_hash.
* `schemas/*.json`, `STRATEGY_DEFINITION_SCHEMA.md`,
  `PARAMETER_PROFILE_SCHEMA.md`, `examples/user_trend_example.*` —
  как подтверждение документированных контрактов (код — первичен).

### H.3 (`Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/`)
* `strategy_runtime/instance.py` (полностью, 800 строк) —
  RuntimeInstance, EventProcessingResult, process_event (10 проверок),
  _process_reset_event, _execute_blocks, _resolve_block_params,
  snapshot/restore, execution_trace, state_payload.
* `strategy_runtime/events.py` (полностью) — RuntimeEvent,
  RuntimeEventType, payload-схемы, валидация цены/бара,
  parse_event_time.
* `strategy_runtime/state.py` — RuntimeState (поля, payload,
  state_sha256, with_reset).
* `strategy_runtime/lifecycle.py` (полностью) — 7 статусов,
  таблица переходов, политика restore.
* `strategy_runtime/blocks.py` (полностью) — BlockExecutionContext,
  BlockExecutionResult, BlockExecutor, ExecutiveBlockRegistry.
* `strategy_runtime/manager.py` — create_instance (5 шагов),
  4-составный ключ уникальности, find, reset_instance, terminate.
* `strategy_runtime/identity.py`, `errors.py`, `persistence.py`,
  `__init__.py` (публичный API).
* `runtime_test_blocks/technical.py` (полностью) — 3 fixture-исполнителя;
  `runtime_test_blocks/data/runtime_test_fixture_catalog_v1.json`.
* Тесты H.3 (`tests/`) — обзорно для понимания fixture-практик.

### H.5 (`runtime_orchestration/`)
* Все 8 модулей полностью: `errors.py`, `instrument_directory.py`,
  `run_registry.py`, `assembler.py`, `lifecycle_controller.py`,
  `dispatcher.py`, `event_loop.py`, `bar_source.py`; `__init__.py`
  (публичный API + bootstrap путей).
* Тесты H.5: `conftest.py` (SHA-гейт, fixture-only), `h5_test_fixtures.py`,
  обзор групп A–K.
* Документация H.5: `README_STAGE_H5.md`, `TEST_RUN_INSTRUCTIONS.md`,
  `IMPLEMENTATION_REPORT_H5.md` (обзорно).

### Документация уровня репозитория
* `README_CORE_BASELINE.md` (правила разработки, ограничения проекта),
  `REGRESSION_REPORT_H2_H3_2026-11-30.txt` (эталоны 159+1 / 150),
  `H2_INTEGRATION_VERIFICATION.txt`.

## 3. Какие API подтверждены непосредственно кодом

Полная карта с построчными ссылками — `H6_SOURCE_CONTRACT_MAP.md`.
Ключевое (кратко):

* H.2: DefinitionDocument/BlockInstance/BlockRole/ConditionOperator +
  закрытые ключевые наборы; operand_param/weight_param правила;
  exit-правила {rule_id, instance_id, priority}; ParameterProfile +
  param_spec_bindings; ValidatedProfile{normalized_params, hashes};
  validate_profile; BlockRegistration.outputs; BlockRegistry
  (allow_fixtures); build_passport/verify_passport;
  ActiveSelection.current_for_instrument.
* H.3: RuntimeEvent (9 полей); RuntimeEventType + payload-схемы;
  EventProcessingResult{block_outputs}; process_event (10 проверок,
  транзакционность); RESET_REQUESTED (epoch+1, курсор с 1, trace
  append, block_outputs={}); execution_trace (append-only, записи с
  block_outputs); state_payload; snapshot/restore; RuntimeState;
  lifecycle (7 статусов/15 переходов); BlockExecutor/Registry;
  RuntimeManager (4-составный ключ, find).
* H.5: DispatchOutcome (7 полей, reason-словарь); EventDispatcher
  (гейт ACTIVE, точка raise ADE); SequentialEventLoop (T-1 merge,
  T-2/T-2.1 порядок except); EventLoopResult; deterministic_stream_merge;
  RuntimeAssembler (9 шагов; AssemblyResult БЕЗ ValidatedProfile);
  RuntimeLifecycleController (activate/reinitialize); RunSpec;
  InMemoryBarSource.

## 4. Какие файлы НЕ должны изменяться (защищённый перечень)

**Целиком защищены от H.6 (и от любой стадии без отдельного ТЗ):**

* `candidate/` — весь пакет (Stage A);
* `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/` — весь пакет;
* `Samsung_V4_STAGE_H3/` — весь пакет;
* `runtime_orchestration/` — весь пакет (H.5);
* `01_DOCUMENTATION/` — принятая документация (в т.ч. документы H.5);
* корневые `README_CORE_BASELINE.md`,
  `REGRESSION_REPORT_H2_H3_2026-11-30.txt`,
  `H2_INTEGRATION_VERIFICATION.txt`.

**Почему:** H.2/H.3/H.5 — принятые этапы (защищённая база); их
контракты — норматив для H.6; любое изменение = отдельное
согласованное ТЗ (правила разработки README_CORE_BASELINE.md).

## 5. Обнаруженные архитектурные пробелы (сводка)

Полный реестр с доказательствами, последствиями и вариантами —
`H6_GAP_AND_RISK_REGISTER.md`. Кратко:

| ID | Пробел | Требует изменения принятого контракта? |
|---|---|---|
| G-1 | Нет селектора output блока в условиях/правилах | НЕТ (карта привязок в H.6); вариант «поле в схеме» — отдельное ТЗ |
| G-2 | Нет порога scoring в схеме | НЕТ (порог = параметр definition/профиль); вариант «поле в схеме» — отдельное ТЗ |
| G-3 | Не задано объединение условий в scoring-группе | НЕТ (предложение конъюнкции + policy_version) |
| G-4 | Не задан предикат срабатывания exit-правила | НЕТ (bool-сигнал по привязке); будущие exit-блоки — контракт каталога (отдельное ТЗ) |
| G-5 | Не определено направление priority | НЕТ (конвенция H.6, утверждается владельцем) |
| G-6 | DispatchOutcome не несёт block_outputs | НЕТ (trace readback); оптимизация H.5 — отдельное ТЗ |
| G-7 | ValidatedProfile не публикуется | НЕТ (validate_profile один раз в H.6); оптимизация H.5 — отдельное ТЗ |
| G-8 | Каденция решений не в схеме | НЕТ (конфигурация H.6) |
| G-9 | Одновременный entry+exit | НЕТ (составной результат) |
| G-10 | config_hash не покрывает надстройки решений | НЕТ (decision_config_sha256) |

## 6. SHA-256 якорей защищённых файлов (проверено на HEAD `a86a1142…`)

```
94330280e6c64c84aad8c75f1c4bd2099624b8b477e4e7682646ad266b33d3ee  candidate/strategy_api.py (Stage A)
41da257508c9867862f36947e54f93f9d095202a768cd3250cb3222020871090  H.2 strategy_definitions/model.py  [ПРИНЯТЫЙ ЯКОРЬ H.2.1.1 — совпадает]
10824c58025b16cab611fb0f26ee82490069ca644beb73225c88a15e3e835b2b  H.2 parameter_profiles/validate.py
d89f4dac1a711b96410a8868a524a2a08264509c85a31efeabfedf0b281ca487  H.2 parameter_profiles/model.py
25daf638a0e5b3339ccb588ecd15f2ad24c660420b31f553f842e598384017f5  H.2 block_registry/model.py
619d2baa9923ddd9005c070dd1ca36e8739da4c35ab76f389fbe5bf36b335cea  H.2 block_registry/registry.py
527af8e38f613664f4d450880e2e8092486759199494224b24e895bd04bd94f6  H.2 strategy_passports/builder.py
af1bd4632433f62e32412d40d3bdaa64cf3f6218b7e3683975fd850cf47313f4  H.2 strategy_passports/verify.py
574beb9d216e53d351b10e3d9a82cf3f18aae3d891e93797469c60f19d96d01a  H.2 active_selection/manager.py
35e7a28e627906fbeb81bfeba705f6272961ed0484c4df3ea0ae2f9a5cd38e0b  H.2 validators/immutability.py
7911b8ffbf3d654ec49b3efa746868fa57966993526ebb9db6055da0372e84c0  H.2 validators/canonical.py
f614a0d38be184595c2581559fb6f051b59f4e14a95e7832584b3c05bc1770fb  H.3 strategy_runtime/instance.py
d0d6d1197ea4e03f0a98dcee9a4237e814372ec72f129bf6e67a45d590b6df19  H.3 strategy_runtime/events.py
312dd9aa8511dfb6de89a1278151ad339a2aba118199c4b462c34c427d3225a6  H.3 strategy_runtime/state.py
d1ec5e000c896f17fe7e5f1e1ea1f4ebfac9b78d3fdc93130a298fd2ca102a95  H.3 strategy_runtime/lifecycle.py
d36b71af6f217c32b020fee56331897eaae8decb5c23b9338ee75451f77b7800  H.3 strategy_runtime/blocks.py
8da1a5dc0b40c49f1b7044430b4c56a770692723bddbe8fce2656f1bc5ef2f47  H.3 strategy_runtime/manager.py
f27019535a5dbda06e2ae186f1aa6841208eb83181b866a2d26ba0a995578c2a  H.5 runtime_orchestration/dispatcher.py
5e412a27146086a8b15702a543b898d313df72bc11893da5e74dd7150abf237a  H.5 runtime_orchestration/event_loop.py
1191a54f946be1beb47f24ed25c521e3a55ccabd00f1c97fe168cbaf8460d9ef  H.5 runtime_orchestration/assembler.py
130bbccb01f7f2f594f071d0f3002ee7d5729fbf5f6077a196eb5caac7cd70bf  H.5 runtime_orchestration/lifecycle_controller.py
c05a5025f56964bdf57d16e06c960d610db16c8ede30b137120b86748e5ecfdc  H.5 runtime_orchestration/run_registry.py
41f720ecb58727439d1da1cf5d4597a08becb1e21214121475bd9698f4e9a2de  H.5 runtime_orchestration/errors.py
```

Примечание: якорь `41da2575…0871090` — принятый SHA-256
`strategy_definitions/model.py` из гейтов conftest H.3/H.5;
совпадение подтверждает, что изученная копия содержит интеграцию
исправлений H.2.1.1.

## 7. Почему H.6 НЕ требует модификации H.2/H.3/H.5

1. **Все нужные данные достижимы публичными API:**
   block_outputs — через публичный append-only `execution_trace()`
   (записи событий содержат block_outputs [ФАКТ]);
   выравнивание «событие ↔ исход» — через публичный
   `deterministic_stream_merge` (чистая функция, порядок совпадает с
   порядком outcomes [ФАКТ]); параметры — через повторное применение
   ПРИНЯТОГО `validate_profile` (использование, не дублирование)
   с кросс-проверкой публичных хешей instance [ФАКТ].
2. **Все неизбежные «недостающие» вещи — данные, а не контракты:**
   селектор выхода (карта привязок), порог (параметр профиля),
   каденция (конфигурация H.6) — не требуют изменения схемы H.2
   или контрактов H.3/H.5.
3. **Пробелы, для которых изменение контракта было бы БОЛЕЕ
   чистым решением**, существуют (G-1B: поле `output` в условии;
   G-2B: поле `threshold` в группе) — они НЕ скрываются, внесены в
   реестр с вариантами и последствиями и могут быть выполнены
   ТОЛЬКО отдельным согласованным ТЗ (изменение принятой схемы =
   новая версия схемы + миграция + пересчёт якорей).
4. **Расширения H.5, полезные в будущем** (block_outputs в
   DispatchOutcome; ValidatedProfile в AssemblyResult) —
   аддитивные оптимизации, не блокеры; вынесены в реестр (G-6/G-7).

## 8. Заявления об ограничениях

* Настоящий отчёт фиксирует состояние базы и результаты изучения
  кода; он не является доказательством корректности будущей
  реализации, прибыльности стратегий или готовности к LIVE.
* Режим проекта: READ ONLY / RESEARCH ONLY / VIRTUAL EXECUTION ONLY;
  никаких ордеров, реальных денег, FORCE_TRADE, оптимизации.
* Никаких изменений исходного кода в рамках H.6.0 не выполнено;
  GitHub не затронут (нет коммитов/веток/загрузок).

## 9. Проверка защищённой базы в H.6.0.1 (коррекция архитектуры)

**Исходный HEAD задачи H.6.0.1:**
`c32aadbe842ae5cb5a35f48532ecec25c7525ef2`. Локальная копия
репозитория обновлена до этого HEAD (git fetch + checkout); проверка
выполнена на реальном дереве.

**9.1. Diff между базой исследования и базой поставки
(a86a1142… → c32aadbe…), выполнен фактически:**

```
git diff --name-status a86a1142c459a95a60146fdc0bb489aa7dec2dd9 \
                      c32aadbe842ae5cb5a35f48532ecec25c7525ef2
→ A 01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/
       SAMSUNG_V4_STAGE_H6_ARCHITECTURE/H6_ACCEPTANCE_MATRIX.md
→ A …/H6_DECISION_ENGINE_ARCHITECTURE_TZ_DRAFT.md
→ A …/H6_DECISION_SEMANTICS_MATRIX.md
→ A …/H6_GAP_AND_RISK_REGISTER.md
→ A …/H6_PROTECTED_BASELINE_REPORT.md
→ A …/H6_SOURCE_CONTRACT_MAP.md
→ A …/README_H6_ARCHITECTURE.md
7 files changed, 2185 insertions(+)
```

Единственные изменения между HEAD — ДОБАВЛЕНИЕ семи документов H.6.0
в целевой папке; **Stage A — 0 изменений; H.2 — 0 изменений; H.3 —
0 изменений; H.5 — 0 изменений; исполняемый код — 0 изменений.**

**9.2. Повторная сверка SHA-256 якорей на c32aadbe:** все 23 якоря
раздела 6 повторно вычислены (sha256sum) на рабочем дереве
`c32aadbe…` — ПОБИТОВО совпадают с разделом 6 (включая принятый
якорь H.2.1.1 `41da2575…0871090`). Ни один защищённый файл не
изменился между a86a1142 и c32aadbe.

**9.3. Поставка H.6.0.1:** ZIP
`SAMSUNG_V4_STAGE_H6_0_1_ARCHITECTURE_CORRECTION.zip` содержит
ТОЛЬКО восемь файлов целевой папки
`01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H6_ARCHITECTURE/`
(семь исправленных документов + новый `H6_0_1_CHANGE_REPORT.md`);
ни одного пути вне папки, ни одного исполняемого/кодового файла.
Контрольная распаковка ZIP на чистую копию `c32aadbe…` выполнена;
ожидаемый результат применения к репозиторию: 7 изменённых + 1
новый файл, все внутри целевой папки (см. H6_0_1_CHANGE_REPORT.md,
§8). Исполняемый код НЕ менялся и не добавлялся.

**9.4. Честные ограничения заявления:** независимая сверка SHA-256
выполнена ТОЛЬКО для перечисленных в разделе 6 защищённых файлов на
локальной копии HEAD `c32aadbe…` (и на `a86a1142…` в H.6.0);
никаких иных сравнений не заявляется. Контроль итогового git diff
на стороне владельца — после распаковки ZIP в корень репозитория:
ожидается ровно 7 модификаций + 1 добавление в целевой папке и
НИКАКИХ иных отличий.
