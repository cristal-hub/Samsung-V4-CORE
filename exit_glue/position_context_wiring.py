# exit_glue/position_context_wiring.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE C.
# PositionContext wiring — provisioning call-site: сборка якоря из
# composition context, вызов провайдера, класс B приём, отдельный канал
# поставки конверта, детерминированный provenance.
#
# НОРМАТИВНАЯ ОСНОВА:
#   * Ратификация владельца OD-2b §3.1: PositionContext — ПАРАЛЛЕЛЬНЫЙ
#     канал; BlockExecutionContext v1 остаётся байт-идентичным (§9.1;
#     G-1); никакой smuggle-подмены через скрытые поля.
#   * Спецификация HE-P16 §8.1(5)/(13)/(14), §15.2 (glue вне защищённых
#     пакетов), §15.3 (направление зависимостей), §16.2 (Stage C
#     allowlist: exit_glue/position_context_wiring.py — новый файл).
#   * Инварианты §19: I-2/I-3 (N-1/точный якорь), I-8 (VPM единственный
#     владелец), I-13 (никаких нулей), I-17/I-18 (никаких broker/network/
#     активации исполнения).
#
# ПРАВИЛА МОДУЛЯ (ТЗ Stage C §9):
#   * ТОЛЬКО provisioning: никаких exit-условий, ExitResult, адаптации в
#     bool, вызовов Decision Engine, сигналов, ордеров, fills, мутаций
#     VPM, активации исполнения (§9.2; G-6; AST-тесты).
#   * Composition context потребляется read-only и duck-typed
#     (прецедент VpmPositionStateSource virtual_execution/composition.py:
#     «класс менеджера НЕ импортируется; зависимость внедряется duck-
#     typed») — exit_glue НЕ импортирует strategy_runtime.
#   * VPM фасад — РОВНО публичные чтения (position_view,
#     confirmed_watermark, journal.journal_for + verify_record); никакой
#     мутации (прецедент классификации отказов composition.py коррекция C
#     §3.1: PositionInputError -> AMBIGUOUS; неожиданное исключение ->
#     UNAVAILABLE; неверный тип -> INVALID).
#   * Статусы провайдера НЕ перемапливаются (G-4); собственные отказы
#     wiring — типизированное исключение PositionContextProvisioningError
#     с закрытым словарём причин (никакого silent-ignore).
#
# N-1 TIMING (ТЗ §8; §8.1(5)): provision() вызывается composition'ом
# ПОСЛЕ начала обработки события N (RuntimeState, переданный в вызов,
# — committed N-1 состояние: эффекты события N коммитятся в runtime
# ТОЛЬКО после успеха всех блоков) и ДО исполнения блоков. VPM-мутации
# происходят только в fill-пути композиции (composition.py:789 advance),
# никогда во время block execution — интерливинг структурно исключён.
# Провайдер читает VPM РОВНО один раз на вызов; кэширования нет.
#
# ГРАНИЦЫ ИМПОРТА (§15.4; ТЗ §11): stdlib + exit_contracts (контракт +
# провайдер) + virtual_position ПАКЕТНЫЙ публичный импорт (PositionView,
# PositionInputError — прецедент virtual_execution/composition.py:62).
# ЗАПРЕЩЕНО: decision_engine, decision_stream, signal_interpretation,
# risk_gate, virtual_execution, execution_audit_glue, strategy_runtime,
# broker/network/candidate, приватные подмодули virtual_position.*
# (AST-тест закрепляет). [FACT] пакетный __init__ virtual_position
# выполняет bootstrap-импорт H.6/H.7 пакетов — существующая архитектура
# репозитория, не создаваемая Stage C; письменные импорты этого модуля
# ограничены allowlist'ом выше (AST-тест).

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Optional, Tuple

from exit_contracts.position_context import PositionContextFactory
from exit_contracts.providers.position_context_provider import (
    FACADE_POSITION_VIEW_AMBIGUOUS,
    FACADE_POSITION_VIEW_INVALID,
    FACADE_POSITION_JOURNAL_TAMPERED,
    FACADE_POSITION_JOURNAL_UNAVAILABLE,
    FACADE_POSITION_VIEW_UNAVAILABLE,
    FACADE_STATE_WATERMARK_UNAVAILABLE,
    ExpectedAnchor,
    FacadeReadError,
    PositionContextProvider,
    PositionContextResult,
    ProviderStatus,
    ProvisioningAnchor,
    VirtualPositionReadFacade,
)
from virtual_position import PositionInputError, PositionView

_MISSING = object()


# --- закрытые словари причин wiring ------------------------------------------

# структурные отказы composition context (typed exception)
WIRING_IDENTITY_STRUCTURE_INVALID = "WIRING_IDENTITY_STRUCTURE_INVALID"
WIRING_STATE_STRUCTURE_INVALID = "WIRING_STATE_STRUCTURE_INVALID"
WIRING_EVENT_STRUCTURE_INVALID = "WIRING_EVENT_STRUCTURE_INVALID"
# перекрестные сверки composition context (typed exception)
WIRING_RUN_IDENTITY_MISMATCH = "RUN_IDENTITY_MISMATCH"
WIRING_INSTRUMENT_MISMATCH = "INSTRUMENT_MISMATCH"
WIRING_STREAM_EPOCH_MISMATCH = "STREAM_EPOCH_MISMATCH"
# защитные исходы после вызова провайдера (typed OUTCOME, не exception)
WIRING_CONTEXT_RECEPTION_FAILED = "CONTEXT_RECEPTION_FAILED"
WIRING_RESULT_INVARIANT_VIOLATED = "PROVIDER_RESULT_INVARIANT_VIOLATED"

_PROVIDER_STATUSES = ("OPEN", "FLAT", "MISSING", "INVALID")


class PositionContextProvisioningError(Exception):
    """Типизированный отказ wiring ДО вызова провайдера (структура/
    консистентность composition context; закрытый словарь reason;
    прецедент PositionStateSourceUnavailable — исходное исключение
    сохраняется цепочкой __cause__). Никогда не возникает ПОСЛЕ
    успешного вызова провайдера: пост-провайдерные исходы — типизированные
    INVALID-результаты (см. ProvisioningOutcome)."""

    def __init__(self, reason: str, detail: str) -> None:
        super().__init__(f"{reason}: {detail}")
        self.reason = reason
        self.detail = detail


# --- конкретный read-only фасад поверх публичных API VPM ----------------------

class VpmPositionReadFacade(VirtualPositionReadFacade):
    """Реализация VirtualPositionReadFacade РОВНО поверх публичных
    чтений VirtualPositionManager (позиция менеджера внедряется
    duck-typed; класс менеджера не импортируется — ED-19 прецедент).
    Классификация отказов — единообразная таблица композиционного корня
    (composition.py коррекция C §3.1):
      * position_view(rid) == None -> возврат None (задокументированное
        условие «view не может быть произведён»; провайдер -> MISSING);
      * PositionInputError (структурный отказ производства вида, >1
        открытых слотов [FACT manager.py:1772-1777]) -> FACADE_
        POSITION_VIEW_AMBIGUOUS (произвольный слот НЕ выбирается);
      * неожиданное исключение источника -> FACADE_POSITION_VIEW_
        UNAVAILABLE (источник недоступен);
      * результат не PositionView -> FACADE_POSITION_VIEW_INVALID;
      * confirmed_watermark/journal-чтения: неожиданное исключение ->
        *_UNAVAILABLE; несамоверифицируемая запись журнала ->
        POSITION_JOURNAL_TAMPERED.
    Никакой мутации VPM (AST-тест закрепляет)."""

    def __init__(self, position_manager: Any) -> None:
        if position_manager is None:
            raise PositionContextProvisioningError(
                WIRING_IDENTITY_STRUCTURE_INVALID,
                "VpmPositionReadFacade: position_manager обязателен")
        self._vpm = position_manager

    def read_position_view(self, rid: str) -> Optional[PositionView]:
        try:
            view = self._vpm.position_view(rid)
        except FacadeReadError:
            raise
        except PositionInputError as error:
            raise FacadeReadError(
                FACADE_POSITION_VIEW_AMBIGUOUS,
                f"position_view({rid!r}) отказался: "
                f"{type(error).__name__}: {error}") from error
        except Exception as error:
            raise FacadeReadError(
                FACADE_POSITION_VIEW_UNAVAILABLE,
                f"position_view({rid!r}) отказался: "
                f"{type(error).__name__}: {error}") from error
        if view is None:
            return None
        if not isinstance(view, PositionView):
            raise FacadeReadError(
                FACADE_POSITION_VIEW_INVALID,
                f"position_view({rid!r}): ожидается публичный PositionView"
                f"; получено {type(view).__name__}")
        return view

    def read_state_watermark(self,
                             rid: str) -> Optional[Tuple[int, int]]:
        try:
            watermark = self._vpm.confirmed_watermark(rid)
        except FacadeReadError:
            raise
        except Exception as error:
            raise FacadeReadError(
                FACADE_STATE_WATERMARK_UNAVAILABLE,
                f"confirmed_watermark({rid!r}) отказался: "
                f"{type(error).__name__}: {error}") from error
        if watermark is None:
            return None
        if isinstance(watermark, bool) or not isinstance(watermark, tuple) \
                or len(watermark) != 2:
            raise FacadeReadError(
                FACADE_POSITION_VIEW_INVALID,
                f"confirmed_watermark({rid!r}): ожидается кортеж "
                f"(stream_epoch, state_version); получено {watermark!r}")
        return (int(watermark[0]), int(watermark[1]))

    def read_position_journal(self, rid: str) -> Tuple[Mapping, ...]:
        try:
            journal = self._vpm.journal
            records = journal.journal_for(rid)
        except FacadeReadError:
            raise
        except Exception as error:
            raise FacadeReadError(
                FACADE_POSITION_JOURNAL_UNAVAILABLE,
                f"journal_for({rid!r}) отказался: "
                f"{type(error).__name__}: {error}") from error
        verified = []
        for record in records:
            try:
                journal.verify_record(record)
            except Exception as error:
                raise FacadeReadError(
                    FACADE_POSITION_JOURNAL_TAMPERED,
                    f"journal_for({rid!r}): запись журнала не "
                    f"самоверифицируема: {type(error).__name__}: "
                    f"{error}") from error
            verified.append(record)
        return tuple(verified)


# --- provenance (ТЗ §9(7); G-5: детерминированный, без часов/случая) ---------

@dataclass(frozen=True)
class ProvisioningProvenance:
    """Детерминированный provenance provisioning (G-5): событие,
    шести-компонентный якорь, статус провайдера, context_id/hash при
    наличии, typed reason при отсутствии. Никакого wall-clock времени,
    случайных trace-id или environment-значений."""

    runtime_instance_id: str
    execution_run_id: str
    instrument_id: str
    anchor_stream_epoch: Optional[int]
    anchor_state_version: Optional[int]
    anchor_state_sha256: Optional[str]
    event_id: Optional[str]
    event_sequence_number: Optional[int]
    event_stream_epoch: Optional[int]
    provider_status: str                 # OPEN/FLAT/MISSING/INVALID
    context_id: Optional[str]
    position_state_sha256: Optional[str]
    reason: Optional[str]

    def __post_init__(self) -> None:
        if self.provider_status not in _PROVIDER_STATUSES:
            raise ValueError(
                "ProvisioningProvenance: provider_status "
                f"{self.provider_status!r} вне закрытого словаря "
                f"{list(_PROVIDER_STATUSES)}")


@dataclass(frozen=True)
class ProvisioningOutcome:
    """Типизированный результат provisioning (ТЗ §9(8); G-2/G-4).

    provider_status — статус провайдера БЕЗ перемаппинга; context —
    конверт TC-1, передаваемый ОТДЕЛЬНЫМ каналом (BlockExecutionContext
    v1 не затрагивается); reason — typed reason провайдера/wiring."""

    provider_status: ProviderStatus
    context: Optional[object]
    reason: Optional[str]
    provenance: ProvisioningProvenance

    def __post_init__(self) -> None:
        if not isinstance(self.provider_status, ProviderStatus):
            raise ValueError(
                "ProvisioningOutcome: 'provider_status': ожидается "
                f"ProviderStatus; получено "
                f"{type(self.provider_status).__name__}")
        if self.provider_status in (ProviderStatus.OPEN,
                                    ProviderStatus.FLAT):
            if self.context is None:
                raise ValueError(
                    "ProvisioningOutcome: OPEN/FLAT обязаны нести "
                    "контекст отдельным каналом")
            if self.reason is not None:
                raise ValueError(
                    "ProvisioningOutcome: OPEN/FLAT не несут reason")
        else:
            if self.context is not None:
                raise ValueError(
                    "ProvisioningOutcome: MISSING/INVALID не несут "
                    "контекста (конверта не существует, §6.1.2)")
            if isinstance(self.reason, bool) or \
                    not isinstance(self.reason, str) or not self.reason:
                raise ValueError(
                    "ProvisioningOutcome: MISSING/INVALID требуют "
                    f"непустой typed reason; получено {self.reason!r}")


# --- строгие duck-typed валидаторы composition context -----------------------

def _attr(obj: Any, name: str) -> Any:
    return getattr(obj, name, _MISSING)


def _require_str_attr(obj: Any, name: str,
                      reason: str = WIRING_IDENTITY_STRUCTURE_INVALID) -> str:
    value = _attr(obj, name)
    if value is _MISSING or isinstance(value, bool) or \
            not isinstance(value, str) or not value:
        raise PositionContextProvisioningError(
            reason,
            f"composition context: атрибут '{name}' обязан быть непустой "
            f"строкой; получено {value!r}")
    return value


def _require_int_attr(obj: Any, name: str,
                      reason: str = WIRING_STATE_STRUCTURE_INVALID) -> int:
    value = _attr(obj, name)
    if value is _MISSING or isinstance(value, bool) or \
            not isinstance(value, int) or value < 1:
        raise PositionContextProvisioningError(
            reason,
            f"composition context: атрибут '{name}' обязан быть int >= 1 "
            f"(bool запрещён); получено {value!r}")
    return value


# --- wiring (ТЗ §9) -----------------------------------------------------------

class PositionContextWiring:
    """Stage C provisioning glue (§9): composition context -> якорь ->
    провайдер -> класс B приём -> отдельный канал + provenance.

    Экземпляр stateless по позиции: он держит ТОЛЬКО read-only фасад;
    провайдер конструируется НА КАЖДЫЙ provisioning (никакого кэша
    конвертов между событиями, P-11). Решение exit-условий, создание
    ExitResult, сигналов, ордеров, fills, мутация VPM и активация
    исполнения ЗАПРЕЩЕНЫ (§9.2; G-6)."""

    def __init__(self, vpm_read: VirtualPositionReadFacade) -> None:
        if not isinstance(vpm_read, VirtualPositionReadFacade):
            raise PositionContextProvisioningError(
                WIRING_IDENTITY_STRUCTURE_INVALID,
                "PositionContextWiring: 'vpm_read': ожидается "
                f"VirtualPositionReadFacade; получено "
                f"{type(vpm_read).__name__}")
        self._vpm_read = vpm_read

    def provision(self, *, identity: Any, state: Any,
                  event: Any) -> ProvisioningOutcome:
        """Одна операция provisioning события N (N-1 semantics, §8.1(5)).

        identity — composition identity экземпляра (duck-typed:
        runtime_instance_id / execution_run_id / instrument_id; прецедент
        RuntimeInstanceIdentity H.3 identity.py:92-130);
        state — committed runtime state на момент начала события N
        (duck-typed: state_version / event_stream_epoch; прецедент
        RuntimeState H.3 state.py:124-141);
        event — текущее событие (duck-typed: event_id /
        sequence_number / stream_epoch / execution_run_id /
        instrument_id; прецедент RuntimeEvent H.3 events.py:183-210).

        Вызывается composition'ом ПОСЛЕ начала обработки события N и ДО
        исполнения блоков; никакой интерливинг внутри транзакции.
        """
        # 1) чтение composition context (read-only, строго duck-typed)
        runtime_instance_id = _require_str_attr(identity,
                                                "runtime_instance_id")
        identity_run_id = _require_str_attr(identity, "execution_run_id")
        identity_instrument = _require_str_attr(identity, "instrument_id")
        state_version = _require_int_attr(state, "state_version")
        state_epoch = _require_int_attr(state, "event_stream_epoch")
        event_id = _require_str_attr(event, "event_id",
                                     WIRING_EVENT_STRUCTURE_INVALID)
        event_sequence = _attr(event, "sequence_number")
        if event_sequence is _MISSING or \
                isinstance(event_sequence, bool) or \
                not isinstance(event_sequence, int) or event_sequence < 0:
            raise PositionContextProvisioningError(
                WIRING_EVENT_STRUCTURE_INVALID,
                f"composition event: 'sequence_number' обязан быть "
                f"int >= 0; получено {event_sequence!r}")
        event_epoch = _require_int_attr(event, "stream_epoch",
                                        WIRING_EVENT_STRUCTURE_INVALID)
        event_run_id = _require_str_attr(event, "execution_run_id",
                                         WIRING_EVENT_STRUCTURE_INVALID)
        event_instrument = _require_str_attr(event, "instrument_id",
                                             WIRING_EVENT_STRUCTURE_INVALID)

        # 2) перекрестные сверки composition context (G-3: без
        # подстановок; два независимых источника identity)
        if event_run_id != identity_run_id:
            raise PositionContextProvisioningError(
                WIRING_RUN_IDENTITY_MISMATCH,
                f"event.execution_run_id {event_run_id!r} != "
                f"identity.execution_run_id {identity_run_id!r}")
        if event_instrument != identity_instrument:
            raise PositionContextProvisioningError(
                WIRING_INSTRUMENT_MISMATCH,
                f"event.instrument_id {event_instrument!r} != "
                f"identity.instrument_id {identity_instrument!r}")
        if event_epoch != state_epoch:
            raise PositionContextProvisioningError(
                WIRING_STREAM_EPOCH_MISMATCH,
                f"event.stream_epoch {event_epoch!r} != "
                f"state.event_stream_epoch {state_epoch!r}")

        # 3) якорь composition (пять компонент; шестая закрепляется
        # после provisioning из хеша фабричного конверта — см.
        # реконциляцию провайдера)
        anchor = ProvisioningAnchor(
            runtime_instance_id=runtime_instance_id,
            execution_run_id=identity_run_id,
            instrument_id=identity_instrument,
            stream_epoch=state_epoch,
            state_version=state_version)

        # 4) провайдер НА КАЖДЫЙ вызов (никакого кэша, P-11); момент
        # вызова = N-1 committed состояние (§8.1(5))
        provider = PositionContextProvider(self._vpm_read, anchor)
        result = provider.build_for_event()

        # 5) защитная проверка инвариантов результата провайдера
        # (adversarial §13(18)): типизированный INVALID-исход, не
        # исключение и не доставка недостоверного конверта
        result_ok = self._result_invariants_ok(result)
        if not result_ok:
            return self._outcome_invalid(
                anchor, event_id, event_sequence, event_epoch,
                WIRING_RESULT_INVARIANT_VIOLATED,
                f"результат провайдера violates инварианты "
                f"(status={result.status.value!r}) — доставка "
                "запрещена (fail-closed)")

        # 6) класс B приём: verify_fresh против полного закреплённого
        # якоря (ТЗ §9(5)); защитный gate — конверт доставляется ТОЛЬКО
        # после успешной проверки приёма
        context = result.context
        if context is not None:
            pinned = ExpectedAnchor.pinned_from(
                anchor,
                state_sha256=context.position_state_sha256)
            try:
                PositionContextFactory.verify_fresh(
                    context,
                    expected_runtime_instance_id=pinned.runtime_instance_id,
                    expected_execution_run_id=pinned.execution_run_id,
                    expected_instrument_id=pinned.instrument_id,
                    expected_stream_epoch=pinned.stream_epoch,
                    expected_state_version=pinned.state_version,
                    expected_state_sha256=pinned.state_sha256)
            except Exception as error:
                return self._outcome_invalid(
                    anchor, event_id, event_sequence, event_epoch,
                    WIRING_CONTEXT_RECEPTION_FAILED,
                    f"конверт не прошёл класс B приём (verify_fresh): "
                    f"{type(error).__name__}: {error} — доставка "
                    "запрещена (fail-closed)")
            anchor_sha = pinned.state_sha256
        else:
            anchor_sha = None

        provenance = ProvisioningProvenance(
            runtime_instance_id=anchor.runtime_instance_id,
            execution_run_id=anchor.execution_run_id,
            instrument_id=anchor.instrument_id,
            anchor_stream_epoch=anchor.stream_epoch,
            anchor_state_version=anchor.state_version,
            anchor_state_sha256=anchor_sha,
            event_id=event_id,
            event_sequence_number=event_sequence,
            event_stream_epoch=event_epoch,
            provider_status=result.status.value,
            context_id=(context.context_id if context is not None
                        else None),
            position_state_sha256=(
                context.position_state_sha256
                if context is not None else None),
            reason=result.reason)

        # 7) отдельный канал: конверт возвращается в outcome, НИКОГДА не
        # встраивается в BlockExecutionContext v1 (§9.1; G-1/G-2)
        return ProvisioningOutcome(provider_status=result.status,
                                   context=context,
                                   reason=result.reason,
                                   provenance=provenance)

    # --- служебные ------------------------------------------------------------

    @staticmethod
    def _result_invariants_ok(result: PositionContextResult) -> bool:
        """Защитная перекрестная проверка инвариантов PositionContextResult
        (ТЗ §13(18)); конструирование уже закрепляет инварианты — здесь
        проверяется СОГЛАСОВАННОСТЬ содержимого (status/context/reason)."""
        if not isinstance(result, PositionContextResult):
            return False
        if result.status in (ProviderStatus.OPEN, ProviderStatus.FLAT):
            from exit_contracts.position_context import PositionContext
            return isinstance(result.context, PositionContext) and \
                result.reason is None
        return result.context is None and \
            isinstance(result.reason, str) and bool(result.reason)

    def _outcome_invalid(self, anchor: ProvisioningAnchor,
                         event_id: str, event_sequence: int,
                         event_epoch: int, reason: str,
                         detail: str) -> ProvisioningOutcome:
        provenance = ProvisioningProvenance(
            runtime_instance_id=anchor.runtime_instance_id,
            execution_run_id=anchor.execution_run_id,
            instrument_id=anchor.instrument_id,
            anchor_stream_epoch=anchor.stream_epoch,
            anchor_state_version=anchor.state_version,
            anchor_state_sha256=None,
            event_id=event_id,
            event_sequence_number=event_sequence,
            event_stream_epoch=event_epoch,
            provider_status=ProviderStatus.INVALID.value,
            context_id=None,
            position_state_sha256=None,
            reason=f"{reason}: {detail}")
        return ProvisioningOutcome(provider_status=ProviderStatus.INVALID,
                                   context=None,
                                   reason=provenance.reason,
                                   provenance=provenance)


__all__ = [
    "VpmPositionReadFacade",
    "PositionContextProvisioningError",
    "ProvisioningProvenance",
    "ProvisioningOutcome",
    "PositionContextWiring",
    "WIRING_IDENTITY_STRUCTURE_INVALID",
    "WIRING_STATE_STRUCTURE_INVALID",
    "WIRING_EVENT_STRUCTURE_INVALID",
    "WIRING_RUN_IDENTITY_MISMATCH",
    "WIRING_INSTRUMENT_MISMATCH",
    "WIRING_STREAM_EPOCH_MISMATCH",
    "WIRING_CONTEXT_RECEPTION_FAILED",
    "WIRING_RESULT_INVARIANT_VIOLATED",
]
