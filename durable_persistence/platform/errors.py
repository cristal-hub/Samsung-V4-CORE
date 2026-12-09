# SAMSUNG V4 CORE — H7.6 — R2
# durable_persistence/platform/errors.py — МОДЕЛЬ ОШИБОК ПЛАТФОРМЕННОГО
# ПРИМИТИВА (документ 4 §6, закрытый перечень; R2-подмножество)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Нормативные источники:
#   * WINDOWS_NTFS_DURABILITY_CONTRACT.md §3.1-3.4 (документ 3);
#   * H7_6_API_AND_DATA_CONTRACTS.md §6 (документ 4) — закрытая модель
#     ошибок; никакие новые доменные коды H76-B-xxN не вводятся.
#
# Публичное R2-подмножество закрытой модели (ТЗ R2 §7):
#   * StorageIOError          — IO-отказ, fail-closed (в т.ч. disk-full);
#   * WriteOnceViolationError — write-once нарушение
#                               (ERROR_FILE_EXISTS, H76-B-26N).
# PersistenceError — общий базовый класс (разрешён ТЗ R2 §7).
# WindowsApiError — ВНУТРЕННЯЯ seam-ошибка платформенного слоя,
# несущая исходный код WinAPI для диагностики; в публичный контракт
# доменных ошибок не входит и наружу примитива не пробрасывается.
#
# Запрещено переопределять семантику классов: это закрытая модель.

from __future__ import annotations

__all__ = [
    "PersistenceError",
    "StorageIOError",
    "WriteOnceViolationError",
    "WindowsApiError",
]


class PersistenceError(Exception):
    """Общий базовый класс ошибок persistence-слоя H7.6 (ТЗ R2 §7).

    Наличие базового класса упрощает контракт вызова: вызывающий код
    может перехватывать PersistenceError, не зная полного перечня.
    Семантика подклассов закрыта документом 4 §6.
    """


class StorageIOError(PersistenceError):
    """IO-отказ пути записи — fail-closed (документ 4 §6).

    Возникает при: отказе/неполной записи WriteFile; отказе
    FlushFileBuffers; отказе CloseHandle (не маскируется успешным
    flush — документ 3 §3.1 шаг 4); постоянных WinAPI-ошибках
    CreateFileW, не входящих в транзиентные коды; исчерпании
    retry-серии; истечении deadline серии (документ 3 §3.4);
    отказе NTFS-проверки тома (документ 3 §4); недоступности
    каталога назначения (§3.1 шаг 0); недоступности Windows-платформы.

    Атрибуты диагностики (сохраняют исходный WinAPI error code, ТЗ
    R2 §7): api_name, win32_code (None, если отказ не от WinAPI),
    target, step, attempts.
    """

    def __init__(self, message, *, api_name=None, win32_code=None,
                 target=None, step=None, attempts=None):
        super().__init__(message)
        self.api_name = api_name
        self.win32_code = win32_code
        self.target = target
        self.step = step
        self.attempts = attempts


class WriteOnceViolationError(PersistenceError):
    """Write-once нарушение: целевое имя уже существует (H76-B-26N).

    Единственный источник — задокументированный контракт
    CreateFileW(CREATE_NEW): отказ ERROR_FILE_EXISTS (80) при
    существующем имени, включая проигранную гонку создателей
    (документ 3 §2.1, §3.1 шаг 1). Никогда не порождается
    предварительной проверкой существования (она диагностическая и
    не является защитой от гонки). Не повторяется (документ 3 §3.4).
    """

    def __init__(self, message, *, win32_code=None, target=None):
        super().__init__(message)
        self.win32_code = win32_code
        self.target = target


class WindowsApiError(PersistenceError):
    """ВНУТРЕННЯЯ seam-ошибка платформенного слоя (не публичный API).

    Несёт имя WinAPI-вызова и исходный код GetLastError. Поднимается
    адаптером порта WinAPI при отказе вызова (FALSE /
    INVALID_HANDLE_VALUE). Примитив преобразует её в закрытую модель
    (StorageIOError / WriteOnceViolationError); наружу не пробрасывается.

    Атрибуты: api_name (str), win32_code (int), detail (str).
    """

    def __init__(self, api_name, win32_code, detail=""):
        super().__init__(
            f"{api_name} failed: win32_code={win32_code} {detail}".rstrip()
        )
        self.api_name = api_name
        self.win32_code = win32_code
        self.detail = detail
