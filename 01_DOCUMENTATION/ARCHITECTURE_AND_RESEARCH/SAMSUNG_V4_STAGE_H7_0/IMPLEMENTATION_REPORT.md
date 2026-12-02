# SAMSUNG V4 — STAGE H.7.0 / H.7.0.1
# IMPLEMENTATION REPORT — DECISION STREAM READER

**Дата:** 2026-12-02 (стадия H.7.0; раздел 5 — целевые коррекции
H.7.0.1)
**Область:** самостоятельный package `decision_stream/` (V-8=A); контракты
DC-1…DC-4; INLINE-потребление и journal replay; идемпотентность; RESET;
SuspensionNotice; append-only аудит; fail-closed. H.7.0.1 — только
целевые коррекции (изоляция replay-источника; согласование документации
V-9=B); архитектура не расширяется, H.7.1 не начинается.
**Запрещённые изменения:** не выполнены ни одного — decision_engine/,
runtime_orchestration/, H.2, H.3, H.5, H.6.0.2, H.6.1.3, H.6.2/H.6.2.1
не изменены (см. PREVIOUS_STAGES_IMMUTABILITY_REPORT.md, повторная
верификация H.7.0.1 — 269 файлов).

## 1. Реализованные модули

### 1.1. `decision_stream/errors.py`

Закрытая иерархия (зеркало P-23 decision_engine/errors.py):

* `ReaderError(Exception)` — базовая;
* `ReaderConfigError` — ошибки конфигурации ПРИ КОНСТРУИРОВАНИИ
  (неизвестная форма привязки, конфликтующие привязки одного
  runtime_instance_id, расхождение ключа и identity);
* `ReaderInputError` — некорректный вход consume()/replay() (не тот
  тип, неизвестная привязка, недопустимый reason_code вне закрытого
  словаря H.5, несогласованный вызов result+decide_error); НЕ
  приостанавливает экземпляр (прецедент DecisionInputError H.6);
* `ReaderStateError` — расстройка состояния потребления; ЛОКАЛЬНАЯ
  приостановка экземпляра Reader'а; снимается только ResetNotice;
* `ReaderEvaluationError` — дефект сборки ОДНОГО элемента; изоляция на
  уровне элемента (audit-only запись `reader_evaluation_error`),
  обработка независимых последующих элементов продолжается.

StateError НЕ маскируется как EvaluationError (запрет ТЗ §9; проверено
тестами E-7a/E-7b — `type(exc) is ReaderStateError`).

### 1.2. `decision_stream/events.py` — DC-1 DecisionEvent

Допустимое внутреннее разделение DC-1 на отдельный файл (ТЗ §2;
состав зафиксирован H.7.0.1 без изменения): модуль содержит ТОЛЬКО
DC-1 DecisionEvent (frozen dataclass + `as_dict()`) и закрытые наборы
`source` (INLINE/JOURNAL) и kind решения; все объекты deep-frozen
(прецедент H.2 validators/immutability.py). Поля — ровно по ТЗ §4:
`decision_sha256` (первичный ключ идемпотентности),
`runtime_instance_id`,
`execution_run_id`, `instrument_id`, `event_id`, `event_type`,
`sequence_number`, `stream_epoch`, `state_version_after`, `decision`,
`result` (полный DecisionResult.as_dict()), `decision_config_sha256`,
`source` ∈ {INLINE, JOURNAL}.

* `state_version_after` берётся ИСКЛЮЧИТЕЛЬНО из DispatchOutcome —
  Reader не вычисляет и не подменяет (P-20).
* Форматные нарушения (пустые строки, не-hex64, таксономия Q-6,
  недопустимый source) → `ReaderInputError`.
* Перекрёстная сверка конверта и `result.*` (11 полей) → расхождение —
  `ReaderStateError` (зеркало P-23: частично согласованный конверт не
  существует).
* `processing_timestamp` НЕ входит в DC-1 (V-9=B).

### 1.3. `decision_stream/notices.py` — DC-2 / DC-3 / DC-4

* **DC-2 ResetNotice**: trigger ∈ {event, api} [ФАКТ ResetSignal];
  для trigger="event" проверяется `stream_epoch_after ==
  stream_epoch + 1` [ФАКТ — та же проверка в H.6 decision_engine.py];
  event_id/sequence_number nullable ТОЛЬКО для api.
* **DC-3 SuspensionNotice**: origin ∈ {DECIDE_RAISED, STATE_FLAG};
  reason — строка из DecisionState H.6; event_id/stream_epoch nullable
  только парой.
* **DC-4 DeliveryFailureNotice**: reason_code — ЗАКРЫТЫЙ словарь H.5
  (единый источник — `decision_engine.decision_journal.
  H5_DELIVERY_REASON_CODES`; локальных копий словаря нет); поля
  event_id/event_type/sequence_number/stream_epoch — nullable только
  полной четвёркой; runtime_instance_id nullable (NO_INSTANCE_FOR_KEY
  [ФАКТ dispatcher.py]).

### 1.4. `decision_stream/journal.py` — ReaderJournal

Append-only журнал потребления: неизменяемые deep-frozen записи;
детерминированный порядок (порядок обработки потока); `record_sha256`
= canonical_sha256 identity-части записи (record_index/kind/source/
runtime_instance_id/event_time/payload); `digest()` и `digest_for()`
по identity-частям БЕЗ processing_timestamp (V-9=B); RESET журнал не
очищает; закрытый набор kind: decision/reset/suspension/
delivery_failure + audit-only: cadence_not_selected,
suspension_observation, reader_evaluation_error.

### 1.5. `decision_stream/reader.py` — DecisionStreamReader

* **Привязки владельца (ТЗ §5)**: нормализация трёх форм — объект
  экземпляра (публичные runtime_instance_id/instrument_id/
  execution_run_id), `InstanceBinding`, RunSpec H.5 (без instrument_id
  → сервисные записи отклоняются с диагностикой). Конфликт привязок
  одного ключа → `ReaderConfigError`; расхождение ключа и identity →
  `ReaderConfigError`; неизвестная привязка → `ReaderInputError`
  (fail-closed, «молча пропустить неизвестную привязку запрещено»).
* **INLINE-ветвление**: не-accepted → DC-4 (проверка закрытого словаря
  H.5); kind="reset" → DC-2 (не блокируется приостановкой Reader'а —
  зеркало семантики H.6, сброс выполняется до проверки приостановки);
  kind="event" → решение DC-1 / приостановка DC-3 (decide_error
  DecisionStateError → DECIDE_RAISED; result=None +
  engine.state.is_suspended() → STATE_FLAG) / cadence audit-only
  (существование сервисной записи H.6 проверяется через публичный
  journal_for — fail-closed).
* **Идемпотентность (ТЗ §6)**: реестры выданного по
  decision_sha256 / (rid, stream_epoch_after) / причина приостановки /
  ключи delivery_failure / ключи cadence; append-only ИСТОРИЯ
  (_issued_history, _reset_history) — переживает RESET и используется
  для распознавания «уже обработанного» при переключении режимов.
* **Курсоры**: глобальный (all_records()-путь) и по экземпляру
  (journal_for-путь, очищается RESET'ом экземпляра и восстанавливается
  лениво по отпечаткам обработанных записей источника).
* **Replay**: `replay()` (публичный all_records(), записи
  delivery_failure без rid доступны только здесь) и `replay_instance()`
  (публичный journal_for()). Каждая запись источника обрабатывается
  ровно один раз по отпечатку canonical_sha256. Повреждённая запись →
  ReaderStateError, курсор не продвигается (fail-closed, возобновление
  после устранения причины).
* **Привязка replay-источника (H.7.0.1, ТЗ §1)**: первый вызов
  `replay()`/`replay_instance()` привязывает Reader к конкретному
  ОБЪЕКТУ DecisionJournal (`_replay_source`, сравнение ссылок `is`);
  все последующие вызовы обоих методов обязаны использовать тот же
  объект-источник — другой объект отклоняется `ReaderInputError` ДО
  обработки, без продвижения курсоров и без записей в журнал Reader'а
  (в т.ч. другой объект той же длины, равный по содержимому, или
  более длинный). Механизм — идентичность объекта Python, НЕ digest/
  содержимое/длина (append-only журнал закономерно растёт; digest не
  является идентификатором источника). Техническая идентичность
  объекта НЕ входит в хеши, DC-1…DC-4 и записи журнала Reader'а
  (в снимке состояния — только булев факт `replay_source_bound`).
  Привязка — состояние уровня Reader'а: RESET отдельного экземпляра
  её НЕ очищает; совместное использование `replay()` и
  `replay_instance()` для одного источника разрешено. Защита
  «журнал короче курсора» сохранена как глубинная (defense-in-depth).
* **RESET Reader'а**: очистка изменяемых реестров/курсоров ТОЛЬКО
  экземпляра; reader_epoch+1; epoch_floor=stream_epoch_after; защита от
  записей старой эпохи (прецедент OutOfOrderEvent H.3/N-14); append-only
  история и журнал сохраняются.
* **Изоляция дефектов одного элемента**: ReaderEvaluationError →
  диагностическая audit-only запись (payload: phase, rid, error_class,
  detail), поток продолжается; перехват НЕ включает StateError/Input/
  Config (маскирование запрещено).

### 1.6. `decision_stream/__init__.py`

Публичный API (`__all__`, 30 символов), bootstrap принятых путей
(прецедент decision_engine/__init__.py), ограничители
NOT_TRADING_LOGIC / READ_ONLY / RESEARCH_ONLY /
ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / VIRTUAL_EXECUTION_ONLY,
`__version__ = "1.0.0"`.

## 2. Соответствие решениям владельца

| Решение | Где реализовано | Подтверждающие тесты |
| --- | --- | --- |
| V-8=A | отдельный package `decision_stream/`, обратные импорты отсутствуют (G-5) | G-5, G-8 |
| V-9=B | processing_timestamp исключён из record_sha256/digest; event_time verbatim; системные часы не используются; при replay метка НЕ восстанавливается из H.6 (поле в DecisionJournal отсутствует [ФАКТ decision_journal.py]) — только метка владельца данного вызова или None | F-1…F-4 |
| V-12=A | DC-1 для DECISION_ERROR без приостановки; семантика DecisionStateError не изменена | E-5, E-6 |
| V-11=ACCEPT | имена decision_stream/DecisionStreamReader/DC-классов дословно по H.6.2 | G-8 |

## 3. Коррекция в ходе стадии (обнаружена группой E)

В `reader.py` исходный вариант `sorted(bindings.items())` при
конфликтующих привязках одного ключа вызывал `TypeError` (сравнение
неупорядочиваемых объектов-экземпляров) ДО срабатывания защитной
проверки неоднозначности. Исправлено на сортировку по ключу
(`key=lambda item: item[0]`) — защитная проверка теперь доходит до
`ReaderConfigError`. Изменение в пределах поставляемого пакета
`decision_stream/`; защищённые компоненты не затронуты. Подтверждено
тестом E-2.

## 4. Целевые коррекции H.7.0.1

**4.1. Блокер — привязка Replay к источнику (ТЗ H.7.0.1 §1).**
Методы `replay()`/`replay_instance()` использовали числовые курсоры
без проверки идентичности источника (защита «журнал короче курсора»
не ловила подмену журналом той же или большей длины). Реализована
fail-closed привязка `_bind_replay_source(journal)` (reader.py):

* первый вызов `replay()`/`replay_instance()` привязывает Reader к
  конкретному ОБЪЕКТУ DecisionJournal;
* все последующие вызовы обоих методов обязаны использовать тот же
  объект-источник; другой объект → диагностический `ReaderInputError`
  («источник replay не совпадает с привязанным объектом
  DecisionJournal…») ДО обработки, без продвижения курсоров и без
  записей в журнал Reader'а;
* механизм — идентичность объекта Python (`is`); полный digest НЕ
  используется как идентификатор источника (append-only журнал
  закономерно растёт); техническая идентичность объекта не входит в
  хеши и выходные контракты (в `reader_state_snapshot()` — только
  булев факт `replay_source_bound`);
* тот же продолжающий пополняться append-only журнал обрабатывается
  корректно; совместное использование `replay()`/`replay_instance()`
  для одного источника разрешено; RESET отдельного экземпляра
  привязку НЕ очищает; приватные поля H.6 не используются, изменения
  H.6 отсутствуют.

Обязательные тесты H-1…H-6 (ТЗ H.7.0.1 §2) + H-7 (привязка переживает
RESET) — группа H, `decision_stream/tests/test_h_replay_source_binding.py`
(раздел 5 TEST_RESULTS.md).

**4.2. Согласование документации V-9=B (ТЗ H.7.0.1 §3).** Фактический
DecisionJournal H.6 не содержит `processing_timestamp`
([ФАКТ decision_journal.py] — grep по пакету: 0 вхождений). Из
README (§8), IMPLEMENTATION_REPORT (§2, §4.2), TEST_RESULTS и шапки
`reader.py` удалены формулировки вида «при replay метка сохраняется
из исходной записи»: при replay метка НЕ восстанавливается из
источника — в записях журнала Reader'а сохраняется ТОЛЬКО явно
переданная владельцем метка ДАННОГО вызова либо `None`; Reader никогда
не генерирует системное время; `processing_timestamp` остаётся
не-identity полем и не влияет на `record_sha256`, `digest()` и
`digest_for()`. Решение владельца V-9=B сохранено без изменения.

**4.3. Не изменено (ТЗ H.7.0.1 §4):** DC-1…DC-4 (поля/порядок/типы),
закрытые таксономии, семантика DECISION_ERROR / DecisionStateError /
RESET, `decision_engine/`, `runtime_orchestration/`, H.2/H.3/H.5/H.6,
документация принятых предыдущих стадий; торговая логика/сигналы/
позиции/ордера не добавлены; H.7.1 не начинается; `events.py`
сохранён как допустимое внутреннее разделение DC-1 (назначение
отражено в README §2 и IMPLEMENTATION_REPORT §1.2).

## 5. Инструменты контроля

* SHA-гейт conftest H.7.0 (прецедент conftest H.3/H.5/H.6): якорь
  `strategy_definitions/model.py` = `41da2575…0871090` — тесты
  запрещено запускать на изменённом H.2.
* Baseline-скрипт `h70_baseline_capture.py` — SHA-256 до/после
  защищённых корней (см. PREVIOUS_STAGES_IMMUTABILITY_REPORT.md).
* Группа G — AST-сканы 6 пакетных модулей (8 тестов).
