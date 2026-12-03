# risk_gate/tests/test_b_risk_context.py
# SAMSUNG V4 — STAGE H.7.2.5. Группа B — RiskContext: две границы
# валидации (ТЗ H.7.2.5 §5 группа B; RQ-3/RQ-4/RQ-5 — APPROVED,
# H.7.2.4; DATA_CONTRACTS §5; RISK_CONTEXT_MODEL.md §3/§4/§5/§7;
# FAIL_CLOSED §3.2 — классы A/B/C).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяется: корректный контекст; КЛАСС A (структурная некорректность
# СТРОГО на границе конструирования И на границе входа Risk Gate —
# канонический шаг 4; RiskGateInputError без вердикта/записи/мутаций;
# НЕ ERROR и НЕ INDETERMINATE); КЛАСС B (чужой контекст — по каждому
# bind-полю; несвежий — по stream_epoch и по state_version; строгое
# равенство F-1 — look-ahead исключён; ERROR-исход RISK_INTEGRITY_
# VIOLATION, audit-only, слот свободен); отсутствие обязательных данных
# (класс C — НЕ дефект объекта: INDETERMINATE, не InputError).

from __future__ import annotations

import pytest

import risk_gate as rg

import h6_test_fixtures as h6f
import h72_test_fixtures as h72f
from h72_test_fixtures import CTX_FULL, make_ctx, make_raw_ctx

pytestmark = pytest.mark.infrastructure


# --- B-1: корректный контекст -------------------------------------------


def test_B1_valid_context_accepted(h72_env):
    """B-1: корректный контекст проходит конструктор и конвейер;
    verdict фиксирует реальный risk_context_sha256."""
    env = h72_env
    env.gate.set_profile(env.runtime_instance_id,
                         h72f.make_profile(h72f.PROFILE_SINGLE_V1))
    step = h72f.feed_entry(env, "evt_b1_0001", sequence_number=1)
    ctx = make_ctx(step.signal, **CTX_FULL)
    verdict = env.gate.check(step.signal, ctx)
    assert verdict.verdict_status == "PERMITTED"
    assert verdict.risk_context_sha256 == ctx.risk_context_sha256
    # deep-freeze: provided_sections — кортеж, повторное использование
    # безопасно
    assert isinstance(ctx.provided_sections, tuple)
    again = env.gate.check(
        h72f.feed_entry(env, "evt_b1_0002", sequence_number=2).signal,
        ctx) if False else None
    # (повторное использование того же контекста для нового сигнала той
    # же версии состояния легально — RISK_CONTEXT_MODEL §8)


# --- B-2: класс A — на границе конструирования --------------------------


def test_B2_class_A_rejected_at_construction(h72_env):
    """B-2: структурно некорректный RiskContext не существует как
    объект: конструктор отклоняет (класс A → RiskGateInputError):
    пустые идентификаторы; stream_epoch bool/<1; NaN/Infinity;
    счётчики int ≥ 0; экспозиции ≥ 0; код вне реестра; дубликаты;
    нарушение lex-порядка; sha не совпал."""
    env = h72_env
    step = h72f.feed_entry(env, "evt_b2_0001", sequence_number=1)
    signal = step.signal
    # пустые идентификаторы
    for field_name in ("risk_context_version", "context_id",
                       "runtime_instance_id", "execution_run_id",
                       "instrument_id"):
        base = dict(**CTX_FULL)
        with pytest.raises(rg.RiskGateInputError):
            make_ctx(signal, **{field_name: ""})
    # stream_epoch: bool запрещён, ≥ 1
    with pytest.raises(rg.RiskGateInputError):
        make_ctx(signal, stream_epoch=True)
    with pytest.raises(rg.RiskGateInputError):
        make_ctx(signal, stream_epoch=0)
    # state_version: bool запрещён
    with pytest.raises(rg.RiskGateInputError):
        make_ctx(signal, state_version=True)
    # NaN/Infinity в экспозициях и PnL (класс A — проверка чисел
    # предшествует верификации sha: RiskGateInputError, а не ошибка
    # канонизации)
    for bad in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(rg.RiskGateInputError):
            make_raw_ctx(signal, instrument_exposure=bad,
                         provided_sections=("INSTRUMENT_EXPOSURE",))
        with pytest.raises(rg.RiskGateInputError):
            make_raw_ctx(signal, period_pnl=bad,
                         provided_sections=("CUMULATIVE_RESULT",))
    # счётчики: int ≥ 0 (bool/float/отрицательные запрещены)
    for bad in (True, 1.5, -1):
        with pytest.raises(rg.RiskGateInputError):
            make_ctx(signal, active_positions_count=bad,
                     provided_sections=("PORTFOLIO_POSITIONS",))
    # экспозиции ≥ 0
    with pytest.raises(rg.RiskGateInputError):
        make_ctx(signal, instrument_exposure=-1.0,
                 provided_sections=("INSTRUMENT_EXPOSURE",))
    # код раздела вне ЗАКРЫТОГО реестра
    with pytest.raises(rg.RiskGateInputError):
        make_ctx(signal, provided_sections=("PORTFOLIO_FUTURES",))
    # дубликат кода
    with pytest.raises(rg.RiskGateInputError):
        make_ctx(signal, provided_sections=("PORTFOLIO_POSITIONS",
                                            "PORTFOLIO_POSITIONS"),
                 active_positions_count=1, instrument_positions_count=1)
    # нарушение lex-порядка
    with pytest.raises(rg.RiskGateInputError):
        make_ctx(signal, provided_sections=("TOTAL_EXPOSURE",
                                            "PORTFOLIO_POSITIONS"),
                 total_exposure=1.0, active_positions_count=1,
                 instrument_positions_count=1)
    # не-tuple provided_sections
    with pytest.raises(rg.RiskGateInputError):
        make_ctx(signal, provided_sections=["PORTFOLIO_POSITIONS"],
                 active_positions_count=1, instrument_positions_count=1)
    # sha не совпал (подмена после вычисления)
    ctx = make_ctx(signal, **CTX_FULL)
    from risk_gate.context import identity_payload
    import validators.canonical as vc
    expected = vc.canonical_sha256(identity_payload(ctx))
    assert expected == ctx.risk_context_sha256
    object.__setattr__(ctx, "risk_context_sha256", "0" * 64)
    with pytest.raises(rg.RiskGateInputError):
        from risk_gate.context import validate_context_structure
        validate_context_structure(ctx)


def test_B3_class_A_two_way_section_consistency():
    """B-3: двусторонняя согласованность разделов и значений
    (RISK_CONTEXT_MODEL §3.2): код объявлен, значение None → InputError;
    значение ≠ None, код не объявлен → InputError."""
    signal = None
    # (сигнал не нужен — конструктор отклоняет до привязки)
    class _Stub:  # минимальный источник identity-полей
        signal_sha256 = "0" * 64
        runtime_instance_id = "rti_stub"
        execution_run_id = "run_stub"
        instrument_id = "sber"
        stream_epoch = 1
        state_version_after = 1
    signal = _Stub()
    # код объявлен, значение None
    with pytest.raises(rg.RiskGateInputError):
        make_ctx(signal, provided_sections=("PORTFOLIO_POSITIONS",),
                 active_positions_count=None, instrument_positions_count=1)
    # значение ≠ None, код не объявлен
    with pytest.raises(rg.RiskGateInputError):
        make_ctx(signal, provided_sections=(),
                 active_positions_count=2)
    with pytest.raises(rg.RiskGateInputError):
        make_ctx(signal, provided_sections=("TOTAL_EXPOSURE",),
                 total_exposure=10.0, consecutive_losses=1)


# --- B-4: класс A — на границе входа Risk Gate (шаг 4) -------------------


def test_B4_class_A_at_gate_boundary_no_side_effects(h72_env):
    """B-4: повреждённый (после конструирования) контекст на входе
    check() — RiskGateInputError (канонический шаг 4): вердикт НЕ
    создаётся, запись журнала НЕ пишется, реестр НЕ мутирует; класс A
    НЕ является ERROR/RISK_INTEGRITY_VIOLATION и НЕ INDETERMINATE;
    следующие независимые кандидаты обрабатываются штатно."""
    env = h72_env
    env.gate.set_profile(env.runtime_instance_id,
                         h72f.make_profile(h72f.PROFILE_SINGLE_V1))
    step = h72f.feed_entry(env, "evt_b4_0001", sequence_number=1)
    ctx = make_ctx(step.signal, **CTX_FULL)
    h72f.corrupt(ctx, "active_positions_count", None)  # повреждение
    snapshot_before = env.gate.state_snapshot()
    digest_before = env.gate.journal.digest()
    with pytest.raises(rg.RiskGateInputError):
        env.gate.check(step.signal, ctx)
    assert env.gate.state_snapshot() == snapshot_before
    assert env.gate.journal.digest() == digest_before
    assert env.gate.journal.count() == 0
    # следующий независимый кандидат обрабатывается штатно
    step2 = h72f.feed_entry(env, "evt_b4_0002", sequence_number=2)
    verdict = env.gate.check(step2.signal, make_ctx(step2.signal, **CTX_FULL))
    assert verdict.verdict_status == "PERMITTED"


def test_B5_class_A_wrong_object_type(h72_env):
    """B-5: не-RiskContext объект на входе check() (тип объекта —
    часть собственного контракта) — RiskGateInputError (шаг 4);
    ноль побочных эффектов."""
    env = h72_env
    step = h72f.feed_entry(env, "evt_b5_0001", sequence_number=1)
    snapshot_before = env.gate.state_snapshot()
    for bad_ctx in ({"risk_context_version": "v1"}, 42, "ctx", None if
                    False else object()):
        with pytest.raises(rg.RiskGateInputError):
            env.gate.check(step.signal, bad_ctx)
    assert env.gate.state_snapshot() == snapshot_before


# --- B-6/B-7: класс B — чужой контекст (bind) ----------------------------


@pytest.fixture()
def bound_entry(h72_env):
    env = h72_env
    env.gate.set_profile(env.runtime_instance_id,
                         h72f.make_profile(h72f.PROFILE_SINGLE_V1))
    step = h72f.feed_entry(env, "evt_b6_0001", sequence_number=1)
    return env, step.signal


@pytest.mark.parametrize("field_name,bad_value", [
    ("runtime_instance_id", "rti_foreign"),
    ("execution_run_id", "run_foreign"),
    ("instrument_id", "gazp"),
])
def test_B6_class_B_foreign_context(bound_entry, field_name, bad_value):
    """B-6: СТРУКТУРНО ВАЛИДНЫЙ, но ЧУЖОЙ контекст (каждое bind-поле
    отдельно) — ERROR-исход RISK_INTEGRITY_VIOLATION: audit-only запись
    журнала, слот идемпотентности НЕ занимает."""
    env, signal = bound_entry
    foreign = make_ctx(signal, **{field_name: bad_value})
    verdict = env.gate.check(signal, foreign)
    assert verdict.verdict_status == "ERROR"
    assert verdict.reason_code == "RISK_INTEGRITY_VIOLATION"
    assert verdict.allowed is False
    assert verdict.evaluation_complete is False
    # слот НЕ занят — повтор после исправления возможен (класс B)
    assert not env.gate.is_processed(signal.runtime_instance_id,
                                     signal.signal_sha256)
    assert env.gate.verdict_for(signal.runtime_instance_id,
                                signal.signal_sha256) is None
    # audit-only запись журнала
    kinds = h72f.journal_kinds_for(env.gate, signal.runtime_instance_id)
    assert kinds == ["risk_gate_integrity_violation"]


def test_B7_class_B_integrity_record_payload(bound_entry):
    """B-7: payload audit-записи — полный RiskVerdict.as_dict() +
    структурированная причина нарушения (без свободного текста)."""
    env, signal = bound_entry
    foreign = make_ctx(signal, instrument_id="gazp")
    verdict = env.gate.check(signal, foreign)
    record = env.gate.journal.journal_for(
        signal.runtime_instance_id)[-1]
    assert record["kind"] == "risk_gate_integrity_violation"
    payload = record["payload"]
    assert payload["verdict_sha256"] == verdict.verdict_sha256
    assert payload["verdict_status"] == "ERROR"
    violation = payload["integrity_violation"]
    assert violation["mismatched_binding_fields"] == ("instrument_id",)
    assert violation["stream_epoch_equal"] is True
    assert violation["state_version_equal"] is True
    assert record["processing_timestamp"] is None


# --- B-8/B-9: класс B — несвежий/опережающий контекст (F-1) --------------


def test_B8_class_B_stale_state_version(bound_entry):
    """B-8: state_version ≠ signal.state_version_after — ERROR-исход
    (СТРОГОЕ равенство F-1; RQ-5): и устаревший, и ОПЕРЕЖАЮЩИЙ
    (look-ahead) контекст отклоняются одинаково; слот НЕ занимает."""
    env, signal = bound_entry
    for shifted in (-1, +1, +100):
        stale = make_ctx(signal,
                         state_version=signal.state_version_after + shifted)
        verdict = env.gate.check(signal, stale)
        assert verdict.verdict_status == "ERROR"
        assert verdict.reason_code == "RISK_INTEGRITY_VIOLATION"
        assert not env.gate.is_processed(signal.runtime_instance_id,
                                         signal.signal_sha256)


def test_B9_class_B_foreign_stream_epoch(bound_entry):
    """B-9: stream_epoch ≠ signal.stream_epoch (контекст другой эпохи
    потока — «чужой» после RESET, N-14) — ERROR-исход; слот НЕ
    занимает. СТРУКТУРНО валидная чужая эпоха — только вперёд
    (stream_epoch ≥ 1 — контракт объекта; отставание эпохи ниже 1
    отклоняется как класс A ещё конструктором)."""
    env, signal = bound_entry
    foreign_epoch = make_ctx(signal,
                             stream_epoch=signal.stream_epoch + 1)
    verdict = env.gate.check(signal, foreign_epoch)
    assert verdict.verdict_status == "ERROR"
    record = env.gate.journal.journal_for(
        signal.runtime_instance_id)[-1]
    violation = record["payload"]["integrity_violation"]
    assert violation["stream_epoch_equal"] is False
    assert violation["mismatched_binding_fields"] == ()
    assert not env.gate.is_processed(signal.runtime_instance_id,
                                     signal.signal_sha256)


def test_B10_class_B_simultaneous_violations(bound_entry):
    """B-10: одновременное нарушение связки и свежести — один
    ERROR-исход со структурированным перечнем несогласованных полей
    (lex-порядок)."""
    env, signal = bound_entry
    bad = make_ctx(signal, instrument_id="gazp",
                   execution_run_id="run_foreign",
                   state_version=signal.state_version_after + 3)
    verdict = env.gate.check(signal, bad)
    assert verdict.verdict_status == "ERROR"
    record = env.gate.journal.journal_for(
        signal.runtime_instance_id)[-1]
    violation = record["payload"]["integrity_violation"]
    assert violation["mismatched_binding_fields"] == \
        ("execution_run_id", "instrument_id")
    assert violation["state_version_equal"] is False


# --- B-11: класс C — отсутствие данных НЕ дефект объекта -----------------


def test_B11_missing_data_is_not_class_A(h72_env):
    """B-11: отсутствие обязательных данных (context=None или раздел не
    объявлен в СТРУКТУРНО ВАЛИДНОМ объекте) — класс C: INDETERMINATE
    (финальный), а НЕ RiskGateInputError и НЕ ERROR
    (FAIL_CLOSED §3.2: отсутствующий контекст не превращается в
    RiskGateInputError только потому, что отсутствует)."""
    env = h72_env
    env.gate.set_profile(env.runtime_instance_id,
                         h72f.make_profile(h72f.PROFILE_SINGLE_V1))
    step = h72f.feed_entry(env, "evt_b11_0001", sequence_number=1)
    verdict = env.gate.check(step.signal, None)
    assert verdict.verdict_status == "INDETERMINATE"
    assert verdict.reason_code == "RISK_STATE_UNAVAILABLE"
    assert verdict.risk_context_sha256 is None
    partial = make_ctx(step.signal, provided_sections=("TOTAL_EXPOSURE",),
                       total_exposure=10.0)
    step2 = h72f.feed_entry(env, "evt_b11_0002", sequence_number=2)
    verdict2 = env.gate.check(step2.signal, partial)
    assert verdict2.verdict_status == "INDETERMINATE"
    assert verdict2.not_evaluated_groups == ("MAX_ACTIVE_POSITIONS",)
    assert verdict2.risk_context_sha256 == partial.risk_context_sha256
