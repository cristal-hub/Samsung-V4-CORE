# decision_engine/tests/test_matrix_completeness.py
# SAMSUNG V4 — STAGE H.6.1. Контроль полноты acceptance-матрицы: все 146
# сценариев A-01…L-08 реализованы тестами с ID в названии; дубликатов и
# пропусков нет (H6_ACCEPTANCE_MATRIX.md, сводка 146).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.

from __future__ import annotations

import os
import re

import pytest

pytestmark = pytest.mark.infrastructure

_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))

EXPECTED_GROUPS = {
    "A": 25, "B": 9, "C": 9, "D": 15, "E": 14, "F": 14,
    "G": 9, "H": 12, "I": 10, "J": 13, "K": 8, "L": 8,
}
EXPECTED_TOTAL = 146

TEST_NAME_RE = re.compile(r"^def (test_([A-L])(\d{2})_.+?)\(", re.M)


def _collect_matrix_ids():
    found = {}
    for name in sorted(os.listdir(_TESTS_DIR)):
        if not (name.startswith("test_") and name.endswith(".py")):
            continue
        if name == "test_matrix_completeness.py":
            continue
        with open(os.path.join(_TESTS_DIR, name), "r",
                  encoding="utf-8") as handle:
            source = handle.read()
        for match in TEST_NAME_RE.finditer(source):
            test_name, group, number = match.groups()
            scenario_id = f"{group}-{number}"
            if scenario_id in found:
                raise AssertionError(
                    f"дубликат сценария {scenario_id}: {found[scenario_id]} "
                    f"и {name}::{test_name}")
            found[scenario_id] = f"{name}::{test_name}"
    return found


def test_all_146_matrix_scenarios_implemented():
    """Контроль полноты: ровно 146 уникальных ID A-01…L-08; состав групп
    совпадает с матрицей; нумерация непрерывна внутри каждой группы."""
    found = _collect_matrix_ids()
    assert len(found) == EXPECTED_TOTAL, \
        f"реализовано {len(found)} из {EXPECTED_TOTAL} сценариев"
    for group, count in EXPECTED_GROUPS.items():
        ids = [key for key in found if key.startswith(f"{group}-")]
        assert len(ids) == count, \
            f"группа {group}: {len(ids)} из {count} сценариев"
        numbers = sorted(int(key.split("-")[1]) for key in ids)
        assert numbers == list(range(1, count + 1)), \
            f"группа {group}: непрерывность нумерации нарушена: {numbers}"
