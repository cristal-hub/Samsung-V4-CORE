# historical_engine/tests/test_stage_f1_restore_tampering.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE F1. Строгий restore
# контура и защита от tampering (ТЗ Stage F1 §6.4; OD-10; матрица F0
# T-09/T-10; прецеденты Stage E S-22/S-23, TC-3, H.3 snapshot).
#
# ЧТО ДОКАЗЫВАЕТСЯ (аудит F1, п.4):
#   * restore — СТРОГИЙ: конверт H.3 со штампом (tamper -> StateIntegrityError),
#     статус ровно ACTIVE, identity точным равенством, эпоха, зеркало
#     курсора H.3 (restore на чужой точке потока запрещён), строгий
#     BarProgressionCodec.restore с ПОЛНЫМ expected_* набором;
#   * НИКАКИХ миграций/repair/reset-fallback; частичный restore
#     невозможен (при любом отказе контур побитово не меняется);
#   * восстановленный контур продолжает ленту и приводит к ТОМУ ЖЕ
#     конечному состоянию, что и непрерывный прогон (T-10, паритет
#     рестарта на уровне контура — база F3);
#   * повтор последнего события после restore — идемпотентный no-op
#     (T-11; runtime отклоняет дубликат, carrier не двигается);
#   * честная граница: конверт, пере-штампованный подделывателем с
#     доступом к примитивам H.2, неотличим от настоящего (доверенный
#     слой — та же граница, что и у certification); ПОДМЕНА КУРСОРА
#     при этом ЛОВИТСЯ зеркалом курсора экземпляра, а подмена счётчика
#     носителя — пост-фактум сверкой с DeliveryReport (корреляция).

from __future__ import annotations

import copy
from types import SimpleNamespace

import pytest

from exit_contracts.carriers import (
    BAR_PROGRESSION_STATE_SCHEMA_VERSION,
    BarProgressionCodec,
)
from exit_contracts.errors import StateDocumentIdentityError
from exit_contracts.state_document import StateDocumentCodec
from historical_engine.carrier_integration import (
    BarProgressionCarrierRuntime,
    CarrierIntegrationError,
    CertifiedProgressionSink,
)
from validators.persistence import stamp_document
from strategy_runtime.errors import StateIntegrityError as H3StateIntegrityError
from strategy_runtime.events import RuntimeEvent
from strategy_runtime.state import (
    build_snapshot_envelope,
    rebuild_state_from_payload,
    validate_snapshot_envelope,
)

from stage_f1_fixtures import (
    anchor_of_first_event,
    assemble_f1_instance,
    make_bar_source,
    make_f1_loop,
)


# --- фабрики -----------------------------------------------------------------------

@pytest.fixture()
def env():
    """Свежий РЕАЛЬНЫЙ контур: instance + loop + carrier + sink
    (6 детерминированных баров в плане)."""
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
    for event in env.events[:count]:
        result = env.sink((event,))
        assert not result.has_failures


def to_mutable(envelope) -> dict:
    """Глубокая мутируемая копия замороженного конверта (для tamper);
    jsonable_copy — ПРИНЯТЫЙ примитив H.2, тот же, что использует
    validate_snapshot_envelope (mappingproxy не deepcopy-ится)."""
    from validators.immutability import jsonable_copy
    return jsonable_copy(envelope)


def assert_contour_unchanged(env, digest_before, view_before) -> None:
    assert env.carrier.state_sha256() == digest_before
    view_after = env.carrier.progression_view()
    assert view_after.as_jsonable() == view_before.as_jsonable()


# --- T-09: persist в RuntimeState.blocks + restore (многособытийный) -----------------

def test_f1_t09_persist_snapshot_restore_roundtrip_multi_event(env):
    """T-09 (многособытийный вариант F1): 4 реальных события ->
    snapshot -> restore в НОВЫЙ контур того же экземпляра -> payload/
    state_sha256 побитово равны; счётчик сохранён без пересчёта."""
    env.run = run_through_sink(env, 4)
    digest_before = env.carrier.state_sha256()
    envelope = env.carrier.snapshot()
    # Независимый валидатор H.3 подтверждает конверт и состояние.
    identity_payload, status, state_payload = \
        validate_snapshot_envelope(envelope)
    assert status == "ACTIVE"
    rebuilt = rebuild_state_from_payload(
        state_payload, (env.carrier.block_instance_id,),
        (env.carrier.block_instance_id,))
    assert rebuilt.state_sha256() == digest_before
    # Новый контур (build_initial -> restore) на том же экземпляре.
    fresh = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_f1", instance=env.instance,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(env.events))
    fresh.restore_snapshot(envelope)
    assert fresh.state_sha256() == digest_before
    assert fresh.progression_view().as_jsonable() == \
        env.carrier.progression_view().as_jsonable()
    assert fresh.progression_view().progression_count == 4


def test_f1_snapshot_is_frozen_and_deterministic(env):
    """Snapshot глубоко заморожен; повторный snapshot детерминирован
    (тот же штамп целостности); правка копии не влияет на контур."""
    run_through_sink(env, 2)
    envelope = env.carrier.snapshot()
    with pytest.raises(TypeError):
        envelope["lifecycle_status"] = "RESET"
    envelope_again = env.carrier.snapshot()
    assert dict(envelope)["content_sha256"] == \
        dict(envelope_again)["content_sha256"]


# --- T-10: restore после прерванного replay + продолжение ----------------------------

def test_f1_t10_restore_continue_tape_matches_uninterrupted_run():
    """T-10: прогон 3 событий -> snapshot -> restore в новый контур ->
    продолжение ленты (4..6) -> финальное состояние ПОБИТОВО равно
    непрерывному прогону 1..6 (паритет рестарта; лента сертификации
    сегмента 4..6 + восстановленный счётчик == 6)."""
    # Непрерывный прогон.
    instance_full = assemble_f1_instance()
    loop_full = make_f1_loop(instance_full)
    _src, events = make_bar_source(bar_count=6)
    carrier_full = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_f1", instance=instance_full,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(events))
    sink_full = CertifiedProgressionSink(event_loop=loop_full, carriers={
        instance_full.runtime_instance_id: carrier_full})
    for event in events:
        result = sink_full((event,))
        assert not result.has_failures

    # Прерванный прогон с рестартом.
    instance_resumed = assemble_f1_instance()
    loop_resumed = make_f1_loop(instance_resumed)
    carrier_a = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_f1", instance=instance_resumed,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(events))
    sink_a = CertifiedProgressionSink(event_loop=loop_resumed, carriers={
        instance_resumed.runtime_instance_id: carrier_a})
    for event in events[:3]:
        result = sink_a((event,))
        assert not result.has_failures
    envelope = carrier_a.snapshot()
    carrier_b = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_f1", instance=instance_resumed,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(events))
    carrier_b.restore_snapshot(envelope)
    assert carrier_b.certification_log == ()  # объекты прежних сегментов
    sink_b = CertifiedProgressionSink(event_loop=loop_resumed, carriers={
        instance_resumed.runtime_instance_id: carrier_b})
    for event in events[3:]:
        result = sink_b((event,))
        assert not result.has_failures

    # Паритет: состояние и носитель побитово равны непрерывному прогону.
    assert carrier_b.state_sha256() == carrier_full.state_sha256()
    assert carrier_b.progression_view().as_jsonable() == \
        carrier_full.progression_view().as_jsonable()
    assert carrier_b.progression_view().progression_count == 6
    # Лента сегмента после restore — только события 4..6 (документировано).
    assert [item.sequence_number
            for item in carrier_b.certification_log] == [4, 5, 6]


def test_f1_t11_repeat_of_last_event_idempotent_after_restore(env):
    """T-11: после restore повтор последнего применённого события —
    no-op: runtime отклоняет дубликат (DuplicateEvent -> H3_REJECTED),
    carrier побитово не меняется; прямой advance того же сертификата в
    НЕИЗМЕНЁННЫЙ Stage E codec — идемпотентный возврат того же документа."""
    run_through_sink(env, 3)
    envelope = env.carrier.snapshot()
    fresh = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_f1", instance=env.instance,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(env.events))
    fresh.restore_snapshot(envelope)
    digest_before = fresh.state_sha256()
    # Повтор последнего события через РЕАЛЬНЫЙ sink.
    result = env.sink((env.events[2],))
    assert result.has_failures
    assert result.outcomes[0].reason_code == "H3_REJECTED"
    assert fresh.state_sha256() == digest_before
    assert fresh.progression_view().progression_count == 3
    # Прямой идемпотентный advance в Stage E codec (FR-4): документ,
    # собранный штатным load из persisted-формы, повтором ТОГО ЖЕ
    # сертификата возвращается ТОТ ЖЕ объект (no-op).
    last_certificate = env.carrier.certification_log[-1]
    block_id = env.carrier.block_instance_id
    stored = env.carrier.state_payload()["blocks"][block_id]
    document = StateDocumentCodec.load(
        stored,
        expected_schema_version=BAR_PROGRESSION_STATE_SCHEMA_VERSION,
        expected_block_instance_id=block_id)
    document_after = BarProgressionCodec.advance(
        document, event=last_certificate)
    assert document_after is document


# --- tampering: конверт H.3 со штампом -----------------------------------------------

def test_f1_tampered_state_payload_detected_by_stamp(env):
    """Tamper payload состояния при сохранении старого штампа ->
    StateIntegrityError; контур побитово не меняется (частичного
    restore нет)."""
    run_through_sink(env, 2)
    envelope = env.carrier.snapshot()
    digest_before = env.carrier.state_sha256()
    view_before = env.carrier.progression_view()
    forged = to_mutable(envelope)
    forged["state"]["state_version"] = 99
    with pytest.raises(H3StateIntegrityError):
        env.carrier.restore_snapshot(forged)
    assert_contour_unchanged(env, digest_before, view_before)


def test_f1_tampered_identity_detected_by_stamp(env):
    """Tamper identity конверта (штамп покрывает identity) ->
    StateIntegrityError; контур не меняется."""
    run_through_sink(env, 1)
    envelope = env.carrier.snapshot()
    digest_before = env.carrier.state_sha256()
    view_before = env.carrier.progression_view()
    forged = to_mutable(envelope)
    forged["identity"]["runtime_instance_id"] = "rti_forged_identity"
    with pytest.raises(H3StateIntegrityError):
        env.carrier.restore_snapshot(forged)
    assert_contour_unchanged(env, digest_before, view_before)


def test_f1_foreign_identity_envelope_with_valid_stamp_refused(env):
    """ЧУЖОЙ конверт с ВАЛИДНЫМ штампом (штатная сборка другого
    identity) -> validate проходит, но restore отказывает по identity
    (CONTOUR_RESTORE_IDENTITY_MISMATCH) — восстановление чужого
    состояния запрещено."""
    run_through_sink(env, 2)
    digest_before = env.carrier.state_sha256()
    view_before = env.carrier.progression_view()
    identity_payload, status, state_payload = \
        validate_snapshot_envelope(env.carrier.snapshot())
    foreign_identity = dict(identity_payload)
    foreign_identity["runtime_instance_id"] = "rti_f1b0001"
    foreign_envelope = build_snapshot_envelope(
        foreign_identity, "ACTIVE",
        rebuild_state_from_payload(
            state_payload, (env.carrier.block_instance_id,),
            (env.carrier.block_instance_id,)))
    # Штамп валиден (собран штатно) — отказ именно на identity-равенстве.
    with pytest.raises(CarrierIntegrationError) as exc_info:
        env.carrier.restore_snapshot(foreign_envelope)
    assert exc_info.value.reason_code == "CONTOUR_RESTORE_IDENTITY_MISMATCH"
    assert_contour_unchanged(env, digest_before, view_before)


def test_f1_non_active_status_refused(env):
    """Конверт статуса != ACTIVE (штатно собранный, валидный) —
    отказ CONTOUR_RESTORE_STATUS_UNSUPPORTED (контур восстанавливается
    только из собственных ACTIVE-снимков)."""
    run_through_sink(env, 1)
    digest_before = env.carrier.state_sha256()
    view_before = env.carrier.progression_view()
    identity_payload, status, state_payload = \
        validate_snapshot_envelope(env.carrier.snapshot())
    reset_envelope = build_snapshot_envelope(
        identity_payload, "RESET",
        rebuild_state_from_payload(
            state_payload, (env.carrier.block_instance_id,),
            (env.carrier.block_instance_id,)))
    with pytest.raises(CarrierIntegrationError) as exc_info:
        env.carrier.restore_snapshot(reset_envelope)
    assert exc_info.value.reason_code == "CONTOUR_RESTORE_STATUS_UNSUPPORTED"
    assert_contour_unchanged(env, digest_before, view_before)


def test_f1_restore_wrong_stream_epoch_state_refused(env):
    """Состояние другой эпохи в валидном конверте -> отказ
    CONTOUR_RESTORE_STREAM_EPOCH_MISMATCH (перенос между эпохами
    запрещён; без авто-миграции epoch)."""
    run_through_sink(env, 2)
    identity_payload, status, state_payload = \
        validate_snapshot_envelope(env.carrier.snapshot())
    drifted = dict(state_payload)
    drifted["event_stream_epoch"] = 2
    drifted_state = rebuild_state_from_payload(
        drifted, (env.carrier.block_instance_id,),
        (env.carrier.block_instance_id,))
    drifted_state.integrity_check(
        (env.carrier.block_instance_id,), (env.carrier.block_instance_id,))
    drifted_envelope = build_snapshot_envelope(
        identity_payload, "ACTIVE", drifted_state)
    with pytest.raises(CarrierIntegrationError) as exc_info:
        env.carrier.restore_snapshot(drifted_envelope)
    assert exc_info.value.reason_code == \
        "CONTOUR_RESTORE_STREAM_EPOCH_MISMATCH"


def test_f1_restore_tampered_carrier_identity_refused_by_codec(env):
    """Tamper carrier_identity внутри блока с ПЕРЕ-ШТАМПОВАННЫМ
    конвертом (подделыватель с доступом к примитивам H.2): штамп
    проходит, но строгий BarProgressionCodec.restore с ПОЛНЫМ
    expected_* набором ловит несовпадение identity носителя
    (StateDocumentIdentityError); контур не меняется."""
    run_through_sink(env, 2)
    digest_before = env.carrier.state_sha256()
    view_before = env.carrier.progression_view()
    forged = to_mutable(env.carrier.snapshot())
    block_id = env.carrier.block_instance_id
    block = dict(forged["state"]["blocks"][block_id])
    payload = dict(block["payload"])
    identity = dict(payload["carrier_identity"])
    identity["instrument_id"] = "inst_forged"
    payload["carrier_identity"] = identity
    block["payload"] = payload
    forged["state"]["blocks"][block_id] = block
    restamped = stamp_document(forged)  # подделыватель пере-штампует
    with pytest.raises(StateDocumentIdentityError):
        env.carrier.restore_snapshot(restamped)
    assert_contour_unchanged(env, digest_before, view_before)


def test_f1_restore_tampered_cursor_caught_by_mirror_check(env):
    """Подмена КУРСОРА (events_processed/last_event) в пере-штампованном
    конверте, ВНУТРЕННЕ-КОНСИСТЕНТНОЙ с processed_event_ids (иначе H.3
    ловит ещё на integrity_check — тоже законный ранний отказ), ловится
    НЕЗАВИСИМО от штампа — зеркалом курсора живого экземпляра
    (CONTOUR_RESTORE_CURSOR_MISMATCH); контур не меняется."""
    run_through_sink(env, 2)
    digest_before = env.carrier.state_sha256()
    view_before = env.carrier.progression_view()
    forged = to_mutable(env.carrier.snapshot())
    forged["state"]["events_processed"] = 5
    # Внутренняя консистентность: набор из 5 id, последний — forged.
    forged_ids = [f"bar_closed-00000{i}-cursor-forge" for i in range(1, 6)]
    forged["state"]["processed_event_ids"] = forged_ids
    forged_last = dict(forged["state"]["last_event"])
    forged_last["event_id"] = forged_ids[-1]
    forged_last["sequence_number"] = 5
    forged["state"]["last_event"] = forged_last
    restamped = stamp_document(forged)
    with pytest.raises(CarrierIntegrationError) as exc_info:
        env.carrier.restore_snapshot(restamped)
    assert exc_info.value.reason_code == "CONTOUR_RESTORE_CURSOR_MISMATCH"
    assert_contour_unchanged(env, digest_before, view_before)


def test_f1_restore_last_event_mismatch_caught_by_mirror_check(env):
    """Расхождение last_event.event_id (курсор на чужом событии) —
    отказ зеркала курсора."""
    run_through_sink(env, 2)
    digest_before = env.carrier.state_sha256()
    view_before = env.carrier.progression_view()
    forged = to_mutable(env.carrier.snapshot())
    last_event = dict(forged["state"]["last_event"])
    forged_id = "bar_closed-999999-forged"
    last_event["event_id"] = forged_id
    forged["state"]["last_event"] = last_event
    # Внутренняя консистентность H.3: event_id последнего события обязан
    # входить в processed_event_ids — заменяем последний id набора.
    ids = list(forged["state"]["processed_event_ids"])
    ids[-1] = forged_id
    forged["state"]["processed_event_ids"] = ids
    restamped = stamp_document(forged)
    with pytest.raises(CarrierIntegrationError) as exc_info:
        env.carrier.restore_snapshot(restamped)
    assert exc_info.value.reason_code == "CONTOUR_RESTORE_CURSOR_MISMATCH"
    assert_contour_unchanged(env, digest_before, view_before)


def test_f1_restore_on_instance_behind_cursor_refused(env):
    """Restore в контур, чей экземпляр УШЁЛ ВПЕРЁД мимо контура
    (события доставлены в loop напрямую — штатная точка входа H.5 — без
    observe контуром): зеркало курсора отказывает (fail-closed против
    рассинхронизации контура с экземпляром)."""
    run_through_sink(env, 3)
    envelope = env.carrier.snapshot()  # курсор конверта: 3
    digest_before = env.carrier.state_sha256()
    for event in env.events[3:5]:
        result = env.loop.run((event,))
        assert not result.has_failures
    # Экземпляр теперь на курсоре 5; конверт описывает курсор 3.
    with pytest.raises(CarrierIntegrationError) as exc_info:
        env.carrier.restore_snapshot(envelope)
    assert exc_info.value.reason_code == "CONTOUR_RESTORE_CURSOR_MISMATCH"
    assert env.carrier.state_sha256() == digest_before


def test_f1_restore_on_reset_instance_refused(env):
    """Restore в контур, чей экземпляр сброшен (RESET/новая эпоха): контур
    ожидаемо отказывает (статус/курсор не соответствуют ACTIVE-потоку)."""
    run_through_sink(env, 2)
    envelope = env.carrier.snapshot()
    reset_event = RuntimeEvent.from_mapping({
        "event_id": "reset-requested-f1-r-1",
        "event_type": "RESET_REQUESTED",
        "instrument_id": env.instance.instrument_id,
        "event_time": "2026-01-05T10:06:00Z",
        "sequence_number": 3,
        "payload": {},
        "source": "stage_f1_fixture",
        "execution_run_id": env.instance.execution_run_id,
        "stream_epoch": 1,
    })
    # Сброс через РЕАЛЬНЫЙ loop напрямую (мимо sink: контур отказал бы на
    # observe; здесь проверяем поведение restore, а не sink).
    result = env.loop.run((reset_event,))
    assert not result.has_failures
    assert result.outcomes[0].kind == "reset"
    fresh = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_f1", instance=env.instance,
        stream_epoch=2, opened_event_anchor=anchor_of_first_event(env.events))
    # Эпоха конверта 1 != ожидаемая 2 -> отказ по эпохе (не мигрирует).
    with pytest.raises(CarrierIntegrationError) as exc_info:
        fresh.restore_snapshot(envelope)
    assert exc_info.value.reason_code == \
        "CONTOUR_RESTORE_STREAM_EPOCH_MISMATCH"


# --- честная граница: пере-штампованный счётчик носителя ------------------------------

def test_f1_re_stamped_progression_count_boundary_and_post_factum_catch(env):
    """ЧЕСТНАЯ ГРАНИЦА (документирована): пере-штампованный конверт с
    подменённым ТОЛЬКО счётчиком носителя (events_processed/last_event
    НЕ тронуты — зеркало курсора проходит) проходит restore: codec не
    может отличить «свой» счётчик (нет независимой копии — единственный
    источник истины). ЛОВИТСЯ пост-фактум: корреляция с РЕАЛЬНОЙ лентой
    сертификации даёт CORRELATION_PROGRESSION_MISMATCH (паритет
    восстанавливает истину по независимым свидетелям)."""
    from historical_engine.carrier_integration import \
        correlate_delivery_report, CorrelationMismatchError
    run_through_sink(env, 3)
    real_tape = env.carrier.certification_log
    envelope = env.carrier.snapshot()
    # Контур-жертва: тот же экземпляр/курсор; restore пере-штампованного.
    victim = BarProgressionCarrierRuntime(
        block_instance_id="bar_progression_f1", instance=env.instance,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(env.events))
    victim.restore_snapshot(envelope)
    # Подмена счётчика 3 -> 99 с пере-штамповкой.
    forged = to_mutable(envelope)
    block_id = env.carrier.block_instance_id
    block = dict(forged["state"]["blocks"][block_id])
    payload = dict(block["payload"])
    payload["progression_count"] = 99
    block["payload"] = payload
    forged["state"]["blocks"][block_id] = block
    restamped = stamp_document(forged)
    victim.restore_snapshot(restamped)  # честная граница: проходит
    assert victim.progression_view().progression_count == 99
    # ПОСТ-ФАКТУМ: корреляция с реальной лентой (3) ловит подмену.
    # Correction 02: контракт корреляции строже — parity-наблюдения
    # payload обязательны (восстановленная жертва несёт пустую
    # сегментную ленту — тестовый слой передаёт РЕАЛЬНЫЕ наблюдения
    # прогона; intent теста — прогрессионный mismatch — сохранён).
    with pytest.raises(CorrelationMismatchError) as exc_info:
        correlate_delivery_report(
            certificates=real_tape, carrier=victim, report=_fake_report(env),
            parity_records=env.carrier.parity_log)
    assert exc_info.value.reason_code == "CORRELATION_PROGRESSION_MISMATCH"


def _fake_report(env):
    """Минимальный DELIVERED-отчёт-свидетель из РЕАЛЬНОЙ ленты
    (тестовый слой; полный контракт отчёта — HE-2 драйверные тесты).
    Correction 02: OHLCV записей берётся из payload РЕАЛЬНЫХ событий
    плана (payload parity в корреляции теперь сравнивает все пять
    полей; intent теста — прогрессионный mismatch, не payload)."""
    from historical_engine.event_driver import DeliveryRecord, DeliveryReport
    events_by_sequence = {event.sequence_number: event
                          for event in env.events}
    records = []
    for position, item in enumerate(env.carrier.certification_log):
        bar = events_by_sequence[item.sequence_number].payload["bar"]
        records.append(DeliveryRecord(
            index=position, event_id=item.event_id,
            event_type=item.event_type, figi="BBG000000101", ticker="F1A",
            instrument_id=item.instrument_id,
            event_time=events_by_sequence[item.sequence_number].event_time,
            sequence_number=item.sequence_number,
            stream_epoch=item.stream_epoch,
            open=bar["open"], high=bar["high"], low=bar["low"],
            close=bar["close"], volume=bar["volume"]))
    records = tuple(records)
    return DeliveryReport(
        status="DELIVERED", dataset_sha256="f" * 64,
        bindings=("BBG000000101|F1A|" + env.carrier.instrument_id,),
        execution_run_id=env.carrier.execution_run_id,
        stream_epoch=env.carrier.stream_epoch,
        source_label="stage_f1_fixture",
        ordering_rule="(event_time, FIGI)",
        prepared_event_count=len(records),
        delivered_count=len(records),
        first_event_time=records[0].event_time if records else None,
        last_event_time=records[-1].event_time if records else None,
        clock_final_time=records[-1].event_time if records else None,
        stop_error=None, rejected_event_id=None,
        rejected_reason_codes=(), events=records)
