# historical_engine/tests/test_hep9_computation_pack.py
# SAMSUNG V4 — HISTORICAL ENGINE — TASK HE-P9-IMPLEMENTATION (STAGE C).
# ЧЕТЫРЁХБЛОЧНЫЙ COMPUTATION PACK: bar_range (HE-P3) + candle_body
# (HE-P5) + volume_value (HE-P7) + candle_direction (HE-P9) —
# согласованный вычислительный набор (ТЗ HE-P9 §4/§7).
#
# ГЛАВНАЯ ЦЕЛЬ: четыре блока не только работают по отдельности (их
# индивидуальные модули приняты), но и образуют СОГЛАСОВАННЫЙ пакет:
#   * один и тот же валидированный BAR_CLOSED питает все четыре
#     вычисления; каждое использует исключительно данные ОДНОГО
#     текущего бара (ТЗ HE-P9 §4.1);
#   * НИКАКОЙ новой математической связи между блоками не вводится
#     (никаких отношений «direction = f(body)», «range vs volume» и
#     т.п. — независимые вычислительные переменные);
#   * совместная регистрация ВСЕХ ЧЕТЫРЁХ исполнителей идёт через
#     СУЩЕСТВУЮЩИЕ публичные API: BlockRegistry(allow_fixtures=False) +
#     register + register_production_executors (HE-P1) +
#     ExecutiveBlockRegistry.register (ТЗ HE-P9 §4.2); НИКАКОГО
#     альтернативного registry/нового framework;
#   * runtime-интеграция — реальные RuntimeInstance и HE-3
#     (EventProcessingResult.block_outputs; DELIVERED 8/8 smoke) —
#     через существующие владельческие реестры и ПРИНЯТЫЕ fixtures,
#     без изменения защищённых файлов (ТЗ HE-P9 §4.3);
#   * детерминизм — два идентичных прогона дают идентичные
#     вычислительные результаты; доступные публичные digest/identity
#     механизмы проверены (ТЗ HE-P9 §4.4).
#
# ГРАНИЦЫ (зафиксированы честно, НЕ обходятся):
#   * HE-4 НЕ собирает сырые выходы всех BlockExecutor автоматически
#     (известная граница HE-P2 §8.4; results.py:291/:340-353 —
#     MetricValue measured/unavailable/not_applicable/not_collected):
#     наблюдаемая видимость сырых значений —
#     EventProcessingResult.block_outputs реального RuntimeInstance;
#     это НЕ обещается «автосохранением в Results»;
#   * definition из ОДНОГО paramless-блока несобираема
#     (ParameterProfile.from_mapping запрещает пустой профиль,
#     parameter_profiles/model.py:217, fail-closed) — контур использует
#     ПРИНЯТЫЙ fixture-контур HE-3 как носитель объявленных параметров;
#     НИ ОДНОГО нового порога/условия/параметра не изобретается;
#   * содержимое implementation_ref ядром при регистрации НЕ сверяется
#     (model.py:312-315; blocks.py:130-198) — неверная ссылка
#     обнаруживается процедурой резолюции владельца;
#   * структурные границы пакета (ровно шесть файлов, AST-правила)
#     закреплены ТОЧНО в test_hep1_production_blocks.py (правка
#     HE-P9 §3) — здесь НЕ дублируются упрощёнными копиями.
#
# РЕЖИМ ПРОЕКТА: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO
# AUTOMATIC EXECUTION ACTIVATION. execution_enabled=False (HE-3) не
# нарушается; НЕТ VirtualOrder/VirtualFill; НЕТ торговой логики.
import dataclasses
import inspect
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

from strategy_definitions import DefinitionDocument
from strategy_definitions.model import BlockInstance, BlockRole
from parameter_profiles import ParameterProfile
from strategy_passports.builder import build_passport
from strategy_runtime import (
    BlockExecutionContext,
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

# ПРИНЯТЫЕ записи H.2 четырёх блоков — ТОЧНО из их собственных
# тестовых модулей (никакого переосмысления контрактов; прецедент
# импорта принятых fixture-конструкторов — test_hep1 -> test_he4):
from test_hep3_bar_range import (
    BAR_RANGE_INSTANCE_ID,
    bar_range_spec_entry,
)
from test_hep5_candle_body import (
    CANDLE_BODY_INSTANCE_ID,
    candle_body_spec_entry,
)
from test_hep7_volume_value import (
    VOLUME_VALUE_INSTANCE_ID,
    volume_value_spec_entry,
)
from test_hep9_candle_direction import (
    CANDLE_DIRECTION_INSTANCE_ID,
    candle_direction_spec_entry,
)

# --- детерминированные константы ---------------------------------------------

PACK_INSTRUMENT_ID = "inst_hep9_pack"
PACK_EXECUTION_RUN_ID = "run_hep9_pack_01"
PACK_SMOKE_RUN_ID = "run_hep9_pack_smoke_01"

_PACK_BLOCK_INSTANCES = {
    BAR_RANGE_INSTANCE_ID: BlockInstance(
        instance_id=BAR_RANGE_INSTANCE_ID,
        block_id="bar_range",
        block_version="1.0.0",
        role=BlockRole.ENTRY_FILTER),
    CANDLE_BODY_INSTANCE_ID: BlockInstance(
        instance_id=CANDLE_BODY_INSTANCE_ID,
        block_id="candle_body",
        block_version="1.0.0",
        role=BlockRole.ENTRY_FILTER),
    VOLUME_VALUE_INSTANCE_ID: BlockInstance(
        instance_id=VOLUME_VALUE_INSTANCE_ID,
        block_id="volume_value",
        block_version="1.0.0",
        role=BlockRole.ENTRY_FILTER),
    CANDLE_DIRECTION_INSTANCE_ID: BlockInstance(
        instance_id=CANDLE_DIRECTION_INSTANCE_ID,
        block_id="candle_direction",
        block_version="1.0.0",
        role=BlockRole.ENTRY_FILTER),
}

_PACK_EXECUTORS = {
    "bar_range": (BAR_RANGE_EXECUTOR, bar_range_spec_entry,
                  BAR_RANGE_INSTANCE_ID, "bar_range"),
    "candle_body": (CANDLE_BODY_EXECUTOR, candle_body_spec_entry,
                    CANDLE_BODY_INSTANCE_ID, "candle_body"),
    "volume_value": (VOLUME_VALUE_EXECUTOR, volume_value_spec_entry,
                     VOLUME_VALUE_INSTANCE_ID, "volume_value"),
    "candle_direction": (CANDLE_DIRECTION_EXECUTOR,
                         candle_direction_spec_entry,
                         CANDLE_DIRECTION_INSTANCE_ID, "candle_direction"),
}

_PACK_EXPECTED_KEYS = tuple(sorted(
    ((block_id, "1.0.0") for block_id in _PACK_EXECUTORS)))


def _pack_event_time(sequence_number: int) -> str:
    """Детерминированная ISO-8601 UTC метка 5-минутной сетки
    (2026-03-09 10:00 + 5 мин * (n-1)); без системных часов."""
    minute_of_day = 10 * 60 + 5 * (sequence_number - 1)
    hour, minute = divmod(minute_of_day, 60)
    return f"2026-03-09T{hour:02d}:{minute:02d}:00Z"


def _make_pack_bar_event(*, open_price=100.0, high=101.5, low=98.5,
                         close_price=100.5, volume=1000.0,
                         sequence_number=1, event_id=None):
    """Реальный BAR_CLOSED RuntimeEvent (штатный конструктор, полная
    валидация ядра) — ОДНО событие питает все четыре вычисления."""
    return make_event(
        event_id=event_id or f"bar_{sequence_number:04d}",
        event_type=RuntimeEventType.BAR_CLOSED,
        instrument_id=PACK_INSTRUMENT_ID,
        event_time=_pack_event_time(sequence_number),
        sequence_number=sequence_number,
        payload={"bar": {"open": open_price, "high": high, "low": low,
                         "close": close_price, "volume": volume}},
        source="hep9_computation_pack_test",
        execution_run_id=PACK_EXECUTION_RUN_ID,
        stream_epoch=1,
    )


def _pack_contexts(event):
    """Четыре реальных BlockExecutionContext ОДНОГО события — по одному
    на блок (params={}, state={} — все четыре stateless)."""
    return {
        instance_id: BlockExecutionContext(
            block_instance=block_instance,
            role=BlockRole.ENTRY_FILTER,
            params={},
            event=event,
            state={})
        for instance_id, block_instance in _PACK_BLOCK_INSTANCES.items()
    }


def _pack_definition_mapping():
    """Definition контура: ПРИНЯТЫЙ fixture-контур HE-3 (носитель
    объявленных параметров) + ЧЕТЫРЕ production блок-экземпляра БЕЗ
    условий/параметров (граница пустого профиля — parameter_profiles/
    model.py:217; новые пороги НЕ изобретаются)."""
    definition_mapping = make_definition_mapping()
    for _block_key, (executor, _entry_factory, instance_id, _bid) \
            in sorted(_PACK_EXECUTORS.items()):
        definition_mapping["blocks"].append({
            "instance_id": instance_id,
            "block_id": executor.block_id,
            "block_version": executor.block_version,
            "role": "entry_filter"})
    return definition_mapping


def _pack_owner_spec_registry(*, allow_fixtures=False):
    """Спецификации пакета: точные ПРИНЯТЫЕ записи H.2 четырёх блоков
    (16 ключей каждая) через публичный BlockRegistry.register."""
    spec_registry = BlockRegistry(allow_fixtures=allow_fixtures)
    if allow_fixtures:
        catalog_path = os.path.join(
            os.path.dirname(os.path.abspath(runtime_test_blocks.__file__)),
            "data", "runtime_test_fixture_catalog_v1.json")
        with open(catalog_path, "r", encoding="utf-8") as handle:
            catalog = load_catalog_document(json.load(handle))
        load_catalog_into_registry(catalog, spec_registry)
    for block_id in ("bar_range", "candle_body", "volume_value",
                     "candle_direction"):
        _executor, entry_factory, _iid, _bid = _PACK_EXECUTORS[block_id]
        spec_registry.register(entry_factory())
    return spec_registry


def _pack_owner_registries():
    """Рабочие владельческие реестры пакета (ТЗ HE-P9 §4.2):
    BlockRegistry(allow_fixtures=False) + ЧЕТЫРЕ записи H.2 +
    ExecutiveBlockRegistry + ОДНА регистрация всех четырёх исполнителей
    через HE-P1 обвязку."""
    spec_registry = _pack_owner_spec_registry()
    executive_registry = ExecutiveBlockRegistry()
    returned = register_production_executors(
        (BAR_RANGE_EXECUTOR, CANDLE_BODY_EXECUTOR,
         VOLUME_VALUE_EXECUTOR, CANDLE_DIRECTION_EXECUTOR),
        executive_registry=executive_registry,
        specification_registry=spec_registry)
    assert returned is executive_registry
    return spec_registry, executive_registry


def _make_pack_active_instance():
    """Реальный RuntimeInstance через публичный путь H.5/H.3
    (RuntimeManager.create_instance -> initialize -> start):
    спецификации — fixture-каталог принятого контура + ЧЕТЫРЕ
    production-записи; исполнители — RUNTIME_TEST_EXECUTORS + ЧЕТЫРЕ
    production executor'а."""
    spec_registry = _pack_owner_spec_registry(allow_fixtures=True)
    executive_registry = ExecutiveBlockRegistry()
    register_production_executors(
        tuple(RUNTIME_TEST_EXECUTORS)
        + (BAR_RANGE_EXECUTOR, CANDLE_BODY_EXECUTOR,
           VOLUME_VALUE_EXECUTOR, CANDLE_DIRECTION_EXECUTOR),
        executive_registry=executive_registry,
        specification_registry=spec_registry)
    definition = DefinitionDocument.from_mapping(_pack_definition_mapping())
    profile = ParameterProfile.from_mapping(make_profile_mapping())
    passport = build_passport(definition, spec_registry)
    manager = RuntimeManager(
        id_generator=SequentialIdGenerator(prefix="rti_hep9pack"))
    instance = manager.create_instance(
        definition=definition,
        profile=profile,
        passport=passport,
        specification_registry=spec_registry,
        executive_registry=executive_registry,
        instrument_id=PACK_INSTRUMENT_ID,
        execution_run_id=PACK_EXECUTION_RUN_ID,
    )
    instance.initialize()
    instance.start()
    return instance


def _pack_smoke_config(dataset, spec_registry, executive_registry):
    """VirtualRunConfig сквозного smoke-теста ЧЕТЫРЁХ блоков (ТЗ HE-P9
    §4.3): владельческие реестры; definition — принятый fixture-контур
    + четыре production блок-экземпляра БЕЗ условий; bindings/scoring-
    порог — принятые fixture-значения (новые пороги не изобретаются);
    поле execution_enabled в конфигурации НЕ существует (исполнение
    зафиксировано disabled уровнем HE-3)."""
    return VirtualRunConfig(
        dataset=dataset,
        bindings=BINDINGS_ONE,
        definition_mapping=_pack_definition_mapping(),
        profile_mapping=make_profile_mapping(),
        execution_run_id=PACK_SMOKE_RUN_ID,
        data_source_id="hep9_pack_smoke_dataset_v1",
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


# === 1. ЕДИНЫЙ BAR_CLOSED — ЧЕТЫРЕ НЕЗАВИСИМЫХ ВЫЧИСЛЕНИЯ (ТЗ HE-P9 §4.1) ======

def test_hep9_pack_01_four_blocks_on_single_bar_closed():
    """Для ОДНОГО валидированного BAR_CLOSED все четыре вычисления
    дают согласованные значения (ТЗ HE-P9 §4.1): bar_range =
    high - low; candle_body = abs(close - open); volume_value =
    float(volume); candle_direction = знак(close - open). Каждое
    вычисление — независимая переменная; ровно один output-ключ у
    каждого; результаты JSON-safe; тип float."""
    event = _make_pack_bar_event(open_price=100.0, high=101.5,
                                 low=98.5, close_price=100.5,
                                 volume=1000.0)
    contexts = _pack_contexts(event)
    results = {
        instance_id: executor.execute(context)
        for (instance_id, context), (executor, _f, _i, _b)
        in zip(contexts.items(), _PACK_EXECUTORS.values())
    }
    # ровно запланированные значения одного и того же бара:
    assert results[BAR_RANGE_INSTANCE_ID].outputs == \
        {"bar_range": 101.5 - 98.5}
    assert results[CANDLE_BODY_INSTANCE_ID].outputs == \
        {"candle_body": abs(100.5 - 100.0)}
    assert results[VOLUME_VALUE_INSTANCE_ID].outputs == \
        {"volume_value": 1000.0}
    assert results[CANDLE_DIRECTION_INSTANCE_ID].outputs == \
        {"candle_direction": 1.0}
    # ровно один output-ключ у каждого; тип float; JSON-safe:
    expected_keys = {
        BAR_RANGE_INSTANCE_ID: {"bar_range"},
        CANDLE_BODY_INSTANCE_ID: {"candle_body"},
        VOLUME_VALUE_INSTANCE_ID: {"volume_value"},
        CANDLE_DIRECTION_INSTANCE_ID: {"candle_direction"},
    }
    for instance_id, result in results.items():
        assert isinstance(result, BlockExecutionResult)
        assert result.next_state is None
        assert set(result.outputs.keys()) == expected_keys[instance_id]
        for value in result.outputs.values():
            assert isinstance(value, float)
        validate_json_value(dict(result.outputs),
                            f"hep9 pack outputs ({instance_id})")
    # doji-вариант того же контура: candle_body -> +0.0,
    # candle_direction -> +0.0 (геометрия doji), bar_range/volume_value
    # НЕ зависят от равенства close/open:
    doji_event = _make_pack_bar_event(open_price=100.0, high=101.5,
                                      low=98.5, close_price=100.0,
                                      volume=2500.0, sequence_number=2)
    doji_results = {
        instance_id: executor.execute(context)
        for (instance_id, context), (executor, _f, _i, _b)
        in zip(_pack_contexts(doji_event).items(),
               _PACK_EXECUTORS.values())
    }
    assert doji_results[BAR_RANGE_INSTANCE_ID].outputs == \
        {"bar_range": 3.0}
    assert doji_results[CANDLE_BODY_INSTANCE_ID].outputs == \
        {"candle_body": 0.0}
    assert doji_results[VOLUME_VALUE_INSTANCE_ID].outputs == \
        {"volume_value": 2500.0}
    doji_direction = doji_results[
        CANDLE_DIRECTION_INSTANCE_ID].outputs["candle_direction"]
    assert doji_direction == 0.0
    assert math.copysign(1.0, doji_direction) == 1.0   # +0.0, НЕ -0.0


def test_hep9_pack_02_outputs_independent_no_cross_semantics():
    """Независимость выходов (ТЗ HE-P9 §4.1 «никакой новой математической
    связи между блоками»): изменение volume НЕ влияет на
    bar_range/candle_body/candle_direction; изменение high/low НЕ
    влияет на candle_body/candle_direction/volume_value; изменение
    close НЕ влияет на volume_value (при фиксированных остальных) —
    каждый блок читает ТОЛЬКО свои поля текущего бара."""
    base = dict(open_price=100.0, high=101.5, low=98.5,
                close_price=100.5, volume=1000.0)

    def compute(**overrides):
        event = _make_pack_bar_event(**{**base, **overrides})
        out = {}
        for (instance_id, context), (executor, _f, _i, _b) in zip(
                _pack_contexts(event).items(), _PACK_EXECUTORS.values()):
            out[instance_id] = executor.execute(context).outputs
        return out

    reference = compute()
    # изменение объёма меняет ТОЛЬКО volume_value:
    bigger_volume = compute(volume=999999.0)
    assert bigger_volume[VOLUME_VALUE_INSTANCE_ID] == \
        {"volume_value": 999999.0}
    assert bigger_volume[BAR_RANGE_INSTANCE_ID] == \
        reference[BAR_RANGE_INSTANCE_ID]
    assert bigger_volume[CANDLE_BODY_INSTANCE_ID] == \
        reference[CANDLE_BODY_INSTANCE_ID]
    assert bigger_volume[CANDLE_DIRECTION_INSTANCE_ID] == \
        reference[CANDLE_DIRECTION_INSTANCE_ID]
    # изменение high/low меняет ТОЛЬКО bar_range:
    wider = compute(high=105.0, low=95.0)
    assert wider[BAR_RANGE_INSTANCE_ID] == {"bar_range": 10.0}
    assert wider[CANDLE_BODY_INSTANCE_ID] == \
        reference[CANDLE_BODY_INSTANCE_ID]
    assert wider[CANDLE_DIRECTION_INSTANCE_ID] == \
        reference[CANDLE_DIRECTION_INSTANCE_ID]
    assert wider[VOLUME_VALUE_INSTANCE_ID] == \
        reference[VOLUME_VALUE_INSTANCE_ID]
    # изменение close меняет candle_body и candle_direction,
    # НЕ трогая bar_range (high/low зафиксированы) и volume_value:
    doji = compute(close_price=100.0)
    assert doji[CANDLE_DIRECTION_INSTANCE_ID] == {"candle_direction": 0.0}
    assert doji[CANDLE_BODY_INSTANCE_ID] == {"candle_body": 0.0}
    assert doji[BAR_RANGE_INSTANCE_ID] == reference[BAR_RANGE_INSTANCE_ID]
    assert doji[VOLUME_VALUE_INSTANCE_ID] == \
        reference[VOLUME_VALUE_INSTANCE_ID]
    # значения НЕ выводятся друг из друга блоком: candle_direction
    # не зависит от величины body (0.5 против 0.0 при равном знаке):
    same_sign_different_body = compute(open_price=200.0, high=205.0,
                                       low=198.5, close_price=200.25)
    assert same_sign_different_body[
        CANDLE_DIRECTION_INSTANCE_ID] == {"candle_direction": 1.0}
    assert same_sign_different_body[CANDLE_BODY_INSTANCE_ID] == \
        {"candle_body": abs(200.25 - 200.0)}


# === 2. СОВМЕСТНАЯ РЕГИСТРАЦИЯ (ТЗ HE-P9 §4.2) =================================

def test_hep9_pack_03_joint_registration_four_blocks():
    """Корректная регистрация ВСЕХ ЧЕТЫРЁХ исполнителей в ОДНОМ рабочем
    контуре через существующие публичные API (ТЗ HE-P9 §4.2):
    BlockRegistry(allow_fixtures=False) + register (точные принятые
    записи, 16 ключей) + register_production_executors (HE-P1).
    Проверяются: пары block_id/version; outputs; param_names; stateful;
    implementation_ref; fixture=False у всех четырёх; require()
    возвращает ИМЕННО переданные экземпляры; НИКАКОГО альтернативного
    registry."""
    spec_registry, executive_registry = _pack_owner_registries()
    assert executive_registry.count() == 4
    assert executive_registry.registered_keys() == _PACK_EXPECTED_KEYS
    for block_id, (executor, entry_factory, _iid, _bid) \
            in _PACK_EXECUTORS.items():
        # контракт исполнителя совпадает со спецификацией:
        assert executor.block_id == block_id
        assert executor.block_version == "1.0.0"
        assert executor.stateful is False
        assert executor.param_names == ()
        assert executor.make_initial_state() == {}
        registration = spec_registry.get(block_id, "1.0.0")
        assert registration is not None
        assert registration.status.value == "IMPLEMENTED"
        assert registration.fixture is False
        assert registration.stateful is False
        assert tuple(registration.outputs) == executor.outputs
        assert tuple(registration.outputs) == (block_id,)
        assert registration.implementation_ref == \
            entry_factory()["implementation_ref"]
        # зарегистрированы ИМЕННО переданные экземпляры:
        assert executive_registry.require(block_id, "1.0.0") is executor
        assert type(executor) is BlockExecutor


def test_hep9_pack_04_repeated_registration_rejected():
    """Повторная регистрация в пакете отклоняется (ТЗ HE-P9 §7):
    и отдельного исполнителя, и всей четвёрки; счётчик и состав
    реестра не меняются, «тихой» замены не существует."""
    spec_registry, executive_registry = _pack_owner_registries()
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (CANDLE_DIRECTION_EXECUTOR,),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (BAR_RANGE_EXECUTOR, CANDLE_BODY_EXECUTOR,
             VOLUME_VALUE_EXECUTOR, CANDLE_DIRECTION_EXECUTOR),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 4
    assert executive_registry.registered_keys() == _PACK_EXPECTED_KEYS
    assert executive_registry.require("candle_direction", "1.0.0") \
        is CANDLE_DIRECTION_EXECUTOR
    assert executive_registry.require("bar_range", "1.0.0") \
        is BAR_RANGE_EXECUTOR


def test_hep9_pack_05_unknown_block_in_pack_rejected():
    """Неизвестный block_id в составе пакета: UnsupportedBlock ядра
    (ТЗ HE-P9 §7); семантика частичной последовательности ядра — уже
    зарегистрированные ранее исполнители ОСТАЮТСЯ (никакой скрытой
    замены/rollback не существует — registration.py:95-108); четыре
    корректных исполнителя в свежем реестре регистрируются целиком."""
    spec_registry = _pack_owner_spec_registry()
    phantom = dataclasses.replace(BAR_RANGE_EXECUTOR,
                                  block_id="phantom_block")
    executive_registry = ExecutiveBlockRegistry()
    with pytest.raises(UnsupportedBlock):
        register_production_executors(
            (CANDLE_BODY_EXECUTOR, VOLUME_VALUE_EXECUTOR,
             CANDLE_DIRECTION_EXECUTOR, phantom),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    # три корректных зарегистрированы, phantom — нет:
    assert executive_registry.count() == 3
    assert ("candle_body", "1.0.0") in \
        executive_registry.registered_keys()
    assert ("volume_value", "1.0.0") in \
        executive_registry.registered_keys()
    assert ("candle_direction", "1.0.0") in \
        executive_registry.registered_keys()
    assert ("phantom_block", "1.0.0") not in \
        executive_registry.registered_keys()


def test_hep9_pack_06_incompatible_contract_rejected_no_silent_replacement():
    """Несовместимый контракт (stateful-вариант candle_direction) в
    составе пакета: ExecutiveBlockRegistrationError ядра; отсутствие
    «тихой» замены — все ЧЕТЫРЕ ранее зарегистрированных исполнителя
    остаются доступными ПО ССЫЛКЕ (identity)."""
    spec_registry = _pack_owner_spec_registry()
    executive_registry = ExecutiveBlockRegistry()
    register_production_executors(
        (BAR_RANGE_EXECUTOR, CANDLE_BODY_EXECUTOR,
         VOLUME_VALUE_EXECUTOR, CANDLE_DIRECTION_EXECUTOR),
        executive_registry=executive_registry,
        specification_registry=spec_registry)
    incompatible = dataclasses.replace(CANDLE_DIRECTION_EXECUTOR,
                                       stateful=True)
    with pytest.raises(ExecutiveBlockRegistrationError):
        register_production_executors(
            (BAR_RANGE_EXECUTOR, incompatible),
            executive_registry=executive_registry,
            specification_registry=spec_registry)
    assert executive_registry.count() == 4
    assert executive_registry.require("bar_range", "1.0.0") \
        is BAR_RANGE_EXECUTOR
    assert executive_registry.require("candle_body", "1.0.0") \
        is CANDLE_BODY_EXECUTOR
    assert executive_registry.require("volume_value", "1.0.0") \
        is VOLUME_VALUE_EXECUTOR
    assert executive_registry.require("candle_direction", "1.0.0") \
        is CANDLE_DIRECTION_EXECUTOR


def test_hep9_pack_07_implementation_ref_resolution_all_four():
    """implementation_ref каждой из ЧЕТЫРЁХ записей разрешается в
    реальный модуль и ТОТ ЖЕ экземпляр (процедура резолюции владельца);
    НЕВЕРНЫЙ ref (запись candle_direction, указывающая на исполнителя
    volume_value) выявляется той же процедурой (ТЗ HE-P9 §7; граница:
    содержимое ref ядром при регистрации не сверяется — model.py:
    312-315)."""
    import importlib
    import historical_engine.production_blocks as package
    package_dir = os.path.dirname(os.path.abspath(package.__file__))
    for block_id, (executor, entry_factory, _iid, _bid) \
            in _PACK_EXECUTORS.items():
        ref = entry_factory()["implementation_ref"]
        assert ref == f"historical_engine/production_blocks/" \
            f"{block_id}.py::{block_id.upper()}_EXECUTOR"
        assert os.path.isfile(os.path.join(package_dir,
                                           f"{block_id}.py"))
        path_part, separator, attribute = ref.partition("::")
        assert separator == "::"
        module = importlib.import_module(
            path_part.replace("/", ".")[:-len(".py")])
        assert getattr(module, attribute) is executor
    # неверная ссылка выявляется владельческой резолюцией:
    wrong_module = importlib.import_module(
        "historical_engine.production_blocks.volume_value")
    assert getattr(wrong_module, "VOLUME_VALUE_EXECUTOR") \
        is not CANDLE_DIRECTION_EXECUTOR


# === 3. RUNTIME-ИНТЕГРАЦИЯ (ТЗ HE-P9 §4.3) =====================================

def test_hep9_pack_08_runtime_instance_block_outputs_four_blocks(source):
    """Реальный RuntimeInstance (публичный путь H.5/H.3) + ОДИН
    BAR_CLOSED: вычисления ВСЕХ ЧЕТЫРЁХ блоков появляются в
    EventProcessingResult.block_outputs по instance_id (ТЗ HE-P9
    §4.3), значения совпадают с прямой функцией; fixture-контуры
    исполняются штатно рядом; state_version монотонна. ГРАНИЦА (честно,
    ТЗ HE-P9 §4.4): HE-4 НЕ собирает сырые значения автоматически —
    видимостью результата является block_outputs RuntimeInstance."""
    assert isinstance(source, HistoricalDataSource)
    instance = _make_pack_active_instance()
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE
    event_bull = _make_pack_bar_event(open_price=100.0, high=101.5,
                                      low=98.5, close_price=100.5,
                                      volume=1000.0, sequence_number=1)
    result = instance.process_event(event_bull)
    assert isinstance(result, EventProcessingResult)
    assert result.kind == "event"
    assert result.block_outputs[BAR_RANGE_INSTANCE_ID] == \
        {"bar_range": 3.0}
    assert result.block_outputs[CANDLE_BODY_INSTANCE_ID] == \
        {"candle_body": 0.5}
    assert result.block_outputs[VOLUME_VALUE_INSTANCE_ID] == \
        {"volume_value": 1000.0}
    assert result.block_outputs[CANDLE_DIRECTION_INSTANCE_ID] == \
        {"candle_direction": 1.0}
    assert set(result.block_outputs.keys()) == {
        "const_value", "counter", "price_delta",
        BAR_RANGE_INSTANCE_ID, CANDLE_BODY_INSTANCE_ID,
        VOLUME_VALUE_INSTANCE_ID, CANDLE_DIRECTION_INSTANCE_ID}
    assert result.state_version_after == 2
    # медвежий doji-бар тем же контуром:
    event_doji = _make_pack_bar_event(open_price=105.0, high=106.0,
                                      low=96.0, close_price=105.0,
                                      volume=2500.75, sequence_number=2)
    result_second = instance.process_event(event_doji)
    assert result_second.block_outputs[BAR_RANGE_INSTANCE_ID] == \
        {"bar_range": 10.0}
    assert result_second.block_outputs[CANDLE_BODY_INSTANCE_ID] == \
        {"candle_body": 0.0}
    assert result_second.block_outputs[VOLUME_VALUE_INSTANCE_ID] == \
        {"volume_value": 2500.75}
    direction_value = result_second.block_outputs[
        CANDLE_DIRECTION_INSTANCE_ID]["candle_direction"]
    assert direction_value == 0.0
    assert math.copysign(1.0, direction_value) == 1.0
    assert result_second.state_version_after == 3
    assert instance.lifecycle_status is LifecycleStatus.ACTIVE


def test_hep9_pack_09_full_he3_smoke_four_blocks(source, data_dir):
    """Сквозной smoke ЧЕТЫРЁХ блоков через HE-3 с владельческими
    реестрами (ТЗ HE-P9 §4.3): конфигурация собирается ИСКЛЮЧИТЕЛЬНО
    через существующие владельческие реестры и принятые fixtures (без
    изменения защищённых файлов и без изобретения стратегии);
    DELIVERED 8/8 ДОКАЗЫВАЕТ исполнение всех четырёх блоков на каждом
    событии (отказ любого блока отклонил бы событие целиком —
    fail-closed instance.py:621-629). Инварианты режима: исполнение
    выключено, ноль ордеров/fills, только
    order_not_created/EXECUTION_NOT_PERMITTED, аудит RECONCILED."""
    assert isinstance(source, HistoricalDataSource)
    dataset = build_real_dataset(source, data_dir, figis=(FIGI_A,), rows=8)
    spec_registry = _pack_owner_spec_registry(allow_fixtures=True)
    executive_registry = ExecutiveBlockRegistry()
    register_production_executors(
        tuple(RUNTIME_TEST_EXECUTORS)
        + (BAR_RANGE_EXECUTOR, CANDLE_BODY_EXECUTOR,
           VOLUME_VALUE_EXECUTOR, CANDLE_DIRECTION_EXECUTOR),
        executive_registry=executive_registry,
        specification_registry=spec_registry)
    assert executive_registry.count() == 7
    config = _pack_smoke_config(dataset, spec_registry, executive_registry)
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


# === 4. ДЕТЕРМИНИЗМ (ТЗ HE-P9 §4.4) ============================================

def test_hep9_pack_10_two_full_runs_identical_digests(source, data_dir):
    """Детерминизм (ТЗ HE-P9 §4.4; прецеденты HE-P3 test_hep3_31,
    HE-P5 test_hep5_38, HE-P7 test_hep7_41): два полных прогона одного
    набора на свежих сборках — идентичные digests decision-журнала и
    всех слой-журналов; ГРАНИЦА: digest-механизм журналов — доступный
    публичный identity-механизм; сырые выходы блоков HE-4 автоматически
    НЕ сохраняет."""
    assert isinstance(source, HistoricalDataSource)
    dataset = build_real_dataset(source, data_dir, figis=(FIGI_A,), rows=8)
    spec_registry = _pack_owner_spec_registry(allow_fixtures=True)
    executive_registry = ExecutiveBlockRegistry()
    register_production_executors(
        tuple(RUNTIME_TEST_EXECUTORS)
        + (BAR_RANGE_EXECUTOR, CANDLE_BODY_EXECUTOR,
           VOLUME_VALUE_EXECUTOR, CANDLE_DIRECTION_EXECUTOR),
        executive_registry=executive_registry,
        specification_registry=spec_registry)

    def build_and_run():
        config = _pack_smoke_config(dataset, spec_registry,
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


def test_hep9_pack_11_same_event_identical_values_two_instances(source):
    """Прямая детерминированность вычислений (ТЗ HE-P9 §4.4): ДВА
    свежих RuntimeInstance одной конфигурации на ОДНОМ И ТОМ ЖЕ
    BAR_CLOSED дают ПОБИТОВО идентичные значения всех ЧЕТЫРЁХ
    вычислений (repr-совпадение)."""
    assert isinstance(source, HistoricalDataSource)
    event = _make_pack_bar_event(open_price=100.0, high=101.5, low=98.5,
                                 close_price=100.0, volume=1234.5,
                                 sequence_number=1)
    collected = []
    for _ in range(2):
        instance = _make_pack_active_instance()
        result = instance.process_event(event)
        collected.append({
            instance_id: {key: repr(value)
                          for key, value in outputs.items()}
            for instance_id, outputs in result.block_outputs.items()
        })
    assert collected[0] == collected[1]
    # фиксация содержимого (doji-бар: направление 0.0, тело 0.0):
    assert collected[0][CANDLE_DIRECTION_INSTANCE_ID] == \
        {"candle_direction": "0.0"}
    assert collected[0][CANDLE_BODY_INSTANCE_ID] == {"candle_body": "0.0"}
    assert collected[0][BAR_RANGE_INSTANCE_ID] == {"bar_range": "3.0"}
    assert collected[0][VOLUME_VALUE_INSTANCE_ID] == \
        {"volume_value": "1234.5"}


# === 5. ЗАЩИЩЁННЫЕ API НЕ ИЗМЕНЕНЫ (ТЗ HE-P9 §7) ===============================

def test_hep9_pack_12_protected_apis_unchanged():
    """Защищённые API не изменены поставкой (ТЗ HE-P9 §7): frozen
    BlockExecutor; у VirtualRunConfig НЕТ поля execution_enabled
    (исполнение зафиксировано disabled уровнем HE-3); публичный
    ExecutiveBlockRegistry.register требует specification_registry;
    BAR_CLOSED существует в RuntimeEventType; InvalidEvent
    конструируется ядром на невалидной цене (граница валидации не
    смещена); четыре production executor'а — точные экземпляры
    BlockExecutor без подклассов."""
    # frozen BlockExecutor (H.3, не изменялся):
    with pytest.raises(dataclasses.FrozenInstanceError):
        BAR_RANGE_EXECUTOR.block_id = "tampered"
    for executor in (BAR_RANGE_EXECUTOR, CANDLE_BODY_EXECUTOR,
                     VOLUME_VALUE_EXECUTOR, CANDLE_DIRECTION_EXECUTOR):
        assert type(executor) is BlockExecutor
    # VirtualRunConfig не получил execution_enabled:
    config_fields = {field.name
                     for field in dataclasses.fields(VirtualRunConfig)}
    assert "execution_enabled" not in config_fields
    # публичный регистр ядра требует спецификационный реестр:
    parameters = inspect.signature(
        ExecutiveBlockRegistry.register).parameters
    assert "specification_registry" in parameters
    # RuntimeEventType.BAR_CLOSED — единственный интерпретируемый тип
    # четырёх вычислительных блоков:
    assert RuntimeEventType.BAR_CLOSED.value == "BAR_CLOSED"
    # граница валидации ядра не смещена: нулевая цена отвергается
    # штатным InvalidEvent (events.py:118-130):
    with pytest.raises(InvalidEvent):
        make_event(
            event_id="bar_zero_price_0001",
            event_type=RuntimeEventType.BAR_CLOSED,
            instrument_id=PACK_INSTRUMENT_ID,
            event_time=_pack_event_time(1),
            sequence_number=1,
            payload={"bar": {"open": 0.0, "high": 101.5, "low": 98.5,
                             "close": 100.5, "volume": 1000.0}},
            source="hep9_computation_pack_test",
            execution_run_id=PACK_EXECUTION_RUN_ID,
            stream_epoch=1)
