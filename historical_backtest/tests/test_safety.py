# historical_backtest/tests/test_safety.py
# Тесты безопасности (ТЗ §12.6 + Gate 8):
#   * отсутствие брокерских вызовов/сети/реальных ордеров (AST-скан);
#   * отсутствие изменения исходных данных (SHA-256 до/после);
#   * EXECUTION_DISABLED существующего HE-3 не обходится и не изменяется;
#   * отсутствие автоматической активации боевого режима;
#   * отсутствие импорта/вызова боевых Tinkoff order/cancel API;
#   * детерминированность (без UUID/случайности/wall-clock в коде
#     торговых решений).
#
# Только stdlib.

import ast
import hashlib
import json
import os
import re
from pathlib import Path

import pytest

import historical_backtest

from conftest import (
    base_config,
    csv_paths_config,
    known_series_rows,
    run_config,
)

PKG_DIR = Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HISTORICAL_ENGINE_DIR = PKG_DIR.parent / "historical_engine"

FORBIDDEN_IMPORT_PATTERNS = (
    "socket", "ssl", "requests", "urllib.request", "urllib3", "http.client",
    "ftplib", "telnetlib", "smtplib", "asyncio", "threading", "multiprocessing",
    "tinkoff", "grpc", "telegram", "websocket",
)

FORBIDDEN_ATTR_PATTERNS = (
    "tinkoff_invest", "TinkoffClient", "place_order", "post_order",
    "cancel_order", "orders_post", "broker", "requests.get",
    "requests.post", "urlopen", "socket.socket",
)


def package_python_files():
    for path in sorted(PKG_DIR.glob("*.py")):
        yield path
    for path in sorted((PKG_DIR / "tests").glob("*.py")):
        if path.name != "test_safety.py":
            yield path


def test_no_network_broker_imports_in_package():
    """AST-скан: в коде пакета нет сетевых/брокерских/потоковых
    импортов (прецедент historical_engine/tests/test_safety.py)."""
    violations = []
    for path in package_python_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    if any(root == pattern.split(".")[0]
                           for pattern in FORBIDDEN_IMPORT_PATTERNS):
                        violations.append((path.name, alias.name))
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if any(module == pattern or
                       module.startswith(pattern + ".")
                       for pattern in FORBIDDEN_IMPORT_PATTERNS):
                    violations.append((path.name, module))
    assert violations == []


def test_no_broker_api_identifiers_in_source():
    """В исходниках пакета нет боевых брокерских идентификаторов
    (place_order/cancel_order/Tinkoff/urlopen и т.п.)."""
    violations = []
    for path in package_python_files():
        text = path.read_text(encoding="utf-8")
        for pattern in FORBIDDEN_ATTR_PATTERNS:
            if re.search(r"\b" + re.escape(pattern) + r"\b", text):
                violations.append((path.name, pattern))
    assert violations == []


def test_no_random_uuid_wallclock_in_package_code():
    """Торговая логика без системного времени/случайности/UUID
    (ТЗ §6: запрещено использовать системное текущее время для
    торговых решений)."""
    violations = []
    forbidden_calls = {"uuid.uuid4", "random.random", "time.time",
                       "datetime.now", "datetime.utcnow",
                       "datetime.today"}
    for path in package_python_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                target = node.func
                dotted = ""
                if isinstance(target, ast.Attribute):
                    base = target.value
                    if isinstance(base, ast.Name):
                        dotted = f"{base.id}.{target.attr}"
                    elif isinstance(base, ast.Attribute):
                        dotted = f"{base.attr}.{target.attr}"
                elif isinstance(target, ast.Attribute):
                    dotted = target.attr
                if dotted in forbidden_calls:
                    violations.append((path.name, dotted))
    assert violations == []


def test_execution_disabled_contract_intact(sample_dataset):
    """EXECUTION_DISABLED существующего HE-3 остаётся True; защитный
    флаг переэкспортирован и не обходится (Gate 8)."""
    from historical_engine.virtual_integration import EXECUTION_DISABLED
    assert EXECUTION_DISABLED is True
    assert historical_backtest.EXECUTION_DISABLED is True
    # стек бэктестера НЕ вызывает VirtualIntegrationBuilder /
    # VirtualHistoryRunner (AST-проверка, комментарии не учитываются)
    source_path = PKG_DIR / "runtime_wiring.py"
    tree = ast.parse(source_path.read_text(encoding="utf-8"))
    used_names = {node.func.id for node in ast.walk(tree)
                  if isinstance(node, ast.Call)
                  and isinstance(node.func, ast.Name)}
    assert "VirtualIntegrationBuilder" not in used_names
    assert "VirtualHistoryRunner" not in used_names
    assert "VirtualRunConfig" not in used_names
    # и не импортирует fixture-каталог HE-3
    text = source_path.read_text(encoding="utf-8")
    assert "RUNTIME_TEST_EXECUTORS" not in text


def test_source_csv_not_modified_by_run(tmp_path):
    """Исходные данные не изменяются: SHA-256 файлов до и после прогона
    совпадают (READ ONLY DATA)."""
    rows, closes = known_series_rows()
    from conftest import build_dataset, write_csv
    csv_path = tmp_path / "sber_5m.csv"
    write_csv(csv_path, rows)
    sha_before = hashlib.sha256(csv_path.read_bytes()).hexdigest()
    config = base_config()
    config["data"]["csv_paths"] = {"SBER": str(csv_path)}
    from historical_backtest.config import parse_config
    from historical_backtest.runner import BacktestRunner
    dataset = build_dataset(tmp_path, {"SBER": rows})
    runner = BacktestRunner(config=parse_config(config), dataset=dataset)
    runner.run()
    sha_after = hashlib.sha256(csv_path.read_bytes()).hexdigest()
    assert sha_before == sha_after


def test_no_real_orders_possible(tmp_path):
    """Реальные ордера невозможны: исполнение только виртуальное
    (ExecutionEngine + VPM на исторических данных), никаких брокерских
    адаптеров в стеке."""
    rows, closes = known_series_rows()
    config = base_config()
    runner, outcome, _ = run_config(csv_paths_config(config, {"SBER": rows}),
                                    tmp_path, {"SBER": rows})
    stack = runner.stack
    # конфигурация исполнения — виртуальная
    assert stack.execution_config.execution_enabled is True
    assert stack.execution_config.price_event_kinds == ("BAR_CLOSED",)
    # никаких объектов брокера/сети в стеке
    for attribute in dir(stack):
        value = getattr(stack, attribute)
        type_name = type(value).__name__.lower()
        assert "broker" not in type_name
        assert "tinkoff" not in type_name
        assert "session" not in type_name
    # ордера — только виртуальные VirtualOrder
    from virtual_execution.models import VirtualOrder
    for record in stack.engine.journal.records_of_kind("order_created"):
        order = record["payload"]["order"]
        assert order["execution_config_sha256"]


def test_config_cannot_enable_live_mode(tmp_path):
    """Конфигурация не содержит полей активации боевого режима: схема
    отклоняет неизвестные поля торговых блоков (fail-closed)."""
    from historical_backtest.config import parse_config
    from historical_backtest.errors import BacktestConfigError
    config = base_config()
    config["live_trading"] = True
    config["execution"]["broker"] = "tinkoff"
    with pytest.raises(BacktestConfigError):
        parse_config(config)


def test_dataset_rejections_fail_closed(tmp_path):
    """Дефектный набор (нарушение времени) отклоняется принятым
    HistoricalDataSource — запуск невозможен с понятной ошибкой."""
    rows, closes = known_series_rows()
    rows = list(rows)
    rows[5] = rows[4]  # дубликат времени -> non_increasing_event_time
    config = base_config()
    from historical_backtest.cli import load_dataset
    from historical_backtest.errors import BacktestDataError
    from historical_backtest.config import parse_config
    from conftest import write_csv
    csv_path = tmp_path / "sber_5m.csv"
    write_csv(csv_path, rows)
    config["data"]["csv_paths"] = {"SBER": str(csv_path)}
    with pytest.raises(BacktestDataError):
        load_dataset(parse_config(config))


def test_report_no_system_time_fields(tmp_path):
    """В артефактах прогона нет wall-clock полей (детерминизм): повторный
    прогон даёт бит-в-бит одинаковый summary.json, кроме разрешённых
    полей-ссылок."""
    rows, closes = known_series_rows()
    config = base_config()
    hashes = []
    from historical_backtest.trade_journal import assemble_trades
    from historical_backtest.report import compute_summary, \
        write_summary_json
    for _ in range(2):
        runner, outcome, _ = run_config(
            csv_paths_config(dict(config), {"SBER": rows}),
            tmp_path, {"SBER": rows})
        trades = assemble_trades(runner.journal_events,
                                 config=outcome.config,
                                 dataset_meta={"dataset_id": "ds",
                                               "dataset_sha256": "sha",
                                               "ticker_by_instrument": {},
                                               "figi_by_instrument": {}},
                                 signal_times_by_decision={})
        summary = compute_summary(
            trades=trades, portfolio=runner.stack.portfolio,
            config=outcome.config,
            run_identity={"execution_run_id":
                          runner.stack.execution_run_id},
            dataset_meta={"dataset_id": "ds", "dataset_sha256": "sha",
                          "declared_interval": "5m",
                          "first_event_time": "",
                          "last_event_time": "",
                          "ticker_by_instrument": {},
                          "figi_by_instrument": {}},
            processed_events=outcome.processed_events,
            skipped_events=outcome.skipped_events,
            delivery_report={"status": "DELIVERED", "ordering_rule": ""},
            unexecuted_orders=outcome.unexecuted_orders,
            unapplied_exits=outcome.unapplied_exits)
        digest = hashlib.sha256(json.dumps(
            summary, sort_keys=True, ensure_ascii=False).encode(
            "utf-8")).hexdigest()
        hashes.append(digest)
    assert hashes[0] == hashes[1]
