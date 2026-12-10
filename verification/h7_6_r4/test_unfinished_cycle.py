# verification/h7_6_r4/test_unfinished_cycle.py
# SAMSUNG V4 CORE — H7.6 — R4 — ГРУППА 18 (план §10; 0A-2.2 + 0B): ТРИ
# различаемых случая блокировки следующего цикла — (а) незавершённый
# цикл в текущем процессе → UnfinishedCycleError; (б) хвост после
# рестарта → AckStateUnprovableError; (в) pre-flight отказ валидации НЕ
# блокирует следующий цикл (флаг НЕ ставится, повторный flush легален).
# Плюс PRE-FLIGHT отказы группы 9 по каждому журналу отдельно (ТЗ §13.2).
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.

import os

import pytest

from verification.h7_6_r4.conftest import (
    advance_boundary,
    boundary_of,
    flush_delta,
    make_cycle,
    make_record,
    make_suffix,
    read_json,
    tree_snapshot,
)
from durable_persistence.flush import FlushCoordinator
from durable_persistence.flush.errors import (
    AckStateUnprovableError,
    SegmentOrderError,
    UnfinishedCycleError,
)
from durable_persistence.platform.errors import StorageIOError

pytestmark = pytest.mark.h7_6_r4


def _prepared_cycle(make_cycle, records_per_journal=3):
    """Хранилище после подтверждённого G=1 (по records_per_journal записей
    в каждом журнале)."""
    cycle = make_cycle()
    for key in ("pj", "ej", "aj"):
        cycle.journals[key].extend_records(
            make_suffix(key, 0, records_per_journal))
    first = flush_delta(cycle)
    return cycle, first


def _coordinator_with_write_fault(cycle, fail_on_call):
    """Координатор с CountedFailApi: отказ n-го write_file (fault seam
    R2; единый источник — конftest)."""
    from verification.h7_6_r4.test_fault_injection import CountedFailApi
    from verification.h7_6_r4.conftest import (
        AckStore, JournalSources, MetadataStore, SegmentStore)
    api = CountedFailApi("write_file", fail_on_call)
    cycle.sources = JournalSources(
        pj=cycle.journals["pj"], ej=cycle.journals["ej"],
        aj=cycle.journals["aj"])
    cycle.segment_store = SegmentStore(cycle.root, api=api)
    cycle.metadata_store = MetadataStore(cycle.root, api=api)
    cycle.ack_store = AckStore(cycle.root, api=api)
    cycle.coordinator = FlushCoordinator(
        cycle.root,
        segment_store=cycle.segment_store,
        metadata_store=cycle.metadata_store,
        ack_store=cycle.ack_store,
        journal_sources=cycle.sources,
    )
    return cycle


# --- (а) незавершённый цикл в текущем процессе -------------------------------

def test_case_a_unfinished_cycle_blocks_repeated_flush(make_cycle):
    """(а): отказ после начала записи → флаг; повторный flush ТОГО ЖЕ
    экземпляра → UnfinishedCycleError; флаг не сбрасывается повторами
    (никакого auto-retry); частичный хвост не удаляется."""
    cycle, first = _prepared_cycle(make_cycle)
    for key in ("pj", "ej", "aj"):
        cycle.journals[key].extend_records(make_suffix(key, 3, 2))
    # инъекция отказа в фазе 2 (EJ): PJ цикла G=2 уже записан
    cycle = _coordinator_with_write_fault(cycle, fail_on_call=2)
    with pytest.raises(StorageIOError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    assert cycle.coordinator.unfinished_cycle is True
    # PJ-сегмент цикла G=2 остался (никакого авто-удаления)
    assert os.path.exists(os.path.join(cycle.root.path, "journals",
                                       "position_journal",
                                       "segment-000002-0001.json"))
    acks = sorted(os.listdir(os.path.join(cycle.root.path, "acks")))
    assert acks == ["ack-000001.json"]
    # повторный flush (даже с исправным входом) → UnfinishedCycleError
    with pytest.raises(UnfinishedCycleError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    with pytest.raises(UnfinishedCycleError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    assert cycle.coordinator.unfinished_cycle is True


def test_case_b_restart_tail_ack_state_unprovable(make_cycle):
    """(б): после рестарта (новый экземпляр) артефакты-кандидаты G без
    ack-<G> → pre-flight §8.1 п.3 → AckStateUnprovableError ДО любых
    записей; флаг нового экземпляра НЕ установлен (0B)."""
    cycle, first = _prepared_cycle(make_cycle)
    for key in ("pj", "ej", "aj"):
        cycle.journals[key].extend_records(make_suffix(key, 3, 2))
    cycle = _coordinator_with_write_fault(cycle, fail_on_call=2)
    with pytest.raises(StorageIOError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    assert cycle.coordinator.unfinished_cycle is True
    # рестарт: НОВЫЙ экземпляр координатора поверх хранилища с хвостом
    fresh = FlushCoordinator(
        cycle.root,
        segment_store=cycle.segment_store,
        metadata_store=cycle.metadata_store,
        ack_store=cycle.ack_store,
        journal_sources=cycle.sources,
    )
    cycle.coordinator = fresh
    before = tree_snapshot(cycle.root.path)
    with pytest.raises(AckStateUnprovableError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    assert tree_snapshot(cycle.root.path) == before  # ноль эффектов
    assert fresh.unfinished_cycle is False  # pre-flight отказ: без флага


def test_case_c_preflight_refusal_does_not_block_next_cycle(make_cycle):
    """(в): pre-flight отказ валидации входа НЕ блокирует следующий цикл:
    in-process флаг НЕ ставится; немедленный повторный flush с
    исправленными входными данными ЛЕГАЛЕН и завершает цикл (0B)."""
    cycle, first = _prepared_cycle(make_cycle)
    # несмежная дельта PJ (записи 5..6 вместо 3..4)
    cycle.journals["pj"].extend_records(make_suffix("pj", 5, 2))
    cycle.journals["ej"].extend_records(make_suffix("ej", 3, 2))
    cycle.journals["aj"].extend_records(make_suffix("aj", 3, 2))
    with pytest.raises(SegmentOrderError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    assert cycle.coordinator.unfinished_cycle is False  # флаг НЕ ставится
    # исправление входных данных: корректная дельта PJ (записи 3..4)
    cycle.journals["pj"]._records.pop()
    cycle.journals["pj"]._records.pop()
    cycle.journals["pj"].extend_records(make_suffix("pj", 3, 2))
    result = flush_delta(cycle, last_confirmed=boundary_of(first))
    assert result.generation == 2  # generation не «сгорел» при отказе
    assert os.path.exists(os.path.join(cycle.root.path, "acks",
                                       "ack-000002.json"))


# --- группа 9: PRE-FLIGHT отказы по каждому журналу отдельно (ТЗ §13.2) -------

@pytest.mark.parametrize("key", ["pj", "ej", "aj"])
def test_preflight_non_adjacent_indices_any_suffix(make_cycle, key):
    """Несмежные record_index ЛЮБОГО suffix → SegmentOrderError ДО любых
    записей; ноль эффектов; флаг НЕ установлен; повторный flush легален."""
    cycle, first = _prepared_cycle(make_cycle, records_per_journal=3)
    records = [make_record(key, 3), make_record(key, 5)]  # дыра 4
    cycle.journals[key].extend_records(records)
    before = tree_snapshot(cycle.root.path)
    with pytest.raises(SegmentOrderError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    assert tree_snapshot(cycle.root.path) == before  # PJ тоже не записан
    assert cycle.coordinator.unfinished_cycle is False
    cycle.journals[key]._records.pop()
    cycle.journals[key]._records.pop()
    cycle.journals[key].extend_records(make_suffix(key, 3, 2))
    result = flush_delta(cycle, last_confirmed=boundary_of(first))
    assert result.generation == 2


@pytest.mark.parametrize("key", ["pj", "ej", "aj"])
def test_preflight_unsorted_indices_any_suffix(make_cycle, key):
    """Несортированные record_index → SegmentOrderError (не сортировать
    для маскировки ошибки; M-04)."""
    cycle, first = _prepared_cycle(make_cycle)
    records = [make_record(key, 4), make_record(key, 3), make_record(key, 5)]
    cycle.journals[key].extend_records(records)
    before = tree_snapshot(cycle.root.path)
    with pytest.raises(SegmentOrderError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    assert tree_snapshot(cycle.root.path) == before
    assert cycle.coordinator.unfinished_cycle is False


@pytest.mark.parametrize("key", ["pj", "ej", "aj"])
def test_preflight_first_boundary_violation_any_suffix(make_cycle, key):
    """Нарушение первой границы: first record_index != confirmed+1 →
    SegmentOrderError."""
    cycle, first = _prepared_cycle(make_cycle, records_per_journal=3)
    cycle.journals[key].extend_records(make_suffix(key, 4, 2))  # ждём 3
    before = tree_snapshot(cycle.root.path)
    with pytest.raises(SegmentOrderError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    assert tree_snapshot(cycle.root.path) == before
    assert cycle.coordinator.unfinished_cycle is False


@pytest.mark.parametrize("key", ["pj", "ej", "aj"])
def test_preflight_bad_record_shape_any_suffix(make_cycle, key):
    """Неправильная форма записи (нарушение 8-полевой огибающей) →
    стандартный ValueError ДО любых записей."""
    cycle, first = _prepared_cycle(make_cycle)
    record = make_record(key, 3)
    del record["processing_timestamp"]
    cycle.journals[key].extend_records([record])
    before = tree_snapshot(cycle.root.path)
    with pytest.raises(ValueError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    assert tree_snapshot(cycle.root.path) == before  # ноль эффектов
    assert cycle.coordinator.unfinished_cycle is False
    cycle.journals[key]._records.pop()
    cycle.journals[key].extend_records(make_suffix(key, 3, 1))
    result = flush_delta(cycle, last_confirmed=boundary_of(first))
    assert result.generation == 2


def test_preflight_confirmed_boundary_violation(make_cycle):
    """Нарушение границ подтверждённой цепочки: дельта вызывающего
    начинается НЕ с confirmed+1 → SegmentOrderError (несмежность от
    границы; suffix передаётся координатору напрямую — контракт
    flush())."""
    cycle, first = _prepared_cycle(make_cycle, records_per_journal=3)
    # повторная отправка записей, начинающихся с уже подтверждённого
    # индекса 2 (confirmed = 2 → ожидался первый индекс 3)
    repeat = make_suffix("ej", 2, 2)
    before = tree_snapshot(cycle.root.path)
    with pytest.raises(SegmentOrderError):
        cycle.coordinator.flush(suffix_pj=[], suffix_ej=repeat,
                                suffix_aj=[])
    assert tree_snapshot(cycle.root.path) == before
    assert cycle.coordinator.unfinished_cycle is False


def test_key_case_ej_order_error_leaves_pj_unwritten(make_cycle):
    """КЛЮЧЕВОЙ кейс 0B: PJ корректен, EJ содержит ошибку порядка, AJ
    корректен → PJ-сегмент НЕ записан (ВСЕ три suffix проверяются ДО
    первой записи); регрессия несогласованности ревизии 0A §8.2/§9."""
    cycle, first = _prepared_cycle(make_cycle)
    cycle.journals["pj"].extend_records(make_suffix("pj", 3, 2))  # корректен
    cycle.journals["ej"].extend_records(
        [make_record("ej", 4), make_record("ej", 3),  # несортировано
         make_record("ej", 5)])
    cycle.journals["aj"].extend_records(make_suffix("aj", 3, 2))  # корректен
    before = tree_snapshot(cycle.root.path)
    with pytest.raises(SegmentOrderError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    assert tree_snapshot(cycle.root.path) == before
    assert os.listdir(os.path.join(cycle.root.path, "journals",
                                   "position_journal")) == \
        ["segment-000001-0001.json"]  # только сегмент G=1
    assert cycle.coordinator.unfinished_cycle is False
    # исправление EJ → полный цикл завершается (повторный flush легален)
    cycle.journals["ej"]._records.pop()
    cycle.journals["ej"]._records.pop()
    cycle.journals["ej"]._records.pop()
    cycle.journals["ej"].extend_records(make_suffix("ej", 3, 3))
    result = flush_delta(cycle, last_confirmed=boundary_of(first))
    assert result.generation == 2
    assert result.segments["pj"][0].first_record_index == 3


def test_snapshot_isolation_mutation_of_caller_objects(make_cycle):
    """ТЗ §13.2: изменение исходного объекта ПОСЛЕ фиксации snapshot не
    влияет на цикл; артефакты отражают verbatim-snapshot момента
    pre-flight."""
    from verification.h7_6_r4.test_verify0 import TamperingVerify0

    cycle, first = _prepared_cycle(make_cycle)
    pj_records = make_suffix("pj", 3, 2)
    cycle.journals["pj"].extend_records(pj_records)
    cycle.journals["ej"].extend_records(make_suffix("ej", 3, 1))
    cycle.journals["aj"].extend_records(make_suffix("aj", 3, 1))

    def mutate_caller_objects():
        # внешняя мутация исходных объектов вызова ПОСЛЕ pre-flight
        # (фаза 5a): snapshot уже зафиксирован
        pj_records[0]["payload"]["seq"] = 999
        pj_records[0]["kind"] = "mutated-after-snapshot"

    cycle.coordinator = FlushCoordinator(
        cycle.root,
        segment_store=cycle.segment_store,
        metadata_store=cycle.metadata_store,
        ack_store=cycle.ack_store,
        journal_sources=cycle.sources,
        verify0=TamperingVerify0(cycle.root, mutate_caller_objects),
    )
    result = flush_delta(cycle, last_confirmed=boundary_of(first))
    assert result.generation == 2  # цикл завершился УСПЕШНО
    document = read_json(cycle.root.path, "journals", "position_journal",
                         "segment-000002-0001.json")
    # артефакт отражает snapshot, а не мутацию исходников
    assert document["records"][0]["payload"]["seq"] == 3
    assert document["records"][0]["kind"] != "mutated-after-snapshot"


def test_snapshot_itself_is_immutable():
    """ТЗ §13.2: попытка изменить snapshot — TypeError/AttributeError на
    любом уровне вложенности (deep-freeze)."""
    from durable_persistence.flush.journal_sources import deep_frozen_suffix
    records = make_suffix("ej", 0, 2)
    frozen = deep_frozen_suffix(records)
    with pytest.raises((TypeError, AttributeError)):
        frozen[0]["payload"]["seq"] = 1
    with pytest.raises((TypeError, AttributeError)):
        frozen[0]["kind"] = "x"
    with pytest.raises((TypeError, AttributeError)):
        frozen.append(make_record("ej", 9))


def test_preflight_failure_after_previous_success_generation_not_burned(
        make_cycle):
    """Generation НЕ увеличивается при pre-flight отказе: следующий
    легальный цикл получает ТОТ ЖЕ номер G (документ 2 §4)."""
    cycle, first = _prepared_cycle(make_cycle)
    cycle.journals["pj"].extend_records(make_suffix("pj", 3, 1))
    cycle.journals["ej"].extend_records(make_suffix("ej", 3, 1))
    cycle.journals["aj"].extend_records(make_suffix("aj", 3, 1))
    # pre-flight отказ: дельта AJ вызывающего начинается с уже
    # подтверждённого индекса 2 (confirmed = 2 → ожидался 3);
    # suffix передаётся координатору напрямую (контракт flush())
    bad_aj = [make_record("aj", 2), make_record("aj", 3)]
    with pytest.raises(SegmentOrderError):
        cycle.coordinator.flush(
            suffix_pj=make_suffix("pj", 3, 1),
            suffix_ej=make_suffix("ej", 3, 1),
            suffix_aj=bad_aj)
    assert cycle.coordinator.unfinished_cycle is False
    # повторный flush с корректными входными данными легален;
    # generation НЕ «сгорел» при отказе
    result = flush_delta(cycle, last_confirmed=boundary_of(first))
    assert result.generation == 2
    acks = sorted(os.listdir(os.path.join(cycle.root.path, "acks")))
    assert acks == ["ack-000001.json", "ack-000002.json"]
