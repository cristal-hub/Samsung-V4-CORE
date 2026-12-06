# verification/h7_5_gate2_pre/tests/test_tobl_h5_1_dispatch_order.py
# SAMSUNG V4 — STAGE H7.5. GATE-2 PRE. TOBL-H5-1 — эквивалентность
# порядка и DispatchOutcome (EVENT_ORDERING §5.7.1 строка TOBL-H5-1).
#
# ONLY_FOR_PRE_IMPLEMENTATION_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Критерий §5.7.1: кортежи DispatchOutcome побитово равны между
# A. run(batch) и B. последовательностью run([event_i]) в
# детерминированном merge-порядке — на корпусах 1-3 потоков и 1-3
# экземпляров. Дополнительно (§5.3 D4): агрегат EventLoopResult
# восстанавливается точно; гарантии T-1/P-7/P-8/R-1 (§6 ТЗ гейта).

import pytest

from gate2_harness.env import HarnessEnv
from gate2_harness.driver import WindowDriver
from gate2_harness import comparison as cmp
from gate2_harness import scenarios as sc
from gate2_harness.obligations import (
    check_p7_exactly_one_outcome,
    check_p8_batch_atomicity,
    check_t1_dispatch_order,
)

pytestmark = pytest.mark.gate2_pre

# (имя корпуса, строитель корпуса, layout, ожидаемый failed_count)
CORPORA = (
    ("1 поток / 1 экземпляр", sc.corpus_singleton,
     [("inst_x", "run_gate2_0001")], 0),
    ("2 потока / 2 экземпляра (инструменты)",
     sc.corpus_two_streams_two_instances,
     [("inst_x", "run_gate2_0001"), ("inst_y", "run_gate2_0001")], 0),
    ("3 потока / 3 экземпляра (инструменты)",
     sc.corpus_three_streams_three_instances,
     [("inst_x", "run_gate2_0001"), ("inst_y", "run_gate2_0001"),
      ("inst_z", "run_gate2_0001")], 0),
    ("2 потока / 2 экземпляра (один инструмент, разные прогоны)",
     sc.corpus_same_instrument_two_runs,
     [("inst_x", "run_gate2_0001"), ("inst_x", "run_gate2_0002")], 0),
    ("2 потока / 1 экземпляр (две эпохи через RESET)",
     sc.corpus_two_epochs_one_instance,
     [("inst_x", "run_gate2_0001")], 3),
    ("отказные события в батче (P-8 измеримо)",
     sc.corpus_failure_branches,
     [("inst_x", "run_gate2_0001")], 3),
)


def _run_mode(corpus, layout, mode):
    env = HarnessEnv(layout=layout)
    driver = WindowDriver(env, mode=mode)
    driver.run(corpus)
    return cmp.full_snapshot(env, driver)


@pytest.mark.parametrize(
    "name,corpus_builder,layout,expected_failed", CORPORA,
    ids=[row[0] for row in CORPORA])
def test_tobl_h5_1_outcome_tuples_bitwise_equal(
        name, corpus_builder, layout, expected_failed):
    """Кортежи DispatchOutcome побитово равны на всех корпусах 1-3
    потоков / 1-3 экземпляров (критерий §5.7.1)."""
    corpus = corpus_builder()
    snap_batch = _run_mode(corpus, layout, "batch_post_pass")
    snap_inter = _run_mode(corpus, layout, "interleaved")

    # -- целевое сравнение: исходы per-событие побитово -----------------
    outcomes_batch = [record["outcome"]
                      for record in snap_batch["driver"]["event_records"]]
    outcomes_inter = [record["outcome"]
                      for record in snap_inter["driver"]["event_records"]]
    assert outcomes_batch == outcomes_inter, (
        "TOBL-H5-1: кортежи DispatchOutcome не равны побитово; "
        f"первые расхождения: {cmp.diff_snapshot(outcomes_batch, outcomes_inter)[:6]}")
    # -- полное побитовое равенство всех наблюдений ---------------------
    cmp.assert_bitwise_equal(snap_batch, snap_inter,
                             tobl_id="TOBL-H5-1",
                             context=f"корпус: {name}")


@pytest.mark.parametrize(
    "name,corpus_builder,layout,expected_failed", CORPORA,
    ids=[row[0] for row in CORPORA])
def test_tobl_h5_1_aggregate_event_loop_result_reconstructed(
        name, corpus_builder, layout, expected_failed):
    """D4/§5.3: агрегат EventLoopResult восстанавливается точно из
    singleton-исходов (processed_count = Σ; failed_count = Σ;
    has_failures; outcomes в порядке)."""
    corpus = corpus_builder()
    env_batch = HarnessEnv(layout=layout)
    drv_batch = WindowDriver(env_batch, mode="batch_post_pass")
    drv_batch.run(corpus)
    env_inter = HarnessEnv(layout=layout)
    drv_inter = WindowDriver(env_inter, mode="interleaved")
    drv_inter.run(corpus)

    result_batch = drv_batch.last_result
    assert result_batch is not None
    inter_outcomes = [record["outcome"]
                      for record in drv_inter.event_records]
    assert len(inter_outcomes) == result_batch.processed_count
    assert len(inter_outcomes) == len(corpus)
    failed_inter = sum(1 for item in inter_outcomes
                       if item["reason_code"] != "OK")
    assert failed_inter == result_batch.failed_count
    assert (failed_inter > 0) == result_batch.has_failures
    assert inter_outcomes == [record["outcome"] for record
                              in drv_batch.event_records]


@pytest.mark.parametrize(
    "name,corpus_builder,layout,expected_failed", CORPORA,
    ids=[row[0] for row in CORPORA])
def test_tobl_h5_1_h5_guarantees_t1_p7_p8(
        name, corpus_builder, layout, expected_failed):
    """Гарантии H5 на каждом корпусе: T-1 (порядок dispatch == merge),
    P-7 (ровно один исход на событие), P-8 (батч-атомарность: каждое
    событие батча даёт исход; отказы не прерывают батч)."""
    corpus = corpus_builder()
    env = HarnessEnv(layout=layout)
    driver = WindowDriver(env, mode="batch_post_pass")
    driver.run(corpus)
    check_t1_dispatch_order(env, driver, corpus, tobl_id="TOBL-H5-1")
    check_p7_exactly_one_outcome(driver, corpus, tobl_id="TOBL-H5-1")
    check_p8_batch_atomicity(driver, corpus, tobl_id="TOBL-H5-1",
                             expected_failed=expected_failed)

    env2 = HarnessEnv(layout=layout)
    driver2 = WindowDriver(env2, mode="interleaved")
    driver2.run(corpus)
    check_t1_dispatch_order(env2, driver2, corpus, tobl_id="TOBL-H5-1")
    check_p7_exactly_one_outcome(driver2, corpus, tobl_id="TOBL-H5-1")


@pytest.mark.parametrize(
    "name,corpus_builder,layout,expected_failed", CORPORA,
    ids=[row[0] for row in CORPORA])
def test_tobl_h5_1_r1_mirror_fresh_replay(
        name, corpus_builder, layout, expected_failed):
    """R-1-зеркало: повтор прогонов каждого режима на свежих
    идентичных окружениях воспроизводит snapshot побитово."""
    corpus = corpus_builder()
    check = lambda: _run_mode(corpus, layout, "interleaved")
    from gate2_harness.obligations import check_r1_fresh_replay
    check_r1_fresh_replay(check, tobl_id="TOBL-H5-1", context=name)
    check_batch = lambda: _run_mode(corpus, layout, "batch_post_pass")
    check_r1_fresh_replay(check_batch, tobl_id="TOBL-H5-1",
                          context=f"{name} [batch]")
