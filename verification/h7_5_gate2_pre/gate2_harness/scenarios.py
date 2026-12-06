# verification/h7_5_gate2_pre/gate2_harness/scenarios.py
# SAMSUNG V4 — STAGE H7.5. GATE-2 PRE (TOBL-H5-1…9) — детерминированные
# строители потоков событий (корпусы TOBL).
#
# ONLY_FOR_PRE_IMPLEMENTATION_PROOF / NOT_TRADING_LOGIC /
# NOT_A_PROFITABLE_STRATEGY.
#
# Все потоки собираются из ПУБЛИЧНОЙ фабрики H.3 make_event (строгая
# схема RuntimeEvent); sequence_number непрерывен внутри потока
# (инвариант process_event H.3); event_time монотонно не убывает;
# stream_epoch — явный аргумент (никакой «подгонки» под состояние).

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from strategy_runtime.events import RuntimeEvent, make_event

from .env import make_bar_event, make_tick_event, make_reset_event

SOURCE = "gate2_fixture_source"

# Канонический бар i: close = 100 + i (строго растущий).
def bar(i: int) -> Mapping[str, Any]:
    close = 100.0 + i
    return {"open": close, "high": close + 1.0, "low": close - 1.0,
            "close": close, "volume": 10.0 + i}


def _time(minute: int, second: int = 0) -> str:
    return f"2026-12-01T10:{minute:02d}:{second:02d}Z"


def session_start(event_id: str, instrument_id: str, run_id: str,
                  seq: int, stream_epoch: int = 1) -> RuntimeEvent:
    return make_event(event_id, "SESSION_STARTED", instrument_id,
                      _time(0), seq, {}, SOURCE, run_id, stream_epoch)


def session_end(event_id: str, instrument_id: str, run_id: str,
                seq: int, stream_epoch: int = 1,
                at_minute: int = 9) -> RuntimeEvent:
    return make_event(event_id, "SESSION_ENDED", instrument_id,
                      _time(at_minute), seq, {}, SOURCE, run_id,
                      stream_epoch)


def bar_event(event_id: str, instrument_id: str, run_id: str, seq: int,
              index: int, stream_epoch: int = 1,
              at_minute: Optional[int] = None) -> RuntimeEvent:
    minute = index if at_minute is None else at_minute
    return make_bar_event(event_id, instrument_id, run_id, seq,
                          _time(minute), stream_epoch=stream_epoch,
                          bar=bar(index))


def tick_event(event_id: str, instrument_id: str, run_id: str, seq: int,
               index: int, stream_epoch: int = 1,
               at_minute: Optional[int] = None,
               second: int = 30) -> RuntimeEvent:
    minute = index if at_minute is None else at_minute
    return make_tick_event(event_id, instrument_id, run_id, seq,
                           _time(minute, second), price=100.5 + index,
                           stream_epoch=stream_epoch)


def reset_event(event_id: str, instrument_id: str, run_id: str, seq: int,
                stream_epoch: int = 1) -> RuntimeEvent:
    return make_reset_event(event_id, instrument_id, run_id, seq,
                            _time(8), stream_epoch=stream_epoch)


# --- корпуса TOBL -------------------------------------------------------------


def corpus_singleton() -> List[RuntimeEvent]:
    """1 поток / 1 экземпляр: SESSION_STARTED + 4 бара + SESSION_ENDED.

    Ожидаемая форма решений (детерминизм fixture-блоков):
      SESSION_STARTED -> NO_DECISION/SESSION_BOUNDARY;
      bar-0 -> NO_DECISION/ENTRY_INDETERMINATE (первый delta=None);
      bar-1..bar-3 -> ENTRY_CANDIDATE (первый создаёт ордер; при OPEN
      позиции -> order_not_created)."""
    inst, run = "inst_x", "run_gate2_0001"
    return [
        session_start("c1-sess", inst, run, 1),
        bar_event("c1-bar-0", inst, run, 2, 0),
        bar_event("c1-bar-1", inst, run, 3, 1),
        bar_event("c1-bar-2", inst, run, 4, 2),
        bar_event("c1-bar-3", inst, run, 5, 3),
        session_end("c1-sess-end", inst, run, 6),
    ]


def corpus_two_streams_two_instances() -> List[RuntimeEvent]:
    """2 потока / 2 экземпляра (два инструмента, разные rid): бары
    чередуются; merge-порядок детерминирован M(h) (event_time)."""
    streams: List[List[RuntimeEvent]] = []
    for tag, inst, run in (("x", "inst_x", "run_gate2_0001"),
                           ("y", "inst_y", "run_gate2_0001")):
        streams.append([
            session_start(f"c2-{tag}-sess", inst, run, 1),
            bar_event(f"c2-{tag}-bar-0", inst, run, 2, 0),
            bar_event(f"c2-{tag}-bar-1", inst, run, 3, 1),
            bar_event(f"c2-{tag}-bar-2", inst, run, 4, 2),
        ])
    return streams[0][:1] + streams[1][:1] + streams[0][1:2] + \
        streams[1][1:2] + streams[0][2:] + streams[1][2:]


def corpus_three_streams_three_instances() -> List[RuntimeEvent]:
    """3 потока / 3 экземпляра (три инструмента); интерливинг."""
    streams: List[List[RuntimeEvent]] = []
    for tag, inst, run in (("x", "inst_x", "run_gate2_0001"),
                           ("y", "inst_y", "run_gate2_0001"),
                           ("z", "inst_z", "run_gate2_0001")):
        streams.append([
            session_start(f"c3-{tag}-sess", inst, run, 1),
            bar_event(f"c3-{tag}-bar-0", inst, run, 2, 0),
            bar_event(f"c3-{tag}-bar-1", inst, run, 3, 1),
        ])
    merged: List[RuntimeEvent] = []
    for parts in zip(*streams):
        merged.extend(parts)
    return merged


def corpus_same_instrument_two_runs() -> List[RuntimeEvent]:
    """2 потока / 2 экземпляра на ОДНОМ инструменте (разные прогоны):
    изоляция по execution_run_id."""
    streams: List[List[RuntimeEvent]] = []
    for tag, run in (("r1", "run_gate2_0001"), ("r2", "run_gate2_0002")):
        streams.append([
            session_start(f"c4-{tag}-sess", "inst_x", run, 1),
            bar_event(f"c4-{tag}-bar-0", "inst_x", run, 2, 0),
            bar_event(f"c4-{tag}-bar-1", "inst_x", run, 3, 1),
        ])
    merged: List[RuntimeEvent] = []
    for parts in zip(*streams):
        merged.extend(parts)
    return merged


def corpus_two_epochs_one_instance() -> List[RuntimeEvent]:
    """2 потока / 1 экземпляр: эпоха 1 до RESET, эпоха 2 после
    (RESET_REQUESTED внутри батча; TOBL-H5-6 + H5-1)."""
    inst, run = "inst_x", "run_gate2_0001"
    events: List[RuntimeEvent] = [
        session_start("c5-sess", inst, run, 1),
        bar_event("c5-bar-0", inst, run, 2, 0),
        bar_event("c5-bar-1", inst, run, 3, 1),   # S: ордер PENDING
        reset_event("c5-reset", inst, run, 4, stream_epoch=1),
    ]
    # эпоха 2: sequence продолжается (последний seq эпохи 1 == 4);
    # event_time ПОСЛЕ reset (merge-порядок M(h) — время потока)
    events += [
        bar_event("c5-e2-bar-0", inst, run, 5, 0, stream_epoch=2,
                  at_minute=9),
        bar_event("c5-e2-bar-1", inst, run, 6, 1, stream_epoch=2,
                  at_minute=10),
        session_end("c5-e2-sess-end", inst, run, 7, stream_epoch=2,
                    at_minute=11),
    ]
    return events


def corpus_reset_at_boundary() -> List[RuntimeEvent]:
    """RESET на границе батча: батч 1 (сессия+бары: ордер+RESET) /
    батч 2 (бары новой эпохи ПОСЛЕ границы; sequence нумерация новой
    эпохи начинается с 1 — reinitialize() создаёт свежее состояние
    [ФАКТ instance.py initialize: RESET -> свежее состояние, epoch
    сохранён, журнал append-only]). Возвращает ДВА батча."""
    inst, run = "inst_x", "run_gate2_0001"
    batch1 = [
        session_start("c6-sess", inst, run, 1),
        bar_event("c6-bar-0", inst, run, 2, 0),
        bar_event("c6-bar-1", inst, run, 3, 1),   # S: ордер PENDING
        reset_event("c6-reset", inst, run, 4, stream_epoch=1),
    ]
    batch2 = [
        bar_event("c6-e2-bar-0", inst, run, 1, 0, stream_epoch=2,
                  at_minute=9),
        bar_event("c6-e2-bar-1", inst, run, 2, 1, stream_epoch=2,
                  at_minute=10),
    ]
    return batch1, batch2


def corpus_failure_branches() -> List[RuntimeEvent]:
    """Отказные ветки внутри одного батча (TOBL-H5-5):
      duplicate -> H3_REJECTED (DuplicateEvent);
      unknown-instrument -> NO_INSTANCE_FOR_KEY;
      устаревшая эпоха -> H3_REJECTED (OutOfOrderEvent).
    Последующие события продолжают обработку."""
    inst, run = "inst_x", "run_gate2_0001"
    events: List[RuntimeEvent] = [
        session_start("c7-sess", inst, run, 1),
        bar_event("c7-bar-0", inst, run, 2, 0),
        # дубликат: ТОТ ЖЕ event_id (новый объект, тот же identity)
        bar_event("c7-bar-0", inst, run, 2, 0),
        # чужой инструмент: адресата по ключу нет
        bar_event("c7-ghost", "inst_ghost", "run_gate2_ghost", 1, 0),
        # устаревшая эпоха: stream_epoch=0 вне закрытого набора? нет —
        # epoch минимум 1; устаревшая = 2 (опережающий поток)
        bar_event("c7-future", inst, run, 3, 1, stream_epoch=2),
        bar_event("c7-bar-1", inst, run, 3, 1),
        bar_event("c7-bar-2", inst, run, 4, 2),
    ]
    return events


def corpus_window_fill() -> List[RuntimeEvent]:
    """TOBL-H5-9 (A): S -> T соседние: bar-0 (решения нет),
    bar-1 = S (ENTRY_CANDIDATE -> ордер), bar-2 = T (квалифицирует:
    fill-before-advance), bar-3 (order_not_created при OPEN)."""
    inst, run = "inst_x", "run_gate2_0001"
    return [
        session_start("wf-sess", inst, run, 1),
        bar_event("wf-bar-0", inst, run, 2, 0),
        bar_event("wf-bar-1", inst, run, 3, 1),
        bar_event("wf-bar-2", inst, run, 4, 2),
        bar_event("wf-bar-3", inst, run, 5, 3),
        session_end("wf-sess-end", inst, run, 6),
    ]


def corpus_window_tick_cancel() -> List[RuntimeEvent]:
    """TOBL-H5-9 (B): S -> tick -> T: ордер отменён на тике ДО
    advance(тика) с причиной EXECUTION_WINDOW_EXPIRED; поздний T не
    исполняет старый ордер (новый ордер создаётся на T)."""
    inst, run = "inst_x", "run_gate2_0001"
    return [
        session_start("wt-sess", inst, run, 1),
        bar_event("wt-bar-0", inst, run, 2, 0),
        bar_event("wt-bar-1", inst, run, 3, 1),          # S: ордер
        tick_event("wt-tick-0", inst, run, 4, 1),        # U: cancel
        bar_event("wt-bar-2", inst, run, 5, 2),          # T' (поздний)
        session_end("wt-sess-end", inst, run, 6),
    ]


def corpus_window_two_intermediate() -> List[RuntimeEvent]:
    """TOBL-H5-9 (C): S -> U1 -> U2 -> T: ордер отменён на U1 (первом
    следующем accepted-событии); U2/T не исполняют старый ордер."""
    inst, run = "inst_x", "run_gate2_0001"
    return [
        session_start("wu-sess", inst, run, 1),
        bar_event("wu-bar-0", inst, run, 2, 0),
        bar_event("wu-bar-1", inst, run, 3, 1),          # S: ордер
        tick_event("wu-tick-1", inst, run, 4, 1, at_minute=1,
                   second=20),                   # U1: cancel
        tick_event("wu-tick-2", inst, run, 5, 1, at_minute=1,
                   second=40),                   # U2
        bar_event("wu-bar-2", inst, run, 6, 2),          # T: новый ордер
        session_end("wu-sess-end", inst, run, 7),
    ]


def corpus_window_reset_next() -> List[RuntimeEvent]:
    """TOBL-H5-9 (D): RESET следующим событием: PENDING-ордер отменён
    по RESET-протоколу (ДО vpm.on_reset); эпоха 2; бары после RESET."""
    inst, run = "inst_x", "run_gate2_0001"
    return [
        session_start("wr-sess", inst, run, 1),
        bar_event("wr-bar-0", inst, run, 2, 0),
        bar_event("wr-bar-1", inst, run, 3, 1),          # S: ордер
        reset_event("wr-reset", inst, run, 4, stream_epoch=1),
        bar_event("wr-e2-bar-0", inst, run, 5, 0, stream_epoch=2,
                  at_minute=9),
        bar_event("wr-e2-bar-1", inst, run, 6, 1, stream_epoch=2,
                  at_minute=10),
    ]


def corpus_window_multi_instance() -> List[RuntimeEvent]:
    """TOBL-H5-9 (E): multi-instance интерливинг: ордер/филл каждого
    экземпляра изолированы; watermark per-rid."""
    streams: List[List[RuntimeEvent]] = []
    for tag, inst, run in (("x", "inst_x", "run_gate2_0001"),
                           ("y", "inst_y", "run_gate2_0001")):
        streams.append([
            session_start(f"wm-{tag}-sess", inst, run, 1),
            bar_event(f"wm-{tag}-bar-0", inst, run, 2, 0),
            bar_event(f"wm-{tag}-bar-1", inst, run, 3, 1),   # S: ордер
            bar_event(f"wm-{tag}-bar-2", inst, run, 4, 2),   # T: fill
        ])
    merged: List[RuntimeEvent] = []
    for parts in zip(*streams):
        merged.extend(parts)
    return merged


def corpus_window_violation() -> List[RuntimeEvent]:
    """TOBL-H5-9 (F): нарушение окна — advance ДО разрешения окна
    (воспроизводится драйвером в violation-режиме); поток тот же, что
    в корпусе fill: bar-1 = S (ордер), bar-2 = E (advance-до-окна)."""
    return corpus_window_fill()


def corpus_full_mixed() -> List[RuntimeEvent]:
    """Сквозной корпус TOBL-H5-4/H5-8: два экземпляра, бары+тик+RESET
    (эпоха 2 на inst_x), решения/сигналы/вердикты/журналы всех слоёв."""
    x = [
        session_start("mx-sess", "inst_x", "run_gate2_0001", 1),
        bar_event("mx-bar-0", "inst_x", "run_gate2_0001", 2, 0),
        bar_event("mx-bar-1", "inst_x", "run_gate2_0001", 3, 1),
        bar_event("mx-bar-2", "inst_x", "run_gate2_0001", 4, 2),
        tick_event("mx-tick-0", "inst_x", "run_gate2_0001", 5, 2),
        reset_event("mx-reset", "inst_x", "run_gate2_0001", 6,
                    stream_epoch=1),
        bar_event("mx-e2-bar-0", "inst_x", "run_gate2_0001", 7, 0,
                  stream_epoch=2, at_minute=9),
        bar_event("mx-e2-bar-1", "inst_x", "run_gate2_0001", 8, 1,
                  stream_epoch=2, at_minute=10),
    ]
    y = [
        session_start("my-sess", "inst_y", "run_gate2_0001", 1),
        bar_event("my-bar-0", "inst_y", "run_gate2_0001", 2, 0),
        bar_event("my-bar-1", "inst_y", "run_gate2_0001", 3, 1),
        bar_event("my-bar-2", "inst_y", "run_gate2_0001", 4, 2),
    ]
    merged: List[RuntimeEvent] = []
    for i in range(8):
        if i < len(x):
            merged.append(x[i])
        if i < len(y):
            merged.append(y[i])
    return merged
