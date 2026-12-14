# historical_engine/tests/test_stage_f1_correction02_decision_a.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE F1. CORRECTION 02.
# РЕШЕНИЕ ВЛАДЕЛЬЦА OD-F1-C01-01 — ACCEPTED, ВАРИАНТ A (НОВЫЙ файл —
# прежние F1-тесты не изменены ни одной строкой).
#
# ПРИНЯТЫЙ КОНТРАКТ (реестр HE_P16_STAGE_F1_OWNER_DECISION_REGISTER.md):
#   * RuntimeInstance фиксирует обработанное событие; BarProgression
#     Carrier обновляет собственное состояние ОТДЕЛЬНО; два обновления
#     НЕ являются одной атомарной транзакцией;
#   * система НЕ заявляет атомарность; crash-window между двумя
#     обновлениями — допустимая архитектурная граница Stage F1;
#   * strict restore ОБЯЗАН обнаруживать рассогласование пары и
#     завершаться fail-closed;
#   * ЗАПРЕЩЕНЫ: автоматическое восстановление, автоматическое
#     исправление, догоняющее продвижение carrier, молчаливое принятие
#     несовпадающих состояний;
#   * решение A НЕ разрешает ослаблять проверки, добавлять repair
#     fallback или маскировать crash-window;
#   * будущий durable persistence обязан сохранять пару (RuntimeInstance,
#     carrier state) одной согласованной durable-записью.
#
# ЧТО ДОКАЗЫВАЮТ ТЕСТЫ (по пунктам ТЗ Correction 02 §4):
#   DA-01 штатное обновление RuntimeInstance и carrier (пара движется
#        вместе, окно закрывается observe на каждом событии);
#   DA-02 моделирование аварии между двумя обновлениями: точное
#        состояние пары в окне, побитовая неизменность контура,
#        отсутствие сертификата N;
#   DA-03 обнаружение рассогласования при strict restore (зеркало
#        курсора) + побитовая неизменность контура после ОТКАЗА
#        (никакого частичного restore);
#   DA-04 отказ восстановления при несовпадающих состояниях +
#        ОТСУТСТВИЕ автоматического repair: продолжение потока через
#        штатный sink — typed refusal, контур побитово не меняется,
#        никакого скрытого догоняющего продвижения;
#   DA-05 отсутствие молчаливого принятия после отказа restore:
#        контур остаётся в начальном состоянии, наблюдение продолжения
#        отказывает, никакой публичный вызов не «чинит» pair;
#   DA-06 завершение прерванной последовательности возможно ТОЛЬКО
#        явным вызовом с ДОКАЗАННЫМ исходом: подменный исход/событие
#        отказывают сертификацией (без доказательства нет и «ремонта»);
#        реальный исход закрывает окно штатно (дизайн-точка observe,
#        НЕ автоматический repair: sink не повторяет, драйвер
#        останавливается — HE-2-A).
#
# ЧЕСТНЫЕ МЕТКИ: состояния «терминации в окне» собираются штатными
# публичными вызовами (loop.run / observe_accepted) в той же
# последовательности, что и в CertifiedProgressionSink; подменные
# исходы/события для негативных проверок конструируются ТЕСТОВЫМ
# слоем ([FIXTURE]) поверх РЕАЛЬНЫХ identity — прецедент
# test_stage_f1_correction01_audit.py.

from __future__ import annotations

from types import SimpleNamespace

import pytest

from historical_engine.carrier_integration import (
    BarProgressionCarrierRuntime,
    CarrierIntegrationError,
    CertifiedProgressionSink,
)
from historical_engine.event_certification import EventCertificationError
from runtime_orchestration.dispatcher import DispatchOutcome
from runtime_orchestration import RuntimeLifecycleController
from strategy_runtime.events import RuntimeEvent

from stage_f1_fixtures import (
    DEFAULT_RUN_ID,
    anchor_of_first_event,
    assemble_f1_instance,
    make_bar_source,
    make_f1_loop,
)

BLOCK_ID = "bar_progression_f1"


# --- локальная сборка РЕАЛЬНОГО контура (прецедент _build_contour) ---------------------

def _build_contour(*, bar_count: int = 6) -> SimpleNamespace:
    instance = assemble_f1_instance()
    loop = make_f1_loop(instance)
    _source, events = make_bar_source(bar_count=bar_count)
    carrier = BarProgressionCarrierRuntime(
        block_instance_id=BLOCK_ID, instance=instance, stream_epoch=1,
        opened_event_anchor=anchor_of_first_event(events))
    sink = CertifiedProgressionSink(event_loop=loop, carriers={
        instance.runtime_instance_id: carrier})
    return SimpleNamespace(instance=instance, loop=loop, events=events,
                           carrier=carrier, sink=sink)


def _cursors(env) -> "tuple[int, int]":
    """(events_processed экземпляра, events_processed контейнера
    контура) — РЕАЛЬНЫЕ курсоры двух разных контейнеров."""
    return (env.instance.state_payload()["events_processed"],
            env.carrier.state_payload()["events_processed"])


def _carrier_digest(carrier) -> dict:
    """Полный побитовый портрет КОНТУРА: sha256 состояния, курсор,
    лента сертификатов, лента parity, прогрессия."""
    view = carrier.progression_view()
    return {
        "state_sha256": carrier.state_sha256(),
        "events_processed": carrier.state_payload()["events_processed"],
        "certificates": carrier.certification_log,
        "parity": carrier.parity_log,
        "progression_count": view.progression_count,
        "last_bar_event_id": view.last_bar_event_id,
    }


# ======================================================================================
# DA-01: штатное обновление RuntimeInstance и carrier (решение A не меняет
# штатный путь; окно закрывается observe на КАЖДОМ событии)
# ======================================================================================

def test_da01_normal_paired_update_cursors_move_together():
    """ШТАТНЫЙ ПУТЬ (OD-F1-C01-01): каждое доставленное событие
    коммитится дважды — экземпляром (внутри loop.run) и контуром (в
    observe_accepted); после возврата sink курсоры РАВНЫ; лента
    сертификатов и лента parity 1:1; атомарность ПАРЫ коммитов при
    этом НЕ заявляется (граница решения A)."""
    env = _build_contour()
    for event in env.events[:4]:
        assert not env.sink((event,)).has_failures
        assert _cursors(env) == (event.sequence_number,) * 2
    assert len(env.carrier.certification_log) == \
        len(env.carrier.parity_log) == 4


# ======================================================================================
# DA-02: моделирование аварии между двумя обновлениями
# ======================================================================================

def test_da02_termination_in_window_exact_pair_state():
    """АВАРИЯ В ОКНЕ (OD-F1-C01-01): процесс остановлен между коммитом
    runtime и observe_accepted -> экземпляр УЖЕ на N, контур ЕЩЁ на
    N-1 (рассогласованная пара, направление единственно возможное);
    контур побитово не изменён (sha256/ленты/прогрессия); сертификат N
    и parity-наблюдение N НЕ существуют (observe не был завершён)."""
    env = _build_contour()
    for event in env.events[:2]:
        assert not env.sink((event,)).has_failures
    digest_before = _carrier_digest(env.carrier)

    # Точная последовательность sink: loop.run вернулся (коммит
    # экземпляра выполнен), observe НЕ вызван (авария в окне).
    outcome = env.loop.run((env.events[2],)).outcomes[0]
    assert outcome.accepted is True

    assert _cursors(env) == (3, 2)          # рассогласованная пара
    digest_after = _carrier_digest(env.carrier)
    assert digest_after == digest_before    # побитово не изменён
    trace_ids = {record.get("event_id")
                 for record in env.instance.execution_trace()
                 if record.get("kind") == "event"}
    assert env.events[2].event_id in trace_ids  # экземпляр закоммитил N


# ======================================================================================
# DA-03: обнаружение рассогласования при strict restore + никакого частичного restore
# ======================================================================================

def test_da03_strict_restore_fails_closed_on_desynced_pair():
    """STRICT RESTORE (OD-F1-C01-01): рассогласованная durable-пара
    (снапшот контура @2, снапшот экземпляра @3 — снят в окне) ->
    зеркалом курсора CONTOUR_RESTORE_CURSOR_MISMATCH, fail-closed;
    контур после ОТКАЗА побитово в начальном состоянии (никакого
    частичного restore, никакого «восстановить и подвинуть»)."""
    env = _build_contour()
    for event in env.events[:2]:
        assert not env.sink((event,)).has_failures
    carrier_snapshot = env.carrier.snapshot()      # durable контур @2
    env.loop.run((env.events[2],))                 # авария в окне
    instance_snapshot = env.instance.snapshot()    # durable экземпляр @3

    fresh_instance = assemble_f1_instance(activate=False)
    fresh_instance.restore_snapshot(instance_snapshot)
    assert fresh_instance.state_payload()["events_processed"] == 3
    fresh_carrier = BarProgressionCarrierRuntime(
        block_instance_id=BLOCK_ID, instance=fresh_instance,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(env.events))
    digest_before = _carrier_digest(fresh_carrier)

    with pytest.raises(CarrierIntegrationError) as exc_info:
        fresh_carrier.restore_snapshot(carrier_snapshot)
    assert exc_info.value.reason_code == "CONTOUR_RESTORE_CURSOR_MISMATCH"
    # Побитовая неизменность после отказа (НЕ только events_processed).
    assert _carrier_digest(fresh_carrier) == digest_before


# ======================================================================================
# DA-04: отказ восстановления при несовпадающих состояниях + никакого
# автоматического repair / скрытого догоняющего продвижения
# ======================================================================================

def test_da04_no_auto_repair_no_hidden_catchup():
    """БЕЗ AUTO-REPAIR (OD-F1-C01-01): после аварии в окне продолжение
    потока через ШТАТНЫЙ sink отказывает typed refusal
    (CONTOUR_SEQUENCE_CONTINUITY_MISMATCH — контур пропустил событие N);
    контур побитово не меняется (никакого скрытого догоняющего
    продвижения до N/N+1); ленты не растут. Честная граница решения A:
    коммит экземпляра уже выполнен внутри loop.run ДО отказа контура
    (окно — свойство runtime, принятое владельцем); sink пробрасывает
    отказ как есть -> драйвер классифицирует STOPPED_DELIVERY_ERROR и
    останавливает прогон (HE-2-A: повторов нет)."""
    env = _build_contour()
    for event in env.events[:2]:
        assert not env.sink((event,)).has_failures
    env.loop.run((env.events[2],))                 # авария в окне: (3, 2)
    digest_before = _carrier_digest(env.carrier)

    # Продолжение потока: событие 4 через штатный sink.
    with pytest.raises(CarrierIntegrationError) as exc_info:
        env.sink((env.events[3],))
    assert exc_info.value.reason_code == \
        "CONTOUR_SEQUENCE_CONTINUITY_MISMATCH"
    # Контур побитово не изменился: никакого догоняющего продвижения.
    assert _carrier_digest(env.carrier) == digest_before
    assert len(env.carrier.certification_log) == 2
    assert env.carrier.progression_view().progression_count == 2


# ======================================================================================
# DA-05: никакого молчаливого принятия после отказа restore
# ======================================================================================

def test_da05_no_silent_acceptance_after_refused_restore():
    """БЕЗ МОЛЧАЛИВОГО ПРИНЯТИЯ (OD-F1-C01-01): после отказа restore
    рассогласованной пары (3 против 2) контур остаётся в НАЧАЛЬНОМ
    состоянии; наблюдение продолжения отказывает; повторная попытка
    restore тем же конвертом отказывает тем же типизированным образом
    (никакой деградации в «принять как есть» после первого отказа);
    никакой публичный вызов контура не приводит пару в согласованное
    состояние без доказательства (см. DA-06 — доказательство
    обязательно)."""
    env = _build_contour()
    for event in env.events[:2]:
        assert not env.sink((event,)).has_failures
    carrier_snapshot = env.carrier.snapshot()
    env.loop.run((env.events[2],))
    instance_snapshot = env.instance.snapshot()

    fresh_instance = assemble_f1_instance(activate=False)
    fresh_instance.restore_snapshot(instance_snapshot)
    RuntimeLifecycleController().activate(fresh_instance)
    fresh_carrier = BarProgressionCarrierRuntime(
        block_instance_id=BLOCK_ID, instance=fresh_instance,
        stream_epoch=1, opened_event_anchor=anchor_of_first_event(env.events))

    for _attempt in (1, 2):
        with pytest.raises(CarrierIntegrationError) as exc_info:
            fresh_carrier.restore_snapshot(carrier_snapshot)
        assert exc_info.value.reason_code == \
            "CONTOUR_RESTORE_CURSOR_MISMATCH"
    # Контур по-прежнему в начальном состоянии (restore не выполнен).
    assert fresh_carrier.state_payload()["events_processed"] == 0
    assert fresh_carrier.progression_view().progression_count == 0
    assert fresh_carrier.certification_log == ()
    assert fresh_carrier.parity_log == ()
    # Наблюдение продолжения отказывает (курсор контура 0, событие 4):
    # исход события 4 — РЕАЛЬНЫЙ (штатный loop -> dispatcher ->
    # process_event), но контур пропустил событие 3 — отказ по
    # непрерывности наблюдения.
    outcome = make_f1_loop(fresh_instance).run(
        (env.events[3],)).outcomes[0]
    assert outcome.accepted is True
    with pytest.raises(CarrierIntegrationError) as exc_info:
        fresh_carrier.observe_accepted(event=env.events[3],
                                       outcome=outcome)
    assert exc_info.value.reason_code == \
        "CONTOUR_SEQUENCE_CONTINUITY_MISMATCH"
    assert fresh_carrier.state_payload()["events_processed"] == 0


# ======================================================================================
# DA-06: завершение прерванной последовательности — ТОЛЬКО с доказанным исходом
# ======================================================================================

def test_da06_window_completion_is_proof_gated():
    """ЗАВЕРШЕНИЕ ОКНА ДОКАЗАТЕЛЬСТВОМ (OD-F1-C01-01; честная
    документация границы): прерванную последовательность двух коммитов
    может завершить ТОЛЬКО явный вызов observe_accepted с РЕАЛЬНЫМ
    исходом ЭТОГО события — сертификация перепроверяет append-only
    журнал экземпляра по ПОЛНОМУ набору журнальных полей:
      (a) подменный исход (accepted/OK/kind, но ложный
          state_version_after) -> TRACE_RECORD_NOT_FOUND, контур
          побитово не изменён;
      (b) подменное событие с теми же event_id/sequence_number
          (детерминированный identity потока), но другим event_time/
          payload -> TRACE_RECORD_NOT_FOUND — подмена не «чинит» пару;
      (c) РЕАЛЬНЫЙ исход закрывает окно штатно (курсоры 3==3) — это
          дизайн-точка observe, НЕ автоматический repair: sink не
          повторяет доставку (HE-2-A), автоматических вызовов нет,
          любое завершение — явное действие владельца с доказательством.
    Никакого repair fallback в коде контура не существует: единственный
    путь — тот же observe_accepted, обязательный для каждого события."""
    env = _build_contour()
    for event in env.events[:2]:
        assert not env.sink((event,)).has_failures
    outcome = env.loop.run((env.events[2],)).outcomes[0]
    assert _cursors(env) == (3, 2)
    digest_before = _carrier_digest(env.carrier)

    # (a) подменный исход: ложный state_version_after.
    forged_outcome = DispatchOutcome(
        runtime_instance_id=env.instance.runtime_instance_id,
        accepted=True, kind="event", state_version_after=99,
        stream_epoch_after=env.events[2].stream_epoch,
        reason_code="OK", error=None)
    with pytest.raises(EventCertificationError) as exc_info:
        env.carrier.observe_accepted(event=env.events[2],
                                     outcome=forged_outcome)
    assert exc_info.value.reason_code == "TRACE_RECORD_NOT_FOUND"
    assert _carrier_digest(env.carrier) == digest_before

    # (b) подменное событие: те же event_id/sequence, другой
    #     event_time/payload (валидный BAR_CLOSED по H.3).
    forged_event = RuntimeEvent.from_mapping({
        "event_id": env.events[2].event_id,
        "event_type": "BAR_CLOSED",
        "instrument_id": env.instance.instrument_id,
        "event_time": "2026-01-05T23:59:00Z",
        "sequence_number": env.events[2].sequence_number,
        "payload": {"bar": {"open": 500.0, "high": 502.0, "low": 499.0,
                            "close": 501.0, "volume": 12.0}},
        "source": env.events[2].source,
        "execution_run_id": DEFAULT_RUN_ID,
        "stream_epoch": env.events[2].stream_epoch,
    })
    assert forged_event.event_id == env.events[2].event_id
    with pytest.raises(EventCertificationError) as exc_info:
        env.carrier.observe_accepted(event=forged_event, outcome=outcome)
    assert exc_info.value.reason_code == "TRACE_RECORD_NOT_FOUND"
    assert _carrier_digest(env.carrier) == digest_before

    # (c) РЕАЛЬНЫЙ исход закрывает окно штатно.
    certificate = env.carrier.observe_accepted(event=env.events[2],
                                               outcome=outcome)
    assert certificate is not None
    assert _cursors(env) == (3, 3)
    assert len(env.carrier.certification_log) == \
        len(env.carrier.parity_log) == 3
