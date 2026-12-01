# SAMSUNG V4 — STAGE H.6.0 / H.6.0.1
# H6_DECISION_ENGINE_ARCHITECTURE_TZ_DRAFT — ТЗ НА РЕАЛИЗАЦИЮ H.6 (Decision Engine)

**Дата:** 2026-12-01 (редакция H.6.0.1).
**Статус:** ФИНАЛЬНАЯ РЕДАКЦИЯ H.6.0.1. Открытые вопросы Q-1…Q-7
зафиксированы владельцем в рамках коррекции H.6.0.1; предложения
P-1…P-29 приведены в согласованную с этими решениями форму и составляют
единую непротиворечивую архитектуру, готовую к реализации. Пакет
подлежит приёмке владельцем (проверка ZIP), после которой настоящий
документ — нормативная основа ТЗ H.6.1 без повторного архитектурного
аудита.
**База:** исследование кода — HEAD
`a86a1142c459a95a60146fdc0bb489aa7dec2dd9`; поставка коррекции —
относительно HEAD `c32aadbe842ae5cb5a35f48532ecec25c7525ef2` (между
ними изменены ТОЛЬКО документы H.6; код не менялся).
**Изменения H.6.0.1:** P-13 (канонический `condition_key`), фиксация
Q-1…Q-7, пересчёт acceptance-матрицы (146 тестов), пересчёт модулей
(10), междокументная сверка — см. `H6_0_1_CHANGE_REPORT.md`.
**Роль документа:** после приёмки — основа однозначного ТЗ на
реализацию H.6 БЕЗ повторного архитектурного аудита (задание §1/§12).

Маркировка: **[ФАКТ]** — подтверждено кодом принятых этапов
(H6_SOURCE_CONTRACT_MAP.md); **[ПРИНЯТО]** — принятые решения
H.2/H.3/H.5; **[ПРЕДЛОЖЕНИЕ]** — архитектурное решение H.6 (в редакции
H.6.0.1 согласовано с Q-1…Q-7 и с остальными предложениями); 
**[ЗАФИКСИРОВАНО]** — решение владельца (Q-1…Q-7, H.6.0.1),
обязательное для H.6.1.

---

## 1. ЦЕЛЬ И ГРАНИЦЫ

### 1.1. Назначение H.6 [ПРЕДЛОЖЕНИЕ, соответствует заданию §4]

Decision Engine — отдельный логический слой МЕЖДУ вычисленными
результатами блоков Runtime (H.3, доставленными H.5) и последующими
компонентами системы. H.6 интерпретирует `block_outputs` по логике
`DefinitionDocument` (entry_logic / exit_logic) со значениями
`ValidatedProfile.normalized_params` и формирует ФОРМАЛИЗОВАННОЕ
РЕШЕНИЕ с машиночитаемым объяснением его формирования.

Поток (без изменения принятых этапов):

```
H.2 Definition + ParameterProfile
        │  (validate_profile → ValidatedProfile — принятый контракт)
        ▼
H.3 Runtime исполняет блоки события  ──►  block_outputs
        ▼
H.5 доставляет события и orchestration (DispatchOutcome, ровно один на событие)
        ▼
H.6 Decision Engine: вход → условия → mandatory/veto/scoring/exit → РЕШЕНИЕ + объяснение
        ▼
(будущие слои — вне H.6; H.6 брокерских заявок не создаёт и позициями не управляет)
```

### 1.2. Строго ВХОДИТ в H.6

1. Новый пакет `decision_engine/` в корне репозитория (рядом с
   `runtime_orchestration/`), только stdlib.
2. Вычисление условий (10 операторов `ConditionOperator`), логики
   mandatory/veto/scoring_groups, exit-правил — строго по
   `H6_DECISION_SEMANTICS_MATRIX.md` (норматив после приёмки пакета).
3. Компоненты §5 (10 модулей): DecisionInputAdapter, ConditionEvaluator,
   EntryLogicEvaluator, ExitLogicEvaluator, ScoringEvaluator,
   DecisionEngine, DecisionResult (модель), DecisionJournal,
   DecisionState, иерархия ошибок.
4. Интеграция с H.5 БЕЗ изменения H.5: потребление `EventLoopResult`,
   выравнивание «событие ↔ исход», trace readback (P-21).
5. Собственное состояние решений (DecisionState) с изоляцией по
   runtime_instance_id и сбросом по RESET.
6. Полная acceptance-матрица (H6_ACCEPTANCE_MATRIX.md, 146 тестов)
   как тесты.
7. Отчёты и SHA-256-манифест (§8).

### 1.3. Строго НЕ входит (запреты задания §3, без исключений)

* изменение/удаление любых файлов Stage A, H.2, H.3, H.5; изменение
  любых принятых контрактов; переписывание Runtime/Orchestration;
* торговые стратегии/индикаторы; оптимизация параметров; пороги и
  веса «по умолчанию»; любые торговые значения в коде H.6;
* Backtest Engine, исторический загрузчик, Portfolio/Position/Risk/
  Order Engine; брокерское исполнение, API-заявки, LIVE, реальные
  ордера; FORCE_TRADE и любые обходы условий принятия решений;
  выводы о прибыльности;
* потоки/async/случайность/системное время в вычислении решения;
  скрытая буферизация событий; look-ahead;
* lifecycle-переходы из H.6 (никаких initialize/start/reset/…);
  обращения к приватным полям принятых пакетов;
* вторая система валидации/нормализации профилей.

Режим проекта: READ ONLY / RESEARCH ONLY / VIRTUAL EXECUTION ONLY.

## 2. ПРИНЯТЫЕ КОНТРАКТЫ, КОТОРЫЕ H.6 ИСПОЛЬЗУЕТ (только публичные API)

| Назначение | Контракт | Источник |
|---|---|---|
| Логика решения | `DefinitionDocument.blocks/entry_logic/exit_logic`, `BlockInstance`, `BlockRole`, `ConditionOperator` | H.2 `strategy_definitions/model.py` [ФАКТ] |
| Значения параметров | `ValidatedProfile.normalized_params`, `profile_hash`, `config_hash` | H.2 `parameter_profiles/validate.py` [ФАКТ] |
| Проверка параметров | `validate_profile(profile, definition, registry)` — РОВНО ОДИН вызов в конструкторе H.6 (P-17) | H.2 [ФАКТ] |
| Домены блоков | `BlockRegistry.require(block_id, block_version).outputs/.stateful`, `param_specs` | H.2 `block_registry/` [ФАКТ] |
| Кросс-проверка идентичности | `RuntimeInstance.profile_hash/.config_hash/.definition_hash/.runtime_instance_id/.instrument_id/.execution_run_id/.lifecycle_status` | H.3 `instance.py:201-252` [ФАКТ] |
| Результаты блоков | `execution_trace()` (append-only, публичный) — запись события содержит block_outputs | H.3 `instance.py:756-788` [ФАКТ] |
| Исходы доставки | `DispatchOutcome`, `EventLoopResult`, `deterministic_stream_merge` | H.5 [ФАКТ] |
| Привязка события | `RuntimeEvent` (event_id, event_type, sequence_number, stream_epoch, event_time) | H.3 [ФАКТ] |
| Примитивы | `canonical_sha256`, `deep_freeze`, `jsonable_copy`, `validate_json_value`, `split_strategy_param_name` | H.2 `validators/` [ФАКТ] |
| Fixture-среда тестов | каталог H.3 `runtime_test_fixture_catalog_v1.json` + `BlockRegistry(allow_fixtures=True)` + `RUNTIME_TEST_EXECUTORS` | H.3 [ПРИНЯТО] |

**Запрещено:** приватные поля (`_state`, `_trace`, `_validated`,
`_block_params`, `_instances` и т.п.); дублирование H.3-проверок;
альтернативные модели существующих сущностей (задание §5).

## 3. МОДЕЛЬ РЕШЕНИЯ (DecisionResult)

### 3.1. Таксономия решений [ЗАФИКСИРОВАНО Q-6, H.6.0.1]

Словарь решений H.6 — ЗАКРЫТЫЙ, из шести значений. Статусы
ENTRY_APPROVED / EXIT_APPROVED НЕ вводятся: «approved» подразумевает
инстанс одобрения, уполномоченный разрешить торговое действие; в
принятой базе такого слоя нет (нет Risk/Portfolio/Approval Engine), и
H.6 им не является — введение APPROVED создало бы ложный контракт
«разрешения». Статус HOLD не вводится: синоним NO_DECISION, два имени
для одного состояния в закрытом словаре недопустимы (прецедент
строгости reason-словарей H.5 [ФАКТ]).

| Значение | Семантика |
|---|---|
| `NO_DECISION` | решение не запрашивалось или не могло быть сформировано по ШТАТНОЙ причине, определённой контрактом: неопределённость (INDETERMINATE) в гейтах, событие не является точкой решения (граница сессии, RESET, каденция), exit-логика не оценивалась, секция отсутствует |
| `ENTRY_CANDIDATE` | вычислительная логика входа выполнена, условия входа прошли: все гейты пройдены (mandatory TRUE, veto без TRUE, score >= порог). НЕ означает отправку ордера |
| `ENTRY_REJECTED` | входная логика вычислена, но условия не выполнены: явная блокировка (mandatory FALSE / veto TRUE / score < порога) — с причинами |
| `EXIT_CANDIDATE` | вычислительная логика выхода выполнена, exit-условие сработало: хотя бы одно правило дало bool-true. НЕ означает закрытие позиции |
| `EXIT_REJECTED` | exit-логика ВЫЧИСЛЕНА (все применимые правила оценены достоверно, данные доступны), но ни одно правило не сработало [ЗАФИКСИРОВАНО Q-7] |
| `DECISION_ERROR` | вычисление не завершено из-за нарушения инварианта или внутренней ошибки; НИКОГДА не сопровождается ENTRY_*/EXIT_* и не может дать ENTRY_CANDIDATE/EXIT_CANDIDATE в обход обязательных условий |

H.6 — вычислительный Decision Engine, а не исполнитель брокерских
операций: H.6 не знает о брокерском подтверждении, не меняет lifecycle
H.3, не открывает и не закрывает реальные или sandbox-позиции.

* **Первичное поле decision при одновременных entry/exit исходах** —
  фиксированный приоритет: `DECISION_ERROR > EXIT_* > ENTRY_* >
  NO_DECISION`; полная картина — в отдельных частях результата (G-9,
  P-27).

### 3.2. Структура DecisionResult [ПРЕДЛОЖЕНИЕ P-29]

```
DecisionResult (frozen, deep-freeze):
  decision: DecisionKind                  # первичное значение (приоритет §3.1)
  entry_part: EntryDecisionPart | None    # None — entry не оценивался
      status: PASSED | BLOCKED | INDETERMINATE | NOT_EVALUATED
      reasons: Tuple[DecisionReason, ...] # машиночитаемые коды + узлы
  exit_part: ExitDecisionPart | None
      status: FIRED | NOT_FIRED | INDETERMINATE | NOT_EVALUATED
      fired_rules: Tuple[{rule_id, instance_id, output_name, priority, position}]
      primary_rule: ... | None            # по (priority asc, rule_id lex asc) — Q-4
  score: float | None                     # Σ weight×fire; None — scoring не оценивался
  threshold: float | None
  conditions_trace: Tuple[{condition_id, instance_id, output_name, operator,
                           value, operand, outcome, reason}]      # полная трасса
  decision_sha256: str                    # canonical_sha256(payload без системного времени)
  # привязка к событию (P-20):
  runtime_instance_id, execution_run_id, instrument_id: str
  event_id, event_type: str; sequence_number, stream_epoch: int
  state_version_after: int                # ТОЛЬКО из DispatchOutcome (не пересчёт)
  decision_config_sha256: str             # G-10
```

**Словарь причин `DECISION_REASON_CODES` (закрытый; расширение —
только новой редакцией ТЗ; прецедент REASON_CODES H.5 [ФАКТ]):**

`ENTRY_GATES_PASSED, MANDATORY_NOT_TRUE, VETO_TRUE,
SCORE_BELOW_THRESHOLD, ENTRY_INDETERMINATE, EXIT_RULE_FIRED,
EXIT_NO_RULE_FIRED, EXIT_INDETERMINATE, EXIT_VALUE_MISSING,
EXIT_TYPE_MISMATCH, CONDITION_VALUE_MISSING, CONDITION_TYPE_MISMATCH,
CONDITION_NON_FINITE, CONDITION_OPERAND_MISSING,
CONDITION_PRIOR_STATE_MISSING, NOT_EVALUATED, SESSION_BOUNDARY,
CADENCE_NOT_SELECTED, DECISION_INTERNAL_ERROR, DECISION_INPUT_INVALID`

Изменения словаря в H.6.0.1: добавлены `ENTRY_GATES_PASSED`
(положительный агрегат для ENTRY_CANDIDATE, требуется закрытым набором
Q-6), `CONDITION_OPERAND_MISSING` (использовался семантикой 6.1.2,
но отсутствовал в словаре H.6.0 — несоответствие устранено),
`CADENCE_NOT_SELECTED` (Q-5: событие, не выбранное каденцией);
ИСКЛЮЧЁН `SCORING_THRESHOLD_MISSING` (по Q-1 отсутствие/некорректность
порога — DecisionConfigError при КОНСТРУИРОВАНИИ, до какого-либо
решения; решение-время недостижимо).

**Закрытые наборы reason_code по категориям [ЗАФИКСИРОВАНО Q-6]:**

| Категория | Допустимые reason_code |
|---|---|
| `ENTRY_CANDIDATE` | ровно `ENTRY_GATES_PASSED` (детали — в conditions_trace) |
| `ENTRY_REJECTED` | непустое подмножество {`MANDATORY_NOT_TRUE`, `VETO_TRUE`, `SCORE_BELOW_THRESHOLD`} |
| `EXIT_CANDIDATE` | ровно `EXIT_RULE_FIRED` (детали сработавших правил — в exit_part) |
| `EXIT_REJECTED` | ровно `EXIT_NO_RULE_FIRED` |
| `NO_DECISION` | непустое подмножество {`ENTRY_INDETERMINATE`, `EXIT_INDETERMINATE`, `NOT_EVALUATED`, `SESSION_BOUNDARY`, `CADENCE_NOT_SELECTED`} |
| `DECISION_ERROR` | непустое подмножество {`DECISION_INTERNAL_ERROR`, `DECISION_INPUT_INVALID`} |

Инварианты закрытых наборов: `DECISION_ERROR` никогда не
сосуществует с ENTRY_*/EXIT_*; `ENTRY_CANDIDATE` невозможен без
полного прохода гейтов; причины уровня условий (CONDITION_*) живут в
conditions_trace и в parts агрегируются как ENTRY_INDETERMINATE /
EXIT_INDETERMINATE; коды причин доставки журнала для не-accepted
событий — из ЗАКРЫТОГО словаря H.5 (OK/H3_REJECTED/
NO_INSTANCE_FOR_KEY/NO_ACTIVE_TARGET/AMBIGUOUS_TARGET [ФАКТ]), а не из
DECISION_REASON_CODES. Нарушение набора при сборке результата —
отказ создания (fail-closed).

### 3.3. Иммутабельность

Все результаты deep-frozen (прецедент H.2/H.3 [ФАКТ]); повторная
выдача не позволяет изменить внутреннее состояние; выданные ранее
объекты никогда не переписываются.

## 4. СЕМАНТИКА (НОРМАТИВНАЯ ЧАСТЬ)

Вся операционная семантика H.6 — по `H6_DECISION_SEMANTICS_MATRIX.md`
(§6.1–6.10 этого документа): трёхзначная логика условий, пооператорные
таблицы, AND-конъюнкция mandatory, OR-объединение veto с политикой
Q-2 (INDETERMINATE = воздержание с диагностикой), конъюнкция в
scoring-группе и `score = Σ weight×fire` с порогом-параметром профиля,
имя порога из конфигурации H.6 с валидацией при конструировании (Q-1),
порядок гейтов mandatory→veto→scoring, семантика CROSSES_* с
DecisionState и каноническим condition_key (P-13.0), предикат и
порядок exit-правил с направлением priority Q-4 и лексикографическим
разрешением ничьих, каденция BAR_ONLY/BAR_AND_TICKS (Q-5), дедуп
event_id, сброс по RESET, различение EXIT_REJECTED/NO_DECISION (Q-7).
Эти пункты после приёмки пакета становятся нормативными для H.6.1;
здесь не дублируются.

## 5. КОМПОНЕНТНАЯ АРХИТЕКТУРА (пакет `decision_engine/`)

Принцип: простая, детерминированная, проверяемая архитектура; без
монолитного класса; без дублирования H.2/H.3/H.5 (задание §7). Число
компонентов — минимально достаточное: **10 модулей** (в редакции
H.6.0 ошибочно указывалось «9» при десяти перечисленных; канонический
перечень — 10, состав не менялся; обоснование — README §4).

### 5.1. `errors.py` — иерархия ошибок [P-23]

```
DecisionEngineError(Exception)
├── DecisionConfigError      # конфигурация/артефакты (конструирование):
│                            # невалидная привязка выхода, отсутствующий
│                            # или некорректный порог (Q-1), несогласованность
│                            # хешей
├── DecisionInputError       # некорректный вход decide()/адаптера
├── DecisionStateError       # дубликат решения, расстройка курсора trace,
│                            # несогласованный stream_epoch → приостанавливает
│                            # решения по экземпляру до пересброса владельцем
└── DecisionEvaluationError  # внутренний дефект вычислителя (перехватывается
                             # в DECISION_ERROR решения)
```
Правила: fail-closed; никакой подмены дефолтами; причины в сообщениях
с контекстом (прецедент H.3/H.5 errors.py [ФАКТ]).

### 5.2. `decision_model.py` — модель результата

`DecisionKind`, `DecisionStatus`-enum'ы, `DecisionReason`,
`DecisionResult`, `EntryDecisionPart`, `ExitDecisionPart`, сборка
`decision_sha256` через `canonical_sha256`; deep-freeze; валидация
структуры и ЗАКРЫТЫХ НАБОРОВ причин категории (Q-6) при создании
(fail-closed: частично валидный результат не существует). Зависимости:
только H.2 `validators` + stdlib.

### 5.3. `decision_config.py` — конфигурация и привязки выходов [P-1, P-17, Q-1]

`DecisionOutputBinding`: карта `{condition_id|rule_id → output_name}`
(frozen); валидация против `BlockRegistration.outputs` (fail-closed);
правило одновыходных блоков (P-2). `DecisionConfig`: binding + имя
параметра-порога scoring (`scoring_threshold_param` — ЯВНОЕ поле,
Q-1: жёсткое глобальное имя не вводится) + cadence_mode
(BAR_ONLY | BAR_AND_TICKS, Q-5) + policy_version; сборка
`decision_config_sha256`. Конструктор `DecisionEngine` выполняет:
`validate_profile` (ровно один раз) → кросс-проверка
profile_hash/config_hash против instance (P-17) → при наличии
scoring_groups: проверка, что параметр с именем из конфигурации
СУЩЕСТВУЕТ в normalized_params, является числом (int|float, не bool)
и конечен; иначе DecisionConfigError (Q-1) → fail-closed при любом
нарушении (DecisionConfigError).

### 5.4. `decision_input.py` — DecisionInputAdapter [P-21]

Публичный API (черновик):
```
class DecisionInputAdapter:
    def align(self, batch: Sequence[RuntimeEvent],
              result: EventLoopResult) -> Tuple[Tuple[RuntimeEvent, DispatchOutcome], ...]
        # zip(deterministic_stream_merge(снимок батча), result.outcomes) — 1:1 [ФАКТ]
    def build_input(self, *, instance, event, outcome,
                    bindings) -> DecisionInput
        # accepted+kind="event": поиск записи в execution_trace() с курсором
        # (event_id+stream_epoch+state_version_after) → block_outputs;
        # kind="reset" → ResetSignal; не-accepted → DeliveryFailure
```
Вход `DecisionInput` (frozen): block_outputs текущего события,
event, привязка instance (публичные свойства). Запреты: private-поля,
буферизация между батчами, повторное чтение назад по trace.

### 5.5. `condition_evaluator.py` — ConditionEvaluator [P-3..P-6]

Чистые функции оценки одного условия/узла: операторы IS_TRUE…CROSSES_BELOW
по таблицам §6.1.2; трёхзначная логика Клини для групп AND/OR;
проверки типов (bool≠число), isfinite, missing; использование
`split_strategy_param_name` для операнда; возврат
`ConditionOutcome` {outcome, reason, value, operand, prior_used}.
Без состояния (кроме чтения переданного снимка DecisionState для
CROSSES_*; ключ снимка — полный condition_key P-13.0). Тестируемость —
чистая функция (таблица тестов группы A).

### 5.6. `logic_evaluator.py` — EntryLogicEvaluator + ExitLogicEvaluator [P-7, P-8, P-15, P-16]

* EntryLogicEvaluator: обход mandatory (AND всех узлов), veto (OR,
  политика INDETERMINATE — Q-2: воздержание с сохранением диагностики),
  в фиксированном порядке; возвращает статусы + причины по узлам;
  делегирует условия ConditionEvaluator, группы — трёхзначной логике.
* ExitLogicEvaluator: вычисление всех правил (привязка выхода, предикат
  bool=true), сортировка по (priority asc, rule_id лексикографически
  asc — Q-4), выбор первичной причины, полный список сработавших
  правил в диагностике.

### 5.7. `scoring_evaluator.py` — ScoringEvaluator [P-9, P-10]

Конъюнкция условий группы; score = Σ weight×group_value в порядке
определения; INDETERMINATE-группа → воздержание; weight из
normalized_params (повторная проверка float, min>=0); порог — из
normalized_params по имени из DecisionConfig (Q-1; существование/тип/
конечность проверены при конструировании — повторная проверка в
вычислителе — защита глубины); сочетание с гейтами — порядок
mandatory→veto→scoring.

### 5.8. `decision_state.py` — DecisionState [P-13, P-19]

В памяти процесса; изоляция по runtime_instance_id; хранение
prev-наблюдений CROSSES_* с внешним ключом
`(runtime_instance_id, stream_epoch, condition_key)`, где
`condition_key = (condition_id, instance_id, output_name, operator,
operand_param)` (P-13.0 — канонический идентификатор условия, введён
коррекцией H.6.0.1); обработка ResetSignal (очистка экземпляра);
реестр обработанных (instance, epoch, event_id); флаг «решения
приостановлены» после DecisionStateError. Правила: никакого I/O,
никакого системного времени, никакого разделения между экземплярами;
детерминированность при повторном прогоне (включая сверку множества
ключей condition_key — P-13.6).

### 5.9. `decision_engine.py` — DecisionEngine (оркестратор решения)

Единственная публичная точка:
```
DecisionEngine(config, definition, profile, specification_registry)
    .decide(input: DecisionInput) -> DecisionResult
```
Порядок: типовые проверки входа → каденция/тип события
(SESSION_* → NO_DECISION/SESSION_BOUNDARY; RESET_REQUESTED → сброс
состояния без решения — Q-5; событие не выбрано каденцией →
NO_DECISION/CADENCE_NOT_SELECTED) → дедуп (P-19) → условия →
mandatory → veto → scoring → exit → сборка DecisionResult с трассой →
возврат. Перехват DecisionEvaluationError на уровне ОДНОГО решения →
DECISION_ERROR (изоляция, прецедент H.5 per-event isolation [ФАКТ]).
НЕ выполняет: lifecycle, I/O, время, случайность, сеть, брокера.
Главный класс НЕ монолитен: вычисления — в 5.5–5.7, состояние — в
5.8, вход — в 5.4.

### 5.10. `decision_journal.py` — DecisionJournal (DecisionTrace) [P-26]

Append-only журнал решений per instance (прецедент execution_trace
H.3 [ФАКТ]): deep-frozen записи, конкатенация кортежа, никогда не
очищается; публичное чтение `journal_for(runtime_instance_id)`;
запись содержит DecisionResult.as_dict() + reason_code доставки для
не-accepted событий (P-22; коды доставки — словарь H.5). Связь с
decision_config_sha256 — полная воспроизводимость прогона решений.

## 6. ИНТЕГРАЦИЯ С H.5 (Канонический сценарий запуска) [P-21, P-22]

```
# glue-код владельца (не меняет H.5):
events  = bar_source.events()                      # H.5 InMemoryBarSource
result  = event_loop.run(batch)                    # H.5 SequentialEventLoop
pairs   = adapter.align(batch, result)             # H.6 выравнивание 1:1
for event, outcome in pairs:
    if outcome.accepted and outcome.kind == "event":
        inp   = adapter.build_input(instance=..., event=event, outcome=outcome)
        res   = engine.decide(inp)                 # H.6 решение
        journal.append(res)
    elif outcome.kind == "reset":
        state.on_reset(outcome)                    # H.6 сброс DecisionState
    else:
        journal.append_delivery_failure(event, outcome)   # P-22
```
Гарантии: H.5 не изменяется; exactly-one-outcome-per-event сохраняется;
T-2/T-2.1 не затрагиваются; решение привязано к
(runtime_instance_id, event_id, stream_epoch, state_version_after);
никакой скрытой буферизации; никакой повторной доставки.

## 7. ДЕТЕРМИНИЗМ И ИЗОЛЯЦИЯ (обязательные свойства)

Каждое свойство из задания §8 покрывается явно (механизм → тест):

| Свойство | Механизм | Тест-группа |
|---|---|---|
| Одинаковый вход+state → одинаковое решение | чистые вычислители; DeepFreeze; decision_sha256 | K, L |
| Нет системного времени в вычислении | время только из event_time; метаданные отдельно | J (AST), K |
| Нет случайности | нет random/uuid в ядре решений | J (AST) |
| Нет сети/файлов/брокера в ядре | только stdlib-вычисления; I/O отсутствует | J (AST) |
| Нет зависимости от порядка словарей | обход в порядке определения; явные сортировки | K |
| Изоляция runtime_instance_id / execution_run_id | ключи state/journal; identity [ФАКТ] | K |
| Нет утечки состояния между инструментами | instrument_id внутри identity; состояние per instance | K |
| Изоляция разных CROSSES-условий (одинаковый выход+оператор, разные condition_id/operand_param) | полный condition_key P-13.0 | E |
| Строгая обработка RESET и stream_epoch | kind="reset" → очистка; epoch в ключах | E, H |
| Иммутабельность результатов | deep-freeze; append-only журнал | J, K |
| Нет look-ahead | состояние — функция прошлых событий | K, L |
| Повторный прогон — побитово тот же след решений | decision_sha256 + journal digest + сверка множества condition_key | K, L |

## 8. ПЛАН ПОСТАВКИ H.6.1 (после приёмки этого ТЗ)

1. Код: пакет `decision_engine/` (модули §5) — только новые файлы.
2. Тесты: `decision_engine/tests/` — полная acceptance-матрица
   (H6_ACCEPTANCE_MATRIX.md, 146 тестов), fixture-only среда (каталог
   H.3, allow_fixtures=True, RUNTIME_TEST_EXECUTORS), SHA-гейт conftest
   (прецедент H.5).
3. Regression: H.2 = 159 passed + 1 skipped; H.3 = 150 passed;
   H.5 = 85 passed (84 сценария + 14b); H.6 — все тесты матрицы;
   Python 3.11.6 и 3.12.16, недоступность версии фиксируется честно.
4. Отчёты: README_STAGE_H6.md, IMPLEMENTATION_REPORT_H6.md,
   TEST_RESULTS_H6.txt, PREVIOUS_STAGES_IMMUTABILITY_REPORT_H6.txt
   (SHA-256 до/после), TEST_RUN_INSTRUCTIONS.md, SHA256_MANIFEST.txt,
   CHANGE_REPORT_H6.md.
5. ZIP в чат; GitHub не изменяется.
6. Критерии завершения: все пункты матрицы зелёные; 0 изменений
   принятых файлов (SHA-сверка); AST-запреты соблюдены; детерминизм/
   изоляция подтверждены тестами; документация отражает РЕАЛЬНОЕ
   поведение. Любой невыполненный пункт — blocker, не обход.

## 9. СТАТУС УТВЕРЖДЕНИЯ (по состоянию на H.6.0.1)

1. Открытые вопросы Q-1…Q-7 — ЗАФИКСИРОВАНЫ владельцем
   (H6_GAP_AND_RISK_REGISTER.md, часть III); повторного запроса не
   требуют.
2. Предложения P-1…P-29 — согласованы между собой и с Q-1…Q-7 в
   единой редакции H.6.0.1; остаточная процедура — приёмка пакета
   владельцем (проверка ZIP).
3. Имя пакета `decision_engine/` и состав модулей §5 — зафиксированы:
   10 модулей.
4. Формат decision_config — зафиксирован: `scoring_threshold_param`
   (явное имя порога, Q-1), `cadence_mode` (BAR_ONLY/BAR_AND_TICKS,
   Q-5), `policy_version`, `output_bindings`.

После приёмки настоящий документ становится нормативным ТЗ H.6.1
без повторного аудита.
