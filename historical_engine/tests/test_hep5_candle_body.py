# historical_engine/tests/test_hep5_candle_body.py
# SAMSUNG V4 — HISTORICAL ENGINE — TASK HE-P5-IMPLEMENTATION.
# Тесты ВТОРОГО production BlockExecutor CANDLE_BODY = abs(close - open)
# (ТЗ HE-P5 §8; прецедент — принятый test_hep3_bar_range.py).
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
#     вычислительный блок БЕЗ entry_logic/параметров (минимальная
#     валидная definition); единственные условия/пороги сквозного
#     smoke-теста — ПРИНЯТЫЙ fixture-контур HE-3 (test_he4_results),
#     новые пороги НЕ изобретаются (ТЗ HE-P5 §8);
#   * НЕТ включения исполнения: режим HE-3 не нарушается (инвариант
#     execution_enabled == False в собранной интеграции проверяется);
#     НЕТ VirtualOrder/VirtualFill;
#   * детерминизм: фиксированные константы, 5-минутная сетка меток;
#     НЕТ системного времени/случайности/сети/окружения; файловые
#     записи — только pytest tmp_path (через принятый build_real_dataset).
#
# ГРАНИЦЫ (зафиксированы честно, НЕ обходятся):
#   * HE-4 НЕ собирает сырое значение candle_body автоматически
#     (граница как у bar_range, HE-P2 §8.4); видимость результата
#     доказана на EventProcessingResult.block_outputs реального
#     RuntimeInstance (test_hep5_34);
#   * содержимое implementation_ref ядром при регистрации НЕ сверяется
#     (model.py:312-315 — только строка; blocks.py:130-198 — статус/
#     outputs/params/stateful); неверная ссылка обнаруживается
#     процедурой резолюции владельца (test_hep5_30, прецедент
#     test_hep3_26);
#   * событие НЕ BAR_CLOSED отвергается исполнителем fail-closed
#     (ТЗ HE-P5 §5) — и ПРЯМО, и через реальное ядро (test_hep5_17/
#     test_hep5_18: instance.py:601+ исполняет блоки на всех событиях
#     кроме RESET, поэтому постороннее событие в ядре — штатный
#     транзакционный отказ, состояние не меняется).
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
from historical_engine.production_blocks.candle_body import (
    CANDLE_BODY_EXECUTOR,
)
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

CANDLE_BODY_INSTANCE_ID = "candle_body_r1"
INSTRUMENT_ID = "inst_candle_body"
EXECUTION_RUN_ID = "run_hep5_impl_01"
SMOKE_RUN_ID = "run_hep5_smoke_01"
IMPLEMENTATION_REF = (
    "historical_engine/production_blocks/candle_body.py::"
    "CANDLE_BODY_EXECUTOR")

_CANDLE_BODY_BLOCK_INSTANCE = BlockInstance(
    instance_id=CANDLE_BODY_INSTANCE_ID,
    block_id="candle_body",
    block_version="1.0.0",
    role=BlockRole.ENTRY_FILTER)


def _event_time(sequence_number: int) -> str:
    """Детерминированная ISO-8601 UTC метка 5-минутной сетки
    (2026-01-05 10:00 + 5 мин * (n-1)); без системных часов."""
    minute_of_day = 10 * 60 + 5 * (sequence_number - 1)
    hour, minute = divmod(minute_of_day, 60)
    return f"2026-01-05T{hour:02d}:{minute:02d}:00Z"


def make_body_context(*, open_price, high, low, close_price,
                      volume=1000.0, sequence_number=1):
    """Реальный BAR_CLOSED RuntimeEvent (штатный конструктор, полная
    валидация ядра, включая OHLC-геометрию events.py:169-174) + реальный
    BlockExecutionContext stateless-вызова (params={}, state={})."""
    payload = {"bar": {"open": open_price, "high": high, "low": low,
                       "close": close_price, "volume": volume}}
    event = make_event(
        event_id=f"bar_{sequence_number:04d}",
        event_type=RuntimeEventType.BAR_CLOSED,
        instrument_id=INSTRUMENT_ID,
        event_time=_event_time(sequence_number),
        sequence_number=sequence_number,
        payload=payload,
        source="hep5_candle_body_test",
        execution_run_id=EXECUTION_RUN_ID,
        stream_epoch=1,
    )
    return BlockExecutionContext(
        block_instance=_CANDLE_BODY_BLOCK_INSTANCE,
        role=BlockRole.ENTRY_FILTER,
        params={},
        event=event,
        state={},
    )


def make_non_bar_event(*, event_type, payload, sequence_number=1):
    """Реальный RuntimeEvent ПОСТОРОННЕГО типа (штатный конструктор,
    полная валидация ядра) — для fail-closed тестов ТЗ HE-P5 §5/§8.11."""
    return make_event(
        event_id=f"{event_type.value.lower()}_{sequence_number:04d}",
        event_type=event_type,
        instrument_id=INSTRUMENT_ID,
        event_time=_event_time(sequence_number),
        sequence_number=sequence_number,
        payload=payload,
        source="hep5_candle_body_test",
        execution_run_id=EXECUTION_RUN_ID,
        stream_epoch=1,
    )


# --- запись H.2 (ТЗ HE-P5 §5-6, ровно 16 ключей _ENTRY_KEYS) ------------------

def candle_body_spec_entry(*, block_id="candle_body",
                           block_version="1.0.0", status="IMPLEMENTED",
                           fixture=False,
                           implementation_ref=IMPLEMENTATION_REF,
                           outputs=("candle_body",), param_specs=(),
                           stateful=False, state_requirements=()):
    """Точная запись H.2 по ТЗ HE-P5 §5-6 (16 ключей, формат
    block_catalog_v1); варианты для негативных веток — только именованные
    параметры (версия/статус/fixture/outputs/params/state/ref)."""
    return {
        "block_id": block_id,
        "block_version": block_version,
        "contract_version": "block_contract_v1",
        "family": "volatility",
        "purpose": (
            "Вычислительный production-блок исторического контура: "
            "детерминированная мера тела свечи candle_body = "
            "abs(close - open) из валидированного payload BAR_CLOSED. "
            "Только вычисляемая переменная для будущих "
            "DecisionDefinition; НЕ торговая логика, НЕ сигнал, "
            "НЕ BUY/SELL."),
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
    fixture-записи) + блок-экземпляр candle_body БЕЗ условий и БЕЗ новых
    параметров.

    ГРАНИЦА (зафиксирована фактической моделью H.2): definition из
    ОДНОГО paramless-блока несобираема — ParameterProfile.from_mapping
    запрещает пустой профиль параметров (parameter_profiles/model.py:
    217, fail-closed), поэтому минимальный собираемый контур использует
    принятый fixture-контур как носитель объявленных параметров. НИ
    ОДНОГО нового порога/условия/параметра НЕ изобретается."""
    definition_mapping = make_definition_mapping()
    definition_mapping["blocks"].append({
        "instance_id": CANDLE_BODY_INSTANCE_ID,
        "block_id": "candle_body",
        "block_version": "1.0.0",
        "role": "entry_filter"})
    return definition_mapping


def _candle_body_owner_registries():
    """Рабочие владельческие реестры (ТЗ HE-P5 §6):
    BlockRegistry(allow_fixtures=False) + точная запись H.2 через
    публичный register + ExecutiveBlockRegistry + HE-P1 обвязка."""
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(candle_body_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    returned = register_production_executors(
        (CANDLE_BODY_EXECUTOR,),
        executive_registry=executive_registry,
        specification_registry=spec_registry)
    assert returned is executive_registry
    return spec_registry, executive_registry


def _fixture_plus_candle_body_spec_registry():
    """Спецификации сквозного smoke-теста: ПРИНЯТЫЙ fixture-каталог H.3
    (3 fixture-блока, их условия/пороги принадлежат принятому контуру) +
    production-запись candle_body (fixture=False). Реестр тестового
    scope; РАБОЧИЙ владельческий реестр без fixture проверяется отдельно
    (test_hep5_19 / test_hep5_37)."""
    catalog_path = os.path.join(
        os.path.dirname(os.path.abspath(runtime_test_blocks.__file__)),
        "data", "runtime_test_fixture_catalog_v1.json")
    with open(catalog_path, "r", encoding="utf-8") as handle:
        catalog = load_catalog_document(json.load(handle))
    registry = BlockRegistry(allow_fixtures=True)
    load_catalog_into_registry(catalog, registry)
    registry.register(candle_body_spec_entry())
    return registry


def _make_active_instance(executor=CANDLE_BODY_EXECUTOR):
    """Реальный RuntimeInstance через публичный путь H.5/H.3
    (RuntimeManager.create_instance -> initialize -> start):
    спецификации — fixture-каталог принятого контура + production-запись
    candle_body; исполнители — RUNTIME_TEST_EXECUTORS + переданный
    вариант candle_body executor (для негативных веток ядра)."""
    spec_registry = _fixture_plus_candle_body_spec_registry()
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
        id_generator=SequentialIdGenerator(prefix="rti_hep5"))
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


def _smoke_config(dataset, spec_registry, executive_registry):
    """VirtualRunConfig сквозного smoke-теста (ТЗ HE-P5 §8.17):
    владельческие specification_registry/executive_registry; definition —
    ПРИНЯТЫЙ fixture-контур + блок-экземпляр candle_body БЕЗ условий;
    bindings/scoring-порог — принятые fixture-значения (новые пороги не
    изобретаются); поле execution_enabled в конфигурации НЕ существует
    (исполнение зафиксировано disabled уровнем HE-3)."""
    definition_mapping = make_definition_mapping()
    definition_mapping["blocks"].append({
        "instance_id": CANDLE_BODY_INSTANCE_ID,
        "block_id": "candle_body",
        "block_version": "1.0.0",
        "role": "entry_filter"})
    return VirtualRunConfig(
        dataset=dataset,
        bindings=BINDINGS_ONE,
        definition_mapping=definition_mapping,
        profile_mapping=make_profile_mapping(),
        execution_run_id=SMOKE_RUN_ID,
        data_source_id="hep5_smoke_dataset_v1",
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
    value = abs(float(bar["close"]) - float(bar["open"]))
    return BlockExecutionResult(
        outputs={"candle_body": value, "rogue_output": 1.0})


def _exec_with_next_state(context):
    """Stateless-вариант, возвращающий next_state — отклонение ЯДРА
    (instance.py:663-668: stateless-состояние не существует)."""
    bar = context.event.payload["bar"]
    value = abs(float(bar["close"]) - float(bar["open"]))
    return BlockExecutionResult(outputs={"candle_body": value},
                                next_state={"x": 1.0})


def _raising_execute(context):
    """Вариант с программным исключением (ValueError) — проверка
    штатного транзакционного отказа ядра (instance.py:621-629)."""
    raise ValueError("намеренный программный отказ теста HE-P5")


class _FakePayloadEvent:
    """НЕ RuntimeEvent: носитель payload и event_type=BAR_CLOSED
    ТОЛЬКО для прямого тестирования минимального числового guard'а
    (через валидированный вход ядра ветка недостижима — см.
    тест-документацию)."""

    def __init__(self, payload):
        self.payload = payload
        self.event_type = RuntimeEventType.BAR_CLOSED


class _FakeContext:
    """НЕ BlockExecutionContext: носитель .event для guard-теста."""

    def __init__(self, event):
        self.event = event


# === 1. ЧИСЛОВЫЕ ТЕСТЫ (ТЗ HE-P5 §8.1-8.7) ====================================

def test_hep5_01_bullish_candle():
    """Бычья свеча (close > open): abs(100.0 - 90.0) = 10.0; результат —
    float; геометрия бара валидирована ядром."""
    result = CANDLE_BODY_EXECUTOR.execute(make_body_context(
        open_price=90.0, high=101.0, low=89.5, close_price=100.0))
    assert isinstance(result, BlockExecutionResult)
    assert result.outputs == {"candle_body": 10.0}
    assert isinstance(result.outputs["candle_body"], float)


def test_hep5_02_bearish_candle():
    """Медвежья свеча (close < open): abs(90.0 - 100.0) = 10.0 —
    неотрицательное тело при отрицательной разности."""
    result = CANDLE_BODY_EXECUTOR.execute(make_body_context(
        open_price=100.0, high=101.0, low=89.5, close_price=90.0))
    assert result.outputs == {"candle_body": 10.0}
    assert isinstance(result.outputs["candle_body"], float)


def test_hep5_03_doji_exactly_positive_zero():
    """Дожи (close == open) -> РОВНО положительный 0.0 (НЕ -0.0):
    abs(x - x) = abs(+0.0) = +0.0 в IEEE-754 round-to-nearest."""
    value = CANDLE_BODY_EXECUTOR.execute(make_body_context(
        open_price=50.0, high=51.0, low=49.0,
        close_price=50.0)).outputs["candle_body"]
    assert value == 0.0
    assert math.copysign(1.0, value) == 1.0


def test_hep5_04_symmetry_up_and_down():
    """Симметрия (ТЗ HE-P5 §8.4): эквивалентные движения вверх и вниз
    дают ПОБИТОВО одинаковое тело (repr-сравнение) — ровно 10.0."""
    up = CANDLE_BODY_EXECUTOR.execute(make_body_context(
        open_price=90.0, high=101.0, low=89.5,
        close_price=100.0)).outputs["candle_body"]
    down = CANDLE_BODY_EXECUTOR.execute(make_body_context(
        open_price=100.0, high=101.0, low=89.5,
        close_price=90.0)).outputs["candle_body"]
    assert up == down == 10.0
    assert repr(up) == repr(down)


def test_hep5_05_degenerate_bar_zero():
    """Вырожденный валидный бар open = high = low = close -> 0.0
    (ТЗ HE-P5 §8.5; геометрия вырожденного бара валидна)."""
    value = CANDLE_BODY_EXECUTOR.execute(make_body_context(
        open_price=42.0, high=42.0, low=42.0,
        close_price=42.0)).outputs["candle_body"]
    assert value == 0.0
    assert math.copysign(1.0, value) == 1.0


def test_hep5_06_adjacent_doubles_and_subnormal():
    """Соседние double (разность 1 ULP): конечный результат без
    исключений; subnormal-пара 5e-324/1e-323 — минимально возможное
    положительное тело."""
    open_price = 1.0
    close_price = math.nextafter(open_price, math.inf)
    value = CANDLE_BODY_EXECUTOR.execute(make_body_context(
        open_price=open_price, high=close_price, low=open_price,
        close_price=close_price)).outputs["candle_body"]
    assert math.isfinite(value)
    assert value == 2.220446049250313e-16   # 1 ULP в районе 1.0
    # субнормальная пара соседних double (1 ULP у нижней границы)
    sub_open = 5e-324                        # минимальный положительный
    sub_close = math.nextafter(sub_open, math.inf)
    sub_value = CANDLE_BODY_EXECUTOR.execute(make_body_context(
        open_price=sub_open, high=sub_close, low=sub_open,
        close_price=sub_close)).outputs["candle_body"]
    assert sub_value == 5e-324
    assert math.isfinite(sub_value) and sub_value > 0.0


def test_hep5_07_int_payload_result_is_float():
    """Целые значения входа (допустимы events.py:119-122, но не
    производятся цепочкой HE) -> результат float 10.0 (фиксация числовой
    модели float(...) — НЕ округление)."""
    context = make_body_context(open_price=90, high=100, low=90,
                                close_price=100, volume=5)
    value = CANDLE_BODY_EXECUTOR.execute(context).outputs["candle_body"]
    assert value == 10.0
    assert isinstance(value, float)


def test_hep5_08_large_magnitudes_near_1e308():
    """Большие конечные значения около 1e308: тело конечно, неотрицательно,
    без overflow (вычитание конечных double ОДНОГО знака не переполняется:
    |a - b| <= max(a, b) < DBL_MAX; abs() конечного числа конечно)."""
    dbl_max = 1.7976931348623157e308
    value_a = CANDLE_BODY_EXECUTOR.execute(make_body_context(
        open_price=1.0, high=1e308, low=1.0,
        close_price=1e308)).outputs["candle_body"]
    assert value_a == 1e308 and math.isfinite(value_a)
    value_b = CANDLE_BODY_EXECUTOR.execute(make_body_context(
        open_price=1.0, high=dbl_max, low=1.0,
        close_price=dbl_max)).outputs["candle_body"]
    assert value_b == dbl_max and math.isfinite(value_b)
    value_c = CANDLE_BODY_EXECUTOR.execute(make_body_context(
        open_price=9.9e307, high=1e308, low=9.9e307,
        close_price=1e308)).outputs["candle_body"]
    assert math.isfinite(value_c) and 0.0 < value_c <= 1e308


def test_hep5_09_result_always_finite_and_nonnegative():
    """Детерминированный набор валидных баров (бычьи/медвежьи/дожи/
    вырожденные/соседние/субнормальные/крупные): результат ВСЕГДА
    конечный и >= 0.0; JSON-safe (validate_json_value ядра)."""
    cases = (
        (90.0, 101.0, 89.5, 100.0),   # бычья
        (100.0, 101.0, 89.5, 90.0),   # медвежья
        (50.0, 51.0, 49.0, 50.0),     # дожи
        (42.0, 42.0, 42.0, 42.0),     # вырожденная
        (1.0, 2.220446049250313e-16 + 1.0, 1.0,
         2.220446049250313e-16 + 1.0),            # соседние double
        (5e-324, 1e-323, 5e-324, 1e-323),         # субнормальная пара
        (9.9e307, 1e308, 9.9e307, 1e308),         # крупные
        (123.45, 124.0, 122.999, 123.456),
        (0.0005, 0.001, 0.0005, 0.0008),
    )
    for sequence, (open_price, high, low, close_price) in \
            enumerate(cases, start=1):
        value = CANDLE_BODY_EXECUTOR.execute(make_body_context(
            open_price=open_price, high=high, low=low,
            close_price=close_price,
            sequence_number=sequence)).outputs["candle_body"]
        assert math.isfinite(value), \
            (open_price, high, low, close_price, value)
        assert value >= 0.0, (open_price, high, low, close_price, value)
        validate_json_value({"candle_body": value},
                            f"hep5 case {sequence}")


def test_hep5_10_guard_rejects_nonfinite_value():
    """Минимальный guard ТЗ HE-P5 §5: нечисловая бесконечность ->
    BlockExecutionError. Ветка НЕДОСТИЖИМА через валидированный вход
    ядра (payload BAR_CLOSED валидируется дважды до исполнителя);
    тест документирует семантику обороны в глубину на синтетическом
    носителе payload (НЕ RuntimeEvent; event_type=BAR_CLOSED, чтобы
    пройти ТРЕБУЕМУЮ семантику отказа для посторонних событий).
    Ветка value < 0.0 того же guard'а недостижима ПОСТРОЕНИЕМ abs()
    (результат abs() неотрицателен всегда) — сохранена зеркально
    принятому guard'у bar_range (HE-P2 §4.4)."""
    fake = _FakeContext(_FakePayloadEvent(
        {"bar": {"open": 1.0, "high": float("inf"), "low": 1.0,
                 "close": float("inf"), "volume": 1.0}}))
    with pytest.raises(BlockExecutionError) as excinfo:
        CANDLE_BODY_EXECUTOR.execute(fake)
    assert "candle_body" in str(excinfo.value)


# === 2. КОНТРАКТ ИСПОЛНИТЕЛЯ (ТЗ HE-P5 §8.6, §8.8-8.10) =======================

def test_hep5_11_executor_identity_fields():
    """Идентичность исполнителя ровно по контракту ТЗ HE-P5 §5;
    stateless без initial_state; make_initial_state() возвращает {}."""
    assert isinstance(CANDLE_BODY_EXECUTOR, BlockExecutor)
    assert CANDLE_BODY_EXECUTOR.block_id == "candle_body"
    assert CANDLE_BODY_EXECUTOR.block_version == "1.0.0"
    assert CANDLE_BODY_EXECUTOR.outputs == ("candle_body",)
    assert CANDLE_BODY_EXECUTOR.param_names == ()
    assert CANDLE_BODY_EXECUTOR.stateful is False
    assert CANDLE_BODY_EXECUTOR.initial_state is None
    assert CANDLE_BODY_EXECUTOR.make_initial_state() == {}
    assert "НЕ торговая логика" in CANDLE_BODY_EXECUTOR.description


def test_hep5_12_exactly_one_output_json_safe():
    """Ровно один output-ключ candle_body (ТЗ HE-P5 §8.6); значение
    float и JSON-safe (validate_json_value ядра)."""
    result = CANDLE_BODY_EXECUTOR.execute(make_body_context(
        open_price=97.5, high=110.0, low=97.0, close_price=101.5))
    assert set(result.outputs.keys()) == {"candle_body"}
    value = result.outputs["candle_body"]
    assert isinstance(value, float) and value == 4.0
    validate_json_value(dict(result.outputs), "hep5 test outputs")


def test_hep5_13_no_negative_zero_any_scale():
    """Отрицательный ноль исключён (ТЗ HE-P5 §8.7): doji на разных
    масштабах (обычный/субнормальный/вырожденный/крупный) даёт
    +0.0; abs() нормализует любой ноль к положительному."""
    scales = (
        (50.0, 51.0, 49.0, 50.0),
        (5e-324, 1e-323, 5e-324, 5e-324),
        (42.0, 42.0, 42.0, 42.0),
        (1e308, 1e308, 1e308, 1e308),
    )
    for open_price, high, low, close_price in scales:
        value = CANDLE_BODY_EXECUTOR.execute(make_body_context(
            open_price=open_price, high=high, low=low,
            close_price=close_price)).outputs["candle_body"]
        assert value == 0.0, (open_price, high, low, close_price)
        assert math.copysign(1.0, value) == 1.0, \
            (open_price, high, low, close_price)


def test_hep5_14_deterministic_repeated_execution():
    """Повторное вычисление ОДНОГО события даёт идентичный (побитово)
    результат; повторное использование того же context — идентичный
    результат (чистая функция без скрытого состояния)."""
    context = make_body_context(open_price=100.0, high=110.0, low=89.5,
                                close_price=90.0)
    first = CANDLE_BODY_EXECUTOR.execute(context)
    second = CANDLE_BODY_EXECUTOR.execute(context)
    assert first.outputs == second.outputs
    assert repr(first.outputs["candle_body"]) == \
        repr(second.outputs["candle_body"])
    third = CANDLE_BODY_EXECUTOR.execute(make_body_context(
        open_price=100.0, high=110.0, low=89.5, close_price=90.0))
    assert third.outputs == first.outputs


def test_hep5_15_stateless_across_events():
    """Stateless-поведение СКВОЗЬ события (ТЗ HE-P5 §8.9): последователь-
    ность разных баров — независимые корректные значения; next_state
    НЕ возвращается ни на одном вызове; «памяти» о прошлых событиях
    нет (медвежья свеча после бычьей — своё тело)."""
    sequences = (
        (90.0, 101.0, 89.5, 100.0, 10.0),
        (105.0, 106.0, 88.0, 89.0, 16.0),
        (89.0, 90.0, 88.5, 89.5, 0.5),
    )
    for sequence, (open_price, high, low, close_price, expected) in \
            enumerate(sequences, start=1):
        result = CANDLE_BODY_EXECUTOR.execute(make_body_context(
            open_price=open_price, high=high, low=low,
            close_price=close_price, sequence_number=sequence))
        assert result.next_state is None
        assert result.outputs == {"candle_body": expected}


def test_hep5_16_no_parameters_no_initial_state():
    """Параметров и начального состояния НЕТ (ТЗ HE-P5 §8.10):
    param_names=(), initial_state отсутствует, фабрика состояния
    возвращает {} (stateless-контракт blocks.py:102-104), context.params
    реального вызова пуст."""
    assert CANDLE_BODY_EXECUTOR.param_names == ()
    assert CANDLE_BODY_EXECUTOR.initial_state is None
    assert CANDLE_BODY_EXECUTOR.make_initial_state() == {}
    context = make_body_context(open_price=10.0, high=11.0, low=9.0,
                                close_price=10.5)
    assert dict(context.params) == {}
    assert CANDLE_BODY_EXECUTOR.execute(context).outputs == \
        {"candle_body": 0.5}


# === 3. ОТКАЗ ДЛЯ ПОСТОРОННИХ СОБЫТИЙ (ТЗ HE-P5 §5, §8.11) ====================

def test_hep5_17_non_bar_closed_rejected_direct():
    """Постороннее событие НЕ интерпретируется под свечу (ТЗ HE-P5 §5):
    реальные SESSION_STARTED / MARKET_DATA_UPDATE / RESET_REQUESTED
    (штатный конструктор, полная валидация ядра) в реальном
    BlockExecutionContext -> BlockExecutionError от исполнителя."""
    for event_type, payload in (
            (RuntimeEventType.SESSION_STARTED, {}),
            (RuntimeEventType.MARKET_DATA_UPDATE, {"price": 100.0}),
            (RuntimeEventType.RESET_REQUESTED, {}),
    ):
        event = make_non_bar_event(event_type=event_type, payload=payload)
        context = BlockExecutionContext(
            block_instance=_CANDLE_BODY_BLOCK_INSTANCE,
            role=BlockRole.ENTRY_FILTER, params={},
            event=event, state={})
        with pytest.raises(BlockExecutionError) as excinfo:
            CANDLE_BODY_EXECUTOR.execute(context)
        assert "candle_body" in str(excinfo.value)
        assert event_type.value in str(excinfo.value)


def test_hep5_18_non_bar_closed_rejected_at_runtime_core():
    """Постороннее событие в РЕАЛЬНОМ ядре — штатный транзакционный
    отказ (instance.py:601+ исполняет блоки на всех событиях, кроме
    RESET): SESSION_STARTED -> BlockExecutionError исполнителя;
    state_version НЕ меняется, статус ACTIVE; отказ не «отравляет»
    поток — валидированный BAR_CLOSED доставляется после отказа."""
    instance = _make_active_instance()
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE
    version_before = instance.state_version
    session_event = make_non_bar_event(
        event_type=RuntimeEventType.SESSION_STARTED, payload={},
        sequence_number=1)
    with pytest.raises(BlockExecutionError) as excinfo:
        instance.process_event(session_event)
    assert "candle_body" in str(excinfo.value)
    assert instance.state_version == version_before
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE
    # отказ транзакционен: поток не испорчен (несостоявшееся событие
    # не закоммичено), BAR_CLOSED доставляется штатно
    bar_event = make_event(
        event_id="bar_after_session_0001",
        event_type=RuntimeEventType.BAR_CLOSED,
        instrument_id=INSTRUMENT_ID,
        event_time=_event_time(1),
        sequence_number=1,
        payload={"bar": {"open": 90.0, "high": 101.0, "low": 89.5,
                         "close": 100.0, "volume": 1000.0}},
        source="hep5_candle_body_test",
        execution_run_id=EXECUTION_RUN_ID,
        stream_epoch=1)
    result = instance.process_event(bar_event)
    assert result.block_outputs[CANDLE_BODY_INSTANCE_ID] == \
        {"candle_body": 10.0}
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE


# === 4. РЕГИСТРАЦИЯ (ТЗ HE-P5 §6, §8.12-8.13) =================================

def test_hep5_19_correct_spec_and_executor_registered():
    """Корректная H.2 запись + корректный executor регистрируются через
    публичные API: BlockRegistry.register + register_production_executors;
    require() возвращает ИМЕННО переданный экземпляр; запись фиксирует
    контракт ТЗ HE-P5 §5."""
    spec_registry, executive_registry = _candle_body_owner_registries()
    registration = spec_registry.get("candle_body", "1.0.0")
    assert registration is not None
    assert registration.status.value == "IMPLEMENTED"
    assert registration.fixture is False
    assert registration.stateful is False
    assert tuple(registration.outputs) == ("candle_body",)
    assert registration.implementation_ref == IMPLEMENTATION_REF
    assert executive_registry.count() == 1
    assert executive_registry.require("candle_body", "1.0.0") \
        is CANDLE_BODY_EXECUTOR
    assert executive_registry.registered_keys() == \
        (("candle_body", "1.0.0"),)


def test_hep5_20_implementation_ref_resolves_to_real_instance():
    """implementation_ref записи соответствует РЕАЛЬНОМУ модулю и
    экземпляру: файл существует, модуль импортируется, атрибут — ТОТ ЖЕ
    объект CANDLE_BODY_EXECUTOR (формат "<путь>::<ИМЯ_ЭКЗЕМПЛЯРА>")."""
    entry = candle_body_spec_entry()
    assert entry["implementation_ref"] == IMPLEMENTATION_REF
    path_part, separator, attribute = IMPLEMENTATION_REF.partition("::")
    assert separator == "::" and attribute == "CANDLE_BODY_EXECUTOR"
    import historical_engine.production_blocks as package
    package_dir = os.path.dirname(os.path.abspath(package.__file__))
    assert os.path.isfile(os.path.join(package_dir, "candle_body.py"))
    module_name = path_part.replace("/", ".")[:-len(".py")]
    module = importlib.import_module(module_name)
    resolved = getattr(module, attribute)
    assert resolved is CANDLE_BODY_EXECUTOR
    assert isinstance(resolved, BlockExecutor)


def test_hep5_21_unknown_block_id_rejected():
    """Неизвестный block_id (записи в реестре спецификаций нет):
    UnsupportedBlock (blocks.py:150-157); реестр исполнителей пуст."""
    phantom = dataclasses.replace(CANDLE_BODY_EXECUTOR,
                                  block_id="phantom_body")
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(candle_body_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(UnsupportedBlock):
        register_production_executors(
            (phantom,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


def test_hep5_22_version_mismatch_rejected():
    """Несовпадение block_version (пары (block_id, version) нет в
    реестре): UnsupportedBlock — «нечёткого» сопоставления версий не
    существует (blocks.py:150-157; каталог HE-P1 §3 п.3)."""
    other_version = dataclasses.replace(CANDLE_BODY_EXECUTOR,
                                        block_version="1.1.0")
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(candle_body_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(UnsupportedBlock):
        register_production_executors(
            (other_version,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


def test_hep5_23_specified_status_rejected():
    """Статус SPECIFIED записи: исполнение запрещено — UnsupportedBlock
    (blocks.py:158-163; ограничение H.2 SPECIFIED ONLY сохраняется)."""
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(candle_body_spec_entry(
        status="SPECIFIED", implementation_ref=None))
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(UnsupportedBlock) as excinfo:
        register_production_executors(
            (CANDLE_BODY_EXECUTOR,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert "SPECIFIED" in str(excinfo.value)
    assert executive_registry.count() == 0


def test_hep5_24_fixture_true_rejected_in_working_registry():
    """fixture=true не проходит в рабочий реестр (allow_fixtures=False):
    RegistryError (registry.py:50-54); сочетание SPECIFIED+fixture
    запрещено моделью H.2 (model.py:338-341)."""
    working_registry = BlockRegistry(allow_fixtures=False)
    with pytest.raises(RegistryError):
        working_registry.register(candle_body_spec_entry(
            status="REGISTERED", fixture=True, implementation_ref=None))
    with pytest.raises(RegistryError):
        working_registry.register(candle_body_spec_entry(
            status="SPECIFIED", fixture=True, implementation_ref=None))
    assert working_registry.get("candle_body", "1.0.0") is None


def test_hep5_25_repeated_registration_rejected():
    """Повторная регистрация того же (block_id, block_version): отказ
    ядра ExecutiveBlockRegistrationError (blocks.py:190-195); счётчик
    и состав не меняются, «тихой» замены не существует."""
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(candle_body_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    register_production_executors(
        (CANDLE_BODY_EXECUTOR,),
        executive_registry=executive_registry,
        specification_registry=spec_registry)
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (CANDLE_BODY_EXECUTOR,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 1
    assert executive_registry.require("candle_body", "1.0.0") \
        is CANDLE_BODY_EXECUTOR


def test_hep5_26_wrong_outputs_rejected_at_registration():
    """Неправильный (лишний) output исполнителя отклоняется ЯДРОМ при
    регистрации: ExecutiveBlockRegistrationError (blocks.py:176-182)."""
    rogue = dataclasses.replace(
        CANDLE_BODY_EXECUTOR,
        outputs=("candle_body", "undeclared_output"))
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(candle_body_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (rogue,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


def test_hep5_27_stateful_mismatch_rejected():
    """stateful-вариант против stateless-спецификации: отказ ядра
    ExecutiveBlockRegistrationError (blocks.py:170-175)."""
    mismatched = dataclasses.replace(CANDLE_BODY_EXECUTOR, stateful=True)
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(candle_body_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (mismatched,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


def test_hep5_28_extra_param_names_rejected():
    """Лишние param_names против param_specs=() спецификации: отказ ядра
    ExecutiveBlockRegistrationError (blocks.py:183-189)."""
    rogue = dataclasses.replace(CANDLE_BODY_EXECUTOR,
                                param_names=("rogue_threshold",))
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(candle_body_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (rogue,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


def test_hep5_29_registered_without_implementation_ref_rejected():
    """REGISTERED без fixture и без implementation_ref не получает
    исполнительной реализации: UnsupportedBlock (blocks.py:164-169) —
    реализация «не подтверждена»."""
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(candle_body_spec_entry(
        status="REGISTERED", implementation_ref=None))
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(UnsupportedBlock):
        register_production_executors(
            (CANDLE_BODY_EXECUTOR,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


def test_hep5_30_incorrect_implementation_ref_detected():
    """НЕВЕРНЫЙ implementation_ref (указывает на ЧУЖОЙ модуль/атрибут)
    НЕ разрешается в CANDLE_BODY_EXECUTOR — та же процедура резолюции,
    что в позитивном тесте, обнаруживает несоответствие.
    ГРАНИЦА (зафиксирована честно, ТЗ HE-P5 §8.13): содержимое
    implementation_ref ядром при регистрации НЕ сверяется
    (model.py:312-315 — только строка ≤ 256; blocks.py:130-198 —
    статус/outputs/params/stateful); обнаружение неверной ссылки —
    процедурой резолюции владельца (прецедент test_hep3_26)."""
    wrong_ref = ("historical_engine/production_blocks/bar_range.py::"
                 "BAR_RANGE_EXECUTOR")
    wrong_entry = candle_body_spec_entry(implementation_ref=wrong_ref)
    assert wrong_entry["implementation_ref"] != IMPLEMENTATION_REF
    path_part, separator, attribute = wrong_ref.partition("::")
    assert separator == "::" and attribute != "CANDLE_BODY_EXECUTOR"
    module_name = path_part.replace("/", ".")[:-len(".py")]
    module = importlib.import_module(module_name)
    resolved = getattr(module, attribute)
    # резолюция указывает на ЧУЖОГО executor'а — несоответствие обнаружено
    assert resolved is not CANDLE_BODY_EXECUTOR
    assert resolved is BAR_RANGE_EXECUTOR


# === 5. RUNTIME-ЯДРО: НЕГАТИВНЫЕ ВЕТКИ И ТРАНЗАКЦИОННОСТЬ (ТЗ HE-P5 §8.15) ====

def test_hep5_31_wrong_outputs_rejected_at_runtime_core():
    """Исполнитель с совпадающими заявленными outputs, но лишним ключом в
    фактическом результате: отказ ЯДРА на событии (BlockExecutionError,
    instance.py:630-641), состояние не меняется."""
    rogue = dataclasses.replace(CANDLE_BODY_EXECUTOR,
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
            payload={"bar": {"open": 90.0, "high": 100.0, "low": 89.5,
                             "close": 95.0, "volume": 1000.0}},
            source="hep5_candle_body_test",
            execution_run_id=EXECUTION_RUN_ID,
            stream_epoch=1))
    assert "rogue_output" in str(excinfo.value) or "outputs" in \
        str(excinfo.value)
    assert instance.state_version == version_before
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE


def test_hep5_32_stateless_next_state_rejected_at_core():
    """stateless-исполнитель, вернувший next_state: отказ ЯДРА
    (BlockExecutionError, instance.py:663-668); регистрация такой
    реализации НЕВОЗМОЖНА отдельно (stateful mismatch), здесь
    проверяется именно runtime-ветка."""
    variant = dataclasses.replace(CANDLE_BODY_EXECUTOR,
                                  execute=_exec_with_next_state)
    instance = _make_active_instance(executor=variant)
    with pytest.raises(BlockExecutionError):
        instance.process_event(make_event(
            event_id="bar_nextstate_0001",
            event_type=RuntimeEventType.BAR_CLOSED,
            instrument_id=INSTRUMENT_ID,
            event_time=_event_time(1),
            sequence_number=1,
            payload={"bar": {"open": 90.0, "high": 100.0, "low": 89.5,
                             "close": 95.0, "volume": 1000.0}},
            source="hep5_candle_body_test",
            execution_run_id=EXECUTION_RUN_ID,
            stream_epoch=1))
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE


def test_hep5_33_executor_exception_transactional_refusal():
    """Исключение исполнителя -> штатный отказ ядра БЕЗ частичного
    изменения состояния (ТЗ HE-P5 §8.15): state_version/статус не
    меняются; повторная доставка ТОГО ЖЕ event_id возможна (дубликат-
    гвард не blacklist'ит несостоявшуюся доставку — событие не было
    закоммичено)."""
    broken = dataclasses.replace(CANDLE_BODY_EXECUTOR,
                                 execute=_raising_execute)
    instance = _make_active_instance(executor=broken)
    version_before = instance.state_version
    event = make_event(
        event_id="bar_fail_0001",
        event_type=RuntimeEventType.BAR_CLOSED,
        instrument_id=INSTRUMENT_ID,
        event_time=_event_time(1),
        sequence_number=1,
        payload={"bar": {"open": 90.0, "high": 100.0, "low": 89.5,
                         "close": 95.0, "volume": 1000.0}},
        source="hep5_candle_body_test",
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


# === 6. RUNTIME-ИНТЕГРАЦИЯ (ТЗ HE-P5 §8.14) ===================================

def test_hep5_34_runtime_instance_block_outputs_visible(source):
    """Реальный RuntimeInstance (публичный путь H.5/H.3) + BAR_CLOSED:
    результат candle_body появляется в
    EventProcessingResult.block_outputs по instance_id (ТЗ HE-P5 §8.14);
    state_version монотонна; статус ACTIVE; значение совпадает с прямой
    функцией. Контуры fixture-блоков исполняются штатно рядом
    (block_outputs содержит их instance_id). ГРАНИЦА (честно, ТЗ HE-P5
    §8): HE-4 НЕ собирает сырое значение candle_body автоматически —
    видимостью результата является block_outputs RuntimeInstance."""
    assert isinstance(source, HistoricalDataSource)
    instance = _make_active_instance()
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE
    event_first = make_event(
        event_id="bar_rt_0001",
        event_type=RuntimeEventType.BAR_CLOSED,
        instrument_id=INSTRUMENT_ID,
        event_time=_event_time(1),
        sequence_number=1,
        payload={"bar": {"open": 90.0, "high": 101.0, "low": 89.5,
                         "close": 100.0, "volume": 1000.0}},
        source="hep5_candle_body_test",
        execution_run_id=EXECUTION_RUN_ID,
        stream_epoch=1)
    result_first = instance.process_event(event_first)
    assert isinstance(result_first, EventProcessingResult)
    assert result_first.kind == "event"
    assert result_first.block_outputs[CANDLE_BODY_INSTANCE_ID] == \
        {"candle_body": 10.0}
    assert CANDLE_BODY_INSTANCE_ID in result_first.block_outputs
    assert set(result_first.block_outputs.keys()) == \
        {"const_value", "counter", "price_delta", CANDLE_BODY_INSTANCE_ID}
    assert result_first.state_version_after == 2
    event_second = make_event(
        event_id="bar_rt_0002",
        event_type=RuntimeEventType.BAR_CLOSED,
        instrument_id=INSTRUMENT_ID,
        event_time=_event_time(2),
        sequence_number=2,
        payload={"bar": {"open": 105.0, "high": 106.0, "low": 96.0,
                         "close": 96.5, "volume": 1100.0}},
        source="hep5_candle_body_test",
        execution_run_id=EXECUTION_RUN_ID,
        stream_epoch=1)
    result_second = instance.process_event(event_second)
    assert result_second.block_outputs[CANDLE_BODY_INSTANCE_ID] == \
        {"candle_body": 8.5}
    assert result_second.state_version_after == 3
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE


# === 7. ПАРАМЕТРЫ И ПРОФИЛЬ (ТЗ HE-P5 §8.10; прецедент test_hep3_27/28) ======

def test_hep5_35_empty_param_contract_passes_profile():
    """param_names=(): блок candle_body НЕ требует параметров — в профиле
    принятого контура нет ни одной привязки candle_body_r1.*, полная
    валидация H.2 (validate_profile) проходит, паспорт строится, а
    executor параметров не получает (context.params == {}). ГРАНИЦА:
    пустой профиль параметров в H.2 физически невозможен
    (parameter_profiles/model.py:217), поэтому носителем объявленных
    параметров служит принятый fixture-контур (новые параметры не
    изобретаются)."""
    spec_registry = _fixture_plus_candle_body_spec_registry()
    definition = DefinitionDocument.from_mapping(
        _runtime_definition_mapping())
    profile_mapping = make_profile_mapping()
    candle_body_keys = [name for name in profile_mapping["params"]
                        if name.startswith(f"{CANDLE_BODY_INSTANCE_ID}.")]
    assert candle_body_keys == []
    validated = validate_profile(
        ParameterProfile.from_mapping(profile_mapping), definition,
        spec_registry)
    assert validated.profile is not None
    passport = build_passport(definition, spec_registry)
    assert passport is not None
    context = make_body_context(open_price=90.0, high=101.0, low=89.5,
                                close_price=100.0)
    assert dict(context.params) == {}
    assert CANDLE_BODY_EXECUTOR.execute(context).outputs == \
        {"candle_body": 10.0}


def test_hep5_36_undeclared_param_rejected_by_profile():
    """Параметр профиля для экземпляра candle_body НЕ объявлен блоком
    (param_specs=()): отказ H.2 валидации профиля ProfileError
    (validate.py:87-91 — привязка на необъявленный параметр)."""
    spec_registry = _fixture_plus_candle_body_spec_registry()
    definition = DefinitionDocument.from_mapping(
        _runtime_definition_mapping())
    profile_mapping = make_profile_mapping()
    rogue_param = f"{CANDLE_BODY_INSTANCE_ID}.rogue_threshold"
    profile_mapping["params"][rogue_param] = 1.0
    profile_mapping["param_spec_bindings"].append({
        "param_name": rogue_param,
        "source": {"kind": "block_instance",
                   "instance_id": CANDLE_BODY_INSTANCE_ID}})
    with pytest.raises(ProfileError):
        validate_profile(
            ParameterProfile.from_mapping(profile_mapping),
            definition, spec_registry)


# === 8. СКВОЗНОЙ КОНТУР HE-3 (ТЗ HE-P5 §8.17; прецедент test_hep3_30/31) =====

def test_hep5_37_full_he3_smoke_with_owner_registries(source, data_dir):
    """Сквозной smoke-тест через HE-3 с владельческими реестрами
    (ТЗ HE-P5 §8.17): VirtualRunConfig со своими
    specification_registry/executive_registry (fixture-каталог принятого
    контура + production-запись candle_body), definition — принятый
    fixture-контур + блок-экземпляр candle_body БЕЗ новых условий/порогов.
    DELIVERED 8/8 ДОКАЗЫВАЕТ исполнение candle_body на каждом событии:
    отказ любого блока отклонил бы событие целиком (fail-closed
    instance.py:621-629), и DELIVERED был бы невозможен. Инварианты
    режима: исполнение выключено, ноль ордеров/fills, только
    order_not_created/EXECUTION_NOT_PERMITTED, аудит RECONCILED.
    Сырое значение в журналы HE-3 НЕ попадает (граница HE-P2 §8.4) —
    наблюдаемая видимость block_outputs проверена на RuntimeInstance
    (test_hep5_34)."""
    assert isinstance(source, HistoricalDataSource)
    dataset = build_real_dataset(source, data_dir, figis=(FIGI_A,), rows=8)
    spec_registry = _fixture_plus_candle_body_spec_registry()
    executive_registry = ExecutiveBlockRegistry()
    register_production_executors(
        tuple(RUNTIME_TEST_EXECUTORS) + (CANDLE_BODY_EXECUTOR,),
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


def test_hep5_38_two_full_runs_identical_digests(source, data_dir):
    """Детерминизм (прецедент HE-P3 test_hep3_31, HE-3 T10): два полных
    прогона одного набора на свежих сборках — идентичные digests
    decision-журнала и всех слой-журналов."""
    assert isinstance(source, HistoricalDataSource)
    dataset = build_real_dataset(source, data_dir, figis=(FIGI_A,), rows=8)
    spec_registry = _fixture_plus_candle_body_spec_registry()
    executive_registry = ExecutiveBlockRegistry()
    register_production_executors(
        tuple(RUNTIME_TEST_EXECUTORS) + (CANDLE_BODY_EXECUTOR,),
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


# === 9. AST-ГРАНИЦЫ МОДУЛЯ (ТЗ HE-P5 §8.16; прецедент test_hep3_32) ==========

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


def _candle_body_module_source():
    """Исходник реализованного модуля (только чтение)."""
    import historical_engine.production_blocks.candle_body \
        as candle_body_module
    with open(candle_body_module.__file__, "r", encoding="utf-8") as handle:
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


def test_hep5_39_ast_boundaries_of_candle_body_module():
    """AST: импорты исполнителя ограничены {math, strategy_runtime}
    (корень strategy_runtime.events — тот же корень strategy_runtime);
    НЕТ классов, НЕТ запрещённых вызовов (ФС/время/случайность/сеть/
    окружение/динамический код); переменные уровня модуля — только
    __all__ и неизменяемый экземпляр CANDLE_BODY_EXECUTOR (frozen
    dataclass, без глобального изменяемого состояния); единственная
    функция — _candle_body_execute (ТЗ HE-P5 §8.16)."""
    tree = ast.parse(_candle_body_module_source())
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
        {"__all__", "CANDLE_BODY_EXECUTOR"}
    function_names = {node.name for node in tree.body
                      if isinstance(node, ast.FunctionDef)}
    assert function_names == {"_candle_body_execute"}
    for node in ast.walk(tree):
        assert not isinstance(node, ast.ClassDef), \
            "исполнитель не вводит классов (экземпляр frozen dataclass)"
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name):
                assert func.id not in _FORBIDDEN_CALL_NAMES
            if isinstance(func, ast.Attribute):
                assert func.attr not in _FORBIDDEN_ATTRIBUTE_CALLS
