# verification/h7_6_r5/test_segment_inventory.py
# SAMSUNG V4 CORE — H7.6 — R5 — ТЕСТЫ E: N4 SEGMENTS (ТЗ §17.E)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY.
# Тестовый код пишет ТОЛЬКО в собственные синтетические хранилища.

import os

import pytest

from verification.h7_6_r5.conftest import (
    flush_cycles,
    read_json,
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


def _segment(cycle, key, generation):
    return read_json(cycle.root_path, "journals",
                     {"pj": "position_journal",
                      "ej": "execution_journal",
                      "aj": "audit_journal"}[key],
                     f"segment-{generation:06d}-0001.json")


def _rewrite_segment(cycle, key, generation, document):
    """Перезапись сегмента с СОГЛАСОВАННЫМ штампом (отказ даст ИМЕННО
    проверка N4, а не штамп), кроме тестов самого штампа."""
    dirname = {"pj": "position_journal", "ej": "execution_journal",
               "aj": "audit_journal"}[key]
    write_document(cycle.root_path, "journals", dirname,
                   f"segment-{generation:06d}-0001.json",
                   document=document, stamp=True)


def test_E37_valid_pj_verified(make_cycle, fake_api):
    """E37: валидный PJ (штамп/digest/prev/границы) → валидированная
    COMPLETE-граница; segments_checked == все перечисленные."""
    cycle = make_cycle("r5-e37")
    flush_cycles(cycle, [{"pj": 3, "ej": 1, "aj": 1}])
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.boundary_validated is True
    assert report.counters.segments_checked == 3
    assert report.per_journal_boundaries["pj"][0] == 2


def test_E38_valid_ej_verified(make_cycle, fake_api):
    """E38: валидный EJ (исходный порядок, six-field digest) →
    валидированная COMPLETE-граница."""
    cycle = make_cycle("r5-e38")
    flush_cycles(cycle, [{"pj": 1, "ej": 4, "aj": 1}])
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.boundary_validated is True
    assert report.per_journal_boundaries["ej"][0] == 3


def test_E39_valid_aj_verified(make_cycle, fake_api):
    """E39: валидный AJ (journal_record_identity_payload digest) →
    валидированная COMPLETE-граница."""
    cycle = make_cycle("r5-e39")
    flush_cycles(cycle, [{"pj": 1, "ej": 1, "aj": 5}])
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.boundary_validated is True
    assert report.per_journal_boundaries["aj"][0] == 4


def test_E40_zero_journal_no_segments(make_cycle, fake_api):
    """E40: нулевой журнал (пустые дельты AJ во всех циклах) →
    last_record_index = -1, last_segment_name/digest = null, отсутствие
    сегментов допустимо (Q2)."""
    cycle = make_cycle("r5-e40")
    flush_cycles(cycle, [{"pj": 2, "ej": 2, "aj": 0},
                         {"pj": 1, "ej": 1, "aj": 0}])
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.boundary_validated is True
    assert report.per_journal_boundaries["aj"] == (-1, None, None)


def test_E41_missing_confirmed_segment_b32n(make_cycle, fake_api):
    """E41: отсутствующий подтверждённый сегмент →
    ConfirmedArtifactMissingError → BLOCKED (H76-B-32N)."""
    cycle = _two_cycle_storage(make_cycle, "r5-e41")
    os.remove(os.path.join(cycle.root_path, "journals",
                           "position_journal",
                           "segment-000002-0001.json"))
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-32N"
    assert report.errors[0].error_type == "ConfirmedArtifactMissingError"


def test_E42_wrong_segment_digest_b33n(make_cycle, fake_api):
    """E42: неверный segment_digest (со согласованным штампом — отказ
    даёт ИМЕННО пересчёт digest) → BLOCKED (H76-B-33N)."""
    cycle = _two_cycle_storage(make_cycle, "r5-e42")
    segment = _segment(cycle, "pj", 2)
    segment["segment_digest"] = "0" * 64
    _rewrite_segment(cycle, "pj", 2, segment)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"


def test_E43_wrong_content_sha256_b33n(make_cycle, fake_api):
    """E43: неверный content_sha256 (штамп H2 не сходится) →
    BLOCKED (H76-B-33N; tamper evidence)."""
    cycle = _two_cycle_storage(make_cycle, "r5-e43")
    segment = _segment(cycle, "pj", 2)
    segment["content_sha256"] = "0" * 64
    # БЕЗ пересогласования штампа: verify_document_stamp обязан отказать
    dirname = "position_journal"
    write_document(cycle.root_path, "journals", dirname,
                   "segment-000002-0001.json", document=segment,
                   stamp=False)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"


def test_E44_wrong_prev_segment_digest_b33n(make_cycle, fake_api):
    """E44: неверный prev_segment_digest → цепочка сегментов журнала
    не разрешается → BLOCKED (H76-B-33N)."""
    cycle = _two_cycle_storage(make_cycle, "r5-e44")
    segment = _segment(cycle, "ej", 2)
    segment["prev_segment_digest"] = "2" * 64
    _rewrite_segment(cycle, "ej", 2, segment)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"


def test_E45_inconsistent_journal_id_b33n(make_cycle, fake_api):
    """E45: несогласованный journal_id сегмента → BLOCKED
    (H76-B-33N)."""
    cycle = _two_cycle_storage(make_cycle, "r5-e45")
    segment = _segment(cycle, "pj", 2)
    segment["journal_id"] = "EXECUTION_JOURNAL"
    _rewrite_segment(cycle, "pj", 2, segment)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"


def test_E46_inconsistent_flush_phase_b33n(make_cycle, fake_api):
    """E46: несогласованный flush_phase сегмента → BLOCKED
    (H76-B-33N)."""
    cycle = _two_cycle_storage(make_cycle, "r5-e46")
    segment = _segment(cycle, "ej", 2)
    segment["flush_phase"] = "PJ"
    _rewrite_segment(cycle, "ej", 2, segment)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"


def test_E47_record_index_hole_b33n(make_cycle, fake_api):
    """E47: дыра record_index внутри сегмента → INDEX_DISCONTINUITY →
    BLOCKED (H76-B-14/22-семантика; ChainCorruptionError)."""
    cycle = make_cycle("r5-e47")
    flush_cycles(cycle, [{"pj": 2, "ej": 2, "aj": 2},
                         {"pj": 2, "ej": 2, "aj": 2}])
    segment = _segment(cycle, "pj", 2)
    segment["records"][1]["record_index"] = \
        segment["records"][1]["record_index"] + 5
    segment["last_record_index"] = segment["records"][1]["record_index"]
    _rewrite_segment(cycle, "pj", 2, segment)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"
    assert "INDEX_DISCONTINUITY" in report.errors[0].message


def test_E48_duplicate_record_index_b33n(make_cycle, fake_api):
    """E48: дублированный record_index → INDEX_DISCONTINUITY →
    BLOCKED."""
    cycle = make_cycle("r5-e48")
    flush_cycles(cycle, [{"pj": 2, "ej": 2, "aj": 2},
                         {"pj": 2, "ej": 2, "aj": 2}])
    segment = _segment(cycle, "ej", 2)
    segment["records"][1]["record_index"] = \
        segment["records"][0]["record_index"]
    segment["last_record_index"] = segment["records"][1]["record_index"]
    _rewrite_segment(cycle, "ej", 2, segment)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"


def test_E49_permuted_record_index_b33n(make_cycle, fake_api):
    """E49: переставленный record_index (в исходном порядке ожидается
    смежность; сортировка запрещена) → INDEX_DISCONTINUITY → BLOCKED."""
    cycle = make_cycle("r5-e49")
    flush_cycles(cycle, [{"pj": 2, "ej": 2, "aj": 2},
                         {"pj": 2, "ej": 2, "aj": 2}])
    segment = _segment(cycle, "aj", 2)
    indices = [record["record_index"] for record in segment["records"]]
    permuted = [indices[1], indices[0]] + indices[2:]
    for record, value in zip(segment["records"], permuted):
        record["record_index"] = value
    segment["first_record_index"] = segment["records"][0]["record_index"]
    segment["last_record_index"] = segment["records"][-1]["record_index"]
    _rewrite_segment(cycle, "aj", 2, segment)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"


def test_E50_final_boundary_mismatch_b33n(make_cycle, fake_api):
    """E50: несовпадение итоговых границ с confirmed_boundary ACK →
    BLOCKED (H76-B-33N)."""
    cycle = _two_cycle_storage(make_cycle, "r5-e50")
    ack = read_json(cycle.root_path, "acks", "ack-000002.json")
    ack["confirmed_boundary"]["ej"]["last_segment_digest"] = "3" * 64
    write_document(cycle.root_path, "acks", "ack-000002.json",
                   document=ack)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"


def test_E51_segment_beyond_confirmed_boundary_tail_b31n(
        make_cycle, fake_api):
    """E51: сегмент сверх подтверждённой границы → неподтверждённый
    хвост → BLOCKED (H76-B-31N; содержимое НЕ верифицируется)."""
    cycle = _two_cycle_storage(make_cycle, "r5-e51")
    write_raw(cycle.root_path, "journals", "audit_journal",
              "segment-000003-0001.json",
              payload=b'{"segment_schema_version": 1}\n')
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-31N"
    ids = {c.case_id for c in report.classification if c.applicable}
    assert "N-15" in ids
    # хвост перечислен в инвентаре отчёта
    assert any("segment-000003-0001.json" in name
               for name in report.inventory.segment_names["aj"])
