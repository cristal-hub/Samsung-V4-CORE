# verification/h7_6_r8/conftest.py
# SAMSUNG V4 CORE — H7.6 — R8-A — ТЕСТОВЫЙ HARNESS НАБОРА (прецедент
# R2–R7; ТЗ R8-A §5/§11)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# РОЛЬ ЭТОГО ФАЙЛА:
#   * детерминированный bootstrap sys.path (прецедент conftest R2–R7);
#   * fail-closed: наличие production-пакетов R2–R7;
#   * регистрация маркеров h7_6_r8 / windows_integration;
#   * переиспользование harness R6 ЕДИНЫМ источником (importlib,
#     нулевой дрейф — прецедент conftest R7): ратифицированный
#     fault-injection seam R2 (FakeWindowsApi), РЕАЛЬНЫЕ корпуса H7.5,
#     run_r5/run_r6-обёртки;
#   * физическая изоляция tmp_path по принятому шаблону
#     H76-TEST-HARNESS-CORRECTION-01 (Windows: абсолютный путь внутри
#     tmp_path на диске C: с fail-closed H76_TMP_VOLUME_NOT_C; POSIX:
#     Windows-стиль логическое имя внутри tmp_path);
#   * сессионный корпус R6 main (НЕИЗМЕНЯЕМЫЙ вход recovery: записи
#     deep-frozen, композиции recovery строятся свежими на каждый
#     вызов build_composition; никаких мутаций корпуса).
#
# Платформенная честность (ТЗ R8-A §11): весь набор исполняем на любой
# платформе; на POSIX kill-механизм — SIGKILL, а WinAPI-порт —
# ратифицированный seam FakeWindowsApi; POSIX-результаты НЕ являются
# Windows-валидацией; Windows-приёмка (реальный kernel32 +
# TerminateProcess) — отдельный шаг владельца.

import os
import sys

import pytest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_VERIFICATION_DIR = os.path.dirname(_THIS_DIR)
_REPO_ROOT = os.path.dirname(_VERIFICATION_DIR)

if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

# --- fail-closed: наличие production-пакетов (прецедент conftest R5) -----
if not os.path.isfile(os.path.join(_REPO_ROOT, "durable_persistence",
                                   "recovery", "crosslayer.py")):
    raise pytest.UsageError(
        "H7_6_R8: не найден production-модуль "
        "durable_persistence/recovery/crosslayer.py — поставка R7 "
        "неполна")
if not os.path.isfile(os.path.join(_REPO_ROOT, "durable_persistence",
                                   "flush", "coordinator.py")):
    raise pytest.UsageError(
        "H7_6_R8: не найден production-модуль "
        "durable_persistence/flush/coordinator.py — поставка R4 неполна")
if not os.path.isfile(os.path.join(_REPO_ROOT, "durable_persistence",
                                   "platform", "durable_write_once.py")):
    raise pytest.UsageError(
        "H7_6_R8: не найден production-модуль "
        "durable_persistence/platform/durable_write_once.py — поставка "
        "R2 неполна")

# --- harness R8 (той же директории; pytest добавляет её в sys.path) ------
import crash_harness  # noqa: E402
import crash_matrix  # noqa: E402

# Единый источник harness R6 (загрузка кэшируется в crash_harness).
r6 = crash_harness.load_r6_conftest()


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "h7_6_r8: тесты этапа R8-A (process-kill crash validation "
        "matrix)")
    config.addinivalue_line(
        "markers",
        "windows_integration: РЕАЛЬНЫЙ Windows API (kernel32) + "
        "TerminateProcess; исполняется только на Windows "
        "(os.name == 'nt')",
    )


# --- изоляция (принятый шаблон R3/R4/R5/R7) -------------------------------

@pytest.fixture()
def r8a_scope(tmp_path, monkeypatch):
    """Изолированная область одного kill-сценария: физический временный
    каталог теста (cwd повтора и основа имён хранилищ). Windows:
    обязательная проверка H76_TMP_VOLUME_NOT_C (fail-closed; никакой
    подмены физической файловой системы)."""
    monkeypatch.chdir(tmp_path)
    if os.name == "nt":
        r6._r5_conftest._require_windows_tmp_on_c_drive(tmp_path)
    return crash_harness.R8aScope(base_dir=str(tmp_path), cwd=str(tmp_path))


@pytest.fixture(scope="session")
def r8a_corpus():
    """НЕИЗМЕНЯЕМЫЙ корпус R6 main (РЕАЛЬНЫЕ записи прогона H7.5 через
    публичные API; дельта фазы B непуста для всех трёх журналов —
    сегменты PJ/EJ/AJ, metadata и ACK цикла G создаются реально).
    Вход recovery; мутации исключены по построению (deep-frozen)."""
    return r6.build_main_corpus()
