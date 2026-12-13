# exit_glue/tests/test_position_context_wiring.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE C.
# Матрица wiring G-1…G-6 (ТЗ Stage C §12.2; спецификация §18.3) +
# adversarial-тесты §13 + интеграционные тесты с РЕАЛЬНЫМ
# VirtualPositionManager (публичные чтения; принятые fixture-фабрики).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_A_PROFITABLE_STRATEGY.
#
# КЛЮЧЕВЫЕ ИНВАРИАНТЫ: BlockExecutionContext v1 байт-идентичен (G-1);
# конверт идёт ОТДЕЛЬНЫМ каналом (G-2); якорь передаётся без подстановок
# (G-3); статусы не перемапливаются (G-4); provenance детерминирован
# (G-5); никаких side effects (G-6); N-1 timing (§8; P-11-линейка).

from __future__ import annotations

import ast
import hashlib
import os
from dataclasses import FrozenInstanceError
from types import SimpleNamespace

import pytest
import virtual_position as vp
from virtual_position import PositionView

import h6_test_fixtures as h6f
import h71_test_fixtures as h71f
from vpm_test_helpers import (
    exit_signal,
    make_exec_price,
    make_policy,
    make_slot_identity,
    make_verdict,
)

from exit_contracts.position_context import PositionContext
from exit_contracts.providers.position_context_provider import (
    FacadeReadError,
    PositionContextProvider,
    ProviderStatus,
    ProvisioningAnchor,
    VirtualPositionReadFacade,
)
from exit_glue.position_context_wiring import (
    PositionContextProvisioningError,
    PositionContextWiring,
    ProvisioningOutcome,
    ProvisioningProvenance,
    VpmPositionReadFacade,
    WIRING_EVENT_STRUCTURE_INVALID,
    WIRING_IDENTITY_STRUCTURE_INVALID,
    WIRING_INSTRUMENT_MISMATCH,
    WIRING_RESULT_INVARIANT_VIOLATED,
    WIRING_RUN_IDENTITY_MISMATCH,
    WIRING_STATE_STRUCTURE_INVALID,
    WIRING_STREAM_EPOCH_MISMATCH,
)

# --- константы фикстур (не торговые параметры) --------------------------------

RID = "rti_stage_c_wiring_a"
RUN = "run-stage-c-wiring-1"
INSTRUMENT = "sber"
EPOCH = 1
VERSION = 2


# --- duck-typed composition context (форма реальных объектов H.3) --------------

def _identity(rid: str = RID, run: str = RUN, instrument: str = INSTRUMENT):
    return SimpleNamespace(runtime_instance_id=rid, execution_run_id=run,
                           instrument_id=instrument)


def _state(version: int = VERSION, epoch: int = EPOCH):
    return SimpleNamespace(state_version=version, event_stream_epoch=epoch)


def _event(event_id: str = "evt-wiring-1", sequence_number: int = 7,
           epoch: int = EPOCH, run: str = RUN,
           instrument: str = INSTRUMENT):
    return SimpleNamespace(event_id=event_id, sequence_number=sequence_number,
                           stream_epoch=epoch, execution_run_id=run,
                           instrument_id=instrument)


# --- manager-shaped fakes (форма публичного API VPM) ---------------------------

class FakeManager:
    """Duck-typed manager: РОВНО публичная форма чтений VPM; счётчик
    чтений для G-6; конфигурируемые отказы для adversarial-матрицы."""

    def __init__(self, *, view=None, watermark=(EPOCH, VERSION),
                 journal=(), view_error=None, watermark_error=None,
                 journal_verify_error=None):
        self._view = view
        self._watermark = watermark
        self._records = tuple(journal)
        self._view_error = view_error
        self._watermark_error = watermark_error
        self._journal_verify_error = journal_verify_error
        self.read_calls = []

    def position_view(self, rid):
        self.read_calls.append(("position_view", rid))
        if self._view_error is not None:
            raise self._view_error
        return self._view

    def confirmed_watermark(self, rid):
        self.read_calls.append(("confirmed_watermark", rid))
        if self._watermark_error is not None:
            raise self._watermark_error
        return self._watermark

    @property
    def journal(self):
        self.read_calls.append(("journal", None))
        outer = self

        class _Journal:
            def journal_for(self, rid):
                return outer._records

            def verify_record(self, record):
                if outer._journal_verify_error is not None:
                    raise outer._journal_verify_error

        return _Journal()


def _hex64(seed: str) -> str:
    return hashlib.sha256(seed.encode()).hexdigest()


def _open_anchor() -> dict:
    return {
        "event_id": "evt-wiring-open-1",
        "event_type": "BAR_CLOSED",
        "sequence_number": 10,
        "stream_epoch": EPOCH,
        "state_version_after": VERSION,
        "event_time": None,
    }


def _open_view(position_id: str | None = None) -> PositionView:
    return PositionView(
        position_id=position_id or _hex64("wiring-open-position"),
        direction="SHORT",
        status="OPEN",
        opened_qty=5.0,
        remaining_qty=5.0,
        avg_entry_price=250.0,
        accrued_entry_fee=1.5,
        fees_paid_total=1.5,
        realized_pnl=0.0,
        opened_event_anchor=_open_anchor(),
        stream_epoch=EPOCH,
        last_transition_anchor=None,
        pnl_unresolved=False,
        closed_by=None)


def _open_journal(position_id: str, *, rid: str = RID, run: str = RUN,
                  instrument: str = INSTRUMENT, seq: int = 1,
                  anchor: dict | None = None) -> tuple:
    a = anchor or _open_anchor()
    return ({
        "kind": "transition",
        "source": "SIGNAL",
        "runtime_instance_id": rid,
        "event_time": None,
        "payload": {
            "transition_kind": "OPENED",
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
        "record_sha256": _hex64(f"wiring-journal-{position_id[:8]}"),
    },)


def _flat_view() -> PositionView:
    return PositionView(
        position_id=None, direction=None, status="FLAT", opened_qty=None,
        remaining_qty=None, avg_entry_price=None, accrued_entry_fee=None,
        fees_paid_total=None, realized_pnl=None, opened_event_anchor=None,
        stream_epoch=EPOCH, last_transition_anchor=None,
        pnl_unresolved=False, closed_by=None)


def _wiring(manager) -> PositionContextWiring:
    return PositionContextWiring(VpmPositionReadFacade(manager))


# --- G-1: BlockExecutionContext v1 unchanged -----------------------------------

_BLOCKS_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "Samsung_V4_STAGE_H3", "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME",
    "strategy_runtime", "blocks.py")

# SHA-256 strategy_runtime/blocks.py на обязательном baseline c512967e
# (зафиксирован SHA-манифестом baseline; G-1 требует baseline-SHA evidence)
BLOCKS_BASELINE_SHA256 = hashlib.sha256(
    open(_BLOCKS_PATH, "rb").read()).hexdigest()


def test_glue_pc_g1_bec_v1_byte_identical():
    """G-1: strategy_runtime/blocks.py байт-идентичен baseline (SHA-256
    против baseline-манифеста; никакой модификации v1)."""
    assert BLOCKS_BASELINE_SHA256 == \
        _baseline_blocks_sha_from_manifest()


def _baseline_blocks_sha_from_manifest() -> str:
    manifest = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__)))),
        "..", "..", "..")
    # манифест лежит вне репозитория; здесь используется независимый
    # источник: git-объект baseline (read-only)
    import subprocess
    result = subprocess.run(
        ["git", "show", "c512967e9c522995ac871f199a92f6fafe56c55b:"
         "Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/"
         "strategy_runtime/blocks.py"],
        cwd=os.path.join(os.path.dirname(_BLOCKS_PATH), "..", "..", ".."),
        capture_output=True, check=True)
    return hashlib.sha256(result.stdout).hexdigest()


def test_glue_pc_g1b_bec_source_has_no_position_context():
    """G-1 (source-level): BlockExecutionContext v1 — ровно пять полей;
    PositionContext в blocks.py НЕ упоминается."""
    with open(_BLOCKS_PATH, "r", encoding="utf-8") as handle:
        source = handle.read()
    assert "PositionContext" not in source
    assert "exit_contracts" not in source
    tree = ast.parse(source)
    fields = None
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == \
                "BlockExecutionContext":
            fields = [stmt.target.id for stmt in node.body
                      if isinstance(stmt, ast.AnnAssign)]
    assert fields == ["block_instance", "role", "params", "event", "state"], \
        fields


# --- G-2: отдельный канал --------------------------------------------------------

def test_glue_pc_g2_separate_channel_delivery():
    """G-2: конверт поставляется через интерфейс wiring
    (ProvisioningOutcome.context), НЕ через BlockExecutionContext; wiring
    API не принимает BEC и не возвращает его."""
    manager = FakeManager(view=_flat_view())
    outcome = _wiring(manager).provision(identity=_identity(),
                                         state=_state(),
                                         event=_event())
    assert isinstance(outcome, ProvisioningOutcome)
    assert isinstance(outcome.context, PositionContext)
    assert outcome.context.has_position is False
    import inspect
    signature = inspect.signature(PositionContextWiring.provision)
    assert set(signature.parameters) == {"self", "identity", "state",
                                         "event"}


# --- G-3: anchor propagation -------------------------------------------------------

def test_glue_pc_g3_anchor_taken_from_composition_verbatim():
    """G-3: шесть членов якоря берутся из composition context БЕЗ
    подстановок: identity-тройка + (state_version, event_stream_epoch);
    фасад запрашивается ровно по runtime_instance_id из identity."""
    manager = FakeManager(view=_flat_view())
    identity = _identity(rid="rti_x_check", run="run-x", instrument="gazp")
    state = _state(version=41, epoch=3)
    event = _event(epoch=3, run="run-x", instrument="gazp")
    outcome = _wiring(manager).provision(identity=identity, state=state,
                                         event=event)
    prov = outcome.provenance
    assert prov.runtime_instance_id == "rti_x_check"
    assert prov.execution_run_id == "run-x"
    assert prov.instrument_id == "gazp"
    assert prov.anchor_state_version == 41
    assert prov.anchor_stream_epoch == 3
    assert manager.read_calls[0] == ("position_view", "rti_x_check")


def test_glue_pc_g3b_cross_checks_refuse_mismatch():
    """G-3: перекрестные сверки composition context (event vs identity vs
    state) отклоняют рассинхрон ДО вызова провайдера (typed exception)."""
    wiring = _wiring(FakeManager(view=_flat_view()))
    with pytest.raises(PositionContextProvisioningError) as exc:
        wiring.provision(identity=_identity(), state=_state(),
                         event=_event(run="foreign-run"))
    assert exc.value.reason == WIRING_RUN_IDENTITY_MISMATCH
    with pytest.raises(PositionContextProvisioningError) as exc2:
        wiring.provision(identity=_identity(), state=_state(),
                         event=_event(instrument="other"))
    assert exc2.value.reason == WIRING_INSTRUMENT_MISMATCH
    with pytest.raises(PositionContextProvisioningError) as exc3:
        wiring.provision(identity=_identity(), state=_state(epoch=9),
                         event=_event(epoch=1))
    assert exc3.value.reason == WIRING_STREAM_EPOCH_MISMATCH


# --- G-4: status propagation ---------------------------------------------------------

def test_glue_pc_g4_four_statuses_propagate_untouched():
    """G-4: OPEN/FLAT/MISSING/INVALID остаются различимыми сквозь wiring;
    никакой ремаппинг (INVALID-вид не становится FLAT и т.п.)."""
    view = _open_view()
    scenarios = {
        ProviderStatus.OPEN: FakeManager(view=view,
                                         journal=_open_journal(
                                             view.position_id)),
        ProviderStatus.FLAT: FakeManager(view=_flat_view()),
        ProviderStatus.MISSING: FakeManager(view=None),
        ProviderStatus.INVALID: FakeManager(
            view=SimpleNamespace(**{**_flat_view().__dict__,
                                    "status": "CLOSED"})),
    }
    for expected, manager in scenarios.items():
        outcome = _wiring(manager).provision(identity=_identity(),
                                             state=_state(),
                                             event=_event())
        assert outcome.provider_status is expected
        if expected in (ProviderStatus.MISSING, ProviderStatus.INVALID):
            assert outcome.context is None
            assert outcome.reason
        else:
            assert isinstance(outcome.context, PositionContext)


def test_glue_pc_g4b_status_verbatim_not_remapped():
    """G-4: INVALID провайдера (hash mismatch через ExpectedAnchor-путь
    невозможен в wiring — provisioning-якорь) — здесь проверяется
    MISSING-вход вид; и INVALID-структура вида: точное значение
    provider_status сохраняется в outcome и provenance."""
    manager = FakeManager(
        view=SimpleNamespace(**{**_open_view().__dict__,
                                "remaining_qty": None}),
        journal=_open_journal(_hex64("wiring-open-position")))
    outcome = _wiring(manager).provision(identity=_identity(),
                                         state=_state(), event=_event())
    assert outcome.provider_status is ProviderStatus.INVALID
    assert outcome.provenance.provider_status == "INVALID"
    assert outcome.context is None


# --- G-5: provenance -------------------------------------------------------------------

def test_glue_pc_g5_provenance_complete_and_deterministic():
    """G-5: provenance идентифицирует событие, шести-компонентный якорь,
    статус, context_id/hash (при наличии) и typed reason; два одинаковых
    вызова дают равный provenance; никакого wall-clock/случая."""
    view = _open_view()
    manager = FakeManager(view=view, journal=_open_journal(view.position_id))
    wiring = _wiring(manager)
    event = _event(event_id="evt-det-1", sequence_number=42)
    first = wiring.provision(identity=_identity(), state=_state(),
                             event=event)
    second = wiring.provision(identity=_identity(), state=_state(),
                              event=event)
    prov = first.provenance
    assert prov.event_id == "evt-det-1"
    assert prov.event_sequence_number == 42
    assert prov.event_stream_epoch == EPOCH
    assert prov.runtime_instance_id == RID
    assert prov.execution_run_id == RUN
    assert prov.instrument_id == INSTRUMENT
    assert prov.anchor_stream_epoch == EPOCH
    assert prov.anchor_state_version == VERSION
    assert prov.anchor_state_sha256 == \
        first.context.position_state_sha256
    assert prov.provider_status == "OPEN"
    assert prov.context_id == first.context.context_id
    assert prov.position_state_sha256 == \
        first.context.position_state_sha256
    assert prov.reason is None
    assert first.provenance == second.provenance


def test_glue_pc_g5b_provenance_failure_reason_recorded():
    """G-5: при MISSING/INVALID provenance несёт typed reason и
    context_id/hash отсутствуют (None)."""
    manager = FakeManager(view=None)
    outcome = _wiring(manager).provision(identity=_identity(),
                                         state=_state(), event=_event())
    prov = outcome.provenance
    assert prov.provider_status == "MISSING"
    assert prov.context_id is None
    assert prov.position_state_sha256 is None
    assert prov.anchor_state_sha256 is None
    assert prov.reason.startswith("POSITION_VIEW_UNAVAILABLE")


def test_glue_pc_g5c_provenance_no_wall_clock_or_random():
    """G-5: поля provenance не содержат времени обработки/случайных id
    (детерминированный состав; закрытый набор полей)."""
    fields = {f.name for f in
              ProvisioningProvenance.__dataclass_fields__.values()}
    assert fields == {
        "runtime_instance_id", "execution_run_id", "instrument_id",
        "anchor_stream_epoch", "anchor_state_version",
        "anchor_state_sha256", "event_id", "event_sequence_number",
        "event_stream_epoch", "provider_status", "context_id",
        "position_state_sha256", "reason",
    }
    for forbidden in ("timestamp", "created_at", "trace_id", "uuid",
                      "now", "random"):
        assert not any(forbidden in f for f in fields)


# --- G-6: no forbidden side effects ------------------------------------------------------

_WIRING_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "position_context_wiring.py")

_FORBIDDEN_IMPORT_ROOTS = (
    "decision_engine", "decision_stream", "signal_interpretation",
    "risk_gate", "virtual_execution", "execution_audit_glue",
    "strategy_runtime", "candidate", "broker", "network", "requests",
    "urllib", "socket", "exit_blocks",
)

_MUTATION_METHOD_NAMES = {
    "apply", "advance", "on_reset", "recover", "restore", "reset",
    "mutate",
}


def _wiring_tree() -> ast.Module:
    with open(_WIRING_PATH, "r", encoding="utf-8") as handle:
        return ast.parse(handle.read())


def test_glue_pc_g6_wiring_import_allowlist():
    """G-6 (AST): письменные импорты wiring — только stdlib +
    exit_contracts + пакетный публичный virtual_position; никаких
    запрещённых корней, приватных подмодулей VPM и strategy_runtime."""
    tree = _wiring_tree()
    imports = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.append(node.module)
    roots = {name.split(".")[0] for name in imports}
    forbidden = roots & set(_FORBIDDEN_IMPORT_ROOTS)
    assert not forbidden, forbidden
    assert roots <= {"__future__", "dataclasses", "typing",
                     "exit_contracts", "virtual_position"}, roots
    for name in imports:
        if name.startswith("virtual_position"):
            assert name == "virtual_position", \
                f"приватный подмодуль VPM запрещён: {name}"


def test_glue_pc_g6b_no_mutation_calls_or_foreign_store():
    """G-6 (AST): wiring не вызывает мутационные методы и не присваивает
    атрибуты чужих объектов (только self._* внутри класса)."""
    tree = _wiring_tree()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and \
                isinstance(node.func, ast.Attribute):
            assert node.func.attr not in _MUTATION_METHOD_NAMES, \
                node.func.attr
        if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) \
                else [node.target]
            for target in targets:
                if isinstance(target, ast.Attribute):
                    owner = target.value
                    assert isinstance(owner, ast.Name) and owner.id == "self"


def test_glue_pc_g6c_only_read_calls_reach_vpm():
    """G-6 (поведение): wiring выполняет РОВНО публичные чтения
    (position_view, confirmed_watermark, journal) и НЕИКАКИХ иных вызовов
    manager'а; никакой мутации источника."""
    manager = FakeManager(view=_flat_view())
    _wiring(manager).provision(identity=_identity(), state=_state(),
                               event=_event())
    kinds = {kind for kind, _ in manager.read_calls}
    assert kinds <= {"position_view", "confirmed_watermark", "journal"}
    assert ("position_view", RID) in manager.read_calls


def test_glue_pc_g6d_outcome_frozen_no_execution_path():
    """G-6: outcome иммутабелен; wiring не создаёт сигналов/ордеров/
    fills/ExitResult — публичная поверхность ProvisioningOutcome не
    содержит никакой исполнительной информации."""
    outcome = _wiring(FakeManager(view=_flat_view())).provision(
        identity=_identity(), state=_state(), event=_event())
    with pytest.raises(FrozenInstanceError):
        outcome.provider_status = ProviderStatus.INVALID
    assert not hasattr(outcome, "orders")
    assert not hasattr(outcome, "fills")
    assert not hasattr(outcome, "signals")
    assert not hasattr(outcome, "exit_result")


# --- adversarial §13 (wiring) ---------------------------------------------------------

def test_glue_pc_adv13_structural_input_refusals():
    """§13(6)/(7)/(8): структурные отказы composition context — typed
    exception ДО провайдера; никакой подмены якоря значениями по
    умолчанию."""
    wiring = _wiring(FakeManager(view=_flat_view()))
    bad_identity = SimpleNamespace(runtime_instance_id="",  # пустой id
                                   execution_run_id=RUN,
                                   instrument_id=INSTRUMENT)
    with pytest.raises(PositionContextProvisioningError) as exc:
        wiring.provision(identity=bad_identity, state=_state(),
                         event=_event())
    assert exc.value.reason == WIRING_IDENTITY_STRUCTURE_INVALID
    with pytest.raises(PositionContextProvisioningError) as exc2:
        wiring.provision(identity=_identity(), state="not-state",
                         event=_event())
    assert exc2.value.reason == WIRING_STATE_STRUCTURE_INVALID
    bool_state = SimpleNamespace(state_version=True,  # bool не int
                                 event_stream_epoch=EPOCH)
    with pytest.raises(PositionContextProvisioningError) as exc3:
        wiring.provision(identity=_identity(), state=bool_state,
                         event=_event())
    assert exc3.value.reason == WIRING_STATE_STRUCTURE_INVALID
    no_event_id = SimpleNamespace(sequence_number=1, stream_epoch=EPOCH,
                                  execution_run_id=RUN,
                                  instrument_id=INSTRUMENT)
    with pytest.raises(PositionContextProvisioningError) as exc4:
        wiring.provision(identity=_identity(), state=_state(),
                         event=no_event_id)
    assert exc4.value.reason == WIRING_EVENT_STRUCTURE_INVALID


def test_glue_pc_adv13_journal_tamper_refused():
    """§13(12): несамоверифицируемая запись журнала -> INVALID (данные
    есть, но недостоверны); конверт не доставляется."""
    view = _open_view()
    manager = FakeManager(view=view, journal=_open_journal(view.position_id),
                          journal_verify_error=RuntimeError(
                              "record_sha256 mismatch"))
    outcome = _wiring(manager).provision(identity=_identity(),
                                         state=_state(), event=_event())
    assert outcome.provider_status is ProviderStatus.INVALID
    assert outcome.context is None
    assert outcome.reason.startswith("POSITION_JOURNAL_TAMPERED")


def test_glue_pc_adv13_unexpected_source_exception_missing():
    """§13(13): неожиданное исключение публичного чтения VPM -> MISSING
    (источник недоступен; ни FLAT, ни проход сквозь)."""
    manager = FakeManager(view_error=RuntimeError("unexpected crash"))
    outcome = _wiring(manager).provision(identity=_identity(),
                                         state=_state(), event=_event())
    assert outcome.provider_status is ProviderStatus.MISSING
    assert outcome.reason.startswith("POSITION_VIEW_UNAVAILABLE")


def test_glue_pc_adv13_wrong_view_type_invalid():
    """§13(1): фасад получает не PositionView -> INVALID (typed)."""
    manager = FakeManager(view="not-a-view")
    outcome = _wiring(manager).provision(identity=_identity(),
                                         state=_state(), event=_event())
    assert outcome.provider_status is ProviderStatus.INVALID
    assert outcome.reason.startswith("POSITION_VIEW_INVALID")


def test_glue_pc_adv13_defensive_result_invariant_gate():
    """§13(18): результат провайдера, нарушающий инварианты, не
    доставляется — защитный gate wiring'а -> INVALID
    PROVIDER_RESULT_INVARIANT_VIOLATED (fail-closed, не исключение)."""
    manager = FakeManager(view=_flat_view())
    wiring = _wiring(manager)
    broken = SimpleNamespace(status="NOT_A_STATUS", context=None,
                             reason=None)
    original = PositionContextWiring.__dict__["_result_invariants_ok"]
    try:
        PositionContextWiring._result_invariants_ok = \
            staticmethod(lambda result: isinstance(result, object)
                         and getattr(result, "status", None) is not None
                         and False)
        outcome = wiring.provision(identity=_identity(), state=_state(),
                                   event=_event())
    finally:
        PositionContextWiring._result_invariants_ok = original
    assert outcome.provider_status is ProviderStatus.INVALID
    assert outcome.reason.startswith(WIRING_RESULT_INVARIANT_VIOLATED)
    assert outcome.context is None


# --- интеграция с РЕАЛЬНЫМ VPM (§18.3: [INTEGRATION with real VPM]) --------------------

_INTEGRATION_RID = "rti_stage_c_integration"


def _real_open_manager():
    """РЕАЛЬНЫЙ VirtualPositionManager + РЕАЛЬНАЯ открытая позиция через
    принятые fixture-фабрики H.6 -> H.7.0 -> H.7.1 (DC-5) и публичный
    apply/advance. Никаких фейков производственного поведения."""
    import h7_test_fixtures as h7f
    instrument = h6f.INSTRUMENT_ID_A
    run = h6f.EXECUTION_RUN_A
    env = h71f.attach_interpreter(h7f.make_env(
        runtime_instance_id=_INTEGRATION_RID,
        definition_mapping=h6f.make_definition_mapping()))
    policy = make_policy(direction_map={instrument: "LONG"})
    manager = vp.VirtualPositionManager(policy=policy,
                                        journal=vp.PositionJournal())
    manager.register_slot_identity(
        runtime_instance_id=_INTEGRATION_RID,
        identity=make_slot_identity("stage-c-integration"))
    step = h71f.interpret(
        env, h6f.make_bar_event("evt-c-int-open", sequence_number=1),
        state_version_after=2)
    signal = step.signal
    assert signal.signal_kind == "ENTRY_SIGNAL"
    manager.advance(_INTEGRATION_RID, signal.stream_epoch,
                    signal.state_version_after)
    transition = manager.apply(signal, make_verdict(signal),
                               make_exec_price(signal))
    assert transition.transition_kind == "OPENED"
    return manager, instrument, run


def test_prov_pc_n1_snapshot_no_lookahead_real_vpm():
    """§18.3 [INTEGRATION]: событие N получает состояние, закреплённое
    ДО N; изменение VPM-состояния после закрепления делает старый
    конверт stale; провайдер не читает «будущее» (N-1 timing, P-11)."""
    manager, instrument, run = _real_open_manager()
    wiring = _wiring(manager)
    identity = _identity(rid=_INTEGRATION_RID, run=run,
                         instrument=instrument)
    # событие N при committed (epoch=1, version=2): позиция открыта на v2
    state_n = _state(version=2, epoch=1)
    event_n = _event(event_id="evt-n", sequence_number=2, epoch=1,
                     run=run, instrument=instrument)
    outcome_n = wiring.provision(identity=identity, state=state_n,
                                 event=event_n)
    assert outcome_n.provider_status is ProviderStatus.OPEN
    ctx_n = outcome_n.context
    assert ctx_n.has_position is True
    assert ctx_n.state_version == 2
    assert ctx_n.stream_epoch == 1
    assert ctx_n.position_section.remaining_qty == 10.0

    # следующее committed состояние (advance fill-пути, v=3): событие N+1
    manager.advance(_INTEGRATION_RID, 1, 3)
    state_n1 = _state(version=3, epoch=1)
    event_n1 = _event(event_id="evt-n1", sequence_number=3, epoch=1,
                      run=run, instrument=instrument)
    outcome_n1 = wiring.provision(identity=identity, state=state_n1,
                                  event=event_n1)
    assert outcome_n1.provider_status is ProviderStatus.OPEN
    # конверт N+1 отличается (состояние изменилось); повторное чтение
    # события N против НОВОГО состояния -> stale (никакой подмены)
    assert outcome_n1.context.position_state_sha256 != \
        ctx_n.position_state_sha256
    stale = wiring.provision(identity=identity, state=state_n,
                             event=event_n)
    assert stale.provider_status is ProviderStatus.INVALID
    assert stale.reason.startswith("STALE_STATE_VERSION")
    assert stale.context is None


def test_prov_pc_p10_real_vpm_deterministic_replay():
    """§18.3 [INTEGRATION] P-10: идентичное состояние + идентичный якорь
    -> побитово идентичный конверт (повторяемость через реальный VPM)."""
    manager, instrument, run = _real_open_manager()
    wiring = _wiring(manager)
    identity = _identity(rid=_INTEGRATION_RID, run=run,
                         instrument=instrument)
    state = _state(version=2, epoch=1)
    event = _event(event_id="evt-replay", sequence_number=2, epoch=1,
                   run=run, instrument=instrument)
    first = wiring.provision(identity=identity, state=state, event=event)
    second = wiring.provision(identity=identity, state=state, event=event)
    assert first.provider_status is ProviderStatus.OPEN
    assert first.context.as_jsonable() == second.context.as_jsonable()
    assert first.provenance == second.provenance


def test_prov_pc_real_vpm_flat_view_after_close():
    """§18.3 [INTEGRATION]: полный реальный жизненный цикл через
    публичный API VPM (открытие -> закрытие) — wiring возвращает OPEN,
    затем FLAT-конверты с валидированными якорями; закрытие отражается
    без кэша (P-11); FLAT не несёт вхождения (I-13)."""
    manager, instrument, run = _real_open_manager()
    wiring = _wiring(manager)
    identity = _identity(rid=_INTEGRATION_RID, run=run,
                         instrument=instrument)
    open_outcome = wiring.provision(
        identity=identity, state=_state(version=2, epoch=1),
        event=_event(event_id="evt-o", sequence_number=2, epoch=1,
                     run=run, instrument=instrument))
    assert open_outcome.provider_status is ProviderStatus.OPEN
    assert open_outcome.context.has_position is True
    # закрытие позиции: advance до v3 (committed до события закрытия),
    # публичный apply CLOSED-перехода, advance до v4 (канонический
    # порядок fill-пути композиции)
    manager.advance(_INTEGRATION_RID, 1, 3)
    exit_env = h71f.make_exit_env(runtime_instance_id=_INTEGRATION_RID)
    exit_sig = exit_signal(exit_env, event_id="evt-c-int-exit",
                           sequence_number=3, state_version_after=3)
    assert exit_sig.signal_kind == "EXIT_SIGNAL"
    closed = manager.apply(exit_sig, make_verdict(exit_sig),
                           make_exec_price(exit_sig))
    assert closed.transition_kind == "CLOSED"
    manager.advance(_INTEGRATION_RID, 1, 4)
    flat_outcome = wiring.provision(
        identity=identity, state=_state(version=4, epoch=1),
        event=_event(event_id="evt-f", sequence_number=4, epoch=1,
                     run=run, instrument=instrument))
    assert flat_outcome.provider_status is ProviderStatus.FLAT
    assert flat_outcome.context.has_position is False
    assert flat_outcome.context.position_section is None
    assert flat_outcome.context.stream_epoch == 1
    assert flat_outcome.context.state_version == 4
    assert flat_outcome.context.position_state_sha256 != \
        open_outcome.context.position_state_sha256
    # stale-защита: старый OPEN-конверт против нового якоря не проходит
    stale = wiring.provision(identity=identity,
                             state=_state(version=2, epoch=1),
                             event=_event(event_id="evt-o", sequence_number=2,
                                          epoch=1, run=run,
                                          instrument=instrument))
    assert stale.provider_status is ProviderStatus.INVALID
    assert stale.reason.startswith("STALE_STATE_VERSION")


# ---contract-sanity----------------------------------------------------------------------

def test_glue_pc_provisioning_outcome_invariants_enforced():
    """Инварианты ProvisioningOutcome/Provenance закрепляются при
    конструировании (OPEN без контекста; невалидный статус)."""
    with pytest.raises(ValueError):
        ProvisioningOutcome(provider_status=ProviderStatus.OPEN,
                            context=None, reason=None,
                            provenance=SimpleNamespace())
    with pytest.raises(ValueError):
        ProvisioningOutcome(provider_status="FLAT", context=object(),
                            reason=None, provenance=SimpleNamespace())
    with pytest.raises(ValueError):
        ProvisioningProvenance(
            runtime_instance_id=RID, execution_run_id=RUN,
            instrument_id=INSTRUMENT, anchor_stream_epoch=EPOCH,
            anchor_state_version=VERSION, anchor_state_sha256=None,
            event_id="e", event_sequence_number=1, event_stream_epoch=1,
            provider_status="FIFTH_STATUS", context_id=None,
            position_state_sha256=None, reason=None)
