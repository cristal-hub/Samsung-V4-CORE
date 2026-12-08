# execution_audit_glue/tests/test_glue_stage3_delivery.py
# SAMSUNG V4 — H7.4/H7.5 INTEGRATION — STAGE 3 — GLUE DELIVERY
# (ТЗ Stage 3 §4: обязательные сценарии №1-№7, №11-№14 + cadence §2.6 (CAD)).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY /
# READ_ONLY / RESEARCH_ONLY / VIRTUAL_EXECUTION_ONLY.
#
# ИСТОЧНИКИ: РЕАЛЬНЫЕ verbatim-записи ExecutionJournal из реальных
# прогонов движка H7.5 (фикстура h75_corpus — задокументированные
# тестовые механизмы H7.5: H75Stack/composition.run/engine/публичный
# recover/_reinject; НИКАКИХ синтетических журналов в успешных
# сценариях). Потребитель — заранее созданный AuditLedger H7.4 под
# РОВНО ap_v2_execution (Stage 2). Glue не создаёт engine, не создаёт
# торговые объекты, не включает исполнение, не вызывает ни одной
# мутирующей операции H7.5 (негатив-гейты — test_glue_stage3_failclosed).
#
# Соответствие сценариев ТЗ §4 (номерация ТЗ → тесты):
#   №1  test_T01_binding_accepts_real_ej_and_v2_ledger
#   №2  test_T02_binding_rejects_v1_ledger
#   №3  test_T03_real_records_delivered_verbatim
#   №4  test_T04_all_11_kinds_pass_delivery
#   №5  test_T05_repeated_delivery_no_duplicates
#   №6  test_T06a_replay_after_restart_safe /
#       test_T06b_replay_after_partial_acceptance_safe
#   №7  test_T07_full_reconcile_reconciled
#   №11 test_T11_source_journal_unchanged
#   №12 test_T12_no_sorting_original_order_preserved
#   №13 test_T13_repeated_reconcile_chain_intact
#   №14 test_T14_empty_journal_handled
#   cadence §2.6 (CAD):
#       test_CAD1_interleaved_singleton_delivery_after_each_run
#       test_CAD2_batch_post_pass_delivery_after_batch
#       test_CAD3_repeated_manual_delivery_safe

from __future__ import annotations

import pytest

import audit_ledger as al
from audit_ledger import dictionaries as al_dicts
import virtual_execution as ve

import execution_audit_glue as eag
from execution_audit_glue import (
    ExecutionAuditCoordinator,
    GlueCompatibilityError,
    STATE_READY,
    STATE_QUARANTINED,
)

from conftest import (
    _corpus,
    chain_execution_records,
    journal_snapshot,
    make_binding,
    make_run_identity,
)
from stack import H75Stack, INSTRUMENT_X

pytestmark = pytest.mark.stage3_glue

# Журналы реальных прогонов (фикстура h75_corpus, см. conftest):
#   entry    — entry-прогон + risk-фаза + ED-4 протокол-нарушение;
#   reset    — RESET-протокол; void — K1-gap; fail — отказ provider'а;
#   recovery — реинъекция СВОБОДНОГО журнала entry + recovery_ack.


# --- №1: связывание с совместимыми РЕАЛЬНЫМИ объектами -----------------------

def test_T01_binding_accepts_real_ej_and_v2_ledger(h75_corpus):
    """ТЗ §4 №1 + §2.3: координатор принимает совместимые РЕАЛЬНЫЕ
    объекты ExecutionJournal (isinstance публичного класса H7.5) и
    v2-Ledger (isinstance публичного класса H7.4, политика РОВНО
    ap_v2_execution, RECOVERED_EMPTY); состояние РОВНО READY; watermark
    стартово −1; свойство quarantine_reason — None; glue НИЧЕГО не
    записал при связывании (chain пуста, EJ не изменён)."""
    journal = h75_corpus["journals"]["recovery"]
    snapshot = journal_snapshot(journal)
    _, ledger, coordinator = make_binding(journal)
    assert isinstance(coordinator, ExecutionAuditCoordinator)
    assert coordinator.state == STATE_READY
    assert coordinator.state == "READY"
    assert coordinator.watermark == -1
    assert coordinator.quarantine_reason is None
    assert coordinator.last_reconcile_status is None
    assert coordinator.execution_journal is journal
    assert coordinator.ledger is ledger
    # связывание — НОЛЬ побочных эффектов
    assert ledger.audit_count() == 0
    assert ledger.recovery_status == "RECOVERED_EMPTY"
    assert journal_snapshot(journal) == snapshot


def test_T01b_v2_compatibility_check_is_exact(h75_corpus):
    """ТЗ §2.3 («нельзя незаметно подменять v1 на v2»): референсная
    v2-совместимость определяется РОВНО конфигурацией
    ap_v2_execution + V2_ENABLED_LAYERS + verify=True; РОВНО та же
    конфигурация в Mapping-форме (публичный from_mapping-путь H7.4)
    связывается с координатором; v1-конфигурация в Mapping-форме
    отклоняется (детально — №2/№15)."""
    journal = h75_corpus["journals"]["void"]
    v2_mapping = al.AuditOperationPolicy(
        audit_policy_version=eag.V2_POLICY_LABEL,
        enabled_layers=al_dicts.V2_ENABLED_LAYERS).as_dict()
    ledger_from_mapping = al.AuditLedger(
        run_identity=make_run_identity(), policy=v2_mapping)
    coordinator = eag.ExecutionAuditCoordinator(
        execution_journal=journal, ledger=ledger_from_mapping)
    assert coordinator.state == STATE_READY
    # v1 в Mapping-форме — отклоняется (та же граница, другой путь
    # конструирования политики)
    v1_mapping = al.AuditOperationPolicy(
        audit_policy_version="ap_v1_demo",
        enabled_layers=al.V1_ENABLED_LAYERS).as_dict()
    v1_from_mapping = al.AuditLedger(run_identity=make_run_identity(),
                                     policy=v1_mapping)
    with pytest.raises(GlueCompatibilityError):
        eag.ExecutionAuditCoordinator(execution_journal=journal,
                                      ledger=v1_from_mapping)


# --- №2: координатор отклоняет v1 Ledger -------------------------------------

def test_T02_binding_rejects_v1_ledger(h75_corpus):
    """ТЗ §4 №2 + §2.3: v1-Ledger (прошлая конфигурация V1_ENABLED_
    LAYERS) отклоняется; произвольная пользовательская метка с v1-
    набором отклоняется так же; GlueCompatibilityError; НОЛЬ побочных
    эффектов у отклонённого Ledger'а."""
    journal = h75_corpus["journals"]["entry"]
    for label in ("ap_v1_demo", "custom_owner_label_xyz"):
        v1_policy = al.AuditOperationPolicy(
            audit_policy_version=label,
            enabled_layers=al.V1_ENABLED_LAYERS)
        v1_ledger = al.AuditLedger(run_identity=make_run_identity(),
                                   policy=v1_policy)
        with pytest.raises(GlueCompatibilityError):
            ExecutionAuditCoordinator(execution_journal=journal,
                                      ledger=v1_ledger)
        # НОЛЬ побочных эффектов: ledger не затронут отказом связывания
        assert v1_ledger.audit_count() == 0
        assert v1_ledger.recovery_status == "RECOVERED_EMPTY"
        assert v1_ledger.observed_count("EXECUTION") == 0


# --- №3: реальные записи доставляются в H7.4 ---------------------------------

def test_T03_real_records_delivered_verbatim(h75_corpus):
    """ТЗ §4 №3: РЕАЛЬНЫЕ записи H7.5 доставляются в H7.4; каждой
    записи EJ соответствует РОВНО одна EXECUTION-AuditRecord chain с
    РОВНО тем же record_sha256 и VERBATIM payload (бит-в-бит);
    recovery_ack (rid=None) доставлен с сохранением None-семантики;
    reconcile — RECONCILED; verify_chain — VERIFIED."""
    journal = h75_corpus["journals"]["recovery"]
    records = journal.all_records()
    assert records, "реальный журнал прогона обязан содержать записи"
    _, ledger, coordinator = make_binding(journal)
    result = coordinator.deliver()
    assert result.state == STATE_READY
    assert result.reconcile_status == "RECONCILED"
    assert result.delivered_records == len(records)
    assert result.journal_count == len(records)
    assert result.watermark_after == len(records) - 1
    chain = chain_execution_records(ledger)
    assert len(chain) == len(records)
    for audit_record, source_record in zip(chain, records):
        assert audit_record.layer == "EXECUTION"
        assert audit_record.record_sha256 == source_record[
            "record_sha256"]
        assert dict(audit_record.payload) == dict(source_record)
    acks = [record for record in chain
            if record.record_kind == "recovery_ack"]
    assert acks and all(record.runtime_instance_id is None
                        for record in acks)
    assert ledger.observed_count("EXECUTION") == len(records)
    assert ledger.verify_chain().status == "VERIFIED"


# --- №4: все 11 kind проходят доставку ----------------------------------------

def test_T04_all_11_kinds_pass_delivery(h75_corpus):
    """ТЗ §4 №4: ВСЕ 11 kind закрытого словаря EXECUTION_RECORD_KINDS
    проходят полную доставку glue (observe_many → reconcile RECONCILED
    → verify VERIFIED) на РЕАЛЬНЫХ журналах реальных прогонов: пять
    независимых (EJ, Ledger)-пар; объединение доставленных kind — РОВНО
    полный словарь H7.5; ни одна доставка не Quarantined."""
    delivered_kinds = set()
    for name in ("entry", "reset", "void", "fail", "recovery"):
        journal = h75_corpus["journals"][name]
        records = journal.all_records()
        _, ledger, coordinator = make_binding(journal)
        result = coordinator.deliver()
        assert result.reconcile_status == "RECONCILED"
        assert coordinator.state == STATE_READY
        assert result.delivered_records == len(records)
        assert ledger.verify_chain().status == "VERIFIED"
        chain = chain_execution_records(ledger)
        assert len(chain) == len(records)
        for audit_record, source_record in zip(chain, records):
            assert audit_record.record_sha256 == source_record[
                "record_sha256"]
            delivered_kinds.add(audit_record.record_kind)
    assert delivered_kinds == set(ve.EXECUTION_RECORD_KINDS)
    assert len(delivered_kinds) == 11


# --- №5: повторная доставка не создаёт дубликатов ------------------------------

def test_T05_repeated_delivery_no_duplicates(h75_corpus):
    """ТЗ §4 №5 + §2.6 («повторный ручной вызов доставки разрешён и
    должен быть безопасен»): второй deliver() доставляет пустой
    суффикс; дедупликация H7.4 (layer, record_sha256) не даёт ни
    одного дубликата: chain не растёт, observed_count не меняется,
    сверка RECONCILED, verify VERIFIED; watermark не откатывается."""
    journal = h75_corpus["journals"]["entry"]
    _, ledger, coordinator = make_binding(journal)
    first = coordinator.deliver()
    count_after_first = ledger.audit_count()
    observed_after_first = ledger.observed_count("EXECUTION")
    assert first.delivered_records == journal.count()
    second = coordinator.deliver()
    assert second.delivered_records == 0
    assert second.reconcile_status == "RECONCILED"
    assert second.watermark_after == first.watermark_after
    assert ledger.audit_count() == count_after_first
    assert ledger.observed_count("EXECUTION") == observed_after_first
    assert journal.count() == first.journal_count
    assert ledger.verify_chain().status == "VERIFIED"
    # третий вызов — та же безопасность (долгоживущий канал)
    third = coordinator.deliver()
    assert third.delivered_records == 0
    assert ledger.audit_count() == count_after_first
    assert coordinator.state == STATE_READY


# --- №6: повторная доставка после неопределённого результата -------------------

def test_T06a_replay_after_restart_safe(h75_corpus):
    """ТЗ §4 №6 + §2.5 (watermark — НЕ источник истины; перезапуск
    процесса → watermark потерян → полная повторная доставка, дедуп
    съедает повторы): свежий координатор над ТОЙ ЖЕ парой (EJ, Ledger)
    после «потери» watermark пере-доставляет весь журнал; chain НЕ
    растёт (РОВНО те же AuditRecord — дедуп), сверка RECONCILED,
    verify VERIFIED; никакой долговременной базы glue не создаёт."""
    journal = h75_corpus["journals"]["fail"]
    _, ledger, first = make_binding(journal)
    first_result = first.deliver()
    assert first_result.reconcile_status == "RECONCILED"
    count_before = ledger.audit_count()
    observed_before = ledger.observed_count("EXECUTION")
    chain_before = ledger.audit_records()
    # «перезапуск»: новый экземпляр координатора, watermark потерян
    second = ExecutionAuditCoordinator(execution_journal=journal,
                                       ledger=ledger)
    assert second.watermark == -1
    replay = second.deliver()
    assert replay.delivered_records == journal.count()
    assert replay.reconcile_status == "RECONCILED"
    assert second.watermark == journal.count() - 1
    assert ledger.audit_count() == count_before
    assert ledger.observed_count("EXECUTION") == observed_before
    assert ledger.audit_records() == chain_before
    assert ledger.verify_chain().status == "VERIFIED"


def test_T06b_replay_after_partial_acceptance_safe(
        h75_corpus, tampered_fill_created):
    """ТЗ §4 №6 + §2.9 (НЕ-атомарность): Ledger успел принять часть
    записей (r0), glue получил ошибку ДО обновления watermark
    (hash-дефект копии r1* → LEDGER-инцидент + AuditEvaluationError,
    батч прерван, r2 не доставлен, координатор QUARANTINED); повторная
    доставка РЕАЛЬНОГО журнала (r0, r1, r2) через новый координатор
    опирается на существующую дедупликацию: r0 — РОВНО один раз (дубль
    НЕ создаётся), r1/r2 — приняты; reconcile RECONCILED; chain
    EXECUTION-последовательность РОВНО (r0, r1, r2); verify VERIFIED.
    Негативная копия r1* используется ТОЛЬКО для отказа; успешный
    сценарий — только реальные записи."""
    real_records = h75_corpus["journals"]["void"].all_records()
    assert len(real_records) == 3
    r0, r1, r2 = real_records
    # дефектный журнал: КОНТРОЛИРУЕМАЯ копия r1 с изменённым payload
    defective_journal = ve.ExecutionJournal()
    defective_journal._records.extend(
        [r0, tampered_fill_created, r2])  # документированный тест-
    # механизм H7.5 (_reinject; virtual_execution/tests/test_recovery.py:141)
    _, ledger, first = make_binding(defective_journal)
    with pytest.raises(al.AuditEvaluationError):
        first.deliver()
    assert first.state == STATE_QUARANTINED
    assert first.quarantine_reason is not None
    # неопределённый результат: r0 принят, watermark НЕ двинут
    assert ledger.observed_count("EXECUTION") == 1
    assert first.watermark == -1
    # повторная доставка РЕАЛЬНОГО журнала (исправленный источник —
    # зона H7.5) через новый координатор, тот же Ledger
    real_journal = ve.ExecutionJournal()
    real_journal._records.extend([r0, r1, r2])
    second = ExecutionAuditCoordinator(execution_journal=real_journal,
                                       ledger=ledger)
    result = second.deliver()
    assert result.reconcile_status == "RECONCILED"
    assert ledger.observed_count("EXECUTION") == 3
    chain = chain_execution_records(ledger)
    assert [record.record_sha256 for record in chain] == [
        r0["record_sha256"], r1["record_sha256"], r2["record_sha256"]]
    assert ledger.verify_chain().status == "VERIFIED"


# --- №7: полная сверка RECONCILED -----------------------------------------------

def test_T07_full_reconcile_reconciled(h75_corpus):
    """ТЗ §4 №7 + §2.7: полная сверка ledger.reconcile(ej) возвращает
    РОВНО RECONCILED; счётчики и digest согласованы с РЕАЛЬНЫМ
    журналом; повторная сверка (deliver/ledger.reconcile) — тот же
    РОВНО RECONCILED; glue не модифицирует отчёт сверки."""
    journal = h75_corpus["journals"]["reset"]
    records = journal.all_records()
    _, ledger, coordinator = make_binding(journal)
    result = coordinator.deliver()
    assert result.reconcile_status == "RECONCILED"
    report = result.reconcile_report
    assert isinstance(report, al.ReconciliationReport)
    assert report.layer == "EXECUTION"
    assert report.status == "RECONCILED"
    assert report.observed_count == len(records)
    assert report.source_count == len(records)
    assert report.expected_digest == journal.digest()
    assert report.actual_digest == journal.digest()
    direct = ledger.reconcile(journal)
    assert direct.status == "RECONCILED"
    assert direct.observed_count == len(records)
    assert direct.source_count == len(records)
    again = coordinator.deliver()
    assert again.reconcile_status == "RECONCILED"


# --- №11: источник не изменяется -------------------------------------------------

def test_T11_source_journal_unchanged(h75_corpus):
    """ТЗ §4 №11 + §2.8 («не менять записи источника»): состояние
    РЕАЛЬНОГО ExecutionJournal (verbatim-записи бит-в-бит, count,
    digest, record_index-последовательность) идентично до/после
    доставки и повторных доставок; glue не имеет канала записи в EJ."""
    journal = h75_corpus["journals"]["entry"]
    before = journal_snapshot(journal)
    _, ledger, coordinator = make_binding(journal)
    coordinator.deliver()
    coordinator.deliver()
    assert journal_snapshot(journal) == before
    assert ledger.verify_chain().status == "VERIFIED"


# --- №12: glue не сортирует записи ------------------------------------------------

def test_T12_no_sorting_original_order_preserved(h75_corpus):
    """ТЗ §4 №12 + §2.6 («не сортировать записи самостоятельно;
    сохранять порядок record_index»; EI-T1d T-1-порядок): порядок
    EXECUTION-записей chain РОВНО порядок all_records() доставленного
    EJ (бит-в-бит по record_sha256 и kind); корпус ЕСТЕСТВЕННО
    неупорядочен по kind (доказательство «нет сортировки»
    содержательно: сортировка изменила бы порядок)."""
    journal = h75_corpus["journals"]["entry"]
    records = journal.all_records()
    kinds = [record["kind"] for record in records]
    assert kinds != sorted(kinds), (
        "корпус фикстуры обязан быть ЕСТЕСТВЕННО неупорядочен по kind, "
        "иначе тест не доказывает отсутствие сортировки")
    _, ledger, coordinator = make_binding(journal)
    coordinator.deliver()
    chain = chain_execution_records(ledger)
    assert [record.record_sha256 for record in chain] == [
        record["record_sha256"] for record in records]
    assert [record.record_kind for record in chain] == kinds
    assert [record["record_index"] for record in records] == \
        list(range(len(records)))
    assert ledger.verify_chain().status == "VERIFIED"


# --- №13: повторная сверка не нарушает цепочку -------------------------------------

def test_T13_repeated_reconcile_chain_intact(h75_corpus):
    """ТЗ §4 №13: повторные reconcile (через повторный deliver() и
    прямой ledger.reconcile) НЕ нарушают chain: РОВНО идентичный
    результат сверки — no-op реестра LEDGER-операций (OD-15; chain не
    растёт), verify_chain VERIFIED после каждого вызова."""
    journal = h75_corpus["journals"]["fail"]
    _, ledger, coordinator = make_binding(journal)
    coordinator.deliver()
    count_after_delivery = ledger.audit_count()
    for _ in range(3):
        assert coordinator.deliver().reconcile_status == "RECONCILED"
        assert ledger.reconcile(journal).status == "RECONCILED"
        assert ledger.audit_count() == count_after_delivery
        assert ledger.verify_chain().status == "VERIFIED"
    assert coordinator.state == STATE_READY


# --- №14: отсутствие записей ---------------------------------------------------------

def test_T14_empty_journal_handled():
    """ТЗ §4 №14: пустой РЕАЛЬНЫЙ ExecutionJournal обрабатывается
    корректно: deliver() → RECONCILED (0==0), delivered 0, watermark
    остаётся −1; в chain появляется ТОЛЬКО факт сверки
    (ledger_reconciliation); повторная доставка — та же безопасность;
    verify VERIFIED."""
    journal = ve.ExecutionJournal()
    _, ledger, coordinator = make_binding(journal)
    result = coordinator.deliver()
    assert result.delivered_records == 0
    assert result.journal_count == 0
    assert result.watermark_after == -1
    assert result.reconcile_status == "RECONCILED"
    assert ledger.audit_count() == 1
    assert ledger.observed_count("EXECUTION") == 0
    assert ledger.audit_records()[0].record_kind == \
        "ledger_reconciliation"
    repeat = coordinator.deliver()
    assert repeat.delivered_records == 0
    assert repeat.reconcile_status == "RECONCILED"
    assert ledger.audit_count() == 1
    assert ledger.verify_chain().status == "VERIFIED"


# --- cadence §2.6 -------------------------------------------------------------------

def test_CAD1_interleaved_singleton_delivery_after_each_run():
    """ТЗ §2.6 (interleaved): владелец вызывает доставку после каждого
    завершённого singleton-вызова run([event]); каждая порция —
    RECONCILED; watermark растёт ровно до count-1; пустая порция
    (событие без записей EJ) обрабатывается; итоговая
    EXECUTION-последовательность chain РОВНО all_records() EJ; glue не
    вызывает run() сам (движком владеет внешний владелец)."""
    stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                     execution_enabled=True)
    _, ledger, coordinator = make_binding(stack.engine.journal)
    results = []
    for index, event in enumerate(_corpus()):
        outcome = stack.composition.run([event], mode="interleaved")
        assert not outcome.halted
        results.append(coordinator.deliver())
        assert results[-1].reconcile_status == "RECONCILED"
        assert results[-1].journal_count == stack.engine.journal.count()
        assert results[-1].watermark_after == \
            stack.engine.journal.count() - 1
    records = stack.engine.journal.all_records()
    chain = chain_execution_records(ledger)
    assert [record.record_sha256 for record in chain] == [
        record["record_sha256"] for record in records]
    assert sum(result.delivered_records
               for result in results) == len(records)
    assert ledger.verify_chain().status == "VERIFIED"
    # повторный ручной вызов после cadence — безопасен (ТЗ §2.6)
    assert coordinator.deliver().reconcile_status == "RECONCILED"


def test_CAD2_batch_post_pass_delivery_after_batch():
    """ТЗ §2.6 (batch_post_pass): доставка вызывается после
    завершения batch; одна порция доставляет весь batch-журнал;
    RECONCILED; порядок chain == порядок all_records() (T-1)."""
    stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                     execution_enabled=True)
    _, ledger, coordinator = make_binding(stack.engine.journal)
    outcome = stack.composition.run(_corpus(), mode="batch_post_pass")
    assert not outcome.halted
    result = coordinator.deliver()
    assert result.reconcile_status == "RECONCILED"
    records = stack.engine.journal.all_records()
    assert result.delivered_records == len(records)
    chain = chain_execution_records(ledger)
    assert [record.record_sha256 for record in chain] == [
        record["record_sha256"] for record in records]
    assert ledger.verify_chain().status == "VERIFIED"


def test_CAD3_repeated_manual_delivery_safe(h75_corpus):
    """ТЗ §2.6 (повторный ручной вызов) + §2.7 (reconcile после КАЖДОЙ
    порции): многократные deliver() над уже полностью доставленным
    журналом — РОВНО RECONCILED, НОЛЬ роста chain, состояние READY."""
    journal = h75_corpus["journals"]["void"]
    _, ledger, coordinator = make_binding(journal)
    coordinator.deliver()
    count = ledger.audit_count()
    for _ in range(3):
        result = coordinator.deliver()
        assert result.reconcile_status == "RECONCILED"
        assert result.delivered_records == 0
        assert ledger.audit_count() == count
    assert coordinator.state == STATE_READY
    assert ledger.verify_chain().status == "VERIFIED"
