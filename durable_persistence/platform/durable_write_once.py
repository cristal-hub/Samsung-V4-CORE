# SAMSUNG V4 CORE — H7.6 — R2
# durable_persistence/platform/durable_write_once.py — НОРМАТИВНЫЙ
# ПЛАТФОРМЕННЫЙ ПРИМИТИВ WRITE-ONCE (ДОКУМЕНТ 3 §3.1, ВАРИАНТ A)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Нормативная последовательность (OD-NEW-4 ACCEPT; документ 3 §3.1):
#
#   CreateFileW(CREATE_NEW) → WriteFile (проверка written == len) →
#   FlushFileBuffers → CloseHandle
#
# Все операции — через ОДИН И ТОТ ЖЕ Windows HANDLE; HANDLE НЕ
# преобразуется в файловый дескриптор; никаких CRT/Python-вызовов на
# этом HANDLE (§2.4, B-2B).
#
# ЧЕСТНАЯ ФОРМУЛИРОВКА ДОЛГОВЕЧНОСТИ (W-γ, документ 3 §3.2; ТЗ R2 §11):
# Реализована документированная последовательность CREATE_NEW →
# WriteFile → FlushFileBuffers → CloseHandle. Успешный FlushFileBuffers
# подтверждает выполнение документированного сброса данных и metadata
# ФАЙЛА. Namespace durability остаётся UNPROVEN (U9); фактическая
# сохранность при power-loss не доказана и требует отдельного R8-B на
# конкретной конфигурации. Имя `durable_write_once` — историческое/API-
# имя и НЕ является заявлением доказанной долговечности.
#
# ГРАНИЦА R2: примитив НЕ реализует recovery (R5), не классифицирует
# W-β-остатки (кроме документированного факта: частичный файл с
# финальным именем ОСТАЁТСЯ для будущей классификации), не удаляет и
# не исправляет частичные файлы, не реализует init_storage (R3) и
# NTFS-проверку на каждый вызов (место проверки — init_storage, R3).
#
# FAULT-INJECTION SEAM (ТЗ R2 §8): параметры `_api` и `_clock` —
# ВНУТРЕННИЕ seam-точки для детерминированных тестов; они НЕ входят в
# публичный контракт и НЕ должны использоваться production-кодом.
# Подмена seam не меняет реальную последовательность WinAPI в
# production-пути (по умолчанию — WindowsKernel32Api + RetryClock).

import os

from durable_persistence.platform.errors import (
    PersistenceError,
    StorageIOError,
    WindowsApiError,
)
from durable_persistence.platform.retry import create_file_with_retry
from durable_persistence.platform.windows_api import MAX_PATH, WindowsKernel32Api

__all__ = [
    "WriteOnceResult",
    "durable_write_once",
]

# Зарезервированные имена Windows (документированный перечень Microsoft
# «Naming Files, Paths, and Namespaces»; учитывается и имя с любым
# расширением: CON.txt). Список — дословно документированный.
_RESERVED_DEVICE_NAMES = frozenset({
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
})

# Символы, запрещённые документацией Microsoft в именах файлов.
_INVALID_FILENAME_CHARS = frozenset('<>:"|?*')

# Максимальная длина имени файла на NTFS (UTF-16 кодовые единицы).
_NTFS_MAX_FILENAME = 255


class WriteOnceResult:
    """Результат успешного примитива (иммутабельный).

    Атрибуты:
      target_path   — полный путь созданного артефакта (str);
      bytes_written — количество записанных байтов (== len(payload)).
    """

    __slots__ = ("target_path", "bytes_written")

    def __init__(self, target_path, bytes_written):
        object.__setattr__(self, "target_path", target_path)
        object.__setattr__(self, "bytes_written", bytes_written)

    def __setattr__(self, name, value):  # иммутабельность
        raise AttributeError("WriteOnceResult is immutable")

    def __delattr__(self, name):
        raise AttributeError("WriteOnceResult is immutable")

    def __repr__(self):
        return (f"WriteOnceResult(target_path={self.target_path!r}, "
                f"bytes_written={self.bytes_written})")

    def __eq__(self, other):
        if not isinstance(other, WriteOnceResult):
            return NotImplemented
        return (self.target_path == other.target_path
                and self.bytes_written == other.bytes_written)

    def __hash__(self):
        return hash((self.target_path, self.bytes_written))


def _validate_directory_type(directory):
    if not isinstance(directory, str):
        raise TypeError(
            "directory must be str (pathlib and other types are not "
            "accepted by the R2 primitive contract)"
        )
    if not directory:
        raise ValueError("directory must be a non-empty string")


def _validate_filename(filename):
    """Контракт имени файла: без выхода за пределы каталога.

    Запрещены (ValueError): пустое имя; сепараторы путей ('/' и '\\')
    и, следовательно, абсолютные пути и вложенность; компоненты '.' и
    '..' (path traversal); символ NUL; управляющие символы; символы
    <>:"|?*; завершающие '.' или ' ' (Windows отбрасывает их, имя
    изменилось бы); зарезервированные имена устройств (включая с
    расширением: CON.txt); имя длиннее 255 (предел NTFS).

    Выход за пределы каталога исключён по построению: имя не содержит
    сепараторов, итоговый путь — ровно join(directory, filename).
    """
    if not isinstance(filename, str):
        raise TypeError("filename must be str")
    if not filename:
        raise ValueError("filename must be a non-empty string")
    if "/" in filename or "\\" in filename:
        raise ValueError(
            "filename must not contain path separators (write-once "
            "target is exactly join(directory, filename); path "
            "traversal is not possible by contract)"
        )
    if filename in (".", "..") or ".." in filename.split("."):
        raise ValueError(
            "filename must not contain '.'/'..' components (path "
            "traversal is forbidden)"
        )
    if "\x00" in filename:
        raise ValueError("filename must not contain NUL")
    for ch in filename:
        if ord(ch) < 0x20:
            raise ValueError(
                "filename must not contain control characters"
            )
        if ch in _INVALID_FILENAME_CHARS:
            raise ValueError(
                f"filename contains character forbidden on Windows: {ch!r}"
            )
    if filename.endswith(".") or filename.endswith(" "):
        raise ValueError(
            "filename must not end with '.' or ' ' (Windows would "
            "truncate it and the name would change)"
        )
    base = filename.split(".", 1)[0].upper()
    if base in _RESERVED_DEVICE_NAMES:
        raise ValueError(
            f"filename uses a reserved Windows device name: {base}"
        )
    if len(filename) > _NTFS_MAX_FILENAME:
        raise ValueError(
            f"filename longer than NTFS limit {_NTFS_MAX_FILENAME}"
        )


def durable_write_once(directory, filename, payload_bytes, *,
                       _api=None, _clock=None):
    """Документированная write-once запись (документ 3 §3.1, вариант A).

    Сигнатура (ТЗ R2 §7):
        durable_write_once(directory: str, filename: str,
                           payload_bytes: bytes) -> WriteOnceResult

    Аргументы:
      directory     — существующий каталог назначения (str); НЕ
                      создаётся автоматически (§3.1 шаг 0);
      filename      — имя файла без сепараторов (str); выход за
                      пределы каталога исключён контрактом имени;
      payload_bytes — ТОЧНО bytes (bytearray/memoryview/str не
                      принимаются; неявного кодирования нет; содержимое
                      без бизнес-ограничений; пустой payload допустим).

    Последовательность (все шаги — один и тот же HANDLE):
      0. каталог существует и является каталогом; диагностическая
         предпроверка target (НЕ защита от гонки);
      1. CreateFileW(GENERIC_WRITE, share=0, CREATE_NEW,
         FILE_ATTRIBUTE_NORMAL) с серией ретраев §3.4 (только
         транзиентные коды {32, 5}; ERROR_FILE_EXISTS →
         WriteOnceViolationError без ретрая);
      2. WriteFile(NULL overlapped) + проверка written == len;
         отказ/неполная запись → StorageIOError, БЕЗ повторной записи;
         частичный файл с финальным именем ОСТАЁТСЯ (классификация —
         будущий recovery, R5);
      3. FlushFileBuffers(тот же HANDLE);
      4. CloseHandle(тот же HANDLE); отказ НЕ маскируется;
         HANDLE повторно не используется;
      5. успех — только при успехе шагов 1-3 И шага 4.

    Исключения (закрытая модель, документ 4 §6):
      WriteOnceViolationError / StorageIOError; аргументные нарушения —
      TypeError/ValueError (контракт аргументов, не доменные коды).

    Долговечность: namespace durability — UNPROVEN (U9); сохранность
    при power-loss — UNPROVEN до R8-B (см. шапку модуля, W-γ).

    `_api`/`_clock` — внутренний fault-injection seam (ТЗ R2 §8), не
    публичный контракт; production-код должен оставлять их = None.
    """
    # --- контракт аргументов -------------------------------------------------
    _validate_directory_type(directory)
    _validate_filename(filename)
    if not isinstance(payload_bytes, bytes):
        raise TypeError(
            "payload_bytes must be exactly bytes; str is never "
            "implicitly encoded, bytearray/memoryview are not accepted "
            "(explicit bytes(payload) is required by the R2 contract)"
        )

    api = WindowsKernel32Api() if _api is None else _api

    # --- шаг 0: каталог существует и является каталогом ----------------------
    if not os.path.isdir(directory):
        raise StorageIOError(
            f"directory does not exist or is not a directory: {directory!r}",
            target=directory,
            step="ensure_directory",
        )

    target = os.path.join(directory, filename)
    if len(target) >= MAX_PATH:
        raise ValueError(
            f"resulting target path length {len(target)} must be less "
            "than MAX_PATH (260); extended-length paths are not "
            "supported (document 3 §4)"
        )

    # Диагностическая предпроверка target — НЕ защита от гонки
    # (защита — исключительно контракт CREATE_NEW, §3.1 шаг 1).
    _target_precheck_exists = os.path.exists(target)

    # --- шаг 1: CreateFileW(CREATE_NEW) + серия §3.4 -------------------------
    try:
        handle = create_file_with_retry(api, target, clock=_clock)
    except StorageIOError as exc:
        if _target_precheck_exists:
            # Только диагностика; поведение не меняет.
            exc.step = (exc.step or "") + (
                "; diagnostic precheck: target existed before step 1"
            )
        raise
    except PersistenceError:
        # WriteOnceViolationError: предпроверка согласована с кодом 80;
        # исход — только контракт CREATE_NEW.
        raise

    # --- шаги 2-4: одна последовательность, один HANDLE ----------------------
    primary_error = None
    close_error = None
    written = None
    try:
        try:
            # --- шаг 2: WriteFile + проверка полного количества ----------
            written = api.write_file(handle, payload_bytes)
            if written != len(payload_bytes):
                # Недопустимая неполная запись (документированная
                # семантика синхронного дискового handle); fail-closed;
                # ПОВТОРНАЯ ЗАПИСЬ НЕ ВЫПОЛНЯЕТСЯ (B-2E).
                raise StorageIOError(
                    "WriteFile incomplete write: "
                    f"written={written}, requested={len(payload_bytes)}; "
                    "no re-write is permitted (document 3 §3.1 step 2)",
                    api_name="WriteFile",
                    target=target,
                    step="write_file_length",
                )
            # --- шаг 3: FlushFileBuffers(тот же HANDLE) ------------------
            api.flush_file_buffers(handle)
        except WindowsApiError as exc:
            primary_error = StorageIOError(
                f"{exc.api_name} failed during write sequence "
                f"(win32_code={exc.win32_code}); fail-closed; target="
                f"{target!r}",
                api_name=exc.api_name,
                win32_code=exc.win32_code,
                target=target,
                step="write_sequence",
            )
            primary_error.__cause__ = exc
        except StorageIOError as exc:
            # R2-A (диагностика двойного отказа): fail-closed
            # StorageIOError шага 2 (неполная запись,
            # step=write_file_length) фиксируется как ОСНОВНАЯ ошибка,
            # а не проходит мимо обработчика напрямую из функции —
            # иначе отказ CloseHandle шага 4 (finally) НЕ попадал в
            # диагностику основной ошибки. Сама ошибка сохраняется
            # без изменений: api_name="WriteFile", written/requested
            # в сообщении; win32_code не выдумывается (частичная запись
            # возвращала успех и не несёт кода GetLastError).
            # Классификация, серия ретраев §3.4, нормативная
            # последовательность WinAPI, запрет повторной записи/закрытия
            # — без изменений.
            primary_error = exc
    finally:
        # --- шаг 4: CloseHandle(тот же HANDLE) — на любом выходе -------
        # (правило шага 4 документа 3 §3.1: handle закрыть на выходе).
        try:
            api.close_handle(handle)
        except WindowsApiError as exc:
            close_error = exc
        handle = None  # HANDLE повторно не используется ни при каком исходе

    # --- шаг 5: возврат успеха только при полном успехе -----------------------
    if primary_error is not None:
        if close_error is not None:
            # Отказ закрытия при уже неуспешной последовательности:
            # фиксируется в диагностике, основную ошибку не подменяет.
            primary_error.step = (primary_error.step or "")
            primary_error.step += (
                f"; close_handle also failed (win32_code="
                f"{close_error.win32_code})"
            )
        raise primary_error

    if close_error is not None:
        # Отказ CloseHandle НЕ маскируется успешными шагами 1-3
        # (документ 3 §3.1 шаг 4): fail-closed.
        raise StorageIOError(
            "CloseHandle failed after successful write sequence "
            f"(win32_code={close_error.win32_code}); success is not "
            f"returned; target={target!r}",
            api_name="CloseHandle",
            win32_code=close_error.win32_code,
            target=target,
            step="close_handle",
        ) from close_error

    return WriteOnceResult(target_path=target,
                           bytes_written=len(payload_bytes))
