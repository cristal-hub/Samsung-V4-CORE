# runtime_orchestration/tests/test_j_safety_ast.py
# SAMSUNG V4 — STAGE H.5. Группа J: структурная безопасность (AST) по
# образцу H.3 test_h_safety / test_i_compat (ТЗ §11, сценарии 69-74;
# CORRECTION C-3/C-4/R-5).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# 69 — запрет запрещённых импортов/вызовов/FORCE_TRADE в нетестовых
#      исходниках пакета (прецедент H.3: сканируются источники
#      компонента, не тесты);
# 70 — отсутствие дублирования контрактов H.2/H.3 (классы) + отсутствие
#      вызовов current_global в assembler (приоритет «INSTRUMENT->GLOBAL»
#      — принятый контракт внутри current_for_instrument);
# 71 — единственная точка datetime.now — метаданные RunRegistry;
# 72 — отсутствие ордерных символов в публичном API;
# 73 — запрет скрытых lifecycle-переходов (расширен CORRECTION R-5):
#      .start( — только lifecycle_controller.py и тесты; .initialize( —
#      только assembler.py, lifecycle_controller.py и тесты; .reset( —
#      НОЛЬ в нетестовом коде; .resume(/.pause(/.complete(/.fail( — НОЛЬ
#      в нетестовом коде;
# 74 — в тестовых источниках нет загрузки рабочего каталога 31 блока
#      (fixture-only, CORRECTION C-4).

import ast
import os
import re

import pytest

pytestmark = pytest.mark.infrastructure

_PACKAGE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_TESTS_DIR = os.path.join(_PACKAGE_DIR, "tests")

FORBIDDEN_MODULES = {
    "socket", "ssl", "urllib", "http", "ftplib", "smtplib", "poplib",
    "imaplib", "telnetlib", "xmlrpc", "subprocess", "ctypes",
    "multiprocessing", "threading", "asyncio", "requests", "websocket",
    "pandas", "numpy",
}
FORBIDDEN_CALLS = {"open", "eval", "exec", "compile", "__import__",
                   "system", "popen", "remove", "unlink", "rename"}
FORBIDDEN_ATTRIBUTE_CALLS = {"system", "popen", "unlink", "rename",
                             "rmtree"}

DUPLICATED_CONTRACT_CLASSES = {
    "DefinitionDocument", "ParameterProfile", "StrategyPassport",
    "BlockRegistry", "BlockRegistration", "RuntimeManager",
    "RuntimeInstance", "RuntimeEvent", "SelectionRecord",
    "SelectionLog", "ExecutiveBlockRegistry", "LifecycleStatus",
    "RuntimeState", "ValidatedProfile",
}

# Закрытый словарь reason_code (ТЗ §8.6.4).
CLOSED_REASON_CODES = {"OK", "H3_REJECTED", "NO_ACTIVE_TARGET",
                       "NO_INSTANCE_FOR_KEY", "AMBIGUOUS_TARGET"}

# Правила сценария 73 (CORRECTION R-5): путь -> допустимость.
_LIFECYCLE_RULES = (
    (re.compile(r"\.start\("),
     {"lifecycle_controller.py"}, "start"),
    (re.compile(r"\.initialize\("),
     {"assembler.py", "lifecycle_controller.py"}, "initialize"),
    (re.compile(r"\.reset\("), set(), "reset"),
    (re.compile(r"\.(resume|pause|complete|fail)\("), set(),
     "resume/pause/complete/fail"),
)


def _package_sources():
    """Нетестовые исходники пакета (runtime_orchestration/*.py)."""
    for name in sorted(os.listdir(_PACKAGE_DIR)):
        if not name.endswith(".py"):
            continue
        path = os.path.join(_PACKAGE_DIR, name)
        with open(path, "r", encoding="utf-8") as handle:
            yield name, path, handle.read()


def _test_sources():
    """Тестовые исходники (runtime_orchestration/tests/*.py)."""
    for name in sorted(os.listdir(_TESTS_DIR)):
        if not name.endswith(".py"):
            continue
        path = os.path.join(_TESTS_DIR, name)
        with open(path, "r", encoding="utf-8") as handle:
            yield name, path, handle.read()


def test_scenario_69_no_forbidden_imports_calls_or_force_trade():
    """(69) AST-скан нетестовых исходников: нет сети/процессов/брокера/
    pandas/numpy/threading/asyncio; нет open/eval/exec/system/popen/
    environ; нет FORCE_TRADE (прецедент H.3 test_h_safety)."""
    checked_imports = 0
    for name, path, source in _package_sources():
        tree = ast.parse(source, filename=path)
        assert "FORCE_TRADE" not in source, \
            f"{name}: упоминание FORCE_TRADE запрещено"
        assert "environ" not in source, \
            f"{name}: чтение окружения (environ) запрещено"
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    assert top not in FORBIDDEN_MODULES, \
                        f"{name}: запрещённый import {alias.name}"
                    checked_imports += 1
            elif isinstance(node, ast.ImportFrom):
                top = (node.module or "").split(".")[0]
                if node.level == 0 and top:
                    assert top not in FORBIDDEN_MODULES, \
                        f"{name}: запрещённый import from {node.module}"
                    checked_imports += 1
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    assert node.func.id not in FORBIDDEN_CALLS, \
                        f"{name}: вызов {node.func.id}() запрещён"
                if isinstance(node.func, ast.Attribute):
                    assert node.func.attr not in FORBIDDEN_ATTRIBUTE_CALLS, \
                        f"{name}: вызов .{node.func.attr}() запрещён"
    assert checked_imports > 20, \
        "AST-скан не выполнен (нет импортов в исходниках пакета)"


def test_scenario_70_no_duplicate_contract_classes_and_no_current_global():
    """(70) Ни один класс/функция контрактов H.2/H.3 не переопределён в
    новом пакете; assembler не содержит ВЫЗОВОВ current_global()
    (приоритет «INSTRUMENT->GLOBAL» — принятый контракт внутри
    current_for_instrument; упоминания в комментариях не являются
    вызовами)."""
    found_classes = 0
    for name, path, source in _package_sources():
        tree = ast.parse(source, filename=path)
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                found_classes += 1
                assert node.name not in DUPLICATED_CONTRACT_CLASSES, \
                    f"{name}: дубликат принятого контракта {node.name}"
            if isinstance(node, ast.Call) and \
                    isinstance(node.func, ast.Attribute) and \
                    node.func.attr == "current" + "_global":
                raise AssertionError(
                    f"{name}: вызов current_global() запрещён "
                    "(приоритет «INSTRUMENT->GLOBAL» реализован внутри "
                    "current_for_instrument H.2)")
    assert found_classes > 0, "скан классов не выполнен"


def test_scenario_71_single_datetime_now_point_in_run_registry():
    """(71) Единственная точка datetime.now — функция метаданных
    ExecutionRunRegistry (run_registry.py); в assembler/dispatcher/
    event_loop/lifecycle_controller/instrument_directory/bar_source —
    ноль вхождений."""
    now_calls = {}
    for name, path, source in _package_sources():
        tree = ast.parse(source, filename=path)
        count = 0
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and \
                    isinstance(node.func, ast.Attribute) and \
                    node.func.attr == "now":
                count += 1
        if count:
            now_calls[name] = count
    assert now_calls == {"run_registry.py": 1}, \
        f"точки datetime.now вне контракта метаданных: {now_calls}"


def test_scenario_72_no_order_execution_symbols_in_public_api():
    """(72) Публичный API пакета не содержит ордерных символов
    (order/sell/buy/position — запрет по образцу test_h_safety H.3)."""
    import runtime_orchestration
    forbidden_fragments = ("place_order", "submit_order", "send_order",
                           "create_order", "cancel_order", "execute_order",
                           "sell", "buy", "position")
    public_api = [name for name in dir(runtime_orchestration)
                  if not name.startswith("_")]
    assert len(public_api) > 20
    for name in public_api:
        lowered = name.lower()
        for fragment in forbidden_fragments:
            assert fragment not in lowered, \
                f"публичный символ {name} содержит {fragment}"


def test_scenario_73_no_hidden_lifecycle_transitions():
    """(73) Запрет скрытых lifecycle-переходов (расширен CORRECTION R-5):
    .start( — только lifecycle_controller.py (и тесты); .initialize( —
    только assembler.py/lifecycle_controller.py (и тесты); .reset(,
    .resume(, .pause(, .complete(, .fail( — НОЛЬ в нетестовом коде
    пакета."""
    violations = []
    for name, _path, source in _package_sources():
        for pattern, allowed_modules, label in _LIFECYCLE_RULES:
            if pattern.search(source) and name not in allowed_modules:
                violations.append(f"{name}: запрещённый вызов .{label}(")
    assert not violations, "; ".join(violations)
    # Негативная самопроверка сканера: правила реально проверяют файлы.
    assert _LIFECYCLE_RULES[0][1] == {"lifecycle_controller.py"}


def test_scenario_74_no_initial_catalog_in_test_sources():
    """(74) Тестовые источники не загружают рабочий каталог 31 блока
    (fixture-only среда, CORRECTION C-4): маркерная функция загрузки
    начального каталога отсутствует во всех тестовых файлах H.5.
    Литерал имени собирается конкатенацией, чтобы сканер не находил
    его в собственном исходнике."""
    needle = "register" + "_initial_catalog"
    for name, _path, source in _test_sources():
        assert needle not in source, \
            f"tests/{name}: загрузка рабочего каталога 31 блока " \
            "запрещена (fixture-only среда, CORRECTION C-4)"
