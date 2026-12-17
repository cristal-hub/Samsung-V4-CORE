# F3-T19/T20: O(N) linearity of the comparison kernels, proven with
# OPERATION COUNTERS on synthetic data. Strengthened per owner
# correction F3-A-C1:
#   1. growth is checked over SEVERAL data sizes (multiple consecutive
#      doublings plus the full span), not a single n vs 2n pair;
#   2. the growth assertions are PROVEN able to detect an artificially
#      injected O(N^2) report-event search (quadratic-injection
#      sensitivity test) — the delivered blocker pattern;
#   3. wall-clock is RECORDED INFORMATIONALLY and is never a mandatory
#      criterion: no assertion depends on machine performance
#      (D-F3-9). The counter-completeness guarantee ("no counter may
#      skip a real pass") is enforced structurally by the static
#      counting-completeness gate in test_f3_counting_audit.py.

from __future__ import annotations

import time

import pytest

import f3a_fixtures as fx
from f3a import build_parity_report
from f3a.opcount import current_op_count, reset_op_count

pytestmark = pytest.mark.he_p16_stage_f3

# Linear acceptance bounds (counter-based; wall-clock is never bound).
_PER_DOUBLING_LIMIT = 2.05   # a real quadratic reaches 4.0 per doubling
_SPAN_SLACK = 1.15           # span bound: data-growth factor * slack
_PER_RECORD_DRIFT_LIMIT = 1.30


def _measure_ops(n: int) -> "tuple[int, float]":
    """Build the synthetic bundle (outside the counter window), then
    run the full harness under the operation counter. Returns
    (counted operations, informational wall-clock seconds)."""
    bundle = fx.build_large_synthetic_bundle(n)
    reset_op_count()
    start = time.perf_counter()
    build_parity_report(bundle)
    elapsed = time.perf_counter() - start
    return current_op_count(), elapsed


def _assert_linear_growth(sizes: "list[int]", ops: "list[int]") -> None:
    """Accept ONLY counter series consistent with linear growth:
    every consecutive doubling stays under _PER_DOUBLING_LIMIT, the
    full span stays under the data-growth factor times slack, and the
    per-record cost does not grow materially. A counted O(N^2)
    component violates all three checks as soon as it exceeds a few
    percent of the linear term (proven by the sensitivity test)."""
    assert len(sizes) == len(ops) and len(sizes) >= 3
    per_record = [ops[i] / sizes[i] for i in range(len(sizes))]
    for index in range(len(sizes) - 1):
        assert sizes[index + 1] == 2 * sizes[index]
        ratio = ops[index + 1] / ops[index]
        assert ratio < _PER_DOUBLING_LIMIT, \
            (sizes[index], ops[index], sizes[index + 1],
             ops[index + 1], ratio)
    span = ops[-1] / ops[0]
    span_data = sizes[-1] / sizes[0]
    assert span < span_data * _SPAN_SLACK, (span, span_data)
    assert per_record[-1] <= per_record[0] * _PER_RECORD_DRIFT_LIMIT, \
        per_record


@pytest.mark.parametrize("sizes", [
    (625, 1250, 2500, 5000),
])
def test_f3_t19_linear_growth_operation_counters(sizes):
    """F3-T19 (strengthened): counted operations grow linearly across
    FOUR data sizes (three consecutive doublings, 8x data span).
    Wall-clock values are printed informationally only."""
    ops = []
    for n in sizes:
        counted, elapsed = _measure_ops(n)
        ops.append(counted)
        # INFORMATIONAL ONLY (D-F3-9): no assertion on machine speed.
        print(f"[T19 info] n={n} counted_ops={counted} "
              f"wall_clock={elapsed:.3f}s")
    _assert_linear_growth(list(sizes), ops)


def test_f3_t20_complexity_regression_budget():
    """F3-T20 (strengthened): complexity regression budget — the same
    linear-growth acceptance over a FOUR-size budget (1000..8000, 8x
    span); wall-clock recorded informationally."""
    sizes = [1000, 2000, 4000, 8000]
    ops = []
    for n in sizes:
        counted, elapsed = _measure_ops(n)
        ops.append(counted)
        print(f"[T20 info] n={n} counted_ops={counted} "
              f"wall_clock={elapsed:.3f}s")
    _assert_linear_growth(sizes, ops)


def test_f3_t20_quadratic_injection_is_detected(monkeypatch):
    """F3-T20 sensitivity proof (owner correction item 3): the
    artificially injected O(N^2) report-event lookup — the exact
    pattern of the delivered blocker (a linear scan inside the parity
    loop), this time WITH honest operation counting — is REJECTED by
    the linear-growth acceptance. If a regression re-introduces the
    scan with counting, T19/T20 fail; if it is introduced WITHOUT
    counting, the static counting-completeness gate
    (test_f3_counting_audit.py) fails. The blocker cannot slip through
    either way."""
    from f3a.sections import payload_ohlcv as payload_module

    sizes = (400, 800, 1600)
    ops = []
    for n in sizes:
        bundle = fx.build_large_synthetic_bundle(n)
        report_events = list(bundle["delivery_report"]["events"])

        def quadratic_lookup(bar_index, provenance,
                             _events=tuple(report_events)):
            # the delivered blocker resurrected, but honestly counted:
            # one counted comparison per scanned report record
            matches = []
            for event in _events:
                from f3a import opcount
                opcount.count_ops(1)
                if (event.get("instrument_id") ==
                        provenance.get("instrument_id") and
                        event.get("event_id") ==
                        provenance.get("event_id") and
                        event.get("sequence_number") ==
                        provenance.get("sequence_number")):
                    matches.append(event)
            return matches

        monkeypatch.setattr(payload_module, "lookup_report_event",
                            quadratic_lookup)
        reset_op_count()
        build_parity_report(bundle)
        ops.append(current_op_count())
        print(f"[T20-injection info] n={n} counted_ops={ops[-1]}")
    monkeypatch.undo()
    with pytest.raises(AssertionError):
        _assert_linear_growth(list(sizes), ops)


def test_f3_t20_linear_series_is_accepted_by_the_same_bound():
    """Positive control for the sensitivity test: the growth acceptance
    accepts the REAL harness series (no injection) at the injection
    sizes — proving the rejection above comes from the quadratic term,
    not from the sizes or the acceptance bounds themselves."""
    sizes = [400, 800, 1600]
    ops = []
    for n in sizes:
        counted, _elapsed = _measure_ops(n)
        ops.append(counted)
    _assert_linear_growth(sizes, ops)


def test_identity_index_is_linear_by_counter():
    """The hash-index construction itself is one pass (one counted op
    per record)."""
    from f3a.identity import build_index
    n = 50000
    records = [{"event_id": f"ev_{i}", "sequence_number": i}
               for i in range(n)]
    reset_op_count()
    build_index(records, ("event_id", "sequence_number"))
    assert current_op_count() == n
