# verification/h7_6_r8/crash_harness.py
# SAMSUNG V4 CORE — H7.6 — R8-A — РОДИТЕЛЬСКАЯ МАШИНА PROCESS-KILL
# СЦЕНАРИЕВ (ТЗ R8-A §3/§5/§6; только существующие API и seams R2-R7)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# РОЛЬ ЭТОГО ФАЙЛА (родительский процесс одного kill-сценария):
#   1. подготовить ОТДЕЛЬНОЕ тестовое хранилище (физический временный
#      каталог, принятый шаблон изоляции R3/R4/R5/R7:
#      H76-TEST-HARNESS-CORRECTION-01);
#   2. создать ПОДТВЕРЖДЁННУЮ исходную границу K=1 РЕАЛЬНЫМ
#      FlushCoordinator.flush() (фаза A корпуса R6 main);
#   3. запустить дочерний процесс (child_worker.py) и передать ему
#      целевую контрольную точку;
#   4. дождаться маркера контрольной точки в stdout дочернего процесса;
#   5. принудительно завершить дочерний процесс РОДИТЕЛЕМ:
#      Windows — subprocess.Popen.kill() == terminate() ==
#      _winapi.TerminateProcess(handle, 1) (факт исходного кода CPython;
#      структурный тест test_r8a_structural фиксирует это свойство);
#      POSIX — SIGKILL (send_signal(SIGKILL)); POSIX-прогон НЕ является
#      Windows-валидацией (ТЗ §11);
#   6. убедиться, что дочерний процесс ДЕЙСТВИТЕЛЬНО завершён
#      (wait()/poll(); POSIX: returncode == -9);
#   7. выполнить НАСТОЯЩЕЕ recovery R5→R6→R7 существующими API
#      (run_recovery → run_replay → run_crosslayer; RecoverySession КАК
#      ЕСТЬ через владельческую фабрику — прецедент r7 conftest.run_r7);
#      никакой упрощённой реализации recovery, никакой подмены
#      результатов слоёв (ТЗ §6);
#   8. собрать доказательства (снимки дерева хранилища до/после recovery,
#      отчёты, код выхода дочернего процесса) — ассерты выполняют тесты
#      по закрытой матрице crash_matrix.py.
#
# ЗАПРЕЩЕНО (ТЗ §3): подмена kill исключением Python, os._exit(),
# graceful shutdown, finally-имитации, mock-recovery, ручное
# редактирование/удаление/исправление артефактов после kill.

import hashlib
import importlib.util
import json
import os
import queue
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Dict, Optional

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_VERIFICATION_DIR = os.path.dirname(_THIS_DIR)
_REPO_ROOT = os.path.dirname(_VERIFICATION_DIR)

CHILD_WORKER_PATH = os.path.join(_THIS_DIR, "child_worker.py")

MARKER_PREFIX = "R8A-CHECKPOINT "
FLUSH_COMPLETED_MARKER = "R8A-FLUSH-COMPLETED-UNEXPECTEDLY"

DEFAULT_MARKER_TIMEOUT_S = 180.0
DEFAULT_KILL_WAIT_S = 30.0


def load_r6_conftest():
    """Единый источник harness R6 (корпуса, run_r5/run_r6-обёртки,
    FakeWindowsApi) — тот же importlib-приём, что и conftest R7.
    Загрузка кэшируется в sys.modules (один экземпляр на процесс)."""
    name = "h7_6_r8_borrowed_r6_conftest"
    cached = sys.modules.get(name)
    if cached is not None:
        return cached
    path = os.path.join(_VERIFICATION_DIR, "h7_6_r6", "conftest.py")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def platform_api(r6):
    """Платформенный адаптер порта WinAPI для recovery родителя:
    Windows — РЕАЛЬНЫЙ WindowsKernel32Api; POSIX — ратифицированный
    fault-injection seam R2 FakeWindowsApi (прецедент R2-R7)."""
    if os.name == "nt":
        from durable_persistence.platform.windows_api import (
            WindowsKernel32Api,
        )
        return WindowsKernel32Api()
    return r6.FakeWindowsApi()


def kill_mechanism_name():
    """Честное имя механизма принудительного завершения текущей
    платформы: Windows — TerminateProcess (Popen.kill == Popen.terminate
    → _winapi.TerminateProcess); POSIX — SIGKILL."""
    if os.name == "nt":
        return ("TerminateProcess (subprocess.Popen.kill -> "
                "_winapi.TerminateProcess)")
    return "SIGKILL (subprocess.Popen.kill -> send_signal(SIGKILL))"


@dataclass(frozen=True)
class R8aScope:
    """Изолированная область одного kill-сценария (fixture r8a_scope):
    base_dir — основа имён тестовых хранилищ (tmp_path); cwd —
    физический рабочий каталог повтора (для POSIX-разрешения
    Windows-стиль логических имён изоляции)."""

    base_dir: str
    cwd: str


# --- подготовка тестового хранилища и границы K ----------------------------

def make_cycle_like_r6(r6, api, base_dir, name, index):
    """Фабрика цикла — точный функциональный аналог fixture make_cycle
    conftest R6 (прецедент R5): init_storage + SimpleJournal-двойки +
    JournalSources + store'ы + координатор."""
    from durable_persistence.storage.initialize import INITIALIZE_NEW
    from durable_persistence.storage.initialize import init_storage
    from durable_persistence.flush import (
        AckStore, FlushCoordinator, JournalSources, MetadataStore,
        SegmentStore)

    directory = r6._r5_conftest._isolated_storage_root(base_dir, name,
                                                       index)
    root = init_storage(directory, mode=INITIALIZE_NEW, api=api)
    journals = {key: r6._r5_conftest.SimpleJournal(key)
                for key in ("pj", "ej", "aj")}
    sources = JournalSources(
        pj=journals["pj"], ej=journals["ej"], aj=journals["aj"])
    cycle = SimpleNamespace()
    cycle.root = root
    cycle.root_path = root.path
    cycle.api = api
    cycle.journals = journals
    cycle.sources = sources
    cycle.segment_store = SegmentStore(root, api=api)
    cycle.metadata_store = MetadataStore(root, api=api)
    cycle.ack_store = AckStore(root, api=api)
    cycle.coordinator = FlushCoordinator(
        root,
        segment_store=cycle.segment_store,
        metadata_store=cycle.metadata_store,
        ack_store=cycle.ack_store,
        journal_sources=sources,
    )
    cycle.last_confirmed = {"pj": -1, "ej": -1, "aj": -1}
    cycle.generations = 0
    return cycle


def prepare_storage_with_boundary_k(r6, api, base_dir, name, index,
                                    corpus):
    """ТЗ §3 шаги 1-2: отдельное тестовое хранилище + ПОДТВЕРЖДЁННАЯ
    исходная граница K=1 (поколение 1 — фаза A корпуса R6 main,
    РЕАЛЬНЫЙ FlushCoordinator.flush()).

    Возвращает (cycle, boundary) — boundary: last_record_index каждого
    журнала подтверждённой границы (значения ack(K))."""
    cycle = make_cycle_like_r6(r6, api, base_dir, name, index)
    for key in ("pj", "ej", "aj"):
        cycle.journals[key].extend_records(getattr(corpus.phase_a, key))
    r6.flush_suffix(cycle)  # РЕАЛЬНЫЙ flush-цикл поколения 1 (K=1)
    boundary = dict(cycle.last_confirmed)
    return cycle, boundary


def physical_root_of(cwd, logical_root):
    """Физический путь корня хранилища (POSIX: логическое Windows-стиль
    имя разрешается относительно cwd — H76-TEST-HARNESS-CORRECTION-01)."""
    if os.name == "nt" or os.path.isabs(logical_root):
        return logical_root
    return os.path.join(cwd, logical_root)


# --- снимки дерева хранилища (доказательства; только чтение) ---------------

def snapshot_tree(physical_root):
    """Байт-снимок дерева хранилища: relpath → (sha256, size).
    Только чтение; никакого изменения артефактов."""
    snapshot = {}
    if not os.path.isdir(physical_root):
        return snapshot
    for root, dirs, files in os.walk(physical_root):
        dirs.sort()
        for name in sorted(files):
            full = os.path.join(root, name)
            rel = os.path.relpath(full, physical_root).replace(os.sep, "/")
            digest = hashlib.sha256()
            with open(full, "rb") as handle:
                for chunk in iter(lambda: handle.read(1 << 20), b""):
                    digest.update(chunk)
            snapshot[rel] = (digest.hexdigest(),
                             os.path.getsize(full))
    return snapshot


# --- дочерний процесс --------------------------------------------------------

@dataclass
class ChildHandle:
    proc: subprocess.Popen
    control_path: str
    marker_queue: "queue.Queue"
    reader_thread: threading.Thread


def write_control(path, *, cwd, storage_root, checkpoint, boundary,
                  repo_root=None):
    """Контрольный файл сценария (ТЗ §3: родитель передаёт дочернему
    процессу целевую точку и параметры цикла)."""
    payload = {
        "cwd": cwd,
        "storage_root": storage_root,
        "checkpoint": checkpoint,
        "boundary_last_record_index": dict(boundary),
        "repo_root": repo_root or _REPO_ROOT,
    }
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=1)
    return path


def _pump_stdout(proc, marker_queue):
    try:
        for raw_line in iter(proc.stdout.readline, ""):
            marker_queue.put(raw_line.rstrip("\n"))
    except (OSError, ValueError):
        pass
    finally:
        try:
            marker_queue.put(None)  # EOF-маркер
        except Exception:
            pass


def spawn_child(control_path, cwd):
    """ТЗ §3 шаг 3: запуск дочернего процесса (child_worker.py).

    stdin=PIPE (дочерний блокируется в контрольной точке; родитель
    НЕ пишет в stdin — завершение выполняется только TerminateProcess/
    SIGKILL); stdout=PIPE — маркер контрольной точки; stderr=PIPE —
    диагностика отказов дочернего процесса."""
    proc = subprocess.Popen(
        [sys.executable, CHILD_WORKER_PATH, "--control", control_path],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=cwd,
        text=True,
    )
    marker_queue = queue.Queue()
    reader = threading.Thread(
        target=_pump_stdout, args=(proc, marker_queue), daemon=True)
    reader.start()
    return ChildHandle(proc=proc, control_path=control_path,
                       marker_queue=marker_queue, reader_thread=reader)


def wait_for_checkpoint(child, checkpoint, timeout_s=DEFAULT_MARKER_TIMEOUT_S):
    """ТЗ §3 шаг 5: дождаться маркера достижения контрольной точки.

    Возвращает маркер. Отказы (честные):
      * EOF без маркера — дочерний процесс завершился сам до точки
        (отказ сценария; исключение с хвостом stderr);
      * таймаут — точка не достигнута;
      * FLUSH-COMPLETED маркер — flush завершился без останова
        (дефект сценария, тест обязан отказать).
    """
    deadline = time.monotonic() + timeout_s
    lines = []
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError(
                f"child did not reach checkpoint {checkpoint!r} within "
                f"{timeout_s}s; lines seen: {lines!r}")
        try:
            line = child.marker_queue.get(timeout=remaining)
        except queue.Empty:
            continue
        if line is None:  # EOF
            stderr_tail = read_stderr_tail(child.proc)
            raise RuntimeError(
                f"child exited before reaching checkpoint "
                f"{checkpoint!r}; returncode={child.proc.poll()!r}; "
                f"stdout lines={lines!r}; stderr tail={stderr_tail!r}")
        lines.append(line)
        if line.startswith(MARKER_PREFIX):
            marker = line[len(MARKER_PREFIX):].strip()
            if marker != checkpoint:
                raise RuntimeError(
                    f"child reported unexpected checkpoint "
                    f"{marker!r} (expected {checkpoint!r})")
            return marker
        if line == FLUSH_COMPLETED_MARKER:
            raise RuntimeError(
                "child completed the whole flush cycle without stopping "
                f"at checkpoint {checkpoint!r}; R8-A protocol violation")
    # недостижимо


def read_stderr_tail(proc, limit=8000):
    """Неблокирующее чтение накопленного stderr завершившегося
    процесса (вызывается после EOF stdout / wait())."""
    try:
        data = proc.stderr.read()
    except (OSError, ValueError):
        return ""
    if data is None:
        return ""
    return data[-limit:]


def terminate_child(child, wait_s=DEFAULT_KILL_WAIT_S):
    """ТЗ §3 шаги 7-8: РОДИТЕЛЬ принудительно завершает дочерний
    процесс и УБЕЖДАЕТСЯ, что он действительно завершён.

    Windows: Popen.kill() == Popen.terminate() →
    _winapi.TerminateProcess(handle, 1) — факт исходного кода CPython
    (subprocess.py, ветка os.name == 'nt': ``kill = terminate``);
    POSIX: Popen.kill() → send_signal(SIGKILL).

    Возвращает (returncode, mechanism_name)."""
    proc = child.proc
    mechanism = kill_mechanism_name()
    proc.kill()          # Windows: TerminateProcess; POSIX: SIGKILL
    returncode = proc.wait(timeout=wait_s)
    # Убедиться, что процесс действительно завершён:
    if proc.poll() is None:
        raise RuntimeError("child process is not confirmed terminated")
    if os.name == "nt":
        # TerminateProcess(handle, 1) → код выхода 1.
        if returncode != 1:
            raise RuntimeError(
                f"child was not terminated by TerminateProcess: "
                f"returncode={returncode!r} (expected 1)")
    else:
        # SIGKILL → WaitStatus-код -9 в subprocess.
        if returncode != -9:
            raise RuntimeError(
                f"child was not killed by SIGKILL: "
                f"returncode={returncode!r} (expected -9)")
    for stream in (proc.stdin, proc.stdout, proc.stderr):
        try:
            if stream is not None:
                stream.close()
        except (OSError, ValueError):
            pass
    return returncode, mechanism


# --- recovery R5 → R6 → R7 (существующие API; прецедент r7 conftest) -------

def run_full_recovery(r6, api, root_path, corpus):
    """ТЗ §6: НАСТОЯЩЕЕ recovery через существующие API R5, R6, R7.

    * R5: durable_persistence.recovery.run_recovery (гейты N0-N4,
      read-only);
    * при валидированной границе без кандидата: R6 run_replay +
      R7 run_crosslayer (владельческая фабрика RecoverySession КАК ЕСТЬ
      — прецедент verification/h7_6_r7/conftest.py run_r7);
    * при BLOCKED: BLOCKED — терминальное состояние машины восстановления;
      R6/R7 по контракту не исполняются (recovery-отчёт R5 — результат
      полного протокола для этого состояния).
    """
    from durable_persistence.recovery import RECOVER_EXISTING, run_recovery
    from durable_persistence.recovery.crosslayer import run_crosslayer
    from virtual_execution.composition import RecoverySession

    report = run_recovery(root_path, RECOVER_EXISTING, api=api)
    if not (report.boundary_validated and report.outcome is None):
        return {"r5": report, "final": None}

    composition = r6.build_composition(corpus)
    captured = {"engine": None}
    real_factory = composition.engine_factory

    def factory(journal):
        engine = real_factory(journal)
        captured["engine"] = engine
        return engine

    composition.engine_factory = factory
    # R6: run_replay через ПРИНЯТУЮ обёртку conftest R6 (точные якоря
    # конфигурации корпуса; нулевой дрейф от прецедента).
    replay = r6.run_r6_replay(report, corpus, composition=composition)

    def opener():
        return RecoverySession(
            engine=captured["engine"],
            position_manager=composition.vpm,
            session_registry=SimpleNamespace(_recovery_session_open=False))

    final = run_crosslayer(
        report, replay,
        engine=captured["engine"], vpm=composition.vpm,
        ledger=composition.ledger,
        execution_journal=composition.execution_journal,
        recovery_session_opener=opener)
    return {"r5": report, "final": final}


# --- полный сценарий одного повтора ----------------------------------------

@dataclass
class ScenarioResult:
    """Доказательства одного kill-повтора (ассерты выполняет тест)."""

    checkpoint_id: str
    repeat_index: int
    storage_root: str
    physical_root: str
    cwd: str
    child_pid: int
    child_returncode: int
    kill_mechanism: str
    marker: str
    boundary_k: Dict
    snapshot_after_kill: Dict = field(default_factory=dict)
    snapshot_after_recovery: Dict = field(default_factory=dict)
    recovery_r5_report: object = None
    recovery_final_report: object = None
    control_path: str = ""
    r6_corpus_name: str = "main (R6 build_main_corpus; real H7.5 records)"


def run_kill_scenario(r6, *, base_dir, cwd, checkpoint_id, repeat_index,
                      corpus, marker_timeout_s=DEFAULT_MARKER_TIMEOUT_S,
                      recover=True):
    """Один повтор process-kill сценария (ТЗ §3/§4.3).

    Требования ТЗ §4.3, выполняемые этой функцией:
      * отдельное тестовое хранилище повтора (name+index);
      * подтверждённая исходная граница K=1 (реальный flush);
      * ОДИН цикл поколения G=K+1 в дочернем процессе;
      * результаты предыдущих повторов НЕ используются;
      * артефакты после kill НЕ удаляются и НЕ исправляются.

    recover=False — выполнить ТОЛЬКО подготовку и kill (вариант для
    негативного теста внешней подмены §7: подмена выполняется ТЕСТОМ
    между kill и recovery; recovery запускается тестом явно)."""
    # Хранилище создаётся РОВНО внутри изолированного каталога сценария:
    # POSIX разрешает Windows-стиль логическое имя относительно cwd.
    os.chdir(cwd)
    api = platform_api(r6)
    storage_name = f"r8a-kill-{checkpoint_id.replace('.', '_')}"
    cycle, boundary = prepare_storage_with_boundary_k(
        r6, api, base_dir, storage_name, repeat_index, corpus)
    logical_root = cycle.root_path
    physical_root = physical_root_of(cwd, logical_root)

    control_path = os.path.join(
        cwd, f"r8a-control-{checkpoint_id.replace('.', '_')}-"
             f"{repeat_index}.json")
    write_control(control_path, cwd=cwd, storage_root=logical_root,
                  checkpoint=checkpoint_id, boundary=boundary)

    child = spawn_child(control_path, cwd)
    try:
        marker = wait_for_checkpoint(child, checkpoint_id,
                                     timeout_s=marker_timeout_s)
        returncode, mechanism = terminate_child(child)
    finally:
        # Защита от осиротевшего дочернего процесса при любом отказе
        # сценария ДО kill: принудительное завершение родителем
        # (механизм тот же; это отказ теста, не имитация краша).
        if child.proc.poll() is None:
            child.proc.kill()
            child.proc.wait(timeout=DEFAULT_KILL_WAIT_S)
            for stream in (child.proc.stdin, child.proc.stdout,
                           child.proc.stderr):
                try:
                    if stream is not None:
                        stream.close()
                except (OSError, ValueError):
                    pass

    snapshot_after_kill = snapshot_tree(physical_root)

    recovery = {"r5": None, "final": None}
    snapshot_after_recovery = snapshot_after_kill
    if recover:
        recovery = run_full_recovery(r6, api, logical_root, corpus)
        snapshot_after_recovery = snapshot_tree(physical_root)

    return ScenarioResult(
        checkpoint_id=checkpoint_id,
        repeat_index=repeat_index,
        storage_root=logical_root,
        physical_root=physical_root,
        cwd=cwd,
        child_pid=child.proc.pid,
        child_returncode=returncode,
        kill_mechanism=mechanism,
        marker=marker,
        boundary_k=boundary,
        snapshot_after_kill=snapshot_after_kill,
        snapshot_after_recovery=snapshot_after_recovery,
        recovery_r5_report=recovery["r5"],
        recovery_final_report=recovery["final"],
        control_path=control_path,
    )
