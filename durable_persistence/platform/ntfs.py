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


def volume_root_for(directory):
    """Корень тома для каталога (Windows-семантика путей, ntpath).

    Возвращает строку вида "C:\\". Для пути без буквы диска
    (определить том невозможно) — StorageIOError (fail-closed).
    Длинные пути с префиксом \\\\?\\ не поддерживаются (документ 3 §4).
    """
    if not isinstance(directory, str) or not directory:
        raise StorageIOError(
            "directory must be a non-empty string to resolve its volume",
            step="volume_root",
        )
    if directory.startswith("\\\\?\\") or directory.startswith("//?/"):
        raise StorageIOError(
            "extended-length path prefix (\\\\?\\) is not supported "
            f"(document 3 §4): {directory!r}",
            step="volume_root",
        )
    absolute = ntpath.abspath(directory)
    drive, _ = ntpath.splitdrive(absolute)
    if not drive:
        raise StorageIOError(
            "cannot determine volume root for directory (no drive "
            f"component): {directory!r}",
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
