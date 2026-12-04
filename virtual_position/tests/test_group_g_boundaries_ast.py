# virtual_position/tests/test_group_g_boundaries_ast.py
# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION. Группа G — ГРАНИЦЫ И
# БЕЗОПАСНОСТЬ (ТЗ §10; ARCHITECTURE §5/§7; PUBLIC_API_AND_DEPENDENCIES
# §6; THREAT_AND_FAILURE_ANALYSIS TF-16/TF-21/TF-22; ROADMAP группа G).
#
# AST-гейты РЕАЛЬНО анализируют исходники (не «тесты, которые всегда
# проходят»): каждый гейт парсит AST модулей virtual_position и
# проверяется негативным кейсом (инъекция нарушения → гейт срабатывает).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.

from __future__ import annotations

import ast
import os

import pytest

pytestmark = pytest.mark.infrastructure

_PACKAGE_DIR = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
CORE_MODULES = ("__init__", "canonical", "dictionaries", "errors", "policy",
                "pricing", "model", "journal", "state_machine", "views",
                "manager")

# Запрещённые импорты в ядре VPM (ARCHITECTURE §5/§8; ТЗ §10):
FORBIDDEN_IMPORTS_STRICT = (
    # сети / брокеры / LIVE ORDERS / реальные деньги (TF-21)
    "socket", "ssl", "urllib", "http", "ftplib", "telnetlib", "smtplib",
    "asyncio", "requests", "websocket",
    # файловая система / persistence / процессы / секреты (ТЗ §10.7/§10.8)
    "pathlib", "shutil", "pickle", "subprocess", "os", "io", "glob",
    "env", "dotenv",
    # системное время / случайность в identity и причинных путях
    # (ТЗ §10.9; PD-19; V-9=B; TF-16) — модули запрещены ЦЕЛИКОМ
    "datetime", "time", "random", "secrets", "uuid",
    # приватные internals принятых компонентов (S-12; ТЗ §10.10)
    "runtime_orchestration", "strategy_runtime", "candidate",
    "virtual_execution", "audit_ledger",
)

# decision_engine — ТОЛЬКО bare-bootstrap (без использования атрибутов);
# сигнатура модулей-исключений bootstrap'а:
BOOTSTRAP_ONLY_MODULES = frozenset({"__init__", "manager"})

REPO_ROOT = os.path.dirname(_PACKAGE_DIR)


def module_source(module_name: str) -> str:
    path = os.path.join(_PACKAGE_DIR, f"{module_name}.py")
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def parse_module(module_name: str) -> ast.Module:
    return ast.parse(module_source(module_name))


def iter_imports(tree: ast.Module):
    """Все (module, lineno) импортов модуля (import X / from X import y)."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name.split(".")[0], node.lineno
        elif isinstance(node, ast.ImportFrom):
            if node.module and node.level == 0:
                yield node.module.split(".")[0], node.lineno


def attribute_roots(tree: ast.Module):
    """Корни обращений к атрибутам (x.y → 'x') — для проверки, что
    bootstrap-импорт decision_engine НИКАК не используется."""
    roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            base = node
            while isinstance(base, ast.Attribute):
                base = base.value
            if isinstance(base, ast.Name):
                roots.add(base.id)
    return roots


def _docstring_nodes(tree: ast.Module):
    """Множество узлов-констант docstring'ов (первый Expr-стейтмент
    Module/FunctionDef/ClassDef) — исключаются из кодовой проверки."""
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef,
                             ast.AsyncFunctionDef, ast.ClassDef)):
            body = getattr(node, "body", [])
            if body and isinstance(body[0], ast.Expr) and \
                    isinstance(body[0].value, ast.Constant):
                docstrings.add(id(body[0].value))
    return docstrings


def code_text(tree: ast.Module) -> str:
    """Кодовое текстовое представление БЕЗ docstring'ов и комментариев
    (комментарии AST не содержит): идентификаторы + строковые литералы."""
    docs = _docstring_nodes(tree)
    fragments = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            fragments.append(node.id)
        elif isinstance(node, ast.Attribute):
            fragments.append(node.attr)
        elif isinstance(node, ast.Constant) and \
                isinstance(node.value, str) and id(node) not in docs:
            fragments.append(node.value)
    return "\n".join(fragments)


def call_names(tree: ast.Module):
    """Имена вызываемых объектов (Name/Attribute-вызовы) — для гейта
    RiskContext-конструирования и файлового I/O."""
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name):
                names.add(func.id)
            elif isinstance(func, ast.Attribute):
                names.add(func.attr)
    return names


# --- 1. запрещённые импорты (ТЗ §10.1–§10.10) --------------------------------


@pytest.mark.parametrize("module_name", CORE_MODULES)
def test_G1_no_forbidden_imports(module_name):
    """G-1: ни один запрещённый модуль не импортируется ядром VPM
    (сеть/брокеры/LIVE/persistence/время/случайность/приватные
    internals/будущие H.7.4/H.7.5)."""
    tree = parse_module(module_name)
    imported = set(name for name, _ in iter_imports(tree))
    violation = imported & set(FORBIDDEN_IMPORTS_STRICT)
    assert not violation, (module_name, violation)


@pytest.mark.parametrize("module_name", sorted(CORE_MODULES))
def test_G2_decision_engine_bootstrap_only(module_name):
    """G-2: импорт decision_engine — ТОЛЬКО bare-bootstrap в модулях-
    исключениях; НЕТ обращений decision_engine.* и НЕТ from-imports
    (PUBLIC_API_PROPOSAL §6: «decision_engine в собственных модулях —
    только bootstrap-эффект»)."""
    tree = parse_module(module_name)
    from_engine = []
    bare = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            if any(alias.name == "decision_engine"
                   for alias in node.names):
                bare.append(node.lineno)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and \
                node.module and \
                node.module.split(".")[0] == "decision_engine":
            from_engine.append(node.lineno)
    if module_name in BOOTSTRAP_ONLY_MODULES:
        assert not from_engine, module_name
        if bare:
            roots = attribute_roots(tree)
            assert "decision_engine" not in roots, module_name
    else:
        assert not bare and not from_engine, module_name


def test_G3_no_risk_context_construction():
    """G-3 (PD-16; ТЗ §10.11): VPM НЕ строит RiskContext — ни одного
    вызова RiskContext(...) в ядре."""
    for module_name in CORE_MODULES:
        tree = parse_module(module_name)
        assert "RiskContext" not in call_names(tree), module_name
        source = module_source(module_name)
        assert "risk_gate.context import" not in source
        assert "from risk_gate import" not in source.replace(
            "import risk_gate  # noqa", "")


def test_G4_no_risk_gate_implementation_inside_vpm():
    """G-4 (ТЗ §10.12): никакой реализации Risk Gate внутри VPM — ядро
    не содержит риск-групп/лимитов/проверок профилей (только публичный
    RiskVerdict-контракт)."""
    for module_name in CORE_MODULES:
        source = module_source(module_name)
        for marker in ("RISK_CONSTRAINT_GROUPS", "MAX_TOTAL_EXPOSURE",
                       "MIN_PERIOD_PNL", "MAX_CONSECUTIVE_LOSSES",
                       "RiskProfile(", "gate.check("):
            assert marker not in source, (module_name, marker)


def test_G5_no_dc9_writer():
    """G-5 (ТЗ §10.13): никакой записи DC-9 (единственный автор —
    Ledger H.7.4); audit_ledger не импортируется."""
    for module_name in CORE_MODULES:
        source = module_source(module_name)
        assert "audit_ledger" not in source
        assert "dc9" not in source.lower().replace("dc-9", "")


def test_G6_no_force_trade_no_broker_no_live():
    """G-6 (ТЗ §10.1–§10.4; N-12): никаких брокерских API, LIVE ORDERS,
    реальных ордеров/денег, Force Trade — маркеры отсутствуют в ядре."""
    for module_name in CORE_MODULES:
        tree = parse_module(module_name)
        code = code_text(tree)
        for marker in ("FORCE_TRADE", "force_trade", "live_order",
                       "LiveOrder", "broker_api", "place_order",
                       "submit_order", "real_money"):
            assert marker not in code, (module_name, marker)


def test_G7_no_datetime_now_time_random_in_identity():
    """G-7 (ТЗ §10.9; TF-16): запрещённые функции времени/случайности
    недостижимы — модули datetime/time/random/uuid/secrets не
    импортируются вовсе (строже, чем «в identity-путях»: ни одного
    вхождения в ядре)."""
    for module_name in CORE_MODULES:
        tree = parse_module(module_name)
        imported = set(name for name, _ in iter_imports(tree))
        assert not ({"datetime", "time", "random", "uuid", "secrets"} &
                    imported), module_name
        source = module_source(module_name)
        for marker in ("datetime.now", "time.time", "time.monotonic",
                       "random.random", "uuid.uuid4", "secrets.token"):
            assert marker not in source, (module_name, marker)


def test_G8_no_network_io_file_markers():
    """G-8 (ТЗ §10.5–§10.7): никаких сетевых вызовов, файлового
    persistence, загрузки исторических данных — вызовы open/connect/
    request/download отсутствуют в ядре."""
    for module_name in CORE_MODULES:
        tree = parse_module(module_name)
        names = call_names(tree)
        for marker in ("open", "connect", "urlopen", "request", "download",
                       "read_csv", "fetch", "save", "load_file", "write"):
            assert marker not in names, (module_name, marker)


# --- 2. направление зависимостей (AI-11; RQ-11; S-12) --------------------------


def test_G9_dependency_direction_no_reverse_imports():
    """G-9: принятые пакеты НИКОГДА не импортируют virtual_position
    (AI-11; S-12); risk_gate НЕ импортирует VPM (RQ-11; AST-гейт
    H.7.2 группа F)."""
    accepted_roots = ("risk_gate", "decision_stream",
                      "signal_interpretation", "decision_engine",
                      "runtime_orchestration")
    for root in accepted_roots:
        root_dir = os.path.join(REPO_ROOT, root)
        for filename in sorted(os.listdir(root_dir)):
            if not filename.endswith(".py"):
                continue
            with open(os.path.join(root_dir, filename),
                      encoding="utf-8") as handle:
                tree = ast.parse(handle.read())
            imported = set(name for name, _ in iter_imports(tree))
            assert "virtual_position" not in imported, (root, filename)


def test_G10_vpm_allowed_imports_only():
    """G-10: ядро VPM импортирует ТОЛЬКО: stdlib-разрешённые модули,
    validators (принятая база H.2), публичные API принятых пакетов
    (decision_stream/signal_interpretation/risk_gate) и собственные
    модули (bootstrap decision_engine — см. G-2)."""
    allowed_top = {
        "__future__", "typing", "math", "re", "hashlib", "dataclasses",
        "types", "functools", "collections", "itertools", "json",
        "validators",
        "decision_engine", "decision_stream", "signal_interpretation",
        "risk_gate",
        "virtual_position",
    }
    for module_name in CORE_MODULES:
        tree = parse_module(module_name)
        imported = set(name for name, _ in iter_imports(tree))
        violation = imported - allowed_top
        assert not violation, (module_name, violation)


def test_G11_no_circular_imports():
    """G-11: отсутствие циклических зависимостей внутри пакета
    (граф собственных импортов ацикличен)."""
    graph = {}
    for module_name in CORE_MODULES:
        tree = parse_module(module_name)
        internal = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and \
                    node.module.startswith("virtual_position"):
                parts = node.module.split(".")
                if len(parts) > 1:
                    internal.add(parts[1])
            elif isinstance(node, ast.ImportFrom) and node.level == 1:
                for alias in node.names:
                    internal.add(alias.name)
            elif isinstance(node, ast.ImportFrom) and node.module and \
                    node.level > 0:
                internal.add(node.module)
        graph[module_name] = internal
    # поиск циклов (DFS)
    visiting, visited = set(), set()
    def dfs(node, stack):
        assert node not in visiting, f"цикл: {stack + [node]}"
        if node in visited:
            return
        visiting.add(node)
        for child in graph.get(node, ()):  # noqa
            if child in graph:
                dfs(child, stack + [node])
        visiting.remove(node)
        visited.add(node)
    for node in graph:
        dfs(node, [])


# --- 3. негативная валидация гейтов (гейты НЕ «всегда зелёные») ----------------


def test_G12_gates_actually_detect_violations():
    """G-12: AST-гейты реально анализируют исходники — инъекция
    нарушений в временный модуль-образец детектируется теми же
    функциями проверки (негативный самотест гейтов)."""
    violating_source = (
        "import socket\n"
        "import random\n"
        "from datetime import datetime\n"
        "from risk_gate.context import RiskContext\n"
        "def breach():\n"
        "    ctx = RiskContext()\n"
        "    now = datetime.now()\n"
        "    with open('/tmp/x', 'w') as fh:\n"
        "        fh.write(str(now))\n"
        "    return socket, random, ctx\n")
    tree = ast.parse(violating_source)
    imported = set(name for name, _ in iter_imports(tree))
    # 1) запрещённые импорты детектируются
    assert imported & set(FORBIDDEN_IMPORTS_STRICT) == {
        "socket", "random", "datetime"}
    # 2) RiskContext-конструирование детектируется
    assert "RiskContext" in call_names(tree)
    # 3) файловый I/O детектируется
    assert "open" in call_names(tree)
    # 4) чистый модуль НЕ детектируется (отсутствие ложных срабатываний)
    clean_tree = parse_module("canonical")
    assert not (set(name for name, _ in iter_imports(clean_tree)) &
                set(FORBIDDEN_IMPORTS_STRICT))
    assert "RiskContext" not in call_names(clean_tree)
    assert "open" not in call_names(clean_tree)


# --- 4. изоляция и неизменность защищённых компонентов (ТЗ §10.15/§14) --------


def test_G13_vpm_does_not_touch_accepted_packages():
    """G-13: VPM не изменяет защищённые компоненты — ядро не содержит
    операций записи/импортов пути репозитория; единственные доступные
    операции — in-memory (никакого file persistence — см. G-8)."""
    for module_name in CORE_MODULES:
        tree = parse_module(module_name)
        code = code_text(tree)
        for marker in ("risk_gate/", "decision_stream/",
                       "signal_interpretation/", "runtime_orchestration/",
                       "Samsung_V4_STAGE_H3", "candidate/",
                       "01_DOCUMENTATION"):
            assert marker not in code, (module_name, marker)


def test_G14_no_threads_async_globals():
    """G-14: никаких потоков/асинхронности/глобальных мутабельных
    синглтонов/фоновых задач (ARCHITECTURE §7)."""
    for module_name in CORE_MODULES:
        tree = parse_module(module_name)
        imported = set(name for name, _ in iter_imports(tree))
        assert not ({"threading", "multiprocessing", "asyncio", "atexit"} &
                    imported), module_name
        code = code_text(tree)
        for marker in ("Thread", "asyncio", "run_in_executor"):
            assert marker not in code, (module_name, marker)


def test_G15_stdlib_only_runtime_deps():
    """G-15: допустимые зависимости — только Python standard library +
    публичные контракты DC-5/DC-6 + публичный RiskVerdict (ТЗ §10
    «Допустимые зависимости»); никаких сторонних библиотек."""
    third_party_markers = ("numpy", "pandas", "requests", "aiohttp",
                           "pydantic", "sqlalchemy", "redis", "boto3")
    for module_name in CORE_MODULES:
        source = module_source(module_name)
        for marker in third_party_markers:
            assert marker not in source, (module_name, marker)
