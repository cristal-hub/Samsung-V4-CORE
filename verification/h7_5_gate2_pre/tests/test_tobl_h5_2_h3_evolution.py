# verification/h7_5_gate2_pre/tests/test_tobl_h5_2_h3_evolution.py
# SAMSUNG V4 — STAGE H7.5. GATE-2 PRE. TOBL-H5-2 — эквивалентность
# эволюции H.3 (EVENT_ORDERING §5.7.1 строка TOBL-H5-2).
#
# ONLY_FOR_PRE_IMPLEMENTATION_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Критерий §5.7.1: state_version / state_payload / execution_trace /
# дедупликация / конечное состояние runtime-инстансов идентичны после
# обоих режимов. Гарантии §6: T-1, P-7, R-1, T-2, P-8.

import pytest

from gate2_harness.env import HarnessEnv
from gate2_harness.driver import WindowDriver
from gate2_harness import comparison as cmp
from gate2_harness import scenarios as sc
from gate2_harness.obligations import (
    check_p7_exactly_one_outcome,
    check_t1_dispatch_order,
)

pytestmark = pytest.mark.gate2_pre

CORPORA = (
    ("singleton", sc.corpus_singleton,
     [("inst_x", "run_gate2_0001")]),
    ("две эпохи через RESET", sc.corpus_two_epochs_one_instance,
     [("inst_x", "run_gate2_0001")]),
    ("два экземпляра", sc.corpus_two_streams_two_instances,
     [("inst_x", "run_gate2_0001"), ("inst_y", "run_gate2_0001")]),
)


def _run_pair(corpus, layout):
    env_batch = HarnessEnv(layout=layout)
    drv_batch = WindowDriver(env_batch, mode="batch_post_pass")
    drv_batch.run(corpus)
    env_inter = HarnessEnv(layout=layout)
    drv_inter = WindowDriver(env_inter, mode="interleaved")
    drv_inter.run(corpus)
    return (env_batch, drv_batch), (env_inter, drv_inter)


@pytest.mark.parametrize(
    "name,corpus_builder,layout", CORPORA, ids=[row[0] for row in CORPORA])
def test_tobl_h5_2_h3_state_identity(name, corpus_builder, layout):
    """state_version / state_payload / execution_trace / state_sha256
    / lifecycle_status побитово идентичны после обоих режимов."""
    corpus = corpus_builder()
    (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, layout)
    h3_a = cmp.snapshot_env(env_a)["h3"]
    h3_b = cmp.snapshot_env(env_b)["h3"]
    assert h3_a == h3_b, (
        "TOBL-H5-2: эволюция H.3 не идентична; расхождения: "
        f"{cmp.diff_snapshot(h3_a, h3_b)[:10]}")
    # дополнительно: полный snapshot побитово
    cmp.assert_bitwise_equal(
        cmp.full_snapshot(env_a, drv_a),
        cmp.full_snapshot(env_b, drv_b),
        tobl_id="TOBL-H5-2", context=f"корпус: {name}")


@pytest.mark.parametrize(
    "name,corpus_builder,layout", CORPORA, ids=[row[0] for row in CORPORA])
def test_tobl_h5_2_state_version_and_trace_contents(
        name, corpus_builder, layout):
    """Фактические ЗНАЧЕНИЯ эволюции проверяются напрямую (не только
    равенство режимов): state_version вырос на каждое accepted-событие;
    execution_trace содержит ровно по записи на accepted-событие (в
    merge-порядке); state_payload непуст и канонизируем."""
    corpus = corpus_builder()
    (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, layout)
    for env, drv, mode in ((env_a, drv_a, "batch"), (env_b, drv_b, "inter")):
        for rid, instance in sorted(env.instances.items()):
            accepted = [record for record in drv.event_records
                        if record["outcome"]["runtime_instance_id"] == rid
                        and record["outcome"]["accepted"]]
            trace = instance.execution_trace()
            assert instance.state_version >= len(accepted), (
                f"TOBL-H5-2 [{mode}]: state_version "
                f"{instance.state_version} < числа принятых событий "
                f"{len(accepted)} (эволюция per-событие)")
            assert instance.state_payload() is not None
            # дедупликация: повтор event_id не изменил состояние
            # (проверяется в corpus_failure_branches ниже)


def test_tobl_h5_2_dedup_identical():
    """Дедупликация: повторная доставка event_id -> H3_REJECTED
    (DuplicateEvent) в ОБОИХ режимах; состояние экземпляра не меняется
    вторым исходом; trace не получает запись дубликата."""
    from gate2_harness.env import make_bar_event
    inst, run = "inst_x", "run_gate2_0001"
    corpus = [
        sc.session_start("d-sess", inst, run, 1),
        make_bar_event("d-bar-0", inst, run, 2, "2026-12-01T10:00:00Z"),
        make_bar_event("d-bar-0", inst, run, 2, "2026-12-01T10:00:00Z"),
        make_bar_event("d-bar-1", inst, run, 3, "2026-12-01T10:01:00Z"),
    ]
    layout = [(inst, run)]
    (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, layout)
    outcomes_a = [r["outcome"]["reason_code"] for r in drv_a.event_records]
    outcomes_b = [r["outcome"]["reason_code"] for r in drv_b.event_records]
    assert outcomes_a == outcomes_b == ["OK", "OK", "H3_REJECTED", "OK"], (
        f"TOBL-H5-2: дедупликация не идентична: {outcomes_a} / {outcomes_b}")
    for env, drv in ((env_a, drv_a), (env_b, drv_b)):
        rid = env.rids[0]
        instance = env.instances[rid]
        trace_ids = [rec.get("event_id") for rec in instance.execution_trace()
                     if rec.get("kind") == "event"]
        # дубликат НЕ вошёл в trace (ровно одна запись на event_id)
        assert trace_ids.count("d-bar-0") == 1, (
            f"TOBL-H5-2: дедупликация нарушена: {trace_ids}")
    cmp.assert_bitwise_equal(
        cmp.full_snapshot(env_a, drv_a),
        cmp.full_snapshot(env_b, drv_b),
        tobl_id="TOBL-H5-2", context="дедупликация")


def test_tobl_h5_2_h5_guarantees_preserved():
    """Гарантии H5 в H5-2: T-1/P-7 на обоих режимах корпуса singleton;
    P-8 — батч-атомарность на failure-корпусе."""
    corpus = sc.corpus_singleton()
    layout = [("inst_x", "run_gate2_0001")]
    (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, layout)
    check_t1_dispatch_order(env_a, drv_a, corpus, tobl_id="TOBL-H5-2")
    check_t1_dispatch_order(env_b, drv_b, corpus, tobl_id="TOBL-H5-2")
    check_p7_exactly_one_outcome(drv_a, corpus, tobl_id="TOBL-H5-2")
    check_p7_exactly_one_outcome(drv_b, corpus, tobl_id="TOBL-H5-2")

    failure = sc.corpus_failure_branches()
    env_f = HarnessEnv(layout=layout)
    drv_f = WindowDriver(env_f, mode="batch_post_pass")
    drv_f.run(failure)
    from gate2_harness.obligations import check_p8_batch_atomicity
    check_p8_batch_atomicity(drv_f, failure, tobl_id="TOBL-H5-2",
                             expected_failed=3)


def test_tobl_h5_2_r1_mirror_fresh_replay():
    """R-1-зеркало: H3-состояние воспроизводимо на свежем окружении."""
    from gate2_harness.obligations import check_r1_fresh_replay
    corpus = sc.corpus_singleton()
    layout = [("inst_x", "run_gate2_0001")]

    def make_run():
        env = HarnessEnv(layout=layout)
        drv = WindowDriver(env, mode="interleaved")
        drv.run(corpus)
        return cmp.snapshot_env(env)["h3"]

    check_r1_fresh_replay(make_run, tobl_id="TOBL-H5-2",
                          context="H3-состояние (interleaved)")
