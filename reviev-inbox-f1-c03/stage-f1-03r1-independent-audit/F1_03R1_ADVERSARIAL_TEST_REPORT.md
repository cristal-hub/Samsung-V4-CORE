# F1_03R1_ADVERSARIAL_TEST_REPORT.md
# STAGE F1 — CORRECTION 03R1 — НЕЗАВИСИМЫЙ ADVERSARIAL-ОТЧЁТ

Набор: `work/adversarial/test_independent_audit_03r1.py` + `conftest.py`
(созданы аудитором ВНЕ репозитория и вне поставляемых тестов;
поставка не редактировалась). Прогон: Python 3.12.16, pytest 9.0.2,
изолированная копия HEAD `0bba1d59` + наложенная review-поставка 03R1.

ИТОГ: **41 кейс, 41 PASSED, 0 FAILED. BYPASS в заявленном scope: 0.**
Обнаружена 1 остаточная граница вне scope (G-01, MEDIUM) — зафиксирована
как находка AUD-IND-01, НЕ является обходом заявленных гарантий 03R1.

## Методология

* Все атаки через ШТАТНУЮ публичную границу `observe_accepted`;
  подмена событий — штатным `RuntimeEvent.from_mapping` H.3
  (валидное событие, сохраняющая OHLC-геометрию и payload-схемы).
* Свидетельство runtime — РЕАЛЬНАЯ обработка
  `SequentialEventLoop.run → EventDispatcher → RuntimeInstance.process_event`,
  настоящий `DispatchOutcome` (кроме двух явных [SYNTHETIC-OUTCOME] кейсов
  D01/D02, где исход не существует по построению — событие не доставлялось).
* КАЖДЫЙ негатив проверяет: (1) typed refusal (тип исключения + reason
  code + имя поля в сообщении), (2) ПОЛНУЮ неизменность состояния:
  `state_sha256`, лента сертификации (as_jsonable), лента parity
  (as_dict), sha256 документа прогрессии + progression_count, sha256
  состояния экземпляра H.3, last_event и events_processed — сравнение
  содержимого/digest, не длины.
* Окно атаки: runtime реально обработал событие, контур ещё не наблюдал
  (реальная DispatchOutcome в руках вызывающего).

## A. Подмена каждого поля отдельно (10 кейсов)

| ID | Сценарий | Слой отказа | Reason code | Результат |
|---|---|---|---|---|
| A01 | non-BAR: только event_type (→SESSION_STARTED) | witness | PARITY_RUNTIME_WITNESS_MISMATCH / 'event_type' | REFUSED |
| A02 | non-BAR: только event_time | witness | PARITY_RUNTIME_WITNESS_MISMATCH / 'event_time' | REFUSED |
| A03 | non-BAR: только source | witness | PARITY_RUNTIME_WITNESS_MISMATCH / 'source' | REFUSED |
| A04 | non-BAR: только event_id | witness | PARITY_RUNTIME_WITNESS_MISMATCH / 'event_id' | REFUSED |
| A05 | non-BAR: только sequence_number (→3) | контур (слой 1) | CONTOUR_SEQUENCE_CONTINUITY_MISMATCH | REFUSED |
| A06 | BAR: только event_id | сертификация | EventCertificationError / TRACE_RECORD_NOT_FOUND | REFUSED |
| A07 | BAR: только sequence_number (→3) | контур | CONTOUR_SEQUENCE_CONTINUITY_MISMATCH | REFUSED |
| A08 | BAR: только event_time | сертификация | TRACE_RECORD_NOT_FOUND | REFUSED |
| A09 | BAR: только event_type (→MARKET_DATA_UPDATE) | witness | PARITY_RUNTIME_WITNESS_MISMATCH / 'event_type' | REFUSED |
| A10 | BAR: только OHLCV close (геометрия сохранена) | witness | PARITY_RUNTIME_WITNESS_MISMATCH / 'close' | REFUSED |

Слоестая защита работает как заявлено: trace-поля BAR перехватывает
сертификация, payload — witness, курсор — слой непрерывности контура;
для non-BAR witness — единственный payload-side слой и он отказывает
по КАЖДОМУ из пяти полей. Состояние побитово неизменно во всех 10.

## B. Комбинированные подмены (5 кейсов)

| ID | Сценарий | Reason code | Результат |
|---|---|---|---|
| B01 | event_type + source | PARITY_RUNTIME_WITNESS_MISMATCH | REFUSED |
| B02 | event_time + source | PARITY_RUNTIME_WITNESS_MISMATCH | REFUSED |
| B03 | event_id + event_type | PARITY_RUNTIME_WITNESS_MISMATCH | REFUSED |
| B04 | все поля, кроме sequence_number | PARITY_RUNTIME_WITNESS_MISMATCH | REFUSED |
| B05 | все поля, кроме event_id (вкл. seq) | CONTOUR_SEQUENCE_CONTINUITY_MISMATCH | REFUSED |

## C. Позитивные контроли (5 кейсов)

| ID | Сценарий | Результат |
|---|---|---|
| C01 | Реальный прогон 2 баров через sink | certificate/parity по 1 на бар; progression_count=2; значения parity == payload бара |
| C02 | Реальный non-BAR observe | None возвращён; курсор 2; ленты НЕ расширены; прогрессия не сдвинулась |
| C03 | Смешанный поток бар/market/бар/market (реальные времена) | курсор 4; cert=2, parity=2; witness проходит по всем событиям |
| C04 | Жизненный цикл сессии STARTED→бар→ENDED | session_open True→False; коммит корректен |
| C05 | Разрешённое восстановление: снапшоты пары на точке 2, окно на 3, рестарт (экземпляр ПЕРВЫМ), повторная доставка 3, продолжение до 6 | Паритет рестарта: state_sha256 и документ == непрерывному эталону; лента сертификации [3,4,5,6] |

Позитивы доказывают: усиление witness'а не «зажимает» легитимный путь.

## D. Fail-closed (13 кейсов)

| ID | Сценарий | Reason code | Результат |
|---|---|---|---|
| D01 | Свежий экземпляр (last_event=None), событие не обрабатывалось [SYNTHETIC-OUTCOME] | PARITY_RUNTIME_WITNESS_MISMATCH / 'last_event' | REFUSED |
| D02 | Свежий экземпляр + BAR (не обрабатывался) [SYNTHETIC-OUTCOME] | TRACE_RECORD_NOT_FOUND (сертификация) | REFUSED |
| D03 | last_event без поля 'source' [fault-injection реального RuntimeState] | PARITY_RUNTIME_WITNESS_MISMATCH / 'source' | REFUSED |
| D04 | sequence_number в last_event — строка "2" [fault-injection] | PARITY_RUNTIME_WITNESS_MISMATCH | REFUSED |
| D05 | last_event=None при существующем state [fault-injection] | PARITY_RUNTIME_WITNESS_MISMATCH | REFUSED |
| D06 | last_event — список (не Mapping) [fault-injection] | PARITY_RUNTIME_WITNESS_MISMATCH | REFUSED |
| D07 | Курсор runtime впереди: observe события 2 после коммита 3 (настоящий outcome 2) | PARITY_RUNTIME_WITNESS_MISMATCH | REFUSED |
| D07b | events_processed=3 при last_event события 2 [fault-injection] | PARITY_RUNTIME_WITNESS_MISMATCH / 'events_processed' | REFUSED |
| D08 | Повторное observe закоммиченного события (дубликат через loop) | SINK_OUTCOME_SHAPE_INVALID (не-accepted H3_REJECTED) | REFUSED |
| D09 | Повторная попытка observe после отказа (дважды) | PARITY_RUNTIME_WITNESS_MISMATCH оба раза | REFUSED |
| D10 | Отказанный outcome (gap → H3_REJECTED) | SINK_OUTCOME_SHAPE_INVALID | REFUSED |
| D11 | DispatchOutcome kind="reset" (accepted=True) | CONTOUR_RESET_NOT_SUPPORTED | REFUSED |
| D12 | Реальный reset() экземпляра, затем observe | typed refusal; скрытого догоняющего продвижения НЕТ | REFUSED |

## E. Сохранность состояния

Реализовано в КАЖДОМ негативе через `contour_state()`/`assert_unchanged()`:
полный словарь (carrier state_sha256, cert log as_jsonable, parity log
as_dict, sha256 документа прогрессии + progression_count, instance
state_sha256, last_event, events_processed) до/после — побитово
идентичен во всех 28 негативных кейсах. Digest/byte-level, не длина.
Дополнительно F06: прямая перезапись 5 защищённых атрибутов carrier —
AttributeError на каждом, состояние неизменно.

## F. BAR-регрессия (6 кейсов)

| ID | Сценарий | Результат |
|---|---|---|
| F01 | Полная подмена OHLCV (сдвиг всех значений, геометрия валидна) | REFUSED (witness last_bar) |
| F02 | Подмена только high | REFUSED / 'high' |
| F03 | Чужой сертификат: outcome бара 3 при observe бара 2 | REFUSED (TRACE_RECORD_NOT_FOUND) |
| F04 | Прямое конструирование AcceptedBarParity без токена / с чужим токеном | REFUSED PARITY_TRUST_TOKEN_INVALID (2 варианта) |
| F05 | Корреляция без настоящего DELIVERED-отчёта | REFUSED typed; журнал/сертификаты не изменены |
| F06 | Охрана защищённых атрибутов carrier (11 полей, проверены 5 ключевых) | AttributeError; ленты неизменны |

## G. Остаточные границы (независимая проверка за пределами scope)

| ID | Сценарий | Результат | Интерпретация |
|---|---|---|---|
| G01 | non-BAR: подмена ТОЛЬКО payload (price 123.5→999.0) при идентичных 5 журнальных полях и курсоре | witness ПРОПУСКАЕТ; carrier коммитит last_price=999.0, экземпляр H.3 хранит 123.5 | **НОВЫЙ остаточный зазор** (AUD-IND-01, MEDIUM): H.3 не хранит payload non-BAR в state → witness связывает только журнальные поля. Защищённые активы (журналы/сертификаты/прогрессия) не затронуты; потребителей last_price в контуре нет |
| G02 | Та же атака на BAR_CLOSED (volume+1) | REFUSED (witness last_bar) | Асимметрия подтверждена: BAR-payload защищён |

## Сопоставление с red-team поставки (65 кейсов)

Дневной GLM заявил 65 кейсов (56 DETECTED / 8 CONTROL_OK / 1 DOCUMENTED /
0 BYPASS). Мой независимый набор (41 кейс) покрывает все кейсы
03R1-специфики RT-58…RT-65 собственными реализациями и получил
идентичные вердикты (typed refusal по тем же полям/кодав; CONTROL_OK —
C-серия; DOCUMENTED-граница RT-26 соответствует G-01/GAP-F1-C03R-02
для BAR-домена). Ноль BYPASS в заявленном scope подтверждён.
Отчёт поставки честно помечает внутренний red-team как выполненный тем
же исполнителем — настоящая независимая проверка это закрывает.
