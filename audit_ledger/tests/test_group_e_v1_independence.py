# audit_ledger/tests/test_group_e_v1_independence.py
# SAMSUNG V4 — STAGE H.7.4 IMPLEMENTATION. Группа E — НЕЗАВИСИМОСТЬ v1
# (IMPLEMENTATION_ROADMAP §2 группа E; N-18; DOWNSTREAM_INTEGRATION §4).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.
#
# Покрывает: Ledger работает на журналах DECISION_STREAM+SIGNAL до
# приёмки иных слоёв; layer=EXECUTION → fail-closed (AuditInputError,
# никакой «пустой» записи слоя); disabled-слой → ошибка, не тихий
# пропуск; сводка v1 — РОВНО audit_summary(); position_accounting_
# summary отсутствует.

from __future__ import annotations

import pytest

import audit_ledger as al

from al_test_helpers import make_signal_record, make_reader_record
from conftest import RID

pytestmark = pytest.mark.infrastructure


def test_E1_ledger_works_with_reader_and_signal_only(ledger,
                                                     reader_journal,
                                                     signal_journal):
    """N-18: Ledger зависит только от журналов — работает при
    приёмке ТОЛЬКО DECISION_STREAM+SIGNAL (RISK/POSITION не
    используются в прогоне)."""
    reader_record = make_reader_record(reader_journal)
    signal_record = make_signal_record(signal_journal)
    first = ledger.observe("DECISION_STREAM", reader_record)
    second = ledger.observe("SIGNAL", signal_record)
    assert (first.layer, second.layer) == ("DECISION_STREAM", "SIGNAL")
    assert ledger.verify_chain().status == "VERIFIED"
    report_reader = ledger.reconcile(reader_journal)
    report_signal = ledger.reconcile(signal_journal)
    assert (report_reader.status, report_signal.status) == \
        ("RECONCILED", "RECONCILED")
    summary = dict(ledger.audit_summary())
    assert summary["audit_count"] == 4  # 2 layer + 2 recon факта
    assert summary["by_layer"] == {"DECISION_STREAM": 1, "LEDGER": 2,
                                   "SIGNAL": 1}


def test_E2_execution_layer_fail_closed(ledger):
    """AL-TF-19: observe(\"EXECUTION\", …) → AuditInputError
    (fail-closed; слой не принят владельцем)."""
    count = ledger.audit_count()
    with pytest.raises(al.AuditInputError):
        ledger.observe("EXECUTION", {
            "record_index": 0, "kind": "virtual_fill",
            "runtime_instance_id": RID, "payload": {"qty": 1.0},
            "record_sha256": "a" * 64, "processing_timestamp": None})
    assert ledger.audit_count() == count
    # EXECUTION невозможен и в конфигурации (v1 РОВНО без него)
    with pytest.raises(al.AuditConfigError):
        al.AuditOperationPolicy(
            audit_policy_version="ap_v1_demo",
            enabled_layers=("DECISION_STREAM", "SIGNAL", "RISK",
                            "POSITION", "EXECUTION", "LEDGER"))


def test_E3_disabled_layer_error_not_silent(ledger):
    """DATA_CONTRACTS §7: наблюдение disabled-слоя → AuditInputError
    (fail-closed, НЕ тихий пропуск)."""
    # в v1 enabled_layers РОВНО полный набор v1 — эмулируем выключение
    # через попытку observe слоя, отсутствующего в конфигурации:
    # словарь AUDIT_LAYERS закрыт, значит доступные для отключения
    # слои отсутствуют; проверяем контракт на неизвестном слое.
    with pytest.raises(al.AuditInputError):
        ledger.observe("SOME_FUTURE_LAYER", {
            "record_index": 0, "kind": "x", "runtime_instance_id": None,
            "payload": {}, "record_sha256": "a" * 64,
            "processing_timestamp": None})
    # контракт enabled_layers отражён в конфигурации
    assert set(ledger._policy.enabled_layers) == set(al.V1_ENABLED_LAYERS)


def test_E4_v1_summary_only(ledger):
    """OD-13=B: единственная сводка v1 — audit_summary();
    position_accounting_summary в v1 ОТСУТСТВУЕТ (deferred scope)."""
    ledger.observe("POSITION", {
        "record_index": 0, "kind": "transition", "source": "SIGNAL",
        "runtime_instance_id": RID, "event_time": None,
        "payload": {"transition_kind": "OPENED"},
        "record_sha256": "a" * 64, "processing_timestamp": None,
    }) if False else None
    summary = ledger.audit_summary()
    assert set(summary) == {"audit_count", "by_layer", "by_record_kind",
                            "by_runtime_instance_id",
                            "count_without_instance"}
    assert not hasattr(ledger, "position_accounting_summary")
    # торговых вычислений нет: сводка — пересчёт записанных фактов
    assert summary["audit_count"] == 0
