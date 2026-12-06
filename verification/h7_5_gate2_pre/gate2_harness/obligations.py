# verification/h7_5_gate2_pre/gate2_harness/obligations.py
# SAMSUNG V4 — STAGE H7.5. GATE-2 PRE (TOBL-H5-1…9) — проверка
# сохранения исходных гарантий H5 в КАЖДОМ TOBL (§5.7.1: «Каждое
# обязательство включает проверку сохранения ВСЕХ исходных гарантий
# H5: T-1 порядок, exactly-one-outcome-per-event P-7, R-1
# без-памяти-между-вызовами, T-2 отказ-ветки, P-8 batch-атомарность»).
#
# ONLY_FOR_PRE_IMPLEMENTATION_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence

from runtime_orchestration.event_loop import deterministic_stream_merge
from strategy_runtime.events import RuntimeEvent


def merge_ids(batch: Sequence[RuntimeEvent]) -> List[str]:
    return [event.event_id for event in
            deterministic_stream_merge(tuple(batch))]


def check_t1_dispatch_order(env, driver, batch: Sequence[RuntimeEvent],
                            *, tobl_id: str) -> None:
    """T-1: порядок dispatch == порядку deterministic_stream_merge.

    Наблюдаемо через ПУБЛИЧНЫЙ execution_trace() H.3: порядок записей
    kind="event"/"reset" каждого экземпляра совпадает с merge-порядком
    РОВНО тех событий, которые были доставлены ЭТОМУ экземпляру и
    приняты им (не-accepted события trace не создают [ФАКТ H.3])."""
    for rid, instance in sorted(env.instances.items()):
        trace = instance.execution_trace()
        trace_ids = [record.get("event_id") for record in trace
                     if record.get("kind") in ("event", "reset")]
        expected = [record["event_id"]
                    for record in driver.event_records
                    if record["outcome"]["runtime_instance_id"] == rid
                    and record["outcome"]["accepted"]]
        assert trace_ids == expected, (
            f"{tobl_id}: T-1 нарушен — порядок dispatch экземпляра "
            f"{rid!r} не совпадает с merge-порядком доставленных "
            f"событий; trace={trace_ids}, merge={expected}")


def check_p7_exactly_one_outcome(driver, batch: Sequence[RuntimeEvent],
                                 *, tobl_id: str) -> None:
    """P-7: РОВНО один исход на событие; никаких повторных доставок."""
    assert driver.delivered == merge_ids(batch), (
        f"{tobl_id}: P-7 нарушен — список доставленных событий не "
        "совпадает с merge-порядком 1:1")
    records = driver.event_records
    assert len(records) == len(batch), (
        f"{tobl_id}: P-7 нарушен — записей {len(records)} для "
        f"{len(batch)} событий (второго исхода не существует)")


def check_p8_batch_atomicity(driver, batch: Sequence[RuntimeEvent],
                             *, tobl_id: str,
                             expected_failed: int) -> None:
    """P-8 (измеримо на корпусе): батч — неизменяемый снимок; КАЖДОЕ
    событие батча даёт исход (отказы не прерывают батч);
    processed_count == len(outcomes) == len(batch)."""
    result = driver.last_result
    assert result is not None, (
        f"{tobl_id}: P-8 измерим только в run(batch)-режиме")
    assert result.processed_count == len(batch), (
        f"{tobl_id}: P-8 — processed_count {result.processed_count} != "
        f"{len(batch)} (каждое событие батча даёт исход)")
    assert len(result.outcomes) == result.processed_count
    assert result.failed_count == expected_failed, (
        f"{tobl_id}: P-8 — failed_count {result.failed_count} != "
        f"ожидаемых {expected_failed}")
    assert result.has_failures == (expected_failed > 0)


def check_r1_fresh_replay(make_run: "callable", *, tobl_id: str,
                          context: str) -> None:
    """R-1 (зеркало): повторный прогон на СВЕЖЕМ идентичном окружении
    воспроизводит побитово тот же snapshot (между вызовами run() ничего
    не переносится). make_run() обязан собрать НОВЫЕ env+driver и
    вернуть полный snapshot (comparison.full_snapshot)."""
    from . import comparison as cmp
    first = make_run()
    second = make_run()
    assert cmp.canonical_snapshot(first) == cmp.canonical_snapshot(second), (
        f"{tobl_id}: R-1-зеркало нарушено ({context}) — повтор на свежем "
        "окружении не воспроизвёл snapshot побитово; "
        f"{cmp.diff_snapshot(first, second)[:6]}")


def check_no_exception_swallowing(exc: BaseException) -> str:
    """Полный диагностический текст исключения (никаких сокращений,
    скрывающих причину; ТЗ §7.8)."""
    return f"{type(exc).__name__}: {exc}"


def _event_of(batch: Sequence[RuntimeEvent], event_id: str) \
        -> Optional[RuntimeEvent]:
    for event in batch:
        if event.event_id == event_id:
            return event
    return None
