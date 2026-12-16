
S A M S U N G - V 4 - C O R E   ·   S T A G E   F   ·   T A S K   0 1
Разведка Historical
Engine и техническая
спецификация этапа F
Stage F: Historical Engine Integration & Parity Validation — архитектура, точки интеграции, риски, план шагов, parity-матрица и критерии приёмки
Репозиторий: cristal-hub/Samsung-V4-CORE (main)
Базовый коммит: 6e3c53956b3db3b2cad1c2a98c59a1c9966f2d73
Baseline Stage E: полный Windows Regression #5 — 23/23 suite PASS
Режим: READ ONLY · RESEARCH ONLY · VIRTUAL EXECUTION ONLY
Дата подготовки: 16 декабря 2026 г.

SAMSUNG-V4-CORE                                        Stage F · Task 01 · Спецификация v1.0
 
СОДЕРЖАНИЕ
1. Резюме для владельца	1
2. Методология разведки и границы	2
2.1. Источники и ограничения метода	2
2.2. Что исследовано	3
2.3. Что сознательно не входило в разведку	3
3. Базовое состояние (baseline)	3
3.1. Состояние git и рабочей копии	3
3.2. Регрессия и coverage	4
3.3. Терминологический словарь (устранение коллизий имён)	4
4. Результат 1. Карта текущей архитектуры Historical Engine	4
4.1. Три банды и их связи	4
4.2. Ядро пакета historical_engine	5
4.3. Композиционный корень HE-3 (точка интеграции)	7
4.4. Контур F1 (сертификация и носитель прогрессии)	8
4.5. Контракты контекста (exit_contracts + exit_glue)	8
4.6. Защитные механизмы (сводка)	9
5. Результат 2. Файлы и компоненты, участвующие в интеграции	10
5.1. Классификация A–F	10
5.2. Кто в интеграции не участвует	11
6. Результат 3. Схема предполагаемого потока данных	12
6.1. Основной контур (реализован)	12
6.2. Планируемые контуры Stage F	13
7. Результат 4. Отсутствующие компоненты и интерфейсы	14
7.1. Реестр пробелов	14
7.2. Owner-решения, требуемые до старта реализации	16
8. Результат 5. Матрица рисков	17
9. Результат 6. План реализации Stage F по проверяемым шагам	18
9.1. Правила последовательности	18
9.2. Шаги	19
10. Результат 7. Матрица parity-тестирования	20
10.1. Определение parity	20
10.2. Десять категорий parity и их покрытие	20
10.3. Формат отчёта, статусы и запреты	21
10.4. Уровни тестирования и связь с реестром	22
11. Результат 8. Критерии приёмки каждого шага	22
12. Обнаруженные проблемы и наблюдения (без исправлений)	23
13. Соблюдение обязательных ограничений	24
14. Реестр ключевых источников	25
Приложение А. Реестр suites регрессии (scripts/run_regression.py:292-551)	26

Примечание: содержание построено на полевых кодах. После редактирования документа обновите номера страниц: щёлкните по содержанию правой кнопкой мыши и выберите «Обновить поле». 
1. Резюме для владельца
Настоящий документ — результат задачи Stage F / Task 01 «Historical Engine Reconnaissance & Implementation Specification». Разведка выполнена строго в режиме чтения по состоянию рабочей копии на коммите 6e3c53956b3db3b2cad1c2a98c59a1c9966f2d73 репозитория cristal-hub/Samsung-V4-CORE (main). Ни один файл репозитория не изменён и не создан; все утверждения сопровождаются ссылками вида файл:строка. Цель документа — спецификация, по которой Stage F (Historical Engine Integration & Parity Validation) может быть реализован без архитектурных догадок и без перестройки работающей системы.
Вывод 1. Historical Engine уже является полным замкнутым контуром, соединённым с реальным производственным ядром. Цепочка HE-1 (безопасная загрузка CSV в HistoricalDataset) → HE-2 (HistoricalEventDriver: детерминированный порядок (event_time, FIGI), синглтон-батчи BAR_CLOSED) → HE-3 (VirtualIntegrationBuilder.build: сборка полного стека H.2 → H.3 → H.5 → H.6 → H.7.0 → H.7.1 → H.7.2.5 → H.7.3.1 → H.7.5 → H7.4 штатными публичными API) → HE-4 (детерминированный сбор результатов) реализована и покрыта тестами (historical_engine/virtual_integration.py:496-703, 851-988; scripts/run_regression.py:326-327). Контур сертификации Stage F1 (event_certification.py, carrier_integration.py) добавляет доверенную ленту принятых событий и post-factum корреляцию (historical_engine/carrier_integration.py:1555).
Вывод 2. Единственный несобранный интеграционный узел — контуры контекста. TC-1 PositionContext и TC-2 HistoricalContext (пакет exit_contracts) и их wiring (exit_glue) приняты как инфраструктура, но имеют ноль production call-sites: событие исторического прогона сегодня не снабжается контекстом ни в композиции, ни post-factum (grep-аудит: единственные импортеры historical_context_wiring — тесты; carrier_integration.py:177-179 прямо фиксирует «PositionContextWiring НЕ подключается, composition root НЕ изменяется (F0-OD-A — отложено на F2)»). Точка подключения предопределена собственным планом репозитория: два защищённых файла virtual_execution/composition.py и historical_engine/virtual_integration.py по схеме F0-OD-A вариант A1 + захват S-B (HE_P16_R1_F2_ARCHITECTURE_CLOSURE.md:192; HE_P16_STAGE_F2_PREFLIGHT_AND_DECISION_DOSSIER.md, §3.4).
Вывод 3. Parity-протокол спроектирован, но харнесс отсутствует. Контракт parity утверждён в F0 (HE_P16_STAGE_F0_PREFLIGHT_REPORT.md, §8 — категории 1–10) и детализирован в архитектурном черновике F3 (HE_P16_STAGE_F3_PARITY_ARCHITECTURE_DRAFT.md: 10 разделов отчёта, 8 статусов, config_digest, O(N)-слияние, per-instrument slices). Каталог verification/he_p16_stage_f3/ не существует — F3 не реализован. Пять категорий (1–4, 6, 8а, 9, 10) уже доказуемы существующими тестами; категория 5 (Position context) активируется шагом F2; категория 7 (Exit-result) принципиально вне Stage F (семантика exit не ратифицирована — OD-2/OD-3).
Вывод 4. Главный системный пробел — отсутствие production BlockExecutor. Исторический прогон по умолчанию исполняет принятый fixture-каталог H.3 и штатные тестовые исполнители (historical_engine/virtual_integration.py:56-64, 501-512); производственные исполнители блоков в репозитории отсутствуют (gap G-01 master roadmap, строка 896: «7 catalog entries SPECIFIED; 0 executors»). Это не блокирует контекстную интеграцию и parity-харнесс (F2/F3-A работают на любом исполнителе), но означает: end-to-end «настоящая стратегия» в Stage F недостижима и, согласно F0 §2, не требуется.
Рекомендация. Реализовывать Stage F по плану раздела 9 (шаги SF-0…SF-5) в каноническом порядке T-0 → F2 → F3 (HE_P16_STAGE_F3_PARITY_ARCHITECTURE_DRAFT.md, §13; HE_P16_R1_INTEGRATED_ROADMAP.md, §5). Перед стартом требуется ратификация владельцем четырёх решений, блокирующих F2: F0-OD-A, OD-RT-3-A, OD-RT-1, Q-6 (раздел 7.2). Принцип доказанности: предпочтение отдаётся честному PARTIAL с конкретным блокером перед фиктивным PASS — механизм 8 статусов parity (VERIFIED/…/NOT_COLLECTED) и запрет агрегированного VERIFIED встроены в спецификацию харнесса.
2. Методология разведки и границы
2.1. Источники и ограничения метода
●	только статическое чтение файлов репозитория; git-команды — исключительно read-only (rev-parse, status, diff --numstat, ls-files); pytest не запускался, чтобы не создавать артефактов в рабочей копии (артефакт прогона scripts/tests/__pycache__/ уже присутствует в дереве — раздел 13, П-8);
●	количественные данные о тестах взяты из реестра регрессии и принятых отчётов предыдущих этапов (scripts/run_regression.py:292-551; HE_P16_R1_4_POSIX_REGRESSION_REPORT.md:35-36), а не из нового прогона;
●	все ссылки вида файл:строка соответствуют состоянию HEAD 6e3c539; нумерация строк приведена для навигации и может сместиться после любых правок;
●	grep-аудиты (call-sites wiring, EXECUTION_DISABLED, «historical» в candidate/, MOEX-STRATEGY-LAB) выполнены по всему дереву репозитория.
2.2. Что исследовано
Область разведки охватывает: ядро historical_engine (63 файла, ~7,7 тыс. строк Python); оркестрацию runtime_orchestration (H.5); стек исполнения virtual_execution / virtual_position / risk_gate; контрактный слой exit_contracts и glue-слой exit_glue; аудит-связку execution_audit_glue + audit_ledger; цепочку решений decision_engine / decision_stream / signal_interpretation; базовые пакеты H.2 (Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED) и H.3 (strategy_runtime); candidate/ (точки входа, режим песочницы); документацию 01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/* и корневые отчёты HE_P16_*; реестр и самотесты регрессии scripts/.
2.3. Что сознательно не входило в разведку
Динамическое поведение (запуски, профилирование); Windows-специфика сверх принятых отчётов серии R1.x; внутренняя логика candidate/ legacy-runtime (кроме точек входа и режима песочницы); durable_persistence H7.6 (только точки связи с аудитом — durable_persistence/recovery/crosslayer.py:100-101, 393-415). Эти области не пересекаются с изменениями Stage F и не влияют на его спецификацию.
3. Базовое состояние (baseline)
3.1. Состояние git и рабочей копии
HEAD — 6e3c53956b3db3b2cad1c2a98c59a1c9966f2d73 («Add files via upload»); в индексе 1237 файлов. Содержательные (текстовые) отличия рабочей копии от HEAD — только два файла: scripts/run_regression.py (+1457/−167) и scripts/tests/test_run_regression.py (+2353/−4) — незакоммиченный след упрочнения regression runner (Stage E / R1.x). Остальные 1235 файлов показывают статус «modified» исключительно из-за смены режима доступа (100644 → 100755); содержимое бит-в-бит идентично HEAD. Это состояние зафиксировано и учтено в риске R-9 и проблеме П-1 (раздел 13).
3.2. Регрессия и coverage
Реестр регрессии содержит 24 suite, из них 23 входят в дефолтный прогон; candidate_legacy исключён как LEGACY с задокументированными 9 постоянными отказами окружения (549 passed + 35 skipped; никогда не объявляется зелёным) — scripts/run_regression.py:292-551, 534-550. Полы STABLE дают точную сумму 3825 тестов; любой потерянный тест обнаруживается; дрейф реестра (новые/удалённые тестовые деревья вне реестра) завершается fail-closed exit 3 (scripts/run_regression.py:563-584). Stage E: официальный результат — 23/23 suite PASS, два побитово идентичных прогона (HE_P16_R1_4_POSIX_REGRESSION_REPORT.md:35-36; HE_P16_R1_4_WINDOWS_ACCEPTANCE_REPORT.md:29). Historical Engine ранее прошёл 818 тестов (данные владельца; floor suite historical_engine = 766 — совместимо).
3.3. Терминологический словарь (устранение коллизий имён)
В репозитории сосуществуют два разных «Stage F», и их смешение недопустимо. (1) «Stage F» master roadmap (MASTER_ARCHITECTURE_RESEARCH_AND_IMPLEMENTATION_ROADMAP.md:1071-1073) — wiring ExitResult-адаптера; это этап 5 плана «Этапы 6–10», НЕ текущая задача. (2) F-серия work-package HE-P16: F0 (preflight/реестр решений), F1 (сертификация + носитель — реализована), F2 (интеграция PositionContext в композицию — проект закрыт, не реализована), F3 (post-factum parity-харнесс — проект закрыт, не реализована). Задача владельца «Stage F: Historical Engine Integration & Parity Validation» отображается на F2 + F3-A плюс шаги интеграции регрессии. Gap-идентификаторы G-01/G-02 master roadmap (§14.1, строки 896-897) не следует путать с тест-идентификатором F3-G01 (черновик F3, строка 160) и тестами test_G01/test_G02 decision_engine (параметры уровня определения/экземпляра).
4. Результат 1. Карта текущей архитектуры Historical Engine
4.1. Три банды и их связи
Архитектура делится на три банды (Рисунок 1). Банд A — принятое защищённое ядро Samsung (H.2 → H.3 → H.5 → H.6 → H.7.x → H7.4), которое Stage F не изменяет. Банд B — пакет historical_engine (HE-1…HE-4 и контур F1), который уже собран вокруг ядра штатными публичными API: он создаёт компоненты ядра, активирует их штатным RuntimeLifecycleController и передаёт события через единственную точку доставки. Банд C — контрактный слой контекста (exit_contracts), wiring (exit_glue), паритет-харнесс (отсутствует) и регрессионная инфраструктура. Связь B→A полностью реализована; связь C→B — это и есть предмет Stage F.
 
Рисунок 1. Карта архитектуры: принятое ядро, Historical Engine, контуры контекста/parity
4.2. Ядро пакета historical_engine
Восемь модулей ядра перечислены в Таблице 1 с публичным API и ролью. Линия наследования стадий: HE-1 (источник) → HE-2/HE-2-A (драйвер доставки) → HE-3 (интеграция с runtime) → HE-4 (результаты) → HE-P3…P9 (производственные вычислительные блоки) → HE-P14/P15 (exit-контракты и носитель) → F0/F1 (preflight и сертификация).
Таблица 1. Модули historical_engine: публичный API и роль
Модуль (строк)	Публичный API	Роль и ключевые гарантии
data_source.py
 (1023)	HistoricalDataSource.load(specs, …) → HistoricalDataset; HistoricalDatasetManifest; HistoricalBar; DataSource*Error	HE-1. Строгая загрузка CSV V1 (колонки time,open,high,low,close,volume[,is_complete]; ISO-8601 UTC; без автоправок, без пересортировки; отказ одного файла = отказ всего набора); per-file SHA-256 + детерминированный dataset_sha256 (:11-102, 679)
clock.py
 (152)	SimulationClock.advance_to(event_time)	HE-1. Детерминированное время; движение назад → ClockBackwardAdvanceError; время события = время доставки (:119-152)
event_driver.py
 (725)	HistoricalEventDriver(dataset, clock, runtime_sink, instrument_directory, execution_run_id, stream_epoch, source_label).run() → DeliveryReport	HE-2/HE-2-A. Порядок (parse_event_time, FIGI) (:32-56); синглтон-батчи (:58-64); контракт результата sink (None | EventLoopResult | ExecutionEngineResult) (:93-118); статусы DELIVERED | STOPPED_CLOCK_ERROR | STOPPED_DELIVERY_ERROR | STOPPED_RUNTIME_REJECTION (:264-266)
virtual_integration.py
 (996)	VirtualRunConfig; VirtualIntegrationBuilder.build(); VirtualIntegration; HistoricalExecutionSink; VirtualHistoryRunner; EXECUTION_DISABLED	HE-3. Композиционный корень полного стека (:496-703); sink с 7-шаговым fail-closed контрактом (:851-913); runner с finalize_audit (:926-988); исполнение жёстко выключено (:160, 205-212, 352-355, 627-634)
results.py
 (1575)	HistoricalRunSources.from_virtual_integration(); HistoricalRunResultsCollector.collect() → HistoricalRunResult	HE-4. Девять разделов результата (run_identity, dataset_provenance, event_processing, decision/signal/risk/execution/position statistics, profitability); MetricValue: measured / unavailable / not_applicable / not_collected; result_sha256, canonical_json (:290-1001)
event_certification.py
 (352)	certify_accepted_bar_closed(event, outcome, instance) → CertifiedAcceptedEvent	F1. Единственный доверенный производитель сертификатов принятых BAR_CLOSED (AST-монополия); 14 причин отказа; принимает только реальные RuntimeEvent / DispatchOutcome / RuntimeInstance (:170-235)
carrier_integration.py
 (2069)	BarProgressionCarrierRuntime.observe_accepted (:986); snapshot :1324 / restore_snapshot :1332; AcceptedBarParity :424; CertifiedProgressionSink :1456; correlate_delivery_report :1555; restore_trusted_parity :697	F1. Носитель bar-прогрессии: сертификация → parity-наблюдение RAW OHLCV → codec advance → атомарный коммит в RuntimeState.blocks; строгий restore; post-factum корреляция ленты с DeliveryReport; доверенные отказы B-4/B-7/B-8 (Correction 03R)
production_blocks/
 (5 файлов)	bar_range, candle_body, candle_direction, volume_value, registration	HE-P3…P9. Вычислительные блоки стратегии; регистрация в BlockRegistry / ExecutiveBlockRegistry (production_blocks/registration.py:47-48); исполнители в дефолтной сборке — fixture (см. 7.1, Г-1)
4.3. Композиционный корень HE-3 (точка интеграции)
VirtualRunConfig (virtual_integration.py:205-355) — неизменяемая конфигурация прогона: dataset, bindings (figi, ticker, instrument_id — покрытие ровно figi набора), definition_mapping/profile_mapping (strategy_definition_v1 / parameter_profile_v1, совпадающий strategy_id), execution_run_id (валидация H.3), data_source_id, execution_policy_version, risk_constraints, risk_profile_id/risk_policy_version, decision_condition_bindings, decision_scoring_threshold_param, position_policy (реальный PositionOperationPolicy), price_source_label, instance_id_prefix, stream_epoch, source_label, опциональные specification_registry / executive_registry. Критично: поля execution_enabled не существует (:205-212); финальный guard поднимает VirtualIntegrationStateError при EXECUTION_DISABLED != True (:352-355).
VirtualIntegrationBuilder.build (:496-703) выполняет детерминированную сборку: реестры (дефолт — принятый fixture-каталог H.3, :501-512) → DefinitionStore/ProfileStore/ActiveSelectionManager → InstrumentDirectory.bind → ExecutionRunRegistry + RuntimeManager с детерминированными генераторами идентификаторов → RuntimeAssembler.assemble по каждому инструменту (порядок сортировки по FIGI, :550) → RuntimeLifecycleController.activate (явная активация, никакой скрытой) → контроль побитового совпадения RunSpec всех инструментов (:576-581) → EventDispatcher + SequentialEventLoop → DecisionEngine/DecisionInputAdapter → DecisionStreamReader → SignalInterpreter → RiskGate (+профиль каждому rid) → VPM + SlotIdentity через публичный register_slot_identity (:611-624) → ExecutionEngine с ExecutionConfig(execution_enabled=False) и повторной проверкой (:626-641) → ExecutionCompositionRoot со штатным deterministic_stream_merge → AuditLedger (ap_v2_execution + V2_ENABLED_LAYERS + verify_layer_record_sha256=True) + ExecutionAuditCoordinator (:662-685).
HistoricalExecutionSink (:816-921) — контракт из семи шагов: (0) ровно один RuntimeEvent в батче; (1-4) composition.run(mode="interleaved") с проверкой halted, наличия event_id в delivered и прироста delivery_failure в реальном DecisionJournal (fail-closed HE-2-A: rejection, не отражённый halted, останавливает прогон — EventSinkRuntimeRejectionError); (5-6) observe_layer_records (четыре слоя идемпотентно, processing_timestamp = исторический event_time) + coordinator.deliver() с требованием ровно RECONCILED/READY; (7) возврат фактического ExecutionEngineResult драйверу. VirtualHistoryRunner (:926-988) соединяет интеграцию с HistoricalEventDriver: run() → DeliveryReport; report; finalize_audit() — финальная сверка всех пяти слой-журналов с ledger (ровно RECONCILED по каждому). Повторный прогон того же набора требует новой сборки — состояние компонентов однопрогонное.
4.4. Контур F1 (сертификация и носитель прогрессии)
Контур добавляет параллельный доверенный путь поверх основной доставки: CertifiedProgressionSink принимает принятые события, certify_accepted_bar_closed строит иммутабельный сертификат (только реальные типы; outcome.accepted==True; reason_code==OK; kind==event; перекрёстная сверка identity с instance и execution_trace — event_certification.py:170-310), носитель фиксирует parity-наблюдение RAW OHLCV (Correction 02), двигает codec и атомарно коммитит в RuntimeState.blocks. Snapshot/restore строгие; correlate_delivery_report (:1555) сопоставляет завершённый DeliveryReport с лентой сертификатов, лентой parity-наблюдений и состоянием носителя (битовое сравнение пяти полей OHLCV; отказ при расхождении покрытия). Граница доверия задокументирована: сертификация — контракт доверия, а не криптография (побитовая подмена DispatchOutcome неотличима; payload-подмена ловится post-factum — HE_P16_STAGE_F1_IMPLEMENTATION_REPORT.md, §3). Отказы B-4/B-7/B-8 (подмена parity-журнала, чужие сертификаты, отсутствие сравнения) реализованы в Correction 03R.
4.5. Контракты контекста (exit_contracts + exit_glue)
TC-2 HistoricalContext: exit_contracts/historical_context.py — frozen-конверт HistoricalContext (ClosedBarRecord, BoundEvent, historical_context_sha256), единственный производитель — HistoricalContextFactory.build (:430-539); доступ к барам только относительным offset, bar(offset ≥ 0) → HistoricalContextLookaheadError (:321-346); недостаток истории → typed INSUFFICIENT_HISTORY (:511-515). Провайдер exit_contracts/providers/historical_context_provider.py строит окно строго из записей с sequence_number < bound_sequence (:452-459) — текущий/будущий бар структурно недостижим. Wiring: exit_glue/historical_context_wiring.py — HistoricalContextWiring(dataset, report).provision(runtime_instance_id, execution_run_id, instrument_id, stream_epoch, bound_event_id, bound_event_sequence, min_bars_required) (:659-664); принимает ТОЛЬКО завершённый отчёт со статусом DELIVERED и prepared == delivered == len(events) (:314-336); проверяет подлинность bound-события ДО провайдера (единственность, типы, точное равенство instrument/epoch/sequence, event_type == BAR_CLOSED — :733-856); 11 типизированных причин отказа до провайдера + 2 после (INVALID); при приёме пересчитывает historical_context_sha256 (:872-891). TC-1 PositionContext: exit_contracts/position_context.py + providers/position_context_provider.py + exit_glue/position_context_wiring.py — provision(identity, state, event) с N-1 семантикой (провижининг после начала события N и до исполнения блоков; VPM мутируется только в fill-пути), 6-компонентным якорем и exact-equality проверкой свежести verify_fresh; конверт возвращается в outcome, никогда не встраивается в BlockExecutionContext v1 (:463-468). Оба wiring-файла — PROTECTED blobs (r1_2_protected_audit.py:44-45).
4.6. Защитные механизмы (сводка)
Таблица 2. Защитные механизмы, релевантные Stage F
Механизм	Где закреплён	Гарантия
Трёхуровневое отключение исполнения	historical_engine/virtual_integration.py:160 (EXECUTION_DISABLED=True); :205-212 (нет поля execution_enabled); :627-634 (ExecutionConfig.execution_enabled=False); virtual_execution/engine.py:496-519 (INV-1 → OrderNotCreatedOutcome(EXECUTION_NOT_PERMITTED), audit-only order_not_created)	В HE-3 VirtualOrder/VirtualFill не создаются; новых переходов позиций нет; включение исполнения через конфигурацию конструктивно невозможно
Fail-closed доставка	event_driver.py:93-118 (проверка результата sink); virtual_integration.py:851-913 (delivery_failure по DecisionJournal)	Успешный возврат из sink ≠ успешная обработка; rejection останавливает прогон без ложного DELIVERED; повторов нет
No-lookahead контекста	historical_context_provider.py:452-459 (строго sequence_number < bound); historical_context.py:321-346 (LookaheadError); historical_context_wiring.py:733-856 (подлинность bound-события)	Текущий и будущий бары не входят в окно; окно строится только из принятых записей успешного отчёта
No-lookahead исполнения	virtual_execution/engine.py:1237-1288 (confirmed_watermark == якорь ордера); virtual_position/pricing.py:360 (цена строго позже сигнала, LATER_EVENT)	Fill только в собственном окне события; цена — open позднего квалифицирующего события
Детерминизм	canonical_sha256 (H.2 validators) повсюду; dataset_sha256 / run_spec_sha256 / result_sha256; AST-запреты wall-clock/random/network/env (test_clock.py:127,163; test_event_driver_safety.py; runtime_orchestration/tests/test_j_safety_ast.py)	Повторный прогон одинакового набора — побитово одинаковые отчёты и ленты; паритет-харнесс наследует это свойство
Владение объектами	F0 §10.1 (HE_P16_STAGE_F0_PREFLIGHT_REPORT.md:361-375): VirtualOrder/Fill — только ExecutionEngine; HistoricalContext — только HistoricalContextFactory; PositionContext — только PositionContextFactory; DeliveryReport — только драйвер	Никакой компонент Stage F не имеет права создавать чужие объекты — wiring только провижинит и возвращает конверты
Аудит-целостность	audit_ledger: append-only, RunIdentity AL-1 (13 полей), политика ap_v2_execution с verify_layer_record_sha256=True; reconcile по каждому слою; execution_audit_glue: 5-шаговый протокол, QUARANTINE без автоснятия (coordinator.py:17-35, 45-56)	Tamper журналов обнаруживается; подмена не проходит reconcile; delivery_failure не маскируется
5. Результат 2. Файлы и компоненты, участвующие в интеграции
5.1. Классификация A–F
Все затрагиваемые Stage F файлы и компоненты разделены на шесть категорий: (A) принятое, не подлежащее изменению; (B) точка подключения — единственные два защищённых файла, дифф которых допустим; (C) контур F1 — уже реализован и используется как есть; (D) новые файлы — единственная разрешённая форма расширения; (E) инфраструктура регрессии — отдельное owner-видимое изменение реестра; (F) явно вне Stage F.
Таблица 3. Реестр файлов/компонентов интеграции
Кат.	Файл / компонент	Роль в Stage F	Статус и ограничения
A	exit_contracts/ (historical_context.py, position_context.py, providers/*, carriers/bar_progression.py, errors.py, state_document.py, exit_result.py, exit_result_adapter.py, versioning.py)	Контракты TC-1/TC-2, провайдеры окон, носитель прогрессии, ExitResult-адаптер	ACCEPTED; изменять запрещено; AST-границы импорта закреплены тестами (exit_contracts/tests/test_import_boundaries.py)
A	exit_glue/historical_context_wiring.py (988 строк); exit_glue/position_context_wiring.py (525 строк)	Готовые provisioning-компоненты: TC-2 по завершённому отчёту; TC-1 по N-1 состоянию	ACCEPTED as infrastructure; PROTECTED blobs (r1_2_protected_audit.py:44-45); 0 production call-sites — подключение и есть Stage F
A	runtime_orchestration/* (H.5)	Сборка/диспетчеризация; EventDispatcher.targets_for (:139-143) — штатный read-only источник якоря S-B	ACCEPTED; менять запрещено; функциональная связность с historical_engine — ноль (единственные упоминания — purity-тесты test_i_determinism.py:267-280)
A	Пакеты H.2, H.3, H.6, H.7.0, H.7.1, H.7.2.5, H.7.3.1, H7.4 (audit_ledger), execution_audit_glue, virtual_execution (кроме composition.py), virtual_position, decision_stream	Downstream-цепочка и аудит прогона	ACCEPTED; не меняются; изменения защищённых пакетов ядра запрещены (F0-OD-A)
B	historical_engine/virtual_integration.py	Конструирование wiring (import exit_glue) и передача композиции; точка по плану HE_P16_R1_F2_ARCHITECTURE_CLOSURE.md:192	Единственный композиционный корень; изменение семантики EXECUTION_DISABLED (:160, :352) запрещено; объём правки ~5-10 строк
B	virtual_execution/composition.py	Duck-typed параметр wiring; захват маркера S-B в той же итерации _run_interleaved перед loop.run; вызов provision в интервале [начало walk, fill); отказ batch_post_pass + S-B	Вариант F0-OD-A A1: правка без изменения контрактов; wiring=None → бит-в-бит (T-F2-NOOP); объём правки ~10-15 строк
C	historical_engine/event_certification.py; historical_engine/carrier_integration.py	Контур сертификации и носителя: источник разделов parity «progression» и payload_ohlcv	ACCEPTED (Stage F1 + Corrections 01/02/03/03R/03R1); не меняется; соединение контура с композицией — отдельное решение Q-3
D	historical_engine/tests/test_stage_f2_*.py (новые)	Тесты F2: bootstrap/reset/S-B/индекс/ключ/no-op/adversarial (T-F2-BST, RST, SB1-SB3, IDX, KEY, NOOP)	Только новые файлы; входят в suite historical_engine (floor пересчитывается на шаге SF-3)
D	verification/he_p16_stage_f3/** (новые)	F3-A parity-харнесс: сборщик 10 разделов, 8 статусов, config_digest, O(N)-слияние, per-instrument slices; тесты F3-T01..T23	Только новые файлы (F3 draft §12); read-only AST-гейт HARNESS_MUTATION_ATTEMPTED
E	scripts/run_regression.py — REGISTRY + floors	Добавление suite verification/he_p16_stage_f3; калибровка floors по HE_P16_R1_1_PASS_FLOOR_POLICY.md §3/§5/§7	Отдельное owner-видимое изменение; дрейф реестра → exit 3, поэтому шаг обязателен до первого полного прогона после SF-2
F	exit_glue/exit_result_wiring.py; production BlockExecutor; streaming adapter; durable_persistence (H7.6)	ExitResult-интеграция (мастер-Stage F / этап 5), exit-блоки (этапы G/H), streaming parity T-2 (Gate F), персистентность	Явно вне Stage F; F0 §2: не открывать в объёме F0; G-19 (docs micro-stage) — отдельно
5.2. Кто в интеграции не участвует
runtime_orchestration не имеет ни одной функциональной ссылки на historical_engine: grep по всем не-тестовым модулям даёт ноль; единственные два упоминания — отрицательные purity-проверки каталога фикстур (historical_engine_compatibility.supported == false, runtime_orchestration/tests/test_i_determinism.py:267-280). candidate/ содержит ровно три содержательных упоминания historical — все относятся к получению свечей у брокера (get_historical_candles, candidate/tinkoff_client.py:240; main.py:3295) и не связаны с Historical Engine. MOEX-STRATEGY-LAB: repo-wide grep по паттернам moex[-_]?strategy[-_]?lab / strategy_lab даёт ноль вхождений — ограничение «не интегрировать» соблюдено по построению (интегрировать нечего и не нужно).
6. Результат 3. Схема предполагаемого потока данных
6.1. Основной контур (реализован)
Полный поток исторического прогона показан на Рисунке 2 и декомпозирован в Таблице 4. Формат входа — CSV V1 (раздел 4.2); формат выхода — DeliveryReport + HistoricalRunResult + паритет-ленты. Все переходы — публичные API принятых пакетов; каждая стадия fail-closed.
 
Рисунок 2. Схема потока данных: основной контур, контур F1, планируемые контуры F2/F3-A
Таблица 4. Декомпозиция потока: шаг → контракт → fail-closed поведение
Шаг	Компонент:место	Контракт (вход → выход)	Fail-closed поведение
1-2	data_source.py:679	CSV-файлы + InstrumentFileSpec → HistoricalDataset (manifest, dataset_sha256)	Отказ одного файла/строки → отказ всего набора; никаких автоправок и пересортировок
3	virtual_integration.py:205-355	Владелец → VirtualRunConfig (без поля execution_enabled)	Некорректная конфигурация не существует (VirtualIntegrationConfigError); guard EXECUTION_DISABLED
4	virtual_integration.py:496-703	VirtualRunConfig → VirtualIntegration (полный стек H.2→H7.4)	Расхождение RunSpec между инструментами → отказ; не-ACTIVE активация → отказ
5-6	event_driver.py:524-724	Dataset → синглтон-батчи RuntimeEvent BAR_CLOSED в порядке (event_time, FIGI); SimulationClock.advance_to	ClockBackwardAdvanceError; нарушение порядка/валидации → STOPPED_*
7	virtual_integration.py:851-913
; composition.py:372-437	Синглтон-батч → composition.run(mode="interleaved") → ExecutionEngineResult	halted / event_id не в delivered / прирост delivery_failure → останов без подтверждения доставки
7а	composition.py:471-867	Внутри события N: window (fill_outstanding_orders) → apply/confirm (двухжурнальный протокол ED-10) → downstream (interpret → RiskGate.check → process_allowed_decision) → advance (PD-20)	EXECUTION_NOT_PERMITTED — нормальный исход HE-3 (audit-only); apply-отказ после pre-flight → halt; view-ошибки не маскируются под FLAT
8	virtual_integration.py:895-908
; coordinator.py:17-35	Слой-журналы → observe_many (4 слоя) + coordinator.deliver() (EXECUTION)	Не-RECONCILED/не-READY → отказ подтверждения; QUARANTINE не снимается автоматически
9	event_driver.py:257-282	Накопление DeliveryReport; финал: DELIVERED | STOPPED_CLOCK_ERROR | STOPPED_DELIVERY_ERROR | STOPPED_RUNTIME_REJECTION	STOP-артефакты запрещают статус DELIVERED
10	virtual_integration.py:976-988
; results.py:1001	finalize_audit (5 × RECONCILED) → HistoricalRunSources.from_virtual_integration → collect() → HistoricalRunResult (result_sha256)	Любой не-RECONCILED слой → исключение; результат не собирается при неполноте источников
6.2. Планируемые контуры Stage F
F2 (in-stream, PositionContext). Точка вызова — интервал [начало walk события N, fill): в этой точке VPM гарантированно находится в состоянии N-1 (центральный технический факт HE_P16_STAGE_F2_PREFLIGHT_AND_DECISION_DOSSIER.md, §1.4). Захват маркера S-B — в той же итерации _run_interleaved перед loop.run, через штатный read-only EventDispatcher.targets_for (virtual_execution/composition.py:139-143); количество активных целей ≠ 1 → fail-closed без провижининга (HE_P16_R1_F2_ARCHITECTURE_CLOSURE.md, §4). Bootstrap (нет закоммиченного состояния) → provider возвращает MISSING с маркером bootstrap_window (рекомендация OD-RT-3-A); событие RESET → запись NOT_APPLICABLE с reason_code RESET_EVENT_NO_PROVISIONING (OD-RT-1); batch_post_pass + S-B → типизированный отказ POSITION_WIRING_SB_MODE_UNSUPPORTED до обработки любых событий (Q-6). Конверт TC-1 возвращается в outcome как отдельный канал — он НЕ встраивается в BlockExecutionContext v1.
F3-A (post-factum, HistoricalContext + parity). Режим выбран владельцем ранее — вариант C1 (F0-OD-C): окно контекста строится ПО ЗАВЕРШЁННОМУ прогону, что точно соответствует контракту wiring (приём только DELIVERED-отчёта). TC-2-провижининг выполняется харнессом для выбранных событий (7 идентификаторов + min_bars_required=None до решения OD-4). Паритет-харнесс читает A1 DeliveryReport, A2 execution_trace, A3/A4/A5 ленты носителя, A6 VPM watermark + PositionJournal, A7 независимый свидетель last_bar, A8 AuditLedger, A9 frozen-конверты TC-1/TC-2, A10 HistoricalRunResult; слияние лент — O(N) по (event_id, sequence_number); все разделы агрегируются per-instrument; конфигурационная привязка — config_digest (канонический дайджест VirtualRunConfig + dataset_sha256 + sorted runtime_instance_ids); расхождение → CONFIG_MISMATCH → BLOCKED (HE_P16_R1_F3_ARCHITECTURE_CLOSURE.md, §3-§6).
7. Результат 4. Отсутствующие компоненты и интерфейсы
7.1. Реестр пробелов
Ниже перечислено всё, что отсутствует или не подключено на текущем baseline и относится к предмету Stage F. Ключевой принцип: Stage F закрывает Г-2…Г-5; Г-1, Г-6…Г-10 сознательно остаются за границами этапа (F0 §2 — «НЕ ТРЕБУЕТСЯ ДЛЯ STAGE F»).
Таблица 5. Отсутствующие компоненты/интерфейсы и чем они закрываются
ID	Пробел	Доказательство	Влияние на Stage F	Чем закрывается
Г-1	Production BlockExecutor для каталога блоков стратегии отсутствует (7 записей SPECIFIED, 0 исполнителей)	MASTER_…ROADMAP.md:896 (G-01); BLOCKER аудита HE-3-A1 §5; virtual_integration.py:56-64, 501-512 (дефолт — fixture-каталог + RUNTIME_TEST_EXECUTORS)	Прогон исполняет fixture-блоки, а не реальную стратегию; контекст и parity-инфраструктура не зависят от этого	Этапы G/H master roadmap; в Stage F — только передача владельческих реестров через VirtualRunConfig.specification_registry/executive_registry (интерфейс существует)
Г-2	F2 wiring call-site: PositionContextWiring/HistoricalContextWiring не вызываются ни одним production-компонентом	Grep: единственные импортеры — тесты; carrier_integration.py:177-179; HE_P16_STAGE_F0_FILE_MAP.md:29,40	Единственный функциональный пробел интеграции контекста	Шаг SF-1 (F2): правка ровно 2 защищённых файлов (F0-OD-A A1)
Г-3	Ратификации владельца: F0-OD-A (A1+S-B+точка 1b), OD-RT-3-A (bootstrap), OD-RT-1 (reset), Q-6 (batch+S-B)	HE_P16_R1_F2_OWNER_DECISIONS.md:92-103 (сводная таблица блокеров)	Блокируют реализацию и приёмку F2	Подпись владельца до шага SF-1 (раздел 7.2)
Г-4	F3-A parity-харнесс отсутствует (каталог verification/he_p16_stage_f3/ не существует)	Glob repo-wide; HE_P16_NEXT_STAGE_ROADMAP_UPDATE.md, Этап 3 (предложен, не реализован)	Категории parity 1-10 не собираются в единый отчёт	Шаг SF-2: новые файлы по черновику F3 + решения D-F3-6..11 (HE_P16_R1_F3_OWNER_DECISIONS.md:66-78)
Г-5	Q-3: соединение контура носителя F1 с композицией (лента носителя в in-stream пути)	HE_P16_R1_F2_OWNER_DECISIONS.md (Q-3 — блокер приёмки F3 и этапа 6)	Раздел parity «progression» в харнессе — NOT_COLLECTED при прогоне без контура	Отдельное owner-решение; допустимо после SF-1/SF-2 — харнесс честно пометит статус
Г-6	Q-5: канал доставки конверта контекста до exit-оценки	HE_P16_R1_F2_OWNER_DECISIONS.md (Q-5 — этап 5)	Не требуется: exit-семантика вне Stage F	Этап 5 (ExitResult wiring)
Г-7	Реестр регрессии не знает новых тестовых деревьев Stage F	scripts/run_regression.py:563-584 (drift → exit 3)	Полный прогон после SF-2 упадёт по drift	Шаг SF-3: REGISTRY-запись + калибровка floors по политике полов
Г-8	OD-4: порог min_bars_required не определён	historical_context_wiring.py:638-639 (None = безопасный режим); HE_P16_STAGE_D_HISTORICAL_CONTEXT_PROVIDER_REPORT.md:213	INSUFFICIENT_HISTORY не активируется; COMPLETE не имитируется	Отдельное owner-решение; Stage F не вводит новых порогов
Г-9	G-19: устаревшая документационная метка (__stage__="HE-1" и др.)	historical_engine/__init__.py:53; HE_P16_R1_G19_ROADMAP_CORRECTION.md, §2.2	Косметика; менять в объёме Stage F запрещено	Отдельный docs micro-stage с SHA-протоколом
Г-10	ExitResult-адаптер (мастер-Stage F) и streaming-адаптер + parity T-2 (Gate F)	MASTER_…ROADMAP.md:1071-1073, 1087; HE_P15_EXIT_FAMILY_CONTRACT_SPECIFICATION.md (T-2)	Не входит в задачу владельца Stage F	Этап 5 и Gate F соответственно
7.2. Owner-решения, требуемые до старта реализации
Сводный список (все формулировки и варианты уже подготовлены репозиторием — подпись владельца является единственным недостающим действием):
●	F0-OD-A = D-F2-1 + D-F2-2 + D-F2-6: вариант A1 (правка двух защищённых файлов composition.py + virtual_integration.py), захват S-B, точка записи 1b (в той же итерации перед loop.run). Источник: HE_P16_STAGE_F2_PREFLIGHT_AND_DECISION_DOSSIER.md, §3.4; HE_P16_R1_F2_OWNER_DECISIONS.md (D-F2-1/2/6).
●	OD-RT-3-A — bootstrap-окно: provider возвращает MISSING с маркером bootstrap_window:true; FLAT не подставляется. Источник: HE_P16_R1_F2_ARCHITECTURE_CLOSURE.md, §2.4.
●	OD-RT-1 — reset-события: провижининг не выполняется; всегда пишется запись NOT_APPLICABLE с reason_code RESET_EVENT_NO_PROVISIONING. Источник: там же, §3.
●	Q-6 — batch_post_pass + S-B: типизированный отказ POSITION_WIRING_SB_MODE_UNSUPPORTED до начала обработки; S-A в batch остаётся легальным. Источник: там же, §5.
●	D-F3-6…D-F3-11 — параметры харнесса: разделение F3-A/F3-B, 8-статусная система (T-19′/T-19″), config_digest, O(N)-алгоритм, per-instrument slices, непересечение с TC-7. Источник: HE_P16_R1_F3_OWNER_DECISIONS.md:66-78.
●	trueQ-3 (соединение контура носителя с композицией) и OD-RT-2 (MDU-свидетель) — могут быть приняты позже; харнесс отразит их отсутствие статусами NOT_COLLECTED/LIMITATION, а не FAIL.
8. Результат 5. Матрица рисков
Оценка: Вероятность и Влияние — качественные (Низкая/Средняя/Высокая). Для каждого риска указан механизм изоляции, существующий в коде или вводимый планом. Ни один риск не является основанием отказаться от этапа; все — управляемые при соблюдении плана раздела 9.
Таблица 6. Матрица рисков Stage F
ID	Риск	Механика / доказательство	Вер.	Влияние	Изоляция / митигация
R-1	Нарушение защищённых файлов при правке точки подключения	Правка затрагивает два PROTECTED-файла (r1_2_protected_audit.py:44-45 закрывает exit_glue; composition.py и virtual_integration.py — allowlist D-F2-6)	Средняя	Высокое	Жёсткий allowlist ровно 2 файлов; побитовый SHA-аудит всех остальных; wiring=None → бит-в-бит (T-F2-NOOP) доказывает нейтральность правки
R-2	Нарушение N-1 семантики: провижининг после advance/блоков	Центральный temporal-риск F2 (F0 §9.2 п.1; PREFLIGHT §1.4): поздний вызов дал бы контекст с «будущим» состоянием	Средняя	Критическое	Точка вызова в [walk start, fill); exact anchor equality против committed watermark (position_context_wiring.py:421-440); тесты T-F2-*/T-NL-1
R-3	Ложная совместимость S-B с batch-режимом	В batch_post_pass батч коммитится до walk — захват N-1 невозможен (F2 closure §5)	Низкая	Среднее	Типизированный отказ POSITION_WIRING_SB_MODE_UNSUPPORTED до обработки любых событий; HE-3 всегда использует interleaved
R-4	Неверная семантика bootstrap/reset → ложный FLAT или провижининг по reset	Bootstrap: confirmed_watermark == None — «нет состояния», не FLAT (F2 closure §2); reset: intake идёт, fill/advance нет	Средняя	Высокое	OD-RT-3-A (MISSING + маркер) и OD-RT-1 (NOT_APPLICABLE + явная запись); запрет молчаливого пропуска
R-5	Дрейф реестра / потеря тестов в регрессии	Drift → exit 3 (run_regression.py:563-584); floors STABLE суммой 3825	Средняя	Среднее	Шаг SF-3: явная REGISTRY-запись + калибровка floors владельцем по политике (HE_P16_R1_1_PASS_FLOOR_POLICY.md §3/§5/§7)
R-6	Ложный PASS parity (подменённые/пустые ленты, чужие сертификаты)	B-4..B-8 и GAP-AUD-01 задокументированы (F3 draft §3; GAP-регистр F1:21-60)	Средняя	Критическое	8-статусная система; EMPTY_PARITY_SET_REFUSED; авторитетный журнал (CORRELATION_PARITY_JOURNAL_MISMATCH); проверка подлинности каждой позиции; запрет агрегированного VERIFIED
R-7	Квадратичная стоимость provenance на больших датасетах	Полная проверка отчёта на КАЖДОЕ чтение окна; кэш запрещён контрактом P-11 (F0 §9.3 п.4)	Средняя	Среднее	Не обходить без владельца; для F3-A: по-событийный TC-2-провижининг — выборочный, полный перебор только для лент (O(N))
R-8	Неатомарное окно двух коммитов (instance ↔ contour)	GAP-F1-C01-01 / OD-F1-C01-01: коммит №1 (runtime) и №2 (контур) раздельны; направление краха — «instance впереди»	Низкая	Среднее	Stage F не усугубляет: restore строго instance → contour; протокол парных снапшотов владельца задокументирован (F1 API map §2)
R-9	Неоднозначность baseline: незакоммиченный runner	git diff --numstat: только scripts/run_regression.py и scripts/tests/test_run_regression.py (раздел 3.1)	Высокая	Среднее	Шаг SF-0: владелец фиксирует (коммитит или откатывает) изменение до старта; все SHA-манифесты снимаются после фиксации
R-10	Windows-специфика нового кода	История: R1.2-R1.4 — отдельные Windows-аудиты runner (process tree, handle lifecycle)	Средняя	Среднее	Stage F не добавляет процессов/файлов/сетей; финальный Windows Regression #6 выполняет владелец (W-V процедуре R1.x аналогично)
R-11	Путаница терминов (два Stage F; G-01/G-02 vs F3-G01)	Раздел 3.3; коллизии подтверждены grep	Высокая	Низкое	Терминологический словарь настоящего документа; в новых тестах/доках использовать ID F2-*/F3-*
R-12	Случайное редактирование/импорт копий reviev-inbox-f1-c03/**	В inbox лежит полная копия historical_engine/carrier_integration.py	Низкая	Среднее	Inbox — артефакт review, не runtime-путь; drift-скан реестра исключает его (DRIFT_PRUNED_DIR_NAMES); не импортировать и не править
9. Результат 6. План реализации Stage F по проверяемым шагам
9.1. Правила последовательности
Канонический порядок — T-0 → F2 → F3 (F3 draft §13; R1_INTEGRATED_ROADMAP §5). F2 и F3-A допустимо вести параллельно: множества файлов не пересекаются (F2 — 2 защищённых файла + тест; F3-A — verification/he_p16_stage_f3/**), единственная точка контакта — раздел parity «position_context», который до приёмки F2 честно остаётся NOT_COLLECTED (R1_INTEGRATED_ROADMAP §4). Точка записи (1b) и формат parity-записи фиксируются ДО старта обоих шагов. Категорически запрещено объединять в один шаг дифф F2, MDU-witness (OD-RT-2) и G-19 — три отдельных allowlist/SHA-протокола (R1_INTEGRATED_ROADMAP §5, строка 78).
9.2. Шаги
Таблица 7. Шаги Stage F: содержание и объём
Шаг	Содержание	Файлы (объём)	Проверки внутри шага
SF-0 Preflight и фиксация baseline	Фиксация HEAD и SHA защищённых файлов; решение владельца по П-1 (незакоммиченный runner); ратификация F0-OD-A, OD-RT-3-A, OD-RT-1, Q-6; фиксация D-F3-6..11 и формата записи (1b); подтверждение актуальности 23/23	0 файлов (только решения и манифесты)	SHA-манифест = baseline; реестр решений подписан; свежий полный прогон без drift
SF-1 Интеграция PositionContext (F2)	composition.py: duck-typed параметр wiring; захват маркера S-B через targets_for в той же итерации перед loop.run; вызов provision в [walk start, fill); отказ batch+S-B; virtual_integration.py: import exit_glue, конструирование wiring и передача; без изменения семантики EXECUTION_DISABLED	2 защищённых файла (~15-25 строк) + 1 новый тест-файл	T-F2-BST/RST/SB1/SB2/SB3/IDX/KEY/NOOP; adversarial: двойной provisioning, вызов до acceptance, подмена отчёта между вызовами; AST-границы зелёные; wiring=None → бит-в-бит
SF-2 Parity-харнесс (F3-A)	verification/he_p16_stage_f3/: сборщик 10 разделов из источников A1-A10; 8 статусов; config_digest; O(N)-слияние лент; per-instrument slices; словарь причин (аддитивно); TC-2-провижининг post-factum по DELIVERED (F0-OD-C C1)	Только новые файлы (харнесс + тесты F3-T01..T23)	F3-T01..T23; adversarial B-4..B-8; F3-G01 (лимитация не-BAR payload); T-19′/T-19″ (production build → INCOMPLETE честно); T23 read-only AST (HARNESS_MUTATION_ATTEMPTED); два идентичных прогона → побитово идентичные parity-отчёты
SF-3 Регистрация в регрессии и калибровка полов	REGISTRY-запись для verification/he_p16_stage_f3; пересчёт floor suite historical_engine (новые F2-тесты); обновление самотеста реестра при необходимости	scripts/run_regression.py (+~10-20 строк реестра)	--list/--dry-run без drift; selftest scripts_selftest зелёный; новые floors зафиксированы в отчёте с обоснованием
SF-4 Полная регрессия и пакет доказательств	Windows Regression #6: 23/23 + новые suite; два побитово идентичных прогона; SHA-манифесты до/после; побитовый аудит защищённых файлов (только разрешённый дифф)	0 файлов кода	23/23 PASS ×2 побитово; сумма floors = объявленной после SF-3; parity-отчёты идентичны
SF-5 Отложенные решения (вне Stage F)	Q-3 (контур→композиция), OD-RT-2 (MDU-свидетель), ExitResult wiring (этап 5), exit-блоки G/H, G-19, streaming Gate F	—	Каждое — отдельным этапом с собственным allowlist и решением владельца
Принцип доказанности: если на любом шаге критерий приёмки не достигается — шаг фиксируется как PARTIAL с конкретным блокером (файл:строка, статус, причина); перевод в PASS возможен только после устранения блокера. Имитировать PASS (например, подсовывать харнессу пустые ленты или снижать полы без калибровки) запрещено — это прямо поддержано механизмами 8 статусов и drift-защитой.
10. Результат 7. Матрица parity-тестирования
10.1. Определение parity
Parity = доказуемое совпадение поведения исторического воспроизведения с разрешённой виртуальной механикой в границах уже принятых контрактов (HE_P16_STAGE_F0_PREFLIGHT_REPORT.md, §8, строка 301). Parity НЕ означает совпадения с «эталонной торговой реализацией», прибыльности, трактовки неоднозначных событий (OD-1/OD-3) или активации исполнения. Там, где механика ещё не определена (exit-семантика), категория фиксируется как «не определено — проверяется консервативный инвариант», а не выдумывается.
10.2. Десять категорий parity и их покрытие
Таблица 8. Категории parity (F0 §8) → источники → покрытие → действие Stage F
#	Категория	Источники	Доказуемо сейчас?	Существующее покрытие	Действие Stage F
1	Event identity parity	A1 DeliveryReport; A3 сертификация	Да	test_event_driver_determinism.py; test_stage_f1_delivery_correlation.py (лента == отчёт)	F3: полный перебор ленты по (event_id, sequence_number); повторы — побитовая идентичность
2	Event ordering parity	A1 + правило M(h) H.5	Да	test_event_ordering.py; runtime_orchestration test_k_ordering_ambiguity.py	F3: сверка порядков отчёта, ленты сертификации и merge-правила
3	Event acceptance parity	A1/A2 DispatchOutcome	Да	test_he2_a_fail_closed_delivery.py; wiring acceptance provenance (:311-370)	F3: prepared == delivered == len(events); stop-артефакты запрещают DELIVERED
4	State snapshot parity	H.3 snapshot/state_sha256	Да	H.3-тесты; Stage E S-23 (round-trip носителя)	F3: round-trip повторов; content_sha256 write-once
5	Position context parity	A9 TC-1 конверты; A6 watermark	Только после F2	test_position_context_provider/wiring.py (standalone)	SF-1 тесты T-F2-*; после F2 раздел харнесса — VERIFIED; до — NOT_COLLECTED
6	Bar progression parity	A3/A4/A5 ленты носителя	Да	84 теста носителя; test_stage_f1_correction02_payload_parity.py (RAW OHLCV)	F3: correlate_delivery_report как источник; лента ↔ отчёт; при Q-3 отсутствующем — честный статус
7	Exit-result parity	ExitResult (производителя нет)	Нет (семантика OD-2/OD-3 не ратифицирована)	—	Вне Stage F; консервативный инвариант; без auto-mapping в bool
8	Virtual execution parity	A1/A6/A8 журналы	(а) да; (б) только после owner-решения	test_he3_t06_*; virtual_execution test_gate9_post.py (в т.ч. execution disabled → no orders/fills)	F3: (а) детерминизм disabled-прогона; (б) не активировать
9	Audit/provenance parity	A8 AuditLedger	Да	audit_ledger test_group_h_determinism.py; execution_audit_glue test_glue_stage3_delivery.py	F3: RECONCILED по каждому слою; консистентность provenance wiring против ленты
10	Restore/restart parity	Снапшоты + ленты	Да (unit/contract); интеграционно — F3	H.3 restore-тесты; test_recovery.py; test_group_f3_reset_recovery.py; S-23	F3: interrupted/repeated replay; concat(segments) == continuous run
10.3. Формат отчёта, статусы и запреты
Отчёт — JSON parity_protocol = he_p16_f3_parity_v1 с разделами event_identity, event_order, event_acceptance, payload_ohlcv, progression, position_context, historical_context, restore_restart, audit_provenance, determinism (F3 draft §7) и флагами wall_clock_used=false, random_used=false, network_used=false. Статусная система — 8 значений: VERIFIED / MISMATCH / PARTIAL / UNAVAILABLE / NOT_COLLECTED / NOT_APPLICABLE / BLOCKED / ERROR; итог: PASS ⇔ все разделы VERIFIED или доказуемо NOT_APPLICABLE, иначе INCOMPLETE; FAIL — при любом severity=DEFECT (R1_F3_ARCHITECTURE_CLOSURE §2). Агрегированный «overall VERIFIED» запрещён; отсутствие источника кодируется UNAVAILABLE/NOT_COLLECTED, никогда — PASS. Причины отказов — закрытый словарь (SOURCE_*, IDENTITY_*, PAYLOAD_*, ORDER_*, SEGMENT_*, DETERMINISM_*, EMPTY_PARITY_SET_REFUSED, CONFIG_MISMATCH, HARNESS_MUTATION_ATTEMPTED), расширяемый только аддитивно.
10.4. Уровни тестирования и связь с реестром
Таблица 9. Уровни parity-тестов и их размещение в suites
Уровень	Что проверяет	Suite (реестр)	Примеры
CONTRACT	Контракты TC-1/TC-2, identity, временные семантики, типизированные отказы	exit_contracts (floor 445)	test_hc_* (32 теста), test_position_context_provider
INTEGRATION	Реальные dataset/driver/отчёты/wiring на публичных API	exit_glue (85), historical_engine (floor 766)	test_integration_* wiring; test_stage_f1_driver_end_to_end.py
COMPONENT/DOWNSTREAM	Композиция, окно исполнения, протоколы apply/advance, audit-glue	virtual_execution (312), virtual_position (207), execution_audit_glue (54), audit_ledger (145)	test_engine_integration, test_glue_stage3_delivery
SAFETY	No-lookahead, fail-closed, no-execution, AST-границы	historical_engine (test_safety, test_stage_f1_import_boundaries), runtime_orchestration test_j_safety_ast	AST-монополия сертификации; запрет импортов
REPLAY	Детерминизм повторов, стабильность provenance	historical_engine (test_determinism, test_event_driver_determinism), h7_5_gate2_pre (89)	побитовые повторы прогонов; F3 determinism-раздел
11. Результат 8. Критерии приёмки каждого шага
Критерии сформулированы измеримо: каждый проверяется командой или артефактом (тест/манифест/отчёт). Шаг принимается только при выполнении всех критериев; частичное выполнение фиксируется как PARTIAL с блокером (см. примечание в разделе 9.2).
Таблица 10. Критерии приёмки SF-0…SF-5
Шаг	Измеримые критерии приёмки	Артефакты доказательства
SF-0	(1) Реестр решений подписан: F0-OD-A (A1+S-B+1b), OD-RT-3-A, OD-RT-1, Q-6, D-F3-6..11; (2) SHA-манифест защищённых файлов идентичен baseline; (3) baseline HEAD зафиксирован (П-1 решён: runner закоммичен или откачен); (4) свежий полный прогон: 23/23 PASS, drift = 0	Подписанный реестр решений; SHA-манифест; JSON-отчёт регрессии (вне репо)
SF-1	(1) Все тесты T-F2-BST/RST/SB1/SB2/SB3/IDX/KEY/NOOP зелёные; (2) T-F2-NOOP: прогон с wiring=None бит-в-бит идентичен baseline-прогону (DeliveryReport, журналы, result_sha256); (3) git diff — ровно 2 защищённых файла + 1 новый тест-файл; (4) полный регресс 23/23 PASS без пересмотра полов; (5) EXECUTION_DISABLED-гварды и AST-границы зелёные (test_stage_f1_import_boundaries.py:444-454); (6) adversarial-сценарии провалены так, как задумано (отказы типизированы)	Тест-отчёт suite historical_engine; побитовая сверка прогонов; SHA-дифф
SF-2	(1) В diff только новые файлы verification/he_p16_stage_f3/**; (2) F3-T01..T23 зелёные, включая adversarial B-4..B-8 и F3-G01; (3) два идентичных прогона → побитово идентичные parity-отчёты; (4) каждый раздел со статусом не VERIFIED имеет статус-обоснование (UNAVAILABLE/NOT_COLLECTED/NOT_APPLICABLE/LIMITATION), ни один не замаскирован под PASS; (5) read-only AST-гейт зелёный	Каталог харнесса + тесты; parity-отчёты (×2); лог AST-гейта
SF-3	(1) REGISTRY дополнен, --list/--dry-run зелёные, drift = 0; (2) floors откалиброваны и зафиксированы отдельным owner-видимым изменением с обоснованием; (3) scripts_selftest зелёный	Обновлённый реестр; отчёт калибровки
SF-4	(1) Полный Windows Regression #6: 23/23 + новые suite PASS, два прогона побитово; (2) производственная сумма floors сходится с объявленной; (3) пакет доказательств (SHA-манифесты до/после, JSON-отчёты вне репо, parity-отчёты) собран	Отчёты регрессии ×2; манифесты; parity-отчёты
SF-5	n/a — выполняется только после отдельных owner-решений; критерии определятся на этапе ратификации	—
12. Обнаруженные проблемы и наблюдения (без исправлений)
Согласно задаче: проблемы описываются с доказательствами, но не исправляются самостоятельно.
Таблица 11. Реестр проблем/наблюдений
ID	Проблема / наблюдение	Доказательство	Рекомендация владельцу
П-1	Незакоммиченные содержательные изменения runner в worktree	git diff --numstat: scripts/run_regression.py +1457/−167; scripts/tests/test_run_regression.py +2353/−4; остальные 1235 файлов — только смена режима	До SF-0 закоммитить (если Stage E-изменение принято) или откатить; зафиксировать baseline
П-2	Устаревшая стадийная метка __stage__="HE-1"	historical_engine/__init__.py:53; G-19 (HE_P16_R1_G19_ROADMAP_CORRECTION.md §2.2)	Закрыть отдельным docs micro-stage; не включать в Stage F
П-3	Дефолт HE-3 исполняет fixture-блоки, а не производственные исполнители	virtual_integration.py:56-64, 501-512; G-01 master roadmap:896	Осознанный пробел (задокументирован); решение — отдельные этапы G/H; в Stage F не компенсировать
П-4	candidate_legacy: 9 постоянных отказов окружения	scripts/run_regression.py:534-550 (suite вне дефолта; 549+35)	Не маскировать и не поднимать в дефолт; держать в честном LEGACY-статусе
П-5	Копии delivery-пакетов в reviev-inbox-f1-c03/** (включая копию carrier_integration.py)	Каталоги reviev-inbox-f1-c03/historical_engine/**; pruned в drift-скане реестра	Не импортировать/не править; при необходимости — архивировать вне рабочей копии
П-6	Коллизии имён: G-01/G-02 (gap-IDs) vs F3-G01 (тест-ID) vs test_G01/test_G02 (параметры)	MASTER_…ROADMAP.md:896-897; F3 draft:160; decision_engine/tests/test_g_params_profiles.py:28,52	Использовать терминологический словарь раздела 3.3 в коммуникации Stage F
П-7	O(N²) provenance-конвейера HistoricalContextWiring на чтениях окон	Полная проверка отчёта на каждое чтение; кэш запрещён P-11 (historical_context_wiring.py; F0 §9.3 п.4)	Для больших датасетов — решение владельца о масштабе; не обходить без него
П-8	Артефакт scripts/tests/__pycache__/ в worktree (untracked)	git status: ?? scripts/tests/__pycache__/	Запускать тесты с PYTHONDONTWRITEBYTECODE=1 / -p no:cacheprovider либо чистить артефакты
П-9	Exit-семантика не ратифицирована (OD-2/OD-3) — parity-категория 7 не определена	F0 §8 категория 7; F0 §2 (OD-2/OD-3 — «до этапа G»)	Не закрывать категорию 7 в Stage F; консервативный инвариант только
13. Соблюдение обязательных ограничений
Проверка ограничений задачи Task 01 по фактическому состоянию:
●	Никаких изменений файлов репозитория — соблюдено. Разведка выполнялась только чтением; созданные настоящим заданием артефакты (спецификация, рисунки) размещены вне репозитория.
●	Никаких новых директорий и файлов в репозитории — соблюдено. git status не содержит новых путей от настоящей работы (untracked-список совпадает с предсуществовавшим, включая П-8).
●	Торговая логика, стратегические параметры и пороги — не изменялись (в разведке нет правок вообще).
●	Существующие контракты не изменялись ради упрощения интеграции. Спецификация опирается на контрактные точки (wiring provisioning, targets_for, DeliveryReport) как есть.
●	MOEX-STRATEGY-LAB не интегрируется. Repo-wide grep: 0 вхождений moex[-_]?strategy[-_]?lab / strategy_lab — интегрировать нечего.
●	Live execution / реальные брокерские операции — отсутствуют. Контур HE-3 конструктивно не может включить исполнение (три уровня защиты, раздел 4.6); candidate/ остаётся sandbox-only (USE_SANDBOX=True с RuntimeError-запретом отключения, candidate/config.py:162-163; install_order_guard — main.py:5655-5660).
●	Sandbox-only / virtual execution only — сохранено. Все рекомендации Stage F не изменяют EXECUTION_DISABLED и границы F0 §10.2.
●	Принятые компоненты Stage E не менялись. Baseline 23/23 не затронут; план SF-3 явно резервирует owner-видимую калибровку полов, а не тихое изменение.
14. Реестр ключевых источников
Основные файлы, на которых построены выводы спецификации (строки соответствуют HEAD 6e3c539).
Таблица 12. Реестр источников (выборка)
Источник	Место	Что подтверждает
historical_engine/virtual_integration.py	:160, :205-212, :352-355, :496-703, :627-641, :662-685, :851-913, :926-988	EXECUTION_DISABLED (3 уровня); VirtualRunConfig; сборка стека; sink 7 шагов; runner/finalize_audit
historical_engine/event_driver.py	:32-64, :93-118, :237-282, :524, :715-724	Порядок (event_time, FIGI); контракт результата sink; DeliveryReport; run(); синглтон-батчи
historical_engine/data_source.py	:11-102, :679	CSV V1; fail-closed загрузка; dataset_sha256
historical_engine/results.py	:290-1001	HistoricalRunSources/Collector/Result; MetricValue-статусы
historical_engine/event_certification.py	:170-310	Доверенный производитель сертификатов; причины отказов
historical_engine/carrier_integration.py	:177-179, :424, :804, :986, :1324/:1332, :1456, :1555	«Wiring не подключен (F0-OD-A)»; носитель; snapshot/restore; correlate_delivery_report
exit_glue/historical_context_wiring.py	:659-664, :314-336, :733-856, :872-891, :107-124	provision (7 идентификаторов); только DELIVERED; подлинность bound-события; пересчёт sha256; причины отказов
exit_glue/position_context_wiring.py	:35-41, :312-468	N-1 семантика; verify_fresh; отдельный канал конверта
exit_contracts/providers/historical_context_provider.py	:452-459, :582-605	Окно строго sequence_number < bound; причины провайдера
exit_contracts/historical_context.py	:321-346, :418-539	LookaheadError; HistoricalContextFactory.build; INSUFFICIENT_HISTORY
virtual_execution/composition.py	:277-291, :372-437, :471-867, :869-960	Корень композиции; режимы run; фазы события; fail-closed view-чтения
virtual_execution/engine.py	:91-123, :167-234, :469-519, :1185-1288	Протокол PositionStateSource; INV-1 EXECUTION_NOT_PERMITTED; window gate
runtime_orchestration/dispatcher.py	:139-143	targets_for — read-only источник якоря S-B
runtime_orchestration/tests/test_i_determinism.py	:267-280	Нулевая связность H.5 с historical_engine (purity)
execution_audit_glue/coordinator.py	:17-35, :171-211	5-шаговый протокол доставки; EI-GATE совместимость
scripts/run_regression.py	:260-289, :292-551, :534-550, :563-584	Suite-модель; 24 suite/23 дефолт; candidate_legacy; drift exit 3
HE_P16_STAGE_F0_PREFLIGHT_REPORT.md	§8 (:299-316), §9 (:320-354), §10 (:357-376), §11 (:379-384)	Parity-категории 1-10; no-lookahead механизмы; владение объектами; restore
HE_P16_STAGE_F2_PREFLIGHT_AND_DECISION_DOSSIER.md	§1.4, §3.3-3.4, §5, §7	N-1 семантика; варианты A1/A2; TC-2 трассировка; Q-1..Q-6
HE_P16_R1_F2_ARCHITECTURE_CLOSURE.md	:192, §2, §3, §4, §5	План правки 2 файлов; bootstrap/reset; S-B; batch-отказ
HE_P16_R1_F2_OWNER_DECISIONS.md	:92-103	Сводная таблица блокирующих решений
HE_P16_STAGE_F3_PARITY_ARCHITECTURE_DRAFT.md	§1-§9, §12, §13	A1-A10; типы сравнения; схема отчёта; причины; приёмка F3; зависимость от F2
HE_P16_R1_F3_ARCHITECTURE_CLOSURE.md	§1.1, §2, §3, §4, §5, §6	B-4/B-7/B-8 реализованы; 8 статусов; config_digest; O(N); slices
HE_P16_R1_INTEGRATED_ROADMAP.md	§1, §4, §5	Матрица состояний; параллелизация F2/F3-A; запрет слияния диффов
HE_P16_R1_4_POSIX_REGRESSION_REPORT.md	:35-36	23/23 PASS ×2 побитово (Stage E)
MASTER_ARCHITECTURE_RESEARCH_AND_IMPLEMENTATION_ROADMAP.md	:896-897, :1071-1087, :1261	G-01/G-02; мастер-Stage F (ExitResult); Gate F/J
HE_P16_STAGE_F1_IMPLEMENTATION_REPORT.md	§1-§3, §7, §8	Что доставил F1; граница доверия; что НЕ сделано
r1_2_protected_audit.py	:44-45	PROTECTED blob-пины wiring-файлов
Приложение А. Реестр suites регрессии (scripts/run_regression.py:292-551)
Таблица 13. Полный реестр suites (24 записи; 23 в дефолтном прогоне)
#	suite_id	target (pytest-путь)	Роль	В дефолте	floor
1	h3_strategy_runtime	Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests	CORE	да	150
2	h2_integrated_verified	Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests	CORE	да	159
3	exit_contracts	exit_contracts/tests	CORE	да	445
4	exit_glue	exit_glue/tests	CORE	да	85
5	runtime_orchestration	runtime_orchestration/tests	CORE	да	85
6	virtual_execution	virtual_execution/tests	CORE	да	312
7	virtual_position	virtual_position/tests	CORE	да	207
8	decision_engine	decision_engine/tests	CORE	да	180
9	decision_stream	decision_stream/tests	CORE	да	62
10	signal_interpretation	signal_interpretation/tests	CORE	да	53
11	risk_gate	risk_gate/tests	CORE	да	93
12	audit_ledger	audit_ledger/tests	CORE	да	145
13	execution_audit_glue	execution_audit_glue/tests	CORE	да	54
14	historical_engine	historical_engine/tests	CORE	да	766
15	h7_5_gate2_pre	verification/h7_5_gate2_pre/tests	VERIFICATION	да	89
16	h7_6_r2	verification/h7_6_r2	VERIFICATION	да	108
17	h7_6_r3	verification/h7_6_r3	VERIFICATION	да	259
18	h7_6_r4	verification/h7_6_r4	VERIFICATION	да	218
19	h7_6_r5	verification/h7_6_r5	VERIFICATION	да	128
20	h7_6_r6	verification/h7_6_r6	VERIFICATION	да	106
21	h7_6_r7	verification/h7_6_r7	VERIFICATION	да	82
22	h7_6_r8	verification/h7_6_r8	VERIFICATION	да	39
23	scripts_selftest	scripts/tests	VERIFICATION	да	119 (PLATFORM_VARIABLE)
24	candidate_legacy	tests (cwd=candidate)	LEGACY	нет	1 (LEGACY; 9 известных отказов)
Сумма floors STABLE (22 производственные suite) — ровно 3825: любое изменение состава тестов требует явной калибровки владельцем (HE_P16_R1_1_PASS_FLOOR_POLICY.md §3/§5/§7). После SF-3 сумма обновляется одной owner-видимой правкой.
