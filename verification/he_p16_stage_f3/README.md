# SF-2 — F3-A Read-Only Parity Harness

**Stage:** HE-P16 Stage F, task SF-2 (F3-A) per ratified owner decisions
D-F3-6…D-F3-11. Baseline HEAD: `4e07b852192bad107bf9ab827b9cae9baebed356`.

**Harness version: `sf2-f3a-1.1.0` (C1 + owner correction C2; no production API change).** v1.1 fixes
the owner-reported BLOCKER of the initial delivery
(`SF2_F3A_DELIVERY.zip`, owner commit `9c4d42b`): the claimed O(N) was
not observed because the payload section performed a linear
report-event scan inside the parity loop. The correction builds ONE
O(N) instrument-scoped hash index, removes every nested linear search,
makes the operation counters cover EVERY traversal pass (statically
enforced), and strengthens the linearity tests so that an artificially
injected O(N²) search is detected. C2 additionally scopes PositionContext
identity by instrument, resolves RESET via runtime_instance_id with
fail-closed ambiguity handling, and counts non-BAR events. Owner Windows
verification: 59 passed on Python 3.11; Python 3.12 was unavailable.
Details: `SPEC.md` §6, `IMPLEMENTATION_REPORT.md` §§0–0.1.

## What this is

An independent, post-hoc, READ-ONLY parity verification harness for the
Historical Engine. It consumes explicitly passed evidence of ONE logical
run (sources A1–A10 as JSON-able snapshots) and produces a deterministic
`parity_report` with ten independent sections, an 8-status system, and
PASS/FAIL/INCOMPLETE final classification.

It does NOT execute strategies, does NOT run provisioning, does NOT
touch the network/broker/wall-clock/randomness, does NOT modify any
existing repository file, and does NOT store or select runs (TC-7
boundary). Q-3 is not decided here; missing contour evidence is honestly
reported as `NOT_COLLECTED`.

## Layout

```
verification/he_p16_stage_f3/
├── SPEC.md                 — normative specification (sources, contracts, digests, statuses, complexity doctrine)
├── REPORT_SCHEMA.md        — parity-report schema v1
├── REASON_CODES.md         — closed reason-code taxonomy
├── README.md               — this file
├── IMPLEMENTATION_REPORT.md — delivery matrix F3-T01…T23 + correction F3-A-C1 + limitations
├── SHA256SUMS.txt          — SHA-256 of all delivery files
├── examples/               — deterministic sample reports (3 files)
├── conftest.py             — sys.path bootstrap (repo root + H2/H3 + historical_engine/tests)
├── f3a/                    — harness package (stdlib-only)
│   ├── version.py codes.py canonical.py opcount.py identity.py
│   ├── evidence.py compare.py classify.py report.py harness.py
│   └── sections/           — the ten independent section checkers
└── tests/                  — F3 test suite (pytest)
    ├── f3a_fixtures.py     — deterministic evidence builders (real runs + synthetic)
    ├── test_f3_matrix.py           — F3-T01…T23 scenarios
    ├── test_f3_adversarial.py      — F3-B4…B8, F3-MS, F3-G01
    ├── test_f3_digests.py          — digest stability, run-binding, config identity
    ├── test_f3_complexity.py       — T19/T20 linearity (several sizes + quadratic-injection sensitivity)
    ├── test_f3_counting_audit.py   — static counting-completeness gate (no uncounted passes)
    └── test_f3_readonly_static.py  — AST static gate + input immutability + report determinism
    └── test_f3_owner_c2.py         — C2 instrument-scoped identity / RESET / operation-count regressions
```

## Unpacking

The ZIP unpacks DIRECTLY into the repository root: all paths start with
`verification/he_p16_stage_f3/`. No wrapper directory.

```
cd Samsung-V4-CORE
unzip SF2_F3A_DELIVERY_CORRECTED.zip   # creates verification/he_p16_stage_f3/…
```

No existing file is touched; the harness adds new files only.

## Running the tests

From the repository root (Python 3.11; repo pattern: separate pytest
process per package, no shared discovery — `scripts/run_regression.py`
§109):

```
python -m pytest -q verification/he_p16_stage_f3/tests
```

The suite runs REAL engine passes (HE-3 production contour and the F1
carrier contour) plus synthetic scenarios; everything is deterministic.
Runtime budget: well under a minute on commodity hardware. The full
SF-0 regression is intentionally NOT required for this suite (and was
not run per the task); the suite only exercises the public contracts it
consumes.

## Using the harness programmatically

```python
import sys
sys.path.insert(0, "verification/he_p16_stage_f3")

from f3a import build_parity_report, write_parity_report

result = build_parity_report(bundle)                    # one logical run
result = build_parity_report(bundle, peer_bundle=peer)  # + determinism
result = build_parity_report(bundle, continuous_reference=ref)  # segmented

sha256 = write_parity_report(result.report, "/explicit/user/path.json")
```

`bundle` is a `he_p16_f3_evidence_v1` mapping (see SPEC.md §3). The
writer is the ONLY file-writing function in the harness; it writes the
finished report to the explicitly user-passed path and never touches
the evidence sources.
```
