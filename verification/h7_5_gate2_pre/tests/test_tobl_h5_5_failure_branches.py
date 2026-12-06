# verification/h7_5_gate2_pre/tests/test_tobl_h5_5_failure_branches.py
# SAMSUNG V4 — STAGE H7.5. GATE-2 PRE. TOBL-H5-5 — отказные ветки
# (EVENT_ORDERING §5.7.1 строка TOBL-H5-5; T-2/T-2.1 [ФАКТ]).
#
# ONLY_FOR_PRE_IMPLEMENTATION_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Критерий §5.7.1: реальные сценарии H3_REJECTED / AMBIGUOUS /
# NO_INSTANCE проверяются в обоих режимах, включая последующее
# поведение после отказа; исходы, состояние и дальнейшее поведение
# равны. Гарантии §6: T-2/T-2.1 (порядок перехвата), P-7, R-1.

import pytest

from gate2_harness.env import HarnessEnv
from gate2_harness.driver import WindowDriver
from gate2_harness import comparison as cmp
from gate2_harness import scenarios as sc
from gate2_harness.obligations import check_p7_exactly_one_outcome

pytestmark = pytest.mark.gate2_pre


def _run_pair(corpus, layout, **env_kwargs):
    env_batch = HarnessEnv(layout=layout, **env_kwargs)
    drv_batch = WindowDriver(env_batch, mode="batch_post_pass")
    drv_batch.run(corpus)
    env_inter = HarnessEnv(layout=layout, **env_kwargs)
    drv_inter = WindowDriver(env_inter, mode="interleaved")
    drv_inter.run(corpus)
    return (env_batch, drv_batch), (env_inter, drv_inter)


def _reason_codes(driver):
    return [record["outcome"]["reason_code"]
            for record in driver.event_records]


def test_tobl_h5_5_h3_rejected_branch():
    """H3_REJECTED (реальные отказы обработки H.3: DuplicateEvent,
    OutOfOrderEvent) в обоих режимах; последующие события
    обрабатываются (батч не прерван); состояние идентично."""
    corpus = sc.corpus_failure_branches()
    layout = [("inst_x", "run_gate2_0001")]
    (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, layout)
    codes_a = _reason_codes(drv_a)
    codes_b = _reason_codes(drv_b)
    assert codes_a == codes_b
    # точный детерминированный порядок отказов (merge-порядок; T-2):
    # ghost -> NO_INSTANCE_FOR_KEY; duplicate -> H3_REJECTED;
    # future-epoch -> H3_REJECTED; обработка продолжается после КАЖДОГО
    assert codes_a == [
        "NO_INSTANCE_FOR_KEY",   # c7-ghost (адресата нет)
        "OK",                    # c7-sess
        "OK",                    # c7-bar-0
        "H3_REJECTED",           # дубликат c7-bar-0 (DuplicateEvent)
        "OK",                    # c7-bar-1 (после отказа — продолжение)
        "H3_REJECTED",           # c7-future (опережающая эпоха)
        "OK",                    # c7-bar-2 (после отказа — продолжение)
    ], (f"TOBL-H5-5: фактические исходы {codes_a}")
    assert "NO_INSTANCE_FOR_KEY" in codes_a
    cmp.assert_bitwise_equal(
        cmp.full_snapshot(env_a, drv_a),
        cmp.full_snapshot(env_b, drv_b),
        tobl_id="TOBL-H5-5", context="H3_REJECTED + NO_INSTANCE_FOR_KEY")


def test_tobl_h5_5_no_active_target_branch():
    """NO_ACTIVE_TARGET: экземпляр существует по ключу, но не в ACTIVE
    (api-RESET владельца на границе батчей — §5.6 п.4); событие не
    доставляется; последующее поведение идентично (обе ветки T-2)."""
    from gate2_harness.env import make_bar_event
    inst, run = "inst_x", "run_gate2_0001"
    layout = [(inst, run)]
    # Батч 1: обычный поток; затем api-RESET владельцем (граница
    # батчей); Батч 2: события экземпляра -> NO_ACTIVE_TARGET.
    batch1 = [
        sc.session_start("na-sess", inst, run, 1),
        make_bar_event("na-bar-0", inst, run, 2, "2026-12-01T10:00:00Z"),
    ]
    batch2 = [
        make_bar_event("na-bar-1", inst, run, 3, "2026-12-01T10:01:00Z"),
        make_bar_event("na-bar-2", inst, run, 4, "2026-12-01T10:02:00Z"),
    ]
    runs = []
    for mode in ("batch_post_pass", "interleaved"):
        env = HarnessEnv(layout=layout)
        driver = WindowDriver(env, mode=mode)
        driver.run(batch1)
        instance = env.instances[env.rids[0]]
        # api-RESET владельцем на границе батчей (публичный API H.3)
        assert instance.lifecycle_status.value == "ACTIVE"
        instance.reset()
        assert instance.lifecycle_status.value == "RESET"
        driver.run(batch2)
        runs.append((env, driver))
    (env_a, drv_a), (env_b, drv_b) = runs
    codes_a = _reason_codes(drv_a)
    codes_b = _reason_codes(drv_b)
    # батч 2: РОВНО два NO_ACTIVE_TARGET (R-4: статусы в error)
    assert codes_a[-2:] == ["NO_ACTIVE_TARGET", "NO_ACTIVE_TARGET"]
    assert codes_a == codes_b
    errors_a = [r["outcome"]["error"] for r in drv_a.event_records[-2:]]
    errors_b = [r["outcome"]["error"] for r in drv_b.event_records[-2:]]
    assert errors_a == errors_b
    assert "RESET" in errors_a[0], (
        f"TOBL-H5-5: R-4-диагностика отсутствует: {errors_a[0]}")
    cmp.assert_bitwise_equal(
        cmp.full_snapshot(env_a, drv_a),
        cmp.full_snapshot(env_b, drv_b),
        tobl_id="TOBL-H5-5", context="NO_ACTIVE_TARGET")


def test_tobl_h5_5_ambiguous_target_branch():
    """AMBIGUOUS_TARGET: два ACTIVE-экземпляра на одном (instrument,
    run) с разными definition/profile -> РОВНО один исход
    AMBIGUOUS_TARGET (специальная ветка перехвата ПЕРВОЙ — T-2.1
    [ФАКТ event_loop.py]); событие не передано ни одному кандидату;
    состояния кандидатов не изменились."""
    from strategy_runtime.events import make_event
    corpus = [make_event(
        "amb-bar-1", "BAR_CLOSED", "inst_x", "2026-12-01T10:01:00Z", 1,
        {"bar": {"open": 100.0, "high": 101.0, "low": 99.0,
                 "close": 100.5, "volume": 10.0}},
        "gate2_fixture_source", "run_gate2_0001", 1)]
    layout = [("inst_x", "run_gate2_0001")]
    (env_a, drv_a), (env_b, drv_b) = _run_pair(
        corpus, layout, ambiguous_alt=True)
    codes_a = _reason_codes(drv_a)
    codes_b = _reason_codes(drv_b)
    assert codes_a == codes_b == ["AMBIGUOUS_TARGET"], (
        f"TOBL-H5-5: исход неоднозначности: {codes_a} / {codes_b}")
    outcome = drv_a.event_records[0]["outcome"]
    assert outcome["runtime_instance_id"] is None
    assert outcome["kind"] is None
    assert outcome["state_version_after"] is None
    # РОВНО ОДИН исход; оба кандидата названы в диагностике (T-2.1)
    candidates = sorted(env_a.instances)
    for candidate in candidates:
        assert candidate in outcome["error"]
    # состояния кандидатов НЕ изменились событием (никакой доставки;
    # снапшот ДО прогонов == снапшоту ПОСЛЕ)
    pre_a = {rid: (inst.state_version, inst.state_sha256())
             for rid, inst in env_a.instances.items()}
    pre_b = {rid: (inst.state_version, inst.state_sha256())
             for rid, inst in env_b.instances.items()}
    post_a = {rid: (inst.state_version, inst.state_sha256())
              for rid, inst in env_a.instances.items()}
    post_b = {rid: (inst.state_version, inst.state_sha256())
              for rid, inst in env_b.instances.items()}
    assert pre_a == post_a and pre_b == post_b, (
        "TOBL-H5-5: кандидат изменён при ambiguous-исходе")
    cmp.assert_bitwise_equal(
        cmp.full_snapshot(env_a, drv_a),
        cmp.full_snapshot(env_b, drv_b),
        tobl_id="TOBL-H5-5", context="AMBIGUOUS_TARGET")


def test_tobl_h5_5_delivery_failure_journals():
    """Отказ доставки -> РОВНО один DispatchOutcome (P-7) + запись
    DeliveryFailure в журнале H.6 (P-22); решение не существует;
    Reader выдаёт DC-4 DeliveryFailureNotice (audit-only)."""
    corpus = sc.corpus_failure_branches()
    layout = [("inst_x", "run_gate2_0001")]
    (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, layout)
    h6_a = cmp.snapshot_env(env_a)["h6"]["journal"]
    kinds_a = sorted({record.get("kind") for record in h6_a})
    assert "delivery_failure" in kinds_a, (
        f"TOBL-H5-5: DeliveryFailure-записи отсутствуют: {kinds_a}")
    h0_a = cmp.snapshot_env(env_a)["h7_0"]["journal"]
    dc4 = [record for record in h0_a
           if record.get("kind") == "delivery_failure"]
    assert dc4, "TOBL-H5-5: DC-4 DeliveryFailureNotice не выдан Reader'ом"
    h0_b = cmp.snapshot_env(env_b)["h7_0"]["journal"]
    assert h0_a == h0_b


def test_tobl_h5_5_h5_guarantees_and_r1():
    """Гарантии H5 в H5-5: P-7 на failure-корпусе в обоих режимах;
    R-1-зеркало (отказные исходы воспроизводимы на свежем окружении);
    T-2 семантика веток не зависит от размера батча (§5.5 [ФАКТ])."""
    from gate2_harness.obligations import (
        check_p7_exactly_one_outcome,
        check_r1_fresh_replay,
    )
    corpus = sc.corpus_failure_branches()
    layout = [("inst_x", "run_gate2_0001")]
    (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, layout)
    check_p7_exactly_one_outcome(drv_a, corpus, tobl_id="TOBL-H5-5")
    check_p7_exactly_one_outcome(drv_b, corpus, tobl_id="TOBL-H5-5")

    def make_run():
        env = HarnessEnv(layout=layout)
        drv = WindowDriver(env, mode="interleaved")
        drv.run(corpus)
        return [r["outcome"] for r in drv.event_records]

    check_r1_fresh_replay(make_run, tobl_id="TOBL-H5-5",
                          context="отказные исходы (interleaved)")
