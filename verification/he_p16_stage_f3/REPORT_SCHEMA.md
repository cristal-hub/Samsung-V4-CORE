# SF-2 — F3-A Read-Only Parity Harness — REPORT SCHEMA (v1)

Protocol: `he_p16_f3_parity_v1`; serialization: canonical JSON
(sort_keys, compact, ensure_ascii, allow_nan=False) + trailing newline.
Two identical evidence sets produce byte-identical reports (no
wall-clock, no randomness, no environment fields — G-5).

```json
{
  "schema_version": 1,
  "parity_protocol": "he_p16_f3_parity_v1",
  "harness_version": "sf2-f3a-1.0.0",
  "run": {
    "execution_run_id": "…", "stream_epoch": 1,
    "runtime_instance_ids": ["…"],
    "dataset_sha256": "…|null",
    "git_head": "…|null",
    "delivery_status": "DELIVERED|STOPPED_*|null",
    "prepared_event_count": 0, "delivered_count": 0
  },
  "config_digest": "hex64|null (null ⇒ config_identity_status=BLOCKED)",
  "config_identity_status": "CANONICAL|BLOCKED",
  "config_identity_detail": "…|null",
  "run_binding_digest": "hex64|null",
  "sections": {
    "<section_name>": {
      "status": "VERIFIED|MISMATCH|PARTIAL|UNAVAILABLE|NOT_COLLECTED|NOT_APPLICABLE|BLOCKED|ERROR",
      "scope": "run_level|per_instrument",
      "compared_count": 0,
      "reason_codes": ["…"],
      "per_instrument": {"<instrument_id>": {"status": "…", "compared_count": 0,
                       "reason_codes": ["…"], "details": {…}}} | null,
      "details": {…},
      "unchecked_volume": [{"item": "…", "reason": "…"}],
      "blocked_by": ["event_identity"|"config_identity"]
    }
  },
  "findings": [
    {"section": "…", "instrument_id": "…|null",
     "severity": "DEFECT|LIMITATION|INFO",
     "reason_code": "…", "detail": {…}}
  ],
  "accepted_limitations_applied": ["L-1", "L-2", "L-3", "L-5", "GAP-AUD-01"],
  "final_status": "PASS|FAIL|INCOMPLETE",
  "final_status_rule": "PASS iff every section VERIFIED or provably NOT_APPLICABLE; …",
  "wall_clock_used": false,
  "random_used": false,
  "network_used": false,
  "inputs_mutation_check": "PASS|MUTATION_DETECTED|NOT_PERFORMED"
}
```

## Section order (fixed, deterministic)

`event_identity, event_order, event_acceptance, payload_ohlcv,
progression, position_context, historical_context, restore_restart,
audit_provenance, determinism`.

## Invariants

1. `PARTIAL` ⇒ `unchecked_volume` is non-empty (structurally enforced).
2. `BLOCKED` ⇒ `blocked_by` or a reason_code present.
3. `VERIFIED` ⇒ `compared_count > 0` (B-8: zero comparisons are never
   VERIFIED; consistent empty volume → `BLOCKED` +
   `EMPTY_PARITY_SET_REFUSED` → final INCOMPLETE).
4. Any `MISMATCH`/`ERROR` section ⇒ final `FAIL`.
5. `findings` are sorted by (section, instrument_id, reason_code,
   canonical detail text).
6. `HARNESS_MUTATION_ATTEMPTED` (severity DEFECT) ⇒ final `FAIL`
   regardless of section statuses.
