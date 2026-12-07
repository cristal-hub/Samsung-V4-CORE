# virtual_execution/tests/test_correction_f.py
# SAMSUNG V4 — STAGE H7.5 PHASE 2 — CORRECTION F: PUBLIC RESET API
# GUARD & STRICT RESET-ANCHOR VALIDATION (ТЗ §2/§3/§4).
#
# CORRECTION F / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# Что доказывает этот модуль:
#   A (ТЗ §4-A) — прямой публичный вызов ExecutionEngine.on_reset() для
#     RID в INV-20 карантине возвращает КОНТРОЛИРУЕМЫЙ audit-only
#     Mapping (skipped=True, reason=EXECUTION_BLOCKED_QUARANTINE,
#     runtime_instance_id, reset_anchors) ДО любых мутаций: PENDING-ордер
#     не отменён; order_cancelled/reset_cancelled НЕ добавлены
#     (журнальный digest не изменился); внутренние реестры не изменены;
#     карантин остался. Сигнатура метода прежняя.
#   B (ТЗ §4-B) — Composition Root сохраняет поведение Correction E:
#     RESET карантинного RID пропускается (reset_skips), другой RID
#     продолжает работу, глобального halt нет.
#   C (ТЗ §4-C) — строгие RESET-якоря в verify_reset_consistency():
#     reset_version_anchor=True/"1" → типовой mismatch → block;
#     epoch_floor=True/"1" → типовой mismatch → block;
#     notice_epoch_after некорректного типа → типовой mismatch → block;
#     notice_version_after некорректного типа → типовой mismatch →
#     block; корректные настоящие int → успешное подтверждение;
#     корректный None там, где он разрешён контрактом → успешное
#     подтверждение. Для каждого некорректного случая доказано
#     ОТСУТСТВИЕ ложного успешного RESET (consistent=False + RID
#     заблокирован по действующему протоколу RESET_CONSISTENCY_MISMATCH).
#   D (ТЗ §4-D) — регрессия: повторный корректный RESET идемпотентен
#     (DC-2(б)); обычный RESET некарантинного RID проходит; настоящее
#     глобальное нарушение целостности вызывает глобальный halt;
#     Correction E тесты остаются зелёными (весь suite).
#
# Метод: реальный стек + armable прокси РЕАЛЬНОГО VPM (DProxy из
# Correction D; сырые подмены reset-якорей) + журнальная обёртка для
# подмены notice-якорей reset_cancelled-сводки (тестовая двойная
# обёртка, защищённый audit_ledger не изменяется).

from __future__ import annotations

import pytest

import virtual_execution as ve
import decision_stream as ds

from test_correction_c import (
    CapturingRiskContextFactory,
    _bar_payload,
    _composition,
    _journal_records,
)
from test_correction_d import DProxy, SENTINEL, _order_created_for, _rid_by_run

from stack import INSTRUMENT_X, H75Stack, make_bar_event, make_reset_event, \
    risk_context_factory

MARKER = pytest.mark.h75_impl


def _bar(event_id, seq, minute, *, run_id="run_x", epoch=1):
    value = 100.0 + seq
    return make_bar_event(event_id, INSTRUMENT_X, run_id, seq,
                          f"2026-12-01T10:{minute:02d}:00Z", epoch,
                          _bar_payload(seq))


def _notice(stack, rid, *, stream_epoch_after=2, state_version_after=None,
            event_id="pf-notice", sequence_number=9):
    """DC-2 ResetNotice для ПРЯМОГО публичного вызова engine.on_reset()."""
    return ds.ResetNotice(
        runtime_instance_id=rid,
        trigger="event",
        stream_epoch_after=stream_epoch_after,
        state_version_after=state_version_after,
        event_id=event_id,
        sequence_number=sequence_number,
        execution_run_id="run_x",
        instrument_id=INSTRUMENT_X,
    )


def _quarantined_stack_with_pending():
    """Стек с PENDING-ордером и RID в INV-20 карантине (Correction D):
    seq1-2 — proxy PASS (ордер создан), seq3-4 — proxy mode=none (два
    последовательных отказа Position View → карантин; PENDING жив)."""
    stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                     execution_enabled=True)
    rid = stack.primary_rid()
    factory = CapturingRiskContextFactory(risk_context_factory)
    proxy = DProxy(stack.vpm)                    # PASS: ордер создаётся
    composition = _composition(stack, proxy, factory)
    composition.run([_bar("pf-a1", 1, 1), _bar("pf-a2", 2, 2)],
                    mode="interleaved")
    assert len(stack.engine.pending_orders(rid)) == 1
    proxy.rid_modes = {rid: "none"}              # arm: отказы
    composition.run([_bar("pf-a3", 3, 3), _bar("pf-a4", 4, 4)],
                    mode="interleaved")
    assert rid in stack.engine.blocked_runtime_instances()
    return stack, composition, proxy, rid


class JournalPayloadProxy:
    """Тестовая двойная обёртка журнала движка: подмена notice-якорей в
    payload reset_cancelled-записи (некорректный тип сводки). Сам
    защищённый audit_ledger НЕ изменяется — обёртка только читает."""

    def __init__(self, inner, overrides) -> None:
        self._inner = inner
        self._overrides = overrides

    def __getattr__(self, name):
        return getattr(self._inner, name)

    def records_of_kind(self, kind):
        records = self._inner.records_of_kind(kind)
        if kind != "reset_cancelled":
            return records
        out = []
        for record in records:
            record = dict(record)
            payload = dict(record.get("payload") or {})
            payload.update(self._overrides)
            record["payload"] = payload
            out.append(record)
        return out


def _reset_engine_chain(stack, rid, *, stream_epoch_after=2,
                        state_version_after=7):
    """Полная RESET-цепочка публичными вызовами (шаги 1-5 протокола R
    §5.1 в составе движок+интерпретатор+gate+VPM, как glue) с ЯВНЫМИ
    int-якорями; возвращает ResetNotice."""
    notice = _notice(stack, rid,
                     stream_epoch_after=stream_epoch_after,
                     state_version_after=state_version_after,
                     event_id="pf-chain",
                     sequence_number=9)
    stack.engine.on_reset(notice)
    stack.interpreter.apply_reset(notice)
    stack.gate.apply_reset(notice)
    stack.vpm.on_reset(notice)
    return notice


# ==================================================================
# §4-A — ПРЯМОЙ RESET КАРАНТИННОГО RID (публичный on_reset)
# ==================================================================


@MARKER
class TestDirectOnResetQuarantineGuard:
    """ТЗ §2/§4-A: публичный ExecutionEngine.on_reset() для RID в
    INV-20 карантине — контролируемый audit-only результат ДО любых
    мутаций."""

    def test_direct_on_reset_quarantine_audit_only(self):
        stack, composition, proxy, rid = \
            _quarantined_stack_with_pending()
        pending_before = list(stack.engine.pending_orders(rid))
        assert len(pending_before) == 1           # PENDING-ордер создан
        digest_before = stack.engine._journal.digest_for(rid)
        decisions_before = dict(stack.engine._decisions)
        orders_before = dict(stack.engine._orders)
        blocked_before = stack.engine.blocked_runtime_instances()
        notice = _notice(stack, rid, stream_epoch_after=2,
                         state_version_after=None)
        result = stack.engine.on_reset(notice)    # ПРЯМОЙ публичный вызов
        # контролируемый audit-only результат Mapping (сигнатура прежняя)
        assert result["skipped"] is True
        assert result["reason"] == "EXECUTION_BLOCKED_QUARANTINE"
        assert result["runtime_instance_id"] == rid
        assert result["reset_anchors"] == {
            "stream_epoch_after": 2,
            "state_version_after": None,
            "trigger": "event",
            "event_id": "pf-notice",
            "sequence_number": 9,
        }
        # PENDING-ордер НЕ отменён
        assert list(stack.engine.pending_orders(rid)) == pending_before
        # order_cancelled и reset_cancelled НЕ добавлены (digest журнала
        # rid не изменился — НИКАКИХ журнальных записей)
        assert stack.engine._journal.digest_for(rid) == digest_before
        assert len(stack.engine._journal.records_of_kind("reset_cancelled")) \
            == 0
        # внутреннее состояние не изменено (реестры ордеров/решений)
        assert stack.engine._decisions == decisions_before
        assert stack.engine._orders == orders_before
        # карантин остался; никакой фиксации RESET-сводки
        assert stack.engine.blocked_runtime_instances() == blocked_before
        assert not stack.engine.reset_processed(rid) \
            if hasattr(stack.engine, "reset_processed") else True
        # повторный прямой вызов — тот же audit-only результат (без
        # накопления эффектов)
        result2 = stack.engine.on_reset(notice)
        assert result2["skipped"] is True
        assert stack.engine._journal.digest_for(rid) == digest_before

    def test_direct_on_reset_nonquarantined_still_executes(self):
        """Guard не мешает штатному прямому on_reset некарантинного RID
        (шаги 1-3 движка исполняются; PENDING отменяется причиной
        RESET)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        factory = CapturingRiskContextFactory(risk_context_factory)
        proxy = DProxy(stack.vpm)
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("pf-b1", 1, 1), _bar("pf-b2", 2, 2)],
                        mode="interleaved")
        assert len(stack.engine.pending_orders(rid)) == 1
        notice = _notice(stack, rid, stream_epoch_after=2,
                         state_version_after=None)
        result = stack.engine.on_reset(notice)
        assert result.get("skipped") is None      # НЕ audit-only skip
        assert result["runtime_instance_id"] == rid
        assert len(stack.engine.pending_orders(rid)) == 0
        assert len(stack.engine._journal.records_of_kind("reset_cancelled")) \
            == 1


# ==================================================================
# §4-B — RESET ЧЕРЕЗ COMPOSITION ROOT (поведение Correction E)
# ==================================================================


@MARKER
class TestCompositionResetUnchanged:
    """ТЗ §4-B: glue сохраняет поведение Correction E — ранний
    audit-only skip карантинного RID, работа независимых RID, без
    глобального halt."""

    def test_glue_reset_quarantined_rid_skipped(self):
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x"),
                                 (INSTRUMENT_X, "run_y")],
                         execution_enabled=True)
        rids = _rid_by_run(stack)
        rid_a, rid_b = rids["run_y"], rids["run_x"]
        factory = CapturingRiskContextFactory(risk_context_factory)
        proxy = DProxy(stack.vpm)
        proxy.rid_modes = {rid_a: "none"}
        composition = _composition(stack, proxy, factory)
        composition.run([
            _bar("pf-c1", 1, 1, run_id="run_y"),
            _bar("pf-c2", 2, 2, run_id="run_y"),
            _bar("pf-c3", 3, 3, run_id="run_y"),
        ], mode="interleaved")
        assert rid_a in stack.engine.blocked_runtime_instances()
        result = composition.run([
            make_reset_event("pf-c-reset", INSTRUMENT_X, "run_y", 4,
                             "2026-12-01T10:04:00Z"),
            _bar("pf-c4", 1, 5, run_id="run_x"),
            _bar("pf-c5", 2, 6, run_id="run_x"),
        ], mode="interleaved")
        # RESET карантинного A пропущен (audit-only reset_skips)
        report = composition.detailed_report()
        assert len(report.get("reset_skips", [])) == 1
        assert report["reset_skips"][0]["runtime_instance_id"] == rid_a
        assert report["reset_skips"][0]["reason"] == \
            "EXECUTION_BLOCKED_QUARANTINE"
        assert result.resets == ()
        assert len(result.reactivations) == 0
        # другой RID продолжает работу
        assert result.orders_created == 1
        assert _order_created_for(stack, rid_b) == 1
        assert _order_created_for(stack, rid_a) == 0
        # глобального halt нет
        assert not result.halted
        assert not composition.delivery_stopped
        assert _journal_records(stack.engine, "fill_created") == []


# ==================================================================
# §4-C — СТРОГИЕ RESET-ЯКОРЯ В verify_reset_consistency()
# ==================================================================


@MARKER
class TestVerifyResetStrictAnchors:
    """ТЗ §3/§4-C: некорректные типы RESET-якорей → типовой mismatch →
    fail-closed блокировка RID по действующему протоколу (никакого
    ложного успешного RESET); корректные значения — прежняя семантика."""

    def _int_reset_stack(self):
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        proxy = DProxy(stack.vpm)
        _composition(stack, proxy,
                     CapturingRiskContextFactory(risk_context_factory))
        _reset_engine_chain(stack, rid, stream_epoch_after=2,
                            state_version_after=7)
        return stack, proxy, rid

    def test_reset_anchor_true_fails_closed(self):
        stack, proxy, rid = self._int_reset_stack()
        assert stack.engine.verify_reset_consistency(rid)["consistent"]
        proxy.reset_anchor_raw = True              # bool НЕ является int
        result = stack.engine.verify_reset_consistency(rid)
        assert result["consistent"] is False       # НЕ успешное
        assert [m["check"] for m in result["mismatches"]] == \
            ["reset_version_anchor_type"]
        assert rid in stack.engine.blocked_runtime_instances()

    def test_reset_anchor_string_fails_closed(self):
        stack, proxy, rid = self._int_reset_stack()
        proxy.reset_anchor_raw = "1"               # числовая строка
        result = stack.engine.verify_reset_consistency(rid)
        assert result["consistent"] is False
        assert [m["check"] for m in result["mismatches"]] == \
            ["reset_version_anchor_type"]
        assert rid in stack.engine.blocked_runtime_instances()

    def test_epoch_floor_true_fails_closed(self):
        stack, proxy, rid = self._int_reset_stack()
        proxy.epoch_floor_raw = True
        result = stack.engine.verify_reset_consistency(rid)
        assert result["consistent"] is False
        assert [m["check"] for m in result["mismatches"]] == \
            ["epoch_floor_type"]
        assert rid in stack.engine.blocked_runtime_instances()

    def test_epoch_floor_string_fails_closed(self):
        stack, proxy, rid = self._int_reset_stack()
        proxy.epoch_floor_raw = "1"
        result = stack.engine.verify_reset_consistency(rid)
        assert result["consistent"] is False
        assert [m["check"] for m in result["mismatches"]] == \
            ["epoch_floor_type"]
        assert rid in stack.engine.blocked_runtime_instances()

    def test_notice_epoch_after_bad_type_fails_closed(self):
        stack, proxy, rid = self._int_reset_stack()
        # подмена notice-якоря в журнальной сводке некорректным типом
        stack.engine._journal = JournalPayloadProxy(
            stack.engine._journal, {"stream_epoch_after": "2"})
        result = stack.engine.verify_reset_consistency(rid)
        assert result["consistent"] is False
        assert [m["check"] for m in result["mismatches"]] == \
            ["notice_epoch_after_type"]
        assert rid in stack.engine.blocked_runtime_instances()

    def test_notice_version_after_bad_type_fails_closed(self):
        stack, proxy, rid = self._int_reset_stack()
        stack.engine._journal = JournalPayloadProxy(
            stack.engine._journal, {"state_version_after": True})
        result = stack.engine.verify_reset_consistency(rid)
        assert result["consistent"] is False
        # сравнение reset_anchor vs некорректной версии НЕ выполняется —
        # только типовой mismatch (сравнение только после проверки типов)
        assert [m["check"] for m in result["mismatches"]] == \
            ["notice_version_after_type"]
        assert rid in stack.engine.blocked_runtime_instances()

    def test_correct_real_ints_verify_successfully(self):
        """Корректные настоящие int: anchor=7 == notice.version 7;
        epoch_floor=2 == notice.epoch 2 → успешное подтверждение,
        RID не блокируется (прежняя семантика для корректных значений)."""
        stack, proxy, rid = self._int_reset_stack()
        result = stack.engine.verify_reset_consistency(rid)
        assert result["consistent"] is True
        assert result["mismatches"] == []
        assert result["reset_epoch_after"] == 2
        assert result["reset_version_after"] == 7
        assert rid not in stack.engine.blocked_runtime_instances()

    def test_correct_none_where_contract_allows(self):
        """Корректный None там, где он разрешён контрактом:
        state_version_after=None (контракт ResetNotice) при anchor=None
        экземпляра и epoch_floor=None (поле необязательно в данном
        RESET-контексте) → успешное подтверждение."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        proxy = DProxy(stack.vpm)
        _composition(stack, proxy,
                     CapturingRiskContextFactory(risk_context_factory))
        # движковый шаги 1-3 с None-версией (движок принимает None по
        # контракту ResetNotice); VPM-шаг не выполняется — якорь
        # экземпляра остаётся None и согласовывается со сводкой
        notice = _notice(stack, rid, stream_epoch_after=1,
                         state_version_after=None)
        stack.engine.on_reset(notice)
        proxy.epoch_floor_raw = None               # None = необязательно
        result = stack.engine.verify_reset_consistency(rid)
        assert result["consistent"] is True
        assert result["mismatches"] == []
        assert result["reset_version_after"] is None
        assert rid not in stack.engine.blocked_runtime_instances()
        proxy.epoch_floor_raw = SENTINEL

    def test_bad_anchor_does_not_confirm_reset(self):
        """Сквозное доказательство: некорректный якорь источника НЕ
        превращается в успешное подтверждение RESET даже при
        согласованном notice (испорченный anchor=7 True при version 7)."""
        stack, proxy, rid = self._int_reset_stack()
        proxy.reset_anchor_raw = True              # == 1, но bool
        result = stack.engine.verify_reset_consistency(rid)
        assert result["consistent"] is False       # никакой «True==1»-негции
        assert rid in stack.engine.blocked_runtime_instances()
        blocked = stack.engine._journal.records_of_kind("execution_blocked")
        last = (blocked[-1]["payload"] or {})
        assert last.get("reason") == "PROTOCOL_VIOLATION"
        assert (last.get("anchors") or {}).get("reason") == \
            "RESET_CONSISTENCY_MISMATCH"
        checks = [(m.get("check")) for m in
                  (last.get("anchors") or {}).get("mismatches", [])]
        assert checks == ["reset_version_anchor_type"]


# ==================================================================
# §4-D — РЕГРЕССИЯ
# ==================================================================


@MARKER
class TestRegressionD:
    """ТЗ §4-D: идемпотентность, обычный RESET, настоящий глобальный
    halt."""

    def test_repeated_correct_reset_idempotent(self):
        """DC-2(б): повтор того же notice → no-op (возврат существующей
        сводки); guard карантина не мешает (RID не заблокирован)."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        factory = CapturingRiskContextFactory(risk_context_factory)
        proxy = DProxy(stack.vpm)
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("pf-d1", 1, 1), _bar("pf-d2", 2, 2)],
                        mode="interleaved")
        notice = _notice(stack, rid, stream_epoch_after=2,
                         state_version_after=None, event_id="pf-d-reset")
        first = stack.engine.on_reset(notice)
        digest = stack.engine._journal.digest_for(rid)
        second = stack.engine.on_reset(notice)
        assert second.get("skipped") is None
        assert second["runtime_instance_id"] == rid
        assert stack.engine._journal.digest_for(rid) == digest
        assert first is second or first["digest"] == second["digest"]

    def test_normal_reset_of_nonquarantined_rid_passes(self):
        """Обычный RESET некарантинного RID через Composition Root:
        полный протокол (resets + reactivations), без halt."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        factory = CapturingRiskContextFactory(risk_context_factory)
        proxy = DProxy(stack.vpm)
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("pf-e1", 1, 1), _bar("pf-e2", 2, 2)],
                        mode="interleaved")
        assert len(stack.engine.pending_orders(rid)) == 1
        result = composition.run([
            make_reset_event("pf-e-reset", INSTRUMENT_X, "run_x", 3,
                             "2026-12-01T10:03:00Z"),
        ], mode="interleaved")
        assert result.resets == (rid,)
        assert len(result.reactivations) == 1
        assert not result.halted
        assert len(stack.engine.pending_orders(rid)) == 0
        # строгая verify-проверка шага 5: согласовано (None-якоря
        # согласованы; epoch Floor новой эпохи == notice.epoch_after)
        verification = stack.engine.verify_reset_consistency(rid)
        assert verification["consistent"] is True
        assert rid not in stack.engine.blocked_runtime_instances()

    def test_true_global_integrity_violation_still_halts(self):
        """Настоящее глобальное нарушение целостности (fill-фаза
        fail-closed: pre-flight STALE при изменении RESET-якорей) →
        глобальный halt → run() запрещён → владельческое разрешение."""
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        factory = CapturingRiskContextFactory(risk_context_factory)
        proxy = DProxy(stack.vpm)
        composition = _composition(stack, proxy, factory)
        composition.run([_bar("pf-f1", 1, 1), _bar("pf-f2", 2, 2)],
                        mode="interleaved")
        assert len(stack.engine.pending_orders()) == 1
        proxy.reset_anchor_delta = 1
        result = composition.run([_bar("pf-f3", 3, 3)], mode="interleaved")
        assert result.halted
        assert composition.delivery_stopped
        with pytest.raises(ve.ExecutionStateError):
            composition.run([_bar("pf-f4", 4, 4)], mode="interleaved")
        composition.resume_delivery_after_owner_review()
        assert not composition.delivery_stopped
