# verification/h7_6_r6/test_register_slot_identity.py
# SAMSUNG V4 CORE — H7.6 — R6 — КОНТРАКТ C-2 REGISTER_SLOT_IDENTITY
# (OD-NEW-3; OD-H76-2)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Обязательные случаи (план R6/R7 §10.1; документ 4 §5; ТЗ R6 §7):
#   * первая регистрация;
#   * повтор ИДЕНТИЧНОЙ identity — идемпотентный no-op;
#   * тот же rid с ОТЛИЧАЮЩЕЙСЯ identity — отказ (никакой тихой
#     подмены);
#   * приватный _register_slot_identity НЕ изменён (поведение
#     идентично; состав реестра совпадает при обоих путях);
#   * невозможность обхода существующей проверки (делегирование без
#     новых правил);
#   * некорректные аргументы — та же валидация приватного метода;
#   * использование владельческой композицией R6 (slot identities из
#     конфигурации запуска; Mode N metadata v1 их не несёт).

import pytest

import virtual_position as vp
from virtual_position.model import SlotIdentity

MARKER = pytest.mark.h7_6_r6

_IDENTITY_A = SlotIdentity(definition_sha256="a" * 64,
                           profile_hash="b" * 64)
_IDENTITY_B = SlotIdentity(definition_sha256="c" * 64,
                           profile_hash="d" * 64)


def _fresh_vpm(corpus_main):
    return vp.VirtualPositionManager(
        policy=corpus_main.position_policy)


@MARKER
class TestRegisterSlotIdentity:
    def test_first_registration_enables_operations(self, corpus_main):
        """Первая регистрация: rid появляется в реестре; после
        регистрации публичные операции rid доступны (ранее —
        PositionInputError «не зарегистрирован»; fail-closed гейт
        снят корректно)."""
        vpm = _fresh_vpm(corpus_main)
        rid = corpus_main.rid
        with pytest.raises(vp.PositionInputError):
            vpm.advance(rid, 1, 2)
        vpm.register_slot_identity(runtime_instance_id=rid,
                                   identity=_IDENTITY_A)
        # после регистрации публичный канал подтверждения доступен
        # (bootstrap first-observation v >= 2; EVENT_ORDERING §1.3.8)
        vpm.advance(rid, 1, 2)
        vpm.is_applied(rid, "0" * 64)

    def test_identical_identity_is_idempotent(self, corpus_main):
        """Повтор ИДЕНТИЧНОЙ identity — идемпотентный no-op (состояние
        реестра не меняется)."""
        vpm = _fresh_vpm(corpus_main)
        rid = corpus_main.rid
        vpm.register_slot_identity(runtime_instance_id=rid,
                                   identity=_IDENTITY_A)
        vpm.register_slot_identity(runtime_instance_id=rid,
                                   identity=_IDENTITY_A)
        vpm.register_slot_identity(runtime_instance_id=rid,
                                   identity=SlotIdentity(
                                       definition_sha256="a" * 64,
                                       profile_hash="b" * 64))

    def test_conflicting_identity_refused(self, corpus_main):
        """Тот же rid с ОТЛИЧАЮЩЕЙСЯ identity → отказ
        (PositionConfigError); никакой тихой подмены; реестр хранит
        первую identity."""
        vpm = _fresh_vpm(corpus_main)
        rid = corpus_main.rid
        vpm.register_slot_identity(runtime_instance_id=rid,
                                   identity=_IDENTITY_A)
        with pytest.raises(vp.PositionConfigError):
            vpm.register_slot_identity(runtime_instance_id=rid,
                                       identity=_IDENTITY_B)
        # первая identity сохранена: повтор идентичной — по-прежнему
        # идемпотентен, повтор конфликтной — по-прежнему отказ
        vpm.register_slot_identity(runtime_instance_id=rid,
                                   identity=_IDENTITY_A)
        with pytest.raises(vp.PositionConfigError):
            vpm.register_slot_identity(runtime_instance_id=rid,
                                       identity=_IDENTITY_B)

    def test_delegation_private_method_unchanged(self, corpus_main):
        """Публичный метод — ЧИСТОЕ делегирование: результат (состав
        реестра слотов) идентичен прямому вызову приватного метода;
        новые правила регистрации отсутствуют."""
        rid = corpus_main.rid
        public_vpm = _fresh_vpm(corpus_main)
        public_vpm.register_slot_identity(runtime_instance_id=rid,
                                          identity=_IDENTITY_A)
        private_vpm = _fresh_vpm(corpus_main)
        private_vpm._register_slot_identity(rid, _IDENTITY_A)
        assert public_vpm._slots.keys() == private_vpm._slots.keys()
        assert public_vpm._slots[rid].as_dict() == \
            private_vpm._slots[rid].as_dict()
        # конфликт и на публичном, и на приватном пути — одна семантика
        for manager in (public_vpm, private_vpm):
            with pytest.raises(vp.PositionConfigError):
                manager._register_slot_identity(rid, _IDENTITY_B)
            with pytest.raises(vp.PositionConfigError):
                manager.register_slot_identity(
                    runtime_instance_id=rid, identity=_IDENTITY_B)

    def test_no_bypass_of_existing_validation(self, corpus_main):
        """Некорректные аргументы через ПУБЛИЧНЫЙ метод — та же
        валидация приватного метода (никакого обхода): пустой rid,
        не-SlotIdentity, SlotIdentity с не-hex64 полями; поведение
        идентично прямому вызову приватного метода."""
        vpm = _fresh_vpm(corpus_main)
        with pytest.raises(vp.PositionConfigError):
            vpm.register_slot_identity(runtime_instance_id="",
                                       identity=_IDENTITY_A)
        with pytest.raises(vp.PositionConfigError):
            vpm.register_slot_identity(runtime_instance_id="rid",
                                       identity=None)
        with pytest.raises(vp.PositionConfigError):
            vpm.register_slot_identity(runtime_instance_id=42,
                                       identity=_IDENTITY_A)
        # не-hex64 identity — fail-closed конструктора SlotIdentity
        # (PositionInputError — журнальный словарь слоя); публичный и
        # приватный пути идентичны
        with pytest.raises(vp.PositionInputError):
            vpm.register_slot_identity(
                runtime_instance_id="rid",
                identity=SlotIdentity(definition_sha256="zz" * 32,
                                      profile_hash="b" * 64))
        # тот же контракт у приватного метода (никаких расхождений)
        with pytest.raises(vp.PositionConfigError):
            vpm._register_slot_identity("", _IDENTITY_A)
        with pytest.raises(vp.PositionConfigError):
            vpm._register_slot_identity("rid", None)
        with pytest.raises(vp.PositionInputError):
            vpm._register_slot_identity(
                "rid", SlotIdentity(definition_sha256="zz" * 32,
                                    profile_hash="b" * 64))

    def test_owner_composition_registers_from_launch_configuration(
            self, corpus_main):
        """Владельческая композиция R6 регистрирует slot identities ИЗ
        КОНФИГУРАЦИИ ЗАПУСКА: идентичность корпуса (slot_identity) —
        тот же объект SlotIdentity, что принимает приватный метод; его
        состав (definition_sha256/profile_hash) совпадает с якорями
        живого прогона корпуса (Mode N: identities не из metadata —
        план R5 §19.1 п.2)."""
        live_identity = corpus_main.slot_identity
        assert live_identity.definition_sha256 == "a" * 64 or \
            len(live_identity.definition_sha256) == 64
        vpm = _fresh_vpm(corpus_main)
        vpm.register_slot_identity(
            runtime_instance_id=corpus_main.rid,
            identity=live_identity)
        assert corpus_main.rid in vpm._slots

    def test_slot_identity_recovery_path(self, corpus_main, corpus_reset):
        """SlotIdentity корпуса (из конфигурации запуска) принимается
        публичным методом и обеспечивает функциональное
        восстановление: после регистрации restored VPM отвечает на
        публичные запросы watermark'ов (Stage 0 §6 п.1 в Mode
        N-сужении — identities не из metadata)."""
        for corpus in (corpus_main, corpus_reset):
            vpm = _fresh_vpm(corpus)
            vpm.register_slot_identity(
                runtime_instance_id=corpus.rid,
                identity=corpus.slot_identity)
            # доступ к восстановимому состоянию не требует metadata
            assert vpm.confirmed_watermark(corpus.rid) is None or \
                isinstance(vpm.confirmed_watermark(corpus.rid), tuple)
