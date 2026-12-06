# verification/h7_5_gate2_pre/tests/test_tobl_h5_6_reset_semantics.py
# SAMSUNG V4 — STAGE H7.5. GATE-2 PRE. TOBL-H5-6 — RESET внутри/на
# границе батча (EVENT_ORDERING §5.7.1 строка TOBL-H5-6; §5.5; R §5).
#
# ONLY_FOR_PRE_IMPLEMENTATION_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Критерий §5.7.1: контракт §5.5 выполнен — «одинаковые допустимые
# RESET-исходы и конечные состояния». Политика glue harness
# (задокументирована в README §Политика ре-активации): ре-активация
# экземпляра после RESET (R-5) — интервенция владельца ТОЛЬКО на
# границах батчей (зеркало §5.6 п.4); внутри батча события новой
# эпохи не доставляются (NO_ACTIVE_TARGET) — ИДЕНТИЧНО в обоих
# режимах. Гарантии §6: T-2, P-5/P-6 изоляция, R-1.

import pytest

from gate2_harness.env import HarnessEnv
from gate2_harness.driver import WindowDriver
from gate2_harness import comparison as cmp
from gate2_harness import scenarios as sc

pytestmark = pytest.mark.gate2_pre


def _run_pair_batches(batches, layout, **env_kwargs):
    runs = []
    for mode in ("batch_post_pass", "interleaved"):
        env = HarnessEnv(layout=layout, **env_kwargs)
        driver = WindowDriver(env, mode=mode)
        for batch in batches:
            driver.run(batch)
        runs.append((env, driver))
    return runs[0], runs[1]


def test_tobl_h5_6_reset_inside_batch():
    """RESET внутри батча: ResetNotice — элемент потока; исход
    kind='reset' идентичен в обоих режимах; PENDING-ордер отменён по
    RESET-протоколу (причина RESET, ДО vpm.on_reset); VPM clearing
    (RESET_CLEARING без цены/PnL; якорь reset_version_anchor); события
    новой эпохи в ТОМ ЖЕ батче не доставляются (NO_ACTIVE_TARGET) —
    идентично в обоих режимах (ре-активация — только граница батча)."""
    corpus = sc.corpus_two_epochs_one_instance()
    layout = [("inst_x", "run_gate2_0001")]
    (env_a, drv_a), (env_b, drv_b) = _run_pair_batches([corpus], layout)
    # исходы: RESET-событие -> kind='reset'; события эпохи 2 -> нет
    # доставки (H3 в RESET; ре-активация — граница батча)
    records_a = drv_a.event_records
    reset_records = [r for r in records_a
                     if r["outcome"]["kind"] == "reset"]
    assert len(reset_records) == 1
    reset_record = reset_records[0]
    assert reset_record["outcome"]["reason_code"] == "OK"
    assert reset_record["outcome"]["stream_epoch_after"] == 2
    e2_codes = [r["outcome"]["reason_code"] for r in records_a
                if r["event_id"].startswith("c5-e2")]
    assert e2_codes == ["NO_ACTIVE_TARGET"] * 3, (
        f"TOBL-H5-6: события новой эпохи в батче: {e2_codes}")
    # ордер эпохи 1 отменён по RESET-протоколу
    actions = [(a["action"], a.get("reason")) for a in drv_a.book.actions]
    assert ("order_cancelled", "RESET") in actions
    # ре-активация РОВНО одна, на границе батча
    assert len(drv_a.reactivations) == 1
    assert drv_a.reactivations[0]["activated_to"] == "ACTIVE"
    # VPM: якорь новой эпохи == версии сброса (reset_version_anchor)
    rid = env_a.rids[0]
    assert env_a.vpm.epoch_floor(rid) == 2
    cmp.assert_bitwise_equal(
        cmp.full_snapshot(env_a, drv_a),
        cmp.full_snapshot(env_b, drv_b),
        tobl_id="TOBL-H5-6", context="RESET внутри батча")


def test_tobl_h5_6_reset_at_batch_boundary():
    """RESET на границе батча: батч 1 завершается RESET; батч 2 —
    события новой эпохи (после ре-активации владельцем на границе);
    полная downstream-обработка новой эпохи идентична в обоих режимах
    (final states/journals/watermarks побитово)."""
    batch1, batch2 = sc.corpus_reset_at_boundary()
    layout = [("inst_x", "run_gate2_0001")]
    (env_a, drv_a), (env_b, drv_b) = _run_pair_batches(
        [batch1, batch2], layout)
    actions = [(a["action"], a.get("reason")) for a in drv_a.book.actions]
    assert ("order_cancelled", "RESET") in actions
    # эпоха 2: события обработаны (ре-активация на границе)
    e2_codes = [r["outcome"]["reason_code"] for r in drv_a.event_records
                if r["event_id"].startswith("c6-e2")]
    assert e2_codes == ["OK", "OK"]
    rid = env_a.rids[0]
    assert env_a.vpm.epoch_floor(rid) == 2
    assert env_a.vpm.reset_version_anchor(rid) is not None
    cmp.assert_bitwise_equal(
        cmp.full_snapshot(env_a, drv_a),
        cmp.full_snapshot(env_b, drv_b),
        tobl_id="TOBL-H5-6", context="RESET на границе батча")


def test_tobl_h5_6_reset_isolation_between_instances():
    """Изоляция (P-5/P-6 [ФАКТ event_loop.py:51-56]): RESET одного
    экземпляра не повреждает и не останавливает другой; ре-активация
    per-rid; журналы/состояния второго экземпляра идентичны режимам."""
    x = [
        sc.session_start("ri-x-sess", "inst_x", "run_gate2_0001", 1),
        sc.bar_event("ri-x-bar-0", "inst_x", "run_gate2_0001", 2, 0),
        sc.bar_event("ri-x-bar-1", "inst_x", "run_gate2_0001", 3, 1),
        sc.reset_event("ri-x-reset", "inst_x", "run_gate2_0001", 4,
                       stream_epoch=1),
        sc.bar_event("ri-x-e2-bar-0", "inst_x", "run_gate2_0001", 5, 0,
                     stream_epoch=2, at_minute=9),
    ]
    y = [
        sc.session_start("ri-y-sess", "inst_y", "run_gate2_0001", 1),
        sc.bar_event("ri-y-bar-0", "inst_y", "run_gate2_0001", 2, 0),
        sc.bar_event("ri-y-bar-1", "inst_y", "run_gate2_0001", 3, 1),
        sc.bar_event("ri-y-bar-2", "inst_y", "run_gate2_0001", 4, 2),
    ]
    corpus = [x[0], y[0], x[1], y[1], x[2], y[2], x[3], y[3], x[4]]
    layout = [("inst_x", "run_gate2_0001"), ("inst_y", "run_gate2_0001")]
    (env_a, drv_a), (env_b, drv_b) = _run_pair_batches([corpus], layout)
    rid_x, rid_y = env_a.rids
    # x сброшен и ре-активирован; y продолжает без сброса
    assert len(drv_a.reactivations) == 1
    assert drv_a.reactivations[0]["runtime_instance_id"] == rid_x
    assert env_a.vpm.epoch_floor(rid_x) == 2
    # y без RESET: floor == текущая эпоха потока (1), якоря сброса нет
    assert env_a.vpm.epoch_floor(rid_y) == 1
    assert env_a.vpm.reset_version_anchor(rid_y) is None
    # y: события обработаны до конца батча (изоляция)
    y_codes = [r["outcome"]["reason_code"] for r in drv_a.event_records
               if r["event_id"].startswith("ri-y")]
    assert y_codes == ["OK"] * 4, (
        f"TOBL-H5-6: изоляция нарушена: {y_codes}")
    cmp.assert_bitwise_equal(
        cmp.full_snapshot(env_a, drv_a),
        cmp.full_snapshot(env_b, drv_b),
        tobl_id="TOBL-H5-6", context="изоляция RESET по экземплярам")


def test_tobl_h5_6_reset_pending_order_cancelled_before_on_reset():
    """Порядок RESET-протокола (R §5): отмена PENDING-ордера
    выполняется ДО vpm.on_reset — в watermark-трассировке on_reset
    идёт ПОСЛЕ order_cancelled; fill-фаза на reset-событии не
    выполняется (ни fill_created, ни EXECUTION_WINDOW_EXPIRED)."""
    corpus = sc.corpus_window_reset_next()
    layout = [("inst_x", "run_gate2_0001")]
    (env_a, drv_a), (env_b, drv_b) = _run_pair_batches([corpus], layout)
    actions = [a["action"] for a in drv_a.book.actions]
    assert "order_created" in actions
    # РОВНО одна отмена — по RESET-протоколу (не EXECUTION_WINDOW_EXPIRED)
    assert "order_cancelled" in actions
    cancel_actions = [a for a in drv_a.book.actions
                      if a["action"] == "order_cancelled"]
    assert len(cancel_actions) == 1
    assert cancel_actions[0]["reason"] == "RESET"
    assert "fill_created" not in actions
    assert "execution_blocked" not in actions
    # on_reset в трассировке присутствует
    ops = [w["op"] for w in drv_a.wm_trace]
    assert "on_reset" in ops
    assert "apply" not in ops
    cmp.assert_bitwise_equal(
        cmp.full_snapshot(env_a, drv_a),
        cmp.full_snapshot(env_b, drv_b),
        tobl_id="TOBL-H5-6", context="RESET-протокол: cancel до on_reset")


def test_tobl_h5_6_vpm_reset_clearing_state():
    """RESET-очистка VPM (PD-11): позиция OPEN (после fill) очищена;
    RESET_CLEARING-переход БЕЗ цены/комиссии перехода (price None);
    позиция FLAT после on_reset; watermark контракты не ослаблены."""
    inst, run = "inst_x", "run_gate2_0001"
    batch1 = [
        sc.session_start("rc-sess", inst, run, 1),
        sc.bar_event("rc-bar-0", inst, run, 2, 0),
        sc.bar_event("rc-bar-1", inst, run, 3, 1),   # S: ордер
        sc.bar_event("rc-bar-2", inst, run, 4, 2),   # T: fill -> OPEN
        sc.reset_event("rc-reset", inst, run, 5, stream_epoch=1),
    ]
    batch2 = [
        sc.bar_event("rc-e2-bar-0", inst, run, 1, 0, stream_epoch=2,
                     at_minute=9),   # свежая нумерация после reinit (R-5)
    ]
    layout = [(inst, run)]
    (env_a, drv_a), (env_b, drv_b) = _run_pair_batches(
        [batch1, batch2], layout)
    rid = env_a.rids[0]
    view = env_a.vpm.position_view(rid)
    assert view.status == "FLAT", (
        f"TOBL-H5-6: позиция не очищена RESET'ом: {view.status}")
    # RESET_CLEARING-переход в PJ (без цены: price None)
    clearing = [record for record in env_a.vpm.journal.all_records()
                if record.get("kind") == "transition"
                and record.get("payload", {}).get("transition_kind")
                == "RESET_CLEARING"]
    assert clearing, "TOBL-H5-6: RESET_CLEARING переход отсутствует"
    assert clearing[0]["payload"].get("execution_price_sha256") is None
    # OPENED был до RESET (позиция открывалась филлом)
    opened = [record for record in env_a.vpm.journal.all_records()
              if record.get("kind") == "transition"
              and record.get("payload", {}).get("transition_kind")
              == "OPENED"]
    assert opened
    cmp.assert_bitwise_equal(
        cmp.snapshot_env(env_a), cmp.snapshot_env(env_b),
        tobl_id="TOBL-H5-6", context="RESET_CLEARING")


def test_tobl_h5_6_h5_guarantees_and_r1():
    """Гарантии H5 в H5-6: P-7 на reset-корпусах; R-1-зеркало (повтор
    на свежем окружении воспроизводит побитово)."""
    from gate2_harness.obligations import (
        check_p7_exactly_one_outcome,
        check_r1_fresh_replay,
    )
    corpus = sc.corpus_two_epochs_one_instance()
    layout = [("inst_x", "run_gate2_0001")]
    (env_a, drv_a), (env_b, drv_b) = _run_pair_batches([corpus], layout)
    check_p7_exactly_one_outcome(drv_a, corpus, tobl_id="TOBL-H5-6")
    check_p7_exactly_one_outcome(drv_b, corpus, tobl_id="TOBL-H5-6")

    def make_run():
        env = HarnessEnv(layout=layout)
        drv = WindowDriver(env, mode="interleaved")
        batch1, batch2 = sc.corpus_reset_at_boundary()
        drv.run(batch1)
        drv.run(batch2)
        return cmp.snapshot_env(env)

    check_r1_fresh_replay(make_run, tobl_id="TOBL-H5-6",
                          context="RESET-граница (interleaved)")
