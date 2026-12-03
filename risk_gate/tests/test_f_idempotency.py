# risk_gate/tests/test_f_idempotency.py
# SAMSUNG V4 — STAGE H.7.2.5. Группа F — идемпотентность, RESET,
# изоляция (ТЗ H.7.2.5 §5 группа F; ARCHITECTURE §7; DATA_CONTRACTS §7;
# FAIL_CLOSED §4/§5; H7_2_3_INTEGRATION_PATCH_MAP — сценарий 12;
# RQ-6/RQ-9 — APPROVED, H.7.2.4).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяется: повторная обработка финально обработанного сигнала
# (StateError, без второй записи kind=verdict); duplicate input;
# INDETERMINATE занимает слот (повтор запрещён даже после доставки
# данных — RQ-6 A); ERROR БЕЗ слота (retry после исправления контекста
# — ровно один финальный вердикт; несколько integrity-диагностик
# допустимы); Class A без изменений реестра/журнала; Class B без
# изменений реестра; RESET (очистка rid, floor, audit-записи reset/
# reset_repeat, журнал сохраняется, другие экземпляры не затронуты);
# повторный RESET (no-op); изоляция runtime instances; запись старой
# эпохи; смена профиля только на границе RESET.

from __future__ import annotations

import pytest

import risk_gate as rg

import h6_test_fixtures as h6f
import h72_test_fixtures as h72f
from h72_test_fixtures import CTX_FULL, make_ctx

pytestmark = pytest.mark.infrastructure


@pytest.fixture()
def gated_env(h72_env):
    env = h72_env
    env.gate.set_profile(env.runtime_instance_id,
                         h72f.make_profile(h72f.PROFILE_SINGLE_V1))
    return env


# --- F-1…F-3: финальные вердикты занимают слот ---------------------------


def test_F1_repeat_final_verdict_forbidden(gated_env):
    """F-1: повторная обработка финально обработанного сигнала —
    RiskGateStateError; ранее созданный вердикт не изменяется;
    дубликата записи kind=verdict в журнале нет."""
    env = gated_env
    step = h72f.feed_entry(env, "evt_f1_0001", sequence_number=1)
    verdict = env.gate.check(step.signal, make_ctx(step.signal, **CTX_FULL))
    digest_before = env.gate.journal.digest()
    snapshot_before = env.gate.state_snapshot()
    for dup_ctx in (None, make_ctx(step.signal, **CTX_FULL),
                    make_ctx(step.signal,
                             state_version=step.signal.state_version_after
                             + 5)):
        with pytest.raises(rg.RiskGateStateError):
            env.gate.check(step.signal, dup_ctx)
    assert env.gate.verdict_for(env.runtime_instance_id,
                                step.signal.signal_sha256) == verdict
    assert env.gate.state_snapshot() == snapshot_before
    assert env.gate.journal.digest() == digest_before
    verdict_records = [record for record
                       in env.gate.journal.journal_for(
                           env.runtime_instance_id)
                       if record["kind"] == "verdict"]
    assert len(verdict_records) == 1


def test_F2_duplicate_input_same_object(gated_env):
    """F-2: повторная передача ТОГО ЖЕ объекта DC-5 (duplicate input) —
    RiskGateStateError (ключ идемпотентности — signal_sha256)."""
    env = gated_env
    step = h72f.feed_entry(env, "evt_f2_0001", sequence_number=1)
    ctx = make_ctx(step.signal, **CTX_FULL)
    env.gate.check(step.signal, ctx)
    with pytest.raises(rg.RiskGateStateError):
        env.gate.check(step.signal, ctx)


def test_F3_indeterminate_occupies_slot(gated_env):
    """F-3: INDETERMINATE — ФИНАЛЬНЫЙ вердикт, занимающий слот
    идемпотентности (RQ-6 A — APPROVED): повторная обработка того же
    сигнала после появления данных ЗАПРЕЩЕНА в текущей эпохе (появление
    данных не отменяет финальность исхода — невидимая подмена вердикта
    исключена)."""
    env = gated_env
    step = h72f.feed_entry(env, "evt_f3_0001", sequence_number=1)
    verdict = env.gate.check(step.signal, None)
    assert verdict.verdict_status == "INDETERMINATE"
    assert env.gate.is_processed(env.runtime_instance_id,
                                 step.signal.signal_sha256)
    with pytest.raises(rg.RiskGateStateError):
        env.gate.check(step.signal, make_ctx(step.signal, **CTX_FULL))
    assert env.gate.verdict_for(env.runtime_instance_id,
                                step.signal.signal_sha256) == verdict


# --- F-4…F-6: ERROR и классы A/B без слота --------------------------------


def test_F4_error_retry_after_fix_single_final_verdict(gated_env):
    """F-4: ERROR-исход НЕ занимает слот: после исправления контекста
    повторная проверка того же signal_sha256 ДОПУСТИМА и даёт ровно
    один финальный вердикт; журнал: несколько integrity-диагностик + не
    более одной записи kind=verdict (инвариант FAIL_CLOSED §4.6)."""
    env = gated_env
    step = h72f.feed_entry(env, "evt_f4_0001", sequence_number=1)
    # две подряд ERROR-попытки с разными чужими контекстами
    verdict_e1 = env.gate.check(step.signal,
                                make_ctx(step.signal,
                                         instrument_id="gazp"))
    verdict_e2 = env.gate.check(step.signal,
                                make_ctx(step.signal,
                                         state_version=step.signal.
                                         state_version_after + 9))
    assert verdict_e1.verdict_status == "ERROR"
    assert verdict_e2.verdict_status == "ERROR"
    assert not env.gate.is_processed(env.runtime_instance_id,
                                     step.signal.signal_sha256)
    # исправленный контекст → единственный финальный вердикт
    verdict_final = env.gate.check(step.signal,
                                   make_ctx(step.signal, **CTX_FULL))
    assert verdict_final.verdict_status == "PERMITTED"
    assert env.gate.is_processed(env.runtime_instance_id,
                                 step.signal.signal_sha256)
    kinds = h72f.journal_kinds_for(env.gate, env.runtime_instance_id)
    assert kinds.count("risk_gate_integrity_violation") == 2
    assert kinds.count("verdict") == 1
    assert kinds[-1] == "verdict"


def test_F5_class_A_no_registry_or_journal_changes(gated_env):
    """F-5: класс A (структурно некорректный контекст) НЕ изменяет ни
    реестр, ни журнал (дельта-проверка снимка и digest); повтор после
    исправления объекта даёт штатный финальный исход."""
    env = gated_env
    step = h72f.feed_entry(env, "evt_f5_0001", sequence_number=1)
    ctx = make_ctx(step.signal, **CTX_FULL)
    h72f.corrupt(ctx, "total_exposure", None)
    snapshot_before = env.gate.state_snapshot()
    digest_before = env.gate.journal.digest()
    with pytest.raises(rg.RiskGateInputError):
        env.gate.check(step.signal, ctx)
    assert env.gate.state_snapshot() == snapshot_before
    assert env.gate.journal.digest() == digest_before
    # исправление объекта (новый валидный контекст) → финальный вердикт
    verdict = env.gate.check(step.signal, make_ctx(step.signal, **CTX_FULL))
    assert verdict.verdict_status == "PERMITTED"


def test_F6_class_B_no_registry_changes(gated_env):
    """F-6: класс B (чужой/несвежий СТРУКТУРНО ВАЛИДНЫЙ контекст) НЕ
    занимает реестр — только audit-only запись журнала; cross-экземп-
    лярные одинаковые сигналы не конфликтуют (изоляция S-5)."""
    env = gated_env
    step = h72f.feed_entry(env, "evt_f6_0001", sequence_number=1)
    registry_before = env.gate.state_snapshot()["instances"][
        env.runtime_instance_id]["processed"]
    verdict = env.gate.check(step.signal,
                             make_ctx(step.signal,
                                      execution_run_id="run_foreign"))
    assert verdict.verdict_status == "ERROR"
    registry_after = env.gate.state_snapshot()["instances"][
        env.runtime_instance_id]["processed"]
    assert registry_after == registry_before


# --- F-7…F-9: RESET ---------------------------------------------------------


def test_F7_reset_clears_registry_and_sets_floor(gated_env):
    """F-7: RESET (DC-2): очистка реестра идемпотентности и floor
    ТОЛЬКО указанного rid; журнал и ранее выданные вердикты сохраняются
    (append-only — S-11); audit-записи reset; после RESET финальный
    вердикт старого сигнала недоступен через verdict_for, но запись
    журнала остаётся; сигнал старой эпохи отклоняется (floor)."""
    env = gated_env
    step = h72f.feed_entry(env, "evt_f7_0001", sequence_number=1)
    verdict = env.gate.check(step.signal, make_ctx(step.signal, **CTX_FULL))
    assert verdict.verdict_status == "PERMITTED"
    journal_digest_before = env.gate.journal.digest()
    notice = h72f.make_reset_notice(step.signal, stream_epoch_after=2)
    env.gate.apply_reset(notice)
    assert env.gate.epoch_floor(env.runtime_instance_id) == 2
    assert not env.gate.is_processed(env.runtime_instance_id,
                                     step.signal.signal_sha256)
    assert env.gate.verdict_for(env.runtime_instance_id,
                                step.signal.signal_sha256) is None
    # журнал сохранён (append-only) + audit-запись reset
    assert env.gate.journal.digest() != journal_digest_before
    assert h72f.journal_kinds_for(env.gate,
                                  env.runtime_instance_id) == \
        ["verdict", "reset"]
    reset_record = env.gate.journal.journal_for(
        env.runtime_instance_id)[-1]
    assert reset_record["payload"]["cleared_signals"] == 1
    assert reset_record["payload"]["reset"]["stream_epoch_after"] == 2
    # сигнал старой эпохи после RESET — RiskGateStateError (S-3/N-14)
    with pytest.raises(rg.RiskGateStateError):
        env.gate.check(step.signal, make_ctx(step.signal, **CTX_FULL))


def test_F8_reset_isolated_per_instance(gated_env):
    """F-8: RESET одного rid НЕ влияет на реестры/floor других rid
    (S-5); одинаковые сигналы разных экземпляров не конфликтуют."""
    env = gated_env
    other_rid = "rti_f8_other"
    env.gate.set_profile(other_rid, h72f.make_profile(h72f.PROFILE_SINGLE_V1))
    # сигнал экземпляра A
    step_a = h72f.feed_entry(env, "evt_f8_a", sequence_number=1)
    env.gate.check(step_a.signal, None)
    # идентичный сигнал экземпляра B (другой rid; иная среда)
    env_b = h72f.attach_gate(h71_env_b())
    env_b.gate.set_profile(other_rid, h72f.make_profile(h72f.PROFILE_SINGLE_V1))
    step_b = h72f.feed_entry(env_b, "evt_f8_a", sequence_number=1)
    assert step_b.signal.signal_kind == "ENTRY_SIGNAL"
    assert step_b.signal.runtime_instance_id == other_rid
    verdict_b = env_b.gate.check(step_b.signal, None)
    assert verdict_b.verdict_status == "INDETERMINATE"
    # RESET экземпляра A не затрагивает B
    notice_a = h72f.make_reset_notice(step_a.signal, stream_epoch_after=5)
    env.gate.apply_reset(notice_a)
    assert env.gate.epoch_floor(env.runtime_instance_id) == 5
    assert env.gate.epoch_floor(other_rid) is None
    assert env_b.gate.is_processed(other_rid, step_b.signal.signal_sha256)
    # и один и тот же signal_sha256 (identical content) в разных
    # экземплярах не конфликтует: реестры изолированы
    assert env.gate.is_processed(env.runtime_instance_id,
                                 step_a.signal.signal_sha256) is False


def h71_env_b():
    """Вторая среда с другим runtime_instance_id (изоляция S-5)."""
    import h7_test_fixtures as h7f
    import h71_test_fixtures as h71f
    return h71f.attach_interpreter(h7f.make_env(
        runtime_instance_id="rti_f8_other"))


def test_F9_repeated_reset_noop_and_stale_reset(gated_env):
    """F-9: повтор того же RESET (runtime_instance_id, stream_epoch_after)
    — идемпотентный no-op + audit-запись kind=reset_repeat (прецедент
    H.7.1); устаревший RESET (stream_epoch_after < floor) —
    RiskGateStateError, состояние не изменяется."""
    env = gated_env
    step = h72f.feed_entry(env, "evt_f9_0001", sequence_number=1)
    env.gate.check(step.signal, None)
    notice = h72f.make_reset_notice(step.signal, stream_epoch_after=3)
    env.gate.apply_reset(notice)
    digest_after_first = env.gate.journal.digest()
    # повтор того же RESET — no-op + audit-запись
    env.gate.apply_reset(notice)
    kinds = h72f.journal_kinds_for(env.gate, env.runtime_instance_id)
    assert kinds[-1] == "reset_repeat"
    assert kinds.count("reset") == 1
    repeat_record = env.gate.journal.journal_for(
        env.runtime_instance_id)[-1]
    assert repeat_record["payload"]["observation"] == "repeat_noop"
    # digest изменился (добавлена audit-запись), состояние реестра — нет
    assert env.gate.journal.digest() != digest_after_first
    assert env.gate.epoch_floor(env.runtime_instance_id) == 3
    # устаревший RESET
    stale = h72f.make_reset_notice(step.signal, stream_epoch_after=2)
    digest_before_stale = env.gate.journal.digest()
    with pytest.raises(rg.RiskGateStateError):
        env.gate.apply_reset(stale)
    assert env.gate.journal.digest() == digest_before_stale
    assert env.gate.epoch_floor(env.runtime_instance_id) == 3


def test_F10_reset_does_not_delete_profile(gated_env):
    """F-10: профиль RESET'ом НЕ удаляется (данные владельца); после
    RESET реестр эпохи пуст — окно законной смены профиля (RQ-9 A) до
    первого сигнала новой эпохи; смена профиля при занятом реестре
    эпохи — RiskGateStateError."""
    env = gated_env
    first_profile = env.gate.profile_for(env.runtime_instance_id)
    step = h72f.feed_entry(env, "evt_f10_0001", sequence_number=1)
    env.gate.check(step.signal, None)   # реестр эпохи занят
    second_profile = h72f.make_profile(
        {"MAX_ACTIVE_POSITIONS": {"enabled": True, "limit": 7}},
        profile_id="p_second")
    with pytest.raises(rg.RiskGateStateError):
        env.gate.set_profile(env.runtime_instance_id, second_profile)
    assert env.gate.profile_for(env.runtime_instance_id) is first_profile
    # RESET открывает окно смены профиля
    notice = h72f.make_reset_notice(step.signal, stream_epoch_after=4)
    env.gate.apply_reset(notice)
    assert env.gate.profile_for(env.runtime_instance_id) is first_profile
    env.gate.set_profile(env.runtime_instance_id, second_profile)
    assert env.gate.profile_for(env.runtime_instance_id) is second_profile


# --- F-11…F-13: чтение состояния и протокол --------------------------------


def test_F11_verdict_for_only_final(gated_env):
    """F-11: verdict_for() возвращает ТОЛЬКО зарегистрированные
    (финальные) вердикты; ERROR-исходы и диагностические записи
    доступны через журнал (append-only)."""
    env = gated_env
    step = h72f.feed_entry(env, "evt_f11_0001", sequence_number=1)
    assert env.gate.verdict_for(env.runtime_instance_id,
                                step.signal.signal_sha256) is None
    env.gate.check(step.signal, make_ctx(step.signal,
                                         instrument_id="gazp"))
    assert env.gate.verdict_for(env.runtime_instance_id,
                                step.signal.signal_sha256) is None
    env.gate.check(step.signal, make_ctx(step.signal, **CTX_FULL))
    assert env.gate.verdict_for(env.runtime_instance_id,
                                step.signal.signal_sha256) is not None


def test_F12_state_snapshot_deterministic(gated_env):
    """F-12: state_snapshot — детерминированный JSON-снимок:
    processed — mapping signal_sha256 → verdict_sha256; повторный
    снимок идентичен; digest журнала стабилен при отсутствии событий."""
    env = gated_env
    step = h72f.feed_entry(env, "evt_f12_0001", sequence_number=1)
    env.gate.check(step.signal, make_ctx(step.signal, **CTX_FULL))
    snap1 = env.gate.state_snapshot()
    snap2 = env.gate.state_snapshot()
    assert snap1 == snap2
    processed = snap1["instances"][env.runtime_instance_id]["processed"]
    sha, verdict_sha = next(iter(processed.items()))
    verdict = env.gate.verdict_for(env.runtime_instance_id, sha)
    assert verdict_sha == verdict.verdict_sha256
    assert snap1["journal_count"] == env.gate.journal.count()


def test_F13_apply_reset_input_protocol(gated_env):
    """F-13: apply_reset с не-ResetNotice объектом — RiskGateInputError;
    недопустимая processing_timestamp — RiskGateInputError; ноль
    побочных эффектов."""
    env = gated_env
    step = h72f.feed_entry(env, "evt_f13_0001", sequence_number=1)
    env.gate.check(step.signal, None)
    snapshot_before = env.gate.state_snapshot()
    with pytest.raises(rg.RiskGateInputError):
        env.gate.apply_reset({"runtime_instance_id": "x"})
    with pytest.raises(rg.RiskGateInputError):
        env.gate.apply_reset(
            h72f.make_reset_notice(step.signal, stream_epoch_after=6),
            processing_timestamp="")
    with pytest.raises(rg.RiskGateInputError):
        env.gate.apply_reset(
            h72f.make_reset_notice(step.signal, stream_epoch_after=6),
            processing_timestamp=42)
    assert env.gate.state_snapshot() == snapshot_before
