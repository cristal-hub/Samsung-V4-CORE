# SF-2 — F3-A reason-code taxonomy (closed dictionary)

Base: `HE_P16_STAGE_F3_PARITY_ARCHITECTURE_DRAFT.md` §8 (project closed
dictionary). SF-2 additions are explicitly enumerated; extension is a
separate owner decision. Codes emitted by the live
`correlate_delivery_report` path are passed through verbatim from the
protected `CARRIER_INTEGRATION_REASON_CODES` and are NOT redefined
here. Every code is a typed refusal with a precise field; there are no
"warning" codes and no silent deviations.

## Sources
| Code | Meaning |
|---|---|
| `SOURCE_REPORT_NOT_DELIVERED` | DeliveryReport absent or status ≠ DELIVERED (STOPPED_*/rejection) — precondition refused |
| `SOURCE_COUNTERS_MISMATCH` | prepared/delivered/len(events)/events_processed divergence |
| `SOURCE_STOP_ARTIFACTS_PRESENT` | DELIVERED report carrying stop artifacts (contradiction) |
| `SOURCE_LEDGER_NOT_RECONCILED` | audit layer journals absent from evidence or any reconciliation status ≠ RECONCILED |
| `SOURCE_CONTOUR_STATE_INCONSISTENT` | contour state contradicts the progression view (tail mirror) |

## Identity
| Code | Meaning |
|---|---|
| `IDENTITY_MISMATCH` | identity field divergence (report↔trace, certificate set, provenance anchors, anchors not in run) |
| `IDENTITY_DUPLICATE` | duplicate identity key in any лента (H.3 forbids duplicates — appearance is a finding) |
| `CERTIFICATE_CARRIER_MISMATCH` | certificate/parity observation does not belong to its carrier rid / runtime instance (C04-D/B-7) |
| `RUN_BINDING_MISMATCH` | foreign execution_run_id / stream_epoch binding (B-6, foreign genuine лента) |

## Payload
| Code | Meaning |
|---|---|
| `PAYLOAD_FIELD_MISMATCH` | OHLCV/bar mirror field divergence (bit-level) |
| `PAYLOAD_TYPE_INVALID` | OHLCV value is not a strict number (bool forbidden) |
| `PAYLOAD_NON_FINITE` | NaN/±Infinity in OHLCV |
| `PAYLOAD_COVERAGE_MISMATCH` | лента length/binding divergence; wired contour with zero certificates while the report has bars ("пустая лента ≠ пустая проверка") |
| `RUNTIME_WITNESS_MISMATCH` | tail witness (instance/contour last_bar) contradicts the parity лента (C04-B/B-5) |
| `PARITY_INTEGRITY_MISMATCH` | integrity_sha256 / self-hash / digest / chain recompute divergence (B-3 family) |
| `PARITY_TRUST_TOKEN_INVALID` | (pass-through; live correlation path) |

## Order
| Code | Meaning |
|---|---|
| `ORDER_INVERSION` | лента order divergence (time/sequence non-monotonic) |
| `ORDER_TIEBREAK_VIOLATION` | equal event_time with wrong FIGI tie-break order |

## Segments / restart
| Code | Meaning |
|---|---|
| `SEGMENT_CONCAT_MISMATCH` | concat(segments) ≠ continuous reference (after D-F3-8 normalization) |
| `SEGMENT_FOREIGN` | concat contains an element absent from the run report (foreign genuine лента) |
| `SEGMENT_REORDERED` | segment indexes or concat sequence order diverge |
| `SEGMENT_DUPLICATED` | duplicate segment index / duplicate concat element |
| `SEGMENT_REMOVED` | segment index missing from the sequence |
| `RESTORE_CURSOR_MISMATCH` | confirmed watermark mirror divergence at a boundary |
| `CONTOUR_RESTORE_CURSOR_MISMATCH` | last-certificate cursor mirror divergence at a boundary |

## Determinism
| Code | Meaning |
|---|---|
| `DETERMINISM_RUNS_DIVERGE` | normalized bitwise divergence between two explicitly passed runs |
| `DETERMINISM_WALL_CLOCK_DETECTED` | INFO: processing_timestamp fields existed and were excluded per master-roadmap §12.4 |

## Mode
| Code | Meaning |
|---|---|
| `EMPTY_PARITY_SET_REFUSED` | zero comparisons can never be VERIFIED (B-8); consistent empty volume → BLOCKED refusal |
| `SECTION_NOT_COLLECTED` | source constructively not collected (Q-3 contour; no peer bundle; no TC-2 envelopes) |

## Infrastructure (draft §8 + SF-2 additive)
| Code | Meaning |
|---|---|
| `HARNESS_MUTATION_ATTEMPTED` | input snapshot divergence before/after processing (T-23 runtime guard) |
| `SOURCE_READ_FAILED` | malformed evidence / bundle not canonicalizable (T-17 → ERROR, never masked) |
| `CORRELATION_PROGRESSION_MISMATCH` | project code reused verbatim (progression_count / last_bar mirror divergence) |
| `PARITY_RESTORE_SHAPE_INVALID` | project code reused verbatim (serialized parity observation shape) — pass-through/live path |
| `CONFIG_MISMATCH` | **SF-2 additive (D-F3-8)**: config_digest/dataset identity divergence → comparison BLOCKED |
| `CONFIG_FIELD_UNCANONICALIZABLE` | **SF-2 additive (D-F3-8)**: significant field/registry cannot be safely canonicalized → no digest issued (never fabricated) |
| `HARNESS_INTERNAL_ERROR` | **SF-2 additive**: internal harness exception → ERROR, never masked |
