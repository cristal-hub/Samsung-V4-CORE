# verification/h7_6_r4/test_fault_injection.py
# SAMSUNG V4 CORE — H7.6 — R4 — ГРУППЫ 16/17 (план §10; ТЗ §13.5):
# контролируемый отказ НА КАЖДОМ этапе через fault-injection seam R2;
# отсутствие ложного успеха; отсутствие ACK при любом отказе до
# завершения ACK; in-process состояние; блокировка повторного flush;
# отсутствие авто-удаления/авто-восстановления.
#
# МОДЕЛЬ ЧАСТИЧНОГО ФАЙЛА (W-β, документ 3 §3.2): CreateFileW создаёт
# файл с финальным именем ДО WriteFile, поэтому отказ write_file оставляет
# ЧАСТИЧНЫЙ файл с финальным именем — он сохраняется (R4 никогда не
# удаляет); «нет ACK» означает «нет ВАЛИДНОГО ACK цикла», а не «нет
# частичного файла».
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.

import os

import pytest

from verification.h7_6_r4.conftest import (
    FakeWindowsApi,
    boundary_of,
    flush_delta,
    make_suffix,
    read_json,
)
from durable_persistence.flush import FlushCoordinator
from durable_persistence.platform.errors import (
    StorageIOError,
    WriteOnceViolationError,
    WindowsApiError,
)
from durable_persistence.flush.errors import (
    UnfinishedCycleError,
    VerifyFailedError,
)

pytestmark = pytest.mark.h7_6_r4


class CountedFailApi(FakeWindowsApi):
    """Fault-injection seam поверх FakeWindowsApi: отказ n-го вызова
    ЗАДАННОГО WinAPI (детерминированно, без случайности; документ 3 §6:
    проверки по счётчикам/флагам)."""

    def __init__(self, target_api, fail_on_call, code=19):
        super().__init__()
        self._target = target_api
        self._fail_on_call = fail_on_call
        self._code = code
        self._count = {}

    def _maybe_fail(self, api_name):
        if api_name != self._target:
            return
        self._count[api_name] = self._count.get(api_name, 0) + 1
        if self._count[api_name] == self._fail_on_call:
            raise WindowsApiError(api_name, self._code, "injected")

    def create_file_w(self, path, *, desired_access, share_mode,
                      creation_disposition, flags_and_attributes):
        self._maybe_fail("create_file_w")
        return super().create_file_w(
            path, desired_access=desired_access, share_mode=share_mode,
            creation_disposition=creation_disposition,
            flags_and_attributes=flags_and_attributes)

    def write_file(self, handle, payload):
        self._maybe_fail("write_file")
        return super().write_file(handle, payload)

    def flush_file_buffers(self, handle):
        self._maybe_fail("flush_file_buffers")
        return super().flush_file_buffers(handle)

    def close_handle(self, handle):
        self._maybe_fail("close_handle")
        return super().close_handle(handle)


class FailingVerify0:
    """Fault-injection double VERIFY-0: отказ на входе (имитация отказа
    перечитывания/пересчёта; §8.6 п.7 — ЛЮБОЙ отказ → VerifyFailedError)."""

    def __init__(self, error=None):
        self._error = error or VerifyFailedError("injected VERIFY-0 fault")
        self.calls = 0

    def verify(self, **kwargs):
        self.calls += 1
        raise self._error


# Порядок durable_write_once вызовов цикла G=2 с тремя непустыми suffix:
# 1 write_file — PJ, 2 — EJ, 3 — AJ, 4 — metadata, 5 — ACK.
PHASE_BY_WRITE_CALL = {
    "pj_write": 1,
    "ej_write": 2,
    "aj_write": 3,
    "metadata_write": 4,
    "ack_write": 5,
}
PHASE_ORDER = ["pj_write", "ej_write", "aj_write", "metadata_write",
               "ack_write"]


def _cycle_with_fault(make_cycle, phase):
    """Хранилище после подтверждённого G=1 (по 2 записи, ack-000001) +
    незаписанный материал G=2 (записи 2..3); координатор с
    CountedFailApi, отказывающим на записи заданной фазы G=2.
    Возврат (cycle, confirmed_boundary_G1)."""
    cycle = make_cycle()
    for key in ("pj", "ej", "aj"):
        cycle.journals[key].extend_records(make_suffix(key, 0, 2))
    first = flush_delta(cycle)
    confirmed = boundary_of(first)
    assert confirmed == {"pj": 1, "ej": 1, "aj": 1}
    for key in ("pj", "ej", "aj"):
        cycle.journals[key].extend_records(make_suffix(key, 2, 2))
    api = CountedFailApi("write_file", PHASE_BY_WRITE_CALL[phase])
    from verification.h7_6_r4.conftest import (
        JournalSources, MetadataStore, SegmentStore, AckStore)
    cycle.api = api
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
    return cycle, confirmed


def _segment_file_count(cycle):
    """Число файлов (включая частичные) в трёх журнальных каталогах."""
    total = 0
    for directory in ("position_journal", "execution_journal",
                      "audit_journal"):
        total += len(os.listdir(os.path.join(cycle.root.path, "journals",
                                             directory)))
    return total


@pytest.mark.parametrize("phase", PHASE_ORDER)
def test_write_fault_at_each_phase_fail_closed(make_cycle, phase):
    """ГРУППА 16: отказ каждой фазы записи через seam R2 → fail-closed:
    StorageIOError; ACK цикла не подтверждается; правильное in-process
    состояние; повторный flush → UnfinishedCycleError; НИКАКОГО
    автоматического удаления частичных артефактов (W-β) и никакого
    auto-retry."""
    cycle, confirmed = _cycle_with_fault(make_cycle, phase)
    with pytest.raises(StorageIOError):
        flush_delta(cycle, last_confirmed=confirmed)
    # отказ ПОСЛЕ начала записи → in-process флаг установлен (0B:
    # отличие от pre-flight отказов группы 9)
    assert cycle.coordinator.unfinished_cycle is True
    # ГРУППА 17: подтверждённого ACK цикла G=2 НЕТ (ack-000001 — от
    # успешно завершённого G=1); при отказе ack-записи — частичный файл
    # с финальным именем, НЕ валидный ACK
    acks = sorted(os.listdir(os.path.join(cycle.root.path, "acks")))
    assert "ack-000002.json" not in acks or \
        os.path.getsize(os.path.join(cycle.root.path, "acks",
                                     "ack-000002.json")) == 0
    # частичные/успешные артефакты НЕ удаляются автоматически (W-β):
    # сегментные файлы — по числу ДОШЕДШИХ до записи фаз (create предшествует
    # write: отказ write_file оставляет частичный файл с финальным именем)
    index = PHASE_ORDER.index(phase)
    # G=1 записал 3 полных сегмента; цикл G=2 дошёл до (index+1)-й записи
    # (create предшествует write → частичный файл с финальным именем)
    assert _segment_file_count(cycle) == 3 + min(index + 1, 3)
    if index >= 3:
        assert os.path.exists(os.path.join(cycle.root.path, "metadata",
                                           "metadata-000002.json"))
    # повторный flush поверх незавершённого цикла → UnfinishedCycleError
    with pytest.raises(UnfinishedCycleError):
        flush_delta(cycle, last_confirmed=confirmed)


def test_ack_write_violation_write_once(make_cycle):
    """Отказ фазы 5b: имя ack-000002 занято (внешнее вмешательство) →
    WriteOnceViolationError из R2 (ERROR_FILE_EXISTS, без ретрая);
    валидный ACK не появляется; флаг установлен; чужой файл не
    перезаписан."""
    cycle = make_cycle()
    for key in ("pj", "ej", "aj"):
        cycle.journals[key].extend_records(make_suffix(key, 0, 2))
    first = flush_delta(cycle)  # G=1 завершён: ack-000001 подтверждён
    confirmed = boundary_of(first)
    for key in ("pj", "ej", "aj"):
        cycle.journals[key].extend_records(make_suffix(key, 2, 2))
    # отказ CreateFileW(ERROR_FILE_EXISTS=80) на ack-записи — write-once
    # контракт R2 (проигранная гонка создателей; без ретрая)
    api = CountedFailApi("create_file_w", 5, code=80)
    from verification.h7_6_r4.conftest import (
        AckStore, JournalSources, MetadataStore, SegmentStore)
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
    with pytest.raises(WriteOnceViolationError):
        flush_delta(cycle, last_confirmed=confirmed)
    assert cycle.coordinator.unfinished_cycle is True
    acks = sorted(os.listdir(os.path.join(cycle.root.path, "acks")))
    assert acks == ["ack-000001.json"]  # валидный ACK G=2 не появился
    with pytest.raises(UnfinishedCycleError):
        flush_delta(cycle, last_confirmed=confirmed)


def test_verify0_read_io_fault_storage_io_error(make_cycle):
    """ГРУППА 16 (план §9, строка StorageIOError): IO-отказ чтения
    VERIFY-0 → StorageIOError (чтения VERIFY-0 при IO-отказе); ACK не
    записывается; цикл незавершён; повторный flush блокирован;
    артефакты фаз 1–4 сохраняются как доказательство."""
    cycle, confirmed = _cycle_with_fault(make_cycle, "ack_write")
    cycle.coordinator = FlushCoordinator(
        cycle.root,
        segment_store=cycle.segment_store,
        metadata_store=cycle.metadata_store,
        ack_store=cycle.ack_store,
        journal_sources=cycle.sources,
        verify0=FailingVerify0(StorageIOError("read fault injected",
                                              target="verify0")),
    )
    with pytest.raises(StorageIOError):
        flush_delta(cycle, last_confirmed=confirmed)
    assert cycle.coordinator.unfinished_cycle is True
    acks = sorted(os.listdir(os.path.join(cycle.root.path, "acks")))
    assert acks == ["ack-000001.json"]  # только подтверждённый G=1
    assert os.path.exists(os.path.join(cycle.root.path, "metadata",
                                       "metadata-000002.json"))
    with pytest.raises(UnfinishedCycleError):
        flush_delta(cycle, last_confirmed=confirmed)


def test_verify0_verify_fault_verify_failed_error(make_cycle):
    """ГРУППА 16: содержательный отказ VERIFY-0 (двой поднимает
    VerifyFailedError) → ACK не записывается; цикл незавершён."""
    cycle, confirmed = _cycle_with_fault(make_cycle, "ack_write")
    cycle.coordinator = FlushCoordinator(
        cycle.root,
        segment_store=cycle.segment_store,
        metadata_store=cycle.metadata_store,
        ack_store=cycle.ack_store,
        journal_sources=cycle.sources,
        verify0=FailingVerify0(),
    )
    with pytest.raises(VerifyFailedError):
        flush_delta(cycle, last_confirmed=confirmed)
    assert cycle.coordinator.unfinished_cycle is True
    acks = sorted(os.listdir(os.path.join(cycle.root.path, "acks")))
    assert acks == ["ack-000001.json"]
    with pytest.raises(UnfinishedCycleError):
        flush_delta(cycle, last_confirmed=confirmed)


def test_verify0_digest_fault_no_ack(make_cycle):
    """ГРУППА 16: отказ VERIFY-0 на пересчёте digest — инъекция порчи
    записи сегмента EJ поколения G=2 на диске до 5a → VerifyFailedError;
    валидный ACK отсутствует; флаг установлен."""
    cycle = make_cycle()
    from verification.h7_6_r4.test_verify0 import TamperingVerify0
    from durable_persistence.flush.serialization import canonical_bytes
    import json as _json

    for key in ("pj", "ej", "aj"):
        cycle.journals[key].extend_records(make_suffix(key, 0, 2))
    first = flush_delta(cycle)
    confirmed = boundary_of(first)
    for key in ("pj", "ej", "aj"):
        cycle.journals[key].extend_records(make_suffix(key, 2, 2))

    def tamper():
        path = os.path.join(cycle.root.path, "journals",
                            "execution_journal",
                            "segment-000002-0001.json")
        document = _json.loads(open(path, "rb").read().decode("utf-8"))
        document["records"][0]["payload"] = {
            "seq": 2, "journal": "ej", "tampered": True}
        with open(path, "wb") as handle:
            handle.write(canonical_bytes(document))

    cycle.coordinator = FlushCoordinator(
        cycle.root,
        segment_store=cycle.segment_store,
        metadata_store=cycle.metadata_store,
        ack_store=cycle.ack_store,
        journal_sources=cycle.sources,
        verify0=TamperingVerify0(cycle.root, tamper),
    )
    with pytest.raises(VerifyFailedError):
        flush_delta(cycle, last_confirmed=confirmed)
    acks = sorted(os.listdir(os.path.join(cycle.root.path, "acks")))
    assert acks == ["ack-000001.json"]
    assert cycle.coordinator.unfinished_cycle is True


def test_no_false_success_signal_on_any_fault(make_cycle):
    """ГРУППА 17: ни при одном отказе до успешного 5b не возвращается
    FlushResult и не создаётся ВАЛИДНЫЙ ACK цикла; список отказов — все
    точки ТЗ §13.5."""
    for phase in PHASE_ORDER:
        cycle, confirmed = _cycle_with_fault(make_cycle, phase)
        with pytest.raises(Exception):
            result = flush_delta(cycle, last_confirmed=confirmed)
            pytest.fail(f"false success at {phase}: {result}")
        assert cycle.coordinator.unfinished_cycle is True
        ack_path = os.path.join(cycle.root.path, "acks", "ack-000002.json")
        if os.path.exists(ack_path):  # только частичный файл W-β
            assert os.path.getsize(ack_path) == 0  # НЕ валидный ACK


def test_after_owner_recovery_new_instance_completes_cycle(
        make_cycle):
    """После ВЛАДЕЛЬЧЕСКОГО усечения хвоста (тестовый аналог TRUNC-1;
    владелец удаляет частичные артефакты — R4 НИКОГДА) НОВЫЙ экземпляр
    координатора завершает цикл с переиспользованием позиции цепочки;
    R4 сам не восстанавливает."""
    cycle, confirmed = _cycle_with_fault(make_cycle, "aj_write")
    with pytest.raises(StorageIOError):
        flush_delta(cycle, last_confirmed=confirmed)
    assert cycle.coordinator.unfinished_cycle is True
    # хвост G=2: PJ+EJ сегменты (полные) + частичный AJ (файл создан,
    # запись не удалась — W-β)
    assert os.path.getsize(os.path.join(cycle.root.path, "journals",
                                        "audit_journal",
                                        "segment-000002-0001.json")) == 0
    # владелец усекает хвост G=2 (R4 не делает этого НИКОГДА)
    for directory in ("position_journal", "execution_journal",
                      "audit_journal"):
        os.remove(os.path.join(cycle.root.path, "journals", directory,
                               "segment-000002-0001.json"))
    fresh = FlushCoordinator(
        cycle.root,
        segment_store=cycle.segment_store,
        metadata_store=cycle.metadata_store,
        ack_store=cycle.ack_store,
        journal_sources=cycle.sources,
    )
    cycle.coordinator = fresh
    result = flush_delta(cycle, last_confirmed=confirmed)
    assert result.generation == 2  # позиция цепочки переиспользована
    assert sorted(os.listdir(os.path.join(cycle.root.path, "acks"))) == \
        ["ack-000001.json", "ack-000002.json"]
