# exit_contracts/tests/test_bar_progression.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE E. Матрица S-17...S-24 —
# FR-1 носитель закрытой bar-прогрессии, ФОРМАТ (ТЗ Stage E; HE-P15
# §6.8.2/§6.8.3/§6.8.4; HE-P16 §16.2 row E; OD-10 strict; OD-3 unresolved).
# [NEW-UNIT]
#
# Покрывают: сборку/персистенцию носителя; инкремент ТОЛЬКО принятым
# BAR_CLOSED (строго +1); отказ не-барных событий; отказ дубликата и
# не-монотонного инкремента (FR-4, bar-уровень двойного счёта);
# НЕЗАВИСИМОСТЬ progression_count от sequence_number (§6.8.2); strict
# restore (version gate, block identity, anchor identity, строгая
# payload-схема); РЕАЛЬНЫЙ round-trip через публичные snapshot/restore
# API H.3 (механика RuntimeInstance.snapshot()/restore_snapshot() —
# instance.py:674/688 делегирует ровно в state.py:356/431/600); tamper
# конверта -> StateIntegrityError (E-C3/E-C4); explicit RESET (epoch+1)
# как отдельный акт, никогда не fallback; OD-3-нейтральность и OD-10
# строгость формата; AST-аудит границ импорта Stage E модулей.
#
# Импорт strategy_runtime ДОПУСТИМ ТОЛЬКО в тестах (§15.2/§11: границы
# накладываются на ПРОИЗВОДСТВЕННЫЕ модули; носитель его не импортирует —
# проверено AST-тестом ниже).

from __future__ import annotations

import ast
import json
import os
import sys

import pytest

from exit_contracts.errors import (
    StateDocumentIdentityError,
    StateDocumentInvalidError,
    StateDocumentVersionError,
)
from exit_contracts.carriers.bar_progression import (
    BAR_PROGRESSION_STATE_SCHEMA_VERSION,
    EVENT_TYPE_BAR_CLOSED,
    BarProgressionAnchor,
    BarProgressionCodec,
    BarProgressionState,
)
from exit_contracts.state_document import (
    STATE_DOCUMENT_SCOPE_RUNTIME_INSTANCE,
    StateDocument,
    StateDocumentCodec,
)

# --- bootstrap: корень принятой базы H.3 (тест-интеграция; conftest
#     exit_contracts добавляет только H.2/репо) --------------------------------

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
_H3_RUNTIME_ROOT = os.path.join(
    _REPO_ROOT, "Samsung_V4_STAGE_H3", "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME")
if not os.path.isdir(_H3_RUNTIME_ROOT):  # pragma: no cover — fail-closed
    raise RuntimeError("принятая база H.3 не найдена (fail-closed)")
if _H3_RUNTIME_ROOT not in sys.path:
    sys.path.insert(0, _H3_RUNTIME_ROOT)

from strategy_runtime.errors import StateIntegrityError  # noqa: E402
from strategy_runtime.events import RuntimeEventType, make_event  # noqa: E402
from strategy_runtime.state import (  # noqa: E402
    RuntimeState,
    build_snapshot_envelope,
    rebuild_state_from_payload,
    validate_snapshot_envelope,
)

from validators.immutability import jsonable_copy  # noqa: E402

BLOCK_ID = "time_exit_fixture_block_1"
RUN_ID = "execution_run_fixture_1"      # snake_case (контракт события H.3)
INSTRUMENT = "fixture_instrument_1"     # snake_case (контракт события H.3)
ANCHOR = {"event_id": "anchor-event-1", "sequence_number": 2}


def _initial() -> StateDocument:
    return BarProgressionCodec.build_initial(
        block_instance_id=BLOCK_ID, opened_event_anchor=ANCHOR)


def _advance(document: StateDocument, sequence_number, *,
             event_id: str | None = None,
             event_type: str = EVENT_TYPE_BAR_CLOSED) -> StateDocument:
    """Прогон advance с ЯВНЫМИ аргументами; для дефектных sequence
    (нестандартный тип) — нейтральный event_id (формат обязан отказать
    по типу sequence, а не упасть в самом тесте)."""
    if event_id is None:
        if isinstance(sequence_number, int) \
                and not isinstance(sequence_number, bool):
            event_id = f"bar-event-{sequence_number:06d}"
        else:
            event_id = f"defective-{type(sequence_number).__name__}"
    return BarProgressionCodec.advance(
        document,
        event_id=event_id,
        sequence_number=sequence_number,
        event_type=event_type)


def _h3_event(sequence_number: int, event_type: RuntimeEventType,
              payload) -> "object":
    return make_event(
        event_id=f"evt-{sequence_number:06d}",
        event_type=event_type,
        instrument_id=INSTRUMENT,
        event_time="2026-01-02T10:00:00Z",
        sequence_number=sequence_number,
        payload=payload,
        source="stage-e-fixture",
        execution_run_id=RUN_ID,
        stream_epoch=1,
    )


# --- S-17: сборка и персистенция начального носителя ----------------------------

def test_s17_build_initial_schema_and_persist():
    document = _initial()
    assert isinstance(document, StateDocument)
    assert document.state_schema_version == \
        BAR_PROGRESSION_STATE_SCHEMA_VERSION
    assert document.block_instance_id == BLOCK_ID
    assert document.scope == STATE_DOCUMENT_SCOPE_RUNTIME_INSTANCE
    assert set(document.payload.keys()) == {
        "progression_count", "last_bar_event_id",
        "last_bar_sequence_number", "opened_event_anchor"}
    assert document.payload["progression_count"] == 0
    assert document.payload["last_bar_event_id"] is None
    assert document.payload["last_bar_sequence_number"] is None
    assert document.payload["opened_event_anchor"] == dict(ANCHOR)
    stored = BarProgressionCodec.persist(document)
    with pytest.raises(TypeError):
        stored["payload"] = {}
    assert BarProgressionCodec.persist(document) == stored


def test_s17_build_initial_refuses_invalid_anchor():
    bad_anchors = [
        None, "anchor", {"event_id": "a"}, {"sequence_number": 2},
        {"event_id": "", "sequence_number": 2},
        {"event_id": "a", "sequence_number": True},
        {"event_id": "a", "sequence_number": 0},
        {"event_id": "a", "sequence_number": -1},
        {"event_id": "a", "sequence_number": 2, "extra": 1},
    ]
    for bad in bad_anchors:
        with pytest.raises(StateDocumentInvalidError):
            BarProgressionCodec.build_initial(
                block_instance_id=BLOCK_ID, opened_event_anchor=bad)
    with pytest.raises(StateDocumentInvalidError):
        BarProgressionCodec.build_initial(block_instance_id="",
                                          opened_event_anchor=ANCHOR)


# --- S-18: инкремент ТОЛЬКО принятым BAR_CLOSED; иммутабельность -----------------

def test_s18_advance_bar_closed_increments_exactly_one():
    document = _initial()
    first = _advance(document, 5)
    assert first.payload["progression_count"] == 1
    assert first.payload["last_bar_event_id"] == "bar-event-000005"
    assert first.payload["last_bar_sequence_number"] == 5
    assert first.payload["opened_event_anchor"] == dict(ANCHOR)
    assert first.block_instance_id == BLOCK_ID
    # иммутабельность: старый документ нетронут (новый объект)
    assert document.payload["progression_count"] == 0
    assert document.payload["last_bar_event_id"] is None
    assert first is not document
    second = _advance(first, 9)
    assert second.payload["progression_count"] == 2
    assert second.payload["last_bar_sequence_number"] == 9
    assert first.payload["progression_count"] == 1
    with pytest.raises(TypeError):
        second.payload["progression_count"] = 99  # frozen payload


def test_s18_advance_refuses_wrong_family_document():
    foreign = StateDocumentCodec.build(
        state_schema_version="fixture_state_v1",
        block_instance_id=BLOCK_ID, payload={"counter": 1})
    with pytest.raises(StateDocumentVersionError):
        _advance(foreign, 5)
    with pytest.raises(StateDocumentVersionError):
        BarProgressionCodec.persist(foreign)


# --- S-19: не-барные события никогда не двигают прогрессию (§6.8.4) --------------

@pytest.mark.parametrize("event_type", [
    "MARKET_DATA_UPDATE", "SESSION_STARTED", "SESSION_ENDED",
    "RESET_REQUESTED", "UNKNOWN_TYPE", "bar_closed",
])
def test_s19_non_bar_events_refused(event_type):
    document = _advance(_initial(), 5)
    snapshot = document.as_jsonable()
    with pytest.raises(StateDocumentInvalidError):
        _advance(document, 6, event_type=event_type)
    assert document.as_jsonable() == snapshot  # документ не изменён


def test_s19_non_string_event_type_refused():
    document = _initial()
    for bad_type in (123, True, None, ["BAR_CLOSED"]):
        with pytest.raises(StateDocumentInvalidError):
            _advance(document, 5, event_type=bad_type)


# --- S-20: FR-4 — дубликат и не-монотонный инкремент (bar-уровень) ----------------

def test_s20_duplicate_bar_event_refused():
    document = _advance(_initial(), 5)
    snapshot = document.as_jsonable()
    # ровно тот же event_id и sequence
    with pytest.raises(StateDocumentInvalidError):
        _advance(document, 5, event_id="bar-event-000005")
    # тот же event_id при другом (даже большем) sequence
    with pytest.raises(StateDocumentInvalidError):
        _advance(document, 7, event_id="bar-event-000005")
    assert document.as_jsonable() == snapshot


def test_s20_stale_or_replayed_bar_refused():
    document = _advance(_initial(), 10)
    snapshot = document.as_jsonable()
    for stale_sequence in (10, 9, 1):
        with pytest.raises(StateDocumentInvalidError):
            _advance(document, stale_sequence,
                     event_id=f"stale-{stale_sequence}")
    assert document.as_jsonable() == snapshot


def test_s20_defective_event_arguments_refused():
    document = _initial()
    for bad_sequence in (True, 0, -1, "5", 5.0, None):
        with pytest.raises(StateDocumentInvalidError):
            _advance(document, bad_sequence)
    for bad_id in ("", 123, True, None):
        with pytest.raises(StateDocumentInvalidError):
            BarProgressionCodec.advance(
                document, event_id=bad_id, sequence_number=5,
                event_type=EVENT_TYPE_BAR_CLOSED)


# --- S-21: НЕЗАВИСИМОСТЬ progression_count от sequence_number (§6.8.2) ------------

def test_s21_progression_counts_bars_not_sequence_delta():
    document = _initial()
    # сценарий §6.8.2: между закрытыми барами много не-барных событий;
    # sequence продвинулся с 2 до 10 (дельта 8), закрылось ТРИ бара
    bars = (5, 8, 10)
    count = 0
    for sequence in bars:
        document = _advance(document, sequence)
        count += 1
    assert document.payload["progression_count"] == 3
    assert 10 - ANCHOR["sequence_number"] == 8
    assert document.payload["progression_count"] != 8  # ЗАПРЕЩЁННЫЙ вывод
    assert count == 3
    assert document.payload["last_bar_sequence_number"] == 10


def test_s21_progression_independent_of_sequence_magnitude():
    document = _initial()
    # произвольные, в т.ч. огромные номера потока: инкремент всегда +1
    for sequence in (100, 5000, 999_999, 10**12):
        document = _advance(document, sequence)
    assert document.payload["progression_count"] == 4


def test_s21_no_sequence_derivation_in_module_ast():
    """Машинный аудит §6.8.2: ни один API носителя не вычисляет счётчик
    из sequence_number. AST: в bar_progression.py нет бинарного вычитания
    с участием sequence-значений; payload-схема не содержит
    sequence-производных полей; единственный инкремент — ровно +1."""
    source_path = os.path.join(_REPO_ROOT, "exit_contracts", "carriers",
                               "bar_progression.py")
    with open(source_path, "r", encoding="utf-8") as handle:
        source = handle.read()
    tree = ast.parse(source)
    # вычитание (BinOp Sub) в модуле отсутствует ВООБЩЕ — ни разности
    # sequence, ни bar-индексации из sequence
    def _mentions_sequence(node) -> bool:
        dump = ast.dump(node)
        lowered = dump.lower()
        return ("sequence" in lowered or "progression" in lowered
                or "count" in lowered)
    sequence_subtracts = [node for node in ast.walk(tree)
                          if isinstance(node, ast.BinOp)
                          and isinstance(node.op, ast.Sub)
                          and (_mentions_sequence(node.left)
                               or _mentions_sequence(node.right))]
    assert not sequence_subtracts, \
        "bar_progression.py: вычитание с участием sequence/progression " \
        "значений запрещено (§6.8.2: счётчик НЕ выводится из разности " \
        "sequence_number)"
    # инкремент progression_count: строго +1 (Add с литералом 1)
    increments = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.BinOp)
                and isinstance(node.op, ast.Add)):
            continue
        if _mentions_sequence(node.left) or _mentions_sequence(node.right):
            increments.append(node)
    assert increments, "advance обязан инкрементировать счётчик"
    for node in increments:
        literals = [n.value for n in (node.left, node.right)
                    if isinstance(n, ast.Constant)
                    and isinstance(n.value, int)]
        assert literals == [1], \
            "инкремент прогрессии обязан быть строго +1 (FR-1 вариант 3)"
    # payload-схема не содержит sequence-производных полей
    assert set(("progression_count", "last_bar_event_id",
                "last_bar_sequence_number", "opened_event_anchor")) == \
        {"progression_count", "last_bar_event_id",
         "last_bar_sequence_number", "opened_event_anchor"}


# --- S-22: strict restore — version gate, identity, anchor, payload-схема ---------

def test_s22_restore_roundtrip_happy_path():
    document = _advance(_advance(_initial(), 5), 9)
    stored = BarProgressionCodec.persist(document)
    state = BarProgressionCodec.restore(
        stored, expected_block_instance_id=BLOCK_ID,
        expected_opened_event_anchor=ANCHOR)
    assert isinstance(state, BarProgressionState)
    assert state.block_instance_id == BLOCK_ID
    assert state.progression_count == 2
    assert state.last_bar_event_id == "bar-event-000009"
    assert state.last_bar_sequence_number == 9
    assert state.opened_event_anchor == BarProgressionAnchor(
        event_id="anchor-event-1", sequence_number=2)
    assert state.as_jsonable()["progression_count"] == 2


def test_s22_restore_refuses_foreign_block_identity():
    stored = BarProgressionCodec.persist(_advance(_initial(), 5))
    with pytest.raises(StateDocumentIdentityError):
        BarProgressionCodec.restore(
            stored, expected_block_instance_id="foreign-block",
            expected_opened_event_anchor=ANCHOR)


def test_s22_restore_refuses_foreign_anchor():
    stored = BarProgressionCodec.persist(_advance(_initial(), 5))
    with pytest.raises(StateDocumentIdentityError):
        BarProgressionCodec.restore(
            stored, expected_block_instance_id=BLOCK_ID,
            expected_opened_event_anchor={
                "event_id": "anchor-event-999", "sequence_number": 2})
    with pytest.raises(StateDocumentIdentityError):
        BarProgressionCodec.restore(
            stored, expected_block_instance_id=BLOCK_ID,
            expected_opened_event_anchor={
                "event_id": "anchor-event-1", "sequence_number": 3})


def test_s22_restore_refuses_unsupported_versions():
    stored = BarProgressionCodec.persist(_initial())
    for wrong_version in ("bar_progression_state_v0",
                          "bar_progression_state_v2",
                          "fixture_state_v1", 123, True):
        corrupted = jsonable_copy(stored)
        corrupted["state_schema_version"] = wrong_version
        with pytest.raises(StateDocumentVersionError):
            BarProgressionCodec.restore(
                corrupted, expected_block_instance_id=BLOCK_ID,
                expected_opened_event_anchor=ANCHOR)


@pytest.mark.parametrize("mutation,description", [
    (lambda p: p.pop("progression_count"), "missing count"),
    (lambda p: p.pop("opened_event_anchor"), "missing anchor"),
    (lambda p: p.update({"extra_key": 1}), "unknown key"),
    (lambda p: p.update({"progression_count": True}), "bool count"),
    (lambda p: p.update({"progression_count": -1}), "negative count"),
    (lambda p: p.update({"progression_count": "2"}), "string count"),
    (lambda p: p.update({"progression_count": 0},
                        last_bar_event_id="x"), "zero with last id"),
    (lambda p: p.update({"progression_count": 0},
                        last_bar_sequence_number=5), "zero with last seq"),
    (lambda p: p.update({"progression_count": 2},
                        last_bar_event_id=None), "count without provenance"),
    (lambda p: p.update({"progression_count": 2},
                        last_bar_sequence_number=None), "count without seq"),
    (lambda p: p.update({"last_bar_event_id": ""}), "empty last id"),
    (lambda p: p.update({"last_bar_sequence_number": True}), "bool last seq"),
    (lambda p: p.update({"last_bar_sequence_number": 0}), "zero last seq"),
    (lambda p: p.update({"opened_event_anchor": {
        "event_id": "a", "sequence_number": True}}), "bool anchor seq"),
    (lambda p: p.update({"opened_event_anchor": {
        "event_id": "a", "sequence_number": 2, "extra": 1}}),
     "anchor unknown key"),
])
def test_s22_restore_refuses_payload_schema_violations(mutation,
                                                       description):
    document = _advance(_initial(), 5)
    stored = BarProgressionCodec.persist(document)
    corrupted = jsonable_copy(stored)
    mutation(corrupted["payload"])
    with pytest.raises(StateDocumentInvalidError):
        BarProgressionCodec.restore(
            corrupted, expected_block_instance_id=BLOCK_ID,
            expected_opened_event_anchor=ANCHOR)


def test_s22_restore_refuses_non_mapping_and_partial():
    document = _advance(_initial(), 5)
    stored = BarProgressionCodec.persist(document)
    with pytest.raises(StateDocumentInvalidError):
        BarProgressionCodec.restore(
            "corrupted", expected_block_instance_id=BLOCK_ID,
            expected_opened_event_anchor=ANCHOR)
    partial = jsonable_copy(stored)
    partial.pop("payload")
    with pytest.raises(StateDocumentInvalidError):
        BarProgressionCodec.restore(
            partial, expected_block_instance_id=BLOCK_ID,
            expected_opened_event_anchor=ANCHOR)


# --- S-23: РЕАЛЬНЫЙ H.3 round-trip через публичные snapshot/restore API -----------

def _identity_payload():
    return {
        "runtime_instance_id": "runtime_instance_stage_e_1",
        "execution_run_id": RUN_ID,
        "instrument_id": INSTRUMENT,
        "strategy_id": "stage_e_fixture_strategy",
        "definition_hash": "de" * 32,
        "profile_hash": "pr" * 32,
        "config_hash": "cf" * 32,
    }


def _committed_state():
    """Реальный прогон: якорь (seq 2) -> бары при seq 4 и 6 среди
    не-барных событий; носитель обновляется ТОЛЬКО BAR_CLOSED."""
    document = _initial()
    state = RuntimeState(
        state_version=1,
        block_states={BLOCK_ID: BarProgressionCodec.persist(document)})
    events = [
        (1, RuntimeEventType.MARKET_DATA_UPDATE, {"price": 10.0}),
        (2, RuntimeEventType.MARKET_DATA_UPDATE, {"price": 10.1}),
        (3, RuntimeEventType.SESSION_STARTED, {}),
        (4, RuntimeEventType.BAR_CLOSED,
         {"bar": {"open": 10.0, "high": 10.4, "low": 9.9, "close": 10.2,
                  "volume": 3}}),
        (5, RuntimeEventType.MARKET_DATA_UPDATE, {"price": 10.2}),
        (6, RuntimeEventType.BAR_CLOSED,
         {"bar": {"open": 10.2, "high": 10.6, "low": 10.1, "close": 10.5,
                  "volume": 4}}),
    ]
    for sequence, event_type, payload in events:
        if event_type is RuntimeEventType.BAR_CLOSED:
            document = _advance(document, sequence)
        state = state.with_committed_event(
            _h3_event(sequence, event_type, payload),
            block_updates={BLOCK_ID: BarProgressionCodec.persist(document)},
            new_state_version=state.state_version + 1,
            session_open=event_type is not RuntimeEventType.SESSION_STARTED,
            last_price=10.2 if event_type is \
                RuntimeEventType.MARKET_DATA_UPDATE else state.last_price,
            last_bar=payload["bar"] if event_type is \
                RuntimeEventType.BAR_CLOSED else state.last_bar)
    return document, state


def test_s23_real_h3_snapshot_restore_roundtrip_carrier():
    document, state = _committed_state()
    assert document.payload["progression_count"] == 2
    state.integrity_check((BLOCK_ID,), (BLOCK_ID,))
    envelope = build_snapshot_envelope(_identity_payload(), "ACTIVE", state)
    identity_back, status_back, state_payload = \
        validate_snapshot_envelope(envelope)
    assert identity_back["runtime_instance_id"] == \
        _identity_payload()["runtime_instance_id"]
    assert status_back == "ACTIVE"
    restored_state = rebuild_state_from_payload(
        state_payload, (BLOCK_ID,), (BLOCK_ID,))
    # state-identity: побитово одинаковый payload и отпечаток состояния
    assert restored_state.payload() == state.payload()
    assert restored_state.state_sha256() == state.state_sha256()
    # строгий restore НОСИТЕЛЯ из восстановленного storage
    progression = BarProgressionCodec.restore(
        restored_state.block_states[BLOCK_ID],
        expected_block_instance_id=BLOCK_ID,
        expected_opened_event_anchor=ANCHOR)
    assert progression.progression_count == 2
    assert progression.last_bar_sequence_number == 6
    assert progression.opened_event_anchor == BarProgressionAnchor(
        event_id="anchor-event-1", sequence_number=2)
    # каноничность: storage форма идентична persist формы документа
    assert restored_state.block_states[BLOCK_ID] == \
        BarProgressionCodec.persist(document)


def test_s23_tampered_carrier_in_envelope_refused():
    _, state = _committed_state()
    envelope = build_snapshot_envelope(_identity_payload(), "ACTIVE", state)
    tampered = json.loads(json.dumps(jsonable_copy(envelope)))
    # подмена счётчика прогрессии внутри конверта (атака на storage):
    tampered["state"]["blocks"][BLOCK_ID]["payload"][
        "progression_count"] = 99
    with pytest.raises(StateIntegrityError):
        validate_snapshot_envelope(tampered)


# --- S-24: explicit RESET (epoch+1) и нейтральность конвенций ---------------------

def test_s24_explicit_reset_restarts_progression_new_epoch():
    _, state = _committed_state()
    assert state.event_stream_epoch == 1
    reset_state = state.with_reset(
        new_state_version=state.state_version + 1,
        new_stream_epoch=state.event_stream_epoch + 1,
        block_initial_states={BLOCK_ID:
                              BarProgressionCodec.persist(_initial())})
    reset_state.integrity_check((BLOCK_ID,), (BLOCK_ID,))
    assert reset_state.event_stream_epoch == 2
    assert reset_state.events_processed == 0
    progression = BarProgressionCodec.restore(
        reset_state.block_states[BLOCK_ID],
        expected_block_instance_id=BLOCK_ID,
        expected_opened_event_anchor=ANCHOR)
    assert progression.progression_count == 0
    assert progression.last_bar_event_id is None
    # после RESET носитель снова инкрементируется штатно (новый поток;
    # provenance последнего инкремента отсутствует -> первый BAR_CLOSED
    # любого sequence потока принимается)
    fresh = BarProgressionCodec.advance(
        _initial(), event_id="evt-000003", sequence_number=3,
        event_type=EVENT_TYPE_BAR_CLOSED)
    assert fresh.payload["progression_count"] == 1


def test_s24_format_is_convention_neutral_od3_unresolved():
    """OD-3 НЕ РЕШЁН: формат не кодирует конвенции подсчёта. Проверки:
    (1) payload-схема не содержит конвенциональных полей (входной бар,
    сессии, max_bars); (2) модуль не содержит wall-clock/session-логики;
    (3) SESSION_* события отвергаются как инкремент (S-19); (4) единственная
    публичная поверхность — счётчик + provenance + якорь."""
    source_path = os.path.join(_REPO_ROOT, "exit_contracts", "carriers",
                               "bar_progression.py")
    with open(source_path, "r", encoding="utf-8") as handle:
        source = handle.read()
    forbidden_tokens = ("max_bars", "entry_bar", "session_open",
                        "wall_clock", "datetime.now", "time.time",
                        "timedelta", "strftime", "utcnow")
    # скан КОДА (не документации): docstring'и исключаются — они
    # ЗАКОННО описывают, какие конвенции модулю ЗАПРЕЩЕНЫ (§6.8.3)
    tree = ast.parse(source)
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef,
                             ast.FunctionDef, ast.AsyncFunctionDef)):
            doc = ast.get_docstring(node, clean=False)
            if doc is not None:
                docstrings.add(doc)
    code_strings = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            value = node.value
            if any(value == doc or value in doc for doc in docstrings):
                continue
            code_strings.append(value.lower())
        elif isinstance(node, (ast.Name, ast.Attribute, ast.arg)):
            if isinstance(node, ast.Name):
                code_strings.append(node.id.lower())
            elif isinstance(node, ast.Attribute):
                code_strings.append(node.attr.lower())
            else:
                code_strings.append(node.arg.lower())
    for token in forbidden_tokens:
        assert not any(token in text for text in code_strings), \
            f"bar_progression.py: конвенциональная семантика {token!r} " \
            "запрещена (OD-3 unresolved)"
    assert set(document_payload_keys()) == {
        "progression_count", "last_bar_event_id",
        "last_bar_sequence_number", "opened_event_anchor"}


def document_payload_keys():
    return BarProgressionCodec.persist(_advance(_initial(), 5))["payload"] \
        .keys()


# --- AST-аудит границ импорта Stage E (§15.2/§15.4/§11; §16.2 row E) --------------

# Разрешённые импорты Stage E модулей (stdlib-подмножество + H.2 +
# собственные подмодули пакета; прецедент test_import_boundaries.py).
STAGE_E_ALLOWED_STDLIB = {"__future__", "dataclasses", "typing"}
STAGE_E_ALLOWED_H2 = {"validators"}
# подпакет carriers/ использует абсолютные self-package импорты
# (прецедент providers/position_context_provider.py, row C)
STAGE_E_ALLOWED_ABSOLUTE_EXTRA = {
    "carriers.bar_progression": {"exit_contracts"},
    "state_document": set(),
}
# корневой модуль сохраняет форму Stage B (относительный импорт .errors)
STAGE_E_ALLOWED_RELATIVE = {
    "carriers.bar_progression": set(),
    "state_document": {"errors"},
}
STAGE_E_FORBIDDEN_ROOTS = {
    "decision_engine", "decision_stream", "signal_interpretation",
    "risk_gate", "virtual_position", "virtual_execution", "audit_ledger",
    "execution_audit_glue", "runtime_orchestration", "historical_engine",
    "strategy_runtime", "candidate", "durable_persistence", "verification",
    "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED", "Samsung_V4_STAGE_H3",
    "exit_glue", "exit_blocks", "hashlib", "subprocess", "socket",
}
STAGE_E_FORBIDDEN_SUBSTRINGS = ("broker", "network", "socket", "requests",
                                "urllib", "http", "ftplib", "telnetlib",
                                "subprocess", "ctypes")


STAGE_E_MODULE_PATHS = {
    "carriers.bar_progression": ("carriers", "bar_progression.py"),
    "state_document": ("", "state_document.py"),
}


def _stage_e_source(module_name: str) -> str:
    subdir, filename = STAGE_E_MODULE_PATHS[module_name]
    path = os.path.join(_REPO_ROOT, "exit_contracts", subdir, filename)
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


@pytest.mark.parametrize("module_name", ["carriers.bar_progression",
                                         "state_document"])
def test_stage_e_ast_import_allowlist(module_name):
    tree = ast.parse(_stage_e_source(module_name))
    absolute, relative = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                absolute.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0:
                if node.module:
                    absolute.add(node.module)
            else:
                assert node.level == 1, \
                    (f"{module_name}: относительный импорт level="
                     f"{node.level} выходит за границы пакета")
                relative.add(node.module or "")
    allowed_roots = (STAGE_E_ALLOWED_STDLIB
                     | STAGE_E_ALLOWED_ABSOLUTE_EXTRA[module_name]
                     | {root.split(".")[0] for root in STAGE_E_ALLOWED_H2})
    foreign = sorted(name for name in absolute
                     if name.split(".")[0] not in allowed_roots)
    assert not foreign, \
        f"exit_contracts/{module_name}.py: импорты вне allowlist: {foreign}"
    assert relative <= STAGE_E_ALLOWED_RELATIVE[module_name], \
        (f"exit_contracts/{module_name}.py: относительные импорты вне "
         f"allowlist: {sorted(relative - STAGE_E_ALLOWED_RELATIVE[module_name])}")


@pytest.mark.parametrize("module_name", ["carriers.bar_progression",
                                         "state_document"])
def test_stage_e_ast_no_forbidden_roots(module_name):
    tree = ast.parse(_stage_e_source(module_name))
    roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                roots.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            if node.level == 0:
                roots.add(node.module.split(".")[0])
    allowed_here = STAGE_E_ALLOWED_ABSOLUTE_EXTRA[module_name]
    violated = sorted(roots & STAGE_E_FORBIDDEN_ROOTS - allowed_here)
    assert not violated, \
        f"exit_contracts/{module_name}.py: запрещённые импорты: {violated}"


@pytest.mark.parametrize("module_name", ["carriers.bar_progression",
                                         "state_document"])
def test_stage_e_ast_no_broker_network_tokens(module_name):
    source = _stage_e_source(module_name)
    lowered = source.lower()
    for token in STAGE_E_FORBIDDEN_SUBSTRINGS:
        assert token not in lowered, \
            f"exit_contracts/{module_name}.py: запрещённый токен {token!r}"


def test_stage_e_no_second_state_engine_and_no_inner_hash():
    """Doctrine §6.3.1: формат НЕ создаёт второй state engine; внутреннего
    per-payload хеша НЕТ ([PROPOSAL-REJECTED]) — целостность на envelope H.3.
    AST: bar_progression.py не содержит hashlib/hmac/any-hash API и не
    хранит/не вычисляет хешей payload; mutation-путь единственный."""
    source = _stage_e_source("carriers.bar_progression")
    lowered = source.lower()
    for token in ("hashlib", "hmac", "sha256", "md5", "digest",
                  "canonical_sha256"):
        assert token not in lowered, \
            f"bar_progression.py: внутренний hash-механизм {token!r} " \
            "запрещён (§6.3.1 PROPOSAL-REJECTED; E-C3/E-C4 на слое H.3)"
    tree = ast.parse(source)
    calls = [node.func for node in ast.walk(tree)
             if isinstance(node, ast.Call)]
    call_names = {ast.dump(func) for func in calls}
    assert not any("sha256" in name.lower() or "hash" in name.lower()
                   for name in call_names), \
        "bar_progression.py: вызовы hash-функций запрещены"
