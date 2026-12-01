# SAMSUNG V4 — STAGE H.6.1 / H.6.1.1 / H.6.1.2 / H.6.1.3
# CHANGE_REPORT_H6 — ОТЧЁТ ОБ ИЗМЕНЕНИЯХ (DECISION ENGINE IMPLEMENTATION
# И КРИТИЧЕСКИЕ КОРРЕКЦИИ)

**Дата:** 2026-12-01 (дополнения: §10 — H.6.1.2, публикация коммита
2026-12-01; §11 — H.6.1.3, 2026-12-02).
**Тип задачи:** реализация вычислительного слоя Decision Engine
(новый код + тесты; существующие файлы не изменялись) и критические
коррекции H.6.1.1 (§8 настоящего отчёта).
**Исходный HEAD:** `aa76576adb1c8e77fb1617cfdfc9c45ec9d48142`
(ветка `main`, репозиторий `cristal-hub/Samsung-V4-CORE`).
**Исходный HEAD коррекции H.6.1.1:**
`827c001fa824b3c0a8e8b0fb4a6a6a48c1d053c5`.
**Нормативная база:** принятый пакет H.6.0/H.6.0.1/H.6.0.2.

---

## 1. Список новых файлов

### 1.1. Пакет `decision_engine/` (26 файлов)

Компоненты (10 модулей + `__init__.py`, ТЗ §5):

| Файл | Компонент |
|---|---|
| `decision_engine/__init__.py` | публичный API + bootstrap путей базы (прецедент runtime_orchestration) |
| `decision_engine/errors.py` | P-23: иерархия ошибок |
| `decision_engine/decision_model.py` | P-29: модель результата, закрытые таксономия/причины (Q-6), decision_sha256 |
| `decision_engine/decision_config.py` | P-1/P-2/Q-1/Q-5/G-10: конфигурация, привязки, decision_config_sha256 |
| `decision_engine/decision_input.py` | P-21/P-22: адаптер входа, trace readback |
| `decision_engine/condition_evaluator.py` | P-3..P-6/P-13.0/P-14: операторы, Клини-логика, condition_key |
| `decision_engine/logic_evaluator.py` | P-7/P-8/P-15/P-16: entry-гейты (Q-2), exit-правила (Q-4/Q-7) |
| `decision_engine/scoring_evaluator.py` | P-9/P-10/Q-1: scoring |
| `decision_engine/decision_state.py` | P-13/P-19: состояние решений, дедуп, сброс |
| `decision_engine/decision_engine.py` | §5.9: оркестратор decide() |
| `decision_engine/decision_journal.py` | P-22/P-26: append-only журнал |

Тесты (`decision_engine/tests/`, 15 файлов):

| Файл | Содержание |
|---|---|
| `conftest.py` | bootstrap + SHA-гейт принятой базы + маркер infrastructure |
| `h6_test_fixtures.py` | fixture-среда: определения на fixture-блоках, профили, сборка движка, E2E-цепочка |
| `test_a_condition_evaluator.py` | A-01…A-25 |
| `test_b_mandatory.py` | B-01…B-09 |
| `test_c_veto.py` | C-01…C-09 |
| `test_d_scoring.py` | D-01…D-15 |
| `test_e_crosses_state.py` | E-01…E-14 |
| `test_f_exit_rules.py` | F-01…F-14 |
| `test_g_params_profiles.py` | G-01…G-09 |
| `test_h_events_cadence.py` | H-01…H-12 |
| `test_i_h5_integration.py` | I-01…I-10 |
| `test_j_errors_safety.py` | J-01…J-13 |
| `test_k_determinism.py` | K-01…K-08 |
| `test_l_end_to_end.py` | L-01…L-08 |
| `test_matrix_completeness.py` | контроль полноты: ровно 146 уникальных ID, непрерывность нумерации |

### 1.2. Документы поставки (7 файлов)

Каталог
`01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/`:
`README_STAGE_H6.md`, `IMPLEMENTATION_REPORT_H6.md`, `TEST_RESULTS_H6.txt`,
`PREVIOUS_STAGES_IMMUTABILITY_REPORT_H6.txt`, `TEST_RUN_INSTRUCTIONS.md`,
`SHA256_MANIFEST.txt`, `CHANGE_REPORT_H6.md` (этот документ).

**Изменённых или удалённых существующих файлов — 0** (git status после
реализации: единственная строка `?? decision_engine/`; 23/23 SHA-256
якорей защищённых файлов побитово совпадают —
PREVIOUS_STAGES_IMMUTABILITY_REPORT_H6.txt).

## 2. Результаты тестирования (кратко)

| Набор | Python 3.11.6 | Python 3.12.16 | Эталон |
|---|---|---|---|
| H.6 acceptance (146 сценариев + контроль полноты) | 147 passed | 147 passed | 146 сценариев — все |
| H.2 regression | 159 passed, 1 skipped | 159 passed, 1 skipped | 159+1sk |
| H.3 regression | 150 passed | 150 passed | 150 |
| H.5 regression | 85 passed | 85 passed | 85 |
| Сквозная интеграция (группа L) | passed | passed | — |

0 skipped, 0 failed в наборе H.6; тесты защищённых этапов не изменялись.

## 3. Проверки защищённых этапов

1. **git-контроль:** после реализации `git status --porcelain` содержит
   ровно одну строку (`?? decision_engine/`); изменения существующих
   файлов отсутствуют; разрешённые добавления — только `decision_engine/`
   и документы поставки.
2. **SHA-256:** 23 якоря `H6_PROTECTED_BASELINE_REPORT.md §6` вычислены
   до и после реализации — побитово совпадают (включая принятый якорь
   H.2.1.1 `41da2575…0871090` для `strategy_definitions/model.py`).
3. **Внутритестовые гейты:** I-08/L-05 проверяют хеши H.2/H.3/H.5 в
   процессе и после интеграционных тестов; SHA-гейт conftest H.6
   запрещает запуск на изменённом H.2 (прецедент H.3/H.5).
4. **GitHub:** не затронут — коммитов, веток, push нет; поставка
   возвращается ZIP в чат.

## 4. Отступление, обусловленное принятым контрактом (честная фиксация)

**Конфликт:** `validate_references` (принятый H.2) требует для
exit-правил семейства `position_management_exit` [ФАКТ,
validate.py:187-193]; fixture-блоки каталога H.3 — семейство
`entry_confirmation` [ФАКТ]. Требование строки F-14 матрицы
«exit-правило, привязанное к выходу fixture-блока, сквозной прогон
через H.3/H.5» в принятой базе невыполнимо БЕЗ изменения принятого
контракта (семейство) или создания новых fixture-блоков (запрещено Q-3).

**Решение (без изменения нормативных документов и семантики):** F-14
доказан трёхслойно — (1) полный E2E через H.3/H.5 с реальными
block_outputs fixture-блоков; (2) оценка exit-ветки по РЕАЛЬНЫМ outputs
сквозного прогона (float → EXIT_TYPE_MISMATCH → ни одного TRUE →
INDETERMINATE → NO_DECISION/EXIT_INDETERMINATE — все ожидания строки
F-14); (3) фиксация контракта семейства (DecisionConfigError от
принятого validate_profile при exit-правиле на fixture-экземпляре).
Ветка bool-срабатывания доказана унитарно (F-01…F-07, F-13), как и
предписано Q-3/матрицей.

**Сопутствующее следствие:** унитарные тесты группы F конструируют
движок с exit-логикой на объявлениях position_management_exit-блоков
ПРИНЯТОГО начального каталога (SPECIFIED) — подключение ТОЛЬКО на
чтение (`with_initial_catalog=True`); в Runtime эти блоки не
исполняются, все E2E — на fixture-блоках. Прецедент C-4 (fixture-only)
касается собственных тестов H.5; здесь начальный каталог — данные, не
среда исполнения. Задокументировано в README_STAGE_H6.md §6 и
IMPLEMENTATION_REPORT_H6.md §4.

## 5. Известные ограничения и риски

1. Производительность trace readback — курсор вперёд-скан (R-13);
   оптимизация H.5 — отдельное ТЗ (G-6).
2. Смена семантики в будущих версиях — policy_version в
   decision_config_sha256 (R-14).
3. L-06 проверяет эталонные счётчики регрессий на текущем
   интерпретаторе; обе версии проверены вручную (TEST_RESULTS_H6.txt).
4. Дубликаты полных кортежей condition_key (P-13.9) ведут одну общую
   запись состояния — зафиксированное поведение, не дефект.

## 6. Хеши файлов поставки

Хеши 26 файлов `decision_engine/` — в `SHA256_MANIFEST.txt`. Хеши семи
документов поставки фиксируются в момент сборки ZIP и сверяются в
контрольной распаковке (см. §7 отчёта о поставке в чате); документ
SHA256_MANIFEST.txt формируется до создания остальных документов,
поэтому их хеши приводятся в протоколе контрольной распаковки, а не в
манифесте (честное ограничение самоссылочной хешизации).

## 7. Подтверждения

* Код H.2/H.3/H.5/Stage A не изменялся и не выполнялся «заодно».
* Не созданы: стратегии, индикаторы, торговые блоки, пороги/веса по
  умолчанию, оптимизация, backtest, portfolio/position/risk/order
  engines, брокерское исполнение, LIVE ORDERS, FORCE_TRADE.
* Реализация H.6.2+ не начиналась; нормативные документы H.6 не
  изменялись.
* Все решения P-1…P-29 и Q-1…Q-7 соблюдены (карта соответствия —
  IMPLEMENTATION_REPORT_H6.md §3).
* Режим проекта: READ ONLY / RESEARCH ONLY / VIRTUAL EXECUTION ONLY;
  NOT_A_PROFITABLE_STRATEGY.

---

# ЧАСТЬ II — КОРРЕКЦИЯ H.6.1.1 (КРИТИЧЕСКИЕ ИСПРАВЛЕНИЯ DECISION ENGINE)

## 8. Критические коррекции H.6.1.1

**Исходный HEAD коррекции:**
`827c001fa824b3c0a8e8b0fb4a6a6a48c1d053c5` (ветка `main`; реализация
H.6.1 принята владельцем, архитектура H.6.0/H.6.0.1/H.6.0.2 заморожена).
**Цель:** устранить два обнаруженных нарушения нормативной семантики
H.6.0.2. Бизнес-семантика остальных решений, торговая логика и
нормативные документы не изменялись.

### 8.1. Список изменённых и новых файлов

| Файл | Статус | Содержание |
|---|---|---|
| `decision_engine/decision_engine.py` | ИЗМЕНЁН | исправления №1 (Q-7) и №2 (P-23/P-24) в `_primary_decision()` и `decide()`; актуализированы комментарии |
| `decision_engine/tests/test_h611_corrections.py` | НОВЫЙ | 6 регрессионных тестов СВЕРХ исходных 146 сценариев |
| `…/SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/CHANGE_REPORT_H6.md` | ИЗМЕНЁН | настоящий раздел |
| `…/SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/TEST_RESULTS_H6.txt` | ИЗМЕНЁН | фактические результаты после коррекции |
| `…/SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/IMPLEMENTATION_REPORT_H6.md` | ИЗМЕНЁН | §7 — отчёт о коррекции |
| `…/SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/SHA256_MANIFEST.txt` | ИЗМЕНЁН | манифест пакета после коррекции (27 файлов) |
| `…/SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/README_STAGE_H6.md` | ИЗМЕНЁН | статус и семантика коррекции |
| `…/SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/TEST_RUN_INSTRUCTIONS.md` | ИЗМЕНЁН | ожидаемые счётчики (153) |

Изменённые/новые файлы кода — только в разрешённом каталоге
`decision_engine/`; остальные 25 файлов пакета побитово идентичны
поставке H.6.1. Нормативные документы
`SAMSUNG_V4_STAGE_H6_ARCHITECTURE/` (H.6.0.2) — побитово без
изменений (полное рекурсивное сравнение с пакетом H.6.0/0.1/0.2).
Новые ID в нормативную матрицу H6_ACCEPTANCE_MATRIX.md не добавлялись.

### 8.2. Исправление №1 — Q-7: приоритет EXIT_INDETERMINATE

**Файл/метод:** `decision_engine/decision_engine.py`,
`DecisionEngine._primary_decision()`.

**Проблема:** при exit-оценке со статусом `INDETERMINATE` и
entry-гейтах со статусом `PASSED` метод возвращал
`ENTRY_CANDIDATE`. Это противоречит
`H6_DECISION_SEMANTICS_MATRIX.md` §6.10 (Q-7): EXIT_REJECTED
допустим только при полной вычисленности всех применимых
exit-правил; INDETERMINATE по exit означает
`EXIT_INDETERMINATE → NO_DECISION`; выдача EXIT_REJECTED при
неопределённости запрещена; неопределённость не может стать
разрешением на вход.

**Требуемое поведение (реализовано):** если exit-логика существует
и её оценка имеет статус `INDETERMINATE`, итоговое поле
`DecisionResult.decision` — `NO_DECISION`, единственная
агрегированная причина — `EXIT_INDETERMINATE`. Правило имеет
приоритет над успешным entry-результатом: `entry_part` сохраняет
фактический статус `PASSED`, `exit_part` сохраняет
`INDETERMINATE`, подробности exit-правил доступны в трассе
вычислителя exit (прецедент F-14), `ENTRY_CANDIDATE` и
`EXIT_REJECTED` не выдаются.

**Честная фиксация границ изменения:** ветка `ENTRY_REJECTED`
(entry `BLOCKED`) проверяется РАНЬШЕ ветки exit-INDETERMINATE —
семантика «entry BLOCKED + exit INDETERMINATE → ENTRY_REJECTED»
сохранена точно такой же, как в принятой H.6.1 (изменение
затрагивает ТОЛЬКО успешный entry-результат; «не менять
бизнес-семантику остальных решений»). Отсутствие exit-логики в
definition (`NOT_EVALUATED`) отличено от неопределённой
exit-логики: штатная entry-семантика (ENTRY_CANDIDATE при
PASSED) сохранена без изменений. Не изменены: `EXIT_CANDIDATE`
при действительно сработавшем правиле; `EXIT_REJECTED` при полной
достоверной вычисленности и ни одном сработавшем правиле;
агрегация NO_DECISION для прочих штатных комбинаций (F-12/F-14
продолжают проходить без изменений).

**Модель результата:** новая комбинация (NO_DECISION при entry
PASSED + exit INDETERMINATE) допускается принятой моделью
`decision_model.py` (запрет NO_DECISION действует только при exit
FIRED/NOT_FIRED); закрытые словари `DecisionKind` и
`DECISION_REASON_CODES` не расширялись (`EXIT_INDETERMINATE`
уже входил в NO_DECISION-набор Q-6).

### 8.3. Исправление №2 — P-23/P-24: DecisionStateError нельзя маскировать

**Файл/метод:** `decision_engine/decision_engine.py`,
`DecisionEngine.decide()`.

**Проблема:** внутри `try` выполняется `_apply_state_updates()`
(в частности, `DecisionState.store_prev()` может выбросить
`DecisionStateError`, например при записи чужого condition_key).
Общий обработчик `except Exception` перехватывал эту ошибку и
превращал её в `DECISION_ERROR` с записью решения в журнал —
это запрещено контрактом (P-23/P-24, errors.py, §5.1 ТЗ).

**Требуемое поведение (реализовано):** явный обработчик
`except DecisionStateError` добавлен ДО общего `except Exception`:

* ошибка НЕ превращается в `DECISION_ERROR`;
* обычный DecisionResult не создаётся;
* ложное решение в DecisionJournal не записывается (журнал
  остаётся append-only и не очищается);
* соответствующий `runtime_instance_id` приостанавливается через
  `DecisionState.suspend()` (новый приватный метод
  `_suspend_on_state_error()`: приостановка, ЕСЛИ экземпляр ещё не
  приостановлен — идемпотентно);
* исходный `DecisionStateError` повторно выбрасывается без
  изменения (`raise`);
* следующие вызовы `decide()` для этого экземпляра отклоняются
  гейтом приостановки (P-24/H-07) до внешнего сброса владельцем;
* RESET (`kind="reset"`) сохраняет предусмотренную возможность
  внешнего восстановления (обрабатывается ДО гейта приостановки,
  `DecisionState.on_reset()` снимает приостановку; журнал не
  очищается);
* `DecisionStateError` не маскируется никаким другим обработчиком.

**Сохранено без изменений:** `DecisionEvaluationError` →
`DECISION_ERROR` для одного события, последующие независимые
события продолжают обрабатываться; обычные вычислительные ошибки
не превращаются в `DecisionStateError`; дедуп-путь P-19
(`register_event` сам приостанавливает экземпляр и выбрасывает
`DecisionStateError`) работает как прежде.

### 8.4. Новые регрессионные тесты и их результаты

Файл `decision_engine/tests/test_h611_corrections.py`; 6 тестов,
каждый passed на Python 3.11.6 И 3.12.16 (детали сценариев —
TEST_RESULTS_H6.txt §0/§2):

| Тест | Проверяет | Результат |
|---|---|---|
| `test_q7_exit_indeterminate_overrides_entry_candidate` | №1: entry PASSED + exit INDETERMINATE (выход None) → NO_DECISION / [EXIT_INDETERMINATE]; entry_part PASSED; exit_part INDETERMINATE; fired_rules пусты; подробности правила — EXIT_VALUE_MISSING в трассе вычислителя; в журнале именно NO_DECISION | PASSED ×2 |
| `test_q7_control_entry_candidate_without_exit_logic` | №1 контроль: нет exit-логики → ENTRY_CANDIDATE сохранён | PASSED ×2 |
| `test_q7_entry_rejected_preserved_with_exit_indeterminate` | №1 контроль: entry BLOCKED + exit INDETERMINATE → ENTRY_REJECTED (семантика не изменена) | PASSED ×2 |
| `test_state_error_store_prev_not_masked` | №2 Тест A: подмена `store_prev` → `decide()` выбрасывает именно `DecisionStateError`; в журнале НЕТ `DECISION_ERROR` и нет новой записи; экземпляр приостановлен | PASSED ×2 |
| `test_state_error_blocks_until_external_reset` | №2 Тест B: новое корректное событие отклоняется гейтом (`DecisionStateError`), DecisionResult нет, журнал не растёт; внешний RESET восстанавливает обработку в новой эпохе; журнал append-only | PASSED ×2 |
| `test_eval_error_control_decision_error_continues` | №2 Тест C: `DecisionEvaluationError` → `DECISION_ERROR` одного события; экземпляр НЕ приостановлен; следующее независимое событие обрабатывается нормально | PASSED ×2 |

Имена тестов сознательно НЕ соответствуют шаблону ID матрицы
(`test_<A-L><2 цифры>_`), поэтому контроль полноты
(`test_matrix_completeness.py`) продолжает находить РОВНО 146
исходных ID A-01…L-08; сам файл контроля полноты не изменялся.

### 8.5. Обязательные дополнительные проверки (§5 задания)

1. Исходные 146 acceptance-сценариев — без изменений, все проходят
   (состав групп A-25…L-8 сверён; TEST_RESULTS_H6.txt §2).
2. Новые регрессионные сценарии — 6/6 passed на обеих версиях.
3. Контроль полноты матрицы обнаруживает ровно 146 исходных ID
   A-01…L-08 (отдельный прогон + независимый аудит исходников).
4. Новые ID в нормативную матрицу H.6.0.2 НЕ добавлялись, её
   документы побитово не изменялись.
5. Закрытые наборы `DecisionKind` (6 значений) и `reason_code`
   (20 кодов) не расширялись (decision_model.py не изменялся).
6. Deep immutability DecisionResult и DecisionJournal — J-06/J-07
   passed после коррекции (модель и журнал не изменялись).
7. AST safety-тесты (J-09/J-10/J-11) — отдельный прогон: 3 passed
   на обеих версиях.
8. RESET и append-only журнала — L-02, K-группа и Тест B: passed;
   журнал не очищается.
9. Детерминизм — повторные прогоны полного набора H.6 дают
   идентичные результаты на обеих версиях; скрытой буферизации нет
   (K-01…K-08, L-04).
10. Исправления не затрагивают H.2/H.3/H.5: полный рекурсивный diff
    каталогов candidate/, Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/,
    Samsung_V4_STAGE_H3/, runtime_orchestration/ против принятых
    источников — побитовое совпадение; регрессии зелёные (§8.6).

### 8.6. Фактические результаты тестирования (после коррекции)

| Набор | Python 3.11.6 (pytest 9.2.0) | Python 3.12.16 (pytest 9.0.2) | Эталон |
|---|---|---|---|
| H.6 (146 исходных + контроль полноты + 6 новых) | 153 passed | 153 passed | 146 сценариев — все, без изменений |
| H.2 | 159 passed, 1 skipped | 159 passed, 1 skipped | 159+1sk |
| H.3 | 150 passed | 150 passed | 150 |
| H.5 | 85 passed | 85 passed | 85 |

Обе версии Python РЕАЛЬНО использованы для прогона всех наборов
(фактические запуски; время — TEST_RESULTS_H6.txt §2/§3). Детали и
результаты каждого нового теста — TEST_RESULTS_H6.txt.

### 8.7. Известные ограничения

1. Ветвление «entry BLOCKED + exit INDETERMINATE → ENTRY_REJECTED»
   сохранено по требованию «не менять бизнес-семантику остальных
   решений»; если владелец сочтёт нормативно правильным
   NO_DECISION/EXIT_INDETERMINATE и для этого случая — отдельное
   решение владельца (в матрице H.6.0.2 такого сценария нет).
2. Подробности exit-правил при INDETERMINATE доступны в трассе
   вычислителя exit (прецедент F-14 принятой H.6.1); перенос их в
   `conditions_trace` результата не выполнялся — это изменение
   принятой семантики трассирования вне скоупа коррекции.
3. Приостановка после `DecisionStateError` внутри обработчиков
   `DecisionEvaluationError/DecisionResultError/Exception`
   (применение накопленных state-updates в этих ветках) не
   добавлялась: в принятой H.6.1 такая ошибка и прежде выбрасывалась
   без маскировки, сценарий задания её не затрагивает; поведение
   сохранено прежним (без маскировки).

## 9. Хеши изменённых файлов и контроль поставки

SHA-256 кода поставки — в `SHA256_MANIFEST.txt` (полный пакет, 27
файлов; изменённые/новые помечены):

* `decision_engine/decision_engine.py` —
  `96761e9ecabab9a8a99f149b2227a3a02ef4719d6c8dff95dd29292d8dca8d73`
  (было `c4fd8cc5c968adec1d0d206235f435eaa61e0ce4ca6cf6696ec6231fedf102ca`)
* `decision_engine/tests/test_h611_corrections.py` —
  `fa5fce41b2d57550fdab8fa5c1fb791cec6caf206e990bd3d082456d5b99ba7f`

Хеши шести обновлённых документов поставки H.6.1.1 фиксируются В
МОМЕНТ СБОРКИ ZIP и публикуются в протоколе поставки в чате
(прецедент H.6.1: честное ограничение самоссылочной хешизации —
хеш документа не может находиться внутри самого документа; они
сверяются при контрольной распаковке архива).

Протокол обязательной проверки перед выдачей ZIP (§9 задания) и его
фактические результаты — TEST_RESULTS_H6.txt §7: staging-каталог с
точной структурой архива → сборка ZIP → распаковка в отдельный
чистый временный каталог, имитирующий корень репозитория → проверка
целевых путей всех файлов → отсутствие внешней папки-обёртки →
отсутствие файлов вне двух разрешённых каталогов → прогон всех
наборов на staging-копии с базой HEAD `827c001…` → сверка SHA-256
защищённых файлов с исходным HEAD → сверка SHA-256 файлов поставки
с манифестом.

---

## 10. Финальные критические коррекции H.6.1.2

**Исходный HEAD коррекции:**
`e359b5501447b8b298f5ca3e5ce2028003736c23` (ветка `main`;
коррекция H.6.1.1 принята владельцем, архитектура
H.6.0/H.6.0.1/H.6.0.2 заморожена). Исправляется РОВНО ТРИ дефекта
H.6.1.1; торговая логика, стратегии, новые операторы и статусы не
добавлялись. Технический отчёт — H6_1_2_FINAL_CORRECTION_REPORT.md;
фактические результаты — TEST_RESULTS_H6.txt §0а/§2/§3.

### 10.1. Список изменённых и новых файлов

| Файл | Статус | Содержание |
|---|---|---|
| `decision_engine/decision_engine.py` | ИЗМЕНЁН | Блокер №1: приоритет Q-7 в `_primary_decision()`; Блокер №2: `_exit_trace_entries()` + `_merge_trace_unique()` и их применение в `decide()`/`_build_result()`/`_build_error_result()`; Блокер №3: `_apply_state_updates_safely()` на всех путях обновления состояния; актуализированы комментарии |
| `decision_engine/tests/test_h611_corrections.py` | ИЗМЕНЁН | исправлено ошибочное ожидание Q-7: `test_q7_entry_rejected_preserved_with_exit_indeterminate` → `test_q7_exit_indeterminate_overrides_entry_rejected` (NO_DECISION/EXIT_INDETERMINATE); обновлён заголовок |
| `decision_engine/tests/test_h612_corrections.py` | НОВЫЙ | 21 регрессионный тест СВЕРХ исходных 146 сценариев и 6 тестов H.6.1.1 |
| `…/SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/H6_1_2_FINAL_CORRECTION_REPORT.md` | НОВЫЙ | технический отчёт коррекции |
| `…/SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/README_STAGE_H6.md` | ИЗМЕНЁН | статус H.6.1.2; §1б; счётчики 174 |
| `…/SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/IMPLEMENTATION_REPORT_H6.md` | ИЗМЕНЁН | §8 — отчёт о коррекции |
| `…/SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/TEST_RESULTS_H6.txt` | ИЗМЕНЁН | результаты после коррекции (174/159+1sk/150/85) |
| `…/SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/CHANGE_REPORT_H6.md` | ИЗМЕНЁН | настоящий раздел |
| `…/SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/SHA256_MANIFEST.txt` | ИЗМЕНЁН | манифест пакета после коррекции (28 файлов) |
| `…/SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/TEST_RUN_INSTRUCTIONS.md` | ИЗМЕНЁН | предусловие HEAD `e359b550…`; счётчики 174 |
| `…/SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/PREVIOUS_STAGES_IMMUTABILITY_REPORT_H6.txt` | ИЗМЕНЁН | повторная сверка защищённых этапов после H.6.1.2 |

Изменённые/новые файлы кода — только в разрешённом каталоге
`decision_engine/` (2 изменённых + 1 новый); остальные 25 файлов
пакета побитово идентичны принятой поставке H.6.1.1. Нормативные
документы `SAMSUNG_V4_STAGE_H6_ARCHITECTURE/` (H.6.0.2) — побитово
без изменений (полное рекурсивное сравнение против HEAD
`e359b550…`). Новые ID в нормативную матрицу
H6_ACCEPTANCE_MATRIX.md не добавлялись.

### 10.2. Блокер №1 — приоритет Q-7 (EXIT_INDETERMINATE над ENTRY_REJECTED)

**Файл/метод:** `decision_engine.py`, `_primary_decision()`.

**Дефект:** ветка `ENTRY_REJECTED` (entry BLOCKED) проверялась
РАНЬШЕ ветки exit-INDETERMINATE; сценарий «Entry BLOCKED + exit
INDETERMINATE» возвращал ENTRY_REJECTED, что закреплял ошибочный
тест H.6.1.1. Нормативное правило Q-7 (§6.10) обязано иметь
приоритет над ЛЮБЫМ исходом entry-логики.

**Исправление:** ветка exit-INDETERMINATE перенесена НАД веткой
ENTRY_REJECTED. Итог: Entry PASSED + exit INDETERMINATE →
NO_DECISION/[EXIT_INDETERMINATE]; Entry BLOCKED + exit
INDETERMINATE → NO_DECISION/[EXIT_INDETERMINATE] (ENTRY_REJECTED
запрещён); фактические статусы частей сохраняются. Без изменений:
EXIT_CANDIDATE (FIRED); EXIT_REJECTED (NOT_FIRED — полный
достоверный расчёт без срабатываний, в т.ч. при entry BLOCKED/PASSED
— приоритет EXIT_* > ENTRY_* матрицы); ENTRY_CANDIDATE при
отсутствии exit-логики; агрегация NO_DECISION. Модель результата,
закрытые словари Q-6 и документация архитектуры не менялись.
**Ошибочный тест исправлен**: переименован в
`test_q7_exit_indeterminate_overrides_entry_rejected` и проверяет
нормативное правило, а не текущую реализацию (6 тестов H.6.1.1
сохранены).

### 10.3. Блокер №2 — Exit Trace в итоговом DecisionResult

**Файл/метод:** `decision_engine.py`, `decide()`,
`_build_result()`, `_build_error_result()`, новые функции
`_exit_trace_entries()` и `_merge_trace_unique()`; файл
`logic_evaluator.py` НЕ изменялся.

**Дефект:** exit-оценка выполнялась (P-16.6), но её диагностическая
информация не попадала в итоговый `conditions_trace` — записи
правил (включая причины EXIT_VALUE_MISSING/EXIT_TYPE_MISMATCH) в
результате терялись (зафиксировано в §8.7 п.2 как известное
ограничение).

**Исправление:** после успешной exit-оценки записи правил
переводятся в нормативную схему записи трассы §3.2 (8 полей:
condition_id=rule_id, instance_id, output_name, operator=is_true —
нормативный предикат P-15/G-4, value, operand=None, outcome,
reason) и детерминированно объединяются с entry-трассой без
дубликатов (порядок первого вхождения; равенство по всем полям);
порядок — entry-гейты (mandatory → veto → scoring), затем
exit-правила (Q-4). Exit NOT_EVALUATED записей не создаёт;
невыполнявшаяся оценка фиктивных записей не создаёт. **Публичная
схема DecisionResult НЕ менялась** (Tuple[ConditionTraceEntry, ...]);
**алгоритм decision_sha256 НЕ менялся** — трасса входила в payload
и прежде; влияние исправленной трассы на hash детерминировано и
покрыто тестами
(`test_t12_trace_sha256_covers_corrected_trace`,
`test_t12_trace_order_stable_on_replay`). Priority/position
правил сохранены в exit_part.fired_rules/primary_rule (для
сработавших — без изменений модели).

### 10.4. Блокер №3 — DecisionStateError приостанавливает экземпляр на всех путях

**Файл/метод:** `decision_engine.py`, `decide()`, новый
`_apply_state_updates_safely()`; файл `decision_state.py` НЕ
изменялся.

**Дефект:** `_apply_state_updates()` вызывался также из обработчиков
`DecisionEvaluationError`/`DecisionResultError`/`Exception`;
исключение, возникшее ВНУТРИ обработчика, не перехватывается
соседним `except DecisionStateError` того же try — DecisionStateError
на этих путях выбрасывался БЕЗ приостановки экземпляра (зафиксировано
в §8.7 п.3 как известное ограничение).

**Исправление:** единый безопасный механизм обновления состояния
`_apply_state_updates_safely()` (перехватывается ТОЛЬКО
DecisionStateError — никакого широкого подавления): приостановка
соответствующего runtime_instance_id (идемпотентно, через
`_suspend_on_state_error()`) + повторное выбрасывание исходной
ошибки (`raise`). Применён на ВСЕХ путях: основной путь;
обработчик DecisionEvaluationError; обработчик DecisionResultError;
обработчик Exception; дедуп-регистрация P-19. DECISION_ERROR не
создаётся, обычный DecisionResult не создаётся, запись решения в
журнал не выполняется (append-only); RESET kind="reset" восстанавливает
обработку (обрабатывается до гейта приостановки); состояния других
runtime instance не затрагиваются (приостановка ключована по
runtime_instance_id). Обычный DecisionEvaluationError без
StateError → DECISION_ERROR одного события — без изменений.

### 10.5. Хеши изменённых/новых кодовых файлов

SHA-256 полного пакета (28 файлов) — SHA256_MANIFEST.txt:

* `decision_engine/decision_engine.py` —
  `0ba90c0723b6132deb5565472968b3f45451fadea5b45736c76163188bc08f35`
  (было `96761e9ecabab9a8a99f149b2227a3a02ef4719d6c8dff95dd29292d8dca8d73`
  после H.6.1.1)
* `decision_engine/tests/test_h611_corrections.py` —
  `ef972e68a6395141fb6b7beb682454b118aaf3ca823ce3371d7f9b11148b85b9`
  (было `fa5fce41b2d57550fdab8fa5c1fb791cec6caf206e990bd3d082456d5b99ba7f`)
* `decision_engine/tests/test_h612_corrections.py` —
  `c1e7c86a95f6b0659405652c05c9d549084f516a286d71db0712d61e417c895a`
  (новый в H.6.1.2)

Хеши восьми документов поставки H.6.1.2 фиксируются В МОМЕНТ
СБОРКИ ZIP и публикуются в протоколе поставки в чате (честное
ограничение самоссылочной хешизации — прецедент §9).

### 10.6. Обязательные дополнительные проверки

1. Исходные 146 acceptance-сценариев — без изменений, все проходят
   (состав групп A-25…L-8 сверен; TEST_RESULTS_H6.txt §2).
2. Новые регрессионные сценарии — 21/21 passed на обеих версиях;
   6 тестов H.6.1.1 сохранены (одно ожидание исправлено по Q-7).
3. Контроль полноты матрицы — ровно 146 исходных ID A-01…L-08.
4. Новые ID в нормативную матрицу НЕ добавлялись; её документы
   побитово не изменялись.
5. Закрытые наборы `DecisionKind` (6 значений) и `reason_code`
   (20 кодов) не расширялись (decision_model.py не изменялся).
6. Deep immutability — J-06/J-07 +
   test_t12_trace_deeply_immutable (включая объединённую трассу).
7. AST safety (J-09/J-10) — passed на обеих версиях.
8. RESET и append-only журнала — L-02, K-группа,
   test_t12_state_error_reset_restores_processing,
   test_t12_state_error_no_journal_record (digest до/после).
9. Детерминизм — K-01…K-08, L-04,
   test_t12_trace_order_stable_on_replay; повторные прогоны дают
   идентичные результаты.
10. Исправления не затрагивают H.2/H.3/H.5: git-статус против
    HEAD `e359b550…` — ровно 2 изменённых + 1 новый файл кода в
    decision_engine/; полное рекурсивное сравнение защищённых
    каталогов — побитовое совпадение; регрессии зелёные.

### 10.7. Фактические результаты тестирования (после коррекции)

| Набор | Python 3.11.6 (pytest 9.2.0) | Python 3.12.16 (pytest 9.0.2) | Эталон |
|---|---|---|---|
| H.6 (146 исходных + контроль полноты + 6 H.6.1.1 + 21 H.6.1.2) | 174 passed | 174 passed | 146 сценариев — все, без изменений |
| H.2 | 159 passed, 1 skipped | 159 passed, 1 skipped | 159+1sk |
| H.3 | 150 passed | 150 passed | 150 |
| H.5 | 85 passed | 85 passed | 85 |

Обе версии Python РЕАЛЬНО использованы для прогона всех наборов
(фактические запуски; время — TEST_RESULTS_H6.txt §2/§3).

### 10.8. Известные ограничения

1. Exit-диагностика в трассе — в нормативной схеме записи (8 полей):
   condition_id несёт rule_id, operator — предикат is_true;
   priority/position правил — в exit_part (для сработавших).
   Расширение схемы записи меняло бы публичную схему DecisionResult.
2. Дедупликация объединённой трассы — по полному равенству записи
   (8 полей).
3. Конструкторные ошибки P-13.6 (register_expected_condition_keys)
   остаются ошибками конструирования (до decide()), как и прежде.
4. Счётчик набора H.6 в L-06 не проверяется (эталон растёт
   коррекциями: 147 → 153 → 174 → 180); счётчики H.2/H.3/H.5
   проверяются L-06 как прежде.

---

## 11. Финальная коррекция порядка операций H.6.1.3

### 11.1. Дефект

В трёх обработчиках ошибок `decide()` (`except
DecisionEvaluationError` / `except DecisionResultError` / `except
Exception`) порядок операций противоречил требованию ТЗ H.6.1.2:
сначала выполнялся `_build_error_result()` (создание объекта
DECISION_ERROR), и только затем `_apply_state_updates_safely()`.
При `DecisionStateError` из обновления состояния объект
DECISION_ERROR УЖЕ БЫЛ СОЗДАН. Запись в журнал не выполнялась
(формальный контракт соблюдался), но требование «при
DecisionStateError обычный DecisionResult для данного события не
создаётся» нарушалось на уровне создания результата.

### 11.2. Исправление

В `decision_engine/decision_engine.py` в каждом из трёх
обработчиков вызов `_apply_state_updates_safely()` перенесён ПЕРЕД
вызовом `_build_error_result()`: (1) обновление состояния; (2) при
`DecisionStateError` — приостановка runtime instance и повторное
выбрасывание исходной ошибки без создания `DecisionResult`,
`DECISION_ERROR` и записи в журнал; (3) только при успешном
обновлении состояния — предусмотренный `DECISION_ERROR`.
Не менялись: семантика обычного `DecisionEvaluationError` (без
StateError — нормативный `DECISION_ERROR` одного события);
основной успешный путь; RESET; дедупликация; Q-7; объединение Entry
и Exit Trace; `_exit_trace_entries()`; `_merge_trace_unique()`;
`_apply_state_updates_safely()`; публичные API и модели;
архитектура H.6.0.2; Stage A, H2, H3, H5, защищённые каталоги.

### 11.3. Изменённые/новые файлы

* `decision_engine/decision_engine.py` — ИЗМЕНЁН (перенос вызова
  обновления состояния в трёх обработчиках; актуализация
  комментариев модуля).
* `decision_engine/tests/test_h613_corrections.py` — НОВЫЙ
  (6 регрессионных тестов; имена сознательно вне шаблона ID
  матрицы — контроль полноты продолжает находить ровно 146
  исходных ID).
* 8 документов поставки
  `…/SAMSUNG_V4_STAGE_H6_IMPLEMENTATION/` (обновлены/добавлены —
  см. H6_1_3_FINAL_CORRECTION_REPORT.md §1).

### 11.4. Хеши изменённых/новых кодовых файлов

SHA-256 полного пакета (29 файлов) — SHA256_MANIFEST.txt:

* `decision_engine/decision_engine.py` —
  `a4e3f529cc7f5ec716d3b65b0f9a3d742e250a067681e0d82031a4cab82a404d`
  (было `0ba90c0723b6132deb5565472968b3f45451fadea5b45736c76163188bc08f35`
  после H.6.1.2)
* `decision_engine/tests/test_h613_corrections.py` —
  `667ecc0910bf78933b4b3e5d4baabfaf7b2936a0fb91021ecebc15ed5863b2c6`
  (новый в H.6.1.3)

Хеши девяти документов поставки H.6.1.3 фиксируются В МОМЕНТ
СБОРКИ ZIP и публикуются в протоколе поставки в чате (честное
ограничение самоссылочной хешизации — прецедент §9/§10.5).

### 11.5. Обязательные дополнительные проверки

1. Исходные 146 acceptance-сценариев — без изменений, все проходят
   (состав групп A-25…L-8 сверен; TEST_RESULTS_H6.txt §2).
2. Регрессионные тесты H.6.1.1 (6) и H.6.1.2 (21) сохранены
   побитово; новые регрессионные сценарии — 6/6 passed на обеих
   версиях; полный набор — 180 passed.
3. Контроль полноты матрицы — ровно 146 исходных ID A-01…L-08.
4. Новые ID в нормативную матрицу НЕ добавлялись; её документы
   побитово не изменялись.
5. Закрытые наборы `DecisionKind` (6 значений) и `reason_code`
   (20 кодов) не расширялись (decision_model.py не изменялся).
6. Deep immutability — J-06/J-07 +
   test_t12_trace_deeply_immutable (включая объединённую трассу).
7. AST safety (J-09/J-10) — passed на обеих версиях.
8. RESET и append-only журнала — L-02, K-группа,
   test_t12_state_error_reset_restores_processing,
   test_t12_state_error_no_journal_record,
   test_t13_processing_continues_after_reset.
9. Детерминизм — K-01…K-08, L-04,
   test_t12_trace_order_stable_on_replay; повторные прогоны дают
   идентичные результаты.
10. Регрессионная сила новых тестов: на коде H.6.1.2 (до
    коррекции) 5 из 6 новых тестов FAILED; после коррекции 6/6
    PASSED на обеих версиях.
11. Исправления не затрагивают H.2/H.3/H.5: git-статус против
    HEAD `38808aa2…` — ровно 1 изменённый + 1 новый файл кода в
    decision_engine/; полное рекурсивное сравнение защищённых
    каталогов — побитовое совпадение; регрессии зелёные.

### 11.6. Фактические результаты тестирования (после коррекции)

| Набор | Python 3.11.6 (pytest 9.2.0) | Python 3.12.16 (pytest 9.0.2) | Эталон |
|---|---|---|---|
| H.6 (146 исходных + контроль полноты + 6 H.6.1.1 + 21 H.6.1.2 + 6 H.6.1.3) | 180 passed | 180 passed | 146 сценариев — все, без изменений |
| H.2 | 159 passed, 1 skipped | 159 passed, 1 skipped | 159+1sk |
| H.3 | 150 passed | 150 passed | 150 |
| H.5 | 85 passed | 85 passed | 85 |

Обе версии Python РЕАЛЬНО использованы для прогона всех наборов
(фактические запуски; время — TEST_RESULTS_H6.txt §2/§3).

### 11.7. Известные ограничения

1. Проверка «внутри обработчика» для сценария `DecisionResultError`
   выполняется подменой `store_prev` с допуском первого вызова
   (`allow_first=1`) — обновление состояния try-тела успешно, отказ
   возникает на повторном применении updates в обработчике
   (H6_1_3_FINAL_CORRECTION_REPORT.md §9).
2. Счётчик набора H.6 в L-06 не проверяется (эталон растёт
   коррекциями: 147 → 153 → 174 → 180); счётчики H.2/H.3/H.5
   проверяются L-06 как прежде.
3. Наблюдаемое поведение при StateError (журнал, приостановка,
   исключение) идентично H.6.1.2; меняется только внутренний
   порядок операций — объект DECISION_ERROR не создаётся вовсе.
