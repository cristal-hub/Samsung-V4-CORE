# historical_engine/tests/test_hep1_production_blocks.py
# SAMSUNG V4 — HISTORICAL ENGINE — TASK HE-P1-IMPLEMENTATION.
# Тесты production BlockExecutor foundation (ТЗ HE-P1 §6).
#
# ПРАВИЛА:
#   * используются ТОЛЬКО существующие публичные API ядра:
#     BlockExecutor / ExecutiveBlockRegistry / UnsupportedBlock /
#     ExecutiveBlockRegistrationError (strategy_runtime), BlockRegistry
#     и публичные загрузчики каталога (block_registry), fixture-исполнители
#     RUNTIME_TEST_EXECUTORS (runtime_test_blocks), публичные
#     fixture-подходы принятого тестового модуля HE-4
#     (build_real_dataset/build_real_config — НЕ копии ядра);
#   * НОВЫЕ executor'ы в тестах не синтезируются «с нуля»: варианты для
#     негативных веток строятся dataclasses.replace по СУЩЕСТВУЮЩИМ
#     fixture-исполнителям (прецедент test_e_registry.py);
#   * НЕТ торговой логики; НЕТ включения исполнения (execution_enabled
#     остаётся False HE-3); НЕТ VirtualOrder/VirtualFill; НЕТ
#     системного времени/случайности/сети/записей файлов вне pytest
#     tmp_path (чтение принятого fixture-каталога JSON — прецедент
#     h3_test_fixtures.py);
#   * детерминизм: фиксированные константы; порядок обхода задан явно.
import ast
import dataclasses
import json
import os

import pytest

import runtime_test_blocks
from runtime_test_blocks import RUNTIME_TEST_EXECUTORS
from runtime_test_blocks.technical import (
    CONST_OUTPUT_EXECUTOR,
    LINEAR_COUNTER_EXECUTOR,
)

# принятые fixture-константы conftest HE-1 (синтетические данные)
from conftest import FIGI_A

from block_registry import (
    BlockRegistry,
    load_catalog_document,
    load_catalog_into_registry,
    register_initial_catalog,
)
from strategy_runtime import (
    ExecutiveBlockRegistrationError,
    ExecutiveBlockRegistry,
    UnsupportedBlock,
)

from historical_engine.data_source import HistoricalDataSource
from historical_engine.production_blocks import (
    ProductionBlockRegistrationError,
    register_production_executors,
)
from historical_engine.virtual_integration import (
    VirtualHistoryRunner,
    VirtualIntegrationBuilder,
)

# принятые fixture-подходы HE-4 (публичные конструкторы контура HE-3)
from test_he4_results import (
    BINDINGS_ONE,
    build_real_config,
    build_real_dataset,
)

FIXTURE_BLOCK_KEYS = (
    ("test_const_output", "1.0.0"),
    ("test_last_price_delta", "1.0.0"),
    ("test_linear_counter", "1.0.0"),
)


# --- spec-реестры через публичные загрузчики (не копии ядра) -----------------

def _fixture_spec_registry():
    """ПРИНЯТЫЙ каталог fixture-блоков H.3 (allow_fixtures=True);
    публичные загрузчики block_registry; прецедент HE-3 builder
    (_load_fixture_catalog) и h3_test_fixtures.py."""
    catalog_path = os.path.join(
        os.path.dirname(os.path.abspath(runtime_test_blocks.__file__)),
        "data", "runtime_test_fixture_catalog_v1.json")
    with open(catalog_path, "r", encoding="utf-8") as handle:
        catalog = load_catalog_document(json.load(handle))
    registry = BlockRegistry(allow_fixtures=True)
    load_catalog_into_registry(catalog, registry)
    return registry


def _h2_specified_only_registry():
    """Публичный API H.2: принятый рабочий каталог — 31 блок
    SPECIFIED ONLY (исполнению не подлежат)."""
    registry = BlockRegistry()
    registered = register_initial_catalog(registry)
    assert len(registered) == 31
    return registry


def _spec_entry(block_id, block_version="1.0.0", *, status="REGISTERED",
                fixture=False, implementation_ref=None, outputs=("value",),
                param_specs=(), stateful=False, state_requirements=()):
    """Форма записи реестра спецификаций (публичный конструктор
    BlockRegistry.register принимает mapping; прецедент
    test_e_registry._block_registry_entry — НЕ копия реализации ядра)."""
    return {
        "block_id": block_id,
        "block_version": block_version,
        "family": "entry_confirmation",
        "purpose": "HE-P1 тестовая запись реестра спецификаций",
        "inputs": [],
        "outputs": list(outputs),
        "param_specs": list(param_specs),
        "required_history_hint": 0,
        "stateful": stateful,
        "state_requirements": list(state_requirements),
        "historical_engine_compatibility": {
            "supported": False,
            "engines": [],
            "notes": "запись HE-P1 теста",
        },
        "usage_constraints": ["TEST_ONLY"],
        "contract_version": "block_contract_v1",
        "status": status,
        "fixture": fixture,
        "implementation_ref": implementation_ref,
    }


# --- AST-инспекция пакета (границы §6/§7) ------------------------------------

def _package_sources():
    """Исходники production-пакета (детерминированный порядок файлов)."""
    import historical_engine.production_blocks as package
    package_dir = os.path.dirname(os.path.abspath(package.__file__))
    sources = {}
    for name in sorted(os.listdir(package_dir)):
        if name.endswith(".py"):
            with open(os.path.join(package_dir, name), "r",
                      encoding="utf-8") as handle:
                sources[name] = handle.read()
    assert set(sources) == {"__init__.py", "registration.py"}
    return sources


_ALLOWED_IMPORT_ROOTS = {"__future__", "typing", "strategy_runtime",
                         "block_registry"}
_FORBIDDEN_IMPORT_ROOTS = {
    # торговые/исполнительные/аудит слои — запрещены в production-пакете
    "decision_engine", "decision_stream", "signal_interpretation",
    "risk_gate", "virtual_position", "virtual_execution",
    "audit_ledger", "execution_audit_glue", "runtime_orchestration",
    "historical_engine", "runtime_test_blocks",
    # окружение/время/случайность/сеть/ФС/процессы (ТЗ §7)
    "os", "sys", "json", "random", "uuid", "secrets", "socket",
    "subprocess", "datetime", "time", "pathlib", "io", "glob",
    "tempfile", "shutil", "ctypes", "http", "urllib", "ftplib",
    "asyncio", "threading", "multiprocessing", "pickle", "marshal",
    "importlib", "contextlib", "atexit", "signal", "resource",
}


def _iter_import_roots(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom):
            if node.level:  # относительный импорт внутри самого пакета
                yield None
            else:
                yield (node.module or "").split(".")[0]


# --- T01: успешная регистрация совместимого executor -------------------------

def test_hep1_01_compatible_executor_registration_succeeds():
    """Совместимые executor'ы регистрируются через тонкую обвязку против
    РЕАЛЬНОГО принятого каталога спецификаций; возвращается ТОТ ЖЕ
    executive_registry; порядок ключей детерминирован."""
    spec_registry = _fixture_spec_registry()
    executive_registry = ExecutiveBlockRegistry()
    returned = register_production_executors(
        RUNTIME_TEST_EXECUTORS,
        executive_registry=executive_registry,
        specification_registry=spec_registry)
    assert returned is executive_registry
    assert executive_registry.count() == 3
    assert executive_registry.registered_keys() == \
        tuple(sorted(FIXTURE_BLOCK_KEYS))
    # зарегистрированы ИМЕННО переданные экземпляры
    assert executive_registry.require("test_const_output", "1.0.0") \
        is CONST_OUTPUT_EXECUTOR
    # одиночная последовательность из одного executor — валидна
    single = ExecutiveBlockRegistry()
    register_production_executors(
        (CONST_OUTPUT_EXECUTOR,),
        executive_registry=single,
        specification_registry=spec_registry)
    assert single.count() == 1
    # пустая последовательность — допустима (регистраций нет)
    empty = ExecutiveBlockRegistry()
    assert register_production_executors(
        (), executive_registry=empty,
        specification_registry=spec_registry) is empty
    assert empty.count() == 0


# --- T02: неизвестная спецификация --------------------------------------------

def test_hep1_02_unknown_specification_rejected():
    """Executor для (block_id, block_version) вне реестра спецификаций —
    отказ ядра UnsupportedBlock; реестр остаётся пустым."""
    spec_registry = _fixture_spec_registry()
    phantom = dataclasses.replace(CONST_OUTPUT_EXECUTOR,
                                  block_id="phantom_block")
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(UnsupportedBlock):
        register_production_executors(
            (phantom,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


# --- T03: статус SPECIFIED ------------------------------------------------------

def test_hep1_03_specified_status_rejected():
    """SPECIFIED ONLY блок принятого каталога H.2 не получает
    реализаций: отказ UnsupportedBlock (ограничение H.2 сохраняется)."""
    spec_registry = _h2_specified_only_registry()
    executor_for_adx = dataclasses.replace(CONST_OUTPUT_EXECUTOR,
                                           block_id="adx_regime")
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(UnsupportedBlock) as excinfo:
        register_production_executors(
            (executor_for_adx,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert "SPECIFIED" in str(excinfo.value)
    assert executive_registry.count() == 0


# --- T04: REGISTERED без допустимой реализации/implementation_ref --------------

def test_hep1_04_registered_without_implementation_ref_rejected():
    """REGISTERED-запись без fixture и без implementation_ref не
    получает исполнительной реализации: UnsupportedBlock."""
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(_spec_entry("declared_only_block"))
    executor = dataclasses.replace(CONST_OUTPUT_EXECUTOR,
                                   block_id="declared_only_block")
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(UnsupportedBlock):
        register_production_executors(
            (executor,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


# --- T05: несовпадение stateful -------------------------------------------------

def test_hep1_05_stateful_mismatch_rejected():
    """stateful реализации обязан совпадать со спецификацией —
    ExecutiveBlockRegistrationError ядра (обвязка не «чинит»)."""
    spec_registry = _fixture_spec_registry()
    mismatched = dataclasses.replace(CONST_OUTPUT_EXECUTOR, stateful=True)
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (mismatched,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


# --- T06: лишние outputs ----------------------------------------------------------

def test_hep1_06_extra_outputs_rejected():
    """outputs реализации вне объявленных спецификацией —
    ExecutiveBlockRegistrationError ядра."""
    spec_registry = _fixture_spec_registry()
    rogue = dataclasses.replace(
        CONST_OUTPUT_EXECUTOR, outputs=("value", "undeclared_output"))
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (rogue,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


# --- T07: лишние param_names --------------------------------------------------------

def test_hep1_07_extra_param_names_rejected():
    """param_names реализации вне объявленных спецификацией —
    ExecutiveBlockRegistrationError ядра."""
    spec_registry = _fixture_spec_registry()
    rogue = dataclasses.replace(
        CONST_OUTPUT_EXECUTOR, param_names=("value", "rogue_param"))
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (rogue,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


# --- T08: stateful без initial_state -------------------------------------------------

def test_hep1_08_stateful_without_initial_state_rejected():
    """stateful executor без initial_state — ExecutiveBlockRegistrationError
    ядра (dry-run make_initial_state в fail-closed цепочке)."""
    spec_registry = _fixture_spec_registry()
    broken = dataclasses.replace(LINEAR_COUNTER_EXECUTOR, initial_state=None)
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (broken,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


# --- T09: повторная регистрация --------------------------------------------------------

def test_hep1_09_repeated_registration_rejected():
    """Повторная регистрация того же (block_id, block_version) — отказ
    ядра; счётчик и состав реестра не меняются."""
    spec_registry = _fixture_spec_registry()
    executive_registry = ExecutiveBlockRegistry()
    register_production_executors(
        RUNTIME_TEST_EXECUTORS,
        executive_registry=executive_registry,
        specification_registry=spec_registry)
    assert executive_registry.count() == 3
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            RUNTIME_TEST_EXECUTORS,
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 3
    assert executive_registry.registered_keys() == \
        tuple(sorted(FIXTURE_BLOCK_KEYS))


# --- T10: отсутствие скрытой замены существующего executor ------------------------------

def test_hep1_10_no_hidden_replacement_of_existing_executor():
    """«Тихой» замены не существует: другой executor под тем же ключом
    отвергается; прежний экземпляр остаётся доступен ПО ССЫЛКЕ (identity);
    отказ в середине последовательности не подменяет уже
    зарегистрированных исполнителей."""
    spec_registry = _fixture_spec_registry()
    executive_registry = ExecutiveBlockRegistry()
    register_production_executors(
        RUNTIME_TEST_EXECUTORS,
        executive_registry=executive_registry,
        specification_registry=spec_registry)
    variant = dataclasses.replace(CONST_OUTPUT_EXECUTOR,
                                  description="подменный вариант")
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (variant,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.require("test_const_output", "1.0.0") \
        is CONST_OUTPUT_EXECUTOR
    # отказ в середине последовательности: первый регистрируется,
    # второй (несовместимый) падает — первый остаётся прежним
    partial = ExecutiveBlockRegistry()
    incompatible = dataclasses.replace(CONST_OUTPUT_EXECUTOR,
                                       stateful=True)
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (CONST_OUTPUT_EXECUTOR, incompatible),
            executive_registry=partial,
            specification_registry=spec_registry)
    assert partial.count() == 1
    assert partial.require("test_const_output", "1.0.0") \
        is CONST_OUTPUT_EXECUTOR


# --- T11: отсутствие собственных альтернативных registry / глобального состояния ----------

def test_hep1_11_no_alternative_registries_or_global_state():
    """AST: пакет не определяет классов-реестров (единственный класс —
    типизированная ошибка обвязки, наследник Exception), не вызывает
    конструкторы BlockRegistry/ExecutiveBlockRegistry и не содержит
    глобального изменяемого состояния уровня модуля."""
    sources = _package_sources()
    for name, source_text in sources.items():
        tree = ast.parse(source_text)
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                assert node.name == "ProductionBlockRegistrationError", \
                    f"{name}: посторонний класс {node.name}"
                assert node.bases, f"{name}: класс без базы"
                for base in node.bases:
                    assert isinstance(base, ast.Name) and \
                        base.id == "Exception", name
            if isinstance(node, ast.Call):
                func = node.func
                if isinstance(func, ast.Name):
                    assert func.id not in ("BlockRegistry",
                                           "ExecutiveBlockRegistry"), \
                        f"{name}: пакет создаёт реестр {func.id}"
                if isinstance(func, ast.Attribute):
                    assert func.attr not in ("BlockRegistry",
                                             "ExecutiveBlockRegistry"), \
                        f"{name}: пакет создаёт реестр {func.attr}"
        for node in tree.body:
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) \
                    else [node.target]
                for target in targets:
                    assert isinstance(target, ast.Name) and \
                        target.id == "__all__", \
                        f"{name}: переменная уровня модуля {ast.dump(target)}"


# --- T12: отсутствие импортов торговых/исполнительных слоёв ----------------------------

def test_hep1_12_no_trading_or_execution_layer_imports():
    """AST: импорты пакета ограничены allowlist (__future__/typing/
    strategy_runtime/block_registry + относительные внутри пакета);
    ни один торговый/исполнительный слой, ни os/sys/json/random/uuid/
    secrets/подпроцессы/сеть/время не импортируются."""
    sources = _package_sources()
    for name, source_text in sources.items():
        tree = ast.parse(source_text)
        for root in _iter_import_roots(tree):
            if root is None:  # относительный импорт (.registration)
                continue
            assert root in _ALLOWED_IMPORT_ROOTS, \
                f"{name}: импорт {root!r} вне allowlist пакета"
            assert root not in _FORBIDDEN_IMPORT_ROOTS, \
                f"{name}: запрещённый импорт {root!r}"


# --- T13: обвязка отвергает неверные типы АРГУМЕНТОВ (не дублируя ядро) -----------------

def test_hep1_13_wiring_type_misuse_rejected():
    """Типизированные отказы обвязки только на misuse аргументов
    (reason_code); проверка executor'а целиком принадлежит ядру:
    посторонний объект в последовательности отвергает ЯДРО."""
    spec_registry = _fixture_spec_registry()
    with pytest.raises(ProductionBlockRegistrationError) as exc:
        register_production_executors(
            RUNTIME_TEST_EXECUTORS,
            executive_registry="not a registry",
            specification_registry=spec_registry)
    assert exc.value.reason_code == "executive_registry_type"
    with pytest.raises(ProductionBlockRegistrationError) as exc:
        register_production_executors(
            RUNTIME_TEST_EXECUTORS,
            executive_registry=ExecutiveBlockRegistry(),
            specification_registry=object())
    assert exc.value.reason_code == "specification_registry_type"
    with pytest.raises(ProductionBlockRegistrationError) as exc:
        register_production_executors(
            CONST_OUTPUT_EXECUTOR,  # одиночный объект вместо tuple/list
            executive_registry=ExecutiveBlockRegistry(),
            specification_registry=spec_registry)
    assert exc.value.reason_code == "executors_type"
    with pytest.raises(ProductionBlockRegistrationError) as exc:
        register_production_executors(
            "executors",  # строка не является последовательностью executor
            executive_registry=ExecutiveBlockRegistry(),
            specification_registry=spec_registry)
    assert exc.value.reason_code == "executors_type"
    # посторонний объект в последовательности: проверка ТИПА executor —
    # ответственность ЯДРА (обвязка её не дублирует)
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            ({"not": "an executor"},),
            executive_registry=ExecutiveBlockRegistry(),
            specification_registry=spec_registry)


# --- T14: владельческие реестры разрешаются СУЩЕСТВУЮЩИМ RuntimeInstance ----------------

def test_hep1_14_owner_registries_resolved_by_existing_runtime(
        source, data_dir):
    """Полный штатный контур HE-3 (execution disabled) с владельческими
    реестрами: исполнители, зарегистрированные production-обвязкой,
    разрешаются СУЩЕСТВУЮЩИМ RuntimeInstance без его изменения; прогон
    DELIVERED; RuntimeInstance не изменялся."""
    assert isinstance(source, HistoricalDataSource)
    dataset = build_real_dataset(source, data_dir, figis=(FIGI_A,), rows=8)
    spec_registry = _fixture_spec_registry()
    executive_registry = ExecutiveBlockRegistry()
    register_production_executors(
        RUNTIME_TEST_EXECUTORS,
        executive_registry=executive_registry,
        specification_registry=spec_registry)
    config = build_real_config(dataset, BINDINGS_ONE)
    owner_config = dataclasses.replace(
        config, specification_registry=spec_registry,
        executive_registry=executive_registry)
    integration = VirtualIntegrationBuilder().build(owner_config)
    runner = VirtualHistoryRunner(integration)
    report = runner.run()
    assert report.status == "DELIVERED"


def test_hep1_15_missing_executor_in_owner_registry_refused_at_build(
        source, data_dir):
    """Сборка использует ИМЕННО владельческий реестр (не fixture-значения
    по умолчанию): executor без регистрации в переданном
    executive_registry — UnsupportedBlock при сборке (существующий
    fail-closed путь RuntimeInstance._resolve_executors)."""
    dataset = build_real_dataset(source, data_dir, figis=(FIGI_A,), rows=8)
    spec_registry = _fixture_spec_registry()
    partial_registry = ExecutiveBlockRegistry()
    register_production_executors(
        (CONST_OUTPUT_EXECUTOR,),
        executive_registry=partial_registry,
        specification_registry=spec_registry)
    config = build_real_config(dataset, BINDINGS_ONE)
    owner_config = dataclasses.replace(
        config, specification_registry=spec_registry,
        executive_registry=partial_registry)
    with pytest.raises(UnsupportedBlock) as excinfo:
        VirtualIntegrationBuilder().build(owner_config)
    assert "test_linear_counter" in str(excinfo.value)
