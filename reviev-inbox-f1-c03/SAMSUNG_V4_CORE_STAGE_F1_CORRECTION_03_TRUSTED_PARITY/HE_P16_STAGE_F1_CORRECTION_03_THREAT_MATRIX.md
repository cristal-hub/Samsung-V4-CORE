# HE-P16 STAGE F1 — CORRECTION 03 — THREAT MATRIX
## Матрица угроз и закрытых способов подмены parity-свидетельства

База: HEAD b9767608d2e960d94ebd41c0d22230d59da863f3. Реализация:
`historical_engine/carrier_integration.py` (Correction 03). Тесты:
`historical_engine/tests/test_stage_f1_correction03_trusted_parity.py`
(37 тестов). Модель доверия: `HE_P16_STAGE_F1_CORRECTION_03_TRUST_MODEL.md`.

Каждая строка: угроза → механизм защиты → reason code → закрывающий
тест. Верdict «VERIFIED» невозможен при срабатывании ЛЮБОЙ строки
(fail-closed: до строки сводки код не доходит).

## 1. Матрица

| # | Угроза (способ подмены) | Механизм защиты | Reason code | Тест |
| --- | --- | --- | --- | --- |
| T1 | Конструирование поддельного наблюдения через публичный конструктор (совпадающие event_id/sequence, произвольный OHLCV) | Закрытая сборка: конструктор требует приватный токен доверия; identity-проверка (свежий экземпляр приватного класса не принимается) | `PARITY_TRUST_TOKEN_INVALID` (TypeError при отсутствии токена) | `test_c03_public_construction_refused` |
| T2 | Присвоение публичного поля (observation.open = x) | Свойство без сеттера + охрана `__setattr__` | AttributeError | `test_c03_public_field_assignment_refused` (7 полей) |
| T3 | Присвоение внутреннего поля (_open = x) | Охрана `__setattr__` (отказ для ЛЮБОГО имени) | AttributeError | `test_c03_internal_field_assignment_refused` |
| T4 | Ин-плейс мутация ЛЮБОГО OHLCV-поля через `object.__setattr__` (обход охраны) | Пересчёт дайджеста самоподтверждения в корреляции: содержимое != записанному дайджесту | `PARITY_INTEGRITY_MISMATCH` | `test_c03_internal_ohlcv_mutation_detected_by_correlation` (5 полей) |
| T5 | Мутация/подмена backing storage, добавление атрибутов | `__slots__` без `__dict__`: vars() → TypeError, новый атрибут → AttributeError, удаление → AttributeError, несуществующий слот → AttributeError | AttributeError/TypeError | `test_c03_backing_storage_absent_and_new_attributes_refused` |
| T6 | Передача поддельного объекта (не AcceptedBarParity) через parity_records | Шаг 1 корреляции: isinstance-проверка до чтения содержимого | `CORRELATION_PARITY_COVERAGE_MISMATCH` | `test_c03_forged_foreign_object_via_parity_records_refused` |
| T7 | Объект правильного типа, ВСЕ идентификаторы согласованы с сертификатом, другой OHLCV (прямой дефект C02) | Самоподтверждение: дайджест покрывает OHLCV — подмена поля при согласованном provenance обнаруживается | `PARITY_INTEGRITY_MISMATCH` | `test_c03_right_type_with_matching_ids_but_wrong_ohlcv_detected` |
| T8 | Перестановка двух наблюдений ленты | Позиционное 1:1: event_id/sequence наблюдения != сертификату позиции | `CORRELATION_PARITY_COVERAGE_MISMATCH` | `test_c03_swap_two_observations_refused` |
| T9 | Дублирование наблюдения (лишний элемент) | Длина ленты != длине ленты сертификации | `CORRELATION_PARITY_COVERAGE_MISMATCH` | `test_c03_duplicated_observation_refused` |
| T10 | Удаление наблюдения (неполная лента) | Длина ленты != длине ленты сертификации («частичный parity» невозможен) | `CORRELATION_PARITY_COVERAGE_MISMATCH` | `test_c03_removed_observation_refused` |
| T11 | Подмена между РАЗНЫМИ инструментами | Provenance наблюдения (instrument_id) != сертификату позиции; (2d) != identity контура | `CORRELATION_PARITY_COVERAGE_MISMATCH` | `test_c03_cross_instrument_substitution_refused` |
| T12 | Подмена между РАЗНЫМИ stream_epoch | Provenance (stream_epoch) != сертификату позиции и != контуру | `CORRELATION_PARITY_COVERAGE_MISMATCH` | `test_c03_cross_stream_epoch_substitution_refused` (РЕАЛЬНЫЙ прогон эпохи 2) |
| T13 | Подмена между РАЗНЫМИ execution_run_id | Provenance (execution_run_id) != сертификату и != контуру; event_id детерминирован identity потока — не совпадает | `CORRELATION_PARITY_COVERAGE_MISMATCH` | `test_c03_cross_execution_run_substitution_refused` |
| T14 | Повторное использование наблюдения другого прогона на позиции ленты | То же, что T13 (как полная подмена лент, так и точечная замена позиции) | `CORRELATION_PARITY_COVERAGE_MISMATCH` | `test_c03_cross_execution_run_substitution_refused` |
| T15 | Подмена сериализованной формы после рестарта (любое поле) | `restore_trusted_parity`: пересчёт дайджеста по содержимому | `PARITY_RESTORE_INTEGRITY_MISMATCH` | `test_c03_restore_refuses_tampered_serialization` |
| T16 | Нарушение схемы сериализованной формы (версия, лишний/отсутствующий ключ, не-hex дайджест, не-Mapping, некорректные типы/значения) | Строгая валидация структуры: ровно ожидаемые ключи, версия схемы, типы, hex64, конечные числа, provenance-типы | `PARITY_RESTORE_SHAPE_INVALID` | `test_c03_restore_refuses_tampered_serialization`, `test_c03_restore_refuses_non_mapping_and_invalid_values` |
| T17 | Наблюдение с некорректным OHLCV (bool/NaN/±Inf/строка) | Дайджест некорректен для канонизации или не совпадает — typed refusal до сравнения значений | `PARITY_INTEGRITY_MISMATCH` | `test_c03_observation_with_invalid_ohlcv_refused` (5 значений) |
| T18 | Подмена ОДНОГО поля при сохранении ВСЕХ идентификаторов | Дайджест покрывает всё содержимое: подмена поля = несовпадение дайджеста | `PARITY_INTEGRITY_MISMATCH` | `test_c03_single_field_substitution_with_matching_ids_refused` |
| T19 | Подмена provenance-поля при сохранении OHLCV | Дайджест покрывает provenance | `PARITY_INTEGRITY_MISMATCH` | `test_c03_provenance_tampering_detected_even_with_matching_ohlcv` |
| T20 | Пустая лента при наличии сертификатов (подмена «пустая проверка») | Длина ленты != ленте сертификации | `CORRELATION_PARITY_COVERAGE_MISMATCH` | `test_c03_empty_tape_with_certificates_refused` |
| T21 | Подмена сертификатов чужого контура (согласованная с чужими наблюдениями лента) | Defense in depth (2d): provenance наблюдений сверяется с identity КОНТУРА (instance/run/instrument/epoch), а не только с сертификатами | `CORRELATION_PARITY_COVERAGE_MISMATCH` | покрывается T11–T14 (перекрёстные прогоны) |
| T22 | Наблюдение создано ДО принятия события (сертификация мимо runtime) | Порядок: фабрика вызывается ТОЛЬКО после успешного DispatchOutcome и успешной сертификации producer'а (trace-доказательство); отказное событие не создаёт ни сертификата, ни наблюдения | typed refusal до сборки | `test_c03_observation_exists_only_after_accepted_event` |

## 2. Остаточные границы (честно, НЕ уязвимости внутри модели)

| # | Граница | Основание |
| --- | --- | --- |
| R1 | Код, намеренно импортирующий приватные примитивы модуля (`_PARITY_TRUST_TOKEN`, `_accepted_bar_parity`, `_parity_integrity_sha256`), может собрать наблюдение вне доверенного пути | Та же честная граница, что у сертификации producer'а (event_certification.py, «ЧЕСТНАЯ ГРАНИЦА ДОВЕРИЯ»); защита определена в рамках ШТАТНОГО публичного API (ТЗ §8.F). Никакой криптографической гарантии не заявляется: дайджест — отпечаток самосогласованности содержимого, НЕ подпись |
| R2 | Полностью смоделированный контур (собственный runtime на собственных данных) производит подлинные свидетельства СВОЕГО прогона | Свойство системы: parity доказывает «OHLCV отчёта == payload принятого события», а не честность данных (последняя — HE-1 dataset_sha256) |
| R3 | Окно между коммитом экземпляра и коммитом контура неатомарно | Решение владельца OD-F1-C01-01 (вариант A, ACCEPTED); обнаружение — fail-closed строгого restore; Correction 03 решение не меняет |
| R4 | Дайджест `integrity_sha256` детерминирован и не содержит секрета — восстановим любым кодом, который знает алгоритм | Следствие R1; компенсация: корреляция сверяет наблюдение с СЕРТИФИКАТОМ позиции и КОНТУРОМ по всем шести provenance-полям и с записью отчёта по содержимому — согласованное подделывание ВСЕХ артефактов эквивалентно R2 (полная симуляция) |

## 3. Инвариант вердикта

`payload_parity="VERIFIED"` возвращается ТОЛЬКО при одновременном
выполнении для КАЖДОЙ позиции: (1) тип наблюдения AcceptedBarParity;
(2) доверенное происхождение (токен); (3) самоподтверждение
(пересчитанный дайджест == записанному); (4) полное provenance ==
сертификату позиции (6 полей); (5) provenance == identity контура;
(6) все пять OHLCV == записи DeliveryReport (строгое равенство,
конечные числа, bool запрещён). Любое нарушение — typed refusal из
закрытого словаря CARRIER_INTEGRATION_REASON_CODES; VERIFIED при
подмене любого из перечисленных способов недостижим (доказано тестами
T1–T22).
