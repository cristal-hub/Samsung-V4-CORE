# HE-P16 — STAGE F1 — CORRECTION 02 — PAYLOAD PARITY AUDIT

**Проверка выполнена на HEAD:** `237f82df03a3c8516d63807ad1766741adfdf70e`
(ветка `main`, origin; владелец закоммитил поставку Correction 01
коммитами `2b43e68` + `237f82d`).
**Baseline Correction 01:** `a747ab68dcf0587df845b9db629cc23011b76a26`
(исторический, не заменяется).
**Вердикт: РЕЗУЛЬТАТ A — payload parity ДОКАЗУЕМА и реализована**
(см. §6); вариант B (снятие заявления + gap) не потребовался.

---

## 1. Предмет аудита

В поставке Correction 01 функция `correlate_delivery_report()`
(`historical_engine/carrier_integration.py`) сравнивала записи
DeliveryReport с лентой сертификации ТОЛЬКО по полям идентичности:
`event_id`, `sequence_number`, `instrument_id`, `stream_epoch`,
`event_type`. Фактическое содержимое свечи OHLCV (`open`, `high`,
`low`, `close`, `volume`) НЕ сравнивалось, при этом документация
Correction 01 (комментарий в шапке `event_certification.py`: «расхождение
payload ловится пост-фактум сверкой с DeliveryReport»; формулировки
отчётов) создавала впечатление проверенного payload-паритета.

Задание Correction 02: доказать или снять утверждение о payload parity.
Запрещено выдавать сравнение метаданных за проверку OHLCV.

## 2. Трассировка реального пути события (статический аудит защищённых файлов)

| Шаг | Компонент (файл, строки) | Статус файла | Что происходит с содержимым |
|---|---|---|---|
| 1 | `runtime_orchestration/bar_source.py` (InMemoryBarSource) — штатный источник | защищён (Stage B/H.5) | События BAR_CLOSED собираются штатной сборкой `RuntimeEvent.from_mapping` — payload проходит строгую схему `{"bar": {open, high, low, close, volume}}` |
| 2 | `strategy_runtime/events.py:182-205, 351` (RuntimeEvent) | защищён (H.3) | `@dataclass(frozen=True)`; `payload=deep_freeze(dict(payload))` (validators.immutability.deep_freeze: каждый mapping → MappingProxyType, массив → FrozenList; запись в ЛЮБОЙ уровень → TypeError). Иммутабельность payload — ТЕХНИЧЕСКИ enforced контракт H.3, не соглашение |
| 3 | `historical_engine/event_driver.py:472-520` (`_stream_events`) | защищён (Stage D) | План: `bar = event.payload["bar"]`; `DeliveryRecord` получает `open=bar["open"] … volume=bar["volume"]` — RAW значения из payload ТОГО ЖЕ объекта события |
| 4 | `historical_engine/event_driver.py:557-609` (`run`) | защищён (Stage D) | В sink передаётся `(event,)` — РОВНО объект плана (`self._plan`); запись в отчёт (`DeliveryRecord`, шаг 4) добавляется ТОЛЬКО после подтверждения обработки runtime; OHLCV записи — из плановой записи того же объекта |
| 5 | `historical_engine/carrier_integration.py` (`CertifiedProgressionSink.__call__`) | Stage F1 (мой) | Батч передаётся в `self._event_loop.run(events)` БЕЗ изменений; на успешном исходе вызывается `carrier.observe_accepted(event=event, outcome=outcome)` — тот же объект |
| 6 | `runtime_orchestration/event_loop.py:198-260` (SequentialEventLoop.run) | защищён (H.5) | «обрабатывается НЕИЗМЕННЫЙ снимок батча»; `dispatcher.dispatch(event)` — объект передаётся как есть; мутаций нет |
| 7 | `runtime_orchestration/dispatcher.py:150-215` (EventDispatcher.dispatch) | защищён (H.5) | `target.process_event(event)` — объект как есть; `DispatchOutcome` строится из `EventProcessingResult` (R-6: значения принимаются, не пересчитываются); accepted+OK+kind="event" — контракт успешного принятия |
| 8 | `strategy_runtime/instance.py:458-535` (process_event) | защищён (H.3) | Читает `event.payload["bar"]` (`dict(...)` копия), коммитит через `with_committed_event` (deep_freeze копия), пишет trace-запись (payload в журнал НЕ входит — контракт H.3); отклонённое событие записи не оставляет; мутации payload невозможны (frozen) |
| 9 | `strategy_runtime/instance.py:494-500, 790-795` | защищён (H.3) | **Независимое свидетельство стороны runtime**: committed `RuntimeState` экземпляра хранит `last_bar = dict(event.payload["bar"])` последнего принятого BAR_CLOSED — доступно публично через `state_payload()` |

## 3. Ответы на вопросы задания

1. **Реальный путь события до `RuntimeInstance.process_event`:**
   план драйвера (шаг 3–4) → `CertifiedProgressionSink` →
   `SequentialEventLoop.run` → `EventDispatcher.dispatch` →
   `process_event` — ОДИН И ТОТ ЖЕ объект `RuntimeEvent` проходит все
   слои без копирования и мутаций (шаги 5–8); мутация невозможна
   технически (frozen dataclass + deep-frozen payload, шаг 2).
2. **Данные, доступные после успешной обработки:** (а) `DispatchOutcome`
   (accepted/kind/state_version_after/stream_epoch_after — identity,
   payload не несёт); (б) append-only `execution_trace` экземпляра
   (kind/event_id/event_type/sequence_number/event_time/source/
   stream_epoch/state_version_after — payload не входит); (в) committed
   `RuntimeState` экземпляра: `events_processed`, `last_event`,
   `last_bar` (= payload["bar"] последнего принятого BAR_CLOSED —
   СОДЕРЖАТЕЛЬНОЕ свидетельство), `last_price`; (г) сам объект события
   в руках sink'а/контура (frozen payload неизменен).
3. **Связка OHLCV принятого события с DeliveryRecord без предположений:**
   ВОЗМОЖНА. Запись отчёта снимает OHLCV из payload объекта плана (шаг 3)
   до доставки; sink после успешного исхода держит ТОТ ЖЕ объект; контур
   в `observe_accepted` снимает parity-наблюдение из payload ЭТОГО
   объекта ПОСЛЕ успешного `DispatchOutcome` и успешной сертификации.
   Связка «исход ↔ то же самое событие» доказана сертификацией по
   ПОЛНОМУ набору журнальных полей (event_certification.py, шаг 7
   шапки). Связка «запись отчёта ↔ объект плана» — прямая (один объект).
   Связка «наблюдение ↔ payload» — прямая (тот же frozen mapping).
   Равенство OHLCV записи и наблюдения проверяется корреляцией — и
   ИМЕННО ЭТО является проверяемым свойством: если бы payload мог
   измениться между построением плана и принятием, корреляция
   зафиксировала бы расхождение.
4. **DeliveryRecord — запись о подготовленном событии или о принятом?**
   Гибрид с честной семантикой: запись добавляется в отчёт ТОЛЬКО после
   подтверждённой обработки (event_driver.py шаг 4: «запись — ТОЛЬКО
   после подтверждения обработки»; `delivered_count` — «события,
   обработанные runtime БЕЗ отказа»), но её OHLCV сняты при построении
   плана. Поэтому сама по себе запись НЕ доказывает содержимое
   принятого события — доказательство даёт ЦЕПОЧКА: запись (план,
   тот же объект) + успешный исход + trace-match + наблюдение,
   снятое после исхода. До Correction 02 этой цепочки не было —
   заявление о parity было преждевременным (GAP-F1-C01-02, RESOLVED).
5. **Сравнение через существующие публичные API:** ДА — весь механизм
   построен на существующих публичных поверхностях:
   `RuntimeEvent.payload` (frozen контракт H.3),
   `validate_bar_payload` (публичный валидатор H.3),
   `DispatchOutcome`, `RuntimeInstance.execution_trace()`,
   `RuntimeInstance.state_payload()` (перекрёстное свидетельство
   `last_bar`), `DeliveryReport/DeliveryRecord` (контракт Stage D).
   Изменений Stage B/D/E, H.3, H.5 — НОЛЬ.
6. **Защищённые контракты:** не изменены; SHA-256 всех 26 защищённых
   файлов до и после совпадают (26 PASS / 0 FAIL / 0 SKIP,
   `HE_P16_STAGE_F1_CORRECTION_02_SHA256_MANIFEST.txt`).

## 4. Реализация (Correction 02; только Stage F1 файлы)

* `AcceptedBarParity` (`carrier_integration.py`) — иммутабельное
  наблюдение (`__slots__`, property, eq/hash/as_dict): event_id,
  sequence_number, open, high, low, close, volume — RAW значения
  payload (без округления/допусков/нормализации).
* `_accepted_bar_parity(event)` — захват ТОЛЬКО из payload события;
  защитная глубина: повторная проверка ШТАТНЫМ публичным валидатором
  H.3 `validate_bar_payload` + строгие числовые проверки (bool/NaN/
  ±Inf запрещены) → typed refusal `PARITY_PAYLOAD_INVALID`.
* `BarProgressionCarrierRuntime.observe_accepted` — наблюдение
  снимается ТОЛЬКО здесь: после успешного исхода и успешной
  сертификации, ДО advance; добавляется в ленту 1:1 с
  `certification_log` в том же транзакционном блоке коммита (частичных
  лент нет); `parity_log` — публичное read-only представление;
  сегментная семантика как у сертификатов (restore очищает).
* `correlate_delivery_report(..., parity_records=None)` — None ⇒
  `carrier.parity_log` (односегментный прогон); мульти-сегментный —
  явная конкатенация владельцем (симметрично сертификатам).
  Сравнение по каждой позиции: привязка наблюдения к сертификату
  (COVERAGE) + ВСЕ ПЯТЬ OHLCV-полей (типы: int/float, bool запрещён;
  конечность: NaN/±Inf запрещены; точное равенство значений) →
  `CORRELATION_PAYLOAD_MISMATCH` при любом расхождении. Сводка
  объявляет `payload_parity: "VERIFIED"` ТОЛЬКО после фактического
  выполнения всех сравнений.
* Словарь причин контура расширен ровно тремя кодами:
  `PARITY_PAYLOAD_INVALID`, `CORRELATION_PAYLOAD_MISMATCH`,
  `CORRELATION_PARITY_COVERAGE_MISMATCH` (22 → 25).

## 5. Честные границы parity

* **Граница доверия наследуется**: сертификация — контракт доверия, не
  криптография (L-3, F0-OD-B); parity-наблюдение наследует её —
  теоретически скоординированная подмена слоя контура не исключается
  криптографически. Технические ограничители: единственная точка
  захвата (observe_accepted), обязательность 1:1 с лентой
  сертификации, fail-closed при неполном покрытии, независимое
  свидетельство `last_bar` в состоянии экземпляра (проверяется
  тестами), impossibility мутирования payload (frozen).
* **Non-BAR события** не сертифицируются и не наблюдаются — parity
  покрывает ровно сертификационный объём producer'а (F0-OD-B,
  BAR_CLOSED); запись non-BAR в отчёте не участвует в parity (и не
  должна — OHLCV записи non-BAR события не значимы).
* **`DeliveryRecord` не несёт `runtime_instance_id`** (L-2) — поуровневая
  привязка к экземпляру доказывается в момент сертификации; на parity
  не влияет (наблюдение привязано к сертификату позиционно).
* **Сегментная семантика** (L-5): restore очищает ленту; владелец
  конкатенирует ленты сегментов; корреляция без явных наблюдений на
  восстановленном контуре — fail-closed (никакой подмены «пустая
  лента = пустая проверка»).
* **Missing/malformed payload** в реальной операции недостижимы
  (H.3 не собирает такое событие — доказано тестом); defensive-слой
  захвата тем не менее отказывает типизированно (`PARITY_PAYLOAD_
  INVALID`) — защита от нарушения контракта, не маскировка.

## 6. Вердикт

**РЕЗУЛЬТАТ A — payload parity доказуема и реализована.**
Реальный, проверяемый путь связи содержимого фактически принятого
события с DeliveryRecord существует через существующие публичные API;
реализация добавлена только в Stage F1 файлы (`carrier_integration.py`);
все пять OHLCV-полей сравниваются строго; отсутствующие, некорректные
и несовпадающие значения обрабатываются fail-closed; округления,
допуски и нормализация НЕ применяются; позитивные и негативные тесты
доказывают, что проверяется содержимое принятого события, а не два
источника с одинаковыми метаданными (см.
`HE_P16_STAGE_F1_CORRECTION_02_TEST_REPORT.md` §3).

Заявление Correction 01 о payload parity было преждевременным и
зарегистрировано как GAP-F1-C01-02 (RESOLVED — устранён настоящей
поставкой).
