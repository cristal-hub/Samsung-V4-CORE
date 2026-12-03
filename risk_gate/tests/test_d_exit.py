# risk_gate/tests/test_d_exit.py
# SAMSUNG V4 — STAGE H.7.2.5. Группа D — EXIT-семантика (ТЗ H.7.2.5 §5
# группа D; ARCHITECTURE §6; RQ-1 A — APPROVED, H.7.2.4;
# H7_2_3_INTEGRATION_PATCH_MAP — контрольные сценарии 7–10; DATA_
# CONTRACTS §2.3.11; FAIL_CLOSED §3.1/§3.2 класс D).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяется: EXIT без профиля; EXIT без RiskContext (context=None
# легален); EXIT с корректным контекстом; EXIT с некорректной
# структурой (класс A — независимо от состояния профиля); EXIT с
# foreign/stale контекстом (класс B); подтверждение, что ENTRY
# risk groups НЕ применяются к EXIT (not_applicable = полный реестр
# шести групп; вердикт EXIT никогда BLOCKED/INDETERMINATE; PERMITTED —
# не команда закрытия: нет полей цены/количества/направления-команды).

from __future__ import annotations

import pytest

import risk_gate as rg

import h6_test_fixtures as h6f
import h7_test_fixtures as h7f
import h71_test_fixtures as h71f
import h72_test_fixtures as h72f
from h72_test_fixtures import CTX_FULL, make_ctx

pytestmark = pytest.mark.infrastructure


@pytest.fixture()
def exit_env():
    """EXIT-среда на принятых exit-блоках каталога (прецедент
    make_exit_env H.7.1) + Risk Gate."""
    env = h72f.make_exit_env()
    ns = h72f.attach_gate(env)
    return ns


def _exit_signal(env, event_id="evt_exit_1", sequence_number=1):
    step = h72f.feed_exit(env, event_id, sequence_number=sequence_number,
                          fired=True)
    return step.signal


# --- D-1…D-3: PASS-through -----------------------------------------------


def test_D1_exit_without_profile_and_context(exit_env):
    """D-1 (сценарий 7 patch map): EXIT + профиль отсутствует +
    context=None → PERMITTED integrity-only (RQ-1 A — APPROVED);
    evaluation_complete=True; risk_policy_*/risk_context_sha256=None —
    без фиктивных хешей; not_applicable = ПОЛНЫЙ реестр шести групп;
    not_evaluated/triggered пусты; ФИНАЛЬНЫЙ слот занят."""
    env = exit_env
    signal = _exit_signal(env)
    verdict = env.gate.check(signal, None)
    assert verdict.verdict_status == "PERMITTED"
    assert verdict.reason_code == "RISK_ALLOWED"
    assert verdict.allowed is True
    assert verdict.evaluation_complete is True
    assert verdict.risk_policy_version is None
    assert verdict.risk_policy_sha256 is None
    assert verdict.risk_context_sha256 is None
    assert verdict.not_applicable_groups == tuple(
        sorted(rg.RISK_CONSTRAINT_GROUPS))
    assert verdict.not_evaluated_groups == ()
    assert verdict.triggered_constraints == ()
    assert verdict.signal_kind == "EXIT_SIGNAL"
    assert env.gate.is_processed(signal.runtime_instance_id,
                                 signal.signal_sha256)
    assert h72f.journal_kinds_for(env.gate,
                                  signal.runtime_instance_id) == \
        ["verdict"]


def test_D2_exit_without_context_with_profile(exit_env):
    """D-2: EXIT + профиль зарегистрирован + context=None → PERMITTED;
    профиль к оценке EXIT НЕ применяется, но фиксируется в вердикте как
    действовавшая политика (risk_policy_*); отсутствие контекста —
    не «незавершённая проверка» (evaluation_complete=True)."""
    env = exit_env
    env.gate.set_profile(env.runtime_instance_id,
                         h72f.make_profile(h72f.PROFILE_FULL_V1))
    signal = _exit_signal(env)
    verdict = env.gate.check(signal, None)
    assert verdict.verdict_status == "PERMITTED"
    assert verdict.risk_policy_version == "risk_policy_v1"
    assert verdict.risk_policy_sha256 == \
        env.gate.profile_for(env.runtime_instance_id).risk_policy_sha256
    assert verdict.risk_context_sha256 is None
    assert verdict.evaluation_complete is True


def test_D3_exit_with_valid_bound_context(exit_env):
    """D-3 (сценарий 8 patch map): EXIT + профиль есть + корректно
    связанный контекст → PERMITTED integrity-only; в verdict
    фиксируется реальный risk_context_sha256; ENTRY-группы не
    оцениваются."""
    env = exit_env
    env.gate.set_profile(env.runtime_instance_id,
                         h72f.make_profile(h72f.PROFILE_FULL_V1))
    signal = _exit_signal(env)
    ctx = make_ctx(signal, **CTX_FULL)
    verdict = env.gate.check(signal, ctx)
    assert verdict.verdict_status == "PERMITTED"
    assert verdict.risk_context_sha256 == ctx.risk_context_sha256
    assert verdict.not_applicable_groups == tuple(
        sorted(rg.RISK_CONSTRAINT_GROUPS))
    assert verdict.triggered_constraints == ()


# --- D-4: класс A на EXIT (независимо от состояния профиля) --------------


def test_D4_exit_malformed_context_class_A(exit_env):
    """D-4 (сценарий 9 patch map): EXIT + повреждённый контекст
    (любое состояние профиля) → RiskGateInputError: вердикт НЕ
    создаётся, запись журнала НЕ пишется, реестр НЕ мутирует;
    EXIT-исключение из ENTRY-риск-групп не освобождает переданный
    контекст от собственного структурного контракта."""
    env = exit_env
    for profile_registered in (False, True):
        env2 = h72f.attach_gate(h72f.make_exit_env())
        if profile_registered:
            env2.gate.set_profile(env2.runtime_instance_id,
                                  h72f.make_profile(h72f.PROFILE_FULL_V1))
        signal = _exit_signal(env2)
        ctx = make_ctx(signal, **CTX_FULL)
        h72f.corrupt(ctx, "consecutive_losses", None)
        snapshot_before = env2.gate.state_snapshot()
        digest_before = env2.gate.journal.digest()
        with pytest.raises(rg.RiskGateInputError):
            env2.gate.check(signal, ctx)
        assert env2.gate.state_snapshot() == snapshot_before
        assert env2.gate.journal.digest() == digest_before
        assert not env2.gate.is_processed(
            signal.runtime_instance_id, signal.signal_sha256)


def test_D5_exit_wrong_object_type(exit_env):
    """D-5: EXIT + не-RiskContext объект — RiskGateInputError (шаг 4
    конвейера; тип объекта — часть собственного контракта контекста)."""
    env = exit_env
    signal = _exit_signal(env)
    snapshot_before = env.gate.state_snapshot()
    with pytest.raises(rg.RiskGateInputError):
        env.gate.check(signal, {"context_id": "pseudo"})
    assert env.gate.state_snapshot() == snapshot_before


# --- D-6: класс B на EXIT (foreign/stale) ---------------------------------


def test_D6_exit_foreign_context_class_B(exit_env):
    """D-6 (сценарий 10 patch map): EXIT + СТРУКТУРНО ВАЛИДНЫЙ чужой
    контекст → ERROR/RISK_INTEGRITY_VIOLATION: audit-only запись, слот
    свободен; строгое поведение (отказ по целостности данных, НЕ
    «ограничение новых входов»); retry после исправления допустим."""
    env = exit_env
    signal = _exit_signal(env)
    foreign = make_ctx(signal, instrument_id="gazp")
    verdict = env.gate.check(signal, foreign)
    assert verdict.verdict_status == "ERROR"
    assert verdict.reason_code == "RISK_INTEGRITY_VIOLATION"
    assert verdict.allowed is False
    # инвариант §2.3.11 выполняется и для ERROR-исхода EXIT
    assert verdict.not_applicable_groups == tuple(
        sorted(rg.RISK_CONSTRAINT_GROUPS))
    assert verdict.not_evaluated_groups == ()
    assert verdict.triggered_constraints == ()
    assert not env.gate.is_processed(signal.runtime_instance_id,
                                     signal.signal_sha256)
    assert h72f.journal_kinds_for(env.gate,
                                  signal.runtime_instance_id) == \
        ["risk_gate_integrity_violation"]
    # (сценарий 11): retry с корректным (отсутствующим) контекстом —
    # ровно один финальный вердикт
    verdict_retry = env.gate.check(signal, None)
    assert verdict_retry.verdict_status == "PERMITTED"
    assert h72f.journal_kinds_for(env.gate,
                                  signal.runtime_instance_id) == [
        "risk_gate_integrity_violation", "verdict"]


def test_D7_exit_stale_context_class_B(exit_env):
    """D-7: EXIT + несвежий (state_version ≠ state_version_after) и
    опережающий (чужая stream_epoch) контекст — ERROR-исход
    RISK_INTEGRITY_VIOLATION; look-ahead исключён (строгое равенство
    F-1); отказ распространяется и на EXIT, ЕСЛИ контекст передан."""
    env = exit_env
    signal = _exit_signal(env)
    stale = make_ctx(signal,
                     state_version=signal.state_version_after + 1)
    verdict = env.gate.check(signal, stale)
    assert verdict.verdict_status == "ERROR"
    assert verdict.reason_code == "RISK_INTEGRITY_VIOLATION"
    signal2 = _exit_signal(env, "evt_exit_2", sequence_number=2)
    foreign_epoch = make_ctx(signal2,
                             stream_epoch=signal2.stream_epoch + 1)
    verdict2 = env.gate.check(signal2, foreign_epoch)
    assert verdict2.verdict_status == "ERROR"


def test_D8_exit_context_absent_is_not_mismatch(exit_env):
    """D-8: если контекст для EXIT не передан — проверять нечего:
    pass-through БЕЗ ERROR (класс D; отсутствие контекста НЕ является
    mismatch — класс B применим ТОЛЬКО к переданному контексту)."""
    env = exit_env
    signal = _exit_signal(env)
    verdict = env.gate.check(signal, None)
    assert verdict.verdict_status == "PERMITTED"
    assert verdict.risk_context_sha256 is None


# --- D-9/D-10: ENTRY-группы не применяются к EXIT -------------------------


def test_D9_exit_ignores_entry_limits(exit_env):
    """D-9: EXIT-риск-группы входа не блокируют: профиль с минимальными
    лимитами + контекст, который при ENTRY дал бы veto по всем
    MAX_*-группам → EXIT всё равно PERMITTED (integrity-only
    pass-through); not_applicable = все шесть; triggered_constraints
    пуст — путь EXIT физически не содержит сравнений с лимитами входа."""
    env = exit_env
    env.gate.set_profile(env.runtime_instance_id, h72f.make_profile({
        "MAX_ACTIVE_POSITIONS": {"enabled": True, "limit": 0},
        "MAX_POSITIONS_PER_INSTRUMENT": {"enabled": True, "limit": 0},
        "MAX_INSTRUMENT_EXPOSURE": {"enabled": True, "limit": 0.0},
        "MAX_TOTAL_EXPOSURE": {"enabled": True, "limit": 0.0},
        "MAX_CONSECUTIVE_LOSSES": {"enabled": True, "limit": 0},
        "MIN_PERIOD_PNL": {"enabled": True, "limit": 10**9},
    }))
    signal = _exit_signal(env)
    # тот же контекст для ENTRY-сигнала дал бы BLOCKED по всем MAX_*
    ctx = make_ctx(signal, **{
        **CTX_FULL,
        "active_positions_count": 50,
        "instrument_positions_count": 50,
        "instrument_exposure": 10**9,
        "total_exposure": 10**9,
        "consecutive_losses": 50,
        "period_pnl": -10**6,
    })
    verdict = env.gate.check(signal, ctx)
    assert verdict.verdict_status == "PERMITTED"
    assert verdict.reason_code == "RISK_ALLOWED"
    assert verdict.not_applicable_groups == tuple(
        sorted(rg.RISK_CONSTRAINT_GROUPS))
    assert verdict.triggered_constraints == ()
    assert verdict.not_evaluated_groups == ()
    # (контрольное зеркало: тот же профиль/контекст на ENTRY даёт
    # BLOCKED — доказательство, что ограничения применимы только к
    # ENTRY-пути)
    entry_env = h72f.attach_gate(
        h71f.attach_interpreter(h7f.make_env()))
    entry_env.gate.set_profile(entry_env.runtime_instance_id,
                               env.gate.profile_for(
                                   env.runtime_instance_id))
    step = h72f.feed_entry(entry_env, "evt_d9_entry", sequence_number=1)
    # (контекст для ENTRY обязан быть связан с ENTRY-сигналом)
    entry_ctx = make_ctx(step.signal, **{
        "provided_sections": ctx.provided_sections,
        "active_positions_count": 50,
        "instrument_positions_count": 50,
        "instrument_exposure": 10**9,
        "total_exposure": 10**9,
        "consecutive_losses": 50,
        "period_pnl": -10**6,
    })
    entry_verdict = entry_env.gate.check(step.signal, entry_ctx)
    assert entry_verdict.verdict_status == "BLOCKED"
    assert entry_verdict.reason_code == "RISK_LIMIT_EXCEEDED"


def test_D10_exit_never_blocked_or_indeterminate(exit_env):
    """D-10: BLOCKED/INDETERMINATE для EXIT не существуют: при любом
    состоянии профиля и контекста исход EXIT ∈ {PERMITTED, ERROR}
    (инвариант §2.3.11); вердикт EXIT не содержит полей команды (нет
    цены/количества/направления) — PERMITTED для EXIT не является
    командой закрытия позиции."""
    env = exit_env
    env.gate.set_profile(env.runtime_instance_id,
                         h72f.make_profile(h72f.PROFILE_FULL_V1))
    # отдельный СВЕЖИЙ сигнал для каждого варианта контекста (повтор
    # финального сигнала запрещён — RQ-6/идемпотентность)
    cases = (
        ("evt_d10_none", None),
        ("evt_d10_valid", "VALID"),
        ("evt_d10_stale", "STALE"),
    )
    for index, (event_id, mode) in enumerate(cases, start=1):
        signal = _exit_signal(env, event_id, sequence_number=index)
        if mode is None:
            ctx = None
        elif mode == "VALID":
            ctx = make_ctx(signal, **CTX_FULL)
        else:
            ctx = make_ctx(signal,
                           state_version=signal.state_version_after + 2)
        verdict = env.gate.check(signal, ctx)
        assert verdict.verdict_status in ("PERMITTED", "ERROR")
    # PERMITTED — только разрешение передачи: в вердикте нет полей
    # цены/количества/направления-команды (проверка по audit-записи
    # kind=verdict EXIT PERMITTED)
    sample = None
    for record in env.gate.journal.journal_for(env.runtime_instance_id):
        if record["kind"] == "verdict" and \
                record["payload"]["signal_kind"] == "EXIT_SIGNAL" and \
                record["payload"]["verdict_status"] == "PERMITTED":
            sample = record["payload"]
            break
    assert sample is not None
    for forbidden in ("price", "quantity", "side", "direction",
                      "order_id", "position_id"):
        assert forbidden not in sample
