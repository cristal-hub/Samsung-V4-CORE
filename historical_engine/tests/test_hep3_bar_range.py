# historical_engine/tests/test_hep3_bar_range.py
# SAMSUNG V4 — HISTORICAL ENGINE — TASK HE-P3-IMPLEMENTATION.
# Тесты ПЕРВОГО production BlockExecutor BAR_RANGE = high - low
# (ТЗ HE-P3 §6; числовая модель и контракт — HE-P2 §4, §9).
#
# ПРАВИЛА:
#   * только СУЩЕСТВУЮЩИЕ публичные API ядра: strategy_runtime,
#     block_registry, strategy_definitions, parameter_profiles,
#     strategy_passports, validators, historical_engine (HE-1/HE-3);
#   * регистрация — публичный BlockRegistry.register (H.2) + тонкая
#     обвязка HE-P1 register_production_executors; НИКАКИХ альтернативных
#     реестров/обходов проверок H.2/H.3;
#   * НЕТ торговой логики: ни порогов, ни BUY/SELL, ни условий, ни
#     стратегических фильтров. Definition runtime-интеграции — один
#     вычислительный блок БЕЗ entry_logic/parameters (минимальная
#     валидная definition); единственные условия/пороги сквозного
#     smoke-теста — ПРИНЯТЫЙ fixture-контур HE-3 (test_he4_results,
#     «Технический контур-фикстур ... НЕ является торговой стратегией»),
#     новые пороги НЕ изобретаются (ТЗ HE-P3 §6);
#   * НЕТ включения исполнения: режим HE-3 не нарушается (проверяется
#     инвариант execution_enabled == False в собранной интеграции);
#     НЕТ VirtualOrder/VirtualFill;
#   * детерминизм: фиксированные константы, 5-минутная сетка меток;
#     НЕТ системного времени/случайности/сети/окружения; файловые
#     записи — только pytest tmp_path (через принятый build_real_dataset).
import ast
import dataclasses
import importlib
import json
import math
import os

import pytest

from conftest import FIGI_A

import runtime_test_blocks
from runtime_test_blocks import RUNTIME_TEST_EXECUTORS

from block_registry import (
    BlockRegistry,
    load_catalog_document,
    load_catalog_into_registry,
)
from validators.canonical import validate_json_value
from validators.errors import RegistryError

from strategy_definitions import DefinitionDocument
from strategy_definitions.model import BlockInstance, BlockRole
from parameter_profiles import ParameterProfile
from parameter_profiles.validate import ProfileError, validate_profile
from strategy_passports.builder import build_passport
from strategy_runtime import (
    BlockExecutionContext,
    BlockExecutionError,
    BlockExecutionResult,
    BlockExecutor,
    EventProcessingResult,
    ExecutiveBlockRegistrationError,
    ExecutiveBlockRegistry,
    LifecycleStatus,
    RuntimeEventType,
    RuntimeManager,
    SequentialIdGenerator,
    UnsupportedBlock,
    make_event,
)

from historical_engine.data_source import HistoricalDataSource
from historical_engine.production_blocks import register_production_executors
from historical_engine.production_blocks.bar_range import BAR_RANGE_EXECUTOR
from historical_engine.virtual_integration import (
    VirtualHistoryRunner,
    VirtualIntegrationBuilder,
    VirtualRunConfig,
)

# принятые fixture-подходы HE-4 (публичные конструкторы контура HE-3)
from test_he4_results import (
    BINDINGS_ONE,
    DECISION_CONDITION_BINDINGS,
    EXECUTION_POLICY_VERSION,
    PRICE_SOURCE,
    RISK_CONSTRAINTS,
    RISK_PROFILE_ID,
    RISK_POLICY_VERSION,
    build_position_policy,
    build_real_dataset,
    make_definition_mapping,
    make_profile_mapping,
)

# --- детерминированные константы ---------------------------------------------

BAR_RANGE_INSTANCE_ID = "bar_range_r1"
INSTRUMENT_ID = "inst_bar_range"
EXECUTION_RUN_ID = "run_hep3_impl_01"
SMOKE_RUN_ID = "run_hep3_smoke_01"
IMPLEMENTATION_REF = (
    "historical_engine/production_blocks/bar_range.py::BAR_RANGE_EXECUTOR")

_BAR_RANGE_BLOCK_INSTANCE = BlockInstance(
    instance_id=BAR_RANGE_INSTANCE_ID,
    block_id="bar_range",
    block_version="1.0.0",
    role=BlockRole.ENTRY_FILTER)


def _event_time(sequence_number: int) -> str:
    """Детерминированная ISO-8601 UTC метка 5-минутной сетки
    (2026-01-05 10:00 + 5 мин * (n-1)); без системных часов."""
    minute_of_day = 10 * 60 + 5 * (sequence_number - 1)
    hour, minute = divmod(minute_of_day, 60)
    return f"2026-01-05T{hour:02d}:{minute:02d}:00Z"


def make_bar_context(*, high, low, volume=1000.0, sequence_number=1):
    """Реальный BAR_CLOSED RuntimeEvent (штатный конструктор, полная
    валидация ядра) + реальный BlockExecutionContext stateless-вызова
    (params={}, state={}).

    Геометрия корректна по построению: open = close = low
    (high >= max(open, close) == low; low <= min(open, close) == low).
    """
    payload = {"bar": {"open": low, "high": high, "low": low,
                       "close": low, "volume": volume}}
    event = make_event(
        event_id=f"bar_{sequence_number:04d}",
        event_type=RuntimeEventType.BAR_CLOSED,
        instrument_id=INSTRUMENT_ID,
        event_time=_event_time(sequence_number),
        sequence_number=sequence_number,
        payload=payload,
        source="hep3_bar_range_test",
        execution_run_id=EXECUTION_RUN_ID,
        stream_epoch=1,
    )
    return BlockExecutionContext(
        block_instance=_BAR_RANGE_BLOCK_INSTANCE,
        role=BlockRole.ENTRY_FILTER,
        params={},
        event=event,
        state={},
    )


# --- запись H.2 (HE-P2 §5.1, контракт НЕ переосмысливается) -------------------

def bar_range_spec_entry(*, block_id="bar_range", block_version="1.0.0",
                         status="IMPLEMENTED", fixture=False,
                         implementation_ref=IMPLEMENTATION_REF,
                         outputs=("bar_range",), param_specs=(),
                         stateful=False, state_requirements=()):
    """Точная запись H.2 по §5.1 принятой спецификации HE-P2 (16 ключей,
    формат block_catalog_v1); варианты для негативных веток — только
    именованные параметры (версия/статус/fixture/outputs/params/state)."""
    return {
        "block_id": block_id,
        "block_version": block_version,
        "contract_version": "block_contract_v1",
        "family": "volatility",
        "purpose": (
            "Вычислительный production-блок исторического контура: "
            "детерминированная мера диапазона бара bar_range = high - low "
            "из валидированного payload BAR_CLOSED. Только вычисляемая "
            "переменная для будущих DecisionDefinition; НЕ торговая "
            "логика, НЕ сигнал, НЕ BUY/SELL."),
        "inputs": ["BAR_CLOSED"],
        "outputs": list(outputs),
        "param_specs": list(param_specs),
        "required_history_hint": 0,
        "stateful": stateful,
        "state_requirements": list(state_requirements),
        "historical_engine_compatibility": {
            "supported": False,
            "engines": [],
            "notes": (
                "Реализация через BlockExecutor Stage H.3 "
                "(ExecutiveBlockRegistry); поддержка историческим движком "
                "заявляется после acceptance-аудита владельца (статус "
                "promote на TESTED/ENGINE_SUPPORTED — отдельное решение)."),
        },
        "usage_constraints": [
            "COMPUTATION_ONLY",
            "NOT_TRADING_LOGIC",
            "NOT_A_SIGNAL",
            "NOT_BUY_OR_SELL_DECISION",
            "NO_THRESHOLD_IN_BLOCK",
            "NO_PARAMETER_OPTIMIZATION",
        ],
        "status": status,
        "fixture": fixture,
        "implementation_ref": implementation_ref,
    }


def _runtime_definition_mapping():
    """Definition реального RuntimeInstance-контура: ПРИНЯТЫЙ fixture-
    контур HE-3 (3 технических блока, их параметры принадлежат принятой
    fixture-записи) + блок-экземпляр bar_range БЕЗ условий и БЕЗ новых
    параметров.

    ГРАНИЦА (зафиксирована фактической моделью H.2): definition из
    ОДНОГО paramless-блока несобираема — ParameterProfile.from_mapping
    запрещает пустой профиль параметров (parameter_profiles/model.py:
    217, fail-closed), поэтому минимальный собираемый контур использует
    принятый fixture-контур как носитель объявленных параметров. НИ
    ОДНОГО нового порога/условия/параметра НЕ изобретается."""
    definition_mapping = make_definition_mapping()
    definition_mapping["blocks"].append({
        "instance_id": BAR_RANGE_INSTANCE_ID,
        "block_id": "bar_range",
        "block_version": "1.0.0",
        "role": "entry_filter"})
    return definition_mapping


def _bar_range_owner_registries():
    """Рабочие владельческие реестры (ТЗ HE-P3 §5):
    BlockRegistry(allow_fixtures=False) + точная запись H.2 через
    публичный register + ExecutiveBlockRegistry + HE-P1 обвязка."""
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(bar_range_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    returned = register_production_executors(
        (BAR_RANGE_EXECUTOR,),
        executive_registry=executive_registry,
        specification_registry=spec_registry)
    assert returned is executive_registry
    return spec_registry, executive_registry


def _make_active_instance(executor=BAR_RANGE_EXECUTOR):
    """Реальный RuntimeInstance через публичный путь H.5/H.3
    (RuntimeManager.create_instance -> initialize -> start):
    спецификации — fixture-каталог принятого контура + production-запись
    bar_range; исполнители — RUNTIME_TEST_EXECUTORS + переданный
    вариант bar_range executor (для негативных веток ядра)."""
    spec_registry = _fixture_plus_bar_range_spec_registry()
    executive_registry = ExecutiveBlockRegistry()
    register_production_executors(
        tuple(RUNTIME_TEST_EXECUTORS) + (executor,),
        executive_registry=executive_registry,
        specification_registry=spec_registry)
    definition = DefinitionDocument.from_mapping(
        _runtime_definition_mapping())
    profile = ParameterProfile.from_mapping(make_profile_mapping())
    passport = build_passport(definition, spec_registry)
    manager = RuntimeManager(
        id_generator=SequentialIdGenerator(prefix="rti_hep3"))
    instance = manager.create_instance(
        definition=definition,
        profile=profile,
        passport=passport,
        specification_registry=spec_registry,
        executive_registry=executive_registry,
        instrument_id=INSTRUMENT_ID,
        execution_run_id=EXECUTION_RUN_ID,
    )
    instance.initialize()
    instance.start()
    return instance


def _fixture_plus_bar_range_spec_registry():
    """Спецификации сквозного smoke-теста: ПРИНЯТЫЙ fixture-каталог H.3
    (3 fixture-блока, их условия/пороги принадлежат принятому контуру) +
    production-запись bar_range (fixture=False). Реестр тестового scope;
    РАБОЧИЙ владельческий реестр без fixture проверяется отдельно
    (test_hep3_20 / test_hep3_24)."""
    catalog_path = os.path.join(
        os.path.dirname(os.path.abspath(runtime_test_blocks.__file__)),
        "data", "runtime_test_fixture_catalog_v1.json")
    with open(catalog_path, "r", encoding="utf-8") as handle:
        catalog = load_catalog_document(json.load(handle))
    registry = BlockRegistry(allow_fixtures=True)
    load_catalog_into_registry(catalog, registry)
    registry.register(bar_range_spec_entry())
    return registry


def _smoke_config(dataset, spec_registry, executive_registry):
    """VirtualRunConfig сквозного smoke-теста (ТЗ HE-P3 §6, HE-P2 §8):
    владельческие specification_registry/executive_registry; definition —
    ПРИНЯТЫЙ fixture-контур + блок-экземпляр bar_range БЕЗ условий;
    bindings/scoring-порог — принятые fixture-значения (новые пороги не
    изобретаются); поле execution_enabled в конфигурации НЕ существует
    (исполнение зафиксировано disabled уровнем HE-3)."""
    definition_mapping = make_definition_mapping()
    definition_mapping["blocks"].append({
        "instance_id": BAR_RANGE_INSTANCE_ID,
        "block_id": "bar_range",
        "block_version": "1.0.0",
        "role": "entry_filter"})
    return VirtualRunConfig(
        dataset=dataset,
        bindings=BINDINGS_ONE,
        definition_mapping=definition_mapping,
        profile_mapping=make_profile_mapping(),
        execution_run_id=SMOKE_RUN_ID,
        data_source_id="hep3_smoke_dataset_v1",
        execution_policy_version=EXECUTION_POLICY_VERSION,
        risk_constraints=RISK_CONSTRAINTS,
        risk_profile_id=RISK_PROFILE_ID,
        risk_policy_version=RISK_POLICY_VERSION,
        decision_condition_bindings=DECISION_CONDITION_BINDINGS,
        decision_scoring_threshold_param="score_threshold",
        position_policy=build_position_policy(),
        price_source_label=PRICE_SOURCE,
        specification_registry=spec_registry,
        executive_registry=executive_registry,
    )


# --- вспомогательные варианты исполнителя (негативные ветки ЯДРА) -------------

def _exec_with_extra_output(context):
    """Объявленные outputs совпадают со спецификацией, но результат
    содержит ЛИШНИЙ ключ — отклонение ожидается от ЯДРА
    (instance.py:635-641), а не от регистрации."""
    bar = context.event.payload["bar"]
    value = float(bar["high"]) - float(bar["low"])
    return BlockExecutionResult(
        outputs={"bar_range": value, "rogue_output": 1.0})


def _exec_with_next_state(context):
    """Stateless-вариант, возвращающий next_state — отклонение ЯДРА
    (instance.py:663-668: stateless-состояние не существует)."""
    bar = context.event.payload["bar"]
    value = float(bar["high"]) - float(bar["low"])
    return BlockExecutionResult(outputs={"bar_range": value},
                                next_state={"x": 1.0})


def _raising_execute(context):
    """Вариант с программным исключением (ValueError) — проверка
    штатного транзакционного отказа ядра (instance.py:621-629)."""
    raise ValueError("намеренный программный отказ теста HE-P3")


class _FakePayloadEvent:
    """НЕ RuntimeEvent: минимальный носитель payload ТОЛЬКО для
    прямого тестирования guard-ветки HE-P2 §4.4 (через валидированный
    вход ядра ветка недостижима — см. тест-документацию)."""

    def __init__(self, payload):
        self.payload = payload


class _FakeContext:
    """НЕ BlockExecutionContext: носитель .event для guard-теста."""

    def __init__(self, event):
        self.event = event


# === 1. ЧИСЛОВЫЕ ТЕСТЫ (ТЗ HE-P3 §6 «Числовые»; HE-P2 §4, §9 1-5) ============

def test_hep3_01_typical_bar():
    """Обычный бар: 100.0 - 90.0 = 10.0; результат — float."""
    result = BAR_RANGE_EXECUTOR.execute(
        make_bar_context(high=100.0, low=90.0))
    assert isinstance(result, BlockExecutionResult)
    assert result.outputs == {"bar_range": 10.0}
    assert isinstance(result.outputs["bar_range"], float)


def test_hep3_02_doji_high_equals_low_positive_zero():
    """high == low -> РОВНО положительный 0.0 (НЕ -0.0; HE-P2 §4.2:
    x - x = +0.0 в IEEE-754 round-to-nearest)."""
    value = BAR_RANGE_EXECUTOR.execute(
        make_bar_context(high=50.0, low=50.0)).outputs["bar_range"]
    assert value == 0.0
    assert math.copysign(1.0, value) == 1.0


def test_hep3_03_adjacent_doubles_one_ulp():
    """Соседние double (разность 1 ULP): конечный результат без
    исключений; subnormal-пара 5e-324/1e-323 — разность минимально
    возможного положительного double."""
    low = 1.0
    high = math.nextafter(low, math.inf)
    value = BAR_RANGE_EXECUTOR.execute(
        make_bar_context(high=high, low=low)).outputs["bar_range"]
    assert math.isfinite(value)
    assert value == 2.220446049250313e-16   # 1 ULP в районе 1.0
    # субнормальная пара соседних double (1 ULP у нижней границы)
    sub_low = 5e-324                        # минимальный положительный
    sub_high = math.nextafter(sub_low, math.inf)
    sub_value = BAR_RANGE_EXECUTOR.execute(
        make_bar_context(high=sub_high, low=sub_low)).outputs["bar_range"]
    assert sub_value == 5e-324
    assert math.isfinite(sub_value) and sub_value > 0.0


def test_hep3_04_subnormal_difference():
    """Допустимые subnormal-разности (3 * 5e-324 - 5e-324 = 2 ULP); тест
    3 матрицы HE-P2 §9: поднормальная разность корректна и JSON-safe."""
    low = 5e-324
    high = 3 * low                          # 1.5e-323, точно представимо
    value = BAR_RANGE_EXECUTOR.execute(
        make_bar_context(high=high, low=low)).outputs["bar_range"]
    assert value == 2 * low
    assert math.isfinite(value)
    validate_json_value({"bar_range": value}, "hep3 subnormal outputs")


def test_hep3_05_int_payload_result_is_float():
    """Целые значения входа (допустимы events.py:119-122, но не
    производятся цепочкой HE) -> результат float 10.0 (фиксация числовой
    модели float(...), HE-P2 §4.3 — НЕ округление)."""
    payload = {"bar": {"open": 90, "high": 100, "low": 90, "close": 90,
                       "volume": 5}}
    event = make_event(
        event_id="bar_int_0001",
        event_type=RuntimeEventType.BAR_CLOSED,
        instrument_id=INSTRUMENT_ID,
        event_time=_event_time(1),
        sequence_number=1,
        payload=payload,
        source="hep3_bar_range_test",
        execution_run_id=EXECUTION_RUN_ID,
        stream_epoch=1,
    )
    context = BlockExecutionContext(
        block_instance=_BAR_RANGE_BLOCK_INSTANCE,
        role=BlockRole.ENTRY_FILTER, params={},
        event=event, state={})
    value = BAR_RANGE_EXECUTOR.execute(context).outputs["bar_range"]
    assert value == 10.0
    assert isinstance(value, float)


def test_hep3_06_large_magnitudes_near_1e308():
    """Большие конечные значения около 1e308: разность конечна,
    неотрицательна, без overflow (DBL_MAX - 1.0 == DBL_MAX)."""
    dbl_max = 1.7976931348623157e308
    value_a = BAR_RANGE_EXECUTOR.execute(
        make_bar_context(high=1e308, low=1.0)).outputs["bar_range"]
    assert value_a == 1e308 and math.isfinite(value_a)
    value_b = BAR_RANGE_EXECUTOR.execute(
        make_bar_context(high=dbl_max, low=1.0)).outputs["bar_range"]
    assert value_b == dbl_max and math.isfinite(value_b)
    value_c = BAR_RANGE_EXECUTOR.execute(
        make_bar_context(high=1e308, low=9.9e307)).outputs["bar_range"]
    assert math.isfinite(value_c) and 0.0 < value_c <= 1e308


def test_hep3_07_result_always_finite_and_nonnegative():
    """Детерминированный набор баров (обычные/граничные/соседние/
    субнормальные/крупные): результат ВСЕГДА конечный и >= 0.0."""
    cases = (
        (100.0, 90.0), (50.0, 50.0),
        (math.nextafter(1.0, math.inf), 1.0),
        (5e-324, 5e-324), (1e-323, 5e-324), (1e308, 1.0),
        (1.7976931348623157e308, 1.0), (123.456, 122.999), (0.001, 0.0005),
        (2.0, 2.0),
    )
    for sequence, (high, low) in enumerate(cases, start=1):
        value = BAR_RANGE_EXECUTOR.execute(
            make_bar_context(high=high, low=low,
                             sequence_number=sequence)).outputs["bar_range"]
        assert math.isfinite(value), (high, low, value)
        assert value >= 0.0, (high, low, value)
        assert value <= float(high), (high, low, value)


def test_hep3_08_guard_rejects_nonfinite_value():
    """Guard HE-P2 §4.4: нечисловая бесконечность -> BlockExecutionError.
    Ветка НЕДОСТИЖИМА через валидированный вход ядра (payload BAR_CLOSED
    валидируется дважды до исполнителя); тест документирует семантику
    обороны в глубину на синтетическом носителе payload (НЕ RuntimeEvent)."""
    fake = _FakeContext(_FakePayloadEvent(
        {"bar": {"open": 1.0, "high": float("inf"), "low": 1.0,
                 "close": 1.0, "volume": 1.0}}))
    with pytest.raises(BlockExecutionError) as excinfo:
        BAR_RANGE_EXECUTOR.execute(fake)
    assert "bar_range" in str(excinfo.value)


def test_hep3_09_guard_rejects_negative_value():
    """Guard HE-P2 §4.4: отрицательная разность (нарушение OHLC-геометрии
    на синтетическом payload) -> BlockExecutionError; через ядро
    недостижимо (геометрия events.py:169-174)."""
    fake = _FakeContext(_FakePayloadEvent(
        {"bar": {"open": 2.0, "high": 1.0, "low": 2.0, "close": 2.0,
                 "volume": 1.0}}))
    with pytest.raises(BlockExecutionError) as excinfo:
        BAR_RANGE_EXECUTOR.execute(fake)
    assert "bar_range" in str(excinfo.value)


# === 2. КОНТРАКТ ИСПОЛНИТЕЛЯ (ТЗ HE-P3 §6; HE-P2 §9 6-9, 12) =================

def test_hep3_10_executor_identity_fields():
    """Идентичность исполнителя ровно по контракту ТЗ HE-P3 §3;
    stateless без initial_state; make_initial_state() возвращает {}."""
    assert isinstance(BAR_RANGE_EXECUTOR, BlockExecutor)
    assert BAR_RANGE_EXECUTOR.block_id == "bar_range"
    assert BAR_RANGE_EXECUTOR.block_version == "1.0.0"
    assert BAR_RANGE_EXECUTOR.outputs == ("bar_range",)
    assert BAR_RANGE_EXECUTOR.param_names == ()
    assert BAR_RANGE_EXECUTOR.stateful is False
    assert BAR_RANGE_EXECUTOR.initial_state is None
    assert BAR_RANGE_EXECUTOR.make_initial_state() == {}
    assert "НЕ торговая логика" in BAR_RANGE_EXECUTOR.description


def test_hep3_11_exactly_one_output_json_safe():
    """Ровно один output-ключ bar_range; значение float и JSON-safe
    (validate_json_value ядра — правило HE-P2 §4.1)."""
    result = BAR_RANGE_EXECUTOR.execute(
        make_bar_context(high=110.0, low=97.5))
    assert set(result.outputs.keys()) == {"bar_range"}
    value = result.outputs["bar_range"]
    assert isinstance(value, float) and value == 12.5
    validate_json_value(dict(result.outputs), "hep3 test outputs")


def test_hep3_12_stateless_no_next_state():
    """Stateless: next_state НЕ возвращается ни на одном вызове."""
    for sequence in (1, 2, 3):
        result = BAR_RANGE_EXECUTOR.execute(
            make_bar_context(high=101.0, low=100.0,
                             sequence_number=sequence))
        assert result.next_state is None


def test_hep3_13_repeated_computation_identical():
    """Повторное вычисление ОДНОГО события даёт идентичный (побитово)
    результат; повторное использование того же context — идентичный
    результат (чистая функция без скрытого состояния)."""
    context = make_bar_context(high=100.0, low=90.0)
    first = BAR_RANGE_EXECUTOR.execute(context)
    second = BAR_RANGE_EXECUTOR.execute(context)
    assert first.outputs == second.outputs
    assert repr(first.outputs["bar_range"]) == \
        repr(second.outputs["bar_range"])
    third = BAR_RANGE_EXECUTOR.execute(
        make_bar_context(high=100.0, low=90.0))
    assert third.outputs == first.outputs


def test_hep3_14_wrong_outputs_rejected_at_registration():
    """Неправильный (лишний) output исполнителя отклоняется ЯДРОМ при
    регистрации: ExecutiveBlockRegistrationError (blocks.py:176-182)."""
    rogue = dataclasses.replace(
        BAR_RANGE_EXECUTOR, outputs=("bar_range", "undeclared_output"))
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(bar_range_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (rogue,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


def test_hep3_15_wrong_outputs_rejected_at_runtime_core():
    """Исполнитель с совпадающими заявленными outputs, но лишним ключом в
    фактическом результате: отказ ЯДРА на событии (BlockExecutionError,
    instance.py:630-641), состояние не меняется."""
    rogue = dataclasses.replace(BAR_RANGE_EXECUTOR,
                                execute=_exec_with_extra_output)
    instance = _make_active_instance(executor=rogue)
    version_before = instance.state_version
    with pytest.raises(BlockExecutionError) as excinfo:
        instance.process_event(make_event(
            event_id="bar_rogue_0001",
            event_type=RuntimeEventType.BAR_CLOSED,
            instrument_id=INSTRUMENT_ID,
            event_time=_event_time(1),
            sequence_number=1,
            payload={"bar": {"open": 90.0, "high": 100.0, "low": 90.0,
                             "close": 90.0, "volume": 1000.0}},
            source="hep3_bar_range_test",
            execution_run_id=EXECUTION_RUN_ID,
            stream_epoch=1))
    assert "rogue_output" in str(excinfo.value) or "outputs" in \
        str(excinfo.value)
    assert instance.state_version == version_before
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE


def test_hep3_16_stateless_next_state_rejected_at_core():
    """stateless-исполнитель, вернувший next_state: отказ ЯДРА
    (BlockExecutionError, instance.py:663-668); регистрация такой
    реализации НЕВОЗМОЖНА отдельно (stateful mismatch), здесь
    проверяется именно runtime-ветка."""
    variant = dataclasses.replace(BAR_RANGE_EXECUTOR,
                                  execute=_exec_with_next_state)
    instance = _make_active_instance(executor=variant)
    with pytest.raises(BlockExecutionError):
        instance.process_event(make_event(
            event_id="bar_nextstate_0001",
            event_type=RuntimeEventType.BAR_CLOSED,
            instrument_id=INSTRUMENT_ID,
            event_time=_event_time(1),
            sequence_number=1,
            payload={"bar": {"open": 90.0, "high": 100.0, "low": 90.0,
                             "close": 90.0, "volume": 1000.0}},
            source="hep3_bar_range_test",
            execution_run_id=EXECUTION_RUN_ID,
            stream_epoch=1))
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE


def test_hep3_17_executor_exception_transactional_refusal():
    """Исключение исполнителя -> штатный отказ ядра БЕЗ частичного
    изменения состояния: state_version/статус не меняются; повторная
    доставка ТОГО ЖЕ event_id возможна (дубликат-гвард не blacklist'ит
    несостоявшуюся доставку — событие не было закоммичено)."""
    broken = dataclasses.replace(BAR_RANGE_EXECUTOR,
                                 execute=_raising_execute)
    instance = _make_active_instance(executor=broken)
    version_before = instance.state_version
    event = make_event(
        event_id="bar_fail_0001",
        event_type=RuntimeEventType.BAR_CLOSED,
        instrument_id=INSTRUMENT_ID,
        event_time=_event_time(1),
        sequence_number=1,
        payload={"bar": {"open": 90.0, "high": 100.0, "low": 90.0,
                         "close": 90.0, "volume": 1000.0}},
        source="hep3_bar_range_test",
        execution_run_id=EXECUTION_RUN_ID,
        stream_epoch=1)
    with pytest.raises(BlockExecutionError):
        instance.process_event(event)
    assert instance.state_version == version_before
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE
    # повторная доставка того же event_id: снова отказ исполнителя
    # (НЕ DuplicateEvent — событие не было закоммичено при отказе)
    with pytest.raises(BlockExecutionError):
        instance.process_event(event)
    assert instance.state_version == version_before


def test_hep3_18_stateful_mismatch_rejected():
    """stateful-вариант против stateless-спецификации: отказ ядра
    ExecutiveBlockRegistrationError (blocks.py:170-175)."""
    mismatched = dataclasses.replace(BAR_RANGE_EXECUTOR, stateful=True)
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(bar_range_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (mismatched,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


def test_hep3_19_extra_param_names_rejected():
    """Лишние param_names против param_specs=() спецификации: отказ ядра
    ExecutiveBlockRegistrationError (blocks.py:183-189)."""
    rogue = dataclasses.replace(BAR_RANGE_EXECUTOR,
                                param_names=("rogue_threshold",))
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(bar_range_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (rogue,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


# === 3. РЕГИСТРАЦИЯ (ТЗ HE-P3 §5-6; HE-P2 §7, §9 14-19) ======================

def test_hep3_20_correct_spec_and_executor_registered():
    """Корректная H.2 запись + корректный executor регистрируются через
    публичные API: BlockRegistry.register + register_production_executors;
    require() возвращает ИМЕННО переданный экземпляр."""
    spec_registry, executive_registry = _bar_range_owner_registries()
    registration = spec_registry.get("bar_range", "1.0.0")
    assert registration is not None
    assert registration.status.value == "IMPLEMENTED"
    assert registration.fixture is False
    assert registration.stateful is False
    assert tuple(registration.outputs) == ("bar_range",)
    assert executive_registry.count() == 1
    assert executive_registry.require("bar_range", "1.0.0") \
        is BAR_RANGE_EXECUTOR
    assert executive_registry.registered_keys() == (("bar_range", "1.0.0"),)


def test_hep3_21_unknown_block_id_rejected():
    """Неизвестный block_id (записи в реестре спецификаций нет):
    UnsupportedBlock (blocks.py:150-157); реестр исполнителей пуст."""
    phantom = dataclasses.replace(BAR_RANGE_EXECUTOR,
                                  block_id="phantom_range")
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(bar_range_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(UnsupportedBlock):
        register_production_executors(
            (phantom,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


def test_hep3_22_version_mismatch_rejected():
    """Несовпадение block_version (пары (block_id, version) нет в
    реестре): UnsupportedBlock — «нечёткого» сопоставления версий не
    существует (blocks.py:150-157; каталог HE-P1 §3 п.3)."""
    other_version = dataclasses.replace(BAR_RANGE_EXECUTOR,
                                        block_version="1.1.0")
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(bar_range_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(UnsupportedBlock):
        register_production_executors(
            (other_version,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


def test_hep3_23_specified_status_rejected():
    """Статус SPECIFIED записи: исполнение запрещено — UnsupportedBlock
    (blocks.py:158-163; ограничение H.2 SPECIFIED ONLY сохраняется)."""
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(bar_range_spec_entry(
        status="SPECIFIED", implementation_ref=None))
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(UnsupportedBlock) as excinfo:
        register_production_executors(
            (BAR_RANGE_EXECUTOR,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert "SPECIFIED" in str(excinfo.value)
    assert executive_registry.count() == 0


def test_hep3_24_fixture_true_rejected_in_working_registry():
    """fixture=true не проходит в рабочий реестр (allow_fixtures=False):
    RegistryError (registry.py:50-54); сочетание SPECIFIED+fixture
    запрещено моделью H.2 (model.py:338-341)."""
    working_registry = BlockRegistry(allow_fixtures=False)
    with pytest.raises(RegistryError):
        working_registry.register(bar_range_spec_entry(
            status="REGISTERED", fixture=True, implementation_ref=None))
    with pytest.raises(RegistryError):
        working_registry.register(bar_range_spec_entry(
            status="SPECIFIED", fixture=True, implementation_ref=None))
    assert working_registry.get("bar_range", "1.0.0") is None


def test_hep3_25_repeated_registration_rejected():
    """Повторная регистрация того же (block_id, block_version): отказ
    ядра ExecutiveBlockRegistrationError (blocks.py:190-195); счётчик
    и состав не меняются, «тихой» замены не существует."""
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(bar_range_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    register_production_executors(
        (BAR_RANGE_EXECUTOR,),
        executive_registry=executive_registry,
        specification_registry=spec_registry)
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (BAR_RANGE_EXECUTOR,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 1
    assert executive_registry.require("bar_range", "1.0.0") \
        is BAR_RANGE_EXECUTOR


def test_hep3_26_implementation_ref_resolves_to_real_instance():
    """implementation_ref записи соответствует РЕАЛЬНОМУ модулю и
    экземпляру: файл существует, модуль импортируется, атрибут — ТОТ ЖЕ
    объект BAR_RANGE_EXECUTOR (формат "<путь>::<ИМЯ_ЭКЗЕМПЛЯРА>")."""
    entry = bar_range_spec_entry()
    assert entry["implementation_ref"] == IMPLEMENTATION_REF
    path_part, separator, attribute = IMPLEMENTATION_REF.partition("::")
    assert separator == "::" and attribute == "BAR_RANGE_EXECUTOR"
    import historical_engine.production_blocks as package
    package_dir = os.path.dirname(os.path.abspath(package.__file__))
    assert os.path.isfile(os.path.join(package_dir, "bar_range.py"))
    module_name = path_part.replace("/", ".")[:-len(".py")]
    module = importlib.import_module(module_name)
    resolved = getattr(module, attribute)
    assert resolved is BAR_RANGE_EXECUTOR
    assert isinstance(resolved, BlockExecutor)


# === 4. ПАРАМЕТРЫ И ПРОФИЛЬ (ТЗ HE-P3 §6; HE-P2 §3.3, §9 9) ==================

def test_hep3_27_empty_param_contract_passes_profile():
    """param_names=(): блок bar_range НЕ требует параметров — в профиля
    принятого контура нет ни одной привязки bar_range_r1.*, полная
    валидация H.2 (validate_profile) проходит, паспорт строится, а
    executor параметров не получает (context.params == {}). ГРАНИЦА:
    пустой профиль параметров в H.2 физически невозможен
    (parameter_profiles/model.py:217), поэтому носителем объявленных
    параметров служит принятый fixture-контур (новые параметры не
    изобретаются)."""
    spec_registry = _fixture_plus_bar_range_spec_registry()
    definition = DefinitionDocument.from_mapping(
        _runtime_definition_mapping())
    profile_mapping = make_profile_mapping()
    bar_range_keys = [name for name in profile_mapping["params"]
                      if name.startswith(f"{BAR_RANGE_INSTANCE_ID}.")]
    assert bar_range_keys == []
    validated = validate_profile(
        ParameterProfile.from_mapping(profile_mapping), definition,
        spec_registry)
    assert validated.profile is not None
    passport = build_passport(definition, spec_registry)
    assert passport is not None
    context = make_bar_context(high=100.0, low=90.0)
    assert dict(context.params) == {}
    assert BAR_RANGE_EXECUTOR.execute(context).outputs == \
        {"bar_range": 10.0}


def test_hep3_28_undeclared_param_rejected_by_profile():
    """Параметр профиля для экземпляра bar_range НЕ объявлен блока
    (param_specs=()): отказ H.2 валидации профиля ProfileError
    (validate.py:87-91 — привязка на необъявленный параметр)."""
    spec_registry = _fixture_plus_bar_range_spec_registry()
    definition = DefinitionDocument.from_mapping(
        _runtime_definition_mapping())
    profile_mapping = make_profile_mapping()
    rogue_param = f"{BAR_RANGE_INSTANCE_ID}.rogue_threshold"
    profile_mapping["params"][rogue_param] = 1.0
    profile_mapping["param_spec_bindings"].append({
        "param_name": rogue_param,
        "source": {"kind": "block_instance",
                   "instance_id": BAR_RANGE_INSTANCE_ID}})
    with pytest.raises(ProfileError):
        validate_profile(
            ParameterProfile.from_mapping(profile_mapping),
            definition, spec_registry)


# === 5. RUNTIME-ИНТЕГРАЦИЯ (ТЗ HE-P3 §6; HE-P2 §8, §9 10-11, 20-23) ==========

def test_hep3_29_runtime_instance_block_outputs_visible(source):
    """Реальный RuntimeInstance (публичный путь H.5/H.3) + BAR_CLOSED:
    результат bar_range появляется в EventProcessingResult.block_outputs
    по instance_id; state_version монотонна; статус ACTIVE; значение
    совпадает с прямой функцией. Контуры fixture-блоков исполняются
    штатно рядом (block_outputs содержит их instance_id)."""
    assert isinstance(source, HistoricalDataSource)
    instance = _make_active_instance()
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE
    event_first = make_event(
        event_id="bar_rt_0001",
        event_type=RuntimeEventType.BAR_CLOSED,
        instrument_id=INSTRUMENT_ID,
        event_time=_event_time(1),
        sequence_number=1,
        payload={"bar": {"open": 90.0, "high": 100.0, "low": 90.0,
                         "close": 95.0, "volume": 1000.0}},
        source="hep3_bar_range_test",
        execution_run_id=EXECUTION_RUN_ID,
        stream_epoch=1)
    result_first = instance.process_event(event_first)
    assert isinstance(result_first, EventProcessingResult)
    assert result_first.kind == "event"
    assert result_first.block_outputs[BAR_RANGE_INSTANCE_ID] == \
        {"bar_range": 10.0}
    assert BAR_RANGE_INSTANCE_ID in result_first.block_outputs
    assert set(result_first.block_outputs.keys()) == \
        {"const_value", "counter", "price_delta", BAR_RANGE_INSTANCE_ID}
    assert result_first.state_version_after == 2
    event_second = make_event(
        event_id="bar_rt_0002",
        event_type=RuntimeEventType.BAR_CLOSED,
        instrument_id=INSTRUMENT_ID,
        event_time=_event_time(2),
        sequence_number=2,
        payload={"bar": {"open": 88.5, "high": 101.0, "low": 88.5,
                         "close": 92.0, "volume": 1100.0}},
        source="hep3_bar_range_test",
        execution_run_id=EXECUTION_RUN_ID,
        stream_epoch=1)
    result_second = instance.process_event(event_second)
    assert result_second.block_outputs[BAR_RANGE_INSTANCE_ID] == \
        {"bar_range": 12.5}
    assert result_second.state_version_after == 3
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE


def test_hep3_30_full_he3_smoke_with_owner_registries(source, data_dir):
    """Сквозной smoke-тест через HE-3 с владельческими реестрами
    (ТЗ HE-P3 §6 «Дополнительно»): VirtualRunConfig со своими
    specification_registry/executive_registry (fixture-каталог принятого
    контура + production-запись bar_range), definition — принятый
    fixture-контур + блок-экземпляр bar_range БЕЗ новых условий/порогов.
    DELIVERED 8/8 ДОКАЗЫВАЕТ исполнение bar_range на каждом событии:
    отказ любого блока отклонил бы событие целиком (fail-closed
    instance.py:621-629), и DELIVERED был бы невозможен. Инварианты
    режима: исполнение выключено, ноль ордеров/fills, только
    order_not_created/EXECUTION_NOT_PERMITTED, аудит RECONCILED.
    Сырое значение в журналы HE-3 НЕ попадает (HE-P2 §8.4) — наблюдаемая
    видимость block_outputs проверена на RuntimeInstance
    (test_hep3_29)."""
    assert isinstance(source, HistoricalDataSource)
    dataset = build_real_dataset(source, data_dir, figis=(FIGI_A,), rows=8)
    spec_registry = _fixture_plus_bar_range_spec_registry()
    executive_registry = ExecutiveBlockRegistry()
    register_production_executors(
        tuple(RUNTIME_TEST_EXECUTORS) + (BAR_RANGE_EXECUTOR,),
        executive_registry=executive_registry,
        specification_registry=spec_registry)
    assert executive_registry.count() == 4
    config = _smoke_config(dataset, spec_registry, executive_registry)
    integration = VirtualIntegrationBuilder().build(config)
    runner = VirtualHistoryRunner(integration)
    report = runner.run()
    assert report.status == "DELIVERED"
    assert report.prepared_event_count == 8
    assert report.delivered_count == 8
    assert report.stop_error is None
    # режим HE-3 не нарушен: исполнение выключено на уровне сборки
    assert integration.execution_enabled is False
    snapshot = integration.engine.snapshot()
    assert snapshot.order_count == 0
    assert snapshot.fill_count == 0
    assert integration.engine.pending_orders() == ()
    records = integration.engine.journal.all_records()
    kinds = {record["kind"] for record in records}
    assert "order_created" not in kinds
    assert "fill_created" not in kinds
    assert "fill_applied" not in kinds
    not_created = [record for record in records
                   if record["kind"] == "order_not_created"]
    assert len(not_created) >= 1
    assert all(record["payload"]["reason"] == "EXECUTION_NOT_PERMITTED"
               for record in not_created)
    statuses = runner.finalize_audit()
    assert set(statuses.values()) == {"RECONCILED"}


def test_hep3_31_two_full_runs_identical_digests(source, data_dir):
    """Детерминизм (HE-P2 §9 тест 11, прецедент HE-3 T10): два полных
    прогона одного набора на свежих сборках — идентичные digests
    decision-журнала и всех слой-журналов."""
    assert isinstance(source, HistoricalDataSource)
    dataset = build_real_dataset(source, data_dir, figis=(FIGI_A,), rows=8)
    spec_registry = _fixture_plus_bar_range_spec_registry()
    executive_registry = ExecutiveBlockRegistry()
    register_production_executors(
        tuple(RUNTIME_TEST_EXECUTORS) + (BAR_RANGE_EXECUTOR,),
        executive_registry=executive_registry,
        specification_registry=spec_registry)

    def build_and_run():
        config = _smoke_config(dataset, spec_registry, executive_registry)
        integration = VirtualIntegrationBuilder().build(config)
        runner = VirtualHistoryRunner(integration)
        report = runner.run()
        assert report.status == "DELIVERED"
        assert report.delivered_count == 8
        runner.finalize_audit()
        return integration

    first = build_and_run()
    second = build_and_run()
    assert first.decision_engine.journal.digest() == \
        second.decision_engine.journal.digest()
    for layer, journal in first.layer_journals.items():
        assert journal.digest() == second.layer_journals[layer].digest(), \
            layer


# === 6. AST-ГРАНИЦЫ МОДУЛЯ (ТЗ HE-P3 §4; HE-P2 §9 тест 22) ===================

_ALLOWED_IMPORT_ROOTS = {"math", "strategy_runtime"}
_FORBIDDEN_IMPORT_ROOTS = {
    "os", "sys", "json", "random", "uuid", "secrets", "socket",
    "subprocess", "datetime", "time", "pathlib", "io", "glob",
    "tempfile", "shutil", "ctypes", "http", "urllib", "ftplib",
    "asyncio", "threading", "multiprocessing", "pickle", "marshal",
    "importlib", "contextlib", "atexit", "signal", "resource",
    # торговые/исполнительные/аудит слои — запрещены исполнителю
    "decision_engine", "decision_stream", "signal_interpretation",
    "risk_gate", "virtual_position", "virtual_execution",
    "audit_ledger", "execution_audit_glue", "runtime_orchestration",
    "block_registry", "runtime_test_blocks", "historical_engine",
}
_FORBIDDEN_CALL_NAMES = {
    "open", "eval", "exec", "compile", "input", "__import__",
}
_FORBIDDEN_ATTRIBUTE_CALLS = {
    "now", "utcnow", "time", "time_ns", "random", "uuid4", "urlopen",
    "system", "popen", "getenv", "environ",
}


def _bar_range_module_source():
    """Исходник реализованного модуля (только чтение)."""
    import historical_engine.production_blocks.bar_range as bar_range_module
    with open(bar_range_module.__file__, "r", encoding="utf-8") as handle:
        return handle.read()


def _iter_import_roots(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                yield None
            else:
                yield (node.module or "").split(".")[0]


def test_hep3_32_ast_boundaries_of_bar_range_module():
    """AST: импорты исполнителя ограничены {math, strategy_runtime};
    НЕТ классов, НЕТ запрещённых вызовов (ФС/время/случайность/сеть/
    окружение/динамический код); переменные уровня модуля — только
    __all__ и неизменяемый экземпляр BAR_RANGE_EXECUTOR (frozen
    dataclass, без глобального изменяемого состояния)."""
    tree = ast.parse(_bar_range_module_source())
    roots = set(_iter_import_roots(tree))
    assert roots <= _ALLOWED_IMPORT_ROOTS, \
        f"импорты вне allowlist: {sorted(roots - _ALLOWED_IMPORT_ROOTS)}"
    assert not (roots & _FORBIDDEN_IMPORT_ROOTS)
    module_level_assign_targets = set()
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) \
                else [node.target]
            for target in targets:
                assert isinstance(target, ast.Name)
                module_level_assign_targets.add(target.id)
    assert module_level_assign_targets == \
        {"__all__", "BAR_RANGE_EXECUTOR"}
    function_names = {node.name for node in tree.body
                      if isinstance(node, ast.FunctionDef)}
    assert function_names == {"_bar_range_execute"}
    for node in ast.walk(tree):
        assert not isinstance(node, ast.ClassDef), \
            "исполнитель не вводит классов (экземпляр frozen dataclass)"
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name):
                assert func.id not in _FORBIDDEN_CALL_NAMES
            if isinstance(func, ast.Attribute):
                assert func.attr not in _FORBIDDEN_ATTRIBUTE_CALLS
