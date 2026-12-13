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
