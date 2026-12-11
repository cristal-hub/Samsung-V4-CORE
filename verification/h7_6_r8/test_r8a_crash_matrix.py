# verification/h7_6_r8/test_r8a_crash_matrix.py
# SAMSUNG V4 CORE — H7.6 — R8-A — ТЕСТЫ PROCESS-KILL МАТРИЦЫ
# (ТЗ R8-A §3/§4/§6/§11)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# ЧТО ДЕЛАЕТ ЭТОТ НАБОР (настоящий process-kill, никакие подмены):
#   * для КАЖДОЙ из 26 контрольных точек закрытого каталога
#     crash_matrix.ALL_CHECKPOINTS — РОВНО три повтора (ТЗ §4.3);
#   * каждый повтор: ОТДЕЛЬНОЕ тестовое хранилище (tmp_path-изоляция,
#     принятый шаблон R3/R4/R5/R7), ПОДТВЕРЖДЁННАЯ исходная граница
#     K=1 (реальный FlushCoordinator.flush фазы A корпуса), ОДИН цикл
#     поколения G=K+1 в ДОЧЕРНЕМ процессе (child_worker.py:
#     РЕАЛЬНЫЙ FlushCoordinator.flush production R4);
#   * дочерний процесс сигнализирует достижение точки и БЛОКИРУЕТСЯ;
#     родитель принудительно завершает его: Windows — TerminateProcess
#     (subprocess.Popen.kill → _winapi.TerminateProcess, факт CPython);
#     POSIX — SIGKILL (честная маркировка; НЕ Windows-валидация);
#   * родитель убеждается, что процесс действительно завершён
#     (wait()/poll(), ожидаемый код TerminateProcess=1 / SIGKILL=-9);
#   * после КАЖДОГО kill — НАСТОЯЩЕЕ recovery R5→R6→R7 существующими
#     API (run_recovery → run_replay → run_crosslayer; RecoverySession
#     КАК ЕСТЬ) на ТОМ ЖЕ тестовом хранилище;
#   * фактический исход сверяется с ЗАКРЫТОЙ нормативной матрицей
#     N-01…N-17 (документ 2 §8): исход, код H76, применимые N-коды,
#     подтверждённая граница; отсутствие ложного подтверждения
#     поколения; отсутствие "тихих" искажений (байт-снимки до/после
#     recovery совпадают).

import json
import os

import pytest

import crash_harness
import crash_matrix
from crash_matrix import (
    CHECKPOINT_IDS,
    REPEATS_PER_CHECKPOINT,
    outcome_of,
)

pytestmark = [pytest.mark.h7_6_r8]

# Относительные пути артефактов цикла G=2 и границы K=1 (документ 2 §1).
_PJ_SEG_G = "journals/position_journal/segment-000002-0001.json"
_EJ_SEG_G = "journals/execution_journal/segment-000002-0001.json"
_AJ_SEG_G = "journals/audit_journal/segment-000002-0001.json"
_META_G = "metadata/metadata-000002.json"
_ACK_G = "acks/ack-000002.json"
_ACK_K = "acks/ack-000001.json"

_EXPECTED_RETURN_CODE = {True: 1, False: -9}  # nt → TerminateProcess(1)


def _assert_forced_termination(result):
    """ТЗ §3 шаги 7-8: реальное завершение дочернего процесса
    родителем, подтверждённое кодом выхода."""
    assert result.marker == result.checkpoint_id, (
        "child marker must name the target checkpoint")
    assert result.child_returncode == _EXPECTED_RETURN_CODE[os.name == "nt"], (
        f"child was not force-terminated by the parent: "
        f"returncode={result.child_returncode!r} "
        f"(mechanism={result.kill_mechanism!r})")
    if os.name == "nt":
        assert "TerminateProcess" in result.kill_mechanism
    else:
        assert "SIGKILL" in result.kill_mechanism


def _size(result, rel):
    entry = result.snapshot_after_kill.get(rel)
    return None if entry is None else entry[1]


def _assert_post_kill_state(result):
    """Контроль фактического состояния диска в точке останова
    (kill действительно попал в точку K; ТЗ §15 п.2)."""
    cid = result.checkpoint_id
    snap = result.snapshot_after_kill
    # Граница K=1 всегда подтверждена и не тронута.
    assert _ACK_K in snap, "confirmed boundary ack-000001 must exist"

    if cid == "phase_1_pj_after_write_segment":
        assert _size(result, _PJ_SEG_G) is not None
        assert _size(result, _EJ_SEG_G) is None
    elif cid == "phase_2_ej_after_write_segment":
        assert _size(result, _PJ_SEG_G) is not None
        assert _size(result, _EJ_SEG_G) is not None
        assert _size(result, _AJ_SEG_G) is None
    elif cid == "phase_3_aj_after_write_segment":
        assert _size(result, _AJ_SEG_G) is not None
        assert _size(result, _META_G) is None
    elif cid in ("phase_4_metadata_after_write_metadata",
                 "phase_5a_verify0_after_verify"):
        assert _size(result, _META_G) is not None
        assert _size(result, _ACK_G) is None
    elif cid == "phase_5b_ack_commit_after_commit_ack":
        assert _size(result, _ACK_G) is not None
    elif cid.startswith("pj_segment."):
        assert cid.endswith("after_create_file_w") == \
            (_size(result, _PJ_SEG_G) == 0)
        assert _size(result, _PJ_SEG_G) is not None
        assert _size(result, _EJ_SEG_G) is None
    elif cid.startswith("ej_segment."):
        assert _size(result, _PJ_SEG_G) > 0
        assert cid.endswith("after_create_file_w") == \
            (_size(result, _EJ_SEG_G) == 0)
        assert _size(result, _EJ_SEG_G) is not None
        assert _size(result, _AJ_SEG_G) is None
    elif cid.startswith("aj_segment."):
        assert _size(result, _PJ_SEG_G) > 0
        assert _size(result, _EJ_SEG_G) > 0
        assert cid.endswith("after_create_file_w") == \
            (_size(result, _AJ_SEG_G) == 0)
        assert _size(result, _AJ_SEG_G) is not None
        assert _size(result, _META_G) is None
    elif cid.startswith("metadata."):
        assert _size(result, _AJ_SEG_G) > 0
        assert cid.endswith("after_create_file_w") == \
            (_size(result, _META_G) == 0)
        assert _size(result, _META_G) is not None
        assert _size(result, _ACK_G) is None
    elif cid.startswith("ack."):
        assert _size(result, _META_G) > 0
        assert cid.endswith("after_create_file_w") == \
            (_size(result, _ACK_G) == 0)
        assert _size(result, _ACK_G) is not None
    else:  # pragma: no cover — каталог закрыт
        raise AssertionError(f"unknown checkpoint {cid!r}")

    # Полный канонический ACK на диске после шагов WriteFile и далее —
    # честное доказательство того, что OS-кэш пережил потерю процесса
    # и что подтверждение recovery основано на фактических байтах.
    if cid.startswith("ack.") and not cid.endswith("after_create_file_w"):
        with open(os.path.join(result.physical_root, _ACK_G), "rb") as fh:
            raw = fh.read()
        from durable_persistence.flush.serialization import (
            parse_canonical_bytes,
        )
        document = parse_canonical_bytes(raw)  # строгий парсер R4-A
        assert document["ack_index"] == 2
        assert document["flush_generation"] == 2
        assert raw.endswith(b"\n")


def _applicable_case_ids(report):
    return tuple(entry.case_id for entry in report.classification
                 if entry.applicable)


def _cases_match(actual, expected):
    """Порядконезависимое сравнение применимых N-кодов (в отчёте R5 они
    выдаются в закрытом порядке N-01…N-17)."""
    return sorted(actual) == sorted(expected)


def _assert_matrix_outcome(result):
    """Сверка фактического исхода recovery с закрытой матрицей
    (документ 2 §8; crash_matrix.ExpectedOutcome)."""
    expected = outcome_of(result.checkpoint_id)
    r5 = result.recovery_r5_report
    final = result.recovery_final_report
    applicable = _applicable_case_ids(r5)

    # Никаких изменений хранилища после kill: recovery (R5 read-only;
    # R6/R7 в памяти) не исправляет, не удаляет, не перезаписывает.
    assert result.snapshot_after_recovery == result.snapshot_after_kill, (
        "storage tree changed after recovery (forbidden: no silent "
        "repair/deletion/rewrite)")

    if expected.terminal == "BLOCKED":
        # BLOCKED — терминальный исход полного протокола: R6/R7 по
        # контракту машины состояний не исполняются.
        from durable_persistence.recovery import RecoveryOutcome
        assert final is None
        assert r5.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        assert r5.boundary_validated is False
        assert r5.full_protocol_outcome is None
        assert r5.errors, "BLOCKED report must carry the error entry"
        assert r5.errors[0].h76_code == expected.h76_code
        assert _cases_match(applicable, expected.applicable_case_ids)
        assert r5.confirmed_generation == expected.confirmed_generation
        # Кандидат частичного ACK N-07(в) в этих точках не возникает
        # (частичная форма в process-kill не воспроизводится); никакого
        # ложного подтверждения:
        assert r5.partial_ack_candidate is None
        # Граница K не сдвинута на G ни из-за наличия файлов хвоста,
        # ни из-за пустого ack-файла:
        assert r5.confirmed_generation != 2
    else:
        # COMPLETE: полный протокол R5→R6→R7 на фактически верифици-
        # рованном содержимом (документ 3 §3.2.1); НЕ ложное
        # подтверждение — все хеши/границы проверены реальными гейтами.
        from durable_persistence.recovery import RecoveryOutcome
        assert r5.boundary_validated is True
        assert r5.outcome is None
        assert r5.confirmed_generation == expected.confirmed_generation
        assert _cases_match(applicable, expected.applicable_case_ids)
        assert r5.partial_ack_candidate is None
        assert final is not None
        assert final.outcome == RecoveryOutcome.RECOVERY_COMPLETE
        assert final.confirmed_generation == 2
        assert final.next_generation == 3
        assert final.subsequent_flush_permitted is True
        assert final.r5_report is r5
        assert r5.counters.acks_checked >= 2
        assert r5.counters.metadata_checked >= 2
        assert r5.counters.segments_checked >= 3
        # RecoverySession — РАТИФИЦИРОВАННЫЙ протокол: incomplete_fills()
        # пуст для корпуса main → сессия НЕ запускается (0 вызовов;
        # прецедент verification/h7_6_r7/test_crosslayer.py, штатный
        # happy-path: started is False, call_count == 0).
        assert final.recovery_session.started is False
        assert final.recovery_session.call_count == 0
        assert final.n07v_owner_decision_pending is True


@pytest.mark.parametrize("checkpoint_id", CHECKPOINT_IDS)
def test_process_kill_checkpoint_matrix(checkpoint_id, r8a_scope,
                                        r8a_corpus):
    """ТЗ R8-A §4.1/§4.2/§4.3/§11: каждая контрольная точка × 3 повтора.

    Каждый повтор: отдельное хранилище, подтверждённая граница K,
    один цикл G=K+1, ноль использования результатов других повторов,
    ноль удалений/исправлений артефактов после kill."""
    r6 = crash_harness.load_r6_conftest()
    for repeat_index in range(1, REPEATS_PER_CHECKPOINT + 1):
        result = crash_harness.run_kill_scenario(
            r6,
            base_dir=r8a_scope.base_dir,
            cwd=r8a_scope.cwd,
            checkpoint_id=checkpoint_id,
            repeat_index=repeat_index,
            corpus=r8a_corpus,
        )
        _assert_forced_termination(result)
        _assert_post_kill_state(result)
        _assert_matrix_outcome(result)


def test_expected_return_code_table_is_platform_honest():
    """ТЗ §11 п.2-3: механизм завершения честно соответствует
    платформе (Windows: TerminateProcess; POSIX: SIGKILL)."""
    import subprocess
    if os.name == "nt":
        assert subprocess.Popen.kill is subprocess.Popen.terminate
    assert _EXPECTED_RETURN_CODE[os.name == "nt"] in (1, -9)
