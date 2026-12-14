# historical_engine/tests/stage_f1_fixtures.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE F1. Детерминированные
# тестовые фабрики (прецедент hep16b_fixtures.py Stage B; [FIXTURE] —
# метка тестовой архитектуры: fixture-исполнитель НЕ является
# доказательством производственного поведения).
#
# Назначение: сборка РЕАЛЬНОГО контура F1 вокруг РЕАЛЬНОГО runtime H.3/H.5
# без сети, брокера, wall-clock и случайности:
#   * assemble_f1_instance — РЕАЛЬНЫЙ RuntimeInstance через штатный
#     RuntimeAssembler (фикс-каталог runtime_test_blocks H.3);
#   * make_f1_loop — штатный SequentialEventLoop (H.5);
#   * make_bar_source — штатный InMemoryBarSource (H.5) с
#     детерминированной сеткой синтетических баров (только BAR_CLOSED,
#     контракт HE-2);
#   * build_f1_dataset — синтетический HistoricalDataset штатным
#     загрузчиком HE-1 (для драйверных тестов);
#   * assemble_f1_driver — штатный HistoricalEventDriver (HE-2) с
#     CertifiedProgressionSink (F1) — полная реальная цепочка.
#
# ВСЕ данные синтетические и детерминированные; торговые значения
# произвольны и не являются стратегическими параметрами.

from __future__ import annotations

import json
import os
import sys

from block_registry.registry import BlockRegistry

# Принятые поставки: корни на sys.path подготовлены conftest HE-1.

STRATEGY_ID = "he_p16_stage_f1_fixture"
PROFILE_ID = "he_p16_stage_f1_profile"
DEFAULT_RUN_ID = "run_stage_f1_fixture"
FIGI = "BBG000000101"
TICKER = "F1A"
INSTRUMENT_ID = "inst_f1_fixture"

# Детерминированная сетка синтетического времени: 5-минутные метки UTC
# 2026-01-05 10:00 .. (контекст временной сетки conftest HE-1).
BAR_TIME_BASE_MINUTE = 10 * 60

# Заголовок/строки синтетического CSV (формат conftest HE-1).
CSV_HEADER = "time,open,high,low,close,volume"


def synthetic_timestamp(index: int) -> str:
    minute_of_day = BAR_TIME_BASE_MINUTE + 5 * index
    hour, minute = divmod(minute_of_day, 60)
    return f"2026-01-05T{hour:02d}:{minute:02d}:00Z"


def synthetic_rows(count: int) -> "list[str]":
    rows = []
    for index in range(count):
        open_price = 100.0 + index * 0.5
        rows.append(
            f"{synthetic_timestamp(index)},{open_price},"
            f"{open_price + 2.0},{open_price - 1.0},"
            f"{open_price + 1.0},{1000.0 + 10 * index}")
    return rows


def write_csv(path, rows: "list[str]") -> None:
    path.write_text("\n".join([CSV_HEADER] + rows) + "\n",
                    encoding="utf-8")


def fixture_bar(index: int) -> dict:
    """Детерминированный синтетический бар (валидная геометрия по
    построению: high = open+2, low = open-1, close = open+1)."""
    return {
        "event_time": synthetic_timestamp(index),
        "bar": {"open": 100.0 + index * 0.5,
                "high": 100.0 + index * 0.5 + 2.0,
                "low": 100.0 + index * 0.5 - 1.0,
                "close": 100.0 + index * 0.5 + 1.0,
                "volume": 1000.0 + 10 * index},
    }


def load_spec_registry():
    """Фикс-каталог и спецификационный реестр принятых fixture-блоков
    (штатные тестовые компоненты H.3 runtime_test_blocks)."""
    from block_registry.catalog import (load_catalog_document,
                                        load_catalog_into_registry)
    import runtime_test_blocks
    catalog_path = os.path.join(
        os.path.dirname(os.path.abspath(runtime_test_blocks.__file__)),
        "data", "runtime_test_fixture_catalog_v1.json")
    with open(catalog_path, "r", encoding="utf-8") as handle:
        catalog = load_catalog_document(json.load(handle))
    spec_registry = BlockRegistry(allow_fixtures=True)
    load_catalog_into_registry(catalog, spec_registry)
    return spec_registry


def assemble_f1_instance(*, execution_run_id: str = DEFAULT_RUN_ID,
                         instrument_id: str = INSTRUMENT_ID,
                         runtime_prefix: str = "rti_f1t",
                         activate: bool = True):
    """РЕАЛЬНЫЙ RuntimeInstance штатной сборкой H.5 (RuntimeAssembler).

    Определение НЕ содержит торгового смысла: три fixture-блока с
    константными выходами (метка [FIXTURE]). Возвращает экземпляр в
    ACTIVE (штатный RuntimeLifecycleController).

    Correction 01 (аддитивно): activate=False возвращает экземпляр в
    INITIALIZED — целевой статус restore_snapshot H.3 (рестарт после
    терминации в окне коммитов; сценарии
    test_stage_f1_correction01_audit.py). Все прежние вызовы
    (activate по умолчанию) поведенчески идентичны.
    """
    from active_selection.manager import ActiveSelectionManager
    from parameter_profiles.model import ParameterProfile
    from parameter_profiles.store import ProfileStore
    from runtime_orchestration import (ExecutionRunRegistry,
                                       InstrumentDirectory,
                                       RuntimeAssembler,
                                       RuntimeLifecycleController)
    from strategy_runtime import (ExecutiveBlockRegistry, RuntimeManager,
                                  SequentialIdGenerator)
    from strategy_definitions.model import DefinitionDocument
    from strategy_definitions.store import DefinitionStore
    from runtime_test_blocks import RUNTIME_TEST_EXECUTORS

    spec_registry = load_spec_registry()
    exec_registry = ExecutiveBlockRegistry()
    for executor in RUNTIME_TEST_EXECUTORS:
        exec_registry.register(executor,
                               specification_registry=spec_registry)

    definition = DefinitionDocument.from_mapping({
        "schema_version": "strategy_definition_v1",
        "strategy_id": STRATEGY_ID,
        "strategy_version": "1.0.0",
        "family": "trend_following",
        "name": "F1 fixture",
        "description": "deterministic fixture definition",
        "blocks": [
            {"instance_id": "const_value", "block_id": "test_const_output",
             "block_version": "1.0.0", "role": "entry_confirmation"},
            {"instance_id": "counter", "block_id": "test_linear_counter",
             "block_version": "1.0.0", "role": "entry_filter"},
            {"instance_id": "price_delta",
             "block_id": "test_last_price_delta",
             "block_version": "1.0.0", "role": "entry_filter"},
        ],
        "parameters": [
            {"name": "entry_value_min", "param_type": "float",
             "required": True, "description": "fixture"},
            {"name": "entry_delta_veto_min", "param_type": "float",
             "required": True, "description": "fixture"},
            {"name": "entry_count_min", "param_type": "float",
             "required": True, "description": "fixture"},
            {"name": "weight_counter", "param_type": "float",
             "minimum": 0.0, "required": True, "description": "fixture"},
            {"name": "score_threshold", "param_type": "float",
             "required": True, "description": "fixture"},
        ],
        "entry_logic": {
            "mandatory": [{"condition_id": "c_const_above_min",
                           "instance_id": "const_value", "operator": "gt",
                           "operand_param": "entry_value_min"}],
            "veto": [{"condition_id": "c_delta_too_low",
                      "instance_id": "price_delta", "operator": "lt",
                      "operand_param": "entry_delta_veto_min"}],
            "scoring_groups": [{"group_id": "g_counter",
                                "conditions": [{"condition_id":
                                                "c_count_enough",
                                                "instance_id": "counter",
                                                "operator": "ge",
                                                "operand_param":
                                                "entry_count_min"}],
                                "weight_param": "weight_counter"}],
        },
    })
    params = {
        "const_value.value": 5.0,
        "counter.slope": 1.0, "counter.intercept": 0.0,
        "price_delta.scale": 1.0,
        "entry_value_min": 4.0, "entry_delta_veto_min": -1.0,
        "entry_count_min": 2.0, "weight_counter": 2.0,
        "score_threshold": 1.5,
    }
    bindings = []
    for name in sorted(params):
        if "." in name:
            bindings.append({
                "param_name": name,
                "source": {"kind": "block_instance",
                           "instance_id": name.split(".", 1)[0]}})
        else:
            bindings.append({"param_name": name,
                             "source": {"kind": "definition"}})
    profile = ParameterProfile.from_mapping({
        "schema_version": "parameter_profile_v1",
        "profile_id": PROFILE_ID, "profile_version": "1.0.0",
        "strategy_id": STRATEGY_ID, "strategy_version": "1.0.0",
        "param_spec_bindings": bindings,
        "params": {key: params[key] for key in sorted(params)},
        "created_at_utc": "2026-12-11T00:00:00Z",
    })
    dstore, pstore = DefinitionStore(), ProfileStore()
    dstore.register(definition)
    pstore.register(profile)
    selection = ActiveSelectionManager(dstore, pstore, spec_registry)
    directory = InstrumentDirectory()
    directory.bind(figi=FIGI, ticker=TICKER, instrument_id=instrument_id)
    assembler = RuntimeAssembler(
        definitions=dstore, profiles=pstore, selection=selection,
        specification_registry=spec_registry,
        executive_registry=exec_registry,
        run_registry=ExecutionRunRegistry(
            id_generator=lambda: execution_run_id),
        instruments=directory,
        runtime_manager=RuntimeManager(
            id_generator=SequentialIdGenerator(prefix=runtime_prefix)),
    )
    assembled = assembler.assemble(
        figi=FIGI, ticker=TICKER, execution_run_id=execution_run_id,
        strategy_id=STRATEGY_ID, profile_id=PROFILE_ID,
        profile_version="1.0.0", data_source_id="stage_f1_fixture")
    instance = assembled.instance
    if activate:
        RuntimeLifecycleController().activate(instance)
    return instance


def make_f1_loop(*instances):
    """РЕАЛЬНЫЙ SequentialEventLoop над РЕАЛЬНЫМИ экземплярами
    (штатные EventDispatcher + ExecutionRunRegistry)."""
    from runtime_orchestration import (EventDispatcher,
                                       ExecutionRunRegistry,
                                       SequentialEventLoop)
    run_ids = sorted({instance.execution_run_id for instance in instances})
    assert len(run_ids) == 1, "фикстура рассчитана на один execution run"
    dispatcher = EventDispatcher(
        instances={instance.runtime_instance_id: instance
                   for instance in instances},
        run_registry=ExecutionRunRegistry(
            id_generator=lambda: run_ids[0]))
    return SequentialEventLoop(dispatcher=dispatcher)


def make_bar_source(*, instrument_id: str = INSTRUMENT_ID,
                    execution_run_id: str = DEFAULT_RUN_ID,
                    bar_count: int = 6, stream_epoch: int = 1,
                    source: str = "stage_f1_fixture"):
    """Штатный InMemoryBarSource (H.5) с детерминированными барами;
    возвращает (source_obj, events); события только BAR_CLOSED
    (open_session=False, close_session=False — контракт HE-2).

    Примечание: event_id источника детерминирован ТОЛЬКО identity потока
    (instrument_id, execution_run_id, stream_epoch) + sequence_number
    (bar_source.py:_make_event_id) — от содержимого баров и метки
    источника НЕ зависит. Это позволяет тестам строить события-подмены
    с ТОЧНО теми же event_id/sequence (та же identity потока), но другим
    payload/event_time — воспроизводимые «похожие записи»."""
    from runtime_orchestration.bar_source import InMemoryBarSource
    source_obj = InMemoryBarSource(
        instrument_id=instrument_id, execution_run_id=execution_run_id,
        stream_epoch=stream_epoch, source=source,
        open_session=False, close_session=False)
    source_obj.load_bars([fixture_bar(index) for index in range(bar_count)])
    return source_obj, tuple(source_obj.events())


def build_f1_dataset(tmp_path, *, rows: int = 6,
                     instruments=((FIGI, TICKER),)):
    """Синтетический HistoricalDataset штатным загрузчиком HE-1
    (synthetic CSV в tmp_path; детерминированные строки)."""
    from historical_engine.data_source import HistoricalDataSource

    source = HistoricalDataSource()
    specs = []
    from historical_engine.data_source import InstrumentFileSpec
    for position, (figi, ticker) in enumerate(instruments):
        filename = f"f1_{position}.csv"
        write_csv(tmp_path / filename, synthetic_rows(rows))
        specs.append(InstrumentFileSpec(
            figi=figi, ticker=ticker,
            csv_path=str(tmp_path / filename), uid=f"f1-uid-{position}"))
    return source.load(specs)


def assemble_f1_driver(dataset, *, execution_run_id: str = DEFAULT_RUN_ID,
                       stream_epoch: int = 1, bar_count: int = 6):
    """ПОЛНАЯ РЕАЛЬНАЯ цепочка F1: HistoricalEventDriver (HE-2) ->
    CertifiedProgressionSink (F1) -> SequentialEventLoop (H.5) ->
    EventDispatcher -> RuntimeInstance.process_event; контур носителя
    строится от якоря ПЕРВОГО события плана.

    Возвращает (driver, carrier, instance).
    """
    from historical_engine.clock import SimulationClock
    from historical_engine.event_driver import HistoricalEventDriver
    from historical_engine.carrier_integration import (
        BarProgressionCarrierRuntime, CertifiedProgressionSink)
    from runtime_orchestration import InstrumentDirectory

    instance = assemble_f1_instance(execution_run_id=execution_run_id)
    loop = make_f1_loop(instance)
    directory = InstrumentDirectory()
    directory.bind(figi=FIGI, ticker=TICKER, instrument_id=INSTRUMENT_ID)

    # План первого события — штатный источник (та же сетка, что и у
    # драйвера): якорь входа берётся из РЕАЛЬНОГО первого события плана.
    _source, events = make_bar_source(
        bar_count=bar_count, stream_epoch=stream_epoch)
    anchor = anchor_of_first_event(events)
    carrier = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_f1_fixture",
        instance=instance, stream_epoch=stream_epoch,
        opened_event_anchor=anchor)
    sink = CertifiedProgressionSink(event_loop=loop, carriers={
        instance.runtime_instance_id: carrier})
    driver = HistoricalEventDriver(
        dataset=dataset, clock=SimulationClock(), runtime_sink=sink,
        instrument_directory=directory,
        execution_run_id=execution_run_id, stream_epoch=stream_epoch)
    return driver, carrier, instance


def anchor_of_first_event(events) -> dict:
    """Якорь входа (E-77) от ПЕРВОГО события потока (порядок события,
    НЕ бар-счёт; семантика входа — OD-3/F2, здесь не кодируется)."""
    return {"event_id": events[0].event_id,
            "sequence_number": events[0].sequence_number}
