# HE-P7 IMPLEMENTATION REPORT — THIRD PRODUCTION BLOCK: VOLUME_VALUE

# SAMSUNG V4 CORE — HISTORICAL ENGINE — TASK HE-P7-IMPLEMENTATION

Отчёт о реализации ТРЕТЬЕГО НАСТОЯЩЕГО production BlockExecutor:
`VOLUME_VALUE = float(bar["volume"])` — детерминированная вычисляемая
переменная (сырой заявленный объём свечи), открывающая адресуемость
исходного объёма для будущих condition bindings, по нормативному
контракту принятого аудита HE-P6 (§7.1–7.13).
НЕ относительный объём, НЕ средний объём, НЕ нормализация/масштабирование,
НЕ сравнение с предыдущими свечами, НЕ порог/фильтр, НЕ сигнал,
НЕ BUY/SELL, НЕ торговая стратегия.

---

## 1. Резюме

* Реализован третий production `BlockExecutor` — `VOLUME_VALUE_EXECUTOR`
  в новом модуле `historical_engine/production_blocks/volume_value.py`:
  stateless, только текущий `BAR_CLOSED`, формула ровно по ТЗ HE-P7 §5
  (HE-P6 §7.5) — `value = float(context.event.payload["bar"]["volume"])`.
* Числовая семантика passthrough сохранена без преобразований:
  `0.0` валиден (guard НЕ использует `value <= 0`), `-0.0` сохраняется
  побитово (проверено `math.copysign` и end-to-end через реальный
  RuntimeInstance), subnormal `5e-324` сохраняется, большие конечные
  значения (`1e308`, DBL_MAX) сохраняются, целые payload дают штатное
  преобразование `float()` (int ≥ 2^53 — документированное округление
  САМОГО преобразования, не блока).
* Спецификация зарегистрирована в реальном владельческом
  `BlockRegistry(allow_fixtures=False)` публичным `register(mapping)` —
  запись ровно 16 ключей `_ENTRY_KEYS`, формат HE-P6 §7.10 verbatim
  (без test evidence и любых посторонних полей).
* Исполнитель зарегистрирован публичной обвязкой HE-P1
  `register_production_executors` → `ExecutiveBlockRegistry.register`
  (fail-closed цепочка blocks.py:130-198); НИКАКИХ альтернативных
  реестров.
* Сквозной smoke через HE-3 с владельческими реестрами: DELIVERED 8/8,
  инварианты режима сохранены (исполнение выключено, ноль ордеров/
  fills, аудит RECONCILED).
* Полный набор `historical_engine/tests` ЗЕЛЁНЫЙ: **440 passed**,
  0 failed (= 398 на чистой базовой линии + 42 новых теста HE-P7).
* Структурные тесты HE-P1 расширены ТОЛЬКО утверждёнными перечнями
  (§7.5 ТЗ): инвентаризация — РОВНО ПЯТЬ файлов, именностное разрешение
  деклараций дополнено ТОЛЬКО `VOLUME_VALUE_EXECUTOR` (только
  `volume_value.py`); allowlist импортов НЕ расширялся; ЛЮБОЙ шестой
  python-модуль по-прежнему отвергается; все прежние проверки
  HE-P1/HE-P3-A1/HE-P5 сохранены без ослабления.
* Каталог владельца `PRODUCTION_BLOCK_CATALOG.md` на этом этапе
  НЕ изменялся (намеренное ограничение ТЗ HE-P7 §3/§8: запись в
  owner catalog выполняется отдельным шагом ПОСЛЕ аудита и принятия,
  HE-P6 §7.12). Точный фрагмент будущей записи подготовлен в §11
  настоящего отчёта.

## 2. Базовая и финальная линии

* Репозиторий: `cristal-hub/Samsung-V4-CORE`, ветка `main`.
* Требуемая базовая линия ТЗ: `925a81247345817866f98d7211e9d9fcc6ca1812`.
* Верификация перед работой: `git rev-parse HEAD` →
  `925a81247345817866f98d7211e9d9fcc6ca1812` (СОВПАДАЕТ с ТЗ);
  `git status --short` — чистое дерево (без локальных модификаций).
* Финальное состояние: то же дерево + ровно перечисленные в §3
  изменения (commit/push/PR/merge НЕ выполнялись — ТЗ §11).
* Принятые этапы, относительно которых выполнялась работа (все входят
  в базовую линию): HE-1…HE-4 + HE-4-A; HE-P1 foundation;
  HE-P3 `bar_range`; HE-P3-A1; HE-P4 аудит; HE-P5 `candle_body`;
  HE-P6 аудит (нормативный источник контракта VOLUME_VALUE);
  PRODUCTION_BLOCK_CATALOG.md с записью `candle_body`.

## 3. Изменённые пути (точный перечень)

Созданы:

1. `historical_engine/production_blocks/volume_value.py` —
   `VOLUME_VALUE_EXECUTOR` (150 строк);
2. `historical_engine/tests/test_hep7_volume_value.py` — 42 теста
   (1343 строки);
3. `historical_engine/HE_P7_IMPLEMENTATION_REPORT.md` — этот отчёт.

Изменены:

4. `historical_engine/tests/test_hep1_production_blocks.py`
   (+106/−52) — только точечное расширение утверждённых перечней по
   §7.5 ТЗ: инвентаризация 4→5 файлов; именностная карта деклараций
   дополнена `volume_value.py`; правило прямой конструкции
   `BlockExecutor(...)` распространено на третью декларацию;
   регрессии T16–T21 обновлены (без ослабления; allowlist НЕ расширен).

Другие файлы НЕ изменялись — в частности:
`bar_range.py`, `candle_body.py`, `registration.py`,
`production_blocks/__init__.py` (пакет не требует изменений точки
подключения: модуль импортируется напрямую), HE1–HE4, HE-P1–HE-P6,
H2–H7.5, H7.6/R2–R8, стратегии/DecisionEngine/SignalInterpreter/
RiskGate/VirtualPosition/VirtualExecution,
`block_catalog_initial_v1.json`, fixture-каталог,
`PRODUCTION_BLOCK_CATALOG.md`.

`git status --porcelain` / `git diff --name-status` перед упаковкой
(ТЗ §11):

```
M  historical_engine/tests/test_hep1_production_blocks.py
?? historical_engine/production_blocks/volume_value.py
?? historical_engine/tests/test_hep7_volume_value.py
(+ новый historical_engine/HE_P7_IMPLEMENTATION_REPORT.md)
```

Никакие другие файлы не изменялись (проверка §9).

## 4. Контракт и формула (ТЗ HE-P7 §4; HE-P6 §7.1–7.7; НЕ переосмыслены)

| Поле | Значение |
| --- | --- |
| block_id | `volume_value` |
| block_version | `1.0.0` |
| contract_version | `block_contract_v1` (уровень записи H.2) |
| family | `volume` (уровень записи H.2) |
| outputs | `("volume_value",)` — ровно один |
| param_names | `()`; `param_specs = []` |
| stateful | `False`; `initial_state` отсутствует; `make_initial_state()` → `{}` |
| required_history_hint | `0` (уровень записи H.2); `state_requirements = []` |
| status / fixture | `IMPLEMENTED` / `False` |
| implementation_ref | `historical_engine/production_blocks/volume_value.py::VOLUME_VALUE_EXECUTOR` |
| Вход | только `RuntimeEventType.BAR_CLOSED`; читается `context.event.payload["bar"]`; используется ТОЛЬКО `volume` (`is_complete`/event_time/FIGI не ожидаются и не читаются) |

Формула — ровно одна:

```
value = float(context.event.payload["bar"]["volume"])
```

Возврат — ровно `{"volume_value": value}`; результат преобразования
`float()` сохраняется БЕЗ дополнительных преобразований: без
округлений, масштабирования, процентов, единиц измерения; без
относительных/оконных семантик (`relative_volume`/`obv`/`turnover`
остаются отдельными SPECIFIED контрактами); без порогов, сравнений с
историей и средними; без параметров, скрытого состояния, lookback;
без I/O, файловой системы, сети, часов, случайности, окружения,
subprocess, брокеров.

### 4.1 Числовые крайние случаи (ТЗ HE-P7 §5; HE-P6 §7.7)

| Вход (валидован ядром) | Результат | Доказательство |
| --- | --- | --- |
| `1000.0` | `1000.0` (float) | test_hep7_01 |
| `0.0` | `0.0` — нулевой объём валиден | test_hep7_02 |
| `-0.0` | `-0.0`, знак нуля сохранён (НЕ нормализуется) | test_hep7_03 (`math.copysign`), test_hep7_37 (end-to-end через RuntimeInstance) |
| `5e-324` (subnormal) | `5e-324` сохранён | test_hep7_04, test_hep7_08 |
| `1e308` / DBL_MAX | `1e308` / `1.7976931348623157e308` — без переполнения | test_hep7_05 |
| int `170` | `170.0` (float) | test_hep7_06 |
| int `2**53 + 1` | `9007199254740992.0` — обычное преобразование Python `float()` (округление ПРЕОБРАЗОВАНИЯ, документировано HE-P6 §4.3; блок округлений НЕ добавляет) | test_hep7_07 |
| набор из 9 входов | `repr(выход) == repr(float(вход))` — побитовая идентичность passthrough | test_hep7_08 |

Guard (ТЗ HE-P7 §5; HE-P6 §7.6.2, зеркален принятому guard'у HE-P2
§4.4 в `bar_range.py` / HE-P5 в `candle_body.py`):

```
if not math.isfinite(value) or value < 0.0:
    raise BlockExecutionError(...)
```

ВАЖНО: используется `value < 0.0`, НЕ `value <= 0` — нулевой объём
(включая `-0.0`) guard НЕ отвергает (`value < 0.0` ложно для `-0.0`
— фиксированное документированное поведение HE-P6 §7.6.2). Обе ветки
guard'а недостижимы через валидированный вход ядра (payload
BAR_CLOSED валидируется дважды до исполнителя) — это задокументировано
в модуле и в тестах (test_hep7_10 — оборона в глубину на
синтетическом носителе). Никакого «защитного фреймворка» не введено —
ровно один guard + ТРЕБУЕМАЯ проверка типа события.

### 4.2 Event guard (ТЗ HE-P7 §6)

```
if context.event.event_type is not RuntimeEventType.BAR_CLOSED:
    raise BlockExecutionError("volume_value: событие <TYPE> не является "
                              "BAR_CLOSED; ...")
```

Не-`BAR_CLOSED` события НЕ интерпретируются как свечи: проверено
напрямую (test_hep7_19: `SESSION_STARTED`/`MARKET_DATA_UPDATE`/
`RESET_REQUESTED` через штатный конструктор) и через реальное ядро
(test_hep7_20: `SESSION_STARTED` → `BlockExecutionError`; `state_version`
не меняется; статус ACTIVE; валидированный `BAR_CLOSED` доставляется
после отказа — поток не «отравлен»). Поведение RuntimeInstance НЕ
менялось.

### 4.3 Граница валидации (честно, ТЗ HE-P7 §5)

Bool/NaN/Inf/отрицательный/строковый объём отвергаются UPSTREAM
штатным конструктором `RuntimeEvent` (`events.py:160-168`,
`InvalidEvent`) — эти входы НЕ выдаются за достижимые входы
исполнителя (test_hep7_11). Guard исполнителя — оборона в глубину,
единственная числовая проверка на уровне исполнителя.

## 5. Регистрация H.2/H.3 (фактические доказательства)

Регистрационный путь (публичные API, без параллельных реестров):

1. **H.2 спецификация**: `BlockRegistry(allow_fixtures=False)` +
   `register(mapping)` — mapping ровно 16 ключей `_ENTRY_KEYS`
   (15 обязательных + опциональный `implementation_ref`; статус
   `IMPLEMENTED` требует его — model.py:319-325), формат HE-P6 §7.10
   verbatim. Test evidence и владельческая метаинформация в mapping
   НЕ передаются (unknown keys fail-closed — `check_unknown_keys`).
2. **H.3 исполнитель**: `register_production_executors(
   (VOLUME_VALUE_EXECUTOR,), executive_registry=...,
   specification_registry=...)` — обвязка HE-P1 делегирует публичный
   `ExecutiveBlockRegistry.register`; fail-closed цепочка
   blocks.py:130-198 (существование записи, статус, stateful,
   outputs, param_names, повторная регистрация) выполняется ЯДРОМ.

Что именно доказано тестами (ТЗ HE-P7 §7.3):

* корректная пара запись+executor регистрируется; `require()` возвращает
  ИМЕННО переданный экземпляр; `registered_keys() == (("volume_value",
  "1.0.0"),)` (test_hep7_21);
* `implementation_ref` разрешается в РЕАЛЬНЫЙ модуль и ТОТ ЖЕ объект
  (test_hep7_22, прецедент test_hep5_20/test_hep3_26);
* негативные ветки: неизвестный block_id → UnsupportedBlock
  (test_hep7_23); несовпадение версии → UnsupportedBlock
  (test_hep7_24); SPECIFIED → UnsupportedBlock (test_hep7_25);
  fixture=true в рабочем реестре → RegistryError (test_hep7_26);
  повторная регистрация → ExecutiveBlockRegistrationError, «тихой»
  замены нет (test_hep7_27); лишний output → отказ регистрации
  (test_hep7_28); stateful-несовпадение → отказ (test_hep7_29);
  лишний param_names → отказ (test_hep7_30); REGISTERED без
  implementation_ref → UnsupportedBlock (test_hep7_31); НЕВЕРНЫЙ
  implementation_ref (указывает на `candle_body.py::CANDLE_BODY_EXECUTOR`)
  обнаружен процедурой резолюции владельца (test_hep7_32);
* `block_catalog_initial_v1.json` и fixture-каталог НЕ изменялись;
  альтернативный registry НЕ создавался.

## 6. Runtime-интеграция: что именно проверено (ТЗ HE-P7 §7.4)

* **Реальный RuntimeInstance** (публичный путь
  RuntimeManager.create_instance → initialize → start) + `BAR_CLOSED`:
  результат появляется в `EventProcessingResult.block_outputs[
  "volume_value_r1"] == {"volume_value": 1000.0}` (первое событие) и
  `{"volume_value": 2500.75}` (второе); `state_version_after` монотонна
  (2 → 3); статус ACTIVE; fixture-контуры исполняются штатно рядом
  (test_hep7_36). ГРАНИЦА (честно, ТЗ HE-P7 §7): HE-4 НЕ собирает
  сырое значение `volume_value` автоматически — видимость результата
  именно `block_outputs` RuntimeInstance.
* **`-0.0` end-to-end** (test_hep7_37): реальный RuntimeInstance +
  событие с `volume=-0.0` → `block_outputs` содержит ровно `-0.0`
  (`math.copysign` → `-1.0`, `repr == "-0.0"`) — ядро не нормализует
  знак нуля (`jsonable_copy` сохраняет скаляры as-is).
* **Постороннее событие в реальном ядре** (test_hep7_20): см. §4.2.
* **Транзакционность** (test_hep7_33-35): лишний output /
  stateless-next_state / программное исключение → отказ ядра
  (instance.py:621-668) без частичного изменения состояния; повторная
  доставка того же event_id возможна (не DuplicateEvent).
* **Профиль** (test_hep7_38/39): param_names=() параметров не требует
  (привязок `volume_value_r1.*` в принятом профиле нет; executor
  получает `params == {}`); необъявленный параметр профиля →
  ProfileError — лишних параметров profile НЕ получает.
* **Сквозной HE-3 smoke** (test_hep7_40): `VirtualRunConfig` с
  владельческими реестрами (fixture-каталог принятого контура +
  production-запись `volume_value`); DELIVERED 8/8;
  `integration.execution_enabled is False`; ноль ордеров/fills;
  только `order_not_created`/`EXECUTION_NOT_PERMITTED`; аудит
  RECONCILED. Виртуальные ордера/fills: `order_count == 0`,
  `fill_count == 0`, `pending_orders() == ()`; `order_created`/
  `fill_created`/`fill_applied` в журнале отсутствуют.
* **Детерминизм** (test_hep7_41): два полных прогона — идентичные
  digests decision-журнала и всех слой-журналов.

Зафиксированная граница (честно, ТЗ §7.4): definition из ОДНОГО
paramless-блока физически несобираема — `ParameterProfile.from_mapping`
запрещает пустой профиль параметров (parameter_profiles/model.py:217,
fail-closed). Поэтому минимальный собираемый контур использует ПРИНЯТЫЙ
fixture-контур HE-3 как носитель объявленных параметров (та же граница
зафиксирована и принятыми поставками HE-P3/HE-P5). НИ ОДНОГО нового
порога/условия/параметра не изобретено; торговая стратегия для
прохождения интеграции НЕ изобреталась; полный HE-3 путь проверен
ровно настолько, насколько возможно через существующие публичные API и
принятые fixtures.

## 7. AST-границы (результаты; ТЗ HE-P7 §7.5)

Модуль `volume_value.py` (test_hep7_42):

* импорт-корни: `{math, strategy_runtime}` — ровно allowlist
  (`strategy_runtime.events` даёт корень `strategy_runtime`);
  пересечение с запрещённым набором (торговые/исполнительные/аудит
  слои, os/sys/json/random/сеть/время/ФС/процессы) — пусто;
* классы: НЕТ (экземпляр frozen dataclass, подклассов нет);
* переменные уровня модуля: ровно `{__all__, VOLUME_VALUE_EXECUTOR}`;
* функции уровня модуля: ровно `{_volume_value_execute}`;
* запрещённые вызовы (open/eval/exec/compile/input/__import__;
  now/utcnow/time/random/uuid4/urlopen/system/popen/getenv/environ):
  НЕТ; никакой автоматической регистрации при импорте.

Пакет в целом (обновлённые структурные тесты HE-P1; ТЗ HE-P7 §7.5):

* инвентаризация — РОВНО ПЯТЬ утверждённых файлов
  (`__init__.py`, `registration.py`, `bar_range.py`, `candle_body.py`,
  `volume_value.py`); ЛЮБОЙ шестой модуль и удаление утверждённого —
  отказ (test_hep1_16, test_hep1_21; пятый файл НЕ создал
  wildcard-разрешения);
* все ПЯТЬ модулей инспектируются ТЕМИ ЖЕ пофайловыми правилами;
  `volume_value.py` — реально (нарушения в копии исходника отвергаются
  ТЕМ ЖЕ правилом) (test_hep1_17);
* allowlist импортов НЕ расширялся HE-P7 (math уже разрешён
  HE-P3-A1) — точный состав allowlist зафиксирован утверждением
  (test_hep1_18);
* именностные декларации: `BAR_RANGE_EXECUTOR` — только bar_range.py;
  `CANDLE_BODY_EXECUTOR` — только candle_body.py;
  `VOLUME_VALUE_EXECUTOR` — только volume_value.py; все три — ТОЛЬКО
  прямая конструкция `BlockExecutor(...)` (frozen dataclass), а не
  реестр/не контейнер; runtime-доказательство frozen всех трёх
  экземпляров (test_hep1_19); посторонние глобалы в любом из пяти
  файлов и «перетекание» разрешённых деклараций между файлами — отказ
  (test_hep1_20; добавлены негативные случаи volume_value.py);
* все прежние проверки HE-P1/HE-P3-A1/HE-P5 сохранены без ослабления:
  T01–T15 не изменялись; T11/T12/T16–T21 расширены только перечнями.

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

Команды и результаты (ТЗ §10):

| Команда | Результат |
| --- | --- |
| `python3.11 -m pytest historical_engine/tests -q` | **440 passed** in 6.98s (0 failed, 0 skipped; повторный прогон — 440 passed in 7.04s) |
| `python3.11 -m pytest historical_engine/tests/test_hep1_production_blocks.py historical_engine/tests/test_hep3_bar_range.py historical_engine/tests/test_hep5_candle_body.py historical_engine/tests/test_hep7_volume_value.py -q` | **134 passed** in 2.01s (0 failed, 0 skipped) |
| `python3.11 -m pytest Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests -q` (зависимые контрактные проверки H.3) | **150 passed** in 1.69s |
| `python3.11 -m pytest Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests -q` (зависимые контрактные проверки H.2) | **159 passed, 1 skipped** in 0.95s |

Состав фокусированного набора: test_hep1 21 + test_hep3 32 +
test_hep5 39 + test_hep7 42 = 134.

Сопоставление с базовой линией: на чистой базовой линии `925a8124`
полный набор = **398 passed** (зафиксировано перед началом работы);
после HE-P7 = **440 passed** = 398 + 42 новых тестов HE-P7. Отказов
нет; ничего не подавлено; посторонние тесты не изменялись. Skip в H.2
— существующий штатный пропуск принятого набора (присутствовал на
базовой линии). Новые тесты HE-P7: 42 (`test_hep7_01` …
`test_hep7_42`), все зелёные; тесты для «зелёного отчёта» не
подгонялись.

## 9. Проверка отсутствия изменений защищённых файлов

`git status --porcelain` (после работы) содержит ТОЛЬКО:

```
M  historical_engine/tests/test_hep1_production_blocks.py  (разрешено ТЗ §3.4)
?? historical_engine/production_blocks/volume_value.py     (разрешено ТЗ §3.1)
?? historical_engine/tests/test_hep7_volume_value.py       (разрешено ТЗ §3.2)
?? historical_engine/HE_P7_IMPLEMENTATION_REPORT.md        (разрешено ТЗ §3.3)
```

НЕТ изменений: `bar_range.py` и его контракт; `candle_body.py` и его
контракт; `registration.py`; `production_blocks/__init__.py`;
HE-P1–HE-P6 (реализации, тесты, отчёты, аудиты, спеки);
`block_catalog_initial_v1.json`; fixture-каталог;
**`PRODUCTION_BLOCK_CATALOG.md` (НЕ изменялся — ТЗ §3/§8)**;
HE-1…HE-4; H2–H7.5; H7.6/R2–R8; strategy/profile/threshold/filter/
risk/execution/broker-кода; DecisionEngine/SignalInterpreter/
RiskGate/VirtualPosition/VirtualExecution.

Проверки режима (ТЗ §9): `execution_enabled=False` сохранён
(`integration.execution_enabled is False` в test_hep7_40; поле в
`VirtualRunConfig` физически отсутствует); VirtualOrder/VirtualFill НЕ
создавались (`order_count == 0`, `fill_count == 0`, только
`order_not_created`/`EXECUTION_NOT_PERMITTED`); PnL/прибыльность/
оптимизация отсутствуют; поведение BAR_RANGE не изменено (его 32 теста
зелёные без правок); поведение CANDLE_BODY не изменено (его 39 тестов
зелёные без правок); AuditCoordinator RECONCILED (test_hep7_40).

## 10. SHA-256 созданных и изменённых файлов

| Файл | Статус | SHA-256 |
| --- | --- | --- |
| `historical_engine/production_blocks/volume_value.py` | создан | `ef1b4827c6ecd1e09729409a9d1f0b227ed87398b07896d0e71c1ed8bee9a045` |
| `historical_engine/tests/test_hep7_volume_value.py` | создан | `98ead3b0cdd3b8cc4e048488681bd36466e102ea7c01c25ea9d73a30d3ede673` |
| `historical_engine/tests/test_hep1_production_blocks.py` | изменён (было `6d9ea18d82bcf4d18e6722c9b66a2688d9177d6444ea00dfe1ecc06ed0b44026` — совпадает с финальной версией HE-P5 в базовой линии) | `caa1f1420d75b078d0a234d7a2f1f3cefc907e437dd5c6381d93a2d2200d8e95` |
| `historical_engine/HE_P7_IMPLEMENTATION_REPORT.md` | создан — этот файл | фиксируется содержимым; SHA-256 приводится в сопроводительном сообщении поставки (файл не может содержать собственную сумму) |

## 11. Подготовленный owner catalog mapping (HE-P6 §7.10; HE-P7 §8)

Каталог `PRODUCTION_BLOCK_CATALOG.md` в этой поставке НЕ изменяется
(ТЗ §3/§8; HE-P6 §7.12: запись в owner catalog — ОТДЕЛЬНЫЙ шаг
владельца ПОСЛЕ аудита и принятия реализации). Ниже — точный фрагмент
будущей записи (формат `block_catalog_v1`, ровно 16 ключей строгой
H.2 schema; test evidence НЕ включается внутрь mapping — он добавляется
владельцем в §5 каталога отдельно):

```json
{
  "block_id": "volume_value",
  "block_version": "1.0.0",
  "contract_version": "block_contract_v1",
  "family": "volume",
  "purpose": "Computational production block of the historical engine: deterministic RAW reported volume of the validated BAR_CLOSED payload, volume_value = float(volume). Addressability-only variable for future DecisionDefinition condition bindings (raw payload is unreachable by conditions). NOT normalized, NOT relative, NOT a threshold, NOT trading logic, NOT a signal, NOT BUY/SELL; no units semantics; no comparison to any average or window (relative_volume/turnover/obv remain separate SPECIFIED contracts).",
  "inputs": ["BAR_CLOSED"],
  "outputs": ["volume_value"],
  "param_specs": [],
  "required_history_hint": 0,
  "stateful": false,
  "state_requirements": [],
  "historical_engine_compatibility": {
    "supported": false,
    "engines": [],
    "notes": "Implemented via Stage H.3 BlockExecutor (ExecutiveBlockRegistry); engine support is claimed only after the owner's acceptance audit (status promote is a separate decision)."
  },
  "usage_constraints": [
    "COMPUTATION_ONLY",
    "NOT_TRADING_LOGIC",
    "NOT_A_SIGNAL",
    "NOT_BUY_OR_SELL_DECISION",
    "NO_THRESHOLD_IN_BLOCK",
    "NO_PARAMETER_OPTIMIZATION",
    "RAW_VOLUME_NO_SCALING",
    "NO_UNITS_INTERPRETATION",
    "NO_RELATIVE_OR_WINDOW_SEMANTICS",
    "PRESERVES_NEGATIVE_ZERO_BIT_EXACT"
  ],
  "status": "IMPLEMENTED",
  "fixture": false,
  "implementation_ref": "historical_engine/production_blocks/volume_value.py::VOLUME_VALUE_EXECUTOR"
}
```

ЗАЯВЛЕНИЕ О СТАТУСЕ (честно, ТЗ §8): статус `IMPLEMENTED` в
подготовленном mapping — ПРЕДЛОЖЕНИЕ для owner catalog ПОСЛЕ
acceptance-аудита, а НЕ утверждение, что owner catalog уже обновлён.
Каталог не обновлён. Фактически проверенное при подготовке поставки:
этот mapping был реально зарегистрирован в рабочем
`BlockRegistry(allow_fixtures=False)` публичным API и прошёл
fail-closed цепочку H.2→H.3 (test_hep7_21), а `implementation_ref`
разрешается в реальный frozen-экземпляр (test_hep7_22). Электронная
подпись владельца / promote статуса / engine endorsement — вне
скоупа HE-P7.

Предлагаемая test evidence для §5 каталога (вне mapping, по прецеденту
§6 каталога): полный набор 440 passed (Linux, Python 3.11.6, pytest
9.2.0); фокусированный набор 134 passed; тесты `test_hep7_01`–
`test_hep7_42`; SHA-256 из §10 настоящего отчёта; граница `-0.0`
(test_hep7_03/37), subnormal (test_hep7_04), большие значения
(test_hep7_05), int ≥ 2^53 (test_hep7_07), AST-границы
(test_hep7_42, test_hep1_16–21).

## 12. Известные ограничения (честно)

* **HE-4 не собирает сырое значение `volume_value` автоматически**
  (граница как у bar_range/candle_body, HE-P2 §8.4): HE-4 собирает
  результаты контура, а не каждое raw-значение BlockExecutor.
  Наблюдаемая видимость — `EventProcessingResult.block_outputs`
  реального RuntimeInstance (test_hep7_36/37).
* **Definition из одного paramless-блока несобираема**
  (`ParameterProfile.from_mapping` запрещает пустой профиль, fail-closed):
  интеграционный контур использует ПРИНЯТЫЙ fixture-контур HE-3 как
  носитель объявленных параметров (та же граница в принятых HE-P3/HE-P5);
  новых порогов/условий/параметров не изобретено.
* **Содержимое `implementation_ref` не сверяется ядром при
  регистрации** (model.py:312-315 — только строка ≤256): обнаружение
  неверной ссылки — процедурой резолюции владельца
  (test_hep7_22/32); изменение ядра НЕ входит в скоуп.
* **`historical_engine_compatibility.supported=false`** — promote на
  TESTED/ENGINE_SUPPORTED (включая engine endorsement) — отдельное
  решение владельца.
* **Guard-ветки недостижимы через валидированный вход ядра**
  (payload BAR_CLOSED валидируется дважды до исполнителя): проверены
  на синтетическом носителе как оборона в глубину (test_hep7_10);
  недостижимость НЕ выдаётся за «достижимые входы» (test_hep7_11 —
  честная фиксация upstream-отклонения штатным конструктором).
* Автоматическая сборка сырых значений production-блоков HE-4,
  threshold/условия поверх `volume_value`, любые relative/average/
  window-семантики, любые изменения protected surface — вне скоупа
  HE-P7 (ТЗ §9).

## 13. Заявление о неизменности

* Реализована детерминированная ВЫЧИСЛЯЕМАЯ переменная
  `volume_value@1.0.0` (passthrough `float(volume)`) через
  существующие публичные API H.2/H.3; торговая логика, сигналы
  BUY/SELL, пороги, фильтры, относительный объём, средние, оконные
  семантики, стратегические параметры, оптимизация, расчёты
  прибыльности и PnL — ОТСУТСТВУЮТ.
* Инварианты проекта неизменны: READ ONLY DATA / RESEARCH ONLY /
  VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY / NO BROKER
  EXECUTION / NO AUTOMATIC EXECUTION ACTIVATION; `execution_enabled`
  не включался; VirtualOrder/VirtualFill не создавались.
* `bar_range` и `candle_body` (реализации, контракты, тесты) и все
  защищённые этапы не изменялись; `block_catalog_initial_v1.json`,
  fixture-каталог и `PRODUCTION_BLOCK_CATALOG.md` не изменялись.
* Git: commit/push/PR/merge не выполнялись; история не изменялась.
