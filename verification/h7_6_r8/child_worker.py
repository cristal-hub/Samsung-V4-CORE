# verification/h7_6_r8/child_worker.py
# SAMSUNG V4 CORE — H7.6 — R8-A — ДОЧЕРНИЙ TEST-WORKER PROCESS-KILL
# (дочерний процесс сценария R8-A; ТЗ R8-A §3/§4)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# НАЗНАЧЕНИЕ (ТЗ R8-A §3, шаги 4-6):
#   * дочерний процесс выполняет РЕАЛЬНЫЙ FlushCoordinator.flush()
#     (production R4 как есть) над тестовым хранилищем, подготовленным
#     родителем (подтверждённая граница K; цикл поколения G = K+1);
#   * в целевой контрольной точке (ТЗ §4.1/§4.2) сообщает родителю
#     маркер через stdout и БЛОКИРУЕТСЯ;
#   * принудительное завершение выполняется РОДИТЕЛЬСКИМ процессом
#     (Windows: TerminateProcess через subprocess.Popen.kill() —
#     подтверждено исходным кодом CPython; POSIX: SIGKILL). Дочерний
#     процесс НИКОГДА не завершает себя сам в контрольной точке:
#     никаких os._exit(), никаких finally-имитаций, никакого graceful
#     shutdown (ТЗ §3 — запрещённые подмены).
#
# ИСПОЛЬЗУЕМЫЕ SEAMS (ТЗ §4.2 — только существующие test seams R2-R4,
# никаких изменений production-кода):
#   * параметр `api` конструкторов SegmentStore/MetadataStore/AckStore
#     (R4) → внутренний seam-параметр `_api` примитива
#     durable_write_once (R2, ТЗ R2 §8) — инструментированная обёртка
#     сигнализирует после КАЖДОГО успешного шага CreateFileW/WriteFile/
#     FlushFileBuffers/CloseHandle;
#   * параметры `segment_store=`/`metadata_store=`/`ack_store=`/
#     `verify0=` конструктора FlushCoordinator (R4, параметр verify0
#     документирован как fault-injection точка) — прокси-обёртки
#     сигнализируют после каждой ЗАВЕРШЁННОЙ фазы 1/2/3/4/5a/5b.
# Делегирование — РЕАЛЬНОМУ production-объекту; последовательность
# WinAPI/FS-операций production-пути не изменяется.
#
# Платформенный адаптер: Windows (os.name == "nt") — РЕАЛЬНЫЙ
# production-адаптер WindowsKernel32Api (kernel32); POSIX —
# ратифицированный fault-injection seam R2 FakeWindowsApi
# (прецедент наборов R2-R7; POSIX-прогон НЕ является Windows-
# валидацией, ТЗ §11).

import argparse
import importlib.util
import json
import os
import sys

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))


# --- протокол контрольной точки ------------------------------------------

MARKER_PREFIX = "R8A-CHECKPOINT "
FLUSH_COMPLETED_MARKER = "R8A-FLUSH-COMPLETED-UNEXPECTEDLY"


def signal_checkpoint(target, name):
    """Достигнута контрольная точка `name`.

    Если точка == целевая: маркер родителю (stdout, flush) и БЛОКИРУЮЩАЯ
    остановка до принудительного завершения родителем. Иной выход из
    блокировки (закрытие stdin ошибочным родителем) — явный отказ,
    никакой имитации краша.
    """
    if name != target:
        return
    sys.stdout.write(f"{MARKER_PREFIX}{name}\n")
    sys.stdout.flush()
    # Блокирующее чтение stdin: родитель НЕ пишет (завершает процесс
    # TerminateProcess/SIGKILL). Никаких os._exit()/finally/shutdown.
    data = os.read(0, 1)
    # Исполнение сюда доходит ТОЛЬКО если родитель закрыл/записал stdin
    # вместо принудительного завершения — нарушение протокола R8-A.
    raise SystemExit(
        "R8-A protocol violation: parent closed stdin without "
        "terminating the child process; self-exit is forbidden "
        "(task §3)")


# --- инструментированный порт WinAPI (seam _api примитива R2) -------------

class CrashInstrumentedApi:
    """Делегирующая обёртка порта WinAPI с точками останова R8-A.

    Каждый метод делегирует РЕАЛЬНОМУ адаптеру (WindowsKernel32Api на
    Windows / FakeWindowsApi на POSIX) и только ПОСЛЕ успешного возврата
    сигнализирует контрольную точку
    "<artifact>.after_<шаг документ 3 §3.1>".
    """

    def __init__(self, delegate, target_checkpoint):
        self._delegate = delegate
        self._target = target_checkpoint
        self._paths = {}

    def _artifact_of(self, path):
        from durable_persistence.flush.boundaries import (
            JOURNAL_DIRECTORY_BY_KEY,
        )
        base = os.path.basename(path)
        parent = os.path.basename(os.path.dirname(path))
        if base.startswith("segment-"):
            for key, dirname in JOURNAL_DIRECTORY_BY_KEY.items():
                if parent == dirname:
                    return f"{key}_segment"
            raise ValueError(
                f"segment artifact in unexpected directory: {path!r}")
        if base.startswith("metadata-"):
            return "metadata"
        if base.startswith("ack-"):
            return "ack"
        raise ValueError(f"unrecognized artifact path: {path!r}")

    def _point(self, path, step):
        return f"{self._artifact_of(path)}.{step}"

    # --- порт WinAPI (точная сигнатура документ 3 §3.3) -------------------
    def create_file_w(self, path, *, desired_access, share_mode,
                      creation_disposition, flags_and_attributes):
        handle = self._delegate.create_file_w(
            path,
            desired_access=desired_access,
            share_mode=share_mode,
            creation_disposition=creation_disposition,
            flags_and_attributes=flags_and_attributes)
        self._paths[handle] = path
        signal_checkpoint(self._target,
                          self._point(path, "after_create_file_w"))
        return handle

    def write_file(self, handle, payload):
        written = self._delegate.write_file(handle, payload)
        signal_checkpoint(
            self._target,
            self._point(self._paths[handle], "after_write_file"))
        return written

    def flush_file_buffers(self, handle):
        self._delegate.flush_file_buffers(handle)
        signal_checkpoint(
            self._target,
            self._point(self._paths[handle], "after_flush_file_buffers"))

    def close_handle(self, handle):
        path = self._paths.get(handle)
        self._delegate.close_handle(handle)
        self._paths.pop(handle, None)
        signal_checkpoint(
            self._target, self._point(path, "after_close_handle"))

    def get_volume_information_w(self, volume_root):
        return self._delegate.get_volume_information_w(volume_root)


# --- прокси store'ов/VERIFY-0 (существующие параметры конструктора R4) ----

_PHASE_CHECKPOINT_BY_KEY = {
    "pj": "phase_1_pj_after_write_segment",
    "ej": "phase_2_ej_after_write_segment",
    "aj": "phase_3_aj_after_write_segment",
}


class _DelegatingProxy:
    """Прозрачный делегат: все атрибуты, кроме переопределённых методов
    фаз, передаются РЕАЛЬНОМУ store'у (read_head, публичные свойства)."""

    def __init__(self, real, target_checkpoint):
        object.__setattr__(self, "_real", real)
        object.__setattr__(self, "_target", target_checkpoint)

    def __getattr__(self, name):
        return getattr(object.__getattribute__(self, "_real"), name)


class CrashSegmentStore(_DelegatingProxy):
    """Фазы 1-3: сигнал после ЗАВЕРШЁННОЙ записи сегмента журнала."""

    def write_segment(self, key, *, generation, records):
        result = self._real.write_segment(
            key, generation=generation, records=records)
        signal_checkpoint(self._target, _PHASE_CHECKPOINT_BY_KEY[key])
        return result


class CrashMetadataStore(_DelegatingProxy):
    """Фаза 4: сигнал после ЗАВЕРШЁННОЙ записи metadata."""

    def write_metadata(self, generation, *, segment_manifest):
        result = self._real.write_metadata(
            generation, segment_manifest=segment_manifest)
        signal_checkpoint(self._target,
                          "phase_4_metadata_after_write_metadata")
        return result


class CrashAckStore(_DelegatingProxy):
    """Фаза 5b: сигнал после успешного возврата ACK_COMMIT, до
    штатного завершения flush-цикла."""

    def commit_ack(self, generation, *, metadata_content_sha256,
                   confirmed_boundary):
        result = self._real.commit_ack(
            generation,
            metadata_content_sha256=metadata_content_sha256,
            confirmed_boundary=confirmed_boundary)
        signal_checkpoint(self._target,
                          "phase_5b_ack_commit_after_commit_ack")
        return result


class CrashVerify0(_DelegatingProxy):
    """Фаза 5a: сигнал после успешного возврата VERIFY-0, до начала
    ACK_COMMIT."""

    def verify(self, *, generation, expected_metadata_content_sha256,
               expected_confirmed_boundary, expected_prev_ack_sha256):
        self._real.verify(
            generation=generation,
            expected_metadata_content_sha256=\
                expected_metadata_content_sha256,
            expected_confirmed_boundary=expected_confirmed_boundary,
            expected_prev_ack_sha256=expected_prev_ack_sha256)
        signal_checkpoint(self._target, "phase_5a_verify0_after_verify")


# --- загрузка harness R6 (единый источник корпусов; прецедент R7) ---------

def load_r6_conftest():
    name = "h7_6_r8_borrowed_r6_conftest"
    cached = sys.modules.get(name)
    if cached is not None:
        return cached
    path = os.path.join(_THIS_DIR, os.pardir, "h7_6_r6", "conftest.py")
    spec = importlib.util.spec_from_file_location(
        name, os.path.abspath(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# --- главная процедура дочернего процесса ---------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(
        description="R8-A child worker: real FlushCoordinator.flush() "
                    "with parent-terminated checkpoint blocking")
    parser.add_argument("--control", required=True,
                        help="path to the control JSON written by the "
                             "parent process")
    args = parser.parse_args(argv)

    with open(args.control, "r", encoding="utf-8") as handle:
        control = json.load(handle)

    target = control["checkpoint"]
    # Физический каталог теста (POSIX: разрешает Windows-стиль логическое
    # имя хранилища изоляции H76-TEST-HARNESS-CORRECTION-01).
    os.chdir(control["cwd"])

    r6 = load_r6_conftest()

    # Production-импорты — ТОЛЬКО после bootstrap sys.path harness R6
    # (единственный источник путей — принятый conftest R6).
    from durable_persistence.storage.root import StorageRoot
    from durable_persistence.flush import JournalSources

    # РЕАЛЬНЫЕ записи корпуса (единственный источник verbatim;
    # детерминированный корпус R6 main — тот же, что использует родитель
    # для recovery-композиции).
    corpus = r6.build_main_corpus()

    # Платформенный адаптер порта: Windows — РЕАЛЬНЫЙ kernel32;
    # POSIX — ратифицированный seam R2 (честная маркировка прогона).
    if os.name == "nt":
        from durable_persistence.platform.windows_api import (
            WindowsKernel32Api,
        )
        delegate = WindowsKernel32Api()
    else:
        delegate = r6.FakeWindowsApi()
    crash_api = CrashInstrumentedApi(delegate, target)

    root = StorageRoot.from_path(control["storage_root"], api=crash_api)

    journals = {key: r6._r5_conftest.SimpleJournal(key)
                for key in ("pj", "ej", "aj")}
    for key in ("pj", "ej", "aj"):
        journals[key].extend_records(getattr(corpus.phase_a, key))
        journals[key].extend_records(getattr(corpus.phase_b_delta, key))
    sources = JournalSources(
        pj=journals["pj"], ej=journals["ej"], aj=journals["aj"])

    from durable_persistence.flush import (
        AckStore, FlushCoordinator, MetadataStore, SegmentStore)
    from durable_persistence.flush.verify0 import Verify0

    segment_store = CrashSegmentStore(
        SegmentStore(root, api=crash_api), target)
    metadata_store = CrashMetadataStore(
        MetadataStore(root, api=crash_api), target)
    ack_store = CrashAckStore(AckStore(root, api=crash_api), target)
    verify0 = CrashVerify0(Verify0(root), target)

    coordinator = FlushCoordinator(
        root,
        segment_store=segment_store,
        metadata_store=metadata_store,
        ack_store=ack_store,
        journal_sources=sources,
        verify0=verify0,
    )

    boundary = control["boundary_last_record_index"]
    coordinator.flush(
        suffix_pj=sources.suffix_after(
            "pj", last_confirmed_index=boundary["pj"]),
        suffix_ej=sources.suffix_after(
            "ej", last_confirmed_index=boundary["ej"]),
        suffix_aj=sources.suffix_after(
            "aj", last_confirmed_index=boundary["aj"]),
    )

    # Исполнение сюда доходит ТОЛЬКО если flush завершился, НЕ встретив
    # целевую контрольную точку (дефект сценария): родитель обязан
    # квалифицировать маркер как отказ теста. Самовольного завершения в
    # КОНТРОЛЬНОЙ точке не существует (там — блокировка до kill).
    sys.stdout.write(f"{FLUSH_COMPLETED_MARKER}\n")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
