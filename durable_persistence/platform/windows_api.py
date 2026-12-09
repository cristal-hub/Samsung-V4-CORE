# SAMSUNG V4 CORE — H7.6 — R2
# durable_persistence/platform/windows_api.py — РЕАЛЬНЫЙ ПОРТ WinAPI
# (ctypes → kernel32) ДЛЯ НОРМАТИВНОЙ ПОСЛЕДОВАТЕЛЬНОСТИ ДОКУМЕНТА 3 §3.1
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Нормативные источники (документ 3 §3.3 — точная сигнатура):
#   CreateFileW(GENERIC_WRITE, dwShareMode=0, CREATE_NEW,
#               FILE_ATTRIBUTE_NORMAL[, FILE_FLAG_WRITE_THROUGH — опция])
#   WriteFile(h, payload, len, &written, lpOverlapped=NULL)
#   FlushFileBuffers(h)
#   CloseHandle(h)
#   GetVolumeInformationW(root, ...) — NTFS-проверка (документ 3 §4)
#
# ЖЁСТКИЕ ПРАВИЛА ЭТОГО СЛОЯ:
#   * работа ТОЛЬКО с HANDLE; файловый дескриптор в этом пути НЕ
#     создаётся; никакие преобразования HANDLE↔fd не выполняются
#     (документ 3 §2.4, B-2B: CRT-вскрытие HANDLE запрещено);
#   * только CREATE_NEW как способ создания; альтернативные
#     disposition перезаписи/усечения/дозаписи и запись через открытие
#     существующего объекта НЕ используются (§3.3);
#   * синхронный HANDLE: перекрытый (overlapped) режим НЕ используется;
#     lpOverlapped = NULL (§3.1);
#   * каждый отказ WinAPI (FALSE / INVALID_HANDLE_VALUE) поднимает
#     WindowsApiError с исходным кодом GetLastError (use_last_error=True);
#   * платформа: только Windows (os.name == "nt"); любой другой хост —
#     fail-closed StorageIOError, никакого скрытого fallback (ТЗ R2 §13).
#
# Класс WindowsKernel32Api — единственный production-адаптер порта.
# Тесты подменяют порт целиком через внутренний seam-параметр примитива;
# эта точка подмены — fault-injection seam (ТЗ R2 §8), не публичный API.

import ctypes
import os

from durable_persistence.platform.errors import StorageIOError, WindowsApiError

__all__ = [
    "GENERIC_WRITE",
    "CREATE_NEW",
    "FILE_ATTRIBUTE_NORMAL",
    "FILE_FLAG_WRITE_THROUGH",
    "INVALID_HANDLE_VALUE",
    "MAX_PATH",
    "ERROR_ACCESS_DENIED",
    "ERROR_SHARING_VIOLATION",
    "ERROR_FILE_EXISTS",
    "WindowsKernel32Api",
]

# --- константы WinAPI (точные значения, документ 3 §3.3) --------------------
GENERIC_WRITE = 0x40000000          # dwDesiredAccess (запись)
CREATE_NEW = 1                      # dwCreationDisposition — только новое имя
FILE_ATTRIBUTE_NORMAL = 0x80        # dwFlagsAndAttributes (база)
FILE_FLAG_WRITE_THROUGH = 0x80000000  # ОПЦИОНАЛЬНОЕ усиление, не норма пути
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
MAX_PATH = 260                      # документ 3 §4: пути артефактов < MAX_PATH

ERROR_ACCESS_DENIED = 5             # транзиентный (delete-pending/блокировки)
ERROR_SHARING_VIOLATION = 32        # транзиентный (внешний держатель handle)
ERROR_FILE_EXISTS = 80              # постоянный: write-once отказ

_FS_NAME_BUFFER_CHARS = 261         # буфер имени ФС (NTFS + терминатор)


class WindowsKernel32Api:
    """Production-адаптер порта WinAPI (ctypes, kernel32, только HANDLE).

    Единственный источник реальных вызовов примитива. Не выполняет
    НИКАКИХ преобразований HANDLE в файловый дескриптор и обратно.
    На не-Windows хосте конструктор завершается отказом (fail-closed),
    никакого POSIX-замещения не существует.
    """

    def __init__(self):
        if os.name != "nt":
            # fail-closed: примитив нормативно определён ТОЛЬКО для
            # Windows + локальная NTFS (OD-H76-8; документ 3 §4);
            # скрытый fallback на POSIX/stdlib запрещён (ТЗ R2 §13).
            raise StorageIOError(
                "Windows platform required: kernel32 port is available "
                "only on Windows (os.name == 'nt'); no fallback exists",
                api_name="WindowsKernel32Api",
                step="platform_guard",
            )
        self._kernel32 = ctypes.WinDLL("kernel32.dll", use_last_error=True)
        self._bind_signatures()

    def _bind_signatures(self):
        k = self._kernel32
        k.CreateFileW.restype = ctypes.c_void_p
        k.CreateFileW.argtypes = [
            ctypes.c_wchar_p,            # lpFileName
            ctypes.c_uint32,             # dwDesiredAccess
            ctypes.c_uint32,             # dwShareMode
            ctypes.c_void_p,             # lpSecurityAttributes (NULL)
            ctypes.c_uint32,             # dwCreationDisposition
            ctypes.c_uint32,             # dwFlagsAndAttributes
            ctypes.c_void_p,             # hTemplateFile (NULL)
        ]
        k.WriteFile.restype = ctypes.c_int          # BOOL
        k.WriteFile.argtypes = [
            ctypes.c_void_p,             # hFile (HANDLE, синхронный)
            ctypes.c_char_p,             # lpBuffer (bytes)
            ctypes.c_uint32,             # nNumberOfBytesToWrite
            ctypes.POINTER(ctypes.c_uint32),  # lpNumberOfBytesWritten
            ctypes.c_void_p,             # lpOverlapped (NULL — §3.1)
        ]
        k.FlushFileBuffers.restype = ctypes.c_int   # BOOL
        k.FlushFileBuffers.argtypes = [ctypes.c_void_p]
        k.CloseHandle.restype = ctypes.c_int        # BOOL
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        k.GetVolumeInformationW.restype = ctypes.c_int  # BOOL
        k.GetVolumeInformationW.argtypes = [
            ctypes.c_wchar_p,            # lpRootPathName ("C:\\")
            ctypes.c_wchar_p,            # lpVolumeNameBuffer (NULL)
            ctypes.c_uint32,             # nVolumeNameSize (0)
            ctypes.POINTER(ctypes.c_uint32),  # lpVolumeSerialNumber (NULL)
            ctypes.POINTER(ctypes.c_uint32),  # lpMaximumComponentLength (NULL)
            ctypes.POINTER(ctypes.c_uint32),  # lpFileSystemFlags (NULL)
            ctypes.c_wchar_p,            # lpFileSystemNameBuffer
            ctypes.c_uint32,             # nFileSystemNameSize
        ]

    # --- шаг 1: CreateFileW(CREATE_NEW) --------------------------------------
    def create_file_w(self, path, *, desired_access, share_mode,
                      creation_disposition, flags_and_attributes):
        """CreateFileW с точными параметрами документа 3 §3.3.

        Возвращает HANDLE (int). INVALID_HANDLE_VALUE → WindowsApiError
        с исходным кодом GetLastError (например, ERROR_FILE_EXISTS=80
        при существующем имени — контракт атомарности создания).
        """
        handle = self._kernel32.CreateFileW(
            path,
            desired_access,
            share_mode,
            None,                        # lpSecurityAttributes = NULL
            creation_disposition,
            flags_and_attributes,
            None,                        # hTemplateFile = NULL
        )
        if handle is None or handle == INVALID_HANDLE_VALUE:
            raise WindowsApiError(
                "CreateFileW", ctypes.get_last_error(), f"path={path!r}"
            )
        return int(handle)

    # --- шаг 2: WriteFile с проверкой количества ------------------------------
    def write_file(self, handle, payload):
        """WriteFile(h, payload, len(payload), &written, NULL).

        Возвращает фактически записанное количество байтов. Отказ
        (FALSE) → WindowsApiError. Полноту записи проверяет примитив
        (written == len(payload) — документ 3 §3.1 шаг 2); повторная
        запись при любом исходе не выполняется (B-2E).
        """
        buffer = ctypes.create_string_buffer(payload, len(payload))
        written = ctypes.c_uint32(0)
        ok = self._kernel32.WriteFile(
            ctypes.c_void_p(handle),
            buffer,
            len(payload),
            ctypes.byref(written),
            None,                        # lpOverlapped = NULL (синхронный)
        )
        if not ok:
            raise WindowsApiError(
                "WriteFile", ctypes.get_last_error(),
                f"to_write={len(payload)}",
            )
        return int(written.value)

    # --- шаг 3: FlushFileBuffers ----------------------------------------------
    def flush_file_buffers(self, handle):
        """FlushFileBuffers(тот же HANDLE). FALSE → WindowsApiError.

        Документированный сброс данных и metadata ФАЙЛА (§2.5 свойство 3).
        Долговечность directory entry / namespace НЕ заявляется (U9).
        """
        ok = self._kernel32.FlushFileBuffers(ctypes.c_void_p(handle))
        if not ok:
            raise WindowsApiError("FlushFileBuffers", ctypes.get_last_error())

    # --- шаг 4: CloseHandle ----------------------------------------------------
    def close_handle(self, handle):
        """CloseHandle(тот же HANDLE). FALSE → WindowsApiError.

        Гигиена handle; НЕ маркер долговечности (B-2G). HANDLE после
        ошибки считается потенциально незакрытым и повторно не
        используется (документ 3 §3.1 шаг 4).
        """
        ok = self._kernel32.CloseHandle(ctypes.c_void_p(handle))
        if not ok:
            raise WindowsApiError("CloseHandle", ctypes.get_last_error())

    # --- NTFS-проверка (документ 3 §4) ------------------------------------------
    def get_volume_information_w(self, volume_root):
        """GetVolumeInformationW(volume_root) → имя файловой системы.

        Отказ вызова → WindowsApiError с исходным кодом. Решение
        NTFS/не-NTFS принимает ntfs.ensure_ntfs_volume (fail-closed).
        """
        fs_buffer = ctypes.create_unicode_buffer(_FS_NAME_BUFFER_CHARS)
        ok = self._kernel32.GetVolumeInformationW(
            volume_root,
            None, 0,                    # имя тома не запрашивается
            None, None, None,           # serial/max-component/flags (NULL)
            fs_buffer,
            _FS_NAME_BUFFER_CHARS,
        )
        if not ok:
            raise WindowsApiError(
                "GetVolumeInformationW", ctypes.get_last_error(),
                f"volume_root={volume_root!r}",
            )
        return fs_buffer.value
