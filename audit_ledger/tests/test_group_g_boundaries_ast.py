# audit_ledger/tests/test_group_g_boundaries_ast.py
# SAMSUNG V4 — STAGE H.7.4 IMPLEMENTATION. Группа G — ГРАНИЦЫ/AST
# (IMPLEMENTATION_ROADMAP §2 группа G; PUBLIC_API §5; AUDIT_RECORD_MODEL
# §9; IDEMPOTENCY §2 №7; прецедент групп G/I H.7.0/H.7.2.5/H.7.3).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.
#
# AST-гейты РЕАЛЬНО анализируют исходники (прецедент
# virtual_position/tests/test_group_g_boundaries_ast.py): каждый гейт
# парсит AST модулей audit_ledger и проверяется негативным кейсом
# (инъекция нарушения → гейт срабатывает). Плюс: observe("LEDGER")
# запрещён; закрытые словари (unknown → fail-closed); None-семантика;
# record_sha256=None для LEDGER без подстановок; запрет записи в
# слой-журналы; запрет импортов слоёв в ядре; состав пакета.

from __future__ import annotations

import ast
import os

import pytest

import audit_ledger as al

from al_test_helpers import (
    make_position_record,
    make_signal_record,
    make_transition_payload,
)
from conftest import GENESIS_10, RID

pytestmark = pytest.mark.infrastructure

_PACKAGE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Исполнительное ядро H.7.4 (без tests/)
CORE_MODULES = ("__init__", "dictionaries", "errors", "journal", "ledger",
                "model", "reconcile")

# Модули-исключения bootstrap'а (прецедент BOOTSTRAP_ONLY_MODULES
# virtual_position): __init__ подключает корень H.2 к sys.path
# (PUBLIC_API §2: audit_ledger → validators H.2 — единственный корень).
BOOTSTRAP_ONLY_MODULES = frozenset({"__init__"})

# Запрещённые импорты в ядре (PUBLIC_API §5.2; AL-10; AST-гейт):
FORBIDDEN_IMPORTS_STRICT = (
    # сети / брокеры / LIVE ORDERS / реальные деньги
    "socket", "ssl", "urllib", "http", "ftplib", "telnetlib", "smtplib",
    "asyncio", "requests", "websocket", "websockets", "httpx",
    "ccxt", "alpaca", "ibapi", "binance",
    # файловая система / persistence / процессы / секреты
    "pathlib", "shutil", "pickle", "subprocess", "os", "io", "glob",
    "env", "dotenv", "sqlite3", "csv", "zipfile", "tarfile",
    # системное время / случайность в identity-путях (PD-19; V-9=B)
    "datetime", "time", "random", "secrets", "uuid",
    # приватные internals и запрещённые направления (N-11; OD-6)
    "runtime_orchestration", "strategy_runtime", "candidate",
    "virtual_execution",
    # принятые слои: интерфейс — структурный протокол §4 (импорты
    # классов слоёв в ядре ЗАПРЕЩЕНЫ)
    "decision_engine", "decision_stream", "signal_interpretation",
    "risk_gate", "virtual_position", "audit_ledger_tests",
)

REPO_ROOT = os.path.dirname(_PACKAGE_DIR)

FORBIDDEN_CALLS = {"open", "eval", "exec", "compile", "input",
                   "__import__", "system", "popen", "remove", "unlink"}
ALLOWED_DUNDER_ATTRS = {"__init__", "__setattr__", "__name__", "__class__",
                        "__dict__", "__post_init__", "__all__"}

FORBIDDEN_MARKERS = ("FORCE_TRADE", "sandbox execution", "place_order",
                     "submit_order", "broker")
FORBIDDEN_PATTERNS = (r"\bLIVE\b", r"\bFORCE_TRADE\b")


def module_source(module_name: str) -> str:
    path = os.path.join(_PACKAGE_DIR, f"{module_name}.py")
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def parse_module(module_name: str) -> ast.Module:
    return ast.parse(module_source(module_name))


def iter_imports(tree: ast.Module):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                yield node.module.split(".")[0]


def iter_calls(tree: ast.Module):
    """Возвращает (is_attribute_call, name) для вызовов: отдельный учёт
    attribute-вызовов (напр., re.compile — легальный) и bare-вызовов
    (open/eval/exec — запрещены)."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name):
                yield (False, func.id)
            elif isinstance(func, ast.Attribute):
                yield (True, func.attr)


def iter_dunder_attrs(tree: ast.Module):
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and \
                node.attr.startswith("_") and \
                not node.attr.startswith("__"):
            yield node.attr


def inject_violation(module_name: str, violation: str) -> ast.Module:
    """Негативный кейс: инъекция нарушения в источник модуля → гейт
    обязан сработать (прецедент VPM)."""
    source = module_source(module_name)
    return ast.parse(source + "\n" + violation)


# --- AST-гейты --------------------------------------------------------------

def test_G1_no_forbidden_imports_in_kernel():
    for module in CORE_MODULES:
        tree = parse_module(module)
        allowed = FORBIDDEN_IMPORTS_STRICT if module not in \
            BOOTSTRAP_ONLY_MODULES else ()
        for imported in iter_imports(tree):
            if imported in allowed:
                pytest.fail(f"{module}: запрещённый импорт {imported!r} "
                            "(PUBLIC_API §5.2)")


def test_G1_negative_injection_import_detected():
    tree = inject_violation(
        "model", "import virtual_position  # injected violation")
    injected = {name for name in iter_imports(tree)
                if name in FORBIDDEN_IMPORTS_STRICT}
    assert "virtual_position" in injected  # гейт сработал бы


def test_G2_bootstrap_only_os_sys_in_init():
    """os/sys — ТОЛЬКО в bootstrap-модуле __init__ (прецедент
    decision_engine/__init__); прочее ядро — чисто."""
    for module in CORE_MODULES:
        tree = parse_module(module)
        roots = {name for name in iter_imports(tree)}
        if module in BOOTSTRAP_ONLY_MODULES:
            assert roots <= {"__future__", "os", "sys", "validators",
                             "audit_ledger", "typing", "dataclasses",
                             "types", "re", "math", "json", "hashlib"} \
                | set(), roots
        else:
            assert "os" not in roots and "sys" not in roots


def test_G3_no_file_io_clock_random_calls_in_kernel():
    clock_random_calls = ("now", "utcnow", "time_ns", "random",
                          "randint", "uuid4", "getenv", "environ")
    for module in CORE_MODULES:
        tree = parse_module(module)
        for is_attribute, call in iter_calls(tree):
            if not is_attribute:
                assert call not in FORBIDDEN_CALLS, (
                    f"{module}: запрещённый вызов {call!r}")
            assert call not in clock_random_calls, (
                f"{module}: запрещённый вызов {call!r} "
                "(часы/случайность/окружение — N-20/PD-19)")


def test_G3_negative_injection_call_detected():
    tree = inject_violation("journal", "_x = open('/tmp/x', 'w')")
    calls = {name for _attr, name in iter_calls(tree)}
    assert "open" in calls


def test_G4_no_private_access_to_upstream_packages():
    """S-12-зеркало: обращения к приватным атрибутам чужих объектов
    запрещены; собственные приватные поля (self._*) — допустимы."""
    for module in CORE_MODULES:
        tree = parse_module(module)
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and \
                    node.attr.startswith("_") and \
                    node.attr not in ALLOWED_DUNDER_ATTRS:
                value = node.value
                # self._* / cls._* / локальные underscore-поля модуля —
                # допустимы; обращения ВНЕ self на чужие приватные поля
                if isinstance(value, ast.Name) and value.id != "self":
                    assert not node.attr.startswith(("_records", "_journal",
                                                     "_chain")), \
                        f"{module}: приватный доступ к чужому полю " \
                        f"{node.attr!r}"


def test_G5_no_trading_markers():
    for module in CORE_MODULES:
        source = module_source(module)
        for marker in FORBIDDEN_MARKERS:
            assert marker not in source, \
                f"{module}: запрещённый маркер {marker!r}"
        import re
        for pattern in FORBIDDEN_PATTERNS:
            assert re.search(pattern, source) is None, \
                f"{module}: запрещённый паттерн {pattern!r}"


# --- WRC-R1 WS-C: классификация состава пакета ------------------------------
#
# Runner намеренно НЕ очищает существующие кеш-каталоги: дочерним
# pytest-процессам задаётся PYTHONDONTWRITEBYTECODE=1, но уже существующий
# __pycache__ (созданный любым предыдущим запуском Python) остаётся. Точная
# проверка состава через set(os.listdir()) при этом объявляла ложный FAIL
# из-за автогенерируемого артефакта, а не нарушения состава (первый
# Windows-прогон: audit_ledger 1 failed — test_G6_package_composition).
#
# Трёхстороннее разделение записей каталога:
#   * SOURCE — точное множество _EXPECTED_PACKAGE_ENTRIES (строгость
#     проверки сохранена без изменений);
#   * CACHE — строго определённые автогенерируемые артефакты Python:
#     ТОЛЬКО каталог __pycache__ (PEP 3147). Никакие другие имена не
#     исключаются: .pyc/.pyo на верхнем уровне, .pytest_cache,
#     IDE-артефакты, пользовательские файлы — нарушения;
#   * UNKNOWN — любые прочие записи: лишние и отсутствующие перечисляются
#     явно, FAIL сохраняется.

_EXPECTED_PACKAGE_ENTRIES = frozenset({
    "__init__.py", "dictionaries.py", "errors.py", "journal.py",
    "ledger.py", "model.py", "reconcile.py", "tests",
})

PYTHON_CACHE_PACKAGE_ENTRIES = frozenset({"__pycache__"})


def _composition_violations(entries):
    """Список нарушений состава пакета (пустой список = состав корректен).

    entries — фактические имена записей каталога пакета (без разделения
    файл/каталог: состав контролируется по именам, как и в исходной
    проверке set(os.listdir()))."""
    entries_set = set(entries)
    unexpected = sorted(
        entries_set - _EXPECTED_PACKAGE_ENTRIES - PYTHON_CACHE_PACKAGE_ENTRIES)
    missing = sorted(_EXPECTED_PACKAGE_ENTRIES - entries_set)
    violations = []
    if unexpected:
        violations.append(
            "лишние записи пакета (не source-записи и не строго определённые "
            "cache-артефакты): %s" % unexpected)
    if missing:
        violations.append("отсутствуют source-записи: %s" % missing)
    return violations


def test_G6_package_composition():
    """Состав пакета audit_ledger контролируется СТРОГО по исходным
    записям (WRC-R1 WS-C): __pycache__ не является частью исходного
    состава (автогенерируемый Python-кеш) и не вызывает ложный FAIL;
    любые неизвестные файлы/каталоги по-прежнему являются нарушением."""
    files = os.listdir(_PACKAGE_DIR)
    violations = _composition_violations(files)
    assert violations == []
    tests_dir = os.path.join(_PACKAGE_DIR, "tests")
    test_files = set(os.listdir(tests_dir))
    assert "conftest.py" in test_files
    assert "al_test_helpers.py" in test_files


def test_G6_no_cache_entries_composition_exact():
    """Без cache-артефактов состав совпадает с точным исходным множеством
    (поведение исходной проверки G6 сохранено)."""
    assert _composition_violations(sorted(_EXPECTED_PACKAGE_ENTRIES)) == []


def test_G6_pycache_entry_does_not_fail_composition():
    """__pycache__ (PEP 3147) не считается частью исходного состава:
    его наличие не является нарушением (ложный FAIL Windows-прогона
    устранён), при этом все source-записи остаются обязательными."""
    entries = sorted(_EXPECTED_PACKAGE_ENTRIES | {"__pycache__"})
    assert _composition_violations(entries) == []


def test_G6_unknown_foreign_file_fails_composition():
    """Неизвестный посторонний файл по-прежнему вызывает нарушение
    (никакого общего игнорирования неизвестных записей)."""
    entries = sorted(_EXPECTED_PACKAGE_ENTRIES | {"stray_notes.txt"})
    violations = _composition_violations(entries)
    assert any("stray_notes.txt" in v for v in violations)


def test_G6_unexpected_directory_fails_composition():
    """Неожиданный каталог (не tests, не __pycache__) — нарушение."""
    entries = sorted(_EXPECTED_PACKAGE_ENTRIES | {"extra_dir"})
    violations = _composition_violations(entries)
    assert any("extra_dir" in v for v in violations)


def test_G6_unexpected_source_file_fails_composition():
    """Недопустимый исходный файл (лишний .py в пакете) — нарушение:
    точность исходного состава не ослаблена."""
    entries = sorted(_EXPECTED_PACKAGE_ENTRIES | {"extra_module.py"})
    violations = _composition_violations(entries)
    assert any("extra_module.py" in v for v in violations)


def test_G6_top_level_bytecode_file_is_not_exempt():
    """Строгое определение cache-артефактов: .pyc на верхнем уровне пакета
    (вне __pycache__, PEP 3147) НЕ exempt — нарушение состава."""
    entries = sorted(_EXPECTED_PACKAGE_ENTRIES | {"model.pyc"})
    violations = _composition_violations(entries)
    assert any("model.pyc" in v for v in violations)


def test_G6_missing_source_entry_fails_composition():
    """Отсутствие source-записи — нарушение (потеря файла обнаруживается)."""
    entries = sorted(_EXPECTED_PACKAGE_ENTRIES - {"reconcile.py"})
    violations = _composition_violations(entries)
    assert any("reconcile.py" in v for v in violations)


# --- контрактные границы API -------------------------------------------------

def test_G10_observe_ledger_forbidden(ledger):
    """IDEMPOTENCY §2 №7: observe с layer="LEDGER" → AuditInputError
    (LEDGER-записи создаются ТОЛЬКО операциями Ledger'а; AL-TF-10)."""
    count = ledger.audit_count()
    with pytest.raises(al.AuditInputError):
        ledger.observe("LEDGER", {
            "record_index": 0, "kind": "ledger_chain_checkpoint",
            "runtime_instance_id": None, "payload": {},
            "record_sha256": None, "processing_timestamp": None})
    assert ledger.audit_count() == count
    # LEDGER-записи в дедуп-реестре отсутствуют; (LEDGER, None) запрещён
    assert all(layer != "LEDGER"
               for layer, _ in ledger._dedup_registry)
    assert ("LEDGER", None) not in ledger._dedup_registry


def test_G11_closed_dictionaries_unknown_fail_closed(
        ledger, signal_journal):
    """Закрытые словари: unknown layer/kind/source-значения →
    fail-closed (TF-19-зеркало); никакой пермиссивный дефолт."""
    with pytest.raises(al.AuditInputError):
        ledger.observe("UNKNOWN_LAYER", make_position_record())
    bad_kind = make_position_record()
    bad_kind["kind"] = "no_such_kind"
    with pytest.raises(al.AuditInputError):
        ledger.observe("POSITION", bad_kind)
    bad_kind2 = make_signal_record(signal_journal)
    bad_kind2["kind"] = "reset_unknown"
    with pytest.raises(al.AuditInputError):
        ledger.observe("SIGNAL", bad_kind2)
    # REPORT-уровень: неизвестные статус/причина/layer
    with pytest.raises(al.AuditInputError):
        al.ReconciliationReport(
            layer="POSITION", source_id=None, runtime_instance_id=None,
            status="UNKNOWN_STATUS", expected_digest="a" * 64,
            actual_digest="b" * 64, observed_count=0, source_count=0,
            checked_at_audit_index=-1)
    with pytest.raises(al.AuditInputError):
        al.ChainVerificationReport(status="BROKEN",
                                   broken_audit_index=0,
                                   reason_code="NO_SUCH_REASON")
    with pytest.raises(al.AuditInputError):
        al.ReconciliationReport(layer="NO_SUCH_LAYER", source_id=None,
                                runtime_instance_id=None, status="RECONCILED",
                                expected_digest="a" * 64,
                                actual_digest="b" * 64, observed_count=0,
                                source_count=0, checked_at_audit_index=-1)


def test_G12_none_semantics_no_substitution(ledger):
    """AL-6: отсутствие данных НЕ подменяется нулём/фиктивным значением
    (None-семантика verbatim)."""
    no_instance_record = {
        "record_index": 0, "kind": "transition", "source": "SIGNAL",
        "runtime_instance_id": None,
        "event_time": "2026-12-04T10:00:00Z",
        "payload": make_transition_payload(),
        "record_sha256": None, "processing_timestamp": None,
    }
    no_instance_record["record_sha256"] = \
        al.recompute_source_record_sha256("POSITION", no_instance_record)
    record = ledger.observe("POSITION", no_instance_record)
    assert record.runtime_instance_id is None
    assert record.event_id == "evt-2026-12-04-0007"  # извлечён честно
    # отсутствующий якорь → None (никогда 0/""-подстановка)
    diagnostic = {
        "record_index": 1, "kind": "position_evaluation_error",
        "source": "EVALUATION", "runtime_instance_id": None,
        "event_time": None,
        "payload": {"error": "boom"},
        "record_sha256": None, "processing_timestamp": None,
    }
    diagnostic["record_sha256"] = \
        al.recompute_source_record_sha256("POSITION", diagnostic)
    diagnostic_record = ledger.observe("POSITION", diagnostic)
    assert diagnostic_record.decision_sha256 is None
    assert diagnostic_record.event_id is None
    assert diagnostic_record.stream_epoch is None
    assert diagnostic_record.event_time is None
    assert diagnostic_record.processing_timestamp is None
    summary = dict(ledger.audit_summary())
    assert summary["count_without_instance"] == 2
    assert summary["by_runtime_instance_id"] == {}


def test_G13_ledger_records_sha256_none_no_fictitious(ledger):
    record = ledger.observe("POSITION", make_position_record())
    ledger.checkpoint()
    ledger.reconcile(al.audit_ledger if False else __import__(
        "al_test_helpers").JournalDigestSourceStub(
        (make_position_record(),), layer="POSITION"))
    for audit_record in ledger.audit_records():
        if audit_record.layer == "LEDGER":
            assert audit_record.record_sha256 is None
            assert "ledger_operation_id" in audit_record.payload
        else:
            assert audit_record.record_sha256 is not None


def test_G14_no_upstream_journal_writes(ledger, position_journal,
                                        signal_journal):
    """Ledger НИКУДА не пишет, кроме собственной chain (READ ONLY к
    слоям): журналы слоёв не меняются при observe/reconcile/
    checkpoint/verify_chain."""
    position_record = make_position_record()
    position_journal.append(
        kind="transition", source="SIGNAL", runtime_instance_id=RID,
        payload=make_transition_payload(),
        event_time="2026-12-04T10:00:00Z", processing_timestamp="ts")
    ledger.observe("POSITION", position_record)
    ledger.checkpoint()
    marker = make_signal_record(signal_journal)
    from al_test_helpers import SpyJournalDigestSource
    spy_position = SpyJournalDigestSource(position_journal)
    spy_signal = SpyJournalDigestSource(signal_journal)
    ledger.reconcile(spy_position)
    ledger.reconcile(spy_signal)
    allowed = {"all_records", "count", "count_for", "digest", "digest_for"}
    assert set(spy_position.calls_seen) <= allowed
    assert set(spy_signal.calls_seen) <= allowed
    # верификация layer-журнала публичными verify-методами источника
    # (PositionJournal/ReaderJournal несут verify_digest [ФАКТ];
    # SignalJournal — сравнением digest, вызовов мутаций нет)
    position_journal.verify_digest(position_journal.digest())
    assert signal_journal.digest() == signal_journal.digest_for(RID)
    assert position_journal.count() == 1
    assert signal_journal.count() == 1


def test_G15_kernel_does_not_import_layer_packages_on_disk():
    """Строковый скан ядра: НЕТ обратных/прямых импортов принятых
    пакетов в исходниках ядра (PUBLIC_API §5.2; N-11)."""
    for module in CORE_MODULES:
        source = module_source(module)
        for root in ("decision_engine", "runtime_orchestration",
                     "strategy_runtime", "candidate", "virtual_position",
                     "signal_interpretation", "risk_gate",
                     "decision_stream"):
            assert f"import {root}" not in source, \
                f"{module}: импорт {root!r} в ядре запрещён"
            assert f"from {root}" not in source, \
                f"{module}: from-импорт {root!r} в ядре запрещён"
