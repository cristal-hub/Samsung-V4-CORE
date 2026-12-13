# exit_contracts/tests/test_position_context.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE B. Матрица C-1...C-10
# (ТЗ §12.1; спецификация §18.2 TC-1). [NEW-UNIT]
#
# Покрывают: корректный OPEN; корректный FLAT; неполный OPEN; запрещённые
# позиционные поля в FLAT; неверные типы; отрицательные/недопустимые
# значения; NaN/Infinity; неверная версия; hash tampering; exact-anchor
# mismatch; immutability; отсутствие zero-substitution; JSON-safety;
# ключ-независимость хеша; различимость FLAT/OPEN/INVALID/MISSING;
# отсутствие truthiness-коэрции; детерминизм context_id.

from __future__ import annotations

import json

import pytest

from exit_contracts.errors import (
    ErrorCategory,
    PositionContextInvalidError,
    PositionContextStaleError,
)
from exit_contracts.position_context import (
    POSITION_CONTEXT_V1,
    PositionContext,
    PositionContextFactory,
    PositionContextState,
    PositionSection,
    recomputed_position_state_sha256,
)
from exit_contracts.versioning import (
    POSITION_CONTEXT_V1 as VERSION_CONSTANT,
    UnsupportedVersionError,
    require_supported_version,
)

import hep16b_fixtures as fx


# --- C-1: корректный OPEN ---------------------------------------------------

def test_pc_open_constructs_with_complete_section():
    ctx = fx.build_open_context()
    assert isinstance(ctx, PositionContext)
    assert ctx.state is PositionContextState.OPEN
    assert ctx.has_position is True
    assert ctx.position_context_version == POSITION_CONTEXT_V1 == \
        VERSION_CONSTANT
    section = ctx.position_section
    assert section.position_id == fx.POSITION_ID_FIXTURE
    assert section.position_side == "LONG"
    assert section.entry_price == 100.0
    assert section.opened_qty == 10.0
    assert section.remaining_qty == 10.0
    assert section.status == "OPEN"
    # bars_in_position отсутствует по конструкции (v1; CORRECTION-01).
    assert not hasattr(section, "bars_in_position")
    # TBD-поля отсутствуют (нет носителей M-3/M-4/M-5).
    for absent in ("entry_timestamp", "previous_stop_level",
                   "previous_exit_events", "partial_close_history"):
        assert not hasattr(section, absent)


def test_pc_context_id_deterministic_and_bound_to_hash():
    ctx1 = fx.build_open_context()
    ctx2 = fx.build_open_context()
    assert ctx1.position_state_sha256 == ctx2.position_state_sha256
    assert ctx1.context_id == ctx2.context_id
    assert ctx1.context_id == "posctx-v1-" + \
        ctx1.position_state_sha256[:16]


# --- C-1: корректный FLAT ---------------------------------------------------

def test_pc_flat_constructs_without_section():
    ctx = fx.build_flat_context()
    assert ctx.state is PositionContextState.FLAT
    assert ctx.has_position is False
    assert ctx.position_section is None


# --- immutability (frozen) ---------------------------------------------------

def test_pc_frozen_immutability():
    ctx = fx.build_open_context()
    with pytest.raises(Exception):
        ctx.has_position = False           # type: ignore[misc]
    with pytest.raises(Exception):
        ctx.state_version = 999            # type: ignore[misc]
    section = ctx.position_section
    with pytest.raises(Exception):
        section.entry_price = 1.0          # type: ignore[misc]
    # Глубокая иммутабельность: вложенный якорь входа.
    with pytest.raises((TypeError, AttributeError)):
        ctx.position_section.opened_event_anchor["event_id"] = "evil"


def test_pc_source_mapping_mutation_does_not_leak_into_envelope():
    anchor = fx.opened_anchor()
    section = fx.open_section(opened_event_anchor=anchor)
    ctx = fx.build_open_context(position_section=section)
    anchor["event_id"] = "mutated-after-construction"
    assert ctx.position_section.opened_event_anchor["event_id"] == \
        "anchor-ev-1"
    assert recomputed_position_state_sha256(ctx) == \
        ctx.position_state_sha256


# --- hash round-trip / key-order independence / JSON-safety -----------------

def test_pc_canonical_hash_roundtrip():
    ctx = fx.build_open_context()
    assert recomputed_position_state_sha256(ctx) == \
        ctx.position_state_sha256
    flat = fx.build_flat_context()
    assert recomputed_position_state_sha256(flat) == \
        flat.position_state_sha256


def test_pc_hash_independent_of_source_key_order():
    anchor_a = fx.opened_anchor()
    anchor_b = {
        "event_time": None,
        "state_version_after": 2,
        "stream_epoch": 0,
        "sequence_number": 5,
        "event_type": "BAR_CLOSED",
        "event_id": "anchor-ev-1",
    }
    ctx_a = fx.build_open_context(
        position_section=fx.open_section(opened_event_anchor=anchor_a))
    ctx_b = fx.build_open_context(
        position_section=fx.open_section(opened_event_anchor=anchor_b))
    assert ctx_a.position_state_sha256 == ctx_b.position_state_sha256


def test_pc_json_safety_roundtrip():
    ctx = fx.build_open_context()
    payload = json.loads(json.dumps(ctx.as_jsonable()))
    assert payload["position_context_version"] == POSITION_CONTEXT_V1
    assert payload["position_section"]["entry_price"] == 100.0
    assert payload["position_section"]["opened_event_anchor"][
        "event_time"] is None
    flat_payload = json.loads(json.dumps(fx.build_flat_context().as_jsonable()))
    assert flat_payload["position_section"] is None


def test_pc_tamper_detection_via_field_mutation():
    ctx = fx.build_open_context()
    # Подмена реального поля через object.__setattr__ (frozen dataclass
    # защищает от обычного присваивания; проверяем детекцию подмены).
    object.__setattr__(ctx, "state_version", 999)
    assert recomputed_position_state_sha256(ctx) != ctx.position_state_sha256
    with pytest.raises(PositionContextInvalidError):
        PositionContextFactory.verify_fresh(
            ctx,
            expected_runtime_instance_id=fx.FIXTURE_IDS[
                "runtime_instance_id"],
            expected_execution_run_id=fx.FIXTURE_IDS["execution_run_id"],
            expected_instrument_id=fx.FIXTURE_IDS["instrument_id"],
            expected_stream_epoch=0,
            expected_state_version=999,
            expected_state_sha256=ctx.position_state_sha256)


def test_pc_tamper_detection_in_section():
    ctx = fx.build_open_context()
    object.__setattr__(ctx.position_section, "remaining_qty", 777.0)
    assert recomputed_position_state_sha256(ctx) != \
        ctx.position_state_sha256


# --- неполный OPEN (missing field) -------------------------------------------

@pytest.mark.parametrize("missing_field", [
    "position_id", "position_side", "entry_price", "opened_event_anchor",
    "opened_qty", "accrued_entry_fee", "stream_epoch", "position_seq",
    "remaining_qty", "fees_paid_total", "realized_pnl", "status",
])
def test_pc_missing_field_rejection_open(missing_field):
    base = dict(
        position_id=fx.POSITION_ID_FIXTURE,
        position_side="LONG",
        entry_price=100.0,
        opened_event_anchor=fx.opened_anchor(),
        opened_qty=10.0,
        accrued_entry_fee=0.5,
        stream_epoch=0,
        position_seq=1,
        remaining_qty=10.0,
        fees_paid_total=0.5,
        realized_pnl=0.0,
        status="OPEN",
    )
    del base[missing_field]
    # Частичная OPEN-секция неконструируема: сигнатура dataclass
    # отказывает структурно (fail-closed, §6.1.2).
    with pytest.raises(TypeError):
        PositionSection(**base)


def test_pc_unknown_field_rejection_open():
    # Неизвестное поле в якоре входа — типизированный отказ.
    anchor = fx.opened_anchor()
    anchor["unexpected_field"] = 1
    with pytest.raises(PositionContextInvalidError):
        fx.open_section(opened_event_anchor=anchor)
    # Неизвестный kwarg секции — структурный отказ dataclass.
    with pytest.raises(TypeError):
        fx.open_section(bars_in_position=5)  # type: ignore[call-arg]
    with pytest.raises(TypeError):
        fx.open_section(entry_timestamp="2026-01-01T00:00:00Z")  # type: ignore


# --- неверные типы / отрицательные / NaN / Infinity --------------------------

@pytest.mark.parametrize("bad_value", [
    0, -1.0, float("nan"), float("inf"), "100", True, None,
])
def test_pc_entry_price_rejects_invalid_values(bad_value):
    with pytest.raises(PositionContextInvalidError):
        fx.open_section(entry_price=bad_value)


@pytest.mark.parametrize("bad_value", [0, -5.0, float("nan"), "10", True])
def test_pc_opened_qty_rejects_invalid_values(bad_value):
    with pytest.raises(PositionContextInvalidError):
        fx.open_section(opened_qty=bad_value)


@pytest.mark.parametrize("bad_value", [-0.0001, -1.0, float("nan"),
                                       "0.5", True])
def test_pc_non_negative_fields_reject_invalid_values(bad_value):
    with pytest.raises(PositionContextInvalidError):
        fx.open_section(accrued_entry_fee=bad_value)
    with pytest.raises(PositionContextInvalidError):
        fx.open_section(fees_paid_total=bad_value)


@pytest.mark.parametrize("bad_value", [-1, -100, 1.5, "0", True, None])
def test_pc_index_fields_reject_invalid_values(bad_value):
    with pytest.raises(PositionContextInvalidError):
        fx.open_section(stream_epoch=bad_value)
    with pytest.raises(PositionContextInvalidError):
        fx.open_section(position_seq=bad_value)


@pytest.mark.parametrize("bad_side", ["BUY", "long", "", None, 1, True])
def test_pc_closed_vocabulary_rejection(bad_side):
    with pytest.raises(PositionContextInvalidError):
        fx.open_section(position_side=bad_side)
    with pytest.raises(PositionContextInvalidError):
        fx.open_section(status="PENDING")


def test_pc_position_id_must_be_sha256_hex():
    with pytest.raises(PositionContextInvalidError):
        fx.open_section(position_id="not-a-hash")
    with pytest.raises(PositionContextInvalidError):
        fx.open_section(position_id="AB" * 32)  # uppercase запрещён
    with pytest.raises(PositionContextInvalidError):
        fx.open_section(position_id="ab" * 31)  # 62 символа


def test_pc_realized_pnl_negative_is_legal_finite_value():
    # realized_pnl — любое конечное число (убыток — легитимное значение,
    # НЕ «недопустимое»); только NaN/Infinity/не-число отклоняются.
    section = fx.open_section(realized_pnl=-12.5)
    assert section.realized_pnl == -12.5
    with pytest.raises(PositionContextInvalidError):
        fx.open_section(realized_pnl=float("nan"))
    with pytest.raises(PositionContextInvalidError):
        fx.open_section(realized_pnl="x")


def test_pc_header_type_rejections():
    ids = fx.FIXTURE_IDS
    with pytest.raises(PositionContextInvalidError):
        fx.build_flat_context(runtime_instance_id="")
    with pytest.raises(PositionContextInvalidError):
        fx.build_flat_context(runtime_instance_id=None)
    with pytest.raises(PositionContextInvalidError):
        fx.build_flat_context(stream_epoch=-1)
    with pytest.raises(PositionContextInvalidError):
        fx.build_flat_context(state_version=True)
    with pytest.raises(PositionContextInvalidError):
        fx.build_flat_context(instrument_id=ids["instrument_id"],
                              execution_run_id=123)


# --- неверная версия ---------------------------------------------------------

@pytest.mark.parametrize("bad_version", [
    "position_context_v2", "position_context_v0", "posctx-v1",
    "", None, 1, True,
])
def test_pc_version_rejection(bad_version):
    # Версия конверта фиксируется фабрикой; проверяем gate напрямую
    # (конструирование с чужой версией невозможно через фабрику — gate
    # верифицируем через require_supported_version-поверхность пакета).
    with pytest.raises(UnsupportedVersionError):
        require_supported_version(
            bad_version, frozenset({POSITION_CONTEXT_V1}),
            contract="PositionContext",
            field="position_context_version")


def test_pc_factory_produces_supported_version_only():
    ctx = fx.build_open_context()
    assert ctx.position_context_version == POSITION_CONTEXT_V1


# --- exact-anchor mismatch (verify_fresh) ------------------------------------

def _verify(ctx, **overrides):
    ids = fx.FIXTURE_IDS
    kwargs = dict(
        expected_runtime_instance_id=ids["runtime_instance_id"],
        expected_execution_run_id=ids["execution_run_id"],
        expected_instrument_id=ids["instrument_id"],
        expected_stream_epoch=0,
        expected_state_version=7,
        expected_state_sha256=ctx.position_state_sha256,
    )
    kwargs.update(overrides)
    return PositionContextFactory.verify_fresh(ctx, **kwargs)


def test_pc_identity_binding_fields_all_compared():
    ctx = fx.build_open_context()
    _verify(ctx)  # точное совпадение всех шести компонент — успех
    ids = fx.FIXTURE_IDS
    mismatch_cases = [
        dict(expected_runtime_instance_id="foreign-instance"),
        dict(expected_execution_run_id="foreign-run"),
        dict(expected_instrument_id="FOREIGN-FIGI"),
        dict(expected_stream_epoch=1),
        dict(expected_state_version=8),
        dict(expected_state_sha256=fx.HASH_FIXTURE),
    ]
    for case in mismatch_cases:
        with pytest.raises(PositionContextStaleError):
            _verify(ctx, **case)


def test_pc_verify_fresh_accepts_exact_match_only():
    ctx = fx.build_open_context()
    _verify(ctx)
    # Никаких bounded-staleness допусков: минимальное отклонение epoch
    # на 1 — уже stale.
    with pytest.raises(PositionContextStaleError):
        _verify(ctx, expected_stream_epoch=1)
    with pytest.raises(PositionContextStaleError):
        _verify(ctx, expected_state_version=6)


def test_pc_verify_fresh_rejects_non_context_type():
    with pytest.raises(PositionContextInvalidError):
        PositionContextFactory.verify_fresh(
            {"fake": "envelope"},             # type: ignore[arg-type]
            expected_runtime_instance_id="x",
            expected_execution_run_id="x",
            expected_instrument_id="x",
            expected_stream_epoch=0,
            expected_state_version=0,
            expected_state_sha256=fx.HASH_FIXTURE)


def test_pc_verify_fresh_self_hash_tamper_typed():
    ctx = fx.build_open_context()
    ids = fx.FIXTURE_IDS
    object.__setattr__(ctx, "instrument_id", "TAMPERED-FIGI")
    # Несовпадение instrument_id обнаруживается ДО хеш-проверки;
    # для чистой проверки tamper сверяем только хеш-компоненту: якорь
    # совпадает, self-hash — нет -> PositionContextInvalidError.
    with pytest.raises(PositionContextInvalidError):
        PositionContextFactory.verify_fresh(
            ctx,
            expected_runtime_instance_id=ids["runtime_instance_id"],
            expected_execution_run_id=ids["execution_run_id"],
            expected_instrument_id="TAMPERED-FIGI",
            expected_stream_epoch=0,
            expected_state_version=7,
            expected_state_sha256=ctx.position_state_sha256)


# --- FLAT-семантика: None, никогда нули --------------------------------------

def test_pc_flat_none_semantics():
    ctx = fx.build_flat_context()
    assert ctx.has_position is False
    assert ctx.position_section is None
    # Никаких нулевых подстановок: позиционных полей НЕТ вовсе
    # (отсутствие — не 0/0.0).
    for forbidden in ("position_id", "position_side", "entry_price",
                      "opened_qty", "remaining_qty", "status"):
        assert not hasattr(ctx, forbidden)


def test_pc_no_numeric_zero_substitution():
    # FLAT: не существует способа получить 0-значения позиционных полей.
    ctx = fx.build_flat_context()
    payload = json.loads(json.dumps(ctx.as_jsonable()))
    assert payload["position_section"] is None
    assert "0" != str(payload["position_section"])
    # OPEN: отсутствующее поле не подставляется нулём — секция либо
    # полная, либо construction error (проверено матрицей missing-field).


def test_pc_no_truthiness_conversion():
    # has_position — строгий bool; строки/числа отклоняются.
    ctx = fx.build_open_context()
    assert ctx.has_position is True
    assert ctx.has_position == 1  # Python bool является int — проверяем,
    # что конверт несёт именно bool
    assert isinstance(ctx.has_position, bool)
    # Строковые "0"/""/"false" не коэрцируются в bool-поле:
    with pytest.raises(TypeError):
        PositionContextFactory.build_open(
            fx.open_section(),
            runtime_instance_id=fx.FIXTURE_IDS["runtime_instance_id"],
            execution_run_id=fx.FIXTURE_IDS["execution_run_id"],
            instrument_id=fx.FIXTURE_IDS["instrument_id"],
            stream_epoch=0, state_version=7,
            has_position="false")  # type: ignore[unexpected-kwarg]


# --- различимость состояний FLAT / OPEN / INVALID / MISSING ------------------

def test_pc_flat_distinct_from_open():
    flat = fx.build_flat_context()
    opened = fx.build_open_context()
    assert flat.state is PositionContextState.FLAT
    assert opened.state is PositionContextState.OPEN
    assert flat.state != opened.state
    assert flat.has_position is False and opened.has_position is True


def test_pc_missing_distinct_from_flat():
    # MISSING — «не может определить»; FLAT — «достоверно нет».
    # В Stage B: MISSING не имеет конверта; enum-словарь различает.
    assert PositionContextState.MISSING is not PositionContextState.FLAT
    assert PositionContextState.MISSING.value == "MISSING"
    ctx = fx.build_flat_context()
    assert ctx.state is not PositionContextState.MISSING


def test_pc_invalid_distinct_from_missing():
    assert PositionContextState.INVALID is not PositionContextState.MISSING
    assert PositionContextState.INVALID is not PositionContextState.FLAT
    # INVALID/MISSING не кодируются валидным конвертом: фабрика
    # производит только FLAT/OPEN (структурный запрет §6.1.2).
    states_produced = {fx.build_flat_context().state,
                       fx.build_open_context().state}
    assert states_produced == {PositionContextState.FLAT,
                               PositionContextState.OPEN}


def test_pc_invalid_context_never_encoded_as_envelope():
    # Недостоверные данные не превращаются в конверт с деградированными
    # полями: якорь с подменённым event_time -> typed refusal, конверта
    # нет.
    anchor = fx.opened_anchor()
    anchor["event_time"] = "2026-01-01T00:00:00Z"  # V-9=B: только None
    with pytest.raises(PositionContextInvalidError):
        fx.open_section(opened_event_anchor=anchor)
    anchor2 = fx.opened_anchor()
    del anchor2["state_version_after"]
    with pytest.raises(PositionContextInvalidError):
        fx.open_section(opened_event_anchor=anchor2)


# --- категории ошибок ---------------------------------------------------------

def test_pc_error_categories():
    assert PositionContextInvalidError.CATEGORY is ErrorCategory.TECHNICAL
    assert PositionContextStaleError.CATEGORY is ErrorCategory.TECHNICAL
    assert issubclass(PositionContextInvalidError, Exception)
    with pytest.raises(PositionContextInvalidError):
        fx.open_section(entry_price=0.0)
