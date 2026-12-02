# SAMSUNG V4 — STAGE H.7.1
# IMPLEMENTATION REPORT — SIGNAL INTERPRETER

**Дата:** 2026-12-02.
**Статус:** реализация завершена; все обязательные группы тестов
(A–F) PASSED; регрессия H.7.0/H.6/H.2/H.3/H.5 соответствует эталонам;
изменений защищённых компонентов нет.
**База поставки:** репозиторий `Samsung-V4-CORE`, ветка `main`,
состояние = принятый H.6.2.1 + принятая H.7.0 (с целевыми коррекциями
H.7.0.1 — replay source isolation + V-9 documentation, поставка
SAMSUNG_V4_STAGE_H7_0_1_TARGETED_CORRECTIONS.zip).

## 1. Что реализовано

Самостоятельный пакет `signal_interpretation/` (V-11=ACCEPT): DC-1
DecisionEvent (decision_stream H.7.0) → DC-5 SignalRecord по
неизменяемой политике `signal_interpretation_policy_v1`; обработка
DC-2 ResetNotice; идемпотентность по `decision_sha256` с изоляцией по
`runtime_instance_id` и эпохам; append-only журнал сигналов с
canonical SHA-256; закрытая иерархия ошибок; fail-closed поведение.

| Модуль | Строк | Содержание |
| --- | --- | --- |
| `signal_interpretation/__init__.py` | 119 | публичный API (`__all__`, 33 символа), bootstrap принятых путей, ограничители |
| `signal_interpretation/policy.py` | 299 | INTERPRETATION_POLICY_VERSION; ЗАКРЫТАЯ таблица DECISION_TO_SIGNAL_KIND (6 ключей = принятый enum DecisionKind); SIGNAL_KIND_VALUES (4 значения, V-11); закрытые наборы ENTRY_STATUS_VALUES/EXIT_STATUS_VALUES [ФАКТ H.6]; REASON_CODE_EXIT_INDETERMINATE (член закрытого словаря причин H.6); POLICY_V1_RULES (10 правил); interpret_decision(); check_status_consistency() — зеркало инвариантов build_decision_result (P-25/J-04 и Q-7 — коррекция H.7.1.1) |
| `signal_interpretation/model.py` | 273 | DC-5 SignalRecord (18 полей, frozen dataclass + as_dict()); IDENTITY_PAYLOAD_FIELDS (17 полей); identity_payload(); fail-closed верификация signal_sha256 в __post_init__; гейт strength_basis=None при v1 |
| `signal_interpretation/interpreter.py` | 486 | SignalInterpreter: interpret() (DC-1 → DC-5), apply_reset() (DC-2), is_processed()/signal_for()/epoch_floor()/state_snapshot(); реестры по runtime_instance_id; floor-защита S-3; передача причин exit-части в зеркало Q-7 (коррекция H.7.1.1); изоляция дефекта сборки (audit-only диагностика) |
| `signal_interpretation/journal.py` | 171 | SignalJournal: append-only; закрытые kind {signal, reset, reset_repeat, interpreter_evaluation_error}; AUDIT_ONLY_RECORD_KINDS; all_records/journal_for/count/count_for/digest/digest_for; V-9=B (processing_timestamp вне identity) |
| `signal_interpretation/errors.py` | 103 | InterpreterError / InterpreterConfigError / InterpreterInputError / InterpreterStateError / InterpreterEvaluationError |
| **Итого код** | **1451** | 6 модулей |
| tests/ (7 файлов) | 2148 | conftest.py + h71_test_fixtures.py + 53 теста групп A–F (вкл. коррекцию H.7.1.1) |

## 2. Ключевые проектные решения (в границах ТЗ)

1. **Источники ключей закрытых словарей** — только принятый код:
   таксономия Q-6 и статусы частей импортируются из
   `decision_engine.decision_model` (DecisionKind, EntryPartStatus,
   ExitPartStatus) — это «проверка закрытой таксономии, действительно
   требуемая публичным API» (ТЗ §3); локальные копии словарей
   отсутствуют. signal_kind — только значения, утверждённые V-11.
2. **Согласованность decision ↔ статусы частей** (ТЗ §11
   «несовместимые статусы»; DC-5 «нарушение соответствия kind ↔
   decision — INTERPRETER_STATE_ERROR»): зеркалируются РОВНО
   зафиксированные инварианты сборки build_decision_result H.6
   [ФАКТ, decision_model.py]: DECISION_ERROR не сосуществует с entry
   PASSED / exit FIRED; ENTRY_CANDIDATE требует entry PASSED и
   запрещает exit FIRED; ENTRY_REJECTED требует BLOCKED;
   EXIT_CANDIDATE требует FIRED; EXIT_REJECTED требует NOT_FIRED И
   ЗАПРЕЩАЕТ EXIT_INDETERMINATE в exit_part.reasons (инвариант Q-7,
   зеркальная проверка добавлена коррекцией H.7.1.1 — DC-1 не
   повторяет внутреннюю проверку причин H.6);
   NO_DECISION не допускает entry PASSED + exit FIRED/NOT_FIRED.
   Полная матрица комбинаций — домен H.6; новых правил не изобретено.
3. **Эпохи** — «в пределах экземпляра и текущей эпохи» (ТЗ §8)
   реализовано floor-защитой: apply_reset() фиксирует
   `stream_epoch_after` как floor экземпляра; interpret() отклоняет
   записи с `stream_epoch < floor` (InterpreterStateError). Прецедент
   — `_check_stale_epoch` Reader'а H.7.0; требование S-3/N-14.
   RESET с stream_epoch_after ниже floor — внеочередной →
   InterpreterStateError.
4. **Повтор RESET** — идемпотентный no-op + audit-only запись
   `reset_repeat` (прецедент повторного SuspensionNotice H.7.0:
   «идемпотентный no-op + фиксация факта в аудите»). Повторный RESET
   НЕ очищает реестр повторно — решение, обработанное между
   повторами, остаётся обработанным (тест D-3).
5. **strength_basis** — при политике v1 модель ОТКЛОНЯЕТ не-None
   значение (ТЗ §4 «в версии v1 всегда равен None»; §6 правило 10
   зеркально). Гейт реализован в SignalRecord.__post_init__ —
   собственные расчёты силы сигнала невозможны даже прямым
   конструированием.
6. **Конструктор SignalInterpreter без аргументов** — никаких
   настраиваемых торговых параметров (ТЗ §6); проверяется AST-тестом
   F-8 через inspect.signature.
7. **processing_timestamp** — опциональный параметр interpret()/
   apply_reset(), метка ВЛАДЕЛЬЦА (непустая строка или None), хранится
   в записях журнала, исключена из record_sha256 и digest'ов (V-9=B;
   прецедент ReaderJournal H.7.0). Interpreter системные часы не
   читает. В DC-5 временных полей нет вовсе.
8. **InterpreterEvaluationError** — зеркальный прецедент
   ReaderEvaluationError H.7.0 (unhashable-запись): повреждённая
   вложенная структура result (entry_part/exit_part не Mapping)
   изолируется диагностической audit-only записью
   `interpreter_evaluation_error`, обработка независимых последующих
   элементов продолжается; неожиданные исключения сборки перехватываются
   с сохранением цепочки (raise … from exc — без маскирования).
9. **Отсутствие приостановки** (V-12=A): InterpreterStateError НЕ
   приостанавливает экземпляр Interpreter'а — повтор решения/старая
   эпоха/противоречие статусов не меняют состояние, последующие
   независимые решения обрабатываются; семантика приостановки
   H.6/H.7.0 (DecisionStateError → DC-3) сохранена без изменений.
10. **Словарь reason codes** — не вводится: причина ошибки
    определяется КЛАССОМ закрытой иерархии (ТЗ §13: «Не использовать
    свободные строки … если вводится закрытый словарь — он должен
    быть явно объявлен и протестирован»; новый словарь не требуется).

## 3. Механика interpret() (порядок проверок — все отказы ДО мутаций)

```
interpret(event, processing_timestamp=None):
  1. type(event) is DecisionEvent          → InterpreterInputError
  2. processing_timestamp (V-9=B метка)    → InterpreterInputError
  3. stream_epoch < floor экземпляра       → InterpreterStateError (S-3)
  4. decision_sha256 в реестре экземпляра  → InterpreterStateError (§8)
  5. сборка SignalRecord (без мутаций):
     5.1 согласованность конверта DC-1 ↔ result (11 полей; зеркало
         перекрёстной проверки Reader'а; защита глубины) → StateError
     5.2 entry_part/exit_part присутствуют (полный result обязателен)
         → StateError; не Mapping → EvaluationError + audit-диагностика
     5.3 статусы в закрытых наборах → InterpreterInputError
     5.4 score/threshold присутствуют → StateError; конечные числа
         или None → InterpreterInputError
     5.5 interpret_decision(decision) — закрытый lookup → InputError
     5.6 check_status_consistency(decision, статусы,
         exit_reasons=exit_part["reasons"]) → StateError (зеркало
         P-25/J-04 и Q-7; отсутствие/непроверяемость reasons при
         EXIT_REJECTED — StateError, нарушение формы элементов —
         InputError; коррекция H.7.1.1)
     5.7 identity-payload (17 полей) → signal_sha256 (canonical_sha256)
     5.8 SignalRecord(**payload) — __post_init__ повторно верифицирует
         формат, закрытые словари, sha-соответствие
  6. мутации: реестр экземпляра ← decision_sha256 → SignalRecord;
     журнал ← kind="signal" (payload = as_dict())
```

apply_reset(notice): тип DC-2 → InputError; stream_epoch_after <
floor → StateError (внеочередной); ключ (rid, stream_epoch_after)
уже применён → no-op + audit `reset_repeat`; иначе: очистка реестра
ТОЛЬКО rid, floor = stream_epoch_after, audit `reset` (payload:
notice.as_dict() + cleared_decisions).

## 4. Соответствие обязательным пунктам ТЗ H.7.1

| Пункт ТЗ | Реализация | Проверка |
| --- | --- | --- |
| §4 DC-5 поля/типы | model.py (18 полей) | A-11/A-12, E-1…E-6 |
| §4 родословная без пересчёта | verbatim-перенос из DC-1 | A-11 |
| §4 score/threshold без изменений | verbatim-перенос из result | A-11/A-12, B-4 |
| §4 strength_basis = None (v1) | гейт в __post_init__ | E-6b |
| §5 таблица 6→4 | DECISION_TO_SIGNAL_KIND из DecisionKind | A-1…A-7, F-8 |
| §5 DECISION_ERROR → ERROR_SIGNAL | строка таблицы + V-12=A | A-6 |
| §5 неизвестный decision | interpret_decision fail-closed | A-8 |
| §5 несовместимые статусы | закрытые наборы + зеркало P-25 и Q-7 | A-9, A-9b, Q7-1…Q7-3 |
| §6 политика v1 без параметров | module-константы; конструктор без аргументов | F-8, README §4 |
| §7 sha от всех полей, без времени | identity_payload (17 полей), V-9=B | B-1…B-5 |
| §8 идемпотентность decision_sha256 | реестр по rid | C-1…C-5 |
| §8 изоляция экземпляров | Dict[rid, …] | C-3, D-5, D-6 |
| §9 RESET по экземпляру/эпохе | apply_reset + floor | D-1…D-4 |
| §9 повтор RESET идемпотентен | no-op + reset_repeat | D-3 |
| §10 журнал и его API | SignalJournal (6 методов ТЗ) | E-2/E-3, B-6 |
| §10 управляющие записи отдельно | закрытые kind, AUDIT_ONLY_RECORD_KINDS | F-8, D-2/D-3 |
| §11 иммутабельность/валидация | frozen + deep_freeze + fail-closed | E-1…E-5 |
| §12 DECISION_ERROR → ERROR_SIGNAL, без приостановки | таблица + отсутствие suspension | A-6, E-8c |
| §13 иерархия ошибок | errors.py (5 классов) | группа E |
| §14 матрица A–F | 53 теста (A-17/B-6/C-5/D-6/E-11/F-8) | TEST_RESULTS.md |
| §15 запрещённая функциональность | AST-гейты | F-1…F-7 |
| §16 защищённые компоненты | ноль изменений | PREVIOUS_STAGES_IMMUTABILITY_REPORT.md |
| §19 ZIP без wrapper | корневые signal_interpretation/, 01_DOCUMENTATION/… | CHANGE_REPORT §7 |

## 5. Известные ограничения

* H.7.1 НЕ потребляет DC-3 SuspensionNotice/DC-4 DeliveryFailureNotice
  (вне ТЗ §1–§10; SAFETY_AND_STATE_MODEL.md §5: при приостановке
  экземпляр rid не получает решений — Interpreter реагирует только на
  фактически переданные DC-1/DC-2).
* «Сигнальный поток» Interpreter'а не содержит event_time: DC-1 не
  несёт event_time [ФАКТ decision_stream/events.py] — поле не
  синтезируется (V-9=B: отсутствие поля — отсутствие подмены).
* InterpreterConfiguration v1 не содержит настроек вовсе; класс
  InterpreterConfigError зарезервирован будущими версионированными
  расширениями (в v1 недостижим по построению).
* Полная матрица согласованности decision ↔ статусы частей — домен
  H.6; Interpreter зеркалирует только инварианты, зафиксированные в
  принятом build_decision_result (см. §2.2).
* Python 3.11.6 в среде исполнения недоступен (бинарный
  интерпретатор утерян при перезапуске окружения; venv-остатки без
  бинаря) — эталонная пара «3.11.6 + 3.12.16» исполнена как
  «3.12.16 + 3.13.5»; фактические команды и счётчики —
  TEST_RESULTS.md.

## 6. Целевая коррекция H.7.1.1 (Q7) — 2026-12-02

Задание владельца «H.7.1.1 TARGETED CORRECTION» исправило ОДИН дефект:
`check_status_consistency()` не проверял причины exit-части, поэтому
структурно допустимый DC-1 с decision=EXIT_REJECTED,
exit_part.status=NOT_FIRED и EXIT_INDETERMINATE в
exit_part.reasons (принятый H6 build_decision_result такую комбинацию
запрещает — [ФАКТ decision_model.py]) интерпретировался в NO_SIGNAL.

После коррекции:

* EXIT_REJECTED допустим ТОЛЬКО при exit_part.status == NOT_FIRED И
  отсутствии EXIT_INDETERMINATE в exit_part.reasons; нарушение —
  InterpreterStateError ДО сборки SignalRecord (реестр, журнал,
  состояние без мутаций; V-12=A — последующие независимые решения
  обрабатываются).
* Механика §3 (пункт 5.6) передаёт exit_part.reasons в зеркало;
  отсутствие/не-последовательность reasons при EXIT_REJECTED →
  StateError (полный DecisionResult.as_dict() обязателен); элемент
  не Mapping / code не строка → InputError (форма
  DecisionReason.as_dict()). Для остальных решений причины не
  используются — поведение не изменено.
* Таблица соответствия V-11, семантика DECISION_ERROR/V-12=A, RESET,
  идемпотентность, структура журнала НЕ изменены. Новых торговых
  правил/порогов/параметров нет.
* Тесты: Q7-1 (отрицательный + mixed-вариант + fail-closed
  непроверяемых причин + прямой вызов политики), Q7-2 (корректный
  EXIT_REJECTED → NO_SIGNAL), Q7-3 (независимость после отказа).
  Группа A: 14 → 17; итого матрица: 50 → 53.
* Фактические прогоны после коррекции — TEST_RESULTS.md (53/62/180/
  159+1skip/150/85 — обе версии Python); защищённая база — 292 файла,
  0 изменений (PREVIOUS_STAGES_IMMUTABILITY_REPORT.md §6).
