# historical_engine/tests/test_stage_f1_carrier_runtime.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE F1. Контур носителя
# (BarProgressionCarrierRuntime) + sink штатного драйвера:
# атомарность/согласованность carrier state и RuntimeState persistence
# (ТЗ Stage F1 §6.2-§6.4; матрица F0 T-01/T-03-link/T-12; OD-10;
# прецедент Stage E S-23).
#
# КЛЮЧЕВАЯ ГАРАНТИЯ (аудит F1, п.3): carrier state и RuntimeState
# persistence АТОМАРНЫ и СОГЛАСОВАНЫ:
#   * каждый принятый реальным runtime event коммитится ОДНИМ
#     with_committed_event ВМЕСТЕ с persisted-формой документа носителя;
#   * после КАЖДОГО события: payload блоков в RuntimeState ==
#     состояние носителя (count/last == лента сертификатов контура);
#   * любая ошибка observe_accepted (эпоха/инструмент/последовательность/
#     reset) НЕ оставляет частичного коммита — state_sha256 побитово
#     тот же; сертификаты не добавляются;
#   * внутренние ссылки контура меняются ТОЛЬКО после успешного
#     integrity_check нового состояния (транзакционность структурой).

from __future__ import annotations

import dataclasses
from types import SimpleNamespace

import pytest

from exit_contracts.carriers import BarProgressionCodec
from historical_engine.carrier_integration import (
    CARRIER_INTEGRATION_REASON_CODES,
    BarProgressionCarrierRuntime,
    CarrierIntegrationError,
    CertifiedProgressionSink,
)
from strategy_runtime.events import RuntimeEvent, RuntimeEventType

from stage_f1_fixtures import (
    DEFAULT_RUN_ID,
    INSTRUMENT_ID,
    anchor_of_first_event,
    assemble_f1_instance,
    fixture_bar,
    make_bar_source,
    make_f1_loop,
)


# --- фабрики -----------------------------------------------------------------------

@pytest.fixture()
def contour_env():
    """Свежий РЕАЛЬНЫЙ контур: instance + loop + carrier + sink."""
    instance = assemble_f1_instance()
    loop = make_f1_loop(instance)
    _source, events = make_bar_source(bar_count=6)
    carrier = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_f1", instance=instance,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(events))
    sink = CertifiedProgressionSink(event_loop=loop, carriers={
        instance.runtime_instance_id: carrier})
    return SimpleNamespace(instance=instance, loop=loop, events=events,
                           carrier=carrier, sink=sink)


def run_through_sink(env, count: int) -> None:
    """Прогон первых count событий плана через РЕАЛЬНЫЙ sink
    (синглтон-батч HE-2: loop -> dispatcher -> process_event)."""
    for event in env.events[:count]:
        result = env.sink((event,))
        assert not result.has_failures


def block_payload_of(carrier) -> dict:
    """Persisted-форма носителя из контейнерного RuntimeState
    (публичный read-only payload)."""
    payload = carrier.state_payload()
    blocks = payload["blocks"]
    assert set(blocks.keys()) == {carrier.block_instance_id}, (
        "контур держит РОВНО ОДИН блок-владелец (F0-AR-3)")
    return dict(blocks[carrier.block_instance_id])


def assert_state_document_consistency(carrier) -> None:
    """Атомарная согласованность: persisted-форма носителя в
    RuntimeState.blocks == строгое restore == лента сертификатов."""
    payload = block_payload_of(carrier)
    progression = carrier.progression_view()  # строгий restore storage-формы
    tape = carrier.certification_log
    assert progression.progression_count == len(tape), (
        "count документа в RuntimeState == лента сертификации")
    if tape:
        assert progression.last_bar_event_id == tape[-1].event_id
        assert progression.last_bar_sequence_number == \
            tape[-1].sequence_number
    else:
        assert progression.last_bar_event_id is None
        assert progression.last_bar_sequence_number is None
    # Счётчик НЕ выводится из sequence (§6.8.2): независимые величины.
    assert progression.progression_count <= \
        progression.last_bar_sequence_number or tape == []


# --- T-01: нормальная хронология ---------------------------------------------------

def test_f1_t01_chronology_six_real_bars(contour_env):
    """T-01: 6 реальных BAR_CLOSED через РЕАЛЬНЫЙ sink -> progression
    6; last = событие 6; лента 6; согласованность после каждого шага."""
    env = contour_env
    for index, event in enumerate(env.events, start=1):
        result = env.sink((event,))
        assert not result.has_failures
        assert_state_document_consistency(env.carrier)
        view = env.carrier.progression_view()
        assert view.progression_count == index
    view = env.carrier.progression_view()
    assert view.progression_count == 6
    assert view.last_bar_event_id == env.events[5].event_id
    assert view.last_bar_sequence_number == 6
    assert len(env.carrier.certification_log) == 6


def test_f1_sink_returns_real_loop_result(contour_env):
    """Sink возвращает РЕАЛЬНЫЙ EventLoopResult штатного loop'а
    (семантика проверки HE-2-A сохраняется)."""
    from runtime_orchestration.event_loop import EventLoopResult
    env = contour_env
    result = env.sink((env.events[0],))
    assert isinstance(result, EventLoopResult)
    assert result.processed_count == 1
    assert result.failed_count == 0
    assert result.has_failures is False
    assert result.outcomes[0].accepted is True
    assert result.outcomes[0].kind == "event"


def test_f1_certificates_derived_from_real_outcomes_only(contour_env):
    """Каждый сертификат ленты получен ПОСЛЕ успешного исхода РЕАЛЬНОГО
    dispatch того же события: state_version_after исхода подтверждён
    журналом экземпляра (проверка через контракт producer'а — здесь
    убеждаемся, что лента контура заполнена только в момент observe)."""
    env = contour_env
    assert env.carrier.certification_log == ()
    run_through_sink(env, 3)
    tape = env.carrier.certification_log
    assert [item.sequence_number for item in tape] == [1, 2, 3]
    assert len({item.event_id for item in tape}) == 3
    # trace-глубина: каждое событие ленты имеет журнальную запись.
    trace_ids = {record.get("event_id")
                 for record in env.instance.execution_trace()
                 if record.get("kind") == "event"}
    assert {item.event_id for item in tape} <= trace_ids


# --- атомарность: не-барные события коммитятся без прогрессии -----------------------

def test_f1_non_bar_event_commits_without_progression(contour_env):
    """§6.8.4: принятый не-BAR_CLOSED коммитит состояние (курсор/last_price)
    БЕЗ инкремента прогрессии и БЕЗ сертификата (None — контракт, не
    refusal); после него BAR_CLOSED продолжает ленту."""
    env = contour_env
    run_through_sink(env, 1)
    before_view = env.carrier.progression_view()
    market_event = RuntimeEvent.from_mapping({
        "event_id": "market-update-f1-c-1",
        "event_type": "MARKET_DATA_UPDATE",
        "instrument_id": env.instance.instrument_id,
        "event_time": "2026-01-05T10:02:30Z",
        "sequence_number": 2,
        "payload": {"price": 123.5},
        "source": "stage_f1_fixture",
        "execution_run_id": DEFAULT_RUN_ID,
        "stream_epoch": 1,
    })
    result = env.sink((market_event,))
    assert not result.has_failures
    view = env.carrier.progression_view()
    assert view.progression_count == before_view.progression_count == 1
    assert view.last_bar_event_id == before_view.last_bar_event_id
    assert env.carrier.certification_log == \
        env.carrier.certification_log[:1]
    state = env.carrier.state_payload()
    assert state["events_processed"] == 2  # бар + market: курсор двинулся
    assert state["last_price"] == 123.5
    # Продолжение ленты баров (seq 3..6 из источника) корректно.
    for event in env.events[2:]:
        result = env.sink((event,))
        assert not result.has_failures
    view = env.carrier.progression_view()
    assert view.progression_count == 5  # бары 1,3,4,5,6; market не двинул
    assert view.last_bar_sequence_number == 6
    assert len(env.carrier.certification_log) == 5


def test_f1_state_version_and_cursor_mirror_instance(contour_env):
    """Зеркало курсора H.3: контейнерное состояние контура
    (events_processed/state_version) движется синхронно с РЕАЛЬНЫМ
    экземпляром, обработавшим те же события (sink наблюдает ВЕСЬ
    принятый поток подряд)."""
    env = contour_env
    run_through_sink(env, 4)
    contour_state = env.carrier.state_payload()
    instance_state = env.instance.state_payload()
    assert contour_state["events_processed"] == \
        instance_state["events_processed"] == 4
    assert contour_state["state_version"] == \
        instance_state["state_version"] == 5
    assert contour_state["last_event"]["event_id"] == \
        instance_state["last_event"]["event_id"] == env.events[3].event_id
    assert contour_state["last_bar"] == instance_state["last_bar"]


def test_f1_two_runs_bitwise_identical_state():
    """Детерминизм: два независимых прогона одинакового плана дают
    побитово одинаковые контейнерные состояния и ленты сертификации."""
    digests = []
    for _attempt in range(2):
        instance = assemble_f1_instance()
        loop = make_f1_loop(instance)
        _source, events = make_bar_source(bar_count=4)
        carrier = BarProgressionCarrierRuntime(
            block_instance_id="bar_progression_f1", instance=instance,
            stream_epoch=1, opened_event_anchor=anchor_of_first_event(events))
        sink = CertifiedProgressionSink(event_loop=loop, carriers={
            instance.runtime_instance_id: carrier})
        for event in events:
            result = sink((event,))
            assert not result.has_failures
        digests.append((carrier.state_sha256(),
                        tuple(item.as_jsonable()
                              for item in carrier.certification_log)))
    assert digests[0] == digests[1]


# --- атомарность: отказы observe не оставляют частичного коммита --------------------

def test_f1_failed_observe_leaves_state_bitwise_identical(contour_env):
    """Любой отказ observe_accepted (эпоха/последовательность/тип исхода)
    -> исключение; state_sha256 побитово тот же; лента не изменилась."""
    env = contour_env
    run_through_sink(env, 2)
    digest_before = env.carrier.state_sha256()
    tape_before = env.carrier.certification_log
    # 1) чужая эпоха: event seq 3 потока 2 при контуре потока 1.
    foreign_epoch = dict(env.events[2].as_dict())
    foreign_epoch["stream_epoch"] = 2
    foreign_epoch["event_id"] = "bar_closed-000003-foreign-epoch"
    from runtime_orchestration.dispatcher import DispatchOutcome
    outcome = DispatchOutcome(
        runtime_instance_id=env.instance.runtime_instance_id,
        accepted=True, kind="event", state_version_after=4,
        stream_epoch_after=2, reason_code="OK", error=None)
    with pytest.raises(CarrierIntegrationError) as exc_info:
        env.carrier.observe_accepted(
            event=RuntimeEvent.from_mapping(foreign_epoch), outcome=outcome)
    assert exc_info.value.reason_code == "CONTOUR_STREAM_EPOCH_MISMATCH"
    assert env.carrier.state_sha256() == digest_before
    assert env.carrier.certification_log == tape_before
    # 2) пропуск последовательности: seq 5 при курсоре 2.
    skipped = dict(env.events[2].as_dict())
    skipped["sequence_number"] = 5
    skipped["event_id"] = "bar_closed-000005-skipped"
    outcome_ok = DispatchOutcome(
        runtime_instance_id=env.instance.runtime_instance_id,
        accepted=True, kind="event", state_version_after=4,
        stream_epoch_after=1, reason_code="OK", error=None)
    with pytest.raises(CarrierIntegrationError) as exc_info:
        env.carrier.observe_accepted(
            event=RuntimeEvent.from_mapping(skipped), outcome=outcome_ok)
    assert exc_info.value.reason_code == \
        "CONTOUR_SEQUENCE_CONTINUITY_MISMATCH"
    assert env.carrier.state_sha256() == digest_before
    assert env.carrier.certification_log == tape_before
    # 3) не-accepted исход: отклонённые события не коммитятся вообще.
    outcome_rejected = DispatchOutcome(
        runtime_instance_id=env.instance.runtime_instance_id,
        accepted=False, kind=None, state_version_after=None,
        stream_epoch_after=None, reason_code="H3_REJECTED",
        error="forged")
    with pytest.raises(CarrierIntegrationError) as exc_info:
        env.carrier.observe_accepted(
            event=env.events[2], outcome=outcome_rejected)
    assert exc_info.value.reason_code == "SINK_OUTCOME_SHAPE_INVALID"
    assert env.carrier.state_sha256() == digest_before


def test_f1_reset_refusal_real_reset_event(contour_env):
    """РЕАЛЬНЫЙ RESET_REQUESTED (accepted, kind='reset'): контур
    отказывает typed refusal CONTOUR_RESET_NOT_SUPPORTED; состояние
    побитово не меняется; никакого скрытого reset/migration (OD-10).
    Продолжение старой ленты после сброса: экземпляр отклоняет события
    старой эпохи (epoch guard H.3), контур не «чинит» отказ."""
    env = contour_env
    run_through_sink(env, 2)
    digest_before = env.carrier.state_sha256()
    reset_event = RuntimeEvent.from_mapping({
        "event_id": "reset-requested-f1-c-1",
        "event_type": "RESET_REQUESTED",
        "instrument_id": env.instance.instrument_id,
        "event_time": "2026-01-05T10:06:00Z",
        "sequence_number": 3,
        "payload": {},
        "source": "stage_f1_fixture",
        "execution_run_id": DEFAULT_RUN_ID,
        "stream_epoch": 1,
    })
    with pytest.raises(CarrierIntegrationError) as exc_info:
        env.sink((reset_event,))
    assert exc_info.value.reason_code == "CONTOUR_RESET_NOT_SUPPORTED"
    assert env.carrier.state_sha256() == digest_before
    assert len(env.carrier.certification_log) == 2
    # Экземпляр перешёл в RESET (не ACTIVE): события старой ленты
    # отклоняются штатной маршрутизацией H.5 (NO_ACTIVE_TARGET); контур
    # ничего не «восстанавливает» и не чинит.
    stale = env.events[2]
    result = env.sink((stale,))
    assert result.has_failures
    assert result.outcomes[0].reason_code == "NO_ACTIVE_TARGET"
    assert env.carrier.state_sha256() == digest_before


def test_f1_instrument_mismatch_refused_by_contour(contour_env):
    """Событие чужого инструмента не коммитится (CONTOUR_INSTRUMENT_
    MISMATCH) даже с «успешным» исходом: контур перепроверяет identity
    независимо от sink-маршрутизации."""
    env = contour_env
    run_through_sink(env, 1)
    digest_before = env.carrier.state_sha256()
    foreign = dict(env.events[1].as_dict())
    foreign["instrument_id"] = "inst_f1_foreign"
    foreign["event_id"] = "bar_closed-000002-foreign-inst"
    from runtime_orchestration.dispatcher import DispatchOutcome
    outcome = DispatchOutcome(
        runtime_instance_id=env.instance.runtime_instance_id,
        accepted=True, kind="event", state_version_after=3,
        stream_epoch_after=1, reason_code="OK", error=None)
    with pytest.raises(CarrierIntegrationError) as exc_info:
        env.carrier.observe_accepted(
            event=RuntimeEvent.from_mapping(foreign), outcome=outcome)
    assert exc_info.value.reason_code == "CONTOUR_INSTRUMENT_MISMATCH"
    assert env.carrier.state_sha256() == digest_before


# --- протокол sink (синглтон-батч HE-2; fail-closed) ---------------------------------

def test_f1_sink_singleton_batch_protocol(contour_env):
    """Синглтон-батч HE-2: ровно один RuntimeEvent на вызов; 0/2 события
    и не-RuntimeEvent — fail-closed отказы (тот же протокол, что и
    принятый HistoricalExecutionSink)."""
    env = contour_env
    with pytest.raises(CarrierIntegrationError) as exc_info:
        env.sink(())
    assert exc_info.value.reason_code == "SINK_BATCH_NOT_SINGLETON"
    with pytest.raises(CarrierIntegrationError) as exc_info:
        env.sink((env.events[0], env.events[1]))
    assert exc_info.value.reason_code == "SINK_BATCH_NOT_SINGLETON"
    with pytest.raises(CarrierIntegrationError) as exc_info:
        env.sink((env.events[0].as_dict(),))
    assert exc_info.value.reason_code == "SINK_EVENT_NOT_RUNTIME_EVENT"


def test_f1_sink_rejected_event_returns_result_carrier_untouched(contour_env):
    """Отказ runtime'а (gap) -> sink возвращает исход КАК ЕСТЬ
    (HE-2-A: STOPPED_RUNTIME_REJECTION классифицирует драйвер); carrier
    не продвигается, состояние побитово то же (п.3 аудита)."""
    env = contour_env
    run_through_sink(env, 2)
    digest_before = env.carrier.state_sha256()
    tape_before = len(env.carrier.certification_log)
    stale_repeat = env.events[1]  # повтор последнего: DuplicateEvent
    result = env.sink((stale_repeat,))
    assert result.has_failures
    assert result.outcomes[0].reason_code == "H3_REJECTED"
    assert env.carrier.state_sha256() == digest_before
    assert len(env.carrier.certification_log) == tape_before


def test_f1_sink_unbound_instance_refused():
    """Исход экземпляра, не привязанного к контуру, — fail-closed
    (SINK_UNBOUND_INSTANCE); ключ карты контуров обязан совпадать с
    runtime_instance_id."""
    instance_a = assemble_f1_instance()
    instance_b = assemble_f1_instance(instrument_id="inst_f1_other_b",
                                      runtime_prefix="rti_f1b")
    loop = make_f1_loop(instance_a, instance_b)
    _src, events_a = make_bar_source()
    _src_b, events_b = make_bar_source(instrument_id="inst_f1_other_b")
    carrier_a = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_f1", instance=instance_a,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(events_a))
    sink = CertifiedProgressionSink(event_loop=loop, carriers={
        instance_a.runtime_instance_id: carrier_a})
    # Событие B обработано реальным экземпляром B (успешно), но контур
    # для B не привязан -> отказ до observe.
    with pytest.raises(CarrierIntegrationError) as exc_info:
        sink((events_b[0],))
    assert exc_info.value.reason_code == "SINK_UNBOUND_INSTANCE"
    assert len(carrier_a.certification_log) == 0
    # Некорректная сборка: ключ != runtime_instance_id контура.
    with pytest.raises(CarrierIntegrationError) as exc_info:
        CertifiedProgressionSink(event_loop=loop, carriers={
            "wrong-key": carrier_a})
    assert exc_info.value.reason_code == "SINK_UNBOUND_INSTANCE"


def test_f1_sink_construction_fail_closed(contour_env):
    """Fail-closed сборка sink: не-SequentialEventLoop / пустая карта /
    не-контур в карте — typed отказы."""
    env = contour_env
    with pytest.raises(CarrierIntegrationError) as exc_info:
        CertifiedProgressionSink(event_loop=object(), carriers={
            env.instance.runtime_instance_id: env.carrier})
    assert exc_info.value.reason_code == "SINK_EVENT_LOOP_INVALID"
    with pytest.raises(CarrierIntegrationError) as exc_info:
        CertifiedProgressionSink(event_loop=env.loop, carriers={})
    assert exc_info.value.reason_code == "SINK_UNBOUND_INSTANCE"
    with pytest.raises(CarrierIntegrationError) as exc_info:
        CertifiedProgressionSink(event_loop=env.loop, carriers={
            env.instance.runtime_instance_id: object()})
    assert exc_info.value.reason_code == "SINK_UNBOUND_INSTANCE"


def test_f1_contour_construction_fail_closed(contour_env):
    """Fail-closed сборка контура: пустой block_instance_id, не-экземпляр,
    некорректная эпоха — typed отказы; документ при отказе не существует."""
    env = contour_env
    with pytest.raises(CarrierIntegrationError) as exc_info:
        BarProgressionCarrierRuntime(
            block_instance_id="   ", instance=env.instance, stream_epoch=1,
            opened_event_anchor=anchor_of_first_event(env.events))
    assert exc_info.value.reason_code == "CONTOUR_BLOCK_INSTANCE_ID_INVALID"
    with pytest.raises(CarrierIntegrationError) as exc_info:
        BarProgressionCarrierRuntime(
            block_instance_id="bid", instance=object(), stream_epoch=1,
            opened_event_anchor=anchor_of_first_event(env.events))
    assert exc_info.value.reason_code == "CONTOUR_INSTANCE_NOT_RUNTIME_INSTANCE"
    for bad_epoch in (0, True, 1.5, "1", None):
        with pytest.raises(CarrierIntegrationError) as exc_info:
            BarProgressionCarrierRuntime(
                block_instance_id="bid", instance=env.instance,
                stream_epoch=bad_epoch,
                opened_event_anchor=anchor_of_first_event(env.events))
        assert exc_info.value.reason_code == "CONTOUR_STREAM_EPOCH_INVALID"


def test_f1_reason_codes_closed_dictionary():
    """Закрытый словарь причин контура; неизвестный reason_code
    запрещён на уровне конструктора ошибки (fail-closed).
    Correction 02: словарь расширен РОВНО тремя кодами payload parity
    (PARITY_PAYLOAD_INVALID, CORRELATION_PAYLOAD_MISMATCH,
    CORRELATION_PARITY_COVERAGE_MISMATCH): 22 -> 25.
    Correction 03: словарь расширен РОВНО шестью кодами подлинности
    parity-наблюдения (PARITY_TRUST_TOKEN_INVALID,
    PARITY_PROVENANCE_INVALID, PARITY_OBSERVATION_UNTRUSTED,
    PARITY_INTEGRITY_MISMATCH, PARITY_RESTORE_SHAPE_INVALID,
    PARITY_RESTORE_INTEGRITY_MISMATCH): 25 -> 31.
    Correction 03R: словарь расширен РОВНО пятью кодами runtime
    witness / авторитетного журнала / identity сертификатов / нуля
    сравнений (PARITY_RUNTIME_WITNESS_MISMATCH,
    CORRELATION_LAST_BAR_WITNESS_MISMATCH,
    CORRELATION_CERTIFICATE_CARRIER_MISMATCH,
    CORRELATION_PARITY_JOURNAL_MISMATCH,
    CORRELATION_NO_PARITY_COMPARISON): 31 -> 36."""
    assert len(CARRIER_INTEGRATION_REASON_CODES) == 36
    # Новые коды Correction 03 присутствуют в закрытом словаре.
    for code in ("PARITY_TRUST_TOKEN_INVALID",
                 "PARITY_PROVENANCE_INVALID",
                 "PARITY_OBSERVATION_UNTRUSTED",
                 "PARITY_INTEGRITY_MISMATCH",
                 "PARITY_RESTORE_SHAPE_INVALID",
                 "PARITY_RESTORE_INTEGRITY_MISMATCH"):
        assert code in CARRIER_INTEGRATION_REASON_CODES
    # Новые коды Correction 03R присутствуют в закрытом словаре.
    for code in ("PARITY_RUNTIME_WITNESS_MISMATCH",
                 "CORRELATION_LAST_BAR_WITNESS_MISMATCH",
                 "CORRELATION_CERTIFICATE_CARRIER_MISMATCH",
                 "CORRELATION_PARITY_JOURNAL_MISMATCH",
                 "CORRELATION_NO_PARITY_COMPARISON"):
        assert code in CARRIER_INTEGRATION_REASON_CODES
    with pytest.raises(ValueError):
        CarrierIntegrationError("forged", reason_code="NOT_A_CODE")


def test_f1_state_payload_read_only(contour_env):
    """Read-only представления: payload() каждый раз отдаёт НЕЗАВИСИМУЮ
    копию — правка возвращённого словаря не влияет на контур
    (повторное чтение даёт исходные значения)."""
    env = contour_env
    run_through_sink(env, 2)
    payload = env.carrier.state_payload()
    blocks = payload["blocks"]
    blocks[env.carrier.block_instance_id]["progression_count"] = 999
    payload["events_processed"] = 999
    refetched = env.carrier.state_payload()
    assert refetched["events_processed"] == 2
    view = env.carrier.progression_view()
    assert view.progression_count == 2
    assert view.last_bar_sequence_number == 2
