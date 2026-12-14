# exit_contracts/tests/test_bar_progression.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE E — CORRECTION 01.
# Матрица S-17...S-24 + CORRECTION 01 (A-G) — FR-1 носитель закрытой
# bar-прогрессии, ФОРМАТ (ТЗ Correction 01 §3-§6; HE-P15 §6.8.2/§6.8.3/
# §6.8.4; HE-P16 §16.2 row E; OD-10 strict; OD-3 unresolved). [NEW-UNIT]
#
# CORRECTION 01 покрывает:
#   A. ПОЛНАЯ identity-привязка (carrier_identity: runtime_instance_id,
#      execution_run_id, instrument_id, stream_epoch + block_instance_id +
#      opened_event_anchor): несовпадение КАЖДОГО поля на advance и
#      restore -> typed refusal; отсутствие/лишние поля -> отказ;
#      bool-as-int -> отказ.
#   B. CALLER CERTIFICATION: advance принимает ТОЛЬКО CertifiedAcceptedEvent
#      (иммутабельный объект принятого события с acceptance_status);
#      rejected/чужой статус, malformed certification (dict/None), missing
#      certification -> отказ; документ не изменён ни при одном отказе.
#   C. ИДЕМПОТЕНТНОСТЬ: точный повтор последнего события -> no-op (тот же
#      документ, счётчик не растёт); тот же ID с другим sequence -> отказ;
#      тот же ID с другой identity -> отказ; старый дубликат (не последний)
#      -> отказ; out-of-order -> отказ; sequence gaps разрешены; идемпотентность
#      после persist/restore; отсутствие мутации при отказе.
#   D. СЧЁТЧИК: старт с нуля; строго +1 за qualifying BAR_CLOSED; дельта
#      sequence не влияет; огромный sequence не меняет размер инкремента;
#      restore не пересчитывает счётчик; AST-запрет выведения из sequence.
#   E. STREAM EPOCH: mismatch на advance/restore -> отказ; после явного
#      RESET (публичный H.3 with_reset, epoch+1) носитель новой эпохи
#      отказывает событиям старой эпохи; никакой автопереноса.
#   F. PERSISTENCE/H.3: РЕАЛЬНЫЙ round-trip через публичные API H.3
#      (RuntimeState -> build_snapshot_envelope -> validate ->
#      rebuild -> restore) на уровне [INTEGRATION-RuntimeState] (честная
#      маркировка: НЕ RuntimeInstance-стенд и НЕ production composition
#      root); tamper -> StateIntegrityError; чужая identity/эпоха -> отказ;
#      детерминированное повторное воспроизведение.
#   G. ARCHITECTURE: AST allowlist импортов (включая carriers/__init__.py);
#      запрещённые корни (strategy_runtime, historical_engine, exit_glue,
#      VPM/decision_engine, virtual_*, audit_ledger, execution_audit_glue,
#      broker/network); нет clock/random; нет второго state engine; нет
#      внутреннего payload-хеша; нет импортных циклов.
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
    CALLER_ACCEPTANCE_STATUS_ACCEPTED,
    EVENT_TYPE_BAR_CLOSED,
    BarProgressionAnchor,
    BarProgressionCodec,
    BarProgressionIdentity,
    BarProgressionState,
    CertifiedAcceptedEvent,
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
RUNTIME_ID = "runtime_instance_stage_e_1"
RUN_ID = "execution_run_fixture_1"      # snake_case (контракт события H.3)
INSTRUMENT = "fixture_instrument_1"     # snake_case (контракт события H.3)
EPOCH = 1
ANCHOR = {"event_id": "anchor-event-1", "sequence_number": 2}


def _identity_kwargs(**overrides) -> dict:
    """Полный корректный identity-набор сборки носителя (§A)."""
    kwargs = {
        "block_instance_id": BLOCK_ID,
        "runtime_instance_id": RUNTIME_ID,
        "execution_run_id": RUN_ID,
        "instrument_id": INSTRUMENT,
        "stream_epoch": EPOCH,
        "opened_event_anchor": dict(ANCHOR),
    }
    kwargs.update(overrides)
    return kwargs


def _initial(**overrides) -> StateDocument:
    return BarProgressionCodec.build_initial(**_identity_kwargs(**overrides))


def _certified(sequence_number, *, event_id=None, event_type=EVENT_TYPE_BAR_CLOSED,
               acceptance_status=CALLER_ACCEPTANCE_STATUS_ACCEPTED,
               runtime_instance_id=RUNTIME_ID, execution_run_id=RUN_ID,
               instrument_id=INSTRUMENT, stream_epoch=EPOCH):
    """CertifiedAcceptedEvent с корректными полями; дефектные sequence
    (нестандартный тип) получают нейтральный event_id, чтобы отказ
    произошёл по типу sequence, а не в самом тесте."""
    if event_id is None:
        if isinstance(sequence_number, int) \
                and not isinstance(sequence_number, bool):
            event_id = f"bar-event-{sequence_number:06d}"
        else:
            event_id = f"defective-{type(sequence_number).__name__}"
    return CertifiedAcceptedEvent(
        event_id=event_id,
        event_type=event_type,
        sequence_number=sequence_number,
        runtime_instance_id=runtime_instance_id,
        execution_run_id=execution_run_id,
        instrument_id=instrument_id,
        stream_epoch=stream_epoch,
        acceptance_status=acceptance_status)


def _advance(document: StateDocument, sequence_number, **kwargs) -> StateDocument:
    return BarProgressionCodec.advance(
        document, event=_certified(sequence_number, **kwargs))


def _restore(stored, **overrides) -> BarProgressionState:
    kwargs = _identity_kwargs(**overrides)
    return BarProgressionCodec.restore(
        stored,
        expected_block_instance_id=kwargs["block_instance_id"],
        expected_runtime_instance_id=kwargs["runtime_instance_id"],
        expected_execution_run_id=kwargs["execution_run_id"],
        expected_instrument_id=kwargs["instrument_id"],
        expected_stream_epoch=kwargs["stream_epoch"],
        expected_opened_event_anchor=kwargs["opened_event_anchor"])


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
        stream_epoch=EPOCH,
    )


def _identity_payload():
    return {
        "runtime_instance_id": RUNTIME_ID,
        "execution_run_id": RUN_ID,
        "instrument_id": INSTRUMENT,
        "strategy_id": "stage_e_fixture_strategy",
        "definition_hash": "de" * 32,
        "profile_hash": "pr" * 32,
        "config_hash": "cf" * 32,
    }


def _committed_state():
    """Реальный прогон: якорь (seq 2) -> бары при seq 4 и 6 среди
    не-барных событий; носитель обновляется ТОЛЬКО caller-certified
    BAR_CLOSED с ПОЛНЫМ identity-совпадением."""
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
            document = _advance(document, sequence,
                                event_id=f"evt-{sequence:06d}")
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


# --- S-17: сборка и персистенция начального носителя (полная identity) ---------

def test_s17_build_initial_schema_and_persist():
    document = _initial()
    assert isinstance(document, StateDocument)
    assert document.state_schema_version == \
        BAR_PROGRESSION_STATE_SCHEMA_VERSION
    assert document.block_instance_id == BLOCK_ID
    assert document.scope == STATE_DOCUMENT_SCOPE_RUNTIME_INSTANCE
    assert set(document.payload.keys()) == {
        "carrier_identity", "progression_count", "last_bar_event_id",
        "last_bar_sequence_number", "opened_event_anchor"}
    assert document.payload["progression_count"] == 0
    assert document.payload["last_bar_event_id"] is None
    assert document.payload["last_bar_sequence_number"] is None
    assert document.payload["opened_event_anchor"] == dict(ANCHOR)
    # ПОЛНАЯ identity-привязка в payload (Correction 01 §A)
    assert document.payload["carrier_identity"] == {
        "runtime_instance_id": RUNTIME_ID,
        "execution_run_id": RUN_ID,
        "instrument_id": INSTRUMENT,
        "stream_epoch": EPOCH,
    }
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
                **_identity_kwargs(opened_event_anchor=bad))


def test_s17_build_initial_refuses_defective_identity():
    """Correction 01 §A: сборка с дефектной identity невозможна — пустые
    строки, bool-as-int, не-строковые типы, нулевая/отрицательная эпоха."""
    bad_overrides = [
        {"block_instance_id": ""},
        {"block_instance_id": True},
        {"block_instance_id": None},
        {"runtime_instance_id": ""},
        {"runtime_instance_id": 123},
        {"runtime_instance_id": True},
        {"runtime_instance_id": None},
        {"execution_run_id": ""},
        {"execution_run_id": 123},
        {"execution_run_id": False},
        {"instrument_id": ""},
        {"instrument_id": 123},
        {"instrument_id": True},
        {"stream_epoch": 0},
        {"stream_epoch": -1},
        {"stream_epoch": True},
        {"stream_epoch": "1"},
        {"stream_epoch": 1.0},
        {"stream_epoch": None},
    ]
    for overrides in bad_overrides:
        with pytest.raises(StateDocumentInvalidError):
            BarProgressionCodec.build_initial(**_identity_kwargs(**overrides))


# --- S-18: инкремент ТОЛЬКО certified BAR_CLOSED; иммутабельность ---------------

def test_s18_advance_bar_closed_increments_exactly_one():
    document = _initial()
    first = _advance(document, 5)
    assert first.payload["progression_count"] == 1
    assert first.payload["last_bar_event_id"] == "bar-event-000005"
    assert first.payload["last_bar_sequence_number"] == 5
    assert first.payload["opened_event_anchor"] == dict(ANCHOR)
    assert first.payload["carrier_identity"] == {
        "runtime_instance_id": RUNTIME_ID,
        "execution_run_id": RUN_ID,
        "instrument_id": INSTRUMENT,
        "stream_epoch": EPOCH,
    }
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


# --- CORRECTION 01 B: caller certification ---------------------------------------
# Уровень: [NEW-UNIT]. Гарантия: инкремент возможен ТОЛЬКО при валидной
# certification (объект + accepted + BAR_CLOSED + identity) — и это
# контракт доверия между слоями, а НЕ криптографическое доказательство
# (см. заголовок модуля носителя).

def test_c01_b_certified_accepted_bar_closed_advances():
    document = _initial()
    advanced = _advance(document, 5)
    assert advanced.payload["progression_count"] == 1


def test_c01_b_non_accepted_status_refused():
    """rejected/pending/произвольный статус — отказ; документ не изменён."""
    document = _advance(_initial(), 5)
    snapshot = document.as_jsonable()
    for status in ("rejected", "pending", "ACCEPTED", "accepted ", "",
                   "accepted_by_default"):
        with pytest.raises(StateDocumentInvalidError):
            _advance(document, 6, acceptance_status=status)
    assert document.as_jsonable() == snapshot


def test_c01_b_non_bar_events_refused():
    """Сертифицированные принятые НЕ-барные события никогда не двигают
    прогрессию (§6.8.4)."""
    document = _advance(_initial(), 5)
    snapshot = document.as_jsonable()
    for event_type in ("MARKET_DATA_UPDATE", "SESSION_STARTED",
                       "SESSION_ENDED", "RESET_REQUESTED", "UNKNOWN_TYPE",
                       "bar_closed"):
        with pytest.raises(StateDocumentInvalidError):
            _advance(document, 6, event_type=event_type)
    assert document.as_jsonable() == snapshot


def test_c01_b_malformed_certification_refused():
    """Мalformed certification: не-CertifiedAcceptedEvent (dict с теми же
    ключами, None, строка) — отказ; duck-typing запрещён."""
    document = _initial()
    snapshot = document.as_jsonable()
    fake = {
        "event_id": "bar-event-000005", "event_type": EVENT_TYPE_BAR_CLOSED,
        "sequence_number": 5, "runtime_instance_id": RUNTIME_ID,
        "execution_run_id": RUN_ID, "instrument_id": INSTRUMENT,
        "stream_epoch": EPOCH,
        "acceptance_status": CALLER_ACCEPTANCE_STATUS_ACCEPTED,
    }
    for malformed in (fake, None, "BAR_CLOSED", 123, [], fake.keys()):
        with pytest.raises(StateDocumentInvalidError):
            BarProgressionCodec.advance(document, event=malformed)
    assert document.as_jsonable() == snapshot


def test_c01_b_certification_cannot_be_silently_defaulted():
    """Certification не подставляется молча: acceptance_status —
    обязательное поле без значения по умолчанию; попытка построить объект
    без статуса/с дефектными типами — TypeError на конструкции."""
    with pytest.raises(TypeError):
        CertifiedAcceptedEvent(
            event_id="bar-event-000005", event_type=EVENT_TYPE_BAR_CLOSED,
            sequence_number=5, runtime_instance_id=RUNTIME_ID,
            execution_run_id=RUN_ID, instrument_id=INSTRUMENT,
            stream_epoch=EPOCH)  # нет acceptance_status
    for bad in (
        dict(event_id="", sequence_number=5),
        dict(event_id=None, sequence_number=5),
        dict(event_id=123, sequence_number=5),
        dict(sequence_number=True),
        dict(sequence_number=0),
        dict(sequence_number=-3),
        dict(sequence_number="5"),
        dict(sequence_number=5.0),
        dict(sequence_number=None),
        dict(runtime_instance_id=""),
        dict(execution_run_id=""),
        dict(instrument_id=""),
        dict(stream_epoch=0),
        dict(stream_epoch=True),
        dict(stream_epoch="1"),
        dict(acceptance_status=""),
        dict(acceptance_status=None),
        dict(acceptance_status=123),
        dict(acceptance_status=True),
    ):
        with pytest.raises((TypeError, StateDocumentInvalidError)):
            CertifiedAcceptedEvent(
                event_id=bad.get("event_id", "bar-event-000005"),
                event_type=bad.get("event_type", EVENT_TYPE_BAR_CLOSED),
                sequence_number=bad.get("sequence_number", 5),
                runtime_instance_id=bad.get(
                    "runtime_instance_id", RUNTIME_ID),
                execution_run_id=bad.get("execution_run_id", RUN_ID),
                instrument_id=bad.get("instrument_id", INSTRUMENT),
                stream_epoch=bad.get("stream_epoch", EPOCH),
                acceptance_status=bad.get(
                    "acceptance_status",
                    CALLER_ACCEPTANCE_STATUS_ACCEPTED),
            )


def test_c01_b_certified_event_is_immutable():
    event = _certified(5)
    with pytest.raises(Exception):
        event.sequence_number = 6  # frozen dataclass
    with pytest.raises(Exception):
        event.acceptance_status = "rejected"
    assert event.as_jsonable()["sequence_number"] == 5
    assert event == _certified(5)
    assert event != _certified(6)


# --- CORRECTION 01 A: ПОЛНАЯ identity-привязка на advance -------------------------

@pytest.mark.parametrize("field", ["runtime_instance_id", "execution_run_id",
                                   "instrument_id", "stream_epoch"])
def test_c01_a_advance_foreign_identity_field_refused(field):
    """Каждое identity-поле события обязано ТОЧНО совпадать с носителем;
    несовпадение любого — typed refusal, документ не изменён."""
    document = _advance(_initial(), 5)
    snapshot = document.as_jsonable()
    foreign_values = {
        "runtime_instance_id": "runtime_instance_FOREIGN",
        "execution_run_id": "execution_run_FOREIGN",
        "instrument_id": "instrument_FOREIGN",
        "stream_epoch": EPOCH + 1,
    }
    with pytest.raises(StateDocumentIdentityError):
        _advance(document, 6, **{field: foreign_values[field]})
    assert document.as_jsonable() == snapshot


def test_c01_a_advance_foreign_epoch_refused_explicit():
    """Correction 01 §E: перенос состояния между эпохами запрещён —
    событие чужой эпохи не двигает прогрессию НИ при каком sequence."""
    document = _advance(_initial(), 5)
    snapshot = document.as_jsonable()
    # валидные, но ЧУЖИЕ эпохи -> identity-отказ на advance;
    # невалидная эпоха 0 отсекается ещё на конструкции события
    # (strict typing; покрыто в test_c01_b_certification_cannot_be_silently_defaulted)
    for bad_epoch in (EPOCH + 1, 999):
        with pytest.raises(StateDocumentIdentityError):
            _advance(document, 6, stream_epoch=bad_epoch)
    assert document.as_jsonable() == snapshot


# --- CORRECTION 01 C: идемпотентность и дубликаты ---------------------------------

def test_c01_c_exact_duplicate_is_noop():
    """Точный повтор последнего применённого события (тот же ID + тот же
    sequence + та же identity + accepted + BAR_CLOSED) — идемпотентный
    NO-OP: возвращается ТОТ ЖЕ документ, счётчик не растёт."""
    document = _advance(_advance(_initial(), 5), 9)
    snapshot = document.as_jsonable()
    result = _advance(document, 9, event_id="bar-event-000009")
    assert result is document                      # тот же логический документ
    assert result.payload["progression_count"] == 2  # НЕ увеличился
    assert result.payload["last_bar_event_id"] == "bar-event-000009"
    assert result.payload["last_bar_sequence_number"] == 9
    assert document.as_jsonable() == snapshot
    # идемпотентность идемпотентности: повтор no-op — снова no-op
    assert _advance(result, 9, event_id="bar-event-000009") is result


def test_c01_c_exact_duplicate_persisted_form_unchanged():
    stored_before = BarProgressionCodec.persist(_advance(_initial(), 5))
    # продолжение жизни документа после restore: загрузка StateDocument
    # (restore() даёт read-only представление; advance живёт на документе)
    document = StateDocumentCodec.load(
        stored_before,
        expected_schema_version=BAR_PROGRESSION_STATE_SCHEMA_VERSION,
        expected_block_instance_id=BLOCK_ID)
    noop = _advance(document, 5, event_id="bar-event-000005")
    assert noop is document
    assert noop.payload["progression_count"] == 1  # НЕ увеличился
    stored_after = BarProgressionCodec.persist(noop)
    assert stored_after == stored_before  # идемпотентность persist/restore


def test_c01_c_same_id_other_sequence_refused():
    document = _advance(_initial(), 5)
    snapshot = document.as_jsonable()
    for other_sequence in (6, 4, 10**6):
        with pytest.raises(StateDocumentInvalidError):
            _advance(document, other_sequence, event_id="bar-event-000005")
    assert document.as_jsonable() == snapshot


def test_c01_c_same_id_same_sequence_other_identity_refused():
    """Конфликтующий повтор: тот же event_id и sequence, но ЧУЖАЯ
    identity — отказ (не no-op)."""
    document = _advance(_initial(), 5)
    snapshot = document.as_jsonable()
    with pytest.raises(StateDocumentIdentityError):
        _advance(document, 5, event_id="bar-event-000005",
                 runtime_instance_id="runtime_instance_FOREIGN")
    with pytest.raises(StateDocumentIdentityError):
        _advance(document, 5, event_id="bar-event-000005",
                 stream_epoch=EPOCH + 1)
    assert document.as_jsonable() == snapshot


def test_c01_c_old_duplicate_after_newer_bar_refused():
    """Повтор более старого события, не являющегося последним применённым:
    sequence старого события <= последнего provenance -> отказ."""
    document = _initial()
    document = _advance(document, 5)
    document = _advance(document, 9)
    snapshot = document.as_jsonable()
    # точный повтор старого события (seq 5, его собственный ID)
    with pytest.raises(StateDocumentInvalidError):
        _advance(document, 5, event_id="bar-event-000005")
    # повтор старого события с чужим ID на его sequence
    with pytest.raises(StateDocumentInvalidError):
        _advance(document, 5, event_id="replay-of-old")
    assert document.as_jsonable() == snapshot


def test_c01_c_out_of_order_refused():
    document = _advance(_advance(_initial(), 10), 20)
    snapshot = document.as_jsonable()
    for stale_sequence in (20, 19, 1):
        with pytest.raises(StateDocumentInvalidError):
            _advance(document, stale_sequence,
                     event_id=f"stale-{stale_sequence}")
    assert document.as_jsonable() == snapshot


def test_c01_c_sequence_gap_allowed():
    """Sequence gaps разрешены: разность sequence не используется."""
    document = _initial()
    for sequence in (5, 500, 50_000, 5_000_000):
        document = _advance(document, sequence)
    assert document.payload["progression_count"] == 4
    assert document.payload["last_bar_sequence_number"] == 5_000_000


def test_c01_c_refusal_never_mutates_state():
    """Отсутствие побочных эффектов: при ЛЮБОМ отказе документ и его
    persisted-форма не изменяются."""
    document = _advance(_advance(_initial(), 5), 9)
    stored_before = BarProgressionCodec.persist(document)
    refusals = [
        lambda: _advance(document, 9, event_id="bar-event-000009",
                         acceptance_status="rejected"),
        lambda: _advance(document, 9, event_id="bar-event-000009",
                         event_type="MARKET_DATA_UPDATE"),
        lambda: _advance(document, 9, event_id="bar-event-000009",
                         runtime_instance_id="foreign-runtime"),
        lambda: _advance(document, 8, event_id="bar-event-000008"),
        lambda: _advance(document, 5, event_id="bar-event-000005"),
        lambda: _advance(document, 9, event_id="bar-event-000009",
                         instrument_id="foreign-instrument"),
    ]
    for refusal in refusals:
        with pytest.raises((StateDocumentInvalidError,
                            StateDocumentIdentityError)):
            refusal()
    assert BarProgressionCodec.persist(document) == stored_before
    assert document.as_jsonable()["payload"]["progression_count"] == 2


# --- S-20 (legacy, переосмыслен Correction 01): типовые дефекты событий ------------

def test_s20_defective_event_arguments_refused():
    """Дефектные события не проходят конструкцию certification (strict
    typing; bool не принимается вместо int)."""
    for bad_sequence in (True, 0, -1, "5", 5.0, None):
        with pytest.raises((TypeError, StateDocumentInvalidError)):
            _certified(bad_sequence)
    for bad_id in ("", 123, True, None):
        with pytest.raises((TypeError, StateDocumentInvalidError)):
            CertifiedAcceptedEvent(
                event_id=bad_id, event_type=EVENT_TYPE_BAR_CLOSED,
                sequence_number=5, runtime_instance_id=RUNTIME_ID,
                execution_run_id=RUN_ID, instrument_id=INSTRUMENT,
                stream_epoch=EPOCH,
                acceptance_status=CALLER_ACCEPTANCE_STATUS_ACCEPTED)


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


def test_s21_progression_count_starts_at_zero_and_is_stored():
    document = _initial()
    assert document.payload["progression_count"] == 0
    stored = BarProgressionCodec.persist(document)
    assert stored["payload"]["progression_count"] == 0


def test_s21_restore_does_not_recompute_count():
    """Restore восстанавливает сохранённый счётчик БЕЗ пересчёта из
    sequence: разность sequence не вычисляется ни одним путём."""
    document = _initial()
    for sequence in (100, 200, 300):
        document = _advance(document, sequence)
    stored = BarProgressionCodec.persist(document)
    restored = _restore(stored)
    assert restored.progression_count == 3      # сохранённое значение
    assert restored.last_bar_sequence_number == 300
    # 300 - 2 (якорь) = 298 != 3: пересчёт из sequence отсутствует
    assert 300 - ANCHOR["sequence_number"] != restored.progression_count


def test_s21_no_sequence_derivation_in_module_ast():
    """Машинный аудит §6.8.2: ни один API носителя не вычисляет счётчик
    из sequence_number. AST: в bar_progression.py нет бинарного вычитания
    с участием sequence-значений; инкремент — строго литерал 1."""
    source_path = os.path.join(_REPO_ROOT, "exit_contracts", "carriers",
                               "bar_progression.py")
    with open(source_path, "r", encoding="utf-8") as handle:
        source = handle.read()
    tree = ast.parse(source)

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
    expected_keys = {"carrier_identity", "progression_count",
                     "last_bar_event_id", "last_bar_sequence_number",
                     "opened_event_anchor"}
    assert set(document_payload_keys()) == expected_keys


def document_payload_keys():
    return BarProgressionCodec.persist(_advance(_initial(), 5))["payload"] \
        .keys()


# --- S-22: strict restore — version gate, identity, якорь, payload-схема ----------

def test_s22_restore_roundtrip_happy_path():
    document = _advance(_advance(_initial(), 5), 9)
    stored = BarProgressionCodec.persist(document)
    state = _restore(stored)
    assert isinstance(state, BarProgressionState)
    assert state.block_instance_id == BLOCK_ID
    # ПОЛНАЯ identity в восстановленном состоянии (Correction 01 §A)
    assert state.runtime_instance_id == RUNTIME_ID
    assert state.execution_run_id == RUN_ID
    assert state.instrument_id == INSTRUMENT
    assert state.stream_epoch == EPOCH
    assert state.progression_count == 2
    assert state.last_bar_event_id == "bar-event-000009"
    assert state.last_bar_sequence_number == 9
    assert state.opened_event_anchor == BarProgressionAnchor(
        event_id="anchor-event-1", sequence_number=2)
    assert state.as_jsonable()["progression_count"] == 2
    assert state.as_jsonable()["stream_epoch"] == EPOCH


def test_s22_restore_refuses_foreign_block_identity():
    stored = BarProgressionCodec.persist(_advance(_initial(), 5))
    with pytest.raises(StateDocumentIdentityError):
        _restore(stored, block_instance_id="foreign-block")


@pytest.mark.parametrize("field,foreign", [
    ("runtime_instance_id", "runtime_instance_FOREIGN"),
    ("execution_run_id", "execution_run_FOREIGN"),
    ("instrument_id", "instrument_FOREIGN"),
    ("stream_epoch", 2),
])
def test_c01_a_restore_foreign_identity_field_refused(field, foreign):
    """Correction 01 §A/§E: restore продолжит состояние ТОЛЬКО при точном
    совпадении ВСЕХ identity-полей; чужой runtime / execution run /
    инструмент / эпоха — typed refusal."""
    stored = BarProgressionCodec.persist(_advance(_initial(), 5))
    with pytest.raises(StateDocumentIdentityError):
        _restore(stored, **{field: foreign})


def test_s22_restore_refuses_foreign_anchor():
    stored = BarProgressionCodec.persist(_advance(_initial(), 5))
    with pytest.raises(StateDocumentIdentityError):
        _restore(stored, opened_event_anchor={
            "event_id": "anchor-event-999", "sequence_number": 2})
    with pytest.raises(StateDocumentIdentityError):
        _restore(stored, opened_event_anchor={
            "event_id": "anchor-event-1", "sequence_number": 3})


def test_s22_restore_refuses_unsupported_versions():
    """OD-10: строгая политика версий. Формат v1 (до Correction 01) и
    любая другая старая/новая версия — отказ БЕЗ миграции."""
    stored = BarProgressionCodec.persist(_initial())
    for wrong_version in ("bar_progression_state_v0",
                          "bar_progression_state_v1",
                          "bar_progression_state_v3",
                          "fixture_state_v1", 123, True):
        corrupted = jsonable_copy(stored)
        corrupted["state_schema_version"] = wrong_version
        with pytest.raises(StateDocumentVersionError):
            _restore(corrupted)


@pytest.mark.parametrize("mutation,description", [
    (lambda p: p.pop("progression_count"), "missing count"),
    (lambda p: p.pop("carrier_identity"), "missing identity"),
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
    (lambda p: p.update({"carrier_identity": 5}), "identity not mapping"),
    (lambda p: p["carrier_identity"].pop("runtime_instance_id"),
     "identity missing runtime"),
    (lambda p: p["carrier_identity"].pop("stream_epoch"),
     "identity missing epoch"),
    (lambda p: p["carrier_identity"].pop("execution_run_id"),
     "identity missing run"),
    (lambda p: p["carrier_identity"].pop("instrument_id"),
     "identity missing instrument"),
    (lambda p: p["carrier_identity"].update({"extra": 1}),
     "identity unknown key"),
    (lambda p: p["carrier_identity"].update({"runtime_instance_id": ""}),
     "identity empty runtime"),
    (lambda p: p["carrier_identity"].update({"execution_run_id": ""}),
     "identity empty run"),
    (lambda p: p["carrier_identity"].update({"instrument_id": ""}),
     "identity empty instrument"),
    (lambda p: p["carrier_identity"].update({"stream_epoch": True}),
     "identity bool epoch"),
    (lambda p: p["carrier_identity"].update({"stream_epoch": 0}),
     "identity zero epoch"),
    (lambda p: p["carrier_identity"].update({"stream_epoch": "1"}),
     "identity string epoch"),
])
def test_s22_restore_refuses_payload_schema_violations(mutation,
                                                       description):
    document = _advance(_initial(), 5)
    stored = BarProgressionCodec.persist(document)
    corrupted = jsonable_copy(stored)
    mutation(corrupted["payload"])
    with pytest.raises(StateDocumentInvalidError):
        _restore(corrupted)


def test_s22_restore_refuses_non_mapping_and_partial():
    document = _advance(_initial(), 5)
    stored = BarProgressionCodec.persist(document)
    with pytest.raises(StateDocumentInvalidError):
        _restore("corrupted")
    partial = jsonable_copy(stored)
    partial.pop("payload")
    with pytest.raises(StateDocumentInvalidError):
        _restore(partial)


# --- S-23: РЕАЛЬНЫЙ H.3 round-trip через публичные snapshot/restore API -----------
# Уровень доказательства: [INTEGRATION-RuntimeState] — публичные API
# RuntimeState/state.py (with_committed_event, build_snapshot_envelope,
# validate_snapshot_envelope, rebuild_state_from_payload). RuntimeInstance
# делегирует ровно в эти функции; полноценный RuntimeInstance-стенд и
# production composition root НЕ задействованы (честная маркировка).

def test_s23_real_h3_snapshot_restore_roundtrip_carrier():
    document, state = _committed_state()
    assert document.payload["progression_count"] == 2
    assert state.event_stream_epoch == EPOCH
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
    # строгий restore НОСИТЕЛЯ из восстановленного storage (полная identity)
    progression = _restore(restored_state.block_states[BLOCK_ID])
    assert progression.progression_count == 2
    assert progression.last_bar_sequence_number == 6
    assert progression.runtime_instance_id == RUNTIME_ID
    assert progression.execution_run_id == RUN_ID
    assert progression.instrument_id == INSTRUMENT
    assert progression.stream_epoch == EPOCH
    assert progression.opened_event_anchor == BarProgressionAnchor(
        event_id="anchor-event-1", sequence_number=2)
    # каноничность: storage форма идентична persist формы документа
    assert restored_state.block_states[BLOCK_ID] == \
        BarProgressionCodec.persist(document)
    # идемпотентность после H.3 restore: точный повтор последнего события
    # -> no-op
    noop = _advance(document, 6, event_id="evt-000006")
    assert noop is document


def test_s23_tampered_carrier_in_envelope_refused():
    _, state = _committed_state()
    envelope = build_snapshot_envelope(_identity_payload(), "ACTIVE", state)
    tampered = json.loads(json.dumps(jsonable_copy(envelope)))
    # подмена счётчика прогрессии внутри конверта (атака на storage):
    tampered["state"]["blocks"][BLOCK_ID]["payload"][
        "progression_count"] = 99
    with pytest.raises(StateIntegrityError):
        validate_snapshot_envelope(tampered)
    # подмена identity-блока носителя внутри конверта — тоже tamper:
    envelope2 = build_snapshot_envelope(_identity_payload(), "ACTIVE", state)
    tampered2 = json.loads(json.dumps(jsonable_copy(envelope2)))
    tampered2["state"]["blocks"][BLOCK_ID]["payload"]["carrier_identity"][
        "stream_epoch"] = 2
    with pytest.raises(StateIntegrityError):
        validate_snapshot_envelope(tampered2)


def test_s23_restore_from_snapshot_refuses_foreign_identity():
    _, state = _committed_state()
    envelope = build_snapshot_envelope(_identity_payload(), "ACTIVE", state)
    _, _, state_payload = validate_snapshot_envelope(envelope)
    restored_state = rebuild_state_from_payload(
        state_payload, (BLOCK_ID,), (BLOCK_ID,))
    stored = restored_state.block_states[BLOCK_ID]
    # чужая identity/эпоха в restore поверх реального H.3 snapshot — отказ
    with pytest.raises(StateDocumentIdentityError):
        _restore(stored, runtime_instance_id="runtime_instance_FOREIGN")
    with pytest.raises(StateDocumentIdentityError):
        _restore(stored, stream_epoch=EPOCH + 1)


def test_s23_deterministic_replay_produces_identical_payload():
    """Детерминированное повторное воспроизведение: тот же поток
    certified-событий на новом носителе той же identity даёт
    побитово идентичную persisted-форму (без wall-clock/random)."""
    first = _initial()
    for sequence in (4, 6, 11):
        first = _advance(first, sequence, event_id=f"evt-{sequence:06d}")
    second = _initial()
    for sequence in (4, 6, 11):
        second = _advance(second, sequence, event_id=f"evt-{sequence:06d}")
    assert BarProgressionCodec.persist(first) == \
        BarProgressionCodec.persist(second)
    # повтор уже применённого потока на итоговом документе: последний
    # бар — no-op, старые бары — отказ; счётчик не растёт
    assert _advance(first, 11, event_id="evt-000011") is first
    with pytest.raises(StateDocumentInvalidError):
        _advance(first, 4, event_id="evt-000004")


# --- S-24: explicit RESET (epoch+1) и нейтральность конвенций ---------------------

def test_s24_explicit_reset_restarts_progression_new_epoch():
    """Явный RESET — отдельный акт публичной инфраструктуры H.3
    (with_reset, epoch+1); носитель новой эпохи строится build_initial'ом
    с identity НОВОЙ эпохи; carrier сам не содержит reset-пути."""
    _, state = _committed_state()
    assert state.event_stream_epoch == EPOCH
    reset_state = state.with_reset(
        new_state_version=state.state_version + 1,
        new_stream_epoch=state.event_stream_epoch + 1,
        block_initial_states={BLOCK_ID:
                              BarProgressionCodec.persist(
                                  _initial(stream_epoch=EPOCH + 1))})
    reset_state.integrity_check((BLOCK_ID,), (BLOCK_ID,))
    assert reset_state.event_stream_epoch == EPOCH + 1
    assert reset_state.events_processed == 0
    progression = _restore(reset_state.block_states[BLOCK_ID],
                           stream_epoch=EPOCH + 1)
    assert progression.progression_count == 0
    assert progression.last_bar_event_id is None
    assert progression.stream_epoch == EPOCH + 1
    # после RESET носитель новой эпохи инкрементируется штатно событиями
    # НОВОЙ эпохи (новый поток)
    fresh = _advance(_initial(stream_epoch=EPOCH + 1), 3,
                     event_id="evt-000003", stream_epoch=EPOCH + 1)
    assert fresh.payload["progression_count"] == 1


def test_s24_new_epoch_carrier_refuses_old_epoch_events():
    """Correction 01 §E: носитель новой эпохи отказывает событиям старой
    эпохи; никакой автопереноса состояния между эпохами."""
    fresh = _initial(stream_epoch=EPOCH + 1)
    snapshot = fresh.as_jsonable()
    with pytest.raises(StateDocumentIdentityError):
        _advance(fresh, 3, event_id="evt-000003", stream_epoch=EPOCH)
    # носитель СТАРОЙ эпохи не восстанавливается с ожиданием новой
    stored_old = BarProgressionCodec.persist(_advance(_initial(), 5))
    with pytest.raises(StateDocumentIdentityError):
        _restore(stored_old, stream_epoch=EPOCH + 1)
    assert fresh.as_jsonable() == snapshot


def test_s24_format_is_convention_neutral_od3_unresolved():
    """OD-3 НЕ РЕШЁН: формат не кодирует конвенции подсчёта. Проверки:
    (1) payload-схема не содержит конвенциональных полей (входной бар,
    сессии, max_bars); (2) модуль не содержит wall-clock/session-логики;
    (3) SESSION_* события отвергаются как инкремент; (4) единственная
    публичная поверхность — счётчик + provenance + identity + якорь."""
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
        "carrier_identity", "progression_count", "last_bar_event_id",
        "last_bar_sequence_number", "opened_event_anchor"}


# --- ARCHITECTURE: AST-аудит границ импорта Stage E (§15.2/§15.4/§11) -------------

# Разрешённые импорты Stage E модулей (stdlib-подмножество + H.2 +
# собственные подмодули пакета; прецедент test_import_boundaries.py).
STAGE_E_ALLOWED_STDLIB = {"__future__", "dataclasses", "typing"}
STAGE_E_ALLOWED_H2 = {"validators"}
# подпакет carriers/ использует абсолютные self-package импорты
# (прецедент providers/position_context_provider.py, row C)
STAGE_E_ALLOWED_ABSOLUTE_EXTRA = {
    "carriers.bar_progression": {"exit_contracts"},
    "carriers.__init__": set(),
    "state_document": set(),
}
# корневой модуль сохраняет форму Stage B (относительный импорт .errors)
STAGE_E_ALLOWED_RELATIVE = {
    "carriers.bar_progression": set(),
    "carriers.__init__": {"bar_progression"},
    "state_document": {"errors"},
}
STAGE_E_FORBIDDEN_ROOTS = {
    "decision_engine", "decision_stream", "signal_interpretation",
    "risk_gate", "virtual_position", "virtual_execution", "audit_ledger",
    "execution_audit_glue", "runtime_orchestration", "historical_engine",
    "strategy_runtime", "candidate", "durable_persistence", "verification",
    "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED", "Samsung_V4_STAGE_H3",
    "exit_glue", "exit_blocks", "hashlib", "subprocess", "socket", "random",
}
STAGE_E_FORBIDDEN_SUBSTRINGS = ("broker", "network", "socket", "requests",
                                "urllib", "http", "ftplib", "telnetlib",
                                "subprocess", "ctypes")


STAGE_E_MODULE_PATHS = {
    "carriers.bar_progression": ("carriers", "bar_progression.py"),
    "carriers.__init__": ("carriers", "__init__.py"),
    "state_document": ("", "state_document.py"),
}


def _stage_e_source(module_name: str) -> str:
    subdir, filename = STAGE_E_MODULE_PATHS[module_name]
    path = os.path.join(_REPO_ROOT, "exit_contracts", subdir, filename)
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


@pytest.mark.parametrize("module_name", ["carriers.bar_progression",
                                         "carriers.__init__",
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
                    "глубокие относительные импорты запрещены"
                relative.add(node.module or "")
            for alias in node.names:
                assert alias.name != "*", \
                    "звёздочные импорты запрещены"
    allowed_roots = (STAGE_E_ALLOWED_STDLIB
                     | {root.split(".")[0]
                        for root in STAGE_E_ALLOWED_H2}
                     | {root.split(".")[0]
                        for root in STAGE_E_ALLOWED_ABSOLUTE_EXTRA[module_name]})
    unexpected = sorted(name for name in absolute
                        if name.split(".")[0] not in allowed_roots)
    assert not unexpected, \
        f"exit_contracts/{module_name}: импорты вне allowlist: " \
        f"{unexpected}"
    unexpected_relative = relative - STAGE_E_ALLOWED_RELATIVE[module_name]
    assert not unexpected_relative, \
        f"{module_name}: относительные импорты вне allowlist: " \
        f"{sorted(unexpected_relative)}"


@pytest.mark.parametrize("module_name", ["carriers.bar_progression",
                                         "carriers.__init__",
                                         "state_document"])
def test_stage_e_ast_no_forbidden_roots(module_name):
    tree = ast.parse(_stage_e_source(module_name))
    roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                roots.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.level == 0 \
                and node.module:
            roots.add(node.module.split(".")[0])
    forbidden = roots & STAGE_E_FORBIDDEN_ROOTS
    assert not forbidden, \
        f"{module_name}: запрещённые импортные корни: {sorted(forbidden)}"


@pytest.mark.parametrize("module_name", ["carriers.bar_progression",
                                         "carriers.__init__",
                                         "state_document"])
def test_stage_e_ast_no_broker_network_tokens(module_name):
    source = _stage_e_source(module_name)
    lowered = source.lower()
    for token in STAGE_E_FORBIDDEN_SUBSTRINGS:
        assert token not in lowered, \
            f"exit_contracts/{module_name}: запрещённый токен " \
            f"{token!r} в исходнике"


def test_stage_e_no_second_state_engine_and_no_inner_hash():
    """(1) НЕТ внутреннего hash-механизма (§6.3.1 PROPOSAL-REJECTED;
    целостность на envelope H.3); (2) НЕТ второго state engine (формат
    не хранит глобальное состояние, только форматные функции)."""
    for module_name in STAGE_E_MODULE_PATHS:
        source = _stage_e_source(module_name)
        lowered = source.lower()
        for token in ("hashlib", "sha256", "blake", "md5", "hmac",
                      "global ", "threading", "singleton"):
            assert token not in lowered, \
                f"{module_name}: запрещённый токен {token!r} " \
                "(внутренний хеш / второй state engine)"
