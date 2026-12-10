# verification/h7_6_r4/test_chains.py
# SAMSUNG V4 CORE — H7.6 — R4 — ГРУППЫ 11–14/18(б) + ТЗ §13.6: цепочки
# metadata/ACK/segment; разрывы/ветвления/отсутствующие подтверждённые
# артефакты; неподтверждённый хвост после рестарта; блокировка нового
# цикла поверх хвоста.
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
    tree_snapshot,
)
from durable_persistence.flush.boundaries import zero_ack_boundary_entry
from durable_persistence.flush.errors import (
    AckStateUnprovableError,
    ChainCorruptionError,
    ChainGapError,
    UnknownArtifactError,
)
from durable_persistence.flush.serialization import canonical_bytes
from durable_persistence.platform.errors import WriteOnceViolationError

pytestmark = pytest.mark.h7_6_r4


def _prepared_second_cycle(make_cycle):
    """Хранилище после подтверждённого G=1 (все три журнала непустые)
    + НЕЗАПИСАННЫЙ материал для G=2 (записи 2..3 в журналах)."""
    cycle = make_cycle()
    for key in ("pj", "ej", "aj"):
        cycle.journals[key].extend_records(make_suffix(key, 0, 2))
    first = flush_delta(cycle)
    for key in ("pj", "ej", "aj"):
        cycle.journals[key].extend_records(make_suffix(key, 2, 2))
    return cycle, first


def _prepared_third_cycle(make_cycle):
    """Хранилище после подтверждённых G=1 и G=2 + НЕЗАПИСАННЫЙ материал
    для G=3 (записи 4..5 в журналах)."""
    cycle, first = _prepared_second_cycle(make_cycle)
    second = flush_delta(cycle, last_confirmed=boundary_of(first))
    for key in ("pj", "ej", "aj"):
        cycle.journals[key].extend_records(make_suffix(key, 4, 2))
    return cycle, second


def test_missing_prev_metadata_blocks_before_any_write(make_cycle):
    """ГРУППА 13: metadata(G-1) отсутствует при G>1 → ChainCorruptionError
    ДО записей; хранилище без изменений (ноль эффектов); in-process флаг
    НЕ ставится (0B); повторный flush после владельческого
    восстановления легален."""
    cycle, first = _prepared_second_cycle(make_cycle)
    os.remove(os.path.join(cycle.root.path, "metadata",
                           "metadata-000001.json"))
    before = tree_snapshot(cycle.root.path)
    with pytest.raises(ChainCorruptionError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    assert tree_snapshot(cycle.root.path) == before  # ноль эффектов
    assert cycle.coordinator.unfinished_cycle is False


def test_missing_prev_ack_gap_at_head_level(make_cycle):
    """ГРУППА 14: ack(G-1) отсутствует при голове K=G → разрыв,
    видимый на уровне головы → ChainGapError ДО записей (полная
    непрерывность цепочки 1..K — гейт N2, R5)."""
    cycle, second = _prepared_third_cycle(make_cycle)
    third = flush_delta(cycle, last_confirmed=boundary_of(second))
    assert third.generation == 3  # подтверждены G=1..G=3 (acks 1..3)
    os.remove(os.path.join(cycle.root.path, "acks", "ack-000002.json"))
    for key in ("pj", "ej", "aj"):
        cycle.journals[key].extend_records(make_suffix(key, 6, 1))
    before = tree_snapshot(cycle.root.path)
    with pytest.raises(ChainGapError):
        flush_delta(cycle, last_confirmed=boundary_of(third))
    assert tree_snapshot(cycle.root.path) == before


def test_prev_metadata_hash_mismatch_chain_corruption(make_cycle):
    """hash подтверждённого metadata(G-1) не разрешается (файл подменён
    при сохранении имени) → ChainCorruptionError на резолюции границ
    (pre-flight §8.1 п.7); ноль эффектов."""
    cycle, first = _prepared_second_cycle(make_cycle)
    path = os.path.join(cycle.root.path, "metadata",
                        "metadata-000001.json")
    document = json.loads(open(path, "rb").read().decode("utf-8"))
    document["flush_generation"] = 777
    with open(path, "wb") as handle:
        handle.write(canonical_bytes(document))
    before = tree_snapshot(cycle.root.path)
    with pytest.raises(ChainCorruptionError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    # хранилище не изменено R4 (подмена владельца сохранена как есть)
    assert tree_snapshot(cycle.root.path) == before


def test_unknown_artifact_in_acks_blocks_cycle_start(make_cycle):
    """Неизвестный артефакт в acks/ (H76-B-28N) → цикл не начат; файл не
    удаляется (инвентарь владельцу; A-2/T-02)."""
    cycle, first = _prepared_second_cycle(make_cycle)
    acks_dir = os.path.join(cycle.root.path, "acks")
    foreign = os.path.join(acks_dir, "ack-000001.json.bak")
    with open(foreign, "wb") as handle:
        handle.write(b"{}\n")
    before = tree_snapshot(cycle.root.path)
    with pytest.raises(UnknownArtifactError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    assert tree_snapshot(cycle.root.path) == before  # ничего не удалено


def test_unconfirmed_tail_after_restart_blocks_new_cycle(make_cycle):
    """ГРУППА 18(б) + ТЗ §13.6: неподтверждённый хвост после рестарта
    (сегменты-кандидаты G при голове K=G-1) → pre-flight §8.1 п.3 →
    AckStateUnprovableError ДО любых записей; acks/journals/metadata не
    изменяются; содержимое хвоста не читается; ничего не удаляется/не
    перезаписывается; R4 не классифицирует хвост (R5)."""
    cycle, first = _prepared_second_cycle(make_cycle)
    # инъекция хвоста N-02-подобного состояния: сегменты PJ+EJ поколения
    # G=2 записаны (тестом, минуя координатор), ACK отсутствует
    segment_dir_pj = os.path.join(cycle.root.path, "journals",
                                  "position_journal")
    with open(os.path.join(segment_dir_pj, "segment-000002-0001.json"),
              "wb") as handle:
        handle.write(b'{"partial":true}\n')
    segment_dir_ej = os.path.join(cycle.root.path, "journals",
                                  "execution_journal")
    with open(os.path.join(segment_dir_ej, "segment-000002-0001.json"),
              "wb") as handle:
        handle.write(b'{"partial":true}\n')
    # симуляция рестарта: НОВЫЙ экземпляр координатора поверх хранилища
    fresh = cycle.coordinator.__class__(
        cycle.root,
        segment_store=cycle.segment_store,
        metadata_store=cycle.metadata_store,
        ack_store=cycle.ack_store,
        journal_sources=cycle.sources,
    )
    cycle.coordinator = fresh
    cycle.journals["pj"].extend_records(make_suffix("pj", 4, 1))
    before = tree_snapshot(cycle.root.path)
    with pytest.raises(AckStateUnprovableError):
        flush_delta(cycle, last_confirmed={"pj": 1, "ej": 1, "aj": 1})
    assert tree_snapshot(cycle.root.path) == before  # ноль эффектов
    # хвост не тронут (не удалён/не исправлен/не переименован)
    assert os.path.exists(os.path.join(segment_dir_pj,
                                       "segment-000002-0001.json"))
    assert os.path.exists(os.path.join(segment_dir_ej,
                                       "segment-000002-0001.json"))
    assert fresh.unfinished_cycle is False  # pre-flight отказ: без флага


def test_tail_variants_metadata_candidate_and_owner_truncation(make_cycle):
    """Вариант хвоста: metadata-кандидат G при голове K=G-1 →
    AckStateUnprovableError. После ВЛАДЕЛЬЧЕСКОГО усечения хвоста
    (тестовый аналог TRUNC-1 — ВЛАДЕЛЕЦ удаляет; R4 никогда не удаляет)
    цикл возобновляется с переиспользованием позиции цепочки (документ 2
    §4: конфликт имён невозможен — write-once на пустом наборе)."""
    cycle, first = _prepared_second_cycle(make_cycle)
    metadata_dir = os.path.join(cycle.root.path, "metadata")
    tail = os.path.join(metadata_dir, "metadata-000002.json")
    with open(tail, "wb") as handle:
        handle.write(canonical_bytes({"meta_schema_version": 1,
                                      "flush_generation": 2,
                                      "prev_metadata_sha256": None,
                                      "journals": {}}))
    before = tree_snapshot(cycle.root.path)
    with pytest.raises(AckStateUnprovableError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    assert tree_snapshot(cycle.root.path) == before
    os.remove(tail)  # ВЛАДЕЛЬЧЕСКОЕ усечение хвоста (не R4)
    result = flush_delta(cycle, last_confirmed=boundary_of(first))
    assert result.generation == 2  # позиция цепочки переиспользована


def test_segment_tail_candidate_detected_by_name_only(make_cycle):
    """Сегмент-кандидат поколения G (частичная форма N-02) при голове
    K=G-1 → AckStateUnprovableError по ИМЕНИ; содержимое не читается и
    не верифицируется (документ 2 §1.2: классификация частичного файла —
    по имени/содержимому на этапе R5)."""
    cycle, first = _prepared_second_cycle(make_cycle)
    segment_dir = os.path.join(cycle.root.path, "journals",
                               "execution_journal")
    with open(os.path.join(segment_dir, "segment-000002-0001.json"),
              "wb") as handle:
        handle.write(b'{"partial":true}\n')
    before = tree_snapshot(cycle.root.path)
    with pytest.raises(AckStateUnprovableError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    assert tree_snapshot(cycle.root.path) == before
    assert os.path.exists(os.path.join(segment_dir,
                                       "segment-000002-0001.json"))


def test_chain_branch_two_files_same_generation_structurally_impossible(make_cycle):
    """Ветвление ACK (два файла одного G) структурно невозможно:
    write-once имя ack-<G:06d>.json — ровно одно; второй создатель того
    же имени получает WriteOnceViolationError (группа 6)."""
    cycle, second = _prepared_third_cycle(make_cycle)
    boundary = {key: dict(zero_ack_boundary_entry())
                for key in ("pj", "ej", "aj")}
    cycle.ack_store.commit_ack(
        3, metadata_content_sha256="c" * 64, confirmed_boundary=boundary)
    with pytest.raises(WriteOnceViolationError):
        cycle.ack_store.commit_ack(
            3, metadata_content_sha256="c" * 64,
            confirmed_boundary=boundary)
    acks = sorted(os.listdir(os.path.join(cycle.root.path, "acks")))
    assert acks == ["ack-000001.json", "ack-000002.json",
                    "ack-000003.json"]


def test_confirmed_segment_missing_breaks_prev_resolution(make_cycle):
    """Подтверждённый сегмент предыдущего поколения отсутствует
    (повреждение владельца): prev_segment_digest не разрешается с
    привязкой к metadata(K) → ChainCorruptionError ДО фазы 1 (план §9:
    ChainCorruptionError — «НИЧЕГО записано»); ноль эффектов; флаг НЕ
    ставится; разбор — R5/владелец."""
    cycle, first = _prepared_second_cycle(make_cycle)
    os.remove(os.path.join(cycle.root.path, "journals",
                           "position_journal",
                           "segment-000001-0001.json"))
    before = tree_snapshot(cycle.root.path)
    with pytest.raises(ChainCorruptionError):
        flush_delta(cycle, last_confirmed=boundary_of(first))
    assert tree_snapshot(cycle.root.path) == before
    assert cycle.coordinator.unfinished_cycle is False


def test_extra_segments_below_boundary_without_confirmed_digest(make_cycle):
    """Сегментные файлы журнала при нулевой подтверждённой границе
    (last_segment_digest == null) → предыдущая цепочка не разрешается →
    ChainCorruptionError (fail-closed; инвентарь — R5)."""
    cycle, first = _prepared_second_cycle(make_cycle)
    # AJ ни разу не подтверждался в этом сценарии — создаём хранилище,
    # где у журнала есть файл, а подтверждённого digest нет:
    # G=1 с дельтой только PJ/EJ (aj пуст), затем внешний файл сегмента
    # AJ поколения 1, затем flush G=2 с дельтой AJ.
    cycle2 = make_cycle()
    cycle2.journals["pj"].extend_records(make_suffix("pj", 0, 2))
    cycle2.journals["ej"].extend_records(make_suffix("ej", 0, 2))
    base = flush_delta(cycle2)  # aj: нулевая граница (Q2)
    with open(os.path.join(cycle2.root.path, "journals",
                           "audit_journal", "segment-000001-0001.json"),
              "wb") as handle:
        handle.write(b'{"foreign":true}\n')
    cycle2.journals["aj"].extend_records(make_suffix("aj", 0, 1))
    with pytest.raises(ChainCorruptionError):
        flush_delta(cycle2, last_confirmed=boundary_of(base))
    assert cycle2.coordinator.unfinished_cycle is False
