#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HE-P16 T-0 — самотесты regression runner'а (scripts/tests/test_run_regression.py).

Проверяют логику runner'а БЕЗ запуска реального regression:
используется инъецируемая функция исполнения (exec_fn) и временный
фиктивный корень репозитория. Реальный regression из самотестов
НЕ запускается (требование задания T-0 §2.3).

Запуск (из корня репозитория):
    py -3.11 -m pytest scripts/tests/test_run_regression.py
"""

from __future__ import annotations

import importlib.util
import io
import json
import os
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import run_regression as rr  # noqa: E402


# --------------------------------------------------------------------------- #
# Хелперы фиктивного окружения
# --------------------------------------------------------------------------- #


def make_fake_root(tmp_path: Path) -> Path:
    """Фиктивный корень с маркерами (файл + каталоги); идемпотентен."""
    root = tmp_path / "repo"
    root.mkdir(exist_ok=True)
    marker = root / rr.ROOT_MARKERS[0]
    if not marker.exists():
        marker.write_text("marker", encoding="utf-8")
    for marker_name in rr.ROOT_MARKERS[1:]:
        (root / marker_name).mkdir(exist_ok=True)
    return root


def suite(target: str, cwd: str = ".", suite_id: str | None = None, role: str = rr.ROLE_CORE) -> rr.Suite:
    sid = suite_id or ("suite_" + target.replace("/", "_").replace(" ", "_").replace(".", "_"))
    return rr.Suite(
        suite_id=sid,
        target=target,
        cwd=cwd,
        role=role,
        purpose="test suite",
        in_default_regression=True,
        exclude_reason="",
    )


def fake_exec_factory(outcomes: dict[str, tuple[int, str, str]] | None = None):
    """Фейковый exec_fn: возвращает заготовленный исход по suite_id."""

    def exec_fn(planned: rr.PlannedSuite, child_env: dict[str, str]) -> tuple[int, str, str, float]:
        assert child_env.get("PYTHONDONTWRITEBYTECODE") == "1", "дочерний процесс обязан получать PYTHONDONTWRITEBYTECODE=1"
        if outcomes is None:
            return 0, "3 passed in 0.01s", "", 0.01
        rc, out, err = outcomes[planned.suite.suite_id]
        return rc, out, err, 0.01

    return exec_fn


def run_simple(
    tmp_path: Path,
    suites,
    *,
    exec_fn=None,
    json_out: Path | None = None,
    skipped=(),
    stream=None,
    create_targets: bool = True,
):
    root = make_fake_root(tmp_path)
    if create_targets:
        for s in suites:
            (root / s.cwd / s.target).mkdir(parents=True, exist_ok=True)  # цели наборов существуют
    if exec_fn is None:
        exec_fn = fake_exec_factory()
    plan = rr.build_plan(root, suites, sys.executable)
    stream_arg = stream if stream is not None else io.StringIO()
    report = rr.execute_plan(
        plan,
        list(skipped),
        repo_root=root,
        runner_argv=("run_regression.py",),
        include_legacy=False,
        exec_fn=exec_fn,
        json_out=json_out,
        stream=stream_arg,
    )
    return report, root


# --------------------------------------------------------------------------- #
# Реестр наборов (статическая валидация, без запуска тестов)
# --------------------------------------------------------------------------- #


def test_registry_ids_unique_and_roles_valid():
    ids = [s.suite_id for s in rr.REGISTRY]
    assert len(ids) == len(set(ids)), "suite_id должны быть уникальны"
    for s in rr.REGISTRY:
        assert s.role in (rr.ROLE_CORE, rr.ROLE_VERIFICATION, rr.ROLE_LEGACY)
        assert s.purpose, "у каждого набора должно быть назначение"
        if s.in_default_regression:
            assert s.exclude_reason == ""


def test_registry_default_selection_22_core_plus_legacy_skip():
    selected, skipped = rr.select_suites(include_legacy=False)
    assert len(selected) == 22, "production regression = 14 CORE + 8 VERIFICATION"
    assert len(skipped) == 1 and skipped[0].suite_id == "candidate_legacy"
    selected_l, skipped_l = rr.select_suites(include_legacy=True)
    assert len(selected_l) == 23 and skipped_l == []


def test_registry_targets_exist_in_real_repo():
    """Все команды реестра соответствуют фактическим путям дерева (без запуска)."""
    real_root = SCRIPTS_DIR.parent
    for s in rr.REGISTRY:
        target = real_root / s.cwd / s.target
        assert target.exists(), "цель набора %s отсутствует: %s" % (s.suite_id, target)


def test_pytest_base_args_have_no_hidden_skips():
    forbidden = ("--ignore", "-k", "--deselect", "--deselect ", "--maxfail", "--co", "--collect-only")
    joined = " ".join(rr.PYTEST_BASE_ARGS)
    for token in forbidden:
        assert token not in joined, "в базовых аргументах pytest не допускаются скрытые фильтры: %s" % token


# --------------------------------------------------------------------------- #
# Формирование команд и quoting
# --------------------------------------------------------------------------- #


def test_plan_command_shape_and_cwd(tmp_path):
    root = make_fake_root(tmp_path)
    s = suite("some/tests")
    plan = rr.build_plan(root, [s], sys.executable)
    assert len(plan) == 1
    p = plan[0]
    assert p.argv == (sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "some/tests")
    assert p.cwd_abs == root.resolve()
    assert p.target_abs == (root / "some" / "tests").resolve()


def test_plan_command_cwd_respects_suite_cwd(tmp_path):
    root = make_fake_root(tmp_path)
    (root / "candidate").mkdir()
    s = suite("tests", cwd="candidate", suite_id="candidate_legacy")
    plan = rr.build_plan(root, [s], sys.executable)
    assert plan[0].cwd_abs == (root / "candidate").resolve()
    assert plan[0].argv[-1] == "tests"


def test_plan_command_display_quotes_spaces_windows_style(tmp_path):
    root = make_fake_root(tmp_path)
    s = suite("path with spaces/tests")
    plan = rr.build_plan(root, [s], sys.executable)
    display = plan[0].command_display
    assert '"path with spaces/tests"' in display, display
    # argv-форма остаётся авторитетной и не требует shell
    assert plan[0].argv[-1] == "path with spaces/tests"


def test_root_guard_rejects_wrong_cwd(tmp_path, monkeypatch):
    root = make_fake_root(tmp_path)
    monkeypatch.chdir(root / rr.ROOT_MARKERS[1])
    with pytest.raises(rr.RegressionConfigError):
        rr.detect_repo_root(SCRIPTS_DIR / "run_regression.py")


def test_root_guard_rejects_missing_markers(tmp_path):
    copy_path = tmp_path / "copied_runner.py"
    copy_path.write_text((SCRIPTS_DIR / "run_regression.py").read_text(encoding="utf-8"), encoding="utf-8")
    spec = importlib.util.spec_from_file_location("copied_runner", str(copy_path))
    module = importlib.util.module_from_spec(spec)
    sys.modules["copied_runner"] = module  # требуется для dataclasses при загрузке копии
    spec.loader.exec_module(module)  # __file__ = tmp/copied_runner.py -> root = tmp (без маркеров)
    with pytest.raises(module.RegressionConfigError):  # класс исключения копии модуля
        module.detect_repo_root()


# --------------------------------------------------------------------------- #
# Классификация PASS / FAIL / SKIP / NOT RUN
# --------------------------------------------------------------------------- #


def test_pass_and_fail_classification(tmp_path):
    outcomes = {
        "s_pass": (0, "12 passed in 0.10s", ""),
        "s_fail": (1, "5 passed, 1 failed in 0.10s", "short test summary info"),
    }
    report, _ = run_simple(
        tmp_path,
        [suite("a", suite_id="s_pass"), suite("b", suite_id="s_fail")],
        exec_fn=fake_exec_factory(outcomes),
    )
    statuses = {r.suite_id: r.status for r in report.results}
    assert statuses == {"s_pass": rr.STATUS_PASS, "s_fail": rr.STATUS_FAIL}
    assert report.summary["pass"] == 1 and report.summary["fail"] == 1
    assert report.summary["all_passed"] is False
    assert report.results[1].exit_code == 1
    assert report.results[1].parsed_counts["passed"] == 5
    assert report.results[1].parsed_counts["failed"] == 1
    assert rr.report_exit_code(report) == rr.EXIT_FAILURES


def test_exit_code_zero_only_when_all_pass(tmp_path):
    report, _ = run_simple(tmp_path, [suite("a"), suite("b")], exec_fn=fake_exec_factory())
    assert report.summary["all_passed"] is True
    assert rr.report_exit_code(report) == rr.EXIT_OK


def test_not_run_for_missing_target_with_diagnostics(tmp_path):
    report, _ = run_simple(tmp_path, [suite("does/not/exist", suite_id="s_missing")], create_targets=False)
    r = report.results[0]
    assert r.status == rr.STATUS_NOT_RUN
    assert r.exit_code is None
    assert "target_not_found" in r.reason
    assert report.summary["not_run"] == 1
    assert report.summary["all_passed"] is False
    assert rr.report_exit_code(report) == rr.EXIT_FAILURES


def test_no_false_pass_when_suite_not_run(tmp_path):
    """Незапущенный пакет НИКОГДА не считается PASS."""
    root = make_fake_root(tmp_path)
    (root / "a").mkdir()  # существует только цель s_ok
    report, _ = run_simple(
        tmp_path,
        [suite("a", suite_id="s_ok"), suite("missing", suite_id="s_missing")],
        exec_fn=fake_exec_factory(),
        create_targets=False,
    )
    by_id = {r.suite_id: r.status for r in report.results}
    assert by_id["s_missing"] == rr.STATUS_NOT_RUN
    assert by_id["s_missing"] != rr.STATUS_PASS
    assert report.summary["all_passed"] is False
    assert report.summary["pass"] == 1  # только реально запущенный


def test_skip_classification_with_reason(tmp_path):
    legacy = rr.Suite(
        suite_id="legacy",
        target="tests",
        cwd="candidate",
        role=rr.ROLE_LEGACY,
        purpose="legacy",
        in_default_regression=False,
        exclude_reason="LEGACY: документированная причина",
    )
    report, _ = run_simple(tmp_path, [suite("a")], skipped=[legacy])
    r = report.results[-1]
    assert r.status == rr.STATUS_SKIP
    assert "LEGACY" in r.reason
    assert r.exit_code is None
    assert report.summary["skip"] == 1
    # SKIP не участвует в all_passed ни как успех, ни как провал
    assert report.summary["all_passed"] is True


def test_execution_continues_after_failed_suite(tmp_path):
    outcomes = {
        "first": (1, "1 failed in 0.01s", ""),
        "second": (0, "7 passed in 0.01s", ""),
    }
    report, _ = run_simple(
        tmp_path,
        [suite("a", suite_id="first"), suite("b", suite_id="second")],
        exec_fn=fake_exec_factory(outcomes),
    )
    statuses = [r.status for r in report.results]
    assert statuses == [rr.STATUS_FAIL, rr.STATUS_PASS], "сбор результатов обязан продолжаться после отказа"


# --------------------------------------------------------------------------- #
# JSON-отчёт
# --------------------------------------------------------------------------- #


def test_json_report_written_and_valid(tmp_path):
    json_out = tmp_path / "report.json"
    root = make_fake_root(tmp_path)
    (root / "a").mkdir()
    report, _ = run_simple(
        tmp_path,
        [suite("a", suite_id="s_ok"), suite("missing", suite_id="s_missing")],
        json_out=json_out,
        create_targets=False,
    )
    assert json_out.exists()
    data = json.loads(json_out.read_text(encoding="utf-8"))
    assert data["schema_version"] == rr.SCHEMA_VERSION
    assert data["run"]["repo_root"]
    assert data["run"]["python_executable"]
    assert len(data["results"]) == 2
    ids = [r["suite_id"] for r in data["results"]]
    assert ids == ["s_ok", "s_missing"]
    by_id = {r["suite_id"]: r for r in data["results"]}
    assert by_id["s_ok"]["status"] == "PASS"
    assert by_id["s_missing"]["status"] == "NOT RUN"
    assert by_id["s_ok"]["command_argv"][0] == sys.executable
    assert by_id["s_ok"]["command_display"]
    assert by_id["s_ok"]["cwd"] == "."
    assert data["summary"]["all_passed"] is False
    assert data["summary"]["final_status"] == "FAIL"


def test_json_report_is_stable_sorted(tmp_path):
    json_out = tmp_path / "report.json"
    run_simple(tmp_path, [suite("a")], json_out=json_out)
    text1 = json_out.read_text(encoding="utf-8")
    data = json.loads(text1)
    assert text1 == json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


# --------------------------------------------------------------------------- #
# Прерывание (Ctrl+C)
# --------------------------------------------------------------------------- #


def test_interrupt_marks_current_and_remaining_not_run(tmp_path):
    def interrupting_exec(planned, child_env):
        if planned.suite.suite_id == "s_second":
            raise KeyboardInterrupt()
        return 0, "2 passed in 0.01s", "", 0.01

    report, _ = run_simple(
        tmp_path,
        [suite("a", suite_id="s_first"), suite("b", suite_id="s_second"), suite("c", suite_id="s_third")],
        exec_fn=interrupting_exec,
    )
    statuses = {r.suite_id: (r.status, r.reason) for r in report.results}
    assert statuses["s_first"][0] == rr.STATUS_PASS
    assert statuses["s_second"][0] == rr.STATUS_NOT_RUN
    assert "interrupted_by_user" in statuses["s_second"][1]
    assert statuses["s_third"][0] == rr.STATUS_NOT_RUN
    assert statuses["s_third"][1] == "not_started_after_interrupt"
    assert report.summary["interrupted"] is True
    assert report.summary["interrupted_at_suite"] == "s_second"
    assert report.summary["all_passed"] is False
    assert rr.report_exit_code(report) == rr.EXIT_INTERRUPTED


def test_interrupt_still_writes_json(tmp_path):
    json_out = tmp_path / "interrupted.json"

    def interrupting_exec(planned, child_env):
        raise KeyboardInterrupt()

    report, _ = run_simple(
        tmp_path,
        [suite("a"), suite("b")],
        exec_fn=interrupting_exec,
        json_out=json_out,
    )
    assert json_out.exists()
    data = json.loads(json_out.read_text(encoding="utf-8"))
    assert data["summary"]["interrupted"] is True
    assert all(r["status"] == "NOT RUN" for r in data["results"])


# --------------------------------------------------------------------------- #
# Отсутствие побочных изменений
# --------------------------------------------------------------------------- #


def test_no_side_effects_in_repo_tree(tmp_path):
    """Прогон не создаёт и не изменяет ничего в дереве репозитория (кроме JSON-отчёта по явному пути)."""
    root = make_fake_root(tmp_path)
    (root / "tests_ok").mkdir()

    def snapshot():
        return sorted(str(p.relative_to(root)) for p in root.rglob("*"))

    before = snapshot()
    json_out = tmp_path / "outside.json"  # JSON вне дерева репозитория
    plan = rr.build_plan(root, [suite("tests_ok")], sys.executable)
    rr.execute_plan(
        plan,
        [],
        repo_root=root,
        runner_argv=("run_regression.py",),
        include_legacy=False,
        exec_fn=fake_exec_factory(),
        json_out=json_out,
        stream=io.StringIO(),
    )
    after = snapshot()
    assert before == after, "в дереве репозитория не должно появляться новых файлов/каталогов"
    assert not (root / ".pytest_cache").exists()
    assert not (root / "scripts" / "artifacts").exists()


def test_existing_cache_dirs_never_deleted(tmp_path):
    """Runner не удаляет и не изменяет существующие кеш-каталоги; фиксирует их в отчёте."""
    root = make_fake_root(tmp_path)
    cache = root / "some_pkg" / "__pycache__"
    cache.mkdir(parents=True)
    (cache / "mod.cpython-311.pyc").write_bytes(b"x")
    pytest_cache = root / ".pytest_cache"
    pytest_cache.mkdir()
    marker_file = cache / "mod.cpython-311.pyc"
    before_marker = marker_file.read_bytes()

    report, _ = run_simple(tmp_path, [suite("a")])
    notes = " | ".join(report.environment_notes)
    assert cache.exists() and pytest_cache.exists(), "существующие кеш-каталоги не удаляются"
    assert marker_file.read_bytes() == before_marker, "содержимое кеша не изменяется"
    assert "some_pkg/__pycache__" in notes
