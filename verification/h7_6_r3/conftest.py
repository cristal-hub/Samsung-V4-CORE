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
#   * изоляция временных директорий: рабочая каталог-точка каждого
#     теста переносится в его tmp_path (monkeypatch.chdir), поэтому
#     Windows-стиль путей ("C:\\<name>") не зависит от окружения и не
#     покидает изолированный каталог теста; на реальном Windows те же
#     пути обрабатываются как настоящие абсолютные пути (только
#     тесты windows_integration);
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
    выдаёт детерминированные Windows-стиль имена корней с явным
    диском и явным корнем (контракт модели StorageRoot). На Linux
    такие имена — обычные записи внутри изолированного каталога;
    на Windows — реальные абсолютные пути.
    """
    monkeypatch.chdir(tmp_path)
    counter = {"next": 0}

    def _make_root(name="storage"):
        counter["next"] += 1
        return f"C:\\{name}-{counter['next']}"

    return _make_root
