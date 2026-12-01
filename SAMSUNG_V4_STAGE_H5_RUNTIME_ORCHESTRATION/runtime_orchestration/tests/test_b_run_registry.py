# runtime_orchestration/tests/test_b_run_registry.py
# SAMSUNG V4 — STAGE H.5. Группа B: RunSpec + ExecutionRunRegistry
# (ТЗ §11, сценарии 9-17; CORRECTION C-7).
#
# ONLY_FOR_RUNTIME_INFRASTRUCTURE_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Проверяются РЕАЛЬНЫЕ свойства write-once реестра прогонов:
# уникальность execution_run_id, отказ дубликата с другими хешами,
# детерминированный run_spec_sha256 (независимый от created_at_utc),
# write-once дамп через ПРИНЯТЫЙ validators.persistence H.2, семантика
# присоединения (идентичный spec — no-op; расхождение — RunIdentityError).

import os

import pytest

pytestmark = pytest.mark.infrastructure

from validators.errors import PersistenceError

from runtime_orchestration import (
    ExecutionRunRegistry,
    RunIdentityError,
    RunNotFoundError,
    RunSpec,
    RunSpecBuilder,
)

from h5_test_fixtures import SequentialRunIdGenerator

_H1 = "a" * 64
_H2 = "b" * 64
_H3 = "c" * 64
_H4 = "d" * 64
_H5 = "e" * 64


def _spec(run_id="run_h5_a", definition=_H1, profile=_H2, config=_H3,
          passport=_H4, catalog=_H5,
          created_at="2026-11-30T00:00:00Z",
          strategy_id="h5_pipeline_demo", profile_id="h5_demo_profile",
          data_source_id="h5_fixture_dataset_v1"):
    return RunSpecBuilder.build(
        execution_run_id=run_id,
        strategy_id=strategy_id,
        strategy_version="1.0.0",
        definition_sha256=definition,
        profile_id=profile_id,
        profile_version="1.0.0",
        profile_hash=profile,
        config_hash=config,
        passport_sha256=passport,
        block_catalog_sha256=catalog,
        data_source_id=data_source_id,
        created_at_utc=created_at,
    )


def test_scenario_09_register_require_has_snapshot_frozen():
    """(9) Регистрация/require/has; snapshot read-only (мутация ->
    TypeError)."""
    registry = ExecutionRunRegistry()
    spec = _spec()
    assert not registry.has("run_h5_a")
    assert registry.register(spec) == "run_h5_a"
    assert registry.has("run_h5_a")
    assert registry.count() == 1
    assert registry.require("run_h5_a") is spec
    with pytest.raises(RunNotFoundError):
        registry.require("run_h5_zzz")
    snapshot = registry.snapshot()
    assert set(snapshot.keys()) == {"run_h5_a"}
    assert snapshot["run_h5_a"]["definition_sha256"] == _H1
    with pytest.raises(TypeError):
        snapshot["run_h5_b"] = {}
    with pytest.raises(TypeError):
        snapshot["run_h5_a"]["definition_sha256"] = _H2


def test_scenario_10_duplicate_run_id_different_hashes():
    """(10) Дубликат execution_run_id (разные хеши) -> RunIdentityError."""
    registry = ExecutionRunRegistry()
    registry.register(_spec())
    with pytest.raises(RunIdentityError):
        registry.register(_spec(definition="9" * 64))
    assert registry.count() == 1


def test_scenario_11_unknown_run():
    """(11) Неизвестный run -> RunNotFoundError."""
    registry = ExecutionRunRegistry()
    with pytest.raises(RunNotFoundError):
        registry.require("run_h5_none")


def test_scenario_12_run_spec_sha256_independent_of_created_at():
    """(12) run_spec_sha256 детерминирован и не зависит от
    created_at_utc (прецедент profile_hash H.2)."""
    first = _spec(created_at="2026-11-30T00:00:00Z")
    second = _spec(created_at="2027-01-15T12:34:56Z")
    assert first.run_spec_sha256() == second.run_spec_sha256()
    assert first.identity_payload() == second.identity_payload()
    assert "created_at_utc" not in first.identity_payload()


def test_scenario_13_any_hash_field_change_changes_sha256():
    """(13) Изменение любого хеш-поля меняет run_spec_sha256."""
    base = _spec()
    base_hash = base.run_spec_sha256()
    variants = (
        _spec(definition="1" * 64),
        _spec(profile="2" * 64),
        _spec(config="3" * 64),
        _spec(passport="4" * 64),
        _spec(catalog="5" * 64),
    )
    for variant in variants:
        assert variant.run_spec_sha256() != base_hash


def test_scenario_14_invalid_execution_run_id():
    """(14) Невалидный execution_run_id (не snake_case) ->
    RunIdentityError (тот же ID_PATTERN, что в H.3 identity.py)."""
    for bad_id in ("Run_H5", "9run_h5", "run-h5", "aa", "", "x" * 65):
        with pytest.raises(RunIdentityError):
            _spec(run_id=bad_id)


def test_scenario_15_write_once_dump_and_reload(tmp_path):
    """(15) Write-once дамп в каталог + перезагрузка require-полями;
    повторный дамп в тот же каталог -> PersistenceError (принятый
    validators.persistence H.2: перезапись артефактов запрещена)."""
    registry = ExecutionRunRegistry()
    registry.register(_spec(run_id="run_h5_x"))
    registry.register(_spec(run_id="run_h5_y", definition="7" * 64))
    directory = str(tmp_path / "run_specs")
    os.makedirs(directory)
    written = registry.save_directory(directory)
    assert len(written) == 2
    reloaded = ExecutionRunRegistry.load_directory(directory)
    assert reloaded.count() == 2
    for run_id in ("run_h5_x", "run_h5_y"):
        original = registry.require(run_id)
        restored = reloaded.require(run_id)
        assert restored.run_spec_sha256() == original.run_spec_sha256()
        assert restored.identity_payload() == original.identity_payload()
    # Повторный дамп в тот же каталог — PersistenceError (write-once).
    with pytest.raises(PersistenceError):
        registry.save_directory(directory)


def test_scenario_16_idempotent_attach_identical_spec():
    """(16) Присоединение: повторная передача идентичного spec под тем
    же run id не создаёт вторую запись (idempotent attach,
    CORRECTION C-7, ТЗ §6.3.2)."""
    registry = ExecutionRunRegistry()
    spec = _spec()
    registry.register(spec)
    registry.register(_spec())  # идентичный spec — присоединение
    registry.register(spec)     # повторная передача того же объекта
    assert registry.count() == 1
    assert registry.require("run_h5_a").run_spec_sha256() == \
        spec.run_spec_sha256()


def test_scenario_17_attach_conflict_any_hash_field():
    """(17) Тот же execution_run_id с любым отличающимся хеш-полем ->
    RunIdentityError (подмешивание под существующий прогон запрещено)."""
    registry = ExecutionRunRegistry()
    registry.register(_spec())
    conflicts = (
        _spec(definition="8" * 64),
        _spec(profile="8" * 64),
        _spec(config="8" * 64),
        _spec(passport="8" * 64),
        _spec(catalog="8" * 64),
    )
    for conflicting in conflicts:
        with pytest.raises(RunIdentityError):
            registry.register(conflicting)
    assert registry.count() == 1


def test_scenario_14b_sequential_generator_deterministic():
    """Вспомогательная проверка генератора (программная инъекция,
    ТЗ §6.3): одинаковая последовательность вызовов -> одинаковые id."""
    first = ExecutionRunRegistry(id_generator=SequentialRunIdGenerator())
    second = ExecutionRunRegistry(id_generator=SequentialRunIdGenerator())
    generated_first = [first.generate_execution_run_id()
                       for _ in range(3)]
    generated_second = [second.generate_execution_run_id()
                        for _ in range(3)]
    assert generated_first == generated_second
    assert generated_first == ["run_h5_0001", "run_h5_0002", "run_h5_0003"]
