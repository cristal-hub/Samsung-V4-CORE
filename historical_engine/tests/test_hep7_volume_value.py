# historical_engine/tests/test_hep7_volume_value.py
# SAMSUNG V4 — HISTORICAL ENGINE — TASK HE-P7-IMPLEMENTATION.
# Тесты ТРЕТЬЕГО production BlockExecutor VOLUME_VALUE = float(volume)
# (ТЗ HE-P7 §7; нормативный контракт — принятый аудит HE-P6 §7.1-7.13;
# прецедент — принятые test_hep3_bar_range.py / test_hep5_candle_body.py,
# тесты НЕ скопированы механически: числовая семантика VOLUME_VALUE
# (passthrough float, -0.0, subnormal, большие значения, целые payload)
# отличается от вычитания OHLC и покрыта собственными случаями).
#
# ПРАВИЛА:
#   * только СУЩЕСТВУЮЩИЕ публичные API ядра: strategy_runtime,
#     block_registry, strategy_definitions, parameter_profiles,
#     strategy_passports, validators, historical_engine (HE-1/HE-3);
#   * регистрация — публичный BlockRegistry.register (H.2) + тонкая
#     обвязка HE-P1 register_production_executors; НИКАКИХ альтернативных
#     реестров/обходов проверок H.2/H.3;
#   * запись H.2 — ТОЧНО формат HE-P6 §7.10 (16 ключей _ENTRY_KEYS);
#     test evidence в mapping НЕ включается (запрет §1.1 каталога);
#   * НЕТ торговой логики: ни порогов, ни BUY/SELL, ни условий, ни
#     стратегических фильтров, ни относительного объёма. Definition
#     runtime-интеграции — ПРИНЯТЫЙ fixture-контур HE-3 как носитель
#     объявленных параметров + блок-экземпляр volume_value БЕЗ
#     entry_logic/параметров; новые пороги НЕ изобретаются (ТЗ HE-P7 §7);
#   * НЕТ включения исполнения: режим HE-3 не нарушается (инвариант
#     execution_enabled == False в собранной интеграции проверяется);
#     НЕТ VirtualOrder/VirtualFill;
#   * детерминизм: фиксированные константы, 5-минутная сетка меток;
#     НЕТ системного времени/случайности/сети/окружения; файловые
#     записи — только pytest tmp_path (через принятый build_real_dataset).
#
# ГРАНИЦЫ (зафиксированы честно, НЕ обходятся):
#   * HE-4 НЕ собирает сырое значение volume_value автоматически
#     (граница как у bar_range/candle_body, HE-P2 §8.4); видимость
#     результата доказана на EventProcessingResult.block_outputs
#     реального RuntimeInstance (test_hep7_36);
#   * содержимое implementation_ref ядром при регистрации НЕ сверяется
#     (model.py:312-315 — только строка; blocks.py:130-198 — статус/
#     outputs/params/stateful); неверная ссылка обнаруживается
#     процедурой резолюции владельца (test_hep7_22/32, прецедент
#     test_hep5_20/30);
#   * bool/NaN/Inf/отрицательный объём отвергаются UPSTREAM штатным
#     конструктором RuntimeEvent (events.py:160-168) — эти входы НЕ
#     выдаются за достижимые входы исполнителя (ТЗ HE-P7 §5); guard
#     исполнителя — оборона в глубину на синтетическом носителе payload
#     (test_hep7_10);
#   * событие НЕ BAR_CLOSED отвергается исполнителем fail-closed
#     (ТЗ HE-P7 §6) — и ПРЯМО, и через реальное ядро (test_hep7_19/20:
#     instance.py:601+ исполняет блоки на всех событиях кроме RESET,
#     поэтому постороннее событие в ядре — штатный транзакционный отказ,
#     состояние не меняется).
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

VOLUME_VALUE_INSTANCE_ID = "volume_value_r1"
INSTRUMENT_ID = "inst_volume_value"
EXECUTION_RUN_ID = "run_hep7_impl_01"
SMOKE_RUN_ID = "run_hep7_smoke_01"
IMPLEMENTATION_REF = (
    "historical_engine/production_blocks/volume_value.py::"
    "VOLUME_VALUE_EXECUTOR")

_VOLUME_VALUE_BLOCK_INSTANCE = BlockInstance(
    instance_id=VOLUME_VALUE_INSTANCE_ID,
    block_id="volume_value",
    block_version="1.0.0",
    role=BlockRole.ENTRY_FILTER)


def _event_time(sequence_number: int) -> str:
    """Детерминированная ISO-8601 UTC метка 5-минутной сетки
    (2026-01-05 10:00 + 5 мин * (n-1)); без системных часов."""
    minute_of_day = 10 * 60 + 5 * (sequence_number - 1)
    hour, minute = divmod(minute_of_day, 60)
    return f"2026-01-05T{hour:02d}:{minute:02d}:00Z"


def make_volume_context(*, open_price=100.0, high=101.0, low=99.0,
                        close_price=100.5, volume=1000.0,
                        sequence_number=1):
    """Реальный BAR_CLOSED RuntimeEvent (штатный конструктор, полная
    валидация ядра, включая OHLC-геометрию events.py:169-174 и
    volume-валидацию events.py:160-168) + реальный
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
        source="hep7_volume_value_test",
        execution_run_id=EXECUTION_RUN_ID,
        stream_epoch=1,
    )
    return BlockExecutionContext(
        block_instance=_VOLUME_VALUE_BLOCK_INSTANCE,
        role=BlockRole.ENTRY_FILTER,
        params={},
        event=event,
        state={},
    )


def make_non_bar_event(*, event_type, payload, sequence_number=1):
    """Реальный RuntimeEvent ПОСТОРОННЕГО типа (штатный конструктор,
    полная валидация ядра) — для fail-closed тестов ТЗ HE-P7 §6."""
    return make_event(
        event_id=f"{event_type.value.lower()}_{sequence_number:04d}",
        event_type=event_type,
        instrument_id=INSTRUMENT_ID,
        event_time=_event_time(sequence_number),
        sequence_number=sequence_number,
        payload=payload,
        source="hep7_volume_value_test",
        execution_run_id=EXECUTION_RUN_ID,
        stream_epoch=1,
    )


# --- запись H.2 (HE-P6 §7.10 verbatim; ровно 16 ключей _ENTRY_KEYS) -----------

def volume_value_spec_entry(*, block_id="volume_value",
                            block_version="1.0.0", status="IMPLEMENTED",
                            fixture=False,
                            implementation_ref=IMPLEMENTATION_REF,
                            outputs=("volume_value",), param_specs=(),
                            stateful=False, state_requirements=()):
    """Точная запись H.2 по принятому аудиту HE-P6 §7.10 (16 ключей,
    формат block_catalog_v1); варианты для негативных веток — только
    именованные параметры (версия/статус/fixture/outputs/params/state/
    ref). Test evidence в mapping НЕ включается."""
    return {
        "block_id": block_id,
        "block_version": block_version,
        "contract_version": "block_contract_v1",
        "family": "volume",
        "purpose": (
            "Computational production block of the historical engine: "
            "deterministic RAW reported volume of the validated "
            "BAR_CLOSED payload, volume_value = float(volume). "
            "Addressability-only variable for future DecisionDefinition "
            "condition bindings (raw payload is unreachable by "
            "conditions). NOT normalized, NOT relative, NOT a threshold, "
            "NOT trading logic, NOT a signal, NOT BUY/SELL; no units "
            "semantics; no comparison to any average or window "
            "(relative_volume/turnover/obv remain separate SPECIFIED "
            "contracts)."),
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
                "Implemented via Stage H.3 BlockExecutor "
                "(ExecutiveBlockRegistry); engine support is claimed "
                "only after the owner's acceptance audit (status "
                "promote is a separate decision)."),
        },
        "usage_constraints": [
            "COMPUTATION_ONLY",
            "NOT_TRADING_LOGIC",
            "NOT_A_SIGNAL",
            "NOT_BUY_OR_SELL_DECISION",
            "NO_THRESHOLD_IN_BLOCK",
            "NO_PARAMETER_OPTIMIZATION",
            "RAW_VOLUME_NO_SCALING",
            "NO_UNITS_INTERPRETATION",
            "NO_RELATIVE_OR_WINDOW_SEMANTICS",
            "PRESERVES_NEGATIVE_ZERO_BIT_EXACT",
        ],
        "status": status,
        "fixture": fixture,
        "implementation_ref": implementation_ref,
    }


def _runtime_definition_mapping():
    """Definition реального RuntimeInstance-контура: ПРИНЯТЫЙ fixture-
    контур HE-3 (3 технических блока, их параметры принадлежат принятой
    fixture-записи) + блок-экземпляр volume_value БЕЗ условий и БЕЗ
    новых параметров.

    ГРАНИЦА (зафиксирована фактической моделью H.2): definition из
    ОДНОГО paramless-блока несобираема — ParameterProfile.from_mapping
    запрещает пустой профиль параметров (parameter_profiles/model.py:
    217, fail-closed), поэтому минимальный собираемый контур использует
    принятый fixture-контур как носитель объявленных параметров. НИ
    ОДНОГО нового порога/условия/параметра НЕ изобретается."""
    definition_mapping = make_definition_mapping()
    definition_mapping["blocks"].append({
        "instance_id": VOLUME_VALUE_INSTANCE_ID,
        "block_id": "volume_value",
        "block_version": "1.0.0",
        "role": "entry_filter"})
    return definition_mapping


def _volume_value_owner_registries():
    """Рабочие владельческие реестры (ТЗ HE-P7 §4):
    BlockRegistry(allow_fixtures=False) + точная запись H.2 через
    публичный register + ExecutiveBlockRegistry + HE-P1 обвязка."""
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(volume_value_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    returned = register_production_executors(
        (VOLUME_VALUE_EXECUTOR,),
        executive_registry=executive_registry,
        specification_registry=spec_registry)
    assert returned is executive_registry
    return spec_registry, executive_registry


def _fixture_plus_volume_value_spec_registry():
    """Спецификации сквозного smoke-теста: ПРИНЯТЫЙ fixture-каталог H.3
    (3 fixture-блока, их условия/пороги принадлежат принятому контуру) +
    production-запись volume_value (fixture=False). Реестр тестового
    scope; РАБОЧИЙ владельческий реестр без fixture проверяется отдельно
    (test_hep7_21 / test_hep7_40)."""
    catalog_path = os.path.join(
        os.path.dirname(os.path.abspath(runtime_test_blocks.__file__)),
        "data", "runtime_test_fixture_catalog_v1.json")
    with open(catalog_path, "r", encoding="utf-8") as handle:
        catalog = load_catalog_document(json.load(handle))
    registry = BlockRegistry(allow_fixtures=True)
    load_catalog_into_registry(catalog, registry)
    registry.register(volume_value_spec_entry())
    return registry


def _make_active_instance(executor=VOLUME_VALUE_EXECUTOR):
    """Реальный RuntimeInstance через публичный путь H.5/H.3
    (RuntimeManager.create_instance -> initialize -> start):
    спецификации — fixture-каталог принятого контура + production-запись
    volume_value; исполнители — RUNTIME_TEST_EXECUTORS + переданный
    вариант volume_value executor (для негативных веток ядра)."""
    spec_registry = _fixture_plus_volume_value_spec_registry()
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
        id_generator=SequentialIdGenerator(prefix="rti_hep7"))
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
    """VirtualRunConfig сквозного smoke-теста (ТЗ HE-P7 §7.4):
    владельческие specification_registry/executive_registry; definition —
    ПРИНЯТЫЙ fixture-контур + блок-экземпляр volume_value БЕЗ условий;
    bindings/scoring-порог — принятые fixture-значения (новые пороги не
    изобретаются); поле execution_enabled в конфигурации НЕ существует
    (исполнение зафиксировано disabled уровнем HE-3)."""
    definition_mapping = make_definition_mapping()
    definition_mapping["blocks"].append({
        "instance_id": VOLUME_VALUE_INSTANCE_ID,
        "block_id": "volume_value",
        "block_version": "1.0.0",
        "role": "entry_filter"})
    return VirtualRunConfig(
        dataset=dataset,
        bindings=BINDINGS_ONE,
        definition_mapping=definition_mapping,
        profile_mapping=make_profile_mapping(),
        execution_run_id=SMOKE_RUN_ID,
        data_source_id="hep7_smoke_dataset_v1",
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
    value = float(context.event.payload["bar"]["volume"])
    return BlockExecutionResult(
        outputs={"volume_value": value, "rogue_output": 1.0})


def _exec_with_next_state(context):
    """Stateless-вариант, возвращающий next_state — отклонение ЯДРА
    (instance.py:663-668: stateless-состояние не существует)."""
    value = float(context.event.payload["bar"]["volume"])
    return BlockExecutionResult(outputs={"volume_value": value},
                                next_state={"x": 1.0})


def _raising_execute(context):
    """Вариант с программным исключением (ValueError) — проверка
    штатного транзакционного отказа ядра (instance.py:621-629)."""
    raise ValueError("намеренный программный отказ теста HE-P7")


class _FakePayloadEvent:
    """НЕ RuntimeEvent: носитель payload и event_type=BAR_CLOSED
    ТОЛЬКО для прямого тестирования минимального числового guard'а
    (через валидированный вход ядра ветка недостижима — bool/NaN/Inf/
    отрицательный объём отвергаются events.py:160-168 до исполнителя;
    см. тест-документацию)."""

    def __init__(self, payload):
        self.payload = payload
        self.event_type = RuntimeEventType.BAR_CLOSED


class _FakeContext:
    """НЕ BlockExecutionContext: носитель .event для guard-теста."""

    def __init__(self, event):
        self.event = event


# === 1. ЧИСЛОВЫЕ ТЕСТЫ (ТЗ HE-P7 §7.1; HE-P6 §4, §7.7) =========================

def test_hep7_01_typical_positive_volume():
    """Обычный положительный объём: float(1000.0) -> ровно 1000.0;
    результат — BlockExecutionResult с float-значением; вход валидирован
    ядром (штатный конструктор RuntimeEvent)."""
    result = VOLUME_VALUE_EXECUTOR.execute(make_volume_context(
        volume=1000.0))
    assert isinstance(result, BlockExecutionResult)
    assert result.outputs == {"volume_value": 1000.0}
    assert isinstance(result.outputs["volume_value"], float)


def test_hep7_02_zero_volume_allowed():
    """Нулевой объём 0.0 -> 0.0 (ТЗ HE-P7 §5: guard НЕ использует
    value <= 0 — нулевой объём валиден; ноль — штатный вход)."""
    value = VOLUME_VALUE_EXECUTOR.execute(make_volume_context(
        volume=0.0)).outputs["volume_value"]
    assert value == 0.0
    assert math.copysign(1.0, value) == 1.0


def test_hep7_03_negative_zero_sign_preserved():
    """Отрицательный ноль -0.0 -> -0.0, знак нуля СОХРАНЯЕТСЯ (ТЗ HE-P7
    §5; HE-P6 §4.2/§7.6.2: value < 0.0 ложно для -0.0 — passthrough
    сохраняет -0.0 побитово; НЕ нормализуется в +0.0). Валидирован
    штатным конструктором RuntimeEvent (float(-0.0) < 0.0 ложно)."""
    value = VOLUME_VALUE_EXECUTOR.execute(make_volume_context(
        volume=-0.0)).outputs["volume_value"]
    assert value == 0.0                       # числовое равенство
    assert math.copysign(1.0, value) == -1.0  # знак нуля: -0.0
    assert repr(value) == "-0.0"              # побитовая идентичность
    assert isinstance(value, float)


def test_hep7_04_subnormal_preserved():
    """Subnormal-объём 5e-324 (минимальный положительный double) ->
    5e-324 без преобразований (ТЗ HE-P7 §5; HE-P6 §4.4); также
    субнормальный 1e-310; значения конечны."""
    value = VOLUME_VALUE_EXECUTOR.execute(make_volume_context(
        volume=5e-324)).outputs["volume_value"]
    assert value == 5e-324
    assert math.isfinite(value) and value > 0.0
    sub = VOLUME_VALUE_EXECUTOR.execute(make_volume_context(
        volume=1e-310)).outputs["volume_value"]
    assert sub == 1e-310 and math.isfinite(sub)


def test_hep7_05_large_finite_preserved():
    """Большие конечные значения около 1e308 -> 1e308 и DBL_MAX
    сохраняются без переполнения/потери (ТЗ HE-P7 §5; HE-P6 §4.4):
    passthrough float(...) не производит арифметики."""
    dbl_max = 1.7976931348623157e308
    value_a = VOLUME_VALUE_EXECUTOR.execute(make_volume_context(
        volume=1e308)).outputs["volume_value"]
    assert value_a == 1e308 and math.isfinite(value_a)
    value_b = VOLUME_VALUE_EXECUTOR.execute(make_volume_context(
        volume=dbl_max)).outputs["volume_value"]
    assert value_b == dbl_max and math.isfinite(value_b)


def test_hep7_06_int_payload_float_result():
    """Целый payload volume=170 (допустим events.py:161-164) ->
    170.0 float (фиксация числовой модели float(...) — НЕ округление)."""
    value = VOLUME_VALUE_EXECUTOR.execute(make_volume_context(
        volume=170)).outputs["volume_value"]
    assert value == 170.0
    assert isinstance(value, float)


def test_hep7_07_big_int_documented_float_conversion():
    """Synthetic int 2**53 + 1 -> ОБЫЧНОЕ преобразование Python float
    (ТЗ HE-P7 §5): значение равно float(2**53 + 1) = 9007199254740992.0;
    округление принадлежит САМОМУ преобразованию float (документировано
    HE-P6 §4.3), блок округлений НЕ добавляет."""
    big = 2**53 + 1
    value = VOLUME_VALUE_EXECUTOR.execute(make_volume_context(
        volume=big)).outputs["volume_value"]
    assert value == float(big)
    assert value == 9007199254740992.0
    assert isinstance(value, float)
    # округление — свойство преобразования float (проверка документации):
    assert float(big) != big


def test_hep7_08_passthrough_identity_byte_exact():
    """Побитовая идентичность passthrough (ТЗ HE-P7 §5 «без
    дополнительных преобразований»): для набора валидированных входов
    (обычный/ноль/-0.0/subnormal/большой/целые) repr(выход) ==
    repr(float(вход)) — нет округлений, масштабирования, процентов,
    единиц измерения."""
    volumes = (1000.0, 0.0, -0.0, 5e-324, 1e308,
               1.7976931348623157e308, 170, 2**53 + 1, 12345.6789)
    for sequence, volume in enumerate(volumes, start=1):
        value = VOLUME_VALUE_EXECUTOR.execute(make_volume_context(
            volume=volume, sequence_number=sequence)) \
            .outputs["volume_value"]
        expected = float(volume)
        assert repr(value) == repr(expected), (volume, value, expected)
        assert math.isfinite(value)


def test_hep7_09_exactly_one_output_key_json_safe():
    """Ровно один output-ключ volume_value (ТЗ HE-P7 §7.1); значения
    float и JSON-safe (validate_json_value ядра) — включая -0.0 и
    subnormal (оба конечны)."""
    for volume in (1000.0, 0.0, -0.0, 5e-324, 1e308, 170, 2**53 + 1):
        result = VOLUME_VALUE_EXECUTOR.execute(make_volume_context(
            volume=volume))
        assert set(result.outputs.keys()) == {"volume_value"}
        value = result.outputs["volume_value"]
        assert isinstance(value, float)
        validate_json_value(dict(result.outputs),
                            f"hep7 test outputs ({volume!r})")


def test_hep7_10_guard_rejects_nonfinite_and_negative_defensive():
    """Минимальный guard ТЗ HE-P7 §5 (HE-P6 §7.6.2): нечисловая
    бесконечность и отрицательное значение -> BlockExecutionError.
    Ветка НЕДОСТИЖИМА через валидированный вход ядра (payload
    BAR_CLOSED валидируется дважды до исполнителя: bool/NaN/Inf/
    отрицательные отвергаются events.py:160-168 — test_hep7_11);
    тест документирует семантику обороны в глубину на синтетическом
    носителе payload (НЕ RuntimeEvent; event_type=BAR_CLOSED, чтобы
    пройти ТРЕБУЕМУЮ семантику отказа для посторонних событий).
    Guard использует value < 0.0 (НЕ value <= 0): нулевой объём и -0.0
    guard НЕ отвергает (test_hep7_02/03)."""
    for bad_volume in (float("inf"), float("-inf"), float("nan"), -5.0):
        fake = _FakeContext(_FakePayloadEvent(
            {"bar": {"open": 100.0, "high": 101.0, "low": 99.0,
                     "close": 100.5, "volume": bad_volume}}))
        with pytest.raises(BlockExecutionError) as excinfo:
            VOLUME_VALUE_EXECUTOR.execute(fake)
        assert "volume_value" in str(excinfo.value), bad_volume
    # нулевой объём guard проходит (не value <= 0):
    for zero_volume in (0.0, -0.0):
        fake = _FakeContext(_FakePayloadEvent(
            {"bar": {"open": 100.0, "high": 101.0, "low": 99.0,
                     "close": 100.5, "volume": zero_volume}}))
        value = VOLUME_VALUE_EXECUTOR.execute(fake) \
            .outputs["volume_value"]
        assert value == 0.0
        assert math.copysign(1.0, value) == math.copysign(1.0,
                                                          zero_volume)


def test_hep7_11_upstream_rejects_invalid_volume_types():
    """Bool/NaN/Inf/отрицательный/строковый объём отвергаются UPSTREAM
    штатным конструктором RuntimeEvent (events.py:160-168, InvalidEvent)
    — эти входы НЕ выдаются за достижимые входы исполнителя (ТЗ HE-P7
    §5); отрицательные числа отвергаются и ядром, и guard'ом
    (оборона в глубину, test_hep7_10)."""
    base = {"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.5}
    for bad_volume in (True, False, float("nan"), float("inf"),
                       float("-inf"), -1.0, "1000"):
        with pytest.raises(InvalidEvent) as excinfo:
            make_event(
                event_id="bar_bad_volume_0001",
                event_type=RuntimeEventType.BAR_CLOSED,
                instrument_id=INSTRUMENT_ID,
                event_time=_event_time(1),
                sequence_number=1,
                payload={"bar": {**base, "volume": bad_volume}},
                source="hep7_volume_value_test",
                execution_run_id=EXECUTION_RUN_ID,
                stream_epoch=1)
        assert ".volume" in str(excinfo.value), bad_volume


# === 2. КОНТРАКТ ИСПОЛНИТЕЛЯ (ТЗ HE-P7 §7.2) ==================================

def test_hep7_12_executor_identity_fields():
    """Идентичность исполнителя ровно по контракту ТЗ HE-P7 §4
    (HE-P6 §7.1-7.4); stateless без initial_state; make_initial_state()
    возвращает {}."""
    assert isinstance(VOLUME_VALUE_EXECUTOR, BlockExecutor)
    assert VOLUME_VALUE_EXECUTOR.block_id == "volume_value"
    assert VOLUME_VALUE_EXECUTOR.block_version == "1.0.0"
    assert VOLUME_VALUE_EXECUTOR.outputs == ("volume_value",)
    assert VOLUME_VALUE_EXECUTOR.param_names == ()
    assert VOLUME_VALUE_EXECUTOR.stateful is False
    assert VOLUME_VALUE_EXECUTOR.initial_state is None
    assert VOLUME_VALUE_EXECUTOR.make_initial_state() == {}
    assert "НЕ торговая логика" in VOLUME_VALUE_EXECUTOR.description


def test_hep7_13_executor_is_frozen_dataclass():
    """Исполнитель — НЕИЗМЕНЯЕМЫЙ frozen dataclass BlockExecutor
    (прямая конструкция, НЕ подкласс/контейнер/реестр): любая попытка
    записи -> FrozenInstanceError; значение после отказа не изменено."""
    assert type(VOLUME_VALUE_EXECUTOR) is BlockExecutor
    with pytest.raises(dataclasses.FrozenInstanceError):
        VOLUME_VALUE_EXECUTOR.block_id = "tampered"
    with pytest.raises(dataclasses.FrozenInstanceError):
        VOLUME_VALUE_EXECUTOR.outputs = ("rogue",)
    assert VOLUME_VALUE_EXECUTOR.block_id == "volume_value"
    assert VOLUME_VALUE_EXECUTOR.outputs == ("volume_value",)


def test_hep7_14_stateless_no_next_state():
    """Stateless-результат: next_state НЕ возвращается ни на одном
    вызове (stateless-состояние не существует, instance.py:663-668)."""
    for sequence, volume in enumerate((1000.0, 0.0, -0.0, 5e-324),
                                      start=1):
        result = VOLUME_VALUE_EXECUTOR.execute(make_volume_context(
            volume=volume, sequence_number=sequence))
        assert result.next_state is None
        assert result.outputs == {"volume_value": float(volume)}


def test_hep7_15_deterministic_repeated_execution():
    """Повторное вычисление ОДНОГО события даёт идентичный (побитово)
    результат; повторное использование того же context — идентичный
    результат (чистая функция без скрытого состояния)."""
    context = make_volume_context(volume=777.5)
    first = VOLUME_VALUE_EXECUTOR.execute(context)
    second = VOLUME_VALUE_EXECUTOR.execute(context)
    assert first.outputs == second.outputs
    assert repr(first.outputs["volume_value"]) == \
        repr(second.outputs["volume_value"])
    third = VOLUME_VALUE_EXECUTOR.execute(make_volume_context(
        volume=777.5))
    assert third.outputs == first.outputs


def test_hep7_16_stateless_across_events():
    """Stateless-поведение СКВОЗЬ события (ТЗ HE-P7 §7.2):
    последовательность разных баров — независимые корректные значения;
    «памяти» о прошлых событиях нет (после большого объёма нулевой
    объём даёт ровно 0.0, а не что-то «относительное»)."""
    sequences = (
        (1000.0, 1000.0),
        (2500.75, 2500.75),
        (0.0, 0.0),
        (-0.0, -0.0),
        (5e-324, 5e-324),
        (170, 170.0),
    )
    for sequence, (volume, expected) in enumerate(sequences, start=1):
        result = VOLUME_VALUE_EXECUTOR.execute(make_volume_context(
            volume=volume, sequence_number=sequence))
        assert result.next_state is None
        assert result.outputs == {"volume_value": expected}
        assert repr(result.outputs["volume_value"]) == \
            repr(float(expected))


def test_hep7_17_no_parameters_no_initial_state():
    """Параметров и начального состояния НЕТ (ТЗ HE-P7 §7.2):
    param_names=(), initial_state отсутствует, фабрика состояния
    возвращает {} (stateless-контракт blocks.py:102-104), context.params
    реального вызова пуст."""
    assert VOLUME_VALUE_EXECUTOR.param_names == ()
    assert VOLUME_VALUE_EXECUTOR.initial_state is None
    assert VOLUME_VALUE_EXECUTOR.make_initial_state() == {}
    context = make_volume_context(volume=1234.5)
    assert dict(context.params) == {}
    assert VOLUME_VALUE_EXECUTOR.execute(context).outputs == \
        {"volume_value": 1234.5}


def test_hep7_18_only_volume_field_used():
    """Исполнитель читает ТОЛЬКО volume (ТЗ HE-P7 §4): разные
    валидированные OHLC-геометрии при равном объёме дают ПОБИТОВО
    одинаковый выход; изменение объёма при прочих равных ИЗМЕНЯЕТ выход
    (доказательство, что volume действительно читается, а не игнорируется)."""
    same_volume = (90.0, 101.0, 89.5, 100.0), (10.0, 11.0, 9.0, 10.5)
    value_a = VOLUME_VALUE_EXECUTOR.execute(make_volume_context(
        open_price=same_volume[0][0], high=same_volume[0][1],
        low=same_volume[0][2], close_price=same_volume[0][3],
        volume=777.0)).outputs["volume_value"]
    value_b = VOLUME_VALUE_EXECUTOR.execute(make_volume_context(
        open_price=same_volume[1][0], high=same_volume[1][1],
        low=same_volume[1][2], close_price=same_volume[1][3],
        volume=777.0)).outputs["volume_value"]
    assert repr(value_a) == repr(value_b) == repr(777.0)
    small = VOLUME_VALUE_EXECUTOR.execute(make_volume_context(
        volume=777.5)).outputs["volume_value"]
    assert small == 777.5 and small != value_a


# === 3. ОТКАЗ ДЛЯ ПОСТОРОННИХ СОБЫТИЙ (ТЗ HE-P7 §6) ============================

def test_hep7_19_non_bar_closed_rejected_direct():
    """Постороннее событие НЕ интерпретируется под свечу (ТЗ HE-P7 §6):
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
            block_instance=_VOLUME_VALUE_BLOCK_INSTANCE,
            role=BlockRole.ENTRY_FILTER, params={},
            event=event, state={})
        with pytest.raises(BlockExecutionError) as excinfo:
            VOLUME_VALUE_EXECUTOR.execute(context)
        assert "volume_value" in str(excinfo.value)
        assert event_type.value in str(excinfo.value)


def test_hep7_20_non_bar_closed_rejected_at_runtime_core():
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
    assert "volume_value" in str(excinfo.value)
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
                         "close": 100.5, "volume": 1000.0}},
        source="hep7_volume_value_test",
        execution_run_id=EXECUTION_RUN_ID,
        stream_epoch=1)
    result = instance.process_event(bar_event)
    assert result.block_outputs[VOLUME_VALUE_INSTANCE_ID] == \
        {"volume_value": 1000.0}
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE


# === 4. РЕГИСТРАЦИЯ (ТЗ HE-P7 §7.3) ===========================================

def test_hep7_21_correct_spec_and_executor_registered():
    """Корректная H.2 запись (HE-P6 §7.10, 16 ключей) + корректный
    executor регистрируются через публичные API: BlockRegistry.register
    + register_production_executors; require() возвращает ИМЕННО
    переданный экземпляр; запись фиксирует контракт ТЗ HE-P7 §4."""
    spec_registry, executive_registry = _volume_value_owner_registries()
    registration = spec_registry.get("volume_value", "1.0.0")
    assert registration is not None
    assert registration.status.value == "IMPLEMENTED"
    assert registration.fixture is False
    assert registration.stateful is False
    assert tuple(registration.outputs) == ("volume_value",)
    assert registration.implementation_ref == IMPLEMENTATION_REF
    assert executive_registry.count() == 1
    assert executive_registry.require("volume_value", "1.0.0") \
        is VOLUME_VALUE_EXECUTOR
    assert executive_registry.registered_keys() == \
        (("volume_value", "1.0.0"),)


def test_hep7_22_implementation_ref_resolves_to_real_instance():
    """implementation_ref записи соответствует РЕАЛЬНОМУ модулю и
    экземпляру: файл существует, модуль импортируется, атрибут — ТОТ ЖЕ
    объект VOLUME_VALUE_EXECUTOR (формат "<путь>::<ИМЯ_ЭКЗЕМПЛЯРА>")."""
    entry = volume_value_spec_entry()
    assert entry["implementation_ref"] == IMPLEMENTATION_REF
    path_part, separator, attribute = IMPLEMENTATION_REF.partition("::")
    assert separator == "::" and attribute == "VOLUME_VALUE_EXECUTOR"
    import historical_engine.production_blocks as package
    package_dir = os.path.dirname(os.path.abspath(package.__file__))
    assert os.path.isfile(os.path.join(package_dir, "volume_value.py"))
    module_name = path_part.replace("/", ".")[:-len(".py")]
    module = importlib.import_module(module_name)
    resolved = getattr(module, attribute)
    assert resolved is VOLUME_VALUE_EXECUTOR
    assert isinstance(resolved, BlockExecutor)


def test_hep7_23_unknown_block_id_rejected():
    """Неизвестный block_id (записи в реестре спецификаций нет):
    UnsupportedBlock (blocks.py:150-157); реестр исполнителей пуст."""
    phantom = dataclasses.replace(VOLUME_VALUE_EXECUTOR,
                                  block_id="phantom_volume")
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(volume_value_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(UnsupportedBlock):
        register_production_executors(
            (phantom,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


def test_hep7_24_version_mismatch_rejected():
    """Несовпадение block_version (пары (block_id, version) нет в
    реестре): UnsupportedBlock — «нечёткого» сопоставления версий не
    существует (blocks.py:150-157; каталог HE-P1 §3 п.3)."""
    other_version = dataclasses.replace(VOLUME_VALUE_EXECUTOR,
                                        block_version="1.1.0")
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(volume_value_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(UnsupportedBlock):
        register_production_executors(
            (other_version,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


def test_hep7_25_specified_status_rejected():
    """Статус SPECIFIED записи: исполнение запрещено — UnsupportedBlock
    (blocks.py:158-163; ограничение H.2 SPECIFIED ONLY сохраняется)."""
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(volume_value_spec_entry(
        status="SPECIFIED", implementation_ref=None))
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(UnsupportedBlock) as excinfo:
        register_production_executors(
            (VOLUME_VALUE_EXECUTOR,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert "SPECIFIED" in str(excinfo.value)
    assert executive_registry.count() == 0


def test_hep7_26_fixture_true_rejected_in_working_registry():
    """fixture=true не проходит в рабочий реестр (allow_fixtures=False):
    RegistryError (registry.py:50-54); сочетание SPECIFIED+fixture
    запрещено моделью H.2 (model.py:338-341)."""
    working_registry = BlockRegistry(allow_fixtures=False)
    with pytest.raises(RegistryError):
        working_registry.register(volume_value_spec_entry(
            status="REGISTERED", fixture=True, implementation_ref=None))
    with pytest.raises(RegistryError):
        working_registry.register(volume_value_spec_entry(
            status="SPECIFIED", fixture=True, implementation_ref=None))
    assert working_registry.get("volume_value", "1.0.0") is None


def test_hep7_27_repeated_registration_rejected():
    """Повторная регистрация того же (block_id, block_version): отказ
    ядра ExecutiveBlockRegistrationError (blocks.py:190-195); счётчик
    и состав не меняются, «тихой» замены не существует."""
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(volume_value_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    register_production_executors(
        (VOLUME_VALUE_EXECUTOR,),
        executive_registry=executive_registry,
        specification_registry=spec_registry)
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (VOLUME_VALUE_EXECUTOR,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 1
    assert executive_registry.require("volume_value", "1.0.0") \
        is VOLUME_VALUE_EXECUTOR


def test_hep7_28_wrong_outputs_rejected_at_registration():
    """Неправильный (лишний) output исполнителя отклоняется ЯДРОМ при
    регистрации: ExecutiveBlockRegistrationError (blocks.py:176-182)."""
    rogue = dataclasses.replace(
        VOLUME_VALUE_EXECUTOR,
        outputs=("volume_value", "undeclared_output"))
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(volume_value_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (rogue,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


def test_hep7_29_stateful_mismatch_rejected():
    """stateful-вариант против stateless-спецификации: отказ ядра
    ExecutiveBlockRegistrationError (blocks.py:170-175)."""
    mismatched = dataclasses.replace(VOLUME_VALUE_EXECUTOR, stateful=True)
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(volume_value_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (mismatched,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


def test_hep7_30_extra_param_names_rejected():
    """Лишние param_names против param_specs=() спецификации: отказ ядра
    ExecutiveBlockRegistrationError (blocks.py:183-189)."""
    rogue = dataclasses.replace(VOLUME_VALUE_EXECUTOR,
                                param_names=("rogue_threshold",))
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(volume_value_spec_entry())
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (rogue,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


def test_hep7_31_registered_without_implementation_ref_rejected():
    """REGISTERED без fixture и без implementation_ref не получает
    исполнительной реализации: UnsupportedBlock (blocks.py:164-169) —
    реализация «не подтверждена»."""
    spec_registry = BlockRegistry(allow_fixtures=False)
    spec_registry.register(volume_value_spec_entry(
        status="REGISTERED", implementation_ref=None))
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(UnsupportedBlock):
        register_production_executors(
            (VOLUME_VALUE_EXECUTOR,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 0


def test_hep7_32_incorrect_implementation_ref_detected():
    """НЕВЕРНЫЙ implementation_ref (указывает на ЧУЖОЙ модуль/атрибут)
    НЕ разрешается в VOLUME_VALUE_EXECUTOR — та же процедура резолюции,
    что в позитивном тесте, обнаруживает несоответствие.
    ГРАНИЦА (зафиксирована честно, ТЗ HE-P7 §7.3): содержимое
    implementation_ref ядром при регистрации НЕ сверяется
    (model.py:312-315 — только строка ≤ 256; blocks.py:130-198 —
    статус/outputs/params/stateful); обнаружение неверной ссылки —
    процедурой резолюции владельца (прецедент test_hep5_20/30)."""
    wrong_ref = ("historical_engine/production_blocks/candle_body.py::"
                 "CANDLE_BODY_EXECUTOR")
    wrong_entry = volume_value_spec_entry(implementation_ref=wrong_ref)
    assert wrong_entry["implementation_ref"] != IMPLEMENTATION_REF
    path_part, separator, attribute = wrong_ref.partition("::")
    assert separator == "::" and attribute != "VOLUME_VALUE_EXECUTOR"
    module_name = path_part.replace("/", ".")[:-len(".py")]
    module = importlib.import_module(module_name)
    resolved = getattr(module, attribute)
    # резолюция указывает на ЧУЖОГО executor'а — несоответствие обнаружено
    assert resolved is not VOLUME_VALUE_EXECUTOR
    assert resolved is CANDLE_BODY_EXECUTOR
    assert resolved is not BAR_RANGE_EXECUTOR


# === 5. RUNTIME-ЯДРО: НЕГАТИВНЫЕ ВЕТКИ И ТРАНЗАКЦИОННОСТЬ (ТЗ HE-P7 §7.4) ======

def test_hep7_33_wrong_outputs_rejected_at_runtime_core():
    """Исполнитель с совпадающими заявленными outputs, но лишним ключом в
    фактическом результате: отказ ЯДРА на событии (BlockExecutionError,
    instance.py:630-641), состояние не меняется."""
    rogue = dataclasses.replace(VOLUME_VALUE_EXECUTOR,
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
            source="hep7_volume_value_test",
            execution_run_id=EXECUTION_RUN_ID,
            stream_epoch=1))
    assert "rogue_output" in str(excinfo.value) or "outputs" in \
        str(excinfo.value)
    assert instance.state_version == version_before
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE


def test_hep7_34_stateless_next_state_rejected_at_core():
    """stateless-исполнитель, вернувший next_state: отказ ЯДРА
    (BlockExecutionError, instance.py:663-668); регистрация такой
    реализации НЕВОЗМОЖНА отдельно (stateful mismatch), здесь
    проверяется именно runtime-ветка."""
    variant = dataclasses.replace(VOLUME_VALUE_EXECUTOR,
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
                             "close": 100.5, "volume": 1000.0}},
            source="hep7_volume_value_test",
            execution_run_id=EXECUTION_RUN_ID,
            stream_epoch=1))
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE


def test_hep7_35_executor_exception_transactional_refusal():
    """Исключение исполнителя -> штатный отказ ядра БЕЗ частичного
    изменения состояния (ТЗ HE-P7 §7.4): state_version/статус не
    меняются; повторная доставка ТОГО ЖЕ event_id возможна (дубликат-
    гвард не blacklist'ит несостоявшуюся доставку — событие не было
    закоммичено)."""
    broken = dataclasses.replace(VOLUME_VALUE_EXECUTOR,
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
        source="hep7_volume_value_test",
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


# === 6. RUNTIME-ИНТЕГРАЦИЯ (ТЗ HE-P7 §7.4) =====================================

def test_hep7_36_runtime_instance_block_outputs_visible(source):
    """Реальный RuntimeInstance (публичный путь H.5/H.3) + BAR_CLOSED:
    результат volume_value появляется в
    EventProcessingResult.block_outputs по instance_id (ТЗ HE-P7 §7.4);
    state_version монотонна; статус ACTIVE; значение совпадает с прямой
    функцией. Контуры fixture-блоков исполняются штатно рядом
    (block_outputs содержит их instance_id). ГРАНИЦА (честно, ТЗ HE-P7):
    HE-4 НЕ собирает сырое значение volume_value автоматически —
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
        payload={"bar": {"open": 100.0, "high": 101.0, "low": 99.0,
                         "close": 100.5, "volume": 1000.0}},
        source="hep7_volume_value_test",
        execution_run_id=EXECUTION_RUN_ID,
        stream_epoch=1)
    result_first = instance.process_event(event_first)
    assert isinstance(result_first, EventProcessingResult)
    assert result_first.kind == "event"
    assert result_first.block_outputs[VOLUME_VALUE_INSTANCE_ID] == \
        {"volume_value": 1000.0}
    assert VOLUME_VALUE_INSTANCE_ID in result_first.block_outputs
    assert set(result_first.block_outputs.keys()) == \
        {"const_value", "counter", "price_delta", VOLUME_VALUE_INSTANCE_ID}
    assert result_first.state_version_after == 2
    event_second = make_event(
        event_id="bar_rt_0002",
        event_type=RuntimeEventType.BAR_CLOSED,
        instrument_id=INSTRUMENT_ID,
        event_time=_event_time(2),
        sequence_number=2,
        payload={"bar": {"open": 105.0, "high": 106.0, "low": 96.0,
                         "close": 96.5, "volume": 2500.75}},
        source="hep7_volume_value_test",
        execution_run_id=EXECUTION_RUN_ID,
        stream_epoch=1)
    result_second = instance.process_event(event_second)
    assert result_second.block_outputs[VOLUME_VALUE_INSTANCE_ID] == \
        {"volume_value": 2500.75}
    assert result_second.state_version_after == 3
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE


def test_hep7_37_negative_zero_end_to_end_runtime():
    """-0.0 СОХРАНЯЕТСЯ сквозь РЕАЛЬНЫЙ RuntimeInstance (ТЗ HE-P7 §5,
    HE-P6 §7.11 п.2): block_outputs содержит ровно -0.0 (copysign -1.0,
    repr '-0.0') — ядро не нормализует знак нуля (jsonable_copy
    сохраняет скаляры as-is)."""
    instance = _make_active_instance()
    event = make_event(
        event_id="bar_negzero_0001",
        event_type=RuntimeEventType.BAR_CLOSED,
        instrument_id=INSTRUMENT_ID,
        event_time=_event_time(1),
        sequence_number=1,
        payload={"bar": {"open": 100.0, "high": 101.0, "low": 99.0,
                         "close": 100.5, "volume": -0.0}},
        source="hep7_volume_value_test",
        execution_run_id=EXECUTION_RUN_ID,
        stream_epoch=1)
    result = instance.process_event(event)
    value = result.block_outputs[VOLUME_VALUE_INSTANCE_ID]["volume_value"]
    assert value == 0.0
    assert math.copysign(1.0, value) == -1.0
    assert repr(value) == "-0.0"
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE


# === 7. ПАРАМЕТРЫ И ПРОФИЛЬ (ТЗ HE-P7 §7.4; прецедент test_hep5_35/36) =========

def test_hep7_38_empty_param_contract_passes_profile():
    """param_names=(): блок volume_value НЕ требует параметров — в профиле
    принятого контура нет ни одной привязки volume_value_r1.*, полная
    валидация H.2 (validate_profile) проходит, паспорт строится, а
    executor параметров не получает (context.params == {}). ГРАНИЦА:
    пустой профиль параметров в H.2 физически невозможен
    (parameter_profiles/model.py:217), поэтому носителем объявленных
    параметров служит принятый fixture-контур (новые параметры не
    изобретаются)."""
    spec_registry = _fixture_plus_volume_value_spec_registry()
    definition = DefinitionDocument.from_mapping(
        _runtime_definition_mapping())
    profile_mapping = make_profile_mapping()
    volume_value_keys = [name for name in profile_mapping["params"]
                         if name.startswith(f"{VOLUME_VALUE_INSTANCE_ID}.")]
    assert volume_value_keys == []
    validated = validate_profile(
        ParameterProfile.from_mapping(profile_mapping), definition,
        spec_registry)
    assert validated.profile is not None
    passport = build_passport(definition, spec_registry)
    assert passport is not None
    context = make_volume_context(volume=1000.0)
    assert dict(context.params) == {}
    assert VOLUME_VALUE_EXECUTOR.execute(context).outputs == \
        {"volume_value": 1000.0}


def test_hep7_39_undeclared_param_rejected_by_profile():
    """Параметр профиля для экземпляра volume_value НЕ объявлен блоком
    (param_specs=()): отказ H.2 валидации профиля ProfileError
    (validate.py:87-91 — привязка на необъявленный параметр)."""
    spec_registry = _fixture_plus_volume_value_spec_registry()
    definition = DefinitionDocument.from_mapping(
        _runtime_definition_mapping())
    profile_mapping = make_profile_mapping()
    rogue_param = f"{VOLUME_VALUE_INSTANCE_ID}.rogue_threshold"
    profile_mapping["params"][rogue_param] = 1.0
    profile_mapping["param_spec_bindings"].append({
        "param_name": rogue_param,
        "source": {"kind": "block_instance",
                   "instance_id": VOLUME_VALUE_INSTANCE_ID}})
    with pytest.raises(ProfileError):
        validate_profile(
            ParameterProfile.from_mapping(profile_mapping),
            definition, spec_registry)


# === 8. СКВОЗНОЙ КОНТУР HE-3 (ТЗ HE-P7 §7.4; прецедент test_hep5_37/38) ========

def test_hep7_40_full_he3_smoke_with_owner_registries(source, data_dir):
    """Сквозной smoke-тест через HE-3 с владельческими реестрами
    (ТЗ HE-P7 §7.4): VirtualRunConfig со своими
    specification_registry/executive_registry (fixture-каталог принятого
    контура + production-запись volume_value), definition — принятый
    fixture-контур + блок-экземпляр volume_value БЕЗ новых условий/
    порогов. DELIVERED 8/8 ДОКАЗЫВАЕТ исполнение volume_value на каждом
    событии: отказ любого блока отклонил бы событие целиком (fail-closed
    instance.py:621-629), и DELIVERED был бы невозможен. Инварианты
    режима: исполнение выключено, ноль ордеров/fills, только
    order_not_created/EXECUTION_NOT_PERMITTED, аудит RECONCILED.
    Сырое значение в журналы HE-3 НЕ попадает (граница HE-P2 §8.4) —
    наблюдаемая видимость block_outputs проверена на RuntimeInstance
    (test_hep7_36)."""
    assert isinstance(source, HistoricalDataSource)
    dataset = build_real_dataset(source, data_dir, figis=(FIGI_A,), rows=8)
    spec_registry = _fixture_plus_volume_value_spec_registry()
    executive_registry = ExecutiveBlockRegistry()
    register_production_executors(
        tuple(RUNTIME_TEST_EXECUTORS) + (VOLUME_VALUE_EXECUTOR,),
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


def test_hep7_41_two_full_runs_identical_digests(source, data_dir):
    """Детерминизм (прецедент HE-P3 test_hep3_31, HE-P5
    test_hep5_38, HE-3 T10): два полных прогона одного набора на свежих
    сборках — идентичные digests decision-журнала и всех слой-журналов."""
    assert isinstance(source, HistoricalDataSource)
    dataset = build_real_dataset(source, data_dir, figis=(FIGI_A,), rows=8)
    spec_registry = _fixture_plus_volume_value_spec_registry()
    executive_registry = ExecutiveBlockRegistry()
    register_production_executors(
        tuple(RUNTIME_TEST_EXECUTORS) + (VOLUME_VALUE_EXECUTOR,),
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


# === 9. AST-ГРАНИЦЫ МОДУЛЯ (ТЗ HE-P7 §7.5; прецедент test_hep5_39) =============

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


def _volume_value_module_source():
    """Исходник реализованного модуля (только чтение)."""
    import historical_engine.production_blocks.volume_value \
        as volume_value_module
    with open(volume_value_module.__file__, "r", encoding="utf-8") as handle:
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


def test_hep7_42_ast_boundaries_of_volume_value_module():
    """AST: импорты исполнителя ограничены {math, strategy_runtime}
    (корень strategy_runtime.events — тот же корень strategy_runtime);
    НЕТ классов, НЕТ запрещённых вызовов (ФС/время/случайность/сеть/
    окружение/динамический код); переменные уровня модуля — только
    __all__ и неизменяемый экземпляр VOLUME_VALUE_EXECUTOR (frozen
    dataclass, без глобального изменяемого состояния); единственная
    функция — _volume_value_execute (ТЗ HE-P7 §7.5)."""
    tree = ast.parse(_volume_value_module_source())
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
        {"__all__", "VOLUME_VALUE_EXECUTOR"}
    function_names = {node.name for node in tree.body
                      if isinstance(node, ast.FunctionDef)}
    assert function_names == {"_volume_value_execute"}
    for node in ast.walk(tree):
        assert not isinstance(node, ast.ClassDef), \
            "исполнитель не вводит классов (экземпляр frozen dataclass)"
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name):
                assert func.id not in _FORBIDDEN_CALL_NAMES
            if isinstance(func, ast.Attribute):
                assert func.attr not in _FORBIDDEN_ATTRIBUTE_CALLS
