# HE-P17 — INTEGRATION TEST MATRIX (§9: 20 обязательных сценариев)

**Файлы:** historical_engine/tests/test_hep17_end_to_end_integration.py (S01–S20) + test_hep17_determinism.py (D1–D5). Все тесты — в suite historical_engine regression; результат: **25/25 PASS** (791 passed в наборе: 766 baseline + 25 новых).

Правило задания выполнено: тесты используют РЕАЛЬНЫЕ production-компоненты и реальные контракты; mocks — только инъекции внешних отказов (S12/S17, помечены в докстрингах); для каждого теста указана доказываемая интеграционная связь.

| # | Сценарий §9 | Тест | Доказываемая связь | Результат |
|---|---|---|---|---|
| 1 | Один корректный event проходит весь pipeline | S01 | Data→Delivery→Processing→audit-only Execution→Ledger→Result | PASS (TEST-VERIFIED) |
| 2 | Несколько событий в правильном порядке | S02 | план драйвера == порядок доставки; sequence 1..N по потокам | PASS |
| 3 | Одинаковый timestamp — контрактный sequence | S03 | tie-break лексикографический FIGI | PASS |
| 4 | Будущее событие не попадает в historical context | S04 | TC-2 строгое `<` (lookahead refusal) | PASS |
| 5 | Событие другого инструмента отклоняется | S05 | окно привязано к instrument_id запроса | PASS |
| 6 | Событие другой эпохи отклоняется | S06 | wiring STREAM_EPOCH_MISMATCH до провайдера | PASS |
| 7 | Подмена event ID обнаруживается | S07 | authenticity proof (id∉accepted) | PASS |
| 8 | Подмена sequence обнаруживается | S08 | (id, seq) == ровно одно принятое событие | PASS |
| 9 | Дубликат события не создаёт двойной результат | S09 | ledger dedup + sink H3_REJECTED | PASS |
| 10 | Пропуск sequence согласно контракту | S10 | гэп сохраняется; no sorting; INSUFFICIENT_HISTORY | PASS |
| 11 | Некорректный bound event → fail-closed | S11 | отказ до провайдера для (phantom, 42)/(real, 999) | PASS |
| 12 | Ошибка обработки не оставляет ложный успех | S12 | sink-отказ → STOPPED_DELIVERY_ERROR, 5/16 | PASS |
| 13 | VirtualFill связан с допустимым VirtualOrder | S13 | fill.order_sha256 == order.order_sha256 (реальный стек H7.5) | PASS |
| 14 | Повторный VirtualFill не создаёт двойного исполнения | S14 | fill-phase после APPLIED → пусто; ровно один fill_created | PASS |
| 15 | ExecutionPrice соблюдает OWNER_EXPLICIT | S15 | price_basis/price_source_policy/price==bar["open"]/без slippage | PASS |
| 16 | AuditRecord связан с фактическим исполнением | S16 | EXECUTION chain record_sha256 == journal; watermark; пустой повтор deliver | PASS |
| 17 | Ошибка записи Audit Ledger не маскируется | S17 | STOPPED_DELIVERY_ERROR + chain VERIFIED + finalize_audit отказ | PASS |
| 18 | Пустая история не превращается в фиктивные данные | S18 | empty_dataset отказ; пустое окно — явный typed статус | PASS |
| 19 | Два независимых запуска не влияют друг на друга | S19 | счётчики/chain равны; event-id множества не пересекаются | PASS |
| 20 | Полный pipeline сохраняет provenance | S20 | dataset_sha256→events→journals→chain→result (5 ступеней) | PASS |

Дополнительные тесты детерминизма (§10): D1 два прогона бит-в-бит; D2 разные каталоги; D3 перестановка spec-порядка; D4 пересбор result_sha256; D5 отсутствие wall-clock в business-результате. 5/5 PASS.

## Честные границы тестов

- S13–S15 исполняются на принятом тестовом стеке H7.5 (H75Stack, execution_enabled=True) — реальных production-исполнителей блоков в репозитории нет (известная граница HE-3-A1 §5); исторический вход в этот стек НЕ подключён (стадийная граница, см. ARCHITECTURE_MAP §3.2). Это MOCK-ONLY лишь частично: стек строит РЕАЛЬНЫЕ компоненты (не подмены), но конфигурация исполнения — тестовая.
- Исторический Context (TC-2) провижининг проверен на принятом Stage D wiring — в production pipeline он пока не подключён (H-P17-G01): связи «Event→Context→Processing» в живом контуре НЕ существует; доказана связь на контрактном уровне (TEST-VERIFIED, не production-integration).
- Не покрыто тестами HE-P17 (NOT RUN): реальные Windows-прогоны; реальные исторические данные пользователя (использованы синтетические CSV контеста); долговременный persistence-цикл H7.6 (собственный suite).

## Существующие интеграционные тесты (инвентаризация, §2)

- HE3-T01..T12 (test_he3_virtual_integration.py): сборка/активация/порядок/reject/ledger fail-closed/determinism HE3-T10 — реальные компоненты.
- HE-4 tests: сбор результата, cross-consistency, execution flag mismatch, AST-границы.
- Stage F1 suite: сертификация/parity/restore tampering — реальный runtime.
- glue Stage 3/Group J/h7_6 раунды: полная цепь с fills + Audit Ledger — реальные журналы.
