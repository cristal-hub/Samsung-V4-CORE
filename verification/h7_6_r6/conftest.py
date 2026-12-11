# verification/h7_6_r6/conftest.py
# SAMSUNG V4 CORE — H7.6 — R6 — ТЕСТОВЫЙ HARNESS (прецедент R2–R5)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# РОЛЬ ЭТОГО ФАЙЛА (план R6/R7 §9 F5; §10; ТЗ R6 §13):
#   * детерминированный bootstrap sys.path (прецедент conftest
#     R2–R5; дополнительно корни H2/H3 и tests-каталог H7.5 —
#     прецедент conftest execution_audit_glue: reuse СУЩЕСТВУЮЩЕГО
#     тестового механизма H75Stack как ЕДИНСТВЕННОГО источника
#     РЕАЛЬНЫХ verbatim-записей журналов; никаких синтетических
#     подделок реальных журналов);
#   * регистрация маркеров h7_6_r6 / windows_integration;
#   * переиспользование harness R5 (importlib, единый источник,
#     нулевой дрейф): fault-injection seam R2 (FakeWindowsApi),
#     стратегия физической изоляции tmp_path
#     (H76-TEST-HARNESS-CORRECTION-01: Windows — абсолютный путь
#     "<tmp_path>\<name>-<n>"; POSIX — Windows-стиль имя внутри
#     tmp_path; fail-closed H76_TMP_VOLUME_NOT_C), коррупторы,
#     tree_snapshot, фабрика циклов;
#   * сборка ПОДТВЕРЖДЁННЫХ хранилищ из РЕАЛЬНЫХ записей через
#     ПУБЛИЧНЫЙ FlushCoordinator R4 (write_segment/coordinator не
#     подменяются);
#   * коррупторы R6-уровня: самосогласованная перезапись цепочки
#     (segment → metadata → ack) для отравлений, проходящих N0–N4 R5
#     и ловимых ТОЛЬКО гейтом N5 (per-record record_sha256/порядок) —
#     ТОЛЬКО тестовый код над синтетическими хранилищами;
#   * сборка свежей владельческой композиции (engine/vpm/ledger) под
#     восстановление.
#
# Границы: production-код не изменяется и не подменяется;
# instrumentация вызовов (порядок PJ→EJ→AJ, счётчик vpm.recover)
# выполняется обёртками над ПУБЛИЧНЫМИ методами переданных объектов
# (тест-уровень). Никакой случайности; системное время не используется
# (фиксированные строки времени — данные).

import importlib.util
import os
import sys
from types import SimpleNamespace

import pytest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_VERIFICATION_DIR = os.path.dirname(_THIS_DIR)
_REPO_ROOT = os.path.dirname(_VERIFICATION_DIR)

if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

_H2_ROOT = os.path.join(_REPO_ROOT,
                        "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED")
_H3_ROOT = os.path.join(_REPO_ROOT, "Samsung_V4_STAGE_H3",
                        "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME")
_VE_TESTS_DIR = os.path.join(_REPO_ROOT, "virtual_execution", "tests")

# --- fail-closed: наличие production-поставок ------------------------------
if not os.path.isfile(os.path.join(_REPO_ROOT, "durable_persistence",
                                   "recovery", "replay.py")):
    raise pytest.UsageError(
        "H7_6_R6: не найден production-модуль durable_persistence/"
        "recovery/replay.py — поставка R6(б) неполна")
if not os.path.isfile(os.path.join(_REPO_ROOT, "virtual_position",
                                   "journal.py")):
    raise pytest.UsageError(
        "H7_6_R6: не найден protected-пакет virtual_position — "
        "репозиторий неполон")
if not os.path.isfile(os.path.join(_H2_ROOT, "validators",
                                   "canonical.py")):
    raise pytest.UsageError(
        "H7_6_R6: не найдена интегрированная база H.2 — репозиторий "
        "неполон")
if not os.path.isfile(os.path.join(_H3_ROOT, "strategy_runtime",
                                   "__init__.py")):
    raise pytest.UsageError(
        "H7_6_R6: не найдена поставка H.3 (механизм H75Stack) — "
        "репозиторий неполон")

for _path in (_REPO_ROOT, _H2_ROOT, _H3_ROOT, _VE_TESTS_DIR):
    if os.path.isdir(_path) and _path not in sys.path:
        sys.path.insert(0, _path)

# --- переиспользование harness R5 (тот же файл-источник, без копии) --------
_R5_CONFTEST_PATH = os.path.join(_VERIFICATION_DIR, "h7_6_r5",
                                 "conftest.py")
_spec = importlib.util.spec_from_file_location(
    "h7_6_r5_conftest_for_r6", _R5_CONFTEST_PATH)
_r5_conftest = importlib.util.module_from_spec(_spec)
sys.modules["h7_6_r5_conftest_for_r6"] = _r5_conftest
_spec.loader.exec_module(_r5_conftest)

FakeWindowsApi = _r5_conftest.FakeWindowsApi
tree_snapshot = _r5_conftest.tree_snapshot
read_raw = _r5_conftest.read_raw
write_raw = _r5_conftest.write_raw
JOURNAL_DIRNAME_BY_KEY = _r5_conftest.JOURNAL_DIRNAME_BY_KEY

# --- принятые публичные поверхности (только чтение) ------------------------
import audit_ledger  # noqa: E402
import execution_audit_glue as eag  # noqa: E402
import virtual_execution as ve  # noqa: E402
import virtual_position as vp  # noqa: E402
from audit_ledger import dictionaries as al_dicts  # noqa: E402
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical import (  # noqa: E402
    canonical_sha256,
)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.persistence import (  # noqa: E402
    stamp_document,
)
from durable_persistence.flush import (  # noqa: E402
    canonical_bytes,
    parse_canonical_bytes,
)
from durable_persistence.flush.segment_store import (  # noqa: E402
    compute_segment_digest,
)
from durable_persistence.recovery import (  # noqa: E402
    RECOVER_EXISTING,
    RecoveryOutcome,
    run_recovery,
)
from durable_persistence.recovery.replay import run_replay  # noqa: E402
from virtual_execution.composition import (  # noqa: E402
    VpmPositionStateSource,
)

from stack import INSTRUMENT_X, H75Stack, make_bar_event, \
    make_reset_event  # noqa: E402  (существующий тестовый механизм H7.5)


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "h7_6_r6: тесты этапа R6 (N5 REPLAY — восстановление трёх "
        "журналов)")
    config.addinivalue_line(
        "markers",
        "windows_integration: РЕАЛЬНЫЙ Windows API/пути (os.name == "
        "'nt'); исполняется только на Windows (на других хостах — "
        "SKIP с явной причиной REAL_WINDOWS_ONLY)",
    )


# --- фиксированные тестовые данные (никакой случайности) ----------------------

RUN_ID = "run_r6_replay"
RESET_EVENT_TIME = "2026-12-01T10:05:00Z"


def _bar(event_id, seq, minute):
    value = 100.0 + seq
    return make_bar_event(event_id, INSTRUMENT_X, "run_x", seq,
                          f"2026-12-01T10:{minute:02d}:00Z", 1,
                          {"open": value, "high": value + 1.0,
                           "low": value - 1.0, "close": value + 0.5,
                           "volume": 10.0 + seq})


def make_run_identity(*, execution_run_id: str = RUN_ID):
    """RunIdentity полного состава AL-1 (детерминированные hex64-
    константы фикстурной формы — прецедент conftest glue Stage 3)."""
    return audit_ledger.RunIdentity(
        execution_run_id=execution_run_id,
        strategy_id="r6_replay_strategy",
        strategy_version="1.0.0",
        definition_sha256="a" * 64,
        profile_id="r6_replay_profile",
        profile_version="1.0.0",
        profile_hash="b" * 64,
        config_hash="c" * 64,
        passport_sha256="d" * 64,
        block_catalog_sha256="e" * 64,
        assembler_version="1.0.0",
        data_source_id="r6_replay_dataset_v1",
    )


def make_v2_policy():
    """Политика v2 (OI-4; прецедент glue Stage 3): РОВНО
    ap_v2_execution + V2_ENABLED_LAYERS через публичный конструктор."""
    return audit_ledger.AuditOperationPolicy(
        audit_policy_version=eag.V2_POLICY_LABEL,
        enabled_layers=al_dicts.V2_ENABLED_LAYERS)


# --- РЕАЛЬНЫЕ корпуса прогонов H7.5 (единственный источник verbatim) -------

def _capture(stack, ledger):
    """Снимок РЕАЛЬНЫХ журналов прогона + живых водяных знаков VPM."""
    rid = stack.primary_rid()
    return {
        "rid": rid,
        "ej": list(stack.engine.journal.all_records()),
        "pj": list(stack.vpm.journal.all_records()),
        "aj": list(ledger.journal.all_records()),
        "confirmed": stack.vpm.confirmed_watermark(rid),
        "applied": stack.vpm.applied_watermark(rid),
        "anchor": stack.vpm.reset_version_anchor(rid),
    }


def _deliver(stack, run_identity, policy):
    """Публичная доставка glue (observe_many → reconcile) — источник
    РЕАЛЬНЫХ записей AuditJournal (прецедент glue Stage 3)."""
    ledger = audit_ledger.AuditLedger(run_identity=run_identity,
                                      policy=policy)
    coordinator = eag.ExecutionAuditCoordinator(
        execution_journal=stack.engine.journal, ledger=ledger)
    result = coordinator.deliver()
    assert result.reconcile_status == "RECONCILED"
    return ledger, result


def _stack_slot_identity(stack):
    return vp.SlotIdentity(
        definition_sha256=stack.decision_engine.definition_sha256,
        profile_hash=stack.decision_engine.profile_hash)


def build_main_corpus():
    """Корпус 1 (штатный прогон, два flush-поколения): фаза A —
    order_created; фаза B — fill_created/fill_applied/
    order_not_created. РЕАЛЬНЫЕ записи через публичные API (run,
    deliver); AJ — РЕАЛЬНАЯ chain ОДНОГО ledger (две порции доставки:
    после фазы A и после фазы B; повторная доставка легальна и
    безопасна — glue §2.6)."""
    run_identity = make_run_identity()
    policy = make_v2_policy()
    stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                     execution_enabled=True)
    phase_a = stack.composition.run(
        [_bar("m-b0", 1, 1), _bar("m-b1", 2, 2)], mode="interleaved")
    assert not phase_a.halted
    ledger = audit_ledger.AuditLedger(run_identity=run_identity,
                                      policy=policy)
    coordinator = eag.ExecutionAuditCoordinator(
        execution_journal=stack.engine.journal, ledger=ledger)
    delivery_a = coordinator.deliver()
    assert delivery_a.reconcile_status == "RECONCILED"
    snapshot_a = _capture(stack, ledger)
    phase_b = stack.composition.run([_bar("m-b2", 3, 3)],
                                    mode="interleaved")
    assert not phase_b.halted
    delivery_b = coordinator.deliver()
    assert delivery_b.reconcile_status == "RECONCILED"
    assert delivery_b.delivered_records > 0
    snapshot_full = _capture(stack, ledger)
    assert len(snapshot_full["aj"]) > len(snapshot_a["aj"])
    # фаза C — отдельная дельта для сценария кандидата N-07(v)
    # (третье поколение с последующим окном W-β на ack)
    phase_c = stack.composition.run([_bar("m-b3", 4, 4)],
                                    mode="interleaved")
    assert not phase_c.halted
    delivery_c = coordinator.deliver()
    assert delivery_c.reconcile_status == "RECONCILED"
    snapshot_c = _capture(stack, ledger)
    corpus = SimpleNamespace(
        name="main",
        run_identity=run_identity,
        audit_policy=policy,
        position_policy=stack.position_policy,
        execution_config=stack.execution_config,
        slot_identity=_stack_slot_identity(stack),
        rid=snapshot_full["rid"],
        # поколение 1 — фаза A; поколение 2 — дельта фазы B
        phase_a=SimpleNamespace(
            pj=tuple(snapshot_a["pj"]),
            ej=tuple(snapshot_a["ej"]),
            aj=tuple(snapshot_a["aj"]),
        ),
        phase_b_delta=SimpleNamespace(
            pj=tuple(snapshot_full["pj"][len(snapshot_a["pj"]):]),
            ej=tuple(snapshot_full["ej"][len(snapshot_a["ej"]):]),
            aj=tuple(snapshot_full["aj"][len(snapshot_a["aj"]):]),
        ),
        phase_c_delta=SimpleNamespace(
            pj=tuple(snapshot_c["pj"][len(snapshot_full["pj"]):]),
            ej=tuple(snapshot_c["ej"][len(snapshot_full["ej"]):]),
            aj=tuple(snapshot_c["aj"][len(snapshot_full["aj"]):]),
        ),
        all_records=SimpleNamespace(
            pj=tuple(snapshot_c["pj"]),
            ej=tuple(snapshot_c["ej"]),
            aj=tuple(snapshot_c["aj"]),
        ),
        confirmed_boundary_records=SimpleNamespace(
            pj=len(snapshot_full["pj"]),
            ej=len(snapshot_full["ej"]),
            aj=len(snapshot_full["aj"]),
        ),
        # записи подтверждённой границы по умолчанию (фаза A + дельта B)
        boundary_records=SimpleNamespace(
            pj=tuple(snapshot_full["pj"]),
            ej=tuple(snapshot_full["ej"]),
            aj=tuple(snapshot_full["aj"]),
        ),
        live_confirmed=snapshot_full["confirmed"],
        live_applied=snapshot_full["applied"],
        live_anchor=snapshot_full["anchor"],
        expected_incomplete_fills=0,
    )
    corpus.slot_identities = {corpus.rid: corpus.slot_identity}
    return corpus


def build_reset_corpus():
    """Корпус 2 (RESET-протокол): RESET_REQUESTED при закрытом окне →
    order_cancelled + reset_cancelled в EJ, position_reset_observation
    в PJ (position_cleared=False — легальный поднабор R1)."""
    run_identity = make_run_identity(
        execution_run_id="run_r6_replay_reset")
    policy = make_v2_policy()
    stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                     execution_enabled=True)
    result = stack.composition.run(
        [_bar("r-b0", 1, 1), _bar("r-b1", 2, 2)], mode="interleaved")
    assert not result.halted
    reset_event = make_reset_event("r-reset", INSTRUMENT_X, "run_x", 3,
                                   RESET_EVENT_TIME, 1)
    result = stack.composition.run(
        [reset_event, _bar("r-b2", 4, 4)], mode="interleaved")
    assert not result.halted
    ledger, _ = _deliver(stack, run_identity, policy)
    snapshot = _capture(stack, ledger)
    corpus = SimpleNamespace(
        name="reset",
        run_identity=run_identity,
        audit_policy=policy,
        position_policy=stack.position_policy,
        execution_config=stack.execution_config,
        slot_identity=_stack_slot_identity(stack),
        rid=snapshot["rid"],
        phase_a=SimpleNamespace(
            pj=tuple(snapshot["pj"]),
            ej=tuple(snapshot["ej"]),
            aj=tuple(snapshot["aj"]),
        ),
        phase_b_delta=SimpleNamespace(pj=(), ej=(), aj=()),
        boundary_records=SimpleNamespace(
            pj=tuple(snapshot["pj"]),
            ej=tuple(snapshot["ej"]),
            aj=tuple(snapshot["aj"]),
        ),
        all_records=SimpleNamespace(
            pj=tuple(snapshot["pj"]),
            ej=tuple(snapshot["ej"]),
            aj=tuple(snapshot["aj"]),
        ),
        live_confirmed=snapshot["confirmed"],
        live_applied=snapshot["applied"],
        live_anchor=snapshot["anchor"],
        expected_incomplete_fills=0,
    )
    corpus.slot_identities = {corpus.rid: corpus.slot_identity}
    return corpus


def build_k1_corpus():
    """Корпус 3 (окно сбоя E2/K1): fill_created в EJ; переход применён
    публичным vpm.apply (позиционное состояние — РОВНО из PJ);
    confirmed и applied водяные знаки НЕЗАВИСИМЫ (applied впереди
    confirmed — восстановление обоих независимо, R11)."""
    run_identity = make_run_identity(
        execution_run_id="run_r6_replay_k1")
    policy = make_v2_policy()
    stack = H75Stack(layout=[(INSTRUMENT_X, "run_x")],
                     execution_enabled=True)
    result = stack.composition.run(
        [_bar("k-b0", 1, 1), _bar("k-b1", 2, 2)], mode="interleaved")
    assert not result.halted
    from virtual_execution.pricing import BarEvidence
    rid = stack.primary_rid()
    event = _bar("k-b2", 3, 3)
    evidence = BarEvidence(
        event_id=event.event_id, event_type="BAR_CLOSED",
        instrument_id=event.instrument_id,
        execution_run_id=event.execution_run_id,
        stream_epoch=event.stream_epoch,
        sequence_number=event.sequence_number,
        event_time=event.event_time, source=event.source,
        state_version_after=4, bar=dict(event.payload["bar"]))
    outcome = stack.engine.fill_outstanding_orders(
        rid, evidence, stack.price_provider)[0]
    assert outcome.kind == "APPLY_OBLIGATION"
    stack.vpm.apply(outcome.signal, outcome.verdict,
                    outcome.execution_price, view=None)
    ledger, _ = _deliver(stack, run_identity, policy)
    snapshot = _capture(stack, ledger)
    kinds_ej = [r["kind"] for r in snapshot["ej"]]
    assert "fill_created" in kinds_ej
    corpus = SimpleNamespace(
        name="k1",
        run_identity=run_identity,
        audit_policy=policy,
        position_policy=stack.position_policy,
        execution_config=stack.execution_config,
        slot_identity=_stack_slot_identity(stack),
        rid=snapshot["rid"],
        phase_a=SimpleNamespace(
            pj=tuple(snapshot["pj"]),
            ej=tuple(snapshot["ej"]),
            aj=tuple(snapshot["aj"]),
        ),
        phase_b_delta=SimpleNamespace(pj=(), ej=(), aj=()),
        boundary_records=SimpleNamespace(
            pj=tuple(snapshot["pj"]),
            ej=tuple(snapshot["ej"]),
            aj=tuple(snapshot["aj"]),
        ),
        all_records=SimpleNamespace(
            pj=tuple(snapshot["pj"]),
            ej=tuple(snapshot["ej"]),
            aj=tuple(snapshot["aj"]),
        ),
        live_confirmed=snapshot["confirmed"],
        live_applied=snapshot["applied"],
        live_anchor=snapshot["anchor"],
        expected_incomplete_fills=1,
    )
    corpus.slot_identities = {corpus.rid: corpus.slot_identity}
    return corpus


@pytest.fixture(scope="session")
def corpus_main():
    return build_main_corpus()


@pytest.fixture(scope="session")
def corpus_reset():
    return build_reset_corpus()


@pytest.fixture(scope="session")
def corpus_k1():
    return build_k1_corpus()


# --- fixtures хранилища/циклов (прецедент R5; единая изоляция) --------------

@pytest.fixture()
def fake_api():
    return FakeWindowsApi()


@pytest.fixture()
def storage_scope(tmp_path, monkeypatch):
    """Изолированная область хранилища одного теста (прецедент R3/R4/R5;
    H76-TEST-HARNESS-CORRECTION-01)."""
    monkeypatch.chdir(tmp_path)
    if os.name == "nt":
        _r5_conftest._require_windows_tmp_on_c_drive(tmp_path)
    counter = {"next": 0}

    def _make_root(name="r6-storage"):
        counter["next"] += 1
        return _r5_conftest._isolated_storage_root(tmp_path, name,
                                                   counter["next"])

    return _make_root


@pytest.fixture()
def make_storage(storage_scope, fake_api):
    from durable_persistence.storage.initialize import INITIALIZE_NEW
    from durable_persistence.storage.initialize import init_storage

    def _make(name="r6-storage"):
        directory = storage_scope(name)
        return init_storage(directory, mode=INITIALIZE_NEW, api=fake_api)

    return _make


@pytest.fixture()
def make_cycle(make_storage, fake_api):
    """Фабрика полного цикла: хранилище + три журнала-double +
    JournalSources + store'ы + координатор (прецедент conftest R5)."""
    from durable_persistence.flush import (
        AckStore, FlushCoordinator, JournalSources, MetadataStore,
        SegmentStore)

    def _make(name="r6-storage"):
        root = make_storage(name)
        journals = {key: _r5_conftest.SimpleJournal(key)
                    for key in ("pj", "ej", "aj")}
        sources = JournalSources(
            pj=journals["pj"], ej=journals["ej"], aj=journals["aj"])
        cycle = SimpleNamespace()
        cycle.root = root
        cycle.root_path = root.path
        cycle.api = fake_api
        cycle.journals = journals
        cycle.sources = sources
        cycle.segment_store = SegmentStore(root, api=fake_api)
        cycle.metadata_store = MetadataStore(root, api=fake_api)
        cycle.ack_store = AckStore(root, api=fake_api)
        cycle.coordinator = FlushCoordinator(
            root,
            segment_store=cycle.segment_store,
            metadata_store=cycle.metadata_store,
            ack_store=cycle.ack_store,
            journal_sources=sources,
        )
        cycle.last_confirmed = {"pj": -1, "ej": -1, "aj": -1}
        cycle.generations = 0
        return cycle

    return _make


def flush_suffix(cycle):
    """ОДИН полный flush-цикл R4 над текущими дельтами журналов-double
    (публичный FlushCoordinator; пустые suffix — carry-forward)."""
    result = cycle.coordinator.flush(
        suffix_pj=cycle.sources.suffix_after(
            "pj", last_confirmed_index=cycle.last_confirmed["pj"]),
        suffix_ej=cycle.sources.suffix_after(
            "ej", last_confirmed_index=cycle.last_confirmed["ej"]),
        suffix_aj=cycle.sources.suffix_after(
            "aj", last_confirmed_index=cycle.last_confirmed["aj"]),
    )
    for key, envelopes in result.segments.items():
        if envelopes:
            cycle.last_confirmed[key] = envelopes[-1].last_record_index
    cycle.generations += 1
    return result


def build_confirmed_storage(make_cycle, corpus, *,
                            single_generation=False,
                            extra_delta=None):
    """Подтверждённое хранилище из РЕАЛЬНЫХ записей корпуса: поколение 1
    — фаза A; поколение 2 — дельта фазы B (если задана и не пуста);
    extra_delta — дополнительная дельта ещё одного поколения (для
    сценария кандидата N-07(v)). single_generation=True — ВСЯ история
    границы (boundary_records) в одном поколении (K=1; для отравлений
    R6-уровня с перезаписью цепочки)."""
    cycle = make_cycle()
    if single_generation:
        records_by_key = getattr(corpus, "boundary_records", None)
        if records_by_key is None:
            records_by_key = corpus.all_records
        for key in ("pj", "ej", "aj"):
            records = getattr(records_by_key, key)
            if records:
                cycle.journals[key].extend_records(records)
        flush_suffix(cycle)
        return cycle
    for key in ("pj", "ej", "aj"):
        records = getattr(corpus.phase_a, key)
        if records:
            cycle.journals[key].extend_records(records)
    flush_suffix(cycle)
    deltas = [corpus.phase_b_delta]
    if extra_delta is not None:
        deltas.append(extra_delta)
    for delta in deltas:
        has_delta = any(getattr(delta, key)
                        for key in ("pj", "ej", "aj"))
        if has_delta:
            for key in ("pj", "ej", "aj"):
                records = getattr(delta, key)
                if records:
                    cycle.journals[key].extend_records(records)
            flush_suffix(cycle)
    return cycle


def run_r5(cycle):
    """run_recovery над хранилищем цикла (read-only; seam R2)."""
    return run_recovery(cycle.root_path, RECOVER_EXISTING,
                        api=cycle.api)


def build_composition(corpus):
    """Свежая владельческая композиция под восстановление корпуса
    (PD-13/L2-механизм композиции [ФАКТ virtual_execution/engine.py:
    174-176]:
      * vpm/ledger — созданные ПУСТЫМИ объекты слоёв (их recover()
        реплеируют собственные PJ/AJ после restore);
      * execution_journal — созданный ПУСТЫМ ExecutionJournal;
      * engine_factory — владельческая фабрика: строит движок НАД
        УЖЕ ВОССТАНОВЛЕННЫМ EJ (движок над пустым журналом стартует
        RECOVERED_EMPTY и его recover() идемпотентно no-op; движок над
        восстановленным непустым EJ стартует UNRECOVERED и recover()
        исполняет полный replay реестров; никакой приватной
        реинъекции — restore_records/C-1);
      * engine и vpm связаны штатной владельческой связкой
        VpmPositionStateSource (движок восстанавливает РОВНО
        собственный EJ; vpm.recover() движок НЕ вызывает —
        BOUNDARIES §2.1)."""
    vpm = vp.VirtualPositionManager(policy=corpus.position_policy)
    execution_journal = ve.ExecutionJournal()

    def engine_factory(journal):
        return ve.ExecutionEngine(
            policy=corpus.position_policy,
            config=corpus.execution_config,
            state_source=VpmPositionStateSource(vpm),
            journal=journal)

    ledger = audit_ledger.AuditLedger(
        run_identity=corpus.run_identity, policy=corpus.audit_policy,
        journal=audit_ledger.AuditJournal())
    return SimpleNamespace(vpm=vpm, ledger=ledger,
                           execution_journal=execution_journal,
                           engine_factory=engine_factory)


def replay_anchors(corpus):
    """Якоря композиции владельца для run_replay (конфигурация запуска)."""
    return {
        "execution_config_sha256":
            corpus.execution_config.execution_config_sha256,
        "audit_config_sha256": corpus.audit_policy.audit_config_sha256,
        "run_spec_sha256": corpus.run_identity.run_identity_sha256,
    }


def run_r6_replay(recovery_report, corpus, composition=None, *,
                  anchor_overrides=None, slot_identities=None):
    """run_replay над отчётом R5 со свежей композицией владельца
    (якоря — конфигурация запуска корпуса; переопределения — для
    негативных тестов config identity)."""
    if composition is None:
        composition = build_composition(corpus)
    anchors = replay_anchors(corpus)
    if anchor_overrides:
        anchors.update(anchor_overrides)
    if slot_identities is None:
        slot_identities = corpus.slot_identities
    return run_replay(
        recovery_report,
        vpm=composition.vpm,
        ledger=composition.ledger,
        execution_journal=composition.execution_journal,
        engine_factory=composition.engine_factory,
        execution_config_sha256=anchors["execution_config_sha256"],
        audit_config_sha256=anchors["audit_config_sha256"],
        run_spec_sha256=anchors["run_spec_sha256"],
        slot_identities=slot_identities,
    )


# --- fixtures-хелперы для тестов (функции conftest недоступны напрямую) ----

@pytest.fixture()
def r5_runner():
    return run_r5


@pytest.fixture()
def build_storage(make_cycle):
    def _build(corpus, **kwargs):
        return build_confirmed_storage(make_cycle, corpus, **kwargs)
    return _build


@pytest.fixture()
def composition_factory():
    return build_composition


@pytest.fixture()
def replay_runner():
    return run_r6_replay


@pytest.fixture()
def r6_helpers():
    """Хелперы harness R6 (коррупторы/снапшоты — ТОЛЬКО тестовый код)."""
    return SimpleNamespace(
        tree_snapshot=tree_snapshot,
        write_raw=write_raw,
        drop_final_newline=_r5_conftest.drop_final_newline,
        JOURNAL_DIRNAME_BY_KEY=JOURNAL_DIRNAME_BY_KEY,
        poison_journal_records=poison_journal_records,
        substitute_payload_value=substitute_payload_value,
        substitute_first_numeric=substitute_first_numeric,
        swap_record_payloads=swap_record_payloads,
        compute_segment_digest=compute_segment_digest,
        canonical_sha256=canonical_sha256,
    )


def substitute_first_numeric(records, position):
    """Детерминированная подмена ПЕРВОГО числового поля (рекурсивный
    обход payload; словари parsed-JSON сохраняют порядок вставки) —
    record_sha256 записи НЕ пересчитывается (stale-хеш ловится гейтом
    N5; R-01/R-03)."""
    payload = records[position]["payload"]

    def substitute(obj):
        if isinstance(obj, dict):
            for key, value in obj.items():
                if isinstance(value, (int, float)) and \
                        not isinstance(value, bool):
                    obj[key] = value + 1
                    return True
            for value in obj.values():
                if substitute(value):
                    return True
        elif isinstance(obj, list):
            for item in obj:
                if substitute(item):
                    return True
        return False

    assert substitute(payload), "payload не содержит числового поля"
    return records


# --- отравители R6-уровня (ТОЛЬКО тестовый код; самосогласованная ------
# --- перезапись цепочки segment → metadata → ack одного поколения; -----
# --- хранилище остаётся N0–N4-валидным — дефект ловит ТОЛЬКО N5) --------

def _load_document(root_path, *parts):
    raw = read_raw(root_path, *parts)
    return parse_canonical_bytes(raw)


def _write_canonical(root_path, *parts, document):
    write_raw(root_path, *parts, payload=canonical_bytes(document))


def _rewrite_segment(root_path, key, generation, records):
    """Перезапись сегмента поколения generation с новыми records:
    огибающие поля, segment_digest (композиция источника — та же
    формула R4) и штамп H2 пересчитываются (самосогласованный
    сегмент)."""
    from durable_persistence.flush.boundaries import segment_name
    name = segment_name(generation, 1)
    document = _load_document(
        root_path, "journals", JOURNAL_DIRNAME_BY_KEY[key], name)
    document = dict(document)
    document["records"] = [jsonable_copy_plain(r) for r in records]
    document["record_count"] = len(records)
    document["first_record_index"] = records[0]["record_index"]
    document["last_record_index"] = records[-1]["record_index"]
    document["first_record_sha256"] = records[0]["record_sha256"]
    document["last_record_sha256"] = records[-1]["record_sha256"]
    document["segment_digest"] = compute_segment_digest(key, records)
    document = stamp_document(document)
    _write_canonical(root_path, "journals", JOURNAL_DIRNAME_BY_KEY[key],
                     name, document=document)
    return document


def jsonable_copy_plain(value):
    from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.immutability \
        import jsonable_copy
    return jsonable_copy(value)


def _rewrite_metadata_for_segment(root_path, generation, key, digest,
                                  last_record_index):
    """Перезапись перечня сегмента в metadata(generation) (закрытая
    схема metadata v1; prev_metadata_sha256 последующего поколения
    обновляется вызывающим кодом при наличии)."""
    from durable_persistence.flush.boundaries import metadata_name
    name = metadata_name(generation)
    document = _load_document(root_path, "metadata", name)
    entry = document["journals"][key]
    segments = entry["segments"]
    assert segments, "переписываемый metadata обязан нести сегмент"
    segments[0]["segment_digest"] = digest
    entry["last_segment_digest"] = digest
    entry["last_record_index"] = last_record_index
    _write_canonical(root_path, "metadata", name, document=document)
    return document


def _rewrite_ack(root_path, generation, *, metadata_content_sha256,
                 boundary_updates):
    """Перезапись ack(generation): metadata_content_sha256 и (при
    необходимости) confirmed_boundary; prev_ack_sha256 последующего
    ack обновляется вызывающим кодом при наличии."""
    from durable_persistence.flush.boundaries import ack_name
    name = ack_name(generation)
    document = _load_document(root_path, "acks", name)
    document = dict(document)
    document["metadata_content_sha256"] = metadata_content_sha256
    for key, (last_index, last_digest) in boundary_updates.items():
        boundary = document["confirmed_boundary"][key]
        boundary["last_record_index"] = last_index
        boundary["last_segment_digest"] = last_digest
    _write_canonical(root_path, "acks", name, document=document)
    return document


def poison_journal_records(cycle, key, mutator):
    """Отравление записей подтверждённого поколения 1 журнала key с
    самосогласованной перезаписью цепочки (segment → metadata(1) →
    ack(1)). Хранилище остаётся валидным для N0–N4 R5 (перечни/байнды/
    границы/segment_digest сходятся); дефект (подмена содержимого/
    порядка) ловится ТОЛЬКО гейтом N5 (per-record record_sha256 /
    смежность restore). K обязан быть равен 1."""
    assert cycle.generations == 1
    root_path = cycle.root_path
    segment = _load_document(
        root_path, "journals", JOURNAL_DIRNAME_BY_KEY[key],
        _segment_name_of(cycle, key, 1))
    records = mutator([dict(r) for r in segment["records"]])
    new_segment = _rewrite_segment(root_path, key, 1, records)
    metadata = _rewrite_metadata_for_segment(
        root_path, 1, key, new_segment["segment_digest"],
        new_segment["last_record_index"])
    _rewrite_ack(
        root_path, 1,
        metadata_content_sha256=canonical_sha256(metadata),
        boundary_updates={
            key: (new_segment["last_record_index"],
                  new_segment["segment_digest"]),
        })


def _segment_name_of(cycle, key, generation):
    from durable_persistence.flush.boundaries import segment_name
    return segment_name(generation, 1)


def substitute_payload_value(records, position, field_chain, new_value):
    """Подмена значения ВНУТРИ payload записи (record_sha256 записи НЕ
    пересчитывается — stale-хеш ловится гейтом N5; R-01/R-03)."""
    payload = records[position]["payload"]
    target = payload
    for field in field_chain[:-1]:
        target = target[field]
    target[field_chain[-1]] = new_value
    return records


def swap_record_payloads(records, position_a, position_b):
    """Перестановка содержимого двух записей БЕЗ перенумерации
    record_index (исходный порядок EJ нарушен; record_sha256 остаётся
    у «чужого» содержимого — ловится гейтом N5; никакой пересортировки
    restore не выполняет)."""
    a = dict(records[position_a])
    b = dict(records[position_b])
    ia = a["record_index"]
    a["record_index"] = b["record_index"]
    b["record_index"] = ia
    records[position_a] = b
    records[position_b] = a
    return records
