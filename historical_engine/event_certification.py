# historical_engine/event_certification.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE F1.
# EVENT CERTIFICATION — ЕДИНСТВЕННЫЙ ДОВЕРЕННЫЙ PRODUCER
# CertifiedAcceptedEvent (F0-OD-B — ACCEPTED владельцем).
#
# НАЗНАЧЕНИЕ (ТЗ Stage F1 §6.1): минимальный доверенный слой, который
# строит CertifiedAcceptedEvent (контракт Stage E,
# exit_contracts/carriers/bar_progression.py) ТОЛЬКО после доказанного
# фактического принятия события реальным runtime processing
# (RuntimeInstance.process_event через EventDispatcher.dispatch).
#
# ПРИНЯТОЕ РЕШЕНИЕ ВЛАДЕЛЬЦА (F0-OD-B, ТЗ F1 §3):
#   * event берётся из фактически обработанного RuntimeEvent;
#   * identity берётся из реального runtime instance;
#   * certification не может быть создана из произвольного словаря,
#     отчёта, пользовательского JSON или неподтверждённой записи;
#   * успешное принятие должно быть доказано конкретным результатом
#     process_event / DispatchOutcome, а не предположением;
#   * до успешного принятия сертификат не существует.
#
# КАК ДОКАЗЫВАЕТСЯ СВЯЗКА DispatchOutcome <-> RuntimeEvent (аудит F1,
# прецедент H.6 DecisionInputAdapter.build_input/_read_trace,
# decision_engine/decision_input.py):
#   1. DispatchOutcome (runtime_orchestration/dispatcher.py:64-74)
#      создаётся ТОЛЬКО диспетчером из EventProcessingResult реального
#      process_event (R-6: значения принимаются, не пересчитываются);
#      accepted=True && reason_code=="OK" && kind=="event" — контракт
#      успешного принятия H.3.
#   2. RuntimeInstance.execution_trace() — append-only журнал (H.3.1,
#      instance.py:756-788): запись {kind:"event", event_id, event_type,
#      sequence_number, stream_epoch, state_version_after, ...}
#      дописывается ТОЛЬКО после фактического коммита события
#      (instance.py:520-530); отклонённое событие записи не оставляет
#      (транзакционность H.3); повтор event_id невозможен
#      (DuplicateEvent). Запись журнала — авторитетное свидетельство
#      принятия КОНКРЕТНОГО события данным экземпляром.
#   3. Producer требует РОВНО ОДНУ запись журнала с ПОЛНЫМ набором
#      видимых журналу полей события: (event_id, sequence_number,
#      event_type, event_time, source, stream_epoch,
#      state_version_after == outcome.state_version_after). Запись
#      журнала несёт ВСЕ идентификационные и временные поля
#      фактически закоммиченного RuntimeEvent (kind/event_id/event_type/
#      sequence_number/event_time/source/stream_epoch/state_version_
#      after — instance.py:520-530), поэтому совпадение по полному
#      набору связывает исход с ТЕМ ЖЕ САМЫМ событием, а не с
#      «похожей записью»: событие-подмена с тем же event_id/
#      sequence_number, но другим event_time или source совпадения не
#      даёт. Отсутствие записи — отказ (исход не доказывает принятие
#      этого события); более одной — отказ (нарушение дедупликации
#      H.3, fail-closed). Честная граница: payload события в журнал не
#      входит (контракт записи H.3), поэтому два события с одинаковым
#      полным набором журнальных полей, но разным payload, на слое
#      trace неразличимы — сертификат payload не переносит (только
#      identity). Расхождение payload ловится ОТДЕЛЬНЫМ слоем
#      (Correction 02; carrier_integration.py): контур снимает
#      parity-наблюдение OHLCV payload ПРИНЯТОГО события в
#      observe_accepted (с объекта события, обработанного runtime,
#      после успешного исхода и успешной сертификации), а
#      correlate_delivery_report сверяет наблюдение с OHLCV каждой
#      записи DeliveryReport (все пять полей, строго, без округления/
#      допусков) — расхождение payload = CorrelationMismatchError.
#   4. Полная identity берётся ТОЛЬКО из реального RuntimeInstance
#      (runtime_instance_id, execution_run_id, instrument_id) и
#      события (stream_epoch); caller-supplied identity не принимается:
#      каждое поле перекрёстно сверяется (event.instrument_id ==
#      instance.instrument_id, event.execution_run_id ==
#      instance.execution_run_id, outcome.runtime_instance_id ==
#      instance.runtime_instance_id, outcome.stream_epoch_after ==
#      event.stream_epoch).
#
# ЧЕСТНАЯ ГРАНИЦА ДОВЕРИЯ (наследует формулировку Stage E):
#   certification остаётся КОНТРАКТОМ ДОВЕРИЯ, а НЕ криптографическим
#   доказательством: теоретически подделанный DispatchOutcome,
#   побитово повторяющий значения реального коммита, не отличим от
#   настоящего. F1 СУЖАЕТ границу технически (ТЗ §3 F0-OD-B):
#   единственный producer-модуль (AST-тест
#   test_stage_f1_import_boundaries.py), обязательность реальных типов
#   (RuntimeEvent/DispatchOutcome/RuntimeInstance), перекрёстная
#   сверка с append-only журналом экземпляра, отсутствие
#   альтернативного публичного пути сборки сертификата. Никакой
#   криптографии, подписей, секретов и внешних сервисов не вводится.
#
# ОДИН КВАЛИФИЦИРУЮЩИЙ ТИП: сертификат строится ТОЛЬКО для принятого
#   BAR_CLOSED (единственное событие, двигающее закрытую bar-прогрессию
#   — Stage E carrier, §6.8.3/§6.8.4). Принятые события других типов
#   этим producer'ом не сертифицируются (typed refusal).
#
# ГРАНИЦЫ ИМПОРТА (ТЗ Stage F1 §9; allowlist, не blacklist):
#   stdlib, strategy_runtime (events/instance), runtime_orchestration
#   (dispatcher — только DispatchOutcome), exit_contracts.carriers
#   (контракты Stage E). ЗАПРЕЩЕНЫ (AST-тест): decision_engine,
#   decision_stream, signal_interpretation, risk_gate, virtual_position,
#   virtual_execution, exit_glue, audit_ledger, execution_audit_glue,
#   historical_engine.virtual_integration (композиция не трогается —
#   F0-OD-A отложена на F2), брокерские/сетевые модули, clock/random,
#   environment. Никакого состояния, часов, случайности.
#
# БЕЗОПАСНОСТЬ: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
#   NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION.

from __future__ import annotations

from typing import Any, Mapping, Tuple

from runtime_orchestration.dispatcher import DispatchOutcome

from exit_contracts.carriers import (
    CALLER_ACCEPTANCE_STATUS_ACCEPTED,
    EVENT_TYPE_BAR_CLOSED,
    CertifiedAcceptedEvent,
)

from strategy_runtime.events import RuntimeEvent, RuntimeEventType
from strategy_runtime.instance import RuntimeInstance

__all__ = [
    "EVENT_CERTIFICATION_REASON_CODES",
    "EventCertificationError",
    "certify_accepted_bar_closed",
]


# --- типизированные отказы сертификации (fail-closed) ----------------------------

# Закрытый словарь причин отказа сертификации (ТЗ §6.1: проверять
# успешный статус, факт принятия, полную identity, корректный event
# type; никакого перевода отказа в False/None/0).
EVENT_CERTIFICATION_REASON_CODES = (
    "EVENT_NOT_RUNTIME_EVENT",
    "OUTCOME_NOT_DISPATCH_OUTCOME",
    "INSTANCE_NOT_RUNTIME_INSTANCE",
    "OUTCOME_NOT_ACCEPTED",
    "OUTCOME_REASON_NOT_OK",
    "OUTCOME_KIND_NOT_EVENT",
    "OUTCOME_INSTANCE_MISMATCH",
    "RUNTIME_INSTRUMENT_MISMATCH",
    "RUNTIME_EXECUTION_RUN_MISMATCH",
    "OUTCOME_STATE_VERSION_INVALID",
    "OUTCOME_STREAM_EPOCH_MISMATCH",
    "TRACE_RECORD_NOT_FOUND",
    "TRACE_RECORD_AMBIGUOUS",
    "EVENT_TYPE_NOT_QUALIFYING",
)


class EventCertificationError(Exception):
    """Отказ сертификации (fail-closed; сертификат не существует).

    Атрибут reason_code — машиночитаемая причина из закрытого словаря
    EVENT_CERTIFICATION_REASON_CODES; refusal НИКОГДА не превращается в
    False/None/0/truthiness-подмену (ТЗ §6.2)."""

    def __init__(self, message: str, *, reason_code: str) -> None:
        if reason_code not in EVENT_CERTIFICATION_REASON_CODES:
            raise ValueError(
                f"reason_code {reason_code!r} вне закрытого словаря "
                "EVENT_CERTIFICATION_REASON_CODES (fail-closed)")
        super().__init__(message)
        self.reason_code = reason_code


def _fail(reason_code: str, detail: str) -> EventCertificationError:
    return EventCertificationError(
        f"event certification: {reason_code}: {detail}",
        reason_code=reason_code)


# --- единственный путь сборки сертификата ----------------------------------------

def certify_accepted_bar_closed(
        *, event: RuntimeEvent, outcome: DispatchOutcome,
        instance: RuntimeInstance) -> CertifiedAcceptedEvent:
    """Сертификация ПРИНЯТОГО BAR_CLOSED события реальным runtime.

    Единственный доверенный путь сборки CertifiedAcceptedEvent вне
    exit_contracts (AST-тест закрепляет: другие production-модули
    сертификаты не создают — F0-OD-B). Принимает ТОЛЬКО реальные
    объекты реального runtime processing: RuntimeEvent (контракт H.3),
    DispatchOutcome (результат EventDispatcher.dispatch того же
    process_event) и RuntimeInstance, чей append-only execution_trace
    доказывает фактический коммитет этого события.

    Отказ — EventCertificationError с reason_code; сертификат при
    отказе не существует. Успех — иммутабельный CertifiedAcceptedEvent
    с acceptance_status = CALLER_ACCEPTANCE_STATUS_ACCEPTED.
    """
    # 1) реальные типы (никаких dict/JSON-суррогатов; ТЗ §6.1).
    if not isinstance(event, RuntimeEvent):
        raise _fail(
            "EVENT_NOT_RUNTIME_EVENT",
            f"event: ожидается RuntimeEvent (контракт H.3); получено "
            f"{type(event).__name__}")
    if not isinstance(outcome, DispatchOutcome):
        raise _fail(
            "OUTCOME_NOT_DISPATCH_OUTCOME",
            f"outcome: ожидается DispatchOutcome (H.5, результат "
            f"EventDispatcher.dispatch); получено "
            f"{type(outcome).__name__}")
    if not isinstance(instance, RuntimeInstance):
        raise _fail(
            "INSTANCE_NOT_RUNTIME_INSTANCE",
            f"instance: ожидается RuntimeInstance (H.3 — источник "
            f"identity и execution_trace); получено "
            f"{type(instance).__name__}")

    # 2) успешный статус принятия (контракт R-6/dispatcher).
    if outcome.accepted is not True:
        raise _fail(
            "OUTCOME_NOT_ACCEPTED",
            f"событие {event.event_id!r}: outcome.accepted="
            f"{outcome.accepted!r} — сертификация возможна ТОЛЬКО "
            "после успешного DispatchOutcome; сертификат не существует")
    if outcome.reason_code != "OK":
        raise _fail(
            "OUTCOME_REASON_NOT_OK",
            f"событие {event.event_id!r}: reason_code="
            f"{outcome.reason_code!r} != 'OK' — исход не является "
            "успешным принятием")
    if outcome.kind != "event":
        # kind == "reset" (RESET_REQUESTED) и kind == None (отказы
        # доставки) сертификации не подлежат: carrier двигают только
        # обычные принятые события; сброс потока — отдельный акт
        # инфраструктуры H.3, не событие прогрессии.
        raise _fail(
            "OUTCOME_KIND_NOT_EVENT",
            f"событие {event.event_id!r}: outcome.kind="
            f"{outcome.kind!r} != 'event' — сертифицируются только "
            "обычные принятые события (reset — отдельный акт H.3)")

    # 3) перекрёстная сверка identity (identity ТОЛЬКО из реального
    #    runtime instance и события; caller-supplied identity
    #    отсутствует BY DESIGN — параметры функции не принимают её).
    if outcome.runtime_instance_id != instance.runtime_instance_id:
        raise _fail(
            "OUTCOME_INSTANCE_MISMATCH",
            f"outcome указывает на runtime_instance_id="
            f"{outcome.runtime_instance_id!r}, а передан экземпляр "
            f"{instance.runtime_instance_id!r} — связка исхода с "
            "экземпляром не доказана")
    if event.instrument_id != instance.instrument_id:
        raise _fail(
            "RUNTIME_INSTRUMENT_MISMATCH",
            f"event.instrument_id={event.instrument_id!r} != "
            f"instance.instrument_id={instance.instrument_id!r} "
            "(H.3 отклонил бы такое событие InstrumentMismatch; "
            "связка не доказана)")
    if event.execution_run_id != instance.execution_run_id:
        raise _fail(
            "RUNTIME_EXECUTION_RUN_MISMATCH",
            f"event.execution_run_id={event.execution_run_id!r} != "
            f"instance.execution_run_id={instance.execution_run_id!r} "
            "(H.3 отклонил бы такое событие ExecutionRunMismatch; "
            "связка не доказана)")

    # 4) state_version_after/stream_epoch_after — строго из исхода.
    state_version_after = outcome.state_version_after
    if isinstance(state_version_after, bool) or \
            not isinstance(state_version_after, int) or \
            state_version_after < 1:
        raise _fail(
            "OUTCOME_STATE_VERSION_INVALID",
            f"событие {event.event_id!r}: state_version_after="
            f"{state_version_after!r} — ожидается int >= 1 "
            "(bool не принимается; accepted исход обязан нести версию "
            "состояния после коммита)")
    if outcome.stream_epoch_after != event.stream_epoch:
        raise _fail(
            "OUTCOME_STREAM_EPOCH_MISMATCH",
            f"событие {event.event_id!r}: stream_epoch_after="
            f"{outcome.stream_epoch_after!r} != event.stream_epoch="
            f"{event.stream_epoch!r} — исход принадлежит другому "
            "потоку событий")

    # 5) доказательство принятия по append-only журналу экземпляра
    #    (прецедент H.6 trace readback; запись дописывается ТОЛЬКО
    #    после коммита — instance.py:520-530).
    matches = _trace_records_for(
        instance, event=event, state_version_after=state_version_after)
    if len(matches) == 0:
        raise _fail(
            "TRACE_RECORD_NOT_FOUND",
            f"событие {event.event_id!r} "
            f"(sequence={event.sequence_number}, epoch="
            f"{event.stream_epoch}, state_version_after="
            f"{state_version_after}): в execution_trace экземпляра "
            f"{instance.runtime_instance_id!r} НЕТ записи о коммите "
            "этого события — исход не доказывает принятие "
            "(сертификат не существует)")
    if len(matches) > 1:
        raise _fail(
            "TRACE_RECORD_AMBIGUOUS",
            f"событие {event.event_id!r}: в execution_trace экземпляра "
            f"{instance.runtime_instance_id!r} НЕСКОЛЬКО ({len(matches)})"
            " совпадающих записей — нарушение дедупликации H.3 "
            "(DuplicateEvent); fail-closed")

    # 6) ТОЛЬКО BAR_CLOSED сертифицируется для bar-прогрессии.
    if event.event_type is not RuntimeEventType.BAR_CLOSED:
        raise _fail(
            "EVENT_TYPE_NOT_QUALIFYING",
            f"event_type {event.event_type.value!r} не сертифицируется "
            f"для закрытой bar-прогрессии: сертифицируется только "
            f"принятый {EVENT_TYPE_BAR_CLOSED} (Stage E carrier §6.8.3/"
            "§6.8.4); сертификат не существует")

    # 7) сборка сертификата: identity из реального экземпляра и
    #    события; альтернативных источников нет.
    return CertifiedAcceptedEvent(
        event_id=event.event_id,
        event_type=EVENT_TYPE_BAR_CLOSED,
        sequence_number=event.sequence_number,
        runtime_instance_id=instance.runtime_instance_id,
        execution_run_id=instance.execution_run_id,
        instrument_id=instance.instrument_id,
        stream_epoch=event.stream_epoch,
        acceptance_status=CALLER_ACCEPTANCE_STATUS_ACCEPTED,
    )


def _trace_records_for(
        instance: RuntimeInstance, *, event: RuntimeEvent,
        state_version_after: int) -> "Tuple[Mapping[str, Any], ...]":
    """Записи append-only журнала экземпляра, совпадающие с событием
    ПО ПОЛНОМУ набору журнальных полей: (event_id, sequence_number,
    event_type, event_time, source, stream_epoch, state_version_after).
    Связка «исход <-> ТЕМ ЖЕ САМЫМ событием», а не «с похожей записью»:
    подмена с тем же event_id/sequence_number, но другим event_time или
    source, совпадения не даёт (payload в журнал не входит — контракт
    записи H.3; граница задокументирована в шапке модуля). Сравнение
    строгих типов: bool не проходит вместо int (event/state_version уже
    провалидированы выше)."""
    expected_event_type = event.event_type.value
    matched: "list[Mapping[str, Any]]" = []
    for record in instance.execution_trace():
        if record.get("kind") != "event":
            continue
        if record.get("event_id") != event.event_id:
            continue
        if record.get("sequence_number") != event.sequence_number:
            continue
        if record.get("event_type") != expected_event_type:
            continue
        if record.get("event_time") != event.event_time:
            continue
        if record.get("source") != event.source:
            continue
        if record.get("stream_epoch") != event.stream_epoch:
            continue
        if record.get("state_version_after") != state_version_after:
            continue
        matched.append(record)
    return tuple(matched)
