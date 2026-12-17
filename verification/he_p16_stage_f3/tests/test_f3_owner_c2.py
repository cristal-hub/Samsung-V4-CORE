"""Owner correction C2 regressions: instrument isolation and full-pass counting."""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

from f3a import opcount
from f3a.sections.base import build_report_bar_index
from f3a.sections.position_context import _build_position_context_record_index

pytestmark = pytest.mark.he_p16_stage_f3


def test_position_context_index_is_instrument_scoped_and_reset_bound():
    records = [
        {
            "event_id": "same-event", "sequence_number": 7,
            "runtime_instance_id": "rid-a",
            "position_context": {"instrument_id": "INST-A"},
        },
        {
            "event_id": "same-event", "sequence_number": 7,
            "runtime_instance_id": "rid-b",
            "position_context": {"instrument_id": "INST-B"},
        },
        {
            "event_id": "reset-event", "sequence_number": 8,
            "runtime_instance_id": "rid-b",
            "position_context": {
                "status": "NOT_APPLICABLE",
                "reason_code": "RESET_EVENT_NO_PROVISIONING",
                "reset_skipped": True,
            },
        },
    ]
    index = _build_position_context_record_index(records)

    assert ("INST-A", "same-event", 7) in index
    assert ("INST-B", "same-event", 7) in index
    assert ("INST-A", "same-event", 7) != ("INST-B", "same-event", 7)
    assert index[("INST-B", "reset-event", 8)] == [records[2]]
    assert ("INST-A", "reset-event", 8) not in index


def test_report_bar_index_counts_bar_and_non_bar_iterations():
    report = {"events": [
        {"event_type": "BAR_CLOSED", "instrument_id": "A",
         "event_id": "bar-1", "sequence_number": 1},
        {"event_type": "RESET", "instrument_id": "A",
         "event_id": "reset-1", "sequence_number": 2},
        {"event_type": "OTHER", "instrument_id": "B",
         "event_id": "other-1", "sequence_number": 3},
    ]}
    with opcount.op_counting() as count:
        index, counts, non_bar = build_report_bar_index(report)
        measured = count()

    assert measured == 3
    assert len(index) == 1
    assert counts == {"A": 1}
    assert non_bar == 2


def test_report_bar_index_counts_before_non_bar_continue():
    source = Path(__file__).resolve().parents[1] / "f3a" / "sections" / "base.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    function = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "build_report_bar_index"
    )
    loop = next(node for node in ast.walk(function)
                if isinstance(node, ast.For))
    first = loop.body[0]
    assert isinstance(first, ast.Expr)
    assert isinstance(first.value, ast.Call)
    assert isinstance(first.value.func, ast.Attribute)
    assert first.value.func.attr == "count_ops"



def test_reset_binding_fails_closed_for_ambiguous_runtime_identity():
    records = [
        {"event_id": "a", "sequence_number": 1,
         "runtime_instance_id": "rid-shared",
         "position_context": {"instrument_id": "INST-A"}},
        {"event_id": "b", "sequence_number": 1,
         "runtime_instance_id": "rid-shared",
         "position_context": {"instrument_id": "INST-B"}},
        {"event_id": "reset", "sequence_number": 2,
         "runtime_instance_id": "rid-shared",
         "position_context": {
             "status": "NOT_APPLICABLE",
             "reason_code": "RESET_EVENT_NO_PROVISIONING",
             "reset_skipped": True,
         }},
    ]
    index = _build_position_context_record_index(records)
    assert ("INST-A", "reset", 2) not in index
    assert ("INST-B", "reset", 2) not in index
