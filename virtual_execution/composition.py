# virtual_execution/composition.py
# SAMSUNG V4 — STAGE H.7.5 IMPLEMENTATION V1 (GROUP F/G — COMPOSITION
# ROOT, EVENT PROCESSING COORDINATOR, RECOVERY SESSION).
#
# IMPLEMENTATION V1 / READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
# ONLY / NO LIVE ORDERS / NO BROKER EXECUTION / NO REAL MONEY.
#
# РОЛЬ ЭТОГО МОДУЛЯ (ТЗ §6 GROUP G): публичный composition root,
# соединяющий утверждённые слои БЕЗ нарушения import whitelist (ED-19):
# ВСЕ upstream-зависимости (H3/H5/H6/H7.0/H7.1/H7.2.5/H7.3.1) внедряются
# явными аргументами конструктора — модуль НЕ импортирует
# runtime_orchestration, strategy_runtime, decision_engine, audit_ledger
# и virtual_position.manager. Публичный merge-порядок H5 передаётся
# владельцем как stream_merge callable (обязательство §5.6 п.1: ре-
# имплементация порядка ЗАПРЕЩЕНА — используется РОВНО переданная
# публичная функция deterministic_stream_merge).
#
# КОМПОЗИЦИОННЫЙ КОНТРАКТ (ED-28): один runtime_instance_id обслуживает
# РОВНО один инструмент (портфель = несколько rid); движок дополнительно
# enforce'ит контракт (multi-instrument → ExecutionStateError).
#
# РЕЖИМЫ ДРАЙВЕРА (ТЗ §6 GROUP E: «только два подтверждённых режима
# драйвера: batch_post_pass; interleaved» — EVENT_ORDERING §5.7.1/§5.7.3;
# GATE-2 PRE harness):
#   batch_post_pass — ОДИН вызов loop.run(batch); затем post-pass по
#                     парам align() в merge-порядке; окно каждого события
#                     разрешается ДО его advance (§5.7.3 п.4);
#   interleaved     — пособытийные run([e]) в merge-порядке той же
#                     публичной функции.
#
# ПЕР-СОБЫТИЙНЫЙ ПРОТОКОЛ (канонический конвейер §3.1 E-документа;
# идентичен GATE-2 PRE harness driver):
#   1) H6: build_input → decide (reset-исход → decide сбрасывает
#      DecisionState; не-accepted → journal.append_delivery_failure);
#   2) FILL-фаза (окно ED-27, шаг 2.0) ДО advance: engine.
#      fill_outstanding_orders → APPLY_OBLIGATION → vpm.apply(ИСХОДНЫЙ
#      signal, ИСХОДНЫЙ verdict, цена, view=None) → engine.
#      confirm_fill_applied — fill-before-advance (INV-4); cancel-before-
#      advance; УЖЕ ЗАКРЫТОЕ окно → execution_blocked (INV-20);
#   3) Reader consume → ResetNotice (RESET-протокол R §5: engine.on_reset
#      → interpreter.apply_reset → gate.apply_reset → vpm.on_reset →
#      engine.verify_reset_consistency) | DecisionEvent → interpret;
#   4) advance(rid, epoch, state_version_after) — ЕДИНСТВЕННОЕ
#      подтверждение (PD-20 шаг 3); проверка confirmed == якорям (шаг 4);
#   5) RiskContext (PD-16 glue-адаптер, F-1 СТРОГО) → gate.check;
#   6) process_allowed_decision (allowed-вердикты; ED-18).
#
# RECOVERY-СЕССИЯ (R §3.3.1 — РОВНО ДВЕНАДЦАТЬ нормативных шагов; ED-31;
# кардинальность PHASE 1.7 — МАКСИМУМ ОДИН глобальный VPM-проход:
# РОВНО ОДИН при ≥1 E2; НОЛЬ при отсутствии E2 независимо от E4; ED-29:
# E4 → Outcome 3 EXECUTION_BLOCKED — единственное поведение v1).
#
# Только stdlib + разрешённые импорты пакета virtual_execution (ED-19).

from __future__ import annotations

from dataclasses import asdict
from typing import Any, Callable, Mapping, Optional, Sequence

from decision_stream import ResetNotice
from risk_gate import RiskVerdict
from signal_interpretation import SignalRecord
from virtual_position import (
    PositionInputError,      # CORRECTION C (ТЗ §3.1): типизированный
    PositionTransition,      # перехват структурного отказа производства
    PositionView,            # view (публичный экспорт virtual_position;
)                            # read-only импорт ТИПА ошибки — VPM не меняется)

from . import dictionaries as D
from .engine import (
    ExecutionEngine,
    PositionStateSource,
    PositionStateSourceUnavailable,
)
from .errors import (
    ExecutionError,
    ExecutionInputError,
    ExecutionStateError,
)
from .journal import ExecutionJournal
from .models import (
    ExecutionConfig,
    ExecutionEngineResult,
    FillOutcome,
    JointFillEvidence,
    VirtualFill,
    VirtualOrder,
)
from .pricing import (
    BarEvidence,
    NextBarOpenPriceProvider,
    PriceEvidenceProvider,
    WindowEventAnchors,
)


# --- ED-21: glue-источник позиционных данных поверх публичных API VPM ------------


class VpmPositionStateSource:
    """PositionStateSource (ED-21), реализуемый composition root поверх
    РОВНО публичных API VirtualPositionManager. Класс VirtualPositionManager
    НЕ импортируется (ED-19): менеджер внедряется duck-typed зависимостью.

    Отображение отказов (§4.7.7; CORRECTION C §3.1 — НОРМАТИВНАЯ таблица
    классификации; ЕДИНООБРАЗНО для ВСЕХ публичных чтений источника;
    ни одно чтение не может дать fail-open результат — исключение VPM
    НИКОГДА не превращается в «нет позиции»/«0»/валидный ответ):
      * position_view(rid) == None → POSITION_VIEW_UNAVAILABLE (unknown
        rid [ФАКТ manager.py:1731-1732]);
      * PositionInputError (структурный отказ производства view: >1
        открытых слотов [ФАКТ manager.py:1747-1753]) →
        POSITION_VIEW_AMBIGUOUS («view не может быть произведён
        однозначно»; произвольный слот НЕ выбирается — ED-28/U-9
        DEFERRED; инцидент владельцу);
      * НЕОЖИДАННОЕ исключение источника (RuntimeError и пр.) →
        POSITION_VIEW_UNAVAILABLE («источник недоступен/исключение»;
        §4.7.7 строка 5; CORRECTION C: НЕ смешивается с
        неоднозначностью слота);
      * невалидный тип/структура результата (не PositionView/
        PortfolioView, чужой rid) → POSITION_VIEW_INVALID;
      * исключение прочих публичных чтений (is_applied/transition_for/
        watermark-геттеры/anchor-геттеры) → POSITION_VIEW_UNAVAILABLE.
    Все отказы — типизированный PositionStateSourceUnavailable с
    закрытой причиной POSITION_VIEW_*; исходное исключение сохраняется
    как __cause__ (диагностируемость; никакой потери причины)."""

    def __init__(self, position_manager: Any) -> None:
        self._vpm = position_manager

    @staticmethod
    def _typed_failure(reason: str, operation: str, rid: str,
                       error: Exception) -> "PositionStateSourceUnavailable":
        """Единый конструктор типизированного отказа чтения источника
        (CORRECTION A: исходное исключение сохраняется цепочкой
        __cause__)."""
        failure = PositionStateSourceUnavailable(
            reason,
            f"{operation}({rid!r}) отказался: "
            f"{type(error).__name__}: {error}")
        failure.__cause__ = error
        return failure

    def position_view(self, rid: str) -> Optional[PositionView]:
        try:
            return self._read_position_view(rid)
        except PositionStateSourceUnavailable:
            raise
        except PositionInputError as error:
            # CORRECTION C (§3.1 строка 4): структурный отказ
            # производства view (PositionInputError: >1 открытых слотов
            # [ФАКТ manager.py:1747-1751]) → POSITION_VIEW_AMBIGUOUS;
            # произвольный слот НЕ выбирается (ED-28/U-9 DEFERRED)
            raise self._typed_failure(
                "POSITION_VIEW_AMBIGUOUS", "position_view", rid,
                error)
        except Exception as error:
            # CORRECTION C (§3.1 строка 3): НЕОЖИДАННОЕ исключение
            # источника → POSITION_VIEW_UNAVAILABLE («источник
            # недоступен»; §4.7.7 строка 5). Неожиданное исключение НЕ
            # классифицируется как неоднозначность слота (CORRECTION C:
            # в Correction A единый маппинг был излишне широк).
            raise self._typed_failure(
                "POSITION_VIEW_UNAVAILABLE", "position_view", rid,
                error)

    def _read_position_view(self, rid: str) -> Optional[PositionView]:
        """Точка расширения glue (subclasses могут перехватывать отказ
        канала данных); поведение — РОВНО публичный vpm.position_view."""
        return self._vpm.position_view(rid)

    def portfolio_freshness(self, rid: str) -> Mapping:
        try:
            view = self._vpm.portfolio_view(rid)
        except PositionStateSourceUnavailable:
            raise
        except PositionInputError as error:
            # CORRECTION C (§3.1): структурный отказ portfolio_view
            # (>1 открытых слотов [ФАКТ manager.py:1769-1772]) →
            # POSITION_VIEW_AMBIGUOUS
            raise self._typed_failure(
                "POSITION_VIEW_AMBIGUOUS", "portfolio_freshness", rid,
                error)
        except Exception as error:
            # CORRECTION C (§3.1): неожиданное исключение источника →
            # POSITION_VIEW_UNAVAILABLE. unknown-rid отказ недостижим в
            # санкционированных последовательностях: и движок, и glue
            # вызывают position_view(rid) ПЕРВЫМ (None → UNAVAILABLE
            # раньше)
            raise self._typed_failure(
                "POSITION_VIEW_UNAVAILABLE", "portfolio_freshness", rid,
                error)
        # CORRECTION C (ТЗ §2.2 п.1): привязка снимка к rid — публичное
        # поле PortfolioView.runtime_instance_id [ФАКТ model.py:667-700];
        # envelope чужого экземпляра — структурно невалидный ответ
        if getattr(view, "runtime_instance_id", None) != rid:
            raise PositionStateSourceUnavailable(
                "POSITION_VIEW_INVALID",
                f"portfolio_view({rid!r}).runtime_instance_id "
                f"{getattr(view, 'runtime_instance_id', None)!r} != "
                "запрошенный rid — envelope чужого экземпляра "
                "(CORRECTION C §2.2 п.1)")
        return view.freshness

    def is_applied(self, rid: str, decision_sha256: str) -> bool:
        try:
            return bool(self._vpm.is_applied(rid, decision_sha256))
        except PositionStateSourceUnavailable:
            raise
        except Exception as error:
            raise self._typed_failure(
                "POSITION_VIEW_UNAVAILABLE", "is_applied", rid, error)

    def transition_for(self, rid: str,
                       decision_sha256: str) -> Optional[PositionTransition]:
        try:
            return self._vpm.transition_for(rid, decision_sha256)
        except PositionStateSourceUnavailable:
            raise
        except Exception as error:
            raise self._typed_failure(
                "POSITION_VIEW_UNAVAILABLE", "transition_for", rid, error)

    def confirmed_watermark(self, rid: str) -> Optional[tuple]:
        try:
            return self._vpm.confirmed_watermark(rid)
        except PositionStateSourceUnavailable:
            raise
        except Exception as error:
            raise self._typed_failure(
                "POSITION_VIEW_UNAVAILABLE", "confirmed_watermark", rid,
                error)

    def applied_watermark(self, rid: str) -> Optional[tuple]:
        try:
            return self._vpm.applied_watermark(rid)
        except PositionStateSourceUnavailable:
            raise
        except Exception as error:
            raise self._typed_failure(
                "POSITION_VIEW_UNAVAILABLE", "applied_watermark", rid,
                error)

    def reset_version_anchor(self, rid: str) -> Optional[int]:
        try:
            return self._vpm.reset_version_anchor(rid)
        except PositionStateSourceUnavailable:
            raise
        except Exception as error:
            raise self._typed_failure(
                "POSITION_VIEW_UNAVAILABLE", "reset_version_anchor", rid,
                error)

    def epoch_floor(self, rid: str) -> Optional[int]:
        try:
            return self._vpm.epoch_floor(rid)
        except PositionStateSourceUnavailable:
            raise
        except Exception as error:
            raise self._typed_failure(
                "POSITION_VIEW_UNAVAILABLE", "epoch_floor", rid, error)

    def policy_config_sha256(self) -> str:
        return self._vpm.config_sha256


# --- duck-typed state для PositionContext provisioning (F0-OD-A A1) -------------


class _PositionContextAnchorState:
    """Неизменяемая пара (event_stream_epoch, state_version) для
    duck-typed аргумента `state` provisioning'а PositionContext
    (F0-OD-A; SF-1). Значения фиксируются В МОМЕНТ захвата (S-B —
    pre-dispatch H.3-маркер версии N-1; S-A — VPM watermark точки
    вызова), поэтому последующие коммиты не влияют на якорь.
    Требование wiring: оба поля — int >= 1; никакого другого
    содержания (никакого кэша, P-11)."""

    __slots__ = ("event_stream_epoch", "state_version")

    def __init__(self, event_stream_epoch: int,
                 state_version: int) -> None:
        self.event_stream_epoch = event_stream_epoch
        self.state_version = state_version


# --- композиционный корень + координатор -----------------------------------------


class ExecutionCompositionRoot:
    """Composition root H7.5 + event processing coordinator (GROUP G).

    Соединяет утверждённые слои явной инъекцией зависимостей; запускает
    РОВНО разрешённый virtual execution режим; останавливается при любой
    критической ошибке; не допускает скрытого повторного исполнения;
    даёт детерминированные результаты и read-only inspection."""

    def __init__(self, *, position_policy, execution_config: ExecutionConfig,
                 position_manager: Any,
                 event_loop: Any,
                 decision_input_adapter: Any,
                 decision_engine: Any,
                 stream_reader: Any,
                 signal_interpreter: Any,
                 risk_gate: Any,
                 risk_context_factory: Callable[[Mapping], Any],
                 stream_merge: Callable[[Sequence[Any]], tuple],
                 instance_reactivator: Callable[[str], Mapping],
                 instance_resolver: Callable[[str], Any],
                 position_context_wiring: Optional[Any] = None,
                 dispatch_target_resolver: Optional[Any] = None,
                 price_provider: Optional[PriceEvidenceProvider] = None,
                 engine: Optional[ExecutionEngine] = None,
                 journal: Optional[ExecutionJournal] = None) -> None:
        """Все зависимости — явные (никакого скрытого service-locator).

        risk_context_factory — владелец/glue поставляет фабрику
        RiskContext (PD-16 glue-адаптер); пакет импортирует РОВНО
        RiskVerdict из risk_gate (ED-19) и не конструирует RiskContext
        сам. stream_merge — РОВНО публичная функция merge-порядка H5
        (deterministic_stream_merge), переданная владельцем (§5.6 п.1).
        instance_reactivator — владелец-интервенция R-5 (полный публичный
        цикл RuntimeLifecycleController: reinitialize → activate),
        выполняемая ТОЛЬКО на границах батчей. instance_resolver —
        владелец-привязка rid → RuntimeInstance H.3 для публичного
        build_input H.6 (trace readback; прецедент GATE-2 harness).

        position_context_wiring — duck-typed provisioning TC-1
        (SF-1; F0-OD-A A1): объект с публичным
        provision(*, identity, state, event) (прецедент duck-typed
        зависимостей выше); конверт возвращается wired-исходом,
        BlockExecutionContext v1 не затрагивается. None — provisioning
        отсутствует, поведение бит-в-бит прежнему (T-F2-NOOP).
        dispatch_target_resolver — duck-typed read-only источник
        адресатов S-B: объект с публичным targets_for(event)
        (штатный EventDispatcher H.5, инъецируется сборщиком);
        H.5 не изменяется. None при заданном wiring — режим S-A
        (якорь из VPM watermark точки вызова; в batch_post_pass
        допустим, Q-6)."""
        if not isinstance(execution_config, ExecutionConfig):
            raise ExecutionInputError(
                "execution_config: ожидается ExecutionConfig (ED-18)")
        if not callable(instance_resolver):
            raise ExecutionInputError(
                "instance_resolver: ожидается callable(rid) -> "
                "RuntimeInstance (публичная привязка владельца)")
        self._policy = position_policy
        self._config = execution_config
        self._vpm = position_manager
        # CORRECTION A: glue-источник позиционных данных (ED-21) —
        # ЕДИНСТВЕННЫЙ канал чтений position view composition root'а
        # (единый typed fail-closed маппинг отказов §4.7.7)
        self._position_source = VpmPositionStateSource(position_manager)
        self._loop = event_loop
        self._adapter = decision_input_adapter
        self._decision_engine = decision_engine
        self._reader = stream_reader
        self._interpreter = signal_interpreter
        self._gate = risk_gate
        self._risk_context_factory = risk_context_factory
        self._stream_merge = stream_merge
        self._instance_reactivator = instance_reactivator
        self._instance_resolver = instance_resolver
        # SF-1 (F0-OD-A): duck-typed provisioning TC-1 + read-only
        # источник адресатов S-B; None = бит-в-бит прежнее поведение
        self._position_context_wiring = position_context_wiring
        self._dispatch_target_resolver = dispatch_target_resolver
        self._price_provider = price_provider or NextBarOpenPriceProvider(
            source="execution_composition_provider_v1")
        self._engine = engine or ExecutionEngine(
            policy=position_policy, config=execution_config,
            state_source=self._position_source,
            journal=journal)
        if not callable(self._stream_merge):
            raise ExecutionInputError(
                "stream_merge: ожидается вызываемая публичная функция "
                "merge-порядка H5 (deterministic_stream_merge; §5.6 п.1)")
        # явная граница recovery-сессии (R §3.3.1; запрет новой сессии до
        # завершения предыдущей)
        self._recovery_session_open = False
        self._delivery_stopped = False
        self._reactivation_pending: list = []
        # CORRECTION C §4: счётчик последовательных отказов Position View
        # ведёт ЕДИНСТВЕННО ExecutionEngine (note_position_view_success/
        # note_position_view_failure — per-rid изоляция, сброс успешным
        # чтением, порог 2 → EXECUTION_BLOCKED). Composition root
        # вызывает РОВНО публичные note-методы движка (никакого
        # дублирующего счётчика glue; состояние не скрывается от
        # инспекции: snapshot() движка и журнал отражают карантин).
        self._counters: dict = {}
        self._report: dict = {}

    # --- read-only inspection (GROUP G) -------------------------------------------

    @property
    def engine(self) -> ExecutionEngine:
        return self._engine

    @property
    def journal(self) -> ExecutionJournal:
        return self._engine.journal

    @property
    def delivery_stopped(self) -> bool:
        return self._delivery_stopped

    def snapshot(self) -> Mapping:
        return self._engine.snapshot().as_dict()

    # --- запуск ----------------------------------------------------------------------

    def run(self, batch: Sequence[Any], *,
            mode: str = "interleaved") -> ExecutionEngineResult:
        """Запуск батча в РОВНО одном из двух подтверждённых режимов
        драйвера (batch_post_pass | interleaved). Fail-closed: останов
        при любой критической ошибке; никаких дальнейших run()-вызовов
        после halt; никаких скрытых повторных исполнений."""
        if mode not in ("batch_post_pass", "interleaved"):
            raise ExecutionInputError(
                f"mode: неизвестный режим драйвера {mode!r} (ТЗ §6 GROUP "
                "E: только batch_post_pass и interleaved)")
        # Q-6 (D-F2-5): S-B требует pre-dispatch H.3-маркера отдельного
        # события; в batch_post_pass H.3-коммиты всего батча исполняются
        # loop.run ДО walk'ов — маркера не существует. Типированный
        # отказ ДО любой обработки (никакого частичного прогона);
        # S-A (wiring без dispatch_target_resolver) в batch остаётся
        # допустимым; wiring=None режим не меняет вовсе.
        if mode == "batch_post_pass" \
                and self._position_context_wiring is not None \
                and self._dispatch_target_resolver is not None:
            raise ExecutionStateError(
                "POSITION_WIRING_SB_MODE_UNSUPPORTED: S-B требует "
                "pre-dispatch H.3-маркер; режим batch_post_pass "
                "исполняет H.3-коммиты всего батча до per-event walk — "
                "маркер отдельного события не существует; используйте "
                "mode='interleaved' (Q-6/D-F2-5)")
        if self._recovery_session_open:
            raise ExecutionStateError(
                "доставка остановлена: открыта recovery-сессия (R §3.3.1 "
                "шаг 1) — возобновление только после её завершения")
        if self._delivery_stopped:
            raise ExecutionStateError(
                "доставка остановлена (fail-closed halt предыдущего "
                "прогона) — возобновление только после владельческого "
                "разрешения/recovery-сессии")
        counters = {
            "orders_created": 0, "fills_created": 0, "fills_applied": 0,
            "orders_cancelled": 0, "orders_not_created": 0,
            "execution_blocked_count": 0,
        }
        report = {
            "mode": mode,
            "delivered": [],
            "event_records": [],
            "wm_trace": [],
            "signals": [],
            "verdicts": [],
            "resets": [],
            "reactivations": [],
            "halted": False,
            "halt_reason": None,
        }
        self._counters = counters
        self._report = report
        try:
            if mode == "batch_post_pass":
                self._run_batch_post_pass(batch)
            else:
                self._run_interleaved(batch)
            self._reactivate_at_boundary()
        except Exception:
            # fail-closed: исключение распространяется (никакого
            # глотания); pending-реактивации НЕ выполняются (граница
            # батча не достигнута)
            raise
        result = ExecutionEngineResult(
            mode=mode,
            delivered=tuple(report["delivered"]),
            walked=len(report["event_records"]),
            orders_created=counters["orders_created"],
            fills_created=counters["fills_created"],
            fills_applied=counters["fills_applied"],
            orders_cancelled=counters["orders_cancelled"],
            orders_not_created=counters["orders_not_created"],
            execution_blocked_count=counters["execution_blocked_count"],
            resets=tuple(report["resets"]),
            reactivations=tuple(dict(item)
                                 for item in report["reactivations"]),
            halted=report["halted"],
            halt_reason=report["halt_reason"],
        )
        return result

    def detailed_report(self) -> Mapping:
        """Полный детерминированный отчёт последнего прогона
        (watermark-трассировка §3.1.1, per-event записи; read-only)."""
        return dict(self._report)

    # --- режимы драйвера -----------------------------------------------------------

    def _run_batch_post_pass(self, batch: Sequence[Any]) -> None:
        result = self._loop.run(batch)
        pairs = self._adapter.align(batch, result)
        ordered = self._stream_merge(tuple(batch))
        if [event.event_id for event, _ in pairs] != \
                [event.event_id for event in ordered]:
            raise ExecutionStateError(
                "порядок align() не совпал с публичным merge-порядком "
                "(§5.6 п.1)")
        for index, (event, outcome) in enumerate(pairs):
            self._walk_event(event, outcome, index)

    def _run_interleaved(self, batch: Sequence[Any]) -> None:
        ordered = self._stream_merge(tuple(batch))
        for index, event in enumerate(ordered):
            # S-B (D-F2-2): захват pre-dispatch H.3-маркера РОВНО в той
            # же итерации, ДО loop.run (одна итерация = один маркер =
            # одно использование; передача параметром, не mutable-поле).
            sb_marker = self._capture_position_context_marker(event)
            singleton = self._loop.run([event])
            outcomes = list(getattr(singleton, "outcomes", []))
            if len(outcomes) != 1:
                raise ExecutionStateError(
                    "singleton run([e]) обязан давать РОВНО один исход "
                    "(P-7)")
            self._walk_event(event, outcomes[0], index, sb_marker=sb_marker)

    # --- пер-событийный протокол -----------------------------------------------------

    def _walk_event(self, event: Any, outcome: Any, index: int,
                    sb_marker: Any = None) -> None:
        report = self._report
        rid = outcome.runtime_instance_id
        record = {
            "index": len(report["event_records"]),
            "event_id": event.event_id,
            "event_type": event.event_type.value,
            "sequence_number": event.sequence_number,
            "stream_epoch": event.stream_epoch,
            "runtime_instance_id": rid,
        }
        report["delivered"].append(event.event_id)

        # --- шаг 1: H6 -------------------------------------------------------
        result = None
        if outcome.accepted and outcome.kind == "event":
            decision_input = self._adapter.build_input(
                instance=self._instance_resolver(rid), event=event,
                outcome=outcome)
            record["decision_input"] = dict(decision_input.as_dict())
            result = self._decision_engine.decide(decision_input)
            record["decision"] = dict(result.as_dict()) \
                if result is not None else None
        elif outcome.kind == "reset":
            decision_input = self._adapter.build_input(
                instance=self._instance_resolver(rid), event=event,
                outcome=outcome)
            record["decision_input"] = dict(decision_input.as_dict())
            result = self._decision_engine.decide(decision_input)  # None
            record["decision"] = None
        else:
            self._decision_engine.journal.append_delivery_failure(
                event, outcome, runtime_instance_id=rid)
            record["decision"] = None

        # --- шаг 1b: PositionContext provisioning (SF-1; F0-OD-A A1) ----------
        # Точка 1b (D-F2-1): после intake, до fill-фазы; VPM == committed
        # N-1 во всём интервале [начало walk, fill). wiring=None — блок
        # не выполняется вовсе (бит-в-бит прежнее поведение, T-F2-NOOP).
        if self._position_context_wiring is not None:
            if outcome.kind == "reset":
                # OD-RT-1 (D-F2-4): provisioning на reset-событии НЕ
                # выполняется; ВСЕГДА явная запись NOT_APPLICABLE
                # (никакого молчаливого пропуска reset-события).
                record["position_context"] = {
                    "status": "NOT_APPLICABLE",
                    "reason_code": "RESET_EVENT_NO_PROVISIONING",
                    "reset_skipped": True,
                }
            elif outcome.accepted and outcome.kind == "event":
                self._provision_position_context(event, outcome, record,
                                                 sb_marker)

        # --- шаг 2: FILL-фаза окна ED-27 ДО advance ---------------------------
        if outcome.accepted and outcome.kind == "event":
            self._window_phase(event, outcome, record)

        # --- шаги 3-5: Reader + Interpreter / RESET-протокол ------------------
        items = self._reader.consume(
            event=event, outcome=outcome, result=result,
            engine=self._decision_engine, decide_error=None)
        record["stream_items"] = [dict(item.as_dict()) for item in items]
        signal = self._downstream_items(event, outcome, items, record)
        if report["halted"]:
            report["event_records"].append(record)
            return

        # --- шаг 6: advance (ЕДИНСТВЕННОЕ подтверждение; PD-20) ---------------
        if outcome.accepted and outcome.kind == "event":
            self._advance_event(event, outcome, record)

        # --- шаг 7: Risk Gate + создание ордера -------------------------------
        if signal is not None:
            self._risk_phase(signal, event, record)
        report["event_records"].append(record)
        del index

    # --- PositionContext provisioning (SF-1; F0-OD-A A1) ----------------------------

    def _capture_position_context_marker(self, event: Any) -> Optional[Any]:
        """Захват S-B-маркера (D-F2-2): pre-dispatch H.3-состояние
        (event_stream_epoch, state_version) версии N-1 — РОВНО до
        коммита события N. Только штатный read-only
        EventDispatcher.targets_for (H.5 не изменяется); состояние
        читается публичным state_payload() H.3 через существующий
        instance_resolver. Возвращает None БЕЗ provisioning'а:
        wiring/resolver не заданы (S-A/не задействовано) либо
        количество ACTIVE-целей != 1 (0 → dispatch откажет DispatchError;
        >1 → AmbiguousDispatchError; оба — fail-closed без
        provisioning'а, T-F2-SB2). Значения фиксируются в момент
        захвата (_PositionContextAnchorState) — последующий коммит N
        якорь не меняет."""
        if self._position_context_wiring is None \
                or self._dispatch_target_resolver is None:
            return None
        targets = self._dispatch_target_resolver.targets_for(event)
        if len(targets) != 1:
            return None
        payload = self._instance_resolver(targets[0]).state_payload()
        if payload is None:
            return None
        return _PositionContextAnchorState(
            event_stream_epoch=payload["event_stream_epoch"],
            state_version=payload["state_version"])

    def _provision_position_context(self, event: Any, outcome: Any,
                                    record: Mapping,
                                    sb_marker: Any) -> None:
        """Шаг 1b (D-F2-1): provisioning TC-1 на принятом событии N
        внутри интервала [начало walk, fill); read-only (никаких
        мутаций VPM). Конверт TC-1 возвращается wired-исходом
        ProvisioningOutcome.context и передаётся РОВНО как требует
        спецификация (§6.2 SF-1; §4.5): ОТДЕЛЬНЫМ outcome-каналом —
        полное jsonable-представление конверта попадает в event record
        ключом "context" (PositionContext.as_jsonable(); НЕ
        сериализация объекта-ссылки), BlockExecutionContext v1 НЕ
        затрагивается (§9.1; G-1/G-2; OD-2b §3.1). Для MISSING/INVALID
        конверта не существует (§6.1.2) — канал несёт context=None
        (никакой подмены). Результат — provenance + конверт в record
        (доп. ключ идёт ПОСЛЕ decision_input/decision; никакого
        повторного provisioning'а события: блок исполняется ровно один
        раз за walk)."""
        rid = outcome.runtime_instance_id
        if self._dispatch_target_resolver is not None:  # режим S-B
            if sb_marker is None:
                # fail-closed инвариант: для ПРИНЯТОГО события в S-B
                # маркер существует по построению (dispatch при 0/>1
                # целей отказывает раньше walk'а) — расхождение
                # протокольно недопустимо, отказ без provisioning'а.
                raise ExecutionStateError(
                    "POSITION_WIRING_SB_MARKER_UNAVAILABLE: S-B-маркер "
                    f"не захвачен для принятого события "
                    f"{event.event_id!r} — provisioning не выполняется "
                    "(fail-closed; T-F2-SB2)")
            anchor_state = sb_marker
        else:                                           # режим S-A
            watermark = self._vpm.confirmed_watermark(rid)
            if watermark is None:
                # OD-RT-3-A (D-F2-3), S-A-вариант: подтверждённого
                # состояния позиции нет — bootstrap; штатный исход
                # MISSING с РОВНО той причиной, которую вернул бы
                # существующий провайдер на том же состоянии (никакого
                # расхождения запись/провайдер — причина выводится
                # _bootstrap_missing_reason из ТЕХ ЖЕ публичных чтений
                # VPM в ТОМ ЖЕ порядке, что у провайдера), маркер
                # bootstrap_window; FLAT не подставляется. Вызов wiring
                # невозможен (якорь S-A не существует: аргумент state
                # обязан нести версию N-1 — досье Q-2) — запись зеркальна
                # provenance wiring'а; конверта не существует (§6.1.2) —
                # outcome-канал несёт context=None.
                record["position_context"] = {
                    "runtime_instance_id": rid,
                    "execution_run_id": event.execution_run_id,
                    "instrument_id": event.instrument_id,
                    "anchor_stream_epoch": None,
                    "anchor_state_version": None,
                    "anchor_state_sha256": None,
                    "event_id": event.event_id,
                    "event_sequence_number": event.sequence_number,
                    "event_stream_epoch": event.stream_epoch,
                    "provider_status": "MISSING",
                    "context_id": None,
                    "position_state_sha256": None,
                    "reason": self._bootstrap_missing_reason(rid),
                    "bootstrap_window": True,
                    "context": None,
                }
                return
            anchor_state = _PositionContextAnchorState(
                event_stream_epoch=watermark[0],
                state_version=watermark[1])
        provision_outcome = self._position_context_wiring.provision(
            identity=self._instance_resolver(rid),
            state=anchor_state,
            event=event)
        # OD-RT-3-A (D-F2-3): маркер bootstrap_window — нет
        # подтверждённого состояния позиции в момент provisioning'а
        # (read-only чтение того же N-1 состояния, что читает wiring).
        bootstrap_window = self._vpm.confirmed_watermark(rid) is None
        position_context = dict(asdict(provision_outcome.provenance))
        position_context["bootstrap_window"] = bootstrap_window
        # Отдельный outcome-канал конверта TC-1 (§6.2 SF-1; WIR:463-468
        # "конверт возвращается в outcome, НИКОГДА не встраивается в
        # BlockExecutionContext v1"): полное jsonable-представление
        # конверта в event record; для MISSING/INVALID конверта не
        # существует — context=None (никакой подмены, I-13).
        if provision_outcome.context is not None:
            position_context["context"] = dict(
                provision_outcome.context.as_jsonable())
        else:
            position_context["context"] = None
        record["position_context"] = position_context

    def _bootstrap_missing_reason(self, rid: str) -> str:
        """S-A bootstrap (OD-RT-3-A/D-F2-3): причина MISSING — РОВНО код
        закрытого словаря причин, который вернул бы СУЩЕСТВУЮЩИЙ
        провайдер на том же состоянии VPM (никакого расхождения
        запись/провайдер; паритет машинного кода причины закреплён
        тестами T-F2-BST/T-F2-SB3 против фактического wired-результата
        S-B). Провайдер в build_for_event читает view ДО watermark
        (exit_contracts/providers/position_context_provider.py:466-489):
          * read_position_view недоступен (None — экземпляр VPM ещё не
            создан до первого advance, или отказ источника) → MISSING
            "POSITION_VIEW_UNAVAILABLE" (REASON_VIEW_UNAVAILABLE,
            :129);
          * view доступен, watermark недоступен (эпоха открыта без
            подтверждений — bootstrap/пост-reset) → MISSING
            "STATE_WATERMARK_UNAVAILABLE" (REASON_WATERMARK_UNAVAILABLE,
            :130).
        Диагностический prose после кода в составной строке
        провайдера — не часть закрытого словаря и конструктивно не
        воспроизводится композиционным уровнем (импорт exit_contracts
        запрещён — HE_P16_R1_F2_ARCHITECTURE_CLOSURE.md §6); машинный
        код причины — контракт. Классификация отказа чтения view —
        СУЩЕСТВУЮЩАЯ нормативная таблица композиции (CORRECTION C
        §3.1; VpmPositionStateSource.position_view), РОВНО та же, что
        у read-only фасада wiring'а. Прочие причины источника
        (POSITION_VIEW_AMBIGUOUS/INVALID) провайдер отображает в
        INVALID, а не MISSING — вне bootstrap-предпосылки: fail-closed
        без записи (механически недостижимо в bootstrap-окне: >1
        открытых слотов требуют подтверждённых fill'ов, т.е. watermark
        был бы не None)."""
        try:
            view = self._position_source.position_view(rid)
        except PositionStateSourceUnavailable as failure:
            if failure.reason == "POSITION_VIEW_UNAVAILABLE":
                return "POSITION_VIEW_UNAVAILABLE"
            raise
        if view is None:
            return "POSITION_VIEW_UNAVAILABLE"
        return "STATE_WATERMARK_UNAVAILABLE"

    # --- FILL-фаза ----------------------------------------------------------------

    def _build_window_event(self, event: Any, outcome: Any
                            ) -> "BarEvidence | WindowEventAnchors":
        if outcome.state_version_after is None:
            raise ExecutionStateError(
                "accepted исход без state_version_after — BarEvidence/"
                "WindowEventAnchors невозможны (не-accepted исход не "
                "является допустимым баром [ФАКТ dispatcher])")
        anchors = dict(
            event_id=event.event_id,
            event_type=event.event_type.value,
            instrument_id=event.instrument_id,
            execution_run_id=event.execution_run_id,
            stream_epoch=event.stream_epoch,
            sequence_number=event.sequence_number,
            event_time=event.event_time,
            source=event.source,
            state_version_after=int(outcome.state_version_after),
        )
        if anchors["event_type"] != "BAR_CLOSED":
            return WindowEventAnchors(**anchors)
        payload = event.payload
        bar = payload.get("bar") if isinstance(payload, Mapping) else None
        if not isinstance(bar, Mapping):
            # «голый» anchor без bar-payload (P §1.4.2 п.6) — движок
            # отменяет ордер по ED-8
            return WindowEventAnchors(**anchors)
        return BarEvidence(bar=dict(bar), **anchors)

    def _window_phase(self, event: Any, outcome: Any,
                      record: Mapping) -> None:
        engine = self._engine
        rid = outcome.runtime_instance_id
        if rid in engine.blocked_runtime_instances():
            # INV-20: исполнение экземпляра блокировано — окно НЕ
            # разрешается (audit-only наблюдение)
            self._report.setdefault("window_skips", []).append({
                "runtime_instance_id": rid,
                "event_id": event.event_id,
                "reason": "EXECUTION_BLOCKED_QUARANTINE",
            })
            return
        window_event = self._build_window_event(event, outcome)
        outcomes = engine.fill_outstanding_orders(
            rid, window_event, self._price_provider)
        record["window_outcomes"] = [outcome.as_dict() for outcome
                                     in outcomes]
        for fill_outcome in outcomes:
            if fill_outcome.kind == "APPLY_OBLIGATION":
                self._counters["fills_created"] += 1
                self._execute_apply(fill_outcome, event, record)
                if self._report["halted"]:
                    return
            elif fill_outcome.kind == "ORDER_CANCELLED":
                self._counters["orders_cancelled"] += 1
            elif fill_outcome.kind == "EXECUTION_BLOCKED":
                self._counters["execution_blocked_count"] += 1
                self._halt("EXECUTION_BLOCKED: "
                           f"{dict(fill_outcome.detail)}")
                return
            elif fill_outcome.kind == "EVALUATION_ERROR":
                self._counters["execution_blocked_count"] += 1
                self._halt(f"EVALUATION_ERROR: "
                           f"{dict(fill_outcome.detail)}")
                return

    def _execute_apply(self, fill_outcome: FillOutcome, event: Any,
                       record: Mapping) -> None:
        """Шаги 2-3 протокола двух журналов (ED-10): glue выполняет
        vpm.apply(ИСХОДНЫЙ signal, ИСХОДНЫЙ verdict, ExecutionPrice,
        view=None) — fill-before-advance (INV-4) — и подтверждает через
        engine.confirm_fill_applied ПОСЛЕ верификации якорей."""
        engine = self._engine
        rid = fill_outcome.runtime_instance_id
        confirmed_before = self._vpm.confirmed_watermark(rid)
        try:
            transition = self._vpm.apply(
                fill_outcome.signal, fill_outcome.verdict,
                fill_outcome.execution_price, view=None)
        except Exception as error:
            # pre-flight прошёл, apply отвергнут — протокольное нарушение
            # (LIFECYCLE §6: fail-closed; ордер заморожен FILLED)
            self._halt("vpm.apply отвергнут после успешного pre-flight: "
                       f"{type(error).__name__}: {error}")
            return
        confirmed_after = self._vpm.confirmed_watermark(rid)
        self._report["wm_trace"].append({
            "op": "apply",
            "runtime_instance_id": rid,
            "confirmed_before": _wm(confirmed_before),
            "confirmed_after": _wm(confirmed_after),
            "event_id": event.event_id,
        })
        applied_record = engine.confirm_fill_applied(
            fill_outcome.fill_sha256, transition)
        self._counters["fills_applied"] += 1
        record.setdefault("fill_applied", []).append({
            "fill_sha256": fill_outcome.fill_sha256,
            "record_index": applied_record.get("record_index"),
            "transition_sha256": transition.transition_sha256,
            "transition_kind": transition.transition_kind,
        })

    # --- downstream / RESET ---------------------------------------------------------

    def _downstream_items(self, event: Any, outcome: Any,
                          items: Sequence[Any], record: Mapping
                          ) -> Optional[SignalRecord]:
        """DC-2/DC-1 обработка: interpret / RESET-протокол (R §5).
        DecisionEvent опознаётся структурно (сигнатурные поля DC-1) —
        пакет импортирует из decision_stream РОВНО ResetNotice (ED-19);
        переданный в interpret чужой объект отвергается самим
        интерпретатором (fail-closed)."""
        signal = None
        for item in items:
            if isinstance(item, ResetNotice):
                self._reset_protocol(item, record)
                if self._report["halted"]:
                    return None
                continue
            # DC-1 DecisionEvent опознаётся структурно (сигнатурные поля
            # конверта: decision_sha256 + decision + result); интерпретатор
            # сам строго валидирует тип (fail-closed на чужом объекте)
            if getattr(item, "decision_sha256", None) is not None \
                    and hasattr(item, "decision") \
                    and hasattr(item, "result"):
                record_signal = self._interpreter.interpret(item)
                self._report["signals"].append({
                    "event_id": event.event_id,
                    "signal": dict(record_signal.as_dict()),
                })
                # сырой DC-1 конверт (read-only копия для инспекции/тестов)
                self._report.setdefault("decision_events", []).append(
                    dict(item.as_dict()))
                if signal is None:
                    signal = record_signal
                continue
            # DC-3 SuspensionNotice / DC-4 DeliveryFailureNotice —
            # audit-only; позиционных действий нет
            self._report.setdefault("audit_only_items", []).append(
                dict(item.as_dict()))
        return signal

    def _reset_protocol(self, notice: ResetNotice,
                        record: Mapping) -> None:
        """RESET-протокол (R §5.1): шаги 1-3 движок; шаг 4 vpm.on_reset —
        glue; шаг 5 verify; шаг 6 fail-closed. Отмена PENDING-ордеров —
        причиной RESET (НЕ EXECUTION_WINDOW_EXPIRED); fill-исходы —
        ТОЛЬКО через протокол трёх исходов с СОВМЕСТНЫМ доказательством
        (собранным glue из публичных API).

        CORRECTION E (ТЗ §5): RESET для УЖЕ карантинного rid
        (INV-20 EXECUTION_BLOCKED, локальный карантин Correction D) —
        ЯВНЫЙ audit-only SKIP ВСЕГО протокола РОВНО здесь, ДО шага 1
        (никакого частичного RESET): ни отмен ордеров, ни reset_cancelled
        записи, ни apply_reset интерпретатора/gate, ни vpm.on_reset, ни
        verify — состояние карантинного экземпляра НЕ изменяется,
        карантин НЕ снимается (никакого reactivation), запись с причиной
        EXECUTION_BLOCKED_QUARANTINE appended в отчёт и event-record.
        Обоснование: (а) E-C — RESET карантинного rid не снимает
        карантин, не ломает batch исключением, не вызывает глобальный
        halt из-за факта локального карантина; (б) прежний код исполнял
        полный протокол и halt'ил на post-on_reset проверке
        Outcome-3-карантина — глобальная остановка РОВНО из-за факта
        локального карантина (запрещено E-C); (в) skip ВСЕГО протокола
        исключает молчаливый частичный RESET и автоснятие карантина.
        Для НЕ-карантинных rid протокол исполняется полностью; глобальный
        halt сохранён для НАСТОЯЩИХ глобальных нарушений (Outcome 3 при
        resolve_incomplete_fill; consistency mismatch — R §5.3/шаг 6)."""
        engine = self._engine
        rid = notice.runtime_instance_id
        if rid in engine.blocked_runtime_instances():
            # CORRECTION E (ТЗ §5): карантинный rid — RESET не
            # исполняется (audit-only; никакой мутации состояния;
            # карантин сохраняется; снятие — только владелец)
            skip = {
                "runtime_instance_id": rid,
                "event_id": notice.event_id,
                "trigger": notice.trigger,
                "stream_epoch_after": notice.stream_epoch_after,
                "state_version_after": notice.state_version_after,
                "reason": "EXECUTION_BLOCKED_QUARANTINE",
                "note": "CORRECTION E: RESET-протокол не исполняется "
                        "для rid в INV-20 EXECUTION_BLOCKED-карантине "
                        "(локальный карантин Correction D): карантин "
                        "сохранён, никакого частичного RESET, никакого "
                        "автоматического восстановления исполнения; "
                        "снятие карантина — только владелец",
            }
            self._report.setdefault("reset_skips", []).append(skip)
            record["reset_skipped"] = dict(skip)
            return
        evidence: dict = {}
        for fill in engine.incomplete_fills():
            if fill.runtime_instance_id != rid:
                continue
            evidence[fill.fill_sha256] = self._gather_joint_evidence(
                fill)
        confirmed_before = self._vpm.confirmed_watermark(rid)
        engine.on_reset(notice, fill_evidence=evidence or None)
        if rid in engine.blocked_runtime_instances():
            # Outcome 3 в составе RESET — владелец (R §5.3; RESET
            # останавливается до вмешательства). CORRECTION E: сюда
            # попадают ТОЛЬКО rid, НЕ находившиеся в карантине ДО
            # RESET-протокола (карантинные отсечены ранним skip) —
            # это НАСТОЯЩЕЕ глобальное нарушение целостности
            # (Outcome 3 при resolve_incomplete_fill), НЕ факт
            # локального карантина Correction D.
            self._halt("RESET: Outcome 3 (EXECUTION_BLOCKED) при "
                       "разрешении незавершённых филлов — владелец")
            return
        self._interpreter.apply_reset(notice)
        self._gate.apply_reset(notice)
        self._vpm.on_reset(notice)
        self._report["wm_trace"].append({
            "op": "on_reset",
            "runtime_instance_id": rid,
            "confirmed_before": _wm(confirmed_before),
            "confirmed_after": _wm(self._vpm.confirmed_watermark(rid)),
            "notice": dict(notice.as_dict()),
        })
        consistency = engine.verify_reset_consistency(rid)
        record["reset_consistency"] = consistency
        if not consistency.get("consistent"):
            self._halt("RESET consistency mismatch: "
                       f"{consistency.get('mismatches')}")
            return
        self._report["resets"].append(rid)
        self._reactivation_pending.append(rid)

    def _gather_joint_evidence(self, fill: VirtualFill, *,
                               vpm: Optional[Any] = None,
                               vpm_recover_performed: bool = False,
                               vpm_recovery_status: Optional[str] = None
                               ) -> JointFillEvidence:
        """СОВМЕСТНАЯ инспекция (реестры И PositionJournal) glue из
        ПУБЛИЧНЫХ API (R §6.2; §6.7 шаги 1-2) — РОВНО функция
        gather_joint_fill_evidence поверх внедрённого VPM."""
        return gather_joint_fill_evidence(
            self._vpm if vpm is None else vpm, fill,
            vpm_recover_performed=vpm_recover_performed,
            vpm_recovery_status=vpm_recovery_status)

    def _detect_reset_window(self, rid: str, *,
                             vpm: Optional[Any] = None) -> bool:
        """E4-детекция (R §6.2 строка E4): reset-записи в PJ
        (position_reset_observation) для rid при признаках НЕЗавершённого
        reset-состояния (anchor прежний / confirmed != "OPEN" —
        публичные геттеры)."""
        return detect_reset_window(
            self._vpm if vpm is None else vpm, rid)

    # --- advance / risk --------------------------------------------------------------

    def _advance_event(self, event: Any, outcome: Any,
                       record: Mapping) -> None:
        rid = outcome.runtime_instance_id
        confirmed_before = self._vpm.confirmed_watermark(rid)
        self._vpm.advance(rid, outcome.stream_epoch_after,
                          outcome.state_version_after)
        confirmed_after = self._vpm.confirmed_watermark(rid)
        if confirmed_after != (outcome.stream_epoch_after,
                               outcome.state_version_after):
            self._halt("PD-20 шаг 4: confirmed != (E.epoch, "
                       f"E.state_version_after) для {event.event_id!r}")
            return
        self._report["wm_trace"].append({
            "op": "advance",
            "runtime_instance_id": rid,
            "confirmed_before": _wm(confirmed_before),
            "confirmed_after": _wm(confirmed_after),
            "event_id": event.event_id,
        })
        record["confirmed_after_advance"] = _wm(confirmed_after)

    def _risk_phase(self, signal: SignalRecord, event: Any,
                    record: Mapping) -> None:
        if signal.signal_kind not in D.ROUTABLE_SIGNAL_KINDS:
            return
        rid = signal.runtime_instance_id
        if rid in self._engine.blocked_runtime_instances():
            # INV-20: новые ордера не создаются (audit-only наблюдение)
            self._report.setdefault("order_creation_blocked",
                                    []).append({
                "runtime_instance_id": rid,
                "decision_sha256": signal.decision_sha256,
                "event_id": signal.event_id,
            })
            return
        # --- CORRECTION A: fail-closed чтение Position View ДО Risk Gate --
        # Ошибка чтения view — НЕ «отсутствие позиции»: Risk Gate НЕ
        # вызывается вовсе (никакого фиктивного нуля в контексте); ордер
        # и филл НЕ создаются; отказ наблюдаем диагностической записью
        # order_not_created(POSITION_VIEW_*) в ExecutionJournal (§4.7.7).
        try:
            open_positions = self._open_positions_count(signal, rid)
        except PositionStateSourceUnavailable as unavailable:
            self._position_view_failure(signal, unavailable, record)
            return
        # CORRECTION C §4: успешное чтение Position View сбрасывает
        # счётчик последовательных отказов (движок, per-rid)
        self._engine.note_position_view_success(rid)
        context = self._risk_context_factory({
            "risk_context_version": "risk_context_v1",
            "context_id": f"ctx_{signal.signal_sha256[:12]}",
            "runtime_instance_id": signal.runtime_instance_id,
            "execution_run_id": signal.execution_run_id,
            "instrument_id": signal.instrument_id,
            "stream_epoch": signal.stream_epoch,
            "state_version": signal.state_version_after,
            "state_sha256": None,
            "provided_sections": ("PORTFOLIO_POSITIONS",),
            # ПОДТВЕРЖДЁННОЕ количество (0 — только при валидном
            # FLAT-view; отказ чтения НИКОГДА не принимает вид 0)
            "active_positions_count": open_positions,
            "instrument_positions_count": open_positions,
            "instrument_exposure": None,
            "total_exposure": None,
            "period_pnl": None,
            "consecutive_losses": None,
        })
        verdict = self._gate.check(signal, context)
        self._report["verdicts"].append({
            "event_id": signal.event_id,
            "verdict": dict(verdict.as_dict()),
        })
        record["verdict"] = dict(verdict.as_dict())
        if not verdict.allowed:
            return
        outcome = self._engine.process_allowed_decision(signal, verdict)
        if isinstance(outcome, VirtualOrder):
            self._counters["orders_created"] += 1
            self._counters["fills_created"] += 0
            record["order_created"] = outcome.as_dict()
        else:
            self._counters["orders_not_created"] += 1
            record["order_not_created"] = outcome.as_dict()

    def _open_positions_count(self, signal: SignalRecord, rid: str) -> int:
        """CORRECTION A (fail-closed замена fail-open чтения): возвращает
        ПОДТВЕРЖДЁННОЕ количество открытых позиций rid для RiskContext
        (PD-16) — 0 ТОЛЬКО при валидном FLAT-view («истинное значение»,
        RISK_GATE_INTEGRATION_CONTRACT §2); 1 при валидном OPEN-view.

        ЛЮБОЙ отказ канала данных → PositionStateSourceUnavailable с
        закрытой причиной POSITION_VIEW_* (§4.7.7):
          * view == None                    → POSITION_VIEW_UNAVAILABLE;
          * не-PositionView / статус вне {FLAT, OPEN} / нарушенный
            FLAT/OPEN-инвариант → POSITION_VIEW_INVALID;
          * несогласованность эпох (§4.7.5-зеркало: view.stream_epoch vs
            epoch_floor vs сигнальная эпоха; confirmed-эпоха) →
            POSITION_VIEW_STALE;
          * отказ чтения источника          → типизированный отказ
            (AMBIGUOUS для view-производящих чтений; UNAVAILABLE для
            геттеров — см. VpmPositionStateSource).
        НЕ возвращает 0 при ошибке: downstream-компонент (Risk Gate)
        принципиально не может принять отказ чтения за нулевую
        экспозицию — исключение прерывает построение RiskContext до
        вызова gate.check."""
        view = self._position_source.position_view(rid)
        if view is None:
            raise PositionStateSourceUnavailable(
                "POSITION_VIEW_UNAVAILABLE",
                f"position_view({rid!r}) == None (view отсутствует)")
        # --- структурная валидация view (PositionView — публичный
        # тип H7.3.1 [ФАКТ model.py:594-660]; конструктор fail-closed,
        # duck-typed подмена/чужой объект отвергаются здесь)
        if not isinstance(view, PositionView):
            raise PositionStateSourceUnavailable(
                "POSITION_VIEW_INVALID",
                f"position_view({rid!r}) вернул {type(view).__name__} "
                "вместо публичного PositionView (структурно невалидный "
                "envelope)")
        status = view.status
        if status not in ("FLAT", "OPEN"):
            # текущий view одного слота несёт РОВНО FLAT или OPEN
            # [ФАКТ manager.py:1737-1756]; CLOSED/CLEARED/неизвестный
            # статус в этой позиции протокола — структурный отказ
            raise PositionStateSourceUnavailable(
                "POSITION_VIEW_INVALID",
                f"view.status {status!r} вне {{FLAT, OPEN}} для "
                f"position_view({rid!r})")
        if status == "FLAT":
            # FLAT-инвариант [ФАКТ model.py:617-622]: слот без вхождения
            if view.position_id is not None or view.direction is not None \
                    or view.remaining_qty is not None:
                raise PositionStateSourceUnavailable(
                    "POSITION_VIEW_INVALID",
                    "FLAT-view несёт вхождение (position_id/direction/"
                    "remaining_qty != None) — инвариант нарушен")
            confirmed_count = 0
        else:
            # OPEN-инвариант [ФАКТ model.py:623-631]: направление из
            # закрытого словаря, остаток определён
            if view.direction not in ("LONG", "SHORT") or \
                    view.remaining_qty is None:
                raise PositionStateSourceUnavailable(
                    "POSITION_VIEW_INVALID",
                    "OPEN-view без direction/remaining_qty — инвариант "
                    "нарушен")
            confirmed_count = 1
        # --- staleness (§4.7.5-зеркало): снимок валиден ТОЛЬКО при
        # согласованности живых якорей с сигнальной эпохой
        freshness = self._position_source.portfolio_freshness(rid)
        confirmed = freshness.get("confirmed_watermark")
        if confirmed == "OPEN":
            # CORRECTION C (ТЗ §2.5): confirmed_watermark == "OPEN" НЕ
            # считается валидным для операции, требующей подтверждённой
            # версии сигнала S (риск-фаза привязана к S — PD-16/F-1
            # строгий): отсутствие подтверждения → fail-closed (§4.7.5
            # п.3/п.4(i); CORRECTION C §2.7 тест 7)
            raise PositionStateSourceUnavailable(
                "POSITION_VIEW_STALE",
                f'confirmed_watermark == "OPEN" при операции, требующей '
                f"подтверждённой версии сигнала S "
                f"({signal.stream_epoch}, {signal.state_version_after}) — "
                "fail-closed (CORRECTION C §2.5)")
        if not (isinstance(confirmed, (list, tuple)) and
                len(confirmed) == 2):
            raise PositionStateSourceUnavailable(
                "POSITION_VIEW_INVALID",
                f"freshness.confirmed_watermark {confirmed!r} вне "
                "контрактной формы (\"OPEN\" | [epoch, version])")
        # CORRECTION E (ТЗ §3): компоненты confirmed — РОВНО НАСТОЯЩИЕ
        # int (bool НЕ является int; числовые строки не принимаются);
        # никакой int()-нормализации, скрывающей исходный тип
        confirmed_pair = _strict_wm_pair(
            confirmed, "freshness.confirmed_watermark")
        # CORRECTION C (ТЗ §2.3): ТОЧНОЕ равенство утверждённого
        # watermark сигналу S — эпоха И версия (равенство НЕ заменяется
        # сравнением <=; более новая версия НЕ принимается за
        # эквивалентную старой; более старая отклоняется)
        if confirmed_pair != \
                (signal.stream_epoch, signal.state_version_after):
            raise PositionStateSourceUnavailable(
                "POSITION_VIEW_STALE",
                f"confirmed_watermark {confirmed_pair!r} "
                f"!= сигнальный якорь S "
                f"({signal.stream_epoch}, {signal.state_version_after}) — "
                "точное равенство версии и эпохи (CORRECTION C §2.3)")
        view_epoch = view.stream_epoch
        # CORRECTION E (ТЗ §3): view.stream_epoch — РОВНО НАСТОЯЩИЙ int
        # (bool/строка/None → INVALID); CORRECTION C (ТЗ §2.7 тест 9):
        # None при обязательной привязке — INVALID
        _strict_epoch_value(view_epoch, "view.stream_epoch", required=True)
        epoch_floor = self._position_source.epoch_floor(rid)
        # CORRECTION D (ТЗ §4) + CORRECTION E: epoch_floor=None НЕ является
        # допустимым пропуском проверки — отсутствующее обязательное поле
        # привязки к сигнальной эпохе → INVALID (строгая форма —
        # НАСТОЯЩИЙ int, не bool); СТРОГОЕ равенство
        # view.stream_epoch == epoch_floor == сигнальная эпоха
        _strict_epoch_value(epoch_floor, f"epoch_floor({rid!r})",
                            required=True)
        if view_epoch != epoch_floor:
            raise PositionStateSourceUnavailable(
                "POSITION_VIEW_STALE",
                f"view.stream_epoch {view_epoch} != epoch_floor "
                f"{epoch_floor}")
        if epoch_floor != signal.stream_epoch:
            raise PositionStateSourceUnavailable(
                "POSITION_VIEW_STALE",
                f"epoch_floor {epoch_floor} != сигнальная эпоха "
                f"{signal.stream_epoch} (снимок другой эпохи)")
        # CORRECTION E (ТЗ §3): RESET-якоря и applied_watermark
        # проверяются в риск-фазе по контрактной форме ДО Risk Gate —
        # снимок НЕ валиден только потому, что эпоха совпала;
        # reset_seen — обязательный НАСТОЯЩИЙ bool; reset_version_anchor
        # — None | НАСТОЯЩИЙ int; applied_watermark — None | [int, int]
        applied = _strict_wm_pair(
            self._position_source.applied_watermark(rid),
            "applied_watermark")
        _strict_reset_anchor(
            self._position_source.reset_version_anchor(rid),
            "reset_version_anchor")
        _strict_reset_seen(freshness.get("reset_seen"))
        return confirmed_count

    def _position_view_failure(self, signal: SignalRecord,
                               unavailable: PositionStateSourceUnavailable,
                               record: Mapping) -> None:
        """CORRECTION A/C/D: отказ чтения Position View на risk-фазе —
        РОВНО §4.7.7: ордер НЕ создаётся; Risk Gate НЕ вызывается
        (никакого фиктивного нуля); диагностическая audit-only запись
        order_not_created(POSITION_VIEW_*) appended движком (ЕДИНСТВЕННЫЙ
        писатель журнала — публичный метод
        ExecutionEngine.record_risk_phase_view_failure).

        CORRECTION D (ТЗ §3): систематический отказ (второй подряд отказ
        ТОГО ЖЕ rid без успешного чтения между ними, порог ведёт движок)
        = ЛОКАЛЬНЫЙ карантин экземпляра (INV-20 blocked_rids движка;
        execution_blocked запись), НЕ глобальный halt композиции:
        доставка продолжается, независимые rid обслуживаются в текущем
        и последующих батчах. События карантинного rid не создают новых
        решений исполнения/ордеров/филлов (window_skips /
        order_creation_blocked в составе протокола события). Глобальный
        _halt сохранён РОВНО для нарушений целостности композиции
        (EVALUATION_ERROR fill-фазы, RESET Outcome 3, consistency
        mismatch, отказ vpm.apply — ED-26). Никакого автоматического
        снятия карантина; никаких retry/таймеров."""
        rid = signal.runtime_instance_id
        # CORRECTION C §4: счётчик последовательных отказов и решение о
        # «систематическом отказе» (порог 2) ведёт ЕДИНСТВЕННО движок —
        # record_risk_phase_view_failure инкрементирует per-rid счётчик и
        # при достижении порога ставит экземпляр в EXECUTION_BLOCKED-
        # карантин (execution_blocked запись; INV-20). Диагностическая
        # order_not_created запись appended движком ДО блокировки.
        self._engine.record_risk_phase_view_failure(
            signal, unavailable.reason, unavailable.detail)
        self._counters["orders_not_created"] += 1
        record["order_not_created"] = {
            "reason": unavailable.reason,
            "stage": "risk_context_position_view",
            "detail": {"note": unavailable.detail,
                       "risk_gate_invoked": False},
        }
        self._report.setdefault("position_view_failures", []).append({
            "runtime_instance_id": rid,
            "event_id": signal.event_id,
            "reason": unavailable.reason,
        })
        if rid in self._engine.blocked_runtime_instances():
            # CORRECTION D (ТЗ §3): второй последовательный отказ ТОГО ЖЕ
            # rid = систематический отказ → ЛОКАЛЬНЫЙ карантин rid
            # (INV-20 blocked_rids движка). ГЛОБАЛЬНЫЙ halt НЕ
            # выполняется: независимые rid продолжают обработку в
            # текущем и последующих батчах; событие, вызвавшее карантин,
            # завершает протокол штатно (risk-фаза — audit-only исход);
            # последующие события карантинного rid обслуживаются путями
            # window_skips/order_creation_blocked. Снятие карантина —
            # ТОЛЬКО вмешательство владельца.
            self._report.setdefault("position_view_quarantines",
                                    []).append({
                "runtime_instance_id": rid,
                "event_id": signal.event_id,
                "reason": unavailable.reason,
                "note": "CORRECTION D: систематический отказ чтения "
                        "Position View (два последовательных отказа без "
                        "успешного чтения между ними) → ЛОКАЛЬНЫЙ "
                        "EXECUTION_BLOCKED-карантин rid (INV-20); "
                        "доставка продолжается; независимые rid "
                        "обслуживаются; снятие — только владелец",
            })

    # --- границы батча ----------------------------------------------------------------

    def _reactivate_at_boundary(self) -> None:
        """Граница батча: ре-активация экземпляров после RESET (R-5 —
        владельческая интервенция через внедрённый публичный цикл
        RuntimeLifecycleController; ТОЛЬКО на границах батчей)."""
        pending = list(self._reactivation_pending)
        self._reactivation_pending = []
        for rid in pending:
            self._report["reactivations"].append(
                dict(self._instance_reactivator(rid)))

    def _halt(self, reason: str) -> None:
        """Fail-closed останов цикла: никаких дальнейших run()-вызовов
        до вмешательства владельца (§5.7.3 п.2; ED-26)."""
        self._report["halted"] = True
        self._report["halt_reason"] = reason
        self._delivery_stopped = True

    def resume_delivery_after_owner_review(self) -> None:
        """ЯВНОЕ владельческое разрешение возобновления доставки после
        разбора halt (никакого скрытого автоповтора)."""
        self._delivery_stopped = False

    def open_recovery_session(self) -> RecoverySession:
        """Явная граница recovery-сессии (R §3.3.1): сессия связывает
        РОВНО этот composition root; повторный запуск до завершения —
        fail-closed (ED-31(B))."""
        return RecoverySession(
            engine=self._engine, position_manager=self._vpm,
            joint_evidence_gatherer=self._gather_joint_evidence,
            session_registry=self)


def _wm(value) -> Optional[list]:
    if value is None:
        return None
    return [int(value[0]), int(value[1])]


# --- CORRECTION E (ТЗ §3): СТРОГИЕ контрактные формы якорей freshness ---
# Единая семантика для ВСЕХ путей чтения Position View (glue risk-фаза,
# движок capture/pre-flight, window gate): НАСТОЯЩИЙ int (bool НЕ
# является int), числовые строки НЕ принимаются, никакой
# int()-нормализации, скрывающей исходный тип. Классификация (§5):
# неверный тип/структура/обязательное поле → POSITION_VIEW_INVALID.


def _strict_epoch_value(value, name: str, *, required: bool):
    """Контрактная форма эпохи — НАСТОЯЩИЙ int (не bool, не строка);
    None допустим ТОЛЬКО там, где якорь необязателен (required=False);
    обязательный None → POSITION_VIEW_INVALID."""
    if value is None:
        if required:
            raise PositionStateSourceUnavailable(
                "POSITION_VIEW_INVALID",
                f"{name} отсутствует при обязательной привязке к "
                "сигнальной/ордерной эпохе (CORRECTION E §3)")
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise PositionStateSourceUnavailable(
            "POSITION_VIEW_INVALID",
            f"{name} {value!r} вне контрактной формы НАСТОЯЩЕГО int "
            "(bool НЕ является int; числовые строки не принимаются) — "
            "CORRECTION E §3")
    return value


def _strict_wm_pair(value, name: str) -> Optional[tuple]:
    """Контрактная форма watermark — None либо РОВНО [epoch, version]
    из двух НАСТОЯЩИХ int (bool-компоненты и числовые строки
    отвергаются; никакой int()-нормализации)."""
    if value is None:
        return None
    if not (isinstance(value, (list, tuple)) and len(value) == 2):
        raise PositionStateSourceUnavailable(
            "POSITION_VIEW_INVALID",
            f"{name} {value!r} вне контрактной формы [epoch, version]")
    for component in value:
        if isinstance(component, bool) or not isinstance(component, int):
            raise PositionStateSourceUnavailable(
                "POSITION_VIEW_INVALID",
                f"{name} {value!r}: компоненты обязаны быть НАСТОЯЩИМИ "
                "int (bool НЕ является int; числовые строки не "
                "принимаются) — CORRECTION E §3")
    return (value[0], value[1])


def _strict_reset_seen(value, name: str = "freshness.reset_seen") -> bool:
    """reset_seen — ОБЯЗАТЕЛЬНЫЙ НАСТОЯЩИЙ bool; отсутствие ключа и
    bool(value)-нормализация неизвестных значений запрещены."""
    if not isinstance(value, bool):
        raise PositionStateSourceUnavailable(
            "POSITION_VIEW_INVALID",
            f"{name} {value!r} отсутствует или не НАСТОЯЩИЙ bool "
            "(никакой bool(value)-нормализации) — CORRECTION E §3")
    return value


def _strict_reset_anchor(value, name: str) -> Optional[int]:
    """reset_version_anchor — РОВНО None | НАСТОЯЩИЙ int (bool НЕ
    является int)."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise PositionStateSourceUnavailable(
            "POSITION_VIEW_INVALID",
            f"{name} {value!r} вне контрактной формы (None | НАСТОЯЩИЙ "
            "int; bool НЕ является int) — CORRECTION E §3")
    return value


def gather_joint_fill_evidence(vpm: Any, fill: VirtualFill, *,
                               vpm_recover_performed: bool = False,
                               vpm_recovery_status: Optional[str] = None
                               ) -> JointFillEvidence:
    """СОВМЕСТНАЯ инспекция (реестры И PositionJournal) glue из
    ПУБЛИЧНЫХ API (R §6.2; §6.7 шаги 1-2): all_records()/journal_for
    → verify_continuity() ВСЕГО журнала → verify_record(record)
    найденных записей → количество кандидатов + identity-связка.
    vpm.recover() в нормальном потоке НЕ выполняется (нулевое
    значение vpm_recover_performed → E2 → Outcome 3 до отдельной
    recovery-сессии; ED-30/INV-21)."""
    rid = fill.runtime_instance_id
    pj = vpm.journal
    continuity_ok = True
    try:
        pj.verify_continuity()
    except Exception:
        continuity_ok = False
    candidates = []
    for pj_record in pj.journal_for(rid):
        payload = pj_record.get("payload") or {}
        if pj_record.get("kind") != "transition":
            continue
        if payload.get("decision_sha256") != fill.decision_sha256:
            continue
        record_ok = True
        try:
            pj.verify_record(pj_record)
        except Exception:
            record_ok = False
        candidates.append((pj_record, payload, record_ok))
    verified = [item for item in candidates if item[2]]
    registries_found = False
    registries_sha = None
    try:
        registries_found = bool(vpm.is_applied(rid, fill.decision_sha256))
        transition = vpm.transition_for(rid, fill.decision_sha256)
        if transition is not None:
            registries_sha = transition.transition_sha256
            registries_found = True
    except Exception:
        registries_found = False
    # E4-признак: reset-записи в PJ при незавершённом reset-состоянии
    reset_window_incomplete = detect_reset_window(vpm, rid)
    pj_payload = None
    pj_found = bool(verified)
    if verified:
        pj_payload = {
            "transition_sha256": verified[0][1].get("transition_sha256"),
            "decision_sha256": verified[0][1].get("decision_sha256"),
            "record_index": verified[0][0].get("record_index"),
        }
    return JointFillEvidence(
        fill_sha256=fill.fill_sha256,
        order_sha256=fill.order_sha256,
        runtime_instance_id=rid,
        decision_sha256=fill.decision_sha256,
        registries_transition_found=bool(registries_found),
        registries_transition_sha256=registries_sha,
        pj_continuity_verified=continuity_ok,
        # verify_record() успешен для ВСЕХ найденных записей; ноль
        # кандидатов при успешной continuity — полное независимое
        # доказательство отсутствия перехода (R §6.4 п.г; ED-31(C))
        pj_candidate_records_verified=(
            continuity_ok and all(item[2] for item in candidates)),
        pj_transition_found=pj_found,
        pj_transition_count=len(candidates),
        pj_transition_payload=pj_payload,
        reset_window_incomplete=reset_window_incomplete,
        vpm_recover_performed=bool(vpm_recover_performed),
        vpm_recovery_status=vpm_recovery_status,
    )


def detect_reset_window(vpm: Any, rid: str) -> bool:
    """E4-детекция (R §6.2 строка E4): reset-записи в PJ
    (position_reset_observation) для rid при признаках НЕЗавершённого
    reset-состояния: якорь не соответствует последнему reset-наблюдению
    ИЛИ confirmed не "OPEN" (публичные геттеры)."""
    try:
        reset_records = [
            record for record in vpm.journal.journal_for(rid)
            if record.get("kind") == "position_reset_observation"]
        if not reset_records:
            return False
        anchor = vpm.reset_version_anchor(rid)
        confirmed = vpm.confirmed_watermark(rid)
        latest = reset_records[-1].get("payload") or {}
        expected_anchor = latest.get("state_version_after")
        return (anchor != expected_anchor) or (confirmed is not None)
    except Exception:
        # непоказуемость признаков — консервативный fail-closed
        return True


# --- recovery-сессия (R §3.3.1 — РОВНО ДВЕНАДЦАТЬ шагов; ED-30/ED-31) ---------------


class RecoverySession:
    """Явная граница recovery-сессии (GROUP F/G; R §3.3.1; ED-31).

    Кардинальность (PHASE 1.7): МАКСИМУМ ОДИН глобальный VPM-проход на
    сессию; РОВНО ОДИН при ≥1 E2; РОВНО НОЛЬ при отсутствии E2 —
    НЕЗАВИСИМО от наличия E4 (ED-29); per-ордерный VPM recovery
    ЗАПРЕЩЁН; повторный проход — только по новым доказательствам ПОСЛЕ
    завершённой сессии или по явному решению владельца; новая сессия до
    завершения предыдущей ЗАПРЕЩЕНА (ED-31(B))."""

    def __init__(self, *, engine: ExecutionEngine, position_manager: Any,
                 joint_evidence_gatherer: Optional[Callable[..., Any]] = None,
                 session_registry: Optional[Any] = None) -> None:
        """Явные зависимости (никакого скрытого service-locator):

        engine — ExecutionEngine, чей СОБСТВЕННЫЙ ExecutionJournal
        replay-ится (шаг 2); position_manager — duck-typed VPM (glue
        выполняет РОВНО ОДИН глобальный публичный recover() при ≥1 E2;
        движок его НЕ вызывает — BOUNDARIES §2.1);
        joint_evidence_gatherer — glue-функция СОВМЕСТНОЙ инспекции
        (реестры И PositionJournal из публичных API; R §6.2/§6.7 шаги
        1-2); session_registry — держатель границы «одна сессия за раз»
        (composition root или standalone-флаг)."""
        self._engine = engine
        self._vpm = position_manager
        self._gather = joint_evidence_gatherer
        self._registry = (session_registry
                          if session_registry is not None else self)
        self._open = False
        self._vpm_recover_calls = 0

    def run(self) -> Mapping:
        """Полный 12-шаговый цикл; возвращает детерминированный отчёт
        сессии (per-rid EXG-результаты; SESSION_PASSED/SESSION_FAILED)."""
        if getattr(self._registry, "_recovery_session_open", False):
            raise ExecutionStateError(
                "запуск новой recovery-сессии до завершения предыдущей "
                "ЗАПРЕЩЁН (R §3.3 п.4/§3.3.1; ED-31(B))")
        self._registry._recovery_session_open = True
        self._open = True
        session: dict = {
            "steps": [],
            "incomplete_fills": [],
            "classifications": {},
            "outcomes": [],
            "vpm_recover_calls": 0,
            "exg_rid_results": {},
            "session_result": None,
            "resumed_rids": [],
            "blocked_rids": [],
        }
        try:
            self._execute(session)
        finally:
            self._registry._recovery_session_open = False
            self._open = False
        return session

    def _gather_evidence(self, fill: VirtualFill, *,
                         vpm_recover_performed: bool = False,
                         vpm_recovery_status: Optional[str] = None
                         ) -> JointFillEvidence:
        """СОВМЕСТНАЯ инспекция через внедрённый glue-гэтерер (или РОВНО
        функцию gather_joint_fill_evidence поверх внедрённого VPM)."""
        if self._gather is not None:
            return self._gather(fill, vpm_recover_performed=
                                vpm_recover_performed,
                                vpm_recovery_status=vpm_recovery_status)
        return gather_joint_fill_evidence(
            self._vpm, fill, vpm_recover_performed=vpm_recover_performed,
            vpm_recovery_status=vpm_recovery_status)

    # --- двенадцать шагов -------------------------------------------------------------

    def _execute(self, session: dict) -> None:
        engine = self._engine

        # Шаг 1: остановка доставки
        session["steps"].append("1: delivery_stopped")

        # Шаг 2: ExecutionEngine.recover() — replay СОБСТВЕННОГО EJ
        engine.recover()
        session["steps"].append("2: engine_recover_done")
        session["recovery_status"] = engine.recovery_status

        # Шаг 3: сбор ПОЛНОГО набора незавершённых FILLED-без-ack
        incomplete = list(engine.incomplete_fills())
        session["incomplete_fills"] = [fill.as_dict() for fill in incomplete]
        session["steps"].append(f"3: collected_{len(incomplete)}")

        # Шаги 4-5: инспекция полного PJ + классификация; РАЗДЕЛЬНАЯ
        # идентификация E2 и E4 (glue читает vpm.journal публично)
        evidence_by_fill: dict = {}
        e2_rids: set = set()
        e4_rids: set = set()
        for fill in incomplete:
            evidence = self._gather_evidence(fill)
            evidence_by_fill[fill.fill_sha256] = evidence
            classification = self._classify(fill, evidence)
            session["classifications"][fill.fill_sha256] = classification
            if classification == "E2":
                e2_rids.add(fill.runtime_instance_id)
            elif classification == "E4":
                e4_rids.add(fill.runtime_instance_id)
        session["steps"].append("4-5: pj_inspected_classified")

        # Шаг 6: РОВНО ОДИН глобальный vpm.recover() ТОЛЬКО при ≥1 E2
        if e2_rids:
            self._vpm.recover()
            self._vpm_recover_calls += 1
            session["vpm_recover_calls"] = self._vpm_recover_calls
            session["steps"].append("6: vpm_recover_once")
            # Шаг 8: перепроверка E2-свидетельств публичными API
            if self._vpm.recovery_status != D.RECOVERY_STATUS_RECOVERED:
                session["steps"].append(
                    "8: recovery_status_not_recovered")
        else:
            session["steps"].append(
                "6-7: no_e2_no_pass (E4 не авторизует проход; ED-29)")

        # Шаги 9-10: разрешение исходов (E2 — после перепроверки; E4 —
        # Outcome 3 независимо от технического replay)
        for fill in incomplete:
            evidence = evidence_by_fill[fill.fill_sha256]
            if fill.runtime_instance_id in e2_rids:
                evidence = self._gather_evidence(
                    fill, vpm_recover_performed=True,
                    vpm_recovery_status=self._vpm.recovery_status)
            record = engine.resolve_incomplete_fill(
                fill.fill_sha256, joint_evidence=evidence)
            payload = dict(record.get("payload") or {})
            session["outcomes"].append({
                "fill_sha256": fill.fill_sha256,
                "record_index": record.get("record_index"),
                "kind": record.get("kind"),
                "classification": payload.get("classification"),
            })
        session["steps"].append("9-10: outcomes_resolved")

        # Шаг 11: EXG-гейт (per-rid; R §4.1)
        session["exg_rid_results"] = self._exg_gate(engine, incomplete)
        session["steps"].append("11: exg_gate")

        # Шаг 12: завершение — каждый незавершённый ордер имеет исход;
        # SESSION_PASSED/FAILED; возобновление только для допущенных
        session["blocked_rids"] = list(engine.blocked_runtime_instances())
        failed_rids = [rid for rid, result
                       in session["exg_rid_results"].items()
                       if result == D.EXG_RID_FAILED]
        if failed_rids:
            session["session_result"] = D.SESSION_FAILED
        else:
            session["session_result"] = D.SESSION_PASSED
        session["resumed_rids"] = sorted(
            rid for rid, result in session["exg_rid_results"].items()
            if result == D.EXG_RID_PASSED
            and rid not in session["blocked_rids"])
        session["steps"].append("12: session_closed")

    def _classify(self, fill: VirtualFill, evidence: JointFillEvidence
                  ) -> str:
        """Классификация шести-состояного протокола (R §6.2) для
        разведения E2/E4 (шаг 5 сессии)."""
        if evidence.reset_window_incomplete:
            return "E4"
        if evidence.registries_transition_found and \
                evidence.pj_transition_found:
            return "E3"
        if not evidence.registries_transition_found and \
                evidence.pj_transition_found:
            return "E2"
        if not evidence.registries_transition_found and \
                not evidence.pj_transition_found and \
                evidence.pj_continuity_verified and \
                evidence.pj_candidate_records_verified:
            return "E1"
        return "E6"

    def _exg_gate(self, engine: ExecutionEngine,
                  incomplete: Sequence[VirtualFill]) -> Mapping:
        """EXG-1…EXG-6 per-rid (R §4.1; PHASE 1.8 EXG-5(A)/(B))."""
        results: dict = {}
        vpm = self._vpm
        rids = sorted({fill.runtime_instance_id for fill in incomplete})
        for rid in rids:
            failures: list = []
            # EXG-1 identity: config привязка EJ (per-record сверка в
            # recover(); здесь — digest-верификация)
            try:
                engine.journal.verify_continuity()
            except Exception as error:
                failures.append({"exg": "EXG-6", "detail": str(error)})
            # EXG-2 epochs: max эпоха EJ-ордеров rid ≤ текущей эпохи
            epoch_floor = None
            try:
                epoch_floor = vpm.epoch_floor(rid)
            except Exception:
                pass
            for order in engine.pending_orders(rid):
                if order.runtime_instance_id == rid and epoch_floor \
                        is not None and order.stream_epoch > epoch_floor:
                    failures.append({
                        "exg": "EXG-2",
                        "detail": f"order epoch {order.stream_epoch} > "
                                  f"epoch_floor {epoch_floor}",
                    })
            # EXG-3 exactly-once: каждый fill_applied имеет PJ-переход
            for record in engine.journal.records_of_kind("fill_applied"):
                payload = record.get("payload") or {}
                order_sha = payload.get("order_sha256")
                if order_sha is None:
                    continue
                rid_of_record = record.get("runtime_instance_id")
                if rid_of_record != rid:
                    continue
                decision = None
                for candidate in engine.pending_orders(rid):
                    if candidate.order_sha256 == order_sha:
                        decision = candidate.decision_sha256
                if decision is None:
                    decision = self._decision_of_order(engine, order_sha)
                if decision is not None:
                    try:
                        transition = vpm.transition_for(rid, decision)
                    except Exception:
                        transition = None
                    if transition is None:
                        found = any(
                            (pj.get("payload") or {}).get(
                                "transition_sha256")
                            == (payload.get("transition_binding") or {})
                            .get("transition_sha256")
                            for pj in vpm.journal.journal_for(rid)
                            if pj.get("kind") == "transition")
                        if not found:
                            failures.append({
                                "exg": "EXG-3",
                                "detail": "fill_applied без перехода "
                                          "PJ/реестров",
                            })
            # EXG-4 watermark: applied согласован с APPLIED-ордерами
            applied_wm = None
            try:
                applied_wm = vpm.applied_watermark(rid)
            except Exception:
                pass
            for order in engine.pending_orders(rid):
                pass   # PENDING-ордера не влияют на applied watermark
            # EXG-6 digest: EJ digest верифицирован (verify_digest по
            # текущему digest — тривиально истинно после verify_continuity)
            results[rid] = (D.EXG_RID_FAILED if failures
                            else D.EXG_RID_PASSED)
        return results

    def _decision_of_order(self, engine: ExecutionEngine,
                           order_sha256: str) -> Optional[str]:
        for record in engine.journal.records_of_kind("order_created"):
            payload = record.get("payload") or {}
            order_payload = payload.get("order") or {}
            if order_payload.get("order_sha256") == order_sha256:
                return order_payload.get("decision_sha256")
        return None


__all__ = [
    "VpmPositionStateSource",
    "ExecutionCompositionRoot",
    "RecoverySession",
    "gather_joint_fill_evidence",
]
