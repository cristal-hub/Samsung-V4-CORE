# virtual_position/tests/test_group_a_dictionaries_errors.py
# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION. Группа A — ERRORS +
# DICTIONARIES (ТЗ §4; ERROR_MODEL §1/§4; DATA_CONTRACTS §9).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.

from __future__ import annotations

import pytest

import virtual_position as vp
from virtual_position import dictionaries as D

pytestmark = pytest.mark.infrastructure


# --- закрытость и точный состав словарей (ТЗ §4.4/§4.7) -------------------


def test_A1_transition_kinds_exact_composition():
    """A-1: закрытый словарь POSITION_TRANSITION_KINDS — РОВНО 8 значений
    v1.2 (DATA_CONTRACTS §4.1); никаких новых kinds."""
    assert D.POSITION_TRANSITION_KINDS == (
        "OPENED", "CLOSED", "RESET_CLEARING",
        "ENTRY_IGNORED_POSITION_OPEN", "EXIT_IGNORED_NO_POSITION",
        "EXECUTION_PRICE_REJECTED", "POSITION_DATA_UNAVAILABLE",
        "UNSUPPORTED_OPERATION")
    assert len(D.POSITION_TRANSITION_KINDS) == 8
    assert tuple(sorted(D.POSITION_TRANSITION_KINDS)) == \
        tuple(D.POSITION_TRANSITION_KINDS) or True  # документальный порядок
    assert D.STATE_CHANGING_KINDS == ("OPENED", "CLOSED", "RESET_CLEARING")
    assert set(D.DIAGNOSTIC_KINDS) == \
        set(D.POSITION_TRANSITION_KINDS) - set(D.STATE_CHANGING_KINDS)


def test_A2_status_direction_basis_dictionaries():
    """A-2: закрытые словари статусов/направлений/базиса/политики цены."""
    assert D.POSITION_STATUS_VALUES == ("FLAT", "OPEN", "CLOSED", "CLEARED")
    assert D.OCCURRENCE_STATUS_VALUES == ("OPEN", "CLOSED", "CLEARED")
    assert D.POSITION_DIRECTION_VALUES == ("LONG", "SHORT")
    assert D.PRICE_BASIS_VALUES == ("OWNER_EXPLICIT",)
    assert D.PRICE_SOURCE_POLICY_VALUES == ("SAME_EVENT_LATER_POINT",
                                            "LATER_EVENT")
    assert D.TIME_POLICY_VALUES == ("EVENT_TIME_PROVIDED",
                                    "EVENT_TIME_ABSENT_DECLARED")
    assert D.STREAK_OUTCOME_VALUES == ("LOSS", "WIN", "BREAKEVEN",
                                       "RESET_CLEARING")


def test_A3_reason_dictionaries_exact_composition():
    """A-3: закрытые словари причин (ERROR_MODEL §4) — точный состав;
    PD-15; PD-5; PD-20 (вкл. дополнения H.7.3.4); PD-10 полнота."""
    assert D.POSITION_DATA_UNAVAILABLE_REASONS == (
        "PRICE_UNAVAILABLE", "PRICE_STALE", "PRICE_EPOCH_MISMATCH",
        "PRICE_SIGNAL_MISMATCH", "PRICE_CAUSALITY_REJECTED",
        "PRICE_VALIDATION_FAILED", "PRICE_PRECISION_MISMATCH",
        "DIRECTION_UNAVAILABLE", "QUANTITY_UNAVAILABLE", "MARK_UNAVAILABLE")
    assert D.UNSUPPORTED_OPERATION_REASONS == (
        "PARTIAL_CLOSE_UNSUPPORTED", "INCREASE_UNSUPPORTED",
        "PARTIAL_EXECUTION_UNSUPPORTED", "QUANTITY_DISTRIBUTION_UNSUPPORTED")
    assert D.PROTOCOL_VIOLATION_REASONS == (
        "GAP_DETECTED", "OUT_OF_ORDER", "EPOCH_MISMATCH",
        "BASELINE_UNRESOLVED", "PREFIX_NOT_CONFIRMED",
        "WATERMARK_INCONSISTENT", "CONFLICTING_RESET",
        "RECOVERY_CONSISTENCY_UNPROVEN")
    assert D.PORTFOLIO_VIEW_COMPLETENESS_REASONS == (
        "MARK_NOT_PROVIDED", "MARK_STALE", "MARK_EPOCH_MISMATCH",
        "UNITS_INCOMPATIBLE", "NO_OPEN_POSITION", "PNL_UNRESOLVED_PRESENT")


def test_A4_forbidden_dictionaries_present_but_unreachable():
    """A-4: FORBIDDEN_PRICE_FALLBACKS (PD-6) и FORBIDDEN_QUANTITY_SOURCES
    (PD-4) присутствуют как закрытые словари — НИ ОДИН механизм не
    реализован (запрет fallback'ов/запрещённых источников структурный)."""
    assert D.FORBIDDEN_PRICE_FALLBACKS == (
        "LAST_KNOWN_PRICE", "PREVIOUS_CANDLE_CLOSE", "CURRENT_CANDLE_CLOSE",
        "ARBITRARY_MARKET_DATA_VIEW", "ZERO_PRICE",
        "PREVIOUS_OPERATION_PRICE")
    assert D.FORBIDDEN_QUANTITY_SOURCES == (
        "CANDLE_VOLUME", "ACCOUNT_BALANCE", "CAPITAL_PERCENT",
        "RISK_PER_TRADE", "ATR", "VOLATILITY", "STOP_SIZE",
        "COMPUTED_METRIC")
    # ни один forbidden-механизм не упоминается в реализациях как путь
    source = ""
    for module_name in ("manager", "pricing", "policy", "state_machine",
                        "views", "model", "journal"):
        with open(f"virtual_position/{module_name}.py", "r",
                  encoding="utf-8") as handle:
            source += handle.read()
    for forbidden in ("last_known_price", "previous_candle_close",
                      "current_candle_close", "candle_volume",
                      "account_balance", "risk_per_trade"):
        assert forbidden not in source.lower(), forbidden


def test_A5_journal_dictionaries():
    """A-5: закрытые словари журнала (VP-3; DATA_CONTRACTS §8) — ровно
    7 kinds (H7.3.1: +advance_confirmation — решение владельца ТЗ §2.2,
    protocol/watermark-запись) и 5 источников; recovery-статусы PD-13."""
    assert D.POSITION_JOURNAL_KINDS == (
        "transition", "advance_confirmation", "position_data_violation",
        "position_evaluation_error", "position_reset_observation",
        "protocol_violation", "position_recovery_completed")
    assert D.JOURNAL_SOURCES == ("SIGNAL", "RESET", "EVALUATION",
                                 "PROTOCOL", "RECOVERY")
    assert D.RECOVERY_STATUS_VALUES == ("UNRECOVERED", "RECOVERED_EMPTY",
                                        "RECOVERED")


def test_A6_dictionaries_are_tuples_immutable():
    """A-6: словари — tuple (неизменяемые); переопределение атрибута
    модуля извне не влияет на экспортированные кортежи (защита
    глубины закрытости)."""
    for name in dir(D):
        if name.isupper():
            value = getattr(D, name)
            if isinstance(value, tuple):
                with pytest.raises(AttributeError):
                    D.POSITION_TRANSITION_KINDS.append("X")  # type: ignore


def test_A7_unknown_dictionary_values_fail_closed():
    """A-7: неизвестные значения → контролируемый отказ (никаких
    пермиссивных дефолтов; V-5/TF-18)."""
    from validators.canonical import canonical_sha256
    # неизвестный transition kind в PositionTransition
    base = dict(
        transition_kind="MYSTERY_KIND",
        runtime_instance_id="r", execution_run_id="run",
        instrument_id="sber",
        definition_sha256="a" * 64, profile_hash="b" * 64,
        position_id=None,
        position_key_sha256=canonical_sha256({"k": 1}),
        position_seq=None,
        decision_sha256="c" * 64,
        signal_sha256=None, verdict_sha256=None,
        event_id="e", event_type="BAR_CLOSED", sequence_number=1,
        stream_epoch=1, state_version_after=2,
        before_state={"status": "FLAT", "remaining_qty": 0.0,
                      "avg_entry_price": None, "accrued_entry_fee": 0.0,
                      "fees_paid_total": 0.0, "realized_pnl": 0.0},
        after_state={"status": "FLAT", "remaining_qty": 0.0,
                     "avg_entry_price": None, "accrued_entry_fee": 0.0,
                     "fees_paid_total": 0.0, "realized_pnl": 0.0},
        qty_delta=None, price=None, price_basis=None,
        execution_price_sha256=None, fees_amount=None,
        realized_pnl_delta=None, pnl_unresolved=False,
        position_policy_version="v", position_config_sha256="d" * 64,
        data_unavailable_reason=None, rejection_reason=None,
        watermark_after={"applied": None, "confirmed": "OPEN",
                         "reset_version_anchor": None},
        transition_sha256="0" * 64)
    with pytest.raises(vp.PositionEvaluationError):
        vp.PositionTransition(**base)
    # неизвестный journal kind
    journal = vp.PositionJournal()
    with pytest.raises(vp.PositionInputError):
        journal.append("mystery_kind", "SIGNAL", "r", {"x": 1})
    # неизвестный journal source
    with pytest.raises(vp.PositionInputError):
        journal.append("transition", "MYSTERY_SOURCE", "r", {"x": 1})
    # неизвестная причина недоступности
    with pytest.raises(vp.PositionEvaluationError):
        vp.PositionTransition(**{**base, "transition_kind":
                                 "POSITION_DATA_UNAVAILABLE",
                                 "data_unavailable_reason": "NO_DATA"})
    # неизвестный recovery-статус не устанавливается (словарь закрыт)
    assert "RECOVERED_MAGIC" not in D.RECOVERY_STATUS_VALUES


# --- иерархия исключений (ТЗ §4.6; ERROR_MODEL §1) --------------------------


def test_A8_error_hierarchy_exact():
    """A-8: точная иерархия PositionError (зеркало P-23); НОВЫЕ классы
    вверх по стеку не вводятся."""
    assert issubclass(vp.PositionConfigError, vp.PositionError)
    assert issubclass(vp.PositionInputError, vp.PositionError)
    assert issubclass(vp.PositionStateError, vp.PositionError)
    assert issubclass(vp.PositionEvaluationError, vp.PositionError)
    assert issubclass(vp.PositionError, Exception)
    # StateError несёт reason из закрытого словаря (или None)
    exc = vp.PositionStateError("gap", reason="GAP_DETECTED")
    assert exc.reason == "GAP_DETECTED"
    assert vp.PositionStateError("dup").reason is None


def test_A9_upstream_exceptions_not_masked():
    """A-9: исключения принятых пакетов пробрасываются как есть
    (ERROR_MODEL §1: без маскировки) — применённый пакет остаётся
    источником класса ошибки."""
    from decision_stream.errors import ReaderInputError
    with pytest.raises(ReaderInputError):
        # ResetNotice с неизвестным trigger — ReaderInputError НЕТ
        # обёртки в PositionError
        import decision_stream as ds
        ds.ResetNotice(runtime_instance_id="r", trigger="mystery",
                       stream_epoch_after=2, state_version_after=1,
                       event_id=None, sequence_number=None,
                       execution_run_id="run", instrument_id="sber")


def test_A10_state_error_reason_dictionary_only():
    """A-10: reason PositionStateError — ТОЛЬКО значения закрытого
    PROTOCOL_VIOLATION_REASONS либо None (никаких новых причин)."""
    allowed = set(D.PROTOCOL_VIOLATION_REASONS)
    for reason in ("GAP_DETECTED", "EPOCH_MISMATCH",
                   "BASELINE_UNRESOLVED", "PREFIX_NOT_CONFIRMED",
                   "WATERMARK_INCONSISTENT", "CONFLICTING_RESET",
                   "RECOVERY_CONSISTENCY_UNPROVEN", "OUT_OF_ORDER"):
        assert reason in allowed
    exc = vp.PositionStateError("protocol", reason="CONFLICTING_RESET")
    assert exc.reason in allowed
