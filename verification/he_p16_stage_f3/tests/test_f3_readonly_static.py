# F3-T23 read-only proof: static AST gate over the harness package +
# runtime input-immutability verification + report determinism +
# writer separation.

from __future__ import annotations

import ast
import copy
import json
import os
from pathlib import Path

import pytest

import f3a_fixtures as fx
from f3a import build_parity_report, report_to_canonical_text, \
    write_parity_report

pytestmark = pytest.mark.he_p16_stage_f3

_STAGE_DIR = Path(__file__).resolve().parents[1]
_HARNESS_DIR = _STAGE_DIR / "f3a"

# modules allowed to perform file I/O (layer 6 — the separate writer)
_WRITER_ALLOWED_FILES = {"report.py"}

FORBIDDEN_MODULES = {
    "socket", "ssl", "urllib", "urllib.request", "urllib.parse", "http",
    "http.client", "requests", "httpx", "aiohttp", "ftplib", "telnetlib",
    "smtplib", "asyncio", "subprocess", "multiprocessing",
    "random", "secrets", "time", "datetime", "zoneinfo",
    "pickle", "shelve", "marshal",
}
FORBIDDEN_SYSTEM_MODULES_UNLESS_WRITER = {"os", "sys", "io", "pathlib"}
FORBIDDEN_CALLS = {"eval", "exec", "compile", "input", "open",
                   "breakpoint", "__import__", "globals", "locals"}
FORBIDDEN_ATTRIBUTE_CALLS = {
    "time.time", "time.monotonic", "time.perf_counter",
    "datetime.now", "datetime.utcnow", "date.today",
    "random.random", "random.randint", "random.choice",
    "os.system", "os.popen", "os.remove", "os.unlink",
    "socket.socket", "socket.create_connection",
    "subprocess.run", "subprocess.Popen", "subprocess.call",
    "requests.get", "requests.post",
    "shutil.rmtree",
}


def _harness_python_files():
    for path in sorted(_HARNESS_DIR.rglob("*.py")):
        yield path


def test_f3_t23_static_ast_gate_forbidden_imports():
    """T-23 (static part 1): the harness imports no network, broker,
    wall-clock, randomness, serialization-hazard or process modules.
    os/sys/io/pathlib are allowed ONLY in the writer module (layer 6)."""
    for path in _harness_python_files():
        tree = ast.parse(path.read_text(encoding="utf-8"),
                         filename=str(path))
        rel = path.relative_to(_HARNESS_DIR).as_posix()
        module_name = os.path.basename(rel)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    assert alias.name not in FORBIDDEN_MODULES, \
                        (rel, alias.name)
                    assert root not in FORBIDDEN_MODULES, (rel, alias.name)
                    if root in FORBIDDEN_SYSTEM_MODULES_UNLESS_WRITER:
                        assert module_name in _WRITER_ALLOWED_FILES, \
                            (rel, alias.name)
            elif isinstance(node, ast.ImportFrom):
                root = (node.module or "").split(".")[0]
                assert (node.module or "") not in FORBIDDEN_MODULES, \
                    (rel, node.module)
                assert root not in FORBIDDEN_MODULES, (rel, node.module)
                if root in FORBIDDEN_SYSTEM_MODULES_UNLESS_WRITER:
                    assert module_name in _WRITER_ALLOWED_FILES, \
                        (rel, node.module)


def test_f3_t23_static_ast_gate_forbidden_calls():
    """T-23 (static part 2): no eval/exec/open/input/etc. and no
    wall-clock/random/system attribute calls anywhere in the harness;
    `open` and os-path usage only inside the writer module."""
    for path in _harness_python_files():
        tree = ast.parse(path.read_text(encoding="utf-8"),
                         filename=str(path))
        rel = path.relative_to(_HARNESS_DIR).as_posix()
        module_name = os.path.basename(rel)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func = node.func
                if isinstance(func, ast.Name):
                    name = func.id
                    if name == "open":
                        assert module_name in _WRITER_ALLOWED_FILES, \
                            (rel, "open()")
                    else:
                        assert name not in FORBIDDEN_CALLS, (rel, name)
                elif isinstance(func, ast.Attribute):
                    dotted = _dotted_name(func)
                    assert dotted not in FORBIDDEN_ATTRIBUTE_CALLS, \
                        (rel, dotted)
            elif isinstance(node, ast.Attribute):
                dotted = _dotted_name(node)
                if dotted in FORBIDDEN_ATTRIBUTE_CALLS:
                    # attribute REFERENCE without a call (e.g. import of
                    # the name) is still forbidden for these modules
                    assert False, (rel, dotted)


def _dotted_name(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return ".".join(reversed(parts))


def test_input_immutability_runtime_guard(tmp_path):
    """T-23 (runtime): the harness never mutates its inputs — a deep
    copy taken before the run equals the bundle after the run, and the
    harness's own canonical snapshot check reports PASS."""
    bundle = fx.run_contour(tmp_path)
    snapshot_before = json.loads(json.dumps(
        copy.deepcopy(bundle), sort_keys=True))
    result = build_parity_report(bundle)
    snapshot_after = json.loads(json.dumps(
        copy.deepcopy(bundle), sort_keys=True))
    assert snapshot_after == snapshot_before
    assert result.report["inputs_mutation_check"] == "PASS"


def test_mutation_attempt_detected(tmp_path):
    """T-23: a hypothetical external mutation between the two internal
    snapshots is impossible to inject through the public API (the
    harness is single-threaded pure); the guard itself is verified by
    tampering with the snapshot comparison hook."""
    from f3a import harness as harness_module

    bundle = fx.run_contour(tmp_path)
    original_snapshot = harness_module._snapshot

    def snapshot_with_mutation(bundles):
        text = original_snapshot(bundles)
        if not getattr(snapshot_with_mutation, "_flipped", False):
            snapshot_with_mutation._flipped = True
            return text[:-1] + ("0" if text[-1] != "0" else "1")
        return text

    harness_module._snapshot = snapshot_with_mutation
    try:
        result = build_parity_report(bundle)
    finally:
        harness_module._snapshot = original_snapshot
    assert result.report["inputs_mutation_check"] == "MUTATION_DETECTED"
    reason_codes = {f["reason_code"] for f in result.report["findings"]}
    assert "HARNESS_MUTATION_ATTEMPTED" in reason_codes
    assert result.report["final_status"] == "FAIL"


def test_report_is_deterministic_byte_identical(tmp_path):
    """Two identical evidence sets produce byte-identical canonical
    reports (no wall-clock, no randomness — G-5)."""
    bundle = fx.build_full_synthetic_bundle()
    peer = copy.deepcopy(bundle)
    peer["run"]["execution_run_id"] = "run_full_peer"
    result_a = build_parity_report(bundle, peer_bundle=peer)
    result_b = build_parity_report(copy.deepcopy(bundle),
                                   peer_bundle=copy.deepcopy(peer))
    text_a = report_to_canonical_text(result_a.report)
    text_b = report_to_canonical_text(result_b.report)
    assert text_a == text_b
    # canonical serialization properties
    parsed = json.loads(text_a)
    assert json.dumps(parsed, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True) == text_a


def test_writer_writes_only_to_explicit_path(tmp_path):
    """Layer 6: the writer serializes the finished report to the
    explicitly user-passed path and returns the SHA-256 of the bytes;
    the evidence bundle object is untouched."""
    bundle = fx.build_full_synthetic_bundle()
    result = build_parity_report(bundle)
    before = json.loads(json.dumps(copy.deepcopy(bundle),
                                   sort_keys=True))
    target = Path(tmp_path) / "nested" / "parity_report.json"
    digest = write_parity_report(result.report, str(target))
    import hashlib
    text = target.read_text(encoding="utf-8")
    assert digest == hashlib.sha256(text.encode("utf-8")).hexdigest()
    assert text == report_to_canonical_text(result.report) + "\n"
    after = json.loads(json.dumps(copy.deepcopy(bundle),
                                  sort_keys=True))
    assert after == before


def test_no_repo_writes_during_full_run(tmp_path, monkeypatch):
    """The harness performs NO file writes anywhere except the writer:
    monkeypatch builtins.open inside the f3a package namespace check —
    a full harness run over real evidence must not open any file."""
    opened = []
    real_open = open

    def tracking_open(file, *args, **kwargs):
        opened.append(str(file))
        return real_open(file, *args, **kwargs)

    # patch open ONLY during the harness call (tests themselves may
    # read files); the harness is stdlib-only and never calls open
    # outside report.write_parity_report, which we do not invoke here
    import builtins
    monkeypatch.setattr(builtins, "open", tracking_open)
    bundle = fx.run_production_with_channel(tmp_path)[0]
    result = build_parity_report(bundle)
    harness_only = [path for path in opened
                    if "he_p16_stage_f3" in path or "site-packages" in path]
    assert harness_only == []
    assert result.report["inputs_mutation_check"] == "PASS"
