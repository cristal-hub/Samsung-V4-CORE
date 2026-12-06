# verification/h7_5_gate2_pre/tests/test_tobl_h5_3_h6_equivalence.py
# SAMSUNG V4 — STAGE H7.5. GATE-2 PRE. TOBL-H5-3 — эквивалентность H.6
# (EVENT_ORDERING §5.7.1 строка TOBL-H5-3).
#
# ONLY_FOR_PRE_IMPLEMENTATION_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Критерий §5.7.1: DecisionResult; результаты align/build_input;
# соответствующие журнальные записи H.6; позиционные привязки событий
# и решений — побитово равны в обоих режимах.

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
def test_tobl_h5_3_decision_results_bitwise(name, corpus_builder, layout):
    """DecisionResult (полный as_dict) побитово равен per-событие;
    включает диагностические исходы (NO_DECISION, cadence_not_selected
    через журнал)."""
    corpus = corpus_builder()
    (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, layout)
    decisions_a = [record["decision"]
                   for record in drv_a.event_records]
    decisions_b = [record["decision"]
                   for record in drv_b.event_records]
    assert decisions_a == decisions_b, (
        "TOBL-H5-3: DecisionResult не равны побитово; расхождения: "
        f"{cmp.diff_snapshot(decisions_a, decisions_b)[:8]}")


@pytest.mark.parametrize(
    "name,corpus_builder,layout", CORPORA, ids=[row[0] for row in CORPORA])
def test_tobl_h5_3_align_build_input_bitwise(name, corpus_builder, layout):
    """Результаты align (пары 1:1) и build_input (DecisionInput.as_dict)
    побитово равны; пары align покрывают РОВНО батч 1:1 (P-21)."""
    corpus = corpus_builder()
    (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, layout)
    inputs_a = [record["decision_input"] for record in drv_a.event_records]
    inputs_b = [record["decision_input"] for record in drv_b.event_records]
    assert len(inputs_a) == len(inputs_b) == len(corpus)
    assert inputs_a == inputs_b, (
        "TOBL-H5-3: DecisionInput (align/build_input) не равны побитово; "
        f"расхождения: {cmp.diff_snapshot(inputs_a, inputs_b)[:8]}")
    # позиционные привязки: каждая пара (event_id, state_version_after)
    # согласована между input'ом и исходом доставки [ФАКТ P-20]
    for record in drv_a.event_records:
        di = record["decision_input"]
        if di is None:
            continue
        assert di["event_id"] == record["event_id"]
        assert di["state_version_after"] == \
            record["outcome"]["state_version_after"]


@pytest.mark.parametrize(
    "name,corpus_builder,layout", CORPORA, ids=[row[0] for row in CORPORA])
def test_tobl_h5_3_h6_journal_bitwise(name, corpus_builder, layout):
    """Append-only журнал H.6 (decision/delivery_failure/cadence-записи)
    побитово равен (processing_timestamp отсутствует в DecisionJournal
    [ФАКТ decision_journal.py] — исключений сравнения нет)."""
    corpus = corpus_builder()
    (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, layout)
    h6_a = cmp.snapshot_env(env_a)["h6"]
    h6_b = cmp.snapshot_env(env_b)["h6"]
    assert h6_a["journal"] == h6_b["journal"], (
        "TOBL-H5-3: журнал H.6 не равен побитово; расхождения: "
        f"{cmp.diff_snapshot(h6_a['journal'], h6_b['journal'])[:8]}")
    assert h6_a["journal_digest"] == h6_b["journal_digest"]
    assert h6_a["state"] == h6_b["state"]
    # фактическое содержание: журнал НЕ пуст; записи решений несут
    # закрытую таксономию в kind [ФАКТ decision_journal.py:46]; полные
    # результаты решений вложены в result
    kinds = sorted({record.get("kind") for record in h6_a["journal"]})
    assert "ENTRY_CANDIDATE" in kinds, (
        f"TOBL-H5-3: журнал без ENTRY_CANDIDATE: {kinds}")
    decisions = [record for record in h6_a["journal"]
                 if record.get("result") is not None]
    assert decisions, "TOBL-H5-3: журнал без полных результатов решений"


@pytest.mark.parametrize(
    "name,corpus_builder,layout", CORPORA, ids=[row[0] for row in CORPORA])
def test_tobl_h5_3_event_decision_binding(name, corpus_builder, layout):
    """Позиционные привязки событий и решений: каждое решение
    привязано к своему (event_id, sequence_number, state_version_after)
    в merge-порядке; привязки идентичны в обоих режимах."""
    corpus = corpus_builder()
    (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, layout)
    def bindings(drv):
        return [(record["event_id"], record["sequence_number"],
                 (record["decision"] or {}).get("decision_sha256"),
                 (record["decision"] or {}).get("decision"))
                for record in drv.event_records]
    assert bindings(drv_a) == bindings(drv_b)
    # фактическая проверка: решения на BAR_CLOSED существуют и привязаны
    bar_decisions = [binding for binding in bindings(drv_a)
                     if binding[3] == "ENTRY_CANDIDATE"]
    assert bar_decisions, "TOBL-H5-3: ENTRY_CANDIDATE не обнаружены"
    for event_id, seq, sha, decision in bar_decisions:
        assert sha and len(sha) == 64


def test_tobl_h5_3_h5_guarantees_and_r1():
    """Гарантии H5 в H5-3: P-7 (один исход на событие) на сквозном
    корпусе; T-1 порядок; R-1-зеркало (повтор на свежем окружении)."""
    from gate2_harness.obligations import (
        check_p7_exactly_one_outcome,
        check_r1_fresh_replay,
        check_t1_dispatch_order,
    )
    corpus = sc.corpus_full_mixed()
    layout = [("inst_x", "run_gate2_0001"), ("inst_y", "run_gate2_0001")]
    (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, layout)
    check_t1_dispatch_order(env_a, drv_a, corpus, tobl_id="TOBL-H5-3")
    check_t1_dispatch_order(env_b, drv_b, corpus, tobl_id="TOBL-H5-3")
    check_p7_exactly_one_outcome(drv_a, corpus, tobl_id="TOBL-H5-3")
    check_p7_exactly_one_outcome(drv_b, corpus, tobl_id="TOBL-H5-3")

    def make_run():
        env = HarnessEnv(layout=layout)
        drv = WindowDriver(env, mode="batch_post_pass")
        drv.run(corpus)
        return cmp.snapshot_env(env)["h6"]

    check_r1_fresh_replay(make_run, tobl_id="TOBL-H5-3",
                          context="журнал H.6 (batch)")
