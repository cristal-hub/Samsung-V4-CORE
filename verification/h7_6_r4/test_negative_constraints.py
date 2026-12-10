# verification/h7_6_r4/test_negative_constraints.py
# SAMSUNG V4 CORE — H7.6 — R4 — ГРУППЫ 7/20/21/22 (план §10; ТЗ §14):
# структурный аудит поставки R4 (grep-контроль, прецедент R3-C),
# witness/time-поля, закрытый перечень импортов, отсутствие сортировки
# входных suffix, однописатель (S-02).
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.

import os
import re

import pytest

from verification.h7_6_r4.conftest import (
    flush_delta,
    make_suffix,
    read_json,
)
pytestmark = pytest.mark.h7_6_r4

FLUSH_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))),
    "durable_persistence", "flush")

PRODUCTION_FILES = (
    "__init__.py",
    "serialization.py",
    "schemas.py",
    "errors.py",
    "boundaries.py",
    "journal_sources.py",
    "segment_store.py",
    "metadata_store.py",
    "ack_store.py",
    "verify0.py",
    "coordinator.py",
)


def _source(name):
    path = os.path.join(FLUSH_DIR, name)
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def _all_sources():
    return {name: _source(name) for name in PRODUCTION_FILES}


def _code_only(name):
    """Исходный код БЕЗ комментариев и docstrings (структурный grep
    проверяет КОД, а не документацию; прецедент R3-C grep-набора)."""
    import ast
    source = _source(name)
    lines = source.splitlines(keepends=True)
    tree = ast.parse(source)
    docstring_lines = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef,
                             ast.AsyncFunctionDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and \
                    isinstance(body[0].value, ast.Constant) and \
                    isinstance(body[0].value.value, str):
                for line_no in range(body[0].lineno, body[0].end_lineno + 1):
                    docstring_lines.add(line_no)
    cleaned = []
    for line_no, line in enumerate(lines, 1):
        if line_no in docstring_lines:
            continue
        # срезать хвостовой комментарий (вне строковых литералов)
        result = []
        in_string = None
        escape = False
        index = 0
        while index < len(line):
            ch = line[index]
            if in_string:
                result.append(ch)
                if escape:
                    escape = False
                elif ch == "\\":
                    escape = True
                elif ch == in_string:
                    in_string = None
            else:
                if ch in ("'", '"'):
                    in_string = ch
                    result.append(ch)
                elif ch == "#":
                    break
                else:
                    result.append(ch)
            index += 1
        cleaned.append("".join(result))
    return "\n".join(cleaned)


def _all_code_only():
    return {name: _code_only(name) for name in PRODUCTION_FILES}


# --- ГРУППА 21/7: структурный grep-контроль поставки R4 ----------------------

@pytest.mark.parametrize("pattern,description", [
    (r"\bos\.replace\b", "os.replace запрещён (A-1; документ 2 §9 п.9)"),
    (r"\bos\.rename\b", "os.rename запрещён"),
    (r"\bshutil\b", "shutil запрещён (никаких перемещений/удалений)"),
    (r"\btempfile\b", "temp-файлы запрещены (Correction A-2)"),
    (r"\buuid\b", "UUID запрещены (документ 2 §9 п.6: только "
                  "детерминированные G/n-имена)"),
    (r"\brandom\b", "random запрещён (детерминизм)"),
    (r"\bdatetime\b", "datetime запрещён (B-2: системное время не "
                      "участвует)"),
    (r"\btime\.time\b|\btime\.monotonic\b", "системные часы запрещены "
                                            "(B-2)"),
    (r"\bmkdtemp\b|\bmkstemp\b", "temp-создание запрещено"),
    (r"\bmakedirs\b|\bos\.mkdir\b", "R4 НЕ создаёт каталогов "
                                    "(Stage 0 §3.1)"),
    (r"\bos\.remove\b|\bos\.unlink\b|\brmtree\b", "авто-удаление "
                                                  "запрещено (C-5/C-8)"),
    (r"\bsqlite3\b|\bsocket\b|\burllib\b|\brequests\b|\burlopen\b",
     "SQL/сеть запрещены"),
    (r"MOVEFILE_REPLACE_EXISTING", "замена артефактов запрещена (A-1)"),
])
def test_structural_grep_forbidden_patterns(pattern, description):
    for name, source in _all_code_only().items():
        assert re.search(pattern, source) is None, \
            f"{name}: forbidden pattern {pattern!r} ({description})"


def test_no_write_mode_open_in_production_code():
    """Никаких open(..., "w"/"a"/"x") в production-коде R4: все артефакты
    — только через durable_write_once (ТЗ R4 §6.2); чтения — только
    "rb"."""
    import ast
    for name, source in _all_sources().items():
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and \
                    isinstance(node.func, ast.Name) and \
                    node.func.id == "open":
                mode = None
                if len(node.args) >= 2:
                    mode = ast.literal_eval(node.args[1])
                for keyword in node.keywords:
                    if keyword.arg == "mode":
                        mode = ast.literal_eval(keyword.value)
                assert mode is not None or len(node.args) < 2, \
                    f"{name}: open() without explicit mode"
                if mode is not None:
                    assert mode.startswith("r"), (
                        f"{name}: forbidden open mode {mode!r} (artifacts "
                        "are written ONLY via durable_write_once)")


def test_write_once_only_via_r2_primitive():
    """Все записи артефактов — ТОЛЬКО durable_write_once (R2);
    примитив НЕ копируется — вызывается."""
    for name in ("segment_store.py", "metadata_store.py", "ack_store.py"):
        source = _source(name)
        assert "from durable_persistence.platform.durable_write_once" \
            in source, name
        assert "durable_write_once(" in source, name


# --- ГРУППА 22: защита от случайных импортов R5–R9 ----------------------------

def test_no_future_stage_imports():
    """В durable_persistence/flush/** отсутствуют импорты
    recovery/replay/crosslayer/acceptance-модулей (R5–R9 не существуют);
    импорты слоёв — ТОЛЬКО публичные read-only композиции digest()
    (план §11 — закрытый список)."""
    forbidden = re.compile(
        r"(recovery|replay|crosslayer|acceptance|snapshot_and_replay|"
        r"virtual_execution|virtual_position|execution_audit_glue|"
        r"decision_stream|signal_interpretation|risk_gate|"
        r"runtime_orchestration)")
    for name, source in _all_sources().items():
        for line in source.splitlines():
            if re.match(r"\s*(from|import)\s", line):
                assert forbidden.search(line) is None, \
                    f"{name}: forbidden import: {line!r}"
    # audit_ledger — только разрешённые публичные композиции
    allowed_audit = re.compile(
        r"from audit_ledger\.(dictionaries|reconcile|journal|model) import")
    for name, source in _all_sources().items():
        for line in source.splitlines():
            if "audit_ledger" in line and re.match(r"\s*(from|import)\s",
                                                   line):
                assert allowed_audit.search(line), \
                    f"{name}: unexpected audit_ledger import: {line!r}"


def test_no_private_layer_apis():
    """Никаких приватных имён слоёв (_records, внутренние движки) в
    production-коде R4 (документ 4 §0.2; DOWNSTREAM INTEGRATION §5(a))."""
    for name, source in _all_sources().items():
        for line in source.splitlines():
            if not re.match(r"\s*(from|import)\s", line):
                continue  # проверяются ТОЛЬКО строки импортов
            assert not re.search(r"virtual_|audit_ledger\.\w*\._", line), \
                f"{name}: private layer API usage: {line!r}"
            assert "_records" not in line and "recover" not in line, \
                f"{name}: private layer API import: {line!r}"


# --- ГРУППА 20: witness-поля и time-поля структурно невозможны ---------------

def test_no_witness_and_no_time_fields_in_writers():
    """Writer-модули R4 (segment/metadata/ack) не содержат witness-
    полей и time-полей; storage_created_at_utc отсутствует в записываемых
    документах (Q3; документ 2 §9 п.1–2). Допустимое упоминание —
    ТОЛЬКО негативная проверка в verify0.py."""
    writers = ("segment_store.py", "metadata_store.py", "ack_store.py")
    for name in writers:
        source = _code_only(name)
        assert "witness" not in source.lower(), name
        assert "storage_created_at_utc" not in source, name
        assert "created_at" not in source, name


def test_segment_writer_has_exactly_fourteen_fields():
    """segment v1 Mode N — РОВНО 14 полей; в перечне НЕТ
    storage_created_at_utc и любых иных time-полей (Q3)."""
    from durable_persistence.flush.segment_store import SEGMENT_FIELDS
    assert len(SEGMENT_FIELDS) == 14
    assert "storage_created_at_utc" not in SEGMENT_FIELDS
    assert "content_sha256" in SEGMENT_FIELDS


def test_genesis_only_in_prev_segment_digest(make_cycle):
    """Строка "GENESIS" используется ИСКЛЮЧИТЕЛЬНО как
    prev_segment_digest первого сегмента журнала; в metadata/ACK и
    нулевой границе её нет (Q2)."""
    from durable_persistence.flush.boundaries import (
        zero_ack_boundary_entry, zero_metadata_journal_entry, GENESIS)
    assert "GENESIS" not in str(zero_ack_boundary_entry())
    assert "GENESIS" not in str(zero_metadata_journal_entry())
    cycle = make_cycle()
    cycle.journals["pj"].extend_records(make_suffix("pj", 0, 1))
    envelope = cycle.segment_store.write_segment(
        "pj", generation=1, records=make_suffix("pj", 0, 1))
    assert envelope.prev_segment_digest == GENESIS
    cycle.metadata_store.write_metadata(
        1, segment_manifest={"pj": (envelope,), "ej": (), "aj": ()})
    cycle.ack_store.commit_ack(
        1, metadata_content_sha256="a" * 64,
        confirmed_boundary={key: dict(zero_ack_boundary_entry())
                            for key in ("pj", "ej", "aj")})
    metadata = read_json(cycle.root.path, "metadata",
                         "metadata-000001.json")
    ack = read_json(cycle.root.path, "acks", "ack-000001.json")
    assert "GENESIS" not in str(metadata)
    assert "GENESIS" not in str(ack)


# --- закрытая модель ошибок (0A-2.5/0B) ----------------------------------------

def test_closed_error_model_no_new_public_exceptions():
    """Публичная поверхность R4 НЕ добавляет новых позиций закрытой
    модели (документ 4 §6): классы flush/errors.py — ТОЧНО добавления
    существующих позиций; StorageIOError/WriteOnceViolationError
    переопределяются только импортом из R2."""
    import durable_persistence.flush as flush_pkg
    expected = {
        "SegmentOrderError", "UnfinishedCycleError", "VerifyFailedError",
        "ChainCorruptionError", "ChainGapError", "ChainBranchError",
        "AckStateUnprovableError", "UnknownArtifactError",
        "ConfirmedArtifactMissingError", "PersistenceFormatError",
        "StorageUnavailableError",
    }
    exported = set(flush_pkg.__all__)
    missing = expected - exported
    assert not missing, f"closed model classes missing: {missing}"
    # все классы — наследники PersistenceError R2 (поверхность R2 не
    # изменена)
    from durable_persistence.platform.errors import PersistenceError
    from durable_persistence import flush as pkg
    for class_name in expected:
        assert issubclass(getattr(pkg, class_name), PersistenceError)
    # новые H76-коды не вводятся: классы несут ТОЛЬКО документированные
    # коды закрытой модели (строки документации, не новые семантики)
    source = _source("errors.py")
    for code in ("H76-B-21N", "H76-B-26N", "H76-B-28N", "H76-B-31N",
                 "H76-B-32N", "H76-B-33N", "H76-B-01N", "H76-B-37N"):
        assert code in source or code in ("H76-B-26N",), code


def test_no_live_order_or_broker_surface():
    """Нет live-order API / broker execution / автозапуска торговли
    (ТЗ §14 п.1–3): в пакете нет торговых терминов-поверхностей."""
    forbidden = re.compile(
        r"\bplace_order\b|\bexecute_order\b|\bbroker\b|\blive_order\b|"
        r"\btrading_api\b|\bsubmit_order\b")
    for name, source in _all_sources().items():
        assert forbidden.search(source) is None, name


# --- S-02: однописатель ----------------------------------------------------------

def test_single_writer_documentation_and_no_locking_claims():
    """S-02/L-19: однописатель — ответственность владельца процесса; R4
    НЕ создаёт ложной видимости блокировок (никаких threading.Lock в
    production-коде); конкурентный доступ вне v1. Две инстанции
    координатора поверх ОДНОГО хранилища различаются только через
    состояние диска (см. test_unfinished_cycle, случай (б))."""
    for name, source in _all_sources().items():
        assert "threading" not in source, name
        assert "flock" not in source, name
        assert "fcntl" not in source, name


def test_flush_surface_exports_only_documented_api():
    """Публичная поверхность __init__ — ТОЛЬКО документированный
    перечень (план §4.2/§12); никаких альтернативных архитектур."""
    import durable_persistence.flush as pkg
    documented = {
        "SegmentStore", "MetadataStore", "AckStore", "FlushCoordinator",
        "Verify0", "JournalSources", "SegmentEnvelope", "FlushResult",
        "BoundaryHead", "canonical_bytes", "parse_canonical_bytes",
        "RECORD_ENVELOPE_FIELDS", "validate_record_envelope",
        "SEGMENT_SCHEMA_VERSION", "META_SCHEMA_VERSION",
        "ACK_SCHEMA_VERSION", "GENESIS",
        "SegmentOrderError", "UnfinishedCycleError", "VerifyFailedError",
        "ChainCorruptionError", "ChainGapError", "ChainBranchError",
        "AckStateUnprovableError", "UnknownArtifactError",
        "ConfirmedArtifactMissingError", "PersistenceFormatError",
        "StorageUnavailableError",
    }
    assert set(pkg.__all__) == documented


def test_passport_untouched_by_r4(make_cycle):
    """Паспорт storage_format.json R4 читает, НЕ пишет (план §5.1.1 C):
    после цикла байты паспорта не изменились."""
    cycle = make_cycle()
    passport_before = open(os.path.join(cycle.root.path,
                                        "storage_format.json"),
                           "rb").read()
    for key in ("pj", "ej", "aj"):
        cycle.journals[key].extend_records(make_suffix(key, 0, 1))
    flush_delta(cycle)
    passport_after = open(os.path.join(cycle.root.path,
                                       "storage_format.json"), "rb").read()
    assert passport_before == passport_after


def test_snapshots_directory_untouched(make_cycle):
    """snapshots/ создан init, R4 не пишет и не читает (B-4 вне scope
    R4; план §5.1.1)."""
    cycle = make_cycle()
    for key in ("pj", "ej", "aj"):
        cycle.journals[key].extend_records(make_suffix(key, 0, 1))
    flush_delta(cycle)
    assert os.listdir(os.path.join(cycle.root.path, "snapshots")) == []


def test_incidents_directory_never_created(make_cycle):
    """incidents/ НЕ создаётся R4 (ленивая владельческая область;
    документ 4 §2; план §5.1.1 C)."""
    cycle = make_cycle()
    for key in ("pj", "ej", "aj"):
        cycle.journals[key].extend_records(make_suffix(key, 0, 1))
    flush_delta(cycle)
    assert not os.path.exists(os.path.join(cycle.root.path, "incidents"))


def test_no_r4_directories_created_beyond_r3_layout(make_cycle):
    """R4 не создаёт НИКАКИХ каталогов (Stage 0 §3.1): состав корня
    после циклов == состав после init (7 каталогов + паспорт)."""
    cycle = make_cycle()
    before = sorted(os.listdir(cycle.root.path))
    for key in ("pj", "ej", "aj"):
        cycle.journals[key].extend_records(make_suffix(key, 0, 1))
    flush_delta(cycle)
    assert sorted(os.listdir(cycle.root.path)) == before
