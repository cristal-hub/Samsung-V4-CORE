# historical_engine/tests/test_hep15_contract_architecture.py
# SAMSUNG V4 CORE — TASK HE-P15: CONTRACT ARCHITECTURE TESTS (T1-T10).
#
# НАЗНАЧЕНИЕ (ТЗ HE-P15 §9/PHASE 6): исполняемые проверки архитектурных
# инвариантов Exit Family — самой спецификации HE-P15 и реальных
# исходников baseline bcbeb962. Прецедент: test_hep12_readiness_harness.
#
# ПРАВИЛА (ТЗ HE-P15 §9 Test Design Rules):
#   * НЕТ сети, брокера, системного времени, случайности;
#   * НЕТ изменения production-кода/существующих тестов; этот модуль —
#     новый файл, разрешённый ТЗ (FILE 2);
#   * временные артефакты не создаются вовсе (только чтение репозитория
#     и спецификации); когда потребуются — только pytest tmp_path;
#   * fixture-значения (ids/prices) — НЕ торговые параметры:
#           NON-TRADING TEST FIXTURE — NO STRATEGY MEANING;
#   * production-объекты не подменяются заглушками: frozen-классы,
#     payload-схемы, AST-импорты и поведение ExitLogicEvaluator
#     проверяются на РЕАЛЬНЫХ классах baseline;
#   * детерминизм: результаты зависят только от содержимого репозитория.
#
# ГРУППЫ: T1 spec integrity; T2 source traceability; T3 position context;
# T4 event/bar sequence distinction; T5 stateful safety; T6 ExitResult;
# T7 execution boundary; T8 cross-layer consistency; T9 seven-block
# coverage; T10 regression compatibility (существование целевых наборов;
# сами прогоны — отдельный протокол, ТЗ §15).
#
# CORRECTION-01 (ТЗ HE-P15-CORRECTION-01): (1) разделение ПОРЯДКА СОБЫТИЙ
# и ЗАКРЫТОЙ BAR-ПРОГРЕССИИ — разность общих sequence_number ЗАПРЕЩЕНА
# как счётчик баров (спецификация §6.8; T4); (2) честные уровни
# доказательности: ExitState exit-блоков НЕ существует —
# NOT_IMPLEMENTED — FUTURE CONTRACT REQUIREMENT (T5 тестирует РЕАЛЬНУЮ
# RuntimeState/snapshot-механику E-C3/E-C4, без приписывания её
# ExitState); (3) T7 расширен брокерскими namespaces ПО EVIDENCE
# репозитория (tinkoff/tinkoff_client — candidate/test_risk_manager.py;
# t_tech.invest — candidate/test_b2_terminal_metadata_recovery.py; grpc —
# ТЗ коррекции §6.3) с задокументированной границей покрытия.
#
# УРОВНИ ДОКАЗАТЕЛЬНОСТИ (имена тестов кодируют уровень; комментарий
# перед каждым тестом дублирует):
#   [PRODUCTION]      — исполняется реальный production-класс baseline;
#   [SOURCE-STATIC]   — AST/файловая проверка исходников без исполнения;
#   [SPEC]            — проверка спецификации (НЕ доказывает runtime);
#   [CONTRACT-SIM]    — детерминированная симуляция контракта на явных
#                       фикстурах (доказывает КОНТРАКТ, не реализацию);
#   [FUTURE-REQUIRED] — свойство помечено FUTURE CONTRACT REQUIREMENT.

from __future__ import annotations

import ast
import json
import re
from dataclasses import fields as dc_fields
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SPEC_REL = Path("01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/"
                "SAMSUNG_V4_HISTORICAL_ENGINE/"
                "HE_P15_EXIT_FAMILY_CONTRACT_SPECIFICATION.md")
SPEC_PATH = REPO_ROOT / SPEC_REL

EVIDENCE_VERSION = "hep15_evidence_v1"
DEPGRAPH_VERSION = "hep15_depgraph_v1"

BLOCKS = ["initial_stop", "fixed_target", "atr_stop", "trailing_stop",
          "break_even", "partial_close", "time_exit"]

OD_REQUIRED = ["OD-1", "OD-2", "OD-2b", "OD-3", "OD-4", "OD-5", "OD-6",
               "OD-7", "OD-8", "OD-9", "OD-10"]
OD_PROPOSED = ["OD-11 (PROPOSED)", "OD-12 (PROPOSED)",
               "OD-13 (PROPOSED)"]

OD_STATUSES = {"TECHNICALLY_RESOLVED", "OWNER_DECISION_REQUIRED",
               "OWNER_DECISION_BLOCKING", "DEFERRED", "NOT_APPLICABLE"}

MATRIX_CELLS = {"REQUIRED", "CONDITIONAL", "NOT_REQUIRED", "UNKNOWN"}

CLASSIFICATIONS = {"IMMUTABLE_OPEN_FACT", "MUTABLE_POSITION_STATE",
                   "HISTORICAL_FACT", "DERIVED", "TBD"}

SECTIONS_18 = [
    "Executive Summary", "Verified Baseline", "Source Audit Findings",
    "HE-P13 / HE-P14 Revalidation", "Owner Decision Register",
    "Normative Exit Family Contracts",
    "Seven Exit Block Specifications", "Cross-Layer Architecture",
    "Contract Test Results", "Self-Audit and Contradiction Sweep",
    "Regression Results", "Protected File Integrity",
    "Unresolved Blockers", "Implementation Roadmap",
    "Contract Architecture Readiness",
    "Production Implementation Readiness", "Final Verdict",
]

BLOCK_FIELDS = [
    "Block Identity", "Version", "Purpose", "Inputs", "Outputs",
    "Position Context Dependencies", "Historical Context Dependencies",
    "State Dependencies", "Execution Dependencies", "Audit Dependencies",
    "Error Conditions", "No-Lookahead Requirements",
    "Determinism Requirements", "Idempotency Requirements",
    "Owner Decisions", "Test Matrix", "Implementation Readiness",
]

# Наборы регрессии ТЗ HE-P15 §15 (затрагиваемые архитектурные слои);
# durable_persistence/tests в baseline отсутствует — не цель.
REGRESSION_TARGETS = [
    "historical_engine/tests",
    "decision_engine/tests",
    "decision_stream/tests",
    "signal_interpretation/tests",
    "risk_gate/tests",
    "virtual_position/tests",
    "virtual_execution/tests",
    "audit_ledger/tests",
    "execution_audit_glue/tests",
    "runtime_orchestration/tests",
    "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests",
    "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests",
]

# Целевые пакеты для AST-проверки отсутствия сетевых/брокерских импортов.
AST_SCAN_PACKAGES = [
    "virtual_execution", "virtual_position", "decision_engine",
    "signal_interpretation", "risk_gate", "historical_engine",
    "audit_ledger", "execution_audit_glue", "decision_stream",
    "runtime_orchestration", "durable_persistence",
    "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/"
    "strategy_runtime",
    "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED",
]

# Брокерские namespaces — ПО EVIDENCE РЕПОЗИТОРИЯ (CORRECTION-01 §6.3):
# tinkoff_client — реальный импорт candidate/test_risk_manager.py:9;
# t_tech.invest — candidate/test_b2_terminal_metadata_recovery.py:64;
# grpc — транспорт брокерских SDK (ТЗ коррекции §6.3).
BANNED_TOP_MODULES = {
    "socket", "ssl", "requests", "ftplib", "telnetlib", "smtplib",
    "websocket", "ccxt", "aiohttp", "http", "urllib",
    "tinkoff", "tinkoff_client", "t_tech", "grpc",
}


@pytest.fixture(scope="module")
def spec_text() -> str:
    assert SPEC_PATH.exists(), f"спецификация отсутствует: {SPEC_REL}"
    return SPEC_PATH.read_text(encoding="utf-8")


# --- вспомогательные парсеры ------------------------------------------------


def _split_sections(text: str):
    """Срезы контента по заголовкам `## N. Title` (в порядке следования)."""
    lines = text.splitlines()
    marks = []
    for i, ln in enumerate(lines):
        m = re.match(r"^## \d+\.\s+(.+?)\s*$", ln)
        if m:
            marks.append((i, m.group(1)))
    sections = {}
    for idx, (start, title) in enumerate(marks):
        end = marks[idx + 1][0] if idx + 1 < len(marks) else len(lines)
        sections[title] = "\n".join(lines[start + 1:end])
    return sections


def _fenced_json_blocks(text: str):
    """Все fenced ```json блоки текста."""
    blocks = []
    lines = text.splitlines()
    in_block = False
    buf = []
    for ln in lines:
        if not in_block and ln.strip().startswith("```json"):
            in_block = True
            buf = []
            continue
        if in_block and ln.strip() == "```":
            blocks.append("\n".join(buf))
            in_block = False
            continue
        if in_block:
            buf.append(ln)
    return blocks


def _text_without_fenced(t: str) -> str:
    outl, inb = [], False
    for ln in t.splitlines():
        if not inb and ln.strip() == "```json":
            inb = True
            continue
        if inb and ln.strip() == "```":
            inb = False
            continue
        if not inb:
            outl.append(ln)
    return "\n".join(outl)


def _json_by_version(text: str, version_value: str):
    for raw in _fenced_json_blocks(text):
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError:
            continue
        values = {v for v in obj.values() if isinstance(v, str)}
        if version_value in values:
            return obj
    raise AssertionError(
        f"JSON-блок с версией {version_value} не найден в спецификации")


def _subsection(text: str, heading_start: str) -> str:
    """Контекст от заголовка `### <heading_start>` до следующего `###`/`##`."""
    lines = text.splitlines()
    start = None
    for i, ln in enumerate(lines):
        if ln.startswith("### ") and ln[4:].startswith(heading_start):
            start = i
            break
    assert start is not None, f"подраздел не найден: {heading_start}"
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if lines[j].startswith("### ") or lines[j].startswith("## "):
            end = j
            break
    return "\n".join(lines[start:end])


def _table_rows(block_text: str, header_prefix: str):
    def _is_separator(cells):
        return all(set(c) <= {"-", ":", " "} and c for c in cells)

    rows = []
    for ln in block_text.splitlines():
        if ln.startswith(header_prefix):
            rows.append([c.strip() for c in ln.strip().strip("|").split("|")])
        elif rows and ln.startswith("|"):
            cells = [c.strip() for c in ln.strip().strip("|").split("|")]
            if _is_separator(cells):
                continue
            rows.append(cells)
        elif rows:
            break
    return rows


# --- T1: Specification Integrity --------------------------------------------


def test_t1_seventeen_top_level_sections(spec_text):
    sections = _split_sections(spec_text)
    missing = [s for s in SECTIONS_18 if s not in sections]
    assert not missing, f"отсутствуют разделы: {missing}"


def test_t1_seven_blocks_listed(spec_text):
    for b in BLOCKS:
        assert f"### B-{BLOCKS.index(b) + 1} {b}" in spec_text, b


def test_t1_od_cards_present_with_statuses(spec_text):
    for od in OD_REQUIRED + OD_PROPOSED:
        assert f"#### {od} " in spec_text or \
               f"#### {od} —" in spec_text or \
               spec_text.count(f"#### {od}") >= 1, od
    for od in OD_REQUIRED:
        m = re.search(
            r"#### " + re.escape(od) + r" —.*?\*\*Статус\*\*:\s*([A-Z_]+)",
            spec_text, re.S)
        assert m, f"нет статуса у {od}"
        assert m.group(1) in OD_STATUSES, (od, m.group(1))


def test_t1_impact_matrix_consistent(spec_text):
    rows = _table_rows(spec_text, "| Owner Decision |")
    assert rows, "impact-матрица не найдена"
    header = rows[0]
    assert header == ["Owner Decision"] + BLOCKS, header
    seen = set()
    for row in rows[1:]:
        if not row or not row[0].startswith("OD-"):
            break
        seen.add(row[0].split()[0])
        assert row[0] in OD_REQUIRED, row[0]
        for cell in row[1:]:
            assert cell in MATRIX_CELLS, (row[0], cell)
    assert seen == set(OD_REQUIRED), seen


def test_t1_no_stale_od_references(spec_text):
    known = {"OD-1", "OD-2", "OD-2b", "OD-3", "OD-4", "OD-5", "OD-6",
             "OD-7", "OD-8", "OD-9", "OD-10", "OD-11", "OD-12", "OD-13"}
    for m in re.finditer(r"\bOD-\d+[ab]?\b", spec_text):
        if m.group(0) == "OD-3a":
            continue  # прекращён владельцем; проверяется ниже
        assert m.group(0) in known, m.group(0)
    # OD-3a прекращён владельцем (коммит bcbeb962): допустимы ТОЛЬКО
    # строки-раскрытия факта устранения, никакие «активные» ссылки.
    disclosure_markers = ("устран", "консолид", "ПРЕКРАЩЁН",
                          "не упоминается", "не используется",
                          "старый", "бывший", "устаревш",
                          "НЕ возрождает")
    for ln in _text_without_fenced(spec_text).splitlines():
        if "OD-3a" in ln:
            assert any(k in ln for k in disclosure_markers), ln


# --- T2: Source Traceability ------------------------------------------------


def test_t2_source_evidence_registry_validated(spec_text):
    reg = _json_by_version(spec_text, EVIDENCE_VERSION)
    assert reg["registry_version"] == EVIDENCE_VERSION
    entries = reg["entries"]
    assert len(entries) >= 60, len(entries)
    for e in entries:
        path = REPO_ROOT / e["path"]
        assert path.exists(), (e["id"], e["path"])
        lines = path.read_text(encoding="utf-8",
                               errors="replace").splitlines()
        a, b = e["line_start"], e["line_end"]
        assert 1 <= a <= len(lines) and 1 <= b <= len(lines) and a <= b, \
            (e["id"], a, b, len(lines))
        region = "\n".join(lines[a - 1:b])
        kind = e["kind"]
        sym = e["symbol"]
        if sym and kind in ("class", "dataclass"):
            assert f"class {sym}" in region, (e["id"], sym, kind)
        elif sym and kind == "def":
            assert f"def {sym}" in region, (e["id"], sym)
        elif sym and kind in ("const", "test"):
            assert sym in region, (e["id"], sym)
        assert e["status"] == "SOURCE-VERIFIED", e["id"]


def test_t2_spec_missing_capabilities_not_pretended(spec_text):
    rows = _table_rows(spec_text, "| # | Способность |")
    assert len(rows) >= 12, len(rows)
    for row in rows[1:]:
        status = row[-1]
        assert any(tag in status for tag in
                   ("ПРОЕКТ", "BLOCKED", "TBD", "PROPOSAL")), row


# --- T3: Position Context Integrity -----------------------------------------


def test_t3_positioncontext_table_provenance_and_classification(spec_text):
    rows = _table_rows(spec_text, "| Поле | Тип | Обязательность |")
    assert rows and rows[0][0] == "Поле", rows[:1]
    for row in rows[1:]:
        if row[0] in ("Поле", "---") or set(row[0]) <= {"-"}:
            continue
        assert len(row) >= 5, row
        classification = row[4]
        assert classification in CLASSIFICATIONS, row
        provenance = row[3]
        assert provenance.strip(), row
        if classification == "TBD":
            assert ("TBD" in provenance or "НЕ СУЩЕСТВУЕТ" in provenance
                    or "НЕТ носителя" in provenance), row
        else:
            assert ("E-" in provenance or "DERIVED" in provenance
                    or "OD-" in provenance), row


def test_t3_production_position_classes_are_frozen():
    import virtual_position as vp  # noqa: E402 (bootstrap conftest)
    assert vp.VirtualPosition.__dataclass_params__.frozen is True
    assert vp.PositionView.__dataclass_params__.frozen is True


def test_t3_context_readonly_rules_in_spec(spec_text):
    norm = _split_sections(spec_text)[
        "Normative Exit Family Contracts"]
    assert "НЕ МОЖЕТ изменить VirtualPosition" in norm
    assert "Никаких нулей-подмен" in norm or "нулей-подмен" in norm
    assert "INVALID_CONTEXT" in norm


# --- T4: Historical Context Safety ------------------------------------------


def test_t4_spec_no_lookahead_rules_explicit(spec_text):
    norm = _split_sections(spec_text)["Normative Exit Family Contracts"]
    assert "последовательность" in norm or "sequence" in norm
    assert "INSUFFICIENT_HISTORY" in norm
    assert "строго ПРЕДЫДУЩИЕ" in norm


def test_t4_production_bar_keys_exact_constant():
    from strategy_runtime import events as rt_events  # noqa: E402
    assert rt_events.BAR_KEYS == frozenset(
        {"open", "high", "low", "close", "volume"})


def _fixture_bar() -> dict:
    # NON-TRADING TEST FIXTURE — NO STRATEGY MEANING
    return {"open": 10.0, "high": 11.0, "low": 9.0, "close": 10.5,
            "volume": 100.0}


def _fixture_event_mapping(payload: dict) -> dict:
    # NON-TRADING TEST FIXTURE — NO STRATEGY MEANING
    return {
        "event_id": "evt_hep15_fixture_01",
        "event_type": "BAR_CLOSED",
        "instrument_id": "inst_demo_hep15",
        "event_time": "2026-01-01T00:00:00Z",
        "sequence_number": 1,
        "payload": payload,
        "source": "hep15_fixture_source",
        "execution_run_id": "run_hep15_fixture",
        "stream_epoch": 1,
    }


def test_t4_production_bar_closed_event_accepts_exact_schema():
    from strategy_runtime import events as rt_events  # noqa: E402
    event = rt_events.RuntimeEvent.from_mapping(
        _fixture_event_mapping({"bar": _fixture_bar()}))
    assert event.event_type is rt_events.RuntimeEventType.BAR_CLOSED


def test_t4_production_non_bar_events_constructible():
    # [PRODUCTION] CORRECTION-01 §6.8.1-A: реальный RuntimeEvent.from_mapping
    # принимает НЕ-барные события (MARKET_DATA_UPDATE, payload {"price"});
    # все 5 типов событий существуют в закрытом перечне (E-24) — именно
    # поэтому общая последовательность событий не является bar-счётчиком.
    from strategy_runtime import events as rt_events  # noqa: E402
    values = {t.value for t in rt_events.RuntimeEventType}
    assert values == {"MARKET_DATA_UPDATE", "BAR_CLOSED",
                      "SESSION_STARTED", "SESSION_ENDED",
                      "RESET_REQUESTED"}
    mapping = _fixture_event_mapping({"price": 10.5})
    mapping["event_type"] = "MARKET_DATA_UPDATE"
    event = rt_events.RuntimeEvent.from_mapping(mapping)
    assert event.event_type is         rt_events.RuntimeEventType.MARKET_DATA_UPDATE
    assert event.payload == {"price": 10.5}


def test_t4_production_bar_closed_rejects_unknown_payload_key():
    from strategy_runtime import events as rt_events  # noqa: E402
    from strategy_runtime.errors import InvalidEvent  # noqa: E402
    payload = {"bar": _fixture_bar(), "future_field": 1}
    with pytest.raises(InvalidEvent):
        rt_events.RuntimeEvent.from_mapping(_fixture_event_mapping(payload))


def test_t4_production_bar_closed_rejects_unknown_bar_key():
    from strategy_runtime import events as rt_events  # noqa: E402
    from strategy_runtime.errors import InvalidEvent  # noqa: E402
    bar = _fixture_bar()
    bar["trend_hint"] = 1.0  # NON-TRADING TEST FIXTURE
    with pytest.raises(InvalidEvent):
        rt_events.RuntimeEvent.from_mapping(
            _fixture_event_mapping({"bar": bar}))


def test_t4_spec_no_event_sequence_as_bar_count(spec_text):
    # [SPEC] CORRECTION-01: §6.8 присутствует; нормативный запрет §6.8.2
    # зафиксирован; дефектная формула отсутствует в тексте документа
    # (вне fenced-JSON). SPEC-проверка НЕ доказывает runtime-поведение —
    # для контракта см. contract simulation ниже.
    body = _text_without_fenced(spec_text)
    assert "### 6.8. Event Sequence и Closed-Bar Progression" in spec_text
    assert "6.8.2" in body
    assert ("НЕ ДОЛЖНА интерпретироваться как счётчик" in body)
    forbidden = ["разность sequence_number", "разности sequence_number",
                 "sequence-разниц", "bars_in_position = ",
                 "current_sequence_number", "opened_sequence_number"]
    hits = [p for p in forbidden if p in body]
    assert not hits, hits


class _BarProgressionContractSim:
    """КОНТРАКТНАЯ СИМУЛЯЦИЯ правил §6.8 — НЕ production-объект.

    NON-TRADING TEST FIXTURE — NO STRATEGY MEANING. Доказывает КОНТРАКТ:
    не-барные события двигают ТОЛЬКО порядок; прогрессию двигает ТОЛЬКО
    принятый qualifying BAR_CLOSED; дубликат не считает дважды. Носитель
    прогрессии в baseline отсутствует — FUTURE CONTRACT REQUIREMENT
    (§6.8.3); конвенция входного бара НЕ предполагается (OD-3).
    В production RESET завершает поток (E-16) — здесь RESET_REQUESTED
    показан только как не-барное событие, не двигающее прогрессию.
    """

    def __init__(self):
        self.event_seq = 0          # порядок событий: ЛЮБЫЕ принятые
        self.bar_progression = 0    # закрытая прогрессия: ТОЛЬКО BAR_CLOSED
        self.bar_increments = []    # какие типы двигали прогрессию
        self._seen_bar_event_ids = []

    def accept(self, event_type: str, event_id: str) -> str:
        if event_type == "BAR_CLOSED":
            if event_id in self._seen_bar_event_ids:
                return "duplicate"  # ни порядок, ни прогрессия
            self._seen_bar_event_ids.append(event_id)
        self.event_seq += 1         # порядок двигается любым принятым
        if event_type == "BAR_CLOSED":
            self.bar_progression += 1
            self.bar_increments.append(event_type)
            return "accepted_bar"
        return "accepted_non_bar"


def test_t4_bar_progression_contract_simulation_no_event_seq_as_bar_count():
    # [CONTRACT-SIM] 8-шаговый сценарий ТЗ коррекции §6.1/§6.8:
    # (1) якорь входа фиксирует ПОРЯДОК события входа (конвенция
    #     подсчёта — OD-3, в симуляции НЕ предполагается);
    # (2) несколько не-барных событий;
    # (3) общая последовательность событий растёт;
    # (4) закрытая bar-прогрессия НЕ растёт;
    # (5) валидный BAR_CLOSED — прогрессия растёт РОВНО на 1;
    # (6) дубликат BAR_CLOSED не двигает прогрессию дважды;
    # (7) ещё один BAR_CLOSED — ещё +1;
    # (8) не-барное событие двигает порядок, не прогрессию.
    sim = _BarProgressionContractSim()
    entry_anchor_event_seq = 1  # якорь входа: порядок события входа (E-77)
    for etype in ("MARKET_DATA_UPDATE", "MARKET_DATA_UPDATE",
                  "SESSION_STARTED", "RESET_REQUESTED"):
        outcome = sim.accept(etype, f"evt_sim_{sim.event_seq + 1:02d}")
        assert outcome == "accepted_non_bar"
    assert sim.event_seq == 4, sim.event_seq  # 4 принятых не-барных
    assert sim.bar_progression == 0, "не-барные события двинули прогрессию"
    assert sim.accept("BAR_CLOSED", "evt_sim_bar_01") == "accepted_bar"
    assert sim.bar_progression == 1
    assert sim.accept("BAR_CLOSED", "evt_sim_bar_01") == "duplicate"
    assert sim.bar_progression == 1 and sim.event_seq == 5
    assert sim.accept("BAR_CLOSED", "evt_sim_bar_02") == "accepted_bar"
    assert sim.bar_progression == 2
    assert sim.accept("SESSION_ENDED", "evt_sim_07") == "accepted_non_bar"
    assert sim.bar_progression == 2 and sim.event_seq == 7
    # ЯВНОЕ утверждение запрета: разность общей последовательности НЕ
    # равна счётчику закрытых баров и не может его подменять.
    event_seq_delta = sim.event_seq - entry_anchor_event_seq
    assert event_seq_delta != sim.bar_progression
    assert sim.bar_increments == ["BAR_CLOSED", "BAR_CLOSED"]


# --- T5: Stateful Safety -----------------------------------------------------


def test_t5_production_runtime_state_schema_constants():
    from strategy_runtime import state as rt_state  # noqa: E402
    from strategy_runtime import errors as rt_errors  # noqa: E402
    assert rt_state.RUNTIME_STATE_SCHEMA_VERSION == "runtime_state_v2"
    assert rt_state.RUNTIME_SNAPSHOT_SCHEMA_VERSION == "runtime_snapshot_v2"
    assert rt_errors.StateIntegrityError is not None
    assert rt_errors.StateVersionMismatch is not None


def test_t5_spec_stateful_contract_rules(spec_text):
    norm = _split_sections(spec_text)["Normative Exit Family Contracts"]
    assert "state_schema_version" in norm
    assert "block_instance_id" in norm
    assert "cross-position leakage невозможен" in norm
    assert "StateVersionMismatch" in norm


def test_t5_production_snapshot_envelope_roundtrip_tamper_and_version_mismatch():
    # [PRODUCTION] РЕАЛЬНАЯ RuntimeState/snapshot-механика baseline
    # (E-C3/E-C4): build -> validate roundtrip; любое повреждение контента
    # -> StateIntegrityError (штамп); легитимно проштампованный документ
    # со старой state-версией -> StateVersionMismatch. УРОВЕНЬ: RuntimeState.
    # ExitState exit-блоков НЕ существует — такие claim'ы не делаются
    # (см. test_t5_spec_exitstate_future_requirements_declared).
    from strategy_runtime import state as rt_state
    from strategy_runtime.errors import (  # noqa: E402
        StateIntegrityError, StateVersionMismatch)
    from validators.persistence import stamp_document  # noqa: E402
    state = rt_state.RuntimeState(state_version=1)  # NON-TRADING TEST FIXTURE
    identity = {"runtime_instance_id": "inst_demo_hep15_corr",
                "definition_sha256": "a" * 64,
                "profile_hash": "b" * 64}
    envelope = rt_state.build_snapshot_envelope(identity, "ACTIVE", state)
    identity_back, status, payload = rt_state.validate_snapshot_envelope(
        envelope)
    assert status == "ACTIVE"
    assert identity_back["runtime_instance_id"] ==         identity["runtime_instance_id"]
    assert payload["schema_version"] ==         rt_state.RUNTIME_STATE_SCHEMA_VERSION
    tampered = rt_state.jsonable_copy(envelope)
    tampered["state"]["events_processed"] = 999
    with pytest.raises(StateIntegrityError):
        rt_state.validate_snapshot_envelope(tampered)
    legacy = rt_state.jsonable_copy(envelope)
    legacy["state"]["schema_version"] = "runtime_state_v1"
    legacy.pop("content_sha256", None)
    with pytest.raises(StateVersionMismatch):
        rt_state.validate_snapshot_envelope(stamp_document(legacy))


def test_t5_spec_exitstate_future_requirements_declared(spec_text):
    # [SPEC] CORRECTION-01: ExitState exit-блоков НЕ заявляется
    # реализованным — явно помечен NOT_IMPLEMENTED — FUTURE CONTRACT
    # REQUIREMENT; FR-таблица §13 фиксирует будущие требования.
    body = _text_without_fenced(spec_text)
    assert "NOT_IMPLEMENTED — FUTURE CONTRACT REQUIREMENT" in body
    assert body.count("FUTURE CONTRACT REQUIREMENT") >= 3
    assert "FR-3" in body and "ExitState" in body


def _bar_progression_state_doc(instance_id: str, progression: int = 0,
                               last_bar_event_id=None) -> dict:
    """CONTRACT-SIM фикстура state-документа (ATD-5; NON-TRADING)."""
    return {"state_schema_version": "exit_bar_progression_v1",
            "block_instance_id": instance_id,
            "scope": "runtime_instance",
            "payload": {"bar_progression": progression,
                        "last_bar_event_id": last_bar_event_id}}


def _sim_apply_bar_event(doc: dict, event_id: str) -> dict:
    """CONTRACT-SIM: инкремент ТОЛЬКО по qualifying BAR_CLOSED;
    дубликат не инкрементирует дважды (idempotency)."""
    payload = doc["payload"]
    if payload["last_bar_event_id"] == event_id:
        return doc
    nxt = json.loads(json.dumps(doc))
    nxt["payload"]["bar_progression"] = payload["bar_progression"] + 1
    nxt["payload"]["last_bar_event_id"] = event_id
    return nxt


def _sim_require_binding(doc: dict, instance_id: str) -> None:
    """CONTRACT-SIM: защита от cross-instance/cross-position leakage
    (§6.4/ATD-5: state привязан к своему экземпляру)."""
    if doc["block_instance_id"] != instance_id:
        raise ValueError("state-документ чужого экземпляра (binding)")


def test_t5_bar_progression_state_contract_simulation():
    # [CONTRACT-SIM] Формат state-документа носителя закрытой прогрессии
    # (§6.8.3 вариант 3; ATD-5): binding, idempotency, replay, reset.
    # NON-TRADING TEST FIXTURE — NO STRATEGY MEANING; доказывает КОНТРАКТ
    # (не реализацию — носителя в baseline нет, FUTURE CONTRACT
    # REQUIREMENT; событийный дедуп протокола реализован — E-12).
    doc = _bar_progression_state_doc("blk_hep15_fixture")
    doc = _sim_apply_bar_event(doc, "evt_bar_01")
    doc = _sim_apply_bar_event(doc, "evt_bar_02")
    assert doc["payload"]["bar_progression"] == 2
    doc = _sim_apply_bar_event(doc, "evt_bar_02")  # дубликат
    assert doc["payload"]["bar_progression"] == 2
    with pytest.raises(ValueError):
        _sim_require_binding(doc, "blk_other_fixture")
    _sim_require_binding(doc, "blk_hep15_fixture")
    replay = _bar_progression_state_doc("blk_hep15_fixture")
    for eid in ("evt_bar_01", "evt_bar_02", "evt_bar_02"):
        replay = _sim_apply_bar_event(replay, eid)
    assert replay == doc, "replay дал иную прогрессию"
    reset = _bar_progression_state_doc("blk_hep15_fixture")
    assert reset["payload"]["bar_progression"] == 0
    assert reset["payload"]["last_bar_event_id"] is None


# --- T6: ExitResult Integrity ------------------------------------------------


def _evaluate_fixture(value):
    from decision_engine.logic_evaluator import (  # noqa: E402
        ExitLogicEvaluator)
    from decision_engine.decision_model import (  # noqa: E402
        ExitPartStatus)
    evaluator = ExitLogicEvaluator()
    exit_logic = {"rules": [{
        "rule_id": "rule_hep15_fixture",
        "instance_id": "blk_hep15_fixture",
        "priority": 1,
    }]}
    result = evaluator.evaluate(
        exit_logic,
        resolved_rule_outputs={"rule_hep15_fixture": "decl_fixture"},
        block_outputs={"blk_hep15_fixture": {"decl_fixture": value}},
    )
    return result, ExitPartStatus


def test_t6_production_bool_true_is_fired():
    result, ExitPartStatus = _evaluate_fixture(True)  # noqa: N806
    assert result.status == ExitPartStatus.FIRED.value
    assert result.fired_rules and result.primary_rule is not None


def test_t6_production_bool_false_is_not_fired():
    result, ExitPartStatus = _evaluate_fixture(False)  # noqa: N806
    assert result.status == ExitPartStatus.NOT_FIRED.value


def test_t6_production_non_bool_is_indeterminate_not_signal():
    result, ExitPartStatus = _evaluate_fixture(0.123456)  # noqa: N806
    # NON-TRADING TEST FIXTURE value — проверяется ТОЛЬКО типовая защита
    assert result.status == ExitPartStatus.INDETERMINATE.value
    trace_reasons = {t.get("reason") for t in result.trace}
    assert "EXIT_TYPE_MISMATCH" in trace_reasons, trace_reasons


def test_t6_production_missing_value_is_indeterminate_not_signal():
    result, ExitPartStatus = _evaluate_fixture(None)  # noqa: N806
    assert result.status == ExitPartStatus.INDETERMINATE.value
    trace_reasons = {t.get("reason") for t in result.trace}
    assert "EXIT_VALUE_MISSING" in trace_reasons, trace_reasons


def test_t6_spec_level_is_not_execution(spec_text):
    norm = _split_sections(spec_text)["Normative Exit Family Contracts"]
    assert "PROTECTIVE_LEVEL_UPDATED" in norm
    assert re.search(r"НИКОГДА\s+не\s+трактуется\s+как\s+исполнение",
                     norm)
    assert "INSUFFICIENT_DATA" in norm and "BLOCKED_EVALUATION" in norm


# --- T7: Virtual Execution Boundary -----------------------------------------


def test_t7_production_execution_disabled_module_constant():
    import historical_engine.virtual_integration as vi  # noqa: E402
    assert vi.EXECUTION_DISABLED is True


def test_t7_production_execution_config_default_false():
    from virtual_execution import models as ve_models  # noqa: E402
    names = {f.name: f for f in dc_fields(ve_models.ExecutionConfig)}
    assert names["execution_enabled"].default is False


def test_t7_production_virtual_run_config_has_no_execution_enabled():
    import dataclasses  # noqa: E402
    import historical_engine.virtual_integration as vi  # noqa: E402
    names = {f.name for f in dc_fields(vi.VirtualRunConfig)}
    assert "execution_enabled" not in names


def test_t7_source_static_no_network_or_broker_imports_in_he_surface():
    # [SOURCE-STATIC] Граница покрытия (CORRECTION-01 §6.3): сканируются
    # ТОЛЬКО пакеты HE-исполнительной поверхности (AST_SCAN_PACKAGES,
    # вкл. H2-подсистемы и durable_persistence). candidate/ — legacy-зона
    # прежнего бота с брокерскими импортами BY DESIGN — ВНЕ поверхности;
    # запрет НЕ декларируется репозиторий-тотальным. AST игнорирует
    # комментарии; распознаются `import X`, `from X import Y`, вложенные
    # пути (X.Y -> top-level X); относительные импорты (level>0) —
    # внутрипакетные, исключены.
    assert len(AST_SCAN_PACKAGES) >= 13
    assert "candidate" not in AST_SCAN_PACKAGES
    assert all((REPO_ROOT / p).exists() for p in AST_SCAN_PACKAGES)
    banned_hits = []
    scanned = 0
    for pkg in AST_SCAN_PACKAGES:
        pkg_path = REPO_ROOT / pkg
        for py in pkg_path.rglob("*.py"):
            if "tests" in py.parts or "/test_" in py.name:
                continue
            scanned += 1
            tree = ast.parse(py.read_text(encoding="utf-8",
                                          errors="replace"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".")[0]
                        if top in BANNED_TOP_MODULES:
                            banned_hits.append((str(py), alias.name))
                elif isinstance(node, ast.ImportFrom):
                    if node.level and node.level > 0:
                        continue  # относительный импорт — внутрипакетный
                    if node.module:
                        top = node.module.split(".")[0]
                        if top in BANNED_TOP_MODULES:
                            banned_hits.append((str(py), node.module))
    assert scanned > 50, scanned
    assert not banned_hits, banned_hits[:10]


# --- T8: Cross-Layer Consistency ---------------------------------------------


def _depgraph(spec_text):
    return _json_by_version(spec_text, DEPGRAPH_VERSION)


def test_t8_spec_actual_subgraph_acyclic(spec_text):
    graph = _depgraph(spec_text)
    nodes = set(graph["nodes"])
    adj = {}
    for e in graph["edges"]:
        assert e["from"] in nodes and e["to"] in nodes, e
        if e["kind"] == "actual":
            adj.setdefault(e["from"], []).append(e["to"])
    WHITE, GRAY, BLACK = 0, 1, 2
    color = {n: WHITE for n in nodes}

    def dfs(u):
        color[u] = GRAY
        for v in adj.get(u, ()):
            if color[v] == GRAY:
                raise AssertionError(f"цикл в actual-подграфе: {u}->{v}")
            if color[v] == WHITE:
                dfs(v)
        color[u] = BLACK

    for n in nodes:
        if color[n] == WHITE:
            dfs(n)


def test_t8_spec_proposal_dataflow_loop_disclosed(spec_text):
    graph = _depgraph(spec_text)
    proposals = [e for e in graph["edges"] if e["kind"] == "proposal"]
    assert proposals, "proposal-рёбра не описаны"
    cross = [e for e in proposals
             if e["to"] == "DecisionInputAdapter"]
    assert cross, "замыкающее proposal-ребро не описано"
    cross_layer = _split_sections(spec_text)["Cross-Layer Architecture"]
    assert "DATAFLOW-LOOP-DISCLOSURE" in cross_layer
    assert "frozen-commit" in cross_layer


def test_t8_spec_layer_table_complete(spec_text):
    cross_layer = _split_sections(spec_text)["Cross-Layer Architecture"]
    rows = _table_rows(cross_layer, "| Layer |")
    assert rows and rows[0] == ["Layer", "Receives", "Produces",
                                "Owns State", "Failure Behavior",
                                "Exit Family Relation"], rows[0]
    assert len(rows) >= 16, len(rows)
    for row in rows[1:]:
        assert len(row) == 6 and all(row), row


# --- T9: Seven Block Coverage ------------------------------------------------


def test_t9_block_cards_have_all_fields(spec_text):
    for i, b in enumerate(BLOCKS, start=1):
        card = _subsection(spec_text, f"B-{i} {b}")
        for field_name in BLOCK_FIELDS:
            assert f"**{field_name}**" in card, (b, field_name)


def test_t9_block_readiness_explicit(spec_text):
    for i, b in enumerate(BLOCKS, start=1):
        card = _subsection(spec_text, f"B-{i} {b}")
        m = re.search(r"\*\*Implementation Readiness\*\*:\s*([^\n]+)", card)
        assert m, b
        assert ("BLOCKED_BY_OD" in m.group(1)
                or "READY" in m.group(1)), (b, m.group(1))


def test_t9_owner_decisions_reference_known_ods(spec_text):
    known = {"OD-1", "OD-2", "OD-2b", "OD-3", "OD-4", "OD-5", "OD-6",
             "OD-7", "OD-8", "OD-9", "OD-10", "OD-11", "OD-12", "OD-13"}
    for i, b in enumerate(BLOCKS, start=1):
        card = _subsection(spec_text, f"B-{i} {b}")
        od_block = re.search(r"\*\*Owner Decisions\*\*:([^\n]+)", card)
        assert od_block, b
        for m in re.finditer(r"\bOD-\d+[ab]?\b", od_block.group(1)):
            assert m.group(0) in known, (b, m.group(0))


# --- T10: Regression Compatibility -------------------------------------------


def test_t10_regression_targets_exist():
    missing = [t for t in REGRESSION_TARGETS
               if not (REPO_ROOT / t).exists()]
    assert not missing, missing


def test_t10_regression_protocol_declared(spec_text):
    reg = _split_sections(spec_text)["Regression Results"]
    assert "РАЗДЕЛЬНО" in reg
    assert "hep15_regression" in reg or "PENDING_RUN" in reg or \
        '"run_id"' in reg


def test_t10_spec_file_is_allowed_new_artifact():
    # FILE 1 из ТЗ; данный модуль — FILE 2; никакие другие новые файлы
    # не требуются тестам (все проверки — чтение репозитория).
    assert SPEC_PATH.exists()
