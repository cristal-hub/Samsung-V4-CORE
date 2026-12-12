# PRODUCTION BLOCK CATALOG
# SAMSUNG V4 CORE — HISTORICAL ENGINE — TASK HE-P1-IMPLEMENTATION
# КАТАЛОГ-ДОКУМЕНТ ВЛАДЕЛЬЦА ДЛЯ БУДУЩИХ PRODUCTION-БЛОКОВ

Базовая линия: `e4d6b833d07add26884905e4c7eee3377b89e82b` (ветка main;
HEAD верифицирован, рабочее дерево чистое на момент поставки).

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

## 0. Состояние каталога на момент поставки HE-P1

**Production-блоков НЕ существует. Перечень записей ПУСТ.**

| block_id | block_version | статус | заявка |
| --- | --- | --- | --- |
| — (пусто) | — | — | ни один production-блок ещё не заявлен |

Первый вычислительный production-блок — предмет ОТДЕЛЬНОЙ задачи
(HE-P2, после аудита). Настоящий документ не объявляет реализованными
никакие блоки; любая будущая запись появляется здесь только вместе с
реальным `implementation_ref`, реальным тестовым подтверждением и
записью в реальном владельческом `BlockRegistry`.

---

## 1. Формат записи production-блока (обязательные поля)

Каждая будущая запись обязана содержать ВСЕ поля ниже и обязана
соответствовать записи `BlockRegistration` H.2 (`block_registry/model.py`,
публичный конструктор `BlockRegistry.register(mapping)`, строгая
валидация `BlockRegistration.from_mapping` — fail-closed):

| Поле | Требование |
| --- | --- |
| `block_id` | непустой идентификатор; naming-политика — решение владельца (аудит HE-EXECUTOR-AUDIT-01 §10.5: предлагается семантика в стиле SemVer по аналогии с `strategy_version`; предложение НЕ факт до решения владельца) |
| `block_version` | SemVer (`require_semver` H.2); изменение материального контракта = НОВАЯ версия блока, «тихая» замена запрещена |
| `family` | одно из ровно 8 семейств H.2 (`BlockFamily`) |
| назначение (`purpose`) | назначение блока; БЕЗ торговой семантики в терминах BUY/SELL: блок вычисляет детерминированные переменные, решение принимает DecisionEngine (аудит §6) |
| `inputs` / `outputs` | перечень входных/выходных переменных; outputs реализации не могут выходить за объявленные спецификацией (blocks.py:176-182) |
| `param_specs` | спецификации параметров блока; покрытие `param_names` исполнителя проверяется ядром (blocks.py:183-189) и профилем H.2 (`DefinitionProfileMismatch`) |
| `stateful` | признак состояния; обязан совпадать у реализации и спецификации (blocks.py:170-175) |
| `state_requirements` | непуст ТОЛЬКО у stateful-блоков (валидация H.2); initial_state requirement: stateful-исполнитель ОБЯЗАН предоставить `initial_state` (JSON-safe, dry-run при регистрации — blocks.py:196, blocks.py:102-116); stateless-исполнитель initial_state не имеет |
| `implementation_ref` | ссылка на РЕАЛЬНУЮ реализацию; обязателен со статуса `IMPLEMENTED` и выше (model.py:319-325); для блоков этого пакета — путь внутри `historical_engine/production_blocks/` (расположение утверждено HE-P1) |
| `status` | статус жизненного цикла H.2: `SPECIFIED` / `REGISTERED` / `IMPLEMENTED` / `TESTED` / `ENGINE_SUPPORTED` (model.py:71-76); исполняемые для регистрации executor'а — `IMPLEMENTED` / `TESTED` / `ENGINE_SUPPORTED` с `implementation_ref` либо `REGISTERED`+`fixture=True` (blocks.py:22-25, 158-169); `SPECIFIED` исполнению не подлежит |
| `historical_engine_compatibility` | claim о поддержке движком; `supported=true` допустим ТОЛЬКО при статусе `ENGINE_SUPPORTED` (model.py:333-337) |
| `usage_constraints` | ограничения использования |
| `test evidence` | в настоящем документе: колонка/раздел со ссылками на конкретные тесты поставки, подтверждающие поведение реализации (см. §4.4) |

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
(колонка test evidence).

4.5 Подключение: `VirtualRunConfig.specification_registry` /
`executive_registry` → `VirtualIntegrationBuilder.build` → прогон на
реальном dataset HE-1 (отдельная задача HE-P2/HE-P3).

Настоящий чек-лист — процесс БУДУЩИХ задач; на момент HE-P1 ни один
шаг не выполнен, записи отсутствуют (§0).
