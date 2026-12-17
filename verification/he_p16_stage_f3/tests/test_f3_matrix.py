# F3-T01…T23 matrix scenarios (closure §7). Each test names its matrix
# ID in the docstring. Real evidence via f3a_fixtures; corruption via
# deterministic deep-copy surgery.

from __future__ import annotations

import copy

import pytest

import f3a_fixtures as fx
from f3a import build_parity_report
from f3a import codes
from f3a.classify import (STATUS_BLOCKED, STATUS_ERROR, STATUS_MISMATCH,
                          STATUS_NOT_APPLICABLE, STATUS_NOT_COLLECTED,
                          STATUS_UNAVAILABLE, STATUS_VERIFIED,
                          FINAL_FAIL, FINAL_INCOMPLETE, FINAL_PASS)

pytestmark = pytest.mark.he_p16_stage_f3


# --- T-19' / T-19'' -------------------------------------------------------

def test_f3_t01_t19_prime_production_build_incomplete(tmp_path):
    """F3-T01 (T-19', production build without contour): identity/order/
    acceptance/audit VERIFIED; payload/progression/position_context/
    historical_context NOT_COLLECTED; determinism NOT_COLLECTED;
    restore NOT_APPLICABLE; final INCOMPLETE."""
    bundle, _integration, _report = fx.run_production(tmp_path)
    result = build_parity_report(bundle)
    sections = result.report["sections"]
    assert sections["event_identity"]["status"] == STATUS_VERIFIED
    assert sections["event_order"]["status"] == STATUS_VERIFIED
    assert sections["event_acceptance"]["status"] == STATUS_VERIFIED
    assert sections["audit_provenance"]["status"] == STATUS_VERIFIED
    for name in ("payload_ohlcv", "progression", "position_context",
                 "historical_context", "determinism"):
        assert sections[name]["status"] == STATUS_NOT_COLLECTED, name
        assert codes.SECTION_NOT_COLLECTED in sections[name]["reason_codes"]
    assert sections["restore_restart"]["status"] == STATUS_NOT_APPLICABLE
    assert result.report["final_status"] == FINAL_INCOMPLETE
    assert result.report["inputs_mutation_check"] == "PASS"


def test_f3_t02_t19_double_test_build_full_pass():
    """F3-T02 (T-19'', full evidence set): every section VERIFIED except
    provably NOT_APPLICABLE restore; final PASS. Internally-consistent
    synthetic evidence (Q-3: no real assembly provides contour+audit
    simultaneously; see SPEC §11)."""
    bundle = fx.build_full_synthetic_bundle()
    peer = copy.deepcopy(bundle)
    peer["run"]["execution_run_id"] = "run_full_peer"
    result = build_parity_report(bundle, peer_bundle=peer)
    sections = result.report["sections"]
    for name, section in sections.items():
        assert section["status"] in (STATUS_VERIFIED, STATUS_NOT_APPLICABLE), \
            (name, section["status"])
    assert result.report["final_status"] == FINAL_PASS


# --- T03/T04: exact parity / payload mismatch ------------------------------

def test_f3_t03_exact_parity_contour(tmp_path):
    """F3-T03: exact parity on a real F1 contour run — payload and
    progression VERIFIED, live correlation verdicts corroborated."""
    bundle = fx.run_contour(tmp_path)
    result = build_parity_report(bundle)
    sections = result.report["sections"]
    assert sections["event_identity"]["status"] == STATUS_VERIFIED
    assert sections["payload_ohlcv"]["status"] == STATUS_VERIFIED
    assert sections["progression"]["status"] == STATUS_VERIFIED
    assert sections["payload_ohlcv"]["compared_count"] > 0
    defects = [f for f in result.report["findings"]
               if f["severity"] == codes.SEVERITY_DEFECT]
    assert defects == []


def test_f3_t04_payload_ohlcv_mismatch(tmp_path):
    """F3-T04: OHLCV field divergence in the report → payload MISMATCH
    PAYLOAD_FIELD_MISMATCH, final FAIL."""
    bundle = fx.run_contour(tmp_path)
    key = ("delivery_report", "events", 0, "open")
    corrupted = fx.corrupt(bundle, {key: 999.0})
    result = build_parity_report(corrupted)
    payload = result.report["sections"]["payload_ohlcv"]
    assert payload["status"] == STATUS_MISMATCH
    assert codes.PAYLOAD_FIELD_MISMATCH in payload["reason_codes"]
    assert result.report["final_status"] == FINAL_FAIL


# --- T05/T06/T16: missing / precondition-failed sources ---------------------

def test_f3_t05_missing_contour_source(tmp_path):
    """F3-T05: certification/parity/progression sources absent →
    NOT_COLLECTED + INCOMPLETE (honest Q-3 semantics)."""
    bundle = fx.run_contour(tmp_path)
    for key in ("certification_logs", "parity_logs", "progression_views"):
        bundle = fx.drop_bundle_key(bundle, key)
    result = build_parity_report(bundle)
    sections = result.report["sections"]
    for name in ("payload_ohlcv", "progression"):
        assert sections[name]["status"] == STATUS_NOT_COLLECTED
    assert result.report["final_status"] == FINAL_INCOMPLETE


def test_f3_t06_ledger_not_reconciled(tmp_path):
    """F3-T06: journal present but reconciliation not RECONCILED →
    audit UNAVAILABLE + SOURCE_LEDGER_NOT_RECONCILED."""
    bundle, _integration, _report = fx.run_production(tmp_path)
    bundle["audit_ledger"]["reconciliations"][0]["status"] = \
        "MISMATCH_DIGEST"
    result = build_parity_report(bundle)
    audit = result.report["sections"]["audit_provenance"]
    assert audit["status"] == STATUS_UNAVAILABLE
    assert codes.SOURCE_LEDGER_NOT_RECONCILED in audit["reason_codes"]
    assert result.report["final_status"] == FINAL_INCOMPLETE


def test_f3_t16_unsupported_source_section_not_collected(tmp_path):
    """F3-T16: unsupported/absent source → SECTION_NOT_COLLECTED with
    an explicit reason (no synthetic substitution)."""
    bundle, _integration, _report = fx.run_production(tmp_path)
    bundle = fx.drop_bundle_key(bundle, "collector_result")
    result = build_parity_report(bundle)
    sections = result.report["sections"]
    assert codes.SECTION_NOT_COLLECTED in \
        sections["payload_ohlcv"]["reason_codes"]
    details = sections["payload_ohlcv"]["details"]
    assert "reason" in details


# --- T07…T10: identity/order refusals ----------------------------------------

def test_f3_t07_duplicate_provenance(tmp_path):
    """F3-T07: duplicate certificate in the лента → IDENTITY_DUPLICATE
    via the O(N) index."""
    bundle = fx.run_contour(tmp_path)
    rid = bundle["run"]["runtime_instance_ids"][0]
    duplicated = fx.corrupt(bundle)
    duplicated["certification_logs"][rid] = (
        bundle["certification_logs"][rid]
        + [bundle["certification_logs"][rid][-1]])
    result = build_parity_report(duplicated)
    findings = [f for f in result.report["findings"]
                if f["reason_code"] == codes.IDENTITY_DUPLICATE]
    assert findings, "duplicate must be detected"


def test_f3_t08_reordered_events(tmp_path):
    """F3-T08: reordered report events → ORDER_INVERSION; final FAIL."""
    bundle = fx.run_contour(tmp_path)
    corrupted = fx.corrupt(bundle)
    events = corrupted["delivery_report"]["events"]
    events[1], events[2] = events[2], events[1]
    result = build_parity_report(corrupted)
    order = result.report["sections"]["event_order"]
    assert order["status"] == STATUS_MISMATCH
    assert codes.ORDER_INVERSION in order["reason_codes"]
    assert result.report["final_status"] == FINAL_FAIL


def test_f3_t09_wrong_execution_run_id(tmp_path):
    """F3-T09: foreign genuine лента (wrong execution_run_id) →
    RUN_BINDING_MISMATCH; config identity intact."""
    bundle = fx.run_contour(tmp_path)
    rid = bundle["run"]["runtime_instance_ids"][0]
    corrupted = fx.corrupt(bundle)
    for certificate in corrupted["certification_logs"][rid]:
        certificate["execution_run_id"] = "run_foreign_genuine"
    result = build_parity_report(corrupted)
    reason_codes = set()
    for finding in result.report["findings"]:
        reason_codes.add(finding["reason_code"])
    assert codes.RUN_BINDING_MISMATCH in reason_codes
    assert result.report["config_identity_status"] == "CANONICAL"


def test_f3_t10_wrong_stream_epoch(tmp_path):
    """F3-T10: wrong stream_epoch on a report event → positional
    IDENTITY_MISMATCH against the trace record."""
    bundle = fx.run_contour(tmp_path)
    corrupted = fx.corrupt(bundle, {("delivery_report", "events", 0,
                                     "stream_epoch"): 7})
    result = build_parity_report(corrupted)
    identity = result.report["sections"]["event_identity"]
    assert identity["status"] == STATUS_MISMATCH
    assert codes.IDENTITY_MISMATCH in identity["reason_codes"]


# --- T11…T15: segments / determinism ------------------------------------------

def _segmented(tmp_path):
    bundle = fx.run_contour(tmp_path)
    segmented = fx.build_segmented_evidence(bundle, split_at=2)
    return bundle, segmented


def test_f3_t11_config_mismatch_segments(tmp_path):
    """F3-T11: config divergence between segments → CONFIG_MISMATCH;
    comparison BLOCKED."""
    _bundle, segmented = _segmented(tmp_path)
    segmented["segments"][1]["config_digest"] = "f" * 64
    result = build_parity_report(segmented)
    restore = result.report["sections"]["restore_restart"]
    assert codes.CONFIG_MISMATCH in restore["reason_codes"]
    assert codes.CONFIG_MISMATCH in {f["reason_code"]
                                     for f in result.report["findings"]}


def test_f3_t12_segmented_vs_continuous_mismatch(tmp_path):
    """F3-T12: concat(segments) != continuous reference →
    SEGMENT_CONCAT_MISMATCH."""
    bundle, segmented = _segmented(tmp_path)
    reference = copy.deepcopy(bundle)
    # corrupt the reference tail certificate identity
    rid = reference["run"]["runtime_instance_ids"][0]
    reference["certification_logs"][rid][-1]["sequence_number"] = 10 ** 6
    result = build_parity_report(segmented,
                                 continuous_reference=reference)
    restore = result.report["sections"]["restore_restart"]
    assert restore["status"] == STATUS_MISMATCH
    assert codes.SEGMENT_CONCAT_MISMATCH in restore["reason_codes"]


def test_f3_t13_multi_instrument_mismatch(tmp_path):
    """F3-T13: payload substitution of instrument B → slice B MISMATCH,
    slice A VERIFIED, section MISMATCH, final FAIL (D-F3-10)."""
    bundle = fx.run_contour(tmp_path, instruments=(
        (fx.f1.FIGI, fx.f1.TICKER, fx.f1.INSTRUMENT_ID),
        (fx.FIGI_B, fx.TICKER_B, fx.INSTRUMENT_B)))
    corrupted = fx.corrupt(bundle)
    rid_b = None
    for rid, certificates in corrupted["certification_logs"].items():
        if certificates and certificates[0]["instrument_id"] == \
                fx.INSTRUMENT_B:
            rid_b = rid
    assert rid_b is not None
    for observation in corrupted["parity_logs"][rid_b]:
        observation["close"] = observation["close"] + 1.0
        # keep the self-consistency of the corrupted observation: the
        # integrity digest is recomputed over the corrupted values so
        # the divergence found is the REPORT-vs-parity payload field
        from f3a.compare import parity_integrity_payload, canonical_sha256
        provenance = {k: observation[k] for k in (
            "event_id", "sequence_number", "runtime_instance_id",
            "execution_run_id", "instrument_id", "stream_epoch")}
        ohlcv = {k: observation[k] for k in (
            "open", "high", "low", "close", "volume")}
        observation["integrity_sha256"] = canonical_sha256(
            parity_integrity_payload(provenance, ohlcv))
    result = build_parity_report(corrupted)
    payload = result.report["sections"]["payload_ohlcv"]
    assert payload["status"] == STATUS_MISMATCH
    slices = payload["per_instrument"]
    assert slices[fx.INSTRUMENT_B]["status"] == STATUS_MISMATCH
    assert slices[fx.f1.INSTRUMENT_ID]["status"] == STATUS_VERIFIED
    assert result.report["final_status"] == FINAL_FAIL


def test_f3_t14_restore_cursor_mismatch(tmp_path):
    """F3-T14: restore marker contradicts the previous segment tail →
    CONTOUR_RESTORE_CURSOR_MISMATCH."""
    _bundle, segmented = _segmented(tmp_path)
    segmented["segments"][1]["restore_marker"] = {
        "last_certificate": {"event_id": "ev_foreign",
                             "sequence_number": 999},
    }
    result = build_parity_report(segmented)
    restore = result.report["sections"]["restore_restart"]
    assert restore["status"] == STATUS_MISMATCH
    assert codes.CONTOUR_RESTORE_CURSOR_MISMATCH in \
        restore["reason_codes"]


def test_f3_t15_determinism_replay_mismatch(tmp_path):
    """F3-T15: two runs of the same semantic config diverge →
    DETERMINISM_RUNS_DIVERGE (after run-ID normalization)."""
    bundle_a, _int_a, _rep_a = fx.run_production(
        tmp_path, execution_run_id="run_det_a")
    # second run in its own tmp dir to keep the dataset identical
    import tempfile
    with tempfile.TemporaryDirectory() as tmp2:
        bundle_b, _int_b, _rep_b = fx.run_production(
            tmp2, execution_run_id="run_det_b")
    corrupted = fx.corrupt(bundle_b)
    rid_b = corrupted["run"]["runtime_instance_ids"][0]
    corrupted["delivery_report"]["events"][2]["close"] = \
        corrupted["delivery_report"]["events"][2]["close"] + 5.0
    result = build_parity_report(bundle_a, peer_bundle=corrupted)
    determinism = result.report["sections"]["determinism"]
    assert determinism["status"] == STATUS_MISMATCH
    assert codes.DETERMINISM_RUNS_DIVERGE in determinism["reason_codes"]
    assert result.report["final_status"] == FINAL_FAIL


# --- T16…T18: modes ------------------------------------------------------------

def test_f3_t17_malformed_evidence(tmp_path):
    """F3-T17: garbage instead of a лента → ERROR + SOURCE_READ_FAILED
    in every section; never PARTIAL/VERIFIED; report still produced."""
    bundle = fx.run_contour(tmp_path)
    corrupted = fx.corrupt(bundle)
    rid = corrupted["run"]["runtime_instance_ids"][0]
    corrupted["parity_logs"][rid] = ["garbage"]
    result = build_parity_report(corrupted)
    for name, section in result.report["sections"].items():
        assert section["status"] == STATUS_ERROR, name
        assert codes.SOURCE_READ_FAILED in section["reason_codes"]
    assert result.report["final_status"] == FINAL_FAIL


def test_f3_t18_empty_input_refused():
    """F3-T18: consistent empty volume → EMPTY_PARITY_SET_REFUSED;
    zero comparisons are NEVER VERIFIED; final INCOMPLETE."""
    bundle = fx.build_large_synthetic_bundle(0)
    result = build_parity_report(bundle)
    # the parity volume is empty: identity/order refuse certification
    identity = result.report["sections"]["event_identity"]
    assert identity["status"] == STATUS_BLOCKED
    assert codes.EMPTY_PARITY_SET_REFUSED in identity["reason_codes"]
    order = result.report["sections"]["event_order"]
    assert order["status"] == STATUS_BLOCKED
    assert codes.EMPTY_PARITY_SET_REFUSED in order["reason_codes"]
    for name, section in result.report["sections"].items():
        if name in ("event_identity", "event_order", "payload_ohlcv",
                    "progression"):
            assert section["status"] != STATUS_VERIFIED, name
    assert result.report["final_status"] == FINAL_INCOMPLETE


# --- T21/T22: context applicability ---------------------------------------------

def test_f3_t21_bootstrap_missing_not_applicable(tmp_path):
    """F3-T21: bootstrap-MISSING channel record → per-event
    NOT_APPLICABLE proven by data; section VERIFIED (T-F2-BST linkage)."""
    bundle, _integration, _report = fx.run_production_with_channel(tmp_path)
    result = build_parity_report(bundle)
    position = result.report["sections"]["position_context"]
    assert position["status"] == STATUS_VERIFIED
    assert position["details"]["not_applicable_events"] >= 1


def test_f3_t22_reset_event_not_applicable_channel():
    """F3-T22: reset event → explicit NOT_APPLICABLE channel record
    RESET_EVENT_NO_PROVISIONING; section VERIFIED (T-F2-RST linkage)."""
    bundle = fx.build_full_synthetic_bundle(n=4)
    events = bundle["delivery_report"]["events"]
    reset_event = {
        "index": len(events), "event_id": "ev_reset_01",
        "event_type": "RESET", "figi": events[0]["figi"],
        "ticker": events[0]["ticker"],
        "instrument_id": events[0]["instrument_id"],
        "event_time": "2026-01-05T23:59Z",
        "sequence_number": events[-1]["sequence_number"] + 1,
        "stream_epoch": 1, "open": 0.0, "high": 0.0, "low": 0.0,
        "close": 0.0, "volume": 0.0,
    }
    bundle["delivery_report"]["events"] = tuple(events) + (reset_event,) \
        if isinstance(events, tuple) else events + [reset_event]
    bundle["delivery_report"]["prepared_event_count"] += 1
    bundle["delivery_report"]["delivered_count"] += 1
    rid = bundle["run"]["runtime_instance_ids"][0]
    bundle["instance_state_payloads"][rid]["events_processed"] += 1
    bundle["execution_traces"][rid].append({
        "kind": "reset", "trigger": "event",
        "event_id": "ev_reset_01",
        "sequence_number": reset_event["sequence_number"],
        "stream_epoch_after": 2, "state_version_after": 99,
    })
    bundle["composition_event_records"].append({
        "event_id": "ev_reset_01", "event_type": "RESET",
        "sequence_number": reset_event["sequence_number"],
        "stream_epoch": 1,
        "runtime_instance_id": "rti_large",
        "position_context": {"status": "NOT_APPLICABLE",
                             "reason_code":
                                 "RESET_EVENT_NO_PROVISIONING",
                             "reset_skipped": True},
    })
    result = build_parity_report(bundle)
    position = result.report["sections"]["position_context"]
    assert position["status"] == STATUS_VERIFIED, position
    identity = result.report["sections"]["event_identity"]
    assert identity["status"] == STATUS_VERIFIED, identity
