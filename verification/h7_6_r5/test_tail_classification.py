# verification/h7_6_r5/test_tail_classification.py
# SAMSUNG V4 CORE — H7.6 — R5 — ТЕСТЫ F: КЛАССИФИКАЦИЯ N-01…N-17
# (ТЗ §17.F: КАЖДЫЙ случай — синтетическое хранилище и РОВНО
# нормативный ожидаемый исход; случаи не объединяются)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY.
# Тестовый код пишет ТОЛЬКО в собственные синтетические хранилища.

import os

import pytest

from durable_persistence.platform.durable_write_once import (
    durable_write_once,
)
from durable_persistence.platform.errors import WriteOnceViolationError
from verification.h7_6_r5.conftest import (
    drop_final_newline,
    flush_cycles,
    read_json,
    read_raw,
    run_recovery,
    tree_snapshot,
    write_document,
    write_raw,
)
from durable_persistence.recovery import (
    RECOVER_EXISTING,
    RecoveryOutcome,
)


def _one_cycle(cycle):
    flush_cycles(cycle, [{"pj": 2, "ej": 2, "aj": 2}])
    return cycle


def _two_cycle(cycle):
    flush_cycles(cycle, [{"pj": 2, "ej": 2, "aj": 2},
                         {"pj": 1, "ej": 1, "aj": 1}])
    return cycle


def _tail_segment(cycle, key, generation=2):
    """ТЕСТОВЫЙ корруптор: сегмент финального имени за границей
    (неподтверждённый хвост; содержимое произвольное — tail НЕ
    верифицируется)."""
    dirname = {"pj": "position_journal", "ej": "execution_journal",
               "aj": "audit_journal"}[key]
    durable_write_once(
        os.path.join(cycle.root_path, "journals", dirname),
        f"segment-{generation:06d}-0001.json",
        b'{"segment_schema_version": 1, "journal_id": "X"}\n',
        _api=cycle.api)


def _applicable(report):
    return [c.case_id for c in report.classification if c.applicable]


def test_F_N01_clean_boundary_before_next_cycle(make_cycle, fake_api):
    """N-01: до начала записи артефактов G: только ack(K=G−1) →
    валидированная COMPLETE-граница G−1, next = G."""
    cycle = _one_cycle(make_cycle("r5-f-n01"))
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.boundary_validated is True
    assert report.outcome is None
    assert report.confirmed_generation == 1
    assert report.next_generation == 2
    assert "N-01" in _applicable(report)


def test_F_N02_pj_segment_without_ack_b31n(make_cycle, fake_api):
    """N-02: после PJ-сегмента, до EJ → хвост → H76-B-31N → BLOCKED;
    владелец: TRUNC-1/RST-1 (диагностика в отчёте)."""
    cycle = _one_cycle(make_cycle("r5-f-n02"))
    _tail_segment(cycle, "pj")
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-31N"
    assert _applicable(report) == ["N-02", "N-15"]
    assert any("TRUNC-1" in d for d in report.owner_diagnostics)


def test_F_N03_pj_ej_without_ack_b31n(make_cycle, fake_api):
    """N-03: после EJ-сегмента, до AJ → H76-B-31N → BLOCKED."""
    cycle = _one_cycle(make_cycle("r5-f-n03"))
    _tail_segment(cycle, "pj")
    _tail_segment(cycle, "ej")
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.errors[0].h76_code == "H76-B-31N"
    assert _applicable(report) == ["N-03", "N-15"]


def test_F_N04_pj_ej_aj_without_ack_b31n(make_cycle, fake_api):
    """N-04: после AJ-сегмента, до METADATA → H76-B-31N → BLOCKED."""
    cycle = _one_cycle(make_cycle("r5-f-n04"))
    for key in ("pj", "ej", "aj"):
        _tail_segment(cycle, key)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.errors[0].h76_code == "H76-B-31N"
    assert _applicable(report) == ["N-04", "N-15"]


def test_F_N05_partial_metadata_b31n(make_cycle, fake_api):
    """N-05: во время записи metadata (W-β): сегменты G + metadata
    частична → ack G отсутствует → хвост → H76-B-31N → BLOCKED."""
    cycle = _two_cycle(make_cycle("r5-f-n05"))
    os.remove(ack_path_of(cycle, 2))
    drop_final_newline(cycle.root_path, "metadata", "metadata-000002.json")
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-31N"
    ids = _applicable(report)
    assert "N-05" in ids and "N-15" in ids


def test_F_N06_full_metadata_without_ack_b31n(make_cycle, fake_api):
    """N-06: после METADATA, до ACK → хвост → H76-B-31N → BLOCKED
    (metadata НЕ подтверждение)."""
    cycle = _two_cycle(make_cycle("r5-f-n06"))
    os.remove(ack_path_of(cycle, 2))
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-31N"
    ids = _applicable(report)
    assert {"N-06", "N-15", "N-07"} <= set(ids)


def test_F_N07_subcases(make_cycle, fake_api):
    """N-07 по всем трём подслучаям документ 2 §8 (условие приёмки
    документ 6 §R5):
      (а) ack отсутствует → хвост B-31N;
      (б) частичный/невалидный ack → B-33N;
      (в) полный валидный ack (утрачен только '\\n') → каскад →
          валидированная COMPLETE-граница G (R5: N2–N4-часть)."""
    # (а)
    cycle = _two_cycle(make_cycle("r5-f-n07a"))
    os.remove(ack_path_of(cycle, 2))
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.errors[0].h76_code == "H76-B-31N"
    assert "N-07" in _applicable(report)
    # (б)
    cycle = _two_cycle(make_cycle("r5-f-n07b"))
    raw = read_raw(cycle.root_path, "acks", "ack-000002.json")
    body = raw[:-1]
    damaged = body[:-2] + bytes([body[-2] ^ 0x20]) + body[-1:]
    write_raw(cycle.root_path, "acks", "ack-000002.json", payload=damaged)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.errors[0].h76_code == "H76-B-33N"
    assert _applicable(report) == ["N-07"]
    # (в)
    cycle = _two_cycle(make_cycle("r5-f-n07c"))
    drop_final_newline(cycle.root_path, "acks", "ack-000002.json")
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    # CORRECTION R5-A §3: N2–N4 кандидата — диагностически; граница K=1
    assert report.boundary_validated is True
    assert report.confirmed_generation == 1
    assert report.next_generation == 2
    assert report.partial_ack_candidate.cascade_passed is True
    assert _applicable(report) == ["N-07"]


def test_F_N08_full_cycle_confirmed(make_cycle, fake_api):
    """N-08: после ACK_COMMIT, до следующего цикла → полный цикл G
    подтверждён → валидированная COMPLETE-граница G."""
    cycle = _two_cycle(make_cycle("r5-f-n08"))
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.boundary_validated is True
    assert report.confirmed_generation == 2
    assert "N-08" in _applicable(report)


def test_F_N09_ack_file_absent_locally_indistinguishable(
        make_cycle, fake_api):
    """N-09: ACK-файл G отсутствует, прочее на месте (= N-06) →
    H76-B-31N → BLOCKED (L-9: «не был записан»/«был и утрачен»
    неразличимы)."""
    cycle = _two_cycle(make_cycle("r5-f-n09"))
    os.remove(ack_path_of(cycle, 2))
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.errors[0].h76_code == "H76-B-31N"
    assert "N-09" in _applicable(report)
    n09 = next(c for c in report.classification if c.case_id == "N-09")
    assert "L-9" in n09.outcome and "неразличим" in n09.outcome


def test_F_N10_damaged_ack_b33n(make_cycle, fake_api):
    """N-10: ACK существует, повреждён (schema/prev нарушены) →
    H76-B-33N → BLOCKED."""
    cycle = _two_cycle(make_cycle("r5-f-n10"))
    ack = read_json(cycle.root_path, "acks", "ack-000002.json")
    ack["prev_ack_sha256"] = "f" * 64
    write_document(cycle.root_path, "acks", "ack-000002.json",
                   document=ack)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.errors[0].h76_code == "H76-B-33N"
    assert _applicable(report) == ["N-10"]


def test_F_N11_chain_gap_b33n(make_cycle, fake_api):
    """N-11: разрыв ACK-цепочки (нет ack j, j<K) → H76-B-33N →
    BLOCKED."""
    cycle = _two_cycle(make_cycle("r5-f-n11"))
    flush_cycles(cycle, [{"pj": 1, "ej": 1, "aj": 1}])
    os.remove(ack_path_of(cycle, 2))
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.errors[0].h76_code == "H76-B-33N"
    assert report.errors[0].error_type == "ChainGapError"
    assert _applicable(report) == ["N-11"]


def test_F_N12_branching_write_once_conflict(make_cycle, fake_api):
    """N-12: ветвление ACK (два файла G) невозможно по построению:
    write-once CREATE_NEW отказывает при существующем имени
    (H76-B-26N; L-14 — внешнее вмешательство)."""
    cycle = _one_cycle(make_cycle("r5-f-n12"))
    acks_dir = os.path.join(cycle.root_path, "acks")
    with pytest.raises(WriteOnceViolationError):
        durable_write_once(acks_dir, "ack-000001.json", b"{}\n",
                           _api=cycle.api)


def test_F_N13_missing_metadata_b32n(make_cycle, fake_api):
    """N-13: ACK указывает на отсутствующую metadata → H76-B-32N →
    BLOCKED (нереконструируемо; RST-1)."""
    cycle = _two_cycle(make_cycle("r5-f-n13"))
    os.remove(os.path.join(cycle.root_path, "metadata",
                           "metadata-000002.json"))
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.errors[0].h76_code == "H76-B-32N"
    assert _applicable(report) == ["N-13"]


def test_F_N14_metadata_digest_mismatch_b33n(make_cycle, fake_api):
    """N-14: metadata существует, digest не совпадает → H76-B-33N →
    BLOCKED."""
    cycle = _two_cycle(make_cycle("r5-f-n14"))
    ack = read_json(cycle.root_path, "acks", "ack-000002.json")
    ack["metadata_content_sha256"] = "a" * 64
    write_document(cycle.root_path, "acks", "ack-000002.json",
                   document=ack)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.errors[0].h76_code == "H76-B-33N"
    assert _applicable(report) == ["N-14"]


def test_F_N15_segments_without_ack_b31n(make_cycle, fake_api):
    """N-15: сегменты G без ACK (включая «сегменты+metadata») →
    H76-B-31N → BLOCKED."""
    cycle = _one_cycle(make_cycle("r5-f-n15"))
    for key in ("pj", "ej"):
        _tail_segment(cycle, key)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.errors[0].h76_code == "H76-B-31N"
    assert "N-15" in _applicable(report)


def test_F_N16_clean_boundary_after_last_ack(make_cycle, fake_api):
    """N-16: предыдущий ACK есть, следующий отсутствует, артефактов
    сверх него НЕТ → чистая граница → валидированная COMPLETE-граница
    K."""
    cycle = _two_cycle(make_cycle("r5-f-n16"))
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.boundary_validated is True
    assert report.confirmed_generation == 2
    assert "N-16" in _applicable(report)


def test_F_N17_domain_and_empty_semantics(make_storage, make_cycle,
                                          fake_api):
    """N-17: недоступен (IO) → B-37N; пуст при RECOVER_EXISTING →
    B-34N; корень отсутствует → B-37N; L-11: полная потеря неотличима
    от нового хранилища."""
    # пуст при RECOVER_EXISTING
    root = make_storage("r5-f-n17-empty")
    import shutil
    shutil.rmtree(root.path)
    os.makedirs(root.path)
    report = run_recovery(root.path, RECOVER_EXISTING, api=fake_api)
    assert report.errors[0].h76_code == "H76-B-34N"
    assert _applicable(report) == ["N-17"]
    # недоступен (IO-отказ определения тома)
    cycle = _one_cycle(make_cycle("r5-f-n17-io"))
    fake_api.queue_failure("get_volume_information_w", 50)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.errors[0].h76_code == "H76-B-37N"
    assert _applicable(report) == ["N-17"]
    # корень отсутствует
    report = run_recovery("C:\\r5-f-n17-missing", RECOVER_EXISTING,
                          api=fake_api)
    assert report.errors[0].h76_code == "H76-B-37N"
    assert _applicable(report) == ["N-17"]


def ack_path_of(cycle, generation):
    return os.path.join(cycle.root_path, "acks",
                        f"ack-{generation:06d}.json")
