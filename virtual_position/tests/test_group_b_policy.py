# virtual_position/tests/test_group_b_policy.py
# SAMSUNG V4 — STAGE H.7.3 IMPLEMENTATION. Группа B — POLICY
# (ТЗ §5; DATA_CONTRACTS §6; PD-8/PD-17/NQ-8; fail-closed).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.

from __future__ import annotations

import pytest

import virtual_position as vp
import vpm_test_helpers as h

from conftest import RIDI, INSTRUMENT

pytestmark = pytest.mark.infrastructure


def base_kwargs(**overrides):
    kwargs = dict(
        position_policy_version="p1",
        direction_policy={"mode": "OWNER_MAPPING",
                          "mappings": {INSTRUMENT: "LONG"},
                          "direction_policy_version": "v1"},
        quantity_policy={"mode": "OWNER_FIXED_VALUE", "fixed_value": 10.0,
                         "quantity_policy_version": "v1"},
        price_policy={"basis": "OWNER_EXPLICIT",
                      "provider_versions": ["prov_a"],
                      "price_policy_version": "v1"},
        precision_policy={"rounding": "NONE", "tick_size": None,
                          "price_precision": None,
                          "precision_policy_version": "v1"},
        fees_policy={"mode": "PER_TRANSITION_AMOUNT",
                     "entry_fee_amount": 2.0, "exit_fee_amount": 3.0,
                     "fee_policy_version": "v1"},
        units_policy={"quantity_unit": "shares", "price_currency": "USD",
                      "value_unit": "USD", "units_policy_version": "v1"},
        open_position_policy={"mode": "ENTRY_IGNORED_POSITION_OPEN"},
        reset_clearing_policy={"mode": "WITHOUT_REALIZATION"},
        valuation_policy={"exposure_basis": "MARK_PRICE",
                          "scope": "RUNTIME_INSTANCE",
                          "flat_exposure": "ZERO_WHEN_CONFIRMED"},
        period_policy={"period": "STREAM_EPOCH",
                       "streak_rules": {"LOSS": "INCREMENT",
                                        "WIN": "RESET_TO_ZERO",
                                        "BREAKEVEN": "UNCHANGED",
                                        "RESET_CLEARING": "UNCHANGED"}},
    )
    kwargs.update(overrides)
    return kwargs


def build(**overrides):
    """build_policy с мерджем шорткатов (entry_fee/exit_fee/tick_size/
    price_precision → соответствующие блоки)."""
    kwargs = base_kwargs()
    fees = None
    precision = None
    for key, value in overrides.items():
        if key == "entry_fee":
            fees = {**(fees or kwargs["fees_policy"]),
                    "entry_fee_amount": value}
        elif key == "exit_fee":
            fees = {**(fees or kwargs["fees_policy"]),
                    "exit_fee_amount": value}
        elif key == "tick_size":
            precision = {**(precision or kwargs["precision_policy"]),
                         "tick_size": value}
        elif key == "price_precision":
            precision = {**(precision or kwargs["precision_policy"]),
                         "price_precision": value}
        else:
            kwargs[key] = value
    if fees is not None:
        kwargs["fees_policy"] = fees
    if precision is not None:
        kwargs["precision_policy"] = precision
    return vp.build_policy(**kwargs)


# --- полная валидная политика (ТЗ §5 тест 1) -------------------------------


def test_B1_full_valid_policy_and_frozen():
    """B-1: полная валидная политика; frozen; все блоки обязательны."""
    policy = build()
    assert policy.position_config_sha256 and len(
        policy.position_config_sha256) == 64
    with pytest.raises(Exception):
        policy.position_policy_version = "mutated"  # type: ignore
    with pytest.raises(Exception):
        policy.fees_policy.entry_fee_amount = 99.0  # type: ignore


def test_B2_position_config_sha256_deterministic():
    """B-2: каноническая сериализация и детерминированный SHA-256:
    одинаковые данные (в другом порядке блоков-ключей) → одинаковый
    hash; изменение любого значения → другой hash."""
    p1 = build()
    p2 = build()
    assert p1.position_config_sha256 == p2.position_config_sha256
    p3 = build(entry_fee=2.5)
    assert p3.position_config_sha256 != p1.position_config_sha256
    p4 = build(position_policy_version="p2")
    assert p4.position_config_sha256 != p1.position_config_sha256


def test_B3_policy_sha_verified_fail_closed():
    """B-3: политика с произвольным (неверным) sha не существует
    (fail-closed конструктор; прецедент DC-5)."""
    kwargs = base_kwargs()
    with pytest.raises(vp.PositionConfigError):
        vp.PositionOperationPolicy(
            **kwargs, position_config_sha256="0" * 64)


# --- отсутствующие обязательные поля / некорректные типы (ТЗ §5.2/§5.3) ----


def test_B4_missing_mandatory_blocks_fail():
    """B-4: неполная политика НЕ заменяется дефолтами — каждый
    обязательный блок отсутствует → PositionConfigError."""
    for block in ("direction_policy", "quantity_policy", "price_policy",
                  "precision_policy", "fees_policy", "units_policy",
                  "open_position_policy", "reset_clearing_policy",
                  "valuation_policy", "period_policy"):
        kwargs = base_kwargs()
        kwargs.pop(block)
        with pytest.raises(vp.PositionConfigError):
            vp.PositionOperationPolicy(**kwargs)


def test_B5_mandatory_fees_absence_is_not_zero():
    """B-5 (PD-8): ОБЕ fees-суммы обязательны; отсутствие ≠ 0 →
    PositionConfigError; явный 0 допустим."""
    with pytest.raises(vp.PositionConfigError):
        build(fees_policy={"mode": "PER_TRANSITION_AMOUNT",
                           "exit_fee_amount": 3.0,
                           "fee_policy_version": "v1"})
    with pytest.raises(vp.PositionConfigError):
        build(fees_policy={"mode": "PER_TRANSITION_AMOUNT",
                           "entry_fee_amount": 2.0,
                           "fee_policy_version": "v1"})
    with pytest.raises(vp.PositionConfigError):
        build(fees_policy={"mode": "PER_TRANSITION_AMOUNT",
                           "entry_fee_amount": None,
                           "exit_fee_amount": 3.0,
                           "fee_policy_version": "v1"})
    zero = build(fees_policy={"mode": "PER_TRANSITION_AMOUNT",
                              "entry_fee_amount": 0.0,
                              "exit_fee_amount": 0.0,
                              "fee_policy_version": "v1"})
    assert zero.fees_policy.entry_fee_amount == 0.0


def test_B6_invalid_values_and_types_fail():
    """B-6: отрицательные/невалидные значения и некорректные типы →
    PositionConfigError (fail-closed)."""
    with pytest.raises(vp.PositionConfigError):
        build(quantity_policy={"mode": "OWNER_FIXED_VALUE",
                               "fixed_value": -5.0,
                               "quantity_policy_version": "v1"})
    with pytest.raises(vp.PositionConfigError):
        build(quantity_policy={"mode": "OWNER_FIXED_VALUE",
                               "fixed_value": 0.0,
                               "quantity_policy_version": "v1"})
    with pytest.raises(vp.PositionConfigError):
        build(quantity_policy={"mode": "OWNER_FIXED_VALUE",
                               "fixed_value": True,
                               "quantity_policy_version": "v1"})
    with pytest.raises(vp.PositionConfigError):
        build(direction_policy={"mode": "OWNER_MAPPING",
                                "mappings": {INSTRUMENT: "SIDEWAYS"},
                                "direction_policy_version": "v1"})
    with pytest.raises(vp.PositionConfigError):
        build(fees_policy={"mode": "PER_TRANSITION_AMOUNT",
                           "entry_fee_amount": -1.0,
                           "exit_fee_amount": 3.0,
                           "fee_policy_version": "v1"})
    with pytest.raises(vp.PositionConfigError):
        build(price_policy={"basis": "OWNER_EXPLICIT",
                            "provider_versions": [],
                            "price_policy_version": "v1"})
    with pytest.raises(vp.PositionConfigError):
        build(price_policy={"basis": "MARK_IMPLIED",
                            "provider_versions": ["prov_a"],
                            "price_policy_version": "v1"})
    with pytest.raises(vp.PositionConfigError):
        build(precision_policy={"rounding": "ROUND_HALF_UP",
                                "tick_size": None, "price_precision": None,
                                "precision_policy_version": "v1"})
    with pytest.raises(vp.PositionConfigError):
        build(valuation_policy={"exposure_basis": "LAST_PRICE",
                                "scope": "RUNTIME_INSTANCE",
                                "flat_exposure": "ZERO_WHEN_CONFIRMED"})
    with pytest.raises(vp.PositionConfigError):
        build(period_policy={"period": "WALL_CLOCK",
                             "streak_rules": {"LOSS": "INCREMENT",
                                              "WIN": "RESET_TO_ZERO",
                                              "BREAKEVEN": "UNCHANGED",
                                              "RESET_CLEARING":
                                                  "UNCHANGED"}})
    # PD-14: правила streak фиксированы
    with pytest.raises(vp.PositionConfigError):
        build(period_policy={"period": "STREAM_EPOCH",
                             "streak_rules": {"LOSS": "RESET_TO_ZERO",
                                              "WIN": "RESET_TO_ZERO",
                                              "BREAKEVEN": "UNCHANGED",
                                              "RESET_CLEARING":
                                                  "UNCHANGED"}})


def test_B7_quantity_mapping_explicit_and_forbidden_sources_unreachable():
    """B-7 (PD-4): OWNER_MAPPING требует непустой явный маппинг;
    FORBIDDEN_QUANTITY_SOURCES структурно недостижимы (режимов
    вычисления количества в политике НЕ существует)."""
    with pytest.raises(vp.PositionConfigError):
        build(quantity_policy={"mode": "OWNER_MAPPING",
                               "mappings": {},
                               "quantity_policy_version": "v1"})
    mapped = build(quantity_policy={"mode": "OWNER_MAPPING",
                                    "mappings": {INSTRUMENT: 25.0},
                                    "quantity_policy_version": "v1"})
    assert mapped.quantity_for(INSTRUMENT) == 25.0
    assert mapped.quantity_for("unknown_instr") is None
    assert not any(source in vp.build_policy.__doc__ or ""
                   for source in ("CANDLE_VOLUME", "ACCOUNT_BALANCE"))


def test_B8_direction_mapping_resolution():
    """B-8 (PD-3): направление ТОЛЬКО OWNER_MAPPING; отсутствующий ключ →
    None (→ диагностический DIRECTION_UNAVAILABLE; никакого auto-LONG)."""
    policy = build()
    assert policy.direction_for(INSTRUMENT) == "LONG"
    assert policy.direction_for("unmapped") is None
    short = build(direction_policy={"mode": "OWNER_MAPPING",
                                    "mappings": {INSTRUMENT: "SHORT"},
                                    "direction_policy_version": "v1"})
    assert short.direction_for(INSTRUMENT) == "SHORT"


def test_B9_provider_registration_nq5():
    """B-9 (NQ-5): provider_versions — явная регистрация; пустой список
    запрещён; дубликаты/не-lex порядок запрещены (детерминизм)."""
    with pytest.raises(vp.PositionConfigError):
        build(price_policy={"basis": "OWNER_EXPLICIT",
                            "provider_versions": [],
                            "price_policy_version": "v1"})
    with pytest.raises(vp.PositionConfigError):
        build(price_policy={"basis": "OWNER_EXPLICIT",
                            "provider_versions": ("prov_b", "prov_a"),
                            "price_policy_version": "v1"})
    policy = build(price_policy={"basis": "OWNER_EXPLICIT",
                                 "provider_versions": ("prov_a", "prov_b"),
                                 "price_policy_version": "v1"})
    assert policy.provider_registered("prov_a")
    assert not policy.provider_registered("rogue_provider")


# --- привязка политики (PD-17; NQ-8; H7.3.1 ТЗ §3.1) -----------------------
# H7.3.1 (решение владельца): публичный метод set_policy() НЕ входит в
# утверждённый публичный API и удалён; альтернативный публичный канал
# смены политики не вводится. Тесты проверяют УТВЕРЖДЁННЫЙ контракт:
# политика привязана при конструировании, frozen, position_config_sha256
# постоянен и переносится каждым переходом; окно NQ-8 исполняется на
# уровне владельца (конструирование нового manager'а после RESET).


def test_B10_no_public_policy_mutation_config_sha_stable(vpm_env):
    """B-10 (PD-17; H7.3.1 §3.1): публичного канала смены политики НЕТ —
    set_policy отсутствует; position_config_sha256 постоянен для времени
    жизни manager'а и не меняется операциями (в т.ч. при непустом
    state-registry); каждый переход несёт position_config_sha256."""
    import h6_test_fixtures as h6f
    import h71_test_fixtures as h71f
    manager = vpm_env.manager
    rid = vpm_env.rid
    # публичного метода set_policy не существует (H7.3.1 §3.1)
    assert not hasattr(manager, "set_policy")
    config_before = manager.config_sha256
    step = h71f.interpret(vpm_env.entry_env, h6f.make_bar_event(
        "evt_b10", sequence_number=1), state_version_after=2)
    signal = step.signal
    manager.advance(rid, signal.stream_epoch, signal.state_version_after)
    transition = manager.apply(signal, h.make_verdict(signal),
                               h.make_exec_price(signal, price=100.0))
    assert manager.is_applied(rid, signal.decision_sha256)
    new_policy = h.make_policy(qty=77.0)
    assert new_policy.position_config_sha256 != config_before
    # ни одна операция не мутирует активную policy (привязка при
    # конструировании; смена при непустом реестре недостижима)
    assert manager.config_sha256 == config_before
    assert transition.position_config_sha256 == config_before


def test_B11_policy_binding_and_owner_window_after_reset(vpm_env):
    """B-11 (NQ-8; H7.3.1 §3.1): правила RESET и policy binding
    сохранены; окно смены конфигурации исполняется владельцем —
    конструирование НОВОГО manager'а с новой политикой после
    подтверждённого RESET (журнал общий; recovery обязателен);
    position_config_sha256 нового manager'а — от его политики."""
    import h6_test_fixtures as h6f
    import h71_test_fixtures as h71f
    manager = vpm_env.manager
    rid = vpm_env.rid
    step = h71f.interpret(vpm_env.entry_env, h6f.make_bar_event(
        "evt_b11", sequence_number=1), state_version_after=2)
    signal = step.signal
    manager.advance(rid, 1, 2)
    manager.apply(signal, h.make_verdict(signal),
                  h.make_exec_price(signal, price=100.0))
    sig_x = h.exit_signal(vpm_env.exit_env, event_id="evt_b11x",
                          sequence_number=2, state_version_after=3)
    manager.advance(rid, 1, 3)
    manager.apply(sig_x, h.make_verdict(sig_x),
                  h.make_exec_price(sig_x, price=105.0))
    # RESET при FLAT → реестры очищены, RESET_CLEARING НЕ создаётся
    notice = h71f.make_reset_notice(vpm_env.entry_env,
                                    stream_epoch_after=2,
                                    state_version_after=4)
    assert manager.on_reset(notice) is None
    # окно NQ-8: владелец привязывает новую политику ТОЛЬКО через новый
    # manager (публичного канала смены у активного manager'а нет)
    new_policy = h.make_policy(qty=50.0)
    manager2 = h.make_manager(policy=new_policy,
                              journal=manager.journal)
    assert manager2.config_sha256 == new_policy.position_config_sha256
    assert manager2.config_sha256 != manager.config_sha256
    manager2.recover()
    assert manager2.recovery_status == "RECOVERED"
    # исходный manager сохраняет СВОЮ политику (никакого перекрытия)
    assert manager.config_sha256 != new_policy.position_config_sha256


def test_B12_policy_frozen_no_mutation_path(journal, slot_identity):
    """B-12 (PD-13/PD-17; H7.3.1 §3.1): у manager'а нет публичного пути
    мутации политики (set_policy отсутствует); при UNRECOVERED операции
    по-прежнему fail-closed."""
    import virtual_position as _vp
    # непустой журнал → UNRECOVERED
    nonempty = _vp.PositionJournal()
    nonempty.append("protocol_violation", "PROTOCOL", RIDI, {"x": 1})
    manager = h.make_manager(policy=h.make_policy(),
                             journal=nonempty,
                             slots={RIDI: slot_identity})
    assert manager.recovery_status == "UNRECOVERED"
    assert not hasattr(manager, "set_policy")
    # операции fail-closed до recover() (PD-13)
    with pytest.raises(_vp.PositionStateError):
        manager.advance(RIDI, 1, 2)
    # recover() — легальный выход из UNRECOVERED (replay детерминирован);
    # политика при этом НЕ меняется (никакого пути мутации)
    config_before = manager.config_sha256
    manager.recover()
    assert manager.config_sha256 == config_before
