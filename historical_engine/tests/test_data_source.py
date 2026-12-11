# historical_engine/tests/test_data_source.py
# SAMSUNG V4 — HISTORICAL ENGINE, TASK HE-1. Тесты HistoricalDataSource.
#
# Покрываются обязательные сценарии ТЗ HE-1 §8 (CSV):
# корректный файл; несколько инструментов; пустой файл; отсутствующая
# колонка; неизвестная колонка; неправильное число; NaN/Inf;
# неправильная OHLC-геометрия; неправильная/naive временная метка;
# повтор времени; время назад; is_complete (отсутствие/true/false/
# неизвестное значение); смещение времени (нормализация без сдвига
# смысла); идентичность/дубликаты spec'ов; отсутствие частичного
# результата; отсутствие обхода директорий.
#
# Все данные синтетические, во временных каталогах (ТЗ §8).

import pytest

from historical_engine.data_source import (
    DataSourceFileError,
    DataSourceIdentityError,
    DataSourceRecordError,
    DataSourceSchemaError,
    HistoricalBar,
    HistoricalDataSourceError,
    InstrumentFileSpec,
)
from strategy_runtime.events import parse_event_time, validate_bar_payload

from conftest import (
    FIGI_A,
    FIGI_B,
    HEADER,
    HEADER_COMPLETE,
    TICKER_A,
    TICKER_B,
    UID_A,
    make_spec,
    synthetic_rows,
    write_csv,
)


def _write_valid(tmp_path, name="ok.csv", rows=None):
    path = tmp_path / name
    write_csv(path, rows=rows if rows is not None
              else synthetic_rows(4))
    return path


# --- корректный файл ----------------------------------------------------------


def test_valid_single_file_loads(source, tmp_path):
    _write_valid(tmp_path)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv", uid=UID_A)
    dataset = source.load([spec])
    bars = dataset.bars(FIGI_A)
    assert len(bars) == 4
    first = bars[0]
    assert isinstance(first, HistoricalBar)
    assert first.figi == FIGI_A
    assert first.ticker == TICKER_A
    assert first.uid == UID_A
    assert first.event_time == "2026-01-05T10:00:00Z"
    assert first.raw_event_time == "2026-01-05T10:00:00Z"
    assert first.open == 100.0
    assert first.high == 102.0
    assert first.low == 99.0
    assert first.close == 101.0
    assert first.volume == 1000.0
    assert first.is_complete_provided is False
    assert first.source_name == "ok.csv"
    assert first.line_number == 2  # заголовок — строка 1
    assert dataset.manifest.completeness_field_status == "absent_all"


def test_bar_entry_compatible_with_accepted_h3_validators(source, tmp_path):
    """Каждая запись to_bar_entry() принимается принятыми валидаторами H.3
    (эквивалент входного контракта InMemoryBarSource.load_bars для HE-2:
    parse_event_time + validate_bar_payload + строгое возрастание)."""
    _write_valid(tmp_path)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    dataset = source.load([spec])
    previous = None
    for bar in dataset.bars(FIGI_A):
        entry = bar.to_bar_entry()
        assert set(entry.keys()) == {"event_time", "bar"}
        assert set(entry["bar"].keys()) == \
            {"open", "high", "low", "close", "volume"}
        parsed = parse_event_time(entry["event_time"],
                                  field_name="compat.event_time")
        validate_bar_payload(entry["bar"], where="compat.bar")
        if previous is not None:
            assert parsed > previous
        previous = parsed


def test_offset_timestamp_normalized_without_meaning_change(source, tmp_path):
    """Метка с явным смещением нормализуется в UTC БЕЗ изменения
    мгновения (никаких ±5 минут; ТЗ §3.3)."""
    rows = ["2026-01-05T13:00:00+03:00,100.0,102.0,99.0,101.0,1000.0"]
    _write_valid(tmp_path, rows=rows)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    dataset = source.load([spec])
    bar = dataset.bars(FIGI_A)[0]
    assert bar.event_time == "2026-01-05T10:00:00Z"
    assert bar.raw_event_time == "2026-01-05T13:00:00+03:00"


def test_fraction_seconds_normalized(source, tmp_path):
    rows = ["2026-01-05T10:00:00.120Z,100.0,102.0,99.0,101.0,1000.0",
            "2026-01-05T10:05:00Z,100.5,102.5,99.5,101.5,1010.0"]
    _write_valid(tmp_path, rows=rows)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    dataset = source.load([spec])
    assert dataset.bars(FIGI_A)[0].event_time == \
        "2026-01-05T10:00:00.12Z"


def test_zero_volume_accepted(source, tmp_path):
    """volume=0 — конечное неотрицательное число, допустимо (H.3)."""
    rows = ["2026-01-05T10:00:00Z,100.0,102.0,99.0,101.0,0"]
    _write_valid(tmp_path, rows=rows)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    dataset = source.load([spec])
    assert dataset.bars(FIGI_A)[0].volume == 0.0


def test_gap_between_bars_is_not_an_error(source, tmp_path):
    """Пропуск пятиминутного интервала НЕ ошибка (сессии/перерывы
    допустимы, ТЗ §3.1): бары 10:00 -> 10:20 без 10:05/10:10/10:15."""
    rows = ["2026-01-05T10:00:00Z,100.0,102.0,99.0,101.0,1000.0",
            "2026-01-05T10:20:00Z,101.0,103.0,100.0,102.0,1100.0"]
    _write_valid(tmp_path, rows=rows)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    dataset = source.load([spec])
    assert len(dataset.bars(FIGI_A)) == 2


def test_reordered_columns_accepted(source, tmp_path):
    """Именованный заголовок: порядок колонок не фиксируется форматом."""
    path = tmp_path / "ok.csv"
    write_csv(
        path,
        header="open,high,low,close,volume,time",
        rows=["100.0,102.0,99.0,101.0,1000.0,2026-01-05T10:00:00Z",
              "100.5,102.5,99.5,101.5,1010.0,2026-01-05T10:05:00Z"])
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    dataset = source.load([spec])
    assert len(dataset.bars(FIGI_A)) == 2


def test_crlf_line_endings_accepted(source, tmp_path):
    path = tmp_path / "ok.csv"
    text = HEADER + "\r\n" + "\r\n".join(synthetic_rows(2)) + "\r\n"
    path.write_text(text, encoding="utf-8", newline="")
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    dataset = source.load([spec])
    assert len(dataset.bars(FIGI_A)) == 2


def test_declared_interval_recorded_in_manifest(source, tmp_path):
    _write_valid(tmp_path)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    dataset = source.load([spec], declared_interval="5m")
    assert dataset.manifest.declared_interval == "5m"
    dataset_plain = source.load([spec])
    assert dataset_plain.manifest.declared_interval is None


def test_bar_record_is_immutable(source, tmp_path):
    _write_valid(tmp_path)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    dataset = source.load([spec])
    bar = dataset.bars(FIGI_A)[0]
    with pytest.raises(Exception):
        bar.open = 123.0
    entry = bar.to_bar_entry()
    entry["bar"]["open"] = 999999.0  # мутация копии не трогает запись
    assert bar.open == 100.0


# --- несколько инструментов ------------------------------------------------------


def test_multiple_instruments_load(source, tmp_path):
    write_csv(tmp_path / "a.csv", rows=synthetic_rows(3))
    write_csv(tmp_path / "b.csv", rows=synthetic_rows(5))
    specs = [
        make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                  filename="a.csv", uid=UID_A),
        make_spec(tmp_path, figi=FIGI_B, ticker=TICKER_B,
                  filename="b.csv"),
    ]
    dataset = source.load(specs)
    assert len(dataset.manifest.instruments) == 2
    assert dataset.manifest.total_bar_count == 8
    assert len(dataset.bars(FIGI_A)) == 3
    assert len(dataset.bars(FIGI_B)) == 5
    assert dataset.manifest.first_event_time == "2026-01-05T10:00:00Z"
    assert dataset.manifest.last_event_time == "2026-01-05T10:20:00Z"


def test_no_directory_scanning(source, tmp_path):
    """Не переданный владельцем файл в каталоге НЕ загружается
    (никакого автоматического обхода директорий, ТЗ §3.1)."""
    _write_valid(tmp_path, name="ok.csv", rows=synthetic_rows(2))
    write_csv(tmp_path / "stranger.csv", rows=synthetic_rows(7))
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    dataset = source.load([spec])
    assert dataset.instrument_figis() == (FIGI_A,)
    assert dataset.manifest.total_bar_count == 2


# --- пустые/битые наборы ----------------------------------------------------------


def test_empty_file_rejected(source, tmp_path):
    (tmp_path / "empty.csv").write_bytes(b"")
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="empty.csv")
    with pytest.raises(DataSourceSchemaError) as err:
        source.load([spec])
    assert err.value.reason_code == "empty_file"


def test_header_only_file_rejected(source, tmp_path):
    path = tmp_path / "header.csv"
    write_csv(path, rows=[])
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="header.csv")
    with pytest.raises(DataSourceRecordError) as err:
        source.load([spec])
    assert err.value.reason_code == "empty_dataset"


def test_missing_required_column_rejected(source, tmp_path):
    path = tmp_path / "bad.csv"
    write_csv(path, header="time,open,high,low,close",
              rows=["2026-01-05T10:00:00Z,1.0,2.0,0.5,1.5"])
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="bad.csv")
    with pytest.raises(DataSourceSchemaError) as err:
        source.load([spec])
    assert err.value.reason_code == "missing_column"
    assert "volume" in str(err.value)


def test_unknown_column_rejected(source, tmp_path):
    path = tmp_path / "bad.csv"
    write_csv(path, header=HEADER + ",adj_close",
              rows=["2026-01-05T10:00:00Z,1.0,2.0,0.5,1.5,10,0.9"])
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="bad.csv")
    with pytest.raises(DataSourceSchemaError) as err:
        source.load([spec])
    assert err.value.reason_code == "unknown_column"
    assert "adj_close" in str(err.value)


def test_duplicate_column_rejected(source, tmp_path):
    path = tmp_path / "bad.csv"
    write_csv(path, header="time,open,open,low,close,volume",
              rows=["2026-01-05T10:00:00Z,1.0,2.0,0.5,1.5,10"])
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="bad.csv")
    with pytest.raises(DataSourceSchemaError) as err:
        source.load([spec])
    assert err.value.reason_code == "duplicate_column"


def test_utf8_bom_rejected_fail_closed(source, tmp_path):
    """BOM не снимается автоматически: первый заголовок становится
    неизвестной колонкой — явный отказ, не «тихое исправление»."""
    raw = ("\ufeff" + HEADER + "\n"
           + "2026-01-05T10:00:00Z,1.0,2.0,0.5,1.5,10\n").encode("utf-8")
    path = tmp_path / "bom.csv"
    write_csv(path, raw_bytes=raw)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="bom.csv")
    with pytest.raises(DataSourceSchemaError) as err:
        source.load([spec])
    assert err.value.reason_code == "unknown_column"


def test_not_utf8_file_rejected(source, tmp_path):
    path = tmp_path / "bad.csv"
    write_csv(path, raw_bytes=b"\xff\xfe\x00bad")
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="bad.csv")
    with pytest.raises(DataSourceFileError) as err:
        source.load([spec])
    assert err.value.reason_code == "not_utf8"


def test_missing_file_rejected(source, tmp_path):
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="absent.csv")
    with pytest.raises(DataSourceFileError) as err:
        source.load([spec])
    assert err.value.reason_code == "missing_file"


def test_directory_as_path_rejected(source, tmp_path):
    (tmp_path / "dir.csv").mkdir()
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="dir.csv")
    with pytest.raises(DataSourceFileError):
        source.load([spec])


def test_blank_line_rejected(source, tmp_path):
    rows = synthetic_rows(2)
    path = tmp_path / "bad.csv"
    text = HEADER + "\n" + rows[0] + "\n\n" + rows[1] + "\n"
    path.write_text(text, encoding="utf-8")
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="bad.csv")
    with pytest.raises(DataSourceRecordError) as err:
        source.load([spec])
    assert err.value.reason_code == "empty_row"
    assert err.value.line_number == 3


def test_field_count_mismatch_rejected(source, tmp_path):
    rows = [synthetic_rows(1)[0].rsplit(",", 1)[0]]  # 5 полей вместо 6
    path = tmp_path / "bad.csv"
    write_csv(path, rows=rows)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="bad.csv")
    with pytest.raises(DataSourceRecordError) as err:
        source.load([spec])
    assert err.value.reason_code == "field_count_mismatch"
    assert err.value.line_number == 2


# --- числа ------------------------------------------------------------------------


@pytest.mark.parametrize("bad_value", ["12,5", " 12.5", "1_000", "+5",
                                       ".5", "12.", ""])
def test_invalid_number_rejected(source, tmp_path, bad_value):
    # Значение в кавычках: запятая внутри ОДНОЙ ячейки (без них CSV
    # дал бы лишнее поле — это проверяется отдельным тестом).
    rows = [f'2026-01-05T10:00:00Z,"{bad_value}",2.0,0.5,1.5,10']
    _write_valid(tmp_path, rows=rows)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    with pytest.raises(DataSourceRecordError) as err:
        source.load([spec])
    assert err.value.reason_code == "invalid_number"
    assert err.value.line_number == 2


@pytest.mark.parametrize("bad_value", ["nan", "NaN", "inf", "-Inf",
                                       "1e999", "true", "True"])
def test_non_finite_and_bool_substitution_rejected(source, tmp_path,
                                                   bad_value):
    """NaN/Inf/переполнение до inf/bool-подмена запрещены (ТЗ §3.4)."""
    rows = [f"2026-01-05T10:00:00Z,{bad_value},2.0,0.5,1.5,10"]
    _write_valid(tmp_path, rows=rows)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    with pytest.raises(DataSourceRecordError) as err:
        source.load([spec])
    assert err.value.reason_code in ("invalid_number",
                                     "non_finite_number")
    assert err.value.figi == FIGI_A
    assert err.value.source_name == "ok.csv"


def test_empty_volume_cell_rejected(source, tmp_path):
    rows = ["2026-01-05T10:00:00Z,100.0,102.0,99.0,101.0,"]
    _write_valid(tmp_path, rows=rows)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    with pytest.raises(DataSourceRecordError) as err:
        source.load([spec])
    assert err.value.reason_code == "invalid_number"


# --- OHLC-геометрия через принятый валидатор H.3 -----------------------------------


def test_ohlc_geometry_violation_rejected_by_h3_validator(source, tmp_path):
    rows = ["2026-01-05T10:00:00Z,102.0,101.0,99.0,101.0,1000.0"]  # high<open
    _write_valid(tmp_path, rows=rows)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    with pytest.raises(DataSourceRecordError) as err:
        source.load([spec])
    assert err.value.reason_code == "h3_bar_validation_failed"
    assert "OHLC" in str(err.value)
    assert err.value.line_number == 2


def test_negative_price_rejected_by_h3_validator(source, tmp_path):
    rows = ["2026-01-05T10:00:00Z,-1.0,2.0,0.5,1.5,10"]
    _write_valid(tmp_path, rows=rows)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    with pytest.raises(DataSourceRecordError) as err:
        source.load([spec])
    assert err.value.reason_code == "h3_bar_validation_failed"


def test_negative_volume_rejected_by_h3_validator(source, tmp_path):
    rows = ["2026-01-05T10:00:00Z,100.0,102.0,99.0,101.0,-10"]
    _write_valid(tmp_path, rows=rows)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    with pytest.raises(DataSourceRecordError) as err:
        source.load([spec])
    assert err.value.reason_code == "h3_bar_validation_failed"


# --- временные метки -----------------------------------------------------------------


@pytest.mark.parametrize("bad_time", [
    "2026-13-40T10:00:00Z",          # некорректная дата
    "2026-01-05 10:00:00Z",          # пробел вместо T
    "2026-01-05T10:00:00.1234567Z",  # дробная часть > 6 цифр
    "2026-01-05T10:00:00",           # naive (без зоны)
    "2026-01-05T10:00:00+0300",      # смещение без двоеточия
    "05.01.2026 10:00",              # не ISO-8601
    "",                              # пустая
])
def test_invalid_timestamp_rejected(source, tmp_path, bad_time):
    rows = [f"{bad_time},100.0,102.0,99.0,101.0,1000.0"]
    _write_valid(tmp_path, rows=rows)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    with pytest.raises(DataSourceRecordError) as err:
        source.load([spec])
    assert err.value.reason_code in ("invalid_timestamp",
                                     "naive_timestamp_not_utc")
    assert err.value.line_number == 2


def test_naive_timestamp_not_assumed_utc(source, tmp_path):
    """naive-метка автоматически UTC НЕ считается (ТЗ §3.3)."""
    rows = ["2026-01-05T10:00:00,100.0,102.0,99.0,101.0,1000.0"]
    _write_valid(tmp_path, rows=rows)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    with pytest.raises(DataSourceRecordError) as err:
        source.load([spec])
    assert err.value.reason_code == "naive_timestamp_not_utc"


def test_lowercase_t_and_z_rejected(source, tmp_path):
    rows = ["2026-01-05t10:00:00z,100.0,102.0,99.0,101.0,1000.0"]
    _write_valid(tmp_path, rows=rows)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    with pytest.raises(DataSourceRecordError) as err:
        source.load([spec])
    assert err.value.reason_code == "invalid_timestamp"


def test_duplicate_time_rejected(source, tmp_path):
    """Повтор времени запрещён, строки не «разрежаются» молча."""
    rows = ["2026-01-05T10:00:00Z,100.0,102.0,99.0,101.0,1000.0",
            "2026-01-05T10:00:00Z,100.5,102.5,99.5,101.5,1010.0"]
    _write_valid(tmp_path, rows=rows)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    with pytest.raises(DataSourceRecordError) as err:
        source.load([spec])
    assert err.value.reason_code == "duplicate_event_time"
    assert err.value.line_number == 3


def test_duplicate_instant_across_offsets_rejected(source, tmp_path):
    """Одно мгновение в разных представлениях (offset vs Z) — дубликат
    после нормализации."""
    rows = ["2026-01-05T13:00:00+03:00,100.0,102.0,99.0,101.0,1000.0",
            "2026-01-05T10:00:00Z,100.5,102.5,99.5,101.5,1010.0"]
    _write_valid(tmp_path, rows=rows)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    with pytest.raises(DataSourceRecordError) as err:
        source.load([spec])
    assert err.value.reason_code == "duplicate_event_time"


def test_backward_time_rejected_not_sorted(source, tmp_path):
    """Файл с убывающим временем — отказ; строки НЕ сортируются вместо
    проверки порядка (ТЗ §3.1/§3.3)."""
    rows = ["2026-01-05T10:10:00Z,100.0,102.0,99.0,101.0,1000.0",
            "2026-01-05T10:05:00Z,100.5,102.5,99.5,101.5,1010.0"]
    _write_valid(tmp_path, rows=rows)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    with pytest.raises(DataSourceRecordError) as err:
        source.load([spec])
    assert err.value.reason_code == "non_increasing_event_time"
    assert err.value.line_number == 3


# --- is_complete ----------------------------------------------------------------------


def test_is_complete_absent_reflected_in_metadata(source, tmp_path):
    _write_valid(tmp_path, rows=synthetic_rows(2))
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    dataset = source.load([spec])
    assert dataset.manifest.completeness_field_status == "absent_all"
    assert dataset.manifest.instruments[0].is_complete_provided is False
    assert all(not bar.is_complete_provided
               for bar in dataset.bars(FIGI_A))


def test_is_complete_true_accepted(source, tmp_path):
    rows = [row + ",true" for row in synthetic_rows(2)]
    path = tmp_path / "ok.csv"
    write_csv(path, header=HEADER_COMPLETE, rows=rows)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    dataset = source.load([spec])
    assert dataset.manifest.completeness_field_status == "present_all"
    assert all(bar.is_complete_provided
               for bar in dataset.bars(FIGI_A))


def test_is_complete_false_rejected_with_line_number(source, tmp_path):
    """false не удаляется молча: типизированная ошибка с номером строки;
    весь Dataset не загружается (ТЗ §3.5)."""
    rows = [row + ",true" for row in synthetic_rows(2)[:1]]
    rows.append(synthetic_rows(2)[1] + ",false")
    path = tmp_path / "ok.csv"
    write_csv(path, header=HEADER_COMPLETE, rows=rows)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    with pytest.raises(DataSourceRecordError) as err:
        source.load([spec])
    assert err.value.reason_code == "incomplete_bar_rejected"
    assert err.value.line_number == 3
    assert err.value.source_name == "ok.csv"


def test_unknown_is_complete_value_rejected(source, tmp_path):
    rows = [row + ",yes" for row in synthetic_rows(1)]
    path = tmp_path / "ok.csv"
    write_csv(path, header=HEADER_COMPLETE, rows=rows)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    with pytest.raises(DataSourceRecordError) as err:
        source.load([spec])
    assert err.value.reason_code == "unknown_is_complete_value"


@pytest.mark.parametrize("bad_value", ["TRUE", "True", "1", "0",
                                       " true", "false ", "FALSE"])
def test_is_complete_closed_set_is_case_sensitive(source, tmp_path,
                                                  bad_value):
    """Закрытое множество: ровно 'true'/'false'; иные представления —
    отказ (никаких автоматических исправлений)."""
    rows = [synthetic_rows(1)[0] + "," + bad_value]
    path = tmp_path / "ok.csv"
    write_csv(path, header=HEADER_COMPLETE, rows=rows)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    with pytest.raises(DataSourceRecordError) as err:
        source.load([spec])
    assert err.value.reason_code == "unknown_is_complete_value"


def test_mixed_completeness_status(source, tmp_path):
    rows_a = synthetic_rows(2)
    path_a = tmp_path / "a.csv"
    write_csv(path_a, rows=rows_a)
    path_b = tmp_path / "b.csv"
    write_csv(path_b, header=HEADER_COMPLETE,
              rows=[row + ",true" for row in synthetic_rows(3)])
    specs = [
        make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                  filename="a.csv"),
        make_spec(tmp_path, figi=FIGI_B, ticker=TICKER_B,
                  filename="b.csv"),
    ]
    dataset = source.load(specs)
    assert dataset.manifest.completeness_field_status == "mixed"


# --- идентичность и список spec'ов ------------------------------------------------------


def test_empty_spec_list_rejected(source):
    with pytest.raises(DataSourceIdentityError):
        source.load([])


def test_non_spec_entry_rejected(source):
    with pytest.raises(DataSourceIdentityError):
        source.load(["not-a-spec"])


def test_specs_sequence_type_rejected(source):
    with pytest.raises(DataSourceIdentityError):
        source.load({"a": 1})


@pytest.mark.parametrize("bad_figi", ["BBG00000000", "bbg000000001",
                                      "BBG00000000X", "", "A1"])
def test_bad_figi_format_rejected(source, tmp_path, bad_figi):
    with pytest.raises(DataSourceIdentityError):
        make_spec(tmp_path, figi=bad_figi, ticker=TICKER_A,
                  filename="ok.csv")


def test_duplicate_figi_rejected(source, tmp_path):
    _write_valid(tmp_path, name="a.csv", rows=synthetic_rows(1))
    _write_valid(tmp_path, name="b.csv", rows=synthetic_rows(1))
    specs = [
        make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                  filename="a.csv"),
        make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_B,
                  filename="b.csv"),
    ]
    with pytest.raises(DataSourceIdentityError):
        source.load(specs)


def test_duplicate_ticker_uid_pair_rejected(source, tmp_path):
    _write_valid(tmp_path, name="a.csv", rows=synthetic_rows(1))
    _write_valid(tmp_path, name="b.csv", rows=synthetic_rows(1))
    specs = [
        make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                  filename="a.csv", uid=UID_A),
        make_spec(tmp_path, figi=FIGI_B, ticker=TICKER_A,
                  filename="b.csv", uid=UID_A),
    ]
    with pytest.raises(DataSourceIdentityError):
        source.load(specs)


def test_duplicate_path_rejected(source, tmp_path):
    _write_valid(tmp_path, name="a.csv", rows=synthetic_rows(1))
    specs = [
        make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                  filename="a.csv"),
        make_spec(tmp_path, figi=FIGI_B, ticker=TICKER_B,
                  filename="a.csv"),
    ]
    with pytest.raises(DataSourceIdentityError):
        source.load(specs)


def test_same_ticker_without_uid_ambiguous_rejected(source, tmp_path):
    _write_valid(tmp_path, name="a.csv", rows=synthetic_rows(1))
    _write_valid(tmp_path, name="b.csv", rows=synthetic_rows(1))
    specs = [
        make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                  filename="a.csv"),
        make_spec(tmp_path, figi=FIGI_B, ticker=TICKER_A,
                  filename="b.csv"),
    ]
    with pytest.raises(DataSourceIdentityError):
        source.load(specs)


def test_identity_not_derived_from_filename(source, tmp_path):
    """Имя файла никак не связано с идентичностью: произвольное имя
    файла с явной идентичностью загружается корректно."""
    _write_valid(tmp_path, name="totally_unrelated_name.csv",
                 rows=synthetic_rows(2))
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="totally_unrelated_name.csv")
    dataset = source.load([spec])
    assert dataset.bars(FIGI_A)[0].figi == FIGI_A
    assert dataset.bars(FIGI_A)[0].ticker == TICKER_A


def test_bad_declared_interval_rejected(source, tmp_path):
    _write_valid(tmp_path)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    with pytest.raises(DataSourceIdentityError):
        source.load([spec], declared_interval="not valid interval!")


# --- fail-closed без частичного результата ----------------------------------------------


def test_one_corrupted_file_rejects_whole_dataset(source, tmp_path):
    """Повреждение ОДНОГО файла не даёт частично успешного Dataset
    (ТЗ §4.3); ошибка локализует файл и строку."""
    write_csv(tmp_path / "a.csv", rows=synthetic_rows(3))
    rows_b = synthetic_rows(2)
    rows_b.append("2026-01-05T10:35:00Z,not_a_number,2.0,0.5,1.5,10")
    write_csv(tmp_path / "b.csv", rows=rows_b)
    specs = [
        make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                  filename="a.csv"),
        make_spec(tmp_path, figi=FIGI_B, ticker=TICKER_B,
                  filename="b.csv"),
    ]
    with pytest.raises(DataSourceRecordError) as err:
        source.load(specs)
    assert err.value.source_name == "b.csv"
    assert err.value.line_number == 4
    assert err.value.figi == FIGI_B
    assert err.value.reason_code == "invalid_number"


def test_unknown_instrument_accessor_rejected(source, tmp_path):
    _write_valid(tmp_path)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="ok.csv")
    dataset = source.load([spec])
    with pytest.raises(HistoricalDataSourceError) as err:
        dataset.bars("BBG999999999")
    assert err.value.reason_code == "unknown_instrument"
