# exit_contracts/tests/test_state_document.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE B. Матрица S-1...S-12
# (ТЗ §12.3; спецификация §18.2 TC-3; ратифицированный OD-10 strict
# restore). [NEW-UNIT]
#
# Покрывают: корректный encode/decode; round-trip; supported version;
# unsupported older version; unsupported newer version; identity mismatch;
# missing required field; unknown field; invalid payload; wrong scope;
# mutation attempt; strict refusal без миграции/repair/reset.
#
# Граница Stage B: hash-интегритет обеспечивается snapshot-envelope
# механикой H.3 (E-C3/E-C4, PROTECTED) — настоящая матрица автономна
# и НЕ требует strategy_runtime (импорт запрещён; §6.3.4/ТЗ §11).

from __future__ import annotations

import json

import pytest

from exit_contracts.errors import (
    ErrorCategory,
    StateDocumentIdentityError,
    StateDocumentInvalidError,
    StateDocumentVersionError,
)
from exit_contracts.state_document import (
    STATE_DOCUMENT_SCOPE_RUNTIME_INSTANCE,
    StateDocument,
    StateDocumentCodec,
)

import hep16b_fixtures as fx

SCHEMA_V1 = "fixture_state_v1"


def _encoded(payload=None, **overrides):
    document = fx.build_state_document(payload, schema_version=SCHEMA_V1,
                                       **overrides)
    return document, StateDocumentCodec.encode(document)


# --- S-1: корректный encode/decode --------------------------------------------

def test_sd_encode_produces_exact_schema():
    document, encoded = _encoded({"counter": 3, "level": 100.5})
    assert set(encoded.keys()) == {
        "state_schema_version", "block_instance_id", "scope", "payload"}
    assert encoded["state_schema_version"] == SCHEMA_V1
    assert encoded["block_instance_id"] == \
        fx.FIXTURE_IDS["block_instance_id"]
    assert encoded["scope"] == STATE_DOCUMENT_SCOPE_RUNTIME_INSTANCE
    assert encoded["payload"] == {"counter": 3, "level": 100.5}
    assert document.scope == STATE_DOCUMENT_SCOPE_RUNTIME_INSTANCE


def test_sd_decode_roundtrip():
    document, encoded = _encoded({"counter": 3, "level": 100.5})
    decoded = StateDocumentCodec.decode(
        encoded, expected_schema_version=SCHEMA_V1,
        expected_block_instance_id=fx.FIXTURE_IDS["block_instance_id"])
    assert decoded.state_schema_version == SCHEMA_V1
    assert decoded.block_instance_id == document.block_instance_id
    assert decoded.scope == document.scope
    assert decoded.payload == document.payload
    assert decoded == document


def test_sd_json_roundtrip_via_snapshot_boundary():
    # Симуляция границы хранения (JSON-safe на каждом шаге; E-11):
    # encode -> json.dumps -> json.loads -> decode.
    _, encoded = _encoded({"counter": 3, "nested": {"a": [1, 2, 3]}})
    restored = json.loads(json.dumps(encoded))
    decoded = StateDocumentCodec.decode(
        restored, expected_schema_version=SCHEMA_V1,
        expected_block_instance_id=fx.FIXTURE_IDS["block_instance_id"])
    assert decoded.payload == {"counter": 3, "nested": {"a": [1, 2, 3]}}


# --- S-3/S-4/S-5: version gate (strict: старая И новая -> отказ) ---------------

def test_sd_strict_version_gate():
    _, encoded = _encoded()
    for foreign_version in ("fixture_state_v0",   # старая
                            "fixture_state_v2",   # новая
                            "unknown_state_v9",
                            ""):
        raw = dict(encoded)
        raw["state_schema_version"] = foreign_version
        with pytest.raises(StateDocumentVersionError):
            StateDocumentCodec.decode(
                raw, expected_schema_version=SCHEMA_V1,
                expected_block_instance_id=
                fx.FIXTURE_IDS["block_instance_id"])


def test_sd_version_gate_non_string_rejected():
    _, encoded = _encoded()
    for bad in (1, 1.0, True, None, ["v1"]):
        raw = dict(encoded)
        raw["state_schema_version"] = bad
        with pytest.raises(StateDocumentVersionError):
            StateDocumentCodec.decode(
                raw, expected_schema_version=SCHEMA_V1,
                expected_block_instance_id=
                fx.FIXTURE_IDS["block_instance_id"])


# --- S-6: identity mismatch ------------------------------------------------------

def test_sd_identity_mismatch_refusal():
    _, encoded = _encoded()
    with pytest.raises(StateDocumentIdentityError):
        StateDocumentCodec.decode(
            encoded, expected_schema_version=SCHEMA_V1,
            expected_block_instance_id="foreign-block-instance")


def test_sd_identity_no_tolerant_merging():
    # Никакого schema-tolerant merging: чужой block_instance_id не
    # «присваивается» документу — отказ без изменения данных.
    _, encoded = _encoded({"counter": 1})
    with pytest.raises(StateDocumentIdentityError):
        StateDocumentCodec.decode(
            encoded, expected_schema_version=SCHEMA_V1,
            expected_block_instance_id="another-block")
    # Документ-источник не изменён отказом (transactional purity).
    assert encoded["block_instance_id"] == \
        fx.FIXTURE_IDS["block_instance_id"]


# --- S-7: missing required field ---------------------------------------------------

@pytest.mark.parametrize("missing_key", [
    "state_schema_version", "block_instance_id", "scope", "payload",
])
def test_sd_missing_required_field_refusal(missing_key):
    _, encoded = _encoded()
    raw = {k: v for k, v in encoded.items() if k != missing_key}
    with pytest.raises(StateDocumentInvalidError):
        StateDocumentCodec.decode(
            raw, expected_schema_version=SCHEMA_V1,
            expected_block_instance_id=fx.FIXTURE_IDS["block_instance_id"])


# --- S-8: unknown field ------------------------------------------------------------

def test_sd_unknown_field_refusal():
    _, encoded = _encoded()
    raw = dict(encoded)
    raw["unexpected_extra"] = 1
    with pytest.raises(StateDocumentInvalidError):
        StateDocumentCodec.decode(
            raw, expected_schema_version=SCHEMA_V1,
            expected_block_instance_id=fx.FIXTURE_IDS["block_instance_id"])
    # Никакого discard-and-continue: отказ, а не «документ без лишнего».
    assert "unexpected_extra" in raw


def test_sd_decode_never_adds_defaults():
    _, encoded = _encoded()
    decoded = StateDocumentCodec.decode(
        encoded, expected_schema_version=SCHEMA_V1,
        expected_block_instance_id=fx.FIXTURE_IDS["block_instance_id"])
    payload = decoded.as_jsonable()
    # Ровно четыре поля; никаких добавленных полей по умолчанию.
    assert set(payload.keys()) == {
        "state_schema_version", "block_instance_id", "scope", "payload"}


# --- S-9: invalid payload ------------------------------------------------------------

def test_sd_invalid_payload_refusals():
    # payload не отображение
    _, encoded = _encoded()
    raw = dict(encoded)
    raw["payload"] = [1, 2, 3]
    with pytest.raises(StateDocumentInvalidError):
        StateDocumentCodec.decode(
            raw, expected_schema_version=SCHEMA_V1,
            expected_block_instance_id=fx.FIXTURE_IDS["block_instance_id"])
    # payload не JSON-safe: NaN
    with pytest.raises(StateDocumentInvalidError):
        fx.build_state_document({"bad": float("nan")})
    # payload не JSON-safe: Infinity
    with pytest.raises(StateDocumentInvalidError):
        fx.build_state_document({"bad": float("inf")})
    # payload не JSON-safe: произвольный объект
    with pytest.raises(StateDocumentInvalidError):
        fx.build_state_document({"bad": object()})


def test_sd_payload_must_be_mapping_on_build():
    with pytest.raises(StateDocumentInvalidError):
        StateDocumentCodec.build(state_schema_version=SCHEMA_V1,
                                 block_instance_id="b",
                                 payload="not-a-mapping")  # type: ignore
    with pytest.raises(StateDocumentInvalidError):
        StateDocumentCodec.build(state_schema_version=SCHEMA_V1,
                                 block_instance_id="b",
                                 payload=None)  # type: ignore


# --- S-10: wrong scope -----------------------------------------------------------------

def test_sd_wrong_scope_refusal():
    _, encoded = _encoded()
    for foreign_scope in ("global", "run", "position", "", None, 1):
        raw = dict(encoded)
        raw["scope"] = foreign_scope
        with pytest.raises(StateDocumentInvalidError):
            StateDocumentCodec.decode(
                raw, expected_schema_version=SCHEMA_V1,
                expected_block_instance_id=
                fx.FIXTURE_IDS["block_instance_id"])


# --- S-11: mutation attempt ---------------------------------------------------------------

def test_sd_mutation_attempt_refused():
    document, _ = _encoded({"counter": 3})
    with pytest.raises(Exception):
        document.payload["counter"] = 99
    with pytest.raises(Exception):
        document.block_instance_id = "hacked"  # type: ignore[misc]
    # Глубокая иммутабельность вложенного payload.
    document_nested, _ = _encoded({"nested": {"key": [1, 2]}})
    with pytest.raises((TypeError, AttributeError)):
        document_nested.payload["nested"]["key"] = "hacked"  # type: ignore[index]
    with pytest.raises((TypeError, AttributeError)):
        document_nested.payload["nested"]["new_key"] = 1  # type: ignore[index]


def test_sd_source_mapping_mutation_does_not_leak():
    payload = {"counter": 3, "nested": {"a": [1]}}
    document, _ = _encoded(payload)
    payload["nested"]["a"].append(99)
    payload["counter"] = 777
    assert document.payload["counter"] == 3
    assert list(document.payload["nested"]["a"]) == [1]


# --- S-12: strict refusal без миграции/repair/reset -----------------------------------------

def test_sd_no_silent_reset_on_restore_failure():
    # Отказ decode не производит никакого reset/начального состояния:
    # сбой — это исключение, а не пустой документ.
    _, encoded = _encoded()
    raw = dict(encoded)
    raw["state_schema_version"] = "fixture_state_v0"  # старая версия
    result = None
    try:
        StateDocumentCodec.decode(
            raw, expected_schema_version=SCHEMA_V1,
            expected_block_instance_id=fx.FIXTURE_IDS["block_instance_id"])
    except StateDocumentVersionError:
        result = "typed_refusal"
    assert result == "typed_refusal"
    # «Начального документа» в результате сбоя не существует:
    # decode либо документ, либо исключение (никогда None/пустой).
    assert not isinstance(result, StateDocument)


def test_sd_no_migration_and_no_repair_paths():
    document, encoded = _encoded({"counter": 3})
    # 1) Старая версия не «мигрирует» в v1.
    raw_old = dict(encoded)
    raw_old["state_schema_version"] = "fixture_state_v0"
    with pytest.raises(StateDocumentVersionError):
        StateDocumentCodec.decode(
            raw_old, expected_schema_version=SCHEMA_V1,
            expected_block_instance_id=fx.FIXTURE_IDS["block_instance_id"])
    # 2) Лишнее поле не «чинится» удалением.
    raw_extra = dict(encoded)
    raw_extra["future_field"] = "x"
    with pytest.raises(StateDocumentInvalidError):
        StateDocumentCodec.decode(
            raw_extra, expected_schema_version=SCHEMA_V1,
            expected_block_instance_id=fx.FIXTURE_IDS["block_instance_id"])
    # 3) Недостающее поле не «чинится» подстановкой по умолчанию.
    raw_missing = {k: v for k, v in encoded.items()
                   if k != "block_instance_id"}
    with pytest.raises(StateDocumentInvalidError):
        StateDocumentCodec.decode(
            raw_missing, expected_schema_version=SCHEMA_V1,
            expected_block_instance_id=fx.FIXTURE_IDS["block_instance_id"])
    # 4) Повреждённый payload не «чинится».
    raw_bad = dict(encoded)
    raw_bad["payload"] = "corrupted"
    with pytest.raises(StateDocumentInvalidError):
        StateDocumentCodec.decode(
            raw_bad, expected_schema_version=SCHEMA_V1,
            expected_block_instance_id=fx.FIXTURE_IDS["block_instance_id"])
    # 5) Оригинальный документ/encoding не изменён ни одной попыткой.
    assert document.payload["counter"] == 3
    assert encoded["payload"] == {"counter": 3}


def test_sd_build_refuses_empty_identity():
    with pytest.raises(StateDocumentInvalidError):
        StateDocumentCodec.build(state_schema_version="", block_instance_id="b",
                                 payload={})
    with pytest.raises(StateDocumentInvalidError):
        StateDocumentCodec.build(state_schema_version=SCHEMA_V1,
                                 block_instance_id="", payload={})
    with pytest.raises(StateDocumentInvalidError):
        StateDocumentCodec.build(state_schema_version=True,
                                 block_instance_id="b", payload={})


def test_sd_direct_constructor_forbidden():
    # Прямой вызов конструктора запрещён: только StateDocumentCodec
    # (fail-closed; частично-валидный документ невозможен).
    with pytest.raises(StateDocumentInvalidError):
        StateDocument(state_schema_version=SCHEMA_V1,
                      block_instance_id="b",
                      scope=STATE_DOCUMENT_SCOPE_RUNTIME_INSTANCE,
                      payload={})


# --- категории ошибок --------------------------------------------------------------

def test_sd_error_categories():
    assert StateDocumentVersionError.CATEGORY is ErrorCategory.TECHNICAL
    assert StateDocumentIdentityError.CATEGORY is ErrorCategory.TECHNICAL
    assert StateDocumentInvalidError.CATEGORY is ErrorCategory.TECHNICAL
    # Поведение-таблица §6.3.3: каждый отказ — свой типизированный класс.
    assert not issubclass(StateDocumentVersionError,
                          StateDocumentInvalidError)
    assert not issubclass(StateDocumentIdentityError,
                          StateDocumentInvalidError)


def test_sd_no_internal_hash_mechanism():
    # §6.3.4: документ НЕ несёт внутреннего хеша (integrity обеспечивает
    # snapshot envelope H.3) — поля «hash»/«sha256» в схеме отсутствуют.
    _, encoded = _encoded()
    assert "document_sha256" not in encoded
    assert "payload_sha256" not in encoded
    document, _ = _encoded()
    assert not hasattr(document, "document_sha256")
    assert not hasattr(document, "payload_sha256")


# ==========================================================================
# CORRECTION 01 (B) — ПОРЯДОК VERSION -> IDENTITY -> SCHEMA (§6.3.4)
# ==========================================================================

def _c01_decode(raw, *, expected_block_instance_id=None):
    return StateDocumentCodec.decode(
        raw, expected_schema_version=SCHEMA_V1,
        expected_block_instance_id=expected_block_instance_id
        or fx.FIXTURE_IDS["block_instance_id"])


def test_sd_c01_b1_version_gate_precedes_schema():
    """B1: неизвестная версия имеет приоритет над дефектами схемы."""
    _, encoded = _encoded()
    # (a) неизвестная версия + неизвестное поле (schema defect)
    raw = dict(encoded)
    raw["state_schema_version"] = "unknown_state_v9"
    raw["unexpected_extra"] = 1
    with pytest.raises(StateDocumentVersionError):
        _c01_decode(raw)
    # (b) неизвестная версия + отсутствующее обязательное поле
    raw = {k: v for k, v in encoded.items() if k != "scope"}
    raw["state_schema_version"] = "fixture_state_v0"  # «старая»
    with pytest.raises(StateDocumentVersionError):
        _c01_decode(raw)


def test_sd_c01_b2_identity_precedes_schema():
    """B2: несовпадение identity обнаруживается раньше дефектов схемы."""
    _, encoded = _encoded()
    # (a) чужой block_instance_id + неизвестное поле (версия корректна)
    raw = dict(encoded)
    raw["block_instance_id"] = "foreign-block-instance"
    raw["unexpected_extra"] = 1
    with pytest.raises(StateDocumentIdentityError):
        _c01_decode(raw)
    # (b) чужой block_instance_id + отсутствующее обязательное поле
    raw = {k: v for k, v in encoded.items() if k != "payload"}
    raw["block_instance_id"] = "foreign-block-instance"
    with pytest.raises(StateDocumentIdentityError):
        _c01_decode(raw)


def test_sd_c01_b3_schema_checked_after_version_and_identity():
    """B3: при корректных version и identity дефект схемы даёт
    StateDocumentInvalidError."""
    _, encoded = _encoded()
    raw = {k: v for k, v in encoded.items() if k != "scope"}
    with pytest.raises(StateDocumentInvalidError):
        _c01_decode(raw)


def test_sd_c01_b4_unknown_version_wins_with_correct_identity():
    """B4: при корректной identity и некорректной схеме неизвестная
    версия всё равно даёт StateDocumentVersionError."""
    _, encoded = _encoded()
    raw = dict(encoded)
    raw["state_schema_version"] = "fixture_state_v2"  # «новая» неизвестная
    raw["scope"] = "global"                           # дефект схемы
    raw["unexpected_extra"] = 1                       # дефект схемы
    with pytest.raises(StateDocumentVersionError):
        _c01_decode(raw)


def test_sd_c01_b5_identity_mismatch_wins_with_schema_defect():
    """B5: при корректной версии и дополнительном дефекте схемы
    mismatch identity даёт StateDocumentIdentityError."""
    _, encoded = _encoded()
    raw = dict(encoded)
    raw["block_instance_id"] = "another-block"
    raw["payload"] = "corrupted"  # дефект схемы
    raw["scope"] = 123            # дефект схемы
    with pytest.raises(StateDocumentIdentityError):
        _c01_decode(raw)


def test_sd_c01_b6_strict_restore_single_defect_types_unchanged():
    """B6: строгий restore сохранён — каждый одиночный дефект по-прежнему
    даёт свой типизированный класс (никакой миграции/repair/reset); тип
    ошибки не подменялся ради порядка проверок."""
    _, encoded = _encoded()
    # неизвестное поле
    raw = dict(encoded)
    raw["future_field"] = "x"
    with pytest.raises(StateDocumentInvalidError):
        _c01_decode(raw)
    # отсутствующее обязательное поле
    raw = {k: v for k, v in encoded.items() if k != "block_instance_id"}
    with pytest.raises(StateDocumentInvalidError):
        _c01_decode(raw)
    # отсутствующая версия — типизированный отказ на version gate
    raw = {k: v for k, v in encoded.items() if k != "state_schema_version"}
    with pytest.raises(StateDocumentInvalidError):
        _c01_decode(raw)
    # некорректный тип version (не строка)
    raw = dict(encoded)
    raw["state_schema_version"] = 1
    with pytest.raises(StateDocumentVersionError):
        _c01_decode(raw)
    # unsupported «старая» версия — никакой миграции
    raw = dict(encoded)
    raw["state_schema_version"] = "fixture_state_v0"
    with pytest.raises(StateDocumentVersionError):
        _c01_decode(raw)
    # identity mismatch (при корректной версии и корректной схеме)
    with pytest.raises(StateDocumentIdentityError):
        _c01_decode(dict(encoded),
                    expected_block_instance_id="foreign-block-instance")
    # повреждённый payload (после успешных version+identity)
    raw = dict(encoded)
    raw["payload"] = "corrupted"
    with pytest.raises(StateDocumentInvalidError):
        _c01_decode(raw)


# =============================================================================
# STAGE E: матрица S-13...S-16 — StateDocument LIFECYCLE (ТЗ Stage E;
# спецификация §6.3.1 слой 3 «Stage B (формат) / E (lifecycle)», §16.2
# row E). [NEW-UNIT]
#
# Покрывают: строгую персистенцию persist/load (TC-3 strict persistence);
# реальный round-trip через ПУБЛИЧНЫЕ snapshot/restore API H.3
# (RuntimeState -> build_snapshot_envelope -> validate_snapshot_envelope ->
# rebuild_state_from_payload -> load; механика RuntimeInstance.snapshot()/
# restore_snapshot() — instance.py:674/688 делегирует ровно в эти функции);
# explicit-RESET семантику (epoch+1, состояние обнуляется; reset НИКОГДА
# не вызывается как fallback строгой загрузки — OD-10).
#
# Импорт strategy_runtime ДОПУСТИМ ТОЛЬКО в тестах (границы §15.2/§11 —
# производственные модули exit_contracts; AST-аудит производственных
# модулей остаётся зелёным и дополняется в test_bar_progression.py).
# =============================================================================

import os  # noqa: E402  (stage E test bootstrap; production не импортирует)
import sys  # noqa: E402

from validators.immutability import jsonable_copy  # noqa: E402  (H.2 примитив, как в production)

_REPO_ROOT_E = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
_H3_RUNTIME_ROOT_E = os.path.join(
    _REPO_ROOT_E, "Samsung_V4_STAGE_H3", "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME")
if os.path.isdir(_H3_RUNTIME_ROOT_E):
    if _H3_RUNTIME_ROOT_E not in sys.path:
        sys.path.insert(0, _H3_RUNTIME_ROOT_E)
    from strategy_runtime.errors import StateIntegrityError  # noqa: E402
    from strategy_runtime.events import RuntimeEventType, make_event  # noqa: E402
    from strategy_runtime.state import (  # noqa: E402
        RuntimeState,
        build_snapshot_envelope,
        rebuild_state_from_payload,
        validate_snapshot_envelope,
    )
else:  # pragma: no cover — среда без принятой базы H.3: fail-closed
    raise RuntimeError("принятая база H.3 не найдена (fail-closed)")

BLOCK_ID_E = fx.FIXTURE_IDS["block_instance_id"]
# instrument_id для make_event (H.3 контракт: snake_case ^[a-z][a-z0-9_]{2,63}$)
INSTRUMENT_E = "fixture_instrument_1"
RUN_E = "execution_run_fixture_1"  # snake_case (контракт события H.3)


def _h3_event(sequence_number, event_type, payload):
    return make_event(
        event_id=f"evt-{sequence_number:06d}",
        event_type=event_type,
        instrument_id=INSTRUMENT_E,
        event_time="2026-01-02T10:00:00Z",
        sequence_number=sequence_number,
        payload=payload,
        source="stage-e-fixture",
        execution_run_id=RUN_E,
        stream_epoch=1,
    )


# --- S-13: строгая персистенция persist/load -----------------------------------

def test_s13_persist_load_roundtrip_identity_and_freeze():
    document = fx.build_state_document({"counter": 3, "level": 100.5})
    stored = StateDocumentCodec.persist(document)
    # ровно schema-поля, deep-frozen (JSON-safety payload уже гарантирована
    # конструктором документа; форма хранения — frozen mapping, как и
    # ожидает storage-слой H.3: RuntimeState.payload() сериализует блоки
    # через jsonable_copy)
    assert set(stored.keys()) == {
        "state_schema_version", "block_instance_id", "scope", "payload"}
    json.dumps(jsonable_copy(stored))  # JSON-safe без преобразований
    with pytest.raises(TypeError):
        stored["payload"] = {}
    with pytest.raises(TypeError):
        stored["payload"]["counter"] = 9
    # обратная операция: тот же документ (identity + payload)
    loaded = StateDocumentCodec.load(
        stored, expected_schema_version=fx and SCHEMA_V1,
        expected_block_instance_id=BLOCK_ID_E)
    assert loaded == document
    assert loaded.as_jsonable() == document.as_jsonable()
    # persist идемпотентен: форма хранения канонична
    assert StateDocumentCodec.persist(loaded) == stored


def test_s13_persist_refuses_non_document():
    with pytest.raises(StateDocumentInvalidError):
        StateDocumentCodec.persist({"state_schema_version": SCHEMA_V1})


# --- S-14: strict persistence end-to-end (load = decode, OD-10) ----------------

def test_s14_load_strict_refusals_typed():
    document = fx.build_state_document({"counter": 1})
    stored = StateDocumentCodec.persist(document)
    # чужая версия (старая И новая) -> VersionError
    corrupted = dict(stored)
    corrupted["state_schema_version"] = "fixture_state_v0"
    with pytest.raises(StateDocumentVersionError):
        StateDocumentCodec.load(corrupted, expected_schema_version=SCHEMA_V1,
                                expected_block_instance_id=BLOCK_ID_E)
    corrupted["state_schema_version"] = "fixture_state_v2_newer"
    with pytest.raises(StateDocumentVersionError):
        StateDocumentCodec.load(corrupted, expected_schema_version=SCHEMA_V1,
                                expected_block_instance_id=BLOCK_ID_E)
    # чужой block instance -> IdentityError
    with pytest.raises(StateDocumentIdentityError):
        StateDocumentCodec.load(stored, expected_schema_version=SCHEMA_V1,
                                expected_block_instance_id="foreign-block")
    # неизвестное поле -> InvalidError (никакой discard-and-continue)
    extended = dict(stored)
    extended["extra_field"] = 1
    with pytest.raises(StateDocumentInvalidError):
        StateDocumentCodec.load(extended, expected_schema_version=SCHEMA_V1,
                                expected_block_instance_id=BLOCK_ID_E)
    # отсутствующее поле -> InvalidError (частичное восстановление запрещено)
    partial = {k: v for k, v in stored.items() if k != "payload"}
    with pytest.raises(StateDocumentInvalidError):
        StateDocumentCodec.load(partial, expected_schema_version=SCHEMA_V1,
                                expected_block_instance_id=BLOCK_ID_E)


# --- S-15: реальный H.3 round-trip через публичные snapshot/restore API -------

def test_s15_real_h3_snapshot_restore_roundtrip():
    document = fx.build_state_document({"counter": 2, "level": 101.5})
    stored = StateDocumentCodec.persist(document)
    state = RuntimeState(state_version=1)
    state = state.with_committed_event(
        _h3_event(1, RuntimeEventType.MARKET_DATA_UPDATE, {"price": 10.0}),
        block_updates={BLOCK_ID_E: stored},
        new_state_version=2, session_open=True, last_price=10.0,
        last_bar=None)
    state = state.with_committed_event(
        _h3_event(2, RuntimeEventType.BAR_CLOSED,
                  {"bar": {"open": 10.0, "high": 10.5, "low": 9.5,
                           "close": 10.2, "volume": 3}}),
        block_updates={BLOCK_ID_E: stored},
        new_state_version=3, session_open=True, last_price=10.2,
        last_bar={"open": 10.0, "high": 10.5, "low": 9.5, "close": 10.2,
                  "volume": 3})
    state.integrity_check((BLOCK_ID_E,), (BLOCK_ID_E,))
    identity_payload = {
        "runtime_instance_id": "runtime-instance-stage-e-1",
        "execution_run_id": RUN_E,
        "instrument_id": INSTRUMENT_E,
        "strategy_id": "stage-e-fixture-strategy",
        "definition_hash": "de" * 32,
        "profile_hash": "pr" * 32,
        "config_hash": "cf" * 32,
    }
    envelope = build_snapshot_envelope(identity_payload, "ACTIVE", state)
    identity_back, status_back, state_payload = \
        validate_snapshot_envelope(envelope)
    assert identity_back["runtime_instance_id"] == \
        identity_payload["runtime_instance_id"]
    assert status_back == "ACTIVE"
    restored_state = rebuild_state_from_payload(
        state_payload, (BLOCK_ID_E,), (BLOCK_ID_E,))
    # state-identity: побитово одинаковый payload и отпечаток
    assert restored_state.payload() == state.payload()
    assert restored_state.state_sha256() == state.state_sha256()
    # строгая загрузка документа из восстановленного storage
    loaded = StateDocumentCodec.load(
        restored_state.block_states[BLOCK_ID_E],
        expected_schema_version=SCHEMA_V1,
        expected_block_instance_id=BLOCK_ID_E)
    assert loaded == document


def test_s15_tampered_envelope_refused_by_h3_integrity():
    document = fx.build_state_document({"counter": 2})
    stored = StateDocumentCodec.persist(document)
    state = RuntimeState(state_version=1)
    state = state.with_committed_event(
        _h3_event(1, RuntimeEventType.MARKET_DATA_UPDATE, {"price": 10.0}),
        block_updates={BLOCK_ID_E: stored},
        new_state_version=2, session_open=True, last_price=10.0,
        last_bar=None)
    envelope = build_snapshot_envelope({
        "runtime_instance_id": "runtime-instance-stage-e-1",
        "execution_run_id": RUN_E,
        "instrument_id": INSTRUMENT_E,
        "strategy_id": "stage-e-fixture-strategy",
        "definition_hash": "de" * 32,
        "profile_hash": "pr" * 32,
        "config_hash": "cf" * 32,
    }, "ACTIVE", state)
    tampered = json.loads(json.dumps(jsonable_copy(envelope)))
    # подмена block-состояния внутри конверта (если бы формат доверял
    # payload без envelope-механики — это осталось бы незамеченным)
    tampered["state"]["blocks"][BLOCK_ID_E]["payload"]["counter"] = 99
    with pytest.raises(StateIntegrityError):
        validate_snapshot_envelope(tampered)


# --- S-16: explicit RESET; reset НИКОГДА не fallback загрузки (OD-10) ----------

def test_s16_explicit_reset_zeroes_state_new_epoch():
    document = fx.build_state_document({"counter": 7})
    stored = StateDocumentCodec.persist(document)
    state = RuntimeState(state_version=3)
    state = state.with_committed_event(
        _h3_event(1, RuntimeEventType.MARKET_DATA_UPDATE, {"price": 10.0}),
        block_updates={BLOCK_ID_E: stored},
        new_state_version=4, session_open=True, last_price=10.0,
        last_bar=None)
    # RESET — ОТДЕЛЬНЫЙ явный protocol-акт (H.3 with_reset; epoch+1):
    # состояние блока = подготовленный НАЧАЛЬНЫЙ документ, journal
    # (processed_event_ids/last_event) обнуляется, поток +1
    initial = fx.build_state_document({"counter": 0})
    reset_state = state.with_reset(
        new_state_version=5, new_stream_epoch=2,
        block_initial_states={BLOCK_ID_E:
                              StateDocumentCodec.persist(initial)})
    reset_state.integrity_check((BLOCK_ID_E,), (BLOCK_ID_E,))
    assert reset_state.event_stream_epoch == 2
    assert reset_state.events_processed == 0
    assert reset_state.last_event is None
    loaded = StateDocumentCodec.load(
        reset_state.block_states[BLOCK_ID_E],
        expected_schema_version=SCHEMA_V1,
        expected_block_instance_id=BLOCK_ID_E)
    assert loaded.payload["counter"] == 0


def test_s16_load_failure_never_invokes_reset_fallback():
    document = fx.build_state_document({"counter": 7})
    stored = StateDocumentCodec.persist(document)
    state = RuntimeState(state_version=3)
    state = state.with_committed_event(
        _h3_event(1, RuntimeEventType.MARKET_DATA_UPDATE, {"price": 10.0}),
        block_updates={BLOCK_ID_E: stored},
        new_state_version=4, session_open=True, last_price=10.0,
        last_bar=None)
    snapshot_before = state.payload()
    corrupted = dict(stored)
    corrupted["state_schema_version"] = "fixture_state_v0_old"
    # отказ строгой загрузки НЕ «чинится» reset'ом: состояние
    # экземпляра остаётся нетронутым, никакого неявного нового объекта
    with pytest.raises(StateDocumentVersionError):
        StateDocumentCodec.load(corrupted,
                                expected_schema_version=SCHEMA_V1,
                                expected_block_instance_id=BLOCK_ID_E)
    assert state.payload() == snapshot_before
    assert state.state_version == 4
    assert state.event_stream_epoch == 1
    assert state.block_states[BLOCK_ID_E] == stored
