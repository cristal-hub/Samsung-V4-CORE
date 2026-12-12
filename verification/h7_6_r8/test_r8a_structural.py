# verification/h7_6_r8/test_r8a_structural.py
# SAMSUNG V4 CORE — H7.6 — R8-A — СТРУКТУРНЫЕ ТЕСТЫ БЕЗОПАСНОСТИ
# (ТЗ R8-A §4.2/§8/§9/§11; прецедент структурных тестов R5/R7)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Проверки:
#   1. Механизм kill подтверждён ИСХОДНЫМ КОДОМ CPython: на Windows
#      subprocess.Popen.kill == terminate → _winapi.TerminateProcess;
#      на POSIX kill → send_signal(SIGKILL) (честная маркировка:
#      POSIX-прогон НЕ является Windows-валидацией — ТЗ §11);
#   2. Дочерний test-worker не содержит запрещённых подмен process-kill
#      (os._exit, mock, monkeypatch, finally-имитации, graceful
#      shutdown, self-exit в контрольной точке);
#   3. Harness использует ТОЛЬКО существующие test seams R2–R4
#      (api= конструкторов store'ов → _api примитива R2;
#      segment_store=/metadata_store=/ack_store=/verify0= конструктора
#      FlushCoordinator) и не патчит production-модули;
#   4. Матрица ожидаемых исходов замкнута и согласована с закрытой
#      нормативной классификацией N-01…N-17 (tail_classification.
#      CLOSED_CASE_IDS production R5 — документ 2 §8); никаких новых
#      N-кодов/исходов;
#   5. Каталог точек соответствует ТЗ §4.1/§4.2: 6 фазовых точек +
#      4 шага × 5 артефактов; повторов не менее трёх;
#   6. Пакет R8 не содержит production-кода и не размещает артефакты
#      вне своей области.

import inspect
import os
import subprocess

import pytest

import crash_harness
import crash_matrix
from crash_matrix import (
    ALL_CHECKPOINTS,
    CHECKPOINT_IDS,
    DWO_ARTIFACTS,
    DWO_STEPS,
    PHASE_CHECKPOINTS,
    REPEATS_PER_CHECKPOINT,
)

pytestmark = [pytest.mark.h7_6_r8]

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.dirname(os.path.dirname(_THIS_DIR))

_CHILD_WORKER = os.path.join(_THIS_DIR, "child_worker.py")
_CRASH_HARNESS = os.path.join(_THIS_DIR, "crash_harness.py")
_CRASH_MATRIX = os.path.join(_THIS_DIR, "crash_matrix.py")


def _read(path):
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def _code_tokens(source):
    """Код модуля без комментариев и строковых литералов (tokenize):
    структурные запреты проверяются только по РЕАЛЬНОМУ коду, а не по
    докстрингам/комментариям, где имена запрещённых механизмов входят в
    НАРРАТИВНЫЙ текст требований."""
    import io
    import tokenize as _tokenize
    parts = []
    for token in _tokenize.generate_tokens(
            io.StringIO(source).readline):
        if token.type in (_tokenize.COMMENT, _tokenize.STRING):
            continue
        parts.append(token.string)
    return "".join(parts)


def _open_calls(source):
    """Все вызовы open() модуля по AST: (mode или None)."""
    import ast
    modes = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and \
                isinstance(node.func, ast.Name) and node.func.id == "open":
            mode = None
            if len(node.args) >= 2 and \
                    isinstance(node.args[1], ast.Constant):
                mode = node.args[1].value
            modes.append(mode)
    return modes


# --- 1. подтверждение механизма kill ----------------------------------------

def test_kill_mechanism_is_terminateprocess_on_windows_and_sigkill_posix():
    """ТЗ §3 п.7/§11 п.2: подтверждение использования TerminateProcess.

    Факт исходного кода CPython (subprocess.py, ветка os.name == 'nt'):
        def terminate(self):
            ...
            _winapi.TerminateProcess(self._handle, 1)
        ...
        kill = terminate
    На POSIX: kill → send_signal(SIGKILL)."""
    if os.name == "nt":
        assert subprocess.Popen.kill is subprocess.Popen.terminate
        terminate_source = inspect.getsource(subprocess.Popen.terminate)
        assert "_winapi.TerminateProcess" in terminate_source
        assert "kill = terminate" in inspect.getsource(subprocess)
    else:
        kill_source = inspect.getsource(subprocess.Popen.kill)
        assert "SIGKILL" in kill_source


def test_child_exit_code_expectations_are_platform_honest():
    """Windows: TerminateProcess(handle, 1) → код выхода 1;
    POSIX: SIGKILL → returncode == -9. Никаких иных «чистых» кодов."""
    from test_r8a_crash_matrix import _EXPECTED_RETURN_CODE
    if os.name == "nt":
        assert _EXPECTED_RETURN_CODE[True] == 1
    else:
        assert _EXPECTED_RETURN_CODE[False] == -9


# --- 2. запрещённые подмены process-kill отсутствуют -------------------------

def test_child_worker_has_no_forbidden_crash_substitutes():
    """ТЗ §3: process-kill не подменяется исключением Python, обычным
    возвратом, os._exit(), finally, graceful shutdown, mock-результатом.
    Дочерний процесс в контрольной точке БЛОКИРУЕТСЯ и умирает только
    от родительского TerminateProcess/SIGKILL. Проверка — по РЕАЛЬНОМУ
    коду (без комментариев/докстрингов, где запрещённые имена входят в
    текст требований)."""
    code = _code_tokens(_read(_CHILD_WORKER))
    banned = [
        "os._exit",            # self-exit вместо родительского kill
        "unittest.mock",       # mock-подмены
        "MagicMock",
        "monkeypatch",         # патчинг production-модулей
        "atexit",
        "signal.signal",       # перехват/обработка сигналов в ребёнке
        "SIGTERM",
        "finally:",            # finally-имитации краша
        "exceptException",     # проглатывание отказов flush-цикла
        "sys.exit(",           # самовольный выход в контрольной точке
    ]
    for token in banned:
        assert token not in code, (
            f"child_worker.py must not contain {token!r} in code (task "
            f"§3: forbidden crash substitutes)")
    # Блокировка в контрольной точке — блокирующее чтение stdin:
    assert "os.read(0,1)" in code
    # Делегирование РЕАЛЬНОМУ production-объекту:
    assert "FlushCoordinator(" in code
    assert "WindowsKernel32Api" in code
    assert "FakeWindowsApi" in code


def test_harness_does_not_delete_or_repair_artifacts():
    """ТЗ §4.3/§6/§11 п.8: артефакты после kill не удаляются и не
    исправляются; harness не содержит операций удаления/перезаписи/
    rename/replace; единственная запись — контрольный файл сценария
    (не артефакт хранилища); снимки дерева — только чтение."""
    harness_source = _read(_CRASH_HARNESS)
    code = _code_tokens(harness_source)
    banned = [
        "os.remove", "os.unlink", "os.rmdir", "os.rename", "os.replace",
        "os.renames", "shutil.rmtree", "shutil.move", "rmtree(",
        ".truncate(",  # никакого усечения
    ]
    for token in banned:
        assert token not in code, (
            f"crash_harness.py must not contain {token!r} (no deletion/"
            f"repair/rewrite of artifacts)")
    # open()-вызовы harness: только чтение ('rb') контрольных/артефактных
    # файлов и РОВНО одна запись — контрольный файл сценария (write_control,
    # mode 'w'); записи артефактов хранилища отсутствуют.
    modes = _open_calls(harness_source)
    assert modes.count("rb") >= 1  # снимки дерева (только чтение)
    write_modes = [mode for mode in modes
                   if mode is not None and mode != "rb"]
    assert write_modes == ["w"], (
        f"harness write-mode opens must be exactly the scenario control "
        f"file: {write_modes!r}")


def test_child_worker_only_writes_storage_via_production_stores():
    """Дочерний процесс пишет в хранилище ИСКЛЮЧИТЕЛЬНО через
    production-примитив R2 (durable_write_once через store'ы R4) —
    никаких прямых записей файлов в ребёнке (AST-проверка open()-режимов;
    чтение — только контрольный файл)."""
    worker_source = _read(_CHILD_WORKER)
    modes = _open_calls(worker_source)
    write_modes = [mode for mode in modes
                   if mode is not None and mode != "r"]
    assert write_modes == [], (
        f"child_worker must not write any file directly: {write_modes!r}")
    assert modes.count("r") == 1  # чтение control-файла
    # Примитив не переопределяется (код без комментариев/строк):
    assert "durable_write_once" not in _code_tokens(worker_source)


# --- 3. только существующие seams -------------------------------------------

def test_harness_uses_only_existing_test_seams():
    """ТЗ §4.2: контрольные точки — только на уровне тестового harness
    через СУЩЕСТВУЮЩИЕ seams (без изменений защищённого production-
    кода): параметр api= store'ов R4 (→ _api примитива R2),
    параметры segment_store=/metadata_store=/ack_store=/verify0=
    конструктора FlushCoordinator."""
    worker_source = _read(_CHILD_WORKER)
    # Существующие seams R4-конструктора:
    assert "SegmentStore(root, api=crash_api)" in worker_source
    assert "MetadataStore(root, api=crash_api)" in worker_source
    assert "AckStore(root, api=crash_api)" in worker_source
    assert "verify0=verify0" in worker_source
    # Прокси делегируют реальным объектам (__getattr__):
    assert "__getattr__" in worker_source
    # Нет патчинга production-модулей:
    for token in ("durable_persistence.flush.coordinator.FlushCoordinator",
                  "setattr(durable_persistence", ".flush =",
                  ".platform =", "._unfinished_cycle"):
        assert token not in worker_source


def test_r8_package_contains_no_production_code():
    """ТЗ §9: разрешённая область изменений — verification/h7_6_r8/**;
    никаких новых production-модулей, никаких изменений API, никаких
    новых публичных errors/enums/codes в production."""
    r8_dir = _THIS_DIR
    names = sorted(os.listdir(r8_dir))
    for name in names:
        assert not name.endswith(".pyc")
    expected_roles = {
        "conftest.py", "crash_matrix.py", "crash_harness.py",
        "child_worker.py", "test_r8a_crash_matrix.py",
        "test_r8a_negative.py", "test_r8a_structural.py",
        "R8_A_PROCESS_KILL_AUDIT_REPORT.md",
        "R8_A_SHA256_BEFORE.json", "R8_A_SHA256_AFTER.json",
        "R8_A_TRACEABILITY_N01_N17.md",
        # Коррекция R7-A: owner-provided evidence-файл результатов
        # прогона R8-A (verification-only данные владельца, не
        # production-код); ограничение «никакого production-кода и
        # никаких неожиданных файлов» сохранено.
        "R8_A_RUN_RESULTS_EVIDENCE.json",
    }
    for name in names:
        if name.endswith(".py") or name.endswith(".md") or \
                name.endswith(".json"):
            assert name in expected_roles, (
                f"unexpected file in R8 delivery: {name!r}")
    # Ни один файл R8 не имитирует production-пакет:
    for name in ("durable_persistence", "virtual_position",
                 "virtual_execution", "audit_ledger",
                 "execution_audit_glue"):
        assert not os.path.exists(os.path.join(r8_dir, name))
    # Никаких новых типов/ошибок/кодов в матрице: только строки
    # нормативных N-кодов и существующих кодов H76-B-xxN.
    from durable_persistence.recovery.tail_classification import (
        CLOSED_CASE_IDS,
    )
    for outcome in crash_matrix.EXPECTED_OUTCOMES:
        for case_id in outcome.applicable_case_ids:
            assert case_id in CLOSED_CASE_IDS
        if outcome.h76_code is not None:
            assert outcome.h76_code in (
                "H76-B-31N", "H76-B-32N", "H76-B-33N", "H76-B-34N",
                "H76-B-37N")


# --- 4. замкнутость каталога и матрицы ---------------------------------------

def test_checkpoint_catalog_matches_task_scope():
    """ТЗ §4.1/§4.2: 6 фазовых точек FlushCoordinator (после каждой
    завершённой фазы; 5a — после VERIFY-0 до ACK_COMMIT; 5b — после
    ACK_COMMIT до возврата flush) + точки примитива для всех артефактов
    цикла; повторов не менее трёх."""
    assert len(PHASE_CHECKPOINTS) == 6
    assert len(DWO_ARTIFACTS) == 5
    assert len(DWO_STEPS) == 4
    assert len(ALL_CHECKPOINTS) == 26
    assert len(CHECKPOINT_IDS) == len(set(CHECKPOINT_IDS))
    assert len(crash_matrix.EXPECTED_OUTCOMES) == 26
    assert REPEATS_PER_CHECKPOINT >= 3
    phase_ids = {point.checkpoint_id for point in PHASE_CHECKPOINTS}
    assert {
        "phase_1_pj_after_write_segment",
        "phase_2_ej_after_write_segment",
        "phase_3_aj_after_write_segment",
        "phase_4_metadata_after_write_metadata",
        "phase_5a_verify0_after_verify",
        "phase_5b_ack_commit_after_commit_ack",
    } == phase_ids
    for artifact in ("pj_segment", "ej_segment", "aj_segment", "metadata",
                     "ack"):
        for step in ("after_create_file_w", "after_write_file",
                     "after_flush_file_buffers", "after_close_handle"):
            assert f"{artifact}.{step}" in CHECKPOINT_IDS


def test_matrix_is_normatively_consistent():
    """Матрица соответствует нормативной таблице документа 2 §8:
    точки без ACK хвоста → B-31N BLOCKED; пустой ACK → B-33N BLOCKED
    (N-07); полный ACK → COMPLETE на G; подтверждённая граница K=1 не
    сдвигается ни одной BLOCKED-строкой (отсутствие ложного
    подтверждения — ТЗ §11 п.6)."""
    from durable_persistence.recovery.tail_classification import (
        CLOSED_CASE_IDS,
    )
    for checkpoint_id in CHECKPOINT_IDS:
        expected = crash_matrix.outcome_of(checkpoint_id)
        assert expected.terminal in ("BLOCKED", "COMPLETE")
        assert expected.note
        if expected.terminal == "BLOCKED":
            assert expected.h76_code is not None
            assert len(expected.applicable_case_ids) >= 1
            assert expected.confirmed_generation != 2, (
                f"{checkpoint_id}: no false confirmation of G allowed")
            if checkpoint_id == "ack.after_create_file_w":
                assert expected.h76_code == "H76-B-33N"
                assert expected.applicable_case_ids == ("N-07",)
                assert expected.confirmed_generation is None
            else:
                assert expected.h76_code == "H76-B-31N"
                assert expected.confirmed_generation == 1
        else:
            assert expected.h76_code is None
            assert expected.confirmed_generation == 2
            assert expected.applicable_case_ids == ("N-01", "N-08", "N-16")
        for case_id in expected.applicable_case_ids:
            assert case_id in CLOSED_CASE_IDS
    # Ровно четыре строки COMPLETE (после записи полного ACK): фаза 5b
    # и шаги WriteFile/FlushFileBuffers/CloseHandle ACK.
    complete = [outcome for outcome in crash_matrix.EXPECTED_OUTCOMES
                if outcome.terminal == "COMPLETE"]
    assert len(complete) == 4
    assert {outcome.checkpoint_id for outcome in complete} == {
        "phase_5b_ack_commit_after_commit_ack",
        "ack.after_write_file",
        "ack.after_flush_file_buffers",
        "ack.after_close_handle",
    }


def test_r8a_scope_fixture_exists_and_is_isolated():
    """Изоляция: fixture r8a_scope использует tmp_path и шаблон
    изоляции R3/R4/R5/R7 (H76_TMP_VOLUME_NOT_C на Windows); физические
    каталоги — внутри tmp_path; корпус — сессионный неизменяемый вход."""
    conftest_source = _read(os.path.join(_THIS_DIR, "conftest.py"))
    assert "def r8a_scope(tmp_path, monkeypatch)" in conftest_source
    assert "monkeypatch.chdir(tmp_path)" in conftest_source
    assert "_require_windows_tmp_on_c_drive" in conftest_source
    assert "H76_TMP_VOLUME_NOT_C" in conftest_source
    assert "scope=\"session\"" in conftest_source
