# exit_contracts/tests/test_import_boundaries.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE B. Общая матрица
# (ТЗ §12.6): version gates; error hierarchy; canonical hash; deep
# immutability; JSON serialization; deterministic round-trip; import
# surface; AST allowlist; acyclicity. [NEW-UNIT]
#
# AST-границы импорта (спецификация §15.2/§15.4; ТЗ §11): пакет
# exit_contracts — самостоятельный нижний контрактный слой. Разрешены
# ТОЛЬКО: stdlib, собственные подмодули пакета, H.2 validators
# (canonical/immutability). Запрещены: decision_engine, decision_stream,
# signal_interpretation, risk_gate, virtual_position, virtual_execution,
# audit_ledger, execution_audit_glue, runtime_orchestration,
# historical_engine, strategy_runtime, broker/network namespaces,
# candidate/*, Samsung_V4_STAGE_H3, durable_persistence, verification —
# и ЛЮБОЙ другой модуль вне allowlist (allowlist-подход, не blacklist).
#
# ВАЖНО (§16.3): существующий HE-P15 AST harness НЕ расширяется
# (protected file); проверка — package-internal (рекомендованный
# вариант (a) спецификации).
#
# CORRECTION 01 (Stage C — актуализация границы после ратификации
# Stage C): тест был написан на Stage B, когда provider facades ещё не
# существовали; после легитимного добавления Stage C (§16.2 row C:
# subpackage exit_contracts/providers/ + glue-пакет exit_glue/)
# проверки-отсутствия этих компонентов стали регрессионным блокером.
# CORRECTION 01 заменяет ТОЛЬКО их на проверки архитектурных границ
# Stage C (test_stage_c_*: AST-allowlist провайдера и glue, отсутствие
# обратных зависимостей, кросс-пакетная ацикличность, рантайм-направление
# в чистом интерпретаторе). ВСЕ Stage B ограничения сохранены: корневой
# export surface, AST-allowlist, направления зависимостей, ацикличность,
# запрет обхода public API и доступа к внутренним VPM механизмам.
# Production-код Stage B и Stage C не менялся (byte-identical).

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys

import pytest

import exit_contracts as package
from exit_contracts.exit_result import EvaluationStatus, TradingOutcome

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
_PACKAGE_DIR = os.path.join(_REPO_ROOT, "exit_contracts")

# Восемь production-модулей Stage B (allowlist ТЗ §3; спецификация
# §16.2 row B).
PRODUCTION_MODULES = [
    "__init__",
    "versioning",
    "errors",
    "position_context",
    "historical_context",
    "state_document",
    "exit_result",
    "exit_result_adapter",
]

# Разрешённые stdlib-модули (фактический allowlist производственных
# импортов Stage B). CORRECTION 01 (A): добавлен "types" —
# MappingProxyType (неизменяемая оболочка защитной копии таблицы
# MappingRules; fail-closed OD-2). Спецификация §16.2 (row B) разрешает
# адаптеру stdlib; запрещённые корни/подстроки ниже НЕ изменены.
ALLOWED_STDLIB = {
    "__future__", "enum", "math", "dataclasses", "typing", "datetime",
    "types",
}

# Разрешённые H.2-примитивы (только canonical/immutability; §6.1.5).
ALLOWED_H2 = {
    "validators",              # from validators import ...
    "validators.canonical",    # from validators.canonical import ...
    "validators.immutability", # from validators.immutability import ...
}

# Запрещённые пакеты (спецификация §15.4; ТЗ §11) — проверка явно,
# поверх allowlist-подхода (defense in depth; каждое имя должно быть
# ОТРИЦАТЕЛЬНО проверено тестом).
FORBIDDEN_IMPORT_ROOTS = {
    "decision_engine", "decision_stream", "signal_interpretation",
    "risk_gate", "virtual_position", "virtual_execution", "audit_ledger",
    "execution_audit_glue", "runtime_orchestration", "historical_engine",
    "strategy_runtime", "candidate", "durable_persistence", "verification",
    "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED",
    "Samsung_V4_STAGE_H3",
    "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.strategy_definitions",
    "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.block_registry",
    "exit_glue", "exit_blocks",
}
FORBIDDEN_SUBSTRINGS = ("broker", "network", "socket", "requests",
                        "urllib", "http", "ftplib", "telnetlib",
                        "subprocess", "ctypes")


def _production_source(module_name: str) -> str:
    path = os.path.join(_PACKAGE_DIR, f"{module_name}.py")
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def _collect_imports(source: str, filename: str):
    """(absolute_modules, relative_targets) из AST произвольного
    исходника: Import/ImportFrom узлы без skip-фильтров. CORRECTION 01
    (Stage C): обобщение парсера для сканирования Stage C файлов;
    поведение для Stage B модулей не изменено."""
    tree = ast.parse(source, filename=filename)
    absolute = set()
    relative_targets = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                absolute.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0:
                if node.module:
                    absolute.add(node.module)
            else:
                relative_targets.add(node.module or "")
    return absolute, relative_targets


def _module_imports(module_name: str):
    """(absolute_modules, relative_targets) из AST производственного
    модуля: Import/ImportFrom узлы без skip-фильтров."""
    return _collect_imports(
        _production_source(module_name),
        filename=f"exit_contracts/{module_name}.py")


# --- AST import allowlist ------------------------------------------------------

@pytest.mark.parametrize("module_name", PRODUCTION_MODULES)
def test_ast_import_allowlist(module_name):
    absolute, relative = _module_imports(module_name)
    # Относительные импорты: только уровень 1 (внутри пакета);
    # escape-относительные пути (level >= 2) запрещены.
    tree = ast.parse(_production_source(module_name))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level >= 1:
            assert node.level <= 1, \
                (f"{module_name}: относительный импорт level="
                 f"{node.level} выходит за границы пакета")
            assert (node.module or "") in {
                "errors", "versioning", "position_context",
                "historical_context", "state_document", "exit_result",
                "exit_result_adapter"}, \
                (f"{module_name}: относительный импорт "
                 f"{node.module!r} вне allowlist пакета")
    # Абсолютные импорты: stdlib-allowlist, H.2-allowlist, собственный
    # пакет. Всё остальное запрещено (allowlist-подход).
    allowed_absolute = ALLOWED_STDLIB | ALLOWED_H2
    foreign = sorted(
        name for name in absolute
        if name.split(".")[0] not in
        {root.split(".")[0] for root in allowed_absolute})
    assert not foreign, (
        f"exit_contracts/{module_name}.py: импорты вне allowlist "
        f"(спецификация §15.2/§15.4, ТЗ §11): {foreign}")


@pytest.mark.parametrize("module_name", PRODUCTION_MODULES)
def test_ast_no_forbidden_roots(module_name):
    # Проверка запрещённых корней выполняется ПО ИМПОРТАМ (AST), а не
    # по подстрокам исходника: комментарии-документация, упоминающие
    # запрещённые namespace'ы (§15.4), не являются импортами.
    absolute, _ = _module_imports(module_name)
    roots = {name.split(".")[0] for name in absolute}
    violated = sorted(roots & FORBIDDEN_IMPORT_ROOTS)
    assert not violated, (
        f"exit_contracts/{module_name}.py: запрещённые импорты "
        f"(§15.4): {violated}")


def test_ast_no_broker_network_import_tokens():
    # I-17 (спецификация §19): никаких broker/network доступов.
    for module_name in PRODUCTION_MODULES:
        absolute, _ = _module_imports(module_name)
        for name in absolute:
            lowered = name.lower()
            for token in ("broker", "network", "socket", "urllib",
                          "http", "requests", "grpc", "websocket"):
                assert token not in lowered, (
                    f"{module_name}: запрещённый import {name!r}")


def test_ast_no_execution_paths():
    # Gate 6/Safety: в Stage B нет создания ордеров/fills/execution;
    # ни один модуль не трогает execution-границы и VPM-запись.
    for module_name in PRODUCTION_MODULES:
        source = _production_source(module_name)
        assert "EXECUTION_DISABLED" not in source, \
            f"{module_name}: не должен трогать execution-границы"
        assert "execution_enabled" not in source.lower(), \
            f"{module_name}: не должен содержать execution-переключателей"
        assert "VirtualExecutionEngine" not in source
        assert "VirtualPositionManager" not in source
        assert ".apply(" not in source, \
            f"{module_name}: вызов apply() (запись VPM) запрещён"


# --- acyclicity (§15.3) ----------------------------------------------------------

def _package_dependency_graph():
    graph = {name: set() for name in PRODUCTION_MODULES}
    for module_name in PRODUCTION_MODULES:
        _, relative = _module_imports(module_name)
        for target in relative:
            if target in graph:
                graph[module_name].add(target)
        # Абсолютные self-package импорты (exit_contracts.x) тоже рёбра.
        absolute, _ = _module_imports(module_name)
        for name in absolute:
            parts = name.split(".")
            if parts[0] == "exit_contracts" and len(parts) > 1 and \
                    parts[1] in graph:
                graph[module_name].add(parts[1])
    return graph


def _has_cycles(graph):
    WHITE, GREY, BLACK = 0, 1, 2
    color = {node: WHITE for node in graph}

    def visit(node, stack):
        color[node] = GREY
        for target in graph[node]:
            if color[target] == GREY:
                return stack + [node, target]
            if color[target] == WHITE:
                found = visit(target, stack + [node])
                if found:
                    return found
        color[node] = BLACK
        return None

    for node in graph:
        if color[node] == WHITE:
            cycle = visit(node, [])
            if cycle:
                return cycle
    return None


def test_dependency_graph_acyclic():
    graph = _package_dependency_graph()
    cycle = _has_cycles(graph)
    assert cycle is None, f"обнаружен цикл импортов: {cycle}"


def test_dependency_direction_layered():
    graph = _package_dependency_graph()
    # Базовый слой не зависит от верхних (§15.3: errors/versioning <-
    # envelopes <- adapter <- __init__).
    assert graph["errors"] == set(), "errors.py — база, импортов нет"
    assert graph["versioning"] == {"errors"}
    assert graph["exit_result_adapter"] <= {
        "errors", "versioning", "exit_result"}
    assert graph["state_document"] <= {"errors", "versioning"}
    assert graph["position_context"] <= {"errors", "versioning"}
    assert graph["historical_context"] <= {"errors", "versioning"}
    assert graph["exit_result"] <= {"errors", "versioning"}
    # Никакой «обратной» зависимости: ни один модуль не импортирует
    # __init__ (агрегирующий верх) — направление строго вниз.
    assert set() == {node for node, targets in graph.items()
                     if "__init__" in targets}


# --- import surface (§15.2 row 1) ----------------------------------------------

def test_import_surface_pinned():
    # __all__ — единственная контрактная поверхность; каждый элемент
    # разрешается, нет дубликатов.
    assert len(package.__all__) == len(set(package.__all__))
    for name in package.__all__:
        assert hasattr(package, name), name


def test_import_surface_no_provider_facades():
    # CORRECTION 01 (Stage C): фасады провайдера НЕ поднимаются в
    # корневой export surface Stage B (§15.2 row 1) — контракт сохранён
    # без изменений. Устаревшие проверки-отсутствия `providers/` и
    # `exit_glue/` (Stage B-эра, до ратификации §16.2 row C) заменены
    # проверками архитектурных границ Stage C (test_stage_c_* ниже).
    forbidden_exports = {"PositionContextProvider", "ProviderStatus",
                         "PositionContextResult",
                         "VirtualPositionReadFacade",
                         "HistoricalContextProvider", "BarWindowSource",
                         "HistoricalContextResult"}
    leaked = forbidden_exports & set(dir(package))
    assert not leaked, f"provider-фасады просочились в Stage B: {leaked}"
    # Корневой __all__ — контрактная поверхность; фасады запрещены и в нём.
    leaked_all = forbidden_exports & set(package.__all__)
    assert not leaked_all, (
        f"provider-фасады просочились в __all__ Stage B: {leaked_all}")


def test_import_surface_no_stray_package_files():
    # В пакете ровно восемь production-модулей + tests/ (allowlist ТЗ §3).
    # CORRECTION 01 (Stage C): дополнительно присутствует ратифицированный
    # subpackage providers/ (§16.2 row C) — он НЕ является корневым
    # production-модулем; его границы проверяют test_stage_c_* тесты ниже.
    entries = sorted(os.listdir(_PACKAGE_DIR))
    production = sorted(f"{name}.py" for name in PRODUCTION_MODULES)
    assert [e for e in entries if e.endswith(".py")] == production, \
        f"лишние файлы пакета: {entries}"
    assert "tests" in entries
    # tests/ не содержит __init__.py (конвенция pytest-пакетов репозитория;
    # матрица запускается как package-internal suite).
    assert not os.path.exists(
        os.path.join(_PACKAGE_DIR, "tests", "__init__.py"))


# --- Stage C границы (CORRECTION 01: актуализация после Stage C) ----------------

# Ратифицированные компоненты Stage C (спецификация §16.2 row C; отчёт
# HE_P16_STAGE_C_POSITION_CONTEXT_PROVIDER): subpackage providers/ внутри
# exit_contracts и glue-пакет exit_glue/ на корне репозитория.
# Сканируемые производственные файлы Stage C (fixed registry):
_STAGE_C_FILES = {
    "providers.__init__":
        os.path.join(_PACKAGE_DIR, "providers", "__init__.py"),
    "providers.position_context_provider":
        os.path.join(_PACKAGE_DIR, "providers",
                     "position_context_provider.py"),
    "exit_glue.__init__":
        os.path.join(_REPO_ROOT, "exit_glue", "__init__.py"),
    "exit_glue.position_context_wiring":
        os.path.join(_REPO_ROOT, "exit_glue", "position_context_wiring.py"),
}

_STAGE_C_PROVIDER_NODES = ("providers.__init__",
                           "providers.position_context_provider")
_STAGE_C_GLUE_NODES = ("exit_glue.__init__",
                       "exit_glue.position_context_wiring")

# AST-allowlist Stage C (root-level; тот же allowlist-подход, что и для
# Stage B выше):
#   roots                    — разрешённые корни абсолютных импортов;
#   relative                 — разрешённые относительные цели (providers);
#   exit_contracts_targets   — разрешённые цели exit_contracts.*;
#   virtual_position_allowed — разрешённые импорты virtual_position.*
#     (провайдер: ЗАПРЕЩЕНЫ вовсе — реконсиляция §8.3, источник данных
#     абстрагирован фасадом; wiring: только публичный КОРЕНЬ пакета,
#     без обхода к приватным механизмам VPM).
# Всё вне allowlist запрещено; forbidden-корни §15.4 и I-17-токены
# проверяются поверх allowlist (defense in depth).
_STAGE_C_ALLOWLIST = {
    "providers.__init__": {
        "roots": set(),
        "relative": {"position_context_provider"},
        "exit_contracts_targets": set(),
        "virtual_position_allowed": set(),
    },
    # Провайдер зависит ТОЛЬКО от stdlib и Stage B контракта
    # position_context; virtual_position НЕ импортируется вовсе;
    # exit_glue НЕ импортируется (направление glue -> provider).
    "providers.position_context_provider": {
        "roots": {"__future__", "abc", "enum", "dataclasses", "typing",
                  "exit_contracts"},
        "relative": set(),
        "exit_contracts_targets": {"exit_contracts.position_context"},
        "virtual_position_allowed": set(),
    },
    # Ленивая поверхность glue (PEP 562): пакетный __init__ без импортов
    # подмодулей; importlib — внутри module __getattr__.
    "exit_glue.__init__": {
        "roots": {"typing", "importlib"},
        "relative": set(),
        "exit_contracts_targets": set(),
        "virtual_position_allowed": set(),
    },
    # Wiring: stdlib + контракт Stage B + provider + ПАКЕТНЫЙ публичный
    # корень virtual_position (PositionView/PositionInputError).
    "exit_glue.position_context_wiring": {
        "roots": {"__future__", "dataclasses", "typing", "exit_contracts",
                  "virtual_position"},
        "relative": set(),
        "exit_contracts_targets": {
            "exit_contracts.position_context",
            "exit_contracts.providers.position_context_provider",
        },
        "virtual_position_allowed": {"virtual_position"},
    },
}


def _read_stage_c_source(qualified: str) -> str:
    path = _STAGE_C_FILES[qualified]
    assert os.path.isfile(path), (
        f"{qualified}: ратифицированный файл Stage C отсутствует "
        f"(регрессия Stage C): {path}")
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def _assert_stage_c_import_allowlist(qualified: str):
    """AST-allowlist одного Stage C файла; возвращает (absolute,
    relative) для переиспользования графовым тестом."""
    source = _read_stage_c_source(qualified)
    absolute, relative = _collect_imports(source, filename=qualified)
    rules = _STAGE_C_ALLOWLIST[qualified]
    roots = {name.split(".")[0] for name in absolute}
    # Запрещённые корни и broker/network-токены (defense in depth).
    # Нюанс Stage C: FORBIDDEN_IMPORT_ROOTS — граница Stage B; корень,
    # явно разрешённый allowlist'ом ЭТОГО Stage C файла (например
    # публичный корень virtual_position в wiring), нарушением не является.
    violated = sorted((roots & FORBIDDEN_IMPORT_ROOTS) - rules["roots"])
    assert not violated, (
        f"{qualified}: запрещённые импорты (§15.4): {violated}")
    for name in absolute:
        lowered = name.lower()
        for token in ("broker", "network", "socket", "urllib", "http",
                      "requests", "grpc", "websocket"):
            assert token not in lowered, (
                f"{qualified}: запрещённый import {name!r} (I-17)")
    # Root-level allowlist: всё остальное запрещено.
    extra = sorted(roots - rules["roots"])
    assert not extra, (
        f"{qualified}: импорты вне Stage C allowlist (§15.2/§15.4): {extra}")
    # Цели exit_contracts.*: только разрешённый контрактный поднабор.
    contracts_used = {name for name in absolute
                      if name.split(".")[0] == "exit_contracts"}
    unexpected = sorted(contracts_used - rules["exit_contracts_targets"])
    assert not unexpected, (
        f"{qualified}: импорты exit_contracts.* вне allowlist: {unexpected}")
    # Относительные импорты: только внутри собственного namespace.
    if qualified.startswith("providers."):
        escape = sorted(relative - rules["relative"])
        assert not escape, (
            f"{qualified}: относительные импорты вне allowlist: {escape}")
    else:
        assert not relative, (
            f"{qualified}: относительные импорты запрещены: "
            f"{sorted(relative)}")
    # VPM public API discipline: virtual_position.* — только в пределах
    # разрешённого поднабора (обход к приватным механизмам запрещён).
    vp_used = {name for name in absolute
               if name.split(".")[0] == "virtual_position"}
    forbidden_vp = sorted(vp_used - rules["virtual_position_allowed"])
    assert not forbidden_vp, (
        f"{qualified}: импорты virtual_position.* вне публичного корня "
        f"пакета (обход public API VPM запрещён): {forbidden_vp}")
    return absolute, relative


def test_stage_c_provider_package_import_boundary():
    # CORRECTION 01 (Stage C): provider package существует и импортируется
    # допустимым способом (§15.2 row C). Замена устаревшей проверки-
    # отсутствия `providers/` на проверку архитектурных границ.
    assert os.path.isdir(os.path.join(_PACKAGE_DIR, "providers")), (
        "exit_contracts/providers/ — ратифицированный компонент Stage C "
        "(§16.2 row C); отсутствие — регрессия Stage C")
    import exit_contracts.providers as providers
    # Публичная поверхность provider package: уникальна и разрешается
    # (прецедент test_import_surface_pinned для Stage B).
    assert len(providers.__all__) == len(set(providers.__all__))
    for name in providers.__all__:
        assert hasattr(providers, name), name
    # Stage D не протаскивается через Stage C (ТЗ §19: никаких
    # placeholder-модулей Stage D/E).
    stage_d_leak = sorted({"HistoricalContextProvider", "BarWindowSource",
                           "HistoricalContextResult"}
                          & set(providers.__all__))
    assert not stage_d_leak, (
        f"фасады Stage D просочились в Stage C provider surface: "
        f"{stage_d_leak}")
    # AST-allowlist обоих файлов провайдера.
    for qualified in _STAGE_C_PROVIDER_NODES:
        _assert_stage_c_import_allowlist(qualified)


def test_stage_c_exit_glue_no_reverse_dependency():
    # CORRECTION 01 (Stage C): направление единственное —
    # exit_glue -> exit_contracts (§15.3). Обратные рёбра запрещены:
    #   (1) Stage B production-модули не импортируют exit_glue и
    #       exit_contracts.providers (явная defense in depth поверх
    #       allowlist-тестов выше; "exit_glue" в FORBIDDEN_IMPORT_ROOTS
    #       сохранён без изменений);
    #   (2) провайдер не импортирует exit_glue (иначе цикл
    #       glue -> provider -> glue);
    #   (3) glue-файлы соблюдают собственный AST-allowlist.
    for module_name in PRODUCTION_MODULES:
        absolute, relative = _module_imports(module_name)
        reverse = sorted(
            name for name in absolute
            if name == "exit_glue" or name.startswith("exit_glue.")
            or name == "exit_contracts.providers"
            or name.startswith("exit_contracts.providers."))
        assert not reverse, (
            f"{module_name}: обратная зависимость Stage B -> Stage C "
            f"запрещена (§15.3): {reverse}")
        assert not any(target.split(".")[0] == "providers"
                       for target in relative), (
            f"{module_name}: относительный импорт в providers/ запрещён")
    for qualified in _STAGE_C_PROVIDER_NODES:
        absolute, _ = _collect_imports(_read_stage_c_source(qualified),
                                       filename=qualified)
        reverse = sorted(
            name for name in absolute
            if name == "exit_glue" or name.startswith("exit_glue."))
        assert not reverse, (
            f"{qualified}: провайдер не может зависеть от exit_glue "
            f"(цикл glue -> provider -> glue): {reverse}")
    for qualified in _STAGE_C_GLUE_NODES:
        _assert_stage_c_import_allowlist(qualified)


def test_stage_c_cross_package_dependency_graph_acyclic():
    # CORRECTION 01 (Stage C): кросс-пакетный граф Stage B + provider +
    # glue ацикличен; слоистые направления §15.3 сохранены: Stage B —
    # нижний слой (не зависит от Stage C), provider — средний, glue —
    # верхний. Внешние корни (stdlib, validators, virtual_position) вне
    # графа; рёбра — относительные импорты и exit_contracts.*.
    graph = {name: set() for name in PRODUCTION_MODULES}
    graph.update({name: set() for name in _STAGE_C_FILES})
    # Stage B рёбра (прецедент _package_dependency_graph).
    for module_name in PRODUCTION_MODULES:
        absolute, relative = _module_imports(module_name)
        for target in relative:
            if target in graph:
                graph[module_name].add(target)
        for name in absolute:
            parts = name.split(".")
            if parts[0] == "exit_contracts" and len(parts) > 1 \
                    and parts[1] in graph:
                graph[module_name].add(parts[1])
    # providers.__init__ -> providers.position_context_provider.
    init_absolute, init_relative = _collect_imports(
        _read_stage_c_source("providers.__init__"),
        filename="providers.__init__")
    for target in init_relative:
        node = f"providers.{target}"
        assert node in graph, f"неизвестный относительный импорт: {target}"
        graph["providers.__init__"].add(node)
    # provider -> Stage B контракт.
    provider_absolute, _ = _collect_imports(
        _read_stage_c_source("providers.position_context_provider"),
        filename="providers.position_context_provider")
    for name in provider_absolute:
        parts = name.split(".")
        if parts[0] == "exit_contracts" and len(parts) > 1 \
                and parts[1] != "providers" and parts[1] in graph:
            graph["providers.position_context_provider"].add(parts[1])
    # wiring -> provider + Stage B контракт.
    wiring_absolute, _ = _collect_imports(
        _read_stage_c_source("exit_glue.position_context_wiring"),
        filename="exit_glue.position_context_wiring")
    for name in wiring_absolute:
        parts = name.split(".")
        if parts[0] == "exit_contracts" and len(parts) > 1:
            if parts[1] == "providers":
                node = "providers." + ".".join(parts[2:])
                assert node in graph, (
                    f"неизвестный импорт provider surface: {name}")
                graph["exit_glue.position_context_wiring"].add(node)
            elif parts[1] in graph:
                graph["exit_glue.position_context_wiring"].add(parts[1])
    # Ацикличность кросс-пакетного графа.
    cycle = _has_cycles(graph)
    assert cycle is None, \
        f"обнаружен кросс-пакетный цикл импортов: {cycle}"
    # Слоистые направления: Stage B замкнут в себе; provider не зависит
    # от glue; glue указывает только вниз (provider + Stage B).
    stage_b_nodes = set(PRODUCTION_MODULES)
    provider_nodes = set(_STAGE_C_PROVIDER_NODES)
    glue_nodes = set(_STAGE_C_GLUE_NODES)
    for node in stage_b_nodes:
        assert graph[node] <= stage_b_nodes, (
            f"{node}: Stage B не зависит от Stage C (§15.3): "
            f"{sorted(graph[node] - stage_b_nodes)}")
    for node in provider_nodes:
        assert not (graph[node] & glue_nodes), (
            f"{node}: provider не зависит от glue (§15.3)")
    for node in glue_nodes:
        assert graph[node] <= stage_b_nodes | provider_nodes, (
            f"{node}: glue указывает только на provider/Stage B: "
            f"{sorted(graph[node] - stage_b_nodes - provider_nodes)}")


_RUNTIME_BOUNDARY_PROBE_TEMPLATE = '''
# CORRECTION 01 (Stage C): рантайм-пруф направления зависимостей в
# ЧИСТОМ интерпретаторе (без pytest / sys.modules загрязнения).
import os
import sys

repo_root = __REPO_ROOT__
h2_root = os.path.join(
    repo_root, "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED")
sys.path.insert(0, repo_root)
sys.path.insert(0, h2_root)

FORBIDDEN = {"PositionContextProvider", "ProviderStatus",
             "PositionContextResult", "VirtualPositionReadFacade",
             "HistoricalContextProvider", "BarWindowSource",
             "HistoricalContextResult"}

# (1) Stage B отдельно: glue и providers НЕ загружаются автоматически.
import exit_contracts
assert "exit_glue" not in sys.modules
assert "exit_contracts.providers" not in sys.modules
assert not (FORBIDDEN & set(dir(exit_contracts)))

# (2) Провайдер импортируется ТОЛЬКО явно; glue по-прежнему не загружен.
import exit_contracts.providers
assert "exit_glue" not in sys.modules
assert hasattr(exit_contracts.providers, "PositionContextProvider")
assert not (FORBIDDEN & set(dir(exit_contracts)))

# (3) Полная цепочка Stage C через ленивую поверхность glue; корневой
#     namespace Stage B не мутирует (фасады не поднимаются в корень).
import exit_glue
assert exit_glue.PositionContextWiring.__name__ == "PositionContextWiring"
assert not (FORBIDDEN & set(dir(exit_contracts)))
assert not hasattr(exit_contracts, "exit_glue")

# (4) Обратный порядок загрузки: кросс-пакетных циклов нет.
for _name in ("exit_contracts", "exit_contracts.providers", "exit_glue",
              "exit_glue.position_context_wiring",
              "exit_contracts.providers.position_context_provider"):
    del sys.modules[_name]
import exit_glue
import exit_contracts
import exit_glue.position_context_wiring
import exit_contracts.providers
print("STAGE_C_RUNTIME_BOUNDARY_OK")
'''


def test_stage_c_runtime_fresh_import_direction():
    # CORRECTION 01 (Stage C): рантайм-подтверждение границ в чистом
    # интерпретаторе (subprocess): автоматических загрузок glue нет,
    # фасады не просачиваются в корень, порядок загрузки произвольный.
    code = _RUNTIME_BOUNDARY_PROBE_TEMPLATE.replace(
        "__REPO_ROOT__", repr(_REPO_ROOT))
    result = subprocess.run(
        [sys.executable, "-B", "-c", code],
        capture_output=True, text=True, timeout=180,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    assert result.returncode == 0, (
        "рантайм-границы Stage C нарушены (чистый интерпретатор)\n"
        f"stdout (tail): {result.stdout[-2000:]}\n"
        f"stderr (tail): {result.stderr[-2000:]}")
    assert "STAGE_C_RUNTIME_BOUNDARY_OK" in result.stdout


# --- version gates / error hierarchy / общие инварианты ----------------------------

def test_version_constants_pinned():
    from exit_contracts.versioning import (
        EXIT_RESULT_V1, HISTORICAL_CONTEXT_V1, MAPPING_TABLE_VERSION_UNRATIFIED,
        POSITION_CONTEXT_V1, SUPPORTED_EXIT_RESULT_VERSIONS,
        SUPPORTED_HISTORICAL_CONTEXT_VERSIONS, SUPPORTED_MAPPING_TABLE_VERSIONS,
        SUPPORTED_POSITION_CONTEXT_VERSIONS,
    )
    assert POSITION_CONTEXT_V1 == "position_context_v1"
    assert HISTORICAL_CONTEXT_V1 == "historical_context_v1"
    assert EXIT_RESULT_V1 == "exit_result_v1"
    assert MAPPING_TABLE_VERSION_UNRATIFIED == "exit_bool_mapping_v0_empty"
    assert SUPPORTED_POSITION_CONTEXT_VERSIONS == frozenset(
        {"position_context_v1"})
    assert SUPPORTED_HISTORICAL_CONTEXT_VERSIONS == frozenset(
        {"historical_context_v1"})
    assert SUPPORTED_EXIT_RESULT_VERSIONS == frozenset({"exit_result_v1"})
    assert SUPPORTED_MAPPING_TABLE_VERSIONS == frozenset(
        {"exit_bool_mapping_v0_empty"})


def test_error_hierarchy_stable():
    from exit_contracts.errors import (
        ErrorCategory, ExitContractError, ExitContractIndeterminateError,
        ExitContractOwnerBlockedError,
        HistoricalContextError, HistoricalContextInsufficientError,
        HistoricalContextInvalidError, HistoricalContextLookaheadError,
        PositionContextError, PositionContextInvalidError,
        PositionContextStaleError, StateDocumentError,
        StateDocumentIdentityError, StateDocumentInvalidError,
        StateDocumentVersionError, ExitResultAdapterError,
        ExitResultError, ExitResultInvalidError,
    )
    assert issubclass(ExitContractError, Exception)
    assert issubclass(ExitContractIndeterminateError, ExitContractError)
    assert issubclass(ExitContractOwnerBlockedError, ExitContractError)
    for cls in (PositionContextError, HistoricalContextError,
                StateDocumentError, ExitResultError):
        assert issubclass(cls, ExitContractError)
    assert issubclass(PositionContextInvalidError, PositionContextError)
    assert issubclass(PositionContextStaleError, PositionContextError)
    assert issubclass(HistoricalContextLookaheadError,
                      HistoricalContextError)
    assert issubclass(HistoricalContextInvalidError,
                      HistoricalContextError)
    assert issubclass(HistoricalContextInsufficientError,
                      HistoricalContextError)
    assert issubclass(StateDocumentVersionError, StateDocumentError)
    assert issubclass(StateDocumentIdentityError, StateDocumentError)
    assert issubclass(StateDocumentInvalidError, StateDocumentError)
    assert issubclass(ExitResultInvalidError, ExitResultError)
    assert issubclass(ExitResultAdapterError, ExitContractError)
    # ATD-7 категории.
    assert ExitContractError.CATEGORY is ErrorCategory.TECHNICAL
    assert ExitContractIndeterminateError.CATEGORY is \
        ErrorCategory.DATA_INSUFFICIENT
    assert ExitContractOwnerBlockedError.CATEGORY is \
        ErrorCategory.SEMANTIC_OWNER
    assert ErrorCategory.TECHNICAL.value == "TECHNICAL"
    assert ErrorCategory.DATA_INSUFFICIENT.value == "DATA_INSUFFICIENT"
    assert ErrorCategory.SEMANTIC_OWNER.value == "SEMANTIC_OWNER"


def test_error_messages_carry_context():
    # ТЗ §9(5): сообщения содержат контракт/поле/причину; идентификатор
    # блока — когда известен (versioning gate).
    from exit_contracts.versioning import require_supported_version
    from exit_contracts.versioning import UnsupportedVersionError
    with pytest.raises(UnsupportedVersionError) as exc_info:
        require_supported_version(
            "weird_v9", frozenset({"known_v1"}), contract="UnitTest",
            field="version_field", block_instance_id="blk-42")
    message = str(exc_info.value)
    assert "UnitTest" in message
    assert "weird_v9" in message
    assert "blk-42" in message


def test_canonical_hash_uses_h2_primitives():
    # ATD-9: хеши считаются примитивом H.2 canonical_sha256 (не своей
    # канонизацией).
    import hashlib
    from validators.canonical import canonical_json, canonical_sha256
    from exit_contracts.exit_result import (
        EvaluationStatus, ExitResultFactory, TradingOutcome)
    import hep16b_fixtures as fx
    result = fx.evaluated_result(TradingOutcome.NO_EXIT, {"a": 1})
    without_hash = {k: v for k, v in result.as_jsonable().items()
                    if k != "exit_result_sha256"}
    manual = hashlib.sha256(
        canonical_json(without_hash).encode("utf-8")).hexdigest()
    assert manual == canonical_sha256(without_hash)
    assert manual == result.exit_result_sha256


def test_deep_immutability_across_envelopes():
    import hep16b_fixtures as fx
    probes = [
        fx.build_open_context(),
        fx.build_flat_context(),
        fx.build_historical_context([fx.bar_record(1)],
                                    bound_event_sequence=5),
        fx.build_state_document({"nested": {"deep": [1, 2]}}),
        fx.evaluated_result(TradingOutcome.NO_EXIT, {"deep": {"a": [1]}}),
    ]
    # Обычное присваивание отклоняется frozen dataclass (все поля).
    for envelope in probes:
        for field_name in vars(envelope):
            with pytest.raises(AttributeError):
                setattr(envelope, field_name, None)
    # Вложенные структуры заморожены (выборочные проверки: FrozenList не
    # имеет методов записи — AttributeError; mappingproxy — TypeError).
    doc = fx.build_state_document({"nested": {"deep": [1, 2]}})
    with pytest.raises((TypeError, AttributeError)):
        doc.payload["nested"]["deep"].append(3)  # type: ignore[attr-defined]
    with pytest.raises(TypeError):
        doc.payload["nested"]["new_key"] = 1  # type: ignore[index]
    result = fx.evaluated_result(TradingOutcome.NO_EXIT,
                                 {"deep": {"a": [1]}})
    with pytest.raises((TypeError, AttributeError)):
        result.payload["deep"]["a"].append(2)  # type: ignore[attr-defined]
    section = fx.build_open_context().position_section
    with pytest.raises(AttributeError):
        setattr(section, "entry_price", 0.0)
    with pytest.raises((TypeError, AttributeError)):
        section.opened_event_anchor["event_id"] = "evil"


def test_json_serialization_all_envelopes():
    import hep16b_fixtures as fx
    envelopes_jsonable = [
        fx.build_open_context().as_jsonable(),
        fx.build_flat_context().as_jsonable(),
        fx.build_historical_context([fx.bar_record(1)],
                                    bound_event_sequence=5).as_jsonable(),
        fx.build_state_document().as_jsonable(),
        fx.evaluated_result(TradingOutcome.NO_EXIT).as_jsonable(),
        fx.not_evaluated_result(EvaluationStatus.NO_POSITION).as_jsonable(),
    ]
    for payload in envelopes_jsonable:
        # Двусторонний JSON round-trip без потерь.
        assert json.loads(json.dumps(payload)) == payload


def test_deterministic_roundtrip_all_envelopes():
    import hep16b_fixtures as fx
    # Повторная сборка из тех же входов даёт идентичные хеши (E-49).
    assert fx.build_open_context().as_jsonable() == \
        fx.build_open_context().as_jsonable()
    assert fx.build_flat_context().as_jsonable() == \
        fx.build_flat_context().as_jsonable()
    bars = [fx.bar_record(1), fx.bar_record(2)]
    assert fx.build_historical_context(bars,
                                       bound_event_sequence=5).as_jsonable() \
        == fx.build_historical_context(bars,
                                       bound_event_sequence=5).as_jsonable()
    assert fx.evaluated_result(TradingOutcome.NO_EXIT).as_jsonable() == \
        fx.evaluated_result(TradingOutcome.NO_EXIT).as_jsonable()


def test_no_hidden_state_and_no_clock():
    # Конверты не несут часов/случайности; самверифицируемые поля —
    # только детерминированные хеши. Проверяем ТОЛЬКО явные маркеры
    # времени/случайности (подстрока "time" легально входит в
    # "runtime_instance_id" — проверяются точные маркеры).
    import hep16b_fixtures as fx
    forbidden_name_markers = ("timestamp", "created_at", "created_on",
                              "random", "uuid", "clock", "datetime",
                              "_now", "nonce")
    for envelope in (fx.build_open_context(),
                     fx.build_flat_context(),
                     fx.build_state_document(),
                     fx.evaluated_result(TradingOutcome.NO_EXIT)):
        for name in vars(envelope):
            lowered = name.lower()
            for marker in forbidden_name_markers:
                assert marker not in lowered, (
                    f"скрытое время/случайность в поле {name!r} "
                    f"{type(envelope).__name__}")
    # Детерминизм сборки: повторные вызовы фабрик дают байт-идентичные
    # представления (без часов/случайности).
    assert fx.build_open_context().as_jsonable() == \
        fx.build_open_context().as_jsonable()
