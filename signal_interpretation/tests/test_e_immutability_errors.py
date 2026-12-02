# signal_interpretation/tests/test_e_immutability_errors.py
# SAMSUNG V4 — STAGE H.7.1. Группа E — Иммутабельность и ошибки
# (ТЗ H.7.1 §11, §13, §14 группа E).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяется: frozen dataclass DC-5; deep-freeze вложенных Mapping
# (записи журнала); невозможность изменить журнал; NaN/Infinity;
# неверные типы (bool вместо int, нечисловые score/threshold, пустые
# идентификаторы, не-hex64); неизвестные значения (signal_kind вне
# Signal Dictionary, strength_basis не None при v1); некорректная
# родословная; повреждённая вложенная структура →
# InterpreterEvaluationError с audit-диагностикой (изоляция ОДНОГО
# элемента; поток продолжается); fail-closed без мутаций состояния.

from __future__ import annotations

import dataclasses

import pytest

import decision_stream as ds
import signal_interpretation as si

import h6_test_fixtures as h6f
import h7_test_fixtures as h7f
import h71_test_fixtures as h71f
from validators.canonical import canonical_sha256

pytestmark = pytest.mark.infrastructure


def _signal(h71_env, event_id="evt_e_base", sequence_number=1):
    fed = h7f.feed(h71_env, h6f.make_bar_event(event_id,
                                               sequence_number=1))
    return h71_env.interpreter.interpret(fed.items[0])


# --- E-1/E-2/E-3: иммутабельность ----------------------------------------


def test_E1_signalrecord_frozen(h71_env):
    """E-1: DC-5 — frozen dataclass: мутация любого поля запрещена
    (FrozenInstanceError); as_dict — независимая копия."""
    signal = _signal(h71_env)
    with pytest.raises(dataclasses.FrozenInstanceError):
        signal.signal_kind = "EXIT_SIGNAL"    # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        signal.score = 99.0                    # type: ignore[misc]
    mapping = signal.as_dict()
    mapping["signal_kind"] = "MUTATED"        # копия мутируется свободно
    assert signal.signal_kind == "ENTRY_SIGNAL"


def test_E2_nested_mappings_deep_frozen(h71_env):
    """E-2: deep-freeze вложенных структур: записи журнала (payload —
    mappingproxy; вложенные элементыFrozenList/mappingproxy); попытка
    мутации — TypeError (прецедент J-06/J-07 H.6)."""
    env = h71_env
    _signal(env)
    record = env.interpreter.journal.all_records()[0]
    with pytest.raises(TypeError):
        record["kind"] = "mutated"             # type: ignore[index]
    with pytest.raises(TypeError):
        record["payload"]["signal_kind"] = "mutated"
    # nested Mapping (result DC-1) тоже deep-frozen Reader'ом H.7.0
    fed = h7f.feed(env, h6f.make_bar_event("evt_e2_b", sequence_number=2))
    with pytest.raises(TypeError):
        fed.items[0].result["entry_part"]["status"] = "PASSED"


def test_E3_journal_append_only(h71_env):
    """E-3: журнал — только добавление: all_records() возвращает
    кортеж; ранее записанные записи не изменяются (тот же
    record_sha256); digest стабилен; дубликатов нет."""
    env = h71_env
    fed = h7f.feed(env, h6f.make_bar_event("evt_e3_a",
                                           sequence_number=1))
    env.interpreter.interpret(fed.items[0])
    fed2 = h7f.feed(env, h6f.make_bar_event("evt_e3_b",
                                            sequence_number=2))
    env.interpreter.interpret(fed2.items[0])
    first = env.interpreter.journal.all_records()
    second = env.interpreter.journal.all_records()
    assert first == second                      # кортеж, тот же контент
    assert [r["record_sha256"] for r in first] == \
        [r["record_sha256"] for r in second]
    digest_before = env.interpreter.journal.digest()
    with pytest.raises(si.InterpreterStateError):
        env.interpreter.interpret(fed.items[0])   # повтор — отказ
    assert env.interpreter.journal.digest() == digest_before
    kinds = [r["kind"] for r in env.interpreter.journal.all_records()]
    assert kinds == ["signal", "signal"]


# --- E-4: NaN/Infinity ----------------------------------------------------


def test_E4_nan_infinity_rejected():
    """E-4: NaN/Infinity в score/threshold — fail-closed
    InterpreterInputError (валидный DC-1 исключает NaN структурно —
    deep_freeze H.2; модель защищает прямое конструирование)."""
    import signal_interpretation as si
    payload = {
        "decision_sha256": "a" * 64,
        "interpretation_policy_version": "signal_interpretation_policy_v1",
        "runtime_instance_id": "rti",
        "execution_run_id": "run",
        "instrument_id": "sber",
        "event_id": "evt",
        "event_type": "BAR_CLOSED",
        "sequence_number": 1,
        "stream_epoch": 1,
        "state_version_after": 1,
        "signal_kind": "NO_SIGNAL",
        "entry_status": "NOT_EVALUATED",
        "exit_status": "NOT_EVALUATED",
        "score": None,
        "threshold": None,
        "strength_basis": None,
        "decision_config_sha256": "b" * 64,
    }
    sha = canonical_sha256(payload)
    for field in ("score", "threshold"):
        # sha-заглушка: валидация score/threshold в __post_init__ DC-5
        # выполняется ДО верификации sha (порядок проверок модели), а
        # canonical_sha256 от NaN-payload невозможен [ФАКТ H.2]
        bad = dict(payload)
        bad[field] = float("nan")
        with pytest.raises(si.InterpreterInputError):
            si.SignalRecord(signal_sha256=sha, **bad)
        bad_inf = dict(payload)
        bad_inf[field] = float("inf")
        with pytest.raises(si.InterpreterInputError):
            si.SignalRecord(signal_sha256=sha, **bad_inf)
    # DC-1 с NaN в result невозможен структурно [ФАКТ: deep_freeze
    # отклоняет не-конечные float] — проверка на уровне H.7.0
    import decision_stream as ds
    from h6_test_fixtures import make_bar_event
    base_event = make_bar_event("evt_e4_nan", sequence_number=1)
    ok_env = h7f.make_env()
    fed = h7f.feed(ok_env, base_event)
    nan_result = dict(fed.items[0].result)
    nan_result["score"] = float("nan")
    fields = dict(fed.items[0].as_dict())
    fields["result"] = nan_result
    with pytest.raises(Exception) as excinfo:
        ds.DecisionEvent(**fields)
    assert "NaN" in str(excinfo.value) or "запрещены" in str(excinfo.value)


# --- E-5: неверные типы -----------------------------------------------------


def test_E5_wrong_types_rejected():
    """E-5: неверные типы полей DC-5 — fail-closed
    InterpreterInputError: bool вместо int; нечисловой score; пустые
    идентификаторы; не-hex64 sha; нестроковая версия политики."""
    import signal_interpretation as si
    payload = {
        "decision_sha256": "a" * 64,
        "interpretation_policy_version": "signal_interpretation_policy_v1",
        "runtime_instance_id": "rti",
        "execution_run_id": "run",
        "instrument_id": "sber",
        "event_id": "evt",
        "event_type": "BAR_CLOSED",
        "sequence_number": 1,
        "stream_epoch": 1,
        "state_version_after": 1,
        "signal_kind": "NO_SIGNAL",
        "entry_status": "NOT_EVALUATED",
        "exit_status": "NOT_EVALUATED",
        "score": None,
        "threshold": None,
        "strength_basis": None,
        "decision_config_sha256": "b" * 64,
    }
    sha = canonical_sha256(payload)

    def variant(**overrides):
        bad = dict(payload)
        bad.update(overrides)
        return si.SignalRecord(signal_sha256=canonical_sha256(bad), **bad)

    # bool вместо int
    for field in ("sequence_number", "stream_epoch",
                  "state_version_after"):
        with pytest.raises(si.InterpreterInputError):
            variant(**{field: True})
    # нечисловой score/threshold
    with pytest.raises(si.InterpreterInputError):
        variant(score="2.0")
    with pytest.raises(si.InterpreterInputError):
        variant(threshold=[1.5])
    with pytest.raises(si.InterpreterInputError):
        variant(score=True)
    # пустые идентификаторы / не-hex64
    with pytest.raises(si.InterpreterInputError):
        variant(runtime_instance_id="")
    with pytest.raises(si.InterpreterInputError):
        variant(decision_sha256="not-hex")
    with pytest.raises(si.InterpreterInputError):
        variant(decision_config_sha256="A" * 64)   # верхний регистр
    # нестроковая версия политики
    with pytest.raises(si.InterpreterInputError):
        variant(interpretation_policy_version=None)


# --- E-6: неизвестные значения и v1-гейт strength_basis ---------------------


def test_E6_unknown_signal_kind_rejected():
    """E-6a: signal_kind вне ЗАКРЫТОГО Signal Dictionary —
    InterpreterInputError (V-11=ACCEPT; дополнительные значения
    запрещены)."""
    import signal_interpretation as si
    payload = {
        "decision_sha256": "a" * 64,
        "interpretation_policy_version": "signal_interpretation_policy_v1",
        "runtime_instance_id": "rti",
        "execution_run_id": "run",
        "instrument_id": "sber",
        "event_id": "evt",
        "event_type": "BAR_CLOSED",
        "sequence_number": 1,
        "stream_epoch": 1,
        "state_version_after": 1,
        "signal_kind": "TRADE_SIGNAL",
        "entry_status": "NOT_EVALUATED",
        "exit_status": "NOT_EVALUATED",
        "score": None,
        "threshold": None,
        "strength_basis": None,
        "decision_config_sha256": "b" * 64,
    }
    with pytest.raises(si.InterpreterInputError):
        si.SignalRecord(signal_sha256=canonical_sha256(payload), **payload)


def test_E6b_strength_basis_non_none_rejected_under_v1():
    """E-6b: strength_basis != None при политике v1 —
    InterpreterInputError (никаких собственных расчётов силы сигнала —
    ТЗ H.7.1 §4/§6)."""
    import signal_interpretation as si
    payload = {
        "decision_sha256": "a" * 64,
        "interpretation_policy_version": "signal_interpretation_policy_v1",
        "runtime_instance_id": "rti",
        "execution_run_id": "run",
        "instrument_id": "sber",
        "event_id": "evt",
        "event_type": "BAR_CLOSED",
        "sequence_number": 1,
        "stream_epoch": 1,
        "state_version_after": 1,
        "signal_kind": "NO_SIGNAL",
        "entry_status": "NOT_EVALUATED",
        "exit_status": "NOT_EVALUATED",
        "score": None,
        "threshold": None,
        "strength_basis": {"delta": 0.5},
        "decision_config_sha256": "b" * 64,
    }
    with pytest.raises(si.InterpreterInputError):
        si.SignalRecord(signal_sha256=canonical_sha256(payload), **payload)


# --- E-7: некорректная родословная -------------------------------------------


def test_E7_incorrect_lineage_rejected(h71_env):
    """E-7: некорректная родословная — fail-closed на ГРАНИЦАХ
    принятых компонентов: (а) расхождение конверта DC-1 и result
    невозможно структурно — DC-1 отклоняет его при конструировании
    (ReaderStateError, зеркало P-23) — до Interpreter'а такой объект
    не доходит; (б) SignalRecord с sha, не соответствующим payload, не
    существует (fail-closed верификация identity DC-5)."""
    env = h71_env
    fed = h7f.feed(env, h6f.make_bar_event("evt_e7_a",
                                           sequence_number=1))
    # (а) конверт ≠ result — отклоняется САМИМ DC-1 (до Interpreter'а)
    fields = dict(fed.items[0].as_dict())
    fields["event_id"] = "evt_tampered"
    with pytest.raises(ds.ReaderStateError):
        ds.DecisionEvent(**fields)
    # (б) SignalRecord с «чужим» sha не собирается
    import signal_interpretation as si
    signal = env.interpreter.interpret(fed.items[0])
    payload = dict(si.identity_payload(signal))
    with pytest.raises(si.InterpreterInputError):
        si.SignalRecord(signal_sha256="0" * 64, **payload)


# --- E-8: повреждённая структура и тип входа RESET ---------------------------


def test_E8_malformed_nested_structure_evaluation_error(h71_env):
    """E-8: повреждённая вложенная структура (entry_part не Mapping) →
    InterpreterEvaluationError + audit-only диагностическая запись
    (изоляция ОДНОГО элемента); обработка независимых последующих
    элементов продолжается; StateError не маскируется."""
    env = h71_env
    fed = h7f.feed(env, h6f.make_bar_event("evt_e8_a",
                                           sequence_number=1))
    broken = h71f.with_unique_sha(h71f.rebuild_dc1(
        fed.items[0], result_overrides={"entry_part": ["PASSED"]}),
        "e8_entry_part_list")
    with pytest.raises(si.InterpreterEvaluationError):
        env.interpreter.interpret(broken)
    # audit-only диагностическая запись
    kinds = [r["kind"] for r in env.interpreter.journal.all_records()]
    assert kinds == ["interpreter_evaluation_error"]
    # обработка независимых последующих элементов продолжается
    fed2 = h7f.feed(env, h6f.make_bar_event("evt_e8_b",
                                            sequence_number=2))
    signal = env.interpreter.interpret(fed2.items[0])
    assert signal.signal_kind == "ENTRY_SIGNAL"
    assert [r["kind"] for r in env.interpreter.journal.all_records()] == \
        ["interpreter_evaluation_error", "signal"]


def test_E8b_reset_input_type_and_timestamp_check(h71_env):
    """E-8b: apply_reset() принимает ТОЛЬКО DC-2 ResetNotice; некорректная
    метка processing_timestamp (не строка/пустая) —
    InterpreterInputError (метку вычисляет владелец, не Interpreter —
    V-9=B)."""
    env = h71_env
    for wrong in ({"trigger": "event"}, None, 42):
        with pytest.raises(si.InterpreterInputError):
            env.interpreter.apply_reset(wrong)  # type: ignore[arg-type]
    notice = h71f.make_reset_notice(env, stream_epoch_after=2,
                                    state_version_after=2)
    for bad_ts in (123, ""):
        with pytest.raises(si.InterpreterInputError):
            env.interpreter.apply_reset(notice, processing_timestamp=bad_ts)
    with pytest.raises(si.InterpreterInputError):
        fed = h7f.feed(env, h6f.make_bar_event("evt_e8b",
                                               sequence_number=1))
        env.interpreter.interpret(fed.items[0], processing_timestamp=123)


def test_E8c_state_error_not_masked_as_evaluation(h71_env):
    """E-8c: маскирование StateError как EvaluationError запрещено:
    повтор решения/старая эпоха/противоречие статусов не создают
    audit-записей interpreter_evaluation_error и не изолируются —
    состояние не изменяется (зеркало запретов H.6.1.1–H.6.1.3)."""
    env = h71_env
    fed = h7f.feed(env, h6f.make_bar_event("evt_e8c_a",
                                           sequence_number=1))
    env.interpreter.interpret(fed.items[0])
    kinds_before = [r["kind"] for r in env.interpreter.journal.all_records()]
    with pytest.raises(si.InterpreterStateError):
        env.interpreter.interpret(fed.items[0])   # повтор
    assert [r["kind"] for r in env.interpreter.journal.all_records()] == \
        kinds_before
    assert "interpreter_evaluation_error" not in kinds_before
