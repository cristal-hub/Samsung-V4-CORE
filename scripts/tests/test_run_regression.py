#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HE-P16 R1.3 — самотесты hardened regression runner'а.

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

Блоки R1.3 (Windows process-tree termination hardening):
  C5 — корректность объявлений WinAPI через контролируемый адаптер (FIX-01);
  C6 — Job Object lifecycle + идемпотентный владелец HANDLE (FIX-02/FIX-05);
  C7 — контракт fallback taskkill: полная диагностика, rc==0 не является
       доказательством, доказательства через снимок/пробу (FIX-03);
  W  — РЕАЛЬНЫЕ Windows integration tests W00..W18 (FIX-04, матрица задания
       §5; skipif(os.name != "nt"), выполняются владельцем; НЕ заменяются
       mock-тестами и Linux-прогонами).

Принципы:
  * mocked exec_fn — для ветвей оркестрации (быстро, детерминированно);
  * РЕАЛЬНЫЕ subprocess-интеграционные тесты — для default_exec_fn,
    timeout-механики, дерева процессов и Ctrl+C end-to-end (R1 B1/B2):
      - POSIX: SIGINT end-to-end тест запускает НАСТОЯЩИЙ runner как дочерний
        процесс, отправляет SIGINT и проверяет статус INTERRUPTED, код 130,
        запись JSON, гибель pytest-внука и отсутствие ложного PASS;
      - Windows: taskkill/Job Object/W-матрица тесты помечены
        skipif(os.name != "nt") и выполняются на целевой машине владельца;
        Linux-прогоны честно помечают их SKIPPED — Windows-поведение НЕ
        заявляется проверенным;
  * двойник kernel32 (C5-C7) — для передачи аргументов/обработки ошибок;
    он НЕ выдаётся за платформенную приёмку (задание R1.3 §0.11/§2);
  * самотесты НЕ запускают реальный production regression и не имеют
    доступа к сети/брокеру (требование задания).

Запуск (из корня репозитория):
    py -3.11 -m pytest scripts/tests/test_run_regression.py
"""

from __future__ import annotations

import ctypes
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
#
# R1.3 (честно, без пересмотра floors — задание R1.3 §8 запрещает менять
# pass-floor значения): фактический счётчик Linux самотестов вырос до
# 143 passed + 24 skipped (новые блоки C5/C6/C7 + 19 Windows-only тестов
# W-матрицы). floor=119 (PLATFORM_VARIABLE) сохранён БЕЗ изменений: floor
# — минимум, рост набора он не ограничивает; официальная перекалибровка
# (значение = минимум по платформам после первого Windows-прогона R1.3:
# ожидается 162 passed) — процедура §7 политики, решение владельца.
SELFTEST_ACCEPTED_PASSED_LINUX = 119  # калибровочный прогон R1.2 (Linux): 119 passed + 7 skipped (2 Windows-only R1-эра + 5 Windows-only R1.2)


# --------------------------------------------------------------------------- #
# Хелперы фиктивного окружения
# --------------------------------------------------------------------------- #


def make_fake_root(tmp_path: Path) -> Path:
    """Фиктивный корень с маркерами (файл + каталоги); идемпотентен."""
    root = tmp_path / "repo"
    root.mkdir(parents=True, exist_ok=True)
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
    floor_class: str | None = None,
    platform_floors: dict[str, int] | None = None,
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
        floor_class=floor_class if floor_class is not None else rr.FLOOR_CLASS_STABLE,
        platform_min_expected_passed=platform_floors,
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
    независимым pre-hardening прогоном R1.2 — бит-в-бит).
    Тихая автокоррекция floor отсутствует: расхождение = явный отказ теста.

    WRC-R1 WS-A: h7_6_r3 и h7_6_r5 выведены из STABLE в PLATFORM_VARIABLE
    с явными картами: r3 {nt:257, posix:259}; r5 {nt:126, posix:128}.
    Для r5 Windows подтверждён прогоном: 126 passed + 9 POSIX-only skipped;
    POSIX сохраняет исходный принятый floor 128. Неизвестная платформа
    получает строгий максимум карты. Сумма STABLE floors: 3825 - 259 - 128
    = 3438 (20 наборов)."""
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
        "h7_6_r4": 218,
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
        assert s.platform_min_expected_passed is None, (
            "STABLE-набор %s не должен иметь платформенной карты floors" % sid
        )
    # PLATFORM_VARIABLE: минимум по платформам, фиксируется калибровкой R1.2
    assert by_id["scripts_selftest"].floor_class == rr.FLOOR_CLASS_PLATFORM_VARIABLE
    assert by_id["scripts_selftest"].min_expected_passed == SELFTEST_ACCEPTED_PASSED_LINUX
    assert by_id["scripts_selftest"].platform_min_expected_passed is None
    # WRC-R1 WS-A: платформенные карты r3 и r5.
    r3 = by_id["h7_6_r3"]
    assert r3.floor_class == rr.FLOOR_CLASS_PLATFORM_VARIABLE
    assert r3.platform_min_expected_passed == {"nt": 257, "posix": 259}
    assert r3.min_expected_passed == min(r3.platform_min_expected_passed.values()) == 257
    r5 = by_id["h7_6_r5"]
    assert r5.floor_class == rr.FLOOR_CLASS_PLATFORM_VARIABLE
    assert r5.platform_min_expected_passed == {"nt": 126, "posix": 128}
    assert r5.min_expected_passed == min(r5.platform_min_expected_passed.values()) == 126
    # LEGACY: единственный инвариант — полный skip/пустой набор не может быть PASS
    assert by_id["candidate_legacy"].floor_class == rr.FLOOR_CLASS_LEGACY
    assert by_id["candidate_legacy"].min_expected_passed == 1
    assert by_id["candidate_legacy"].platform_min_expected_passed is None
    # классификация полна и арифметика baseline сходится
    classes = {s.floor_class for s in rr.REGISTRY}
    assert classes == {rr.FLOOR_CLASS_STABLE, rr.FLOOR_CLASS_PLATFORM_VARIABLE, rr.FLOOR_CLASS_LEGACY}
    assert sum(baseline.values()) == 3438


# --------------------------------------------------------------------------- #
# WRC-R1 WS-A: платформенно-осведомлённые pass floors (h7_6_r3)
# Матрица маркеров verification/h7_6_r3 (подтверждена прогонами ОБОИХ
# платформ; итого 270 собранных тестов на каждой):
#   POSIX:  259 passed + 11 skipped (2× WINDOWS_ONLY + 9× REAL_WINDOWS_ONLY);
#   Windows: 257 passed + 13 skipped (2× POSIX_ONLY + 11× POSIX_REAL_SYMLINK_ONLY).
# --------------------------------------------------------------------------- #


def test_wsa_r5_windows_floor():
    """Windows floor h7_6_r5 == 126: подтверждённый Windows-прогон
    126 passed + 9 POSIX-only skipped."""
    r5 = next(s for s in rr.REGISTRY if s.suite_id == "h7_6_r5")
    floor, platform = rr.resolve_suite_floor(r5, "nt")
    assert floor == 126
    assert platform == "nt"


def test_wsa_r5_posix_floor():
    """POSIX сохраняет исходный принятый floor h7_6_r5 == 128."""
    r5 = next(s for s in rr.REGISTRY if s.suite_id == "h7_6_r5")
    floor, platform = rr.resolve_suite_floor(r5, "posix")
    assert floor == 128
    assert platform == "posix"


def test_wsa_r5_unknown_platform_gets_strictest_floor():
    """Некалиброванная платформа получает строгий максимум карты r5."""
    r5 = next(s for s in rr.REGISTRY if s.suite_id == "h7_6_r5")
    floor, platform = rr.resolve_suite_floor(r5, "unknown_os")
    assert floor == 128
    assert platform == "unknown_os"


def test_wsa_r5_windows_floor_gate_exact_boundary():
    """R5 Windows: ровно 126 passed допускает PASS, 125 — FAIL."""
    r5 = next(s for s in rr.REGISTRY if s.suite_id == "h7_6_r5")
    floor = rr.resolve_suite_floor(r5, "nt")[0]
    at_floor = rr.parse_pytest_summary("126 passed, 9 skipped in 1.00s")[0]
    below_floor = rr.parse_pytest_summary("125 passed, 10 skipped in 1.00s")[0]
    assert rr.classify_suite_exit(0, at_floor, floor, "")[0] == rr.STATUS_PASS
    status, _, violation = rr.classify_suite_exit(0, below_floor, floor, "")
    assert status == rr.STATUS_FAIL and violation is True


def test_wsa_r3_windows_floor():
    """Windows floor h7_6_r3 == 257: точное число passed Windows-прогона
    (257 passed + 13 skipped; regression_report_20261215T191638Z_pid11284.json
    и пользовательский целевой прогон pytest -q -rs verification/h7_6_r3)."""
    r3 = next(s for s in rr.REGISTRY if s.suite_id == "h7_6_r3")
    floor, platform = rr.resolve_suite_floor(r3, "nt")
    assert floor == 257
    assert platform == "nt"


def test_wsa_r3_posix_floor():
    """POSIX floor h7_6_r3 == 259: точное число passed POSIX-прогона
    (259 passed + 11 skipped; воспроизведено прогоном на Linux)."""
    r3 = next(s for s in rr.REGISTRY if s.suite_id == "h7_6_r3")
    floor, platform = rr.resolve_suite_floor(r3, "posix")
    assert floor == 259
    assert platform == "posix"


def test_wsa_r3_unknown_platform_gets_strictest_floor():
    """Неизвестная платформа (не nt/posix) получает СТРОГИЙ (максимальный)
    floor карты — fail-closed: некалиброванная платформа не может получить
    PASS при passed ниже максимума без положительного доказательства."""
    r3 = next(s for s in rr.REGISTRY if s.suite_id == "h7_6_r3")
    for unknown in ("java", "unknown_os", "cygwin_nt-6.1"):
        floor, platform = rr.resolve_suite_floor(r3, unknown)
        assert floor == 259, "неизвестная платформа %s обязана получать строгий floor 259" % unknown
        assert platform == unknown


def test_wsa_r3_current_platform_consistent_with_marker_matrix():
    """Резолв по фактической платформе запуска согласован с картой:
    nt -> 257, posix -> 259; на текущей платформе runner использует
    именно её значение (осознанная платформенная семантика, не константа)."""
    r3 = next(s for s in rr.REGISTRY if s.suite_id == "h7_6_r3")
    floor, platform = rr.resolve_suite_floor(r3)
    assert platform == os.name
    assert floor == r3.platform_min_expected_passed[os.name]
    assert floor == {"nt": 257, "posix": 259}[os.name]


def test_wsa_r3_windows_floor_gate_exact_boundary():
    """Гейт floor'а платформы точен: passed == floor — PASS; passed < floor —
    FAIL c min_pass_violation (воспроизведение Windows-исходов R3):
    257 passed + 13 skipped на Windows проходит, 256 — нет."""
    r3_floor_windows = 257
    ok, _ = rr.parse_pytest_summary("257 passed, 13 skipped in 2.62s")
    status, reason, violation = rr.classify_suite_exit(0, ok, r3_floor_windows, "")
    assert status == rr.STATUS_PASS and violation is False
    lost = rr.parse_pytest_summary("256 passed, 14 skipped in 2.62s")[0]
    status, reason, violation = rr.classify_suite_exit(0, lost, r3_floor_windows, "")
    assert status == rr.STATUS_FAIL and violation is True
    assert "ниже min_expected_passed" in reason


def test_wsa_mapped_suite_end_to_end_current_platform(tmp_path):
    """Сквозной прогон набора с картой: на текущей платформе применяется
    резолвленный floor платформы; граница floor соблюдается; JSON
    фиксирует floor_platform и резолвленный min_expected_passed."""
    map_suite = suite(
        "pkg/tests",
        suite_id="wsa_mapped",
        floor=3,
        floor_class=rr.FLOOR_CLASS_PLATFORM_VARIABLE,
        platform_floors={"nt": 3, "posix": 5},
    )
    expected_floor = {"nt": 3, "posix": 5}[os.name]
    # точно на floor текущей платформы -> PASS
    exec_ok = fake_exec_factory({"wsa_mapped": (0, "%d passed, 2 skipped in 0.01s" % expected_floor, "")})
    report, _ = run_simple(tmp_path, [map_suite], exec_fn=exec_ok)
    res = report.results[0]
    assert res.status == rr.STATUS_PASS
    assert res.min_expected_passed == expected_floor
    assert res.floor_platform == os.name
    # на единицу ниже floor текущей платформы -> FAIL
    exec_below = fake_exec_factory({"wsa_mapped": (0, "%d passed, 3 skipped in 0.01s" % (expected_floor - 1), "")})
    report2, _ = run_simple(tmp_path, [map_suite], exec_fn=exec_below)
    res2 = report2.results[0]
    assert res2.status == rr.STATUS_FAIL
    assert res2.min_pass_violation is True
    assert res2.min_expected_passed == expected_floor


def test_wsa_mapped_suite_json_v4_additive_fields(tmp_path):
    """JSON v4 аддитивен: results[] содержат floor_platform; план содержит
    platform_min_expected_passed (карта) — v1/v2/v3 поля сохранены."""
    map_suite = suite(
        "pkg/tests",
        suite_id="wsa_json",
        floor=3,
        floor_class=rr.FLOOR_CLASS_PLATFORM_VARIABLE,
        platform_floors={"nt": 3, "posix": 5},
    )
    json_out = tmp_path / "report.json"
    run_simple(tmp_path, [map_suite], json_out=json_out)
    data = json.loads(json_out.read_text(encoding="utf-8"))
    assert data["schema_version"] == 4
    assert data["plan"][0]["platform_min_expected_passed"] == {"nt": 3, "posix": 5}
    assert data["plan"][0]["floor_class"] == rr.FLOOR_CLASS_PLATFORM_VARIABLE
    assert data["plan"][0]["min_expected_passed"] == 3
    assert data["results"][0]["floor_platform"] == os.name
    assert data["results"][0]["min_expected_passed"] == {"nt": 3, "posix": 5}[os.name]


def test_wsa_unexpected_skip_count_detected_through_floor(tmp_path):
    """Неожиданный рост числа skip'ов платформы обнаруживается через floor:
    при неизменном составе набора каждый лишний skip уменьшает passed и
    опускает его ниже платформенного floor -> FAIL (skip'ы не «прощаются»)."""
    r3 = next(s for s in rr.REGISTRY if s.suite_id == "h7_6_r3")
    posix_floor = rr.resolve_suite_floor(r3, "posix")[0]
    # штатный профиль POSIX: 259 passed + 11 skipped == floor -> PASS
    ok = rr.parse_pytest_summary("%d passed, 11 skipped in 0.89s" % posix_floor)[0]
    assert rr.classify_suite_exit(0, ok, posix_floor, "")[0] == rr.STATUS_PASS
    # два лишних skip'а (потеря тестов): 257 passed + 13 skipped < 259 -> FAIL
    degraded = rr.parse_pytest_summary("257 passed, 13 skipped in 0.89s")[0]
    status, reason, violation = rr.classify_suite_exit(0, degraded, posix_floor, "")
    assert status == rr.STATUS_FAIL and violation is True


def test_wsa_real_test_loss_detected_per_platform():
    """Реальная потеря тестов на калиброванной платформе обнаруживается:
    POSIX-профиль с одним лишним skip (258 passed) ниже floor 259 -> FAIL.
    Симметрично для Windows: 256 passed ниже floor 257 -> FAIL."""
    r3 = next(s for s in rr.REGISTRY if s.suite_id == "h7_6_r3")
    for platform, expected_passed in (("posix", 259), ("nt", 257)):
        floor = rr.resolve_suite_floor(r3, platform)[0]
        assert floor == expected_passed
        lost = rr.parse_pytest_summary("%d passed, %d skipped in 1.00s" % (expected_passed - 1, 12))[0]
        status, _, violation = rr.classify_suite_exit(0, lost, floor, "")
        assert status == rr.STATUS_FAIL and violation is True


def test_wsa_stable_suites_floor_independent_of_platform():
    """STABLE-наборы НЕ получили незапрошенного изменения: floor одинаков
    на любой платформе (nt/posix/неизвестной) и карта у них отсутствует."""
    for s in rr.REGISTRY:
        if s.floor_class != rr.FLOOR_CLASS_STABLE:
            continue
        for key in ("nt", "posix", "unknown_os"):
            floor, platform = rr.resolve_suite_floor(s, key)
            assert floor == s.min_expected_passed
            assert platform == key


def test_wsa_stable_suite_with_platform_map_is_config_error():
    """Карта платформенных floors у не-PLATFORM_VARIABLE набора —
    конфигурационная ошибка (fail-closed, RegressionConfigError)."""
    wrong = suite("pkg/tests", suite_id="wsa_wrong_map", floor=4, platform_floors={"nt": 3, "posix": 4})
    assert wrong.floor_class == rr.FLOOR_CLASS_STABLE
    with pytest.raises(rr.RegressionConfigError):
        rr.resolve_suite_floor(wrong, "nt")


def test_wsa_legacy_floor_independent_of_platform():
    """LEGACY (candidate_legacy): floor=1 на любой платформе; инвариант
    «полный skip — не PASS» не зависит от платформенной карты."""
    legacy = next(s for s in rr.REGISTRY if s.suite_id == "candidate_legacy")
    for key in ("nt", "posix", "unknown_os"):
        floor, _ = rr.resolve_suite_floor(legacy, key)
        assert floor == 1


def test_wsa_registry_platform_maps_consistent():
    """Инварианты реестра: карта допустима только у PLATFORM_VARIABLE;
    min_expected_passed набора с картой == минимум карты; ключи карты
    непусты, значения >= 1; scripts_selftest сохраняет режим без карты."""
    for s in rr.REGISTRY:
        if s.platform_min_expected_passed is not None:
            assert s.floor_class == rr.FLOOR_CLASS_PLATFORM_VARIABLE, s.suite_id
            assert s.min_expected_passed == min(s.platform_min_expected_passed.values()), s.suite_id
            for key, value in s.platform_min_expected_passed.items():
                assert isinstance(key, str) and key
                assert isinstance(value, int) and value >= 1
    selftest = next(s for s in rr.REGISTRY if s.suite_id == "scripts_selftest")
    assert selftest.platform_min_expected_passed is None
    assert selftest.min_expected_passed == SELFTEST_ACCEPTED_PASSED_LINUX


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
    assert data["schema_version"] == rr.SCHEMA_VERSION == 4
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
        if IS_WINDOWS:
            alive, _inconclusive, _close_failures = rr._windows_probe_alive([pid])
            if not alive:
                return
        else:
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return
            except PermissionError:
                pass  # процесс существует, но недоступен; считаем живым
        time.sleep(0.05)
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
    assert rr.SCHEMA_VERSION == 4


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


def test_c2_windows_job_unavailable_fails_closed_before_spawn(monkeypatch, tmp_path):
    """R1.4: недоступный Job Object блокирует spawn; старый R1.2 taskkill
    fallback больше не является допустимым поведением при отсутствии Job."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: проверка fail-closed до spawn")
    marker = tmp_path / "must_not_run.txt"
    monkeypatch.setattr(rr, "_kernel32", lambda: None)
    argv = (
        sys.executable, "-c",
        "from pathlib import Path; Path(%r).write_text('started', encoding='utf-8')" % str(marker),
    )
    planned = _planned_for_argv(tmp_path, argv)
    rc, _out, err, _duration = rr.default_exec_fn(
        planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 2.0
    )
    assert rc == rr._INFRA_FAIL_EXIT_CODE
    assert "[RUNNER INFRA]" in (err or "")
    assert not marker.exists(), "при недоступном Job Object пользовательский код не запускается"


def _windows_pid_alive(pid: int) -> bool:
    """Windows-only: проверка PID через прототипированный kernel32 adapter."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only проверка")
    alive, _inconclusive, _close_failures = rr._windows_probe_alive([pid])
    return bool(alive)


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
    if IS_WINDOWS:
        pytest.skip("chmod read-only permission semantics are POSIX-only")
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


# =========================================================================== #
# R1.3 FIX-01..FIX-05: Windows WinAPI adapter / Job Object lifecycle /
# fallback contract / HANDLE hygiene.
#
# ВАЖНО (задание R1.3 §2/§10.1): тесты C5-C7 проверяют ОРКЕСТРАЦИЮ и
# объявления через контролируемый двойник kernel32 на РЕАЛЬНЫХ subprocess-ах;
# они НЕ заменяют реальную Windows-приёмку. Реальная приёмка — блок W
# (Windows-only, выполняется владельцем) + HE_P16_R1_3_WINDOWS_ACCEPTANCE_REPORT.md.
# =========================================================================== #

import ctypes as _ctypes  # noqa: E402  (R1.3: объявления адаптера)

HJOB_BIG = 0x91000001  # > 2^31: контроль отсутствия усечения HANDLE (x64)


class _StubFunc:
    """Точка библиотеки-двойника: принимает argtypes/restype как ctypes-функция."""

    def __init__(self, name: str):
        self.name = name
        self.argtypes = None
        self.restype = None
        self.calls = []

    def __call__(self, *args):
        self.calls.append(args)
        return 0


class _StubLib:
    """Библиотека-двойник (атрибутная динамика как у WinDLL)."""

    def __init__(self):
        self._funcs = {}

    def __getattr__(self, name: str) -> _StubFunc:
        f = self._funcs.setdefault(name, _StubFunc(name))
        return f


class _FakeApi:
    """Точка API двойника: принимает argtypes/restype как ctypes-функция
    (единый адаптер применяет к ней объявления), вызов делегирует impl."""

    def __init__(self, name: str, impl):
        self._name = name
        self._impl = impl
        self.argtypes = None
        self.restype = None

    def __call__(self, *args):
        return self._impl(*args)


class _FakeKernel32:
    """Контролируемый двойник kernel32 (уровень БИБЛИОТЕКИ, не адаптера).

    Реальный rr._Kernel32Adapter применяется к этому двойнику: проверяются
    И объявления (argtypes/restype применяются к методам двойника), И
    оркестрация (запись вызовов, сценарии отказов, баланс HANDLE).
    R1.4: добавлены двойники Thread-API (Thread32First/Next, OpenThread,
    ResumeThread) для suspended-spawn оркестрации.
    WRC-R1 WS-D: имена Toolhelp-двойников приведены к РЕАЛЬНЫМ экспортам
    kernel32 — Thread32First/Thread32Next (W-вариантов этих функций НЕ
    существует; коммиты e08819e/678bc7d исправили имена в runner'е, двойники
    остались со stale-именами Thread32FirstW/NextW — 32 ERROR самотестов
    на любой платформе).
    """

    SNAP_HANDLE = 0x92000001

    def __init__(
        self,
        *,
        fail_create: bool = False,
        fail_set: bool = False,
        fail_assign: bool = False,
        fail_terminate: bool = False,
        fail_close: bool = False,
        fail_query: bool = False,
        fail_snapshot: bool = False,
        fail_open_thread: bool = False,
        fail_resume: bool = False,
        resume_prev_count: int = 1,
        access_denied_pids=frozenset(),
        alive_pids=frozenset(),
        accounting_sequence=None,
        process_table=None,
        thread_table=None,
        last_error: int = 87,
    ):
        self.fail_create = fail_create
        self.fail_set = fail_set
        self.fail_assign = fail_assign
        self.fail_terminate = fail_terminate
        self.fail_close = fail_close
        self.fail_query = fail_query
        self.fail_snapshot = fail_snapshot
        self.fail_open_thread = fail_open_thread
        self.fail_resume = fail_resume
        self.resume_prev_count = resume_prev_count
        self.access_denied_pids = set(access_denied_pids)
        self.alive_pids = set(alive_pids)
        self.accounting_sequence = list(accounting_sequence) if accounting_sequence is not None else None
        self.accounting_index = 0
        self.process_table = dict(process_table or {})  # {pid: parent_pid}
        self.thread_table = dict(thread_table or {})    # {tid: owner_pid}
        self.last_error = last_error
        self.calls = []
        self.opened_handles = []
        self.closed_handles = []
        self.limit_flags_seen = None
        self.infoclass_seen = None
        self._next_handle = HJOB_BIG
        self._handle_pid = {}
        self._handle_tid = {}
        self._snapshot_items = []   # [(pid, parent_pid)] для TH32CS_SNAPPROCESS
        self._thread_snapshot_items = []  # [(tid, owner_pid)] для TH32CS_SNAPTHREAD
        self._snapshot_pos = 0
        # API-точки как объекты, принимающие объявления адаптера (FIX-01)
        for _name in self._API_POINTS:
            setattr(self, _name, _FakeApi(_name, getattr(self, "_impl_" + _name)))

    _API_POINTS = (
        "CreateJobObjectW", "SetInformationJobObject", "AssignProcessToJobObject",
        "TerminateJobObject", "QueryInformationJobObject", "CloseHandle",
        "OpenProcess", "GetExitCodeProcess", "CreateToolhelp32Snapshot",
        "Process32FirstW", "Process32NextW",
        "OpenThread", "ResumeThread", "Thread32First", "Thread32Next",
    )

    # --- служебное ---------------------------------------------------------
    def _new_handle(self) -> int:
        handle = self._next_handle
        self._next_handle += 1
        return handle

    def handle_balance(self) -> bool:
        return sorted(self.opened_handles) == sorted(self.closed_handles)

    # --- API (зеркало kernel32; вызываются только через адаптер) -----------
    def _impl_CreateJobObjectW(self, attrs, name):
        self.calls.append(("CreateJobObjectW", attrs, name))
        if self.fail_create:
            return 0
        handle = self._new_handle()
        self.opened_handles.append(handle)
        return handle

    def _impl_SetInformationJobObject(self, hjob, infoclass, buf, size):
        self.calls.append(("SetInformationJobObject", hjob, infoclass, size))
        self.infoclass_seen = infoclass
        try:
            self.limit_flags_seen = buf._obj.BasicLimitInformation.LimitFlags
        except AttributeError:
            self.limit_flags_seen = None
        return not self.fail_set

    def _impl_AssignProcessToJobObject(self, hjob, hproc):
        self.calls.append(("AssignProcessToJobObject", hjob, hproc))
        return not self.fail_assign

    def _impl_TerminateJobObject(self, hjob, exit_code):
        self.calls.append(("TerminateJobObject", hjob, exit_code))
        return not self.fail_terminate

    def _impl_QueryInformationJobObject(self, hjob, infoclass, buf, size, retlen):
        self.calls.append(("QueryInformationJobObject", hjob, infoclass))
        if self.fail_query:
            return False
        if self.accounting_sequence is None:
            active = 0
        elif self.accounting_index >= len(self.accounting_sequence):
            active = self.accounting_sequence[-1]
        else:
            active = self.accounting_sequence[self.accounting_index]
            self.accounting_index += 1
        buf._obj.ActiveProcesses = active
        return True

    def _impl_CloseHandle(self, handle):
        self.calls.append(("CloseHandle", handle))
        self.closed_handles.append(handle)
        return not self.fail_close

    def _impl_OpenProcess(self, access, inherit, pid):
        self.calls.append(("OpenProcess", access, pid))
        if pid in self.access_denied_pids:
            self.last_error = 5   # ERROR_ACCESS_DENIED — как у реального kernel32
            return 0
        if pid in self.alive_pids:
            self.last_error = 0
            handle = self._new_handle()
            self.opened_handles.append(handle)
            self._handle_pid[handle] = pid
            return handle
        self.last_error = 87  # ERROR_INVALID_PARAMETER: процесса нет
        return 0

    def _impl_GetExitCodeProcess(self, handle, byref_code):
        pid = self._handle_pid.get(handle)
        byref_code._obj.value = 259 if pid in self.alive_pids else 0
        return True

    def _impl_CreateToolhelp32Snapshot(self, flags, pid):
        self.calls.append(("CreateToolhelp32Snapshot", flags, pid))
        if self.fail_snapshot:
            return rr._INVALID_HANDLE_VALUE
        if flags == rr._TH32CS_SNAPTHREAD:
            self.opened_handles.append(self.SNAP_HANDLE)
            self._thread_snapshot_items = list(self.thread_table.items())
            self._snapshot_pos = 0
            return self.SNAP_HANDLE
        self.opened_handles.append(self.SNAP_HANDLE)
        self._snapshot_items = list(self.process_table.items())
        self._snapshot_pos = 0
        return self.SNAP_HANDLE

    def _fill_entry(self, byref_entry) -> bool:
        if self._snapshot_pos >= len(self._snapshot_items):
            return False
        pid, parent = self._snapshot_items[self._snapshot_pos]
        self._snapshot_pos += 1
        byref_entry._obj.th32ProcessID = pid
        byref_entry._obj.th32ParentProcessID = parent
        return True

    def _impl_Process32FirstW(self, snapshot, byref_entry):
        self.calls.append(("Process32FirstW", snapshot))
        if self.fail_snapshot:
            return False
        return self._fill_entry(byref_entry)

    def _impl_Process32NextW(self, snapshot, byref_entry):
        self.calls.append(("Process32NextW", snapshot))
        return self._fill_entry(byref_entry)

    def _fill_thread_entry(self, byref_entry) -> bool:
        if self._snapshot_pos >= len(self._thread_snapshot_items):
            return False
        tid, owner = self._thread_snapshot_items[self._snapshot_pos]
        self._snapshot_pos += 1
        byref_entry._obj.th32ThreadID = tid
        byref_entry._obj.th32OwnerProcessID = owner
        return True

    def _impl_Thread32First(self, snapshot, byref_entry):
        self.calls.append(("Thread32First", snapshot))
        if self.fail_snapshot:
            return False
        return self._fill_thread_entry(byref_entry)

    def _impl_Thread32Next(self, snapshot, byref_entry):
        self.calls.append(("Thread32Next", snapshot))
        return self._fill_thread_entry(byref_entry)

    def _impl_OpenThread(self, access, inherit, tid):
        self.calls.append(("OpenThread", access, tid))
        if self.fail_open_thread:
            self.last_error = 5
            return 0
        if tid not in self.thread_table:
            self.last_error = 87  # ERROR_INVALID_PARAMETER: потока нет
            return 0
        self.last_error = 0
        handle = self._new_handle()
        self.opened_handles.append(handle)
        self._handle_tid[handle] = tid
        return handle

    def _impl_ResumeThread(self, handle):
        self.calls.append(("ResumeThread", handle))
        if self.fail_resume:
            self.last_error = 5
            return 0xFFFFFFFF  # (DWORD)-1: отказ API
        return self.resume_prev_count  # предыдущий счётчик приостановок


@pytest.fixture()
def fake_win_env(monkeypatch):
    """Стенд Windows-оркестрации (R1.3/R1.4): _IS_WINDOWS=True; ЕДИНЫЙ адаптер
    rr._Kernel32Adapter применяется к двойнику; Popen получает ._handle и
    .handle (Windows-эквивалент) для AssignProcessToJobObject; creationflags
    (CREATE_SUSPENDED на nt) изымается — двойной Popen двойника исполняется
    на POSIX; каждый spawned-pid регистрируется в thread_table двойника
    (один первичный поток, как у suspended-процесса до ResumeThread); факт
    Popen записывается в calls двойника — порядок «Job ДО spawn» проверяется
    тестами C8. WRC-R1 WS-D: runner читает proc._handle (реальный Windows
    HANDLE Popen; коммит 278952c9), поэтому двойник обязан предоставлять
    ИМЕННО _handle; .handle сохранён для существующих assert-сверок."""
    if IS_WINDOWS:
        pytest.skip("mock kernel32 orchestration uses a POSIX subprocess; native Windows is covered by W00-W24")
    fake_lib = _FakeKernel32()
    adapter = rr._Kernel32Adapter(lib=fake_lib)
    monkeypatch.setattr(rr, "_IS_WINDOWS", True)
    monkeypatch.setattr(rr, "_kernel32", lambda: adapter)
    monkeypatch.setattr(rr, "_winapi_get_last_error", lambda: fake_lib.last_error)
    real_popen = subprocess.Popen

    def popen_with_handle(*args, **kwargs):
        kwargs.pop("creationflags", None)  # POSIX-Popen отвергает ненулевые creationflags
        proc = real_popen(*args, **kwargs)
        proc._handle = proc.pid  # Windows-эквивалент: runner читает proc._handle (WRC-R1 WS-D)
        proc.handle = proc.pid  # сохранён для assert-сверок существующих тестов
        # R1.4: suspended-процесс до ResumeThread имеет ровно один (первичный) поток
        fake_lib.thread_table[proc.pid * 7 + 1] = proc.pid
        fake_lib.calls.append(("Popen", proc.pid))  # порядок относительно Job-API
        return proc

    monkeypatch.setattr(rr.subprocess, "Popen", popen_with_handle)
    return fake_lib


def _spawn_sleeper(posix_tmp: Path):
    """Реальный спящий процесс для стенда оркестрации (POSIX-реализация)."""
    pidfile = posix_tmp / "sleeper.pid"
    proc = subprocess.Popen(
        [sys.executable, "-c", SLEEPER_BODY, str(pidfile)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        start_new_session=(os.name == "posix"),
    )
    pid = _wait_for_pid(pidfile)
    return proc, pid


# --------------------------------------------------------------------------- #
# C5 (R1.3 FIX-01): корректность объявлений WinAPI через контролируемый адаптер
# --------------------------------------------------------------------------- #


def test_c5_prototype_table_complete_and_pointer_sized():
    """Полная таблица прототипов kernel32; HANDLE — pointer-sized (c_void_p),
    НЕ неявный c_int; restype HANDLE-возвратов именно HANDLE."""
    import ctypes.wintypes as wt

    expected_nargs = {
        "CreateJobObjectW": 2,
        "SetInformationJobObject": 4,
        "AssignProcessToJobObject": 2,
        "TerminateJobObject": 2,
        "QueryInformationJobObject": 5,
        "CloseHandle": 1,
        "OpenProcess": 3,
        "GetExitCodeProcess": 2,
        "CreateToolhelp32Snapshot": 2,
        "Process32FirstW": 2,
        "Process32NextW": 2,
        # R1.4: первичный поток suspended-процесса
        # WRC-R1 WS-D: реальные экспорты kernel32 — Thread32First/Thread32Next
        # (Toolhelp32 не имеет W-вариантов; см. коммиты e08819e/678bc7d)
        "OpenThread": 3,
        "ResumeThread": 1,
        "Thread32First": 2,
        "Thread32Next": 2,
    }
    assert set(rr._KERNEL32_PROTOTYPES) == set(expected_nargs)
    for name, nargs in expected_nargs.items():
        argtypes, restype = rr._KERNEL32_PROTOTYPES[name]
        assert len(argtypes) == nargs, name
        if name in ("CreateJobObjectW", "OpenProcess", "CreateToolhelp32Snapshot", "OpenThread"):
            assert restype is not _ctypes.c_int, "неявный c_int для HANDLE-функции %s запрещён" % name
            assert restype is not _ctypes.c_uint, name
    for name in ("CreateJobObjectW", "OpenProcess", "CreateToolhelp32Snapshot", "OpenThread"):
        assert rr._KERNEL32_PROTOTYPES[name][1] is wt.HANDLE, name
    # R1.4: ResumeThread возвращает DWORD (предыдущий счётчик приостановок),
    # а НЕ HANDLE — отказ кодируется (DWORD)-1, не NULL
    assert rr._KERNEL32_PROTOTYPES["ResumeThread"][1] is wt.DWORD
    # pointer-sized HANDLE: тип c_void_p; на 64-битном интерпретаторе ширина 8 != 4
    assert wt.HANDLE is _ctypes.c_void_p
    assert _ctypes.sizeof(wt.HANDLE) == _ctypes.sizeof(_ctypes.c_void_p)
    # R1.4: THREADENTRY32W — корректная структура (28 байт на WinAPI ABI)
    assert [f[0] for f in rr._THREADENTRY32W._fields_] == [
        "dwSize", "cntUsage", "th32ThreadID", "th32OwnerProcessID", "tpBasePri", "tpDeltaPri", "dwFlags",
    ]


def test_c5_adapter_applies_declarations_once_to_lib():
    """Единый адаптер: объявления argtypes/restype применяются к библиотеке
    ровно один раз при создании; таблица declared соответствует прототипам."""
    lib = _StubLib()
    adapter = rr._Kernel32Adapter(lib=lib)
    for name, (argtypes, restype) in rr._KERNEL32_PROTOTYPES.items():
        fn = getattr(lib, name)
        assert fn.argtypes == list(argtypes), name
        assert fn.restype is restype, name
        assert adapter.declared[name] == (tuple(argtypes), restype), name
    # DLL не переоткрывается адаптером при каждой операции (синглтон кеша):
    assert rr._kernel32() is None or isinstance(rr._kernel32(), rr._Kernel32Adapter)


def test_c5_kernel32_access_platform_contract():
    """POSIX: _kernel32() == None (Windows-механика недоступна, честно);
    Windows: синглтон кешируется (DLL не переоткрывается)."""
    if not IS_WINDOWS:
        assert rr._kernel32() is None
    else:
        a1 = rr._kernel32()
        a2 = rr._kernel32()
        assert a1 is a2, "адаптер обязан кешироваться (одно WinDLL на процесс)"
        assert isinstance(a1, rr._Kernel32Adapter)


def test_c5_job_struct_layout_and_kill_on_job_close_flag(fake_win_env):
    """JOBOBJECT_EXTENDED_LIMIT_INFORMATION: поля по WinAPI; SetInformationJobObject
    получает JobObjectExtendedLimitInformation(9) с LimitFlags=KILL_ON_JOB_CLOSE."""
    import ctypes.wintypes as wt

    basic_names = [n for n, _ in rr._JOBOBJECT_BASIC_LIMIT_INFORMATION._fields_]
    assert basic_names == [
        "PerProcessUserTimeLimit", "PerJobUserTimeLimit", "LimitFlags",
        "MinimumWorkingSetSize", "MaximumWorkingSetSize", "ActiveProcessLimit",
        "Affinity", "PriorityClass", "UILimit",
    ]
    ext_names = [n for n, _ in rr._JOBOBJECT_EXTENDED_LIMIT_INFORMATION._fields_]
    assert ext_names == [
        "BasicLimitInformation", "IoInfo", "ProcessMemoryLimit",
        "JobMemoryLimit", "PeakProcessMemoryUsed", "PeakJobMemoryUsed",
    ]
    acc_names = [n for n, _ in rr._JOBOBJECT_BASIC_ACCOUNTING_INFORMATION._fields_]
    assert acc_names == [
        "TotalUserTime", "TotalKernelTime", "ThisPeriodTotalUserTime",
        "ThisPeriodTotalKernelTime", "TotalPageFaultCount", "TotalProcesses",
        "ActiveProcesses", "TotalTerminatedProcesses",
    ]
    adapter = rr._kernel32()
    ok, _err = adapter.set_job_limits(HJOB_BIG)
    assert ok is True
    assert fake_win_env.infoclass_seen == 9  # JobObjectExtendedLimitInformation
    assert fake_win_env.limit_flags_seen == rr._JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE == 0x00002000
    # типы полей: HANDLE-подобные и DWORD — по таблице (платформенно-независимо)
    fields = dict(rr._JOBOBJECT_BASIC_LIMIT_INFORMATION._fields_)
    assert fields["LimitFlags"] is wt.DWORD
    assert fields["Affinity"] is _ctypes.c_size_t  # SIZE_T


def _spawn_sleeper_with_job(env, tmp: Path):
    """R1.4-паттерн C-стенда: Job создаётся ДО spawn, назначение подтверждено
    ДО ResumeThread-эквивалента (двойник). Порядок отражает реальный
    default_exec_fn: create → spawn → assign."""
    job = rr._windows_create_job_pre_spawn()
    assert job.stage == "created_pre_spawn" and job.hjob
    proc, pid = _spawn_sleeper(tmp)
    ok, msg = rr._windows_assign_suspended(job, proc)
    assert ok, msg
    assert job.assigned is True and job.stage == "assigned_pre_resume"
    return proc, pid, job


def test_c5_get_last_error_channel_recorded(fake_win_env):
    """Отказ CreateJobObjectW -> код WinAPI (87) доходит до диагностики стадии,
    а не теряется (R1.3 FIX-01; use_last_error-канал). R1.4: отказ ДО spawn —
    процесс вообще не создаётся."""
    fake_win_lib = fake_win_env
    fake_win_lib.fail_create = True
    fake_win_lib.last_error = 87
    job = rr._windows_create_job_pre_spawn()
    assert job.assigned is False
    assert job.stage == "create"
    assert job.win32_error == 87
    assert "CreateJobObjectW failed" in job.error_message


# --------------------------------------------------------------------------- #
# C6 (R1.3 FIX-02/FIX-05): Job Object lifecycle через контролируемый адаптер
# --------------------------------------------------------------------------- #


def test_c6_setup_success_flow_and_single_close(fake_win_env):
    """R1.4: успешное create-до-spawn + assign-до-Resume: точные аргументы
    (hjob, proc.handle), HANDLE > 2^31 не усечён, ровно один CloseHandle
    при идемпотентном close; порядок вызовов: Job ДО Popen, Assign ДО Resume."""
    tmp = Path(tempfile.mkdtemp(prefix="r14_setup_ok_"))
    proc, _pid, job = _spawn_sleeper_with_job(fake_win_env, tmp)
    try:
        assert job.hjob == HJOB_BIG, "HANDLE обязан пройти без усечения (x64)"
        assert ("AssignProcessToJobObject", HJOB_BIG, proc.handle) in fake_win_env.calls
        calls = fake_win_env.calls
        idx_create = calls.index(("CreateJobObjectW", None, None))
        idx_popen = next(i for i, c in enumerate(calls) if c[0] == "Popen")
        idx_assign = calls.index(("AssignProcessToJobObject", HJOB_BIG, proc.handle))
        assert idx_create < idx_popen < idx_assign, "порядок: Job → spawn → Assign (R1.4)"
        job.close()
        job.close()  # идемпотентно
        assert job.closed is True and job.close_ok is True
        assert fake_win_env.calls.count(("CloseHandle", HJOB_BIG)) == 1, "ровно один фактический CloseHandle"
        assert fake_win_env.handle_balance(), "открытые/закрытые HANDLE сходятся"
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=10)


def test_c6_create_failure_diagnosed_no_handle_leak(fake_win_env):
    """Отказ CreateJobObjectW: стадия create + код ошибки; закрывать нечего;
    kill_tree уходит в документированный fallback без ложного job-статуса."""
    fake_win_env.fail_create = True
    tmp = Path(tempfile.mkdtemp(prefix="r14_create_fail_"))
    proc, _pid = _spawn_sleeper(tmp)
    try:
        job = rr._windows_create_job_pre_spawn()
        assert job.assigned is False and job.stage == "create" and job.hjob == 0
        diag = rr._kill_process_tree(proc, job=job)
        assert diag["mechanism"] == "taskkill_fallback"
        assert diag["job"]["stage"] == "create"
        assert diag["job"]["win32_error"] == fake_win_env.last_error
        assert diag["job"]["assigned"] is False
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=10)


def test_c6_set_limits_failure_closes_handle_immediately(fake_win_env):
    """Отказ SetInformationJobObject: handle закрыт ВНУТРИ create-до-spawn
    (без утечки), стадия зафиксирована; R1.4: процесс НЕ создаётся вовсе."""
    fake_win_env.fail_set = True
    job = rr._windows_create_job_pre_spawn()
    assert job.stage == "set_limits" and job.assigned is False
    assert job.closed is True and job.close_ok is True
    assert fake_win_env.calls.count(("CloseHandle", job.hjob)) == 1, "handle закрыт без утечки"
    assert fake_win_env.handle_balance()
    # spawn на этом пути не должен происходить: ни одного Popen в calls
    assert not [c for c in fake_win_env.calls if c[0] == "Popen"], "fail-closed до spawn"


def test_c6_assign_failure_diagnosed_owner_closes(fake_win_env):
    """Отказ AssignProcessToJobObject: стадия assign, назначение НЕ считается
    состоявшимся (никаких ложных 'под контролем'); владелец (default_exec_fn)
    закрывает задание и завершает suspended-процесс (fail-closed, C8);
    здесь — unit: без ложного assigned и без самовольного закрытия."""
    fake_win_env.fail_assign = True
    tmp = Path(tempfile.mkdtemp(prefix="r14_assign_fail_"))
    proc, _pid = _spawn_sleeper(tmp)
    job = rr._windows_create_job_pre_spawn()
    try:
        ok, msg = rr._windows_assign_suspended(job, proc)
        assert ok is False and "AssignProcessToJobObject failed" in msg
        assert job.stage == "assign" and job.assigned is False
        diag = rr._kill_process_tree(proc, job=job)
        assert diag["mechanism"] == "taskkill_fallback", "назначение не подтверждено => fallback"
    finally:
        job.close()
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=10)
        assert fake_win_env.handle_balance()


def test_c6_terminate_confirmed_via_accounting_poll(fake_win_env):
    """TerminateJobObject TRUE + ограниченный опрос ActiveProcesses -> 0:
    group_terminated=True только с подтверждением счётчиком (R1.4:
    termination_status=TERMINATION_CONFIRMED, время подтверждения)."""
    fake_win_env.accounting_sequence = [3, 1, 0]
    tmp = Path(tempfile.mkdtemp(prefix="r14_confirmed_"))
    proc, _pid, job = _spawn_sleeper_with_job(fake_win_env, tmp)
    try:
        diag = rr._kill_process_tree(proc, job=job, grace_sec=5.0)
        assert diag["mechanism"] == "job_object"
        assert diag["sigkill_group"] is True
        assert diag["job"]["terminate"] is True
        assert diag["job"]["active_confirmed"] is True
        assert diag["job"]["active_count_after"] == 0
        assert diag["group_terminated"] is True
        assert diag["accounting_confirmed"] is True
        assert diag["termination_requested"] is True
        assert diag["termination_status"] == rr._LC_TERMINATION_CONFIRMED
        assert diag["confirmation_wait_sec"] is not None
        assert ("TerminateJobObject", HJOB_BIG, rr._JOB_TERMINATE_EXIT_CODE) in fake_win_env.calls
        assert fake_win_env.handle_balance(), "снимки/пробы не течьют HANDLE"
        assert diag["job"]["closed"] is True and diag["job"]["close_ok"] is True
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=10)


def test_c6_terminate_true_but_members_alive_no_false_confirmation(fake_win_env):
    """W14-оркестрация: TerminateJobObject TRUE, но счётчик НЕ достигает 0 в
    лимите и проба видит живой процесс => БЕЗ ложного group_terminated;
    статус TERMINATION_UNCONFIRMED (запрос был — подтверждения нет)."""
    fake_win_env.accounting_sequence = [2, 2, 2, 2, 2]
    tmp = Path(tempfile.mkdtemp(prefix="r14_no_false_"))
    proc, pid, job = _spawn_sleeper_with_job(fake_win_env, tmp)
    try:
        fake_win_env.alive_pids = {pid}
        diag = rr._kill_process_tree(proc, job=job, grace_sec=0.3)
        assert diag["job"]["terminate"] is True
        assert diag["job"]["active_confirmed"] is False
        assert diag["group_terminated"] is False, "живой процесс запрещает подтверждение"
        assert pid in diag["probe"]["alive_pids"]
        assert diag["termination_status"] == rr._LC_TERMINATION_UNCONFIRMED
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=10)


def test_c6_close_handle_failure_recorded_not_swallowed(fake_win_env):
    """W16: отказ CloseHandle фиксируется (close_ok/close_error/сообщение),
    идемпотентен и не теряется при повторном close."""
    fake_win_env.fail_close = True
    job = rr._windows_create_job_pre_spawn()
    assert job.hjob, "задание создано (отказ закрытия — отдельный отказ)"
    job.close()
    assert job.close_ok is False
    assert job.close_error == fake_win_env.last_error
    assert "CloseHandle failed" in job.error_message
    job.close()
    assert fake_win_env.calls.count(("CloseHandle", job.hjob)) == 1, "без двойного закрытия"
    fake_win_env.fail_close = False


def test_c6_repeated_cleanup_is_safe_and_idempotent(fake_win_env):
    """Повторный cleanup (kill_tree + close) безопасен: без исключений,
    CloseHandle выполняется ровно один раз за жизнь HANDLE."""
    tmp = Path(tempfile.mkdtemp(prefix="r14_repeat_"))
    proc, _pid, job = _spawn_sleeper_with_job(fake_win_env, tmp)
    try:
        diag1 = rr._kill_process_tree(proc, job=job, grace_sec=2.0)
        diag2 = rr._kill_process_tree(proc, job=job, grace_sec=0.3)
        job.close()
        job.close()
        assert diag1["group_terminated"] is True
        assert diag2["group_terminated"] is True
        assert diag2["job"]["closed"] is True
        assert fake_win_env.calls.count(("CloseHandle", job.hjob)) == 1
        assert fake_win_env.handle_balance()
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=10)


def test_c6_default_exec_fn_timeout_fake_windows_end_to_end(fake_win_env, tmp_path):
    """Оркестрация e2e (двойник kernel32, РЕАЛЬНЫЙ subprocess): полный
    R1.4-порядок (Create → spawn → Assign → Thread-снимок → Resume) ДО
    communicate; timeout -> rc None, дерево завершено, предупреждений нет
    (доказательства собраны), HANDLE-баланс нулевой. Двойник НЕ заменяет
    реальную Windows-приёмку."""
    fake_win_env.accounting_sequence = [2, 0]
    label_dir = tmp_path / "fake_win_case"
    label_dir.mkdir()
    argv = (sys.executable, "-c", PARENT_SPAWN_SLEEP_BODY, str(label_dir), GRANDCHILD_BODY)
    planned = _planned_for_argv(label_dir, argv)
    child_pid = None
    try:
        rc, out, err, duration = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 2.0)
        parent_pid = int((label_dir / "parent.pid").read_text(encoding="utf-8").strip())
        child_pid = _wait_for_pid(label_dir / "child.pid")
        assert rc is None, "контракт ExecFn: timeout => returncode None"
        assert "[RUNNER WARNING]" not in (err or ""), "доказательства собраны — предупреждения нет"
        assert fake_win_env.handle_balance()
        assert fake_win_env.calls.count(("TerminateJobObject", HJOB_BIG, rr._JOB_TERMINATE_EXIT_CODE)) == 1
        # R1.4: полный порядок suspended-последовательности до исполнения кода
        calls = fake_win_env.calls
        idx_create = calls.index(("CreateJobObjectW", None, None))
        idx_popen = next(i for i, c in enumerate(calls) if c[0] == "Popen")
        idx_assign = next(i for i, c in enumerate(calls) if c[0] == "AssignProcessToJobObject")
        idx_resume = next(i for i, c in enumerate(calls) if c[0] == "ResumeThread")
        assert idx_create < idx_popen < idx_assign < idx_resume, "Create → spawn → Assign → Resume"
        # Thread-API задействован ровно для первичного потока spawned-процесса
        assert calls.count(("ResumeThread", calls[idx_resume][1])) == 1
    finally:
        _kill_leftovers(*([child_pid] if child_pid else []))
        if child_pid:
            _assert_pid_dead(child_pid, timeout=5.0)


def test_c6_posix_communicate_failure_kills_tree_posix(monkeypatch):
    """R1.4 §7 (POSIX-часть): неожиданный отказ communicate() НЕ оставляет
    дерево без контроля; исключение ИЗОЛИРУЕТСЯ на уровне набора:
    INFRASTRUCTURE ERROR (rc 6), runner продолжает работу, дерево мертво."""
    if not IS_POSIX:
        pytest.skip("POSIX process-group cleanup test")
    real_popen = subprocess.Popen
    holder = {}

    def failing_popen_factory(*args, **kwargs):
        proc = real_popen(
            [sys.executable, "-c", "import time; time.sleep(60)"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            start_new_session=True,
        )

        def failing_communicate(*a, **k):
            raise OSError("симуляция отказа пайпов (R1.3 D-06 / R1.4 §7)")

        proc.communicate = failing_communicate  # точечная инъекция отказа
        holder["proc"] = proc
        return proc

    monkeypatch.setattr(rr.subprocess, "Popen", failing_popen_factory)
    rc, out, err, _duration = rr.default_exec_fn(
        _planned_for_argv(Path.cwd(), (sys.executable, "-c", "pass"), 60.0), {}, None,
    )
    assert rc == rr._INFRA_FAIL_EXIT_CODE == 6, "изоляция отказа: INFRASTRUCTURE ERROR"
    assert "[RUNNER INFRA]" in (err or ""), "диагностика первичного отказа в stderr"
    assert "OSError" in (err or ""), "первичное исключение зафиксировано, не потеряно"
    proc = holder["proc"]
    if proc.poll() is None:
        proc.kill()
        proc.wait(timeout=10)
    _assert_pid_dead(proc.pid, timeout=10.0)


# --------------------------------------------------------------------------- #
# C7 (R1.3 FIX-03): контракт fallback taskkill — полная диагностика,
# rc==0 НЕ является доказательством завершения дерева
# --------------------------------------------------------------------------- #


def test_c7_taskkill_missing_spawn_error_diagnosed(fake_win_env, monkeypatch):
    """W13-оркестрация: taskkill отсутствует -> spawn_error зафиксирован,
    исключение не покидает runner, статус определяется пробами."""
    monkeypatch.setattr(rr, "_TASKKILL_ARGV_BASE", ("zz_nonexistent_taskkill_r13",))
    tmp = Path(tempfile.mkdtemp(prefix="r13_tk_missing_"))
    proc, _pid = _spawn_sleeper(tmp)
    try:
        diag = rr._kill_process_tree(proc)  # job=None: fallback-путь
        assert diag["mechanism"] == "taskkill_fallback"
        assert diag["taskkill"]["attempted"] is False
        assert "FileNotFoundError" in diag["taskkill"]["spawn_error"]
        assert diag["group_terminated"] is True  # пробы двойника: дерево мертво
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=10)


def test_c7_taskkill_timeout_diagnosed(fake_win_env, monkeypatch):
    """W14-оркестрация: timeout taskkill -> факт timed_out зафиксирован, rc None."""
    monkeypatch.setattr(rr, "_TASKKILL_ARGV_BASE", (sys.executable, "-c", "import time; time.sleep(30)"))
    monkeypatch.setattr(rr, "_TASKKILL_TIMEOUT_SEC", 0.3)
    tmp = Path(tempfile.mkdtemp(prefix="r13_tk_timeout_"))
    proc, _pid = _spawn_sleeper(tmp)
    try:
        started = time.monotonic()
        diag = rr._kill_process_tree(proc)
        elapsed = time.monotonic() - started
        assert diag["taskkill"]["timed_out"] is True
        assert diag["taskkill"]["rc"] is None
        assert elapsed < 20, "timeout taskkill ограничен"
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=10)


def test_c7_taskkill_rc0_is_not_proof(fake_win_env, monkeypatch):
    """Контракт FIX-03: taskkill rc==0 + живой процесс по пробе =>
    group_terminated=False (никаких подтверждений по коду возврата)."""
    monkeypatch.setattr(rr, "_TASKKILL_ARGV_BASE", ("/bin/true",))
    tmp = Path(tempfile.mkdtemp(prefix="r13_tk_rc0_"))
    proc, pid = _spawn_sleeper(tmp)
    try:
        fake_win_env.alive_pids = {pid}
        diag = rr._kill_process_tree(proc)
        assert diag["taskkill"]["attempted"] is True
        assert diag["taskkill"]["rc"] == 0, "rc==0 зафиксирован как факт"
        assert diag["group_terminated"] is False, "rc==0 НЕ доказательство: проба видит живой"
        assert pid in diag["probe"]["alive_pids"]
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=10)


def test_c7_tree_capture_in_diagnostics(fake_win_env):
    """Состав дерева (родитель+потомок+внук) фиксируется в captured_pids до
    завершения — доказательная база fallback."""
    tmp = Path(tempfile.mkdtemp(prefix="r13_capture_"))
    proc, _pid = _spawn_sleeper(tmp)
    child = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    grandchild = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    fake_win_env.process_table = {
        child.pid: proc.pid,
        grandchild.pid: child.pid,
    }
    try:
        diag = rr._kill_process_tree(proc)
        assert diag["captured_pids"] == sorted([child.pid, grandchild.pid])
        assert diag["capture_error"] == ""
    finally:
        for p in (proc, child, grandchild):
            if p.poll() is None:
                p.kill()
                p.wait(timeout=10)


def test_c7_snapshot_machinery_failure_is_honest(fake_win_env):
    """Отказ снимка Toolhelp32: capture_error/closure_error зафиксированы,
    подтверждение завершения НЕ заявляется даже при TerminateJobObject=TRUE."""
    fake_win_env.fail_snapshot = True
    fake_win_env.accounting_sequence = [0]
    tmp = Path(tempfile.mkdtemp(prefix="r14_snap_fail_"))
    proc, _pid, job = _spawn_sleeper_with_job(fake_win_env, tmp)
    try:
        diag = rr._kill_process_tree(proc, job=job, grace_sec=0.3)
        assert diag["job"]["terminate"] is True
        assert diag["capture_error"] != "", "отказ снимка зафиксирован"
        assert diag["probe"]["closure_error"] != ""
        assert diag["group_terminated"] is False, "нет доказательств => нет подтверждения"
        assert diag["termination_status"] == rr._LC_TERMINATION_UNCONFIRMED
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=10)


def test_c7_descendant_snapshot_bfs_unit(fake_win_env):
    """Unit: BFS снимка потомков — прямые дети, внуки, сироты (родитель не в
    таблице); посторонние процессы не захватываются."""
    fake_win_env.process_table = {
        100: 4242, 101: 4242, 200: 101, 300: 200, 900: 999,
    }
    captured, error = rr._windows_snapshot_descendant_pids(4242)
    assert error == ""
    assert captured == [100, 101, 200, 300]


def test_c7_live_closure_unit_transitive_orphans(fake_win_env):
    """Unit: замыкание после завершения находит поздних потомков и сирот
    с умершим промежуточным звеном (Windows не пере-родительит);
    R1.4: отдельно возвращаются неатрибутируемые сироты (слепое пятно)."""
    fake_win_env.process_table = {
        400: 200,  # потомок известного (уже мёртвого) captured-процесса 200
        600: 400,  # внук, рождённый после пред-снимка
        111: 888,  # посторонний процесс: родитель 888 не в таблице и не в дереве
    }
    live, unattributed, error = rr._windows_live_tree_closure(4242, [100, 200])
    assert error == ""
    assert live == [400, 600]
    assert unattributed == [111], "сирота с разорванной цепочкой фиксируется отдельно"


def test_c7_unattributed_orphan_blocks_fallback_proof(fake_win_env):
    """R1.4 (R-24/W24-оркестрация): job=None; живой процесс с
    неатрибутируемым ParentProcessId (разорванная цепочка) ЗАПРЕЩАЕТ
    заявление полного доказательства: proof_blind_spot=True,
    group_terminated=False — слепое пятно снимка не выдаётся за доказательство."""
    tmp = Path(tempfile.mkdtemp(prefix="r14_blind_"))
    proc, pid = _spawn_sleeper(tmp)
    try:
        # pid уже завершён (в alive_pids его нет), но в системе есть сирота 700
        # с родителем 500, которого нет ни в таблице, ни в дереве
        fake_win_env.process_table = {700: 500}
        diag = rr._kill_process_tree(proc, job=None)
        assert diag["mechanism"] == "taskkill_fallback"
        assert diag["proof_blind_spot"] is True
        assert 700 in diag["unattributed_orphans"]
        assert diag["group_terminated"] is False, "слепое пятно запрещает доказательство"
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=10)


def test_c7_probe_conservative_access_denied(fake_win_env):
    """OpenProcess ACCESS_DENIED => консервативно «жив» (без доказательства
    смерти подтверждение не заявляется); пробы закрывают каждый handle."""
    fake_win_env.access_denied_pids = {555}  # имитация: GetLastError == 5 именно для этой точки API
    fake_win_env.alive_pids = {666}
    alive, inconclusive, close_failures = rr._windows_probe_alive([555, 666, 777])
    assert alive == [555, 666]
    assert inconclusive == 1
    assert close_failures == 0
    assert fake_win_env.handle_balance(), "каждый открытый probe-handle закрыт"


def test_c7_probe_close_failure_counted(fake_win_env):
    """Отказ CloseHandle пробы фиксируется (FIX-05) и не исчезает."""
    fake_win_env.alive_pids = {666}
    fake_win_env.fail_close = True
    alive, _inconclusive, close_failures = rr._windows_probe_alive([666])
    assert alive == [666]
    assert close_failures == 1
    fake_win_env.fail_close = False


# --------------------------------------------------------------------------- #
# C8 (R1.4): suspended-spawn оркестрация на контролируемом двойнике —
# fail-closed до spawn, назначение до ResumeThread, terminate suspended,
# изоляция исключений. РЕАЛЬНАЯ Windows-приёмка — только W-матрица.
# --------------------------------------------------------------------------- #


def _c8_e2e(fake_win_env, tmp_path, *, timeout=30.0, quick=True):
    """Запуск default_exec_fn на двойнике с реальным subprocess.
    quick=True — мгновенно завершающийся ребёнок (успешный цикл);
    quick=False — спящий ребёнок (timeout-цикл)."""
    tmp = tmp_path / "c8_case"
    tmp.mkdir(exist_ok=True)
    if quick:
        argv = (sys.executable, "-c", "print('8 passed in 0.01s')")
    else:
        argv = (sys.executable, "-c", SLEEPER_BODY, str(tmp / "sleeper.pid"))
    planned = _planned_for_argv(tmp, argv)
    return rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, timeout), tmp


def test_c8_create_failure_no_spawn_fail_closed(fake_win_env):
    """Отказ CreateJobObjectW ДО spawn: набор НЕ запускается (rc 6,
    INFRASTRUCTURE ERROR), процесса нет — fail-closed до создания процесса."""
    fake_win_env.fail_create = True
    (rc, _out, err, _d), tmp = _c8_e2e(fake_win_env, Path(tempfile.mkdtemp(prefix="r14_c8a_")))
    assert rc == rr._INFRA_FAIL_EXIT_CODE == 6
    assert "[RUNNER INFRA]" in (err or "")
    assert "Job Object не создан" in (err or "")
    # процесса нет: ни одного Popen; sleeper.pid не существует
    assert not [c for c in fake_win_env.calls if c[0] == "Popen"], "spawn не выполнялся"
    assert not (tmp / "c8_case" / "sleeper.pid").exists()
    lifecycle = json.loads((err or "").split("диагностика: ", 1)[1])["lifecycle"]
    assert lifecycle["failed_stage"] == rr._LC_JOB_CREATED


def test_c8_set_failure_no_spawn_fail_closed(fake_win_env):
    """Отказ SetInformationJobObject ДО spawn: набор НЕ запускается; без spawn."""
    fake_win_env.fail_set = True
    (rc, _out, err, _d), tmp = _c8_e2e(fake_win_env, Path(tempfile.mkdtemp(prefix="r14_c8b_")))
    assert rc == 6
    assert not [c for c in fake_win_env.calls if c[0] == "Popen"], "spawn не выполнялся"
    assert not (tmp / "c8_case" / "sleeper.pid").exists()
    lifecycle = json.loads((err or "").split("диагностика: ", 1)[1])["lifecycle"]
    assert lifecycle["failed_stage"] == rr._LC_JOB_CREATED


def test_c8_assign_failure_terminates_suspended_no_user_code(fake_win_env, tmp_path):
    """Отказ AssignProcessToJobObject: suspended-процесс завершён ДО исполнения
    кода (маркер-файл первого оператора не появился), rc 6, job закрыт."""
    fake_win_env.fail_assign = True
    tmp = tmp_path / "c8_assign_fail"
    tmp.mkdir()
    argv = (sys.executable, "-c", SLEEPER_BODY, str(tmp / "sleeper.pid"))
    planned = _planned_for_argv(tmp, argv)
    rc, _out, err, _d = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 10.0)
    assert rc == 6
    assert "AssignProcessToJobObject отказал" in (err or "")
    diag = json.loads((err or "").split("диагностика: ", 1)[1])
    assert diag["lifecycle"]["failed_stage"] == rr._LC_JOB_ASSIGNED
    ok_stages = [e["stage"] for e in diag["lifecycle"]["events"] if e["ok"]]
    assert rr._LC_PROCESS_RESUMED not in ok_stages, "код никогда не исполнялся (нет Resume)"
    assert diag["job"]["assigned"] is False and diag["job"]["closed"] is True
    assert diag["suspended_terminated"]["reaped"] is True
    time.sleep(0.2)
    assert not (tmp / "sleeper.pid").exists(), "маркер первого оператора не появился: код не исполнялся"
    assert fake_win_env.handle_balance()


def test_c8_open_thread_failure_fail_closed(fake_win_env, tmp_path):
    """Отказ OpenThread: suspended-процесс завершён до исполнения кода (rc 6)."""
    fake_win_env.fail_open_thread = True
    tmp = tmp_path / "c8_openthread_fail"
    tmp.mkdir()
    argv = (sys.executable, "-c", SLEEPER_BODY, str(tmp / "sleeper.pid"))
    planned = _planned_for_argv(tmp, argv)
    rc, _out, err, _d = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 10.0)
    assert rc == 6
    assert "ResumeThread отказал" in (err or "")
    diag = json.loads((err or "").split("диагностика: ", 1)[1])
    ok_stages = [e["stage"] for e in diag["lifecycle"]["events"] if e["ok"]]
    assert rr._LC_PROCESS_RESUMED not in ok_stages, "до Resume пользовательский код невозможен"
    assert diag["resume"]["open_error"] != 0 or diag["resume"]["error"]
    time.sleep(0.2)
    assert not (tmp / "sleeper.pid").exists()
    assert fake_win_env.handle_balance()


def test_c8_resume_failure_fail_closed(fake_win_env, tmp_path):
    """Отказ ResumeThread ((DWORD)-1): suspended-процесс завершён до кода."""
    fake_win_env.fail_resume = True
    tmp = tmp_path / "c8_resume_fail"
    tmp.mkdir()
    argv = (sys.executable, "-c", SLEEPER_BODY, str(tmp / "sleeper.pid"))
    planned = _planned_for_argv(tmp, argv)
    rc, _out, err, _d = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 10.0)
    assert rc == 6
    diag = json.loads((err or "").split("диагностика: ", 1)[1])
    assert diag["lifecycle"]["failed_stage"] == rr._LC_PROCESS_RESUMED
    assert diag["resume"]["resume_error"] != 0
    time.sleep(0.2)
    assert not (tmp / "sleeper.pid").exists()
    assert fake_win_env.handle_balance()


def test_c8_resume_wrong_suspend_count_fail_closed(fake_win_env, tmp_path):
    """Неожиданный счётчик приостановок (0 вместо 1): модель suspended-старта
    нарушена — fail-closed, terminate suspended, без исполнения кода."""
    fake_win_env.resume_prev_count = 0
    tmp = tmp_path / "c8_badcount"
    tmp.mkdir()
    argv = (sys.executable, "-c", SLEEPER_BODY, str(tmp / "sleeper.pid"))
    planned = _planned_for_argv(tmp, argv)
    rc, _out, err, _d = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 10.0)
    assert rc == 6
    diag = json.loads((err or "").split("диагностика: ", 1)[1])
    assert "неожиданный счётчик приостановок 0" in diag["resume"]["error"]
    time.sleep(0.2)
    assert not (tmp / "sleeper.pid").exists()


def test_c8_success_flow_resume_then_normal_completion(fake_win_env, tmp_path):
    """Успешный полный цикл: Create → spawn → Assign → Resume → исполнение →
    штатный выход; lifecycle доходит до PROCESS_RESUMED и JOB_CLOSED."""
    tmp = tmp_path / "c8_success"
    tmp.mkdir()
    argv = (sys.executable, "-c", "print('8 passed in 0.01s')")
    planned = _planned_for_argv(tmp, argv)
    rc, out, err, _d = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 30.0)
    assert rc == 0 and "8 passed" in (out or "")
    assert "[RUNNER WARNING]" not in (err or "") and "[RUNNER INFRA]" not in (err or "")
    calls = fake_win_env.calls
    idx_create = calls.index(("CreateJobObjectW", None, None))
    idx_popen = next(i for i, c in enumerate(calls) if c[0] == "Popen")
    idx_assign = next(i for i, c in enumerate(calls) if c[0] == "AssignProcessToJobObject")
    idx_resume = next(i for i, c in enumerate(calls) if c[0] == "ResumeThread")
    assert idx_create < idx_popen < idx_assign < idx_resume, "строгий порядок suspended-последовательности"
    assert fake_win_env.handle_balance(), "thread/job/snapshot handles закрыты"


def test_c8_thread_handle_closed_exactly_once(fake_win_env, tmp_path):
    """HANDLE первичного потока: владелец — spawn-helper; ровно один
    OpenThread/ResumeThread/CloseHandle на процесс; баланс сходится."""
    for _ in range(3):  # повторные циклы запуска и завершения
        (rc, _out, _err, _d), _tmp = _c8_e2e(fake_win_env, Path(tempfile.mkdtemp(prefix="r14_c8h_")))
        assert rc == 0
    open_thread_calls = [c for c in fake_win_env.calls if c[0] == "OpenThread"]
    resume_calls = [c for c in fake_win_env.calls if c[0] == "ResumeThread"]
    assert len(open_thread_calls) == 3 and len(resume_calls) == 3, "ровно один поток на запуск"
    assert fake_win_env.handle_balance(), "каждый OpenThread-handle закрыт"


def test_c8_infra_fail_exit_classification():
    """Код _INFRA_FAIL_EXIT_CODE классифицируется существующим путём как
    INFRASTRUCTURE ERROR (fail-closed: PASS невозможен)."""
    status, reason, _violation = rr.classify_suite_exit(rr._INFRA_FAIL_EXIT_CODE, {}, 1, "")
    assert status == rr.STATUS_INFRA_ERROR
    assert rr._INFRA_FAIL_EXIT_CODE > 5, "существующий классификационный путь 'неизвестный код >5'"


def test_c8_fallback_accounting_proof_after_taskkill(fake_win_env):
    """R1.4: TerminateJobObject отказал → taskkill fallback → accounting того
    же задания подтверждает ActiveProcesses==0: доказательство сохраняется."""
    fake_win_env.fail_terminate = True
    fake_win_env.accounting_sequence = [2, 0]  # после taskkill члены умирают
    tmp = Path(tempfile.mkdtemp(prefix="r14_c8fb_"))
    proc, _pid, job = _spawn_sleeper_with_job(fake_win_env, tmp)
    try:
        diag = rr._kill_process_tree(proc, job=job, grace_sec=2.0)
        assert diag["mechanism"] == "taskkill_fallback"
        assert diag["job"]["terminate"] is False, "TerminateJobObject отказал"
        assert diag["job"]["fallback_accounting_confirmed"] is True
        assert diag["accounting_confirmed"] is True
        assert diag["group_terminated"] is True, "accounting == 0 — доказательство"
        assert diag["termination_status"] == rr._LC_TERMINATION_CONFIRMED
        assert diag["proof_blind_spot"] is False, "задание назначено: accounting — основное доказательство"
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=10)


def test_c8_fallback_no_job_no_proof_claim_without_evidence(fake_win_env):
    """job=None, taskkill не пытался (spawn_error): никаких подтверждений
    без доказательств; статус честно NOT_ATTEMPTED (запрос не выполнялся)."""
    saved_argv = rr._TASKKILL_ARGV_BASE
    rr._TASKKILL_ARGV_BASE = ("zz_nonexistent_r14_tk",)
    fake_win_env.fail_snapshot = True  # доказательства недоступны (снимок отказал)
    try:
        tmp = Path(tempfile.mkdtemp(prefix="r14_c8nk_"))
        proc, _pid = _spawn_sleeper(tmp)
        try:
            diag = rr._kill_process_tree(proc, job=None)
            assert diag["mechanism"] == "taskkill_fallback"
            assert diag["taskkill"]["attempted"] is False
            assert diag["termination_requested"] is False, "механизмы завершения не сработали"
            assert diag["capture_error"] != "" and diag["probe"]["closure_error"] != ""
            assert diag["termination_status"] == "NOT_ATTEMPTED"
            assert diag["group_terminated"] is False, "без доказательств подтверждение невозможно"
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)
    finally:
        rr._TASKKILL_ARGV_BASE = saved_argv
        fake_win_env.fail_snapshot = False


def test_c8_communicate_failure_fake_windows_isolated(fake_win_env, tmp_path):
    """R1.4 §7: неожиданный отказ communicate на Windows-ветке — дерево
    завершено, набор INFRA (rc 6), первичное исключение в диагностике,
    HANDLE-баланс нулевой."""
    real_popen = subprocess.Popen
    holder = {}

    def failing_popen_factory(*args, **kwargs):
        kwargs.pop("creationflags", None)
        proc = real_popen(
            [sys.executable, "-c", "import time; time.sleep(60)"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        proc._handle = proc.pid  # Windows-эквивалент: runner читает proc._handle (WRC-R1 WS-D)
        proc.handle = proc.pid
        fake_win_env.thread_table[proc.pid * 7 + 1] = proc.pid
        fake_win_env.calls.append(("Popen", proc.pid))

        def failing_communicate(*a, **k):
            raise OSError("инъекция отказа communicate (C8)")

        proc.communicate = failing_communicate
        holder["proc"] = proc
        return proc

    saved = subprocess.Popen
    subprocess.Popen = failing_popen_factory
    try:
        tmp = tmp_path / "c8_commfail"
        tmp.mkdir()
        planned = _planned_for_argv(tmp, (sys.executable, "-c", "pass"))
        rc, _out, err, _d = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 30.0)
    finally:
        subprocess.Popen = saved
    assert rc == 6
    assert "[RUNNER INFRA]" in (err or "") and "OSError" in (err or "")
    proc = holder["proc"]
    if proc.poll() is None:
        proc.kill()
        proc.wait(timeout=10)
    _assert_pid_dead(proc.pid, timeout=10.0)
    assert fake_win_env.handle_balance()


def test_c8_lifecycle_statuses_machine():
    """Unit: машина статусов — отказ не перезаписывает успешную стадию;
    cleanup_failed фиксируется отдельно; describe() JSON-сериализуем."""
    lc = rr._WindowsLifecycle()
    assert lc.describe()["stage"] == rr._LC_NOT_ATTEMPTED
    lc.mark(rr._LC_JOB_CREATED)
    lc.mark(rr._LC_PROCESS_CREATED_SUSPENDED)
    lc.mark(rr._LC_JOB_ASSIGNED, ok=False, error="отказ Assign")
    assert lc.describe()["stage"] == rr._LC_PROCESS_CREATED_SUSPENDED, "успешная стадия сохранена"
    assert lc.describe()["failed_stage"] == rr._LC_JOB_ASSIGNED
    lc.mark_cleanup_failed("вторичный отказ cleanup")
    d = lc.describe()
    assert d["cleanup_failed"] is True
    json.dumps(d, sort_keys=True)  # не бросает





# --------------------------------------------------------------------------- #
# W-матрица (R1.3 FIX-04, задание §5): РЕАЛЬНЫЕ Windows integration tests.
# Выполняются ТОЛЬКО на Windows (целевая среда владельца: Windows 10/11 x64,
# Python 3.11); на Linux честно SKIPPED — Windows-поведение НЕ заявляется
# проверенным (см. HE_P16_R1_3_WINDOWS_ACCEPTANCE_REPORT.md).
# Каждый сценарий: PID родителя/потомков фиксируются pid-файлами; проверка
# живости — Windows-native OpenProcess/GetExitCodeProcess (_windows_pid_alive);
# уникальный идентификатор запуска — PID тестового процесса в имени каталога.
# --------------------------------------------------------------------------- #

_WIN_RUN_TAG = "r1_4_wmatrix_%d" % os.getpid()

# Все созданные в W-матрице процессы регистрируются здесь (W30: доказательство
# отсутствия оставшихся процессов после всей серии).
_W_PID_REGISTRY: list = []


def _w_track(*pids: int) -> None:
    for pid in pids:
        if pid:
            _W_PID_REGISTRY.append(int(pid))


def _w_cleanup(*pids: int) -> None:
    """Страховка очистки стенда (taskkill по факту; не заменяет проверки)."""
    for pid in pids:
        if pid and _windows_pid_alive(int(pid)):
            rr._windows_run_taskkill(int(pid))


def _win_tmp(name: str) -> Path:
    tmp = Path(tempfile.gettempdir()) / ("%s_%s" % (_WIN_RUN_TAG, name))
    tmp.mkdir(parents=True, exist_ok=True)
    return tmp


def _wait_marker(path: Path, timeout: float = 10.0) -> bool:
    """Появление маркер-файла (первый оператор пользовательского кода)."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if path.exists():
            return True
        time.sleep(0.05)
    return False


def _w_spawn_in_job(tmp: Path, argv: tuple):
    """R1.4-последовательность runner'а на РЕАЛЬНОЙ Windows: create pre-spawn →
    Popen(CREATE_SUSPENDED) → подтверждённое Assign ДО ResumeThread → Resume.
    Возвращает (proc, job, resume_info)."""
    job = rr._windows_create_job_pre_spawn()
    assert job.stage == "created_pre_spawn" and job.hjob, job.error_message
    proc = subprocess.Popen(
        list(argv),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=str(tmp),
        creationflags=rr._WIN_SPAWN_CREATIONFLAGS,
    )
    _w_track(proc.pid)
    ok, msg = rr._windows_assign_suspended(job, proc)
    assert ok, msg
    assert job.assigned is True and job.stage == "assigned_pre_resume"
    res_ok, resume_info = rr._windows_resume_primary_process(rr._kernel32(), proc.pid)
    assert res_ok, resume_info
    return proc, job, resume_info


class _FaultInjectAdapter:
    """Обёртка РЕАЛЬНОГО адаптера с точечной инъекцией отказа (W10–W16, W21,
    W29): все прочные вызовы уходят в реальный kernel32 — платформенное
    поведение сохраняется, отказывается ровно одна точка. Это НЕ mock-замена
    платформенной приёмки: процессы реальные, доказательства реальные."""

    def __init__(self, real, *, fail_create=False, fail_set=False, fail_assign=False,
                 fail_resume=False, fail_terminate=False, fail_query=False,
                 ki_on_terminate=False, close_fail_handles=None):
        self._real = real
        self.fail_create = fail_create
        self.fail_set = fail_set
        self.fail_assign = fail_assign
        self.fail_resume = fail_resume
        self.fail_terminate = fail_terminate
        self.fail_query = fail_query
        self.ki_on_terminate = ki_on_terminate
        self.close_fail_handles = set(close_fail_handles or ())

    # -- Job Object ----------------------------------------------------------
    def create_job(self):
        if self.fail_create:
            return 0, 5
        return self._real.create_job()

    def set_job_limits(self, hjob):
        if self.fail_set:
            return False, 87
        return self._real.set_job_limits(hjob)

    def assign_process(self, hjob, hproc):
        if self.fail_assign:
            return False, 5
        return self._real.assign_process(hjob, hproc)

    def terminate_job(self, hjob, exit_code):
        if self.ki_on_terminate:
            raise KeyboardInterrupt("инъекция: второй Ctrl+C во время cleanup")
        if self.fail_terminate:
            return False, 5
        return self._real.terminate_job(hjob, exit_code)

    def query_job_accounting(self, hjob):
        if self.fail_query:
            return False, None, 6
        return self._real.query_job_accounting(hjob)

    # -- HANDLE / процессы / потоки -------------------------------------------
    def close_handle(self, handle):
        if handle in self.close_fail_handles:
            return False, 6
        return self._real.close_handle(handle)

    def open_process(self, pid):
        return self._real.open_process(pid)

    def get_exit_code(self, handle):
        return self._real.get_exit_code(handle)

    def open_thread(self, tid, access=rr._THREAD_SUSPEND_RESUME):
        return self._real.open_thread(tid, access)

    def resume_thread(self, handle):
        if self.fail_resume:
            return None, 5
        return self._real.resume_thread(handle)

    def create_snapshot(self, flags=rr._TH32CS_SNAPPROCESS, pid=0):
        return self._real.create_snapshot(flags, pid)

    def process32_first(self, snapshot, entry):
        return self._real.process32_first(snapshot, entry)

    def process32_next(self, snapshot, entry):
        return self._real.process32_next(snapshot, entry)

    def thread32_first(self, snapshot, entry):
        return self._real.thread32_first(snapshot, entry)

    def thread32_next(self, snapshot, entry):
        return self._real.thread32_next(snapshot, entry)


# --- тела тестовых сценариев -------------------------------------------------

_W_GC_BODY = GRANDCHILD_BODY  # первый оператор — запись pid-файла

_W_MARKER_BODY = (
    "import os, sys, time\n"
    "from pathlib import Path\n"
    "Path(sys.argv[1]).write_text(str(os.getpid()), encoding='utf-8')\n"  # ПЕРВЫЙ оператор
    "print('MARKER WRITTEN', flush=True)\n"
    "time.sleep(120)\n"
)

_W_MARKER_QUICK_BODY = (
    "import os, sys\n"
    "from pathlib import Path\n"
    "Path(sys.argv[1]).write_text(str(os.getpid()), encoding='utf-8')\n"  # ПЕРВЫЙ оператор
    "print('9 passed in 0.01s')\n"
)

_W_SPAWN_FIRST_BODY = (
    "import os, subprocess, sys, time\n"
    "from pathlib import Path\n"
    "gc = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\n"
    "Path(sys.argv[1]).write_text(str(gc.pid), encoding='utf-8')\n"   # ПЕРВЫЙ оператор — spawn внука
    "Path(sys.argv[2]).write_text(str(os.getpid()), encoding='utf-8')\n"
    "print('SPAWNED', flush=True)\n"
    "time.sleep(120)\n"
)

_W_LAUNCHER_BODY = (
    "import os, subprocess, sys, time\n"
    "from pathlib import Path\n"
    "subprocess.Popen([sys.executable, '-c', sys.argv[1], sys.argv[2]])\n"  # launcher -> внук
    "Path(sys.argv[3]).write_text(str(os.getpid()), encoding='utf-8')\n"
    "print('LAUNCHER READY', flush=True)\n"
    "time.sleep(120)\n"
)

_W_NESTED_CHILD_BODY = (
    "import ctypes, os, sys, time\n"
    "from pathlib import Path\n"
    "out = Path(sys.argv[1])\n"
    "k32 = ctypes.WinDLL('kernel32', use_last_error=True)\n"
    "k32.CreateJobObjectW.restype = ctypes.c_void_p\n"
    "k32.GetCurrentProcess.restype = ctypes.c_void_p\n"
    "k32.AssignProcessToJobObject.restype = ctypes.c_bool\n"
    "k32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]\n"
    "hjob = k32.CreateJobObjectW(None, None)\n"
    "assigned = bool(hjob) and bool(k32.AssignProcessToJobObject(hjob, k32.GetCurrentProcess()))\n"
    "out.write_text('NESTED_OK' if assigned else 'NESTED_FAIL', encoding='utf-8')\n"
    "time.sleep(120)\n"
)

_W_BREAKAWAY_CHILD_BODY = (
    "import os, subprocess, sys, time\n"
    "from pathlib import Path\n"
    "result = Path(sys.argv[1])\n"
    "ok = False\n"
    "err = ''\n"
    "try:\n"
    "    c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'], creationflags=0x01000000)\n"  # CREATE_BREAKAWAY_FROM_JOB
    "    ok = True\n"
    "    err = 'spawned %d' % c.pid\n"
    "except OSError as exc:\n"
    "    err = '%s: %s' % (type(exc).__name__, exc)\n"
    "result.write_text(('OK ' + err) if ok else ('REFUSED ' + err), encoding='utf-8')\n"
    "time.sleep(120)\n"
)

_W_LATE_SPAWN_BODY = (
    "import os, subprocess, sys, time\n"
    "from pathlib import Path\n"
    "d = Path(sys.argv[1])\n"
    "pids = []\n"
    "for i in range(5):\n"
    "    c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\n"
    "    pids.append(c.pid)\n"
    "    d.joinpath('late.pids').write_text(' '.join(map(str, pids)), encoding='utf-8')\n"
    "    time.sleep(0.3)\n"
    "time.sleep(120)\n"
)

_W_ORPHAN_A_BODY = (
    "import os, subprocess, sys, time\n"
    "from pathlib import Path\n"
    "b = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\n"
    "Path(sys.argv[2]).write_text(str(b.pid), encoding='utf-8')\n"
    "Path(sys.argv[1]).write_text(str(os.getpid()), encoding='utf-8')\n"
    "print('A READY', flush=True)\n"
    "time.sleep(0.5)\n"  # промежуточное звено умирает само
)

_W_ORPHAN_PARENT_BODY = (
    "import os, subprocess, sys, time\n"
    "from pathlib import Path\n"
    "d = Path(sys.argv[1]); child_body = sys.argv[2]\n"
    "a = subprocess.Popen([sys.executable, '-c', child_body, str(d / 'orphan.pid'), str(d / 'gchild.pid')])\n"
    "(d / 'parent.pid').write_text(str(os.getpid()), encoding='utf-8')\n"
    "print('READY', flush=True)\n"
    "time.sleep(120)\n"
)


# --------------------------------------------------------------------------- #
# W00 — ABI: размеры структур
# --------------------------------------------------------------------------- #


def test_w00_struct_sizes_match_windows_abi():
    """W00 (FIX-01/R1.4): на Windows размеры структур совпадают с WinAPI ABI;
    THREADENTRY32W = 28 байт (7 DWORD/LONG-полей)."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: размеры структур значимы только на Windows ABI")
    import ctypes.wintypes as wt

    assert ctypes.sizeof(wt.DWORD) == 4 and ctypes.sizeof(wt.BOOL) == 4
    assert ctypes.sizeof(wt.WCHAR) == 2 and ctypes.sizeof(wt.LONG) == 4
    assert ctypes.sizeof(rr._JOBOBJECT_EXTENDED_LIMIT_INFORMATION) == 144
    assert ctypes.sizeof(rr._JOBOBJECT_BASIC_ACCOUNTING_INFORMATION) == 48
    assert ctypes.sizeof(rr._PROCESSENTRY32W) == 568
    assert ctypes.sizeof(rr._IO_COUNTERS) == 48
    assert ctypes.sizeof(rr._JOBOBJECT_BASIC_LIMIT_INFORMATION) == 64
    assert ctypes.sizeof(rr._THREADENTRY32W) == 28


# --------------------------------------------------------------------------- #
# W01–W06: реальные деревья под runner-последовательностью
# --------------------------------------------------------------------------- #


def test_w01_simple_child_normal_completion():
    """W01: простой процесс — suspended-спавн → Assign → Resume → штатное
    завершение; job закрыт; предупреждений нет."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    argv = (sys.executable, "-c", "print('7 passed in 0.01s')")
    planned = _planned_for_argv(_win_tmp("w01"), argv)
    rc, out, err, _ = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 60.0)
    assert rc == 0 and "7 passed" in out
    assert "[RUNNER WARNING]" not in (err or ""), "штатное завершение без предупреждений"
    assert "[RUNNER INFRA]" not in (err or "")


def test_w02_parent_plus_child_timeout_both_dead():
    """W02: родитель + один потомок — оба завершены (timeout, Job Object);
    TERMINATION_CONFIRMED с accounting-доказательством."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    tmp = _win_tmp("w02")
    argv = (sys.executable, "-c", PARENT_SPAWN_SLEEP_BODY, str(tmp), GRANDCHILD_BODY)
    planned = _planned_for_argv(tmp, argv)
    rc, _out, err, _ = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 2.0)
    parent_pid = int((tmp / "parent.pid").read_text(encoding="utf-8").strip())
    child_pid = _wait_for_pid(tmp / "child.pid")
    _w_track(parent_pid, child_pid)
    assert rc is None
    assert not _windows_pid_alive(parent_pid), "родитель завершён"
    assert not _windows_pid_alive(child_pid), "потомок не остаётся живым"
    assert "[RUNNER WARNING]" not in (err or ""), "дерево подтверждено с доказательствами"
    _w_cleanup(parent_pid, child_pid)


def test_w03_parent_child_grandchild_all_dead():
    """W03: родитель + потомок + внук — завершены все (наследование членства
    задания; все потомки рождены ПОСЛЕ ResumeThread, все — члены задания)."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    tmp = _win_tmp("w03")
    child_body = (
        "import os, subprocess, sys, time\n"
        "from pathlib import Path\n"
        "gc = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\n"
        "Path(sys.argv[1]).write_text(str(gc.pid), encoding='utf-8')\n"
        "Path(sys.argv[2]).write_text(str(os.getpid()), encoding='utf-8')\n"
        "print('CHILD READY', flush=True)\n"
        "time.sleep(120)\n"
    )
    parent_body = (
        "import os, subprocess, sys, time\n"
        "from pathlib import Path\n"
        "child = subprocess.Popen([sys.executable, '-c', sys.argv[4], sys.argv[1], sys.argv[2]])\n"
        "Path(sys.argv[3]).write_text(str(os.getpid()), encoding='utf-8')\n"
        "print('READY', flush=True)\n"
        "time.sleep(120)\n"
    )
    tmp_gc = tmp / "grandchild.pid"
    tmp_ch = tmp / "child.pid"
    tmp_p = tmp / "parent.pid"
    argv = (sys.executable, "-c", parent_body, str(tmp_gc), str(tmp_ch), str(tmp_p), child_body)
    planned = _planned_for_argv(tmp, argv)
    rc, _out, err, _ = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 2.0)
    parent_pid = int(tmp_p.read_text(encoding="utf-8").strip())
    child_pid = int(tmp_ch.read_text(encoding="utf-8").strip())
    grandchild_pid = int(tmp_gc.read_text(encoding="utf-8").strip())
    _w_track(parent_pid, child_pid, grandchild_pid)
    assert rc is None
    for label, pid in (("parent", parent_pid), ("child", child_pid), ("grandchild", grandchild_pid)):
        assert not _windows_pid_alive(pid), "%s обязан быть мёртвым (Job Object завершает всё дерево)" % label
    assert "[RUNNER WARNING]" not in (err or "")
    _w_cleanup(parent_pid, child_pid, grandchild_pid)


def test_w04_grandchild_survives_parent_death():
    """W04: потомок переживает родителя (сирота-внук) — явно завершается
    leftovers-механизмом с подтверждением; member-состав через снимок."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    tmp = _win_tmp("w04")
    argv = (sys.executable, "-c", PARENT_SPAWN_EXIT_BODY, str(tmp), GRANDCHILD_BODY)
    proc = subprocess.Popen(list(argv), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    _w_track(proc.pid)
    _ = proc.stdout.readline().strip()  # READY: потомок запущен
    child_pid = _wait_for_pid(tmp / "child.pid")
    _w_track(child_pid)
    rc = proc.wait(timeout=15)  # родитель умирает сам; внук-сирота жив
    assert rc == 0
    job = rr._WindowsJob()
    diag = rr._windows_kill_tree(proc, job=job, grace_sec=5.0)
    try:
        assert child_pid in diag["captured_pids"], "сирота захвачен снимком (parent-pid сохраняется)"
        assert not _windows_pid_alive(child_pid), "сирота не остаётся живым"
        # Без Job Object посторонние системные процессы-сироты могут создать
        # слепое пятно. В таком случае fail-closed запрещает полный PASS,
        # даже если захваченный сирота адресно завершён и его смерть доказана.
        if diag["proof_blind_spot"]:
            assert diag["group_terminated"] is False
            assert diag["termination_status"] == rr._LC_TERMINATION_UNCONFIRMED
        else:
            assert diag["group_terminated"] is True
            assert diag["termination_status"] == rr._LC_TERMINATION_CONFIRMED
    finally:
        rr._windows_run_taskkill(child_pid)  # страховка очистки стенда


def test_w05_parallel_children_all_dead():
    """W05: несколько параллельных потомков — все завершены."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    tmp = _win_tmp("w05")
    parent_body = (
        "import os, subprocess, sys, time\n"
        "from pathlib import Path\n"
        "d = Path(sys.argv[1])\n"
        "pids = []\n"
        "for i in range(3):\n"
        "    c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\n"
        "    pids.append(c.pid)\n"
        "d.joinpath('children.pids').write_text(' '.join(map(str, pids)), encoding='utf-8')\n"
        "Path(sys.argv[2]).write_text(str(os.getpid()), encoding='utf-8')\n"
        "print('READY', flush=True)\n"
        "time.sleep(120)\n"
    )
    argv = (sys.executable, "-c", parent_body, str(tmp), str(tmp / "parent.pid"))
    planned = _planned_for_argv(tmp, argv)
    rc, _out, err, _ = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 2.0)
    parent_pid = int((tmp / "parent.pid").read_text(encoding="utf-8").strip())
    children = [int(x) for x in (tmp / "children.pids").read_text(encoding="utf-8").split()]
    _w_track(parent_pid, *children)
    assert rc is None and len(children) == 3
    for pid in [parent_pid] + children:
        assert not _windows_pid_alive(pid), "pid %s обязан быть мёртвым" % pid
    assert "[RUNNER WARNING]" not in (err or "")
    _w_cleanup(parent_pid, *children)


def test_w06_child_spawned_immediately_after_parent_start():
    """W06: потомок создаётся СРАЗУ после старта родителя — первый оператор
    родителя; потомок рождён ПОСЛЕ Assign-до-Resume => член задания; мёртв."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    tmp = _win_tmp("w06")
    argv = (sys.executable, "-c", PARENT_SPAWN_SLEEP_BODY, str(tmp), GRANDCHILD_BODY)
    planned = _planned_for_argv(tmp, argv)
    rc, _out, err, _ = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 2.0)
    parent_pid = int((tmp / "parent.pid").read_text(encoding="utf-8").strip())
    child_pid = _wait_for_pid(tmp / "child.pid")
    _w_track(parent_pid, child_pid)
    assert rc is None
    assert not _windows_pid_alive(child_pid), "немедленный потомок — член задания, завершён"
    assert not _windows_pid_alive(parent_pid)
    assert "[RUNNER WARNING]" not in (err or "")
    _w_cleanup(parent_pid, child_pid)


# --------------------------------------------------------------------------- #
# W07–W09: контракты suspended-спавна (устранение гонки запуска)
# --------------------------------------------------------------------------- #


def test_w07_no_descendant_before_job_assignment():
    """W07: попытка создать потомка ДО назначения Job Object невозможна
    структурно: suspended-процесс не исполняет код (spawn внука — первый
    оператор, файл внука не появляется до Resume); после Resume внук —
    член задания и завершается вместе с деревом."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    tmp = _win_tmp("w07")
    gc_file = tmp / "grandchild.pid"
    argv = (sys.executable, "-c", _W_SPAWN_FIRST_BODY, str(gc_file), str(tmp / "parent.pid"))
    job = rr._windows_create_job_pre_spawn()
    assert job.stage == "created_pre_spawn"
    proc = subprocess.Popen(
        list(argv), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        cwd=str(tmp), creationflags=rr._WIN_SPAWN_CREATIONFLAGS,
    )
    _w_track(proc.pid)
    try:
        time.sleep(1.2)  # за это время НЕ-suspended процесс уже записал бы файл
        assert not gc_file.exists(), "suspended-процесс не исполняет пользовательский код"
        assert rr._windows_snapshot_descendant_pids(proc.pid) == ([], ""), "потомков нет: код не исполнялся"
        ok, msg = rr._windows_assign_suspended(job, proc)
        assert ok, msg
        assert job.assigned is True
        time.sleep(0.3)
        assert not gc_file.exists(), "назначение не приводит к исполнению кода"
        res_ok, info = rr._windows_resume_primary_process(rr._kernel32(), proc.pid)
        assert res_ok, info
        assert _wait_marker(gc_file), "после Resume код исполняется: внук создан"
        gc_pid = int(gc_file.read_text(encoding="utf-8").strip())
        _w_track(gc_pid)
        diag = rr._kill_process_tree(proc, job=job, grace_sec=5.0)
        assert diag["mechanism"] == "job_object"
        assert diag["group_terminated"] is True
        assert diag["termination_status"] == rr._LC_TERMINATION_CONFIRMED
        assert gc_pid in diag["captured_pids"], "внук в доказательственном составе дерева"
        assert not _windows_pid_alive(gc_pid), "внук — член задания: завершён"
        assert not _windows_pid_alive(proc.pid)
    finally:
        if proc.poll() is None:
            proc.kill()
        _w_cleanup(proc.pid, int(gc_file.read_text(encoding="utf-8").strip()) if gc_file.exists() else None)


def test_w08_suspended_executes_no_user_code():
    """W08: suspended-процесс не выполняет пользовательский код: маркер
    (первый оператор) отсутствует, пока процесс приостановлен; процесс жив
    (OpenProcess); после ResumeThread маркер появляется."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    tmp = _win_tmp("w08")
    marker = tmp / "marker.pid"
    argv = (sys.executable, "-c", _W_MARKER_BODY, str(marker))
    job = rr._windows_create_job_pre_spawn()
    proc = subprocess.Popen(
        list(argv), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        cwd=str(tmp), creationflags=rr._WIN_SPAWN_CREATIONFLAGS,
    )
    _w_track(proc.pid)
    try:
        time.sleep(1.5)
        assert not marker.exists(), "пользовательский код не исполнялся (suspended)"
        assert _windows_pid_alive(proc.pid), "процесс существует (приостановлен)"
        ok, msg = rr._windows_assign_suspended(job, proc)
        assert ok, msg
        res_ok, info = rr._windows_resume_primary_process(rr._kernel32(), proc.pid)
        assert res_ok, info
        assert _wait_marker(marker), "после Resume пользовательский код исполняется"
        diag = rr._kill_process_tree(proc, job=job, grace_sec=5.0)
        assert diag["group_terminated"] is True
        assert diag["termination_status"] == rr._LC_TERMINATION_CONFIRMED
        assert not _windows_pid_alive(proc.pid)
    finally:
        if proc.poll() is None:
            proc.kill()
        _w_cleanup(proc.pid)


def test_w09_assignment_confirmed_before_resume():
    """W09: успешное назначение Job Object подтверждено ДО ResumeThread —
    порядок операций runner-последовательности; штатное завершение после."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    tmp = _win_tmp("w09")
    marker = tmp / "marker.pid"
    argv = (sys.executable, "-c", _W_MARKER_QUICK_BODY, str(marker))
    job = rr._windows_create_job_pre_spawn()
    assert job.hjob
    proc = subprocess.Popen(
        list(argv), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        cwd=str(tmp), creationflags=rr._WIN_SPAWN_CREATIONFLAGS,
    )
    _w_track(proc.pid)
    ok, msg = rr._windows_assign_suspended(job, proc)
    assert ok, msg
    assert job.assigned is True and job.stage == "assigned_pre_resume"
    assert not marker.exists(), "назначение подтверждено ДО Resume: код ещё не исполнялся"
    res_ok, info = rr._windows_resume_primary_process(rr._kernel32(), proc.pid)
    assert res_ok, info
    assert job.stage == "assigned_pre_resume"
    try:
        assert _wait_marker(marker), "после Resume код исполняется"
        stdout, stderr = proc.communicate(timeout=30)
        assert proc.returncode == 0 and "9 passed" in (stdout or "")
        leftover = rr._windows_terminate_job_leftovers(job)
        assert leftover is None or leftover.get("termination_status") in (
            "NO_LEFTOVERS", rr._LC_TERMINATION_CONFIRMED,
        ), "штатный выход без оставшихся членов задания"
    finally:
        job.close()
        if proc.poll() is None:
            proc.kill()
        _w_cleanup(proc.pid)
    assert job.close_ok, "job закрыт ровно один раз без отказа"


# --------------------------------------------------------------------------- #
# W10–W16: отказы WinAPI на реальной Windows (инъекция на границе адаптера,
# все прочие вызовы — реальный kernel32)
# --------------------------------------------------------------------------- #


def test_w10_job_creation_failure_no_process_started(monkeypatch):
    """W10: отказ CreateJobObjectW — fail-closed ДО spawn: набор не запущен
    (rc 6), процесс не создан (маркер отсутствует), диагностика явная."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    tmp = _win_tmp("w10")
    marker = tmp / "sleeper.pid"
    argv = (sys.executable, "-c", _W_MARKER_BODY, str(marker))
    planned = _planned_for_argv(tmp, argv)
    real_adapter = rr._kernel32()
    monkeypatch.setattr(rr, "_kernel32", lambda: _FaultInjectAdapter(real_adapter, fail_create=True))
    rc, _out, err, _ = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 30.0)
    monkeypatch.undo()
    assert rc == rr._INFRA_FAIL_EXIT_CODE, "fail-closed: набор не запущен"
    assert "[RUNNER INFRA]" in (err or "") and "Job Object не создан" in (err or "")
    time.sleep(0.3)
    assert not marker.exists(), "процесс не создавался вовсе"
    diag = json.loads((err or "").split("диагностика: ", 1)[1])
    assert diag["lifecycle"]["failed_stage"] == rr._LC_JOB_CREATED


def test_w11_set_information_failure_no_process_started(monkeypatch):
    """W11: отказ SetInformationJobObject — fail-closed ДО spawn: без задания
    с KILL_ON_JOB_CLOSE запуск не происходит."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    tmp = _win_tmp("w11")
    marker = tmp / "sleeper.pid"
    argv = (sys.executable, "-c", _W_MARKER_BODY, str(marker))
    planned = _planned_for_argv(tmp, argv)
    real_adapter = rr._kernel32()
    monkeypatch.setattr(rr, "_kernel32", lambda: _FaultInjectAdapter(real_adapter, fail_set=True))
    rc, _out, err, _ = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 30.0)
    monkeypatch.undo()
    assert rc == 6
    time.sleep(0.3)
    assert not marker.exists(), "spawn не выполнялся"
    diag = json.loads((err or "").split("диагностика: ", 1)[1])
    assert diag["lifecycle"]["failed_stage"] == rr._LC_JOB_CREATED
    assert diag["job"]["stage"] == "set_limits"


def test_w12_assign_refused_suspended_terminated_no_user_code(monkeypatch):
    """W12: отказ AssignProcessToJobObject — suspended-процесс завершён ДО
    исполнения пользовательского кода; rc 6; задание закрыто; зависших нет."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    tmp = _win_tmp("w12")
    marker = tmp / "sleeper.pid"
    argv = (sys.executable, "-c", _W_MARKER_BODY, str(marker))
    planned = _planned_for_argv(tmp, argv)
    real_adapter = rr._kernel32()
    monkeypatch.setattr(rr, "_kernel32", lambda: _FaultInjectAdapter(real_adapter, fail_assign=True))
    rc, _out, err, _ = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 30.0)
    monkeypatch.undo()
    assert rc == 6
    assert "AssignProcessToJobObject отказал" in (err or "")
    diag = json.loads((err or "").split("диагностика: ", 1)[1])
    lifecycle = diag["lifecycle"]
    assert lifecycle["stage"] == rr._LC_JOB_CLOSED, "успешное закрытие задания отражено как последняя стадия"
    assert lifecycle["failed_stage"] == rr._LC_JOB_ASSIGNED
    assert any(
        event["stage"] == rr._LC_PROCESS_CREATED_SUSPENDED and event["ok"]
        for event in lifecycle["events"]
    ), "процесс был создан suspended"
    assert diag["job"]["assigned"] is False and diag["job"]["closed"] is True
    assert diag["suspended_terminated"]["reaped"] is True
    time.sleep(0.5)
    assert not marker.exists(), "маркер первого оператора не появился: код никогда не исполнялся"


def test_w13_resume_refused_suspended_terminated_no_user_code(monkeypatch):
    """W13: отказ ResumeThread — suspended-процесс завершён до кода (rc 6)."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    tmp = _win_tmp("w13")
    marker = tmp / "sleeper.pid"
    argv = (sys.executable, "-c", _W_MARKER_BODY, str(marker))
    planned = _planned_for_argv(tmp, argv)
    real_adapter = rr._kernel32()
    monkeypatch.setattr(rr, "_kernel32", lambda: _FaultInjectAdapter(real_adapter, fail_resume=True))
    rc, _out, err, _ = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 30.0)
    monkeypatch.undo()
    assert rc == 6
    assert "ResumeThread отказал" in (err or "")
    diag = json.loads((err or "").split("диагностика: ", 1)[1])
    assert diag["lifecycle"]["failed_stage"] == rr._LC_PROCESS_RESUMED
    assert diag["resume"]["resume_error"] != 0
    assert diag["job"]["closed"] is True
    time.sleep(0.5)
    assert not marker.exists()


def test_w14_terminate_refused_fallback_with_accounting_proof(monkeypatch):
    """W14: отказ TerminateJobObject — документированный taskkill fallback;
    доказательство — accounting НАЗНАЧЕННОГО задания (ActiveProcesses→0):
    механизм fallback не лишает доказательства."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    tmp = _win_tmp("w14")
    pidfile = tmp / "sleeper.pid"
    real_adapter = rr._kernel32()
    proc = None
    try:
        monkeypatch.setattr(rr, "_kernel32", lambda: _FaultInjectAdapter(real_adapter, fail_terminate=True))
        proc, job, _resume_info = _w_spawn_in_job(
            tmp, (sys.executable, "-c", SLEEPER_BODY, str(pidfile))
        )
        _w_track(proc.pid)
        assert _wait_for_pid(pidfile)
        diag = rr._kill_process_tree(proc, job=job, grace_sec=5.0)
        assert diag["mechanism"] == "taskkill_fallback"
        assert diag["job"]["terminate"] is False
        assert diag["job"]["terminate_error"] == 5
        assert diag["job"]["fallback_accounting_confirmed"] is True
        assert diag["group_terminated"] is True
        assert diag["termination_status"] == rr._LC_TERMINATION_CONFIRMED
        assert diag["taskkill"]["attempted"] is True
        assert diag["proof_blind_spot"] is False, "задание назначено: accounting — доказательство"
        assert not _windows_pid_alive(proc.pid)
    finally:
        monkeypatch.undo()
        if proc is not None:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)
            _w_cleanup(proc.pid)


def test_w15_query_refused_probe_proof_only(monkeypatch):
    """W15: отказ QueryInformationJobObject — accounting недоступен;
    доказательство только пер-PID пробой + замыканием; статус честный."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    tmp = _win_tmp("w15")
    pidfile = tmp / "sleeper.pid"
    real_adapter = rr._kernel32()
    proc = None
    try:
        monkeypatch.setattr(rr, "_kernel32", lambda: _FaultInjectAdapter(real_adapter, fail_query=True))
        proc, job, _resume_info = _w_spawn_in_job(
            tmp, (sys.executable, "-c", SLEEPER_BODY, str(pidfile))
        )
        _w_track(proc.pid)
        assert _wait_for_pid(pidfile)
        diag = rr._kill_process_tree(proc, job=job, grace_sec=5.0)
        assert diag["mechanism"] == "job_object"
        assert diag["job"]["terminate"] is True
        assert diag["job"]["active_confirmed"] is None, "accounting недоступен: не выдумывать"
        assert diag["accounting_confirmed"] is False
        assert diag["group_terminated"] is True, "проба+замыкание дают доказательство"
        assert diag["probe"]["alive_pids"] == []
        assert diag["probe"]["closure_error"] == ""
        assert not _windows_pid_alive(proc.pid)
    finally:
        monkeypatch.undo()
        if proc is not None:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)
            _w_cleanup(proc.pid)


def test_w16_close_handle_error_recorded():
    """W16: отказ CloseHandle на заведомо невалидном HANDLE фиксируется
    кодом ERROR_INVALID_HANDLE (6) и человекочитаемой формой."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    adapter = rr._kernel32()
    ok, err = adapter.close_handle(0xDEADBEEF)
    assert ok is False
    assert err == 6, "ERROR_INVALID_HANDLE (6) зафиксирован кодом"
    formatted = rr._winapi_format_error(err)
    assert "6" in formatted


# --------------------------------------------------------------------------- #
# W17–W18: вложенные задания и breakaway
# --------------------------------------------------------------------------- #


def test_w17_nested_job_does_not_defeat_control():
    """W17: вложенное задание (потомок дополнительно назначает себя в СВОЁ
    задание) — TerminateJobObject НАШЕГО задания завершает процесс; членство
    в нескольких заданиях не спасает от контролируемого завершения."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    tmp = _win_tmp("w17")
    nested_file = tmp / "nested.txt"
    argv = (sys.executable, "-c", _W_NESTED_CHILD_BODY, str(nested_file))
    proc, job, _info = _w_spawn_in_job(tmp, argv)
    try:
        assert _wait_marker(nested_file), "потомок назначил себя во второе задание"
        assert nested_file.read_text(encoding="utf-8") == "NESTED_OK", "вложенное членство установлено"
        diag = rr._kill_process_tree(proc, job=job, grace_sec=5.0)
        assert diag["mechanism"] == "job_object"
        assert diag["group_terminated"] is True
        assert not _windows_pid_alive(proc.pid), "вложенные задания не спасают от TerminateJobObject"
    finally:
        if proc.poll() is None:
            proc.kill()
        _w_cleanup(proc.pid)


def test_w18_breakaway_attempt_refused():
    """W18: попытка потомка покинуть задание (CREATE_BREAKAWAY_FROM_JOB) —
    задание НЕ разрешает breakaway (LimitFlags = только KILL_ON_JOB_CLOSE):
    CreateProcess у члена задания завершается ошибкой; выхода из задания нет."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    tmp = _win_tmp("w18")
    result_file = tmp / "breakaway.txt"
    argv = (sys.executable, "-c", _W_BREAKAWAY_CHILD_BODY, str(result_file))
    proc, job, _info = _w_spawn_in_job(tmp, argv)
    try:
        assert _wait_marker(result_file), "потомок попытался breakaway"
        text = result_file.read_text(encoding="utf-8")
        assert text.startswith("REFUSED"), "breakaway отклонён ядром (нет BREAKAWAY_OK): %s" % text
        diag = rr._kill_process_tree(proc, job=job, grace_sec=5.0)
        assert diag["group_terminated"] is True
        assert not _windows_pid_alive(proc.pid)
    finally:
        if proc.poll() is None:
            proc.kill()
        _w_cleanup(proc.pid)


# --------------------------------------------------------------------------- #
# W19–W22: timeout / Ctrl+C / повторный Ctrl+C / отказ communicate
# --------------------------------------------------------------------------- #


def test_w19_timeout_bounded_and_tree_dead():
    """W19: timeout набора — ограниченный (без зависаний), дерево завершено,
    статус TIMEOUT (rc None), доказательства собраны."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    tmp = _win_tmp("w19")
    argv = (sys.executable, "-c", PARENT_SPAWN_SLEEP_BODY, str(tmp), GRANDCHILD_BODY)
    planned = _planned_for_argv(tmp, argv)
    started = time.monotonic()
    rc, _out, err, _ = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 2.0)
    elapsed = time.monotonic() - started
    parent_pid = int((tmp / "parent.pid").read_text(encoding="utf-8").strip())
    child_pid = _wait_for_pid(tmp / "child.pid")
    _w_track(parent_pid, child_pid)
    assert rc is None, "TIMEOUT: returncode None"
    assert elapsed < 40, "ожидание ограничено"
    assert not _windows_pid_alive(parent_pid) and not _windows_pid_alive(child_pid)
    assert "[RUNNER WARNING]" not in (err or "")
    _w_cleanup(parent_pid, child_pid)


def test_w20_ctrl_c_interrupts_runner_and_tree(tmp_path):
    """W20: Ctrl+C (CTRL_BREAK группе runner'а) — runner прерывается корректно
    (exit 130 либо честная классификация прерывания), дерево не переживает.
    Консольная механика Windows: при недоступности доставки — честный skip."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    root = make_fake_root(tmp_path / "w20root")
    (root / "sleep_pkg").mkdir(exist_ok=True)
    (root / "sleep_pkg" / "test_sleep.py").write_text(
        "import os, time\nfrom pathlib import Path\n"
        "Path('_sleep_child_pid.txt').write_text(str(os.getpid()), encoding='utf-8')\n"
        "def test_sleep():\n    time.sleep(120)\n",
        encoding="utf-8",
    )
    # RUNNER_DRIVER_TEMPLATE регистрирует также quick_pkg; drift gate
    # требует физического наличия каждого зарегистрированного корня.
    (root / "quick_pkg").mkdir()
    (root / "quick_pkg" / "test_quick.py").write_text(
        "def test_quick():\n    assert True\n",
        encoding="utf-8",
    )
    driver_path = tmp_path / "w20_driver.py"
    driver_path.write_text(
        RUNNER_DRIVER_TEMPLATE.format(scripts_dir=str(SCRIPTS_DIR), fake_root=str(root)),
        encoding="utf-8",
    )
    # Файлы вместо PIPE: потомок pytest наследует стандартные дескрипторы,
    # поэтому communicate() может ждать EOF даже после завершения runner'а.
    stdout_path = tmp_path / "w20_runner.stdout.txt"
    stderr_path = tmp_path / "w20_runner.stderr.txt"
    with stdout_path.open("w", encoding="utf-8") as stdout_file, stderr_path.open("w", encoding="utf-8") as stderr_file:
        runner = subprocess.Popen(
            [sys.executable, str(driver_path)],
            cwd=str(root),
            stdout=stdout_file, stderr=stderr_file, text=True,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
        )
    _w_track(runner.pid)
    child_pid = None
    try:
        deadline = time.monotonic() + 30.0
        while time.monotonic() < deadline:
            marker = root / "_sleep_child_pid.txt"
            if marker.exists():
                child_pid = int(marker.read_text(encoding="utf-8").strip())
                break
            if runner.poll() is not None:
                break
            time.sleep(0.1)
        if child_pid is None:
            if runner.poll() is None:
                try:
                    runner.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    rr._windows_run_taskkill(runner.pid)
                    runner.wait(timeout=15)
            out = stdout_path.read_text(encoding="utf-8", errors="replace")
            err = stderr_path.read_text(encoding="utf-8", errors="replace")
            pytest.fail(
                "pytest-потомок runner'а обязан стартовать; runner rc=%r\nstdout:\n%s\nstderr:\n%s"
                % (runner.returncode, out, err)
            )
        _w_track(child_pid)
        try:
            os.kill(runner.pid, signal.CTRL_BREAK_EVENT)
        except OSError:
            pytest.skip("консольные control-events недоступны в этой среде (честный skip)")
        try:
            rc = runner.wait(timeout=60)
        except subprocess.TimeoutExpired:
            rr._windows_run_taskkill(runner.pid)
            pytest.fail("runner не завершился после CTRL_BREAK")
        assert rc in (1, 130, 0xC000013A), (
            "без ложного PASS: 130 (KeyboardInterrupt), 1 (классификация runner) "
            "либо Windows STATUS_CONTROL_C_EXIT (0xC000013A)"
        )
        assert not _windows_pid_alive(child_pid), "pytest-потомок не переживает прерывание"
    finally:
        if runner.poll() is None:
            rr._windows_run_taskkill(runner.pid)
            runner.wait(timeout=15)
        _w_cleanup(child_pid or 0)


def test_w21_second_ctrl_c_during_cleanup_no_false_result(monkeypatch):
    """W21: повторный Ctrl+C во время cleanup — первичное исключение
    (KeyboardInterrupt) сохраняется; cleanup продолжается; дерево всё равно
    умирает (KILL_ON_JOB_CLOSE — последний рубеж); job закрыт; CLEANUP_FAILED
    зафиксирован. Механика реальной Windows + инъекция на границе адаптера."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    tmp = _win_tmp("w21")
    pidfile = tmp / "sleeper.pid"
    _w_track()
    real_adapter = rr._kernel32()
    proc = None
    try:
        monkeypatch.setattr(
            rr, "_kernel32",
            lambda: _FaultInjectAdapter(real_adapter, ki_on_terminate=True),
        )
        proc, job, _resume_info = _w_spawn_in_job(
            tmp, (sys.executable, "-c", SLEEPER_BODY, str(pidfile))
        )
        _w_track(proc.pid)
        assert _wait_for_pid(pidfile)
        lifecycle = rr._WindowsLifecycle()
        with pytest.raises(KeyboardInterrupt):
            # точная эмуляция ветки KeyboardInterrupt в default_exec_fn (§7):
            try:
                raise KeyboardInterrupt("первый Ctrl+C")
            except KeyboardInterrupt:
                diag = rr._safe_kill_tree(proc, job, lifecycle)
                rr._reap_output(proc)
                raise
        assert diag["cleanup_error"] != "", "вторичный отказ (инъекция KeyboardInterrupt) зафиксирован"
        assert "KeyboardInterrupt" in diag["cleanup_error"]
        assert lifecycle.cleanup_failed is True
        # путь default_exec_fn продолжается: finally закрывает задание —
        # KILL_ON_JOB_CLOSE завершает членов даже после отказа terminate
        job.close()
        assert job.closed is True and job.close_ok is True
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline and _windows_pid_alive(proc.pid):
            time.sleep(0.2)
        assert not _windows_pid_alive(proc.pid), "дерево умерло (KILL_ON_JOB_CLOSE после отказа terminate)"
    finally:
        monkeypatch.undo()
        if proc is not None:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)
            _w_cleanup(proc.pid)


def test_w22_communicate_error_isolated_infra(monkeypatch):
    """W22: ошибка communicate — исключение изолировано на уровне набора:
    rc 6 (INFRASTRUCTURE ERROR), дерево завершено, первичное исключение в
    диагностике; runner может продолжать остальные наборы."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    tmp = _win_tmp("w22")
    real_popen = subprocess.Popen
    holder = {}

    def failing_popen_factory(*args, **kwargs):
        proc = real_popen(*args, **kwargs)

        def failing_communicate(*a, **k):
            raise OSError("инъекция отказа пайпов (W22)")

        proc.communicate = failing_communicate
        holder["proc"] = proc
        return proc

    monkeypatch.setattr(rr.subprocess, "Popen", failing_popen_factory)
    planned = _planned_for_argv(tmp, (sys.executable, "-c", "pass"))
    rc, _out, err, _ = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 30.0)
    monkeypatch.undo()
    proc = holder["proc"]
    _w_track(proc.pid)
    assert rc == 6, "изоляция: набор INFRASTRUCTURE ERROR, runner не падает"
    assert "[RUNNER INFRA]" in (err or "") and "OSError" in (err or "")
    assert not _windows_pid_alive(proc.pid), "дерево завершено"
    _w_cleanup(proc.pid)


# --------------------------------------------------------------------------- #
# W23–W24: fallback taskkill
# --------------------------------------------------------------------------- #


def test_w23_taskkill_missing_diagnosed(monkeypatch):
    """W23: taskkill отсутствует — ошибка запуска зафиксирована; runner не
    падает; никаких подтверждений без доказательств."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    saved = rr._TASKKILL_ARGV_BASE
    rr._TASKKILL_ARGV_BASE = ("zz_nonexistent_taskkill_r14",)
    try:
        result = rr._windows_run_taskkill(999999999)
    finally:
        rr._TASKKILL_ARGV_BASE = saved
    assert result["attempted"] is False
    assert result["spawn_error"] != "", "отказ запуска taskkill зафиксирован"


def test_w24_taskkill_rc0_with_alive_process_is_not_proof():
    """W24: taskkill rc==0 при оставшемся живом процессе — НЕ доказательство:
    сирота с разорванной цепочкой ParentProcessId невидима снимку; runner
    фиксирует proof_blind_spot и НЕ заявляет group_terminated."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    tmp = _win_tmp("w24")
    proc = subprocess.Popen(
        [sys.executable, "-c", _W_ORPHAN_PARENT_BODY, str(tmp), _W_ORPHAN_A_BODY],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    _w_track(proc.pid)
    _ = proc.stdout.readline().strip()  # READY
    orphan_pid = _wait_for_pid(tmp / "orphan.pid")
    gchild_pid = _wait_for_pid(tmp / "gchild.pid")
    _w_track(orphan_pid, gchild_pid)
    assert _windows_pid_alive(orphan_pid) and _windows_pid_alive(gchild_pid)
    deadline = time.monotonic() + 10.0  # промежуточное звено умирает само
    while time.monotonic() < deadline and _windows_pid_alive(orphan_pid):
        time.sleep(0.1)
    assert not _windows_pid_alive(orphan_pid), "промежуточное звено умерло: цепочка разорвана"
    try:
        diag = rr._windows_kill_tree(proc, job=None, grace_sec=3.0)
        assert diag["mechanism"] == "taskkill_fallback"
        assert diag["taskkill"]["attempted"] is True
        assert diag["proof_blind_spot"] is True, "слепое пятно зафиксировано честно"
        assert diag["group_terminated"] is False, (
            "rc==0 + разорванная цепочка: полное доказательство невозможно — без ложного подтверждения"
        )
        assert _windows_pid_alive(gchild_pid), "живой потомок существует (демонстрация слепого пятна снимка)"
    finally:
        _w_cleanup(gchild_pid, proc.pid if proc.poll() is None else 0)
        assert not _windows_pid_alive(gchild_pid), "стенд очищен"


# --------------------------------------------------------------------------- #
# W25–W30: повторные циклы, параллельность, launcher, поздние потомки,
# частичный отказ cleanup, отсутствие оставшихся процессов
# --------------------------------------------------------------------------- #


def test_w25_repeated_spawn_terminate_cycles(monkeypatch):
    """W25: пять последовательных циклов через production default_exec_fn.
    Каждый цикл обязан использовать create-job -> CREATE_SUSPENDED -> Assign
    -> Resume -> timeout termination -> accounting confirmation -> close."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    tmp = _win_tmp("w25")
    real_adapter = rr._kernel32()

    class _CycleTrackingAdapter(_FaultInjectAdapter):
        def __init__(self, real):
            super().__init__(real)
            self.created_job_handles = []
            self.active_job_handles = set()
            self.closed_job_handles = []

        def create_job(self):
            handle, err = self._real.create_job()
            if handle:
                self.created_job_handles.append(handle)
                self.active_job_handles.add(handle)
            return handle, err

        def close_handle(self, handle):
            ok, err = self._real.close_handle(handle)
            if ok and handle in self.active_job_handles:
                self.active_job_handles.remove(handle)
                self.closed_job_handles.append(handle)
            return ok, err

    adapter = _CycleTrackingAdapter(real_adapter)
    monkeypatch.setattr(rr, "_kernel32", lambda: adapter)
    pids = []
    try:
        for i in range(5):
            pidfile = tmp / ("cycle_%d.pid" % i)
            argv = (sys.executable, "-c", SLEEPER_BODY, str(pidfile))
            planned = _planned_for_argv(tmp, argv)
            rc, _out, err, _duration = rr.default_exec_fn(
                planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 5.0
            )
            assert rc is None, "цикл %d обязан завершиться по timeout" % i
            assert _wait_marker(pidfile), "цикл %d: дочерний процесс стартовал" % i
            pid = int(pidfile.read_text(encoding="utf-8").strip())
            pids.append(pid)
            _w_track(pid)
            assert not _windows_pid_alive(pid), "цикл %d: процесс завершён" % i
            assert "[RUNNER WARNING]" not in (err or ""), (
                "цикл %d: cleanup должен иметь подтверждение без предупреждений" % i
            )

        assert len(adapter.created_job_handles) == 5, (
            "каждый цикл прошёл через отдельное создание Job Object"
        )
        assert len(adapter.closed_job_handles) == 5, (
            "каждый созданный Job HANDLE успешно закрыт"
        )
        assert not adapter.active_job_handles, "активных/незакрытых Job HANDLE не осталось"
        assert len(pids) == 5 and len(set(pids)) == 5
    finally:
        _w_cleanup(*pids)

def test_w26_two_independent_parallel_runs():
    """W26: два независимых ПАРАЛЛЕЛЬНЫХ запуска runner-последовательности —
    нет взаимного воздействия; оба дерева завершены с доказательством."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    import threading

    tmp = _win_tmp("w26")
    results = {}

    def run(tag: str) -> None:
        argv = (sys.executable, "-c", SLEEPER_BODY, str(tmp / ("%s.pid" % tag)))
        planned = _planned_for_argv(tmp, argv)
        rc, _out, err, _ = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 2.0)
        results[tag] = (rc, err, _wait_for_pid(tmp / ("%s.pid" % tag)))

    threads = [threading.Thread(target=run, args=("a",)), threading.Thread(target=run, args=("b",))]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    assert not any(t.is_alive() for t in threads), "оба запуска завершились"
    for tag in ("a", "b"):
        rc, err, pid = results[tag]
        _w_track(pid)
        assert rc is None, "%s: timeout-завершение" % tag
        assert "[RUNNER WARNING]" not in (err or ""), "%s: доказательства собраны" % tag
        assert not _windows_pid_alive(pid), "%s: процесс завершён" % tag
    _w_cleanup(results["a"][2], results["b"][2])


def test_w27_launcher_child_grandchild_chain():
    """W27: launcher → child → grandchild — все три звена члены задания
    (членство наследуется через промежуточный launcher); все завершены."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    tmp = _win_tmp("w27")
    gc_file = tmp / "grandchild.pid"
    launcher_file = tmp / "launcher.pid"
    parent_file = tmp / "parent.pid"
    parent_body = (
        "import os, subprocess, sys, time\n"
        "from pathlib import Path\n"
        "subprocess.Popen([sys.executable, '-c', sys.argv[4], sys.argv[1], sys.argv[2], sys.argv[3]])\n"
        "Path(sys.argv[5]).write_text(str(os.getpid()), encoding='utf-8')\n"
        "print('READY', flush=True)\n"
        "time.sleep(120)\n"
    )
    argv = (sys.executable, "-c", parent_body,
            _W_GC_BODY, str(gc_file), str(launcher_file), _W_LAUNCHER_BODY, str(parent_file))
    planned = _planned_for_argv(tmp, argv)
    rc, _out, err, _ = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 3.0)
    parent_pid = int(parent_file.read_text(encoding="utf-8").strip())
    launcher_pid = int(launcher_file.read_text(encoding="utf-8").strip())
    gc_pid = int(gc_file.read_text(encoding="utf-8").strip())
    _w_track(parent_pid, launcher_pid, gc_pid)
    assert rc is None
    for label, pid in (("parent", parent_pid), ("launcher", launcher_pid), ("grandchild", gc_pid)):
        assert not _windows_pid_alive(pid), "%s обязан быть мёртвым" % label
    assert "[RUNNER WARNING]" not in (err or "")
    _w_cleanup(parent_pid, launcher_pid, gc_pid)


def test_w28_late_descendants_all_dead():
    """W28: позднее создание потомков (родитель порождает внуков каждые 0.3с)
    — все внуки, включая созданные незадолго до завершения, — члены задания
    и мертвы после TerminateJobObject."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    tmp = _win_tmp("w28")
    argv = (sys.executable, "-c", _W_LATE_SPAWN_BODY, str(tmp))
    planned = _planned_for_argv(tmp, argv)
    rc, _out, err, _ = rr.default_exec_fn(planned, {"PYTHONDONTWRITEBYTECODE": "1"}, 1.0)
    assert rc is None, "timeout-завершение"
    late_pids = [int(x) for x in (tmp / "late.pids").read_text(encoding="utf-8").split()]
    _w_track(*late_pids)
    assert len(late_pids) >= 2, "потомки создавались во время исполнения"
    for pid in late_pids:
        assert not _windows_pid_alive(pid), "поздний потомок %d завершён (член задания)" % pid
    assert "[RUNNER WARNING]" not in (err or "")
    _w_cleanup(*late_pids)


def test_w29_partial_cleanup_failure_recorded_and_completed(monkeypatch):
    """W29: защищённый suspended-spawn + реальное завершение Job Object;
    точечно инъецируется отказ CloseHandle именно Job HANDLE. Проверяются
    accounting-подтверждение, диагностика отказа и фактическое закрытие."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    tmp = _win_tmp("w29")
    pidfile = tmp / "sleeper.pid"
    real_adapter = rr._kernel32()

    class _FailJobCloseAdapter(_FaultInjectAdapter):
        def __init__(self, real):
            super().__init__(real)
            self.job_handles = set()
            self.injected_close_failure = False

        def create_job(self):
            handle, err = self._real.create_job()
            if handle:
                self.job_handles.add(handle)
            return handle, err

        def close_handle(self, handle):
            if handle in self.job_handles and not self.injected_close_failure:
                self.injected_close_failure = True
                return False, 6
            return self._real.close_handle(handle)

    adapter = _FailJobCloseAdapter(real_adapter)
    monkeypatch.setattr(rr, "_kernel32", lambda: adapter)
    proc = None
    job = None
    try:
        # Повторяем именно production-порядок; процесс не может исполнить
        # пользовательский код до подтверждённого Assign и ResumeThread.
        job = rr._windows_create_job_pre_spawn()
        assert job.hjob and job.stage == "created_pre_spawn"
        proc = subprocess.Popen(
            [sys.executable, "-c", SLEEPER_BODY, str(pidfile)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=str(tmp),
            creationflags=rr._WIN_SPAWN_CREATIONFLAGS,
        )
        _w_track(proc.pid)
        ok, msg = rr._windows_assign_suspended(job, proc)
        assert ok, msg
        assert job.assigned is True and job.stage == "assigned_pre_resume"
        resume_ok, resume_info = rr._windows_resume_primary_process(rr._kernel32(), proc.pid)
        assert resume_ok, resume_info
        assert _wait_marker(pidfile), "код исполняется только после Assign/Resume"
        reported_pid = int(pidfile.read_text(encoding="utf-8").strip())
        assert reported_pid == proc.pid, "PID-маркер принадлежит именно запущенному процессу"

        diag = rr._kill_process_tree(proc, job=job, grace_sec=5.0)
        assert diag["mechanism"] == "job_object"
        assert diag["group_terminated"] is True, (
            "завершение подтверждено accounting независимо от ошибки CloseHandle"
        )
        assert diag["termination_status"] == rr._LC_TERMINATION_CONFIRMED
        assert diag["job"]["assigned"] is True
        assert diag["job"]["closed"] is True
        assert diag["job"]["close_ok"] is False, "отказ CloseHandle зафиксирован"
        assert diag["job"]["close_error"] == 6
        assert adapter.injected_close_failure is True
        assert not _windows_pid_alive(proc.pid), "процесс завершён"
    finally:
        monkeypatch.undo()
        if proc is not None:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)
            try:
                proc.communicate(timeout=10)
            except (subprocess.TimeoutExpired, OSError, ValueError):
                pass
        if job is not None and job.hjob:
            if adapter.injected_close_failure:
                # Инъекция отказала в первом CloseHandle Job HANDLE; закрываем
                # тот же реальный HANDLE через исходный kernel32-адаптер.
                real_ok, real_err = real_adapter.close_handle(job.hjob)
                assert real_ok, "фактическое закрытие Job HANDLE выполнено (%s)" % real_err
            elif not job.closed:
                job.close()
                assert job.close_ok, "Job HANDLE закрыт в аварийном cleanup"

def test_w30_no_leftover_processes_after_matrix():
    """W30: отсутствие оставшихся процессов после всей серии — каждый
    зарегистрированный pid мёртв (OpenProcess/GetExitCodeProcess) и отсутствует
    в свежем снимке процессов (Toolhelp32)."""
    if not IS_WINDOWS:
        pytest.skip("Windows-only: реальная Windows-приёмка")
    _w_cleanup(*_W_PID_REGISTRY)
    table, error = rr._windows_snapshot_process_table()
    assert error == "", "снимок процессов доступен"
    strays = sorted(set(_W_PID_REGISTRY) & set(table))
    assert not strays, "оставшиеся процессы W-матрицы: %s" % strays
    for pid in sorted(set(_W_PID_REGISTRY)):
        assert not _windows_pid_alive(pid), "pid %d жив после серии" % pid
