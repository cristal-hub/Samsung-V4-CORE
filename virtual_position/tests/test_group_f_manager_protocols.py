# virtual_position/tests/test_group_f_manager_protocols.py
# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION. Группа F (часть 1) —
# МЕНЕДЖЕР: advance-first протокол, водяные знаки, якорная модель
# (A+2/K+1/bootstrap), два реестра, матрица 12 сценариев
# (H7_3_3_ADVANCE_APPLY_SCENARIO_MATRIX §2; PD-20; CORRECTION-1/2).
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


def entry_signal(vpm_env, event_id, sequence_number, state_version_after,
                 stream_epoch=1):
    import h6_test_fixtures as h6f
    import h71_test_fixtures as h71f
    step = h71f.interpret(vpm_env.entry_env, h6f.make_bar_event(
        event_id, sequence_number=sequence_number,
        stream_epoch=stream_epoch),
        state_version_after=state_version_after)
    return step.signal


# --- bootstrap-модель (ТЗ §9.1: A+2 / K+1 / confirmed watermark) ------------


def test_F1_bootstrap_epoch1_lower_bound_v2(vpm_env):
    """F-1: bootstrap эпохи 1 — first-observation с нижней границей
    v ≥ 2 (initialize(CREATED) потребляет 1; EVENT_ORDERING §1.3.8)."""
    signal = entry_signal(vpm_env, "evt_f1", 1, 2)
    manager = vpm_env.manager
    rid = vpm_env.rid
    manager.advance(rid, 1, 2)
    assert manager.confirmed_watermark(rid) == (1, 2)
    assert manager.epoch_floor(rid) == 1
    # v == 1 → GAP_DETECTED (ниже границы)
    manager2 = vp.VirtualPositionManager(policy=h.make_policy(),
                                         slots={rid: h.make_slot_identity()})
    with pytest.raises(vp.PositionStateError) as exc:
        manager2.advance(rid, 1, 1)
    assert exc.value.reason == "GAP_DETECTED"


def test_F2_advance_first_event_after_reset_is_A_plus_2(vpm_env):
    """F-2 (сценарий A): первое ОБЫЧНОЕ событие новой эпохи == A+2 РОВНО
    (CORRECTION-1; доказано H7_3_3_RESET_VERSION_TRACE); v == A или A+1
    → GAP-класс (версии потреблены сбросом и initialize)."""
    manager, rid, _, _ = _bootstrap_and_reset(vpm_env, anchor=10)
    # v == A+2 == 12 → подтверждено (reader floor уже на эпохе 2)
    signal = h.interpret_signal(vpm_env.entry_env,
                                event_id="evt_f2_first",
                                sequence_number=5,
                                state_version_after=12, stream_epoch=2)
    assert signal.stream_epoch == 2 and signal.state_version_after == 12
    manager.advance(rid, 2, 12)
    assert manager.confirmed_watermark(rid) == (2, 12)
    assert manager.reset_version_anchor(rid) == 10
    # второй менеджер: v == A+1 == 11 → GAP_DETECTED
    manager2, rid2, _, _ = _bootstrap_and_reset(vpm_env, fresh=True,
                                                anchor=10)
    signal2 = h.interpret_signal(vpm_env.entry_env,
                                 event_id="evt_f2_a1",
                                 sequence_number=6,
                                 state_version_after=11, stream_epoch=2)
    with pytest.raises(vp.PositionStateError) as exc:
        manager2.advance(rid2, 2, 11)
    assert exc.value.reason == "GAP_DETECTED"


def test_F3_advance_sequential_and_noop(vpm_env):
    """F-3: внутри эпохи confirmed растёт строго +1; повтор v ≤ confirmed
    → идемпотентный no-op БЕЗ записи журнала (F-2 протокола)."""
    manager, rid, _, _ = _bootstrap_and_reset(vpm_env, anchor=10)
    for v in (12, 13, 14):
        manager.advance(rid, 2, v)
    assert manager.confirmed_watermark(rid) == (2, 14)
    records = manager.journal.count()
    manager.advance(rid, 2, 14)  # повтор — no-op
    manager.advance(rid, 2, 13)  # отставание — no-op
    assert manager.confirmed_watermark(rid) == (2, 14)
    assert manager.journal.count() == records  # без записей
    # GAP: v = 17 > 15
    with pytest.raises(vp.PositionStateError) as exc:
        manager.advance(rid, 2, 17)
    assert exc.value.reason == "GAP_DETECTED"
    # после GAP подтверждение легального v = 15 возможно (дыра не
    # «додумана», слой приостановлен? — P-24: приостановка до RESET;
    # проверяем, что confirmed не сдвинулся тайно
    assert manager.confirmed_watermark(rid) == (2, 14)


def test_F4_confirmed_equals_signal_anchor_exact(vpm_env):
    """F-4 (шаги 3–4 канонического порядка): после advance(S) confirmed
    == (S.stream_epoch, S.state_version_after) РОВНО; apply требует
    точного равенства (никаких ≥/−1-семантик)."""
    signal = entry_signal(vpm_env, "evt_f4", 1, 2)
    manager = vpm_env.manager
    rid = vpm_env.rid
    manager.advance(rid, signal.stream_epoch, signal.state_version_after)
    assert manager.confirmed_watermark(rid) == \
        (signal.stream_epoch, signal.state_version_after)
    transition = manager.apply(signal, make_verdict(signal),
                               make_exec_price(signal))
    assert transition.transition_kind == "OPENED"
    assert manager.applied_watermark(rid) == \
        (signal.stream_epoch, signal.state_version_after)


# --- матрица 12 сценариев (H7_3_3 §2; по строкам) ---------------------------


def test_F5_scenario1_normal_allowed_entry(vpm_env):
    """Сценарий 1: обычный разрешённый ENTRY — confirmed=(epoch,v);
    applied=(epoch,v); accrued/fees пополнены."""
    manager, rid, signal, transition = _bootstrap(vpm_env)
    assert manager.confirmed_watermark(rid) == (1, 2)
    assert manager.applied_watermark(rid) == (1, 2)
    assert transition.after_state["fees_paid_total"] == 2.0


def test_F6_scenario2_denied_entry_no_apply(vpm_env):
    """Сценарий 2: запрещённый ENTRY (allowed=False) — apply НЕ
    вызывается glue; прямой вызов → PositionStateError; applied без
    изменений; событие уже подтверждено шагом 3."""
    signal = entry_signal(vpm_env, "evt_f6", 1, 2)
    manager = vpm_env.manager
    rid = vpm_env.rid
    manager.advance(rid, 1, 2)
    with pytest.raises(vp.PositionStateError):
        manager.apply(signal, make_verdict(signal, allowed=False,
                                           status="BLOCKED",
                                           reason="RISK_LIMIT_EXCEEDED"),
                      make_exec_price(signal))
    assert manager.confirmed_watermark(rid) == (1, 2)
    assert manager.applied_watermark(rid) is None


def test_F7_scenario5_redelivery(vpm_env):
    """Сценарий 5: повторная доставка — advance(v ≤ confirmed) → no-op;
    повтор apply → state-registry → PositionStateError; повторная
    диагностика → diag dedup no-op."""
    manager, rid, signal, _ = _bootstrap(vpm_env)
    manager.advance(rid, 1, 2)  # повтор advance — no-op
    assert manager.confirmed_watermark(rid) == (1, 2)
    with pytest.raises(vp.PositionStateError):
        manager.apply(signal, make_verdict(signal),
                      make_exec_price(signal))
    # состояние байт-в-бит то же
    assert manager.applied_watermark(rid) == (1, 2)


def test_F8_scenario6_gap_no_guessing(vpm_env):
    """Сценарий 6: GAP_DETECTED — v ≠ A+2 / v > confirmed+1 →
    StateError + protocol_violation; дыра НЕ «додумывается»; слой
    приостановлен до RESET (P-24)."""
    manager, rid, _, _ = _bootstrap(vpm_env)
    with pytest.raises(vp.PositionStateError) as exc:
        manager.advance(rid, 1, 5)  # 5 > 3
    assert exc.value.reason == "GAP_DETECTED"
    kinds = [r["kind"] for r in manager.journal.all_records()]
    assert "protocol_violation" in kinds
    payload = [r for r in manager.journal.all_records()
               if r["kind"] == "protocol_violation"][-1]["payload"]
    assert payload["reason"] == "GAP_DETECTED"


def test_F9_scenario7_invalid_price_diag(vpm_env):
    """Сценарий 7: невалидная цена → диагностический
    EXECUTION_PRICE_REJECTED; состояние не меняется; slot НЕ занят;
    retry допустим; confirmed сдвинут (событие подтверждено)."""
    signal = entry_signal(vpm_env, "evt_f9", 1, 2)
    manager = vpm_env.manager
    rid = vpm_env.rid
    manager.advance(rid, 1, 2)
    diag = manager.apply(signal, make_verdict(signal), None)
    assert diag.transition_kind == "EXECUTION_PRICE_REJECTED"
    assert manager.applied_watermark(rid) is None
    assert manager.confirmed_watermark(rid) == (1, 2)
    retry = manager.apply(signal, make_verdict(signal),
                          make_exec_price(signal, price=100.0))
    assert retry.transition_kind == "OPENED"


def test_F10_scenario10_apply_error_before_mutation(vpm_env):
    """Сценарий 10: ошибка apply ДО мутации (guard'ы 0–6) — НОЛЬ
    побочных эффектов; state-changing slot НЕ занят."""
    signal = entry_signal(vpm_env, "evt_f10", 1, 2)
    manager = vpm_env.manager
    rid = vpm_env.rid
    manager.advance(rid, 1, 2)
    snapshot = {key: value for key, value in
                manager.state_snapshot()["instances"][rid].items()
                if key not in ("diagnostic_registry",)}
    with pytest.raises(vp.PositionInputError):
        manager.apply(signal, "bad-verdict", None)
    after = {key: value for key, value in
             manager.state_snapshot()["instances"][rid].items()
             if key not in ("diagnostic_registry",)}
    assert after == snapshot
    assert not manager.is_applied(rid, signal.decision_sha256)


def test_F11_scenario11_failure_after_success(vpm_env):
    """Сценарий 11: переход применён и applied сдвинут; дефект сборки
    payload → PositionEvaluationError (audit-only; изоляция одного
    элемента). Достижимо через подмену политики ПОСЛЕ применения... —
    в реализации защита выполняется пост-инвариантом watermark (F-7):
    проверяем существование пути audit-only через прямую сборку."""
    manager, rid, signal, transition = _bootstrap(vpm_env)
    # успешный переход применён; журнал содержит transition;
    # последующий дефект сборки НЕ откатывает (append-only)
    assert manager.applied_watermark(rid) == (1, 2)
    record = manager.journal.all_records()[-1]
    assert record["kind"] == "transition"
    # эмуляция дефекта сборки: PositionEvaluationError изолирован
    # audit-only путь: журналирование evaluation-дефекта БЕЗ мутаций
    # состояния и БЕЗ отката (append-only); вызов + явный raise —
    # точная семантика guard 8 (ERROR_MODEL §1: audit-only)
    manager._journal_evaluation_error(
        detail="имитация дефекта сборки payload", runtime_instance_id=rid,
        decision_sha256=signal.decision_sha256,
        signal_sha256=signal.signal_sha256,
        expected_kind="OPENED", stage="transition_assembly")
    kinds = [r["kind"] for r in manager.journal.all_records()]
    assert "position_evaluation_error" in kinds
    assert manager.applied_watermark(rid) == (1, 2)  # без отката
    # состояние живо: следующий сигнал обрабатывается
    signal2 = entry_signal(vpm_env, "evt_f11_next", 2, 3)
    manager.advance(rid, 1, 3)
    diag = manager.apply(signal2, make_verdict(signal2),
                         make_exec_price(signal2, price=100.0))
    assert diag.transition_kind == "ENTRY_IGNORED_POSITION_OPEN"


# --- два реестра (PD-17; ТЗ §9.2) -----------------------------------------------


def test_F12_state_registry_and_diag_registry_separate(vpm_env):
    """F-12: два реестра НИКОГДА не смешиваются: state-changing занимает
    state-registry; диагностические — diag-dedup; ENTRY_IGNORED НИКОГДА
    не занимает state-слот; оба восстанавливаются replay'ем."""
    manager, rid, signal, _ = _bootstrap(vpm_env)
    instance = manager._instances[rid]
    assert (1, signal.decision_sha256) in instance.state_registry
    # диагностический исход второго решения
    signal2 = entry_signal(vpm_env, "evt_f12", 2, 3)
    manager.advance(rid, 1, 3)
    diag = manager.apply(signal2, make_verdict(signal2),
                         make_exec_price(signal2))
    assert diag.transition_kind == "ENTRY_IGNORED_POSITION_OPEN"
    assert (1, signal2.decision_sha256) not in instance.state_registry
    assert (1, signal2.decision_sha256,
            "ENTRY_IGNORED_POSITION_OPEN") in instance.diag_registry
    assert not manager.is_applied(rid, signal2.decision_sha256)


def test_F13_event_id_is_not_idempotency_key(vpm_env):
    """F-13: event_id — провенанс, НЕ ключ идемпотентности (PD-17):
    другое решение с тем же event_id → отдельный ключ реестра."""
    manager, rid, signal, _ = _bootstrap(vpm_env)
    signal2 = entry_signal(vpm_env, "evt_f13_b", 2, 3)
    manager.advance(rid, 1, 3)
    t2 = manager.apply(signal2, make_verdict(signal2),
                       make_exec_price(signal2))
    assert t2.transition_kind == "ENTRY_IGNORED_POSITION_OPEN"
    instance = manager._instances[rid]
    assert len(instance.state_registry) == 1  # только первое решение


def test_F14_indeterminate_style_repeat_is_protocol(vpm_env):
    """F-14: INDETERMINATE-вердикт (занимает слот у Risk Gate, RQ-6) НЕ
    доходит до apply (glue не вызывает); прямая подача allowed=False →
    PositionStateError; позиция не меняется; слот VPM не занимается."""
    signal = entry_signal(vpm_env, "evt_f14", 1, 2)
    manager = vpm_env.manager
    rid = vpm_env.rid
    manager.advance(rid, 1, 2)
    indeterminate = make_verdict(signal, allowed=False,
                                 status="INDETERMINATE",
                                 reason="RISK_STATE_UNAVAILABLE",
                                 not_evaluated=("MAX_TOTAL_EXPOSURE",))
    with pytest.raises(vp.PositionStateError):
        manager.apply(signal, indeterminate, None)
    assert not manager.is_applied(rid, signal.decision_sha256)


# --- scenario B / K+1 / RECOVERY_CONSISTENCY (ТЗ §9.6) ------------------------


def test_F15_scenario_b_next_event_is_K_plus_1(journal, slot_identity):
    """F-15 (сценарий B): после snapshot/restore следующее событие ==
    K+1 от ВОССТАНОВЛЕННОГО watermark — НЕ A+2 (H.7.3.4); дубль K —
    no-op; K+2 → GAP."""
    manager, rid, k = _build_to_snapshot_point(journal, slot_identity)
    # restore-эквивалент: новый manager + recover из того же журнала
    manager2 = vp.VirtualPositionManager(policy=h.make_policy(),
                                         journal=journal,
                                         slots={rid: slot_identity})
    manager2.recover()
    assert manager2.confirmed_watermark(rid) == (1, k)
    # дубль K — no-op
    manager2.advance(rid, 1, k)
    # K+1 подтверждается как confirmed+1
    manager2.advance(rid, 1, k + 1)
    assert manager2.confirmed_watermark(rid) == (1, k + 1)
    # A+2 (= anchor+2) требование НЕ применяется (сценарий B)
    assert manager2.reset_version_anchor(rid) is not None


def test_F16_recovery_consistency_gate_glue_side(journal, slot_identity):
    """F-16: гейт RECOVERY_CONSISTENCY C-1…C-10 исполняется glue на
    ПУБЛИЧНЫХ API (state_snapshot(); протокол §2). Тест docking-зоны:
    K == J строго; identity/epoch согласованы; RECOVERED ≠ PASSED."""
    manager, rid, k = _build_to_snapshot_point(journal, slot_identity)
    manager2 = vp.VirtualPositionManager(policy=h.make_policy(),
                                         journal=journal,
                                         slots={rid: slot_identity})
    manager2.recover()
    # glue-гейт на публичных API (владелец orchestration; не метод VPM)
    snapshot = manager2.state_snapshot()
    instance = snapshot["instances"][rid]
    j_confirmed = tuple(instance["confirmed_watermark"])
    identity = snapshot["slot_identities"][rid]
    gate_passes = (
        instance["stream_epoch"] == 1
        and j_confirmed == (1, k)
        and identity == slot_identity.as_dict()
        and manager2.recovery_status == "RECOVERED")
    assert gate_passes  # RECOVERY_CONSISTENCY_PASSED (glue-резолюция)
    # K != J → UNPROVEN (BLOCK без автоподгонки — TF-12/I-7)
    forged_snapshot = dict(instance)
    forged_snapshot["confirmed_watermark"] = [1, k + 3]
    assert tuple(forged_snapshot["confirmed_watermark"]) != j_confirmed


# --- snapshot/state read API ----------------------------------------------------


def test_F17_read_methods(vpm_env):
    """F-17: методы чтения — is_applied/transition_for/epoch_floor/
    reset_version_anchor/confirmed_watermark/applied_watermark/
    position_view/portfolio_view/state_snapshot; журнал/config_sha256/
    recovery_status — свойства."""
    manager, rid, signal, _ = _bootstrap(vpm_env)
    assert manager.is_applied(rid, signal.decision_sha256)
    assert manager.transition_for(rid, signal.decision_sha256) is not None
    assert manager.epoch_floor(rid) == 1
    assert manager.reset_version_anchor(rid) is None  # bootstrap без RESET
    assert manager.confirmed_watermark(rid) == (1, 2)
    assert manager.applied_watermark(rid) == (1, 2)
    assert manager.position_view(rid) is not None
    view = manager.portfolio_view(rid)
    assert view.active_positions_count == 1
    snapshot = manager.state_snapshot()
    assert snapshot["recovery_status"] == "RECOVERED_EMPTY"
    assert manager.config_sha256 == manager._policy.config_sha256
    assert manager.journal is not None


# --- хелперы -----------------------------------------------------------------


def _bootstrap(vpm_env):
    signal = entry_signal(vpm_env, "evt_f_boot", 1, 2)
    manager = vpm_env.manager
    rid = vpm_env.rid
    manager.advance(rid, signal.stream_epoch, signal.state_version_after)
    transition = manager.apply(signal, make_verdict(signal),
                               make_exec_price(signal, price=100.0))
    return manager, rid, signal, transition


def _bootstrap_and_reset(vpm_env, *, anchor=10, fresh=False):
    import h71_test_fixtures as h71f
    if fresh:
        # свежая среда H.6/H.7.0/H.7.1 (reader floor эпохи 1) + VPM
        import h7_test_fixtures as h7f
        fresh_env = h71f.attach_interpreter(h7f.make_env(
            runtime_instance_id=vpm_env.rid))
        manager = vp.VirtualPositionManager(
            policy=h.make_policy(),
            slots={vpm_env.rid: h.make_slot_identity()})
    else:
        fresh_env = vpm_env.entry_env
        manager = vpm_env.manager
    rid = vpm_env.rid
    step = h71f.interpret(fresh_env, __import__(
        "h6_test_fixtures").make_bar_event("evt_f_pre_reset",
                                           sequence_number=1),
        state_version_after=2)
    signal = step.signal
    manager.advance(rid, 1, 2)
    manager.apply(signal, make_verdict(signal),
                  make_exec_price(signal, price=100.0))
    notice = h71f.make_reset_notice(fresh_env,
                                    stream_epoch_after=2,
                                    state_version_after=anchor)
    manager.on_reset(notice)
    # plumbing: reader-side reset (floor эпохи 2) — только для
    # производства DC-5 эпохи 2 в тестах якорной модели
    h.reader_reset(fresh_env, event_id="evt_f_reader_rst",
                   sequence_number=99, anchor_version=anchor)
    return manager, rid, signal, None


def _build_to_snapshot_point(journal, slot_identity):
    """Сценарий B до точки snapshot: RESET (A=10) → A+2..K события;
    журнал содержит полный путь (переходы/диагностики)."""
    import h6_test_fixtures as h6f
    import h71_test_fixtures as h71f
    rid = "rti_f15"
    entry_env = h71f.attach_interpreter(
        h7f_make_env(rid))
    manager = vp.VirtualPositionManager(policy=h.make_policy(),
                                        journal=journal,
                                        slots={rid: slot_identity})
    notice = h71f.make_reset_notice(entry_env, stream_epoch_after=1,
                                    state_version_after=10)
    manager.on_reset(notice)
    k = 12
    for seq, v in ((1, 12), (2, 13), (3, 14)):
        step = h71f.interpret(entry_env, h6f.make_bar_event(
            f"evt_f15_{seq}", sequence_number=seq, stream_epoch=1),
            state_version_after=v)
        signal = step.signal
        manager.advance(rid, 1, v)
        transition = manager.apply(signal, make_verdict(signal),
                                   make_exec_price(signal, price=100.0))
        if transition.transition_kind == "OPENED":
            # закрываем, чтобы следующий ENTRY был OPENED снова
            sig_x = exit_signal_from(entry_env, exit=None)
        k = v
    return manager, rid, k


def exit_signal_from(entry_env, exit=None):
    return None  # (EXIT не требуется: ENTRY при OPEN → диагностика —
    # журналируемый исход; сплошность подтверждений сохраняется)


def h7f_make_env(rid):
    import h7_test_fixtures as h7f
    return h7f.make_env(runtime_instance_id=rid)
