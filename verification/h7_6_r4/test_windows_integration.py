# verification/h7_6_r4/test_windows_integration.py
# SAMSUNG V4 CORE — H7.6 — R4 — ГРУППА 24 (план §10; RAT-5; прецедент
# R2/R3): РЕАЛЬНЫЕ kernel32-интеграции, маркер windows_integration,
# REAL_WINDOWS_ONLY — SKIP вне Windows с явной причиной. Linux-прогон НЕ
# заменяет Windows-приёмку (честный NOT RUN; ТЗ §15).
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.

import os

import pytest

# РЕАЛЬНЫЙ Windows API: исполняется ТОЛЬКО на Windows (os.name == 'nt');
# на других хостах — SKIP с явной причиной REAL_WINDOWS_ONLY.
pytestmark = [
    pytest.mark.h7_6_r4,
    pytest.mark.windows_integration,
    pytest.mark.skipif(
        os.name != "nt",
        reason="REAL_WINDOWS_ONLY: реальные вызовы kernel32 исполняются "
               "только на Windows (ТЗ R4 §15; mock не заменяет реальную "
               "интеграцию)"),
]


@pytest.fixture()
def real_root(tmp_path):
    """Реальный NTFS-корень на Windows: явный диск + явный корень
    (контракт StorageRoot); tmp_path Windows — настоящий абсолютный
    путь."""
    from durable_persistence.storage.initialize import (
        INITIALIZE_NEW, init_storage)
    directory = str(tmp_path / "r4-windows-storage")
    return init_storage(directory, mode=INITIALIZE_NEW)


def _write_and_flush(root, tmp_path):
    from durable_persistence.flush import (
        AckStore, FlushCoordinator, JournalSources, MetadataStore,
        SegmentStore, Verify0)
    from verification.h7_6_r4.conftest import SimpleJournal, make_suffix

    journals = {key: SimpleJournal(key) for key in ("pj", "ej", "aj")}
    for key in ("pj", "ej", "aj"):
        journals[key].extend_records(make_suffix(key, 0, 2))
    sources = JournalSources(pj=journals["pj"], ej=journals["ej"],
                             aj=journals["aj"])
    coordinator = FlushCoordinator(
        root,
        segment_store=SegmentStore(root),
        metadata_store=MetadataStore(root),
        ack_store=AckStore(root),
        journal_sources=sources,
        verify0=Verify0(root),
    )
    return coordinator.flush(
        suffix_pj=sources.suffix_after("pj", last_confirmed_index=-1),
        suffix_ej=sources.suffix_after("ej", last_confirmed_index=-1),
        suffix_aj=sources.suffix_after("aj", last_confirmed_index=-1),
    )


def test_real_windows_full_cycle(real_root, tmp_path):
    """Реальный полный цикл через настоящий kernel32
    (CreateFileW(CREATE_NEW) → WriteFile → FlushFileBuffers →
    CloseHandle); ACK записан последним."""
    result = _write_and_flush(real_root, tmp_path)
    assert result.generation == 1
    assert os.path.isfile(os.path.join(real_root.path, "acks",
                                       "ack-000001.json"))
    assert os.path.isfile(os.path.join(real_root.path, "metadata",
                                       "metadata-000001.json"))


def test_real_windows_write_once_violation(real_root):
    """Реальный write-once: повторная запись имени →
    WriteOnceViolationError (ERROR_FILE_EXISTS от kernel32)."""
    from durable_persistence.platform.errors import WriteOnceViolationError
    from durable_persistence.flush import SegmentStore
    from verification.h7_6_r4.conftest import make_suffix
    store = SegmentStore(real_root)
    records = make_suffix("pj", 0, 1)
    store.write_segment("pj", generation=1, records=list(records))
    with pytest.raises(WriteOnceViolationError):
        store.write_segment("pj", generation=1, records=list(records))


def test_real_windows_two_generations_chain(real_root):
    """Реальная цепочка двух поколений: prev-хеши разрешаются по
    фактическим файлам на NTFS."""
    from durable_persistence.flush import (
        AckStore, FlushCoordinator, JournalSources, MetadataStore,
        SegmentStore, Verify0)
    from verification.h7_6_r4.conftest import (
        SimpleJournal, boundary_of, flush_delta, make_suffix)

    journals = {key: SimpleJournal(key) for key in ("pj", "ej", "aj")}
    sources = JournalSources(pj=journals["pj"], ej=journals["ej"],
                             aj=journals["aj"])
    coordinator = FlushCoordinator(
        real_root,
        segment_store=SegmentStore(real_root),
        metadata_store=MetadataStore(real_root),
        ack_store=AckStore(real_root),
        journal_sources=sources,
        verify0=Verify0(real_root),
    )
    class Cycle:
        pass
    cycle = Cycle()
    cycle.root = real_root
    cycle.journals = journals
    cycle.sources = sources
    cycle.coordinator = coordinator
    journals["pj"].extend_records(make_suffix("pj", 0, 2))
    first = flush_delta(cycle)
    journals["pj"].extend_records(make_suffix("pj", 2, 2))
    second = flush_delta(cycle, last_confirmed=boundary_of(first))
    assert second.generation == 2
    assert second.segments["pj"][0].prev_segment_digest == \
        first.segments["pj"][0].segment_digest
