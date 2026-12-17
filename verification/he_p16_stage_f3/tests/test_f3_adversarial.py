# F3 adversarial scenarios: B-4..B-8 (Correction 04 residual risks),
# F3-MS segment semantics, F3-G01 accepted limitation.

from __future__ import annotations

import copy

import pytest

import f3a_fixtures as fx
from f3a import build_parity_report
from f3a import codes
from f3a.classify import (STATUS_BLOCKED, STATUS_MISMATCH,
                          STATUS_VERIFIED, FINAL_FAIL, FINAL_INCOMPLETE)

pytestmark = pytest.mark.he_p16_stage_f3


def test_f3_b4_parity_journal_mismatch_passthrough(tmp_path):
    """F3-B4: a live correlate_delivery_report refusal
    (CORRELATION_PARITY_JOURNAL_MISMATCH) passed through as evidence is
    honored — the section cannot be better than the refusal."""
    bundle = fx.run_contour(tmp_path)
    rid = bundle["run"]["runtime_instance_ids"][0]
    bundle["correlation_verdicts"][rid] = {
        "refusal_code": "CORRELATION_PARITY_JOURNAL_MISMATCH",
        "detail": {"kind": "tail_identity"},
    }
    result = build_parity_report(bundle)
    payload = result.report["sections"]["payload_ohlcv"]
    assert payload["status"] == STATUS_MISMATCH
    assert "CORRELATION_PARITY_JOURNAL_MISMATCH" in payload["reason_codes"]
    assert result.report["final_status"] == FINAL_FAIL


def test_f3_b5_runtime_witness_mismatch(tmp_path):
    """F3-B5: payload observed by runtime vs witness divergence →
    RUNTIME_WITNESS_MISMATCH (tail mirror)."""
    bundle = fx.run_contour(tmp_path)
    rid = bundle["run"]["runtime_instance_ids"][0]
    corrupted = fx.corrupt(bundle)
    corrupted["instance_state_payloads"][rid]["last_bar"]["close"] = \
        corrupted["instance_state_payloads"][rid]["last_bar"]["close"] + 3.0
    result = build_parity_report(corrupted)
    payload = result.report["sections"]["payload_ohlcv"]
    assert payload["status"] == STATUS_MISMATCH
    assert codes.RUNTIME_WITNESS_MISMATCH in payload["reason_codes"]


def test_f3_b6_foreign_genuine_run_binding(tmp_path):
    """F3-B6: a genuine лента of ANOTHER run (different
    execution_run_id) → RUN_BINDING_MISMATCH, never silent adoption."""
    bundle = fx.run_contour(tmp_path)
    rid = bundle["run"]["runtime_instance_ids"][0]
    corrupted = fx.corrupt(bundle)
    for observation in corrupted["parity_logs"][rid]:
        observation["execution_run_id"] = "run_foreign_genuine_02"
    result = build_parity_report(corrupted)
    reason_codes = {f["reason_code"]
                    for f in result.report["findings"]}
    assert codes.RUN_BINDING_MISMATCH in reason_codes
    assert result.report["final_status"] == FINAL_FAIL


def test_f3_b7_foreign_certificates(tmp_path):
    """F3-B7: certificates of a foreign contour (wrong runtime
    instance) → CERTIFICATE_CARRIER_MISMATCH."""
    bundle = fx.run_contour(tmp_path)
    rid = bundle["run"]["runtime_instance_ids"][0]
    corrupted = fx.corrupt(bundle)
    for certificate in corrupted["certification_logs"][rid]:
        certificate["runtime_instance_id"] = "rti_foreign_carrier"
    result = build_parity_report(corrupted)
    reason_codes = {f["reason_code"]
                    for f in result.report["findings"]}
    assert codes.CERTIFICATE_CARRIER_MISMATCH in reason_codes


def test_f3_b8_empty_parity_set_refused(tmp_path):
    """F3-B8: wired contour with zero certificates + report WITHOUT
    bars for the instrument → consistent empty volume → refusal (not
    VERIFIED); with bars → coverage defect."""
    bundle = fx.run_contour(tmp_path)
    rid = bundle["run"]["runtime_instance_ids"][0]
    # (a) consistent emptiness is impossible here (report HAS bars),
    # so the wired-but-empty лента is a coverage defect:
    corrupted = fx.corrupt(bundle)
    corrupted["certification_logs"][rid] = []
    corrupted["parity_logs"][rid] = []
    result = build_parity_report(corrupted)
    payload = result.report["sections"]["payload_ohlcv"]
    assert payload["status"] == STATUS_MISMATCH
    assert codes.PAYLOAD_COVERAGE_MISMATCH in payload["reason_codes"]
    assert result.report["final_status"] == FINAL_FAIL
    # (b) the B-8 rule is enforced structurally: a VERIFIED section
    # with zero comparisons is non-constructible (invariant), and the
    # end-to-end refusal for a consistent empty volume is covered by
    # F3-T18.
    from f3a.classify import SectionResult
    from f3a.classify import STATUS_VERIFIED
    with pytest.raises(ValueError):
        SectionResult("payload_ohlcv", STATUS_VERIFIED,
                      compared_count=0)


def test_f3_ms_segment_foreign(tmp_path):
    """F3-MS (foreign): concat contains an element absent from the run
    report → SEGMENT_FOREIGN."""
    bundle = fx.run_contour(tmp_path)
    segmented = fx.build_segmented_evidence(bundle, split_at=2)
    rid = segmented["run"]["runtime_instance_ids"][0]
    segmented["segments"][1]["certification_logs"][rid].append(
        copy.deepcopy(
            segmented["segments"][1]["certification_logs"][rid][-1]))
    segmented["segments"][1]["certification_logs"][rid][-1][
        "event_id"] = "ev_foreign_segment"
    result = build_parity_report(segmented)
    restore = result.report["sections"]["restore_restart"]
    assert restore["status"] == STATUS_MISMATCH
    assert codes.SEGMENT_FOREIGN in restore["reason_codes"]


def test_f3_ms_segment_reordered(tmp_path):
    """F3-MS (reordered): concat sequence order broken across segment
    boundary → SEGMENT_REORDERED."""
    bundle = fx.run_contour(tmp_path)
    segmented = fx.build_segmented_evidence(bundle, split_at=3)
    rid = segmented["run"]["runtime_instance_ids"][0]
    segment1 = segmented["segments"][1]["certification_logs"][rid]
    segment1[0], segment1[-1] = segment1[-1], segment1[0]
    result = build_parity_report(segmented)
    restore = result.report["sections"]["restore_restart"]
    assert restore["status"] == STATUS_MISMATCH
    assert codes.SEGMENT_REORDERED in restore["reason_codes"]


def test_f3_ms_segment_duplicated(tmp_path):
    """F3-MS (duplicated): the same element appears in both segments →
    SEGMENT_DUPLICATED."""
    bundle = fx.run_contour(tmp_path)
    segmented = fx.build_segmented_evidence(bundle, split_at=2)
    rid = segmented["run"]["runtime_instance_ids"][0]
    segmented["segments"][0]["certification_logs"][rid].append(
        copy.deepcopy(
            segmented["segments"][0]["certification_logs"][rid][-1]))
    result = build_parity_report(segmented)
    restore = result.report["sections"]["restore_restart"]
    assert restore["status"] == STATUS_MISMATCH
    assert codes.SEGMENT_DUPLICATED in restore["reason_codes"]


def test_f3_ms_segment_removed(tmp_path):
    """F3-MS (removed): a report bar missing from the concat →
    SEGMENT_REMOVED."""
    bundle = fx.run_contour(tmp_path)
    segmented = fx.build_segmented_evidence(bundle, split_at=2)
    rid = segmented["run"]["runtime_instance_ids"][0]
    segmented["segments"][1]["certification_logs"][rid] = (
        segmented["segments"][1]["certification_logs"][rid][1:])
    result = build_parity_report(segmented)
    restore = result.report["sections"]["restore_restart"]
    assert restore["status"] == STATUS_MISMATCH
    assert codes.SEGMENT_REMOVED in restore["reason_codes"]


def test_f3_ms_segment_indexes_reordered_and_removed():
    """F3-MS: segment index anomalies (reorder/remove/duplicate) are
    detected structurally, before any лента comparison."""
    from f3a.evidence import validate_bundle
    from f3a.sections.restore_restart import check_restore_restart
    from f3a.sections.base import CheckContext

    def make_bundle(indexes):
        events = [{"event_id": f"ev_{i}", "event_type": "BAR_CLOSED",
                   "sequence_number": i + 1, "stream_epoch": 1,
                   "instrument_id": "inst_x", "event_time":
                       f"2026-01-05T10:0{i}Z"}
                  for i in range(len(indexes) * 2)]
        segments = []
        for position, index in enumerate(indexes):
            segments.append({
                "segment_index": index,
                "execution_run_id": "run_ms",
                "config_digest": None,
                "certification_logs": {"rti_x": [
                    {"event_id": f"ev_{position * 2 + j}",
                     "event_type": "BAR_CLOSED",
                     "sequence_number": position * 2 + j + 1,
                     "runtime_instance_id": "rti_x",
                     "execution_run_id": "run_ms",
                     "instrument_id": "inst_x", "stream_epoch": 1,
                     "acceptance_status": "accepted"}
                    for j in range(2)]},
                "restore_marker": None,
            })
        return {
            "bundle_schema": "he_p16_f3_evidence_v1",
            "run": {"execution_run_id": "run_ms", "stream_epoch": 1,
                    "runtime_instance_ids": ["rti_x"],
                    "config_identity": {
                        "virtual_run_config": {},
                        "dataset_manifest": {
                            "dataset_sha256": "c" * 64}}},
            "delivery_report": {
                "status": "DELIVERED", "execution_run_id": "run_ms",
                "stream_epoch": 1, "prepared_event_count": len(events),
                "delivered_count": len(events), "events": events,
                "stop_error": None, "rejected_event_id": None,
                "rejected_reason_codes": [],
                "ordering_rule": "x", "dataset_sha256": "c" * 64,
                "bindings": [], "source_label": "s",
                "first_event_time": None, "last_event_time": None,
                "clock_final_time": None},
            "execution_traces": {"rti_x": [
                {"kind": "event", "event_id": event["event_id"],
                 "event_type": "BAR_CLOSED",
                 "sequence_number": event["sequence_number"],
                 "event_time": event["event_time"], "source": "he2",
                 "stream_epoch": 1, "state_version_after": index + 1,
                 "block_outputs": {}}
                for index, event in enumerate(events)]},
            "segments": segments,
        }

    view = validate_bundle(make_bundle([0, 1, 3]))
    ctx = CheckContext(config_digest="d" * 64,
                       config_identity_status="CANONICAL")
    result, findings = check_restore_restart(view, ctx)
    assert result.status == STATUS_MISMATCH
    assert codes.SEGMENT_REMOVED in result.reason_codes

    view = validate_bundle(make_bundle([0, 0, 1]))
    result, findings = check_restore_restart(view, ctx)
    assert codes.SEGMENT_DUPLICATED in result.reason_codes

    view = validate_bundle(make_bundle([1, 0]))
    result, findings = check_restore_restart(view, ctx)
    assert codes.SEGMENT_REORDERED in result.reason_codes


def test_f3_g01_non_bar_records_limitation(tmp_path):
    """F3-G01: non-BAR records are outside the payload parity volume —
    documented LIMITATION (INFO finding + skipped counter), never a
    parity refusal and never hidden."""
    bundle = fx.run_contour(tmp_path)
    corrupted = fx.corrupt(bundle)
    # a MARKET_DATA_UPDATE record appears in the report лента (its OHLCV
    # fields are zero-filled by the DeliveryRecord contract; it is NOT
    # a BAR_CLOSED and must not affect payload parity)
    events = corrupted["delivery_report"]["events"]
    mdu = copy.deepcopy(events[0])
    mdu["event_id"] = "ev_mdu_01"
    mdu["event_type"] = "MARKET_DATA_UPDATE"
    mdu["sequence_number"] = events[-1]["sequence_number"] + 1
    mdu["event_time"] = "2026-01-05T23:50Z"
    events.append(mdu)
    corrupted["delivery_report"]["prepared_event_count"] += 1
    corrupted["delivery_report"]["delivered_count"] += 1
    rid = corrupted["run"]["runtime_instance_ids"][0]
    corrupted["execution_traces"][rid].append({
        "kind": "event", "event_id": "ev_mdu_01",
        "event_type": "MARKET_DATA_UPDATE",
        "sequence_number": mdu["sequence_number"],
        "event_time": "2026-01-05T23:50Z", "source": "he2",
        "stream_epoch": 1, "state_version_after": 99,
        "block_outputs": {},
    })
    corrupted["instance_state_payloads"][rid]["events_processed"] += 1
    result = build_parity_report(corrupted)
    payload = result.report["sections"]["payload_ohlcv"]
    assert payload["status"] == STATUS_VERIFIED
    assert payload["details"]["non_bar_closed_records_skipped"] == 1
    info = [f for f in result.report["findings"]
            if f["section"] == "payload_ohlcv"
            and f["severity"] == codes.SEVERITY_INFO]
    assert info and info[0]["detail"]["limitation"] == "GAP-AUD-01"
