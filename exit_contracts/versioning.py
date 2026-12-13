# exit_contracts/versioning.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE B.
# Поддерживаемые версии контрактов (ATD-8 HE-P15) и единый version gate.
#
# ПРАВИЛА (спецификация HE-P16 §6.5/§15.2; ТЗ Stage B §9):
#   * версии — явные строковые константы в каждом конверте;
#   * материальные изменения = НОВАЯ версия; in-place правки запрещены;
#   * неизвестная версия (старая И новая) НЕ принимается — типизированный
#     отказ UnsupportedVersionError (строгая политика; для state-документов
#     это ратифицированный OD-10, для конвертов — ATD-8);
#   * никаких значений по умолчанию и подстановок при несовпадении версии.
#
# ГРАНИЦЫ ИМПОРТА: собственные подмодули пакета + stdlib (спецификация
# §15.2: внешний репозиторий запрещён целиком).

from __future__ import annotations

from typing import FrozenSet

from .errors import ExitContractError

# --- версионные константы конвертов (литералы — PROPOSAL спецификации) -----

POSITION_CONTEXT_V1 = "position_context_v1"          # TC-1 (§6.1.1)
HISTORICAL_CONTEXT_V1 = "historical_context_v1"      # TC-2 (§6.2.1)
EXIT_RESULT_V1 = "exit_result_v1"                    # TC-4 (§6.4.1)

# Версия таблицы преобразования ExitResult -> bool. В Stage B таблица
# ПУСТАЯ и НЕРАТИФИЦИРОВАННАЯ (ратификация OD-2 §2.2: финальное
# торговое отображение — отдельное owner decision). Константа закреплена
# здесь как единственный поддерживаемый вариант таблицы; адаптер
# переэкспортирует её в своём публичном API (§7.2).
MAPPING_TABLE_VERSION_UNRATIFIED = "exit_bool_mapping_v0_empty"

# --- поддерживаемые множества версий (закрытые; расширение — новая
#     версия контракта с обоснованием, никогда in-place) --------------------

SUPPORTED_POSITION_CONTEXT_VERSIONS: FrozenSet[str] = frozenset(
    {POSITION_CONTEXT_V1})
SUPPORTED_HISTORICAL_CONTEXT_VERSIONS: FrozenSet[str] = frozenset(
    {HISTORICAL_CONTEXT_V1})
SUPPORTED_EXIT_RESULT_VERSIONS: FrozenSet[str] = frozenset({EXIT_RESULT_V1})
SUPPORTED_MAPPING_TABLE_VERSIONS: FrozenSet[str] = frozenset(
    {MAPPING_TABLE_VERSION_UNRATIFIED})


class UnsupportedVersionError(ExitContractError):
    """Версия документа/конверта не входит в поддерживаемое множество.

    Отказ типизированный, с указанием контракта, полученной и
    поддерживаемых версий. Никакой миграции/repair/reset не выполняется.
    """


def require_supported_version(version: object,
                              supported: FrozenSet[str], *,
                              contract: str,
                              field: str = "version",
                              block_instance_id: str | None = None) -> str:
    """Единый version gate (ATD-8): точное вхождение в закрытое множество.

    Возвращает подтверждённую версию либо поднимает
    UnsupportedVersionError. bool и не-str значения отклоняются
    (типовая неоднозначность bool/int запрещена ТЗ Stage B §10).
    """
    if isinstance(version, bool) or not isinstance(version, str):
        raise UnsupportedVersionError(
            f"{contract}: поле {field!r}: ожидается строковая версия из "
            f"поддерживаемого множества {sorted(supported)!r}; получено "
            f"{version!r} (тип {type(version).__name__})"
            + _id_suffix(block_instance_id))
    if version not in supported:
        raise UnsupportedVersionError(
            f"{contract}: неподдерживаемая версия {version!r} в поле "
            f"{field!r}; поддерживается {sorted(supported)!r} — никаких "
            f"миграций/подстановок, отказ fail-closed"
            + _id_suffix(block_instance_id))
    return version


def _id_suffix(block_instance_id: str | None) -> str:
    """Единый суффикс сообщения: block_instance_id, если известен."""
    if block_instance_id is None:
        return ""
    return f" (block_instance_id={block_instance_id!r})"
