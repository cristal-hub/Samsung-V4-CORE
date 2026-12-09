# verification/h7_6_r2/test_windows_api.py
# SAMSUNG V4 CORE — H7.6 — R2 — ПОРТ WinAPI: СТРУКТУРА + РЕАЛЬНЫЕ ТЕСТЫ
#
# Два класса проверок:
#   1. Платформо-независимые: константы контракта, сигнатуры порта,
#      платформенный guard, отсутствие преобразований HANDLE↔fd.
#   2. windows_integration: РЕАЛЬНЫЕ вызовы kernel32 — исполняются
#      ТОЛЬКО на Windows (ТЗ R2 §13: mock не объявляется реальной
#      интеграцией; граница проверки фиксируется явно).

import ctypes
import inspect
import os

import pytest

from durable_persistence.platform import windows_api as wapi
from durable_persistence.platform.errors import (
    PersistenceError,
    StorageIOError,
    WindowsApiError,
)

pytestmark = pytest.mark.h7_6_r2


class TestContractConstants:
    def test_normative_constant_values(self):
        # Документ 3 §3.3: точные значения нормативных констант.
        assert wapi.GENERIC_WRITE == 0x40000000
        assert wapi.CREATE_NEW == 1
        assert wapi.FILE_ATTRIBUTE_NORMAL == 0x80
        assert wapi.FILE_FLAG_WRITE_THROUGH == 0x80000000
        assert wapi.MAX_PATH == 260
        assert wapi.ERROR_ACCESS_DENIED == 5
        assert wapi.ERROR_SHARING_VIOLATION == 32
        assert wapi.ERROR_FILE_EXISTS == 80
        assert wapi.INVALID_HANDLE_VALUE == ctypes.c_void_p(-1).value

    def test_forbidden_disposition_constants_absent(self):
        # CREATE_ALWAYS/OPEN_ALWAYS/TRUNCATE_EXISTING/OPEN_EXISTING не
        # существуют в модуле порта как доступные константы (нет
        # операционной точки их использования).
        for forbidden in ("CREATE_ALWAYS", "OPEN_ALWAYS",
                          "TRUNCATE_EXISTING", "OPEN_EXISTING",
                          "FILE_FLAG_OVERLAPPED",
                          "FILE_FLAG_DELETE_ON_CLOSE", "GENERIC_READ"):
            assert not hasattr(wapi, forbidden), forbidden


class TestPortSurface:
    def test_port_methods_exist(self):
        api_methods = [
            "create_file_w", "write_file", "flush_file_buffers",
            "close_handle", "get_volume_information_w",
        ]
        for name in api_methods:
            assert callable(getattr(wapi.WindowsKernel32Api, name))

    def test_no_handle_fd_conversion_in_port_source(self):
        # Документ 3 §2.4/B-2B: порт работает ТОЛЬКО с HANDLE;
        # преобразования HANDLE↔fd и CRT-вызовы отсутствуют.
        source = inspect.getsource(wapi)
        for forbidden in ("get_osfhandle", "_open_osfhandle", "msvcrt",
                          "os.fdopen", "os.read", "fileno"):
            assert forbidden not in source, forbidden

    def test_platform_guard_on_non_windows(self):
        if os.name == "nt":
            pytest.skip("platform guard applies to non-Windows hosts only")
        with pytest.raises(StorageIOError) as excinfo:
            wapi.WindowsKernel32Api()
        assert excinfo.value.step == "platform_guard"
        assert "no fallback" in str(excinfo.value)

    def test_windows_api_error_carries_api_name_and_code(self):
        err = WindowsApiError("CreateFileW", 80, "path=xyz")
        assert err.api_name == "CreateFileW"
        assert err.win32_code == 80
        assert "80" in str(err)
        assert isinstance(err, PersistenceError)  # единый базовый класс
        assert not isinstance(err, StorageIOError)  # seam-класс домена


@pytest.mark.windows_integration
class TestRealWindowsApiSequence:
    """РЕАЛЬНЫЙ kernel32 — только на Windows (os.name == 'nt')."""

    def test_real_create_new_writes_flushes_closes(self, tmp_path,
                                                   real_windows_api):
        from durable_persistence.platform.retry import RetryClock
        from durable_persistence.platform.windows_api import (
            CREATE_NEW,
            FILE_ATTRIBUTE_NORMAL,
            GENERIC_WRITE,
        )
        target = os.path.join(str(tmp_path), "real-port-ack.json")
        payload = b'{"real":"kernel32"}\n'

        handle = real_windows_api.create_file_w(
            target,
            desired_access=GENERIC_WRITE,
            share_mode=0,
            creation_disposition=CREATE_NEW,
            flags_and_attributes=FILE_ATTRIBUTE_NORMAL,
        )
        assert isinstance(handle, int) and handle > 0

        written = real_windows_api.write_file(handle, payload)
        assert written == len(payload)

        # FlushFileBuffers на том же HANDLE (документированный сброс
        # данных и metadata ФАЙЛА; namespace durability НЕ заявляется).
        real_windows_api.flush_file_buffers(handle)
        real_windows_api.close_handle(handle)

        with open(target, "rb") as fh:
            assert fh.read() == payload

    def test_real_create_new_error_file_exists(self, tmp_path,
                                               real_windows_api):
        from durable_persistence.platform.windows_api import (
            CREATE_NEW,
            FILE_ATTRIBUTE_NORMAL,
            GENERIC_WRITE,
        )
        target = os.path.join(str(tmp_path), "real-exists.json")
        real_windows_api.create_file_w(
            target,
            desired_access=GENERIC_WRITE,
            share_mode=0,
            creation_disposition=CREATE_NEW,
            flags_and_attributes=FILE_ATTRIBUTE_NORMAL,
        )
        with pytest.raises(WindowsApiError) as excinfo:
            real_windows_api.create_file_w(
                target,
                desired_access=GENERIC_WRITE,
                share_mode=0,
                creation_disposition=CREATE_NEW,
                flags_and_attributes=FILE_ATTRIBUTE_NORMAL,
            )
        assert excinfo.value.api_name == "CreateFileW"
        assert excinfo.value.win32_code == 80

    def test_real_error_persists_via_get_last_error(self, tmp_path,
                                                    real_windows_api):
        # GetLastError корректен при use_last_error=True даже после
        # промежуточных вызовов Python (ctypes сохраняет код).
        from durable_persistence.platform.windows_api import (
            CREATE_NEW,
            FILE_ATTRIBUTE_NORMAL,
            GENERIC_WRITE,
        )
        target = os.path.join(str(tmp_path), "real-code.json")
        real_windows_api.create_file_w(
            target,
            desired_access=GENERIC_WRITE,
            share_mode=0,
            creation_disposition=CREATE_NEW,
            flags_and_attributes=FILE_ATTRIBUTE_NORMAL,
        )
        with pytest.raises(WindowsApiError) as excinfo:
            real_windows_api.create_file_w(
                target,
                desired_access=GENERIC_WRITE,
                share_mode=0,
                creation_disposition=CREATE_NEW,
                flags_and_attributes=FILE_ATTRIBUTE_NORMAL,
            )
        assert excinfo.value.win32_code == wapi.ERROR_FILE_EXISTS

    def test_real_close_handle_invalid(self, real_windows_api):
        # CloseHandle по уже закрытому handle → отказ с кодом
        # INVALID_HANDLE_VALUE (6). Гигиена: повторное закрытие не
        # выполняется примитивом; тест фиксирует семантику API.
        from durable_persistence.platform.windows_api import (
            CREATE_NEW,
            FILE_ATTRIBUTE_NORMAL,
            GENERIC_WRITE,
        )
        import tempfile
        directory = tempfile.mkdtemp()
        target = os.path.join(directory, "real-close.json")
        handle = real_windows_api.create_file_w(
            target,
            desired_access=GENERIC_WRITE,
            share_mode=0,
            creation_disposition=CREATE_NEW,
            flags_and_attributes=FILE_ATTRIBUTE_NORMAL,
        )
        assert real_windows_api._kernel32.CloseHandle(
            ctypes.c_void_p(handle)
        ) == 1  # прямое закрытие для подготовки негатива
        with pytest.raises(WindowsApiError) as excinfo:
            real_windows_api.close_handle(handle)
        assert excinfo.value.api_name == "CloseHandle"
        assert excinfo.value.win32_code == 6  # ERROR_INVALID_HANDLE
