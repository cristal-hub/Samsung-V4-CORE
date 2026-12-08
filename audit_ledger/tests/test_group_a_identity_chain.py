# audit_ledger/tests/test_group_a_identity_chain.py
# SAMSUNG V4 — STAGE H.7.4 IMPLEMENTATION. Группа A — CHAIN
# (tamper-evident) и P-ID (IMPLEMENTATION_ROADMAP §2 группа A;
# HASH_CHAIN §2–§5; AUDIT_RECORD_MODEL §3/§3.4/§10 — ОБЯЗАТЕЛЬНЫЙ
# тест-набор числовых примеров PHASE 1.3).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.
#
# Покрывает: закрытые словари; RunIdentity (AL-1); AuditOperationPolicy
# (AL-5); правило P-ID и числовые примеры §10 (position_id PD-1,
# run_identity_sha256 AL-1, transition_sha256 PD-19, record_sha256(R)
# источника, audit_sha256 A/replay/B1/B2/C, genesis OD-2, op_id
# Сценариев §7); genesis-детерминизм; сцепка prev/audit; вилка chain
# невозможна; tamper-evidence (frozen); AuditRecord-валидация;
# verify_chain BROKEN по каждой причине CHAIN_VIOLATION_REASONS.

from __future__ import annotations

import json as _json

import pytest

import audit_ledger as al
import audit_ledger.journal as al_journal
from validators.canonical import canonical_sha256
from validators.immutability import jsonable_copy

from al_test_helpers import (
    AuditableJournalView,
    make_position_record,
    make_transition_payload,
    rehash_audit_only,
    rehashed_journal_record,
)
from conftest import (
    AUDIT_SHA_A_10,
    AUDIT_SHA_B2_10,
    AUDIT_SHA_C_10,
    DEF_SHA_10,
    GENESIS_10,
    POSITION_ID_10,
    PREV_11_10,
    PROFILE_HASH_10,
    RECORD_SHA_10,
    RECORD_SHA_B2_10,
    RECORD_SHA_C_10,
    RID,
    RUN_ID,
    RUN_IDENTITY_SHA_10,
    SCENARIO1_RECORD_SHA,
    SCENARIO2_3_OP_ID_CHECKPOINT,
    SCENARIO2_OP_ID_MISMATCH,
    TRANSITION_SHA_10,
    TRANSITION_SHA_C_10,
)

pytestmark = pytest.mark.infrastructure


# --- 1. закрытые словари (DATA_CONTRACTS §8) -------------------------------

def test_A1_closed_dictionaries_exact_values():
    assert al.AUDIT_LAYERS == ("DECISION_STREAM", "SIGNAL", "RISK",
                               "POSITION", "EXECUTION", "LEDGER")
    # STAGE 1 (OI-2, EI-1): EXECUTION добавлен пятым элементом
    # SOURCE_LAYERS; порядок принятых слоёв сохранён.
    assert al.SOURCE_LAYERS == ("DECISION_STREAM", "SIGNAL", "RISK",
                                "POSITION", "EXECUTION")
    assert al.DIGEST_ONLY_SOURCES == ("DECISION_JOURNAL",)
    assert al.LEDGER_RECORD_KINDS == (
        "ledger_reconciliation", "ledger_digest_mismatch",
        "ledger_completeness_violation", "ledger_integrity_violation",
        "ledger_chain_checkpoint")
    assert al.AUDIT_JOURNAL_SOURCES == ("LEDGER",)
    assert al.RECONCILIATION_STATUSES == (
        "RECONCILED", "MISMATCH_DIGEST", "MISMATCH_COUNT",
        "SOURCE_UNAVAILABLE")
    assert al.CHAIN_VIOLATION_REASONS == (
        "PREV_LINK_MISMATCH", "AUDIT_SHA_MISMATCH", "INDEX_DISCONTINUITY",
        "RUN_IDENTITY_MISMATCH", "GENESIS_MISMATCH")
    assert al.AUDIT_INTEGRITY_VIOLATION_REASONS == (
        "LAYER_RECORD_SHA_MISMATCH", "STRUCTURAL_VALIDATION_FAILED",
        "DUPLICATE_CONFLICT", "JOURNAL_DEFECT", "SOURCE_UNAVAILABLE")
    assert al.GENESIS_MARKER == "AUDIT_CHAIN_GENESIS"
    assert al.LEDGER_OP_MARKER == "AUDIT_LEDGER_OPERATION"
    assert al.V1_ENABLED_LAYERS == ("DECISION_STREAM", "SIGNAL", "RISK",
                                    "POSITION", "LEDGER")


def test_A2_per_layer_kinds_mirror_accepted_journals():
    assert al.layer_record_kinds("DECISION_STREAM") == (
        "decision", "reset", "suspension", "delivery_failure",
        "cadence_not_selected", "suspension_observation",
        "reader_evaluation_error")
    assert al.layer_record_kinds("SIGNAL") == (
        "signal", "reset", "reset_repeat",
        "interpreter_evaluation_error")
    assert al.layer_record_kinds("RISK") == (
        "verdict", "risk_gate_integrity_violation", "reset",
        "reset_repeat", "risk_gate_evaluation_error")
    assert al.layer_record_kinds("POSITION") == (
        "transition", "advance_confirmation", "position_data_violation",
        "position_evaluation_error", "position_reset_observation",
        "protocol_violation", "position_recovery_completed")
    assert al.layer_record_kinds("LEDGER") == al.LEDGER_RECORD_KINDS
    # STAGE 1 (OI-2, EI-3): kind-набор EXECUTION заполнен РОВНО 11 kind
    # из EXECUTION_RECORD_KINDS (virtual_execution/dictionaries.py)
    # дословно; побитовому равенству с H7.5 посвящён отдельный тест
    # test_group_j_execution_schema.py::test_J2.
    assert al.layer_record_kinds("EXECUTION") == (
        "order_created", "fill_created", "fill_applied",
        "order_cancelled", "reset_cancelled", "recovery_ack",
        "order_not_created", "fill_voided", "execution_blocked",
        "execution_protocol_violation", "execution_evaluation_error")


# --- 2. RunIdentity (AL-1; PHASE 1.3 §10 fixture) ---------------------------

def test_A3_run_identity_sha256_computed_and_verified(run_identity):
    assert run_identity.run_identity_sha256 == RUN_IDENTITY_SHA_10
    mapping = run_identity.as_dict()
    assert set(mapping) == set(al.RUN_IDENTITY_FIELDS)
    assert len(mapping) == 13
    assert al.RunIdentity.from_mapping(mapping) == run_identity


def test_A4_run_identity_sha256_wrong_value_fail_closed():
    kwargs = dict(
        execution_run_id="run_other_demo", strategy_id="audit_demo_strategy",
        strategy_version="1.0.0", definition_sha256=DEF_SHA_10,
        profile_id="audit_demo_profile", profile_version="1.0.0",
        profile_hash="4" * 64, config_hash="0" * 64,
        passport_sha256="1" * 64, block_catalog_sha256="2" * 64,
        assembler_version="1.0.0", data_source_id="demo")
    correct = canonical_sha256(dict(kwargs))
    with pytest.raises(al.AuditConfigError):
        al.RunIdentity(**kwargs, run_identity_sha256="f" * 64)
    obj = al.RunIdentity(**kwargs, run_identity_sha256=correct)
    assert obj.run_identity_sha256 == correct


def test_A5_run_identity_field_validation_fail_closed():
    base = dict(
        execution_run_id=RUN_ID, strategy_id="audit_demo_strategy",
        strategy_version="1.0.0", definition_sha256=DEF_SHA_10,
        profile_id="audit_demo_profile", profile_version="1.0.0",
        profile_hash="a" * 64, config_hash="b" * 64,
        passport_sha256="c" * 64, block_catalog_sha256="d" * 64,
        assembler_version="1.0.0", data_source_id="demo")
    bad_cases = [
        dict(base, execution_run_id="Run_Id"),        # не snake_case
        dict(base, strategy_version="1.0"),           # не semver
        dict(base, definition_sha256="xyz"),          # не hex64
        dict(base, data_source_id=""),                # пустой
        dict(base, profile_version="1.0.0-beta"),     # не строгий semver
        dict(base, assembler_version="1"),            # не semver
    ]
    for kwargs in bad_cases:
        with pytest.raises(al.AuditConfigError):
            al.RunIdentity(**kwargs)


def test_A6_run_identity_mapping_composition_closed():
    base = dict(
        execution_run_id=RUN_ID, strategy_id="strategy_x",
        strategy_version="1.0.0", definition_sha256=DEF_SHA_10,
        profile_id="profile_x", profile_version="1.0.0",
        profile_hash="a" * 64, config_hash="b" * 64,
        passport_sha256="c" * 64, block_catalog_sha256="d" * 64,
        assembler_version="1.0.0", data_source_id="demo",
        run_identity_sha256="e" * 64)
    missing = {k: v for k, v in base.items() if k != "config_hash"}
    with pytest.raises(al.AuditConfigError):
        al.validate_run_identity_mapping(missing)
    extra = dict(base, created_at_utc="2026-12-04T00:00:00Z")
    with pytest.raises(al.AuditConfigError):
        al.validate_run_identity_mapping(extra)


# --- 3. AuditOperationPolicy (AL-5; v1 РОВНО) -------------------------------

def test_A7_policy_v1_rules(policy, run_identity):
    assert policy.audit_config_sha256 == canonical_sha256({
        "audit_policy_version": "ap_v1_demo",
        "enabled_layers": ["DECISION_STREAM", "SIGNAL", "RISK",
                           "POSITION", "LEDGER"],
        "verify_layer_record_sha256": True,
    })
    ledger = al.AuditLedger(run_identity=run_identity, policy=policy)
    assert ledger.config_sha256 == policy.audit_config_sha256
    # canonical order normalization: другой порядок кортежа — тот же хеш
    reordered = al.AuditOperationPolicy(
        audit_policy_version="ap_v1_demo",
        enabled_layers=("LEDGER", "POSITION", "RISK", "SIGNAL",
                        "DECISION_STREAM"))
    assert reordered.audit_config_sha256 == policy.audit_config_sha256


def test_A8_policy_invalid_config_fail_closed():
    with pytest.raises(al.AuditConfigError):
        al.AuditOperationPolicy(audit_policy_version="",
                                enabled_layers=al.V1_ENABLED_LAYERS)
    with pytest.raises(al.AuditConfigError):
        al.AuditOperationPolicy(
            audit_policy_version="ap_v1_demo",
            enabled_layers=("DECISION_STREAM", "SIGNAL", "RISK",
                            "POSITION", "LEDGER", "EXECUTION"))
    with pytest.raises(al.AuditConfigError):
        al.AuditOperationPolicy(audit_policy_version="ap_v1_demo",
                                enabled_layers=("DECISION_STREAM",))
    with pytest.raises(al.AuditConfigError):
        al.AuditOperationPolicy(audit_policy_version="ap_v1_demo",
                                enabled_layers=al.V1_ENABLED_LAYERS,
                                verify_layer_record_sha256=False)
    with pytest.raises(al.AuditConfigError):
        al.AuditOperationPolicy(audit_policy_version="ap_v1_demo",
                                enabled_layers=("NO_SUCH_LAYER", "RISK",
                                                "POSITION", "SIGNAL",
                                                "LEDGER"))
    with pytest.raises(al.AuditConfigError):
        al.AuditOperationPolicy(audit_policy_version="ap_v1_demo",
                                enabled_layers=al.V1_ENABLED_LAYERS
                                + al.V1_ENABLED_LAYERS)


# --- 4. правило P-ID и числовые примеры §10 (ОБЯЗАТЕЛЬНЫЙ набор) ----------

RUN_IDENTITY_10_KWARGS = dict(
    execution_run_id=RUN_ID,
    strategy_id="audit_demo_strategy",
    strategy_version="1.0.0",
    definition_sha256=DEF_SHA_10,
    profile_id="audit_demo_profile",
    profile_version="1.0.0",
    profile_hash=PROFILE_HASH_10,
    config_hash=("1697ac1ed79eb9afebd3580d77b02a575cfb49ca3cc1d5477358727db"
                 "a65d666"),
    passport_sha256=("852b84f54f192f750fa49b9f6bcb2dbfac1f72e78efa8fcd05105"
                     "cea11a3594b"),
    block_catalog_sha256=("ad60ae59610486df07fd33799e446de39d8e6e0c767e6d4f"
                          "e5418dd008f955e6"),
    assembler_version="1.0.0",
    data_source_id="demo_dataset_h74",
)


def _section10_audit_record(*, payload=None, record=None,
                            processing_timestamp="2026-12-04T10:00:06Z",
                            event_id="evt-2026-12-04-0007",
                            audit_index=12,
                            prev=PREV_11_10,
                            record_sha256=RECORD_SHA_10,
                            run_identity_sha256=RUN_IDENTITY_SHA_10):
    layer_record = dict(record) if record is not None \
        else make_position_record(payload=payload)
    run_identity = al.RunIdentity(
        run_identity_sha256=run_identity_sha256,
        **RUN_IDENTITY_10_KWARGS)
    return al.AuditRecord(
        audit_index=audit_index,
        layer="POSITION",
        record_kind="transition",
        record_sha256=record_sha256,
        decision_sha256=DECISION_SHA_10,
        runtime_instance_id=RID,
        event_id=event_id,
        stream_epoch=3,
        payload=layer_record,
        run_identity=run_identity.as_dict(),
        event_time="2026-12-04T10:00:00Z",
        processing_timestamp=processing_timestamp,
        prev_audit_sha256=prev,
    )


def test_A9_position_id_PD1_vector():
    """PHASE 1.3 №1: position_id РОВНО по формуле PD-1 [ФАКТ
    virtual_position/canonical.py position_id_from] из НЕИЗМЕНЁННЫХ
    identity-полей примера."""
    payload = make_transition_payload()
    assert payload["position_id"] == POSITION_ID_10
    assert canonical_sha256({
        "runtime_instance_id": RID,
        "execution_run_id": RUN_ID,
        "instrument_id": "DEMO_FUT",
        "definition_sha256": DEF_SHA_10,
        "profile_hash": PROFILE_HASH_10,
        "stream_epoch": 3,
        "position_seq": 1,
    }) == POSITION_ID_10


def test_A10_transition_sha256_PD19_vector():
    payload = make_transition_payload()
    identity_fields = tuple(name for name in payload
                            if name not in ("transition_sha256",
                                            "processing_timestamp"))
    assert canonical_sha256(
        {name: payload[name] for name in identity_fields}) \
        == TRANSITION_SHA_10


def test_A11_record_sha256_source_contract_vector():
    """PHASE 1.3 §10: record_sha256(R) — контрактная композиция
    ИСТОЧНИКА (6-полевая; payload VERBATIM; P-ID НЕ применялся)."""
    record = make_position_record()
    assert record["record_sha256"] == RECORD_SHA_10
    assert al.recompute_source_record_sha256("POSITION", record) \
        == RECORD_SHA_10
    # негативный кейс: применённая к слой-проверке проекция P-ID дала бы
    # ИНОЙ хеш — граница семейств хешей (AUDIT_RECORD_MODEL §3.3)
    projected_variant = al.project_identity(jsonable_copy({
        "record_index": 7, "kind": "transition", "source": "SIGNAL",
        "runtime_instance_id": RID,
        "event_time": "2026-12-04T10:00:00Z",
        "payload": make_transition_payload()}))
    assert canonical_sha256(projected_variant) != RECORD_SHA_10


def test_A12_audit_sha256_example_A_vector(run_identity):
    """PHASE 1.3 §10: audit_sha256(A) при audit_index=12 и
    prev=audit_sha256 записи №11 (входные якоря примера)."""
    record = _section10_audit_record(
        run_identity_sha256=run_identity.run_identity_sha256)
    assert record.audit_sha256 == AUDIT_SHA_A_10


def test_A13_example_A_replay_ledger_timestamp_neutral(run_identity):
    """Пример A: разные processing_timestamp уровня Ledger → РОВНО тот
    же audit_sha256 (метки вне источник-identity; P-ID)."""
    first = _section10_audit_record(
        run_identity_sha256=run_identity.run_identity_sha256,
        processing_timestamp="2026-12-04T10:00:06Z")
    second = _section10_audit_record(
        run_identity_sha256=run_identity.run_identity_sha256,
        processing_timestamp="2026-12-05T09:30:00Z")
    assert first.audit_sha256 == second.audit_sha256 == AUDIT_SHA_A_10
    # обе исходные метки сохранены в доказательных payload (evidence)
    assert first.processing_timestamp == "2026-12-04T10:00:06Z"
    assert second.processing_timestamp == "2026-12-05T09:30:00Z"


def test_A14_example_B1_journal_record_label_neutral(run_identity):
    """Пример B1: метка уровня ЗАПИСИ ЖУРНАЛА СЛОЯ (вне 6-полевой
    композиции источника) + метка уровня Ledger → тот же
    source record_sha256 и тот же audit_sha256; в проекции — 0
    вхождений ключа (при 3 вхождениях в доказательной записи)."""
    payload = make_transition_payload()
    b1_record = make_position_record(payload=payload)
    b1_record["processing_timestamp"] = "2026-12-04T11:59:59Z"
    assert b1_record["record_sha256"] == RECORD_SHA_10
    b1 = _section10_audit_record(
        record=b1_record,
        run_identity_sha256=run_identity.run_identity_sha256,
        processing_timestamp="2026-12-06T08:00:00Z")
    assert b1.audit_sha256 == AUDIT_SHA_A_10
    evidence = jsonable_copy(b1.as_dict())
    evidence_keys = [key for key in _iter_keys(evidence)
                     if key == "processing_timestamp"]
    assert len(evidence_keys) == 3  # Ledger + запись журнала + переход
    projected = al.project_identity(evidence)
    assert len([key for key in _iter_keys(projected)
                if key == "processing_timestamp"]) == 0
    canonical = _json.dumps(projected, sort_keys=True,
                            separators=(",", ":"), ensure_ascii=True)
    assert "processing_timestamp" not in canonical


def _iter_keys(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from _iter_keys(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _iter_keys(item)


def test_A15_example_B2_transition_label_inside_source_identity(
        run_identity):
    """Пример B2: метка уровня ПЕРЕХОДА (POSITION) покрыта source
    record_sha256 — record_sha256 и audit_sha256 ЧЕСТНО меняются
    (H7.4 сохраняет различие; identity СОБЫТИЯ transition_sha256 не
    меняется — метка вне TRANSITION_IDENTITY_FIELDS)."""
    payload_b2 = make_transition_payload(
        processing_timestamp="2026-12-04T10:59:59Z")
    assert payload_b2["transition_sha256"] == TRANSITION_SHA_10
    record_b2 = make_position_record(payload=payload_b2)
    assert record_b2["record_sha256"] == RECORD_SHA_B2_10
    b2 = _section10_audit_record(
        payload=payload_b2,
        record_sha256=RECORD_SHA_B2_10,
        run_identity_sha256=run_identity.run_identity_sha256)
    assert b2.audit_sha256 == AUDIT_SHA_B2_10


def test_A16_example_C_identity_field_change(run_identity):
    """Пример C: изменено настоящее идентификационное поле (event_id)
    → иные transition_sha256/record_sha256/audit_sha256."""
    payload_c = make_transition_payload(
        event_id="evt-2026-12-04-9999",
        transition_sha256=TRANSITION_SHA_C_10)
    identity_fields = tuple(name for name in payload_c
                            if name not in ("transition_sha256",
                                            "processing_timestamp"))
    assert canonical_sha256(
        {name: payload_c[name] for name in identity_fields}) \
        == TRANSITION_SHA_C_10
    record_c = make_position_record(payload=payload_c)
    assert record_c["record_sha256"] == RECORD_SHA_C_10
    record_c_audit = _section10_audit_record(
        payload=payload_c,
        record_sha256=RECORD_SHA_C_10,
        event_id="evt-2026-12-04-9999",
        run_identity_sha256=run_identity.run_identity_sha256)
    assert record_c_audit.audit_sha256 == AUDIT_SHA_C_10


def test_A17_genesis_OD2_vector(run_identity, policy):
    """genesis (OD-2): canonical_sha256({GENESIS_MARKER,
    run_identity_sha256, audit_policy_version}) — §10-значение."""
    assert canonical_sha256({
        "genesis": al.GENESIS_MARKER,
        "run_identity_sha256": run_identity.run_identity_sha256,
        "audit_policy_version": policy.audit_policy_version,
    }) == GENESIS_10
    ledger = al.AuditLedger(run_identity=run_identity, policy=policy)
    assert ledger.last_audit_sha256() == GENESIS_10
    other = al.AuditLedger(
        run_identity=run_identity,
        policy=al.AuditOperationPolicy(
            audit_policy_version="ap_v1_other",
            enabled_layers=al.V1_ENABLED_LAYERS))
    assert other.last_audit_sha256() != GENESIS_10


def test_A18_ledger_operation_id_scenarios_vectors():
    """IDEMPOTENCY §7 Сценарии 1–3: record_sha256 Сценария 1 и op_id
    Сценариев 2/3 — РОВНО вычисленные значения документов."""
    reader_payload = {"event_id": "evt-2026-12-04-0007",
                      "decision_sha256": DECISION_SHA_10,
                      "stream_epoch": 3}
    assert canonical_sha256({
        "record_index": 4, "kind": "decision", "source": "READER",
        "runtime_instance_id": RID,
        "event_time": "2026-12-04T10:00:00Z",
        "payload": reader_payload,
    }) == SCENARIO1_RECORD_SHA
    op_scope_1 = {
        "layer": "POSITION", "runtime_instance_id": RID,
        "status": "MISMATCH_DIGEST",
        "expected_digest": ("c6fd03b495d895b73b2ccf9f932be3c1c4839967901567"
                            "9311828ee732e7624a"),
        "actual_digest": ("4e0dfc4c03befd81240b5d14386daecf3aaf3f56bc71c1ca"
                          "53945bf8fc3a41ba"),
        "observed_count": 8, "source_count": 8,
    }
    assert al.ledger_operation_id("ledger_digest_mismatch", op_scope_1) \
        == SCENARIO2_OP_ID_MISMATCH
    op_scope_2 = {
        "audit_index": 12,
        "audit_digest": ("513e568cde2d05191aa336c010510b3737843d49c200c8011"
                         "e62f8ec70ce1c27"),
    }
    assert al.ledger_operation_id("ledger_chain_checkpoint", op_scope_2) \
        == SCENARIO2_3_OP_ID_CHECKPOINT


DECISION_SHA_10 = ("5a51836d2195a6ad164536c364272483badaa7020b983e654703967"
                   "a354c7457")


def test_A19_audit_record_field_validation_fail_closed(run_identity):
    record = make_position_record()
    good = dict(
        audit_index=0, layer="POSITION", record_kind="transition",
        record_sha256=record["record_sha256"], decision_sha256=None,
        runtime_instance_id=RID, event_id=None, stream_epoch=3,
        payload=record, run_identity=run_identity.as_dict(),
        event_time="2026-12-04T10:00:00Z", processing_timestamp=None,
        prev_audit_sha256=GENESIS_10)
    bad_cases = [
        dict(good, audit_index=-1),
        dict(good, audit_index=True),
        dict(good, layer="NO_SUCH_LAYER"),
        dict(good, record_kind="reset"),
        dict(good, record_sha256="0" * 63),
        dict(good, decision_sha256="not-a-hash"),
        dict(good, runtime_instance_id=""),
        dict(good, stream_epoch=True),
        dict(good, event_time=""),
        dict(good, prev_audit_sha256="f" * 63),
        dict(good, layer="LEDGER"),          # record_sha256 обязана None
    ]
    for kwargs in bad_cases:
        with pytest.raises(al.AuditInputError):
            al.AuditRecord(**kwargs)
    with pytest.raises(al.AuditStateError):
        al.AuditRecord(**dict(good, audit_sha256="a" * 64))
    # STAGE 1 (OI-2, EI-9): старый кейс "dict(good, layer="EXECUTION")"
    # (безусловный запрет конструктора) заменён на проверку успешного
    # конструирования EXECUTION-записи с валидным hex64 record_sha256;
    # fail-closed-негатив уровня observe остаётся на v1-границе
    # (test_group_e_v1_independence.test_E2_execution_layer_fail_closed,
    # без правок). record_kind — из закрытого kind-набора EXECUTION
    # (EI-3); общее правило hex64 применимо как остальным слоям.
    execution_record = al.AuditRecord(
        audit_index=0, layer="EXECUTION", record_kind="order_created",
        record_sha256="a" * 64, decision_sha256=None,
        runtime_instance_id=RID, event_id=None, stream_epoch=None,
        payload={"record_index": 0, "kind": "order_created"},
        run_identity=run_identity.as_dict(), event_time=None,
        processing_timestamp=None, prev_audit_sha256=GENESIS_10)
    assert execution_record.layer == "EXECUTION"
    assert execution_record.record_sha256 == "a" * 64
    # не-hex64 record_sha256 для EXECUTION по-прежнему отклоняется
    # (общая ветка hex64)
    with pytest.raises(al.AuditInputError):
        al.AuditRecord(
            **dict(good, layer="EXECUTION", record_kind="order_created",
                   record_sha256="0" * 63))
    # LEDGER-запись: record_sha256 РОВНО None (OD-3)
    ledger_record = al.AuditRecord(
        audit_index=0, layer="LEDGER", record_kind="ledger_chain_checkpoint",
        record_sha256=None, decision_sha256=None, runtime_instance_id=None,
        event_id=None, stream_epoch=None,
        payload={"audit_index": 0, "audit_digest": "a" * 64,
                 "ledger_operation_id": "b" * 64},
        run_identity=run_identity.as_dict(), event_time=None,
        processing_timestamp=None, prev_audit_sha256=GENESIS_10)
    assert ledger_record.record_sha256 is None
    with pytest.raises(al.AuditInputError):
        al.AuditRecord(**dict(good, layer="LEDGER"))


def test_A20_pid_recursion_removes_only_processing_timestamp():
    value = {"a": 1, "processing_timestamp": "x",
             "nested": [{"processing_timestamp": "y", "keep": 2}, None],
             "event_time": "t", "record_sha256": "h"}
    projected = al.project_identity(value)
    assert projected == {"a": 1, "nested": [{"keep": 2}, None],
                         "event_time": "t", "record_sha256": "h"}
    assert value["processing_timestamp"] == "x"
    assert value["nested"][0]["processing_timestamp"] == "y"


# --- 5. chain: genesis/сцепка/вилка/tamper-evidence --------------------------

def _second_position_record():
    return make_position_record(
        record_index=8,
        payload=make_transition_payload(event_id="evt-2026-12-04-0008",
                                        transition_sha256=TRANSITION_SHA_C_10))


def test_A21_chain_linkage_and_journal_parity(ledger):
    first = ledger.observe("POSITION", make_position_record())
    assert first.audit_index == 0
    assert first.prev_audit_sha256 == GENESIS_10
    second = ledger.observe("POSITION", _second_position_record())
    assert second.audit_index == 1
    assert second.prev_audit_sha256 == first.audit_sha256
    assert ledger.last_audit_sha256() == second.audit_sha256
    journal_records = ledger.journal.all_records()
    assert journal_records[0]["record_index"] == 0
    assert journal_records[1]["record_index"] == 1
    assert journal_records[0]["payload"]["audit_sha256"] == \
        first.audit_sha256
    assert journal_records[1]["payload"]["prev_audit_sha256"] == \
        first.audit_sha256


def test_A22_append_only_and_frozen_tamper_evidence(ledger):
    record = ledger.observe("POSITION", make_position_record())
    with pytest.raises(TypeError):
        record.payload["kind"] = "reset"
    with pytest.raises(TypeError):
        record.payload["payload"]["record_index"] = 99
    journal_record = ledger.journal.all_records()[0]
    with pytest.raises(TypeError):
        journal_record["record_sha256"] = "f" * 64
    # наружу — только tuple-копии (изменение возвращённого кортежа не
    # влияет на журнал); приватный список — конвенция S-12
    returned = ledger.journal.all_records()
    assert isinstance(returned, tuple)
    for forbidden in ("update", "delete", "truncate", "pop", "remove",
                      "clear", "rollback"):
        assert not hasattr(ledger.journal, forbidden)
        assert not hasattr(ledger, forbidden)


def test_A23_verify_chain_VERIFIED_empty_and_nonempty(ledger):
    assert ledger.verify_chain().status == "VERIFIED"
    ledger.observe("POSITION", make_position_record())
    ledger.checkpoint()
    report = ledger.verify_chain()
    assert report.status == "VERIFIED"
    assert report.broken_audit_index is None
    assert report.reason_code is None
    assert ledger.audit_count() == 2  # инцидентов нет


def _make_view(ledger, mutate):
    """Контролируемый источник протокола AuditJournal поверх РЕАЛЬНОГО
    журнала ledger'а; mutate — повреждение обслуживаемых копий."""
    hook = (lambda records: tuple(mutate(list(records)))) \
        if mutate is not None else None
    return AuditableJournalView(ledger.journal, all_records_hook=hook)


def _rebuild_ledger(view, run_identity):
    policy = al.AuditOperationPolicy(
        audit_policy_version="ap_v1_demo",
        enabled_layers=al.V1_ENABLED_LAYERS)
    return al.AuditLedger(run_identity=run_identity, policy=policy,
                          journal=view)


def _rehash_journal_only(jrec):
    """Перехеш journal-записи БЕЗ изменений payload (копия)."""
    return rehashed_journal_record(jrec)


def test_A24_verify_chain_broken_per_reason(ledger, run_identity):
    """HASH_CHAIN §4: причины CHAIN_VIOLATION_REASONS выявляются
    recover()/verify_chain на повреждённых журналах (контролируемый
    источник протокола AuditJournal); каждая невязка → AuditStateError
    (recover — fail-closed, БЕЗ LEDGER-инцидента: журнал дефектен)."""
    record_a = make_position_record()
    record_b = _second_position_record()
    ledger.observe("POSITION", record_a)
    ledger.observe("POSITION", record_b)

    # -- AUDIT_SHA_MISMATCH: payload изменён, journal-хеш перехеширован,
    #    audit_sha256 НЕ пересчитан (полусогласованная подделка)
    view = _make_view(ledger, lambda records: [
        records[0],
        rehash_audit_only(records[1],
                          mutate_payload=lambda p: dict(
                              p, event_id="evt-tampered"))])
    victim = _rebuild_ledger(view, run_identity)
    with pytest.raises(al.AuditStateError) as exc:
        victim.recover()
    assert "audit_sha256" in str(exc.value).lower() or \
        "AUDIT_SHA_MISMATCH" in str(exc.value)
    assert victim.recovery_status == "UNRECOVERED"

    # -- GENESIS_MISMATCH: первая запись несёт чужой prev (самосогласованный)
    def genesis_damage(records):
        payload = jsonable_copy(dict(records[0]["payload"]))
        payload["prev_audit_sha256"] = "e" * 64
        identity = {k: v for k, v in payload.items()
                    if k != "audit_sha256"}
        payload["audit_sha256"] = al.compute_audit_sha256(identity)
        damaged = list(records)
        damaged[0] = dict(records[0])
        damaged[0]["payload"] = payload
        damaged[0]["record_sha256"] = canonical_sha256(jsonable_copy(
            al_journal.journal_record_identity_payload(damaged[0])))
        return damaged

    # самосогласованная первая запись с чужим prev: отказ возможен и на
    # привязке конфигурации (OD-14/genesis), и на recover() — исход
    # един: чужая chain не продолжается (fail-closed)
    try:
        victim_g = _rebuild_ledger(
            _make_view(ledger, genesis_damage), run_identity)
        with pytest.raises(al.AuditStateError) as exc:
            victim_g.recover()
        assert "GENESIS_MISMATCH" in str(exc.value) or \
            "genesis" in str(exc.value).lower()
        assert victim_g.recovery_status == "UNRECOVERED"
    except al.AuditConfigError as exc:
        assert "genesis" in str(exc).lower() or \
            "GENESIS_MISMATCH" in str(exc)

    # -- PREV_LINK_MISMATCH: вторая запись отвязана от первой
    #    (самосогласованная запись с чужим prev)
    def prev_link_damage(records):
        payload = jsonable_copy(dict(records[1]["payload"]))
        payload["prev_audit_sha256"] = "d" * 64
        identity = {k: v for k, v in payload.items()
                    if k != "audit_sha256"}
        payload["audit_sha256"] = al.compute_audit_sha256(identity)
        damaged = list(records)
        damaged[1] = dict(records[1])
        damaged[1]["payload"] = payload
        damaged[1]["record_sha256"] = canonical_sha256(jsonable_copy(
            al_journal.journal_record_identity_payload(damaged[1])))
        return damaged

    victim_p = _rebuild_ledger(
        _make_view(ledger, prev_link_damage), run_identity)
    with pytest.raises(al.AuditStateError) as exc:
        victim_p.recover()
    assert "PREV_LINK_MISMATCH" in str(exc.value)

    # -- INDEX_DISCONTINUITY: audit_index записи не равен позиции
    def index_damage(records):
        payload = jsonable_copy(dict(records[1]["payload"]))
        payload["audit_index"] = 5
        identity = {k: v for k, v in payload.items()
                    if k != "audit_sha256"}
        payload["audit_sha256"] = al.compute_audit_sha256(identity)
        damaged = list(records)
        damaged[1] = dict(records[1])
        damaged[1]["payload"] = payload
        damaged[1]["record_sha256"] = canonical_sha256(jsonable_copy(
            al_journal.journal_record_identity_payload(damaged[1])))
        return damaged

    victim_i = _rebuild_ledger(
        _make_view(ledger, index_damage), run_identity)
    with pytest.raises(al.AuditStateError) as exc:
        victim_i.recover()
    assert "INDEX_DISCONTINUITY" in str(exc.value)

    # -- RUN_IDENTITY_MISMATCH: чужой ВАЛИДНЫЙ RunIdentity в записи
    foreign = al.RunIdentity(
        execution_run_id="foreign_run_x",
        strategy_id="audit_demo_strategy",
        strategy_version="1.0.0", definition_sha256=DEF_SHA_10,
        profile_id="audit_demo_profile", profile_version="1.0.0",
        profile_hash=PROFILE_HASH_10, config_hash="1" * 64,
        passport_sha256="2" * 64, block_catalog_sha256="3" * 64,
        assembler_version="1.0.0", data_source_id="foreign")

    def run_identity_damage(records):
        payload = jsonable_copy(dict(records[0]["payload"]))
        payload["run_identity"] = foreign.as_dict()
        identity = {k: v for k, v in payload.items()
                    if k != "audit_sha256"}
        payload["audit_sha256"] = al.compute_audit_sha256(identity)
        damaged = list(records)
        damaged[0] = dict(records[0])
        damaged[0]["payload"] = payload
        damaged[0]["record_sha256"] = canonical_sha256(jsonable_copy(
            al_journal.journal_record_identity_payload(damaged[0])))
        return damaged

    # чужой ВАЛИДНЫЙ RunIdentity: отказ на привязке конфигурации или на
    # recover() — исход един: чужой прогон не «продолжается»
    try:
        victim_r = _rebuild_ledger(
            _make_view(ledger, run_identity_damage), run_identity)
        with pytest.raises(al.AuditStateError) as exc:
            victim_r.recover()
        assert "RUN_IDENTITY_MISMATCH" in str(exc.value)
    except al.AuditStateError as exc:
        assert "RUN_IDENTITY_MISMATCH" in str(exc)


def test_A25_verify_chain_broken_reports_and_incident(ledger):
    """verify_chain на RECOVERED-состоянии с подменённым журналом
    (армированный хук контролируемого источника) → BROKEN-отчёт +
    LEDGER-инцидент (не «тихо»); позиция/причина — структурно."""
    record_a = make_position_record()
    record_b = _second_position_record()
    ledger.observe("POSITION", record_a)
    ledger.observe("POSITION", record_b)
    assert ledger.verify_chain().status == "VERIFIED"

    def swap_first(records):
        damaged = list(records)
        damaged[0] = rehashed_journal_record(
            records[0],
            mutate_payload=lambda p: dict(
                p, payload=dict(p["payload"], event_id="evt-tampered")))
        return tuple(damaged)

    view = AuditableJournalView(ledger.journal,
                                all_records_hook=swap_first)
    original_journal = ledger._journal
    ledger._journal = view  # контролируемый источник РОВНО того же протокола
    try:
        report = ledger.verify_chain()
    finally:
        ledger._journal = original_journal
    assert report.status == "BROKEN"
    assert report.broken_audit_index in (0, 1)
    assert report.reason_code in ("PREV_LINK_MISMATCH", "AUDIT_SHA_MISMATCH")
    incidents = [record for record in ledger.audit_records()
                 if record.record_kind == "ledger_integrity_violation"]
    assert len(incidents) == 1
    incident_payload = dict(incidents[0].payload)
    assert incident_payload["reason_code"] == report.reason_code
    assert incidents[0].record_sha256 is None
    assert report.as_dict()["status"] == "BROKEN"
    # повтор той же BROKEN-верификации при неизменном повреждении →
    # no-op инцидента (реестр §1.2)
    ledger._journal = view
    try:
        report2 = ledger.verify_chain()
    finally:
        ledger._journal = original_journal
    assert report2.reason_code == report.reason_code
    incidents2 = [record for record in ledger.audit_records()
                  if record.record_kind == "ledger_integrity_violation"]
    assert len(incidents2) == 1
