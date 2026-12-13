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

from __future__ import annotations

import ast
import json
import os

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


def _module_imports(module_name: str):
    """(absolute_modules, relative_targets) из AST производственного
    модуля: Import/ImportFrom узлы без skip-фильтров."""
    tree = ast.parse(_production_source(module_name),
                     filename=f"exit_contracts/{module_name}.py")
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
    # Stage B: provider facades НЕ экспортируются (§15.2 row 1).
    forbidden_exports = {"PositionContextProvider", "ProviderStatus",
                         "PositionContextResult",
                         "VirtualPositionReadFacade",
                         "HistoricalContextProvider", "BarWindowSource",
                         "HistoricalContextResult"}
    leaked = forbidden_exports & set(dir(package))
    assert not leaked, f"provider-фасады просочились в Stage B: {leaked}"
    assert not os.path.isdir(os.path.join(_PACKAGE_DIR, "providers")), \
        "providers/ запрещён в Stage B (§16.2 row B)"
    assert not os.path.isdir(os.path.join(_REPO_ROOT, "exit_glue")), \
        "exit_glue/ запрещён в Stage B"


def test_import_surface_no_stray_package_files():
    # В пакете ровно восемь production-модулей + tests/ (allowlist ТЗ §3).
    entries = sorted(os.listdir(_PACKAGE_DIR))
    production = sorted(f"{name}.py" for name in PRODUCTION_MODULES)
    assert [e for e in entries if e.endswith(".py")] == production, \
        f"лишние файлы пакета: {entries}"
    assert "tests" in entries
    # tests/ не содержит __init__.py (конвенция pytest-пакетов репозитория;
    # матрица запускается как package-internal suite).
    assert not os.path.exists(
        os.path.join(_PACKAGE_DIR, "tests", "__init__.py"))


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
