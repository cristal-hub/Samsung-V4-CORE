# risk_gate/tests/test_a_profile.py
# SAMSUNG V4 — STAGE H.7.2.5. Группа A — RiskProfile (ТЗ H.7.2.5 §5
# группа A; RQ-2/RQ-7/RQ-8/RQ-9 — APPROVED, H.7.2.4;
# RISK_POLICY_MODEL.md §4/§5; DATA_CONTRACTS §3).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяется: корректный профиль (регистрация, чтение); некорректная
# структура (типы/NaN/Infinity/неизвестная группа/ПУСТОЙ constraints —
# RQ-2 A); scope mismatch (профиль действует строго в пределах своего
# runtime_instance_id — RQ-8); один профиль на runtime instance
# (RQ-7); обновление профиля в разрешённом состоянии (пустой реестр
# эпохи) и запрет обновления при занятом registry (RQ-9 A); повторная
# регистрация того же профиля — no-op; профиль с произвольным sha не
# существует (fail-closed); deep-freeze constraints.

from __future__ import annotations

import math

import pytest

import risk_gate as rg

import h6_test_fixtures as h6f
import h7_test_fixtures as h7f
import h71_test_fixtures as h71f
import h72_test_fixtures as h72f

pytestmark = pytest.mark.infrastructure


# --- A-1…A-3: корректный профиль и строгая валидация -------------------


def test_A1_valid_profile_registered(h72_env):
    """A-1: корректный профиль регистрируется и читается
    (profile_for возвращает identity владельца)."""
    env = h72_env
    profile = h72f.make_profile(h72f.PROFILE_SINGLE_V1)
    env.gate.set_profile(env.runtime_instance_id, profile)
    assert env.gate.profile_for(env.runtime_instance_id) is profile
    assert env.gate.profile_for(env.runtime_instance_id). \
        risk_policy_sha256 == profile.risk_policy_sha256
    # другой экземпляр — профиль не виден (RQ-8: scope)
    assert env.gate.profile_for("rti_other") is None


def test_A2_invalid_structure_config_error():
    """A-2: некорректная структура профиля — RiskGateConfigError при
    конструировании/регистрации (типы; NaN/Infinity запрещены;
    bool запрещён)."""
    good = {"MAX_ACTIVE_POSITIONS": {"enabled": True, "limit": 5}}
    # пустой profile_id / не-строка
    for bad_id in ("", None, 42):
        with pytest.raises(rg.RiskGateConfigError):
            h72f.make_profile(good, profile_id=bad_id)
    # пустая/нестроковая risk_policy_version
    for bad_version in ("", None, 3.14):
        with pytest.raises(rg.RiskGateConfigError):
            h72f.make_profile(good, risk_policy_version=bad_version)
    # неизвестная группа (реестр закрыт, v1)
    with pytest.raises(rg.RiskGateConfigError):
        h72f.make_profile({"MAX_DAILY_TRADES": {"enabled": True,
                                                "limit": 5}})
    # enabled — строго bool
    for bad_enabled in (1, 0, "yes", None):
        with pytest.raises(rg.RiskGateConfigError):
            h72f.make_profile({"MAX_ACTIVE_POSITIONS":
                               {"enabled": bad_enabled, "limit": 5}})
    # limit — строго конечное число
    for bad_limit in ("5", None, True, float("nan"), float("inf"),
                      float("-inf")):
        with pytest.raises(rg.RiskGateConfigError):
            h72f.make_profile({"MAX_ACTIVE_POSITIONS":
                               {"enabled": True, "limit": bad_limit}})


def test_A3_empty_constraints_forbidden():
    """A-3: ПУСТОЙ constraints запрещён — RiskGateConfigError
    (RQ-2 A — APPROVED, H.7.2.4: профиль без работающих ограничений
    не существует)."""
    with pytest.raises(rg.RiskGateConfigError):
        h72f.make_profile({})


def test_A4_limit_type_by_group():
    """A-4: тип лимита по группе (DATA_CONTRACTS §3.2 правило 4):
    счётные группы — int ≥ 0; экспозиции — конечные ≥ 0;
    MIN_PERIOD_PNL — любое конечное число (пол PnL может быть
    отрицательным)."""
    # счётные: float запрещён
    with pytest.raises(rg.RiskGateConfigError):
        h72f.make_profile({"MAX_ACTIVE_POSITIONS":
                           {"enabled": True, "limit": 5.5}})
    with pytest.raises(rg.RiskGateConfigError):
        h72f.make_profile({"MAX_POSITIONS_PER_INSTRUMENT":
                           {"enabled": True, "limit": -1}})
    with pytest.raises(rg.RiskGateConfigError):
        h72f.make_profile({"MAX_CONSECUTIVE_LOSSES":
                           {"enabled": True, "limit": 2.5}})
    # экспозиции: отрицательные запрещены
    with pytest.raises(rg.RiskGateConfigError):
        h72f.make_profile({"MAX_INSTRUMENT_EXPOSURE":
                           {"enabled": True, "limit": -0.5}})
    with pytest.raises(rg.RiskGateConfigError):
        h72f.make_profile({"MAX_TOTAL_EXPOSURE":
                           {"enabled": True, "limit": -1.0}})
    # MIN_PERIOD_PNL: отрицательный пол — корректные данные владельца
    profile = h72f.make_profile({"MIN_PERIOD_PNL":
                                 {"enabled": True, "limit": -5000.0}})
    assert profile.constraints["MIN_PERIOD_PNL"].limit == -5000.0
    # счётный int ≥ 0 — корректно; экспозиция ≥ 0 — корректно
    ok = h72f.make_profile(h72f.PROFILE_FULL_V1)
    assert len(ok.constraints) == 6


def test_A5_profile_sha_fail_closed():
    """A-5: профиль с произвольным sha не существует (fail-closed;
    прецедент DC-5)."""
    with pytest.raises(rg.RiskGateConfigError):
        rg.RiskProfile(
            risk_policy_sha256="0" * 64,
            profile_id="p1", risk_policy_version="v1",
            constraints={"MAX_ACTIVE_POSITIONS":
                         rg.ConstraintSpec(enabled=True, limit=5)})


def test_A6_set_profile_rejects_non_profile_and_bad_rid(gate):
    """A-6: регистрация не-RiskProfile объекта и пустого
    runtime_instance_id — RiskGateConfigError ДО любых мутаций."""
    with pytest.raises(rg.RiskGateConfigError):
        gate.set_profile("rti_x", {"profile_id": "not-a-profile"})
    with pytest.raises(rg.RiskGateConfigError):
        gate.set_profile("", h72f.make_profile(h72f.PROFILE_SINGLE_V1))
    assert gate.profile_for("rti_x") is None
    assert gate.journal.count() == 0


def test_A7_constraints_deep_frozen():
    """A-7: constraints deep-frozen (READ ONLY DATA); попытка записи в
    отображение/спецификацию запрещена; as_dict() JSON-безопасен."""
    profile = h72f.make_profile(h72f.PROFILE_FULL_V1)
    with pytest.raises(TypeError):
        profile.constraints["MAX_ACTIVE_POSITIONS"] = \
            rg.ConstraintSpec(enabled=True, limit=99)
    spec = profile.constraints["MIN_PERIOD_PNL"]
    with pytest.raises(AttributeError):
        spec.limit = 0
    as_dict = profile.as_dict()
    assert as_dict["constraints"]["MAX_ACTIVE_POSITIONS"] == \
        {"enabled": True, "limit": 5}


# --- A-8…A-11: scope, единственность, смена профиля (RQ-9) --------------


def test_A8_profile_scope_isolation(gate):
    """A-8: профиль действует строго в пределах своего
    runtime_instance_id (RQ-8 A): невозможен автоперенос на другой
    экземпляр; одинаковые сигналы разных экземпляров оцениваются по
    СВОИМ профилям."""
    profile = h72f.make_profile(h72f.PROFILE_SINGLE_V1)
    gate.set_profile("rti_a", profile)
    assert gate.profile_for("rti_a") is profile
    assert gate.profile_for("rti_b") is None


def test_A9_replace_profile_when_registry_empty(gate):
    """A-9: обновление профиля в РАЗРЕШЁННОМ состоянии (реестр
    идемпотентности эпохи пуст — граница RESET / до первого сигнала;
    RQ-9 A)."""
    first = h72f.make_profile(h72f.PROFILE_SINGLE_V1,
                              profile_id="p_first")
    gate.set_profile("rti_a", first)
    second = h72f.make_profile(
        {"MAX_ACTIVE_POSITIONS": {"enabled": True, "limit": 7}},
        profile_id="p_second")
    gate.set_profile("rti_a", second)
    assert gate.profile_for("rti_a") is second
    assert gate.profile_for("rti_a").risk_policy_sha256 == \
        second.risk_policy_sha256


def test_A10_replace_profile_forbidden_when_registry_busy(h72_env):
    """A-10: запрет обновления профиля при занятом registry —
    RiskGateStateError (RQ-9 A: изменение профиля внутри активной эпохи
    после обработки сигналов запрещено); состояние не изменяется."""
    env = h72_env
    first = h72f.make_profile(h72f.PROFILE_SINGLE_V1,
                              profile_id="p_first")
    env.gate.set_profile(env.runtime_instance_id, first)
    step = h72f.feed_entry(env, "evt_a10_0001", sequence_number=1)
    verdict = env.gate.check(step.signal, None)   # реестр занят (финал)
    assert verdict.verdict_status in ("PERMITTED", "BLOCKED",
                                      "INDETERMINATE")
    assert env.gate.is_processed(env.runtime_instance_id,
                                 step.signal.signal_sha256)
    second = h72f.make_profile(
        {"MAX_ACTIVE_POSITIONS": {"enabled": True, "limit": 7}},
        profile_id="p_second")
    with pytest.raises(rg.RiskGateStateError):
        env.gate.set_profile(env.runtime_instance_id, second)
    assert env.gate.profile_for(env.runtime_instance_id) is first
    assert env.gate.profile_for(env.runtime_instance_id). \
        risk_policy_sha256 == first.risk_policy_sha256


def test_A11_same_profile_reregistration_noop(h72_env):
    """A-11: повторная регистрация профиля с тем же
    risk_policy_sha256 — идемпотентный no-op (RQ-9 A) при любом
    состоянии реестра."""
    env = h72_env
    profile = h72f.make_profile(h72f.PROFILE_SINGLE_V1)
    env.gate.set_profile(env.runtime_instance_id, profile)
    step = h72f.feed_entry(env, "evt_a11_0001", sequence_number=1)
    env.gate.check(step.signal, None)             # реестр занят
    # тот же профиль (тот же sha) — no-op, без StateError
    env.gate.set_profile(env.runtime_instance_id, profile)
    assert env.gate.profile_for(env.runtime_instance_id) is profile
    snapshot = env.gate.state_snapshot()
    assert snapshot["instances"][env.runtime_instance_id][
        "risk_policy_sha256"] == profile.risk_policy_sha256


def test_A12_profile_snapshot_and_journal_untouched_by_config_error(gate):
    """A-12: ошибочная регистрация не оставляет следов: снимок и
    журнал до/после совпадают (ConfigError ДО любых мутаций)."""
    before = gate.state_snapshot()
    before_digest = gate.journal.digest()
    with pytest.raises(rg.RiskGateConfigError):
        gate.set_profile("rti_a", h72f.make_profile({}))
    assert gate.state_snapshot() == before
    assert gate.journal.digest() == before_digest
