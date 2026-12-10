# verification/h7_6_r5/test_format_validation.py
# SAMSUNG V4 CORE — H7.6 — R5 — ТЕСТЫ B: FORMAT_VALIDATION (ТЗ §17.B)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY.
# Тестовый код пишет ТОЛЬКО в собственные синтетические хранилища.

import pytest

from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.persistence import (
    stamp_document,
)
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


def _make_two_cycle_storage(make_cycle, name="r5-format"):
    cycle = make_cycle(name)
    flush_cycles(cycle, [{"pj": 2, "ej": 2, "aj": 2},
                         {"pj": 1, "ej": 1, "aj": 1}])
    return cycle


def test_B11_supported_mode_n_v1_validated(make_cycle, fake_api):
    """B11: поддерживаемый MODE_N_V1 (паспорт R3-C: закрытая схема,
    точные нормативные значения) → валидированная COMPLETE-граница."""
    cycle = _make_two_cycle_storage(make_cycle, "r5-b11")
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.boundary_validated is True
    assert report.outcome is None
    assert report.confirmed_generation == 2


def test_B12_unknown_passport_version_b01n(make_cycle, fake_api):
    """B12: неизвестная версия паспорта (storage_schema_version=2) →
    FormatVersionUnsupportedError → BLOCKED (H76-B-01N; SCHEMA_VERSIONING
    §2: версия РАНЬШЕ любых других проверок)."""
    cycle = make_cycle("r5-b12")
    flush_cycles(cycle, [{"pj": 1, "ej": 1, "aj": 1}])
    document = read_json(cycle.root_path, "storage_format.json")
    document["storage_schema_version"] = 2
    write_document(cycle.root_path, "storage_format.json",
                   document=document, stamp=True)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-01N"


def test_B13_wrong_journal_ids_b01n(make_cycle, fake_api):
    """B13: неверный journal_id в паспорте → точное значение нарушено →
    BLOCKED (H76-B-01N)."""
    cycle = make_cycle("r5-b13")
    flush_cycles(cycle, [{"pj": 1, "ej": 1, "aj": 1}])
    document = read_json(cycle.root_path, "storage_format.json")
    document["journal_ids"] = ["EXECUTION_JOURNAL", "POSITION_JOURNAL",
                               "WITNESS_JOURNAL"]
    write_document(cycle.root_path, "storage_format.json",
                   document=document, stamp=True)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-01N"


def test_B14_wrong_flush_order_b01n(make_cycle, fake_api):
    """B14: неверный flush_order паспорта (нарушение ратифицированного
    порядка PJ→EJ→AJ) → BLOCKED (H76-B-01N)."""
    cycle = make_cycle("r5-b14")
    flush_cycles(cycle, [{"pj": 1, "ej": 1, "aj": 1}])
    document = read_json(cycle.root_path, "storage_format.json")
    document["flush_order"] = ["EXECUTION_JOURNAL", "POSITION_JOURNAL",
                               "AUDIT_JOURNAL"]
    write_document(cycle.root_path, "storage_format.json",
                   document=document, stamp=True)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-01N"


def test_B15_incompatible_artifact_versions_b33n(make_cycle, fake_api):
    """B15: несовместимая версия segment/meta/ack (schema_version != 1)
    → закрытая схема отвергает → BLOCKED (H76-B-33N)."""
    # ack_schema_version = 2
    cycle = make_cycle("r5-b15-ack")
    flush_cycles(cycle, [{"pj": 1, "ej": 1, "aj": 1}])
    ack = read_json(cycle.root_path, "acks", "ack-000001.json")
    ack["ack_schema_version"] = 2
    write_document(cycle.root_path, "acks", "ack-000001.json",
                   document=ack)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"

    # meta_schema_version = 2
    cycle = make_cycle("r5-b15-meta")
    flush_cycles(cycle, [{"pj": 1, "ej": 1, "aj": 1}])
    meta = read_json(cycle.root_path, "metadata", "metadata-000001.json")
    meta["meta_schema_version"] = 2
    write_document(cycle.root_path, "metadata", "metadata-000001.json",
                   document=meta)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.errors[0].h76_code == "H76-B-33N"

    # segment_schema_version = 2 (со согласованным штампом — отказ даёт
    # ИМЕННО закрытая схема, а не штамп)
    cycle = make_cycle("r5-b15-seg")
    flush_cycles(cycle, [{"pj": 1, "ej": 1, "aj": 1}])
    segment = read_json(cycle.root_path, "journals", "position_journal",
                        "segment-000001-0001.json")
    segment["segment_schema_version"] = 2
    write_document(cycle.root_path, "journals", "position_journal",
                   "segment-000001-0001.json", document=segment, stamp=True)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"
