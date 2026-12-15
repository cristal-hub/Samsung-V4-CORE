# HE-P17 — DEFECT REGISTER (реестр дефектов и находок, §14)

**База:** ea4aff79. Классификация: CRITICAL / MAJOR / MINOR / INFO / GAP (архитектурная граница, не дефект кода). Разделение «дефекты интеграции» vs «дефекты контрактов» указано для каждой записи.

## 1. Найденные дефекты кода, препятствующие корректной работе движка

**НЕ ОБНАРУЖЕНО.** Все 25 новых интеграционных/детерминизм-тестов и все 7 инъекций отказов PASS; два полных regression-прогона 23/23 PASS бит-в-бит; protected 28/28. Критических нарушений временной корректности, идентичности событий, virtual execution или audit integrity не выявлено.

## 2. Реестр записей

| ID | Уровень | Класс | Сущность | Описание | Доказательство | Затронуто | Решение |
|---|---|---|---|---|---|---|---|
| H-P17-G01 | GAP (граница) | интеграция | exit_contracts TC-1..TC-4 + exit_glue wirings | Полное exit-семейство контекстов (HistoricalContext/PositionContext/StateDocument/ExitResult + providers + wirings) готово, SHA-pinned, 445+85 тестов, НО не подключено к production pipeline: ни один production-модуль не импортирует exit_glue/exit_contracts. Точка подключения спроектирована в F2 closure и ожидает owner-решений (F0-OD-A, OD-RT-1/3, Q-6). | grep 0 hits (composition.py, virtual_integration.py, runtime_orchestration/*); carrier_integration.py:177-179; F2 closure:3,85 | Исторический поток «Event→Historical Context→Processing» НЕ соединён в живом контуре | НЕ исправлялось (требует изменения защищённых composition.py/virtual_integration.py + owner-решений). Подготовлено техническое заключение: ARCHITECTURE_MAP §3.1 |
| H-P17-G02 | GAP (стадийная граница) | интеграция | virtual_integration.py EXECUTION_DISABLED | Полная fills-цепь (Order→Fill→VPM→Audit) достижима только через принятый тестовый стек H75Stack; исторический production-вход структурно зафиксирован на execution_enabled=False (стадия HE-3) | virtual_integration.py:160-163, 627-634; test hep12 TypeError; HE-P17 S01/S13 | «Virtual Positions/Fills» стадия потока задания — в историческом контуре audit-only | НЕ исправлялось: перевод в enabled — отдельное решение владельца (стадийный контракт HE-3 §7) |
| H-P17-G03 | GAP | интеграция | Stage F1 carrier contour | Контур сертификации/parity готов и тестирован, но не подключён к HE-3 composition (Q-3 owner decision) | carrier_integration.py (единственный импортёр event_certification); F3 closure:48 | Дополнительный слой доказательств payload-parity не активен в живом прогоне | НЕ исправлялось (owner decision Q-3) |
| H-P17-F07 | MINOR | интеграция (диагностика) | VirtualHistoryRunner.report | При отказе драйвера runner.report недоступен (runner._report присваивается только при успешном возврате driver.run()); честный DeliveryReport (STOPPED_*) финализирован внутри HistoricalEventDriver, наружу идёт типизированное исключение. Fail-closed семантика НЕ нарушена; это диагностическая доступность отчёта при отказе | TEST-VERIFIED (S17/FI-5: pytest.raises(VirtualIntegrationStateError) при runner.report... фактически код: runner.report raises «отчёт доступен только после run()») | Диагностика отказа | НЕ исправлялось: файл virtual_integration.py — protected (28-манифест); изменение требует owner-решения. Обход: исключение EventDriverDeliveryError несёт event_id/index/причину |
| H-P17-I01 | INFO | контракты | production block executors | Производственных BlockExecutor-реализаций в репозитории нет; HE-3 использует принятый каталог fixture-блоков H.3 (прецедент GATE-2). Контур доказан технически; торговая семантика блоков — вне поставки | virtual_integration.py:56-64; BLOCKER аудита HE-3-A1 §5 | Владелец | Известная граница; не дефект |
| H-P17-I02 | INFO | контракты | HE-4 profitability metrics | realized_pnl/win_rate/… = UNAVAILABLE/NOT_COLLECTED — нет ратифицированных определений/интерфейса завершённых сделок; не вычисляются и не изобретаются | results.py:239-257; факт прогонов | Владелец (ратификация метрик) | Честное NOT_COLLECTED, не дефект |
| H-P17-I03 | INFO | среда | Python 3.11 | Целевой интерпретатор задания 3.11 недоступен; все прогоны на 3.12.16 (фиксируется runner'ом). Проверка 3.11: NOT RUN | REGRESSION_REPORT §Python | — | Честно задокументировано |
| H-P17-I04 | INFO | среда | Windows | HE-P16 process lifecycle используется как инфраструктурная основа, но его Windows acceptance — NOT RUN (R1.4 PARTIAL); на HE-P17 не влияет (чистый Python/stdlib, без процессов в историческом контуре) | R1.4 FINAL_DELIVERY_REPORT §1 | — | Указано прямо |

## 3. Исправления, выполненные в HE-P17

Ни одного production-файла не изменялось и не требовалось: подтверждённых дефектов, исправимых без изменения защищённых контрактов/торговой логики, не обнаружено. Все изменения поставки = 2 НОВЫХ тестовых файла (allowed: новые тесты). Массовый рефакторинг/переписывание рабочих компонентов не выполнялись.

## 4. Фундаментальные архитектурные вопросы (отдельное решение владельца)

1. Подключение exit-семейства (G01) — этап F2: duck-typed wiring-параметр в composition.py + сборка в virtual_integration.py; альтернативы: (a) implement F2 как спроектировано, (b) оставить до exit-стадий. Риски: касание двух защищённых файлов; последствия: соединение «Historical Context» стадии потока.
2. Активация исполнения в историческом контуре (G02) — требует владельческого решения о стадии; все contracts уже готовы (доказано на стеке).
3. Подключение carrier-контура (G03) — Q-3 (дизайн-вопрос F2/F3).
