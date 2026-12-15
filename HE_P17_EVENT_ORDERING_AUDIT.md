# HE-P17 — EVENT ORDERING AUDIT (временная модель, §4)

**База:** ea4aff79. Метки: VERIFIED / CODE-VERIFIED / TEST-VERIFIED / MOCK-ONLY / NOT RUN / NOT PROVEN.

## 1. Владелец времени и порядка (единый)

- Время: SimulationClock (HE-1) — единственный владелец моделируемого времени; продвигается ТОЛЬКО event_time обрабатываемого события; назад — ClockBackwardAdvanceError; никаких системных часов (AST-тест test_safety). CODE-VERIFIED + TEST-VERIFIED.
- Порядок: единый ключ плана драйвера `(parse_event_time(event_time), figi)` (event_driver.py:439-447, ordering_rule в DeliveryReport); потоковая защита H.5 deterministic_stream_merge: G-1 внутрипоточный порядок безусловно (sequence_number, event_id), G-2 межпоточный детерминизм, G-3 без look-ahead. CODE-VERIFIED + TEST-VERIFIED (runtime_orchestration suite).
- Итог: единственный владелец времени/порядка существует; альтернативных «переупорядочивателей» нет (runtime получает события синглтон-батчами в нормативном порядке драйвера).

## 2. Матрица проверок временной модели

| Проверка | Контракт/поведение | Статус | Доказательство |
|---|---|---|---|
| Порядок поступления == порядок обработки | синглтон-батчи строго по плану | VERIFIED | DeliveryReport.events order; HE-P17 S02 |
| sequence | 1..N непрерывно внутри потока; внутренняя проверка нумерации источника | CODE-VERIFIED | bar_source.py:227-247 (fail-closed при несовпадении) |
| event timestamp | ISO-8601 UTC, parse_event_time H.3; равенство допустимо, назад — нет | VERIFIED | HE-1 хронология сохраняется из файла, не сортируется (data_source.py:954-970) |
| Границы эпох | stream_epoch явный; wiring отклоняет чужую эпоху | TEST-VERIFIED | HE-P17 S06 |
| Одинаковые timestamp, разные инструменты | tie-break лексикографический FIGI из ПРОВЕРЕННОЙ привязки | TEST-VERIFIED | HE3-T04 + HE-P17 S03 |
| Одинаковые timestamp, одинаковый инструмент | запрещено ИСТОЧНИКОМ: duplicate_event_time fail-closed в CSV-загрузке | VERIFIED | data_source.py:955-961; FI-1 |
| Запоздавшие события | назад запрещено на трёх уровнях: CSV (< previous), план (монотонность), Clock (backward) | VERIFIED | data_source.py:962-970; event_driver.py:448-461; clock.py:143-149 |
| Дубликаты события | повтор через sink → H3_REJECTED (EventSinkRuntimeRejectionError); ledger-дедуп (layer, record_sha256) | TEST-VERIFIED | HE-P17 S09; FI-6 |
| Пропуски sequence | невозможны у официального продюсера (1..N); TC-2: гэп сохраняется КАК ЕСТЬ — синтез/zero-fill запрещены; вход с нарушением порядка — typed refusal | TEST-VERIFIED | HE-P17 S10 |
| События вне допустимого порядка | план строится сортировкой КЛЮЧА (не «задним числом»): нарушение монотонности после сортировки = fail-closed | CODE-VERIFIED | event_driver.py:439-461 |

## 3. sequence_number < bound_event_sequence

- TC-2 HistoricalContextFactory: строгое `<` (не `<=`); бар текущего события и любые будущие — HistoricalContextLookaheadError (historical_context.py:478-485). TEST-VERIFIED (HE-P17 S04; exit_contracts suite HC-1..HC-8).
- Запрещённые практики — отсутствие подтверждено кодом и тестами:
  - подмешивание будущего: lookahead-отказ (S04);
  - сортировка задним числом: фабрика отказывает на входе с нарушением порядка (S10);
  - автозаполнение пропусков: гэп сохраняется (S10);
  - отсутствие данных → нули: INSUFFICIENT_HISTORY typed-статус, никакого zero-fill (S10/S18);
  - MARK_PRICE как цена исполнения: структурно исключено (EXECUTION_AUDIT §3; dictionaries: VALUATION_EXPOSURE_BASIS только MARK_PRICE для exposure, ReferencePrice «никогда не цена перехода»);
  - подмена sequence временной меткой: BoundEvent несёт РОВНО (event_id, sequence_number) — время в идентичность окна не входит (historical_context.py:230-255).

## 4. Adversarial-тесты временных границ (созданы/усилены в HE-P17)

| Тест | Сценарий |
|---|---|
| HE-P17 S03 | равные timestamps у двух инструментов — FIGI-порядок во всех группах |
| HE-P17 S04 | lookahead (seq == bound) → отказ; окно корректно для строгих предшественников |
| HE-P17 S10 | гэп sequence; обратный порядок входа; INSUFFICIENT_HISTORY |
| HE-P17 S06/S08 | чужая эпоха / подмена sequence bound event |
| FI-1 (evidence) | дубликат времени в CSV → duplicate_event_time |

## 5. Классификация обнаруженных поведений

Ни одно из проверенных поведений не является дефектом: все граничные случаи обрабатываются задокументированными контрактами (tie-break, равенство времени, INSUFFICIENT_HISTORY, dedup). Скрытой пересортировки/дозаполнения/маскировки не обнаружено (CODE-VERIFIED + TEST-VERIFIED).
