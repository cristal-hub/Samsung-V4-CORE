# verification/he_p16_stage_f3 — F3-A Read-Only Parity Harness (SF-2)
#
# ONLY_FOR_VERIFICATION_INFRASTRUCTURE / NOT_TRADING_LOGIC /
# READ_ONLY / RESEARCH_ONLY / VIRTUAL_EXECUTION_ONLY / NO_LIVE_ORDERS.
#
# SF-2 Stage F Task SF-2 (HE-P16 Stage F, F3-A) per owner decisions
# D-F3-6..D-F3-11 (ratified 2026-12-17) and the task brief:
#   - independent post-hoc READ-ONLY parity harness;
#   - new files ONLY inside verification/he_p16_stage_f3/;
#   - zero modifications to production code, contracts, thresholds;
#   - no network, no broker, no wall-clock, no randomness, no
#     provisioning, no run-store (TC-7 boundary, D-F3-11).

"""F3-A Read-Only Parity Harness package (marker; implementation
lives in the f3a subpackage)."""

