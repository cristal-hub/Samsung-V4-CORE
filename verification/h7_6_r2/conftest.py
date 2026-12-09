# verification/h7_6_r2/conftest.py
# SAMSUNG V4 CORE — H7.6 — R2 — ТЕСТОВЫЙ HARNESS FAULT-INJECTION SEAM
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# РОЛЬ ЭТОГО ФАЙЛА (ТЗ R2 §8; документ 3 §6):
#   * детерминированный bootstrap sys.path (прецедент conftest
#     verification/h7_5_gate2_pre): корень репозитория → пакет
#     durable_persistence;
#   * регистрация маркеров: h7_6_r2 (изоляция от исторических stage
#     suites), windows_integration (реальные kernel32-тесты: исполняются
#     ТОЛЬКО на Windows; на других хостах — SKIP с явной причиной);
#   * FakeWindowsApi — подмена порта WinAPI (fault-injection seam):
#     воспроизводит ЗАДОКУМЕНТИРОВАННУЮ семантику kernel32 поверх
#     реальной локальной ФС (CREATE_NEW атомарен внутри блокировки;
#     ERROR_FILE_EXISTS=80 при существующем имени; файл с финальным
#     именем появляется СРАЗУ после create — модель W-β);
#   * FakeClock — изолированный адаптер времени: детерминированное
#     monotonic/sleep, никаких реальных sleep-зависимостей
#     (документ 3 §6: проверки по счётчикам/флагам).
#
# ГРАНИЦА ПРОВЕРКИ (ТЗ R2 §13): подмена WinAPI допустима для
# fault-injection; тесты с маркером windows_integration исполняются на
# реальном Windows API и НЕ считаются пройденными на других хостах.
#
# Только stdlib; никакой случайности; системное время не используется.

import os
import sys
import threading
from collections import deque

import pytest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_VERIFICATION_DIR = os.path.dirname(_THIS_DIR)
_REPO_ROOT = os.path.dirname(_VERIFICATION_DIR)

if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from durable_persistence.platform.errors import (  # noqa: E402
    WindowsApiError,
)

# --- fail-closed: наличие production-пакета R2 ------------------------------
if not os.path.isfile(os.path.join(_REPO_ROOT, "durable_persistence",
                                   "platform",
                                   "durable_write_once.py")):
    raise pytest.UsageError(
        "H7_6_R2: не найден production-пакет durable_persistence/"
        "platform/durable_write_once.py — поставка R2 неполна"
    )


def pytest_configure(config):
    config.addinivalue_line("markers",
                            "h7_6_r2: тесты этапа R2 (write-once примитив)")
    config.addinivalue_line(
        "markers",
        "windows_integration: РЕАЛЬНЫЙ Windows API (kernel32); "
        "исполняется только на Windows (os.name == 'nt')",
    )


class FakeWindowsApi:
    """Подмена порта WinAPI (fault-injection seam, ТЗ R2 §8).

    Воспроизводит документированную семантику kernel32 поверх
    РЕАЛЬНОЙ локальной ФС:
      * create_file_w — атомарное CREATE_NEW (блокировка): существующее
        имя → WindowsApiError("CreateFileW", 80); успех → создаёт
        ПУСТОЙ файл с финальным именем (модель W-β: имя появляется
        сразу, содержимое позже) и возвращает числовой HANDLE;
      * write_file — пишет в реальный файл; сценарии отказа/неполной
        записи инъектируются очередью;
      * flush_file_buffers / close_handle — сценарии отказов;
      * get_volume_information_w — возвращает конфигурируемое имя ФС.

    Параметры CreateFileW записываются в журнал вызовов — тесты
    проверяют точные нормативные значения (GENERIC_WRITE, share=0,
    CREATE_NEW, FILE_ATTRIBUTE_NORMAL).
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._next_handle = 1000
        self._paths = {}          # handle → path
        self._open_handles = set()
        self._closed_handles = set()
        self.calls = []           # журнал (name, kwargs) / (name, args)
        self._scripts = {}        # api_name → deque сценариев отказа
        self.fs_name = "NTFS"
        self.create_calls = 0

    # --- сценарии отказов -----------------------------------------------------
    def queue_failure(self, api_name, behavior):
        """Очередь поведения вызова: int → WindowsApiError(code);
        ("partial", n) → неполная запись (записать n байтов)."""
        self._scripts.setdefault(api_name, deque()).append(behavior)

    def _pop_script(self, api_name):
        queue = self._scripts.get(api_name)
        if queue:
            return queue.popleft()
        return None

    @staticmethod
    def _as_error(api_name, behavior):
        # behavior: int → код ошибки; иначе None (нет отказа).
        if isinstance(behavior, int):
            return WindowsApiError(api_name, behavior)
        return None

    # --- порт WinAPI ------------------------------------------------------------
    def create_file_w(self, path, *, desired_access, share_mode,
                      creation_disposition, flags_and_attributes):
        self.calls.append(("create_file_w", {
            "path": path,
            "desired_access": desired_access,
            "share_mode": share_mode,
            "creation_disposition": creation_disposition,
            "flags_and_attributes": flags_and_attributes,
        }))
        self.create_calls += 1
        behavior = self._pop_script("create_file_w")
        error = self._as_error("CreateFileW", behavior)
        if error is not None:
            raise error
        with self._lock:
            # Задокументированный контракт CREATE_NEW (§2.1): отказ
            # ERROR_FILE_EXISTS, если имя существует; атомарно
            # относительно конкурирующего создания (блокировка).
            if os.path.lexists(path):
                raise WindowsApiError("CreateFileW", 80, "exists")
            with open(path, "xb"):
                pass
            self._next_handle += 1
            handle = self._next_handle
            self._paths[handle] = path
            self._open_handles.add(handle)
            return handle

    def write_file(self, handle, payload):
        self.calls.append(("write_file",
                           {"handle": handle, "length": len(payload)}))
        if handle not in self._open_handles:
            raise WindowsApiError("WriteFile", 6, "invalid handle")
        behavior = self._pop_script("write_file")
        error = self._as_error("WriteFile", behavior)
        if error is not None:
            raise error
        if isinstance(behavior, tuple) and behavior[0] == "partial":
            written = min(int(behavior[1]), len(payload))
            data = payload[:written]
        else:
            written = len(payload)
            data = payload
        if data:
            with open(self._paths[handle], "ab") as fh:
                fh.write(data)
        return written

    def flush_file_buffers(self, handle):
        self.calls.append(("flush_file_buffers", {"handle": handle}))
        if handle not in self._open_handles:
            raise WindowsApiError("FlushFileBuffers", 6, "invalid handle")
        error = self._as_error(
            "FlushFileBuffers", self._pop_script("flush_file_buffers")
        )
        if error is not None:
            raise error

    def close_handle(self, handle):
        self.calls.append(("close_handle", {"handle": handle}))
        error = self._as_error(
            "CloseHandle", self._pop_script("close_handle")
        )
        if error is not None:
            raise error
        self._open_handles.discard(handle)
        self._closed_handles.add(handle)

    def get_volume_information_w(self, volume_root):
        self.calls.append(("get_volume_information_w",
                           {"volume_root": volume_root}))
        error = self._as_error(
            "GetVolumeInformationW",
            self._pop_script("get_volume_information_w"),
        )
        if error is not None:
            raise error
        return self.fs_name

    # --- инспекция ---------------------------------------------------------------
    def calls_of(self, api_name):
        return [c for c in self.calls if c[0] == api_name]

    def sequence(self):
        return [c[0] for c in self.calls]

    @property
    def open_handles(self):
        return set(self._open_handles)

    def path_of(self, handle):
        return self._paths.get(handle)


class FakeClock:
    """Изолированный адаптер времени (документ 3 §3.4(3), seam §5).

    Детерминированное monotonic/sleep: sleep НЕ блокирует, только
    продвигает фиктивное время (опционально с дополнительным скачком —
    для детерминированной инъекции истечения deadline).
    """

    def __init__(self, start=0.0):
        self._now = float(start)
        self.sleeps = []
        self._extra_jump = 0.0   # добавка к каждому sleep (deadline-инъекция)

    def monotonic(self):
        return self._now

    def sleep(self, seconds):
        self.sleeps.append(float(seconds))
        self._now += float(seconds) + self._extra_jump

    def set_time(self, value):
        self._now = float(value)

    def now(self):
        return self._now

    def enable_deadline_jump(self):
        """Каждый sleep дополнительно продвигает время за 15 с deadline."""
        self._extra_jump = 16.0


@pytest.fixture()
def fake_api():
    return FakeWindowsApi()


@pytest.fixture()
def fake_clock():
    return FakeClock()


@pytest.fixture(scope="module")
def real_windows_api():
    """Реальный WindowsKernel32Api — ТОЛЬКО на Windows.

    На других хостах тесты, использующие этот fixture, обязаны быть
    помечены skipif(os.name != 'nt').
    """
    if os.name != "nt":
        pytest.skip(
            "REAL_WINDOWS_ONLY: реальные вызовы kernel32 исполняются "
            "только на Windows (ТЗ R2 §13: mock не заменяет реальную "
            "интеграцию)"
        )
    from durable_persistence.platform.windows_api import WindowsKernel32Api
    return WindowsKernel32Api()
