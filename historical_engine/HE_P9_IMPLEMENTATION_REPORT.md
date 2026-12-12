# HE-P9 IMPLEMENTATION REPORT — PRODUCTION COMPUTATION PACK EXPANSION

# SAMSUNG V4 CORE — HISTORICAL ENGINE — TASK HE-P9
# CANDLE_DIRECTION + FOUR-BLOCK INTEGRATION + OWNER CATALOG CONSOLIDATION + FULL REGRESSION

Отчёт о реализации ЧЕТВЁРТОГО НАСТОЯЩЕГО production BlockExecutor
`CANDLE_DIRECTION = знак(close - open): +1.0/0.0/-1.0` (точное
сравнение, без epsilon), проверке СОГЛАСОВАННОГО ЧЕТЫРЁХБЛОЧНОГО
вычислительного пакета (bar_range + candle_body + volume_value +
candle_direction), консолидации владельческого каталога и полном
регрессе, по утверждённому владельцем контракту (ТЗ HE-P9 §0.1) и
проекту принятого аудита HE-P8 (§3.1/§4/§8.1-8.13).

НЕ сигнал, НЕ BUY/SELL, НЕ порог, НЕ фильтр, НЕ торговая стратегия.
`0.0` — исключительно геометрический класс doji (точное равенство
close == open), НЕ торговое воздержание.

---

## 1. Резюме

* Реализован четвёртый production `BlockExecutor` —
  `CANDLE_DIRECTION_EXECUTOR` в новом модуле
  `historical_engine/production_blocks/candle_direction.py`:
  stateless, только текущий `BAR_CLOSED`, формула ровно по ТЗ HE-P9
  §2.2 (HE-P8 §8.3) — точное сравнение `float(close)` и `float(open)`
  с тремя литеральными выходами `1.0 / -1.0 / 0.0`; БЕЗ epsilon,
  порогов и вычисляемых допусков.
* Оба ЯВНЫХ решения владельца ТЗ HE-P9 §0.1 зафиксированы в контракте:
  `family = "momentum"` (запись H.2); нейтральный класс `0.0` —
  только геометрия doji (purpose/usage_constraints с
  `NEUTRAL_CLASS_IS_GEOMETRY`).
* Спецификация зарегистрирована в реальном владельческом
  `BlockRegistry(allow_fixtures=False)` публичным `register(mapping)`
  — запись ровно 16 ключей `_ENTRY_KEYS`, формат HE-P8 §8.10 verbatim
  (без test evidence и любых посторонних полей).
* Исполнитель зарегистрирован публичной обвязкой HE-P1
  `register_production_executors` → `ExecutiveBlockRegistry.register`
  (fail-closed цепочка blocks.py:130-198); НИКАКИХ альтернативных
  реестров.
* Четырёхблочный пакет проверен совместно: один валидированный
  BAR_CLOSED питает четыре независимых вычисления; совместная
  регистрация всех ЧЕТЫРЁХ исполнителей через один вызов
  `register_production_executors`; реальный RuntimeInstance и
  сквозной HE-3 smoke с владельческими реестрами: DELIVERED 8/8,
  исполнение выключено, ноль ордеров/fills, аудит RECONCILED; два
  прогона — идентичные дайджесты и побитово идентичные значения.
* Консолидация владельческого каталога `PRODUCTION_BLOCK_CATALOG.md`
  (ЯВНО разрешена ТЗ HE-P9 §0/§5): добавлены записи `volume_value`
  (§7 — по принятой поставке HE-P7 и подготовленному в её отчёте §11
  mapping) и `candle_direction` (§8); записи `bar_range` (§5) и
  `candle_body` (§6) и их контракты НЕ изменялись; оба mapping'а —
  ровно 16 ключей, проверены программно против принятых записей
  тестовых модулей и реальной H.2 регистрацией.
* Полный набор `historical_engine/tests` ЗЕЛЁНЫЙ: **497 passed**,
  0 failed (= 440 на базовой линии `e1528a59` + 57 новых тестов
  HE-P9: 45 в `test_hep9_candle_direction.py` + 12 в
  `test_hep9_computation_pack.py`). H.3 = 150 passed; H.2 =
  159 passed, 1 skipped (штатный пропуск принятого набора H.2,
  присутствовал на базовой линии). Регрессий нет.
* Структурные тесты HE-P1 расширены ТОЛЬКО утверждёнными перечнями
  (ТЗ HE-P9 §3): инвентаризация — РОВНО ШЕСТЬ файлов; именностное
  разрешение деклараций дополнено ТОЛЬКО `CANDLE_DIRECTION_EXECUTOR`
  (только `candle_direction.py`, только прямой `BlockExecutor(...)`);
  allowlist импортов НЕ расширялся; ЛЮБОЙ седьмой python-модуль
  по-прежнему отвергается; все прежние проверки
  HE-P1/HE-P3-A1/HE-P5/HE-P7 сохранены без ослабления
  (21 тест `test_hep1_*` зелёные без изменений состава).

## 2. Базовая и финальная линии

* Репозиторий: `cristal-hub/Samsung-V4-CORE`, ветка `main`.
* Требуемая базовая линия ТЗ:
  `e1528a59b32455a7e19015488e339a52962636ac`.
* Верификация перед работой (pre-flight ТЗ §1): `git rev-parse HEAD`
  → `e1528a59b32455a7e19015488e339a52962636ac` (СОВПАДАЕТ с ТЗ);
  `git status --porcelain` — чистое дерево (ноль записей).
* Состав базовой линии проверен (git log): `925a8124` = документ
  HE-P6; `47d28e7` = поставка HE-P5 (candle_body); `2c3edfa` =
  поставка HE-P7 (volume_value); `e1528a5` = документ аудита HE-P8.
  Все файлы pre-flight §1.4 присутствуют (production-пакет из пяти
  файлов, test_hep1/test_hep3/test_hep5/test_hep7, отчёты
  HE_P3/HE_P5/HE_P7, PRODUCTION_BLOCK_CATALOG.md, документ HE-P8).
* Реальные API H2/H3 сверены с исходниками (не по отчётам):
  `_ENTRY_KEYS` (16 ключей, model.py), frozen `BlockExecutor` /
  `BlockExecutionContext` / `BlockExecutionResult` (blocks.py),
  `BlockRegistry(allow_fixtures=...)` / `register` / промоутер
  (registry.py), `ExecutiveBlockRegistry.register` fail-closed цепочка
  (blocks.py:130-198), HE-P1 `register_production_executors`
  (registration.py:73), `RuntimeInstance` / `RuntimeManager` /
  `make_event` / `EventProcessingResult` (instance.py, events.py),
  `VirtualRunConfig` / `VirtualIntegrationBuilder` /
  `VirtualHistoryRunner` (virtual_integration.py), `ExecutionConfig`-
  гейт исполнения (execution_enabled=False уровня HE-3; в
  `VirtualRunConfig` поле отсутствует). Расхождений НЕ обнаружено —
  защищённые контракты не менялись.
* Финальный HEAD: `e1528a59b32455a7e19015488e339a52962636ac` (без
  изменений — commit/push/PR/merge НЕ выполнялись, ТЗ §13); рабочее
  дерево содержит РОВНО шесть разрешённых путей (§3).
* Принятые этапы, относительно которых выполнялась работа (все входят
  в базовую линию): HE-1…HE-4 + HE-4-A; HE-P1 (+HE-P3-A1 правка);
  HE-P3 `bar_range`; HE-P4 аудит; HE-P5 `candle_body`; HE-P6 аудит;
  HE-P7 `volume_value`; HE-P8 аудит (нормативный источник контракта
  CANDLE_DIRECTION); PRODUCTION_BLOCK_CATALOG.md с записями §5/§6.

## 3. Изменённые пути (точный перечень; ТЗ §10 — ровно шесть файлов)

Созданы:

1. `historical_engine/production_blocks/candle_direction.py` —
   `CANDLE_DIRECTION_EXECUTOR` (169 строк);
2. `historical_engine/tests/test_hep9_candle_direction.py` — 45 тестов
   `test_hep9_cd_01` … `test_hep9_cd_45`;
3. `historical_engine/tests/test_hep9_computation_pack.py` — 12 тестов
   `test_hep9_pack_01` … `test_hep9_pack_12` (четырёхблочный пакет);
4. `historical_engine/HE_P9_IMPLEMENTATION_REPORT.md` — этот отчёт.

Изменены:

5. `historical_engine/tests/test_hep1_production_blocks.py`
   (+115/−56 по diff) — только точечное расширение утверждённых
   перечней по ТЗ HE-P9 §3: инвентаризация 5→6 файлов; именностная
   карта деклараций дополнена `candle_direction.py`; правило прямой
   конструкции `BlockExecutor(...)` распространено на четвёртую
   декларацию; регрессии T16–T21 расширены (без ослабления;
   allowlist НЕ расширен);
6. `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/
   SAMSUNG_V4_HISTORICAL_ENGINE/PRODUCTION_BLOCK_CATALOG.md`
   (+284/−6 по diff; удалённые строки — только шапка/§0/§4-абзац,
   намеренные обновления) — консолидация владельческого каталога:
   шапка (примечание HE-P7 + строка обновления HE-P9), §0 (4 блока),
   §4 (чек-лист: HE-P7/HE-P9), новые §7 (`volume_value`) и §8
   (`candle_direction`); §5/§6 НЕ изменялись.

`git status --porcelain` перед упаковкой (ТЗ §11/§12):

```
M  01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/PRODUCTION_BLOCK_CATALOG.md
M  historical_engine/tests/test_hep1_production_blocks.py
?? historical_engine/production_blocks/candle_direction.py
?? historical_engine/tests/test_hep9_candle_direction.py
?? historical_engine/tests/test_hep9_computation_pack.py
(+ новый historical_engine/HE_P9_IMPLEMENTATION_REPORT.md)
```

Никакие другие файлы не изменялись — в частности: `bar_range.py`,
`candle_body.py`, `volume_value.py`, `registration.py`,
`production_blocks/__init__.py` (пакет не требует изменений точки
подключения: модуль импортируется напрямую), HE1–HE4, HE-P1–HE-P8
(реализации, тесты, отчёты, аудиты), H2–H7.5, H7.6/R2–R8,
стратегии/DecisionEngine/SignalInterpreter/RiskGate/VirtualPosition/
VirtualExecution, `block_catalog_initial_v1.json`, fixture-каталог.

## 4. Подтверждение owner authorization (ТЗ §0)

Владелец ЯВНО разрешил и утверждены следующие решения (все
зафиксированы в артефактах поставки):

| Решение | Где зафиксировано |
| --- | --- |
| H2 family `candle_direction` = `momentum` | запись H.2 (§8.1 каталога; `candle_direction_spec_entry`; тест `test_hep9_cd_24`), код не зависит от family (метаданные) |
| Семантика `0.0` = геометрический класс doji, точное равенство `close == open`; НЕ воздержание/сигнал/BUY/SELL | purpose + `NEUTRAL_CLASS_IS_GEOMETRY` (запись H.2); docstring модуля; `description` исполнителя; каталог §8.3 |
| Точное сравнение, epsilon/tolerance/допуски ЗАПРЕЩЕНЫ | формула §2.2 ТЗ; `EXACT_EQUALITY_NO_TOLERANCE`; тесты 1 ULP (`test_hep9_cd_06/07`) |
| Консолидация каталога: записи `volume_value` (§7) и `candle_direction` (§8) | каталог (§0, §7, §8); строка обновления HE-P9 |
| Общие ограничения проекта | READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC EXECUTION ACTIVATION — соблюдены; `execution_enabled=False` не изменялся |

## 5. Контракт CANDLE_DIRECTION и формула (ТЗ §2; HE-P8 §8.1-8.10; НЕ переосмыслены)

| Поле | Значение |
| --- | --- |
| block_id | `candle_direction` |
| block_version | `1.0.0` |
| contract_version | `block_contract_v1` (уровень записи H.2) |
| family | `momentum` (решение владельца ТЗ §0.1) |
| outputs | `("candle_direction",)` — ровно один |
| param_names / param_specs | `()` / `[]` |
| stateful | `False`; `initial_state` отсутствует; `make_initial_state()` → `{}` |
| required_history_hint / state_requirements | `0` / `[]` |
| inputs | `["BAR_CLOSED"]` |
| status / fixture | `IMPLEMENTED` / `False` |
| implementation_ref | `historical_engine/production_blocks/candle_direction.py::CANDLE_DIRECTION_EXECUTOR` |
| Вход | только `RuntimeEventType.BAR_CLOSED`; читаются ТОЛЬКО `payload["bar"]["open"]` и `["close"]` (volume/high/low/is_complete/event_time/FIGI не ожидаются и не читаются) |

Формула — ровно одна:

```
close = float(context.event.payload["bar"]["close"])
open_price = float(context.event.payload["bar"]["open"])
if close > open_price:
    value = 1.0
elif close < open_price:
    value = -1.0
else:
    value = 0.0        # точное равенство close == open (doji)
```

Возврат — ровно `{"candle_direction": value}`; выход — ОДИН ИЗ ТРЁХ
литеральных float (`1.0`, `0.0`, `-1.0`); никакой арифметики над
double (классификация — сравнение); никакой связи с объёмом,
диапазоном или телом свечи; никакого сравнения с предыдущими барами;
никаких округлений/масштабирования/процентов; никаких параметров и
скрытого состояния.

### 5.1 Guards (ровно два, по принятому проекту HE-P8 §8.6)

1. **event-guard** (§8.6.1; ТЗ §2.3 — требуемая семантика fail-closed):
   `event_type is not RuntimeEventType.BAR_CLOSED` →
   `BlockExecutionError`. Проверен напрямую (SESSION_STARTED /
   MARKET_DATA_UPDATE / RESET_REQUESTED — `test_hep9_cd_22`) и в
   реальном ядре (`test_hep9_cd_23`: SESSION_STARTED → отказ;
   `state_version` не меняется; статус ACTIVE; валидированный
   BAR_CLOSED доставляется после отказа — поток не «отравлен»).
2. **result-guard** (§8.6.2, оборона в глубину):
   `not math.isfinite(value) or value not in (1.0, 0.0, -1.0)` →
   `BlockExecutionError`.

Честная фиксация семантики result-guard'а (ТЗ §2.4 п.15): формула
присваивает ТОЛЬКО литеральные константы, а сравнение double тотально
(NaN уходит в ветку else), поэтому ветка result-guard'а недостижима
НЕ только через валидированный вход ядра (как у bar_range/candle_body,
где guard-ветка достижима на синтетическом payload), а ЧЕРЕЗ ЛЮБОЙ
вход вообще. Это ДОКАЗАНО исчерпывающим sweep'ом 17×17 комбинаций
входов (включая NaN/±Inf/-0.0/subnormal — недостижимые в ядре) на
синтетическом носителе вне валидированного контура
(`test_hep9_cd_16`): выход всегда ровно один из трёх литералов.
NaN/Inf/bool/строковые ЦЕНЫ отвергаются UPSTREAM штатным конструктором
`RuntimeEvent` (`events.py:118-130`, InvalidEvent — `test_hep9_cd_17`)
и никогда не достигают исполнителя; эти входы НЕ выдаются за
достижимые. Дополнительно зафиксировано: проверка
`value not in (...)` прошла бы и для `-0.0` (числовое равенство), но
`-0.0` НЕВОЗМОЖЕН — ни одна ветка формулы не присваивает `-0.0`;
отсутствие `-0.0` доказано тестами `math.copysign`/`repr`
(`test_hep9_cd_03/04/10`).

### 5.2 Крайние случаи (ТЗ §2.4; HE-P8 §8.7) — все покрыты тестами

| Случай | Вход | Выход | Тест |
| --- | --- | --- | --- |
| Бычий бар | close > open | `1.0` | `test_hep9_cd_01` |
| Медвежий бар | close < open | `-1.0` | `test_hep9_cd_02` |
| Точный doji | close == open (точно) | `0.0` (+0.0, НЕ -0.0) | `test_hep9_cd_03` |
| Doji на разных уровнях цены | 0.5…123456.789, subnormal | `0.0` | `test_hep9_cd_04` |
| Бездиапазонный бар | high == low == open == close | `0.0` (легальный doji) | `test_hep9_cd_05` |
| Соседние double (1 ULP) | `math.nextafter` в обе стороны | `±1.0` | `test_hep9_cd_06` |
| Отсутствие epsilon | минимальный шаг на масштабах 0.5…1e300 | разные классы | `test_hep9_cd_07` |
| Домен ровно три значения | весь матричный набор | ∈ {1.0, 0.0, -1.0} | `test_hep9_cd_08/16` |
| Тип результата | все три ветки | `float` (type is float) | `test_hep9_cd_09` |
| Отсутствие -0.0 | все ветки | `copysign == 1.0`, repr "0.0" | `test_hep9_cd_10` |
| Повторный расчёт идентичен | тот же/свежий context | побитово | `test_hep9_cd_11` |
| Без состояния между событиями | последовательность баров | независимые классы, next_state None | `test_hep9_cd_12` |
| Без параметров | param_names=() | `{}` initial state, params {} | `test_hep9_cd_13` |
| Только open/close | volume/high/low варьируются | выход unchanged; close/open варьируются → меняется | `test_hep9_cd_14` |
| Не-BAR_CLOSED | SESSION_STARTED / MARKET_DATA_UPDATE / RESET_REQUESTED | `BlockExecutionError` (прямо и в ядре) | `test_hep9_cd_22/23` |
| Невозможные некорректные результаты | sweep 17×17 (NaN/Inf/±0/subnormal) | всегда ∈ домена; guard без триггера | `test_hep9_cd_16` |

## 6. Совместная регистрация четырёх блоков (ТЗ §4.2/§7; test_hep9_computation_pack)

* Одна запись H.2 на блок — ТОЧНЫЕ принятые записи импортированы из
  их собственных тестовых модулей (`bar_range_spec_entry` — HE-P3,
  `candle_body_spec_entry` — HE-P5, `volume_value_spec_entry` — HE-P7,
  `candle_direction_spec_entry` — HE-P9; никакого переосмысления
  контрактов).
* Регистрация всех ЧЕТЫРЁХ исполнителей ОДНИМ вызовом
  `register_production_executors((BAR_RANGE_EXECUTOR,
  CANDLE_BODY_EXECUTOR, VOLUME_VALUE_EXECUTOR,
  CANDLE_DIRECTION_EXECUTOR), ...)` против
  `BlockRegistry(allow_fixtures=False)` + `ExecutiveBlockRegistry`:
  count == 4; `registered_keys() == (("bar_range","1.0.0"),
  ("candle_body","1.0.0"), ("candle_direction","1.0.0"),
  ("volume_value","1.0.0"))`; для каждого блока: block_id/version,
  outputs `(block_id,)`, param_names `()`, stateful False,
  `implementation_ref` совпадает с записью, fixture False, статус
  IMPLEMENTED, `require()` возвращает ИМЕННО переданный экземпляр
  (`test_hep9_pack_03`).
* Повторная регистрация (отдельного исполнителя и всей четвёрки)
  отклоняется ядром; счётчик и состав не меняются (`test_hep9_pack_04`).
* Неизвестный block_id в составе пакета → UnsupportedBlock; ядро
  сохраняет уже зарегистрированных (семантика частичной
  последовательности registration.py:95-108 задокументирована;
  `test_hep9_pack_05`).
* Несовместимый контракт (stateful-вариант) → отказ; отсутствие
  «тихой» замены доказано identity-проверками всех четырёх
  (`test_hep9_pack_06`).
* `implementation_ref` всех четырёх записей разрешается в реальный
  модуль и ТОТ ЖЕ экземпляр; НЕВЕРНЫЙ ref выявляется процедурой
  резолюции владельца (`test_hep9_pack_07`, `test_hep9_cd_26/36`;
  граница: содержимое ref ядром при регистрации не сверяется —
  model.py:312-315).
* Независимость вычислений на ОДНОМ BAR_CLOSED: изменение volume
  меняет только volume_value; high/low — только bar_range; close —
  только candle_body/candle_direction (`test_hep9_pack_01/02`) —
  никакой новой математической связи между блоками не вводится.

## 7. RuntimeInstance / HE-3 интеграция (ТЗ §4.3/§7)

* **Реальный RuntimeInstance** (публичный путь
  RuntimeManager.create_instance → initialize → start) с ЧЕТЫРЬМЯ
  production-блоками в definition + принятый fixture-контур:
  один BAR_CLOSED → все четыре значения в
  `EventProcessingResult.block_outputs` по instance_id
  (`bar_range_r1 == {"bar_range": 3.0}`, `candle_body_r1 ==
  {"candle_body": 0.5}`, `volume_value_r1 == {"volume_value": 1000.0}`,
  `candle_direction_r1 == {"candle_direction": 1.0}`); fixture-контуры
  исполняются штатно рядом; `state_version_after` монотонна (2 → 3)
  (`test_hep9_pack_08`, `test_hep9_cd_40`).
* **Сквозной HE-3 smoke с владельческими реестрами** (fixture-каталог
  принятого контура + четыре production-записи; definition — принятый
  fixture-контур + четыре блок-экземпляра БЕЗ условий/порогов):
  DELIVERED 8/8, `stop_error is None`; `integration.execution_enabled
  is False`; `order_count == 0`, `fill_count == 0`,
  `pending_orders() == ()`; в журнале НЕТ order_created/fill_created/
  fill_applied; только `order_not_created`/`EXECUTION_NOT_PERMITTED`;
  аудит RECONCILED (`test_hep9_pack_09`, `test_hep9_cd_43`).
  DELIVERED 8/8 ДОКАЗЫВАЕТ исполнение всех четырёх блоков на каждом
  событии: отказ любого блока отклонил бы событие целиком (fail-closed
  instance.py:621-629), и DELIVERED был бы невозможен.
* **Транзакционность** (`test_hep9_cd_37/38/39`): лишний output /
  stateless-next_state / программное исключение → отказ ядра
  (instance.py:621-668) без частичного изменения состояния; повторная
  доставка того же event_id возможна (не DuplicateEvent).
* **Профиль** (`test_hep9_cd_41/42`): param_names=() параметров не
  требует (привязок `candle_direction_r1.*` в принятом профиле нет;
  executor получает `params == {}`); необъявленный параметр профиля →
  ProfileError.
* **Защищённые API не изменены** (`test_hep9_pack_12`): frozen
  BlockExecutor; в `VirtualRunConfig` НЕТ поля `execution_enabled`;
  публичный `ExecutiveBlockRegistry.register` требует
  `specification_registry`; граница валидации ядра не смещена
  (нулевая цена → InvalidEvent).

Зафиксированная граница (честно, ТЗ §4.3): definition из ОДНОГО
paramless-блока физически несобираема — `ParameterProfile.from_mapping`
запрещает пустой профиль параметров (parameter_profiles/model.py:217,
fail-closed). Минимальный собираемый контур использует ПРИНЯТЫЙ
fixture-контур HE-3 как носитель объявленных параметров (та же граница
зафиксирована принятыми HE-P3/HE-P5/HE-P7). НИ ОДНОГО нового
порога/условия/параметра не изобретено; торговая стратегия НЕ
изобреталась; полный HE-3 путь проверен ровно настолько, насколько
возможно через существующие публичные API и принятые fixtures.

## 8. Детерминизм (ТЗ §4.4)

* Повторное вычисление одного события — идентичные результаты
  (`test_hep9_cd_11`).
* Stateless сквозь события — независимые корректные классы
  (`test_hep9_cd_12`).
* Два полных прогона одного набора на свежих сборках — идентичные
  digests decision-журнала и всех слой-журналов (`test_hep9_pack_10`,
  `test_hep9_cd_44`) — доступный публичный digest-механизм журналов.
* ДВА свежих RuntimeInstance одной конфигурации на ОДНОМ И ТОМ ЖЕ
  BAR_CLOSED — ПОБИТОВО идентичные значения всех четырёх вычислений
  (repr-совпадение, `test_hep9_pack_11`).
* ГРАНИЦА (честно, ТЗ §4.4): HE-4 НЕ собирает сырые выходы всех
  BlockExecutor автоматически (results.py:291/:340-353 — MetricValue
  measured/unavailable/not_applicable/not_collected; граница HE-P2
  §8.4). Наблюдаемая видимость сырых значений —
  `EventProcessingResult.block_outputs` реального RuntimeInstance;
  никаких обещаний «автосохранения в Results» не даётся.

## 9. Консолидация owner catalog (ТЗ §5)

Изменён ТОЛЬКО `PRODUCTION_BLOCK_CATALOG.md` (+284/−6; удалённые
строки — шапка/§0/§4-абзац, намеренные обновления):

* Шапка: примечание HE-P7 (поставка `2c3edfa` каталог НЕ меняла —
  HE-P6 §7.12; mapping подготовлен в §11 её отчёта) и строка
  обновления HE-P9 (базовая линия `e1528a59`, ЯВНОЕ разрешение
  владельца ТЗ §0).
* §0: перечень 2 → 4 блоков; добавлены строки таблицы
  `volume_value` (HE-P7 → консолидация HE-P9) и `candle_direction`
  (HE-P9); примечание об истории перечня сохранено и дополнено.
* §4: чек-лист дополнен фактами HE-P7 (обязательства по volume_value
  выполнены поставкой HE-P7, запись каталога — консолидация HE-P9) и
  HE-P9 (шаги 4.1-4.5 для candle_direction).
* НОВЫЙ §7 `volume_value` (Часть B): mapping §7.1 — verbatim §11
  отчёта HE-P7; факт регистрации §7.2; семантика §7.3 (включая
  фиксацию сохранения `-0.0` как части принятого контракта HE-P7);
  test evidence §7.4 — 42 теста HE-P7; полный набор на поставке
  HE-P7: 440 passed (Linux, Python 3.11.6, pytest 9.2.0 — отчёт
  HE-P7 §8); владелец ОТДЕЛЬНО подтвердил 440 зелёных на
  Windows/Python 3.11 — зафиксировано КАК владельческое
  подтверждение, Linux-прогон НЕ выдаётся за Windows (ТЗ §5.1).
* НОВЫЙ §8 `candle_direction` (Часть B): mapping §8.1 — verbatim
  HE-P8 §8.10 с утверждёнными владельцем полями (family=momentum;
  purpose: геометрическая классификация знака close относительно
  open; 0.0 = точное равенство close == open = геометрия doji; НЕ
  торговое воздержание; usage_constraints = ровно 8 констрейнтов ТЗ
  §5.2); статус IMPLEMENTED, fixture=false, supported=false;
  `implementation_ref` ведёт к фактически существующему файлу и
  реальному `CANDLE_DIRECTION_EXECUTOR` (тест `test_hep9_cd_26`);
  семантика §8.3; test evidence §8.4 — прогоны HE-P9 на Linux
  (Python 3.11.18): 497 passed; Windows-проверка HE-P9 владельцем
  пока НЕ получена — поставка НЕ сопровождается утверждением
  «Windows проверен».
* §5 (bar_range) и §6 (candle_body) НЕ изменялись; записи/контракты
  прежних поставок сохранены.

Проверка строгой H2 mapping schema (ТЗ §5.3, §11 п.10): оба JSON-
mapping'а каталога распарсены программно — ровно 16 ключей
`_ENTRY_KEYS` (15 обязательных + optional `implementation_ref`),
dict-равенство с принятыми записями тестовых модулей
(`volume_value_spec_entry()` / `candle_direction_spec_entry()`), и
ОБА реально зарегистрированы в свежем
`BlockRegistry(allow_fixtures=False)` публичным API без ошибок
(status IMPLEMENTED, fixture False). `test evidence`, SHA-256 и
сведения об окружении — ТОЛЬКО в Части B (§7.4/§8.4), внутрь mapping
НЕ включены (запрет §1.1 каталога). `block_catalog_initial_v1.json`,
fixture-каталог, H2 source/model/registry НЕ изменялись;
`promote()` НЕ выполнялся (статусы остаются IMPLEMENTED;
`historical_engine_compatibility.supported=false`).

## 10. Дополнительный архитектурный аудит остальных записей H2 (ТЗ §6 — read-only)

Ревизия выполнена на базовой линии `e1528a59` чтением фактического
`block_catalog_initial_v1.json` (31 запись) и grep-проверками
runtime-кода. Выводы HE-P8 (§3.5/§5/§6/§7) ПЕРЕПРОВЕРЕНЫ и
ПОДТВЕРЖДЕНЫ; новых кандидатов категории A НЕ найдено.

### 10.1 Классификация всех 31 записей исходного H2 catalog. Четыре production computation blocks реализованы вне исходного H2 catalog и в этот подсчёт не входят; сам принятый каталог H.2 НЕ расширялся

| Категория | Записи | Вердикт |
| --- | --- | --- |
| **A. Реализуемы сейчас без новых owner decisions** | НЕТ | ни одной новой записи каталога это не касается: все single-bar кандидаты лежали ВНЕ каталога (candle_direction — реализован HE-P9; close_position — заблокирован решением) |
| **B. Требуют нового контракта или версии** | `sma`, `atr` | записи `stateful=false` + серийный вход `candles_ohlcv_closed` + `period` (int, minimum=1, **maximum=null** — перепроверено) реализацию блокируют: stateful-исполнитель под ними отклоняется ядром (blocks.py:170-175), promote требует побитового совпадения контракта (registry.py:76); механизм истории у исполнителя отсутствует (`BlockExecutionContext` не содержит RuntimeState/last_bar; `required_history_hint` — мёртвая метаданные, читателей в runtime НЕТ — grep подтверждён на текущей базовой линии). Путь — только НОВАЯ версия/запись с полным владельческим пакетом решений (HE-P8 §6.6: stateful-контракт, верхняя граница period, прогрев, алгоритм суммирования/TR-агрегата, reset) |
| **C. Требуют истории/состояния и отдельного архитектурного решения** | 14 серийных оконных: `ema`, `ma_slope`, `trend_structure`, `macd`, `rsi`, `roc`, `stochastic`, `bollinger`, `bb_width`, `donchian`, `local_high_low`, `relative_volume`, `obv`, `turnover` | та же блокировка «серия vs поток», что B; ни один не является single-bar переменной; состояние возможно ТОЛЬКО через собственное state-состояние блока (JSON-safe, O(размер) на каждое событие); неограниченный размер состояния при maximum=null — документированный риск |
| **D. Торговая логика / логическая композиция — НЕ computation blocks** | `adx_regime` (stateful=True; параметры `adx_period`, `trend_threshold`, `hysteresis_candles` — ЯВНЫЕ ПОРОГИ); 5 × `entry_confirmation` (`and_group`, `or_group`, `mandatory_set`, `entry_veto`, `close_candle_confirmation` — inputs=[], композиция решений, территория DecisionEngine с Клини-логикой); 7 × `position_management_exit` (`initial_stop`, `fixed_target`, `atr_stop`, `trailing_stop`, `break_even`, `partial_close`, `time_exit` — стопы/цели/выходы); 2 × `risk_declaration` (`risk_per_trade`, `exposure_limit` — декларации риск-бюджета) | перепроверено HE-P8 §3.5; не превращать в вычислители без отдельного владельческого решения |

### 10.2 Перепроверка обязательных выводов HE-P8 (ТЗ §6)

1. **CLOSE_POSITION** — НЕ реализован. `close_position` свободен в
   каталоге (проверено), но семантика легального бара `high == low`
   (0/0) требует отдельного решения владельца (три варианта HE-P8
   §5: None-выход / фиксированное значение / fail-closed;
   рекомендация HE-P4/HE-P8 — вариант (а), выбор НЕ принимался).
2. **SMA/ATR** — НЕ тронуты: существующие записи H2 v1 НЕ дают права
   молча менять их stateful/series semantics (перепроверено §10.1 B).
3. **ADX regime, entry confirmation, position management, risk
   declaration** — НЕ превращены в вычислители (категория D).
4. `family` не имеет функциональных читателей в
   `strategy_runtime/` и `decision_engine/` (grep подтверждён) —
   чистые метаданные; `required_history_hint` читателей в runtime не
   имеет (grep подтверждён).

### 10.3 Новые кандидаты (для СЛЕДУЮЩЕГО этапа; в этой поставке НЕ реализованы)

Единственный однозначный кандидат следующего шага — **`close_position`
= (close − low) / (high − low)`** (нормированное положение закрытия
[0,1]; block_id свободен; stateless; без параметров; hint=0) —
ЗАБЛОКИРОВАН ровно одним решением владельца о поведении при
`high == low`. Проект контракта и тест-матрица — HE-P8 §5/§8 (по
шаблону); в этой поставке НЕ реализован (ТЗ §6). Дополнительные
гипотетические single-bar кандидаты вне каталога (декомпозиция теней
`high - max(open, close)` / `min(open, close) - low`; середина
диапазона `(high + low) / 2`; body/range ratio `candle_body /
bar_range`) — block_id свободны, формулы однозначны и stateless, НО
очерёдность дисциплинируется принятыми аудитами (HE-P8 §3.5): они НЕ
рекомендуются к реализации без отдельного владельческого решения об
очерёдности; здесь только фиксация факта «block_id свободен»
(проверено по 31 записи: `upper_wick`, `lower_wick`, `range_midpoint`,
`body_ratio` — свободны).

## 11. Команды и точные результаты тестирования (ТЗ §8)

Окружение (точное, честное):

* Python: **3.11.18** (CPython; `main, Dec 1 2026, 15:54:26 [Clang
  23.1.3]`) — Linux-эквивалент владельческой команды `py -3.11`
  (`python -m pytest` через venv 3.11);
* Платформа: **Linux** (`Linux-5.10.134-013.15.kangaroo.al8.x86_64-
  x86_64-with-glibc2.41`), x86_64;
* pytest: **9.2.0**;
* РЕЗУЛЬТАТЫ ПОЛУЧЕНЫ НА LINUX и НЕ выдаются за Windows-проверку.
  Windows-проверка владельца для HE-P9 НЕ выполнялась; для базовой
  линии HE-P7 владельцем подтверждены 440 зелёных на
  Windows/Python 3.11 (зафиксировано в каталоге §7.4).

Команды и результаты (ТЗ §8):

| Команда (Linux-эквивалент `py -3.11 -m pytest ...`) | Результат |
| --- | --- |
| `python -m pytest historical_engine/tests -q` | **497 passed** in 8.48s (0 failed, 0 skipped) |
| `python -m pytest historical_engine/tests -q` (повторный прогон) | **497 passed** in 8.48s |
| `python -m pytest Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests -q` | **150 passed** in 1.71s |
| `python -m pytest Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests -q` | **159 passed, 1 skipped** in 0.91s |
| фокусированный набор: `python -m pytest historical_engine/tests/test_hep1_production_blocks.py historical_engine/tests/test_hep3_bar_range.py historical_engine/tests/test_hep5_candle_body.py historical_engine/tests/test_hep7_volume_value.py historical_engine/tests/test_hep9_candle_direction.py historical_engine/tests/test_hep9_computation_pack.py -q` | **191 passed** in 3.07s |

Состав: 21 (hep1) + 32 (hep3) + 39 (hep5) + 42 (hep7) + 45 (hep9_cd)
+ 12 (hep9_pack) = 191.

Сопоставление с базовой линией: на чистой базовой линии `e1528a59`
полный набор = **440 passed** (зафиксирован перед началом работы;
совпадает с принятым итогом HE-P7), H.3 = 150 passed, H.2 =
159 passed + 1 skipped; после HE-P9 = **497 passed** = 440 + 57 новых
тестов HE-P9 (45 + 12). Отказов нет; ничего не подавлено; skip в H.2
— существующий штатный пропуск принятого набора (присутствовал на
базовой линии); никаких skip/xfail/удалений старых тестов или
подавления исключений ради зелёного отчёта не вводилось.

## 12. SHA-256 изменённых и новых файлов (ТЗ §11 п.13)

| Файл | Статус | SHA-256 |
| --- | --- | --- |
| `historical_engine/production_blocks/candle_direction.py` | создан | `08425d922c4d97ab8eee89fab935fe8fc87b4fd87cb226a429a7996fd477bfdc` |
| `historical_engine/tests/test_hep9_candle_direction.py` | создан | `b185fa75a6db93e2478ae7c2d87aa2b6251d6484a913225574af9cabe7febbaa` |
| `historical_engine/tests/test_hep9_computation_pack.py` | создан | `02a7412da7b56af5b0f5f5134d30b6e8e376c9231a35f61836aad54739f6fd32` |
| `historical_engine/tests/test_hep1_production_blocks.py` | изменён (было `caa1f1420d75b078d0a234d7a2f1f3cefc907e437dd5c6381d93a2d2200d8e95` — совпадает с финальной версией HE-P7 в базовой линии) | `22ae0990fe51e510db5a01d05dcf379b50b67038f16801453d3b068948abe9a5` |
| `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/PRODUCTION_BLOCK_CATALOG.md` | изменён (было `0694d62b6ea3a54063874a84e3ddb39fbaf62349f662b6f5b98222a6783af462`) | `85e78949a42e4226b5c0dbafd428d0e5472140f2c98241c71d08a1ca11161376` |
| `historical_engine/HE_P9_IMPLEMENTATION_REPORT.md` | создан — этот файл | фиксируется содержимым; SHA-256 приводится в сопроводительном сообщении поставки (файл не может содержать собственную сумму) |

## 13. Проверка отсутствия изменений защищённых файлов (ТЗ §9)

`git status --porcelain` (после работы) содержит ТОЛЬКО шесть
разрешённых путей (§3). НЕТ изменений: HE-1…HE-4; HE-P1…HE-P8
(кроме прямо разрешённого структурного теста HE-P1);
`bar_range.py`; `candle_body.py`; `volume_value.py`; их
индивидуальные тесты и отчёты; `registration.py`;
`production_blocks/__init__.py`; H2 source/catalog/registry/model;
`block_catalog_initial_v1.json`; fixture-каталог; H3 runtime;
H4–H7.5; H7.6/R2–R8; стратегии/профили/пороги/фильтры;
DecisionEngine; SignalInterpreter; RiskGate; VirtualPosition;
VirtualExecution; broker/execution modules.

Проверки режима (ТЗ §0.2/§9): `execution_enabled=False` сохранён
(`integration.execution_enabled is False` в test_hep9_pack_09/
test_hep9_cd_43; поле в `VirtualRunConfig` физически отсутствует —
test_hep9_pack_12); VirtualOrder/VirtualFill НЕ создавались
(`order_count == 0`, `fill_count == 0`, только
`order_not_created`/`EXECUTION_NOT_PERMITTED`); PnL/прибыльность/
оптимизация отсутствуют; поведение BAR_RANGE не изменено (32 теста
зелёные без правок), CANDLE_BODY — 39 тестов зелёные, VOLUME_VALUE —
42 теста зелёные; AuditCoordinator RECONCILED (test_hep9_pack_09);
при импорте production-модулей никакие реестры не создаются и никакая
регистрация не выполняется (AST-правила HE-P1).

## 14. Известные ограничения (честно, ТЗ §11 п.15)

* **HE-4 не собирает сырые значения production-блоков автоматически**
  (граница как у bar_range/candle_body/volume_value, HE-P2 §8.4).
  Наблюдаемая видимость — `EventProcessingResult.block_outputs`
  реального RuntimeInstance (test_hep9_pack_08, test_hep9_cd_40).
* **Definition из одного paramless-блока несобираема**
  (`ParameterProfile.from_mapping` запрещает пустой профиль,
  fail-closed): интеграционный контур использует ПРИНЯТЫЙ
  fixture-контур HE-3 как носитель объявленных параметров (та же
  граница в принятых HE-P3/HE-P5/HE-P7); новых порогов/условий/
  параметров не изобретено.
* **Содержимое `implementation_ref` не сверяется ядром при
  регистрации** (model.py:312-315 — только строка ≤256): обнаружение
  неверной ссылки — процедурой резолюции владельца
  (test_hep9_cd_26/36, test_hep9_pack_07); изменение ядра НЕ входит
  в скоуп.
* **Result-guard ветка недостижима через ЛЮБОЙ вход** (сильнее
  прецедентов): формула присваивает только литералы; проверено
  sweep'ом домена 17×17 на синтетическом носителе (test_hep9_cd_16);
  NaN-семантика сравнения (NaN уходит в ветку else) задокументирована
  и НЕ выдаётся за достижимый вход — upstream отклоняет
  InvalidEvent (test_hep9_cd_17).
* **`historical_engine_compatibility.supported=false`** — promote на
  TESTED/ENGINE_SUPPORTED (включая engine endorsement) — отдельное
  решение владельца; `promote()` в этой поставке НЕ выполнялся.
* **Windows-проверка HE-P9 владельцем не выполнена** — все прогоны
  этой поставки честно помечены Linux (Python 3.11.18); базовая
  линия 440 подтверждена владельцем на Windows/Python 3.11 для HE-P7.
* **CLOSE_POSITION остаётся заблокирован** решением владельца о
  `high == low`; SMA/ATR — пакетом решений HE-P8 §6.6; категория D —
  вне скоупа computation blocks (§10 настоящего отчёта).
* Автоматическая сборка сырых значений production-блоков HE-4,
  любые пороги/условия поверх `candle_direction`, любые изменения
  protected surface — вне скоупа HE-P9 (ТЗ §9).

## 15. Заявление о неизменности и завершённости (ТЗ §15)

* Реализована детерминированная ВЫЧИСЛЯЕМАЯ переменная
  `candle_direction@1.0.0` (точная геометрическая классификация знака
  close относительно open; `0.0` — геометрия doji) через существующие
  публичные API H.2/H.3; торговая логика, сигналы BUY/SELL, пороги,
  epsilon/допуски, фильтры, сравнения с прошлыми барами, состояние,
  параметры, оптимизация, расчёты прибыльности и PnL — ОТСУТСТВУЮТ.
* Четырёхблочный вычислительный пакет (bar_range, candle_body,
  volume_value, candle_direction) проверен как СОГЛАСОВАННАЯ основа:
  единый BAR_CLOSED, независимые выходы, совместная регистрация через
  существующие H2/H3 API, реальный RuntimeInstance, сквозной HE-3
  smoke, детерминизм.
* Владельческий каталог содержит корректные записи VOLUME_VALUE и
  CANDLE_DIRECTION (ровно 16 ключей H.2; evidence вне mapping);
  структурные AST-тесты сохраняют fail-closed ограничения (ровно
  шесть файлов; любой седьмой — отказ).
* Полный регресс без новых ошибок: 497 passed (0 failed) +
  H.3 150 passed + H.2 159 passed/1 skipped (штатный).
* Все SHA-256 и diff проверены; ZIP содержит ровно шесть разрешённых
  файлов и извлекается непосредственно в корень репозитория.
* Инварианты проекта неизменны: READ ONLY DATA / RESEARCH ONLY /
  VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY / NO BROKER
  EXECUTION / NO AUTOMATIC EXECUTION ACTIVATION; `execution_enabled`
  не включался; VirtualOrder/VirtualFill не создавались.
* Git: commit/push/PR/merge не выполнялись; история не изменялась.
* Границы, перечисленные в §14, остаются открытыми и НЕ
  интерпретируются как «полностью готово» в их части.
