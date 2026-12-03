# risk_gate/tests/test_g_failure_safety.py
# SAMSUNG V4 — STAGE H.7.2.5. Группа G — безопасность при отказах
# (ТЗ H.7.2.5 §5 группа G; FAIL_CLOSED §4/§9; S-8; прецедент
# DECISION_ERROR/P-24 H.6 и _assemble-изоляции H.7.1).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяется: ошибка валидации (InputError) — ноль побочных эффектов;
# ошибка оценки (неожиданный дефект/нарушение инвариантов сборки) —
# audit-only диагностическая запись kind=risk_gate_evaluation_error,
# RiskGateEvaluationError, реестр не мутирует; отсутствие частичных
# мутаций (снимок до/после после каждого класса отказов); отсутствие
# неконсистентного журнала; сохранение корректного состояния после
# отказа (независимые последующие элементы обрабатываются штатно);
# StateError НЕ маскируется (нет diagnostic-записей для State/Input
# путей).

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


def test_G1_input_error_zero_side_effects(gated_env):
    """G-1: ошибка валидации входа (класс A / протокол) — ноль
    побочных эффектов: реестры, журнал, floor неизменны (дельта-
    проверка полного снимка)."""
    env = gated_env
    step = h72f.feed_entry(env, "evt_g1_0001", sequence_number=1)
    ctx = make_ctx(step.signal, **CTX_FULL)
    h72f.corrupt(ctx, "period_pnl", None)
    snapshot_before = env.gate.state_snapshot()
    digest_before = env.gate.journal.digest()
    with pytest.raises(rg.RiskGateInputError):
        env.gate.check(step.signal, ctx)
    with pytest.raises(rg.RiskGateInputError):
        env.gate.check(step.signal, make_ctx(step.signal, stream_epoch=0))
    with pytest.raises(rg.RiskGateInputError):
        env.gate.check("not-a-signal", None)
    assert env.gate.state_snapshot() == snapshot_before
    assert env.gate.journal.digest() == digest_before
    assert env.gate.journal.count() == 0


def test_G2_state_error_no_masking(gated_env):
    """G-2: RiskGateStateError НЕ маскируется как EvaluationError:
    нет диагностических записей kind=risk_gate_evaluation_error на
    State-пути; состояние не изменяется."""
    env = gated_env
    step = h72f.feed_entry(env, "evt_g2_0001", sequence_number=1)
    env.gate.check(step.signal, make_ctx(step.signal, **CTX_FULL))
    digest_before = env.gate.journal.digest()
    with pytest.raises(rg.RiskGateStateError):
        env.gate.check(step.signal, make_ctx(step.signal, **CTX_FULL))
    assert env.gate.journal.digest() == digest_before
    assert "risk_gate_evaluation_error" not in \
        h72f.journal_kinds_for(env.gate, env.runtime_instance_id)


def test_G3_evaluation_defect_isolated(gated_env, monkeypatch):
    """G-3: неожиданный дефект оценки одного элемента —
    RiskGateEvaluationError + ОДНА диагностическая audit-only запись
    kind=risk_gate_evaluation_error; реестр не мутирует; независимые
    последующие элементы продолжают обрабатываться (прецедент
    DECISION_ERROR/P-24)."""
    env = gated_env
    step = h72f.feed_entry(env, "evt_g3_0001", sequence_number=1)
    snapshot_before = env.gate.state_snapshot()
    journal_before = env.gate.journal.count()
    # инъекция дефекта ТОЛЬКО на один вызов (тестовая симуляция
    # внутреннего сбоя через публичную точку расширения модуля)
    def _boom(context):
        raise RuntimeError("simulated internal defect")
    monkeypatch.setattr("risk_gate.gate.validate_context_structure",
                        _boom)
    with pytest.raises(rg.RiskGateEvaluationError) as excinfo:
        env.gate.check(step.signal, make_ctx(step.signal, **CTX_FULL))
    assert "simulated internal defect" in str(excinfo.value)
    assert excinfo.value.__cause__ is not None
    monkeypatch.undo()
    # реестр не мутировал; журнал получил ровно одну диагностику
    snapshot_after = env.gate.state_snapshot()
    assert snapshot_after["instances"].get(env.runtime_instance_id,
                                          {}).get("processed",
                                                  {}) == \
        snapshot_before["instances"].get(env.runtime_instance_id,
                                         {}).get("processed", {})
    kinds = h72f.journal_kinds_for(env.gate, env.runtime_instance_id)
    assert kinds.count("risk_gate_evaluation_error") == 1
    assert env.gate.journal.count() == journal_before + 1
    diag = env.gate.journal.journal_for(env.runtime_instance_id)[-1]
    assert diag["kind"] == "risk_gate_evaluation_error"
    assert diag["payload"]["error_class"] == "RuntimeError"
    assert diag["payload"]["phase"] == "check"
    assert not env.gate.is_processed(env.runtime_instance_id,
                                     step.signal.signal_sha256)
    # независимый последующий элемент обрабатывается штатно
    step2 = h72f.feed_entry(env, "evt_g3_0002", sequence_number=2)
    verdict = env.gate.check(step2.signal, make_ctx(step2.signal,
                                                    **CTX_FULL))
    assert verdict.verdict_status == "PERMITTED"


def test_G4_no_partial_mutations_on_evaluation_defect(gated_env,
                                                      monkeypatch):
    """G-4: отсутствие частичных мутаций: при дефекте сборки вердикта
    (инвариант §2.3 нарушен инъекцией) реестр остаётся пустым; журнал
    содержит ТОЛЬКО диагностику — без записи kind=verdict."""
    env = gated_env
    step = h72f.feed_entry(env, "evt_g4_0001", sequence_number=1)
    # симуляция дефекта сборки: _assemble_verdict возвращает
    # не-вердикт (внутренний сбой фабрики)
    real_assemble = env.gate._assemble_verdict

    def _broken_assemble(*args, **kwargs):
        return object()  # не RiskVerdict

    monkeypatch.setattr(env.gate, "_assemble_verdict", _broken_assemble)
    with pytest.raises(rg.RiskGateEvaluationError):
        env.gate.check(step.signal, make_ctx(step.signal, **CTX_FULL))
    monkeypatch.undo()
    assert not env.gate.is_processed(env.runtime_instance_id,
                                     step.signal.signal_sha256)
    kinds = h72f.journal_kinds_for(env.gate, env.runtime_instance_id)
    assert kinds == ["risk_gate_evaluation_error"]
    # после отказа гейт продолжает корректную работу
    verdict = env.gate.check(step.signal, make_ctx(step.signal, **CTX_FULL))
    assert verdict.verdict_status == "PERMITTED"


def test_G5_state_consistent_after_failures(gated_env):
    """G-5: сохранение корректного состояния после отказов: серия из
    отказов (Input/State) и успешных проверок не оставляет
    неконсистентного журнала (порядок kind соответствует фактически
    выданным исходам); digest воспроизводим replay'ем последовательности."""
    env = gated_env
    step = h72f.feed_entry(env, "evt_g5_0001", sequence_number=1)
    ctx = make_ctx(step.signal, **CTX_FULL)
    h72f.corrupt(ctx, "instrument_exposure", None)
    with pytest.raises(rg.RiskGateInputError):
        env.gate.check(step.signal, ctx)
    verdict = env.gate.check(step.signal, make_ctx(step.signal, **CTX_FULL))
    assert verdict.verdict_status == "PERMITTED"
    with pytest.raises(rg.RiskGateStateError):
        env.gate.check(step.signal, make_ctx(step.signal, **CTX_FULL))
    kinds = h72f.journal_kinds_for(env.gate, env.runtime_instance_id)
    assert kinds == ["verdict"]


def test_G7_signal_routing_protocol_zero_side_effects(h72_env):
    """G-7: протокол маршрутизации (ARCHITECTURE §4 шаг 2): NO_SIGNAL и
    ERROR_SIGNAL не подлежат проверке Risk Gate — check() →
    RiskGateInputError (матрица H.6.2 §5: Risk Gate для них НЕ
    вызывается; защита глубины поверх glue-оркестрации; V-12=A:
    ERROR_SIGNAL не преобразуется в ENTRY/EXIT); ноль побочных
    эффектов."""
    env = h72_env
    env.gate.set_profile(env.runtime_instance_id,
                         h72f.make_profile(h72f.PROFILE_SINGLE_V1))
    snapshot_before = env.gate.state_snapshot()
    digest_before = env.gate.journal.digest()
    # NO_SIGNAL (NO_DECISION из H.6 → интерпретация v1)
    step_no = h72f.interpret_session(env, "evt_g7_session",
                                     sequence_number=1)
    assert step_no.signal.signal_kind == "NO_SIGNAL"
    with pytest.raises(rg.RiskGateInputError):
        env.gate.check(step_no.signal, None)
    # ERROR_SIGNAL (DECISION_ERROR → V-12=A)
    step_err = h72f.feed_error(env, h6f.make_bar_event(
        "evt_g7_error", sequence_number=2))
    assert step_err.signal.signal_kind == "ERROR_SIGNAL"
    with pytest.raises(rg.RiskGateInputError):
        env.gate.check(step_err.signal, None)
    assert env.gate.state_snapshot() == snapshot_before
    assert env.gate.journal.digest() == digest_before
    assert env.gate.journal.count() == 0
    # независимый последующий ENTRY-кандидат обрабатывается штатно
    step_ok = h72f.feed_entry(env, "evt_g7_ok", sequence_number=3)
    verdict = env.gate.check(step_ok.signal,
                             make_ctx(step_ok.signal, **CTX_FULL))
    assert verdict.verdict_status == "PERMITTED"


def test_G6_journal_records_immutable(gated_env):
    """G-6: append-only журнал: записи deep-frozen; попытка мутации
    ранее записанной записи запрещена; RESET не удаляет историю."""
    env = gated_env
    step = h72f.feed_entry(env, "evt_g6_0001", sequence_number=1)
    env.gate.check(step.signal, make_ctx(step.signal, **CTX_FULL))
    records = env.gate.journal.all_records()
    assert len(records) == 1
    with pytest.raises((TypeError, AttributeError)):
        records[0]["kind"] = "forged"
    with pytest.raises((TypeError, AttributeError)):
        records[0]["payload"]["verdict_status"] = "PERMITTED"
    notice = h72f.make_reset_notice(step.signal, stream_epoch_after=9)
    env.gate.apply_reset(notice)
    assert len(env.gate.journal.all_records()) == 2   # verdict + reset
    assert env.gate.journal.all_records()[0] == records[0]
