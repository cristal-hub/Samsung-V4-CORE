# historical_engine/tests/test_stage_f2_position_context_integration.py
# SAMSUNG V4 — STAGE F / SF-1. ИНТЕГРАЦИЯ POSITIONCONTEXT (TC-1).
#
# Обязательные тесты шага SF-1 (спецификация
# Samsung_V4_CORE_Stage_F_Task01_Historical_Engine_Spec_v1.1.md §9.2/§11):
#   T-F2-BST/RST/SB1/SB2/SB3/IDX/KEY/NOOP + adversarial-сценарии.
#
# РАТИФИЦИРОВАННЫЕ РЕШЕНИЯ (не пересматриваются):
#   * F0-OD-A = D-F2-1 + D-F2-2 + D-F2-6: вариант A1 (2 защищённых
#     файла), захват маркера S-B в той же итерации _run_interleaved до
#     loop.run, точка записи 1b (после intake, до fill);
#   * OD-RT-3-A (D-F2-3): bootstrap = штатный MISSING + маркер
#     bootstrap_window; FLAT не подставляется;
#   * OD-RT-1 (D-F2-4): reset = запись NOT_APPLICABLE +
#     RESET_EVENT_NO_PROVISIONING; provisioning не выполняется;
#   * Q-6 (D-F2-5): batch_post_pass + S-B = типированный отказ
#     POSITION_WIRING_SB_MODE_UNSUPPORTED до обработки событий;
#     batch + S-A остаётся допустимым.
#
# ПРАВИЛА:
#   * РЕАЛЬНЫЕ публичные API защищённых стадий (exit_glue/exit_contracts/
#     H.3/H.5/H.7.5); контракты не подменяются фиктивными реализациями;
#     spy-обёртки ТОЛЬКО регистрируют порядок/аргументы вызовов,
#     делегируя настоящему методу (прецедент proxy-фикстур
#     correction-тестов H7.5);
#   * конверт TC-1 передаётся отдельным outcome-каналом (event record
#     ключ "context" — полное jsonable-представление конверта);
#     BlockExecutionContext v1 не затрагивается (§6.2/§4.5 спецификации;
#     G-1/G-2; OD-2b §3.1);
#   * EXECUTION_DISABLED не изменяется; торговая логика не меняется;
#   * детерминизм: фиксированные метки/константы; никаких wall-clock/
#     случайности/сети/окружения;
#   * fixture-данные — синтетические CSV конфтеста HE-1 (tmp_path).
from dataclasses import FrozenInstanceError

import pytest

# --- штатные фикстуры контура HE-3 (идентичны regression) -------------------
import test_he3_virtual_integration as he3

from historical_engine.virtual_integration import (
    EXECUTION_DISABLED,
    VirtualHistoryRunner,
    VirtualIntegrationBuilder,
)

# --- защищённые пакеты (публичные API) ---------------------------------------
from exit_contracts.position_context import POSITION_CONTEXT_V1, \
    PositionContextFactory, PositionContextStaleError
from exit_contracts.providers.position_context_provider import (
    REASON_STALE_VERSION,
    REASON_VIEW_UNAVAILABLE,
    REASON_WATERMARK_UNAVAILABLE,
    ProviderStatus,
)
from exit_glue.position_context_wiring import (
    WIRING_INSTRUMENT_MISMATCH,
    WIRING_RUN_IDENTITY_MISMATCH,
    WIRING_STREAM_EPOCH_MISMATCH,
    PositionContextProvisioningError,
)
from runtime_orchestration.bar_source import InMemoryBarSource
from strategy_runtime import events as runtime_events
from strategy_runtime.events import RuntimeEventType
from virtual_execution.errors import ExecutionStateError

# --- детерминированные константы SF-1 ----------------------------------------

_SF1_RESET_EVENT_TIME = "2026-01-05T10:40:00Z"
_SF1_RESET_EVENT_ID = "sf1-reset-000001"
_SF1_SOURCE_LABEL = "historical_event_driver"
_SF1_FIGI_BY_INSTRUMENT = {he3.INST_A: "BBG000000001",
                           he3.INST_B: "BBG000000002"}


# --- сборка событий штатным H.5-источником (РОВНО как в event_driver) -------

def _bar_events_for(dataset, instrument_id: str, *, stream_epoch: int = 1) -> list:
    """BAR_CLOSED-события одного инструмента штатным InMemoryBarSource
    (H.5 bar_source.py; форма записи бара — РОВНО
    HistoricalBar.to_bar_entry() HE-1; никакой дублирующей сборки)."""
    entries = [bar.to_bar_entry() for bar in dataset.all_bars()
               if bar.figi == _SF1_FIGI_BY_INSTRUMENT[instrument_id]]
    source = InMemoryBarSource(
        instrument_id=instrument_id,
        execution_run_id=he3.EXECUTION_RUN_ID,
        stream_epoch=stream_epoch,
        source=_SF1_SOURCE_LABEL,
        open_session=False,
        close_session=False)
    source.load_bars(entries)
    return [event for event in source.events()
            if event.event_type is RuntimeEventType.BAR_CLOSED]


def _rid_for_instrument(integration, instrument_id: str) -> str:
    """rid экземпляра по instrument_id (H.3 identity; без догадок)."""
    matched = [rid for rid, instance in integration.instances.items()
               if instance.instrument_id == instrument_id]
    assert len(matched) == 1, (
        f"ожидается РОВНО один экземпляр для {instrument_id!r}; "
        f"получено {matched!r}")
    return matched[0]


def _reset_event(instrument_id: str, *, sequence_number: int) -> object:
    """RESET_REQUESTED штатным RuntimeEvent.from_mapping (H.3 §6;
    payload ровно {} — RESET_PAYLOAD_KEYS)."""
    return runtime_events.RuntimeEvent.from_mapping({
        "event_id": _SF1_RESET_EVENT_ID,
        "event_type": RuntimeEventType.RESET_REQUESTED.value,
        "instrument_id": instrument_id,
        "event_time": _SF1_RESET_EVENT_TIME,
        "sequence_number": sequence_number,
        "payload": {},
        "source": _SF1_SOURCE_LABEL,
        "execution_run_id": he3.EXECUTION_RUN_ID,
        "stream_epoch": 1,
    })


# --- spy-инструментарий реальных объектов (делегирование без подмены) -------

class _ProvisioningSpy:
    """Обёртка НАД реальным wiring'ом: каждый вызов делегируется
    настоящему provision() (контракт исполняется по-настоящему);
    регистрируются аргументы и момент вызова. identity_state_version
    фиксируется В МОМЕНТ вызова (live-объект H.3 читается тут же,
    а не при последующих assert'ах). Никакой подмены контракта."""

    def __init__(self, wiring, log: list) -> None:
        self._wiring = wiring
        self._log = log
        self.calls = []
        # необязательный pre-call probe: вызывается В ОКНЕ walk'а
        # (после intake, до advance) ДО делегирования — негативные
        # контролы, требующие временного окна (S-C); реальный вызов
        # при этом исполняется штатно
        self.pre_call_probe = None

    def provision(self, *, identity, state, event):
        self.calls.append({
            "identity": identity,
            "state": state,
            "event": event,
            "identity_state_version": identity.state_version,
        })
        self._log.append(("provision", event.event_id))
        if self.pre_call_probe is not None:
            self.calls[-1]["probe"] = self.pre_call_probe(
                identity, state, event)
        outcome = self._wiring.provision(identity=identity, state=state,
                                         event=event)
        # конверт фиксируется В ОКНЕ walk'а (до advance события N):
        # после advance якорь N-1 легитимно становится stale
        self.calls[-1]["outcome"] = outcome
        return outcome

    @property
    def call_count(self) -> int:
        return len(self.calls)


class _AdvanceSpy:
    """Обёртка НАД реальным vpm.advance (PD-20): делегирует настоящему
    методу; регистрирует порядок относительно provisioning'а."""

    def __init__(self, vpm, log: list) -> None:
        self._original = vpm.advance
        self._log = log

    def __call__(self, runtime_instance_id, stream_epoch, state_version):
        self._log.append(("advance", runtime_instance_id))
        return self._original(runtime_instance_id, stream_epoch,
                              state_version)


def _install_provision_spy(integration) -> _ProvisioningSpy:
    """Установка spy НАД реальным wiring'ом композиции (белый ящик:
    spy замещает ссылку композиции, делегируя исходному объекту)."""
    log: list = []
    spy = _ProvisioningSpy(
        integration.composition._position_context_wiring, log)
    integration.composition._position_context_wiring = spy
    return spy


def _install_advance_spy(integration, log: list) -> _AdvanceSpy:
    spy = _AdvanceSpy(integration.vpm, log)
    integration.vpm.advance = spy
    return spy


class _AnchorState:
    """Duck-typed пара для прямых вызовов wiring'а в adversarial
    сценариях (та же форма, что требует контракт provision)."""

    __slots__ = ("event_stream_epoch", "state_version")

    def __init__(self, event_stream_epoch: int,
                 state_version: int) -> None:
        self.event_stream_epoch = event_stream_epoch
        self.state_version = state_version


# --- фикстуры -----------------------------------------------------------------

@pytest.fixture()
def sf1_dataset(source, data_dir):
    return he3.build_dataset(source, data_dir, rows=8)


@pytest.fixture()
def sf1_config(sf1_dataset):
    return he3.build_config(sf1_dataset)


@pytest.fixture()
def integration(sf1_config):
    return VirtualIntegrationBuilder().build(sf1_config)


@pytest.fixture()
def bar_events(sf1_dataset):
    return {
        he3.INST_A: _bar_events_for(sf1_dataset, he3.INST_A),
        he3.INST_B: _bar_events_for(sf1_dataset, he3.INST_B),
    }


# --- обязательные тесты SF-1 ----------------------------------------------------

def test_t_f2_bst_bootstrap_missing(integration, bar_events, sf1_config):
    """T-F2-BST (OD-RT-3-A): первое событие эпохи — нет подтверждённого
    состояния позиции: штатный MISSING с маркером bootstrap_window=true;
    подмена на FLAT отсутствует; якорь — pre-dispatch H.3-маркер
    (epoch=1, version=1); причина — РОВНО фактический результат
    существующего провайдера (паритет S-B/S-A: composition-запись S-A
    несёт ту же причину — расхождение запись/провайдер исключено);
    конверта не существует — outcome-канал несёт context=None."""
    rid = _rid_for_instrument(integration, he3.INST_A)
    composition = integration.composition
    events = bar_events[he3.INST_A]
    # до прогона: подтверждённого состояния нет (bootstrap-окно)
    assert integration.vpm.confirmed_watermark(rid) is None
    result = composition.run([events[0]], mode="interleaved")
    assert result.halted is False
    record = composition.detailed_report()["event_records"][0]
    assert record["event_id"] == events[0].event_id
    pc = record["position_context"]
    assert pc["provider_status"] == "MISSING"
    assert pc["bootstrap_window"] is True
    assert pc["context_id"] is None
    assert pc["position_state_sha256"] is None
    # штатная причина провайдера: до первого advance VPM-экземпляр ещё
    # не создан (lazy-создание при первом advance) — первый MISSING-фактор
    # read_position_view -> None (POSITION_VIEW_UNAVAILABLE); после reset
    # (экземпляр существует, watermark None) — STATE_WATERMARK_UNAVAILABLE
    # (покрыто в T-F2-RST). Оба ветки провайдера — MISSING, никогда FLAT.
    assert pc["reason"].startswith(REASON_VIEW_UNAVAILABLE)
    assert pc["provider_status"] != ProviderStatus.FLAT.value
    # конверт TC-1 для MISSING не существует (§6.1.2) — отдельный
    # outcome-канал несёт context=None (никакой подмены, I-13)
    assert pc["context"] is None
    # привязка к событию/инструменту (identity композиции)
    assert pc["runtime_instance_id"] == rid
    assert pc["instrument_id"] == he3.INST_A
    assert pc["execution_run_id"] == he3.EXECUTION_RUN_ID
    assert pc["event_id"] == events[0].event_id
    assert pc["event_sequence_number"] == 1
    assert pc["event_stream_epoch"] == 1
    # якорь S-B: pre-dispatch H.3-состояние (1, 1)
    assert pc["anchor_stream_epoch"] == 1
    assert pc["anchor_state_version"] == 1
    # provisioning read-only: advance (шаг 6) подтвердил коммит N как
    # обычно (N-1 семантика не нарушена)
    assert integration.vpm.confirmed_watermark(rid) == (1, 2)

    # ПАРИТЕТ S-A/S-B (причина MISSING == фактический результат
    # существующего провайдера): та же bootstrap-ситуация в режиме S-A
    # (wiring есть, resolver=None — белый ящик переключения режима;
    # вызов wiring невозможен: якорь S-A не существует) — composition-
    # запись обязана нести РОВНО ту же причину, которую фактический
    # провайдер вернул в S-B выше (никакого ручного кодирования
    # причины). Свежая сборка — событие не переиспользуется.
    integration_sa = VirtualIntegrationBuilder().build(sf1_config)
    assert integration_sa.vpm.confirmed_watermark(
        _rid_for_instrument(integration_sa, he3.INST_A)) is None
    integration_sa.composition._dispatch_target_resolver = None
    events_sa = _bar_events_for(sf1_config.dataset, he3.INST_A)
    result_sa = integration_sa.composition.run(
        [events_sa[0]], mode="interleaved")
    assert result_sa.halted is False
    pc_sa = integration_sa.composition.detailed_report()[
        "event_records"][0]["position_context"]
    assert pc_sa["provider_status"] == "MISSING"
    assert pc_sa["bootstrap_window"] is True
    # причина S-A-записи == коду закрытого словаря причин фактического
    # результата провайдера (S-B): провайдер возвращает составную строку
    # "КОД: диагностический prose" (prose — не часть закрытого словаря
    # и не воспроизводится композиционным уровнем: импорт
    # exit_contracts запрещён, закрытие C §3.1); машинный код причины
    # совпадает РОВНО — расхождение запись/провайдер исключено
    assert pc["reason"].split(":", 1)[0] == REASON_VIEW_UNAVAILABLE
    assert pc_sa["reason"] == pc["reason"].split(":", 1)[0]
    assert pc_sa["reason"].startswith(REASON_VIEW_UNAVAILABLE)
    # якоря S-A не существует; конверта не существует (context=None)
    assert pc_sa["anchor_stream_epoch"] is None
    assert pc_sa["anchor_state_version"] is None
    assert pc_sa["anchor_state_sha256"] is None
    assert pc_sa["context"] is None
    assert pc_sa["provider_status"] != ProviderStatus.FLAT.value


def test_t_f2_rst_reset_not_applicable(integration, bar_events):
    """T-F2-RST (OD-RT-1): provisioning на RESET-событии НЕ выполняется;
    всегда явная запись NOT_APPLICABLE c RESET_EVENT_NO_PROVISIONING;
    никакого молчаливого пропуска."""
    rid = _rid_for_instrument(integration, he3.INST_A)
    composition = integration.composition
    events = bar_events[he3.INST_A]
    composition.run([events[0]], mode="interleaved")
    composition.run([events[1]], mode="interleaved")
    spy = _install_provision_spy(integration)
    reset = _reset_event(he3.INST_A, sequence_number=3)
    result = composition.run([reset], mode="interleaved")
    assert result.halted is False
    record = composition.detailed_report()["event_records"][0]
    assert record["event_id"] == reset.event_id
    # точная ратифицированная форма записи (D-F2-4)
    assert record["position_context"] == {
        "status": "NOT_APPLICABLE",
        "reason_code": "RESET_EVENT_NO_PROVISIONING",
        "reset_skipped": True,
    }
    # provisioning НЕ вызывался на reset-событии
    assert spy.call_count == 0
    # точка записи 1b: после intake (decision_input/decision), до шага 2
    keys = list(record.keys())
    assert keys.index("position_context") > keys.index("decision_input")
    assert keys.index("position_context") > keys.index("decision")
    assert keys.index("position_context") < keys.index("stream_items")
    # RESET-протокол исполнен штатно: vpm.on_reset вернул bootstrap-окно
    assert integration.vpm.confirmed_watermark(rid) is None

    # POST-RESET-WINDOW (досье §2.4): первое событие новой эпохи до
    # первого advance — VPM-экземпляр существует (создан advance'ами
    # прежней эпохи), watermark None -> штатный MISSING с причиной
    # STATE_WATERMARK_UNAVAILABLE и маркером bootstrap_window; FLAT не
    # подставляется. События новой эпохи — штатный InMemoryBarSource
    # с stream_epoch=2 (последовательность потока перезапускается).
    next_epoch_events = _bar_events_for(
        integration.config.dataset, he3.INST_A, stream_epoch=2)
    composition.run([next_epoch_events[0]], mode="interleaved")
    post_reset = composition.detailed_report()["event_records"][0]
    assert post_reset["event_id"] == next_epoch_events[0].event_id
    pc_post = post_reset["position_context"]
    assert pc_post["provider_status"] == "MISSING"
    assert pc_post["bootstrap_window"] is True
    assert pc_post["reason"].startswith(REASON_WATERMARK_UNAVAILABLE)
    assert pc_post["provider_status"] != ProviderStatus.FLAT.value
    # конверта не существует — outcome-канал несёт context=None
    assert pc_post["context"] is None
    # provisioning на пост-reset событии исполняется штатно (не reset)
    assert spy.call_count == 1


def test_t_f2_sb1_sb_capture_and_call_point(integration, bar_events):
    """T-F2-SB1 (D-F2-2/D-F2-1): S-B-маркер захвачен ДО dispatch (та же
    итерация _run_interleaved), provisioning выполнен в точке 1b —
    внутри [начало walk, fill/advance), якорь == N-1 H.3-маркер ==
    VPM watermark; точное равенство якоря пройдено (FLAT, не INVALID);
    вызов происходит ПОСЛЕ intake события N (версия H.3 уже увеличена),
    но ДО advance того же события."""
    rid = _rid_for_instrument(integration, he3.INST_A)
    composition = integration.composition
    events = bar_events[he3.INST_A]
    log: list = []
    spy = _install_provision_spy(integration)
    spy._log = log
    _install_advance_spy(integration, log)

    records = []
    for event in events:
        result = composition.run([event], mode="interleaved")
        assert result.halted is False
        records.append((event,
                        composition.detailed_report()["event_records"][0]))

    # ровно один provisioning на событие (никакого двойного)
    assert spy.call_count == len(events)

    previous_confirmed = None
    for index, (event, record) in enumerate(records):
        pc = record["position_context"]
        if index == 0:
            # bootstrap — покрыт T-F2-BST
            assert pc["provider_status"] == "MISSING"
            previous_confirmed = record["confirmed_after_advance"]
            continue
        assert pc["provider_status"] == "FLAT"
        assert pc["reason"] is None
        # якорь == N-1 == confirmed watermark ПОСЛЕ предыдущего advance
        assert pc["anchor_state_version"] == previous_confirmed[1]
        assert pc["anchor_stream_epoch"] == previous_confirmed[0]
        # точное равенство якоря пройдено провайдером (пост-advance
        # вызов дал бы INVALID stale — это доказывает точку [walk, fill))
        assert pc["position_state_sha256"] == pc["anchor_state_sha256"]
        # anchor provisioning'а == pre-dispatch H.3-маркер (S-B)
        call = spy.calls[index]
        assert call["state"].event_stream_epoch == \
            pc["anchor_stream_epoch"]
        assert call["state"].state_version == pc["anchor_state_version"]
        # вызов ПОСЛЕ intake события N: версия H.3 в момент вызова уже
        # равна версии коммита N (== confirmed_after_advance записи)
        assert call["identity_state_version"] == \
            record["confirmed_after_advance"][1]
        # и строго больше якоря N-1 (независимые часы согласованы)
        assert call["identity_state_version"] == \
            pc["anchor_state_version"] + 1
        previous_confirmed = record["confirmed_after_advance"]

    # порядок вызовов: provision события N строго ДО advance события N;
    # между соседними provisioning'ами ровно один advance
    provision_positions = [i for i, item in enumerate(log)
                           if item[0] == "provision"]
    advance_positions = [i for i, item in enumerate(log)
                         if item[0] == "advance"]
    assert len(provision_positions) == len(events)
    assert len(advance_positions) == len(events)
    for index in range(len(events)):
        assert provision_positions[index] < advance_positions[index], (
            "provisioning события обязан исполняться до advance этого "
            "события (интервал [walk, fill))")
    if len(events) > 1:
        for index in range(len(events) - 1):
            assert provision_positions[index] < advance_positions[index] \
                < provision_positions[index + 1]


def test_t_f2_sb2_targets_not_one_fail_closed(integration, bar_events):
    """T-F2-SB2: количество ACTIVE-целей != 1 — fail-closed отказ БЕЗ
    provisioning'а. (а) 2 цели на этапе захвата S-B -> типированный
    отказ композиции; (б) 0 целей -> тот же отказ; (в) РЕАЛЬНЫЙ
    контракт H.5: событие без экземпляра с ключом -> DispatchError
    ДО walk'а; provisioning не выполняется ни в одном сценарии."""
    composition = integration.composition
    events = bar_events[he3.INST_A]
    spy = _install_provision_spy(integration)
    original_resolver = composition._dispatch_target_resolver

    # (в) РЕАЛЬНЫЙ контракт H.5+H7.5: событие неизвестного инструмента —
    # ни одного экземпляра с ключом; SequentialEventLoop (§8.3 шаг 3)
    # преобразует DispatchError в РОВНО один не-accepted исход; walk
    # исполняется БЕЗ provisioning'а (не-accepted исход не
    # провижинится), запись position_context отсутствует, delivery_failure
    # зафиксирован реальным журналом решений (fail-closed HE-2).
    foreign = runtime_events.RuntimeEvent.from_mapping({
        "event_id": "sf1-foreign-000001",
        "event_type": RuntimeEventType.BAR_CLOSED.value,
        "instrument_id": "inst_unknown_sf1",
        "event_time": "2026-01-05T10:00:00Z",
        "sequence_number": 1,
        "payload": {"bar": {"open": 100.0, "high": 102.0, "low": 99.0,
                            "close": 101.0, "volume": 1000.0}},
        "source": _SF1_SOURCE_LABEL,
        "execution_run_id": he3.EXECUTION_RUN_ID,
        "stream_epoch": 1,
    })
    failures_before = sum(
        1 for record in
        integration.decision_engine.journal.all_records()
        if record["kind"] == "delivery_failure")
    result = composition.run([foreign], mode="interleaved")
    assert result.halted is False
    record = composition.detailed_report()["event_records"][0]
    assert record["event_id"] == foreign.event_id
    assert "position_context" not in record
    assert spy.call_count == 0
    failures_after = sum(
        1 for record in
        integration.decision_engine.journal.all_records()
        if record["kind"] == "delivery_failure")
    assert failures_after == failures_before + 1

    # (а) 2 цели: захват S-B фиксирует len(targets) != 1 -> маркер
    # недоступен; для принятого события композиция отказывает
    # fail-closed БЕЗ provisioning'а; записи position_context нет.
    class _TwoTargets:
        """Тестовая эмуляция отчёта диспетчера о неоднозначности:
        реальный контракт неоднозначности H.5 (AmbiguousDispatchError
        при >1 ACTIVE-адресатах) закреплён собственными тестами H.5;
        здесь проверяется fail-closed реакция композиции на
        расхождение «целей != 1» на этапе захвата маркера."""

        @staticmethod
        def targets_for(event):
            return ("rti_sf1_a", "rti_sf1_b")

    composition._dispatch_target_resolver = _TwoTargets
    try:
        with pytest.raises(ExecutionStateError) as refused:
            composition.run([events[0]], mode="interleaved")
        assert "POSITION_WIRING_SB_MARKER_UNAVAILABLE" in str(refused.value)
        assert spy.call_count == 0
    finally:
        composition._dispatch_target_resolver = original_resolver

    # (б) 0 целей: тот же fail-closed отказ без provisioning'а.
    # ВНИМАНИЕ: сценарий (а) успел закоммитить events[0] в H.3 (dispatch
    # исполняется ДО walk'а; отказ произошёл на шаге 1b) — для (б)
    # используется свежее событие events[1] (повтор events[0] дал бы
    # DuplicateEvent -> H3_REJECTED -> не-accepted исход без 1b-гейта).
    class _ZeroTargets:
        @staticmethod
        def targets_for(event):
            return ()

    composition._dispatch_target_resolver = _ZeroTargets
    try:
        with pytest.raises(ExecutionStateError) as refused_zero:
            composition.run([events[1]], mode="interleaved")
        assert "POSITION_WIRING_SB_MARKER_UNAVAILABLE" in \
            str(refused_zero.value)
        assert spy.call_count == 0
    finally:
        composition._dispatch_target_resolver = original_resolver


def test_t_f2_sb3_batch_sb_refused_sa_allowed(integration, bar_events):
    """T-F2-SB3 (Q-6/D-F2-5): batch_post_pass + S-B -> типированный
    отказ POSITION_WIRING_SB_MODE_UNSUPPORTED ДО обработки любого
    события (нет коммитов, нет записей); batch + S-A остаётся
    допустимым (walkы идут; provisioning по S-A: bootstrap-MISSING на
    первых событиях, FLAT с якорем N-1 после первого advance)."""
    composition = integration.composition
    rid_a = _rid_for_instrument(integration, he3.INST_A)
    batch = [bar_events[he3.INST_A][0], bar_events[he3.INST_A][1],
             bar_events[he3.INST_B][0]]
    spy = _install_provision_spy(integration)

    # S-B + batch_post_pass: отказ ДО любой обработки
    with pytest.raises(ExecutionStateError) as refused:
        composition.run(batch, mode="batch_post_pass")
    assert "POSITION_WIRING_SB_MODE_UNSUPPORTED" in str(refused.value)
    assert spy.call_count == 0
    # отказ ДО любой обработки: отчёт прогона даже не инициализирован
    # (run() поднимает отказ до построения report) — состояние композиции
    # не содержит ни записей, ни доставок
    assert composition.detailed_report().get("event_records", []) == []
    assert composition.detailed_report().get("delivered", []) == []
    # ни одного H.3-коммита (состояние экземпляра не изменилось)
    assert integration.instances[rid_a].state_version == 1

    # S-A + batch_post_pass: допустим (Q-6); якорь — VPM watermark
    # точки вызова (resolver=None — белый ящик переключения режима)
    composition._dispatch_target_resolver = None
    result = composition.run(batch, mode="batch_post_pass")
    assert result.halted is False
    # merge-порядок H5 (event_time, figi): bar1_A, bar1_B, bar2_A
    assert sorted(result.delivered) == \
        sorted(event.event_id for event in batch)
    records = composition.detailed_report()["event_records"]
    assert len(records) == len(batch)
    # bootstrap-записи S-A формируются композиционным уровнем БЕЗ вызова
    # wiring'а (якорь S-A не существует — вызов невозможен); wired-вызов
    # ровно один — для FLAT-события после первого advance
    assert spy.call_count == 1
    by_event = {record["event_id"]: record for record in records}
    # первые события каждого экземпляра — bootstrap MISSING (S-A);
    # причина — РОВНО фактический результат существующего провайдера
    # (первое событие экземпляра: view недоступен →
    # POSITION_VIEW_UNAVAILABLE; паритет S-A/S-B закреплён T-F2-BST);
    # конверта не существует — context=None
    for event in (batch[0], batch[2]):
        pc = by_event[event.event_id]["position_context"]
        assert pc["provider_status"] == "MISSING"
        assert pc["bootstrap_window"] is True
        assert pc["reason"].startswith(REASON_VIEW_UNAVAILABLE)
        assert pc["context"] is None
    # второе событие экземпляра A: FLAT с якорем == watermark после
    # advance первого события того же экземпляра (N-1 семантика S-A);
    # конверт TC-1 передан отдельным outcome-каналом полностью
    second = by_event[batch[1].event_id]["position_context"]
    assert second["provider_status"] == "FLAT"
    assert second["bootstrap_window"] is False
    assert second["context"] is not None
    assert second["context"]["context_id"] == second["context_id"]
    assert second["context"]["position_state_sha256"] == \
        second["position_state_sha256"]
    assert second["context"]["position_context_version"] == \
        POSITION_CONTEXT_V1
    first_confirmed = by_event[batch[0].event_id]["confirmed_after_advance"]
    assert second["anchor_state_version"] == first_confirmed[1]
    assert second["anchor_stream_epoch"] == first_confirmed[0]


def test_t_f2_idx_identity_and_indexing(integration, bar_events):
    """T-F2-IDX: provisioning выполняется для НУЖНОГО инструмента и
    события: identity wiring'а (H.3), событие и record согласованы;
    индексация записей не смешивает инструменты."""
    composition = integration.composition
    rid_a = _rid_for_instrument(integration, he3.INST_A)
    rid_b = _rid_for_instrument(integration, he3.INST_B)
    assert rid_a != rid_b
    events_a = bar_events[he3.INST_A]
    events_b = bar_events[he3.INST_B]
    spy = _install_provision_spy(integration)

    sequence = [events_a[0], events_b[0], events_a[1], events_b[1]]
    for event in sequence:
        result = composition.run([event], mode="interleaved")
        assert result.halted is False
        record = composition.detailed_report()["event_records"][0]
        pc = record["position_context"]
        expected_rid = rid_a if event.instrument_id == he3.INST_A else rid_b
        # record привязан к своему событию/инструменту
        assert record["event_id"] == event.event_id
        assert record["runtime_instance_id"] == expected_rid
        assert pc["runtime_instance_id"] == expected_rid
        assert pc["instrument_id"] == event.instrument_id
        assert pc["execution_run_id"] == he3.EXECUTION_RUN_ID
        assert pc["event_id"] == event.event_id
        assert pc["event_sequence_number"] == event.sequence_number
        assert pc["event_stream_epoch"] == event.stream_epoch
        # конверт в outcome-канале привязан к тому же identity
        if pc["context"] is not None:
            assert pc["context"]["runtime_instance_id"] == expected_rid
            assert pc["context"]["instrument_id"] == event.instrument_id
            assert pc["context"]["execution_run_id"] == he3.EXECUTION_RUN_ID
        # identity wiring'а — РОВНО H.3-экземпляр этого события
        call = spy.calls[-1]
        assert call["identity"].runtime_instance_id == expected_rid
        assert call["identity"].instrument_id == event.instrument_id
        assert call["identity"].execution_run_id == he3.EXECUTION_RUN_ID


def test_t_f2_key_envelope_event_binding(integration, bar_events):
    """T-F2-KEY: конверт TC-1 привязан к своему событию/якорю:
    context_id детерминирован, класс B приём (verify_fresh) проходит
    на полном закреплённом якоре реального конверта, полученного В ОКНЕ
    walk'а (spy фиксирует outcome до advance события N); конверт
    передан отдельным outcome-каналом ПОЛНОСТЬЮ: record несёт
    as_jsonable() конверта, побитово равный реальному Provisioning-
    Outcome.context (никакой потери конверта, только provenance)."""
    composition = integration.composition
    rid = _rid_for_instrument(integration, he3.INST_A)
    events = bar_events[he3.INST_A]
    composition.run([events[0]], mode="interleaved")
    spy = _install_provision_spy(integration)
    composition.run([events[1]], mode="interleaved")

    record = composition.detailed_report()["event_records"][0]
    pc = record["position_context"]
    assert pc["provider_status"] == "FLAT"
    assert spy.call_count == 1

    # реальный конверт, произведённый provisioning'ом события N
    call = spy.calls[0]
    outcome = call["outcome"]
    assert outcome.provider_status == ProviderStatus.FLAT
    assert outcome.context is not None
    assert outcome.context.context_id == pc["context_id"]
    assert outcome.context.position_state_sha256 == \
        pc["position_state_sha256"]
    # ОТДЕЛЬНЫЙ outcome-канал (§6.2 SF-1): конверт передан в record
    # ПОЛНОСТЬЮ (as_jsonable), РОВНО равен реальному контексту wired-
    # исхода; BlockExecutionContext v1 не затрагивается
    envelope = pc["context"]
    assert envelope is not None
    assert envelope == dict(outcome.context.as_jsonable())
    assert envelope["position_context_version"] == POSITION_CONTEXT_V1
    assert envelope["context_id"] == pc["context_id"]
    assert envelope["position_state_sha256"] == \
        pc["position_state_sha256"]
    assert envelope["runtime_instance_id"] == rid
    assert envelope["execution_run_id"] == he3.EXECUTION_RUN_ID
    assert envelope["instrument_id"] == he3.INST_A
    assert envelope["stream_epoch"] == pc["anchor_stream_epoch"]
    assert envelope["state_version"] == pc["anchor_state_version"]
    # FLAT-конверт: секции позиции нет (позиционные поля None, I-13)
    assert envelope["has_position"] is False
    assert envelope["position_section"] is None
    # класс B приём: полный закреплённый якорь конверта
    PositionContextFactory.verify_fresh(
        outcome.context,
        expected_runtime_instance_id=rid,
        expected_execution_run_id=he3.EXECUTION_RUN_ID,
        expected_instrument_id=he3.INST_A,
        expected_stream_epoch=pc["anchor_stream_epoch"],
        expected_state_version=pc["anchor_state_version"],
        expected_state_sha256=pc["anchor_state_sha256"])
    # provenance wiring'а привязан к событию N
    provenance = outcome.provenance
    assert provenance.event_id == events[1].event_id
    assert provenance.event_sequence_number == 2
    assert provenance.event_stream_epoch == 1


def test_t_f2_noop_wiring_none(integration, sf1_config):
    """T-F2-NOOP: wiring=None — прежнее поведение композиции не
    меняется: ни одной записи position_context, полный прогон доставлен,
    ядро (отчёт/журналы/аудит) бит-в-бит совпадает с прогоном wiring'а
    (позиционная механика не затронута)."""
    composition_wired = integration.composition
    runner_wired = VirtualHistoryRunner(integration)
    report_wired = runner_wired.run()

    integration_noop = VirtualIntegrationBuilder().build(sf1_config)
    composition_noop = integration_noop.composition
    # белый ящик: РОВНО эмуляция wiring=None на реальной сборке
    # (производственный путь builder'а всегда подключает wiring; других
    # публичных путей сборки композиции без wiring не существует).
    composition_noop._position_context_wiring = None
    composition_noop._dispatch_target_resolver = None
    runner_noop = VirtualHistoryRunner(integration_noop)
    report_noop = runner_noop.run()

    assert report_wired.status == "DELIVERED"
    assert report_noop.status == "DELIVERED"
    assert EXECUTION_DISABLED is True
    assert report_wired.delivered_count == report_noop.delivered_count
    assert list(integration.sink.delivered_events) == \
        list(integration_noop.sink.delivered_events)
    # ядро детерминировано и не зависит от wiring
    assert integration.decision_engine.journal.digest() == \
        integration_noop.decision_engine.journal.digest()
    assert {layer: journal.digest()
            for layer, journal in integration.layer_journals.items()} == \
        {layer: journal.digest()
         for layer, journal in
         integration_noop.layer_journals.items()}
    assert [record.audit_sha256
            for record in integration.ledger.audit_records()] == \
        [record.audit_sha256
         for record in integration_noop.ledger.audit_records()]

    records_wired = composition_wired.detailed_report()["event_records"]
    records_noop = composition_noop.detailed_report()["event_records"]
    assert records_noop, "записи событий ожидаются"
    for record in records_noop:
        assert "position_context" not in record
    for record in records_wired:
        assert "position_context" in record
    # ядро записи (все ключи, кроме добавленного) идентично
    stripped_wired = [{key: value for key, value in record.items()
                       if key != "position_context"}
                      for record in records_wired]
    assert stripped_wired == records_noop
    assert composition_wired.detailed_report()["wm_trace"] == \
        composition_noop.detailed_report()["wm_trace"]


# --- adversarial-тесты SF-1 ------------------------------------------------------

def test_adv_double_provisioning_single_call_per_event(
        integration, bar_events):
    """Adversarial 1: попытка двойного provisioning'а одного события.
    Композиция вызывает provision РОВНО один раз за walk (никакого
    двойного provisioning'а в протоколе); прямой двойной вызов wiring'а
    с АКТУАЛЬНЫМ якорем (T-16, до advance) даёт идентичный fresh конверт
    (stateless, без кэша) — дубликат не создаёт расхождения; после
    advance тот же якорь легитимно становится stale (точное равенство)."""
    composition = integration.composition
    rid = _rid_for_instrument(integration, he3.INST_A)
    events = bar_events[he3.INST_A]
    spy = _install_provision_spy(integration)
    composition.run([events[0]], mode="interleaved")
    composition.run([events[1]], mode="interleaved")
    assert spy.call_count == 2
    # ровно один provisioning на каждое событие (никакого двойного)
    per_event = {}
    for call in spy.calls:
        per_event[call["event"].event_id] = \
            per_event.get(call["event"].event_id, 0) + 1
    assert all(count == 1 for count in per_event.values())

    # прямой двойной вызов РЕАЛЬНОГО wiring'а (T-16) с актуальным якорем:
    # после advance события 2 watermark == (1, 3); якорь события 3
    # (ещё не обработанного) == (1, 3) — оба вызова FLAT и идентичны
    identity = integration.instances[rid]
    current_state = _AnchorState(event_stream_epoch=1,
                                 state_version=3)
    event3 = bar_events[he3.INST_A][2]
    wiring = spy._wiring
    first = wiring.provision(identity=identity, state=current_state,
                             event=event3)
    second = wiring.provision(identity=identity, state=current_state,
                              event=event3)
    assert first.provider_status == ProviderStatus.FLAT
    assert second.provider_status == ProviderStatus.FLAT
    assert first.context.context_id == second.context.context_id
    assert first.provenance.position_state_sha256 == \
        second.provenance.position_state_sha256
    assert first.provenance.event_id == second.provenance.event_id
    # штатная доставка события 3 (seq 3; H.3 commit v4, advance -> (1,4));
    # тот же якорь (1, 3) после этого легитимно stale (точное равенство)
    composition.run([event3], mode="interleaved")
    replay = wiring.provision(identity=identity, state=current_state,
                              event=event3)
    assert replay.provider_status == ProviderStatus.INVALID
    assert replay.context is None


def test_adv_provision_point_after_acceptance_stale_rejected(
        integration, bar_events):
    """Adversarial 2: попытка provisioning'а до подтверждённой точки
    принятия события. (а) вызов композиции происходит ПОСЛЕ intake
    (H.3-версия уже увеличена), якорь — N-1 (S-B); (б) негативный
    контроль S-C (досье §3.1.4), исполняемый В ОКНЕ walk'а (после
    intake, до advance): живое H.3-состояние (версия N) в качестве
    якоря отвергается провайдером как stale (INVALID;
    REASON_STALE_VERSION) — «вызов с якорем принятого события»
    механически неработоспособен."""
    composition = integration.composition
    rid = _rid_for_instrument(integration, he3.INST_A)
    events = bar_events[he3.INST_A]
    spy = _install_provision_spy(integration)
    wiring = spy._wiring

    def _sc_probe(identity, state, event):
        """S-C: якорь из ЖИВОГО пост-коммитного H.3-состояния (версия N)
        в момент walk'а события N (watermark VPM ещё N-1)."""
        payload = identity.state_payload()
        return {
            "payload_version": payload["state_version"],
            "outcome": wiring.provision(
                identity=identity,
                state=_AnchorState(
                    event_stream_epoch=payload["event_stream_epoch"],
                    state_version=payload["state_version"]),
                event=event),
        }

    composition.run([events[0]], mode="interleaved")
    spy.pre_call_probe = _sc_probe
    composition.run([events[1]], mode="interleaved")

    # (а) точка вызова события 2 (calls[1]): после intake — версия H.3
    # в момент вызова равна версии коммита N и на 1 больше якоря N-1
    call = spy.calls[1]
    instance = integration.instances[rid]
    assert call["identity_state_version"] == instance.state_version
    assert call["state"].state_version == \
        call["identity_state_version"] - 1

    # (б) S-C в окне walk'а: пост-коммитная версия отвергнута stale
    probe = call["probe"]
    assert probe["payload_version"] == call["state"].state_version + 1
    sc_outcome = probe["outcome"]
    assert sc_outcome.provider_status == ProviderStatus.INVALID
    assert sc_outcome.context is None
    assert sc_outcome.reason is not None
    assert REASON_STALE_VERSION in sc_outcome.reason
    # штатный (ратифицированный) исход того же вызова — FLAT
    assert call["outcome"].provider_status == ProviderStatus.FLAT


def test_adv_tampered_envelope_refused_by_class_b(integration, bar_events):
    """Adversarial 3: подмена/изменение отчёта (конверта) между
    вызовами. Конверт frozen (мутация невозможна); приём класса B
    отвергает конверт с подменённым хешем состояния (fail-closed,
    доставка невозможна). Конверт берётся из РЕАЛЬНОГО provisioning'а
    окна walk'а (spy фиксирует outcome до advance события N)."""
    composition = integration.composition
    rid = _rid_for_instrument(integration, he3.INST_A)
    events = bar_events[he3.INST_A]
    composition.run([events[0]], mode="interleaved")
    spy = _install_provision_spy(integration)
    composition.run([events[1]], mode="interleaved")
    call = spy.calls[0]
    outcome = call["outcome"]
    context = outcome.context
    assert context is not None
    assert outcome.provider_status == ProviderStatus.FLAT

    # конверт неизменяем: подмена поля невозможна (frozen dataclass)
    with pytest.raises(FrozenInstanceError):
        context.position_state_sha256 = "0" * 64

    # приём класса B: подменённый якорь (чужой хеш состояния)
    # отвергается (fail-closed; stale/invalid — конверт не доставляется)
    with pytest.raises(PositionContextStaleError):
        PositionContextFactory.verify_fresh(
            context,
            expected_runtime_instance_id=rid,
            expected_execution_run_id=he3.EXECUTION_RUN_ID,
            expected_instrument_id=he3.INST_A,
            expected_stream_epoch=context.stream_epoch,
            expected_state_version=context.state_version,
            expected_state_sha256="f" * 64)


def test_adv_order_violation_no_provisioning(integration, bar_events):
    """Adversarial 4: нарушение порядка событий и попытка использовать
    устаревший якорь. (а) Повторная доставка уже обработанного события
    отвергается H.3 (DuplicateEvent -> H3_REJECTED); walk не исполняет
    provisioning и не пишет position_context; (б) provisioning с якорем
    на две версии позади watermark отвергается провайдером как stale
    (INVALID; REASON_STALE_VERSION); (в) якорь чужой эпохи отвергается
    перекрёстной сверкой wiring'а ДО провайдера (typed exception
    STREAM_EPOCH_MISMATCH)."""
    composition = integration.composition
    rid = _rid_for_instrument(integration, he3.INST_A)
    events = bar_events[he3.INST_A]
    composition.run([events[0]], mode="interleaved")
    composition.run([events[1]], mode="interleaved")
    spy = _install_provision_spy(integration)

    # (а) повторная доставка события 1 (нарушение порядка/дубликат):
    # audit-only delivery_failure; provisioning нет, записи нет
    result = composition.run([events[0]], mode="interleaved")
    record = composition.detailed_report()["event_records"][0]
    assert record["event_id"] == events[0].event_id
    assert "position_context" not in record
    assert spy.call_count == 0
    assert result.halted is False

    # штатное событие 3 после этого обрабатывается штатно
    composition.run([events[2]], mode="interleaved")
    assert spy.call_count == 1
    call = spy.calls[0]

    # (б) устаревший якорь: версия на две позиции позади текущей
    current = integration.instances[rid].state_payload()
    stale_state = _AnchorState(event_stream_epoch=1,
                               state_version=current["state_version"] - 2)
    outcome = spy._wiring.provision(identity=call["identity"],
                                    state=stale_state,
                                    event=call["event"])
    assert outcome.provider_status == ProviderStatus.INVALID
    assert REASON_STALE_VERSION in outcome.reason

    # (в) чужая эпоха: anchor.event_stream_epoch != event.stream_epoch —
    # перекрёстная сверка wiring'а (ДО вызова провайдера) даёт
    # типированный отказ STREAM_EPOCH_MISMATCH (две независимые
    # сверки эпохи: wiring-кроссчек и provider-stale; вторая покрыта
    # тестами exit_contracts и достигается при рассинхроне watermark,
    # недостижимом в штатном контуре без сброса)
    future_state = _AnchorState(event_stream_epoch=2,
                                state_version=current["state_version"])
    with pytest.raises(PositionContextProvisioningError) as refused_epoch:
        spy._wiring.provision(identity=call["identity"],
                              state=future_state,
                              event=call["event"])
    assert refused_epoch.value.reason == WIRING_STREAM_EPOCH_MISMATCH


def test_adv_identity_mismatch_typed_refusals(integration, bar_events):
    """Adversarial 5: несовпадение identity между wiring'ом, событием
    и runtime instance. Перекрестные сверки wiring'а (два независимых
    источника identity) дают типированные отказы ДО вызова провайдера:
    RUN_IDENTITY_MISMATCH / INSTRUMENT_MISMATCH / STREAM_EPOCH_MISMATCH."""
    composition = integration.composition
    events = bar_events[he3.INST_A]
    composition.run([events[0]], mode="interleaved")
    spy = _install_provision_spy(integration)
    composition.run([events[1]], mode="interleaved")
    assert spy.call_count == 1
    call = spy.calls[0]
    wiring = spy._wiring
    identity = call["identity"]
    event = call["event"]
    state = call["state"]

    # (а) чужой execution_run_id в событии
    foreign_run = runtime_events.RuntimeEvent.from_mapping({
        "event_id": "sf1-foreign-run-000001",
        "event_type": RuntimeEventType.BAR_CLOSED.value,
        "instrument_id": he3.INST_A,
        "event_time": events[1].event_time,
        "sequence_number": event.sequence_number,
        "payload": dict(event.payload),
        "source": _SF1_SOURCE_LABEL,
        "execution_run_id": "run_foreign_sf1",
        "stream_epoch": 1,
    })
    with pytest.raises(PositionContextProvisioningError) as refused:
        wiring.provision(identity=identity, state=state, event=foreign_run)
    assert refused.value.reason == WIRING_RUN_IDENTITY_MISMATCH

    # (б) чужой instrument_id в событии
    foreign_instrument = runtime_events.RuntimeEvent.from_mapping({
        "event_id": "sf1-foreign-inst-000001",
        "event_type": RuntimeEventType.BAR_CLOSED.value,
        "instrument_id": he3.INST_B,
        "event_time": events[1].event_time,
        "sequence_number": event.sequence_number,
        "payload": dict(event.payload),
        "source": _SF1_SOURCE_LABEL,
        "execution_run_id": he3.EXECUTION_RUN_ID,
        "stream_epoch": 1,
    })
    with pytest.raises(PositionContextProvisioningError) as refused:
        wiring.provision(identity=identity, state=state,
                         event=foreign_instrument)
    assert refused.value.reason == WIRING_INSTRUMENT_MISMATCH

    # (в) чужая эпоха состояния (event.stream_epoch != state.epoch)
    foreign_epoch = _AnchorState(
        event_stream_epoch=state.event_stream_epoch + 1,
        state_version=state.state_version)
    with pytest.raises(PositionContextProvisioningError) as refused:
        wiring.provision(identity=identity, state=foreign_epoch,
                         event=event)
    assert refused.value.reason == WIRING_STREAM_EPOCH_MISMATCH
