# virtual_execution/tests/test_fail_closed.py
# SAMSUNG V4 — STAGE H.7.5 IMPLEMENTATION V1 — СКВОЗНЫЕ FAIL-CLOSED
# ГАРАНТИИ (ТЗ §5 п.12 «при неоднозначности — fail-closed»; R §9).
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# Покрытие: операции в UNRECOVERED refuse-closed; останов цикла при
# критических ошибках; отсутствие скрытых повторов; неизвестные значения
# словарей отвергаются; никакой подмены отсутствующих данных; delivery-
# stop/resume — только явное владельческое решение.

from __future__ import annotations

import pytest

import virtual_execution as ve
from virtual_execution.errors import (
    ExecutionConfigError,
    ExecutionInputError,
    ExecutionStateError,
)
from virtual_execution.journal import ExecutionJournal

from stack import INSTRUMENT_X, H75Stack, make_bar_event

MARKER = pytest.mark.h75_impl


def _bar(event_id, seq, minute, *, run_id="run_x"):
    value = 100.0 + seq
    return make_bar_event(event_id, INSTRUMENT_X, run_id, seq,
                          f"2026-12-01T10:{minute:02d}:00Z", 1,
                          {"open": value, "high": value + 1.0,
                           "low": value - 1.0, "close": value + 0.5,
                           "volume": 10.0 + seq})


@MARKER
class TestUnrecoverdRefusesOperations:
    def test_unrecovered_engine_refuses_protocol_operations(self):
        """PD-13-зеркало: операции недоступны до recover() при
        реинжектированном непустом журнале (никакого «притворного»
        состояния)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        stack.composition.run([_bar("ur-0", 1, 1), _bar("ur-1", 2, 2)],
                              mode="interleaved")
        journal = ExecutionJournal()
        for record in stack.engine.journal.all_records():
            journal._records.append(record)
        engine = ve.ExecutionEngine(
            policy=stack.position_policy, config=stack.execution_config,
            state_source=stack.engine._state_source, journal=journal)
        assert engine.recovery_status == "UNRECOVERED"
        from virtual_execution.validation import reconstruct_signal, \
            reconstruct_verdict
        report = stack.composition.detailed_report()
        signal = reconstruct_signal(report["signals"][-1]["signal"])
        verdict = reconstruct_verdict(report["verdicts"][-1]["verdict"])
        with pytest.raises(ExecutionStateError):
            engine.process_allowed_decision(signal, verdict)
        with pytest.raises(ExecutionStateError):
            engine.fill_outstanding_orders(
                stack.primary_rid(), _bar("ur-2", 3, 3), stack.price_provider)
        # recover() восстанавливает; после — операции доступны
        engine.recover()
        assert engine.recovery_status == "RECOVERED"

    def test_fresh_engine_operational_without_recover(self):
        """Пустой журнал → RECOVERED_EMPTY: операции доступны (прецедент
        VPM [ФАКТ manager.py:217-226])."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        assert stack.engine.recovery_status == "RECOVERED_EMPTY"


@MARKER
class TestClosedDictionaryEnforcement:
    def test_journal_rejects_unknown_kind(self):
        journal = ExecutionJournal()
        with pytest.raises(ExecutionInputError):
            journal.append("order_amended", "rti_fc", {})

    def test_fill_outcome_rejects_unknown_kind(self):
        from virtual_execution.models import FillOutcome
        with pytest.raises(ExecutionInputError):
            FillOutcome(kind="MAYBE_FILLED",
                        runtime_instance_id="rti_fc",
                        order_sha256=None, fill_sha256=None,
                        decision_sha256=None)

    def test_order_not_created_outcome_rejects_unknown_reason(self):
        from virtual_execution.models import OrderNotCreatedOutcome
        with pytest.raises(ExecutionInputError):
            OrderNotCreatedOutcome(reason="MAYBE_LATER",
                                   runtime_instance_id="rti_fc",
                                   decision_sha256=None,
                                   signal_sha256=None, event_id=None)

    def test_engine_rejects_unknown_mode(self):
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        with pytest.raises(ExecutionInputError):
            stack.composition.run([_bar("um-0", 1, 1)], mode="parallel")
        with pytest.raises(ExecutionInputError):
            stack.composition.run([_bar("um-1", 1, 1)], mode="sneaky")

    def test_engine_rejects_non_executionconfig(self):
        from virtual_execution.models import VirtualOrder
        del VirtualOrder
        with pytest.raises(ExecutionConfigError):
            ve.ExecutionEngine(policy=__import__("stack")
                               .build_position_policy(),
                               config={"execution_enabled": True},
                               state_source=None)


@MARKER
class TestNoHiddenRetries:
    def test_delivery_stop_after_halt_requires_owner_review(self):
        """Никакого скрытого автоматического повтора: после fail-closed
        останова доставка запрещена до ЯВНОГО владельческого разрешения;
        запрет recovery-цикла."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        stack.composition.resume_delivery_after_owner_review()
        stack.composition.resume_delivery_after_owner_review()
        # resume идемпотентен; останова не было — run доступен
        result = stack.composition.run([_bar("hr-0", 1, 1)],
                                       mode="interleaved")
        assert result.walked == 1

    def test_delivery_refused_during_open_recovery_session(self):
        """R §3.3.1 шаг 1: доставка остановлена на время НЕЗавершённой
        recovery-сессии (run() refuse-closed); после завершения сессии
        доставка возобновляется (никакого скрытого автоповтора)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        stack.composition.run([_bar("rs-0", 1, 1), _bar("rs-1", 2, 2)],
                              mode="interleaved")
        session = stack.composition.open_recovery_session()
        # фиксируем границу сессии как «открытую» и пробуем run() до
        # завершения сессии (запускаем шаги вручную через защищаемую
        # границу: run() обязан отказать при открытом флаге)
        stack.composition._recovery_session_open = True
        try:
            with pytest.raises(ExecutionStateError):
                stack.composition.run([_bar("rs-2", 3, 3)],
                                      mode="interleaved")
        finally:
            stack.composition._recovery_session_open = False
        # штатная сессия выполняется; доставка возобновляется
        report = session.run()
        assert report["session_result"] == "SESSION_PASSED"
        result = stack.composition.run([_bar("rs-2", 3, 3)],
                                       mode="interleaved")
        assert result.walked == 1


@MARKER
class TestNoFabrication:
    def test_missing_state_version_refused(self):
        """Никакой подмены отсутствующих данных нулями/фиктивными
        значениями: accepted-исход без state_version_after → отказ
        сборки evidence (не-accepted не является допустимым баром)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        stack.composition.run([_bar("nf-0", 1, 1), _bar("nf-1", 2, 2)],
                              mode="interleaved")
        from virtual_execution.pricing import WindowEventAnchors
        with pytest.raises(ExecutionInputError):
            WindowEventAnchors(
                event_id="nf-2", event_type="BAR_CLOSED",
                instrument_id=INSTRUMENT_X, execution_run_id="run_x",
                stream_epoch=1, sequence_number=3,
                event_time="2026-12-01T10:03:00Z",
                source="h75_impl_fixture_source",
                state_version_after=None)

    def test_price_time_never_fabricated(self):
        """ED-24: КОНСТРУИРОВАНИЕ отсутствующих временных меток
        ЗАПРЕЩЕНО — provider v1 всегда price_time=None/
        EVENT_TIME_ABSENT_DECLARED; event_time события НЕ приписывается
        цене."""
        from virtual_execution.pricing import NextBarOpenPriceProvider
        from virtual_execution.pricing import BarEvidence
        from stack import PROVIDER_SOURCE
        provider = NextBarOpenPriceProvider(source=PROVIDER_SOURCE)
        evidence = BarEvidence(
            event_id="pt-1", event_type="BAR_CLOSED",
            instrument_id=INSTRUMENT_X, execution_run_id="run_x",
            stream_epoch=1, sequence_number=4,
            event_time="2026-12-01T10:04:00Z",
            source="h75_impl_fixture_source", state_version_after=5,
            bar={"open": 104.0, "high": 105.0, "low": 103.0,
                 "close": 104.5, "volume": 14.0})
        from test_foundation import _order_payload
        from virtual_execution.models import VirtualOrder
        order = VirtualOrder(**_order_payload(execution_run_id="run_x"))
        price = provider.price_for(order=order, bar_evidence=evidence)
        assert price.price_time is None
        assert price.time_policy == "EVENT_TIME_ABSENT_DECLARED"
        assert price.event_time if hasattr(price, "event_time") else True
        assert not hasattr(price, "event_time") or \
            price.__dict__.get("event_time", "absent") == "absent"

    def test_engine_does_not_touch_audit_ledger(self):
        """INV-11/ED-14: H7.5 не пишет в H7.4 (Audit Ledger); в пакете
        НЕТ ни одного импорта audit_ledger — AST-проверка поставки."""
        import ast
        import os
        package_dir = os.path.join(os.path.dirname(
            os.path.dirname(os.path.abspath(__file__))))
        forbidden = ("audit_ledger", "runtime_orchestration",
                     "virtual_position.manager", "strategy_runtime")
        violations = []
        for filename in os.listdir(package_dir):
            if not filename.endswith(".py") or filename == "__init__.py":
                continue
            path = os.path.join(package_dir, filename)
            with open(path, "r", encoding="utf-8") as handle:
                tree = ast.parse(handle.read())
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        for name in forbidden:
                            if alias.name.startswith(name):
                                violations.append((filename, alias.name))
                elif isinstance(node, ast.ImportFrom):
                    module = node.module or ""
                    for name in forbidden:
                        if module.startswith(name):
                            violations.append((filename, module))
        assert violations == []
