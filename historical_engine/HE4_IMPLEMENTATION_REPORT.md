# historical_engine/HE4_IMPLEMENTATION_REPORT.md
# SAMSUNG V4 — HISTORICAL ENGINE, TASK HE-4-IMPLEMENTATION-01
# HISTORICAL RUN RESULTS & METRICS COLLECTOR.
# IMPLEMENTATION — READ-ONLY / DETERMINISTIC.

Базовая линия: `0652fe85148c0f181aae5871cdfef98ce8b93e20` (ветка main;
HEAD совпадает побитово с требуемой, рабочее дерево чистое на момент
начала; проверка `git rev-parse HEAD` + `git status`).
Дата отчёта: 2026-12-12.

Назначение HE-4 (ТЗ §1): детерминированный read-only сборщик и
неизменяемая модель результатов исторического прогона. HE-4 фиксирует,
что контур HE-1/HE-2/HE-3 ФАКТИЧЕСКИ сделал — без изменения runtime,
без стратегической логики, без исполнения, без фабрикации торговых
результатов. Это исследовательский компонент, не торговый.

Ограничения проекта подтверждены и не нарушены: READ ONLY DATA /
RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY /
NO BROKER EXECUTION / NO AUTOMATIC EXECUTION ACTIVATION / STRATEGY LOGIC
UNCHANGED / NO THRESHOLD OPTIMIZATION / NO FILTER INSTALLATION.
Не выполнены commit/push/PR/merge.

---

## 1. Реализованные файлы

Только НОВЫЕ файлы (ни один существующий файл не изменён —
подтверждение в §8; `git status --short` до доставки: только untracked
новые файлы, `git diff HEAD` пуст):

| Файл | Назначение | Размер |
|---|---|---|
| `historical_engine/results.py` | Единственный production-модуль HE-4: MetricValue, 9 разделов результата, HistoricalRunResult, HistoricalRunSources (+ фабрика from_virtual_integration), HistoricalRunResultsCollector | 1542 строки |
| `historical_engine/tests/test_he4_results.py` | Тесты HE4-T01..T15 (ТЗ §8) + 7 дополнительных проверок | 1277 строк |
| `historical_engine/HE4_IMPLEMENTATION_REPORT.md` | Этот отчёт | — |

Никаких изменений в `historical_engine/__init__.py`, `clock.py`,
`data_source.py`, `event_driver.py`, `virtual_integration.py`,
существующих тестах и отчётах HE-1/HE-2/HE-3; никаких изменений в
H2/H3/H5/H6/H7.0/H7.1/H7.2.5/H7.3.1/H7.4/H7.5, glue, R2–R8 и H7.6
R2–R8.

## 2. Источники данных — ТОЛЬКО принятые публичные API

Каждое значение результата получено из существующего публичного
интерфейса (ТЗ §4; никаких приватных атрибутов — AST-тест HE4-T12):

| Данные | Публичный источник |
|---|---|
| Идентичность прогона | `RunIdentity` (AL-1, audit_ledger) — 12 identity-полей |
| Происхождение набора | `HistoricalDataset.manifest` (HE-1): dataset_sha256, schema_version, instruments, first/last, completeness |
| Правило порядка | `DeliveryReport.ordering_rule` (HE-2, verbatim) |
| События/доставка | `DeliveryReport` (HE-2): status, prepared/delivered, first/last, clock_final_time, stop_error, rejected_* |
| Решения | `DecisionJournal.all_records()` (H6; `decision_engine.journal`) — закрытая таксономия `DecisionKind` |
| Слой DECISION_STREAM | `ReaderJournal.all_records()` (H7.0) через `VirtualIntegration.layer_journals` |
| Сигналы | `SignalJournal.all_records()` (H7.1); `signal_kind` из payload `SignalRecord.as_dict()`; закрытый словарь `SIGNAL_KIND_VALUES` |
| Риск | `RiskJournal.all_records()` (H7.2.5); `verdict_status` из payload `RiskVerdict.as_dict()`; закрытый словарь `VERDICT_STATUS_VALUES` |
| Позиции | `PositionJournal.all_records()` (H7.3.1) + опционально `VirtualPositionManager.position_view(rid).status` |
| Исполнение | `ExecutionJournal.all_records()` (H7.5) + `ExecutionEngine.snapshot()` (execution_enabled, order_count, fill_count, pending_order_count, journal_count, blocked_runtime_instances) |
| Причины order_not_created | payload `OrderNotCreatedOutcome.as_dict()["reason"]`; закрытый словарь `EXECUTION_REASON_CODES` |
| Канонизация | `validators.canonical.canonical_json/canonical_sha256` (H.2, единственная принятая) |

Закрытые словари таксономий ИМПОРТИРУЮТСЯ, а не переопределяются
(decision_engine, decision_stream, signal_interpretation, risk_gate,
virtual_position, virtual_execution). Неизвестный kind/статус/причина —
типизированный fail-closed отказ (`HistoricalRunRecordError`); никакого
«тихого» перекатегоризования.

## 3. Модель результата и семантика метрик (ТЗ §5/§6)

`HistoricalRunResult` — frozen dataclass из 9 разделов (все с
`as_dict()`), schema_version = `historical_run_result_v1`:

1. **run_identity** (§A) — 12 полей RunIdentity + dataset_sha256 +
   stream_epoch + source_label.
2. **dataset_provenance** (§A) — манифест HE-1 verbatim (включая
   instrument entries; source_name — basename из манифеста HE-1,
   абсолютные пути исключены на уровне HE-1) + ordering_rule.
3. **event_processing** (§B) — РАЗЛИЧЕНИЕ передачи и обработки:
   events_submitted = prepared_event_count (план HE-2);
   events_processed = delivered_count (подтверждённая обработка без
   отказа, контракт HE-2-A); events_not_processed = разность;
   events_rejected = 1 при rejected_event_id; dispatch_failures =
   фактические записи delivery_failure (DecisionJournal H6 +
   ReaderJournal H7.0); processing_errors = фактические
   диагностические записи ошибок по слоям (reader_evaluation_error,
   interpreter_evaluation_error, risk_gate_integrity_violation,
   risk_gate_evaluation_error, position_data_violation,
   position_evaluation_error, protocol_violation,
   execution_protocol_violation, execution_evaluation_error);
   DECISION_ERROR учитывается в decision_statistics.decision_errors и
   в processing_errors НЕ дублируется.
4. **decision_statistics** (§C) — решения ФАКТИЧЕСКОГО DecisionEngine
   (DecisionJournal): permitted = ENTRY_CANDIDATE + EXIT_CANDIDATE;
   rejected = ENTRY_REJECTED + EXIT_REJECTED; no_decision =
   NO_DECISION; errors = DECISION_ERROR; by_kind — значимые нули
   закрытой таксономии Q-6; non_decision_records (reset /
   delivery_failure / cadence_not_selected) — отдельно; отдельный слой
   DECISION_STREAM (ReaderJournal, 7 закрытых kind'ов).
5. **signal_statistics** (§D) — только фактические выдачи
   SignalInterpreter: signals_total + by_signal_kind (ENTRY_SIGNAL /
   EXIT_SIGNAL / NO_SIGNAL / ERROR_SIGNAL) + audit-only kind'ы
   (reset / reset_repeat / interpreter_evaluation_error). Сигналы НЕ
   выводятся из произвольных данных событий.
6. **risk_statistics** (§E) — фактические вердикты RiskGate:
   permitted / blocked / indeterminate / error + audit-only kind'ы.
   Поведение RiskGate не изменяется.
7. **execution_statistics** (§F) — для конфигурации HE-3 корректное
   представление: execution_enabled=False (сверка с
   ExecutionEngineSnapshot, fail-closed при расхождении);
   execution_disabled=True; order_creation_permission =
   `EXECUTION_NOT_PERMITTED` (публичная причина закрытого словаря H7.5,
   ED-18) — представление КОНФИГУРАЦИИ, а не «неудачной сделки» и не
   убытка стратегии; orders_created / fills_created — значимые нули из
   snapshot; fills_applied / orders_cancelled — счётчики записей
   журнала; by_record_kind — 11 закрытых kind'ов;
   order_not_created_by_reason — 14 закрытых причин;
   execution_not_permitted_count.
8. **position_statistics** (§G) — open_positions / flat_positions —
   MetricValue: MEASURED только от переданного публичного источника
   `position_view(rid).status`; без источника — ЯВНО UNAVAILABLE (не
   ноль); by_view_status + by_record_kind (7 закрытых kind'ов) +
   transitions_by_kind (8 закрытых transition_kind);
   completed_trades — NOT_COLLECTED (ратифицированного публичного
   интерфейса завершённых сделок в поставке нет; определение не
   установлено).
9. **profitability_metrics** (§6) — realized_pnl / win_rate /
   profit_factor / max_drawdown / sharpe_ratio / average_trade_return:
   НЕ вычисляются. При нуле virtual fills (конфигурация HE-3) —
   ЯВНО UNAVAILABLE (никаких нулей); при наличии fills в будущем
   прогоне — NOT_COLLECTED (определения не ратифицированы).

`MetricValue` — явное состояние каждого скаляра: MEASURED (число
обязано присутствовать) / UNAVAILABLE (источник есть, данных нет) /
NOT_APPLICABLE / NOT_COLLECTED (нет ратифицированного определения или
публичного источника). Zero и unavailable структурно различимы
(HE4-T09/T10).

## 4. Детерминизм и digest (ТЗ §7)

* Все структуры frozen; отображения упакованы в MappingProxyType.
* Порядок: таксономии — в объявленном порядке закрытых словарей;
  инструменты — канонический порядок манифеста HE-1 (сортировка по
  FIGI); время/случайность/окружение/пути машины не используются
  (AST-тесты HE4-T13/T14/T15 + поведенческие проверки).
* Канонизация — единственная принятая H.2:
  `canonical_json = json.dumps(sort_keys=True, separators=(",", ":"),
  ensure_ascii=True, allow_nan=False)` с отклонением не-JSON типов.
* **result_sha256** = `canonical_sha256(as_dict() БЕЗ поля
  result_sha256)`. Включено РОВНО: schema_version + все 9 разделов
  verbatim. Исключено: само значение хеша (самохеширование невозможно),
  любые пути машины, системное время, случайные значения, содержимое
  исходных CSV сверх манифеста HE-1.
* Проверено: повторный collect на тех же sources — бит-в-бит (HE4-T05/
  T06); два независимых ПОЛНЫХ прогона (новые сборки контура, новые
  процессы) — побитово одинаковый canonical_json
  (sha256 `79dcf290ba69f0d9d3c6ebc98338516b83aa3732ca291cfa701bf47eb8af06e1`,
  длина 10924 — контрольное значение этой машины/этого контура).

Перекрёстные проверки целостности источников (fail-closed):
report.dataset_sha256 == manifest.dataset_sha256;
report.execution_run_id == run_identity.execution_run_id;
report.prepared_event_count == manifest.total_bar_count (план HE-2 =
РОВНО одно BAR_CLOSED на бар);
engine_snapshot.journal_count == execution_journal.count();
execution flag == snapshot.execution_enabled;
journal.count() == len(all_records()) для каждого журнала.

## 5. Тесты (ТЗ §8) — фактические результаты

Команда: `python -m pytest historical_engine/tests -q`
(интерпретатор: `/home/z/my-project/work/py3116_he4/bin/python3.11`).

**Среда выполнения: Linux (контейнер), CPython 3.11.6,
Linux-5.10.134-013.15.kangaroo.al8.x86_64-x86_64-with-glibc2.41,
pytest 9.2.0. ВАЖНО: проверка выполнена на Linux/Python 3.11.6 и НЕ
заменяет Windows-верификацию владельца.**

Фактические результаты (2026-12-12):

* Базовая линия `0652fe8` ДО изменений: **279 passed**.
* Полный набор ПОСЛЕ добавления HE-4: **301 passed, 0 failed,
  0 skipped, warnings нет** (279 существующих без единой регрессии
  + 22 новых теста HE-4).

Список фактически выполненных новых тестов
(`historical_engine/tests/test_he4_results.py`):

| Тест | Покрытие ТЗ §8 |
|---|---|
| test_he4_t01_empty_input_represented_truthfully | п.1 Empty input (+ п.5 идемпотентность) |
| test_he4_t02_valid_minimal_run_collected | п.2 Valid minimal historical run (реальный контур HE-3, 1 инструмент) |
| test_he4_t03_multiple_instruments | п.3 Multiple instruments (реальный прогон, 2 инструмента) |
| test_he4_t04_deterministic_ordering | п.4 Deterministic ordering (FIGI-порядок манифеста, порядок таксономий) |
| test_he4_t05_repeated_run_identical_result | п.5 Repeated identical input → identical result (два полных прогона) |
| test_he4_t06_source_inputs_unchanged | п.6 Source input remains unchanged (digests/манифест/report до/после) |
| test_he4_t07_execution_disabled_representation | п.7 Execution-disabled run is represented correctly |
| test_he4_t08_no_virtual_orders_or_fills_fabricated | п.8 No VirtualOrder/VirtualFill fabricated |
| test_he4_t09_missing_source_is_unavailable_not_zero | п.9 Missing source data → unavailable |
| test_he4_t10_zero_distinguished_from_unavailable | п.10 Zero vs unavailable |
| test_he4_t11_invalid_input_fails_closed | п.11 Invalid input fails closed (17 негативных подслучаев с reason_code) |
| test_he4_t12_no_private_api_usage | п.12 No private API usage (AST + текст) |
| test_he4_t13_no_filesystem_writes | п.13 No filesystem writes (AST + поведенческая) |
| test_he4_t14_no_system_time_dependency | п.14 No system-time dependency (AST + все метки из набора) |
| test_he4_t15_no_broker_live_execution_dependency | п.15 No broker/live execution dependency (AST + отсутствие конструкций включения исполнения) |
| test_he4_digest_covers_full_payload | контракт result_sha256 |
| test_he4_result_immutability | неизменяемость результата/разделов/отображений |
| test_he4_metric_value_validation | MetricValue: закрытый набор состояний, MEASURED-инварианты |
| test_he4_synthetic_stopped_run_representation | честное представление STOPPED_RUNTIME_REJECTION |
| test_he4_profitability_not_collected_branch_when_fills_present | ветка NOT_COLLECTED (synthetic; НЕ демонстрация торговли) |
| test_he4_factory_from_virtual_integration_public_only | фабрика = ручная сборка из тех же публичных объектов; отказ на посторонних объектах |
| test_he4_full_payload_json_safe_and_canonical | canonical_json стабилен, все разделы присутствуют |

Синтетические fixtures (фальш-журналы с публичным контрактом
all_records/count, синтетические DeliveryReport/HistoricalDataset/
RunIdentity/ExecutionEngineSnapshot через публичные конструкторы)
используются ТОЛЬКО для collector-специфичных сценариев и НЕ заявляются
демонстрацией доходности или реальной торговой стратегии (ТЗ §8).
Реальные прогоны используют принятый fixture-контур HE-3
(runtime_test_blocks, execution disabled).

## 6. Явные ограничения (ТЗ §11)

1. **Верификация НЕ Windows**: тесты выполнены на Linux/CPython 3.11.6
   (см. §5). Владельческая Windows/Python 3.11 проверка H7.6 R2–R8
   остаётся отдельной и не затрагивается.
2. **completed_trades**: ратифицированного публичного интерфейса
   завершённых сделок в принятой поставке нет; метрика NOT_COLLECTED,
   а не вычисленная.
3. **Метрики доходности** (pnl/win rate/profit factor/drawdown/Sharpe/
   средняя доходность) НЕ вычисляются вообще (ТЗ §6/§9): при
   disabled-конфигурации — UNAVAILABLE; при наличии fills —
   NOT_COLLECTED до ратификации определений владельцем.
4. **Результат HE-3** в текущей поставке — это честное
   disabled-представление (EXECUTION_NOT_PERMITTED, ноль ордеров/fills,
   FLAT-позиции), НЕ «неудачная торговля» и НЕ убыточная стратегия.
5. **DELIVERY_STATUS_VALUES** — документированный набор HE-2
   (DELIVERED / STOPPED_CLOCK_ERROR / STOPPED_DELIVERY_ERROR /
   STOPPED_RUNTIME_REJECTION); неизвестный статус — fail-closed
   (расширение набора — отдельное решение владельца).
6. **record_index/payload-поля** beyond закрытых словарей (например,
   содержимое fill_created payload) не интерпретируются — только
   подсчёт по закрытым kind'ам; никакой семантики сверх принятой.
7. HE-4 не реализует (ТЗ §9): production BlockExecutors, стратегию,
   профили, TOP-10, fees/slippage, intrabar SL/TP, оптимизацию,
   walk-forward, persistence, recovery, export, оркестрацию бэктестов.

## 7. Безопасность

* Исполнение НЕ включается: ни одной конструкции ExecutionConfig,
  VirtualOrder, VirtualFill в results.py (AST-тест HE4-T15); сборщик не
  создаёт и не мутирует события, ордера, позиции.
* Записей файлов нет, persistence/resume/checkpoint нет (ТЗ §2/§7):
  HE-4 — чистая функция от явно переданных публичных источников.
* Системных часов, случайности, окружения, сети, потоков нет
  (AST-тесты HE4-T13/T14/T15; греп-скан production-модуля — ноль
  совпадений по шаблонам datetime.now/time.time/monotonic/random/uuid/
  secrets/os./open(/pathlib/socket/requests/urllib/subprocess/
  threading/asyncio/execution_enabled=True/…).
* Приватных API нет (AST-тест HE4-T12: underscore-атрибуты — только
  собственные внутренние помощники через self/cls и dunder).
* Источники не мутируются (HE4-T06: digests/манифест/report до/после
  идентичны).

## 8. Подтверждение неизменности существующих файлов

`git status --short` на базовой линии `0652fe8` после реализации:
только три untracked файла (`historical_engine/results.py`,
`historical_engine/tests/test_he4_results.py`,
`historical_engine/HE4_IMPLEMENTATION_REPORT.md`);
`git diff HEAD` пуст — ни один отслеживаемый файл не изменён.
Публичная поверхность существующих модулей не затронута
(`historical_engine/__init__.py` не изменялся; conftest-гейт
`historical_engine.__stage__ == "HE-1"` проходит).
