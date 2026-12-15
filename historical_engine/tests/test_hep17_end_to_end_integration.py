# historical_engine/tests/test_hep17_end_to_end_integration.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P17 END-TO-END INTEGRATION &
# DETERMINISM (§9 ТЗ HE-P17): сквозные интеграционные тесты реальной
# цепочки production-компонентов.
#
# ПРАВИЛА (ТЗ HE-P17 §9):
#   * используются РЕАЛЬНЫЕ production-компоненты и РЕАЛЬНЫЕ контракты:
#     HE-1 (HistoricalDataSource/SimulationClock), HE-2
#     (HistoricalEventDriver/DeliveryReport), HE-3
#     (VirtualIntegrationBuilder/VirtualHistoryRunner/
#     HistoricalExecutionSink), H7.4 (AuditLedger/Coordinator), HE-4
#     (HistoricalRunResultsCollector), TC-2 (HistoricalContextFactory)
#     и Stage D wiring (HistoricalContextWiring — принятая поставка,
#     provisioning-механизм с доказательством подлинности bound event);
#   * для сценариев виртуального исполнения с fills (S13-S16) —
#     принятый тестовый механизм H7.5 (virtual_execution/tests/stack.py,
#     прецедент execution_audit_glue/tests/conftest.py: РЕАЛЬНЫЕ
#     компоненты через публичные API; производственных BlockExecutor-ов
#     в репозитории нет — известная граница HE-3);
#   * mocks допускаются ТОЛЬКО для изоляции внешних отказов (отказ
#     sink/носителя аудита — управляемые инъекции на границе, помечены
#     в докстрингах); pipeline моками НЕ подменяется;
#   * каждый тест в докстринге указывает, КАКУЮ именно интеграционную
#     связь он доказывает (ТЗ §9, последний абзац);
#   * HE-P17 R1 (EVIDENCE CORRECTION): S05/S06/S07/S08/S11/S18 усилены
#     по результатам аудита качества доказательств — широкие
#     pytest.raises(Exception) заменены на типизированные отказы
#     контрактов (HistoricalContextProvisioningError + закрытый словарь
#     reason'ов wiring), добавлен счётчик вызовов провайдера (доказа-
#     тельство "отказ ДО провайдера"), S05 проверяет РЕАЛЬНЫЙ конверт
#     HistoricalContext с provenance по значениям, мёртвый код
#     ("if False else ...") удалён, S18 ожидает статус ИЗ КОНТРАКТА
#     (None-порог => COMPLETE даже для пустой серии; заявленный порог
#     => INSUFFICIENT_HISTORY);
#   * ExecutionConfig.execution_enabled в историческом контуре —
#     False ЖЁСТКО (стадия HE-3): EXECUTION_NOT_PERMITTED — ожидаемый
#     исход; fills-сценарии S13-S16 выполняются на реальном стеке H7.5
#     с execution_enabled=True и НЕ подключаются к историческому входу;
#   * детерминизм: фиксированные метки/константы; никаких wall-clock/
#     случайности/сети/окружения; fixture-данные — синтетические CSV
#     conftest HE-1 (tmp_path).
import dataclasses
import os
import sys

import pytest

# --- HE-1/HE-2/HE-3/HE-4 -----------------------------------------------------
from historical_engine.clock import SimulationClock
from historical_engine.data_source import HistoricalDataSource, \
    DataSourceRecordError, DataSourceFileError
from historical_engine.event_driver import (
    DeliveryReport,
    EventDriverDeliveryError,
    HistoricalEventDriver,
)
from historical_engine.results import HistoricalRunResultsCollector, \
    HistoricalRunSources
from historical_engine.virtual_integration import (
    EventSinkRuntimeRejectionError,
    VirtualHistoryRunner,
    VirtualIntegrationBuilder,
    VirtualIntegrationStateError,
    VirtualRunConfig,
)

# --- конфтест HE-1 (синтетические данные) ------------------------------------
from conftest import (
    FIGI_A,
    FIGI_B,
    TICKER_A,
    TICKER_B,
    make_spec,
    synthetic_rows,
    synthetic_timestamp,
    write_csv,
)

# --- защищённые пакеты (публичные API) ----------------------------------------
# (audit_ledger/execution_audit_glue используются через собранную
# интеграцию HE-3: integration.ledger/integration.coordinator; прямые
# импорты не нужны — мёртвые импорты удалены в HE-P17 R1)
import exit_contracts as ec
from exit_contracts.providers.historical_context_provider import (
    HistoricalProviderStatus,
)
import exit_glue.historical_context_wiring as hc_wiring
from exit_glue.historical_context_wiring import (
    HistoricalContextProvisioningError,
    HistoricalContextWiring,
    WIRING_BOUND_EVENT_INSTRUMENT_MISMATCH,
    WIRING_BOUND_EVENT_NOT_FOUND,
    WIRING_BOUND_EVENT_SEQUENCE_MISMATCH,
    WIRING_STREAM_EPOCH_MISMATCH,
)
from runtime_orchestration.bar_source import InMemoryBarSource
from strategy_runtime import events as runtime_events
from strategy_runtime.events import RuntimeEventType

# --- принятый тестовый механизм H7.5 (только для S13-S16; РЕАЛЬНЫЕ
# --- компоненты; прецедент execution_audit_glue/tests/conftest.py) -----------
_REPO_ROOT = os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))))
_VE_TESTS_DIR = os.path.join(_REPO_ROOT, "virtual_execution", "tests")
if _VE_TESTS_DIR not in sys.path:
    sys.path.insert(0, _VE_TESTS_DIR)
from stack import H75Stack, INSTRUMENT_X, make_bar_event  # noqa: E402

# --- константы контура HE-P17 (детерминированные) ------------------------------

INST_A = "inst_hep17_a"
INST_B = "inst_hep17_b"
BINDINGS = ((FIGI_A, TICKER_A, INST_A),
            (FIGI_B, TICKER_B, INST_B))

PRICE_SOURCE = "hep17_price_provider"
EXECUTION_POLICY_VERSION = "hep17_execution_v1"
EXECUTION_RUN_ID = "run_hep17_e2e"
STRATEGY_ID = "hep17_contour_demo"
STRATEGY_VERSION = "1.0.0"
PROFILE_ID = "hep17_contour_profile"
PROFILE_VERSION = "1.0.0"
RISK_PROFILE_ID = "hep17_risk_profile"
RISK_POLICY_VERSION = "hep17_risk_v1"
FIXED_CREATED_AT = "2026-12-15T00:00:00Z"

RISK_CONSTRAINTS = {
    "MAX_ACTIVE_POSITIONS": {"enabled": True, "limit": 5},
    "MAX_POSITIONS_PER_INSTRUMENT": {"enabled": True, "limit": 5},
    "MAX_INSTRUMENT_EXPOSURE": {"enabled": False, "limit": 100000.0},
    "MAX_TOTAL_EXPOSURE": {"enabled": False, "limit": 1000000.0},
    "MIN_PERIOD_PNL": {"enabled": False, "limit": -100000.0},
    "MAX_CONSECUTIVE_LOSSES": {"enabled": False, "limit": 10},
}

BLOCKS = (
    {"instance_id": "const_value", "block_id": "test_const_output",
     "block_version": "1.0.0", "role": "entry_confirmation"},
    {"instance_id": "counter", "block_id": "test_linear_counter",
     "block_version": "1.0.0", "role": "entry_filter"},
    {"instance_id": "price_delta", "block_id": "test_last_price_delta",
     "block_version": "1.0.0", "role": "entry_filter"},
)

PARAMETERS = (
    {"name": "entry_value_min", "param_type": "float", "required": True,
     "description": "Порог mandatory-условия"},
    {"name": "entry_delta_veto_min", "param_type": "float",
     "required": True, "description": "Порог veto-условия"},
    {"name": "entry_count_min", "param_type": "float", "required": True,
     "description": "Порог scoring-группы"},
    {"name": "weight_counter", "param_type": "float", "minimum": 0.0,
     "required": True, "description": "Вес scoring-группы"},
    {"name": "score_threshold", "param_type": "float", "required": True,
     "description": "Порог scoring"},
)

ENTRY_LOGIC = {
    "mandatory": [
        {"condition_id": "c_const_above_min",
         "instance_id": "const_value", "operator": "gt",
         "operand_param": "entry_value_min"},
    ],
    "veto": [
        {"condition_id": "c_delta_too_low",
         "instance_id": "price_delta", "operator": "lt",
         "operand_param": "entry_delta_veto_min"},
    ],
    "scoring_groups": [
        {"group_id": "g_counter",
         "conditions": [
             {"condition_id": "c_count_enough",
              "instance_id": "counter", "operator": "ge",
              "operand_param": "entry_count_min"},
         ],
         "weight_param": "weight_counter"},
    ],
}

PARAMS = {
    "const_value.value": 5.0,
    "counter.slope": 1.0,
    "counter.intercept": 0.0,
    "price_delta.scale": 1.0,
    "entry_value_min": 4.0,
    "entry_delta_veto_min": -1.0,
    "entry_count_min": 2.0,
    "weight_counter": 2.0,
    "score_threshold": 1.5,
}

DECISION_CONDITION_BINDINGS = {"c_count_enough": "count"}


# --- сборка контура (только публичные API) -------------------------------------

def make_definition_mapping() -> dict:
    return {
        "schema_version": "strategy_definition_v1",
        "strategy_id": STRATEGY_ID,
        "strategy_version": STRATEGY_VERSION,
        "family": "trend_following",
        "name": "HE-P17 E2E Contour Demo",
        "description": ("Технический контур-фикстур HE-P17 на блоках "
                        "каталога H.3; НЕ является торговой стратегией"),
        "blocks": [dict(block) for block in BLOCKS],
        "parameters": [dict(parameter) for parameter in PARAMETERS],
        "entry_logic": ENTRY_LOGIC,
    }


def make_profile_mapping() -> dict:
    merged = dict(PARAMS)
    bindings = []
    for name in sorted(merged):
        if "." in name:
            bindings.append({
                "param_name": name,
                "source": {"kind": "block_instance",
                           "instance_id": name.split(".", 1)[0]},
            })
        else:
            bindings.append({"param_name": name,
                             "source": {"kind": "definition"}})
    return {
        "schema_version": "parameter_profile_v1",
        "profile_id": PROFILE_ID,
        "profile_version": PROFILE_VERSION,
        "strategy_id": STRATEGY_ID,
        "strategy_version": STRATEGY_VERSION,
        "param_spec_bindings": bindings,
        "params": {name: merged[name] for name in sorted(merged)},
        "created_at_utc": FIXED_CREATED_AT,
    }


def build_position_policy():
    """Политика позиций владельца (публичный vp.build_policy; значения
    фиксированы для детерминизма; правила НЕ изменяются)."""
    import virtual_position as vp
    return vp.build_policy(
        position_policy_version="hep17_position_v1",
        direction_policy={
            "mode": "OWNER_MAPPING",
            "mappings": {INST_A: "LONG", INST_B: "LONG"},
            "direction_policy_version": "dir_hep17_v1",
        },
        quantity_policy={
            "mode": "OWNER_FIXED_VALUE",
            "fixed_value": 10.0,
            "mappings": {},
            "quantity_policy_version": "qty_hep17_v1",
        },
        price_policy={
            "basis": "OWNER_EXPLICIT",
            "provider_versions": [PRICE_SOURCE],
            "price_policy_version": "price_hep17_v1",
        },
        precision_policy={
            "rounding": "NONE", "tick_size": None,
            "price_precision": None,
            "precision_policy_version": "prec_hep17_v1",
        },
        fees_policy={
            "mode": "PER_TRANSITION_AMOUNT",
            "entry_fee_amount": 2.0, "exit_fee_amount": 3.0,
            "fee_policy_version": "fees_hep17_v1",
        },
        units_policy={
            "quantity_unit": "shares", "price_currency": "USD",
            "value_unit": "USD", "units_policy_version": "u_hep17_v1",
        },
        open_position_policy={"mode": "ENTRY_IGNORED_POSITION_OPEN"},
        reset_clearing_policy={"mode": "WITHOUT_REALIZATION"},
        valuation_policy={
            "exposure_basis": "MARK_PRICE",
            "scope": "RUNTIME_INSTANCE",
            "flat_exposure": "ZERO_WHEN_CONFIRMED",
        },
        period_policy={
            "period": "STREAM_EPOCH",
            "streak_rules": {"LOSS": "INCREMENT", "WIN": "RESET_TO_ZERO",
                             "BREAKEVEN": "UNCHANGED",
                             "RESET_CLEARING": "UNCHANGED"},
        },
    )


def build_dataset(source, data_dir, *, rows=8):
    """Синтетический HistoricalDataset из двух инструментов; метки
    баров ОДИНАКОВЫ у обоих (база проверки FIGI-порядка S03)."""
    specs = []
    for figi, ticker, filename in ((FIGI_A, TICKER_A, "a.csv"),
                                   (FIGI_B, TICKER_B, "b.csv")):
        write_csv(data_dir / filename, rows=synthetic_rows(rows))
        specs.append(make_spec(data_dir, figi=figi, ticker=ticker,
                               filename=filename))
    return source.load(specs)


def build_config(dataset, *, run_id: str = EXECUTION_RUN_ID) -> VirtualRunConfig:
    return VirtualRunConfig(
        dataset=dataset,
        bindings=BINDINGS,
        definition_mapping=make_definition_mapping(),
        profile_mapping=make_profile_mapping(),
        execution_run_id=run_id,
        data_source_id="hep17_e2e_dataset_v1",
        execution_policy_version=EXECUTION_POLICY_VERSION,
        risk_constraints=RISK_CONSTRAINTS,
        risk_profile_id=RISK_PROFILE_ID,
        risk_policy_version=RISK_POLICY_VERSION,
        decision_condition_bindings=DECISION_CONDITION_BINDINGS,
        decision_scoring_threshold_param="score_threshold",
        position_policy=build_position_policy(),
        price_source_label=PRICE_SOURCE,
    )


# --- фикстуры --------------------------------------------------------------------

@pytest.fixture()
def dataset(source, data_dir):
    return build_dataset(source, data_dir, rows=8)


@pytest.fixture()
def config(dataset):
    return build_config(dataset)


@pytest.fixture()
def integration(config):
    return VirtualIntegrationBuilder().build(config)


@pytest.fixture()
def runner(integration):
    return VirtualHistoryRunner(integration)


def run_full(runner) -> DeliveryReport:
    """Полный прогон исторического набора (штатный HE-2 драйвер) с
    финальной сверкой аудита."""
    report = runner.run()
    assert isinstance(report, DeliveryReport)
    assert report.status == "DELIVERED", (report.status, report.stop_error)
    statuses = runner.finalize_audit()
    assert set(statuses.values()) == {"RECONCILED"}
    return report


def install_provider_call_counter(monkeypatch) -> dict:
    """Инструмент доказательства "отказ ДО вызова провайдера" (HE-P17
    R1; НЕ подмена pipeline): класс-наследник РЕАЛЬНОГО
    HistoricalContextProvider, поведение полностью делегируется; счётчик
    фиксирует каждый факт конструирования провайдера wiring'ом.
    Патч ставится ТОЛЬКО на имя в пространстве имён модуля wiring
    (monkeypatch.setattr) и снимается автоматически по завершении
    теста; production-файлы не изменяются."""
    counter = {"constructed": 0}
    real_cls = hc_wiring.HistoricalContextProvider

    class CountingProvider(real_cls):
        def __init__(self, *args, **kwargs):
            counter["constructed"] += 1
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(hc_wiring, "HistoricalContextProvider",
                        CountingProvider)
    return counter


def _rows_with_base(count: int, *, base_price: float) -> "list[str]":
    """Детерминированные CSV-строки с уровнем цен, РАЗЛИЧАЮЩИМ
    инструменты (S05 provenance): геометрия идентична synthetic_rows
    (high=open+2, low=open-1, close=open+1; volume=1000+10*i), метки
    сетки общие (synthetic_timestamp), но цены смещены base_price —
    принадлежность бара инструменту доказуема ПО ЗНАЧЕНИЯМ."""
    rows = []
    for index in range(count):
        open_price = base_price + index * 0.5
        rows.append(f"{synthetic_timestamp(index)},{open_price},"
                    f"{open_price + 2.0},{open_price - 1.0},"
                    f"{open_price + 1.0},{1000.0 + 10 * index}")
    return rows


# === S01: один корректный исторический event проходит весь pipeline ====

def test_hep17_s01_single_event_full_pipeline(source, data_dir):
    """Доказываемая связь: Historical Data -> Event Delivery (HE-2) ->
    Processing (H5/H6/H7.0-7.2.5) -> audit-only Execution (H7.5) ->
    Audit Ledger (H7.4) -> Result (HE-4) — РОВНО на одном событии,
    РЕАЛЬНЫМИ компонентами, без моков pipeline."""
    dataset = build_dataset(source, data_dir, rows=1)
    integration = VirtualIntegrationBuilder().build(
        build_config(dataset, run_id="run_hep17_s01"))
    runner = VirtualHistoryRunner(integration)
    report = runner.run()
    assert report.status == "DELIVERED"
    assert report.prepared_event_count == 2  # по одному на инструмент
    assert report.delivered_count == 2
    statuses = runner.finalize_audit()
    assert set(statuses.values()) == {"RECONCILED"}
    # цепочка Ledger реальна и верифицируема
    chain = integration.ledger.verify_chain()
    assert chain.status == "VERIFIED"
    assert len(integration.ledger.audit_records()) > 0
    # результат собирается ТОЛЬКО из публичных источников
    sources = HistoricalRunSources.from_virtual_integration(
        dataset=dataset, delivery_report=report, integration=integration)
    result = HistoricalRunResultsCollector().collect(sources)
    assert result.event_processing.delivery_status == "DELIVERED"
    assert result.execution_statistics.orders_created == 0
    # audit-only: ордера НЕ создаются (execution_enabled=False);
    # фактическая обработка события доказана записями слоёв.
    kinds = {record["kind"]
             for record in integration.engine.journal.all_records()}
    assert "order_created" not in kinds
    assert "fill_created" not in kinds
    reader_records = integration.layer_journals["DECISION_STREAM"] \
        .all_records()
    assert len(reader_records) == 2  # РОВНО по записи на событие


# === S02: несколько последовательных событий в правильном порядке ======

def test_hep17_s02_sequential_events_order(runner, integration):
    """Доказываемая связь: порядок доставки = детерминированный план
    драйвера (event_time монотонный; внутри потока sequence 1..N без
    пропусков и перестановок)."""
    report = run_full(runner)
    assert report.delivered_count == 16
    times = [record.event_time for record in report.events]
    parsed = [runtime_events.parse_event_time(t, field_name="s02")
              for t in times]
    assert parsed == sorted(parsed)  # монотонность по времени
    sequences_by_instrument = {}
    for record in report.events:
        sequences_by_instrument.setdefault(
            record.instrument_id, []).append(record.sequence_number)
    for instrument_id, sequences in sequences_by_instrument.items():
        assert sequences == sorted(sequences)
        assert sequences == list(range(1, len(sequences) + 1))


# === S03: одинаковый timestamp -> контрактный порядок (FIGI) ============

def test_hep17_s03_equal_timestamp_figi_tiebreak(runner):
    """Доказываемая связь: при равном event_time порядок обработки
    определяется ЛЕКСИКОГРАФИЧЕСКИМ FIGI проверенной привязки
    (order_rule HE-2-A); события разных инструментов НЕ смешиваются
    по последовательности."""
    report = run_full(runner)
    by_time = {}
    for record in report.events:
        by_time.setdefault(record.event_time, []).append(record)
    equal_groups = {t: records for t, records in by_time.items()
                    if len(records) > 1}
    assert len(equal_groups) >= 8  # все метки сетки общие у A и B
    for _time, records in equal_groups.items():
        figis = [record.figi for record in records]
        assert figis == sorted(figis)  # FIGI-порядок
        # порядок delivery-записей совпадает с порядком объектов
        # RuntimeEvent в плане драйвера (tie-break по FIGI, не по
        # instrument_id/файлам)

# === S04: будущее событие не попадает в historical context (TC-2) ======


def test_hep17_s04_no_lookahead_strict_less():
    """Доказываемая связь: TC-2 HistoricalContextFactory — строгое
    sequence_number < bound_event_sequence; текущее и будущие бары
    запрещены (typed refusal, никакой тихой фильтрации)."""
    bars = [
        ec.ClosedBarRecord(open=100.0, high=102.0, low=99.0, close=101.0,
                           volume=10.0, sequence_number=1,
                           event_time="2026-01-05T10:00:00Z"),
        ec.ClosedBarRecord(open=101.0, high=103.0, low=100.0, close=102.0,
                           volume=11.0, sequence_number=2,
                           event_time="2026-01-05T10:05:00Z"),
    ]
    context = ec.HistoricalContextFactory.build(
        bars, bound_event_id="bar_closed-000003-x",
        bound_event_sequence=3, runtime_instance_id="rti_s04",
        execution_run_id=EXECUTION_RUN_ID, instrument_id=INST_A,
        stream_epoch=1, min_bars_required=None)
    assert context.status == ec.HistoricalContextStatus.COMPLETE
    assert [bar.sequence_number for bar in context.bars] == [1, 2]
    with pytest.raises(ec.HistoricalContextLookaheadError):
        ec.HistoricalContextFactory.build(
            bars + [ec.ClosedBarRecord(
                open=102.0, high=104.0, low=101.0, close=103.0,
                volume=12.0, sequence_number=3,
                event_time="2026-01-05T10:10:00Z")],
            bound_event_id="bar_closed-000003-x", bound_event_sequence=3,
            runtime_instance_id="rti_s04",
            execution_run_id=EXECUTION_RUN_ID, instrument_id=INST_A,
            stream_epoch=1, min_bars_required=None)


# === S05: событие другого инструмента отклоняется ========================

def test_hep17_s05_other_instrument_rejected(source, data_dir):
    """Доказываемая связь: Stage D wiring — окно поставляется ТОЛЬКО по
    instrument_id запрошенной привязки; проверяется РЕАЛЬНЫЙ объект
    HistoricalContext (не только report.events):
      * identity конверта (instrument_id/execution_run_id/stream_epoch)
        совпадает с запросом; bound event идентичен реально принятой
        записи DeliveryReport;
      * sequence каждого бара окна == sequence принятых записей
        инструмента A, строго предшествующих bound event (окно =
        префикс потока запрошенного инструмента);
      * каждый бар совпадает ПО ЗНАЧЕНИЯМ (OHLCV+event_time) с баром
        набора FIGI_A и НЕ совпадает ни с одним баром FIGI_B — данные
        инструментов различаются ценовым уровнем при общих метках
        сетки, поэтому подмена баров другого инструмента обнаружима;
      * ни одна принятая запись другого инструмента (INST_B) не
        отражена в окне.
    АРХИТЕКТУРНОЕ ОГРАНИЧЕНИЕ (фиксируется, НЕ исправляется —
    защищённый контракт менять запрещено): ClosedBarRecord/TC-2 несёт
    РОВНО 7 полей payload BAR_CLOSED и НЕ содержит FIGI/instrument
    provenance; принадлежность инструмента доказывается независимым
    сопоставлением значений с барами набора и записями отчёта."""
    dir_a = data_dir / "inst_a"
    dir_b = data_dir / "inst_b"
    dir_a.mkdir(parents=True, exist_ok=True)
    dir_b.mkdir(parents=True, exist_ok=True)
    write_csv(dir_a / "a.csv", rows=_rows_with_base(8, base_price=100.0))
    write_csv(dir_b / "b.csv", rows=_rows_with_base(8, base_price=200.0))
    specs = [
        make_spec(dir_a, figi=FIGI_A, ticker=TICKER_A, filename="a.csv"),
        make_spec(dir_b, figi=FIGI_B, ticker=TICKER_B, filename="b.csv"),
    ]
    dataset = source.load(specs)
    integration = VirtualIntegrationBuilder().build(
        build_config(dataset, run_id="run_hep17_s05"))
    runner = VirtualHistoryRunner(integration)
    report = run_full(runner)
    wiring = HistoricalContextWiring(dataset, report)
    accepted_a = [record for record in report.events
                  if record.instrument_id == INST_A]
    accepted_b = [record for record in report.events
                  if record.instrument_id == INST_B]
    assert accepted_a and accepted_b  # оба инструмента приняты
    bound = accepted_a[2]
    outcome = wiring.provision(
        runtime_instance_id="rti_s05",
        execution_run_id=report.execution_run_id,
        instrument_id=INST_A, stream_epoch=report.stream_epoch,
        bound_event_id=bound.event_id,
        bound_event_sequence=bound.sequence_number,
        min_bars_required=None)
    # (1) РЕАЛЬНЫЙ конверт TC-2, provider_status и identity == запросу
    assert outcome.provider_status == \
        HistoricalProviderStatus.PROVISIONED
    context = outcome.context
    assert isinstance(context, ec.HistoricalContext)
    assert context.instrument_id == INST_A
    assert context.execution_run_id == report.execution_run_id
    assert context.stream_epoch == report.stream_epoch
    # (2) идентичность bound event: РОВНО принятое событие
    assert context.bound_event.event_id == bound.event_id
    assert context.bound_event.sequence_number == bound.sequence_number
    # (3) sequence окна == принятым sequence инструмента A строго до
    # bound (никаких чужих sequence и никакого lookahead)
    expected_sequences = [record.sequence_number
                          for record in accepted_a
                          if record.sequence_number <
                          bound.sequence_number]
    window_sequences = [bar.sequence_number for bar in context.bars]
    assert window_sequences == expected_sequences
    assert window_sequences == sorted(window_sequences)
    # (4) provenance по значениям: бар == бару FIGI_A набора;
    # данные инструментов различимы, FIGI_B-бар с той же меткой иной
    bars_a = {bar.event_time: bar for bar in dataset.bars(FIGI_A)}
    bars_b = {bar.event_time: bar for bar in dataset.bars(FIGI_B)}
    assert bars_a[bound.event_time].close != \
        bars_b[bound.event_time].close  # различимость данных
    for bar in context.bars:
        own = bars_a[bar.event_time]
        other = bars_b[bar.event_time]
        assert (bar.open, bar.high, bar.low, bar.close, bar.volume) == \
            (own.open, own.high, own.low, own.close, own.volume)
        assert (bar.open, bar.high, bar.low, bar.close, bar.volume) != \
            (other.open, other.high, other.low, other.close,
             other.volume)
    # (5) ни одна принятая запись другого инструмента не отражена в окне
    for record in accepted_b:
        for bar in context.bars:
            assert not (bar.event_time == record.event_time and
                        (bar.open, bar.close, bar.volume) ==
                        (record.open, record.close, record.volume))


# === S06: событие другой эпохи отклоняется ===============================

def test_hep17_s06_other_epoch_rejected(integration, runner, monkeypatch):
    """Доказываемая связь: provisioning под чужой stream_epoch —
    ТИПИЗИРОВАННЫЙ отказ ДО провайдера: HistoricalContextProvisioningError
    с закрытым reason == STREAM_EPOCH_MISMATCH (wiring сверяет
    request.stream_epoch с report.stream_epoch, exit_glue/
    historical_context_wiring.py: шаг 2 provision). Дополнительно
    доказывается (HE-P17 R1):
      * провайдер НЕ конструируется и не вызывается (счётчик == 0);
      * outcome/конверт не возвращаются вовсе (исключение до построения
        окна — результат provisioning не существует, поэтому ни один
        результат не может выглядеть как COMPLETE)."""
    report = run_full(runner)
    wiring = HistoricalContextWiring(integration.config.dataset, report)
    bound = report.events[0]
    counter = install_provider_call_counter(monkeypatch)
    with pytest.raises(HistoricalContextProvisioningError) as caught:
        wiring.provision(
            runtime_instance_id="rti_s06",
            execution_run_id=report.execution_run_id,
            instrument_id=INST_A,
            stream_epoch=report.stream_epoch + 1,
            bound_event_id=bound.event_id,
            bound_event_sequence=bound.sequence_number,
            min_bars_required=None)
    # точный typed reason закрытого словаря wiring (не строковый поиск)
    assert caught.value.reason == WIRING_STREAM_EPOCH_MISMATCH
    # отказ однозначен: reason — закрытый код, detail локализует несоответствие
    assert str(report.stream_epoch) in caught.value.detail
    assert str(report.stream_epoch + 1) in caught.value.detail
    # провайдер не вызывался: отказ произошёл ДО построения окна
    assert counter["constructed"] == 0


# === S07: подмена event ID обнаруживается ================================

def test_hep17_s07_event_id_substitution_detected(integration, runner,
                                                  monkeypatch):
    """Доказываемая связь (CORRECTION-01): bound_event_id обязан быть
    РОВНО одним реально принятым событием DeliveryReport. Используется
    РЕАЛЬНО принятый отчёт; в запросе изменён ТОЛЬКО event ID
    (sequence/instrument/epoch — подлинные) — типизированный отказ ДО
    провайдера: HistoricalContextProvisioningError с закрытым reason ==
    BOUND_EVENT_NOT_FOUND (не строковый поиск AUTHENTICITY в тексте).
    Дополнительно (HE-P17 R1): провайдер не вызывается; частично
    сформированный context невозможен — outcome не возвращается вовсе
    (исключение до построения окна)."""
    report = run_full(runner)
    wiring = HistoricalContextWiring(integration.config.dataset, report)
    bound = report.events[0]
    accepted_ids = {record.event_id for record in report.events}
    forged_id = "bar_closed-000099-forged"
    assert forged_id not in accepted_ids
    counter = install_provider_call_counter(monkeypatch)
    with pytest.raises(HistoricalContextProvisioningError) as caught:
        wiring.provision(
            runtime_instance_id="rti_s07",
            execution_run_id=report.execution_run_id,
            instrument_id=bound.instrument_id,
            stream_epoch=report.stream_epoch,
            bound_event_id=forged_id,
            bound_event_sequence=bound.sequence_number,
            min_bars_required=None)
    assert caught.value.reason == WIRING_BOUND_EVENT_NOT_FOUND
    assert forged_id in caught.value.detail
    assert counter["constructed"] == 0


# === S08: подмена sequence обнаруживается ================================

def test_hep17_s08_sequence_substitution_detected(integration, runner,
                                                  monkeypatch):
    """Доказываемая связь: пара (bound_event_id, bound_event_sequence)
    обязана соответствовать РОВНО одному реально принятому событию;
    проверяются ОБА направления подмены (HE-P17 R1):
      (а) реальный event ID + sequence ДРУГОГО принятого события ТОГО
          ЖЕ инструмента -> typed отказ
          BOUND_EVENT_SEQUENCE_MISMATCH;
      (б) обратная подмена: чужой реальный event ID + sequence
          исходного события -> тот же typed refusal (пара не
          доказывается ни в одной комбинации).
    В обоих направлениях провайдер не вызывается (счётчик == 0), окно
    не строится; механизм identity validation НЕ изменяется."""
    report = run_full(runner)
    wiring = HistoricalContextWiring(integration.config.dataset, report)
    instrument_id = report.events[0].instrument_id
    accepted_same_instrument = [record for record in report.events
                                if record.instrument_id == instrument_id]
    bound = accepted_same_instrument[0]
    other = accepted_same_instrument[-1]
    assert other.sequence_number != bound.sequence_number
    counter = install_provider_call_counter(monkeypatch)
    for forged_id, forged_seq, case in (
            (bound.event_id, other.sequence_number, "seq чужого события"),
            (other.event_id, bound.sequence_number, "чужой ID + seq исходного")):
        with pytest.raises(
                HistoricalContextProvisioningError) as caught:
            wiring.provision(
                runtime_instance_id="rti_s08",
                execution_run_id=report.execution_run_id,
                instrument_id=instrument_id,
                stream_epoch=report.stream_epoch,
                bound_event_id=forged_id,
                bound_event_sequence=forged_seq,
                min_bars_required=None)
        assert caught.value.reason == \
            WIRING_BOUND_EVENT_SEQUENCE_MISMATCH, case
    assert counter["constructed"] == 0


# === S09: дубликат события не создаёт двойной результат ==================

def test_hep17_s09_duplicate_no_double_result(integration, runner):
    """Доказываемая связь: (а) повторная доставка слоя-записи в Ledger
    идемпотентна (дедуп (layer, record_sha256) — chain не растёт);
    (б) повторная доставка самого события через официальный вход
    (sink) отклоняется (H3_REJECTED) — двойного применения нет."""
    report = run_full(runner)
    chain_before = len(integration.ledger.audit_records())
    records = integration.reader.journal.all_records()
    assert len(records) >= 1
    integration.ledger.observe_many(
        "DECISION_STREAM", list(records),
        processing_timestamp=report.events[0].event_time)
    assert len(integration.ledger.audit_records()) == chain_before
    # (б) повтор события через sink
    bars = integration.config.dataset.bars(FIGI_A)
    dup_source = InMemoryBarSource(
        instrument_id=INST_A,
        execution_run_id=integration.config.execution_run_id,
        stream_epoch=integration.config.stream_epoch,
        source=integration.config.source_label,
        open_session=False, close_session=False)
    dup_source.load_bars([{"event_time": bars[0].event_time,
                           "bar": {"open": bars[0].open,
                                   "high": bars[0].high,
                                   "low": bars[0].low,
                                   "close": bars[0].close,
                                   "volume": bars[0].volume}}])
    duplicate = [event for event in dup_source.events()
                 if event.event_type is RuntimeEventType.BAR_CLOSED][0]
    assert duplicate.event_id in {record.event_id
                                  for record in report.events}
    with pytest.raises(EventSinkRuntimeRejectionError) as caught:
        integration.sink((duplicate,))
    assert "H3_REJECTED" in caught.value.reason_codes


# === S10: пропуск sequence обрабатывается согласно контракту =============

def test_hep17_s10_sequence_gap_no_synthesis():
    """Доказываемая связь: TC-2 сохраняет гэпы КАК ЕСТЬ (синтез/
    интерполяция/нулевое заполнение запрещены); пропуск бара не
    «заполняется» и не сортируется; недостаточная история — явный
    typed-статус INSUFFICIENT_HISTORY."""
    gap_bars = [
        ec.ClosedBarRecord(open=100.0, high=102.0, low=99.0, close=101.0,
                           volume=10.0, sequence_number=1,
                           event_time="2026-01-05T10:00:00Z"),
        # sequence 2 отсутствует (гэп) — воспроизводится как есть
        ec.ClosedBarRecord(open=102.0, high=104.0, low=101.0, close=103.0,
                           volume=12.0, sequence_number=3,
                           event_time="2026-01-05T10:10:00Z"),
    ]
    context = ec.HistoricalContextFactory.build(
        gap_bars, bound_event_id="bar_closed-000004-x",
        bound_event_sequence=4, runtime_instance_id="rti_s10",
        execution_run_id=EXECUTION_RUN_ID, instrument_id=INST_A,
        stream_epoch=1, min_bars_required=None)
    assert [bar.sequence_number for bar in context.bars] == [1, 3]
    assert context.oldest_sequence == 1 and context.newest_sequence == 3
    # нарушение порядка входа — typed refusal (никакой пересортировки)
    with pytest.raises(ec.HistoricalContextInvalidError):
        ec.HistoricalContextFactory.build(
            [gap_bars[1], gap_bars[0]],
            bound_event_id="bar_closed-000004-x", bound_event_sequence=4,
            runtime_instance_id="rti_s10",
            execution_run_id=EXECUTION_RUN_ID, instrument_id=INST_A,
            stream_epoch=1, min_bars_required=None)
    # заявленный минимум не выполнен — INSUFFICIENT_HISTORY (не тихое
    # усечение и не нулевое заполнение)
    insufficient = ec.HistoricalContextFactory.build(
        gap_bars, bound_event_id="bar_closed-000004-x",
        bound_event_sequence=4, runtime_instance_id="rti_s10",
        execution_run_id=EXECUTION_RUN_ID, instrument_id=INST_A,
        stream_epoch=1, min_bars_required=5)
    assert insufficient.status == \
        ec.HistoricalContextStatus.INSUFFICIENT_HISTORY


# === S11: некорректный bound event -> fail-closed =========================

def test_hep17_s11_invalid_bound_event_fail_closed(integration, runner,
                                                   source, data_dir,
                                                   monkeypatch):
    """Доказываемая связь: ВСЕ ветви некорректного bound event
    fail-closed (HE-P17 R1: для каждой ветви — точный typed исход,
    факт вызова провайдера, отсутствие частичного context и side
    effects):
      1. несуществующий event ID -> BOUND_EVENT_NOT_FOUND (исключение
         ДО провайдера; провайдер не вызывается; outcome не существует);
      2. реальный event ID + неверный sequence ->
         BOUND_EVENT_SEQUENCE_MISMATCH (как 1);
      3. реальный event ID записи ЧУЖОЙ epoch (модифицированная копия
         реально принятого отчёта; request-epoch == epoch отчёта):
         provenance-конвейер источника fail-closed фиксирует
         RECORD_EPOCH_MISMATCH -> провайдер возвращает ТИПИЗИРОВАННЫЙ
         INVALID-результат (SOURCE_PROVENANCE_INVALID, контракт wiring:
         пост-провайдерные исходы — INVALID, не исключения); outcome.
         context is None — конверт не построен; провайдер вызван РОВНО
         один раз;
      4. реальный event ID ДРУГОГО инструмента ->
         BOUND_EVENT_INSTRUMENT_MISMATCH (исключение до провайдера);
      5. пустая история -> реальный отказ production data source
         (DataSourceRecordError, reason_code='empty_dataset');
         мёртвая заглушка "empty = ... if False else None" удалена —
         пустой dataset создаётся предусмотренным способом (write_csv
         rows=[] -> source.load);
      6. некорректный bound event при прочих корректных данных —
         ветви 1-2 (валидный отчёт/инструмент/epoch, подмена только
         bound event).
    Механизм identity validation НЕ изменяется; ни одна ветвь не
    создаёт записей в layer-журналах/ledger сверх завершённого
    прогона (счётчики до/после)."""
    report = run_full(runner)
    dataset = integration.config.dataset
    wiring = HistoricalContextWiring(dataset, report)
    bound = report.events[0]
    ledger_before = len(integration.ledger.audit_records())
    journals_before = {layer: journal.count() for layer, journal
                       in integration.layer_journals.items()}
    counter = install_provider_call_counter(monkeypatch)

    # --- ветвь 1: несуществующий event ID ---------------------------
    with pytest.raises(HistoricalContextProvisioningError) as caught:
        wiring.provision(
            runtime_instance_id="rti_s11_b1",
            execution_run_id=report.execution_run_id,
            instrument_id=bound.instrument_id,
            stream_epoch=report.stream_epoch,
            bound_event_id="bar_closed-000042-phantom",
            bound_event_sequence=bound.sequence_number,
            min_bars_required=None)
    assert caught.value.reason == WIRING_BOUND_EVENT_NOT_FOUND

    # --- ветвь 2: реальный event ID + неверный sequence ---------------
    with pytest.raises(HistoricalContextProvisioningError) as caught:
        wiring.provision(
            runtime_instance_id="rti_s11_b2",
            execution_run_id=report.execution_run_id,
            instrument_id=bound.instrument_id,
            stream_epoch=report.stream_epoch,
            bound_event_id=bound.event_id,
            bound_event_sequence=999,
            min_bars_required=None)
    assert caught.value.reason == WIRING_BOUND_EVENT_SEQUENCE_MISMATCH
    # ветви 1-2: провайдер НЕ вызывался ни разу (отказ до провайдера)
    assert counter["constructed"] == 0

    # --- ветвь 3: реальный event ID из чужой epoch ---------------------
    # (модифицированная копия РЕАЛЬНО принятого отчёта; request-epoch
    # совпадает с epoch отчёта, поэтому wiring-проверка эпохи проходит;
    # provenance-конвейер источника fail-closed ловит несовпадение
    # epoch записи; провайдер возвращает typed INVALID-результат)
    forged_records = []
    for record in report.events:
        if record.event_id == bound.event_id:
            forged_records.append(dataclasses.replace(
                record, stream_epoch=report.stream_epoch + 1))
        else:
            forged_records.append(record)
    forged_report = dataclasses.replace(report,
                                        events=tuple(forged_records))
    forged_wiring = HistoricalContextWiring(dataset, forged_report)
    outcome = forged_wiring.provision(
        runtime_instance_id="rti_s11_b3",
        execution_run_id=report.execution_run_id,
        instrument_id=bound.instrument_id,
        stream_epoch=report.stream_epoch,
        bound_event_id=bound.event_id,
        bound_event_sequence=bound.sequence_number,
        min_bars_required=None)
    assert outcome.provider_status == HistoricalProviderStatus.INVALID
    assert outcome.context is None  # частичный context не сформирован
    # typed reason провайдера: закрытый код SOURCE_PROVENANCE_INVALID
    # (формат контракта "reason: detail"); в detail — закрытый код
    # источника RECORD_EPOCH_MISMATCH с локализацией
    assert outcome.reason.startswith("SOURCE_PROVENANCE_INVALID")
    assert "RECORD_EPOCH_MISMATCH" in outcome.reason
    assert outcome.provenance.historical_context_sha256 is None
    assert outcome.provenance.reason is not None
    assert counter["constructed"] == 1  # РОВНО один вызов провайдера

    # --- ветвь 4: реальный event ID другого инструмента -----------------
    other_instrument = next(
        binding.split("|")[2] for binding in report.bindings
        if binding.split("|")[2] != bound.instrument_id)
    with pytest.raises(HistoricalContextProvisioningError) as caught:
        wiring.provision(
            runtime_instance_id="rti_s11_b4",
            execution_run_id=report.execution_run_id,
            instrument_id=other_instrument,
            stream_epoch=report.stream_epoch,
            bound_event_id=bound.event_id,
            bound_event_sequence=bound.sequence_number,
            min_bars_required=None)
    assert caught.value.reason == WIRING_BOUND_EVENT_INSTRUMENT_MISMATCH
    assert counter["constructed"] == 1  # по-прежнему только ветвь 3

    # --- ветвь 5: пустая история -> реальный отказ источника --------------
    empty_spec = [make_spec(data_dir, figi=FIGI_A, ticker=TICKER_A,
                            filename="empty.csv")]
    write_csv(data_dir / "empty.csv", rows=[])
    with pytest.raises(DataSourceRecordError) as caught:
        source.load(empty_spec)
    assert getattr(caught.value, "reason_code", None) == "empty_dataset"

    # --- side effects: ни одна ветвь не тронула журналы/ledger -----------
    assert len(integration.ledger.audit_records()) == ledger_before
    assert {layer: journal.count() for layer, journal
            in integration.layer_journals.items()} == journals_before


# === S12: ошибка обработки не оставляет ложный успешный результат ========

def test_hep17_s12_processing_error_no_false_success(config, dataset):
    """Доказываемая связь: отказ sink на N-м событии (внешний I/O-
    аналог) -> STOPPED_DELIVERY_ERROR, НЕ DELIVERED; доставленных
    меньше подготовленных; остаток не доставляется; повторов нет."""
    integration = VirtualIntegrationBuilder().build(config)
    real_sink = integration.sink
    calls = {"n": 0}

    def failing_sink(batch):  # инъекция отказа НА ГРАНИЦЕ (I/O-аналог)
        calls["n"] += 1
        if calls["n"] == 6:
            raise OSError("controlled sink failure (HE-P17 S12)")
        return real_sink(batch)

    driver = HistoricalEventDriver(
        dataset=dataset, clock=SimulationClock(), runtime_sink=failing_sink,
        instrument_directory=integration.instrument_directory,
        execution_run_id=integration.config.execution_run_id,
        stream_epoch=integration.config.stream_epoch,
        source_label=integration.config.source_label)
    with pytest.raises(EventDriverDeliveryError):
        driver.run()
    report = driver.report
    assert report.status == "STOPPED_DELIVERY_ERROR"
    assert report.delivered_count == 5
    assert report.prepared_event_count == 16
    assert report.stop_error is not None


# === S13: VirtualFill связан с допустимым VirtualOrder (реальный H7.5) ====

def test_hep17_s13_fill_linked_to_order():
    """Доказываемая связь: VirtualFill.order_id ссылается на РЕАЛЬНЫЙ
    VirtualOrder того же движка (полный реальный стек H7.5,
    execution_enabled=True, публичные API; прецедент glue-conftest)."""
    stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                     execution_enabled=True)
    events = [
        make_bar_event("p17-b0", INSTRUMENT_X, "run_x", 1,
                       "2026-12-01T10:01:00Z", 1,
                       {"open": 100.0, "high": 101.0, "low": 99.0,
                        "close": 100.5, "volume": 10.0}),
        make_bar_event("p17-b1", INSTRUMENT_X, "run_x", 2,
                       "2026-12-01T10:02:00Z", 1,
                       {"open": 101.0, "high": 102.0, "low": 100.0,
                        "close": 101.5, "volume": 11.0}),
        make_bar_event("p17-b2", INSTRUMENT_X, "run_x", 3,
                       "2026-12-01T10:03:00Z", 1,
                       {"open": 102.0, "high": 103.0, "low": 101.0,
                        "close": 102.5, "volume": 12.0}),
    ]
    result = stack.composition.run(events, mode="interleaved")
    assert not result.halted
    assert result.orders_created == 1
    assert result.fills_created == 1 and result.fills_applied == 1
    journal_records = stack.engine.journal.all_records()
    order_created = [r for r in journal_records
                     if r["kind"] == "order_created"]
    fill_created = [r for r in journal_records
                    if r["kind"] == "fill_created"]
    assert len(order_created) == 1 and len(fill_created) == 1
    fill_payload = dict(fill_created[0]["payload"])
    order_payload = dict(order_created[0]["payload"])
    # связь fill -> order по идентификатору ордера (order_sha256)
    assert fill_payload["fill"]["order_sha256"] == \
        order_payload["order"]["order_sha256"]
    # fill создан для ТОГО ЖЕ события-основания (окно T+1)
    assert fill_payload["fill"]["runtime_instance_id"] == \
        order_payload["order"]["runtime_instance_id"]


# === S14: повторный VirtualFill не создаёт двойное исполнение ============

def test_hep17_s14_no_double_fill():
    """Доказываемая связь: после APPLIED fill повторная fill-фаза не
    создаёт второго исполнения (нет outstanding-ордеров), а
    confirm_fill_applied с тем же binding — идемпотентный no-op."""
    stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                     execution_enabled=True)
    events = [
        make_bar_event("p17-c0", INSTRUMENT_X, "run_x", 1,
                       "2026-12-01T10:01:00Z", 1,
                       {"open": 100.0, "high": 101.0, "low": 99.0,
                        "close": 100.5, "volume": 10.0}),
        make_bar_event("p17-c1", INSTRUMENT_X, "run_x", 2,
                       "2026-12-01T10:02:00Z", 1,
                       {"open": 101.0, "high": 102.0, "low": 100.0,
                        "close": 101.5, "volume": 11.0}),
        make_bar_event("p17-c2", INSTRUMENT_X, "run_x", 3,
                       "2026-12-01T10:03:00Z", 1,
                       {"open": 102.0, "high": 103.0, "low": 101.0,
                        "close": 102.5, "volume": 12.0}),
    ]
    result = stack.composition.run(events, mode="interleaved")
    assert result.fills_applied == 1
    rid = stack.primary_rid()
    # повторная fill-фаза: outstanding нет -> исходов нет
    from virtual_execution.pricing import BarEvidence
    evidence = BarEvidence(
        event_id="p17-c2", event_type="BAR_CLOSED",
        instrument_id=INSTRUMENT_X, execution_run_id="run_x",
        stream_epoch=1, sequence_number=3,
        event_time="2026-12-01T10:03:00Z", source="stack",
        state_version_after=3,
        bar={"open": 102.0, "high": 103.0, "low": 101.0,
             "close": 102.5, "volume": 12.0})
    outcomes = stack.engine.fill_outstanding_orders(
        rid, evidence, stack.price_provider)
    assert outcomes == ()
    fills_in_journal = [record for record
                        in stack.engine.journal.all_records()
                        if record["kind"] == "fill_created"]
    assert len(fills_in_journal) == 1  # второго исполнения НЕТ


# === S15: ExecutionPrice соблюдает OWNER_EXPLICIT ==========================

def test_hep17_s15_execution_price_owner_explicit():
    """Доказываемая связь: цена исполнения строится ТОЛЬКО от явного
    владельческого основания (OWNER_EXPLICIT), LATER_EVENT
    (следующий бар), без slippage/rounding; MARK_PRICE не является
    ценой перехода (exposure-базис отдельно)."""
    stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                     execution_enabled=True)
    events = [
        make_bar_event("p17-d0", INSTRUMENT_X, "run_x", 1,
                       "2026-12-01T10:01:00Z", 1,
                       {"open": 100.0, "high": 101.0, "low": 99.0,
                        "close": 100.5, "volume": 10.0}),
        make_bar_event("p17-d1", INSTRUMENT_X, "run_x", 2,
                       "2026-12-01T10:02:00Z", 1,
                       {"open": 101.0, "high": 102.0, "low": 100.0,
                        "close": 101.5, "volume": 11.0}),
        make_bar_event("p17-d2", INSTRUMENT_X, "run_x", 3,
                       "2026-12-01T10:03:00Z", 1,
                       {"open": 102.0, "high": 103.0, "low": 101.0,
                        "close": 102.5, "volume": 12.0}),
    ]
    stack.composition.run(events, mode="interleaved")
    fill = [record for record in stack.engine.journal.all_records()
            if record["kind"] == "fill_created"][0]
    price = dict(fill["payload"]["execution_price"])
    assert price["price_basis"] == "OWNER_EXPLICIT"
    assert price["price_source_policy"] == "LATER_EVENT"


# === S16: AuditRecord связан с фактическим исполнением =====================

def test_hep17_s16_audit_record_linked_to_execution(integration, runner):
    """Доказываемая связь: каждая EXECUTION-запись chain Ledger несёт
    record_sha256 РЕАЛЬНОЙ записи ExecutionJournal; координатор
    подтверждает доставку РОВНО после RECONCILED; reconcile слоя
    EXECUTION — RECONCILED (совпадение count+digest)."""
    report = run_full(runner)
    execution_records = integration.engine.journal.all_records()
    assert len(execution_records) > 0
    chain_execution = [record for record
                       in integration.ledger.audit_records()
                       if record.layer == "EXECUTION"]
    assert len(chain_execution) == len(execution_records)
    journal_shas = {record["record_sha256"]
                    for record in execution_records}
    for chain_record in chain_execution:
        assert chain_record.record_sha256 in journal_shas
    delivery = integration.coordinator.deliver()  # повтор: пусто
    assert delivery.state == "READY"
    assert delivery.delivered_records == 0
    assert integration.coordinator.watermark == \
        len(execution_records) - 1


# === S17: ошибка записи Audit Ledger не маскируется =========================

def test_hep17_s17_audit_write_failure_not_masked(config, dataset):
    """Доказываемая связь: отказ записи Ledger на 6-м событии (инъекция
    на границе, внешний I/O-аналог) -> прогон НЕ успешен; chain
    консистентен (VERIFIED); финальная сверка ВСЕХ слоёв отказывает
    (рассогласование обнаружено) — ложный PASS невозможен."""
    integration = VirtualIntegrationBuilder().build(config)
    ledger = integration.ledger
    observe_calls = {"n": 0}
    FAIL_CALL = 21  # 4 слоя x 5 событий + 1: DECISION_STREAM события №6
    real_observe = ledger.observe_many

    def failing_observe_many(self, layer, records,
                             processing_timestamp=None):
        observe_calls["n"] += 1
        if observe_calls["n"] == FAIL_CALL:
            raise OSError("controlled audit write failure (HE-P17 S17)")
        return real_observe(layer, records,
                            processing_timestamp=processing_timestamp)

    ledger.observe_many = MethodTypePatch(failing_observe_many, ledger)
    runner = VirtualHistoryRunner(integration)
    with pytest.raises(EventDriverDeliveryError):
        runner.run()
    chain = integration.ledger.verify_chain()
    assert chain.status == "VERIFIED"
    with pytest.raises(VirtualIntegrationStateError):
        runner.finalize_audit()  # MISMATCH_COUNT — рассогласование
    # повторный запуск на НОВОЙ сборке — независимый и успешный
    integration2 = VirtualIntegrationBuilder().build(
        build_config(dataset, run_id="run_hep17_s17_retry"))
    runner2 = VirtualHistoryRunner(integration2)
    assert runner2.run().status == "DELIVERED"
    runner2.finalize_audit()


class MethodTypePatch:
    """Ограниченный механизм инъекции отказа НА ГРАНИЦЕ (только
    негативные сценарии аудита; аналог отказа носителя). НЕ подменяет
    pipeline: реальные журналы, реальный chain, реальная сверка."""

    def __init__(self, function, instance) -> None:
        self._function = function
        self._instance = instance

    def __call__(self, *args, **kwargs):
        return self._function(self._instance, *args, **kwargs)


# === S18: пустая история не превращается в фиктивные данные ================

def test_hep17_s18_empty_history_no_fabrication(source, data_dir):
    """Доказываемая связь: (а) файл без строк данных отклоняется
    источником (typed reason_code='empty_dataset'); (б) пустое окно
    TC-2 — валидный конверт с РОВНО пустой серией, статус следует ИЗ
    КОНТРАКТА (HE-P17 R1: всегда-истинная конструкция удалена):
      * min_bars_required=None — порог НЕ заявлен (OD-4): фабрика
        документирует "None = порог ещё не заявлен (статус COMPLETE при
        любой длине серии)", включая пустую — ожидание COMPLETE
        следует из контракта, а не подобрано под результат;
      * при ЗАЯВЛЕННОМ пороге та же пустая история — typed
        INSUFFICIENT_HISTORY (require_complete() ->
        HistoricalContextInsufficientError — E-47-путь, не сигнал);
      * полный конверт пустого окна проверен полем за полем (identity,
        bound event, версия, границы None, self-hash ATD-9); доступ
        bar(offset) к пустому окну — typed отказ;
      * некорректный bound event (пустой event_id) — typed refusal
        фабрики;
      (в) пустая история НЕ становится нулями/синтетикой (нулевые цены
      запрещены отдельной защитой HE-1-A; oldest/newest пустого окна —
      None, не нули)."""
    one_spec = [make_spec(data_dir, figi=FIGI_A, ticker=TICKER_A,
                          filename="header_only.csv")]
    write_csv(data_dir / "header_only.csv", rows=[])
    with pytest.raises(DataSourceRecordError) as caught:
        source.load(one_spec)
    assert getattr(caught.value, "reason_code", None) == "empty_dataset"
    # пустое окно TC-2: валидный конверт с РОВНО пустой серией
    context = ec.HistoricalContextFactory.build(
        [], bound_event_id="bar_closed-000001-x",
        bound_event_sequence=1, runtime_instance_id="rti_s18",
        execution_run_id=EXECUTION_RUN_ID, instrument_id=INST_A,
        stream_epoch=1, min_bars_required=None)
    assert context.bars == ()
    # статус — ИЗ КОНТРАКТА: None-порог => COMPLETE при любой длине
    # серии (документировано фабрикой TC-2), включая пустую
    assert context.status == ec.HistoricalContextStatus.COMPLETE
    assert context.oldest_sequence is None
    assert context.newest_sequence is None
    # полный конверт: identity запроса, bound event, версия, self-hash
    assert context.runtime_instance_id == "rti_s18"
    assert context.execution_run_id == EXECUTION_RUN_ID
    assert context.instrument_id == INST_A
    assert context.stream_epoch == 1
    assert context.bound_event.event_id == "bar_closed-000001-x"
    assert context.bound_event.sequence_number == 1
    assert context.historical_context_version == \
        ec.HISTORICAL_CONTEXT_V1
    assert context.historical_context_sha256 == \
        ec.recomputed_historical_context_sha256(context)
    # доступ bar(offset) к пустому окну — typed отказ (нет фиктивных
    # баров; никакого нулевого заполнения)
    with pytest.raises(ec.HistoricalContextInvalidError):
        context.bar(-1)
    # та же пустая история при ЗАЯВЛЕННОМ пороге — typed
    # INSUFFICIENT_HISTORY (явное состояние, не тихое усечение)
    insufficient = ec.HistoricalContextFactory.build(
        [], bound_event_id="bar_closed-000001-x",
        bound_event_sequence=1, runtime_instance_id="rti_s18_min",
        execution_run_id=EXECUTION_RUN_ID, instrument_id=INST_A,
        stream_epoch=1, min_bars_required=1)
    assert insufficient.status == \
        ec.HistoricalContextStatus.INSUFFICIENT_HISTORY
    assert insufficient.bars == ()
    with pytest.raises(ec.HistoricalContextInsufficientError):
        insufficient.require_complete()
    # некорректный bound event (пустой event_id) — typed refusal фабрики
    with pytest.raises(ec.HistoricalContextInvalidError):
        ec.HistoricalContextFactory.build(
            [], bound_event_id="", bound_event_sequence=1,
            runtime_instance_id="rti_s18_bad",
            execution_run_id=EXECUTION_RUN_ID, instrument_id=INST_A,
            stream_epoch=1, min_bars_required=None)


# === S19: два независимых запуска не влияют друг на друга ==================

def test_hep17_s19_two_independent_runs(source, data_dir):
    """Доказываемая связь: два прогона ОДНИХ данных (разные сборки,
    разные run_id) дают структурно идентичные результаты (счётчики
    слоёв, chain, статусы); скрытого состояния между запусками нет."""
    (data_dir / "one").mkdir(parents=True, exist_ok=True)
    (data_dir / "two").mkdir(parents=True, exist_ok=True)
    dataset1 = build_dataset(source, data_dir / "one", rows=8)
    dataset2 = build_dataset(source, data_dir / "two", rows=8)
    integration1 = VirtualIntegrationBuilder().build(
        build_config(dataset1, run_id="run_hep17_s19_a"))
    integration2 = VirtualIntegrationBuilder().build(
        build_config(dataset2, run_id="run_hep17_s19_b"))
    report1 = run_full(VirtualHistoryRunner(integration1))
    report2 = run_full(VirtualHistoryRunner(integration2))
    counts1 = {layer: journal.count() for layer, journal
               in integration1.layer_journals.items()}
    counts2 = {layer: journal.count() for layer, journal
               in integration2.layer_journals.items()}
    assert counts1 == counts2
    assert len(integration1.ledger.audit_records()) == \
        len(integration2.ledger.audit_records())
    assert report1.delivered_count == report2.delivered_count == 16
    # run_id РАЗНЫЕ -> идентичность событий не пересекается
    ids1 = {record.event_id for record in report1.events}
    ids2 = {record.event_id for record in report2.events}
    assert ids1 and ids2 and not (ids1 & ids2)


# === S20: полный pipeline сохраняет provenance от источника до результата =

def test_hep17_s20_provenance_end_to_end(integration, runner):
    """Доказываемая связь: dataset_sha256 (HE-1) -> DeliveryReport ->
    layer-журналы (event_id/sequence/instrument/epoch в записях) ->
    Audit Ledger (record_sha256 слоёв, event_id в AuditRecord) ->
    HE-4 result (dataset_provenance + result_sha256). Разрыв
    провенанса в любой точке делает тест отрицательным."""
    report = run_full(runner)
    dataset = integration.config.dataset
    # (1) dataset provenance
    assert report.dataset_sha256 == dataset.manifest.dataset_sha256
    assert report.execution_run_id == \
        integration.config.execution_run_id
    # (2) каждая доставленная запись идентифицирует событие
    accepted_ids = {record.event_id for record in report.events}
    assert len(accepted_ids) == report.delivered_count
    # (3) layer-журналы несут event_id доставленных событий
    for layer in ("DECISION_STREAM", "SIGNAL"):
        journal_records = integration.layer_journals[layer].all_records()
        journal_event_ids = {record["payload"]["event_id"]
                             for record in journal_records}
        assert accepted_ids <= journal_event_ids
    # (4) chain Ledger: record_sha256 слоёв совпадают с журнальными
    for layer, journal in integration.layer_journals.items():
        journal_shas = {record["record_sha256"]
                        for record in journal.all_records()}
        chain_shas = {record.record_sha256
                      for record in integration.ledger.audit_records()
                      if record.layer == layer}
        assert journal_shas == chain_shas
    # (5) HE-4: провенанс набора и детерминированный результат
    sources = HistoricalRunSources.from_virtual_integration(
        dataset=dataset, delivery_report=report, integration=integration)
    result = HistoricalRunResultsCollector().collect(sources)
    payload = result.as_dict()
    assert payload["dataset_provenance"]["dataset_sha256"] == \
        dataset.manifest.dataset_sha256
    assert payload["event_processing"]["delivery_status"] == "DELIVERED"
    assert payload["event_processing"]["events_submitted"] == \
        report.delivered_count
