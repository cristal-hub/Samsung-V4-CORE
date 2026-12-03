# risk_gate/tests/test_i_ast_security.py
# SAMSUNG V4 — STAGE H.7.2.5. Группа I — AST и безопасность
# (матрица группы F IMPLEMENTATION_ROADMAP.md §3; §12 ТЗ H.7.2;
# S-7/S-9/S-12; прецедент группы F H.7.1 / группы G H.7.0).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяется AST-разбором СЕМИ пакетных модулей risk_gate
# (исполнительный код поставки; тестовая инфраструктура проверяется
# отдельно конвенциями conftest):
#   * нет сетевых/брокерских импортов и брокерских SDK;
#   * нет файлового I/O в вычислительном ядре (open/os/pathlib/…);
#   * нет datetime.now()/utcnow()/системных часов, random, потоков и
#     асинхронного исполнения;
#   * нет импортов virtual_position/virtual_execution/audit_ledger
#     (H.7.3/H.7.4/H.7.5 — Risk Gate не знает о будущих слоях; RQ-11);
#   * нет обращений к приватным полям принятых компонентов;
#   * нет обратных импортов risk_gate из принятых пакетов
#     (изменения защищённых компонентов);
#   * нет сторонних зависимостей (только stdlib + принятые пакеты);
#   * нет торговой логики в функциональных строковых литералах и
#     вызовах исполнительного кода;
#   * состав пакета и шапки-ограничители.

from __future__ import annotations

import ast
import os
import re
import sys

import pytest

PACKAGE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_ROOT = os.path.dirname(PACKAGE_DIR)

PACKAGE_MODULES = ["__init__.py", "context.py", "errors.py", "gate.py",
                   "journal.py", "policy.py", "verdict.py"]

# Принятые пакеты базы (единственные не-stdlib корни импортов)
ACCEPTED_PACKAGE_ROOTS = {
    "risk_gate", "signal_interpretation", "decision_stream",
    "decision_engine", "runtime_orchestration", "strategy_runtime",
    "strategy_definitions", "parameter_profiles", "active_selection",
    "validators", "block_registry",
}

# Будущие downstream-слои — импорты ЗАПРЕЩЕНЫ (RQ-11 A — APPROVED:
# направление строго virtual_position/ → risk_gate/)
FUTURE_STAGE_ROOTS = {"virtual_position", "virtual_execution",
                      "audit_ledger"}

NETWORK_ROOTS = {
    "socket", "ssl", "urllib", "http", "ftplib", "telnetlib", "smtplib",
    "poplib", "imaplib", "asyncio", "selectors", "requests", "aiohttp",
    "urllib3", "httpx", "websockets", "paramiko", "fabric", "zmq",
    "grpc", "xmlrpc", "asgi", "websocket",
}

FILEIO_ROOTS = {
    "os", "pathlib", "shutil", "tempfile", "glob", "fileinput", "io",
    "pickle", "shelve", "marshal", "dbm", "sqlite3", "csv", "zipfile",
    "tarfile", "subprocess", "ctypes", "multiprocessing", "threading",
    "concurrent", "signal", "resource", "fcntl", "mmap", "atexit",
}

CLOCK_RANDOM_ROOTS = {"datetime", "time", "random", "secrets", "uuid",
                      "asyncio", "threading", "multiprocessing",
                      "concurrent"}

BROKER_SDK_ROOTS = {"ccxt", "alpaca", "ibapi", "binance", "tinkoff",
                    "moex", "websocket_client", "yfinance"}

ALLOWED_DUNDER_ATTRS = {"__init__", "__setattr__", "__name__", "__class__",
                        "__dict__"}

FORBIDDEN_MARKERS = ("FORCE_TRADE", "sandbox execution", "place_order",
                     "submit_order", "broker", "position_size",
                     "risk_check", "take_profit", "stop_loss")
FORBIDDEN_PATTERNS = (r"\bLIVE\b", r"\bFORCE_TRADE\b",
                      r"\bATR\b", r"\bADX\b", r"\bMACD\b", r"\bRSI\b")

TRADING_CALLS = {"calculate_position_size", "compute_entry_price",
                 "compute_exit_price", "place_order", "cancel_order",
                 "open_position", "close_position"}


def _module_sources() -> dict:
    sources = {}
    for name in PACKAGE_MODULES:
        with open(os.path.join(PACKAGE_DIR, name), encoding="utf-8") as fh:
            sources[name] = fh.read()
    return sources


def _trees() -> dict:
    return {name: ast.parse(source)
            for name, source in _module_sources().items()}


def test_I1_no_network_broker_imports():
    """I-1: нет сетевых импортов, брокерских SDK и соединений (AST)."""
    for name, tree in _trees().items():
        for node in ast.walk(tree):
            roots = []
            if isinstance(node, ast.Import):
                roots = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                roots = [(node.module or "").split(".")[0]]
            for root in roots:
                assert root not in NETWORK_ROOTS, \
                    f"{name}: сетевой импорт {root}"
                assert root not in BROKER_SDK_ROOTS, \
                    f"{name}: брокерский SDK {root}"


def test_I2_no_file_io_or_external_operations():
    """I-2: нет файлового I/O и внешних операций в вычислительном ядре
    (AST: запрещённые модули; вызовы open/exec/eval/input/compile/
    __import__; обращения к os.*; создание соединений)."""
    forbidden_calls = {"open", "exec", "eval", "input",
                       "__import__", "system", "popen", "remove", "unlink",
                       "mkdir", "makedirs", "rename", "connect",
                       "create_connection", "socket"}
    for name, tree in _trees().items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] not in FILEIO_ROOTS, \
                        f"{name}: импорт модуля файлового I/O: {alias.name}"
            elif isinstance(node, ast.ImportFrom):
                assert (node.module or "").split(".")[0] not in \
                    FILEIO_ROOTS, f"{name}: импорт из {node.module}"
            elif isinstance(node, ast.Call):
                function = node.func
                if isinstance(function, ast.Name):
                    assert function.id not in forbidden_calls, \
                        f"{name}:{node.lineno}: запрещённый вызов " \
                        f"{function.id}()"
                elif isinstance(function, ast.Attribute):
                    assert function.attr not in forbidden_calls, \
                        f"{name}:{node.lineno}: запрещённый вызов " \
                        f".{function.attr}()"
                    if isinstance(function.value, ast.Name):
                        assert function.value.id != "os", \
                            f"{name}:{node.lineno}: обращение к os.*"


def test_I3_no_clock_random_threads_async():
    """I-3: нет datetime.now()/utcnow()/системных часов, random,
    потоков и асинхронного исполнения (AST; S-9; V-9=B)."""
    forbidden_calls = {"now", "utcnow", "time", "monotonic",
                       "perf_counter", "sleep", "random", "randint",
                       "randrange", "choice", "uuid4", "getrandbits",
                       "token_hex", "create_task", "ensure_future",
                       "run_in_executor"}
    for name, tree in _trees().items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    assert root not in CLOCK_RANDOM_ROOTS, \
                        f"{name}: импорт системного времени/случайности/" \
                        f"потоков: {alias.name}"
            elif isinstance(node, ast.ImportFrom):
                root = (node.module or "").split(".")[0]
                assert root not in CLOCK_RANDOM_ROOTS, \
                    f"{name}: импорт из {node.module}"
            elif isinstance(node, ast.Call):
                function = node.func
                if isinstance(function, ast.Attribute):
                    assert function.attr not in forbidden_calls, \
                        f"{name}:{node.lineno}: запрещённый вызов " \
                        f".{function.attr}() (часы/случайность/потоки)"
            elif isinstance(node, (ast.AsyncFunctionDef, ast.Await,
                                   ast.AsyncFor, ast.AsyncWith)):
                pytest.fail(f"{name}:{node.lineno}: асинхронное "
                            "исполнение запрещено")


def test_I4_no_future_stage_imports():
    """I-4: нет импортов virtual_position/virtual_execution/
    audit_ledger (RQ-11: Risk Gate не импортирует H.7.3; циклические
    зависимости запрещены; контекст — через явный RiskContext)."""
    for name, tree in _trees().items():
        for node in ast.walk(tree):
            roots = []
            if isinstance(node, ast.Import):
                roots = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                roots = [(node.module or "").split(".")[0]]
            for root in roots:
                assert root not in FUTURE_STAGE_ROOTS, \
                    f"{name}: импорт будущего слоя {root} (RQ-11)"


def test_I5_no_private_access_to_accepted_components():
    """I-5: нет обращений к приватным полям принятых компонентов (AST:
    доступ к атрибуту на "_" разрешён ТОЛЬКО у self и встроенных
    dunder; только публичные API H.6/H.7.0/H.7.1)."""
    offenders = []
    for name, tree in _trees().items():
        for node in ast.walk(tree):
            if not isinstance(node, ast.Attribute):
                continue
            if not node.attr.startswith("_"):
                continue
            if node.attr in ALLOWED_DUNDER_ATTRS:
                continue
            receiver = node.value
            if isinstance(receiver, ast.Name) and receiver.id == "self":
                continue
            offenders.append((name, node.lineno, node.attr))
    assert offenders == [], \
        f"приватные обращения вне self: {offenders}"


def test_I6_no_reverse_imports_from_accepted_packages():
    """I-6: нет обратных импортов risk_gate из принятых пакетов и НЕТ
    изменений защищённых компонентов (строковый скан их источников;
    downstream-пакет referenced только самим собой — S-12)."""
    accepted_sources = [
        os.path.join(REPO_ROOT, "decision_engine"),
        os.path.join(REPO_ROOT, "decision_stream"),
        os.path.join(REPO_ROOT, "runtime_orchestration"),
        os.path.join(REPO_ROOT, "signal_interpretation"),
        os.path.join(REPO_ROOT, "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED"),
        os.path.join(REPO_ROOT, "Samsung_V4_STAGE_H3"),
    ]
    offenders = []
    for root in accepted_sources:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames
                           if d not in {"__pycache__", ".git"}]
            for filename in sorted(filenames):
                if not filename.endswith(".py"):
                    continue
                path = os.path.join(dirpath, filename)
                with open(path, encoding="utf-8") as handle:
                    text = handle.read()
                if "risk_gate" in text:
                    offenders.append(os.path.relpath(path, REPO_ROOT))
    assert offenders == [], \
        f"обратные импорты risk_gate из принятых пакетов: {offenders}"


def test_I7_no_third_party_dependencies():
    """I-7: нет сторонних зависимостей — каждый импортируемый корень
    либо stdlib (sys.stdlib_module_names), либо относительный risk_gate,
    либо принятый пакет базы."""
    for name, tree in _trees().items():
        for node in ast.walk(tree):
            roots = []
            if isinstance(node, ast.Import):
                roots = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level > 0:
                    roots = ["risk_gate"]   # относительный
                else:
                    roots = [(node.module or "").split(".")[0]]
            for root in roots:
                assert root in sys.stdlib_module_names or \
                    root in ACCEPTED_PACKAGE_ROOTS, \
                    f"{name}: сторонний/неизвестный корень импорта: {root}"


def test_I8_no_trading_markers_or_indicator_logic():
    """I-8: нет торговой логики в ФУНКЦИОНАЛЬНЫХ строковых литералах и
    вызовах исполнительного кода: LIVE/sandbox/FORCE_TRADE, брокерские
    операции, sizing, риск-правила, индикаторы ATR/ADX/MACD/RSI
    (docstring-документация ограничителей и комментарии не учитываются
    — скан по AST без docstring)."""
    offenders = []
    for name, tree in _trees().items():
        docstrings = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef,
                                 ast.FunctionDef,
                                 ast.AsyncFunctionDef)):
                body = node.body
                if body and isinstance(body[0], ast.Expr) and \
                        isinstance(body[0].value, ast.Constant) and \
                        isinstance(body[0].value.value, str):
                    docstrings.add(id(body[0].value))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and \
                    isinstance(node.value, str) and \
                    id(node) not in docstrings:
                for marker in FORBIDDEN_MARKERS:
                    if marker in node.value:
                        offenders.append((name, node.lineno, marker))
                for pattern in FORBIDDEN_PATTERNS:
                    if re.search(pattern, node.value):
                        offenders.append((name, node.lineno, pattern))
            if isinstance(node, ast.Call) and \
                    isinstance(node.func, ast.Attribute):
                assert node.func.attr not in TRADING_CALLS, \
                    f"{name}:{node.lineno}: торговый вызов " \
                    f".{node.func.attr}()"
    assert offenders == [], f"запрещённые маркеры в литералах: {offenders}"


def test_I9_package_composition_and_header_guards():
    """I-9: состав пакета соответствует утверждённой архитектуре
    (ARCHITECTURE §2: шесть модулей + tests/); в шапках модулей
    присутствуют ограничители NOT_TRADING_LOGIC / READ_ONLY /
    RESEARCH_ONLY / VIRTUAL_EXECUTION_ONLY; публичный API __all__
    экспортирует RiskGate, DC-6, RiskProfile/RiskContext, журнал,
    закрытые словари и иерархию ошибок; у RiskGate нет настраиваемых
    торговых параметров (конструктор без аргументов)."""
    files = sorted(name for name in os.listdir(PACKAGE_DIR)
                   if name.endswith(".py"))
    assert files == ["__init__.py", "context.py", "errors.py", "gate.py",
                     "journal.py", "policy.py", "verdict.py"]
    assert os.path.isdir(os.path.join(PACKAGE_DIR, "tests"))
    sources = _module_sources()
    for name, source in sources.items():
        assert "NOT_TRADING_LOGIC" in source, f"{name}: нет ограничителя"
        assert "NOT_A_PROFITABLE_STRATEGY" in source, \
            f"{name}: нет ограничителя"
        assert "READ_ONLY" in source, f"{name}: нет ограничителя"
        assert "RESEARCH_ONLY" in source, f"{name}: нет ограничителя"
        assert "VIRTUAL_EXECUTION_ONLY" in source, \
            f"{name}: нет ограничителя"
    import inspect
    import risk_gate as rg
    for symbol in ("RiskGate", "RiskVerdict", "RiskProfile", "RiskContext",
                   "RiskJournal", "RISK_CONSTRAINT_GROUPS",
                   "RISK_CONTEXT_SECTIONS", "VERDICT_STATUS_VALUES",
                   "RISK_REASON_CODES", "MAX_ACTIVE_POSITIONS",
                   "MAX_POSITIONS_PER_INSTRUMENT", "MAX_INSTRUMENT_EXPOSURE",
                   "MAX_TOTAL_EXPOSURE", "MIN_PERIOD_PNL",
                   "MAX_CONSECUTIVE_LOSSES", "PORTFOLIO_POSITIONS",
                   "INSTRUMENT_EXPOSURE", "TOTAL_EXPOSURE",
                   "CUMULATIVE_RESULT", "CONSECUTIVE_LOSSES",
                   "RECORD_KIND_VERDICT",
                   "RECORD_KIND_RISK_GATE_INTEGRITY_VIOLATION",
                   "RECORD_KIND_RESET", "RECORD_KIND_RESET_REPEAT",
                   "RECORD_KIND_RISK_GATE_EVALUATION_ERROR",
                   "ALLOWED_RECORD_KINDS", "AUDIT_ONLY_RECORD_KINDS",
                   "RiskGateError", "RiskGateConfigError",
                   "RiskGateInputError", "RiskGateStateError",
                   "RiskGateEvaluationError"):
        assert symbol in rg.__all__, f"{symbol} отсутствует в __all__"
    # закрытые словари полны
    assert rg.RISK_CONSTRAINT_GROUPS == (
        "MAX_ACTIVE_POSITIONS", "MAX_CONSECUTIVE_LOSSES",
        "MAX_INSTRUMENT_EXPOSURE", "MAX_POSITIONS_PER_INSTRUMENT",
        "MAX_TOTAL_EXPOSURE", "MIN_PERIOD_PNL")
    assert rg.RISK_CONTEXT_SECTIONS == (
        "CUMULATIVE_RESULT", "CONSECUTIVE_LOSSES", "INSTRUMENT_EXPOSURE",
        "PORTFOLIO_POSITIONS", "TOTAL_EXPOSURE")
    assert rg.VERDICT_STATUS_VALUES == ("PERMITTED", "BLOCKED",
                                        "INDETERMINATE", "ERROR")
    assert rg.RISK_REASON_CODES == (
        "RISK_ALLOWED", "RISK_POLICY_ABSENT", "RISK_POLICY_DENIED",
        "RISK_LIMIT_EXCEEDED", "RISK_STATE_UNAVAILABLE",
        "RISK_INTEGRITY_VIOLATION", "RISK_INTERNAL_ERROR")
    assert len(rg.ALLOWED_RECORD_KINDS) == 5
    assert rg.AUDIT_ONLY_RECORD_KINDS == frozenset({
        "risk_gate_integrity_violation", "reset", "reset_repeat",
        "risk_gate_evaluation_error"})
    # конструктор RiskGate без параметров (прецедент SignalInterpreter)
    assert len(inspect.signature(rg.RiskGate.__init__).parameters) == 1
