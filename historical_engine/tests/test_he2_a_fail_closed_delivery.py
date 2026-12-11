# historical_engine/tests/test_he2_a_fail_closed_delivery.py
# SAMSUNG V4 — HISTORICAL ENGINE, TASK HE-2-A. CORRECTION A:
# fail-closed runtime delivery (ТЗ HE-2-A §4).
#
# Драйвер обязан различать: (1) событие передано sink; (2) sink принял
# событие; (3) runtime ОБРАБОТАЛ событие без отказа. Возвращённый sink'ом
# результат штатного runtime проверяется ПО СУЩЕСТВУЮЩИМ публичным
# контрактам: EventLoopResult/DispatchOutcome (H.5 event_loop.py:90-98,
# dispatcher.py:65-86, закрытый словарь reason_code) и
# ExecutionEngineResult (H.7.5 models.py:613-629). Никаких выдуманных
# полей и приватных API; отрицательный результат = STOPPED_
# RUNTIME_REJECTION (не DELIVERED), следующие события не передаются,
# повторов нет. Sink, возвращающий None, сохраняет семантику приёма
# HE-2 (допустимые простые sink-адаптеры не ломаются).

import pytest

from historical_engine.clock import SimulationClock
from historical_engine.event_driver import (
    EventDriverDeliveryError,
    EventDriverRuntimeRejectionError,
    HistoricalEventDriver,
)
from runtime_orchestration.dispatcher import (
    DISPATCH_REASON_NO_INSTANCE_FOR_KEY,
    REASON_CODE_H3_REJECTED,
    REASON_CODE_OK,
    DispatchOutcome,
    EventDispatcher,
)
from runtime_orchestration.event_loop import EventLoopResult, SequentialEventLoop
from runtime_orchestration.errors import DISPATCH_REASON_NO_ACTIVE_TARGET
from runtime_orchestration.instrument_directory import InstrumentDirectory
from runtime_orchestration.run_registry import ExecutionRunRegistry
from virtual_execution.models import ExecutionEngineResult
from conftest import (
    FIGI_A,
    TICKER_A,
    make_spec,
    synthetic_rows,
    write_csv,
)

INST_A = "inst_a"


class RecordingSink:
    """Простой sink (возвращает None) — допустимый пользовательский
    адаптер, совместимый с HE-2."""

    def __init__(self) -> None:
        self.batches = []
        self.events = []
        self.loop_results = []
        self._loop = None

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


def make_driver(dataset, sink) -> HistoricalEventDriver:
    directory = InstrumentDirectory()
    directory.bind(figi=FIGI_A, ticker=TICKER_A, instrument_id=INST_A)
    return HistoricalEventDriver(
        dataset=dataset, clock=SimulationClock(),
        runtime_sink=sink,
        instrument_directory=directory,
        execution_run_id="run_he2_a")


def ok_outcome(instance_id="rti_synthetic") -> DispatchOutcome:
    """Штатный DispatchOutcome успешной доставки (публичный
    frozen-dataclass H.5; поля — только по контракту)."""
    return DispatchOutcome(
        runtime_instance_id=instance_id, accepted=True, kind="event",
        state_version_after=1, stream_epoch_after=1,
        reason_code=REASON_CODE_OK, error=None)


def rejected_outcome(reason_code: str) -> DispatchOutcome:
    return DispatchOutcome(
        runtime_instance_id=None, accepted=False, kind=None,
        state_version_after=None, stream_epoch_after=None,
        reason_code=reason_code, error=f"отказ: {reason_code}")


def engine_result(event_id: str, *, halted: bool = False,
                  include_event: bool = True) -> ExecutionEngineResult:
    """Штатный ExecutionEngineResult (публичный frozen-dataclass H.7.5)."""
    return ExecutionEngineResult(
        mode="interleaved",
        delivered=(event_id,) if include_event else (),
        walked=1, orders_created=0, fills_created=0, fills_applied=0,
        orders_cancelled=0, orders_not_created=0,
        execution_blocked_count=0, resets=(), reactivations=(),
        halted=halted, halt_reason="симуляция останова" if halted else None)


# --- A. реальный runtime: получатель не зарегистрирован ---------------------------

def test_a_real_loop_rejection_stops_run_not_delivered(source, data_dir):
    """Реальные SequentialEventLoop + EventDispatcher +
    ExecutionRunRegistry, экземпляр не зарегистрирован:
    NO_INSTANCE_FOR_KEY -> останов, статус НЕ DELIVERED, следующие
    события не передаются, повторной доставки нет."""
    dataset = build_dataset(source, data_dir)  # 2 бара
    sink = RecordingSink()
    sink._loop = SequentialEventLoop(
        dispatcher=EventDispatcher(instances={},
                                   run_registry=ExecutionRunRegistry()))
    driver = make_driver(dataset, sink)
    with pytest.raises(EventDriverRuntimeRejectionError):
        driver.run()
    assert len(sink.batches) == 1        # только ПЕРВЫЙ event передан
    assert sink.loop_results[0].outcomes[0].reason_code == \
        DISPATCH_REASON_NO_INSTANCE_FOR_KEY
    report = driver.report
    assert report.status != "DELIVERED"
    assert report.status == "STOPPED_RUNTIME_REJECTION"
    assert report.delivered_count == 0
    assert report.rejected_event_id == sink.batches[0][0].event_id
    assert report.rejected_reason_codes == \
        (DISPATCH_REASON_NO_INSTANCE_FOR_KEY,)


def test_a_real_loop_rejection_no_retry_of_failed_event(source, data_dir):
    """Отклонённое событие НЕ повторяется: ровно один вызов sink с
    этим event_id."""
    dataset = build_dataset(source, data_dir)
    seen = []

    class CountingLoopSink(RecordingSink):
        def __call__(self, batch):
            seen.append(batch[0].event_id)
            return super().__call__(batch)

    sink = CountingLoopSink()
    sink._loop = SequentialEventLoop(
        dispatcher=EventDispatcher(instances={},
                                   run_registry=ExecutionRunRegistry()))
    with pytest.raises(EventDriverRuntimeRejectionError):
        make_driver(dataset, sink).run()
    assert len(seen) == 1                # повторной доставки нет


# --- B. реальный runtime: успешный результат ----------------------------------------

def test_b_real_event_loop_result_ok_is_delivered(source, data_dir):
    """Реальный EventLoopResult с успешным DispatchOutcome
    (REASON_CODE_OK) — событие обработано без отказа: DELIVERED,
    счётчики отражают фактический результат."""
    dataset = build_dataset(source, data_dir)
    sink = RecordingSink()

    class RuntimeResultSink(RecordingSink):
        def __call__(self, batch):
            super().__call__(batch)
            return EventLoopResult(
                outcomes=(ok_outcome(),), processed_count=1,
                failed_count=0, has_failures=False)

    report = make_driver(dataset, RuntimeResultSink()).run()
    assert report.status == "DELIVERED"
    assert report.delivered_count == 2
    assert report.prepared_event_count == 2
    assert report.rejected_event_id is None
    assert report.rejected_reason_codes == ()


def test_b_real_engine_result_ok_is_delivered(source, data_dir):
    """Реальный ExecutionEngineResult (halted=False, event в delivered)
    — обработка без отказа: DELIVERED."""
    dataset = build_dataset(source, data_dir)
    sink = RecordingSink()

    class CompositionResultSink(RecordingSink):
        def __call__(self, batch):
            super().__call__(batch)
            return engine_result(batch[0].event_id)

    report = make_driver(dataset, CompositionResultSink()).run()
    assert report.status == "DELIVERED"
    assert report.delivered_count == 2


def test_b_real_engine_result_halted_stops_run(source, data_dir):
    """Реальный ExecutionEngineResult с halted=True — отрицательный
    результат обработки: останов, НЕ DELIVERED, второе событие не
    передаётся."""
    dataset = build_dataset(source, data_dir)
    attempts = []

    class HaltingCompositionSink(RecordingSink):
        def __call__(self, batch):
            attempts.append(batch[0].event_id)
            super().__call__(batch)
            return engine_result(batch[0].event_id, halted=True)

    sink = HaltingCompositionSink()
    driver = make_driver(dataset, sink)
    with pytest.raises(EventDriverRuntimeRejectionError) as excinfo:
        driver.run()
    assert len(attempts) == 1
    assert any(code.startswith("EXECUTION_HALTED")
               for code in excinfo.value.reason_codes)
    report = driver.report
    assert report.status == "STOPPED_RUNTIME_REJECTION"
    assert report.delivered_count == 0
    assert report.rejected_reason_codes == excinfo.value.reason_codes


def test_b_real_engine_result_missing_event_rejected(source, data_dir):
    """ExecutionEngineResult без event_id события в delivered —
    событие не обработано: STOPPED_RUNTIME_REJECTION."""
    dataset = build_dataset(source, data_dir)

    class MissingEventSink(RecordingSink):
        def __call__(self, batch):
            super().__call__(batch)
            return engine_result(batch[0].event_id, include_event=False)

    sink = MissingEventSink()
    driver = make_driver(dataset, sink)
    with pytest.raises(EventDriverRuntimeRejectionError) as excinfo:
        driver.run()
    assert excinfo.value.reason_codes == ("EVENT_NOT_IN_DELIVERED",)
    report = driver.report
    assert report.status == "STOPPED_RUNTIME_REJECTION"
    assert report.delivered_count == 0


def test_b_real_loop_result_h3_rejected_stops_run(source, data_dir):
    """Реальный EventLoopResult с отказом H3_REJECTED (закрытый словарь
    reason_code) — останов, НЕ DELIVERED."""
    dataset = build_dataset(source, data_dir)

    class H3RejectedSink(RecordingSink):
        def __call__(self, batch):
            super().__call__(batch)
            return EventLoopResult(
                outcomes=(rejected_outcome(REASON_CODE_H3_REJECTED),),
                processed_count=1, failed_count=1, has_failures=True)

    with pytest.raises(EventDriverRuntimeRejectionError) as excinfo:
        make_driver(dataset, H3RejectedSink()).run()
    assert excinfo.value.reason_codes == (REASON_CODE_H3_REJECTED,)


def test_b_real_loop_result_no_active_target_stops_run(source, data_dir):
    """Реальный EventLoopResult с NO_ACTIVE_TARGET — останов, честный
    частичный отчёт (первое из двух событий обработано, второе не
    передано)."""
    dataset = build_dataset(source, data_dir)

    class NoTargetSink(RecordingSink):
        def __init__(self) -> None:
            super().__init__()
            self.calls = 0

        def __call__(self, batch):
            self.calls += 1
            super().__call__(batch)
            if self.calls == 1:
                return EventLoopResult(
                    outcomes=(ok_outcome(),), processed_count=1,
                    failed_count=0, has_failures=False)
            return EventLoopResult(
                outcomes=(rejected_outcome(DISPATCH_REASON_NO_ACTIVE_TARGET),),
                processed_count=1, failed_count=1, has_failures=True)

    sink = NoTargetSink()
    driver = make_driver(dataset, sink)
    with pytest.raises(EventDriverRuntimeRejectionError):
        driver.run()
    assert sink.calls == 2  # второе событие ПЕРЕДАНО и ОТКЛОНЕНО
    report = driver.report
    assert report.status == "STOPPED_RUNTIME_REJECTION"
    assert report.delivered_count == 1  # только первое обработано
    assert len(report.events) == 1
    assert report.rejected_reason_codes == \
        (DISPATCH_REASON_NO_ACTIVE_TARGET,)


def test_b_empty_outcomes_of_real_loop_result_rejected(source, data_dir):
    """EventLoopResult без исходов для переданного события — контракт
    нарушен (синглтон обязан давать РОВНО один исход): отказ."""
    dataset = build_dataset(source, data_dir)

    class EmptyOutcomesSink(RecordingSink):
        def __call__(self, batch):
            super().__call__(batch)
            return EventLoopResult(outcomes=(), processed_count=0,
                                   failed_count=0, has_failures=False)

    with pytest.raises(EventDriverRuntimeRejectionError) as excinfo:
        make_driver(dataset, EmptyOutcomesSink()).run()
    assert excinfo.value.reason_codes[0].startswith(
        "EXPECTED_SINGLE_OUTCOME")


# --- C. sink возвращает None: совместимость HE-2 ------------------------------------

def test_c_none_sink_keeps_he2_semantics(source, data_dir):
    """Простой sink (None) — допустимый пользовательский адаптер:
    DELIVERED, семантика приёма HE-2 сохранена, интерпретации
    результата нет."""
    dataset = build_dataset(source, data_dir)
    sink = RecordingSink()
    report = make_driver(dataset, sink).run()
    assert report.status == "DELIVERED"
    assert report.delivered_count == 2
    assert len(sink.batches) == 2


def test_c_unknown_return_object_keeps_he2_semantics(source, data_dir):
    """Неизвестный (не штатный) объект-результат — семантика приёма
    HE-2: результат не интерпретируется, исходы обработки остаются
    отчётностью runtime."""
    dataset = build_dataset(source, data_dir)

    class OddSink(RecordingSink):
        def __call__(self, batch):
            super().__call__(batch)
            return object()  # не контракт runtime

    report = make_driver(dataset, OddSink()).run()
    assert report.status == "DELIVERED"
    assert report.delivered_count == 2


# --- D. sink выбрасывает исключение: прежнее fail-closed ----------------------------

def test_d_sink_exception_behavior_preserved(source, data_dir):
    """Существующее fail-closed поведение доставки сохранено: останов,
    статус STOPPED_DELIVERY_ERROR, повторной доставки нет."""
    dataset = build_dataset(source, data_dir)
    attempts = []

    class FailingSink:
        def __call__(self, batch):
            attempts.append(batch[0].event_id)
            raise RuntimeError("runtime недоступен (симуляция)")

    driver = make_driver(dataset, FailingSink())
    with pytest.raises(EventDriverDeliveryError):
        driver.run()
    assert len(attempts) == 1  # РОВНО одна попытка
    report = driver.report
    assert report.status == "STOPPED_DELIVERY_ERROR"
    assert report.delivered_count == 0
    assert report.stop_error is not None
    assert "повтор не выполняется" in report.stop_error
