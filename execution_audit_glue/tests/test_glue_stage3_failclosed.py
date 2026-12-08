# execution_audit_glue/tests/test_glue_stage3_failclosed.py
# SAMSUNG V4 — H7.4/H7.5 INTEGRATION — STAGE 3 — GLUE FAIL-CLOSED,
# QUARANTINE И ГРАНИЦЫ ИЗОЛЯЦИИ
# (ТЗ Stage 3 §4: обязательные сценарии №8-№10, №15-№17).
#
# ONLY_FOR_DECISION_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY /
# READ_ONLY / RESEARCH_ONLY / VIRTUAL_EXECUTION_ONLY.
#
# Негативные тесты используют КОНТРОЛИРУЕМЫЕ копии/двойники ТОЛЬКО для
# проверки отказов (ТЗ §4: «негативные тесты могут изменять копии
# записей для проверки отказов, но не должны подменять реальные
# успешные сценарии») и задокументированные тест-механизмы H7.5
# (_reinject — virtual_execution/tests/test_recovery.py:141;
# unit-даблы provider — прецедент Stage 1). Успешные сценарии —
# в test_glue_stage3_delivery.py на РЕАЛЬНЫХ журналах.
#
# Соответствие сценариев ТЗ §4 (номерация ТЗ → тесты):
#   №8  test_T08_digest_mismatch_quarantines
#   №9  test_T09a_structural_defect_quarantines /
#       test_T09b_index_discontinuity_quarantines /
#       test_T09c_source_response_form_quarantines
#   №10 test_T10_delivery_forbidden_after_quarantine
#   №15 test_T15_no_binding_with_substituted_source_or_ledger
#   №16 test_T16_no_direct_dependencies_between_h74_h75
#   №17 test_T17_no_automatic_execution_no_live_api

from __future__ import annotations

import ast
import os

import pytest

import audit_ledger as al
from audit_ledger import dictionaries as al_dicts
import virtual_execution as ve

import execution_audit_glue as eag
from execution_audit_glue import (
    ExecutionAuditCoordinator,
    GlueCompatibilityError,
    GlueProtocolError,
    GlueReconcileStatusError,
    GlueStateError,
    STATE_QUARANTINED,
    STATE_READY,
)

from conftest import (
    fresh_v2_ledger,
    journal_snapshot,
    make_binding,
    make_run_identity,
    tampered_copy,
)

pytestmark = pytest.mark.stage3_glue

_GLUE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_REPO_ROOT = os.path.dirname(_GLUE_ROOT)

# Производственные модули glue (без tests/) — закрытый перечень ТЗ §2.1
GLUE_CORE_MODULES = ("__init__", "coordinator", "errors")


# --- №8: несовпадение digest → quarantine -------------------------------------

def test_T08_digest_mismatch_quarantines(h75_corpus):
    """ТЗ §4 №8 + §2.7: несовпадение digest → РОВНО GlueReconcileStatusError,
    координатор QUARANTINED, диагностическая причина содержит статус
    MISMATCH_DIGEST и честные дайджесты; EJ не изменён. Сценарий
    имитирует повреждение ЦЕЛОСТНОСТИ КАНАЛА (chain предварительно
    наполнена РЕАЛЬНЫМИ записями того же EJ в обращённом порядке —
    порядок chain ≠ порядок record_index): счётчики равны, digest —
    НЕТ (append-only chain не переставляется — CORRECTION A.1 A')."""
    journal = h75_corpus["journals"]["fail"]
    records = journal.all_records()
    ledger = fresh_v2_ledger()
    # повреждение канала ДО связывания: реальные записи в обратном
    # порядке (негативная подготовка состояния chain; НИКАКИХ
    # синтетических записей)
    ledger.observe_many("EXECUTION", tuple(reversed(records)))
    coordinator = ExecutionAuditCoordinator(execution_journal=journal,
                                            ledger=ledger)
    with pytest.raises(GlueReconcileStatusError):
        coordinator.deliver()
    assert coordinator.state == STATE_QUARANTINED
    reason = coordinator.quarantine_reason
    assert reason is not None
    assert "MISMATCH_DIGEST" in reason
    assert "RECONCILED" in reason
    # диагностическая причина содержит честные дайджесты (≠ друг другу)
    assert journal.digest() in reason
    # EJ не изменён (glue не «чинит» источник)
    assert [record["record_sha256"] for record
            in journal.all_records()] == [
        record["record_sha256"] for record in records]
    # повторная доставка через карантинный экземпляр запрещена (№10)
    with pytest.raises(GlueStateError):
        coordinator.deliver()
    # chain (как была построена) остаётся валидной — glue не трогает
    assert ledger.verify_chain().status == "VERIFIED"


# --- №9: ошибки структурной проверки → quarantine -------------------------------

def test_T09a_structural_defect_quarantines(h75_corpus):
    """ТЗ §4 №9 + §2.8: ошибка структурной проверки при доставке
    (kind КОПИИ записи вне закрытого набора → AuditInputError H7.4) —
    координатор QUARANTINED, НОЛЬ записей в chain (observe_many
    валидирует ВСЕ элементы ДО первого append — ноль эффектов),
    ошибка передана вызывающему коду КАК ЕСТЬ, watermark не двинут,
    источник не изменён. (Hash-дефект копии — отдельный путь
    AuditEvaluationError — покрыт тестом №6b.)"""
    real_records = h75_corpus["journals"]["void"].all_records()
    defective_kind_record = tampered_copy(
        real_records[1], field_path=("kind",),
        value="kind_not_in_closed_set")
    defective = ve.ExecutionJournal()
    defective._records.extend(
        [real_records[0], defective_kind_record, real_records[2]])
    _, ledger, coordinator = make_binding(defective)
    with pytest.raises(al.AuditInputError):
        coordinator.deliver()
    assert coordinator.state == STATE_QUARANTINED
    assert coordinator.quarantine_reason is not None
    assert ledger.audit_count() == 0
    assert ledger.observed_count("EXECUTION") == 0
    assert coordinator.watermark == -1
    assert [record["record_sha256"] for record
            in defective.all_records()] == [
        record["record_sha256"] for record in real_records]
    assert ledger.verify_chain().status == "VERIFIED"


def test_T09b_index_discontinuity_quarantines(h75_corpus):
    """ТЗ §4 №9 (структурная проверка САМОГО glue; EI-T1; CORRECTION
    A.1 A'): record_index копии записи смещён (дыра в середине) →
    GlueProtocolError ДО первого append; доставляется ТОЛЬКО
    непрерывный суффикс, поэтому порция НЕ доставляется вовсе; chain
    не содержит EXECUTION-записей; reconcile НЕ вызывался (нет
    ledger_reconciliation); координатор QUARANTINED."""
    real_records = h75_corpus["journals"]["void"].all_records()
    shifted = tampered_copy(real_records[2],
                            field_path=("record_index",), value=9)
    defective = ve.ExecutionJournal()
    defective._records.extend(
        [real_records[0], real_records[1], shifted])
    _, ledger, coordinator = make_binding(defective)
    with pytest.raises(GlueProtocolError) as exc_info:
        coordinator.deliver()
    message = str(exc_info.value)
    assert "record_index" in message
    assert coordinator.state == STATE_QUARANTINED
    assert coordinator.quarantine_reason is not None
    assert ledger.audit_count() == 0
    assert ledger.observed_count("EXECUTION") == 0
    assert coordinator.watermark == -1


def test_T09c_source_response_form_quarantines(h75_corpus):
    """ТЗ §4 №9 (форма ответа all_records()): контрактная форма
    Sequence of Mapping нарушена контролируемым двойником РЕАЛЬНОГО
    класса (None вместо последовательности — None НЕ трактуется как
    пустой журнал; отказ вызова — ошибка передаётся КАК ЕСТЬ) →
    GlueProtocolError/исходная ошибка + QUARANTINED + НОЛЬ эффектов."""
    journal = h75_corpus["journals"]["reset"]
    _, ledger, _ = make_binding(journal)

    class _DefectiveRead(ve.ExecutionJournal):
        """Контролируемый двойник РЕАЛЬНОГО класса ТОЛЬКО для отказа
        чтения (isinstance H7.5 сохранён; успешные сценарии не
        подменяются)."""

        def all_records(self):
            return None

    coordinator = ExecutionAuditCoordinator(
        execution_journal=_DefectiveRead(), ledger=ledger)
    with pytest.raises(GlueProtocolError):
        coordinator.deliver()
    assert coordinator.state == STATE_QUARANTINED
    assert "None" in coordinator.quarantine_reason
    assert ledger.audit_count() == 0

    class _RaisingRead(ve.ExecutionJournal):
        def all_records(self):
            raise RuntimeError("controlled source failure (stage3)")

    ledger2 = fresh_v2_ledger()
    coordinator2 = ExecutionAuditCoordinator(
        execution_journal=_RaisingRead(), ledger=ledger2)
    with pytest.raises(RuntimeError):
        coordinator2.deliver()
    assert coordinator2.state == STATE_QUARANTINED
    assert "RuntimeError" in coordinator2.quarantine_reason
    assert ledger2.audit_count() == 0


# --- №10: после quarantine дальнейшая доставка запрещена ------------------------

def test_T10_delivery_forbidden_after_quarantine(h75_corpus):
    """ТЗ §4 №10 + §2.8: после QUARANTINED доставка через ЭТОТ
    экземпляр запрещена (GlueStateError при КАЖДОМ deliver()); состояние
    и диагностическая причина устойчивы; EJ и Ledger не изменяются
    отказами доставки; автоматического снятия карантина НЕ существует
    (glue не предоставляет такой операции)."""
    journal = h75_corpus["journals"]["void"]
    ledger = fresh_v2_ledger()
    # карантин через digest-несовпадение (повреждение канала)
    records = journal.all_records()
    ledger.observe_many("EXECUTION", tuple(reversed(records)))
    coordinator = ExecutionAuditCoordinator(execution_journal=journal,
                                            ledger=ledger)
    with pytest.raises(GlueReconcileStatusError):
        coordinator.deliver()
    snapshot_ledger = ledger.audit_count()
    snapshot_journal = journal_snapshot(journal)
    reason = coordinator.quarantine_reason
    for _ in range(3):
        with pytest.raises(GlueStateError) as exc_info:
            coordinator.deliver()
        assert "QUARANTINED" in str(exc_info.value)
        assert coordinator.state == STATE_QUARANTINED
        assert coordinator.quarantine_reason == reason
        assert ledger.audit_count() == snapshot_ledger
        assert journal_snapshot(journal) == snapshot_journal
    # способ восстановления канала — отдельное действие владельца:
    # НОВЫЙ экземпляр координатора после диагностики (авто-снятия нет)
    resumed = ExecutionAuditCoordinator(execution_journal=journal,
                                        ledger=ledger)
    assert resumed.state == STATE_READY
    assert resumed.quarantine_reason is None


# --- №15: нельзя связать с произвольной подменой источника/Ledger ----------------

def test_T15_no_binding_with_substituted_source_or_ledger(h75_corpus):
    """ТЗ §4 №15 + §2.3: координатор отклоняет произвольные подмены:
    duck-typing stub источника; двойник с именем класса «ExecutionJournal»
    без публичного класса H7.5; не-Ledger объекты; v1-Ledger;
    custom-метка; UNRECOVERED Ledger; None. Связывание возможно ТОЛЬКО
    с РЕАЛЬНЫМ ExecutionJournal (isinstance) и РЕАЛЬНЫМ готовым
    v2-AuditLedger."""
    journal = h75_corpus["journals"]["entry"]

    class _DuckSource:
        """Duck-typing подмена источника (не ExecutionJournal)."""

        def all_records(self):
            return ()

    class _NameSpoof:
        """Подмена ПО ИМЕНИ класса (проверка координатора строже:
        isinstance публичного класса H7.5)."""

        def __init__(self):
            self.__class__.__name__ = "ExecutionJournal"

        def all_records(self):
            return ()

    v2_ledger = fresh_v2_ledger()
    v1_ledger = al.AuditLedger(
        run_identity=make_run_identity(),
        policy=al.AuditOperationPolicy(
            audit_policy_version="ap_v1_demo",
            enabled_layers=al.V1_ENABLED_LAYERS))
    v2_unrecovered_source = fresh_v2_ledger()
    v2_unrecovered_source.observe(
        "EXECUTION", h75_corpus["records_by_kind"]["order_created"])
    restarted = al.AuditLedger(
        run_identity=make_run_identity(),
        policy=al.AuditOperationPolicy(
            audit_policy_version=eag.V2_POLICY_LABEL,
            enabled_layers=al_dicts.V2_ENABLED_LAYERS),
        journal=v2_unrecovered_source.journal)
    assert restarted.recovery_status == "UNRECOVERED"
    not_a_ledger = al.AuditOperationPolicy(
        audit_policy_version=eag.V2_POLICY_LABEL,
        enabled_layers=al_dicts.V2_ENABLED_LAYERS)

    rejected = [
        # подмены источника (Ledger корректный)
        dict(execution_journal=None, ledger=v2_ledger),
        dict(execution_journal=_DuckSource(), ledger=v2_ledger),
        dict(execution_journal=_NameSpoof(), ledger=v2_ledger),
        dict(execution_journal=journal.all_records(), ledger=v2_ledger),
        dict(execution_journal=42, ledger=v2_ledger),
        # подмены Ledger'а (источник корректный)
        dict(execution_journal=journal, ledger=None),
        dict(execution_journal=journal, ledger=v1_ledger),
        dict(execution_journal=journal, ledger=restarted),
        dict(execution_journal=journal, ledger=not_a_ledger),
        dict(execution_journal=journal,
             ledger={"audit_policy_version": eag.V2_POLICY_LABEL}),
        dict(execution_journal=journal, ledger=42),
        # двойные подмены
        dict(execution_journal=None, ledger=None),
    ]
    for kwargs in rejected:
        with pytest.raises(GlueCompatibilityError):
            ExecutionAuditCoordinator(**kwargs)
    # РЕАЛЬНАЯ пара — связывается (негатив-гейт подтверждён позитивом)
    ok = ExecutionAuditCoordinator(execution_journal=journal,
                                   ledger=v2_ledger)
    assert ok.state == STATE_READY


# --- №16: нет прямых зависимостей между H7.4 и H7.5 -------------------------------

def _module_import_roots(tree_or_source, *, from_source=False):
    """AST: корни import-высказываний модуля (Import / ImportFrom)."""
    if from_source:
        tree = ast.parse(tree_or_source)
    else:
        with open(tree_or_source, "r", encoding="utf-8") as handle:
            tree = ast.parse(handle.read())
    roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                roots.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:
                roots.add("<relative>")
            else:
                roots.add((node.module or "").split(".")[0])
    return roots


def _module_import_roots_file(path):
    return _module_import_roots(path)


def _module_calls(tree_or_source, *, from_source=False):
    """AST: имена вызываемых функций/методов (Call → Name/Attribute)."""
    if from_source:
        tree = ast.parse(tree_or_source)
    else:
        with open(tree_or_source, "r", encoding="utf-8") as handle:
            tree = ast.parse(handle.read())
    calls = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name):
                calls.add(func.id)
            elif isinstance(func, ast.Attribute):
                calls.add(func.attr)
    return calls


def _scan_forbidden_imports(package_dir, forbidden, *, skip_tests=True):
    """AST-скан запрещённых import-корней по всем .py модулям пакета
    (прецедент test_fail_closed.py::test_engine_does_not_touch_audit_
    ledger; тесты пакетов не сканируются — запрет действует на ЯДРА)."""
    violations = []
    for current, dirnames, filenames in os.walk(package_dir):
        if skip_tests and "tests" in dirnames:
            dirnames.remove("tests")
        for filename in filenames:
            if not filename.endswith(".py"):
                continue
            path = os.path.join(current, filename)
            for root in _module_import_roots_file(path):
                if root in forbidden:
                    violations.append(
                        (os.path.relpath(path, _REPO_ROOT), root))
    return violations


def test_T16_no_direct_dependencies_between_h74_h75(h75_corpus):
    """ТЗ §4 №16 + §2.2: H7.4 НЕ импортирует H7.5 и H7.5 НЕ импортирует
    H7.4 (ED-19 — импорт-изоляция обоюдная; glue — единственное место
    встречи). AST-гейт по ВСЕМ модулям ядер обоих пакетов + негатив-
    инъекция (нарушение в контролируемом AST обнаруживается тем же
    гейтом — чтение из строки, БЕЗ записи в дерево репозитория). Glue
    при этом РОВНО тот компонент, который импортирует оба пакета
    (позитив: публичные классы связаны только через
    execution_audit_glue)."""
    h74_dir = os.path.join(_REPO_ROOT, "audit_ledger")
    h75_dir = os.path.join(_REPO_ROOT, "virtual_execution")
    # направление A: audit_ledger → virtual_execution ЗАПРЕЩЁН
    assert _scan_forbidden_imports(
        h74_dir, {"virtual_execution"}) == []
    # направление B: virtual_execution → audit_ledger ЗАПРЕЩЁН
    assert _scan_forbidden_imports(
        h75_dir, {"audit_ledger"}) == []
    # негатив-инъекция (строковый AST): гейт обнаруживает нарушение
    assert _module_import_roots(
        "import virtual_execution  # violation", from_source=True) == \
        {"virtual_execution"}
    assert _module_import_roots(
        "from audit_ledger import AuditLedger  # violation",
        from_source=True) == {"audit_ledger"}
    assert _module_import_roots(
        "import audit_ledger as al\nimport virtual_execution as ve",
        from_source=True) == {"audit_ledger", "virtual_execution"}
    # glue — ЕДИНСТВЕННОЕ место встречи: координатор держит РЕАЛЬНЫЙ
    # класс H7.5 и РЕАЛЬНЫЙ класс H7.4 одновременно (публичные API)
    coordinator = ExecutionAuditCoordinator(
        execution_journal=h75_corpus["journals"]["void"],
        ledger=fresh_v2_ledger())
    assert isinstance(coordinator.execution_journal, ve.ExecutionJournal)
    assert isinstance(coordinator.ledger, al.AuditLedger)


# --- №17: нет автоматического включения исполнения и нет live API -----------------

# Запрещённые import-корни в glue (сеть/брокеры/live/persistence/время/
# потоки/случайность/окружение — прецедент FORBIDDEN_IMPORTS_STRICT
# audit_ledger/tests/test_group_g_boundaries_ast.py)
FORBIDDEN_GLUE_IMPORTS = (
    "socket", "ssl", "urllib", "http", "ftplib", "telnetlib", "smtplib",
    "asyncio", "requests", "websocket", "websockets", "httpx",
    "ccxt", "alpaca", "ibapi", "binance", "broker",
    "subprocess", "pickle", "shutil", "sqlite3", "zipfile", "tarfile",
    "threading", "multiprocessing", "sched", "asyncio",
    "datetime", "time", "random", "secrets", "uuid",
    "os", "io", "pathlib", "glob", "env", "dotenv",
    "runtime_orchestration", "strategy_runtime",
)

# Запрещённые ВЫЗОВЫ в glue: ни одной мутирующей операции H7.5, ни
# одного запуска исполнения, ни одного halt/resume-примитива
# (ТЗ §2.3/§2.8; glue НЕ встраивается в ExecutionCompositionRoot)
FORBIDDEN_GLUE_CALLS = (
    "run", "fill_outstanding_orders", "resolve_incomplete_fill",
    "process_allowed_decision", "apply", "on_reset", "recover",
    "resume_delivery_after_owner_review", "record_risk_phase_view_"
    "failure", "append", "halt", "checkpoint", "clear", "reset",
    "execute", "submit", "place_order", "cancel_order",
)

# Разрешённые import-корни glue (публичные API + stdlib без эффектов)
ALLOWED_GLUE_IMPORTS = {
    "__future__", "dataclasses", "typing", "types",
    "audit_ledger", "virtual_execution", "execution_audit_glue",
    "<relative>",
}


def _module_calls_file(path):
    return _module_calls(path)


def test_T17_no_automatic_execution_no_live_api():
    """ТЗ §4 №17 + §2.3/§2.8: glue НЕ включает исполнение
    автоматически: в производственных модулях glue (i) РОВНО
    разрешённые import-корни (публичные API H7.4/H7.5 + stdlib без
    эффектов), (ii) НЕТ запрещённых import-корней (сеть/брокеры/
    persistence/время/потоки), (iii) НЕТ вызовов мутирующих операций
    H7.5 и запуска исполнения (run/apply/recover/halt/ордера),
    (iv) режимные маркеры присутствуют; негатив-инъекция (строковый
    AST, БЕЗ записи в репозиторий) обнаруживается тем же гейтом."""
    for module in GLUE_CORE_MODULES:
        path = os.path.join(_GLUE_ROOT, f"{module}.py")
        roots = _module_import_roots_file(path)
        forbidden_here = [root for root in roots
                          if root in FORBIDDEN_GLUE_IMPORTS]
        assert not forbidden_here, (module, forbidden_here)
        outside = [root for root in roots
                   if root not in ALLOWED_GLUE_IMPORTS]
        assert not outside, (module, outside)
        calls = _module_calls_file(path)
        forbidden_calls = sorted(
            call for call in calls if call in FORBIDDEN_GLUE_CALLS)
        assert not forbidden_calls, (module, forbidden_calls)
        with open(path, "r", encoding="utf-8") as handle:
            source = handle.read()
        assert "VIRTUAL EXECUTION" in source
        assert "NO LIVE ORDERS" in source
    # негатив-инъекция (строковый AST): гейты обнаруживают нарушение
    poisoned_source = (
        "import socket\n"
        "import audit_ledger\n"
        "def broken(source):\n"
        "    source.composition.run([])\n"
        "    return source.append({})\n")
    roots = _module_import_roots(poisoned_source, from_source=True)
    assert "socket" in roots
    assert roots - ALLOWED_GLUE_IMPORTS
    calls = _module_calls(poisoned_source, from_source=True)
    assert "run" in calls and "append" in calls


def test_T17b_glue_state_machine_closed_and_manual(h75_corpus):
    """ТЗ §2.6/§2.7/§2.8 (дополнительный поведенческий гейт): glue не
    содержит таймеров/фоновых работ — доставка происходит РОВНО при
    вызове владельцем; между deliver() координатор ничего не делает:
    состояние/watermark стабильны во времени сами по себе; сверка —
    РОВНО по факту каждой порции (последний статус RECONCILED)."""
    journal = h75_corpus["journals"]["entry"]
    _, ledger, coordinator = make_binding(journal)
    assert coordinator.last_reconcile_status is None
    assert coordinator.watermark == -1
    first = coordinator.deliver()
    assert first.reconcile_status == "RECONCILED"
    assert coordinator.last_reconcile_status == "RECONCILED"
    # «сам по себе» ничего не меняется (нет фоновых процессов glue)
    assert coordinator.state == STATE_READY
    assert coordinator.watermark == first.watermark_after
    assert coordinator.quarantine_reason is None
    assert ledger.audit_count() > 0
    assert ledger.verify_chain().status == "VERIFIED"
