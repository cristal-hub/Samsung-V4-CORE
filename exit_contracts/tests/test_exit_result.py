# exit_contracts/tests/test_exit_result.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE B. Матрица R-1...R-10
# (ТЗ §12.4; спецификация §18.2 TC-4; ратификация OD-2). [NEW-UNIT]
#
# Покрывают: корректный EVALUATED; корректный NO_EXIT; FULL/PARTIAL/
# PROTECTIVE как СТРУКТУРЫ (без разрешения маппинга/исполнения);
# non-EVALUATED без исхода; запрет исхода при non-EVALUATED; EVALUATED
# без исхода; неизвестные статус/исход; event binding validation;
# hash tampering; immutability; iff-условие в обе стороны; все семь
# статусов конструируемы; payload — только provenance.

from __future__ import annotations

import json

import pytest

from exit_contracts.errors import (
    ErrorCategory,
    ExitResultInvalidError,
)
from exit_contracts.exit_result import (
    EXIT_RESULT_V1,
    EvaluationStatus,
    EventBinding,
    ExitResult,
    ExitResultFactory,
    TradingOutcome,
    recomputed_exit_result_sha256,
)
from exit_contracts.versioning import UnsupportedVersionError

import hep16b_fixtures as fx

ALL_STATUSES = list(EvaluationStatus)
NON_EVALUATED = [s for s in ALL_STATUSES
                 if s is not EvaluationStatus.EVALUATED]
ALL_OUTCOMES = list(TradingOutcome)


# --- R-1: все семь статусов конструируемы -------------------------------------

def test_er_all_statuses_construction():
    ids = fx.FIXTURE_IDS
    binding = fx.event_binding()
    # EVALUATED — через evaluated() с исходом.
    evaluated = ExitResultFactory.evaluated(
        ids["block_instance_id"], binding, TradingOutcome.NO_EXIT, {})
    assert evaluated.evaluation_status is EvaluationStatus.EVALUATED
    assert evaluated.trading_outcome is TradingOutcome.NO_EXIT
    # Каждый не-EVALUATED статус — через not_evaluated() без исхода.
    for status in NON_EVALUATED:
        result = ExitResultFactory.not_evaluated(
            ids["block_instance_id"], binding, status, {})
        assert result.evaluation_status is status
        assert result.trading_outcome is None
    # Ровно семь статусов в закрытом словаре.
    assert len(ALL_STATUSES) == 7


# --- R-2: корректный NO_EXIT ----------------------------------------------------

def test_er_no_exit_constructs():
    result = fx.evaluated_result(TradingOutcome.NO_EXIT, {"checked": "yes"})
    assert result.evaluation_status is EvaluationStatus.EVALUATED
    assert result.trading_outcome is TradingOutcome.NO_EXIT
    assert result.is_evaluated is True


# --- R-3/R-4/R-5: FULL/PARTIAL/PROTECTIVE как структуры --------------------------

def test_er_full_outcome_structure_only():
    result = fx.evaluated_result(TradingOutcome.EXIT_CANDIDATE_FULL,
                                 {"level": 95.0})
    assert result.trading_outcome is TradingOutcome.EXIT_CANDIDATE_FULL
    # Структура НЕ является сигналом/маппингом: bool-путь в Stage B
    # отсутствует (таблица v0 пуста; закреплено матрицей A).


def test_er_partial_outcome_structure_without_executor():
    result = fx.evaluated_result(TradingOutcome.EXIT_CANDIDATE_PARTIAL,
                                 {"share": 0.5})
    assert result.trading_outcome is TradingOutcome.EXIT_CANDIDATE_PARTIAL
    # OD-7: PARTIAL не получает никакого рабочего исполнения в Stage B;
    # наличие значения в enum НЕ означает разрешение производить его
    # реальным executor'ом (ТЗ §7.3; структурная фиксация — адаптер
    # возвращает NO_BOOL, FSM-переходов нет).


def test_er_protective_update_structure_never_true():
    result = fx.evaluated_result(TradingOutcome.PROTECTIVE_LEVEL_UPDATED,
                                 {"level": 98.0})
    assert result.trading_outcome is TradingOutcome.PROTECTIVE_LEVEL_UPDATED
    # PROTECTIVE_LEVEL_UPDATED никогда не становится True (ратификация
    # §2.1(4)); в Stage B — всегда NO_BOOL.


def test_er_outcome_vocabulary_closed():
    assert sorted(o.value for o in ALL_OUTCOMES) == sorted([
        "NO_EXIT", "EXIT_CANDIDATE_FULL", "EXIT_CANDIDATE_PARTIAL",
        "PROTECTIVE_LEVEL_UPDATED"])


def test_er_status_vocabulary_closed():
    assert sorted(s.value for s in ALL_STATUSES) == sorted([
        "EVALUATED", "INSUFFICIENT_DATA", "INVALID_CONTEXT", "NO_POSITION",
        "DUPLICATE_EVENT", "BLOCKED_EVALUATION", "ERROR"])


# --- R-6: non-EVALUATED без исхода ----------------------------------------------

def test_er_non_evaluated_status_no_outcome():
    binding = fx.event_binding()
    for status in NON_EVALUATED:
        result = ExitResultFactory.not_evaluated(
            fx.FIXTURE_IDS["block_instance_id"], binding, status, {})
        assert result.trading_outcome is None
        assert result.is_evaluated is False


# --- R-7: запрет исхода при non-EVALUATED (обе стороны iff) ----------------------

def test_er_invalid_status_outcome_combinations():
    binding = fx.event_binding()
    ids = fx.FIXTURE_IDS
    for status in NON_EVALUATED:
        for outcome in ALL_OUTCOMES:
            with pytest.raises(ExitResultInvalidError):
                ExitResultFactory.not_evaluated(
                    ids["block_instance_id"], binding, status, {},
                    outcome=outcome)


def test_er_missing_outcome_forbidden_at_evaluated():
    # EVALUATED без исхода запрещён обоими фабричными путями.
    binding = fx.event_binding()
    ids = fx.FIXTURE_IDS
    with pytest.raises(ExitResultInvalidError):
        ExitResultFactory.not_evaluated(
            ids["block_instance_id"], binding, EvaluationStatus.EVALUATED,
            {})
    with pytest.raises(ExitResultInvalidError):
        ExitResultFactory.evaluated(
            ids["block_instance_id"], binding,
            None,  # type: ignore[arg-type]
            {})


def test_er_no_position_is_not_no_exit():
    # NO_POSITION != NO_EXIT: разные члены закрытого словаря статуса;
    # NO_POSITION не означает False и не является торговым исходом.
    assert EvaluationStatus.NO_POSITION is not EvaluationStatus.EVALUATED
    binding = fx.event_binding()
    no_position = ExitResultFactory.not_evaluated(
        fx.FIXTURE_IDS["block_instance_id"], binding,
        EvaluationStatus.NO_POSITION, {})
    no_exit = fx.evaluated_result(TradingOutcome.NO_EXIT,
                                  binding=binding)
    assert no_position.trading_outcome is None
    assert no_exit.trading_outcome is TradingOutcome.NO_EXIT
    # Даже payload-совпадение не делает их эквивалентными.
    assert no_position.evaluation_status is not \
        no_exit.evaluation_status


def test_er_error_path_preserves_payload_no_outcome():
    # ERROR несёт диагностику payload; исход отсутствует (BlockExecutionError
    # путь; транзакция гарантирует неизменность состояния — E-11).
    result = ExitResultFactory.not_evaluated(
        fx.FIXTURE_IDS["block_instance_id"], fx.event_binding(),
        EvaluationStatus.ERROR,
        {"error_class": "FixtureComputationError", "detail": "not real"})
    assert result.evaluation_status is EvaluationStatus.ERROR
    assert result.trading_outcome is None
    assert result.payload["error_class"] == "FixtureComputationError"


# --- R-8: неизвестные статус/исход -----------------------------------------------

def test_er_unknown_outcome_rejected():
    binding = fx.event_binding()
    with pytest.raises(ExitResultInvalidError):
        ExitResultFactory.evaluated(
            fx.FIXTURE_IDS["block_instance_id"], binding,
            "EXIT_CANDIDATE_HUGE",  # type: ignore[arg-type]
            {})
    with pytest.raises(ExitResultInvalidError):
        ExitResultFactory.evaluated(
            fx.FIXTURE_IDS["block_instance_id"], binding,
            1,  # type: ignore[arg-type]
            {})


def test_er_unknown_status_rejected():
    binding = fx.event_binding()
    with pytest.raises(ExitResultInvalidError):
        ExitResultFactory.not_evaluated(
            fx.FIXTURE_IDS["block_instance_id"], binding,
            "MAGIC_STATUS",  # type: ignore[arg-type]
            {})
    with pytest.raises(ExitResultInvalidError):
        ExitResultFactory.not_evaluated(
            fx.FIXTURE_IDS["block_instance_id"], binding,
            True,  # type: ignore[arg-type]
            {})


# --- R-9: event binding validation ------------------------------------------------

def test_er_invalid_event_binding_rejected():
    ids = fx.FIXTURE_IDS
    with pytest.raises(ExitResultInvalidError):
        ExitResultFactory.evaluated(
            ids["block_instance_id"], None,  # type: ignore[arg-type]
            TradingOutcome.NO_EXIT, {})
    with pytest.raises(ExitResultInvalidError):
        ExitResultFactory.evaluated(
            ids["block_instance_id"], {"event_id": "not-binding"},
            TradingOutcome.NO_EXIT, {})  # type: ignore[arg-type]


def test_er_event_binding_field_validation():
    with pytest.raises(ExitResultInvalidError):
        EventBinding(event_id="", sequence_number=1, stream_epoch=0,
                     state_version_after=0)
    for bad in (-1, 1.5, "1", True, None):
        with pytest.raises(ExitResultInvalidError):
            EventBinding(event_id="ev", sequence_number=bad,
                         stream_epoch=0, state_version_after=0)
        with pytest.raises(ExitResultInvalidError):
            EventBinding(event_id="ev", sequence_number=1,
                         stream_epoch=bad, state_version_after=0)
        with pytest.raises(ExitResultInvalidError):
            EventBinding(event_id="ev", sequence_number=1,
                         stream_epoch=0, state_version_after=bad)


def test_er_event_binding_is_provenance_not_bar_counter():
    # sequence_number binding — порядок/каузальность события; никакой
    # интерпретации как bar counter/duration (§6.8.2).
    binding = fx.event_binding(sequence_number=12345)
    result = fx.evaluated_result(TradingOutcome.NO_EXIT, binding=binding)
    assert result.event_binding.sequence_number == 12345
    for absent in ("bar_index", "bars_held", "duration_bars"):
        assert not hasattr(result.event_binding, absent)


def test_er_block_instance_id_validation():
    binding = fx.event_binding()
    for bad in ("", None, 5, True):
        with pytest.raises(ExitResultInvalidError):
            ExitResultFactory.evaluated(
                bad,  # type: ignore[arg-type]
                binding, TradingOutcome.NO_EXIT, {})
        with pytest.raises(ExitResultInvalidError):
            ExitResultFactory.not_evaluated(
                bad,  # type: ignore[arg-type]
                binding, EvaluationStatus.NO_POSITION, {})


# --- payload: JSON-safe provenance, не сигнал --------------------------------------

def test_er_payload_json_safe_frozen_provenance():
    result = fx.evaluated_result(TradingOutcome.NO_EXIT,
                                 {"level": 98.5, "ctx_sha": "abc"})
    with pytest.raises(Exception):
        result.payload["level"] = 0.0  # type: ignore[index]
    with pytest.raises(ExitResultInvalidError):
        fx.evaluated_result(TradingOutcome.NO_EXIT, {"x": float("nan")})
    with pytest.raises(ExitResultInvalidError):
        fx.evaluated_result(TradingOutcome.NO_EXIT, {"x": object()})
    # payload обязан быть отображением: список отклоняется фабрикой
    # напрямую (минуя dict()-нормализацию фикстуры).
    with pytest.raises(ExitResultInvalidError):
        ExitResultFactory.evaluated(
            fx.FIXTURE_IDS["block_instance_id"], fx.event_binding(),
            TradingOutcome.NO_EXIT, [1, 2])  # type: ignore[arg-type]
    with pytest.raises(ExitResultInvalidError):
        ExitResultFactory.not_evaluated(
            fx.FIXTURE_IDS["block_instance_id"], fx.event_binding(),
            EvaluationStatus.NO_POSITION, "not-a-mapping")  # type: ignore


def test_er_source_payload_mutation_does_not_leak():
    payload = {"level": 1.0, "inner": {"k": [1]}}
    result = fx.evaluated_result(TradingOutcome.NO_EXIT, payload)
    payload["inner"]["k"].append(9)
    payload["level"] = 42.0
    assert result.payload["level"] == 1.0
    assert list(result.payload["inner"]["k"]) == [1]


# --- hash tampering / immutability ----------------------------------------------------

def test_er_hash_tampering_rejected():
    result = fx.evaluated_result(TradingOutcome.NO_EXIT, {"level": 1.0})
    object.__setattr__(result, "block_instance_id", "tampered-block")
    assert recomputed_exit_result_sha256(result) != result.exit_result_sha256


def test_er_payload_tampering_detected():
    result = fx.evaluated_result(TradingOutcome.NO_EXIT, {"level": 1.0})
    object.__setattr__(result, "payload", {"level": 2.0})
    assert recomputed_exit_result_sha256(result) != result.exit_result_sha256


def test_er_frozen_immutability():
    result = fx.evaluated_result(TradingOutcome.NO_EXIT, {})
    with pytest.raises(Exception):
        result.evaluation_status = EvaluationStatus.ERROR  # type: ignore
    with pytest.raises(Exception):
        result.exit_result_sha256 = "0" * 64  # type: ignore[misc]
    binding = fx.event_binding()
    with pytest.raises(Exception):
        binding.sequence_number = 2  # type: ignore[misc]


def test_er_hash_roundtrip_and_key_order_independence():
    r1 = fx.evaluated_result(TradingOutcome.NO_EXIT,
                             {"a": 1, "b": 2, "c": {"d": 3}})
    # Пересборка с теми же значениями (другой порядок вставки payload).
    r2 = ExitResultFactory.evaluated(
        fx.FIXTURE_IDS["block_instance_id"], fx.event_binding(),
        TradingOutcome.NO_EXIT, {"c": {"d": 3}, "b": 2, "a": 1})
    assert r1.exit_result_sha256 == r2.exit_result_sha256
    assert recomputed_exit_result_sha256(r1) == r1.exit_result_sha256


def test_er_hash_excludes_itself():
    result = fx.evaluated_result(TradingOutcome.NO_EXIT, {"a": 1})
    payload = result.as_jsonable()
    without_hash = {k: v for k, v in payload.items()
                    if k != "exit_result_sha256"}
    from validators.canonical import canonical_sha256
    assert canonical_sha256(without_hash) == result.exit_result_sha256


# --- версия / JSON ---------------------------------------------------------------------

def test_er_version_gate():
    from exit_contracts.versioning import require_supported_version
    for bad in ("exit_result_v2", "exit_result_v0", "", None, 1, True):
        with pytest.raises(UnsupportedVersionError):
            require_supported_version(
                bad, frozenset({EXIT_RESULT_V1}), contract="ExitResult",
                field="exit_result_version")
    result = fx.evaluated_result(TradingOutcome.NO_EXIT, {})
    assert result.exit_result_version == EXIT_RESULT_V1


def test_er_json_safety_roundtrip():
    result = fx.evaluated_result(TradingOutcome.NO_EXIT,
                                 {"level": 1.0})
    payload = json.loads(json.dumps(result.as_jsonable()))
    assert payload["exit_result_version"] == EXIT_RESULT_V1
    assert payload["evaluation_status"] == "EVALUATED"
    assert payload["trading_outcome"] == "NO_EXIT"
    assert payload["event_binding"]["sequence_number"] == 42
    for status in NON_EVALUATED:
        ne = fx.not_evaluated_result(status)
        ne_payload = json.loads(json.dumps(ne.as_jsonable()))
        assert ne_payload["trading_outcome"] is None


# --- категории -------------------------------------------------------------------------

def test_er_error_categories():
    assert ExitResultInvalidError.CATEGORY is ErrorCategory.TECHNICAL


def test_er_direct_constructor_forbidden():
    with pytest.raises(ExitResultInvalidError):
        ExitResult(exit_result_version=EXIT_RESULT_V1,
                   block_instance_id="b", event_binding=fx.event_binding(),
                   evaluation_status=EvaluationStatus.EVALUATED,
                   trading_outcome=TradingOutcome.NO_EXIT, payload={},
                   exit_result_sha256="0" * 64)
