# SAMSUNG V4 — STAGE H.6.1.2
# H6_1_2_FINAL_CORRECTION_REPORT — ФИНАЛЬНЫЕ КРИТИЧЕСКИЕ КОРРЕКЦИИ
# DECISION ENGINE

**Дата:** 2026-12-01 (дата публикации коммита H.6.1.2 владельцем;
первоначально ошибочно указывалось 2026-12-02 — исправлено в
ревизии H.6.1.3).
**Исходный HEAD коррекции:**
`e359b5501447b8b298f5ca3e5ce2028003736c23` (ветка `main`,
репозиторий `cristal-hub/Samsung-V4-CORE`; реализация H.6.1 и
коррекция H.6.1.1 приняты владельцем; архитектура
H.6.0/H.6.0.1/H.6.0.2 заморожена и НЕ изменялась).
**Тип задачи:** исправление ровно трёх обнаруженных дефектов
H.6.1.1. Это НЕ новый этап архитектуры и НЕ расширение
функциональности: торговая логика, стратегии, операторы и статусы не
добавлялись. Режим проекта: READ ONLY / RESEARCH ONLY /
VIRTUAL EXECUTION ONLY.

---

## 1. Список изменённых и новых файлов

| Файл | Статус | Содержание изменения |
|---|---|---|
| `decision_engine/decision_engine.py` | ИЗМЕНЁН | Блокер №1: приоритет Q-7 в `_primary_decision()`; Блокер №2: объединение exit-трассы с entry-трассой (`_exit_trace_entries`, `_merge_trace_unique`); Блокер №3: единый безопасный механизм `_apply_state_updates_safely()` на всех путях обновления состояния; актуализированы комментарии |
| `decision_engine/tests/test_h611_corrections.py` | ИЗМЕНЁН | исправлен ОШИБОЧНЫЙ тест `test_q7_entry_rejected_preserved_with_exit_indeterminate` → `test_q7_exit_indeterminate_overrides_entry_rejected` ожидание: NO_DECISION/EXIT_INDETERMINATE вместо ENTRY_REJECTED (нормативное правило Q-7, а не прежняя реализация); обновлён заголовок файла |
| `decision_engine/tests/test_h612_corrections.py` | НОВЫЙ | 21 регрессионный тест СВЕРХ исходных 146 сценариев и 6 тестов H.6.1.1 |
| `…/SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/H6_1_2_FINAL_CORRECTION_REPORT.md` | НОВЫЙ | этот документ |
| `…/SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/README_STAGE_H6.md` | ИЗМЕНЁН | статус H.6.1.2; §1б — семантика коррекции; счётчики тестов (174) |
| `…/SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/IMPLEMENTATION_REPORT_H6.md` | ИЗМЕНЁН | §8 — отчёт о коррекции H.6.1.2 |
| `…/SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/TEST_RESULTS_H6.txt` | ИЗМЕНЁН | фактические результаты после коррекции (174/159+1sk/150/85) |
| `…/SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/CHANGE_REPORT_H6.md` | ИЗМЕНЁН | §10 — изменения H.6.1.2 |
| `…/SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/SHA256_MANIFEST.txt` | ИЗМЕНЁН | манифест пакета после коррекции (28 файлов) |
| `…/SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/TEST_RUN_INSTRUCTIONS.md` | ИЗМЕНЁН | предусловие HEAD `e359b550…`; ожидаемые счётчики (174) |

Изменённые/новые файлы КОДА — только в разрешённом каталоге
`decision_engine/` (2 изменённых + 1 новый). Остальные 25 файлов
пакета `decision_engine/` побитово идентичны принятой поставке
H.6.1.1. Каталоги `candidate/`, `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/`,
`Samsung_V4_STAGE_H3/`, `runtime_orchestration/`, каталоги fixture и
их схемы, нормативные документы
`SAMSUNG_V4_STAGE_H6_ARCHITECTURE/` (H.6.0.2) — побитово без
изменений (полное рекурсивное сравнение против исходного HEAD
`e359b550…`). Новые ID в нормативную матрицу
`H6_ACCEPTANCE_MATRIX.md` не добавлялись; её документы не
редактировались.

## 2. Блокер №1 — приоритет Q-7 (EXIT_INDETERMINATE над ENTRY_REJECTED)

**Файл/метод:** `decision_engine/decision_engine.py`,
`DecisionEngine._primary_decision()`.

### 2.1. Описание дефекта

В принятой H.6.1.1 ветка `ENTRY_REJECTED` (entry `BLOCKED`)
проверялась РАНЬШЕ ветки exit-`INDETERMINATE`. Следствие: сценарий
«Entry Logic = BLOCKED; Exit Logic = INDETERMINATE» возвращал
`ENTRY_REJECTED`, что закреплял ошибочный контрольный тест
`test_q7_entry_rejected_preserved_with_exit_indeterminate`.
Нормативная матрица `H6_DECISION_SEMANTICS_MATRIX.md` §6.10 (Q-7,
[ЗАФИКСИРОВАНО]) требует обратного: если exit-условие INDETERMINATE —
результат отражает неопределённость отдельным reason_code
(`EXIT_INDETERMINATE → NO_DECISION`); выдача решения «как будто
достоверно вычислено» запрещена и для EXIT_REJECTED, и — как
разъяснено заданием H.6.1.2 — для ENTRY_REJECTED (неопределённость
exit не может стать ни разрешением на вход, ни достоверной
блокировкой entry).

### 2.2. Причина возникновения

Коррекция H.6.1.1 реализовала приоритет Q-7 только над УСПЕШНЫМ
entry-результатом (PASSED), сохранив прежний порядок ветвления для
BLOCKED по требованию «не менять бизнес-семантику остальных решений»
(зафиксировано в CHANGE_REPORT_H6.md §8.7 п.1 как известное
ограничение). Задание H.6.1.2 определяет это сохранение как дефект:
правило Q-7 обязано иметь приоритет над ЛЮБЫМ исходом entry-логики.

### 2.3. Выбранное исправление

В `_primary_decision()` ветка exit-`INDETERMINATE` перенесена НАД
веткой `ENTRY_REJECTED`. Итоговый порядок:

1. exit `FIRED` → `EXIT_CANDIDATE` (без изменений);
2. exit `NOT_FIRED` (все правила достоверно оценены, ни одно не
   сработало) → `EXIT_REJECTED` (без изменений);
3. exit `INDETERMINATE` → `NO_DECISION` с единственной причиной
   `EXIT_INDETERMINATE` — ПРИОРИТЕТ над любым исходом entry;
4. entry `BLOCKED` → `ENTRY_REJECTED`;
5. entry `PASSED` (exit `NOT_EVALUATED` — exit-логика отсутствует,
   НЕ неопределённость) → `ENTRY_CANDIDATE` (без изменений);
6. агрегация штатных причин `NO_DECISION` (без изменений).

Фактические статусы частей сохраняются: `entry_part` — `PASSED`
или `BLOCKED`, `exit_part` — `INDETERMINATE`; подробности exit-правил
— в итоговом `conditions_trace` (Блокер №2). Модель результата
(`decision_model.py`) не изменялась: новая комбинация (NO_DECISION
при entry BLOCKED + exit INDETERMINATE) допускается принятыми
инвариантами (запрет NO_DECISION действует только при entry PASSED и
exit FIRED/NOT_FIRED). Закрытые словари `DecisionKind` (6 значений)
и `DECISION_REASON_CODES` (20 кодов) не расширялись.

**Контрольные сценарии задания (реализованы тестами):**

| Entry | Exit | Итог |
|---|---|---|
| PASSED | INDETERMINATE | `NO_DECISION / EXIT_INDETERMINATE` |
| BLOCKED | INDETERMINATE | `NO_DECISION / EXIT_INDETERMINATE` (ENTRY_REJECTED запрещён) |
| отсутствует | отсутствует | `ENTRY_CANDIDATE` (штатно) |
| BLOCKED | NOT_FIRED | `EXIT_REJECTED` (матрица: EXIT_* > ENTRY_*) |
| PASSED | NOT_FIRED | `EXIT_REJECTED` (матрица) |

Ошибочный тест H.6.1.1 исправлен: переименован в
`test_q7_exit_indeterminate_overrides_entry_rejected` и теперь
проверяет НОРМАТИВНОЕ правило Q-7 (NO_DECISION/EXIT_INDETERMINATE,
entry_part BLOCKED сохранён), а не прежнюю реализацию.

## 3. Блокер №2 — Exit Trace в итоговом DecisionResult

**Файл/метод:** `decision_engine/decision_engine.py`, `decide()`,
`_build_result()`, `_build_error_result()`, новые модульные функции
`_exit_trace_entries()` и `_merge_trace_unique()`. Файл
`logic_evaluator.py` НЕ изменялся (внутренняя трасса
`ExitLogicEvaluator` сохранена как прежде; публичные тесты F-03/F-04/
F-14 продолжают читать её без изменений).

### 3.1. Описание дефекта

Exit-оценка выполнялась на каждом решении (P-16.6), но её
диагностическая информация не попадала в итоговый
`DecisionResult.conditions_trace`: в `decide()` в трассу добавлялись
только записи entry-условий (`trace.extend(entry_evaluation.trace)`);
трасса `exit_evaluation` отбрасывалась. Подробности exit-правил были
доступны только для сработавших правил (в `exit_part.fired_rules`) и
во внутренней трассе вычислителя — диагностика неопределённых
правил (EXIT_VALUE_MISSING / EXIT_TYPE_MISMATCH) в итоговом
результате терялась.

### 3.2. Причина возникновения

В H.6.1 формирование итоговой трассы было ограничено entry-частью;
перенос exit-диагностики в `conditions_trace` зафиксирован в
CHANGE_REPORT_H6.md §8.7 п.2 как известное ограничение («вне скоупа
коррекции»). Задание H.6.1.2 определяет потерю диагностики как
дефект.

### 3.3. Выбранное исправление

* После успешной exit-оценки записи правил переводятся в нормативную
  схему записи трассы §3.2 архитектуры (8 полей) функцией
  `_exit_trace_entries()`: `condition_id` = rule_id (идентификатор
  субъекта трассы), `instance_id`, `output_name`, `operator` =
  `is_true` (предикат exit-правила — достоверный bool-true по
  привязке, G-4/P-15), `value` — фактическое значение выхода,
  `operand` = None (у exit-правила операнда нет), `outcome` —
  TRUE/FALSE/INDETERMINATE, `reason` — EXIT_RULE_FIRED /
  EXIT_VALUE_MISSING / EXIT_TYPE_MISMATCH / None. Порядок записей —
  порядок оценки правил (priority asc, rule_id asc — Q-4).
  Exit `NOT_EVALUATED` (exit-логика отсутствует) записей не создаёт.
* Итоговая трасса собирается функцией `_merge_trace_unique()`:
  детерминированное объединение без дубликатов — порядок первого
  вхождения сохраняется (entry-гейты mandatory → veto → scoring,
  затем exit-правила), дубликатом считается запись, равная по ВСЕМ
  полям нормативной схемы. Применяется при сборке и успешного
  результата, и DECISION_ERROR.
* **Публичная схема `DecisionResult` НЕ менялась**:
  `conditions_trace` — по-прежнему
  `Tuple[ConditionTraceEntry, ...]` (нормативные 8 полей записи);
  элемент трассы exit-правила — тот же frozen-тип
  `ConditionTraceEntry`.
* **Алгоритм `decision_sha256` НЕ менялся**: hash — по-прежнему
  `canonical_sha256` канонического payload без системного времени;
  трасса входила в payload и прежде, поэтому исправленная трасса
  детерминированно влияет на hash без изменения алгоритма
  (детерминизм покрыт тестами).

Priority/position exit-правил сохранены в предназначенных им полях
`exit_part.fired_rules` / `exit_part.primary_rule` (для сработавших
правил — без изменений); для несработавших правил эти поля не
предусмотрены моделью результата (инвариант «primary_rule допустим
только при статусе FIRED»).

## 4. Блокер №3 — DecisionStateError на всех путях обновления состояния

**Файл/метод:** `decision_engine/decision_engine.py`, `decide()`,
новый метод `_apply_state_updates_safely()`. Файл
`decision_state.py` НЕ изменялся.

### 4.1. Описание дефекта

В H.6.1.1 специальная обработка `DecisionStateError` покрывала
только основное тело `try` в `decide()`. Однако `_apply_state_updates()`
вызывался также ИЗ обработчиков `except DecisionEvaluationError`,
`except DecisionResultError` и `except Exception` (применение
накопленных CROSSES-updates после ошибки вычисления). Исключение,
возникшее ВНУТРИ выполняющегося обработчика, НЕ перехватывается
соседним `except DecisionStateError` того же `try` — такой
`DecisionStateError` выбрасывался вызывающему коду БЕЗ приостановки
экземпляра, нарушая контракт приостановки (P-23/P-24) на этом пути.

### 4.2. Причина возникновения

Семантическое ограничение Python: обработчики одного `try` не
перехватывают исключения друг друга. Коррекция H.6.1.1 встроила
suspend-логику в отдельную ветку `except DecisionStateError` и в
приватный метод `_suspend_on_state_error()`, но оставила прямые
вызовы `_apply_state_updates()` в трёх обработчиках (зафиксировано
в CHANGE_REPORT_H6.md §8.7 п.3 как известное ограничение).

### 4.3. Выбранное исправление

Единый безопасный механизм обновления состояния — приватный метод
`_apply_state_updates_safely()`:

* оборачивает `_apply_state_updates()`; перехватывает ТОЛЬКО
  `DecisionStateError` (никакого широкого подавления исключений);
* приостанавливает соответствующий `runtime_instance_id` через
  `_suspend_on_state_error()` (идемпотентно: если экземпляр уже
  приостановлен, существующая причина сохраняется);
* повторно выбрасывает ИСХОДНЫЙ `DecisionStateError` (`raise`) без
  преобразования в DECISION_ERROR, без создания обычного
  DecisionResult и без записи решения в журнал.

Метод применён на ВСЕХ путях обновления состояния в `decide()`:

1. основной путь (после успешных entry/exit-оценок);
2. обработчик `except DecisionEvaluationError`;
3. обработчик `except DecisionResultError`;
4. обработчик `except Exception` (fail-closed изоляция одного
   решения);
5. дедуп-регистрация P-19 (`register_event` — единая семантика
   приостановки гарантирована движком независимо от внутреннего
   поведения состояния; идемпотентно к собственной приостановке
   `DecisionState.register_event`).

Ветвление `except DecisionStateError` основного `try` сохранено как
защита глубины для прочих операций тела `try`. Существующее
поведение сохранено: `DecisionEvaluationError` без сопутствующего
StateError → DECISION_ERROR одного события, обработка независимых
событий продолжается; RESET (kind="reset") обрабатывается ДО гейта
приостановки и восстанавливает обработку; журнал append-only;
состояния других runtime instance не затрагиваются (приостановка
ключована по `runtime_instance_id`).

## 5. Новые регрессионные тесты и их ID

Файл `decision_engine/tests/test_h612_corrections.py`; 21 тест,
каждый passed на Python 3.11.6 И Python 3.12.16 (детали сценариев —
TEST_RESULTS_H6.txt §0а). Имена сознательно НЕ соответствуют шаблону
ID матрицы (`test_<A-L><2 цифры>_`), поэтому контроль полноты
продолжает находить РОВНО 146 исходных ID A-01…L-08.

### 5.1. Блокер №1 (Q-7) — 5 тестов

| Тест | Проверяет |
|---|---|
| `test_t12_q7_entry_passed_exit_indeterminate` | Entry PASSED + exit INDETERMINATE → NO_DECISION/[EXIT_INDETERMINATE]; entry_part PASSED; exit_part INDETERMINATE; журнал NO_DECISION |
| `test_t12_q7_entry_blocked_exit_indeterminate` | Entry BLOCKED + exit INDETERMINATE → NO_DECISION/[EXIT_INDETERMINATE]; ENTRY_REJECTED/EXIT_REJECTED/ENTRY_CANDIDATE запрещены; entry_part BLOCKED (MANDATORY_NOT_TRUE) сохранён |
| `test_t12_q7_control_no_exit_logic_entry_passed` | контроль: нет exit-логики + entry PASSED → ENTRY_CANDIDATE |
| `test_t12_q7_control_exit_not_fired_entry_blocked` | контроль: exit NOT_FIRED + entry BLOCKED → EXIT_REJECTED (матрица) |
| `test_t12_q7_control_exit_not_fired_entry_passed` | контроль: exit NOT_FIRED + entry PASSED → EXIT_REJECTED (матрица) |

### 5.2. Блокер №2 (Exit Trace) — 8 тестов

| Тест | Проверяет |
|---|---|
| `test_t12_trace_entry_and_exit_present` | (1) Entry и Exit выполнены → итоговая трасса содержит обе части; exit-запись в нормативной схеме (rule_id/instance/output/is_true/value/outcome/reason) |
| `test_t12_trace_multiple_exit_rules_preserved` | (2) три exit-правила (FALSE/TRUE/None одновременно) → все диагностические записи сохранены; порядок Q-4; exit_part без изменений |
| `test_t12_trace_indeterminate_reason_in_result` | (3) exit INDETERMINATE → причина EXIT_VALUE_MISSING и записи присутствуют в ИТОГОВОМ результате |
| `test_t12_trace_no_fictitious_entry_records` | (4) entry отсутствует / не выполняется → фиктивных Entry-записей нет (трасса exit-only; трасса ошибки пуста) |
| `test_t12_trace_order_stable_on_replay` | (5) порядок записей стабилен при повторном одинаковом входе; decision_sha256 идентичен |
| `test_t12_trace_deeply_immutable` | (6) трасса результата глубоко неизменяема (frozen-записи; журнал deep-frozen) |
| `test_t12_trace_dedup_no_duplicate_records` | требование без дубликатов: одно условие в mandatory+scoring → одна запись |
| `test_t12_trace_sha256_covers_corrected_trace` | hash: алгоритм не изменён; трасса детерминированно входит в payload (с/без exit-записи — разные hash) |

### 5.3. Блокер №3 (DecisionStateError на всех путях) — 8 тестов

| Тест | Проверяет |
|---|---|
| `test_t12_state_error_normal_path_suspends` | (1) StateError при обычном обновлении → suspended, исключение выброшено, DECISION_ERROR нет |
| `test_t12_state_error_from_evaluation_error_handler` | (2) StateError из ветки DecisionEvaluationError → тот же результат |
| `test_t12_state_error_from_result_error_handler` | (3) StateError из ветки DecisionResultError → тот же результат |
| `test_t12_state_error_blocks_following_events` | (4) после ошибки новое событие того же instance заблокировано |
| `test_t12_state_error_other_instance_unaffected` | (5) другой runtime instance продолжает работать; приостановлен только владелец ошибки; состояние изолировано |
| `test_t12_state_error_reset_restores_processing` | (6) RESET восстанавливает обработку; журнал append-only |
| `test_t12_evaluation_error_control_still_decision_error` | (7) обычный DecisionEvaluationError → нормативный DECISION_ERROR; экземпляр не приостановлен; следующие события обрабатываются |
| `test_t12_state_error_no_journal_record` | (8) журнал не получает запись результата для события с StateError; digest журнала до/после совпадает (append-only) |

## 6. Фактические результаты запуска

Интерпретаторы (оба РЕАЛЬНО использованы для прогона ВСЕХ наборов):
Python 3.11.6 (pytest 9.2.0, отдельная сборка cpython 3.11.6) и
Python 3.12.16 (pytest 9.0.2). Детали — TEST_RESULTS_H6.txt.

| Набор | Python 3.11.6 | Python 3.12.16 | Эталон |
|---|---|---|---|
| H.6 (146 исходных + контроль полноты + 6 H.6.1.1 + 21 H.6.1.2) | 174 passed | 174 passed | 146 сценариев — все, без изменений |
| H.2 regression | 159 passed, 1 skipped | 159 passed, 1 skipped | 159+1sk |
| H.3 regression | 150 passed | 150 passed | 150 |
| H.5 regression | 85 passed | 85 passed | 85 |
| Сквозная интеграция H.2→H.3→H.5→H.6 (группа L) | passed | passed | — |
| AST safety (J-09/J-10) + закрытые словари (J-11/J-13) | passed | passed | — |

0 skip, 0 fail в наборе H.6 (в т.ч. НИ ОДНОГО скрытого skip/xfail:
ослабления assertions и исключения тестов из запуска отсутствуют).
Новые тесты H.6.1.2 добавлены ОТДЕЛЬНЫМ файлом; существующие
acceptance-тесты не удалялись и не объединялись; единственное
изменение существующего теста — исправление ошибочного ожидания
`test_q7_entry_rejected_preserved_with_exit_indeterminate` →
`test_q7_exit_indeterminate_overrides_entry_rejected` (шесть
корректирующих тестов H.6.1.1 сохранены в количестве шести).

## 7. Подтверждение сохранения 146 исходных acceptance-сценариев

* контроль полноты `test_matrix_completeness.py` (НЕ изменялся) —
  passed на обеих версиях: ровно 146 уникальных ID A-01…L-08,
  состав групп A-25/B-9/C-9/D-15/E-14/F-14/G-9/H-12/I-10/J-13/K-8/L-8,
  нумерация непрерывна, дубликатов нет; файлы
  `test_h611_corrections.py` и `test_h612_corrections.py` вносят 0 ID
  в шаблон матрицы;
* все 146 сценариев проходят на обеих версиях в составе 174;
* нормативные документы H.6.0.2 (матрица acceptance, матрица
  семантики, ТЗ архитектуры) побитово не изменялись.

## 8. Обязательные дополнительные проверки

1. Закрытые наборы: `DecisionKind` — 6 значений;
   `DECISION_REASON_CODES` — 20 кодов; наборы категорий Q-6 — без
   изменений (проверено интроспекцией и тестами J-11/J-13).
2. Deep immutability: J-06/J-07 + `test_t12_trace_deeply_immutable`.
3. AST safety: J-09/J-10 — passed на обеих версиях; в
   `decision_engine/*.py` нет запрещённых импортов/вызовов.
4. RESET и append-only журнала: L-02, K-группа,
   `test_t12_state_error_reset_restores_processing`,
   `test_t12_state_error_no_journal_record` (digest до/после).
5. Детерминизм и отсутствие скрытых буферов: K-01…K-08, L-04;
   `test_t12_trace_order_stable_on_replay`.
6. Исправления не затрагивают H.2/H.3/H.5: git-статус против
   исходного HEAD содержит ровно 2 изменённых + 1 новый файл кода в
   `decision_engine/`; полное рекурсивное сравнение защищённых
   каталогов — побитовое совпадение; регрессии зелёные (§6).

## 9. Известные ограничения

1. Диагностика exit-правила в трассе использует нормативную схему
   записи (8 полей): поле `condition_id` несёт идентификатор правила
   (rule_id), поле `operator` — нормативный предикат правила
   `is_true`; priority/position правил сохраняются в
   `exit_part.fired_rules` / `exit_part.primary_rule` (для
   сработавших правил — без изменений модели). Расширение схемы
   записи трассы отдельными полями правила меняло бы публичную схему
   `DecisionResult` и не требовалось заданием.
2. Дедупликация объединённой трассы — по ПОЛНОМУ равенству записи
   (все 8 полей). Две оценки одного условия с одинаковым результатом
   на одном событии дают одну запись; оценки с разными исходами/по
   разным операндам сохраняются раздельно.
3. `_apply_state_updates_safely()` покрывает пути обновления
   состояния в `decide()`; конструкторные ошибки P-13.6
   (`register_expected_condition_keys`) остаются ошибками
   КОНСТРУИРОВАНИЯ (до `decide()`), как и прежде.
4. L-06 проверяет эталонные счётчики регрессий (159+1sk/150/85) на
   текущем интерпретаторе; счётчик набора H.6 в L-06 не проверяется
   (эталон растёт коррекциями — 174 на H.6.1.2).
5. Производительность trace readback (P-21, R-13) — без изменений;
   оптимизация H.5 — отдельное ТЗ (G-6).
