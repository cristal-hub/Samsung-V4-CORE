# HE-P3-A1 CORRECTION REPORT — HE-P1 STRUCTURAL TEST COMPATIBILITY

# SAMSUNG V4 CORE — HISTORICAL ENGINE — TASK HE-P3-A1
# TARGETED TEST-ONLY CORRECTION

Отчёт о точечной (ТОЛЬКО тесты) коррекции структурных тестов HE-P1
после принятия третьего файла production-пакета `bar_range.py`
(HE-P3). Производственный код, каталог и защищённые этапы не
изменялись.

---

## 1. Резюме

Два существующих структурных теста HE-P1
(`test_hep1_production_blocks.py`: T11
`test_hep1_11_no_alternative_registries_or_global_state` и T12
`test_hep1_12_no_trading_or_execution_layer_imports`) исходно
предполагали, что production-пакет
`historical_engine/production_blocks/` состоит РОВНО из двух файлов
(`__init__.py`, `registration.py`). Принятый production executor
HE-P3 легитимно добавил третий файл `bar_range.py`, из-за чего на
базовой линии `cfba80c5` падали оба теста (точнее — общий для них
хелпер `_package_sources()`).

Выполнена коррекция ИМЕННО этих правил с сохранением всех исходных
архитектурных границ:

* точная инвентаризация пакета расширена до утверждённых ТРЁХ файлов
  (четвёртый модуль по-прежнему отвергается — без wildcard и без
  «молчаливых» исключений);
* allowlist импортов дополнен ТОЛЬКО `math` (stdlib-функция
  `math.isfinite` — конечная проверка числа в guard'е HE-P2 §4.4);
* проверка переменных уровня модуля стала ИМЕННОСТНОЙ (по имени
  файла): `__all__` — в файлах обвязки; `BAR_RANGE_EXECUTOR` — ТОЛЬКО
  в `bar_range.py` и ТОЛЬКО как прямой `BlockExecutor(...)`
  (frozen dataclass);
* все прежние запреты сохранены и действуют на все три файла;
  `bar_range.py` инспектируется теми же правилами AST (не исключён и
  не пропущен);
* добавлены 6 узких регрессионных тестов (T16–T21), упражняющих
  ФАКТИЧЕСКУЮ логику правил — пофайловые функции, выделенные из
  T11/T12 без изменения семантики; параллельных/ослабленных
  реализаций правил нет.

Результат: полный набор `historical_engine/tests` — ЗЕЛЁНЫЙ
(359 passed); зависимые контрактные наборы H.3 и H.2 — зелёные.

## 2. Базовая линия

* Репозиторий: `cristal-hub/Samsung-V4-CORE`, ветка `main`.
* Базовый HEAD: `cfba80c538f957df5e1f63a2abab037329d6de02`
  (совпадает с ТЗ; содержит принятые HE-P1, HE-P2, HE-P3
  и отчёт аудита HE-P4).
* Принятые реализации, относительно которых выполнялась коррекция:
  foundation production-пакета HE-P1; production executor HE-P3
  `bar_range.py` (`BAR_RANGE_EXECUTOR`); отчёт HE-P3 и запись в
  production-каталоге.

## 3. Причина исходного отказа (фактическая)

Прогон на ЧИСТОЙ базовой линии `cfba80c5` (git archive → чистое
дерево, без правок):

```
python3.11 -m pytest historical_engine/tests -q
2 failed, 351 passed in 6.44s
FAILED .../test_hep1_production_blocks.py::
    test_hep1_11_no_alternative_registries_or_global_state
FAILED .../test_hep1_production_blocks.py::
    test_hep1_12_no_trading_or_execution_layer_imports
```

Текст отказа (оба теста — через общий хелпер):

```
assert set(sources) == {"__init__.py", "registration.py"}
E   AssertionError: assert {'__init__.py...istration.py'} == ...
E     Extra items in the left set:
E     'bar_range.py'
```

Полная картина причин (за первым отказом хелпера, подтверждено
разбором AST фактического `bar_range.py`):

1. `_package_sources()` — инвентаризация двух файлов: лишний
   `bar_range.py`;
2. T12 — корень импорта `math` (строка `import math`) отсутствовал в
   `_ALLOWED_IMPORT_ROOTS` = `{__future__, typing, strategy_runtime,
   block_registry}`;
3. T11 — переменная уровня модуля `BAR_RANGE_EXECUTOR = BlockExecutor(...)`
   не была `__all__`, а прежнее правило допускало в ЛЮБОМ файле пакета
   только `__all__`.

Иных причин не обнаружено: остальные 13 тестов файла HE-P1 и все
тесты HE-P3 на базовой линии зелёные.

## 4. Исправленные структурные правила (по ТЗ §3)

### 4.1 Инвентаризация файлов пакета (ТЗ §3.1)

* Введена константа `_APPROVED_PACKAGE_FILES = frozenset({"__init__.py",
  "registration.py", "bar_range.py"})` и функция
  `_assert_package_inventory(sources)` с ТОЧНЫМ сравнением множеств
  (лишние И отсутствующие файлы — отказ).
* `_package_sources()` вызывает `_assert_package_inventory` (прежний
  inline-assert заменён на точный утверждённый инвентарь из ТРЁХ
  файлов). Wildcard-сопоставление и «молчаливое» игнорирование
  отсутствуют; ЛЮБОЙ четвёртый python-модуль по-прежнему валит тест
  (см. T21).

### 4.2 Allowlist импортов (ТЗ §3.2)

* `_ALLOWED_IMPORT_ROOTS` дополнен ТОЛЬКО `"math"`:
  `{__future__, typing, math, strategy_runtime, block_registry}`.
* `_FORBIDDEN_IMPORT_ROOTS` не изменён (торговые/исполнительные/аудит
  слои; os/sys/json/random/uuid/secrets/сеть/время/ФС/процессы — все
  запреты активны).
* `bar_range.py` разбирается ТЕМ ЖЕ AST-правилом T12 (не исключён):
  пофайловая функция `_assert_no_forbidden_imports(name, tree)`.

### 4.3 Декларации уровня модуля (ТЗ §3.3)

* Введена ИМЕННОСТНАЯ карта разрешений
  `_APPROVED_MODULE_DECLARATIONS`:
  * `__init__.py` → `{__all__}`;
  * `registration.py` → `{__all__}`;
  * `bar_range.py` → `{__all__, BAR_RANGE_EXECUTOR}`.
* `_assert_module_level_declarations(name, tree)`: произвольные
  глобалы запрещены ВЕЗДЕ; `BAR_RANGE_EXECUTOR` разрешён ТОЛЬКО в
  `bar_range.py` (в файлах обвязки — отказ); дополнительных глобалов в
  `bar_range.py` не разрешено ничего.
* Дополнительно (ТЗ §3.3): назначение `BAR_RANGE_EXECUTOR` обязано
  быть прямым вызовом `BlockExecutor(...)` — на уровне AST отвергаются
  подмена изменяемым контейнером (`{}`/`[]`) и конструктором реестра
  (`BlockRegistry()`/`ExecutiveBlockRegistry()`); на уровне runtime
  T19 дополнительно доказывает неизменяемость (frozen) и тип
  экземпляра.
* Все прежние запреты T11 сохранены и выделены в пофайловую функцию
  `_assert_no_registry_classes_or_calls(name, tree)`: единственный
  допустимый класс — `ProductionBlockRegistrationError(Exception)`;
  НЕТ конструкторов `BlockRegistry`/`ExecutiveBlockRegistry`; НЕТ
  альтернативных реестров/скрытого registration-фреймворка/изменяемого
  глобального состояния.

### 4.4 Сохранность проверок (ТЗ §3.4)

Ничего не ослаблено и не удалено: запрещённые импорты (T12),
запрещённые вызовы и AST-проверки альтернативных реестров (T11),
отсутствие торгово-исполнительных зависимостей, границы пакета и
поведенческие тесты регистрации (T01–T10, T13–T15) — без изменений по
семантике. Инспектируются ВСЕ ТРИ файла пакета. Логика T11/T12
выделена в пофайловые функции дословно (это видно из diff: удалённые
строки совпадают с телами новых функций), чтобы регрессии T16–T21
упражняли фактические правила.

## 5. Инспекция всех трёх модулей (подтверждение)

* `_package_sources()` возвращает исходники всех трёх утверждённых
  файлов; T11/T12 применяют пофайловые правила к КАЖДОМУ элементу
  (цикл `for name, source_text in sources.items()`).
* T16 фиксирует фактический листинг каталога (детерминированный
  порядок: `__init__.py`, `bar_range.py`, `registration.py`).
* T17 доказывает, что `bar_range.py` РЕАЛЬНО проходит инспекцию: три
  действующих правила применены к его фактическому исходнику
  (проходят), а внесённое в копию исходника нарушение (`import json`;
  `class ShadowRegistry(Exception)`; `CACHE = {}`) отвергается ТЕМ ЖЕ
  правилом.

## 6. Отказы для неизвестных файлов/импортов/глобалов (подтверждение)

* Неизвестный ЧЕТВЁРТЫЙ модуль: T21 — `_assert_package_inventory`
  отвергает `{..., "helper_utils.py"}` и `{..., "bar_range_v2.py"}`,
  а также удаление утверждённого файла (точное сравнение множеств, в
  обе стороны).
* Неизвестный импорт: T18 — `json`, `random`, `historical_engine`,
  `runtime_test_blocks` отвергаются действующей
  `_assert_no_forbidden_imports`; точный состав allowlist зафиксирован
  (единственное добавление — `math`), прежние запрещённые корни
  сохранены (`os`, `sys`, `json`, `random`, `datetime`, `subprocess`,
  `historical_engine`, `runtime_test_blocks` — подмножество
  `_FORBIDDEN_IMPORT_ROOTS`).
* Неизвестный глобал: T20 — `CACHE = {}` / `STATE: dict = {}`
  (`__init__.py`), `REGISTRY = []` (`registration.py`), `THRESHOLD =
  0.5`, `SECOND_EXECUTOR = None`, подмена `BAR_RANGE_EXECUTOR = {}`
  и `BAR_RANGE_EXECUTOR = BlockRegistry()` (`bar_range.py`) — все
  отвергаются действующей `_assert_module_level_declarations`
  (покрыты и Assign, и AnnAssign).

## 7. Добавленные регрессионные тесты (ТЗ §4)

| Тест | ТЗ | Что доказывает |
| --- | --- | --- |
| `test_hep1_16_package_inventory_exactly_three_approved_files` | §4.1 | ровно три утверждённых файла (фактический листинг) |
| `test_hep1_17_bar_range_module_is_actually_ast_inspected` | §4.2 | `bar_range.py` реально инспектируется (нарушения в его копии отвергаются) |
| `test_hep1_18_math_permitted_unrelated_imports_still_forbidden` | §4.3 | `math` разрешён; посторонние импорты запрещены; allowlist зафиксирован точно |
| `test_hep1_19_bar_range_executor_sole_extra_declaration_immutable` | §4.4 (+§3.3) | `BAR_RANGE_EXECUTOR` — единственное дополнительное разрешение, только в `bar_range.py`; runtime: `isinstance(..., BlockExecutor)`, НЕ реестр/контейнер, запись атрибута → `FrozenInstanceError` |
| `test_hep1_20_unexpected_module_level_declaration_still_rejected` | §4.5 | посторонние глобалы в любом из трёх файлов отвергаются (включая подмену контейнером/реестром) |
| `test_hep1_21_unexpected_fourth_python_module_still_rejected` | §4.6 | четвёртый модуль (и удаление утверждённого) отвергается инвентаризацией |

Все шесть тестов вызывают ФАКТИЧЕСКУЮ логику правил
(`_assert_package_inventory`, `_assert_no_forbidden_imports`,
`_assert_no_registry_classes_or_calls`,
`_assert_module_level_declarations`) — параллельной/ослабленной
тестовой реализации правил НЕТ.

## 8. Команды и точные результаты тестирования

Окружение (точное, честное):

* Python: **3.11.6** (CPython; `main, Dec 12 2026, 10:23:09 [GCC
  14.2.0]`);
* Платформа: **Linux** (`Linux-5.10.134-013.15.kangaroo.al8.x86_64-
  x86_64-with-glibc2.41`), x86_64;
* pytest: **9.2.0** (плагинов нет);
* Команда запуска в среде проверки — `python3.11 -m pytest ...`
  (Linux-эквивалент владельческой `py -3.11 -m pytest ...`).
  РЕЗУЛЬТАТЫ ПОЛУЧЕНЫ НА LINUX и НЕ выдаются за Windows-проверку.

Команды и результаты (после коррекции, рабочее дерево на
`cfba80c5` + только исправленный тест-файл):

| Команда | Результат |
| --- | --- |
| `python3.11 -m pytest historical_engine/tests/test_hep1_production_blocks.py -q` | **21 passed** in 0.61s (0 failed, 0 skipped) |
| `python3.11 -m pytest historical_engine/tests/test_hep1_production_blocks.py historical_engine/tests/test_hep3_bar_range.py -q` | **53 passed** in 1.14s (0 failed, 0 skipped) |
| `python3.11 -m pytest historical_engine/tests -q` | **359 passed** in 6.44s (0 failed, 0 skipped) |
| `python3.11 -m pytest Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests -q` (зависимые контрактные проверки H.3) | **150 passed** in 1.71s |
| `python3.11 -m pytest Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests -q` (зависимые контрактные проверки H.2) | **159 passed, 1 skipped** in 0.91s |

Сопоставление «до/после» (одно и то же дерево, одна и та же среда):

* до коррекции (чистая базовая линия `cfba80c5`): полный набор
  `historical_engine/tests` — **2 failed, 351 passed** (353 всего);
  файл HE-P1 — **2 failed, 13 passed**;
* после коррекции: полный набор — **359 passed** = 353 прежних + 6
  новых регрессий, 0 failed. Отказов нет; посторонние тесты НЕ
  изменялись и НЕ подавлялись.

Примечание: skip в H.2 — существующий штатный пропуск принятого
набора (не связан с настоящей правкой; присутствовал и на базовой
линии).

## 9. Проверка отсутствия изменений защищённых файлов

`git status --short` на рабочем дереве после коррекции:

```
 M historical_engine/tests/test_hep1_production_blocks.py
```

Единственный изменённый файл — исправляемый тест-файл (разрешён ТЗ
§2). НЕТ изменений: `historical_engine/production_blocks/bar_range.py`,
`__init__.py`, `registration.py`; тестов/отчёта HE-P3; каталога
production-блоков; HE-P1 реализации/отчёта; HE-1…HE-4; H2–H7.5;
H7.6/R2–R8; каких-либо strategy/profile/threshold/filter/risk/
execution/broker-файлов. `block_catalog_initial_v1.json` и
fixture-каталог не изменялись.

## 10. SHA-256 изменённых и новых файлов

| Файл | SHA-256 |
| --- | --- |
| `historical_engine/tests/test_hep1_production_blocks.py` (изменён; было `4cd65ce4f676dc9e57c7cbc22d70ccb344dc684eb6767cb8fb346231d9bc1916`) | `3627c85453811a96944e3b0a873826eab672d0647d399c40d9ceeb7a836b0106` |
| `historical_engine/tests/HE_P3_A1_CORRECTION_REPORT.md` (создан — этот файл) | фиксируется содержимым; SHA-256 приводится в сопроводительном сообщении поставки (файл не может содержать собственную сумму) |

Размер правки: +277/−46 строк (включая заголовочный блок, пофайловые
функции и T16–T21).

## 11. Заявление о неизменности

* Настоящая задача — ТОЛЬКО коррекция тестов
  (`test-only compatibility correction`). Производственный код НЕ
  изменён: контракт `bar_range` (block_id/block_version/outputs/
  param_names/stateful), реализация `BAR_RANGE_EXECUTOR`, обвязка
  HE-P1 и каталог — без изменений; ни один защищённый этап не
  затронут.
* Инварианты проекта неизменны: READ ONLY DATA / RESEARCH ONLY /
  VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY / NO BROKER
  EXECUTION / NO AUTOMATIC EXECUTION ACTIVATION. `execution_enabled`
  не включался; VirtualOrder/VirtualFill не создавались; торговой
  логики, сигналов BUY/SELL, порогов, фильтров, стратегических
  параметров, оптимизации, расчётов прибыльности и PnL НЕТ.
* Изменённые тесты не ослабляют ни одного прежнего запрета; все три
  файла пакета инспектируются; неизвестные файлы/импорты/глобалы
  остаются отвергнутыми (T17/T20/T21).
* Git: commit/push/PR/merge не выполнялись; история не изменялась.
