# virtual_execution/tests/conftest.py
# SAMSUNG V4 — STAGE H.7.5 IMPLEMENTATION V1 — тестовый bootstrap.
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# РОЛЬ: детерминированный bootstrap sys.path (прецедент conftest
# GATE-2 PRE harness):
#   - корень репозитория       -> decision_engine, decision_stream,
#                                 signal_interpretation, risk_gate,
#                                 virtual_position, virtual_execution;
#   - интегрированная база H.2 -> validators, block_registry, ...;
#   - поставка H.3             -> strategy_runtime, runtime_test_blocks;
#   - каталог тестов           -> пакет stack (test-хелперы).
#
# Изоляция: маркер h75_impl (независимость от исторических stage suites;
# никаких конфликтов pytest-модулей — собственные имена test_*.py).
#
# Только stdlib; никаких сетевых/файловых операций вне репозитория;
# окружение не читается; никакой случайности и системного времени.

import os
import sys

import pytest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_PACKAGE_ROOT = os.path.dirname(_THIS_DIR)          # virtual_execution/
_REPO_ROOT = os.path.dirname(_PACKAGE_ROOT)          # корень репозитория

_H2_ROOT = os.path.join(_REPO_ROOT,
                        "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED")
_H3_ROOT = os.path.join(_REPO_ROOT, "Samsung_V4_STAGE_H3",
                        "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME")

# --- fail-closed: наличие принятых поставок --------------------------------
if not os.path.isfile(os.path.join(_H2_ROOT, "strategy_definitions",
                                   "model.py")):
    raise pytest.UsageError(
        "H7.5 IMPL TESTS: не найдена интегрированная база H.2 "
        f"({_H2_ROOT}) — тесты запускаются ТОЛЬКО из корня репозитория "
        "Samsung-V4-CORE (см. IMPLEMENTATION_REPORT.md).")

if not os.path.isfile(os.path.join(_H3_ROOT, "strategy_runtime",
                                   "__init__.py")) or not os.path.isfile(
        os.path.join(_H3_ROOT, "runtime_test_blocks", "__init__.py")):
    raise pytest.UsageError(
        "H7.5 IMPL TESTS: не найдена поставка H.3 "
        f"({_H3_ROOT}) — тесты запускаются ТОЛЬКО из корня репозитория "
        "Samsung-V4-CORE (см. IMPLEMENTATION_REPORT.md).")

for _path in (_REPO_ROOT, _H2_ROOT, _H3_ROOT, _THIS_DIR):
    if _path not in sys.path:
        sys.path.insert(0, _path)


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "h75_impl: H7.5 Implementation V1 tests (Virtual Execution "
        "Engine; реальные публичные API upstream)")
