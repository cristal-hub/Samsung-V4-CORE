# historical_engine/virtual_integration.py
# SAMSUNG V4 — HISTORICAL ENGINE, TASK HE-3-IMPLEMENTATION-01.
# HISTORICAL -> EXISTING SAMSUNG RUNTIME INTEGRATION.
# IMPLEMENTATION — VIRTUAL EXECUTION DISABLED.
#
# Ограничения проекта (без изменений, не нарушаются):
# READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / NO LIVE
# ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC EXECUTION
# ACTIVATION / STRATEGY LOGIC UNCHANGED / NO THRESHOLD OPTIMIZATION /
# NO FILTER INSTALLATION.
#
# НАЗНАЧЕНИЕ (ТЗ HE-3 §3): тонкий интеграционный слой, соединяющий
# исторический источник HE-1/HE-2 с СУЩЕСТВУЮЩИМ ядром Samsung
# (H.2 -> H.3 -> H.5 -> H.6 -> H.7.0 -> H.7.1 -> H.7.2.5 -> H.7.3.1 ->
# H.7.5 -> H7.4 Audit Ledger) через принятый ExecutionCompositionRoot.
# НИ ОДИН защищённый пакет не изменяется и не дублируется: все
# компоненты — настоящие экземпляры существующих публичных классов.
#
# КРИТИЧЕСКАЯ СЕМАНТИКА (ТЗ §7): ExecutionConfig.execution_enabled
# ЖЁСТКО зафиксирован False в этом модуле (константа
# _EXECUTION_DISABLED): VirtualRunConfig не содержит и не принимает
# поля execution_enabled — у вызывающего кода НЕТ способа незаметно
# включить исполнение. При False: DecisionEngine/Reader/Interpreter/
# RiskGate работают (PERMITTED возможен), ExecutionEngine возвращает
# OrderNotCreatedOutcome(EXECUTION_NOT_PERMITTED) + audit-only запись
# order_not_created (engine.py INV-1/ED-18); VirtualOrder/VirtualFill
# НЕ создаются; новых переходов позиций нет (vpm.apply достижим
# только в fill-протоколе ED-10). EXECUTION_NOT_PERMITTED — НЕ ошибка
# интеграции (нормальный ожидаемый исход HE-3).
#
# AUDIT LEDGER (ТЗ §6.5; аудит HE-3-A1 §8.8/§15 CORRECTION B):
# единый RunIdentity (AL-1, из публичных полей RunSpec), политика
# РОВНО ap_v2_execution + V2_ENABLED_LAYERS +
# verify_layer_record_sha256=True (публичный конструктор
# AuditOperationPolicy), реальный AuditJournal, реальный AuditLedger
# (свежий пустой журнал -> RECOVERED_EMPTY), реальный
# ExecutionAuditCoordinator на engine.journal. recover() при
# UNRECOVERED НЕ вызывается автоматически (действие владельца);
# QUARANTINED не снимается автоматически; неудачная доставка не
# повторяется автоматически.
#
# FAIL-CLOSED (ТЗ §6.3): sink НЕ считает событие обработанным только
# потому, что run() вернулся без исключения. Дополнительно к
# контрактной проверке HE-2-A (ExecutionEngineResult.delivered/halted)
# sink fail-closed останавливает прогон, если реальный DecisionJournal
# зафиксировал delivery_failure (Runtime отверг событие) — H7.5
# помечает такие исходы audit-only и всё равно включает event_id в
# delivered [ФАКТ composition.py:482], поэтому sink обязан проверять
# rejection по реальному журналу решений. Повторов и retry нет.
#
# БЕЗОПАСНОСТЬ: только stdlib + принятые публичные API; никаких
# сетевых/брокерских операций; никаких системных часов, случайности,
# таймеров, потоков; окружение не читается; порядок обхода
# инструментов — детерминированный (по FIGI).
#
# ЗАМЕНА ИСПОЛНИТЕЛЕЙ БЛОКОВ: производственные BlockExecutor-реализации
# в репозитории отсутствуют (BLOCKER аудита HE-3-A1 §5). По умолчанию
# builder использует ПРИНЯТЫЙ каталог fixture-блоков H.3
# (runtime_test_blocks/data/runtime_test_fixture_catalog_v1.json) и
# штатные тестовые исполнители RUNTIME_TEST_EXECUTORS — исключительно
# для проверки проводки КОНТУРА (прецедент GATE-2 harness и
# virtual_execution/tests/stack.py). Владелец может передать
# производственные реестры через параметры specification_registry /
# executive_registry без изменения этого модуля.

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Optional, Sequence, Tuple

from historical_engine.clock import SimulationClock
from historical_engine.data_source import HistoricalDataset
from historical_engine.event_driver import (
    DeliveryReport,
    EventDriverInputError,
    HistoricalEventDriver,
)

# --- H.2 (интегрированная база) ---------------------------------------------
from block_registry.registry import BlockRegistry
from block_registry.catalog import load_catalog_document, \
    load_catalog_into_registry
from strategy_definitions.store import DefinitionStore
from strategy_definitions.model import DefinitionDocument
from parameter_profiles.store import ProfileStore
from parameter_profiles.model import ParameterProfile
from active_selection.manager import ActiveSelectionManager
import validators.canonical as canonical

# --- H.3 (поставка strategy_runtime) ----------------------------------------
from strategy_runtime import (
    ExecutiveBlockRegistry,
    RuntimeManager,
    SequentialIdGenerator,
)
from strategy_runtime.identity import validate_execution_run_id
from runtime_test_blocks import RUNTIME_TEST_EXECUTORS

# --- H.5 (runtime_orchestration) --------------------------------------------
from runtime_orchestration import (
    EventDispatcher,
    ExecutionRunRegistry,
    InstrumentDirectory,
    RuntimeAssembler,
    RuntimeLifecycleController,
    SequentialEventLoop,
)
from runtime_orchestration.event_loop import deterministic_stream_merge

# --- H.6 / H.7.0 / H.7.1 / H.7.2.5 / H.7.3.1 --------------------------------
import decision_engine as decision_engine_pkg
import decision_stream as decision_stream_pkg
import risk_gate as risk_gate_pkg
import signal_interpretation as signal_interpretation_pkg
import virtual_position as virtual_position_pkg
from risk_gate.policy import ConstraintSpec

# --- H.7.4 (Audit Ledger) ---------------------------------------------------
from audit_ledger import (
    AuditJournal,
    AuditLedger,
    AuditOperationPolicy,
    RunIdentity,
)
from audit_ledger.dictionaries import V2_ENABLED_LAYERS

# --- H.7.5 (virtual execution) ---------------------------------------------
from virtual_execution import (
    ExecutionConfig,
    ExecutionEngine,
    NextBarOpenPriceProvider,
)
from virtual_execution.composition import (
    ExecutionCompositionRoot,
    VpmPositionStateSource,
)

# --- glue (H7.5 -> H7.4) ----------------------------------------------------
from execution_audit_glue.coordinator import (
    ExecutionAuditCoordinator,
    STATE_READY,
)

__all__ = [
    "VirtualIntegrationError",
    "VirtualIntegrationConfigError",
    "VirtualIntegrationStateError",
    "EventSinkRuntimeRejectionError",
    "EXECUTION_DISABLED",
    "V2_POLICY_LABEL",
    "VirtualRunConfig",
    "VirtualIntegration",
    "VirtualIntegrationBuilder",
    "HistoricalExecutionSink",
    "VirtualHistoryRunner",
]

# --- жёсткие константы стадии HE-3 -------------------------------------------

EXECUTION_DISABLED = True
"""Монитор стадии: исполнение в HE-3 всегда выключено. Значение НЕ
является настройкой: ExecutionConfig собирается с
execution_enabled=False независимо от любых параметров."""

V2_POLICY_LABEL = "ap_v2_execution"
"""Единственная политика Audit Ledger, совместимая с
ExecutionAuditCoordinator (бит-в-бит audit_config_sha256;
coordinator.py:185-196)."""

_DECISION_JOURNAL_DELIVERY_FAILURE_KIND = "delivery_failure"


# --- типизированные ошибки HE-3 (fail-closed) ---------------------------------

class VirtualIntegrationError(Exception):
    """Базовая типизированная ошибка интеграции HE-3."""


class VirtualIntegrationConfigError(VirtualIntegrationError):
    """Конфигурация прогона не соответствует контрактам защищённых
    стадий (fail-closed: некорректная конфигурация не существует)."""


class VirtualIntegrationStateError(VirtualIntegrationError):
    """Нарушение состояния интеграции (повторный прогон того же
    экземпляра и т.п.; fail-closed)."""


class EventSinkRuntimeRejectionError(VirtualIntegrationError):
    """Runtime отверг событие, а H7.5 не отразил это отказом в
    ExecutionEngineResult (audit-only ветка composition). Sink
    отказывается подтвердить доставку; прогон останавливается
    (семантика HE-2-A: STOPPED_DELIVERY_ERROR, без ложного DELIVERED).
    Атрибуты: event_id, reason_codes."""

    def __init__(self, message: str, *, event_id: Optional[str] = None,
                 reason_codes: Tuple[str, ...] = ()) -> None:
        super().__init__(message)
        self.event_id = event_id
        self.reason_codes = tuple(reason_codes)


# --- конфигурация виртуального прогона -----------------------------------------

@dataclass(frozen=True)
class VirtualRunConfig:
    """Неизменяемая конфигурация исторического виртуального прогона
    (ТЗ §6.1). Содержит ТОЛЬКО параметры сборки СУЩЕСТВУЮЩИХ
    компонентов. Поля execution_enabled НЕ СУЩЕСТВУЕТ: режим
    исполнения зафиксирован disabled на уровне модуля
    (EXECUTION_DISABLED); включить исполнение через конфигурацию
    невозможно."""

    dataset: HistoricalDataset
    """Исторический набор HE-1 (принимается БЕЗ изменений; READ ONLY)."""

    bindings: Tuple[Tuple[str, str, str], ...]
    """(figi, ticker, instrument_id) для КАЖДОГО инструмента набора.
    Покрытие всех figi набора проверяется (fail-closed)."""

    definition_mapping: Mapping[str, Any]
    """Документ стратегии strategy_definition_v1 (владелец; H.2)."""

    profile_mapping: Mapping[str, Any]
    """Профиль параметров parameter_profile_v1 (владелец; H.2)."""

    execution_run_id: str
    """Единый snake_case идентификатор прогона (владелец;
    детерминированный; валидация strategy_runtime.identity)."""

    data_source_id: str
    """Идентификатор набора данных (Q-04; входит в RunSpec/RunIdentity)."""

    execution_policy_version: str
    """Метка версии execution-политики (владелец; ExecutionConfig)."""

    risk_constraints: Mapping[str, Mapping[str, Any]]
    """Огруппленные ограничения RiskGate: {группа: {enabled, limit}}
    (владелец; RiskProfile собирается публичным конструктором)."""

    risk_profile_id: str
    risk_policy_version: str
    decision_condition_bindings: Mapping[str, str]
    """Связки condition_id -> output-переменная H6 (владелец;
    DecisionOutputBinding.condition_bindings)."""

    decision_scoring_threshold_param: str
    """Имя параметра порога scoring (DecisionConfig)."""

    position_policy: virtual_position_pkg.PositionOperationPolicy
    """Политика позиций VP-2 (владелец; реальный публичный тип,
    собранный vp.build_policy)."""

    price_source_label: str
    """Identity источника цены для NextBarOpenPriceProvider."""

    instance_id_prefix: str = "rti_he3"
    """Префикс детерминированных runtime-идентификаторов."""

    stream_epoch: int = 1
    source_label: str = "he3_virtual_integration"
    """identity источника в событиях RuntimeEvent (HE-2)."""

    specification_registry: Optional[object] = None
    """Опциональный замещающий реестр спецификаций блоков (владелец;
    None -> ПРИНЯТЫЙ каталог fixture-блоков H.3 — см. шапку)."""

    executive_registry: Optional[object] = None
    """Опциональный замещающий реестр исполнителей (владелец; None ->
    ExecutiveBlockRegistry + RUNTIME_TEST_EXECUTORS — см. шапку)."""

    def __post_init__(self) -> None:
        if not isinstance(self.dataset, HistoricalDataset):
            raise VirtualIntegrationConfigError(
                "dataset: ожидается HistoricalDataset (HE-1); получено "
                f"{type(self.dataset).__name__}")
        if not isinstance(self.bindings, tuple) or not self.bindings:
            raise VirtualIntegrationConfigError(
                "bindings: ожидается непустой кортеж "
                "(figi, ticker, instrument_id)")
        seen_figis = set()
        for entry in self.bindings:
            if not isinstance(entry, tuple) or len(entry) != 3 or \
                    not all(isinstance(item, str) and item
                            for item in entry):
                raise VirtualIntegrationConfigError(
                    f"bindings: некорректная привязка {entry!r}")
            figi = entry[0]
            if figi in seen_figis:
                raise VirtualIntegrationConfigError(
                    f"bindings: дубликат figi {figi!r}")
            seen_figis.add(figi)
        dataset_figis = set(self.dataset.instrument_figis())
        if seen_figis != dataset_figis:
            raise VirtualIntegrationConfigError(
                "bindings: привязки не покрывают РОВНО набор figi "
                f"(набор: {sorted(dataset_figis)}; привязки: "
                f"{sorted(seen_figis)})")
        for name in ("definition_mapping", "profile_mapping"):
            value = getattr(self, name)
            if not isinstance(value, Mapping):
                raise VirtualIntegrationConfigError(
                    f"{name}: ожидается Mapping")
        if self.definition_mapping.get("schema_version") != \
                "strategy_definition_v1":
            raise VirtualIntegrationConfigError(
                "definition_mapping.schema_version: ожидается "
                "strategy_definition_v1")
        if self.profile_mapping.get("schema_version") != \
                "parameter_profile_v1":
            raise VirtualIntegrationConfigError(
                "profile_mapping.schema_version: ожидается "
                "parameter_profile_v1")
        strategy_id = self.definition_mapping.get("strategy_id")
        profile_strategy = self.profile_mapping.get("strategy_id")
        if not isinstance(strategy_id, str) or \
                strategy_id != profile_strategy:
            raise VirtualIntegrationConfigError(
                "definition/profile: strategy_id должен совпадать "
                f"({strategy_id!r} vs {profile_strategy!r})")
        try:
            validate_execution_run_id(self.execution_run_id)
        except Exception as error:
            raise VirtualIntegrationConfigError(
                f"execution_run_id: отклонён штатной валидацией H.3 "
                f"({error})") from error
        if not isinstance(self.data_source_id, str) or \
                not self.data_source_id.strip():
            raise VirtualIntegrationConfigError(
                "data_source_id: ожидается непустая строка")
        if not isinstance(self.risk_constraints, Mapping) or \
                not self.risk_constraints:
            raise VirtualIntegrationConfigError(
                "risk_constraints: ожидается непустой Mapping "
                "{группа: {enabled, limit}}")
        if not isinstance(self.decision_condition_bindings, Mapping) or \
                not self.decision_condition_bindings:
            raise VirtualIntegrationConfigError(
                "decision_condition_bindings: ожидается непустой "
                "Mapping {condition_id: output}")
        if not isinstance(self.position_policy,
                          virtual_position_pkg.PositionOperationPolicy):
            raise VirtualIntegrationConfigError(
                "position_policy: ожидается PositionOperationPolicy, "
                "собранная публичным vp.build_policy; получено "
                f"{type(self.position_policy).__name__}")
        if self.stream_epoch < 1:
            raise VirtualIntegrationConfigError(
                "stream_epoch: ожидается >= 1")
        # Финальный монитор стадии: конфигурация физически не может
        # включить исполнение (поля нет; защита от расширения).
        if not EXECUTION_DISABLED:
            raise VirtualIntegrationStateError(
                "EXECUTION_DISABLED нарушен — стадия HE-3 не может "
                "включать исполнение")


# --- результат сборки -----------------------------------------------------------

class VirtualIntegration:
    """Собранная интеграция: настоящие экземпляры СУЩЕСТВУЮЩИХ
    компонентов + реальный Audit Ledger + glue-координатор.
    Повторный исторический прогон того же набора требует НОВОЙ сборки
    (состояние компонентов — один прогон)."""

    def __init__(self, *, config: VirtualRunConfig,
                 composition: ExecutionCompositionRoot,
                 engine: ExecutionEngine,
                 ledger: AuditLedger,
                 coordinator: ExecutionAuditCoordinator,
                 decision_engine: Any,
                 reader: Any,
                 interpreter: Any,
                 gate: Any,
                 vpm: Any,
                 instrument_directory: InstrumentDirectory,
                 instances: Mapping[str, Any],
                 run_identity: RunIdentity,
                 audit_policy: AuditOperationPolicy,
                 execution_config: ExecutionConfig) -> None:
        self.config = config
        self.composition = composition
        self.engine = engine
        self.ledger = ledger
        self.coordinator = coordinator
        self.decision_engine = decision_engine
        self.reader = reader
        self.interpreter = interpreter
        self.gate = gate
        self.vpm = vpm
        self.instrument_directory = instrument_directory
        self.instances = dict(instances)
        self.run_identity = run_identity
        self.audit_policy = audit_policy
        self.execution_config = execution_config
        self._sink: Optional["HistoricalExecutionSink"] = None

    # --- публичные свойства ----------------------------------------------------

    @property
    def execution_enabled(self) -> bool:
        """Фактическое значение флага исполнения конфигурации H7.5
        (обязательство ТЗ §7: всегда False)."""
        return self.execution_config.execution_enabled

    @property
    def sink(self) -> "HistoricalExecutionSink":
        """Штатный sink для HistoricalEventDriver (HE-2); ЕДИНСТВЕННЫЙ
        экземпляр на интеграцию (трассировка delivered_events и
        delivery_results принадлежит одному прогону)."""
        if self._sink is None:
            self._sink = HistoricalExecutionSink(self)
        return self._sink

    @property
    def layer_journals(self) -> Mapping[str, Any]:
        """Реальные слой-журналы стадий (ledger-протокол all_records()):
        DECISION_STREAM (ReaderJournal), SIGNAL (SignalJournal),
        RISK (RiskJournal), POSITION (PositionJournal) + EXECUTION
        (ExecutionJournal)."""
        return {
            "DECISION_STREAM": self.reader.journal,
            "SIGNAL": self.interpreter.journal,
            "RISK": self.gate.journal,
            "POSITION": self.vpm.journal,
            "EXECUTION": self.engine.journal,
        }

    # --- доставка слоёв и финальная сверка -------------------------------------

    def observe_layer_records(self, *,
                              processing_timestamp: Optional[str] = None
                              ) -> Mapping[str, int]:
        """Передача СУЩЕСТВУЮЩИХ слой-записей в реальный AuditLedger
        через публичный observe_many (идемпотентно: дедуп
        (layer, record_sha256); порядок all_records() сохраняется).
        Возвращает количество записей на момент вызова."""
        delivered_counts = {}
        for layer, journal in self.layer_journals.items():
            if layer == "EXECUTION":
                # EXECUTION доставляется РОВНО через
                # ExecutionAuditCoordinator.deliver() (ТЗ §6.5 п.10).
                continue
            records = journal.all_records()
            self.ledger.observe_many(
                layer, list(records),
                processing_timestamp=processing_timestamp)
            delivered_counts[layer] = len(records)
        return delivered_counts

    def reconcile_layers(self) -> Mapping[str, str]:
        """Финальная сверка ВСЕХ слой-журналов с chain реального
        AuditLedger (публичный ledger.reconcile; источники — реальные
        журналы, атрибуция по закрытому реестру reconcile.py).
        Требование: РОВНО RECONCILED по каждому слою (fail-closed)."""
        statuses = {}
        for layer, journal in self.layer_journals.items():
            report = self.ledger.reconcile(journal)
            status = getattr(report, "status", None)
            if status != "RECONCILED":
                raise VirtualIntegrationStateError(
                    f"reconcile({layer}): статус {status!r} — НЕ "
                    "RECONCILED (fail-closed; отчёт: "
                    f"{getattr(report, 'incidents', None)})")
            statuses[layer] = status
        return statuses

    def audit_summary(self) -> Mapping[str, Any]:
        """Детерминированная сводка аудита (без системного времени):
        chain-позиция Ledger, счётчики журналов, watermark координатора."""
        return {
            "ledger_chain_count": len(self.ledger.audit_records()),
            "ledger_recovery_status": self.ledger.recovery_status,
            "ledger_config_sha256": self.ledger.config_sha256,
            "coordinator_state": self.coordinator.state,
            "coordinator_watermark": self.coordinator.watermark,
            "coordinator_last_reconcile_status":
                self.coordinator.last_reconcile_status,
            "journal_counts": {
                layer: journal.count()
                for layer, journal in self.layer_journals.items()
            },
        }


# --- сборка интеграции -----------------------------------------------------------

class VirtualIntegrationBuilder:
    """Детерминированная сборка HE-3 из СУЩЕСТВУЮЩИХ публичных API
    (ТЗ §6.2): InstrumentDirectory, RuntimeAssembler, RuntimeManager,
    SequentialIdGenerator, RuntimeLifecycleController + полный
    downstream H6-H7.5 + реальный Audit Ledger (ТЗ §6.5).
    Активация экземпляров — ЯВНЫЙ вызов RuntimeLifecycleController.activate
    (никакой скрытой активации)."""

    def build(self, config: VirtualRunConfig) -> VirtualIntegration:
        if not isinstance(config, VirtualRunConfig):
            raise VirtualIntegrationConfigError(
                "config: ожидается VirtualRunConfig")
        # --- H.2: каталоги/хранилища -----------------------------------
        if config.specification_registry is not None:
            specification_registry = config.specification_registry
        else:
            specification_registry = self._load_fixture_catalog()
        if config.executive_registry is not None:
            executive_registry = config.executive_registry
        else:
            executive_registry = ExecutiveBlockRegistry()
            for executor in RUNTIME_TEST_EXECUTORS:
                executive_registry.register(
                    executor,
                    specification_registry=specification_registry)

        definition = DefinitionDocument.from_mapping(
            config.definition_mapping)
        profile = ParameterProfile.from_mapping(config.profile_mapping)
        definition_store = DefinitionStore()
        profile_store = ProfileStore()
        definition_store.register(definition)
        profile_store.register(profile)
        selection = ActiveSelectionManager(
            definition_store, profile_store, specification_registry)

        # --- H.5: инструменты/реестры/сборка ----------------------------
        directory = InstrumentDirectory()
        for figi, ticker, instrument_id in config.bindings:
            directory.bind(figi=figi, ticker=ticker,
                           instrument_id=instrument_id)

        run_registry = ExecutionRunRegistry(
            id_generator=_SequentialRunIds(config.execution_run_id))
        manager = RuntimeManager(
            id_generator=SequentialIdGenerator(
                prefix=config.instance_id_prefix))
        assembler = RuntimeAssembler(
            definitions=definition_store,
            profiles=profile_store,
            selection=selection,
            specification_registry=specification_registry,
            executive_registry=executive_registry,
            run_registry=run_registry,
            instruments=directory,
            runtime_manager=manager,
        )
        controller = RuntimeLifecycleController()

        instances: dict = {}
        run_specs = []
        # Детерминированный порядок сборки — по FIGI (ТЗ §8).
        for figi, ticker, _instrument_id in sorted(config.bindings):
            assembled = assembler.assemble(
                figi=figi,
                ticker=ticker,
                execution_run_id=config.execution_run_id,
                strategy_id=definition.strategy_id,
                profile_id=profile.profile_id,
                profile_version=profile.profile_version,
                data_source_id=config.data_source_id,
            )
            instance = assembled.instance
            # ЯВНАЯ активация штатным lifecycle API (R-5; не скрывается).
            activation = controller.activate(instance)
            if activation.to_status != "ACTIVE":
                raise VirtualIntegrationStateError(
                    f"активация {instance.runtime_instance_id!r} не "
                    f"достигла ACTIVE (to_status={activation.to_status!r})")
            instances[instance.runtime_instance_id] = instance
            run_specs.append(assembled.run_spec)
        if not instances:
            raise VirtualIntegrationConfigError(
                "сборка не создала ни одного экземпляра")
        rids = tuple(sorted(instances))

        # Единый RunSpec для всех инструментов (fail-closed): identity
        # прогона обязана совпадать побитово.
        first_sha = run_specs[0].run_spec_sha256()
        for run_spec in run_specs[1:]:
            if run_spec.run_spec_sha256() != first_sha:
                raise VirtualIntegrationStateError(
                    "RunSpec identity различается между инструментами "
                    "(fail-closed): единый прогон невозможен")

        # --- H.5: диспетчер + цикл --------------------------------------
        dispatcher = EventDispatcher(
            instances=dict(instances), run_registry=run_registry)
        loop = SequentialEventLoop(dispatcher=dispatcher)

        # --- H.6 ---------------------------------------------------------
        decision_engine = decision_engine_pkg.DecisionEngine(
            decision_engine_pkg.DecisionConfig(
                output_bindings=decision_engine_pkg.DecisionOutputBinding(
                    condition_bindings=dict(
                        config.decision_condition_bindings)),
                scoring_threshold_param=(
                    config.decision_scoring_threshold_param)),
            definition, profile, specification_registry)
        adapter = decision_engine_pkg.DecisionInputAdapter(
            state=decision_engine.state)

        # --- H.7.0 --------------------------------------------------------
        reader = decision_stream_pkg.DecisionStreamReader(
            bindings={rid: instances[rid] for rid in rids})

        # --- H.7.1 / H.7.2.5 -------------------------------------------------
        interpreter = signal_interpretation_pkg.SignalInterpreter()
        gate = risk_gate_pkg.RiskGate()
        risk_profile = self._build_risk_profile(config)
        for rid in rids:
            gate.set_profile(rid, risk_profile)

        # --- H.7.3.1: VPM + slot-identity через ПУБЛИЧНЫЙ контракт
        # C-2 register_slot_identity (R6-IMPLEMENTATION-01;
        # OD-NEW-3 ACCEPT WITH STRICT SCOPE — ратификация 2026-12-09);
        # чистое делегирование с прежней fail-closed семантикой
        # (коррекция HE-3-A2: приватный канал регистрации больше
        # НЕ используется) --------------------------------------------
        vpm = virtual_position_pkg.VirtualPositionManager(
            policy=config.position_policy)
        slot_identity = virtual_position_pkg.SlotIdentity(
            definition_sha256=decision_engine.definition_sha256,
            profile_hash=decision_engine.profile_hash)
        for rid in rids:
            vpm.register_slot_identity(runtime_instance_id=rid,
                                       identity=slot_identity)

        # --- TC-1: PositionContext wiring (Stage F SF-1; F0-OD-A) ------
        # Штатная сборка СУЩЕСТВУЮЩЕГО exit_glue-компонента из
        # существующих данных прогона: read-only фасад поверх публичных
        # чтений VPM; никакого дублирующего provider'а или wiring'а;
        # EXECUTION_DISABLED и порядок HE-1 → HE-3 → HE-2 → HE-4 не
        # меняются; TC-2 provisioning не затрагивается. Единственный
        # композиционный корень HE-3 импортирует exit_glue РОВНО здесь.
        from exit_glue.position_context_wiring import (
            PositionContextWiring,
            VpmPositionReadFacade,
        )
        position_context_wiring = PositionContextWiring(
            VpmPositionReadFacade(vpm))

        # --- H.7.5: исполнение ЖЁСТКО выключено (ТЗ §7) ---------------
        execution_config = ExecutionConfig(
            execution_policy_version=config.execution_policy_version,
            execution_enabled=False,
        )
        if execution_config.execution_enabled is not False:
            raise VirtualIntegrationStateError(
                "ExecutionConfig.execution_enabled != False — "
                "нарушение обязательного условия стадии HE-3")
        price_provider = NextBarOpenPriceProvider(
            source=config.price_source_label)
        engine = ExecutionEngine(
            policy=config.position_policy,
            config=execution_config,
            state_source=VpmPositionStateSource(vpm),
        )

        composition = ExecutionCompositionRoot(
            position_policy=config.position_policy,
            execution_config=execution_config,
            position_manager=vpm,
            event_loop=loop,
            decision_input_adapter=adapter,
            decision_engine=decision_engine,
            stream_reader=reader,
            signal_interpreter=interpreter,
            risk_gate=gate,
            risk_context_factory=_risk_context_factory,
            stream_merge=deterministic_stream_merge,
            instance_reactivator=_build_reactivator(controller,
                                                     instances),
            instance_resolver=instances.__getitem__,
            position_context_wiring=position_context_wiring,
            dispatch_target_resolver=dispatcher,
            price_provider=price_provider,
            engine=engine,
        )

        # --- H7.4: реальный Audit Ledger (ТЗ §6.5, шаги 1-7) -----------
        run_identity = _run_identity_from_run_spec(run_specs[0])
        audit_policy = AuditOperationPolicy(
            audit_policy_version=V2_POLICY_LABEL,
            enabled_layers=V2_ENABLED_LAYERS,
            verify_layer_record_sha256=True,
        )
        audit_journal = AuditJournal()
        ledger = AuditLedger(run_identity=run_identity,
                             policy=audit_policy,
                             journal=audit_journal)
        recovery_status = ledger.recovery_status
        if recovery_status not in ("RECOVERED_EMPTY", "RECOVERED"):
            # PD-13-зеркало: UNRECOVERED -> записи недоступны до
            # recover(); recover() — действие владельца, HE-3 НЕ
            # вызывает его автоматически (ТЗ §6.5 п.7).
            raise VirtualIntegrationStateError(
                f"AuditLedger.recovery_status={recovery_status!r} — "
                "операции записи недоступны; recover() — отдельное "
                "действие владельца (HE-3 не вызывает автоматически)")

        # --- glue: реальный координатор (ТЗ §6.5, шаг 8) ---------------
        coordinator = ExecutionAuditCoordinator(
            execution_journal=engine.journal, ledger=ledger)

        return VirtualIntegration(
            config=config,
            composition=composition,
            engine=engine,
            ledger=ledger,
            coordinator=coordinator,
            decision_engine=decision_engine,
            reader=reader,
            interpreter=interpreter,
            gate=gate,
            vpm=vpm,
            instrument_directory=directory,
            instances=instances,
            run_identity=run_identity,
            audit_policy=audit_policy,
            execution_config=execution_config,
        )

    # --- вспомогательные сборщики -------------------------------------------

    @staticmethod
    def _load_fixture_catalog():
        """ПРИНЯТЫЙ каталог fixture-блоков H.3 (allow_fixtures=True);
        рабочий каталог НЕ загружается (прецедент stack.py:369-378)."""
        import json
        import os
        import runtime_test_blocks
        catalog_path = os.path.join(
            os.path.dirname(os.path.abspath(runtime_test_blocks.__file__)),
            "data", "runtime_test_fixture_catalog_v1.json")
        with open(catalog_path, "r", encoding="utf-8") as handle:
            catalog = load_catalog_document(json.load(handle))
        registry = BlockRegistry(allow_fixtures=True)
        load_catalog_into_registry(catalog, registry)
        return registry

    @staticmethod
    def _build_risk_profile(config: VirtualRunConfig):
        """RiskProfile из КОНФИГУРАЦИОННЫХ ограничений владельца
        (публичные ConstraintSpec/RiskProfile; правила RiskGate не
        изменяются — значения поставляет владелец)."""
        specs = {
            group: ConstraintSpec(enabled=spec["enabled"],
                                  limit=spec["limit"])
            for group, spec in sorted(config.risk_constraints.items())
        }
        payload = {
            "profile_id": config.risk_profile_id,
            "risk_policy_version": config.risk_policy_version,
            "constraints": {
                group: spec.as_dict() for group, spec in
                sorted(specs.items())
            },
        }
        return risk_gate_pkg.RiskProfile(
            risk_policy_sha256=canonical.canonical_sha256(payload),
            profile_id=config.risk_profile_id,
            risk_policy_version=config.risk_policy_version,
            constraints=specs,
        )


class _SequentialRunIds:
    """Детерминированный генератор идентификаторов прогонов
    (программный, без случайности; используется реестром H.5)."""

    def __init__(self, base_id: str) -> None:
        self._base_id = base_id
        self._counter = 0

    def __call__(self) -> str:
        self._counter += 1
        return f"{self._base_id}_{self._counter:04d}"


def _risk_context_factory(fields: Mapping[str, Any]):
    """PD-16 glue-адаптер RiskContext (F-1 СТРОГО; раздел
    PORTFOLIO_POSITIONS из публичного position_view; отсутствие данных
    НЕ трактуется как ноль) — прецедент stack.py:357-363."""
    sha = canonical.canonical_sha256(dict(fields))
    return risk_gate_pkg.RiskContext(risk_context_sha256=sha,
                                     **dict(fields))


def _build_reactivator(controller: RuntimeLifecycleController,
                       instances: Mapping[str, Any]):
    """R-5 владельческая интервенция: полный публичный цикл
    RuntimeLifecycleController (reinitialize -> activate) — прецедент
    stack.py:527-542."""

    def _reactivate(rid: str) -> Mapping[str, Any]:
        instance = instances.get(rid)
        if instance is None:
            return {"runtime_instance_id": rid, "skipped": True}
        from_status = instance.lifecycle_status.value
        controller.reinitialize(instance)
        mid_status = instance.lifecycle_status.value
        activation = controller.activate(instance)
        return {
            "runtime_instance_id": rid,
            "from_status": from_status,
            "reinitialized_to": mid_status,
            "activated_to": activation.to_status,
        }

    return _reactivate


def _run_identity_from_run_spec(run_spec) -> RunIdentity:
    """RunIdentity (AL-1) ИЗ ПУБЛИЧНЫХ полей RunSpec (OD-6): те же 12
    identity-полей (created_at_utc НЕ входит в identity)."""
    return RunIdentity(
        execution_run_id=run_spec.execution_run_id,
        strategy_id=run_spec.strategy_id,
        strategy_version=run_spec.strategy_version,
        definition_sha256=run_spec.definition_sha256,
        profile_id=run_spec.profile_id,
        profile_version=run_spec.profile_version,
        profile_hash=run_spec.profile_hash,
        config_hash=run_spec.config_hash,
        passport_sha256=run_spec.passport_sha256,
        block_catalog_sha256=run_spec.block_catalog_sha256,
        assembler_version=run_spec.assembler_version,
        data_source_id=run_spec.data_source_id,
    )


# --- исторический sink (ТЗ §6.3) ------------------------------------------------

class HistoricalExecutionSink:
    """Адаптер HistoricalEventDriver.runtime_sink (HE-2) ->
    ExecutionCompositionRoot.run(mode="interleaved") -> доставка
    журналов в реальный Audit Ledger через ExecutionAuditCoordinator.

    Контракт (ТЗ §6.3 п.1-7):
      1. синглтон-батч от HE-2;
      2. run() СУЩЕСТВУЮЩЕГО composition root;
      3. режим interleaved;
      4. фактический результат ExecutionEngineResult;
      5. слой-записи DECISION_STREAM/SIGNAL/RISK/POSITION -> observe_many;
         ExecutionJournal -> coordinator.deliver();
      6. итог доставки — РОВНО RECONCILED / state READY;
      7. возврат фактического ExecutionEngineResult драйверу
         (семантика проверки HE-2-A сохраняется).

    Fail-closed: rejection Runtime, не отражённый halted (audit-only
    ветка composition), обнаруживается по реальному DecisionJournal
    (kind='delivery_failure') — sink НЕ подтверждает доставку
    (EventSinkRuntimeRejectionError). Ошибки Ledger/координатора
    распространяются КАК ЕСТЬ (без скрытия и без retry). Отсутствие
    системного времени: processing_timestamp = исторический event_time
    события (метка владельца из контекста данных, V-9=B)."""

    def __init__(self, integration: VirtualIntegration) -> None:
        if not isinstance(integration, VirtualIntegration):
            raise VirtualIntegrationConfigError(
                "integration: ожидается VirtualIntegration")
        if integration.execution_enabled is not False:
            raise VirtualIntegrationStateError(
                "sink: исполнение включено — нарушение стадии HE-3")
        self._integration = integration
        self.delivered_events: Tuple[str, ...] = tuple()
        self.delivery_results: Tuple[Any, ...] = tuple()

    def __call__(self, batch: Sequence[Any]) -> Any:
        # --- шаг 0: синглтон-батч HE-2 (fail-closed) --------------------
        if not isinstance(batch, Sequence) or isinstance(batch, (str, bytes)):
            raise EventDriverInputError(
                "sink: ожидается последовательность RuntimeEvent")
        events = tuple(batch)
        if len(events) != 1:
            raise VirtualIntegrationStateError(
                f"sink: ожидается РОВНО один RuntimeEvent "
                f"(синглтон-батч HE-2); получено {len(events)}")
        event = events[0]
        decision_journal = self._integration.decision_engine.journal
        failures_before = self._count_delivery_failures(decision_journal)

        # --- шаги 1-4: штатный composition root -------------------------
        result = self._integration.composition.run(
            events, mode="interleaved")

        # --- fail-closed проверка фактической обработки ------------------
        if result.halted:
            # H7.5 сам зафиксировал останов: результат возвращается
            # как есть (HE-2-A классифицирует STOPPED_RUNTIME_REJECTION).
            return result
        if event.event_id not in result.delivered:
            raise EventSinkRuntimeRejectionError(
                f"sink: event_id {event.event_id!r} отсутствует в "
                "ExecutionEngineResult.delivered — событие фактически "
                "не обработано",
                event_id=event.event_id, reason_codes=())
        failures_after = self._count_delivery_failures(decision_journal)
        if failures_after > failures_before:
            reason_codes = tuple(
                str(record.get("delivery_reason_code")
                    if record.get("delivery_reason_code") is not None
                    else record.get("reason_code"))
                for record in decision_journal.all_records()
                if record["kind"] == _DECISION_JOURNAL_DELIVERY_FAILURE_KIND
            )[-(failures_after - failures_before):]
            raise EventSinkRuntimeRejectionError(
                "sink: Runtime отверг событие (DecisionJournal "
                f"delivery_failure, reason_codes={reason_codes!r}) — "
                "downstream не продолжается как при успехе",
                event_id=event.event_id, reason_codes=reason_codes)

        # --- шаги 5-6: реальный Audit Ledger ------------------------------
        # Слой-записи стадий (идемпотентно; verbatim all_records());
        # метка владельца — исторический event_time (без системных часов).
        self._integration.observe_layer_records(
            processing_timestamp=event.event_time)
        delivery = self._integration.coordinator.deliver()
        if getattr(delivery, "state", None) != STATE_READY or \
                getattr(delivery, "reconcile_status", None) != "RECONCILED":
            raise VirtualIntegrationStateError(
                "sink: доставка ExecutionJournal не подтверждена "
                f"(state={getattr(delivery, 'state', None)!r}, "
                "reconcile_status="
                f"{getattr(delivery, 'reconcile_status', None)!r}) — "
                "успешная доставка НЕ объявляется")

        # --- шаг 7: фактический результат драйверу ------------------------
        self.delivered_events = self.delivered_events + (event.event_id,)
        self.delivery_results = self.delivery_results + (delivery,)
        return result

    @staticmethod
    def _count_delivery_failures(decision_journal) -> int:
        """Количество audit-записей kind='delivery_failure' в реальном
        DecisionJournal (публичный all_records(); состав КОНТРАКТА H6)."""
        return sum(
            1 for record in decision_journal.all_records()
            if record["kind"] == _DECISION_JOURNAL_DELIVERY_FAILURE_KIND)


# --- запуск исторического набора ---------------------------------------------------

class VirtualHistoryRunner:
    """Соединяет собранную интеграцию с штатным HistoricalEventDriver
    (HE-2): sink -> driver -> DeliveryReport. Один экземпляр — один
    прогон (состояние драйвера/clock одноразово; повторный прогон того
    же набора — новая сборка VirtualIntegrationBuilder.build + новый
    runner; детерминизм проверяется тестом HE3-T10)."""

    def __init__(self, integration: VirtualIntegration,
                 *, clock: Optional[SimulationClock] = None) -> None:
        if not isinstance(integration, VirtualIntegration):
            raise VirtualIntegrationConfigError(
                "integration: ожидается VirtualIntegration")
        if integration.execution_enabled is not False:
            raise VirtualIntegrationStateError(
                "runner: исполнение включено — нарушение стадии HE-3")
        self._integration = integration
        self._clock = clock or SimulationClock()
        self._driver: Optional[HistoricalEventDriver] = None
        self._report: Optional[DeliveryReport] = None
        self._finalized = False

    def run(self) -> DeliveryReport:
        """Полный исторический прогон: HE-2 driver передаёт каждый
        BAR_CLOSED синглтон-батчем в HistoricalExecutionSink. Отчёт —
        штатный DeliveryReport HE-2 (fail-closed семантика HE-2-A)."""
        if self._driver is not None:
            raise VirtualIntegrationStateError(
                "runner: повторный run() того же экземпляра запрещён "
                "(каждый прогон — новая сборка и новый runner)")
        driver = HistoricalEventDriver(
            dataset=self._integration.config.dataset,
            clock=self._clock,
            runtime_sink=self._integration.sink,
            instrument_directory=self._integration.instrument_directory,
            execution_run_id=self._integration.config.execution_run_id,
            stream_epoch=self._integration.config.stream_epoch,
            source_label=self._integration.config.source_label,
        )
        self._driver = driver
        report = driver.run()
        self._report = report
        return report

    @property
    def report(self) -> DeliveryReport:
        if self._report is None:
            raise VirtualIntegrationStateError(
                "runner: отчёт доступен только после run()")
        return self._report

    def finalize_audit(self) -> Mapping[str, str]:
        """Завершающий шаг прогона: финальная сверка ВСЕХ слой-журналов
        с chain реального AuditLedger — РОВНО RECONCILED по каждому
        слою (ТЗ §6.5 п.11 в расширенной трактовке аудита §8.8 g-h).
        Fail-closed: любой не-RECONCILED статус поднимает ошибку."""
        if self._report is None:
            raise VirtualIntegrationStateError(
                "finalize_audit: прогон не выполнялся")
        if self._finalized:
            raise VirtualIntegrationStateError(
                "finalize_audit: повторный вызов запрещён")
        self._finalized = True
        return self._integration.reconcile_layers()


# --- внутренние утилиты ---------------------------------------------------------

def _unused_guard(*args: Any, **kwargs: Any) -> None:
    """Явная защита от случайного расширения scope (не используется)."""
    raise NotImplementedError
