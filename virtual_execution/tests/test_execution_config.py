# virtual_execution/tests/test_execution_config.py
# SAMSUNG V4 — STAGE H.7.5 IMPLEMENTATION V1 — GROUP B: EXECUTION
# CONFIGURATION AND POLICY (ED-18; N-12; U-7).
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# Обязательные сценарии (ТЗ §9): 1. execution_enabled=False — нет заявок,
# Fill и VPM mutations; 3. Risk DENIED — исполнение запрещено; 21. два
# открытых слота VPM — POSITION_VIEW_AMBIGUOUS.
# Плюс: наблюдаемость отказа (ED-18), PERMITTED ≠ приказ, policy-binding
# (§4.7.6), один инструмент на rid (ED-28).
#
# Двойники в этих тестах — ТОЛЬКО канала данных (PositionStateSource),
# не защищённых компонентов: VPM/H5/H3/Risk Gate всегда реальные.

from __future__ import annotations

import pytest

import virtual_execution as ve
from virtual_position import PositionInputError   # CORRECTION C: РЕАЛЬНЫЙ
# cut производства view [ФАКТ manager.py:1747-1751] — нормативная
# классификация §3.1 ТЗ Correction C
from virtual_execution.errors import ExecutionInputError, ExecutionStateError
from virtual_execution.engine import PositionStateSourceUnavailable
from virtual_execution.composition import VpmPositionStateSource
from virtual_execution.validation import reconstruct_signal, \
    reconstruct_verdict

from stack import (
    INSTRUMENT_X,
    INSTRUMENT_Y,
    H75Stack,
    build_position_policy,
    make_bar_event,
)

MARKER = pytest.mark.h75_impl


def _entry_bars():
    return [
        make_bar_event("cfg-b0", INSTRUMENT_X, "run_x", 1,
                       "2026-12-01T10:01:00Z", 1,
                       {"open": 101.0, "high": 102.0, "low": 100.0,
                        "close": 101.5, "volume": 11.0}),
        make_bar_event("cfg-b1", INSTRUMENT_X, "run_x", 2,
                       "2026-12-01T10:02:00Z", 1,
                       {"open": 102.0, "high": 103.0, "low": 101.0,
                        "close": 102.5, "volume": 12.0}),
    ]


def _view_or_flat(vpm, rid):
    view = vpm.position_view(rid)
    return view.as_dict() if view is not None else None


def _no_position(vpm, rid):
    """Позиционных мутаций нет: view отсутствует или FLAT (материализация
    instance-записи VPM при первом публичном чтении не является мутацией
    позиции; авторитет — пустой PositionJournal)."""
    view = vpm.position_view(rid)
    return view is None or view.status == "FLAT"


@MARKER
class TestExecutionDisabled:
    def test_scenario_1_disabled_no_orders_no_fills_no_vpm_mutations(self):
        """Сценарий 1: execution_enabled=False — нет заявок, Fill и VPM
        mutations; отказ наблюдаем (order_not_created
        EXECUTION_NOT_PERMITTED, ED-18)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=False)
        rid = stack.primary_rid()
        view_before = _view_or_flat(stack.vpm, rid)
        result = stack.composition.run(_entry_bars(), mode="interleaved")
        assert result.orders_created == 0
        assert result.fills_created == 0
        assert result.fills_applied == 0
        assert result.orders_cancelled == 0
        assert not result.halted
        # отказ наблюдаем в собственном журнале слоя
        kinds = [record["kind"] for record in
                 stack.engine.journal.all_records()]
        assert "order_not_created" in kinds
        not_created = [record for record
                       in stack.engine.journal.all_records()
                       if record["kind"] == "order_not_created"]
        assert not_created[0]["payload"]["reason"] == \
            "EXECUTION_NOT_PERMITTED"
        assert _no_position(stack.vpm, rid)
        # VPM: НИ ОДНОЙ позиционной мутации (kind=transition); записи
        # advance_confirmation — легитимные PD-20 подтверждения
        transition_records = [record for record
                              in stack.vpm.journal.all_records()
                              if record["kind"] == "transition"]
        assert transition_records == []
        assert stack.engine.pending_orders() == ()

    def test_scenario_1_disabled_batch_post_pass_identical(self):
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=False)
        result = stack.composition.run(_entry_bars(),
                                       mode="batch_post_pass")
        assert result.orders_created == 0
        kinds = [record["kind"] for record in
                 stack.engine.journal.all_records()]
        assert "order_not_created" in kinds

    def test_engine_direct_disabled_returns_outcome(self):
        """Glue обращается к движку для КАЖДОГО allowed-вердикта (ED-18):
        при execution_enabled=False движок возвращает fail-closed результат
        и журналирует audit-only запись; «замалчивание glue» запрещено."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=False)
        result = stack.composition.run(_entry_bars(), mode="interleaved")
        signals = stack.composition.detailed_report()["signals"]
        assert any(entry["signal"]["signal_kind"] == "ENTRY_SIGNAL"
                   for entry in signals)
        assert result.orders_created == 0


@MARKER
class TestRiskDenied:
    def test_scenario_3_risk_denied_no_execution(self):
        """Сценарий 3: Risk DENIED — исполнение запрещено; доказательства
        — RiskJournal; EJ-записей ордера НЕТ (ARCH §12.3 сц.20)."""
        import risk_gate as rg
        import validators.canonical as vc
        from risk_gate.policy import ConstraintSpec
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        specs = {"MAX_ACTIVE_POSITIONS": ConstraintSpec(enabled=True,
                                                        limit=0)}
        payload = {
            "profile_id": "denying_profile",
            "risk_policy_version": "denying_v1",
            "constraints": {group: spec.as_dict()
                            for group, spec in sorted(specs.items())},
        }
        denying = rg.RiskProfile(
            risk_policy_sha256=vc.canonical_sha256(payload),
            profile_id="denying_profile",
            risk_policy_version="denying_v1",
            constraints=specs)
        stack.gate.set_profile(stack.primary_rid(), denying)
        result = stack.composition.run(_entry_bars(), mode="interleaved")
        assert result.orders_created == 0
        verdicts = stack.composition.detailed_report()["verdicts"]
        assert verdicts and verdicts[-1]["verdict"]["allowed"] is False
        kinds = [record["kind"] for record in
                 stack.engine.journal.all_records()]
        assert "order_created" not in kinds
        assert "order_not_created" not in kinds   # движок НЕ вызывался

    def test_denied_verdict_to_engine_fails_closed(self):
        """PERMITTED ≠ приказ [ФАКТ verdict.py docstring]: не-allowed
        вердикт в движке — дефект композиции (громкий отказ; движок НЕ
        ослабляет решения Risk Gate). DENIED-вердикт строится НАСТОЯЩИМ
        RiskGate на РЕАЛЬНОМ SignalRecord настоящего интерпретатора."""
        import risk_gate as rg
        from risk_gate.policy import ConstraintSpec
        import validators.canonical as vc
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        stack.composition.run(_entry_bars(), mode="interleaved")
        report = stack.composition.detailed_report()
        signal = reconstruct_signal(report["signals"][-1]["signal"])
        specs = {"MAX_ACTIVE_POSITIONS": ConstraintSpec(enabled=True,
                                                        limit=0)}
        payload = {
            "profile_id": "denying_profile",
            "risk_policy_version": "denying_v1",
            "constraints": {group: spec.as_dict()
                            for group, spec in sorted(specs.items())},
        }
        denying = rg.RiskProfile(
            risk_policy_sha256=vc.canonical_sha256(payload),
            profile_id="denying_profile",
            risk_policy_version="denying_v1",
            constraints=specs)
        # НАСТОЯЩИЙ (свежий) RiskGate с denying-профилем: после прогона
        # профиль основного gate заменить нельзя (RQ-7/8/9 — граница
        # RESET), поэтому denied-вердикт строится отдельным реальным
        # экземпляром RiskGate на том же реальном SignalRecord
        fresh_gate = rg.RiskGate()
        fresh_gate.set_profile(rid, denying)
        context = stack.composition._risk_context_factory({
            "risk_context_version": "risk_context_v1",
            "context_id": f"ctx_{signal.signal_sha256[:12]}",
            "runtime_instance_id": signal.runtime_instance_id,
            "execution_run_id": signal.execution_run_id,
            "instrument_id": signal.instrument_id,
            "stream_epoch": signal.stream_epoch,
            "state_version": signal.state_version_after,
            "state_sha256": None,
            "provided_sections": ("PORTFOLIO_POSITIONS",),
            "active_positions_count": 0,
            "instrument_positions_count": 0,
            "instrument_exposure": None,
            "total_exposure": None,
            "period_pnl": None,
            "consecutive_losses": None,
        })
        verdict = fresh_gate.check(signal, context)
        assert verdict.allowed is False
        with pytest.raises(ExecutionInputError):
            stack.engine.process_allowed_decision(signal, verdict)


@MARKER
class TestPolicyBindingAndCompositionContract:
    def test_policy_binding_mismatch_refused_at_construction(self):
        """§4.7.6: движок и VPM обязаны получить РОВНО ОДИН frozen объект
        политики; расхождение (другая политика — другое
        position_config_sha256) → дефект композиции (fail-closed)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        # политика с ДРУГИМ количеством → другой position_config_sha256
        other_policy = _variant_policy()
        assert other_policy.position_config_sha256 != \
            stack.position_policy.position_config_sha256
        with pytest.raises(ve.ExecutionConfigError):
            ve.ExecutionEngine(policy=other_policy,
                               config=stack.execution_config,
                               state_source=VpmPositionStateSource(stack.vpm))

    def test_scenario_21_two_open_slots_position_view_ambiguous(self):
        """Сценарий 21: два открытых слота VPM → POSITION_VIEW_AMBIGUOUS,
        fail-closed (движок НЕ выбирает произвольный слот; U-9 DEFERRED;
        §4.7.7: view отказался → order_not_created(POSITION_VIEW_
        AMBIGUOUS)). Двойник — ТОЛЬКО канала данных (эмуляция
        документированного cut [ФАКТ manager.py:1749-1753]); VPM
        реален."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()

        class AmbiguousSource(VpmPositionStateSource):
            """Двойник канала данных: воспроизводит отказ публичного
            position_view при >1 открытых слотах (v1 cut); отображение
            отказа в POSITION_VIEW_AMBIGUOUS выполняет РЕАЛЬНЫЙ glue-
            источник."""

            def _read_position_view(self, r):
                raise PositionInputError(
                    f"position_view({r!r}): >1 открытых слотов — v1 view "
                    "требует селектор слота (эмуляция cut)")

        stack.engine._state_source = AmbiguousSource(stack.vpm)
        result = stack.composition.run(_entry_bars(), mode="interleaved")
        assert result.orders_created == 0
        not_created = [record for record
                       in stack.engine.journal.all_records()
                       if record["kind"] == "order_not_created"]
        assert not_created[0]["payload"]["reason"] == \
            "POSITION_VIEW_AMBIGUOUS"

    def test_ed28_multi_instrument_same_rid_forbidden(self):
        """ED-28: один instrument_id на runtime_instance_id;
        мульти-инструментальный FILL в одном rid ЗАПРЕЩЁН (громко;
        execution_protocol_violation запись)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        stack.composition.run(_entry_bars(), mode="interleaved")
        assert len(stack.engine.pending_orders(rid)) == 1
        # реальный SignalRecord другого инструмента для ТОГО ЖЕ rid:
        # берётся настоящий конверт DC-1 из конвейера и интерпретируется
        # НАСТОЯЩИМ интерпретатором H.7.1 с заменой instrument_id
        # (identity конверта пересчитывается; interpretation_policy v1
        # даёт реальный SignalRecord)
        report = stack.composition.detailed_report()
        del report
        signal_y = self._signal_other_instrument(stack, rid)
        verdict = self._real_verdict(stack, signal_y)
        with pytest.raises(ExecutionStateError):
            stack.engine.process_allowed_decision(signal_y, verdict)
        violation_records = [record for record
                             in stack.engine.journal.all_records()
                             if record["kind"] ==
                             "execution_protocol_violation"]
        assert violation_records
        assert violation_records[0]["payload"]["detail"]["reason"] == \
            "MULTI_INSTRUMENT_FILL_FORBIDDEN"

    # --- вспомогательные (реальные компоненты; никаких моков доменов) --

    def _signal_other_instrument(self, stack, rid):
        """SignalRecord с другим instrument_id строится НАСТОЯЩИМ
        SignalInterpreter из РЕАЛЬНОГО DC-1 конверта конвейера (конверт
        и result согласованно модифицируются; decision_config_sha256 —
        РОВНО конфигурации настоящего движка H.6; decision_sha256 —
        fixture-identity для негативного корпуса ED-28)."""
        import decision_stream as ds
        report = stack.composition.detailed_report()
        envelope_payload = report["decision_events"][-1]
        result = dict(envelope_payload["result"])
        result["instrument_id"] = INSTRUMENT_Y
        result["event_id"] = "cfg-ed28"
        result["sequence_number"] = 3
        result["state_version_after"] = 5
        result["decision_sha256"] = "e" * 64
        envelope_payload = dict(envelope_payload)
        envelope_payload["instrument_id"] = INSTRUMENT_Y
        envelope_payload["event_id"] = "cfg-ed28"
        envelope_payload["sequence_number"] = 3
        envelope_payload["state_version_after"] = 5
        envelope_payload["decision_sha256"] = "e" * 64
        envelope_payload["result"] = result
        envelope = ds.DecisionEvent(**envelope_payload)
        return stack.interpreter.interpret(envelope)

    def _real_verdict(self, stack, signal):
        """Вердикт — НАСТОЯЩИЙ RiskGate.check (никаких моков)."""
        context = stack.composition._risk_context_factory({
            "risk_context_version": "risk_context_v1",
            "context_id": f"ctx_{signal.signal_sha256[:12]}",
            "runtime_instance_id": signal.runtime_instance_id,
            "execution_run_id": signal.execution_run_id,
            "instrument_id": signal.instrument_id,
            "stream_epoch": signal.stream_epoch,
            "state_version": signal.state_version_after,
            "state_sha256": None,
            "provided_sections": ("PORTFOLIO_POSITIONS",),
            "active_positions_count": 0,
            "instrument_positions_count": 0,
            "instrument_exposure": None,
            "total_exposure": None,
            "period_pnl": None,
            "consecutive_losses": None,
        })
        return stack.gate.check(signal, context)


def _variant_policy():
    """Политика-вариант (другое фиксированное количество → другой
    position_config_sha256; тот же реальный build_policy)."""
    import virtual_position as vp
    from stack import PROVIDER_SOURCE, POLICY_VERSION
    return vp.build_policy(
        position_policy_version=POLICY_VERSION,
        direction_policy={
            "mode": "OWNER_MAPPING",
            "mappings": {INSTRUMENT_X: "LONG", INSTRUMENT_Y: "LONG"},
            "direction_policy_version": "dir_v1",
        },
        quantity_policy={
            "mode": "OWNER_FIXED_VALUE",
            "fixed_value": 11.5,
            "mappings": {},
            "quantity_policy_version": "qty_v1",
        },
        price_policy={
            "basis": "OWNER_EXPLICIT",
            "provider_versions": [PROVIDER_SOURCE],
            "price_policy_version": "price_v1",
        },
        precision_policy={
            "rounding": "NONE", "tick_size": None,
            "price_precision": None,
            "precision_policy_version": "prec_v1",
        },
        fees_policy={
            "mode": "PER_TRANSITION_AMOUNT",
            "entry_fee_amount": 2.0, "exit_fee_amount": 3.0,
            "fee_policy_version": "fees_v1",
        },
        units_policy={
            "quantity_unit": "shares", "price_currency": "USD",
            "value_unit": "USD", "units_policy_version": "u_v1",
        },
        open_position_policy={"mode": "ENTRY_IGNORED_POSITION_OPEN"},
        reset_clearing_policy={"mode": "WITHOUT_REALIZATION"},
        valuation_policy={
            "exposure_basis": "MARK_PRICE",
            "scope": "RUNTIME_INSTANCE",
            "flat_exposure": "ZERO_WHEN_CONFIRMED",
        },
        period_policy={
            "period": "STREAM_EPOCH",
            "streak_rules": {"LOSS": "INCREMENT", "WIN": "RESET_TO_ZERO",
                             "BREAKEVEN": "UNCHANGED",
                             "RESET_CLEARING": "UNCHANGED"},
        },
    )
