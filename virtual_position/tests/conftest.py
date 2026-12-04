# virtual_position/tests/conftest.py
# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION. Конфигурация тестовой среды
# VPM (прецедент conftest H.3/H.5/H.6/H.7.0/H.7.1/H.7.2.5).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.
#
# Bootstrap (прецедент risk_gate/tests/conftest.py): поиск корней
# принятых пакетов и sys.path.insert. SHA-гейт:
# strategy_definitions/model.py обязан быть принятым якорем H.2.1.1 —
# тесты запрещено запускать на изменённой базе. Тесты H.7.3 потребляют
# ТОЛЬКО публичные API decision_engine/fixtures (h6_test_fixtures —
# принятая тестовая фабрика H.6), decision_stream (H.7.0 — DC-1/DC-2),
# signal_interpretation (H.7.1 — DC-5) и risk_gate (H.7.2 — DC-6);
# virtual_position и его зависимости не изменяются; DC-5 SignalRecord
# поступает ТОЛЬКО от Signal Interpreter; DC-6 RiskVerdict —
# самоверифицируемый публичный объект Risk Gate.

from __future__ import annotations

import hashlib
import importlib.util
import os
import sys

import pytest

_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
_VP_ROOT = os.path.dirname(_TESTS_DIR)
_REPO_ROOT = os.path.dirname(_VP_ROOT)
_H6_ROOT = os.path.join(_REPO_ROOT, "decision_engine")
_H6_TESTS_DIR = os.path.join(_H6_ROOT, "tests")
_H70_ROOT = os.path.join(_REPO_ROOT, "decision_stream")
_H70_TESTS_DIR = os.path.join(_H70_ROOT, "tests")
_H71_ROOT = os.path.join(_REPO_ROOT, "signal_interpretation")
_H71_TESTS_DIR = os.path.join(_H71_ROOT, "tests")
_H72_ROOT = os.path.join(_REPO_ROOT, "risk_gate")
_H72_TESTS_DIR = os.path.join(_H72_ROOT, "tests")
_H2_ROOT = os.path.join(_REPO_ROOT, "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED")
_H3_ROOT = os.path.join(_REPO_ROOT, "Samsung_V4_STAGE_H3",
                        "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME")

for _path in (_REPO_ROOT, _H2_ROOT, _H3_ROOT, _H6_TESTS_DIR, _H70_TESTS_DIR,
              _H71_TESTS_DIR, _H72_TESTS_DIR, _TESTS_DIR):
    if os.path.isdir(_path) and _path not in sys.path:
        sys.path.insert(0, _path)

# Принятый якорь strategy_definitions/model.py (гейт H.2.1.1,
# прецедент conftest H.3/H.5/H.6/H.7.0/H.7.1/H.7.2.5)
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
    """SHA-гейт принятой базы: тесты H.7.3 запрещено запускать на
    изменённом H.2 (прецедент conftest H.3/H.5/H.6/H.7.0/H.7.1/H.7.2.5)."""
    immutability_path = os.path.join(_H2_ROOT, "validators",
                                     "immutability.py")
    if not os.path.isfile(immutability_path):
        raise RuntimeError(
            "SHA-гейт: validators/immutability.py не найден в "
            f"{_H2_ROOT}")
    model_path = _module_path("strategy_definitions.model")
    if model_path is None:
        raise RuntimeError(
            "SHA-гейт: strategy_definitions.model не импортируется")
    real = os.path.realpath(model_path)
    if not real.startswith(os.path.realpath(_H2_ROOT) + os.sep):
        raise RuntimeError(
            f"SHA-гейт: импортированный strategy_definitions.model "
            f"вне корня H.2: {real}")
    actual = _sha256_of_file(real)
    if actual != ACCEPTED_DEFINITIONS_MODEL_SHA256:
        raise RuntimeError(
            "SHA-гейт: strategy_definitions/model.py изменён "
            f"({actual[:12]}… вместо "
            f"{ACCEPTED_DEFINITIONS_MODEL_SHA256[:12]}…); запуск тестов "
            "H.7.3 на изменённой базе запрещён")


_check_accepted_baseline()


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "infrastructure: только инфраструктурные проверки "
        "(NOT_A_PROFITABLE_STRATEGY)")


# --- общие фикстуры -----------------------------------------------------------

import h6_test_fixtures as _h6f

RIDI = "rti_vpm_unit_a"
RID_B = "rti_vpm_unit_b"
INSTRUMENT = _h6f.INSTRUMENT_ID_A
RUN = _h6f.EXECUTION_RUN_A


@pytest.fixture()
def demo_definition_mapping():
    from h6_test_fixtures import make_definition_mapping
    return make_definition_mapping()


@pytest.fixture()
def entry_env(demo_definition_mapping):
    """Среда H.6 (fixture-фабрика H.6) + Reader H.7.0 + Interpreter
    H.7.1 — источник DC-5 ENTRY_SIGNAL (только принятые фабрики)."""
    import h7_test_fixtures as h7f
    import h71_test_fixtures as h71f
    env = h7f.make_env(runtime_instance_id=RIDI,
                       definition_mapping=demo_definition_mapping)
    return h71f.attach_interpreter(env)


@pytest.fixture()
def exit_env():
    """Exit-среда H.6 на принятых exit-блоках каталога + Reader +
    Interpreter — источник DC-5 EXIT_SIGNAL (прецедент группы F H.6)."""
    import h71_test_fixtures as h71f
    return h71f.make_exit_env(runtime_instance_id=RIDI)


@pytest.fixture()
def slot_identity():
    import hashlib
    import virtual_position as vp
    return vp.SlotIdentity(
        definition_sha256=hashlib.sha256(
            b"vpm-implementation-definition").hexdigest(),
        profile_hash=hashlib.sha256(
            b"vpm-implementation-profile").hexdigest())


@pytest.fixture()
def policy(slot_identity):
    import virtual_position as vp
    from vpm_test_helpers import make_policy
    return make_policy(direction_map={INSTRUMENT: "LONG"})


@pytest.fixture()
def journal():
    import virtual_position as vp
    return vp.PositionJournal()


@pytest.fixture()
def manager(policy, journal, slot_identity):
    """H7.3.1: публичная сигнатура конструктора РОВНО по PUBLIC_API §3
    (без параметра slots); slot-identity — ВНУТРЕННИЙ механизм
    manager._register_slot_identity (внутренняя деталь реализации)."""
    import virtual_position as vp
    manager = vp.VirtualPositionManager(policy=policy, journal=journal)
    manager._register_slot_identity(RIDI, slot_identity)
    return manager


@pytest.fixture()
def vpm_env(entry_env, exit_env, manager):
    """Полная docking-среда: принятые фабрики H.6/H.7.0/H.7.1 + VPM."""
    from types import SimpleNamespace
    return SimpleNamespace(entry_env=entry_env, exit_env=exit_env,
                           manager=manager, rid=RIDI, run=RUN,
                           instrument=INSTRUMENT)
