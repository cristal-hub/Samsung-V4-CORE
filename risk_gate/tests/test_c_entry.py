# risk_gate/tests/test_c_entry.py
# SAMSUNG V4 — STAGE H.7.2.5. Группа C — ENTRY-конвейер (ТЗ H.7.2.5 §5
# группа C; ARCHITECTURE §4 шаги 7–8; H7_2_3_CANONICAL_EVALUATION_
# PRECEDENCE §2/§3; H7_2_3_INTEGRATION_PATCH_MAP — контрольные
# сценарии 1–6, 11, 12; RISK_POLICY_MODEL §3; RQ-2/RQ-3/RQ-6/RQ-12 —
# APPROVED, H.7.2.4).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяется: ENTRY без профиля (BLOCKED/RISK_POLICY_ABSENT —
# финальный, регистрируется); ENTRY с корректным профилем; прохождение
# всех обязательных групп; блокировка при срабатывании лимита (veto;
# triggered_constraints {group_code, observed, limit}); INDETERMINATE
# при недостатке обязательных данных; отсутствие ложного PASS; порядок
# оценки групп lex; канонический приоритет классов A/B над
# RISK_POLICY_ABSENT; семантика MIN_PERIOD_PNL; disabled/absent группы
# в not_applicable; retry после класс B.

from __future__ import annotations

import pytest

import risk_gate as rg

import h6_test_fixtures as h6f
import h72_test_fixtures as h72f
from h72_test_fixtures import CTX_FULL, make_ctx

pytestmark = pytest.mark.infrastructure


# --- C-1…C-2: ENTRY без профиля / с профилем ----------------------------


def test_C1_entry_without_profile(h72_env):
    """C-1 (сценарий 1 patch map): ENTRY + профиль отсутствует +
    context=None → BLOCKED/RISK_POLICY_ABSENT (fail-closed —
    преемственность DC-6 H.6.2); ФИНАЛЬНЫЙ слот занят; запись журнала
    kind=verdict; risk_policy_*/risk_context_sha256=None (без
    фиктивных хешей); not_applicable = полный реестр шести групп."""
    env = h72_env
    step = h72f.feed_entry(env, "evt_c1_0001", sequence_number=1)
    verdict = env.gate.check(step.signal, None)
    assert verdict.verdict_status == "BLOCKED"
    assert verdict.reason_code == "RISK_POLICY_ABSENT"
    assert verdict.allowed is False
    assert verdict.evaluation_complete is False
    assert verdict.risk_policy_version is None
    assert verdict.risk_policy_sha256 is None
    assert verdict.risk_context_sha256 is None
    assert verdict.not_applicable_groups == tuple(
        sorted(rg.RISK_CONSTRAINT_GROUPS))
    assert verdict.not_evaluated_groups == ()
    assert verdict.triggered_constraints == ()
    assert env.gate.is_processed(env.runtime_instance_id,
                                 step.signal.signal_sha256)
    assert h72f.journal_kinds_for(env.gate,
                                  env.runtime_instance_id) == ["verdict"]
    # (сценарий 12): повтор финального сигнала запрещён
    with pytest.raises(rg.RiskGateStateError):
        env.gate.check(step.signal, None)


def test_C2_entry_without_profile_with_bound_context(h72_env):
    """C-2 (сценарий 4 patch map): ENTRY + профиль отсутствует +
    корректно связанный контекст → BLOCKED/RISK_POLICY_ABSENT
    (финальный); проверка целостности переданного контекста не отменяет
    fail-closed при отсутствии политики; sha контекста зафиксирован."""
    env = h72_env
    step = h72f.feed_entry(env, "evt_c2_0001", sequence_number=1)
    ctx = make_ctx(step.signal, **CTX_FULL)
    verdict = env.gate.check(step.signal, ctx)
    assert verdict.verdict_status == "BLOCKED"
    assert verdict.reason_code == "RISK_POLICY_ABSENT"
    assert verdict.risk_context_sha256 == ctx.risk_context_sha256
    assert env.gate.is_processed(env.runtime_instance_id,
                                 step.signal.signal_sha256)


def test_C3_entry_with_profile_passes_all_groups(h72_env):
    """C-3: ENTRY + корректный профиль + полный связанный контекст →
    PERMITTED/RISK_ALLOWED (все обязательные группы пройдены);
    allowed=True; evaluation_complete=True; not_evaluated пуст;
    disabled/absent группы — в not_applicable."""
    env = h72_env
    env.gate.set_profile(env.runtime_instance_id,
                         h72f.make_profile(h72f.PROFILE_FULL_V1))
    step = h72f.feed_entry(env, "evt_c3_0001", sequence_number=1)
    verdict = env.gate.check(step.signal, make_ctx(step.signal, **CTX_FULL))
    assert verdict.verdict_status == "PERMITTED"
    assert verdict.reason_code == "RISK_ALLOWED"
    assert verdict.allowed is True
    assert verdict.evaluation_complete is True
    assert verdict.not_evaluated_groups == ()
    assert verdict.triggered_constraints == ()
    assert verdict.not_applicable_groups == ()
    assert verdict.risk_policy_sha256 == \
        env.gate.profile_for(env.runtime_instance_id).risk_policy_sha256
    assert verdict.risk_policy_version == \
        env.gate.profile_for(env.runtime_instance_id).risk_policy_version


# --- C-4…C-6: veto по лимиту, INDETERMINATE, отсутствие ложного PASS ----


def test_C4_entry_limit_veto_blocks(h72_env):
    """C-4: сработавший лимит → BLOCKED/RISK_LIMIT_EXCEEDED с
    структурированной записью {group_code, observed, limit} (без
    свободного текста); allowed=False; evaluation_complete=True
    (проверка состоялась достоверно)."""
    env = h72_env
    env.gate.set_profile(env.runtime_instance_id,
                         h72f.make_profile(h72f.PROFILE_SINGLE_V1))
    step = h72f.feed_entry(env, "evt_c4_0001", sequence_number=1)
    ctx = make_ctx(step.signal,
                   provided_sections=("PORTFOLIO_POSITIONS",),
                   active_positions_count=9, instrument_positions_count=1)
    verdict = env.gate.check(step.signal, ctx)
    assert verdict.verdict_status == "BLOCKED"
    assert verdict.reason_code == "RISK_LIMIT_EXCEEDED"
    assert verdict.allowed is False
    assert verdict.evaluation_complete is True
    assert len(verdict.triggered_constraints) == 1
    entry = dict(verdict.triggered_constraints[0])
    assert entry == {"group_code": "MAX_ACTIVE_POSITIONS",
                     "observed": 9, "limit": 5}
    assert verdict.not_evaluated_groups == ()
    assert env.gate.is_processed(env.runtime_instance_id,
                                 step.signal.signal_sha256)


def test_C5_entry_missing_data_indeterminate(h72_env):
    """C-5 (сценарий 6 patch map): ENTRY + профиль есть + обязательные
    данные включённых групп отсутствуют (context=None / раздел не
    объявлен) → INDETERMINATE/RISK_STATE_UNAVAILABLE; группы — в
    not_evaluated_groups (lex); ФИНАЛЬНЫЙ слот занят (RQ-6: повтор
    запрещён даже после доставки данных); отсутствующие данные НИКОГДА
    не интерпретируются как ноль."""
    env = h72_env
    env.gate.set_profile(env.runtime_instance_id,
                         h72f.make_profile(h72f.PROFILE_SINGLE_V1))
    # context=None («максимально неполный»)
    step = h72f.feed_entry(env, "evt_c5_0001", sequence_number=1)
    verdict = env.gate.check(step.signal, None)
    assert verdict.verdict_status == "INDETERMINATE"
    assert verdict.reason_code == "RISK_STATE_UNAVAILABLE"
    assert verdict.allowed is False
    assert verdict.evaluation_complete is False
    assert verdict.not_evaluated_groups == ("MAX_ACTIVE_POSITIONS",)
    assert verdict.triggered_constraints == ()
    assert env.gate.is_processed(env.runtime_instance_id,
                                 step.signal.signal_sha256)
    # (RQ-6 A): повтор того же сигнала после «доставки данных» запрещён
    with pytest.raises(rg.RiskGateStateError):
        env.gate.check(step.signal, make_ctx(step.signal, **CTX_FULL))
    # раздел не объявлен в структурно валидном контексте
    step2 = h72f.feed_entry(env, "evt_c5_0002", sequence_number=2)
    verdict2 = env.gate.check(
        step2.signal, make_ctx(step2.signal,
                               provided_sections=("TOTAL_EXPOSURE",),
                               total_exposure=10.0))
    assert verdict2.verdict_status == "INDETERMINATE"
    assert verdict2.not_evaluated_groups == ("MAX_ACTIVE_POSITIONS",)


def test_C6_entry_no_false_pass(h72_env):
    """C-6: отсутствие ложного PASS: при невозможности достоверно
    проверить обязательное ограничение ENTRY НЕ разрешается —
    allowed=False в INDETERMINATE/BLOCKED; «данных нет» ≠ «риск ноль»;
    нулевое значение — достоверные данные (None ≠ 0)."""
    env = h72_env
    env.gate.set_profile(env.runtime_instance_id,
                         h72f.make_profile(h72f.PROFILE_SINGLE_V1))
    step = h72f.feed_entry(env, "evt_c6_0001", sequence_number=1)
    assert env.gate.check(step.signal, None).allowed is False
    step2 = h72f.feed_entry(env, "evt_c6_0002", sequence_number=2)
    assert env.gate.check(step2.signal,
                          make_ctx(step2.signal)).allowed is False
    # нулевое значение — ДОСТОВЕРНЫЕ данные (проверка проводится)
    step3 = h72f.feed_entry(env, "evt_c6_0003", sequence_number=3)
    verdict3 = env.gate.check(step3.signal, make_ctx(
        step3.signal, provided_sections=("PORTFOLIO_POSITIONS",),
        active_positions_count=0, instrument_positions_count=0))
    assert verdict3.verdict_status == "PERMITTED"


def test_C7_zero_enabled_groups_explicit_config(h72_env):
    """C-7: профиль со ВСЕМИ группами явно отключёнными (явная
    конфигурация RQ-12 — acceptance/test) → PERMITTED без риск-групп;
    not_applicable = все шесть групп; видно в аудите
    (risk_policy_sha256 в вердикте)."""
    env = h72_env
    env.gate.set_profile(env.runtime_instance_id,
                         h72f.make_profile(h72f.PROFILE_ALL_DISABLED_V1))
    step = h72f.feed_entry(env, "evt_c7_0001", sequence_number=1)
    verdict = env.gate.check(step.signal, None)
    assert verdict.verdict_status == "PERMITTED"
    assert verdict.reason_code == "RISK_ALLOWED"
    assert verdict.evaluation_complete is True
    assert verdict.not_applicable_groups == tuple(
        sorted(rg.RISK_CONSTRAINT_GROUPS))
    assert verdict.risk_policy_sha256 is not None


def test_C8_disabled_group_in_not_applicable(h72_env):
    """C-8: смешанный профиль — включённые группы оцениваются,
    отключённые/отсутствующие попадают в not_applicable_groups (порядок
    lex); включённая группа НИКОГДА не входит в not_applicable
    (инвариант §2.3.12)."""
    env = h72_env
    env.gate.set_profile(env.runtime_instance_id, h72f.make_profile({
        "MAX_ACTIVE_POSITIONS": {"enabled": True, "limit": 5},
        "MIN_PERIOD_PNL": {"enabled": False, "limit": -10000.0},
    }))
    step = h72f.feed_entry(env, "evt_c8_0001", sequence_number=1)
    verdict = env.gate.check(step.signal, make_ctx(
        step.signal, provided_sections=("PORTFOLIO_POSITIONS",),
        active_positions_count=1, instrument_positions_count=1))
    assert verdict.verdict_status == "PERMITTED"
    assert verdict.not_applicable_groups == ("MAX_CONSECUTIVE_LOSSES",
                                             "MAX_INSTRUMENT_EXPOSURE",
                                             "MAX_POSITIONS_PER_INSTRUMENT",
                                             "MAX_TOTAL_EXPOSURE",
                                             "MIN_PERIOD_PNL")
    assert "MAX_ACTIVE_POSITIONS" not in verdict.not_applicable_groups


def test_C9_groups_evaluated_in_lex_order(h72_env):
    """C-9: канонический порядок оценки групп (lex по коду группы):
    triggered_constraints в lex-порядке при нескольких сработавших
    лимитах; наблюдаемые значения — ТОЛЬКО из RiskContext."""
    env = h72_env
    env.gate.set_profile(env.runtime_instance_id, h72f.make_profile({
        "MAX_ACTIVE_POSITIONS": {"enabled": True, "limit": 5},
        "MAX_CONSECUTIVE_LOSSES": {"enabled": True, "limit": 3},
        "MAX_INSTRUMENT_EXPOSURE": {"enabled": True, "limit": 100.0},
        "MAX_POSITIONS_PER_INSTRUMENT": {"enabled": True, "limit": 2},
        "MAX_TOTAL_EXPOSURE": {"enabled": True, "limit": 500.0},
        "MIN_PERIOD_PNL": {"enabled": True, "limit": -10000.0},
    }))
    step = h72f.feed_entry(env, "evt_c9_0001", sequence_number=1)
    ctx = make_ctx(step.signal,
                   provided_sections=("CONSECUTIVE_LOSSES",
                                      "CUMULATIVE_RESULT",
                                      "INSTRUMENT_EXPOSURE",
                                      "PORTFOLIO_POSITIONS",
                                      "TOTAL_EXPOSURE"),
                   active_positions_count=10,
                   instrument_positions_count=1,
                   instrument_exposure=10.0,
                   total_exposure=10.0,
                   period_pnl=10.0,
                   consecutive_losses=7)
    verdict = env.gate.check(step.signal, ctx)
    assert verdict.verdict_status == "BLOCKED"
    assert verdict.reason_code == "RISK_LIMIT_EXCEEDED"
    codes = [entry["group_code"] for entry in verdict.triggered_constraints]
    assert codes == sorted(codes)
    assert codes == ["MAX_ACTIVE_POSITIONS", "MAX_CONSECUTIVE_LOSSES"]
    observed = {entry["group_code"]: entry["observed"]
                for entry in verdict.triggered_constraints}
    assert observed["MAX_ACTIVE_POSITIONS"] == 10
    assert observed["MAX_CONSECUTIVE_LOSSES"] == 7


def test_C10_min_period_pnl_semantics(h72_env):
    """C-10: семантика MIN_PERIOD_PNL (единственная, фиксированная):
    ENTRY запрещён при observed < limit; пол PnL может быть
    отрицательным; наблюдаемое ≥ пол — группа пройдена."""
    env = h72_env
    env.gate.set_profile(env.runtime_instance_id, h72f.make_profile({
        "MIN_PERIOD_PNL": {"enabled": True, "limit": -1000.0},
    }))
    # observed < limit → сработала
    step = h72f.feed_entry(env, "evt_c10_0001", sequence_number=1)
    verdict = env.gate.check(step.signal, make_ctx(
        step.signal, provided_sections=("CUMULATIVE_RESULT",),
        period_pnl=-1001.0))
    assert verdict.verdict_status == "BLOCKED"
    assert verdict.reason_code == "RISK_LIMIT_EXCEEDED"
    assert dict(verdict.triggered_constraints[0]) == {
        "group_code": "MIN_PERIOD_PNL", "observed": -1001.0,
        "limit": -1000.0}
    # observed == limit → пройдена (строгое «<»)
    step2 = h72f.feed_entry(env, "evt_c10_0002", sequence_number=2)
    verdict2 = env.gate.check(step2.signal, make_ctx(
        step2.signal, provided_sections=("CUMULATIVE_RESULT",),
        period_pnl=-1000.0))
    assert verdict2.verdict_status == "PERMITTED"
    # положительный PnL — пройдена
    step3 = h72f.feed_entry(env, "evt_c10_0003", sequence_number=3)
    verdict3 = env.gate.check(step3.signal, make_ctx(
        step3.signal, provided_sections=("CUMULATIVE_RESULT",),
        period_pnl=50.0))
    assert verdict3.verdict_status == "PERMITTED"


# --- C-11…C-13: канонический приоритет классов A/B (patch map 2/3/5) -----


def test_C11_class_B_precedence_over_policy_absent(h72_env):
    """C-11 (сценарий 3 patch map): ENTRY + профиль отсутствует +
    структурно валидный чужой/несвежий контекст → ERROR/
    RISK_INTEGRITY_VIOLATION (audit-only, слот свободен) — класс B
    приоритетнее RISK_POLICY_ABSENT; отсутствие профиля не обходит и
    не подменяет проверку целостности переданного контекста."""
    env = h72_env
    step = h72f.feed_entry(env, "evt_c11_0001", sequence_number=1)
    foreign = make_ctx(step.signal, instrument_id="gazp")
    verdict = env.gate.check(step.signal, foreign)
    assert verdict.verdict_status == "ERROR"
    assert verdict.reason_code == "RISK_INTEGRITY_VIOLATION"
    assert not env.gate.is_processed(env.runtime_instance_id,
                                     step.signal.signal_sha256)
    assert h72f.journal_kinds_for(env.gate,
                                  env.runtime_instance_id) == \
        ["risk_gate_integrity_violation"]
    # retry с исправленным контекстом даёт единственный финальный
    # вердикт (сценарий 11 patch map)
    step_retry = h72f.feed_entry(env, "evt_c11_0002", sequence_number=2)
    fixed = make_ctx(step_retry.signal, **CTX_FULL)
    verdict_retry = env.gate.check(step_retry.signal, fixed)
    assert verdict_retry.verdict_status == "BLOCKED"
    assert verdict_retry.reason_code == "RISK_POLICY_ABSENT"
    assert h72f.journal_kinds_for(env.gate,
                                  env.runtime_instance_id) == [
        "risk_gate_integrity_violation", "verdict"]


def test_C12_class_B_with_profile_present(h72_env):
    """C-12 (сценарий 5 patch map): ENTRY + профиль есть + чужой/
    несвежий контекст → ERROR/RISK_INTEGRITY_VIOLATION (слот свободен);
    включённые группы профиля — в not_evaluated («проверка требовалась,
    но не состоялась»), отключённые/отсутствующие — в not_applicable
    (инвариант §2.3.12: включённая группа не входит в
    not_applicable_groups)."""
    env = h72_env
    env.gate.set_profile(env.runtime_instance_id, h72f.make_profile({
        "MAX_ACTIVE_POSITIONS": {"enabled": True, "limit": 5},
        "MIN_PERIOD_PNL": {"enabled": False, "limit": -10000.0},
    }))
    step = h72f.feed_entry(env, "evt_c12_0001", sequence_number=1)
    stale = make_ctx(step.signal,
                     state_version=step.signal.state_version_after + 4)
    verdict = env.gate.check(step.signal, stale)
    assert verdict.verdict_status == "ERROR"
    assert verdict.reason_code == "RISK_INTEGRITY_VIOLATION"
    assert verdict.not_evaluated_groups == ("MAX_ACTIVE_POSITIONS",)
    assert "MIN_PERIOD_PNL" in verdict.not_applicable_groups
    assert "MAX_ACTIVE_POSITIONS" not in verdict.not_applicable_groups
    assert not env.gate.is_processed(env.runtime_instance_id,
                                     step.signal.signal_sha256)


def test_C13_class_A_precedence_over_policy_absent(h72_env):
    """C-13 (сценарий 2 patch map): ENTRY + профиль отсутствует +
    повреждённый контекст → RiskGateInputError: вердикт НЕ создаётся,
    запись журнала НЕ пишется, реестр НЕ мутирует; класс A выполняется
    ДО вывода RISK_POLICY_ABSENT и не зависит от наличия профиля."""
    env = h72_env
    step = h72f.feed_entry(env, "evt_c13_0001", sequence_number=1)
    ctx = make_ctx(step.signal, **CTX_FULL)
    h72f.corrupt(ctx, "instrument_positions_count", None)
    snapshot_before = env.gate.state_snapshot()
    digest_before = env.gate.journal.digest()
    with pytest.raises(rg.RiskGateInputError):
        env.gate.check(step.signal, ctx)
    assert env.gate.state_snapshot() == snapshot_before
    assert env.gate.journal.digest() == digest_before
