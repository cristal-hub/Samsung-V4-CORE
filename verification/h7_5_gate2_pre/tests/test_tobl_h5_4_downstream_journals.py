# verification/h7_5_gate2_pre/tests/test_tobl_h5_4_downstream_journals.py
# SAMSUNG V4 — STAGE H7.5. GATE-2 PRE. TOBL-H5-4 (пере-скоуплен
# PHASE 1.7) — эквивалентность downstream-журналов ПРИНЯТЫХ слоёв
# (EVENT_ORDERING §5.7.1 строка TOBL-H5-4).
#
# ONLY_FOR_PRE_IMPLEMENTATION_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Критерий §5.7.1: настоящие SignalJournal / RiskJournal /
# PositionJournal побитово равны (с точностью до processing_timestamp
# вне identity [ФАКТ V-9=B]); Journal слоя ИСПОЛНЕНИЯ (H7.5 EJ) НЕ
# требуется — его equivalence переносится в Post-implementation proof
# (§5.7.2, TOBL-PI-1). Интерпретация, риск и позиционные переходы
# сравниваются в обоих режимах. H7.5 ExecutionJournal не создаётся.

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
def test_tobl_h5_4_signal_journal_bitwise(name, corpus_builder, layout):
    """SignalJournal H.7.1: интерпретация (DC-5) побитово равна;
    digest идентичен; content — реальные SignalRecord."""
    corpus = corpus_builder()
    (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, layout)
    sig_a = cmp.snapshot_env(env_a)["h7_1"]
    sig_b = cmp.snapshot_env(env_b)["h7_1"]
    assert sig_a["journal"] == sig_b["journal"], (
        "TOBL-H5-4: SignalJournal не равен побитово; расхождения: "
        f"{cmp.diff_snapshot(sig_a['journal'], sig_b['journal'])[:8]}")
    assert sig_a["journal_digest"] == sig_b["journal_digest"]
    # фактическое содержание: записи сигналов существуют
    signal_kinds = sorted({
        str(record.get("payload", {}).get("signal_kind"))
        for record in sig_a["journal"]})
    assert "ENTRY_SIGNAL" in signal_kinds, (
        f"TOBL-H5-4: SignalJournal без ENTRY_SIGNAL: {signal_kinds}")


@pytest.mark.parametrize(
    "name,corpus_builder,layout", CORPORA, ids=[row[0] for row in CORPORA])
def test_tobl_h5_4_risk_journal_bitwise(name, corpus_builder, layout):
    """RiskJournal H.7.2.5: риск-переходы (DC-6 вердикты) побитово
    равны; F-1-связка контекста сохранена."""
    corpus = corpus_builder()
    (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, layout)
    risk_a = cmp.snapshot_env(env_a)["h7_2_5"]
    risk_b = cmp.snapshot_env(env_b)["h7_2_5"]
    assert risk_a["journal"] == risk_b["journal"], (
        "TOBL-H5-4: RiskJournal не равен побитово; расхождения: "
        f"{cmp.diff_snapshot(risk_a['journal'], risk_b['journal'])[:8]}")
    assert risk_a["journal_digest"] == risk_b["journal_digest"]
    assert risk_a["state"] == risk_b["state"]
    # фактическое содержание: вердикты PERMITTED существуют
    verdicts = [record.get("payload", {}).get("verdict_status")
                for record in risk_a["journal"]]
    assert "PERMITTED" in verdicts, (
        f"TOBL-H5-4: RiskJournal без PERMITTED: {sorted(set(verdicts))}")


@pytest.mark.parametrize(
    "name,corpus_builder,layout", CORPORA, ids=[row[0] for row in CORPORA])
def test_tobl_h5_4_position_journal_bitwise(name, corpus_builder, layout):
    """PositionJournal H.7.3.1: позиционные переходы (DC-7) и
    advance-подтверждения побитово равны; непрерывность PJ сохранена
    (verify_continuity) в ОБОИХ режимах."""
    corpus = corpus_builder()
    (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, layout)
    pos_a = cmp.snapshot_env(env_a)["h7_3_1"]
    pos_b = cmp.snapshot_env(env_b)["h7_3_1"]
    assert pos_a["journal"] == pos_b["journal"], (
        "TOBL-H5-4: PositionJournal не равен побитово; расхождения: "
        f"{cmp.diff_snapshot(pos_a['journal'], pos_b['journal'])[:8]}")
    assert pos_a["journal_digest"] == pos_b["journal_digest"]
    assert pos_a["continuity_ok"] is True
    assert pos_b["continuity_ok"] is True
    # фактическое содержание: state-changing переходы существуют
    # (первый fill в Direct-режиме; kind записи PJ == "transition"
    # [ФАКТ virtual_position dictionaries POSITION_JOURNAL_KINDS])
    transitions = [record for record in pos_a["journal"]
                   if record.get("kind") == "transition"]
    assert transitions, "TOBL-H5-4: PositionJournal без переходов"
    assert any(record.get("payload", {}).get("transition_kind") == "OPENED"
               for record in transitions), (
        "TOBL-H5-4: PositionJournal без OPENED-перехода")


@pytest.mark.parametrize(
    "name,corpus_builder,layout", CORPORA, ids=[row[0] for row in CORPORA])
def test_tobl_h5_4_processing_timestamp_exclusion_contract(
        name, corpus_builder, layout):
    """Контракт исключения: processing_timestamp — НЕ-identity поле
    записи (V-9=B/PD-19); harness передаёт None на всех границах.
    strip_non_identity реализует контрактное исключение: результат
    сравнения по исключённому полю совпадает с побитовым сравнением
    целых записей (исключение — no-op на этих данных); единственное
    различие stripped-копии — отсутствие исключаемого ключа."""
    corpus = corpus_builder()
    (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, layout)
    pos_a = cmp.snapshot_env(env_a)["h7_3_1"]["journal"]
    pos_b = cmp.snapshot_env(env_b)["h7_3_1"]["journal"]
    stripped_a = cmp.strip_non_identity(pos_a)
    stripped_b = cmp.strip_non_identity(pos_b)
    # контрактное сравнение (без не-identity полей) выполняется
    assert stripped_a == stripped_b, (
        "TOBL-H5-4: журналы не равны даже после исключения "
        "processing_timestamp")
    # исключение идемпотентно и затрагивает ТОЛЬКО исключаемые поля
    assert cmp.strip_non_identity(stripped_a) == stripped_a
    for record_original, record_stripped in zip(pos_a, stripped_a):
        removed = set(record_original) - set(record_stripped)
        assert removed <= set(cmp._NON_IDENTITY_FIELDS)


def test_tobl_h5_4_no_h7_5_engine_journal():
    """Граница Pre-implementation proof: H7.5 ExecutionJournal НЕ
    создаётся; эквивалентность слоя исполнения фиксируется КНИГОЙ
    ордеров harness (исходы окна вне H7.5, §5.7.1) и СРАВНИВАЕТСЯ
    между режимами."""
    corpus = sc.corpus_window_fill()
    layout = [("inst_x", "run_gate2_0001")]
    (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, layout)
    book_a = cmp.snapshot_driver(drv_a)["book"]
    book_b = cmp.snapshot_driver(drv_b)["book"]
    assert book_a == book_b
    actions = [entry["action"] for entry in book_a["actions"]]
    assert "fill_created" in actions and "fill_applied" in actions
    assert "execution_blocked" not in actions


def test_tobl_h5_4_h5_guarantees_and_r1():
    """Гарантии H5 в H5-4: T-1/P-7; P-8 (батч-атомарность на
    failure-корпусе); R-1-зеркало (журналы всех слоёв воспроизводимы)."""
    from gate2_harness.obligations import (
        check_p7_exactly_one_outcome,
        check_p8_batch_atomicity,
        check_r1_fresh_replay,
        check_t1_dispatch_order,
    )
    corpus = sc.corpus_full_mixed()
    layout = [("inst_x", "run_gate2_0001"), ("inst_y", "run_gate2_0001")]
    (env_a, drv_a), (env_b, drv_b) = _run_pair(corpus, layout)
    check_t1_dispatch_order(env_a, drv_a, corpus, tobl_id="TOBL-H5-4")
    check_t1_dispatch_order(env_b, drv_b, corpus, tobl_id="TOBL-H5-4")
    check_p7_exactly_one_outcome(drv_a, corpus, tobl_id="TOBL-H5-4")
    check_p7_exactly_one_outcome(drv_b, corpus, tobl_id="TOBL-H5-4")

    failure = sc.corpus_failure_branches()
    env_f = HarnessEnv(layout=[("inst_x", "run_gate2_0001")])
    drv_f = WindowDriver(env_f, mode="batch_post_pass")
    drv_f.run(failure)
    check_p8_batch_atomicity(drv_f, failure, tobl_id="TOBL-H5-4",
                             expected_failed=3)

    def make_run():
        env = HarnessEnv(layout=layout)
        drv = WindowDriver(env, mode="interleaved")
        drv.run(corpus)
        snap = cmp.snapshot_env(env)
        return {layer: snap[layer]["journal_digest"]
                for layer in ("h6", "h7_0", "h7_1", "h7_2_5", "h7_3_1")}

    check_r1_fresh_replay(make_run, tobl_id="TOBL-H5-4",
                          context="digests всех журналов (interleaved)")
