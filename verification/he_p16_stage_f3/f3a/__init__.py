# F3-A harness package (stdlib-only; read-only; deterministic).

from .version import (HARNESS_VERSION, PARITY_PROTOCOL, BUNDLE_SCHEMA,
                      REPORT_SCHEMA_VERSION, SECTION_NAMES)
from . import codes
from .canonical import (compute_config_digest, compute_run_binding_digest,
                        CanonicalizationBlocked)
from .classify import (SectionResult, Finding, final_status, STATUSES,
                       FINAL_PASS, FINAL_FAIL, FINAL_INCOMPLETE)
from .evidence import EvidenceView, EvidenceError, validate_bundle
from .harness import build_parity_report, HarnessResult
from .report import write_parity_report, report_to_canonical_text

__all__ = [
    "HARNESS_VERSION", "PARITY_PROTOCOL", "BUNDLE_SCHEMA",
    "REPORT_SCHEMA_VERSION", "SECTION_NAMES",
    "codes", "compute_config_digest", "compute_run_binding_digest",
    "CanonicalizationBlocked", "SectionResult", "Finding",
    "final_status", "STATUSES", "FINAL_PASS", "FINAL_FAIL",
    "FINAL_INCOMPLETE", "EvidenceView", "EvidenceError",
    "validate_bundle", "build_parity_report", "HarnessResult",
    "write_parity_report", "report_to_canonical_text",
]
