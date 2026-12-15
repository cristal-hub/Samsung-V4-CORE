#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HE-P16 T-0 (R1) — регрессионный запускатель репозитория Samsung-V4-CORE, hardened.

Запуск из корня репозитория (Windows / Python 3.11):

    py -3.11 scripts/run_regression.py
    py -3.11 scripts/run_regression.py --list
    py -3.11 scripts/run_regression.py --dry-run
    py -3.11 scripts/run_regression.py --include-legacy
    py -3.11 scripts/run_regression.py --json-out PATH
    py -3.11 scripts/run_regression.py --suite-timeout 600
    py -3.11 scripts/run_regression.py --allow-registry-drift   (только диагностика)
    py -3.11 scripts/run_regression.py --overwrite-report       (разрешить перезапись --json-out)

История версий схемы отчёта:
  * schema_version = 1 — поставка HE-P16 (коммит 9e326b4): базовые статусы
    PASS/FAIL/NOT RUN/SKIP, классификация по exit code, JSON scripts/artifacts/.
  * schema_version = 2 — поставка HE-P16 R1 (настоящая). Аддитивные изменения:
      - новые статусы наборов: TIMEOUT, COLLECTION ERROR,
        INFRASTRUCTURE ERROR, INTERRUPTED (дочерний pytest прерван);
      - новые итоговые коды возврата: 3 (REGISTRY DRIFT), 4 (REPORT ERROR);
      - per-suite таймаут (--suite-timeout, дефолт 900с) с завершением
        ДЕРЕВА процессов (POSIX: killpg; Windows: taskkill /F /T);
      - min_expected_passed у каждого набора: PASS невозможен при
        0 passed / неполном skipped / счётчиках ниже floor (защита от
        ложного PASS при all-skipped и потере тестов);
      - registry drift detection: новые/удалённые/переименованные
        тестовые деревья, не покрытые реестром, fail-closed (exit 3);
      - JSON-отчёт по умолчанию пишется ВНЕ репозитория (system temp,
        имя с меткой времени и PID) — в дереве не создаётся мусора;
        --json-out требует --overwrite-report для перезаписи существующего
        файла (защита пользовательских отчётов);
      - в реестр добавлен набор scripts_selftest (самотесты runner'а) —
        закрыт разрыв D-T0-4 (самотест не был частью regression);
      - все новые поля JSON аддитивны; порядок ключей стабилен (sort_keys).

Назначение и границы (задание T-0 + R1):
  * каждый regression-набор запускается ОТДЕЛЬНЫМ pytest-процессом
    (никакого общего pytest-discovery);
  * используется фактический интерпретатор, которым запущен сам скрипт
    (sys.executable) — при запуске `py -3.11` это Python 3.11;
  * результат каждого пакета фиксируется отдельно;
  * сбор результатов продолжается после отказа пакета;
  * один зависший набор НЕ блокирует весь прогон (per-suite timeout);
  * ненулевой exit code при любом провале (включая NOT RUN/TIMEOUT/DRIFT);
  * машиночитаемый JSON-отчёт стабильной схемы;
  * runner НЕ изменяет исходный код и тестовые данные, НЕ удаляет
    пользовательские отчёты, НЕ использует сеть/брокера/внешние сервисы,
    НЕ запускает торговые сценарии, НЕ исправляет тесты автоматически;
  * управление кешем безопасно и предсказуемо: существующие каталоги
    .pytest_cache / __pycache__ НИКОГДА не удаляются и не изменяются;
    дочерним pytest-процессам задаётся PYTHONDONTWRITEBYTECODE=1 и
    флаг -p no:cacheprovider, чтобы прогон не создавал новые кеш-каталоги;
  * запрет запуска не из корня репозитория (проверка маркеров корня и cwd).

Контракт прерывания (Ctrl+C, платформенно-корректный):
  * POSIX: дочерний pytest стартует в СВОЕЙ сессии (start_new_session),
    поэтому Ctrl+C в терминале доставляет SIGINT только runner'у;
    runner, получив KeyboardInterrupt, завершает дерево процессов набора
    (SIGTERM группе -> grace -> SIGKILL группе), помечает текущий набор
    INTERRUPTED, остальные — NOT RUN, пишет JSON и завершается с кодом 130.
  * Windows: CTRL_C_EVENT консоли доставляется всем процессам, привязанным
    к консоли, включая дочерний pytest; возможны два исхода: дочерний
    процесс завершается сам (exit code 2) и/или runner завершает дерево
    через taskkill /F /T. В обоих случаях набор НЕ может получить PASS:
    runner классифицирует как INTERRUPTED (child exit 2) либо завершает
    набор сам и помечает INTERRUPTED; JSON пишется; exit 130.
  * Гарантии «нет ложного PASS после прерывания» и «JSON всегда пишется»
    одинаковы на обеих платформах; механика доставки сигнала различается
    и не переносится с POSIX на Windows (см. HE_P16_R1_WINDOWS_COMPATIBILITY_REPORT.md).

Таймаут набора (R1 B2):
  * --suite-timeout SECONDS (дефолт 900с; максимальное наблюдаемое время
    набора на принятых прогонах ~55с — запас более 16x);
  * при превышении: завершение ДЕРЕВА процессов; статус TIMEOUT (не PASS);
    последующие наборы выполняются штатно; в JSON сохраняются
    timeout, duration, tails и причина.

Минимальный проход (R1 B3):
  * у каждого набора поле min_expected_passed — floor, выведенный из
    принятого baseline (регрессия поставки 9e326b4: 3825 passed) как
    ceil(0.75 * baseline); мотивация: обнаружение массового skip/пустых
    наборов/внутри-наборной потери тестов при терпимости к штатному
    удалению до 25% тестов; расширение наборов не ограничено;
  * дополнительно: exit 0 при passed == 0 (полный skip или пустой набор)
    ВСЕГДА является отказом; exit 0 без распознаваемой summary-строки
    pytest — отказ (fail-closed);
  * LEGACY candidate_legacy: floor=1 (состав легаси нестабилен; полный
    skip не может быть PASS), набор в дефолтный regression не входит.

Registry drift (R1 B4):
  * discovery всех каталогов, непосредственно содержащих test_*.py,
    с явными исключениями (inbox-копии, легаси-candidate, кеш, .git);
  * сопоставление с покрытием реестра; НОВЫЕ/УДАЛЁННЫЕ корни = REGISTRY
    DRIFT: без --allow-registry-drift регрессия НЕ запускается (exit 3);
    с флагом — запускается, но итог не может быть чистым PASS (exit 3,
    final_status отражает drift); состав регрессии НИКОГДА не меняется
    автоматически.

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
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

SCHEMA_VERSION = 2

EXIT_OK = 0
EXIT_FAILURES = 1          # любой провал на уровне набора (вкл. TIMEOUT/NOT RUN)
EXIT_USAGE = 2             # конфигурация/аргументы/отказ перезаписи отчёта
EXIT_REGISTRY_DRIFT = 3    # обнаружен registry drift (fail-closed)
EXIT_REPORT_ERROR = 4      # JSON-отчёт не записан (целостность evidence нарушена)
EXIT_INTERRUPTED = 130     # Ctrl+C

STATUS_PASS = "PASS"
STATUS_FAIL = "FAIL"
STATUS_TIMEOUT = "TIMEOUT"
STATUS_SKIP = "SKIP"
STATUS_NOT_RUN = "NOT RUN"
STATUS_COLLECTION_ERROR = "COLLECTION ERROR"
STATUS_INFRA_ERROR = "INFRASTRUCTURE ERROR"
STATUS_INTERRUPTED = "INTERRUPTED"

SUITE_STATUSES: Tuple[str, ...] = (
    STATUS_PASS,
    STATUS_FAIL,
    STATUS_TIMEOUT,
    STATUS_SKIP,
    STATUS_NOT_RUN,
    STATUS_COLLECTION_ERROR,
    STATUS_INFRA_ERROR,
    STATUS_INTERRUPTED,
)

ROLE_CORE = "CORE"
ROLE_VERIFICATION = "VERIFICATION"
ROLE_LEGACY = "LEGACY"

DEFAULT_JSON_DIRNAME = "samsung_v4_regression_reports"
DEFAULT_SUITE_TIMEOUT_SEC = 900.0
TREE_KILL_GRACE_SEC = 10.0        # SIGTERM -> ожидание -> SIGKILL
TREE_KILL_REAP_SEC = 30.0         # сбор остаточного вывода после kill

STDOUT_TAIL_LINES = 60
STDERR_TAIL_LINES = 60

PYTEST_COLLECTION_ERROR_MARKER = "errors collected during collection"

# --------------------------------------------------------------------------- #
# Типизированные ошибки
# --------------------------------------------------------------------------- #


class RegressionError(Exception):
    """Базовая ошибка запускателя."""


class RegressionConfigError(RegressionError):
    """Некорректная конфигурация запуска (не из корня, нет интерпретатора)."""


class RegressionUsageError(RegressionError):
    """Некорректные аргументы командной строки."""


class RegressionReportError(RegressionError):
    """JSON-отчёт не удалось записать (evidence-цепочка нарушена)."""


# --------------------------------------------------------------------------- #
# Явный неизменяемый список regression-наборов
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Suite:
    """Один regression-набор: точная команда и условия запуска.

    min_expected_passed — floor реального числа passed (R1 B3): PASS
    невозможен, если фактически прошло меньше тестов. Выведен как
    ceil(0.75 * baseline) от принятого baseline поставки 9e326b4
    (HE_P16_T0_REGRESSION_RUNNER_REPORT.md §4.2; независимое
    воспроизведение GLM-3 бит-в-бит). Политика: допускать штатное
    удаление до ~25% тестов, но ловить массовый skip / пустые наборы /
    потерю коллекции. Расширение наборов floor не ограничивает.
    timeout_sec — опциональный per-suite override общего --suite-timeout.
    """

    suite_id: str
    target: str          # аргумент pytest (относительно cwd набора)
    cwd: str             # рабочая директория относительно корня репозитория
    role: str            # CORE | VERIFICATION | LEGACY
    purpose: str         # назначение набора
    in_default_regression: bool
    exclude_reason: str  # "" если входит в основной regression
    min_expected_passed: int = 1
    timeout_sec: Optional[float] = None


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
        min_expected_passed=113,
    ),
    Suite(
        "h2_integrated_verified",
        "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests",
        ".",
        ROLE_CORE,
        "H.2 contract layer: definitions/profiles/passports/selection/validators",
        True,
        "",
        min_expected_passed=120,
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
        min_expected_passed=334,
    ),
    Suite(
        "exit_glue",
        "exit_glue/tests",
        ".",
        ROLE_CORE,
        "HE-P16 Stage C/D provisioning glue: PositionContextWiring/HistoricalContextWiring, adversarial A-J",
        True,
        "",
        min_expected_passed=64,
    ),
    Suite(
        "runtime_orchestration",
        "runtime_orchestration/tests",
        ".",
        ROLE_CORE,
        "H.5: SequentialEventLoop, EventDispatcher, RuntimeAssembler, deterministic_stream_merge, ordering",
        True,
        "",
        min_expected_passed=64,
    ),
    Suite(
        "virtual_execution",
        "virtual_execution/tests",
        ".",
        ROLE_CORE,
        "H7.5: ExecutionEngine, ExecutionCompositionRoot, протокол двух журналов, EXECUTION_DISABLED",
        True,
        "",
        min_expected_passed=234,
    ),
    Suite(
        "virtual_position",
        "virtual_position/tests",
        ".",
        ROLE_CORE,
        "H7.3.1 VPM: lifecycle, journal, recovery, reset, watermark (единственный владелец позиции/PnL)",
        True,
        "",
        min_expected_passed=156,
    ),
    Suite(
        "decision_engine",
        "decision_engine/tests",
        ".",
        ROLE_CORE,
        "H.6 Decision Engine / DecisionInputAdapter (state_version_after только из DispatchOutcome)",
        True,
        "",
        min_expected_passed=135,
    ),
    Suite(
        "decision_stream",
        "decision_stream/tests",
        ".",
        ROLE_CORE,
        "H7.0 DecisionStreamReader (в т.ч. ResetNotice)",
        True,
        "",
        min_expected_passed=47,
    ),
    Suite(
        "signal_interpretation",
        "signal_interpretation/tests",
        ".",
        ROLE_CORE,
        "H7.1 SignalInterpreter",
        True,
        "",
        min_expected_passed=40,
    ),
    Suite(
        "risk_gate",
        "risk_gate/tests",
        ".",
        ROLE_CORE,
        "H7.2.5 RiskGate",
        True,
        "",
        min_expected_passed=70,
    ),
    Suite(
        "audit_ledger",
        "audit_ledger/tests",
        ".",
        ROLE_CORE,
        "H7.4 AuditLedger/journal/reconcile (включая AST-тест точного состава пакета test_G6)",
        True,
        "",
        min_expected_passed=109,
    ),
    Suite(
        "execution_audit_glue",
        "execution_audit_glue/tests",
        ".",
        ROLE_CORE,
        "H7.4 glue: ExecutionAuditCoordinator, watermark после RECONCILED",
        True,
        "",
        min_expected_passed=41,
    ),
    Suite(
        "historical_engine",
        "historical_engine/tests",
        ".",
        ROLE_CORE,
        "HE-1..HE-4 + Stage F1/F1-Corrections: драйвер, virtual_integration, сертификация, контур носителя, restore, корреляция, payload parity, non-BAR witness",
        True,
        "",
        min_expected_passed=575,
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
        min_expected_passed=67,
    ),
    Suite(
        "h7_6_r2",
        "verification/h7_6_r2",
        ".",
        ROLE_VERIFICATION,
        "H7.6 durable_persistence round 2 (fault injection, write-once, NTFS)",
        True,
        "",
        min_expected_passed=81,
    ),
    Suite(
        "h7_6_r3",
        "verification/h7_6_r3",
        ".",
        ROLE_VERIFICATION,
        "H7.6 round 3",
        True,
        "",
        min_expected_passed=195,
    ),
    Suite(
        "h7_6_r4",
        "verification/h7_6_r4",
        ".",
        ROLE_VERIFICATION,
        "H7.6 round 4 (segment/metadata store, chains, coordinator cycle)",
        True,
        "",
        min_expected_passed=164,
    ),
    Suite(
        "h7_6_r5",
        "verification/h7_6_r5",
        ".",
        ROLE_VERIFICATION,
        "H7.6 round 5",
        True,
        "",
        min_expected_passed=96,
    ),
    Suite(
        "h7_6_r6",
        "verification/h7_6_r6",
        ".",
        ROLE_VERIFICATION,
        "H7.6 round 6",
        True,
        "",
        min_expected_passed=80,
    ),
    Suite(
        "h7_6_r7",
        "verification/h7_6_r7",
        ".",
        ROLE_VERIFICATION,
        "H7.6 round 7",
        True,
        "",
        min_expected_passed=62,
    ),
    Suite(
        "h7_6_r8",
        "verification/h7_6_r8",
        ".",
        ROLE_VERIFICATION,
        "H7.6 round 8 (медленный набор: ~20-55с)",
        True,
        "",
        min_expected_passed=30,
    ),
    # — Инфраструктура --------------------------------------------------------
    Suite(
        "scripts_selftest",
        "scripts/tests",
        ".",
        ROLE_VERIFICATION,
        "Самотесты regression runner'а (scripts/tests/test_run_regression.py): CLI, статусы, таймаут, drift, JSON, реальные subprocess-интеграционные тесты. Закрывает D-T0-4 (самотест не был частью regression).",
        True,
        "",
        min_expected_passed=60,  # калибровка R1: 80 passed в первом принятом прогоне R1; floor=ceil(0.75*80)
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
        min_expected_passed=1,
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
# Registry drift: правила discovery и явные исключения (R1 B4)
# --------------------------------------------------------------------------- #

# Каталоги, которые НИКОГДА не обходятся (ни как кандидаты, ни вглубь).
DRIFT_PRUNED_DIR_NAMES: Tuple[str, ...] = (
    ".git",
    "__pycache__",
    ".pytest_cache",
    ".venv",
    "venv",
    "node_modules",
    ".idea",
    ".vscode",
)

# Поддеревья, целиком исключённые из discovery (только чтение/документация).
DRIFT_PRUNED_PREFIXES: Tuple[Tuple[str, str], ...] = (
    ("reviev-inbox-f1-c03", "inbox-копии уже интегрированных поставок C03/C03R1 (T-0 §1.3); дублируют корневые наборы"),
)

# Каталоги-кандидаты, снятые с учёта ЯВНО и поимённо (сами, не поддеревья).
DRIFT_NAMED_EXCLUSIONS: Tuple[Tuple[str, str], ...] = (
    (
        "candidate",
        "корневые test_*.py легаси-стека candidate (часть candidate_legacy, T-0 §1.3); "
        "сам candidate/tests зарегистрирован; из корня не запускается (conftest main)",
    ),
)

TEST_FILE_GLOB = "test_*.py"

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
    status: str                    # PASS | FAIL | TIMEOUT | SKIP | NOT RUN | COLLECTION ERROR | INFRASTRUCTURE ERROR | INTERRUPTED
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
    min_expected_passed: int = 1
    timeout_sec: Optional[float] = None
    min_pass_violation: bool = False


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
    suite_timeout_sec: float
    json_out: Optional[str]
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
                "suite_timeout_sec": self.suite_timeout_sec,
                "json_out": self.json_out,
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
                    "min_expected_passed": r.min_expected_passed,
                    "timeout_sec": r.timeout_sec,
                    "min_pass_violation": r.min_pass_violation,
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
# Разбор вывода pytest (best-effort; классификация по exit code + floor-гейт)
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


def classify_suite_exit(
    returncode: Optional[int],
    parsed_counts: Dict[str, Optional[int]],
    min_expected_passed: int,
    stdout: str,
) -> Tuple[str, str, bool]:
    """Однозначная классификация исхода набора (R1 B2/B3/B6).

    Возвращает (status, reason, min_pass_violation).

    Контракт:
      * TIMEOUT (returncode is None) — зависший набор, завершённый runner'ом;
      * pytest exit 5 -> COLLECTION ERROR (нет собранных тестов);
      * pytest exit 2 -> INTERRUPTED, НО если stdout содержит маркер
        «errors collected during collection» -> COLLECTION ERROR
        (pytest использует код 2 в обоих случаях; различаем по выводу);
      * pytest exit 3/4, отрицательный код (сигнал ОС), неизвестный
        положительный код -> INFRASTRUCTURE ERROR;
      * pytest exit 1 -> FAIL;
      * pytest exit 0 -> PASS только при: passed распознан, passed >= 1,
        passed >= min_expected_passed. Иначе FAIL (fail-closed):
          - passed == 0: полный skip или пустой набор — PASS невозможен;
          - passed не распознан (некорректный/отсутствующий summary) —
            PASS невозможен: нет положительного доказательства;
          - passed < floor: внутри-наборная потеря тестов.
    """
    if returncode is None:
        return STATUS_TIMEOUT, "suite timeout: превышен лимит времени, процесс завершён runner'ом", False
    if returncode == 5:
        return STATUS_COLLECTION_ERROR, "pytest exit 5: no tests collected (пустой набор)", False
    if returncode == 2:
        if PYTEST_COLLECTION_ERROR_MARKER in stdout:
            return (
                STATUS_COLLECTION_ERROR,
                "pytest exit 2: collection errors (%s)" % PYTEST_COLLECTION_ERROR_MARKER,
                False,
            )
        return STATUS_INTERRUPTED, "pytest exit 2: выполнение набора прервано", False
    if returncode in (3, 4):
        return (
            STATUS_INFRA_ERROR,
            "pytest exit %d: внутренняя/usage-ошибка pytest (не результат тестов)" % returncode,
            False,
        )
    if returncode < 0:
        return STATUS_INFRA_ERROR, "процесс завершён сигналом ОС (%d)" % returncode, False
    if returncode > 5:
        return STATUS_INFRA_ERROR, "неизвестный exit code pytest (%d)" % returncode, False
    if returncode == 1:
        return STATUS_FAIL, "pytest exit code 1", False
    # returncode == 0 — гейт минимального прохода
    passed = parsed_counts.get("passed")
    if passed is None:
        skipped = parsed_counts.get("skipped")
        if skipped is not None and skipped > 0:
            return (
                STATUS_FAIL,
                "exit 0 при passed=0: ВСЕ тесты набора skipped (summary частично распознан) — PASS невозможен (R1 B3)",
                True,
            )
        return (
            STATUS_FAIL,
            "exit 0, но pytest summary не распознан — невозможно подтвердить минимальный проход (fail-closed)",
            False,
        )
    if passed == 0:
        skipped = parsed_counts.get("skipped")
        if skipped is not None and skipped > 0:
            reason = "exit 0 при passed=0: ВСЕ тесты набора skipped — PASS невозможен (R1 B3)"
        else:
            reason = "exit 0 при passed=0: ни одного пройденного теста (пустой/скипнутый набор) — PASS невозможен (R1 B3)"
        return STATUS_FAIL, reason, True
    if passed < min_expected_passed:
        return (
            STATUS_FAIL,
            "exit 0, но passed=%d ниже min_expected_passed=%d (внутри-наборная потеря тестов, R1 B3)" % (
                passed,
                min_expected_passed,
            ),
            True,
        )
    return STATUS_PASS, "", False


# --------------------------------------------------------------------------- #
# Исполнение: реальный subprocess, timeout, дерево процессов
# --------------------------------------------------------------------------- #

ExecFn = Callable[[PlannedSuite, Dict[str, str], Optional[float]], Tuple[Optional[int], str, str, float]]


def _posix_kill_tree(proc: subprocess.Popen) -> None:
    """POSIX: завершение ДЕРЕВА процессов (группы сессии) TERM -> grace -> KILL."""
    def _signal_group(sig: int) -> None:
        try:
            os.killpg(os.getpgid(proc.pid), sig)
        except ProcessLookupError:
            return  # процесс уже завершён — нормальная гонка
        except PermissionError:
            # группа недоступна — завершаем прямой pid (последний рубеж)
            try:
                os.kill(proc.pid, sig)
            except (ProcessLookupError, OSError):
                pass
    _signal_group(signal.SIGTERM)
    try:
        proc.wait(timeout=TREE_KILL_GRACE_SEC)
        return
    except subprocess.TimeoutExpired:
        pass
    _signal_group(signal.SIGKILL)
    try:
        proc.wait(timeout=TREE_KILL_REAP_SEC)
    except subprocess.TimeoutExpired:
        pass


def _windows_kill_tree(proc: subprocess.Popen) -> None:
    """Windows: завершение ДЕРЕВА процессов через taskkill /F /T (stdlib-путь)."""
    try:
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (subprocess.SubprocessError, OSError):
        pass
    try:
        proc.kill()
    except (ProcessLookupError, OSError):
        pass
    try:
        proc.wait(timeout=TREE_KILL_REAP_SEC)
    except subprocess.TimeoutExpired:
        pass


def _kill_process_tree(proc: subprocess.Popen) -> None:
    if os.name == "posix":
        _posix_kill_tree(proc)
    else:
        _windows_kill_tree(proc)


def _reap_output(proc: subprocess.Popen) -> Tuple[str, str]:
    """Сбор остаточного вывода после завершения/убийства процесса."""
    try:
        out, err = proc.communicate(timeout=TREE_KILL_REAP_SEC)
        return out or "", err or ""
    except (subprocess.TimeoutExpired, ValueError):
        return "", ""


def default_exec_fn(
    planned: PlannedSuite,
    child_env: Dict[str, str],
    timeout_sec: Optional[float] = None,
) -> Tuple[Optional[int], str, str, float]:
    """Реальный запуск одного pytest-процесса.

    Контракт ExecFn: returncode None означает TIMEOUT (набор превыш лимит
    и был завершён runner'ом; дерево процессов убито). Ctrl+C: дерево
    процессов набора завершается (платформенно-корректно), KeyboardInterrupt
    пробрасывается в execute_plan. Дочерний процесс не остаётся без контроля.
    """
    started = time.monotonic()
    proc = subprocess.Popen(
        list(planned.argv),
        cwd=str(planned.cwd_abs),
        env=child_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        errors="replace",
        # POSIX: собственная сессия -> Ctrl+C терминала не доставляется
        # дочернему процессу напрямую; runner управляет завершением сам.
        # Windows: параметр игнорируется (нет понятия session), контракт
        # через taskkill /F /T — см. докстринг модуля.
        start_new_session=(os.name == "posix"),
    )
    try:
        if timeout_sec is not None and timeout_sec > 0:
            stdout, stderr = proc.communicate(timeout=timeout_sec)
        else:
            stdout, stderr = proc.communicate()
    except subprocess.TimeoutExpired:
        _kill_process_tree(proc)
        out2, err2 = _reap_output(proc)
        duration = time.monotonic() - started
        return None, out2, err2, duration
    except KeyboardInterrupt:
        _kill_process_tree(proc)
        _reap_output(proc)
        raise
    duration = time.monotonic() - started
    return (
        proc.returncode if proc.returncode is not None else -1,
        stdout or "",
        stderr or "",
        duration,
    )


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


def _default_json_out() -> Path:
    """Дефолтный путь JSON-отчёта: ВНЕ репозитория (system temp).

    Имя содержит метку времени UTC и PID: повторные прогоны не перезаписывают
    друг друга; старые отчёты никогда не удаляются runner'ом; в рабочем дереве
    репозитория не создаётся мусора (R1 B5).
    """
    base = Path(tempfile.gettempdir()) / DEFAULT_JSON_DIRNAME
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    return base / ("regression_report_%s_pid%d.json" % (stamp, os.getpid()))


def execute_plan(
    plan: Sequence[PlannedSuite],
    skipped_suites: Sequence[Suite],
    *,
    repo_root: Path,
    runner_argv: Sequence[str],
    include_legacy: bool,
    exec_fn: ExecFn = default_exec_fn,
    json_out: Optional[Path] = None,
    suite_timeout_sec: float = DEFAULT_SUITE_TIMEOUT_SEC,
    drift_summary: Optional[Dict[str, Any]] = None,
    stream: Any = None,
) -> RunReport:
    """Последовательный запуск наборов; сбор результатов продолжается после отказа.

    Один зависший набор не блокирует прогон: per-suite timeout завершает
    его дерево процессов и помечает TIMEOUT; последующие наборы выполняются
    штатно (R1 B2). Timeout/Interrupt/Collection Error/Infra никогда не
    классифицируются как PASS (R1 B6).

    stream=None разрешается в момент вызова (не в момент определения
    функции): подмена sys.stdout тестовыми фикстурами (capsys) обязана
    работать — дефект тестопригодности v1 исправлен (R1 B7).
    """
    if stream is None:
        stream = sys.stdout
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
    environment_notes.append(
        "Политика таймаута: per-suite лимит %.1fs (--suite-timeout); при превышении дерево процессов "
        "набора завершается, набор получает TIMEOUT (не PASS)." % suite_timeout_sec
    )

    results: List[SuiteResult] = []
    interrupted = False
    interrupted_index = -1

    for index, planned in enumerate(plan):
        suite = planned.suite
        effective_timeout = suite.timeout_sec if suite.timeout_sec else suite_timeout_sec
        base_kwargs: Dict[str, Any] = {
            "suite_id": suite.suite_id,
            "command_argv": planned.argv,
            "command_display": planned.command_display,
            "cwd": suite.cwd,
            "min_expected_passed": suite.min_expected_passed,
            "timeout_sec": effective_timeout,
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
            "[%2d/%2d] RUN  %-24s cwd=%s timeout=%.0fs" % (
                index + 1,
                len(plan),
                suite.suite_id,
                suite.cwd,
                effective_timeout,
            ),
            file=stream,
        )
        stream.flush()
        try:
            returncode, stdout, stderr, duration = exec_fn(planned, child_env, effective_timeout)
        except KeyboardInterrupt:
            interrupted = True
            interrupted_index = index
            results.append(
                SuiteResult(
                    status=STATUS_INTERRUPTED,
                    exit_code=None,
                    duration_sec=None,
                    reason="interrupted_by_user (Ctrl+C); дерево процессов набора завершено",
                    **base_kwargs,
                )
            )
            print("[%s] %s прерван пользователем" % (STATUS_INTERRUPTED, suite.suite_id), file=stream)
            continue

        counts, summary_line = parse_pytest_summary(stdout)
        status, reason, min_pass_violation = classify_suite_exit(
            returncode, counts, suite.min_expected_passed, stdout
        )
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
                min_pass_violation=min_pass_violation,
                **base_kwargs,
            )
        )
        display_line = summary_line or ("exit=%s" % returncode)
        if status != STATUS_PASS and reason:
            display_line = "%s | %s" % (display_line, reason[:120])
        print(
            "[%s] %-24s %s (%.2fs)"
            % (status, suite.suite_id, display_line, duration),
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
                min_expected_passed=suite.min_expected_passed,
            )
        )

    pass_n = sum(1 for r in results if r.status == STATUS_PASS)
    fail_n = sum(1 for r in results if r.status == STATUS_FAIL)
    timeout_n = sum(1 for r in results if r.status == STATUS_TIMEOUT)
    not_run_n = sum(1 for r in results if r.status == STATUS_NOT_RUN)
    skip_n = sum(1 for r in results if r.status == STATUS_SKIP)
    collection_n = sum(1 for r in results if r.status == STATUS_COLLECTION_ERROR)
    infra_n = sum(1 for r in results if r.status == STATUS_INFRA_ERROR)
    child_interrupted_n = sum(1 for r in results if r.status == STATUS_INTERRUPTED)
    min_pass_violations = sum(1 for r in results if r.min_pass_violation)
    selected_n = len(plan)
    all_passed = bool(
        fail_n == 0
        and not_run_n == 0
        and timeout_n == 0
        and collection_n == 0
        and infra_n == 0
        and child_interrupted_n == 0
        and selected_n > 0
    )
    if drift_summary:
        all_passed = False  # drift не может выглядеть как чистый PASS

    finished_utc = _utc_now()
    summary: Dict[str, Any] = {
        "selected_total": selected_n,
        "pass": pass_n,
        "fail": fail_n,
        "timeout": timeout_n,
        "not_run": not_run_n,
        "skip": skip_n,
        "collection_error": collection_n,
        "infrastructure_error": infra_n,
        "interrupted_child": child_interrupted_n,
        "interrupted": interrupted,
        "interrupted_at_suite": plan[interrupted_index].suite.suite_id if interrupted_index >= 0 else None,
        "min_pass_violations": min_pass_violations,
        "all_passed": all_passed,
        "duration_sec": round(time.monotonic() - started_monotonic, 3),
    }
    if drift_summary:
        summary["registry_drift"] = drift_summary
    summary["final_status"] = _final_status(summary)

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
        suite_timeout_sec=suite_timeout_sec,
        json_out=str(json_out) if json_out is not None else None,
        environment_notes=environment_notes,
        plan=[
            {
                "suite_id": p.suite.suite_id,
                "role": p.suite.role,
                "target": p.suite.target,
                "cwd": p.suite.cwd,
                "purpose": p.suite.purpose,
                "in_default_regression": p.suite.in_default_regression,
                "min_expected_passed": p.suite.min_expected_passed,
                "timeout_sec": p.suite.timeout_sec if p.suite.timeout_sec else suite_timeout_sec,
                "target_exists": p.target_exists,
                "command_argv": list(p.argv),
                "command_display": p.command_display,
            }
            for p in plan
        ],
        results=results,
        summary=summary,
    )

    if json_out is not None:
        _write_json_report(report, json_out, stream=stream)

    _print_summary(report, stream=stream)
    return report


def _final_status(summary: Dict[str, Any]) -> str:
    """Однозначный итоговый статус (R1 B6). Регламент переходов:
    INTERRUPTED > REGISTRY DRIFT > REPORT ERROR > suite-level провалы > PASS.
    (REPORT ERROR присваивается после попытки записи JSON и может
    переопределить значение здесь — см. _write_json_report.)
    """
    if summary.get("interrupted"):
        return "INTERRUPTED"
    if summary.get("registry_drift"):
        return "REGISTRY DRIFT"
    return "PASS" if summary.get("all_passed") else "FAIL"


def _write_json_report(report: RunReport, json_out: Path, *, stream: Any) -> Optional[str]:
    """Атомарная запись JSON-отчёта; ошибка записи НЕ маскирует результат.

    При невозможности записи: summary.report_error=True, final_status
    переводится в REPORT ERROR, консоль получает точную диагностику;
    report_exit_code вернёт EXIT_REPORT_ERROR — «невозможность записи
    отчёта не скрывает реальную ошибку» и «нет ложного PASS при ошибке
    записи» (R1 B5/B6).
    """
    payload = json.dumps(report.to_json_dict(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    try:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = json_out.with_suffix(json_out.suffix + ".tmp")
        tmp_path.write_text(payload, encoding="utf-8")
        os.replace(tmp_path, json_out)
    except OSError as exc:
        report.summary["report_error"] = True
        report.summary["report_error_message"] = "%s: %s" % (type(exc).__name__, exc)
        report.summary["final_status"] = "REPORT ERROR"
        print(
            "ОШИБКА ЗАПИСИ JSON-ОТЧЁТА (%s): %s\nРезультат прогона НЕ зафиксирован как PASS "
            "(exit=%d). Полная сводка ниже — только на консоли." % (
                json_out,
                report.summary["report_error_message"],
                EXIT_REPORT_ERROR,
            ),
            file=stream,
        )
        return report.summary["report_error_message"]
    print("JSON-отчёт: %s" % json_out, file=stream)
    return None


def _print_summary(report: RunReport, *, stream: Any) -> None:
    print("", file=stream)
    print("=== СВОДКА REGRESSION ===", file=stream)
    for r in report.results:
        if r.status in (STATUS_PASS, STATUS_FAIL) and r.summary_line:
            counts = r.summary_line
        elif r.status in (STATUS_NOT_RUN, STATUS_SKIP) and r.reason:
            counts = r.reason[:100]
        elif r.reason:
            counts = r.reason[:100]
        else:
            counts = ""
        print("  %-22s %-28s %s" % (r.status, r.suite_id, counts), file=stream)
    s = report.summary
    print(
        "ИТОГО: selected=%d  PASS=%d  FAIL=%d  TIMEOUT=%d  NOT RUN=%d  SKIP=%d  "
        "COLL.ERR=%d  INFRA=%d  INTERRUPTED(child)=%d  ->  %s"
        % (
            s["selected_total"],
            s["pass"],
            s["fail"],
            s["timeout"],
            s["not_run"],
            s["skip"],
            s["collection_error"],
            s["infrastructure_error"],
            s["interrupted_child"],
            s["final_status"],
        ),
        file=stream,
    )
    if s.get("min_pass_violations"):
        print(
            "ВНИМАНИЕ: нарушений минимального прохода (min_expected_passed): %d" % s["min_pass_violations"],
            file=stream,
        )
    if s.get("registry_drift"):
        print(
            "ВНИМАНИЕ: registry drift зафиксирован (new=%d, missing=%d) — результат НЕ эквивалентен "
            "чистой полной регрессии." % (
                len(s["registry_drift"].get("new_roots", [])),
                len(s["registry_drift"].get("missing_roots", [])),
            ),
            file=stream,
        )
    if s.get("report_error"):
        print("ВНИМАНИЕ: JSON-отчёт НЕ записан (%s); итог REPORT ERROR." % s.get("report_error_message"), file=stream)
    if report.interpreter_note:
        print("ПРИМЕЧАНИЕ: %s" % report.interpreter_note, file=stream)


def report_exit_code(report: RunReport) -> int:
    """Приоритет кодов возврата: INTERRUPTED(130) > REPORT ERROR(4) > DRIFT(3)
    > all_passed(0) > FAILURES(1)."""
    s = report.summary
    if s.get("interrupted"):
        return EXIT_INTERRUPTED
    if s.get("report_error"):
        return EXIT_REPORT_ERROR
    if s.get("registry_drift"):
        return EXIT_REGISTRY_DRIFT
    if s.get("all_passed"):
        return EXIT_OK
    return EXIT_FAILURES


# --------------------------------------------------------------------------- #
# Registry drift detection (R1 B4)
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class DriftItem:
    kind: str      # new_root | missing_root | excluded_root
    path: str      # путь относительно корня репозитория (POSIX-разделители)
    detail: str


@dataclass
class DriftReport:
    covered_roots: List[str]
    new_roots: List[DriftItem]
    missing_roots: List[DriftItem]
    excluded_roots: List[DriftItem]
    scan_completed: bool
    scan_note: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "covered_roots": list(self.covered_roots),
            "new_roots": [{"path": i.path, "detail": i.detail} for i in self.new_roots],
            "missing_roots": [{"path": i.path, "detail": i.detail} for i in self.missing_roots],
            "excluded_roots": [{"path": i.path, "detail": i.detail} for i in self.excluded_roots],
            "scan_completed": self.scan_completed,
            "scan_note": self.scan_note,
        }

    @property
    def has_drift(self) -> bool:
        return bool(self.new_roots or self.missing_roots)


def _relposix(p: Path, root: Path) -> str:
    return p.relative_to(root).as_posix()


def discover_test_roots(root: Path) -> Tuple[Set[Path], List[DriftItem]]:
    """Discovery тестовых корней: каталоги, НЕПОСРЕДСТВЕННО содержащие test_*.py.

    Возвращает (roots, excluded_hits). Корни под явными исключениями
    возвращаются в excluded_hits с причиной (прозрачность), не в roots.
    """
    roots: Set[Path] = set()
    excluded_hits: List[DriftItem] = []
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = Path(dirpath)
        rel_posix = _relposix(rel_dir, root)
        # prune: исключённые имена каталогов
        dirnames[:] = [d for d in dirnames if d not in DRIFT_PRUNED_DIR_NAMES]
        # prune: исключённые поддеревья (первый уровень совпадения префикса)
        if any(rel_posix == pre or rel_posix.startswith(pre + "/") for pre, _ in DRIFT_PRUNED_PREFIXES):
            dirnames[:] = []
            continue
        named_exclusion = None
        for name, why in DRIFT_NAMED_EXCLUSIONS:
            if rel_posix == name:
                named_exclusion = why
                break
        has_tests = any(f.startswith("test_") and f.endswith(".py") for f in filenames)
        if has_tests:
            # корень репозитория тоже учитывается: test_*.py прямо в корне
            # должен попадать в ручную классификацию, а не оставаться незаметным
            if named_exclusion:
                excluded_hits.append(DriftItem("excluded_root", rel_posix, named_exclusion))
            else:
                roots.add(rel_dir.resolve())
    return roots, excluded_hits


def check_registry_drift(root: Path) -> DriftReport:
    """Сопоставление фактических тестовых корней с покрытием REGISTRY (R1 B4).

    Fail-closed: любой новый корень или отсутствующий зарегистрированный
    корень => has_drift. Состав регрессии runner'ом не изменяется.
    """
    covered: List[Path] = []
    for suite in REGISTRY:
        covered.append((root / suite.cwd / suite.target).resolve())
    covered_resolved = covered

    discovered, excluded_hits = discover_test_roots(root)

    covered_roots_rel: List[str] = []
    missing_roots: List[DriftItem] = []
    for suite, cpath in zip(REGISTRY, covered_resolved):
        covered_roots_rel.append(_relposix(cpath, root) if cpath.exists() else _relposix(cpath, root))
        if not cpath.exists():
            missing_roots.append(
                DriftItem(
                    "missing_root",
                    _relposix(cpath, root),
                    "зарегистрированный корень набора %s отсутствует (удалён или переименован)" % suite.suite_id,
                )
            )

    new_roots: List[DriftItem] = []
    for droot in sorted(discovered):
        is_covered = any(droot == cpath or cpath in droot.parents for cpath in covered_resolved if cpath.exists())
        if not is_covered:
            new_roots.append(
                DriftItem(
                    "new_root",
                    _relposix(droot, root),
                    "тестовый корень не покрыт реестром REGISTRY — требуется ручная классификация владельцем",
                )
            )

    return DriftReport(
        covered_roots=covered_roots_rel,
        new_roots=new_roots,
        missing_roots=missing_roots,
        excluded_roots=excluded_hits,
        scan_completed=True,
    )


def _print_drift(drift: DriftReport, *, stream: Any, mode: str) -> None:
    print("", file=stream)
    print("=== REGISTRY DRIFT CHECK (%s) ===" % mode, file=stream)
    print("Зарегистрированные корни покрытия: %d" % len(drift.covered_roots), file=stream)
    for item in drift.missing_roots:
        print("  [MISSING] %-50s %s" % (item.path, item.detail), file=stream)
    for item in drift.new_roots:
        print("  [NEW]     %-50s %s" % (item.path, item.detail), file=stream)
    for item in drift.excluded_roots:
        print("  [EXCLUDED] %-49s %s" % (item.path, item.detail), file=stream)
    if drift.has_drift:
        print(
            "РЕЗУЛЬТАТ: DRIFT (%d new, %d missing). Без --allow-registry-drift регрессия не запускается. "
            "Состав регрессии runner'ом не изменяется — классификация новых корней выполняется владельцем." % (
                len(drift.new_roots),
                len(drift.missing_roots),
            ),
            file=stream,
        )
    else:
        print("РЕЗУЛЬТАТ: OK — расхождений между фактическими тестовыми корнями и реестром нет.", file=stream)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def _print_plan(plan: Sequence[PlannedSuite], skipped: Sequence[Suite], *, verbose: bool, stream: Any) -> None:
    mode = "DRY-RUN (точные команды, без запуска)" if verbose else "ПЛАН запуска"
    print("=== %s ===" % mode, file=stream)
    for p in plan:
        marker = "" if p.target_exists else "  [ОТСУТСТВУЕТ: %s]" % p.target_abs
        eff_timeout = p.suite.timeout_sec if p.suite.timeout_sec else DEFAULT_SUITE_TIMEOUT_SEC
        print(
            "[%s] %-28s cwd=%s floor=%d timeout=%.0fs%s" % (
                p.suite.role,
                p.suite.suite_id,
                p.suite.cwd,
                p.suite.min_expected_passed,
                eff_timeout,
                marker,
            ),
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


def _resolve_json_out(args: argparse.Namespace) -> Tuple[Optional[Path], Optional[str]]:
    """Разрешение пути JSON-отчёта (R1 B5).

    Явный --json-out: перезапись существующего файла требует
    --overwrite-report (защита пользовательских отчётов). Без --json-out:
    путь ВНЕ репозитория (system temp, имя с временем+PID).
    Возвращает (path, error_message).
    """
    if args.json_out:
        path = Path(args.json_out).expanduser().resolve()
        if path.exists() and not args.overwrite_report:
            return None, (
                "JSON-отчёт по пути %s уже существует; перезапись пользовательских отчётов "
                "без явного разрешения запрещена. Повторите с --overwrite-report или укажите новый путь." % path
            )
        return path, None
    return _default_json_out(), None


def _write_drift_only_report(
    drift: DriftReport,
    *,
    root: Path,
    runner_argv: Sequence[str],
    json_out: Path,
    stream: Any,
) -> None:
    """JSON-фиксация drift при отказе запуска (fail-closed evidence)."""
    payload = {
        "schema_version": SCHEMA_VERSION,
        "kind": "registry_drift",
        "started_utc": _utc_now(),
        "repo_root": str(root),
        "runner_argv": list(runner_argv),
        "registry_drift": drift.to_dict(),
        "final_status": "REGISTRY DRIFT",
    }
    try:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = json_out.with_suffix(json_out.suffix + ".tmp")
        tmp_path.write_text(
            json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        os.replace(tmp_path, json_out)
        print("JSON-отчёт (registry drift): %s" % json_out, file=stream)
    except OSError as exc:
        print("ОШИБКА ЗАПИСИ JSON-ОТЧЁТА (%s): %s" % (json_out, exc), file=stream)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="run_regression.py",
        description="HE-P16 T-0 (R1) regression runner (каждый набор — отдельный pytest-процесс; timeout; drift; min-pass).",
    )
    parser.add_argument("--list", action="store_true", help="показать план запуска и выйти (ничего не запускает)")
    parser.add_argument("--dry-run", action="store_true", help="показать точные команды без запуска")
    parser.add_argument(
        "--include-legacy",
        action="store_true",
        help="добавить LEGACY-набор candidate (известные environmental отказы; FAIL не маскируется)",
    )
    parser.add_argument(
        "--json-out", default=None, help="путь JSON-отчёта (по умолчанию ВНЕ репозитория: system temp, время+PID)"
    )
    parser.add_argument(
        "--overwrite-report",
        action="store_true",
        help="разрешить перезапись существующего --json-out (защита пользовательских отчётов)",
    )
    parser.add_argument(
        "--suite-timeout",
        type=float,
        default=DEFAULT_SUITE_TIMEOUT_SEC,
        help="лимит времени одного набора в секундах (дефолт %.0f; при превышении статус TIMEOUT, дерево процессов завершается)" % DEFAULT_SUITE_TIMEOUT_SEC,
    )
    parser.add_argument(
        "--allow-registry-drift",
        action="store_true",
        help="запустить regression несмотря на registry drift (диагностика; итог всё равно не чистый PASS, exit=3)",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.list and args.dry_run:
        print("Флаги --list и --dry-run взаимоисключающие.", file=sys.stderr)
        return EXIT_USAGE

    if args.suite_timeout <= 0:
        print("ОШИБКА ИСПОЛЬЗОВАНИЯ: --suite-timeout должен быть положительным числом секунд.", file=sys.stderr)
        return EXIT_USAGE

    try:
        root = detect_repo_root()
    except RegressionConfigError as exc:
        print("ОШИБКА КОНФИГУРАЦИИ: %s" % exc, file=sys.stderr)
        return EXIT_USAGE

    python_executable = sys.executable

    # R1 B4: drift-проверка выполняется ВСЕГДА (в т.ч. в --list/--dry-run как предупреждение)
    drift = check_registry_drift(root)

    selected, skipped = select_suites(include_legacy=args.include_legacy)
    try:
        plan = build_plan(root, selected, python_executable)
    except RegressionConfigError as exc:
        print("ОШИБКА КОНФИГУРАЦИИ: %s" % exc, file=sys.stderr)
        return EXIT_USAGE

    if args.list or args.dry_run:
        _print_plan(plan, skipped, verbose=args.dry_run, stream=sys.stdout)
        if drift.has_drift:
            _print_drift(drift, stream=sys.stdout, mode="просмотр")
            print(
                "ПРИМЕЧАНИЕ: при запуске regression drift приведёт к отказу (exit=%d) без --allow-registry-drift."
                % EXIT_REGISTRY_DRIFT,
                file=sys.stdout,
            )
        return EXIT_OK

    if drift.has_drift and not args.allow_registry_drift:
        _print_drift(drift, stream=sys.stdout, mode="пре-запуск")
        json_out_path, resolve_err = _resolve_json_out(args)
        if resolve_err:
            print("ОШИБКА ИСПОЛЬЗОВАНИЯ: %s" % resolve_err, file=sys.stderr)
            return EXIT_USAGE
        if json_out_path is not None:
            _write_drift_only_report(
                drift, root=root, runner_argv=tuple(sys.argv), json_out=json_out_path, stream=sys.stdout
            )
        print("ИТОГ: REGISTRY DRIFT — regression не запускался (fail-closed).", file=sys.stdout)
        return EXIT_REGISTRY_DRIFT

    json_out_path, resolve_err = _resolve_json_out(args)
    if resolve_err:
        print("ОШИБКА ИСПОЛЬЗОВАНИЯ: %s" % resolve_err, file=sys.stderr)
        return EXIT_USAGE

    drift_summary: Optional[Dict[str, Any]] = drift.to_dict() if drift.has_drift else None

    report = execute_plan(
        plan,
        skipped,
        repo_root=root,
        runner_argv=tuple(sys.argv),
        include_legacy=args.include_legacy,
        exec_fn=default_exec_fn,
        json_out=json_out_path,
        suite_timeout_sec=args.suite_timeout,
        drift_summary=drift_summary,
    )
    return report_exit_code(report)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(EXIT_INTERRUPTED)
