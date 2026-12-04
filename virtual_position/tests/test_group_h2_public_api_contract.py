# virtual_position/tests/test_group_h2_public_api_contract.py
# SAMSUNG V4 — STAGE H7.3.1 CORRECTIVE PATCH. Группа H2 — ПУБЛИЧНЫЙ API
# (ТЗ H7.3.1 §3/§6): публичная поверхность VirtualPositionManager РОВНО
# по утверждённому PUBLIC_API_AND_DEPENDENCIES §3:
#   * НЕТ публичного метода set_policy() (H7.3.1 §3.1);
#   * НЕТ публичного параметра конструктора slots (H7.3.1 §3.2);
#   * ВСЕ обязательные публичные методы/свойства сохранены с нормативными
#     сигнатурами;
#   * slot-identity — ВНУТРЕННИЙ механизм _register_slot_identity
#     (внутренняя деталь реализации); runtime instance isolation и
#     position ownership сохранены (fail-closed на незарегистрированный
#     rid).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.

from __future__ import annotations

import inspect

import pytest

import virtual_position as vp
import vpm_test_helpers as h

pytestmark = pytest.mark.infrastructure

# Нормативный публичный API (PUBLIC_API_AND_DEPENDENCIES §3, H.7.3.4.2)
NORMATIVE_METHODS = {
    "advance": "(runtime_instance_id: str, stream_epoch: int, state_version: int) -> None",
    "apply": None,     # сигнатура сверяется отдельно (см. H2_3)
    "on_reset": None,
    "recover": "() -> None",
    "is_applied": None,
    "transition_for": None,
    "epoch_floor": None,
    "reset_version_anchor": None,
    "confirmed_watermark": None,
    "applied_watermark": None,
    "position_view": None,
    "portfolio_view": None,
    "state_snapshot": None,
}
NORMATIVE_PROPERTIES = ("journal", "config_sha256", "recovery_status")


def test_H2_1_no_set_policy_in_public_api():
    """H2-1 (ТЗ §6): отсутствие set_policy() в публичном API — метод не
    существует; ни один публичный атрибут не содержит канал смены
    политики (H7.3.1 §3.1)."""
    assert not hasattr(vp.VirtualPositionManager, "set_policy")
    manager = h.make_manager(policy=h.make_policy())
    public = [name for name in dir(manager) if not name.startswith("_")]
    assert "set_policy" not in public
    # никакой замены с аналогичной функциональностью (никакого нового
    # публичного метода смены/замены политики)
    for name in public:
        lowered = name.lower()
        assert "set_policy" not in lowered
        assert "replace_policy" not in lowered
        assert "change_policy" not in lowered
        assert "switch_policy" not in lowered
    # в __all__ пакета set_policy отсутствует
    assert "set_policy" not in vp.__all__


def test_H2_2_no_slots_in_constructor_signature():
    """H2-2 (ТЗ §6): отсутствие slots в публичной сигнатуре конструктора;
    сигнатура РОВНО (policy; journal=None) — keyword-only (H7.3.1 §3.2);
    альтернативный публичный параметр слотов не введён."""
    signature = inspect.signature(vp.VirtualPositionManager.__init__)
    parameters = dict(signature.parameters)
    assert set(parameters) == {"self", "policy", "journal"}
    assert "slots" not in parameters
    # ключевые слова только (прецедент [ФАКТ] PUBLIC_API §3)
    for name in ("policy", "journal"):
        assert parameters[name].kind == \
            inspect.Parameter.KEYWORD_ONLY, name
    assert parameters["journal"].default is None
    assert parameters["policy"].default is inspect.Parameter.empty
    # попытка передачи slots → TypeError (параметра не существует)
    with pytest.raises(TypeError):
        vp.VirtualPositionManager(policy=h.make_policy(), slots={})


def test_H2_3_all_mandatory_public_methods_preserved(slot_identity):
    """H2-3 (ТЗ §6): все обязательные публичные методы и свойства
    сохранены (PUBLIC_API §3); сигнатуры advance/recover/конструктор —
    нормативные; поведение точечного контракта не изменено."""
    manager_cls = vp.VirtualPositionManager
    for name in NORMATIVE_METHODS:
        assert callable(getattr(manager_cls, name)), name
    for name in NORMATIVE_PROPERTIES:
        assert isinstance(getattr(manager_cls, name), property), name
    manager = h.make_manager(policy=h.make_policy(),
                             slots={"rti_h2": slot_identity})
    # точечные сигнатуры (нормативные; без slots/processing-расширений)
    advance_sig = inspect.signature(manager.advance)
    advance_params = list(advance_sig.parameters.values())
    assert [p.name for p in advance_params] == [
        "runtime_instance_id", "stream_epoch", "state_version"]
    assert all(p.kind == inspect.Parameter.POSITIONAL_OR_KEYWORD
               for p in advance_params)
    assert len(advance_params) == 3
    recover_sig = inspect.signature(manager.recover)
    assert list(recover_sig.parameters) == []
    init_params = dict(
        inspect.signature(manager_cls.__init__).parameters)
    assert set(init_params) == {"self", "policy", "journal"}
    # обязательный контракт работает на утверждённой поверхности
    manager.advance("rti_h2", 1, 2)
    assert manager.confirmed_watermark("rti_h2") == (1, 2)
    assert manager.recovery_status == "RECOVERED_EMPTY"
    assert manager.config_sha256 == \
        manager.config_sha256  # property стабильна
    assert manager.journal.count() == 1  # advance_confirmation


def test_H2_4_slot_identity_internal_mechanism():
    """H2-4 (ТЗ §3.2): настройка слотов — внутренняя деталь реализации:
    _register_slot_identity работает (включая идемпотентный повтор),
    но не является публичным API (префикс '_'; отсутствует в dir()-публик
    как метод контракта; повтор с ОТЛИЧАЮЩЕЙСЯ identity →
    PositionConfigError — никакой тихой подмены)."""
    manager = h.make_manager(policy=h.make_policy())
    identity = h.make_slot_identity()
    manager._register_slot_identity("rti_h2_4", identity)
    manager._register_slot_identity("rti_h2_4", identity)  # no-op
    assert manager._slots["rti_h2_4"].as_dict() == identity.as_dict()
    different = h.make_slot_identity(tag="other-definition")
    with pytest.raises(vp.PositionConfigError):
        manager._register_slot_identity("rti_h2_4", different)
    assert manager._slots["rti_h2_4"].as_dict() == identity.as_dict()
    # внутренний механизм НЕ попадает в публичную поверхность
    assert "_register_slot_identity" not in vp.__all__
    with pytest.raises(vp.PositionConfigError):
        manager._register_slot_identity("", identity)
    with pytest.raises(vp.PositionConfigError):
        manager._register_slot_identity("rti_h2_4", object())


def test_H2_5_runtime_instance_isolation_preserved():
    """H2-5 (ТЗ §3.2): обязательные ограничения runtime instance
    isolation и position ownership сохранены — незарегистрированный rid
    → PositionInputError (fail-closed; никакого вывода identity из
    данных); watermark'и/реестры per-rid."""
    manager = h.make_manager(policy=h.make_policy())
    identity = h.make_slot_identity()
    manager._register_slot_identity("rti_known", identity)
    with pytest.raises(vp.PositionInputError):
        manager.advance("rti_unknown", 1, 2)
    with pytest.raises(vp.PositionInputError):
        manager.portfolio_view("rti_unknown")
    # изоляция: подтверждение известного rid не создаёт состояния чужого
    manager.advance("rti_known", 1, 2)
    assert manager.confirmed_watermark("rti_unknown") is None


def test_H2_6_package_exports_stable():
    """H2-6: экспорты пакета стабильны (объекты контрактов и словари на
    месте; закрытый словарь журнала содержит advance_confirmation по
    решению владельца H7.3.1 §2.2)."""
    for name in ("VirtualPositionManager", "VirtualPosition",
                 "PositionTransition", "PositionOperationPolicy",
                 "PositionJournal", "SlotIdentity", "ExecutionPrice",
                 "ReferencePrice", "MarketDataView",
                 "POSITION_JOURNAL_KINDS"):
        assert name in vp.__all__, name
    assert "advance_confirmation" in vp.POSITION_JOURNAL_KINDS
    assert vp.POSITION_JOURNAL_KINDS.count("advance_confirmation") == 1
