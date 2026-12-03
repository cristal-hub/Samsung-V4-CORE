# risk_gate/tests/h72_test_fixtures.py
# SAMSUNG V4 — STAGE H.7.2.5. Тестовые фабрики Risk Gate.
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Fixture-политика (наследуется от H.6/H.7.0/H.7.1, [ПРИНЯТО]):
# движки собираются ТОЛЬКО принятой фабрикой H.6 (h6_test_fixtures) на
# fixture-блоках каталога H.3; DC-1/DC-2 поступают ТОЛЬКО через
# публичный API Reader'а H.7.0 (decision_stream); DC-5 SignalRecord —
# ТОЛЬКО из Signal Interpreter (H.7.1); RiskProfile/RiskContext —
# ТОЛЬКО через публичные конструкторы risk_gate (данные владельца —
# fixture-значения); никакой торговой логики; risk_gate не изменяется.
#
# Численные значения лимитов в fixture-профилях — ТЕСТОВЫЕ данные
# владельца (прецедент матрицы тестов IMPLEMENTATION_ROADMAP.md §3:
# «тест B не содержит "магических" значений кроме fixture-данных
# владельца»); Risk Gate собственных лимитов не содержит.

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, Dict, Mapping, Optional

import decision_stream as ds
import risk_gate as rg
import signal_interpretation as si

import h6_test_fixtures as h6f
import h7_test_fixtures as h7f

import validators.canonical as vc

from risk_gate.context import RiskContext
from risk_gate.policy import ConstraintSpec, RiskProfile

# --- fixture-identity владельца ---------------------------------------

RISK_POLICY_VERSION_V1 = "risk_policy_v1"
RISK_CONTEXT_VERSION_V1 = "risk_context_v1"


def make_profile(constraints: Mapping[str, Mapping[str, Any]], *,
                 profile_id: str = "p_owner_v1",
                 risk_policy_version: str = RISK_POLICY_VERSION_V1) -> \
        RiskProfile:
    """RiskProfile из fixture-данных владельца (публичный конструктор;
    sha вычисляется по утверждённому контракту — самоверификация
    fail-closed). constraints: {group_code: {"enabled": bool,
    "limit": number}}. ConstraintSpec конструируются ПЕРВЫМИ —
    некорректные enabled/limit отклоняются RiskGateConfigError до
    вычисления sha (зеркало реального пути владельца)."""
    specs = {
        group_code: ConstraintSpec(enabled=spec["enabled"],
                                   limit=spec["limit"])
        for group_code, spec in constraints.items()
    }
    payload = {
        "profile_id": profile_id,
        "risk_policy_version": risk_policy_version,
        "constraints": {
            group_code: spec.as_dict()
            for group_code, spec in specs.items()
        },
    }
    return RiskProfile(
        risk_policy_sha256=vc.canonical_sha256(payload),
        profile_id=profile_id,
        risk_policy_version=risk_policy_version,
        constraints=specs,
    )


def make_ctx(signal, **overrides: Any) -> RiskContext:
    """RiskContext, связанный с проверяемым DC-5 (identity-блок — из
    полей сигнала; разделы/значения — fixture-данные владельца через
    overrides; sha вычисляется по утверждённому контракту)."""
    fields: Dict[str, Any] = dict(
        risk_context_version=RISK_CONTEXT_VERSION_V1,
        context_id=f"ctx_{signal.signal_sha256[:12]}",
        runtime_instance_id=signal.runtime_instance_id,
        execution_run_id=signal.execution_run_id,
        instrument_id=signal.instrument_id,
        stream_epoch=signal.stream_epoch,
        state_version=signal.state_version_after,
        state_sha256=None,
        provided_sections=(),
        active_positions_count=None,
        instrument_positions_count=None,
        instrument_exposure=None,
        total_exposure=None,
        period_pnl=None,
        consecutive_losses=None,
    )
    fields.update(overrides)
    sha = vc.canonical_sha256(dict(fields))
    return RiskContext(risk_context_sha256=sha, **fields)


def make_raw_ctx(signal, **overrides: Any) -> RiskContext:
    """RiskContext с СИНТАКСИЧЕСКИ валидным, но не вычисленным sha
    («0»*64) — для fail-closed тестов класса A, где структурная
    некорректность (NaN/Infinity) обязана быть отклонена ВАЛИДАЦИЕЙ
    КОНСТРУКТОРА до всякой канонизации (шаг 4 чисел предшествует
    верификации sha). Владелец с не-канонизируемым payload не может
    вычислить sha — конструктор отклоняет объект как класс A."""
    fields: Dict[str, Any] = dict(
        risk_context_version=RISK_CONTEXT_VERSION_V1,
        context_id=f"ctx_{signal.signal_sha256[:12]}",
        runtime_instance_id=signal.runtime_instance_id,
        execution_run_id=signal.execution_run_id,
        instrument_id=signal.instrument_id,
        stream_epoch=signal.stream_epoch,
        state_version=signal.state_version_after,
        state_sha256=None,
        provided_sections=(),
        active_positions_count=None,
        instrument_positions_count=None,
        instrument_exposure=None,
        total_exposure=None,
        period_pnl=None,
        consecutive_losses=None,
    )
    fields.update(overrides)
    return RiskContext(risk_context_sha256="0" * 64, **fields)


def corrupt(context: RiskContext, field_name: str, value: Any) -> None:
    """ПОРЧА объекта ПОСЛЕ конструирования (только для fail-closed
    тестов класса A на границе Risk Gate: объект, миновавший
    конструкторскую валидацию, обязан быть отклонён каноническим
    шагом 4 конвейера). Не имитирует фабричный путь — имитирует
    повреждённый/подменённый объект во входе check()."""
    object.__setattr__(context, field_name, value)


def attach_gate(env) -> SimpleNamespace:
    """Risk Gate поверх существующей среды H.7.1 (DC-5 — только из
    Interpreter'а)."""
    gate = rg.RiskGate()
    return SimpleNamespace(
        **{key: value for key, value in vars(env).items()},
        gate=gate,
    )


def feed_entry(env, event_id: str, *, sequence_number: int = 1,
               block_outputs: Optional[Mapping[str, Any]] = None):
    """Канонический INLINE-такт ENTRY: decide() → consume() →
    interpret(). Возвращает namespace с fed/dc1/signal."""
    step = h71f_interpret(env, h6f.make_bar_event(
        event_id, sequence_number=sequence_number),
        block_outputs=block_outputs)
    return step


def h71f_interpret(env, event, *, block_outputs: Optional[Mapping[str,
                       Any]] = None, state_version_after: int = 1):
    """Полный INLINE-такт через принятые фабрики H.7.0/H.7.1
    (зеркало h71_test_fixtures.interpret — локальная обёртка ради
    явного события)."""
    fed = h7f.feed(env, event, block_outputs=block_outputs,
                   state_version_after=state_version_after)
    dc1 = fed.items[0] if fed.items else None
    signal = env.interpreter.interpret(dc1) if dc1 else None
    return SimpleNamespace(fed=fed, result=fed.result, items=fed.items,
                           dc1=dc1, signal=signal)


def interpret_session(env, event_id: str, *, sequence_number: int = 1):
    """INLINE-такт SESSION-события → NO_SIGNAL (прецедент
    interpret_session H.7.1)."""
    return h71f_interpret(env, h6f.make_session_event(
        event_id, sequence_number=sequence_number))


def feed_error(env, event):
    """INLINE-такт с валидным DECISION_ERROR DecisionResult →
    ERROR_SIGNAL (V-12=A; прецедент feed_error H.7.1 — публичная
    фабрика H.6/H.7.0)."""
    from h7_test_fixtures import build_error_result
    error_result = build_error_result(env, event)
    decision_input = h6f.unit_input(
        env.engine, event, dict(h7f.DEMO_BLOCK_OUTPUTS),
        runtime_instance_id=env.runtime_instance_id,
        instrument_id=env.instrument_id,
        execution_run_id=env.execution_run_id)
    items = h7f.feed_raw(env, event, decision_input.outcome, error_result)
    dc1 = items[0]
    signal = env.interpreter.interpret(dc1)
    return SimpleNamespace(fed=items, dc1=dc1, signal=signal,
                           result=error_result)


def make_exit_env(*, runtime_instance_id: str = h7f.RUNTIME_INSTANCE_A):
    """Среда H.6 с exit-логикой + Reader + Interpreter (прецедент
    make_exit_env H.7.1)."""
    return h71f_make_exit_env(runtime_instance_id=runtime_instance_id)


def h71f_make_exit_env(*, runtime_instance_id: str):
    from h71_test_fixtures import make_exit_env as _make
    return _make(runtime_instance_id=runtime_instance_id)


def feed_exit(env, event_id: str, *, sequence_number: int = 1,
              fired: bool = True):
    """Канонический INLINE-такт EXIT: decide() → consume() →
    interpret(). Возвращает namespace с fed/dc1/signal."""
    from h71_test_fixtures import feed_exit as _feed
    fed = _feed(env, h6f.make_bar_event(event_id,
                                        sequence_number=sequence_number),
                fired=fired)
    dc1 = fed.items[0]
    signal = env.interpreter.interpret(dc1)
    return SimpleNamespace(fed=fed, dc1=dc1, signal=signal)


def make_reset_notice(env_or_signal, *, stream_epoch_after: int,
                      trigger: str = ds.RESET_TRIGGER_EVENT) -> \
        ds.ResetNotice:
    """DC-2 ResetNotice с identity прогона (прецедент
    make_reset_notice H.7.1; trigger='api' — event_id=None и
    sequence_number=None [ФАКТ decision_input.py:40])."""
    if trigger == ds.RESET_TRIGGER_API:
        event_id = None
        sequence_number = None
    else:
        event_id = "evt_reset_src"
        sequence_number = 99
    return ds.ResetNotice(
        runtime_instance_id=env_or_signal.runtime_instance_id,
        trigger=trigger,
        stream_epoch_after=stream_epoch_after,
        state_version_after=1,
        event_id=event_id,
        sequence_number=sequence_number,
        execution_run_id=env_or_signal.execution_run_id,
        instrument_id=env_or_signal.instrument_id,
    )


# --- fixture-профили владельца (ТЕСТОВЫЕ численные значения) ----------

PROFILE_FULL_V1: Mapping[str, Mapping[str, Any]] = {
    "MAX_ACTIVE_POSITIONS": {"enabled": True, "limit": 5},
    "MAX_POSITIONS_PER_INSTRUMENT": {"enabled": True, "limit": 2},
    "MAX_INSTRUMENT_EXPOSURE": {"enabled": True, "limit": 1000.0},
    "MAX_TOTAL_EXPOSURE": {"enabled": True, "limit": 5000.0},
    "MIN_PERIOD_PNL": {"enabled": True, "limit": -10000.0},
    "MAX_CONSECUTIVE_LOSSES": {"enabled": True, "limit": 3},
}

PROFILE_SINGLE_V1: Mapping[str, Mapping[str, Any]] = {
    "MAX_ACTIVE_POSITIONS": {"enabled": True, "limit": 5},
}

PROFILE_ALL_DISABLED_V1: Mapping[str, Mapping[str, Any]] = {
    "MAX_ACTIVE_POSITIONS": {"enabled": False, "limit": 5},
    "MIN_PERIOD_PNL": {"enabled": False, "limit": -10000.0},
}

# Полный контекст: все пять разделов объявлены в lex-порядке
# (fixture-данные владельца; значения не нарушают лимиты
# PROFILE_FULL_V1).
CTX_FULL: Mapping[str, Any] = dict(
    provided_sections=("CONSECUTIVE_LOSSES", "CUMULATIVE_RESULT",
                       "INSTRUMENT_EXPOSURE", "PORTFOLIO_POSITIONS",
                       "TOTAL_EXPOSURE"),
    active_positions_count=2,
    instrument_positions_count=1,
    instrument_exposure=100.0,
    total_exposure=250.0,
    period_pnl=500.0,
    consecutive_losses=0,
)


def journal_kinds(gate) -> list:
    return [record["kind"] for record in gate.journal.all_records()]


def journal_kinds_for(gate, runtime_instance_id: str) -> list:
    return [record["kind"]
            for record in gate.journal.journal_for(runtime_instance_id)]
