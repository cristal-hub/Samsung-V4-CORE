# SAMSUNG V4 CORE — HE-4-A CORRECTION REPORT
# TARGETED SEMANTIC CORRECTION (ИСПРАВЛЕНИЕ РОВНО ДВУХ ВЫЯВЛЕННЫХ ПРОБЛЕМ HE-4)

## 0. Базовая линия и режим проекта

- Репозиторий: `cristal-hub/Samsung-V4-CORE`.
- Базовая линия (проверена перед началом работ): HEAD рабочего дерева
  `ff67be6d982d54f4b802b644807c9bbc36b902b4`, рабочее дерево чистое.
  Файлы HE-4 (`results.py`, `test_he4_results.py`,
  `HE4_IMPLEMENTATION_REPORT.md`), слитые в апстрим после принятия
  HE-4, побайтово совпали с локально поставленными копиями
  (SHA-256 сверен до переключения на базовую линию).
- Режим проекта НЕ изменён и не нарушается:
  READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
  NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION.
  Исполнение не включается; VirtualOrder/VirtualFill не создаются;
  стратегии, пороги и фильтры не изменяются; H2–H7.5, H7.6 R2–R8,
  HE-1, HE-2, HE-3 не затронуты; commit/push/PR/merge не выполнялись.

## 1. Состав поставки (точный список изменённых/новых файлов)

| Файл | Статус |
| --- | --- |
| `historical_engine/results.py` | ИЗМЕНЁН (только Коррекция A + Коррекция B) |
| `historical_engine/tests/test_he4_results.py` | ИЗМЕНЁН (только добавлены новые тесты HE-4-A) |
| `historical_engine/HE4_A_CORRECTION_REPORT.md` | НОВЫЙ (этот отчёт) |

Другие файлы не изменялись. Состав и порядок существующих разделов
результата (A–G) не изменялись: ни одно поле не удалено, ни одно поле
не переименовано, новый раздел не добавлен.

## 2. CORRECTION A — конечные значения метрик (MetricValue)

### Проблема
`MetricValue(state=MEASURED, value=...)` принимал любые `int/float`,
включая `NaN`, `+inf` и `-inf` (bool уже был запрещён ранее).

### Исправление (historical_engine/results.py)
- Добавлен `import math` (единственный новый импорт модуля).
- В `MetricValue.__post_init__` для состояния `MEASURED`, после
  существующей проверки типа, добавлена проверка конечности:
  `isinstance(self.value, float) and not math.isfinite(self.value)` —
  ровно как требует ТЗ HE-4-A («использовать проверку math.isfinite
  для float»). Целые числа конечны по определению и продолжают
  приниматься целиком (проверка `math.isfinite` к int не применяется —
  это исключает и OverflowError на сверхбольших int, т.е. отказ
  остаётся типизированным во всех случаях).
- Отказ типизированный: `HistoricalRunResultsError` с
  `reason_code="metric_value_not_finite"`; сообщение перечисляет
  запрещённые значения (NaN / +inf / -inf).
- Docstring `MetricValue` дополнен: MEASURED обязано нести КОНЕЧНОЕ
  число; обычные конечные числа, включая 0, разрешены.
- Семантика остальных состояний MetricValue НЕ изменена:
  UNAVAILABLE / NOT_APPLICABLE / NOT_COLLECTED по-прежнему не несут
  значения (None), rejection `reason_code="metric_value_forbidden"`
  сохранён; bool в MEASURED по-прежнему запрещён с
  `reason_code="metric_value_missing"`.

### Тесты (добавлены, исторический_engine/tests/test_he4_results.py)
- `test_he4_a_measured_rejects_nan_and_infinities` — NaN, +inf, -inf
  отвергаются и конструктором, и фабрикой `MetricValue.measured`,
  reason_code проверен точно;
- `test_he4_a_measured_rejects_bool` — True и False отвергаются
  (reason_code="metric_value_missing"); не-MEASURED состояния
  по-прежнему не несут значения (UNAVAILABLE / NOT_APPLICABLE /
  NOT_COLLECTED — проверен сохранённый reason_code
  "metric_value_forbidden");
- `test_he4_a_measured_accepts_finite_values` — 0, конечные
  положительные и отрицательные int/float (0, 3, -7, 0.0, 2.5, -1.25,
  10**6) принимаются как есть; значение остаётся числом, не bool.

## 3. CORRECTION B — семантика гейта исполнения
(order_creation_permission)

### Проблема
Поле `execution_enabled` отражает конфигурацию ExecutionEngine, но
значение `order_creation_permission="PERMITTED"` при
`execution_enabled=True` читалось как фактическое разрешение сделки,
хотя включённый конфигурационный гейт сам по себе НЕ доказывает, что
конкретное решение прошло RiskGate, и НЕ доказывает, что конкретный
ордер создан.

### Исправление (historical_engine/results.py)
- Выбрано исправление ЗНАЧЕНИЯ + документированной семантики (имя поля
  `order_creation_permission` сохранено — состав канонического
  представления раздела F не изменился):
  - константа `ORDER_CREATION_PERMITTED = "PERMITTED"` переименована в
    `ORDER_CREATION_PERMITTED_BY_CONFIG_GATE = "PERMITTED_BY_CONFIG_GATE"`
    (обновлён `__all__`; старое имя в репозитории больше нигде не
    использовалось — проверено grep);
  - `ORDER_CREATION_NOT_PERMITTED = "EXECUTION_NOT_PERMITTED"` сохранён
    БЕЗ изменений: при `execution_enabled=False` поле по-прежнему
    честно отражается ровно публичной причиной EXECUTION_NOT_PERMITTED
    закрытого словаря H7.5 (ED-18);
  - `_build_execution_statistics` теперь отображает
    `execution_enabled=True` в `PERMITTED_BY_CONFIG_GATE`;
  - docstring констант и `ExecutionStatisticsSection`, а также
    комментарий поля дополнены: значение описывает ТОЛЬКО состояние
    конфигурационного гейта создания ордеров ExecutionEngine; оно НЕ
    доказывает прохождение конкретного решения через RiskGate и НЕ
    доказывает создание/разрешение конкретного ордера; фактические
    исходы представляются ТОЛЬКО `orders_created` / `fills_created` /
    `order_not_created_by_reason` и записями ExecutionJournal.
- `ExecutionConfig`, `RiskGate`, `ExecutionEngine` и их поведение НЕ
  изменялись. `execution_enabled` / `execution_disabled` не изменялись.
- Значение для выключенного состояния (False → EXECUTION_NOT_PERMITTED)
  не изменено. Изменение значения при True является утверждённой
  смысловой коррекцией ТЗ HE-4-A; состав/порядок разделов результата
  и `RUN_RESULT_SCHEMA_VERSION` не менялись.
- Замечание по статической защите: T15 запрещает подстроку
  `execution_enabled=True` в исходнике `results.py` (защита от
  активации исполнения). Формулировки docstring выполнены в виде
  `execution_enabled: True`, чтобы защитное покрытие T15 осталось
  без изменений и полностью в силе.

### Тесты (добавлены)
- `test_he4_a_execution_gate_false_reflects_not_permitted` — реальный
  штатный прогон HE-3 (execution_enabled=False):
  `order_creation_permission == "EXECUTION_NOT_PERMITTED"` и
  `!= ORDER_CREATION_PERMITTED_BY_CONFIG_GATE`;
- `test_he4_a_execution_gate_true_describes_config_gate_only` —
  синтетические fixture сборщика (публичные конструкторы;
  VirtualOrder/VirtualFill НЕ создаются, торговля не демонстрируется)
  с `execution_enabled=True`:
  `order_creation_permission == "PERMITTED_BY_CONFIG_GATE"`; значение
  не равно ни старому `"PERMITTED"`, ни `EXECUTION_NOT_PERMITTED`;
  включённый гейт НЕ изобретает фактических исходов сделки:
  orders_created=0, fills_created=0, fills_applied=0,
  pending_orders=0, execution_not_permitted_count=0,
  blocked_runtime_instances=(); доходность по-прежнему не вычисляется
  (нет fills → UNAVAILABLE, value=None).

## 4. Проверки (реальное окружение выполнения)

ВНИМАНИЕ: проверка выполнена в Linux-окружении. Это НЕ проверка на
Windows и НЕ заявление о Windows-валидации владельца.

- Интерпретатор: CPython 3.11.6 (`3.11.6 (main, Dec 12 2026, 07:11:39)
  [GCC 14.2.0]`).
- Платформа: `Linux-5.10.134-013.15.kangaroo.al8.x86_64-x86_64-with-glibc2.41`
  (x86_64, Linux).
- pytest: 9.2.0.

Команды и результаты:

1. Полный набор исторического контура:
   `python -m pytest historical_engine/tests -q`
   → **306 passed** (301 тест базовой линии HE-4 + 5 новых тестов
   HE-4-A; ни один существующий тест не изменён и не удалён).
2. Отдельно новые тесты HE-4-A:
   `python -m pytest historical_engine/tests/test_he4_results.py -k "he4_a_" -v`
   → **5 passed**:
   - test_he4_a_measured_rejects_nan_and_infinities PASSED;
   - test_he4_a_measured_rejects_bool PASSED;
   - test_he4_a_measured_accepts_finite_values PASSED;
   - test_he4_a_execution_gate_false_reflects_not_permitted PASSED;
   - test_he4_a_execution_gate_true_describes_config_gate_only PASSED.

Детерминизм не затронут: HE4-T05/T06/T14 (повтор прогона — бит-в-бит
одинаковый результат; источники не изменяются; зависимости от
системного времени отсутствуют) проходят без изменений; канонизация —
по-прежнему только `canonical_json`/`canonical_sha256` H.2
(allow_nan=False).

## 5. Явные ограничения и наблюдения (без изменения кода)

1. Значение `order_creation_permission` при `execution_enabled=True`
   изменилось с `"PERMITTED"` на `"PERMITTED_BY_CONFIG_GATE"` — это
   утверждённая смысловая коррекция; канонические результаты будущих
   включённых прогонов будут отличаться именно этим значением. Для
   фактической конфигурации HE-3 (execution=False) канонический вывод
   НЕ изменился (False → EXECUTION_NOT_PERMITTED, как и раньше).
2. `PROFITABILITY_UNAVAILABLE_DETAIL` (detail-строка недоходных метрик
   при `fills_created=0`) содержит уточнение «исполнение отключено» —
   точное для фактической конфигурации HE-3 (execution=False). В
   гипотетическом будущем прогоне с включённым гейтом и нулём fills
   эта формулировка была бы неточной. Строка НЕ изменена: исправление
   выходит за рамки ровно двух проблем ТЗ HE-4-A; наблюдение передано
   владельцу на решение (изменение затронуло бы канонический вывод
   фактической конфигурации и должно быть отдельным утверждённым
   решением).
3. Новые тесты для `execution_enabled=True` используют синтетические
   fixtures сборщика (публичные конструкторы `ExecutionEngineSnapshot`
   с числовыми полями), как это уже принято в тестах HE-4; реальные
   VirtualOrder/VirtualFill не создаются, исполнение не включается,
   прибыльность не демонстрируется.
4. Проверка выполнена на Linux (CPython 3.11.6); подтверждение на
   локальном Windows/Python 3.11 владельца остаётся отдельным шагом
   владельца (как и для предыдущих стадий).
