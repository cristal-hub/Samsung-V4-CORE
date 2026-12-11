# verification/h7_6_r3/conftest.py
# SAMSUNG V4 CORE — H7.6 — R3 — ТЕСТОВЫЙ HARNESS
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# РОЛЬ ЭТОГО ФАЙЛА (ТЗ R3 §10):
#   * детерминированный bootstrap sys.path (прецедент conftest R2);
#   * регистрация маркеров h7_6_r3 и windows_integration;
#   * ПЕРЕИСПОЛЬЗОВАНИЕ fault-injection seam R2 без дублирования:
#     FakeWindowsApi загружается из файла verification/h7_6_r2/
#     conftest.py (единый источник, нулевой дрейф) через importlib
#     по явному пути — независимо от import-mode pytest;
#   * изоляция временных директорий (исправление
#     H76-TEST-HARNESS-CORRECTION-01): рабочая каталог-точка каждого
#     теста переносится в его tmp_path (monkeypatch.chdir). Стратегия
#     корня хранилища — платформенно-зависимая и ЕДИНАЯ для R3/R4/R5:
#     POSIX: строка "C:\\<name>-<n>" — Windows-стиль ИМЯ (на POSIX
#       '\' — обычный символ имени), разрешается ОТНОСИТЕЛЬНО
#       рабочего каталога (tmp_path теста): все физические записи
#       остаются внутри изолированного каталога теста; модель
#       Windows-стиль путей через FakeWindowsApi сохранена без
#       изменений;
#     Windows: строка "<tmp_path>\\<name>-<n>" — настоящий АБСОЛЮТНЫЙ
#       путь с явным диском и явным корнем, физически расположенный
#       ВНУТРИ tmp_path данного теста (tmp_path pytest уникален для
#       каждого теста и каждого запуска): никаких записей в общие
#       каталоги корня диска (C:\storage-*), все операции
#       FakeWindowsApi обращаются к файлам внутри выделенной области,
#       повторный запуск не наследует артефакты прежних прогонов;
#       лексический контракт StorageRoot (явный диск, явный корень,
#       volume_root = диск пути) сохранён без изменений. Если tmp_path
#       на Windows находится НЕ на диске C:, конфигурация явно
#       несовместима — fail-closed диагностика H76_TMP_VOLUME_NOT_C
#       (см. storage_scope / _require_windows_tmp_on_c_drive);
#   * никакой случайности; системное время не используется тестами
#     напрямую (метка паспорта берётся из документа).
#
# ГРАНИЦА ПРОВЕРКИ (ТЗ R3 §10): подмена WinAPI допустима для
# fault-injection; тесты с маркером windows_integration исполняются
# на реальном Windows API и НЕ считаются пройденными на других
# хостах (SKIP с явной причиной REAL_WINDOWS_ONLY).

import importlib.util
import os
import sys

import pytest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_VERIFICATION_DIR = os.path.dirname(_THIS_DIR)
_REPO_ROOT = os.path.dirname(_VERIFICATION_DIR)

if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

# --- fail-closed: наличие production-пакетов -------------------------------
if not os.path.isfile(os.path.join(_REPO_ROOT, "durable_persistence",
                                   "platform",
                                   "durable_write_once.py")):
    raise pytest.UsageError(
        "H7_6_R3: не найден production-пакет durable_persistence/"
        "platform/durable_write_once.py — поставка R2 неполна")
if not os.path.isfile(os.path.join(
        _REPO_ROOT, "durable_persistence", "storage", "initialize.py")):
    raise pytest.UsageError(
        "H7_6_R3: не найден production-модуль durable_persistence/"
        "storage/initialize.py — поставка R3 неполна")
_H2_VALIDATORS = os.path.join(
    _REPO_ROOT, "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED", "validators")
if not os.path.isfile(os.path.join(_H2_VALIDATORS, "canonical.py")):
    raise pytest.UsageError(
        "H7_6_R3: не найден нормативный слой H2 validators/canonical.py "
        "— репозиторий неполон")

# --- переиспользование seam R2 (тот же файл-источник, без копии) -----------
_R2_CONFTEST_PATH = os.path.join(_VERIFICATION_DIR, "h7_6_r2",
                                 "conftest.py")
_spec = importlib.util.spec_from_file_location(
    "h7_6_r2_conftest_for_r3", _R2_CONFTEST_PATH)
_r2_conftest = importlib.util.module_from_spec(_spec)
sys.modules["h7_6_r2_conftest_for_r3"] = _r2_conftest
_spec.loader.exec_module(_r2_conftest)

FakeWindowsApi = _r2_conftest.FakeWindowsApi


# --- единая стратегия изоляции корней хранилища (R3/R4/R5) -------------------
# (исправление H76-TEST-HARNESS-CORRECTION-01; только stdlib, детерминированно)

_WINDOWS_DRIVE_C = "C:"


def _require_windows_tmp_on_c_drive(base_dir):
    """Fail-closed диагностика конфигурации (только Windows).

    Тесты R3 хард-утверждают лексический контракт StorageRoot
    (volume_root == "C:\\" для корней storage_scope), а физическая
    изоляция достигается размещением корня внутри tmp_path. Если
    tmp_path находится на другом диске, оба требования одновременно
    невыполнимы; молча менять контракт или писать вне изолированной
    области запрещено — конфигурация фиксируется явным отказом с
    точным remediation.
    """
    drive = os.path.splitdrive(str(base_dir))[0]
    if drive.upper() != _WINDOWS_DRIVE_C:
        pytest.fail(
            "H76_TMP_VOLUME_NOT_C: временный каталог pytest находится "
            f"на томе {drive!r}, а не на 'C:'. Наборы R3/R4/R5 "
            "проверяют лексический контракт StorageRoot "
            "(volume_root == 'C:\\\\') и обязаны оставаться в "
            "физически изолированной области tmp_path; молча менять "
            "контракт или записывать вне изоляции запрещено. "
            "Запустите pytest с --basetemp на диске C: (например, "
            "--basetemp=C:\\h76-tmp) либо задайте TMPDIR на диске C:.",
            pytrace=False,
        )


def _isolated_storage_root(base_dir, name, index):
    """Корень хранилища для одного теста (единая стратегия R3/R4/R5).

    Windows: абсолютный путь с явным диском и явным корнем внутри
    физически изолированного tmp_path теста (никаких общих каталогов
    в корне диска; tmp_path уникален для каждого теста и запуска).
    POSIX: Windows-стиль имя "C:\\<name>-<n>", разрешаемое
    относительно рабочего каталога теста (tmp_path); fault-injection
    seam R2 не изменяется.
    """
    if os.name == "nt":
        return os.path.join(str(base_dir), f"{name}-{index}")
    return f"C:\\{name}-{index}"


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "h7_6_r3: тесты этапа R3 (Storage Initialization & Discovery)")
    config.addinivalue_line(
        "markers",
        "windows_integration: РЕАЛЬНЫЙ Windows API (kernel32); "
        "исполняется только на Windows (os.name == 'nt')",
    )


@pytest.fixture()
def fake_api():
    """Экземпляр seam R2 (тот же класс, что и в наборе R2)."""
    return FakeWindowsApi()


@pytest.fixture()
def storage_scope(tmp_path, monkeypatch):
    """Изолированная область хранилища для одного теста.

    Рабочая каталог-точка переносится в tmp_path теста; фабрика
    выдаёт корни по ЕДИНОЙ платформенно-зависимой стратегии
    (_isolated_storage_root):
      * Windows — абсолютный путь "<tmp_path>\\<name>-<n>" с явным
        диском и явным корнем: физически изолированная область
        конкретного теста, никакого переиспользования между тестами
        и запусками (tmp_path pytest уникален для каждого теста и
        каждого запуска), контракт StorageRoot сохранён;
      * POSIX — Windows-стиль имя "C:\\<name>-<n>", разрешаемое
        относительно рабочего каталога (tmp_path) и не покидающее
        изолированный каталог теста.

    На Windows при tmp_path вне диска C: — fail-closed диагностика
    H76_TMP_VOLUME_NOT_C (_require_windows_tmp_on_c_drive).
    """
    monkeypatch.chdir(tmp_path)
    if os.name == "nt":
        _require_windows_tmp_on_c_drive(tmp_path)
    counter = {"next": 0}

    def _make_root(name="storage"):
        counter["next"] += 1
        return _isolated_storage_root(tmp_path, name, counter["next"])

    return _make_root
