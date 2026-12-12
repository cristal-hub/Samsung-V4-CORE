# historical_engine/tests/test_hep1_production_blocks.py
# SAMSUNG V4 — HISTORICAL ENGINE — TASK HE-P1-IMPLEMENTATION.
# Тесты production BlockExecutor foundation (ТЗ HE-P1 §6).
#
# ПРАВКА HE-P3-A1 (ТОЛЬКО тесты; производственный код не изменялся):
# структурные тесты HE-P1 приведены в совместимость с ПРИНЯТЫМ
# production executor'ом HE-P3 (bar_range.py) при СОХРАНЕНИИ всех
# исходных архитектурных границ:
#   * точная инвентаризация пакета — РОВНО три утверждённых файла
#     (__init__.py, registration.py, bar_range.py); четвёртый модуль —
#     отказ (без wildcard и «молчаливых» исключений);
#   * allowlist импортов дополнен ТОЛЬКО math (конечная проверка чисел
#     HE-P2 §4.4); запрещённый набор не ослаблен;
#   * разрешение переменных уровня модуля стало ИМЕННОСТНЫМ: __all__ в
#     файлах обвязки; BAR_RANGE_EXECUTOR — ТОЛЬКО в bar_range.py и
#     ТОЛЬКО как прямой BlockExecutor(...) (frozen dataclass);
#   * bar_range.py инспектируется ТЕМИ ЖЕ правилами AST (не исключён);
#   * регрессии T16–T21 упражняют фактическую логику правил
#     (_assert_package_inventory / _assert_no_forbidden_imports /
#     _assert_no_registry_classes_or_calls /
#     _assert_module_level_declarations), параллельных реализаций нет.
#
# ПРАВКА HE-P5 (ТОЛЬКО расширение утверждённых перечней; запреты не
# ослаблены): принят второй production executor HE-P5 —
# candle_body.py::CANDLE_BODY_EXECUTOR:
#   * точная инвентаризация пакета — РОВНО ЧЕТЫРЕ утверждённых файла
#     (+ candle_body.py); ЛЮБОЙ пятый python-модуль — отказ;
#   * allowlist импортов НЕ расширен (math уже разрешён HE-P3-A1);
#   * именностное разрешение деклараций дополнено ТОЛЬКО
#     CANDLE_BODY_EXECUTOR — ТОЛЬКО в candle_body.py и ТОЛЬКО как
#     прямой BlockExecutor(...) (frozen dataclass);
#   * все ЧЕТЫРЕ модуля инспектируются ТЕМИ ЖЕ правилами AST.
#
# ПРАВКА HE-P7 (ТОЛЬКО расширение утверждённых перечней; запреты не
# ослаблены): принят третий production executor HE-P7 —
# volume_value.py::VOLUME_VALUE_EXECUTOR:
#   * точная инвентаризация пакета — РОВНО ПЯТЬ утверждённых файлов
#     (+ volume_value.py); ЛЮБОЙ шестой python-модуль — отказ;
#   * allowlist импортов НЕ расширен (math уже разрешён HE-P3-A1);
#   * именностное разрешение деклараций дополнено ТОЛЬКО
#     VOLUME_VALUE_EXECUTOR — ТОЛЬКО в volume_value.py и ТОЛЬКО как
#     прямой BlockExecutor(...) (frozen dataclass);
#   * все ПЯТЬ модулей инспектируются ТЕМИ ЖЕ правилами AST.
#
# ПРАВКА HE-P9 (ТОЛЬКО расширение утверждённых перечней; запреты не
# ослаблены): принят четвёртый production executor HE-P9 —
# candle_direction.py::CANDLE_DIRECTION_EXECUTOR:
#   * точная инвентаризация пакета — РОВНО ШЕСТЬ утверждённых файлов
#     (+ candle_direction.py); ЛЮБОЙ седьмой python-модуль — отказ;
#   * allowlist импортов НЕ расширен (math уже разрешён HE-P3-A1);
#   * именностное разрешение деклараций дополнено ТОЛЬКО
#     CANDLE_DIRECTION_EXECUTOR — ТОЛЬКО в candle_direction.py и
#     ТОЛЬКО как прямой BlockExecutor(...) (frozen dataclass);
#   * все ШЕСТЬ модулей инспектируются ТЕМИ ЖЕ правилами AST.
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
    BlockExecutor,
    ExecutiveBlockRegistrationError,
    ExecutiveBlockRegistry,
    UnsupportedBlock,
)

from historical_engine.data_source import HistoricalDataSource
from historical_engine.production_blocks import (
    ProductionBlockRegistrationError,
    register_production_executors,
)
from historical_engine.production_blocks.bar_range import (
    BAR_RANGE_EXECUTOR,
)
from historical_engine.production_blocks.candle_body import (
    CANDLE_BODY_EXECUTOR,
)
from historical_engine.production_blocks.volume_value import (
    VOLUME_VALUE_EXECUTOR,
)
from historical_engine.production_blocks.candle_direction import (
    CANDLE_DIRECTION_EXECUTOR,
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


# --- AST-инспекция пакета (границы §6/§7; правка HE-P3-A1) -------------------

# ТЗ HE-P3-A1 §3.1 + HE-P5 §7 + HE-P7 §7.5 + HE-P9 §3.1: ТОЧНЫЙ
# утверждённый состав production-пакета — обвязка HE-P1 + принятые
# production executor'ы HE-P3 (bar_range.py), HE-P5 (candle_body.py),
# HE-P7 (volume_value.py) и HE-P9 (candle_direction.py). ЛЮБОЙ седьмой
# python-модуль отвергается (и любой удалённый утверждённый файл —
# тоже; без wildcard и «молчаливых» исключений).
_APPROVED_PACKAGE_FILES = frozenset(
    {"__init__.py", "registration.py", "bar_range.py", "candle_body.py",
     "volume_value.py", "candle_direction.py"})


def _assert_package_inventory(sources):
    """Точная инвентаризация: множество файлов СОВПАДАЕТ с утверждённым
    (лишние И отсутствующие — отказ; без wildcard)."""
    assert set(sources) == _APPROVED_PACKAGE_FILES, \
        f"состав production-пакета {sorted(sources)} не совпадает с " \
        f"утверждённым {sorted(_APPROVED_PACKAGE_FILES)}"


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
    _assert_package_inventory(sources)
    return sources


# ТЗ HE-P3-A1 §3.2: allowlist расширен ТОЛЬКО math — stdlib конечной
# проверки чисел executor'а HE-P3 (рекомендованный guard HE-P2 §4.4).
# Прочие корни НЕ добавлены; запрещённый набор не ослаблен (§3.4).
_ALLOWED_IMPORT_ROOTS = {"__future__", "typing", "math",
                         "strategy_runtime", "block_registry"}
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


# --- пофайловые правила T11/T12 (выделены для регрессий HE-P3-A1 §4) ---------
# ТЕ ЖЕ проверки, что выполнялись внутри T11/T12, — в виде функций, чтобы
# регрессионные тесты T16–T21 упражняли ФАКТИЧЕСКУЮ логику правил, а не
# параллельную тестовую реализацию. Семантика не ослаблена (§3.4).

def _assert_no_forbidden_imports(name, tree):
    """Правило T12 для ОДНОГО файла: корни импортов ограничены allowlist
    и не пересекают запрещённый набор; относительные импорты внутри
    самого пакета разрешены."""
    for root in _iter_import_roots(tree):
        if root is None:  # относительный импорт (.registration)
            continue
        assert root in _ALLOWED_IMPORT_ROOTS, \
            f"{name}: импорт {root!r} вне allowlist пакета"
        assert root not in _FORBIDDEN_IMPORT_ROOTS, \
            f"{name}: запрещённый импорт {root!r}"


def _assert_no_registry_classes_or_calls(name, tree):
    """Правило T11 (классы/вызовы) для ОДНОГО файла: единственный
    допустимый класс — типизированная ошибка обвязки (наследник
    Exception); НЕТ конструкторов BlockRegistry/ExecutiveBlockRegistry
    (пакет не создаёт реестров; скрытого registration-фреймворка нет)."""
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


# ТЗ HE-P3-A1 §3.3 + HE-P5 §7 + HE-P7 §7.5 + HE-P9 §3.2: ИМЕННОСТНОЕ
# разрешение переменных уровня модуля.
#   __all__              — в файлах обвязки HE-P1 (как прежде);
#   BAR_RANGE_EXECUTOR   — ТОЛЬКО в bar_range.py (HE-P3);
#   CANDLE_BODY_EXECUTOR — ТОЛЬКО в candle_body.py (HE-P5);
#   VOLUME_VALUE_EXECUTOR — ТОЛЬКО в volume_value.py (HE-P7);
#   CANDLE_DIRECTION_EXECUTOR — ТОЛЬКО в candle_direction.py (HE-P9).
# Произвольные глобалы запрещены ВЕЗДЕ (в executor-модулях — тоже);
# дополнительных деклараций в файлах обвязки не разрешено ничего.
_APPROVED_MODULE_DECLARATIONS = {
    "__init__.py": frozenset({"__all__"}),
    "registration.py": frozenset({"__all__"}),
    "bar_range.py": frozenset({"__all__", "BAR_RANGE_EXECUTOR"}),
    "candle_body.py": frozenset({"__all__", "CANDLE_BODY_EXECUTOR"}),
    "volume_value.py": frozenset({"__all__", "VOLUME_VALUE_EXECUTOR"}),
    "candle_direction.py": frozenset(
        {"__all__", "CANDLE_DIRECTION_EXECUTOR"}),
}

# Декларации production-исполнителей назначаются ТОЛЬКО прямой
# конструкцией НЕИЗМЕНЯЕМОГО executor — frozen dataclass BlockExecutor —
# а не изменяемым контейнером и не конструктором реестра (правило
# действует для КАЖДОЙ именностно разрешённой декларации executor).
_PRODUCTION_EXECUTOR_CONSTRUCTOR = "BlockExecutor"
_PRODUCTION_EXECUTOR_DECLARATIONS = frozenset(
    {"BAR_RANGE_EXECUTOR", "CANDLE_BODY_EXECUTOR",
     "VOLUME_VALUE_EXECUTOR", "CANDLE_DIRECTION_EXECUTOR"})


def _assert_module_level_declarations(name, tree):
    """Правило T11 (глобалы) для ОДНОГО файла: переменные уровня модуля
    ограничены ИМЕННОСТНО утверждённым набором; назначение ЛЮБОЙ
    разрешённой декларации production-исполнителя (BAR_RANGE_EXECUTOR /
    CANDLE_BODY_EXECUTOR / VOLUME_VALUE_EXECUTOR) обязано быть прямым
    вызовом BlockExecutor(...) — неизменяемый экземпляр executor'а,
    а не реестр и не контейнер."""
    allowed = _APPROVED_MODULE_DECLARATIONS[name]
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) \
                else [node.target]
            for target in targets:
                assert isinstance(target, ast.Name) and \
                    target.id in allowed, \
                    f"{name}: переменная уровня модуля {ast.dump(target)}"
                if target.id in _PRODUCTION_EXECUTOR_DECLARATIONS:
                    assert isinstance(node.value, ast.Call) and \
                        isinstance(node.value.func, ast.Name) and \
                        node.value.func.id == \
                        _PRODUCTION_EXECUTOR_CONSTRUCTOR, \
                        f"{name}: {target.id} обязан быть прямым " \
                        "BlockExecutor(...) (frozen dataclass), а не " \
                        "реестром или изменяемым контейнером"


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
    """AST (все ШЕСТЬ файлов пакета; правки HE-P3-A1/HE-P5/HE-P7/HE-P9):
    пакет не определяет классов-реестров (единственный класс —
    типизированная ошибка обвязки, наследник Exception), не вызывает
    конструкторы BlockRegistry/ExecutiveBlockRegistry и не содержит
    глобального изменяемого состояния уровня модуля. Разрешения
    глобалов — ИМЕННОСТНЫЕ: __all__ в файлах обвязки; __all__ и
    неизменяемый экземпляр BAR_RANGE_EXECUTOR (прямой
    BlockExecutor(...), frozen dataclass) — только в bar_range.py;
    CANDLE_BODY_EXECUTOR — только в candle_body.py;
    VOLUME_VALUE_EXECUTOR — только в volume_value.py;
    CANDLE_DIRECTION_EXECUTOR — только в candle_direction.py.
    Проверки — те же пофайловые правила, что упражняют регрессии
    T16–T21."""
    sources = _package_sources()
    for name, source_text in sources.items():
        tree = ast.parse(source_text)
        _assert_no_registry_classes_or_calls(name, tree)
        _assert_module_level_declarations(name, tree)


# --- T12: отсутствие импортов торговых/исполнительных слоёв ----------------------------

def test_hep1_12_no_trading_or_execution_layer_imports():
    """AST (все ШЕСТЬ файлов пакета; правки HE-P3-A1/HE-P5/HE-P7/HE-P9):
    импорты пакета ограничены allowlist (__future__/typing/math/
    strategy_runtime/block_registry + относительные внутри пакета; math
    добавлен ТОЛЬКО для конечной проверки чисел HE-P2 §4.4; HE-P5,
    HE-P7 и HE-P9 allowlist НЕ расширяли); ни один торговый/
    исполнительный слой, ни os/sys/json/random/uuid/secrets/
    подпроцессы/сеть/время не импортируются. bar_range.py,
    candle_body.py, volume_value.py и candle_direction.py
    инспектируются ТЕМ ЖЕ правилом — не исключены и не пропущены."""
    sources = _package_sources()
    for name, source_text in sources.items():
        _assert_no_forbidden_imports(name, ast.parse(source_text))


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


# --- T16–T21: регрессии совместимости HE-P3-A1/HE-P5 (ТОЛЬКО тесты) ---------
# Узкие проверки §4 ТЗ HE-P3-A1 и §7 ТЗ HE-P5: каждая упражняет
# ФАКТИЧЕСКУЮ логику правил (пофайловые _assert_*-функции и
# _assert_package_inventory) — БЕЗ параллельной/ослабленной реализации.

def test_hep1_16_package_inventory_exactly_approved_files():
    """HE-P3-A1 §4.1 + HE-P5 §7 + HE-P7 §7.5 + HE-P9 §3: production-
    пакет содержит РОВНО ШЕСТЬ утверждённых python-файлов (обвязка
    HE-P1 + bar_range HE-P3 + candle_body HE-P5 + volume_value HE-P7 +
    candle_direction HE-P9); фактический листинг каталога сверяется с
    утверждённым инвентарём (_package_sources ->
    _assert_package_inventory), без wildcard и без молчаливого
    игнорирования посторонних файлов; шестой утверждённый файл НЕ
    расширяет перечень до wildcard — любой СЕДЬМОЙ модуль по-прежнему
    отказ."""
    sources = _package_sources()
    assert set(sources) == {"__init__.py", "registration.py",
                            "bar_range.py", "candle_body.py",
                            "volume_value.py", "candle_direction.py"}
    # детерминированный порядок фактического листинга:
    assert sorted(sources) == ["__init__.py", "bar_range.py",
                               "candle_body.py", "candle_direction.py",
                               "registration.py", "volume_value.py"]


def test_hep1_17_executor_modules_are_actually_ast_inspected():
    """HE-P3-A1 §4.2 + HE-P5 §7 + HE-P7 §7.5 + HE-P9 §3.1: bar_range.py,
    candle_body.py, volume_value.py и candle_direction.py РЕАЛЬНО
    проходят AST-инспекцию: все структурные правила применены к их
    фактическим исходникам, а внесённое в копию исходника нарушение
    отвергается ТЕМ ЖЕ правилом (модули не исключены и не пропущены)."""
    sources = _package_sources()
    assert "bar_range.py" in sources and "candle_body.py" in sources \
        and "volume_value.py" in sources \
        and "candle_direction.py" in sources
    for module_name in ("bar_range.py", "candle_body.py",
                        "volume_value.py", "candle_direction.py"):
        real = sources[module_name]
        tree = ast.parse(real)
        # действующие правила — на реальном модуле (проходят):
        _assert_no_forbidden_imports(module_name, tree)
        _assert_no_registry_classes_or_calls(module_name, tree)
        _assert_module_level_declarations(module_name, tree)
        # то же правило на копии исходника с нарушением — отказ:
        with pytest.raises(AssertionError):
            _assert_no_forbidden_imports(
                module_name, ast.parse(real + "\nimport json\n"))
        with pytest.raises(AssertionError):
            _assert_no_registry_classes_or_calls(
                module_name,
                ast.parse(real + "\nclass ShadowRegistry(Exception):\n"
                              "    pass\n"))
        with pytest.raises(AssertionError):
            _assert_module_level_declarations(
                module_name, ast.parse(real + "\nCACHE = {}\n"))


def test_hep1_18_math_permitted_unrelated_imports_still_forbidden():
    """HE-P3-A1 §4.3: allowlist расширен ТОЛЬКО math (конечная проверка
    чисел HE-P2 §4.4); точный состав allowlist зафиксирован, прежний
    запрещённый набор не ослаблен; посторонние импорты отвергаются
    действующим пофайловым правилом."""
    # точный состав allowlist: единственное добавление — math:
    assert _ALLOWED_IMPORT_ROOTS == {"__future__", "typing", "math",
                                     "strategy_runtime", "block_registry"}
    # прежние запреты сохранены (выборочный контроль запрещённых корней):
    assert {"os", "sys", "json", "random", "datetime", "subprocess",
            "historical_engine", "runtime_test_blocks"} \
        <= _FORBIDDEN_IMPORT_ROOTS
    # действующее правило на всех ШЕСТИ реальных файлах — проходит:
    for name, source_text in _package_sources().items():
        _assert_no_forbidden_imports(name, ast.parse(source_text))
    # посторонние импорты ТЕМ ЖЕ правилом отвергаются:
    for root in ("json", "random", "historical_engine",
                 "runtime_test_blocks"):
        with pytest.raises(AssertionError):
            _assert_no_forbidden_imports(
                "bar_range.py", ast.parse(f"import {root}\n"))


def test_hep1_19_production_executor_declarations_frozen_instances():
    """HE-P3-A1 §4.4 + HE-P5 §7 + HE-P7 §7.5 + HE-P9 §3.2 (+§3.3):
    декларации production-исполнителей разрешены ИМЕННОСТНО
    (BAR_RANGE_EXECUTOR — только в bar_range.py; CANDLE_BODY_EXECUTOR —
    только в candle_body.py; VOLUME_VALUE_EXECUTOR — только в
    volume_value.py; CANDLE_DIRECTION_EXECUTOR — только в
    candle_direction.py) и каждая — НЕИЗМЕНЯЕМЫЙ BlockExecutor (frozen
    dataclass), а не реестр и не изменяемый контейнер."""
    # именностные наборы зафиксированы ТОЧНО:
    assert _APPROVED_MODULE_DECLARATIONS == {
        "__init__.py": frozenset({"__all__"}),
        "registration.py": frozenset({"__all__"}),
        "bar_range.py": frozenset({"__all__", "BAR_RANGE_EXECUTOR"}),
        "candle_body.py": frozenset({"__all__", "CANDLE_BODY_EXECUTOR"}),
        "volume_value.py": frozenset({"__all__",
                                      "VOLUME_VALUE_EXECUTOR"}),
        "candle_direction.py": frozenset(
            {"__all__", "CANDLE_DIRECTION_EXECUTOR"}),
    }
    # реальные исходники executor-модулей проходят действующее правило:
    sources = _package_sources()
    _assert_module_level_declarations(
        "bar_range.py", ast.parse(sources["bar_range.py"]))
    _assert_module_level_declarations(
        "candle_body.py", ast.parse(sources["candle_body.py"]))
    _assert_module_level_declarations(
        "volume_value.py", ast.parse(sources["volume_value.py"]))
    _assert_module_level_declarations(
        "candle_direction.py", ast.parse(sources["candle_direction.py"]))
    # runtime: импортированные экземпляры — BlockExecutor (frozen):
    for executor, expected_id in (
            (BAR_RANGE_EXECUTOR, "bar_range"),
            (CANDLE_BODY_EXECUTOR, "candle_body"),
            (VOLUME_VALUE_EXECUTOR, "volume_value"),
            (CANDLE_DIRECTION_EXECUTOR, "candle_direction")):
        assert isinstance(executor, BlockExecutor)
        assert not isinstance(executor,
                              (dict, list, set, BlockRegistry,
                               ExecutiveBlockRegistry))
        with pytest.raises(dataclasses.FrozenInstanceError):
            executor.block_id = "tampered"
        assert executor.block_id == expected_id


def test_hep1_20_unexpected_module_level_declaration_still_rejected():
    """HE-P3-A1 §4.5 + HE-P5 §7 + HE-P7 §7.5 + HE-P9 §3.4: посторонняя
    декларация уровня модуля в ЛЮБОМ из шести файлов отвергается
    действующим правилом; именностное разрешение не допускает ни новых
    глобалов в executor-модулях, ни «перетекания» разрешённых
    деклараций в файлы обвязки, ни подмены executor'а контейнером/
    реестром (AnnAssign покрывается тем же правилом)."""
    cases = (
        ("__init__.py", "CACHE = {}\n"),
        ("__init__.py", "STATE: dict = {}\n"),
        ("registration.py", "REGISTRY = []\n"),
        ("bar_range.py", "THRESHOLD = 0.5\n"),
        ("bar_range.py", "SECOND_EXECUTOR = None\n"),
        ("bar_range.py", "BAR_RANGE_EXECUTOR = {}\n"),
        ("bar_range.py", "BAR_RANGE_EXECUTOR = BlockRegistry()\n"),
        ("candle_body.py", "THRESHOLD = 0.5\n"),
        ("candle_body.py", "SECOND_EXECUTOR = None\n"),
        ("candle_body.py", "CANDLE_BODY_EXECUTOR = {}\n"),
        ("candle_body.py", "CANDLE_BODY_EXECUTOR = BlockRegistry()\n"),
        ("candle_body.py", "BAR_RANGE_EXECUTOR = None\n"),
        ("volume_value.py", "THRESHOLD = 0.5\n"),
        ("volume_value.py", "SECOND_EXECUTOR = None\n"),
        ("volume_value.py", "VOLUME_VALUE_EXECUTOR = {}\n"),
        ("volume_value.py", "VOLUME_VALUE_EXECUTOR = BlockRegistry()\n"),
        ("volume_value.py", "BAR_RANGE_EXECUTOR = None\n"),
        ("volume_value.py", "CANDLE_BODY_EXECUTOR = None\n"),
        ("volume_value.py", "CANDLE_DIRECTION_EXECUTOR = None\n"),
        ("registration.py", "VOLUME_VALUE_EXECUTOR = None\n"),
        ("registration.py", "CANDLE_DIRECTION_EXECUTOR = None\n"),
        ("candle_direction.py", "THRESHOLD = 0.5\n"),
        ("candle_direction.py", "SECOND_EXECUTOR = None\n"),
        ("candle_direction.py", "CANDLE_DIRECTION_EXECUTOR = {}\n"),
        ("candle_direction.py",
         "CANDLE_DIRECTION_EXECUTOR = BlockRegistry()\n"),
        ("candle_direction.py", "BAR_RANGE_EXECUTOR = None\n"),
        ("candle_direction.py", "CANDLE_BODY_EXECUTOR = None\n"),
        ("candle_direction.py", "VOLUME_VALUE_EXECUTOR = None\n"),
    )
    for name, extra in cases:
        with pytest.raises(AssertionError):
            _assert_module_level_declarations(name, ast.parse(extra))


def test_hep1_21_unexpected_extra_python_module_still_rejected():
    """HE-P3-A1 §4.6 + HE-P5 §7 + HE-P7 §7.5 + HE-P9 §3.4: ЛЮБОЙ лишний
    (седьмой) python-модуль production-пакета отвергается точной
    инвентаризацией _assert_package_inventory — как и удаление
    утверждённого файла; инвентаризация применяется и к фактическому
    листингу каталога (через _package_sources); шестой утверждённый
    файл candle_direction.py НЕ расширяет инвентаризацию до wildcard."""
    approved = {"__init__.py": "", "registration.py": "",
                "bar_range.py": "", "candle_body.py": "",
                "volume_value.py": "", "candle_direction.py": ""}
    _assert_package_inventory(approved)  # ровно утверждённые шесть — ок
    with pytest.raises(AssertionError):
        _assert_package_inventory({**approved, "helper_utils.py": ""})
    with pytest.raises(AssertionError):
        _assert_package_inventory({**approved, "bar_range_v2.py": ""})
    with pytest.raises(AssertionError):
        _assert_package_inventory({**approved,
                                   "candle_body_helper.py": ""})
    with pytest.raises(AssertionError):
        _assert_package_inventory({**approved,
                                   "volume_value_helper.py": ""})
    with pytest.raises(AssertionError):
        _assert_package_inventory({**approved,
                                   "volume_value_v2.py": ""})
    with pytest.raises(AssertionError):
        _assert_package_inventory({**approved,
                                   "candle_direction_helper.py": ""})
    with pytest.raises(AssertionError):
        _assert_package_inventory({**approved,
                                   "candle_direction_v2.py": ""})
    # удаление утверждённого файла — тоже отказ:
    with pytest.raises(AssertionError):
        _assert_package_inventory({"__init__.py": "",
                                   "registration.py": "",
                                   "bar_range.py": ""})
    with pytest.raises(AssertionError):
        _assert_package_inventory({"__init__.py": "",
                                   "registration.py": "",
                                   "bar_range.py": "",
                                   "candle_body.py": ""})
    with pytest.raises(AssertionError):
        _assert_package_inventory({"__init__.py": "",
                                   "registration.py": "",
                                   "bar_range.py": "",
                                   "candle_body.py": "",
                                   "volume_value.py": ""})
