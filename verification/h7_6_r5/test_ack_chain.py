# verification/h7_6_r5/test_ack_chain.py
# SAMSUNG V4 CORE — H7.6 — R5 — ТЕСТЫ C: N2 ACK-ЦЕПОЧКА + N-07(в)
# (ТЗ §17.C)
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
    ack_path,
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
    run_recovery,
)


def _two_cycle_storage(make_cycle, name):
    cycle = make_cycle(name)
    flush_cycles(cycle, [{"pj": 2, "ej": 2, "aj": 2},
                         {"pj": 1, "ej": 1, "aj": 1}])
    return cycle


def test_C16_single_valid_ack_validated(make_cycle, fake_api):
    """C16: один валидный ACK → валидированная COMPLETE-граница K=1."""
    cycle = make_cycle("r5-c16")
    flush_cycles(cycle, [{"pj": 2, "ej": 2, "aj": 2}])
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.boundary_validated is True
    assert report.confirmed_generation == 1
    assert report.next_generation == 2
    assert report.counters.acks_checked == 1
    assert report.counters.metadata_checked == 1
    assert report.counters.segments_checked == 3


def test_C17_multiple_generations_validated(make_cycle, fake_api):
    """C17: несколько поколений 1..K → полная непрерывность проверена,
    валидированная COMPLETE-граница K=3."""
    cycle = make_cycle("r5-c17")
    flush_cycles(cycle, [{"pj": 2, "ej": 1, "aj": 1},
                         {"pj": 0, "ej": 2, "aj": 1},
                         {"pj": 3, "ej": 0, "aj": 2}])
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.boundary_validated is True
    assert report.confirmed_generation == 3
    assert report.next_generation == 4
    assert report.counters.acks_checked == 3
    assert report.counters.metadata_checked == 3
    assert report.counters.segments_checked == 7
    # carry-forward проверен: pj пустая дельта в цикле 2 → граница из
    # carry-forward; финальные границы == confirmed_boundary(3)
    assert report.per_journal_boundaries["pj"][0] == 4
    assert report.per_journal_boundaries["ej"][0] == 2
    assert report.per_journal_boundaries["aj"][0] == 3


def test_C18_missing_intermediate_ack_gap_b33n(make_cycle, fake_api):
    """C18: отсутствует промежуточный ACK → ChainGapError → BLOCKED
    (H76-B-33N; N-11)."""
    cycle = make_cycle("r5-c18")
    flush_cycles(cycle, [{"pj": 1, "ej": 1, "aj": 1},
                         {"pj": 1, "ej": 1, "aj": 1},
                         {"pj": 1, "ej": 1, "aj": 1}])
    os.remove(ack_path(cycle, 2))
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"
    assert report.errors[0].error_type == "ChainGapError"
    assert [c.case_id for c in report.classification if c.applicable] \
        == ["N-11"]


def test_C19_branching_prevented_by_write_once(make_cycle, fake_api):
    """C19: ветвление ACK (два файла одного поколения) структурно
    невозможно: write-once (CREATE_NEW) отказывает при существующем
    имени (H76-B-26N); ChainBranchError остаётся позицией закрытой
    модели, defence-in-depth проверка состава индексов — в ack_chain."""
    cycle = make_cycle("r5-c19")
    flush_cycles(cycle, [{"pj": 1, "ej": 1, "aj": 1}])
    acks_dir = os.path.join(cycle.root_path, "acks")
    with pytest.raises(WriteOnceViolationError):
        durable_write_once(acks_dir, "ack-000001.json", b"{}\n",
                           _api=fake_api)


def test_C20_wrong_prev_ack_sha256_b33n(make_cycle, fake_api):
    """C20: неверный prev_ack_sha256 → ChainCorruptionError → BLOCKED
    (H76-B-33N; N-10)."""
    cycle = _two_cycle_storage(make_cycle, "r5-c20")
    ack = read_json(cycle.root_path, "acks", "ack-000002.json")
    ack["prev_ack_sha256"] = "0" * 64
    write_document(cycle.root_path, "acks", "ack-000002.json",
                   document=ack)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"
    assert [c.case_id for c in report.classification if c.applicable] \
        == ["N-10"]


def test_C21_wrong_ack_index_b33n(make_cycle, fake_api):
    """C21: неверный ack_index (ack_index != flush_generation !=
    позиция) → BLOCKED (H76-B-33N)."""
    cycle = _two_cycle_storage(make_cycle, "r5-c21")
    ack = read_json(cycle.root_path, "acks", "ack-000002.json")
    ack["ack_index"] = 3
    ack["flush_generation"] = 3
    write_document(cycle.root_path, "acks", "ack-000002.json",
                   document=ack)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"


def test_C22_ack_schema_extra_field_b33n(make_cycle, fake_api):
    """C22: невалидная закрытая схема ACK (лишнее witness-поле) →
    BLOCKED (H76-B-33N; R4-A: никакие дополнительные поля не
    принимаются)."""
    cycle = _two_cycle_storage(make_cycle, "r5-c22")
    ack = read_json(cycle.root_path, "acks", "ack-000002.json")
    ack["witness_content_sha256"] = "0" * 64
    write_document(cycle.root_path, "acks", "ack-000002.json",
                   document=ack)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"


def test_C23_non_canonical_bytes_b33n(make_cycle, fake_api):
    """C23: нестрогие canonical bytes (отступы) → побайтовая сверка
    R4-A отвергает → BLOCKED (H76-B-33N)."""
    cycle = _two_cycle_storage(make_cycle, "r5-c23")
    ack = read_json(cycle.root_path, "acks", "ack-000002.json")
    import json as _json
    pretty = (_json.dumps(ack, indent=2, sort_keys=True) + "\n").encode()
    write_raw(cycle.root_path, "acks", "ack-000002.json", payload=pretty)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"


def test_C24_partial_ack_only_final_newline_lost(make_cycle, fake_api):
    """C24: N-07(в) — утрачен ТОЛЬКО финальный newline: зонд §7.3
    (строгий парсер R4-A над raw + b'\\n') успешен → N2–N4-часть
    каскада пройдена ДИАГНОСТИЧЕСКИ; кандидат зафиксирован отдельно;
    подтверждённая граница остаётся K=G−1 (CORRECTION R5-A §3);
    RECOVERY_COMPLETE НЕ эмитируется; файл НЕ исправляется на диске."""
    cycle = _two_cycle_storage(make_cycle, "r5-c24")
    drop_final_newline(cycle.root_path, "acks", "ack-000002.json")
    after_truncation = tree_snapshot(cycle.root_path)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.boundary_validated is True
    assert report.confirmed_generation == 1
    assert report.next_generation == 2
    assert report.outcome is None
    assert report.partial_ack_candidate is not None
    assert report.partial_ack_candidate.generation == 2
    assert report.partial_ack_candidate.cascade_passed is True
    assert [c.case_id for c in report.classification if c.applicable] \
        == ["N-07"]
    assert any("§19.7" in s for s in report.honest_statements)
    # границы отчёта — подтверждённой границы K=1 (ack-000001), НЕ
    # кандидата G=2 (CORRECTION R5-A §3 п.4)
    confirmed_ack = read_json(cycle.root_path, "acks", "ack-000001.json")
    for key in ("pj", "ej", "aj"):
        entry = confirmed_ack["confirmed_boundary"][key]
        assert report.per_journal_boundaries[key] == (
            entry["last_record_index"],
            entry["last_segment_name"],
            entry["last_segment_digest"],
        )
    # файл НЕ исправлен recovery-движком: байты РОВНО как после
    # усечения (write-once; документ 2 §9)
    after = tree_snapshot(cycle.root_path)
    assert after["acks/ack-000002.json"] == \
        after_truncation["acks/ack-000002.json"]


def test_C25_partial_ack_body_byte_changed_b33n(make_cycle, fake_api):
    """C25: N-07(в) с изменённым байтом тела → зонд строгого парсера
    отказывает (побайтовая каноничность) → BLOCKED (H76-B-33N)."""
    cycle = _two_cycle_storage(make_cycle, "r5-c25")
    raw = read_raw(cycle.root_path, "acks", "ack-000002.json")
    body = raw[:-1]
    damaged = body[:-2] + bytes([body[-2] ^ 0x20]) + body[-1:]
    write_raw(cycle.root_path, "acks", "ack-000002.json", payload=damaged)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"
    assert [c.case_id for c in report.classification if c.applicable] \
        == ["N-07"]


def test_C26_partial_ack_embedded_newline_b33n(make_cycle, fake_api):
    """C26: N-07(в) с внутренним newline → нормативная частичная форма
    не выполняется → BLOCKED (H76-B-33N)."""
    cycle = _two_cycle_storage(make_cycle, "r5-c26")
    raw = read_raw(cycle.root_path, "acks", "ack-000002.json")
    # лишний (второй) финальный newline = внутренний newline в байтах
    write_raw(cycle.root_path, "acks", "ack-000002.json",
              payload=raw + b"\n")
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"


def test_C27_partial_ack_duplicate_keys_and_nan_b33n(make_cycle, fake_api):
    """C27: N-07(в) с дубликатами ключей / NaN в теле → строгий JSON-
    разбор зонда отказывает → BLOCKED (H76-B-33N)."""
    # дубликат ключа: два раза "ack_index"
    cycle = _two_cycle_storage(make_cycle, "r5-c27-dup")
    raw = read_raw(cycle.root_path, "acks", "ack-000002.json")
    body = raw[:-1].decode("utf-8")
    duplicate = body[:-1] + ', "ack_index": 2}'
    write_raw(cycle.root_path, "acks", "ack-000002.json",
              payload=duplicate.encode("utf-8"))
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"

    # NaN в теле
    cycle = _two_cycle_storage(make_cycle, "r5-c27-nan")
    raw = read_raw(cycle.root_path, "acks", "ack-000002.json")
    body = raw[:-1].decode("utf-8")
    nan_body = body[:-1] + ', "witness_absent": NaN}'
    write_raw(cycle.root_path, "acks", "ack-000002.json",
              payload=nan_body.encode("utf-8"))
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"


def test_C28_n07_cascade_passed_but_no_recovery_complete(make_cycle,
                                                        fake_api):
    """C28: N-07(в): N2–N4 пройдены, но RECOVERY_COMPLETE НЕ
    эмитируется (ISSUE A): outcome=None; full_protocol_outcome=None;
    закрытый RecoveryOutcome содержит ровно нормативные значения."""
    cycle = _two_cycle_storage(make_cycle, "r5-c28")
    drop_final_newline(cycle.root_path, "acks", "ack-000002.json")
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.boundary_validated is True
    assert report.outcome is None
    assert report.outcome != RecoveryOutcome.RECOVERY_COMPLETE
    assert report.full_protocol_outcome is None
    # закрытый перечень значений RecoveryOutcome — РОВНО нормативный
    assert {value.value for value in RecoveryOutcome} == \
        {"RECOVERY_COMPLETE", "RECOVERY_BLOCKED"}


def test_C24b_non_head_partial_ack_blocked_b31n(make_cycle, fake_api):
    """Дополнение C24: частичная форма ack-1 при существующем
    каноническом ack-2 — протоколом невозможна (B-1: никакой
    конвейеризации; следующий цикл не начинается до ACK_COMMIT), поэтому
    ack-2 ЗА валидированным кандидатом — неподтверждённый хвост →
    BLOCKED (H76-B-31N; кандидат зафиксирован, терминального принятия
    нет — fail-closed)."""
    cycle = _two_cycle_storage(make_cycle, "r5-c24b")
    # ack-000001 (НЕ голова по факту записи) — утрачен финальный newline
    drop_final_newline(cycle.root_path, "acks", "ack-000001.json")
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-31N"
    assert report.partial_ack_candidate is not None
    assert report.partial_ack_candidate.generation == 1
    assert report.confirmed_generation == 0

