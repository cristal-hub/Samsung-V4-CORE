# conftest.py for verification/he_p16_stage_f3 (SF-2 / F3-A).
#
# Bootstrap mirrors the accepted precedent
# historical_engine/tests/conftest.py (sys.path: repo root + H2/H3
# stage roots + historical_engine/tests for fixture reuse; fail-closed
# checks that imported bases are the physical accepted copies).
# Suite isolation marker: he_p16_stage_f3.

from __future__ import annotations

import os
import sys

import pytest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_STAGE_DIR = _THIS_DIR                                   # .../he_p16_stage_f3
_VERIFICATION_DIR = os.path.dirname(_STAGE_DIR)          # verification/
_REPO_ROOT = os.path.dirname(_VERIFICATION_DIR)          # repo root
_HE_TESTS_DIR = os.path.join(_REPO_ROOT, "historical_engine", "tests")


def _find_stage_roots():
    h2_root = None
    h3_root = None
    current = _REPO_ROOT
    for _ in range(8):
        if h2_root is None and os.path.isfile(os.path.join(
                current, "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED",
                "validators", "canonical.py")):
            h2_root = os.path.join(
                current, "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED")
        if h3_root is None and os.path.isfile(os.path.join(
                current, "Samsung_V4_STAGE_H3",
                "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME",
                "strategy_runtime", "events.py")):
            h3_root = os.path.join(
                current, "Samsung_V4_STAGE_H3",
                "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME")
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent
    return h2_root, h3_root


H2_ROOT, H3_ROOT = _find_stage_roots()

if H2_ROOT is None:
    raise pytest.UsageError(
        "F3-A: интегрированная база H.2 не найдена "
        "(Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/validators/canonical.py)")
if H3_ROOT is None:
    raise pytest.UsageError(
        "F3-A: поставка H.3 не найдена "
        "(Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME)")

for _path in (_REPO_ROOT, H2_ROOT, H3_ROOT, _HE_TESTS_DIR, _STAGE_DIR):
    if os.path.isdir(_path) and _path not in sys.path:
        sys.path.insert(0, _path)

import strategy_runtime  # noqa: E402
import validators  # noqa: E402

if os.path.realpath(os.path.dirname(
        os.path.dirname(strategy_runtime.__file__))) != \
        os.path.realpath(H3_ROOT):
    raise pytest.UsageError(
        "F3-A: импортированный strategy_runtime вне принятой H.3 "
        f"поставки ({strategy_runtime.__file__} не в {H3_ROOT})")
if os.path.realpath(os.path.dirname(os.path.dirname(
        validators.__file__))) != os.path.realpath(H2_ROOT):
    raise pytest.UsageError(
        "F3-A: импортированный validators вне принятой H.2 базы "
        f"({validators.__file__} не в {H2_ROOT})")


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "he_p16_stage_f3: SF-2 F3-A read-only parity harness suite")


def pytest_collection_modifyitems(config, items):
    for item in items:
        if _THIS_DIR in str(item.fspath):
            item.add_marker(pytest.mark.he_p16_stage_f3)
