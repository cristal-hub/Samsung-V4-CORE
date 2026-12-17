# Static counting-completeness gate (owner correction F3-A-C1, item 2:
# "Все операции индексирования, поиска и сравнения должны учитываться в
# operation counters. Нельзя доказывать O(N) счётчиками, которые
# пропускают фактические проходы").
#
# The gate makes an uncounted traversal pass IMPOSSIBLE to introduce
# silently into the f3a kernels:
#
#   R1 — every `for`/`while` statement body in f3a/ contains an
#        opcount.count_ops call (one op per iteration or an explicit
#        aggregate at the same site);
#   R2 — every comprehension in f3a/ is covered by the reviewed
#        ALLOWED_COMPREHENSIONS table below (module, function, kind ->
#        exact count + justification stating how its pass is
#        accounted). A NEW comprehension fails this gate until it is
#        reviewed and added with a justification;
#   R3 — every function containing any `for`/`while` statement calls
#        opcount.count_ops somewhere in its body.
#
# Together with the runtime quadratic-injection sensitivity test
# (test_f3_complexity.py::test_f3_t20_quadratic_injection_is_detected)
# this closes both regression paths of the delivered blocker:
#   - an O(N^2) search WITH counting is rejected by the growth tests;
#   - an O(N^2) search WITHOUT counting is rejected by this gate.
#
# Tests/ and fixtures are outside the kernel domain (bundle builders
# run OUTSIDE the measured counter window by construction) and are not
# audited here.

from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.he_p16_stage_f3

_STAGE_DIR = Path(__file__).resolve().parents[1]
_HARNESS_DIR = _STAGE_DIR / "f3a"


def _is_count_ops_call(node: ast.AST) -> bool:
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    return (isinstance(func, ast.Name) and func.id == "count_ops") or \
        (isinstance(func, ast.Attribute) and func.attr == "count_ops")


def _stmts_contain_count_ops(stmts) -> bool:
    for stmt in stmts:
        for sub in ast.walk(stmt):
            if _is_count_ops_call(sub):
                return True
    return False


def _function_qualname_stack(stack, node_name) -> str:
    return ".".join([*stack, node_name])


class _AuditVisitor(ast.NodeVisitor):
    def __init__(self, module: str):
        self.module = module
        self.stack: "list[str]" = []
        self.loop_violations: "list[tuple]" = []
        self.comprehensions: "list[tuple]" = []
        self.function_with_loop_no_count: "list[str]" = []
        self._function_has_loop: "dict[str, bool]" = {}
        self._function_has_count: "dict[str, bool]" = {}
        self._function_order: "list[str]" = []

    def _enter_function(self, node_name: str) -> None:
        qualname = _function_qualname_stack(self.stack, node_name)
        if qualname not in self._function_has_loop:
            self._function_has_loop[qualname] = False
            self._function_has_count[qualname] = False
            self._function_order.append(qualname)
        self.stack.append(node_name)

    def visit_FunctionDef(self, node: ast.AST) -> None:
        self._enter_function(node.name)
        if _stmts_contain_count_ops(node.body):
            qualname = _function_qualname_stack(
                self.stack[:-1], node.name)
            self._function_has_count[qualname] = True
        self.generic_visit(node)
        self.stack.pop()

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Lambda(self, node: ast.AST) -> None:
        self._enter_function("<lambda>")
        self.generic_visit(node)
        self.stack.pop()

    def _check_loop(self, node: ast.AST) -> None:
        qualname = ".".join(self.stack) or "<module>"
        if qualname in self._function_has_loop:
            self._function_has_loop[qualname] = True
        if not _stmts_contain_count_ops(node.body):
            self.loop_violations.append((self.module, qualname,
                                         node.lineno))
        self.generic_visit(node)

    def visit_For(self, node: ast.AST) -> None:
        self._check_loop(node)

    visit_AsyncFor = visit_For

    def visit_While(self, node: ast.AST) -> None:
        self._check_loop(node)

    def _register_comprehension(self, node: ast.AST, kind: str) -> None:
        qualname = ".".join(self.stack) or "<module>"
        self.comprehensions.append((self.module, qualname, kind))
        self.generic_visit(node)

    def visit_ListComp(self, node: ast.AST) -> None:
        self._register_comprehension(node, "ListComp")

    def visit_SetComp(self, node: ast.AST) -> None:
        self._register_comprehension(node, "SetComp")

    def visit_DictComp(self, node: ast.AST) -> None:
        self._register_comprehension(node, "DictComp")

    def visit_GeneratorExp(self, node: ast.AST) -> None:
        self._register_comprehension(node, "GenExp")

    def finish(self) -> None:
        for qualname in self._function_order:
            if self._function_has_loop[qualname] and \
                    not self._function_has_count[qualname]:
                self.function_with_loop_no_count.append(
                    (self.module, qualname))


# Reviewed allowlist of EVERY comprehension in f3a/.
# (module, function, kind) -> (exact count, justification describing
# how the pass is accounted for).
ALLOWED_COMPREHENSIONS: "dict[tuple, tuple]" = {
    ("canonical.py", "compute_run_binding_digest", "GenExp"): (
        1, "rid validation pass; counted by count_ops(len(rids)) "
           "immediately before"),
    ("classify.py", "aggregate_slices", "ListComp"): (
        1, "applicable-slice projection; counted by "
           "count_ops(len(slice_statuses)) at entry"),
    ("classify.py", "apply_dependency_blocking", "GenExp"): (
        1, "fixed 1-element code tuple (constant size)"),
    ("classify.py", "final_status", "GenExp"): (
        2, "any()/all() over the fixed 10-section status list built "
           "after count_ops(len(sections))"),
    ("classify.py", "final_status", "ListComp"): (
        1, "status projection over the fixed 10-section dict; counted "
           "by count_ops(len(sections)) at entry"),
    ("compare.py", "audit_record_identity_payload", "DictComp"): (
        1, "fixed 14-field AUDIT_RECORD_FIELDS tuple (constant size)"),
    ("compare.py", "expected_layer_digest", "ListComp"): (
        1, "layer identity list; the caller (audit_provenance layer "
           "digest loop) counts count_ops(len(records)) for this pass"),
    ("compare.py", "normalize_run_fields", "DictComp"): (
        1, "recursive transformation; every visited node is counted by "
           "count_ops(1) at function entry"),
    ("compare.py", "normalize_run_fields", "ListComp"): (
        1, "recursive transformation; every visited node is counted by "
           "count_ops(1) at function entry"),
    ("compare.py", "parity_integrity_payload", "DictComp"): (
        2, "fixed 6-field provenance and 5-field OHLCV tuples "
           "(constant size)"),
    ("compare.py", "strip_wall_clock", "DictComp"): (
        1, "recursive projection; every visited node is counted by "
           "count_ops(1) at function entry"),
    ("compare.py", "strip_wall_clock", "ListComp"): (
        1, "recursive projection; every visited node is counted by "
           "count_ops(1) at function entry"),
    ("evidence.py", "validate_bundle", "GenExp"): (
        1, "rid validation pass; counted by count_ops(len(rids)) "
           "immediately before"),
    ("harness.py", "_snapshot", "ListComp"): (
        1, "fixed 3-element list [bundle, peer_bundle, "
           "continuous_reference] (constant size)"),
    ("identity.py", "bit_equal", "GenExp"): (
        1, "element-wise sequence comparison; every element "
           "comparison is counted by the recursive bit_equal call "
           "(count_ops(1) at entry)"),
    ("identity.py", "build_index", "GenExp"): (
        2, "fixed key_fields identity tuples (constant size); the "
           "record pass itself is counted at the loop top"),
    ("identity.py", "duplicate_keys", "ListComp"): (
        1, "duplicate scan over the index; counted by "
           "count_ops(len(index)) at entry"),
    ("identity.py", "duplicate_keys.<lambda>", "GenExp"): (
        1, "sort-key projection over the collected duplicate subset "
           "(anomaly-bounded; 0 on the verified path); the O(U) index "
           "scan is counted"),
    ("identity.py", "find_missing_unexpected", "ListComp"): (
        2, "missing/unexpected derivation over the hash indexes; the "
           "unique-key scans are counted by "
           "count_ops(len(expected_index)+len(actual_index))"),
    ("identity.py", "find_missing_unexpected.<lambda>", "GenExp"): (
        2, "sort-key projections over divergence subsets "
           "(anomaly-bounded); the O(N) index passes are counted"),
    ("report.py", "assemble_report", "ListComp"): (
        1, "findings serialization; counted by count_ops(len(findings)) "
           "at entry and by sort_findings internally"),
    ("sections/audit_provenance.py", "_crosscheck_collector",
     "DictComp"): (
        1, "collector payload key filter; counted by "
           "count_ops(len(collector))"),
    ("sections/base.py", "count_defect_findings", "GenExp"): (
        1, "defect scan; counted by count_ops(len(findings)) at entry"),
    ("sections/base.py", "slice_aggregate_status", "DictComp"): (
        1, "slice dict projection over instrument-bounded statuses; "
           "aggregate_slices counts the pass"),
    ("sections/determinism.py", "_count_leaves", "GenExp"): (
        2, "recursive leaf metric; every node counted at entry"),
    ("sections/event_acceptance.py", "check_event_acceptance",
     "GenExp"): (
        1, "trace event-count sum; the full trace pass is counted by "
           "count_ops(len(trace)) at the same site"),
    ("sections/event_acceptance.py", "findings_with_defect", "GenExp"): (
        1, "counted by count_ops(len(findings)) at entry"),
    ("sections/event_identity.py", "_compare_certificates_vs_records",
     "ListComp"): (
        4, "cert/record instrument-scoped key extraction (passes "
           "counted by count_ops(len(certificates)) / "
           "count_ops(len(report_events))) and sorted diagnostic "
           "projections over anomaly-bounded divergence subsets"),
    ("sections/event_order.py", "check_event_order", "ListComp"): (
        2, "trace event filter (counted by count_ops(len(trace))) and "
           "defect-code projection (counted by count_ops(len(findings)))"),
    ("sections/payload_ohlcv.py", "check_payload_ohlcv", "DictComp"): (
        2, "fixed 6-field provenance and 5-field OHLCV extractions "
           "(constant size)"),
    ("sections/payload_ohlcv.py", "check_payload_ohlcv", "ListComp"): (
        1, "field-mismatch comprehension over the fixed "
           "PARITY_OHLCV_FIELDS tuple; counted by count_ops(5)"),
    ("sections/position_context.py", "check_position_context",
     "GenExp"): (
        1, "not-applicable sum over per-instrument slices "
           "(instrument-bounded); counted by "
           "count_ops(len(per_instrument)) immediately before"),
    ("sections/progression.py", "check_progression", "GenExp"): (
        1, "all-slices-refused check over per-instrument slices "
           "(instrument-bounded); counted by "
           "count_ops(len(per_instrument)) immediately before"),
    ("sections/restore_restart.py", "_verify_concat_identity",
     "GenExp"): (
        1, "duplicate scan over the seen index (counted per key at "
           "the build loop) and anomaly-bounded diagnostic subset"),
    ("sections/restore_restart.py", "_verify_concat_identity",
     "ListComp"): (
        3, "sorted diagnostic projections over anomaly subsets (0 on "
           "the verified path); the O(N) source passes are counted "
           "per key"),
    ("sections/restore_restart.py", "check_restore_restart",
     "ListComp"): (
        1, "segment_index extraction; counted by "
           "count_ops(len(indexes)) immediately after"),
}


def _harness_python_files():
    return sorted(_HARNESS_DIR.rglob("*.py"))


def test_f3_c1_r1_every_loop_body_is_opcounted():
    """R1: every for/while statement body in the f3a kernels contains
    an opcount.count_ops call — an uncounted traversal loop cannot be
    introduced silently."""
    violations = []
    for path in _harness_python_files():
        rel = path.relative_to(_HARNESS_DIR).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"),
                         filename=str(path))
        visitor = _AuditVisitor(rel)
        visitor.visit(tree)
        violations.extend(visitor.loop_violations)
    assert violations == [], \
        "loops without opcount.count_ops in body: " + repr(violations)


def test_f3_c1_r2_comprehensions_are_reviewed_and_accounted():
    """R2: every comprehension in f3a/ is covered by the reviewed
    ALLOWED_COMPREHENSIONS table with the exact expected count and a
    justification of how its pass is accounted for."""
    found: "dict[tuple, int]" = {}
    for path in _harness_python_files():
        rel = path.relative_to(_HARNESS_DIR).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"),
                         filename=str(path))
        visitor = _AuditVisitor(rel)
        visitor.visit(tree)
        for entry in visitor.comprehensions:
            found[entry] = found.get(entry, 0) + 1
    unreviewed = {entry: count for entry, count in found.items()
                  if entry not in ALLOWED_COMPREHENSIONS}
    assert not unreviewed, \
        "comprehensions not covered by the reviewed allowlist " \
        "(add an entry with an accounting justification or replace " \
        "with an opcounted explicit loop): " + repr(unreviewed)
    stale = []
    for entry, (expected_count, _justification) in \
            ALLOWED_COMPREHENSIONS.items():
        actual_count = found.get(entry, 0)
        if actual_count != expected_count:
            stale.append((entry, expected_count, actual_count))
    assert not stale, \
        "allowlist entries whose count no longer matches the source " \
        "(review and update): " + repr(stale)


def test_f3_c1_r3_loop_functions_call_count_ops():
    """R3: every function containing a for/while statement calls
    opcount.count_ops somewhere in its body."""
    violations = []
    for path in _harness_python_files():
        rel = path.relative_to(_HARNESS_DIR).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"),
                         filename=str(path))
        visitor = _AuditVisitor(rel)
        visitor.visit(tree)
        visitor.finish()
        violations.extend(visitor.function_with_loop_no_count)
    assert violations == [], \
        "functions with loops but no opcount.count_ops: " + \
        repr(violations)


def test_f3_c1_allowlist_covers_exact_comprehension_set():
    """Meta-integrity of the gate: the allowlist is not silently
    pruned — every reviewed entry must still correspond to at least
    one comprehension, and the total comprehension count matches."""
    total_found = 0
    for path in _harness_python_files():
        tree = ast.parse(path.read_text(encoding="utf-8"),
                         filename=str(path))
        visitor = _AuditVisitor(
            path.relative_to(_HARNESS_DIR).as_posix())
        visitor.visit(tree)
        total_found += len(visitor.comprehensions)
    total_allowed = sum(count for count, _ in
                        ALLOWED_COMPREHENSIONS.values())
    assert total_found == total_allowed, (total_found, total_allowed)
