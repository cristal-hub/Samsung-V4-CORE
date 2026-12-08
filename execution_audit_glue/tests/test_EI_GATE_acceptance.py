# execution_audit_glue/tests/test_EI_GATE_acceptance.py
# SAMSUNG V4 — H7.4/H7.5 INTEGRATION — STAGE 4 — FULL EI-GATE ACCEPTANCE
# PROOFS (ТЗ Stage 4 §4: восемь обязательных EI-GATE доказательств).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY /
# READ_ONLY / RESEARCH_ONLY / VIRTUAL_EXECUTION_ONLY / NO_LIVE_ORDERS /
# NO_BROKER_EXECUTION / NO_REAL_MONEY / NO_AUTOMATIC_EXECUTION_ACTIVATION.
#
# НАЗНАЧЕНИЕ: этап ДОКАЗАТЕЛЬСТВА интеграции, НЕ этап изменения
# архитектуры (ТЗ §0). Вся цепочка
#   H7.5 ExecutionJournal
#   → execution_audit_glue.ExecutionAuditCoordinator
#   → H7.4 AuditLedger (ap_v2_execution) → reconcile() → RECONCILED
# доказывается на РЕАЛЬНЫХ объектах и РЕАЛЬНЫХ записях, создаваемых
# H7.5 через существующий Composition Root и существующие публичные
# интерфейсы. Архитектурные решения ратифицированы владельцем и НЕ
# пересматриваются (ТЗ §0/§3); production-код защищённых компонентов
# (virtual_execution/, audit_ledger/, Stage 3 execution_audit_glue/) НЕ
# изменяется — файл добавляется РЯДОМ с принятыми тестами Stage 3.
#
# ИСТОЧНИКИ ЗАПИСЕЙ: РЕАЛЬНЫЕ verbatim-записи ExecutionJournal из
# реальных прогонов H7.5 (задокументированные тестовые механизмы H7.5:
# H75Stack/composition.run/публичный recover/RecoverySession/
# _reinject-механизм test_recovery.py; fixture-стратегия EXIT — РОВНО
# принятый механизм test_gate9_post.py Gate9ExitFixtureEngine).
# НИКАКИХ синтетических записей в успешных сценариях; негативные тесты
# используют ТОЛЬКО контролируемые fault-fixture КОПИИ реальных записей
# (явно помечены «FAULT FIXTURE») и не подменяют успешные сценарии.
#
# Соответствие групп ТЗ Stage 4 §4 (нумерация ТЗ → тесты):
#   EI-GATE-1  TestEIGate1RealEntryEndToEnd
#   EI-GATE-2  TestEIGate2RealExitEndToEnd
#   EI-GATE-3  TestEIGate3DriverModesDeliveryBoundaries
#   EI-GATE-4  TestEIGate4ResetEpochBoundary
#   EI-GATE-5  TestEIGate5RecoveryE2E4Boundaries
#   EI-GATE-6  TestEIGate6ReplayRedeliveryDedupReconcile
#   EI-GATE-7  TestEIGate7IdentityDigestOrderDeterminism
#   EI-GATE-8  TestEIGate8NegativeFailureIsolationLayerBoundaries
#
# ЯВНО НЕ доказывается здесь (ТЗ §4/§7; остаётся в силе):
#   * PI-2 cross-journal global ordering — NOT COVERED (порядок
#     доказывается ТОЛЬКО внутри одного ExecutionJournal);
#   * H5 singleton-run equivalence — NOT PROVEN (режмы проверяются
#     каждый отдельно, без утверждений эквивалентности);
#   * атомарная транзакция EJ↔Ledger — НЕ заявляется (ТЗ §3 п.12);
#   * H7.6 durable persistence / восстановление после restart —
#     DEFERRED (watermark — только in-memory).
#
# Маркер унаследован от зарегистрированного в conftest маркера
# внешних glue-тестов (Stage 4 — продолжение того же suite).

from __future__ import annotations

import os
import re
from types import MappingProxyType

import pytest

import audit_ledger as al
from audit_ledger import dictionaries as al_dicts
import virtual_execution as ve
from virtual_execution import dictionaries as ve_dicts
from virtual_execution.composition import RecoverySession
from virtual_execution.journal import ExecutionJournal

import execution_audit_glue as eag
from execution_audit_glue import (
    ExecutionAuditCoordinator,
    GlueCompatibilityError,
    GlueProtocolError,
    GlueReconcileStatusError,
    GlueStateError,
    STATE_QUARANTINED,
    STATE_READY,
)

from conftest import (  # существующие механизмы Stage 3 (только чтение)
    chain_execution_records,
    fresh_v2_ledger,
    journal_snapshot,
    make_binding,
    make_run_identity,
    tampered_copy,
)
from stack import H75Stack, INSTRUMENT_X, make_bar_event, make_reset_event
from test_gate9_post import (  # принятый механизм EXIT H7.5 (GATE-9)
    _ej_kinds,
    _exit_corpus,
    _not_created_reasons,
    _orders_payloads,
    _pj_transitions,
    _stack_with_exit_fixture,
)
from test_recovery import (  # принятые механизмы recovery H7.5
    _engine_journal_snapshot,
    _make_vpm_with_injected_reset_observation,
    _make_vpm_with_injected_transition,
    _produce_crash_artifacts,
    _reinject_engine,
    _slot_identity,
)
from test_glue_stage3_failclosed import (  # AST-гейты Stage 3 (чтение)
    ALLOWED_GLUE_IMPORTS,
    FORBIDDEN_GLUE_CALLS,
    FORBIDDEN_GLUE_IMPORTS,
    GLUE_CORE_MODULES,
    _module_calls,
    _module_import_roots,
    _scan_forbidden_imports,
)

pytestmark = pytest.mark.stage3_glue

_GLUE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_REPO_ROOT = os.path.dirname(_GLUE_ROOT)


# --- детерминированные корпуса реальных событий (механизм conftest) -------

def _bar(event_id, seq, minute, *, run_id="run_x"):
    """Реальное событие BAR_CLOSED через СУЩЕСТВУЮЩИЙ публичный
    механизм H7.5 (make_bar_event; значения РОВНО корпусной формы
    conftest Stage 3 — детерминированные, без случайности/часов)."""
    value = 100.0 + seq
    return make_bar_event(event_id, INSTRUMENT_X, run_id, seq,
                          f"2026-12-01T10:{minute:02d}:00Z", 1,
                          {"open": value, "high": value + 1.0,
                           "low": value - 1.0, "close": value + 0.5,
                           "volume": 10.0 + seq})


def _entry_corpus(prefix):
    """Корпус ENTRY (форма conftest Stage 3): e0 NO_SIGNAL, e1 ENTRY,
    e2 fill-before-advance, e3 ENTRY@OPEN → order_not_created,
    e4-хвост."""
    return [_bar(f"{prefix}-b0", 1, 1), _bar(f"{prefix}-b1", 2, 2),
            _bar(f"{prefix}-b2", 3, 3), _bar(f"{prefix}-b3", 4, 4),
            _bar(f"{prefix}-b4", 5, 5)]


def _executed_entry_signal(stack):
    """Реальный исполнённый ENTRY-сигнал из детерминированного отчёта
    composition root (публичный API detailed_report())."""
    signals = stack.composition.detailed_report()["signals"]
    entries = [entry["signal"] for entry in signals
               if entry.get("signal", {}).get("signal_kind")
               == "ENTRY_SIGNAL"]
    assert entries, "реальный ENTRY-сигнал обязан присутствовать"
    return entries[0]


def _chain_record_shas(ledger):
    return [record.record_sha256
            for record in chain_execution_records(ledger)]


def _source_record_shas(journal):
    return [record["record_sha256"] for record in journal.all_records()]


def _assert_reconciled_full(result, journal):
    """Единый строгий гейт успешной порции доставки (ТЗ §3): статус
    сверки РОВНО RECONCILED, счётчики/digest согласованы с РЕАЛЬНЫМ
    журналом, состояние координатора РОВНО READY, watermark = lastIndex."""
    records = journal.all_records()
    assert result.state == STATE_READY
    assert result.reconcile_status == "RECONCILED"
    report = result.reconcile_report
    assert isinstance(report, al.ReconciliationReport)
    assert report.layer == "EXECUTION"
    assert report.status == "RECONCILED"
    assert report.source_id is None
    assert report.observed_count == len(records)
    assert report.source_count == len(records)
    assert report.expected_digest == journal.digest()
    assert report.actual_digest == journal.digest()
    assert result.journal_count == len(records)
    assert result.watermark_after == len(records) - 1


def _vpm_journal_records(vpm):
    return list(vpm.journal.all_records())


# ================================================================== #
# EI-GATE-1 — REAL ENTRY END-TO-END (ТЗ §4)                          #
# ================================================================== #


class TestEIGate1RealEntryEndToEnd:
    """Полный путь виртуального ENTRY на РЕАЛЬНЫХ объектах: настоящий
    тестовый стек H7.5 → реальные события через существующие публичные
    интерфейсы → существующий Composition Root → реальная ENTRY-цепочка
    → реальные записи ExecutionJournal → ExecutionAuditCoordinator →
    AuditRecord в H7.4 → reconcile → RECONCILED → verify_chain()."""

    def test_EIG1_real_entry_end_to_end(self):
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        # 1-3: реальный прогон через СУЩЕСТВУЮЩИЙ Composition Root
        result = stack.composition.run(_entry_corpus("eig1"),
                                       mode="interleaved")
        assert not result.halted
        assert result.orders_created == 1
        assert result.fills_created == 1
        assert result.fills_applied == 1
        # 4-5: РЕАЛЬНАЯ ENTRY-цепочка; журнал содержит РЕАЛЬНЫЕ записи
        journal = stack.engine.journal
        records = journal.all_records()
        assert records, ("ExecutionJournal реального прогона обязан "
                         "содержать записи")
        journal.verify_continuity()
        kinds = [record["kind"] for record in records]
        assert kinds[0] == "order_created"
        assert "fill_created" in kinds and "fill_applied" in kinds
        # записи действительно созданы H7.5, а не сконструированы
        # тестом (ТЗ §4 EI-GATE-1 п.10):
        #   (а) записи получены РОВНО из journal.all_records() и проходят
        #       СОБСТВЕННУЮ проверку identity H7.5 (пересчёт record_sha256);
        for record in records:
            journal.verify_record(record)
        #   (б) форма записи — РЕАЛЬНАЯ форма журнала H7.5: закрытый
        #       словарь kind, источник РОВНО "EXECUTION", непрерывный
        #       record_index, deep-frozen Mapping (не ручной dict);
        for position, record in enumerate(records):
            assert record["kind"] in ve.EXECUTION_RECORD_KINDS
            assert record["source"] == \
                ve_dicts.EXECUTION_JOURNAL_SOURCES[0]
            assert record["record_index"] == position
            assert isinstance(record, MappingProxyType)
            with pytest.raises(TypeError):
                record["kind"] = "forged"
        #   (в) instance-записи несут rid РЕАЛЬНОГО экземпляра стека;
        for record in records:
            if record["kind"] != "recovery_ack":
                assert record["runtime_instance_id"] == rid
        #   (г) order_created привязан к РЕАЛЬНОЙ цепочке решения
        #       (decision_sha256 РЕАЛЬНОГО ENTRY-сигнала H6→H7.1→H7.2.5).
        entry_signal = _executed_entry_signal(stack)
        order_payload = records[0]["payload"]["order"]
        assert order_payload["decision_sha256"] == \
            entry_signal["decision_sha256"]
        assert order_payload["side"] == "BUY"
        # 6: доставка через ExecutionAuditCoordinator (Stage 3 glue)
        snapshot_before = journal_snapshot(journal)
        _, ledger, coordinator = make_binding(journal)
        delivery = coordinator.deliver()
        # 7: соответствующие AuditRecord созданы в H7.4 (bit-in-bit)
        chain = chain_execution_records(ledger)
        assert len(chain) == len(records)
        for audit_record, source_record in zip(chain, records):
            assert audit_record.layer == "EXECUTION"
            assert audit_record.record_kind == source_record["kind"]
            assert audit_record.record_sha256 == \
                source_record["record_sha256"]
            assert audit_record.runtime_instance_id == \
                source_record["runtime_instance_id"]
            assert dict(audit_record.payload) == dict(source_record)
        assert ledger.observed_count("EXECUTION") == len(records)
        # 8-9: reconcile → РОВНО RECONCILED
        _assert_reconciled_full(delivery, journal)
        assert coordinator.last_reconcile_status == "RECONCILED"
        # 10: целостность цепочки H7.4
        assert ledger.verify_chain().status == "VERIFIED"
        # источник не изменён доставкой
        assert journal_snapshot(journal) == snapshot_before


# ================================================================== #
# EI-GATE-2 — REAL EXIT END-TO-END (ТЗ §4)                           #
# ================================================================== #


class TestEIGate2RealExitEndToEnd:
    """Полный путь виртуального EXIT: ENTRY → виртуальная позиция →
    условие EXIT → реальное закрытие позиции СУЩЕСТВУЮЩИМ механизмом
    H7.5 → записи ExecutionJournal → доставка через Glue → AuditRecord
    → reconcile → verify_chain(). EXIT НЕ подменяется искусственной
    записью: используется РОВНО принятый fixture-механизм GATE-9
    (Gate9ExitFixtureEngine — реальный H6-движок; всё ниже по потоку —
    H7.0/H7.1/H7.2.5/H7.5/H7.3.1 — РЕАЛЬНОЕ)."""

    def test_EIG2_real_exit_end_to_end(self):
        stack = _stack_with_exit_fixture()
        rid = stack.primary_rid()
        result = stack.composition.run(_exit_corpus(), mode="interleaved")
        assert not result.halted
        # РЕАЛЬНАЯ последовательность ENTRY → OPEN → EXIT → FLAT
        # (документированная контрактом форма прогона GATE-9):
        assert result.orders_created == 2
        assert result.fills_created == 2
        assert result.fills_applied == 2
        assert len(_pj_transitions(stack)) == 2      # OPENED + CLOSED
        assert _ej_kinds(stack) == [
            "order_created", "fill_created", "fill_applied",
            "order_not_created",                     # ENTRY@OPEN (PD-2)
            "order_created", "fill_created", "fill_applied",
            "order_not_created",                     # EXIT@FLAT (PD-18)
            "order_not_created"]                     # повторный EXIT
        assert _not_created_reasons(stack) == [
            "POSITION_OPEN_ENTRY_IGNORED", "NO_OPEN_POSITION_EXIT",
            "NO_OPEN_POSITION_EXIT"]
        # позиция РЕАЛЬНО закрыта существующим механизмом H7.5/VPM
        view = stack.vpm.position_view(rid)
        assert view.status == "FLAT"
        assert view.remaining_qty is None            # FLAT-инвариант
        entry_order, exit_order = _orders_payloads(stack)
        assert entry_order["side"] == "BUY"
        assert exit_order["side"] == "SELL"          # ED-2: EXIT LONG→SELL
        assert exit_order["quantity_basis"] == "EXIT_REMAINING_POSITION"
        # записи созданы H7.5: собственная проверка identity каждой
        for record in stack.engine.journal.all_records():
            stack.engine.journal.verify_record(record)
        # оба журнала H7.5 не изменены доставкой (снимки заранее)
        ej_before = journal_snapshot(stack.engine.journal)
        pj_before = journal_snapshot(stack.vpm.journal)
        # доставка через Glue → AuditRecord → reconcile → verify_chain
        _, ledger, coordinator = make_binding(stack.engine.journal)
        delivery = coordinator.deliver()
        _assert_reconciled_full(delivery, stack.engine.journal)
        chain = chain_execution_records(ledger)
        assert _chain_record_shas(ledger) == \
            _source_record_shas(stack.engine.journal)
        # ENTRY и EXIT отражены в аудиторском журнале (bit-in-bit
        # payload ордеров обеих сторон)
        chain_orders = [record.payload["payload"]["order"]
                        for record in chain
                        if record.record_kind == "order_created"]
        assert dict(chain_orders[0]) == dict(entry_order)
        assert dict(chain_orders[1]) == dict(exit_order)
        assert chain_orders[1]["side"] == "SELL"
        assert ledger.verify_chain().status == "VERIFIED"
        # исходные записи H7.5 не изменены
        assert journal_snapshot(stack.engine.journal) == ej_before
        assert journal_snapshot(stack.vpm.journal) == pj_before


# ================================================================== #
# EI-GATE-3 — DRIVER MODES / DELIVERY BOUNDARIES (ТЗ §4)             #
# ================================================================== #


class TestEIGate3DriverModesDeliveryBoundaries:
    """Оба поддерживаемых режима H7.5 проверяются КАЖДЫЙ ОТДЕЛЬНО:
    batch_post_pass — доставка накопленных записей ПОСЛЕ завершения
    batch; interleaved — доставка после КАЖДОГО singleton-вызова
    run([event]) согласно Stage 3 контракту (watermark и состояние
    Ledger после каждой успешной доставки).

    ВАЖНО (ТЗ §4 EI-GATE-3): эквивалентность batch и interleaved на
    уровне H5 или глобальной семантики обработки событий НЕ
    утверждается никакими assertions этого класса — H5 singleton-run
    equivalence остаётся NOT PROVEN. Проверяется ТОЛЬКО корректность
    каждого режима отдельно (reconcile/verify_chain на его
    собственном журнале)."""

    def test_EIG3_batch_post_pass_delivery_after_batch(self):
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        result = stack.composition.run(_entry_corpus("eig3b"),
                                       mode="batch_post_pass")
        assert not result.halted
        assert result.mode == "batch_post_pass"
        assert result.orders_created == 1
        journal = stack.engine.journal
        records = journal.all_records()
        assert records
        # РЕАЛЬНЫЙ cadence batch_post_pass: ОДНА доставка после batch
        _, ledger, coordinator = make_binding(journal)
        assert coordinator.watermark == -1
        delivery = coordinator.deliver()
        _assert_reconciled_full(delivery, journal)
        assert delivery.delivered_records == len(records)
        chain = chain_execution_records(ledger)
        assert _chain_record_shas(ledger) == _source_record_shas(journal)
        assert ledger.observed_count("EXECUTION") == len(records)
        assert ledger.verify_chain().status == "VERIFIED"

    def test_EIG3_interleaved_delivery_after_each_singleton(self):
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        _, ledger, coordinator = make_binding(stack.engine.journal)
        watermark_trace = []
        previous_count = 0
        for event in _entry_corpus("eig3i"):
            # СУЩЕСТВУЮЩИЙ способ singleton-вызова run([event])
            singleton = stack.composition.run([event],
                                              mode="interleaved")
            assert not singleton.halted
            # Stage 3 cadence: доставка после КАЖДОГО singleton-вызова
            delivery = coordinator.deliver()
            _assert_reconciled_full(delivery, stack.engine.journal)
            # приращение РОВНО числу новых записей журнала; пустая
            # порция (событие без записей) — delivered_records == 0,
            # сверка по-прежнему успешна (ТЗ §2.4/§2.7)
            assert delivery.delivered_records == \
                stack.engine.journal.count() - previous_count
            previous_count = stack.engine.journal.count()
            watermark_trace.append(coordinator.watermark)
            assert ledger.observed_count("EXECUTION") == previous_count
        # watermark монотонно неубывает и достиг lastIndex журнала
        assert watermark_trace == sorted(watermark_trace)
        assert coordinator.watermark == previous_count - 1
        assert previous_count > 0
        assert ledger.verify_chain().status == "VERIFIED"
        assert _chain_record_shas(ledger) == \
            _source_record_shas(stack.engine.journal)
        # итоговая полная сверка — РОВНО RECONCILED
        direct = ledger.reconcile(stack.engine.journal)
        assert direct.status == "RECONCILED"
        assert direct.source_count == previous_count


# ================================================================== #
# EI-GATE-4 — RESET / EPOCH BOUNDARY (ТЗ §4)                         #
# ================================================================== #


class TestEIGate4ResetEpochBoundary:
    """Интеграция при RESET через СУЩЕСТВУЮЩИЙ путь H7.5 (протокол R
    composition root): реальные записи RESET в ExecutionJournal,
    отражение в AuditLedger, сохранение исходного порядка/identity/
    digest, отсутствие ретроактивного восстановления старых pending
    orders, успешный reconcile/verify_chain. Проверяется для ОБОИХ
    driver modes. Собственная RESET-семантика в Glue НЕ создаётся —
    glue доставляет записи RESET как обычные записи журнала."""

    @pytest.mark.parametrize("mode", ["batch_post_pass", "interleaved"])
    def test_EIG4_reset_boundary(self, mode):
        stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                         execution_enabled=True)
        rid = stack.primary_rid()
        # 1: реальная последовательность ДО RESET (ENTRY-ордер pending)
        pre = stack.composition.run(
            [_bar("eig4-b0", 1, 1), _bar("eig4-b1", 2, 2)], mode=mode)
        assert not pre.halted
        assert pre.orders_created == 1
        journal = stack.engine.journal
        _, ledger, coordinator = make_binding(journal)
        pre_delivery = coordinator.deliver()
        _assert_reconciled_full(pre_delivery, journal)
        pre_count = journal.count()
        pre_snapshot = journal_snapshot(journal)
        # 2: RESET через существующий путь H7.5 (make_reset_event +
        #    composition.run; протокол R — движок/interpreter/gate/vpm)
        reset_event = make_reset_event(
            "eig4-reset", INSTRUMENT_X, "run_x", 3,
            "2026-12-01T10:03:00Z", stream_epoch=1)
        reset_result = stack.composition.run([reset_event], mode=mode)
        assert not reset_result.halted
        assert reset_result.resets == (rid,)
        # 3: РЕАЛЬНЫЕ записи ExecutionJournal, относящиеся к RESET:
        #    pending-ордер отменён РОВНО один раз, reset_cancelled
        #    зафиксирован; журнал НЕ очищается (DC-2 — история
        #    сохранена), ретроактивного восстановления НЕТ
        records = journal.all_records()
        assert journal.count() > pre_count
        suffix_kinds = [record["kind"] for record in records[pre_count:]]
        assert suffix_kinds == ["order_cancelled", "reset_cancelled"]
        # счётчик run() не инкрементируется reset-отменами (протокол R);
        # факт отмены доказывается ЖУРНАЛОМ: РОВНО одна order_cancelled
        assert reset_result.orders_created == 0
        assert "order_created" not in suffix_kinds
        # 4: корректное отражение RESET в AuditLedger (полная доставка)
        delivery = coordinator.deliver()
        _assert_reconciled_full(delivery, journal)
        # 5: исходный порядок записей сохранён (chain == порядок EJ)
        assert _chain_record_shas(ledger) == _source_record_shas(journal)
        chain_indexes = [record.payload["record_index"]
                         for record in chain_execution_records(ledger)]
        assert chain_indexes == list(range(len(records)))
        # 6: identity/digest сохранены (сверка РОВНО по составу
        #    источника; prefix ДО RESET бит-в-бит)
        report = delivery.reconcile_report
        assert report.expected_digest == report.actual_digest == \
            journal.digest()
        pre_records_now = journal.all_records()[:pre_count]
        assert [record["record_sha256"]
                for record in pre_records_now] == [
            record["record_sha256"]
            for record in pre_snapshot["records"]]
        # 7: отсутствие ретроактивного восстановления старых pending
        #    orders (отмена единственная; новых ордеров нет)
        cancelled = [record for record in records
                     if record["kind"] == "order_cancelled"]
        assert len(cancelled) == 1
        # 8: успешный reconcile и verify_chain после RESET
        assert ledger.verify_chain().status == "VERIFIED"


# ================================================================== #
# EI-GATE-5 — RECOVERY / E2 / E4 BOUNDARIES (ТЗ §4)                  #
# ================================================================== #


class TestEIGate5RecoveryE2E4Boundaries:
    """Интеграция не нарушает утверждённые правила восстановления
    (RECOVERY §6/§7; ED-29/ED-30/ED-31; K2a). Методика — РОВНО
    принятые механизмы H7.5 (test_recovery.py): состояния окна сбоя
    воспроизводятся ПУБЛИЧНЫМИ API (реальные записи собственного
    журнала + публичная инъекция в PositionJournal), поведение VPM/
    движка под тестом — РЕАЛЬНОЕ; RecoverySession — явная граница.
    E2 и E4 — РАЗДЕЛЬНЫЕ сценарии (ТЗ: не объединять). Glue не
    добавляет никакой автоматической recovery-логики: доставляет
    записи recovery-прогона как обычные записи журнала."""

    def test_EIG5_e2_single_global_vpm_recovery_then_delivery(self):
        # E2: переход ТОЛЬКО в PJ свежего VPM (реальная transition из
        # изолированного реального прогона; реестры пусты)
        stack, rid, outcome, transition = _produce_crash_artifacts()
        del outcome
        e2_vpm = _make_vpm_with_injected_transition(
            transition, rid, policy=stack.position_policy,
            slot_identity=_slot_identity(stack))
        engine = _reinject_engine(stack, _engine_journal_snapshot(
            stack.engine), vpm=e2_vpm)
        engine.recover()
        fills = engine.incomplete_fills()
        assert len(fills) == 1
        # настоящий поддерживаемый recovery path: RecoverySession —
        # РОВНО ОДИН глобальный vpm.recover() (принятый K2a)
        session = RecoverySession(engine=engine, position_manager=e2_vpm)
        report = session.run()
        assert report["vpm_recover_calls"] == 1
        assert report["session_result"] == "SESSION_PASSED"
        assert report["classifications"][fills[0].fill_sha256] == "E2"
        assert [entry["kind"] for entry in report["outcomes"]] == \
            ["fill_applied"]
        # публичное подтверждение результата восстановления (K2a-
        # перепроверка публичными API) — ДО доставки ACK-записей в
        # Ledger:
        assert e2_vpm.recovery_status == "RECOVERED"
        assert e2_vpm.is_applied(rid, transition.decision_sha256) is True
        restored = e2_vpm.transition_for(rid, transition.decision_sha256)
        assert restored.transition_sha256 == transition.transition_sha256
        completed = [record for record in e2_vpm.journal.all_records()
                     if record["kind"] == "position_recovery_completed"
                     and record.get("runtime_instance_id") == rid]
        assert len(completed) == 1
        # последующая доставка РЕАЛЬНЫХ записей в Ledger: журнал
        # recovery-прогона содержит recovery_ack (rid=None) и
        # fill_applied (recovery=True, classification=E2)
        journal = engine.journal
        journal.verify_continuity()
        for record in journal.all_records():
            journal.verify_record(record)
        kinds = [record["kind"] for record in journal.all_records()]
        assert "recovery_ack" in kinds
        assert "fill_applied" in kinds
        vpm_journal_before = journal_snapshot(e2_vpm.journal)
        _, ledger, coordinator = make_binding(journal)
        delivery = coordinator.deliver()
        _assert_reconciled_full(delivery, journal)
        chain = chain_execution_records(ledger)
        assert _chain_record_shas(ledger) == _source_record_shas(journal)
        ack_chain = [record for record in chain
                     if record.record_kind == "recovery_ack"]
        assert ack_chain and all(record.runtime_instance_id is None
                                 for record in ack_chain)
        applied_chain = [record for record in chain
                         if record.record_kind == "fill_applied"]
        assert len(applied_chain) == 1
        outcome_payload = applied_chain[0].payload["payload"]
        # E2-сессия: доклассификация шага 5 — РОВНО E2 (report);
        # итоговая запись outcome несёт K2a-верифицированную
        # совместную инспекцию ПОСЛЕ РОВНО ОДНОГО глобального recover
        # (реестры И PJ согласованы — форма E3; recovery=True)
        assert report["classifications"][fills[0].fill_sha256] == "E2"
        assert outcome_payload.get("recovery") is True
        assert outcome_payload.get("classification") == "E3"
        assert "k2a" in outcome_payload
        assert ledger.verify_chain().status == "VERIFIED"
        # glue НЕ выполнял recovery H7.5 и не менял его состояние
        assert journal_snapshot(e2_vpm.journal) == vpm_journal_before
        assert engine.recovery_status == "RECOVERED"

    def test_EIG5_e4_only_blocked_no_vpm_recover_no_false_confirmation(
            self):
        # E4-only: reset-записи в PJ при признаках незавершённого
        # reset-состояния; РОВНО НОЛЬ vpm.recover() (ED-29: Outcome 3 —
        # единственное поведение; «профилактический» проход запрещён)
        stack, rid, outcome, transition = _produce_crash_artifacts()
        del transition
        del outcome
        e4_vpm = _make_vpm_with_injected_reset_observation(
            rid, policy=stack.position_policy,
            slot_identity=_slot_identity(stack))
        engine = _reinject_engine(stack, _engine_journal_snapshot(
            stack.engine), vpm=e4_vpm)
        engine.recover()
        fills = engine.incomplete_fills()
        assert len(fills) == 1
        fill_decision = fills[0].decision_sha256
        session = RecoverySession(engine=engine, position_manager=e4_vpm)
        report = session.run()
        assert report["vpm_recover_calls"] == 0
        assert report["classifications"][fills[0].fill_sha256] == "E4"
        # РОВНО Outcome 3 EXECUTION_BLOCKED; НИ fill_applied, НИ
        # fill_voided; E2-путь не запускался
        assert [entry["kind"] for entry in report["outcomes"]] == \
            ["execution_blocked"]
        kinds = [record["kind"] for record in engine.journal.all_records()]
        assert "fill_applied" not in kinds
        assert "fill_voided" not in kinds
        assert "execution_blocked" in kinds
        assert rid in engine.blocked_runtime_instances()
        # скрытого VPM recovery НЕТ (ни одной записи реконструкции;
        # переход не применён)
        assert [record for record in e4_vpm.journal.all_records()
                if record["kind"] == "position_recovery_completed"] == []
        assert e4_vpm.is_applied(rid, fill_decision) is False
        # доставка заблокированного исхода в Ledger — состояние мира
        # отражается честно; ложного подтверждения интеграции НЕТ
        journal = engine.journal
        journal.verify_continuity()
        ej_before = journal_snapshot(journal)
        _, ledger, coordinator = make_binding(journal)
        delivery = coordinator.deliver()
        _assert_reconciled_full(delivery, journal)
        chain = chain_execution_records(ledger)
        chain_kinds = [record.record_kind for record in chain]
        assert "execution_blocked" in chain_kinds
        # НИ ОДНОЙ AuditRecord, утверждающей успешное применение E4-
        # филла (ложное подтверждение исключено)
        assert "fill_applied" not in chain_kinds
        assert "fill_voided" not in chain_kinds
        blocked_chain = [record for record in chain
                         if record.record_kind == "execution_blocked"]
        assert len(blocked_chain) == 1
        blocked_payload = blocked_chain[0].payload["payload"]
        # классификация E4 зафиксирована РЕАЛЬНОЙ формой записи H7.5
        # (якорь blocked-исхода; ED-29 note)
        assert blocked_payload["reason"] == "PROTOCOL_VIOLATION"
        assert blocked_payload["anchors"]["classification"] == "E4"
        assert blocked_payload["anchors"]["reason"] == \
            "RESET_APPEND_BEFORE_STATE_WINDOW"
        assert ledger.verify_chain().status == "VERIFIED"
        # glue не останавливал/не менял/не восстанавливал H7.5
        assert journal_snapshot(journal) == ej_before
        assert [record for record in e4_vpm.journal.all_records()
                if record["kind"] == "position_recovery_completed"] == []


# ================================================================== #
# EI-GATE-6 — REPLAY / REDELIVERY / DEDUP / RECONCILE (ТЗ §4)        #
# ================================================================== #


class TestEIGate6ReplayRedeliveryDedupReconcile:
    """Корректность доставки и повторной обработки: повторная доставка
    принятых записей; повторный вызов после успеха; replay новым
    координатором на заполненный Ledger; повторная сверка; повторная
    verify_chain; частичный сбой (Ledger принял часть, координатор
    QUARANTINED, watermark не двинут, replay исходных записей через
    СУЩЕСТВУЮЩИЙ dedup H7.4). Собственная таблица дедупликации/журнал
    повторов/механизм восстановления в Glue НЕ добавляются.
    Атомарность частичной доставки НЕ заявляется (виден частичный
    приём — честная НЕ-атомарность, ТЗ §3 п.12)."""

    def test_EIG6_repeated_delivery_no_duplicates(self, h75_corpus):
        journal = h75_corpus["journals"]["entry"]
        records = journal.all_records()
        _, ledger, coordinator = make_binding(journal)
        first = coordinator.deliver()
        _assert_reconciled_full(first, journal)
        count_after_first = ledger.audit_count()
        observed_after_first = ledger.observed_count("EXECUTION")
        chain_after_first = ledger.audit_records()
        # 1+2: повторная доставка уже принятых записей + повторный
        # вызов coordinator после успешного завершения — безопасны
        for _ in range(2):
            again = coordinator.deliver()
            assert again.state == STATE_READY
            assert again.reconcile_status == "RECONCILED"
            assert again.delivered_records == 0
            assert again.watermark_after == first.watermark_after
            assert ledger.audit_count() == count_after_first
            assert ledger.observed_count("EXECUTION") == \
                observed_after_first
            assert ledger.audit_records() == chain_after_first
        # 4+5: повторная сверка reconcile и повторная verify_chain
        direct = ledger.reconcile(journal)
        assert direct.status == "RECONCILED"
        assert direct.source_count == len(records)
        assert ledger.verify_chain().status == "VERIFIED"

    def test_EIG6_replay_new_coordinator_on_filled_ledger(
            self, h75_corpus):
        # 3: replay записей НОВЫМ координатором на уже заполненный
        # совместимый Ledger (watermark in-memory потерян — ТЗ §3);
        # dedup H7.4 не даёт ни одного дубля
        journal = h75_corpus["journals"]["fail"]
        records = journal.all_records()
        _, ledger, first = make_binding(journal)
        first_result = first.deliver()
        _assert_reconciled_full(first_result, journal)
        count_before = ledger.audit_count()
        observed_before = ledger.observed_count("EXECUTION")
        chain_before = ledger.audit_records()
        replay_coordinator = ExecutionAuditCoordinator(
            execution_journal=journal, ledger=ledger)
        assert replay_coordinator.watermark == -1
        replay = replay_coordinator.deliver()
        assert replay.state == STATE_READY
        assert replay.reconcile_status == "RECONCILED"
        assert replay.delivered_records == len(records)
        assert replay_coordinator.watermark == len(records) - 1
        assert ledger.audit_count() == count_before
        assert ledger.observed_count("EXECUTION") == observed_before
        assert ledger.audit_records() == chain_before
        assert ledger.verify_chain().status == "VERIFIED"

    def test_EIG6_partial_acceptance_then_replay_by_dedup(
            self, h75_corpus):
        # частичный сбой: Ledger успел принять часть корректных
        # записей (r0), последующая запись (FAULT FIXTURE — hash-
        # дефект КОПИИ реальной r1, record_sha256 НЕ пересчитан)
        # вызывает ошибку → coordinator QUARANTINED, watermark НЕ
        # продвинут; replay РЕАЛЬНЫХ исходных записей новым
        # координатором: dedup предотвращает дубль r0, недостающие
        # r1..r4 принимаются, reconcile успешен
        real_records = h75_corpus["journals"]["recovery"].all_records()
        assert len(real_records) == 7
        r0, r1 = real_records[0], real_records[1]
        tail = tuple(real_records[2:])
        defective_r1 = tampered_copy(
            r1, field_path=("payload", "stage4_eig6_fault_fixture"),
            value=True)  # FAULT FIXTURE (негативная копия ТЗ §5)
        defective_journal = ExecutionJournal()
        # документированный тест-механизм H7.5 (_reinject;
        # virtual_execution/tests/test_recovery.py)
        defective_journal._records.extend([r0, defective_r1, *tail])
        _, ledger, first = make_binding(defective_journal)
        with pytest.raises(al.AuditEvaluationError):
            first.deliver()
        assert first.state == STATE_QUARANTINED
        assert first.quarantine_reason is not None
        # Ledger принял РОВНО часть записей; watermark не двинут
        assert ledger.observed_count("EXECUTION") == 1
        assert first.watermark == -1
        assert first.last_reconcile_status is None
        # replay исходных РЕАЛЬНЫХ записей (исправленный источник —
        # зона H7.5) новым координатором на ТОМ ЖЕ Ledger
        real_journal = ExecutionJournal()
        real_journal._records.extend(real_records)
        second = ExecutionAuditCoordinator(execution_journal=real_journal,
                                           ledger=ledger)
        result = second.deliver()
        assert result.state == STATE_READY
        assert result.reconcile_status == "RECONCILED"
        # доставлен весь суффикс; r0 вернулся dedup no-op'ом —
        # НИ ОДНОГО дубля в chain (РОВНО одна EXECUTION-запись на факт)
        assert result.delivered_records == len(real_records)
        assert ledger.observed_count("EXECUTION") == len(real_records)
        chain = chain_execution_records(ledger)
        assert [record.record_sha256 for record in chain] == [
            record["record_sha256"] for record in real_records]
        assert ledger.verify_chain().status == "VERIFIED"
        assert result.reconcile_report.source_count == len(real_records)

    def test_EIG6_repeated_reconcile_and_verify_after_replay(
            self, h75_corpus):
        # 4+5: повторная сверка reconcile и повторная verify_chain
        # после replay не разрушают chain (реестр LEDGER-операций OD-15)
        journal = h75_corpus["journals"]["recovery"]
        _, ledger, coordinator = make_binding(journal)
        coordinator.deliver()
        baseline_count = ledger.audit_count()
        baseline_chain = ledger.audit_records()
        for _ in range(3):
            assert coordinator.deliver().reconcile_status == "RECONCILED"
            direct = ledger.reconcile(journal)
            assert direct.status == "RECONCILED"
            assert ledger.audit_count() == baseline_count
            assert ledger.audit_records() == baseline_chain
            assert ledger.verify_chain().status == "VERIFIED"


# ================================================================== #
# EI-GATE-7 — IDENTITY / DIGEST / ORDER / DETERMINISM (ТЗ §4)        #
# ================================================================== #


class TestEIGate7IdentityDigestOrderDeterminism:
    """Сохранение идентичности и целостности: verbatim-передача,
    record_index/rid/payload/record_sha256, состав AuditRecord по
    контракту H7.4, anchor-извлечение по Stage 1 (честный None),
    identity/digest существующими алгоритмами H7.4, детерминизм
    повторной обработки, порядок = порядок доставки одного EJ.
    Порядок внутри ОДНОГО ExecutionJournal — это порядок доставки;
    глобальный причинный порядок EJ↔PJ (PI-2) NOT COVERED и здесь НЕ
    утверждается."""

    def test_EIG7_verbatim_identity_fields_preserved(self, h75_corpus):
        # журналы с полным разнообразием (rid/None-rid, RESET,
        # recovery): каждый источник-факт сохранён bit-in-bit
        for name in ("entry", "reset", "void", "fail", "recovery"):
            journal = h75_corpus["journals"][name]
            records = journal.all_records()
            _, ledger, coordinator = make_binding(journal)
            coordinator.deliver()
            chain = chain_execution_records(ledger)
            assert len(chain) == len(records)
            for audit_record, source_record in zip(chain, records):
                assert audit_record.payload["record_index"] == \
                    source_record["record_index"]      # п.2
                assert audit_record.runtime_instance_id == \
                    source_record["runtime_instance_id"]  # п.3 (rid)
                assert dict(audit_record.payload["payload"]) == \
                    dict(source_record["payload"])     # п.4 (payload)
                assert audit_record.record_sha256 == \
                    source_record["record_sha256"]     # п.5
                assert audit_record.payload["kind"] == \
                    source_record["kind"]
                assert audit_record.payload["source"] == \
                    source_record["source"]
                assert audit_record.payload["event_time"] == \
                    source_record["event_time"]
                # AuditRecord.payload — РОВНО полная verbatim-запись
                assert dict(audit_record.payload) == dict(source_record)
            assert ledger.verify_chain().status == "VERIFIED"

    def test_EIG7_audit_record_contract_composition(self, h75_corpus):
        # п.6: состав AuditRecord соответствует принятому контракту
        # H7.4 — РОВНО 14 полей AUDIT_RECORD_FIELDS; run_identity —
        # конфигурация Ledger; layer РОВНО EXECUTION
        journal = h75_corpus["journals"]["reset"]
        _, ledger, coordinator = make_binding(journal)
        coordinator.deliver()
        chain = chain_execution_records(ledger)
        assert chain
        for record in chain:
            assert set(record.as_dict().keys()) == \
                set(al.AUDIT_RECORD_FIELDS)
            assert record.layer == "EXECUTION"
            assert record.audit_sha256 == record.as_dict()["audit_sha256"]
        # run_identity каждой записи — РОВНО конфигурация Ledger
        # (13-полевая AL-1 Mapping-форма, бит-в-бит)
        config_identity = dict(chain[0].run_identity)
        assert len(config_identity) == len(al.RUN_IDENTITY_FIELDS)
        for record in chain:
            assert dict(record.run_identity) == config_identity

    def test_EIG7_anchor_extraction_honest_none_and_real_anchors(
            self, h75_corpus):
        # п.7/п.8: якоря извлекаются согласно Stage 1 (закрытая
        # per-kind таблица ANCHOR_EXTRACTION); отсутствие якоря —
        # ЧЕСТНЫЙ None без выдуманных значений (None ≠ 0)
        journal = h75_corpus["journals"]["entry"]
        records = journal.all_records()
        _, ledger, coordinator = make_binding(journal)
        coordinator.deliver()
        chain = {record.record_sha256: record
                 for record in chain_execution_records(ledger)}
        assert len(chain) == len(records)
        for source_record in records:
            audit_record = chain[source_record["record_sha256"]]
            expected = al.extract_anchors(
                "EXECUTION", source_record["kind"],
                source_record["payload"])  # алгоритм H7.4 Stage 1
            actual = (audit_record.decision_sha256,
                      audit_record.event_id, audit_record.stream_epoch)
            assert actual == expected
        # конкретные факты на РЕАЛЬНЫХ записях: risk-вариант
        # order_not_created несёт верхнеуровневые якоря (decision/
        # event/epoch), стандартный вариант — только decision;
        # fill_applied — честный None по всем трём полям
        risk_records = [record for record in records
                        if record["kind"] == "order_not_created"
                        and record["payload"].get("stage") ==
                        "risk_context_position_view"]
        assert risk_records, ("risk-вариант order_not_created обязан "
                              "присутствовать в реальном журнале")
        if risk_records:
            risk = risk_records[0]
            audit = chain[risk["record_sha256"]]
            assert audit.decision_sha256 == \
                risk["payload"]["decision_sha256"]
            assert audit.event_id == risk["payload"].get("event_id")
            assert audit.stream_epoch == \
                risk["payload"].get("stream_epoch")
        standard = [record for record in records
                    if record["kind"] == "order_not_created"
                    and record["payload"].get("stage") !=
                    "risk_context_position_view"]
        assert standard, ("стандартный вариант order_not_created обязан "
                          "присутствовать в реальном журнале")
        standard_audit = chain[standard[0]["record_sha256"]]
        assert standard_audit.decision_sha256 == \
            standard[0]["payload"]["decision_sha256"]
        applied = [record for record in records
                   if record["kind"] == "fill_applied"][0]
        applied_audit = chain[applied["record_sha256"]]
        assert applied_audit.decision_sha256 is None
        assert applied_audit.event_id is None
        assert applied_audit.stream_epoch is None

    def test_EIG7_identity_digest_by_existing_h74_algorithms(
            self, h75_corpus):
        # п.9: identity/digest вычисляются СУЩЕСТВУЮЩИМИ алгоритмами
        # H7.4: recompute_source_record_sha256 (контракт ИСТОЧНИКА,
        # без проекции P-ID) и expected_layer_digest (состав источника)
        journal = h75_corpus["journals"]["reset"]
        records = journal.all_records()
        for source_record in records:
            assert al.recompute_source_record_sha256(
                "EXECUTION", dict(source_record)) == \
                source_record["record_sha256"]
        _, ledger, coordinator = make_binding(journal)
        result = coordinator.deliver()
        observed_payloads = [record.payload
                             for record in chain_execution_records(ledger)]
        assert al.expected_layer_digest("EXECUTION", observed_payloads) \
            == journal.digest()
        assert result.reconcile_report.expected_digest == journal.digest()
        assert result.reconcile_report.actual_digest == journal.digest()

    def test_EIG7_deterministic_reprocessing_identical_chains(
            self, h75_corpus):
        # п.10: повторная обработка одинакового источника даёт
        # детерминированный результат — РОВНО одинаковые audit_sha256
        # последовательности и digest chain в пределах контракта
        journal = h75_corpus["journals"]["void"]
        records = journal.all_records()
        ledger_a = fresh_v2_ledger()
        coordinator_a = ExecutionAuditCoordinator(
            execution_journal=journal, ledger=ledger_a)
        coordinator_a.deliver()
        ledger_b = fresh_v2_ledger()
        coordinator_b = ExecutionAuditCoordinator(
            execution_journal=journal, ledger=ledger_b)
        coordinator_b.deliver()
        shas_a = [record.audit_sha256
                  for record in chain_execution_records(ledger_a)]
        shas_b = [record.audit_sha256
                  for record in chain_execution_records(ledger_b)]
        assert shas_a == shas_b
        assert len(shas_a) == len(records)
        assert ledger_a.audit_digest() == ledger_b.audit_digest()
        # replay третьим координатором на ledger_a — детерминизм
        # сохраняется (дедуп no-op, chain не меняется)
        coordinator_c = ExecutionAuditCoordinator(
            execution_journal=journal, ledger=ledger_a)
        coordinator_c.deliver()
        assert [record.audit_sha256
                for record in chain_execution_records(ledger_a)] == shas_a

    def test_EIG7_delivery_order_equals_single_journal_order(
            self, h75_corpus):
        # п.11/п.12: verify_chain подтверждает целостность; порядок
        # записей = порядок доставки из ОДНОГО ExecutionJournal
        # (record_index строго 0..n-1 без пропусков; корпус
        # ЕСТЕСТВЕННО неупорядочен по kind — сортировка изменила бы
        # порядок). Глобальный порядок между РАЗНЫМИ журналами НЕ
        # утверждается (PI-2 NOT COVERED).
        journal = h75_corpus["journals"]["entry"]
        records = journal.all_records()
        kinds = [record["kind"] for record in records]
        assert kinds != sorted(kinds), (
            "корпус обязан быть естественно неупорядочен по kind — "
            "иначе проверка «нет сортировки» вырождена")
        _, ledger, coordinator = make_binding(journal)
        coordinator.deliver()
        chain = chain_execution_records(ledger)
        assert [record.audit_index for record in chain] == \
            list(range(len(records)))
        assert [record.payload["record_index"] for record in chain] == \
            [record["record_index"] for record in records]
        assert _chain_record_shas(ledger) == _source_record_shas(journal)
        assert ledger.verify_chain().status == "VERIFIED"

    def test_EIG7_negative_reorder_not_auto_corrected(self, h75_corpus):
        # ОТРИЦАТЕЛЬНЫЙ случай (ТЗ §4 EI-GATE-7): перестановка записей
        # НЕ исправляется автоматически сортировкой или скрытым
        # reorder. FAULT FIXTURE: контролируемая копия журнала с
        # обращённым порядком РЕАЛЬНЫХ записей (record_index 0..n-1
        # НЕ совпадает с позицией) — glue отказывает (GlueProtocolError,
        # structural check непрерывности), НИЧЕГО не доставляет, не
        # сортирует и не лечит; источник не изменён.
        journal = h75_corpus["journals"]["void"]
        real_records = journal.all_records()
        reversed_journal = ExecutionJournal()
        reversed_journal._records.extend(reversed(real_records))  # FAULT FIXTURE
        _, ledger, coordinator = make_binding(reversed_journal)
        with pytest.raises(GlueProtocolError) as exc_info:
            coordinator.deliver()
        assert "record_index" in str(exc_info.value)
        assert coordinator.state == STATE_QUARANTINED
        assert coordinator.watermark == -1
        # glue НИЧЕГО не доставил и не «починил» порядок
        assert ledger.observed_count("EXECUTION") == 0
        assert ledger.audit_count() == 0
        # РЕАЛЬНЫЙ источник не изменён (glue не сортировал источник)
        assert _source_record_shas(journal) == [
            record["record_sha256"] for record in real_records]
        # тот же Ledger принимает записи в ПРАВИЛЬНОМ порядке — отказ
        # был РОВНО следствием перестановки, не записей
        _, ledger_ok, coordinator_ok = make_binding(journal)
        result = coordinator_ok.deliver()
        assert result.reconcile_status == "RECONCILED"
        assert ledger_ok.verify_chain().status == "VERIFIED"


# ================================================================== #
# EI-GATE-8 — NEGATIVE / FAILURE ISOLATION / LAYER BOUNDARIES        #
# ================================================================== #


class TestEIGate8NegativeFailureIsolationLayerBoundaries:
    """Негативные сценарии и изоляция слоёв (ТЗ §4 EI-GATE-8): каждая
    ошибка ОБНАРУЖИВАЕТСЯ, координатор НЕ сообщает об успешной
    доставке, при необходимости переходит в QUARANTINED, watermark НЕ
    продвигается до подтверждённого успеха, исходный ExecutionJournal
    остаётся неизменным, glue не изменяет H7.5, не вызывает скрытых
    recovery/reset-операций; LIVE/REAL execution функций НЕТ.
    Архитектурная изоляция: H7.4 не импортирует H7.5, H7.5 не
    импортирует H7.4, единственная точка интеграции —
    execution_audit_glue, публичные API не изменены. Негативные
    данные — ТОЛЬКО контролируемые fault-fixture копии (явно
    помечены), успешные сценарии этими данными не подменяются."""

    def test_EIG8_incompatible_ledger_policy_rejected(self, h75_corpus):
        # несовместимый Ledger policy: v1-конфигурация и UNRECOVERED
        # Ledger отклоняются конструктором (fail-closed, ноль эффектов)
        journal = h75_corpus["journals"]["entry"]
        v1_ledger = al.AuditLedger(
            run_identity=make_run_identity(),
            policy=al.AuditOperationPolicy(
                audit_policy_version="ap_v1_demo",
                enabled_layers=al.V1_ENABLED_LAYERS))
        with pytest.raises(GlueCompatibilityError):
            ExecutionAuditCoordinator(execution_journal=journal,
                                      ledger=v1_ledger)
        assert v1_ledger.audit_count() == 0
        assert v1_ledger.observed_count("EXECUTION") == 0
        # UNRECOVERED Ledger (PD-13-зеркало; принятый механизм Stage 3)
        seeded = fresh_v2_ledger()
        seeded.observe("EXECUTION",
                       h75_corpus["records_by_kind"]["order_created"])
        unrecovered = al.AuditLedger(
            run_identity=make_run_identity(),
            policy=al.AuditOperationPolicy(
                audit_policy_version=eag.V2_POLICY_LABEL,
                enabled_layers=al_dicts.V2_ENABLED_LAYERS),
            journal=seeded.journal)
        assert unrecovered.recovery_status == "UNRECOVERED"
        with pytest.raises(GlueCompatibilityError):
            ExecutionAuditCoordinator(execution_journal=journal,
                                      ledger=unrecovered)

    def test_EIG8_structural_defect_quarantines_zero_effects(
            self, h75_corpus):
        # структурно некорректная запись (FAULT FIXTURE: kind КОПИИ
        # вне закрытого набора) → AuditInputError H7.4 КАК ЕСТЬ,
        # QUARANTINED, НОЛЬ записей в chain, watermark не двинут
        real_records = h75_corpus["journals"]["void"].all_records()
        defective_record = tampered_copy(
            real_records[1], field_path=("kind",),
            value="eig8_fault_fixture_kind")  # FAULT FIXTURE
        defective = ExecutionJournal()
        defective._records.extend(
            [real_records[0], defective_record, real_records[2]])
        _, ledger, coordinator = make_binding(defective)
        with pytest.raises(al.AuditInputError):
            coordinator.deliver()
        assert coordinator.state == STATE_QUARANTINED
        assert coordinator.quarantine_reason is not None
        assert ledger.audit_count() == 0
        assert ledger.observed_count("EXECUTION") == 0
        assert coordinator.watermark == -1
        assert coordinator.last_reconcile_status is None

    def test_EIG8_corrupted_digest_quarantines_with_ledger_incident(
            self, h75_corpus):
        # повреждённый digest (FAULT FIXTURE: payload-копия изменена,
        # record_sha256 НЕ пересчитан) → AuditEvaluationError,
        # QUARANTINED; LEDGER-инцидент H7.4 зафиксирован; частичный
        # приём РЕАЛЬНО виден (не-атомарность не маскируется)
        real_records = h75_corpus["journals"]["void"].all_records()
        corrupted = tampered_copy(
            real_records[1],
            field_path=("payload", "eig8_fault_fixture_tamper"),
            value=True)  # FAULT FIXTURE
        defective = ExecutionJournal()
        defective._records.extend([real_records[0], corrupted,
                                   real_records[2]])
        _, ledger, coordinator = make_binding(defective)
        with pytest.raises(al.AuditEvaluationError):
            coordinator.deliver()
        assert coordinator.state == STATE_QUARANTINED
        assert coordinator.watermark == -1
        assert ledger.observed_count("EXECUTION") == 1  # честный partial
        summary = ledger.audit_summary()
        assert summary["by_record_kind"]["LEDGER"][
            "ledger_integrity_violation"] == 1
        assert ledger.verify_chain().status == "VERIFIED"

    def test_EIG8_reconcile_mismatch_quarantines_no_false_success(
            self, h75_corpus):
        # некорректный результат reconcile (mismatch): chain заранее
        # содержит РЕАЛЬНЫЕ записи того же EJ в обращённом порядке
        # (FAULT: повреждение целостности КАНАЛА — порядок chain ≠
        # порядок record_index) → счётчики равны, digest НЕТ →
        # MISMATCH_DIGEST → GlueReconcileStatusError, QUARANTINED,
        # никакого ложного успеха; glue НЕ переставляет chain
        journal = h75_corpus["journals"]["fail"]
        records = journal.all_records()
        ledger = fresh_v2_ledger()
        ledger.observe_many("EXECUTION", tuple(reversed(records)))
        coordinator = ExecutionAuditCoordinator(
            execution_journal=journal, ledger=ledger)
        with pytest.raises(GlueReconcileStatusError) as exc_info:
            coordinator.deliver()
        assert "MISMATCH_DIGEST" in str(exc_info.value)
        assert coordinator.state == STATE_QUARANTINED
        assert "MISMATCH_DIGEST" in coordinator.quarantine_reason
        # координатор НЕ сообщает об успешной доставке
        assert coordinator.last_reconcile_status is None
        assert coordinator.watermark == -1
        # glue не «исправил» порядок chain скрытым reorder
        assert _chain_record_shas(ledger) == [
            record["record_sha256"] for record in reversed(records)]
        assert ledger.verify_chain().status == "VERIFIED"
        # исходный EJ не изменён
        assert _source_record_shas(journal) == [
            record["record_sha256"] for record in records]

    def test_EIG8_journal_read_failure_quarantines(self, h75_corpus):
        # ошибка чтения ExecutionJournal (контролируемый двойник
        # РЕАЛЬНОГО класса ТОЛЬКО для отказа чтения — принятый
        # механизм Stage 3 T09c) → исходная ошибка КАК ЕСТЬ +
        # QUARANTINED + ноль эффектов
        ledger = fresh_v2_ledger()

        class _RaisingRead(ve.ExecutionJournal):
            def all_records(self):
                raise RuntimeError("controlled source failure (eig8)")

        coordinator = ExecutionAuditCoordinator(
            execution_journal=_RaisingRead(), ledger=ledger)
        with pytest.raises(RuntimeError):
            coordinator.deliver()
        assert coordinator.state == STATE_QUARANTINED
        assert "RuntimeError" in coordinator.quarantine_reason
        assert ledger.audit_count() == 0
        assert coordinator.watermark == -1

    def test_EIG8_delivery_forbidden_after_quarantine(self, h75_corpus):
        # повторный вызов после QUARANTINED / попытка продолжить
        # доставку после quarantine → GlueStateError при КАЖДОМ
        # deliver(); состояние/причина/данные стабильны; автоматического
        # снятия карантина НЕ существует
        journal = h75_corpus["journals"]["void"]
        records = journal.all_records()
        ledger = fresh_v2_ledger()
        ledger.observe_many("EXECUTION", tuple(reversed(records)))
        coordinator = ExecutionAuditCoordinator(
            execution_journal=journal, ledger=ledger)
        with pytest.raises(GlueReconcileStatusError):
            coordinator.deliver()
        reason = coordinator.quarantine_reason
        ledger_count = ledger.audit_count()
        journal_before = journal_snapshot(journal)
        for _ in range(3):
            with pytest.raises(GlueStateError) as exc_info:
                coordinator.deliver()
            assert "QUARANTINED" in str(exc_info.value)
            assert coordinator.state == STATE_QUARANTINED
            assert coordinator.quarantine_reason == reason
            assert ledger.audit_count() == ledger_count
            assert journal_snapshot(journal) == journal_before
        # восстановление канала — ТОЛЬКО отдельное действие владельца
        # (новый экземпляр после диагностики; авто-разрешения нет)
        resumed = ExecutionAuditCoordinator(
            execution_journal=journal, ledger=ledger)
        assert resumed.state == STATE_READY
        assert resumed.quarantine_reason is None

    def test_EIG8_no_hidden_h75_mutations_by_glue(self, h75_corpus):
        # glue не изменяет H7.5 и не вызывает скрытые recovery/reset:
        # полный снимок состояния движка/VPM до связывания идентичен
        # после доставки, повторных доставок и прямой сверки
        journal = h75_corpus["journals"]["entry"]
        engine_records_before = journal_snapshot(journal)
        engine_recovery_before = h75_corpus["journals"][
            "recovery"].all_records()
        _, ledger, coordinator = make_binding(journal)
        coordinator.deliver()
        coordinator.deliver()
        ledger.reconcile(journal)
        assert journal_snapshot(journal) == engine_records_before
        assert h75_corpus["journals"]["recovery"].all_records() == \
            engine_recovery_before

    def test_EIG8_source_journal_unchanged_through_failures(
            self, h75_corpus):
        # исходный ExecutionJournal остаётся неизменным СКВОЗЬ все
        # отказы доставки (quarantine-сценарии не трогают источник)
        journal = h75_corpus["journals"]["void"]
        before = journal_snapshot(journal)
        # отказ 1: mismatch-канал (обращённый порядок в chain)
        poisoned = fresh_v2_ledger()
        poisoned.observe_many(
            "EXECUTION", tuple(reversed(journal.all_records())))
        failing = ExecutionAuditCoordinator(
            execution_journal=journal, ledger=poisoned)
        with pytest.raises(GlueReconcileStatusError):
            failing.deliver()
        # отказ 2: delivery после quarantine
        with pytest.raises(GlueStateError):
            failing.deliver()
        assert journal_snapshot(journal) == before
        # отказ 3: fault-fixture копия журнала (реальный EJ не в цепи)
        reversed_copy = ExecutionJournal()
        reversed_copy._records.extend(
            reversed(journal.all_records()))  # FAULT FIXTURE
        _, clean_ledger, failing2 = make_binding(reversed_copy)
        with pytest.raises(GlueProtocolError):
            failing2.deliver()
        assert journal_snapshot(journal) == before

    def test_EIG8_layer_isolation_single_integration_point(self):
        # H7.4 не импортирует H7.5; H7.5 не импортирует H7.4 (ED-19,
        # обоюдно; AST-гейт по ядрам пакетов, тесты не сканируются);
        # ЕДИНСТВЕННАЯ точка интеграции — execution_audit_glue (ни один
        # другой production-пакет не содержит модуля, импортирующего
        # ОБА ядра); негатив-инъекция (строковый AST) обнаруживается
        h74_dir = os.path.join(_REPO_ROOT, "audit_ledger")
        h75_dir = os.path.join(_REPO_ROOT, "virtual_execution")
        assert _scan_forbidden_imports(h74_dir, {"virtual_execution"}) == []
        assert _scan_forbidden_imports(h75_dir, {"audit_ledger"}) == []

        def _dual_import_files(package_dir):
            """Файлы пакета, в ОДНОМ модуле которых встречаются ОБА
            import-корня (audit_ledger И virtual_execution)."""
            dual = []
            for current, dirnames, filenames in os.walk(package_dir):
                dirnames[:] = [d for d in dirnames if d != "tests"]
                for filename in filenames:
                    if not filename.endswith(".py"):
                        continue
                    path = os.path.join(current, filename)
                    roots = _module_import_roots(path)
                    if {"audit_ledger", "virtual_execution"} <= roots:
                        dual.append(os.path.relpath(path, _REPO_ROOT))
            return dual

        dual_importers = {}
        production_packages = (
            "audit_ledger", "virtual_execution", "risk_gate",
            "signal_interpretation", "decision_stream", "decision_engine",
            "runtime_orchestration", "virtual_position",
            "execution_audit_glue",
        )
        for package in production_packages:
            dual = _dual_import_files(os.path.join(_REPO_ROOT, package))
            if dual:
                dual_importers[package] = dual
        assert set(dual_importers) == {"execution_audit_glue"}, \
            dual_importers
        # негатив-инъекция: гейт обнаруживает нарушение (строковый AST,
        # БЕЗ записи в дерево репозитория)
        assert _module_import_roots(
            "import virtual_execution  # violation", from_source=True) == \
            {"virtual_execution"}
        assert _module_import_roots(
            "from audit_ledger import AuditLedger  # violation",
            from_source=True) == {"audit_ledger"}
        # glue — РЕАЛЬНОЕ место встречи публичных классов обоих ядер
        journal = ve.ExecutionJournal()
        ledger = fresh_v2_ledger()
        coordinator = ExecutionAuditCoordinator(
            execution_journal=journal, ledger=ledger)
        assert isinstance(coordinator.execution_journal, ve.ExecutionJournal)
        assert isinstance(coordinator.ledger, al.AuditLedger)

    def test_EIG8_no_execution_activation_no_live_api(self):
        # нет автоматического включения исполнения и нет LIVE/REAL
        # execution-функций: (а) публичный дефолт ExecutionConfig —
        # execution_enabled=False (U-7); (б) производственные модули
        # glue — РОВНО разрешённые import-корни, НЕТ запрещённых
        # (сеть/брокеры/persistence/время/потоки), НЕТ вызовов
        # мутирующих операций H7.5 и запуска исполнения; (в) режимные
        # маркеры присутствуют; (г) негатив-инъекция обнаруживается;
        # (д) публичная поверхность glue не содержит
        # enable/start/live-операций
        probe = ve.ExecutionConfig(execution_policy_version="eig8_probe")
        assert probe.execution_enabled is False
        for module in GLUE_CORE_MODULES:
            path = os.path.join(_GLUE_ROOT, f"{module}.py")
            roots = _module_import_roots(path)
            forbidden_here = [root for root in roots
                              if root in FORBIDDEN_GLUE_IMPORTS]
            assert not forbidden_here, (module, forbidden_here)
            outside = [root for root in roots
                       if root not in ALLOWED_GLUE_IMPORTS]
            assert not outside, (module, outside)
            calls = _module_calls(path)
            forbidden_calls = sorted(
                call for call in calls if call in FORBIDDEN_GLUE_CALLS)
            assert not forbidden_calls, (module, forbidden_calls)
            with open(path, "r", encoding="utf-8") as handle:
                source = handle.read()
            assert "VIRTUAL EXECUTION" in source
            assert "NO LIVE ORDERS" in source
        poisoned_source = (
            "import socket\n"
            "import audit_ledger\n"
            "def broken(source):\n"
            "    source.engine.recover()\n"
            "    return source.append({})\n")
        roots = _module_import_roots(poisoned_source, from_source=True)
        assert "socket" in roots
        assert roots - ALLOWED_GLUE_IMPORTS
        calls = _module_calls(poisoned_source, from_source=True)
        assert "recover" in calls and "append" in calls
        # публичная поверхность glue: РОВНО протокольные имена; НЕТ
        # enable/start/live/execute-операций (проверка по границам слов:
        # delivery_layer не является live-операцией)
        public_surface = " ".join(eag.__all__)
        for forbidden_word in ("enable", "start", "live", "execute",
                               "submit", "order"):
            assert not re.search(rf"\b{forbidden_word}\b",
                                 public_surface, re.IGNORECASE), \
                forbidden_word
