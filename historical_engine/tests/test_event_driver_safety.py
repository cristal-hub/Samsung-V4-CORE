# historical_engine/tests/test_event_driver_safety.py
# SAMSUNG V4 — HISTORICAL ENGINE, TASK HE-2. Безопасность (ТЗ §12.G),
# интеграция с существующим runtime и fail-closed доставки (ТЗ §12.E).
#
# Структурные проверки event_driver.py (AST):
#   * никаких broker/live/network импортов и вызовов;
#   * никаких системных часов (datetime.now/time.time/monotonic);
#   * никакой случайности (random/uuid), потоков, subprocess;
#   * никаких файловых записей;
#   * никакой автоматической активации execution.
#
# Интеграционные проверки — ТОЛЬКО реальные существующие компоненты
# runtime (SequentialEventLoop + EventDispatcher H.5) и контракты
# ExecutionCompositionRoot / ExecutionConfig (сигнатурно, без сборки
# виртуальной композиции: исполнение НЕ активируется, ТЗ §8).

import ast
import dataclasses
import inspect
import os

import pytest

from historical_engine.clock import (
    ClockBackwardAdvanceError,
    SimulationClock,
)
from historical_engine.event_driver import (
    EventDriverClockError,
    EventDriverDeliveryError,
    EventDriverRuntimeRejectionError,
    HistoricalEventDriver,
)
from runtime_orchestration.dispatcher import EventDispatcher
from runtime_orchestration.errors import DISPATCH_REASON_NO_INSTANCE_FOR_KEY
from runtime_orchestration.bar_source import InMemoryBarSource
from runtime_orchestration.event_loop import SequentialEventLoop
from runtime_orchestration.instrument_directory import InstrumentDirectory
from runtime_orchestration.run_registry import ExecutionRunRegistry
from strategy_runtime.events import RuntimeEventType
from conftest import (
    FIGI_A,
    TICKER_A,
    make_spec,
    synthetic_rows,
    write_csv,
)

INST_A = "inst_a"

_DRIVER_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "event_driver.py")

_FORBIDDEN_MODULES = {
    "socket", "ssl", "urllib", "http", "requests", "ftplib", "smtplib",
    "subprocess", "multiprocessing", "threading", "asyncio", "random",
    "uuid", "secrets", "time", "datetime", "pathlib", "tempfile",
    "shutil", "pickle", "ctypes",
}
_FORBIDDEN_ATTR_CALLS = {
    "now", "utcnow", "time", "monotonic", "perf_counter", "sleep",
    "urlopen", "system", "popen", "remove", "unlink", "rmdir", "mkdir",
    "write_text", "write_bytes", "makedirs", "getenv", "environ",
}
_FORBIDDEN_NAME_HINTS = (
    "live_order", "place_order", "submit_order", "cancel_order",
    "requests.", "urllib.", "http://", "https://",
)


def _driver_source() -> str:
    with open(_DRIVER_PATH, "r", encoding="utf-8") as handle:
        return handle.read()


# --- G. структурная безопасность (AST) ---------------------------------------------

def test_no_forbidden_module_imports():
    tree = ast.parse(_driver_source())
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                assert root not in _FORBIDDEN_MODULES, alias.name
        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".")[0]
            assert root not in _FORBIDDEN_MODULES, node.module


def test_no_wall_clock_random_io_or_network_calls():
    tree = ast.parse(_driver_source())
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Attribute):
                assert func.attr not in _FORBIDDEN_ATTR_CALLS, \
                    f"запрещённый вызов атрибута: {func.attr}"
            elif isinstance(func, ast.Name):
                assert func.id not in {"open", "eval", "exec", "compile",
                                       "__import__", "input"}, func.id


def test_no_broker_live_or_activation_hints():
    source = _driver_source().lower()
    for hint in _FORBIDDEN_NAME_HINTS:
        assert hint not in source, hint


def test_no_file_write_operations():
    """AST-скан: ни одного вызова записи (write/flush на файлах); сам
    тест читает event_driver.py только на чтение."""
    tree = ast.parse(_driver_source())
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and \
                isinstance(node.func, ast.Attribute) and \
                node.func.attr in {"write", "writelines", "flush",
                                   "truncate"}:
            raise AssertionError(
                f"запрещённый вызов записи: {node.func.attr}")


# --- интеграция: реальный SequentialEventLoop + EventDispatcher --------------------

class RecordingSink:
    def __init__(self, loop=None) -> None:
        self.batches = []
        self.events = []
        self.loop_results = []
        self._loop = loop

    def __call__(self, batch):
        self.batches.append(tuple(batch))
        self.events.extend(batch)
        if self._loop is None:
            return None
        result = self._loop.run(tuple(batch))
        self.loop_results.append(result)
        return result


def build_dataset(source, data_dir):
    path = data_dir / "a.csv"
    write_csv(path, rows=synthetic_rows(2))
    return source.load([make_spec(data_dir, figi=FIGI_A, ticker=TICKER_A,
                                  filename="a.csv")])


def make_driver(dataset, sink, *, clock=None) -> HistoricalEventDriver:
    directory = InstrumentDirectory()
    directory.bind(figi=FIGI_A, ticker=TICKER_A, instrument_id=INST_A)
    return HistoricalEventDriver(
        dataset=dataset, clock=clock or SimulationClock(),
        runtime_sink=sink,
        instrument_directory=directory,
        execution_run_id="run_he2_safe")


def test_delivery_through_real_sequential_event_loop_and_dispatcher(
        source, data_dir):
    """КОРРЕКЦИЯ HE-2-A, сценарий A: реальная штатная цепочка runtime
    SequentialEventLoop -> EventDispatcher, получатель не
    зарегистрирован. Runtime честно возвращает
    NO_INSTANCE_FOR_KEY; драйвер ОБЯЗАН распознать отказ обработки:
    первый event передан, прогон останавливается, статус НЕ DELIVERED,
    второе событие НЕ передаётся, повторной доставки нет."""
    dataset = build_dataset(source, data_dir)
    sink = RecordingSink()
    sink._loop = SequentialEventLoop(
        dispatcher=EventDispatcher(instances={},
                                   run_registry=ExecutionRunRegistry()))
    driver = make_driver(dataset, sink)
    with pytest.raises(EventDriverRuntimeRejectionError) as excinfo:
        driver.run()
    # первый event передан в реальный runtime, ровно одна попытка:
    assert len(sink.batches) == 1
    assert len(sink.loop_results) == 1
    outcome = sink.loop_results[0].outcomes[0]
    assert outcome.reason_code == DISPATCH_REASON_NO_INSTANCE_FOR_KEY
    assert sink.loop_results[0].has_failures
    # типизированный отказ несёт reason_code runtime:
    assert excinfo.value.reason_codes == \
        (DISPATCH_REASON_NO_INSTANCE_FOR_KEY,)
    assert excinfo.value.event_id == sink.batches[0][0].event_id
    # честный частичный отчёт: НЕ DELIVERED, ни одно событие не засчитано
    report = driver.report
    assert report.status == "STOPPED_RUNTIME_REJECTION"
    assert report.delivered_count == 0
    assert len(report.events) == 0  # 2 подготовлено, 0 обработано без отказа
    assert report.prepared_event_count == 2
    assert report.rejected_event_id == sink.batches[0][0].event_id
    assert report.rejected_reason_codes == \
        (DISPATCH_REASON_NO_INSTANCE_FOR_KEY,)
    assert report.stop_error is not None
    assert "повтор не выполняется" in report.stop_error


def test_sink_exception_fails_closed_no_retry(source, data_dir):
    """Ошибка передачи в runtime: поток остановлен, повтор НЕ
    выполняется, ложного статуса DELIVERED нет, частичный отчёт
    честен (ТЗ §9)."""
    dataset = build_dataset(source, data_dir)
    attempts = []

    class FailingSink:
        def __call__(self, batch):
            attempts.append(batch[0].event_id)
            if len(attempts) >= 2:
                raise RuntimeError("runtime недоступен (симуляция)")

    driver = make_driver(dataset, FailingSink())
    with pytest.raises(EventDriverDeliveryError):
        driver.run()
    assert len(attempts) == 2  # вторая попытка была, третьей нет
    report = driver.report
    assert report.status == "STOPPED_DELIVERY_ERROR"
    assert report.delivered_count == 1
    assert report.stop_error is not None
    assert "повтор не выполняется" in report.stop_error


def test_clock_failure_fails_closed_event_not_delivered(source, data_dir):
    """Отказ clock: событие НЕ передаётся в runtime (ТЗ §6), статус
    честный STOPPED_CLOCK_ERROR."""
    dataset = build_dataset(source, data_dir)

    class FailingClock(SimulationClock):
        def advance_to(self, event_time) -> None:
            raise ClockBackwardAdvanceError("симуляция отказа clock")

    sink = RecordingSink()
    driver = make_driver(dataset, sink, clock=FailingClock())
    with pytest.raises(EventDriverClockError):
        driver.run()
    assert len(sink.events) == 0  # ни одно событие не передано
    report = driver.report
    assert report.status == "STOPPED_CLOCK_ERROR"
    assert report.delivered_count == 0
    assert report.clock_final_time is None


# --- совместимость с ExecutionCompositionRoot (сигнатурно; без сборки) ------------

def test_composition_root_run_signature_compatible():
    """Штатная точка входа ExecutionCompositionRoot.run(batch, *,
    mode='interleaved') совместима с контрактом sink драйвера (один
    позиционный аргумент — последовательность событий); режим по
    умолчанию — штатный interleaved. Исполнение НЕ активируется:
    ExecutionConfig.execution_enabled по умолчанию False."""
    from virtual_execution.composition import ExecutionCompositionRoot
    from virtual_execution.models import ExecutionConfig
    signature = inspect.signature(ExecutionCompositionRoot.run)
    parameters = list(signature.parameters.values())
    assert parameters[1].name == "batch"
    assert parameters[1].kind in (inspect.Parameter.POSITIONAL_OR_KEYWORD,
                                  inspect.Parameter.POSITIONAL_ONLY)
    assert signature.parameters["mode"].default == "interleaved"
    execution_default = {field.name: field.default
                         for field in dataclasses.fields(ExecutionConfig)}
    assert execution_default["execution_enabled"] is False


def test_session_events_off_by_default_bar_closed_only(source, data_dir):
    """HE-2 формирует и передаёт ТОЛЬКО BAR_CLOSED (ТЗ §7): штатный
    источник собирается с open_session=False/close_session=False,
    сессионных событий в потоке нет ни при каких параметрах драйвера."""
    dataset = build_dataset(source, data_dir)
    sink = RecordingSink()
    make_driver(dataset, sink).run()
    assert all(event.event_type is RuntimeEventType.BAR_CLOSED
               for event in sink.events)
    # Способность источника к сессионным событиям существует в runtime,
    # но драйвер её не предоставляет (минимальная поверхность ТЗ §7):
    directory = InstrumentDirectory()
    directory.bind(figi=FIGI_A, ticker=TICKER_A, instrument_id=INST_A)
    sessioned = InMemoryBarSource(
        instrument_id=INST_A, execution_run_id="run_he2_safe",
        open_session=True, close_session=True)
    sessioned.load_bars([bar.to_bar_entry()
                         for bar in dataset.bars(FIGI_A)])
    kinds = [event.event_type for event in sessioned.events()]
    assert RuntimeEventType.SESSION_STARTED in kinds
    assert RuntimeEventType.SESSION_ENDED in kinds
