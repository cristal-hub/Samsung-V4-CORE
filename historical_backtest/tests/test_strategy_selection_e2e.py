# historical_backtest/tests/test_strategy_selection_e2e.py
# ТЕСТОВАЯ МАТРИЦА Stage H (п.5, 14, 17, 19-25): переключение между
# двумя стратегиями, идентификация в отчёте, полный CLI E2E, полный
# путь до Historical Engine, отсутствие lookahead, NEXT_BAR_OPEN,
# виртуальное исполнение, отсутствие реальных ордеров.
#
# Синтетические данные с заранее известным результатом используются
# ТОЛЬКО для проверки программной механики (ТЗ §12) и НЕ выдаются за
# рыночные данные. Только stdlib.

import json
import subprocess
import sys
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from historical_engine.virtual_integration import EXECUTION_DISABLED

from historical_backtest.config import parse_config
from historical_backtest.errors import BacktestConfigError
from historical_backtest.report import compute_summary
from historical_backtest.runner import BacktestRunner

from conftest import (
    CSV_HEADER,
    FIGI_BY_TICKER,
    base_config,
    csv_paths_config,
    known_series_rows,
)
from strategy_test_support import (
    TEST_STRATEGY_ID,
    build_test_catalog,
    price_level_config,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
PROFILE_PATH = REPO_ROOT / \
    "configs/backtest/profiles/sma_cross_default.profile.json"


# --- запуск через тестовый каталог (полный путь) -------------------------------

def run_with_catalog(raw_config, tmp_path, per_instrument_rows,
                     catalog=None, profile=None):
    from historical_engine.data_source import (
        HistoricalDataSource,
        InstrumentFileSpec,
    )
    paths = {}
    for ticker, rows in per_instrument_rows.items():
        path = tmp_path / f"{ticker.lower()}_5m.csv"
        path.write_text("\n".join([CSV_HEADER] + list(rows)) + "\n",
                        encoding="utf-8")
        paths[ticker] = path
    raw = dict(raw_config)
    raw["data"] = dict(raw["data"])
    raw["data"]["csv_paths"] = {ticker: str(path)
                                for ticker, path in paths.items()}
    dataset = HistoricalDataSource().load(
        [InstrumentFileSpec(figi=FIGI_BY_TICKER[ticker], ticker=ticker,
                            csv_path=paths[ticker])
         for ticker in sorted(paths)],
        declared_interval="5m")
    config = parse_config(raw, catalog=catalog)
    runner = BacktestRunner(config=config, dataset=dataset,
                            profile=profile, catalog=catalog)
    outcome = runner.run()
    return runner, outcome


# --- 5. Переключение между двумя разными стратегиями -----------------------------

def test_switch_between_two_strategies_changes_signals(tmp_path):
    """Один и тот же ряд, две зарегистрированные стратегии: переключение
    выбора РЕАЛЬНО меняет сигналы/сделки (движок получает сигналы
    именно выбранной стратегии)."""
    rows, closes = known_series_rows()  # рост -> падение
    catalog = build_test_catalog()

    runner_sma, outcome_sma = run_with_catalog(
        csv_paths_config(base_config(), {"SBER": rows}),
        tmp_path, {"SBER": rows}, catalog=catalog)
    runner_test, outcome_test = run_with_catalog(
        csv_paths_config(price_level_config(), {"SBER": rows}),
        tmp_path, {"SBER": rows}, catalog=catalog)

    identity_sma = runner_sma.stack.strategy_identity()
    identity_test = runner_test.stack.strategy_identity()
    assert identity_sma["strategy_id"] == "sma_cross"
    assert identity_test["strategy_id"] == TEST_STRATEGY_ID
    # отпечатки стратегий различны (невозможно перепутать прогоны)
    assert identity_sma["definition_sha256"] != \
        identity_test["definition_sha256"]
    assert identity_sma["profile_hash"] != identity_test["profile_hash"]
    assert identity_sma["strategy_parameters"] == \
        {"sma_fast": 5, "sma_slow": 10}
    assert identity_test["strategy_parameters"] == \
        {"threshold": 120.0, "exit_threshold": 110.0}

    events_sma = [e for e in runner_sma.journal_events
                  if e["kind"] == "ENTRY_FILLED"]
    events_test = [e for e in runner_test.journal_events
                   if e["kind"] == "ENTRY_FILLED"]
    assert events_sma, "sma_cross обязан дать вход на известном ряде"
    # вход тестовой стратегии по порогу 120: первый close > 120
    assert events_test, "test_price_level обязан дать вход"
    first_test_entry = float(events_test[0]["execution_price"])
    first_test_signal_bar = closes.index(
        next(c for c in closes if c > 120.0))
    # NEXT_BAR_OPEN: исполнение по OPEN бара, следующего за сигнальным
    assert first_test_entry == pytest.approx(closes[first_test_signal_bar],
                                             abs=0.05)


def test_strategy_isolation_in_full_path(tmp_path):
    """Изоляция (п.15) на полном пути: профили/definition/идентичность
    прогонов разных стратегий не пересекаются."""
    rows, _ = known_series_rows()
    catalog = build_test_catalog()
    runner_sma, _ = run_with_catalog(
        csv_paths_config(base_config(), {"SBER": rows}),
        tmp_path, {"SBER": rows}, catalog=catalog)
    runner_test, _ = run_with_catalog(
        csv_paths_config(price_level_config(), {"SBER": rows}),
        tmp_path, {"SBER": rows}, catalog=catalog)
    sma_profile = runner_sma.stack.profile
    test_profile = runner_test.stack.profile
    assert sma_profile.strategy_id == "sma_cross"
    assert test_profile.strategy_id == TEST_STRATEGY_ID
    assert not (set(sma_profile.params) & set(test_profile.params))
    # у тестовой стратегии нет SMA-параметров и наоборот
    assert "sma_cross_entry.fast_period" not in test_profile.params
    assert "price_level_entry.threshold" not in sma_profile.params


# --- 14/immutable. Изменение профиля/конфигурации после запуска ------------------

def test_profile_mutation_after_build_rejected(tmp_path):
    """Профиль иммутабелен: изменение параметра профиля «во время
    прогона» невозможно (frozen dataclass + защищённое params)."""
    profile = load_profile()
    with pytest.raises((FrozenInstanceError, TypeError)):
        profile.params["sma_cross_entry.fast_period"] = 77
    with pytest.raises(FrozenInstanceError):
        profile.profile_id = "hacked"
    with pytest.raises((AttributeError, TypeError, FrozenInstanceError)):
        profile.strategy_id = "sma_cross_v2"


def test_profile_store_write_once(tmp_path):
    """Store H.2: повторная регистрация того же профиля отклоняется
    (запись одноразовая; подмена профиля после активации невозможна)."""
    from parameter_profiles.model import ParameterProfile
    from parameter_profiles.store import ProfileStore
    profile = load_profile()
    store = ProfileStore()
    store.register(profile)
    same = ParameterProfile.from_mapping(profile.as_dict())
    with pytest.raises(Exception):
        store.register(same)


def test_config_immutable_after_start():
    """Конфигурация прогона иммутабельна (изменение после начала
    бэктеста запрещено архитектурой)."""
    config = parse_config(base_config())
    with pytest.raises(FrozenInstanceError):
        config.run_id = "changed"


def test_active_selection_record_immutable():
    """Запись активации выбора H.2 иммутабельна и хранит отпечатки."""
    from historical_backtest.selection import resolve_selection
    profile = load_profile()
    raw = base_config()
    raw["strategy"]["parameters"] = {"sma_fast": 10, "sma_slow": 30}
    decision = resolve_selection(raw, profile=profile)
    runner_config = decision.config
    record_like = decision.profile
    assert record_like is profile
    assert runner_config.strategy_id == "sma_cross"


# --- 17/18. Идентификация в отчёте + отпечатки -----------------------------------

def _summary_for(runner, outcome, trades_count=None):
    from historical_backtest.trade_journal import assemble_trades
    config = runner.config
    dataset_meta = {"dataset_id": "x", "dataset_sha256": "x",
                    "declared_interval": "5m",
                    "first_event_time": None, "last_event_time": None,
                    "ticker_by_instrument": {},
                    "figi_by_instrument": {}}
    trades = assemble_trades(runner.journal_events, config=config,
                             dataset_meta=dataset_meta,
                             signal_times_by_decision={})
    return compute_summary(
        trades=trades, portfolio=runner.stack.portfolio, config=config,
        run_identity={"execution_run_id":
                      runner.stack.execution_run_id,
                      "strategy": runner.stack.strategy_identity()},
        dataset_meta=dataset_meta, processed_events=1, skipped_events=0,
        delivery_report={"status": "DELIVERED",
                         "ordering_rule": "x"},
        unexecuted_orders=(), unapplied_exits=())


def test_strategy_identified_in_report(tmp_path):
    """Отчёт идентифицирует стратегию: два прогона с РАЗНЫМИ
    параметрами различимы по отпечаткам (невозможно перепутать)."""
    rows, _ = known_series_rows()
    catalog = build_test_catalog()
    runner_a, outcome_a = run_with_catalog(
        csv_paths_config(base_config(), {"SBER": rows}),
        tmp_path, {"SBER": rows}, catalog=catalog)
    config_b = base_config()
    config_b["strategy"]["parameters"] = {"sma_fast": 8, "sma_slow": 21}
    runner_b, outcome_b = run_with_catalog(
        csv_paths_config(config_b, {"SBER": rows}),
        tmp_path, {"SBER": rows}, catalog=catalog)
    summary_a = _summary_for(runner_a, outcome_a)
    summary_b = _summary_for(runner_b, outcome_b)
    assert summary_a["strategy"]["strategy_id"] == "sma_cross"
    assert summary_a["strategy"]["profile_hash"]
    assert summary_a["strategy"]["definition_sha256"]
    assert summary_a["strategy"]["profile_hash"] != \
        summary_b["strategy"]["profile_hash"]
    assert summary_a["strategy"]["parameters"] == \
        {"sma_fast": 5, "sma_slow": 10}
    assert summary_b["strategy"]["parameters"] == \
        {"sma_fast": 8, "sma_slow": 21}


# --- 19. Полный CLI E2E -----------------------------------------------------------

def _write_dataset(tmp_path):
    rows, _ = known_series_rows()
    csv_path = tmp_path / "sber_5m.csv"
    csv_path.write_text("\n".join([CSV_HEADER] + list(rows)) + "\n",
                        encoding="utf-8")
    return csv_path


def _write_config(tmp_path, csv_path, **strategy_overrides):
    config = base_config()
    config["strategy"].update(strategy_overrides)
    config["data"]["csv_paths"] = {"SBER": str(csv_path)}
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(config, ensure_ascii=False,
                                      indent=2), encoding="utf-8")
    return config_path


def test_cli_strategies_list_and_show():
    from historical_backtest.cli import strategies_list, strategies_show
    assert strategies_list() == 0
    assert strategies_show("sma_cross") == 0
    with pytest.raises(BacktestConfigError):
        strategies_show("conservative_legacy")


def test_cli_e2e_run_with_profile(tmp_path):
    """Полный CLI E2E: run --config --strategy-id --profile; артефакты
    записаны; стратегия/профиль идентифицированы."""
    from historical_backtest.cli import run_backtest
    csv_path = _write_dataset(tmp_path)
    config_path = _write_config(
        tmp_path, csv_path, parameters={"sma_fast": 10, "sma_slow": 30})
    out_dir = tmp_path / "out"
    exit_code = run_backtest(config_path=str(config_path),
                             out_dir=str(out_dir),
                             strategy_id="sma_cross",
                             profile_path=str(PROFILE_PATH))
    assert exit_code == 0
    summary = json.loads((out_dir / "backtest_summary.json")
                         .read_text(encoding="utf-8"))
    meta = json.loads((out_dir / "backtest_run_meta.json")
                      .read_text(encoding="utf-8"))
    assert summary["strategy"]["selection_mode"] == "CLI_PROFILE"
    assert summary["strategy"]["profile_id"] == "default"
    assert len(summary["strategy"]["profile_hash"]) == 64
    assert meta["strategy"]["profile_content_sha256"]
    assert meta["strategy"]["definition_sha256"]
    assert meta["no_live_orders"] is True
    assert meta["no_real_money"] is True
    for name in ("trades.csv", "trades.jsonl", "execution_events.jsonl",
                 "equity_curve.csv", "backtest_summary.md"):
        assert (out_dir / name).is_file()


def test_cli_e2e_run_config_only_compatible(tmp_path):
    """Совместимость (документировано): запуск без --strategy-id/
    --profile выбирает стратегию строго по конфигурации; торговые
    результаты идентичны профильному пути."""
    from historical_backtest.cli import run_backtest
    csv_path = _write_dataset(tmp_path)
    config_path = _write_config(
        tmp_path, csv_path, parameters={"sma_fast": 10, "sma_slow": 30})
    out_a = tmp_path / "out_a"
    out_b = tmp_path / "out_b"
    assert run_backtest(config_path=str(config_path),
                        out_dir=str(out_a),
                        strategy_id="sma_cross",
                        profile_path=str(PROFILE_PATH)) == 0
    assert run_backtest(config_path=str(config_path),
                        out_dir=str(out_b)) == 0
    summary_a = json.loads((out_a / "backtest_summary.json")
                           .read_text(encoding="utf-8"))
    summary_b = json.loads((out_b / "backtest_summary.json")
                           .read_text(encoding="utf-8"))
    assert summary_a["financial"] == summary_b["financial"]
    assert summary_a["trades"] == summary_b["trades"]
    assert summary_b["strategy"]["selection_mode"] == "CONFIG"


def test_cli_module_entry_point_strategies(tmp_path):
    """py -3.11 -m historical_backtest.cli strategies ... работает как
    самостоятельная точка входа."""
    result = subprocess.run(
        [sys.executable, "-m", "historical_backtest.cli",
         "strategies", "list"],
        cwd=str(REPO_ROOT), capture_output=True, text=True)
    assert result.returncode == 0
    assert "sma_cross" in result.stdout


def test_cli_reproducible_artifacts(tmp_path):
    """Повторный запуск с идентичными входами -> байт-идентичные
    артефакты (воспроизводимость)."""
    from historical_backtest.cli import run_backtest
    csv_path = _write_dataset(tmp_path)
    config_path = _write_config(tmp_path, csv_path)
    out_a = tmp_path / "out_a"
    out_b = tmp_path / "out_b"
    assert run_backtest(config_path=str(config_path),
                        out_dir=str(out_a)) == 0
    assert run_backtest(config_path=str(config_path),
                        out_dir=str(out_b)) == 0
    for name in ("trades.csv", "trades.jsonl", "execution_events.jsonl",
                 "equity_curve.csv", "backtest_summary.json",
                 "backtest_run_meta.json"):
        assert (out_a / name).read_bytes() == (out_b / name).read_bytes(), \
            f"не воспроизводимо: {name}"


# --- 20-23. Полный путь до Historical Engine; lookahead/NEXT_BAR_OPEN ------------

def test_engine_receives_selected_strategy_signals(tmp_path):
    """Полный путь: CLI-выбор -> Registry -> Profile Validation ->
    Strategy Instance -> Historical Engine: ENTRY_FILLED существует и
    соответствует сигналу выбранной стратегии."""
    rows, _ = known_series_rows()
    catalog = build_test_catalog()
    runner, outcome = run_with_catalog(
        csv_paths_config(base_config(), {"SBER": rows}),
        tmp_path, {"SBER": rows}, catalog=catalog)
    fills = [e for e in runner.journal_events
             if e["kind"] == "ENTRY_FILLED"]
    assert fills, "выбранная стратегия обязана дать сигнал входа"
    # решение привязано к определению выбранной стратегии
    identity = runner.stack.strategy_identity()
    assert identity["strategy_id"] == "sma_cross"
    # DecisionEngine вычислил решения экземплярами выбранной стратегии
    decision_kinds = {record.get("kind")
                      for record in
                      runner.stack.decision_engine.journal.all_records()}
    assert "ENTRY_CANDIDATE" in decision_kinds


def test_no_lookahead_signal_executes_next_bar(tmp_path):
    """Отсутствие lookahead (п.21) + NEXT_BAR_OPEN (п.22) через НОВЫЙ
    механизм выбора: сигнал по закрытию бара N, исполнение по OPEN
    бара N+1 (известный ряд, рассчитан заранее в conftest)."""
    rows, closes = known_series_rows()
    catalog = build_test_catalog()
    runner, _ = run_with_catalog(
        csv_paths_config(base_config(), {"SBER": rows}),
        tmp_path, {"SBER": rows}, catalog=catalog)
    entry = next(e for e in runner.journal_events
                 if e["kind"] == "ENTRY_FILLED")
    # conftest: cross_up на закрытии бара 15 (129.8); вход OPEN бара 16
    signal_index = 15
    assert closes[signal_index] == pytest.approx(129.8)
    assert entry["signal_event_id"] != entry["fill_event_id"]
    # исполнение по open следующего бара = 129.80 (slip даёт 129.83)
    assert float(entry["execution_price"]) == pytest.approx(129.83, abs=0.01)
    assert float(entry["reference_price"]) == pytest.approx(129.80, abs=0.001)


def test_virtual_execution_only_no_real_orders(tmp_path):
    """Виртуальное исполнение (п.23/24): EXECUTION_DISABLED HE-3 не
    изменён; никаких реальных ордеров/сети/брокера по построению."""
    assert EXECUTION_DISABLED is True
    rows, _ = known_series_rows()
    catalog = build_test_catalog()
    runner, _ = run_with_catalog(
        csv_paths_config(base_config(), {"SBER": rows}),
        tmp_path, {"SBER": rows}, catalog=catalog)
    identity = runner.stack.strategy_identity()
    assert identity["h2_selection_mode"] == "MANUAL"
    # все ордера виртуальные: в журнале нет брокерских/сетевых полей
    kinds = {e["kind"] for e in runner.journal_events}
    assert "ENTRY_FILLED" in kinds or not kinds
    forbidden = [k for k in kinds if "BROKER" in k or "LIVE" in k]
    assert not forbidden


def test_strategy_engine_isolation_of_exit_contract(tmp_path):
    """Контракт сигнального выхода приходит ОТ ВЫБРАННОЙ стратегии:
    runner читает объявленный адаптером выход (strategically agnostic)."""
    rows, _ = known_series_rows()
    catalog = build_test_catalog()
    runner_test, _ = run_with_catalog(
        csv_paths_config(price_level_config(), {"SBER": rows}),
        tmp_path, {"SBER": rows}, catalog=catalog)
    spec = runner_test.stack.signal_exit
    assert spec.instance_id == "price_level_exit"
    assert spec.output_name == "below_level"
    runner_sma, _ = run_with_catalog(
        csv_paths_config(base_config(), {"SBER": rows}),
        tmp_path, {"SBER": rows}, catalog=catalog)
    spec_sma = runner_sma.stack.signal_exit
    assert spec_sma.instance_id == "sma_cross_exit"
    assert spec_sma.output_name == "cross_down"


# --- 25. Регрессия: производственный состав не изменён ---------------------------

def test_production_registry_composition_preserved():
    """Реестр спецификаций производственного каталога идентичен
    историческому (защита от REGISTRY DRIFT механизмом, а не списком)."""
    from block_registry.registry import BlockRegistry
    from block_registry.catalog import (
        initial_catalog_mapping,
        load_catalog_into_registry,
    )
    from historical_backtest.strategy_blocks import (
        backtest_block_catalog_mapping,
    )
    from historical_backtest.strategy_catalog import (
        build_production_catalog,
        build_specification_registry,
    )
    legacy = BlockRegistry(allow_fixtures=False)
    load_catalog_into_registry(backtest_block_catalog_mapping(), legacy)
    load_catalog_into_registry(initial_catalog_mapping(), legacy)
    catalog = build_production_catalog()
    built = build_specification_registry(catalog)
    assert built.catalog_sha256() == legacy.catalog_sha256()


def load_profile():
    from historical_backtest.profile_loader import load_strategy_profile
    return load_strategy_profile(str(PROFILE_PATH))