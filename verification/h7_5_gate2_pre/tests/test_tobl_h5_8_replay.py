# verification/h7_5_gate2_pre/tests/test_tobl_h5_8_replay.py
# SAMSUNG V4 — STAGE H7.5. GATE-2 PRE. TOBL-H5-8 (PHASE 1.1) —
# детерминированный replay (EVENT_ORDERING §5.7.1 строка TOBL-H5-8).
#
# ONLY_FOR_PRE_IMPLEMENTATION_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Критерий §5.7.1: повтор singleton-последовательности на идентичных
# начальных состояниях воспроизводит конечное состояние run(batch) —
# побитовая идентичность журналов всех проверяемых принятых слоёв
# (кроме не-identity меток), результатов событий, watermark и
# позиционных переходов. Гарантии §6: T-1, P-7, R-1 (прямо — сам
# TOBL является повтором), T-2, P-8.

import pytest

from gate2_harness.env import HarnessEnv
from gate2_harness.driver import WindowDriver
from gate2_harness import comparison as cmp
from gate2_harness import scenarios as sc

pytestmark = pytest.mark.gate2_pre

CORPORA = (
    ("singleton", sc.corpus_singleton,
     [("inst_x", "run_gate2_0001")]),
    ("сквозной смешанный (2 экземпляра, тик, RESET, эпоха 2)",
     sc.corpus_full_mixed,
     [("inst_x", "run_gate2_0001"), ("inst_y", "run_gate2_0001")]),
    ("окно: S -> tick -> T", sc.corpus_window_tick_cancel,
     [("inst_x", "run_gate2_0001")]),
)


def _interleaved_run(corpus, layout):
    env = HarnessEnv(layout=layout)
    driver = WindowDriver(env, mode="interleaved")
    driver.run(corpus)
    return env, driver


def _batch_run(corpus, layout):
    env = HarnessEnv(layout=layout)
    driver = WindowDriver(env, mode="batch_post_pass")
    driver.run(corpus)
    return env, driver


@pytest.mark.parametrize(
    "name,corpus_builder,layout", CORPORA, ids=[row[0] for row in CORPORA])
def test_tobl_h5_8_replay_reproduces_final_state(name, corpus_builder,
                                                 layout):
    """Повтор singleton-последовательности на идентичных начальных
    состояниях: РОВНО два независимых interleaved-прогона дают
    побитово идентичные конечные состояния (журналы всех слоёв,
    watermark'ы, книга ордеров, H.3-эволюция)."""
    corpus = corpus_builder()
    env_r1, drv_r1 = _interleaved_run(corpus, layout)
    env_r2, drv_r2 = _interleaved_run(corpus, layout)
    snap1 = cmp.full_snapshot(env_r1, drv_r1)
    snap2 = cmp.full_snapshot(env_r2, drv_r2)
    cmp.assert_bitwise_equal(snap1, snap2, tobl_id="TOBL-H5-8",
                             context=f"replay №2 vs №1 ({name})")


@pytest.mark.parametrize(
    "name,corpus_builder,layout", CORPORA, ids=[row[0] for row in CORPORA])
def test_tobl_h5_8_replay_matches_run_batch_baseline(
        name, corpus_builder, layout):
    """Replay singleton-последовательности == run(batch)-базлайну
    (побитово; включая запрошенные критерием позиции: watermark и
    позиционные переходы — часть полного snapshot)."""
    corpus = corpus_builder()
    env_r, drv_r = _interleaved_run(corpus, layout)
    env_b, drv_b = _batch_run(corpus, layout)
    cmp.assert_bitwise_equal(
        cmp.full_snapshot(env_r, drv_r),
        cmp.full_snapshot(env_b, drv_b),
        tobl_id="TOBL-H5-8",
        context=f"replay vs run(batch) ({name})")


def test_tobl_h5_8_watermark_trace_replayed_bitwise():
    """Запрошенная критерием позиция отдельно: watermark-трассировка
    (confirmed/applied до/после каждой операции apply/advance/
    on_reset) побитово идентична в replay и в базлайне."""
    corpus = sc.corpus_full_mixed()
    layout = [("inst_x", "run_gate2_0001"), ("inst_y", "run_gate2_0001")]
    env_r1, drv_r1 = _interleaved_run(corpus, layout)
    env_r2, drv_r2 = _interleaved_run(corpus, layout)
    env_b, drv_b = _batch_run(corpus, layout)
    trace_r1 = cmp.snapshot_driver(drv_r1)["wm_trace"]
    trace_r2 = cmp.snapshot_driver(drv_r2)["wm_trace"]
    trace_b = cmp.snapshot_driver(drv_b)["wm_trace"]
    assert trace_r1 == trace_r2 == trace_b, (
        "TOBL-H5-8: watermark-трассировка не воспроизведена; "
        f"{cmp.diff_snapshot(trace_r1, trace_b)[:8]}")
    # фактическая полнота: трасса содержит apply/advance/on_reset
    ops = {entry["op"] for entry in trace_r1}
    assert {"advance", "apply", "on_reset"} <= ops, (
        f"TOBL-H5-8: трассировка неполна: {sorted(ops)}")
    # applied/confirmed в конечных watermarks
    wm = cmp.snapshot_env(env_r1)["watermarks"]
    assert any(entry["applied"] is not None
               for entry in wm.values())


def test_tobl_h5_8_position_transitions_replayed_bitwise():
    """Позиционные переходы (PositionJournal) побитово идентичны в
    replay и базлайне; непрерывность PJ сохранена в обоих."""
    corpus = sc.corpus_window_fill()
    layout = [("inst_x", "run_gate2_0001")]
    env_r1, drv_r1 = _interleaved_run(corpus, layout)
    env_r2, drv_r2 = _interleaved_run(corpus, layout)
    env_b, drv_b = _batch_run(corpus, layout)
    pos_r1 = cmp.snapshot_env(env_r1)["h7_3_1"]
    pos_r2 = cmp.snapshot_env(env_r2)["h7_3_1"]
    pos_b = cmp.snapshot_env(env_b)["h7_3_1"]
    assert pos_r1["journal"] == pos_r2["journal"] == pos_b["journal"]
    assert pos_r1["journal_digest"] == pos_b["journal_digest"]
    assert pos_r1["continuity_ok"] and pos_b["continuity_ok"]


def test_tobl_h5_8_event_results_replayed_bitwise():
    """Результаты событий (DispatchOutcome + DecisionResult) побитово
    идентичны в replay и базлайне."""
    corpus = sc.corpus_full_mixed()
    layout = [("inst_x", "run_gate2_0001"), ("inst_y", "run_gate2_0001")]
    env_r, drv_r = _interleaved_run(corpus, layout)
    env_b, drv_b = _batch_run(corpus, layout)
    outcomes_r = [r["outcome"] for r in drv_r.event_records]
    outcomes_b = [r["outcome"] for r in drv_b.event_records]
    assert outcomes_r == outcomes_b
    decisions_r = [r["decision"] for r in drv_r.event_records]
    decisions_b = [r["decision"] for r in drv_b.event_records]
    assert decisions_r == decisions_b


def test_tobl_h5_8_h5_guarantees():
    """Гарантии H5 в H5-8: T-1 (порядок == merge в replay), P-7,
    P-8 (батч-атомарность базлайна), T-2 (отказные ветки в replay)."""
    from gate2_harness.obligations import (
        check_p7_exactly_one_outcome,
        check_p8_batch_atomicity,
        check_t1_dispatch_order,
    )
    corpus = sc.corpus_full_mixed()
    layout = [("inst_x", "run_gate2_0001"), ("inst_y", "run_gate2_0001")]
    env_r, drv_r = _interleaved_run(corpus, layout)
    env_b, drv_b = _batch_run(corpus, layout)
    check_t1_dispatch_order(env_r, drv_r, corpus, tobl_id="TOBL-H5-8")
    check_p7_exactly_one_outcome(drv_r, corpus, tobl_id="TOBL-H5-8")
    check_p7_exactly_one_outcome(drv_b, corpus, tobl_id="TOBL-H5-8")
    check_p8_batch_atomicity(drv_b, corpus, tobl_id="TOBL-H5-8",
                             expected_failed=2)   # e2-события in-batch

    # T-2: отказные ветки воспроизводимы replay'ем
    failure = sc.corpus_failure_branches()
    env_f1, drv_f1 = _interleaved_run(failure, [("inst_x",
                                                 "run_gate2_0001")])
    env_f2, drv_f2 = _interleaved_run(failure, [("inst_x",
                                                 "run_gate2_0001")])
    assert ([r["outcome"] for r in drv_f1.event_records] ==
            [r["outcome"] for r in drv_f2.event_records])
    cmp.assert_bitwise_equal(cmp.snapshot_env(env_f1),
                             cmp.snapshot_env(env_f2),
                             tobl_id="TOBL-H5-8",
                             context="T-2 отказные ветки в replay")
