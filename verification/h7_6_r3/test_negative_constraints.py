# verification/h7_6_r3/test_negative_constraints.py
# SAMSUNG V4 CORE — H7.6 — R3 — НЕГАТИВНЫЙ/СТРУКТУРНЫЙ АУДИТ R3
# (ТЗ R3 §10.5)
#
# Двухуровневая проверка (прецедент набора R2):
#   A. СТРУКТУРНЫЙ аудит production-кода durable_persistence/**
#      (текстовый + AST): отсутствие реализации R4–R9, отсутствие
#      автоматических действий, отсутствие обхода контрактов.
#   B. ПОВЕДЕНЧЕСКИЙ аудит: импорт пакета не выполняет действий с
#      файловой системой; discovery не пишет; инициализация только
#      по явной метке INITIALIZE_NEW.

import ast
import importlib
import os
import sys

import pytest

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
_PROD_ROOT = os.path.join(_REPO_ROOT, "durable_persistence")
_STORAGE_ROOT = os.path.join(_PROD_ROOT, "storage")

pytestmark = pytest.mark.h7_6_r3

# --- будущие этапы (R4–R9): модули/символы, запрещённые в R3 --------
FORBIDDEN_FUTURE_MODULE_NAMES = {
    "flush",
    "recovery",
    "snapshot",
    "snapshots",
    "journals",
    "execution",
}
FORBIDDEN_FUTURE_TOKENS = [
    "FlushCoordinator",
    "RecoverySession",
    "AuditLedger",
    "ACK_COMMIT",
    "ack_protocol",
    "storage_id",
    "format_name",
    "RetentionPolicy",
    "RotationPolicy",
    "Witness",
]

# --- автоматические действия, запрещённые в production --------------
# (рекурсивное удаление/очистка/авто-выбор пути; CWD-зависимость)
FORBIDDEN_AUTOMATION_TOKENS = [
    "getcwd",
    "abspath(",
    "rmtree",
    "os.rename",
    "os.replace",
    "os.remove",
    "os.unlink",
]

# --- торговые/брокерские поверхности --------------------------------
FORBIDDEN_TRADING_IMPORT_ROOTS = {
    "decision_engine",
    "virtual_execution",
    "execution_audit_glue",
    "signal_interpretation",
    "risk_gate",
    "runtime_orchestration",
    "virtual_position",
    "audit_ledger",
    "candidate",
    "requests",
    "socket",
}


def _production_python_files():
    found = []
    for dirpath, _dirnames, filenames in os.walk(_PROD_ROOT):
        for fn in sorted(filenames):
            if fn.endswith(".py"):
                found.append(os.path.join(dirpath, fn))
    return sorted(found)


def _r2_r3_production_python_files():
    # Коррекция R7-A: архитектурный запрет торговых/брокерских
    # импортов относится к поверхностям R2/R3 (каталоги platform и
    # storage). Пакет recovery (позже принятые этапы R5–R7) легитимно
    # использует публичные API virtual_position и
    # execution_audit_glue и этим сканом не охватывается; строгие
    # ограничения на recovery-модули проверяются наборами R5/R7.
    found = []
    for root in (os.path.join(_PROD_ROOT, "platform"),
                 os.path.join(_PROD_ROOT, "storage")):
        for dirpath, _dirnames, filenames in os.walk(root):
            for fn in sorted(filenames):
                if fn.endswith(".py"):
                    found.append(os.path.join(dirpath, fn))
    return sorted(found)


def _storage_python_files():
    return [p for p in _production_python_files()
            if p.startswith(_STORAGE_ROOT)]


def _iter_ast_trees(files):
    for path in files:
        with open(path, "r", encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), filename=path)
        yield path, tree


class TestStructuralNoFutureStages:
    def test_storage_package_has_exactly_declared_modules(self):
        # Компактная структура ТЗ R3 §3: только разрешённые модули.
        names = sorted(
            fn for fn in os.listdir(_STORAGE_ROOT) if fn.endswith(".py"))
        assert names == ["__init__.py", "discovery.py", "errors.py",
                         "format_manifest.py", "initialize.py",
                         "root.py"]

    def test_no_future_stage_directories_created(self):
        # Каталоги будущих этапов в production-пакете не создаются.
        # Коррекция R7-A: позже принятые этапы легитимно добавили
        # каталоги flush (R4) и recovery (R5–R7); интерпретатор Python
        # может создавать __pycache__ — он игнорируется. Любой иной
        # неожиданный каталог по-прежнему отклоняется.
        present = sorted(
            fn for fn in os.listdir(_PROD_ROOT)
            if os.path.isdir(os.path.join(_PROD_ROOT, fn))
            and fn != "__pycache__")
        assert present == ["flush", "platform", "recovery", "storage"]

    def test_no_future_module_imports(self):
        violations = []
        for path, tree in _iter_ast_trees(_storage_python_files()):
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        root = alias.name.split(".")[0].lower()
                        if root in FORBIDDEN_FUTURE_MODULE_NAMES:
                            violations.append((path, alias.name))
                elif isinstance(node, ast.ImportFrom):
                    module = node.module or ""
                    root = module.split(".")[0].lower()
                    if root in FORBIDDEN_FUTURE_MODULE_NAMES:
                        violations.append((path, module))
        assert violations == []

    def test_no_future_stage_symbols_in_r3_sources(self):
        violations = []
        for path in _storage_python_files():
            with open(path, "r", encoding="utf-8") as fh:
                source = fh.read()
            for token in FORBIDDEN_FUTURE_TOKENS:
                if token in source:
                    violations.append(
                        (os.path.relpath(path, _REPO_ROOT), token))
        assert violations == []

    def test_no_trading_or_broker_imports(self):
        # Коррекция R7-A: скан ограничен поверхностями R2/R3
        # (_r2_r3_production_python_files); полный запрет импортов на
        # этих модулях сохранён без исключений.
        violations = []
        for path, tree in _iter_ast_trees(_r2_r3_production_python_files()):
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        root = alias.name.split(".")[0]
                        if root in FORBIDDEN_TRADING_IMPORT_ROOTS:
                            violations.append((path, alias.name))
                elif isinstance(node, ast.ImportFrom):
                    root = (node.module or "").split(".")[0]
                    if root in FORBIDDEN_TRADING_IMPORT_ROOTS:
                        violations.append((path, node.module))
        assert violations == []

    def test_no_pytest_in_production(self):
        violations = []
        for path, tree in _iter_ast_trees(_production_python_files()):
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name.split(".")[0] == "pytest":
                            violations.append(path)
                elif isinstance(node, ast.ImportFrom):
                    if (node.module or "").split(".")[0] == "pytest":
                        violations.append(path)
        assert violations == []


class TestStructuralNoAutomation:
    def test_no_implicit_cwd_or_path_substitution_in_storage(
            self):
        violations = []
        for path in _storage_python_files():
            with open(path, "r", encoding="utf-8") as fh:
                source = fh.read()
            for token in FORBIDDEN_AUTOMATION_TOKENS:
                if token in source:
                    violations.append(
                        (os.path.relpath(path, _REPO_ROOT), token))
        assert violations == []

    def test_directory_creation_only_in_initialize(self):
        # Каталоги создаёт ТОЛЬКО init_storage (os.makedirs в
        # initialize.py); discovery/root/manifest ничего не создают.
        holders = []
        for path, tree in _iter_ast_trees(_storage_python_files()):
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and \
                        isinstance(node.func, ast.Attribute) and \
                        node.func.attr in ("mkdir", "makedirs"):
                    holders.append(os.path.basename(path))
        assert sorted(set(holders)) == ["initialize.py"]

    def test_discovery_has_no_write_apis(self):
        # discovery.py не импортирует примитив записи и не содержит
        # создание каталогов (только чтение и проверка).
        discovery = os.path.join(_STORAGE_ROOT, "discovery.py")
        with open(discovery, "r", encoding="utf-8") as fh:
            source = fh.read()
        assert "durable_write_once" not in source
        for token in ("makedirs", "mkdir"):
            assert token not in source

    def test_volume_check_only_through_r2(self):
        # В R3 нет собственного adapter'а GetVolumeInformation:
        # проверка тома — только ensure_ntfs_volume из R2.
        violations = []
        for path, tree in _iter_ast_trees(_storage_python_files()):
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and \
                        isinstance(node.func, ast.Attribute) and \
                        node.func.attr == "get_volume_information_w":
                    violations.append(os.path.basename(path))
        assert violations == []

    def test_r2_surface_does_not_import_storage_layer(self):
        # Ни один модуль защищённой поверхности R2 (platform/**,
        # __init__.py) не импортирует слой R3: зависимость строго
        # однонаправленная (storage → platform).
        violations = []
        platform_dir = os.path.join(_PROD_ROOT, "platform")
        files = [
            os.path.join(_PROD_ROOT, "__init__.py"),
        ] + [
            os.path.join(platform_dir, fn)
            for fn in sorted(os.listdir(platform_dir))
            if fn.endswith(".py")
        ]
        for path, tree in _iter_ast_trees(files):
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name.startswith(
                                "durable_persistence.storage"):
                            violations.append((path, alias.name))
                elif isinstance(node, ast.ImportFrom):
                    if (node.module or "").startswith(
                            "durable_persistence.storage"):
                        violations.append((path, node.module))
        assert violations == []


class TestBehavioralNegatives:
    def test_import_creates_no_filesystem_artifacts(
            self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        sys.path.insert(0, _REPO_ROOT)
        for name in ("durable_persistence",
                     "durable_persistence.storage",
                     "durable_persistence.storage.initialize",
                     "durable_persistence.storage.discovery"):
            module = importlib.import_module(name)
            assert module is not None
        assert list(os.listdir(tmp_path)) == []

    def test_discovery_leaves_store_byte_identical(
            self, fake_api, storage_scope):
        # Поведенческое подтверждение: discovery не меняет состояние.
        from durable_persistence.storage import (
            INITIALIZE_NEW,
            discover_storage,
            init_storage,
        )
        path = storage_scope()
        init_storage(path, mode=INITIALIZE_NEW, api=fake_api)
        before = _tree_state(path)
        discover_storage(path, api=fake_api)
        assert _tree_state(path) == before

    def test_no_automatic_init_on_missing_manifest(
            self, fake_api, storage_scope):
        from durable_persistence.storage import (
            StorageFormatMissingError,
            discover_storage,
        )
        path = storage_scope()
        os.mkdir(path)
        with pytest.raises(StorageFormatMissingError):
            discover_storage(path, api=fake_api)
        assert os.listdir(path) == []


def _tree_state(root):
    import hashlib
    state = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        rel = os.path.relpath(dirpath, root)
        state[rel] = sorted(dirnames), sorted(filenames)
        for fn in filenames:
            full = os.path.join(dirpath, fn)
            with open(full, "rb") as handle:
                state[os.path.join(rel, fn)] = (
                    hashlib.sha256(handle.read()).hexdigest(),)
    return state
