# SAMSUNG V4 — STAGE H.7.1
# CHANGE REPORT — ПЕРЕЧЕНЬ ИЗМЕНЕНИЙ И ОТКЛОНЕНИЙ ОТ ТЗ

**Дата:** 2026-12-02.
**Тип поставки:** новый изолированный пакет + тесты + документация +
ZIP. Ноль изменений, удалений и перезаписей существующих файлов
репозитория (подтверждение — PREVIOUS_STAGES_IMMUTABILITY_REPORT.md).

## 1. Новые файлы (полный перечень поставки)

| # | Файл | Строк | Назначение |
| --- | --- | --- | --- |
| 1 | `signal_interpretation/__init__.py` | 119 | публичный API пакета, bootstrap, ограничители |
| 2 | `signal_interpretation/policy.py` | 222 | политика v1, закрытая таблица 6→4, статусы, зеркало P-25, POLICY_V1_RULES |
| 3 | `signal_interpretation/model.py` | 273 | DC-5 SignalRecord + identity-payload + fail-closed верификация sha |
| 4 | `signal_interpretation/interpreter.py` | 483 | SignalInterpreter: interpret()/apply_reset()/диагностика |
| 5 | `signal_interpretation/journal.py` | 171 | SignalJournal: append-only журнал сигналов |
| 6 | `signal_interpretation/errors.py` | 103 | иерархия из 5 классов ошибок |
| 7 | `signal_interpretation/tests/conftest.py` | 122 | bootstrap + SHA-гейт H.2 + фикстуры |
| 8 | `signal_interpretation/tests/h71_test_fixtures.py` | 223 | тестовые фабрики (demo/exit/error-среды, DC-1/DC-2) |
| 9 | `signal_interpretation/tests/test_a_decision_signal_mapping.py` | 367 | группа A (14 тестов) |
| 10 | `signal_interpretation/tests/test_b_determinism_sha256.py` | 194 | группа B (6 тестов) |
| 11 | `signal_interpretation/tests/test_c_idempotency.py` | 128 | группа C (5 тестов) |
| 12 | `signal_interpretation/tests/test_d_reset_isolation.py` | 237 | группа D (6 тестов) |
| 13 | `signal_interpretation/tests/test_e_immutability_errors.py` | 358 | группа E (11 тестов) |
| 14 | `signal_interpretation/tests/test_f_ast_security.py` | 341 | группа F (8 тестов) |
| 15 | `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_1/README_H7_1.md` | — | архитектура и интерфейсы стадии |
| 16 | `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_1/IMPLEMENTATION_REPORT.md` | — | отчёт реализации |
| 17 | `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_1/TEST_RESULTS.md` | — | фактические результаты прогонов |
| 18 | `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_1/PREVIOUS_STAGES_IMMUTABILITY_REPORT.md` | — | SHA-256 сверка защищённой базы до/после |
| 19 | `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_1/TEST_RUN_INSTRUCTIONS.md` | — | команды запуска |
| 20 | `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_1/CHANGE_REPORT.md` | — | настоящий документ |
| 21 | `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_1/SHA256_MANIFEST.txt` | — | SHA-256 всех файлов поставки |

Изменённых/удалённых/перезаписанных существующих файлов: **0**.

## 2. Соответствие структуре ТЗ §19

ТЗ §19 задало структуру `signal_interpretation/`:
`__init__.py, interpreter.py, policy.py, model.py, journal.py,
errors.py, tests/` — состав поставки **совпадает дословно**;
дополнительных модулей сверх перечня ТЗ НЕТ. Внутри `tests/`
добавлены `conftest.py` (требование pytest для bootstrap/SHA-гейта;
прецедент conftest H.7.0) и `h71_test_fixtures.py` (тестовые фабрики;
прецедент h7_test_fixtures.py H.7.0).

## 3. Дополнительные модули — обоснование (ТЗ §19)

ROADMAP H.7.1 (H.6.2) перечислял минимальный состав «interpreter.py,
policy.py, errors.py». ТЗ H.7.1 §19 РАСШИРИЛО перечень до шести
модулей (добавлены model.py и journal.py) — реализация следует ТЗ:

* `model.py` — DC-5 SignalRecord вынесен в отдельный контрактный
  модуль (прецедент разделения контрактов на events.py/notices.py в
  принятом H.7.0); содержит identity-payload и fail-closed
  верификацию signal_sha256.
* `journal.py` — append-only журнал сигналов, обязательный ТЗ §10
  (6 публичных методов + закрытые kind записей + политика V-9=B);
  прецедент journal.py H.7.0.

## 4. Проектные решения в границах ТЗ (не отклонения)

1. **Floor-защита эпох** (S-3/N-14): interpret() отклоняет записи с
   stream_epoch ниже floor последнего RESET; apply_reset() отклоняет
   внеочередной RESET (stream_epoch_after ниже floor). Реализует
   требование ТЗ §8 «в пределах экземпляра и текущей эпохи» и §9
   «изоляцию RESET по экземплярам и эпохам»; прецедент
   _check_stale_epoch Reader'а H.7.0.
2. **Audit-only запись reset_repeat**: повтор того же RESET —
   идемпотентный no-op С фиксацией факта в журнале (прецедент
   повторного SuspensionNotice H.7.0: «идемпотентный no-op + факт в
   аудите»); управляющая запись не является SignalRecord и не входит
   в словарь signal_kind (ТЗ §10).
3. **Зеркало инвариантов сборки H.6** (P-25/J-04) для проверки
   «несовместимых статусов» (ТЗ §14 группа A): проверяются РОВНО
   инварианты, зафиксированные в принятом build_decision_result;
   полная матрица комбинаций — домен H.6, новых правил не изобретено.
4. **Гейт strength_basis=None при v1** на уровне модели: SignalRecord
   с не-None strength_basis и версией v1 не существует (ТЗ §4/§6 —
   «Не добавлять собственные расчёты силы сигнала»).
5. **processing_timestamp** на границе журнала (V-9=B): опциональная
   метка владельца в interpret()/apply_reset(); исключена из
   record_sha256/digest'ов; прецедент ReaderJournal H.7.0.
6. **Интерпретация(signal_kind) — lookup-функция interpret_decision()**
   публично экспортируется: единственная точка закрытого lookup'а,
   протестированная на неизвестных значениях (A-8).

## 5. Отклонения от ТЗ (полный перечень)

Отклонений от обязательных пунктов ТЗ H.7.1 НЕТ. Зафиксированные
особенности исполнения:

| # | Особенность | Классификация |
| --- | --- | --- |
| 1 | Эталонная пара Python «3.11.6 + 3.12.16» исполнена как «3.12.16 + 3.13.5»: бинарь 3.11.6 утерян при перезапуске окружения исполнителя (`python3.11: No such file or directory`; venv-остатки без бинаря). Все 6 наборов зелёные на ОБЕИХ доступных версиях | отклонение ОКРУЖЕНИЯ (не тестов); честно зафиксировано в TEST_RESULTS.md §1/§5 |
| 2 | Вторичный Python 3.13.5 потребовал установки pytest в user-site (PEP 668: `pip install --user --break-system-packages pytest`); на вычислительное ядро и результаты не влияет | инструментальная деталь окружения |
| 3 | InterpreterConfigError в v1 недостижима по построению (конструктор без аргументов; настроек нет) — класс реализован и экспортирован по ТЗ §13 как часть закрытой иерархии | следование ТЗ §13/§6 |

## 6. Проверки ZIP перед отправкой (ТЗ §19)

1. Список всех файлов архива — 21 файл (§1), точные относительные
   пути совпадают с ТЗ §19.
2. Отсутствие внешней wrapper-папки: корень архива =
   `signal_interpretation/…` и `01_DOCUMENTATION/…` (распаковка
   выполняется ПРЯМО в корень репозитория без ручного перемещения).
3. Отсутствие запрещённых файлов: без .env, токенов, ключей,
   секретов, пользовательских данных, виртуальных окружений,
   `__pycache__`, .pyc, рабочих журналов и baseline-снимков.
4. SHA256_MANIFEST.txt содержит SHA-256 всех файлов поставки и
   сверяется с фактическим содержимым архива перед сборкой (скрипт
   сборки перепроверяет каждый хеш).
5. Сам manifest содержит собственный SHA-256 в комментарии-заголовке
   (самореференция исключена — прецедент SHA256_MANIFEST.txt
   H.7.0/H.6.2).

## 7. Что НЕ сделано (явные не-цели)

* H.7.2 (Risk Gate), H.7.4 (Audit Ledger) и любые следующие стадии —
  НЕ начаты (ТЗ §20).
* Публичные API принятых компонентов не расширены; H.7.0 не изменён.
* Никаких загрузок на GitHub, commit, push — только ZIP в чат
  (ТЗ §19).

---

# ЦЕЛЕВАЯ КОРРЕКЦИЯ H.7.1.1 — Q7: EXIT_REJECTED / EXIT_INDETERMINATE

**Дата:** 2026-12-02. **Основание:** задание владельца «H.7.1.1
TARGETED CORRECTION». Обнаружен ОДИН дефект Signal Interpreter H.7.1;
остальное поведение стадии не затронуто.

## 8. Дефект и исправление

**Дефект.** `signal_interpretation/policy.py::check_status_consistency()`
для EXIT_REJECTED проверял только `exit_status == NOT_FIRED`. Принятый
H6 `decision_engine/decision_model.py::build_decision_result()`
дополнительно запрещает EXIT_REJECTED при наличии EXIT_INDETERMINATE в
`exit_part.reasons` (инвариант Q-7 [ФАКТ decision_model.py:
«EXIT_REJECTED недопустим при неопределённых правилах (Q-7:
INDETERMINATE не маскируется под EXIT_REJECTED)»]). DC-1 DecisionEvent
не повторяет эту внутреннюю проверку причин (перекрёстная сверка DC-1 —
только верхнеуровневые поля конверта [ФАКТ decision_stream/events.py]),
поэтому некорректный, но структурно допустимый DC-1 попадал в H.7.1 и
интерпретировался в NO_SIGNAL (воспроизведено контрольным прогоном до
исправления: `signal_kind = NO_SIGNAL`, `journal.count() == 1`,
`is_processed == True`).

**Исправление (fail-closed):**

1. `policy.py` — `check_status_consistency()` расширён опциональным
   параметром `exit_reasons` (по умолчанию `()` — совместимость с
   прежними прямыми вызовами по трём аргументам); для EXIT_REJECTED
   добавлена зеркальная проверка инварианта Q-7: наличие
   `REASON_CODE_EXIT_INDETERMINATE` (литерал принятого инварианта H.6,
   член закрытого словаря DECISION_REASON_CODES [ФАКТ]) в
   exit_part.reasons → `InterpreterStateError`. Вспомогательная
   функция `_exit_part_reason_codes()` извлекает коды причин из формы
   DecisionResult.as_dict() fail-closed: отсутствие/не-
   последовательность reasons → InterpreterStateError (полный result
   обязателен); элемент не Mapping / code не строка →
   InterpreterInputError (нарушение формы DecisionReason.as_dict()).
2. `interpreter.py` — точка вызова проверки (§3 механики 5.6) передаёт
   `exit_reasons=exit_part.get("reasons")` — причина недоступна
   политике иначе, чем из DC-1 result; изменения структуры
   interpret()/apply_reset()/RESET/идемпотентности/журнала НЕТ.

**Инвариант обязателен:** EXIT_REJECTED допустим ТОЛЬКО при
exit_part.status == NOT_FIRED И отсутствии EXIT_INDETERMINATE в
exit_part.reasons. Таблица соответствия сигналов НЕ изменена
(V-11: EXIT_REJECTED → NO_SIGNAL); EXIT_INDETERMINATE НЕ превращается
в NO_SIGNAL — противоречивый DC-1 отклоняется ЦЕЛИКОМ; семантика
DECISION_ERROR и V-12=A не изменена; при отказе: SignalRecord не
создаётся, реестр идемпотентности не изменяется, запись signal в
журнал не добавляется (отказ ДО мутаций — подтверждено тестом Q7-1).

## 9. Изменённые файлы коррекции (полный перечень)

| # | Файл | Строк (было → стало) | Изменение |
| --- | --- | --- | --- |
| 1 | `signal_interpretation/policy.py` | 222 → 299 | инвариант Q-7 в check_status_consistency(); константа REASON_CODE_EXIT_INDETERMINATE; вспомогательная _exit_part_reason_codes(); комментарии шапки |
| 2 | `signal_interpretation/interpreter.py` | 483 → 486 | передача exit_reasons в точке вызова проверки (см. §10 — отступление от перечня §5 задания) |
| 3 | `signal_interpretation/tests/test_a_decision_signal_mapping.py` | 367 → 545 | новые тесты Q7-1/Q7-2/Q7-3 (группа A: 14 → 17) |
| 4–9 | документация SAMSUNG_V4_STAGE_H7_1/ (README_H7_1, IMPLEMENTATION_REPORT, TEST_RESULTS, TEST_RUN_INSTRUCTIONS, PREVIOUS_STAGES_IMMUTABILITY_REPORT, CHANGE_REPORT) | — | обновлены в соответствии с фактическими изменениями |
| 10 | `SHA256_MANIFEST.txt` | — | пересчитан по фактическому содержимому поставки H.7.1.1 |

Остальные файлы пакета signal_interpretation/ НЕ изменены
(__init__.py 119, model.py 273, journal.py 171, errors.py 103,
conftest.py 122, h71_test_fixtures.py 223, тесты B–F без изменений).
Защищённые компоненты (decision_engine/, decision_stream/,
runtime_orchestration/, H.2, H.3, Stage A, документация H.6/H.7.0):
**0 изменений** (побитовая сверка 292 файлов —
PREVIOUS_STAGES_IMMUTABILITY_REPORT.md §6).

## 10. Отступление от перечня разрешённых путей задания (честно зафиксировано)

Перечень §5 задания H.7.1.1 разрешает policy.py, test_a и документацию.
Обязательный инвариант §2 задания («такой DC-1 должен быть отклонён
через InterpreterStateError; не должен создавать SignalRecord; не
должен изменять реестр идемпотентности; не должен добавлять запись
signal в журнал») достижим ТОЛЬКО при передаче причин exit-части из
DC-1 result в зеркальную проверку: политика — чистая функция и не имеет
доступа к DC-1, единственная точка вызова — interpreter.py §5.6. В
interpreter.py изменена ТОЛЬКО эта точка вызова (передан
`exit_reasons=exit_part.get("reasons")`; +3 строки с комментарием);
включён в поставку как необходимое исправление (§4 задания допускает
«необходимое исправление» за пределами RESET/идемпотентности/журнала —
те НЕ изменены). Альтернатива без этой строки делает инвариант §2
недостижимым (тест Q7-1 задания не проходил бы на распакованной
поставке).

## 11. Проверки коррекции (фактические прогоны, 2026-12-02)

| Набор | Python 3.12.16 / pytest 9.0.2 | Python 3.13.5 / pytest 9.2.0 |
| --- | --- | --- |
| signal_interpretation/tests | **53 passed** (0.65s) | **53 passed** (0.57s) |
| decision_stream/tests | **62 passed** (0.89s) | **62 passed** (0.73s) |
| decision_engine/tests | **180 passed** (11.55s) | **180 passed** (5.49s) |
| H.2 tests | **159 passed, 1 skipped** (0.88s) | **159 passed, 1 skipped** (0.74s) |
| H.3 tests | **150 passed** (1.58s) | **150 passed** (1.35s) |
| runtime_orchestration/tests | **85 passed** (0.95s) | **85 passed** (0.87s) |

Ни одного failed/error; результаты перенесены в TEST_RESULTS.md.
Детали команд и окружения — TEST_RESULTS.md §1/§3. ZIP: только
изменённые файлы коррекции (§9), без wrapper-папки, распаковка прямо в
корень репозитория; без .env/токенов/ключей/venv/временных файлов;
SHA256_MANIFEST.txt пересчитан и сверен перед сборкой. H.7.2/H.7.4 не
начаты.
