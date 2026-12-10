# verification/h7_6_r5/test_startup_discovery.py
# SAMSUNG V4 CORE — H7.6 — R5 — ТЕСТЫ A: STARTUP / DISCOVERY (ТЗ §17.A)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY.
# Тестовый код пишет ТОЛЬКО в собственные синтетические хранилища.

import os

import pytest

from verification.h7_6_r5.conftest import (
    flush_cycle,
    flush_cycles,
    run_recovery,
    tree_snapshot,
    write_raw,
)
from durable_persistence.recovery import (
    INITIALIZE_NEW,
    RECOVER_EXISTING,
    RecoveryOutcome,
)


def test_A01_recover_existing_empty_root_blocked_b34n(make_storage,
                                                      fake_api):
    """A1: RECOVER_EXISTING + пустой корень → H76-B-34N →
    RECOVERY_BLOCKED; никаких изменений файлов (документ 2 §7 N1)."""
    root = make_storage("r5-a01")
    # пустой КОРЕНЬ без паспорта — строго по ТЗ («пустой корень»)
    import shutil
    shutil.rmtree(root.path)
    os.makedirs(root.path)
    before = tree_snapshot(root.path)
    report = run_recovery(root.path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.boundary_validated is False
    assert report.errors[0].h76_code == "H76-B-34N"
    assert [c.case_id for c in report.classification if c.applicable] \
        == ["N-17"]
    assert tree_snapshot(root.path) == before


def test_A02_initialize_new_never_calls_init_storage(make_storage,
                                                     fake_api):
    """A2: intent INITIALIZE_NEW не вызывает init_storage и не создаёт
    артефакты (план §14.3): пусто/не пусто/отсутствует — хранилище
    байт-идентично; владельческая диагностика выдана."""
    # существующее непустое хранилище
    root = make_storage("r5-a02-full")
    before = tree_snapshot(root.path)
    report = run_recovery(root.path, INITIALIZE_NEW, api=fake_api)
    assert report.outcome is None
    assert report.boundary_validated is False
    assert report.states_executed == ("STARTUP",)
    assert report.owner_diagnostics
    assert "C-9" in report.owner_diagnostics[0]
    assert tree_snapshot(root.path) == before

    # пустой каталог
    import shutil
    empty = root.path + "-empty"
    os.makedirs(empty)
    before = tree_snapshot(empty)
    report = run_recovery(empty, INITIALIZE_NEW, api=fake_api)
    assert report.owner_diagnostics
    assert "init_storage" in report.owner_diagnostics[0]
    assert tree_snapshot(empty) == before

    # несуществующий корень
    missing = root.path + "-missing"
    report = run_recovery(missing, INITIALIZE_NEW, api=fake_api)
    assert report.owner_diagnostics
    assert not os.path.exists(missing)


def test_A03_rerun_after_explicit_initialization_validated_k0(make_storage,
                                                              fake_api):
    """A3: повторный recovery после явной инициализации R3 → гейты
    вакуумно (K=0) → валидированная COMPLETE-граница (план §14.3)."""
    root = make_storage("r5-a03")
    report = run_recovery(root.path, RECOVER_EXISTING, api=fake_api)
    assert report.boundary_validated is True
    assert report.outcome is None
    assert report.confirmed_generation == 0
    assert report.next_generation == 1
    assert report.counters.acks_checked == 0
    assert set(report.per_journal_boundaries) == {"pj", "ej", "aj"}
    for entry in report.per_journal_boundaries.values():
        assert entry == (-1, None, None)
    # повторный запуск — идентичный результат
    again = run_recovery(root.path, RECOVER_EXISTING, api=fake_api)
    assert again == report


def test_A04_wrong_intent_valueerror(make_storage, fake_api):
    """A4: неправильный intent → стандартный ValueError ДО любого
    обращения к хранилищу (план §15 последняя строка; C-9)."""
    root = make_storage("r5-a04")
    before = tree_snapshot(root.path)
    with pytest.raises(ValueError):
        run_recovery(root.path, "AUTO_DETECT", api=fake_api)
    with pytest.raises(ValueError):
        run_recovery(root.path, None, api=fake_api)
    with pytest.raises(ValueError):
        run_recovery("", RECOVER_EXISTING, api=fake_api)
    assert tree_snapshot(root.path) == before


def test_A05_unknown_artifact_blocked_b28n(make_cycle, fake_api):
    """A5: неизвестный артефакт в корне → UnknownArtifactError →
    BLOCKED (H76-B-28N); автоматическое удаление запрещено."""
    cycle = make_cycle("r5-a05")
    flush_cycles(cycle, [{"pj": 2, "ej": 1, "aj": 1}])
    write_raw(cycle.root_path, "stray-owner-note.txt",
              payload=b"stray owner note\n")
    before = tree_snapshot(cycle.root_path)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-28N"
    assert report.errors[0].error_type == "UnknownArtifactError"
    assert "stray-owner-note.txt" in before  # файл остался на месте
    assert tree_snapshot(cycle.root_path) == before


def test_A06_witness_like_artifact_blocked_b28n(make_cycle, fake_api):
    """A6: witness-подобный файл → H76-B-28N (B-3/C-9: witness-каталог
    и witness-000000 отсутствуют в Mode N)."""
    cycle = make_cycle("r5-a06")
    flush_cycles(cycle, [{"pj": 1, "ej": 1, "aj": 1}])
    write_raw(cycle.root_path, "acks", "witness-000000.json",
              payload=b"{}\n")
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-28N"
    # witness-каталог в корне — тоже B-28N
    cycle2 = make_cycle("r5-a06b")
    flush_cycles(cycle2, [{"pj": 1, "ej": 1, "aj": 1}])
    witness_dir = os.path.join(cycle2.root_path, "witness")
    os.makedirs(witness_dir)
    report = run_recovery(cycle2.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.errors[0].h76_code == "H76-B-28N"


def test_A07_tmp_and_bak_blocked_b28n(make_cycle, fake_api):
    """A7: .tmp и .bak в дерево-зоне → H76-B-28N (документ 2 §1.2:
    временных имён в v1 не существует)."""
    cycle = make_cycle("r5-a07")
    flush_cycles(cycle, [{"pj": 1, "ej": 1, "aj": 1}])
    write_raw(cycle.root_path, "metadata", "metadata-000001.json.tmp",
              payload=b"{}\n")
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.errors[0].h76_code == "H76-B-28N"
    cycle2 = make_cycle("r5-a07b")
    flush_cycles(cycle2, [{"pj": 1, "ej": 1, "aj": 1}])
    write_raw(cycle2.root_path, "acks", "ack-000001.json.bak",
              payload=b"{}\n")
    report = run_recovery(cycle2.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.errors[0].h76_code == "H76-B-28N"


def test_A08_damaged_incident_record_warning_not_blocked(make_cycle,
                                                         fake_api):
    """A8: повреждённый incident record → ПРЕДУПРЕЖДЕНИЕ в отчёте, НЕ
    BLOCKED, без попыток исправления (Correction A-3; документ 5
    §9.1 п.3)."""
    cycle = make_cycle("r5-a08")
    flush_cycles(cycle, [{"pj": 1, "ej": 1, "aj": 1}])
    incidents = os.path.join(cycle.root_path, "incidents")
    os.makedirs(incidents)
    with open(os.path.join(incidents, "incident-000001.json"), "wb") as fh:
        fh.write(b"{not json at all")
    before = tree_snapshot(cycle.root_path)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.boundary_validated is True  # НЕ BLOCKED
    assert any("damaged incident record" in w for w in report.warnings)
    assert tree_snapshot(cycle.root_path) == before


def test_A09_storage_domain_unavailable_b37n(make_cycle, fake_api):
    """A9: недоступный storage domain (IO-отказ определения тома) →
    StorageIOError-семантика → BLOCKED (H76-B-37N; N-17)."""
    cycle = make_cycle("r5-a09")
    flush_cycles(cycle, [{"pj": 1, "ej": 1, "aj": 1}])
    fake_api.queue_failure("get_volume_information_w", 50)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].h76_code == "H76-B-37N"
    assert [c.case_id for c in report.classification if c.applicable] \
        == ["N-17"]


def test_A10_repeated_discovery_identical(make_cycle, fake_api):
    """A10: повторный discovery даёт ИДЕНТИЧНЫЙ результат
    (детерминизм; RECOVERY_STATE_MACHINE §5)."""
    cycle = make_cycle("r5-a10")
    flush_cycles(cycle, [{"pj": 2, "ej": 2, "aj": 1},
                         {"pj": 1, "ej": 3, "aj": 2}])
    first = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    second = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert first == second
    # и на BLOCKED-случае
    write_raw(cycle.root_path, "stray.txt", payload=b"junk\n")
    first = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    second = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert first == second
