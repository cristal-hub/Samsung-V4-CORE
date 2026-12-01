# runtime_orchestration/event_loop.py
# SAMSUNG V4 — STAGE H.5. RUNTIME ASSEMBLY & EVENT ORCHESTRATION.
# SequentialEventLoop — единый синхронный последовательный цикл для
# нескольких инструментов и экземпляров с формальным алгоритмом
# детерминированного слияния потоков (CORRECTION T-1, ТЗ H.5 §8.2) и
# фиксированным порядком перехвата исключений доставки (CORRECTION
# T-2/T-2.1, ТЗ §8.3 шаг 3).
#
# АЛГОРИТМ СЛИЯНИЯ (CORRECTION T-1, Вариант B — deterministic stream
# merge; ТЗ §8.2):
#   1. Снимок: батч фиксируется как неизменяемый снимок; границы батча —
#      граница алгоритма; между вызовами run() ничего не хранится и не
#      переносится (P-8, Политика R-1).
#   2. Группировка: разбиение снимка на группы по S(e) =
#      (instrument_id, execution_run_id, stream_epoch) — по одному
#      кортежу-очереди на поток.
#   3. Внутрипотоковое упорядочение: каждая группа сортируется по
#      G(e) = (sequence_number, event_id) — канонический порядок потока
#      по H.3; event_time в порядок ВНУТРИ потока НЕ входит: поток не
#      переставляется по времени НИКОГДА (G-1).
#   4. Слияние: пока есть непустые очереди — выбрать очередь, голова h
#      которой минимизирует M(h) = (parse_event_time(h.event_time),
#      h.instrument_id, h.execution_run_id, h.stream_epoch,
#      h.sequence_number, h.event_id); при полном совпадении M —
#      fallback canonical_json(event.as_dict()) лексикографически
#      (тотальный порядок; достижим только для вырожденных повторов
#      event_id); дописать голову в глобальный порядок; удалить из
#      очереди. Каждый шаг потребляет РОВНО одну доступную голову; без
#      look-ahead, без удержания (G-3).
#   5. Доставка: события глобального порядка передаются диспетчеру по
#      одному (§8.3 шаг 3); каждый исход — в EventLoopResult.outcomes в
#      порядке обработки.
#
# ПОРЯДОК ПЕРЕХВАТА ИСКЛЮЧЕНИЙ ДОСТАВКИ (CORRECTION T-2.1, ОБЯЗАТЕЛЬНЫЙ;
# ТЗ §8.3 шаг 3): AmbiguousDispatchError — ПОДКЛАСС DispatchError (§6.1),
# поэтому общий обработчик, поставленный ПЕРВЫМ, перехватил бы его
# (семантика except — первая подходящая ветка сверху вниз), специальная
# ветка стала бы недостижимой, а исход ambiguous-события лишился бы
# специальных гарантий. ОБЯЗАТЕЛЬНЫЙ порядок веток:
#   (3a) СНАЧАЛА AmbiguousDispatchError -> РОВНО ОДИН DispatchOutcome
#        (accepted=False, runtime_instance_id=None, kind=None,
#        state_version_after=None, stream_epoch_after=None,
#        reason_code="AMBIGUOUS_TARGET", error=класс+сообщение с
#        event_id и отсортированным кортежем кандидатов);
#   (3b) ЗАТЕМ общий DispatchError -> DispatchOutcome(reason_code=
#        ex.reason: "NO_INSTANCE_FOR_KEY" | "NO_ACTIVE_TARGET").
# Этим порядком AMBIGUOUS_TARGET не может попасть в общий обработчик
# и быть зафиксирован как NO_INSTANCE_FOR_KEY / NO_ACTIVE_TARGET
# (сценарий 84(f)).
#
# Отказ ОБРАБОТКИ (H.3-исключение из process_event) не прерывает батч —
# исход H3_REJECTED фиксируется диспетчером (R-6); изоляция: отказ или
# RESET одного экземпляра не повреждает и не останавливает остальные
# (P-5/P-6). Отказ одного события не уничтожает результаты остальных;
# повторных доставок и вторых исходов для одного события не существует
# (P-7, T-2).
#
# ЗАПРЕТЫ ЦИКЛА (ТЗ §8.3 шаг 4, §8.6.5): никакого изменения событий;
# никакого хранения между вызовами run() (никакой скрытой очереди
# удержания — политика R-1); никакого re-ordering кроме слияния §8.2;
# никаких параллельных исполнений; никаких «тихих» пропусков (каждое
# событие батча даёт исход); никаких автоматических повторов; никаких
# lifecycle-переходов; никакого произвольного выбора адресата.
#
# БЕЗОПАСНОСТЬ: только stdlib; никаких сетевых/файловых/брокерских
# операций; окружение не читается; детерминизм (без системного времени
# и случайности).

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Deque, Dict, List, Sequence, Tuple

from validators.canonical import canonical_json

from strategy_runtime.events import parse_event_time
from strategy_runtime.events import RuntimeEvent

from .dispatcher import DispatchOutcome, EventDispatcher
from .errors import (
    DISPATCH_REASON_AMBIGUOUS_TARGET,
    AmbiguousDispatchError,
    DispatchError,
    OrchestrationStateError,
)


@dataclass(frozen=True)
class EventLoopResult:
    """Итог одного батча (ТЗ §8.3)."""

    outcomes: "Tuple[DispatchOutcome, ...]"   # в порядке обработки (T-1)
    processed_count: int                      # == len(outcomes): каждое
                                              # событие даёт РОВНО один исход
    failed_count: int                         # исходы reason_code != "OK"
    has_failures: bool


def _merge_key(event: RuntimeEvent) -> Tuple:
    """Ключ головы потока M(h) + финальный fallback (ТЗ §8.2).

    M(h) = (parse_event_time(h.event_time), h.instrument_id,
    h.execution_run_id, h.stream_epoch, h.sequence_number, h.event_id);
    parse_event_time — ПРИНЯТАЯ функция H.3 (events.py:103-113,
    timezone-aware UTC datetime). Fallback canonical_json(event.as_dict())
    (ПРИНЯТЫЙ примитив H.2 validators/canonical.py) даёт тотальный
    порядок для вырожденного случая полного совпадения M (повтор
    event_id); вердикт H.3 для пары (первый принят, второй
    DuplicateEvent) от него не зависит — канонизируется лишь то,
    КОТОРЫЙ из двух объектов будет первым.
    """
    return (
        parse_event_time(event.event_time),
        event.instrument_id,
        event.execution_run_id,
        event.stream_epoch,
        event.sequence_number,
        event.event_id,
        canonical_json(event.as_dict()),
    )


def deterministic_stream_merge(events: Sequence[RuntimeEvent]) \
        -> "Tuple[RuntimeEvent, ...]":
    """Формальный алгоритм детерминированного слияния потоков (ТЗ §8.2,
    CORRECTION T-1). Чистая функция снимка батча (G-2): группировка,
    G-сортировка очередей и выбор минимальной головы по полному M не
    зависят от порядка поступления, времени выполнения, обхода
    неупорядоченных коллекций и системного времени.

    Гарантии: G-1 (порядок внутри потока — БЕЗУСЛОВНО (sequence_number,
    event_id)), G-2 (межпоточный порядок детерминирован), G-3 (без
    look-ahead и скрытой буферизации), G-4 (ничего не маскируется),
    G-5 (порядок не выполняет lifecycle-переходы), G-6 (эквивалентность
    прежней сортировке K(e) для согласованных входов), G-7 (семантика
    H.3 не изменяется).
    """
    # Шаг 2: группировка по S(e) = (instrument_id, execution_run_id,
    # stream_epoch); очереди хранятся отсортированными по S — обход
    # детерминирован.
    groups: "Dict[Tuple[str, str, int], Deque[RuntimeEvent]]" = {}
    for event in events:
        key = (event.instrument_id, event.execution_run_id,
               event.stream_epoch)
        groups.setdefault(key, deque()).append(event)
    queues: "List[Tuple[Tuple[str, str, int], Deque[RuntimeEvent]]]" = [
        (key, groups[key]) for key in sorted(groups)
    ]

    # Шаг 3: внутрипотоковое упорядочение G(e) = (sequence_number,
    # event_id); порядок поступления от владельца НЕ входит
    # (воспроизводимость при любой перестановке входа).
    for _key, queue in queues:
        ordered = sorted(
            queue,
            key=lambda item: (item.sequence_number, item.event_id))
        queue.clear()
        queue.extend(ordered)

    # Шаг 4: слияние — на каждом шаге РОВНО одна голова с минимальным
    # M (fallback canonical_json включён в ключ; queue index — финальный
    # детерминизм для полностью идентичных вырожденных повторов).
    merged: "List[RuntimeEvent]" = []
    while queues:
        best_index = 0
        best_key = None
        for index, (_key, queue) in enumerate(queues):
            head = queue[0]
            candidate = (_merge_key(head), index)
            if best_key is None or candidate < best_key:
                best_key = candidate
                best_index = index
        _key, chosen = queues[best_index]
        merged.append(chosen.popleft())
        if not chosen:
            queues.pop(best_index)
    return tuple(merged)


class SequentialEventLoop:
    """Единица ПОРЯДКА (ТЗ §8.1): принимает батч событий от нескольких
    инструментов, упорядочивает формальным алгоритмом детерминированного
    слияния потоков (§8.2, T-1) и последовательно передаёт каждое
    событие диспетчеру, перехватывая ошибки доставки на уровне
    конкретного события (CORRECTION T-2; порядок веток — T-2.1).
    Многопоточность/асинхронность запрещены. Цикл НЕ является единицей
    ЖИЗНЕННОГО ЦИКЛА (R-3): он не переводит экземпляры между статусами.
    """

    def __init__(self, *, dispatcher: EventDispatcher) -> None:
        if not isinstance(dispatcher, EventDispatcher):
            raise OrchestrationStateError(
                "event loop: ожидается EventDispatcher (ТЗ §8.4); "
                f"получено {type(dispatcher).__name__}")
        self._dispatcher = dispatcher

    def run(self, events: Sequence[RuntimeEvent]) -> EventLoopResult:
        """Пакетная семантика: обрабатывается НЕИЗМЕННЫЙ снимок батча
        (ТЗ §8.3).

        0) пустой батч -> OrchestrationStateError (fail-closed: тихий
           no-op скрыл бы дефект сборки потока);
        1) каждое событие — isinstance RuntimeEvent, иначе
           OrchestrationStateError (типовая проверка, не дублирование
           from_mapping);
        2) упорядочение снимка алгоритмом слияния потоков (§8.2, T-1);
        3) последовательная dispatch() каждого события; ИСКЛЮЧЕНИЯ СЛОЯ
           ДОСТАВКИ перехватываются на уровне конкретного события
           (CORRECTION T-2; порядок веток — CORRECTION T-2.1:
           AmbiguousDispatchError СНАЧАЛА, DispatchError ЗАТЕМ);
        4) НЕ выполняется циклом: дедупликация, фильтрация, повторные
           попытки, буферизация, lifecycle-переходы, выбор адресата.
        """
        if not isinstance(events, Sequence) or isinstance(events, str):
            raise OrchestrationStateError(
                "event loop: ожидается последовательность RuntimeEvent; "
                f"получено {type(events).__name__}")
        # Шаг 0: пустой батч — контролируемый отказ.
        if len(events) == 0:
            raise OrchestrationStateError(
                "event loop: пустой батч отклонён (fail-closed: тихий "
                "no-op скрыл бы дефект сборки потока, ТЗ §8.3 шаг 0)")
        # Шаг 1: типовая проверка каждого события.
        for event in events:
            if not isinstance(event, RuntimeEvent):
                raise OrchestrationStateError(
                    "event loop: ожидается RuntimeEvent (контракт H.3 "
                    f"§6); получено {type(event).__name__}")
        # Шаг 2: снимок + детерминированное слияние потоков (T-1).
        snapshot = tuple(events)
        ordered = deterministic_stream_merge(snapshot)

        outcomes: "List[DispatchOutcome]" = []
        for event in ordered:
            # Шаг 3: ЕДИНСТВЕННАЯ точка перехвата исключений доставки и
            # формирования per-event исхода (CORRECTION T-2).
            #
            # ОБЯЗАТЕЛЬНЫЙ ПОРЯДОК ВЕТОК (CORRECTION T-2.1, ТЗ §8.3
            # шаг 3): специальная ветка AmbiguousDispatchError —
            # ПЕРВОЙ (подкласс DispatchError; общий обработчик «первым»
            # сделал бы её недостижимой), общая ветка DispatchError —
            # ЗАТЕМ. Иллюстрация порядка (имена функций — пример, не
            # требование контракта):
            #
            #     try:
            #         outcomes = dispatcher.dispatch(event)
            #     except AmbiguousDispatchError as exc:
            #         outcome = make_ambiguous_target_outcome(event, exc)
            #     except DispatchError as exc:
            #         outcome = make_dispatch_failure_outcome(event, exc)
            try:
                dispatched = self._dispatcher.dispatch(event)
                outcome = dispatched[0]
            except AmbiguousDispatchError as exc:
                # (3a) СНАЧАЛА: РОВНО ОДИН исход AMBIGUOUS_TARGET;
                # событие НЕ передано никакому из кандидатов, состояния
                # кандидатов не изменились.
                outcome = DispatchOutcome(
                    runtime_instance_id=None,
                    accepted=False,
                    kind=None,
                    state_version_after=None,
                    stream_epoch_after=None,
                    reason_code=DISPATCH_REASON_AMBIGUOUS_TARGET,
                    error=f"{type(exc).__name__}: {exc}",
                )
            except DispatchError as exc:
                # (3b) ЗАТЕМ: общий DispatchError -> NO_INSTANCE_FOR_KEY
                # | NO_ACTIVE_TARGET (reason — машиночитаемый атрибут
                # исключения, CORRECTION T-2/R-6).
                outcome = DispatchOutcome(
                    runtime_instance_id=None,
                    accepted=False,
                    kind=None,
                    state_version_after=None,
                    stream_epoch_after=None,
                    reason_code=exc.reason,
                    error=f"{type(exc).__name__}: {exc}",
                )
            outcomes.append(outcome)

        # Отказ одного события не прерывает обработку независимых
        # следующих событий; повторных доставок и вторых исходов не
        # существует (P-7 + T-2).
        failed_count = sum(
            1 for item in outcomes if item.reason_code != "OK")
        return EventLoopResult(
            outcomes=tuple(outcomes),
            processed_count=len(outcomes),
            failed_count=failed_count,
            has_failures=failed_count > 0,
        )
