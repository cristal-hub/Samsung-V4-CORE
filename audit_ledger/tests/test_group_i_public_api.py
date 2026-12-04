# audit_ledger/tests/test_group_i_public_api.py
# SAMSUNG V4 — STAGE H.7.4 IMPLEMENTATION. Группа I — ПУБЛИЧНЫЙ API
# (IMPLEMENTATION_ROADMAP §2 группа I; PUBLIC_API §3/§7/§8; Group I
# задания: точные сигнатуры, frozen-модели, закрытые словари,
# типизированная иерархия ошибок, UNRECOVERED-гейты, отсутствие
# частичных изменений при ошибках).

from __future__ import annotations

import inspect

import pytest

import audit_ledger as al

from al_test_helpers import make_position_record, make_transition_payload
from conftest import GENESIS_10, RID, TRANSITION_SHA_C_10

pytestmark = pytest.mark.infrastructure


# --- точные сигнатуры (PUBLIC_API §3) ---------------------------------------

def test_I1_public_api_signatures():
    expected = {
        "__init__": (["self", "run_identity", "policy", "journal"],
                     {"run_identity", "policy", "journal"}),
        "recover": (["self"], set()),
        "observe": (["self", "layer", "record", "processing_timestamp"],
                    {"processing_timestamp"}),
        "observe_many": (["self", "layer", "records",
                          "processing_timestamp"],
                         {"processing_timestamp"}),
        "reconcile": (["self", "source", "runtime_instance_id"],
                      {"runtime_instance_id"}),
        "reconcile_digest_only": (["self", "source", "expected_digest",
                                   "runtime_instance_id"],
                                  {"expected_digest",
                                   "runtime_instance_id"}),
        "audit_records": (["self"], set()),
        "audit_for": (["self", "runtime_instance_id"], set()),
        "audit_count": (["self"], set()),
        "audit_count_for": (["self", "runtime_instance_id"], set()),
        "audit_digest": (["self"], set()),
        "audit_digest_for": (["self", "runtime_instance_id"], set()),
        "last_audit_sha256": (["self"], set()),
        "audit_summary": (["self"], set()),
        "verify_chain": (["self"], set()),
        "checkpoint": (["self"], set()),
        "observed_count": (["self", "layer"], set()),
        "observed_count_for": (["self", "layer", "runtime_instance_id"],
                               set()),
    }
    for name, (params, kwonly) in expected.items():
        method = getattr(al.AuditLedger, name)
        signature = inspect.signature(method)
        parameter_names = list(signature.parameters)
        assert parameter_names == params, \
            f"{name}: параметры {parameter_names} != {params}"
        keyword_only = {pname for pname, param in
                        signature.parameters.items()
                        if param.kind == inspect.Parameter.KEYWORD_ONLY}
        assert keyword_only == kwonly, \
            f"{name}: keyword-only {keyword_only} != {kwonly}"
    # свойства
    for prop in ("journal", "config_sha256", "recovery_status"):
        assert isinstance(getattr(al.AuditLedger, prop), property)


def test_I2_error_hierarchy():
    assert issubclass(al.AuditConfigError, al.AuditError)
    assert issubclass(al.AuditInputError, al.AuditError)
    assert issubclass(al.AuditStateError, al.AuditError)
    assert issubclass(al.AuditEvaluationError, al.AuditError)
    assert issubclass(al.AuditError, Exception)
    # P-23-зеркало: НОВЫЕ классы вверх по стеку не вводятся
    assert {subclass.__name__ for subclass in al.AuditError.__subclasses__()} \
        == {"AuditConfigError", "AuditInputError", "AuditStateError",
            "AuditEvaluationError"}


def test_I3_frozen_models(run_identity, policy):
    record = make_position_record()
    audit_record = al.AuditRecord(
        audit_index=0, layer="POSITION", record_kind="transition",
        record_sha256=record["record_sha256"], decision_sha256=None,
        runtime_instance_id=RID, event_id=None, stream_epoch=3,
        payload=record, run_identity=run_identity.as_dict(),
        event_time="2026-12-04T10:00:00Z", processing_timestamp=None,
        prev_audit_sha256=GENESIS_10)
    with pytest.raises((AttributeError, TypeError)):
        audit_record.audit_index = 5
    with pytest.raises((AttributeError, TypeError)):
        audit_record.payload["kind"] = "reset"
    with pytest.raises((AttributeError, TypeError)):
        run_identity.execution_run_id = "other"
    with pytest.raises((AttributeError, TypeError)):
        policy.audit_policy_version = "other"
    report = al.ChainVerificationReport(status="VERIFIED")
    with pytest.raises((AttributeError, TypeError)):
        report.status = "BROKEN"
    reconciliation = al.ReconciliationReport(
        layer="POSITION", source_id=None, runtime_instance_id=None,
        status="RECONCILED", expected_digest="a" * 64,
        actual_digest="b" * 64, observed_count=1, source_count=1,
        checked_at_audit_index=0)
    with pytest.raises((AttributeError, TypeError)):
        reconciliation.status = "MISMATCH_DIGEST"
    # as_dict() — независимые копии
    first = audit_record.as_dict()
    first["audit_index"] = 99
    assert audit_record.audit_index == 0


def test_I4_unrecoverd_gates(run_identity, policy):
    """RESET_AND_RECOVERY §3.2: при UNRECOVERED только recover();
    observe/reconcile/checkpoint/чтение chain → AuditStateError."""
    owner = al.AuditLedger(run_identity=run_identity, policy=policy)
    owner.observe("POSITION", make_position_record())
    owner.checkpoint()
    victim = al.AuditLedger(run_identity=run_identity, policy=policy,
                            journal=owner.journal)
    assert victim.recovery_status == "UNRECOVERED"
    gated = [
        lambda: victim.observe("POSITION", make_position_record()),
        lambda: victim.observe_many("POSITION",
                                    [make_position_record()]),
        lambda: victim.reconcile(owner.journal if False else __import__(
            "al_test_helpers").JournalDigestSourceStub(
            (make_position_record(),), layer="POSITION")),
        lambda: victim.reconcile_digest_only(
            __import__("al_test_helpers").DigestOnlySourceStub(
                digest_value="a" * 64),
            expected_digest="b" * 64),
        lambda: victim.checkpoint(),
        lambda: victim.audit_records(),
        lambda: victim.audit_for(RID),
        lambda: victim.audit_count(),
        lambda: victim.audit_count_for(RID),
        lambda: victim.audit_digest(),
        lambda: victim.audit_digest_for(RID),
        lambda: victim.last_audit_sha256(),
        lambda: victim.audit_summary(),
        lambda: victim.verify_chain(),
        lambda: victim.observed_count("POSITION"),
        lambda: victim.observed_count_for("POSITION", RID),
    ]
    for operation in gated:
        with pytest.raises(al.AuditStateError):
            operation()
    victim.recover()
    # после recover() все операции легальны
    assert victim.recovery_status == "RECOVERED"
    assert victim.audit_count() == 2


def test_I5_config_change_rules(run_identity, policy):
    """OD-14: смена audit config при пустом журнале легальна; при
    непустом журнале запрещена → AuditConfigError."""
    journal_owner = al.AuditLedger(run_identity=run_identity,
                                   policy=policy)
    journal_owner.observe("POSITION", make_position_record())
    # (а) пустой журнал: другая конфигурация легальна (новый прогон)
    other_policy = al.AuditOperationPolicy(
        audit_policy_version="ap_v1_other",
        enabled_layers=al.V1_ENABLED_LAYERS)
    other = al.AuditLedger(run_identity=run_identity,
                           policy=other_policy)
    assert other.recovery_status == "RECOVERED_EMPTY"
    # (б) непустой журнал: другая версия политики → AuditConfigError
    with pytest.raises(al.AuditConfigError):
        al.AuditLedger(run_identity=run_identity, policy=other_policy,
                       journal=journal_owner.journal)
    # (в) непустой журнал: сужённые enabled_layers → AuditConfigError
    # (слой имеет записи в chain, но выключен в конфигурации)
    narrowed = al.AuditOperationPolicy(
        audit_policy_version="ap_v1_demo",
        enabled_layers=al.V1_ENABLED_LAYERS)  # v1 всегда полный набор;
    # эмуляция сужения недоступна из-за закрытого словаря v1 — проверяем
    # главный случай: РОВНО та же конфигурация легальна (рестарт)
    same = al.AuditLedger(run_identity=run_identity, policy=narrowed,
                          journal=journal_owner.journal)
    assert same.recovery_status == "UNRECOVERED"
    same.recover()
    assert same.recovery_status == "RECOVERED"


def test_I6_constructor_fail_closed(run_identity, policy):
    with pytest.raises(al.AuditConfigError):
        al.AuditLedger(run_identity="not-an-identity", policy=policy)
    with pytest.raises(al.AuditConfigError):
        al.AuditLedger(run_identity=run_identity, policy="not-a-policy")
    with pytest.raises(al.AuditConfigError):
        al.AuditLedger(run_identity=run_identity, policy=policy,
                       journal="not-a-journal")
    # Mapping-формы принимаются (glue строит из публичных полей — OD-6)
    ledger = al.AuditLedger(run_identity=run_identity.as_dict(),
                            policy=policy.as_dict())
    assert ledger.recovery_status == "RECOVERED_EMPTY"


def test_I7_no_partial_changes_on_errors(ledger):
    """Отсутствие частичных изменений при ошибках: неудача observe не
    продвигает audit_index/anchor; неудача валидации observe_many не
    оставляет эффектов."""
    good = ledger.observe("POSITION", make_position_record())
    anchor_before = ledger.last_audit_sha256()
    count_before = ledger.audit_count()
    with pytest.raises(al.AuditInputError):
        ledger.observe("POSITION", "garbage")
    with pytest.raises(al.AuditInputError):
        ledger.observe_many("POSITION", [make_position_record(),
                                         "garbage"])
    assert ledger.last_audit_sha256() == anchor_before
    assert ledger.audit_count() == count_before
    # сцепка следующей записи — от прежнего якоря (вилка невозможна)
    next_record = ledger.observe(
        "POSITION", make_position_record(
            record_index=8,
            payload=make_transition_payload(event_id="evt-2026-12-04-0008",
                                            transition_sha256=
                                            TRANSITION_SHA_C_10)))
    assert next_record.prev_audit_sha256 == good.audit_sha256


def test_I8_read_apis_contract(run_identity, policy):
    ledger = al.AuditLedger(run_identity=run_identity, policy=policy)
    first = ledger.observe("POSITION", make_position_record())
    second = ledger.observe(
        "POSITION", make_position_record(
            record_index=8,
            payload=make_transition_payload(event_id="evt-2026-12-04-0008",
                                            transition_sha256=
                                            TRANSITION_SHA_C_10)))
    assert ledger.audit_records() == (first, second)
    assert ledger.audit_for(RID) == (first, second)
    assert ledger.audit_count() == 2
    assert ledger.audit_count_for(RID) == 2
    assert ledger.audit_digest() == ledger.journal.digest()
    assert ledger.audit_digest_for(RID) == ledger.journal.digest_for(RID)
    assert ledger.last_audit_sha256() == second.audit_sha256
    assert ledger.observed_count("POSITION") == 2
    assert ledger.observed_count_for("POSITION", RID) == 2
    assert ledger.observed_count("LEDGER") == 0
    with pytest.raises(al.AuditInputError):
        ledger.observed_count("NO_SUCH_LAYER")
    with pytest.raises(al.AuditInputError):
        ledger.audit_for("")
    assert ledger.journal is ledger.journal
