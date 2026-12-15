#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HE-P16 T-0 — единый регрессионный запускатель репозитория Samsung-V4-CORE.

Запуск из корня репозитория (Windows / Python 3.11):

    py -3.11 scripts/run_regression.py
    py -3.11 scripts/run_regression.py --list
    py -3.11 scripts/run_regression.py --dry-run
    py -3.11 scripts/run_regression.py --include-legacy
    py -3.11 scripts/run_regression.py --json-out PATH

Назначение и границы (задание T-0):
  * каждый regression-набор запускается ОТДЕЛЬНЫМ pytest-процессом
    (никакого общего pytest-discovery);
  * используется фактический интерпретатор, которым запущен сам скрипт
    (sys.executable) — при запуске `py -3.11` это Python 3.11;
  * результат каждого пакета фиксируется отдельно (PASS/FAIL/NOT RUN/SKIP);
  * сбор результатов продолжается после отказа пакета;
  * ненулевой exit code при любом провале (включая NOT RUN);
  * машиночитаемый JSON-отчёт стабильной схемы;
  * runner НЕ изменяет исходный код и тестовые данные, НЕ удаляет
    пользовательские отчёты, НЕ использует сеть/брокера/внешние сервисы,
    НЕ запускает торговые сценарии, НЕ исправляет тесты автоматически;
  * управление кешем безопасно и предсказуемо: существующие каталоги
    .pytest_cache / __pycache__ НИКОГДА не удаляются и не изменяются;
    дочерним pytest-процессам задаётся PYTHONDONTWRITEBYTECODE=1 и
    флаг -p no:cacheprovider, чтобы прогон не создавал новые кеш-каталоги
    (точные листинги каталогов в AST-тестах ряда пакетов
    order-зависимы от появления __pycache__ — см.
    HE_P16_T0_REGRESSION_RUNNER_REPORT.md);
  * запрет запуска не из корня репозитория (проверка маркеров корня и cwd).

Набор regression-наборов — ЯВНЫЙ НЕИЗМЕНЯЕМЫЙ кортеж REGISTRY ниже.
Источники списка: фактическое дерево репозитория (HEAD 644e58c9...) и
принятые per-package протоколы (HE_P16_STAGE_F1_REGRESSION_LOG.txt,
HE_P16_STAGE_F1_CORRECTION_03R1_REGRESSION_LOG.txt); устаревшие списки
из старых отчётов не копировались.

Только stdlib; никаких новых зависимостей.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

SCHEMA_VERSION = 1

EXIT_OK = 0
EXIT_FAILURES = 1
EXIT_USAGE = 2
EXIT_INTERRUPTED = 130

STATUS_PASS = "PASS"
STATUS_FAIL = "FAIL"
STATUS_SKIP = "SKIP"
STATUS_NOT_RUN = "NOT RUN"

ROLE_CORE = "CORE"
ROLE_VERIFICATION = "VERIFICATION"
ROLE_LEGACY = "LEGACY"

DEFAULT_JSON_OUT = ("scripts", "artifacts", "regression_report.json")

STDOUT_TAIL_LINES = 60
STDERR_TAIL_LINES = 60

# --------------------------------------------------------------------------- #
# Типизированные ошибки
# --------------------------------------------------------------------------- #


class RegressionError(Exception):
    """Базовая ошибка запускателя."""


class RegressionConfigError(RegressionError):
    """Некорректная конфигурация запуска (не из корня, нет интерпретатора)."""


class RegressionUsageError(RegressionError):
    """Некорректные аргументы командной строки."""


# --------------------------------------------------------------------------- #
# Явный неизменяемый список regression-наборов
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Suite:
    """Один regression-набор: точная команда и условия запуска."""

    suite_id: str
    target: str          # аргумент pytest (относительно cwd набора)
    cwd: str             # рабочая директория относительно корня репозитория
    role: str            # CORE | VERIFICATION | LEGACY
    purpose: str         # назначение набора
    in_default_regression: bool
    exclude_reason: str  # "" если входит в основной regression


REGISTRY: Tuple[Suite, ...] = (
    # — База H.3 / H.2 --------------------------------------------------------
    Suite(
        "h3_strategy_runtime",
        "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests",
        ".",
        ROLE_CORE,
        "H.3 strategy_runtime: RuntimeInstance/RuntimeState/events/identity/blocks/persistence (strict restore, OD-10)",
        True,
        "",
    ),
    Suite(
        "h2_integrated_verified",
        "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests",
        ".",
        ROLE_CORE,
        "H.2 contract layer: definitions/profiles/passports/selection/validators",
        True,
        "",
    ),
    # — Пакеты ядра -----------------------------------------------------------
    Suite(
        "exit_contracts",
        "exit_contracts/tests",
        ".",
        ROLE_CORE,
        "HE-P16 Stage B/C/D/E контракты: TC-1..TC-4, TC-3 state document, FR-1 носитель (bar_progression), AST-границы",
        True,
        "",
    ),
    Suite(
        "exit_glue",
        "exit_glue/tests",
        ".",
        ROLE_CORE,
        "HE-P16 Stage C/D provisioning glue: PositionContextWiring/HistoricalContextWiring, adversarial A-J",
        True,
        "",
    ),
    Suite(
        "runtime_orchestration",
        "runtime_orchestration/tests",
        ".",
        ROLE_CORE,
        "H.5: SequentialEventLoop, EventDispatcher, RuntimeAssembler, deterministic_stream_merge, ordering",
        True,
        "",
    ),
    Suite(
        "virtual_execution",
        "virtual_execution/tests",
        ".",
        ROLE_CORE,
        "H7.5: ExecutionEngine, ExecutionCompositionRoot, протокол двух журналов, EXECUTION_DISABLED",
        True,
        "",
    ),
    Suite(
        "virtual_position",
        "virtual_position/tests",
        ".",
        ROLE_CORE,
        "H7.3.1 VPM: lifecycle, journal, recovery, reset, watermark (единственный владелец позиции/PnL)",
        True,
        "",
    ),
    Suite(
        "decision_engine",
        "decision_engine/tests",
        ".",
        ROLE_CORE,
        "H.6 Decision Engine / DecisionInputAdapter (state_version_after только из DispatchOutcome)",
        True,
        "",
    ),
    Suite(
        "decision_stream",
        "decision_stream/tests",
        ".",
        ROLE_CORE,
        "H7.0 DecisionStreamReader (в т.ч. ResetNotice)",
        True,
        "",
    ),
    Suite(
        "signal_interpretation",
        "signal_interpretation/tests",
        ".",
        ROLE_CORE,
        "H7.1 SignalInterpreter",
        True,
        "",
    ),
    Suite(
        "risk_gate",
        "risk_gate/tests",
        ".",
        ROLE_CORE,
        "H7.2.5 RiskGate",
        True,
        "",
    ),
    Suite(
        "audit_ledger",
        "audit_ledger/tests",
        ".",
        ROLE_CORE,
        "H7.4 AuditLedger/journal/reconcile (включая AST-тест точного состава пакета test_G6)",
        True,
        "",
    ),
    Suite(
        "execution_audit_glue",
        "execution_audit_glue/tests",
        ".",
        ROLE_CORE,
        "H7.4 glue: ExecutionAuditCoordinator, watermark после RECONCILED",
        True,
        "",
    ),
    Suite(
        "historical_engine",
        "historical_engine/tests",
        ".",
        ROLE_CORE,
        "HE-1..HE-4 + Stage F1/F1-Corrections: драйвер, virtual_integration, сертификация, контур носителя, restore, корреляция, payload parity, non-BAR witness",
        True,
        "",
    ),
    # — Verification ----------------------------------------------------------
    Suite(
        "h7_5_gate2_pre",
        "verification/h7_5_gate2_pre/tests",
        ".",
        ROLE_VERIFICATION,
        "H7.5 gate2 pre-verification (TOBL-эквивалентность исполнения)",
        True,
        "",
    ),
    Suite(
        "h7_6_r2",
        "verification/h7_6_r2",
        ".",
        ROLE_VERIFICATION,
        "H7.6 durable_persistence round 2 (fault injection, write-once, NTFS)",
        True,
        "",
    ),
    Suite(
        "h7_6_r3",
        "verification/h7_6_r3",
        ".",
        ROLE_VERIFICATION,
        "H7.6 round 3",
        True,
        "",
    ),
    Suite(
        "h7_6_r4",
        "verification/h7_6_r4",
        ".",
        ROLE_VERIFICATION,
        "H7.6 round 4 (segment/metadata store, chains, coordinator cycle)",
        True,
        "",
    ),
    Suite(
        "h7_6_r5",
        "verification/h7_6_r5",
        ".",
        ROLE_VERIFICATION,
        "H7.6 round 5",
        True,
        "",
    ),
    Suite(
        "h7_6_r6",
        "verification/h7_6_r6",
        ".",
        ROLE_VERIFICATION,
        "H7.6 round 6",
        True,
        "",
    ),
    Suite(
        "h7_6_r7",
        "verification/h7_6_r7",
        ".",
        ROLE_VERIFICATION,
        "H7.6 round 7",
        True,
        "",
    ),
    Suite(
        "h7_6_r8",
        "verification/h7_6_r8",
        ".",
        ROLE_VERIFICATION,
        "H7.6 round 8 (медленный набор: ~20-55с)",
        True,
        "",
    ),
    # — Legacy ----------------------------------------------------------------
    Suite(
        "candidate_legacy",
        "tests",
        "candidate",
        ROLE_LEGACY,
        "LEGACY-стек candidate: брокерский SDK/telegram/pandas (выполняется ТОЛЬКО из cwd=candidate; "
        "из корня — pre-existing collection error: conftest.py импортирует модуль main). "
        "Известные environmental отказы: 9 failed (pandas_ta_classic-заглушка без реального API) "
        "на 549 passed + 35 skipped — пре-существующее состояние, задокументированное в F0 §4.6 и F1-логе. "
        "НЕ является частью production regression и НЕ считается зелёным набором.",
        False,
        "LEGACY: отдельный легаси-стек (брокерский SDK), известные environmental отказы, "
        "требует отдельного cwd; в production regression не входит и зелёным не объявляется "
        "(см. HE_P16_STAGE_F1_REGRESSION_LOG.txt, раздел candidate)",
    ),
)

ROOT_MARKERS: Tuple[str, ...] = (
    "HE_P16_STAGE_F0_DECISION_REGISTER.md",
    "historical_engine",
    "exit_contracts",
    "exit_glue",
    "virtual_execution",
)

PYTEST_BASE_ARGS: Tuple[str, ...] = ("-m", "pytest", "-q", "-p", "no:cacheprovider")


# --------------------------------------------------------------------------- #
# Планирование
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class PlannedSuite:
    """Конкретная команда для одного набора (argv — авторитетная форма)."""

    suite: Suite
    argv: Tuple[str, ...]
    command_display: str          # Windows-совместимое представление (subprocess.list2cmdline)
    cwd_abs: Path
    target_abs: Path
    target_exists: bool


@dataclass
class SuiteResult:
    suite_id: str
    status: str                    # PASS | FAIL | NOT RUN | SKIP
    exit_code: Optional[int]
    duration_sec: Optional[float]
    command_argv: Tuple[str, ...]
    command_display: str
    cwd: str
    parsed_counts: Dict[str, Optional[int]] = field(default_factory=dict)
    summary_line: str = ""
    reason: str = ""
    stdout_tail: str = ""
    stderr_tail: str = ""


@dataclass
class RunReport:
    schema_version: int
    started_utc: str
    finished_utc: str
    python_executable: str
    python_version: str
    interpreter_note: str
    repo_root: str
    git_head: Optional[str]
    argv: Tuple[str, ...]
    include_legacy: bool
    environment_notes: List[str]
    plan: List[Dict[str, Any]]
    results: List[SuiteResult]
    summary: Dict[str, Any]

    def to_json_dict(self) -> Dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "run": {
                "started_utc": self.started_utc,
                "finished_utc": self.finished_utc,
                "python_executable": self.python_executable,
                "python_version": self.python_version,
                "interpreter_note": self.interpreter_note,
                "repo_root": self.repo_root,
                "git_head": self.git_head,
                "runner_argv": list(self.argv),
                "include_legacy": self.include_legacy,
                "environment_notes": list(self.environment_notes),
            },
            "plan": self.plan,
            "results": [
                {
                    "suite_id": r.suite_id,
                    "status": r.status,
                    "exit_code": r.exit_code,
                    "duration_sec": r.duration_sec,
                    "command_argv": list(r.command_argv),
                    "command_display": r.command_display,
                    "cwd": r.cwd,
                    "parsed_counts": dict(r.parsed_counts),
                    "summary_line": r.summary_line,
                    "reason": r.reason,
                    "stdout_tail": r.stdout_tail,
                    "stderr_tail": r.stderr_tail,
                }
                for r in self.results
            ],
            "summary": self.summary,
        }


def detect_repo_root(script_path: Optional[Path] = None) -> Path:
    """Корень репозитория = родитель каталога scripts/; проверка маркеров и cwd."""
    resolved = Path(script_path).resolve() if script_path is not None else Path(__file__).resolve()
    root = resolved.parent.parent
    missing = [m for m in ROOT_MARKERS if not (root / m).exists()]
    if missing:
        raise RegressionConfigError(
            "run_regression.py должен находиться в scripts/ корня репозитория "
            "Samsung-V4-CORE; не найдены маркеры корня: %s (root=%s)" % (", ".join(missing), root)
        )
    cwd = Path.cwd().resolve()
    if cwd != root:
        raise RegressionConfigError(
            "Запуск разрешён только из корня репозитория.\n"
            "  ожидаемый cwd: %s\n  фактический cwd: %s\n"
            "Команда: py -3.11 scripts/run_regression.py  (из корня репозитория)" % (root, cwd)
        )
    return root


def select_suites(include_legacy: bool) -> Tuple[List[Suite], List[Suite]]:
    """Разделение реестра на выбранные и явно пропущенные (SKIP)."""
    selected: List[Suite] = []
    skipped: List[Suite] = []
    for suite in REGISTRY:
        if suite.in_default_regression:
            selected.append(suite)
        elif include_legacy:
            selected.append(suite)
        else:
            skipped.append(suite)
    return selected, skipped


def build_command_display(argv: Sequence[str]) -> str:
    """Отображаемая форма команды (кавычки по правилам Windows CRT)."""
    return subprocess.list2cmdline(list(argv))


def build_plan(root: Path, suites: Sequence[Suite], python_executable: str) -> List[PlannedSuite]:
    """Формирование точных команд; существование цели проверяется сразу (диагностика)."""
    if not python_executable:
        raise RegressionConfigError("Путь к интерпретатору Python пуст (sys.executable не определён).")
    planned: List[PlannedSuite] = []
    for suite in suites:
        cwd_abs = (root / suite.cwd).resolve()
        target_abs = (root / suite.cwd / suite.target).resolve()
        argv = (python_executable,) + PYTEST_BASE_ARGS + (suite.target,)
        planned.append(
            PlannedSuite(
                suite=suite,
                argv=argv,
                command_display=build_command_display(argv),
                cwd_abs=cwd_abs,
                target_abs=target_abs,
                target_exists=target_abs.exists(),
            )
        )
    return planned


# --------------------------------------------------------------------------- #
# Разбор вывода pytest (best-effort; классификация ТОЛЬКО по exit code)
# --------------------------------------------------------------------------- #

_COUNT_PATTERNS: Tuple[Tuple[str, str], ...] = (
    ("passed", r"(\d+) passed"),
    ("failed", r"(\d+) failed"),
    ("skipped", r"(\d+) skipped"),
    ("errors", r"(\d+) error"),
    ("warnings", r"(\d+) warning"),
    ("deselected", r"(\d+) deselected"),
)


def parse_pytest_summary(stdout: str) -> Tuple[Dict[str, Optional[int]], str]:
    """Извлечение счётчиков из последней содержательной строки вывода pytest."""
    counts: Dict[str, Optional[int]] = {key: None for key, _ in _COUNT_PATTERNS}
    meaningful = ""
    for line in reversed(stdout.splitlines()):
        stripped = line.strip()
        if not stripped:
            continue
        meaningful = stripped
        break
    if meaningful:
        for key, pattern in _COUNT_PATTERNS:
            m = re.search(pattern, meaningful)
            if m:
                counts[key] = int(m.group(1))
    return counts, meaningful


def _tail(text: str, max_lines: int) -> str:
    lines = text.splitlines()
    return "\n".join(lines[-max_lines:])


# --------------------------------------------------------------------------- #
# Исполнение
# --------------------------------------------------------------------------- #

ExecFn = Callable[[PlannedSuite, Dict[str, str]], Tuple[int, str, str, float]]


def default_exec_fn(planned: PlannedSuite, child_env: Dict[str, str]) -> Tuple[int, str, str, float]:
    """Реальный запуск одного pytest-процесса; корректная обработка Ctrl+C."""
    started = time.monotonic()
    proc = subprocess.Popen(
        list(planned.argv),
        cwd=str(planned.cwd_abs),
        env=child_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        errors="replace",
    )
    try:
        stdout, stderr = proc.communicate()
    except KeyboardInterrupt:
        try:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
        finally:
            raise
    duration = time.monotonic() - started
    return (proc.returncode if proc.returncode is not None else -1), (stdout or ""), (stderr or ""), duration


def _existing_cache_dirs(root: Path) -> List[str]:
    """Read-only обход: существующие кеш-каталоги (НИКОГДА не удаляются runner'ом)."""
    found: List[str] = []
    for dirpath, dirnames, _files in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for name in list(dirnames):
            if name in ("__pycache__", ".pytest_cache"):
                rel = os.path.relpath(os.path.join(dirpath, name), root)
                found.append(rel.replace(os.sep, "/"))
                if len(found) >= 20:
                    return found
    return found


def _git_head(root: Path) -> Optional[str]:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=str(root),
            capture_output=True,
            text=True,
            check=True,
            timeout=15,
        )
        return out.stdout.strip() or None
    except (subprocess.SubprocessError, OSError):
        return None


def _utc_now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def execute_plan(
    plan: Sequence[PlannedSuite],
    skipped_suites: Sequence[Suite],
    *,
    repo_root: Path,
    runner_argv: Sequence[str],
    include_legacy: bool,
    exec_fn: ExecFn = default_exec_fn,
    json_out: Optional[Path] = None,
    stream: Any = sys.stdout,
) -> RunReport:
    """Последовательный запуск наборов; сбор результатов продолжается после отказа."""
    started_utc = _utc_now()
    started_monotonic = time.monotonic()

    python_executable = plan[0].argv[0] if plan else sys.executable
    python_version = "%d.%d.%d" % sys.version_info[:3]
    interpreter_note = ""
    if sys.version_info[:2] != (3, 11):
        interpreter_note = (
            "Базовый Python задания — 3.11; фактический интерпретатор прогона: %s. "
            "Запуск не блокируется (прецедент принятых прогонов), факт фиксируется в отчёте." % python_version
        )

    child_env = os.environ.copy()
    child_env["PYTHONDONTWRITEBYTECODE"] = "1"

    environment_notes: List[str] = []
    caches = _existing_cache_dirs(repo_root)
    if caches:
        environment_notes.append(
            "В рабочем дереве уже существуют кеш-каталоги (runner их НЕ удаляет и НЕ изменяет): "
            + ", ".join(caches)
        )
    environment_notes.append(
        "Политика кеша: PYTHONDONTWRITEBYTECODE=1 и pytest -p no:cacheprovider у дочерних процессов; "
        "новые .pytest_cache/__pycache__ прогоном не создаются."
    )

    results: List[SuiteResult] = []
    interrupted = False
    interrupted_index = -1

    for index, planned in enumerate(plan):
        suite = planned.suite
        base_kwargs: Dict[str, Any] = {
            "suite_id": suite.suite_id,
            "command_argv": planned.argv,
            "command_display": planned.command_display,
            "cwd": suite.cwd,
        }
        if not planned.target_exists:
            results.append(
                SuiteResult(
                    status=STATUS_NOT_RUN,
                    exit_code=None,
                    duration_sec=None,
                    reason="target_not_found: %s (cwd=%s)" % (suite.target, suite.cwd),
                    **base_kwargs,
                )
            )
            print("[%s] %-24s %s" % (STATUS_NOT_RUN, suite.suite_id, results[-1].reason), file=stream)
            continue

        if interrupted:
            results.append(
                SuiteResult(
                    status=STATUS_NOT_RUN,
                    exit_code=None,
                    duration_sec=None,
                    reason="not_started_after_interrupt",
                    **base_kwargs,
                )
            )
            continue

        print(
            "[%2d/%2d] RUN  %-24s cwd=%s" % (index + 1, len(plan), suite.suite_id, suite.cwd),
            file=stream,
        )
        stream.flush()
        try:
            returncode, stdout, stderr, duration = exec_fn(planned, child_env)
        except KeyboardInterrupt:
            interrupted = True
            interrupted_index = index
            results.append(
                SuiteResult(
                    status=STATUS_NOT_RUN,
                    exit_code=None,
                    duration_sec=None,
                    reason="interrupted_by_user (Ctrl+C)",
                    **base_kwargs,
                )
            )
            print("[%s] %s прерван пользователем" % (STATUS_NOT_RUN, suite.suite_id), file=stream)
            continue

        counts, summary_line = parse_pytest_summary(stdout)
        status = STATUS_PASS if returncode == 0 else STATUS_FAIL
        reason = "" if returncode == 0 else "pytest exit code %d" % returncode
        results.append(
            SuiteResult(
                status=status,
                exit_code=returncode,
                duration_sec=round(duration, 3),
                parsed_counts=counts,
                summary_line=summary_line,
                reason=reason,
                stdout_tail=_tail(stdout, STDOUT_TAIL_LINES),
                stderr_tail=_tail(stderr, STDERR_TAIL_LINES),
                **base_kwargs,
            )
        )
        print(
            "[%s] %-24s %s (%.2fs)"
            % (status, suite.suite_id, summary_line or ("exit=%d" % returncode), duration),
            file=stream,
        )

    for suite in skipped_suites:
        results.append(
            SuiteResult(
                suite_id=suite.suite_id,
                status=STATUS_SKIP,
                exit_code=None,
                duration_sec=None,
                command_argv=(),
                command_display="",
                cwd=suite.cwd,
                reason=suite.exclude_reason or "not_selected",
            )
        )

    pass_n = sum(1 for r in results if r.status == STATUS_PASS)
    fail_n = sum(1 for r in results if r.status == STATUS_FAIL)
    not_run_n = sum(1 for r in results if r.status == STATUS_NOT_RUN)
    skip_n = sum(1 for r in results if r.status == STATUS_SKIP)
    selected_n = len(plan)
    all_passed = bool(fail_n == 0 and not_run_n == 0 and selected_n > 0)

    finished_utc = _utc_now()
    report = RunReport(
        schema_version=SCHEMA_VERSION,
        started_utc=started_utc,
        finished_utc=finished_utc,
        python_executable=python_executable,
        python_version=python_version,
        interpreter_note=interpreter_note,
        repo_root=str(repo_root),
        git_head=_git_head(repo_root),
        argv=tuple(runner_argv),
        include_legacy=include_legacy,
        environment_notes=environment_notes,
        plan=[
            {
                "suite_id": p.suite.suite_id,
                "role": p.suite.role,
                "target": p.suite.target,
                "cwd": p.suite.cwd,
                "purpose": p.suite.purpose,
                "in_default_regression": p.suite.in_default_regression,
                "target_exists": p.target_exists,
                "command_argv": list(p.argv),
                "command_display": p.command_display,
            }
            for p in plan
        ],
        results=results,
        summary={
            "selected_total": selected_n,
            "pass": pass_n,
            "fail": fail_n,
            "not_run": not_run_n,
            "skip": skip_n,
            "all_passed": all_passed,
            "interrupted": interrupted,
            "interrupted_at_suite": plan[interrupted_index].suite.suite_id if interrupted_index >= 0 else None,
            "duration_sec": round(time.monotonic() - started_monotonic, 3),
            "final_status": "PASS" if all_passed else "FAIL",
        },
    )

    if json_out is not None:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = json_out.with_suffix(json_out.suffix + ".tmp")
        tmp_path.write_text(
            json.dumps(report.to_json_dict(), indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        os.replace(tmp_path, json_out)

    _print_summary(report, stream=stream)
    return report


def _print_summary(report: RunReport, *, stream: Any) -> None:
    print("", file=stream)
    print("=== СВОДКА REGRESSION ===", file=stream)
    for r in report.results:
        if r.status in (STATUS_PASS, STATUS_FAIL) and r.summary_line:
            counts = r.summary_line
        elif r.status in (STATUS_NOT_RUN, STATUS_SKIP) and r.reason:
            counts = r.reason[:100]
        else:
            counts = ""
        print("  %-8s %-28s %s" % (r.status, r.suite_id, counts), file=stream)
    s = report.summary
    print(
        "ИТОГО: selected=%d  PASS=%d  FAIL=%d  NOT RUN=%d  SKIP=%d  ->  %s"
        % (s["selected_total"], s["pass"], s["fail"], s["not_run"], s["skip"], s["final_status"]),
        file=stream,
    )
    if report.interpreter_note:
        print("ПРИМЕЧАНИЕ: %s" % report.interpreter_note, file=stream)


def report_exit_code(report: RunReport) -> int:
    if report.summary.get("interrupted"):
        return EXIT_INTERRUPTED
    if report.summary["all_passed"]:
        return EXIT_OK
    return EXIT_FAILURES


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def _print_plan(plan: Sequence[PlannedSuite], skipped: Sequence[Suite], *, verbose: bool, stream: Any) -> None:
    mode = "DRY-RUN (точные команды, без запуска)" if verbose else "ПЛАН запуска"
    print("=== %s ===" % mode, file=stream)
    for p in plan:
        marker = "" if p.target_exists else "  [ОТСУТСТВУЕТ: %s]" % p.target_abs
        print(
            "[%s] %-28s cwd=%s%s" % (p.suite.role, p.suite.suite_id, p.suite.cwd, marker),
            file=stream,
        )
        print("      purpose: %s" % p.suite.purpose, file=stream)
        if verbose:
            print("      argv:    %s" % (list(p.argv),), file=stream)
            print("      command: %s" % p.command_display, file=stream)
    for s in skipped:
        print("[SKIP] %-28s reason: %s" % (s.suite_id, s.exclude_reason or "not_selected"), file=stream)
    print(
        "Всего наборов в реестре: %d; выбрано: %d; SKIP: %d" % (len(REGISTRY), len(plan), len(skipped)),
        file=stream,
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="run_regression.py",
        description="HE-P16 T-0 regression runner (каждый набор — отдельный pytest-процесс).",
    )
    parser.add_argument("--list", action="store_true", help="показать план запуска и выйти (ничего не запускает)")
    parser.add_argument("--dry-run", action="store_true", help="показать точные команды без запуска")
    parser.add_argument(
        "--include-legacy",
        action="store_true",
        help="добавить LEGACY-набор candidate (известные environmental отказы; FAIL не маскируется)",
    )
    parser.add_argument(
        "--json-out", default=None, help="путь JSON-отчёта (по умолчанию scripts/artifacts/regression_report.json)"
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.list and args.dry_run:
        print("Флаги --list и --dry-run взаимоисключающие.", file=sys.stderr)
        return EXIT_USAGE

    try:
        root = detect_repo_root()
    except RegressionConfigError as exc:
        print("ОШИБКА КОНФИГУРАЦИИ: %s" % exc, file=sys.stderr)
        return EXIT_USAGE

    python_executable = sys.executable
    selected, skipped = select_suites(include_legacy=args.include_legacy)
    try:
        plan = build_plan(root, selected, python_executable)
    except RegressionConfigError as exc:
        print("ОШИБКА КОНФИГУРАЦИИ: %s" % exc, file=sys.stderr)
        return EXIT_USAGE

    if args.list:
        _print_plan(plan, skipped, verbose=False, stream=sys.stdout)
        return EXIT_OK
    if args.dry_run:
        _print_plan(plan, skipped, verbose=True, stream=sys.stdout)
        return EXIT_OK

    if args.json_out:
        json_out: Optional[Path] = Path(args.json_out).expanduser().resolve()
    else:
        json_out = root.joinpath(*DEFAULT_JSON_OUT)

    report = execute_plan(
        plan,
        skipped,
        repo_root=root,
        runner_argv=tuple(sys.argv),
        include_legacy=args.include_legacy,
        exec_fn=default_exec_fn,
        json_out=json_out,
    )
    print("JSON-отчёт: %s" % json_out, file=sys.stdout)
    return report_exit_code(report)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(EXIT_INTERRUPTED)
