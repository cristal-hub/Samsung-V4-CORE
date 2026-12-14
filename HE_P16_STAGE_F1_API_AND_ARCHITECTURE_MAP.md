# HE-P16 — STAGE F1 API AND ARCHITECTURE MAP
# КАРТА ПУБЛИЧНОЙ ПОВЕРХНОСТИ И АРХИТЕКТУРЫ STAGE F1 (пополнено Correction 01;
# обновлено Correction 02 — payload parity API)

**HEAD-контекст:** карта составлена на baseline Correction 01
`a747ab68dcf0587df845b9db629cc23011b76a26`; актуализация Correction 02
выполнена на текущем HEAD `237f82df03a3c8516d63807ad1766741adfdf70e`.
**Назначение:** единая карта того, что F1 добавляет, что использует, что
НЕ трогает; модель коммитов и потоков restore/корреляции; разграничение
контрактов H.3 stream / H.3 container / Stage E progression.
Документ не заменяет ТЗ и отчёты — он навигационная карта для владельца
и последующих этапов (F2/F3).

---

## 1. Модули F1 и их публичная поверхность

### 1.1 `historical_engine/event_certification.py` — ЕДИНСТВЕННЫЙ доверенный producer (F0-OD-B)

| Элемент | Контракт |
|---|---|
| `certify_accepted_bar_closed(*, event: RuntimeEvent, outcome: DispatchOutcome, instance: RuntimeInstance) -> CertifiedAcceptedEvent` | Единственный путь сборки сертификата вне exit_contracts. Принимает ТОЛЬКО реальные типы; успешный исход (`accepted=True && reason_code=="OK" && kind=="event"`); перекрёстная сверка identity (outcome↔instance↔event); доказательство принятия по append-only журналу (РОВНО ОДНА запись с полным набором журнальных полей); ТОЛЬКО BAR_CLOSED |
| `EventCertificationError(reason_code=…)` | Закрытый словарь 14 причин: `EVENT_NOT_RUNTIME_EVENT`, `OUTCOME_NOT_DISPATCH_OUTCOME`, `INSTANCE_NOT_RUNTIME_INSTANCE`, `OUTCOME_NOT_ACCEPTED`, `OUTCOME_REASON_NOT_OK`, `OUTCOME_KIND_NOT_EVENT`, `OUTCOME_INSTANCE_MISMATCH`, `RUNTIME_INSTRUMENT_MISMATCH`, `RUNTIME_EXECUTION_RUN_MISMATCH`, `OUTCOME_STATE_VERSION_INVALID`, `OUTCOME_STREAM_EPOCH_MISMATCH`, `TRACE_RECORD_NOT_FOUND`, `TRACE_RECORD_AMBIGUOUS`, `EVENT_TYPE_NOT_QUALIFYING` |
| `EVENT_CERTIFICATION_REASON_CODES` | Кортеж закрытого словаря |

Честная граница доверия: certification — контракт доверия, НЕ
криптография (граница сужена технически: монополия + AST + перекрёстная
сверка журнала; payload в журнал не входит — ловится пост-фактум
корреляцией).

### 1.2 `historical_engine/carrier_integration.py` — контур, sink, корреляция

| Элемент | Контракт |
|---|---|
| `BarProgressionCarrierRuntime(*, block_instance_id, instance, stream_epoch, opened_event_anchor)` | Контур Stage E носителя для ОДНОГО runtime instance (F0-AR-3: ровно один block_instance_id). Собственный контейнер — публичный `RuntimeState` H.3; состояние живого экземпляра НЕ модифицируется |
| `.observe_accepted(*, event, outcome) -> Optional[CertifiedAcceptedEvent]` | BAR_CLOSED: certify → parity-наблюдение payload (`_accepted_bar_parity`: RAW значения payload ТОЛЬКО с объекта события, обработанного runtime — Correction 02) → advance (Stage E codec) → коммит события и persisted-формы документа ОДНИМ `with_committed_event` (атомарность ВНУТРИ контура). Другой принятый тип: коммит без прогрессии, `None` (контракт §6.8.4, НЕ refusal). Отказ/не-accepted/reset: typed refusal, состояние побитово неизменно |
| `.snapshot() / .restore_snapshot(envelope)` | Штатный конверт H.3; строгий restore: validate → ACTIVE → identity == → rebuild+integrity → epoch → зеркало курсора живого экземпляра → строгий `BarProgressionCodec.restore` (полный expected_*) → `StateDocumentCodec.load`; замена внутренних объектов только после всех шагов |
| `.certification_log` / `.parity_log` (Correction 02) / `.progression_view()` / `.state_payload()` / `.state_sha256()` | Read-only представления (лента сертификатов сегмента; лента parity-наблюдений payload принятых BAR_CLOSED — 1:1 с сертификационной лентой, сегментная семантика как у сертификатов; строгий restore-пересборка; canonical payload; отпечаток) |
| `CertifiedProgressionSink(*, event_loop, carriers)` | runtime_sink HE-2: синглтон-батч, РЕАЛЬНАЯ обработка `SequentialEventLoop.run`, исход РОВНО один (P-7), адресат привязан к контуру; отказ runtime → результат драйверу как есть (HE-2-A); отказ контура/producer → проброс (STOPPED_DELIVERY_ERROR) |
| `correlate_delivery_report(*, certificates, carrier, report, parity_records=None)` | Пост-фактум сверка (F0-OD-C, вариант C1): статус РОВНО DELIVERED; счётчики согласованы; run/epoch равны; лента == принятые **BAR_CLOSED** записи инструмента (Correction 01: объём сравнения == объём сертификации); **PAYLOAD PARITY (Correction 02): ВСЕ ПЯТЬ OHLCV-полей каждой записи == parity-наблюдению (типы int/float, bool запрещён; конечность NaN/±Inf запрещены; точное равенство — без округления/допусков/нормализации); неполное/перепутанное покрытие наблюдений — CORRELATION_PARITY_COVERAGE_MISMATCH**; progression == лента; любое расхождение в сравниваемом объёме — `CorrelationMismatchError`; сводка: `payload_parity="VERIFIED"`, `parity_fields_compared`, `parity_observation_count` |
| `AcceptedBarParity` (Correction 02) | Иммутабельное наблюдение payload ПРИНЯТОГО BAR_CLOSED события (event_id, sequence_number, open, high, low, close, volume — RAW). Создаётся ТОЛЬКО в observe_accepted после успешного исхода и сертификации; альтернативных источников нет (ни отчёт, ни caller-supplied значения) |
| `CarrierIntegrationError` / `CorrelationMismatchError` / `CARRIER_INTEGRATION_REASON_CODES` | Закрытый словарь 25 причин (CONTOUR_*, SINK_*, CORRELATION_*, PARITY_PAYLOAD_INVALID; Correction 02: 22 → 25 — ровно три кода payload parity) |

### 1.3 Тестовые файлы ( слой [FIXTURE] / tests — не production)

`stage_f1_fixtures.py` (фабрики: `assemble_f1_instance` — с Correction 01
аддитивным параметром `activate: bool = True`; `make_f1_loop`;
`make_bar_source`; `build_f1_dataset`; `assemble_f1_driver`;
`anchor_of_first_event`), 7 тестовых модулей (6 прежних, 96 суммарно
тестов с Correction 01; список и счёт — TEST_REPORT).

---

## 2. Архитектурная схема (что с чем связано)

```
HistoricalEventDriver (HE-2, BAR_CLOSED-only план, SimulationClock)
        │  синглтон-батч (event,)
        ▼
CertifiedProgressionSink (F1)  ── держит {runtime_instance_id: carrier}
        │  (1) result = SequentialEventLoop.run((event,))        [H.5]
        │         └─ EventDispatcher.dispatch(event)             [H.5]
        │              └─ RuntimeInstance.process_event(event)   [H.3]
        │                   └─ self._state = new_state           ← КОММИТ №1 (runtime)
        │  (2) отказ? → результат драйверу как есть (HE-2-A), observe НЕ вызывается
        │  (3) outcome == outcomes[0]; carrier по runtime_instance_id
        ▼
BarProgressionCarrierRuntime.observe_accepted(event, outcome)      [F1]
        ├─ certify_accepted_bar_closed(...)                        [F1 producer]
        │    └─ доказательство по RuntimeInstance.execution_trace()
        ├─ BarProgressionCodec.advance(document, certificate)      [Stage E, НЕ ИЗМЕНЁН]
        └─ RuntimeState.with_committed_event(event,
                block_updates={block_id: codec.persist(document)}) ← КОММИТ №2 (контур)
             └─ integrity_check → замена self._state/self._document

Пост-фактум (после завершения прогона):
correlate_delivery_report(certificates, carrier, DeliveryReport)   [F1]
        └─ лента ⊕≡ BAR_CLOSED-записи отчёта ⊕≡ progression носителя
```

**МОДЕЛЬ КОММИТОВ (Correction 01, честно):** коммит №1 и коммит №2 —
ДВА ОТДЕЛЬНЫХ коммита РАЗНЫХ контейнеров. Окно между ними неатомарно;
терминация в окне → экземпляр впереди ровно на одно событие; живой
процесс синхронизируется завершением observe; на границе долговечности
рассогласование пары снапшотов владельца ловится зеркалом курсора
fail-closed (оба направления). Устранение окна требует изменения
защищённой архитектуры H.3 → `GAP-F1-C01-01` / `OD-F1-C01-01`.
**F1 НЕ заявляет атомарность пары «runtime commit ↔ carrier commit».**

**Поток рестарта (контракт контура):** владелец восстанавливает
ЭКЗЕМПЛЯР из его собственного снапшота ПЕРВЫМ, затем контур — строго
(зеркало курсора сравнивает точку потока обоих). Доказательства исходов
A/B/reverse — `test_stage_f1_correction01_audit.py`.

---

## 3. Границы импорта (AST-закреплено, allowlist)

| Модуль | Разрешено | Запрещено (defense in depth) |
|---|---|---|
| `event_certification` | stdlib typing, `runtime_orchestration.dispatcher`, `exit_contracts.carriers`, `strategy_runtime.events/.instance` | composition/strategy/audit корни, сеть/clock/random/env |
| `carrier_integration` | stdlib typing, `runtime_orchestration.dispatcher/.event_loop`, `exit_contracts.carriers/.state_document`, `historical_engine.event_certification` (единственный импортёр), `historical_engine.event_driver` (только `EventDriverInputError`), `strategy_runtime.events/.instance/.state` | те же + `virtual_execution.composition`, `historical_engine.virtual_integration`, брокерские/сетевые токены |

`historical_engine/__init__.py` НЕ расширялся (protected surface HE-1);
F1-модули импортируются как прямые подмодули (прецедент
`exit_contracts/carriers/`).

---

## 4. Разграничение трёх контрактов «последовательности» (Correction 01, замечание 2)

| Контракт | Правило | Где закреплено | Кто может видеть gap |
|---|---|---|---|
| **H.3 RuntimeInstance — принятый поток событий** | `sequence_number == last_sequence + 1`; иначе `OutOfOrderEvent` → dispatcher → `H3_REJECTED` | `instance.py:453-461`; нумерация источника 1..N непрерывна (`bar_source.py`) | Никто в F1-конвейере: отказ не доходит до контура (sink не наблюдает) |
| **H.3 RuntimeState — контейнер состояния** | `integrity_check`: `last_event.sequence_number == events_processed` («нумерация начинается с 1 и непрерывна») | `state.py:312-318` | Контур контура: коммит gap невозможен структурно |
| **Stage E BarProgressionState — прогрессия** | Gaps РАЗРЕШЕНЫ; «разности sequence_number НИГДЕ не вычисляются»; `progression_count` инкрементируется каждым принятым BAR_CLOSED | `bar_progression.py:451-452` (§6.8.2) | Сам Stage E codec — прямым прогоном доказано (`test_c01_stage_e_codec_gap_tolerance_unchanged`) |

**Инвариант контура** `event.sequence_number == self._state.events_processed + 1`
(`CONTOUR_SEQUENCE_CONTINUITY_MISMATCH`) — это условие ПОЛНОТЫ НАБЛЮДЕНИЯ
контуром всего принятого потока (зеркало (a)+(b)), а НЕ ограничение
семантики (c). Stage E не изменялся (SHA подтверждён). Через реальную
обработку условие нарушено быть не может; отказ возможен только при
злоупотреблении контуром (пропуск наблюдения) — и тогда fail-closed в
точке наблюдения, а не отложенный `StateIntegrityError` или молчаливая
рассинхронизация зеркала при restore.

**Корреляция (Correction 01, замечание 3):** сравниваемый объём =
объём сертификации producer'а — только принятые BAR_CLOSED записи
инструмента. Контракт отчёта допускает записи других типов
(`DeliveryRecord.event_type`); штатный HE-2 драйвер формирует только
BAR_CLOSED (`_stream_events`, §7 HE-2). Non-BAR запись: не parity-отказ,
не двигатель прогрессии, видна в сводке (`non_bar_closed_records_skipped`).

---

## 5. Что F1 НЕ делает (границы неизменны после Correction 01)

* НЕ модифицирует живое состояние `RuntimeInstance` (нужен production
  block executor + изменение Definition — вне скоупа);
* НЕ подключает `PositionContextWiring.provision`, НЕ собирает композицию
  (F0-OD-A / F2), НЕ активирует EXECUTION_DISABLED;
* НЕ следует сбросам (`CONTOUR_RESET_NOT_SUPPORTED`, OD-10);
* НЕ мигрирует/чинит/откатывает состояние (OD-10: никаких
  repair/fallback);
* НЕ заявляет криптографическую подлинность сертификатов;
* НЕ заявляет атомарность пары коммитов runtime↔carrier (Correction 01);
* НЕ меняет Stage B–E контракты, H.3, Dispatcher, EventLoop, Composition
  (SHA-аудит 26 PASS / 0 FAIL / 0 SKIP).

---

## 6. Быстрые ссылки на доказательства

| Утверждение | Тест(ы) |
|---|---|
| Цепочка §15 (реальное событие → … → корреляция) | `test_f1_full_chain_real_processing_to_correlation` |
| Два коммита, окно, терминация | `test_c01_commits_are_separate…`, `test_c01_termination_in_window_runtime_ahead_carrier_unchanged` |
| Исходы рестарта A/B/reverse | `test_c01_termination_in_window_consistent_pair_restart_resumes`, `…_desynced_pair_restore_refused`, `…_misalignment_reverse_direction_refused` |
| Gap запрещён runtime'ом | `test_c01_real_runtime_rejects_sequence_gap_before_carrier` |
| Stage E gaps не тронуты | `test_c01_stage_e_codec_gap_tolerance_unchanged` |
| Смешанный отчёт / non-BAR | `test_c01_mixed_report_non_bar_record_not_missing_certificate`, `…_progression_view_untouched_by_non_bar` |
| Монополия producer'а / AST-границы | `test_stage_f1_import_boundaries.py` (16) |
| Строгий restore / tampering | `test_stage_f1_restore_tampering.py` (15) |
