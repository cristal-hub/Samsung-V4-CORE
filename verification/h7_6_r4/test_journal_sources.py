# verification/h7_6_r4/test_journal_sources.py
# SAMSUNG V4 CORE — H7.6 — R4 — JournalSources: read-only адаптеры,
# verbatim-порядок, дельта suffix (план §4.2; документ 4 §3; 0B §8.1 п.5).
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.

import pytest

from verification.h7_6_r4.conftest import make_record, make_suffix
from durable_persistence.flush.journal_sources import (
    RECORD_ENVELOPE_FIELDS,
    JournalSources,
    validate_record_envelope,
)

pytestmark = pytest.mark.h7_6_r4


def _sources_with(pj=(), ej=(), aj=()):
    journals = {}
    for key, records in (("pj", pj), ("ej", ej), ("aj", aj)):
        journal = type("J", (), {})()
        journal._records = list(records)
        journal.all_records = lambda records=tuple(records): records
        journals[key] = journal
    return JournalSources(pj=journals["pj"], ej=journals["ej"],
                          aj=journals["aj"])


def test_all_records_returns_verbatim_original_order():
    records = make_suffix("ej", 0, 5, kind_prefix="kind")
    sources = _sources_with(ej=records)
    out = sources.all_records("ej")
    assert [r["record_index"] for r in out] == [0, 1, 2, 3, 4]
    assert [r["kind"] for r in out] == \
        [f"kind-{i:04d}" for i in range(5)]
    # 8-полевая огибающая сохранена полностью (verbatim)
    assert set(out[0]) == set(RECORD_ENVELOPE_FIELDS)


def test_all_records_rejects_unknown_journal_key():
    sources = _sources_with()
    with pytest.raises(ValueError):
        sources.all_records("xx")


def test_suffix_after_returns_delta_in_original_order():
    records = make_suffix("pj", 0, 10)
    sources = _sources_with(pj=records)
    delta = sources.suffix_after("pj", last_confirmed_index=3)
    assert [r["record_index"] for r in delta] == [4, 5, 6, 7, 8, 9]


def test_suffix_after_boundary_minus_one_returns_from_zero():
    records = make_suffix("aj", 0, 3)
    sources = _sources_with(aj=records)
    delta = sources.suffix_after("aj", last_confirmed_index=-1)
    assert [r["record_index"] for r in delta] == [0, 1, 2]


def test_suffix_after_empty_delta_is_empty_not_sorted_or_filtered():
    records = make_suffix("ej", 0, 4)
    sources = _sources_with(ej=records)
    assert sources.suffix_after("ej", last_confirmed_index=3) == ()


def test_all_records_is_independent_copy_mutating_source_afterwards():
    records = [dict(make_record("pj", 0))]
    sources = _sources_with(pj=records)
    out = sources.all_records("pj")
    records[0]["payload"]["seq"] = 999  # мутация исходника
    assert out[0]["payload"]["seq"] == 0  # verbatim-копия не изменилась


def test_validate_record_envelope_accepts_full_eight_field_form():
    record = make_record("ej", 0)
    validate_record_envelope(record)  # не должно поднимать


@pytest.mark.parametrize("mutation", [
    {"drop": "processing_timestamp"},
    {"drop": "record_sha256"},
    {"extra": "storage_created_at_utc"},
    {"extra": "witness_content_sha256"},
    {"set": ("record_index", "0")},
    {"set": ("record_index", True)},
    {"set": ("kind", 7)},
    {"set": ("record_sha256", "deadbeef")},
])
def test_validate_record_envelope_rejects_contract_violations(mutation):
    record = dict(make_record("ej", 0))
    if "drop" in mutation:
        record.pop(mutation["drop"])
    elif "extra" in mutation:
        record[mutation["extra"]] = "x"
    else:
        record[mutation["set"][0]] = mutation["set"][1]
    with pytest.raises(ValueError):
        validate_record_envelope(record)


def test_validate_record_envelope_rejects_non_json_payload():
    record = dict(make_record("ej", 0))
    record["payload"] = {"bad": {1, 2}}
    with pytest.raises(ValueError):
        validate_record_envelope(record)


def test_deep_frozen_suffix_is_immutable(snapshot_check=None):
    from durable_persistence.flush.journal_sources import deep_frozen_suffix
    records = make_suffix("ej", 0, 3)
    frozen = deep_frozen_suffix(records)
    with pytest.raises((TypeError, AttributeError)):
        frozen[0]["payload"]["seq"] = 42  # вложенная мутация запрещена
    with pytest.raises((TypeError, AttributeError)):
        frozen[0]["kind"] = "changed"
