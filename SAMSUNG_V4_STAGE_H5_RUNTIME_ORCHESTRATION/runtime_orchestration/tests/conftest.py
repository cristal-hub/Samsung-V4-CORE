# runtime_orchestration/tests/conftest.py
# SAMSUNG V4 — STAGE H.5. FIXTURE-ОКРУЖЕНИЕ ТЕСТОВ ОРКЕСТРАЦИИ.
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# ОКРУЖЕНИЕ (прецедент H.3 conftest, ТЗ H.5 §3 правило 8):
#   * интегрированная база H.2 добавляется в sys.path ПОИСКОМ ПО
#     ПРЕДКАМ (трёхраскладочный поиск) ПЕРВОЙ; H.5 не дублирует
#     контракты H.2/H.3, а использует их напрямую;
#   * поставка H.3 (SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME) добавляется
#     в sys.path (strategy_runtime, runtime_test_blocks);
#   * корень пакета runtime_orchestration добавляется в sys.path;
#   * FAIL-CLOSED ГЕЙТ: (1) validators/immutability.py присутствует
#     (исправление H.2.1); (2) импортированный
#     strategy_definitions/model.py физически лежит в найденной базе
#     И его SHA-256 равен принятому якорю 41da2575…0871090.
#
# FIXTURE-ONLY СРЕДА (CORRECTION C-4, ТЗ §9): реестр спецификаций
# наполняется ТОЛЬКО fixture-каталогом H.3
# runtime_test_blocks/data/runtime_test_fixture_catalog_v1.json с ЯВНЫМ
# BlockRegistry(allow_fixtures=True). Рабочий каталог 31 блока НЕ
# загружается (сценарий 74 проверяет отсутствие загрузки начального
# каталога в тестовых источниках).
#
# НИКАКИХ чтений окружения, сети и внешних путей; все fixture-данные
# детерминированы (фиксированные метки времени, последовательные
# генераторы id).

import hashlib
import os
import sys

import pytest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_PACKAGE_DIR = os.path.dirname(_THIS_DIR)          # .../runtime_orchestration
_PACKAGE_ROOT = os.path.dirname(_PACKAGE_DIR)      # корень раскладки

# Принятый якорь интеграции H.2.1.1 (тот же, что в conftest H.3).
ACCEPTED_DEFINITIONS_MODEL_SHA256 = (
    "41da257508c9867862f36947e54f93f9d095202a768cd3250cb3222020871090")


def _find_h2_root():
    """Детерминированный поиск интегрированной базы H.2 по предкам
    (трёхраскладочный поиск — прецедент H.3 conftest)."""
    layouts = (
        ("Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED", None),
        ("Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED",
         "SAMSUNG_V4_STAGE_H2_STRATEGY_PROFILES_AND_REGISTRY"),
        ("Samsung_V4_STAGE_H2",
         "SAMSUNG_V4_STAGE_H2_STRATEGY_PROFILES_AND_REGISTRY"),
    )
    current = _PACKAGE_ROOT
    for _ in range(8):
        for top, nested in layouts:
            candidate = os.path.join(current, top)
            if nested is not None:
                candidate = os.path.join(candidate, nested)
            if os.path.isfile(os.path.join(
                    candidate, "strategy_definitions", "model.py")) and \
                    os.path.isfile(os.path.join(
                        candidate, "validators", "canonical.py")):
                return candidate
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent
    return None


def _find_h3_root():
    """Детерминированный поиск поставки H.3 по предкам."""
    layouts = (
        ("Samsung_V4_STAGE_H3", "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME"),
        ("SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME", None),
    )
    current = _PACKAGE_ROOT
    for _ in range(8):
        for top, nested in layouts:
            candidate = os.path.join(current, top)
            if nested is not None:
                candidate = os.path.join(candidate, nested)
            if os.path.isfile(os.path.join(
                    candidate, "strategy_runtime", "__init__.py")) and \
                    os.path.isfile(os.path.join(
                        candidate, "runtime_test_blocks", "__init__.py")):
                return candidate
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent
    return None


H2_ROOT = _find_h2_root()
H3_ROOT = _find_h3_root()

if H2_ROOT is None:
    raise pytest.UsageError(
        "H.5: не найдена интегрированная база H.2 "
        "(Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED с "
        "strategy_definitions/model.py и validators/canonical.py). "
        "Поместите поставку H.5 рядом с базой (раскладка — README_"
        "STAGE_H5.md) и повторите запуск.")

if not os.path.isfile(os.path.join(H2_ROOT, "validators",
                                   "immutability.py")):
    raise pytest.UsageError(
        "H.5: validators/immutability.py отсутствует в базе H.2 — "
        "исправления H.2.1 не интегрированы; тесты H.5 отключены "
        "(fail-closed).")

if H3_ROOT is None:
    raise pytest.UsageError(
        "H.5: не найдена поставка H.3 (SAMSUNG_V4_STAGE_H3_STRATEGY_"
        "RUNTIME со strategy_runtime/ и runtime_test_blocks/). "
        "Поместите поставку H.5 рядом с H.3 и повторите запуск.")

if H2_ROOT not in sys.path:
    sys.path.insert(0, H2_ROOT)
if H3_ROOT not in sys.path:
    sys.path.insert(0, H3_ROOT)
if _PACKAGE_ROOT not in sys.path:
    sys.path.insert(0, _PACKAGE_ROOT)
# Каталог тестов — для импорта h5_test_fixtures как модуля верхнего
# уровня (прецедент h3_test_fixtures H.3; имя уникально).
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

# --- ГЕЙТ: тесты выполняются против интегрированной базы H.2.1.1 ----------

from strategy_definitions import DefinitionDocument  # noqa: E402

_definitions_model_file = \
    sys.modules["strategy_definitions.model"].__file__
_definitions_model_resolved = os.path.realpath(_definitions_model_file)
_h2_root_resolved = os.path.realpath(H2_ROOT)
if os.path.dirname(_definitions_model_resolved) != \
        os.path.realpath(os.path.join(_h2_root_resolved,
                                      "strategy_definitions")):
    raise pytest.UsageError(
        "H.5: импортированный strategy_definitions.model лежит ВНЕ "
        f"интегрированной базы ({_definitions_model_resolved} не в "
        f"{_h2_root_resolved}) — тесты выполнялись бы против "
        "посторонней копии контрактов (fail-closed).")
with open(_definitions_model_file, "rb") as _handle:
    _model_sha = hashlib.sha256(_handle.read()).hexdigest()
if _model_sha != ACCEPTED_DEFINITIONS_MODEL_SHA256:
    raise pytest.UsageError(
        "H.5: SHA-256 strategy_definitions/model.py "
        f"({_model_sha}) не равен принятому якорю интеграции H.2.1.1 "
        f"({ACCEPTED_DEFINITIONS_MODEL_SHA256}) — база не содержит "
        "исправления blocks-immutability; тесты отключены "
        "(fail-closed).")

# --- Принятые контракты H.2/H.3 ---------------------------------------------

from block_registry import (  # noqa: E402
    BlockRegistry,
    load_catalog_document,
    load_catalog_into_registry,
)
from parameter_profiles.store import ProfileStore  # noqa: E402
from strategy_definitions.store import DefinitionStore  # noqa: E402
from active_selection.manager import ActiveSelectionManager  # noqa: E402
from strategy_runtime import (  # noqa: E402
    ExecutiveBlockRegistry,
    RuntimeManager,
    SequentialIdGenerator,
)
from runtime_test_blocks import RUNTIME_TEST_EXECUTORS  # noqa: E402

from runtime_orchestration import (  # noqa: E402
    ExecutionRunRegistry,
    InstrumentDirectory,
    RuntimeAssembler,
    RuntimeLifecycleController,
)

# --- Канонические fixture-данные H.5 (fixture-only, CORRECTION C-4) ---------

from h5_test_fixtures import (  # noqa: E402
    ALT_PROFILE_PARAMS,
    CANONICAL_BARS,
    CANONICAL_BAR_ENTRY,
    FIGI_A,
    FIGI_B,
    H5_ALT_DEFINITION,
    H5_TEST_DEFINITION,
    INSTRUMENT_BINDINGS,
    PROFILE_PARAMS,
    RUNTIME_FIXTURE_CATALOG,
    SequentialRunIdGenerator,
    make_profile_mapping,
)

# --- Маркер инфраструктурных тестов (ТЗ §9.6) -------------------------------


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "infrastructure: инфраструктурный тест Stage H.5 "
        "(ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF; не торговая логика)")


# --- fixtures ----------------------------------------------------------------


@pytest.fixture()
def specification_registry():
    """Реестр спецификаций: ТОЛЬКО fixture-каталог H.3 с явным
    allow_fixtures=True (fixture-only среда, CORRECTION C-4)."""
    registry = BlockRegistry(allow_fixtures=True)
    document = load_catalog_document(RUNTIME_FIXTURE_CATALOG)
    load_catalog_into_registry(document, registry)
    return registry


@pytest.fixture()
def executive_registry(specification_registry):
    """Executive Block Registry с ровно тремя техническими
    реализациями RUNTIME_TEST_EXECUTORS H.3."""
    registry = ExecutiveBlockRegistry()
    for executor in RUNTIME_TEST_EXECUTORS:
        registry.register(executor,
                          specification_registry=specification_registry)
    return registry


@pytest.fixture()
def instruments():
    """InstrumentDirectory с каноническими привязками (ТЗ §5)."""
    directory = InstrumentDirectory()
    for figi, ticker, instrument_id in INSTRUMENT_BINDINGS:
        directory.bind(figi=figi, ticker=ticker,
                       instrument_id=instrument_id)
    return directory


@pytest.fixture()
def definition_store():
    return DefinitionStore()


@pytest.fixture()
def profile_store():
    return ProfileStore()


@pytest.fixture()
def selection(definition_store, profile_store, specification_registry):
    return ActiveSelectionManager(definition_store, profile_store,
                                  specification_registry)


@pytest.fixture()
def run_registry():
    """Реестр прогонов с ДЕТЕРМИНИРОВАННЫМ генератором id
    (программная инъекция, ТЗ §6.3)."""
    return ExecutionRunRegistry(id_generator=SequentialRunIdGenerator())


@pytest.fixture()
def manager():
    """RuntimeManager H.3 с детерминированным генератором
    runtime_instance_id."""
    return RuntimeManager(id_generator=SequentialIdGenerator())


@pytest.fixture()
def assembler(definition_store, profile_store, selection,
              specification_registry, executive_registry, run_registry,
              instruments, manager):
    """RuntimeAssembler над всеми принятыми контрактами
    (детерминированные генераторы id)."""
    return RuntimeAssembler(
        definitions=definition_store,
        profiles=profile_store,
        selection=selection,
        specification_registry=specification_registry,
        executive_registry=executive_registry,
        run_registry=run_registry,
        instruments=instruments,
        runtime_manager=manager,
    )


@pytest.fixture()
def controller():
    return RuntimeLifecycleController()
