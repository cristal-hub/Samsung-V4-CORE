# F3-A package constants (single source; no circular imports).
#
# HARNESS_VERSION history:
#   sf2-f3a-1.0.0 — initial F3-A delivery (SF2_F3A_DELIVERY.zip);
#   sf2-f3a-1.1.0 — Correction F3-A-C1 (owner BLOCKER: claimed O(N)
#     not observed): single O(N) instrument-scoped report bar index,
#     nested linear searches removed (progression, event_identity,
#     audit_provenance), full operation-counter coverage with a static
#     counting-completeness gate, strengthened T19/T20 with a
#     quadratic-injection sensitivity proof, instrument_id added to
#     instrument-scoped identity keys (D-F3-10).

HARNESS_VERSION = "sf2-f3a-1.1.0"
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
