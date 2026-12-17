# Deterministic evidence-bundle builders for the F3-A test suite.
#
# Strategy (read-only, no protected files touched):
#   1. REAL production runs via the public HE-3 contour
#      (VirtualIntegrationBuilder + VirtualHistoryRunner) -> bundle from
#      public read-only accessors (A1/A2/A7/A9-TC1/A8/A10/VPM).
#   2. REAL F1 contour runs (stage_f1_fixtures precedent) -> bundle
#      with A3/A4/A5 + live correlate_delivery_report verdicts.
#   3. Synthetic corruption/segmentation of bundle dictionaries for
#      the refusal scenarios (the harness validates ленты post-hoc; it
#      does not depend on evidence provenance).
#
# Everything is deterministic: no wall-clock, no randomness.

from __future__ import annotations

import copy
import dataclasses
import importlib.util
import os
import sys

import pytest

from historical_engine.data_source import HistoricalDataSource, \
    InstrumentFileSpec
from historical_engine.results import HistoricalRunResultsCollector, \
    HistoricalRunSources
from historical_engine.virtual_integration import VirtualIntegrationBuilder, \
    VirtualHistoryRunner, VirtualRunConfig

# --- stage_f1 fixtures (public helper module; not collected by pytest) --
import stage_f1_fixtures as f1

from validators.canonical import canonical_sha256
from validators.immutability import jsonable_copy
from audit_ledger.model import AUDIT_RECORD_FIELDS

# --- load the HE-4 fixture builders (importlib with a unique module
# name; the file itself stays a normal existing-suite test module) ------
_HE_TESTS_DIR_ABS = os.path.realpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)),
                 "..", "..", "..", "historical_engine", "tests"))
if not os.path.isdir(_HE_TESTS_DIR_ABS):
    # fallback: locate via sys.path candidates
    for _candidate in sys.path:
        _probe = os.path.join(_candidate, "test_he4_results.py")
        if os.path.isfile(_probe):
            _HE_TESTS_DIR_ABS = os.path.realpath(_candidate)
            break
_HE4_FIXTURES_PATH = os.path.join(_HE_TESTS_DIR_ABS, "test_he4_results.py")
_HE1_CONFTEST_PATH = os.path.join(_HE_TESTS_DIR_ABS, "conftest.py")
if not os.path.isfile(_HE4_FIXTURES_PATH):
    raise pytest.UsageError(
        f"test_he4_results.py not found ({_HE4_FIXTURES_PATH})")


def _ensure_he1_conftest_as_conftest():
    """Make `from conftest import ...` inside test_he4_results resolve to
    the HE-1 conftest (repo precedent: test modules import conftest by
    plain name). The previous sys.modules["conftest"] (if any) is
    restored after loading."""
    existing = sys.modules.get("conftest")
    if existing is not None and os.path.realpath(
            getattr(existing, "__file__", "")) == _HE1_CONFTEST_PATH:
        return existing, False
    spec = importlib.util.spec_from_file_location(
        "f3a_he1_conftest", _HE1_CONFTEST_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules["f3a_he1_conftest"] = module
    sys.modules["conftest"] = module
    spec.loader.exec_module(module)
    return module, True


_he1_conftest_module, _he1_conftest_swapped = \
    _ensure_he1_conftest_as_conftest()
FIGI_B = getattr(_he1_conftest_module, "FIGI_B", None)
TICKER_B = getattr(_he1_conftest_module, "TICKER_B", None)
# INSTRUMENT_B comes from the two-instrument precedent itself
# (test_stage_f1_delivery_correlation.py:59); the HE-1 conftest
# provides only FIGI_B/TICKER_B.
INSTRUMENT_B = "inst_f1_fixture_b"
_spec = importlib.util.spec_from_file_location(
    "f3a_he4_fixture_source", _HE4_FIXTURES_PATH)
he4 = importlib.util.module_from_spec(_spec)
sys.modules["f3a_he4_fixture_source"] = he4
try:
    _spec.loader.exec_module(he4)
finally:
    # restore the pre-existing "conftest" binding (pytest's own or none)
    _existing = sys.modules.get("f3a_he1_conftest")
    if "conftest" in sys.modules and             sys.modules["conftest"] is _existing:
        previous = sys.modules.pop("conftest", None)
        if previous is not None:
            del previous

COLLECTOR = HistoricalRunResultsCollector()

BUNDLE_SCHEMA = "he_p16_f3_evidence_v1"

# Fixed harness-side config identity for synthetic bundles.
SYNTH_CONFIG = {
    "virtual_run_config": {
        "bindings": [["BBG000000101", "F1A", "inst_f1_fixture"]],
        "definition_mapping": {"schema_version": "strategy_definition_v1",
                               "strategy_id": "he_p16_stage_f1_fixture"},
        "profile_mapping": {"schema_version": "parameter_profile_v1",
                            "profile_id": "he_p16_stage_f1_profile"},
        "data_source_id": "he4_impl_fixture_dataset_v1",
        "execution_policy_version": "he3_execution_v1",
        "risk_constraints": {},
        "risk_profile_id": "he3_contour_risk_profile",
        "risk_policy_version": "he3_contour_risk_v1",
        "decision_condition_bindings": {"c_count_enough": "count"},
        "decision_scoring_threshold_param": "score_threshold",
        "position_policy": {"position_policy_version":
                            "he3_contour_position_v1"},
        "price_source_label": "he3_price_provider",
        "source_label": "he3_virtual_integration",
    },
    "dataset_manifest": {"dataset_sha256": None},  # filled at build
}


# =========================================================================
# 1. Real production run (HE-3 contour; Q-3 unwired: no A3/A4/A5)
# =========================================================================

def run_production(tmp_path, *, execution_run_id="run_f3a_prod_01",
                   rows=6, instruments=None):
    """Full HE-3 pass; returns (bundle, integration, report)."""
    from pathlib import Path as _Path
    instruments = instruments or ((he4.FIGI_A, he4.TICKER_A, he4.INST_A),)
    source = HistoricalDataSource()
    dataset = he4.build_real_dataset(
        source, _Path(tmp_path), figis=tuple(b[0] for b in instruments),
        rows=rows)
    config = VirtualRunConfig(
        dataset=dataset,
        bindings=tuple(instruments),
        definition_mapping=he4.make_definition_mapping(),
        profile_mapping=he4.make_profile_mapping(),
        execution_run_id=execution_run_id,
        data_source_id="he4_impl_fixture_dataset_v1",
        execution_policy_version=he4.EXECUTION_POLICY_VERSION,
        risk_constraints=he4.RISK_CONSTRAINTS,
        risk_profile_id=he4.RISK_PROFILE_ID,
        risk_policy_version=he4.RISK_POLICY_VERSION,
        decision_condition_bindings=he4.DECISION_CONDITION_BINDINGS,
        decision_scoring_threshold_param="score_threshold",
        position_policy=he4.build_position_policy(),
        price_source_label=he4.PRICE_SOURCE,
    )
    integration = VirtualIntegrationBuilder().build(config)
    runner = VirtualHistoryRunner(integration)
    report = runner.run()
    assert report.status == "DELIVERED"

    # ONE reconcile per layer (mirrors finalize_audit exactly once)
    reconciliations = []
    for layer, journal in integration.layer_journals.items():
        reconciliation = integration.ledger.reconcile(journal)
        reconciliations.append(dataclasses.asdict(reconciliation))

    audit_records = [
        jsonable_copy({name: getattr(record, name)
                       for name in AUDIT_RECORD_FIELDS})
        for record in integration.ledger.audit_records()]
    rids = sorted(integration.instances.keys())
    bundle = {
        "bundle_schema": BUNDLE_SCHEMA,
        "run": {
            "execution_run_id": execution_run_id,
            "stream_epoch": 1,
            "runtime_instance_ids": rids,
            "config_identity": {
                "virtual_run_config": _canonical_config(config),
                "dataset_manifest":
                    dataclasses.asdict(dataset.manifest),
            },
            "git_head": None,
        },
        "delivery_report": dataclasses.asdict(report),
        "execution_traces": {
            rid: [jsonable_copy(record)
                  for record in integration.instances[rid]
                  .execution_trace()]
            for rid in rids
        },
        "instance_state_payloads": {
            rid: jsonable_copy(
                integration.instances[rid].state_payload())
            for rid in rids
        },
        "audit_ledger": {
            "reconciliations": reconciliations,
            "layer_journals": {
                layer: [jsonable_copy(record)
                        for record in journal.all_records()]
                for layer, journal in
                integration.layer_journals.items()},
            "audit_records": audit_records,
            "audit_summary": dict(integration.ledger.audit_summary()),
            "last_audit_sha256":
                integration.ledger.last_audit_sha256(),
        },
        "collector_result": jsonable_copy(COLLECTOR.collect(
            HistoricalRunSources.from_virtual_integration(
                dataset=dataset, delivery_report=report,
                integration=integration)).as_dict()),
        "vpm": {
            "state_snapshot": jsonable_copy(
                integration.vpm.state_snapshot()),
        },
    }
    return bundle, integration, report


def _canonical_config(config: VirtualRunConfig) -> dict:
    """Canonical jsonable VirtualRunConfig identity (harness contract).
    position_policy via its public as_dict(); dataset replaced by the
    immutable manifest; registries None in fixture configs."""
    return {
        "bindings": [list(binding) for binding in config.bindings],
        "definition_mapping": copy.deepcopy(
            dict(config.definition_mapping)),
        "profile_mapping": copy.deepcopy(dict(config.profile_mapping)),
        "data_source_id": config.data_source_id,
        "execution_policy_version": config.execution_policy_version,
        "risk_constraints": copy.deepcopy(
            dict(config.risk_constraints)),
        "risk_profile_id": config.risk_profile_id,
        "risk_policy_version": config.risk_policy_version,
        "decision_condition_bindings": copy.deepcopy(
            dict(config.decision_condition_bindings)),
        "decision_scoring_threshold_param":
            config.decision_scoring_threshold_param,
        "position_policy": dict(config.position_policy.as_dict()),
        "price_source_label": config.price_source_label,
        "source_label": config.source_label,
        "specification_registry": None,
        "executive_registry": None,
    }


class _RecordingSink:
    """Test-side read-only observation wrapper around the integration
    sink (new-file test infrastructure; captures the per-event SF-1
    position_context channel records while the run executes)."""

    def __init__(self, integration) -> None:
        self._sink = integration.sink
        self._integration = integration
        self.records = []

    def __call__(self, batch):
        result = self._sink(batch)
        for record in self._integration.composition.detailed_report()[
                "event_records"]:
            self.records.append(jsonable_copy({
                "event_id": record.get("event_id"),
                "event_type": record.get("event_type"),
                "sequence_number": record.get("sequence_number"),
                "stream_epoch": record.get("stream_epoch"),
                "runtime_instance_id": record.get("runtime_instance_id"),
                "position_context": jsonable_copy(
                    record.get("position_context")),
            }))
        return result


def run_production_with_channel(tmp_path, *,
                                execution_run_id="run_f3a_channel_01",
                                rows=6, instruments=None):
    """HE-3 pass identical to run_production, but the driver is fed
    through a recording wrapper sink so the SF-1 per-event
    position_context channel is captured as evidence (A9 TC-1)."""
    from pathlib import Path as _Path
    from historical_engine.event_driver import HistoricalEventDriver
    from historical_engine.clock import SimulationClock

    instruments = instruments or ((he4.FIGI_A, he4.TICKER_A, he4.INST_A),)
    source = HistoricalDataSource()
    dataset = he4.build_real_dataset(
        source, _Path(tmp_path), figis=tuple(b[0] for b in instruments),
        rows=rows)
    config = VirtualRunConfig(
        dataset=dataset,
        bindings=tuple(instruments),
        definition_mapping=he4.make_definition_mapping(),
        profile_mapping=he4.make_profile_mapping(),
        execution_run_id=execution_run_id,
        data_source_id="he4_impl_fixture_dataset_v1",
        execution_policy_version=he4.EXECUTION_POLICY_VERSION,
        risk_constraints=he4.RISK_CONSTRAINTS,
        risk_profile_id=he4.RISK_PROFILE_ID,
        risk_policy_version=he4.RISK_POLICY_VERSION,
        decision_condition_bindings=he4.DECISION_CONDITION_BINDINGS,
        decision_scoring_threshold_param="score_threshold",
        position_policy=he4.build_position_policy(),
        price_source_label=he4.PRICE_SOURCE,
    )
    integration = VirtualIntegrationBuilder().build(config)
    recorder = _RecordingSink(integration)
    driver = HistoricalEventDriver(
        dataset=config.dataset, clock=SimulationClock(),
        runtime_sink=recorder,
        instrument_directory=integration.instrument_directory,
        execution_run_id=config.execution_run_id,
        stream_epoch=config.stream_epoch,
        source_label=config.source_label,
    )
    report = driver.run()
    assert report.status == "DELIVERED"

    reconciliations = []
    for layer, journal in integration.layer_journals.items():
        reconciliation = integration.ledger.reconcile(journal)
        reconciliations.append(dataclasses.asdict(reconciliation))
    audit_records = [
        jsonable_copy({name: getattr(record, name)
                       for name in AUDIT_RECORD_FIELDS})
        for record in integration.ledger.audit_records()]
    rids = sorted(integration.instances.keys())
    bundle = {
        "bundle_schema": BUNDLE_SCHEMA,
        "run": {
            "execution_run_id": execution_run_id,
            "stream_epoch": 1,
            "runtime_instance_ids": rids,
            "config_identity": {
                "virtual_run_config": _canonical_config(config),
                "dataset_manifest":
                    dataclasses.asdict(dataset.manifest),
            },
            "git_head": None,
        },
        "delivery_report": dataclasses.asdict(report),
        "execution_traces": {
            rid: [jsonable_copy(record)
                  for record in integration.instances[rid]
                  .execution_trace()]
            for rid in rids
        },
        "instance_state_payloads": {
            rid: jsonable_copy(
                integration.instances[rid].state_payload())
            for rid in rids
        },
        "audit_ledger": {
            "reconciliations": reconciliations,
            "layer_journals": {
                layer: [jsonable_copy(record)
                        for record in journal.all_records()]
                for layer, journal in
                integration.layer_journals.items()},
            "audit_records": audit_records,
            "audit_summary": dict(integration.ledger.audit_summary()),
            "last_audit_sha256":
                integration.ledger.last_audit_sha256(),
        },
        "composition_event_records": recorder.records,
        "vpm": {
            "state_snapshot": jsonable_copy(
                integration.vpm.state_snapshot()),
        },
    }
    return bundle, integration, report


# =========================================================================
# 2. Real F1 contour run (carriers -> certification/parity/progression)
# =========================================================================

def run_contour(tmp_path, *, execution_run_id=f1.DEFAULT_RUN_ID,
                bar_count=6, instruments=None):
    """F1 contour run following the accepted two-instrument precedent
    (test_stage_f1_delivery_correlation.py:109-154): real carriers, real
    certification/parity/progression evidence + live correlation
    verdicts."""
    from historical_engine.carrier_integration import (
        BarProgressionCarrierRuntime, CertifiedProgressionSink,
        correlate_delivery_report)
    from historical_engine.clock import SimulationClock
    from historical_engine.event_driver import HistoricalEventDriver, \
        InstrumentDirectory

    if instruments is None:
        instruments = ((f1.FIGI, f1.TICKER, f1.INSTRUMENT_ID),)

    from pathlib import Path as _Path
    dataset = f1.build_f1_dataset(
        _Path(tmp_path), instruments=((figi, ticker)
                                      for figi, ticker, _rid in instruments))
    instances = []
    loop_instances = []
    carriers_by_rid = {}
    for index, (figi, ticker, instrument_id) in enumerate(instruments):
        instance = f1.assemble_f1_instance(
            execution_run_id=execution_run_id,
            instrument_id=instrument_id,
            runtime_prefix=f"rti_{index}")
        instances.append(instance)
        loop_instances.append(instance)
    loop = f1.make_f1_loop(*loop_instances)
    events_by_instrument = {}
    carriers = {}
    for index, (figi, ticker, instrument_id) in enumerate(instruments):
        _src, events = f1.make_bar_source(
            instrument_id=instrument_id, bar_count=bar_count)
        events_by_instrument[instrument_id] = events
        bound_instance = instances[index]
        carrier = BarProgressionCarrierRuntime(
            block_instance_id=f"bar_progression_{index}",
            instance=bound_instance, stream_epoch=1,
            opened_event_anchor=f1.anchor_of_first_event(events))
        carriers[bound_instance.runtime_instance_id] = carrier
    sink = CertifiedProgressionSink(event_loop=loop, carriers=carriers)
    directory = InstrumentDirectory()
    for figi, ticker, instrument_id in instruments:
        directory.bind(figi=figi, ticker=ticker,
                       instrument_id=instrument_id)
    driver = HistoricalEventDriver(
        dataset=dataset, clock=SimulationClock(), runtime_sink=sink,
        instrument_directory=directory,
        execution_run_id=execution_run_id, stream_epoch=1)
    report = driver.run()
    assert report.status == "DELIVERED"

    rids = sorted(carriers.keys())
    traces = {}
    states = {}
    for instance in instances:
        rid = instance.runtime_instance_id
        traces[rid] = [jsonable_copy(record)
                       for record in instance.execution_trace()]
        states[rid] = jsonable_copy(instance.state_payload())
    certification_logs = {}
    parity_logs = {}
    progression_views = {}
    carrier_states = {}
    verdicts = {}
    for rid in rids:
        carrier = carriers[rid]
        certification_logs[rid] = [
            dict(certificate.as_jsonable())
            for certificate in carrier.certification_log]
        parity_logs[rid] = [dict(observation.as_dict())
                            for observation in carrier.parity_log]
        progression_views[rid] = dict(
            carrier.progression_view().as_jsonable())
        carrier_states[rid] = jsonable_copy(carrier.state_payload())
        verdict = correlate_delivery_report(
            certificates=carrier.certification_log, carrier=carrier,
            report=report)
        verdicts[rid] = dict(verdict)

    config_identity = copy.deepcopy(SYNTH_CONFIG)
    config_identity["dataset_manifest"] = {
        "dataset_sha256": dataset.manifest.dataset_sha256}
    bundle = {
        "bundle_schema": BUNDLE_SCHEMA,
        "run": {
            "execution_run_id": execution_run_id,
            "stream_epoch": 1,
            "runtime_instance_ids": rids,
            "config_identity": config_identity,
            "git_head": None,
        },
        "delivery_report": dataclasses.asdict(report),
        "execution_traces": traces,
        "instance_state_payloads": states,
        "certification_logs": certification_logs,
        "parity_logs": parity_logs,
        "carrier_state_payloads": carrier_states,
        "progression_views": progression_views,
        "correlation_verdicts": verdicts,
    }
    return bundle


# =========================================================================
# 3. Corruption helpers (deterministic deep-copy surgery)
# =========================================================================

def corrupt(bundle, mutations=None, **mutations_kwargs):
    """Deep-copy the bundle and apply path mutations:
    corrupt(bundle, {("delivery_report", "events", 0, "open"): 999.0}).
    Paths are tuples (or dotted strings); the LAST path component may
    be a field name."""
    corrupted = copy.deepcopy(bundle)
    corrupted = _tuples_to_lists(corrupted)
    merged = dict(mutations or {})
    merged.update(mutations_kwargs)
    for path, value in merged.items():
        if isinstance(path, str):
            path = tuple(part for part in path.split(".") if part != "")
        node = corrupted
        for part in path[:-1]:
            node = node[int(part)] if isinstance(node, list) \
                else node[part]
        last = path[-1]
        if isinstance(node, list):
            node[int(last)] = value
        else:
            node[last] = value
    return corrupted


def _tuples_to_lists(obj):
    """Recursively convert tuples to lists (bundle is jsonable; allows
    in-place corruption of tuple-backed fields)."""
    if isinstance(obj, dict):
        return {key: _tuples_to_lists(value)
                for key, value in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_tuples_to_lists(item) for item in obj]
    return obj


def drop_bundle_key(bundle, key):
    corrupted = copy.deepcopy(bundle)
    corrupted.pop(key, None)
    return corrupted


# =========================================================================
# 4. Synthetic segmented evidence (valid split of a contour bundle)
# =========================================================================

def build_segmented_evidence(bundle, split_at=2):
    """Split ONE contour run's ленты into two legitimate segments
    (L-1/L-5 semantics: each segment restarts its ленты; concat is the
    logical run). Returns (segmented_bundle, boundary_markers)."""
    segments = []
    rids = bundle["run"]["runtime_instance_ids"]
    for segment_index in range(2):
        segment = {
            "segment_index": segment_index,
            "certification_logs": {},
            "parity_logs": {},
            "execution_run_id": bundle["run"]["execution_run_id"],
            "config_digest": None,
            "restore_marker": None,
        }
        for rid in rids:
            certs = bundle["certification_logs"][rid]
            parity = bundle["parity_logs"][rid]
            k = min(split_at, len(certs))
            segment["certification_logs"][rid] = (
                certs[:k] if segment_index == 0 else certs[k:])
            segment["parity_logs"][rid] = (
                parity[:k] if segment_index == 0 else parity[k:])
        segments.append(segment)
    # boundary marker: tail of segment 0
    tail_certs = {}
    for rid in rids:
        certs = bundle["certification_logs"][rid]
        k = min(split_at, len(certs))
        if k:
            tail_certs[rid] = {"event_id": certs[k - 1]["event_id"],
                               "sequence_number":
                                   certs[k - 1]["sequence_number"]}
    segments[1]["restore_marker"] = {
        "last_certificate": tail_certs.get(
            rids[0], {"event_id": None, "sequence_number": None}),
    }
    segmented = copy.deepcopy(bundle)
    segmented["segments"] = segments
    return segmented


# =========================================================================
# 5. Pure synthetic large bundles (complexity tests, D-F3-9)
# =========================================================================

def build_large_synthetic_bundle(n, *, seed_label="synthetic"):
    """Synthetic DELIVERED run with n BAR_CLOSED events across one
    instance. Deterministic; no engine run needed."""
    run_id = f"run_large_{seed_label}"
    events = []
    traces = []
    certificates = []
    parity_records = []
    states = []
    instrument_id = "inst_large"
    for index in range(1, n + 1):
        minute = index % 60
        hour = (index // 60) % 24
        day = 5 + index // (60 * 24)
        event_time = f"2026-01-{day:02d}T{hour:02d}:{minute:02d}Z"
        ohlcv = {"open": 100.0 + index, "high": 102.0 + index,
                 "low": 99.0 + index, "close": 101.0 + index,
                 "volume": 1000.0 + index}
        event_id = f"ev_{run_id}_{index:07d}"
        events.append({
            "index": index - 1, "event_id": event_id,
            "event_type": "BAR_CLOSED", "figi": "BBG000000101",
            "ticker": "F1A", "instrument_id": instrument_id,
            "event_time": event_time, "sequence_number": index,
            "stream_epoch": 1, **ohlcv,
        })
        traces.append({
            "kind": "event", "event_id": event_id,
            "event_type": "BAR_CLOSED", "sequence_number": index,
            "event_time": event_time, "source": "he2",
            "stream_epoch": 1, "state_version_after": index,
            "block_outputs": {},
        })
        provenance = {
            "event_id": event_id, "sequence_number": index,
            "runtime_instance_id": "rti_large",
            "execution_run_id": run_id,
            "instrument_id": instrument_id, "stream_epoch": 1,
        }
        payload = {"schema_version": "accepted_bar_parity_v1"}
        payload.update(provenance)
        payload.update(ohlcv)
        parity_records.append({
            **payload,
            "integrity_sha256": canonical_sha256(payload),
        })
        certificates.append({
            "event_id": event_id, "event_type": "BAR_CLOSED",
            "sequence_number": index,
            "runtime_instance_id": "rti_large",
            "execution_run_id": run_id,
            "instrument_id": instrument_id, "stream_epoch": 1,
            "acceptance_status": "accepted",
        })
        states.append({
            "kind": "state", "state_version": index,
            "events_processed": index,
        })
    bundle = {
        "bundle_schema": BUNDLE_SCHEMA,
        "run": {
            "execution_run_id": run_id, "stream_epoch": 1,
            "runtime_instance_ids": ["rti_large"],
            "config_identity": copy.deepcopy(SYNTH_CONFIG),
        },
        "delivery_report": {
            "status": "DELIVERED", "execution_run_id": run_id,
            "stream_epoch": 1, "prepared_event_count": n,
            "delivered_count": n, "events": events,
            "stop_error": None, "rejected_event_id": None,
            "rejected_reason_codes": [],
            "ordering_rule": "(parse_event_time(event_time), figi)",
            "dataset_sha256": "b" * 64, "bindings": [],
            "source_label": "synthetic", "first_event_time": None,
            "last_event_time": None, "clock_final_time": None,
        },
        "execution_traces": {"rti_large": traces},
        "instance_state_payloads": {"rti_large": {
            "events_processed": n,
            "last_event": {"event_id": events[-1]["event_id"]}
            if events else None,
            "last_bar": {field: events[-1][field]
                         for field in ("open", "high", "low", "close",
                                       "volume")} if events else None,
        }},
        "certification_logs": {"rti_large": certificates},
        "parity_logs": {"rti_large": parity_records},
        "correlation_verdicts": {
            "rti_large": {
                "status": "CORRELATED",
                "certificate_count": n,
                "payload_parity": "VERIFIED",
                "progression_count": n,
            },
        },
        "progression_views": {"rti_large": {
            "runtime_instance_id": "rti_large",
            "execution_run_id": run_id,
            "instrument_id": instrument_id, "stream_epoch": 1,
            "progression_count": n,
            "last_bar_event_id": events[-1]["event_id"]
            if events else None,
            "last_bar_sequence_number": n if events else None,
        }},
        "carrier_state_payloads": {"rti_large": {
            "last_event": {"event_id": events[-1]["event_id"]}
            if events else None,
            "last_bar": {field: events[-1][field]
                         for field in ("open", "high", "low", "close",
                                       "volume")} if events else None,
        }},
    }
    bundle["run"]["config_identity"]["dataset_manifest"] = \
        {"dataset_sha256": "b" * 64}
    return bundle


# =========================================================================
# 6. Full internally-consistent synthetic bundle (T-19'' PASS structure)
# =========================================================================

def _flat_envelope(run_id, rid, instrument_id, stream_epoch,
                   state_version):
    """Internally-consistent FLAT TC-1 envelope (self-hash + context_id
    by the documented compositions)."""
    from f3a.compare import position_context_self_hash
    envelope = {
        "position_context_version": "position_context_v1",
        "runtime_instance_id": rid,
        "execution_run_id": run_id,
        "instrument_id": instrument_id,
        "stream_epoch": stream_epoch,
        "state_version": state_version,
        "has_position": False,
        "position_section": None,
    }
    digest = position_context_self_hash(envelope)
    envelope["position_state_sha256"] = digest
    envelope["context_id"] = "posctx-v1-" + digest[:16]
    return envelope


def build_full_synthetic_bundle(*, execution_run_id="run_full_synth",
                                n=5):
    """Synthetic but internally consistent evidence of one logical run:
    contour ленты + audit ledger + SF-1 channel + TC-2 envelope +
    progression/witness. All integrity digests computed by the exact
    mirrored compositions. Used to prove the structural reachability
    of final PASS (T-19'')."""
    from f3a.compare import (audit_record_sha256, expected_layer_digest,
                             journal_record_sha256,
                             historical_context_self_hash)
    base = build_large_synthetic_bundle(n, seed_label="full")
    run_id = base["run"]["execution_run_id"]
    events = base["delivery_report"]["events"]
    instrument_id = events[0]["instrument_id"]

    # --- SF-1 channel: bootstrap MISSING for event 1, FLAT envelopes after
    records = []
    for position, event in enumerate(events):
        if position == 0:
            channel = {
                "runtime_instance_id": "rti_large",
                "execution_run_id": run_id,
                "instrument_id": instrument_id,
                "anchor_stream_epoch": 1,
                "anchor_state_version": 1,
                "anchor_state_sha256": None,
                "event_id": event["event_id"],
                "event_sequence_number": event["sequence_number"],
                "event_stream_epoch": 1,
                "provider_status": "MISSING",
                "context_id": None,
                "position_state_sha256": None,
                "reason": "POSITION_VIEW_UNAVAILABLE",
                "bootstrap_window": True,
                "context": None,
            }
        else:
            envelope = _flat_envelope(run_id, "rti_large", instrument_id,
                                      1, position)
            channel = {
                "runtime_instance_id": "rti_large",
                "execution_run_id": run_id,
                "instrument_id": instrument_id,
                "anchor_stream_epoch": 1,
                "anchor_state_version": position,
                "anchor_state_sha256": None,
                "event_id": event["event_id"],
                "event_sequence_number": event["sequence_number"],
                "event_stream_epoch": 1,
                "provider_status": "FLAT",
                "context_id": envelope["context_id"],
                "position_state_sha256":
                    envelope["position_state_sha256"],
                "reason": None,
                "bootstrap_window": False,
                "context": envelope,
            }
        records.append({
            "event_id": event["event_id"],
            "event_type": event["event_type"],
            "sequence_number": event["sequence_number"],
            "stream_epoch": event["stream_epoch"],
            "runtime_instance_id": "rti_large",
            "position_context": channel,
        })
    base["composition_event_records"] = records

    # --- TC-2 HistoricalContext envelope (bars = events 2..n)
    bars = []
    for event in events[1:]:
        bars.append({
            "open": event["open"], "high": event["high"],
            "low": event["low"], "close": event["close"],
            "volume": event["volume"],
            "sequence_number": event["sequence_number"],
            "event_time": event["event_time"],
        })
    envelope = {
        "historical_context_version": "historical_context_v1",
        "runtime_instance_id": "rti_large",
        "execution_run_id": run_id,
        "instrument_id": instrument_id,
        "stream_epoch": 1,
        "bound_event": {"event_id": events[-1]["event_id"],
                        "sequence_number": events[-1]["sequence_number"]},
        "bars": bars,
        "oldest_sequence": events[1]["sequence_number"],
        "newest_sequence": events[-1]["sequence_number"],
        "status": "COMPLETE",
    }
    envelope["historical_context_sha256"] = \
        historical_context_self_hash(envelope)
    base["historical_contexts"] = [{
        "envelope": envelope,
        "provenance": {"min_bars_required": None},
    }]

    # --- audit ledger evidence (self-consistent synthetic chain) ---------
    layer_records = {}
    decision_records = []
    position_records = []
    for event in events:
        decision_records.append({
            "record_index": len(decision_records),
            "kind": "reader_decision",
            "record_sha256": None,
            "event_id": event["event_id"],
            "sequence_number": event["sequence_number"],
            "event_time": event["event_time"],
            "stream_epoch": 1,
            "payload": {"decision": "NO_SIGNAL",
                        "event_id": event["event_id"]},
            "processing_timestamp": None,
        })
        position_records.append({
            "record_index": len(position_records),
            "kind": "transition",
            "source": "SIGNAL",
            "runtime_instance_id": "rti_large",
            "event_time": event["event_time"],
            "payload": {"transition_kind": "OPEN", "position_id": None},
        })
    for record in decision_records:
        payload = {key: value for key, value in record.items()
                   if key not in ("record_index", "record_sha256",
                                  "processing_timestamp")}
        record["record_sha256"] = canonical_sha256(payload)
    for record in position_records:
        record["record_sha256"] = journal_record_sha256(record)
        record["processing_timestamp"] = None
    layer_records["DECISION_STREAM"] = decision_records
    layer_records["POSITION"] = position_records

    reconciliations = []
    for layer, records_list in sorted(layer_records.items()):
        digest = expected_layer_digest(layer, records_list)
        reconciliations.append({
            "layer": layer,
            "source_id": layer,
            "runtime_instance_id": None,
            "status": "RECONCILED",
            "expected_digest": digest,
            "actual_digest": digest,
            "observed_count": len(records_list),
            "source_count": len(records_list),
            "checked_at_audit_index": len(records_list) - 1,
        })

    audit_records = []
    prev_hash = None
    for index, event in enumerate(events):
        record = {
            "audit_index": index,
            "layer": "DECISION_STREAM",
            "record_kind": "reader_decision",
            "record_sha256": decision_records[index]["record_sha256"],
            "decision_sha256": None,
            "runtime_instance_id": "rti_large",
            "event_id": event["event_id"],
            "stream_epoch": 1,
            "payload": decision_records[index]["payload"],
            "run_identity": {"execution_run_id": run_id},
            "event_time": event["event_time"],
            "processing_timestamp": None,
            "prev_audit_sha256": prev_hash,
        }
        record["audit_sha256"] = audit_record_sha256(record)
        audit_records.append(record)
        prev_hash = record["audit_sha256"]

    base["audit_ledger"] = {
        "reconciliations": reconciliations,
        "layer_journals": layer_records,
        "audit_records": audit_records,
        "audit_summary": {
            "audit_count": len(audit_records),
            "by_layer": {"DECISION_STREAM": len(audit_records)},
            "by_record_kind": {"DECISION_STREAM":
                               {"reader_decision": len(audit_records)}},
            "by_runtime_instance_id": {"rti_large": len(audit_records)},
            "count_without_instance": 0,
        },
        "last_audit_sha256": prev_hash,
    }
    return base
