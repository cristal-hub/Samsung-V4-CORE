# decision_stream/tests/test_g_ast_security.py
# SAMSUNG V4 — STAGE H.7.0. Группа G — AST и безопасность (ТЗ §11, §10).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяется AST-разбором ШЕСТИ пакетных модулей decision_stream
# (исполнительный код поставки; тестовая инфраструктура проверяется
# отдельно конвенциями conftest):
#   * нет сетевых и брокерских импортов;
#   * нет файлового I/O и внешних операций (open/os/pathlib/subprocess/…);
#   * нет lifecycle-вызовов H.3/H.5 (reinitialize/activate/deactivate/dispose);
#   * нет приватных обращений к H.5/H.6 (attr на "_" вне self — запрещён,
#     кроме встроенных __init__/__setattr__/__name__);
#   * нет обратных импортов decision_stream из decision_engine и других
#     принятых пакетов (строковый скан их источников);
#   * нет сторонних зависимостей (только stdlib + принятые пакеты базы);
#   * нет LIVE/sandbox execution/FORCE_TRADE в строковых литералах.

from __future__ import annotations

import ast
import os
import sys

import pytest

PACKAGE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_ROOT = os.path.dirname(PACKAGE_DIR)

PACKAGE_MODULES = ["__init__.py", "errors.py", "events.py", "journal.py",
                   "notices.py", "reader.py"]

# Принятые пакеты базы (единственные не-stdlib корни импортов)
ACCEPTED_PACKAGE_ROOTS = {
    "decision_stream", "decision_engine", "runtime_orchestration",
    "strategy_runtime", "strategy_definitions", "parameter_profiles",
    "active_selection", "validators", "block_registry",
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

LIFECYCLE_METHODS = {"reinitialize", "activate", "deactivate", "dispose"}

ALLOWED_DUNDER_ATTRS = {"__init__", "__setattr__", "__name__", "__class__",
                        "__dict__"}

FORBIDDEN_MARKERS = ("FORCE_TRADE", "sandbox execution",
                     "place_order", "submit_order", "broker")
# маркеры, проверяемые по границам слов (LIVE — иначе ложное
# срабатывание на «DELIVERY»)
FORBIDDEN_PATTERNS = (r"\bLIVE\b", r"\bFORCE_TRADE\b")


def _module_sources() -> dict:
    sources = {}
    for name in PACKAGE_MODULES:
        with open(os.path.join(PACKAGE_DIR, name), encoding="utf-8") as fh:
            sources[name] = fh.read()
    return sources


def _trees() -> dict:
    return {name: ast.parse(source)
            for name, source in _module_sources().items()}


def test_G1_no_network_or_broker_imports():
    """G-1: нет сетевых и брокерских импортов (AST)."""
    for name, tree in _trees().items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    assert root not in NETWORK_ROOTS, \
                        f"{name}: сетевой/брокерский импорт {alias.name}"
            elif isinstance(node, ast.ImportFrom):
                root = (node.module or "").split(".")[0]
                assert root not in NETWORK_ROOTS, \
                    f"{name}: сетевой/брокерский импорт из {node.module}"


def test_G2_no_file_io_or_external_operations():
    """G-2: нет файлового I/O и внешних операций (AST: запрещённые
    модули; вызовы open/exec/eval/input/compile/__import__; обращения
    к os.*; создание соединений)."""
    forbidden_calls = {"open", "exec", "eval", "input",
                       "__import__", "system", "popen", "remove", "unlink",
                       "mkdir", "makedirs", "rename", "connect",
                       "create_connection", "socket"}
    # compile разрешён как re.compile (регулярные выражения) и запрещён
    # как встроенный вызов по имени
    forbidden_name_calls = forbidden_calls | {"compile"}
    for name, tree in _trees().items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    assert root not in FILEIO_ROOTS, \
                        f"{name}: импорт модуля файлового I/O/внешних " \
                        f"операций: {alias.name}"
            elif isinstance(node, ast.ImportFrom):
                root = (node.module or "").split(".")[0]
                assert root not in FILEIO_ROOTS, \
                    f"{name}: импорт из {node.module}"
            elif isinstance(node, ast.Call):
                function = node.func
                if isinstance(function, ast.Name):
                    assert function.id not in forbidden_name_calls, \
                        f"{name}:{node.lineno}: запрещённый вызов " \
                        f"{function.id}()"
                elif isinstance(function, ast.Attribute):
                    assert function.attr not in forbidden_calls, \
                        f"{name}:{node.lineno}: запрещённый вызов " \
                        f".{function.attr}()"
                    if isinstance(function.value, ast.Name):
                        assert function.value.id != "os", \
                            f"{name}:{node.lineno}: обращение к os.*"


def test_G3_no_lifecycle_calls():
    """G-3: нет lifecycle-вызовов H.3/H.5 (AST: методы
    reinitialize/activate/deactivate/dispose не вызываются ни на каком
    объекте; RESET Reader'а — собственный метод _apply_reader_reset)."""
    for name, tree in _trees().items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and \
                    isinstance(node.func, ast.Attribute):
                assert node.func.attr not in LIFECYCLE_METHODS, \
                    f"{name}:{node.lineno}: lifecycle-вызов " \
                    f".{node.func.attr}()"
            if isinstance(node, ast.Attribute):
                assert node.attr not in LIFECYCLE_METHODS, \
                    f"{name}:{node.lineno}: ссылка на lifecycle-метод " \
                    f".{node.attr}"


def test_G4_no_private_access_to_accepted_components():
    """G-4: нет приватных обращений к H.5/H.6 (AST: доступ к атрибуту
    на "_" разрешён ТОЛЬКО у self и у встроенных dunder; чтение
    чужих приватных полей (decision_journal._records, dispatcher._*)
    отсутствует — только публичные all_records()/journal_for()/
    digest()/digest_for())."""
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


def test_G5_no_reverse_imports_from_accepted_packages():
    """G-5: нет обратных импортов decision_stream из decision_engine и
    других принятых пакетов (строковый скан их источников)."""
    accepted_sources = [
        os.path.join(REPO_ROOT, "decision_engine"),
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
                if "decision_stream" in text:
                    offenders.append(os.path.relpath(path, REPO_ROOT))
    assert offenders == [], \
        f"обратные импорты decision_stream: {offenders}"


def test_G6_no_third_party_dependencies():
    """G-6: нет сторонних зависимостей — каждый импортируемый корень
    либо stdlib (sys.stdlib_module_names), либо относительный
    decision_stream, либо принятый пакет базы."""
    for name, tree in _trees().items():
        for node in ast.walk(tree):
            roots = []
            if isinstance(node, ast.Import):
                roots = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level > 0:
                    roots = ["decision_stream"]   # относительный импорт
                else:
                    roots = [(node.module or "").split(".")[0]]
            for root in roots:
                assert root in sys.stdlib_module_names or \
                    root in ACCEPTED_PACKAGE_ROOTS, \
                    f"{name}: сторонний/неизвестный корень импорта: {root}"


def test_G7_no_live_sandbox_forcetrade_markers():
    """G-7: нет LIVE/sandbox execution/FORCE_TRADE и брокерских
    операций в ФУНКЦИОНАЛЬНЫХ строковых литералах исполнительного
    кода (docstring-документация ограничителей и комментарии не
    учитываются — скан по AST строкам без docstring)."""
    import re as re_module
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
                    if re_module.search(pattern, node.value):
                        offenders.append((name, node.lineno, pattern))
    assert offenders == [], f"запрещённые маркеры в литералах: {offenders}"


def test_G8_package_composition_and_header_guards():
    """G-8: состав пакета соответствует ТЗ §2 (минимальный состав +
    допустимое внутреннее разделение events.py); в шапках модулей
    присутствуют ограничители NOT_TRADING_LOGIC / READ_ONLY /
    RESEARCH_ONLY; публичный API __all__ экспортирует DC-1…DC-4,
    Reader, журнал и иерархию ошибок."""
    files = sorted(name for name in os.listdir(PACKAGE_DIR)
                   if name.endswith(".py"))
    assert files == ["__init__.py", "errors.py", "events.py", "journal.py",
                     "notices.py", "reader.py"]
    assert os.path.isdir(os.path.join(PACKAGE_DIR, "tests"))
    sources = _module_sources()
    for name, source in sources.items():
        assert "NOT_TRADING_LOGIC" in source, f"{name}: нет ограничителя"
        assert "NOT_A_PROFITABLE_STRATEGY" in source, \
            f"{name}: нет ограничителя"
        assert "READ_ONLY" in source, f"{name}: нет ограничителя"
        assert "RESEARCH_ONLY" in source, f"{name}: нет ограничителя"
    import decision_stream as ds
    for symbol in ("DecisionStreamReader", "InstanceBinding",
                   "DecisionEvent", "ResetNotice", "SuspensionNotice",
                   "DeliveryFailureNotice", "ReaderJournal",
                   "ReaderError", "ReaderConfigError", "ReaderInputError",
                   "ReaderStateError", "ReaderEvaluationError"):
        assert symbol in ds.__all__, f"{symbol} отсутствует в __all__"
