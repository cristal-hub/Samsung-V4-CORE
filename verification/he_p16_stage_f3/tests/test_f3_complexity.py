# F3-T19/T20: O(N) linearity of the comparison kernels, proven with
# OPERATION COUNTERS on synthetic data (wall-clock is recorded for
# information only and is never a mandatory criterion — D-F3-9).

from __future__ import annotations

import time

import pytest

import f3a_fixtures as fx
from f3a import build_parity_report
from f3a.opcount import current_op_count, reset_op_count

pytestmark = pytest.mark.he_p16_stage_f3


@pytest.mark.parametrize("n", [2500])
def test_f3_t19_linear_growth_operation_counters(n):
    """F3-T19: doubling the input roughly doubles the counted
    comparison/index operations (linear growth; budget ratio < 2.5)."""
    bundle_n = fx.build_large_synthetic_bundle(n)
    bundle_2n = fx.build_large_synthetic_bundle(2 * n)
    reset_op_count()
    start_n = time.perf_counter()
    build_parity_report(bundle_n)
    elapsed_n = time.perf_counter() - start_n
    ops_n = current_op_count()
    reset_op_count()
    start_2n = time.perf_counter()
    build_parity_report(bundle_2n)
    elapsed_2n = time.perf_counter() - start_2n
    ops_2n = current_op_count()
    assert ops_n > 0
    ratio = ops_2n / ops_n
    assert 1.0 <= ratio < 2.5, (ops_n, ops_2n, ratio)
    # informational wall-clock observation (NOT a mandatory criterion):
    # a pathological super-linear blow-up would still be visible here
    assert elapsed_2n < max(elapsed_n * 10.0, 0.05), (elapsed_n,
                                                      elapsed_2n)


def test_f3_t20_complexity_regression_budget():
    """F3-T20: complexity regression budget — T(2N)/T(N) of operation
    counters stays under 2.5 across the harness pipeline."""
    results = []
    for n in (1000, 2000, 4000):
        bundle = fx.build_large_synthetic_bundle(n)
        reset_op_count()
        build_parity_report(bundle)
        results.append((n, current_op_count()))
    for (n1, ops1), (n2, ops2) in zip(results, results[1:]):
        assert n2 == 2 * n1
        ratio = ops2 / ops1
        assert ratio < 2.5, (n1, ops1, n2, ops2, ratio)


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
