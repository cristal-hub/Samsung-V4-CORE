# SAMSUNG V4 — STAGE H.7.1
# README — SIGNAL INTERPRETER (самостоятельный package signal_interpretation/)

**Дата:** 2026-12-02.
**Стадия:** H.7.1 — Signal Interpreter — Implementation Package.
**Архитектурная основа:** принятые H.6.2 + H.6.2.1 (DATA_CONTRACTS.md
§7 DC-5; IMPLEMENTATION_ROADMAP.md H.7.1; DOWNSTREAM_ARCHITECTURE.md;
SAFETY_AND_STATE_MODEL.md; OWNER_DECISIONS_H6_2_1.md) и принятая
стадия H.7.0 Decision Stream Reader (пакет `decision_stream/`, DC-1/
DC-2; целевые коррекции H.7.0.1 включены в базу поставки).
**Решения владельца (ОБЯЗАТЕЛЬНЫЕ, H.6.2.1, финальные — запрещено
переоткрывать):**

| Решение | Выбор | Смысл | Реализация в H.7.1 |
| --- | --- | --- | --- |
| **V-11** | **ACCEPT** | Имена компонентов и Signal Dictionary утверждены | пакет `signal_interpretation/`, класс `SignalInterpreter`, контракт `SignalRecord`, закрытый словарь `signal_kind` {ENTRY_SIGNAL, EXIT_SIGNAL, NO_SIGNAL, ERROR_SIGNAL} — дословно |
| **V-12** | **A** | DECISION_ERROR фиксируется в Audit; автоматическая приостановка downstream не вводится | DECISION_ERROR → **ERROR_SIGNAL** (не NO_SIGNAL); собственной приостановки Interpreter'а нет; семантика DecisionStateError H.6/H.7.0 не изменена |
| **V-9** | **B** | event time и processing timestamp — отдельные не-identity поля | DC-5 не содержит временных полей; signal_sha256 не включает системное время и время обработки; processing_timestamp — опциональная метка владельца на границе журнала, исключённая из record_sha256 и digest'ов |
| **V-8** | **A** | Reader — отдельный самостоятельный package | H.7.1 потребляет публичные DC-1/DC-2 из `decision_stream/`; приватные поля H.7.0 не используются |

## 1. Назначение

`signal_interpretation/` — инфраструктура ИНТЕРПРЕТАЦИИ результатов
Decision Engine: компонент получает типизированный объект **DC-1
DecisionEvent** из H.7.0 и формирует типизированный объект **DC-5
SignalRecord** по неизменяемой политике
`signal_interpretation_policy_v1`. Назначение — детерминированная
интерпретация результата Decision Engine **без изменения его логики**
(NOT_TRADING_LOGIC / READ_ONLY / RESEARCH_ONLY /
VIRTUAL_EXECUTION_ONLY).

Signal Interpreter — **инфраструктурная стадия, а не торговая
стратегия** (ТЗ H.7.1 §1/§15). ENTRY_SIGNAL и EXIT_SIGNAL — только
интерпретация кандидата Decision Engine, они НЕ означают разрешения
на исполнение; NO_SIGNAL не создаёт торгового действия; ERROR_SIGNAL
— audit/diagnostic результат, не торговый сигнал.

## 2. Состав поставки

```
signal_interpretation/
    __init__.py     — публичный API, bootstrap, ограничители
    policy.py       — политика интерпретации v1: версия
                      signal_interpretation_policy_v1, ЗАКРЫТАЯ таблица
                      шести значений Q-6 → четырёх значений signal_kind,
                      закрытые наборы статусов частей [ФАКТ H.6], зеркало
                      инвариантов сборки build_decision_result (P-25,
                      J-04 и Q-7 — коррекция H.7.1.1), POLICY_V1_RULES
                      (10 правил)
    model.py        — DC-5 SignalRecord: frozen dataclass + as_dict(),
                      identity-payload signal_sha256 (все поля, кроме
                      самого sha), fail-closed верификация identity,
                      гейт strength_basis=None для v1
    interpreter.py  — SignalInterpreter: interpret() (DC-1 → DC-5),
                      apply_reset() (DC-2), идемпотентность по
                      decision_sha256, изоляция по runtime_instance_id и
                      эпохам, floor-защита S-3
    journal.py      — SignalJournal: append-only журнал сигналов,
                      record_sha256/digest()/digest_for(), закрытые kind
                      записей (signal/reset/reset_repeat/
                      interpreter_evaluation_error), V-9=B
    errors.py       — InterpreterError / InterpreterConfigError /
                      InterpreterInputError / InterpreterStateError /
                      InterpreterEvaluationError
    tests/          — независимая матрица H.7.1 (53 теста, группы A–F;
                      вкл. Q7-1…Q7-3 коррекции H.7.1.1)

01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_1/
    README_H7_1.md, IMPLEMENTATION_REPORT.md, TEST_RESULTS.md,
    PREVIOUS_STAGES_IMMUTABILITY_REPORT.md, TEST_RUN_INSTRUCTIONS.md,
    CHANGE_REPORT.md, SHA256_MANIFEST.txt
```

Дополнительные модули `model.py` и `journal.py` — в границах ТЗ H.7.1
§19 («Дополнительные модули допустимы только внутри
signal_interpretation/»): `model.py` — DC-5 как отдельный контрактный
модуль (прецедент events.py/notices.py H.7.0), `journal.py` —
append-only журнал сигналов, обязательный ТЗ §10. Обоснование — в
CHANGE_REPORT.md §3.

## 3. Обязательная таблица интерпретации v1 (ТЗ §5 — полная и закрытая)

| Decision Engine decision (Q-6) | Signal Interpreter signal_kind |
| --- | --- |
| ENTRY_CANDIDATE | **ENTRY_SIGNAL** |
| EXIT_CANDIDATE | **EXIT_SIGNAL** |
| NO_DECISION | **NO_SIGNAL** |
| ENTRY_REJECTED | **NO_SIGNAL** |
| EXIT_REJECTED | **NO_SIGNAL** |
| DECISION_ERROR | **ERROR_SIGNAL** |

Дополнительные значения запрещены. Ключи таблицы — значения принятого
enum `DecisionKind` (decision_model.py) — единственный источник
таксономии, локальных копий нет. Неизвестное значение decision —
fail-closed `InterpreterInputError` (защита глубины: валидный DC-1
исключает этот путь структурно).

## 4. Политика интерпретации v1 (ТЗ §6)

Версия `signal_interpretation_policy_v1` входит в `signal_sha256`
(ТЗ §7) — дрейф политики невозможен без смены identity (R-22).
Политика v1: (1) не изменяет исходное решение; (2) не вычисляет новые
торговые условия; (3) не использует новые пороги; (4) не принимает
решений о допустимости сделки; (5) не анализирует виртуальные
позиции; (6) не вычисляет размер позиции; (7) не вычисляет цену входа
или выхода; (8) не использует ATR/ADX/MACD/RSI и другие индикаторы;
(9) не выполняет риск-проверки; (10) не меняет score и threshold.
Политика — детерминированная таблица соответствия §3. Никаких
настраиваемых торговых параметров в H.7.1 не вводится (конструктор
`SignalInterpreter` не принимает аргументов; проверяется тестом F-8).

## 5. DC-5 SignalRecord (ТЗ §4; DATA_CONTRACTS.md §7)

Frozen dataclass + `as_dict()`; поля:

| Поле | Тип | Источник |
| --- | --- | --- |
| `signal_sha256` | str hex64 | canonical_sha256(identity payload) — все поля, кроме самого sha |
| `decision_sha256` | str hex64 | DC-1, родословная (N-15), без пересчёта |
| `interpretation_policy_version` | str | политика v1; входит в sha |
| `runtime_instance_id`, `execution_run_id`, `instrument_id` | str | DC-1 |
| `event_id`, `event_type`, `sequence_number`, `stream_epoch`, `state_version_after` | как в DC-1 | DC-1 |
| `signal_kind` | str | таблица §3 |
| `entry_status` / `exit_status` | str | части DecisionResult [ФАКТ], verbatim |
| `score`, `threshold` | float\|None | DecisionEvent.result, БЕЗ изменения значений |
| `strength_basis` | Mapping\|None | **всегда None при политике v1** (гейт в модели) |
| `decision_config_sha256` | str hex64 | DC-1 |

Собственные расчёты силы сигнала, нормализация, дополнительные пороги,
коэффициенты, веса и торговые метрики отсутствуют. Согласованность
decision ↔ signal_kind ↔ статусам ↔ причинам частей проверяется
зеркалом инвариантов сборки build_decision_result H.6 (P-25/J-04 и
Q-7) — нарушение → `InterpreterStateError` (правило DC-5: «нарушение
соответствия kind ↔ decision — INTERPRETER_STATE_ERROR»). Инвариант
Q-7 (коррекция H.7.1.1): EXIT_REJECTED допустим ТОЛЬКО при
exit_part.status == NOT_FIRED И отсутствии EXIT_INDETERMINATE в
exit_part.reasons — DC-1 не повторяет внутреннюю проверку причин H.6,
поэтому зеркальная проверка обязательна; противоречивый DC-1
отклоняется ЦЕЛИКОМ (SignalRecord не создаётся; реестр, журнал и
состояние не изменяются). Полная матрица комбинаций статусов — домен
H.6 (fail-closed сборка); Interpreter зеркалирует только зафиксированные
инварианты принятого кода.

## 6. Идемпотентность, RESET, журнал (ТЗ §8–§10)

* **Идемпотентность** — один `decision_sha256` порождает не более
  одного SignalRecord **в пределах экземпляра и текущей эпохи**;
  реестр изолирован по `runtime_instance_id` (одинаковые решения
  разных экземпляров не конфликтуют); повтор → `InterpreterStateError`
  без второй записи и без дубликата в журнале; ранее созданная запись
  не изменяется. Ключ входной идемпотентности — ТОЛЬКО
  `decision_sha256` (не signal_sha256).
* **RESET** — обработка DC-2 ResetNotice очищает реестр
  идемпотентности ТОЛЬКО указанного экземпляра; другие экземпляры не
  затрагиваются; SignalRecord не удаляются из истории; append-only
  журнал не очищается; фиктивный SignalRecord не создаётся. Повтор
  того же RESET (ключ идемпотентности DC-2: runtime_instance_id,
  stream_epoch_after [ФАКТ]) — идемпотентный no-op + audit-only запись
  `reset_repeat` (прецедент повторного SuspensionNotice H.7.0).
  RESET с stream_epoch_after ниже текущего floor —
  `InterpreterStateError`. После RESET записи старой эпохи
  (`stream_epoch < stream_epoch_after`) отклоняются floor-проверкой —
  реализация требования «в пределах … текущей эпохи» (ТЗ §8) и S-3/
  N-14 SAFETY_AND_STATE_MODEL.md.
* **Журнал** — append-only, deep-freeze, детерминированный порядок;
  `all_records()`, `journal_for(rid)`, `count()`, `count_for(rid)`,
  `digest()`, `digest_for(rid)`; canonical_sha256; RESET историю не
  удаляет. Записи: SignalRecord (kind="signal") и управляющие
  audit-записи (`reset`, `reset_repeat`, диагностика
  `interpreter_evaluation_error`). Управляющие записи не являются
  SignalRecord, не передаются как сигналы и не смешиваются со
  словарём signal_kind. Повторная обработка не создаёт дубликатов
  записей.

## 7. Ошибки (ТЗ §13)

`InterpreterError` → `InterpreterConfigError` (зарезервирована;
конструктор v1 без аргументов) / `InterpreterInputError` (тип входа,
формат идентификаторов, закрытые словари, NaN/Infinity, метка
владельца, нарушение формы элементов exit_part.reasons) /
`InterpreterStateError` (повтор decision_sha256, старая
эпоха, внеочередной RESET, противоречие decision ↔ статусы,
EXIT_INDETERMINATE при EXIT_REJECTED — инвариант Q-7, отсутствие
обязательных полей result и непроверяемость exit_part.reasons при
EXIT_REJECTED — состояние при отказе НЕ
изменяется, собственной приостановки НЕТ по V-12=A) /
`InterpreterEvaluationError` (дефект сборки ОДНОГО элемента —
audit-only диагностическая запись, независимые последующие элементы
продолжают обрабатываться; StateError НЕ маскируется — прецедент
коррекций H.6.1.1–H.6.1.3). Машиночитаемых свободных строк-reason
codes H.7.1 не вводит: причина ошибки определяется КЛАССОМ ошибки
(закрытая иерархия); новый словарь причин не требуется, поэтому не
объявляется (константа REASON_CODE_EXIT_INDETERMINATE — ссылка на
код ЗАКРЫТОГО словаря причин DECISION_REASON_CODES принятого H.6,
не новый словарь).

## 8. Границы зависимостей (ТЗ §3)

Зависимости: `decision_stream/` (публичные DC-1 DecisionEvent и DC-2
ResetNotice) и `decision_engine/` — ТОЛЬКО для проверки закрытой
таксономии (DecisionKind, EntryPartStatus, ExitPartStatus — ФАКТ
decision_model.py, действительно требуемый публичным API). Запрещено
и отсутствует: импорт приватных полей H.7.0/H.6; обращения к
DecisionEngine для повторного получения решений; вызовы decide();
EventLoop/Dispatcher; обратные импорты из H.6 в downstream (проверка
AST F-5). Интерфейс работает с DC-1, исходные решения не добываются
самостоятельно.

## 9. Запрещённая функциональность (ТЗ §15)

Торговая стратегия, оптимизация, backtest, историческая загрузка,
индикаторы, вычисление условий входа/выхода, риск-менеджмент, sizing,
виртуальные позиции, виртуальные ордера, исполнение, брокерские
операции, LIVE ORDERS, реальные деньги, sandbox execution,
FORCE_TRADE — отсутствуют (группа F: AST-гейты F-1…F-7). H.7.1 не
является Risk Gate или Position Manager.

## 10. Регрессия и защищённые компоненты

Эталонные результаты фактических прогонов: H.7.1 — 53 passed; H.7.0 —
62 passed; H.6 — 180 passed; H.2 — 159 passed, 1 skipped; H.3 — 150
passed; H.5 — 85 passed (Python 3.12.16 и 3.13.5; после коррекции
H.7.1.1 — повторные прогоны; детали — TEST_RESULTS.md). Ноль изменений
защищённых компонентов
(decision_engine/, decision_stream/, runtime_orchestration/, H.2,
H.3, Stage A, документация H.6 и H.7.0) — SHA-256 сверка до/после в
PREVIOUS_STAGES_IMMUTABILITY_REPORT.md.
