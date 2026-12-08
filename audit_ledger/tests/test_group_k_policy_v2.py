# audit_ledger/tests/test_group_k_policy_v2.py
# SAMSUNG V4 — H7.4/H7.5 INTEGRATION — STAGE 2 — ГРУППА K: POLICY V2
# (EI-2/EI-10; OI-4 = "ap_v2_execution"; ТЗ Stage 2 §2–§6;
# IMPLEMENTATION_SPECIFICATION §2 Stage 2, §5, §5.7, §8 стр.10).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY /
# READ_ONLY / RESEARCH_ONLY / VIRTUAL_EXECUTION_ONLY.
#
# ПРАВИЛА ТЗ Stage 2:
#   * H7.5 НЕ изменяется (virtual_execution — ТОЛЬКО чтение через
#     публичные API; verbatim-записи — ТОЛЬКО из реальных прогонов
#     движка H7.5, механизм фикстуры — РОВНО тот же, что в Stage 1:
#     переиспользование h75_real_records из test_group_j_execution_
#     schema.py без изменения файла Stage 1);
#   * v1-семантика сохраняется ДОСЛОВНО: для ЛЮБОЙ метки, кроме
#     РОВНО "ap_v2_execution", действует прежний v1-гейт с прежним
#     текстом ошибки; verify_layer_record_sha256=False запрещён для
#     ОБОИХ версий; формула audit_config_sha256 и genesis-привязка
#     не изменяются; публичный API не изменяется;
#   * EXECUTION не включается в эксплуатацию: v2-политика допускает
#     слой EXECUTION ТОЛЬКО на НОВОЙ chain (OD-14; genesis-привязка
#     метки; изоляция v1/v2-chain — раздел 6 ТЗ); live trading
#     запрещён (VIRTUAL EXECUTION ONLY).
#
# Покрывает обязательные блоки ТЗ Stage 2 §6 (K1..K14):
#   A   v2 принимает корректную конфигурацию (K1-K3);
#   B   v2 отклоняет неправильные конфигурации (K4-K6);
#   C   v1 остаётся неизменной (K7);
#   D   хеш конфигурации (K8);
#   E   реальное наблюдение EXECUTION — перенесённый гейт Stage 1 /
#       OI-3 на РЕАЛЬНЫХ verbatim-записях H7.5 (K9-K11);
#   F   изоляция старой цепочки / OD-14 (K12-K13);
#   G   запрет EXECUTION под v1 (K14).
# Плюс обязательный минимум §5.7 спецификации №1-№11 (все пункты
# покрыты перечисленными тестами; №10 — полная v1-регрессия audit_ledger/
# tests без правок защищаемых утверждений — выполняется регрессионной
# матрицей §8, см. отчёт Stage 2).

from __future__ import annotations

import pytest

import audit_ledger as al
from audit_ledger import dictionaries as D
from audit_ledger.model import recompute_source_record_sha256
from validators.canonical import canonical_sha256
from validators.immutability import jsonable_copy

from al_test_helpers import make_position_record, make_transition_payload
from conftest import TRANSITION_SHA_C_10

# Реальные verbatim-записи H7.5: фикстура Stage 1 переиспользуется
# КАК ЕСТЬ (test-механизм H7.5; модуль Stage 1 не изменяется — ТЗ §1
# «не удалять и не ослаблять действующие проверки»).
from test_group_j_execution_schema import (  # noqa: E402
    EXECUTION_KINDS,
    h75_real_records,
)

pytestmark = pytest.mark.infrastructure

# hex64-константа (прецедент "0"*64 группы J — проверяется форма hex64)
GENESIS_LIKE = "0" * 64

V2_LABEL = "ap_v2_execution"  # OI-4 — единственная специальная метка v2


# --- фикстуры ---------------------------------------------------------------

@pytest.fixture()
def v2_policy():
    return al.AuditOperationPolicy(
        audit_policy_version=V2_LABEL,
        enabled_layers=D.V2_ENABLED_LAYERS)


@pytest.fixture()
def v2_ledger(run_identity, v2_policy):
    return al.AuditLedger(run_identity=run_identity, policy=v2_policy)


# --- A: v2 принимает корректную конфигурацию ---------------------------------

def test_K1_v2_policy_accepts_canonical_v2_layers(v2_policy):
    """ТЗ §6.A: ap_v2_execution + полный набор V2_ENABLED_LAYERS —
    успешно; итоговый enabled_layers соответствует AUDIT_LAYERS;
    verify_layer_record_sha256=True."""
    assert v2_policy.audit_policy_version == V2_LABEL
    assert v2_policy.enabled_layers == D.AUDIT_LAYERS
    assert v2_policy.enabled_layers == ("DECISION_STREAM", "SIGNAL",
                                        "RISK", "POSITION", "EXECUTION",
                                        "LEDGER")
    assert v2_policy.verify_layer_record_sha256 is True
    # v2-политика конструируется тем же публичным конструктором с той
    # же Mapping-формой (EI-API; §5.2 п.3)
    from_mapping_policy = al.AuditOperationPolicy.from_mapping(
        v2_policy.as_dict())
    assert from_mapping_policy.enabled_layers == D.V2_ENABLED_LAYERS


def test_K2_v2_policy_normalizes_arbitrary_order():
    """ТЗ §6.A: конфигурация с правильным набором в другом порядке
    нормализуется; итоговый enabled_layers соответствует AUDIT_LAYERS;
    нормализация порядка остаётся прежней (model.py:334-338)."""
    reordered = al.AuditOperationPolicy(
        audit_policy_version=V2_LABEL,
        enabled_layers=("LEDGER", "EXECUTION", "POSITION", "RISK",
                        "SIGNAL", "DECISION_STREAM"))
    assert reordered.enabled_layers == D.AUDIT_LAYERS
    assert reordered.enabled_layers == D.V2_ENABLED_LAYERS


def test_K3_v2_constant_canonical_definition_closed():
    """§5.7 №11 + CORRECTION A1: константа V2_ENABLED_LAYERS равна
    (tuple equality) ЯВНОМУ кортежу реальных констант в каноническом
    порядке AUDIT_LAYERS; НЕ является конкатенацией
    V1_ENABLED_LAYERS + (LAYER_EXECUTION,) (та давала бы LEDGER раньше
    EXECUTION); V1_ENABLED_LAYERS не изменён; ратифицированное
    отсутствие новых имён экспорта (EXECUTION_LAYER_CONTRACT §2.5)."""
    assert D.V2_ENABLED_LAYERS == (D.LAYER_DECISION_STREAM,
                                   D.LAYER_SIGNAL,
                                   D.LAYER_RISK,
                                   D.LAYER_POSITION,
                                   D.LAYER_EXECUTION,
                                   D.LAYER_LEDGER)
    assert D.V2_ENABLED_LAYERS == D.AUDIT_LAYERS
    assert D.V2_ENABLED_LAYERS != \
        D.V1_ENABLED_LAYERS + (D.LAYER_EXECUTION,)
    assert set(D.V2_ENABLED_LAYERS) == \
        set(D.V1_ENABLED_LAYERS) | {D.LAYER_EXECUTION}
    # V1-константа не изменена (tuple equality с определением L168-174)
    assert D.V1_ENABLED_LAYERS == ("DECISION_STREAM", "SIGNAL", "RISK",
                                   "POSITION", "LEDGER")
    # AUDIT_LAYERS/SOURCE_LAYERS Stage 1 не изменены
    assert D.AUDIT_LAYERS == ("DECISION_STREAM", "SIGNAL", "RISK",
                              "POSITION", "EXECUTION", "LEDGER")
    assert D.SOURCE_LAYERS == ("DECISION_STREAM", "SIGNAL", "RISK",
                               "POSITION", "EXECUTION")
    # ратифицировано: константа НЕ добавляется в __all__ (доступ через
    # audit_ledger.dictionaries); audit_ledger.__all__ без изменений
    assert "V2_ENABLED_LAYERS" not in D.__all__
    assert "V2_ENABLED_LAYERS" not in al.__all__


# --- B: v2 отклоняет неправильные конфигурации --------------------------------

def test_K4_v2_rejects_missing_layers():
    """ТЗ §6.B: отсутствует EXECUTION / LEDGER / любой другой
    обязательный слой → AuditConfigError (закрытость v2-набора;
    §5.7 №2, №3)."""
    full = set(D.V2_ENABLED_LAYERS)
    for missing in D.V2_ENABLED_LAYERS:
        reduced = tuple(layer for layer in D.AUDIT_LAYERS
                        if layer != missing)
        assert len(reduced) == 5 and set(reduced) == full - {missing}
        with pytest.raises(al.AuditConfigError):
            al.AuditOperationPolicy(audit_policy_version=V2_LABEL,
                                    enabled_layers=reduced)
    # частные случаи ТЗ дословно: без EXECUTION (= РОВНО v1-набор под
    # v2-меткой) и без LEDGER (EXECUTION есть, LEDGER нет)
    with pytest.raises(al.AuditConfigError):
        al.AuditOperationPolicy(
            audit_policy_version=V2_LABEL,
            enabled_layers=("DECISION_STREAM", "SIGNAL", "RISK",
                            "POSITION", "LEDGER"))
    with pytest.raises(al.AuditConfigError):
        al.AuditOperationPolicy(
            audit_policy_version=V2_LABEL,
            enabled_layers=("DECISION_STREAM", "SIGNAL", "RISK",
                            "POSITION", "EXECUTION"))


def test_K5_v2_rejects_unknown_duplicate_wrong_type():
    """ТЗ §6.B: неизвестный слой; дубликат; неправильный тип
    enabled_layers → AuditConfigError (общие валидаторы без изменений;
    §5.7 №4)."""
    with pytest.raises(al.AuditConfigError):
        al.AuditOperationPolicy(
            audit_policy_version=V2_LABEL,
            enabled_layers=D.V2_ENABLED_LAYERS + ("NO_SUCH_LAYER",))
    with pytest.raises(al.AuditConfigError):
        al.AuditOperationPolicy(
            audit_policy_version=V2_LABEL,
            enabled_layers=("DECISION_STREAM", "SIGNAL", "RISK",
                            "POSITION", "EXECUTION", "LEDGER",
                            "SIGNAL"))
    with pytest.raises(al.AuditConfigError):
        al.AuditOperationPolicy(
            audit_policy_version=V2_LABEL,
            enabled_layers=("DECISION_STREAM", "DECISION_STREAM",
                            "SIGNAL", "RISK", "POSITION", "EXECUTION"))
    # неправильный тип: list / str / None / set / int
    for wrong_type in (list(D.V2_ENABLED_LAYERS), "DECISION_STREAM",
                       None, set(D.V2_ENABLED_LAYERS), 7):
        with pytest.raises(al.AuditConfigError):
            al.AuditOperationPolicy(audit_policy_version=V2_LABEL,
                                    enabled_layers=wrong_type)


def test_K6_v2_rejects_verify_false(v2_policy):
    """ТЗ §6.B + неизменный контракт №1/№2: verify_layer_record_sha256
    =False запрещён для ОБОИХ версий; существующая общая проверка
    (model.py:343+) сохранена без изменений."""
    with pytest.raises(al.AuditConfigError):
        al.AuditOperationPolicy(
            audit_policy_version=V2_LABEL,
            enabled_layers=D.V2_ENABLED_LAYERS,
            verify_layer_record_sha256=False)
    assert v2_policy.verify_layer_record_sha256 is True


# --- C: v1 остаётся неизменной -------------------------------------------------

def test_K7_v1_policy_unchanged():
    """ТЗ §6.C: прежняя v1-конфигурация успешно создаётся; v1 с
    EXECUTION отклоняется; v1 с набором v2 отклоняется; произвольная
    непустая метка ≠ ap_v2_execution сохраняет поведение v1; прежнее
    сообщение об ошибке v1 сохранено дословно; verify=False по-прежнему
    запрещён (§5.7 №1, №7)."""
    # прежняя v1-конфигурация — успешно (прецедент conftest policy)
    v1 = al.AuditOperationPolicy(audit_policy_version="ap_v1_demo",
                                 enabled_layers=al.V1_ENABLED_LAYERS)
    assert v1.enabled_layers == al.V1_ENABLED_LAYERS
    # v1-метка с EXECUTION (порядок LEDGER-до-EXECUTION и канонический
    # v2-набор) → AuditConfigError; прежний текст ошибки v1 дословно
    for v2_like_layers in (
            ("DECISION_STREAM", "SIGNAL", "RISK", "POSITION", "LEDGER",
             "EXECUTION"),
            D.V2_ENABLED_LAYERS):
        with pytest.raises(al.AuditConfigError) as exc_info:
            al.AuditOperationPolicy(audit_policy_version="ap_v1_demo",
                                    enabled_layers=v2_like_layers)
        message = str(exc_info.value)
        assert message.startswith("enabled_layers: в v1 РОВНО ")
        assert list(al.V1_ENABLED_LAYERS) == [
            "DECISION_STREAM", "SIGNAL", "RISK", "POSITION", "LEDGER"]
        assert "EXECUTION недоступен до H.7.5" in message
    # произвольные непустые метки (≠ ap_v2_execution) — семантика v1
    for other_label in ("ap_v1_other", "custom_owner_label_xyz",
                        "ap_v3_future_attempt"):
        ok = al.AuditOperationPolicy(audit_policy_version=other_label,
                                     enabled_layers=al.V1_ENABLED_LAYERS)
        assert ok.enabled_layers == al.V1_ENABLED_LAYERS
        with pytest.raises(al.AuditConfigError):
            al.AuditOperationPolicy(audit_policy_version=other_label,
                                    enabled_layers=D.V2_ENABLED_LAYERS)
    # verify_layer_record_sha256=False по-прежнему запрещён под v1
    with pytest.raises(al.AuditConfigError):
        al.AuditOperationPolicy(audit_policy_version="ap_v1_demo",
                                enabled_layers=al.V1_ENABLED_LAYERS,
                                verify_layer_record_sha256=False)


# --- D: хеш конфигурации ---------------------------------------------------------

def test_K8_v2_config_hash_determinism_and_formula(v2_policy):
    """ТЗ §6.D + §5.7 №8: два одинаковых v2-объекта дают одинаковый
    audit_config_sha256; v1 и v2 дают разные хеши; переданный
    корректный хеш принимается; неправильный provided →
    AuditConfigError; формула вычисления хеша НЕ изменена
    (canonical_sha256({audit_policy_version, enabled_layers,
    verify_layer_record_sha256}) — прецедент test_A7)."""
    twin = al.AuditOperationPolicy(audit_policy_version=V2_LABEL,
                                   enabled_layers=D.V2_ENABLED_LAYERS)
    assert twin.audit_config_sha256 == v2_policy.audit_config_sha256
    # формула НЕ изменена: внешняя выкладка по N-22 совпадает
    expected = canonical_sha256({
        "audit_policy_version": V2_LABEL,
        "enabled_layers": list(D.V2_ENABLED_LAYERS),
        "verify_layer_record_sha256": True,
    })
    assert v2_policy.audit_config_sha256 == expected
    # v1 и v2 (разные метки и наборы) → разные хеши
    v1 = al.AuditOperationPolicy(audit_policy_version="ap_v1_demo",
                                 enabled_layers=al.V1_ENABLED_LAYERS)
    assert v1.audit_config_sha256 != v2_policy.audit_config_sha256
    # переданный корректный хеш принимается
    provided_ok = al.AuditOperationPolicy(
        audit_policy_version=V2_LABEL,
        enabled_layers=D.V2_ENABLED_LAYERS,
        verify_layer_record_sha256=True,
        audit_config_sha256=expected)
    assert provided_ok.audit_config_sha256 == expected
    # неправильный provided → AuditConfigError (fail-closed)
    with pytest.raises(al.AuditConfigError):
        al.AuditOperationPolicy(
            audit_policy_version=V2_LABEL,
            enabled_layers=D.V2_ENABLED_LAYERS,
            audit_config_sha256=GENESIS_LIKE)
    with pytest.raises(al.AuditConfigError):
        al.AuditOperationPolicy(
            audit_policy_version=V2_LABEL,
            enabled_layers=D.V2_ENABLED_LAYERS,
            audit_config_sha256="not-a-hash")
    # from_mapping(as_dict(policy)) → идентичная политика (§5.7 №8)
    restored = al.AuditOperationPolicy.from_mapping(v2_policy.as_dict())
    assert restored.audit_policy_version == V2_LABEL
    assert restored.enabled_layers == D.V2_ENABLED_LAYERS
    assert restored.audit_config_sha256 == v2_policy.audit_config_sha256
    assert restored.as_dict() == v2_policy.as_dict()


# --- E: реальное наблюдение EXECUTION (перенесённый гейт OI-3) -------------------

def test_K9_v2_observe_real_execution_record(v2_ledger, run_identity,
                                             h75_real_records):
    """ТЗ §6.E: AuditLedger с v2-политикой принимает корректную
    EXECUTION-запись РЕАЛЬНОГО прогона H7.5; создаётся корректный
    AuditRecord (layer=EXECUTION; record_sha256 == пересчёт по
    SOURCE_SIX_FIELD == заявленный; payload verbatim; рид/время —
    verbatim)."""
    assert v2_ledger.recovery_status == "RECOVERED_EMPTY"
    record = h75_real_records["records_by_kind"]["order_created"]
    audit_record = v2_ledger.observe("EXECUTION", record)
    assert isinstance(audit_record, al.AuditRecord)
    assert audit_record.layer == "EXECUTION"
    assert audit_record.record_kind == "order_created"
    assert audit_record.record_sha256 == record["record_sha256"]
    assert audit_record.record_sha256 == \
        recompute_source_record_sha256("EXECUTION", record)
    assert al.is_hex64(audit_record.record_sha256)
    assert audit_record.runtime_instance_id == \
        record["runtime_instance_id"]
    assert audit_record.event_time == record.get("event_time")
    # payload — verbatim-копия записи слоя (без переупаковки)
    assert jsonable_copy(dict(audit_record.payload)) == \
        jsonable_copy(dict(record))
    assert v2_ledger.audit_count() == 1
    assert v2_ledger.observed_count("EXECUTION") == 1


def test_K10_v2_all_11_kinds_observed_anchors_stage1(
        v2_ledger, h75_real_records):
    """ТЗ §6.E: все 11 допустимых kind РЕАЛЬНЫХ verbatim-записей
    проходят соответствующую проверку и наблюдаются; якоря извлекаются
    согласно Stage 1 (таблица §4.2): 10 kind — честный None;
    order_not_created (стандартный вариант) — decision_sha256
    верхнего уровня, event_id/stream_epoch — None (None ≠ 0);
    verify_chain() подтверждает целостность новой цепочки."""
    records = h75_real_records["records_by_kind"]
    observed_kinds = []
    for kind in EXECUTION_KINDS:
        audit_record = v2_ledger.observe("EXECUTION", records[kind])
        assert audit_record.layer == "EXECUTION"
        assert audit_record.record_kind == kind
        assert audit_record.record_sha256 == records[kind][
            "record_sha256"]
        if kind == "order_not_created":
            # стандартный вариант: decision_sha256 на верхнем уровне
            assert audit_record.decision_sha256 == \
                records[kind]["payload"]["decision_sha256"]
            assert al.is_hex64(audit_record.decision_sha256)
            assert audit_record.event_id is None
            assert audit_record.stream_epoch is None
        else:
            assert audit_record.decision_sha256 is None
            assert audit_record.event_id is None
            assert audit_record.stream_epoch is None
        observed_kinds.append(audit_record.record_kind)
    assert sorted(observed_kinds) == sorted(EXECUTION_KINDS)
    assert len(observed_kinds) == 11
    assert v2_ledger.observed_count("EXECUTION") == 11
    assert v2_ledger.verify_chain().status == "VERIFIED"
    # риск-вариант order_not_created: все три якоря верхнего уровня
    risk = h75_real_records["risk_record"]
    risk_audit = v2_ledger.observe("EXECUTION", risk)
    assert risk_audit.record_kind == "order_not_created"
    assert risk_audit.decision_sha256 == \
        risk["payload"]["decision_sha256"]
    assert risk_audit.event_id == risk["payload"]["event_id"] and \
        isinstance(risk_audit.event_id, str) and risk_audit.event_id
    assert risk_audit.stream_epoch == \
        risk["payload"]["stream_epoch"] and \
        isinstance(risk_audit.stream_epoch, int) and \
        not isinstance(risk_audit.stream_epoch, bool)
    assert v2_ledger.verify_chain().status == "VERIFIED"


def test_K11_v2_observe_many_full_journal_reconcile(
        v2_ledger, h75_real_records):
    """ТЗ §6.E: полный РЕАЛЬНЫЙ журнал прогона EJ доставляется
    observe_many (порядок record_index; recovery_ack с rid=None
    доставляется); повтор — no-op (дедуп (layer, record_sha256),
    РОВНО те же AuditRecord-объекты); reconcile(ej) → RECONCILED
    (EI-12 + OI-1: атрибуция по имени класса ExecutionJournal —
    спецификация §3.1 стр.10 «reconcile(ej) под v2-политикой →
    RECONCILED»); verify_chain() — VERIFIED."""
    entry_journal = h75_real_records["journals"][0]
    assert type(entry_journal).__name__ == "ExecutionJournal"
    records = entry_journal.all_records()
    assert records, "реальный журнал прогона обязан содержать записи"
    results = v2_ledger.observe_many("EXECUTION", records)
    assert len(results) == len(records)
    assert v2_ledger.observed_count("EXECUTION") == len(records)
    # recovery_ack (rid=None) доставлен с сохранением None-семантики
    acks = [audit_record for audit_record in results
            if audit_record.record_kind == "recovery_ack"]
    assert all(audit_record.runtime_instance_id is None
               for audit_record in acks)
    # повтор observe_many — no-op: РОВНО те же AuditRecord-объекты
    repeat = v2_ledger.observe_many("EXECUTION", records)
    assert all(first is second
               for first, second in zip(results, repeat))
    assert v2_ledger.observed_count("EXECUTION") == len(records)
    # reconcile РЕАЛЬНОГО EJ под v2 → RECONCILED; счётчики согласованы
    report = v2_ledger.reconcile(entry_journal)
    assert report.layer == "EXECUTION"
    assert report.status == "RECONCILED"
    assert report.observed_count == len(records)
    assert report.source_count == len(records)
    assert report.expected_digest == entry_journal.digest()
    assert report.actual_digest == entry_journal.digest()
    assert v2_ledger.verify_chain().status == "VERIFIED"


# --- F: изоляция старой цепочки (OD-14; genesis-привязка) -------------------------

def test_K12_v2_on_nonempty_v1_chain_rejected(run_identity, policy,
                                              v2_policy,
                                              h75_real_records):
    """ТЗ §6.F: v1-цепочка остаётся валидной; попытка использовать
    v2-конфигурацию на непустой v1-chain → AuditConfigError
    (genesis-привязка audit_policy_version; §5.3, §5.7 №5); никаких
    автоматических миграций: v1-chain не изменяется (ни счётчик, ни
    журнал, ни верификация)."""
    v1_ledger = al.AuditLedger(run_identity=run_identity, policy=policy)
    v1_ledger.observe("POSITION", make_position_record())
    v1_ledger.observe("POSITION", make_position_record(
        record_index=8,
        payload=make_transition_payload(
            event_id="evt-k12-0008",
            transition_sha256=TRANSITION_SHA_C_10)))
    count_before = v1_ledger.audit_count()
    journal_count_before = v1_ledger.journal.count()
    assert count_before == 2 and journal_count_before == 2
    # v2-конфигурация на непустой v1-chain → AuditConfigError
    with pytest.raises(al.AuditConfigError):
        al.AuditLedger(run_identity=run_identity, policy=v2_policy,
                       journal=v1_ledger.journal)
    # никаких автоматических миграций: v1-chain не изменена и валидна
    assert v1_ledger.audit_count() == count_before
    assert v1_ledger.journal.count() == journal_count_before
    assert v1_ledger.verify_chain().status == "VERIFIED"
    assert v1_ledger.observed_count("EXECUTION") == 0


def test_K13_v1_on_nonempty_v2_chain_rejected_od14(
        run_identity, policy, v2_policy, v2_ledger, h75_real_records):
    """ТЗ §6.F: попытка использовать v1-конфигурацию на непустой
    v2-chain → AuditConfigError; смена политики на непустом журнале не
    допускается; РОВНО та же v2-конфигурация при рестарте легальна
    (OD-14-семантика без исключений — §5.5); никаких автоматических
    миграций; H7.5 не затронут."""
    record = h75_real_records["records_by_kind"]["order_created"]
    v2_ledger.observe("EXECUTION", record)
    count_before = v2_ledger.audit_count()
    # v1-конфигурация на непустой v2-chain → AuditConfigError (genesis)
    with pytest.raises(al.AuditConfigError):
        al.AuditLedger(run_identity=run_identity, policy=policy,
                       journal=v2_ledger.journal)
    # иная (v1) метка на v2-chain — та же OD-14-семантика
    with pytest.raises(al.AuditConfigError):
        al.AuditLedger(
            run_identity=run_identity,
            policy=al.AuditOperationPolicy(
                audit_policy_version="ap_v1_other",
                enabled_layers=al.V1_ENABLED_LAYERS),
            journal=v2_ledger.journal)
    # РОВНО та же v2-конфигурация при рестарте легальна (OD-14 §5.5)
    restart = al.AuditLedger(run_identity=run_identity,
                             policy=v2_policy,
                             journal=v2_ledger.journal)
    assert restart.recovery_status == "UNRECOVERED"
    restart.recover()
    assert restart.recovery_status == "RECOVERED"
    assert restart.audit_count() == count_before
    assert restart.observed_count("EXECUTION") == 1
    assert restart.verify_chain().status == "VERIFIED"
    # исходная v2-chain не изменена (никаких миграций/дублирования)
    assert v2_ledger.audit_count() == count_before
    assert v2_ledger.verify_chain().status == "VERIFIED"


# --- G: запрет EXECUTION под v1 (регрессия границы EI-11) -------------------------

def test_K14_v1_observe_execution_fail_closed_real_record(
        ledger, h75_real_records):
    """ТЗ §6.G: observe("EXECUTION", …) под v1-политикой →
    AuditInputError (disabled-layer контроль; РЕАЛЬНАЯ verbatim-запись
    H7.5 — отклонение именно по границе слоя, а не по дефекту записи);
    количество записей и состояние chain после отказа не изменяются;
    observe_many — тот же fail-closed до первой мутации."""
    record = h75_real_records["records_by_kind"]["order_created"]
    count = ledger.audit_count()
    journal_count = ledger.journal.count()
    with pytest.raises(al.AuditInputError):
        ledger.observe("EXECUTION", record)
    assert ledger.audit_count() == count
    assert ledger.journal.count() == journal_count
    entry_journal = h75_real_records["journals"][0]
    with pytest.raises(al.AuditInputError):
        ledger.observe_many("EXECUTION", entry_journal.all_records())
    assert ledger.audit_count() == count
    assert ledger.journal.count() == journal_count
    assert ledger.observed_count("EXECUTION") == 0
    assert ledger.verify_chain().status == "VERIFIED"
    # v1-гейт политики подтверждён дополнительно (регрессия §6.C)
    with pytest.raises(al.AuditConfigError):
        al.AuditOperationPolicy(
            audit_policy_version="ap_v1_demo",
            enabled_layers=D.V2_ENABLED_LAYERS)
