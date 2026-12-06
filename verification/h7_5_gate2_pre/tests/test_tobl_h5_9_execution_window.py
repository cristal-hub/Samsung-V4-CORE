# verification/h7_5_gate2_pre/tests/test_tobl_h5_9_execution_window.py
# SAMSUNG V4 — STAGE H7.5. GATE-2 PRE. TOBL-H5-9 (PHASE 1.2; пере-
# скоуплен PHASE 1.7) — эквивалентность политики ОКНА ИСПОЛНЕНИЯ
# ED-27 (EVENT_ORDERING §5.7.1 строка TOBL-H5-9; §3.1.1; §1.2-§1.4;
# E-T23 (a)-(g)).
#
# ONLY_FOR_PRE_IMPLEMENTATION_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Критерий §5.7.1: fill-before-advance + cancel-before-advance ведут
# себя ИДЕНТИЧНО в run(batch)-post-pass (последовательный проход по
# парам align() в merge-порядке: разрешение окна каждого события ДО
# его advance) и в interleaved run([e]); watermark-трассировки §3.1.1
# и журналы VPM (PJ) побитово равны на корпусах: (i) S→T соседние;
# (ii) S→тик→T (cancel-ветка); (iii) S→несколько accepted→T;
# (iv) RESET следующим событием; (v) multi-instance интерливинг.
# EJ-журналы НЕ требуются — harness-драйвер фиксирует исходы окна вне
# H7.5 (§5.7.1). Драйвер использует РОВНО публичные вызовы VPM:
# apply()/advance()/on_reset()/confirmed_watermark() (+ публичные
# applied_watermark/is_applied/transition_for/position_view).
# H7.5 ExecutionEngine и ExecutionJournal отсутствуют.

import pytest

from gate2_harness.env import HarnessEnv
from gate2_harness.driver import (
    WindowDriver,
    HarnessProtocolViolation,
    STATUS_FROZEN,
    CANCEL_WINDOW_EXPIRED,
    CANCEL_RESET,
)
from gate2_harness import comparison as cmp
from gate2_harness import scenarios as sc

pytestmark = pytest.mark.gate2_pre

LAYOUT_X = [("inst_x", "run_gate2_0001")]
LAYOUT_XY = [("inst_x", "run_gate2_0001"), ("inst_y", "run_gate2_0001")]


def _run_pair(corpus, layout, **driver_kwargs):
    runs = []
    for mode in ("batch_post_pass", "interleaved"):
        env = HarnessEnv(layout=layout)
        driver = WindowDriver(env, mode=mode, **driver_kwargs)
        driver.run(corpus)
        runs.append((env, driver))
    return runs[0], runs[1]


def _actions(driver):
    return [entry["action"] for entry in driver.book.actions]


# --- (i) S -> T соседние: fill-before-advance --------------------------------

def test_tobl_h5_9_a_fill_before_advance_adjacent():
    """(a) S→T соседние: следующее accepted-событие квалифицирует
    ордер; fill+apply выполняются ДО advance(T); applied_watermark ==
    S-якорь после apply; confirmed двигается РОВНО один раз (шаг 7)."""
    corpus = sc.corpus_window_fill()
    (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, LAYOUT_X)
    actions = _actions(drv_a)
    assert actions == ["order_created", "fill_created", "fill_applied",
                       "order_not_created", "order_not_created"], (
        f"TOBL-H5-9(a): {actions}")
    # порядок: apply ДО advance(T) — wm-трассировка
    trace = drv_a.wm_trace
    ops = [(entry["op"], entry["event_id"]) for entry in trace]
    assert ("apply", "wf-bar-2") in ops
    apply_index = [i for i, entry in enumerate(trace)
                   if entry["op"] == "apply"][0]
    advance_of_t = [i for i, entry in enumerate(trace)
                    if entry["op"] == "advance"
                    and entry["event_id"] == "wf-bar-2"][0]
    assert apply_index < advance_of_t, (
        "TOBL-H5-9(a): apply выполнен ПОСЛЕ advance(T) — INV-4 нарушен")
    # confirmed до apply == S-якорю; applied после apply == S-якорю
    apply_entry = trace[apply_index]
    assert apply_entry["confirmed_before"] == [1, 4]   # S: bar-1, sv 4
    assert apply_entry["applied_after"] == [1, 4]
    assert apply_entry["confirmed_after"] == [1, 4]    # advance ещё НЕ был
    # переход в PJ: OPENED с якорями T
    transitions = [record for record in env_a.vpm.journal.all_records()
                   if record.get("kind") == "transition"]
    opened = [record for record in transitions
              if record["payload"]["transition_kind"] == "OPENED"]
    assert opened and opened[0]["payload"]["execution_price_sha256"]
    # побитовое равенство двух режимов (wm-трассы + PJ + книга)
    cmp.assert_bitwise_equal(
        cmp.full_snapshot(env_a, drv_a),
        cmp.full_snapshot(env_b, drv_b),
        tobl_id="TOBL-H5-9", context="(a) S->T соседние")


def test_tobl_h5_9_a_watermark_trace_bitwise():
    """(a) Полная watermark-трассировка §3.1.1 побитово равна в обоих
    режимах (инвариант трассировки: между шагами 0 и 7 confirmed
    неизменен; сдвиг confirmed — ровно один; сдвиг applied — ровно
    один, в apply)."""
    corpus = sc.corpus_window_fill()
    (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, LAYOUT_X)
    trace_a = cmp.snapshot_driver(drv_a)["wm_trace"]
    trace_b = cmp.snapshot_driver(drv_b)["wm_trace"]
    assert trace_a == trace_b, (
        f"TOBL-H5-9(a): трассировка различается: "
        f"{cmp.diff_snapshot(trace_a, trace_b)[:8]}")


# --- (ii) S -> tick -> T: cancel-before-advance -------------------------------

def test_tobl_h5_9_b_cancel_before_advance_on_tick():
    """(b) S→тик→T: следующее accepted-событие (тик) НЕ квалифицирует;
    cancel-before-advance с причиной EXECUTION_WINDOW_EXPIRED ДО
    advance(тика); поздний T не исполняет старый ордер (новый ордер
    создаётся на T)."""
    corpus = sc.corpus_window_tick_cancel()
    (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, LAYOUT_X)
    actions = _actions(drv_a)
    assert actions == ["order_created", "order_cancelled",
                       "order_created", "order_cancelled"], (
        f"TOBL-H5-9(b): {actions}")
    cancels = [entry for entry in drv_a.book.actions
               if entry["action"] == "order_cancelled"]
    assert cancels[0]["reason"] == CANCEL_WINDOW_EXPIRED
    assert cancels[0]["by_event_id"] == "wt-tick-0"
    assert cancels[0]["before_advance"] is True
    # cancel ДО advance(тика): в wm-трассе нет apply; advance тика
    # подтверждает событие (PD-20), окно закрыто штатно
    ops = [(entry["op"], entry["event_id"]) for entry in drv_a.wm_trace]
    assert not any(op == "apply" for op, _ in ops)
    assert ("advance", "wt-tick-0") in ops
    # поздний T не исполнил старый ордер: РОВНО 2 ордера, старый
    # CANCELLED, второй отменён на sess-end (не филл)
    orders = drv_a.book.orders
    assert len(orders) == 2
    assert orders[0]["status"] == "CANCELLED"
    assert orders[1]["status"] == "CANCELLED"
    assert not any(action == "fill_created" for action in actions)
    cmp.assert_bitwise_equal(
        cmp.full_snapshot(env_a, drv_a),
        cmp.full_snapshot(env_b, drv_b),
        tobl_id="TOBL-H5-9", context="(b) S->тик->T")


# --- (iii) S -> U1 -> U2 -> T: отмена на первом следующем ---------------------

def test_tobl_h5_9_c_order_cancelled_at_first_next_accepted():
    """(c) S→U1→U2→T: ордер отменён НА ПЕРВОМ следующем accepted-
    событии (U1); позднее T не может исполнить старый ордер; T
    создаёт НОВЫЙ ордер (позиция FLAT)."""
    corpus = sc.corpus_window_two_intermediate()
    (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, LAYOUT_X)
    actions = _actions(drv_a)
    assert actions == ["order_created", "order_cancelled",
                       "order_created", "order_cancelled"], (
        f"TOBL-H5-9(c): {actions}")
    cancels = [entry for entry in drv_a.book.actions
               if entry["action"] == "order_cancelled"]
    assert cancels[0]["by_event_id"] == "wu-tick-1"   # РОВНО U1
    assert cancels[0]["reason"] == CANCEL_WINDOW_EXPIRED
    # старый ордер CANCELLED; T не исполняет его (нет fill)
    assert drv_a.book.orders[0]["status"] == "CANCELLED"
    assert "fill_created" not in actions
    cmp.assert_bitwise_equal(
        cmp.full_snapshot(env_a, drv_a),
        cmp.full_snapshot(env_b, drv_b),
        tobl_id="TOBL-H5-9", context="(c) S->U1->U2->T")


# --- (iv) RESET следующим событием --------------------------------------------

def test_tobl_h5_9_d_reset_as_next_event():
    """(d) RESET следующим событием: правильный порядок RESET и
    обработки окна — PENDING-ордер отменён по RESET-протоколу ДО
    vpm.on_reset; НИКАКОГО cancel(EXECUTION_WINDOW_EXPIRED) и НИКАКОГО
    fill; post-reset обработка (после границы батча) идентична."""
    batch1, batch2 = sc.corpus_reset_at_boundary()
    runs = []
    for mode in ("batch_post_pass", "interleaved"):
        env = HarnessEnv(layout=LAYOUT_X)
        driver = WindowDriver(env, mode=mode)
        driver.run(batch1)
        driver.run(batch2)
        runs.append((env, driver))
    (env_a, drv_a), (env_b, drv_b) = runs
    actions = _actions(drv_a)
    assert ("order_cancelled", CANCEL_RESET) in [
        (a["action"], a.get("reason")) for a in drv_a.book.actions]
    cancels = [a for a in drv_a.book.actions
               if a["action"] == "order_cancelled"]
    assert len(cancels) == 1 and cancels[0]["reason"] == CANCEL_RESET
    assert "fill_created" not in actions
    # окно НЕ закрывается RESET'ом как EXECUTION_WINDOW_EXPIRED (окно
    # потребляется ТОЛЬКО accepted-событиями; RESET — свой протокол)
    ops = [entry["op"] for entry in drv_a.wm_trace]
    assert "on_reset" in ops and "apply" not in ops
    cmp.assert_bitwise_equal(
        cmp.full_snapshot(env_a, drv_a),
        cmp.full_snapshot(env_b, drv_b),
        tobl_id="TOBL-H5-9", context="(d) RESET следующим событием")


# --- (v) multi-instance интерливинг --------------------------------------------

def test_tobl_h5_9_e_multi_instance_interleaving():
    """(e) Multi-instance: изоляция экземпляров и правильное поведение
    каждого watermark: fill экземпляра x не затрагивает ордер/watermark
    y; confirmed/applied per-rid; PJ/книга побитово равны режимам."""
    corpus = sc.corpus_window_multi_instance()
    (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, LAYOUT_XY)
    actions = _actions(drv_a)
    # каждый экземпляр: ордер -> филл; свои not_created при OPEN
    assert actions.count("order_created") == 2
    assert actions.count("fill_created") == 2
    assert actions.count("fill_applied") == 2
    rid_x, rid_y = env_a.rids
    wm_a = cmp.snapshot_env(env_a)["watermarks"]
    assert wm_a[rid_x]["applied"] is not None
    assert wm_a[rid_y]["applied"] is not None
    # изоляция applied-якорей: якорь филла x == S-якорь x
    trace_x = [entry for entry in drv_a.wm_trace
               if entry["runtime_instance_id"] == rid_x
               and entry["op"] == "apply"][0]
    trace_y = [entry for entry in drv_a.wm_trace
               if entry["runtime_instance_id"] == rid_y
               and entry["op"] == "apply"][0]
    assert trace_x["applied_after"] == [1, 4]
    assert trace_y["applied_after"] == [1, 4]
    cmp.assert_bitwise_equal(
        cmp.full_snapshot(env_a, drv_a),
        cmp.full_snapshot(env_b, drv_b),
        tobl_id="TOBL-H5-9", context="(e) multi-instance интерливинг")


# --- (F) Нарушение окна: PENDING пережил advance -> execution_blocked ----------

def test_tobl_h5_9_f_window_violation_fail_closed():
    """(F) Негатив: PENDING-ордер, переживший advance, НЕ
    ретроспективно превращается в CANCELLED или FILLED; требуется
    fail-closed execution_blocked. Дефект glue воспроизводится ЯВНО и
    ИДЕНТИЧНО в обоих режимах (advance-до-окна); попытка apply(S)
    после advance отклоняется РЕАЛЬНЫМ guard 3 VPM
    (PositionStateError; protocol_violation в PJ); ордер заморожен
    PENDING; никаких скрытых починок."""
    corpus = sc.corpus_window_violation()
    (env_a, drv_a), (env_b, drv_b) = _run_pair(
        corpus, LAYOUT_X, violation_injection=True,
        advance_before_window=True)
    actions = _actions(drv_a)
    assert "execution_blocked" in actions
    assert "fill_created" not in actions
    assert "fill_applied" not in actions
    # НИКАКОЙ ретроспективной отмены (причина EXECUTION_WINDOW_EXPIRED
    # для замороженного ордера отсутствует)
    cancels = [a for a in drv_a.book.actions
               if a["action"] == "order_cancelled"]
    assert not cancels, (
        f"TOBL-H5-9(F): ретроспективная отмена: {cancels}")
    blocked = [a for a in drv_a.book.actions
               if a["action"] == "execution_blocked"][0]
    assert blocked["reason"] == "PROTOCOL_VIOLATION"
    assert blocked["confirmed_watermark"] != blocked["signal_anchors"][
        "stream_epoch"] and blocked["confirmed_watermark"] is not None
    # попытка apply отклонена РЕАЛЬНЫМ VPM guard 3
    rejections = [a for a in drv_a.book.actions
                  if a["action"] == "apply_rejected_after_advance"]
    assert len(rejections) == 1
    assert rejections[0]["error_class"] == "PositionStateError"
    # ордер заморожен (PENDING по автомату; FROZEN-карантин драйвера)
    assert drv_a.book.orders[0]["status"] == STATUS_FROZEN
    assert drv_a.fail_closed is True
    assert drv_a.blocked_rids == [env_a.rids[0]]
    # applied watermark не сдвинулся отклонённым apply; PJ содержит
    # protocol_violation (реальная журнальная запись VPM)
    applied = env_a.vpm.applied_watermark(env_a.rids[0])
    assert applied is None
    violation_records = [record for record
                         in env_a.vpm.journal.all_records()
                         if record.get("kind") == "protocol_violation"]
    assert violation_records, (
        "TOBL-H5-9(F): protocol_violation в PJ отсутствует")
    # карантин: последующие решения не создают ордеров
    assert "order_creation_blocked" in actions
    cmp.assert_bitwise_equal(
        cmp.full_snapshot(env_a, drv_a),
        cmp.full_snapshot(env_b, drv_b),
        tobl_id="TOBL-H5-9", context="(F) нарушение окна (fail-closed)")


# --- ED-28-негативы: скоуп окна per rid ----------------------------------------

def test_tobl_h5_9_g_window_scope_per_rid_no_second_outstanding():
    """(g) скоуп окна per rid (ED-28): при живом PENDING-ордере rid
    ВТОРОЙ outstanding-ордер не создаётся (order_not_created /
    карантин ED-28 в драйвере; ≤1 outstanding на rid в любой момент)."""
    # поток: bar-1 создаёт ордер O1 (PENDING), bar-2 — квалифицирующий
    # T, НО перед этим sess-end не приходит; второй ордер создаётся
    # ТОЛЬКО после разрешения O1 — проверяем инвариант драйвера
    # напрямую: ни в одном корпусе нет >1 PENDING на rid
    corpora = (sc.corpus_window_fill(), sc.corpus_window_tick_cancel(),
               sc.corpus_window_two_intermediate(),
               sc.corpus_full_mixed())
    layouts = (LAYOUT_X, LAYOUT_X, LAYOUT_X, LAYOUT_XY)
    for corpus, layout in zip(corpora, layouts):
        for mode in ("batch_post_pass", "interleaved"):
            env = HarnessEnv(layout=layout)
            driver = WindowDriver(env, mode=mode)
            driver.run(corpus)
            for rid in env.rids:
                pending = [order for order in driver.book.orders
                           if order["runtime_instance_id"] == rid
                           and order["status"] == "PENDING"]
                assert len(pending) <= 1, (
                    f"TOBL-H5-9(g): >1 PENDING на rid {rid} "
                    f"({mode})")


def test_tobl_h5_9_pd20_no_watermark_weakening():
    """PD-20 не ослаблен: КАЖДОЕ accepted-событие подтверждено РОВНО
    одним advance; подтверждённые watermark'ы равны
    (E.epoch, E.state_version_after) РОВНО; подтверждения идут ПОСЛЕ
    разрешения окна (fill/cancel — до advance)."""
    for corpus, layout in ((sc.corpus_window_fill(), LAYOUT_X),
                           (sc.corpus_window_tick_cancel(), LAYOUT_X),
                           (sc.corpus_window_multi_instance(), LAYOUT_XY)):
        (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, layout)
        for driver, mode in ((drv_a, "batch"), (drv_b, "inter")):
            accepted = [r for r in driver.event_records
                        if r["outcome"]["accepted"]
                        and r["outcome"]["kind"] == "event"]
            advances = [entry for entry in driver.wm_trace
                        if entry["op"] == "advance"]
            assert len(advances) == len(accepted), (
                f"TOBL-H5-9/PD-20 ({mode}): advance'ов "
                f"{len(advances)} для {len(accepted)} accepted-событий")
            for entry in advances:
                record = next(r for r in driver.event_records
                              if r["event_id"] == entry["event_id"]
                              and r["outcome"]["accepted"])
                assert entry["confirmed_after"] == [
                    record["outcome"]["stream_epoch_after"],
                    record["outcome"]["state_version_after"]]


def test_tobl_h5_9_h5_guarantees_and_r1():
    """Гарантии H5 в H5-9: T-1 (порядок), P-7, R-1-зеркало (окно
    воспроизводимо побитово), T-2 (отказные ветки — H5-5)."""
    from gate2_harness.obligations import (
        check_p7_exactly_one_outcome,
        check_r1_fresh_replay,
        check_t1_dispatch_order,
    )
    corpus = sc.corpus_window_multi_instance()
    (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, LAYOUT_XY)
    check_t1_dispatch_order(env_a, drv_a, corpus, tobl_id="TOBL-H5-9")
    check_t1_dispatch_order(env_b, drv_b, corpus, tobl_id="TOBL-H5-9")
    check_p7_exactly_one_outcome(drv_a, corpus, tobl_id="TOBL-H5-9")
    check_p7_exactly_one_outcome(drv_b, corpus, tobl_id="TOBL-H5-9")

    def make_run():
        env = HarnessEnv(layout=LAYOUT_X)
        driver = WindowDriver(env, mode="interleaved")
        driver.run(sc.corpus_window_tick_cancel())
        return cmp.full_snapshot(env, driver)

    check_r1_fresh_replay(make_run, tobl_id="TOBL-H5-9",
                          context="окно ED-27 (interleaved)")
