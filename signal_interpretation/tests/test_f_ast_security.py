# signal_interpretation/tests/test_f_ast_security.py
# SAMSUNG V4 — STAGE H.7.1. Группа F — AST и безопасность
# (ТЗ H.7.1 §14 группа F, §15; прецедент группы G H.7.0).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяется AST-разбором ШЕСТИ пакетных модулей signal_interpretation
# (исполнительный код поставки; тестовая инфраструктура проверяется
# отдельно конвенциями conftest):
#   * нет сетевых/брокерских импортов и брокерских SDK;
#   * нет файлового I/O в вычислительном ядре (open/os/pathlib/…);
#   * нет datetime.now()/utcnow()/системных часов, random, потоков и
#     асинхронного исполнения;
#   * нет LIVE/sandbox order API и FORCE_TRADE;
#   * нет торговых расчётов (индикаторы ATR/ADX/MACD/RSI, sizing,
#     риск-правила — функциональные литералы);
#   * нет обращений к приватным полям H.6/H.7.0;
#   * нет обратных импортов signal_interpretation из принятых пакетов
#     (изменения защищённых компонентов);
#   * нет сторонних зависимостей (только stdlib + принятые пакеты).

from __future__ import annotations

import ast
import os
import re
import sys

import pytest

PACKAGE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_ROOT = os.path.dirname(PACKAGE_DIR)

PACKAGE_MODULES = ["__init__.py", "errors.py", "interpreter.py",
                   "journal.py", "model.py", "policy.py"]

# Принятые пакеты базы (единственные не-stdlib корни импортов)
ACCEPTED_PACKAGE_ROOTS = {
    "signal_interpretation", "decision_stream", "decision_engine",
    "runtime_orchestration", "strategy_runtime", "strategy_definitions",
    "parameter_profiles", "active_selection", "validators",
    "block_registry",
}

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

# Системное время, случайность, потоки/асинхронность (ТЗ группа F)
CLOCK_RANDOM_ROOTS = {"datetime", "time", "random", "secrets", "uuid",
                      "asyncio", "threading", "multiprocessing",
                      "concurrent"}

BROKER_SDK_ROOTS = {"ccxt", "alpaca", "ibapi", "binance", "tinkoff",
                    "moex", "websocket_client", "yfinance"}

LIFECYCLE_METHODS = {"reinitialize", "activate", "deactivate", "dispose"}

ALLOWED_DUNDER_ATTRS = {"__init__", "__setattr__", "__name__", "__class__",
                        "__dict__"}

FORBIDDEN_MARKERS = ("FORCE_TRADE", "sandbox execution", "place_order",
                     "submit_order", "broker", "position_size",
                     "risk_check", "take_profit", "stop_loss")
# маркеры по границам слов (LIVE — иначе ложное срабатывание на
# «DELIVERY»; INDICATOR — имена индикаторов внутри слов)
FORBIDDEN_PATTERNS = (r"\bLIVE\b", r"\bFORCE_TRADE\b",
                      r"\bATR\b", r"\bADX\b", r"\bMACD\b", r"\bRSI\b")

TRADING_CALLS = {"calculate_position_size", "compute_entry_price",
                 "compute_exit_price", "place_order", "cancel_order",
                 "check_risk", "apply_risk", "open_position",
                 "close_position"}


def _module_sources() -> dict:
    sources = {}
    for name in PACKAGE_MODULES:
        with open(os.path.join(PACKAGE_DIR, name), encoding="utf-8") as fh:
            sources[name] = fh.read()
    return sources


def _trees() -> dict:
    return {name: ast.parse(source)
            for name, source in _module_sources().items()}


def test_F1_no_network_broker_imports():
    """F-1: нет сетевых импортов, брокерских SDK и соединений (AST)."""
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


def test_F2_no_file_io_or_external_operations():
    """F-2: нет файлового I/O и внешних операций в вычислительном ядре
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
                        f"{name}: импорт модуля файлового I/O: " \
                        f"{alias.name}"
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


def test_F3_no_clock_random_threads_async():
    """F-3: нет datetime.now()/utcnow()/системных часов, random,
    потоков и асинхронного исполнения (AST: запрещённые корни
    импортов; вызовы now/utcnow/time.time/monotonic/random.*/sleep;
    async-def отсутствуют; детерминизм — ТЗ H.7.1 §7/§9)."""
    forbidden_calls = {"now", "utcnow", "time", "monotonic",
                       "perf_counter", "sleep", "random", "randint",
                       "randrange", "choice", "uuid4", "getrandbits",
                       "token_hex", "create_task", "ensure_future",
                       "run_in_executor", "start", "run"}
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


def test_F4_no_private_access_to_accepted_components():
    """F-4: нет обращений к приватным полям H.6/H.7.0 (AST: доступ к
    атрибуту на "_" разрешён ТОЛЬКО у self и встроенных dunder; только
    публичные API decision_stream — DecisionEvent/ResetNotice)."""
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


def test_F5_no_reverse_imports_from_accepted_packages():
    """F-5: нет обратных импортов signal_interpretation из принятых
    пакетов и НЕТ изменений защищённых компонентов (строковый скан их
    источников; downstream-пакет referenced только самим собой)."""
    accepted_sources = [
        os.path.join(REPO_ROOT, "decision_engine"),
        os.path.join(REPO_ROOT, "decision_stream"),
        os.path.join(REPO_ROOT, "runtime_orchestration"),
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
                if "signal_interpretation" in text:
                    offenders.append(os.path.relpath(path, REPO_ROOT))
    assert offenders == [], \
        f"обратные импорты signal_interpretation: {offenders}"


def test_F6_no_third_party_dependencies():
    """F-6: нет сторонних зависимостей — каждый импортируемый корень
    либо stdlib (sys.stdlib_module_names), либо относительный
    signal_interpretation, либо принятый пакет базы."""
    for name, tree in _trees().items():
        for node in ast.walk(tree):
            roots = []
            if isinstance(node, ast.Import):
                roots = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level > 0:
                    roots = ["signal_interpretation"]   # относительный
                else:
                    roots = [(node.module or "").split(".")[0]]
            for root in roots:
                assert root in sys.stdlib_module_names or \
                    root in ACCEPTED_PACKAGE_ROOTS, \
                    f"{name}: сторонний/неизвестный корень импорта: " \
                    f"{root}"


def test_F7_no_trading_markers_or_indicator_logic():
    """F-7: нет торговой логики в ФУНКЦИОНАЛЬНЫХ строковых литералах и
    вызовах исполнительного кода: LIVE/sandbox/FORCE_TRADE, брокерские
    операции, sizing, риск-правила, индикаторы ATR/ADX/MACD/RSI
    (docstring-документация ограничителей и комментарии не
    учитываются — скан по AST без docstring; ИСКЛЮЧЕНИЕ по значению —
    точные тексты правил POLICY_V1_RULES: правило 8 политики v1
    САМО называет запрещённые индикаторы — это текст контракта, а не
    торговая логика; любое иное употребление запрещено)."""
    import signal_interpretation as si
    policy_rule_literals = set(si.POLICY_V1_RULES)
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
                    id(node) not in docstrings and \
                    node.value not in policy_rule_literals:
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


def test_F8_package_composition_and_header_guards():
    """F-8: состав пакета соответствует ТЗ §19 (шесть модулей + tests/);
    в шапках модулей присутствуют ограничители NOT_TRADING_LOGIC /
    READ_ONLY / RESEARCH_ONLY / VIRTUAL_EXECUTION_ONLY; публичный API
    __all__ экспортирует Interpreter, DC-5, журнал, политику и
    иерархию ошибок; у SignalInterpreter нет настраиваемых параметров
    (конструктор без аргументов — ТЗ §6)."""
    files = sorted(name for name in os.listdir(PACKAGE_DIR)
                   if name.endswith(".py"))
    assert files == ["__init__.py", "errors.py", "interpreter.py",
                     "journal.py", "model.py", "policy.py"]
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
    import signal_interpretation as si
    for symbol in ("SignalInterpreter", "SignalRecord", "SignalJournal",
                   "InterpreterError", "InterpreterConfigError",
                   "InterpreterInputError", "InterpreterStateError",
                   "InterpreterEvaluationError",
                   "INTERPRETATION_POLICY_VERSION",
                   "DECISION_TO_SIGNAL_KIND", "SIGNAL_KIND_VALUES",
                   "POLICY_V1_RULES", "interpret_decision",
                   "check_status_consistency", "identity_payload",
                   "RECORD_KIND_SIGNAL", "AUDIT_ONLY_RECORD_KINDS"):
        assert symbol in si.__all__, f"{symbol} отсутствует в __all__"
    # полная таблица интерпретации v1 в публичном API (ТЗ §5)
    assert dict(si.DECISION_TO_SIGNAL_KIND) == {
        "ENTRY_CANDIDATE": "ENTRY_SIGNAL",
        "EXIT_CANDIDATE": "EXIT_SIGNAL",
        "NO_DECISION": "NO_SIGNAL",
        "ENTRY_REJECTED": "NO_SIGNAL",
        "EXIT_REJECTED": "NO_SIGNAL",
        "DECISION_ERROR": "ERROR_SIGNAL",
    }
    # конструктор Interpreter'а без настраиваемых параметров (ТЗ §6)
    signature = inspect.signature(si.SignalInterpreter.__init__)
    assert [name for name in signature.parameters
            if name != "self"] == [], \
        "SignalInterpreter.__init__ не принимает параметров (ТЗ §6)"
