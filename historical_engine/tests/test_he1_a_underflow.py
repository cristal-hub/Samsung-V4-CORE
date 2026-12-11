# historical_engine/tests/test_he1_a_underflow.py
# SAMSUNG V4 — HISTORICAL ENGINE, TASK HE-1-A. FLOAT UNDERFLOW GUARD.
#
# Адресная коррекция числового parser (_parse_number) в
# historical_engine/data_source.py. Проверяются:
#   A. Underflow: исходно ненулевое десятичное значение, результат
#      float() которого равен 0.0/-0.0 (например, "1e-9999") —
#      типизированный отказ DataSourceRecordError с
#      reason_code="float_underflow"; ноль в любом представлении
#      ("0", "0.0", "-0.0", "-0", "0e-9999", "000.00") — допустим
#      там, где он разрешён существующим контрактом (volume >= 0);
#      настоящее нулевое значение НЕ считается underflow и доходит
#      до ПРИНЯТОГО валидатора H.3 без изменений.
#   B. Обычные представимые значения продолжают приниматься:
#      1e-10, 1e10, 0.000001, минимальный положительный субнормальный
#      float ("5e-324"), значения на границе округления вверх
#      ("2.5e-324"), обычные OHLCV из существующих fixtures.
#   C. Прежние запреты parser НЕ ослаблены: NaN/Inf/пустые значения/
#      пробелы/подчёркивания/запятая/знак '+'/bool-подмена/
#      переполнение до inf — те же reason_code, что и до коррекции.
#   D. Fail-closed: underflow хотя бы одного поля ОДНОГО файла
#      отклоняет весь Dataset; частично загруженный Dataset не
#      возвращается; ошибка локализует файл, строку, FIGI и поле.
#
# Архитектура НЕ меняется: проверяется только результат float()
# против исходной десятичной строки. Никаких округлений,
# масштабирования, подмен минимальным float и исправления данных.
# Все данные синтетические, во временных каталогах (ТЗ HE-1 §8).

import math

import pytest

from historical_engine.data_source import DataSourceRecordError

from conftest import (
    FIGI_A,
    FIGI_B,
    HEADER,
    TICKER_A,
    TICKER_B,
    make_spec,
    synthetic_rows,
    write_csv,
)

TS0 = "2026-01-05T10:00:00Z"
TS1 = "2026-01-05T10:05:00Z"
TS2 = "2026-01-05T10:10:00Z"

UNDERFLOW_REASON = "float_underflow"


def _expect_record_error(source, tmp_path, *, rows, filename="uflow.csv"):
    """Загружает одно-строчный синтетический файл и возвращает ошибку."""
    path = tmp_path / filename
    write_csv(path, rows=rows)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename=filename)
    with pytest.raises(DataSourceRecordError) as err:
        source.load([spec])
    return err.value


def _load_single(source, tmp_path, *, rows, filename="uflow.csv"):
    path = tmp_path / filename
    write_csv(path, rows=rows)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename=filename)
    return source.load([spec])


# --- A. Underflow: типизированный отказ ---------------------------------------


def test_underflow_positive_exponent_negatives_open(source, tmp_path):
    """1e-9999 — ненулевое десятичное значение; float -> 0.0 — отказ."""
    rows = [f"{TS0},1e-9999,102.0,99.0,101.0,1000.0"]
    err = _expect_record_error(source, tmp_path, rows=rows)
    assert err.reason_code == UNDERFLOW_REASON
    assert err.line_number == 2
    assert err.figi == FIGI_A
    assert err.source_name == "uflow.csv"
    message = str(err)
    assert "uflow.csv:2:open" in message      # файл:строка:поле
    assert FIGI_A in message                  # FIGI в тексте ошибки
    assert "1e-9999" in message               # исходное значение


def test_underflow_negative_value_open(source, tmp_path):
    """-1e-9999 -> float -0.0 — отказ (нулевое значение после
    преобразования при исходно ненулевой строке)."""
    rows = [f"{TS0},-1e-9999,102.0,99.0,101.0,1000.0"]
    err = _expect_record_error(source, tmp_path, rows=rows)
    assert err.reason_code == UNDERFLOW_REASON
    assert err.line_number == 2
    assert err.figi == FIGI_A


def test_underflow_volume_field(source, tmp_path):
    """Underflow в volume: 1e-9999 -> 0.0, которое H.3 приняло бы как
    валидный неотрицательный объём — молчаливая потеря значения
    запрещена, отказ обязан сработать ДО валидатора H.3."""
    rows = [f"{TS0},100.0,102.0,99.0,101.0,1e-9999"]
    err = _expect_record_error(source, tmp_path, rows=rows)
    assert err.reason_code == UNDERFLOW_REASON
    assert "uflow.csv:2:volume" in str(err)


def test_underflow_negative_volume_field(source, tmp_path):
    """-1e-9999 в volume -> -0.0: отказ (исходно ненулевое значение)."""
    rows = [f"{TS0},100.0,102.0,99.0,101.0,-1e-9999"]
    err = _expect_record_error(source, tmp_path, rows=rows)
    assert err.reason_code == UNDERFLOW_REASON


@pytest.mark.parametrize("column,value", [
    ("open", "1e-9999"),
    ("high", "1e-9999"),
    ("low", "1e-9999"),
    ("close", "1e-9999"),
    ("volume", "1e-9999"),
])
def test_underflow_detected_in_every_numeric_field(source, tmp_path,
                                                   column, value):
    """Guard действует на ВСЕ числовые поля (единый parser)."""
    numbers = {"open": "100.0", "high": "102.0", "low": "99.0",
               "close": "101.0", "volume": "1000.0"}
    numbers[column] = value
    rows = [f"{TS0},{numbers['open']},{numbers['high']},{numbers['low']},"
            f"{numbers['close']},{numbers['volume']}"]
    err = _expect_record_error(source, tmp_path, rows=rows)
    assert err.reason_code == UNDERFLOW_REASON
    assert f":{column}" in str(err)


def test_underflow_boundary_rounds_to_zero(source, tmp_path):
    """Граничный случай IEEE-754: "2e-324" меньше половины минимального
    субнормального и округляется float() до 0.0 — отказ."""
    rows = [f"{TS0},100.0,102.0,99.0,101.0,2e-324"]
    err = _expect_record_error(source, tmp_path, rows=rows)
    assert err.reason_code == UNDERFLOW_REASON
    assert "2e-324" in str(err)


def test_underflow_uppercase_exponent_rejected(source, tmp_path):
    """Форма с верхним регистром экспоненты разбирается той же
    логикой: 1E-9999 -> 0.0 — отказ."""
    rows = [f"{TS0},100.0,102.0,99.0,101.0,1E-9999"]
    err = _expect_record_error(source, tmp_path, rows=rows)
    assert err.reason_code == UNDERFLOW_REASON


def test_underflow_localized_to_exact_line(source, tmp_path):
    """Underflow в строке 3 из 3 — локализация по номеру строки."""
    rows = [f"{TS0},100.0,102.0,99.0,101.0,1000.0",
            f"{TS1},100.5,102.5,99.5,101.5,1010.0",
            f"{TS2},1e-9999,102.0,99.0,101.0,1020.0"]
    err = _expect_record_error(source, tmp_path, rows=rows)
    assert err.reason_code == UNDERFLOW_REASON
    assert err.line_number == 4  # заголовок — строка 1


def test_underflow_error_message_carries_line_number_in_text(source,
                                                             tmp_path):
    """Текст ошибки содержит файл, номер строки и имя поля (ТЗ HE-1-A
    §3.7); FIGI — и в атрибуте, и в тексте."""
    rows = [f"{TS0},1e-9999,102.0,99.0,101.0,1000.0"]
    err = _expect_record_error(source, tmp_path, rows=rows,
                               filename="data_src.csv")
    message = str(err)
    assert "data_src.csv:2:open" in message
    assert err.source_name == "data_src.csv"
    assert err.figi == FIGI_A
    assert err.line_number == 2


# --- A. Ноль в любом представлении НЕ считается underflow ----------------------


@pytest.mark.parametrize("zero_value", ["0", "0.0", "-0.0", "-0",
                                        "0e-9999", "000.00"])
def test_zero_representations_in_volume_accepted(source, tmp_path,
                                                 zero_value):
    """Ноль (включая отрицательный ноль и ноль с абсурдной экспонентой)
    — genuine нулевое значение, НЕ underflow; существующий контракт
    (volume >= 0 у H.3) разрешает его."""
    rows = [f"{TS0},100.0,102.0,99.0,101.0,{zero_value}"]
    dataset = _load_single(source, tmp_path, rows=rows)
    bar = dataset.bars(FIGI_A)[0]
    assert bar.volume == 0.0
    if zero_value.startswith("-"):
        # отрицательный ноль сохраняется КАК ЕСТЬ (без изменений)
        assert math.copysign(1.0, bar.volume) == -1.0
    else:
        assert math.copysign(1.0, bar.volume) == 1.0


def test_genuine_zero_price_reaches_h3_validator_unchanged(source,
                                                           tmp_path):
    """Настоящий ноль в цене НЕ подменяется и НЕ считается underflow:
    он доходит до ПРИНЯТОГО валидатора H.3, который отклоняет его как
    неположительную цену (прежнее поведение, прежний reason_code)."""
    rows = [f"{TS0},0,102.0,99.0,101.0,1000.0"]
    err = _expect_record_error(source, tmp_path, rows=rows)
    assert err.reason_code == "h3_bar_validation_failed"


# --- B. Обычные представимые значения продолжают приниматься --------------------


def test_tiny_representable_price_1e_minus10_accepted(source, tmp_path):
    rows = [f"{TS0},1e-10,2.0,1e-10,1.0,10.0"]
    dataset = _load_single(source, tmp_path, rows=rows)
    bar = dataset.bars(FIGI_A)[0]
    assert bar.open == 1e-10
    assert bar.open > 0.0


def test_large_value_1e10_accepted_exact(source, tmp_path):
    rows = [f"{TS0},1e10,1e10,1e10,1e10,10.0"]
    dataset = _load_single(source, tmp_path, rows=rows)
    bar = dataset.bars(FIGI_A)[0]
    assert bar.open == 1e10
    assert bar.close == 1e10


def test_small_decimal_0_000001_accepted(source, tmp_path):
    rows = [f"{TS0},0.000001,2.0,0.000001,1.0,10.0"]
    dataset = _load_single(source, tmp_path, rows=rows)
    bar = dataset.bars(FIGI_A)[0]
    assert bar.open == 0.000001


def test_min_positive_subnormal_accepted(source, tmp_path):
    """Минимальное ПОЛОЖИТЕЛЬНОЕ представимое значение float
    ("5e-324" -> минимальный субнормальный) НЕ отклоняется: guard
    узкий и не отбрасывает представимые значения."""
    rows = [f"{TS0},5e-324,2.0,5e-324,1.0,10.0"]
    dataset = _load_single(source, tmp_path, rows=rows)
    bar = dataset.bars(FIGI_A)[0]
    assert bar.open == 5e-324
    assert bar.open > 0.0


def test_boundary_rounding_up_to_subnormal_accepted(source, tmp_path):
    """"2.5e-324" округляется float() вверх до минимального
    субнормального (НЕ до нуля) — значение сохранено, принимается."""
    rows = [f"{TS0},2.5e-324,2.0,2.5e-324,1.0,10.0"]
    dataset = _load_single(source, tmp_path, rows=rows)
    bar = dataset.bars(FIGI_A)[0]
    assert bar.open == 5e-324
    assert bar.open > 0.0


def test_subnormal_volume_1e_minus320_accepted(source, tmp_path):
    rows = [f"{TS0},100.0,102.0,99.0,101.0,1e-320"]
    dataset = _load_single(source, tmp_path, rows=rows)
    assert dataset.bars(FIGI_A)[0].volume == 1e-320


def test_existing_fixtures_continue_to_load(source, tmp_path):
    """Обычные OHLCV значения из существующих fixtures продолжают
    приниматься без изменений."""
    rows = synthetic_rows(4)
    dataset = _load_single(source, tmp_path, rows=rows,
                           filename="ok.csv")
    bars = dataset.bars(FIGI_A)
    assert len(bars) == 4
    assert bars[0].open == 100.0
    assert bars[0].volume == 1000.0
    assert bars[3].close == 102.5  # open(3)=101.5, close=open+1


# --- C. Прежние запреты parser НЕ ослаблены -------------------------------------


@pytest.mark.parametrize("bad_value", ["12,5", " 12.5", "1_000", "+5",
                                       ".5", "12.", "", "nan", "inf",
                                       "true"])
def test_parser_restriction_invalid_number_unchanged(source, tmp_path,
                                                     bad_value):
    """Формы, отклонявшиеся shape-проверкой ДО коррекции, отклоняются
    с тем же reason_code='invalid_number' (не float_underflow).
    Значение в кавычках: запятая внутри ОДНОЙ ячейки."""
    rows = [f'{TS0},"{bad_value}",102.0,99.0,101.0,1000.0']
    err = _expect_record_error(source, tmp_path, rows=rows,
                               filename="strict.csv")
    assert err.reason_code == "invalid_number"


def test_parser_restriction_overflow_to_inf_unchanged(source, tmp_path):
    """Переполнение до inf — прежний отказ non_finite_number."""
    rows = [f"{TS0},100.0,102.0,99.0,101.0,1e999"]
    err = _expect_record_error(source, tmp_path, rows=rows,
                               filename="strict.csv")
    assert err.reason_code == "non_finite_number"


def test_parser_restriction_bool_substitution_unchanged(source, tmp_path):
    rows = [f"{TS0},True,102.0,99.0,101.0,1000.0"]
    err = _expect_record_error(source, tmp_path, rows=rows,
                               filename="strict.csv")
    assert err.reason_code == "invalid_number"


# --- D. Fail-closed: частичного Dataset не существует ----------------------------


def test_underflow_in_one_file_rejects_whole_dataset(source, tmp_path):
    """Underflow в ОДНОМ файле из двух -> весь Dataset НЕ загружается;
    ошибка локализует плохой файл, FIGI, строку и поле; частично
    загруженный Dataset не возвращается (ТЗ HE-1-A §4.D)."""
    write_csv(tmp_path / "a.csv", rows=synthetic_rows(3))
    rows_b = synthetic_rows(3)
    rows_b.append(f"{TS2},100.0,102.0,99.0,101.0,1e-9999")
    write_csv(tmp_path / "b.csv", rows=rows_b)
    specs = [
        make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                  filename="a.csv"),
        make_spec(tmp_path, figi=FIGI_B, ticker=TICKER_B,
                  filename="b.csv"),
    ]
    with pytest.raises(DataSourceRecordError) as err:
        source.load(specs)
    assert err.value.reason_code == UNDERFLOW_REASON
    assert err.value.source_name == "b.csv"
    assert err.value.figi == FIGI_B
    assert err.value.line_number == 5
    assert "1e-9999" in str(err.value)


def test_underflow_in_first_instrument_named_in_error(source, tmp_path):
    """Underflow в ПЕРВОМ (канонически) инструменте — отказ называет
    его; второй файл не спасает набор (fail-closed)."""
    write_csv(tmp_path / "a.csv",
              rows=[f"{TS0},1e-9999,102.0,99.0,101.0,1000.0"])
    write_csv(tmp_path / "b.csv", rows=synthetic_rows(3))
    specs = [
        make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                  filename="a.csv"),
        make_spec(tmp_path, figi=FIGI_B, ticker=TICKER_B,
                  filename="b.csv"),
    ]
    with pytest.raises(DataSourceRecordError) as err:
        source.load(specs)
    assert err.value.reason_code == UNDERFLOW_REASON
    assert err.value.source_name == "a.csv"
    assert err.value.figi == FIGI_A
    assert err.value.line_number == 2


def test_header_only_file_with_underflow_prefix_has_no_dataset(source,
                                                               tmp_path):
    """Ошибка underflow — класс DataSourceRecordError (подкласс базы
    HistoricalDataSourceError); Dataset как результат не существует."""
    from historical_engine.data_source import HistoricalDataSourceError
    rows = [f"{TS0},1e-9999,102.0,99.0,101.0,1000.0"]
    path = tmp_path / "typed.csv"
    write_csv(path, header=HEADER, rows=rows)
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="typed.csv")
    with pytest.raises(HistoricalDataSourceError) as err:
        source.load([spec])
    assert isinstance(err.value, DataSourceRecordError)
    assert err.value.reason_code == UNDERFLOW_REASON


# --- HE-1-B: Unicode-десятичные нули и ненулевые значения -----------------------
#
# _NUMBER_SHAPE допускает через \d ЛЮБЫЕ Unicode-десятичные цифры
# (категория Nd), и float() принимает их равнозначно ASCII (например,
# float("٠") == 0.0, float("١e-9999") == 0.0). Нулевость мантиссы
# обязана определяться ЧИСЛОВЫМ значением цифры, а не несовпадением с
# ASCII-символом "0". Проверяется публичный путь загрузки
# (HistoricalDataSource.load), не только закрытый помощник.

# Нулевые и одинарные цифры четырёх алфавитных семейств Nd (все
# допускаются текущей _NUMBER_SHAPE; проверяется точная эквивалентность
# unicodedata.decimal и \d):
UNICODE_ZERO_FAMILIES = ["٠", "०", "০", "０"]        # арабско-индийские,
# деванагари, бенгальские, полноширинные
UNICODE_ONE_FAMILIES = ["١", "१", "১", "１"]


@pytest.mark.parametrize("zero_char", UNICODE_ZERO_FAMILIES)
def test_he1_b_unicode_zero_volume_accepted(source, tmp_path, zero_char):
    """Unicode-ноль (например, '٠') — genuine нулевое значение:
    float(zero_char) == 0.0 и helper классифицирует его как ноль —
    НЕ underflow, объём принимается."""
    rows = [f"{TS0},100.0,102.0,99.0,101.0,{zero_char}"]
    dataset = _load_single(source, tmp_path, rows=rows)
    bar = dataset.bars(FIGI_A)[0]
    assert bar.volume == 0.0
    assert math.copysign(1.0, bar.volume) == 1.0


@pytest.mark.parametrize("zero_char", UNICODE_ZERO_FAMILIES)
def test_he1_b_unicode_zero_with_fraction_and_exponent_accepted(
        source, tmp_path, zero_char):
    """'٠.٠' и '٠e-9999' — нулевая мантисса в Unicode-цифрах:
    НЕ underflow, принимаются как ноль."""
    for value in (f"{zero_char}.{zero_char}", f"{zero_char}e-9999"):
        rows = [f"{TS0},100.0,102.0,99.0,101.0,{value}"]
        dataset = _load_single(source, tmp_path, rows=rows)
        assert dataset.bars(FIGI_A)[0].volume == 0.0


@pytest.mark.parametrize("zero_char", UNICODE_ZERO_FAMILIES)
def test_he1_b_unicode_negative_zero_accepted(source, tmp_path,
                                              zero_char):
    """'-٠.٠' — отрицательный Unicode-ноль: НЕ underflow, существующий
    контракт volume >= 0 допускает его; знак сохраняется как есть."""
    rows = [f"{TS0},100.0,102.0,99.0,101.0,-{zero_char}.{zero_char}"]
    dataset = _load_single(source, tmp_path, rows=rows)
    bar = dataset.bars(FIGI_A)[0]
    assert bar.volume == 0.0
    assert math.copysign(1.0, bar.volume) == -1.0


def test_he1_b_unicode_zero_price_reaches_h3_validator_unchanged(
        source, tmp_path):
    """Настоящий нулевой price в Unicode-цифрах НЕ считается underflow
    и доходит до ПРИНЯТОГО валидатора H.3 без изменений (прежний
    reason_code неположительной цены)."""
    rows = [f"{TS0},٠,102.0,99.0,101.0,1000.0"]
    err = _expect_record_error(source, tmp_path, rows=rows)
    assert err.reason_code == "h3_bar_validation_failed"


@pytest.mark.parametrize("one_char", UNICODE_ONE_FAMILIES)
def test_he1_b_unicode_nonzero_underflow_rejected(source, tmp_path,
                                                  one_char):
    """Unicode-ненулевое значение, исчезающее при float-конверсии
    (например, '١e-9999' -> 0.0), — типизированный отказ
    float_underflow с локализацией."""
    rows = [f"{TS0},{one_char}e-9999,102.0,99.0,101.0,1000.0"]
    err = _expect_record_error(source, tmp_path, rows=rows)
    assert err.reason_code == UNDERFLOW_REASON
    assert err.line_number == 2
    assert err.figi == FIGI_A
    message = str(err)
    assert "uflow.csv:2:open" in message
    assert f"{one_char}e-9999" in message


@pytest.mark.parametrize("one_char", UNICODE_ONE_FAMILIES)
def test_he1_b_unicode_negative_nonzero_underflow_rejected(
        source, tmp_path, one_char):
    """'-١e-9999' -> float -0.0: отказ float_underflow."""
    rows = [f"{TS0},-{one_char}e-9999,102.0,99.0,101.0,1000.0"]
    err = _expect_record_error(source, tmp_path, rows=rows)
    assert err.reason_code == UNDERFLOW_REASON


@pytest.mark.parametrize("one_char", UNICODE_ONE_FAMILIES)
def test_he1_b_unicode_nonzero_volume_underflow_rejected(
        source, tmp_path, one_char):
    """Unicode-ненулевое значение в volume, которое H.3 принял бы как
    «неотрицательный объём 0.0», — молчаливая потеря запрещена:
    отказ ДО валидатора H.3."""
    rows = [f"{TS0},100.0,102.0,99.0,101.0,{one_char}e-9999"]
    err = _expect_record_error(source, tmp_path, rows=rows)
    assert err.reason_code == UNDERFLOW_REASON
    assert "uflow.csv:2:volume" in str(err)


def test_he1_b_mixed_ascii_and_unicode_nonzero_underflow_rejected(
        source, tmp_path):
    """Смешанная мантисса '1٠e-9999' (ASCII '1' + Unicode '٠') —
    ненулевое значение (единичный разряд): float -> 0.0 — отказ."""
    rows = [f"{TS0},100.0,102.0,99.0,101.0,1٠e-9999"]
    err = _expect_record_error(source, tmp_path, rows=rows)
    assert err.reason_code == UNDERFLOW_REASON


def test_he1_b_unicode_nonzero_representable_value_accepted(
        source, tmp_path):
    """Unicode-ненулевое ПРЕДСТАВИМОЕ значение ('１e10' -> 10000000000.0,
    '١.١' -> 1.1) принимается: guard не отклоняет представимые значения
    только из-за Unicode-цифр."""
    rows = [f"{TS0},１e10,１e10,１e10,１e10,١.١"]
    dataset = _load_single(source, tmp_path, rows=rows)
    bar = dataset.bars(FIGI_A)[0]
    assert bar.open == 1e10
    assert bar.close == 1e10
    assert bar.volume == 1.1


@pytest.mark.parametrize("bad_value", ["٢,٥", " ٢.٥", "١_٠٠٠", "٥e،",
                                       "true", "نان"])
def test_he1_b_unicode_restrictions_unchanged(source, tmp_path,
                                              bad_value):
    """Прежние запреты parser не ослаблены и для Unicode-значений:
    формы вне _NUMBER_SHAPE отклоняются прежним invalid_number
    (не float_underflow); подмена bool не допускается."""
    rows = [f'{TS0},"{bad_value}",102.0,99.0,101.0,1000.0']
    err = _expect_record_error(source, tmp_path, rows=rows,
                               filename="strict.csv")
    assert err.reason_code == "invalid_number"


# --- HE-1-B: ASCII-поведение HE-1-A сохранено (точная сверка) -------------------


@pytest.mark.parametrize("zero_value", ["0", "0.0", "-0.0", "0e-9999"])
def test_he1_b_ascii_zero_still_not_underflow(source, tmp_path,
                                              zero_value):
    """ASCII-ноль любого представления — прежнее поведение: НЕ
    underflow (принимается в volume)."""
    rows = [f"{TS0},100.0,102.0,99.0,101.0,{zero_value}"]
    dataset = _load_single(source, tmp_path, rows=rows,
                           filename="ascii.csv")
    assert dataset.bars(FIGI_A)[0].volume == 0.0


@pytest.mark.parametrize("underflow_value", ["1e-9999", "-1e-9999"])
def test_he1_b_ascii_underflow_still_rejected(source, tmp_path,
                                              underflow_value):
    """ASCII-ненулевые значения, исчезающие при float-конверсии, —
    прежний отказ float_underflow."""
    rows = [f"{TS0},{underflow_value},102.0,99.0,101.0,1000.0"]
    err = _expect_record_error(source, tmp_path, rows=rows,
                               filename="ascii.csv")
    assert err.reason_code == UNDERFLOW_REASON


@pytest.mark.parametrize("normal_value,field", [
    ("1e-10", "open"), ("1e10", "high"), ("0.000001", "close"),
    ("5e-324", "volume"),
])
def test_he1_b_ascii_representable_values_still_accepted(
        source, tmp_path, normal_value, field):
    """Обычные представимые значения продолжают приниматься (ТЗ HE-1-B
    §4 C): значения подставляются в поле с соблюдением геометрии OHLC."""
    numbers = {"open": "100.0", "high": "102.0", "low": "99.0",
               "close": "101.0", "volume": "1000.0"}
    if field == "open":
        numbers.update(open=normal_value, high="2.0", low=normal_value,
                       close="1.0")
    elif field == "high":
        numbers.update(high=normal_value)
    elif field == "close":
        numbers.update(open=normal_value, low=normal_value,
                       close=normal_value)
    else:
        numbers.update(volume=normal_value)
    rows = [f"{TS0},{numbers['open']},{numbers['high']},{numbers['low']},"
            f"{numbers['close']},{numbers['volume']}"]
    dataset = _load_single(source, tmp_path, rows=rows,
                           filename="ascii.csv")
    bar = dataset.bars(FIGI_A)[0]
    assert getattr(bar, field) == float(normal_value)


def test_he1_b_helper_digit_value_matches_unicodedata_decimal():
    """Эквивалентность способа определения нулевости мантиссы
    (int(ch) для одного символа) классу \\d / unicodedata.decimal:
    * для символов с decimal-свойством (категория Nd — класс \\d в
      _NUMBER_SHAPE) значения совпадают;
    * для символов вне класса ('.', '-', надстрочные '²', дроби '½',
      римские 'Ⅻ' и пр.) — «не цифра» в обоих случаях (int даёт
      ValueError, unicodedata.decimal(ch, None) даёт None);
    * для полных строк нулевость == отсутствие цифр со значением != 0.
    Тем самым исключён и ловушка str.isdigit(): '²'.isdigit() равно
    True, но '²' не входит в \\d и в decimal-класс, и helper обязан
    давать False. Проверка синтаксиса _NUMBER_SHAPE не менялась."""
    import unicodedata
    from historical_engine.data_source import _decimal_text_is_nonzero
    samples = ["0", "1", "5", "9", ".", "-", "e", "E", "²", "½", "Ⅻ",
               "٠", "١", "٩", "٠", "२", "९", "০", "১", "０", "１", "٣"]
    for ch in samples:
        expected = unicodedata.decimal(ch, None)
        helper_result = _decimal_text_is_nonzero(ch)
        assert helper_result == (expected is not None and expected != 0), \
            f"{ch!r}: helper={helper_result}, decimal={expected}"
    full_strings = ["٠.٠", "0.0", "-٠.٠", "١e5", "1٠٠", "-٩", "０.０",
                    "०e-9999", "12.34", "-1e-9999"]
    for s in full_strings:
        # экспонента не влияет на нулевость десятичного значения
        # (0 * 10^k == 0; задокументированное правило helper'а), поэтому
        # независимая эталонная проверка тоже смотрит только мантиссу
        mantissa = s.split("e")[0].split("E")[0]
        expected_nonzero = any(
            unicodedata.decimal(ch, None) not in (None, 0)
            for ch in mantissa)
        assert _decimal_text_is_nonzero(s) == expected_nonzero, \
            f"{s!r}: helper={_decimal_text_is_nonzero(s)}"


def test_he1_b_superscript_like_digits_still_outside_shape(source,
                                                           tmp_path):
    """Символы с isdigit()==True, но БЕЗ decimal-свойства ('²' —
    надстрочная двойка), не входят в \\d _NUMBER_SHAPE: parser
    отклоняет их прежним invalid_number (helper их никогда не видит,
    т.к. shape-проверка срабатывает раньше)."""
    rows = [f"{TS0},100.0,102.0,99.0,101.0,²"]
    err = _expect_record_error(source, tmp_path, rows=rows)
    assert err.reason_code == "invalid_number"
