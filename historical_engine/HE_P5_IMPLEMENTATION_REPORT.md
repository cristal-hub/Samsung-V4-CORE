# HE-P5 IMPLEMENTATION REPORT — SECOND PRODUCTION BLOCK: CANDLE_BODY

# SAMSUNG V4 CORE — HISTORICAL ENGINE — TASK HE-P5-IMPLEMENTATION

Отчёт о реализации ВТОРОГО НАСТОЯЩЕГО production BlockExecutor:
`CANDLE_BODY = abs(close - open)` — детерминированная вычисляемая
переменная (мера тела свечи) по рекомендации принятого аудита HE-P4.
НЕ торговая стратегия, НЕ сигнал, НЕ решение BUY/SELL, НЕ порог,
НЕ фильтр, НЕ оптимизация.

---

## 1. Резюме

* Реализован второй production `BlockExecutor` — `CANDLE_BODY_EXECUTOR`
  в новом модуле `historical_engine/production_blocks/candle_body.py`:
  stateless, только текущий `BAR_CLOSED`, формула ровно по ТЗ HE-P5 §5
  — `value = abs(float(bar["close"]) - float(bar["open"]))`.
* Добавлена ТРЕБУЕМАЯ ТЗ HE-P5 §5 семантика fail-closed для
  посторонних событий: событие НЕ `BAR_CLOSED` → `BlockExecutionError`
  («молчаливой» интерпретации под свечу нет). Проверено и напрямую,
  и на реальном ядре (`RuntimeInstance.process_event` с
  `SESSION_STARTED` — штатный транзакционный отказ).
* Спецификация зарегистрирована в реальном владельческом
  `BlockRegistry(allow_fixtures=False)` публичным `register(mapping)`
  — запись ровно 16 ключей `_ENTRY_KEYS` (без test evidence и любых
  посторонних полей — запрет §1.1 каталога).
* Исполнитель зарегистрирован публичной обвязкой HE-P1
  `register_production_executors` → `ExecutiveBlockRegistry.register`
  (fail-closed цепочка blocks.py:130-198).
* Сквозной smoke через HE-3 с владельческими реестрами: DELIVERED 8/8,
  инварианты режима сохранены (исполнение выключено, ноль ордеров/
  fills, аудит RECONCILED).
* Полный набор `historical_engine/tests` ЗЕЛЁНЫЙ: **398 passed**,
  0 failed.
* Обвязка HE-P1 (структурные тесты) расширена ТОЛЬКО утверждёнными
  перечнями (§7 ТЗ): инвентаризация — РОВНО ЧЕТЫРЕ файла,
  именностное разрешение деклараций дополнено ТОЛЬКО
  `CANDLE_BODY_EXECUTOR`; allowlist импортов НЕ расширялся; ЛЮБОЙ
  пятый python-модуль по-прежнему отвергается.
* Каталог владельца дополнен записью `candle_body` (§0, §6) с
  test evidence вне строгого mapping H.2.

## 2. Базовая и финальная линии

* Репозиторий: `cristal-hub/Samsung-V4-CORE`, ветка `main`.
* Требуемая базовая линия ТЗ: `dd666435caa5e28f6de5aa6bfd30998346f0b7cc`.
* Верификация перед работой: `git rev-parse HEAD` →
  `dd666435caa5e28f6de5aa6bfd30998346f0b7cc` (СОВПАДАЕТ с ТЗ);
  `git status --short` — чистое дерево (без локальных модификаций).
* Финальное состояние: то же дерево + ровно перечисленные в §3
  изменения (commit не выполнялся — ТЗ §11).
* Принятые реализации, относительно которых выполнялась работа:
  HE-P1 foundation, HE-P3 `bar_range` (контракт и реализация
  НЕ изменялись), HE-P3-A1 (структурные тесты).

## 3. Изменённые пути (точный перечень)

Созданы:

1. `historical_engine/production_blocks/candle_body.py` —
   `CANDLE_BODY_EXECUTOR` (134 строки);
2. `historical_engine/tests/test_hep5_candle_body.py` — 39 тестов
   (1261 строка);
3. `historical_engine/HE_P5_IMPLEMENTATION_REPORT.md` — этот отчёт.

Изменены:

4. `historical_engine/tests/test_hep1_production_blocks.py`
   (+140/−93) — только расширение утверждённых перечней по §7 ТЗ:
   инвентаризация 3→4 файла; именностная карта деклараций дополнена
   `candle_body.py`; правило прямой конструкции `BlockExecutor(...)`
   обобщено на обе декларации исполнителей; регрессии T16–T21
   обновлены (без ослабления);
5. `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/
   SAMSUNG_V4_HISTORICAL_ENGINE/PRODUCTION_BLOCK_CATALOG.md`
   (+89/−4) — заголовок поставок, абзац обновления, §0 (2 блока),
   примечание о решении HE-P3-A1 в §5.3, новая §6 (Часть B:
   метаинформация владельца + test evidence).

`git diff --name-status` перед упаковкой (ТЗ §11):

```
M  01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/PRODUCTION_BLOCK_CATALOG.md
M  historical_engine/tests/test_hep1_production_blocks.py
?? historical_engine/production_blocks/candle_body.py
?? historical_engine/tests/test_hep5_candle_body.py
(+ новый HE_P5_IMPLEMENTATION_REPORT.md)
```

Никакие другие файлы не изменялись (проверка §9).

## 4. Контракт и формула (ТЗ HE-P5 §5; НЕ переосмыслены)

| Поле | Значение |
| --- | --- |
| block_id | `candle_body` |
| block_version | `1.0.0` |
| contract_version | `block_contract_v1` (уровень записи H.2) |
| family | `volatility` (уровень записи H.2) |
| outputs | `("candle_body",)` — ровно один |
| param_names | `()` |
| stateful | `False`; `initial_state` отсутствует; `make_initial_state()` → `{}` |
| required_history_hint | `0` (уровень записи H.2); state_requirements пусты |
| status / fixture | `IMPLEMENTED` / `False` |
| implementation_ref | `historical_engine/production_blocks/candle_body.py::CANDLE_BODY_EXECUTOR` |
| Вход | только `RuntimeEventType.BAR_CLOSED`; читается `context.event.payload["bar"]`; используются ТОЛЬКО `open` и `close` (`is_complete`/event_time/FIGI не ожидаются) |

Формула — ровно одна:

```
value = abs(float(context.event.payload["bar"]["close"])
            - float(context.event.payload["bar"]["open"]))
```

Возврат — ровно `{"candle_body": value}`; значение — конечный float;
doji (`close == open`) → ровно `+0.0` (abs нормализует ноль);
без округлений, масштабирования, процентов, порогов, исторических
сравнений, скрытых параметров, мутаций состояния; без I/O, файловой
системы, сети, часов, случайности, окружения, subprocess, брокеров.

Отказ для посторонних событий (ТЗ HE-P5 §5, «fail closed»):

```
if context.event.event_type is not RuntimeEventType.BAR_CLOSED:
    raise BlockExecutionError("candle_body: событие <TYPE> не является "
                              "BAR_CLOSED; ...")
```

Минимальный числовой guard (разрешён ТЗ §5, зеркален принятому
guard'у HE-P2 §4.4 в `bar_range.py`):

```
if not math.isfinite(value) or value < 0.0:
    raise BlockExecutionError(...)
```

Обе защитные ветки недостижимы через валидированный вход ядра
(payload BAR_CLOSED валидируется дважды до исполнителя; вычитание
конечных double одного знака не переполняется; abs() конечного числа
конечно и неотрицательно — ветка `value < 0.0` недостижима
ПОСТРОЕНИЕМ abs() и сохранена зеркально принятому коду). Это
задокументировано в модуле и в тестах (test_hep5_10 — оборона в
глубину на синтетическом носителе). Никакого «защитного фреймворка»
не введено — ровно один guard + ТРЕБУЕМАЯ проверка типа события.

## 5. Регистрация H.2/H.3 (фактические доказательства)

Регистрационный путь (публичные API, без параллельных реестров):

1. **H.2 спецификация**: `BlockRegistry(allow_fixtures=False)` +
   `register(mapping)` — mapping ровно 16 ключей `_ENTRY_KEYS`
   (15 обязательных + опциональный `implementation_ref`, статус
   `IMPLEMENTED` требует его — model.py:319-325). Test evidence и
   владельческая метаинформация — ТОЛЬКО в каталоге (§6 каталога),
   в mapping НЕ передаются (запрет §1.1 каталога; unknown keys
   fail-closed — `check_unknown_keys`, require.py:88-97).
2. **H.3 исполнитель**: `register_production_executors(
   (CANDLE_BODY_EXECUTOR,), executive_registry=...,
   specification_registry=...)` — обвязка HE-P1 делегирует публичный
   `ExecutiveBlockRegistry.register`; fail-closed цепочка
   blocks.py:130-198 (существование записи, статус, stateful,
   outputs, param_names, повторная регистрация) выполняется ЯДРОМ.

Что именно доказано тестами:

* корректная пара запись+executor регистрируется; `require()` возвращает
  ИМЕННО переданный экземпляр (test_hep5_19);
* `implementation_ref` разрешается в РЕАЛЬНЫЙ модуль и ТОТ ЖЕ объект
  (test_hep5_20, прецедент test_hep3_26);
* негативные ветки: неизвестный block_id → UnsupportedBlock
  (test_hep5_21); несовпадение версии → UnsupportedBlock
  (test_hep5_22); SPECIFIED → UnsupportedBlock (test_hep5_23);
  fixture=true в рабочем реестре → RegistryError (test_hep5_24);
  повторная регистрация → ExecutiveBlockRegistrationError, «тихой»
  замены нет (test_hep5_25); лишний output → отказ регистрации
  (test_hep5_26); stateful-несовпадение → отказ (test_hep5_27);
  лишний param_names → отказ (test_hep5_28); REGISTERED без
  implementation_ref → UnsupportedBlock (test_hep5_29);
  НЕВЕРНЫЙ implementation_ref обнаружен процедурой резолюции
  (test_hep5_30);
* `block_catalog_initial_v1.json` и fixture-каталог НЕ изменялись.

## 6. Runtime-интеграция: что именно проверено

* **Реальный RuntimeInstance** (публичный путь
  RuntimeManager.create_instance → initialize → start) + `BAR_CLOSED`:
  результат появляется в `EventProcessingResult.block_outputs[
  "candle_body_r1"] == {"candle_body": 10.0}` (первое событие) и
  `{"candle_body": 8.5}` (второе); `state_version_after` монотонна
  (2 → 3); статус ACTIVE; fixture-контуры исполняются штатно рядом
  (test_hep5_34). ГРАНИЦА (честно, ТЗ §8): HE-4 НЕ собирает сырое
  значение `candle_body` автоматически — видимость результата именно
  `block_outputs` RuntimeInstance.
* **Постороннее событие в реальном ядре** (test_hep5_18): `SESSION_STARTED`
  → `BlockExecutionError` исполнителя; `state_version` НЕ меняется;
  статус ACTIVE; поток не «отравлен» — валидированный `BAR_CLOSED`
  доставляется после отказа (instance.py:601+ исполняет блоки на всех
  событиях, кроме RESET, — поэтому проверка типа события в исполнителе
  является ТРЕБУЕМОЙ семантикой fail-closed, а не избыточной
  валидацией).
* **Транзакционность** (test_hep5_31-33): лишний output /
  stateless-next_state / программное исключение → отказ ядра
  (instance.py:621-668) без частичного изменения состояния; повторная
  доставка того же event_id возможна (не DuplicateEvent).
* **Сквозной HE-3 smoke** (test_hep5_37): `VirtualRunConfig` с
  владельческими реестрами; DELIVERED 8/8; `integration.execution_enabled
  is False`; ноль ордеров/fills; только
  `order_not_created`/`EXECUTION_NOT_PERMITTED`; аудит RECONCILED.
* **Детерминизм** (test_hep5_38): два полных прогона — идентичные
  digests decision-журнала и всех слой-журналов.
* **Профиль** (test_hep5_35/36): param_names=() параметров не требует
  (привязок `candle_body_r1.*` в принятом профиле нет); необъявленный
  параметр → ProfileError.

Зафиксированная граница (ТЗ §8, честно): definition из ОДНОГО
paramless-блока физически несобираема — `ParameterProfile.from_mapping`
запрещает пустой профиль параметров (parameter_profiles/model.py:217,
fail-closed). Поэтому минимальный собираемый контур использует ПРИНЯТЫЙ
fixture-контур HE-3 как носитель объявленных параметров (та же граница
зафиксирована и принятой поставкой HE-P3). НИ ОДНОГО нового
порога/условия/параметра не изобретено; торговая стратегия НЕ
изобреталась для прохождения интеграции.

## 7. AST-границы (результаты)

Модуль `candle_body.py` (test_hep5_39):

* импорт-корни: `{math, strategy_runtime}` — ровно allowlist
  (`strategy_runtime.events` даёт корень `strategy_runtime`);
  пересечение с запрещённым набором (торговые/исполнительные/аудит
  слои, os/sys/json/random/сеть/время/ФС/процессы) — пусто;
* классы: НЕТ (экземпляр frozen dataclass, подклассов нет);
* переменные уровня модуля: ровно `{__all__, CANDLE_BODY_EXECUTOR}`;
* функции уровня модуля: ровно `{_candle_body_execute}`;
* запрещённые вызовы (open/eval/exec/compile/input/__import__;
  now/utcnow/time/random/uuid4/urlopen/system/popen/getenv/environ):
  НЕТ.

Пакет в целом (обновлённые структурные тесты HE-P1):

* инвентаризация — РОВНО ЧЕТЫРЕ утверждённых файла
  (`__init__.py`, `registration.py`, `bar_range.py`, `candle_body.py`);
  ЛЮБОЙ пятый модуль и удаление утверждённого — отказ
  (test_hep1_16, test_hep1_21);
* все ЧЕТЫРЕ модуля инспектируются ТЕМИ ЖЕ пофайловыми правилами;
  `candle_body.py` — реально (нарушения в копии исходника отвергаются
  ТЕМ ЖЕ правилом) (test_hep1_17);
* allowlist импортов НЕ расширялся HE-P5 (math уже разрешён
  HE-P3-A1) (test_hep1_18);
* именностные декларации: `BAR_RANGE_EXECUTOR` — только bar_range.py;
  `CANDLE_BODY_EXECUTOR` — только candle_body.py; обе — ТОЛЬКО прямая
  конструкция `BlockExecutor(...)` (frozen dataclass), а не реестр/не
  контейнер; runtime-доказательство frozen обоих экземпляров
  (test_hep1_19); посторонние глобалы в любом из четырёх файлов и
  «перетекание» разрешённых деклараций между файлами — отказ
  (test_hep1_20).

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
| `python3.11 -m pytest historical_engine/tests -q` | **398 passed** in 6.88s (0 failed, 0 skipped) |
| `python3.11 -m pytest historical_engine/tests/test_hep1_production_blocks.py historical_engine/tests/test_hep3_bar_range.py -q` | **53 passed** in 1.09s (0 failed, 0 skipped) |
| `python3.11 -m pytest historical_engine/tests/test_hep5_candle_body.py -q` | **39 passed** in 0.99s (0 failed, 0 skipped) |
| `python3.11 -m pytest historical_engine/tests/test_hep1_production_blocks.py historical_engine/tests/test_hep3_bar_range.py historical_engine/tests/test_hep5_candle_body.py -q` | **92 passed** in 1.53s |
| `python3.11 -m pytest Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests -q` (зависимые контрактные проверки H.3) | **150 passed** in 1.77s |
| `python3.11 -m pytest Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests -q` (зависимые контрактные проверки H.2) | **159 passed, 1 skipped** in 0.89s |

Сопоставление с базовой линией: на чистой базовой линии `dd666435`
полный набор = **359 passed** (HE-P3-A1 принят); после HE-P5 =
**398 passed** = 359 + 39 новых тестов HE-P5. Отказов нет; ничего не
подавлено; посторонние тесты не изменялись. Skip в H.2 — существующий
штатный пропуск принятого набора (присутствовал на базовой линии).

Примечание: в процессе разработки был выявлен и исправлен дефект
САМОГО тестового файла (невалидная OHLC-геометрия в двух константах
test_hep5_14 — отклонена валидатором ядра, как и положено); итоговое
состояние — 39/39 зелёные.

## 9. Проверка отсутствия изменений защищённых файлов

`git diff --name-status` (после работы) содержит ТОЛЬКО:

```
M  01_DOCUMENTATION/.../PRODUCTION_BLOCK_CATALOG.md      (разрешено ТЗ §4.5)
M  historical_engine/tests/test_hep1_production_blocks.py (разрешено ТЗ §4.4)
?? historical_engine/production_blocks/candle_body.py     (разрешено ТЗ §4.1)
?? historical_engine/tests/test_hep5_candle_body.py       (разрешено ТЗ §4.2)
```

НЕТ изменений: `bar_range.py` и его контракт; `production_blocks/
__init__.py`; `registration.py`; `block_catalog_initial_v1.json`;
fixture-каталог; тестов/отчёта HE-P3; HE-P1 реализации; HE-P2 спеки;
аудита HE-P4; HE-1…HE-4; H2–H7.5; H7.6/R2–R8; strategy/profile/
threshold/filter/risk/execution/broker-кода.

Проверки режима (ТЗ §9): `execution_enabled=False` сохранён
(`integration.execution_enabled is False` в test_hep5_37; поле в
`VirtualRunConfig` физически отсутствует); VirtualOrder/VirtualFill НЕ
создавались (`order_count == 0`, `fill_count == 0`, только
`order_not_created`/`EXECUTION_NOT_PERMITTED`); DecisionEngine/
RiskGate/SignalInterpreter/VPM/VirtualExecution не изменялись; PnL/
прибыльность/оптимизация отсутствуют; поведение BAR_RANGE не изменено
(его 32 теста `test_hep3_01`-`test_hep3_32` — зелёные без правок).

## 10. SHA-256 созданных и изменённых файлов

| Файл | Статус | SHA-256 |
| --- | --- | --- |
| `historical_engine/production_blocks/candle_body.py` | создан | `7868cda288ebd1cedaa323e6cdcf45929ea275c4c9fb18ecd7d97a2178c8627e` |
| `historical_engine/tests/test_hep5_candle_body.py` | создан | `dc75281b78a038f87e8c3c67e287ff54827d1bacf1b12e30aad0a52d10a75cb8` |
| `historical_engine/tests/test_hep1_production_blocks.py` | изменён (было `3627c854f…a836b0106` — `3627c85453811a96944e3b0a873826eab672d0647d399c40d9ceeb7a836b0106`) | `6d9ea18d82bcf4d18e6722c9b66a2688d9177d6444ea00dfe1ecc06ed0b44026` |
| `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/PRODUCTION_BLOCK_CATALOG.md` | изменён (было `d1d60780ce814d908f6222ae998c5a43e967037f88f97bde8bde143a40aef9de`) | `0694d62b6ea3a54063874a84e3ddb39fbaf62349f662b6f5b98222a6783af462` |
| `historical_engine/HE_P5_IMPLEMENTATION_REPORT.md` | создан — этот файл | фиксируется содержимым; SHA-256 приводится в сопроводительном сообщении поставки (файл не может содержать собственную сумму) |

## 11. Что остаётся за пределами HE-P5

* `historical_engine_compatibility.supported=false` — promote на
  TESTED/ENGINE_SUPPORTED (включая запись engine endorsement) —
  отдельное решение владельца (правило §3 каталога).
* Пороги, операторы и торговые условия поверх `candle_body` — будущие
  DecisionDefinition владельца; в поставку НЕ входят.
* Автоматическая сборка сырых значений production-блоков HE-4 — вне
  скоупа (HE-4 собирает результаты контура, а не каждое raw-значение).
* Содержимое `implementation_ref` не сверяется ядром при регистрации
  (только строка ≤256) — обнаружение неверной ссылки процедурой
  резолюции владельца (test_hep5_20/30); изменение ядра НЕ входит в
  скоуп.

## 12. Заявление о неизменности

* Реализована детерминированная ВЫЧИСЛЯЕМАЯ переменная
  `candle_body@1.0.0` через существующие публичные API H.2/H.3;
  торговая логика, сигналы BUY/SELL, пороги, фильтры, стратегические
  параметры, оптимизация, расчёты прибыльности и PnL — ОТСУТСТВУЮТ.
* Инварианты проекта неизменны: READ ONLY DATA / RESEARCH ONLY /
  VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY / NO BROKER
  EXECUTION / NO AUTOMATIC EXECUTION ACTIVATION; `execution_enabled`
  не включался; VirtualOrder/VirtualFill не создавались.
* `bar_range` (реализация, контракт, тесты, каталог-запись §5) и все
  защищённые этапы не изменялись; `block_catalog_initial_v1.json` и
  fixture-каталог не изменялись.
* Git: commit/push/PR/merge не выполнялись; история не изменялась.
