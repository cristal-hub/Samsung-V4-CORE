# historical_engine/tests/test_determinism.py
# SAMSUNG V4 — HISTORICAL ENGINE, TASK HE-1. Тесты детерминизма.
#
# Покрываются обязательные сценарии ТЗ HE-1 §8 (CSV/детерминизм):
# одинаковый файл -> одинаковый результат; изменение одного байта
# меняет SHA-256 файла и dataset-хеш; изменение порядка входных файлов
# НЕ меняет общий dataset-хеш (канонический порядок); dataset-хеш не
# зависит от абсолютного пути; повторное выполнение детерминировано
# (загрузка и часы).

import hashlib

import pytest

from historical_engine.data_source import (
    DataSourceRecordError,
)
from strategy_runtime.events import parse_event_time

from conftest import (
    FIGI_A,
    FIGI_B,
    TICKER_A,
    TICKER_B,
    UID_A,
    make_spec,
    synthetic_rows,
    write_csv,
)


def _single(tmp_path, rows=None, name="ok.csv"):
    write_csv(tmp_path / name, rows=rows if rows is not None
              else synthetic_rows(3))
    return make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename=name, uid=UID_A)


# --- одинаковый файл -> одинаковый результат ----------------------------------


def test_same_file_identical_dataset(source, tmp_path):
    spec = _single(tmp_path)
    dataset_one = source.load([spec])
    dataset_two = source.load([spec])
    assert dataset_one.manifest == dataset_two.manifest
    assert dataset_one.manifest.dataset_sha256 == \
        dataset_two.manifest.dataset_sha256
    assert dataset_one.bars(FIGI_A) == dataset_two.bars(FIGI_A)
    assert dataset_one.all_bars() == dataset_two.all_bars()


def test_same_file_identical_float_fields(source, tmp_path):
    """Разбор одного файла дважды даёт побитово одинаковые числа."""
    spec = _single(tmp_path)
    first = source.load([spec]).bars(FIGI_A)
    second = source.load([spec]).bars(FIGI_A)
    for bar_a, bar_b in zip(first, second):
        assert bar_a.open == bar_b.open
        assert bar_a.high == bar_b.high
        assert bar_a.low == bar_b.low
        assert bar_a.close == bar_b.close
        assert bar_a.volume == bar_b.volume
        assert repr(bar_a.open) == repr(bar_b.open)


def test_error_determinism(source, tmp_path):
    """Одинаковый битый файл -> одинаковая локализация ошибки при
    повторной загрузке (отказ тоже детерминирован)."""
    rows = ["2026-01-05T10:10:00Z,100.0,102.0,99.0,101.0,1000.0",
            "2026-01-05T10:05:00Z,100.5,102.5,99.5,101.5,1010.0"]
    spec = _single(tmp_path, rows=rows)
    errors = []
    for _ in range(2):
        with pytest.raises(DataSourceRecordError) as err:
            source.load([spec])
        errors.append((err.value.reason_code, err.value.line_number,
                       err.value.figi, err.value.source_name))
    assert errors[0] == errors[1]
    assert errors[0] == ("non_increasing_event_time", 3, FIGI_A,
                         "ok.csv")


# --- хеши ------------------------------------------------------------------------


def test_one_byte_change_changes_file_and_dataset_hash(source, tmp_path):
    spec = _single(tmp_path, rows=synthetic_rows(3))
    dataset_before = source.load([spec])
    file_sha_before = \
        dataset_before.manifest.instruments[0].file_sha256
    dataset_hash_before = dataset_before.manifest.dataset_sha256
    # Изменение РОВНО одного байта данных файла.
    path = tmp_path / "ok.csv"
    raw = path.read_bytes()
    raw_changed = raw.replace(b"1000.0", b"1000.1", 1)
    assert len(raw_changed) == len(raw)
    assert raw_changed != raw
    path.write_bytes(raw_changed)
    dataset_after = source.load([spec])
    file_sha_after = \
        dataset_after.manifest.instruments[0].file_sha256
    dataset_hash_after = dataset_after.manifest.dataset_sha256
    assert file_sha_before != file_sha_after
    assert dataset_hash_before != dataset_hash_after
    # file hash — реальный SHA-256 байтов файла.
    assert file_sha_after == hashlib.sha256(
        path.read_bytes()).hexdigest()


def test_input_file_order_does_not_change_dataset_hash(source, tmp_path):
    """Изменение порядка входных файлов не меняет dataset-хеш и не
    меняет канонический порядок инструментов в manifest."""
    write_csv(tmp_path / "a.csv", rows=synthetic_rows(2))
    write_csv(tmp_path / "b.csv", rows=synthetic_rows(4))
    spec_a = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                       filename="a.csv", uid=UID_A)
    spec_b = make_spec(tmp_path, figi=FIGI_B, ticker=TICKER_B,
                       filename="b.csv")
    dataset_one = source.load([spec_a, spec_b])
    dataset_two = source.load([spec_b, spec_a])
    assert dataset_one.manifest.dataset_sha256 == \
        dataset_two.manifest.dataset_sha256
    canonical = (FIGI_A, FIGI_B)
    assert dataset_one.instrument_figis() == canonical
    assert dataset_two.instrument_figis() == canonical
    assert [entry.figi for entry in dataset_one.manifest.instruments] \
        == [entry.figi for entry in dataset_two.manifest.instruments]
    assert dataset_one.all_bars() == dataset_two.all_bars()


def test_dataset_hash_independent_of_absolute_path(source, tmp_path):
    """Dataset-хеш не зависит от абсолютного пути файла (ТЗ §4.2)."""
    write_csv(tmp_path / "data.csv", rows=synthetic_rows(2))
    spec_one = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                         filename="data.csv")
    dataset_one = source.load([spec_one])
    other_dir = tmp_path / "nested" / "deeper"
    other_dir.mkdir(parents=True)
    (other_dir / "renamed.csv").write_bytes(
        (tmp_path / "data.csv").read_bytes())
    spec_two = make_spec(other_dir, figi=FIGI_A, ticker=TICKER_A,
                         filename="renamed.csv")
    dataset_two = source.load([spec_two])
    assert dataset_one.manifest.dataset_sha256 == \
        dataset_two.manifest.dataset_sha256
    # file_sha256 идентичен (одинаковое содержимое байтов).
    assert dataset_one.manifest.instruments[0].file_sha256 == \
        dataset_two.manifest.instruments[0].file_sha256


def test_dataset_hash_changes_on_identity_change(source, tmp_path):
    """Тот же файл, другая ЯВНАЯ идентичность владельца — другой
    dataset-хеш (идентичность входит в dataset identity)."""
    write_csv(tmp_path / "data.csv", rows=synthetic_rows(2))
    spec_one = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                         filename="data.csv")
    spec_two = make_spec(tmp_path, figi=FIGI_B, ticker=TICKER_B,
                         filename="data.csv")
    dataset_one = source.load([spec_one])
    dataset_two = source.load([spec_two])
    assert dataset_one.manifest.dataset_sha256 != \
        dataset_two.manifest.dataset_sha256


def test_declared_interval_changes_dataset_hash(source, tmp_path):
    spec = _single(tmp_path)
    without_interval = source.load([spec])
    with_interval = source.load([spec], declared_interval="5m")
    assert without_interval.manifest.dataset_sha256 != \
        with_interval.manifest.dataset_sha256


# --- часы ------------------------------------------------------------------------


def test_clock_sequence_determinism_over_dataset(source, tmp_path):
    """Продвижение часов по барам набора детерминировано и повторяемо."""
    spec = _single(tmp_path)
    dataset = source.load([spec])
    from historical_engine.clock import SimulationClock
    final_times = []
    for _ in range(2):
        clock = SimulationClock()
        for bar in dataset.all_bars():
            clock.advance_to(bar.event_time)
        final_times.append(clock.current_time)
    assert final_times[0] == final_times[1]
    assert final_times[0] == parse_event_time(
        dataset.all_bars()[-1].event_time)
