# SAMSUNG V4 CORE — H7.6 — R2
# durable_persistence/platform/retry.py — RETRY/DEADLINE-СЕРИЯ ШАГА 1
# (CreateFileW) ПО КОНТРАКТУ ДОКУМЕНТА 3 §3.4 (Correction A-5)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Нормативные константы серии (документ 3 §3.4, точные значения):
#   * максимум 3 попытки всего (1 начальная + 2 повторных);
#   * backoff-константы {50 ms, 200 ms};
#   * deadline серии 15 с wall-clock — измеряется ТОЛЬКО платформенным
#     адаптером (RetryClock.monotonic) внутри одного вызова;
#     исчерпание → StorageIOError;
#   * ретраи применимы ТОЛЬКО к шагу 1 (CreateFileW) и ТОЛЬКО для
#     ERROR_SHARING_VIOLATION (32) и ERROR_ACCESS_DENIED (5);
#   * ERROR_FILE_EXISTS (80) — write-once отказ, НИКОГДА не повторяется;
#   * любой другой код — постоянный отказ, НИКОГДА не повторяется;
#   * WriteFile / FlushFileBuffers / CloseHandle — без ретраев
#     (fail-closed немедленно, документ 3 §3.4 п.4).
#
# Wall-clock НЕ попадает в persistence-артефакты, НЕ участвует в
# нумерации поколений / порядке подтверждений и НЕ служит
# доказательством порядка долговечных записей (B-2; документ 3 §3.4 п.3).
#
# Изолированный адаптер времени (RetryClock) — санкционированный
# fault-injection seam (ТЗ R2 §5/§8): тесты подменяют его и управляют
# временем детерминированно, без реального sleep.

import time

from durable_persistence.platform.errors import (
    StorageIOError,
    WindowsApiError,
    WriteOnceViolationError,
)
from durable_persistence.platform.windows_api import (
    ERROR_ACCESS_DENIED,
    ERROR_FILE_EXISTS,
    ERROR_SHARING_VIOLATION,
    FILE_ATTRIBUTE_NORMAL,
    GENERIC_WRITE,
)

__all__ = [
    "RETRY_MAX_ATTEMPTS",
    "RETRY_BACKOFF_SECONDS",
    "RETRY_DEADLINE_SECONDS",
    "TRANSIENT_CREATE_ERROR_CODES",
    "RetryClock",
    "RetryPolicy",
    "classify_create_failure",
    "create_file_with_retry",
]

RETRY_MAX_ATTEMPTS = 3                       # 1 начальная + 2 повторных
RETRY_BACKOFF_SECONDS = (0.050, 0.200)       # backoff-константы {50 ms, 200 ms}
RETRY_DEADLINE_SECONDS = 15.0                # deadline серии, wall-clock

TRANSIENT_CREATE_ERROR_CODES = frozenset({
    ERROR_SHARING_VIOLATION,                 # 32
    ERROR_ACCESS_DENIED,                     # 5 (delete-pending/блокировки)
})

_CLS_WRITE_ONCE = "write_once_violation"
_CLS_TRANSIENT = "transient"
_CLS_PERMANENT = "permanent"

# Нормативные параметры шага 1 (документ 3 §3.3) — константы, не параметры
_NORMATIVE_DESIRED_ACCESS = GENERIC_WRITE      # GENERIC_WRITE
_NORMATIVE_SHARE_MODE = 0                      # эксклюзивно; однописатель L-19
_NORMATIVE_DISPOSITION = 1                     # CREATE_NEW — единственный путь
_NORMATIVE_FLAGS = FILE_ATTRIBUTE_NORMAL       # синхронный handle (§3.1)


class RetryClock:
    """Production-адаптер времени/ожидания (wall-clock, monotonic).

    Единственная точка контакта серии с временем. В persistence-
    артефакты время НЕ записывается и в порядке подтверждений НЕ
    участвует (B-2). Тесты подменяют этот адаптер (seam ТЗ R2 §5).
    """

    def monotonic(self):
        return time.monotonic()

    def sleep(self, seconds):
        time.sleep(seconds)


class RetryPolicy:
    """Иммутабельные нормативные константы серии документа 3 §3.4.

    Значения по умолчанию — ТОЧНО контрактные; изменение констант
    вне контракта не предусмотрено (параметр существует только как
    внутренний seam для тестов).
    """

    __slots__ = ("max_attempts", "backoff_seconds", "deadline_seconds")

    def __init__(self, max_attempts=RETRY_MAX_ATTEMPTS,
                 backoff_seconds=RETRY_BACKOFF_SECONDS,
                 deadline_seconds=RETRY_DEADLINE_SECONDS):
        self.max_attempts = max_attempts
        self.backoff_seconds = tuple(backoff_seconds)
        self.deadline_seconds = deadline_seconds


def classify_create_failure(win32_code):
    """Классификация кода отказа CreateFileW по документу 3 §3.4.

    Возвращает одну из строк:
      "write_once_violation" — ERROR_FILE_EXISTS: отказ
          WriteOnceViolationError, БЕЗ ретрая;
      "transient"            — ERROR_SHARING_VIOLATION /
          ERROR_ACCESS_DENIED: ограниченная серия ретраев;
      "permanent"            — любой другой код: StorageIOError,
          fail-closed, БЕЗ ретрая.
    """
    if win32_code == ERROR_FILE_EXISTS:
        return _CLS_WRITE_ONCE
    if win32_code in TRANSIENT_CREATE_ERROR_CODES:
        return _CLS_TRANSIENT
    return _CLS_PERMANENT


def create_file_with_retry(api, path, *, clock=None, policy=None):
    """Шаг 1 документа 3 §3.1 с серией ретраев §3.4.

    Вызывает api.create_file_w с ТОЧНЫМИ нормативными параметрами
    документа 3 §3.3 (GENERIC_WRITE; dwShareMode=0; CREATE_NEW;
    FILE_ATTRIBUTE_NORMAL). Возвращает HANDLE (int). Исключения:
      * WriteOnceViolationError — ERROR_FILE_EXISTS (80), без ретрая;
      * StorageIOError — постоянный код; исчерпание серии попыток;
        истечение deadline (исходный win32_code сохраняется в
        диагностике).

    Правила серии (документ 3 §3.4): ретраятся ТОЛЬКО транзиентные
    коды {32, 5} и ТОЛЬКО шаг CreateFileW; попытки считаются счётчиком
    (безусловный предел max_attempts=3); backoff между попытками —
    50 ms, затем 200 ms; deadline серии 15 с измеряется ТОЛЬКО
    адаптером clock.monotonic(); новая попытка НЕ начинается после
    исчерпания deadline.
    """
    if clock is None:
        clock = RetryClock()
    if policy is None:
        policy = RetryPolicy()

    started_at = clock.monotonic()
    deadline_at = started_at + policy.deadline_seconds
    last_code = None
    attempts = 0

    while True:
        # Deadline серии: новая попытка не начинается после исчерпания.
        # Первая попытка всегда выполняется (серия только началась).
        if attempts > 0 and clock.monotonic() >= deadline_at:
            raise StorageIOError(
                "CreateFileW retry deadline expired "
                f"({policy.deadline_seconds}s; elapsed="
                f"{clock.monotonic() - started_at:.3f}s) before attempt "
                f"{attempts + 1}; attempts_made={attempts}; "
                f"last win32_code={last_code}; path={path!r}",
                api_name="CreateFileW",
                win32_code=last_code,
                target=path,
                step="create_file_retry_deadline",
                attempts=attempts,
            )

        attempts += 1
        try:
            return api.create_file_w(
                path,
                desired_access=_NORMATIVE_DESIRED_ACCESS,
                share_mode=_NORMATIVE_SHARE_MODE,
                creation_disposition=_NORMATIVE_DISPOSITION,
                flags_and_attributes=_NORMATIVE_FLAGS,
            )
        except WindowsApiError as exc:
            last_code = exc.win32_code
            classification = classify_create_failure(last_code)

            if classification == _CLS_WRITE_ONCE:
                # Постоянный write-once отказ (в т.ч. проигранная гонка
                # создателей). НИКОГДА не повторяется (§3.4).
                raise WriteOnceViolationError(
                    "write-once violation: target name already exists "
                    f"(CreateFileW CREATE_NEW, ERROR_FILE_EXISTS): "
                    f"{path!r}",
                    win32_code=last_code,
                    target=path,
                ) from exc

            if classification == _CLS_PERMANENT:
                # Постоянный IO-отказ. НИКОГДА не повторяется (§3.4).
                raise StorageIOError(
                    "CreateFileW failed with permanent error "
                    f"(win32_code={last_code}): {path!r}",
                    api_name="CreateFileW",
                    win32_code=last_code,
                    target=path,
                    step="create_file",
                    attempts=attempts,
                ) from exc

            # Транзиентный код: ограниченный ретрай по серии §3.4.
            # Безусловный предел попыток: исчерпание → StorageIOError.
            if attempts >= policy.max_attempts:
                raise StorageIOError(
                    "CreateFileW retry series exhausted after "
                    f"{attempts} attempts (last win32_code={last_code}): "
                    f"{path!r}",
                    api_name="CreateFileW",
                    win32_code=last_code,
                    target=path,
                    step="create_file_retry_exhausted",
                    attempts=attempts,
                ) from exc

            # Backoff-константы: 50 ms после 1-й попытки, 200 ms после 2-й.
            clock.sleep(policy.backoff_seconds[attempts - 1])
