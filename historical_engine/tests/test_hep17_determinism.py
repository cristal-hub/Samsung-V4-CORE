# historical_engine/tests/test_hep17_determinism.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P17 DETERMINISM & REPRODUCIBILITY
# (§10 ТЗ HE-P17): воспроизводимость полного исторического прогона.
#
# ДОКАЗЫВАЕМЫЕ СВЯЗИ:
#   D1  два последовательных прогона ОДНОЙ сборки-конфигурации (новые
#       сборки, тот же процесс) — бит-в-бит идентичные результат,
#       DeliveryReport и контрольные точки Ledger;
#   D2  одинаковые данные в РАЗНЫХ временных каталогах — бит-в-бит
#       идентичный результат (независимость от путей);
#   D3  перестановка порядка spec'ов инструментов при загрузке —
#       идентичный dataset_sha256 и результат (канонический порядок
#       по FIGI; порядок подачи не входит в детерминанты);
#   D4  отсутствие недетерминированных полей в бизнес-результате:
#       DeliveryReport/DeliveryRecord и канонический результат HE-4
#       не содержат системного времени/случайных значений; повторный
#       сбор (без перезапуска pipeline) даёт тот же result_sha256.
#
# Все прогоны — РЕАЛЬНЫЕ production-компоненты (HE-1..HE-4 + H7.4);
# fixture-данные — синтетические CSV conftest HE-1 (tmp_path).
import dataclasses
import json

import pytest

from historical_engine.results import HistoricalRunResultsCollector, \
    HistoricalRunSources
from historical_engine.virtual_integration import (
    VirtualHistoryRunner,
    VirtualIntegrationBuilder,
)

from conftest import FIGI_A, FIGI_B, TICKER_A, TICKER_B, make_spec, \
    synthetic_rows, write_csv

# импортируем сборщики контура из модуля E2E-тестов (одна каноническая
# конфигурация контура на весь этап HE-P17)
from test_hep17_end_to_end_integration import build_config, build_dataset

import validators.canonical as canonical


def _run_and_collect(source, data_dir, *, run_id, rows=8):
    data_dir.mkdir(parents=True, exist_ok=True)
    dataset = build_dataset(source, data_dir, rows=rows)
    integration = VirtualIntegrationBuilder().build(
        build_config(dataset, run_id=run_id))
    runner = VirtualHistoryRunner(integration)
    report = runner.run()
    assert report.status == "DELIVERED"
    runner.finalize_audit()
    sources = HistoricalRunSources.from_virtual_integration(
        dataset=dataset, delivery_report=report, integration=integration)
    result = HistoricalRunResultsCollector().collect(sources)
    checkpoint = integration.ledger.checkpoint()
    return {
        "delivery": dataclasses.asdict(report),
        "result_sha256": result.result_sha256,
        "result_payload": result.as_dict(),
        "ledger_chain_count": len(integration.ledger.audit_records()),
        "checkpoint_audit_sha256": checkpoint.audit_sha256,
        "journal_digests": {
            layer: journal.digest()
            for layer, journal
            in integration.layer_journals.items()},
    }


# === D1: два последовательных прогона — бит-в-бит идентичны ==============

def test_hep17_d1_two_consecutive_runs_identical(source, data_dir):
    first = _run_and_collect(source, data_dir / "a",
                             run_id="run_hep17_d1")
    second = _run_and_collect(source, data_dir / "b",
                              run_id="run_hep17_d1")
    assert first["delivery"] == second["delivery"]
    assert first["result_sha256"] == second["result_sha256"]
    assert first["checkpoint_audit_sha256"] == \
        second["checkpoint_audit_sha256"]
    assert first["journal_digests"] == second["journal_digests"]


# === D3: перестановка spec-порядка не влияет ==============================

def test_hep17_d3_spec_order_permutation_identical(source, data_dir):
    rows = synthetic_rows(6)
    #Dataset A: (a.csv, b.csv); Dataset B: (b.csv, a.csv) — порядок
    # подачи spec'ов обратный, содержимое файлов побайтно то же.
    for name in ("a.csv", "b.csv"):
        write_csv(data_dir / name, rows=rows)
    specs_a = [make_spec(data_dir, figi=FIGI_A, ticker=TICKER_A,
                         filename="a.csv"),
               make_spec(data_dir, figi=FIGI_B, ticker=TICKER_B,
                         filename="b.csv")]
    specs_b = [make_spec(data_dir, figi=FIGI_B, ticker=TICKER_B,
                         filename="b.csv"),
               make_spec(data_dir, figi=FIGI_A, ticker=TICKER_A,
                         filename="a.csv")]
    dataset_a = source.load(specs_a)
    dataset_b = source.load(specs_b)
    assert dataset_a.manifest.dataset_sha256 == \
        dataset_b.manifest.dataset_sha256
    integration_a = VirtualIntegrationBuilder().build(
        build_config(dataset_a, run_id="run_hep17_d3"))
    integration_b = VirtualIntegrationBuilder().build(
        build_config(dataset_b, run_id="run_hep17_d3"))
    report_a = VirtualHistoryRunner(integration_a).run()
    report_b = VirtualHistoryRunner(integration_b).run()
    assert dataclasses.asdict(report_a) == dataclasses.asdict(report_b)


# === D2: разные временные каталоги — идентичный результат ================
# (в конкуфте HE-1 tmp_path уникален на каждый тест/запуск; два
# подкаталога внутри одного tmp_path模拟 РАЗНЫЕ каталоги данных.)

def test_hep17_d2_different_directories_identical(source, data_dir):
    first = _run_and_collect(source, data_dir / "dir_one",
                             run_id="run_hep17_d2")
    second = _run_and_collect(source, data_dir / "dir_two",
                              run_id="run_hep17_d2")
    assert first["result_payload"] == second["result_payload"]
    assert first["delivery"]["dataset_sha256"] == \
        second["delivery"]["dataset_sha256"]
    # ВАЖНО: result не содержит путей машины — сравнение канонического
    # payload не должно зависеть от каталога данных
    assert json.dumps(first["result_payload"], sort_keys=True) == \
        json.dumps(second["result_payload"], sort_keys=True)


# === D4: сбор без перезапуска — тот же result_sha256 ======================

def test_hep17_d4_recollection_same_sha(source, data_dir):
    dataset = build_dataset(source, data_dir, rows=8)
    integration = VirtualIntegrationBuilder().build(
        build_config(dataset, run_id="run_hep17_d4"))
    runner = VirtualHistoryRunner(integration)
    report = runner.run()
    runner.finalize_audit()
    sources = HistoricalRunSources.from_virtual_integration(
        dataset=dataset, delivery_report=report, integration=integration)
    first = HistoricalRunResultsCollector().collect(sources)
    second = HistoricalRunResultsCollector().collect(sources)
    assert first.result_sha256 == second.result_sha256
    # канонизация результата детерминирована (canonical_json)
    payload = first.as_dict()
    assert canonical.canonical_sha256(
        {k: v for k, v in payload.items() if k != "result_sha256"}) == \
        first.result_sha256


# === D5: DeliveryReport/result не содержат системного времени ============

def test_hep17_d5_no_wallclock_in_business_result(source, data_dir):
    collected = _run_and_collect(source, data_dir, run_id="run_hep17_d5")
    delivery = collected["delivery"]
    # закрытый набор полей DeliveryReport: ни одно не является
    # системным временем (только исторические метки данных)
    assert set(delivery.keys()) == {
        "status", "dataset_sha256", "bindings", "execution_run_id",
        "stream_epoch", "source_label", "ordering_rule",
        "prepared_event_count", "delivered_count", "first_event_time",
        "last_event_time", "clock_final_time", "stop_error",
        "rejected_event_id", "rejected_reason_codes", "events",
    }
    result_payload = collected["result_payload"]
    text = json.dumps(result_payload, sort_keys=True, default=str)
    # канонический результат не несёт wall-clock-полей
    for banned in ("wall_clock", "system_time", "created_at_utc",
                   "timestamp_utc", "processing_wall"):
        assert banned not in text
