# verification/h7_6_r5/test_failclosed_readonly.py
# SAMSUNG V4 CORE — H7.6 — R5 — ТЕСТЫ G: FAIL-CLOSED / READ-ONLY
# (ТЗ §17.G; включая структурный AST-аудит запрещённых операций)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY.
# Тестовый код пишет ТОЛЬКО в собственные синтетические хранилища;
# production-пакет durable_persistence/recovery проверяется НА
# ЗАПРЕЩЁННЫЕ ОПЕРАЦИИ (read-only инвариант).

import ast
import os

import pytest

from verification.h7_6_r5.conftest import (
    drop_final_newline,
    flush_cycles,
    read_json,
    run_recovery,
    tree_snapshot,
    write_document,
    write_raw,
)
from durable_persistence.recovery import (
    RECOVER_EXISTING,
    RECOVERY_STATES,
    STATES_EXECUTED_R5,
    STATES_PENDING_R5,
    RecoveryOutcome,
)

_PRODUCTION_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))),
    "durable_persistence", "recovery")

_FORBIDDEN_CALLS = {
    "durable_write_once",
    "init_storage",
    "open",
    "os.replace",
    "os.rename",
    "os.remove",
    "os.unlink",
    "os.rmdir",
    "os.mkdir",
    "os.makedirs",
    "shutil.copyfile",
    "shutil.copytree",
    "shutil.move",
    "shutil.rmtree",
}
_ALLOWED_OPEN_MODES = {"rb", "r"}
# H2 validators — ПРИНЯТАЯ публичная база (документ 4 §0.1: stdlib +
# H2 validators + durable_persistence); запрещены слои-потребители и
# broker/live/execution-активация.
_FORBIDDEN_MODULES = (
    "virtual_execution", "virtual_position", "audit_ledger",
    "execution_audit_glue", "broker", "live",
)
_FORBIDDEN_ATTR_WRITES = {"write", "truncate", "writelines"}


def _production_sources():
    names = sorted(os.listdir(_PRODUCTION_DIR))
    return [(name, os.path.join(_PRODUCTION_DIR, name))
            for name in names if name.endswith(".py")]


# Коррекция R7-A (R5-C): РОВНО десять модулей плана R5 §16.3. Позже
# принятые этапы легитимно добавили в recovery/ модули replay.py (R6)
# и crosslayer.py (R7); они не подлежат классификации R5 и аудируются
# собственными наборами R6/R7.
_R5_OWNED_MODULES = (
    "__init__.py",
    "ack_chain.py",
    "discovery.py",
    "engine.py",
    "errors.py",
    "metadata_bind.py",
    "report.py",
    "results.py",
    "segment_inventory.py",
    "tail_classification.py",
)


def _r5_owned_sources():
    """Источник аудита G62/G63: РОВНО R5-owned модули. Fail-closed:
    отсутствие любого из десяти модулей плана §16.3 — отказ."""
    sources = dict(_production_sources())
    missing = [name for name in _R5_OWNED_MODULES
               if name not in sources]
    assert missing == [], f"R5-owned modules missing: {missing}"
    return [(name, sources[name]) for name in sorted(_R5_OWNED_MODULES)]


def _call_name(node):
    func = node.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        prefix = ""
        if isinstance(func.value, ast.Name):
            prefix = func.value.id + "."
        return prefix + func.attr
    return None


def _iter_calls(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            yield node


def test_G63_structural_ast_audit_read_only():
    """G63 (и §19 ТЗ): структурный AST-аудит — production R5 не содержит
    запрещённых операций: ни durable_write_once, ни init_storage, ни
    записи/удаления/переименования/замены; open — ТОЛЬКО на чтение
    ('rb'/'r'); никаких импортов write-поверхностей и слоёв."""
    sources = _r5_owned_sources()
    assert len(sources) == 10  # РОВНО 10 модулей плана §16.3
    for name, path in sources:
        with open(path, "r", encoding="utf-8") as handle:
            source = handle.read()
        tree = ast.parse(source, filename=name)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    assert root not in _FORBIDDEN_MODULES, (
                        f"{name}: forbidden import {alias.name}")
                    assert alias.name != "durable_write_once", name
            if isinstance(node, ast.ImportFrom):
                module = node.module or ""
                root = module.split(".")[0]
                if root in _FORBIDDEN_MODULES and \
                        module != "durable_persistence.flush.segment_store" \
                        and not module.startswith("durable_persistence"):
                    raise AssertionError(
                        f"{name}: forbidden import from {module}")
                assert module != "durable_persistence.platform." \
                    "durable_write_once", name
            if isinstance(node, ast.Call):
                call_name = _call_name(node)
                if call_name == "open":
                    modes = [kw.value for kw in node.keywords
                             if kw.arg == "mode"]
                    positional = [arg.value for arg in node.args
                                  if isinstance(arg, ast.Constant)
                                  and isinstance(arg.value, str)]
                    modes += positional[1:]
                    for mode in modes:
                        assert mode in _ALLOWED_OPEN_MODES, (
                            f"{name}: open mode {mode!r} is a write mode")
                else:
                    assert call_name not in _FORBIDDEN_CALLS, (
                        f"{name}: forbidden call {call_name}")
            if isinstance(node, ast.Attribute) and node.attr in \
                    _FORBIDDEN_ATTR_WRITES:
                # write-атрибуты недопустимы (файловые объекты/хеши)
                raise AssertionError(
                    f"{name}: forbidden attribute .{node.attr}")


def test_G62_no_broker_live_execution_imports():
    """G62: никаких broker/live/execution-activation импортов в
    production R5 (план §16.4 п.2). Коррекция R7-A (R5-C): скан
    применяется к РОВНО R5-owned модулям (план §16.3); ограничения
    на них сохранены без исключений; replay.py (R6) и crosslayer.py
    (R7) аудируются собственными наборами."""
    for name, path in _r5_owned_sources():
        with open(path, "r", encoding="utf-8") as handle:
            tree = ast.parse(handle.read(), filename=name)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith(
                        ("virtual_execution", "virtual_position",
                         "audit_ledger", "execution_audit_glue")), name
            if isinstance(node, ast.ImportFrom):
                module = node.module or ""
                assert not module.startswith(
                    ("virtual_execution", "virtual_position",
                     "audit_ledger", "execution_audit_glue",
                     "broker", "live")), name


def test_G57_no_write_api_calls_at_runtime(make_cycle, fake_api):
    """G57: никаких вызовов write API при recovery: примитив R2
    (CreateFileW) ни разу не вызывается run_recovery (валидный и
    BLOCKED-прогоны)."""
    cycle = make_cycle("r5-g57")
    flush_cycles(cycle, [{"pj": 2, "ej": 2, "aj": 2},
                         {"pj": 1, "ej": 1, "aj": 1}])
    calls_before = fake_api.create_calls
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.boundary_validated is True
    assert fake_api.create_calls == calls_before
    # BLOCKED-прогон тоже без записей
    drop_final_newline(cycle.root_path, "acks", "ack-000002.json")
    drop_final_newline(cycle.root_path, "metadata", "metadata-000002.json")
    calls_before = fake_api.create_calls
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert fake_api.create_calls == calls_before


def test_G58_storage_hash_identical_before_after(make_cycle, fake_api):
    """G58: хэш ВСЕХ файлов хранилища до и после recovery идентичен
    (валидный прогон и BLOCKED-прогоны)."""
    cycle = make_cycle("r5-g58")
    flush_cycles(cycle, [{"pj": 2, "ej": 2, "aj": 2},
                         {"pj": 1, "ej": 1, "aj": 1}])
    before = tree_snapshot(cycle.root_path)
    run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert tree_snapshot(cycle.root_path) == before
    # частичный ack (N-07(в)) — тоже ноль мутаций
    drop_final_newline(cycle.root_path, "acks", "ack-000002.json")
    before = tree_snapshot(cycle.root_path)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.boundary_validated is True
    assert tree_snapshot(cycle.root_path) == before


def test_G59_no_new_files_or_directories(make_cycle, fake_api):
    """G59: никаких новых файлов и каталогов после recovery."""
    cycle = make_cycle("r5-g59")
    flush_cycles(cycle, [{"pj": 1, "ej": 1, "aj": 1}])
    before = tree_snapshot(cycle.root_path)
    run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert set(tree_snapshot(cycle.root_path)) == set(before)


def test_G52_n2_error_blocks_n3_n4(make_cycle, fake_api):
    """G52: любая ошибка N2 блокирует N3/N4 (счётчики честные)."""
    cycle = make_cycle("r5-g52")
    flush_cycles(cycle, [{"pj": 1, "ej": 1, "aj": 1},
                         {"pj": 1, "ej": 1, "aj": 1}])
    ack = read_json(cycle.root_path, "acks", "ack-000002.json")
    ack["ack_schema_version"] = 7
    write_document(cycle.root_path, "acks", "ack-000002.json",
                   document=ack)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.counters.acks_checked == 1
    assert report.counters.metadata_checked == 0
    assert report.counters.segments_checked == 0


def test_G53_n3_error_blocks_n4(make_cycle, fake_api):
    """G53: любая ошибка N3 блокирует N4."""
    cycle = make_cycle("r5-g53")
    flush_cycles(cycle, [{"pj": 1, "ej": 1, "aj": 1},
                         {"pj": 1, "ej": 1, "aj": 1}])
    meta = read_json(cycle.root_path, "metadata", "metadata-000002.json")
    meta["unexpected"] = 1
    write_document(cycle.root_path, "metadata", "metadata-000002.json",
                   document=meta)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.counters.metadata_checked == 1
    assert report.counters.segments_checked == 0


def test_G54_any_error_leads_to_blocked(make_cycle, fake_api):
    """G54: любая ошибка приводит к RECOVERY_BLOCKED (без частичного
    успеха)."""
    cycle = make_cycle("r5-g54")
    flush_cycles(cycle, [{"pj": 1, "ej": 1, "aj": 1},
                         {"pj": 1, "ej": 1, "aj": 1}])
    write_document(cycle.root_path, "acks", "ack-000002.json",
                   document=read_json(cycle.root_path, "acks",
                                      "ack-000002.json") |
                   {"prev_ack_sha256": None})
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.boundary_validated is False


def test_G55_no_blocked_to_complete_transition(make_cycle, fake_api):
    """G55: никаких переходов BLOCKED → COMPLETE без явного
    допустимого владельческого пути: состояние хранилища не меняется
    recovery-движком, повторный запуск даёт тот же BLOCKED."""
    cycle = make_cycle("r5-g55")
    flush_cycles(cycle, [{"pj": 1, "ej": 1, "aj": 1},
                         {"pj": 1, "ej": 1, "aj": 1}])
    drop_final_newline(cycle.root_path, "acks", "ack-000002.json")
    drop_final_newline(cycle.root_path, "metadata", "metadata-000002.json")
    for _ in range(3):
        report = run_recovery(cycle.root_path, RECOVER_EXISTING,
                              api=fake_api)
        assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        assert report.boundary_validated is False


def test_G56_no_recovery_complete_in_r5(make_cycle, fake_api):
    """G56: никакого RECOVERY_COMPLETE в R5: ни один отчёт не несёт
    значение RecoveryOutcome.RECOVERY_COMPLETE; закрытый enum не
    расширяется; full_protocol_outcome всегда None."""
    cycle = make_cycle("r5-g56")
    flush_cycles(cycle, [{"pj": 1, "ej": 1, "aj": 1}])
    reports = [
        run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api),
    ]
    drop_final_newline(cycle.root_path, "acks", "ack-000001.json")
    reports.append(run_recovery(cycle.root_path, RECOVER_EXISTING,
                                api=fake_api))
    for report in reports:
        assert report.outcome != RecoveryOutcome.RECOVERY_COMPLETE
        assert report.outcome in (None, RecoveryOutcome.RECOVERY_BLOCKED)
        assert report.full_protocol_outcome is None
        assert "RECOVERY_COMPLETE" in STATES_PENDING_R5
        assert report.states_pending == STATES_PENDING_R5
    assert {value.value for value in RecoveryOutcome} == \
        {"RECOVERY_COMPLETE", "RECOVERY_BLOCKED"}


def test_G60_report_determinism(make_cycle, fake_api):
    """G60: детерминизм отчёта при повторном запуске (включая
    N-07(в)-кандидата и BLOCKED)."""
    cycle = make_cycle("r5-g60")
    flush_cycles(cycle, [{"pj": 2, "ej": 1, "aj": 1},
                         {"pj": 1, "ej": 2, "aj": 1}])
    first = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    second = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert first == second
    drop_final_newline(cycle.root_path, "acks", "ack-000002.json")
    first = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    second = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert first == second


def test_G61_pi2_not_covered_stated(make_cycle, fake_api):
    """G61: PI-2 нигде не заявляется как доказанный; обязательная
    честная формулировка присутствует в каждом отчёте."""
    cycle = make_cycle("r5-g61")
    flush_cycles(cycle, [{"pj": 1, "ej": 1, "aj": 1}])
    report = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert any("PI-2" in s and "NOT COVERED" in s
               for s in report.honest_statements)
    write_raw(cycle.root_path, "stray.txt", payload=b"junk\n")
    blocked = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert any("PI-2" in s and "NOT COVERED" in s
               for s in blocked.honest_statements)


def test_G64_interrupted_recovery_restarts_from_startup(make_cycle,
                                                        fake_api):
    """G64: прерывание recovery и новый запуск с STARTUP: отказ домена
    → BLOCKED; повторный запуск с чистого STARTUP (никакого
    наследуемого состояния) → валидированная COMPLETE-граница."""
    cycle = make_cycle("r5-g64")
    flush_cycles(cycle, [{"pj": 2, "ej": 2, "aj": 2}])
    fake_api.queue_failure("get_volume_information_w", 50)
    interrupted = run_recovery(cycle.root_path, RECOVER_EXISTING,
                               api=fake_api)
    assert interrupted.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    fresh = run_recovery(cycle.root_path, RECOVER_EXISTING, api=fake_api)
    assert fresh.boundary_validated is True
    assert fresh.confirmed_generation == 1
    assert fresh.states_executed == STATES_EXECUTED_R5
    # закрытая модель состояний не расширяется
    assert len(RECOVERY_STATES) == 10
    assert set(STATES_EXECUTED_R5) | set(STATES_PENDING_R5) == \
        set(RECOVERY_STATES) - {"RECOVERY_BLOCKED"}
