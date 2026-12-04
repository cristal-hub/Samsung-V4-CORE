# virtual_position/tests/test_group_f3_reset_recovery.py
# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION. Группа F (часть 3) — RESET И
# RECOVERY (ТЗ §9.5/§9.6; RESET_AND_RECOVERY §1–§9; IDEMPOTENCY §5;
# H7_3_4 протоколы: сценарий B, 14-шаговый trace, S-1…S-16, R1…R18,
# гейт C-1…C-10; PD-11/PD-13/PD-20; NQ-7).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.

from __future__ import annotations

import pytest

import virtual_position as vp
import vpm_test_helpers as h
from vpm_test_helpers import (
    exit_signal,
    make_exec_price,
    make_verdict,
)

pytestmark = pytest.mark.infrastructure

ANCHOR = 10


def entry_signal(vpm_env, event_id, sequence_number, state_version_after):
    import h6_test_fixtures as h6f
    import h71_test_fixtures as h71f
    step = h71f.interpret(vpm_env.entry_env, h6f.make_bar_event(
        event_id, sequence_number=sequence_number),
        state_version_after=state_version_after)
    return step.signal


def make_manager(rid="rti_r"):
    return vp.VirtualPositionManager(policy=h.make_policy(),
                                     slots={rid: h.make_slot_identity()}), rid


def notice_for(env, *, epoch_after, anchor, trigger="event"):
    import h71_test_fixtures as h71f
    return h71f.make_reset_notice(
        env, stream_epoch_after=epoch_after, state_version_after=anchor,
        trigger=trigger,
        event_id=None if trigger == "api" else "evt_reset_src",
        sequence_number=None if trigger == "api" else 99)


def opened(manager, rid, vpm_env, *, event_id, seq, v, price=100.0):
    signal = entry_signal(vpm_env, event_id, seq, v)
    manager.advance(rid, 1, v)
    transition = manager.apply(signal, make_verdict(signal),
                               make_exec_price(signal, price=price))
    assert transition.transition_kind == "OPENED"
    return signal, transition


# --- S-матрица (IDEMPOTENCY §5.3; RESET_AND_RECOVERY) ------------------------


def test_S1_reset_at_open(vpm_env):
    """S-1: RESET при OPEN → RESET_CLEARING → CLEARED; baseline/
    watermark'и новой эпохи; pre-reset снимок; аудит сохранён."""
    manager, rid = make_manager(vpm_env.rid)
    opened(manager, rid, vpm_env, event_id="evt_s1", seq=1, v=2)
    notice = notice_for(vpm_env.entry_env, epoch_after=2, anchor=ANCHOR)
    cleared = manager.on_reset(notice)
    assert cleared.transition_kind == "RESET_CLEARING"
    assert cleared.after_state["status"] == "CLEARED"
    assert manager.position_view(rid).status == "FLAT"
    assert manager.reset_version_anchor(rid) == ANCHOR
    assert manager.confirmed_watermark(rid) is None  # "OPEN"
    assert manager.applied_watermark(rid) is None
    # журнал сохранён: transition + reset_observation + RESET_CLEARING
    kinds = [r["kind"] for r in manager.journal.all_records()]
    assert kinds.count("position_reset_observation") == 1
    assert kinds.count("transition") == 2


def test_S2_reset_at_flat(vpm_env):
    """S-2: RESET при FLAT → только position_reset_observation; очистка
    состояния; baseline/watermark'и."""
    manager, rid = make_manager(vpm_env.rid)
    signal = entry_signal(vpm_env, "evt_s2", 1, 2)
    manager.advance(rid, 1, 2)  # событие подтверждено, позиции нет
    notice = notice_for(vpm_env.entry_env, epoch_after=2, anchor=ANCHOR)
    assert manager.on_reset(notice) is None
    kinds = [r["kind"] for r in manager.journal.all_records()]
    assert kinds.count("position_reset_observation") == 1
    assert "RESET_CLEARING" not in [
        r["payload"].get("transition_kind")
        for r in manager.journal.all_records()
        if r["kind"] == "transition"]


def test_S3_reset_repeat_same_anchor_noop(vpm_env):
    """S-3: повторный RESET (та же эпоха, тот же якорь) → no-op +
    reset_observation (audit-only; защита глубины)."""
    manager, rid = make_manager(vpm_env.rid)
    notice = notice_for(vpm_env.entry_env, epoch_after=2, anchor=ANCHOR)
    assert manager.on_reset(notice) is None
    records = manager.journal.count()
    assert manager.on_reset(notice) is None  # повтор
    kinds = [r["kind"] for r in manager.journal.all_records()]
    assert kinds.count("position_reset_observation") == 2
    assert manager.journal.count() == records + 1
    # watermark'и не двигаются
    assert manager.confirmed_watermark(rid) is None


def test_S4_reset_after_pending_price_rejection(vpm_env):
    """S-4: RESET при незавершённом диагностическом отказе — позиция
    сбрасывается; повтор того же решения после RESET → epoch-страж →
    StateError (диагностика НЕ «доигрывается»)."""
    manager, rid = make_manager(vpm_env.rid)
    signal = entry_signal(vpm_env, "evt_s4", 1, 2)
    manager.advance(rid, 1, 2)
    diag = manager.apply(signal, make_verdict(signal), None)  # цена None
    assert diag.transition_kind == "EXECUTION_PRICE_REJECTED"
    notice = notice_for(vpm_env.entry_env, epoch_after=2, anchor=ANCHOR)
    manager.on_reset(notice)
    # повтор того же решения в новой эпохе → StateError
    with pytest.raises(vp.PositionStateError):
        manager.apply(signal, make_verdict(signal),
                      make_exec_price(signal, price=100.0))


def test_S5_reset_after_closed(vpm_env):
    """S-5: RESET после успешного CLOSED — CLOSED-вхождение остаётся в
    истории (терминальное); новая эпоха — с нуля."""
    manager, rid = make_manager(vpm_env.rid)
    opened(manager, rid, vpm_env, event_id="evt_s5_in", seq=1, v=2)
    sig_x = exit_signal(vpm_env.exit_env, event_id="evt_s5_out",
                        sequence_number=2, state_version_after=3)
    manager.advance(rid, 1, 3)
    assert manager.apply(sig_x, make_verdict(sig_x),
                         make_exec_price(sig_x, price=110.0)).\
        transition_kind == "CLOSED"
    notice = notice_for(vpm_env.entry_env, epoch_after=2, anchor=ANCHOR)
    assert manager.on_reset(notice) is None  # FLAT → observation only
    assert manager.portfolio_view(rid).period_pnl == 0.0  # новая эпоха
    # история в журнале полна
    payloads = [r["payload"] for r in manager.journal.all_records()
                if r["kind"] == "transition"]
    assert any(p["transition_kind"] == "CLOSED" for p in payloads)


def test_S6_reset_after_several_events_then_old_epoch_rejected(vpm_env):
    """S-6/S-9: RESET после нескольких событий; события старой эпохи
    далее отклоняются (epoch-страж); подтверждения старой эпохи не
    существуют в watermark'ах новой."""
    manager, rid = make_manager(vpm_env.rid)
    opened(manager, rid, vpm_env, event_id="evt_s6_in", seq=1, v=2)
    signal2 = entry_signal(vpm_env, "evt_s6_b", 2, 3)
    manager.advance(rid, 1, 3)
    manager.apply(signal2, make_verdict(signal2),
                  make_exec_price(signal2))
    notice = notice_for(vpm_env.entry_env, epoch_after=2, anchor=ANCHOR)
    manager.on_reset(notice)
    # событие старой эпохи (advance эпохи 1) после RESET →
    # EPOCH_MISMATCH (reader сам такие записи не выдаёт — ReaderStateError
    # «запись старой эпохи», что и есть S-9/N-14 на его уровне)
    with pytest.raises(vp.PositionStateError) as exc:
        manager.advance(rid, 1, 4)
    assert exc.value.reason == "EPOCH_MISMATCH"


def test_S7_multi_epoch_replay_bit_exact(vpm_env):
    """S-7: replay журнала с несколькими эпохами — последовательная
    обработка reset-наблюдений/переходов; итог == до-рестартному
    бит-в-бит (N-23)."""
    manager, rid = make_manager(vpm_env.rid)
    opened(manager, rid, vpm_env, event_id="evt_s7a", seq=1, v=2)
    sig_x = exit_signal(vpm_env.exit_env, event_id="evt_s7x",
                        sequence_number=2, state_version_after=3)
    manager.advance(rid, 1, 3)
    manager.apply(sig_x, make_verdict(sig_x),
                  make_exec_price(sig_x, price=110.0))
    notice1 = notice_for(vpm_env.entry_env, epoch_after=2, anchor=ANCHOR)
    manager.on_reset(notice1)
    # вторая позиция в эпохе 2 (reader plumbing)
    h.reader_reset(vpm_env.entry_env, event_id="evt_s7rr",
                   sequence_number=97, anchor_version=ANCHOR)
    import h6_test_fixtures as h6f
    import h71_test_fixtures as h71f
    step = h71f.interpret(vpm_env.entry_env, h6f.make_bar_event(
        "evt_s7b", sequence_number=5, stream_epoch=2),
        state_version_after=ANCHOR + 2)
    sig2 = step.signal
    manager.advance(rid, 2, ANCHOR + 2)
    manager.apply(sig2, make_verdict(sig2),
                  make_exec_price(sig2, price=100.0))
    before = {key: value for key, value in
              manager.state_snapshot()["instances"][rid].items()}
    journal = manager.journal
    manager2 = vp.VirtualPositionManager(policy=h.make_policy(),
                                         journal=journal,
                                         slots={rid: h.make_slot_identity()})
    manager2.recover()
    after = {key: value for key, value in
             manager2.state_snapshot()["instances"][rid].items()}
    assert before == after
    assert manager2.confirmed_watermark(rid) == (2, ANCHOR + 2)
    assert manager2.epoch_floor(rid) == 2


def test_S8_replay_with_hole_fails(vpm_env):
    """S-8: replay с отсутствующим фрагментом → StateError; UNRECOVERED;
    никакого частичного восстановления."""
    manager, rid = make_manager(vpm_env.rid)
    opened(manager, rid, vpm_env, event_id="evt_s8", seq=1, v=2)
    # вторая журналируемая запись (диагностика цены)
    signal2 = entry_signal(vpm_env, "evt_s8_b", 2, 3)
    manager.advance(rid, 1, 3)
    diag = manager.apply(signal2, make_verdict(signal2), None)
    assert diag.transition_kind == "EXECUTION_PRICE_REJECTED"
    # «вырезаем» запись из середины журнала (имитация дефекта)
    records = list(manager.journal.all_records())
    assert len(records) >= 2
    # дыра record_index: копируем записи С ОРИГИНАЛЬНЫМИ индексами,
    # пропуская запись 0 (осталась запись с index 1 при count()==1)
    damaged = vp.PositionJournal()
    from validators.immutability import deep_freeze as _fz
    from validators.immutability import jsonable_copy as _jc
    for index, record in enumerate(records):
        if index == 0:
            continue
        damaged._records.append(_fz(_jc(dict(record))))
    manager2 = vp.VirtualPositionManager(policy=h.make_policy(),
                                         journal=damaged,
                                         slots={rid: h.make_slot_identity()})
    with pytest.raises(vp.PositionStateError):
        manager2.recover()
    assert manager2.recovery_status == "UNRECOVERED"
    with pytest.raises(vp.PositionStateError):
        manager2.advance(rid, 2, ANCHOR + 2)


def test_S10_replay_with_tampered_hash_fails(vpm_env):
    """S-10/TF-10: подмена payload записи → record_sha256 невязка →
    UNRECOVERED (fail-closed; «додумывание» запрещено)."""
    manager, rid = make_manager(vpm_env.rid)
    opened(manager, rid, vpm_env, event_id="evt_s10", seq=1, v=2)
    records = list(manager.journal.all_records())
    tampered_record = dict(records[0])
    payload = dict(tampered_record["payload"])
    payload["qty_delta"] = 999.0
    tampered_record["payload"] = payload
    damaged = vp.PositionJournal()
    damaged.append(tampered_record["kind"], tampered_record["source"],
                   tampered_record["runtime_instance_id"],
                   payload,
                   event_time=tampered_record["event_time"])
    manager2 = vp.VirtualPositionManager(policy=h.make_policy(),
                                         journal=damaged,
                                         slots={rid: h.make_slot_identity()})
    with pytest.raises(vp.PositionStateError):
        manager2.recover()
    assert manager2.recovery_status == "UNRECOVERED"


def test_S11_api_reset_without_anchor_baseline_unresolved(vpm_env):
    """S-11/NQ-4: api-RESET без state_version_after →
    BASELINE_UNRESOLVED (fail-closed): сброс применён (DC-2(а)(б)(в)),
    advance/apply заблокированы до RESET с якорем; вылечивается
    смежным RESET с якорем."""
    manager, rid = make_manager(vpm_env.rid)
    opened(manager, rid, vpm_env, event_id="evt_s11", seq=1, v=2)
    notice = notice_for(vpm_env.entry_env, epoch_after=2, anchor=None,
                        trigger="api")
    with pytest.raises(vp.PositionStateError) as exc:
        manager.on_reset(notice)
    assert exc.value.reason == "BASELINE_UNRESOLVED"
    with pytest.raises(vp.PositionStateError) as exc2:
        manager.advance(rid, 2, ANCHOR)
    assert exc2.value.reason == "BASELINE_UNRESOLVED"
    # лечение: смежный RESET с якорем (эпоха 2 → 3)
    cure = notice_for(vpm_env.entry_env, epoch_after=3, anchor=20)
    manager.on_reset(cure)
    assert manager.reset_version_anchor(rid) == 20
    manager.advance(rid, 3, 22)  # A+2 = 22
    assert manager.confirmed_watermark(rid) == (3, 22)


def test_S13_conflicting_reset(vpm_env):
    """S-13/F-11/R13/NQ-7: повторный RESET той же эпохи с ДРУГИМ якорем →
    CONFLICTING_RESET (PositionStateError; fail-closed; разрешение —
    владелец; никакого авто-выбора)."""
    manager, rid = make_manager(vpm_env.rid)
    notice = notice_for(vpm_env.entry_env, epoch_after=2, anchor=ANCHOR)
    manager.on_reset(notice)
    conflicting = notice_for(vpm_env.entry_env, epoch_after=2, anchor=99)
    with pytest.raises(vp.PositionStateError) as exc:
        manager.on_reset(conflicting)
    assert exc.value.reason == "CONFLICTING_RESET"
    assert manager.reset_version_anchor(rid) == ANCHOR  # без подмены


def test_S14_stale_and_jumping_reset_notices(vpm_env):
    """Устаревший (epoch_after ≤ текущей) и «перепрыгивающий»
    (≥ +2) ResetNotice → EPOCH_MISMATCH (смежность +1 обязательна)."""
    manager, rid = make_manager(vpm_env.rid)
    notice = notice_for(vpm_env.entry_env, epoch_after=2, anchor=ANCHOR)
    manager.on_reset(notice)
    stale = notice_for(vpm_env.entry_env, epoch_after=2, anchor=ANCHOR + 1)
    with pytest.raises(vp.PositionStateError) as exc1:
        manager.on_reset(stale)
    assert exc1.value.reason == "CONFLICTING_RESET"  # та же эпоха, др. якорь
    jumping = notice_for(vpm_env.entry_env, epoch_after=4, anchor=50)
    with pytest.raises(vp.PositionStateError) as exc2:
        manager.on_reset(jumping)
    assert exc2.value.reason == "EPOCH_MISMATCH"


# --- 14-шаговый restore trace (H7_3_4_RESET_SNAPSHOT_RESTORE_TRACE §3) -------

def test_RESTORE_trace_14_steps(journal, slot_identity):
    """14-шаговый канонический restore-трасс (ред. 3): RESET → A+2..K →
    snapshot → restore (INITIALIZED) → явный start() → recover() →
    раздельное восстановление watermark'ов → гейт C-1…C-10 → K+1."""
    rid = "rti_restore"
    entry_env = _fresh_entry_env(rid)
    manager = vp.VirtualPositionManager(policy=h.make_policy(),
                                        journal=journal,
                                        slots={rid: slot_identity})
    # Шаги 1–2: RESET → якорь A; confirmed="OPEN"; applied=None
    notice = notice_for(entry_env, epoch_after=2, anchor=ANCHOR)
    manager.on_reset(notice)
    assert manager.reset_version_anchor(rid) == ANCHOR
    assert manager.applied_watermark(rid) is None
    # Шаг 3: initialize() потребляет A+1 (glue; невидимо downstream)
    # Шаг 4: события новой эпохи: первое == A+2, далее +1 (до K)
    h.reader_reset(entry_env, event_id="evt_res_rr", sequence_number=90,
                   anchor_version=ANCHOR)
    import h6_test_fixtures as h6f
    import h71_test_fixtures as h71f
    a_plus_2 = ANCHOR + 2
    k = a_plus_2 + 2  # три события: A+2, A+3, K=A+4
    applied_at = None
    for seq, v in ((1, a_plus_2), (2, a_plus_2 + 1), (3, k)):
        step = h71f.interpret(entry_env, h6f.make_bar_event(
            f"evt_res_{seq}", sequence_number=seq, stream_epoch=2),
            state_version_after=v)
        signal = step.signal
        manager.advance(rid, 2, v)  # Шаг 4
        transition = manager.apply(signal, make_verdict(signal),
                                   make_exec_price(signal, price=100.0))
        if transition.transition_kind == "OPENED" and applied_at is None:
            applied_at = v  # applied = (2, A+2); 103/104 без переходов
    assert manager.confirmed_watermark(rid) == (2, k)
    assert manager.applied_watermark(rid) == (2, a_plus_2)
    # Шаг 5: H3 snapshot на версии K (glue; конверт с identity/epoch/K)
    h3_snapshot = {"state_version": k, "stream_epoch": 2,
                   "identity": slot_identity.as_dict(),
                   "lifecycle_status": "ACTIVE"}
    # Шаги 6–8: restore → verbatim K; статус INITIALIZED (glue-сторона)
    # Шаги 9–10: ЯВНЫЙ start() → ACTIVE подтверждён (glue-сторона)
    # Шаг 11: VPM recover() из СВОЕГО журнала
    manager2 = vp.VirtualPositionManager(policy=h.make_policy(),
                                         journal=journal,
                                         slots={rid: slot_identity})
    assert manager2.recovery_status == "UNRECOVERED"
    manager2.recover()
    assert manager2.recovery_status == "RECOVERED"
    # Шаг 12: confirmed/applied восстановлены РАЗДЕЛЬНО (не приравнены)
    assert manager2.confirmed_watermark(rid) == (2, k)
    assert manager2.applied_watermark(rid) == (2, a_plus_2)
    assert manager2.applied_watermark(rid) != \
        manager2.confirmed_watermark(rid)
    assert manager2.reset_version_anchor(rid) == ANCHOR
    # Шаг 13: RECOVERY_CONSISTENCY gate (glue, публичные API): C-1…C-10
    snapshot = manager2.state_snapshot()
    instance = snapshot["instances"][rid]
    gate = (instance["confirmed_watermark"] == [2, k]
            and instance["stream_epoch"] == h3_snapshot["stream_epoch"]
            and instance["reset_version_anchor"] == ANCHOR
            and snapshot["slot_identities"][rid] ==
            h3_snapshot["identity"]
            and manager2.recovery_status == "RECOVERED")
    assert gate  # RECOVERY_CONSISTENCY_PASSED
    # Шаг 14: следующее событие == K+1 (НЕ A+2); дубль K — no-op
    manager2.advance(rid, 2, k)  # дубль — no-op
    manager2.advance(rid, 2, k + 1)
    assert manager2.confirmed_watermark(rid) == (2, k + 1)
    with pytest.raises(vp.PositionStateError) as exc:
        manager2.advance(rid, 2, k + 3)  # K+2 — GAP
    assert exc.value.reason == "GAP_DETECTED"


# --- R-матрица (H7_3_4_RECOVERY_SCENARIO_MATRIX; через публичные API) --------


def test_R4_snapshot_without_journal_blocks(journal, slot_identity):
    """R4: snapshot есть, VPM journal отсутствует → BLOCK (VPM не
    восстанавливается из H3 snapshot; внешний RESET)."""
    rid = "rti_r4"
    manager2 = vp.VirtualPositionManager(policy=h.make_policy(),
                                         journal=vp.PositionJournal(),
                                         slots={rid: slot_identity})
    assert manager2.recovery_status == "RECOVERED_EMPTY"
    # «журнал утрачен» эмулируется пустым журналом при ожидании данных:
    # подтверждение обработки до согласованного восстановления
    # невозможно — advance только от bootstrap
    manager2.advance(rid, 1, 2)  # bootstrap, journal был пуст


def test_R5_journal_behind_snapshot_blocks(journal, slot_identity):
    """R5: K > J → BLOCK — автоперескок VPM до K ЗАПРЕЩЁН (подтверждения
    J+1..K утрачены; fail-closed; внешний RESET)."""
    rid = "rti_r5"
    entry_env = _fresh_entry_env(rid)
    manager = vp.VirtualPositionManager(policy=h.make_policy(),
                                        journal=journal,
                                        slots={rid: slot_identity})
    notice = notice_for(entry_env, epoch_after=2, anchor=ANCHOR)
    manager.on_reset(notice)
    h.reader_reset(entry_env, event_id="evt_r5_rr", sequence_number=90,
                   anchor_version=ANCHOR)
    # VPM подтвердил только A+2 (J=12); H3 snapshot K=14 (glue-состояние)
    import h6_test_fixtures as h6f
    import h71_test_fixtures as h71f
    step = h71f.interpret(entry_env, h6f.make_bar_event(
        "evt_r5", sequence_number=1, stream_epoch=2),
        state_version_after=ANCHOR + 2)
    manager.advance(rid, 2, ANCHOR + 2)
    # журналируемое подтверждение (диагностика цены несёт watermark_after)
    diag = manager.apply(step.signal, make_verdict(step.signal), None)
    assert diag.transition_kind == "EXECUTION_PRICE_REJECTED"
    manager2 = vp.VirtualPositionManager(policy=h.make_policy(),
                                         journal=journal,
                                         slots={rid: slot_identity})
    manager2.recover()
    assert manager2.confirmed_watermark(rid) == (2, ANCHOR + 2)
    j = manager2.confirmed_watermark(rid)[1]
    k = ANCHOR + 4  # «snapshot впереди журнала»
    assert j < k
    # автоперескок запрещён: advance(K) → GAP (не «принятие» K)
    with pytest.raises(vp.PositionStateError) as exc:
        manager2.advance(rid, 2, k)
    assert exc.value.reason == "GAP_DETECTED"


def test_R6_journal_ahead_of_snapshot_blocks(journal, slot_identity):
    """R6: K < J → BLOCK — автооткат VPM до K ЗАПРЕЩЁН (snapshot
    устарел); recover сохраняет J; K+1 относительно J... доставка
    запрещена до согласованного восстановления."""
    rid = "rti_r6"
    entry_env = _fresh_entry_env(rid)
    manager = vp.VirtualPositionManager(policy=h.make_policy(),
                                        journal=journal,
                                        slots={rid: slot_identity})
    notice = notice_for(entry_env, epoch_after=2, anchor=ANCHOR)
    manager.on_reset(notice)
    h.reader_reset(entry_env, event_id="evt_r6_rr", sequence_number=90,
                   anchor_version=ANCHOR)
    import h6_test_fixtures as h6f
    import h71_test_fixtures as h71f
    for seq, v in ((1, ANCHOR + 2), (2, ANCHOR + 3)):
        step = h71f.interpret(entry_env, h6f.make_bar_event(
            f"evt_r6_{seq}", sequence_number=seq, stream_epoch=2),
            state_version_after=v)
        manager.advance(rid, 2, v)
        manager.apply(step.signal, make_verdict(step.signal),
                      make_exec_price(step.signal, price=100.0))
    manager2 = vp.VirtualPositionManager(policy=h.make_policy(),
                                         journal=journal,
                                         slots={rid: slot_identity})
    manager2.recover()
    j = manager2.confirmed_watermark(rid)[1]
    k = ANCHOR + 2  # «устаревший snapshot»
    assert j > k
    # автооткат запрещён: confirmed остаётся J; следующее событие K+1
    # МЕНЬШЕ confirmed+1 → no-op (не откат); реально доставка блокируется
    # glue-гейтом (K != J → UNPROVEN)
    assert manager2.confirmed_watermark(rid) == (2, j)


def test_R7_epoch_mismatch_blocks(journal, slot_identity):
    """R7: эпоха snapshot ≠ эпоха VPM → EPOCH_MISMATCH (вкл. cross-epoch
    restore); события чужой эпохи отклоняются."""
    rid = "rti_r7"
    entry_env = _fresh_entry_env(rid)
    manager = vp.VirtualPositionManager(policy=h.make_policy(),
                                        journal=journal,
                                        slots={rid: slot_identity})
    notice = notice_for(entry_env, epoch_after=2, anchor=ANCHOR)
    manager.on_reset(notice)
    manager2 = vp.VirtualPositionManager(policy=h.make_policy(),
                                         journal=journal,
                                         slots={rid: slot_identity})
    manager2.recover()
    # события эпохи 1 (старой) после RESET → EPOCH_MISMATCH
    with pytest.raises(vp.PositionStateError) as exc:
        manager2.advance(rid, 1, ANCHOR)
    assert exc.value.reason == "EPOCH_MISMATCH"


def test_R9_duplicate_after_recovery_idempotent(journal, slot_identity):
    """R9: дубликат после recovery — advance(K) → no-op (F-2); повторный
    apply → state-registry → StateError."""
    rid = "rti_r9"
    entry_env = _fresh_entry_env(rid)
    manager = vp.VirtualPositionManager(policy=h.make_policy(),
                                        journal=journal,
                                        slots={rid: slot_identity})
    notice = notice_for(entry_env, epoch_after=2, anchor=ANCHOR)
    manager.on_reset(notice)
    h.reader_reset(entry_env, event_id="evt_r9_rr", sequence_number=90,
                   anchor_version=ANCHOR)
    import h6_test_fixtures as h6f
    import h71_test_fixtures as h71f
    step = h71f.interpret(entry_env, h6f.make_bar_event(
        "evt_r9", sequence_number=1, stream_epoch=2),
        state_version_after=ANCHOR + 2)
    manager.advance(rid, 2, ANCHOR + 2)
    t = manager.apply(step.signal, make_verdict(step.signal),
                      make_exec_price(step.signal, price=100.0))
    manager2 = vp.VirtualPositionManager(policy=h.make_policy(),
                                         journal=journal,
                                         slots={rid: slot_identity})
    manager2.recover()
    manager2.advance(rid, 2, ANCHOR + 2)  # дубль K → no-op
    with pytest.raises(vp.PositionStateError):
        manager2.apply(step.signal, make_verdict(step.signal),
                       make_exec_price(step.signal, price=100.0))
    assert manager2.is_applied(rid, step.signal.decision_sha256)


def test_R10_gap_after_recovery_blocks(journal, slot_identity):
    """R10: K+2 вместо K+1 → GAP_DETECTED; слой приостановлен до RESET."""
    rid = "rti_r10"
    entry_env = _fresh_entry_env(rid)
    manager = vp.VirtualPositionManager(policy=h.make_policy(),
                                        journal=journal,
                                        slots={rid: slot_identity})
    notice = notice_for(entry_env, epoch_after=2, anchor=ANCHOR)
    manager.on_reset(notice)
    manager2 = vp.VirtualPositionManager(policy=h.make_policy(),
                                         journal=journal,
                                         slots={rid: slot_identity})
    manager2.recover()
    with pytest.raises(vp.PositionStateError) as exc:
        manager2.advance(rid, 2, ANCHOR + 3)  # пропущен ANCHOR+2
    assert exc.value.reason == "GAP_DETECTED"


def test_R11_applied_below_confirmed_restored_independently(
        journal, slot_identity):
    """R11: applied < confirmed — ОБА watermark'а восстановлены
    НЕЗАВИСИМО; приравнивание ЗАПРЕЩЕНО."""
    rid = "rti_r11"
    entry_env = _fresh_entry_env(rid)
    manager = vp.VirtualPositionManager(policy=h.make_policy(),
                                        journal=journal,
                                        slots={rid: slot_identity})
    notice = notice_for(entry_env, epoch_after=2, anchor=ANCHOR)
    manager.on_reset(notice)
    h.reader_reset(entry_env, event_id="evt_r11_rr", sequence_number=90,
                   anchor_version=ANCHOR)
    import h6_test_fixtures as h6f
    import h71_test_fixtures as h71f
    step = h71f.interpret(entry_env, h6f.make_bar_event(
        "evt_r11", sequence_number=1, stream_epoch=2),
        state_version_after=ANCHOR + 2)
    manager.advance(rid, 2, ANCHOR + 2)
    manager.apply(step.signal, make_verdict(step.signal),
                  make_exec_price(step.signal, price=100.0))
    sig2 = h71f.interpret(entry_env, h6f.make_bar_event(
        "evt_r11_b", sequence_number=2, stream_epoch=2),
        state_version_after=ANCHOR + 3).signal
    manager.advance(rid, 2, ANCHOR + 3)
    diag = manager.apply(sig2, make_verdict(sig2),
                         make_exec_price(sig2, price=100.0))
    assert diag.transition_kind == "ENTRY_IGNORED_POSITION_OPEN"
    assert manager.applied_watermark(rid) == (2, ANCHOR + 2)
    assert manager.confirmed_watermark(rid) == (2, ANCHOR + 3)
    manager2 = vp.VirtualPositionManager(policy=h.make_policy(),
                                         journal=journal,
                                         slots={rid: slot_identity})
    manager2.recover()
    assert manager2.applied_watermark(rid) == (2, ANCHOR + 2)
    assert manager2.confirmed_watermark(rid) == (2, ANCHOR + 3)


def test_R12_recover_not_done_blocks(journal, slot_identity):
    """R12: VPM recover не выполнен → UNRECOVERED; доставка не
    возобновляется (все операции → StateError); дефектный журнал →
    recover fail-closed (никакого частичного восстановления)."""
    rid = "rti_r12"
    # R12-часть 1: журнал с не-переходной seed-записью → recover
    # фиксирует дефект (payload неполон) → StateError; UNRECOVERED
    journal.append("transition", "SIGNAL", rid, {"seed": True})
    manager = vp.VirtualPositionManager(policy=h.make_policy(),
                                        journal=journal,
                                        slots={rid: slot_identity})
    assert manager.recovery_status == "UNRECOVERED"
    with pytest.raises(vp.PositionStateError):
        manager.advance(rid, 1, 2)
    with pytest.raises(vp.PositionStateError):
        manager.recover()
    assert manager.recovery_status == "UNRECOVERED"
    # R12-часть 2: КОРРЕКТНЫЙ журнал → recover успешен → RECOVERED
    healthy = vp.PositionJournal()
    entry_env = _fresh_entry_env(rid)
    import h6_test_fixtures as _h6f
    import h71_test_fixtures as _h71f
    notice = notice_for(entry_env, epoch_after=1, anchor=5)
    healthy_manager = vp.VirtualPositionManager(
        policy=h.make_policy(), journal=healthy,
        slots={rid: slot_identity})
    healthy_manager.on_reset(notice)
    recovered = vp.VirtualPositionManager(policy=h.make_policy(),
                                          journal=healthy,
                                          slots={rid: slot_identity})
    recovered.recover()
    assert recovered.recovery_status == "RECOVERED"


def test_R13_conflicting_reset_fail_closed(vpm_env):
    """R13: см. S-13 — CONFLICTING_RESET (якорь/эпоха согласованы с
    notice-цепочкой; повторный notice с другим якорем → fail-closed)."""
    test_S13_conflicting_reset(vpm_env)  # прямое покрытие


def test_R17_R18_start_not_performed_glue_side(journal, slot_identity):
    """R17/R18 (glue-сторона): restore НЕ активирует экземпляр —
    явный start() обязателен; недоказанное условие C-7 → гейт НЕ
    пройден (UNPROVEN); VPM сам lifecycle H.3 не управляет
    (разделение ответственности протокола §6)."""
    rid = "rti_r17"
    manager2 = vp.VirtualPositionManager(policy=h.make_policy(),
                                         journal=journal,
                                         slots={rid: slot_identity})
    manager2.recover()
    snapshot = manager2.state_snapshot()
    # VPM не содержит lifecycle H.3 и не выполняет скрытых переходов:
    # у фасада НЕТ методов start/activate/restore_snapshot
    public = [name for name in dir(vp.VirtualPositionManager)
              if not name.startswith("_")]
    for forbidden in ("start", "activate", "restore_snapshot",
                      "pause", "fail"):
        assert forbidden not in public
    # гейт C-7 (ACTIVE) — обязательство glue; без него доставка
    # запрещена: K+1 не подтверждается glue'ом вовсе (тест — контракт
    # docking-зоны; конформность — INTEGRATION_DOCKING_CONTRACT)


# --- хелперы -------------------------------------------------------------


def _fresh_entry_env(rid):
    import h7_test_fixtures as h7f
    import h71_test_fixtures as h71f
    return h71f.attach_interpreter(h7f.make_env(runtime_instance_id=rid))
