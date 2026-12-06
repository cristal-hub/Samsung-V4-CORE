# verification/h7_5_gate2_pre/conftest.py
# SAMSUNG V4 — STAGE H7.5. GATE-2 PRE (TOBL-H5-1…9) — независимый
# доказательный тестовый harness (Pre-implementation proof;
# EVENT_ORDERING_AND_VPM_INTEGRATION.md §5.7.1; IMPLEMENTATION_ROADMAP
# GATE-2 PRE).
#
# ONLY_FOR_PRE_IMPLEMENTATION_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY / ARCHITECTURE_ONLY / NO_PRODUCTION_CHANGES.
#
# РОЛЬ ЭТОГО ФАЙЛА:
#   * детерминированный bootstrap sys.path (прецедент conftest H.5/H.6):
#       - корень репозитория       -> decision_engine, decision_stream,
#                                     signal_interpretation, risk_gate,
#                                     virtual_position, audit_ledger,
#                                     runtime_orchestration;
#       - интегрированная база H.2 -> validators, block_registry,
#                                     strategy_definitions,
#                                     parameter_profiles,
#                                     active_selection,
#                                     strategy_passports;
#       - поставка H.3             -> strategy_runtime,
#                                     runtime_test_blocks;
#       - каталог harness          -> пакет gate2_harness;
#   * fail-closed гейт: стратегия/блоки fixture-каталога H.3
#     (runtime_test_fixture_catalog_v1.json, allow_fixtures=True);
#     рабочий каталог 31 блока НЕ загружается (прецедент CORRECTION C-4);
#   * регистрация маркера gate2_pre (изоляция от исторических stage
#     suites; независимая команда запуска — README.md §Команда запуска).
#
# ЗАПРЕТЫ harness (ТЗ GATE-2 PRE §3): ни один принятый production-файл
# не изменяется и не заменяется; никакой H7.5-движок/ExecutionJournal;
# никакие приватные атрибуты принятых компонентов, кроме
# задокументированного исключения VPM slot-registration
# (`_register_slot_identity` — прецедент принятых тест-фабрик
# virtual_position/tests/vpm_test_helpers.py:193-204; публичного
# канала регистрации slot-identity в H7.3.1 не существует).
#
# Только stdlib; никаких сетевых/файловых операций вне репозитория;
# окружение не читается; никакой случайности и системного времени.

import os
import sys

import pytest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_HARNESS_ROOT = _THIS_DIR                       # verification/h7_5_gate2_pre
_VERIFICATION_DIR = os.path.dirname(_HARNESS_ROOT)
_REPO_ROOT = os.path.dirname(_VERIFICATION_DIR)

_H2_ROOT = os.path.join(_REPO_ROOT,
                        "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED")
_H3_ROOT = os.path.join(_REPO_ROOT, "Samsung_V4_STAGE_H3",
                        "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME")

# --- fail-closed: наличие принятых поставок --------------------------------
if not os.path.isfile(os.path.join(_H2_ROOT, "strategy_definitions",
                                   "model.py")):
    raise pytest.UsageError(
        "GATE-2 PRE: не найдена интегрированная база H.2 "
        f"({_H2_ROOT}) — harness запускается ТОЛЬКО из корня "
        "репозитория Samsung-V4-CORE (см. README.md).")

if not os.path.isfile(os.path.join(_H3_ROOT, "strategy_runtime",
                                   "__init__.py")) or not os.path.isfile(
        os.path.join(_H3_ROOT, "runtime_test_blocks", "__init__.py")):
    raise pytest.UsageError(
        "GATE-2 PRE: не найдена поставка H.3 "
        f"({_H3_ROOT}) — harness запускается ТОЛЬКО из корня "
        "репозитория Samsung-V4-CORE (см. README.md).")

for _path in (_REPO_ROOT, _H2_ROOT, _H3_ROOT, _HARNESS_ROOT):
    if _path not in sys.path:
        sys.path.insert(0, _path)


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "gate2_pre: Pre-implementation proof GATE-2 (TOBL-H5-1…9; "
        "EVENT_ORDERING §5.7.1; независимый harness на публичных API)")
