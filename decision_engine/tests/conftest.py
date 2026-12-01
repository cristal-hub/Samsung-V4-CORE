# decision_engine/tests/conftest.py
# SAMSUNG V4 — STAGE H.6.1. Конфигурация тестовой среды Decision Engine.
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.
#
# Bootstrap (прецедент conftest H.3/H.5): поиск корней принятых пакетов
# среди предков и sys.path.insert. SHA-гейт: стратегия definitions
# model.py обязана быть принятым якорем H.2.1.1
# (41da2575…0871090), validators/immutability.py присутствует —
# тесты запрещено запускать на изменённой базе.
#
# Маркер infrastructure регистрируется как в H.5 (NOT_A_PROFITABLE_STRATEGY).

from __future__ import annotations

import hashlib
import importlib.util
import os
import sys

import pytest

_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
_H6_ROOT = os.path.dirname(_TESTS_DIR)
_REPO_ROOT = os.path.dirname(_H6_ROOT)

_H2_ROOT = os.path.join(_REPO_ROOT, "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED")
_H3_ROOT = os.path.join(_REPO_ROOT, "Samsung_V4_STAGE_H3",
                        "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME")

for _path in (_REPO_ROOT, _H2_ROOT, _H3_ROOT, _TESTS_DIR):
    if os.path.isdir(_path) and _path not in sys.path:
        sys.path.insert(0, _path)

# Принятый якорь strategy_definitions/model.py (гейт H.2.1.1, прецедент
# conftest H.3/H.5)
ACCEPTED_DEFINITIONS_MODEL_SHA256 = (
    "41da257508c9867862f36947e54f93f9d095202a768cd3250cb3222020871090")


def _module_path(name: str):
    spec = importlib.util.find_spec(name)
    return spec.origin if spec is not None else None


def _sha256_of_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _check_accepted_baseline() -> None:
    """SHA-гейт принятой базы: тесты H.6 запрещено запускать на
    изменённом H.2 (прецедент H.3/H.5 conftest)."""
    immutability_path = os.path.join(_H2_ROOT, "validators",
                                     "immutability.py")
    if not os.path.isfile(immutability_path):
        raise RuntimeError(
            "SHA-гейт: validators/immutability.py не найден в "
            f"{_H2_ROOT}")
    model_path = _module_path("strategy_definitions.model")
    if model_path is None:
        raise RuntimeError("SHA-гейт: strategy_definitions.model не "
                           "импортируется")
    real = os.path.realpath(model_path)
    if not real.startswith(os.path.realpath(_H2_ROOT) + os.sep):
        raise RuntimeError(
            f"SHA-гейт: импортированный strategy_definitions.model "
            f"вне корня H.2: {real}")
    actual = _sha256_of_file(real)
    if actual != ACCEPTED_DEFINITIONS_MODEL_SHA256:
        raise RuntimeError(
            "SHA-гейт: strategy_definitions/model.py изменён "
            f"({actual[:12]}… вместо {ACCEPTED_DEFINITIONS_MODEL_SHA256[:12]}"
            "…); запуск тестов H.6 на изменённой базе запрещён")


_check_accepted_baseline()


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "infrastructure: только инфраструктурные проверки "
        "(NOT_A_PROFITABLE_STRATEGY)")


# --- общие фикстуры -----------------------------------------------------------


@pytest.fixture()
def specification_registry():
    from h6_test_fixtures import build_specification_registry
    return build_specification_registry()


@pytest.fixture()
def executive_registry(specification_registry):
    from h6_test_fixtures import build_executive_registry
    return build_executive_registry(specification_registry)


@pytest.fixture()
def demo_definition_mapping():
    from h6_test_fixtures import make_definition_mapping
    return make_definition_mapping()


@pytest.fixture()
def demo_profile_params():
    from h6_test_fixtures import DEMO_PARAMS
    return dict(DEMO_PARAMS)
