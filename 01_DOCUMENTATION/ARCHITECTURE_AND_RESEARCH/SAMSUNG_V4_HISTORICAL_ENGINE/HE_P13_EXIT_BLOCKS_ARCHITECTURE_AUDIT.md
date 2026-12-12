# SAMSUNG V4 CORE — HISTORICAL ENGINE
# HE-P13 — EXIT BLOCKS ARCHITECTURE AUDIT & IMPLEMENTATION READINESS BLUEPRINT

Document status: отчёт этапа HE-P13 — read-only source-level аудит архитектуры
выходов из виртуальной позиции (Exit Family) и blueprint готовности к
реализации. Изменён/добавлен РОВНО один файл: этот отчёт. Ни один
существующий файл репозитория не изменён (см. §24, §25). Git-операции
(commit/push/PR/merge) не выполнялись. Абсолютные ограничения проекта
(READ ONLY DATA, RESEARCH ONLY, VIRTUAL EXECUTION ONLY, NO LIVE ORDERS,
NO REAL MONEY, NO BROKER EXECUTION, NO AUTOMATIC EXECUTION ACTIVATION)
соблюдены: ни один production-файл не изменён, исполнение не включалось,
новые блоки/параметры/стратегии не создавались.

**Revision v1.1 — localized correction** (baseline исправления:
`99615de6f53a1b6318247015ec4fd55f8086dd27`; diff к аудиторскому baseline
`26d08301` = только этот файл, все line references исходников валидны
без пересчёта). Исправлены три локальных противоречия, без изменения
семантики исходников и других шести блоков:
(1) `time_exit` — position-context признан ОБЯЗАТЕЛЬНОЙ зависимостью
(подтверждено повторно: в исходниках не существует способа получить
момент открытия позиции или счётчик баров позиции вне VirtualPosition —
единственный носитель — поле `opened_event_anchor`
`virtual_position/model.py:171`, недостижимое из блоков и decision
layer; grep `bars_in_position/max_bars/bars_since` по runtime,
decision_engine, production_blocks — 0; `bar_count` встречается только
как метаданные датасета/результатов `data_source.py:566-781`,
`results.py:477-1311`); утверждение о реализуемости `time_exit` без
position-context удалено; срез S-2 переведён в статус BLOCKED;
(2) формулировка «единственный отсутствующий класс артефактов» заменена
на «необходимое, но недостаточное условие» — readiness-критерии
дополнены зависимостями GAP-1/2/3/6;
(3) согласованы §5.3, §5.4, §12, §21, §22, §23. Финальный статус
исправленной ревизии НЕ назначается автоматически — его определяет
независимая проверка владельца; вердикт §27 относится к ревизии v1.0.

**Revision v1.2 — correction-2 (согласование Executive Summary,
Readiness Matrix и Dependency Matrix)** (baseline исправления:
`d4bc11f73553f9f5d2fc2971829f339f47f32f3f`; diff `99615de → d4bc11f7`
= только этот файл). Исправлены оставшиеся несогласованности между
§4.1, §5.3, §5.4 и обновлёнными §1/§21-§23, без изменения
подтверждённых исходниками фактов:
(1) §4.1 — утверждение «недостает ровно один класс артефактов»
заменено двухчастным выводом: (А) существующий decision pipeline
`Production Block → DecisionEngine → SignalInterpreter → RiskGate`
(exit-путь, signal interpretation, RiskGate integrity-only
pass-through, семь executors отсутствуют) и (Б) обязательные
отсутствующие зависимости GAP-1…GAP-6, GAP-8 с распределением по
конкретным блокам; GAP-7 — проектное ограничение, а не дефект;
(2) §5.3 — все семь строк приведены в соответствие с §5.4 и
индивидуальными разделами: initial_stop/fixed_target +GAP-5;
atr_stop +GAP-5, +OD-1; trailing_stop — полный набор
GAP-1/2/3/5/6 и OD-1…OD-5; break_even +GAP-5, +GAP-8, +OD-3;
partial_close +GAP-1/GAP-5(условный)/GAP-6, +OD-1/OD-2 (простой
executor недостаточен — PD-5/ED-5); time_exit +GAP-6, с явной
фиксацией неприменимости GAP-2/GAP-5; OD-8 снят со строки
initial_stop (семейный scope-вопрос, остаётся в §23);
(3) §5.4 — GAP-1 дополнен trailing_stop; GAP-3 ограничен
atr_stop/trailing_stop/time_exit (убрано неточное «(все 7)»); GAP-5
ограничен price-based с условным partial_close и явным исключением
time_exit; severity не менялись, GAP не объединялись;
(4) §6-§12, §16.3, §21.1, §21.2, §23 — синхронизированы с матрицами
(§9.2 trailing — полная карта зависимостей; §12.2 time_exit — GAP-6
+ неприменимость GAP-2/GAP-5; OD-2b блокирует trailing_stop; срезы
S-3/S-4/S-5/S-6 — обновлённые blocking decisions). Ни одного нового
алгоритма/конвенции/параметра не предложено. Verdict §27 обновлён
по итогам cross-section consistency review v1.2.

**Revision v1.3 — correction-3 (точность GAP-карты в Executive Summary).**
Уточнено описание распределения зависимостей GAP-1/2/3: шесть блоков
зависят от position-context; `atr_stop` и `trailing_stop` — от
исторического канала; `atr_stop`, `trailing_stop` и `time_exit` —
от stateful-семантики. Отдельно указано, что зависимости пересекаются,
а привязка `atr_stop` к цене входа остаётся условной по OD-4.
Матрицы §4.1/§5.3/§5.4 и §21 не менялись: исправлена только краткая
формулировка §1, чтобы она им соответствовала.

---

## 1. Executive Summary

**Главный вывод.** Архитектура выхода из позиции в репозитории существует
на двух раздельных уровнях, и её готовность принципиально различается:

1. **Decision-layer exit (контрактно полный, реализованный и тестируемый).**
   Выход — первоклассный тип решения: закрытая таксономия
   `DecisionKind` содержит `EXIT_CANDIDATE`/`EXIT_REJECTED`
   (`decision_engine/decision_model.py:39-47`); definition-схема
   содержит data-driven `exit_logic.rules`
   (`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/schemas/strategy_definition_v1.schema.json:68-81`);
   предикат срабатывания правила — `true` (bool) привязанного выхода
   блока (H6 матрица P-15; `decision_engine/logic_evaluator.py:15-19,
   373-480`); порядок правил зафиксирован Q-4: `(priority asc, rule_id
   lexicographically asc)` (`decision_engine/logic_evaluator.py:386-388`);
   exit-гейт выполняется на каждом решении независимо от entry
   (`decision_engine/decision_engine.py:519-525`); `EXIT_CANDIDATE →
   EXIT_SIGNAL` (`signal_interpretation/policy.py:118-124`); RiskGate
   для EXIT — integrity-only pass-through, вердикт `PERMITTED`
   гарантирован, `BLOCKED/INDETERMINATE` для EXIT невозможны
   (`risk_gate/gate.py:495-517`, `risk_gate/verdict.py:374-388`); H7.5
   умеет превращать EXIT-сигнал в закрытие позиции: side разворачивается
   от направления позиции, `quantity_basis="EXIT_REMAINING_POSITION"`
   (`virtual_execution/engine.py:720-739`, словари
   `virtual_execution/dictionaries.py:25-29`); VirtualPosition
   закрывает позицию переходом `CLOSED` с `remaining_qty = 0.0`
   (`virtual_position/state_machine.py:48-52, 255-274`,
   `virtual_position/model.py:536-537`).

2. **Position-layer exit execution (реализован, но жёстко выключен).**
   Полный протокол fill-before-advance существует и протестирован
   (`virtual_execution/engine.py:1185-1408`,
   `virtual_execution/composition.py:597-632`), но исполнение
   жёстко выключено константой модуля `EXECUTION_DISABLED = True`
   (`historical_engine/virtual_integration.py:159-163`), значение
   не является настройкой (`virtual_integration.py:206-212`), и H7.5
   возвращает `OrderNotCreatedOutcome(EXECUTION_NOT_PERMITTED)`
   (`virtual_execution/engine.py:497-510`). Это соответствует
   абсолютным ограничениям проекта.

**Отсутствующий класс артефактов — необходимое, но НЕДОСТАТОЧНОЕ
условие.** Подтверждено повторно (вслед за HE-P11 §6, C9): для появления
exit-решений в реальном прогоне не хватает класса артефактов
**production exit computation blocks**: каталожная запись семейства
`position_management_exit` со статусом ≥ `IMPLEMENTED` +
`implementation_ref` + `BlockExecutor`, производящий bool-выход,
привязываемый к exit-правилу. Всё ниже по потоку (binding, evaluation,
priority, signal mapping, risk pass-through, execution boundary,
audit) существует и протестировано. **Однако** это условие необходимо,
но само по себе недостаточно: реализация блоков дополнительно требует
разрешения зависимостей GAP-1, GAP-2, GAP-3, GAP-5, GAP-6 и GAP-8,
а для `partial_close` — жёстко GAP-4 (распределение по блокам —
§4.1-Б, §5.3/§5.4): без них ни один из семи блоков не может быть
корректно реализован в существующем контексте исполнения. Все семь
блоков семейства
(`initial_stop`, `fixed_target`, `atr_stop`, `trailing_stop`,
`break_even`, `partial_close`, `time_exit`) имеют статус `SPECIFIED`,
`fixture: false`, `stateful: false`, без `implementation_ref`
(`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/block_registry/data/block_catalog_initial_v1.json:852-1125`).
Исполнительная регистрация блока со статусом `SPECIFIED` запрещена
ядром: `UnsupportedBlock("статус SPECIFIED ONLY — исполнение
запрещено")`
(`Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/strategy_runtime/blocks.py:158-163`).

**Критические архитектурные разрывы (GAP), обнаруженные этим аудитом
сверх HE-P11:**

- **GAP-1 (Position context недоступен блокам).** `BlockExecutionContext`
  содержит ровно `(block_instance, role, params, event, state)`
  (`strategy_runtime/blocks.py:61-69`): позиция, направление, цена
  входа, остаточный объём и bars-in-position в контекст блока НЕ
  передаются, а decision layer сознательно position-blind
  (H6 матрица, P-15: «H.6 НЕ вычисляет "достиг ли цены стоп-уровень" —
  сравнение с рыночной ценой является НОВОЙ логикой»). Шесть из семи
  exit-блоков зависят от position-контекста (GAP-1):
  `initial_stop`, `fixed_target`, `break_even`, `time_exit`,
  `partial_close`, `trailing_stop`. Для `atr_stop` зависимость от
  цены входа условна и определяется OD-4 (якорем уровня). Исторический
  канал закрытых свечей (GAP-2) требуется двум блокам — `atr_stop` и
  `trailing_stop`; stateful-семантика/межсобытийное состояние (GAP-3)
  требуется `atr_stop`, `trailing_stop` и `time_exit`. В частности,
  `trailing_stop` дополнительно требует собственного межбарного
  обновления уровня. Эти зависимости пересекаются, а не являются
  взаимоисключающими. Канал доставки position-контекста в вычислительный
  блок в архитектуре отсутствует; его создание — новая архитектурная
  работа, не покрытая существующими контрактами.
- **GAP-2 (Исторический канал `candles_ohlcv_closed` не существует в
  runtime).** Каталожные `inputs: ["candles_ohlcv_closed"]`
  (`block_catalog_initial_v1.json:930, 978`) — декларативные
  метаданные: ни один consumer этого канала в коде отсутствует
  (grep по всем *.py вне каталога — 0 совпадений), а единственное
  событие с данными — `BAR_CLOSED` с payload текущего закрытого бара
  (`strategy_runtime/events.py:88-92`). Каталожное
  `required_history_hint` — «мёртвые метаданные: читателей в runtime
  НЕТ» (подтверждено `historical_engine/HE_P9_IMPLEMENTATION_REPORT.md:424`
  и повторно grep'ом этого аудита).
- **GAP-3 (Противоречие stateful=false против фактической семантики).**
  Каталог объявляет `atr_stop`, `trailing_stop` (и остальные пять)
  `stateful: false` (`block_catalog_initial_v1.json:941, 989`),
  но ATR требует накопления истории баров, а trailing — монотонных
  межбарных обновлений уровня. Будущий exit-блок станет первым
  stateful production-блоком (HE-P11 C10; runtime-механика stateful
  существует: `strategy_runtime/instance.py:569-579, 649-668`), каталожная
  запись потребует новой версии (монотонный promote,
  `block_registry/registry.py:88-106`).
- **GAP-4 (Частичное закрытие архитектурно отсутствует).** FSM
  VirtualPosition имеет ровно три state-changing перехода
  `OPENED/CLOSED/RESET_CLEARING` (`virtual_position/dictionaries.py:30-48,
  52`); CLOSED требует `after.remaining_qty == 0.0`
  (`virtual_position/model.py:536-537`); EXIT закрывает ВЕСЬ
  `remaining_qty` (`virtual_position/manager.py:1068`); `VirtualFill.quantity`
  = РОВНО `order.quantity`, «частичных нет — ED-5»
  (`virtual_execution/models.py:293-294`); словарные причины
  `PARTIAL_CLOSE_UNSUPPORTED`, `PARTIAL_EXECUTION_UNSUPPORTED`,
  `INCREASE_UNSUPPORTED`, `QUANTITY_DISTRIBUTION_UNSUPPORTED`
  закрыты fail-closed (`virtual_position/dictionaries.py:146-158`,
  `virtual_position/manager.py:856-862`; тест
  `test_group_e_state_machine.py:186-213`). Блок `partial_close`
  реализуем ТОЛЬКО после отдельного расширения контрактов PD-5/ED-5
  (protected, HE-P13 не имеет права менять их).
- **GAP-5 (Внутрибараная неоднозначность не определена).** Ни код, ни
  контракт, ни тесты не определяют порядок одновременных ценовых
  выходов на одном баре (стоп и цель в одном OHLC-баре, гэп через
  уровень). Выбирать удобный порядок запрещено (ТЗ HE-P13 §6/§11);
  это OWNER_DECISION_REQUIRED (OD-1).
- **GAP-6 (Несоответствие «decl»-выходов и bool-предиката).**
  Каталожные выходы называются декларациями (`stop_level_decl`,
  `target_level_decl`, `close_fraction_decl`, `exit_signal_decl`),
  тогда как ExitLogicEvaluator принимает только «достоверный
  bool-true привязанного выхода» (`logic_evaluator.py:15-19,
  419-433`: не-bool → `EXIT_TYPE_MISMATCH`, срабатывания нет).
  Семантика «declaration → сигнал» отклонена H6
  («Вариант „выход существует = правило сработало" отклонён»,
  H6_DECISION_SEMANTICS_MATRIX.md:519-521). Как декларативный выход
  превращается в bool-флаг — не определено; требуется решение
  владельца (OD-2) и/или новая версия каталожной записи.

**Готовность.** Ни один из семи блоков не является реализуемым «как есть»
без предварительных архитектурных решений (см. сводную таблицу §5.3 и
§21-§23). Реализуемого вертикального среза «без позиции и без истории»
НЕ СУЩЕСТВУЕТ: каждый из семи блоков по каталожной семантике зависит
либо от position-контекста (OD-2b: `initial_stop`, `fixed_target`,
`break_even`, `time_exit`, `partial_close`, `trailing_stop`;
для `atr_stop` — только если якорь уровня привязан к цене входа,
см. OD-4), либо от исторического канала/
состояния (GAP-2/GAP-3: `atr_stop`, `trailing_stop`; `time_exit`),
и все семь — от
bool-семантики выходов (OD-2) и значений параметров (OD-3). Полная карта
зависимостей, срезы, матрица owner-решений и план тестов — в §20-§23.

---

## 2. Baseline и repository integrity

| Item | Value |
| --- | --- |
| Repository | `cristal-hub/Samsung-V4-CORE`, branch `main` |
| Baseline HEAD (обязательный) | `26d083016a104226ba4f31b1f2a103f92909774b` — VERIFIED |
| Верификация baseline | commit `26d0830` добавляет ровно два файла поставки HE-P12 CORRECTION-2; SHA-256 обоих совпали с поставкой (`0d2e72ae…`, `e3881d6b…`); дерево чистое до начала работ |
| Предыдущий HEAD (HE-P12 CORRECTION-2) | `2b3aafbd4fca6fc32fb63eeea33b34317456f80e` — fast-forward до baseline выполнен без конфликтов |
| Baseline SHA-256 manifest | 1012 tracked-файлов зафиксированы (`git ls-files -z \| xargs -0 sha256sum` → `baseline_manifest_26d08301.txt`) |
| Все ключевые утверждения | повторно проверены в исходниках baseline (не из старых отчётов) |
| Рабочая копия для тестов | scratch-копия (вне репозитория), `PYTHONDONTWRITEBYTECODE=1`, `-p no:cacheprovider` |
| Line references | все ссылки `file.py:line` относятся к baseline `26d08301` (scratch-копия byte-identical рабочему дереву baseline) |
| Integrity после аудита | см. §24 (только один добавленный файл) и §25 |

## 3. Методология аудита

1. **Источник истины — исходники baseline.** Три принятых документа
   (HE-P10, HE-P11, HE-P12) изучены и использованы как карта областей;
   каждое ключевое утверждение повторно проверено в коде. Расхождений
   с HE-P11 §6 (C9/C10) не обнаружено; выводы HE-P12 (15 harness-тестов,
   полный регресс, filesystem safety) не затронуты этим аудитом.
2. **Статусы доказательств** (не смешиваются):
   - `VERIFIED_IN_SOURCE` — факт прямо читается в указанном коде;
   - `VERIFIED_BY_TEST` — существует тест в baseline, проверяющий факт
     (указан тест); запуск самих тестов этого аудита — отдельно, §25;
   - `VERIFIED_BY_REAL_RUN` — факт подтверждён фактическим прогоном в
     рамках HE-P13 (только регрессия baseline, §25);
   - `DOCUMENTED_ONLY` — описано в документации, в исходниках не
     найдено (например, часть каталожных `usage_constraints`);
   - `INFERRED` — архитектурный вывод из нескольких проверенных фактов
     (помечается явно);
   - `NOT_VERIFIED` — проверить не удалось;
   - `OWNER_DECISION_REQUIRED` — решает владелец; аудитор не выбирает.
3. **Покрытие.** Прочитаны: каталог и реестры блоков (specification +
   executive), стратегия definition/profile схемы и валидаторы,
   decision engine (таксономия, exit-оценка), signal interpretation,
   risk gate, virtual position (FSM, модель, journal, recovery),
   virtual execution (ордера, филлы, pricing, lifecycle, композиция),
   execution audit glue, audit ledger, runtime orchestration,
   historical engine (data source, clock, event driver, virtual
   integration, results), H6 матрица решений, конftest-фикстуры,
   связанные тесты. Полные тексты семи каталожных записей процитированы.
4. **Метод.** Параллельные исходные свипы по четырём независимым
   областям + собственная верификация критических утверждений (grep/Read
   с точными строками). Явные негативные результаты (grep не нашёл)
   фиксируются как отсутствие, а не как умолчание.
5. **Запрещённые действия соблюдены:** ни одного изменения кода,
   ни одного нового блока/параметра/значения, ни одного выбора
   торговых порогов, ни одного приоритета одновременных выходов.

---

## 4. Архитектура Exit Family

### 4.1. Два уровня exit-архитектуры (разделение HE-P11 C10, подтверждено)

| Уровень | Что делает | Состояние | Доказательство |
| --- | --- | --- | --- |
| Decision-layer exit | bool-выход блока → exit-правило → `EXIT_CANDIDATE` → `EXIT_SIGNAL` → `PERMITTED` → (H7.5) | Контракт+код+тесты полны; исполняемых производителей нет | `decision_engine/decision_model.py:39-47`; `logic_evaluator.py:373-480`; `signal_interpretation/policy.py:118-124`; `risk_gate/gate.py:495-517` — VERIFIED_IN_SOURCE; тесты F-01…F-13, A-2, D-1/D-9/D-10 — VERIFIED_BY_TEST |
| Position-layer exit | fill протокол (execution enabled) → `VirtualFill` → `vpm.apply` → `PositionTransition(CLOSED)` | Код+тесты полны; жёстко выключен | `virtual_execution/engine.py:469-801, 1185-1408`; `composition.py:597-632`; `virtual_integration.py:159-163, 626-634` — VERIFIED_IN_SOURCE |

**А. Уже существующий и подтверждённый decision pipeline
(`Production Block → DecisionEngine → SignalInterpreter → RiskGate`).**
Decision exit-путь существует и протестирован: exit-гейт выполняется
на каждом решении (`decision_engine/decision_engine.py:519-525`);
таксономия `EXIT_CANDIDATE`/`EXIT_REJECTED` (`decision_model.py:39-47`);
предикат срабатывания правила — bool-true привязанного выхода блока
(`logic_evaluator.py:15-19, 373-480`); signal interpretation
существует (`EXIT_CANDIDATE → EXIT_SIGNAL`, `policy.py:118-124`);
RiskGate для EXIT — integrity-only pass-through, `PERMITTED`
гарантирован, `BLOCKED/INDETERMINATE` для EXIT невозможны
(`risk_gate/gate.py:495-517`; `risk_gate/verdict.py:374-388`).
Сами семь production exit executors ОТСУТСТВУЮТ: в pipeline нет
исполняемого производителя bool-выхода (§1, §5.3).

**Б. Обязательные отсутствующие зависимости для полноценной реализации
Exit Family.** Добавление семи executors само по себе архитектуру НЕ
завершает. Каждая зависимость относится к конкретным блокам, а не ко
всем сразу (полная матрица — §5.3/§5.4; индивидуальные разделы —
§6-§12):

- **GAP-1 (position/entry-price context):** `initial_stop`,
  `fixed_target`, `break_even`, `time_exit`, `partial_close`,
  `trailing_stop`;- **GAP-2 (исторический канал закрытых свечей):** `atr_stop`,
  `trailing_stop`;
- **GAP-3 (согласование stateful-семантики с каталожными
  контрактами):** `atr_stop`, `trailing_stop`, `time_exit`;
- **GAP-4 (отдельная контрактная архитектура частичного закрытия;
  PD-5/ED-5 прямо запрещают):** `partial_close`;
- **GAP-5 (правила неоднозначности внутрибараного исполнения ценовых
  выходов):** price-based — `initial_stop`, `fixed_target`,
  `atr_stop`, `trailing_stop`, `break_even`; для `partial_close` —
  только если его семантика включает ценовой триггер; к `time_exit`
  не применим (выход определяется счётчиком баров, а не ценой);
- **GAP-6 (согласование декларативных выходов с bool-предикатом
  DecisionEngine):** все семь;
- **GAP-8 (решение об учёте комиссий для break_even):**
  `break_even`.

Общие для всех семи (не перечисленные как отдельные GAP):
каталожный promote записи ≥ `IMPLEMENTED` + `implementation_ref`,
definition wiring (role `exit_rule`) и OD-3 (значения параметров).
**GAP-7 (execution disabled)** — проектное ограничение (BY DESIGN),
а не дефект: затрагивает position-layer и не блокирует
decision-layer артефакты (§5.4).

Вывод HE-P11 C9 уточнён (v1.2): production exit computation block —
необходимое, но недостаточное условие (см. §1). Position-layer —
отдельная авторизация владельца, в HE-P13 не затрагивается.

### 4.2. Семейство и словари

- Семейство `position_management_exit` — один из восьми закрытых
  членов `BlockFamily` (`block_registry/model.py:58-66`, член на
  `:65`); enum в схеме каталога
  (`schemas/block_catalog_v1.schema.json:36`).
- Роль в definition: `BlockRole.EXIT_RULE = "exit_rule"`
  (`strategy_definitions/model.py:110-114`); валидация «exit-правило
  ссылается только на экземпляры роли exit_rule семейства
  position_management_exit» — `strategy_definitions/validate.py:170-192`
  (H2 `model.py:720-778` — дублирующая валидация на уровне definition).
- Exit-часть результата решения: `ExitPartStatus` = `FIRED`,
  `NOT_FIRED`, `INDETERMINATE`, `NOT_EVALUATED`
  (`decision_engine/decision_model.py:59-65`); причина-коды
  `EXIT_RULE_FIRED`, `EXIT_NO_RULE_FIRED`, `EXIT_INDETERMINATE`,
  `EXIT_VALUE_MISSING`, `EXIT_TYPE_MISMATCH` (`decision_model.py:79-100`).
- Приоритет exit над entry в primary-поле решения: `EXIT_* >
  ENTRY_*` (`decision_engine/decision_engine.py:721-760`); entry при
  неопределённом exit запрещён (`decision_engine.py:737-752`,
  контракты Q-7/P-16.6).
- Signal-словарь: `ENTRY_SIGNAL`, `EXIT_SIGNAL`, `NO_SIGNAL`,
  `ERROR_SIGNAL` — закрытые 4 значения
  (`signal_interpretation/policy.py:99-110`); таблица отображения
  `DECISION_TO_SIGNAL_KIND`: `EXIT_CANDIDATE → EXIT_SIGNAL`,
  `EXIT_REJECTED → NO_SIGNAL` (`policy.py:118-124`).
- Interpreter сознательно position-blind: правило 5 «Не анализирует
  виртуальные позиции» (`signal_interpretation/policy.py:137+`).

### 4.3. Порядок правил (Q-4) — что уже определено

Порядок проверки exit-правил детерминирован контрактом H6 P-16/Q-4
и кодом: сортировка `(priority asc, rule_id лексикографически asc)`;
все правила вычисляются (TRUE/FALSE/INDETERMINATE); первое сработавшее
становится primary; все сработавшие фиксируются в trace
(`logic_evaluator.py:15-19, 386-388, 447-456`;
H6_DECISION_SEMANTICS_MATRIX.md:522-540). Это порядок ПРАВИЛ, а не
разрешение внутрибараной неоднозначности ценовых уровней (см. §13,
§18.4).

---

## 5. Каталог семи Exit Blocks

### 5.1. Каталог: факты

- Файл: `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/block_registry/data/block_catalog_initial_v1.json`
  (1198 строк); `catalog_kind: "initial_catalog_v1"`,
  `schema_version: "block_catalog_v1"` (`:2-4, 1196-1198`).
- Всего 31 блок; все `status: "SPECIFIED"` (31 вхождение, других
  статусов в файле нет); 8 семейств, включая
  `position_management_exit` (7 блоков).
- `implementation_ref` в JSON не встречается НИ РАЗУ (grep 0);
  по схеме поле опционально и обязательно только для
  IMPLEMENTED/TESTED/ENGINE_SUPPORTED
  (`block_catalog_v1.schema.json:57`; `block_registry/model.py:319-325`).
- Поля «допустимые события» в схеме/каталоге НЕ существуют: closest —
  `inputs` (декларативный список каналов, consumer'ов не имеет, §4 GAP-2).
- Каталожный fingerprint:
  `catalog_sha256 = 39bc800aed4013db39517ca56e04cdd2cd204963c762b5d5233f9065308a6fdc`
  (`BLOCK_REGISTRY_SPECIFICATION.md:115-116`; метод
  `block_registry/registry.py:173-180`).
- Спецификация семейства НЕ определяет per-family поведение:
  BLOCK_REGISTRY_SPECIFICATION.md содержит только закрытый список
  семейств (`:21-28`), таблицу состава (`:99`) и запрет «НЕ объявлять
  ENGINE_SUPPORTED до принятия Exit Engine» (`:106-108`).

### 5.2. Семь записей (полные параметры)

| block_id | json-строки | params (Stage A-валидация) | inputs | outputs | required_history_hint | stateful | usage_constraints (ключевые) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| initial_stop | 852-887 | `stop_fraction`: float, min 0.0, max 1.0 (включительно), required, default null | `[]` | `stop_level_decl` | 0 | false | «обязательный защитный стоп при входе (инвариант семейств, SAFETY)» |
| fixed_target | 888-921 | `target_fraction`: float, min 0.0, max 1.0 (включительно), required | `[]` | `target_level_decl` | 0 | false | описание: «(0; 1] либо отключение» — механизм «отключения» в схеме параметра не выражен |
| atr_stop | 922-969 | `atr_period`: int, min 1, required; `stop_multiplier`: float, min 0.0, exclusive_maximum true (строго >0), required | `["candles_ohlcv_closed"]` | `stop_level_decl` | 1 | false | «НЕ объявлять ENGINE_SUPPORTED до принятия Exit Engine»; purpose: «В историческом движке Stage E НЕТ (стоп = доля; live-модель ATR — risk_manager.py) — будущий этап (Exit Engine, EG-1)» |
| trailing_stop | 970-1017 | `atr_period`: int, min 1; `trail_multiplier`: float, строго >0, required | `["candles_ohlcv_closed"]` | `stop_level_decl` | 1 | false | «НЕ объявлять ENGINE_SUPPORTED до принятия Exit Engine»; purpose: «BE_TRAIL_ENABLED=False в live» |
| break_even | 1018-1053 | `trigger_r`: float, min 0.0, exclusive_maximum true (строго >0), required | `[]` | `stop_level_decl` | 0 | false | «НЕ объявлять ENGINE_SUPPORTED до принятия Exit Engine» |
| partial_close | 1054-1089 | `close_fraction`: float, min 0.0, max 1.0 (включительно), required | `[]` | `close_fraction_decl` | 0 | false | purpose: «частичные исполнения NOT SUPPORTED» |
| time_exit | 1090-1125 | `max_bars_in_position`: int, min 1, required | `[]` | `exit_signal_decl` | 0 | false | «НЕ объявлять ENGINE_SUPPORTED до принятия Exit Engine» |

Общее для всех семи: `block_version "1.0.0"`,
`contract_version "block_contract_v1"`, `fixture: false`,
`historical_engine_compatibility: {supported: false, engines: [],
notes: "Совместимость с историческим движком Stage E в Stage H.2 не
подтверждена… ENGINE_SUPPORTED может быть присвоен только отдельным
протоколом подтверждения"}`, `state_requirements: []`.

### 5.3. Сводная таблица готовности (обязательная)

| Block | Catalog Status | Production Implementation | Contract Complete | Runtime Path | Tests | Owner Decisions | Readiness |
| --- | --- | --- | --- | --- | --- | --- | --- |
| initial_stop | SPECIFIED (`block_catalog_initial_v1.json:852-887`) | Нет (без implementation_ref; исполнение запрещено `blocks.py:158-163`) | Каталожная запись полна; семантика bool-предиката НЕ определена (OD-2, GAP-6); уровень от цены входа — канала нет (GAP-1); внутрибараная неоднозначность касания уровня не определена (GAP-5) | Отсутствует (нет executor; decision path готов) | Нет; только унитарные H6 на чистых входах (F-01…F-13) — тесты ПРЕДИКАТА, не блока | OD-1, OD-2, OD-3 (значения) | BLOCKED: GAP-1, GAP-5, GAP-6 |
| fixed_target | SPECIFIED (`:888-921`) | Нет | Аналогично initial_stop: bool-семантика не определена (GAP-6/OD-2), канал цены входа отсутствует (GAP-1), внутрибараная неоднозначность (GAP-5); механизм «отключения» не выражен в float-параметре (OD-3a) | Отсутствует | Нет | OD-1, OD-2, OD-3 (+OD-3a: семантика отключения) | BLOCKED: GAP-1, GAP-5, GAP-6 |
| atr_stop | SPECIFIED (`:922-969`) | Нет; ATR-примитив в движке отсутствует (grep: ни одной ATR-вычислительной функции; семейство volatility содержит SPECIFIED-блок `atr`) | param-контракт полон; канал истории отсутствует (GAP-2), stateful-семантика противоречит каталогу (GAP-3), конвенция/момент «известности» ATR не определены (OD-4); внутрибараная неоднозначность касания стоп-уровня (GAP-5); bool-семантика (GAP-6/OD-2) | Отсутствует | Нет | OD-1, OD-2, OD-3, OD-4 | BLOCKED: GAP-2, GAP-3, GAP-5, GAP-6 |
| trailing_stop | SPECIFIED (`:970-1017`) | Нет | Полный набор: позиционный контекст/якорь уровня (GAP-1), история (GAP-2), межбарное состояние при `stateful: false` (GAP-3), алгоритм/монотонность не заданы (OD-5), внутрибараная неоднозначность (GAP-5), bool-семантика (GAP-6/OD-2) | Отсутствует | Нет | OD-1, OD-2, OD-3, OD-4, OD-5 | BLOCKED: GAP-1, GAP-2, GAP-3, GAP-5, GAP-6 |
| break_even | SPECIFIED (`:1018-1053`) | Нет | trigger_r в долях R; определение R отсутствует в decision-контуре и политика учёта комиссий не решена (GAP-8/OD-6); позиционный контекст — GAP-1; внутрибараная неоднозначность активации (GAP-5); bool-семантика (GAP-6/OD-2) | Отсутствует | Нет | OD-1, OD-2, OD-3, OD-6 | BLOCKED: GAP-1, GAP-5, GAP-6, GAP-8 |
| partial_close | SPECIFIED (`:1054-1089`) | Нет | Контракт частичного закрытия в VP/VE отсутствует и прямо запрещён (PD-5/ED-5 — GAP-4, hard): простой production executor НЕДОСТАТОЧЕН; bool-семантика доли не определена (GAP-6/OD-2); позиционный контекст — GAP-1; при ценовом триггере — внутрибараная неоднозначность (GAP-5) | Отсутствует (и в position-layer запрещено) | `test_group_e_state_machine.py:186-213` подтверждает ЗАПРЕТ | OD-1, OD-2, OD-7 | BLOCKED: GAP-4 (hard), GAP-1, GAP-6 (+GAP-5 при ценовом триггере) |
| time_exit | SPECIFIED (`:1090-1125`) | Нет | Нужен счётчик баров в позиции — источника вне VirtualPosition НЕ СУЩЕСТВУЕТ (`opened_event_anchor` — `virtual_position/model.py:171`, недостижим из блоков/decision; GAP-1), stateful=false (GAP-3); bool-семантика `exit_signal_decl` не определена (GAP-6/OD-2). Свечной истории НЕ требует (GAP-2 не применим); внутрибараная неоднозначность НЕ применима (выход по счётчику баров, а не по цене — GAP-5 не применим) | Отсутствует | Нет | OD-2, OD-2b (ОБЯЗАТЕЛЬНЫЙ), OD-3 | BLOCKED: GAP-1, GAP-3, GAP-6 |

«Contract Complete» = каталожная запись +schema полны и валидны; колонка
фиксирует, что контрактное покрытие семантики срабатывания отсутствует.
«Tests» — тесты самого блока; унитарные тесты decision-слоя существуют
(§17.4), но не покрывают ни один из семи блоков как код.

### 5.4. Обязательная таблица Dependency / Gap

| Dependency / Gap | Affected Blocks | Evidence | Severity | Required Action | Owner Input |
| --- | --- | --- | --- | --- | --- |
| GAP-1: position/entry-price context недоступен `BlockExecutionContext` (ровно 5 полей) | initial_stop, fixed_target, break_even, time_exit, partial_close, trailing_stop | `strategy_runtime/blocks.py:61-69`; H6 P-15 (H6_DECISION_SEMANTICS_MATRIX.md:515-521) | CRITICAL | Новый архитектурный канал (например, position-aware context) — отдельное ТЗ; не решается текущими контрактами | Да: способ доставки (OD-2b, §23) |
| GAP-2: `candles_ohlcv_closed` не существует как канал; `required_history_hint` — мёртвые метаданные | atr_stop, trailing_stop | grep `candles_ohlcv_closed`/`required_history_hint` по коду — 0 consumers; `HE_P9_IMPLEMENTATION_REPORT.md:424` | CRITICAL | Либо stateful-накопление в блоке, либо новый канал истории — отдельное решение | Да (форма канала) |
| GAP-3: `stateful: false` против семантики (история/монотонность/счётчик) | atr_stop, trailing_stop, time_exit | `block_catalog_initial_v1.json:941, 989`; runtime поддерживает stateful (`instance.py:569-579, 649-668`) | HIGH | Новая версия каталожной записи (promote-путь, `registry.py:88-106`); первый stateful production-блок | Нет (технический, но новая версия записи = владелец принимает) |
| GAP-4: частичное закрытие запрещено контрактами PD-5/ED-5 | partial_close | `virtual_position/model.py:536-537`; `manager.py:1068`; `virtual_execution/models.py:293-294`; `dictionaries.py:146-158` | CRITICAL (hard) | Новая контрактная архитектура VP/VE (изменение protected-контрактов) | Да: OD-7 |
| GAP-5: внутрибараная неоднозначность (стоп/цель на одном баре, гэп) не определена | только price-based, где неоднозначность значима: initial_stop, fixed_target, atr_stop, trailing_stop, break_even; partial_close — только если семантика включает ценовой триггер; НЕ применим к time_exit (выход по счётчику баров) | Ни кода, ни контракта, ни теста (grep по H6/H7.5 документам — отрицательный) | CRITICAL | OWNER_DECISION_REQUIRED до реализации price-based exit | Да: OD-1 |
| GAP-6: decl-выходы против bool-предиката P-15 | все 7 | `logic_evaluator.py:419-433` (EXIT_TYPE_MISMATCH); H6:519-521 | HIGH | Определить bool-семантику выхода блока (новая версия записи/новый выход) | Да: OD-2 |
| GAP-7: исполнение жёстко выключено | все (position-layer) | `virtual_integration.py:159-163`; `engine.py:497-510` | BY DESIGN (ограничение проекта) | Отдельная авторизация владельца (вне HE-P13) | Да: OD-9 |
| GAP-8: комиссионные/издержки в decision-контуре отсутствуют | break_even | `virtual_position/model.py` содержит `accrued_entry_fee`/`fees_paid_total`, но decision layer не читает VP (grep — 0 импортов) | MEDIUM | Определить, входит ли учёт издержек в BE-семантику | Да: OD-6 |

---

## 6. Подробный аудит: initial_stop

### 6.1. Identity

- `block_id: "initial_stop"`, `block_version: "1.0.0"`,
  `contract_version: "block_contract_v1"`,
  `family: "position_management_exit"`, `status: "SPECIFIED"`,
  `fixture: false` (`block_catalog_initial_v1.json:852-866`).
- Implementation reference: **отсутствует** (ключ в каталоге не
  встречается; разрешено только для статусов ≥ IMPLEMENTED —
  `block_registry/model.py:319-325`).
- Допустимые события: **не определены каталогом** (поля events не
  существует; GAP-2). Единственное событие с данными в runtime —
  `BAR_CLOSED` (`strategy_runtime/events.py:76`); сессионные границы —
  `SESSION_STARTED/SESSION_ENDED` (`events.py:77-78`); exit-правила на
  сессионном событии не дают решения (decision тест F-11:
  `SESSION_BOUNDARY`).
- Входные данные: `inputs: []` (`:867`) — каталожная декларация;
  фактический вход любого блока — `BlockExecutionContext` с
  `event.payload["bar"]` текущего `BAR_CLOSED`
  (`strategy_runtime/blocks.py:61-69`; `events.py:88-92`).
- Выходные данные: `outputs: ["stop_level_decl"]` (`:868-870`).
- Параметры: `stop_fraction` — float, required, min 0.0, max 1.0
  включительно, default null (`:871-882`).
- Состояние: `stateful: false`, `state_requirements: []` (`:883-884`).
- Требования к историческим данным: `required_history_hint: 0` (`:885`).

### 6.2. Семантика

- **Подтверждённая (контрактом каталога):** «Первоначальный защитный
  стоп как доля цены входа. Совместимость: stop_loss_fraction
  EngineConfig (Stage E, фиксированная доля)» (`:872-874`, purpose);
  usage_constraint: «обязательный защитный стоп при входе (инвариант
  семейств, SAFETY)» (`:886`). Т.е. контрактная семантика — ДЕКЛАРАЦИЯ
  уровня стопа как доли цены входа при входе.
- **Подразумеваемая названием:** «стоп срабатывает, когда цена достигает
  уровня» — в контракте НЕ выражена; H6 прямо фиксирует: сравнение с
  рыночной ценой — НОВАЯ логика, «Иные декларативные выходы (уровни/
  доли) НЕ являются сигналами сами по себе»
  (H6_DECISION_SEMANTICS_MATRIX.md:517-519).
- **Отсутствующая:** механизм bool-предиката (что именно будет значением
  `stop_level_decl`: bool? уровень? оба? — GAP-6), момент «уровень
  становится действующим», поведение при гэпе через уровень и порядок
  при касании нескольких уровней в одном баре (GAP-5).
- **Требующая решения владельца:** OD-2 (форма выхода/предикат —
  GAP-6), OD-1 (одновременные/внутрибараные условия — GAP-5),
  OD-3 (значения параметров).
- Момент определения уровня: по каталогу уровень привязан к цене входа;
  цена входа в decision-контуре появляется только в VirtualPosition
  (`avg_entry_price`, `virtual_position/model.py:153-180`) после филла
  — decision layer не читает VP (grep импортов — 0). Канал
  `price → block` отсутствует (GAP-1). `INFERRED`: в текущей архитектуре
  initial_stop не может вычислить уровень в момент входа без нового
  канала position-контекста.

### 6.3. Параметры

- Предусмотрены каталогом: `stop_fraction` (`:871-882`).
- Валидация: Stage A через `validate_profile` — тип/диапазон/обязательность
  fail-closed (`parameter_profiles/validate.py:106-119`; Union-имя вида
  `exit_stop.stop_fraction`, прецедент
  `decision_engine/tests/test_f_exit_rules.py:47-53`).
- Хранение: `ParameterProfile.params` — «ЗНАЧЕНИЯ параметров
  (единственное место хранения значений)»
  (`schemas/parameter_profile_v1.schema.json:33-36`).
- Доставка в runtime: `profile → validate_profile →
  ValidatedProfile.normalized_params → decision_engine
  (`decision_engine/decision_engine.py:158-167, 252-253, 512`);
  в блоки — через `RuntimeInstance._execute_blocks`:
  `params=self._block_params[block.instance_id]`
  (`strategy_runtime/instance.py:611-622`).
- Типы/ограничения заданы: float, [0.0; 1.0].
- Отсутствующие параметры: нет в каталоге; но «отключение» блока не
  выражено (в отличие от fixed_target, где описание упоминает
  отключение). Значение предоставляет владелец (OD-3); автоматический
  выбор запрещён (ТЗ §1).

### 6.4. Runtime execution (если бы блок был реализован; текущее состояние — звенья, которые есть/нет)

- Кто вызывает блок: `RuntimeInstance._execute_blocks` на каждом
  принятом событии (`instance.py:601-670`) — существует.
- При каком событии: любой принятый `BAR_CLOSED` (и сессионные);
  фильтра по событиям для блоков в коде нет.
- Контекст позиции: НЕ передаётся (GAP-1).
- Актуальные данные: только текущий бар из payload (GAP-2 для истории).
- Куда идёт результат: `BlockExecutionResult.outputs` → execution_trace
  → `DecisionInputAdapter._read_trace` →
  `DecisionInput.block_outputs` (`decision_engine/decision_input.py:244-251`)
  → `ExitLogicEvaluator` читает `block_outputs[instance_id][output]`
  (`logic_evaluator.py:400-403`) — путь существует и протестирован
  унитарно (F-01…F-13).
- Кто интерпретирует: `ExitLogicEvaluator` → `EXIT_CANDIDATE` /
  `EXIT_REJECTED` / `NO_DECISION(EXIT_INDETERMINATE)`
  (`decision_engine/decision_engine.py:721-760`).
- Provenance/Audit: решение → DecisionJournal → ledger layer
  DECISION_STREAM; сигнал → SIGNAL; вердикт → RISK; позиция/исполнение →
  POSITION/EXECUTION; сборка — `HistoricalExecutionSink.__call__`
  (`virtual_integration.py:851-913`) — существует.
- Ошибка блока: `BlockExecutionError`, транзакционность — состояние
  экземпляра не применяется (`instance.py:603-607, 625-648`) — fail-closed
  существует.
- **Отсутствующее звено (одно):** сам executor + каталожная запись
  ≥ IMPLEMENTED. Всё остальное — готово.

### 6.5. No-look-ahead

- Доступно на момент вычисления: только текущий закрытый бар
  (`BAR_CLOSED` payload) + собственное состояние блока (если stateful)
  + `params` (`blocks.py:61-69`). Будущий бар недостижим: строгая
  непрерывность `sequence_number`, запрет дубликатов и немонотонного
  `event_time` (`instance.py:438-471`), `SimulationClock` без системного
  времени (`historical_engine/clock.py:82-92, 119-152`).
- Блок может использовать только закрытые бары: да — по построению
  runtime (событие = закрытие бара; `is_complete=true` на входе
  данных, `data_source.py:69-74, 530-552`).
- Риск будущего High/Low: в текущем контексте блок видит ровно один бар
  (текущий) — будущего High/Low нет физически; при будущем накоплении
  истории (ATR/trailing) риск управляется event-временем доставки
  (только доставленные события; prefix invariance D2 подтверждает
  отсутствие зависимости от будущих баров,
  `test_hep12_readiness_harness.py:947-1053` — VERIFIED_BY_TEST).
- Временная принадлежность цены: `event_time` бара валидируется и
  продвигает часы до доставки (`event_driver.py:556-567`); одинаковые
  метки допускаются между событиями одного шага
  (`events.py:45-48`), дубликат `event_id` отклоняется
  (`instance.py:448-453`).
- События на одном баре: `MARKET_DATA_UPDATE` и `BAR_CLOSED` могут нести
  одну метку (`events.py:45-48`); внутрибараная последовательность
  High/Low НЕ моделируется (см. §18.4).
- Риск использования недоступного результата: блоки исполняются
  транзакционно до решений; выход попадает в решения только текущего
  события (`decision_input.py:87-96`: «результаты блоков ТЕКУЩЕГО
  события»).

### 6.6. Поведение при отсутствии данных

| Случай | Реально предусмотренное поведение | Статус |
| --- | --- | --- |
| Отсутствующий бар/цена | Событие не существует → блок не вызывается; цена валидируется H.3 (строго положительная, конечная) | VERIFIED_IN_SOURCE (`events.py:126-129`) |
| Некорректный OHLC | Отклонение события `InvalidEvent` (OHLC-геометрия) | VERIFIED_IN_SOURCE (`events.py:169-174`) |
| NaN/Infinity | Отклонение на входе данных (`data_source.py:509-513`) и в H.3; блок сам должен fail-closed (прецедент bar_range: `math.isfinite`, `BlockExecutionError`) | VERIFIED_IN_SOURCE |
| Нулевое значение цены | Отклоняется H.3 (`result <= 0.0`) | VERIFIED_IN_SOURCE (`events.py:126-129`) |
| Отрицательное значение | Отклоняется (цены); volume ≥ 0 | VERIFIED_IN_SOURCE |
| Отсутствующие параметры | Stage A fail-closed при сборке профиля (`validate.py:100-119`); в блоке — `params` ключи по `param_names`; отказ — по прецеденту core | VERIFIED_IN_SOURCE + INFERRED |
| Некорректный контекст позиции | В decision-контуре позиции нет; при выходе в H7.5: EXIT@FLAT → `NO_OPEN_POSITION_EXIT` (ордер не создаётся) | VERIFIED_IN_SOURCE (`engine.py:658-675`); VPM: `EXIT_IGNORED_NO_POSITION` (`state_machine.py:65-88`) |
| Повторное событие | Дубликат `event_id`/нарушение sequence → `OutOfOrderEvent`/`DuplicateEvent`; дубликат решения → protocol_violation VPM | VERIFIED_IN_SOURCE + VERIFIED_BY_TEST (E-8) |
| Повторный вызов | Блоки чистые; транзакционность состояния | VERIFIED_IN_SOURCE (`instance.py:603-607`) |

---

## 7. Подробный аудит: fixed_target

### 7.1. Identity

`block_id: "fixed_target"`, v1.0.0, family/статус/fixture — как у всех
семи (`block_catalog_initial_v1.json:888-900`); `implementation_ref`отсутствует; events не определены; `inputs: []`; `outputs:
["target_level_decl"]`; параметр `target_fraction` float [0.0;1.0]
required (`:902-915`); `stateful: false`, hint 0.

### 7.2. Семантика

- Подтверждённая: «Фиксированная цель как доля цены входа.
  Совместимость: take_profit_fraction EngineConfig; None = ЯВНОЕ
  отключение» (`:901-903`).
- Подразумеваемая названием: «цена достигает цели → закрыть в прибыли».
- Отсутствующая: предикат касания (bool — GAP-6), обработка гэпа через
  цель и порядок при одновременном касании нескольких уровней в одном
  баре (GAP-5), связь с виртуальным исполнением (исполнение всегда
  NEXT_BAR_OPEN —
  исполнение по цели «по рынку на следующем открытии», а не по самой
  цели: `virtual_execution/pricing.py:188-225`).
- Требующая решения владельца: OD-1 (GAP-5 — внутрибараная
  неоднозначность), OD-2 (GAP-6 — bool-семантика), OD-3 (значения;
  + OD-3a — семантика отключения). Зависимость от цены входа —
  GAP-1 (§7.3).
- **Специфическая неопределённость параметра:** описание говорит
  «(0; 1] либо отключение», но спецификация параметра — float
  [0.0;1.0] inclusive, required, без nullable-флага; Stage A не
  примет None как значение float-параметра. Механизм «None = отключение»
  в текущей схеме параметров не выражен — OWNER_DECISION_REQUIRED
  (OD-3a).

### 7.3-7.6. Параметры/Runtime/NLA/Missing data

Идентичны §6.3-§6.6 (общие для всех блоков) со следующими отличиями:
цель сравнивается с ценой движения вверх при LONG (направление позиции
неизвестно decision-слою — GAP-1); касание уровня High'ом текущего бара
— гипотеза без контракта; исполнение по NEXT_BAR_OPEN (§18.3) означает:
даже при корректно определённом касании цена закрытия позиции будет
open СЛЕДУЮЩЕГО бара, а не целевой уровень — это контрактное поведение,
не подлежащее изменению блоком (ED-7/PD-7).

---

## 8. Подробный аудит: atr_stop

### 8.1. Identity

`atr_stop`, v1.0.0, SPECIFIED (`block_catalog_initial_v1.json:922-944`);
`inputs: ["candles_ohlcv_closed"]` (`:945`); `outputs:
["stop_level_decl"]`; параметры `atr_period` int ≥1, `stop_multiplier`
float строго >0 (exclusive_maximum) (`:946-960`); `required_history_hint: 1`
(`:968`); `stateful: false` (`:967`); purpose: «ATR-стоп. В историческом
движке Stage E НЕТ (стоп = доля; live-модель ATR — risk_manager.py) —
будущий этап (Exit Engine, EG-1)» (`:961-966`).

### 8.2. Существование ATR-примитива

- **Готового ATR-примитивва в движке НЕТ.** Grep `atr`/ATR по всем
  production-пакетам: единственные совпадения — каталожные записи
  (`atr` volatility-семейства — тоже SPECIFIED) и словарная строка
  `ATR` в `FORBIDDEN_QUANTITY_SOURCES` (`virtual_position/dictionaries.py:251`,
  запрет использовать ATR как источник объёма). В
  `historical_engine/production_blocks/` только 4 вычислительных блока
  без ATR. Live-модель ATR существует только в Stage E
  (`risk_manager.py`), которая не входит в исторический контур
  (purpose-строка каталога).
- Соответствующего production block НЕТ; семейство `volatility`-блок
  `atr` не может быть использован как вход exit-правила: роль
  `exit_rule` требует семейства `position_management_exit`
  (`strategy_definitions/validate.py:179-191`), а перекрёстное
  связывание выходов разных экземпляров в exit-предикат контрактом
  не предусмотрено (predicate читает выход ТОЛЬКО блока-субъекта
  правила, `logic_evaluator.py:400-403`).

### 8.3. Параметры/данные/история

- Период задаётся параметром `atr_period` (int ≥1); коэффициент —
  `stop_multiplier` (>0). Где хранятся: `ParameterProfile.params`
  (§6.3). Значения — OD-3.
- Какие данные нужны: история закрытых свечей минимум за период ATR.
  **Канал отсутствует** (GAP-2): `candles_ohlcv_closed` — декларация;
  `required_history_hint` не читается runtime (grep 0 consumers);
  `BlockExecutionContext` не содержит истории. `stateful: false`
  запрещает блоку накапливать состояние через `next_state`
  (`blocks.py:72-83`; `instance.py:649-668`) — конфликт каталога с
  фактической семантикой (GAP-3).
- Касание стоп-уровня внутри бара (Low пробил уровень при том же
  баре, что и цель? гэп через уровень?) — внутрибараная
  неоднозначность не определена (GAP-5, OD-1).
- bool-семантика (GAP-6/OD-2): что является значением
  `stop_level_decl` (уровень? bool?) и как формируется предикат —
  не определено (общая для всех семи зависимость, §5.4).
- Когда значение «известно»: контракт не определяет (момент накопления
  достаточной истории, конвенция расчёта ATR — Wilder/ SMA — не задана).
  OWNER_DECISION_REQUIRED (OD-4).
- Недостаточная история: контракт не определяет. По прецеденту decision
  layer недостоверные данные → `EXIT_INDETERMINATE`/`EXIT_VALUE_MISSING`
  (не сигнал) — но это семантика ПРЕДИКАТА, не вычислителя ATR.
  Требуется решение (OD-4).

### 8.4. Runtime/NLA/Missing data

Общие механизмы — §6.4-§6.6. Специфика: при stateful-версии блок будет
первым stateful production-блоком (HE-P11 C10; механика существует:
`initial_state`, `next_state`, транзакционность `instance.py:569-579,
649-668`); no-look-ahead для ATR: только доставленные закрытые бары;
prefix invariance гарантируется, пока состояние является детерминированной
функцией доставленных событий (требование к будущей реализации;
текущей реализации нет — NOT_VERIFIED для блока, VERIFIED_IN_SOURCE
для runtime-механики).

---

## 9. Подробный аудит: trailing_stop

### 9.1. Identity

`trailing_stop`, v1.0.0, SPECIFIED (`block_catalog_initial_v1.json:970-992`);
`inputs: ["candles_ohlcv_closed"]`; `outputs: ["stop_level_decl"]`;
параметры `atr_period` int ≥1, `trail_multiplier` float строго >0
(`:993-1010`); hint 1; `stateful: false`; purpose: «Трейлинг-стоп. В
движке Stage E НЕТ (BE_TRAIL_ENABLED=False в live) — будущий этап»
(`:1011-1016`).

### 9.2. Семантика и состояние

- Подтверждённая: только каталожная декларация (trailing-стоп с ATR).
- Подразумеваемая названием: уровень следует за ценой в сторону прибыли;
  монотонность уровня — В КОНТРАКТЕ НЕ ЗАФИКСИРОВАНА (нет ни слова о
  монотонности ни в каталоге, ни в H6/H7 документах) → по ТЗ HE-P13 §5.4
  фиксирую OWNER_DECISION_REQUIRED (OD-5), алгоритм не придумывается.
- Необходимость состояния между барами: `INFERRED` из семантики
  trailing + параметра ATR — да, состояние обязательно; конфликт с
  каталожным `stateful: false` — GAP-3. Восстановление состояния:
  runtime-механика stateful существует (execution_trace/state в
  definition-восстановлении, `instance.py`), но реального stateful
  production-блока в поставке нет — паттерн восстановления блока
  NOT_VERIFIED (отсутствует прецедент).
- Повторное воспроизведение/детерминированность: требования runtime
  (чистая функция, детерминизм, транзакционность) применимы
  (`blocks.py:27-36`).
- Повторные/пропущенные события: пропуски исключены протоколом
  (`instance.py:453-461` — «события задним числом/с пропусками молча
  не принимаются»); повторы — дедуп по `event_id`.
- **Полная карта зависимостей (согласована с §5.3/§5.4, v1.2):**
  GAP-1 — позиционный контекст (направление позиции/якорь уровня;
  decision position-blind, P-15); GAP-2 — история закрытых свечей
  (§8.3 — та же зависимость, `candles_ohlcv_closed` не существует);
  GAP-3 — межбарное состояние против каталожного `stateful: false`;
  GAP-5 — внутрибараная неоднозначность касания движущегося уровня
  (OD-1); GAP-6 — bool-семантика `stop_level_decl` (OD-2).
  Owner decisions: OD-1, OD-2, OD-3 (значения параметров),
  OD-4 (ATR-конвенция/история), OD-5 (алгоритм/монотонность).
  Ни алгоритм, ни монотонность, ни конвенция аудитом не
  предлагаются.

### 9.3. Остальное

Параметры/валидация/NLA/Missing data — §6.3-§6.6 + §8.3 (история/ATR —
та же зависимость). Конфликт с break_even/initial_stop — §13 (порядок
не определён; приоритет ПРАВИЛ определён Q-4, но это порядок правил,
не ценовой порядок внутри бара).

---

## 10. Подробный аудит: break_even

### 10.1. Identity

`break_even`, v1.0.0, SPECIFIED (`block_catalog_initial_v1.json:1018-1040`);
`inputs: []`; `outputs: ["stop_level_decl"]`; параметр `trigger_r` float
строго >0, required (`:1041-1048`); hint 0; `stateful: false`; purpose:
«Перевод стопа в безубыток. В движке Stage E НЕТ — будущий этап»
(`:1049-1052`).

### 10.2. Семантика

- Подтверждённая: перевод стопа в безубыток при достижении порога в
  долях R.
- Подразумеваемая названием: BE-уровень = цена входа (± издержки).
- **Определение R отсутствует в историческом контуре:** R = риск-юнит
  (разница входа и initial_stop) — ни каталог, ни decision layer, ни
  VP не производят значение R; `RiskContext` содержит exposure/PnL
  агрегаты, но не per-position R (`risk_gate/context.py:311-343`), и
  decision layer RiskContext не читает (GAP-1).
- **Издержки (GAP-8):** VP хранит `accrued_entry_fee`,
  `fees_paid_total`,
  `realized_pnl` (`virtual_position/model.py:153-180`) — данные
  существуют в position-слое, но decision layer их не получает
  (grep импортов VP в decision_engine/signal_interpretation/risk_gate —
  0). Утверждать, что система уже учитывает комиссии в break-even,
  НЕЛЬЗЯ — учёт возможен только в position-слое и не связан с decision.
  OD-6 (включать ли комиссии в BE и на каком уровне).
- **bool-семантика (GAP-6/OD-2):** что является значением
  `stop_level_decl` при переводе стопа в безубыток и как формируется
  bool-предикат — не определено (общая для всех семи зависимость).
- **Внутрибараная неоднозначность (GAP-5/OD-1):** момент активации BE
  (достижение порога High'ом/Low'ом/close?) и порядок с другими
  ценовыми выходами на одном баре не определены.
- Момент активации/сохранение состояния: не определены; конфликт с
  trailing_stop (оба пишут stop_level_decl на одном инстансе? нет —
  правила ссылаются на разные экземпляры; но СЕМАНТИЧЕСКИЙ конфликт
  «кто владеет действующим стоп-уровнем» не разрешён ни кодом, ни
  контрактом) — OD-1c.
- Порядок применения нескольких выходных условий — §13.

### 10.3. Остальное

Параметры (trigger_r; валидация Stage A; значения OD-3) — §6.3;
Runtime/NLA/Missing data — §6.4-§6.6. Специфика missing data: без
position-контекста блок не знает ни цену входа, ни R — блок
функционально нереализуем в текущем контексте (GAP-1, critical).

---

## 11. Подробный аудит: partial_close

### 11.1. Identity

`partial_close`, v1.0.0, SPECIFIED
(`block_catalog_initial_v1.json:1054-1076`); `inputs: []`; `outputs:
["close_fraction_decl"]`; параметр `close_fraction` float [0.0;1.0]
inclusive required (`:1077-1084`); hint 0; `stateful: false`; purpose:
«Частичная фиксация. В движке Stage E НЕТ (частичные исполнения NOT
SUPPORTED) — будущий этап» (`:1085-1088`).

### 11.2. Поддержка частичного закрытия в текущей архитектуре — НЕТ (полная карта запретов)

| Слой | Факт | Доказательство |
| --- | --- | --- |
| FSM VirtualPosition | Ровно 3 state-changing перехода: `OPENED (FLAT→OPEN)`, `CLOSED (OPEN→CLOSED)`, `RESET_CLEARING (OPEN→CLEARED)`; «Небылицы, которых в FSM НЕТ: …PARTIALLY_CLOSED, INCREASED/DECREASED…» | `virtual_position/state_machine.py:17-18, 48-52`; `dictionaries.py:30-52` — VERIFIED_IN_SOURCE |
| Семантика CLOSED | CLOSED требует `after.remaining_qty == 0.0` («полное закрытие») | `virtual_position/model.py:536-537`; `state_machine.py:255-274` (в т.ч. «CLOSED требует положительный remaining_qty… полное закрытие») — VERIFIED_IN_SOURCE |
| Канал частичных операций | `UNSUPPORTED_OPERATION`: `PARTIAL_CLOSE_UNSUPPORTED`, `INCREASE_UNSUPPORTED`, `PARTIAL_EXECUTION_UNSUPPORTED`, `QUANTITY_DISTRIBUTION_UNSUPPORTED`; канал недостижим, apply() raises `PositionEvaluationError` | `dictionaries.py:146-158`; `manager.py:856-862` — VERIFIED_IN_SOURCE |
| EXIT-количество | EXIT закрывает ВЕСЬ остаток: `qty_delta = 0.0 - occurrence.remaining_qty` | `manager.py:1068` — VERIFIED_IN_SOURCE |
| VirtualOrder/VirtualFill | `VirtualFill.quantity` = РОВНО `order.quantity` («полный филл; частичных нет — ED-5»); fill создаётся один на ордер | `virtual_execution/models.py:291-308`; `engine.py:1876-1884, 1914` — VERIFIED_IN_SOURCE |
| quantity_basis | Единственная exit-основа: `EXIT_REMAINING_POSITION` (весь остаток); «PD-5: EXIT закрывает ВСЁ оставшееся количество» | `virtual_execution/dictionaries.py:25-29`; `engine.py:720-739`; тест `test_order_lifecycle.py:295-310` — VERIFIED_BY_TEST |
| Запрет на уровне FSM-тестов | Запрос частичного закрытия → отказ с `PARTIAL_CLOSE_UNSUPPORTED` | `test_group_e_state_machine.py:186-213` — VERIFIED_BY_TEST |
| Типы VirtualOrder/VirtualFill для частичности | Отсутствуют (не существует ни поля частичной величины, ни split-семантики); создание альтернативных типов запрещено ТЗ HE-P13 §8/§16 | grep по virtual_execution — отрицательный; VERIFIED_IN_SOURCE (отсутствие) |

### 11.3. Вывод по partial_close

- Блок `partial_close` в decision-слое теоретически мог бы эмитировать
  `close_fraction_decl`, но: (а) bool-предикат P-15 не определён для
  доли (GAP-6, OD-2); (б) даже при EXIT-сигнале position-слой закроет ВЕСЬ
  остаток — «имитация частичного закрытия полным закрытием» ЗАПРЕЩЕНА
  ТЗ (§5.6); (в) реализация требует одновременного расширения
  protected-контрактов PD-5 (VPM FSM/канал), ED-5 (VirtualFill), базы
  `ORDER_QUANTITY_BASIS_VALUES`, модели `PositionTransition` и
  reconciliation — это отдельная архитектурная работа с изменением
  принятых контрактов, владельцем не авторизованная (OD-7, GAP-4).
  **Простой production executor частичность НЕ решает** — контракты
  запрещают частичные исполнения до OD-7.
- Дополнительные зависимости (согласовано с §5.3/§5.4, v1.2):
  GAP-1 — позиционный контекст (применимость доли зависит от
  remaining_qty/состояния позиции, недоступных блоку); OD-1 (GAP-5) —
  только если семантика partial_close включает ценовой триггер
  (каталог ценовой триггер не декларирует: единственный вход —
  `close_fraction`, `inputs: []`, `:1077-1084`); OD-2 (GAP-6) —
  bool-семантика доли.
- Точные недостающие контракты: PD-5-new (канал частичной операции +
  FSM-статусы), ED-5-new (partial fill), новая quantity_basis
  (например, fraction-основа), правило обновления `avg_entry_price`/
  `remaining_qty` при нескольких частичных закрытиях, идемпотентность
  цепочки частичных филлов, семантика reconciliation в
  ExecutionAuditCoordinator (сейчас glue требует структурную непрерывность
  record_index и РОВНО RECONCILED — `coordinator.py:300-361` —
  выдержит ли этот протокол несколько филлов на одно решение —
  NOT_VERIFIED, требует анализа при проектировании OD-7).
- Результаты HE-4: `fills_created/fills_applied` и
  `transitions_by_kind` посчитались бы; per-trade PnL/returns —
  `NOT_COLLECTED` («ратифицированного публичного интерфейса завершённых
  сделок в поставке нет»; `results.py:801-813, 837-843`) — VERIFIED_IN_SOURCE.

---

## 12. Подробный аудит: time_exit

### 12.1. Identity

`time_exit`, v1.0.0, SPECIFIED (`block_catalog_initial_v1.json:1090-1112`);
`inputs: []`; `outputs: ["exit_signal_decl"]`; параметр
`max_bars_in_position` int ≥1 required (`:1113-1120`); hint 0;
`stateful: false`; purpose: «Выход по времени удержания. В движке
Stage E НЕТ — будущий этап» (`:1121-1124`).

### 12.2. Семантика и время

- Подтверждённая: выход по времени удержания; параметр — максимум
  свечей удержания.
- Источник времени в runtime: ТОЛЬКО `event_time` доставленных событий
  через `SimulationClock` («Единственный источник времени — явно
  переданные event_time (исторические данные)»,
  `historical_engine/clock.py:82-92`; движение назад запрещено,
  `:119-152`; системного времени нет — S3 harness:
  `test_hep12_readiness_harness.py` AST-запреты time/datetime/random —
  VERIFIED_BY_TEST).
- Зависимость от количества баров: семантика «свечи удержания»
  предполагает счётчик баров с момента открытия позиции. **Position-context
  — ОБЯЗАТЕЛЬНАЯ зависимость `time_exit` (исправлено в v1.1; ранее
  блок ошибочно числился кандидатом «первого среза без позиции»).**
  Подтверждено повторно по исходникам: (а) позиция — не в контексте
  блока: `BlockExecutionContext` = ровно `(block_instance, role, params,
  event, state)` (`strategy_runtime/blocks.py:61-69`, GAP-1); (б) момент
  открытия decision-слою и блокам недоступен: переход `OPENED` совершается  в VPM при apply филла (`state_machine.py:65-88`), единственный носитель
  момента открытия в данных — поле `opened_event_anchor` внутри
  иммутабельного снимка `VirtualPosition`
  (`virtual_position/model.py:171`), живущего только внутри VPM и
  отдающего наружу read-only views без канала в блоки/decision
  (`manager.py:1755, 1784`; `composition.py:99, 143-267`); (в) способа
  получить счётчик баров позиции вне VPM в исходниках НЕ существует:
  grep `bars_in_position/max_bars/bars_since/opened_event` по
  runtime, decision_engine, historical_engine, production_blocks —
  0 совпадений вне `model.py:171`; все `bar_count`-вхождения —
  метаданные датасета/результатов (`data_source.py:566-781`,
  `results.py:477-1311`), не счётчик позиции. Счётчик в собственном
  состоянии stateful-блока также не решает задачу: блок не знает,
  открыта ли позиция и когда она открылась; изобретать механизм
  счётчика запрещено. OWNER_DECISION_REQUIRED (OD-2b — канал
  position-контекста, обязательный; без него `time_exit` не
  реализуем). VERIFIED_IN_SOURCE (отрицательные факты — grep).
- bool-семантика (GAP-6/OD-2): как `exit_signal_decl` превращается
  в bool-предикат ExitLogicEvaluator — не определено (общая для всех
  семи зависимость, §5.4).
- **GAP-2 НЕ применим** к time_exit: аудитом НЕ обнаружена фактическая
  зависимость от свечной истории (выход определяется параметром
  `max_bars_in_position` и счётчиком баров, а не ценой/историей;
  `inputs: []`, `:1101`).
- **GAP-5 НЕ применим** к time_exit: выход определяется количеством
  баров, а не ценовым касанием внутри бара; внутрибараная
  неоднозначность ценовых уровней на семантику time_exit не влияет
  (если владелец не определит иную семантику — OD-2).
- Сохранение состояния/детерминированность: как §9.2 (stateful-паттерн
  первый в поставке; NOT_VERIFIED прецедент); конфликт счётчика баров
  с каталожным `stateful: false` — GAP-3.
- Пропуски временных меток: невозможны в потоке (строгая непрерывность
  sequence; немонотонное время отклоняется), дубликаты меток между
  MARKET_DATA_UPDATE и BAR_CLOSED одного шага допустимы
  (`events.py:45-48`) — считаться должен BAR_CLOSED (или иное
  нормативное событие — не определено; OD-2).
- Связь с закрытием: EXIT-сигнал → EXIT_CANDIDATE → EXIT_SIGNAL →
  PERMITTED → H7.5 EXIT-ордер (весь остаток) → NEXT_BAR_OPEN → CLOSED.
  Полный путь существует (§4.1).

---

## 13. Одновременные выходные условия и приоритеты (обязательный раздел)

### 13.1. Что определено (сводка нормативного)

1. **Порядок exit-правил между собой** — определён: `(priority asc,
   rule_id lex asc)`; все правила вычисляются; первое сработавшее —
   primary; все сработавшие — в trace (`logic_evaluator.py:386-456`;
   H6 Q-4; тесты F-05/F-06/F-13 — VERIFIED_BY_TEST).
2. **Exit vs entry на одном событии** — определён: exit имеет
   приоритет в primary-поле (`EXIT_* > ENTRY_*`,
   `decision_engine.py:721-736`; тест F-10 — VERIFIED_BY_TEST);
   entry при INDETERMINATE-exit запрещён (`:737-752`).
3. **Одновременно несколько exit-сигналов → одно решение**: результат
   решения бинарный (`EXIT_CANDIDATE`), «разные» выходы не создают
   разных ордеров: H7.5 дедуп по `(rid, epoch, decision_sha256)` и
   ≤1 outstanding order (`engine.py:544-573, 596-613`).

### 13.2. Матрица сценариев §6 ТЗ

| Сценарий | Определено кодом | Определено контрактом | Подтверждено тестами | Не определено | Требуется решение владельца | Техническое решение архитектора |
| --- | --- | --- | --- | --- | --- | --- |
| initial_stop и fixed_target на одном баре | Нет (нет ни одного реализованного блока) | Нет (внутрибараный порядок цен не моделируется; P-15 явно выводит сравнение с ценой за пределы H.6) | Нет | Внутрибараная последовательность High/Low; кто «первый» | ДА — OD-1 (критическая неопределённость) | Механика фиксации одновременного срабатывания (trace) существует |
| trailing_stop и fixed_target | Нет | Нет | Нет | То же + взаимодействие монотонного trailing с целью | ДА — OD-1 | — |
| break_even и trailing_stop | Нет | Нет (владелец действующего уровня не назначен) | Нет | Семантический конфликт «чей уровень действующий» | ДА — OD-1c | — |
| time_exit и price-based exit | Нет | Нет | Нет | Взаимный порядок | ДА — OD-1 | — |
| partial_close одновременно с другим выходом | Нет; position-слой частичность запрещает | Нет | Нет | Всё | ДА — OD-7 (блокирует сам сценарий) | — |
| Несколько выходов на одном событии | Да: один EXIT_CANDIDATE, primary по Q-4 | Да (P-16) | Да (F-05/F-06/F-13) | — | Нет | — |
| Гэп через защитный уровень | Нет | Нет (цена исполнения всегда NEXT_BAR_OPEN, `pricing.py:188-225`; триггер «цена пересекла уровень гэпом» не определён) | Нет | Триггер при гэпе; цена закрытия при гэпе = next open (определено) | ДА — OD-1b | Исполнение по next open уже фиксировано контрактом |
| Касание нескольких уровней в одном OHLC-баре | Нет | Нет | Нет | Внутрибараная последовательность | ДА — OD-1 | — |
| Повторное событие одного и того же бара | Да: дедуп event_id + непрерывность sequence | Да | Да (`instance.py:438-471`; engine dedup `engine.py:544-573`; VPM guard 4 `manager.py:721-737`; тест E-8) | — | Нет | — |
| Повторное вычисление после восстановления runtime | Да: recover() у всех трёх журналов/слоёв (VPM `manager.py:1341-1399`; Engine `engine.py:2853+`; Ledger `ledger.py:211`) | Да | Да (группы тестов H2/H3 recovery, G2/G3) | Блочное stateful-восстановление (прецедента нет) | Нет | Паттерн описать при реализации |

**Критическая неопределённость зафиксирована:** порядок одновременных
ЦЕНОВЫХ выходных условий НЕ установлен этим аудитом и не может быть
установлен без решения владельца (OD-1). Варианты «сначала стоп, затем
цель» или обратный порядок действующим контрактом НЕ подтверждены.

---

## 14. Position State и жизненный цикл

### 14.1. Подтверждённая последовательность состояний (реальные литералы)

```
FLAT ──(OPENED: ENTRY_SIGNAL + PERMITTED verdict + fill applied)──▶ OPEN
OPEN  ──(CLOSED: EXIT_SIGNAL + PERMITTED verdict + fill applied;
         remaining_qty = 0.0; closed_by = "SIGNAL")─────────────▶ CLOSED
OPEN  ──(RESET_CLEARING: reset-протокол; closed_by = "RESET_CLEARING")▶ CLEARED
```

- Статусы слота: `FLAT`, `OPEN`, `CLOSED`, `CLEARED`
  (`virtual_position/dictionaries.py:65-70`); статусы вхождений:
  `OPEN`, `CLOSED`, `CLEARED` (`:74`); направления: `LONG`, `SHORT`
  (`:78-81`); `closed_by`: `SIGNAL`, `RESET_CLEARING`
  (`model.py:330-333`).
- Таблица FSM: `STATE_CHANGING_TABLE = {OPENED: (FLAT, OPEN), CLOSED:
  (OPEN, CLOSED), RESET_CLEARING: (OPEN, CLEARED)}`
  (`state_machine.py:48-52`); несостоящие переходы: `UNSUPPORTED_OPERATION:
  (OPEN, OPEN)` (`:59-61`).
- Диагностические (не state-changing) исходы: `ENTRY_IGNORED_POSITION_OPEN`,
  `EXIT_IGNORED_NO_POSITION`, `EXECUTION_PRICE_REJECTED`,
  `POSITION_DATA_UNAVAILABLE`, `UNSUPPORTED_OPERATION`
  (`dictionaries.py:34-48`).
- «Вход разрешён» — не статус позиции: решение `ENTRY_CANDIDATE` +
  вердикт `PERMITTED` (`risk_gate/verdict.py:52-61`) + исполнение;
  позиция возникает только после применённого филла (fill-before-advance,
  `composition.py:597-632`).
- Reconciliation: `ExecutionAuditCoordinator.deliver()` — структурная
  непрерывность + observe_many + `reconcile()` = РОВНО `RECONCILED`,
  иначе `QUARANTINED` (`coordinator.py:250-377`); финализация прогона:
  `finalize_audit()` = `reconcile_layers()` по всем слоям
  (`virtual_integration.py:976-988, 451-466`).
- Сбор HE-4: `HistoricalRunResultsCollector.collect(...)` — счётчики
  `exit_candidates/exit_rejected/exit_signals`, fills, transitions;
  profitability — `UNAVAILABLE/NOT_COLLECTED`
  (`results.py:647-698, 801-843, 968-975`).

### 14.2. Владение состоянием и права изменения

| Компонент | Владеет | Может изменять | Доказательство |
| --- | --- | --- | --- |
| VirtualPositionManager | slot-статусы, вхождения, `opened_qty/remaining_qty/avg_entry_price`, watermarks, PositionJournal | Только VPM; единственная мутирующая точка из внешних — glue (`vpm.apply`, `vpm.on_reset`) | `manager.py:192+`; `composition.py:607-609`; `engine.py:91-123` (read-only `PositionStateSource`) — VERIFIED_IN_SOURCE |
| ExecutionEngine | order/fill-состояния, ExecutionJournal | Только engine; VPM не трогает напрямую | `engine.py:167`; `composition.py:99+` — VERIFIED_IN_SOURCE |
| AuditLedger | audit chain (DC-9) | Только ledger (AL-1: «Конструируется ТОЛЬКО AuditLedger») | `audit_ledger/model.py:579-605` — VERIFIED_IN_SOURCE |
| DecisionEngine/SignalInterpreter/RiskGate | ничего о позиции (position-blind) | ничего | grep — отрицательный (§17.5) — VERIFIED_IN_SOURCE |

### 14.3. Остаточный объём, передача состояния, восстановление

- Остаточный объём: `remaining_qty` — поле `VirtualPosition`; живёт
  только внутри VPM; инвариант `remaining_qty ≤ opened_qty`
  (`model.py:237-239`); при закрытии обнуляется одним шагом
  (`manager.py:1068`).
- Передача между историческими событиями: VPM-состояние иммутабельное
  (`VirtualPosition` frozen, `model.py:148-149`); наружу — read-only
  `position_view/portfolio_view` (`manager.py:1755, 1784`), протокол
  `PositionStateSource` (`engine.py:91-123`), реализация
  `VpmPositionStateSource` (`composition.py:99, 143-267`).
- Детерминированное восстановление: ДА, по слоям — `vpm.recover()`
  (replay собственного журнала с хеш-верификацией; дефект журнала →
  UNRECOVERED, «никакого частичного восстановления/„догадок"»,
  `manager.py:1341-1399`), `ExecutionEngine.recover()`
  (`engine.py:2853-3010`), `AuditLedger.recover()`
  (`ledger.py:211+`). Identity-хеши исключают wall-clock
  (`processing_timestamp` вне identity, V-9=B).
- Повторное событие не может незаметно повторно закрыть позицию:
  (а) advance-водяной знак (`v ≤ confirmed → no-op`, gap →
  `PositionStateError(GAP_DETECTED)`, `manager.py:458-459, 569-588`);
  (б) дедуп решения по `decision_sha256` (guard 4, `manager.py:721-737`
  — protocol_violation при повторе); (в) engine dedup
  (`engine.py:544-573`); (г) идемпотентный
  `confirm_fill_applied` (`engine.py:2065-2114`); (д) FSM-переходы
  из терминальных статусов запрещены (`lifecycle.py:14`,
  VPM-тесты E-8). VERIFIED_IN_SOURCE + VERIFIED_BY_TEST.

### 14.4. Связь компонентов (цепочка)

Virtual Position (владелец состояния) ↔ Virtual Execution (ордера/
филлы; читает позицию через протокол) ↔ Execution Audit Glue
(единственный двусторонний координатор: доставляет ExecutionJournal →
AuditLedger, выполняет `vpm.apply`/`vpm.on_reset`) ↔ Audit Ledger
(DC-9 chain, 6 слоёв) ↔ HE-3 (driver/integration/finalize_audit) ↔
HE-4 (счётчики/разделы). Направление зависимостей: H7.4 не импортирует
H7.5 и наоборот — только glue импортирует оба (ED-19, AST-гейт;
`execution_audit_glue/__init__.py:17-34`).

---

## 15. VirtualOrder / VirtualFill / AuditRecord (DC-8 / DC-9)

### 15.1. Уточнение нумерации контрактов (важно)

В ТЗ HE-P13 §8 контракты DC-8/DC-9 упомянуты как VirtualOrder/VirtualFill.
Фактическая маркировка в коде: **VirtualOrder и VirtualFill — оба
конкретизации DC-8** («VirtualFill — DC-8 конкретизация»,
`virtual_execution/models.py:293`; класс-маркировка DC-8 у VirtualOrder,
`models.py:119`); **DC-9 — AuditRecord** («DC-9 — AuditRecord»,
`audit_ledger/model.py:581`). Никаких «альтернативных типов» не создаётся
и не требуется; несоответствие нумерации в ТЗ зафиксировано здесь как
факт документации, не кода.

### 15.2. VirtualOrder — поля (verbatim, `models.py:127-147`)

`runtime_instance_id, execution_run_id, instrument_id, decision_sha256,
signal_sha256, verdict_sha256, stream_epoch, state_version_after,
event_id, event_type, sequence_number, signal_kind, side, quantity,
quantity_basis, order_policy_version, execution_config_sha256,
created_event_binding, eligible_bar_binding, state, order_sha256`.
Identity — `identity.py:36-56` (`ORDER_IDENTITY_FIELDS`); `state` НЕ
входит в identity (`models.py:124-125`); `order_sha256` проверяется в
`__post_init__` (`:215-223`).

### 15.3. VirtualFill — поля (verbatim, `models.py:292-308`)

`order_sha256, quantity, execution_price, execution_config_sha256,
runtime_instance_id, decision_sha256, state, transition_binding,
fill_sha256`. Ключевые контракты: `quantity` = РОВНО `order.quantity`
(ED-5, полный филл); `execution_price` — РОВНО принятый тип
ExecutionPrice (VP-5; isinstance-проверка guard 1 VPM); fill_sha256 =
canonical по `{order_sha256, quantity, execution_price_sha256,
execution_config_sha256}` (`:336-342`; `identity.py:60-65`);
`transition_binding` — только при APPLIED.

### 15.4. Какие существующие типы применимы для выхода

- `signal_kind = "EXIT_SIGNAL"` — валиден для order-создания;
  side разворачивается от `PositionView.direction` (LONG→SELL,
  SHORT→BUY), `quantity_basis = "EXIT_REMAINING_POSITION"` =
  весь `remaining_qty` (`engine.py:697, 720-739`;
  `dictionaries.py:25-29`). Тест `test_order_lifecycle.py:295-310`
  (VERIFIED_BY_TEST).
- Обязательные поля provenance: полный каскад sha256
  (`decision_sha256 → signal_sha256 → verdict_sha256`), bindings
  события, `execution_config_sha256` — audit consistency обеспечивается
  цепочкой хешей и reconcile (§14.4).
- Отмены/отказы в виртуальном контуре: системные отмены PENDING
  по закрытому набору причин `("RESET", "EXECUTION_WINDOW_EXPIRED",
  "PRICE_EVIDENCE_UNAVAILABLE", "PRICE_EVIDENCE_INVALID")`
  (`dictionaries.py:35-40`); пользовательской отмены нет; fill-исходы —
  «протокол трёх исходов» `OUTCOME_1_APPLIED / OUTCOME_2_VOIDED /
  OUTCOME_3_EXECUTION_BLOCKED` (`dictionaries.py:139-140`).
- Идемпотентность: dedup ордеров по `(rid, epoch, decision_sha256)`
  (идентичное содержимое → существующий ордер; различное →
  `ExecutionStateError`), идемпотентный confirm, append-before-state
  журнал (`engine.py:544-573, 792-796, 2065-2114`).
- H7.5 граница: только H7.5 создаёт order-like объекты; N-12 — явный
  флаг, default запрещено (`virtual_execution/__init__.py:8-27`;
  OWNER_DECISION_MATRIX.md:320; `models.py:77`;
  `engine.py:497-510`). Импорт-изоляция ED-19 (AST-гейт).
- **Если новый тип данных потребуется** (например, partial fill):
  существующих контрактов недостаточно, потому что ED-5 прямо
  фиксирует полный филл, а PD-5 — полное закрытие (§11.2); новый тип
  этим аудитом НЕ создаётся (ТЗ §8/§16), изменение контрактов — OD-7.

### 15.5. AuditRecord (DC-9) — поля (verbatim, `audit_ledger/model.py:579-605`)

`audit_index, layer, record_kind, record_sha256, decision_sha256,
runtime_instance_id, event_id, stream_epoch, payload, run_identity,
event_time, processing_timestamp, prev_audit_sha256, audit_sha256`
(закрытый состав v1 — 14 полей; конструируется ТОЛЬКО AuditLedger).
Слои: DECISION_STREAM, SIGNAL, RISK, POSITION, EXECUTION, LEDGER
(`dictionaries.py:34-47`). POSITION-слои — verbatim зеркало
PositionJournal kinds (`:230-238`); EXECUTION — 11 kinds (`:252-264`).

---

## 16. Registry и интеграция Production Blocks

### 16.1. Как четыре принятых блока доходят до реального HE-3 runtime

1. Каталожные записи IMPLEMENTED (с `implementation_ref:
   "historical_engine/production_blocks/<name>.py::<NAME>_EXECUTOR"`)
   существуют как DOCUMENTS (markdown), НЕ в
   `block_catalog_initial_v1.json`:
   bar_range (`DOC/HE_P2_FIRST_COMPUTATION_BLOCK_SPEC.md:309-332`),
   candle_body (`DOC/HE_P4_NEXT_COMPUTATION_BLOCKS_AUDIT.md:792-822`),
   volume_value и candle_direction
   (`DOC/PRODUCTION_BLOCK_CATALOG.md:430-463, 549-581`).
2. Spec-регистрация: fixture-каталог H.3
   (`runtime_test_blocks/data/runtime_test_fixture_catalog_v1.json`)
   + spec-entry factories четырёх блоков регистрируются в
   `BlockRegistry` владельческим/тестируемым кодом
   (`test_hep12_readiness_harness.py:213-228`) — именно так блоки
   проходят валидацию спецификаций.
3. Executive-регистрация: `register_production_executors(...)`
   → `ExecutiveBlockRegistry.register(executor,
   specification_registry=...)` (`production_blocks/registration.py:73-134`;
   `strategy_runtime/blocks.py:130-198`) — fail-closed проверки:
   наличие спецификации, статус (SPECIFIED запрещён), stateful/outputs/
   params соответствие, запрет повторной регистрации.
4. Интеграция: `VirtualRunConfig(specification_registry=...,
   executive_registry=...)` → `VirtualIntegrationBuilder.build`
   → `RuntimeAssembler` → per-instance `_resolve_executors`
   (`virtual_integration.py:264-270, 501-544`;
   `instance.py:258-283`).
5. Исполнение: `_execute_blocks` на каждом событии
   (`instance.py:601-670`); результат → trace → `DecisionInput.
   block_outputs` (`decision_input.py:244-251`); решения → журналы
   → Audit Ledger → `finalize_audit()` → HE-4
   (`virtual_integration.py:851-913, 976-988`;
   `results.py`).
6. Верификация `implementation_ref` — резолюция владельцем/тестами
   (`path::ATTR` → import → getattr → identity): прецеденты
   `test_hep3_bar_range.py:775-793`, `test_hep7_volume_value.py:780-793`;
   ядро содержимое ref НЕ сверяет (`PRODUCTION_BLOCK_CATALOG.md:531`).

### 16.2. Точки интеграции будущих Exit Blocks (те же механизмы, без обходных путей)

1. Каталожная запись: promote существующей SPECIFIED-записи до
   IMPLEMENTED + `implementation_ref` (монотонный promote с
   неизменным material contract, `registry.py:88-106`) или новая
   версия записи при изменении контракта (GAP-3/GAP-6 скорее всего
   требуют новую версию — материал меняется → promote отклонится).
2. `BlockExecutor`-инстанс в `historical_engine/production_blocks/`
   (паттерн `bar_range.py:101-110`); для stateful — `initial_state`
   + `next_state` (первый stateful production-блок).
3. Регистрация через `register_production_executors` — НИКАКИХ
   отдельных/обходных registry, fixture-registry вместо production —
   запрещено ТЗ §9.4. Definition: экземпляр с `role: "exit_rule"` + `exit_logic.rules`
   (схема 68-81); параметр — dot-name в `params` профиля с явной
   привязкой ParamSpec.
5. Отдельный параллельный runtime / перенос бизнес-логики в HE-4 —
   запрещены; HE-4 — read-only счётчики (`results.py:2-4`).

### 16.3. Отсутствующие звенья для Exit Blocks

- Сам executor и каталожный promote (для всех 7);
- position/history-канал в контексте блока (GAP-1/GAP-2 — не
  существует ни типа, ни протокола);
- stateful-паттерн production-блока + согласование с каталожным
  `stateful: false` (GAP-3; прецедента нет);
- согласование decl-выходов с bool-предикатом (GAP-6).

---

## 17. DecisionEngine, SignalInterpreter и RiskGate

### 17.1. Как exit computation становится доступен DecisionEngine

`BlockExecutionResult.outputs` → execution_trace текущего события →
`DecisionInputAdapter.build_input` читает trace
(`decision_input.py:244-251`) → `DecisionInput.block_outputs` →
`ExitLogicEvaluator.evaluate` (`decision_engine.py:519-525`).
Без Runtime: унитарные тесты подают чистые `block_outputs`
(`test_f_exit_rules.py:12-14, 100-118`).

### 17.2. Может ли текущий DecisionEngine интерпретировать выход

ДА — это первоклассный путь: `EXIT_CANDIDATE/EXIT_REJECTED` + полный
`ExitDecisionPart` в каждом решении (`decision_engine.py:693-706`,
`decision_model.py:281-319`). Но: **оценка exit не зависит от наличия
позиции** — DecisionEngine position-blind (grep — 0 знаний о позиции;
§17.5). «Выход» в decision layer — это результат правил definition, а не
реакция на открытую позицию.

### 17.3. SignalInterpreter и RiskGate

- Interpreter: `EXIT_CANDIDATE → EXIT_SIGNAL` (таблица закрыта,
  `policy.py:118-124`; тест A-2 — VERIFIED_BY_TEST); interpreter не
  вычисляет цены, не анализирует позиции (правила 5/7/9).
- RiskGate: EXIT — integrity-only pass-through: риск-группы не
  оцениваются, `PERMITTED` гарантирован, `BLOCKED/INDETERMINATE`
  невозможны (`gate.py:495-517`; `verdict.py:299-323, 374-388`;
  тесты D-1/D-9/D-10 — VERIFIED_BY_TEST). **RiskGate не может
  заблокировать защитный выход** — это контрактное свойство (RQ-1),
  конфликта «защитный выход vs входовые лимиты» не существует
  (тест D-9 доказывает: те же лимиты, что BLOCK на ENTRY, не
  действуют на EXIT).
- Гарантии закрытия уже открытой позиции: на уровне decision/risk
  гарантии нет (позиции не видят); на уровне H7.5: EXIT@OPEN → ордер
  на весь остаток; EXIT@FLAT → `NO_OPEN_POSITION_EXIT` (без ордера);
  на уровне VPM: `EXIT_SIGNAL @ OPEN → CLOSED`; повторный EXIT после
  закрытия → `EXIT_IGNORED_NO_POSITION` (диагностика, без мутации).
  VERIFIED_IN_SOURCE (`engine.py:640-675`; `state_machine.py:65-88`).

### 17.4. Тесты decision/signal/risk (существующие, поимённо)

- `decision_engine/tests/test_f_exit_rules.py`: F-01…F-13 —
  предикат/типизация/порядок/приоритет/сессионная граница;
- `signal_interpretation/tests/test_a_decision_signal_mapping.py`:
  A-1…A-8 (в т.ч. A-2 EXIT_CANDIDATE→EXIT_SIGNAL, A-5
  EXIT_REJECTED→NO_SIGNAL, A-8 fail-closed);
- `risk_gate/tests/test_d_exit.py`: D-1, D-9, D-10.

### 17.5. Позиционные знания трёх слоёв (негативные факты)

grep `position/exposure/in_position/open_position/close_position` по
исходникам decision_engine/signal_interpretation/risk_gate: знания о
конкретной открытой позиции отсутствуют; `exposure` — только
constraint-группы/поля контекста (ENTRY-path); слово `position` в
decision_engine — только «позиция правила в definition»
(`decision_model.py:185`). **GAP (зафиксирован): текущая система не
имеет семантики «закрыть конкретную открытую позицию по её состоянию»
на decision-уровне** — она появляется только в H7.5/VPM через
EXIT_SIGNAL@OPEN.

---

## 18. No-look-ahead и event-time audit

### 18.1. Типы событий и их роль для выходов

- Runtime-события (закрытый набор 5):
  `MARKET_DATA_UPDATE`, `BAR_CLOSED`, `SESSION_STARTED`,
  `SESSION_ENDED`, `RESET_REQUESTED` (`events.py:72-79`).
  Для вычисления выходов нормативно доступен только `BAR_CLOSED`
  (единственное событие с баром).
- `SAME_EVENT_LATER_POINT`, `LATER_EVENT`, `OWNER_EXPLICIT`,
  `MARK_PRICE` — НЕ event-типы: это ценовые политики/базисы
  VirtualPosition (`virtual_position/dictionaries.py:89-95, 292-298`).
  Execution price H7.5: `price_source_policy = LATER_EVENT`,
  `price_basis = OWNER_EXPLICIT` (`pricing.py:188-225`).

### 18.2. Исторические часы и порядок

- `SimulationClock`: продвижение ТОЛЬКО event_time; назад — ошибка;
  равенство допустимо (`clock.py:119-152`).
- Порядок доставки: `(event_time, FIGI)` — глобальная сортировка;
  РОВНО одна попытка доставки; остановка при любом отказе
  (`event_driver.py:432-442, 568-618`).
- Admission-гейты runtime: epoch/id/sequence/time
  (`instance.py:438-471`).
- Prefix invariance: добавление будущих баров не меняет префикс
  записей (D2, `test_hep12_readiness_harness.py:947-1053` —
  VERIFIED_BY_TEST; прогоны HE-P12/HE-P13 — VERIFIED_BY_REAL_RUN §25).
- Deterministic replay: восстановление всех слоёв из журналов
  (§14.3).

### 18.3. Доступность High/Low/Close и цена исполнения

- `BAR_CLOSED` payload содержит validated bar {open, high, low, close,
  volume} (`events.py:88-92`); OHLC-геометрия проверена
  (`:169-174`); данные прошли двойную валидацию (data_source + H.3,
  `bar_range.py:43-47`).
- High/Low доступны БЛОКУ на текущем закрытом баре — следовательно,
  обнаружение ФАКТА касания уровня High/Low на закрытом баре возможно
  без заглядывания в будущее (данные доставлены).
- **Цена исполнения — НЕ выбирается блоком**: NEXT_BAR_OPEN
  (`bar["open"]` события T), без округления/slippage/normalization
  (`pricing.py:188-225`; PD-7/PD-8). MARK_PRICE — только basis
  valuation VPM, НЕ цена исполнения (`dictionaries.py:298`). Сликвидность
  rounding/slippage блок применять НЕ МОЖЕТ (provenance
  `{"applied": False}` — контрактом).
- Момент обнаружения vs момент исполнения: обнаружение — на
  BAR_CLOSED бара T; исполнение — open бара T+1 (LATER_EVENT),
  causality-проверки price `state_version > signal.state_version_after`
  (`virtual_position/pricing.py:370-412`, «цена до сигнала = look-ahead»
  → `PRICE_CAUSALITY_REJECTED`). Это разделение уже в контракте.

### 18.4. Внутрибараная неоднозначность (спецразбор)

- Факт: в одном баре High и Low могут пересекать разные уровни
  (стоп и цель одновременно); последовательность внутри бара
  неизвестна и НИГДЕ не моделируется: ни событий внутри бара, ни
  контракта разрешения, ни теста.
- Существующий механизм, который НЕ решает эту задачу: Q-4 порядок
  exit-правил — это порядок ПРАВИЛ definition (детерминизм выбора
  primary), не реконструкция внутрибараной хронологии цены.
- Разрешение: **только OWNER_DECISION_REQUIRED** (OD-1): владелец
  должен определить нормативное поведение (например: «при
  одновременном пересечении стопа и цели на одном закрытом баре —
  [вариант владельца]»), до реализации price-based exit. Аудитор не
  выбирает (ТЗ §6/§11). Какие контракты должны определить это
  поведение: каталожные usage_constraints семейства + новая
  exit-semantics спецификация (уровень Exit Engine EG-1, упомянут в
  purpose atr_stop) + possibly H6-дополнение; HE-P13 не создаёт этот
  контракт.

---

## 19. Failure Modes / fail-closed (матрица)

Источники риска — реальные механизмы; «требуемое поведение» —
фактически предусмотренное контрактами поведение. Тест = конкретный
тест baseline, где он существует.

| # | Случай | Источник риска | Существующая защита | Тест | Требуемое поведение | Статус |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Отсутствующий блок (ссылка definition) | `_resolve_executors` | `UnsupportedBlock` fail-closed | `instance.py:258-283`; H2 `test_a_definitions.py:46-61` | отказ сборки | PASS |
| 2 | Отсутствующий executor | ExecutiveBlockRegistry.require | `UnsupportedBlock` | `blocks.py:204-212` | отказ | PASS |
| 3 | SPECIFIED-блок подан в исполнение | `register` | `UnsupportedBlock("статус SPECIFIED ONLY…")` | `blocks.py:158-163` | запрет | PASS (VERIFIED_IN_SOURCE; контроль регресса §25) |
| 4 | Неверный registry / fixture-подмена | сборка | duplicate/fixture gating; `allow_fixtures=False` для production | `registry.py:39-61`; `test_c_registry.py:241-255` | отказ | PASS |
| 5 | Несовместимое семейство (exit-правило ссылается на не-exit блок) | validate_references | `DefinitionError` | `strategy_definitions/validate.py:179-191`; `test_a_definitions.py:144-162` | отказ | PASS |
| 6 | Несовместимое событие (exit-оценка на сессии) | decision | `SESSION_BOUNDARY` — нет решения | `test_f_exit_rules.py` F-11 | no decision | PASS |
| 7 | Отсутствующий параметр | Stage A | `ProfileError` | `parameter_profiles/validate.py:100-104`; `test_g_params_profiles` | отказ | PASS |
| 8 | Неправильный тип/диапазон параметра | Stage A | `ProfileError` (min/max/type) | `validate.py:106-119` | отказ | PASS |
| 9 | Недостаточная история (ATR/trailing) | — | НЕТ (канала истории нет; hint не читается) | — | fail-closed | GAP (GAP-2/3; OD-4) |
| 10 | Некорректная цена / NaN/Inf / ≤0 | data_source + H.3 | отказ dataset / `InvalidEvent`; блок — `BlockExecutionError` (прецедент bar_range) | `data_source.py:474-527`; `events.py:126-174`; `bar_range.py:84-98` | отказ | PASS |
| 11 | Некорректный контекст позиции | VPM guards 0-9 | `PositionStateError/PositionInputError` до мутаций | `manager.py:594-598+`; тесты G-групп | отказ | PASS |
| 12 | Отрицательный остаточный объём / закрытие больше остатка | VPM | инвариант `remaining ≤ opened`; EXIT = весь остаток; частичность запрещена | `model.py:237-239`; `test_group_e_state_machine.py:186-213` | запрет | PASS (частичность — OD-7) |
| 13 | Повторный exit signal | VPM guard 4 / engine dedup | protocol_violation + `PositionStateError`; engine dedup | `manager.py:721-737`; `engine.py:544-573`; E-8 | no-op/отказ | PASS |
| 14 | Повторный fill | engine | один fill на ордер; confirm идемпотентен | `engine.py:1914, 2065-2114`; `test_fill_handoff.py:230-259` | no-op | PASS |
| 15 | Повторная финализация | glue/ledger | reconcile идемпотентен (dedup по (layer, record_sha256)) | `ledger.py:460-465`; `coordinator.py:250-377` | no-op | PASS |
| 16 | Конфликт нескольких выходов | decision | один EXIT_CANDIDATE, primary по Q-4 | `logic_evaluator.py:386-456`; F-05/06/13 | детерминировано | PASS (порядок правил); внутр. бара — OD-1 |
| 17 | Несогласованность VP ↔ VE | glue | reconciliation РОВНО RECONCILED, иначе QUARANTINED | `coordinator.py:343-361` | quarantine | PASS |
| 18 | Несогласованность Audit Ledger | ledger | recompute record_sha256, mismatch → incident, не в chain | `ledger.py:433-459` | отказ | PASS |
| 19 | Восстановление после прерывания | recover() | полная replay с хеш-верификацией; дефект → UNRECOVERED | `manager.py:1341-1399`; H-группы тестов | отказ или полное восстановление | PASS |
| 20 | Повреждение provenance | identity | `order_sha256`/`fill_sha256`/`audit_sha256` пересчитываются и сверяются | `models.py:215-223, 336-342`; `model.py:696-704` | отказ | PASS |
| 21 | Недетерминированный результат | harness/тесты | AST-запреты time/random; deterministic replay тесты | `test_hep12_readiness_harness.py` (S3, D-реплей) | запрет | PASS |
| 22 | decl-выход вместо bool (GAP-6) | ExitLogicEvaluator | `EXIT_TYPE_MISMATCH` → правило не сработало (fail-closed) | F-04 | не превращать декларацию в сигнал | PASS (защита есть) — но семантику надо определить (OD-2) |

Ни одна строка не заявляет защиту, существующую только декларацией:
строки с «НЕТ» (9) прямо помечены GAP.

---

## 20. Test Strategy (план будущей реализации; тесты НЕ создаются в HE-P13)

Общий принцип: ожидаемые значения каждого будущего теста должны
вытекать из уже существующих контрактов (каталог/Stage A/Q-4/P-15/
PD-5/ED-5/NEXT_BAR_OPEN) либо явно помечаться как требующие решения
владельца. Фиктивные ожидания запрещены. До разрешения OD-1/OD-2
price-based no-look-ahead и predicate-тесты НЕ МОГУТ быть написаны
с конкретными ожиданиями — это условие остановки срезов (§22).

### 20.1. Общий каркас для каждого из семи блоков

1. contract tests: соответствие executor ↔ каталожная запись
   (outputs/params/stateful; `ExecutiveBlockRegistry.register`);
   implementation_ref резолюция (прецедент `test_hep3_26`);
2. parameter validation: Stage A bounds (`stop_fraction` и пр.) —
   refusal-тесты профиля;
3. event compatibility: оценка на BAR_CLOSED / SESSION_* / RESET;
4. deterministic unit tests: одинаковые входы → бит-в-бит выходы;
5. state transition tests (для stateful): initial_state → next_state,
   транзакционность при ошибке;
6. boundary tests: параметры на границах диапазонов (0.0/1.0/int min);
7. invalid input tests: NaN/Inf/нулевой/отрицательный бар —
   `BlockExecutionError`;
8. fail-closed tests: ошибка блока не мутирует состояние и не
   создаёт решения;
9. no-look-ahead tests: выход зависит ТОЛЬКО от доставленных событий;
   добавление будущих баров не меняет префикс (паттерн D2);
10. replay tests: восстановление из журналов → идентичный инвентарь
    решений/позиций;
11. prefix invariance tests: паттерн D2 HE-P12 для exit-пути;
12. duplicate event tests: повторный event_id/sequence — отказ;
    повторная подача решения — protocol_violation;
13. audit reconciliation tests: layer-журналы → RECONCILED после
    exit-событий;
14. full HE-3 integration tests: реальный путь (паттерн
    test_hep12_readiness_harness `_build_and_run`);
15. HE-4 result consistency tests: `exit_candidates/exit_signals`
    счётчики согласованы с журналами; profitability остаётся
    NOT_COLLECTED (не фиктивные значения).

### 20.2. partial_close — дополнительные тесты (при условии OD-7)

несколько последовательных частичных закрытий; остаточный объём после
каждого; закрытие ровно остатка; попытка закрытия больше остатка →
отказ; повторное событие → no-op; повторный fill → идемпотентность;
reconciliation после КАЖДОГО изменения; корректное завершение позиции
(CLOSED при remaining==0). Примечание: при текущих контрактах PD-5/ED-5
все эти тесты невозможны (защита и есть тест: E-9-паттерн
`PARTIAL_CLOSE_UNSUPPORTED`).

### 20.3. trailing_stop — дополнительные тесты (при условии OD-5)

state persistence между событиями; повторное воспроизведение
последовательности → идентичный уровень; последовательность обновлений
(фиксируется trace); монотонность уровня — ТОЛЬКО если будет
подтверждена контрактом владельцем (сейчас не подтверждена — тест не
пишется); восстановление runtime (recover → идентичное состояние).

### 20.4. time_exit — дополнительные тесты (при условии OD-2b)

историческое время (только event_time, без системного); пропущенные
бары — невозможны по протоколу (негативный тест протокола); повторные
временные метки между событиями одного шага; фиксированные исторические
метки вместо часов (паттерн S3 HE-P12).

---

## 21. Dependency Graph

### 21.1. Узлы и зависимости (направление «зависит от»)

```
[OD-1 порядок одновременных ценовых выходов (GAP-5)] ──▶ price-based exit семантика
[OD-2 форма bool-предиката (GAP-6)] ──▶ все 7 блоков
[OD-2b position-контекст в блок (GAP-1)] ──▶ initial_stop, fixed_target,
        break_even, time_exit, partial_close, trailing_stop
[OD-3 значения параметров (владелец)] ──▶ профили всех блоков
[OD-4 ATR-конвенция + история (GAP-2/3)] ──▶ atr_stop, trailing_stop
[OD-5 trailing-алгоритм/монотонность] ──▶ trailing_stop
[OD-6 определение R/издержки (GAP-8)] ──▶ break_even
[OD-7 новая контрактная архитектура частичности (GAP-4)] ──▶ partial_close
[Тех: stateful production block pattern (первый)] ──▶ atr_stop,
        trailing_stop, time_exit (и любой накопляющий блок)
[Тех: promote каталожной записи ≥ IMPLEMENTED + implementation_ref]
        ──▶ все 7
[Тех: definition (role exit_rule) + профиль] ──▶ все 7
[OD-9 включение исполнения (position-layer)] ──▶ фактическое закрытие
        позиций (все 7 на position-уровне)
```

Позиционно-«свободных» (вычислимых без position-context) блоков среди
семи НЕТ (исправлено в v1.1): `time_exit` требует OD-2b как
обязательную зависимость (§12.2), `initial_stop`/`fixed_target`
(арифметика доли от цены входа), `break_even` (R/цена входа) и
`trailing_stop` (GAP-1) также требуют OD-2b; `atr_stop` — OD-2b
только если якорь уровня привязан к цене входа (открытый вопрос
OD-4), плюс OD-4/OD-5 обязательны для обоих история-блоков;
`partial_close` — OD-7 (изменение protected-контрактов, наиболее
зависимый). Общие зависимости всех
семи: GAP-6 (predicat, OD-2) + каталожный promote + definition wiring
+ OD-3 (значения параметров).

### 21.2. Обязательная таблица Proposed Stages

| Proposed Stage | Scope | Dependencies | Allowed Paths | Acceptance Criteria | Blocking Decisions |
| --- | --- | --- | --- | --- | --- |
| S-1. Контрактная ратификация | Зафиксировать (документом владельца, не кодом): OD-1 (порядок одновременных), OD-2 (bool-семантика decl-выходов), OD-2b (канал position-контекста — ОБЯЗАТЕЛЬНО, требуется всем блокам, включая time_exit: §12.2), OD-4 (ATR-конвенция/известность) | нет | только документация (новое ТЗ/дополнение H6-матрицы владельцем) | подписанный владельцем контракт-документ; без него — STOP | OD-1, OD-2, OD-2b, OD-4 |
| S-2. Вертикальный срез «первый exit-блок»: time_exit — **BLOCKED до разрешения зависимостей** | executor time_exit (stateful счётчик баров позиции) + promote записи + definition wiring + унитарные/интеграционные тесты §20 | OD-2b (ОБЯЗАТЕЛЬНЫЙ: счётчик баров позиции невозможен без position-context — §12.2), OD-2 (форма bool-предиката), OD-3 (значение max_bars_in_position), stateful-паттерн; без их разрешения срез не стартует | `historical_engine/production_blocks/` (новый файл-блок), `historical_engine/tests/` (новый тестовый файл), НЕ трогать: каталог JSON (только promote через API в тестовой сборке), VP/VE/DE/SI/RG | 15 passed harness + полный регресс; prefix invariance; RECONCILED; никакой торговли (execution остаётся выключен) | OD-2b (обязательный), OD-2, OD-3 |
| S-3. Доля-блоки: initial_stop, fixed_target | аналогично S-2; уровень = f(цена входа) → требует позиционный канал или owner-уточнение | S-1, S-2 (паттерн), OD-2b, OD-3 (значения); OD-1/OD-2 (GAP-5/GAP-6) | те же | как S-2 | OD-1, OD-2b, OD-3 (+OD-3a для fixed_target) |
| S-4. История-блоки: atr_stop, trailing_stop | stateful накопление истории или новый канал (OD-4); ATR-конвенция; trailing_stop дополнительно OD-2b (GAP-1) и OD-5 | S-1..S-3, OD-4, OD-5; trailing: + OD-2b | те же | как S-2 + replay-тесты состояния | OD-4, OD-5 (+OD-2b для trailing_stop) |
| S-5. break_even | требует R (OD-6); учёт комиссий (GAP-8) | S-3, OD-6, OD-1/OD-2 (GAP-5/GAP-6), OD-3 | те же | как S-2 | OD-1, OD-2, OD-3, OD-6 |
| S-6. Контрактная архитектура частичности (отдельный этап) | OD-7: проект PD-5-new/ED-5-new/reconciliation | S-1; отдельная авторизация владельца на изменение protected-контрактов | отдельное ТЗ; НЕ в рамках «exit-блоков» | отдельный acceptance | OD-7 (обязательное); OD-1/OD-2 при последующей реализации блока || S-7. Позиционный слой (вне HE-P13) | включение исполнения, реальные закрытия | OD-9; вся предыдущая цепочка | вне scope HE-P13 | отдельная авторизация | OD-9 |

Условия остановки любого срезa: любое несоответствие существующему
контракту; необходимость правки protected-файлов; невозможность
теста без изобретённого торгового значения; недоступность владельческого
решения из S-1.

---

## 22. Recommended Implementation Sequence (резюме порядка)

1. S-1 (контрактная ратификация владельцем) — без кода.
2. S-2 time_exit — **BLOCKED** до разрешения OD-2b (position-context —
   обязательная зависимость: счётчик баров позиции недостижим вне
   VPM, §12.2), OD-2 (форма bool-предиката) и OD-3 (значения
   параметров). Первым реализуемым блоком может быть любой из
   S-2..S-5 — и только после разрешения его собственных зависимостей;
   position-free «первого среза» не существует.
3. S-3 initial_stop + fixed_target (доля от цены входа; требует
   позиционного канала — OD-2b, OD-2, OD-3/OD-3a).
4. S-4 atr_stop + trailing_stop (история/stateful; после OD-4/OD-5,
   плюс OD-2b для якоря уровня).
5. S-5 break_even (после OD-6, плюс OD-2b).
6. S-6 partial_close — только после отдельной контрактной работы OD-7.
7. S-7 — позиционный слой исполнения — отдельная авторизация (OD-9).

Тестирование без реальной стратегии: возможно для всех срезов S-2..S-5
(синтетические definition/profile на принятых fixture-контурах, как
HE-P12); открытая виртуальная позиция требуется только для
position-интеграционных тестов (S-7, вне HE-P13); несколько
последовательных событий — нужны для stateful-блоков (S-2/S-4).

---

## 23. Owner Decisions (матрица)

Формат: ID / точный вопрос / почему нельзя решить самостоятельно /
варианты из существующих контрактов / последствия откладывания /
что блокируется. Категории A-H из ТЗ §15.

| ID | Кат. | Точный вопрос | Почему нельзя самому | Варианты, следующие из контрактов | Если отложить | Блокирует |
| --- | --- | --- | --- | --- | --- | --- |
| OD-1 | C/D | Нормативный порядок одновременных ценовых выходов на одном баре (стоп/цель/trailing; гэп через уровень; касание нескольких уровней в одном OHLC) | Внутрибараная хронология цены не моделируется ни кодом, ни контрактом; выбор = изобретение торгового правила (запрещено ТЗ §1/§6) | Из контрактов ничего не следует прямо; H6 прямо вывел сравнение с ценой за пределы decision-слоя (P-15) | price-based exit остаётся нереализуемым корректно | S-1→все price-based срезы (S-3, S-4, S-5); S-6/partial_close — если семантика включает ценовой триггер |
| OD-2 | A/D | Что является значением decl-выходов и как формируется bool-предикат (GAP-6): bool-флаг? отдельный выход? новый контракт | P-15 требует bool; каталог декларирует decl; «выход существует = сработало» отклонён H6 | (а) новый bool-выход в новой версии записи; (б) decl + владелец определяет интерпретацию | все exit-блоки не могут быть реализованы | S-2..S-5 |
| OD-2b | A/B | Канал доставки position-контекста (цена входа/направление/момент открытия/bars-in-position) в вычислительный блок (GAP-1). Для `time_exit` — ОБЯЗАТЕЛЬНАЯ зависимость: источник момента открытия/счётчика баров вне VirtualPosition не существует (`opened_event_anchor` — `virtual_position/model.py:171`, недостижим из блоков/decision; §12.2) | Новая архитектурная поверхность, не покрытая контрактами; альтернатива — семантика на decision-уровне | (а) расширить BlockExecutionContext (новая версия контракта blocks); (б) позицион-независимая семантика блоков — для time_exit НЕ применима (параметр определён через позицию); (в) отдельный exit-engine слой (EG-1) | initial_stop/fixed_target/break_even/time_exit/partial_close/trailing_stop нереализуемы | S-2 (BLOCKED полностью), S-3, S-5, S-4-trailing_stop (GAP-1); S-4-atr_stop — только если якорь уровня привязан к цене входа (OD-4) |
| OD-3 | B | Значения параметров всех блоков (stop_fraction, target_fraction, atr_period, *_multiplier, trigger_r, close_fraction, max_bars_in_position) | Прямой запрет ТЗ (NO INVENTED TRADING PARAMETERS) | — | профили не собираются (Stage A требует required-значения) | S-2..S-5 (сборка профилей) |
| OD-3a | B | Для fixed_target: как выражается «None = ЯВНОЕ отключение» в float-параметре [0;1] required | Схема параметров не имеет nullable-канала | (а) отдельный bool-параметр enable; (б) новая версия ParamSpec nullable; (в) убрать отключение | блок не собирается в профиль без решения | S-3 |
| OD-4 | A/D | Конвенция расчёта ATR (метод/период доступности/момент «значение известно»/поведение при недостаточной истории) для atr_stop/trailing_stop | Торговая конвенция + contract (GAP-2/3) | Поле вариантов открыто; каталог фиксирует только типы параметров | S-4 невозможен | S-4 |
| OD-5 | A | Trailing-алгоритм и монотонность уровня | Контракт не определяет алгоритм (прямое требование ТЗ §5.4 фиксировать OWNER_DECISION_REQUIRED) | — | S-4 (trailing) невозможен | S-4 |
| OD-6 | A/G | Определение R (trigger_r в долях R) и входит ли учёт комиссий/издержек в break-even на decision-уровне | R не существует в decision-контуре; комиссии есть только в VP (position-слой); вопрос = новая семантика | (а) R = |вход − initial_stop| (требует OD-2b); (б) BE без учёта комиссий; (в) учёт через VP-данные | S-5 невозможен | S-5 |
| OD-7 | E | Одобрить/определить новую контрактную архитектуру частичного закрытия (PD-5-new, ED-5-new, quantity basis, accounting, reconciliation) | Изменение protected-контрактов; ТЗ §14 прямо запрещает добавлять partial без подтверждения | — | partial_close остаётся BLOCKED навсегда до решения | S-6 |
| OD-8 | H | Ограничения первой исследовательской стратегии: какие из семи блоков войдут в первую (исследовательскую, execution-disabled) конфигурацию | Владельческий scope-вопрос (HE-P11 §14 оставался открытым) | — | первая стратегия остаётся entry-only | вся последовательность после S-2 |
| OD-9 | H | Авторизация включения position-layer исполнения (EXECUTION_DISABLED=True → false) в будущем | BY DESIGN ограничение проекта; отдельная авторизация | — | закрытия позиций останутся неисполняемыми | S-7 |
| OD-10 | F/G | (условно-будущее) Поведение при реконфигурации mid-run / восстановлении stateful-блоков между прогонами | Прецедента stateful production-блока нет; политика рестартов не определена | — | влияет только на S-4 | S-4 |

Обязательные для первого вертикального среза (S-2, time_exit):
OD-2b (ОБЯЗАТЕЛЬНЫЙ — position-context: счётчик баров позиции
недостижим вне VPM, §12.2), OD-2 (форма bool-предиката) и OD-3
(значения параметров time_exit). Без разрешения всех трёх S-2
остаётся BLOCKED (исправлено в v1.1).

---

## 24. Protected Architecture (защита предыдущих этапов)

Метод: SHA-256 каждого из 1012 tracked-файлов baseline
`26d08301` сверён с манифестом после завершения аудита; исключение —
только один добавленный разрешённый файл (этот отчёт). Дополнительно
`git status --porcelain`.

- Ожидаемый результат: 1012/1012 tracked-файлов BYTE-IDENTICAL;
  untracked — ровно 1 файл (этот отчёт);
- Production-код/контракты/каталоги/definitions/profiles/предыдущие
  отчёты: без изменений;
- Новых зависимостей нет; fixture-registry как production не
  использовался; отдельный runtime не создавался; HE-3/HE-4 не менялись;
- Результат фактической проверки — §25 и финальный протокол в ответе
  поставки.

## 25. Regression Results (фактический прогон baseline)

Окружение: Python 3.12.16 (CPython), pytest 9.0.2, Linux
5.10.134-013.15.kangaroo.al8.x86_64 x86_64. Команда (per-package
protocol, scratch-копия вне репозитория):
`PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -p no:cacheprovider -q <package>`.

| Package | Результат HE-P11 §3.3 / HE-P12 §19.9 | HE-P13 (этот аудит) |
| --- | --- | --- |
| historical_engine | 512 passed | **512 passed** in 9.34s |
| Samsung_V4_STAGE_H3 | 150 passed | 150 passed in 1.76s |
| Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED | 159 passed, 1 skipped | 159 passed, 1 skipped |
| decision_engine | 180 passed | 180 passed in 10.65s |
| decision_stream | 62 passed | 62 passed |
| signal_interpretation | 53 passed | 53 passed |
| risk_gate | 93 passed | 93 passed |
| virtual_position | 207 passed | 207 passed |
| virtual_execution | 312 passed | 312 passed |
| audit_ledger | 145 passed | 145 passed |
| execution_audit_glue | 54 passed (3 warnings) | 54 passed (3 warnings) |
| runtime_orchestration | 85 passed | 85 passed |
| durable_persistence | 0 collected («no tests ran») | 0 collected |
| **Итого** | 2012 passed / 1 skipped / 0 failed | **2012 passed / 1 skipped / 0 failed / 0 errors** |

Exit code 0 на всех выполненных пакетах (полный лог:
`testrun_p13_regression.txt`, 13 пакетов, per-package invocation,
пакеты не объединялись). durable_persistence не выполнен содержательно:
в репозитории 0 тестов (причина зафиксирована, не «не прошёл»).
Это регресс БЕЗОПАСНОСТИ baseline (никаких изменений кода аудитом не
вносилось). **Примечание v1.1:** в исправленной ревизии отчёта код
репозитория не изменялся (diff `26d08301 → 99615de` = только этот
файл), поэтому повторный регресс НЕ выполнялся и НЕ заявляется;
результаты выше относятся к ревизии v1.0 на baseline `26d08301`.

## 26. Limitations

1. Аудит source-level: поведение вне тестов/контрактов не
   экстраполировалось; mark-to-market, live-модель Stage E
   (risk_manager.py ATR) не ревизовались (вне исторического контура).
2. `NOT_VERIFIED`-зоны: stateful production-блок паттерн (прецедента
   нет); reconciliation-протокол glue при множественных филлах одного
   решения (гипотетический OD-7-мир); владельческие документы вне
   репозитория (EG-1 Exit Engine ТЗ отсутствует в baseline).
3. Статусы `VERIFIED_BY_TEST` ссылаются на тесты baseline; их
   исполнение в рамках HE-P13 — только регрессия §25 (2012 passed),
   поимённые тесты не перезапускались отдельно от регресса.
4. Интра-барные гипотезы НЕ проверялись вовсе (запрещено выбирать
   порядок) — OD-1.
5. Аудит не покрывает candidate/ и verification/ harness-код
   (гейт-харнесс H7.x) за пределами упоминаний H7.5 границы.
6. Нумерация DC-8/DC-9 в ТЗ §8 отличается от маркировки в коде
   (§15.1) — зафиксировано, но не «исправляется».
7. Отчёт не создаёт и не предлагает торговых значений/параметров;
   все «варианты» owner-решений — структурные, не числовые.

## 27. Final Verdict

**`HE_P13_ACCEPTED`** (ревизия v1.3; подтверждено cross-section
consistency review correction-2 — см. ниже).

Обоснование соответствия критериям ТЗ §20:
1. Все семь блоков исследованы индивидуально (§6-§12) по шести
   осям (Identity/Семантика/Параметры/Runtime/NLA/Missing data).
2. Ключевые утверждения имеют source evidence с точными
   file:line ссылками baseline `26d08301` (статусы не смешаны).
3. Зависимости установлены графом и таблицей (§21).
4. Owner decisions отделены от технических вопросов (§23: 11 решений,
   категоризированы; технические задачи — отдельно).
5. Отчёт внутренне согласован (единые GAP-номера, единая таблица
   готовности, единая последовательность срезов).
6. Repository integrity сохранена: 1012/1012 tracked byte-identical,
   добавлен ровно один разрешённый файл (протокол в поставке).
7. Никаких неподтверждённых архитектурных утверждений: отрицательные
   результаты grep фиксируются как отсутствие; декларации без
   runtime-доказательств помечены DOCUMENTED_ONLY/NOT_VERIFIED;
   порядок одновременных выходов НЕ установлен (критическая
   неопределённость OD-1 зафиксирована, а не закрыта предположением).

**Cross-section consistency review (v1.3, correction-3).** Проверено
соответствие: §1 ↔ §4.1 (pipeline существует; executors отсутствуют;
отсутствие executors — необходимое, но недостаточное условие) ↔ §5.3
(каждая строка) ↔ §5.4 (GAP-1: initial_stop, fixed_target,
break_even, time_exit, partial_close, trailing_stop; GAP-2:
atr_stop, trailing_stop; GAP-3: atr_stop, trailing_stop, time_exit;
GAP-4: partial_close; GAP-5: price-based + условный partial_close,
не time_exit; GAP-6: все 7; GAP-7: BY DESIGN; GAP-8: break_even) ↔
§6-§12 (индивидуальные разделы отражают те же наборы) ↔ §21.1/§21.2
(граф и срезы) ↔ §22 ↔ §23 ↔ настоящий раздел. Противоречий не
обнаружено; самодостаточность executors исключена формулировкой §4.1-Б.
Ограничение: вердикт выставлен исполнителем коррекции по результатам
документального согласования; независимая проверка владельцем
остаётся финальной инстанцией.

Главный результат для следующего этапа: реализация Exit Family
начинается с контрактной ратификации (S-1: OD-1/OD-2/OD-2b/OD-4);
первый срез S-2 (time_exit) — BLOCKED до разрешения OD-2b/OD-2/OD-3
(§21.2, §22), как и всякий другой срез до разрешения его собственных
зависимостей; точная карта существующих точек интеграции — §16.2,
полный список отсутствующих звеньев — §16.3; без архитектурных
догадок. Никакой реальной торговой готовности эта работа не создаёт:
исполнение остаётся выключенным (GAP-7, BY DESIGN), параметры и
семантики не определены.