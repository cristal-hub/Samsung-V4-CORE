# PRODUCTION BLOCK CATALOG
# SAMSUNG V4 CORE — HISTORICAL ENGINE
# КАТАЛОГ-ДОКУМЕНТ ВЛАДЕЛЬЦА ДЛЯ PRODUCTION-БЛОКОВ
# Поставки: HE-P1-IMPLEMENTATION (создание), HE-P1-A1 (Часть A/Часть B),
# HE-P3-IMPLEMENTATION (первая production-запись bar_range, §0/§5),
# HE-P5-IMPLEMENTATION (вторая production-запись candle_body, §0/§6).

Базовая линия HE-P1 (создание документа):
`e4d6b833d07add26884905e4c7eee3377b89e82b` (ветка main;
HEAD верифицирован, рабочее дерево чистое на момент поставки).

Обновление HE-P3-IMPLEMENTATION: базовая линия
`0e6fe1dd7b51003efd1ab8cf1b2f1b97403050a7` (HEAD верифицирован,
дерево чистое). Добавлена ПЕРВАЯ production-запись `bar_range`
(§0 и §5) — только вместе с реальным `implementation_ref`, реальным
тестовым подтверждением и фактической регистрацией в реальном
владельческом `BlockRegistry` публичным API. Остальной текст
предыдущих поставок (HE-P1, HE-P1-A1) сохранён без изменений.

Обновление HE-P5-IMPLEMENTATION: базовая линия
`dd666435caa5e28f6de5aa6bfd30998346f0b7cc` (HEAD верифицирован,
дерево чистое). Добавлена ВТОРАЯ production-запись `candle_body`
(§0 и §6) — второй production BlockExecutor по рекомендации принятого
аудита HE-P4, формула `abs(close - open)` ровно по ТЗ HE-P5 §5,
регистрация публичным API (H.2 `BlockRegistry.register` + H.3
`register_production_executors`). Остальной текст предыдущих поставок
(HE-P1, HE-P1-A1, HE-P3) сохранён без изменений; запись `bar_range`
(§5) и её контракт НЕ изменялись.

Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE
ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC EXECUTION
ACTIVATION. `execution_enabled=False` (HE-3) остаётся неизменным.

Назначение: этот документ определяет МИНИМАЛЬНЫЙ ФОРМАТ записи будущего
production-блока и порядок его подключения. Он НЕ является реестром
спецификаций: исполняемым контрактом запись становится только после
регистрации владельцем в РЕАЛЬНОМ `BlockRegistry` (H.2) через публичный
API. Принятый каталог H.2 (31 блок, SPECIFIED ONLY) настоящим документом
НЕ изменяется.

---

## 0. Состояние каталога (обновлено HE-P5)

**Зарегистрированные production-блоки: 2 — `bar_range` (HE-P3),
`candle_body` (HE-P5).**

| block_id | block_version | статус | заявка |
| --- | --- | --- | --- |
| `bar_range` | `1.0.0` | `IMPLEMENTED` | HE-P3-IMPLEMENTATION: первый production BlockExecutor; формула `high - low` ровно по принятой спецификации HE-P2 (§5.1, контракт не переосмыслен); регистрация — публичный API H.2 (`BlockRegistry.register`) + H.3 (`register_production_executors` -> `ExecutiveBlockRegistry.register`); владельческая метаинформация и test evidence — §5 |
| `candle_body` | `1.0.0` | `IMPLEMENTED` | HE-P5-IMPLEMENTATION: второй production BlockExecutor (рекомендация принятого аудита HE-P4); формула `abs(close - open)` ровно по ТЗ HE-P5 §5 (контракт не переосмыслен); регистрация — публичный API H.2 + H.3; владельческая метаинформация и test evidence — §6 |

На момент поставки HE-P1 перечень был ПУСТ (первоначальная формулировка
§0: «Production-блоков НЕ существует» — сохранена в истории поставки
HE-P1). Задача HE-P3-IMPLEMENTATION добавила первую запись строго по
чек-листу §4: запись появилась только вместе с реальным
`implementation_ref`, реальным тестовым подтверждением и записью в
РЕАЛЬНОМ владельческом `BlockRegistry`. Принятый каталог H.2
(31 блок, SPECIFIED ONLY) по-прежнему не расширяется; fixture-каталог
не изменяется.

---

## 1. Формат записи production-блока (обязательные поля)

Каждая будущая запись каталога состоит из ДВУХ РАЗНЫХ частей, которые
НЕ смешиваются:

- **Часть A — mapping строгой схемы H.2 `BlockRegistration`**
  (`block_registry/model.py`): ЕДИНСТВЕННЫЙ объект, передаваемый
  владельцем в публичный метод `BlockRegistry.register(mapping)`
  (registry.py:46-48; mapping коэрсится в запись через
  `BlockRegistration.from_mapping` — registry.py:185-189) со строгой
  fail-closed валидацией.
- **Часть B — владельческая метаинформация каталога** (этот
  документ): ведётся ТОЛЬКО здесь; в объект, передаваемый в
  `register(mapping)`, НЕ входит.

### 1.1 Часть A: точные поля mapping H.2 (сверено с `_ENTRY_KEYS`)

Строгая схема `BlockRegistration.from_mapping` принимает РОВНО 16
ключей — перечень `_ENTRY_KEYS` (model.py:88-94): 15 ОБЯЗАТЕЛЬНЫХ
(отсутствие любого = `RegistryError`, model.py:205-211) и 1
опциональный `implementation_ref` (обязателен при статусах
`IMPLEMENTED` / `TESTED` / `ENGINE_SUPPORTED` — model.py:319-325).
ЛЮБОЙ неизвестный ключ отвергается: `check_unknown_keys`
(model.py:203-204; require.py:88-97 — «типографика и сторонние поля
запрещены, fail-closed»). Точное количество и названия полей ниже
сверены с `_ENTRY_KEYS` файла `block_registry/model.py`.

| Поле mapping H.2 | Обязательность | Требование |
| --- | --- | --- |
| `block_id` | обязательное | непустой идентификатор; naming-политика — решение владельца (аудит HE-EXECUTOR-AUDIT-01 §10.5: предлагается семантика в стиле SemVer по аналогии с `strategy_version`; предложение НЕ факт до решения владельца) |
| `block_version` | обязательное | SemVer (`require_semver` H.2); изменение материального контракта = НОВАЯ версия блока, «тихая» замена запрещена |
| `family` | обязательное | одно из ровно 8 семейств H.2 (`BlockFamily`) |
| `purpose` | обязательное | назначение блока; БЕЗ торговой семантики в терминах BUY/SELL: блок вычисляет детерминированные переменные, решение принимает DecisionEngine (аудит §6) |
| `inputs` | обязательное | перечень входных переменных |
| `outputs` | обязательное | перечень выходных переменных; outputs реализации не могут выходить за объявленные спецификацией (blocks.py:176-182) |
| `param_specs` | обязательное | спецификации параметров блока; покрытие `param_names` исполнителя проверяется ядром (blocks.py:183-189) и профилем H.2 (`DefinitionProfileMismatch`) |
| `required_history_hint` | обязательное | целое ≥ 0 (model.py:256-258) |
| `stateful` | обязательное | признак состояния; обязан совпадать у реализации и спецификации (blocks.py:170-175) |
| `state_requirements` | обязательное | непуст ТОЛЬКО у stateful-блоков (валидация H.2); initial_state requirement: stateful-исполнитель ОБЯЗАН предоставить `initial_state` (JSON-safe, dry-run при регистрации — blocks.py:196, blocks.py:102-116); stateless-исполнитель initial_state не имеет |
| `historical_engine_compatibility` | обязательное | claim о поддержке движком; `supported=true` допустим ТОЛЬКО при статусе `ENGINE_SUPPORTED` (model.py:333-337) |
| `usage_constraints` | обязательное | ограничения использования |
| `contract_version` | обязательное | ровно `block_contract_v1` (`BLOCK_CONTRACT_VERSION`; иное значение отвергается — model.py:51, 294-301) |
| `status` | обязательное | статус жизненного цикла H.2: `SPECIFIED` / `REGISTERED` / `IMPLEMENTED` / `TESTED` / `ENGINE_SUPPORTED` (model.py:71-76); исполняемые для регистрации executor'а — `IMPLEMENTED` / `TESTED` / `ENGINE_SUPPORTED` с `implementation_ref` либо `REGISTERED`+`fixture=True` (blocks.py:22-25, 158-169); `SPECIFIED` исполнению не подлежит |
| `fixture` | обязательное | bool-признак тестовой записи реестра (fixtures существуют только в реестре); fixture-запись отклоняется реестром без `allow_fixtures` (registry.py:50-54); сочетание `SPECIFIED`+`fixture` запрещено (model.py:338-341) |
| `implementation_ref` | опциональное | ссылка на РЕАЛЬНУЮ реализацию; обязателен со статуса `IMPLEMENTED` и выше (model.py:319-325); для блоков этого пакета — путь внутри `historical_engine/production_blocks/` (расположение утверждено HE-P1) |

**Запрет (fail-closed):** добавление произвольных полей в mapping H.2
запрещено, если такого поля нет в строгой схеме `_ENTRY_KEYS`. В
частности, `test evidence` НЕ является полем `BlockRegistration` —
этого ключа нет в `_ENTRY_KEYS` (model.py:88-94), поэтому он НЕ
включается в объект, передаваемый в `BlockRegistry.register(mapping)`:
попытка такой передачи отвергается `check_unknown_keys` с
`RegistryError` (require.py:88-97) и регистрация не состоится.

### 1.2 Часть B: владельческая метаинформация каталога (вне mapping)

Поля этой части ведутся ТОЛЬКО в настоящем документе владельца и НЕ
входят в объект, передаваемый в `BlockRegistry.register(mapping)`:

| Поле документа владельца | Требование |
| --- | --- |
| `test evidence` | отдельное поле/раздел настоящего документа (вне mapping H.2): колонка/раздел со ссылками на конкретные тесты поставки, подтверждающие поведение реализации (см. §4.4); в `register(mapping)` НЕ передаётся — см. запрет §1.1 |

---

## 2. Чёткое разделение четырёх слоёв (ТЗ HE-P1 §5.2)

Слои НЕ смешиваются: спецификация ≠ реализация ≠ регистрация ≠
подключение. Запись каталога сама по себе НЕ делает блок исполняемым
(ограничение H.2 сохраняется без изменений).

### 2.1 Спецификация блока (H.2)

- Запись в РЕАЛЬНОМ владельческом `BlockRegistry` (публичный
  конструктор `BlockRegistry(...)` + публичный `register(mapping)` /
  `promote(...)`).
- Статус ≥ `IMPLEMENTED` с `implementation_ref` — единственный путь к
  исполнимости (кроме тестовых fixture-записей).
- Принятый каталог H.2 остаётся SPECIFIED ONLY и не расширяется.

### 2.2 Python-реализация BlockExecutor (production package)

- Реализация = ЭКЗЕМПЛЯР frozen dataclass `BlockExecutor`
  (`strategy_runtime.blocks`, поля: `block_id`, `block_version`,
  `outputs`, `param_names`, `stateful`, `execute`, опц.
  `initial_state`, `description`); подклассов протоколом не
  предусмотрено (аудит §3.1).
- `execute(context) -> BlockExecutionResult(outputs, next_state)` —
  чистая детерминированная функция: только payload события, параметры
  профиля, своё состояние; без времени/случайности/сети/ФС/брокеров;
  состояние возвращается через `next_state` (JSON-safe), мутаций нет.
- Production-реализации будущего размещаются в
  `historical_engine/production_blocks/` (тонкая точка подключения
  HE-P1 уже там; самих реализаций на момент HE-P1 НЕТ).
- Исполнитель НЕ вызывает и НЕ импортирует DecisionEngine,
  SignalInterpreter, RiskGate, VPM, ExecutionEngine, AuditLedger —
  весь downstream управляется `ExecutionCompositionRoot` (аудит §2.2).

### 2.3 Регистрация в ExecutiveBlockRegistry

- Регистрация экземпляра через тонкую обвязку HE-P1:
  `register_production_executors(executors, *,
  executive_registry, specification_registry)`
  (`historical_engine/production_blocks`), которая делегирует каждый
  исполнитель публичному `ExecutiveBlockRegistry.register` — проверка
  статусов/outputs/param_names/stateful/initial_state выполняется
  ядром (fail-closed цепочка blocks.py:130-198), обвязка её не
  дублирует.
- Альтернатива — прямая регистрация тем же публичным
  `ExecutiveBlockRegistry.register`; обвязка не обязательна и не
  создаёт собственного механизма.
- Повторная регистрация и «тихая» замена запрещены ядром.

### 2.4 Подключение к VirtualRunConfig (HE-3)

- Владелец передаёт РЕАЛЬНЫЕ реестры:
  `VirtualRunConfig.specification_registry = <BlockRegistry>`,
  `VirtualRunConfig.executive_registry = <ExecutiveBlockRegistry>`.
- При `None` HE-3 использует ПРИНЯТЫЙ fixture-каталог и
  RUNTIME_TEST_EXECUTORS (только проверка проводки контура; это НЕ
  production-реализации).
- Разрешение исполнителей выполняет СУЩЕСТВУЮЩИЙ `RuntimeInstance`
  (`_resolve_executors`; отсутствие реализации для любого блока
  definition — `UnsupportedBlock` при сборке); RuntimeInstance не
  изменяется.
- Исполнение ордеров при этом по-прежнему гейтится
  `ExecutionConfig(execution_enabled=False)` — единственный
  поведенческий гейт (аудит §8); в `VirtualRunConfig` поле
  `execution_enabled` физически отсутствует.

---

## 3. Совместимость и политика версий

1. Изменение материального контракта (purpose/inputs/outputs/
   param_specs/state/state_requirements/usage_constraints/fixture) при
   прежнем `block_id` = НОВАЯ `block_version`; повышение статуса —
   только монотонным `promote()` с побитовым сравнением материального
   контракта (registry.py:70-113).
2. `ENGINE_SUPPORTED` — только с записью engine endorsement
   (`EngineEndorsement`; запрет ложного ENGINE_SUPPORTED,
   registry.py:115-134).
3. Реализация привязана к КОНКРЕТНОЙ паре (block_id, block_version);
   «нечёткого» сопоставления версий не существует (blocks.py:150-157).
4. Неизменность между прогонами: та же версия блока + те же параметры
   профиля дают совпадающие identity-хеши; выбор/оптимизация ЗНАЧЕНИЙ
   параметров — вне скоупа настоящего каталога (аудит §7).

---

## 4. Чек-лист добавления первого production-блока (будущая задача)

4.1 Спецификация: описать запись по §1 и зарегистрировать её публичным
`BlockRegistry.register(mapping)` в РЕАЛЬНОМ владельческом реестре со
статусом ≥ `IMPLEMENTED` и `implementation_ref`.

4.2 Реализация: собрать экземпляр `BlockExecutor` с чистой
детерминированной функцией `execute` и (для stateful) JSON-safe
`initial_state`; разместить в `historical_engine/production_blocks/`.

4.3 Регистрация:
`register_production_executors((executor,), executive_registry=...,
specification_registry=...)`.

4.4 Тестовое подтверждение: юнит-тесты чистой функции (ровно заявленные
ключи outputs, JSON-safe, stateless/stateful семантика,
транзакционность), негативные ветки регистрации, AST-границы пакета,
детерминизм двух прогонов; ссылки на тесты внести в запись каталога
ВЛАДЕЛЬЦА (колонка/раздел `test evidence`, §1.2); в mapping H.2 эти
ссылки НЕ передаются (запрет §1.1).

4.5 Подключение: `VirtualRunConfig.specification_registry` /
`executive_registry` → `VirtualIntegrationBuilder.build` → прогон на
реальном dataset HE-1 (отдельная задача HE-P2/HE-P3).

Настоящий чек-лист — процесс БУДУЩИХ задач. На момент HE-P1 ни один
шаг не был выполнен, записи отсутствовали (первоначальный §0). Задача
HE-P3-IMPLEMENTATION выполнила шаги 4.1-4.5 для блока `bar_range` —
факты исполнения шагов и test evidence зафиксированы в §5 и в отчёте
`historical_engine/HE_P3_IMPLEMENTATION_REPORT.md`. Задача
HE-P5-IMPLEMENTATION выполнила те же шаги для блока `candle_body` —
факты и test evidence зафиксированы в §6 и в отчёте
`historical_engine/HE_P5_IMPLEMENTATION_REPORT.md`.

---

## 5. Production-запись `bar_range` (Часть B: метаинформация владельца, HE-P3)

Раздел ведётся ТОЛЬКО в настоящем документе (правило §1.2): перечисленные
ниже владельческие поля и ссылки на тесты НЕ входят в объект, переданный
в `BlockRegistry.register(mapping)` (запрет §1.1 соблюдён — mapping
содержит ровно 16 ключей `_ENTRY_KEYS`, точная форма — §5.1 принятой
спецификации HE-P2).

### 5.1 Факт регистрации (шаги 4.1-4.3 чек-листа)

| Поле | Значение |
| --- | --- |
| block_id / block_version | `bar_range` / `1.0.0` |
| family / contract_version | `volatility` / `block_contract_v1` |
| outputs | `("bar_range",)` — ровно один |
| param_names / stateful | `()` / `False` (initial_state отсутствует) |
| required_history_hint | `0` |
| inputs | `["BAR_CLOSED"]` |
| status | `IMPLEMENTED` |
| fixture | `False` (рабочий реестр `allow_fixtures=False`) |
| historical_engine_compatibility | `supported=false` — promote на TESTED/ENGINE_SUPPORTED, отдельное решение владельца |
| implementation_ref | `historical_engine/production_blocks/bar_range.py::BAR_RANGE_EXECUTOR` (файл существует; атрибут разрешается в тот же экземпляр — тест `test_hep3_26`) |
| H.2 регистрация | `BlockRegistry(allow_fixtures=False).register(<запись §5.1 спеки HE-P2>)` — публичный API |
| H.3 регистрация | `register_production_executors((BAR_RANGE_EXECUTOR,), executive_registry=..., specification_registry=...)` — тонкая обвязка HE-P1, делегирует публичный `ExecutiveBlockRegistry.register`; fail-closed цепочка blocks.py:130-198 проходит |
| Формула (не меняется) | `float(payload["bar"]["high"]) - float(payload["bar"]["low"])`; рекомендованный guard HE-P2 §4.4 включён |

### 5.2 Test evidence (шаг 4.4 чек-листа)

Тестовый модуль: `historical_engine/tests/test_hep3_bar_range.py`
(32 теста `test_hep3_01` ... `test_hep3_32`; Python 3.11.6, Linux
x86_64 — среда и команды зафиксированы в отчёте поставки; отчёт:
`historical_engine/HE_P3_IMPLEMENTATION_REPORT.md`).

| Группа | Тесты | Что подтверждено |
| --- | --- | --- |
| Числовые | `test_hep3_01`-`test_hep3_07` | 100.0-90.0=10.0; doji -> +0.0 (не -0.0); соседние double 1 ULP; subnormal-разности; int-payload -> float; магнитуды около 1e308/DBL_MAX без overflow; инвариант «конечный и >= 0.0» на детерминированном наборе |
| Guard HE-P2 §4.4 | `test_hep3_08`, `test_hep3_09` | нечисловая бесконечность/отрицательная разность -> BlockExecutionError (ветка недостижима через валидированный вход ядра — тест-документация обороны в глубину) |
| Контракт исполнителя | `test_hep3_10`-`test_hep3_19` | ровно один output; JSON-safe; stateless без next_state; идентичность повторного вычисления; лишний output/param/stateful отклонены при регистрации (blocks.py:170-189); лишний output/next_state/исключение отклонены ядром на событии (instance.py:621-668) с транзакционным сохранением состояния и возможностью повторной доставки |
| Регистрация | `test_hep3_20`-`test_hep3_26` | корректная пара запись+executor регистрируется; неизвестный block_id/версия -> UnsupportedBlock; SPECIFIED -> UnsupportedBlock; fixture=true -> RegistryError в рабочем реестре; повторная регистрация -> отказ; implementation_ref разрешается в реальный модуль и ТОТ ЖЕ экземпляр |
| Параметры/профиль | `test_hep3_27`, `test_hep3_28` | param_names=() параметров не требует; необъявленный параметр профиля -> ProfileError |
| Runtime-интеграция | `test_hep3_29` | реальный `RuntimeInstance` + BAR_CLOSED: результат в `EventProcessingResult.block_outputs[instance_id]["bar_range"]`; state_version монотонна |
| Сквозной HE-3 | `test_hep3_30`, `test_hep3_31` | `VirtualRunConfig` с владельческими реестрами: DELIVERED 8/8 (доказательство исполнения bar_range на каждом событии — отказ любого блока отклонил бы событие), инварианты режима (исполнение выключено, ноль ордеров/fills, только order_not_created/EXECUTION_NOT_PERMITTED, аудит RECONCILED), два прогона — идентичные digests |
| AST-границы модуля | `test_hep3_32` | импорты только {math, strategy_runtime}; нет классов/ФС/времени/случайности/сети; глобальное состояние отсутствует (только __all__ и frozen-экземпляр) |

Границы интеграции (зафиксированы, НЕ обходились): raw-значение
`bar_range` журналами HE-3 автоматически не сохраняется (HE-P2 §8.4);
используемая definition носит технический характер и НЕ является
торговой стратегией; пороги/условия/BUY/SELL в поставке отсутствуют.

### 5.3 Открытый вопрос поставки HE-P3 (требует решения владельца)

Добавление файла `bar_range.py` в пакет (разрешено/предписано ТЗ
HE-P3 §2.1) конфликтует с жёсткой фиксацией состава пакета в принятом
AST-тесте HE-P1 (`test_hep1_production_blocks.py:142` — ровно
`{"__init__.py", "registration.py"}`): тесты `test_hep1_11`/`test_hep1_12`
без микроправки этого перечня не проходят. Точная минимальная правка
(3 строки, предложения НЕ применены поставкой) и полный разбор — в
отчёте HE_P3_IMPLEMENTATION_REPORT.md, раздел «Конфликт защищённых
границ». Решение — за владельцем.

ПРИМЕЧАНИЕ HE-P5: вопрос РАЗРЕШЁН владельцем — правка принята задачей
HE-P3-A1 (ТЗ HE-P3-A1, базовая линия `cfba80c5`, включена в
`dd666435`): инвентаризация расширена до утверждённых файлов с
СОХРАНЕНИЕМ запрета посторонних модулей (fail-closed, точное
сравнение множеств); дальнейшее расширение для `candle_body.py`
выполнено HE-P5 тем же методом (см. §6).

---

## 6. Production-запись `candle_body` (Часть B: метаинформация владельца, HE-P5)

Раздел ведётся ТОЛЬКО в настоящем документе (правило §1.2): перечисленные
ниже владельческие поля и ссылки на тесты НЕ входят в объект, переданный
в `BlockRegistry.register(mapping)` (запрет §1.1 соблюдён — mapping
содержит ровно 16 ключей `_ENTRY_KEYS`; точная форма записи — §6.1
настоящего раздела). Запись `bar_range` (§5) и её контракт НЕ изменялись.

### 6.1 Факт регистрации (шаги 4.1-4.3 чек-листа)

| Поле | Значение |
| --- | --- |
| block_id / block_version | `candle_body` / `1.0.0` |
| family / contract_version | `volatility` / `block_contract_v1` |
| outputs | `("candle_body",)` — ровно один |
| param_names / stateful | `()` / `False` (initial_state отсутствует) |
| required_history_hint | `0` |
| inputs | `["BAR_CLOSED"]` |
| status | `IMPLEMENTED` |
| fixture | `False` (рабочий реестр `allow_fixtures=False`) |
| historical_engine_compatibility | `supported=false` — promote на TESTED/ENGINE_SUPPORTED, отдельное решение владельца |
| implementation_ref | `historical_engine/production_blocks/candle_body.py::CANDLE_BODY_EXECUTOR` (файл существует; атрибут разрешается в тот же экземпляр — тест `test_hep5_20`) |
| H.2 регистрация | `BlockRegistry(allow_fixtures=False).register(<запись 16 ключей по ТЗ HE-P5 §5-6>)` — публичный API |
| H.3 регистрация | `register_production_executors((CANDLE_BODY_EXECUTOR,), executive_registry=..., specification_registry=...)` — тонкая обвязка HE-P1, делегирует публичный `ExecutiveBlockRegistry.register`; fail-closed цепочка blocks.py:130-198 проходит |
| Формула (не меняется) | `abs(float(payload["bar"]["close"]) - float(payload["bar"]["open"]))` (ТЗ HE-P5 §5); явный fail-closed отказ для событий НЕ BAR_CLOSED (ТЗ HE-P5 §5); минимальный guard конечности/неотрицательности включён |

### 6.2 Test evidence (шаг 4.4 чек-листа)

Тестовый модуль: `historical_engine/tests/test_hep5_candle_body.py`
(39 тестов `test_hep5_01` ... `test_hep5_39`; Python 3.11.6, Linux
x86_64 — среда и команды зафиксированы в отчёте поставки; отчёт:
`historical_engine/HE_P5_IMPLEMENTATION_REPORT.md`).

| Группа | Тесты | Что подтверждено |
| --- | --- | --- |
| Числовые | `test_hep5_01`-`test_hep5_09` | бычья 10.0; медвежья 10.0; дожи -> РОВНО +0.0; симметрия вверх/вниз побитово; вырожденный бар open=high=low=close -> 0.0; соседние double 1 ULP и subnormal-пара; int-payload -> float; магнитуды около 1e308/DBL_MAX без overflow (вычитание одного знака не переполняется); инвариант «конечный и >= 0.0» на детерминированном наборе |
| Guard ТЗ §5 | `test_hep5_10` | нечисловая бесконечность -> BlockExecutionError (ветка недостижима через валидированный вход ядра — тест-документация обороны в глубину; ветка value < 0.0 недостижима построением abs()) |
| Контракт исполнителя | `test_hep5_11`-`test_hep5_16` | ровно один output; JSON-safe; отсутствие -0.0 на разных масштабах; идентичность повторного вычисления; stateless сквозь события без next_state; нет параметров/initial_state |
| Отказ для НЕ BAR_CLOSED | `test_hep5_17`, `test_hep5_18` | реальные SESSION_STARTED / MARKET_DATA_UPDATE / RESET_REQUESTED -> BlockExecutionError от исполнителя (прямой вызов); в реальном ядре SESSION_STARTED -> транзакционный отказ (state_version не меняется, ACTIVE, поток не «отравлен» — BAR_CLOSED доставляется после отказа) |
| Регистрация | `test_hep5_19`-`test_hep5_30` | корректная пара запись+executor регистрируется; implementation_ref разрешается в реальный модуль и ТОТ ЖЕ экземпляр; неизвестный block_id/версия -> UnsupportedBlock; SPECIFIED -> UnsupportedBlock; fixture=true -> RegistryError в рабочем реестре; повторная регистрация -> отказ; лишние outputs/params/stateful -> ExecutiveBlockRegistrationError; REGISTERED без implementation_ref -> UnsupportedBlock; НЕВЕРНЫЙ implementation_ref обнаружен процедурой резолюции (граница: содержимое ref ядром не сверяется — model.py:312-315, blocks.py:130-198) |
| Runtime-ядро | `test_hep5_31`-`test_hep5_33` | лишний output/next_state/исключение отклонены ядром на событии (instance.py:621-668) с транзакционным сохранением состояния и возможностью повторной доставки |
| Runtime-интеграция | `test_hep5_34` | реальный `RuntimeInstance` + BAR_CLOSED: результат в `EventProcessingResult.block_outputs[instance_id]["candle_body"]`; state_version монотонна; ГРАНИЦА: HE-4 сырое значение автоматически НЕ собирает |
| Параметры/профиль | `test_hep5_35`, `test_hep5_36` | param_names=() параметров не требует; необъявленный параметр профиля -> ProfileError |
| Сквозной HE-3 | `test_hep5_37`, `test_hep5_38` | `VirtualRunConfig` с владельческими реестрами: DELIVERED 8/8 (доказательство исполнения candle_body на каждом событии), инварианты режима (исполнение выключено, ноль ордеров/fills, только order_not_created/EXECUTION_NOT_PERMITTED, аудит RECONCILED), два прогона — идентичные digests |
| AST-границы модуля | `test_hep5_39` | импорты только {math, strategy_runtime}; нет классов/ФС/времени/случайности/сети; глобальное состояние отсутствует (только __all__ и frozen-экземпляр); единственная функция `_candle_body_execute` |

Совместимость структурных тестов HE-P1 (ТЗ HE-P5 §7): инвентаризация
пакета расширена до ЧЕТЫРЁХ утверждённых файлов
(`__init__.py`, `registration.py`, `bar_range.py`, `candle_body.py`);
именовостное разрешение деклараций дополнено ТОЛЬКО
`CANDLE_BODY_EXECUTOR` (только в `candle_body.py`, только прямой
`BlockExecutor(...)`); allowlist импортов НЕ расширялся; ЛЮБОЙ пятый
python-модуль по-прежнему отвергается (`test_hep1_16` ... `test_hep1_21`).

Границы интеграции (зафиксированы, НЕ обходились): raw-значение
`candle_body` журналами HE-3 автоматически не сохраняется (граница
HE-P2 §8.4, как у bar_range); используемая definition носит
технический характер и НЕ является торговой стратегией;
пороги/условия/BUY/SELL в поставке отсутствуют.
