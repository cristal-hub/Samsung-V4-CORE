# verification/h7_6_r2/test_negative_constraints.py
# SAMSUNG V4 CORE — H7.6 — R2 — НЕГАТИВНЫЙ/СТРУКТУРНЫЙ АУДИТ
# (ТЗ R2 §10; документ 3 §3.5; W-01/W-03/W-09/W-10/W-11 матрицы)
#
# Двухуровневая проверка (ТЗ R2 §10: не только grep):
#   A. СТРУКТУРНЫЙ аудит production-кода durable_persistence/**
#      (текстовый + AST): запрещённые API/конструкции отсутствуют.
#   B. ПОВЕДЕНЧЕСКИЙ аудит: отсутствие fallback/перезаписи/удаления
#      подтверждается исполнением примитива в отказных сценариях.
#
# Зона скана — ТОЛЬКО production-путь durable_persistence/**;
# тестовый код verification/h7_6_r2/** не сканируется (там токены
# встречаются в негативных проверках правомерно).

import ast
import inspect
import os

import pytest

from durable_persistence import (
    StorageIOError,
    WriteOnceViolationError,
    durable_write_once,
)

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
_PROD_ROOT = os.path.join(_REPO_ROOT, "durable_persistence")

pytestmark = pytest.mark.h7_6_r2

# --- запрещённые токены (ТЗ R2 §10; документ 3 §3.5) ------------------------
FORBIDDEN_TOKENS = [
    # перезапись/замена существующего объекта
    "os.replace",
    "MOVEFILE_REPLACE_EXISTING",
    "os.rename",
    "MoveFile",
    # альтернативные disposition записи
    "CREATE_ALWAYS",
    "OPEN_ALWAYS",
    "TRUNCATE_EXISTING",
    "OPEN_EXISTING",
    # смешивание HANDLE/fd и CRT
    "get_osfhandle",
    "_open_osfhandle",
    "msvcrt",
    "os.fdopen",
    # temp-посредники и инфраструктура обхода
    ".tmp",
    "tempfile",
    "NamedTemporaryFile",
    "shutil",
    "rmtree",
    # авто-удаление артефактов примитивом
    "os.remove",
    "os.unlink",
    # перекрытие флагов/доступов, меняющие контракт
    "FILE_FLAG_OVERLAPPED",
    "FILE_FLAG_DELETE_ON_CLOSE",
    "GENERIC_READ",
    "FILE_ATTRIBUTE_TEMPORARY",
    # скрытая асинхронность/потоки в примитиве
    "FILE_FLAG_NO_BUFFERING",
]

# Фразы-оверclaims (ТЗ R2 §11 — запрещённые формулировки долговечности).
FORBIDDEN_DURABILITY_CLAIMS = [
    "гарантированно долговечн",
    "гарантированно долговечная запись",
    "гарантированно сохранён",
    "гарантированно сохранен",
    "файл гарантированно сохранён после отключения питания",
    "FlushFileBuffers гарантирует сохранность имени",
    "CloseHandle подтверждает durability",
    "гарантирует сохранность имени файла",
    "namespace durability доказана",
    "namespace durability гарантирован",
    "proven durable",
    "guaranteed durable",
]

# Обязательная честная формулировка присутствует (ТЗ R2 §11).
REQUIRED_HONEST_PHRASE_FRAGMENTS = [
    "UNPROVEN (U9)",
    "R8-B",
]

# AST-запреты: имена модулей, импорт которых запрещён в production.
FORBIDDEN_IMPORT_MODULES = {"msvcrt", "shutil", "tempfile", "win32file",
                            "win32api", "pywintypes"}

# AST-запреты: вызовы атрибутов в production-коде.
FORBIDDEN_CALL_ATTRS = {"replace", "rename", "remove", "unlink",
                        "rmtree", "get_osfhandle", "_open_osfhandle",
                        "fdopen", "truncate"}


def _production_python_files():
    found = []
    for dirpath, _dirnames, filenames in os.walk(_PROD_ROOT):
        for fn in sorted(filenames):
            if fn.endswith(".py"):
                found.append(os.path.join(dirpath, fn))
    return sorted(found)


def _r2_owned_production_files():
    """R2-owned production surface (H76-TEST-HARNESS-CORRECTION-01 §6).

    Ровно та production-поверхность, которая принадлежит этапу R2:
      * durable_persistence/platform/** (примитив write-once, ошибки,
        retry, NTFS-проверка, kernel32-адаптер);
      * корневой durable_persistence/__init__.py (принадлежность R2
        подтверждена по шапке модуля: "Этап R2: ТОЛЬКО платформенный
        write-once примитив", __version__ = "R2", экспорт — только
        публичный API R2).

    Пакеты последующих этапов — storage/ (R3), flush/ (R4),
    recovery/ (R5) — НЕ принадлежат R2 и в recovery-границу R2 не
    входят: они легитимно содержат recovery-контракты и токены
    (RECOVERY_COMPLETE, RECOVERY_BLOCKED, H76-B-33N, H76-B-31N, …),
    что не означает реализацию recovery в R2. Используется ТОЛЬКО
    boundary-проверкой test_boundary_no_recovery_in_r2; общие
    структурные проверки R2 сохраняют прежнюю зону скана
    durable_persistence/** без изменений.
    """
    files = [os.path.join(_PROD_ROOT, "__init__.py")]
    platform_dir = os.path.join(_PROD_ROOT, "platform")
    for dirpath, _dirnames, filenames in os.walk(platform_dir):
        for fn in sorted(filenames):
            if fn.endswith(".py"):
                files.append(os.path.join(dirpath, fn))
    return sorted(files)


def _iter_ast_trees():
    for path in _production_python_files():
        with open(path, "r", encoding="utf-8") as fh:
            tree = ast.parse(fh.read(), filename=path)
        yield path, tree


class TestStructuralForbiddenAPIs:
    def test_production_files_exist(self):
        files = _production_python_files()
        assert len(files) >= 5  # errors/windows_api/retry/ntfs/primitive + __init__

    def test_no_forbidden_tokens_in_production_sources(self):
        violations = []
        for path in _production_python_files():
            with open(path, "r", encoding="utf-8") as fh:
                source = fh.read()
            for token in FORBIDDEN_TOKENS:
                if token in source:
                    violations.append((os.path.relpath(path, _REPO_ROOT),
                                       token))
        assert violations == []

    def test_no_forbidden_imports_ast(self):
        violations = []
        for path, tree in _iter_ast_trees():
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        root = alias.name.split(".")[0]
                        if root in FORBIDDEN_IMPORT_MODULES:
                            violations.append((path, alias.name))
                elif isinstance(node, ast.ImportFrom):
                    root = (node.module or "").split(".")[0]
                    if root in FORBIDDEN_IMPORT_MODULES:
                        violations.append((path, node.module))
        assert violations == []

    def test_no_forbidden_calls_ast(self):
        violations = []
        for path, tree in _iter_ast_trees():
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and \
                        isinstance(node.func, ast.Attribute):
                    if node.func.attr in FORBIDDEN_CALL_ATTRS:
                        violations.append((
                            os.path.relpath(path, _REPO_ROOT),
                            node.func.attr,
                        ))
        assert violations == []

    def test_production_has_no_pytest_dependency(self):
        violations = []
        for path, tree in _iter_ast_trees():
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name.split(".")[0] == "pytest":
                            violations.append(path)
                elif isinstance(node, ast.ImportFrom) and \
                        (node.module or "").split(".")[0] == "pytest":
                    violations.append(path)
        # fault-injection seam не встраивает тестовый фреймворк.
        assert violations == []

    def test_retry_only_in_create_path(self):
        # Ретраи существуют ТОЛЬКО в retry-модуле шага 1; WriteFile/
        # FlushFileBuffers/CloseHandle не имеют retry-конструкций.
        from durable_persistence.platform import retry
        import inspect
        retry_source = inspect.getsource(retry)
        assert "backoff" in retry_source
        for module_name in ("durable_write_once", "windows_api", "ntfs"):
            module = __import__(
                f"durable_persistence.platform.{module_name}",
                fromlist=["module"],
            )
            source = inspect.getsource(module)
            assert "backoff" not in source.lower(), module_name
            assert "RetryPolicy" not in source or module_name == "retry"


class TestDurabilityClaims:
    def test_no_durability_overclaims_in_production(self):
        violations = []
        for path in _production_python_files():
            with open(path, "r", encoding="utf-8") as fh:
                source = fh.read().lower()
            for phrase in FORBIDDEN_DURABILITY_CLAIMS:
                if phrase in source:
                    violations.append(
                        (os.path.relpath(path, _REPO_ROOT), phrase)
                    )
        assert violations == []

    def test_honest_u9_formulation_present(self):
        # ТЗ R2 §11: допустимая формулировка с U9/R8-B оговорками
        # обязана присутствовать в документации примитива.
        from durable_persistence import platform
        source = ""
        for fname in ("__init__.py", "durable_write_once.py"):
            path = os.path.join(os.path.dirname(platform.__file__), fname)
            with open(path, "r", encoding="utf-8") as fh:
                source += fh.read()
        for fragment in REQUIRED_HONEST_PHRASE_FRAGMENTS:
            assert fragment in source, fragment

    def test_w_gamma_wording_in_primitive_docstring(self):
        import importlib
        dw_mod = importlib.import_module(
            "durable_persistence.platform.durable_write_once"
        )
        doc = inspect.getdoc(dw_mod.durable_write_once) or ""
        assert "namespace durability" in doc.lower()
        assert "UNPROVEN" in doc
        assert "R8-B" in doc


class TestBehavioralNegatives:
    def test_os_replace_never_invoked_behaviorally(
            self, tmp_path, fake_api, monkeypatch):
        # Поведенческое подтверждение §10: даже при доступности
        # запрещённых API примитив их не вызывает.
        import durable_persistence.platform.durable_write_once as dw_mod
        sentinel_hits = []

        def _forbidden(*args, **kwargs):
            sentinel_hits.append((args, kwargs))
            raise AssertionError("forbidden API invoked")

        monkeypatch.setattr(os, "replace", _forbidden)
        monkeypatch.setattr(os, "rename", _forbidden)
        monkeypatch.setattr(os, "remove", _forbidden)
        monkeypatch.setattr(os, "unlink", _forbidden)
        # Прямая проверка модуля примитива: ссылки на os.replace/
        # os.rename отсутствуют и на уровне функций модуля.
        assert not hasattr(dw_mod, "replace")

        # Успешный путь.
        durable_write_once(str(tmp_path), "bh-ok.json", b"payload\n",
                           _api=fake_api)
        # Отказные пути.
        fake_api.queue_failure("write_file", 21)
        with pytest.raises(StorageIOError):
            durable_write_once(str(tmp_path), "bh-fail.json", b"p",
                               _api=fake_api)
        fake_api.queue_failure("create_file_w", 80)
        with pytest.raises(WriteOnceViolationError):
            durable_write_once(str(tmp_path), "bh-ok.json", b"p2",
                               _api=fake_api)
        assert sentinel_hits == []

    def test_partial_file_survives_untouched(self, tmp_path, fake_api):
        # Авто-удаление/исправление частичного файла запрещено (ТЗ R2
        # §3.2): после отказа файл существует с исходным содержимым.
        fake_api.queue_failure("write_file", ("partial", 3))
        with pytest.raises(StorageIOError):
            durable_write_once(str(tmp_path), "surv.json", b"ABCDEFG",
                               _api=fake_api)
        assert (tmp_path / "surv.json").read_bytes() == b"ABC"
        # И после повторной попытки записи — то же состояние.
        with pytest.raises(WriteOnceViolationError):
            durable_write_once(str(tmp_path), "surv.json", b"ZZZ",
                               _api=fake_api)
        assert (tmp_path / "surv.json").read_bytes() == b"ABC"
        assert sorted(os.listdir(tmp_path)) == ["surv.json"]

    def test_no_temp_files_created_in_any_scenario(
            self, tmp_path, fake_api):
        scenarios = [
            ("ok", b"ok-payload"),
        ]
        for name, payload in scenarios:
            durable_write_once(str(tmp_path), name, payload,
                               _api=fake_api)
        # Отказный сценарий.
        fake_api.queue_failure("write_file", 21)
        with pytest.raises(StorageIOError):
            durable_write_once(str(tmp_path), "tmp-check.json", b"p",
                               _api=fake_api)
        # В каталоге только артефакты с финальными именами; никаких
        # имён-посредников (никаких *.tmp/*.bak/*.part/скрытых).
        entries = sorted(os.listdir(tmp_path))
        assert entries == ["ok", "tmp-check.json"]
        for entry in entries:
            assert not entry.startswith(".")
            assert not entry.endswith((".tmp", ".bak", ".part"))

    def test_write_sequence_exactly_once_per_call(self, tmp_path, fake_api):
        # Ни один шаг §3.1 не выполняется дважды в рамках вызова.
        durable_write_once(str(tmp_path), "seq.json", b"x", _api=fake_api)
        seq = fake_api.sequence()
        assert seq.count("create_file_w") == 1
        assert seq.count("write_file") == 1
        assert seq.count("flush_file_buffers") == 1
        assert seq.count("close_handle") == 1
        assert seq == ["create_file_w", "write_file",
                       "flush_file_buffers", "close_handle"]


class TestTW7ExternalModificationContext:
    def test_external_content_change_alters_content_hash(
            self, tmp_path, fake_api):
        # T-W7 (документ 3 §6): изменение содержимого существующего
        # артефакта меняет его content-hash. ГРАНИЦА R2: классификация
        # несоответствия (BLOCKED, H76-B-33N) — будущий R5; recovery в
        # R2 НЕ реализован и не имитируется. Здесь фиксируется только
        # чувствительность content-hash как фундамент будущей
        # hash-верификации (документ 2 §7).
        import hashlib

        target = tmp_path / "tw7-ack-000001.json"
        payload = b'{"ack":"v1","sha":"fixed"}\n'
        durable_write_once(str(tmp_path), "tw7-ack-000001.json",
                           payload, _api=fake_api)

        original_hash = hashlib.sha256(target.read_bytes()).hexdigest()
        assert original_hash == hashlib.sha256(payload).hexdigest()

        # Внешняя модификация содержимого (вне примитива).
        tampered = b'{"ack":"v1","sha":"TAMPERED"}\n'
        with open(target, "wb") as fh:
            fh.write(tampered)

        modified_hash = hashlib.sha256(target.read_bytes()).hexdigest()
        assert modified_hash != original_hash
        assert modified_hash == hashlib.sha256(tampered).hexdigest()

        # Write-once примитив откажет в записи поверх изменённого
        # артефакта (защита имени продолжается контрактом CREATE_NEW).
        with pytest.raises(WriteOnceViolationError):
            durable_write_once(str(tmp_path), "tw7-ack-000001.json",
                               payload, _api=fake_api)

    def test_boundary_no_recovery_in_r2(self):
        # Структурная граница: production-поверхность R2 не содержит
        # recovery-механики (R5) и её имитации.
        #
        # ОБЛАСТЬ СКАНА (исправление H76-TEST-HARNESS-CORRECTION-01 §6):
        # ТОЛЬКО R2-owned production surface (_r2_owned_production_files:
        # durable_persistence/platform/** + корневой __init__.py).
        # Прежний скан всего durable_persistence/** захватывал пакеты
        # последующих этапов (storage/ R3, flush/ R4, recovery/ R5),
        # которые легитимно содержат recovery-контракты и токены
        # (RECOVERY_COMPLETE, RECOVERY_BLOCKED, H76-B-33N, H76-B-31N,
        # …) — это НЕ означает реализацию recovery в R2. Запрещённые
        # токены и семантика проверки НЕ ослаблены: на R2-owned коде
        # действует тот же полный перечень.
        violations = []
        for path in _r2_owned_production_files():
            with open(path, "r", encoding="utf-8") as fh:
                source = fh.read()
            for token in ("RECOVERY_COMPLETE", "RECOVERY_BLOCKED",
                          "recovery_session", "H76-B-33N",
                          "H76-B-31N", "verify_gate"):
                if token in source:
                    violations.append((os.path.relpath(path, _REPO_ROOT),
                                       token))
        assert violations == []


class TestRecoveryBoundaryScanScope:
    """Явное подтверждение области скана recovery-границы R2
    (H76-TEST-HARNESS-CORRECTION-01 §6): проверяется РОВНО
    production-поверхность, принадлежащая R2, — без захвата пакетов
    последующих этапов и без ослабления самой границы."""

    def test_boundary_scan_scope_is_r2_owned_surface(self):
        # Область скана boundary-проверки — непустая и состоит ТОЛЬКО
        # из корневого __init__.py и модулей durable_persistence/platform.
        files = _r2_owned_production_files()
        assert files
        primitive = os.path.join(_PROD_ROOT, "platform",
                                 "durable_write_once.py")
        assert primitive in files  # граница не вырождается в пустую
        for path in files:
            rel = os.path.relpath(path, _PROD_ROOT)
            allowed = (rel == "__init__.py"
                       or rel.startswith("platform" + os.sep))
            assert allowed, (path, "вне R2-owned production surface")

    def test_boundary_scope_is_subset_of_full_production_scan(self):
        # Область recovery-границы — строгое подмножество общей
        # структурной зоны durable_persistence/**: общие структурные
        # проверки R2 НЕ сужались, сужена ТОЛЬКО recovery-граница.
        boundary = set(_r2_owned_production_files())
        full = set(_production_python_files())
        assert boundary
        assert full
        assert boundary.issubset(full)

    def test_later_stage_packages_excluded_from_boundary_scan(self):
        # Пакеты последующих этапов, ЕСЛИ они присутствуют в
        # production-пакете (R3/R4/R5 поставлены), НЕ входят в
        # recovery-границу R2: их recovery-контракты легитимны.
        boundary = set(_r2_owned_production_files())
        excluded_any = False
        for stage in ("storage", "flush", "recovery"):
            stage_dir = os.path.join(_PROD_ROOT, stage)
            if not os.path.isdir(stage_dir):
                continue  # этап ещё не поставлен — исключать нечего
            stage_files = {
                os.path.join(dirpath, fn)
                for dirpath, _dirs, fns in os.walk(stage_dir)
                for fn in fns if fn.endswith(".py")
            }
            assert stage_files, stage
            assert boundary.isdisjoint(stage_files), stage
            excluded_any = True
        # В эталонной поставке H7.6 пакеты R3/R4/R5 присутствуют:
        # проверка осмысленна, а не вырождена (если репозиторий
        # частичен, осмысленность обеспечивает предыдущий тест —
        # примитив R2 в области скана).
        assert excluded_any

    def test_full_production_scan_retains_general_checks_scope(self):
        # Общие структурные проверки R2 (запрещённые API/импорты,
        # overclaims) продолжают сканировать ВЕСЬ production-пакет:
        # зона их проверки включает R2-owned поверхность и пакеты
        # последующих этапов (прежняя семантика без изменений).
        full = _production_python_files()
        assert os.path.join(_PROD_ROOT, "platform",
                            "durable_write_once.py") in full
        for stage in ("storage", "flush", "recovery"):
            stage_dir = os.path.join(_PROD_ROOT, stage)
            if os.path.isdir(stage_dir):
                assert any(p.startswith(stage_dir) for p in full), stage
