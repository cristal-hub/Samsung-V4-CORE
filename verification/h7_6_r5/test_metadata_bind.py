# verification/h7_6_r5/test_metadata_bind.py
# SAMSUNG V4 CORE — H7.6 — R5 — ТЕСТЫ D: N3 METADATA-BIND (ТЗ §17.D)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY.
# Тестовый код пишет ТОЛЬКО в собственные синтетические хранилища.

import os

import pytest

from verification.h7_6_r5.conftest import (
    flush_cycles,
    read_json,
    read_raw,
    run_recovery,
    write_document,
    write_raw,
)
from durable_persistence.recovery import (
    RECOVER_EXISTING,
    RecoveryOutcome,
)


def _two_cycle_storage(make_cycle, name):
    cycle = make_cycle(name)
    flush_cycles(cycle, [{"pj": 2, "ej": 2, "aj": 2},
                         {"pj": 1, "ej": 1, "aj": 1}])
    return cycle


def test_D29_valid_metadata_chain_validated(make_cycle, fake_api):
    """D29: валидная цепочка metadata 1..K → валидированная
    COMPLETE-граница; metadata_checked == K."""
    cycle = make_cycle("r5-d29")
    flush_cycles(cycle, [{"pj": 1, "ej": 2, "aj": 1},
                         {"pj": 2, "ej": 0, "aj": 3}])
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.boundary_validated is True
    assert report.counters.metadata_checked == 2
    # carry-forward ej (пустая дельта в цикле 2): граница не двигается
    assert report.per_journal_boundaries["ej"][0] == 1


def test_D30_missing_metadata_b32n(make_cycle, fake_api):
    """D30: отсутствует metadata под целым ack →
    ConfirmedArtifactMissingError → BLOCKED (H76-B-32N; N-13)."""
    cycle = _two_cycle_storage(make_cycle, "r5-d30")
    os.remove(os.path.join(cycle.root_path, "metadata",
                           "metadata-000002.json"))
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-32N"
    assert report.errors[0].error_type == "ConfirmedArtifactMissingError"
    assert [c.case_id for c in report.classification if c.applicable] \
        == ["N-13"]


def test_D31_wrong_bind_hash_b33n(make_cycle, fake_api):
    """D31: неверный metadata_content_sha256 в ack (bind на чужой
    metadata) → BLOCKED (H76-B-33N; N-14)."""
    cycle = _two_cycle_storage(make_cycle, "r5-d31")
    meta1_hash = read_json(cycle.root_path, "metadata",
                           "metadata-000001.json")
    from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical \
        import canonical_sha256
    ack = read_json(cycle.root_path, "acks", "ack-000002.json")
    ack["metadata_content_sha256"] = canonical_sha256(meta1_hash)
    write_document(cycle.root_path, "acks", "ack-000002.json",
                   document=ack)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"
    assert [c.case_id for c in report.classification if c.applicable] \
        == ["N-14"]


def test_D32_wrong_prev_metadata_sha256_b33n(make_cycle, fake_api):
    """D32: неверный prev_metadata_sha256 → цепочка metadata не
    разрешается → BLOCKED (H76-B-33N)."""
    cycle = _two_cycle_storage(make_cycle, "r5-d32")
    meta = read_json(cycle.root_path, "metadata", "metadata-000002.json")
    meta["prev_metadata_sha256"] = "1" * 64
    write_document(cycle.root_path, "metadata", "metadata-000002.json",
                   document=meta)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"


def test_D33_boundary_mismatch_b33n(make_cycle, fake_api):
    """D33: несовпадение confirmed_boundary ↔ metadata (подмена
    границы в ack) → BLOCKED (H76-B-33N)."""
    cycle = _two_cycle_storage(make_cycle, "r5-d33")
    ack = read_json(cycle.root_path, "acks", "ack-000002.json")
    ack["confirmed_boundary"]["pj"]["last_record_index"] = 999
    write_document(cycle.root_path, "acks", "ack-000002.json",
                   document=ack)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"


def test_D34_metadata_extra_field_b33n(make_cycle, fake_api):
    """D34: лишнее поле metadata (закрытая схема РОВНО 4 поля) →
    BLOCKED (H76-B-33N; R4-A)."""
    cycle = _two_cycle_storage(make_cycle, "r5-d34")
    meta = read_json(cycle.root_path, "metadata", "metadata-000002.json")
    meta["witness_content_sha256"] = "0" * 64
    write_document(cycle.root_path, "metadata", "metadata-000002.json",
                   document=meta)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"


def test_D35_metadata_missing_field_b33n(make_cycle, fake_api):
    """D35: недостающее поле metadata → BLOCKED (H76-B-33N)."""
    cycle = _two_cycle_storage(make_cycle, "r5-d35")
    meta = read_json(cycle.root_path, "metadata", "metadata-000002.json")
    del meta["prev_metadata_sha256"]
    write_document(cycle.root_path, "metadata", "metadata-000002.json",
                   document=meta)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"


def test_D36_metadata_non_canonical_bytes_b33n(make_cycle, fake_api):
    """D36: неканонические байты metadata → побайтовая сверка R4-A →
    BLOCKED (H76-B-33N)."""
    cycle = _two_cycle_storage(make_cycle, "r5-d36")
    meta = read_json(cycle.root_path, "metadata", "metadata-000002.json")
    import json as _json
    pretty = (_json.dumps(meta, indent=2, sort_keys=True) + "\n").encode()
    write_raw(cycle.root_path, "metadata", "metadata-000002.json",
              payload=pretty)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"
