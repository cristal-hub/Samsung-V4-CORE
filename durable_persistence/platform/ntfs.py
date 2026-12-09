# SAMSUNG V4 CORE — H7.6 — R2
# durable_persistence/platform/ntfs.py — ПЛАТФОРМЕННАЯ ПРОВЕРКА
# ФАЙЛОВОЙ СИСТЕМЫ ТОМА (GetVolumeInformation; документ 3 §4)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Требования ТЗ R2 §6 и документа 3 §4:
#   * определить файловую систему целевого тома через ДОКУМЕНТИРОВАННЫЙ
#     Windows API GetVolumeInformation (W-вариант, wide-пути);
#   * разрешить ТОЛЬКО NTFS; не-NTFS — fail-closed;
#   * ошибки определения тома — fail-closed;
#   * НЕ подменять проверку эвристикой по расширению, имени диска или
#     наличию файлов;
#   * сетевые тома, FAT32, exFAT, ReFS, Linux и другие платформы НЕ
#     поддерживаются и НЕ заявляются (OD-H76-8).
#
# Правка R2-B (определение корня тома, платформонезависимо):
#   * volume_root_for() допускает ТОЛЬКО путь с ЯВНО указанным
#     drive-компонентом и определяет его чисто лексически
#     (ntpath.splitdrive по ИСХОДНОЙ строке);
#   * ntpath.abspath() НЕ применяется: на Windows он автоматически
#     добавляет ТЕКУЩИЙ диск к пути без drive-компонента
#     (GetFullPathName), что маскировало отсутствие диска
#     (платформенное расхождение Windows/Linux);
#   * UNC/сетевые пути и DOS device-пути (\\.\) — fail-closed:
#     сетевые тома не входят в заявленную конфигурацию R2 (OD-H76-8).
#
# ГРАНИЦА R2: здесь реализована ТОЛЬКО платформенная проверка тома.
# Полный init_storage (StorageRoot, storage_format.json, discovery) —
# этап R3 и в R2 не реализуется (ТЗ R2 §6). Вызов проверки на каждый
# durable_write_once НЕ выполняется: последовательность документа 3
# §3.1 не включает NTFS-проверку; место проверки — init_storage (R3).

import ntpath

from durable_persistence.platform.errors import StorageIOError, WindowsApiError
from durable_persistence.platform.windows_api import WindowsKernel32Api

__all__ = [
    "NTFS_FILE_SYSTEM_NAME",
    "volume_root_for",
    "get_volume_file_system",
    "ensure_ntfs_volume",
]

NTFS_FILE_SYSTEM_NAME = "NTFS"

# Разрешённая ФС ровно одна (документ 3 §4: FAT32/exFAT отвергнуты).
_ALLOWED_FILE_SYSTEMS = frozenset({"NTFS"})

# Буква локального диска — ровно одна ASCII-буква A-Z/a-z (правка
# R2-B). Юникод-буквы (str.isalpha) буквами дисков на Windows НЕ
# являются; проверка лексическая и не зависит от локали/платформы.
_ASCII_DRIVE_LETTERS = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "abcdefghijklmnopqrstuvwxyz"
)


def _is_explicit_local_drive(drive):
    """Drive-компонент от ntpath.splitdrive обязан быть ровно 'X:'.

    X — ровно одна ASCII-буква (A-Z/a-z), затем ':'. Проверка чисто
    лексическая: drive-компонент должен быть ЯВНО присутствовать в
    исходной строке — никакие компоненты не добавляются из текущего
    диска/рабочего каталога (правка R2-B).
    """
    return (len(drive) == 2 and drive[1] == ":"
            and drive[0] in _ASCII_DRIVE_LETTERS)


def volume_root_for(directory):
    """Корень тома для каталога (Windows-семантика путей, ntpath).

    Возвращает строку вида "C:\\" (регистр буквы диска сохраняется как
    в исходном пути). Допускается ТОЛЬКО путь с ЯВНО указанным
    drive-компонентом: "C:\\storage", "C:\\storage\\deep\\dir",
    "d:/x/y", "C:storage" (drive-relative форма с явным "C:").

    Drive-компонент определяется ЧИСТО ЛЕКСИЧЕСКИ — ntpath.splitdrive
    по ИСХОДНОЙ строке, ДО любых операций нормализации. Нормализация
    (ntpath.abspath) НЕ применяется: на Windows она автоматически
    добавляет ТЕКУЩИЙ диск к пути без drive-компонента (GetFullPathName),
    из-за чего пути "/unix/style/path" и "relative\\no\\drive" могли
    ошибочно пройти проверку наличия диска на Windows, проходя на Linux
    (платформенное расхождение, правка R2-B). Результат не зависит от
    текущего рабочего каталога и буквы системного диска.

    Fail-closed StorageIOError (step="volume_root"):
      * не-string или пустая строка;
      * нет явно указанного drive-компонента ("/unix/style/path",
        "relative\\no\\drive", "\\storage", "."), включая формы, где
        abspath на Windows подставил бы текущий диск;
      * drive-компонент не является ASCII-буквой ("1:/x", "Ц:\\дир");
      * UNC/сетевые пути ("\\\\server\\share\\dir") — сетевые тома не
        входят в заявленную конфигурацию R2 (OD-H76-8);
      * extended-length/device-пути ("\\\\?\\...", "//?/...",
        "\\\\.\\...") — не поддерживаются (документ 3 §4).

    POSIX fallback не вводится: функция определена только для
    Windows-семантики путей (ntpath) целевой конфигурации H7.6.
    """
    if not isinstance(directory, str) or not directory:
        raise StorageIOError(
            "directory must be a non-empty string to resolve its volume",
            step="volume_root",
        )
    # Явно указанный drive проверяется ДО любых операций расширения
    # пути. ntpath.splitdrive — чисто лексическая операция над исходной
    # строкой: не обращается к рабочему каталогу/ФС и ведёт себя
    # одинаково на Windows и Linux, в отличие от ntpath.abspath (на
    # Windows добавляет текущий диск — расхождение правки R2-B).
    if directory.startswith("\\\\?\\") or directory.startswith("//?/"):
        raise StorageIOError(
            "extended-length path prefix (\\\\?\\) is not supported "
            f"(document 3 §4): {directory!r}",
            step="volume_root",
        )
    if directory.startswith("\\\\") or directory.startswith("//"):
        raise StorageIOError(
            "UNC/network and device paths are not supported: network "
            "volumes are not part of the declared R2 configuration "
            f"(OD-H76-8): {directory!r}",
            step="volume_root",
        )
    drive, _ = ntpath.splitdrive(directory)
    if not _is_explicit_local_drive(drive):
        raise StorageIOError(
            "cannot determine volume root for directory (no explicit "
            f"drive component): {directory!r}",
            step="volume_root",
        )
    return drive + "\\"


def get_volume_file_system(directory, *, api=None):
    """Имя файловой системы тома, содержащего directory (строка).

    Вызывает GetVolumeInformationW через порт api (по умолчанию —
    production-адаптер WindowsKernel32Api). Ошибка вызова API и
    невозможность определить том — fail-closed StorageIOError.
    Возвращаемое значение — имя ФС как вернул API (например, "NTFS").
    """
    if api is None:
        api = WindowsKernel32Api()
    volume_root = volume_root_for(directory)
    try:
        fs_name = api.get_volume_information_w(volume_root)
    except WindowsApiError as exc:
        raise StorageIOError(
            "volume file system determination failed "
            f"(win32_code={exc.win32_code}) for volume root "
            f"{volume_root!r}",
            api_name=exc.api_name,
            win32_code=exc.win32_code,
            target=directory,
            step="volume_information",
        ) from exc
    return fs_name


def ensure_ntfs_volume(directory, *, api=None):
    """Fail-closed проверка: том directory должен быть NTFS (§4).

    Не-NTFS (FAT32/exFAT/ReFS/сетевые) и ошибка определения тома —
    StorageIOError. Сравнение имени ФС — без учёта регистра.
    Никаких эвристик: только документированный GetVolumeInformationW.
    """
    fs_name = get_volume_file_system(directory, api=api)
    normalized = (fs_name or "").strip().upper()
    if normalized not in _ALLOWED_FILE_SYSTEMS:
        raise StorageIOError(
            "storage volume file system is not NTFS: "
            f"{fs_name!r}; only NTFS is allowed "
            f"(document 3 §4; OD-H76-8)",
            target=directory,
            step="ntfs_check",
        )
    return normalized
