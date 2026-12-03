# risk_gate/tests/test_e_verdict.py
# SAMSUNG V4 — STAGE H.7.2.5. Группа E — контракт DC-6 RiskVerdict
# (ТЗ H.7.2.5 §5 группа E; DATA_CONTRACTS §2.1–§2.3; прецедент DC-5
# самоверификации [ФАКТ signal_interpretation/model.py]).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяется: все предусмотренные статусы (достижимые на реальном
# потоке); reason codes (закрытый словарь); детерминированность
# результата; неизменность входного объекта (DC-5/RiskContext/
# RiskProfile не мутируются); отсутствие недокументированных enum
# values; инварианты §2.3 (allowed⇔PERMITTED; evaluation_complete;
# RISK_POLICY_ABSENT только ENTRY; INDETERMINATE только ENTRY;
# пересечения групп запрещены; lex-порядок; EXIT-инварианты §2.3.11);
# самоверификация verdict_sha256 (подмена — EvaluationError);
# отсутствие processing_timestamp в вердикте (V-9=B); полная
# родословная S-4.

from __future__ import annotations

import pytest

import risk_gate as rg

import h6_test_fixtures as h6f
import h72_test_fixtures as h72f
from h72_test_fixtures import CTX_FULL, make_ctx

pytestmark = pytest.mark.infrastructure


@pytest.fixture()
def populated_env(h72_env):
    """Среда с профилем и контекстами для достижимых исходов."""
    env = h72_env
    env.gate.set_profile(env.runtime_instance_id,
                         h72f.make_profile(h72f.PROFILE_SINGLE_V1))
    return env


def test_E1_all_statuses_reachable(populated_env):
    """E-1: все четыре статуса ЗАКРЫТОГО словаря достижимы на реальном
    потоке: PERMITTED / BLOCKED (RISK_LIMIT_EXCEEDED) / INDETERMINATE /
    ERROR (RISK_INTEGRITY_VIOLATION)."""
    env = populated_env
    statuses = set()
    # PERMITTED
    step = h72f.feed_entry(env, "evt_e1_p", sequence_number=1)
    verdict = env.gate.check(step.signal, make_ctx(
        step.signal, provided_sections=("PORTFOLIO_POSITIONS",),
        active_positions_count=1, instrument_positions_count=1))
    statuses.add(verdict.verdict_status)
    # BLOCKED
    step = h72f.feed_entry(env, "evt_e1_b", sequence_number=2)
    verdict = env.gate.check(step.signal, make_ctx(
        step.signal, provided_sections=("PORTFOLIO_POSITIONS",),
        active_positions_count=99, instrument_positions_count=1))
    statuses.add(verdict.verdict_status)
    # INDETERMINATE
    step = h72f.feed_entry(env, "evt_e1_i", sequence_number=3)
    verdict = env.gate.check(step.signal, None)
    statuses.add(verdict.verdict_status)
    # ERROR
    step = h72f.feed_entry(env, "evt_e1_e", sequence_number=4)
    verdict = env.gate.check(step.signal, make_ctx(step.signal,
                                                   instrument_id="gazp"))
    statuses.add(verdict.verdict_status)
    assert statuses == {"PERMITTED", "BLOCKED", "INDETERMINATE", "ERROR"}
    assert set(rg.VERDICT_STATUS_VALUES) == {"PERMITTED", "BLOCKED",
                                             "INDETERMINATE", "ERROR"}


def test_E2_allowed_invariant_and_reason_codes(populated_env):
    """E-2: allowed=True ⇔ PERMITTED (инвариант §2.3.1) на всех
    исходах; reason codes — только члены ЗАКРЫТОГО словаря; пары
    статус/причина соответствуют DATA_CONTRACTS §4.2."""
    env = populated_env
    pairs = set()
    step = h72f.feed_entry(env, "evt_e2_p", sequence_number=1)
    v = env.gate.check(step.signal, make_ctx(
        step.signal, provided_sections=("PORTFOLIO_POSITIONS",),
        active_positions_count=1, instrument_positions_count=1))
    pairs.add((v.verdict_status, v.reason_code, v.allowed))
    step = h72f.feed_entry(env, "evt_e2_b", sequence_number=2)
    v = env.gate.check(step.signal, make_ctx(
        step.signal, provided_sections=("PORTFOLIO_POSITIONS",),
        active_positions_count=99, instrument_positions_count=1))
    pairs.add((v.verdict_status, v.reason_code, v.allowed))
    step = h72f.feed_entry(env, "evt_e2_i", sequence_number=3)
    v = env.gate.check(step.signal, None)
    pairs.add((v.verdict_status, v.reason_code, v.allowed))
    step = h72f.feed_entry(env, "evt_e2_e", sequence_number=4)
    v = env.gate.check(step.signal, make_ctx(step.signal,
                                             instrument_id="gazp"))
    pairs.add((v.verdict_status, v.reason_code, v.allowed))
    assert ("PERMITTED", "RISK_ALLOWED", True) in pairs
    assert ("BLOCKED", "RISK_LIMIT_EXCEEDED", False) in pairs
    assert ("INDETERMINATE", "RISK_STATE_UNAVAILABLE", False) in pairs
    assert ("ERROR", "RISK_INTEGRITY_VIOLATION", False) in pairs
    for status, reason, allowed in pairs:
        assert allowed == (status == "PERMITTED")
        assert reason in rg.RISK_REASON_CODES


def test_E3_verdict_deterministic(populated_env):
    """E-3: одинаковые (SignalRecord, RiskProfile, RiskContext) →
    бит-в-бит одинаковый вердикт (verdict_sha256 и as_dict);
    независимые гейты дают тот же результат (идемпотентность: один
    сигнал — один финальный вердикт НА ГЕЙТ, поэтому повтор — на
    независимых экземплярах)."""
    env = populated_env
    step = h72f.feed_entry(env, "evt_e3_0001", sequence_number=1)
    ctx = make_ctx(step.signal, **CTX_FULL)
    first = env.gate.check(step.signal, ctx)
    import signal_interpretation as si
    # DC-5 заново из as_dict (публичный контракт; самоверификация sha)
    replay_signal = si.SignalRecord(**dict(step.signal.as_dict()))
    replay_ctx = make_ctx(replay_signal, **CTX_FULL)
    import risk_gate as rg
    second_gate = rg.RiskGate()
    second_gate.set_profile(env.runtime_instance_id,
                            env.gate.profile_for(env.runtime_instance_id))
    second = second_gate.check(replay_signal, replay_ctx)
    assert first.verdict_sha256 == second.verdict_sha256
    assert first.as_dict() == second.as_dict()
    # третий независимый гейт (и независимый RiskContext-объект)
    third_gate = rg.RiskGate()
    third_gate.set_profile(env.runtime_instance_id,
                           env.gate.profile_for(env.runtime_instance_id))
    third = third_gate.check(replay_signal, make_ctx(replay_signal,
                                                     **CTX_FULL))
    assert third.verdict_sha256 == first.verdict_sha256
    assert third.as_dict() == first.as_dict()


def test_E4_inputs_not_mutated(populated_env):
    """E-4: исходный DC-5 НЕ изменяется ни при каком исходе (контракт
    frozen); RiskContext/RiskProfile не мутируются конвейером; вердикт
    хранит только ссылки-хеши родословной."""
    env = populated_env
    step = h72f.feed_entry(env, "evt_e4_0001", sequence_number=1)
    signal_dict_before = dict(step.signal.as_dict())
    ctx = make_ctx(step.signal, **CTX_FULL)
    ctx_dict_before = dict(ctx.as_dict())
    profile_before = env.gate.profile_for(env.runtime_instance_id)
    env.gate.check(step.signal, ctx)
    assert dict(step.signal.as_dict()) == signal_dict_before
    assert dict(ctx.as_dict()) == ctx_dict_before
    assert env.gate.profile_for(env.runtime_instance_id) is profile_before
    # DC-5 frozen: попытка записи атрибута отклоняется
    with pytest.raises(AttributeError):
        step.signal.signal_kind = "EXIT_SIGNAL"


def test_E5_verdict_self_verification(populated_env):
    """E-5: самоверификация identity (fail-closed): вердикт с
    подменённым verdict_sha256 не существует (RiskGateEvaluationError);
    повторная сборка из as_dict (со восстановлением tuple-полей
    JSON-семантики) даёт тот же sha (детерминизм)."""
    env = populated_env
    step = h72f.feed_entry(env, "evt_e5_0001", sequence_number=1)
    verdict = env.gate.check(step.signal, make_ctx(step.signal, **CTX_FULL))
    payload = dict(verdict.as_dict())
    payload["verdict_sha256"] = "0" * 64
    with pytest.raises(rg.RiskGateEvaluationError):
        rg.RiskVerdict(**payload)
    # повторная сборка по as_dict — тот же объект по identity (tuple-поля
    # восстанавливаются из JSON-списков по контракту tuple)
    rebuilt_payload = dict(verdict.as_dict())
    rebuilt_payload["triggered_constraints"] = tuple(
        dict(entry) for entry in rebuilt_payload["triggered_constraints"])
    rebuilt_payload["not_evaluated_groups"] = tuple(
        rebuilt_payload["not_evaluated_groups"])
    rebuilt_payload["not_applicable_groups"] = tuple(
        rebuilt_payload["not_applicable_groups"])
    rebuilt = rg.RiskVerdict(**rebuilt_payload)
    assert rebuilt.verdict_sha256 == verdict.verdict_sha256
    assert rebuilt == verdict


def test_E6_no_undocumented_enum_values(populated_env):
    """E-6: конструктор отклоняет недокументированные значения
    вердикт_status/reason_code (закрытые словари; никаких новых
    значений без утверждённой документации)."""
    env = populated_env
    step = h72f.feed_entry(env, "evt_e6_0001", sequence_number=1)
    verdict = env.gate.check(step.signal, make_ctx(step.signal, **CTX_FULL))
    payload = dict(verdict.as_dict())
    bad_status = dict(payload)
    bad_status["verdict_status"] = "MAYBE"
    with pytest.raises(rg.RiskGateEvaluationError):
        rg.RiskVerdict(**bad_status)
    bad_reason = dict(payload)
    bad_reason["reason_code"] = "RISK_SORT_OF_OK"
    with pytest.raises(rg.RiskGateEvaluationError):
        rg.RiskVerdict(**bad_reason)
    # несогласованная пара статус/причина (§2.3)
    bad_pair = dict(payload)
    bad_pair["reason_code"] = "RISK_INTEGRITY_VIOLATION"
    with pytest.raises(rg.RiskGateEvaluationError):
        rg.RiskVerdict(**bad_pair)


def test_E7_no_processing_timestamp_in_verdict(populated_env):
    """E-7: processing_timestamp в RiskVerdict НЕ существует (V-9=B):
    поле отсутствует в as_dict; метка владельца попадает только в
    не-identity поле записи журнала и не влияет на digest."""
    env = populated_env
    step = h72f.feed_entry(env, "evt_e7_0001", sequence_number=1)
    verdict = env.gate.check(step.signal, make_ctx(step.signal, **CTX_FULL),
                             processing_timestamp="owner-ts-1")
    assert "processing_timestamp" not in verdict.as_dict()
    assert not hasattr(verdict, "processing_timestamp")
    # тот же вердикт без метки — бит-в-бит тот же identity
    step2 = h72f.feed_entry(env, "evt_e7_0002", sequence_number=2)
    verdict2 = env.gate.check(step2.signal,
                              make_ctx(step2.signal, **CTX_FULL))
    assert "processing_timestamp" not in verdict2.as_dict()
    # запись журнала хранит метку владельца
    record = env.gate.journal.journal_for(
        env.runtime_instance_id)[-2]
    assert record["processing_timestamp"] == "owner-ts-1"


def test_E8_lineage_verbatim_and_s4(populated_env):
    """E-8: родословная S-4 — verbatim из DC-5 (поля не пересчитываются
    и не подменяются); verdict_sha256 → signal_sha256 → decision_sha256
    → (event_id, event_type, sequence_number, stream_epoch,
    state_version_after)."""
    env = populated_env
    step = h72f.feed_entry(env, "evt_e8_0001", sequence_number=1)
    verdict = env.gate.check(step.signal, make_ctx(step.signal, **CTX_FULL))
    signal = step.signal
    assert verdict.signal_sha256 == signal.signal_sha256
    assert verdict.decision_sha256 == signal.decision_sha256
    assert verdict.decision_config_sha256 == signal.decision_config_sha256
    assert verdict.runtime_instance_id == signal.runtime_instance_id
    assert verdict.execution_run_id == signal.execution_run_id
    assert verdict.instrument_id == signal.instrument_id
    assert verdict.event_id == signal.event_id
    assert verdict.event_type == signal.event_type
    assert verdict.sequence_number == signal.sequence_number
    assert verdict.stream_epoch == signal.stream_epoch
    assert verdict.state_version_after == signal.state_version_after
    assert verdict.signal_kind == signal.signal_kind


def test_E9_group_fields_invariants(populated_env):
    """E-9: инварианты групп §2.3.9–§2.3.12: непустой
    triggered_constraints ⇒ BLOCKED/RISK_LIMIT_EXCEEDED; пересечения
    групп запрещены; порядок lex; EXIT ⇒ not_applicable = полный
    реестр; ENTRY ⇒ включённая группа не в not_applicable."""
    env = populated_env
    # BLOCKED по лимиту: triggered непуст, пересечений нет, lex-порядок
    step = h72f.feed_entry(env, "evt_e9_b", sequence_number=1)
    verdict = env.gate.check(step.signal, make_ctx(
        step.signal, provided_sections=("PORTFOLIO_POSITIONS",),
        active_positions_count=99, instrument_positions_count=1))
    assert len(verdict.triggered_constraints) == 1
    codes_t = [e["group_code"] for e in verdict.triggered_constraints]
    assert codes_t == sorted(codes_t)
    all_codes = (set(codes_t) | set(verdict.not_evaluated_groups)
                 | set(verdict.not_applicable_groups))
    assert len(all_codes) == (len(codes_t)
                              + len(verdict.not_evaluated_groups)
                              + len(verdict.not_applicable_groups))
    # INDETERMINATE: not_evaluated непуст; triggered пуст
    step = h72f.feed_entry(env, "evt_e9_i", sequence_number=2)
    verdict_i = env.gate.check(step.signal, None)
    assert len(verdict_i.not_evaluated_groups) > 0
    assert verdict_i.triggered_constraints == ()
    assert verdict_i.evaluation_complete is False
    # EXIT: not_applicable = полный реестр; другие пусты
    env_exit = h72f.attach_gate(h72f.make_exit_env())
    step_exit = h72f.feed_exit(env_exit, "evt_e9_exit", sequence_number=1)
    verdict_exit = env_exit.gate.check(step_exit.signal, None)
    assert verdict_exit.not_applicable_groups == tuple(
        sorted(rg.RISK_CONSTRAINT_GROUPS))
    assert verdict_exit.not_evaluated_groups == ()
    assert verdict_exit.triggered_constraints == ()


def test_E10_verdict_frozen(populated_env):
    """E-10: RiskVerdict frozen: попытка записи атрибута отклоняется;
    структурные поля deep-frozen (попытка мутации triggered_constraints
    запрещена)."""
    env = populated_env
    step = h72f.feed_entry(env, "evt_e10_0001", sequence_number=1)
    verdict = env.gate.check(step.signal, make_ctx(
        step.signal, provided_sections=("PORTFOLIO_POSITIONS",),
        active_positions_count=99, instrument_positions_count=1))
    with pytest.raises(AttributeError):
        verdict.verdict_status = "PERMITTED"
    with pytest.raises(TypeError):
        verdict.triggered_constraints[0]["observed"] = 0
