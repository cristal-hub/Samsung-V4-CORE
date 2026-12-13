# exit_contracts/tests/test_position_context_provider.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE C.
# Матрица провайдера P-1…P-12 (ТЗ Stage C §12.1; спецификация §18.3) +
# adversarial-тесты §13 + консистентность словарей VPM + AST-границы
# импорта провайдера.
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.
#
# FIXTURE-ПОЛИТИКА (ТЗ §12): изолированные fake/read-only фасады,
# моделирующие РОВНО публичную форму API VPM; реальные frozen-объекты
# PositionView (принятый контракт H.7.3); никакой дублирующей
# производственной логики менеджера. READ ONLY DATA / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS.
#
# КЛЮЧЕВЫЕ ИНВАРИАНТЫ (§0; §19): пятого статуса нет; INVALID/MISSING не
# конвертируются в FLAT; отсутствие данных не подменяется нулями (I-13);
# точное равенство якоря (I-3); VPM — единственный источник (I-8).

from __future__ import annotations

import ast
import hashlib
import os
from dataclasses import FrozenInstanceError
from types import SimpleNamespace

import pytest
import virtual_position as vp
from virtual_position import PositionView
from virtual_position.dictionaries import (
    JOURNAL_KIND_TRANSITION,
    POSITION_STATUS_VALUES,
    POSITION_TRANSITION_KINDS,
    OPENED,
)

from exit_contracts.position_context import (
    PositionContext,
    PositionContextInvalidError,
    PositionContextState,
)
from exit_contracts.providers.position_context_provider import (
    ExpectedAnchor,
    FACADE_POSITION_VIEW_AMBIGUOUS,
    FACADE_POSITION_VIEW_UNAVAILABLE,
    FACADE_POSITION_JOURNAL_TAMPERED,
    FACADE_POSITION_JOURNAL_UNAVAILABLE,
    FacadeReadError,
    PositionContextProvider,
    PositionContextResult,
    ProviderStatus,
    ProvisioningAnchor,
    REASON_CONTRADICTORY_EPOCH,
    REASON_CONTRADICTORY_FLAT,
    REASON_HASH_MISMATCH,
    REASON_INSTRUMENT_MISMATCH,
    REASON_INVALID_FIELD_PREFIX,
    REASON_JOURNAL_TAMPERED,
    REASON_JOURNAL_UNAVAILABLE,
    REASON_MISSING_FIELD_PREFIX,
    REASON_OPEN_ANCHOR_MISMATCH,
    REASON_RUN_IDENTITY_MISMATCH,
    REASON_RUNTIME_IDENTITY_MISMATCH,
    REASON_SEQ_AMBIGUOUS,
    REASON_SEQ_UNRESOLVABLE,
    REASON_SLOT_AMBIGUOUS,
    REASON_STALE_EPOCH,
    REASON_STALE_VERSION,
    REASON_UNSUPPORTED_STATUS,
    REASON_VIEW_INVALID,
    REASON_VIEW_MALFORMED,
    REASON_VIEW_UNAVAILABLE,
    REASON_WATERMARK_UNAVAILABLE,
    VPM_JOURNAL_KIND_TRANSITION,
    VPM_STATUS_FLAT,
    VPM_STATUS_OPEN,
    VPM_TRANSITION_KIND_OPENED,
    VirtualPositionReadFacade,
)

# --- константы фикстур (не торговые параметры) -------------------------------

RID = "rti_stage_c_prov_a"
RUN = "run-stage-c-prov-1"
INSTRUMENT = "sber"
EPOCH = 1
VERSION = 2
SEQ = 1

_EVIL_HEX = "cd" * 32


def _hex64(seed: str) -> str:
    return hashlib.sha256(seed.encode()).hexdigest()


def _open_anchor() -> dict:
    """E-77 якорь открытия (event_time=None вербатимно)."""
    return {
        "event_id": "evt-open-prov-1",
        "event_type": "BAR_CLOSED",
        "sequence_number": 10,
        "stream_epoch": EPOCH,
        "state_version_after": VERSION,
        "event_time": None,
    }


def _open_view(anchor: dict | None = None,
               position_id: str | None = None) -> PositionView:
    """Реальный frozen PositionView H.7.3 (принятая форма публичного API)."""
    return PositionView(
        position_id=position_id or _hex64("prov-open-position"),
        direction="LONG",
        status=VPM_STATUS_OPEN,
        opened_qty=10.0,
        remaining_qty=10.0,
        avg_entry_price=100.0,
        accrued_entry_fee=2.0,
        fees_paid_total=2.0,
        realized_pnl=0.0,
        opened_event_anchor=anchor or _open_anchor(),
        stream_epoch=EPOCH,
        last_transition_anchor=None,
        pnl_unresolved=False,
        closed_by=None)


def _flat_view() -> PositionView:
    """FLAT-вид: подтверждённое отсутствие вхождения; поля None —
    никогда нули (прецедент model.py:617-624)."""
    return PositionView(
        position_id=None, direction=None, status=VPM_STATUS_FLAT,
        opened_qty=None, remaining_qty=None, avg_entry_price=None,
        accrued_entry_fee=None, fees_paid_total=None, realized_pnl=None,
        opened_event_anchor=None, stream_epoch=EPOCH,
        last_transition_anchor=None, pnl_unresolved=False,
        closed_by=None)


def _open_journal(position_id: str, *, rid: str = RID, run: str = RUN,
                  instrument: str = INSTRUMENT, seq: int = SEQ,
                  anchor: dict | None = None) -> tuple:
    """Запись журнала VPM: OPENED-переход (форма public journal_for)."""
    a = anchor or _open_anchor()
    return ({
        "kind": VPM_JOURNAL_KIND_TRANSITION,
        "source": "SIGNAL",
        "runtime_instance_id": rid,
        "event_time": None,
        "payload": {
            "transition_kind": VPM_TRANSITION_KIND_OPENED,
            "runtime_instance_id": rid,
            "execution_run_id": run,
            "instrument_id": instrument,
            "position_id": position_id,
            "position_seq": seq,
            "event_id": a["event_id"],
            "event_type": a["event_type"],
            "sequence_number": a["sequence_number"],
            "stream_epoch": a["stream_epoch"],
            "state_version_after": a["state_version_after"],
        },
        "record_sha256": _hex64(f"journal-{position_id[:8]}"),
    },)


def _anchor() -> ProvisioningAnchor:
    return ProvisioningAnchor(runtime_instance_id=RID,
                              execution_run_id=RUN,
                              instrument_id=INSTRUMENT,
                              stream_epoch=EPOCH,
                              state_version=VERSION)


class FakeFacade(VirtualPositionReadFacade):
    """Изолированный read-only фасад РОВНО публичной формы VPM;
    считает чтения (P-11/P-12) и никогда не мутирует источник."""

    def __init__(self, *, view=None, watermark=(EPOCH, VERSION),
                 journal=(), view_error=None, watermark_error=None,
                 journal_error=None) -> None:
        self._view = view
        self._watermark = watermark
        self._journal = journal
        self._view_error = view_error
        self._watermark_error = watermark_error
        self._journal_error = journal_error
        self.view_reads = 0
        self.watermark_reads = 0
        self.journal_reads = 0

    def read_position_view(self, rid: str):
        self.view_reads += 1
        if self._view_error is not None:
            raise self._view_error
        return self._view

    def read_state_watermark(self, rid: str):
        self.watermark_reads += 1
        if self._watermark_error is not None:
            raise self._watermark_error
        return self._watermark

    def read_position_journal(self, rid: str):
        self.journal_reads += 1
        if self._journal_error is not None:
            raise self._journal_error
        return self._journal


def _provider(facade: VirtualPositionReadFacade,
              anchor: ProvisioningAnchor | None = None) \
        -> PositionContextProvider:
    return PositionContextProvider(facade, anchor or _anchor())


# --- P-1: OPEN ----------------------------------------------------------------

def test_prov_pc_p1_open_position_full_envelope():
    """P-1: полный валидный публичный вид -> OPEN, полная секция, все
    поля равны значениям источника; конверт создан Stage B фабрикой."""
    view = _open_view()
    facade = FakeFacade(view=view, journal=_open_journal(view.position_id))
    result = _provider(facade).build_for_event()
    assert result.status is ProviderStatus.OPEN
    assert result.reason is None
    context = result.context
    assert isinstance(context, PositionContext)
    assert context.has_position is True
    assert context.state is PositionContextState.OPEN
    section = context.position_section
    assert section is not None
    # все поля равны РОВНО значениям источника (никаких умолчаний)
    assert section.position_id == view.position_id
    assert section.position_side == view.direction
    assert section.entry_price == view.avg_entry_price
    assert section.opened_qty == view.opened_qty
    assert section.accrued_entry_fee == view.accrued_entry_fee
    assert section.remaining_qty == view.remaining_qty
    assert section.fees_paid_total == view.fees_paid_total
    assert section.realized_pnl == view.realized_pnl
    assert section.stream_epoch == view.stream_epoch
    assert section.status == VPM_STATUS_OPEN
    # position_seq разрешён из журнала VPM (реконциляция §6.1.1)
    assert section.position_seq == SEQ
    # заголовок: якорь входа вербатимен
    assert dict(context.position_section.opened_event_anchor) == \
        dict(view.opened_event_anchor)
    assert context.runtime_instance_id == RID
    assert context.execution_run_id == RUN
    assert context.instrument_id == INSTRUMENT
    assert context.stream_epoch == EPOCH
    assert context.state_version == VERSION


# --- P-2: FLAT ----------------------------------------------------------------

def test_prov_pc_p2_flat_position():
    """P-2: подтверждённый FLAT-вид -> FLAT-конверт (has_position=False,
    секция отсутствует); никакой подмены нулями."""
    facade = FakeFacade(view=_flat_view())
    result = _provider(facade).build_for_event()
    assert result.status is ProviderStatus.FLAT
    assert result.reason is None
    context = result.context
    assert context.has_position is False
    assert context.position_section is None
    assert context.state is PositionContextState.FLAT
    # якорные поля заголовка присутствуют и валидированы
    assert context.runtime_instance_id == RID
    assert context.stream_epoch == EPOCH
    assert context.state_version == VERSION


def test_prov_pc_p2b_flat_never_zero_substitution():
    """P-2 (I-13): FLAT-конверт не несёт НИКАКИХ позиционных полей —
    ни нулей, ни фиктивной секции."""
    result = _provider(FakeFacade(view=_flat_view())).build_for_event()
    section = result.context.position_section
    assert section is None
    jsonable = result.context.as_jsonable()
    assert jsonable["position_section"] is None
    assert jsonable["has_position"] is False


# --- P-3: MISSING ---------------------------------------------------------------

def test_prov_pc_p3_missing_view_not_flat():
    """P-3: недоступный вид -> MISSING (context=None); НИКОГДА не FLAT."""
    facade = FakeFacade(view=None)
    result = _provider(facade).build_for_event()
    assert result.status is ProviderStatus.MISSING
    assert result.context is None
    assert result.reason.startswith(REASON_VIEW_UNAVAILABLE)
    assert facade.view_reads == 1


def test_prov_pc_p3b_missing_watermark_epoch_open():
    """P-3: подтверждённый watermark отсутствует (эпоха открыта без
    подтверждений — задокументированное публичное условие VPM) ->
    MISSING; вид при этом не конвертируется в FLAT."""
    facade = FakeFacade(view=_open_view(), watermark=None,
                        journal=_open_journal(_hex64("prov-open-position")))
    result = _provider(facade).build_for_event()
    assert result.status is ProviderStatus.MISSING
    assert result.context is None
    assert result.reason.startswith(REASON_WATERMARK_UNAVAILABLE)


def test_prov_pc_p3c_missing_journal_typed():
    """P-3: недоступный журнал (OPEN-путь) -> MISSING; не FLAT, не
    вычисление position_seq «на глаз»."""
    view = _open_view()
    facade = FakeFacade(view=view,
                        journal_error=FacadeReadError(
                            FACADE_POSITION_JOURNAL_UNAVAILABLE,
                            "журнал недоступен"))
    result = _provider(facade).build_for_event()
    assert result.status is ProviderStatus.MISSING
    assert result.context is None
    assert result.reason.startswith(REASON_JOURNAL_UNAVAILABLE)


def test_prov_pc_p3d_unavailable_view_via_facade_error():
    """P-3: фасад сообщил UNAVAILABLE (прецедент композиционной таблицы
    отказов) -> MISSING, причина типизирована."""
    facade = FakeFacade(view_error=FacadeReadError(
        FACADE_POSITION_VIEW_UNAVAILABLE, "источник недоступен"))
    result = _provider(facade).build_for_event()
    assert result.status is ProviderStatus.MISSING
    assert result.reason.startswith(REASON_VIEW_UNAVAILABLE)


# --- P-4: INVALID неполный OPEN -------------------------------------------------

def test_prov_pc_p4_incomplete_open_exact_missing_field():
    """P-4: OPEN-вид без remaining_qty -> INVALID; точное имя отсутствующего
    поля идентифицируемо; никакой подстановки нулями."""
    broken = SimpleNamespace(**{**_open_view().__dict__,
                                "remaining_qty": None})
    facade = FakeFacade(view=broken,
                        journal=_open_journal(_hex64("prov-open-position")))
    result = _provider(facade).build_for_event()
    assert result.status is ProviderStatus.INVALID
    assert result.context is None
    assert result.reason.startswith(REASON_MISSING_FIELD_PREFIX
                                    + "remaining_qty")


def test_prov_pc_p4b_incomplete_open_absent_attribute():
    """P-4: атрибут полностью отсутствует (не None) -> INVALID с точным
    именем поля (duck-typed граница; fail-closed)."""
    full = _open_view().__dict__
    del full["avg_entry_price"]
    broken = SimpleNamespace(**full)
    facade = FakeFacade(view=broken,
                        journal=_open_journal(_hex64("prov-open-position")))
    result = _provider(facade).build_for_event()
    assert result.status is ProviderStatus.INVALID
    assert result.reason.startswith(REASON_MISSING_FIELD_PREFIX
                                    + "avg_entry_price")


# --- P-5: недопустимые типы ------------------------------------------------------

@pytest.mark.parametrize("field,bad_value", [
    ("opened_qty", True),                       # bool не принимается как число
    ("opened_qty", float("nan")),
    ("opened_qty", float("inf")),
    ("remaining_qty", 0.0),                     # ноль вместо значения
    ("avg_entry_price", "100.0"),               # строка не число
    ("accrued_entry_fee", -1.0),                # отрицательная fee
    ("fees_paid_total", -0.5),
    ("stream_epoch", True),                     # bool не принимается как int
    ("stream_epoch", 0),                        # int < 1
    ("stream_epoch", 1.5),                      # float не принимается как int
])
def test_prov_pc_p5_invalid_types_and_ranges(field, bad_value):
    """P-5: bool-as-int, NaN/Infinity, строки, нули-подстановки, вне
    диапазона — INVALID с точным полем; никакой коэрции."""
    broken = SimpleNamespace(**{**_open_view().__dict__, field: bad_value})
    facade = FakeFacade(view=broken,
                        journal=_open_journal(_hex64("prov-open-position")))
    result = _provider(facade).build_for_event()
    assert result.status is ProviderStatus.INVALID, (field, bad_value)
    assert result.context is None
    assert result.reason.startswith(REASON_INVALID_FIELD_PREFIX + field)


def test_prov_pc_p5b_invalid_direction_and_position_id():
    """P-5: направление вне закрытого словаря; position_id не hex64."""
    broken = SimpleNamespace(**{**_open_view().__dict__, "direction": "UP"})
    result = _provider(FakeFacade(
        view=broken, journal=_open_journal(_hex64("prov-open-position")))
    ).build_for_event()
    assert result.status is ProviderStatus.INVALID
    assert result.reason.startswith(REASON_INVALID_FIELD_PREFIX + "direction")
    broken2 = SimpleNamespace(**{**_open_view().__dict__,
                                 "position_id": "not-hex"})
    result2 = _provider(FakeFacade(
        view=broken2, journal=_open_journal("not-hex"))).build_for_event()
    assert result2.status is ProviderStatus.INVALID
    assert result2.reason.startswith(REASON_INVALID_FIELD_PREFIX
                                     + "position_id")


def test_prov_pc_p5c_malformed_view_no_status():
    """P-5: объект без валидного 'status' -> VIEW_MALFORMED."""
    result = _provider(FakeFacade(view=object())).build_for_event()
    assert result.status is ProviderStatus.INVALID
    assert result.reason.startswith(REASON_VIEW_MALFORMED)


# --- P-6: точное равенство шести компонент якоря ---------------------------------

def test_prov_pc_p6_stale_epoch_rejected():
    """P-6: несовпадение stream_epoch (VPM actual vs composition expected)
    -> INVALID STALE_STREAM_EPOCH; никакой конвертации в FLAT."""
    facade = FakeFacade(view=_flat_view(), watermark=(EPOCH + 1, VERSION))
    result = _provider(facade).build_for_event()
    assert result.status is ProviderStatus.INVALID
    assert result.reason.startswith(REASON_STALE_EPOCH)


def test_prov_pc_p6b_stale_version_rejected():
    """P-6: несовпадение state_version -> INVALID STALE_STATE_VERSION."""
    facade = FakeFacade(view=_flat_view(), watermark=(EPOCH, VERSION + 1))
    result = _provider(facade).build_for_event()
    assert result.status is ProviderStatus.INVALID
    assert result.reason.startswith(REASON_STALE_VERSION)


@pytest.mark.parametrize("field,reason_prefix", [
    ("runtime_instance_id", REASON_RUNTIME_IDENTITY_MISMATCH),
    ("execution_run_id", REASON_RUN_IDENTITY_MISMATCH),
    ("instrument_id", REASON_INSTRUMENT_MISMATCH),
])
def test_prov_pc_p6c_identity_mismatch_via_journal_crosscheck(field,
                                                              reason_prefix):
    """P-6: несовпадение identity-компоненты между composition anchor и
    публичными данными VPM (запись журнала OPENED) -> INVALID; два
    независимых источника; никакой подстановки."""
    view = _open_view()
    record = _open_journal(view.position_id)[0]
    mutated = {**record, "payload": {**record["payload"], field: "foreign"}}
    facade = FakeFacade(view=view, journal=(mutated,))
    result = _provider(facade).build_for_event()
    assert result.status is ProviderStatus.INVALID
    assert result.reason.startswith(reason_prefix)


def test_prov_pc_p6d_hash_member_pinned_expected():
    """P-6/P-7: шестая компонента (state_sha256) при ExpectedAnchor
    обязана совпасть с хешем построенного конверта."""
    view = _flat_view()
    facade = FakeFacade(view=view)
    first = _provider(facade).build_for_event()
    assert first.status is ProviderStatus.FLAT
    pinned = ExpectedAnchor.pinned_from(
        _anchor(), state_sha256=first.context.position_state_sha256)
    again = PositionContextProvider(FakeFacade(view=view),
                                    pinned).build_for_event()
    assert again.status is ProviderStatus.FLAT
    assert again.context.position_state_sha256 == \
        pinned.state_sha256


# --- P-7: несовпадение хеша ------------------------------------------------------

def test_prov_pc_p7_hash_mismatch_rejected():
    """P-7: VPM-состояние, чей контрактный хеш отличается от закреплённого
    ожидания, не производит OPEN/FLAT -> INVALID PINNED_HASH_MISMATCH."""
    wrong_pinned = ExpectedAnchor(
        runtime_instance_id=RID, execution_run_id=RUN,
        instrument_id=INSTRUMENT, stream_epoch=EPOCH,
        state_version=VERSION, state_sha256=_EVIL_HEX)
    facade = FakeFacade(view=_flat_view())
    result = PositionContextProvider(facade, wrong_pinned).build_for_event()
    assert result.status is ProviderStatus.INVALID
    assert result.context is None
    assert result.reason.startswith(REASON_HASH_MISMATCH)


def test_prov_pc_p7b_state_change_after_pin_detected():
    """P-7/I-3: изменение VPM-состояния после закрепления якоря делает
    старый контекст невоспроизводимым -> INVALID (никакой stale-доставки)."""
    facade_v2 = FakeFacade(view=_flat_view(), watermark=(EPOCH, VERSION))
    pinned_ctx = _provider(facade_v2).build_for_event()
    assert pinned_ctx.status is ProviderStatus.FLAT
    pinned = ExpectedAnchor.pinned_from(
        _anchor(),
        state_sha256=pinned_ctx.context.position_state_sha256)
    # состояние изменилось: watermark той же пары, но содержимое иное
    changed_view = _flat_view()
    changed_view = PositionView(**{**changed_view.__dict__})
    facade_v3 = FakeFacade(view=changed_view,
                           watermark=(EPOCH, VERSION + 1))
    result = PositionContextProvider(facade_v3, pinned).build_for_event()
    assert result.status is ProviderStatus.INVALID
    assert result.reason.startswith(REASON_STALE_VERSION)


# --- P-8: неоднозначный слот ------------------------------------------------------

def test_prov_pc_p8_ambiguous_slot_fail_closed():
    """P-8: несколько кандидатов на один binding (VPM position_view
    поднимает структурный отказ) -> INVALID AMBIGUOUS_POSITION_SLOT;
    никакой произвольной выборки."""
    facade = FakeFacade(view_error=FacadeReadError(
        FACADE_POSITION_VIEW_AMBIGUOUS,
        "position_view: >1 открытых слотов [FACT manager.py:1772-1777]"))
    result = _provider(facade).build_for_event()
    assert result.status is ProviderStatus.INVALID
    assert result.reason.startswith(REASON_SLOT_AMBIGUOUS)


def test_prov_pc_p8b_ambiguous_seq_fail_closed():
    """P-8: более одной OPENED-записи журнала для одного
    (position_id, epoch) -> INVALID AMBIGUOUS_POSITION_SEQ."""
    view = _open_view()
    facade = FakeFacade(view=view, journal=(_open_journal(view.position_id)[0],
                                            _open_journal(view.position_id)[0]))
    result = _provider(facade).build_for_event()
    assert result.status is ProviderStatus.INVALID
    assert result.reason.startswith(REASON_SEQ_AMBIGUOUS)


# --- P-9: глубокая иммутабельность ------------------------------------------------

def test_prov_pc_p9_source_dict_mutation_does_not_leak():
    """P-9: мутация исходного словаря вызывающей стороны ПОСЛЕ чтения не
    меняет конверт (deep-freeze на границе Stage B фабрики)."""
    anchor = _open_anchor()
    view = _open_view(anchor=anchor)
    facade = FakeFacade(view=view, journal=_open_journal(view.position_id))
    result = _provider(facade).build_for_event()
    assert result.status is ProviderStatus.OPEN
    frozen_before = dict(result.context.position_section.opened_event_anchor)
    # мутация ИСХОДНОГО словаря после построения конверта
    anchor["sequence_number"] = 9999
    assert dict(result.context.position_section.opened_event_anchor) == \
        frozen_before
    assert result.context.position_state_sha256 == \
        _provider(FakeFacade(view=_open_view(anchor=dict(_open_anchor())),
                             journal=_open_journal(
                                 _hex64("prov-open-position")))
                  ).build_for_event().context.position_state_sha256


def test_prov_pc_p9b_consumer_mutation_refused():
    """P-9: попытка мутации конверта потребителем отклонена (frozen)."""
    result = _provider(FakeFacade(view=_flat_view())).build_for_event()
    context = result.context
    with pytest.raises(FrozenInstanceError):
        context.has_position = True
    section = _provider(FakeFacade(
        view=_open_view(),
        journal=_open_journal(_hex64("prov-open-position")))
    ).build_for_event().context.position_section
    with pytest.raises(FrozenInstanceError):
        section.remaining_qty = 0.0


# --- P-10: детерминированный реплей ------------------------------------------------

def test_prov_pc_p10_deterministic_replay_identical_envelope():
    """P-10: идентичный вид + идентичный якорь -> идентичные поля,
    context_id и position_state_sha256; без часов/случайности."""
    view = _open_view()
    journal = _open_journal(view.position_id)
    first = _provider(FakeFacade(view=view, journal=journal)) \
        .build_for_event()
    second = _provider(FakeFacade(view=view, journal=journal)) \
        .build_for_event()
    assert first.status is ProviderStatus.OPEN
    assert second.status is ProviderStatus.OPEN
    assert first.context.position_state_sha256 == \
        second.context.position_state_sha256
    assert first.context.context_id == second.context.context_id
    assert first.context.as_jsonable() == second.context.as_jsonable()


def test_prov_pc_p10b_different_state_different_identity():
    """P-10(10): различное материальное состояние не даёт того же
    identity конверта."""
    flat = _provider(FakeFacade(view=_flat_view())).build_for_event()
    view = _open_view()
    opened = _provider(FakeFacade(view=view,
                                  journal=_open_journal(view.position_id))
                       ).build_for_event()
    assert flat.context.position_state_sha256 != \
        opened.context.position_state_sha256
    assert flat.context.context_id != opened.context.context_id


# --- P-11: без кэша / N-1 ----------------------------------------------------------

def test_prov_pc_p11_no_caching_fresh_read_each_event():
    """P-11: каждое событие читает свежий вид по своему закреплённому
    якорю; ранее возвращённый конверт не переиспользуется; провайдер
    делает РОВНО одно чтение на вызов."""
    facade = FakeFacade(view=_flat_view())
    provider = _provider(facade)
    first = provider.build_for_event()
    reads_after_first = facade.view_reads
    second = provider.build_for_event()
    assert facade.view_reads == reads_after_first + 1
    assert second.status is ProviderStatus.FLAT
    # смена состояния VPM между событиями отражается немедленно
    facade._view = _open_view()
    facade._journal = _open_journal(_hex64("prov-open-position"))
    third = provider.build_for_event()
    assert third.status is ProviderStatus.OPEN
    assert third.context.position_state_sha256 != \
        first.context.position_state_sha256


def test_prov_pc_p11b_no_state_kept_between_calls():
    """P-11(§8.1(2)): провайдер не хранит позиционного состояния —
    публичная поверхность экземпляра не содержит конвертов/секций."""
    provider = _provider(FakeFacade(view=_open_view(),
                                    journal=_open_journal(
                                        _hex64("prov-open-position"))))
    provider.build_for_event()
    for name, value in vars(provider).items():
        assert not isinstance(value, PositionContext), name
        assert not isinstance(value, PositionContextResult), name


# --- P-12: только публичный API ----------------------------------------------------

_PROVIDER_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "providers", "position_context_provider.py")

_FORBIDDEN_IMPORT_ROOTS = (
    "virtual_position", "exit_glue", "decision_engine", "decision_stream",
    "signal_interpretation", "risk_gate", "virtual_execution",
    "execution_audit_glue", "strategy_runtime", "candidate", "broker",
    "network", "requests", "urllib", "socket",
)

_MUTATION_METHOD_NAMES = {
    # публичная поверхность мутации VPM (apply/advance/on_reset/recover/
    # restore/reset; manager.py PUBLIC_API §3);_generic имена (open/close/
    # update/append) исключены — они встречаются в безобидных локальных
    # структурах; запрет присваиваний чужим атрибутам проверяется отдельно
    "apply", "advance", "on_reset", "recover", "restore", "reset",
    "mutate",
}


def _provider_tree() -> ast.Module:
    with open(_PROVIDER_PATH, "r", encoding="utf-8") as handle:
        return ast.parse(handle.read())


def test_prov_pc_p12_provider_imports_contract_only():
    """P-12 (AST): провайдер импортирует только stdlib + Stage B
    контракт; никаких forbidden-корней и exit_glue."""
    tree = _provider_tree()
    imported_roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported_roots.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                imported_roots.add(node.module.split(".")[0])
    forbidden = imported_roots & set(_FORBIDDEN_IMPORT_ROOTS)
    assert not forbidden, f"запрещённые импорты провайдера: {forbidden}"
    allowed = {"__future__", "abc", "enum", "dataclasses", "typing",
               "exit_contracts"}
    assert imported_roots <= allowed, imported_roots


def test_prov_pc_p12b_no_mutation_surface_calls():
    """P-12/§8.2 (AST): в провайдере нет ни одного вызова метода
    мутации VPM и ни одного присваивания атрибутам чужих объектов."""
    tree = _provider_tree()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and \
                isinstance(node.func, ast.Attribute):
            assert node.func.attr not in _MUTATION_METHOD_NAMES, \
                f"вызов мутационного метода {node.func.attr!r} в провайдере"
        if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) \
                else [node.target]
            for target in targets:
                if isinstance(target, ast.Attribute):
                    owner = target.value
                    assert isinstance(owner, ast.Name) and owner.id == "self", \
                        f"присваивание чужому атрибуту {ast.dump(target)[:80]}"


def test_prov_pc_p12c_facade_interface_is_readonly():
    """P-12: абстрактный фасад не раскрывает ни одной операции мутации
    (ТЗ §6.4: apply/close/open/update/mutate/reset/restore отсутствуют)."""
    surface = {name for name in VirtualPositionReadFacade.__dict__
               if not name.startswith("_")}
    assert surface == {"read_position_view", "read_state_watermark",
                       "read_position_journal"}, surface


def test_prov_pc_p12d_facade_failure_not_fail_open():
    """P-12/§7.4: типизированный отказ фасада НИКОГДА не превращается в
    FLAT/OPEN; AMBIGUOUS/INVALID/TAMPERED -> INVALID; UNAVAILABLE ->
    MISSING (таблица классификации едина)."""
    cases = (
        (FacadeReadError(FACADE_POSITION_VIEW_AMBIGUOUS, "x"),
         ProviderStatus.INVALID, REASON_SLOT_AMBIGUOUS),
        (FacadeReadError(FACADE_POSITION_VIEW_UNAVAILABLE, "x"),
         ProviderStatus.MISSING, REASON_VIEW_UNAVAILABLE),
        (FacadeReadError(FACADE_POSITION_JOURNAL_TAMPERED, "x"),
         ProviderStatus.INVALID, REASON_JOURNAL_TAMPERED),
        (FacadeReadError(FACADE_POSITION_JOURNAL_UNAVAILABLE, "x"),
         ProviderStatus.MISSING, REASON_JOURNAL_UNAVAILABLE),
    )
    for error, expected, reason_prefix in cases:
        view = _open_view()
        facade = FakeFacade(view=view, journal_error=error)
        result = _provider(facade).build_for_event()
        assert result.status is expected, (error.reason, result.status)
        assert result.reason.startswith(reason_prefix), result.reason


# --- adversarial §13 -----------------------------------------------------------------

def test_prov_pc_adv13_10_unsupported_status():
    """§13(10): неподдерживаемый статус вида -> INVALID UNSUPPORTED_
    POSITION_STATUS (никакой нормализации CLOSED/CLEARED в FLAT)."""
    weird = SimpleNamespace(**{**_open_view().__dict__, "status": "CLOSED"})
    result = _provider(FakeFacade(view=weird)).build_for_event()
    assert result.status is ProviderStatus.INVALID
    assert result.reason.startswith(REASON_UNSUPPORTED_STATUS)


def test_prov_pc_adv13_9_missing_authoritative_hash():
    """§13(9): watermark=None (авторитетная версия недоступна) -> MISSING;
    никакой синтетической версии."""
    result = _provider(FakeFacade(view=_flat_view(), watermark=None)) \
        .build_for_event()
    assert result.status is ProviderStatus.MISSING
    assert result.reason.startswith(REASON_WATERMARK_UNAVAILABLE)


def test_prov_pc_adv13_4_5_watermark_malformed():
    """§13(4)/(5): структурно недопустимый watermark -> INVALID."""
    for bad in ((1,), (1, 2, 3), "1-2", (True, 2), (1, 2.5)):
        result = _provider(FakeFacade(view=_flat_view(),
                                      watermark=bad)).build_for_event()
        assert result.status is ProviderStatus.INVALID, bad
        assert result.reason.startswith(REASON_VIEW_INVALID)


def test_prov_pc_adv13_contradictory_epoch():
    """§13: OPEN-вид чужой эпохи (позиция не может быть открыта в чужой
    эпохе) -> INVALID CONTRADICTORY_POSITION_EPOCH."""
    view = _open_view()
    broken = SimpleNamespace(**{**view.__dict__, "stream_epoch": EPOCH + 5})
    result = _provider(FakeFacade(
        view=broken, journal=_open_journal(view.position_id))).build_for_event()
    assert result.status is ProviderStatus.INVALID
    assert result.reason.startswith(REASON_CONTRADICTORY_EPOCH)


def test_prov_pc_adv13_contradictory_flat_view():
    """§13(16)-смежный: FLAT-вид, несущий вхождение -> INVALID (никакой
    нормализации)."""
    broken = SimpleNamespace(**{**_flat_view().__dict__,
                                "position_id": _hex64("ghost")})
    result = _provider(FakeFacade(view=broken)).build_for_event()
    assert result.status is ProviderStatus.INVALID
    assert result.reason.startswith(REASON_CONTRADICTORY_FLAT)


def test_prov_pc_adv13_seq_unresolvable():
    """§13: OPEN-вид без OPENED-записи в журнале -> INVALID (вид и журнал
    противоречивы); никакой подстановки position_seq."""
    view = _open_view()
    result = _provider(FakeFacade(view=view, journal=())).build_for_event()
    assert result.status is ProviderStatus.INVALID
    assert result.reason.startswith(REASON_SEQ_UNRESOLVABLE)


def test_prov_pc_adv13_seq_bad_type():
    """§13: position_seq записи не int >= 1 -> INVALID."""
    view = _open_view()
    record = _open_journal(view.position_id)[0]
    broken = {**record, "payload": {**record["payload"],
                                    "position_seq": True}}
    result = _provider(FakeFacade(view=view, journal=(broken,))) \
        .build_for_event()
    assert result.status is ProviderStatus.INVALID
    assert result.reason.startswith(REASON_SEQ_UNRESOLVABLE)


def test_prov_pc_adv13_open_anchor_mismatch():
    """§13: якорь открытия вида противоречит записи журнала -> INVALID
    OPEN_ANCHOR_MISMATCH (противоречивые источники, fail-closed)."""
    view = _open_view()
    record = _open_journal(view.position_id)[0]
    broken = {**record, "payload": {**record["payload"],
                                    "sequence_number": 4242}}
    result = _provider(FakeFacade(view=view, journal=(broken,))) \
        .build_for_event()
    assert result.status is ProviderStatus.INVALID
    assert result.reason.startswith(REASON_OPEN_ANCHOR_MISMATCH)


def test_prov_pc_adv13_journal_tampered_typed():
    """§13(12)/13: отказ чтения журнала TAMPERED -> INVALID (данные есть,
    но недостоверны), UNAVAILABLE -> MISSING."""
    view = _open_view()
    tampered = FakeFacade(view=view, journal_error=FacadeReadError(
        FACADE_POSITION_JOURNAL_TAMPERED, "record_sha256 mismatch"))
    result = _provider(tampered).build_for_event()
    assert result.status is ProviderStatus.INVALID
    assert result.reason.startswith(REASON_JOURNAL_TAMPERED)
    unavailable = FakeFacade(view=view, journal_error=FacadeReadError(
        FACADE_POSITION_JOURNAL_UNAVAILABLE, "journal crash"))
    result2 = _provider(unavailable).build_for_event()
    assert result2.status is ProviderStatus.MISSING


def test_prov_pc_adv13_view_invalid_type_from_facade():
    """§13(1): фасад вернул не PositionView -> INVALID (прецедент
    композиционной классификации POSITION_VIEW_INVALID)."""
    from exit_contracts.providers.position_context_provider import \
        FACADE_POSITION_VIEW_INVALID
    facade = FakeFacade(view_error=FacadeReadError(
        FACADE_POSITION_VIEW_INVALID, "чужой тип объекта"))
    result = _provider(facade).build_for_event()
    assert result.status is ProviderStatus.INVALID
    assert result.reason.startswith(REASON_VIEW_INVALID)


def test_prov_pc_adv13_no_bar_counter_derivation():
    """§13(20)/I-4: sequence_number НИКОГДА не используется как счётчик
    баров/длительность позиции; bars_in_position отсутствует в v1."""
    view = _open_view()
    anchor = dict(view.opened_event_anchor)
    anchor["sequence_number"] = 100500
    tall_view = _open_view(anchor=anchor)
    record = _open_journal(tall_view.position_id, anchor=anchor)[0]
    result = _provider(FakeFacade(view=tall_view, journal=(record,))) \
        .build_for_event()
    assert result.status is ProviderStatus.OPEN
    section = result.context.position_section
    assert not hasattr(section, "bars_in_position")
    jsonable = section.to_jsonable()
    assert "bars_in_position" not in jsonable
    assert "entry_timestamp" not in jsonable


def test_prov_pc_adv13_no_zero_substitution_anywhere():
    """§13(19)/I-13: ни одно отсутствующее числовое поле не замещается
    нулём: MISSING/INVALID — единственные исходы."""
    for field in ("opened_qty", "remaining_qty", "avg_entry_price",
                  "accrued_entry_fee", "fees_paid_total", "realized_pnl"):
        broken = SimpleNamespace(**{**_open_view().__dict__, field: None})
        result = _provider(FakeFacade(
            view=broken,
            journal=_open_journal(_hex64("prov-open-position")))
        ).build_for_event()
        assert result.status is ProviderStatus.INVALID, field
        assert result.reason.startswith(REASON_MISSING_FIELD_PREFIX + field)
        assert "0" not in result.reason.split(":")[1][:4]


def test_prov_pc_adv13_result_invariants_enforced():
    """§13(18): PositionContextResult закрепляет инварианты при
    конструировании (OPEN без контекста; INVALID с контекстом; пятого
    статуса нет)."""
    with pytest.raises(ValueError):
        PositionContextResult(status=ProviderStatus.OPEN, context=None,
                              reason=None)
    with pytest.raises(ValueError):
        PositionContextResult(status=ProviderStatus.MISSING, context=None,
                              reason=None)
    flat = _provider(FakeFacade(view=_flat_view())).build_for_event()
    with pytest.raises(ValueError):
        PositionContextResult(status=ProviderStatus.MISSING,
                              context=flat.context, reason="x")
    with pytest.raises(ValueError):
        PositionContextResult(status="OPEN", context=None, reason="x")
    with pytest.raises(ValueError):
        ProviderStatus("UNKNOWN")


def test_prov_pc_adv13_anchor_validation_strict():
    """§6.3: якоря валидируются строго: bool не int; пустые строки
    запрещены; float не принимается; state_sha256 обязан быть hex64;
    обязательных значений по умолчанию нет."""
    with pytest.raises(ValueError):
        ProvisioningAnchor(runtime_instance_id="", execution_run_id=RUN,
                           instrument_id=INSTRUMENT, stream_epoch=EPOCH,
                           state_version=VERSION)
    with pytest.raises(ValueError):
        ProvisioningAnchor(runtime_instance_id=RID, execution_run_id=RUN,
                           instrument_id=INSTRUMENT, stream_epoch=True,
                           state_version=VERSION)
    with pytest.raises(ValueError):
        ProvisioningAnchor(runtime_instance_id=RID, execution_run_id=RUN,
                           instrument_id=INSTRUMENT, stream_epoch=1.0,
                           state_version=VERSION)
    with pytest.raises(ValueError):
        ExpectedAnchor(runtime_instance_id=RID, execution_run_id=RUN,
                       instrument_id=INSTRUMENT, stream_epoch=EPOCH,
                       state_version=VERSION, state_sha256="nothex")
    with pytest.raises(ValueError):
        ExpectedAnchor(runtime_instance_id=RID, execution_run_id=RUN,
                       instrument_id=INSTRUMENT, stream_epoch=EPOCH,
                       state_version=VERSION, state_sha256=_EVIL_HEX[:-1])
    with pytest.raises(ValueError):
        ExpectedAnchor.pinned_from("not-anchor",
                                   state_sha256=_EVIL_HEX)


def test_prov_pc_adv13_repeated_read_same_anchor_identical():
    """§13(14)/P-10: провайдер вызван дважды для того же события/якоря —
    идентичный результат (чистая детерминированная функция)."""
    view = _open_view()
    journal = _open_journal(view.position_id)
    provider = _provider(FakeFacade(view=view, journal=journal))
    first = provider.build_for_event()
    second = provider.build_for_event()
    assert first.context.as_jsonable() == second.context.as_jsonable()


def test_prov_pc_adv13_tamper_detected_by_factory_verification():
    """§13(17)-смежный: подмена содержимого доставленного конверта
    обнаруживается класс B фабрики (tamper -> INVALID), ничего не
    «чинится» молча."""
    view = _open_view()
    result = _provider(FakeFacade(view=view,
                                  journal=_open_journal(view.position_id))
                       ).build_for_event()
    context = result.context
    # подмена содержимого СЕКЦИИ (якорные члены не тронуты): class B
    # доходит до самоверификации хеша и обнаруживает tamper
    tampered_section = context.position_section
    object.__setattr__(tampered_section, "realized_pnl", 12345.0)
    with pytest.raises(PositionContextInvalidError):
        from exit_contracts.position_context import PositionContextFactory
        PositionContextFactory.verify_fresh(
            context,
            expected_runtime_instance_id=context.runtime_instance_id,
            expected_execution_run_id=context.execution_run_id,
            expected_instrument_id=context.instrument_id,
            expected_stream_epoch=context.stream_epoch,
            expected_state_version=context.state_version,
            expected_state_sha256=context.position_state_sha256)


# --- консистентность словарей VPM (duck-typed boundary) ------------------------------

def test_prov_pc_vocabulary_matches_vpm_dictionaries():
    """Строковые литералы провайдера обязаны совпадать с принятым
    словарём VPM (закрытые словари; drift тестом закреплён)."""
    assert VPM_STATUS_OPEN in POSITION_STATUS_VALUES
    assert VPM_STATUS_FLAT in POSITION_STATUS_VALUES
    assert VPM_TRANSITION_KIND_OPENED in POSITION_TRANSITION_KINDS
    assert VPM_TRANSITION_KIND_OPENED == OPENED
    assert VPM_JOURNAL_KIND_TRANSITION == JOURNAL_KIND_TRANSITION
