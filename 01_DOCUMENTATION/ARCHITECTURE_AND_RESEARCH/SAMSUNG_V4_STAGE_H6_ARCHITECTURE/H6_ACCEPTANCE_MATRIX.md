# SAMSUNG V4 — STAGE H.6.0 / H.6.0.1
# H6_ACCEPTANCE_MATRIX — МАТРИЦА ПРИЁМКИ БУДУЩЕЙ РЕАЛИЗАЦИИ H.6

**Дата:** 2026-12-01 (редакция H.6.0.1).
**Статус:** ПЛАН. **Ни один тест не заявляется выполненным** — на
этапе H.6.0/H.6.0.1 код не создаётся (задание §9/§12). Все строки
будут реализованы в H.6.1 и должны быть зелеными на Python 3.11.6 и
3.12.16.

**Исправления H.6.0.1:** итоговая сумма пересчитана по УНИКАЛЬНЫМ ID
(в редакции H.6.0 указывалось «124» при фактических 132 строках);
добавлены тесты на решения Q-1…Q-7 и на изоляцию двух CROSSES-условий
с одинаковыми instance_id/output_name/operator, но разными
condition_id/operand_param (E-12…E-14); строки, противоречившие
зафиксированным решениям, приведены в соответствие (D-08, F-02, F-06,
H-02). Пересчёт и проверка непрерывности/уникальности ID выполнены
скриптом (результат — в `H6_0_1_CHANGE_REPORT.md`, §5).

**Колонки:** ID · Вход · Ожидаемый результат · Ожидаемое состояние ·
Причина проверки · Контракт.
Ожидаемые результаты соответствуют семантике
`H6_DECISION_SEMANTICS_MATRIX.md` (норматив после приёмки пакета).

**Fixture-политика (наследуется от H.5, [ПРИНЯТО]):** E2E/интеграционные
тесты — ТОЛЬКО каталог H.3 `runtime_test_fixture_catalog_v1.json`
(test_const_output / test_linear_counter / test_last_price_delta) с
`BlockRegistry(allow_fixtures=True)`; никакой торговой логики;
`NOT_A_PROFITABLE_STRATEGY`. Внутри тестов H.6 условия могут
привязываться к техническим выходам fixture-блоков через
DecisionOutputBinding (G-1) — это тест инфраструктуры решений, не
стратегии. Унитарные тесты вычислителей — чистые входы без Runtime.
**Политика exit-веток (Q-3, [ЗАФИКСИРОВАНО]):** fixture-блоки каталога
не имеют bool-выходов [ФАКТ: value/count/linear_value/delta — числа],
поэтому ветка СРАБАТЫВАНИЯ exit-правила (bool-true) доказывается
унитарными тестами на чистых входах (F-01…F-07, F-13), а сквозной
путь через H.3 на существующих fixture-блоках доказывает ветку
«выход не bool-сигнал» (F-14); каталог и схема не изменяются.

**Сокращения:** R = DecisionResult; J = запись DecisionJournal;
DS = DecisionState; cfg = DecisionConfig.

---

## Группа A — ConditionEvaluator: операторы (чистая функция)

| ID | Вход | Ожидаемый результат | Ожидаемое состояние | Причина | Контракт |
|---|---|---|---|---|---|
| A-01 | IS_TRUE, v=True | TRUE | — | базовый случай bool | P-4; `ConditionOperator` [ФАКТ] |
| A-02 | IS_TRUE, v=False | FALSE | — | инверсия базового случая | P-4 |
| A-03 | IS_TRUE, v=None | INDETERMINATE(VALUE_MISSING) | — | отсутствующий результат не трактуется как bool | P-4; fail-closed §6.10 |
| A-04 | IS_TRUE, v=1.0 (число) | INDETERMINATE(TYPE_MISMATCH) | — | bool-оператор не принимает числа | P-4 |
| A-05 | IS_FALSE, v=False | TRUE | — | симметрия IS_TRUE | P-4 |
| A-06 | IS_TRUE, operand_param задан | конфигурация отклонена (DecisionConfigError до исполнения) | — | оператор не принимает operand [ФАКТ-схема] | `model.py:577-583` |
| A-07 | EQ, v=3.5, o=3.5 | TRUE | — | точное равенство float | P-4 |
| A-08 | EQ, v=3.5, o=3.6 | FALSE | — | неравенство | P-4 |
| A-09 | EQ, v="TREND", o="TREND" | TRUE | — | строковое равенство | P-4 |
| A-10 | EQ, v="TREND", o="RANGE" | FALSE | — | строковое неравенство | P-4 |
| A-11 | EQ, v=3, o=3.0 | TRUE | — | int нормализуется к float | P-5 |
| A-12 | EQ, v=True, o=1.0 | INDETERMINATE(TYPE_MISMATCH) | — | bool не приравнивается к числу | P-5; прецедент H.3 `events.py:119` |
| A-13 | NE, v=1.0, o=2.0 | TRUE | — | базовый NE | P-4 |
| A-14 | GT, v=5.0, o=5.0 | FALSE | — | строгое неравенство | P-4 |
| A-15 | GE, v=5.0, o=5.0 | TRUE | — | нестрогое неравенство | P-4 |
| A-16 | LT, v=-1.0, o=0.0 | TRUE | — | отрицательные значения допустимы | P-4 |
| A-17 | LE, v=0.0, o=0.0 | TRUE | — | граница | P-4 |
| A-18 | GT, v=None | INDETERMINATE(VALUE_MISSING) | — | отсутствующий результат | P-4; доказательство: delta=None fixture [ФАКТ `technical.py:127-131`] |
| A-19 | GT, v="TREND", o=1.0 | INDETERMINATE(TYPE_MISMATCH) | — | строка не сравнивается с числом | P-4 |
| A-20 | GT, v=float("nan") | INDETERMINATE(NON_FINITE) | — | NaN не становится TRUE ни в одном условии (через принятый конвейер невозможен [ФАКТ], защита глубины) | P-4; `canonical.py:46-50` |
| A-21 | GT, v=float("inf") | INDETERMINATE(NON_FINITE) | — | Infinity отклоняется | P-4 |
| A-22 | GT, operand отсутствует в normalized_params | INDETERMINATE(OPERAND_MISSING) | — | опциональный параметр без значения не подменяется | P-4; fail-closed |
| A-23 | EQ, v="a", o="b" (строки) для оператора GT | INDETERMINATE(TYPE_MISMATCH) | — | GT только числа | P-4 |
| A-24 | Число в научной записи 1e-7 vs 1e-7 | TRUE (EQ) | — | float-нормализация детерминирована | P-5 |
| A-25 | Порядок словарей входа перемешан | результат идентичен A-07 | — | независимость от порядка коллекций | §8; K-группа свойств |

## Группа B — mandatory (AND)

| ID | Вход | Ожидаемый результат | Ожидаемое состояние | Причина | Контракт |
|---|---|---|---|---|---|
| B-01 | 2 mandatory-условия, оба TRUE | entry_part.status=PASSED (при пройденных остальных гейтах) | trace: оба узла TRUE | конъюнкция [ПРИНЯТО схема: «все истинны»] | P-7; `STRATEGY_DEFINITION_SCHEMA.md:80` |
| B-02 | 2 mandatory, один FALSE, один TRUE | ENTRY_REJECTED, reason MANDATORY_NOT_TRUE (condition_id ложного) | entry evaluation завершена | один FALSE блокирует | P-7 |
| B-03 | 2 mandatory: TRUE + INDETERMINATE | NO_DECISION, entry_part.status=INDETERMINATE, reason ENTRY_INDETERMINATE | состояние не изменено (кроме trace/journal) | INDETERMINATE не даёт ни кандидата, ни REJECTED | P-7, P-3 |
| B-04 | Группа AND(2 FALSE внутри) в mandatory | ENTRY_REJECTED | — | группа вычисляется трёхзначной логикой | P-3, P-7 |
| B-05 | Группа OR(TRUE, FALSE) в mandatory | узел группы TRUE | — | OR: TRUE доминирует | P-3 |
| B-06 | Группа AND(TRUE, INDETERMINATE) | узел INDETERMINATE | — | Клини: INDETERMINATE доминирует при отсутствии FALSE | P-3 |
| B-07 | Вложенность глубины 4 (максимум схемы) | вычисление корректно | — | схема допускает глубину 4 [ФАКТ] | `MAX_LOGIC_DEPTH` `model.py:88` |
| B-08 | mandatory отсутствует в entry_logic (есть только scoring) | mandatory-гейт пропущен (NOT_EVALUATED) | — | поле опционально [ФАКТ] | P-7 |
| B-09 | Short-circuit AND: первый FALSE, второй (не вычислен) | ENTRY_REJECTED; второй узел помечен NOT_EVALUATED | trace полон | fail-fast с фиксацией | P-6 |

## Группа C — veto (OR)

| ID | Вход | Ожидаемый результат | Ожидаемое состояние | Причина | Контракт |
|---|---|---|---|---|---|
| C-01 | 1 veto-условие TRUE | ENTRY_REJECTED, reason VETO_TRUE | — | «любой истинный запрещает» [ПРИНЯТО] | P-8; `SCHEMA.md:83` |
| C-02 | 2 veto: оба FALSE | veto пройден (нет блокировки) | — | OR из FALSE = FALSE | P-8 |
| C-03 | 2 veto: TRUE + FALSE | ENTRY_REJECTED; в причинах ОБА: сработавший TRUE + список всех TRUE | — | полная диагностика | P-8 |
| C-04 | veto TRUE + mandatory FALSE | ENTRY_REJECTED (причина MANDATORY_NOT_TRUE; veto зафиксирован в trace) | — | порядок гейтов mandatory→veto (fail-fast), итог тот же | P-10 |
| C-05 | veto: TRUE + INDETERMINATE | ENTRY_REJECTED | — | OR: TRUE доминирует над INDETERMINATE | P-3, P-8 |
| C-06 | veto: FALSE + INDETERMINATE (нет TRUE) | NO_DECISION, ENTRY_INDETERMINATE | — | [ЗАФИКСИРОВАНО Q-2]: INDETERMINATE — воздержание: не блокирует и не разрешает | P-8 |
| C-07 | veto отсутствует в entry_logic | гейт пропущен | — | поле опционально [ФАКТ] | P-8 |
| C-08 | veto-узел — группа OR с INDETERMINATE внутри и FALSE снаружи | INDETERMINATE | — | рекурсивная трёхзначная логика | P-3 |
| C-09 | veto: FALSE + INDETERMINATE — проверка диагностики | NO_DECISION; trace содержит veto-узел с исходом INDETERMINATE и его причиной (VALUE_MISSING/TYPE_MISMATCH) | — | [ЗАФИКСИРОВАНО Q-2]: диагностическая информация о неопределённом veto сохраняется в результате | P-8, P-26 |

## Группа D — scoring_groups

| ID | Вход | Ожидаемый результат | Ожидаемое состояние | Причина | Контракт |
|---|---|---|---|---|---|
| D-01 | 1 группа, weight=2.0, все условия TRUE, порог=1.5 | ENTRY_CANDIDATE, score=2.0, threshold=1.5, reason ENTRY_GATES_PASSED | trace: группа fired | Σ weight×fire | P-9; Q-6 |
| D-02 | 1 группа TRUE, weight=2.0, порог=2.5 | ENTRY_REJECTED, SCORE_BELOW_THRESHOLD | score=2.0 | порог не достигнут | P-9 |
| D-03 | порог равен score (2.0 vs 2.0) | ENTRY_CANDIDATE | — | «достижение порога» проходит (>=) | P-9 |
| D-04 | 2 группы: одна TRUE (w=1), одна FALSE (w=3), порог 0.5 | ENTRY_CANDIDATE, score=1.0 | — | только сработавшие вносят вес | P-9 |
| D-05 | Группа с INDETERMINATE-условием (нет FALSE) | NO_DECISION, ENTRY_INDETERMINATE | score не вычислен | воздержание вместо догадки | P-9.1 |
| D-06 | weight=0 группа TRUE | score не изменяется; группа зафиксирована в trace | — | нулевой вес легален [ПРИНЯТО min>=0], вычисляется | P-9.2 |
| D-07 | Отрицательный weight в профиле | невозможно: H.2 отклоняет такой definition при validate_profile | — | защита уже в принятом контракте | `validate.py:147-168` [ФАКТ] |
| D-08 | Параметр порога (имя из cfg) отсутствует в normalized_params | DecisionConfigError ПРИ КОНСТРУИРОВАНИИ; решения не существует | конфигурация не принята | [ЗАФИКСИРОВАНО Q-1]: параметр обязан существовать; никакого порога по умолчанию | P-9.3; G-2 |
| D-09 | Порог объявлен как int-значение в профиле | работает (int→float) | — | float-домен принимает int | P-5 |
| D-10 | scoring_groups отсутствует; mandatory+veto пройдены | ENTRY_CANDIDATE без score | score=None | секция опциональна | P-10 |
| D-11 | 8 групп (максимум) | все вычислены в порядке определения | — | граница схемы | `MAX_SCORING_GROUPS` [ФАКТ] |
| D-12 | Порядок групп в definition изменён (владелец) — иные веса | score другой, детерминированно соответствующий новому порядку | — | сумма по порядку определения | P-9.2 |
| D-13 | Имя порога в cfg — произвольное имя владельца (не `entry_score_threshold`), параметр объявлен и задан | конфигурация принята; порог берётся из normalized_params по имени из cfg | — | [ЗАФИКСИРОВАНО Q-1]: жёсткое глобальное имя не вводится | P-9.3 |
| D-14 | Значение порога — строка ("0.5") в normalized_params | DecisionConfigError ПРИ КОНСТРУИРОВАНИИ | — | [ЗАФИКСИРОВАНО Q-1]: значение обязано быть числовым | P-9.3 |
| D-15 | Значение порога — не-конечное (NaN/Inf) | DecisionConfigError ПРИ КОНСТРУИРОВАНИИ (защита глубины; через принятый конвейер невозможно [ФАКТ `canonical.py:46-50`]) | — | [ЗАФИКСИРОВАНО Q-1]: значение обязано быть конечным | P-9.3 |

## Группа E — CROSSES_ABOVE / CROSSES_BELOW и DecisionState

| ID | Вход | Ожидаемый результат | Ожидаемое состояние | Причина | Контракт |
|---|---|---|---|---|---|
| E-01 | CROSSES_ABOVE, prev нет (первое событие), v=11, o=10 | FALSE, reason CONDITION_PRIOR_STATE_MISSING в trace | DS создал запись prev(v)=11 | пересечение требует две точки | P-14 |
| E-02 | CROSSES_ABOVE, prev(v)=9, prev-обработано, v=11, o=10 | TRUE | DS prev обновлён | 9<=10 и 11>10 | P-13, P-14 |
| E-03 | CROSSES_ABOVE, prev(v)=12, v=11, o=10 | FALSE | DS prev=11 | выше порога, но без пересечения снизу | P-14 |
| E-04 | CROSSES_BELOW, prev(v)=11, v=9, o=10 | TRUE | — | зеркальный случай | P-14 |
| E-05 | CROSSES_ABOVE, prev(v)=9, v=None | INDETERMINATE(VALUE_MISSING) | prev СОХРАНЁН (=9) | текущее отсутствие данных не стирает историю | P-13.7 |
| E-06 | Ещё один CROSSES-тест: prev(v)=11, v=10.5, o=10 | FALSE | — | v>o ложно | P-14 |
| E-07 | RESET (kind="reset") после E-02 | DS экземпляра очищен; следующее CROSSES_* даёт FALSE+PRIOR_STATE_MISSING | новая эпоха | сброс истории по RESET | P-13.4 |
| E-08 | События старого stream_epoch после RESET не дошли (H.3 отклонил) | DS не изменился | — | epoch-защита; H.3 не принимает старый поток [ФАКТ] | `instance.py:423-431` |
| E-09 | Два экземпляра (разные runtime_instance_id), одинаковые события | решения независимы; DS не пересекаются | 2 ветки DS | изоляция по instance | P-13.2-3 |
| E-10 | Одинаковая последовательность событий — повторный прогон | побитово одинаковые решения (decision_sha256 совпадает) | DS идентичен; множество condition_key совпало | воспроизводимость | P-13.6 |
| E-11 | CROSSES при value-выходе строкового типа | INDETERMINATE(TYPE_MISMATCH) | — | только числа | P-4 |
| E-12 | Два условия: одинаковые instance_id+output_name+operator (CROSSES_ABOVE), РАЗНЫЕ condition_id и operand_param (пороги 10 и 20); чередующиеся события | каждое условие вычисляет пересечение против СВОЕГО порога и СВОЕЙ prev-истории; результаты соответствуют независимым вычислениям; смешивания нет | DS содержит 2 отдельные записи (по одной на condition_key) | [H.6.0.1 P-13.0]: ключ (condition_id, instance_id, output_name, operator, operand_param) — один выход+один оператор не дают права на общую историю | P-13.0, P-13.5 |
| E-13 | Два условия с одинаковыми (instance_id, output_name, operator, operand_param), но РАЗНЫМИ condition_id; чередование событий | оба условия дают одинаковые результаты (входы идентичны); обновление одного НЕ меняет состояние другого | 2 отдельные записи DS | [H.6.0.1 P-13.8]: разные condition_id — разные истории, никакой перекрёстной записи | P-13.0, P-13.8 |
| E-14 | Записи DS старого stream_epoch после RESET | недостижимы по внешнему ключу (epoch — компонент ключа); новое условие начинается с чистой истории | старые ключи не читаются | [H.6.0.1 P-13.0/13.4]: двойная изоляция epoch | P-13.0, P-13.4 |

## Группа F — exit rules

| ID | Вход | Ожидаемый результат | Ожидаемое состояние | Причина | Контракт |
|---|---|---|---|---|---|
| F-01 | 1 правило, привязанный выход true (унитарный, чистый вход) | EXIT_CANDIDATE, fired=[rule], primary=rule, reason EXIT_RULE_FIRED | — | предикат bool=true | P-15 |
| F-02 | 1 правило, выход false | EXIT_REJECTED, reason EXIT_NO_RULE_FIRED | — | [ЗАФИКСИРОВАНО Q-7]: exit-логика вычислена полностью, ни одно правило не сработало | P-16; Q-7 |
| F-03 | выход None | правило не сработало, reason EXIT_VALUE_MISSING | — | отсутствующий результат не сигнал | P-16.4 |
| F-04 | выход "yes" (строка) | EXIT_TYPE_MISMATCH, не сработало | — | строгое правило типов | P-15/P-16 |
| F-05 | 2 правила: priority 10 и 20, оба true | primary = priority 10; оба в fired | — | [ЗАФИКСИРОВАНО Q-4]: меньшее значение priority = выше | P-16 |
| F-06 | 2 правила с ОДИНАКОВЫМ priority, оба true | primary = правило с ЛЕКСИКОГРАФИЧЕСКИ МЕНЬШИМ rule_id | — | [ЗАФИКСИРОВАНО Q-4]: ничья — стабильный лексикографический порядок rule_id | P-16.3 |
| F-07 | 3 правила: только средний по порядку true | primary = средний; остальные не сработали | — | произвольного выбора нет | P-16 |
| F-08 | Правило без привязки выхода у блока с 2+ outputs | DecisionConfigError при конструировании | — | G-1: привязка обязательна | P-1/P-2 |
| F-09 | exit_logic отсутствует | exit_part=NOT_EVALUATED; решение по entry | — | секция опциональна | P-16 |
| F-10 | EXIT_CANDIDATE одновременно с ENTRY_CANDIDATE | один R: decision=EXIT_CANDIDATE (первичный), entry_part=PASSED | — | приоритет первичного поля | P-27 |
| F-11 | exit на SESSION_STARTED | решения нет (NO_DECISION/SESSION_BOUNDARY) | — | каденция [ЗАФИКСИРОВАНО Q-5] | P-18 |
| F-12 | Все exit-правила INDETERMINATE (например, все выходы None), ни одного TRUE | NO_DECISION, EXIT_INDETERMINATE | — | [ЗАФИКСИРОВАНО Q-7]: нельзя выдавать EXIT_REJECTED, как будто все условия достоверно оценены | P-16.4; Q-7 |
| F-13 | 2 правила с одинаковым priority, оба true, порядок в exit_logic.rules противоположен лексикографическому (rules=[rule_b, rule_a]) | primary = rule_a (лексикографически меньший), НЕ первый в списке определения | — | [ЗАФИКСИРОВАНО Q-4]: ничья решается rule_id, а не позицией определения | P-16.3 |
| F-14 | E2E: exit-правило привязано к выходу существующего fixture-блока (test_const_output.value — float), сквозной прогон через H.3/H.5 | правило не срабатывает (float не bool-сигнал: EXIT_TYPE_MISMATCH); ни одного TRUE; exit INDETERMINATE → NO_DECISION, EXIT_INDETERMINATE | каталог H.3 не изменён | [ЗАФИКСИРОВАНО Q-3]: acceptance на существующих fixture-блоках; ветка срабатывания доказана унитарно (F-01) | P-15; Q-3 |

## Группа G — параметризация и профили

| ID | Вход | Ожидаемый результат | Ожидаемое состояние | Причина | Контракт |
|---|---|---|---|---|---|
| G-01 | operand = определение-уровень (`entry_histogram_min`) | значение берётся из normalized_params | — | основной путь | P-4; `validate.py:117-136` [ФАКТ] |
| G-02 | operand = `<instance_id>.<param>` того же экземпляра | значение берётся из union-имени | — | допустимый путь [ПРИНЯТО] | P-4 |
| G-03 | operand = чужой экземпляр | отклоняется РАНЕЕ: validate_profile/definition не проходит | — | межэкземплярные ссылки запрещены H.2 [ФАКТ] | `validate.py:124-133` |
| G-04 | Два профиля одного definition (разные пороги/веса) | разные решения, config_hash различен, decision_config_sha256 различен | — | параметризация через профили | G-10 |
| G-05 | profile_hash/config_hash H.6 ≠ instance.config_hash | DecisionConfigError при конструировании | — | защита «чужого профиля» | P-17 |
| G-06 | validate_profile отклоняет профиль | DecisionConfigError с причиной | — | второй механизм валидации не создаётся | P-17 |
| G-07 | weight_param ссылается на параметр экземпляра | отклоняется при валидации definition (до H.6) | — | вес — только definition-уровень [ПРИНЯТО] | `validate.py:147-152` |
| G-08 | required-параметр отсутствует в профиле | отклоняется validate_profile | — | fail-closed принятого контракта | `validate.py:96-104` [ФАКТ] |
| G-09 | Одинаковые definition+profile, в cfg разные имена порога (scoring_threshold_param) | decision_config_sha256 различен | — | [ЗАФИКСИРОВАНО Q-1]: имя порога входит в decision_config_sha256 | P-1.3 |

## Группа H — события и момент решения

| ID | Вход | Ожидаемый результат | Ожидаемое состояние | Причина | Контракт |
|---|---|---|---|---|---|
| H-01 | BAR_CLOSED (каденция BAR_ONLY) | решение формируется | journal +1 | основной шаг исполнения [ФАКТ] | P-18 |
| H-02 | MARKET_DATA_UPDATE при BAR_ONLY | решения нет; journal: диагностическая запись с причиной CADENCE_NOT_SELECTED | — | [ЗАФИКСИРОВАНО Q-5]: MARKET_DATA_UPDATE не формирует решение в BAR_ONLY | P-18 |
| H-03 | MARKET_DATA_UPDATE при BAR_AND_TICKS | решение формируется | — | опциональный режим [ЗАФИКСИРОВАНО Q-5] | P-18 |
| H-04 | SESSION_STARTED | NO_DECISION (SESSION_BOUNDARY) | — | [ЗАФИКСИРОВАНО Q-5]: сессии не формируют торговых решений | P-18 |
| H-05 | SESSION_ENDED | NO_DECISION (SESSION_BOUNDARY) | — | симметрично [ЗАФИКСИРОВАНО Q-5] | P-18 |
| H-06 | RESET_REQUESTED | решения нет; DS очищен; journal: reset-запись | stream_epoch в journal = новый | [ЗАФИКСИРОВАНО Q-5]: RESET не формирует торговых решений; сброс через H.3 [ФАКТ] | P-13.4, P-18 |
| H-07 | Повторная доставка event_id тому же экземпляру (напрямую в decide) | DecisionStateError; решения нет | экземпляр приостановлен до пересброса | дедуп P-19 | P-19 |
| H-08 | Дубликат event_id через H.5 (H.3 отклонил) | исход H3_REJECTED; решения нет; journal: delivery-failure | — | тройная защита уровень 1 | P-19, P-22 |
| H-09 | decision содержит event_id+sequence+stream_epoch+state_version_after | совпадают с DispatchOutcome | — | привязка решения | P-20; state_version не пересчитывается [ФАКТ R-6] |
| H-10 | Смена каденции внутри execution_run | невозможно: cfg фиксирован, режим в decision_config_sha256 | — | [ЗАФИКСИРОВАНО Q-5]: режим фиксируется на весь execution_run | P-18, G-10 |
| H-11 | Конфигурация без явного cadence_mode | режим BAR_ONLY по умолчанию | — | [ЗАФИКСИРОВАНО Q-5]: BAR_ONLY — режим по умолчанию | P-18 |
| H-12 | SESSION_STARTED/SESSION_ENDED/RESET_REQUESTED при BAR_AND_TICKS | решения нет во всех трёх случаях | — | [ЗАФИКСИРОВАНО Q-5]: сессии/RESET не формируют решений в ЛЮБОМ режиме | P-18 |

## Группа I — интеграция с H.5 (без изменения H.5)

| ID | Вход | Ожидаемый результат | Ожидаемое состояние | Причина | Контракт |
|---|---|---|---|---|---|
| I-01 | EventLoopResult + батч; выравнивание adapter.align | пары 1:1 в порядке merge | — | outcomes в порядке deterministic_stream_merge [ФАКТ] | P-21 |
| I-02 | accepted outcome kind="event" | block_outputs получены из execution_trace() (совпадение event_id+epoch+state_version) | курсор продвинут | trace readback по публичному API | P-21; `instance.py:756-788` |
| I-03 | kind="reset" outcome | ResetSignal; DS очищен | — | RESET orchestration H.5 [ФАКТ] | P-13.4 |
| I-04 | outcome NO_INSTANCE_FOR_KEY | решения нет; journal: delivery-failure c reason_code | — | словарь причин H.5 [ФАКТ] | P-22 |
| I-05 | outcome NO_ACTIVE_TARGET | аналогично I-04 | — | фактические статусы в error [ФАКТ R-4] | P-22 |
| I-06 | outcome AMBIGUOUS_TARGET | решения нет; НИ ОДИН кандидат не изменён | — | T-2: событие не передано [ФАКТ] | P-22; `event_loop.py:255-267` |
| I-07 | outcome H3_REJECTED | решения нет; journal: delivery-failure | состояние H.3 не изменилось [ФАКТ] | транзакционность H.3 | P-22 |
| I-08 | Проверка, что H.5-файлы не изменены после интеграционного теста | SHA-256 равны исходным | — | READ ONLY H.5 | §11 базового задания |
| I-09 | Адаптер НЕ обращается к `_trace`/`_state`/`_validated` | AST-тест: отсутствие приватных обращений | — | только публичный API | R-8; задание §6.9 |
| I-10 | exactly-one-outcome не нарушен присутствием H.6 | processed_count == len(outcomes) == len(pairs) | — | H.6 — потребитель | P-21 |

## Группа J — ошибки и fail-closed

| ID | Вход | Ожидаемый результат | Ожидаемое состояние | Причина | Контракт |
|---|---|---|---|---|---|
| J-01 | В decide передан не DecisionInput | DecisionInputError | — | типовой контроль | P-23 |
| J-02 | Привязка выхода к необъявленному output | DecisionConfigError при конструировании | — | fail-closed конфигурации | P-1 |
| J-03 | Внутреннее исключение вычислителя | DECISION_ERROR (R), решение без ENTRY_*/EXIT_* | обработка продолжается | изоляция одного решения | P-24 |
| J-04 | DECISION_ERROR не содержит entry PASSED | инвариант результата | — | ошибка ≠ разрешение на вход | P-25 |
| J-05 | INDETERMINATE во всех mandatory | NO_DECISION (не ENTRY_CANDIDATE) | — | fail-closed | P-7 |
| J-06 | Экспорт результатов после 2 решений | первый R неизменен (deep-freeze) | — | иммутабельность | P-26 |
| J-07 | Journal: попытка изменить запись | TypeError (mappingproxy/FrozenList) | — | прецедент H.3 trace [ФАКТ] | P-26 |
| J-08 | Расстройка курсора trace (запись не найдена) | DecisionStateError | экземпляр приостановлен | fail-closed к рассинхронизации | P-21 |
| J-09 | AST: в decision_engine/ нет импортов socket/requests/asyncio/threading/random; нет datetime.now; нет open(...) | тест зелёный | — | только stdlib-вычисления, прецедент группы J H.5 [ПРИНЯТО] | §8 |
| J-10 | AST: нет вызовов .initialize(/.start(/.reset(/.pause(/.resume(/.complete(/.fail( | тест зелёный | — | lifecycle не из H.6 | R-9 |
| J-11 | Неизвестный reason_code при сборке R | отклоняется при создании | — | закрытый словарь причин | P-29; Q-6 |
| J-12 | DECISION_ERROR и NO_DECISION различимы в журнале | разные kind + причины | — | явное различение | P-25 |
| J-13 | Сборка R с reason_code вне ЗАКРЫТОГО НАБОРА категории (например, ENTRY_CANDIDATE с VETO_TRUE) | отклоняется при создании (fail-closed) | — | [ЗАФИКСИРОВАНО Q-6]: закрытые наборы reason_code по категориям | P-29; Q-6 |

## Группа K — детерминизм и изоляция

| ID | Вход | Ожидаемый результат | Ожидаемое состояние | Причина | Контракт |
|---|---|---|---|---|---|
| K-01 | Одинаковый вход+state, 2 запуска decide | decision_sha256 совпадает | — | чистота вычисления | §8 |
| K-02 | Перемешанный порядок ключей block_outputs (jsonable-равный) | решение идентично | — | независимость от порядка словарей | §8 |
| K-03 | Перемешанный порядок подачи батча (до merge) | решения по экземплярам идентичны; порядок outcomes совпадает с merge | — | T-1 merge детерминирован [ФАКТ] | P-21 |
| K-04 | Два execution_run_id, одинаковые события | решения независимы | — | изоляция прогонов | P-13.3 |
| K-05 | Два инструмента (sber/gazp fixture), одинаковый run | нет утечек DS | — | изоляция инструментов | P-13.3 |
| K-06 | RESET одного экземпляра не влияет на другой | решения другого без изменений | — | RESET изолирован [ФАКТ P-5/P-6 H.5] | E-07 |
| K-07 | 1000-событийный прогон + полный повтор | journal digest совпадает побитово | — | воспроизводимость массовая | P-26 |
| K-08 | Словарь определений с другим порядком групп | score соответствует новому порядку детерминированно | — | порядок определения — источник детерминизма | P-9.2 |

## Группа L — сквозной сценарий H.2 → H.3 → H.5 → H.6

| ID | Вход | Ожидаемый результат | Ожидаемое состояние | Причина | Контракт |
|---|---|---|---|---|---|
| L-01 | Полная цепочка на fixture-каталоге H.3: definition (fixture-блоки) + 2 профиля → assembler → activate → InMemoryBarSource → loop → engine | решения формируются на каждом BAR_CLOSED; журнал полон; PASSPORT/RunSpec не изменены | — | сквозная интеграция | P-21; fixture policy [ПРИНЯТО] |
| L-02 | В цепочке RESET_REQUESTED | H.3 RESET; DS очищен; после reinitialize+activate решения продолжаются с чистой историей | — | полный цикл RESET | P-13.4; H.5 §7 |
| L-03 | Два экземпляра (2 стратегии fixture) на одном run+инструменте → AMBIGUOUS_TARGET | решений нет; кандидаты не тронуты; delivery-failure в журнале | — | T-2 сквозно | I-06 |
| L-04 | Сквозной прогон дважды с одинаковыми событиями | побитово одинаковые журналы решений | — | воспроизводимость E2E | K-07 |
| L-05 | После цепочки: SHA-256 всех файлов H.2/H.3/H.5 равны исходным | 0 изменений | — | READ ONLY база | §11/§12 |
| L-06 | Регрессия: H.2=159+1sk, H.3=150, H.5=85 (обе версии Python) | совпадает с эталоном | — | защита принятых этапов | §8 поставки H.6.1 |
| L-07 | В цепочке отсутствует активный экземпляр (не активирован) | NO_ACTIVE_TARGET; решений нет | — | гейт ACTIVE H.5 [ФАКТ] | I-05 |
| L-08 | Паспорт verify_passport в цепочке | обязателен (прецедент assembler) | — | принятый порядок сборки | `assembler.py:307-324` [ФАКТ] |

---

## Сводка

| Группа | Тестов | Покрытие |
|---|---|---|
| A | 25 | все 10 операторов × типы/missing/NaN/детерминизм |
| B | 9 | mandatory AND, группы, INDETERMINATE |
| C | 9 | veto OR, полная диагностика, политика INDETERMINATE (Q-2, C-09) |
| D | 15 | scoring: веса, порог и валидация порога при конструировании (Q-1: D-08, D-13…D-15), воздержание, границы схемы |
| E | 14 | CROSSES_*, DecisionState, изоляция condition_key (Q-1/P-13.0: E-12…E-14), RESET, повторный прогон |
| F | 14 | exit: предикат, priority и ничья rule_id (Q-4: F-06, F-13), EXIT_REJECTED/NO_DECISION (Q-7: F-02, F-12), Q-3 путь (F-14) |
| G | 9 | параметр-разрешение, профили, кросс-проверка хешей, порог в decision_config_sha256 (Q-1: G-09) |
| H | 12 | каденция BAR_ONLY/BAR_AND_TICKS (Q-5: H-02, H-11, H-12), SESSION/RESET, дедуп, привязка state_version |
| I | 10 | интеграция H.5 без изменений, trace readback, T-2 |
| J | 13 | ошибки, fail-closed, AST-запреты, иммутабельность, закрытые наборы причин (Q-6: J-13) |
| K | 8 | детерминизм, изоляция, воспроизводимость |
| L | 8 | сквозной сценарий, RESET, регрессии, SHA-инвариантность |
| **Итого** | **146** | полная acceptance-матрица H.6.1 |

Число 146 получено пересчётом УНИКАЛЬНЫХ ID построчно (скрипт,
результат в `H6_0_1_CHANGE_REPORT.md` §5); в редакции H.6.0 итог
«124» был арифметической ошибкой при верных построчных числах групп.
Дубликатов ID нет; непрерывность нумерации внутри каждой группы
проверена. Все решения Q-1…Q-7 покрыты acceptance-сценариями: Q-1 →
D-08/D-13/D-14/D-15/G-09; Q-2 → C-06/C-09; Q-3 → F-14; Q-4 → F-05/
F-06/F-13; Q-5 → H-02/H-03/H-04/H-05/H-06/H-10/H-11/H-12; Q-6 →
D-01/J-11/J-13 (+ инварианты J-03/J-04/J-05); Q-7 → F-02/F-12 (+ H-04/
H-05/H-06). Изоляция CROSSES-условий с одинаковыми
instance_id/output_name/operator, но разными condition_id и
operand_param — E-12; разные condition_id при одинаковых остальных
компонентах — E-13.

Каждая строка матрицы при реализации H.6.1 превращается в тест с
указанным ID в имени (прецедент групп A–K H.5) и маркируется
`infrastructure` (NOT_A_PROFITABLE_STRATEGY). Несоответствие
любой строки — blocker приёмки H.6.1.
