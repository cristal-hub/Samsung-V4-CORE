# virtual_position/tests/test_group_c_pricing.py
# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION. Группа C — PRICING
# (ТЗ §6; EXECUTION_PRICE_PROVENANCE_CONTRACT §2–§6; PD-6/PD-7/PD-15;
# NQ-5; EVENT_ORDERING §4).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.

from __future__ import annotations

import pytest

import virtual_position as vp
import vpm_test_helpers as h
from vpm_test_helpers import make_exec_price, make_mark, make_verdict

pytestmark = pytest.mark.infrastructure


def _entry_signal(vpm_env):
    import h6_test_fixtures as h6f
    import h71_test_fixtures as h71f
    step = h71f.interpret(vpm_env.entry_env, h6f.make_bar_event(
        "evt_c_base", sequence_number=1), state_version_after=2)
    return step.signal


# --- валидные объекты цен (ТЗ §6 тесты 1–2) ---------------------------------


def test_C1_valid_execution_price(vpm_env):
    """C-1: валидная ExecutionPrice; identity верифицирован; OWNER_EXPLICIT
    единственный базис; frozen."""
    signal = _entry_signal(vpm_env)
    price = make_exec_price(signal, price=100.0)
    assert price.price == 100.0
    assert price.price_basis == "OWNER_EXPLICIT"
    assert len(price.execution_price_sha256) == 64
    with pytest.raises(Exception):
        price.price = 1.0  # type: ignore


def test_C2_valid_reference_price():
    """C-2: валидная ReferencePrice (mark); identity; никогда не цена
    перехода (отдельный тип; конвертация не предусмотрена API)."""
    mark = make_mark(price=105.0, epoch=1, state_version=2)
    assert mark.price == 105.0
    assert len(mark.reference_price_sha256) == 64
    # у ReferencePrice НЕТ полей ExecutionPrice (структурное разведение
    # §1: типы НЕ взаимозаменяемы)
    assert not hasattr(mark, "price_source_policy")
    assert not hasattr(mark, "signal_decision_sha256")


def test_C3_execution_price_structural_validation(vpm_env):
    """C-3: структурная валидация §2.2 fail-closed: price ≤ 0/NaN/bool;
    базис; time_policy/price_time согласованность; sha-верификация."""
    signal = _entry_signal(vpm_env)
    with pytest.raises(vp.PositionInputError):
        make_exec_price(signal, price=0.0)
    with pytest.raises(vp.PositionInputError):
        make_exec_price(signal, price=-5.0)
    # NaN/±Infinity отклоняются канонизацией H.2 при вычислении sha
    # фабрикой ИЛИ конструктором (оба пути fail-closed)
    from validators.canonical import CanonicalizationError
    with pytest.raises((vp.PositionInputError, CanonicalizationError)):
        make_exec_price(signal, price=float("nan"))
    with pytest.raises(vp.PositionInputError):
        make_exec_price(signal, time_policy="EVENT_TIME_PROVIDED",
                        price_time=None)
    with pytest.raises(vp.PositionInputError):
        make_exec_price(signal, time_policy="EVENT_TIME_ABSENT_DECLARED",
                        price_time="2026-12-03T10:00:00Z")
    with pytest.raises(vp.PositionInputError):
        make_exec_price(signal, time_policy="SOME_OTHER_POLICY",
                        price_time="2026-12-03T10:00:00Z")
    # подмена identity → отказ
    payload = {
        "price": 100.0, "price_basis": "OWNER_EXPLICIT",
        "source": h.PROVIDER, "price_time": None,
        "time_policy": "EVENT_TIME_ABSENT_DECLARED",
        "stream_epoch": signal.stream_epoch,
        "state_version": signal.state_version_after,
        "event_id": signal.event_id,
        "sequence_number": signal.sequence_number,
        "signal_decision_sha256": signal.decision_sha256,
        "price_source_policy": "SAME_EVENT_LATER_POINT",
        "causality_token": "tok", "slippage": None, "normalization": None,
    }
    with pytest.raises(vp.PositionInputError):
        vp.ExecutionPrice(execution_price_sha256="0" * 64, **payload)


def test_C4_reference_price_structural_validation():
    """C-4: структурная валидация ReferencePrice fail-closed."""
    with pytest.raises(vp.PositionInputError):
        make_mark(price=0.0)
    from validators.canonical import CanonicalizationError
    with pytest.raises((vp.PositionInputError, CanonicalizationError)):
        make_mark(price=float("inf"))
    payload = {"price": 100.0, "source": h.PROVIDER, "stream_epoch": 1,
               "state_version": 2}
    with pytest.raises(vp.PositionInputError):
        vp.ReferencePrice(reference_price_sha256="0" * 64, **payload)


# --- причинность (ТЗ §6 тесты 3–9; контракт §3) ------------------------------


def test_C5_wrong_provider_rejected_nq5(vpm_env):
    """C-5 (NQ-5): source не зарегистрирован → EXECUTION_PRICE_REJECTED /
    PRICE_VALIDATION_FAILED на apply; диагностический исход, состояние
    не меняется; retry разрешён."""
    manager, signal, rid = _prepared(vpm_env)
    from vpm_test_helpers import PROVIDER
    bad = make_exec_price(signal, price=100.0, source="rogue_provider")
    transition = manager.apply(signal, h.make_verdict(signal), bad)
    assert transition.transition_kind == "EXECUTION_PRICE_REJECTED"
    assert transition.data_unavailable_reason == "PRICE_VALIDATION_FAILED"
    # retry с корректной ценой разрешён (слот state-registry не занят)
    good = make_exec_price(signal, price=100.0, source=PROVIDER)
    ok = manager.apply(signal, h.make_verdict(signal), good)
    assert ok.transition_kind == "OPENED"


def test_C6_missing_provider_registration_same_as_unregistered():
    """C-6: пустой список provider_versions невозможен (ConfigError на
    политике) — неявный provider по умолчанию ЗАПРЕЩЁН (NQ-5)."""
    with pytest.raises(vp.PositionConfigError):
        h.make_policy(providers=())


def test_C7_provider_version_mismatch_fails(vpm_env):
    """C-7: provider с той же меткой, но из ЧУЖОГО списка (политика
    другого владельца) → PRICE_VALIDATION_FAILED (идентичность
    provider'а — по явно зарегистрированной метке)."""
    manager, signal, rid = _prepared(vpm_env, providers=("other_prov",))
    price = make_exec_price(signal, source=h.PROVIDER)
    transition = manager.apply(signal, h.make_verdict(signal), price)
    assert transition.transition_kind == "EXECUTION_PRICE_REJECTED"


def test_C8_same_event_later_point_rules(vpm_env):
    """C-8: SAME_EVENT_LATER_POINT — цена ТОГО ЖЕ события (event_id/
    sequence_number совпадают); чужое событие → PRICE_CAUSALITY_REJECTED."""
    manager, signal, rid = _prepared(vpm_env)
    same = make_exec_price(signal, price=100.0,
                           price_source_policy="SAME_EVENT_LATER_POINT")
    assert manager.apply(signal, h.make_verdict(signal),
                         same).transition_kind == "OPENED"


def test_C9_same_event_policy_with_other_event_rejected(vpm_env):
    """C-9: SAME_EVENT_LATER_POINT с event_id/seq другого события →
    диагностический отказ цены (причинность §3.4)."""
    manager, signal, rid = _prepared(vpm_env)
    other = make_exec_price(signal, price=100.0, event_id="evt_other",
                            sequence_number=99,
                            price_source_policy="SAME_EVENT_LATER_POINT")
    transition = manager.apply(signal, h.make_verdict(signal), other)
    assert transition.transition_kind == "EXECUTION_PRICE_REJECTED"
    assert transition.data_unavailable_reason == "PRICE_CAUSALITY_REJECTED"


def test_C10_later_event_allowed(vpm_env):
    """C-10: допустимый LATER_EVENT — СТРОГО последующее событие той же
    эпохи (seq > S.seq; state_version > S.state_version_after)."""
    manager, signal, rid = _prepared(vpm_env)
    later = make_exec_price(signal, price=100.0,
                            price_source_policy="LATER_EVENT",
                            event_id="evt_next",
                            sequence_number=signal.sequence_number + 1,
                            state_version=signal.state_version_after + 1)
    assert manager.apply(signal, h.make_verdict(signal),
                         later).transition_kind == "OPENED"


def test_C11_later_event_not_later_rejected(vpm_env):
    """C-11: LATER_EVENT с непоследующим событием →
    PRICE_CAUSALITY_REJECTED (§3.4)."""
    manager, signal, rid = _prepared(vpm_env)
    same_seq = make_exec_price(signal, price=100.0,
                               price_source_policy="LATER_EVENT",
                               event_id="evt_other",
                               sequence_number=signal.sequence_number,
                               state_version=signal.state_version_after + 1)
    transition = manager.apply(signal, h.make_verdict(signal), same_seq)
    assert transition.transition_kind == "EXECUTION_PRICE_REJECTED"
    assert transition.data_unavailable_reason == "PRICE_CAUSALITY_REJECTED"


def test_C12_look_ahead_rejected(vpm_env):
    """C-12: look-ahead — цена, сформированная ДО сигнала
    (state_version < S.state_version_after) → PRICE_CAUSALITY_REJECTED
    (§3.3; TF-07)."""
    manager, signal, rid = _prepared(vpm_env)
    past = make_exec_price(signal, price=100.0,
                           state_version=signal.state_version_after - 1)
    transition = manager.apply(signal, h.make_verdict(signal), past)
    assert transition.transition_kind == "EXECUTION_PRICE_REJECTED"
    assert transition.data_unavailable_reason == "PRICE_CAUSALITY_REJECTED"


def test_C13_epoch_mismatch_rejected(vpm_env):
    """C-13: несовпадение эпохи цены → PRICE_EPOCH_MISMATCH (§3.1)."""
    manager, signal, rid = _prepared(vpm_env)
    wrong_epoch = make_exec_price(signal, price=100.0)
    object.__setattr__(wrong_epoch, "stream_epoch",
                       signal.stream_epoch + 1)  # имитация чужой эпохи
    transition = manager.apply(signal, h.make_verdict(signal), wrong_epoch)
    assert transition.transition_kind == "EXECUTION_PRICE_REJECTED"
    assert transition.data_unavailable_reason == "PRICE_EPOCH_MISMATCH"


def test_C14_decision_binding_mismatch_rejected(vpm_env):
    """C-14: цена чужого решения (signal_decision_sha256 ≠
    decision_sha256) → PRICE_SIGNAL_MISMATCH (§3.2)."""
    manager, signal, rid = _prepared(vpm_env)
    from validators.canonical import canonical_sha256
    forged = make_exec_price(signal, price=100.0)
    object.__setattr__(forged, "signal_decision_sha256",
                       canonical_sha256({"forged": True}))
    transition = manager.apply(signal, h.make_verdict(signal), forged)
    assert transition.transition_kind == "EXECUTION_PRICE_REJECTED"
    assert transition.data_unavailable_reason == "PRICE_SIGNAL_MISMATCH"


def test_C15_stale_price_via_lower_state_version_is_causality_reject(vpm_env):
    """C-15: устаревшая цена (state_version ниже якоря сигнала при
    LATER_EVENT) → PRICE_CAUSALITY_REJECTED; никакой «stale-семантики»
    без watermark-верхней границы (H.7.3.2: PRICE_CAUSALITY_REJECTED
    заменил PRICE_STALE-класс нарушений причинности)."""
    manager, signal, rid = _prepared(vpm_env)
    stale = make_exec_price(signal, price=100.0,
                            price_source_policy="LATER_EVENT",
                            event_id="evt_next",
                            sequence_number=signal.sequence_number + 1,
                            state_version=signal.state_version_after)
    transition = manager.apply(signal, h.make_verdict(signal), stale)
    assert transition.transition_kind == "EXECUTION_PRICE_REJECTED"
    assert transition.data_unavailable_reason == "PRICE_CAUSALITY_REJECTED"


def test_C16_forbidden_fallbacks_unreachable(vpm_env):
    """C-16: forbidden fallbacks недостижимы — отсутствие цены →
    диагностический EXECUTION_PRICE_REJECTED/PRICE_UNAVAILABLE (не
    ноль, не последняя цена, не MarketDataView); MarketDataView не
    источник цены (API не принимает из неё цену)."""
    manager, signal, rid = _prepared(vpm_env)
    view = vp.MarketDataView(stream_epoch=1, state_version=2,
                             source="diag",
                             payload={"last_price": 123.0})
    transition = manager.apply(signal, h.make_verdict(signal), None,
                               view=view)
    assert transition.transition_kind == "EXECUTION_PRICE_REJECTED"
    assert transition.data_unavailable_reason == "PRICE_UNAVAILABLE"
    # отсутствие view тоже легально: причина та же
    transition2 = manager.apply(signal, h.make_verdict(signal), None)
    assert transition2.data_unavailable_reason == "PRICE_UNAVAILABLE"


def test_C17_price_precision_mismatch(vpm_env):
    """C-17 (PD-7): некорректная precision — цена не кратна tick_size /
    длиннее price_precision → PRICE_PRECISION_MISMATCH; VPM НЕ
    округляет (ROUNDING_POLICY=NONE)."""
    manager, signal, rid = _prepared(vpm_env, tick_size=0.5)
    bad = make_exec_price(signal, price=100.333)
    transition = manager.apply(signal, h.make_verdict(signal), bad)
    assert transition.transition_kind == "EXECUTION_PRICE_REJECTED"
    assert transition.data_unavailable_reason == "PRICE_PRECISION_MISMATCH"
    # кратная цена проходит
    good = make_exec_price(signal, price=100.5)
    assert manager.apply(signal, h.make_verdict(signal),
                         good).transition_kind == "OPENED"


def test_C18_price_precision_decimals(vpm_env):
    """C-18: price_precision — десятичные знаки длиннее порога → отказ;
    без округления."""
    signal = _entry_signal(vpm_env)
    policy = h.make_policy(price_precision=1)
    identity = h.make_slot_identity()
    manager = vp.VirtualPositionManager(policy=policy,
                                        slots={vpm_env.rid: identity})
    import h6_test_fixtures as h6f
    import h71_test_fixtures as h71f
    step = h71f.interpret(vpm_env.entry_env, h6f.make_bar_event(
        "evt_c18", sequence_number=1), state_version_after=2)
    signal = step.signal
    manager.advance(vpm_env.rid, 1, 2)
    bad = make_exec_price(signal, price=100.555)
    transition = manager.apply(signal, h.make_verdict(signal), bad)
    assert transition.data_unavailable_reason == "PRICE_PRECISION_MISMATCH"


def test_C19_incompatible_units_policy_blocked_at_construction():
    """C-19 (PD-12): units_policy — явные метки; пустая метка →
    ConfigError (автоконвертация валют отсутствует; арифметика
    безразмерная)."""
    import hashlib
    from validators.canonical import canonical_sha256
    base = h.make_policy()
    payload = base.as_dict()
    payload["units_policy"]["quantity_unit"] = ""
    del payload["position_config_sha256"]
    with pytest.raises(vp.PositionConfigError):
        vp.PositionOperationPolicy(
            position_policy_version=payload["position_policy_version"],
            direction_policy=vp.DirectionPolicy(**payload["direction_policy"]),
            quantity_policy=vp.QuantityPolicy(**payload["quantity_policy"]),
            price_policy=vp.PricePolicy(**payload["price_policy"]),
            precision_policy=vp.PrecisionPolicy(**payload["precision_policy"]),
            fees_policy=vp.FeesPolicy(**payload["fees_policy"]),
            units_policy=vp.UnitsPolicy(**payload["units_policy"]),
            open_position_policy=vp.OpenPositionPolicy(
                **payload["open_position_policy"]),
            reset_clearing_policy=vp.ResetClearingPolicy(
                **payload["reset_clearing_policy"]),
            valuation_policy=vp.ValuationPolicy(**payload["valuation_policy"]),
            period_policy=vp.PeriodPolicy(**payload["period_policy"]),
            position_config_sha256=canonical_sha256({
                key: value for key, value in payload.items()}))


def test_C20_price_diag_does_not_occupy_state_slot(vpm_env):
    """C-20: диагностический отказ цены НЕ занимает state-registry и
    НЕ двигает applied (PD-15/PD-17; CORRECTION-2); повтор разрешён."""
    manager, signal, rid = _prepared(vpm_env)
    before_applied = manager.applied_watermark(rid)
    bad = make_exec_price(signal, price=100.0, source="rogue")
    manager.apply(signal, h.make_verdict(signal), bad)
    assert manager.applied_watermark(rid) == before_applied
    assert not manager.is_applied(rid, signal.decision_sha256)


# --- хелперы -----------------------------------------------------------------


def _prepared(vpm_env, **policy_kwargs):
    """Менеджер с подтверждённым bootstrap-событием (advance-first)."""
    import h6_test_fixtures as h6f
    import h71_test_fixtures as h71f
    rid = vpm_env.rid
    if policy_kwargs:
        policy = h.make_policy(**policy_kwargs)
        identity = h.make_slot_identity()
        manager = vp.VirtualPositionManager(policy=policy,
                                            slots={rid: identity})
    else:
        manager = vpm_env.manager
    step = h71f.interpret(vpm_env.entry_env, h6f.make_bar_event(
        "evt_c_prep", sequence_number=1), state_version_after=2)
    signal = step.signal
    manager.advance(rid, signal.stream_epoch, signal.state_version_after)
    return manager, signal, rid
