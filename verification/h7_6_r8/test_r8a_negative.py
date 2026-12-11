# verification/h7_6_r8/test_r8a_negative.py
# SAMSUNG V4 CORE — H7.6 — R8-A — ДОПОЛНИТЕЛЬНЫЙ NEGATIVE TEST:
# ВНЕШНЯЯ ПОДМЕНА СОДЕРЖИМОГО АРТЕФАКТА ПОСЛЕ KILL, ДО RECOVERY
# (ТЗ R8-A §7)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Сценарий ТЗ §7: после завершения дочернего процесса (реальный
# process-kill в контрольной точке) и ДО запуска recovery выполняется
# ВНЕШНЯЯ подмена содержимого артефакта (это и есть предмет негативного
# теста §7; подмена выполняется ТЕСТОМ, никак не production-кодом).
#
# Ожидаемый результат (ТЗ §7):
#   * recovery обнаруживает нарушение целостности;
#   * результат BLOCKED;
#   * никакого тихого восстановления;
#   * никакого автоматического исправления;
#   * никакого удаления/перезаписи;
#   * никакого ложного RECOVERY_COMPLETE.
#
# Подмена выполняется в ОТДЕЛЬНОМ временном root (изоляция fixture
# r8a_scope); существующие тестовые сценарии R2–R7 не затрагиваются.
# Способ подмены — канонически-валидная перезапись содержимого
# (json.loads → правка значения → canonical_bytes H2): файл остаётся
# корректным каноническим документом, но его content-hash отличается от
# привязанного в подтверждённом ACK — это прямая проверка
# hash-детекции целостности (документ 2 §7 N3; N-14), а не парсерной.

import json
import os

import pytest

import crash_harness

pytestmark = [pytest.mark.h7_6_r8]

_META_K = "metadata/metadata-000001.json"
_ACK_K = "acks/ack-000001.json"


def _canonical_rewrite_tamper(physical_root, rel_path):
    """Внешняя подмена содержимого артефакта: канонически-валидный
    документ с ИЗМЕНЁННЫМ содержимым (content-hash изменится, форма —
    нет). canonical_bytes — публичная поверхность сериализации R4
    (h2-canonical форма). Возвращает (sha256 до, sha256 после)."""
    from durable_persistence.flush.serialization import canonical_bytes
    from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical \
        import canonical_sha256
    path = os.path.join(physical_root, rel_path)
    with open(path, "rb") as handle:
        raw = handle.read()
    before = canonical_sha256(json.loads(raw.decode("utf-8")))
    document = json.loads(raw.decode("utf-8"))
    # Правка содержимого: заметная замена значения в подтверждённой
    # границе metadata(K) (нормативно невоспроизводимая примитивом R2 —
    # write-once; только внешнее вмешательство, U6/L-14).
    document["journals"]["pj"]["last_record_index"] = \
        document["journals"]["pj"]["last_record_index"] + 1000
    payload = canonical_bytes(document)
    with open(path, "wb") as handle:
        handle.write(payload)
    after = canonical_sha256(json.loads(payload.decode("utf-8")))
    assert before != after
    return before, after


def _append_byte_tamper(physical_root, rel_path):
    """Внешняя подмена содержимого артефакта: байтовая правка тела
    (форма перестаёт быть канонической). Возвращает (raw до, raw
    после)."""
    path = os.path.join(physical_root, rel_path)
    with open(path, "rb") as handle:
        raw = handle.read()
    mutated = bytearray(raw)
    mutated[len(mutated) // 2] ^= 0x01
    with open(path, "wb") as handle:
        handle.write(bytes(mutated))
    return raw, bytes(mutated)


def _applicable_case_ids(report):
    return tuple(entry.case_id for entry in report.classification
                 if entry.applicable)


def test_external_tamper_of_confirmed_metadata_after_kill_is_blocked(
        r8a_scope, r8a_corpus):
    """ТЗ §7 (основной негативный сценарий): kill в контрольной точке
    фазы 3 (AJ) → внешняя канонически-валидная подмена содержимого
    ПОДТВЕРЖДЁННОГО metadata-000001.json → recovery → BLOCKED
    (H76-B-33N, N-14), никакого тихого восстановления, никакого
    исправления/удаления/перезаписи, никакого ложного
    RECOVERY_COMPLETE."""
    from durable_persistence.recovery import RecoveryOutcome

    r6 = crash_harness.load_r6_conftest()
    result = crash_harness.run_kill_scenario(
        r6,
        base_dir=r8a_scope.base_dir,
        cwd=r8a_scope.cwd,
        checkpoint_id="phase_3_aj_after_write_segment",
        repeat_index=1,
        corpus=r8a_corpus,
        recover=False,
    )
    # Дочерний процесс принудительно завершён, хвост поколения G=2
    # присутствует, граница K=1 подтверждена:
    assert result.child_returncode == (1 if os.name == "nt" else -9)
    assert _META_K in result.snapshot_after_kill
    assert "journals/audit_journal/segment-000002-0001.json" \
        in result.snapshot_after_kill
    assert _ACK_K in result.snapshot_after_kill

    # ВНЕШНЯЯ подмена подтверждённого артефакта ДО recovery (ТЗ §7):
    _canonical_rewrite_tamper(result.physical_root, _META_K)
    snapshot_after_tamper = crash_harness.snapshot_tree(
        result.physical_root)
    assert snapshot_after_tamper != result.snapshot_after_kill, (
        "tamper must be externally applied before recovery")

    # Настоящее recovery R5→R6→R7 поверх подменённого хранилища:
    api = crash_harness.platform_api(r6)
    recovery = crash_harness.run_full_recovery(
        r6, api, result.storage_root, r8a_corpus)
    snapshot_after_recovery = crash_harness.snapshot_tree(
        result.physical_root)

    r5 = recovery["r5"]
    final = recovery["final"]

    # Обнаружение нарушения целостности → BLOCKED:
    assert final is None, "no false RECOVERY_COMPLETE after tampering"
    assert r5.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert r5.boundary_validated is False
    assert r5.errors and r5.errors[0].h76_code == "H76-B-33N"
    assert "N-14" in _applicable_case_ids(r5), (
        "confirmed-metadata content-hash mismatch must classify as "
        "N-14 (metadata exists, digest mismatch)")
    assert r5.partial_ack_candidate is None

    # Никакого тихого восстановления/исправления/удаления/перезаписи:
    assert snapshot_after_recovery == snapshot_after_tamper, (
        "recovery must not modify, repair, delete or rewrite any "
        "artifact")


def test_external_tamper_of_tail_segment_after_kill_is_blocked(
        r8a_scope, r8a_corpus):
    """ТЗ §7 (дополнительный подслучай): kill перед ACK_COMMIT →
    внешняя байтовая подмена ХВОСТОВОГО сегмента поколения G → recovery
    → BLOCKED (H76-B-31N, неподтверждённый хвост), никакого
    автоматического исправления/удаления, никакого ложного
    RECOVERY_COMPLETE; подменённые байты остаются на месте."""
    from durable_persistence.recovery import RecoveryOutcome

    r6 = crash_harness.load_r6_conftest()
    result = crash_harness.run_kill_scenario(
        r6,
        base_dir=r8a_scope.base_dir,
        cwd=r8a_scope.cwd,
        checkpoint_id="phase_5a_verify0_after_verify",
        repeat_index=1,
        corpus=r8a_corpus,
        recover=False,
    )
    assert result.child_returncode == (1 if os.name == "nt" else -9)
    tail_rel = "journals/audit_journal/segment-000002-0001.json"
    assert tail_rel in result.snapshot_after_kill

    # ВНЕШНЯЯ байтовая подмена хвостового артефакта ДО recovery:
    _append_byte_tamper(result.physical_root, tail_rel)
    snapshot_after_tamper = crash_harness.snapshot_tree(
        result.physical_root)

    api = crash_harness.platform_api(r6)
    recovery = crash_harness.run_full_recovery(
        r6, api, result.storage_root, r8a_corpus)
    snapshot_after_recovery = crash_harness.snapshot_tree(
        result.physical_root)

    r5 = recovery["r5"]
    final = recovery["final"]

    assert final is None
    assert r5.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert r5.errors and r5.errors[0].h76_code == "H76-B-31N"
    applicable = _applicable_case_ids(r5)
    assert "N-04" in applicable and "N-15" in applicable
    assert r5.confirmed_generation == 1
    assert r5.confirmed_generation != 2
    assert r5.partial_ack_candidate is None

    # Хвост не удалён и не исправлен — подменённые байты на месте:
    assert snapshot_after_recovery == snapshot_after_tamper
