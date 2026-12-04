# virtual_position/tests/test_group_h1_advance_confirmation.py
# SAMSUNG V4 — STAGE H7.3.1 CORRECTIVE PATCH. Группа H1 — JOURNALED
# ADVANCE CONFIRMATION (ТЗ H7.3.1 §2/§6):
#   * append `advance_confirmation` для КАЖДОГО принятого advance,
#     продвигающего confirmed watermark (в т.ч. без position transition:
#     NO_SIGNAL / ERROR_SIGNAL / диагностические ветки);
#   * protocol/watermark-запись: НЕ position transition, НЕ accounting
#     event (нет PnL/комиссии/количества/направления; не ENTRY/EXIT);
#   * атомарность append-before-state; отказ append не двигает
#     watermark; конфликтующие подтверждения — fail-closed;
#   * recover() восстанавливает confirmed watermark из
#     advance_confirmation (в т.ч. после смешанной последовательности
#     transitions + NO_SIGNAL) — продолжение с K+1 без повторного
#     проигрывания от bootstrap anchor;
#   * взаимодействие с RESET; отклонение продвижения за пределы
#     подтверждённого upstream watermark (GAP).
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


def advance_records(manager, rid=None):
    """Все advance_confirmation записи журнала (опционально по rid)."""
    records = [r for r in manager.journal.all_records()
               if r["kind"] == "advance_confirmation"]
    if rid is not None:
        records = [r for r in records
                   if r["runtime_instance_id"] == rid]
    return records


def no_signal_for(entry_env, event_id, sequence_number,
                  state_version_after):
    """DC-5 NO_SIGNAL из session-события (принятая фабрика H.6/H.7.1):
    glue подтверждает событие advance() ТОЛЬКО (SIGNAL_INTEGRATION §4)."""
    import h6_test_fixtures as h6f
    import h71_test_fixtures as h71f
    step = h71f.interpret(entry_env, h6f.make_session_event(
        event_id, sequence_number=sequence_number),
        state_version_after=state_version_after)
    assert step.signal.signal_kind == "NO_SIGNAL"
    return step.signal


def error_signal_for(entry_env, event_id, sequence_number,
                     state_version_after):
    """DC-5 ERROR_SIGNAL из РЕАЛЬНОГО H7.1-контракта (V-12=A) —
    штатная цепочка принятых фабрик H.6 → H.7.0 → H.7.1 (прецедент
    feed_error H.7.1 / test_A6_decision_signal_mapping):
      1. DECISION_ERROR DecisionResult — ПУБЛИЧНАЯ фабрика H.6
         (build_decision_result через принятую фабрику H.7.0
         build_error_result; V-12=A: обычный результат Decision
         Engine, а НЕ ручная имитация);
      2. DC-1 DecisionEvent — реальный Reader H.7.0 (consume с
         перекрёстной сверкой конверта и result);
      3. DC-5 SignalRecord — реальный Signal Interpreter H.7.1
         (interpret по закрытой таблице политики v1).
    ЯВНЫЙ state_version_after (advance-first якорь glue): принятая
    fixture-фабрика h71_test_fixtures.feed_error фиксирует
    state_version_after=1, что ниже нижней границы bootstrap VPM
    (первое событие эпохи несёт v == A+2 == 2 — anchor-модель
    ARCHITECTURE_H7_3; v=1 → GAP_DETECTED). Состав такта ТОЧНО тот
    же, что у feed_error, с открытым публичным параметром версии
    h6f.unit_input / h7f.build_error_result: НИКАКИХ новых API,
    изменений fixture H.6/H.7.0/H.7.1 или подмены результата."""
    import h6_test_fixtures as h6f
    import h7_test_fixtures as h7f
    event = h6f.make_bar_event(event_id, sequence_number=sequence_number)
    decision_input = h6f.unit_input(
        entry_env.engine, event, dict(h7f.DEMO_BLOCK_OUTPUTS),
        runtime_instance_id=entry_env.runtime_instance_id,
        instrument_id=entry_env.instrument_id,
        execution_run_id=entry_env.execution_run_id,
        state_version_after=state_version_after)
    error_result = h7f.build_error_result(
        entry_env, event, state_version_after=state_version_after)
    assert error_result.decision == "DECISION_ERROR"
    items = h7f.feed_raw(entry_env, event, decision_input.outcome,
                         error_result)
    signal = entry_env.interpreter.interpret(items[0])
    assert signal.signal_kind == "ERROR_SIGNAL"
    return signal


# --- append для принятых advance без позиционного перехода ------------------


def test_H1_1_advance_without_transition_is_journaled(vpm_env):
    """H1-1 (ТЗ §6.1): принятый advance БЕЗ position transition →
    append-only запись advance_confirmation; позиционное состояние
    не меняется."""
    manager = vpm_env.manager
    rid = vpm_env.rid
    assert manager.journal.count() == 0
    manager.advance(rid, 1, 2)  # bootstrap first-observation, без apply
    records = advance_records(manager, rid)
    assert len(records) == 1
    assert manager.confirmed_watermark(rid) == (1, 2)
    # ни одного позиционного перехода: журнал содержит ТОЛЬКО
    # advance_confirmation (никакого transition/accounting event)
    kinds = {r["kind"] for r in manager.journal.all_records()}
    assert kinds == {"advance_confirmation"}


def test_H1_2_no_signal_event_advance_journaled(vpm_env):
    """H1-2 (ТЗ §6.2): NO_SIGNAL — glue вызывает advance() ТОЛЬКО
    (SIGNAL_INTEGRATION §4); подтверждение журналируется; НИКАКОГО
    позиционного перехода (семантика NO_SIGNAL сохранена)."""
    manager = vpm_env.manager
    rid = vpm_env.rid
    signal = no_signal_for(vpm_env.entry_env, "evt_h1_2", 1, 2)
    # glue: advance(S) ТОЛЬКО; check()/apply() НЕ вызываются
    manager.advance(rid, signal.stream_epoch, signal.state_version_after)
    records = advance_records(manager, rid)
    assert len(records) == 1
    assert records[0]["payload"]["state_version"] == \
        signal.state_version_after
    assert manager.position_view(rid).status == "FLAT"
    assert manager.confirmed_watermark(rid) == (1, 2)
    kinds = {r["kind"] for r in manager.journal.all_records()}
    assert kinds == {"advance_confirmation"}


def test_H1_3_error_signal_event_advance_journaled(vpm_env):
    """H1-3 (ТЗ §6.3): ERROR_SIGNAL — НАСТОЯЩИЙ DC-5 от принятого
    Signal Interpreter H.7.1 (V-12=A: DECISION_ERROR → ERROR_SIGNAL;
    SIGNAL_INTEGRATION §5). Glue вызывает advance() ТОЛЬКО
    (INTEGRATION_DOCKING §1; ROUTABLE_SIGNAL_KINDS): check()/apply()
    НЕ вызываются; подтверждение журналируется; позиционного перехода
    НЕТ; приостановки НЕТ; исполнительских side-effects НЕТ."""
    import signal_interpretation as si
    import h71_test_fixtures as h71f

    manager = vpm_env.manager
    rid = vpm_env.rid
    assert manager.journal.count() == 0
    # настоящий ERROR_SIGNAL от H7.1: реальная цепочка фабрик H.6 →
    # H.7.0 Reader → H.7.1 Interpreter (никакой ручной имитации DC-5)
    signal = error_signal_for(vpm_env.entry_env, "evt_h1_3", 1, 2)
    assert isinstance(signal, si.SignalRecord)  # DC-5 именно H.7.1
    # Interpreter H.7.1 сам записал этот сигнал в свой append-only
    # журнал (источник результата — принятая реализация H.7.1)
    assert h71f.signal_kinds(vpm_env.entry_env.interpreter) == \
        ["ERROR_SIGNAL"]
    # --- glue: advance(S) ТОЛЬКО по якорям НАСТОЯЩЕГО сигнала;
    # check()/apply() НЕ вызываются (SIGNAL_INTEGRATION §5; V-12=A)
    manager.advance(rid, signal.stream_epoch, signal.state_version_after)
    # позиция: перехода НЕТ (FLAT), applied watermark НЕ сдвинут
    assert manager.position_view(rid).status == "FLAT"
    assert manager.applied_watermark(rid) is None
    # протокольное подтверждение: РОВНО одна запись advance_confirmation
    records = advance_records(manager, rid)
    assert len(records) == 1
    assert records[0]["source"] == "PROTOCOL"
    assert records[0]["payload"]["stream_epoch"] == signal.stream_epoch
    assert records[0]["payload"]["state_version"] == \
        signal.state_version_after
    assert records[0]["payload"]["watermark_after"]["applied"] is None
    # подтверждённый watermark == якоря сигнала (glue-инвариант §1
    # INTEGRATION_DOCKING_CONTRACT)
    assert manager.confirmed_watermark(rid) == \
        (signal.stream_epoch, signal.state_version_after)
    # НИКАКИХ исполнительских/брокерских side-effects: журнал содержит
    # ТОЛЬКО протокольную запись (без transition/accounting), слотов
    # позиции нет, результата периода нет
    assert [r["kind"] for r in manager.journal.all_records()] == \
        ["advance_confirmation"]
    snapshot = manager.state_snapshot()["instances"][rid]
    assert snapshot["slots"] == {}
    assert snapshot["period_pnl"] == 0.0


def test_H1_4_record_content(vpm_env):
    """H1-4 (ТЗ §6.4): содержимое записи — runtime_instance_id (штатное
    поле записи), stream_epoch, подтверждённый sequence (state_version),
    canonical watermark_after {applied, confirmed, reset_version_anchor}
    (bootstrap anchor / identity), integrity-поля журнала
    (record_index/record_sha256/processing_timestamp)."""
    manager = vpm_env.manager
    rid = vpm_env.rid
    manager.advance(rid, 1, 2)
    record = advance_records(manager, rid)[0]
    assert record["source"] == "PROTOCOL"
    assert record["runtime_instance_id"] == rid
    assert record["event_time"] is None          # V-9=B
    assert record["processing_timestamp"] is None  # advance без метки
    payload = record["payload"]
    assert set(payload.keys()) == {"stream_epoch", "state_version",
                                   "watermark_after"}
    assert payload["stream_epoch"] == 1
    assert payload["state_version"] == 2
    wm = payload["watermark_after"]
    assert wm["confirmed"] == [1, 2]             # ПОСЛЕ продвижения
    assert wm["applied"] is None                 # advance applied НЕ двигает
    assert wm["reset_version_anchor"] is None    # bootstrap: сброса не было
    # record_sha256 воспроизводим по identity-части (V-9=B)
    from virtual_position.journal import record_identity_payload
    from validators.canonical import canonical_sha256
    from validators.immutability import jsonable_copy
    assert record["record_sha256"] == canonical_sha256(jsonable_copy(
        record_identity_payload(record)))
    # вторая запись той же модели: applied остаётся None, confirmed — [1,3]
    manager.advance(rid, 1, 3)
    wm2 = advance_records(manager, rid)[1]["payload"]["watermark_after"]
    assert wm2["confirmed"] == [1, 3]
    assert wm2["applied"] is None


def test_H1_5_record_content_after_position_transition(vpm_env):
    """H1-5: после позиционного перехода запись advance_confirmation
    несёт applied watermark НЕЗАВИСИМО (не приравнивание) —
    самодостаточность восстановления."""
    manager = vpm_env.manager
    rid = vpm_env.rid
    signal = h.interpret_signal(vpm_env.entry_env, event_id="evt_h1_5",
                                sequence_number=1, state_version_after=2)
    manager.advance(rid, 1, 2)
    manager.apply(signal, make_verdict(signal),
                  make_exec_price(signal, price=100.0))
    manager.advance(rid, 1, 3)  # NO_SIGNAL-событие (glue: advance only)
    records = advance_records(manager, rid)
    assert len(records) == 2
    assert records[0]["payload"]["watermark_after"]["applied"] is None
    assert records[1]["payload"]["watermark_after"]["applied"] == [1, 2]
    assert records[1]["payload"]["watermark_after"]["confirmed"] == [1, 3]


# --- атомарность и идемпотентность -------------------------------------------


class _FailingJournal(vp.PositionJournal):
    """Журнал с симулированным отказом append (инфраструктура теста)."""

    def append(self, *args, **kwargs):
        raise RuntimeError("simulated append failure (H7.3.1 ТЗ §2.4)")


def test_H1_6_append_failure_does_not_advance_watermark(slot_identity):
    """H1-6 (ТЗ §6.6/§2.4): отказ append → исключение; confirmed
    watermark НЕ считается подтверждённо продвинутым; состояние не
    мутирует; повтор на исправном журнале легален."""
    rid = "rti_h1_6"
    manager = h.make_manager(policy=h.make_policy(),
                             journal=_FailingJournal(),
                             slots={rid: slot_identity})
    with pytest.raises(RuntimeError):
        manager.advance(rid, 1, 2)
    assert manager.confirmed_watermark(rid) is None   # "OPEN" — не продвинут
    assert manager.applied_watermark(rid) is None
    # исправный журнал: тот же advance принимается (отказ не оставил
    # следов — append-before-state)
    manager2 = h.make_manager(policy=h.make_policy(),
                              slots={rid: slot_identity})
    manager2.advance(rid, 1, 2)
    assert manager2.confirmed_watermark(rid) == (1, 2)


def test_H1_7_identical_repeat_idempotent(vpm_env):
    """H1-7 (ТЗ §6.7/§2.4): повтор идентичного advance (v ≤ confirmed) —
    идемпотентный no-op БЕЗ повторной записи и без смены состояния
    (F-2)."""
    manager = vpm_env.manager
    rid = vpm_env.rid
    manager.advance(rid, 1, 2)
    records_before = manager.journal.count()
    snapshot_before = manager.state_snapshot()
    manager.advance(rid, 1, 2)  # идентичный повтор
    manager.advance(rid, 1, 1)  # отставание
    assert manager.journal.count() == records_before
    assert manager.state_snapshot() == snapshot_before
    assert manager.confirmed_watermark(rid) == (1, 2)
    assert len(advance_records(manager, rid)) == 1


def test_H1_8_conflicting_confirmation_replay_fail_closed(slot_identity):
    """H1-8 (ТЗ §6.8/§2.4): конфликтующее подтверждение с теми же
    ключами, но несовместимым содержимым → fail-closed (UNRECOVERED;
    никакого «тихого переписывания»; append-only журнал сохраняется)."""
    rid = "rti_h1_8"
    manager = h.make_manager(policy=h.make_policy(),
                             slots={rid: slot_identity})
    manager.advance(rid, 1, 2)
    manager.advance(rid, 1, 3)
    good_records = list(manager.journal.all_records())
    # перезапуск на честном журнале — baseline
    ok = h.make_manager(policy=h.make_policy(), journal=manager.journal,
                        slots={rid: slot_identity})
    ok.recover()
    assert ok.confirmed_watermark(rid) == (1, 3)
    # конфликт: та же запись (E, 3), но watermark_after подменён на
    # несовместимое содержимое; запись добавлена append-only (никакой
    # перезаписи ранее записанных entries)
    from validators.immutability import jsonable_copy
    conflicting = vp.PositionJournal()
    for record in good_records:
        payload = jsonable_copy(dict(record["payload"]))
        if (record["kind"] == "advance_confirmation" and
                payload["state_version"] == 3):
            payload["watermark_after"]["confirmed"] = [1, 9]
        conflicting.append(record["kind"], record["source"],
                           record["runtime_instance_id"], payload,
                           event_time=record["event_time"])
    bad = h.make_manager(policy=h.make_policy(), journal=conflicting,
                         slots={rid: slot_identity})
    with pytest.raises(vp.PositionStateError):
        bad.recover()
    assert bad.recovery_status == "UNRECOVERED"
    assert bad.confirmed_watermark(rid) is None


def test_H1_9_duplicate_advance_key_replay_fail_closed(slot_identity):
    """H1-9: дубль ключа подтверждения (тот же (epoch, version) при
    ином confirmed-контексте) → fail-closed при replay."""
    rid = "rti_h1_9"
    manager = h.make_manager(policy=h.make_policy(),
                             slots={rid: slot_identity})
    manager.advance(rid, 1, 2)
    manager.advance(rid, 1, 3)
    from validators.immutability import jsonable_copy
    duplicated = vp.PositionJournal()
    for record in list(manager.journal.all_records()):
        payload = jsonable_copy(dict(record["payload"]))
        duplicated.append(record["kind"], record["source"],
                          record["runtime_instance_id"], payload,
                          event_time=record["event_time"])
    # append-only повтор записи (E,3) после (E,3) — конфликт ключей
    tail = jsonable_copy(dict(
        [r for r in manager.journal.all_records()
         if r["kind"] == "advance_confirmation"][-1]["payload"]))
    duplicated.append("advance_confirmation", "PROTOCOL", rid, tail,
                      event_time=None)
    bad = h.make_manager(policy=h.make_policy(), journal=duplicated,
                         slots={rid: slot_identity})
    with pytest.raises(vp.PositionStateError):
        bad.recover()
    assert bad.recovery_status == "UNRECOVERED"


# --- восстановление watermark (ТЗ §2.5 — канонический сценарий) --------------


def test_H1_10_watermark_recovery_after_mixed_sequence(vpm_env):
    """H1-10 (ТЗ §6.9/§2.5, шаги 1–8): корректная последовательность;
    ЧАСТЬ событий — position transitions, ЧАСТЬ — NO_SIGNAL без
    переходов; для всех принятых advance сохраняются подтверждения;
    перезапуск + recover() → ТОТ ЖЕ confirmed watermark."""
    manager = vpm_env.manager
    rid = vpm_env.rid
    # событие 2: ENTRY → OPENED (position transition)
    signal = h.interpret_signal(vpm_env.entry_env, event_id="evt_h1_10a",
                                sequence_number=1, state_version_after=2)
    manager.advance(rid, 1, 2)
    manager.apply(signal, make_verdict(signal),
                  make_exec_price(signal, price=100.0))
    # событие 3: NO_SIGNAL — advance без перехода
    no_signal_for(vpm_env.entry_env, "evt_h1_10b", 2, 3)
    manager.advance(rid, 1, 3)
    # событие 4: EXIT → CLOSED (position transition)
    sig_x = exit_signal(vpm_env.exit_env, event_id="evt_h1_10c",
                        sequence_number=3, state_version_after=4)
    manager.advance(rid, 1, 4)
    manager.apply(sig_x, make_verdict(sig_x),
                  make_exec_price(sig_x, price=105.0))
    # событие 5: NO_SIGNAL — advance без перехода (окно подтверждений)
    no_signal_for(vpm_env.entry_env, "evt_h1_10d", 4, 5)
    manager.advance(rid, 1, 5)
    assert manager.confirmed_watermark(rid) == (1, 5)
    assert manager.applied_watermark(rid) == (1, 4)
    assert len(advance_records(manager, rid)) == 4  # все принятые advance
    # --- остановка процесса; новый экземпляр VPM; recovery из журнала
    manager2 = h.make_manager(policy=h.make_policy(),
                              journal=manager.journal,
                              slots={rid: h.make_slot_identity()})
    assert manager2.recovery_status == "UNRECOVERED"
    manager2.recover()
    assert manager2.recovery_status == "RECOVERED"
    # восстанавливается ТОТ ЖЕ confirmed watermark, что был до остановки
    assert manager2.confirmed_watermark(rid) == (1, 5)
    assert manager2.applied_watermark(rid) == (1, 4)  # НЕЗАВИСИМО


def test_H1_11_next_sequence_k_plus_1_accepted_after_recovery(vpm_env):
    """H1-11 (ТЗ §6.10/§2.5, шаги 9–11; §2.5 финал): после recovery
    следующий корректный advance с sequence K+1 принимается БЕЗ
    повторного проигрывания ранее подтверждённых событий от bootstrap
    anchor; повтор уже подтверждённого sequence — no-op; конфликтующее/
    устаревшее событие отклоняется."""
    manager = vpm_env.manager
    rid = vpm_env.rid
    for seq, v in ((1, 2), (2, 3)):
        no_signal_for(vpm_env.entry_env, f"evt_h1_11_{seq}", seq, v)
        manager.advance(rid, 1, v)
    manager2 = h.make_manager(policy=h.make_policy(),
                              journal=manager.journal,
                              slots={rid: h.make_slot_identity()})
    manager2.recover()
    # повтор уже подтверждённого sequence — no-op без продвижения
    manager2.advance(rid, 1, 3)
    assert manager2.confirmed_watermark(rid) == (1, 3)
    # следующий корректный advance: sequence K+1 == 4 принимается
    no_signal_for(vpm_env.entry_env, "evt_h1_11_next", 3, 4)
    manager2.advance(rid, 1, 4)
    assert manager2.confirmed_watermark(rid) == (1, 4)
    # конфликтующее/устаревшее событие: v == 2 (< confirmed) → no-op;
    # v > confirmed+1 → GAP_DETECTED
    manager2.advance(rid, 1, 2)
    assert manager2.confirmed_watermark(rid) == (1, 4)
    with pytest.raises(vp.PositionStateError) as exc:
        manager2.advance(rid, 1, 6)
    assert exc.value.reason == "GAP_DETECTED"
    assert manager2.confirmed_watermark(rid) == (1, 4)


def test_H1_12_no_repeated_position_transition_after_recovery(vpm_env):
    """H1-12 (ТЗ §6.11): после recovery позиционное состояние
    восстанавливается без повторного применения переходов
    (state-registry; терминальность; повтор apply → PositionStateError;
    следующий легальный ENTRY после закрытия — новое вхождение)."""
    manager = vpm_env.manager
    rid = vpm_env.rid
    signal = h.interpret_signal(vpm_env.entry_env, event_id="evt_h1_12a",
                                sequence_number=1, state_version_after=2)
    manager.advance(rid, 1, 2)
    opened_transition = manager.apply(signal, make_verdict(signal),
                                      make_exec_price(signal, price=100.0))
    no_signal_for(vpm_env.entry_env, "evt_h1_12b", 2, 3)
    manager.advance(rid, 1, 3)
    manager2 = h.make_manager(policy=h.make_policy(),
                              journal=manager.journal,
                              slots={rid: h.make_slot_identity()})
    manager2.recover()
    # повтор уже применённого решения → PositionStateError (не повторный
    # переход; PD-17 state-registry восстановлен)
    with pytest.raises(vp.PositionStateError):
        manager2.apply(signal, make_verdict(signal),
                       make_exec_price(signal, price=100.0))
    view = manager2.position_view(rid)
    assert view.status == "OPEN"
    assert view.position_id == \
        opened_transition.position_id  # бит-в-бит, без повторного открытия
    assert manager2.applied_watermark(rid) == (1, 2)


def test_H1_13_reset_interaction(vpm_env):
    """H1-13 (ТЗ §6.12): взаимодействие с RESET — подтверждения эпохи 1
    журналируются; RESET переключает эпоху (confirmed := "OPEN",
    applied := None; якорь A); подтверждения новой эпохи журналируются
    от A+2; recovery восстанавливает финальное состояние и якорь."""
    import h71_test_fixtures as h71f
    manager = vpm_env.manager
    rid = vpm_env.rid
    no_signal_for(vpm_env.entry_env, "evt_h1_13a", 1, 2)
    manager.advance(rid, 1, 2)
    no_signal_for(vpm_env.entry_env, "evt_h1_13b", 2, 3)
    manager.advance(rid, 1, 3)
    notice = h71f.make_reset_notice(vpm_env.entry_env,
                                    stream_epoch_after=2,
                                    state_version_after=10)
    assert manager.on_reset(notice) is None
    assert manager.confirmed_watermark(rid) is None  # "OPEN"
    # первое событие новой эпохи == A+2 == 12; NO_SIGNAL-событие
    no_signal_for(vpm_env.entry_env, "evt_h1_13c", 3, 12)
    manager.advance(rid, 2, 12)
    no_signal_for(vpm_env.entry_env, "evt_h1_13d", 4, 13)
    manager.advance(rid, 2, 13)
    assert manager.confirmed_watermark(rid) == (2, 13)
    manager2 = h.make_manager(policy=h.make_policy(),
                              journal=manager.journal,
                              slots={rid: h.make_slot_identity()})
    manager2.recover()
    assert manager2.confirmed_watermark(rid) == (2, 13)
    assert manager2.applied_watermark(rid) is None
    assert manager2.reset_version_anchor(rid) == 10
    assert manager2.epoch_floor(rid) == 2


def test_H1_14_epoch_and_state_version_in_records(vpm_env):
    """H1-14 (ТЗ §6.13): записи несут stream epoch и state version
    каждого подтверждённого события; чужая эпоха advance'ом не
    подтверждается (EPOCH_MISMATCH; записи чужой эпохи НЕТ)."""
    import h71_test_fixtures as h71f
    manager = vpm_env.manager
    rid = vpm_env.rid
    manager.advance(rid, 1, 2)
    manager.advance(rid, 1, 3)
    with pytest.raises(vp.PositionStateError) as exc:
        manager.advance(rid, 5, 4)  # чужая эпоха
    assert exc.value.reason == "EPOCH_MISMATCH"
    payloads = [(r["payload"]["stream_epoch"],
                 r["payload"]["state_version"])
                for r in advance_records(manager, rid)]
    assert payloads == [(1, 2), (1, 3)]  # запись EPOCH_MISMATCH-кейса
    notice = h71f.make_reset_notice(vpm_env.entry_env,
                                    stream_epoch_after=2,
                                    state_version_after=10)
    manager.on_reset(notice)
    manager.advance(rid, 2, 12)
    payloads = [(r["payload"]["stream_epoch"],
                 r["payload"]["state_version"])
                for r in advance_records(manager, rid)]
    assert payloads == [(1, 2), (1, 3), (2, 12)]


def test_H1_15_advance_beyond_confirmed_upstream_rejected(vpm_env):
    """H1-15 (ТЗ §6.14/§2.3.6): продвижение за пределы подтверждённого
    upstream watermark (v > confirmed+1; v ≠ A+2 на открытии) —
    GAP_DETECTED; advance_confirmation для отклонённого события НЕТ
    (запись получает только валидное подтверждение); protocol_violation
    журналируется; подтверждённый watermark не сдвигается."""
    manager = vpm_env.manager
    rid = vpm_env.rid
    manager.advance(rid, 1, 2)
    with pytest.raises(vp.PositionStateError) as exc:
        manager.advance(rid, 1, 5)  # v > confirmed+1
    assert exc.value.reason == "GAP_DETECTED"
    assert manager.confirmed_watermark(rid) == (1, 2)
    assert len(advance_records(manager, rid)) == 1  # только (1,2)
    kinds = [r["kind"] for r in manager.journal.all_records()]
    assert kinds[-1] == "protocol_violation"
    # bootstrap ниже нижней границы: v == 1 → GAP; записи НЕТ
    manager2 = h.make_manager(policy=h.make_policy(),
                              slots={rid: h.make_slot_identity()})
    with pytest.raises(vp.PositionStateError) as exc2:
        manager2.advance(rid, 1, 1)
    assert exc2.value.reason == "GAP_DETECTED"
    assert len(advance_records(manager2, rid)) == 0


def test_H1_16_advance_confirmation_is_not_accounting_event(vpm_env):
    """H1-16 (ТЗ §2.2): запись advance_confirmation не создаёт PnL,
    комиссию, количество/направление; экспозиция/агрегаты не меняются;
    не является ENTRY/EXIT (PD-10 регресс)."""
    manager = vpm_env.manager
    rid = vpm_env.rid
    snapshot_before = manager.state_snapshot()
    mark = h.make_mark(price=100.0, epoch=1, state_version=2)
    portfolio_before = manager.portfolio_view(rid, mark=mark)
    manager.advance(rid, 1, 2)
    manager.advance(rid, 1, 3)
    snapshot_after = manager.state_snapshot()
    # позиционные поля не изменились (слоты отсутствуют)
    assert snapshot_after["instances"][rid]["slots"] == \
        snapshot_before["instances"].get(rid, {}).get("slots", {})
    assert snapshot_after["instances"][rid]["period_pnl"] == 0.0
    assert snapshot_after["instances"][rid]["consecutive_losses"] == 0
    portfolio_after = manager.portfolio_view(rid, mark=mark)
    assert portfolio_after.as_dict()["total_exposure"] == \
        portfolio_before.as_dict()["total_exposure"] == 0.0
    assert portfolio_after.as_dict()["period_pnl"] == 0.0
    # ни одной записи kind=transition
    kinds = [r["kind"] for r in manager.journal.all_records()]
    assert "transition" not in kinds
