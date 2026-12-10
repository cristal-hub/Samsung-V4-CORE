# verification/h7_6_r5/test_correction_r5a.py
# SAMSUNG V4 CORE — H7.6 — CORRECTION R5-A — РЕГРЕССИОННЫЕ ТЕСТЫ
# (CORRECTION A: семантика кандидата N-07(в); CORRECTION B: полный
# инвентарь при RECOVERY_BLOCKED на N0)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY.
# Тестовый код пишет ТОЛЬКО в собственные синтетические хранилища.

import os

import pytest

from verification.h7_6_r5.conftest import (
    drop_final_newline,
    flush_cycles,
    read_json,
    run_recovery,
    tree_snapshot,
    write_raw,
)
from durable_persistence.recovery import (
    RECOVER_EXISTING,
    RecoveryOutcome,
)


def _two_cycle(cycle):
    flush_cycles(cycle, [{"pj": 2, "ej": 2, "aj": 2},
                         {"pj": 1, "ej": 1, "aj": 1}])
    return cycle


# --- CORRECTION A: N-07(в) не подтверждается преждевременно -------------------


def test_CA1_candidate_G_not_confirmed_boundary(make_cycle, fake_api):
    """CORRECTION A §3: кандидат N-07(в) поколения G=2, прошедший
    N2–N4, НЕ включается в подтверждённую границу: confirmed = K = 1,
    next = G = 2, границы — подтверждённой границы K; кандидат
    отдельно в partial_ack_candidate; RECOVERY_COMPLETE не эмитируется;
    байты частичного ACK не изменяются."""
    cycle = _two_cycle(make_cycle("r5-ca1"))
    drop_final_newline(cycle.root_path, "acks", "ack-000002.json")
    after_truncation = tree_snapshot(cycle.root_path)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    # 1) результат N2–N4 кандидата сохранён (диагностический)
    assert report.partial_ack_candidate is not None
    assert report.partial_ack_candidate.generation == 2
    assert report.partial_ack_candidate.cascade_passed is True
    # 2) кандидат НЕ включён в подтверждённую границу
    assert report.confirmed_generation == 1
    # 3) next_generation — поколение кандидата G, НЕ G+1
    assert report.next_generation == 2
    # 4) boundary_validated не представляет кандидата как подтверждение
    assert report.boundary_validated is True
    assert report.outcome is None
    assert report.full_protocol_outcome is None
    # 5) per_journal_boundaries — подтверждённой границы K (ack-000001)
    confirmed_ack = read_json(cycle.root_path, "acks", "ack-000001.json")
    for key in ("pj", "ej", "aj"):
        entry = confirmed_ack["confirmed_boundary"][key]
        assert report.per_journal_boundaries[key] == (
            entry["last_record_index"],
            entry["last_segment_name"],
            entry["last_segment_digest"],
        )
    # 6) отчёт явно различает: пройдено N2–N4; полный каскад N2–N6 НЕ
    #    выполнен; кандидат НЕ принят; запись после ACK не разрешена
    statements = " | ".join(report.honest_statements)
    assert "N2–N4" in statements and "ДИАГНОСТИЧЕСКИ" in statements
    assert "N2–N6 НЕ выполнен" in statements
    assert "НЕ принят как подтверждённое поколение" in statements
    assert "RecoveryOutcome.RECOVERY_COMPLETE" in statements
    assert "НЕ разрешается этим результатом R5" in statements
    assert any("§19.7" in s for s in report.honest_statements)
    # 7) закрытая классификация: applicable — РОВНО N-07
    assert [c.case_id for c in report.classification if c.applicable] \
        == ["N-07"]
    # 8) байты частичного ACK не изменяются (write-once; §3 п.9)
    after = tree_snapshot(cycle.root_path)
    assert after["acks/ack-000002.json"] == \
        after_truncation["acks/ack-000002.json"]


def test_CA2_clean_boundary_unchanged_without_candidate(make_cycle,
                                                        fake_api):
    """CORRECTION A §5: обычная чистая граница без кандидата не
    изменила поведение: confirmed = K = 2, next = 3, кандидат
    отсутствует."""
    cycle = _two_cycle(make_cycle("r5-ca2"))
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.boundary_validated is True
    assert report.confirmed_generation == 2
    assert report.next_generation == 3
    assert report.partial_ack_candidate is None
    assert report.outcome is None
    assert [c.case_id for c in report.classification if c.applicable] \
        == ["N-01", "N-08", "N-16"]


def test_CA3_candidate_cascade_failure_still_blocked(make_cycle,
                                                     fake_api):
    """CORRECTION A §5: отказ N2/N3/N4 кандидата по-прежнему приводит
    к BLOCKED (H76-B-33N; документ 2 §1.2/§8 N-07(в))."""
    cycle = _two_cycle(make_cycle("r5-ca3"))
    # изменён байт тела частичной формы → зонд строгого парсера отказал
    from verification.h7_6_r5.conftest import read_raw, write_raw
    raw = read_raw(cycle.root_path, "acks", "ack-000002.json")
    body = raw[:-1]
    damaged = body[:-2] + bytes([body[-2] ^ 0x20]) + body[-1:]
    write_raw(cycle.root_path, "acks", "ack-000002.json", payload=damaged)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-33N"
    assert report.boundary_validated is False


def test_CA4_candidate_at_first_generation_zero_boundary(make_cycle,
                                                         fake_api):
    """CORRECTION A §3 при K=0: кандидат G=1 (частичный ack-000001) →
    confirmed = 0, next = 1, нулевые границы Q2."""
    cycle = make_cycle("r5-ca4")
    flush_cycles(cycle, [{"pj": 2, "ej": 2, "aj": 2}])
    drop_final_newline(cycle.root_path, "acks", "ack-000001.json")
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.boundary_validated is True
    assert report.confirmed_generation == 0
    assert report.next_generation == 1
    assert report.partial_ack_candidate.generation == 1
    assert report.partial_ack_candidate.cascade_passed is True
    for entry in report.per_journal_boundaries.values():
        assert entry == (-1, None, None)


def test_CA5_artifacts_beyond_candidate_generation_tail(make_cycle,
                                                        fake_api):
    """CORRECTION A: диагностическая граница кандидата G: артефакты
    ЗА G — неподтверждённый хвост → BLOCKED (H76-B-31N)."""
    cycle = _two_cycle(make_cycle("r5-ca5"))
    drop_final_newline(cycle.root_path, "acks", "ack-000002.json")
    write_raw(cycle.root_path, "journals", "position_journal",
              "segment-000003-0001.json",
              payload=b'{"segment_schema_version": 1}\n')
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-31N"
    assert report.confirmed_generation == 1


# --- CORRECTION B: полный инвентарь при RECOVERY_BLOCKED на N0 ---------------


def _assert_blocked_b28n(report):
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-28N"
    assert report.errors[0].error_type == "UnknownArtifactError"


def test_CB1_unknown_file_in_root_full_inventory(make_cycle, fake_api):
    """CORRECTION B §5: неизвестный файл в корне → BLOCKED; инвентарь
    содержит ВСЕ записи корня и собранные поддеревья (metadata/acks)."""
    cycle = _two_cycle(make_cycle("r5-cb1"))
    write_raw(cycle.root_path, "stray-owner-note.txt",
              payload=b"stray\n")
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    _assert_blocked_b28n(report)
    inv = report.inventory
    assert set(inv.root_entries) == {
        "storage_format.json", "journals", "metadata", "acks",
        "snapshots", "stray-owner-note.txt"}
    assert len(inv.metadata_names) == 2
    assert len(inv.ack_names) == 2
    assert set(inv.segment_names) == {"pj", "ej", "aj"}
    assert inv.uninventoried_paths == ()
    # причина BLOCKED сохранена
    assert "stray-owner-note.txt" in report.errors[0].message


def test_CB2_unknown_file_in_journals_dir(make_cycle, fake_api):
    """CORRECTION B §5: неизвестный файл в journals/ → BLOCKED;
    journals_entries содержит его И три каталога журналов; сегменты
    журналов собраны."""
    cycle = _two_cycle(make_cycle("r5-cb2"))
    write_raw(cycle.root_path, "journals", "junk.txt", payload=b"junk\n")
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    _assert_blocked_b28n(report)
    inv = report.inventory
    assert set(inv.journals_entries) == {
        "position_journal", "execution_journal", "audit_journal",
        "junk.txt"}
    assert len(inv.segment_names["pj"]) == 2
    assert len(inv.metadata_names) == 2
    assert len(inv.ack_names) == 2
    assert "junk.txt" in report.errors[0].message


def test_CB3_unknown_file_inside_journal_subdir(make_cycle, fake_api):
    """CORRECTION B §5: неизвестный файл (вне закрытого шаблона
    сегмента) внутри одного из трёх журналов → BLOCKED; собранные
    валидные имена сегментов этого журнала присутствуют в инвентаре
    (собрано ДО отказа)."""
    cycle = _two_cycle(make_cycle("r5-cb3"))
    write_raw(cycle.root_path, "journals", "position_journal",
              "junk.txt", payload=b"junk\n")
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    _assert_blocked_b28n(report)
    inv = report.inventory
    assert len(inv.segment_names["pj"]) == 2  # валидные имена собраны
    assert "journals/position_journal" in report.errors[0].message
    assert "junk.txt" in report.errors[0].message
    assert len(inv.metadata_names) == 2
    assert len(inv.ack_names) == 2


def test_CB4_unknown_file_in_metadata_dir(make_cycle, fake_api):
    """CORRECTION B §5: неизвестный файл в metadata/ → BLOCKED;
    metadata_names содержит собранные валидные имена, ack_names также
    собраны (обход не останавливался на первом нарушении)."""
    cycle = _two_cycle(make_cycle("r5-cb4"))
    write_raw(cycle.root_path, "metadata", "metadata-000001.json.tmp",
              payload=b"{}\n")
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    _assert_blocked_b28n(report)
    inv = report.inventory
    assert set(inv.metadata_names) == {
        "metadata-000001.json", "metadata-000002.json"}
    assert len(inv.ack_names) == 2
    assert "metadata-000001.json.tmp" in report.errors[0].message


def test_CB5_unknown_file_in_acks_dir(make_cycle, fake_api):
    """CORRECTION B §5: неизвестный файл в acks/ → BLOCKED; ack_names
    содержит собранные валидные имена; metadata также собраны."""
    cycle = _two_cycle(make_cycle("r5-cb5"))
    write_raw(cycle.root_path, "acks", "ack-000001.json.bak",
              payload=b"{}\n")
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    _assert_blocked_b28n(report)
    inv = report.inventory
    assert set(inv.ack_names) == {
        "ack-000001.json", "ack-000002.json"}
    assert len(inv.metadata_names) == 2
    assert "ack-000001.json.bak" in report.errors[0].message


def test_CB6_unavailable_nested_directory_honest(make_cycle, fake_api,
                                                 monkeypatch):
    """CORRECTION B §5: недоступный вложенный каталог → BLOCKED
    (H76-B-37N); недоступный каталог НЕ выдаётся за успешно
    инвентаризированный пустой: он честно помечен в
    uninventoried_paths, остальные поддеревья собраны."""
    cycle = _two_cycle(make_cycle("r5-cb6"))
    real_listdir = os.listdir

    def failing_listdir(path):
        if os.path.basename(str(path)) == "acks":
            raise PermissionError(13, "Permission denied (fault "
                                      "injection)", str(path))
        return real_listdir(path)

    monkeypatch.setattr(os, "listdir", failing_listdir)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    monkeypatch.undo()
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-37N"
    inv = report.inventory
    # честная пометка: каталог недоступен, НЕ пуст
    assert "acks" in inv.uninventoried_paths
    assert inv.ack_names == ()
    # остальные поддеревья инвентаризированы
    assert len(inv.metadata_names) == 2
    assert len(inv.segment_names["pj"]) == 2
    assert len(inv.root_entries) == 5
    # исходная причина BLOCKED сохранена (PathUnavailableError)
    assert report.errors[0].error_type == "PathUnavailableError"
    assert any("could not be inventoried" in w for w in report.warnings)


def test_CB7_missing_required_directory_honest(make_cycle, fake_api):
    """CORRECTION B §5: отсутствующий обязательный каталог → BLOCKED
    (H76-B-01N, StructureInvalidError R3); отсутствие честно отражено
    в uninventoried_paths, остальные поддеревья собраны; исходный
    H76-код сохранён."""
    cycle = _two_cycle(make_cycle("r5-cb7"))
    import shutil
    shutil.rmtree(os.path.join(cycle.root_path, "metadata"))
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-01N"
    inv = report.inventory
    assert "metadata" in inv.uninventoried_paths
    assert inv.metadata_names == ()
    assert len(inv.ack_names) == 2
    assert len(inv.segment_names["pj"]) == 2


def test_CB8_blocked_inventory_deterministic(make_cycle, fake_api):
    """CORRECTION B: повторный BLOCKED при отказе N0 даёт идентичный
    отчёт (детерминированный порядок имён)."""
    cycle = _two_cycle(make_cycle("r5-cb8"))
    write_raw(cycle.root_path, "journals", "junk.txt", payload=b"junk\n")
    first = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    second = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert first == second


def test_CB9_read_only_invariant_on_blocked_n0(make_cycle, fake_api):
    """CORRECTION B: read-only регрессия на BLOCKED-пути N0: дерево
    байт-идентично, никаких новых файлов, write API не вызывались."""
    cycle = _two_cycle(make_cycle("r5-cb9"))
    write_raw(cycle.root_path, "journals", "junk.txt", payload=b"junk\n")
    before = tree_snapshot(cycle.root_path)
    calls_before = fake_api.create_calls
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert fake_api.create_calls == calls_before
    after = tree_snapshot(cycle.root_path)
    assert set(after) == set(before)
    for name in before:
        assert after[name] == before[name]
