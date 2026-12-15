# HE-P17 — INTEGRATION TEST MATRIX (§9: 20 обязательных сценариев)

**ОБНОВЛЕНО R1 (EVIDENCE CORRECTION):** база поставки в main — `3d8b3e6f0db377e0f0c7a8ab97cf65651eb56c5c`; тесты S05–S08, S11, S18 усилены (точные typed-отказы, счётчик провайдера, provenance по значениям, тавтология S18 устранена, мёртвый код удалён) — детали: HE_P17_R1_TEST_QUALITY_AUDIT.md. Полный аудит 25 тестов — там же (Evidence type: REAL_INTEGRATION / PRODUCTION_COMPONENT / CONTRACT_ONLY; MOCK_ONLY = 0).

**Файлы:** historical_engine/tests/test_hep17_end_to_end_integration.py (S01–S20) + test_hep17_determinism.py (D1–D5). Все тесты — в suite historical_engine regression; результат после R1: **25/25 PASS** (набор historical_engine: 791 passed).

Правило задания выполнено: тесты используют РЕАЛЬНЫЕ production-компоненты и реальные контракты; mocks — только инъекции внешних отказов (S12/S17, помечены в докстрингах); счётчик провайдера (S06–S08/S11) — класс-наследник РЕАЛЬНОГО провайдера, не подмена; для каждого теста указана доказываемая интеграционная связь.

| # | Сценарий §9 | Тест | Доказываемая связь | Уровень | Evidence type | Результат |
|---|---|---|---|---|---|---|
| 1 | Один корректный event проходит весь pipeline | S01 | Data→Delivery→Processing→audit-only Execution→Ledger→Result | A | REAL_INTEGRATION | PASS (TEST-VERIFIED) |
| 2 | Несколько событий в правильном порядке | S02 | план драйвера == порядок доставки; sequence 1..N по потокам | A | REAL_INTEGRATION | PASS |
| 3 | Одинаковый timestamp — контрактный sequence | S03 | tie-break лексикографический FIGI | A | REAL_INTEGRATION | PASS |
| 4 | Будущее событие не попадает в historical context | S04 | TC-2 строгое `<` (lookahead refusal) | B | CONTRACT_ONLY | PASS |
| 5 | Событие другого инструмента отклоняется | S05 | окно привязано к instrument_id; РЕАЛЬНЫЙ HistoricalContext: identity/bound event/sequence-префикс/provenance баров ПО ЗНАЧЕНИЯМ (FIGI_A vs FIGI_B — разные ценовые уровни) | B | REAL_INTEGRATION (пара pipeline→wiring) | PASS (усилен R1) |
| 6 | Событие другой эпохи отклоняется | S06 | wiring typed refusal: HistoricalContextProvisioningError, reason==STREAM_EPOCH_MISMATCH, провайдер не вызван | B | REAL_INTEGRATION | PASS (усилен R1) |
| 7 | Подмена event ID обнаруживается | S07 | authenticity: typed BOUND_EVENT_NOT_FOUND, провайдер не вызван, outcome не существует | B | REAL_INTEGRATION | PASS (усилен R1) |
| 8 | Подмена sequence обнаруживается | S08 | ОБА направления: (реальный ID+чужой seq) и (чужой ID+seq исходного) → BOUND_EVENT_SEQUENCE_MISMATCH; провайдер не вызван | B | REAL_INTEGRATION | PASS (усилен R1) |
| 9 | Дубликат события не создаёт двойной результат | S09 | ledger dedup + sink H3_REJECTED | A/D | REAL_INTEGRATION | PASS |
| 10 | Пропуск sequence согласно контракту | S10 | гэп сохраняется; no sorting; INSUFFICIENT_HISTORY | B | CONTRACT_ONLY | PASS |
| 11 | Некорректный bound event → fail-closed | S11 | 6 ветвей с точными typed исходами: NOT_FOUND / SEQUENCE_MISMATCH / чужая epoch записи → провайдер ×1 → typed INVALID (SOURCE_PROVENANCE_INVALID), context None / INSTRUMENT_MISMATCH / 'empty_dataset' / =1–2; side-effect гейт | B | REAL_INTEGRATION | PASS (усилен R1) |
| 12 | Ошибка обработки не оставляет ложный успех | S12 | sink-отказ → STOPPED_DELIVERY_ERROR, 5/16 | A | REAL_INTEGRATION (инъекция на границе) | PASS |
| 13 | VirtualFill связан с допустимым VirtualOrder | S13 | fill.order_sha256 == order.order_sha256 (реальный стек H7.5, ОТДЕЛЬНЫЙ контур — G02) | C | PRODUCTION_COMPONENT (контур H7.5) | PASS |
| 14 | Повторный VirtualFill не создаёт двойного исполнения | S14 | fill-phase после APPLIED → пусто; ровно один fill_created | C | PRODUCTION_COMPONENT (контур H7.5) | PASS |
| 15 | ExecutionPrice соблюдает OWNER_EXPLICIT | S15 | price_basis/price_source_policy/без slippage | C | PRODUCTION_COMPONENT (контур H7.5) | PASS |
| 16 | AuditRecord связан с фактическим исполнением | S16 | EXECUTION chain record_sha256 == journal; watermark; пустой повтор deliver | D | REAL_INTEGRATION | PASS |
| 17 | Ошибка записи Audit Ledger не маскируется | S17 | STOPPED_DELIVERY_ERROR + chain VERIFIED + finalize_audit отказ | D | REAL_INTEGRATION (инъекция на границе) | PASS |
| 18 | Пустая история не превращается в фиктивные данные | S18 | 'empty_dataset' отказ; статус ИЗ КОНТРАКТА (None-порог → COMPLETE даже для пустой серии; заявленный порог → INSUFFICIENT_HISTORY + require_complete отказ); полный конверт поле-за-полем; bar(-1)/пустой event_id — typed отказы | B | REAL_INTEGRATION (источник) + CONTRACT_ONLY (TC-2) | PASS (исправлен R1 — была тавтология) |
| 19 | Два независимых запуска не влияют друг на друга | S19 | счётчики/chain равны; event-id множества не пересекаются | A/D | REAL_INTEGRATION | PASS |
| 20 | Полный pipeline сохраняет provenance | S20 | dataset_sha256→events→journals→chain→result (5 ступеней) | A/D | REAL_INTEGRATION | PASS |

Дополнительные тесты детерминизма (§10): D1 два прогона бит-в-бит; D2 разные каталоги; D3 перестановка spec-порядка; D4 пересбор result_sha256; D5 отсутствие wall-clock в business-результате. 5/5 PASS. Уровень D; Evidence type — REAL_INTEGRATION. Качество сравнения — HE_P17_DETERMINISM_REPORT.md §6 (категориальная разметка §13 R1).

## Честные границы тестов

- S13–S15 исполняются на принятом тестовом стеке H7.5 (H75Stack, execution_enabled=True) — реальных production-исполнителей блоков в репозитории нет (известная граница HE-3-A1 §5); исторический вход в этот стек НЕ подключён (стадийная граница, подтверждена R1 по коду — HE_P17_R1_G02_BOUNDARY.md; ARCHITECTURE_MAP §3.2). Это MOCK-ONLY лишь частично: стек строит РЕАЛЬНЫЕ компоненты (не подмены), но конфигурация исполнения — тестовая. Уровень C НЕ объединяется с LEVEL A в заявления о сквозном исполнении.
- Исторический Context (TC-2) провижининг проверен на принятом Stage D wiring — в production pipeline он пока не подключён (H-P17-G01, подтверждено R1 по коду — HE_P17_R1_G01_BOUNDARY.md): связи «Event→Context→Processing» в живом контуре НЕ существует; доказана связь на контрактном уровне (TEST-VERIFIED, не production-integration; LEVEL B).
- Не покрыто тестами HE-P17 (NOT RUN): реальные Windows-прогоны; реальные исторические данные пользователя (использованы синтетические CSV контеста); долговременный persistence-цикл H7.6 (собственный suite); Python 3.11 (интерпретатор недоступен).

## Существующие интеграционные тесты (инвентаризация, §2)

- HE3-T01..T12 (test_he3_virtual_integration.py): сборка/активация/порядок/reject/ledger fail-closed/determinism HE3-T10 — реальные компоненты.
- HE-4 tests: сбор результата, cross-consistency, execution flag mismatch, AST-границы.
- Stage F1 suite: сертификация/parity/restore tampering — реальный runtime.
- glue Stage 3/Group J/h7_6 раунды: полная цепь с fills + Audit Ledger — реальные журналы.
