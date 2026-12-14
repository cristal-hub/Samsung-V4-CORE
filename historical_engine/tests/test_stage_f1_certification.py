# historical_engine/tests/test_stage_f1_certification.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE F1. Сертификация
# доверенным producer'ом ТОЛЬКО после доказанного принятия реальным
# runtime processing (ТЗ Stage F1 §6.1; F0-OD-B; матрица F0: T-01,
# adversarial-слой; честная граница доверия Stage E).
#
# ГЛАВНОЕ ДОКАЗАТЕЛЬСТВО (аудит F1): связка DispatchOutcome <-> RuntimeEvent
#   * producer принимает исход РЕАЛЬНОГО dispatch (SequentialEventLoop ->
#     EventDispatcher -> RuntimeInstance.process_event) того же события;
#   * каждый успешный исход обязан быть подтверждён append-only журналом
#     экземпляра ПО ПОЛНОМУ набору журнальных полей (event_id,
#     sequence_number, event_type, event_time, source, stream_epoch,
#     state_version_after) — рукотворный «идеальный» исход без записи
#     журнала ОТКАЗ (TRACE_RECORD_NOT_FOUND); исход ДРУГОГО события —
#     отказ; событие-подмена с тем же event_id, но другим event_time/
#     source — отказ;
#   * честная граница (документирована producer'ом и здесь): payload
#     события в журнал не входит (контракт записи H.3), поэтому событие,
#     отличающееся ТОЛЬКО payload, на слое trace неразличимо — сертификат
#     payload не переносит (только identity), а расхождение payload ловит
#     пост-фактум сверка DeliveryReport (test_stage_f1_delivery_correlation).
#
# ВСЕ тесты — на РЕАЛЬНОМ runtime (H.3/H.5): никаких подделок там, где
# тест проверяет реальное поведение; подделки — только там, где
# тестируется отказ producer'а на подделке (adversarial).

from __future__ import annotations

import dataclasses
from types import SimpleNamespace

import pytest

from exit_contracts.carriers import (
    CALLER_ACCEPTANCE_STATUS_ACCEPTED,
    EVENT_TYPE_BAR_CLOSED,
    CertifiedAcceptedEvent,
)
from historical_engine.event_certification import (
    EVENT_CERTIFICATION_REASON_CODES,
    EventCertificationError,
    certify_accepted_bar_closed,
)
from runtime_orchestration.dispatcher import DispatchOutcome
from strategy_runtime.events import RuntimeEvent, RuntimeEventType

from stage_f1_fixtures import (
    DEFAULT_RUN_ID,
    INSTRUMENT_ID,
    assemble_f1_instance,
    make_bar_source,
    make_f1_loop,
)


# --- фабрики и helpers -------------------------------------------------------------

@pytest.fixture()
def f1():
    """Свежий РЕАЛЬНЫЙ контекст: instance + loop + поток из 4 баров
    (детерминированные; event_id зависят только от identity потока)."""
    instance = assemble_f1_instance()
    loop = make_f1_loop(instance)
    _source, events = make_bar_source(bar_count=4)
    return SimpleNamespace(instance=instance, loop=loop, events=events)


def dispatch_one(loop, event) -> DispatchOutcome:
    """РЕАЛЬНАЯ обработка одного события штатным SequentialEventLoop
    (dispatcher -> process_event); возвращает РОВНО один исход (P-7)."""
    result = loop.run((event,))
    assert not result.has_failures
    assert len(result.outcomes) == 1
    return result.outcomes[0]


def certify_or_code(**kwargs) -> EventCertificationError:
    try:
        certify_accepted_bar_closed(**kwargs)
    except EventCertificationError as exc:
        return exc
    raise AssertionError("ожидался EventCertificationError, получен успех")


def accepted_outcome(instance, *, state_version_after: int = 2,
                     stream_epoch_after: int = 1,
                     kind: str = "event",
                     reason_code: str = "OK") -> DispatchOutcome:
    """Рукотворный «идеальный» DispatchOutcome (adversarial-вход:
    подделка, которую producer обязан распознать по журналу)."""
    return DispatchOutcome(
        runtime_instance_id=instance.runtime_instance_id,
        accepted=True, kind=kind, state_version_after=state_version_after,
        stream_epoch_after=stream_epoch_after,
        reason_code=reason_code, error=None)


# --- позитив: сертификация РЕАЛЬНО принятых событий ---------------------------------

def test_f1_certification_of_real_accepted_bar_closed(f1):
    """T-01 (позитив): реальный dispatch -> успешный DispatchOutcome ->
    сертификат с ТОЧНОЙ identity реального экземпляра и события."""
    event = f1.events[0]
    outcome = dispatch_one(f1.loop, event)
    assert outcome.accepted and outcome.reason_code == "OK"
    certificate = certify_accepted_bar_closed(
        event=event, outcome=outcome, instance=f1.instance)
    assert isinstance(certificate, CertifiedAcceptedEvent)
    assert certificate.event_id == event.event_id
    assert certificate.event_type == EVENT_TYPE_BAR_CLOSED
    assert certificate.sequence_number == event.sequence_number == 1
    assert certificate.runtime_instance_id == \
        f1.instance.runtime_instance_id
    assert certificate.execution_run_id == f1.instance.execution_run_id == \
        DEFAULT_RUN_ID
    assert certificate.instrument_id == f1.instance.instrument_id == \
        INSTRUMENT_ID
    assert certificate.stream_epoch == event.stream_epoch == 1
    assert certificate.acceptance_status == CALLER_ACCEPTANCE_STATUS_ACCEPTED


def test_f1_certification_chronology_tape(f1):
    """T-01 (хронология): 4 реальных события -> лента сертификатов
    1..4 в порядке сертификации; identity каждого — реальный экземпляр."""
    tape = []
    for event in f1.events:
        outcome = dispatch_one(f1.loop, event)
        tape.append(certify_accepted_bar_closed(
            event=event, outcome=outcome, instance=f1.instance))
    assert [item.sequence_number for item in tape] == [1, 2, 3, 4]
    assert len({item.event_id for item in tape}) == 4
    assert all(item.event_type == EVENT_TYPE_BAR_CLOSED for item in tape)
    assert all(item.runtime_instance_id == f1.instance.runtime_instance_id
               for item in tape)


def test_f1_certificate_is_immutable_frozen(f1):
    """Сертификат иммутабелен (контракт Stage E): попытка присвоения
    атрибута отклоняется; as_jsonable даёт независимую копию."""
    event = f1.events[0]
    outcome = dispatch_one(f1.loop, event)
    certificate = certify_accepted_bar_closed(
        event=event, outcome=outcome, instance=f1.instance)
    with pytest.raises(dataclasses.FrozenInstanceError):
        certificate.progression_count = 99  # noqa — намеренная подмена
    with pytest.raises(dataclasses.FrozenInstanceError):
        certificate.event_id = "forged-id"
    jsonable = certificate.as_jsonable()
    assert jsonable["event_id"] == certificate.event_id


def test_f1_trace_record_exists_and_binds_outcome(f1):
    """Прямое доказательство журнала: после РЕАЛЬНОГО принятия в
    execution_trace существует РОВНО ОДНА запись события с ПОЛНЫМ
    набором журнальных полей, и state_version_after записи ==
    state_version_after исхода (значения принимаются диспетчером,
    не пересчитываются — R-6)."""
    event = f1.events[0]
    outcome = dispatch_one(f1.loop, event)
    records = [
        record for record in f1.instance.execution_trace()
        if record.get("kind") == "event"
        and record.get("event_id") == event.event_id]
    assert len(records) == 1, (
        "дедупликация H.3: ровно одна журнальная запись на событие")
    record = records[0]
    assert record["sequence_number"] == event.sequence_number
    assert record["event_type"] == event.event_type.value
    assert record["event_time"] == event.event_time
    assert record["source"] == event.source
    assert record["stream_epoch"] == event.stream_epoch
    assert record["state_version_after"] == outcome.state_version_after
    assert outcome.state_version_after >= 1


# --- главное доказательство: исход <-> ТО ЖЕ САМОЕ событие --------------------------

def test_f1_fabricated_perfect_outcome_without_trace_refused(f1):
    """Рукотворный «идеальный» успешный исход для события, которое
    НИКОГДА не обрабатывалось этим экземпляром -> TRACE_RECORD_NOT_FOUND:
    успешный DispatchOutcome сам по себе НЕ доказывает принятие."""
    undispatched = f1.events[3]  # план из 4 событий; ничего не доставлено
    outcome = accepted_outcome(f1.instance, state_version_after=2,
                               stream_epoch_after=undispatched.stream_epoch)
    exc = certify_or_code(event=undispatched, outcome=outcome,
                          instance=f1.instance)
    assert exc.reason_code == "TRACE_RECORD_NOT_FOUND"
    assert undispatched.event_id in str(exc)


def test_f1_outcome_of_another_event_refused(f1):
    """«Похожая запись» не проходит: исход РЕАЛЬНОГО события 2 не
    доказывает принятие события 1 — совпадения (event_id, sequence,
    state_version_after) одновременно нет; отказ с сохранением реального
    исхода второго события."""
    event_1, event_2 = f1.events[0], f1.events[1]
    dispatch_one(f1.loop, event_1)
    outcome_2 = dispatch_one(f1.loop, event_2)
    exc = certify_or_code(event=event_1, outcome=outcome_2,
                          instance=f1.instance)
    assert exc.reason_code == "TRACE_RECORD_NOT_FOUND"


def test_f1_substituted_event_same_id_other_event_time_refused(f1):
    """Событие-подмена с ТЕМ ЖЕ event_id/sequence (event_id потока
    зависит только от identity потока — bar_source._make_event_id), но
    другим event_time -> TRACE_RECORD_NOT_FOUND (полная привязка
    журнального набора; с 6-польной сверкой такая подмена ПРОХОДИЛА бы)."""
    real = f1.events[0]
    outcome = dispatch_one(f1.loop, real)
    forged = dict(real.as_dict())
    forged["event_time"] = f1.events[3].event_time  # другой момент сетки
    forged_event = RuntimeEvent.from_mapping(forged)
    assert forged_event.event_id == real.event_id  # подмена неразличима по id
    exc = certify_or_code(event=forged_event, outcome=outcome,
                          instance=f1.instance)
    assert exc.reason_code == "TRACE_RECORD_NOT_FOUND"


def test_f1_substituted_event_same_id_other_source_refused(f1):
    """Событие-подмена с тем же event_id/sequence/event_time, но другим
    source (identity ИСТОЧНИКА данных) -> TRACE_RECORD_NOT_FOUND."""
    real = f1.events[0]
    outcome = dispatch_one(f1.loop, real)
    forged = dict(real.as_dict())
    forged["source"] = "forged_source_label"
    forged_event = RuntimeEvent.from_mapping(forged)
    assert forged_event.event_id == real.event_id
    assert forged_event.event_time == real.event_time
    exc = certify_or_code(event=forged_event, outcome=outcome,
                          instance=f1.instance)
    assert exc.reason_code == "TRACE_RECORD_NOT_FOUND"


def test_f1_honest_boundary_payload_only_substitute_same_certificate(f1):
    """ЧЕСТНАЯ ГРАНИЦА (документирована producer'ом): подмена, отличающаяся
    ТОЛЬКО payload бара (все журнальные поля совпадают), на слое trace
    неразличима -> сертификат ТОЖДЕСТВЕНЕН сертификату реального события.
    Сертификат переносит ТОЛЬКО identity, не payload; расхождение payload
    ловит пост-фактум сверка с DeliveryReport (OHLCV каждой записи).
    Никакого криптографического заявления: это контракт доверия."""
    real = f1.events[0]
    outcome = dispatch_one(f1.loop, real)
    forged = dict(real.as_dict())
    bar = dict(forged["payload"]["bar"])
    bar["close"] = bar["open"]  # другой payload, ВАЛИДНАЯ геометрия
    forged["payload"] = {"bar": bar}
    forged_event = RuntimeEvent.from_mapping(forged)
    assert forged_event.event_id == real.event_id
    certificate_real = certify_accepted_bar_closed(
        event=real, outcome=outcome, instance=f1.instance)
    certificate_forged = certify_accepted_bar_closed(
        event=forged_event, outcome=outcome, instance=f1.instance)
    assert certificate_forged == certificate_real


def test_f1_cross_instance_outcome_refused(f1):
    """Исход другого экземпляра не сертифицируется: перекрёстная сверка
    runtime_instance_id (outcome <-> переданный экземпляр)."""
    instance_a = f1.instance
    instance_b = assemble_f1_instance(instrument_id="inst_f1_other_b",
                                      runtime_prefix="rti_f1b")
    loop_b = make_f1_loop(instance_b)
    _src_b, events_b = make_bar_source(instrument_id="inst_f1_other_b")
    outcome_b = dispatch_one(loop_b, events_b[0])
    event_a = f1.events[0]
    outcome_a = dispatch_one(f1.loop, event_a)
    # исход B с событием B, но экземпляр A -> OUTCOME_INSTANCE_MISMATCH
    exc = certify_or_code(event=events_b[0], outcome=outcome_b,
                          instance=instance_a)
    assert exc.reason_code == "OUTCOME_INSTANCE_MISMATCH"
    # исход A с событием A, но экземпляр B -> OUTCOME_INSTANCE_MISMATCH
    exc = certify_or_code(event=event_a, outcome=outcome_a,
                          instance=instance_b)
    assert exc.reason_code == "OUTCOME_INSTANCE_MISMATCH"


# --- adversarial: отказанные/неквалифицирующие события и исходы ---------------------

def test_f1_rejected_event_never_certified_and_never_in_trace(f1):
    """Отказанное runtime'ом событие (gap: sequence 2 при пустом курсоре):
    исход H3_REJECTED -> отказ OUTCOME_NOT_ACCEPTED; запись журнала НЕ
    создана (транзакционность H.3) — сертификат невозможен физически."""
    gap_event = f1.events[1]  # sequence_number == 2, курсор ожидает 1
    result = f1.loop.run((gap_event,))
    assert result.has_failures
    outcome = result.outcomes[0]
    assert outcome.accepted is False
    assert outcome.reason_code == "H3_REJECTED"
    exc = certify_or_code(event=gap_event, outcome=outcome,
                          instance=f1.instance)
    assert exc.reason_code == "OUTCOME_NOT_ACCEPTED"
    # Транзакционность H.3: отклонённое событие не оставило записи.
    records = [record for record in f1.instance.execution_trace()
               if record.get("event_id") == gap_event.event_id]
    assert not records


def test_f1_hand_made_rejected_outcome_refused(f1):
    event = f1.events[0]
    dispatch_one(f1.loop, event)  # фон: экземпляр обработал событие 1
    forged = DispatchOutcome(
        runtime_instance_id=f1.instance.runtime_instance_id,
        accepted=False, kind=None, state_version_after=None,
        stream_epoch_after=None, reason_code="H3_REJECTED",
        error="RuntimeError: forged")
    exc = certify_or_code(event=event, outcome=forged,
                          instance=f1.instance)
    assert exc.reason_code == "OUTCOME_NOT_ACCEPTED"


def test_f1_reason_code_not_ok_refused(f1):
    """accepted=True, но reason_code != 'OK' — исход не является
    успешным принятием (контракт R-6/dispatcher)."""
    event = f1.events[0]
    dispatch_one(f1.loop, event)
    outcome = accepted_outcome(f1.instance, reason_code="H3_REJECTED")
    exc = certify_or_code(event=event, outcome=outcome,
                          instance=f1.instance)
    assert exc.reason_code == "OUTCOME_REASON_NOT_OK"


def test_f1_reset_kind_refused_real_reset_event(f1):
    """РЕАЛЬНЫЙ RESET_REQUESTED (принятый, kind='reset') не
    сертифицируется: reset — отдельный акт инфраструктуры H.3, не
    событие прогрессии (OD-10; без скрытого следования сбросам)."""
    reset_event = RuntimeEvent.from_mapping({
        "event_id": "reset-requested-f1-1",
        "event_type": "RESET_REQUESTED",
        "instrument_id": f1.instance.instrument_id,
        "event_time": "2026-01-05T10:00:00Z",
        "sequence_number": 1,
        "payload": {},
        "source": "stage_f1_fixture",
        "execution_run_id": DEFAULT_RUN_ID,
        "stream_epoch": 1,
    })
    outcome = dispatch_one(f1.loop, reset_event)
    assert outcome.accepted and outcome.kind == "reset"
    exc = certify_or_code(event=reset_event, outcome=outcome,
                          instance=f1.instance)
    assert exc.reason_code == "OUTCOME_KIND_NOT_EVENT"


def test_f1_market_data_event_not_qualifying(f1):
    """РЕАЛЬНОЕ принятое MARKET_DATA_UPDATE не сертифицируется:
    квалифицируется ТОЛЬКО принятый BAR_CLOSED (§6.8.3/§6.8.4) —
    typed refusal, а не silent no-op на уровне producer'а."""
    market_event = RuntimeEvent.from_mapping({
        "event_id": "market-update-f1-1",
        "event_type": "MARKET_DATA_UPDATE",
        "instrument_id": f1.instance.instrument_id,
        "event_time": "2026-01-05T10:00:00Z",
        "sequence_number": 1,
        "payload": {"price": 100.5},
        "source": "stage_f1_fixture",
        "execution_run_id": DEFAULT_RUN_ID,
        "stream_epoch": 1,
    })
    outcome = dispatch_one(f1.loop, market_event)
    assert outcome.accepted and outcome.kind == "event"
    exc = certify_or_code(event=market_event, outcome=outcome,
                          instance=f1.instance)
    assert exc.reason_code == "EVENT_TYPE_NOT_QUALIFYING"


def test_f1_state_version_after_invalid_refused(f1):
    event = f1.events[0]
    dispatch_one(f1.loop, event)
    for invalid in (0, None, True, 1.5, "2"):
        outcome = DispatchOutcome(
            runtime_instance_id=f1.instance.runtime_instance_id,
            accepted=True, kind="event", state_version_after=invalid,
            stream_epoch_after=1, reason_code="OK", error=None)
        exc = certify_or_code(event=event, outcome=outcome,
                              instance=f1.instance)
        assert exc.reason_code == "OUTCOME_STATE_VERSION_INVALID", invalid


def test_f1_stream_epoch_mismatch_refused(f1):
    event = f1.events[0]
    dispatch_one(f1.loop, event)
    outcome = accepted_outcome(f1.instance, state_version_after=2,
                               stream_epoch_after=2)  # событие эпохи 1
    exc = certify_or_code(event=event, outcome=outcome,
                          instance=f1.instance)
    assert exc.reason_code == "OUTCOME_STREAM_EPOCH_MISMATCH"


def test_f1_instrument_and_run_mismatch_refused(f1):
    """Перекрёстная сверка identity события с реальным экземпляром:
    чужой instrument_id / execution_run_id (H.3 отклонил бы такие
    события; producer перепроверяет независимо)."""
    event = f1.events[0]
    dispatch_one(f1.loop, event)
    forged_wrong_instrument = dict(event.as_dict())
    forged_wrong_instrument["instrument_id"] = "inst_f1_other_b"
    exc = certify_or_code(
        event=RuntimeEvent.from_mapping(forged_wrong_instrument),
        outcome=accepted_outcome(f1.instance, state_version_after=2),
        instance=f1.instance)
    assert exc.reason_code == "RUNTIME_INSTRUMENT_MISMATCH"
    forged_wrong_run = dict(event.as_dict())
    forged_wrong_run["execution_run_id"] = "run_f1_foreign_run"
    exc = certify_or_code(
        event=RuntimeEvent.from_mapping(forged_wrong_run),
        outcome=accepted_outcome(f1.instance, state_version_after=2),
        instance=f1.instance)
    assert exc.reason_code == "RUNTIME_EXECUTION_RUN_MISMATCH"


def test_f1_surrogates_refused_dict_json_report_shapes(f1):
    """F0-OD-B: certification не может быть создана из произвольного
    словаря/JSON/отчёта — суррогаты RuntimeEvent/DispatchOutcome/
    RuntimeInstance отклоняются до любых проверок содержимого."""
    event = f1.events[0]
    dispatch_one(f1.loop, event)
    outcome = dispatch_one(f1.loop, f1.events[1])
    exc = certify_or_code(event=event.as_dict(), outcome=outcome,
                          instance=f1.instance)
    assert exc.reason_code == "EVENT_NOT_RUNTIME_EVENT"
    exc = certify_or_code(event=event,
                          outcome=dataclasses.asdict(outcome),
                          instance=f1.instance)
    assert exc.reason_code == "OUTCOME_NOT_DISPATCH_OUTCOME"
    exc = certify_or_code(event=event, outcome=outcome,
                          instance=object())
    assert exc.reason_code == "INSTANCE_NOT_RUNTIME_INSTANCE"
    # Словарь-подделка всего набора аргументов (user JSON) — отказ.
    exc = certify_or_code(event={"event_id": event.event_id},
                          outcome={"accepted": True},
                          instance={"runtime_instance_id":
                                    f1.instance.runtime_instance_id})
    assert exc.reason_code == "EVENT_NOT_RUNTIME_EVENT"


def test_f1_error_reason_codes_closed_dictionary():
    """Закрытый словарь причин: неизвестный reason_code в ошибке
    запрещён (ValueError при конструировании); полный словарь —
    ровно 14 типовизированных отказов."""
    assert len(EVENT_CERTIFICATION_REASON_CODES) == 14
    with pytest.raises(ValueError):
        EventCertificationError("forged", reason_code="NOT_A_CODE")
    for code in EVENT_CERTIFICATION_REASON_CODES:
        error = EventCertificationError(f"probe {code}", reason_code=code)
        assert error.reason_code == code
