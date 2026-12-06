# verification/h7_5_gate2_pre/tests/test_tobl_h5_7_partial_delivery.py
# SAMSUNG V4 — STAGE H7.5. GATE-2 PRE. TOBL-H5-7 (PHASE 1.1) —
# частичная доставка батча (EVENT_ORDERING §5.7.1 строка TOBL-H5-7).
#
# ONLY_FOR_PRE_IMPLEMENTATION_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Критерий §5.7.1: останов/отказ ПОСЛЕ доставки подмножества батча в
# interleaved-режиме; состояние и последующие исходы идентичны
# run(batch)-базлайну с тем же подмножеством; НИКАКИХ скрытых
# догоняющих доставок; ЯВНОЕ продолжение оставшейся последовательности.
# Механика (§5.6 п.3): отказ glue -> немедленный fail-closed останов
# цикла (HarnessAbort); восстановление — ЯВНОЕ вмешательство владельца
# (продолжение оставшихся событий; состояние H.3 «заморожено» на точке
# останова). Гарантии §6: R-1 (ничего не переносится между вызовами),
# P-7 на фактически доставленном префиксе.

import pytest

from runtime_orchestration.event_loop import deterministic_stream_merge

from gate2_harness.env import HarnessEnv
from gate2_harness.driver import WindowDriver, HarnessAbort
from gate2_harness import comparison as cmp
from gate2_harness import scenarios as sc

pytestmark = pytest.mark.gate2_pre

CORPUS_BUILDER = sc.corpus_singleton
LAYOUT = [("inst_x", "run_gate2_0001")]
ABORT_AFTER = 3   # останов после 3 из 6 событий


def _merge_order(corpus):
    return list(deterministic_stream_merge(tuple(corpus)))


def test_tobl_h5_7_abort_stops_after_delivered_subset():
    """Останов ПОСЛЕ доставки подмножества: HarnessAbort; РОВНО
    abort_after событий доставлено; НИКАКИХ догоняющих доставок
    (delivered == префикс merge-порядка); отказные события отсутствуют."""
    corpus = CORPUS_BUILDER()
    env = HarnessEnv(layout=LAYOUT)
    driver = WindowDriver(env, mode="interleaved")
    with pytest.raises(HarnessAbort) as exc_info:
        driver.run(corpus, abort_after=ABORT_AFTER)
    assert len(driver.delivered) == ABORT_AFTER
    expected_prefix = [event.event_id
                       for event in _merge_order(corpus)[:ABORT_AFTER]]
    assert driver.delivered == expected_prefix
    # останов — явный, диагностический (§5.6 п.3)
    assert str(ABORT_AFTER) in str(exc_info.value)


def test_tobl_h5_7_prefix_state_equals_batch_baseline_on_subset():
    """Состояние после останова == run(batch)-базлайну НА ТОМ ЖЕ
    подмножестве (побитово: H.3/H.6/H.7.*/watermarks/journals)."""
    corpus = CORPUS_BUILDER()
    prefix = _merge_order(corpus)[:ABORT_AFTER]

    env_partial = HarnessEnv(layout=LAYOUT)
    drv_partial = WindowDriver(env_partial, mode="interleaved")
    with pytest.raises(HarnessAbort):
        drv_partial.run(corpus, abort_after=ABORT_AFTER)

    env_baseline = HarnessEnv(layout=LAYOUT)
    drv_baseline = WindowDriver(env_baseline, mode="batch_post_pass")
    drv_baseline.run(prefix)

    partial_snap = cmp.full_snapshot(env_partial, drv_partial)
    baseline_snap = cmp.full_snapshot(env_baseline, drv_baseline)
    # delivered-последовательности совпадают РОВНО (тот же префикс)
    assert partial_snap["driver"]["delivered"] == \
        baseline_snap["driver"]["delivered"]
    cmp.assert_bitwise_equal(partial_snap, baseline_snap,
                             tobl_id="TOBL-H5-7",
                             context="состояние префикса vs run(batch) "
                                     "на том же подмножестве")


def test_tobl_h5_7_explicit_continuation_no_hidden_catch_up():
    """ЯВНОЕ продолжение оставшейся последовательности: продолжающий
    вызов run() доставляет РОВНО оставшиеся события (никакой скрытой
    догоняющей доставки); итоговое состояние == run(batch)-базлайну на
    полном корпусе; последующие исходы идентичны."""
    corpus = CORPUS_BUILDER()
    ordered = _merge_order(corpus)

    env_partial = HarnessEnv(layout=LAYOUT)
    drv_partial = WindowDriver(env_partial, mode="interleaved")
    with pytest.raises(HarnessAbort):
        drv_partial.run(corpus, abort_after=ABORT_AFTER)

    remaining = ordered[ABORT_AFTER:]
    summary = drv_partial.run(remaining)
    # продолжение доставило РОВНО оставшиеся события (не префикс заново)
    assert summary["delivered"] == [event.event_id for event in remaining]
    assert drv_partial.delivered == [event.event_id for event in ordered]

    env_baseline = HarnessEnv(layout=LAYOUT)
    drv_baseline = WindowDriver(env_baseline, mode="batch_post_pass")
    drv_baseline.run(corpus)

    partial_snap = cmp.full_snapshot(env_partial, drv_partial)
    baseline_snap = cmp.full_snapshot(env_baseline, drv_baseline)
    assert partial_snap["driver"]["delivered"] == \
        baseline_snap["driver"]["delivered"]
    cmp.assert_bitwise_equal(partial_snap, baseline_snap,
                             tobl_id="TOBL-H5-7",
                             context="итог после явного продолжения vs "
                                     "run(batch) на полном корпусе")


def test_tobl_h5_7_continuation_outcomes_equal_baseline_outcomes():
    """Последующие исходы после продолжения == исходам run(batch)-
    базлайна (побитово, per-событие; включая fill-before-advance
    в продолжающейся части)."""
    corpus = sc.corpus_window_fill()
    ordered = _merge_order(corpus)

    env_partial = HarnessEnv(layout=LAYOUT)
    drv_partial = WindowDriver(env_partial, mode="interleaved")
    with pytest.raises(HarnessAbort):
        drv_partial.run(corpus, abort_after=3)

    drv_partial.run(ordered[3:])
    env_baseline = HarnessEnv(layout=LAYOUT)
    drv_baseline = WindowDriver(env_baseline, mode="batch_post_pass")
    drv_baseline.run(corpus)

    outcomes_partial = [r["outcome"] for r in drv_partial.event_records]
    outcomes_baseline = [r["outcome"] for r in drv_baseline.event_records]
    assert outcomes_partial == outcomes_baseline
    book_a = cmp.snapshot_driver(drv_partial)["book"]
    book_b = cmp.snapshot_driver(drv_baseline)["book"]
    assert book_a == book_b
    cmp.assert_bitwise_equal(
        cmp.full_snapshot(env_partial, drv_partial),
        cmp.full_snapshot(env_baseline, drv_baseline),
        tobl_id="TOBL-H5-7",
        context="исходы окна после продолжения vs базлайн")


def test_tobl_h5_7_no_repeat_delivery_of_delivered_events():
    """Повторная доставка УЖЕ доставленных событий — отказ H3
    (DuplicateEvent; политика дубликатов — явный отказ): никакой
    «тихой» идемпотентности и никакого повторного исхода OK (P-7/T-2
    [ФАКТ]; зеркало запретов цикла §8.3)."""
    corpus = CORPUS_BUILDER()
    ordered = _merge_order(corpus)
    env = HarnessEnv(layout=LAYOUT)
    driver = WindowDriver(env, mode="interleaved")
    with pytest.raises(HarnessAbort):
        driver.run(corpus, abort_after=ABORT_AFTER)
    # попытка «догоняющей» доставки префикса -> явные отказы
    driver.run(ordered[:ABORT_AFTER])
    codes = [r["outcome"]["reason_code"]
             for r in driver.event_records[ABORT_AFTER:]]
    assert codes == ["H3_REJECTED"] * ABORT_AFTER, (
        f"TOBL-H5-7: повторная доставка не отклонена явно: {codes}")


def test_tobl_h5_7_r1_mirror_fresh_replay():
    """R-1-зеркало: полный цикл «останов + явное продолжение»
    воспроизводим побитово на свежем окружении (ничего не переносится
    между вызовами run())."""
    from gate2_harness.obligations import check_r1_fresh_replay
    corpus = sc.corpus_window_fill()
    ordered = _merge_order(corpus)

    def make_run():
        env = HarnessEnv(layout=LAYOUT)
        driver = WindowDriver(env, mode="interleaved")
        with pytest.raises(HarnessAbort):
            driver.run(corpus, abort_after=4)
        driver.run(ordered[4:])
        return cmp.full_snapshot(env, driver)

    check_r1_fresh_replay(make_run, tobl_id="TOBL-H5-7",
                          context="останов+продолжение (interleaved)")
