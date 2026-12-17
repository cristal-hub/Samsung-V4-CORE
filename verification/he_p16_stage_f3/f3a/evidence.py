# F3-A evidence bundle acquisition and validation (layer 1).
#
# The bundle is an explicitly user-passed jsonable snapshot of ONE
# logical run's evidence (sources A1-A10 + run identity). The harness
# NEVER fetches evidence itself (no persistence, no search — TC-7
# boundary D-F3-11).
#
# Validation is shape-only (fail-closed -> ERROR/SOURCE_READ_FAILED on
# malformed evidence); source PRESENCE/precondition classification
# (NOT_COLLECTED vs UNAVAILABLE) is decided per section contract
# (closure §6 data-contract table) by the section checkers.

from __future__ import annotations

from typing import Any, Mapping

from . import codes, opcount
from .canonical import CanonicalizationBlocked

from .version import BUNDLE_SCHEMA as _BUNDLE_SCHEMA_CONST
BUNDLE_SCHEMA = _BUNDLE_SCHEMA_CONST

# Top-level bundle keys (fixed contract; unknown keys are NOT silently
# ignored — they are reported by validate_bundle as a shape finding).
BUNDLE_TOP_LEVEL_KEYS = (
    "bundle_schema",
    "run",
    "delivery_report",             # A1 (optional)
    "execution_traces",            # A2 (optional)
    "instance_state_payloads",     # A7 (optional)
    "certification_logs",          # A3 (optional)
    "parity_logs",                 # A4 (optional)
    "carrier_state_payloads",      # A5 contour state (optional)
    "progression_views",           # A5 (optional)
    "vpm",                         # A6 (optional)
    "audit_ledger",                # A8 (optional)
    "composition_event_records",   # A9 TC-1 channel (SF-1, optional)
    "historical_contexts",         # A9 TC-2 explicit (optional)
    "collector_result",            # A10 (optional)
    "segments",                    # segmented run ленты (optional)
    "correlation_verdicts",        # optional live-correlate verdicts
)

RUN_REQUIRED_KEYS = (
    "execution_run_id",
    "stream_epoch",
    "runtime_instance_ids",
    "config_identity",
)


class EvidenceError(Exception):
    """Malformed evidence (garbage instead of a лента) -> ERROR /
    SOURCE_READ_FAILED; never masked as PARTIAL/VERIFIED."""

    def __init__(self, reason_code: str, detail: str) -> None:
        super().__init__(detail)
        self.reason_code = reason_code
        self.detail = detail


class EvidenceView:
    """Validated read-only view over the bundle. No mutation: every
    accessor returns what the bundle contains (references)."""

    def __init__(self, bundle: Mapping) -> None:
        self._bundle = bundle

    # --- run identity -----------------------------------------------------
    @property
    def run(self) -> Mapping:
        return self._bundle.get("run") or {}

    @property
    def execution_run_id(self) -> "str | None":
        return self.run.get("execution_run_id")

    @property
    def stream_epoch(self) -> "int | None":
        return self.run.get("stream_epoch")

    @property
    def runtime_instance_ids(self) -> "list[str]":
        return list(self.run.get("runtime_instance_ids") or [])

    @property
    def config_identity(self) -> Mapping:
        return self.run.get("config_identity") or {}

    @property
    def dataset_manifest(self) -> Mapping:
        return self.config_identity.get("dataset_manifest") or {}

    @property
    def dataset_sha256(self) -> "str | None":
        return self.dataset_manifest.get("dataset_sha256")

    # --- A1..A10 accessors (None = source not provided) --------------------
    @property
    def delivery_report(self) -> "Mapping | None":
        return self._bundle.get("delivery_report")

    def execution_trace(self, rid: str) -> "list | None":
        traces = self._bundle.get("execution_traces")
        if not isinstance(traces, Mapping):
            return None
        value = traces.get(rid)
        return list(value) if isinstance(value, (list, tuple)) else None

    def instance_state_payload(self, rid: str) -> "Mapping | None":
        payloads = self._bundle.get("instance_state_payloads")
        if not isinstance(payloads, Mapping):
            return None
        value = payloads.get(rid)
        return value if isinstance(value, Mapping) else None

    def certification_log(self, rid: str) -> "list | None":
        logs = self._bundle.get("certification_logs")
        if not isinstance(logs, Mapping):
            return None
        value = logs.get(rid)
        return list(value) if isinstance(value, (list, tuple)) else None

    def parity_log(self, rid: str) -> "list | None":
        logs = self._bundle.get("parity_logs")
        if not isinstance(logs, Mapping):
            return None
        value = logs.get(rid)
        return list(value) if isinstance(value, (list, tuple)) else None

    def carrier_state_payload(self, rid: str) -> "Mapping | None":
        payloads = self._bundle.get("carrier_state_payloads")
        if not isinstance(payloads, Mapping):
            return None
        value = payloads.get(rid)
        return value if isinstance(value, Mapping) else None

    def progression_view(self, rid: str) -> "Mapping | None":
        views = self._bundle.get("progression_views")
        if not isinstance(views, Mapping):
            return None
        value = views.get(rid)
        return value if isinstance(value, Mapping) else None

    @property
    def vpm(self) -> "Mapping | None":
        value = self._bundle.get("vpm")
        return value if isinstance(value, Mapping) else None

    @property
    def audit_ledger(self) -> "Mapping | None":
        value = self._bundle.get("audit_ledger")
        return value if isinstance(value, Mapping) else None

    @property
    def composition_event_records(self) -> "list | None":
        value = self._bundle.get("composition_event_records")
        return list(value) if isinstance(value, (list, tuple)) else None

    @property
    def historical_contexts(self) -> "list | None":
        value = self._bundle.get("historical_contexts")
        return list(value) if isinstance(value, (list, tuple)) else None

    @property
    def collector_result(self) -> "Mapping | None":
        value = self._bundle.get("collector_result")
        return value if isinstance(value, Mapping) else None

    @property
    def segments(self) -> "list | None":
        value = self._bundle.get("segments")
        return list(value) if isinstance(value, (list, tuple)) else None

    def correlation_verdict(self, rid: str) -> "Mapping | None":
        verdicts = self._bundle.get("correlation_verdicts")
        if not isinstance(verdicts, Mapping):
            return None
        value = verdicts.get(rid)
        return value if isinstance(value, Mapping) else None


def validate_bundle(bundle: Any) -> EvidenceView:
    """Fail-closed shape validation. Malformed evidence raises
    EvidenceError(reason_code=SOURCE_READ_FAILED) -> ERROR section
    statuses; never silent."""
    if not isinstance(bundle, Mapping):
        raise EvidenceError(
            codes.SOURCE_READ_FAILED,
            f"bundle must be a mapping, got {type(bundle).__name__}")
    schema = bundle.get("bundle_schema")
    if schema != BUNDLE_SCHEMA:
        raise EvidenceError(
            codes.SOURCE_READ_FAILED,
            f"bundle_schema must be {BUNDLE_SCHEMA!r}, got {schema!r}")
    run = bundle.get("run")
    if not isinstance(run, Mapping):
        raise EvidenceError(
            codes.SOURCE_READ_FAILED, "run must be a mapping")
    for key in RUN_REQUIRED_KEYS:
        opcount.count_ops(1)
        if key not in run:
            raise EvidenceError(
                codes.SOURCE_READ_FAILED, f"run.{key} missing")
    if not isinstance(run.get("execution_run_id"), str) or \
            not run["execution_run_id"]:
        raise EvidenceError(
            codes.SOURCE_READ_FAILED,
            "run.execution_run_id must be a non-empty string")
    if isinstance(run.get("stream_epoch"), bool) or \
            not isinstance(run.get("stream_epoch"), int) or \
            run["stream_epoch"] < 1:
        raise EvidenceError(
            codes.SOURCE_READ_FAILED,
            "run.stream_epoch must be an int >= 1")
    rids = run.get("runtime_instance_ids")
    if not isinstance(rids, (list, tuple)):
        raise EvidenceError(
            codes.SOURCE_READ_FAILED,
            "run.runtime_instance_ids must be unique non-empty strings")
    opcount.count_ops(len(rids))
    if any(not isinstance(r, str) or not r for r in rids) or \
            len(set(rids)) != len(rids):
        raise EvidenceError(
            codes.SOURCE_READ_FAILED,
            "run.runtime_instance_ids must be unique non-empty strings")
    config_identity = run.get("config_identity")
    if not isinstance(config_identity, Mapping):
        raise EvidenceError(
            codes.SOURCE_READ_FAILED,
            "run.config_identity must be a mapping")

    report = bundle.get("delivery_report")
    if report is not None and not isinstance(report, Mapping):
        raise EvidenceError(
            codes.SOURCE_READ_FAILED,
            "delivery_report must be a mapping or absent")

    traces = bundle.get("execution_traces")
    if traces is not None:
        if not isinstance(traces, Mapping):
            raise EvidenceError(
                codes.SOURCE_READ_FAILED,
                "execution_traces must be a mapping rid -> list")
        for rid, records in traces.items():
            opcount.count_ops(len(records) if isinstance(records,
                                  (list, tuple)) else 1)
            if not isinstance(records, (list, tuple)):
                raise EvidenceError(
                    codes.SOURCE_READ_FAILED,
                    f"execution_traces[{rid!r}] must be a list")
            for record in records:
                opcount.count_ops(1)
                if not isinstance(record, Mapping):
                    raise EvidenceError(
                        codes.SOURCE_READ_FAILED,
                        f"execution_traces[{rid!r}]: record is not a "
                        "mapping")

    for name in ("certification_logs", "parity_logs"):
        opcount.count_ops(1)
        logs = bundle.get(name)
        if logs is not None:
            if not isinstance(logs, Mapping):
                raise EvidenceError(
                    codes.SOURCE_READ_FAILED,
                    f"{name} must be a mapping rid -> list")
            for rid, records in logs.items():
                opcount.count_ops(len(records) if isinstance(records,
                                      (list, tuple)) else 1)
                if not isinstance(records, (list, tuple)):
                    raise EvidenceError(
                        codes.SOURCE_READ_FAILED,
                        f"{name}[{rid!r}] must be a list")
                for record in records:
                    opcount.count_ops(1)
                    if not isinstance(record, Mapping):
                        raise EvidenceError(
                            codes.SOURCE_READ_FAILED,
                            f"{name}[{rid!r}]: record is not a mapping")

    segments = bundle.get("segments")
    if segments is not None:
        if not isinstance(segments, (list, tuple)):
            raise EvidenceError(
                codes.SOURCE_READ_FAILED, "segments must be a list")
        opcount.count_ops(len(segments))
        for index, segment in enumerate(segments):
            opcount.count_ops(1)
            if not isinstance(segment, Mapping):
                raise EvidenceError(
                    codes.SOURCE_READ_FAILED,
                    f"segments[{index}] must be a mapping")
            if "segment_index" not in segment:
                raise EvidenceError(
                    codes.SOURCE_READ_FAILED,
                    f"segments[{index}].segment_index missing")

    for name in ("instance_state_payloads", "carrier_state_payloads",
                 "progression_views"):
        opcount.count_ops(1)
        payloads = bundle.get(name)
        if payloads is not None and not isinstance(payloads, Mapping):
            raise EvidenceError(
                codes.SOURCE_READ_FAILED,
                f"{name} must be a mapping rid -> payload")

    for name in ("composition_event_records", "historical_contexts"):
        opcount.count_ops(1)
        records = bundle.get(name)
        if records is not None:
            if not isinstance(records, (list, tuple)):
                raise EvidenceError(
                    codes.SOURCE_READ_FAILED, f"{name} must be a list")
            for record in records:
                opcount.count_ops(1)
                if not isinstance(record, Mapping):
                    raise EvidenceError(
                        codes.SOURCE_READ_FAILED,
                        f"{name}: record is not a mapping")

    audit = bundle.get("audit_ledger")
    if audit is not None:
        if not isinstance(audit, Mapping):
            raise EvidenceError(
                codes.SOURCE_READ_FAILED, "audit_ledger must be a mapping")
        reconciliations = audit.get("reconciliations")
        if reconciliations is not None:
            if not isinstance(reconciliations, (list, tuple)):
                raise EvidenceError(
                    codes.SOURCE_READ_FAILED,
                    "audit_ledger.reconciliations must be a list")
            opcount.count_ops(len(reconciliations))
            for item in reconciliations:
                opcount.count_ops(1)
                if not isinstance(item, Mapping):
                    raise EvidenceError(
                        codes.SOURCE_READ_FAILED,
                        "audit_ledger.reconciliations: record is not a "
                        "mapping")
        journals = audit.get("layer_journals")
        if journals is not None:
            if not isinstance(journals, Mapping):
                raise EvidenceError(
                    codes.SOURCE_READ_FAILED,
                    "audit_ledger.layer_journals must be layer -> list")
            for layer, records in journals.items():
                opcount.count_ops(len(records) if isinstance(records,
                                      (list, tuple)) else 1)
                if not isinstance(records, (list, tuple)):
                    raise EvidenceError(
                        codes.SOURCE_READ_FAILED,
                        f"audit_ledger.layer_journals[{layer!r}] must be "
                        "a list")
                for record in records:
                    opcount.count_ops(1)
                    if not isinstance(record, Mapping):
                        raise EvidenceError(
                            codes.SOURCE_READ_FAILED,
                            f"layer_journals[{layer!r}]: record is not "
                            "a mapping")

    return EvidenceView(bundle)


def canonical_snapshot(bundle: Any) -> str:
    """Canonical JSON snapshot of the whole bundle (input-immutability
    verification). Raises EvidenceError on non-JSON values (bundle is
    a jsonable contract)."""
    try:
        from .canonical import canonical_json_text
        return canonical_json_text(bundle)
    except CanonicalizationBlocked as exc:
        raise EvidenceError(
            codes.SOURCE_READ_FAILED,
            f"bundle is not canonicalizable: {exc.detail}") from exc
