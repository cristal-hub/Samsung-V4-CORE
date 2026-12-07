# virtual_execution/tests/test_gate9_post.py
# SAMSUNG V4 — STAGE H7.5 — GATE-9 POST: ФИНАЛЬНОЕ ИНТЕГРАЦИОННОЕ
# ЗАКРЫТИЕ (TOBL-PI-1…4 + сквозной EXIT + RESET/Recovery + детерминизм).
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# ЗАМЕТКА О ФИКСТУР-СТРАТЕГИИ EXIT (ТЗ GATE-9 §3: «допускается
# специальная детерминированная fixture-стратегия исключительно в
# тестах»): ветка EXIT upstream структурно недостижима на замороженных
# контрактах предыдущих этапов — (а) H6 Q-7: EXIT_REJECTED имеет
# приоритет над ENTRY_CANDIDATE, определение с exit_logic не выдаёт
# ENTRY_SIGNAL; (б) H6 P-17: definition_hash экземпляра лочится за
# инстанс — смена определения на живом жизненном цикле запрещена;
# (в) H3: exit-блоки начального каталога SPECIFIED ONLY (исполнение
# в Runtime запрещено — [ФАКТ UnsupportedBlock]; честно зафиксировано
# в GATE-2 PRE TOBL_COMPLIANCE_MATRIX §4 п.1). Поэтому fixture-стратегия
# = РЕАЛЬНЫЙ подкласс DecisionEngine (P-17 identity сохранён: тот же
# definition/profile/config), который делегирует decide() настоящему
# H6 и на детерминированных барах падения возвращает EXIT_CANDIDATE-
# результат через НАСТОЯЩИЙ build_decision_result H6 (зеркало F-10).
# ВСЁ ниже по потоку — РЕАЛЬНОЕ: H7.0 reader, H7.1 interpreter,
# H7.2.5 Risk Gate, H7.5 composition/engine, H7.3.1 VPM, оба журнала.
# Production-код не изменён; Risk Gate/VPM не обходятся.
#
# Ссылки: ARCH §12.4 (сц.1-4, 9); EVENT_ORDERING §3.1.1/§5.7;
# RECOVERY_AND_RESET_PROTOCOL (R §5/§6; ED-29/30/31; EXG-1…6);
# OWNER_DECISION_MATRIX PD-2/PD-5/PD-18/ED-2/ED-4/ED-5/ED-9/ED-18.

from __future__ import annotations

import copy
from types import MappingProxyType

import pytest

import virtual_execution as ve
import virtual_position as vp
from virtual_execution.composition import (ExecutionCompositionRoot,
                                           RecoverySession,
                                           VpmPositionStateSource,
                                           gather_joint_fill_evidence)
from virtual_execution.errors import ExecutionStateError
from virtual_execution.journal import ExecutionJournal
from virtual_execution.pricing import BarEvidence, \
    PriceEvidenceUnavailable

import decision_engine as de
from decision_engine.decision_engine import DecisionEngine
from decision_engine.decision_model import (build_decision_result,
                                            DecisionReason,
                                            EntryDecisionPart,
                                            ExitDecisionPart, FiredRule)

import decision_stream as ds
import risk_gate as rg
import signal_interpretation as si

from test_correction_c import (_bar_payload, _composition,
                               CapturingRiskContextFactory,
                               _journal_records)
from test_correction_d import DProxy
from test_recovery import (PJ_SOURCE_RESET, PJ_SOURCE_SIGNAL,
                           _evidence_for, _engine_journal_snapshot,
                           _make_vpm_with_injected_reset_observation,
                           _make_vpm_with_injected_transition,
                           _reinject_engine, _slot_identity)

from runtime_orchestration.event_loop import deterministic_stream_merge
from stack import INSTRUMENT_X, H75Stack, make_bar_event, make_reset_event, \
    make_tick_event, risk_context_factory

MARKER = pytest.mark.h75_impl

IDENTITY_FIELDS = ("record_index", "kind", "source", "runtime_instance_id",
                   "event_time", "payload", "record_sha256")

# threshold fixture-exit-правила: 103.0 * (1 - 0.02); цена входа корпуса
# детерминирована (fill по NEXT_BAR_OPEN = open бара seq3 = 103.0)
EXIT_THRESHOLD = 100.94


class Gate9ExitFixtureEngine(DecisionEngine):
    """Fixture-стратегия GATE-9 (тест-онли; см. шапку модуля): реальный
    H6-движок entry-определения; на барах падения (close < threshold)
    возвращает EXIT_CANDIDATE через НАСТОЯЩИЙ build_decision_result
    (entry_part реального результата сохраняется — F-10-консистентно;
    exit_part FIRED: r_stop/exit_stop/stop_level_decl/priority 10)."""

    def __init__(self, *args, exit_threshold: float, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._exit_threshold = float(exit_threshold)
        self.exit_conversions = 0

    def decide(self, decision_input):
        result = super().decide(decision_input)
        if decision_input.kind != "event" or result is None:
            return result
        if result.decision == "DECISION_ERROR":
            return result
        bar = (decision_input.event.payload or {}).get("bar") or {}
        close = float(bar.get("close", self._exit_threshold))
        if close >= self._exit_threshold:
            return result
        self.exit_conversions += 1
        fired = FiredRule(rule_id="r_stop", instance_id="exit_stop",
                          output_name="stop_level_decl", priority=10,
                          position=1)
        reason = DecisionReason(code="EXIT_RULE_FIRED", node_id="r_stop")
        return build_decision_result(
            decision="EXIT_CANDIDATE",
            reasons=(reason,),
            entry_part=EntryDecisionPart(
                status=result.entry_part.status,
                reasons=tuple(result.entry_part.reasons)),
            exit_part=ExitDecisionPart(
                status="FIRED", reasons=(reason,),
                fired_rules=(fired,), primary_rule=fired),
            score=result.score, threshold=result.threshold,
            conditions_trace=tuple(result.conditions_trace),
            runtime_instance_id=result.runtime_instance_id,
            execution_run_id=result.execution_run_id,
            instrument_id=result.instrument_id,
            event_id=result.event_id, event_type=result.event_type,
            sequence_number=result.sequence_number,
            stream_epoch=result.stream_epoch,
            state_version_after=result.state_version_after,
            decision_config_sha256=self.decision_config_sha256)


def _bar(event_id, seq, minute, *, run_id="run_x", close=None):
    value = 100.0 + seq
    c = close if close is not None else value + 0.5
    return make_bar_event(event_id, INSTRUMENT_X, run_id, seq,
                          f"2026-12-01T10:{minute:02d}:00Z", 1,
                          {"open": value, "high": max(value + 1.0, c),
                           "low": min(value - 1.0, c), "close": c,
                           "volume": 10.0 + seq})


def _exit_corpus():
    """Детерминированный сквозной корпус ENTRY→EXIT (6 баров):
    g1 (NO_SIGNAL), g2 (ENTRY-ордер), g3 (fill@103.0 → OPEN;
    ENTRY@OPEN → отказ), g4 (падение: EXIT-сигнал → SELL-ордер
    remaining_qty), g5 (fill EXIT → CLOSED → FLAT; EXIT@FLAT → отказ),
    g6 (повторный EXIT@FLAT → отказ; дубликатов нет)."""
    return [_bar("g9-1", 1, 1), _bar("g9-2", 2, 2), _bar("g9-3", 3, 3),
            _bar("g9-4", 4, 4, close=95.0), _bar("g9-5", 5, 5, close=95.0),
            _bar("g9-6", 6, 6, close=95.0)]


def _entry_corpus():
    """ENTRY-корпус (ARCH §12.4 сц.1-2): e1 NO_SIGNAL, e2 ENTRY-ордер,
    e3 fill@103.0 → OPEN, e4 ENTRY@OPEN → отказ, e5 реф."""
    return [_bar("g9e-1", 1, 1), _bar("g9e-2", 2, 2), _bar("g9e-3", 3, 3),
            _bar("g9e-4", 4, 4), _bar("g9e-5", 5, 5)]


def _stack_with_exit_fixture(mode_check=False, **kwargs):
    """Стек с fixture-стратегией EXIT (см. Gate9ExitFixtureEngine).
    Подмена decision engine композиции — тестовая фиксация ДО первого
    решения (state/journal фикс-движка свежие; definition/profile/
    config РОВНО те же объекты → P-17 identity сохранён)."""
    stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                     execution_enabled=True, **kwargs)
    fixture = Gate9ExitFixtureEngine(
        stack.decision_engine.config, stack.definition, stack.profile,
        stack.specification_registry, exit_threshold=EXIT_THRESHOLD)
    stack.composition._decision_engine = fixture
    stack.g9_fixture_engine = fixture
    return stack


def _ej_records(stack):
    return [{key: record[key] for key in IDENTITY_FIELDS}
            for record in stack.engine.journal.all_records()]


def _pj_records(stack):
    return [{key: record[key] for key in IDENTITY_FIELDS}
            for record in stack.vpm.journal.all_records()]


def _ej_kinds(stack):
    return [record["kind"] for record in stack.engine.journal.all_records()]


def _pj_transitions(stack):
    return [record for record in stack.vpm.journal.all_records()
            if record["kind"] == "transition"]


def _orders_payloads(stack):
    return [(record["payload"].get("order") or {})
            for record in stack.engine.journal.all_records()
            if record["kind"] == "order_created"]


def _not_created_reasons(stack):
    return [(record["payload"] or {}).get("reason")
            for record in stack.engine.journal.all_records()
            if record["kind"] == "order_not_created"]


def _fill_chain_defect(ej_records, pj_transitions, *,
                       expected_fills=None):
    """PI-4 верификатор identity-цепочки на СЫРЫХ записях журналов
    (тест-онли; НИКАКИХ always-pass веток: возвращает None для
    согласованной цепочки или строку «маркер: деталь» для дефекта).
    Используется (а) позитивно — на реальных журналах интеграционного
    прогона, (б) мутационно — на копиях записей с инъекцией дефекта
    (негативные тесты доказывают, что проверки РЕАЛЬНО падают).
    Порядковые проверки — ТОЛЬКО внутри одного журнала (record_index —
    общий упорядочивающий witness EJ); порядок МЕЖДУ журналами не
    утверждается (независимые пространства индексов — NOT COVERED)."""
    created = [(record["record_index"], record["payload"])
               for record in ej_records
               if record["kind"] == "fill_created"]
    applied = [record for record in ej_records
               if record["kind"] == "fill_applied"]
    orders = [(record["payload"].get("order") or {})
              for record in ej_records
              if record["kind"] == "order_created"]
    if expected_fills is not None and len(created) != expected_fills:
        return "FILL_COUNT: %d != %d" % (len(created), expected_fills)
    created_shas = [payload["fill"]["fill_sha256"]
                    for _, payload in created]
    if len(created_shas) != len(set(created_shas)):
        return "DUPLICATE_FILL_CREATED: %r" % sorted(created_shas)
    created_by_sha = {payload["fill"]["fill_sha256"]: (idx, payload)
                      for idx, payload in created}
    pj_shas = [t["payload"]["transition_sha256"] for t in pj_transitions]
    pj_sha_set = set(pj_shas)
    applied_by_sha = {}
    for record in applied:
        sha = record["payload"]["fill_sha256"]
        applied_by_sha.setdefault(sha, []).append(record)
        if sha not in created_by_sha:
            return ("FOREIGN_FILL_APPLIED: fill_sha256=%r отсутствует "
                    "среди fill_created" % sha[:12])
    for sha, (created_idx, payload) in created_by_sha.items():
        confirmations = applied_by_sha.get(sha, [])
        if len(confirmations) != 1:
            return ("FILL_CONFIRMATION_COUNT: fill_sha256=%r имеет %d "
                    "подтверждений fill_applied (ожидается ровно 1)"
                    % (sha[:12], len(confirmations)))
        applied_record = confirmations[0]
        if applied_record["record_index"] < created_idx:
            return ("APPLY_BEFORE_CREATE: fill_sha256=%r — fill_applied "
                    "(index %d) раньше fill_created (index %d) в EJ"
                    % (sha[:12], applied_record["record_index"],
                       created_idx))
        fill = payload["fill"]
        binding = applied_record["payload"]["transition_binding"]
        order_sha = fill["order_sha256"]
        decision_sha = fill["decision_sha256"]
        order = next((o for o in orders
                      if o.get("order_sha256") == order_sha), None)
        if order is None:
            return ("ORPHAN_FILL_ORDER: fill_sha256=%r ссылается на "
                    "order_sha256=%r без order_created"
                    % (sha[:12], order_sha[:12]))
        if order.get("decision_sha256") != decision_sha:
            return ("ORDER_DECISION_BROKEN: order_sha256=%r несёт "
                    "decision_sha256=%r, fill — %r"
                    % (order_sha[:12], order.get("decision_sha256", "")[:12],
                       decision_sha[:12]))
        if payload["execution_price"]["execution_price_sha256"] != \
                binding["execution_price_sha256"]:
            return "PRICE_CHAIN_BROKEN: fill_sha256=%r" % sha[:12]
        matching = [t for t in pj_transitions
                    if t["payload"]["transition_sha256"] ==
                    binding["transition_sha256"]]
        if len(matching) != 1:
            if not matching:
                if binding["transition_sha256"] not in pj_sha_set:
                    bound_shas = {record["payload"][
                        "transition_binding"]["transition_sha256"]
                        for record in applied}
                    unbound = pj_sha_set - bound_shas
                    if unbound:
                        # PJ ХРАНИТ переход (под другим SHA), который не
                        # привязан ни к одному fill_applied — SHA записи
                        # подменён
                        return ("TRANSITION_SHA_TAMPERED: binding "
                                "fill_sha256=%r ждёт transition_sha256="
                                "%r; PJ содержит неотссыланный переход "
                                "%r" % (sha[:12],
                                        binding["transition_sha256"][:12],
                                        sorted(unbound)[0][:12]))
                    return ("MISSING_PJ_TRANSITION: transition_sha256=%r "
                            "привязан, но запись перехода в PJ "
                            "отсутствует" % binding["transition_sha256"][
                                :12])
            return ("TRANSITION_DUPLICATE: transition_sha256=%r имеет %d "
                    "записей в PJ" % (binding["transition_sha256"][:12],
                                      len(matching)))
        transition = matching[0]["payload"]
        if transition["decision_sha256"] != decision_sha:
            return ("TRANSITION_DECISION_BROKEN: transition_sha256=%r "
                    "decision=%r, fill decision=%r"
                    % (transition["transition_sha256"][:12],
                       transition["decision_sha256"][:12],
                       decision_sha[:12]))
        if transition["execution_price_sha256"] != \
                binding["execution_price_sha256"]:
            return ("TRANSITION_PRICE_BROKEN: transition_sha256=%r"
                    % transition["transition_sha256"][:12])
    bound_transitions = {record["payload"]["transition_binding"][
        "transition_sha256"] for record in applied}
    pj_shas = [t["payload"]["transition_sha256"] for t in pj_transitions]
    if len(pj_shas) != len(set(pj_shas)):
        return "DUPLICATE_TRANSITION: %r" % sorted(pj_shas)
    if set(pj_shas) - bound_transitions:
        return ("ORPHAN_TRANSITION: %r не привязан ни к одному "
                "fill_applied" % (sorted(set(pj_shas) -
                                         bound_transitions)[0][:12],))
    if applied and not pj_transitions:
        return "MISSING_PJ_TRANSITION: fill_applied есть, переходов нет"
    # ENTRY/EXIT отдельно (side BUY → ENTRY, SELL → EXIT)
    if expected_fills == 2 and len(created) == 2:
        for marker, side in (("ENTRY", "BUY"), ("EXIT", "SELL")):
            sub_created = [sha for sha, (_, payload) in
                           created_by_sha.items()
                           if next(o for o in orders
                                   if o.get("order_sha256") ==
                                   payload["fill"]["order_sha256"]
                                   ).get("side") == side]
            if len(sub_created) != 1:
                return ("%s_CHAIN: ожидается ровно один fill стороны %s, "
                        "получено %d" % (marker, side, len(sub_created)))
    return None


def _apply_advance_order_defect(wm_trace):
    """PI-2 верификатор каузального порядка apply→advance (тест-онли;
    None — порядок соблюдён; строка-дефект — нарушен). wm_trace — ЕДИНОЕ
    упорядочивающее пространство композиции (§3.1.1); никаких
    кросс-журнальных последовательностей EJ/PJ и никаких утверждений
    между НЕЗАВИСИМЫМИ событиями. ФАКТИЧЕСКИЙ КОНТРАКТ (установлен по
    реальным прогонам GATE-9: 8 записей на 6 событий g9-1…g9-6): на
    каждое событие окна приходится НЕ БОЛЕЕ ОДНОГО apply и НЕ БОЛЕЕ
    ОДНОГО advance (exactly-once исполнения, EXG-3); при наличии обеих
    записей — строгий порядок: apply РАНЬШЕ advance ТОГО ЖЕ события.
    Проверка ПО КОНКРЕТНЫМ связанным парам (event_id): ЛЮБОЙ apply,
    выполненный после соответствующего advance, обнаруживается — в том
    числе частичные нарушения, которые пропускала прежняя проверка
    min(applies) > max(advances) (она ловила только полный разворот
    всех пар события). Дубликаты записей на событии — нарушение
    контракта (отдельный маркер)."""
    applies = {}
    advances = {}
    for position, entry in enumerate(wm_trace):
        if entry["op"] == "apply":
            applies.setdefault(entry["event_id"], []).append(position)
        elif entry["op"] == "advance":
            advances.setdefault(entry["event_id"], []).append(position)
        else:
            return ("UNKNOWN_OP: запись %d wm_trace несёт op=%r вне "
                    "контракта трассы (apply/advance)"
                    % (position, entry["op"]))
    for event_id, positions in applies.items():
        if len(positions) != 1:
            return ("APPLY_CONTRACT: event_id=%r — %d записей apply "
                    "(контракт exactly-once: не более одной)"
                    % (event_id, len(positions)))
    for event_id, positions in advances.items():
        if len(positions) != 1:
            return ("ADVANCE_CONTRACT: event_id=%r — %d записей advance "
                    "(контракт: не более одной на событие)"
                    % (event_id, len(positions)))
    for event_id, apply_positions in applies.items():
        advance_positions = advances.get(event_id)
        if not advance_positions:
            # apply без advance того же события: порядок не утверждается
            # (событие могло не наступить в пределах прогона) — вне
            # объема данной проверки
            continue
        if apply_positions[0] > advance_positions[0]:
            return ("APPLY_AFTER_ADVANCE: event_id=%r — apply (позиция "
                    "%d) ПОЗЖЕ соответствующего advance (позиция %d) в "
                    "wm_trace" % (event_id, apply_positions[0],
                                  advance_positions[0]))
    return None


def _plain_copy(value):
    """Глубокая копия записей журналов для мутационных негативов
    (тест-онли): записи содержат mappingproxy (deep-freeze DC-моделей),
    которые copy.deepcopy не копирует; верификаторы читают только
    публичные поля — плоские копии эквивалентны для проверки."""
    if isinstance(value, MappingProxyType) or isinstance(value, dict):
        return {key: _plain_copy(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_plain_copy(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_plain_copy(item) for item in value)
    return value


# ==================================================================
# §3 — СКВОЗНОЙ EXIT (полный путь; PD-5; негативы; идемпотентность)
# ==================================================================


@MARKER
class TestGate9ExitEndToEnd:
    @pytest.mark.parametrize("mode", ["batch_post_pass", "interleaved"])
    def test_exit_full_lifecycle(self, mode):
        """ТЗ §3 шаги 1-14 в ОБЕИХ модах: ENTRY (стратегия → gate →
        ордер) → fill → VPM apply → OPEN → EXIT (стратегия → gate →
        ордер remaining_qty) → fill → VPM apply → FLAT; журналы
        согласованы; PD-2/PD-18-зеркала; halt нет."""
        stack = _stack_with_exit_fixture()
        rid = stack.primary_rid()
        result = stack.composition.run(_exit_corpus(), mode=mode)
        assert not result.halted
        assert result.orders_created == 2          # ENTRY + EXIT
        assert result.fills_created == 2
        assert result.fills_applied == 2
        assert len(_pj_transitions(stack)) == 2    # OPENED + CLOSED
        # шаг 7: позиция была OPEN после ENTRY-fill (переход OPENED)
        kinds = _ej_kinds(stack)
        assert kinds == ["order_created", "fill_created", "fill_applied",
                         "order_not_created",           # ENTRY@OPEN (PD-2)
                         "order_created", "fill_created", "fill_applied",
                         "order_not_created",           # EXIT@FLAT (PD-18)
                         "order_not_created"]           # повторный EXIT
        assert _not_created_reasons(stack) == [
            "POSITION_OPEN_ENTRY_IGNORED", "NO_OPEN_POSITION_EXIT",
            "NO_OPEN_POSITION_EXIT"]
        # шаг 13: позиция FLAT; шаг 10: EXIT закрыл ВЕСЬ объём
        view = stack.vpm.position_view(rid)
        assert view.status == "FLAT"
        assert view.remaining_qty is None          # FLAT-инвариант
        # watermark: applied = S-якорь EXIT-fill (g9-5 → версия 5);
        # confirmed продвинут до конца корпуса
        assert stack.vpm.applied_watermark(rid) == (1, 5)
        assert stack.vpm.confirmed_watermark(rid) == (1, 7)
        # ORDERS: EXIT quantity = ВЕСЬ remaining_qty (PD-5; ED-9)
        entry_order, exit_order = _orders_payloads(stack)
        assert entry_order["side"] == "BUY"
        assert entry_order["quantity"] == 10.0
        assert exit_order["side"] == "SELL"        # ED-2: EXIT LONG → SELL
        assert exit_order["quantity"] == 10.0      # весь remaining_qty
        assert exit_order["quantity_basis"] == "EXIT_REMAINING_POSITION"

    def test_exit_identity_anchors(self):
        """ENTRY и EXIT несут корректные identity-якоря (DC-5/DC-6/
        DC-8): decision_sha256/signal_sha256/verdict_sha256 ордера ==
        якорям сигнала и вердикта; window/eligible bindings."""
        stack = _stack_with_exit_fixture()
        rid = stack.primary_rid()
        stack.composition.run(_exit_corpus(), mode="interleaved")
        signals = stack.composition.detailed_report()["signals"]
        exit_signals = [entry for entry in signals
                        if entry["signal"]["signal_kind"] == "EXIT_SIGNAL"]
        assert len(exit_signals) == 3              # g9-4 (исполнен) + 2 отказа
        executed = exit_signals[0]["signal"]
        verdicts = {entry["event_id"]: entry["verdict"]
                    for entry in stack.composition.detailed_report()["verdicts"]}
        assert verdicts["g9-4"]["allowed"] is True
        entry_order, exit_order = _orders_payloads(stack)
        # EXIT-ордер привязан к РЕАЛЬНОЙ цепочке решения
        assert exit_order["decision_sha256"] == executed["decision_sha256"]
        assert exit_order["signal_sha256"] == executed["signal_sha256"]
        assert exit_order["verdict_sha256"] == \
            verdicts["g9-4"]["verdict_sha256"]
        assert exit_order["stream_epoch"] == 1
        assert exit_order["state_version_after"] == 5   # S-якорь g9-4
        assert exit_order["event_id"] == "g9-4"
        assert exit_order["created_event_binding"] == {
            "event_id": "g9-4", "stream_epoch": 1, "state_version_after": 5}
        assert exit_order["eligible_bar_binding"] == {
            "event_kind": "BAR_CLOSED", "stream_epoch": 1,
            "after_sequence_number": 4}
        # ENTRY-ордер: свои якоря (g9-2, версия 3)
        assert entry_order["decision_sha256"] != \
            exit_order["decision_sha256"]
        assert entry_order["event_id"] == "g9-2"
        assert entry_order["state_version_after"] == 3
        assert entry_order["quantity_basis"] == "POLICY_FIXED_VALUE" 

    def test_no_reapplication_and_exactly_once(self):
        """Повторная обработка не создаёт дубликаты; fill не применяется
        повторно; EXG-3 exactly-once: каждый fill_applied имеет РОВНО
        один PJ-переход; подтверждение уже применённого филла —
        fail-closed."""
        stack = _stack_with_exit_fixture()
        rid = stack.primary_rid()
        stack.composition.run(_exit_corpus(), mode="interleaved")
        applied = stack.engine.journal.records_of_kind("fill_applied")
        transitions = _pj_transitions(stack)
        assert len(applied) == 2 and len(transitions) == 2
        bound = {record["payload"]["transition_binding"]["transition_sha256"]
                 for record in applied}
        pj_shas = {record["payload"]["transition_sha256"]
                   for record in transitions}
        assert bound == pj_shas and len(bound) == 2   # без дубликатов
        fills = stack.engine.journal.records_of_kind("fill_created")
        for fill_record in fills:
            fill_sha = fill_record["payload"]["fill"]["fill_sha256"]
            confirmed = [record for record in applied
                         if record["payload"]["fill_sha256"] == fill_sha]
            assert len(confirmed) == 1               # exactly-once
        # повторное подтверждение УЖЕ применённого филла — fail-closed
        first_fill = fills[0]["payload"]["fill"]["fill_sha256"]
        transition = vp.PositionTransition(**transitions[0]["payload"])
        with pytest.raises(ExecutionStateError):
            stack.engine.confirm_fill_applied(first_fill, transition)
        assert len(stack.engine.journal.records_of_kind("fill_applied")) == 2

    def test_watermark_ordering_event_ordering(self):
        """EVENT_ORDERING: fill-before-advance (INV-4); watermark-трасса
        §3.1.1 полная и каузальная; никакой обход Risk Gate (вердикты
        записаны) и публичного API VPM (переходы — только через apply)."""
        stack = _stack_with_exit_fixture()
        rid = stack.primary_rid()
        stack.composition.run(_exit_corpus(), mode="interleaved")
        trace = stack.composition.detailed_report()["wm_trace"]
        ops = [(entry["op"], entry["event_id"]) for entry in trace]
        # ENTRY-fill: apply(g9-3) ДО advance(g9-3); EXIT-fill: apply(g9-5)
        # ДО advance(g9-5) — fill-before-advance в обеих фазах
        assert ops.index(("apply", "g9-3")) < ops.index(("advance", "g9-3"))
        assert ops.index(("apply", "g9-5")) < ops.index(("advance", "g9-5"))
        apply_entry = [entry for entry in trace
                       if entry["op"] == "apply" and
                       entry["event_id"] == "g9-3"][0]
        apply_exit = [entry for entry in trace
                      if entry["op"] == "apply" and
                      entry["event_id"] == "g9-5"][0]
        # fill-before-advance: apply НЕ двигает confirmed (якорь сигнала
        # уже подтверждён); advance — единственное подтверждение
        assert apply_entry["confirmed_before"] == [1, 3]
        assert apply_entry["confirmed_after"] == [1, 3]
        assert apply_exit["confirmed_before"] == [1, 5]
        assert apply_exit["confirmed_after"] == [1, 5]
        # Risk Gate НЕ обходится: вердикт записан для каждого
        # позиционного сигнала (в т.ч. отказных)
        verdicts = stack.composition.detailed_report()["verdicts"]
        assert [entry["event_id"] for entry in verdicts] == \
            ["g9-2", "g9-3", "g9-4", "g9-5", "g9-6"]
        # переходы PJ — ТОЛЬКО из vpm.apply (публичный путь glue)
        for record in _pj_transitions(stack):
            assert record["source"] == PJ_SOURCE_SIGNAL


# ==================================================================
# §4 — TOBL-PI-1: ЭКВИВАЛЕНТНОСТЬ РЕЖИМОВ ДРАЙВЕРА (полная сверка)
# ==================================================================


@MARKER
class TestGate9PI1ModeEquivalence:
    def _run_mode(self, corpus, mode, exit_fixture):
        if exit_fixture:
            stack = _stack_with_exit_fixture()
        else:
            stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                             execution_enabled=True)
        rid = stack.primary_rid()
        result = stack.composition.run(corpus, mode=mode)
        assert not result.halted
        return stack, rid, result

    @pytest.mark.parametrize("exit_fixture", [False, True],
                             ids=["entry_corpus", "entry_exit_corpus"])
    def test_full_equivalence_across_modes(self, exit_fixture):
        """TOBL-PI-1 (закрытие): для идентичного корпуса оба режима дают
        согласованные Execution Journal, fill records, Position Journal,
        переходы VPM, identity bindings, watermark trace, итоговые
        позиции и итоговые статусы ордеров. Исключение — ТОЛЬКО
        processing_timestamp (V-9=B: вне identity; задокументировано)."""
        corpus = _exit_corpus() if exit_fixture else _entry_corpus()
        snapshot = {}
        for mode in ("batch_post_pass", "interleaved"):
            stack, rid, result = self._run_mode(corpus, mode, exit_fixture)
            snapshot[mode] = {
                "ej": _ej_records(stack),
                "pj": _pj_records(stack),
                "wm_trace": stack.composition.detailed_report()["wm_trace"],
                "signals": stack.composition.detailed_report()["signals"],
                "verdicts": stack.composition.detailed_report()["verdicts"],
                "view": (stack.vpm.position_view(rid).status,
                         stack.vpm.position_view(rid).remaining_qty,
                         stack.vpm.position_view(rid).direction,
                         stack.vpm.position_view(rid).avg_entry_price),
                "applied_wm": stack.vpm.applied_watermark(rid),
                "confirmed_wm": stack.vpm.confirmed_watermark(rid),
                "order_states": [((order.get("order") or {}).
                                  get("order_sha256"),
                                  (order.get("order") or {}).get("state"))
                                 for order in stack.engine
                                 .journal.records_of_kind("order_created")],
                "counters": {key: getattr(result, key) for key in
                             ("orders_created", "fills_created",
                              "fills_applied", "orders_cancelled",
                              "orders_not_created", "resets")},
            }
        assert snapshot["batch_post_pass"] == snapshot["interleaved"]
        if exit_fixture:
            assert snapshot["interleaved"]["counters"]["orders_created"] == 2
            assert snapshot["interleaved"]["view"][0] == "FLAT"
        else:
            assert snapshot["interleaved"]["counters"]["orders_created"] == 1
            assert snapshot["interleaved"]["view"][0] == "OPEN"


# ==================================================================
# §5 — TOBL-PI-2: ФАКТИЧЕСКИЙ ПОРЯДОК fill_created→fill_applied→
#      transition→advance (ОБА режима; реальные журналы)
# ==================================================================


@MARKER
class TestGate9PI2CausalOrder:
    def test_causal_order_both_modes_real_journals(self):
        """TOBL-PI-2 (закрытие): порядок fill_created → fill_applied →
        VPM transition → advance доказан из РЕАЛЬНЫХ EJ+PJ и
        watermark-трассы в ОБОИХ режимах; подтверждённый watermark до
        apply/после apply/после advance; якоря signal/price/fill/
        transition согласованы. ПОРЯДКИ УТВЕРЖДАЮТСЯ ТОЛЬКО там, где
        есть РЕАЛЬНЫЙ общий witness: (а) record_index внутри EJ — для
        каждого КОНКРЕТНОГО fill_sha256 его fill_created стоит раньше
        его собственного fill_applied; (б) позиции внутри wm_trace
        (единое пространство трассы композиции §3.1.1) — apply раньше
        advance того же события. Порядок МЕЖДУ записями РАЗНЫХ журналов
        (EJ против PJ: независимые record_index-пространства, общий
        монотонный witness отсутствует) — NOT COVERED и намеренно НЕ
        утверждается; каузальность glue-последовательности
        vpm.apply→confirm_fill_applied доказывается согласованием
        identity (transition_binding == PJ-переход), а не индексами."""
        traces = {}
        for mode in ("batch_post_pass", "interleaved"):
            stack = _stack_with_exit_fixture()
            rid = stack.primary_rid()
            result = stack.composition.run(_exit_corpus(), mode=mode)
            assert result.fills_applied == 2
            ej = stack.engine.journal.all_records()
            ej_kinds = [record["kind"] for record in ej]
            # ПОРЯДОК: fill_created РАНЬШЕ fill_applied (оба филла)
            assert ej_kinds.index("fill_created") < \
                ej_kinds.index("fill_applied")
            first_fill_idx = ej_kinds.index("fill_created")
            first_applied_idx = ej_kinds.index("fill_applied")
            second_fill_idx = ej_kinds.index("fill_created",
                                             first_applied_idx + 1)
            second_applied_idx = ej_kinds.index("fill_applied",
                                                first_applied_idx + 1)
            assert first_fill_idx < first_applied_idx
            assert second_fill_idx < second_applied_idx
            # (PI-2/CORRECTION A) СООТВЕТСТВИЕ КОНКРЕТНОГО fill_sha256
            # записи fill_created и его ПОСЛЕДУЮЩЕГО подтверждения:
            # для каждого филла — его собственная пара записей в EJ
            # (record_index — общий witness одного журнала) + binding
            # указывает на РЕАЛЬНЫЙ PJ-переход того же решения
            chain_defect = _fill_chain_defect(ej, _pj_transitions(stack),
                                              expected_fills=2)
            assert chain_defect is None, chain_defect
            created_by_sha = {record["payload"]["fill"]["fill_sha256"]:
                              record["record_index"]
                              for record in ej
                              if record["kind"] == "fill_created"}
            for applied_record in [record for record in ej
                                   if record["kind"] == "fill_applied"]:
                sha = applied_record["payload"]["fill_sha256"]
                assert sha in created_by_sha
                assert created_by_sha[sha] < applied_record["record_index"]
            # (PI-2/CORRECTION A) ПОРЯДОК apply→advance — ЕДИНОЕ
            # упорядочивающее пространство wm_trace (§3.1.1): для
            # соответствующих событий apply РАНЬШЕ advance
            trace = stack.composition.detailed_report()["wm_trace"]
            order_defect = _apply_advance_order_defect(trace)
            assert order_defect is None, order_defect
            ops = [(entry["op"], entry["event_id"]) for entry in trace]
            assert ops.index(("apply", "g9-3")) < \
                ops.index(("advance", "g9-3"))
            assert ops.index(("apply", "g9-5")) < \
                ops.index(("advance", "g9-5"))
            # подтверждённый watermark: до apply / после apply / после
            # advance (§3.1.1)
            apply_entry = [entry for entry in trace
                           if entry["op"] == "apply"][0]
            advance_entry = [entry for entry in trace
                             if entry["op"] == "advance" and
                             entry["event_id"] == "g9-3"][0]
            assert apply_entry["confirmed_before"] == [1, 3]
            assert apply_entry["confirmed_after"] == [1, 3]
            assert advance_entry["confirmed_before"] == [1, 3]
            assert advance_entry["confirmed_after"] == [1, 4]
            # соответствие signal anchor: applied_watermark перехода ==
            # версии события окна (fill-before-advance: apply в окне g9-3)
            binding = [record for record in ej
                       if record["kind"] == "fill_applied"][0]
            assert binding["payload"]["transition_binding"][
                "applied_watermark"] == [1, 3]
            # соответствие ExecutionPrice/Fill/Transition — PJ-переход
            transition = _pj_transitions(stack)[0]
            assert transition["payload"]["execution_price_sha256"] == \
                binding["payload"]["transition_binding"][
                    "execution_price_sha256"]
            assert transition["payload"]["decision_sha256"] == \
                binding["payload"]["transition_binding"]["decision_sha256"]
            traces[mode] = {"trace": trace, "ej_kinds": ej_kinds}
        assert traces["batch_post_pass"] == traces["interleaved"]

    def test_no_retroactive_execution_window_closed(self):
        """Отсутствие ретроактивного исполнения: ордер, окно которого не
        разрешено баром (не-BAR_CLOSED событие — WindowEventAnchors без
        bar), отменяется по ED-8; последующие бары НЕ исполняют
        отменённый ордер (никакого запаздывающего fill)."""
        stack = _stack_with_exit_fixture()
        rid = stack.primary_rid()
        tick = make_tick_event("g9t-3", INSTRUMENT_X, "run_x", 3,
                               "2026-12-01T10:03:00Z", price=103.0)
        result = stack.composition.run(
            [_bar("g9r-1", 1, 1), _bar("g9r-2", 2, 2), tick,
             _bar("g9r-4", 4, 4)],
            mode="interleaved")
        assert not result.halted
        assert result.orders_created == 2          # g9r-2 + тик-вход (FLAT)
        assert result.orders_cancelled == 1        # окно g9r-2 закрыто (ED-8)
        cancelled = stack.engine.journal.records_of_kind("order_cancelled")
        assert cancelled[0]["payload"]["cancellation_reason"] == \
            "EXECUTION_WINDOW_EXPIRED"
        # отменённый ордер НИКОГДА не исполнен ретроактивно: филлов нет,
        # переходов нет (окно g9r-2 закрылось; новый ордер ждёт СВОЙ бар)
        cancelled_sha = cancelled[0]["payload"]["order_sha256"]
        assert stack.engine.journal.records_of_kind("fill_created") == ()
        assert stack.engine.journal.records_of_kind("fill_applied") == ()
        assert _pj_transitions(stack) == []
        view = stack.vpm.position_view(rid)
        assert view.status == "FLAT"
        # window-логика: отменённый ордер не участвует в последующих
        # окнах (pending — только новый ордер r4)
        pending = stack.engine.pending_orders(rid)
        assert len(pending) == 1
        assert pending[0].order_sha256 != cancelled_sha

    def test_causal_violation_fail_closed(self):
        """Любое нарушение причинного порядка — fail-closed: отказ
        vpm.apply ПОСЛЕ успешного pre-flight (окно сбоя apply) →
        глобальный halt; никаких скрытых повторов."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        stack.composition.run([_bar("g9c-1", 1, 1), _bar("g9c-2", 2, 2)],
                              mode="interleaved")
        # окно сбоя: apply отвергнут ПОСЛЕ pre-flight — срыв каузальности
        # применения (филл остаётся FILLED без ack). _execute_apply
        # перехватывает отказ fail-closed: halt + stopped, БЕЗ рейза.
        def broken_apply(*args, **kwargs):
            raise RuntimeError("apply отвергнут (окно сбоя)")

        stack.vpm.apply = broken_apply
        result = stack.composition.run([_bar("g9c-3", 3, 3)],
                                       mode="interleaved")
        assert result.halted
        assert stack.composition.delivery_stopped
        report = stack.composition.detailed_report()
        assert "vpm.apply отвергнут" in report["halt_reason"]
        # никакой ретроактивной фиксации: fill_applied НЕ записан
        assert stack.engine.journal.records_of_kind("fill_applied") == ()


# ==================================================================
# §6 — TOBL-PI-3: RESET И RECOVERY (полное интеграционное доказательство)
# ==================================================================


@MARKER
class TestGate9PI3Reset:
    @pytest.mark.parametrize("mode", ["batch_post_pass", "interleaved"])
    def test_reset_protocol_full_both_modes(self, mode):
        """RESET (R §5) в ОБОИХ режимах: отмены незавершённых ордеров ДО
        VPM RESET (wm_trace on_reset после order_cancelled); старые
        pending НЕ исполняются; якоря согласованы EE↔VPM; verify —
        согласован; повтор того же RESET идемпотентен (DC-2)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        stack.composition.run([_bar("g9s-1", 1, 1), _bar("g9s-2", 2, 2)],
                              mode=mode)
        assert len(stack.engine.pending_orders(rid)) == 1
        result = stack.composition.run(
            [make_reset_event("g9s-reset", INSTRUMENT_X, "run_x", 3,
                              "2026-12-01T10:03:00Z")], mode=mode)
        assert result.resets == (rid,)
        # отмены ДО VPM RESET: order_cancelled (RESET) присутствует;
        # wm_trace: on_reset ПОСЛЕ отмен (step-порядок протокола R §5.1)
        cancelled = stack.engine.journal.records_of_kind("order_cancelled")
        assert cancelled[0]["payload"]["cancellation_reason"] == "RESET"
        trace = stack.composition.detailed_report()["wm_trace"]
        assert [entry["op"] for entry in trace] == ["on_reset"]
        # якоря согласованы: notice-якорь == VPM reset_version_anchor
        consistency_record = stack.engine.journal.records_of_kind(
            "reset_cancelled")
        assert consistency_record
        # шаг 5: verify_reset_consistency — согласован
        verification = stack.engine.verify_reset_consistency(rid)
        assert verification["consistent"] is True
        assert verification["reset_epoch_after"] == 2
        # старые pending НЕ исполняются после RESET
        assert stack.engine.pending_orders(rid) == ()
        assert stack.engine.journal.records_of_kind("fill_created") == ()
        assert _pj_transitions(stack) == []
        # реактивация на границе батча (R-5)
        assert len(result.reactivations) == 1
        # продолжение работы после RESET (новая эпоха)
        result2 = stack.composition.run(
            [_bar("g9s-4", 1, 4, run_id="run_x"),
             _bar("g9s-5", 2, 5, run_id="run_x")], mode=mode)
        del result2
        assert stack.vpm.epoch_floor(rid) == 2

    @pytest.mark.parametrize("mode", ["batch_post_pass", "interleaved"])
    def test_reset_idempotent_repeat(self, mode):
        """Повторная обработка ТОГО ЖЕ RESET идемпотентна: DC-2-ключ
        (rid, stream_epoch_after) — второй идентичный reset-событие НЕ
        создаёт второй RESET-проход (reader dedup / audit-only)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        stack.composition.run([_bar("g9i-1", 1, 1), _bar("g9i-2", 2, 2)],
                              mode=mode)
        reset_event = make_reset_event("g9i-reset", INSTRUMENT_X, "run_x",
                                       3, "2026-12-01T10:03:00Z")
        first = stack.composition.run([reset_event], mode=mode)
        assert first.resets == (rid,)
        resets_after_first = len(_journal_records(stack.engine,
                                                  "reset_cancelled"))
        second = stack.composition.run([reset_event], mode=mode)
        # повтор НЕ создаёт второй RESET-проход (reader issued_resets /
        # движок DC-2(б) no-op); состояние не изменяется
        assert second.resets == ()
        assert len(_journal_records(stack.engine, "reset_cancelled")) == \
            resets_after_first
        assert stack.vpm.epoch_floor(rid) == 2    # эпоха НЕ сдвинулась

    @pytest.mark.parametrize("mode", ["batch_post_pass", "interleaved"])
    def test_reset_quarantined_rid_untouched_others_continue(self, mode):
        """RESET для quarantined RID (INV-20, Correction D/E/F) НЕ
        изменяет состояние и НЕ снимает карантин; другие RID
        продолжают работу независимо; глобального halt нет."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x"),
                                 (INSTRUMENT_X, "run_y")],
                         execution_enabled=True)
        rids = {stack.layout[i][1]: stack.rids[i] for i in (0, 1)}
        rid_a, rid_b = rids["run_x"], rids["run_y"]
        proxy = DProxy(stack.vpm)
        proxy.rid_modes = {rid_a: "none"}
        composition = _composition(
            stack, proxy, CapturingRiskContextFactory(risk_context_factory))
        composition.run([
            _bar("g9q-1", 1, 1, run_id="run_x"),
            _bar("g9q-2", 2, 2, run_id="run_x"),
            _bar("g9q-3", 3, 3, run_id="run_x"),
        ], mode=mode)
        assert rid_a in stack.engine.blocked_runtime_instances()
        digest_before = stack.engine._journal.digest_for(rid_a)
        result = composition.run([
            make_reset_event("g9q-reset", INSTRUMENT_X, "run_x", 4,
                             "2026-12-01T10:04:00Z"),
            _bar("g9q-4", 1, 5, run_id="run_y"),
            _bar("g9q-5", 2, 6, run_id="run_y"),
        ], mode=mode)
        # RESET карантинного RID: audit-only skip; карантин сохранён
        report = composition.detailed_report()
        assert [skip["runtime_instance_id"]
                for skip in report.get("reset_skips", [])] == [rid_a]
        assert report["reset_skips"][0]["reason"] == \
            "EXECUTION_BLOCKED_QUARANTINE"
        assert result.resets == ()
        assert rid_a in stack.engine.blocked_runtime_instances()
        assert stack.engine._journal.digest_for(rid_a) == digest_before
        # другой RID продолжает: ордер run_y создан; halt нет
        assert result.orders_created == 1
        assert not result.halted
        assert not composition.delivery_stopped
        assert _orders_payloads(stack)[-1]["event_id"] == "g9q-5"


@MARKER
class TestGate9PI3Recovery:
    """Recovery через composition root (R §3.3.1; ED-29/30/31):
    реальная RecoverySession над реальными журналами и VPM; E2 — РОВНО
    ОДИН глобальный recover + K2a; E4 — ТОЛЬКО Outcome 3; mixed —
    E2 не разрешает E4; пост-сессионное продолжение composition.run."""

    def _composition_over(self, stack, engine, vpm):
        """Публичная сборка composition root над ВОССТАНОВИТЕЛЬНЫМИ
        компонентами (инъекция зависимостей ED-19 — РОВНО публичный
        конструктор)."""
        return ExecutionCompositionRoot(
            position_policy=stack.position_policy,
            execution_config=stack.execution_config,
            position_manager=vpm, event_loop=stack.loop,
            decision_input_adapter=stack.adapter,
            decision_engine=stack.decision_engine,
            stream_reader=ds.DecisionStreamReader(
                bindings={stack.primary_rid():
                          stack.instances[stack.primary_rid()]}),
            signal_interpreter=si.SignalInterpreter(),
            risk_gate=stack.gate,
            risk_context_factory=risk_context_factory,
            stream_merge=deterministic_stream_merge,
            instance_reactivator=lambda rid: {"runtime_instance_id": rid},
            instance_resolver=lambda rid:
                stack.instances[stack.primary_rid()],
            price_provider=stack.price_provider, engine=engine)

    def test_e2_exactly_one_recover_then_composition_continues(self):
        """E2 (переход только в PJ) через composition root: РОВНО ОДИН
        глобальный vpm.recover(); K2a-перепроверка публичного состояния;
        identity-якоря; корректное подтверждение; отсутствие повторного
        применения перехода; ПОСЛЕ сессии composition.run продолжает
        работу (незавершённый филл разрешён, новых дубликатов нет)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        stack.composition.run([_bar("g9x-1", 1, 1), _bar("g9x-2", 2, 2)],
                              mode="interleaved")
        outcome = stack.engine.fill_outstanding_orders(
            rid, _evidence_for(_bar("g9x-3", 3, 3), 4),
            stack.price_provider)[0]
        assert outcome.kind == "APPLY_OBLIGATION"
        transition = stack.vpm.apply(outcome.signal, outcome.verdict,
                                     outcome.execution_price, view=None)
        # state E2: переход ТОЛЬКО в PJ свежего VPM (публичная инъекция;
        # методика test_recovery — окно append-before-state)
        e2_vpm = _make_vpm_with_injected_transition(
            transition, rid, policy=stack.position_policy,
            slot_identity=_slot_identity(stack))
        engine = _reinject_engine(stack, _engine_journal_snapshot(
            stack.engine), vpm=e2_vpm)
        composition = self._composition_over(stack, engine, e2_vpm)
        # composition.run до сессии ЗАПРЕЩЁН? — нет: сессия — отдельная
        # граница; запускаем РОВНО одну recovery-сессию
        session = composition.open_recovery_session()
        report = session.run()
        assert report["steps"][0] == "1: delivery_stopped"
        assert report["vpm_recover_calls"] == 1        # РОВНО ОДИН
        assert report["session_result"] == "SESSION_PASSED"
        assert report["classifications"][report["incomplete_fills"][0]
                                         ["fill_sha256"]] == "E2"
        assert [entry["kind"] for entry in report["outcomes"]] == \
            ["fill_applied"]
        # K2a: публичное состояние после восстановления; identity-якоря
        assert e2_vpm.is_applied(rid, transition.decision_sha256) is True
        restored = e2_vpm.transition_for(rid, transition.decision_sha256)
        assert restored.transition_sha256 == transition.transition_sha256
        assert e2_vpm.recovery_status == "RECOVERED"
        completed = [record for record in e2_vpm.journal.all_records()
                     if record["kind"] == "position_recovery_completed"]
        assert len(completed) == 1
        assert engine.incomplete_fills() == ()
        # переход НЕ применён повторно: РОВНО ОДНА transition-запись
        assert len([record for record in e2_vpm.journal.all_records()
                    if record["kind"] == "transition"]) == 1
        # ПОСЛЕ сессии composition.run ПРОДОЛЖАЕТ (EXG_RID_PASSED):
        # новый ENTRY@OPEN игнорируется по PD-2 без дубликатов переходов
        result = composition.run([_bar("g9x-4", 3, 4), _bar("g9x-5", 4, 5)],
                                 mode="interleaved")
        assert not result.halted
        assert result.fills_applied == 0
        assert len([record for record in e2_vpm.journal.all_records()
                    if record["kind"] == "transition"]) == 1

    def test_e4_only_zero_recover_outcome3_composition(self):
        """E4 через composition root: ТОЛЬКО Outcome 3 EXECUTION_BLOCKED;
        отсутствие повторного ResetNotice; отсутствие vpm.recover()
        (РОВНО НОЛЬ проходов); отсутствие автоматического снятия
        блокировки; карантин сохранён после сессии."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        stack.composition.run([_bar("g9w-1", 1, 1), _bar("g9w-2", 2, 2)],
                              mode="interleaved")
        outcome = stack.engine.fill_outstanding_orders(
            rid, _evidence_for(_bar("g9w-3", 3, 3), 4),
            stack.price_provider)[0]
        assert outcome.kind == "APPLY_OBLIGATION"
        stack.vpm.apply(outcome.signal, outcome.verdict,
                        outcome.execution_price, view=None)
        e4_vpm = _make_vpm_with_injected_reset_observation(
            rid, policy=stack.position_policy,
            slot_identity=_slot_identity(stack))
        engine = _reinject_engine(stack, _engine_journal_snapshot(
            stack.engine), vpm=e4_vpm)
        composition = self._composition_over(stack, engine, e4_vpm)
        session = composition.open_recovery_session()
        report = session.run()
        assert report["vpm_recover_calls"] == 0         # ED-29
        assert [entry["kind"] for entry in report["outcomes"]] == \
            ["execution_blocked"]
        assert "fill_applied" not in [record["kind"] for record
                                      in engine.journal.all_records()]
        assert len(engine.incomplete_fills()) == 1      # сохранены
        assert rid in engine.blocked_runtime_instances()
        assert [record for record in e4_vpm.journal.all_records()
                if record["kind"] == "position_recovery_completed"] == []
        # отсутствие АВТОМАТИЧЕСКОГО снятия: run() после сессии —
        # карантинный rid: window_skips/order_creation_blocked, БЕЗ
        # новых ордеров/филлов; блокировка сохраняется
        result = composition.run([_bar("g9w-4", 3, 4), _bar("g9w-5", 4, 5)],
                                 mode="interleaved")
        assert not result.halted                        # карантин ЛОКАЛЬНЫЙ
        assert result.orders_created == 0
        assert result.fills_applied == 0
        assert rid in engine.blocked_runtime_instances()
        skips = composition.detailed_report().get("window_skips", [])
        assert [skip["runtime_instance_id"] for skip in skips] == [rid, rid]

    def test_second_session_while_open_forbidden(self):
        """ED-31(B): попытка запустить ВТОРУЮ recovery-сессию (через
        composition root) ВНУТРИ незавершённой первой — fail-closed
        (механика сценария 25: intra-session gatherer)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        stack.composition.run([_bar("g9n-1", 1, 1), _bar("g9n-2", 2, 2)],
                              mode="interleaved")
        outcome = stack.engine.fill_outstanding_orders(
            rid, _evidence_for(_bar("g9n-3", 3, 3), 4),
            stack.price_provider)[0]
        assert outcome.kind == "APPLY_OBLIGATION"
        transition = stack.vpm.apply(outcome.signal, outcome.verdict,
                                     outcome.execution_price, view=None)
        e2_vpm = _make_vpm_with_injected_transition(
            transition, rid, policy=stack.position_policy,
            slot_identity=_slot_identity(stack))
        engine = _reinject_engine(stack, _engine_journal_snapshot(
            stack.engine), vpm=e2_vpm)
        composition = self._composition_over(stack, engine, e2_vpm)
        attempted = []

        def intra_session_gatherer(fill, *, vpm_recover_performed=False,
                                   vpm_recovery_status=None):
            # внутри НЕЗАВЕРШЁННОЙ сессии (граница composition открыта)
            # вторая сессия через ТОТ ЖЕ composition root — отказ
            # ED-31(B)
            second = composition.open_recovery_session()
            try:
                second.run()
            except ExecutionStateError as error:
                attempted.append(str(error))
            return gather_joint_fill_evidence(
                e2_vpm, fill, vpm_recover_performed=vpm_recover_performed,
                vpm_recovery_status=vpm_recovery_status)

        # РЕГИСТР границы — РОВНО composition root (флаг _recovery_session_open
        # живёт на нём; open_recovery_session() видит открытую сессию)
        session = RecoverySession(
            engine=engine, position_manager=e2_vpm,
            joint_evidence_gatherer=intra_session_gatherer,
            session_registry=composition)
        report = session.run()
        assert report["session_result"] == "SESSION_PASSED"
        assert attempted and "ЗАПРЕЩЁН" in attempted[0]
        # ПОСЛЕ завершения сессии composition.run разрешён (с seq3)
        result = composition.run([_bar("g9n-4", 3, 4)], mode="interleaved")
        assert not result.halted


# ==================================================================
# §7 — TOBL-PI-4: СКВОЗНАЯ СВЕРКА ДВУХ ЖУРНАЛОВ (sha256-цепочка)
# ==================================================================


@MARKER
class TestGate9PI4CrossJournalChain:
    def test_full_identity_chain_entry_and_exit(self):
        """TOBL-PI-4 (закрытие): для КАЖДОГО применённого филла полная
        цепочка decision_sha256 → order_sha256 → fill_sha256 →
        execution_price_sha256 → transition_sha256 согласована между
        записью fill_applied, реальным PositionTransition и ордерами;
        applied watermark; exactly-once; отсутствие осиротевших
        применений и дублирующих переходов."""
        stack = _stack_with_exit_fixture()
        rid = stack.primary_rid()
        stack.composition.run(_exit_corpus(), mode="interleaved")
        ej = stack.engine.journal.all_records()
        orders_created = [record["payload"].get("order") or {}
                          for record in ej
                          if record["kind"] == "order_created"]
        fills_created = {record["payload"]["fill"]["fill_sha256"]:
                         record["payload"]
                         for record in ej
                         if record["kind"] == "fill_created"}
        fills_applied = [record for record in ej
                         if record["kind"] == "fill_applied"]
        transitions = _pj_transitions(stack)
        assert len(fills_applied) == len(transitions) == 2
        seen_fill_shas = set()
        seen_transition_shas = set()
        for record in fills_applied:
            payload = record["payload"]
            binding = payload["transition_binding"]
            fill_sha = payload["fill_sha256"]
            assert fill_sha not in seen_fill_shas       # exactly-once
            seen_fill_shas.add(fill_sha)
            fill_payload = fills_created[fill_sha]["fill"]
            order_sha = fill_payload["order_sha256"]
            decision_sha = fill_payload["decision_sha256"]
            # fill → order (registry + order_created)
            assert order_sha in {order["order_sha256"]
                                 for order in orders_created}
            order_payload = next(order for order in orders_created
                                 if order["order_sha256"] == order_sha)
            assert order_payload["decision_sha256"] == decision_sha
            # decision → fill (order несёт якорь решения)
            assert fill_payload["decision_sha256"] == decision_sha
            # price identity: fill ↔ transition binding ↔ PJ
            assert fills_created[fill_sha]["execution_price"][
                "execution_price_sha256"] == \
                binding["execution_price_sha256"]
            # transition identity: binding ↔ РЕАЛЬНЫЙ PJ-переход
            matching = [t for t in transitions
                        if t["payload"]["transition_sha256"] ==
                        binding["transition_sha256"]]
            assert len(matching) == 1                   # без дубликатов
            transition = matching[0]["payload"]
            assert transition["decision_sha256"] == decision_sha
            assert transition["execution_price_sha256"] == \
                binding["execution_price_sha256"]
            # applied_watermark привязан КОНКРЕТНО: ENTRY-филл (BUY) —
            # окно g9-3 → [1,3]; EXIT-филл (SELL) — окно g9-5 → [1,5]
            # (без дизъюнкции «либо-либо»)
            expected_wm = [1, 3] if order_payload.get("side") == "BUY" \
                else [1, 5]
            assert binding["applied_watermark"] == expected_wm, \
                (order_payload.get("side"), binding["applied_watermark"])
            assert transition["transition_sha256"] not in \
                seen_transition_shas
            seen_transition_shas.add(transition["transition_sha256"])
        # отсутствие осиротевших применений: все fill_sha из
        # fill_created подтверждены; все переходы связаны
        assert seen_fill_shas == set(fills_created)
        assert seen_transition_shas == \
            {t["payload"]["transition_sha256"] for t in transitions}
        # (PI-4/CORRECTION A) ЧИСЛО fill_created == ожидаемому числу
        # Fill; SHA каждого Fill УНИКАЛЕН (нет повторных fill_created
        # с одинаковым SHA); каждый созданный Fill — ровно одно
        # подтверждение fill_applied; каждый fill_applied — ровно один
        # реальный PJ-переход; сирот нет
        created_records = stack.engine.journal.records_of_kind(
            "fill_created")
        assert len(created_records) == 2
        created_shas = [record["payload"]["fill"]["fill_sha256"]
                        for record in created_records]
        assert len(created_shas) == len(set(created_shas)) == 2
        for sha in created_shas:
            confirmations = [record for record in fills_applied
                             if record["payload"]["fill_sha256"] == sha]
            assert len(confirmations) == 1
            bound = [t for t in transitions
                     if t["payload"]["transition_sha256"] ==
                     confirmations[0]["payload"]["transition_binding"][
                         "transition_sha256"]]
            assert len(bound) == 1
        # ПОЛНАЯ цепочка decision→order→fill→price→transition
        # верификатором на РЕАЛЬНЫХ журналах (включая порядок записей
        # EJ по record_index и подцепочки ENTRY/EXIT по сторонам
        # ордеров) — положительный контроль верификатора
        chain_defect = _fill_chain_defect(
            stack.engine.journal.all_records(), transitions,
            expected_fills=2)
        assert chain_defect is None, chain_defect
        # EXG-3-зеркало: каждый fill_applied имеет РОВНО один переход
        for record in fills_applied:
            decision = record["payload"]["transition_binding"][
                "decision_sha256"]
            found = stack.vpm.transition_for(rid, decision)
            assert found is not None
        # конфликты/повторы: идемпотентный повтор сигнала NOT possible
        # на уровне reader (issued dedup) — никакой второй цепочки
        assert len(fills_applied) == len(fills_created) == 2

    def test_chain_holds_in_both_modes(self):
        """Цепочка identity согласована в ОБОИХ режимах (побитово)."""
        chains = {}
        for mode in ("batch_post_pass", "interleaved"):
            stack = _stack_with_exit_fixture()
            stack.composition.run(_exit_corpus(), mode=mode)
            chains[mode] = {
                "bindings": [
                    dict(record["payload"]["transition_binding"])
                    for record in stack.engine.journal.all_records()
                    if record["kind"] == "fill_applied"],
                "transitions": [dict(record["payload"])
                                for record in _pj_transitions(stack)],
            }
        assert chains["batch_post_pass"] == chains["interleaved"]


# ==================================================================
# CORRECTION A §4 — МУТАЦИОННЫЕ НЕГАТИВЫ: верификаторы РЕАЛЬНО падают
# на дефектных данных (каждый дефект — ровно одна инъекция в глубокую
# копию РЕАЛЬНЫХ записей интеграционного прогона)
# ==================================================================


@MARKER
class TestGate9ChainDefectDetection:
    """CORRECTION A §4: тесты проверяют ИМЕННО дефектные случаи —
    каждый инъектирует один дефект и требует РОВНО ожидаемый маркер;
    позитивный контроль: верификаторы принимают нетронутые журналы
    обоих режимов (иначе негативы доказывали бы лишь сломанность
    верификатора, а не живость проверок)."""

    @staticmethod
    def _real_records(mode="interleaved"):
        stack = _stack_with_exit_fixture()
        stack.composition.run(_exit_corpus(), mode=mode)
        return (list(_plain_copy(stack.engine.journal.all_records())),
                list(_plain_copy(_pj_transitions(stack))),
                list(_plain_copy(
                    stack.composition.detailed_report()["wm_trace"])))

    def test_positive_real_journals_accepted_both_modes(self):
        for mode in ("batch_post_pass", "interleaved"):
            ej, transitions, trace = self._real_records(mode)
            assert _fill_chain_defect(ej, transitions,
                                      expected_fills=2) is None
            assert _apply_advance_order_defect(trace) is None

    def _expect(self, mutate, marker, *, checker=None, expected_fills=2):
        ej, transitions, trace = self._real_records()
        mutate(ej, transitions, trace)
        defect = (_apply_advance_order_defect(trace)
                  if checker == "order" else
                  _fill_chain_defect(ej, transitions,
                                     expected_fills=expected_fills))
        assert defect is not None, \
            "дефект НЕ обнаружен — проверка мертва (always-pass)"
        assert defect.startswith(marker), (marker, defect)

    def test_negative_duplicate_fill_created(self):
        """Один fill_created продублирован (повторная запись того же
        Fill с новым record_index) — обнаружен."""
        def mutate(ej, transitions, trace):
            source = next(record for record in ej
                          if record["kind"] == "fill_created")
            clone = _plain_copy(source)
            clone["record_index"] = max(
                record["record_index"] for record in ej) + 1
            ej.append(clone)
        # expected_fills=None: доказывается ИМЕННО проверка уникальности
        # SHA fill_created (проверка счётчика ловит этот же дефект
        # раньше — FILL_COUNT: 3 != 2 — что тоже валидно)
        self._expect(mutate, "DUPLICATE_FILL_CREATED", expected_fills=None)

    def test_negative_missing_fill_applied(self):
        """fill_applied отсутствует (Fill создан, подтверждения нет) —
        обнаружен."""
        def mutate(ej, transitions, trace):
            ej.remove(next(record for record in ej
                           if record["kind"] == "fill_applied"))
        self._expect(mutate, "FILL_CONFIRMATION_COUNT")

    def test_negative_foreign_fill_reference(self):
        """fill_applied ссылается на чужой (несуществующий) Fill —
        обнаружен."""
        def mutate(ej, transitions, trace):
            applied = next(record for record in ej
                           if record["kind"] == "fill_applied")
            applied["payload"]["fill_sha256"] = "bogus" * 16
        self._expect(mutate, "FOREIGN_FILL_APPLIED")

    def test_negative_missing_pj_transition(self):
        """Отсутствует соответствующий PJ transition (запись перехода
        удалена; binding указывает на несуществующий переход, лишних
        переходов в PJ нет) — обнаружен."""
        def mutate(ej, transitions, trace):
            transitions.pop(0)
        self._expect(mutate, "MISSING_PJ_TRANSITION")

    def test_negative_tampered_transition_sha(self):
        """Transition SHA подменён (запись перехода в PJ ХРАНИТСЯ, но
        под другим SHA; лишний неотссыланный переход обнаружен) —
        обнаружен."""
        def mutate(ej, transitions, trace):
            transitions[0]["payload"]["transition_sha256"] = "0" * 64
        self._expect(mutate, "TRANSITION_SHA_TAMPERED")

    def test_negative_apply_after_advance(self):
        """Порядок apply → advance нарушен (advance оказался раньше
        apply в wm_trace) — обнаружен верификатором каузального
        порядка."""
        def mutate(ej, transitions, trace):
            # РАЗРУШЕНИЕ РЕАЛЬНОГО порядка: advance того же события
            # переносится РАНЬШЕ его apply
            apply_pos = next(position for position, entry
                             in enumerate(trace)
                             if entry["op"] == "apply" and
                             entry["event_id"] == "g9-3")
            advance_pos = next(position for position, entry
                               in enumerate(trace)
                               if entry["op"] == "advance" and
                               entry["event_id"] == "g9-3")
            assert apply_pos < advance_pos     # контроль реального порядка
            trace[apply_pos], trace[advance_pos] = \
                trace[advance_pos], trace[apply_pos]
        self._expect(mutate, "APPLY_AFTER_ADVANCE", checker="order")

    def test_negative_partial_apply_after_advance(self):
        """CORRECTION B regression: ЧАСТИЧНОЕ нарушение порядка — пара
        g9-3 (ENTRY) корректна (apply раньше advance), пара g9-5 (EXIT)
        нарушена (apply после СВОЕГО advance). Прежняя проверка
        min(applies) > max(advances) этот случай ПРОПУСКАЛА (полного
        разворота всех пар нет); строгий per-event верификатор обязан
        обнаружить нарушение и указать РОВНО событие g9-5. Существующий
        негатив полного разворота (test_negative_apply_after_advance)
        сохранён без изменений."""
        ej, transitions, trace = self._real_records()
        apply_g95 = next(position for position, entry in enumerate(trace)
                         if entry["op"] == "apply" and
                         entry["event_id"] == "g9-5")
        advance_g95 = next(position for position, entry in enumerate(trace)
                           if entry["op"] == "advance" and
                           entry["event_id"] == "g9-5")
        assert apply_g95 < advance_g95     # контроль реального порядка
        # инъекция: разворот ТОЛЬКО пары g9-5; пара g9-3 не тронута
        trace[apply_g95], trace[advance_g95] = \
            trace[advance_g95], trace[apply_g95]
        defect = _apply_advance_order_defect(trace)
        assert defect is not None, \
            "частичное нарушение НЕ обнаружено — проверка мертва"
        assert defect.startswith("APPLY_AFTER_ADVANCE"), defect
        # нарушена РОВНО пара g9-5; корректная пара g9-3 не названа
        assert "g9-5" in defect and "g9-3" not in defect, defect
        # самоконтроль инъекции: нарушение ЧАСТИЧНОЕ — прежняя
        # min/max-логика на этих же данных дефект НЕ находит
        applies = [position for position, entry in enumerate(trace)
                   if entry["op"] == "apply"]
        advances = [position for position, entry in enumerate(trace)
                    if entry["op"] == "advance"]
        assert not (min(applies) > max(advances)), \
            "инъекция должна быть частичным, а не полным нарушением"

    def test_negative_entry_ok_exit_chain_broken(self):
        """Цепочка ENTRY корректна, цепочка EXIT нарушена (подмена
        price-SHA ТОЛЬКО в EXIT-binding): ENTRY-подцепочка проходит
        верификатор, полная цепочка падает ровно на EXIT-дефекте."""
        ej, transitions, trace = self._real_records()
        orders = [record["payload"].get("order") or {} for record in ej
                  if record["kind"] == "order_created"]
        entry_order = next(o for o in orders if o.get("side") == "BUY")
        exit_order = next(o for o in orders if o.get("side") == "SELL")
        exit_fill_sha = next(
            record["payload"]["fill"]["fill_sha256"] for record in ej
            if record["kind"] == "fill_created" and
            record["payload"]["fill"]["order_sha256"] ==
            exit_order["order_sha256"])
        entry_fill_sha = next(
            record["payload"]["fill"]["fill_sha256"] for record in ej
            if record["kind"] == "fill_created" and
            record["payload"]["fill"]["order_sha256"] ==
            entry_order["order_sha256"])
        # подмена ТОЛЬКО в EXIT-binding
        exit_applied = next(record for record in ej
                            if record["kind"] == "fill_applied" and
                            record["payload"]["fill_sha256"] ==
                            exit_fill_sha)
        exit_applied["payload"]["transition_binding"][
            "execution_price_sha256"] = "bogus" * 16
        # (а) полная цепочка падает ровно на PRICE_CHAIN_BROKEN
        defect = _fill_chain_defect(ej, transitions, expected_fills=2)
        assert defect is not None and \
            defect.startswith("PRICE_CHAIN_BROKEN"), defect
        # (б) ENTRY-подцепочка на тех же данных продолжает проходить —
        # дефект локализован именно в EXIT
        entry_applied = next(record for record in ej
                             if record["kind"] == "fill_applied" and
                             record["payload"]["fill_sha256"] ==
                             entry_fill_sha)
        entry_ej = [record for record in ej
                    if record["kind"] == "order_created" and
                    (record["payload"].get("order") or {})
                    .get("side") == "BUY"]
        entry_ej += [record for record in ej
                     if record["kind"] == "fill_created" and
                     record["payload"]["fill"]["order_sha256"] ==
                     entry_order["order_sha256"]]
        entry_ej += [entry_applied]
        entry_transition = [t for t in transitions
                            if t["payload"]["transition_sha256"] ==
                            entry_applied["payload"][
                                "transition_binding"]["transition_sha256"]]
        assert len(entry_transition) == 1
        assert _fill_chain_defect(entry_ej, entry_transition) is None


# ==================================================================
# §8 — ДЕТЕРМИНИЗМ И НЕГАТИВНЫЕ СЦЕНАРИИ
# ==================================================================


@MARKER
class TestGate9DeterminismNegatives:
    def test_repeated_identical_scenario_identical_journals(self):
        """Повторный запуск идентичного сценария → идентичные журналы
        (EJ digest + PJ digest + wm_trace + снимок reader'а)."""
        digests = []
        for _ in range(2):
            stack = _stack_with_exit_fixture()
            stack.composition.run(_exit_corpus(), mode="interleaved")
            digests.append({
                "ej": stack.engine.journal.digest(),
                "pj": stack.vpm.journal.digest(),
                "wm_trace": stack.composition
                    .detailed_report()["wm_trace"],
                "snapshot": stack.engine.snapshot().as_dict(),
            })
        assert digests[0] == digests[1]

    def test_execution_disabled_no_orders_no_fills(self):
        """execution_enabled=False: ALLOWED-вердикты НЕ означают
        разрешение исполнения — ордеров и филлов нет; отказ
        наблюдаем (EXECUTION_NOT_PERMITTED); EXIT-сценарий тоже."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=False)
        result = stack.composition.run(_exit_corpus(), mode="interleaved")
        assert not result.halted
        assert result.orders_created == 0
        assert result.fills_created == 0
        assert result.fills_applied == 0
        assert _pj_transitions(stack) == []
        reasons = _not_created_reasons(stack)
        assert "EXECUTION_NOT_PERMITTED" in reasons
        assert _journal_records(stack.engine, "fill_created") == []
        # Risk Gate при этом РЕАЛЬНО вызван (ALLOWED зафиксирован)
        verdicts = stack.composition.detailed_report()["verdicts"]
        assert any(entry["verdict"].get("allowed") for entry in verdicts)

    def test_provider_failure_no_fallback_no_retry(self):
        """Отказ провайдера цены НЕ приводит к fallback: филл-исход —
        отказ; повторных запросов провайдера нет (ровно один вызов на
        попытку); ордер не исполняется по подменной цене."""
        attempts = {"count": 0}

        class FailingProvider:
            source = "g9_failing_provider"

            def price_for(self, order, bar_evidence):
                attempts["count"] += 1
                raise PriceEvidenceUnavailable(
                    "PRICE_EVIDENCE_UNAVAILABLE (fixture)")

        stack = _stack_with_exit_fixture()
        stack.composition._price_provider = FailingProvider()
        result = stack.composition.run(
            [_bar("g9p-1", 1, 1), _bar("g9p-2", 2, 2), _bar("g9p-3", 3, 3)],
            mode="interleaved")
        assert not result.halted                   # отказ цены — штатный
        assert attempts["count"] == 1              # БЕЗ повторов/fallback
        assert result.orders_cancelled == 1        # отказ провайдера
        cancelled = stack.engine.journal.records_of_kind("order_cancelled")
        assert cancelled[0]["payload"]["cancellation_reason"] == \
            "PRICE_EVIDENCE_UNAVAILABLE"
        assert stack.engine.journal.records_of_kind("fill_created") == ()
        assert stack.engine.journal.records_of_kind("fill_applied") == ()
        assert _pj_transitions(stack) == []
        assert stack.vpm.position_view(
            stack.primary_rid()).status == "FLAT"

    def test_quarantine_isolation_rids_independent_both_modes(self):
        """Карантин одного RID (INV-20, Correction D) не останавливает
        другие RID — в ОБОИХ режимах драйвера."""
        for mode in ("batch_post_pass", "interleaved"):
            stack = H75Stack(layout=[(INSTRUMENT_X, "run_x"),
                                     (INSTRUMENT_X, "run_y")],
                             execution_enabled=True)
            rids = {stack.layout[i][1]: stack.rids[i] for i in (0, 1)}
            rid_a, rid_b = rids["run_x"], rids["run_y"]
            proxy = DProxy(stack.vpm)
            proxy.rid_modes = {rid_a: "none"}
            composition = _composition(
                stack, proxy,
                CapturingRiskContextFactory(risk_context_factory))
            result = composition.run([
                _bar("g9d-1", 1, 1, run_id="run_x"),
                _bar("g9d-2", 2, 2, run_id="run_x"),
                _bar("g9d-3", 3, 3, run_id="run_x"),
                _bar("g9d-4", 1, 4, run_id="run_y"),
                _bar("g9d-5", 2, 5, run_id="run_y"),
            ], mode=mode)
            assert rid_a in stack.engine.blocked_runtime_instances()
            assert not result.halted
            assert result.orders_created == 1       # rid_b продолжил
            assert rid_b not in stack.engine.blocked_runtime_instances()

    def test_bad_reset_anchor_fail_closed_halt(self):
        """Некорректные RESET-якоря → fail-closed: строгая проверка
        verify (Correction F) → consistency mismatch → ГЛОБАЛЬНЫЙ halt
        композиции (настоящее нарушение целостности протокола)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        proxy = DProxy(stack.vpm)
        composition = _composition(
            stack, proxy, CapturingRiskContextFactory(risk_context_factory))
        composition.run([_bar("g9b-1", 1, 1), _bar("g9b-2", 2, 2)],
                        mode="interleaved")
        # испорченный reset-якорь источника (bool НЕ является int)
        proxy.reset_anchor_raw = True
        result = composition.run(
            [make_reset_event("g9b-reset", INSTRUMENT_X, "run_x", 3,
                              "2026-12-01T10:03:00Z")], mode="interleaved")
        assert result.halted
        assert composition.delivery_stopped
        assert "consistency mismatch" in \
            composition.detailed_report()["halt_reason"]
        assert stack.primary_rid() in \
            stack.engine.blocked_runtime_instances()

    def test_impossible_transitions_rejected_no_second_position(self):
        """Невозможные переходы отклоняются: ENTRY при OPEN и EXIT при
        FLAT не создают ордеров (PD-2/PD-18-зеркала); второй EXIT для
        закрытой позиции невозможен; позиция остаётся FLAT."""
        stack = _stack_with_exit_fixture()
        rid = stack.primary_rid()
        result = stack.composition.run(_exit_corpus(), mode="interleaved")
        del result
        # после FLAT: последовательность EXIT-сигналов (g9-5, g9-6) НЕ
        # создала ордеров; ENTRY-повторов нет (entry сигналы на g9-4..6
        # перекрыты fixture-exit)
        assert _orders_payloads(stack).__len__() == 2
        assert _not_created_reasons(stack).count("NO_OPEN_POSITION_EXIT") == 2
        assert len(_pj_transitions(stack)) == 2
        view = stack.vpm.position_view(rid)
        assert view.status == "FLAT"
        # повтор той же доставки: reader не выдаёт решение повторно
        # (issued dedup) — никакой второй цепочки исполнений
        second = stack.composition.run(_exit_corpus(), mode="interleaved")
        del second
        assert len(_pj_transitions(stack)) == 2
        assert len(stack.engine.journal.records_of_kind(
            "fill_applied")) == 2
