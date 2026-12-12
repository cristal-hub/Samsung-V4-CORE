# historical_engine/tests/test_hep9_candle_direction.py
# SAMSUNG V4 — HISTORICAL ENGINE — TASK HE-P9-IMPLEMENTATION.
# Тесты ЧЕТВЁРТОГО production BlockExecutor
# CANDLE_DIRECTION = знак(close - open): +1.0/0.0/-1.0
# (ТЗ HE-P9 §2.4/§7; нормативный контракт — принятый аудит HE-P8
# §3.1/§4/§8.1-8.13 + ЯВНЫЕ решения владельца ТЗ HE-P9 §0.1: family =
# "momentum", нейтральный класс 0.0 — геометрия doji; прецедент —
# принятые test_hep3_bar_range.py / test_hep5_candle_body.py /
# test_hep7_volume_value.py, тесты НЕ скопированы механически:
# числовая семантика CANDLE_DIRECTION (литеральные константы, точное
# равенство БЕЗ epsilon, домен ровно {1.0, 0.0, -1.0}) отличается и от
# вычитания OHLC, и от passthrough float, и покрыта собственными
# случаями).
#
# ПРАВИЛА:
#   * только СУЩЕСТВУЮЩИЕ публичные API ядра: strategy_runtime,
#     block_registry, strategy_definitions, parameter_profiles,
#     strategy_passports, validators, historical_engine (HE-1/HE-3);
#   * регистрация — публичный BlockRegistry.register (H.2) + тонкая
#     обвязка HE-P1 register_production_executors; НИКАКИХ
#     альтернативных реестров/обходов проверок H.2/H.3;
#   * запись H.2 — ТОЧНО формат HE-P8 §8.10 (16 ключей _ENTRY_KEYS);
#     test evidence в mapping НЕ включается (запрет §1.1 каталога);
#   * НЕТ торговой логики: ни порогов, ни epsilon, ни BUY/SELL, ни
#     условий, ни стратегических фильтров. Definition runtime-интеграции
#     — ПРИНЯТЫЙ fixture-контур HE-3 как носитель объявленных параметров
#     + блок-экземпляр candle_direction БЕЗ entry_logic/параметров;
#     новые пороги НЕ изобретаются (ТЗ HE-P9 §4.3);
#   * НЕТ включения исполнения: режим HE-3 не нарушается (инвариант
#     execution_enabled == False в собранной интеграции проверяется);
#     НЕТ VirtualOrder/VirtualFill;
#   * детерминизм: фиксированные константы, 5-минутная сетка меток;
#     НЕТ системного времени/случайности/сети/окружения; файловые
#     записи — только pytest tmp_path (через принятый build_real_dataset).
#
# ГРАНИЦЫ (зафиксированы честно, НЕ обходятся):
#   * HE-4 НЕ собирает сырое значение candle_direction автоматически
#     (граница как у bar_range/candle_body/volume_value, HE-P2 §8.4);
#     видимость результата доказана на EventProcessingResult.
#     block_outputs реального RuntimeInstance (test_hep9_cd_38);
#   * содержимое implementation_ref ядром при регистрации НЕ сверяется
#     (model.py:312-315 — только строка; blocks.py:130-198 — статус/
#     outputs/params/stateful); неверная ссылка обнаруживается
#     процедурой резолюции владельца (test_hep9_cd_26/35, прецедент
#     test_hep7_22/32);
#   * NaN/Inf/bool/строковые ЦЕНЫ отвергаются UPSTREAM штатным
#     конструктором RuntimeEvent (events.py:118-130, InvalidEvent) —
#     эти входы НЕ выдаются за достижимые входы исполнителя (ТЗ HE-P9
#     §2.4 п.15); исполнитель НЕ перевалидирует payload (HE-P8 §8.6:
#     ровно два guard'а — event-guard и result-guard);
#   * ветка result-guard'а (HE-P8 §8.6.2: not isfinite or not in
#     домена) недостижима ЧЕРЕЗ ЛЮБОЙ вход вообще: формула присваивает
#     ТОЛЬКО литеральные константы 1.0/-1.0/0.0, а сравнение double
#     тотально (NaN уходит в ветку else) — некорректный результат не
#     может быть произведён ни одной веткой формулы; это строже
#     прецедентов bar_range/candle_body (там guard-ветка достижима на
#     синтетическом payload) и фиксируется исчерпывающим sweep'ом
#     домена (test_hep9_cd_16);
#   * событие НЕ BAR_CLOSED отвергается исполнителем fail-closed
#     (ТЗ HE-P9 §2.3) — и ПРЯМО, и через реальное ядро
#     (test_hep9_cd_24/25: instance.py:601+ исполняет блоки на всех
#     событиях кроме RESET, поэтому постороннее событие в ядре —
#     штатный транзакционный отказ, состояние не меняется).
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
    InvalidEvent,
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
from historical_engine.production_blocks.volume_value import (
    VOLUME_VALUE_EXECUTOR,
)
from historical_engine.production_blocks.candle_direction import (
    CANDLE_DIRECTION_EXECUTOR,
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

CANDLE_DIRECTION_INSTANCE_ID = "candle_direction_r1"
INSTRUMENT_ID = "inst_candle_direction"
EXECUTION_RUN_ID = "run_hep9_impl_01"
SMOKE_RUN_ID = "run_hep9_smoke_01"
IMPLEMENTATION_REF = (
    "historical_engine/production_blocks/candle_direction.py::"
    "CANDLE_DIRECTION_EXECUTOR")

_ALLOWED_DOMAIN = (1.0, 0.0, -1.0)

_CANDLE_DIRECTION_BLOCK_INSTANCE = BlockInstance(
    instance_id=CANDLE_DIRECTION_INSTANCE_ID,
    block_id="candle_direction",
    block_version="1.0.0",
    role=BlockRole.ENTRY_FILTER)


def _event_time(sequence_number: int) -> str:
    """Детерминированная ISO-8601 UTC метка 5-минутной сетки
    (2026-02-16 10:00 + 5 мин * (n-1)); без системных часов."""
    minute_of_day = 10 * 60 + 5 * (sequence_number - 1)
    hour, minute = divmod(minute_of_day, 60)
    return f"2026-02-16T{hour:02d}:{minute:02d}:00Z"


def make_direction_context(*, open_price=100.0, high=101.0, low=99.0,
                           close_price=100.5, volume=1000.0,
                           sequence_number=1):
    """Реальный BAR_CLOSED RuntimeEvent (штатный конструктор, полная
    валидация ядра, включая OHLC-геометрию events.py:169-174 и
    price-валидацию events.py:118-130) + реальный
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
        source="hep9_candle_direction_test",
        execution_run_id=EXECUTION_RUN_ID,
        stream_epoch=1,
    )
    return BlockExecutionContext(
        block_instance=_CANDLE_DIRECTION_BLOCK_INSTANCE,
        role=BlockRole.ENTRY_FILTER,
        params={},
        event=event,
        state={},
    )


def make_non_bar_event(*, event_type, payload, sequence_number=1):
    """Реальный RuntimeEvent ПОСТОРОННЕГО типа (штатный конструктор,
    полная валидация ядра) — для fail-closed тестов ТЗ HE-P9 §2.3."""
    return make_event(
        event_id=f"{event_type.value.lower()}_{sequence_number:04d}",
        event_type=event_type,
        instrument_id=INSTRUMENT_ID,
        event_time=_event_time(sequence_number),
        sequence_number=sequence_number,
        payload=payload,
        source="hep9_candle_direction_test",
        execution_run_id=EXECUTION_RUN_ID,
        stream_epoch=1,
    )


class _AnyPayloadCarrier:
    """НЕ RuntimeEvent: носитель ПРОИЗВОЛЬНОГО payload с
    event_type=BAR_CLOSED ТОЛЬКО для исчерпывающего sweep'а домена
    выхода (test_hep9_cd_16): доказательство, что для ЛЮБОГО
    мыслимого float-входа (включая NaN/Inf, недостижимые в ядре)
    формула возвращает ровно одну из трёх литеральных констант —
    ветка result-guard'а (HE-P8 §8.6.2) не имеет триггера ни на одном
    входе. Используется ТОЛЬКО вне валидированного контура; НЕ выдаётся
    за штатный вход исполнителя (ТЗ HE-P9 §2.4 п.15)."""

    def __init__(self, payload):
        self.payload = payload
        self.event_type = RuntimeEventType.BAR_CLOSED


class _CarrierContext:
    """НЕ BlockExecutionContext: носитель .event для sweep'а домена."""

    def __init__(self, event):
        self.event = event


# --- запись H.2 (HE-P8 §8.10 verbatim; ровно 16 ключей _ENTRY_KEYS) -----------

def candle_direction_spec_entry(*, block_id="candle_direction",
                                block_version="1.0.0",
                                status="IMPLEMENTED", fixture=False,
                                implementation_ref=IMPLEMENTATION_REF,
                                outputs=("candle_direction",),
                                param_specs=(), stateful=False,
                                state_requirements=()):
    """Точная запись H.2 по принятому проекту HE-P8 §8.10 (16 ключей,
    формат block_catalog_v1; family="momentum" и формулировка
    нейтрального класса — ЯВНЫЕ решения владельца ТЗ HE-P9 §0.1);
    варианты для негативных веток — только именованные параметры
    (версия/статус/fixture/outputs/params/state/ref). Test evidence в
    mapping НЕ включается."""
    return {
        "block_id": block_id,
        "block_version": block_version,
        "contract_version": "block_contract_v1",
        "family": "momentum",
        "purpose": (
            "Вычислительный production-блок исторического контура: "
            "детерминированная геометрическая классификация знака "
            "разности закрытия и открытия ТЕКУЩЕГО закрытого бара: "
            "+1.0 при close > open, -1.0 при close < open, 0.0 при "
            "точном равенстве close == open (геометрия doji; 0.0 — "
            "ГЕОМЕТРИЧЕСКИЙ класс, НЕ торговое воздержание). Только "
            "вычисляемая переменная для будущих DecisionDefinition; "
            "НЕ сигнал, НЕ BUY/SELL, НЕ порог, НЕ воздержание."),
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
                "Реализация через Stage H.3 BlockExecutor "
                "(ExecutiveBlockRegistry); поддержка историческим "
                "движком заявляется только после acceptance-аудита "
                "владельца (promote — отдельное решение)."),
        },
        "usage_constraints": [
            "COMPUTATION_ONLY",
            "NOT_TRADING_LOGIC",
            "NOT_A_SIGNAL",
            "NOT_BUY_OR_SELL_DECISION",
            "NO_THRESHOLD_IN_BLOCK",
            "NO_PARAMETER_OPTIMIZATION",
            "EXACT_EQUALITY_NO_TOLERANCE",
            "NEUTRAL_CLASS_IS_GEOMETRY",
        ],
        "status": status,
        "fixture": fixture,
        "implementation_ref": implementation_ref,
    }


def _runtime_definition_mapping():
    """Definition реального RuntimeInstance-контура: ПРИНЯТЫЙ fixture-
    контур HE-3 (3 технических блока, их параметры принадлежат принятой
    fixture-записи) + блок-экземпляр candle_direction БЕЗ условий и
    БЕЗ новых параметров.

    ГРАНИЦА (зафиксирована фактической моделью H.2): definition из
    ОДНОГО paramless-блока несобираема — ParameterProfile.from_mapping
    запрещает пустой профиль параметров (parameter_profiles/model.py:
    217, fail-closed), поэтому минимальный собираемый контур использует
    принятый fixture-контур как носитель объявленных параметров. НИ
    ОДНОГО нового порога/условия/параметра НЕ изобретается."""
    definition_mapping = make_definition_mapping()
    definition_mapping["blocks"].append({
        "instance_id": CANDLE_DIRECTION_INSTANCE_ID,
        "block_id": "candle_direction",
        "block_version": "1.0.0",
        "role": "entry_filter"})
    return definition_mapping


def _candle_direction_owner_registries():
    """Рабочие владельческие реестры (ТЗ HE-P9 §0.9.1):
    BlockRegistry(allow_fixtures=False) + точная запись H.2 через
    публичный register + ExecutiveBlockRegistry + HE-P1 обвязка."""
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(candle_direction_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    returned = register_production_executors(
        (CANDLE_DIRECTION_EXECUTOR,),
        executive_registry=executive_registry,
        specification_registry=spec_registry)
    assert returned is executive_registry
    return spec_registry, executive_registry


def _fixture_plus_candle_direction_spec_registry():
    """Спецификации сквозного smoke-теста: ПРИНЯТЫЙ fixture-каталог H.3
    (3 fixture-блока, их условия/пороги принадлежат принятому контуру) +
    production-запись candle_direction (fixture=False). Реестр
    тестового scope; РАБОЧИЙ владельческий реестр без fixture
    проверяется отдельно (test_hep9_cd_26 / test_hep9_cd_41)."""
    catalog_path = os.path.join(
        os.path.dirname(os.path.abspath(runtime_test_blocks.__file__)),
        "data", "runtime_test_fixture_catalog_v1.json")
    with open(catalog_path, "r", encoding="utf-8") as handle:
        catalog = load_catalog_document(json.load(handle))
    registry = BlockRegistry(allow_fixtures=True)
    load_catalog_into_registry(catalog, registry)
    registry.register(candle_direction_spec_entry())
    return registry


def _make_active_instance(executor=CANDLE_DIRECTION_EXECUTOR):
    """Реальный RuntimeInstance через публичный путь H.5/H.3
    (RuntimeManager.create_instance -> initialize -> start):
    спецификации — fixture-каталог принятого контура + production-запись
    candle_direction; исполнители — RUNTIME_TEST_EXECUTORS + переданный
    вариант candle_direction executor (для негативных веток ядра)."""
    spec_registry = _fixture_plus_candle_direction_spec_registry()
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
        id_generator=SequentialIdGenerator(prefix="rti_hep9"))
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
    """VirtualRunConfig сквозного smoke-теста (ТЗ HE-P9 §4.3):
    владельческие specification_registry/executive_registry; definition
    — ПРИНЯТЫЙ fixture-контур + блок-экземпляр candle_direction БЕЗ
    условий; bindings/scoring-порог — принятые fixture-значения (новые
    пороги не изобретаются); поле execution_enabled в конфигурации НЕ
    существует (исполнение зафиксировано disabled уровнем HE-3)."""
    definition_mapping = make_definition_mapping()
    definition_mapping["blocks"].append({
        "instance_id": CANDLE_DIRECTION_INSTANCE_ID,
        "block_id": "candle_direction",
        "block_version": "1.0.0",
        "role": "entry_filter"})
    return VirtualRunConfig(
        dataset=dataset,
        bindings=BINDINGS_ONE,
        definition_mapping=definition_mapping,
        profile_mapping=make_profile_mapping(),
        execution_run_id=SMOKE_RUN_ID,
        data_source_id="hep9_smoke_dataset_v1",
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
    (instance.py:630-641), а не от регистрации."""
    bar = context.event.payload["bar"]
    close = float(bar["close"])
    open_price = float(bar["open"])
    if close > open_price:
        value = 1.0
    elif close < open_price:
        value = -1.0
    else:
        value = 0.0
    return BlockExecutionResult(
        outputs={"candle_direction": value, "rogue_output": 1.0})


def _exec_with_next_state(context):
    """Stateless-вариант, возвращающий next_state — отклонение ЯДРА
    (instance.py:663-668: stateless-состояние не существует)."""
    bar = context.event.payload["bar"]
    close = float(bar["close"])
    open_price = float(bar["open"])
    if close > open_price:
        value = 1.0
    elif close < open_price:
        value = -1.0
    else:
        value = 0.0
    return BlockExecutionResult(outputs={"candle_direction": value},
                                next_state={"x": 1.0})


def _raising_execute(context):
    """Вариант с программным исключением (ValueError) — проверка
    штатного транзакционного отказа ядра (instance.py:621-629)."""
    raise ValueError("намеренный программный отказ теста HE-P9")


# === 1. ЧИСЛОВЫЕ ТЕСТЫ (ТЗ HE-P9 §2.4 п.1-11; HE-P8 §8.3, §8.7) ================

def test_hep9_cd_01_bullish_close_above_open():
    """close > open -> ровно 1.0 (ТЗ HE-P9 §2.2); результат —
    BlockExecutionResult со значением-константой; вход валидирован
    ядром (штатный конструктор RuntimeEvent)."""
    result = CANDLE_DIRECTION_EXECUTOR.execute(make_direction_context(
        open_price=100.0, high=101.0, low=99.0, close_price=100.5))
    assert isinstance(result, BlockExecutionResult)
    assert result.outputs == {"candle_direction": 1.0}
    value = result.outputs["candle_direction"]
    assert isinstance(value, float)
    assert value == 1.0 and repr(value) == "1.0"


def test_hep9_cd_02_bearish_close_below_open():
    """close < open -> ровно -1.0 (ТЗ HE-P9 §2.2); знак отрицательный,
    не -0.0 и не любое другое значение."""
    result = CANDLE_DIRECTION_EXECUTOR.execute(make_direction_context(
        open_price=100.5, high=101.0, low=99.0, close_price=100.0))
    value = result.outputs["candle_direction"]
    assert value == -1.0 and repr(value) == "-1.0"
    assert isinstance(value, float)


def test_hep9_cd_03_exact_doji_zero():
    """close == open (точное double-равенство) -> ровно 0.0
    (ТЗ HE-P9 §0.1/§2.2: геометрический класс doji; НЕ -0.0)."""
    value = CANDLE_DIRECTION_EXECUTOR.execute(make_direction_context(
        open_price=100.0, high=101.0, low=99.0, close_price=100.0)) \
        .outputs["candle_direction"]
    assert value == 0.0
    assert math.copysign(1.0, value) == 1.0   # именно +0.0, НЕ -0.0
    assert repr(value) == "0.0"
    assert isinstance(value, float)


def test_hep9_cd_04_doji_at_various_price_scales():
    """Точный doji на разных допустимых уровнях цены (ТЗ HE-P9 §2.4
    п.4): равенство классифицируется 0.0 на всех масштабах —
    сравнение НЕ зависит от величины цены."""
    for open_price in (0.5, 5.0, 50.0, 500.0, 5000.0, 123456.789):
        value = CANDLE_DIRECTION_EXECUTOR.execute(make_direction_context(
            open_price=open_price, high=open_price * 1.02,
            low=open_price * 0.98, close_price=open_price)) \
            .outputs["candle_direction"]
        assert value == 0.0, open_price
        assert math.copysign(1.0, value) == 1.0
    # субнормальный масштаб: та же геометрия точного равенства
    tiny = 5e-324
    value = CANDLE_DIRECTION_EXECUTOR.execute(make_direction_context(
        open_price=tiny, high=tiny, low=tiny, close_price=tiny)) \
        .outputs["candle_direction"]
    assert value == 0.0
    assert math.copysign(1.0, value) == 1.0


def test_hep9_cd_05_rangeless_flat_bar_zero():
    """Бездиапазонный бар high == low == open == close -> 0.0 (ТЗ HE-P9
    §2.4 п.5; HE-P8 §8.7: легальный doji, events.py:169-174)."""
    value = CANDLE_DIRECTION_EXECUTOR.execute(make_direction_context(
        open_price=42.5, high=42.5, low=42.5, close_price=42.5)) \
        .outputs["candle_direction"]
    assert value == 0.0
    assert math.copysign(1.0, value) == 1.0
    assert repr(value) == "0.0"


def test_hep9_cd_06_one_ulp_above_and_below():
    """Соседние double на расстоянии 1 ULP В ОБЕ СТОРОНЫ (ТЗ HE-P9
    §2.4 п.6; math.nextafter): минимально возможное отличие close от
    open классифицируется +/-1.0 — точное сравнение различает соседей."""
    open_price = 100.0
    up = math.nextafter(open_price, math.inf)
    down = math.nextafter(open_price, -math.inf)
    assert up > open_price and down < open_price
    value_up = CANDLE_DIRECTION_EXECUTOR.execute(make_direction_context(
        open_price=open_price, high=up, low=down, close_price=up)) \
        .outputs["candle_direction"]
    assert value_up == 1.0 and repr(value_up) == "1.0"
    value_down = CANDLE_DIRECTION_EXECUTOR.execute(make_direction_context(
        open_price=open_price, high=open_price, low=down,
        close_price=down)).outputs["candle_direction"]
    assert value_down == -1.0 and repr(value_down) == "-1.0"


def test_hep9_cd_07_no_epsilon_minimal_differences():
    """ОТСУТСТВИЕ epsilon (ТЗ HE-P9 §0.1/§2.4 п.7): пары значений,
    отличающиеся на МИНИМАЛЬНО представимый шаг (nextafter) на разных
    масштабах, дают РАЗНЫЕ классы; любой допуск превратил бы
    классификацию в порог (запрещено)."""
    scale_cases = (0.5, 1.0, 100.0, 1e6, 1e300)
    for base in scale_cases:
        neighbour = math.nextafter(base, math.inf)
        assert neighbour != base
        value_a = CANDLE_DIRECTION_EXECUTOR.execute(make_direction_context(
            open_price=base, high=neighbour, low=base * 0.5,
            close_price=neighbour)).outputs["candle_direction"]
        assert value_a == 1.0, base
        value_b = CANDLE_DIRECTION_EXECUTOR.execute(make_direction_context(
            open_price=neighbour, high=neighbour, low=base * 0.5,
            close_price=base)).outputs["candle_direction"]
        assert value_b == -1.0, base


def test_hep9_cd_08_output_domain_exactly_three_values():
    """Выход ТОЛЬКО из трёх допустимых значений (ТЗ HE-P9 §2.4 п.8):
    весь числовой крайний матричный набор даёт значения ИЗ ДОМЕНА
    {1.0, 0.0, -1.0}."""
    cases = (
        (100.0, 100.5), (100.5, 100.0), (100.0, 100.0),
        (5.0, 5.5), (5.5, 5.0), (5.0, 5.0),
        (0.5, 0.5000000000000001), (0.5000000000000001, 0.5),
        (1e300, math.nextafter(1e300, math.inf)),
        (math.nextafter(1e300, math.inf), 1e300),
        (5e-324, 1e-323), (1e-323, 5e-324), (5e-324, 5e-324),
        (170.0, 171.0), (171.0, 170.0), (170.0, 170.0),
    )
    for open_price, close_price in cases:
        high = max(open_price, close_price)
        low = min(open_price, close_price)
        value = CANDLE_DIRECTION_EXECUTOR.execute(make_direction_context(
            open_price=open_price, high=high, low=low,
            close_price=close_price)).outputs["candle_direction"]
        assert value in _ALLOWED_DOMAIN, (open_price, close_price, value)
        assert isinstance(value, float)


def test_hep9_cd_09_result_type_is_float():
    """Тип результата — float на всех трёх ветках (ТЗ HE-P9 §2.4 п.9)."""
    for open_price, close_price in ((100.0, 101.0), (101.0, 100.0),
                                    (100.0, 100.0)):
        value = CANDLE_DIRECTION_EXECUTOR.execute(make_direction_context(
            open_price=open_price, high=max(open_price, close_price),
            low=min(open_price, close_price),
            close_price=close_price)).outputs["candle_direction"]
        assert isinstance(value, float), (open_price, close_price)
        assert type(value) is float


def test_hep9_cd_10_no_negative_zero_in_output():
    """Отсутствие -0.0 (ТЗ HE-P9 §2.2/§2.4 п.10): doji-ветка даёт
    ровно +0.0 на всех валидированных масштабах (цена строго > 0.0,
    events.py:118-130 — 0.0 и -0.0 как ЦЕНЫ upstream'ом отвергаются и
    не являются достижимыми входами; нулевые входы документированы
    только на синтетическом носителе в test_hep9_cd_16, где ветка
    else присваивает литерал +0.0); bull/bear ветки — ненулевые
    константы; -0.0 в принципе не присваивается ни одной веткой
    формулы."""
    doji_scales = (5e-324, 0.5, 1.0, 100.0, 123456.789)
    for open_price in doji_scales:
        value = CANDLE_DIRECTION_EXECUTOR.execute(make_direction_context(
            open_price=open_price, high=open_price,
            low=open_price, close_price=open_price)) \
            .outputs["candle_direction"]
        assert value == 0.0
        assert math.copysign(1.0, value) == 1.0, open_price
        assert repr(value) == "0.0"
        assert isinstance(value, float)
    for open_price, close_price, expected in (
            (100.0, 101.0, 1.0), (101.0, 100.0, -1.0)):
        value = CANDLE_DIRECTION_EXECUTOR.execute(make_direction_context(
            open_price=open_price, high=max(open_price, close_price),
            low=min(open_price, close_price),
            close_price=close_price)).outputs["candle_direction"]
        assert value == expected
        assert math.copysign(1.0, value) == math.copysign(1.0, expected)


def test_hep9_cd_11_deterministic_repeated_execution():
    """Повторный расчёт даёт ИДЕНТИЧНЫЙ результат (ТЗ HE-P9 §2.4 п.11):
    тот же context и свежий context — битовые совпадения repr()."""
    context = make_direction_context(open_price=10.0, high=10.5,
                                     low=9.5, close_price=10.25)
    first = CANDLE_DIRECTION_EXECUTOR.execute(context)
    second = CANDLE_DIRECTION_EXECUTOR.execute(context)
    assert first.outputs == second.outputs
    assert repr(first.outputs["candle_direction"]) == \
        repr(second.outputs["candle_direction"])
    third = CANDLE_DIRECTION_EXECUTOR.execute(make_direction_context(
        open_price=10.0, high=10.5, low=9.5, close_price=10.25))
    assert third.outputs == first.outputs
    # doji-ветка тоже детерминирована:
    doji_context = make_direction_context(open_price=7.0, high=7.0,
                                          low=7.0, close_price=7.0)
    assert repr(CANDLE_DIRECTION_EXECUTOR.execute(doji_context)
                .outputs["candle_direction"]) == "0.0"
    assert repr(CANDLE_DIRECTION_EXECUTOR.execute(doji_context)
                .outputs["candle_direction"]) == "0.0"


def test_hep9_cd_12_stateless_across_events():
    """Никакого состояния между событиями (ТЗ HE-P9 §2.4 п.12):
    последовательность разных баров — независимые корректные классы;
    «памяти» о прошлых событиях нет (после бычьего бара точный doji
    даёт ровно 0.0, а не что-то «относительное»); next_state не
    возвращается ни на одном вызове."""
    sequence = (
        (100.0, 101.0, 1.0),
        (101.0, 100.0, -1.0),
        (50.0, 50.0, 0.0),
        (100.0, 100.00000000000001, 1.0),
        (50.0, 50.0, 0.0),
    )
    for index, (open_price, close_price, expected) in \
            enumerate(sequence, start=1):
        result = CANDLE_DIRECTION_EXECUTOR.execute(make_direction_context(
            open_price=open_price, high=max(open_price, close_price),
            low=min(open_price, close_price), close_price=close_price,
            sequence_number=index))
        assert result.next_state is None
        assert result.outputs == {"candle_direction": expected}


def test_hep9_cd_13_no_parameters_no_initial_state():
    """Никаких параметров (ТЗ HE-P9 §2.4 п.13): param_names=(),
    initial_state отсутствует, фабрика состояния возвращает {}
    (stateless-контракт blocks.py:102-104), context.params реального
    вызова пуст."""
    assert CANDLE_DIRECTION_EXECUTOR.param_names == ()
    assert CANDLE_DIRECTION_EXECUTOR.initial_state is None
    assert CANDLE_DIRECTION_EXECUTOR.make_initial_state() == {}
    context = make_direction_context(open_price=100.0, high=101.0,
                                     low=99.0, close_price=100.5)
    assert dict(context.params) == {}
    assert CANDLE_DIRECTION_EXECUTOR.execute(context).outputs == \
        {"candle_direction": 1.0}


def test_hep9_cd_14_only_open_and_close_fields_used():
    """Исполнитель читает ТОЛЬКО open и close (HE-P8 §8.3): разные
    валидированные volume/high/low при равных open/close дают
    ПОБИТОВО одинаковый выход; изменение close при прочих равных
    ИЗМЕНЯЕТ выход (доказательство, что close действительно
    читается), изменение open тоже."""
    value_a = CANDLE_DIRECTION_EXECUTOR.execute(make_direction_context(
        open_price=100.0, high=200.0, low=50.0, close_price=100.0,
        volume=1.0)).outputs["candle_direction"]
    value_b = CANDLE_DIRECTION_EXECUTOR.execute(make_direction_context(
        open_price=100.0, high=101.0, low=99.0, close_price=100.0,
        volume=999999.0)).outputs["candle_direction"]
    assert repr(value_a) == repr(value_b) == "0.0"
    changed_close = CANDLE_DIRECTION_EXECUTOR.execute(
        make_direction_context(
            open_price=100.0, high=101.0, low=99.0, close_price=100.5)) \
        .outputs["candle_direction"]
    assert changed_close == 1.0 and changed_close != value_a
    changed_open = CANDLE_DIRECTION_EXECUTOR.execute(
        make_direction_context(
            open_price=100.5, high=101.0, low=99.0, close_price=100.0)) \
        .outputs["candle_direction"]
    assert changed_open == -1.0 and changed_open != value_a


def test_hep9_cd_15_exactly_one_output_key_json_safe():
    """Ровно один output-ключ candle_direction (ТЗ HE-P9 §7); значения
    float и JSON-safe (validate_json_value ядра) на всех трёх ветках."""
    for open_price, close_price in ((100.0, 101.0), (101.0, 100.0),
                                    (100.0, 100.0)):
        result = CANDLE_DIRECTION_EXECUTOR.execute(make_direction_context(
            open_price=open_price, high=max(open_price, close_price),
            low=min(open_price, close_price), close_price=close_price))
        assert set(result.outputs.keys()) == {"candle_direction"}
        value = result.outputs["candle_direction"]
        assert isinstance(value, float)
        validate_json_value(dict(result.outputs),
                            f"hep9 test outputs ({open_price!r}, "
                            f"{close_price!r})")


def test_hep9_cd_16_result_guard_has_no_triggering_input():
    """Защитный result-guard (HE-P8 §8.6.2) и невозможность
    некорректного результата (ТЗ HE-P9 §2.4 п.15) — ДОКУМЕНТИРУЕТСЯ
    честно, исчерпывающим sweep'ом ДОМЕНА на синтетическом носителе
    (_AnyPayloadCarrier, ВНЕ валидированного контура):
    для ЛЮБОГО мыслимого float-входа — включая NaN/±Inf/-0.0/
    subnormal/чрезмерные величины, НЕДОСТИЖИМЫЕ в ядре (events.py:
    118-130 отклоняет их штатным InvalidEvent) — формула возвращает
    ровно одну из трёх литеральных констант {1.0, 0.0, -1.0}:
    сравнение double тотально (NaN уходит в ветку else -> литерал
    0.0), других присваиваний в формуле НЕТ. Следствие: ветка
    result-guard'а не имеет триггера ни на каком входе (строже
    прецедентов bar_range/candle_body, где guard-ветка достижима на
    синтетическом payload); guard сохранён как fail-closed-утверждение
    принятого проекта HE-P8 §8.6.2. NaN/Inf входы НЕ выдаются за
    достижимые — реальная линия обороны проверена отдельно
    (test_hep9_cd_17: upstream InvalidEvent)."""
    probes = (
        float("nan"), float("inf"), float("-inf"), 0.0, -0.0,
        5e-324, -5e-324, 1e308, -1e308, 1.7976931348623157e308,
        0.5, -0.5, 100.0, -100.0, 170.0, -170.0, 1e-310,
    )
    for close_price in probes:
        for open_price in probes:
            carrier = _CarrierContext(_AnyPayloadCarrier(
                {"bar": {"open": open_price, "high": 1.0, "low": 0.0,
                         "close": close_price, "volume": 1.0}}))
            result = CANDLE_DIRECTION_EXECUTOR.execute(carrier)
            value = result.outputs["candle_direction"]
            assert value in _ALLOWED_DOMAIN, (open_price, close_price,
                                              value)
            assert isinstance(value, float)
    # точечная документация NaN-семантики сравнения (вне контура):
    # NaN-сравнения ложны в обе стороны -> ветка else -> литерал +0.0;
    # +0.0 (НЕ -0.0) — корректный элемент домена.
    nan_probe = _CarrierContext(_AnyPayloadCarrier(
        {"bar": {"open": float("nan"), "high": 1.0, "low": 0.0,
                 "close": float("nan"), "volume": 1.0}}))
    value = CANDLE_DIRECTION_EXECUTOR.execute(nan_probe) \
        .outputs["candle_direction"]
    assert value == 0.0 and math.copysign(1.0, value) == 1.0


def test_hep9_cd_17_upstream_rejects_invalid_prices():
    """NaN/Inf/bool/строковые цены отвергаются UPSTREAM штатным
    конструктором RuntimeEvent (events.py:118-130 _validate_price,
    InvalidEvent) — эти входы НЕ выдаются за достижимые входы
    исполнителя (ТЗ HE-P9 §2.4 п.15); результат-guard исполнителя —
    оборона в глубину по принятому проекту HE-P8 §8.6.2 (см.
    test_hep9_cd_16: триггера не существует)."""
    base = {"high": 101.0, "low": 99.0, "volume": 1000.0}
    for bad_close in (True, False, float("nan"), float("inf"),
                      float("-inf"), "100.5"):
        with pytest.raises(InvalidEvent) as excinfo:
            make_event(
                event_id="bar_bad_close_0001",
                event_type=RuntimeEventType.BAR_CLOSED,
                instrument_id=INSTRUMENT_ID,
                event_time=_event_time(1),
                sequence_number=1,
                payload={"bar": {**base, "open": 100.0,
                                 "close": bad_close}},
                source="hep9_candle_direction_test",
                execution_run_id=EXECUTION_RUN_ID,
                stream_epoch=1)
        assert ".close" in str(excinfo.value), bad_close
    for bad_open in (True, float("nan"), float("inf"), "100.0"):
        with pytest.raises(InvalidEvent) as excinfo:
            make_event(
                event_id="bar_bad_open_0001",
                event_type=RuntimeEventType.BAR_CLOSED,
                instrument_id=INSTRUMENT_ID,
                event_time=_event_time(1),
                sequence_number=1,
                payload={"bar": {**base, "open": bad_open,
                                 "close": 100.5}},
                source="hep9_candle_direction_test",
                execution_run_id=EXECUTION_RUN_ID,
                stream_epoch=1)
        assert ".open" in str(excinfo.value), bad_open


# === 2. КОНТРАКТ ИСПОЛНИТЕЛЯ (ТЗ HE-P9 §2.1; HE-P8 §8.1-8.5) ===================

def test_hep9_cd_18_executor_identity_fields():
    """Идентичность исполнителя ровно по контракту ТЗ HE-P9 §2.1
    (HE-P8 §8.1-8.5); stateless без initial_state; make_initial_state()
    возвращает {}; family записи H.2 = momentum (решение владельца
    ТЗ HE-P9 §0.1 — проверяется в записи, test_hep9_cd_26)."""
    assert isinstance(CANDLE_DIRECTION_EXECUTOR, BlockExecutor)
    assert CANDLE_DIRECTION_EXECUTOR.block_id == "candle_direction"
    assert CANDLE_DIRECTION_EXECUTOR.block_version == "1.0.0"
    assert CANDLE_DIRECTION_EXECUTOR.outputs == ("candle_direction",)
    assert CANDLE_DIRECTION_EXECUTOR.param_names == ()
    assert CANDLE_DIRECTION_EXECUTOR.stateful is False
    assert CANDLE_DIRECTION_EXECUTOR.initial_state is None
    assert CANDLE_DIRECTION_EXECUTOR.make_initial_state() == {}
    assert "НЕ торговая логика" in CANDLE_DIRECTION_EXECUTOR.description
    assert "точное равенство" in CANDLE_DIRECTION_EXECUTOR.description


def test_hep9_cd_19_executor_is_frozen_dataclass():
    """Исполнитель — НЕИЗМЕНЯЕМЫЙ frozen dataclass BlockExecutor
    (прямая конструкция, НЕ подкласс/контейнер/реестр): любая попытка
    записи -> FrozenInstanceError; значение после отказа не изменено."""
    assert type(CANDLE_DIRECTION_EXECUTOR) is BlockExecutor
    with pytest.raises(dataclasses.FrozenInstanceError):
        CANDLE_DIRECTION_EXECUTOR.block_id = "tampered"
    with pytest.raises(dataclasses.FrozenInstanceError):
        CANDLE_DIRECTION_EXECUTOR.outputs = ("rogue",)
    assert CANDLE_DIRECTION_EXECUTOR.block_id == "candle_direction"
    assert CANDLE_DIRECTION_EXECUTOR.outputs == ("candle_direction",)


def test_hep9_cd_20_stateless_no_next_state():
    """Stateless-результат: next_state НЕ возвращается ни на одном
    вызове (stateless-состояние не существует, instance.py:663-668)."""
    sequence = ((100.0, 101.0, 1.0), (101.0, 100.0, -1.0),
                (100.0, 100.0, 0.0))
    for index, (open_price, close_price, expected) in \
            enumerate(sequence, start=1):
        result = CANDLE_DIRECTION_EXECUTOR.execute(make_direction_context(
            open_price=open_price, high=max(open_price, close_price),
            low=min(open_price, close_price), close_price=close_price,
            sequence_number=index))
        assert result.next_state is None
        assert result.outputs == {"candle_direction": expected}


def test_hep9_cd_21_exact_literal_constants_no_arithmetic():
    """Выход — ЛИТЕРАЛЬНЫЕ константы, никакой арифметики над double
    (HE-P8 §8.2/§8.3): значения совпадают с константами и по repr
    (побитово), включая отсутствие -0.0 и любых промежуточных
    вычисленных значений; сравнение с разностью (которую блок НЕ
    вычисляет) только документирует независимость от величины тела."""
    for open_price, close_price, expected in (
            (100.0, 100.5, 1.0), (100.5, 100.0, -1.0),
            (100.0, 100.0, 0.0)):
        value = CANDLE_DIRECTION_EXECUTOR.execute(make_direction_context(
            open_price=open_price, high=max(open_price, close_price),
            low=min(open_price, close_price),
            close_price=close_price)).outputs["candle_direction"]
        assert repr(value) == repr(expected)
    # различие масштабов НЕ влияет на класс (нет вычисления разности):
    for factor in (0.01, 1.0, 100.0, 10000.0):
        value = CANDLE_DIRECTION_EXECUTOR.execute(make_direction_context(
            open_price=100.0 * factor, high=101.0 * factor,
            low=99.0 * factor, close_price=100.5 * factor)) \
            .outputs["candle_direction"]
        assert value == 1.0, factor


# === 3. ОТКАЗ ДЛЯ ПОСТОРОННИХ СОБЫТИЙ (ТЗ HE-P9 §2.3) ==========================

def test_hep9_cd_22_non_bar_closed_rejected_direct():
    """Постороннее событие НЕ интерпретируется под свечу (ТЗ HE-P9
    §2.3): реальные SESSION_STARTED / MARKET_DATA_UPDATE /
    RESET_REQUESTED (штатный конструктор, полная валидация ядра) в
    реальном BlockExecutionContext -> BlockExecutionError от
    исполнителя."""
    for event_type, payload in (
            (RuntimeEventType.SESSION_STARTED, {}),
            (RuntimeEventType.MARKET_DATA_UPDATE, {"price": 100.0}),
            (RuntimeEventType.RESET_REQUESTED, {}),
    ):
        event = make_non_bar_event(event_type=event_type, payload=payload)
        context = BlockExecutionContext(
            block_instance=_CANDLE_DIRECTION_BLOCK_INSTANCE,
            role=BlockRole.ENTRY_FILTER, params={},
            event=event, state={})
        with pytest.raises(BlockExecutionError) as excinfo:
            CANDLE_DIRECTION_EXECUTOR.execute(context)
        assert "candle_direction" in str(excinfo.value)
        assert event_type.value in str(excinfo.value)


def test_hep9_cd_23_non_bar_closed_rejected_at_runtime_core():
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
    assert "candle_direction" in str(excinfo.value)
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
        payload={"bar": {"open": 100.0, "high": 101.0, "low": 99.0,
                         "close": 100.0, "volume": 1000.0}},
        source="hep9_candle_direction_test",
        execution_run_id=EXECUTION_RUN_ID,
        stream_epoch=1)
    result = instance.process_event(bar_event)
    assert result.block_outputs[CANDLE_DIRECTION_INSTANCE_ID] == \
        {"candle_direction": 0.0}
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE


# === 4. РЕГИСТРАЦИЯ (ТЗ HE-P9 §7; HE-P8 §8.9) ==================================

def test_hep9_cd_24_h2_mapping_exactly_16_keys_owner_decisions():
    """Запись H.2 (HE-P8 §8.10) содержит РОВНО 16 ключей _ENTRY_KEYS
    (проверка строгой схемы): 15 обязательных + optional
    implementation_ref; family="momentum" и формулировка нейтрального
    класса — ЯВНЫЕ решения владельца ТЗ HE-P9 §0.1;
    usage_constraints содержат ТЗ-перечень; test evidence в mapping НЕ
    включается."""
    entry = candle_direction_spec_entry()
    expected_keys = {
        "block_id", "block_version", "family", "purpose", "inputs",
        "outputs", "param_specs", "required_history_hint", "stateful",
        "state_requirements", "historical_engine_compatibility",
        "usage_constraints", "contract_version", "status", "fixture",
        "implementation_ref",
    }
    assert set(entry.keys()) == expected_keys
    assert len(entry) == 16
    assert entry["family"] == "momentum"          # ТЗ HE-P9 §0.1
    assert entry["outputs"] == ["candle_direction"]
    assert entry["inputs"] == ["BAR_CLOSED"]
    assert entry["param_specs"] == []
    assert entry["required_history_hint"] == 0
    assert entry["stateful"] is False
    assert entry["state_requirements"] == []
    assert entry["contract_version"] == "block_contract_v1"
    assert entry["status"] == "IMPLEMENTED"
    assert entry["fixture"] is False
    assert entry["implementation_ref"] == IMPLEMENTATION_REF
    assert entry["historical_engine_compatibility"]["supported"] is False
    for constraint in ("COMPUTATION_ONLY", "NOT_TRADING_LOGIC",
                       "NOT_A_SIGNAL", "NOT_BUY_OR_SELL_DECISION",
                       "NO_THRESHOLD_IN_BLOCK",
                       "NO_PARAMETER_OPTIMIZATION",
                       "EXACT_EQUALITY_NO_TOLERANCE",
                       "NEUTRAL_CLASS_IS_GEOMETRY"):
        assert constraint in entry["usage_constraints"]
    purpose = entry["purpose"]
    assert "геометрическая классификация" in purpose
    assert "ГЕОМЕТРИЧЕСКИЙ класс" in purpose
    assert "НЕ торговое воздержание" in purpose


def test_hep9_cd_25_correct_spec_and_executor_registered():
    """Корректная H.2 запись (HE-P8 §8.10, 16 ключей) + корректный
    executor регистрируются через публичные API: BlockRegistry.register
    + register_production_executors; require() возвращает ИМЕННО
    переданный экземпляр; запись фиксирует контракт ТЗ HE-P9 §2.1."""
    spec_registry, executive_registry = \
        _candle_direction_owner_registries()
    registration = spec_registry.get("candle_direction", "1.0.0")
    assert registration is not None
    assert registration.status.value == "IMPLEMENTED"
    assert registration.fixture is False
    assert registration.stateful is False
    assert tuple(registration.outputs) == ("candle_direction",)
    assert registration.implementation_ref == IMPLEMENTATION_REF
    assert executive_registry.count() == 1
    assert executive_registry.require("candle_direction", "1.0.0") \
        is CANDLE_DIRECTION_EXECUTOR
    assert executive_registry.registered_keys() == \
        (("candle_direction", "1.0.0"),)


def test_hep9_cd_26_implementation_ref_resolves_to_real_instance():
    """implementation_ref записи соответствует РЕАЛЬНОМУ модулю и
    экземпляру: файл существует, модуль импортируется, атрибут — ТОТ ЖЕ
    объект CANDLE_DIRECTION_EXECUTOR (формат "<путь>::<ИМЯ_ЭКЗЕМПЛЯРА>")."""
    entry = candle_direction_spec_entry()
    assert entry["implementation_ref"] == IMPLEMENTATION_REF
    path_part, separator, attribute = IMPLEMENTATION_REF.partition("::")
    assert separator == "::" and attribute == "CANDLE_DIRECTION_EXECUTOR"
    import historical_engine.production_blocks as package
    package_dir = os.path.dirname(os.path.abspath(package.__file__))
    assert os.path.isfile(os.path.join(package_dir,
                                       "candle_direction.py"))
    module_name = path_part.replace("/", ".")[:-len(".py")]
    module = importlib.import_module(module_name)
    resolved = getattr(module, attribute)
    assert resolved is CANDLE_DIRECTION_EXECUTOR
    assert isinstance(resolved, BlockExecutor)


def test_hep9_cd_27_unknown_block_id_rejected():
    """Неизвестный block_id (записи в реестре спецификаций нет):
    UnsupportedBlock (blocks.py:150-157); реестр исполнителей пуст."""
    phantom = dataclasses.replace(CANDLE_DIRECTION_EXECUTOR,
                                  block_id="phantom_direction")
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(candle_direction_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(UnsupportedBlock):
        register_production_executors(
            (phantom,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


def test_hep9_cd_28_version_mismatch_rejected():
    """Несовпадение block_version (пары (block_id, version) нет в
    реестре): UnsupportedBlock — «нечёткого» сопоставления версий не
    существует (blocks.py:150-157; каталог HE-P1 §3 п.3)."""
    other_version = dataclasses.replace(CANDLE_DIRECTION_EXECUTOR,
                                        block_version="1.1.0")
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(candle_direction_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(UnsupportedBlock):
        register_production_executors(
            (other_version,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


def test_hep9_cd_29_specified_status_rejected():
    """Статус SPECIFIED записи: исполнение запрещено — UnsupportedBlock
    (blocks.py:158-163; ограничение H.2 SPECIFIED ONLY сохраняется)."""
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(candle_direction_spec_entry(
        status="SPECIFIED", implementation_ref=None))
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(UnsupportedBlock) as excinfo:
        register_production_executors(
            (CANDLE_DIRECTION_EXECUTOR,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert "SPECIFIED" in str(excinfo.value)
    assert executive_registry.count() == 0


def test_hep9_cd_30_fixture_true_rejected_in_working_registry():
    """fixture=true не проходит в рабочий реестр (allow_fixtures=False):
    RegistryError (registry.py:50-54); сочетание SPECIFIED+fixture
    запрещено моделью H.2 (model.py:338-341)."""
    working_registry = BlockRegistry(allow_fixtures=False)
    with pytest.raises(RegistryError):
        working_registry.register(candle_direction_spec_entry(
            status="REGISTERED", fixture=True, implementation_ref=None))
    with pytest.raises(RegistryError):
        working_registry.register(candle_direction_spec_entry(
            status="SPECIFIED", fixture=True, implementation_ref=None))
    assert working_registry.get("candle_direction", "1.0.0") is None


def test_hep9_cd_31_repeated_registration_rejected():
    """Повторная регистрация того же (block_id, block_version): отказ
    ядра ExecutiveBlockRegistrationError (blocks.py:190-195); счётчик
    и состав не меняются, «тихой» замены не существует."""
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(candle_direction_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    register_production_executors(
        (CANDLE_DIRECTION_EXECUTOR,),
        executive_registry=executive_registry,
        specification_registry=spec_registry)
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (CANDLE_DIRECTION_EXECUTOR,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 1
    assert executive_registry.require("candle_direction", "1.0.0") \
        is CANDLE_DIRECTION_EXECUTOR


def test_hep9_cd_32_wrong_outputs_rejected_at_registration():
    """Неправильный (лишний) output исполнителя отклоняется ЯДРОМ при
    регистрации: ExecutiveBlockRegistrationError (blocks.py:176-182)."""
    rogue = dataclasses.replace(
        CANDLE_DIRECTION_EXECUTOR,
        outputs=("candle_direction", "undeclared_output"))
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(candle_direction_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (rogue,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


def test_hep9_cd_33_stateful_mismatch_rejected():
    """stateful-вариант против stateless-спецификации: отказ ядра
    ExecutiveBlockRegistrationError (blocks.py:170-175)."""
    mismatched = dataclasses.replace(CANDLE_DIRECTION_EXECUTOR,
                                     stateful=True)
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(candle_direction_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (mismatched,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


def test_hep9_cd_34_extra_param_names_rejected():
    """Лишние param_names против param_specs=() спецификации: отказ
    ядра ExecutiveBlockRegistrationError (blocks.py:183-189)."""
    rogue = dataclasses.replace(CANDLE_DIRECTION_EXECUTOR,
                                param_names=("rogue_tolerance",))
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(candle_direction_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (rogue,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


def test_hep9_cd_35_registered_without_implementation_ref_rejected():
    """REGISTERED без fixture и без implementation_ref не получает
    исполнительной реализации: UnsupportedBlock (blocks.py:164-169) —
    реализация «не подтверждена»."""
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(candle_direction_spec_entry(
        status="REGISTERED", implementation_ref=None))
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(UnsupportedBlock):
        register_production_executors(
            (CANDLE_DIRECTION_EXECUTOR,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


def test_hep9_cd_36_incorrect_implementation_ref_detected():
    """НЕВЕРНЫЙ implementation_ref (указывает на ЧУЖОЙ модуль/атрибут)
    НЕ разрешается в CANDLE_DIRECTION_EXECUTOR — та же процедура
    резолюции, что в позитивном тесте, обнаруживает несоответствие.
    ГРАНИЦА (зафиксирована честно, ТЗ HE-P9 §7): содержимое
    implementation_ref ядром при регистрации НЕ сверяется
    (model.py:312-315 — только строка ≤ 256; blocks.py:130-198 —
    статус/outputs/params/stateful); обнаружение неверной ссылки —
    процедурой резолюции владельца (прецедент test_hep7_22/32)."""
    wrong_ref = ("historical_engine/production_blocks/volume_value.py::"
                 "VOLUME_VALUE_EXECUTOR")
    wrong_entry = candle_direction_spec_entry(
        implementation_ref=wrong_ref)
    assert wrong_entry["implementation_ref"] != IMPLEMENTATION_REF
    path_part, separator, attribute = wrong_ref.partition("::")
    assert separator == "::" and \
        attribute != "CANDLE_DIRECTION_EXECUTOR"
    module_name = path_part.replace("/", ".")[:-len(".py")]
    module = importlib.import_module(module_name)
    resolved = getattr(module, attribute)
    # резолюция указывает на ЧУЖОГО executor'а — несоответствие
    # обнаружено
    assert resolved is not CANDLE_DIRECTION_EXECUTOR
    assert resolved is VOLUME_VALUE_EXECUTOR
    assert resolved is not BAR_RANGE_EXECUTOR
    assert resolved is not CANDLE_BODY_EXECUTOR


# === 5. RUNTIME-ЯДРО: НЕГАТИВНЫЕ ВЕТКИ И ТРАНЗАКЦИОННОСТЬ (ТЗ HE-P9 §7) ========

def test_hep9_cd_37_wrong_outputs_rejected_at_runtime_core():
    """Исполнитель с совпадающими заявленными outputs, но лишним ключом
    в фактическом результате: отказ ЯДРА на событии
    (BlockExecutionError, instance.py:630-641), состояние не меняется."""
    rogue = dataclasses.replace(CANDLE_DIRECTION_EXECUTOR,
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
            payload={"bar": {"open": 100.0, "high": 101.0, "low": 99.0,
                             "close": 100.5, "volume": 1000.0}},
            source="hep9_candle_direction_test",
            execution_run_id=EXECUTION_RUN_ID,
            stream_epoch=1))
    assert "rogue_output" in str(excinfo.value) or "outputs" in \
        str(excinfo.value)
    assert instance.state_version == version_before
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE


def test_hep9_cd_38_stateless_next_state_rejected_at_core():
    """stateless-исполнитель, вернувший next_state: отказ ЯДРА
    (BlockExecutionError, instance.py:663-668); регистрация такой
    реализации НЕВОЗМОЖНА отдельно (stateful mismatch), здесь
    проверяется именно runtime-ветка."""
    variant = dataclasses.replace(CANDLE_DIRECTION_EXECUTOR,
                                  execute=_exec_with_next_state)
    instance = _make_active_instance(executor=variant)
    with pytest.raises(BlockExecutionError):
        instance.process_event(make_event(
            event_id="bar_nextstate_0001",
            event_type=RuntimeEventType.BAR_CLOSED,
            instrument_id=INSTRUMENT_ID,
            event_time=_event_time(1),
            sequence_number=1,
            payload={"bar": {"open": 100.0, "high": 101.0, "low": 99.0,
                             "close": 100.0, "volume": 1000.0}},
            source="hep9_candle_direction_test",
            execution_run_id=EXECUTION_RUN_ID,
            stream_epoch=1))
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE


def test_hep9_cd_39_executor_exception_transactional_refusal():
    """Исключение исполнителя -> штатный отказ ядра БЕЗ частичного
    изменения состояния (ТЗ HE-P9 §7): state_version/статус не
    меняются; повторная доставка ТОГО ЖЕ event_id возможна (дубликат-
    гвард не blacklist'ит несостоявшуюся доставку — событие не было
    закоммичено)."""
    broken = dataclasses.replace(CANDLE_DIRECTION_EXECUTOR,
                                 execute=_raising_execute)
    instance = _make_active_instance(executor=broken)
    version_before = instance.state_version
    event = make_event(
        event_id="bar_fail_0001",
        event_type=RuntimeEventType.BAR_CLOSED,
        instrument_id=INSTRUMENT_ID,
        event_time=_event_time(1),
        sequence_number=1,
        payload={"bar": {"open": 100.0, "high": 101.0, "low": 99.0,
                         "close": 100.5, "volume": 1000.0}},
        source="hep9_candle_direction_test",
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


# === 6. RUNTIME-ИНТЕГРАЦИЯ (ТЗ HE-P9 §4.3) =====================================

def test_hep9_cd_40_runtime_instance_block_outputs_visible(source):
    """Реальный RuntimeInstance (публичный путь H.5/H.3) + BAR_CLOSED:
    результат candle_direction появляется в
    EventProcessingResult.block_outputs по instance_id (ТЗ HE-P9
    §4.3); state_version монотонна; статус ACTIVE; значение совпадает
    с прямой функцией. Контуры fixture-блоков исполняются штатно рядом
    (block_outputs содержит их instance_id). ГРАНИЦА (честно, ТЗ
    HE-P9 §4.4): HE-4 НЕ собирает сырое значение candle_direction
    автоматически — видимостью результата является block_outputs
    RuntimeInstance."""
    assert isinstance(source, HistoricalDataSource)
    instance = _make_active_instance()
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE
    event_first = make_event(
        event_id="bar_rt_0001",
        event_type=RuntimeEventType.BAR_CLOSED,
        instrument_id=INSTRUMENT_ID,
        event_time=_event_time(1),
        sequence_number=1,
        payload={"bar": {"open": 100.0, "high": 101.0, "low": 99.0,
                         "close": 100.5, "volume": 1000.0}},
        source="hep9_candle_direction_test",
        execution_run_id=EXECUTION_RUN_ID,
        stream_epoch=1)
    result_first = instance.process_event(event_first)
    assert isinstance(result_first, EventProcessingResult)
    assert result_first.kind == "event"
    assert result_first.block_outputs[CANDLE_DIRECTION_INSTANCE_ID] == \
        {"candle_direction": 1.0}
    assert CANDLE_DIRECTION_INSTANCE_ID in result_first.block_outputs
    assert set(result_first.block_outputs.keys()) == \
        {"const_value", "counter", "price_delta",
         CANDLE_DIRECTION_INSTANCE_ID}
    assert result_first.state_version_after == 2
    event_second = make_event(
        event_id="bar_rt_0002",
        event_type=RuntimeEventType.BAR_CLOSED,
        instrument_id=INSTRUMENT_ID,
        event_time=_event_time(2),
        sequence_number=2,
        payload={"bar": {"open": 105.0, "high": 106.0, "low": 96.0,
                         "close": 105.0, "volume": 2500.75}},
        source="hep9_candle_direction_test",
        execution_run_id=EXECUTION_RUN_ID,
        stream_epoch=1)
    result_second = instance.process_event(event_second)
    assert result_second.block_outputs[CANDLE_DIRECTION_INSTANCE_ID] == \
        {"candle_direction": 0.0}
    assert math.copysign(1.0, result_second.block_outputs[
        CANDLE_DIRECTION_INSTANCE_ID]["candle_direction"]) == 1.0
    assert result_second.state_version_after == 3
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE


# === 7. ПАРАМЕТРЫ И ПРОФИЛЬ (ТЗ HE-P9 §4.3; прецедент test_hep7_38/39) =========

def test_hep9_cd_41_empty_param_contract_passes_profile():
    """param_names=(): блок candle_direction НЕ требует параметров — в
    профиле принятого контура нет ни одной привязки
    candle_direction_r1.*, полная валидация H.2 (validate_profile)
    проходит, паспорт строится, а executor параметров не получает
    (context.params == {}). ГРАНИЦА: пустой профиль параметров в H.2
    физически невозможен (parameter_profiles/model.py:217), поэтому
    носителем объявленных параметров служит принятый fixture-контур
    (новые параметры не изобретаются)."""
    spec_registry = _fixture_plus_candle_direction_spec_registry()
    definition = DefinitionDocument.from_mapping(
        _runtime_definition_mapping())
    profile_mapping = make_profile_mapping()
    candle_direction_keys = [
        name for name in profile_mapping["params"]
        if name.startswith(f"{CANDLE_DIRECTION_INSTANCE_ID}.")]
    assert candle_direction_keys == []
    validated = validate_profile(
        ParameterProfile.from_mapping(profile_mapping), definition,
        spec_registry)
    assert validated.profile is not None
    passport = build_passport(definition, spec_registry)
    assert passport is not None
    context = make_direction_context(open_price=100.0, high=101.0,
                                     low=99.0, close_price=100.5)
    assert dict(context.params) == {}
    assert CANDLE_DIRECTION_EXECUTOR.execute(context).outputs == \
        {"candle_direction": 1.0}


def test_hep9_cd_42_undeclared_param_rejected_by_profile():
    """Параметр профиля для экземпляра candle_direction НЕ объявлен
    блоком (param_specs=()): отказ H.2 валидации профиля ProfileError
    (validate.py:87-91 — привязка на необъявленный параметр)."""
    spec_registry = _fixture_plus_candle_direction_spec_registry()
    definition = DefinitionDocument.from_mapping(
        _runtime_definition_mapping())
    profile_mapping = make_profile_mapping()
    rogue_param = f"{CANDLE_DIRECTION_INSTANCE_ID}.rogue_tolerance"
    profile_mapping["params"][rogue_param] = 1e-9
    profile_mapping["param_spec_bindings"].append({
        "param_name": rogue_param,
        "source": {"kind": "block_instance",
                   "instance_id": CANDLE_DIRECTION_INSTANCE_ID}})
    with pytest.raises(ProfileError):
        validate_profile(
            ParameterProfile.from_mapping(profile_mapping),
            definition, spec_registry)


# === 8. СКВОЗНОЙ КОНТУР HE-3 (ТЗ HE-P9 §4.3; прецедент test_hep7_40/41) ========

def test_hep9_cd_43_full_he3_smoke_with_owner_registries(source, data_dir):
    """Сквозной smoke-тест через HE-3 с владельческими реестрами (ТЗ
    HE-P9 §4.3): VirtualRunConfig со своими
    specification_registry/executive_registry (fixture-каталог
    принятого контура + production-запись candle_direction),
    definition — принятый fixture-контур + блок-экземпляр
    candle_direction БЕЗ новых условий/порогов. DELIVERED 8/8
    ДОКАЗЫВАЕТ исполнение candle_direction на каждом событии: отказ
    любого блока отклонил бы событие целиком (fail-closed
    instance.py:621-629), и DELIVERED был бы невозможен. Инварианты
    режима: исполнение выключено, ноль ордеров/fills, только
    order_not_created/EXECUTION_NOT_PERMITTED, аудит RECONCILED.
    Сырое значение в журналы HE-3 НЕ попадает (граница HE-P2 §8.4) —
    наблюдаемая видимость block_outputs проверена на RuntimeInstance
    (test_hep9_cd_40)."""
    assert isinstance(source, HistoricalDataSource)
    dataset = build_real_dataset(source, data_dir, figis=(FIGI_A,), rows=8)
    spec_registry = _fixture_plus_candle_direction_spec_registry()
    executive_registry = ExecutiveBlockRegistry()
    register_production_executors(
        tuple(RUNTIME_TEST_EXECUTORS) + (CANDLE_DIRECTION_EXECUTOR,),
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


def test_hep9_cd_44_two_full_runs_identical_digests(source, data_dir):
    """Детерминизм (прецедент HE-P3 test_hep3_31, HE-P5 test_hep5_38,
    HE-P7 test_hep7_41): два полных прогона одного набора на свежих
    сборках — идентичные digests decision-журнала и всех слой-журналов."""
    assert isinstance(source, HistoricalDataSource)
    dataset = build_real_dataset(source, data_dir, figis=(FIGI_A,), rows=8)
    spec_registry = _fixture_plus_candle_direction_spec_registry()
    executive_registry = ExecutiveBlockRegistry()
    register_production_executors(
        tuple(RUNTIME_TEST_EXECUTORS) + (CANDLE_DIRECTION_EXECUTOR,),
        executive_registry=executive_registry,
        specification_registry=spec_registry)

    def build_and_run():
        config = _smoke_config(dataset, spec_registry,
                               executive_registry)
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


# === 9. AST-ГРАНИЦЫ МОДУЛЯ (ТЗ HE-P9 §7; прецедент test_hep7_42) ===============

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


def _candle_direction_module_source():
    """Исходник реализованного модуля (только чтение)."""
    import historical_engine.production_blocks.candle_direction \
        as candle_direction_module
    with open(candle_direction_module.__file__, "r",
              encoding="utf-8") as handle:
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


def test_hep9_cd_45_ast_boundaries_of_candle_direction_module():
    """AST: импорты исполнителя ограничены {math, strategy_runtime}
    (корень strategy_runtime.events — тот же корень strategy_runtime);
    НЕТ классов, НЕТ запрещённых вызовов (ФС/время/случайность/сеть/
    окружение/динамический код); переменные уровня модуля — только
    __all__ и неизменяемый экземпляр CANDLE_DIRECTION_EXECUTOR (frozen
    dataclass, без глобального изменяемого состояния); единственная
    функция — _candle_direction_execute (ТЗ HE-P9 §3.1; HE-P8 §8.9 п.4)."""
    tree = ast.parse(_candle_direction_module_source())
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
        {"__all__", "CANDLE_DIRECTION_EXECUTOR"}
    function_names = {node.name for node in tree.body
                      if isinstance(node, ast.FunctionDef)}
    assert function_names == {"_candle_direction_execute"}
    for node in ast.walk(tree):
        assert not isinstance(node, ast.ClassDef), \
            "исполнитель не вводит классов (экземпляр frozen dataclass)"
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name):
                assert func.id not in _FORBIDDEN_CALL_NAMES
            if isinstance(func, ast.Attribute):
                assert func.attr not in _FORBIDDEN_ATTRIBUTE_CALLS
