# runtime_orchestration/tests/test_c_assembler.py
# SAMSUNG V4 — STAGE H.5. Группа C: RuntimeAssembler (ТЗ §11, сценарии
# 18-31; CORRECTION C-1/C-3/C-4/C-7).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяются РЕАЛЬНЫЕ свойства сборки: явный путь и путь ActiveSelection
# (ТОЧНАЯ сигнатура current_for_instrument(figi, ticker)), приоритет
# «INSTRUMENT -> GLOBAL» контрактом H.2 внутри current_for_instrument
# (без вызова current_global сборщиком), защита глубины записи выбора,
# полная validate_profile в момент сборки, паспорт строится заново,
# проброс ошибок H.3 (UnsupportedBlock/InvalidRuntimeIdentity), RunSpec
# из фактических хешей + присоединение (C-7), сборщик возвращает
# INITIALIZED и не активирует (C-3), не мутирует артефакты.

import pytest

pytestmark = pytest.mark.infrastructure

from validators.canonical import canonical_json
from validators.errors import DefinitionError, ProfileError, RegistryError

from parameter_profiles.validate import validate_profile
from strategy_runtime.errors import InvalidRuntimeIdentity, UnsupportedBlock

from runtime_orchestration import (
    AssemblyError,
    RuntimeAssembler,
    RunIdentityError,
    RunSpec,
)

from h5_test_fixtures import (
    ALT_PROFILE_ID,
    FIGI_A,
    FIGI_B,
    H5_TEST_DEFINITION,
    PROFILE_ID,
    PROFILE_PARAMS,
    TICKER_A,
    TICKER_B,
    make_profile_mapping,
    register_alt_artifacts,
    register_demo_artifacts,
)


def test_scenario_18_explicit_path_full_hashes(
        assembler, definition_store, profile_store, run_registry,
        specification_registry):
    """(18) Явный путь: статус INITIALIZED; RunSpec зарегистрирован;
    все 5 хешей RunSpec == фактическим хешам артефактов
    (definition_sha256, validated.profile_hash, validated.config_hash,
    passport.passport_sha256, catalog_sha256)."""
    register_demo_artifacts(definition_store, profile_store)
    result = assembler.assemble(
        figi=FIGI_A, ticker=TICKER_A, strategy_id="h5_pipeline_demo",
        profile_id=PROFILE_ID, profile_version="1.0.0",
        execution_run_id="run_h5_a")
    instance = result.instance
    assert instance.lifecycle_status.value == "INITIALIZED"
    assert result.instrument_id == "sber"
    assert result.instrument_ref == (FIGI_A, TICKER_A)
    assert result.selection is None
    assert isinstance(result.run_spec, RunSpec)
    assert run_registry.has("run_h5_a")
    # Сверка всех пяти хешей с фактическими артефактами (свежая
    # валидация ПРИНЯТЫМ API H.2 — не «на доверии» к RunSpec).
    definition = instance.definition
    assert result.run_spec.definition_sha256 == \
        definition.definition_sha256()
    profile = profile_store.require("h5_pipeline_demo", PROFILE_ID, "1.0.0")
    validated = validate_profile(profile, definition,
                                 specification_registry)
    assert result.run_spec.profile_hash == validated.profile_hash
    assert result.run_spec.config_hash == validated.config_hash
    assert result.run_spec.passport_sha256 == \
        instance.passport.passport_sha256
    assert result.run_spec.block_catalog_sha256 == \
        specification_registry.catalog_sha256()
    assert instance.profile_hash == validated.profile_hash
    assert instance.config_hash == validated.config_hash


def test_scenario_19_partial_explicitness_rejected(
        assembler, definition_store, profile_store):
    """(19) Частичная явность (два из трёх идентификаторов) ->
    AssemblyError."""
    register_demo_artifacts(definition_store, profile_store)
    with pytest.raises(AssemblyError):
        assembler.assemble(figi=FIGI_A, ticker=TICKER_A,
                           strategy_id="h5_pipeline_demo",
                           profile_id=PROFILE_ID)
    with pytest.raises(AssemblyError):
        assembler.assemble(figi=FIGI_A, ticker=TICKER_A,
                           strategy_id="h5_pipeline_demo",
                           profile_version="1.0.0")
    with pytest.raises(AssemblyError):
        assembler.assemble(figi=FIGI_A, ticker=TICKER_A,
                           profile_id=PROFILE_ID,
                           profile_version="1.0.0")


def test_scenario_20_selection_path_instrument_record(
        assembler, definition_store, profile_store, selection,
        monkeypatch):
    """(20) Сборка через ActiveSelection (INSTRUMENT-запись):
    current_for_instrument вызывается ровно с (figi, ticker);
    профиль/стратегия взяты из записи выбора; AssemblyResult.selection
    содержит запись; instrument_id — из InstrumentDirectory."""
    register_demo_artifacts(definition_store, profile_store)
    record = selection.activate(
        strategy_id="h5_pipeline_demo", strategy_version="1.0.0",
        profile_id=PROFILE_ID, profile_version="1.0.0",
        scope={"scope_type": "INSTRUMENT", "figi": FIGI_A,
               "ticker": TICKER_A})
    calls = []
    original = selection.current_for_instrument

    def spy(figi, ticker):
        calls.append((figi, ticker))
        return original(figi, ticker)

    monkeypatch.setattr(selection, "current_for_instrument", spy)
    result = assembler.assemble(figi=FIGI_A, ticker=TICKER_A,
                                execution_run_id="run_h5_a")
    assert calls == [(FIGI_A, TICKER_A)]
    assert result.selection is record
    assert result.selection.strategy_id == "h5_pipeline_demo"
    assert result.selection.profile_id == PROFILE_ID
    assert result.instrument_id == "sber"
    assert result.instance.identity.strategy_id == "h5_pipeline_demo"


def test_scenario_21_global_selection_via_h2_contract(
        assembler, definition_store, profile_store, selection,
        monkeypatch):
    """(21) GLOBAL-выбор (нет INSTRUMENT-записи): приоритет
    «INSTRUMENT -> GLOBAL» реализован контрактом H.2 внутри
    current_for_instrument; отдельных вызовов current_global()
    сборщик не выполняет."""
    register_demo_artifacts(definition_store, profile_store)
    selection.activate(strategy_id="h5_pipeline_demo",
                       strategy_version="1.0.0", profile_id=PROFILE_ID,
                       profile_version="1.0.0", scope="GLOBAL")

    def forbidden_global():
        raise AssertionError(
            "сборщик не имеет права вызывать current_global напрямую "
            "(ТЗ §6.4; приоритет — контракт H.2 внутри "
            "current_for_instrument)")

    monkeypatch.setattr(selection, "current_global", forbidden_global)
    result = assembler.assemble(figi=FIGI_A, ticker=TICKER_A,
                                execution_run_id="run_h5_a")
    assert result.selection is not None
    assert result.selection.scope["scope_type"] == "GLOBAL"
    assert result.instance.lifecycle_status.value == "INITIALIZED"


def test_scenario_22_no_selection_raises_noactiveselection(
        assembler, definition_store, profile_store):
    """(22) Отсутствие какого-либо выбора -> NoActiveSelectionError
    (проброс, не обёртка)."""
    from validators.errors import NoActiveSelectionError
    register_demo_artifacts(definition_store, profile_store)
    with pytest.raises(NoActiveSelectionError):
        assembler.assemble(figi=FIGI_A, ticker=TICKER_A)


def test_scenario_23_unknown_strategy_or_profile_wrapped(
        assembler, definition_store, profile_store):
    """(23) Неизвестная стратегия/профиль/версия -> AssemblyError
    (обёртка ошибок хранилищ с СОХРАНЕНИЕМ причины)."""
    register_demo_artifacts(definition_store, profile_store)
    with pytest.raises(AssemblyError) as unknown_strategy:
        assembler.assemble(figi=FIGI_A, ticker=TICKER_A,
                           strategy_id="h5_absent_strategy",
                           profile_id=PROFILE_ID,
                           profile_version="1.0.0")
    assert isinstance(unknown_strategy.value.__cause__, DefinitionError)
    with pytest.raises(AssemblyError) as unknown_profile:
        assembler.assemble(figi=FIGI_A, ticker=TICKER_A,
                           strategy_id="h5_pipeline_demo",
                           profile_id="h5_absent_profile",
                           profile_version="1.0.0")
    assert isinstance(unknown_profile.value.__cause__, ProfileError)


def test_scenario_24_tampered_selection_record_rejected(
        assembler, definition_store, profile_store, selection,
        monkeypatch):
    """(24) Запись выбора с несогласованными hash-полями
    (подменённая profile_hash) -> AssemblyError (защита глубины,
    ТЗ §6.4.5)."""
    from active_selection.model import SelectionRecord
    register_demo_artifacts(definition_store, profile_store)
    record = selection.activate(
        strategy_id="h5_pipeline_demo", strategy_version="1.0.0",
        profile_id=PROFILE_ID, profile_version="1.0.0",
        scope={"scope_type": "INSTRUMENT", "figi": FIGI_A,
               "ticker": TICKER_A})
    tampered_payload = record.as_dict()
    tampered_payload["profile_hash"] = "0" * 64
    tampered = SelectionRecord.from_mapping(tampered_payload)
    monkeypatch.setattr(selection, "current_for_instrument",
                        lambda figi, ticker: tampered)
    with pytest.raises(AssemblyError):
        assembler.assemble(figi=FIGI_A, ticker=TICKER_A)


def test_scenario_25_definition_block_absent_from_registry(
        assembler, definition_store, profile_store):
    """(25) build_passport невозможен (definition ссылается на блок,
    отсутствующий в spec-реестре) -> AssemblyError (причина
    RegistryError сохранена; 31-блочный каталог не привлекается)."""
    foreign_definition = {
        **H5_TEST_DEFINITION,
        "strategy_id": "h5_absent_block_demo",
        "blocks": [
            {"instance_id": "trend_filter", "block_id": "absent_block_xyz",
             "block_version": "1.0.0", "role": "entry_filter"},
        ],
    }
    definition_store.register_from_mapping(foreign_definition)
    # Структурно валидный профиль (1:1 привязка); ссылка на отсутствующий
    # в spec-реестре блок отклоняется ТОЛЬКО на валидации сборки
    # (RegistryError внутри validate_profile/build_passport).
    profile_store.register_from_mapping(make_profile_mapping(
        profile_id="h5_absent_block_profile",
        params={"trend_filter.any_param": 1.0},
        strategy_id="h5_absent_block_demo"))
    with pytest.raises(AssemblyError) as failure:
        assembler.assemble(
            figi=FIGI_A, ticker=TICKER_A,
            strategy_id="h5_absent_block_demo",
            profile_id="h5_absent_block_profile",
            profile_version="1.0.0")
    # Причина сохранена БЕЗ маскировки: фактический класс H.2 для
    # незарегистрированной ссылки блока — DefinitionError
    # (validate_references); матрица допускает ошибку хранилищ H.2
    # (RegistryError/DefinitionError — обе под H2Error).
    assert isinstance(failure.value.__cause__, (RegistryError,
                                                DefinitionError))


def test_scenario_26_fixture_block_without_executor(
        assembler, definition_store, profile_store,
        specification_registry):
    """(26) Нецелевая fixture-запись: блок зарегистрирован в
    spec-реестре, но его исполнитель НЕ зарегистрирован в
    executive-реестре -> UnsupportedBlock (проброс H.3) — без
    привлечения 31-блочного каталога (CORRECTION C-4)."""
    from strategy_runtime.blocks import ExecutiveBlockRegistry
    register_demo_artifacts(definition_store, profile_store)
    orphan_assembler = RuntimeAssembler(
        definitions=definition_store,
        profiles=profile_store,
        selection=assembler._selection,
        specification_registry=specification_registry,
        executive_registry=ExecutiveBlockRegistry(),
        run_registry=assembler._run_registry,
        instruments=assembler._instruments,
        runtime_manager=assembler._manager,
    )
    with pytest.raises(UnsupportedBlock):
        orphan_assembler.assemble(
            figi=FIGI_A, ticker=TICKER_A,
            strategy_id="h5_pipeline_demo", profile_id=PROFILE_ID,
            profile_version="1.0.0")


def test_scenario_27_incompatible_profile_values(
        assembler, definition_store, profile_store):
    """(27) Конфигурация, несовместимая с definition (значение,
    отклоняемое Stage A) -> AssemblyError (обёртка ProfileError;
    полный validate_profile в момент сборки). Fixture-каталог не
    задаёт диапазонов — используется нарушение ТИПА Stage A."""
    register_demo_artifacts(definition_store, profile_store)
    bad_params = dict(PROFILE_PARAMS)
    bad_params["const_value.value"] = "not-a-number"
    profile_store.register_from_mapping(make_profile_mapping(
        profile_id="h5_bad_types_profile", params=bad_params))
    with pytest.raises(AssemblyError) as failure:
        assembler.assemble(
            figi=FIGI_A, ticker=TICKER_A,
            strategy_id="h5_pipeline_demo",
            profile_id="h5_bad_types_profile", profile_version="1.0.0")
    assert isinstance(failure.value.__cause__, ProfileError)


def test_scenario_28_explicit_repeat_run_other_composition(
        assembler, definition_store, profile_store):
    """(28) Конфликт execution_run_id: явный повтор под другим составом
    хешей -> RunIdentityError (на уровне сборщика; ТЗ §6.4.8)."""
    register_demo_artifacts(definition_store, profile_store)
    assembler.assemble(figi=FIGI_A, ticker=TICKER_A,
                       strategy_id="h5_pipeline_demo",
                       profile_id=PROFILE_ID, profile_version="1.0.0",
                       execution_run_id="run_h5_shared")
    register_alt_artifacts(definition_store, profile_store)
    with pytest.raises(RunIdentityError):
        assembler.assemble(figi=FIGI_A, ticker=TICKER_A,
                           strategy_id="h5_pipeline_alt",
                           profile_id=ALT_PROFILE_ID,
                           profile_version="1.0.0",
                           execution_run_id="run_h5_shared")


def test_scenario_29_reassembly_same_identity_invalid_runtime(
        assembler, definition_store, profile_store):
    """(29) Повторная сборка того же (definition, profile, instrument,
    run) -> InvalidRuntimeIdentity (проброс H.3: уникальность
    четырёхсоставного identity-ключа, manager.py:194-206)."""
    register_demo_artifacts(definition_store, profile_store)
    assembler.assemble(figi=FIGI_A, ticker=TICKER_A,
                       strategy_id="h5_pipeline_demo",
                       profile_id=PROFILE_ID, profile_version="1.0.0",
                       execution_run_id="run_h5_dup")
    with pytest.raises(InvalidRuntimeIdentity):
        assembler.assemble(figi=FIGI_A, ticker=TICKER_A,
                           strategy_id="h5_pipeline_demo",
                           profile_id=PROFILE_ID, profile_version="1.0.0",
                           execution_run_id="run_h5_dup")


def test_scenario_30_two_instruments_two_runs_two_runspecs(
        assembler, definition_store, profile_store, run_registry):
    """(30) 2 инструмента x 2 прогона -> 4 экземпляра с уникальными
    identity-ключами, РОВНО 2 RunSpec (по одному на прогон; оба
    экземпляра каждого прогона присоединены к своему RunSpec) —
    CORRECTION C-7."""
    register_demo_artifacts(definition_store, profile_store)
    instances = []
    for run_id in ("run_h5_one", "run_h5_two"):
        for figi, ticker in ((FIGI_A, TICKER_A), (FIGI_B, TICKER_B)):
            result = assembler.assemble(
                figi=figi, ticker=ticker,
                strategy_id="h5_pipeline_demo", profile_id=PROFILE_ID,
                profile_version="1.0.0", execution_run_id=run_id)
            instances.append((run_id, result))
    assert len(instances) == 4
    assert len({(result.instance.execution_run_id,
                 result.instance.instrument_id)
                for _run, result in instances}) == 4
    assert run_registry.count() == 2
    for run_id in ("run_h5_one", "run_h5_two"):
        run_spec = run_registry.require(run_id)
        matching = [result for _run, result in instances
                    if result.instance.execution_run_id == run_id]
        assert len(matching) == 2
        for result in matching:
            assert result.run_spec.run_spec_sha256() == \
                run_spec.run_spec_sha256()


def test_scenario_31_assembler_does_not_mutate_or_activate(
        assembler, definition_store, profile_store, selection):
    """(31) Сборщик не мутирует входные артефакты (deep-freeze
    проверка definition/profile/выбора до и после); сборщик возвращает
    INITIALIZED, а не ACTIVE (start() вне сборщика)."""
    document, profile = register_demo_artifacts(definition_store,
                                                profile_store)
    selection_record = selection.activate(
        strategy_id="h5_pipeline_demo", strategy_version="1.0.0",
        profile_id=PROFILE_ID, profile_version="1.0.0",
        scope={"scope_type": "INSTRUMENT", "figi": FIGI_A,
               "ticker": TICKER_A})
    before_definition = canonical_json(document.as_dict())
    before_profile = canonical_json(profile.as_dict())
    before_record = canonical_json(selection_record.as_dict())
    result = assembler.assemble(figi=FIGI_A, ticker=TICKER_A)
    assert canonical_json(document.as_dict()) == before_definition
    assert canonical_json(profile.as_dict()) == before_profile
    assert canonical_json(selection_record.as_dict()) == before_record
    # Артефакты deep-frozen (запись невозможна): scope записи выбора
    # заморожен рекурсивно (H.2.1), внутренние поля definition/profile
    # защищены frozen-dataclass/mapping-структурами H.2.
    with pytest.raises(TypeError):
        selection_record.scope["figi"] = "mutated"
    with pytest.raises(AttributeError):
        document.strategy_id = "mutated"
    with pytest.raises(AttributeError):
        profile.profile_id = "mutated"
    # Сборщик вернул INITIALIZED, а не ACTIVE (CORRECTION C-3).
    assert result.instance.lifecycle_status.value == "INITIALIZED"
