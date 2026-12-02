# SAMSUNG V4 — STAGE H.7.0 / H.7.0.1
# README — DECISION STREAM READER (самостоятельный package decision_stream/)

**Дата:** 2026-12-02 (стадия H.7.0; целевые коррекции H.7.0.1 —
изоляция replay-источника и согласование документации V-9=B)
**Стадия:** H.7.0 — Decision Stream Reader — Implementation;
H.7.0.1 — Targeted Corrections (Replay Source Isolation & V-9
Documentation). Архитектура H.7.0 не расширяется; H.7.1 не
начинается.
**Архитектурная основа:** принятые H.6.2 + H.6.2.1 (пакет
`decision_stream/`, контракты DC-1…DC-4, DOWNSTREAM_ARCHITECTURE.md §4.1,
DATA_CONTRACTS.md §3–§6).
**Решения владельца (ОБЯЗАТЕЛЬНЫЕ, H.6.2.1, финальные — запрещено
переоткрывать):**

| Решение | Выбор | Смысл | Реализация в H.7.0 |
| --- | --- | --- | --- |
| **V-8** | **A** | Reader — отдельный самостоятельный package | `decision_stream/` — изолированный пакет, не подмодуль decision_engine |
| **V-9** | **B** | event time и processing timestamp — отдельные не-identity поля | `event_time` — verbatim из исходного события; `processing_timestamp` — метка владельца (или None), исключена из `record_sha256` и digest'ов; записи журнала H.6 поля не содержат — при replay метка НЕ восстанавливается из источника (см. §8) |
| **V-12** | **A** | DECISION_ERROR — в Audit; без автоматической приостановки компонентов | DC-1 выдаётся для DECISION_ERROR как обычного решения; семантика `DecisionStateError` H.6 не изменена |
| **V-11** | **ACCEPT** | Имена компонентов и Signal Dictionary утверждены | имена пакетов/классов соответствуют H.6.2 дословно |

## 1. Назначение

`decision_stream/` — инфраструктура ЧТЕНИЯ и ДОСТАВКИ результатов
Decision Engine H.6 downstream-слоям: типизированный, детерминированный
и идемпотентный поток DC-1…DC-4. Reader не является торговым
компонентом: сигналы, позиции, ордера и торговые решения не создаются
(NOT_TRADING_LOGIC / READ_ONLY / RESEARCH_ONLY / ONLY_FOR_DECISION_
INFRASTRUCTURE_PROOF).

## 2. Состав поставки

```
decision_stream/
    __init__.py     — публичный API, bootstrap, ограничители
    reader.py       — DecisionStreamReader: INLINE-потребление, journal
                      replay, идемпотентность, RESET, курсоры, привязки
    events.py       — DC-1 DecisionEvent (допустимое внутреннее
                      разделение модулей DC-1 на отдельный файл;
                      назначение — только DC-1: frozen dataclass,
                      as_dict(), закрытые наборы source и kind; ТЗ §2,
                      зафиксировано H.7.0.1 без изменения состава)
    notices.py      — DC-2 ResetNotice, DC-3 SuspensionNotice,
                      DC-4 DeliveryFailureNotice
    journal.py      — ReaderJournal: append-only журнал потребления
    errors.py       — закрытая иерархия ошибок Reader'а
    tests/          — независимая матрица H.7.0 (62 теста, группы A–H;
                      группа H добавлена H.7.0.1 — изоляция
                      replay-источника)
```

## 3. Два режима потребления (ТЗ §3)

* **A. INLINE consumption** — `consume()` принимает фактически
  обработанные данные: RuntimeEvent H.3, DispatchOutcome H.5,
  DecisionResult или None, публичный DecisionEngine H.6 и информацию о
  DecisionStateError (если возникла при вызове decide()). Reader НЕ
  вызывает decide() самостоятельно и НЕ запускает EventLoop.
* **B. Journal replay** — `replay()` / `replay_instance()` читают
  существующий DecisionJournal ТОЛЬКО через публичные методы
  `all_records()`, `journal_for(runtime_instance_id)`,
  `digest()` / `digest_for()`. Обращение к приватным полям H.5/H.6
  запрещено (проверяется тестом G-4).
* **Привязка replay-источника (H.7.0.1)** — первый вызов
  `replay()`/`replay_instance()` привязывает Reader к конкретному
  ОБЪЕКТУ DecisionJournal (сравнение ссылок `is`; НЕ digest, НЕ
  содержимое, НЕ длина — append-only журнал закономерно растёт). Все
  последующие вызовы обоих методов обязаны использовать тот же
  объект-источник: передача другого объекта журнала (в том числе
  той же длины или более длинного, равного по содержимому)
  отклоняется `ReaderInputError` ДО обработки, без продвижения
  курсоров и без записей в журнал Reader'а. Тот же продолжающий
  пополняться append-only журнал обрабатывается корректно;
  совместное использование `replay()` и `replay_instance()` для
  одного источника разрешено; привязка НЕ очищается RESET'ом
  отдельного экземпляра (состояние уровня Reader'а). Техническая
  идентичность объекта НЕ входит в хеши, контракты DC-1…DC-4 и
  записи журнала Reader'а (тесты H-1…H-7).

Оба режима формируют согласованные типизированные записи; повторное
чтение уже обработанных записей не создаёт повторных элементов (общие
реестры выданного + курсоры + отпечатки записей источника).

## 4. Выходные контракты (ТЗ §4)

| Контракт | Класс | Идемпотентность | Особенности |
| --- | --- | --- | --- |
| **DC-1** | `DecisionEvent` | `decision_sha256` | frozen dataclass; полный `result` (DecisionResult.as_dict()); `state_version_after` — ТОЛЬКО из DispatchOutcome; `source` = INLINE / JOURNAL |
| **DC-2** | `ResetNotice` | `(runtime_instance_id, stream_epoch_after)` | `trigger` ∈ {event, api}; event_id/sequence_number nullable только для api; повторная выдача одного RESET запрещена |
| **DC-3** | `SuspensionNotice` | `(runtime_instance_id, reason)` | `origin` ∈ {DECIDE_RAISED, STATE_FLAG}; повтор с той же причиной — no-op + аудит-факт; приостановка одного экземпляра не затрагивает остальные |
| **DC-4** | `DeliveryFailureNotice` | ключ (rid, event_id, seq, epoch, reason_code) | `reason_code` — закрытый словарь H.5 {OK, H3_REJECTED, NO_INSTANCE_FOR_KEY, NO_ACTIVE_TARGET, AMBIGUOUS_TARGET}; `runtime_instance_id` nullable (NO_INSTANCE_FOR_KEY) |

`cadence_not_selected` — отдельная штатная audit-only запись журнала
Reader'а (не сигнал, не решение, не торговое событие; отдельный
публичный тип сигнала не создаётся).

## 5. Публичный API

```
DecisionStreamReader(bindings={runtime_instance_id: instance/RunSpec/InstanceBinding})
    .consume(event, outcome, result, engine, decide_error=None, processing_timestamp=None)
    .replay(journal, processing_timestamp=None) / .replay_instance(journal, rid, ...)
      # первый вызов привязывает Reader к объекту-источнику (H.7.0.1):
      # последующие вызовы обязаны использовать тот же объект
    .journal → ReaderJournal: all_records()/journal_for()/digest()/digest_for()/count()
    .is_suspended(rid) / .suspension_reason(rid) / .reader_epoch(rid) / .epoch_floor(rid)
    .global_cursor() / .instance_cursor(rid) / .consumed_source_records()
    .source_digest(journal) / .reader_state_snapshot()
InstanceBinding(runtime_instance_id, instrument_id, execution_run_id)
DecisionEvent / ResetNotice / SuspensionNotice / DeliveryFailureNotice (frozen + as_dict())
ReaderError → ReaderConfigError / ReaderInputError / ReaderStateError / ReaderEvaluationError
```

## 6. Ошибки и fail-closed (ТЗ §9)

* `ReaderStateError` — расстройка потребления (повтор выданного
  решения, повтор RESET, повреждённая запись, запись старой эпохи) →
  ЛОКАЛЬНАЯ приостановка экземпляра Reader'а; снимается ТОЛЬКО
  обработкой ResetNotice этого экземпляра; НЕ маскируется в
  `ReaderEvaluationError`.
* `ReaderEvaluationError` — дефект сборки ОДНОГО элемента →
  audit-only запись `reader_evaluation_error`, обработка независимых
  последующих элементов продолжается (прецедент DECISION_ERROR).
* `ReaderInputError` — ошибка вызывающего кода; экземпляр не
  приостанавливается (прецедент DecisionInputError H.6).
* `ReaderConfigError` — ошибки привязок при конструировании.
* DECISION_ERROR остаётся обычным результатом Decision Engine
  (V-12=A): представим как DC-1, автоматической приостановки Reader'а
  или других слоёв не вызывает.

## 7. RESET и изоляция (ТЗ §6)

RESET очищает изменяемые реестры и курсоры ТОЛЬКО соответствующего
экземпляра, переводит Reader на новую эпоху (`reader_epoch` +1,
`epoch_floor` = stream_epoch_after), сохраняет append-only историю
(журнал, историю выданного) и не затрагивает соседние экземпляры.
Повторная выдача уже выданного решения — отказ с диагностикой и
локальной приостановкой соответствующего экземпляра Reader'а (не
команда на изменение DecisionEngine или H.3).

## 8. Время и детерминизм (ТЗ §7, V-9=B; уточнение H.7.0.1)

`event_time` — только из исходного события (verbatim). `processing_
timestamp` — отдельное не-identity поле на границе потребления: не
участвует в `decision_sha256`, identity, `record_sha256`, `digest()`
и `digest_for()`; не вычисляется внутри чистых вычислительных
операций; Reader не обращается к системным часам (AST-тесты
F-4/G-2).

**V-9=B — фактическая семантика при replay (уточнение H.7.0.1):**
записи журнала H.6 (DecisionJournal) поля `processing_timestamp` НЕ
содержат, поэтому при replay метка НЕ восстанавливается из
источника: в записях журнала Reader'а сохраняется ТОЛЬКО явно
переданная владельцем метка ДАННОГО вызова
`replay()`/`replay_instance()` либо `None`. Reader никогда не
генерирует системное время; исходная метка потребления не
выдаётся из H.6, поскольку источник её не хранит. Повторный replay
одного журнала при одинаковом входе даёт одинаковые записи,
порядок, identity и digest (тесты F-1/F-2).

## 9. Границы безопасности (ТЗ §10 — все пункты проверяются группой G)

Только Python Standard Library + публичные API принятых пакетов.
Запрещено и отсутствует: изменение decision_engine/ и runtime_
orchestration/; приватные поля принятых компонентов; lifecycle-вызовы
H.3/H.5; сигналы/позиции/ордера/торговые решения; сетевые, брокерские,
файловые и любые внешние I/O-операции; системное время в вычислительной
логике; сторонние зависимости; LIVE / sandbox execution / FORCE_TRADE.

## 10. Документы стадии

| Документ | Содержание |
| --- | --- |
| `IMPLEMENTATION_REPORT.md` | по-модульный отчёт реализации и соответствие решениям владельца |
| `TEST_RESULTS.md` | фактические прогоны: 62 теста H.7.0 (включая группу H H.7.0.1), регрессии H.2/H.3/H.5/H.6, AST-проверки |
| `PREVIOUS_STAGES_IMMUTABILITY_REPORT.md` | SHA-256 до/после защищённых компонентов (269 файлов) |
| `TEST_RUN_INSTRUCTIONS.md` | пошаговые команды запуска |
| `CHANGE_REPORT.md` | перечень созданных файлов и выполненных проверок |
| `SHA256_MANIFEST.txt` | SHA-256 всех файлов поставки |
