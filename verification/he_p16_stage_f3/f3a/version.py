# F3-A package constants (single source; no circular imports).

HARNESS_VERSION = "sf2-f3a-1.0.0"
PARITY_PROTOCOL = "he_p16_f3_parity_v1"
BUNDLE_SCHEMA = "he_p16_f3_evidence_v1"
REPORT_SCHEMA_VERSION = 1

# The ten independent parity sections (fixed, deterministic order).
SECTION_NAMES = (
    "event_identity",
    "event_order",
    "event_acceptance",
    "payload_ohlcv",
    "progression",
    "position_context",
    "historical_context",
    "restore_restart",
    "audit_provenance",
    "determinism",
)
