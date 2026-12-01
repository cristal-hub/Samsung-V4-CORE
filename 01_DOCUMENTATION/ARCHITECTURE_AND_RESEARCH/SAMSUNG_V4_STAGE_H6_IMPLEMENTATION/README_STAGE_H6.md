# SAMSUNG V4 — STAGE H.6.1 / H.6.1.1 / H.6.1.2 / H.6.1.3
# README_STAGE_H6 — Decision Engine (пакет decision_engine/)

**Дата:** 2026-12-02 (ревизия H.6.1.3; коммит коррекции H.6.1.2
опубликован владельцем 2026-12-01).
**Статус:** реализация H.6.1 завершена; критические коррекции
H.6.1.1 внесены (Q-7 приоритет EXIT_INDETERMINATE; P-23/P-24 без
маскировки DecisionStateError — §1а); финальные критические
коррекции H.6.1.2 внесены (приоритет Q-7 над ЛЮБЫМ исходом entry,
включая ENTRY_REJECTED; Exit Trace в итоговом conditions_trace;
DecisionStateError приостановливает экземпляр на ВСЕХ путях
обновления состояния — §1б); финальная коррекция порядка операций
H.6.1.3 внесена (в трёх обработчиках ошибок decide() обновление
состояния выполняется ПЕРЕД созданием error-результата — при
DecisionStateError объект DECISION_ERROR вообще не создаётся —
§1в); все 146 исходных acceptance-сценариев
(без изменений) + 6 регрессионных тестов H.6.1.1 + 21
регрессионный тест H.6.1.2 + 6 регрессионных тестов H.6.1.3
проходят на Python 3.11.6 и 3.12.16.
**Исходный HEAD:** `aa76576adb1c8e77fb1617cfdfc9c45ec9d48142`
(ветка `main`, репозиторий `cristal-hub/Samsung-V4-CORE`).
**Исходный HEAD коррекции H.6.1.1:**
`827c001fa824b3c0a8e8b0fb4a6a6a48c1d053c5`.
**Исходный HEAD коррекции H.6.1.2:**
`e359b5501447b8b298f5ca3e5ce2028003736c23`.
**Исходный HEAD коррекции H.6.1.3:**
`38808aa2af78d8d3759de290262058843f0d3492`.
**Нормативная база:** пакет документов
`01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H6_ARCHITECTURE/`
(H.6.0 / H.6.0.1 / H.6.0.2 — принят и заморожен).

## 1. Назначение

`decision_engine/` — вычислительный слой решений между результатами
блоков H.3 (доставленными H.5) и последующими компонентами. Движок
интерпретирует `block_outputs` по логике `DefinitionDocument`
(entry_logic / exit_logic) со значениями
`ValidatedProfile.normalized_params` и формирует формализованное
решение (`DecisionResult`) с полной диагностической трассой.

**Это НЕ торговый робот**: ни стратегий, ни ордеров, ни брокерского
исполнения, ни управления позициями. Режим проекта: READ ONLY /
RESEARCH ONLY / VIRTUAL EXECUTION ONLY; NOT_A_PROFITABLE_STRATEGY.

## 2. Структура пакета (10 архитектурных компонентов + тесты)

```
decision_engine/
    __init__.py                 # публичный API + bootstrap путей базы
    errors.py                   # P-23: иерархия ошибок fail-closed
    decision_model.py           # P-29: DecisionResult, закрытые таксономия
                                #   и словарь причин (Q-6), decision_sha256
    decision_config.py          # P-1/P-2/Q-1/Q-5: привязки выходов, порог,
                                #   каденция, decision_config_sha256
    decision_input.py           # P-21/P-22: адаптер (align 1:1, trace
                                #   readback, ResetSignal, DeliveryFailure)
    condition_evaluator.py      # P-3..P-6, P-13.0, P-14: 10 операторов,
                                #   Клини-логика, condition_key
    logic_evaluator.py          # P-7/P-8/P-15/P-16: mandatory→veto (Q-2),
                                #   exit-правила (Q-4, Q-7)
    scoring_evaluator.py        # P-9/P-10/Q-1: Σ weight×fire, порог
    decision_state.py           # P-13/P-19: CROSSES-состояние, дедуп,
                                #   сброс, приостановка
    decision_engine.py          # §5.9: оркестратор decide()
    decision_journal.py         # P-22/P-26: append-only журнал решений
    tests/                      # 146 acceptance-сценариев (A-01…L-08) +
                                #   контроль полноты + fixture-среда +
                                #   test_h611_corrections.py (6
                                #   регрессионных сверх 146, H.6.1.1) +
                                #   test_h612_corrections.py (21
                                #   регрессионных сверх 147, H.6.1.2) +
                                #   test_h613_corrections.py (6
                                #   регрессионных сверх 174, H.6.1.3)
```

Зависимости: ТОЛЬКО Python Standard Library и принятые публичные API
H.2 (`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/`), H.3
(`Samsung_V4_STAGE_H3/`), H.5 (`runtime_orchestration/`). Никаких
новых сторонних зависимостей; в вычислительном ядре нет I/O, сети,
системного времени, случайности, потоков и асинхронности (AST-тесты
J-09/J-10).

## 1а. Семантика коррекции H.6.1.1

1. **Q-7 (§6.10 матрицы семантики).** Если exit-логика существует и
   её оценка INDETERMINATE, первичное решение — NO_DECISION с
   единственной причиной EXIT_INDETERMINATE (приоритет над успешным
   entry; ENTRY_CANDIDATE и EXIT_REJECTED при неопределённости
   запрещены). Отсутствие exit-логики (NOT_EVALUATED) — штатная
   entry-семантика. EXIT_CANDIDATE/EXIT_REJECTED при достоверной
   оценке — без изменений.
2. **P-23/P-24.** DecisionStateError при вычислении НЕ превращается
   в DECISION_ERROR: решение не создаётся, в журнал не пишется
   (append-only), экземпляр приостанавливается до внешнего сброса
   владельцем (RESET kind="reset" восстанавливает), ошибка
   выбрасывается дальше. DecisionEvaluationError → DECISION_ERROR
   одного события — без изменений.

Детали и регрессионные тесты — IMPLEMENTATION_REPORT_H6.md §7,
CHANGE_REPORT_H6.md §8, TEST_RESULTS_H6.txt §0.

## 1б. Семантика коррекции H.6.1.2

1. **Блокер №1 — приоритет Q-7 (§6.10 матрицы семантики).**
   Неопределённая exit-логика (INDETERMINATE) даёт NO_DECISION с
   единственной причиной EXIT_INDETERMINATE и имеет ПРИОРИТЕТ над
   ЛЮБЫМ исходом entry-логики: и при Entry PASSED (ENTRY_CANDIDATE
   запрещён), и при Entry BLOCKED (ENTRY_REJECTED запрещён —
   неопределённость exit не может стать достоверной блокировкой
   entry). Фактические статусы частей сохраняются. EXIT_REJECTED —
   только при полном достоверном вычислении всех правил без
   срабатываний; ENTRY_CANDIDATE при отсутствии exit-логики —
   без изменений.
2. **Блокер №2 — Exit Trace.** Итоговый conditions_trace содержит
   диагностические записи И entry-условий, И exit-правил: каждая
   запись exit-правила — в нормативной схеме записи трассы §3.2
   (идентификатор правила, экземпляр, выход, предикат is_true,
   значение, исход, причина); объединение детерминировано, без
   дубликатов; трасса глубоко неизменяема; публичная схема
   DecisionResult и алгоритм decision_sha256 не меняются (трасса
   детерминированно входит в payload).
3. **Блокер №3 — DecisionStateError на всех путях.** Любой
   DecisionStateError при любом вызове обновления состояния — при
   обычном вычислении, при обновлении из обработчиков
   DecisionEvaluationError/DecisionResultError/Exception, при дедупе
   P-19 — приостанавливает соответствующий runtime instance
   (единый безопасный механизм _apply_state_updates_safely) и
   выбрасывается дальше: DECISION_ERROR не создаётся, запись
   решения в журнал не выполняется; RESET восстанавливает
   обработку; другие экземпляры не затрагиваются; журнал append-only.

Детали, причины дефектов и 21 новый регрессионный тест —
H6_1_2_FINAL_CORRECTION_REPORT.md (дата публикации коммита —
2026-12-01), IMPLEMENTATION_REPORT_H6.md §8,
CHANGE_REPORT_H6.md §10, TEST_RESULTS_H6.txt §0а.

## 1в. Семантика коррекции H.6.1.3

1. **Порядок операций в трёх обработчиках ошибок decide()**
   (`except DecisionEvaluationError` / `except DecisionResultError`
   / `except Exception`). В H.6.1.2 объект DECISION_ERROR создавался
   (_build_error_result()) ДО обновления состояния
   (_apply_state_updates_safely()): при DecisionStateError объект
   DECISION_ERROR УЖЕ БЫЛ СОЗДАН — нарушение требования Blocker №3
   H.6.1.2 на уровне СОЗДАНИЯ результата. Коррекция H.6.1.3:
   обновление состояния выполняется ПЕРВЫМ; при DecisionStateError
   экземпляр приостанавливается и исходная ошибка выбрасывается —
   обычный DecisionResult (включая DECISION_ERROR) не создаётся
   ВООБЩЕ, запись результата в журнал не выполняется; только при
   УСПЕШНОМ обновлении состояния создаётся предусмотренный
   DECISION_ERROR. Семантика обычного DecisionEvaluationError без
   StateError не изменена (DECISION_ERROR одного события); основной
   успешный путь, RESET, дедупликация, Q-7, Exit Trace,
   _exit_trace_entries(), _merge_trace_unique(),
   _apply_state_updates_safely() — без изменений.

Детали, причины дефекта и 6 новых регрессионных тестов —
H6_1_3_FINAL_CORRECTION_REPORT.md, IMPLEMENTATION_REPORT_H6.md §9,
CHANGE_REPORT_H6.md §11, TEST_RESULTS_H6.txt §0б.

## 3. Публичный API

### 3.1. Конструирование

```python
import decision_engine as de

engine = de.DecisionEngine(
    config,            # DecisionConfig (привязки, порог Q-1, каденция Q-5)
    definition,        # DefinitionDocument (H.2)
    profile,           # ParameterProfile (H.2)
    specification_registry,   # BlockRegistry (H.2)
    instance=None,     # опционально: кросс-проверка identity (P-17/G-05)
)
```

Конструктор: типовые проверки → `validate_profile` РОВНО ОДИН раз →
кросс-проверка хешей (при переданном instance) → валидация порога Q-1
(при наличии scoring_groups) → валидация привязок выходов P-1/P-2 →
вычисление `decision_config_sha256` → фиксация множества condition_key
(P-13.6). Любое нарушение — `DecisionConfigError` при конструировании.

### 3.2. Единственная точка вычисления

```python
result = engine.decide(decision_input)   # -> DecisionResult | None
```

`DecisionInput` строится адаптером:

```python
adapter = de.DecisionInputAdapter(state=engine.state)
pairs   = adapter.align(batch, event_loop_result)     # 1:1 в порядке H.5
for event, outcome in pairs:
    if outcome.accepted:
        decision_input = adapter.build_input(
            instance=instance, event=event, outcome=outcome)
        result = engine.decide(decision_input)
        # kind="reset" → сброс состояния, result=None (Q-5)
    else:
        engine.journal.append_delivery_failure(event, outcome)  # P-22
```

Порядок `decide()` (ТЗ §5.9, неизменен): типовой контроль входа →
кросс-проверка identity → согласованность входа → RESET (без решения) →
приостановка (P-24) → SESSION_* → NO_DECISION/SESSION_BOUNDARY →
каденция Q-5 (MARKET_DATA_UPDATE при BAR_ONLY — без решения,
CADENCE_NOT_SELECTED в журнале) → дедуп P-19 → условия → mandatory →
veto → scoring → exit → immutable `DecisionResult` → запись в журнал.

### 3.3. Ключевые свойства результата

* закрытая таксономия из 6 значений (Q-6): NO_DECISION / ENTRY_CANDIDATE
  / ENTRY_REJECTED / EXIT_CANDIDATE / EXIT_REJECTED / DECISION_ERROR;
* закрытые наборы reason_code по категориям (Q-6), fail-closed сборка;
* `decision_sha256` — `canonical_sha256` канонического payload без
  системного времени;
* `state_version_after` — ТОЛЬКО из DispatchOutcome (P-20);
* глубокая иммутабельность всех выданных объектов;
* append-only журнал по runtime_instance_id; reset журнал не очищает.

## 4. Границы ответственности

* H.6 НЕ изменяет H.2/H.3/H.5 (проверено: git status — только новый
  каталог `decision_engine/`; 23/23 SHA-256 якорей побитово совпадают).
* H.6 НЕ выполняет lifecycle-переходы H.3; приостановка после
  DecisionStateError снимается внешним сбросом владельца
  (`DecisionState.on_reset` / `clear_suspension`) либо повторным RESET.
* H.6 НЕ содержит: стратегий, индикаторов, торговых блоков, значений
  порогов/весов по умолчанию, оптимизации, backtest, portfolio/position/
  risk/order engines, брокерского исполнения, LIVE ORDERS, FORCE_TRADE.
* Состояние CROSSES принадлежит исключительно H.6 DecisionState
  (ключ P-13.0: `(condition_id, instance_id, output_name, operator,
  operand_param|NONE)`, внешний ключ `(runtime_instance_id,
  stream_epoch, condition_key)`); H.3 RuntimeState не изменяется.

## 5. Запуск тестов

```bash
# H.6: 146 исходных сценариев + контроль полноты + 6 регрессионных
#      H.6.1.1 + 21 регрессионный H.6.1.2 + 6 регрессионных H.6.1.3
#      (ожидается 180 passed)
python -m pytest decision_engine/tests -q

# Регрессии принятых этапов
python -m pytest Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests -q   # 159+1sk
python -m pytest Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests -q  # 150
python -m pytest runtime_orchestration/tests -q                     # 85
```

Подробные команды (включая Windows PowerShell) —
`TEST_RUN_INSTRUCTIONS.md`; фактические результаты —
`TEST_RESULTS_H6.txt`.

## 6. Известные ограничения

1. **F-14 (сквозная exit-ветка на fixture-выходе).** Принятый контракт
   H.2 (`validate_references`) требует для exit-правил семейства
   `position_management_exit`, а fixture-блоки каталога H.3 имеют
   семейство `entry_confirmation` [ФАКТ]. Сквозная ветка «выход не
   bool-сигнал» доказана комбинацией: полный E2E через H.3/H.5 с
   реальными block_outputs + оценка exit-ветки по этим РЕАЛЬНЫМ outputs
   (EXIT_TYPE_MISMATCH → NO_DECISION/EXIT_INDETERMINATE) + фиксация
   контракта семейства. Production exit-блоки — отдельный этап (Q-3).
2. **Группа F использует объявления принятого начального каталога**
   (position_management_exit, SPECIFIED) ТОЛЬКО на чтение — для
   конструирования движка с exit-логикой; в Runtime эти блоки не
   исполняются и в E2E не участвуют.
3. **Exit-диагностика в нормативной схеме трассы (H.6.1.2).** Поле
   condition_id записи exit-правила несёт rule_id; поле operator —
   нормативный предикат is_true; priority/position правил — в
   exit_part.fired_rules / primary_rule (для сработавших). Расширение
   схемы записи трассы меняло бы публичную схему DecisionResult.
4. **Дедупликация объединённой трассы (H.6.1.2)** — по полному
   равенству записи (8 полей): повторная оценка одного условия с
   одинаковым результатом на одном событии даёт одну запись; разные
   исходы/операнды сохраняются раздельно.
5. Производительность trace readback — курсор вперёд-скан (P-21);
   оптимизация H.5 (block_outputs в DispatchOutcome) — отдельное ТЗ
   (G-6), не блокер.

## 7. Дисклеймер

ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
NOT_A_PROFITABLE_STRATEGY. Пакет доказывает работоспособность
инфраструктуры решений на технических fixture-блоках; никаких выводов
о прибыльности, готовности к LIVE или торговых рекомендаций не делается.
