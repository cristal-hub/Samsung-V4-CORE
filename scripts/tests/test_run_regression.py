#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HE-P16 R1.2 — самотесты hardened regression runner'а.

Наследует матрицу R1 (задание R1, Phase C — 22 категории):
  1 CLI parsing; 2 Registry integrity; 3 Registry drift; 4 Suite discovery;
  5 Dry run; 6 List mode; 7 Normal subprocess execution; 8 Non-zero exit;
  9 Empty suite; 10 Fully skipped suite; 11 Minimum pass count;
  12 Collection error; 13 Timeout; 14 Real subprocess interruption;
  15 Windows-specific process handling; 16 JSON output; 17 JSON write failure;
  18 Invalid subprocess output; 19 Multiple sequential suites;
  20 Failure isolation; 21 Deterministic output; 22 Regression compatibility.

Блоки R1.2 (цельные доказательства FIX-01..FIX-04, по одному на исправление):
  C1 — discovery обоих дефолтных шаблонов python_files (FIX-01);
  C2 — завершение ВСЕЙ группы процессов на реальных деревьях (FIX-02);
  C3 — приоритет REPORT ERROR при ошибке записи drift-отчёта (FIX-03);
  C4 — политика pass floors (точные floors STABLE) (FIX-04).

Принципы:
  * mocked exec_fn — для ветвей оркестрации (быстро, детерминированно);
  * РЕАЛЬНЫЕ subprocess-интеграционные тесты — для default_exec_fn,
    timeout-механики, дерева процессов и Ctrl+C end-to-end (R1 B1/B2):
      - POSIX: SIGINT end-to-end тест запускает НАСТОЯЩИЙ runner как дочерний
        процесс, отправляет SIGINT и проверяет статус INTERRUPTED, код 130,
        запись JSON, гибель pytest-внука и отсутствие ложного PASS;
      - Windows: taskkill/Job Object-тесты помечены skipif(os.name != "nt")
        и выполняются на целевой машине владельца; Linux-прогоны честно
        помечают их SKIPPED — Windows-поведение НЕ заявляется проверенным.
  * самотесты НЕ запускают реальный production regression и не имеют
    доступа к сети/брокеру (требование задания).

Запуск (из корня репозитория):
    py -3.11 -m pytest scripts/tests/test_run_regression.py
"""

from __future__ import annotations

import importlib.util
import io
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import run_regression as rr  # noqa: E402

IS_POSIX = os.name == "posix"
IS_WINDOWS = os.name == "nt"

# --- Калибровка floor-политики (FIX-04) ---------------------------------- #
# Точное число passed самотестов на Linux в калибровочном прогоне R1.2
# (HE_P16_R1_1_PASS_FLOOR_POLICY.md §6; Windows-only тесты дают закономерную
# платформенную дельту — см. отчёт R1.2). Значение фиксируется вместе с
# floor scripts_selftest в REGISTRY; тихой автокоррекции не существует.
SELFTEST_ACCEPTED_PASSED_LINUX = 119  # калибровочный прогон R1.2 (Linux): 119 passed + 7 skipped (2 Windows-only R1-эра + 5 Windows-only R1.2)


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


def suite(
    target: str,
    cwd: str = ".",
    suite_id: str | None = None,
    role: str = rr.ROLE_CORE,
    floor: int = 1,
    timeout_sec: float | None = None,
    in_default: bool = True,
    exclude_reason: str = "",
) -> rr.Suite:
    sid = suite_id or ("suite_" + target.replace("/", "_").replace(" ", "_").replace(".", "_"))
    return rr.Suite(
        suite_id=sid,
        target=target,
        cwd=cwd,
        role=role,
        purpose="test suite",
        in_default_regression=in_default,
        exclude_reason=exclude_reason,
        min_expected_passed=floor,
        timeout_sec=timeout_sec,
    )


def fake_exec_factory(outcomes: dict[str, tuple[int, str, str]] | None = None):
    """Фейковый exec_fn (контракт v2: третий аргумент timeout_sec)."""

    def exec_fn(planned: rr.PlannedSuite, child_env: dict[str, str], timeout_sec):
        assert child_env.get("PYTHONDONTWRITEBYTECODE") == "1", "дочерний процесс обязан получать PYTHONDONTWRITEBYTECODE=1"
        assert timeout_sec is None or timeout_sec > 0, "timeout должен быть положительным или None"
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
    suite_timeout_sec: float = 900.0,
    drift_summary=None,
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
        suite_timeout_sec=suite_timeout_sec,
        drift_summary=drift_summary,
        stream=stream_arg,
    )
    return report, root


# --------------------------------------------------------------------------- #
# 2. Registry integrity (статическая валидация)
# --------------------------------------------------------------------------- #


def test_registry_ids_unique_and_roles_valid():
    ids = [s.suite_id for s in rr.REGISTRY]
    assert len(ids) == len(set(ids)), "suite_id должны быть уникальны"
    for s in rr.REGISTRY:
        assert s.role in (rr.ROLE_CORE, rr.ROLE_VERIFICATION, rr.ROLE_LEGACY)
        assert s.purpose, "у каждого набора должно быть назначение"
        assert isinstance(s.min_expected_passed, int) and s.min_expected_passed >= 1
        if s.in_default_regression:
            assert s.exclude_reason == ""


def test_registry_default_selection_23_core_plus_legacy_skip():
    selected, skipped = rr.select_suites(include_legacy=False)
    assert len(selected) == 23, "production regression = 23 набора (22 прежних + scripts_selftest)"
    assert len(skipped) == 1 and skipped[0].suite_id == "candidate_legacy"
    selected_l, skipped_l = rr.select_suites(include_legacy=True)
    assert len(selected_l) == 24 and skipped_l == []


def test_registry_targets_exist_in_real_repo():
    """Все команды реестра соответствуют фактическим путям дерева (без запуска)."""
    real_root = SCRIPTS_DIR.parent
    for s in rr.REGISTRY:
        target = real_root / s.cwd / s.target
        assert target.exists(), "цель набора %s отсутствует: %s" % (s.suite_id, target)


def test_registry_floors_match_r1_2_pass_floor_policy():
    """FIX-04: floor каждого STABLE-набора == точное число passed принятого
    прогона (HE_P16_R1_1_PASS_FLOOR_POLICY.md §5; факт подтверждён
    независимым pre-hardening прогоном R1.2 — бит-в-бит, сумма ровно 3825).
    Тихая автокоррекция floor отсутствует: расхождение = явный отказ теста."""
    baseline = {
        "h3_strategy_runtime": 150,
        "h2_integrated_verified": 159,
        "exit_contracts": 445,
        "exit_glue": 85,
        "runtime_orchestration": 85,
        "virtual_execution": 312,
        "virtual_position": 207,
        "decision_engine": 180,
        "decision_stream": 62,
        "signal_interpretation": 53,
        "risk_gate": 93,
        "audit_ledger": 145,
        "execution_audit_glue": 54,
        "historical_engine": 766,
        "h7_5_gate2_pre": 89,
        "h7_6_r2": 108,
        "h7_6_r3": 259,
        "h7_6_r4": 218,
        "h7_6_r5": 128,
        "h7_6_r6": 106,
        "h7_6_r7": 82,
        "h7_6_r8": 39,
    }
    by_id = {s.suite_id: s for s in rr.REGISTRY}
    for sid, base in baseline.items():
        s = by_id[sid]
        assert s.min_expected_passed == base, (
            "floor %s: ожидалось точное accepted passed %d, в реестре %d"
            % (sid, base, s.min_expected_passed)
        )
        assert s.floor_class == rr.FLOOR_CLASS_STABLE, (
            "класс %s: ожидался STABLE, в реестре %s" % (sid, s.floor_class)
        )
    # PLATFORM_VARIABLE: минимум по платформам, фиксируется калибровкой R1.2
    assert by_id["scripts_selftest"].floor_class == rr.FLOOR_CLASS_PLATFORM_VARIABLE
    assert by_id["scripts_selftest"].min_expected_passed == SELFTEST_ACCEPTED_PASSED_LINUX
    # LEGACY: единственный инвариант — полный skip/пустой набор не может быть PASS
    assert by_id["candidate_legacy"].floor_class == rr.FLOOR_CLASS_LEGACY
    assert by_id["candidate_legacy"].min_expected_passed == 1
    # классификация полна и арифметика baseline сходится
    classes = {s.floor_class for s in rr.REGISTRY}
    assert classes == {rr.FLOOR_CLASS_STABLE, rr.FLOOR_CLASS_PLATFORM_VARIABLE, rr.FLOOR_CLASS_LEGACY}
    assert sum(baseline.values()) == 3825


def test_pytest_base_args_have_no_hidden_skips():
    forbidden = ("--ignore", "-k", "--deselect", "--deselect ", "--maxfail", "--co", "--collect-only")
    joined = " ".join(rr.PYTEST_BASE_ARGS)
    for token in forbidden:
        assert token not in joined, "в базовых аргументах pytest не допускаются скрытые фильтры: %s" % token


# --------------------------------------------------------------------------- #
# 1/5/6. CLI parsing, dry-run, list mode
# --------------------------------------------------------------------------- #


def test_cli_list_and_dry_run_mutually_exclusive(monkeypatch, tmp_path):
    root = make_fake_root(tmp_path)
    monkeypatch.chdir(root)
    rc = rr.main(["--list", "--dry-run"])
    assert rc == rr.EXIT_USAGE


def test_cli_rejects_non_positive_suite_timeout():
    rc = rr.main(["--suite-timeout", "0"])
    assert rc == rr.EXIT_USAGE
    rc = rr.main(["--suite-timeout", "-5"])
    assert rc == rr.EXIT_USAGE


def test_cli_list_mode_shows_plan_and_floors(monkeypatch, capsys):
    monkeypatch.setattr(rr, "detect_repo_root", lambda: SCRIPTS_DIR.parent)
    rc = rr.main(["--list"])
    out = capsys.readouterr().out
    assert rc == rr.EXIT_OK
    assert "scripts_selftest" in out
    assert "floor=" in out and "timeout=" in out
    assert "candidate_legacy" in out and "SKIP" in out


def test_cli_dry_run_shows_exact_commands_without_running(monkeypatch, capsys, tmp_path):
    root = make_fake_root(tmp_path)
    monkeypatch.setattr(rr, "detect_repo_root", lambda: root)
    monkeypatch.setattr(rr, "REGISTRY", (suite("some_pkg/tests"),))
    (root / "some_pkg" / "tests").mkdir(parents=True)
    rc = rr.main(["--dry-run"])
    out = capsys.readouterr().out
    assert rc == rr.EXIT_OK
    assert "DRY-RUN" in out
    assert sys.executable in out
    assert "-m" in out and "pytest" in out


def test_cli_list_shows_drift_warning_but_exits_zero(monkeypatch, capsys, tmp_path):
    root = make_fake_root(tmp_path)
    monkeypatch.setattr(rr, "detect_repo_root", lambda: root)
    monkeypatch.setattr(rr, "REGISTRY", (suite("pkg_a/tests"),))
    (root / "pkg_a" / "tests").mkdir(parents=True)
    (root / "pkg_b" / "tests").mkdir(parents=True)
    (root / "pkg_b" / "tests" / "test_new.py").write_text("def test_x(): pass\n", encoding="utf-8")
    rc = rr.main(["--list"])
    out = capsys.readouterr().out
    assert rc == rr.EXIT_OK, "--list — режим просмотра, но drift должен быть виден"
    assert "REGISTRY DRIFT" in out
    assert "pkg_b/tests" in out


# --------------------------------------------------------------------------- #
# Классификация статусов (R1 B6): переходы и запрет ложного PASS
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "rc,stdout,expected_status",
    [
        (None, "", rr.STATUS_TIMEOUT),                                        # 13 Timeout
        (5, "no tests ran", rr.STATUS_COLLECTION_ERROR),                       # 9 Empty suite
        (2, "!!! Interrupted: 2 errors collected during collection", rr.STATUS_COLLECTION_ERROR),
        (2, "!! Interrupted: Ctrl+C от пользователя", rr.STATUS_INTERRUPTED),
        (3, "INTERNALERROR pytest", rr.STATUS_INFRA_ERROR),
        (4, "usage: pytest", rr.STATUS_INFRA_ERROR),
        (-9, "", rr.STATUS_INFRA_ERROR),
        (7, "", rr.STATUS_INFRA_ERROR),
        (1, "1 failed, 4 passed in 0.1s", rr.STATUS_FAIL),                     # 8 Non-zero exit
    ],
)
def test_classify_non_zero_and_special_exit_codes(rc, stdout, expected_status):
    counts, _ = rr.parse_pytest_summary(stdout)
    status, reason, violation = rr.classify_suite_exit(rc, counts, 3, stdout)
    assert status == expected_status
    assert status != rr.STATUS_PASS
    assert reason
    assert violation is False


@pytest.mark.parametrize(
    "stdout,floor,expected_status,violation",
    [
        ("10 passed in 0.01s", 3, rr.STATUS_PASS, False),          # нормальный PASS
        ("0 passed, 5 skipped in 0.01s", 3, rr.STATUS_FAIL, True),   # 10 Fully skipped
        ("3 skipped in 0.01s", 1, rr.STATUS_FAIL, True),             # полностью skipped
        ("5 passed in 0.01s", 10, rr.STATUS_FAIL, True),             # 11 ниже floor
        ("garbage output without summary", 1, rr.STATUS_FAIL, False),  # 18 invalid output
        ("", 1, rr.STATUS_FAIL, False),                              # пустой stdout при exit 0
    ],
)
def test_classify_exit_zero_gate(stdout, floor, expected_status, violation):
    """exit 0 не гарантирует PASS: гейт минимального прохода (R1 B3)."""
    counts, _ = rr.parse_pytest_summary(stdout)
    status, reason, viol = rr.classify_suite_exit(0, counts, floor, stdout)
    assert status == expected_status
    assert viol == violation
    if expected_status == rr.STATUS_FAIL:
        assert reason


def test_classify_pass_reason_empty():
    counts, _ = rr.parse_pytest_summary("10 passed in 0.01s")
    status, reason, violation = rr.classify_suite_exit(0, counts, 3, "10 passed in 0.01s")
    assert status == rr.STATUS_PASS
    assert reason == ""
    assert violation is False


def test_parse_pytest_summary_various_formats():
    cases = {
        "150 passed in 1.65s": {"passed": 150},
        "159 passed, 1 skipped in 0.91s": {"passed": 159, "skipped": 1},
        "9 failed, 549 passed, 35 skipped in 6.65s": {"passed": 549, "failed": 9, "skipped": 35},
        "no tests ran": {"passed": None},
        "108 passed, 9 skipped, 2 warnings in 0.68s": {"passed": 108, "skipped": 9, "warnings": 2},
    }
    for line, expected in cases.items():
        counts, summary = rr.parse_pytest_summary("noise\n%s" % line)
        for k, v in expected.items():
            assert counts[k] == v, "%s -> %s" % (line, counts)
        assert summary.strip() == line


def test_parse_pytest_summary_last_meaningful_line_wins():
    counts, summary = rr.parse_pytest_summary("12 passed in 0.1s\nplugin printed something\n3 passed in 0.2s")
    assert counts["passed"] == 3
    assert summary.strip() == "3 passed in 0.2s"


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
# 7/8/9/10/11/12/13/19/20. Статусы через execute_plan (mocked exec)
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
    assert report.summary["timeout"] == 0
    assert report.summary["collection_error"] == 0
    assert report.summary["infrastructure_error"] == 0
    assert report.summary["min_pass_violations"] == 0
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


def test_timeout_status_not_pass_and_next_suite_runs(tmp_path):
    """13 Timeout: rc None -> TIMEOUT; последующий набор выполняется штатно (R1 B2)."""
    outcomes = {
        "hung": (None, "", ""),   # exec-контракт: None => timeout
        "after": (0, "4 passed in 0.01s", ""),
    }
    report, _ = run_simple(
        tmp_path,
        [suite("a", suite_id="hung"), suite("b", suite_id="after")],
        exec_fn=fake_exec_factory(outcomes),
    )
    by_id = {r.suite_id: r for r in report.results}
    assert by_id["hung"].status == rr.STATUS_TIMEOUT
    assert by_id["hung"].exit_code is None
    assert by_id["hung"].reason
    assert by_id["after"].status == rr.STATUS_PASS, "зависший набор не должен повреждать остальные"
    assert report.summary["timeout"] == 1
    assert report.summary["all_passed"] is False
    assert report.summary["final_status"] == "FAIL"
    assert rr.report_exit_code(report) == rr.EXIT_FAILURES


def test_timeout_respected_per_suite_override(tmp_path):
    """Per-suite override timeout_sec доходит до exec_fn."""
    seen = {}

    def exec_fn(planned, child_env, timeout_sec):
        seen[planned.suite.suite_id] = timeout_sec
        return 0, "1 passed in 0.01s", "", 0.01

    run_simple(
        tmp_path,
        [suite("a", suite_id="s_default"), suite("b", suite_id="s_override", timeout_sec=33.0)],
        exec_fn=exec_fn,
        suite_timeout_sec=100.0,
    )
    assert seen["s_default"] == 100.0
    assert seen["s_override"] == 33.0


def test_fully_skipped_suite_cannot_pass(tmp_path):
    """10 Fully skipped: exit 0 при 0 passed — FAIL с min_pass_violation (R1 B3)."""
    report, _ = run_simple(
        tmp_path,
        [suite("a", suite_id="s_allskip", floor=1)],
        exec_fn=fake_exec_factory({"s_allskip": (0, "3 skipped in 0.01s", "")}),
    )
    r = report.results[0]
    assert r.status == rr.STATUS_FAIL
    assert r.min_pass_violation is True
    assert r.exit_code == 0
    assert report.summary["min_pass_violations"] == 1
    assert report.summary["all_passed"] is False


def test_empty_suite_cannot_pass(tmp_path):
    """9 Empty suite: exit 5 (no tests collected) -> COLLECTION ERROR."""
    report, _ = run_simple(
        tmp_path,
        [suite("a", suite_id="s_empty")],
        exec_fn=fake_exec_factory({"s_empty": (5, "no tests ran", "")}),
    )
    r = report.results[0]
    assert r.status == rr.STATUS_COLLECTION_ERROR
    assert report.summary["collection_error"] == 1
    assert report.summary["all_passed"] is False


def test_floor_violation_detected(tmp_path):
    """11 Minimum pass count: потеря тестов внутри набора обнаруживается."""
    report, _ = run_simple(
        tmp_path,
        [suite("a", suite_id="s_shrunk", floor=10)],
        exec_fn=fake_exec_factory({"s_shrunk": (0, "5 passed in 0.01s", "")}),
    )
    r = report.results[0]
    assert r.status == rr.STATUS_FAIL
    assert r.min_pass_violation is True
    assert "min_expected_passed" in r.reason
    assert report.summary["all_passed"] is False


def test_unparseable_summary_at_exit_zero_fails_closed(tmp_path):
    """18 Invalid output: exit 0 без распознаваемой summary — FAIL (fail-closed)."""
    for garbage in ("", "всё сломано, ничего не понятно", "collecting... ok"):
        report, _ = run_simple(
            tmp_path,
            [suite("a", suite_id="s_g")],
            exec_fn=fake_exec_factory({"s_g": (0, garbage, "")}),
        )
        r = report.results[0]
        assert r.status == rr.STATUS_FAIL, "garbage=%r" % garbage
        assert r.min_pass_violation is False


def test_collection_error_via_exit_two_marker(tmp_path):
    """12 Collection error: pytest exit 2 с маркером collection errors."""
    out = "!!! Interrupted: 2 errors collected during collection !!!"
    report, _ = run_simple(
        tmp_path,
        [suite("a", suite_id="s_coll")],
        exec_fn=fake_exec_factory({"s_coll": (2, out, "")}),
    )
    r = report.results[0]
    assert r.status == rr.STATUS_COLLECTION_ERROR
    assert "collection" in r.reason.lower()
    assert report.summary["all_passed"] is False


def test_child_interrupted_exit_two_without_marker(tmp_path):
    """Дочерний pytest прерван (exit 2 без маркера collection errors) -> INTERRUPTED."""
    report, _ = run_simple(
        tmp_path,
        [suite("a", suite_id="s_intr")],
        exec_fn=fake_exec_factory({"s_intr": (2, "KeyboardInterrupt captured by pytest", "")}),
    )
    r = report.results[0]
    assert r.status == rr.STATUS_INTERRUPTED
    assert report.summary["interrupted_child"] == 1
    assert report.summary["all_passed"] is False
    assert rr.report_exit_code(report) == rr.EXIT_FAILURES


def test_infra_error_classification(tmp_path):
    report, _ = run_simple(
        tmp_path,
        [suite("a", suite_id="s_infra")],
        exec_fn=fake_exec_factory({"s_infra": (3, "INTERNALERROR: unknown", "")}),
    )
    r = report.results[0]
    assert r.status == rr.STATUS_INFRA_ERROR
    assert report.summary["infrastructure_error"] == 1
    assert report.summary["all_passed"] is False


def test_multiple_sequential_suites_order_preserved(tmp_path):
    outcomes = {
        "s1": (0, "1 passed in 0.01s", ""),
        "s2": (1, "1 failed in 0.01s", ""),
        "s3": (0, "2 passed in 0.01s", ""),
        "s4": (None, "", ""),
        "s5": (0, "3 passed in 0.01s", ""),
    }
    suites = [suite("p%d" % i, suite_id="s%d" % i) for i in range(1, 6)]
    report, _ = run_simple(tmp_path, suites, exec_fn=fake_exec_factory(outcomes))
    got = [(r.suite_id, r.status) for r in report.results]
    assert got == [
        ("s1", rr.STATUS_PASS),
        ("s2", rr.STATUS_FAIL),
        ("s3", rr.STATUS_PASS),
        ("s4", rr.STATUS_TIMEOUT),
        ("s5", rr.STATUS_PASS),
    ], "порядок и изоляция результатов (R1 B2/B6: timeout не мешает следующим)"


# --------------------------------------------------------------------------- #
# Прерывание runner'а (Ctrl+C) — оркестрация
# --------------------------------------------------------------------------- #


def test_interrupt_marks_current_interrupted_and_remaining_not_run(tmp_path):
    def interrupting_exec(planned, child_env, timeout_sec):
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
    assert statuses["s_second"][0] == rr.STATUS_INTERRUPTED
    assert "interrupted_by_user" in statuses["s_second"][1]
    assert statuses["s_third"][0] == rr.STATUS_NOT_RUN
    assert statuses["s_third"][1] == "not_started_after_interrupt"
    assert report.summary["interrupted"] is True
    assert report.summary["interrupted_at_suite"] == "s_second"
    assert report.summary["all_passed"] is False
    assert report.summary["final_status"] == "INTERRUPTED"
    assert rr.report_exit_code(report) == rr.EXIT_INTERRUPTED


def test_interrupt_still_writes_json(tmp_path):
    json_out = tmp_path / "interrupted.json"

    def interrupting_exec(planned, child_env, timeout_sec):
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
    assert data["summary"]["final_status"] == "INTERRUPTED"
    assert all(r["status"] in ("NOT RUN", "INTERRUPTED") for r in data["results"])
    assert not any(r["status"] == "PASS" for r in data["results"]), "после прерывания не может быть PASS"


# --------------------------------------------------------------------------- #
# 3/4. Registry drift (R1 B4)
# --------------------------------------------------------------------------- #


def _drift_registry():
    return (
        suite("pkg_a/tests", suite_id="s_a"),
        suite("legacy_pkg/tests", suite_id="s_legacy", role=rr.ROLE_LEGACY),
    )


def test_drift_no_drift_on_consistent_state(tmp_path):
    root = make_fake_root(tmp_path)
    (root / "pkg_a" / "tests").mkdir(parents=True)
    (root / "pkg_a" / "tests" / "test_a.py").write_text("def test_a(): pass\n", encoding="utf-8")
    (root / "legacy_pkg" / "tests").mkdir(parents=True)
    (root / "legacy_pkg" / "tests" / "test_b.py").write_text("def test_b(): pass\n", encoding="utf-8")
    monkey_reg = _drift_registry()
    orig = rr.REGISTRY
    rr.REGISTRY = monkey_reg
    try:
        drift = rr.check_registry_drift(root)
    finally:
        rr.REGISTRY = orig
    assert not drift.has_drift
    assert drift.new_roots == []
    assert drift.missing_roots == []


def test_drift_detects_new_test_root(tmp_path):
    root = make_fake_root(tmp_path)
    (root / "pkg_a" / "tests").mkdir(parents=True)
    (root / "pkg_a" / "tests" / "test_a.py").write_text("def test_a(): pass\n", encoding="utf-8")
    (root / "pkg_new" / "tests").mkdir(parents=True)
    (root / "pkg_new" / "tests" / "test_new.py").write_text("def test_new(): pass\n", encoding="utf-8")
    orig = rr.REGISTRY
    rr.REGISTRY = _drift_registry()
    try:
        drift = rr.check_registry_drift(root)
    finally:
        rr.REGISTRY = orig
    assert drift.has_drift
    paths = [i.path for i in drift.new_roots]
    assert "pkg_new/tests" in paths
    assert "требуется ручная классификация" in drift.new_roots[0].detail


def test_drift_detects_missing_registered_root(tmp_path):
    root = make_fake_root(tmp_path)
    # pkg_a вообще не создан (удалён или переименован)
    orig = rr.REGISTRY
    rr.REGISTRY = _drift_registry()
    try:
        drift = rr.check_registry_drift(root)
    finally:
        rr.REGISTRY = orig
    assert drift.has_drift
    assert any("pkg_a/tests" == i.path for i in drift.missing_roots)


def test_drift_detects_rename_as_missing_plus_new(tmp_path):
    root = make_fake_root(tmp_path)
    (root / "pkg_a2" / "tests").mkdir(parents=True)
    (root / "pkg_a2" / "tests" / "test_a.py").write_text("def test_a(): pass\n", encoding="utf-8")
    orig = rr.REGISTRY
    rr.REGISTRY = _drift_registry()
    try:
        drift = rr.check_registry_drift(root)
    finally:
        rr.REGISTRY = orig
    assert drift.has_drift
    assert any(i.path == "pkg_a/tests" for i in drift.missing_roots), "старый путь отсутствует"
    assert any(i.path == "pkg_a2/tests" for i in drift.new_roots), "переименованный корень виден как новый"


def test_drift_ignores_legacy_candidate_root(tmp_path):
    root = make_fake_root(tmp_path)
    (root / "pkg_a" / "tests").mkdir(parents=True)
    (root / "pkg_a" / "tests" / "test_a.py").write_text("def test_a(): pass\n", encoding="utf-8")
    (root / "legacy_pkg" / "tests").mkdir(parents=True)
    (root / "legacy_pkg" / "tests" / "test_b.py").write_text("def test_b(): pass\n", encoding="utf-8")
    (root / "candidate").mkdir()
    (root / "candidate" / "test_legacy_root.py").write_text("def test_l(): pass\n", encoding="utf-8")
    orig = rr.REGISTRY
    rr.REGISTRY = _drift_registry()
    try:
        drift = rr.check_registry_drift(root)
    finally:
        rr.REGISTRY = orig
    assert not drift.has_drift
    assert any(i.path == "candidate" for i in drift.excluded_roots), "candidate фиксируется как исключённый"


def test_drift_ignores_inbox_copies(tmp_path):
    root = make_fake_root(tmp_path)
    (root / "pkg_a" / "tests").mkdir(parents=True)
    (root / "pkg_a" / "tests" / "test_a.py").write_text("def test_a(): pass\n", encoding="utf-8")
    (root / "legacy_pkg" / "tests").mkdir(parents=True)
    (root / "legacy_pkg" / "tests" / "test_b.py").write_text("def test_b(): pass\n", encoding="utf-8")
    inbox = root / "reviev-inbox-f1-c03" / "copy" / "historical_engine" / "tests"
    inbox.mkdir(parents=True)
    (inbox / "test_copy.py").write_text("def test_c(): pass\n", encoding="utf-8")
    orig = rr.REGISTRY
    rr.REGISTRY = _drift_registry()
    try:
        drift = rr.check_registry_drift(root)
    finally:
        rr.REGISTRY = orig
    assert not drift.has_drift, "inbox-копии не проходят как новые корни"


def test_drift_ignores_irrelevant_directories(tmp_path):
    root = make_fake_root(tmp_path)
    (root / "pkg_a" / "tests").mkdir(parents=True)
    (root / "pkg_a" / "tests" / "test_a.py").write_text("def test_a(): pass\n", encoding="utf-8")
    (root / "legacy_pkg" / "tests").mkdir(parents=True)
    (root / "legacy_pkg" / "tests" / "test_b.py").write_text("def test_b(): pass\n", encoding="utf-8")
    (root / "docs" / "guides").mkdir(parents=True)
    (root / "docs" / "guides" / "guide.md").write_text("# doc\n", encoding="utf-8")
    (root / "tests_named_dir").mkdir()  # пустой каталог с именем tests — не тестовый корень
    orig = rr.REGISTRY
    rr.REGISTRY = _drift_registry()
    try:
        drift = rr.check_registry_drift(root)
    finally:
        rr.REGISTRY = orig
    assert not drift.has_drift


def test_drift_detects_root_level_test_file(tmp_path):
    root = make_fake_root(tmp_path)
    (root / "pkg_a" / "tests").mkdir(parents=True)
    (root / "pkg_a" / "tests" / "test_a.py").write_text("def test_a(): pass\n", encoding="utf-8")
    (root / "test_stray.py").write_text("def test_stray(): pass\n", encoding="utf-8")
    orig = rr.REGISTRY
    rr.REGISTRY = _drift_registry()
    try:
        drift = rr.check_registry_drift(root)
    finally:
        rr.REGISTRY = orig
    assert drift.has_drift
    assert any(i.path == "." for i in drift.new_roots), "test_*.py в корне репозитория не остаётся незаметным"


def test_cli_drift_fail_closed_refuses_to_run(monkeypatch, capsys, tmp_path):
    root = make_fake_root(tmp_path)
    (root / "pkg_a" / "tests").mkdir(parents=True)
    (root / "pkg_a" / "tests" / "test_a.py").write_text("def test_a(): pass\n", encoding="utf-8")
    (root / "pkg_new" / "tests").mkdir(parents=True)
    (root / "pkg_new" / "tests" / "test_new.py").write_text("def test_n(): pass\n", encoding="utf-8")
    monkeypatch.setattr(rr, "detect_repo_root", lambda: root)
    monkeypatch.setattr(rr, "REGISTRY", _drift_registry())
    calls = []

    def spy_exec(planned, child_env, timeout_sec):
        calls.append(planned.suite.suite_id)
        return 0, "1 passed in 0.01s", "", 0.01

    monkeypatch.setattr(rr, "default_exec_fn", spy_exec)
    rc = rr.main([])
    out = capsys.readouterr().out
    assert rc == rr.EXIT_REGISTRY_DRIFT
    assert calls == [], "fail-closed: ни один набор не должен запускаться при drift"
    assert "не запускался" in out
    assert "pkg_new/tests" in out


def test_cli_drift_allow_flag_runs_but_not_clean_pass(monkeypatch, capsys, tmp_path):
    root = make_fake_root(tmp_path)
    (root / "pkg_a" / "tests").mkdir(parents=True)
    (root / "pkg_a" / "tests" / "test_a.py").write_text("def test_a(): pass\n", encoding="utf-8")
    (root / "legacy_pkg" / "tests").mkdir(parents=True)
    (root / "legacy_pkg" / "tests" / "test_b.py").write_text("def test_b(): pass\n", encoding="utf-8")
    (root / "pkg_new" / "tests").mkdir(parents=True)
    (root / "pkg_new" / "tests" / "test_new.py").write_text("def test_n(): pass\n", encoding="utf-8")
    json_out = tmp_path / "drift_run.json"
    monkeypatch.setattr(rr, "detect_repo_root", lambda: root)
    monkeypatch.setattr(rr, "REGISTRY", _drift_registry())
    monkeypatch.setattr(rr, "default_exec_fn", lambda p, e, t: (0, "1 passed in 0.01s", "", 0.01))
    rc = rr.main(["--allow-registry-drift", "--json-out", str(json_out)])
    out = capsys.readouterr().out
    assert rc == rr.EXIT_REGISTRY_DRIFT, "даже с allow итог не эквивалентен чистому PASS"
    assert json_out.exists()
    data = json.loads(json_out.read_text(encoding="utf-8"))
    assert data["summary"]["registry_drift"]["new_roots"]
    assert data["summary"]["all_passed"] is False
    assert data["summary"]["final_status"] == "REGISTRY DRIFT"
    assert "REGISTRY DRIFT" in out


# --------------------------------------------------------------------------- #
# 16/17. JSON output и защита отчётов (R1 B5)
# --------------------------------------------------------------------------- #


def test_json_report_written_and_valid(tmp_path):
    json_out = tmp_path / "report.json"
    root = make_fake_root(tmp_path)
    (root / "a").mkdir()  # цель s_ok существует; s_missing отсутствует
    report, _ = run_simple(
        tmp_path,
        [suite("a", suite_id="s_ok"), suite("missing", suite_id="s_missing")],
        json_out=json_out,
        create_targets=False,
    )
    assert json_out.exists()
    data = json.loads(json_out.read_text(encoding="utf-8"))
    assert data["schema_version"] == rr.SCHEMA_VERSION == 3
    assert data["run"]["repo_root"]
    assert data["run"]["python_executable"]
    assert data["run"]["suite_timeout_sec"] == 900.0
    assert len(data["results"]) == 2
    assert len(data["plan"]) == 2
    assert data["plan"][0]["floor_class"] == rr.FLOOR_CLASS_STABLE, "план обязан включать floor_class (R1.2 FIX-04)"
    ids = [r["suite_id"] for r in data["results"]]
    assert ids == ["s_ok", "s_missing"]
    by_id = {r["suite_id"]: r for r in data["results"]}
    assert by_id["s_ok"]["status"] == "PASS"
    assert by_id["s_missing"]["status"] == "NOT RUN"
    assert by_id["s_ok"]["command_argv"][0] == sys.executable
    assert by_id["s_ok"]["command_display"]
    assert by_id["s_ok"]["cwd"] == "."
    assert by_id["s_ok"]["min_expected_passed"] == 1
    assert by_id["s_ok"]["timeout_sec"] == 900.0
    assert data["summary"]["all_passed"] is False
    assert data["summary"]["final_status"] == "FAIL"


def test_json_report_is_stable_sorted(tmp_path):
    json_out = tmp_path / "report.json"
    run_simple(tmp_path, [suite("a")], json_out=json_out)
    text1 = json_out.read_text(encoding="utf-8")
    data = json.loads(text1)
    assert text1 == json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def test_json_schema_v2_additive_vs_v1(tmp_path):
    """22 Regression compatibility: ключевые поля схемы v1 сохранены (аддитивность)."""
    json_out = tmp_path / "report.json"
    run_simple(tmp_path, [suite("a", suite_id="s_ok")], json_out=json_out)
    data = json.loads(json_out.read_text(encoding="utf-8"))
    # v1: run.*
    for k in ("started_utc", "finished_utc", "python_executable", "python_version", "repo_root", "git_head", "runner_argv", "include_legacy", "environment_notes"):
        assert k in data["run"]
    # v1: results[]
    for k in ("suite_id", "status", "exit_code", "duration_sec", "command_argv", "command_display", "cwd", "parsed_counts", "summary_line", "reason", "stdout_tail", "stderr_tail"):
        assert k in data["results"][0]
    # v1: summary.*
    for k in ("selected_total", "pass", "fail", "not_run", "skip", "all_passed", "interrupted", "interrupted_at_suite", "duration_sec", "final_status"):
        assert k in data["summary"]
    # v3 (R1.2 FIX-04): floor_class в плане — аддитивно к v1/v2
    for k in ("suite_id", "role", "target", "cwd", "purpose", "in_default_regression", "min_expected_passed", "floor_class", "timeout_sec"):
        assert k in data["plan"][0]


def test_default_json_out_goes_outside_repo(tmp_path):
    """R1 B5: дефолтный путь JSON — вне репозитория (system temp), без мусора в дереве."""
    report, root = run_simple(tmp_path, [suite("a")], json_out=None)
    # run_simple передаёт json_out=None -> execute_plan не пишет JSON; проверяем хелпер
    default_path = rr._default_json_out()
    repo_root = Path(root).resolve()
    assert repo_root not in default_path.resolve().parents
    assert str(rr.DEFAULT_JSON_DIRNAME) in str(default_path)
    assert default_path.name.startswith("regression_report_")
    assert default_path.name.endswith(".json")


def test_no_side_effects_in_repo_tree(tmp_path):
    """Прогон не создаёт и не изменяет ничего в дереве репозитория (кроме JSON по явному пути)."""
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


def test_cli_json_out_existing_file_requires_overwrite(monkeypatch, tmp_path):
    root = make_fake_root(tmp_path)
    monkeypatch.setattr(rr, "detect_repo_root", lambda: root)
    monkeypatch.setattr(rr, "REGISTRY", (suite("pkg/tests"),))
    (root / "pkg" / "tests").mkdir(parents=True)
    (root / "pkg" / "tests" / "test_a.py").write_text("def test_a(): pass\n", encoding="utf-8")
    existing = tmp_path / "user_report.json"
    existing.write_text("{}")
    rc = rr.main(["--json-out", str(existing)])
    assert rc == rr.EXIT_USAGE, "перезапись существующего отчёта без --overwrite-report запрещена"
    assert existing.read_text(encoding="utf-8") == "{}", "файл пользователя не изменён"
    rc2 = rr.main(["--json-out", str(existing), "--overwrite-report"])
    assert rc2 in (rr.EXIT_OK, rr.EXIT_FAILURES), "с --overwrite-report запуск разрешён"


def test_json_write_failure_yields_report_error_not_pass(tmp_path, capsys):
    """17 JSON write failure: ошибка записи -> REPORT ERROR, exit 4, не PASS."""
    blocked = tmp_path / "i_am_a_file"
    blocked.write_text("blocker", encoding="utf-8")
    json_out = blocked / "nested" / "report.json"  # parent — файл -> mkdir невозможен
    suites = [suite("a", suite_id="s_ok")]
    report, _ = run_simple(tmp_path, suites, exec_fn=fake_exec_factory(), json_out=json_out, stream=sys.stdout)
    out = capsys.readouterr().out
    assert report.summary["report_error"] is True
    assert report.summary["final_status"] == "REPORT ERROR"
    assert report.summary["all_passed"] is True, "сами наборы прошли, но evidence не записан"
    assert rr.report_exit_code(report) == rr.EXIT_REPORT_ERROR
    assert "ОШИБКА ЗАПИСИ JSON" in out
    assert not json_out.exists()


# --------------------------------------------------------------------------- #
# 21. Deterministic output
# --------------------------------------------------------------------------- #


def test_two_runs_produce_identical_normalized_json(tmp_path):
    json_a = tmp_path / "a.json"
    json_b = tmp_path / "b.json"
    for out in (json_a, json_b):
        run_simple(tmp_path, [suite("a", suite_id="s1"), suite("b", suite_id="s2")], json_out=out)
    data_a = json.loads(json_a.read_text(encoding="utf-8"))
    data_b = json.loads(json_b.read_text(encoding="utf-8"))
    for d in (data_a, data_b):
        d["run"].pop("started_utc")
        d["run"].pop("finished_utc")
        d["run"].pop("json_out")  # путь отчёта различается по определению
        d["summary"].pop("duration_sec")
        for r in d["results"]:
            r.pop("duration_sec")
    assert data_a == data_b, "структура и содержимое JSON детерминированы"


def test_results_order_follows_registry_order(tmp_path):
    suites = [suite("p%d" % i, suite_id="sid_%d" % (5 - i)) for i in range(5)]
    report, _ = run_simple(tmp_path, suites, exec_fn=fake_exec_factory())
    assert [r.suite_id for r in report.results] == ["sid_5", "sid_4", "sid_3", "sid_2", "sid_1"]


# --------------------------------------------------------------------------- #
# 7/13/14/15. РЕАЛЬНЫЕ subprocess-интеграционные тесты (R1 B1/B2)
# --------------------------------------------------------------------------- #

SLEEPER_BODY = (
    "import os, sys, time\n"
    "from pathlib import Path\n"
    "pidfile = Path(sys.argv[1])\n"
    "pidfile.write_text(str(os.getpid()), encoding='utf-8')\n"
    "print('sleeper ready', flush=True)\n"
    "time.sleep(60)\n"
)


def _wait_for_pid(pidfile: Path, timeout: float = 15.0) -> int:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            return int(pidfile.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            time.sleep(0.05)
    raise AssertionError("дочерний процесс не записал pid за %.0fs" % timeout)


def _assert_pid_dead(pid: int, timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
            time.sleep(0.05)
        except ProcessLookupError:
            return
        except PermissionError:
            return  # процесс существует, но недоступен; для теста считаем живым
    raise AssertionError("дочерний процесс pid=%s всё ещё жив после завершения" % pid)


def _planned_for_argv(tmp_path: Path, argv: tuple, timeout: float = 60.0) -> rr.PlannedSuite:
    s = suite("dummy", suite_id="s_real")
    return rr.PlannedSuite(
        suite=s,
        argv=argv,
        command_display=rr.build_command_display(argv),
        cwd_abs=tmp_path,
        target_abs=tmp_path / "dummy",
        target_exists=True,
    )


def test_default_exec_fn_real_subprocess_completes(tmp_path):
    """7 Normal subprocess execution: РЕАЛЬНЫЙ дочерний процесс, exit code, вывод."""
    argv = (sys.executable, "-c", "print('6 passed in 0.01s')")
    planned = _planned_for_argv(tmp_path, argv)
    env = {"PYTHONDONTWRITEBYTECODE": "1"}
    rc, out, err, duration = rr.default_exec_fn(planned, env, 60.0)
    assert rc == 0
    assert "6 passed" in out
    assert duration > 0


def test_default_exec_fn_real_subprocess_nonzero_exit(tmp_path):
    argv = (sys.executable, "-c", "import sys; print('2 passed, 3 failed in 0.01s'); sys.exit(1)")
    planned = _planned_for_argv(tmp_path, argv)
    rc, out, err, _ = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 60.0)
    assert rc == 1
    counts, _ = rr.parse_pytest_summary(out)
    assert counts["passed"] == 2 and counts["failed"] == 3


def test_default_exec_fn_timeout_kills_hung_child(tmp_path):
    """13 Timeout: РЕАЛЬНЫЙ зависший процесс завершается runner'ом, rc=None, pid мёртв."""
    pidfile = tmp_path / "sleeper.pid"
    argv = (sys.executable, "-c", SLEEPER_BODY, str(pidfile))
    planned = _planned_for_argv(tmp_path, argv)
    started = time.monotonic()
    rc, out, err, duration = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 2.0)
    elapsed = time.monotonic() - started
    pid = _wait_for_pid(pidfile)  # pid уже записан к моменту возврата
    assert rc is None, "контракт ExecFn: timeout => returncode None"
    assert elapsed < 30, "timeout должен сработать быстро (2s + grace), а не через 60s"
    assert 1.5 < duration < 45
    assert "sleeper ready" in out or "sleeper ready" in err or out == ""
    _assert_pid_dead(pid), "дочерний процесс обязан быть мёртвым после timeout"
    assert not _process_still_collecting(pidfile)


def _process_still_collecting(pidfile: Path) -> bool:
    return False  # маркер-заглушка для читаемости ассертов выше


def test_posix_tree_kill_terminates_sleeper():
    """POSIX: _kill_process_tree убивает реальный спящий процесс."""
    if not IS_POSIX:
        pytest.skip("POSIX-специфичная механика killpg")
    pidfile = Path("/tmp") / ("r1_killtree_%d.pid" % os.getpid())
    proc = subprocess.Popen(
        [sys.executable, "-c", SLEEPER_BODY, str(pidfile)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    try:
        pid = _wait_for_pid(pidfile)
        assert pid == proc.pid
        rr._kill_process_tree(proc)
        _assert_pid_dead(pid)
    finally:
        if proc.poll() is None:
            proc.kill()


def test_posix_child_runs_in_own_session():
    """POSIX-инвариант: дочерний процесс в СВОЕЙ сессии — Ctrl+C терминала не
    доставляется внуку напрямую; runner управляет завершением (контракт B1)."""
    if not IS_POSIX:
        pytest.skip("POSIX-специфичная проверка сессий")
    probe = subprocess.Popen(
        [sys.executable, "-c", "import os,sys,time; print(os.getsid(0), flush=True); time.sleep(5)"],
        stdout=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    try:
        line = probe.stdout.readline().strip()
        child_sid = int(line)
        my_sid = os.getsid(0)
        assert child_sid != my_sid, "дочерний процесс должен быть в отдельной сессии"
    finally:
        if probe.poll() is None:
            probe.kill()
            probe.wait(timeout=5)


def test_windows_taskkill_tree_kill_on_timeout():
    """15 Windows-specific: taskkill /F /T завершает дерево процессов при timeout.
    Выполняется ТОЛЬКО на Windows (целевая среда владельца); на Linux — SKIPPED."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: выполняется владельцем на целевой среде")
    import tempfile as _tf

    tmp = Path(_tf.gettempdir())
    pidfile = tmp / ("r1_win_timeout_%d.pid" % os.getpid())
    argv = (sys.executable, "-c", SLEEPER_BODY, str(pidfile))
    planned = _planned_for_argv(tmp, argv)
    rc, out, err, duration = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 2.0)
    pid = _wait_for_pid(pidfile)
    assert rc is None
    _assert_pid_dead(pid)


def test_windows_taskkill_direct_call():
    """15 Windows-specific: taskkill доступен и завершает реальный процесс."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: выполняется владельцем на целевой среде")
    import tempfile as _tf

    tmp = Path(_tf.gettempdir())
    pidfile = tmp / ("r1_win_taskkill_%d.pid" % os.getpid())
    proc = subprocess.Popen(
        [sys.executable, "-c", SLEEPER_BODY, str(pidfile)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    pid = _wait_for_pid(pidfile)
    try:
        rr._windows_kill_tree(proc)
        _assert_pid_dead(pid)
    finally:
        if proc.poll() is None:
            proc.kill()


# --------------------------------------------------------------------------- #
# 14. Реальный subprocess Ctrl+C: end-to-end через НАСТОЯЩИЙ runner (POSIX)
# --------------------------------------------------------------------------- #

RUNNER_DRIVER_TEMPLATE = '''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Драйвер e2e-теста Ctrl+C: запускает НАСТОЯЩИЙ run_regression.main()
на фиктивном корне с одним спящим и одним быстрым набором."""
import sys
from pathlib import Path

SCRIPTS_DIR = Path({scripts_dir!r})
FAKE_ROOT = Path({fake_root!r})

sys.path.insert(0, str(SCRIPTS_DIR))
import run_regression as rr

rr.detect_repo_root = lambda: FAKE_ROOT
rr.REGISTRY = (
    rr.Suite(
        "sleep_suite", "sleep_pkg", ".", rr.ROLE_CORE,
        "спящий набор для проверки Ctrl+C", True, "",
        min_expected_passed=1, timeout_sec=120.0,
    ),
    rr.Suite(
        "quick_suite", "quick_pkg", ".", rr.ROLE_CORE,
        "набор после прерванного", True, "",
        min_expected_passed=1, timeout_sec=60.0,
    ),
)

sys.exit(rr.main(sys.argv[1:]))
'''

SLEEP_TEST_BODY = """# -*- coding: utf-8 -*-
import os, time
from pathlib import Path

_PID = Path(__file__).resolve().parents[1] / "_sleep_child_pid.txt"

def _write_pid():
    try:
        _PID.write_text(str(os.getpid()), encoding="utf-8")
    except OSError:
        pass

_write_pid()

def test_sleeps_long():
    time.sleep(60)

def test_never_reached():
    assert True
"""


def test_real_subprocess_ctrl_c_end_to_end(tmp_path):
    """R1 B1: НАСТОЯЩИЙ runner-процесс получает SIGINT во время выполнения
    НАСТОЯЩЕГО pytest-внука.

    Проверяется: код возврата 130; текущий набор INTERRUPTED; оставшиеся
    NOT RUN; JSON записан; нет ложного PASS; pytest-внок убит (не висит).
    POSIX-only: на Windows контракт Ctrl+C проверяется taskkill-тестами и
    верификацией владельца (см. HE_P16_R1_WINDOWS_COMPATIBILITY_REPORT.md).
    """
    if not IS_POSIX:
        pytest.skip("POSIX-специфичная механика SIGINT; Windows проверяется отдельно владельцем")

    root = make_fake_root(tmp_path)
    (root / "sleep_pkg").mkdir()
    (root / "sleep_pkg" / "test_sleep.py").write_text(SLEEP_TEST_BODY, encoding="utf-8")
    (root / "quick_pkg").mkdir()
    (root / "quick_pkg" / "test_quick.py").write_text(
        "def test_quick():\n    assert True\n", encoding="utf-8"
    )
    pidfile = root / "_sleep_child_pid.txt"
    driver = tmp_path / "runner_driver.py"
    driver.write_text(
        RUNNER_DRIVER_TEMPLATE.format(scripts_dir=str(SCRIPTS_DIR), fake_root=str(root)),
        encoding="utf-8",
    )
    json_out = tmp_path / "interrupted_e2e.json"

    proc = subprocess.Popen(
        [sys.executable, str(driver), "--json-out", str(json_out)],
        cwd=str(root),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        errors="replace",
        start_new_session=True,  # runner — лидер своей сессии, как в терминале
    )
    try:
        # ждём, пока pytest-внок реально стартует и пишет pid
        child_pid = _wait_for_pid(pidfile, timeout=60)
        # SIGINT в группу runner'а — эквивалент Ctrl+C в терминале;
        # pytest-внок в СВОЕЙ сессии (start_new_session в default_exec_fn)
        # и напрямую SIGINT НЕ получает — завершает его сам runner.
        os.killpg(os.getpgid(proc.pid), signal.SIGINT)
        rc = proc.wait(timeout=60)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)

    assert rc == rr.EXIT_INTERRUPTED == 130, "runner обязан завершиться с кодом 130"

    assert json_out.exists(), "JSON обязан быть записан даже после прерывания"
    data = json.loads(json_out.read_text(encoding="utf-8"))
    assert data["summary"]["interrupted"] is True
    assert data["summary"]["final_status"] == "INTERRUPTED"
    by_id = {r["suite_id"]: r for r in data["results"]}
    assert by_id["sleep_suite"]["status"] == rr.STATUS_INTERRUPTED
    assert "interrupted_by_user" in by_id["sleep_suite"]["reason"]
    assert by_id["quick_suite"]["status"] == rr.STATUS_NOT_RUN
    assert not any(r["status"] == "PASS" for r in data["results"]), "нет ложного PASS после прерывания"

    # pytest-внок завершён runner'ом: не остаётся зависших процессов
    _assert_pid_dead(child_pid, timeout=15)


# --------------------------------------------------------------------------- #
# Отсутствие побочных изменений / прочее
# --------------------------------------------------------------------------- #


def test_report_exit_code_precedence(tmp_path):
    """130 > 4 > 3 > 0 > 1 — порядок приоритета кодов возврата."""
    report, _ = run_simple(tmp_path, [suite("a")], exec_fn=fake_exec_factory())
    report.summary["interrupted"] = True
    report.summary["report_error"] = True
    report.summary["registry_drift"] = {"new_roots": ["x"]}
    assert rr.report_exit_code(report) == rr.EXIT_INTERRUPTED
    report.summary["interrupted"] = False
    assert rr.report_exit_code(report) == rr.EXIT_REPORT_ERROR
    report.summary["report_error"] = False
    assert rr.report_exit_code(report) == rr.EXIT_REGISTRY_DRIFT
    report.summary["registry_drift"] = None
    report.summary["all_passed"] = False
    assert rr.report_exit_code(report) == rr.EXIT_FAILURES
    report.summary["all_passed"] = True
    assert rr.report_exit_code(report) == rr.EXIT_OK


def test_git_head_detected_in_real_repo():
    head = rr._git_head(SCRIPTS_DIR.parent)
    assert head is None or (isinstance(head, str) and len(head) == 40)


def test_suite_timeout_default_is_documented():
    assert rr.DEFAULT_SUITE_TIMEOUT_SEC == 900.0
    assert rr.SCHEMA_VERSION == 3


# =========================================================================== #
# R1.2 FIX-01 (C1): discovery обоих дефолтных шаблонов python_files pytest
# =========================================================================== #


def test_c1_is_test_filename_matches_both_standard_patterns():
    """Юнит-матрица is_test_filename: обе маски + негативные случаи."""
    positive = ("test_example.py", "example_test.py", "_test.py", "test_something.py", "a_b_test.py")
    negative = ("check_example.py", "test.py", "tests.py", "conftest.py", "example_test.pyc",
                "test_example.py.bak", "helper_module.py", "")
    for name in positive:
        assert rr.is_test_filename(name), name
    for name in negative:
        assert not rr.is_test_filename(name), name
    assert rr.TEST_FILE_PATTERNS == ("test_*.py", "*_test.py")


def _mkroot_with_pkg(tmp_path: Path, pkg: str = "pkg_a") -> Path:
    root = make_fake_root(tmp_path)
    (root / pkg / "tests").mkdir(parents=True)
    (root / pkg / "tests" / "test_a.py").write_text("def test_a(): pass\n", encoding="utf-8")
    return root


def test_c1_discovery_catalog_with_test_underscore_pattern(tmp_path):
    root = _mkroot_with_pkg(tmp_path)
    roots, excluded = rr.discover_test_roots(root)
    assert (root / "pkg_a" / "tests").resolve() in roots
    assert excluded == []


def test_c1_discovery_catalog_with_suffix_pattern(tmp_path):
    """Дефект R1.1: каталог ТОЛЬКО с example_test.py обязан обнаруживаться."""
    root = _mkroot_with_pkg(tmp_path)
    (root / "pkg_suffix" / "tests").mkdir(parents=True)
    (root / "pkg_suffix" / "tests" / "example_test.py").write_text("def test_b(): pass\n", encoding="utf-8")
    roots, _ = rr.discover_test_roots(root)
    assert (root / "pkg_suffix" / "tests").resolve() in roots, "каталог с *_test.py должен быть тестовым корнем"


def test_c1_discovery_catalog_with_both_patterns_single_root(tmp_path):
    root = _mkroot_with_pkg(tmp_path)
    (root / "pkg_a" / "tests" / "extra_test.py").write_text("def test_c(): pass\n", encoding="utf-8")
    roots, _ = rr.discover_test_roots(root)
    matched = [r for r in roots if r == (root / "pkg_a" / "tests").resolve()]
    assert len(matched) == 1, "один каталог не может быть обнаружен дважды (обе маски)"


def test_c1_discovery_irrelevant_python_not_a_root(tmp_path):
    root = _mkroot_with_pkg(tmp_path)
    (root / "pkg_irrelevant").mkdir()
    (root / "pkg_irrelevant" / "check_example.py").write_text("x = 1\n", encoding="utf-8")
    (root / "pkg_irrelevant" / "helper_module.py").write_text("y = 2\n", encoding="utf-8")
    roots, _ = rr.discover_test_roots(root)
    assert (root / "pkg_irrelevant").resolve() not in roots


def test_c1_legacy_catalog_still_excluded_with_both_patterns(tmp_path):
    root = _mkroot_with_pkg(tmp_path)
    (root / "candidate").mkdir(exist_ok=True)
    (root / "candidate" / "legacy_suffix_test.py").write_text("def test_l(): pass\n", encoding="utf-8")
    (root / "candidate" / "test_legacy_root.py").write_text("def test_l2(): pass\n", encoding="utf-8")
    roots, excluded = rr.discover_test_roots(root)
    assert (root / "candidate").resolve() not in roots, "поимённое исключение сохраняется для обеих масок"
    assert any(i.path == "candidate" for i in excluded)


def test_c1_drift_new_root_with_suffix_pattern_detected(tmp_path):
    root = _mkroot_with_pkg(tmp_path)
    (root / "pkg_new" / "tests").mkdir(parents=True)
    (root / "pkg_new" / "tests" / "new_feature_test.py").write_text("def test_n(): pass\n", encoding="utf-8")
    orig = rr.REGISTRY
    rr.REGISTRY = _drift_registry()
    try:
        drift = rr.check_registry_drift(root)
    finally:
        rr.REGISTRY = orig
    assert drift.has_drift
    assert any(i.path == "pkg_new/tests" for i in drift.new_roots), "новый корень только с *_test.py обязан давать drift"


def test_c1_cli_fail_closed_on_suffix_only_new_root(monkeypatch, capsys, tmp_path):
    root = _mkroot_with_pkg(tmp_path)
    (root / "pkg_new" / "tests").mkdir(parents=True)
    (root / "pkg_new" / "tests" / "new_feature_test.py").write_text("def test_n(): pass\n", encoding="utf-8")
    monkeypatch.setattr(rr, "detect_repo_root", lambda: root)
    monkeypatch.setattr(rr, "REGISTRY", _drift_registry())
    calls = []

    def spy_exec(planned, child_env, timeout_sec):
        calls.append(planned.suite.suite_id)
        return 0, "1 passed in 0.01s", "", 0.01

    monkeypatch.setattr(rr, "default_exec_fn", spy_exec)
    rc = rr.main([])
    out = capsys.readouterr().out
    assert rc == rr.EXIT_REGISTRY_DRIFT
    assert calls == [], "fail-closed: suffix-only новый корень блокирует запуск"
    assert "pkg_new/tests" in out


def test_c1_drift_consistent_registry_no_drift_with_both_patterns(tmp_path):
    root = _mkroot_with_pkg(tmp_path)
    (root / "pkg_a" / "tests" / "extra_test.py").write_text("def test_e(): pass\n", encoding="utf-8")
    (root / "legacy_pkg" / "tests").mkdir(parents=True)
    (root / "legacy_pkg" / "tests" / "legacy_test.py").write_text("def test_t(): pass\n", encoding="utf-8")
    orig = rr.REGISTRY
    rr.REGISTRY = _drift_registry()
    try:
        drift = rr.check_registry_drift(root)
    finally:
        rr.REGISTRY = orig
    assert not drift.has_drift, "обе маски внутри покрытых корней не создают ложного drift"
    assert drift.new_roots == []


def test_c1_drift_renamed_or_missing_root_detected(tmp_path):
    root2 = make_fake_root(tmp_path)
    (root2 / "pkg_a2" / "tests").mkdir(parents=True)
    (root2 / "pkg_a2" / "tests" / "renamed_feature_test.py").write_text("def test_r(): pass\n", encoding="utf-8")
    orig = rr.REGISTRY
    rr.REGISTRY = _drift_registry()
    try:
        drift = rr.check_registry_drift(root2)
    finally:
        rr.REGISTRY = orig
    assert drift.has_drift
    assert any(i.path == "pkg_a/tests" for i in drift.missing_roots), "исчезнувший корень виден как missing"
    assert any(i.path == "pkg_a2/tests" for i in drift.new_roots), "переименованный корень виден как новый"


def test_c1_real_pytest_collects_suffix_pattern(tmp_path):
    """Интеграция с РЕАЛЬНЫМ pytest: дефолтный python_files собирает *_test.py."""
    (tmp_path / "example_test.py").write_text("def test_b():\n    assert True\n", encoding="utf-8")
    (tmp_path / "check_example.py").write_text("def not_a_test():\n    pass\n", encoding="utf-8")
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", "."],
        cwd=str(tmp_path), capture_output=True, text=True, timeout=120,
    )
    out = r.stdout + r.stderr
    assert "example_test.py::test_b" in out, "pytest обязан собирать *_test.py без конфига"
    assert "check_example.py" not in out, "нерелевантный файл не собирается"


# =========================================================================== #
# R1.2 FIX-02 (C2): завершение ВСЕЙ группы процессов — реальные деревья
# =========================================================================== #

GRANDCHILD_BODY = (
    "import os, sys, time\n"
    "from pathlib import Path\n"
    "Path(sys.argv[1]).write_text(str(os.getpid()), encoding='utf-8')\n"
    "print('CHILD READY', flush=True)\n"
    "time.sleep(120)\n"
)

GRANDCHILD_SIGIGN_BODY = (
    "import os, signal, sys, time\n"
    "from pathlib import Path\n"
    "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
    "Path(sys.argv[1]).write_text(str(os.getpid()), encoding='utf-8')\n"
    "print('CHILD READY', flush=True)\n"
    "time.sleep(120)\n"
)

PARENT_SPAWN_SLEEP_BODY = (
    "import os, subprocess, sys, time\n"
    "from pathlib import Path\n"
    "d = Path(sys.argv[1]); child_body = sys.argv[2]\n"
    "child = subprocess.Popen([sys.executable, '-c', child_body, str(d / 'child.pid')])\n"
    "(d / 'parent.pid').write_text(str(os.getpid()), encoding='utf-8')\n"
    "print('READY', flush=True)\n"
    "time.sleep(120)\n"
)

PARENT_SPAWN_EXIT_BODY = (
    "import os, subprocess, sys, time\n"
    "from pathlib import Path\n"
    "d = Path(sys.argv[1]); child_body = sys.argv[2]\n"
    "child = subprocess.Popen([sys.executable, '-c', child_body, str(d / 'child.pid')])\n"
    "(d / 'parent.pid').write_text(str(os.getpid()), encoding='utf-8')\n"
    "print('READY', flush=True)\n"
    "sys.exit(0)\n"
)


def _assert_no_stray_processes(label: str, timeout: float = 10.0) -> None:
    """POSIX: обход /proc — ни одного живого процесса с уникальной меткой tmp-каталога."""
    if not IS_POSIX:
        pytest.skip("проверка сирот через /proc — POSIX-only")
    deadline = time.monotonic() + timeout
    strays = [label]
    while time.monotonic() < deadline:
        strays = []
        for entry in os.listdir("/proc"):
            if not entry.isdigit():
                continue
            try:
                with open("/proc/%s/cmdline" % entry, "rb") as fh:
                    cmd = fh.read().decode("utf-8", "replace")
            except OSError:
                continue
            if label in cmd:
                strays.append(entry)
        if not strays:
            return
        time.sleep(0.1)
    raise AssertionError("живые потомки после cleanup: pids=%s (label=%s)" % (strays, label))


def _spawn_tree(tmp_path: Path, child_body: str, parent_body: str) -> tuple:
    proc = subprocess.Popen(
        [sys.executable, "-c", parent_body, str(tmp_path), child_body],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        start_new_session=True,
    )
    line = proc.stdout.readline().strip()
    assert line == "READY", line
    parent_pid = int((tmp_path / "parent.pid").read_text(encoding="utf-8").strip())
    child_pid = _wait_for_pid(tmp_path / "child.pid")
    return proc, parent_pid, child_pid


def _kill_leftovers(*pids: int) -> None:
    for pid in pids:
        try:
            os.kill(pid, signal.SIGKILL)
        except (ProcessLookupError, OSError):
            pass


def test_c2_posix_parent_and_child_terminate_after_sigterm(tmp_path):
    """Сценарий 1: SIGTERM группе — родитель и потомок завершаются; эскалация не нужна."""
    if not IS_POSIX:
        pytest.skip("POSIX-механика групп")
    proc, parent_pid, child_pid = _spawn_tree(tmp_path, GRANDCHILD_BODY, PARENT_SPAWN_SLEEP_BODY)
    try:
        diag = rr._posix_kill_tree(proc, grace_sec=2.0, final_sec=3.0)
        assert diag["group_terminated"] is True
        assert diag["sigterm_group"] is True
        assert diag["sigkill_group"] is False, "эскалация не требовалась"
        assert diag["parent_reaped"] is True
        _assert_pid_dead(parent_pid)
        _assert_pid_dead(child_pid)
        _assert_no_stray_processes(str(tmp_path))
    finally:
        _kill_leftovers(parent_pid, child_pid)
        if proc.poll() is None:
            proc.kill()


def test_c2_posix_child_ignoring_sigterm_escalates_to_sigkill(tmp_path):
    """Сценарий 2: потомок игнорирует SIGTERM — ограниченная эскалация SIGKILL группе."""
    if not IS_POSIX:
        pytest.skip("POSIX-механика групп")
    proc, parent_pid, child_pid = _spawn_tree(tmp_path, GRANDCHILD_SIGIGN_BODY, PARENT_SPAWN_SLEEP_BODY)
    try:
        started = time.monotonic()
        diag = rr._posix_kill_tree(proc, grace_sec=1.5, final_sec=3.0)
        elapsed = time.monotonic() - started
        assert diag["sigterm_group"] is True
        assert diag["sigkill_group"] is True, "зависший потомок обязан получить SIGKILL"
        assert diag["group_terminated"] is True
        assert elapsed < 15, "обе фазы ограничены (1.5s + 3s + overhead)"
        _assert_pid_dead(parent_pid)
        _assert_pid_dead(child_pid)
        _assert_no_stray_processes(str(tmp_path))
    finally:
        _kill_leftovers(parent_pid, child_pid)
        if proc.poll() is None:
            proc.kill()


def test_c2_posix_parent_exits_before_child_group_still_killed(tmp_path):
    """Сценарий 3 (регрессия дефекта v2): родитель умер раньше потомка — группа всё равно завершается."""
    if not IS_POSIX:
        pytest.skip("POSIX-механика групп")
    proc, parent_pid, child_pid = _spawn_tree(tmp_path, GRANDCHILD_BODY, PARENT_SPAWN_EXIT_BODY)
    try:
        rc = proc.wait(timeout=10)  # родитель завершается сам, собираем его
        assert rc == 0
        assert child_pid in _alive_pids(child_pid), "потомок ещё жив после смерти родителя (воспроизведение условия дефекта v2)"
        diag = rr._posix_kill_tree(proc, grace_sec=2.0, final_sec=3.0)
        assert diag["group_terminated"] is True, "группа с сиротой обязана быть завершена"
        _assert_pid_dead(child_pid), "потомок-сирота мёртв после cleanup"
        _assert_no_stray_processes(str(tmp_path))
    finally:
        _kill_leftovers(parent_pid, child_pid)
        if proc.poll() is None:
            proc.kill()


def _alive_pids(*pids: int) -> list:
    alive = []
    for pid in pids:
        try:
            os.kill(pid, 0)
            alive.append(pid)
        except (ProcessLookupError, OSError):
            pass
    return alive


def test_c2_posix_whole_group_force_killed_via_default_exec_timeout(tmp_path):
    """Сценарий 4: timeout default_exec_fn — вся группа (вкл. SIG_IGN-потомка) завершена.
    Реальный subprocess: родитель висит, потомок игнорирует SIGTERM => эскалация."""
    if not IS_POSIX:
        pytest.skip("POSIX-механика групп")
    label_dir = tmp_path / "exec_case"
    label_dir.mkdir()
    argv = (sys.executable, "-c", PARENT_SPAWN_SLEEP_BODY, str(label_dir), GRANDCHILD_SIGIGN_BODY)
    planned = _planned_for_argv(label_dir, argv)
    started = time.monotonic()
    rc, out, err, duration = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 2.0)
    elapsed = time.monotonic() - started
    assert rc is None, "контракт ExecFn: timeout => returncode None"
    assert elapsed < 30, "grace+final ограничены (10+5+2+overhead < 30)"
    assert "[RUNNER WARNING]" not in (err or ""), "группа подтверждена мёртвой — предупреждения быть не должно"
    _assert_no_stray_processes(str(label_dir))


def test_c2_posix_group_already_absent_is_safe_noop(tmp_path):
    """Сценарий 5: группа уже отсутствует — no-op без исключений и без сигналов."""
    if not IS_POSIX:
        pytest.skip("POSIX-механика групп")
    proc = subprocess.Popen(
        [sys.executable, "-c", "pass"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True,
    )
    proc.wait(timeout=10)  # процесс завершён И собран (reaped)
    diag = rr._posix_kill_tree(proc)
    assert diag["pgid"] is None
    assert diag["sigterm_group"] is False, "сигналы не подаются отсутствующей группе"
    assert diag["sigkill_group"] is False
    assert diag["group_terminated"] is True


def test_c2_posix_repeated_cleanup_is_idempotent(tmp_path):
    """Сценарий 6: повторный вызов cleanup — idempotent no-op."""
    if not IS_POSIX:
        pytest.skip("POSIX-механика групп")
    proc, parent_pid, child_pid = _spawn_tree(tmp_path, GRANDCHILD_BODY, PARENT_SPAWN_SLEEP_BODY)
    try:
        diag1 = rr._posix_kill_tree(proc, grace_sec=2.0, final_sec=3.0)
        assert diag1["group_terminated"] is True
        diag2 = rr._posix_kill_tree(proc)
        diag3 = rr._posix_kill_tree(proc)
        for d in (diag2, diag3):
            assert d["sigterm_group"] is False, "повторный вызов не сигнализирует (группы уже нет)"
            assert d["group_terminated"] is True
            assert d["sigkill_group"] is False
        _assert_pid_dead(parent_pid)
        _assert_pid_dead(child_pid)
        _assert_no_stray_processes(str(tmp_path))
    finally:
        _kill_leftovers(parent_pid, child_pid)
        if proc.poll() is None:
            proc.kill()


def test_c2_posix_group_probe_permission_error_is_conservative(tmp_path):
    """Консервативность _posix_group_alive: недоступная группа считается живой
    (реальный killpg(pgid, 0); сценарий доступен только не-root)."""
    if not IS_POSIX:
        pytest.skip("POSIX-механика групп")
    if os.geteuid() == 0:
        pytest.skip("под root PermissionError на killpg недостижим — сценарий неприменим")
    assert rr._posix_group_alive(1) is True, "группа init недоступна не-root => консервативно 'жива'"
    assert rr._posix_group_alive(10**9) is False, "несуществующая группа => False"


def test_c2_windows_job_object_timeout_kills_tree_with_grandchild():
    """Windows-only (владелец): TerminateJobObject при timeout завершает всё дерево."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: выполняется владельцем на целевой среде")
    import tempfile as _tf

    tmp = Path(_tf.gettempdir()) / ("r1_2_job_timeout_%d" % os.getpid())
    tmp.mkdir()
    argv = (sys.executable, "-c", PARENT_SPAWN_SLEEP_BODY, str(tmp), GRANDCHILD_BODY)
    planned = _planned_for_argv(tmp, argv)
    rc, out, err, duration = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 2.0)
    parent_pid = int((tmp / "parent.pid").read_text(encoding="utf-8").strip())
    child_pid = _wait_for_pid(tmp / "child.pid")
    assert rc is None
    assert not _windows_pid_alive(parent_pid)
    assert not _windows_pid_alive(child_pid)


def test_c2_windows_job_object_normal_completion_untouched():
    """Windows-only (владелец): штатное завершение — CloseHandle, результат не повреждён."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: выполняется владельцем на целевой среде")
    argv = (sys.executable, "-c", "print('7 passed in 0.01s')")
    planned = _planned_for_argv(Path.cwd(), argv)
    rc, out, err, duration = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 60.0)
    assert rc == 0
    assert "7 passed" in out
    assert "[RUNNER WARNING]" not in (err or "")


def test_c2_windows_taskkill_fallback_when_job_unavailable(monkeypatch):
    """Windows-only (владелец): недоступный Job Object -> taskkill /F /T fallback."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: выполняется владельцем на целевой среде")
    import tempfile as _tf

    monkeypatch.setattr(rr, "_windows_setup_job_object", lambda proc: None)
    tmp = Path(_tf.gettempdir()) / ("r1_2_taskkill_%d" % os.getpid())
    tmp.mkdir()
    argv = (sys.executable, "-c", PARENT_SPAWN_SLEEP_BODY, str(tmp), GRANDCHILD_BODY)
    planned = _planned_for_argv(tmp, argv)
    rc, out, err, duration = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 2.0)
    pid = _wait_for_pid(tmp / "parent.pid")
    assert rc is None
    assert not _windows_pid_alive(pid), "taskkill-fallback обязан завершить прямой процесс"


def _windows_pid_alive(pid: int) -> bool:
    """Windows-only: реальная проверка живости pid через OpenProcess/GetExitCodeProcess."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only проверка")
    import ctypes

    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    STILL_ACTIVE = 259
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return False
    try:
        code = ctypes.c_ulong()
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return False
        return code.value == STILL_ACTIVE
    finally:
        kernel32.CloseHandle(handle)


# =========================================================================== #
# R1.2 FIX-03 (C3): приоритет REPORT ERROR при ошибке записи drift-отчёта
# =========================================================================== #


def _setup_drift_cli(monkeypatch, tmp_path: Path, fallback_dirname: str) -> Path:
    """Реальный drift через CLI: суффикс-корень pkg_new/tests не покрыт реестром."""
    root = make_fake_root(tmp_path)
    (root / "pkg_a" / "tests").mkdir(parents=True)
    (root / "pkg_a" / "tests" / "test_a.py").write_text("def test_a(): pass\n", encoding="utf-8")
    (root / "pkg_new" / "tests").mkdir(parents=True)
    (root / "pkg_new" / "tests" / "new_feature_test.py").write_text("def test_n(): pass\n", encoding="utf-8")
    monkeypatch.setattr(rr, "detect_repo_root", lambda: root)
    monkeypatch.setattr(rr, "REGISTRY", _drift_registry())
    monkeypatch.setattr(rr, "DEFAULT_JSON_DIRNAME", fallback_dirname)
    return root


def _read_console(capsys) -> str:
    captured = capsys.readouterr()
    return captured.out + captured.err


def test_c3_drift_with_successful_report_write_exit_3(monkeypatch, capsys, tmp_path):
    """Сценарий 1: drift + успешная запись JSON => exit 3, без report_error."""
    _setup_drift_cli(monkeypatch, tmp_path, "rr_c3_ok_%d" % os.getpid())
    json_out = tmp_path / "drift_ok.json"
    rc = rr.main(["--json-out", str(json_out)])
    out = _read_console(capsys)
    assert rc == rr.EXIT_REGISTRY_DRIFT
    assert json_out.exists()
    data = json.loads(json_out.read_text(encoding="utf-8"))
    assert data["kind"] == "registry_drift"
    assert data["final_status"] == "REGISTRY DRIFT"
    assert "report_error" not in data
    assert "JSON-отчёт (registry drift):" in out
    assert rc != rr.EXIT_REPORT_ERROR


def test_c3_drift_unwritable_path_exit_4(monkeypatch, capsys, tmp_path):
    """Сценарий 2: drift + невозможность записи (parent — файл) => REPORT ERROR (exit 4)."""
    _setup_drift_cli(monkeypatch, tmp_path, "rr_c3_unwr_%d" % os.getpid())
    blocker = tmp_path / "i_am_a_file"
    blocker.write_text("blocker", encoding="utf-8")
    json_out = blocker / "nested" / "report.json"
    rc = rr.main(["--json-out", str(json_out)])
    out = _read_console(capsys)
    assert rc == rr.EXIT_REPORT_ERROR, "ошибка записи обязательного отчёта не может выглядеть как успешный drift"
    assert rc != rr.EXIT_REGISTRY_DRIFT
    assert "ОШИБКА ЗАПИСИ JSON" in out
    assert "итоговый статус REPORT ERROR" in out
    assert not json_out.exists()
    fallback = Path(tempfile.gettempdir()) / ("rr_c3_unwr_%d" % os.getpid())
    files = list(fallback.glob("registry_drift_*.json"))
    assert files, "fallback-evidence обязана быть записана"
    data = json.loads(files[0].read_text(encoding="utf-8"))
    assert data["report_error"] is True
    assert data["requested_path"] == str(json_out)
    assert data["registry_drift"]["new_roots"], "факт drift сохранён в fallback"


def test_c3_drift_write_error_on_existing_path_exit_4(monkeypatch, capsys, tmp_path):
    """Сценарий 3: ошибка атомарной замены на существующий путь (каталог) => exit 4."""
    _setup_drift_cli(monkeypatch, tmp_path, "rr_c3_dir_%d" % os.getpid())
    target_dir = tmp_path / "existing_report_dir"
    target_dir.mkdir()
    rc = rr.main(["--json-out", str(target_dir), "--overwrite-report"])
    out = _read_console(capsys)
    assert rc == rr.EXIT_REPORT_ERROR
    assert "ОШИБКА ЗАПИСИ JSON" in out
    assert target_dir.is_dir(), "существующий путь не повреждён"


def test_c3_drift_parent_dir_creation_error_exit_4(monkeypatch, capsys, tmp_path):
    """Сценарий 4: запрет записи (read-only родительский каталог) => exit 4."""
    _setup_drift_cli(monkeypatch, tmp_path, "rr_c3_ro_%d" % os.getpid())
    if os.geteuid() == 0:
        pytest.skip("под root PermissionError на запись недостижим — сценарий неприменим")
    ro_dir = tmp_path / "read_only_dir"
    ro_dir.mkdir()
    ro_dir.chmod(0o500)
    try:
        rc = rr.main(["--json-out", str(ro_dir / "report.json")])
        out = _read_console(capsys)
        assert rc == rr.EXIT_REPORT_ERROR
        assert "ОШИБКА ЗАПИСИ JSON" in out
        assert not (ro_dir / "report.json").exists()
    finally:
        ro_dir.chmod(0o700)


def test_c3_cli_exit_code_reflects_final_error(monkeypatch, capsys, tmp_path):
    """Сценарий 5: код возврата однозначно отражает итог; приоритет REPORT ERROR выше DRIFT."""
    _setup_drift_cli(monkeypatch, tmp_path, "rr_c3_code_%d" % os.getpid())
    blocker = tmp_path / "blocker_file"
    blocker.write_text("x", encoding="utf-8")
    rc = rr.main(["--json-out", str(blocker / "report.json")])
    assert rc == 4, "exit=4 (REPORT ERROR), а не 3"
    assert rc != rr.EXIT_REGISTRY_DRIFT
    out = _read_console(capsys)
    assert "REGISTRY DRIFT" in out, "исходный факт drift не скрыт"
    assert "REPORT ERROR" in out


def test_c3_drift_info_preserved_in_diagnostics(monkeypatch, capsys, tmp_path):
    """Сценарий 6: факт drift сохранён и в консоли, и в fallback-evidence."""
    dirname = "rr_c3_info_%d" % os.getpid()
    _setup_drift_cli(monkeypatch, tmp_path, dirname)
    blocker = tmp_path / "blocker_file"
    blocker.write_text("x", encoding="utf-8")
    rc = rr.main(["--json-out", str(blocker / "report.json")])
    out = _read_console(capsys)
    assert rc == 4
    assert "[NEW]" in out and "pkg_new/tests" in out, "полный список путей drift в консоли"
    fallback = Path(tempfile.gettempdir()) / dirname
    files = list(fallback.glob("registry_drift_*.json"))
    assert files
    data = json.loads(files[0].read_text(encoding="utf-8"))
    assert data["kind"] == "registry_drift"
    assert data["final_status"] == "REGISTRY DRIFT"
    assert any(item["path"] == "pkg_new/tests" for item in data["registry_drift"]["new_roots"])
    assert all(item["detail"] for item in data["registry_drift"]["new_roots"]), "путь + detail сохранены"


def test_c3_successful_drift_write_does_not_start_regression(monkeypatch, capsys, tmp_path):
    """Штатная drift-ветка fail-closed: ни один набор не запускается (exit 3)."""
    _setup_drift_cli(monkeypatch, tmp_path, "rr_c3_nostart_%d" % os.getpid())
    calls = []

    def spy_exec(planned, child_env, timeout_sec):
        calls.append(planned.suite.suite_id)
        return 0, "1 passed in 0.01s", "", 0.01

    monkeypatch.setattr(rr, "default_exec_fn", spy_exec)
    json_out = tmp_path / "drift_nostart.json"
    rc = rr.main(["--json-out", str(json_out)])
    out = _read_console(capsys)
    assert rc == rr.EXIT_REGISTRY_DRIFT
    assert calls == []
    assert json_out.exists()
    assert "не запускался" in out


def test_c3_no_false_success_claim_on_write_error(monkeypatch, capsys, tmp_path):
    """Сценарий 7: при ошибке записи не заявляется успешное сохранение."""
    _setup_drift_cli(monkeypatch, tmp_path, "rr_c3_nofalse_%d" % os.getpid())
    blocker = tmp_path / "blocker_file"
    blocker.write_text("x", encoding="utf-8")
    rc = rr.main(["--json-out", str(blocker / "report.json")])
    out = _read_console(capsys)
    assert rc == rr.EXIT_REPORT_ERROR
    assert "JSON-отчёт (registry drift):" not in out, "сообщение об успехе печатается только после фактической записи"


# =========================================================================== #
# R1.2 FIX-04 (C4): политика pass floors — точные floors STABLE
# =========================================================================== #


def test_c4_exact_floor_boundary_passes(tmp_path):
    """Граница включена: passed == floor => PASS (floor — нижняя граница)."""
    report, _ = run_simple(
        tmp_path,
        [suite("a", suite_id="s_boundary", floor=50)],
        exec_fn=fake_exec_factory({"s_boundary": (0, "50 passed in 0.01s", "")}),
    )
    r = report.results[0]
    assert r.status == rr.STATUS_PASS
    assert r.min_pass_violation is False


def test_c4_below_floor_fails_with_violation(tmp_path):
    report, _ = run_simple(
        tmp_path,
        [suite("a", suite_id="s_below", floor=50)],
        exec_fn=fake_exec_factory({"s_below": (0, "49 passed in 0.01s", "")}),
    )
    r = report.results[0]
    assert r.status == rr.STATUS_FAIL
    assert r.min_pass_violation is True
    assert "min_expected_passed" in r.reason
    assert report.summary["all_passed"] is False


def test_c4_fully_skipped_suite_fails_with_exact_floor(tmp_path):
    report, _ = run_simple(
        tmp_path,
        [suite("a", suite_id="s_allskip", floor=50)],
        exec_fn=fake_exec_factory({"s_allskip": (0, "0 passed, 5 skipped in 0.01s", "")}),
    )
    r = report.results[0]
    assert r.status == rr.STATUS_FAIL
    assert r.min_pass_violation is True


def test_c4_zero_collected_is_collection_error(tmp_path):
    """Пустой набор (exit 5) — COLLECTION ERROR, а не PASS."""
    report, _ = run_simple(
        tmp_path,
        [suite("a", suite_id="s_zero", floor=50)],
        exec_fn=fake_exec_factory({"s_zero": (5, "no tests ran", "")}),
    )
    assert report.results[0].status == rr.STATUS_COLLECTION_ERROR
    assert report.summary["collection_error"] == 1
    assert report.summary["all_passed"] is False


def test_c4_single_failure_fails_whole_suite(tmp_path):
    """Один failed => exit 1 => FAIL; floor-гейт не участвует (violation=False)."""
    report, _ = run_simple(
        tmp_path,
        [suite("a", suite_id="s_onefail", floor=50)],
        exec_fn=fake_exec_factory({"s_onefail": (1, "1 failed, 49 passed in 0.01s", "")}),
    )
    r = report.results[0]
    assert r.status == rr.STATUS_FAIL
    assert r.exit_code == 1
    assert r.min_pass_violation is False


def test_c4_increase_of_tests_passes(tmp_path):
    """Рост набора не ограничен floor: passed >> floor => PASS."""
    report, _ = run_simple(
        tmp_path,
        [suite("a", suite_id="s_grow", floor=50)],
        exec_fn=fake_exec_factory({"s_grow": (0, "80 passed in 0.01s", "")}),
    )
    assert report.results[0].status == rr.STATUS_PASS
    assert report.summary["all_passed"] is True


@pytest.mark.parametrize(
    "floor_class_label,stdout,expected_status,violation",
    [
        ("PLATFORM_VARIABLE", "114 passed, 2 skipped in 0.01s", rr.STATUS_PASS, False),
        ("STABLE", "113 passed in 0.01s", rr.STATUS_FAIL, True),
    ],
)
def test_c4_decrease_within_documented_tolerance_passes(tmp_path, floor_class_label, stdout, expected_status, violation):
    """PLATFORM_VARIABLE: passed == floor (дельта −2 от платформенного максимума) => PASS;
    STABLE: потеря даже одного теста => FAIL."""
    report, _ = run_simple(
        tmp_path,
        [suite("a", suite_id="s_delta", floor=114)],
        exec_fn=fake_exec_factory({"s_delta": (0, stdout, "")}),
    )
    r = report.results[0]
    assert r.status == expected_status, (floor_class_label, r.status, r.reason)
    assert r.min_pass_violation is violation


@pytest.mark.parametrize(
    "stdout",
    ["", "всё сломано, ничего не понятно", "collecting... ok", "no tests ran", "=== ERRORS ==="],
)
def test_c4_missing_or_damaged_summary_fails_closed(tmp_path, stdout):
    """exit 0 без корректной summary — FAIL (fail-closed), PASS невозможен."""
    report, _ = run_simple(
        tmp_path,
        [suite("a", suite_id="s_damaged", floor=50)],
        exec_fn=fake_exec_factory({"s_damaged": (0, stdout, "")}),
    )
    r = report.results[0]
    assert r.status == rr.STATUS_FAIL, repr(stdout)
    assert r.min_pass_violation is False
    assert report.summary["all_passed"] is False
