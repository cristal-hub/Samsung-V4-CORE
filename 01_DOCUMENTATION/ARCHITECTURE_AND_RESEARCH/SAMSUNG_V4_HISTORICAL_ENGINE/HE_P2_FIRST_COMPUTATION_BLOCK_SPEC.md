# HE-P2-AUDIT — FIRST PRODUCTION COMPUTATION BLOCK: BAR_RANGE

# READ-ONLY CONTRACT DESIGN — NO IMPLEMENTATION

# SAMSUNG V4 CORE — HISTORICAL ENGINE — TASK HE-P2-AUDIT

Базовая линия исходного аудита (HE-P2-AUDIT):
`e4d6b833d07add26884905e4c7eee3377b89e82b` (ветка main; HEAD
верифицирован `git rev-parse HEAD`, рабочее дерево чистое).

Коррекция **HE-P2-A1** выполнена на базовой линии
`0bb54229cebd0207273f36b0d1180ff37fd3fd48` (HEAD верифицирован,
дерево чистое). Изменения `e4d6b83 → 0bb54229` зафиксированы и НЕ
затрагиваются: настоящий документ принят как tracked; этап **HE-P1**
доставил production-пакет `historical_engine/production_blocks/`
(публичная точка регистрации `register_production_executors`;
`__init__.py`, `registration.py`, тесты; РЕАЛИЗАЦИЙ БЛОКОВ в пакете
НЕТ) и документ-каталог владельца `PRODUCTION_BLOCK_CATALOG.md`
(перечень production-записей пуст, §0 каталога HE-P1). Правки
коррекции: `implementation_ref` (§0, §5.1, §5.2, §10) и семантика
отражения результата в HE-4 (§8.4); числовая модель, формула
`high - low`, block_id/output key/версия и запись H.2 НЕ менялись.

Изменения относительно предыдущей проверенной базы `0652fe8`,
зафиксированы и НЕ затрагиваются: принятый документ
`PRODUCTION_BLOCKEXECUTOR_ARCHITECTURE_AUDIT.md` (трекед, побитово
идентичен поставке аудита) и новый этап **HE-4**
(`historical_engine/results.py` — детерминированный read-only сборщик
результатов прогона, `historical_engine/tests/test_he4_results.py`,
отчёты `HE4_IMPLEMENTATION_REPORT.md` / `HE4_A_CORRECTION_REPORT.md`).
Ядро H.3, HE-1/HE-2/HE-3 и все защищённые пакеты не изменялись — всё
ранее проверенное остаётся в силе.

Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO
LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC
EXECUTION ACTIVATION.

Настоящий документ — ТЕХНИЧЕСКАЯ СПЕЦИФИКАЦИЯ для будущей реализации.
Исходный аудит создал ровно один новый файл — этот; коррекция
HE-P2-A1 изменила ровно один файл — этот. Реализация НЕ выполняется:
файл `historical_engine/production_blocks/bar_range.py` НЕ существует
и настоящей задачей не создаётся.

---

## 0. Резюме: вывод о кандидате BAR_RANGE

**Кандидат `BAR_RANGE` (`high - low`) подтверждён** как технически
корректный первый production-вычислительный блок. Проблем
совместимости с H.2 `BlockRegistration`, `BlockExecutor`,
`ExecutiveBlockRegistry` и JSON-safe validation не обнаружено.

Архитектурные основания предпочтения кандидата (все подтверждены
исходниками, см. §2):

1. **Полная детерминированность текущим баром**: `bar_range` — функция
   только `{high, low}` payload'а текущего `BAR_CLOSED`;
   `required_history_hint = 0`, блок stateless — состояние,
   транзакционность и restore-политика исполнителя не задействуются.
2. **Математическая безопасность числовой модели**: валидация события
   гарантирует `high >= low` и `high > 0, low > 0`
   (`events.py:126-129, 169-174`), поэтому результат — конечный float
   `>= 0.0`; NaN/Infinity/overflow/отрицательное значение невозможны
   (§4).
3. **Минимальная поверхность контракта**: ровно один output → по
   правилу одновыходного блока P-2 явная привязка условия в
   `DecisionOutputBinding` опциональна (`decision_engine.py:320-322`);
   `param_names = ()` — профиль параметров не нужен.
4. **Отсутствие торгового решения**: `high - low` — характеристика
   разбора диапазона бара (волатильность), без порога, сравнения с
   прошлым баром, BUY/SELL и scoring (§5.2).
5. **Простота проверки**: значение проверяется арифметически на любом
   payload; имя свободно — в принятом каталоге H.2 (31 блок,
   SPECIFIED ONLY) коллизий нет.

Расположение production-пакета утверждено HE-P1
(`historical_engine/production_blocks/`); согласованный ПЛАНИРУЕМЫЙ
путь будущей реализации зафиксирован в `implementation_ref` (§5.1,
§5.2): `historical_engine/production_blocks/bar_range.py::BAR_RANGE_EXECUTOR`
(файл будет создан будущей задачей реализации). Роль блока в
definition остаётся РЕКОМЕНДАЦИЕЙ, а не обязательным решением для
вычислительной реализации (§3.6).

---

## 1. Проверенные публичные контракты (точные ссылки)

| Контракт | Источник (путь:строка) | Что фиксирует для спецификации |
|---|---|---|
| Payload BAR_CLOSED: ровно `{"bar": {open,high,low,close,volume}}` | `strategy_runtime/events.py:88, 92` (`BAR_CLOSED_PAYLOAD_KEYS`, `BAR_KEYS`); неизвестные ключи — отказ :148-152 | форма входа исполнителя |
| Цены: число, НЕ bool, конечное, строго `> 0.0` | `events.py:118-130` (`_validate_price`) | high/low строго положительны |
| Volume: конечное `>= 0.0` | `events.py:160-168` | не участвует в BAR_RANGE |
| OHLC-геометрия: `high >= max(open,close)`, `low <= min(open,close)`, `high >= low` | `events.py:169-174` (`validate_bar_payload`) | гарантирует `bar_range >= 0.0` |
| JSON-safe: только finite float; NaN/Inf запрещены | `validators/canonical.py:34-73` (`validate_json_value`); `canonical_json` `allow_nan=False` :75-88 | правила выхода блока |
| CSV-числа: конечный разбор, без NaN/Inf, underflow в 0.0 из ненулевой строки — отказ (HE-1-A) | `historical_engine/data_source.py:474-527` (`_parse_number`), шапка :51-67 | фактический тип потока — float без округления/масштабирования (:304-305) |
| Запись бара в событие: `HistoricalBar.to_bar_entry()` verbatim | `data_source.py:328-346`; `historical_engine/event_driver.py:472-489` (`InMemoryBarSource.load_bars`) | отсутствие повторной нормализации в цепочке HE |
| Порядок доставки: (event_time, FIGI), синглтон-батчи | `event_driver.py:432-462`, `_ordering_rule` :715-724 | детерминизм входа |
| `BlockExecutor` (frozen dataclass, поле `execute`) | `strategy_runtime/blocks.py:85-100` | форма исполнителя |
| `BlockExecutionContext` / `BlockExecutionResult` | `blocks.py:61-69, 72-82` | вход/выход |
| Контракт `execute`: чистая функция, outputs ровно заявленные, JSON-safe, транзакционность | `blocks.py:27-39`; `strategy_runtime/instance.py:601-670` | поведение при исполнении |
| Параметры из профиля, `DefinitionProfileMismatch` | `instance.py:177-198, 271-278` | `param_names=()` → профиль не нужен |
| `ExecutiveBlockRegistry.register(executor, *, specification_registry)` и fail-closed цепочка | `blocks.py:130-198` | условия регистрации (§7) |
| Исполнимые статусы: `fixture=True` либо `IMPLEMENTED/TESTED/ENGINE_SUPPORTED` | `blocks.py:22-25, 158-169`; `block_registry/model.py:71-83` | путь статуса `IMPLEMENTED` |
| Запись каталога: 16 ключей всего — 15 обязательных и 1 опциональный `implementation_ref`; для статуса `IMPLEMENTED` `implementation_ref` обязателен | `block_registry/model.py:73-78` (`_ENTRY_KEYS`), `:222-232` (статусные правила) | §5 |
| Статусы каталога; ENGINE_SUPPORTED требует endorsement | `model.py:20-33, 222-245`; `registry.py:85-107` (promote монотонный, контракт побитово) | §5 |
| Рабочий реестр: `BlockRegistry(allow_fixtures=False)` — дефолт | `block_registry/registry.py:39-55` | production-каталог без fixture |
| `BlockInstance` = {instance_id, block_id, block_version, role}; `BlockRole` = 4 значения | `strategy_definitions/model.py:98, 145-156, 110-114` | декларация блока в definition |
| `DecisionInput.block_outputs: Mapping[instance_id, Mapping[output, value]]` | `decision_engine/decision_input.py:84-110` | транспорт выходов |
| `build_input(instance, event, outcome)` из `EventProcessingResult` | `decision_input.py:183-251` (`_read_trace`); `virtual_execution/composition.py:509-513` | путь от runtime к DecisionEngine |
| `DecisionOutputBinding`: `{condition_id → output_name}`, валидация против `BlockRegistration.outputs` при конструировании | `decision_engine/decision_config.py:37-66`; `decision_engine/decision_engine.py:305-322` | привязка (P-1/P-2) |
| Чтение значения: `block_outputs[instance_id][output_name]` | `decision_engine/condition_evaluator.py:209-215` (`StateView._read_value`) | семантика условия |
| Конфигурация HE-3: `VirtualRunConfig.specification_registry / executive_registry`; `execution_enabled` отсутствует | `historical_engine/virtual_integration.py:205-212, 264-270, 501-512, 627-634` | подключение без изменения HE-3 (§8) |
| Гейт исполнения: `EXECUTION_NOT_PERMITTED` | `virtual_execution/models.py:57-78`; `virtual_execution/engine.py:497-519` | `execution_enabled=False` неизменно |
| HE-4 (контекст потребителя результата) | `historical_engine/results.py`; `HE4_IMPLEMENTATION_REPORT.md` §2-4 | сборщик работает без изменений |

---

## 2. Входные данные (§4.1 задания)

### 2.1 Точная форма входа исполнителя

Исполнитель получает `BlockExecutionContext.event` — `RuntimeEvent`
BAR_CLOSED с payload ровно `{"bar": {…}}` (`events.py:88`), где бар —
ровно пять ключей `{open, high, low, close, volume}` (`events.py:92`;
лишние/недостающие ключи — `InvalidEvent` :144-155). Фактическая
цепочка HE: `HistoricalBar.to_bar_entry()` → `InMemoryBarSource` →
`RuntimeEvent` (`data_source.py:328-346` → `event_driver.py:472-489`) —
значения передаются verbatim.

### 2.2 Типы high/low

Валидатор события принимает числа (int или float; bool отклонён —
`events.py:119-122`). В реальном потоке HE значения — ВСЕГДА `float`
(`_parse_number`, `data_source.py:503`); тип int достижим только при
сборке события вне HE-цепочки (штатный конструктор `RuntimeEvent`).
Спецификация исполнителя фиксирует числовую модель выходов через
явное `float(...)` (§4.3) — это фиксация ТИПА модели, а не
округление.

### 2.3 Существующая OHLC-валидация (полный перечень правил)

`validate_bar_payload` (`events.py:137-174`):
- `open/high/low/close`: конечное число `> 0.0` строго (:118-130) —
  нулевые и отрицательные цены невозможны;
- `volume`: конечное `>= 0.0` (:160-168);
- геометрия: `high < max(open, close)` или `low > min(open, close)` или
  `high < low` → `InvalidEvent` (:169-174).

Эти правила применяются ДВАЖДЫ до исполнителя: (1) на уровне HE-1 при
загрузке CSV (`data_source.py:978-992` — «окончательный валидатор»);
(2) на уровне `InMemoryBarSource` при сборке события. Очень малые
положительные числа (вплоть до минимального положительного
double/subnormal) ДОПУСТИМЫ и проходят; отклоняется только
«исчезновение» ненулевого значения при разборе (HE-1-A,
`data_source.py:519-526`).

### 2.4 Поведение при некорректных данных

Полный fail-closed ДО исполнителя: одна плохая строка → весь
`HistoricalDataset` не загружается (`data_source.py:22-25`); непринятый
бар → отказ источника (`event_driver.py:488-495`); непринятое событие →
`InvalidEvent` в `RuntimeInstance` (instance.py:405-471). Исполнитель
НЕ добавляет собственную альтернативную валидацию `RuntimeEvent` —
это запрещено контрактом (`blocks.py:30-31`: вход иммутабелен и уже
проверен) и §4.1 задания. Единственные ошибки, достижимые
исполнителем, — программные (например, обращение к отсутствующему
ключу при манипуляции payload'ом) — они оборачиваются в
`BlockExecutionError` ядром (`instance.py:621-629`).

### 2.5 Повторная нормализация/округление

Отсутствуют на всей цепочке: «значения как в файле (float без
округления и масштабирования)» (`data_source.py:304-305`); HE-2 не
изменяет бары (`event_driver.py:384-385`); исполнитель обязан
воспроизводить это свойство (§4.3).

---

## 3. Полная спецификация блока

### 3.1 Идентичность

| Поле | Значение | Обоснование |
|---|---|---|
| block_id | `"bar_range"` | snake_case `^[a-z][a-z0-9_]{2,63}$` (`require_id`, model.py:251-252); свободно в принятом каталоге H.2 (31 блок, коллизий нет) |
| block_version | `"1.0.0"` | строгая SemVer (`require_semver`, model.py:253-254) |
| family | `"volatility"` | закрытый перечень 8 семейств (`model.py:47-56`); диапазон high−low — классическая мера волатильности; в каталоге семейство существует |
| contract_version | `"block_contract_v1"` | единственная поддерживаемая (`model.py:74, 297-302`) |

### 3.2 Выход

| Поле | Значение |
|---|---|
| output key (ровно один) | `"bar_range"` |
| тип значения | `float` (IEEE-754 double) |
| допустимый диапазон | `[0.0, +∞)` математически; фактически конечный: `0.0 <= bar_range < high` при `high > 0` |
| `0.0` | достижим и корректен (high == low — бар без диапазона) |

Одновыходный блок: явная привязка условия опциональна — правило P-2
(`decision_engine.py:320-322`), но явная привязка
`{"<condition_id>": "bar_range"}` предпочтительна (P-1, см. §8.3).

### 3.3 Исполнитель

| Поле BlockExecutor | Значение |
|---|---|
| `outputs` | `("bar_range",)` |
| `param_names` | `()` — параметры не нужны; профиль не проверяет лишних (`instance.py:271-278` отклонит лишние параметры профиля для этого блока) |
| `stateful` | `False` |
| `initial_state` | отсутствует (`None`); `make_initial_state()` не требуется |
| `execute` | чистая функция от `context.event.payload["bar"]` (§6) |
| `description` | `"bar_range = high - low (детерминированная вычисляемая переменная; НЕ торговая логика)"` |

### 3.4 Спецификация состояния

stateless → `state_requirements = []` — обязательная согласованность
записи каталога (`model.py:278-286`: stateful=false с непустыми
state_requirements — отказ; stateful=true без них — отказ). Никакого
скрытого состояния между событиями; ничего не хранится между
`BAR_CLOSED`.

### 3.5 required_history_hint

`0` — блок полностью определяется текущим баром (`model.py:287-288`,
минимум 0).

### 3.6 Роль в definition (рекомендация)

`BlockRole` — закрытый набор (`strategy_definitions/model.py:110-114`):
`entry_filter / entry_confirmation / exit_rule / risk_declaration`.
Рекомендация: **`entry_filter`** — нейтральная роль для вычисляемой
переменной, не утверждающая семантику подтверждения выхода; фактическое
использование значения условиями определяется definition, а не ролью.

---

## 4. Числовая семантика и fail-closed поведение

### 4.1 Числовая модель ядра

Цены — IEEE-754 double, передаются без преобразований (§2.5).
`validate_json_value` допускает только конечные float
(`canonical.py:51-56`); `canonical_json` — `allow_nan=False`
(:83-84). Округления/масштабирования/процентов/произвольной точности
спецификация НЕ вводит.

### 4.2 Анализ рисков `bar_range = high - low`

| Риск | Заключение | Основание |
|---|---|---|
| NaN | НЕВОЗМОЖЕН | high, low конечны (`events.py:124-125`); конечное минус конечное — конечное |
| +inf / overflow | НЕВОЗМОЖЕН | `high >= low > 0` ⇒ `0 <= high-low <= high < DBL_MAX` |
| отрицательное значение | НЕВОЗМОЖЕН | геометрия `high >= low` (`events.py:169-174`) |
| −0.0 | НЕВОЗМОЖЕН | `x − x = +0.0` (IEEE-754, round-to-nearest); `high > low` даёт строго `> 0` |
| underflow в 0.0 | ТОЛЬКО истинный ноль | `high == low` ⇒ точное значение разности 0.0 — это ИСТИННОЕ значение, а не потеря ненулевой величины (ср. HE-1-A: там терялось НЕнулевое исходное значение) |
| поднормальная разность | ВОЗМОЖНА и корректна | соседние double с малой экспонентой; результат конечен, JSON-safe (`validate_json_value` допускает любые конечные, включая subnormal) |
| неточность разности | присуща модели double | subtraction — корректно-округлённая разность; для `high/low ∈ [low, 2·low]` точна по лемме Стербенца; иной гарантии ядро не даёт и не требует |

### 4.3 Контракт вычисления (фиксация)

```
value = float(payload["bar"]["high"]) - float(payload["bar"]["low"])
```

- `float(...)` — ФИКСАЦИЯ числовой модели выходов (float), а не
  повторная нормализация: преобразование int→float для валидированных
  цен потока HE (уже float) — тождественное; для теоретического
  int-payload (допустимого `events.py`, но не производимого цепочкой
  HE) фиксирует единый тип результата; целые ≥ 2^53 в потоке цен
  невозможны (разбор CSV — `_parse_number` → float,
  `data_source.py:503`).
- Никакого округления, `round()`, масштабирования, преобразования в
  проценты — НЕ вводится.

### 4.4 Минимальная fail-closed обработка на уровне исполнителя

Обязательный минимум — НИЧЕГО: контракт уже обеспечивает fail-closed на
трёх независимых уровнях:
1. payload валидирован дважды до исполнителя (§2.3-2.4);
2. любой результат, не прошедший `validate_json_value`, отклоняется
   ядром → `BlockExecutionError` (`instance.py:642-661`);
3. любое исключение исполнителя → `BlockExecutionError` → событие
   отклоняется ЦЕЛИКОМ, состояние/журнал/state_version не меняются,
   экземпляр остаётся ACTIVE, повторная доставка event_id разрешена
   (`instance.py:43-50, 621-629`).

РЕКОМЕНДУЕМЫЙ минимальный guard (оборона в глубину, одна строка,
недостижим при валидированном payload — классифицируется как
защитный, не как валидация входа):

```python
if not math.isfinite(value) or value < 0.0:
    raise BlockExecutionError(f"bar_range: невозможное значение {value!r}")
```

Смысл: любое нарушение инварианта upstream-контрактов (напр., при
будущей сборке события вне HE-цепочки) обнаруживается в точке
возникновения с типизированной ошибкой, а не в точке JSON-проверки.

---

## 5. Спецификация H.2: запись каталога

### 5.1 Полная запись (формат `block_catalog_v1`,
`BlockRegistration.from_mapping`, `model.py:230-330`)

```json
{
  "block_id": "bar_range",
  "block_version": "1.0.0",
  "contract_version": "block_contract_v1",
  "family": "volatility",
  "purpose": "Вычислительный production-блок исторического контура: детерминированная мера диапазона бара bar_range = high - low из валидированного payload BAR_CLOSED. Только вычисляемая переменная для будущих DecisionDefinition; НЕ торговая логика, НЕ сигнал, НЕ BUY/SELL.",
  "inputs": ["BAR_CLOSED"],
  "outputs": ["bar_range"],
  "param_specs": [],
  "required_history_hint": 0,
  "stateful": false,
  "state_requirements": [],
  "historical_engine_compatibility": {
    "supported": false,
    "engines": [],
    "notes": "Реализация через BlockExecutor Stage H.3 (ExecutiveBlockRegistry); поддержка историческим движком заявляется после acceptance-аудита владельца (статус promote на TESTED/ENGINE_SUPPORTED — отдельное решение)."
  },
  "usage_constraints": [
    "COMPUTATION_ONLY",
    "NOT_TRADING_LOGIC",
    "NOT_A_SIGNAL",
    "NOT_BUY_OR_SELL_DECISION",
    "NO_THRESHOLD_IN_BLOCK",
    "NO_PARAMETER_OPTIMIZATION"
  ],
  "status": "IMPLEMENTED",
  "fixture": false,
  "implementation_ref": "historical_engine/production_blocks/bar_range.py::BAR_RANGE_EXECUTOR"
}
```

**Статус пути**: `implementation_ref` — СОГЛАСОВАННЫЙ ПЛАНИРУЕМЫЙ путь
будущей реализации, а не утверждение о существующем файле. Пакет
`historical_engine/production_blocks/` создан HE-P1 (точка подключения
закреплена `__init__.py`/`registration.py` и тестами HE-P1); файла
`bar_range.py` на момент коррекции НЕ существует — он будет создан
отдельной задачей реализации. Расположение production-реализаций внутри
этого пакета утверждено HE-P1 (`PRODUCTION_BLOCK_CATALOG.md`, §1
«implementation_ref» и §2.2): отдельный выбор расположения пакета
владельцем НЕ требуется.

### 5.2 Соответствие правилам каталога

- 16 ключей всего: 15 обязательных и 1 опциональный `implementation_ref`; все 15 обязательных полей присутствуют (`model.py:246-265`);
- `block_id`/`block_version` — ID_PATTERN/SemVer (:251-254);
- `family` ∈ 8 семейств (:255-262);
- `stateful=false` + пустые `state_requirements` — согласованы
  (:278-286);
- `status=IMPLEMENTED` + непустой `implementation_ref` — обязательная
  пара (:309-317); формат прецедента: `"<пакет>/<модуль>.py::<ИМЯ_ЭКЗЕМПЛЯРА>"`
  (`runtime_test_fixture_catalog_v1.json`, записи `implementation_ref`);
  путь фиксирован: `historical_engine/production_blocks/bar_range.py`
  — планируемый файл будущего модуля реализации в пакете, созданном
  HE-P1 (сам файл настоящей задачей не создаётся);
- `fixture=false` — production-блок: рабочий реестр создаётся с
  `allow_fixtures=False` (дефолт, `registry.py:39-55`) и fixture-записи
  отклоняет — разделение рабочих и тестовых каталогов штатное;
- `historical_engine_compatibility.supported=false` допустим для
  `IMPLEMENTED` (требование `supported=true`+`engines` возникает
  только у `ENGINE_SUPPORTED`, `model.py:319-330`);
- поле `inputs` — декларативное (`require_str_list` :266-270);
  `["BAR_CLOSED"]` документирует факт использования события.

### 5.3 Размещение записи

Принятый каталог `block_catalog_initial_v1.json` (31 блок, SPECIFIED
ONLY) и fixture-каталог НЕ изменяются. Формат и порядок добавления
production-записи закреплены документом владельца
`PRODUCTION_BLOCK_CATALOG.md` (HE-P1): запись становится ИСПОЛНЯЕМЫМ
контрактом только после регистрации в РЕАЛЬНОМ `BlockRegistry` (H.2)
публичным API; перечень production-записей в каталоге HE-P1 на момент
коррекции пуст — запись `bar_range` появится в нём только вместе с
реальной реализацией и тестовым подтверждением (§4 чек-листа HE-P1).
Повышение статуса — только монотонным `promote()` с побитово
неизменным материальным контрактом (`registry.py:85-107`); изменение
контракта = новая версия блока.

---

## 6. Пример BlockExecutor (короткий фрагмент, НЕ production-файл)

```python
# ПСЕВДОКОД-ПРЕЦЕДЕНТ для будущей реализации (не поставляется этой задачей).
import math
from strategy_runtime.blocks import BlockExecutionResult, BlockExecutor
from strategy_runtime.errors import BlockExecutionError

def _bar_range_execute(context):
    """Чистая функция: bar_range = high - low текущего BAR_CLOSED.

    Только входные данные события; без времени/случайности/сети/файлов/
    глобального состояния (контракт blocks.py:27-36).
    """
    bar = context.event.payload["bar"]
    value = float(bar["high"]) - float(bar["low"])   # §4.3
    if not math.isfinite(value) or value < 0.0:      # §4.4 (unreachable)
        raise BlockExecutionError(
            f"bar_range: нарушение числового контракта ({value!r})")
    return BlockExecutionResult(outputs={"bar_range": value})

BAR_RANGE_EXECUTOR = BlockExecutor(
    block_id="bar_range",
    block_version="1.0.0",
    outputs=("bar_range",),
    param_names=(),
    stateful=False,
    execute=_bar_range_execute,
    description="bar_range = high - low (вычисляемая переменная; "
                "НЕ торговая логика)",
)
```

Соответствие контракту: выход — ровно заявленный ключ
(`instance.py:635-641`); stateless без `next_state`
(:663-668); JSON-safe float (:642-661); state транзакционно не
затрагивается.

---

## 7. Регистрация через существующий API

```
production_registry = BlockRegistry(allow_fixtures=False)   # рабочий каталог владельца
production_registry.register(<запись §5.1>)                 # BlockRegistry.register
executive_registry = ExecutiveBlockRegistry()
executive_registry.register(
    BAR_RANGE_EXECUTOR,                                     # blocks.py:130
    specification_registry=production_registry)
```

Fail-closed цепочка `ExecutiveBlockRegistry.register`
(`blocks.py:130-198`), все шаги проходят для данной спецификации:
1. тип — `BlockExecutor`;
2. пара `("bar_range", "1.0.0")` существует в `production_registry`;
3. статус `IMPLEMENTED` — не `SPECIFIED` (:158-163);
4. статус `IMPLEMENTED` — не «REGISTERED без fixture» (:164-169);
5. `stateful=False` совпадает со спецификацией (:170-175);
6. `outputs=("bar_range",)` ⊆ spec outputs (:176-189);
7. `param_names=()` ⊆ spec params (:176-189);
8. регистрация единственна, повтора нет (:190-195);
9. `initial_state` отсутствует (stateless — dry-run не нужен,
   `blocks.py:109-116`).

Новые интерфейсы/реестры/механизмы НЕ вводятся. Эквивалентная
альтернатива — тонкая обвязка HE-P1
`register_production_executors((BAR_RANGE_EXECUTOR,), executive_registry=…,
specification_registry=…)` (`historical_engine/production_blocks`,
`registration.py:73`), которая делегирует тот же публичный
`ExecutiveBlockRegistry.register` и не добавляет собственных проверок.

---

## 8. Схема подключения к HE-3 (без изменения HE-3)

### 8.1 Сквозной путь

```
HistoricalDataset (HE-1; бары float, валидированы)
  → HistoricalEventDriver (HE-2): BAR_CLOSED, порядок (event_time, FIGI),
    синглтон-батчи (event_driver.py:432-462, 524-618)
  → RuntimeEvent(BAR_CLOSED) через InMemoryBarSource (payload {"bar"})
  → RuntimeInstance.process_event → _execute_blocks (instance.py:601-670)
      → BlockExecutionContext(event, …) → BAR_RANGE_EXECUTOR.execute
      → EventProcessingResult.block_outputs["<instance_id>"]["bar_range"]
  → DecisionInputAdapter.build_input (composition.py:509-513)
  → DecisionInput.block_outputs (decision_input.py:96, 244-251)
  → DecisionEngine.decide: StateView читает
    block_outputs[instance_id]["bar_range"] (condition_evaluator.py:209-215)
  → … существующие DecisionStream/SignalInterpreter/RiskGate/VPM/
    VirtualExecution/AuditLedger — БЕЗ ИЗМЕНЕНИЙ
```

### 8.2 Конфигурация (только существующие поля VirtualRunConfig)

```
VirtualRunConfig(
    definition_mapping   = <definition с BlockInstance(
                               instance_id="bar_range_r1",       # snake_case
                               block_id="bar_range",
                               block_version="1.0.0",
                               role="entry_filter")>,
    profile_mapping      = <валидированный ParameterProfile H.2>,
    risk_constraints     = <без изменений>,
    decision_condition_bindings = {"<condition_id>": "bar_range"},  # §8.3
    specification_registry = production_registry,     # §5.3, §7
    executive_registry   = executive_registry)        # §7
```

`execution_enabled` в `VirtualRunConfig` ОТСУТСТВУЕТ; жёстко
зафиксированный `False` HE-3 (`virtual_integration.py:160-163, 627-634`)
остаётся неизменным: VirtualOrder/VirtualFill не создаются,
`EXECUTION_NOT_PERMITTED` — штатный исход. Никакие файлы HE-1–HE-4 не
изменяются.

### 8.3 Привязка к DecisionEngine (существующий binding)

- P-1 (явная): `{"<condition_id>": "bar_range"}` — валидация против
  `BlockRegistration.outputs` при конструировании `DecisionEngine`
  (`decision_engine.py:305-319`);
- P-2 (опционально для одновыходного блока): привязку можно опустить —
  единственный output подставляется автоматически
  (`decision_engine.py:320-322`); явная форма предпочтительна
  (читаемость definition);
- операнд условия (`operand_param`) — будущий параметр профиля уровня
  definition; порог и выбор оператора — СЛЕДУЮЩИЙ этап стратегии,
  в настоящую спецификацию НЕ входят (§6 задания).

### 8.4 HE-4

1. **HE-4 остаётся без изменений**: `historical_engine/results.py`
   собирает решения, сигналы, вердикты и другие ОБЪЯВЛЕННЫЕ результаты
   прогона из существующих журналов; настоящая спецификация не требует
   никаких изменений HE-4.
2. **Исходный output не сохраняется HE-4**: сборщик автоматически НЕ
   сохраняет сырые значения каждого `BlockExecutor` output — в том
   числе числовое значение `bar_range`. Утверждать, что значение
   `bar_range` доступно через `decision_statistics` или
   `signal_statistics`, НЕЛЬЗЯ: эти разделы содержат фактические
   решения/сигналы (закрытые таксономии), а не исходные значения
   блоков.
3. **Путь значения — существующий runtime-контракт**: исходный output
   `bar_range` передаётся существующему DecisionEngine через текущий
   контракт runtime — `DecisionInput.block_outputs[instance_id]["bar_range"]`
   (`composition.py:509-513` → `decision_input.py:96, 244-251`;
   чтение `condition_evaluator.py:209-215`).
4. **Downstream-журналы — только последствия**: журналы
   (DecisionJournal H6, ReaderJournal H7.0, SignalJournal H7.1,
   RiskJournal H7.2.5 и далее) могут отражать ПОСЛЕДСТВИЯ
   использования значения `bar_range` в условиях definition
   (решения, сигналы, вердикты), но это НЕ означает сохранение самого
   числового значения.
5. **Сбор сырых outputs — отдельная задача**: если в будущем
   понадобится отдельный сбор сырых значений outputs блоков в
   результаты прогона, это будет ОТДЕЛЬНАЯ архитектурная задача;
   изменение HE-4 не входит в текущую реализацию.

---

## 9. Тестовая матрица (для будущей реализации, не для этой задачи)

| # | Класс | Сценарий | Ожидание |
|---|---|---|---|
| 1 | Позитив | типичный бар `high=100.0, low=90.0` | `bar_range == 10.0` (float) |
| 2 | Граница | доджи `high == low` (все четыре цены равны) | `0.0` (положительный ноль; НЕ −0.0) |
| 3 | Граница | `high − low` = 1 ULP (соседние double) | конечная поднормальная/минимальная разность, без исключений |
| 4 | Граница | int-значения payload (`high=100, low=90`) | `bar_range == 10.0` (float — фиксация модели §4.3) |
| 5 | Позитив | большие магнитуды (`high≈1e308`) | конечный результат `<= high`, без overflow |
| 6 | Контракт | ключи outputs | ровно `{"bar_range"}`; лишний/недостающий ключ → `BlockExecutionError` |
| 7 | Контракт | тип | `float`; JSON-safe (`validate_json_value`) |
| 8 | Контракт | stateless | возврат `next_state` → `BlockExecutionError` (`instance.py:663-668`) |
| 9 | Контракт | параметры | `param_names=()`; параметры профиля для блока → `DefinitionProfileMismatch` (`instance.py:271-278`) |
| 10 | Детерминизм | одно событие × N исполнений | идентичное значение (побитово) |
| 11 | Детерминизм | два полных прогона HE-3 | идентичные digests журналов/HE-4 result (прецедент HE-3 T10, HE-4 T05) |
| 12 | Отказ | исключение исполнителя | `BlockExecutionError`; событие отклонено целиком; состояние/trace/state_version неизменны; экземпляр ACTIVE; повторная доставка того же event_id возможна |
| 13 | Отказ | guard §4.4 | недостижим при валидированном payload; тест-документация unreachable-семантики |
| 14 | Реестр | регистрация до каталога | `UnsupportedBlock` (`blocks.py:150-157`) |
| 15 | Реестр | SPECIFIED-статус записи | отказ (`blocks.py:158-163`) |
| 16 | Реестр | дубль регистрации | отказ (:190-195) |
| 17 | Реестр | расхождение stateful/outputs/params | отказ (:170-189) |
| 18 | Каталог | `fixture=true` в рабочем реестре | отказ (`registry.py:50-55`) |
| 19 | Каталог | promote с изменённым контрактом | отказ (`registry.py:100-105`) |
| 20 | Интеграция | HE-3 прогон с definition из одного `bar_range` | DeliveryReport `DELIVERED`; `execution_enabled=False` в snapshot; ноль VirtualOrder/VirtualFill; `EXECUTION_NOT_PERMITTED`; audit RECONCILED |
| 21 | Интеграция | condition с привязкой P-1 к `bar_range` | `DecisionJournal` фиксирует решения; `block_outputs[instance_id]["bar_range"]` читается `StateView`; RiskGate/VPM/Execution без изменений |
| 22 | Границы (AST) | импорты исполнителя | только `strategy_runtime.blocks` + stdlib; запрет datetime.now/time/random/uuid/open/socket и trading-слоёв |
| 23 | HE-4 | результат прогона | `result_sha256` стабилен; `execution_statistics.execution_disabled=True`; записи `order_not_created` с `EXECUTION_NOT_PERMITTED` |

---

## 10. Риски и ограничения

1. **`implementation_ref` — планируемый путь**: расположение
   production-пакета утверждено HE-P1 (`historical_engine/production_blocks/`);
   согласованный путь `historical_engine/production_blocks/bar_range.py::BAR_RANGE_EXECUTOR`
   указывает на ФАЙЛ, которого ещё нет, — его создание и добавление
   записи в каталог HE-P1 (§5.3) — предмет будущей задачи реализации
   (по чек-листу `PRODUCTION_BLOCK_CATALOG.md` §4). Формат ссылки
   закреплён прецедентом (`"<путь>::<ИМЯ_ЭКЗЕМПЛЯРА>"`,
   fixture-каталог v1:16/51/95).
2. **Политика именования/версионирования production-каталога**
   (`catalog_kind`, правила promote до `TESTED`/`ENGINE_SUPPORTED`)
   не закреплена в репозитории — решение владельца (унаследовано из
   предыдущего аудита, §10.1-2, 10.5).
3. **Поднормальные разности** (тест 3): значение корректно и JSON-safe,
   но будущие сравнения условий с параметрами должны это учитывать на
   этапе стратегии (вне настоящего скоупа).
4. **Теоретическая неоднородность int/float payload** (§4.3): устранена
   явной `float`-фиксацией; для целых за пределами ±2^53 преобразование
   округляло бы значение — такие значения в цепочке HE невозможны
   (`_parse_number` возвращает float).
5. **Граница обязанности**: executor не проверяет `RuntimeEvent` целиком
   (§2.4) — любые изменения схемы payload — изменение защищённого
   контракта H.3, а не блока.
6. **Одноблочная стратегия не тестируется настоящей задачей**:
   definition с условиями по `bar_range`, выбор операторов/порогов,
   оценка прибыльности — последующие этапы (§6 задания); настоящая
   поставка НЕ содержит ни одного порога/правила.

---

## 11. Заявление о неизменности

Исходный аудит (база `e4d6b833d07add26884905e4c7eee3377b89e82b`) не
изменял и не создавал production-код/каталоги/пакеты — создан ровно
один новый Markdown-файл (этот). Коррекция HE-P2-A1 (база
`0bb54229cebd0207273f36b0d1180ff37fd3fd48`) изменила РОВНО ОДИН файл —
настоящий; production-пакет HE-P1 `historical_engine/production_blocks/`,
документ `PRODUCTION_BLOCK_CATALOG.md`, тесты, HE-1–HE-4, H2–H7.6,
`ExecutionConfig`, strategy logic, пороги, фильтры и параметры НЕ
изменялись; реализация `bar_range.py` не выполнялась;
commit/push/PR/merge не выполнялись. Формула `high - low`, числовая
семантика (§4), block_id, output key, версия и запись H.2 (§5.1,
кроме значения `implementation_ref`) не менялись. Все утверждения
основаны на инспекции исходников базовой линии `0bb54229` со ссылками
`путь:строка`.
