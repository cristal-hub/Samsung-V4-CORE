# verification/h7_6_r4/test_ack_store.py
# SAMSUNG V4 CORE — H7.6 — R4 — AckStore: read_head (OD-NEW-1), схема ACK
# документа 2 §3, тождество ack_index == flush_generation, prev_ack_sha256,
# UnknownArtifactError/ChainGapError/ChainCorruptionError (группы 3/12).
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.

import os

import pytest

from verification.h7_6_r4.conftest import read_json
from durable_persistence.flush import AckStore, BoundaryHead
from durable_persistence.flush.ack_store import ACK_FIELDS
from durable_persistence.flush.boundaries import (
    zero_ack_boundary_entry,
)
from durable_persistence.flush.errors import (
    ChainCorruptionError,
    ChainGapError,
    UnknownArtifactError,
)
from durable_persistence.platform.errors import WriteOnceViolationError
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical import (
    canonical_sha256,
)

pytestmark = pytest.mark.h7_6_r4

DIGEST = "a" * 64


def _boundary(all_zero=True):
    if all_zero:
        return {key: dict(zero_ack_boundary_entry())
                for key in ("pj", "ej", "aj")}
    return {
        "pj": {"last_record_index": 5,
               "last_segment_name": "segment-000001-0001.json",
               "last_segment_digest": DIGEST},
        "ej": {"last_record_index": 7,
               "last_segment_name": "segment-000001-0001.json",
               "last_segment_digest": DIGEST},
        "aj": {"last_record_index": -1,
               "last_segment_name": None,
               "last_segment_digest": None},
    }


def test_read_head_empty_chain(make_cycle):
    cycle = make_cycle()
    head = cycle.ack_store.read_head()
    assert isinstance(head, BoundaryHead)
    assert head.last_ack_index == 0
    assert head.ack_name is None
    assert head.ack_content_sha256 is None


def test_commit_ack_schema_exact_fields_and_identity(make_cycle):
    """Схема ACK v1: ровно 6 полей; witness_content_sha256 ОТСУТСТВУЕТ
    структурно (B-1/B-3); ack_index == flush_generation == G; собственный
    хеш в документе отсутствует (без самоссылки)."""
    cycle = make_cycle()
    document = cycle.ack_store.commit_ack(
        1, metadata_content_sha256=DIGEST, confirmed_boundary=_boundary())
    assert tuple(sorted(document)) == tuple(sorted(ACK_FIELDS))
    assert document["ack_schema_version"] == 1
    assert document["ack_index"] == 1
    assert document["flush_generation"] == 1
    assert document["prev_ack_sha256"] is None  # G=1 → null
    assert "witness_content_sha256" not in document
    assert "content_sha256" not in document  # без самоссылки
    stored = read_json(cycle.root.path, "acks", "ack-000001.json")
    assert stored == document


def test_commit_ack_g1_prev_null_and_boundary_zero_form(make_cycle):
    cycle = make_cycle()
    cycle.ack_store.commit_ack(
        1, metadata_content_sha256=DIGEST, confirmed_boundary=_boundary())
    stored = read_json(cycle.root.path, "acks", "ack-000001.json")
    assert stored["confirmed_boundary"]["aj"] == \
        {"last_record_index": -1, "last_segment_name": None,
         "last_segment_digest": None}


def test_commit_ack_prev_hash_binds_actual_previous_file(make_cycle):
    """ГРУППА 12: prev_ack_sha256 == ack_content_sha256(G-1); G=1 →
    null; разрешение по фактическому файлу."""
    cycle = make_cycle()
    first = cycle.ack_store.commit_ack(
        1, metadata_content_sha256=DIGEST, confirmed_boundary=_boundary())
    second = cycle.ack_store.commit_ack(
        2, metadata_content_sha256=DIGEST, confirmed_boundary=_boundary())
    assert second["prev_ack_sha256"] == canonical_sha256(first)
    head = cycle.ack_store.read_head()
    assert head.last_ack_index == 2
    assert head.ack_name == "ack-000002.json"
    assert head.ack_content_sha256 == canonical_sha256(second)


def test_missing_previous_ack_at_g_greater_one_chain_corruption(make_cycle):
    """ГРУППА 14: отсутствующий предыдущий ACK при G>1 →
    ChainCorruptionError."""
    cycle = make_cycle()
    with pytest.raises(ChainCorruptionError):
        cycle.ack_store.commit_ack(
            2, metadata_content_sha256=DIGEST,
            confirmed_boundary=_boundary())


def test_read_head_unknown_artifact_in_acks(make_cycle):
    """Имя в acks/ вне шаблона ack-<G:06d>.json → UnknownArtifactError
    (H76-B-28N); witness-подобное имя — тоже; никакого авто-удаления."""
    cycle = make_cycle()
    cycle.ack_store.commit_ack(
        1, metadata_content_sha256=DIGEST, confirmed_boundary=_boundary())
    acks_dir = os.path.join(cycle.root.path, "acks")
    foreign = os.path.join(acks_dir, "witness-000001.json")
    with open(foreign, "wb") as handle:
        handle.write(b'{"x":1}\n')
    with pytest.raises(UnknownArtifactError):
        cycle.ack_store.read_head()
    assert os.path.exists(foreign)  # ничего не удалено автоматически


def test_read_head_non_file_entry_unknown_artifact(make_cycle):
    cycle = make_cycle()
    acks_dir = os.path.join(cycle.root.path, "acks")
    os.makedirs(os.path.join(acks_dir, "ack-000002.json"), exist_ok=True)
    with pytest.raises(UnknownArtifactError):
        cycle.ack_store.read_head()


def test_read_head_gap_visible_at_head_level(make_cycle):
    """Разрыв серии, видимый на уровне головы: ack-000002 существует,
    ack-000001 отсутствует → ChainGapError (полная непрерывность —
    гейт N2, R5).

    Байты головы — ТОЧНО канонические (CORRECTION R4-A §3: строгий
    парсер принимает только H2 canonical bytes; порядок ключей
    ack_index < ack_schema_version < flush_generation — sort_keys H2).
    Разрыв серии проверяется read_head ПО ИМЕНАМ до schema-проверки
    содержимого головы."""
    cycle = make_cycle()
    acks_dir = os.path.join(cycle.root.path, "acks")
    with open(os.path.join(acks_dir, "ack-000002.json"), "wb") as handle:
        handle.write(b'{"ack_index":2,"ack_schema_version":1,'
                     b'"flush_generation":2}\n')
    with pytest.raises(ChainGapError):
        cycle.ack_store.read_head()


def test_read_head_corrupt_head_chain_corruption(make_cycle):
    cycle = make_cycle()
    acks_dir = os.path.join(cycle.root.path, "acks")
    with open(os.path.join(acks_dir, "ack-000001.json"), "wb") as handle:
        handle.write(b'{"ack_index":1,"ack_index":1}\n')  # дубликат ключа
    with pytest.raises(ChainCorruptionError):
        cycle.ack_store.read_head()


def test_commit_ack_boundary_validation_value_error(make_cycle):
    cycle = make_cycle()
    bad = _boundary()
    bad["pj"]["last_record_index"] = "5"
    with pytest.raises(ValueError):
        cycle.ack_store.commit_ack(
            1, metadata_content_sha256=DIGEST, confirmed_boundary=bad)
    with pytest.raises(ValueError):
        cycle.ack_store.commit_ack(
            1, metadata_content_sha256="not-a-hash",
            confirmed_boundary=_boundary())
    with pytest.raises(ValueError):
        cycle.ack_store.commit_ack(
            1, metadata_content_sha256=DIGEST,
            confirmed_boundary={"pj": _boundary()["pj"]})


def test_commit_ack_write_once(make_cycle):
    cycle = make_cycle()
    cycle.ack_store.commit_ack(
        1, metadata_content_sha256=DIGEST, confirmed_boundary=_boundary())
    before = open(os.path.join(cycle.root.path, "acks",
                               "ack-000001.json"), "rb").read()
    with pytest.raises(WriteOnceViolationError):
        cycle.ack_store.commit_ack(
            1, metadata_content_sha256=DIGEST,
            confirmed_boundary=_boundary())
    after = open(os.path.join(cycle.root.path, "acks",
                              "ack-000001.json"), "rb").read()
    assert before == after


def test_commit_ack_deterministic_bytes(make_cycle):
    """ГРУППА 5 (0A-2.1): идентичные условия → идентичные канонические
    байты ACK."""
    from durable_persistence.flush.serialization import canonical_bytes
    raws = []
    for _ in range(2):
        cycle = make_cycle()
        cycle.ack_store.commit_ack(
            1, metadata_content_sha256=DIGEST,
            confirmed_boundary=_boundary())
        raws.append(open(os.path.join(cycle.root.path, "acks",
                                      "ack-000001.json"), "rb").read())
    assert raws[0] == raws[1]
