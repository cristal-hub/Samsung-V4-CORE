# SAMSUNG V4 — STAGE H.6.1 / H.6.1.1 / H.6.1.2 / H.6.1.3
# IMPLEMENTATION_REPORT_H6 — ОТЧЁТ О РЕАЛИЗАЦИИ DECISION ENGINE
# И КРИТИЧЕСКИХ КОРРЕКЦИЯХ

**Дата:** 2026-12-02 (ревизия H.6.1.3; коммит коррекции H.6.1.2
опубликован владельцем 2026-12-01).
**Исходный HEAD:** `aa76576adb1c8e77fb1617cfdfc9c45ec9d48142` (ветка
`main`, репозиторий `cristal-hub/Samsung-V4-CORE`); рабочее дерево
чистое, получение — точная копия (git clone + checkout).
**Исходный HEAD коррекции H.6.1.1 (§7):**
`827c001fa824b3c0a8e8b0fb4a6a6a48c1d053c5`.
**Исходный HEAD коррекции H.6.1.2 (§8):**
`e359b5501447b8b298f5ca3e5ce2028003736c23`.
**Исходный HEAD коррекции H.6.1.3 (§9):**
`38808aa2af78d8d3759de290262058843f0d3492`.
**Нормативная база:** принятый пакет H.6.0/H.6.0.1/H.6.0.2
(9 документов в
`01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H6_ARCHITECTURE/`).
**Результат:** пакет `decision_engine/` — 26 файлов, ~8400 строк;
146 acceptance-сценариев автоматизированы и проходят (147 pytest-тестов
с учётом контроля полноты матрицы) на Python 3.11.6 и 3.12.16;
регрессии H.2/H.3/H.5 — эталонные на обеих версиях; защищённая база
не изменена (23/23 SHA-256 якорей; git status — только новый каталог).
После критических коррекций H.6.1.1 (§7): 27 файлов, 153 pytest-теста
(146 сценариев без изменений + контроль полноты + 6 новых
регрессионных), все зелёные на обеих версиях.
После финальных критических коррекций H.6.1.2 (§8): 28 файлов,
174 pytest-теста (146 сценариев без изменений + контроль полноты
+ 6 регрессионных H.6.1.1 [ожидание одного исправлено по Q-7]
+ 21 новый регрессионный H.6.1.2), все зелёные на обеих версиях.
После финальной коррекции порядка операций H.6.1.3 (§9): 29 файлов,
180 pytest-тестов (146 сценариев без изменений + контроль полноты
+ 6 регрессионных H.6.1.1 + 21 регрессионный H.6.1.2 + 6 новых
регрессионных H.6.1.3), все зелёные на обеих версиях.

## 1. Реализация компонентов (ТЗ §5, 10 модулей)

### 1.1. `errors.py` (P-23)

Иерархия: `DecisionEngineError` ← {`DecisionConfigError`,
`DecisionInputError`, `DecisionStateError`, `DecisionEvaluationError`}.
Информативные сообщения с контекстом; никакого скрытого
дефолтирования. `DecisionEvaluationError` перехватывается на уровне
ОДНОГО решения → DECISION_ERROR (обработка продолжается — тест J-03);
`DecisionStateError` НЕ маскируется: решения экземпляра
приостанавливаются до внешнего сброса владельцем (H-07, P-24).

### 1.2. `decision_model.py` (P-29, Q-6)

`DecisionKind` — закрытая таксономия из ровно 6 значений
(ENTRY_APPROVED/EXIT_APPROVED/HOLD не вводятся). `DECISION_REASON_CODES`
— закрытый словарь из 20 кодов (состав §3.2 ТЗ, ред. H.6.0.1:
включены ENTRY_GATES_PASSED, CONDITION_OPERAND_MISSING,
CADENCE_NOT_SELECTED; исключён SCORING_THRESHOLD_MISSING).
`CATEGORY_REASON_SETS` — закрытые наборы по категориям; для
ENTRY_CANDIDATE/EXIT_CANDIDATE/EXIT_REJECTED — ровно одна причина.
`build_decision_result()` — фабрика с fail-closed валидацией:
неизвестный код (J-11), код вне набора категории (J-13), дубликаты,
DECISION_ERROR с entry PASSED / exit FIRED (J-04), EXIT_REJECTED при
INDETERMINATE (Q-7), несоответствие статусов частей — отказ создания.
`decision_sha256` — `canonical_sha256` payload'а без системного
времени. Все объекты deep-frozen (J-06).

### 1.3. `decision_config.py` (P-1/P-2, Q-1, Q-5, G-10)

`DecisionOutputBinding` — карты condition_id|rule_id → output_name
(frozen, валидация при конструировании движка). `DecisionConfig` —
`scoring_threshold_param` (ЯВНОЕ имя, Q-1: глобальное
`entry_score_threshold` не вводится — D-13), `cadence_mode`
(BAR_ONLY умолчание / BAR_AND_TICKS явное — Q-5, H-11), policy_version.
`compute_decision_config_sha256` — canonical_sha256 payload
{definition_sha256, profile_hash, config_hash, ЭФФЕКТИВНЫЕ привязки
(включая вывод одновыходных блоков P-2), scoring_threshold_param,
cadence_mode, policy_version} — разные привязки/пороги/каденции дают
разную идентичность (G-04, G-09, H-10).

### 1.4. `decision_input.py` (P-21/P-22)

`DecisionInputAdapter.align(batch, result)` — снимок батча +
`deterministic_stream_merge` (публичная функция H.5) + zip 1:1 с
`result.outcomes`; проверка processed_count == len(outcomes) == len(pairs)
(I-01, I-10). `build_input` — для accepted kind="event": trace readback
в ПУБЛИЧНОМ append-only `execution_trace()` по тройке
{event_id, stream_epoch, state_version_after} с курсором ВПЕРЁД на
каждый runtime_instance_id (I-02); расстройка курсора →
DecisionStateError + приостановка (J-08); kind="reset" → ResetSignal;
запреты: private-поля, буферизация между батчами, чтение trace назад.
`DeliveryFailure` — reason_code ТОЛЬКО из закрытого словаря H.5
(P-22; коды доставки не смешиваются с DECISION_REASON_CODES).

### 1.5. `condition_evaluator.py` (P-3..P-6, P-13.0, P-14)

Все 10 операторов H.2 по таблицам §6.1.2: IS_TRUE/IS_FALSE (bool
обязателен), EQ/NE (числа с нормализацией int→float ИЛИ строки), GT/GE/
LT/LE (только числа), CROSSES_ABOVE/BELOW (prev(v) <=/>= prev(o) И
v > / < o). Трёхзначная логика: TRUE/FALSE/INDETERMINATE с причинами
VALUE_MISSING/TYPE_MISMATCH/NON_FINITE/OPERAND_MISSING/
PRIOR_STATE_MISSING. bool ≠ число (A-12); NaN/Inf → NON_FINITE
(A-20/A-21 — защита глубины: через принятый конвейер невозможны
[ФАКТ]); отсутствующий operand не подменяется (A-22). Клини AND/OR
(6.1.1) с short-circuit только там, где исход уже определён (AND —
на FALSE, OR — на TRUE), невычисленные листья — NOT_EVALUATED в trace
(B-09, P-6). `build_condition_key` — ПОЛНЫЙ кортеж P-13.0
(condition_id, instance_id, output_name, operator, operand_param|NONE);
сокращённые ключи запрещены. `StateView` — снимок состояния одного
решения (P-13.10); обновления собираются и применяются после оценки
(идемпотентно для полных дубликатов кортежа — P-13.9).

### 1.6. `logic_evaluator.py` (P-7/P-8/P-15/P-16; Q-2, Q-4, Q-7)

`EntryLogicEvaluator` — фиксированный порядок гейтов mandatory → veto →
scoring (P-10): mandatory AND (FALSE блокирует с MANDATORY_NOT_TRUE +
node_id; INDETERMINATE → воздержание B-03; short-circuit на первом
FALSE с пометкой остальных B-09); veto OR (TRUE блокирует VETO_TRUE с
перечнем всех сработавших; INDETERMINATE — воздержание Q-2 с
сохранением диагностики C-06/C-09; short-circuit на TRUE); scoring
только при полном проходе предыдущих гейтов. Погейт-статусы в
диагностике (B-08/C-07: отсутствующие секции — NOT_EVALUATED;
отсутствие entry_logic целиком — entry_part NOT_EVALUATED, F-09).
`ExitLogicEvaluator` — все правила в порядке (priority asc, rule_id
lex asc) [ЗАФИКСИРОВАНО Q-4]; предикат — достоверный bool-true
привязанного выхода (P-15); None → EXIT_VALUE_MISSING; не-bool →
EXIT_TYPE_MISMATCH; недостоверные данные не срабатывают; fired_rules
полный список, primary = первый по порядку; position — позиция в
definition; все правила достоверно оценены и ни одно не TRUE →
NOT_FIRED (EXIT_REJECTED, Q-7); любой INDETERMINATE →
EXIT_INDETERMINATE → NO_DECISION (F-12).

### 1.7. `scoring_evaluator.py` (P-9/P-10, Q-1)

Группа = конъюнкция условий (Клини); INDETERMINATE-группа останавливает
scoring (воздержание, score не вычислен — D-05); score = Σ weight ×
group_value в ПОРЯДКЕ ОПРЕДЕЛЕНИЯ (D-01/D-12/K-08); вес из
normalized_params (int|float, не bool, конечен, ≥ 0 — повторная
проверка как защита глубины; единственная нормализация — принятый
validate_profile); нулевой вес вычисляется и вносит 0 (D-06); порог —
из normalized_params по имени из конфигурации (проверен при
конструировании Q-1; повторная проверка — защита глубины D-15);
никаких скрытых порогов/весов по умолчанию.

### 1.8. `decision_state.py` (P-13, P-19)

Только в памяти процесса; без I/O/времени/случайности. Хранение
prev-наблюдений {prev_value, prev_operand_value, prev_event_id,
prev_sequence_number} под внешним ключом (runtime_instance_id,
stream_epoch, condition_key); изоляция экземпляров/эпох структурно
ключом (E-09, E-14); запись чужого condition_key (вне множества,
фиксированного при конструировании) → DecisionStateError (P-13.6);
дедуп (runtime_instance_id, stream_epoch, event_id) →
DecisionStateError + приостановка (H-07, P-19); on_reset удаляет все
записи экземпляра и снимает приостановку, журнал не очищает, lifecycle
H.3 не вызывает (E-07, H-06, K-06); INDETERMINATE сохраняет prev
(P-13.7, E-05); снимок snapshot() — детерминированный (E-10/K-07).

### 1.9. `decision_engine.py` (§5.9)

Порядок конструктора и decide() — точно по ТЗ §5.9 (см.
README_STAGE_H6.md §3). Изоляция одного решения: перехват
DecisionEvaluationError (+DecisionResultError и неожиданных исключений
как fail-closed) → DECISION_ERROR без ENTRY_*/EXIT_* (J-03/J-04);
DecisionConfigError/DecisionInputError/DecisionStateError НЕ
маскируются. Первичное поле decision — приоритет
DECISION_ERROR > EXIT_* > ENTRY_* > NO_DECISION (F-10, P-27); полная
картина — в entry_part/exit_part. Привязка решения P-20: полный набор
identity-полей из входа/исхода; state_version_after не пересчитывается
(H-09). NO_DECISION — агрегация штатных причин закрытого набора.

### 1.10. `decision_journal.py` (P-22/P-26)

Append-only; отдельная история по runtime_instance_id
(`journal_for`); записи deep-frozen (мутация → TypeError, J-07);
никогда не очищается (reset не трогает); kinds: значение таксономии
для решений (J-12: DECISION_ERROR и NO_DECISION различимы kind'ом и
причинами), `reset`, `delivery_failure`, `cadence_not_selected`;
delivery reason_code — только закрытый словарь H.5; digest() —
canonical_sha256 для воспроизводимости (K-07/L-04).

## 2. Интеграция H.2 → H.3 → H.5 → H.6 (без изменения H.3/H.5)

Канонический glue-сценарий ТЗ §6 реализован в тестовой среде
(`h6_test_fixtures.run_batch_through_engine`): loop.run → adapter.align
→ build_input → decide → journal; reset через dispatcher-исход
kind="reset"; delivery failures — в журнал. Проверено сквозными
тестами: L-01 (полная цепочка, 2 профиля), L-02 (RESET-цикл с
reinitialize+activate), L-03 (AMBIGUOUS_TARGET сквозно, по прецеденту
сценария 43 H.5: второй экземпляр — через ПРИНЯТЫЙ
manager.create_instance + активация владельцем; сборка второго RunSpec
под тот же прогон корректно отклонена RunIdentityError), L-04/K-07
(повторные прогоны — побитово одинаковые журналы), L-07
(NO_ACTIVE_TARGET), L-08 (verify_passport в цепочке), I-01…I-10.

## 3. Соответствие P-1…P-29 и Q-1…Q-7

| Решение | Реализация | Тесты |
|---|---|---|
| P-1/P-2 привязки выходов | `_resolve_bindings` + `_resolve_output` (fail-closed, одновыходное правило) | J-02, F-08, A-25 |
| P-3 трёхзначная логика | Клини and3/or3 + NOT_EVALUATED | A-*, B-04..B-06, C-05, C-08 |
| P-4/P-5 операторы/типы | таблицы §6.1.2, bool≠число, NaN/Inf | A-01…A-25 |
| P-6 порядок/short-circuit | depth-first по определению, пометка NOT_EVALUATED | B-09, C-03 |
| P-7 mandatory AND | конъюнкция, воздержание при INDETERMINATE | B-01…B-09, J-05 |
| P-8 veto OR + Q-2 | TRUE блокирует; INDETERMINATE — воздержание с диагностикой | C-01…C-09 |
| P-9/P-10 scoring/порядок гейтов | Σ weight×fire, порог Q-1, fail-fast | D-01…D-12 |
| P-13.0..P-13.10 state | канонический ключ, изоляция, RESET, дедуп | E-01…E-14, H-06, H-07, K-06 |
| P-14 первое наблюдение | FALSE + CONDITION_PRIOR_STATE_MISSING | E-01, E-07, E-14 |
| P-15/P-16 exit | bool-предикат, (priority asc, rule_id lex) Q-4 | F-01…F-13 |
| P-17 validate_profile 1× | конструктор движка + кросс-проверка хешей | G-05, G-06, G-08 |
| P-18 каденция Q-5 | BAR_ONLY/BAR_AND_TICKS, SESSION/RESET без решений | H-01…H-12 |
| P-19 дедуп | реестр (instance, epoch, event) | H-07, H-08 |
| P-20 привязка решения | identity + state_version из исхода | H-09 |
| P-21 trace readback | курсор вперёд по публичному execution_trace | I-01, I-02, J-08 |
| P-22 не-accepted | DeliveryFailure, коды H.5 | I-04…I-07, H-08 |
| P-23..P-25 ошибки | иерархия, изоляция, DECISION_ERROR≠ENTRY_* | J-01…J-05, J-12 |
| P-26 журнал | append-only, deep-frozen, digest | J-06, J-07, K-07 |
| P-27 приоритет поля | EXIT_* > ENTRY_* > NO_DECISION | F-10 |
| P-29 модель результата | закрытые наборы, fail-closed сборка | J-11, J-13 |
| Q-1 порог | явное имя в конфиге, проверка при конструировании | D-08, D-13…D-15, G-09 |
| Q-2 veto воздержание | + сохранение диагностики | C-06, C-09 |
| Q-3 fixture-блоки | без изменения каталога/схемы | F-14 |
| Q-4 priority/tie | меньше=выше, лексикографический rule_id | F-05, F-06, F-13 |
| Q-5 каденция | BAR_ONLY умолчание; BAR_AND_TICKS явная; сессии/RESET без решений | H-02…H-06, H-10…H-12 |
| Q-6 таксономия/причины | 6 значений, закрытые наборы | D-01, J-11, J-13 |
| Q-7 EXIT_REJECTED | только при полном достоверном вычислении | F-02, F-12 |

## 4. Отступление, обусловленное принятым контрактом (F-14)

**Обнаружено:** принятый `validate_references` (H.2) требует для
exit-правил семейства `position_management_exit` [ФАКТ,
validate.py:187-193], а все fixture-блоки каталога H.3 имеют семейство
`entry_confirmation` [ФАКТ каталога]. Следствие: определение с
exit-правилом на fixture-экземпляре не проходит validate_profile →
движок на таком определении не конструируется (G-06), E2E-сборка
отклоняется на верификации паспорта. Одновременные требования
«exit-правило на fixture-выходе E2E» и «не изменять принятые
контракты» невыполнимы вместе.

**Решение (в границах задания §12 — без изменения нормативных
документов и семантики):** F-14 доказан трёхслойно: (1) полный E2E
через H.3/H.5 с реальными block_outputs fixture-блоков; (2) оценка
exit-ветки по РЕАЛЬНЫМ outputs сквозного прогона — float не bool-сигнал
→ EXIT_TYPE_MISMATCH → ни одного TRUE → INDETERMINATE →
NO_DECISION/EXIT_INDETERMINATE (все ожидания строки F-14);
(3) фиксация контракта семейства (конструирование exit-правила на
fixture-экземпляре отклоняется принятым validate_profile). Каталог и
схема не изменены (Q-3). Производство exit-блоков — отдельный этап.

**Сопутствующее следствие (группа F):** конструирование движка с
exit-логикой требует объявлений position_management_exit-блоков
принятого начального каталога (SPECIFIED); они подключаются ТОЛЬКО на
чтение (`with_initial_catalog=True`) и в Runtime не исполняются
(все E2E — на fixture-блоках). Прецедент C-4 (fixture-only) относится
к собственным тестам H.5; здесь начальный каталог — данные, не среда
исполнения; отличие задокументировано.

## 5. Ограничения и риски

1. Производительность trace readback — вперёд-скан; на длинных
   прогонах линейна по длине trace (ограничение R-13 архитектуры);
   оптимизация — отдельное ТЗ (G-6).
2. Смена семантики в будущих версиях — policy_version в
   decision_config_sha256 (R-14).
3. Тест L-06 проверяет эталонные счётчики регрессий на ТЕКУЩЕМ
   интерпретаторе (subprocess); полная проверка обеих версий выполнена
   вручную и зафиксирована в TEST_RESULTS_H6.txt.
4. Скрытых буферизации, look-ahead, приватного доступа, системного
   времени, случайности, I/O, сети, брокерских символов в ядре нет —
   доказано AST-тестами J-09/J-10/I-09 и тестами групп K/L.

## 6. Что НЕ сделано (вне скоупа H.6.1)

Стратегии, индикаторы, торговые блоки, значения порогов/весов по
умолчанию, оптимизация параметров, backtest, historical data loader,
portfolio/position/risk/order engines, брокерское исполнение, LIVE
ORDERS, FORCE_TRADE, реализация H.6.2+ — не создавались. Документы
архитектуры H.6 не изменялись.

## 7. Критические коррекции H.6.1.1

**Исходный HEAD коррекции:** `827c001fa824b3c0a8e8b0fb4a6a6a48c1d053c5`
(реализация H.6.1 принята владельцем). Корректируется ТОЛЬКО
реализация H.6.1; архитектура H.6.0/H.6.0.1/H.6.0.2 заморожена,
нормативные документы побитово не изменялись, торговая логика не
добавлялась. Технический отчёт — CHANGE_REPORT_H6.md §8.

### 7.1. Исправление №1 — Q-7 (`_primary_decision()`)

В `decision_engine/decision_engine.py` порядок ветвления первичного
решения приведён в соответствие с §6.10 матрицы семантики:
после `EXIT_CANDIDATE` (FIRED) и `EXIT_REJECTED` (NOT_FIRED)
проверяется `ENTRY_REJECTED` (BLOCKED — ветвь перемещена выше БЕЗ
изменения её семантики), затем НОВАЯ ветвь: exit `INDETERMINATE` →
`NO_DECISION` с единственной агрегированной причиной
`EXIT_INDETERMINATE` (раньше при entry PASSED ошибочно выдавался
`ENTRY_CANDIDATE`). Приоритет правила — над успешным
entry-результатом; `entry_part`/`exit_part` сохраняют фактические
статусы; закрытые словари Q-6 не расширялись (EXIT_INDETERMINATE
уже входил в NO_DECISION-набор). Отсутствие exit-логики
(NOT_EVALUATED) отличено от неопределённости: ENTRY_CANDIDATE при
PASSED сохранён (контрольный тест). EXIT_CANDIDATE/EXIT_REJECTED
при достоверной оценке — без изменений (F-01…F-14 зелёные).

### 7.2. Исправление №2 — P-23/P-24 (`decide()`)

Добавлен явный обработчик `except DecisionStateError` ДО общего
`except Exception`: ошибка состояния НЕ превращается в
DECISION_ERROR, обычный DecisionResult не создаётся, запись решения
в журнал не выполняется (append-only не нарушается), экземпляр
приостанавливается новым приватным методом
`_suspend_on_state_error()` через `DecisionState.suspend()`
(идемпотентно — если ещё не приостановлен), исходная ошибка
повторно выбрасывается (`raise`). Последующие `decide()` этого
экземпляра отклоняются гейтом P-24/H-07 до внешнего сброса;
RESET `kind="reset"` обрабатывается ДО гейта и снимает
приостановку (`DecisionState.on_reset()`), журнал не очищается.
`DecisionEvaluationError` → DECISION_ERROR одного события —
без изменений (контрольный тест).

### 7.3. Регрессионные тесты (сверх 146 сценариев)

Новый файл `decision_engine/tests/test_h611_corrections.py` —
6 тестов (Q-7 основной + 2 контроля; P-24 Тесты A/B + Тест C),
имена сознательно вне шаблона ID матрицы; контроль полноты
продолжает находить ровно 146 исходных ID A-01…L-08 (файл
test_matrix_completeness.py не изменялся). Все 6 — passed на
Python 3.11.6 и 3.12.16; полный набор H.6 после коррекции —
153 passed на обеих версиях; регрессии H.2 (159+1sk), H.3 (150),
H.5 (85) — эталонные на обеих версиях. Хеши изменённых файлов —
SHA256_MANIFEST.txt и CHANGE_REPORT_H6.md §9.

## 8. Финальные критические коррекции H.6.1.2

**Исходный HEAD коррекции:** `e359b5501447b8b298f5ca3e5ce2028003736c23`
(коррекция H.6.1.1 принята владельцем). Исправляется РОВНО ТРИ
дефекта H.6.1.1; архитектура H.6.0/H.6.0.1/H.6.0.2 заморожена,
нормативные документы побитово не изменялись, торговая логика и
новые статусы/операторы не добавлялись. Технический отчёт —
H6_1_2_FINAL_CORRECTION_REPORT.md; изменения — CHANGE_REPORT_H6.md §10.

### 8.1. Блокер №1 — приоритет Q-7 над ЛЮБЫМ исходом entry

В H.6.1.1 ветка `ENTRY_REJECTED` проверялась РАНЬШЕ ветки
exit-INDETERMINATE, и ошибочный контрольный тест закреплял сценарий
«Entry BLOCKED + exit INDETERMINATE → ENTRY_REJECTED». По §6.10
матрицы семантики (Q-7) неопределённость exit не может стать ни
разрешением на вход, ни достоверной блокировкой entry: в
`_primary_decision()` ветка exit-INDETERMINATE перенесена НАД веткой
`ENTRY_REJECTED` — итог `NO_DECISION / EXIT_INDETERMINATE` при любом
исходе entry (PASSED и BLOCKED), фактические статусы частей
сохраняются. Контрольные сценарии матрицы (exit NOT_FIRED при entry
BLOCKED/PASSED → EXIT_REJECTED; отсутствие exit-логики при entry
PASSED → ENTRY_CANDIDATE) — без изменений. Ошибочный тест
`test_q7_entry_rejected_preserved_with_exit_indeterminate` исправлен:
переименован в `test_q7_exit_indeterminate_overrides_entry_rejected`
и проверяет нормативное правило, а не прежнюю реализацию (шесть
корректирующих тестов H.6.1.1 сохранены в количестве шести).

### 8.2. Блокер №2 — Exit Trace в итоговом conditions_trace

В H.6.1 итоговая трасса содержала только записи entry-условий;
диагностика exit-оценки (включая причины EXIT_VALUE_MISSING /
EXIT_TYPE_MISMATCH неопределённых правил) в результат не попадала.
Исправление в `decision_engine.py` (файл `logic_evaluator.py` не
менялся): после успешной exit-оценки записи правил переводятся в
нормативную схему записи трассы §3.2 (`_exit_trace_entries()`:
condition_id = rule_id, предикат is_true, value/outcome/reason,
порядок Q-4) и детерминированно объединяются с entry-трассой без
дубликатов (`_merge_trace_unique()`: сохранение первого вхождения,
равенство по всем 8 полям). Публичная схема `DecisionResult` не
менялась (`Tuple[ConditionTraceEntry, ...]`); алгоритм
`decision_sha256` не менялся — трасса входила в payload и прежде,
влияние исправленной трассы на hash детерминировано и покрыто
тестами. Exit NOT_EVALUATED записей не создаёт; DECISION_ERROR при
невыполнявшейся оценке фиктивных записей не создаёт.

### 8.3. Блокер №3 — DecisionStateError приостановливает экземпляр на ВСЕХ путях

В H.6.1.1 `DecisionStateError`, возникавший при
`_apply_state_updates()` ИЗ обработчиков
`DecisionEvaluationError`/`DecisionResultError`/`Exception`,
не перехватывался соседним `except DecisionStateError` того же `try`
(семантика Python: обработчики одного try не перехватывают друг
друга) и выбрасывался БЕЗ приостановки экземпляра. Исправление —
единый безопасный механизм `_apply_state_updates_safely()`
(перехватывается ТОЛЬКО DecisionStateError; широкое подавление
отсутствует): приостановка соответствующего runtime_instance_id
(идемпотентно) + повторное выбрасывание исходной ошибки. Метод
применён на всех пяти путях обновления состояния: основной путь,
обработчик DecisionEvaluationError, обработчик DecisionResultError,
обработчик Exception, дедуп-регистрация P-19. DECISION_ERROR и
запись решения в журнал на этих путях не создаются; RESET
(kind="reset") восстанавливает обработку; состояния других
runtime instance не затрагиваются; журнал append-only.
Обычный `DecisionEvaluationError` без StateError → нормативный
DECISION_ERROR одного события — без изменений (контрольный тест).
Файл `decision_state.py` не менялся.

### 8.4. Регрессионные тесты (сверх 147)

Новый файл `decision_engine/tests/test_h612_corrections.py` — 21
тест (Блокер №1 — 5; Блокер №2 — 8; Блокер №3 — 8; полный перечень —
H6_1_2_FINAL_CORRECTION_REPORT.md §5), имена сознательно вне шаблона
ID матрицы; контроль полноты продолжает находить ровно 146 исходных
ID A-01…L-08. Все 21 — passed на Python 3.11.6 и 3.12.16; полный
набор H.6 после коррекции — 174 passed на обеих версиях (146
сценариев без изменений + контроль полноты + 6 H.6.1.1 + 21
H.6.1.2); регрессии H.2 (159+1sk), H.3 (150), H.5 (85) — эталонные
на обеих версиях. Хеши изменённых файлов — SHA256_MANIFEST.txt.

## 9. Финальная коррекция порядка операций H.6.1.3 (STATE-ERROR ORDERING)

**Исходный HEAD коррекции:** `38808aa2af78d8d3759de290262058843f0d3492`
(коррекция H.6.1.2 принята владельцем; коммит опубликован 2026-12-01).
Устраняется РОВНО ОДНО нарушение порядка операций в
`decision_engine/decision_engine.py`; архитектура
H.6.0/H.6.0.1/H.6.0.2 заморожена, нормативные документы побитово не
изменялись, торговая логика, новые статусы/операторы и публичные API
не добавлялись. Технический отчёт —
H6_1_3_FINAL_CORRECTION_REPORT.md; изменения — CHANGE_REPORT_H6.md §11.

### 9.1. Дефект H.6.1.2

В трёх обработчиках ошибок `decide()` (`except DecisionEvaluationError`
/ `except DecisionResultError` / `except Exception`) объект
DECISION_ERROR создавался (`_build_error_result()`) ДО обновления
состояния (`_apply_state_updates_safely()`). Если обновление состояния
выбрасывало `DecisionStateError`, объект DECISION_ERROR УЖЕ БЫЛ
СОЗДАН к моменту ошибки. В журнал он не записывался (запись — после
всего блока try/except, формальный контракт H.6.1.2 соблюдался), но
требование Blocker №3 H.6.1.2 нарушалось на уровне СОЗДАНИЯ
результата: при `DecisionStateError` обычный `DecisionResult` для
данного события не должен создаваться вообще.

### 9.2. Исправление

В трёх обработчиках порядок приведён к требованиям ТЗ H.6.1.3:
(1) `_apply_state_updates_safely()`; (2) при `DecisionStateError` —
приостановка runtime instance (единый механизм `_suspend_on_state_error()`
внутри `_apply_state_updates_safely()`, идемпотентно) и повторное
выбрасывание исходной ошибки; обычный `DecisionResult` не создаётся,
`DECISION_ERROR` не создаётся, запись результата в журнал не
выполняется; (3) только при успешном обновлении состояния —
предусмотренный `DECISION_ERROR` через `_build_error_result()`.
Семантика Python гарантирует корректность: исключение из обработчика
не перехватывается соседним `except` того же `try`. Семантика
обычного `DecisionEvaluationError` без StateError не изменена
(нормативный `DECISION_ERROR` одного события). Основной успешный
путь, RESET, дедупликация, Q-7, Exit Trace, `_exit_trace_entries()`,
`_merge_trace_unique()`, `_apply_state_updates_safely()` — без
изменений.

### 9.3. Регрессионные тесты (сверх 174)

Новый файл `decision_engine/tests/test_h613_corrections.py` — 6
тестов (полный перечень и методика — H6_1_3_FINAL_CORRECTION_REPORT.md
§5): отсутствие вызова `_build_error_result()` при StateError в
каждом из трёх обработчиков (контролируемая подмена метода со
счётчиком вызовов — требование ТЗ §4); инварианты всех трёх
обработчиков вместе (приостановка, точный тип исходной ошибки,
неизменность журнала по составу и digest); контроль обычного
`DecisionEvaluationError` (ровно один вызов `_build_error_result()`,
`DECISION_ERROR` создан и записан); восстановление обработки после
RESET. Имена сознательно вне шаблона ID матрицы; контроль полноты
продолжает находить ровно 146 исходных ID A-01…L-08.

Регрессионная сила проверена на обеих реализациях: на коде H.6.1.2
(до коррекции) 5 из 6 новых тестов FAILED (счётчик фиксировал вызов
`_build_error_result()` до StateError); после коррекции 6/6 PASSED
на Python 3.11.6 и 3.12.16. Полный набор H.6 после коррекции —
180 passed на обеих версиях (146 сценариев без изменений + контроль
полноты + 6 H.6.1.1 + 21 H.6.1.2 + 6 H.6.1.3); регрессии H.2
(159+1sk), H.3 (150), H.5 (85) — эталонные на обеих версиях. Хеши
изменённых файлов — SHA256_MANIFEST.txt.
