# exit_contracts/tests/hep16b_fixtures.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE B. Не-торговые тестовые
# фикстуры-фабрики ([FIXTURE] — метка тестовой архитектуры §18; fixture
# executor не считается доказательством производственного поведения).
#
# Назначение: единые builders для матриц C/HC/S/R/A — детерминированные,
# без сети/времени/случайности; торговые значения произвольны и не
# являются стратегическими параметрами.

from __future__ import annotations

from typing import Mapping

from exit_contracts.exit_result import (
    EvaluationStatus,
    EventBinding,
    ExitResult,
    ExitResultFactory,
    TradingOutcome,
)
from exit_contracts.exit_result_adapter import (
    ExitResultAdapter,
    MappingRules,
    PolicyBinding,
)
from exit_contracts.historical_context import (
    ClosedBarRecord,
    HistoricalContext,
    HistoricalContextFactory,
)
from exit_contracts.position_context import (
    PositionContext,
    PositionContextFactory,
    PositionSection,
)
from exit_contracts.state_document import StateDocumentCodec
from exit_contracts.versioning import MAPPING_TABLE_VERSION_UNRATIFIED

# Детерминированные невалеve-значения фикстур (НЕ торговые параметры).
FIXTURE_IDS = {
    "runtime_instance_id": "runtime-instance-fixture-1",
    "execution_run_id": "execution-run-fixture-1",
    "instrument_id": "FIXTURE-FIGI-0001",
    "block_instance_id": "exit-block-fixture-1",
}
POSITION_ID_FIXTURE = "ab" * 32  # 64 hex символа
HASH_FIXTURE = "cd" * 32         # 64 hex символа

EVENT_TIME_BASE = "2026-01-02T10:00:00Z"


def opened_anchor(sequence_number: int = 5, event_id: str = "anchor-ev-1",
                  state_version_after: int = 2) -> Mapping:
    """E-77 состав якоря входа (event_time=None вербатимно)."""
    return {
        "event_id": event_id,
        "event_type": "BAR_CLOSED",
        "sequence_number": sequence_number,
        "stream_epoch": 0,
        "state_version_after": state_version_after,
        "event_time": None,
    }


def open_section(**overrides) -> PositionSection:
    """Полная валидированная OPEN-секция (значения — произвольные
    не-торговые константы фикстур)."""
    values = dict(
        position_id=POSITION_ID_FIXTURE,
        position_side="LONG",
        entry_price=100.0,
        opened_event_anchor=opened_anchor(),
        opened_qty=10.0,
        accrued_entry_fee=0.5,
        stream_epoch=0,
        position_seq=1,
        remaining_qty=10.0,
        fees_paid_total=0.5,
        realized_pnl=0.0,
        status="OPEN",
    )
    values.update(overrides)
    return PositionSection(**values)


def build_open_context(**overrides) -> PositionContext:
    ids = dict(FIXTURE_IDS)
    header_kwargs = dict(
        runtime_instance_id=ids["runtime_instance_id"],
        execution_run_id=ids["execution_run_id"],
        instrument_id=ids["instrument_id"],
        stream_epoch=0,
        state_version=7,
    )
    header_kwargs.update({k: v for k, v in overrides.items()
                          if k in header_kwargs})
    section = overrides.get("position_section", open_section())
    return PositionContextFactory.build_open(section, **header_kwargs)


def build_flat_context(**overrides) -> PositionContext:
    ids = dict(FIXTURE_IDS)
    header_kwargs = dict(
        runtime_instance_id=ids["runtime_instance_id"],
        execution_run_id=ids["execution_run_id"],
        instrument_id=ids["instrument_id"],
        stream_epoch=0,
        state_version=7,
    )
    header_kwargs.update(overrides)
    return PositionContextFactory.build_flat(**header_kwargs)


def bar_record(sequence_number: int, *,
               open_: float = 10.0, high: float = 11.0, low: float = 9.0,
               close: float = 10.5, volume: float = 1000.0) -> ClosedBarRecord:
    """Детерминированный закрытый бар фикстуры (sequence — порядок его
    собственного BAR_CLOSED события; НЕ счётчик баров)."""
    minute = sequence_number % 60
    event_time = (
        f"{EVENT_TIME_BASE[:11]}10:{minute:02d}:00Z"
        if sequence_number < 60 else
        f"{EVENT_TIME_BASE[:11]}11:{minute:02d}:00Z")
    return ClosedBarRecord(
        open=open_, high=high, low=low, close=close, volume=volume,
        sequence_number=sequence_number, event_time=event_time)


def build_historical_context(bars, *, bound_event_sequence: int = 100,
                             bound_event_id: str = "bound-ev-1",
                             min_bars_required=None,
                             instrument_id=None) -> HistoricalContext:
    ids = dict(FIXTURE_IDS)
    return HistoricalContextFactory.build(
        list(bars),
        bound_event_id=bound_event_id,
        bound_event_sequence=bound_event_sequence,
        runtime_instance_id=ids["runtime_instance_id"],
        execution_run_id=ids["execution_run_id"],
        instrument_id=instrument_id or ids["instrument_id"],
        stream_epoch=0,
        min_bars_required=min_bars_required,
    )


def event_binding(sequence_number: int = 42,
                  event_id: str = "result-ev-1") -> EventBinding:
    return EventBinding(
        event_id=event_id,
        sequence_number=sequence_number,
        stream_epoch=0,
        state_version_after=9,
    )


def evaluated_result(outcome: TradingOutcome,
                     payload: Mapping | None = None,
                     binding: EventBinding | None = None) -> ExitResult:
    return ExitResultFactory.evaluated(
        FIXTURE_IDS["block_instance_id"],
        binding or event_binding(),
        outcome,
        dict(payload) if payload is not None else {"level": 99.5},
    )


def not_evaluated_result(status: EvaluationStatus,
                         payload: Mapping | None = None,
                         binding: EventBinding | None = None) -> ExitResult:
    return ExitResultFactory.not_evaluated(
        FIXTURE_IDS["block_instance_id"],
        binding or event_binding(),
        status,
        dict(payload) if payload is not None else {"detail": "fixture"},
    )


def empty_mapping_rules() -> MappingRules:
    """Единственная поддерживаемая в Stage B таблица: ПУСТАЯ v0."""
    return MappingRules(
        table_version=MAPPING_TABLE_VERSION_UNRATIFIED,
        outcome_to_bool={})


def default_adapter() -> ExitResultAdapter:
    """Fail-closed адаптер Stage B: пустая таблица v0."""
    return ExitResultAdapter(empty_mapping_rules(),
                             PolicyBinding(
                                 intrabar_policy_version=
                                 "unratified-od1-pending"))


def build_state_document(payload: Mapping | None = None, *,
                         schema_version: str = "fixture_state_v1",
                         block_instance_id: str | None = None):
    return StateDocumentCodec.build(
        state_schema_version=schema_version,
        block_instance_id=block_instance_id
        or FIXTURE_IDS["block_instance_id"],
        payload=dict(payload) if payload is not None
        else {"counter": 3, "level": 100.5},
    )
