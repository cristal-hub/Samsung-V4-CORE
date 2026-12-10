# verification/h7_6_r4/test_verify0.py
# SAMSUNG V4 CORE — H7.6 — R4 — ГРУППА 15 (план §10; ТЗ §13.4): VERIFY-0
# подмена КАЖДОГО артефакта фаз 1–4 перед 5a → VerifyFailedError, ACK
# отсутствует; отсутствующий артефакт цепочки → ConfirmedArtifactMissingError.
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.

import json
import os

import pytest

from verification.h7_6_r4.conftest import (
    boundary_of,
    flush_delta,
    make_cycle,
    make_suffix,
    read_json,
    tree_snapshot,
)
from durable_persistence.flush import Verify0
from durable_persistence.flush.boundaries import resolve_confirmed_state
from durable_persistence.flush.errors import (
    ConfirmedArtifactMissingError,
    UnfinishedCycleError,
    VerifyFailedError,
)
from durable_persistence.flush.serialization import canonical_bytes
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical import (
    canonical_sha256,
)

pytestmark = pytest.mark.h7_6_r4


class TamperingVerify0:
    """Fault-injection double VERIFY-0 (план §4.2: параметр verify0
    координатора — «инъекция порчи перед 5a»): выполняет подмену файла
    на диске, затем запускает НОРМАТИВНЫЙ VERIFY-0 поверх испорченных
    байтов."""

    def __init__(self, root, tamper_fn):
        self._real = Verify0(root)
        self._tamper = tamper_fn
        self.calls = 0

    def verify(self, **kwargs):
        self.calls += 1
        self._tamper()
        self._real.verify(**kwargs)


SEGMENT_PATH = {
    "pj": ("journals", "position_journal", "segment-000002-0001.json"),
    "ej": ("journals", "execution_journal", "segment-000002-0001.json"),
    "aj": ("journals", "audit_journal", "segment-000002-0001.json"),
}


def _rewrite_document(root_path, *parts, transform):
    """Тестовая подмена артефакта (внешнее вмешательство; канонические
    байты сохраняются)."""
    path = os.path.join(root_path, *parts)
    document = json.loads(open(path, "rb").read().decode("utf-8"))
    transform(document)
    with open(path, "wb") as handle:
        handle.write(canonical_bytes(document))


@pytest.fixture()
def two_generation_cycle(make_cycle):
    """Хранилище с подтверждённым G=1 (pj+ej+aj) и материалом для G=2
    (дельты во всех трёх журналах)."""
    cycle = make_cycle()
    for key in ("pj", "ej", "aj"):
        cycle.journals[key].extend_records(make_suffix(key, 0, 2))
    first = flush_delta(cycle)
    for key in ("pj", "ej", "aj"):
        cycle.journals[key].extend_records(make_suffix(key, 2, 2))
    return cycle, first


def _coordinator_with_tampering_verify0(cycle, tamper):
    return cycle.coordinator.__class__(
        cycle.root,
        segment_store=cycle.segment_store,
        metadata_store=cycle.metadata_store,
        ack_store=cycle.ack_store,
        journal_sources=cycle.sources,
        verify0=TamperingVerify0(cycle.root, tamper),
    )


def _assert_no_ack_and_blocked(cycle, first, generation=2):
    """ACK отсутствует; повторный flush блокирован
    (UnfinishedCycleError); подмена не исправляется и не удаляется."""
    acks = os.listdir(os.path.join(cycle.root.path, "acks"))
    assert f"ack-{generation:06d}.json" not in acks
    assert cycle.coordinator.unfinished_cycle is True
    with pytest.raises(UnfinishedCycleError):
        flush_delta(cycle, last_confirmed=boundary_of(first))


@pytest.mark.parametrize("key", ["pj", "ej", "aj"])
def test_tamper_segment_of_current_cycle(two_generation_cycle, key):
    """Подмена сегмента pj/ej/aj перед 5a → VerifyFailedError; ACK не
    появляется; подмена сохраняется как доказательство владельцу."""
    cycle, first = two_generation_cycle

    def tamper():
        _rewrite_document(
            cycle.root.path, *SEGMENT_PATH[key],
            transform=lambda d: d.__setitem__(
                "record_count", d["record_count"] + 7))

    cycle.coordinator = _coordinator_with_tampering_verify0(cycle, tamper)
    with pytest.raises(VerifyFailedError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    _assert_no_ack_and_blocked(cycle, first)
    document = read_json(cycle.root.path, *SEGMENT_PATH[key])
    assert document["record_count"] == 9  # подмена осталась (без починки)


def test_tamper_metadata_of_current_cycle(two_generation_cycle):
    cycle, first = two_generation_cycle

    def tamper():
        _rewrite_document(
            cycle.root.path, "metadata", "metadata-000002.json",
            transform=lambda d: d["journals"]["pj"].__setitem__(
                "last_record_index", 999))

    cycle.coordinator = _coordinator_with_tampering_verify0(cycle, tamper)
    with pytest.raises(VerifyFailedError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    _assert_no_ack_and_blocked(cycle, first)


def test_tamper_previous_metadata(two_generation_cycle):
    """Подмена предыдущего metadata (подтверждённого артефакта G-1) —
    prev_metadata_sha256 не разрешается → VerifyFailedError."""
    cycle, first = two_generation_cycle

    def tamper():
        _rewrite_document(
            cycle.root.path, "metadata", "metadata-000001.json",
            transform=lambda d: d.__setitem__("flush_generation", 99))

    cycle.coordinator = _coordinator_with_tampering_verify0(cycle, tamper)
    with pytest.raises(VerifyFailedError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    _assert_no_ack_and_blocked(cycle, first)


def test_tamper_ack_predecessor(two_generation_cycle):
    """Подмена предыдущего ACK (ack-000001) — prev_ack_sha256 будущего
    ACK не разрешается → VerifyFailedError."""
    cycle, first = two_generation_cycle

    def tamper():
        _rewrite_document(
            cycle.root.path, "acks", "ack-000001.json",
            transform=lambda d: d["confirmed_boundary"]["pj"].__setitem__(
                "last_record_index", 12345))

    cycle.coordinator = _coordinator_with_tampering_verify0(cycle, tamper)
    with pytest.raises(VerifyFailedError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    _assert_no_ack_and_blocked(cycle, first)


def test_tamper_segment_digest_field(two_generation_cycle):
    """Подмена digest-поля сегмента → несоответствие пересчитанному
    segment_digest → VerifyFailedError."""
    cycle, first = two_generation_cycle

    def tamper():
        _rewrite_document(
            cycle.root.path, *SEGMENT_PATH["ej"],
            transform=lambda d: d.__setitem__("segment_digest", "b" * 64))

    cycle.coordinator = _coordinator_with_tampering_verify0(cycle, tamper)
    with pytest.raises(VerifyFailedError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    _assert_no_ack_and_blocked(cycle, first)


def test_tamper_boundary_digits_in_segment(two_generation_cycle):
    """Подмена boundary-цифр: last_record_index сегмента → несоответствие
    records → VerifyFailedError."""
    cycle, first = two_generation_cycle

    def tamper():
        _rewrite_document(
            cycle.root.path, *SEGMENT_PATH["pj"],
            transform=lambda d: d.__setitem__("last_record_index", 555))

    cycle.coordinator = _coordinator_with_tampering_verify0(cycle, tamper)
    with pytest.raises(VerifyFailedError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    _assert_no_ack_and_blocked(cycle, first)


def test_tamper_generation_field(two_generation_cycle):
    """Подмена flush_generation артефакта → принадлежность циклу
    нарушена → VerifyFailedError (H76-C-12)."""
    cycle, first = two_generation_cycle

    def tamper():
        _rewrite_document(
            cycle.root.path, *SEGMENT_PATH["aj"],
            transform=lambda d: d.__setitem__("flush_generation", 3))

    cycle.coordinator = _coordinator_with_tampering_verify0(cycle, tamper)
    with pytest.raises(VerifyFailedError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    _assert_no_ack_and_blocked(cycle, first)


def test_tamper_canonical_bytes_of_metadata(two_generation_cycle):
    """Подмена канонических байтов: утрата финального "\n" (частичный
    файл) → строгий парс отказывает → VerifyFailedError."""
    cycle, first = two_generation_cycle

    def tamper():
        path = os.path.join(cycle.root.path, "metadata",
                            "metadata-000002.json")
        raw = open(path, "rb").read()
        with open(path, "wb") as handle:
            handle.write(raw[:-1])  # утрата "\n"

    cycle.coordinator = _coordinator_with_tampering_verify0(cycle, tamper)
    with pytest.raises(VerifyFailedError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    _assert_no_ack_and_blocked(cycle, first)


def test_missing_listed_segment_confirmed_artifact_missing(
        two_generation_cycle):
    """Сегмент, перечисленный в metadata(G), отсутствует (удалён до 5a) →
    ConfirmedArtifactMissingError (H76-B-32N); ACK не появляется; ничто
    не восстанавливается автоматически."""
    cycle, first = two_generation_cycle

    def tamper():
        os.remove(os.path.join(cycle.root.path, *SEGMENT_PATH["pj"]))

    cycle.coordinator = _coordinator_with_tampering_verify0(cycle, tamper)
    with pytest.raises(ConfirmedArtifactMissingError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    _assert_no_ack_and_blocked(cycle, first)


def test_verify0_is_read_only(two_generation_cycle):
    """VERIFY-0 — чтения и вычисления, НОЛЬ записей (stop-условие 5
    плана): снимок дерева до/после успешной проверки идентичен;
    ожидания для проверки собираются тем же путём, что и у координатора
    (независимое перечитывание с диска)."""
    cycle, first = two_generation_cycle
    second = flush_delta(cycle, last_confirmed=boundary_of(first))
    assert second.generation == 2  # полный цикл G=2 завершён
    before = tree_snapshot(cycle.root.path)
    head = cycle.ack_store.read_head()
    confirmed = resolve_confirmed_state(cycle.root.path, head)
    metadata_document = read_json(cycle.root.path, "metadata",
                                  "metadata-000002.json")
    # prev-связь G=2 — hash ФАКТИЧЕСКОГО файла ack-000001 (документ 2 §3)
    prev_ack_document = read_json(cycle.root.path, "acks",
                                  "ack-000001.json")
    expected_prev_ack = canonical_sha256(prev_ack_document)
    expected_boundary = {}
    for key in ("pj", "ej", "aj"):
        entry = metadata_document["journals"][key]
        segments = entry["segments"]
        expected_boundary[key] = {
            "last_record_index": entry["last_record_index"],
            "last_segment_name": (segments[0]["segment_name"]
                                  if segments else
                                  confirmed.boundaries[key].last_segment_name),
            "last_segment_digest": entry["last_segment_digest"],
        }
    cycle.coordinator._verify0.verify(
        generation=2,
        expected_metadata_content_sha256=canonical_sha256(metadata_document),
        expected_confirmed_boundary=expected_boundary,
        expected_prev_ack_sha256=expected_prev_ack,
    )
    after = tree_snapshot(cycle.root.path)
    assert before == after  # ноль записей VERIFY-0
