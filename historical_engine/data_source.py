# historical_engine/data_source.py
# SAMSUNG V4 — NEW STRATEGY ENGINE. HISTORICAL ENGINE, TASK HE-1.
# HistoricalDataSource — безопасное чтение и СТРОГАЯ проверка подготовленных
# исторических CSV-файлов (MOEX Historical Lab, 5-минутные бары).
#
# РЕЖИМ ПРОЕКТА: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC
# EXECUTION ACTIVATION / STRATEGY LOGIC: UNCHANGED / NO THRESHOLD IS
# OPTIMIZED / NO FILTER IS INSTALLED.
#
# КОНТРАКТ (ТЗ HE-1 §3, §4; архитектура HE-0 §4.3.A):
#   * источник ТОЛЬКО читает файлы, явно переданные владельцем;
#   * исходные файлы не изменяются; промежуточные CSV/кэши/копии не
#     создаются; произвольные директории не обходятся; окружение не
#     читается; никаких жёстко прописанных локальных путей;
#   * НИКАКИХ автоматических исправлений данных: плохие строки не
#     удаляются и не «чинятся», пропуски свечей не подставляются,
#     метки времени не сдвигаются (в том числе на ±5 минут), цены не
#     округляются и не масштабируются, OHLC-геометрия не исправляется,
#     порядок строк НЕ сортируется — он ПРОВЕРЯЕТСЯ;
#   * пропуск пятиминутного интервала НЕ считается ошибкой: торговые
#     сессии и календарные перерывы допустимы (проверок календаря нет);
#   * один файл не прошедший валидацию -> весь Dataset НЕ загружен
#     (fail-closed, частичного успешного результата не существует);
#   * окончательный валидатор свечи — ПРИНЯТАЯ функция H.3
#     validate_bar_payload; окончательный контроль совместимости
#     времени — ПРИНЯТАЯ функция H.3 parse_event_time (после
#     нормализации в канонический UTC-вид). Ничего из этого не
#     дублируется своей логикой.
#
# ФОРМАТ CSV V1 (ТЗ HE-1 §3.2):
#   обязательные колонки: time,open,high,low,close,volume
#   необязательная колонка: is_complete
#   неизвестные колонки, дубликаты колонок, отсутствующие обязательные
#   — отказ (fail-closed), не «тихое игнорирование».
#   Порядок колонок не фиксируется (заголовки именованные); BOM не
#   снимается (строка "\ufefftime" станет неизвестной колонкой — отказ);
#   кодировка — строго UTF-8; пустые строки данных — отказ.
#
# ВРЕМЯ (ТЗ HE-1 §3.3):
#   принимаются ТОЛЬКО валидные ISO-8601 метки с ЯВНЫМ UTC ("Z") или
#   ЯВНЫМ числовым смещением (+HH:MM); naive-метки автоматически UTC
#   НЕ считаются (отказ); дробная часть — 1..6 цифр (как в принятой
#   H.2/H.3 конвенции); нормализация — перевод мгновения в UTC БЕЗ
#   изменения смысла метки, канонический вид
#   "YYYY-MM-DDTHH:MM:SS[.ffffff]Z" (совместим с H.3 parse_event_time,
#   что перепроверяется принятым парсером на каждой метке);
#   внутри каждого инструмента время строго возрастает; дубликаты и
#   движение назад — отказ с номером строки и инструментом.
#
# ЧИСЛА (ТЗ HE-1 §3.4):
#   строгий конечный десятичный разбор: NaN/Inf/пустые значения/
#   bool-подмена/подчёркивания/пробелы/запятая как десятичный разделитель
#   запрещены; переполнение до inf — отказ.
#   HE-1-A (адресная коррекция): underflow запрещён — исходно НЕнулевое
#   десятичное значение (например, "1e-9999"), результат float которого
#   равен 0.0/-0.0, — типизированный отказ float_underflow; молчаливая
#   подмена ненулевого значения нулём недопустима. Ноль в любом
#   представлении ("0", "0.0", "-0.0", "0e-9999") — НЕ underflow.
#   HE-1-B (адресная коррекция): _NUMBER_SHAPE допускает через \d ЛЮБЫЕ
#   Unicode-десятичные цифры (категория Nd), и float() принимает их
#   равнозначно ASCII; нулевость мантиссы определяется ЧИСЛОВЫМ значением
#   каждой цифры (int(ch): для одного символа Nd-класса — значение цифры,
#   для остальных — ValueError; эквивалентно unicodedata.decimal, что
#   проверено тестами HE-1-B), поэтому Unicode-ноль
#   (например, "٠", "٠.٠", "-٠.٠", "٠e-9999") — НЕ underflow, а
#   Unicode-ненулевое значение (например, "١e-9999") — underflow.
#
# is_complete (ТЗ HE-1 §3.5):
#   закрытое множество значений: ровно "true"/"false" (в нижнем
#   регистре, без пробелов); is_complete=false — ТИПИЗИРОВАННАЯ ОШИБКА с
#   номером строки (не тихое удаление и не пропуск в выдачу); выдаются
#   только явно завершённые свечи; отсутствие колонки допустимо и
#   отражается в метаданных набора (completeness_field_status).
#
# ИДЕНТИЧНОСТЬ ИНСТРУМЕНТА (ТЗ HE-1 §3.1):
#   явно передаётся владельцем (InstrumentFileSpec: FIGI + ticker
#   + опциональный UID + путь к CSV); НИЧЕГО не выводится из имени
#   файла; повторная идентичность (тот же FIGI / та же пара
#   ticker+uid / тот же путь) — отказ.
#
# ДЕТЕРМИНИЗМ (ТЗ HE-1 §4.2):
#   * одинаковый файл -> побитово одинаковый список баров;
#   * SHA-256 каждого прочитанного файла (по байтам) и общий
#     детерминированный dataset SHA-256 (canonical_sha256 H.2);
#   * dataset-хеш НЕ зависит от абсолютного пути файла; порядок файлов
#     канонический (сортировка по FIGI); изменение хотя бы одного байта
#     исходного файла меняет file-хеш и итоговый dataset-хеш;
#   * хронология баров сохраняется КАК В ФАЙЛЕ (проверенная), не
#     пересортировывается.
#
# HE-1 НЕ ДЕЛАЕТ (ТЗ §6): RuntimeEvent, HistoricalEventDriver,
# InMemoryBarSource-интеграцию, DecisionEngine, RiskGate, VPM,
# ExecutionEngine, virtual fills, комиссии, PnL, equity, drawdown,
# TOP-10, динамический universe, стратегии, backtest, оптимизацию,
# сохранение результатов прогона, resume/recovery.
#
# БЕЗОПАСНОСТЬ: только stdlib + принятые публичные API H.2
# (validators.canonical.canonical_sha256) и H.3
# (strategy_runtime.events.parse_event_time / validate_bar_payload);
# никаких сетевых/брокерских операций; никаких часов и случайности;
# никаких записей файлов.

from __future__ import annotations

import csv
import hashlib
import math
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePath
from typing import Mapping, Optional, Sequence

from validators.canonical import canonical_sha256
from strategy_runtime.events import parse_event_time, validate_bar_payload
from strategy_runtime.errors import InvalidEvent

__all__ = [
    "HistoricalDataSourceError",
    "DataSourceIdentityError",
    "DataSourceFileError",
    "DataSourceSchemaError",
    "DataSourceRecordError",
    "InstrumentFileSpec",
    "HistoricalBar",
    "HistoricalInstrumentManifestEntry",
    "HistoricalDatasetManifest",
    "HistoricalDataset",
    "HistoricalDataSource",
    "DATASET_MANIFEST_SCHEMA_VERSION",
]

# --- константы формата V1 -----------------------------------------------------

DATASET_MANIFEST_SCHEMA_VERSION = "samsung_v4_he1_dataset_manifest_v1"

# Обязательные колонки CSV (ТЗ HE-1 §3.2).
REQUIRED_COLUMNS = ("time", "open", "high", "low", "close", "volume")
# Необязательные колонки CSV (ровно одна; неизвестные — отказ).
OPTIONAL_COLUMNS = ("is_complete",)

# FIGI: 12 символов, первые два — буквы, последний — контрольная цифра.
# (Проверка формата; контрольная сумма FIGI здесь НЕ вычисляется —
# это не входит в ТЗ HE-1.)
_FIGI_PATTERN = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")

# ticker/uid: явная переданная идентичность; без пробелов, управляющих
# символов и разделителей путей; до 128 символов.
_IDENTITY_VALUE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")

# Заявленный интервал набора (если передан владельцем): короткая метка.
_DECLARED_INTERVAL_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,31}$")

# ISO-8601 с ЯВНОЙ зоной: UTC ("Z") или числовое смещение ±HH:MM;
# дробная часть секунд 1..6 цифр (конвенция принятой базы H.2/H.3).
_TIMESTAMP_SHAPE = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?(Z|[+-]\d{2}:\d{2})$")
# Naive-метка (без зоны) — распознаётся отдельно для точной диагностики
# (ТЗ §3.3: naive автоматически UTC не считается).
_NAIVE_TIMESTAMP_SHAPE = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?$")

# Строгое конечное десятичное число: без NaN/Inf/пробелов/подчёркиваний/
# запятой/знака "+" (отказ с диагностикой, не «тихий» разбор).
_NUMBER_SHAPE = re.compile(r"^-?\d+(\.\d+)?([eE][+-]?\d+)?$")

# is_complete: закрытое множество точных значений (ТЗ §3.5).
_IS_COMPLETE_VALUES = {"true": True, "false": False}


# --- типизированные ошибки HE-1 ------------------------------------------------

class HistoricalDataSourceError(Exception):
    """База типизированных ошибок HistoricalDataSource (fail-closed).

    reason_code — стабильный машинный код причины (диагностика/тесты);
    тексты сообщений могут уточняться, коды — закрытый перечень.
    """

    reason_code = "unspecified"

    def __init__(self, message: str, *,
                 reason_code: Optional[str] = None) -> None:
        super().__init__(message)
        if reason_code is not None:
            self.reason_code = reason_code


class DataSourceIdentityError(HistoricalDataSourceError):
    """Некорректная или дублирующая идентичность/список файлов (ТЗ §3.1)."""

    reason_code = "identity_error"


class DataSourceFileError(HistoricalDataSourceError):
    """Файл недоступен/не читается/не UTF-8 (уровень чтения)."""

    reason_code = "file_error"


class DataSourceSchemaError(HistoricalDataSourceError):
    """Схема CSV (заголовок) не соответствует формату V1 (ТЗ §3.2)."""

    reason_code = "schema_error"

    def __init__(self, message: str, *, source_name: Optional[str] = None,
                 reason_code: Optional[str] = None) -> None:
        super().__init__(message, reason_code=reason_code)
        self.source_name = source_name


class DataSourceRecordError(HistoricalDataSourceError):
    """Ошибка строки данных (число/время/is_complete/порядок/H.3-валидация).

    Несёт точную локализацию: имя файла, номер строки (физическая строка
    файла: заголовок — строка 1, первая строка данных — строка 2),
    идентичность инструмента. Dataset при этом НЕ загружается целиком
    (fail-closed, ТЗ §4.3).
    """

    reason_code = "record_error"

    def __init__(self, message: str, *, source_name: Optional[str] = None,
                 line_number: Optional[int] = None,
                 figi: Optional[str] = None,
                 reason_code: Optional[str] = None) -> None:
        super().__init__(message, reason_code=reason_code)
        self.source_name = source_name
        self.line_number = line_number
        self.figi = figi


# --- явная идентичность инструмента и файла -------------------------------------

@dataclass(frozen=True)
class InstrumentFileSpec:
    """Явная идентичность инструмента и путь к его CSV (ТЗ HE-1 §4).

    Ничего не выводится из имени файла: FIGI/ticker/UID передаёт
    владелец. Объект неизменяемый; валидация — в момент создания
    (некорректный spec не существует).
    """

    figi: str
    ticker: str
    csv_path: Path
    uid: Optional[str] = None

    def __post_init__(self) -> None:
        if not isinstance(self.figi, str) or \
                not _FIGI_PATTERN.match(self.figi):
            raise DataSourceIdentityError(
                "figi: ожидается строка формата FIGI (12 символов: две "
                "буквы, алфавитно-цифровые, контрольная цифра; "
                f"^[A-Z]{{2}}[A-Z0-9]{{9}}[0-9]$); получено "
                f"{self.figi!r}")
        if not isinstance(self.ticker, str) or \
                not _IDENTITY_VALUE_PATTERN.match(self.ticker):
            raise DataSourceIdentityError(
                "ticker: ожидается непустая строка до 128 символов без "
                f"пробелов/управляющих символов; получено {self.ticker!r}")
        if self.uid is not None:
            if not isinstance(self.uid, str) or \
                    not _IDENTITY_VALUE_PATTERN.match(self.uid):
                raise DataSourceIdentityError(
                    "uid: ожидается непустая строка до 128 символов без "
                    f"пробелов/управляющих символов или None; получено "
                    f"{self.uid!r}")
        if isinstance(self.csv_path, str):
            if not self.csv_path.strip():
                raise DataSourceIdentityError(
                    "csv_path: путь к CSV обязателен (явно передан "
                    "владельцем; никаких путей по умолчанию)")
            object.__setattr__(self, "csv_path", Path(self.csv_path))
        elif not isinstance(self.csv_path, (Path, PurePath)):
            raise DataSourceIdentityError(
                "csv_path: ожидается путь (str или pathlib.Path); "
                f"получено {type(self.csv_path).__name__}")

    @property
    def source_name(self) -> str:
        """Имя файла для диагностики (basename; в хеши не входит)."""
        return self.csv_path.name

    def identity_key(self) -> tuple:
        """Канонический ключ идентичности (figi, ticker, uid)."""
        return (self.figi, self.ticker, self.uid)


# --- нормализованная запись бара -------------------------------------------------

@dataclass(frozen=True)
class HistoricalBar:
    """Неизменяемая нормализованная запись бара (ТЗ HE-1 §4.1).

    Содержит ТОЛЬКО подтверждаемые исходными данными поля:
      * figi/ticker/uid — явная идентичность инструмента (из spec);
      * event_time — каноническая UTC-метка вида
        "YYYY-MM-DDTHH:MM:SS[.ffffff]Z" (нормализованное мгновение
        исходной метки; совместимо с H.3 parse_event_time — проверено
        принятым парсером при загрузке);
      * open/high/low/close/volume — значения как в файле (float без
        округления и масштабирования); OHLC-геометрия проверена
        принятой validate_bar_payload H.3;
      * is_complete_provided — была ли колонка is_complete в файле
        (выдаются только явно завершённые свечи; false — отказ);
      * source_name — имя файла (диагностика; в хеши не входит);
      * line_number — физическая строка файла (заголовок — 1);
      * raw_event_time — исходная строка метки без изменений
        (доказательство отсутствия сдвигов времени).
    """

    figi: str
    ticker: str
    uid: Optional[str]
    event_time: str
    open: float
    high: float
    low: float
    close: float
    volume: float
    is_complete_provided: bool
    source_name: str
    line_number: int
    raw_event_time: str

    def to_bar_entry(self) -> "dict[str, object]":
        """Плоская запись {"event_time": str, "bar": {OHLCV}}.

        Форма записи, которую принимают публичные валидаторы H.3 и
        (в HE-2, вне скоупа HE-1) InMemoryBarSource.load_bars:
        ровно два ключа; бар — ровно {open, high, low, close, volume}.
        Здесь это простое отображение данных, БЕЗ каких-либо вызовов
        runtime и БЕЗ генерации RuntimeEvent (граница ТЗ HE-1 §6).
        """
        return {
            "event_time": self.event_time,
            "bar": {
                "open": self.open,
                "high": self.high,
                "low": self.low,
                "close": self.close,
                "volume": self.volume,
            },
        }


# --- разбор значений (внутренние функции) ----------------------------------------

def _canonical_utc_string(value: datetime) -> str:
    """Канонический UTC-вид метки (совместим с H.2/H.3 конвенцией).

    "YYYY-MM-DDTHH:MM:SSZ"; дробная часть — только если микросекунды
    ненулевые (без завершающих нулей, 1..6 цифр).
    """
    text = value.strftime("%Y-%m-%dT%H:%M:%S")
    if value.microsecond:
        fraction = f"{value.microsecond:06d}".rstrip("0")
        text += f".{fraction}"
    return text + "Z"


def _normalize_event_time(raw: object, *, source_name: str, line: int,
                          figi: str) -> "tuple[str, datetime]":
    """Строгая нормализация метки времени строки CSV (ТЗ HE-1 §3.3).

    Принимаются ТОЛЬКО ISO-8601 с явным UTC ("Z") или явным смещением
    (+HH:MM). Мгновение не меняется (никаких ±5 минут и «поправок»);
    naive-метка автоматически UTC НЕ считается — отказ. Результат
    перепроверяется ПРИНЯТЫМ парсером H.3 parse_event_time: если
    канонический вид по какой-то причине не принимается H.3 — отказ
    (ТЗ §3.4: «нельзя безопасно представить в формате, который
    принимает H3»).

    Возвращает (каноническая строка, datetime от принятого парсера H.3).
    """
    where = f"{source_name}:{line}:time"
    if not isinstance(raw, str) or not raw:
        raise DataSourceRecordError(
            f"{where}: ожидается непустая строка ISO-8601 метки; "
            f"получено {raw!r}",
            source_name=source_name, line_number=line, figi=figi,
            reason_code="invalid_timestamp")
    if _NAIVE_TIMESTAMP_SHAPE.match(raw):
        raise DataSourceRecordError(
            f"{where}: naive-метка без явной зоны запрещена (ТЗ §3.3: "
            f"naive автоматически UTC не считается); получено {raw!r}",
            source_name=source_name, line_number=line, figi=figi,
            reason_code="naive_timestamp_not_utc")
    if not _TIMESTAMP_SHAPE.match(raw):
        raise DataSourceRecordError(
            f"{where}: ожидается ISO-8601 метка с явным UTC 'Z' или "
            f"явным смещением ±HH:MM (дробная часть до 6 цифр); "
            f"получено {raw!r}",
            source_name=source_name, line_number=line, figi=figi,
            reason_code="invalid_timestamp")
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise DataSourceRecordError(
            f"{where}: некорректная дата/время ({raw!r}): {exc}",
            source_name=source_name, line_number=line, figi=figi,
            reason_code="invalid_timestamp") from exc
    if parsed.tzinfo is None:  # защита от обхода shape-проверки
        raise DataSourceRecordError(
            f"{where}: метка без явной зоны запрещена; получено {raw!r}",
            source_name=source_name, line_number=line, figi=figi,
            reason_code="naive_timestamp_not_utc")
    utc_value = parsed.astimezone(timezone.utc)
    canonical = _canonical_utc_string(utc_value)
    try:
        h3_parsed = parse_event_time(canonical, field_name=where)
    except Exception as exc:
        raise DataSourceRecordError(
            f"{where}: каноническая метка {canonical!r} не принята "
            "ПРИНЯТЫМ парсером H.3 parse_event_time "
            f"({type(exc).__name__}: {exc}) — значение нельзя безопасно "
            "представить в формате H.3 (fail-closed)",
            source_name=source_name, line_number=line, figi=figi,
            reason_code="h3_time_validation_failed") from exc
    if h3_parsed != utc_value:  # мгновение обязано сохраниться точно
        raise DataSourceRecordError(
            f"{where}: нормализация исказила мгновение метки "
            f"({canonical!r} != {utc_value!r}) — отказ (fail-closed)",
            source_name=source_name, line_number=line, figi=figi,
            reason_code="h3_time_validation_failed")
    return canonical, h3_parsed


def _decimal_text_is_nonzero(raw: str) -> bool:
    """Представляет ли строка НЕнулевое десятичное значение (HE-1-A).

    Локальный синтаксический факт об ИСХОДНОЙ строке, не зависящий от
    ограничений IEEE-754 double. Строка уже прошла проверку
    _NUMBER_SHAPE, поэтому состоит только из необязательного знака '-',
    цифр, точки и ОДНОГО экспоненциального маркера 'e'/'E'; \\d в
    _NUMBER_SHAPE допускает ЛЮБЫЕ Unicode-десятичные цифры (категория
    Nd, например арабско-индийские '٠'/'١'), и float() принимает их
    равнозначно ASCII (десятичные цифры трансформируются перед
    разбором).

    HE-1-B: нулевость мантиссы определяется ЧИСЛОВЫМ значением каждой
    цифры, а не несовпадением с ASCII-символом '0'. Для ОДНОГО символа
    int(ch) даёт значение десятичной цифры ровно для тех символов,
    которые допускает \\d в _NUMBER_SHAPE (категория Nd — например,
    арабско-индийские '٠'/'١'), и ValueError для символов вне класса
    ('.', '-', прочие) — безопасно трактуется как «не цифра» и на
    нулевость не влияет (в мантиссе shape-проверенной строки других
    символов нет). int() трансформирует Unicode-десятичные цифры так
    же, как float(), поэтому классификация согласована с фактическим
    синтаксисом parser'а; для одного символа int(ch) эквивалентен
    unicodedata.decimal(ch, None) — эквивалентность закреплена тестом
    HE-1-B (_NUMBER_SHAPE не менялся). Десятичное значение
    равно нулю тогда и только тогда, когда все цифры мантиссы имеют
    числовое значение 0; экспонента не может превратить ноль в
    ненулевое значение и наоборот. Примеры: "1e-9999" и "١e-9999" —
    ненулевые; "0", "0.0", "-0.0", "000.00", "0e-9999", "٠", "٠.٠",
    "-٠.٠" — ноль.
    Никакого округления/масштабирования/широкой нормализации строки,
    способной изменить числовое значение, — только чтение.
    """
    mantissa = raw.split("e")[0].split("E")[0]
    for ch in mantissa:
        try:
            digit_value = int(ch)
        except ValueError:
            continue  # не десятичная цифра ('.', '-' и иные) — не влияет
        if digit_value != 0:
            return True
    return False


def _parse_number(raw: object, *, column: str, source_name: str,
                  line: int, figi: str) -> float:
    """Строгий разбор конечного числа CSV (ТЗ HE-1 §3.4).

    Запрещены: NaN/Inf/пустые значения/bool-подмена/пробелы/
    подчёркивания/запятая-разделитель/знак '+'. Цены не округляются и
    не масштабируются; переполнение до inf — отказ. HE-1-A: исходно
    ненулевое десятичное значение, превращающееся при float()
    в 0.0/-0.0 (underflow), — отказ с reason_code "float_underflow"
    (проверка узкая: срабатывает только при нулевом float у исходно
    ненулевой строки; обычные представимые значения не затрагиваются).
    Дальнейшую семантическую проверку значений выполняет ПРИНЯТАЯ
    функция H.3.
    """
    where = f"{source_name}:{line}:{column}"
    if not isinstance(raw, str) or not raw:
        raise DataSourceRecordError(
            f"{where}: ожидается непустое числовое значение; получено "
            f"{raw!r}",
            source_name=source_name, line_number=line, figi=figi,
            reason_code="invalid_number")
    if not _NUMBER_SHAPE.match(raw):
        raise DataSourceRecordError(
            f"{where}: строгое конечное десятичное число ожидается "
            "(NaN/Inf/пустые значения/bool-подмена/пробелы/"
            f"подчёркивания/запятая запрещены); получено {raw!r}",
            source_name=source_name, line_number=line, figi=figi,
            reason_code="invalid_number")
    try:
        value = float(raw)
    except (ValueError, OverflowError) as exc:  # pragma: no cover — shape уже проверен
        raise DataSourceRecordError(
            f"{where}: некорректное число ({raw!r}): {exc}",
            source_name=source_name, line_number=line, figi=figi,
            reason_code="invalid_number") from exc
    if not math.isfinite(value):
        raise DataSourceRecordError(
            f"{where}: NaN/Infinity запрещены (получено {raw!r})",
            source_name=source_name, line_number=line, figi=figi,
            reason_code="non_finite_number")
    # HE-1-A: защита от underflow при преобразовании в float. Если
    # исходная десятичная строка представляет НЕнулевое значение, а
    # результат float равен 0.0 (числово это покрывает и -0.0),
    # значение исчезло бы молча — такой отказ обязателен. Файл, FIGI,
    # номер строки и имя поля доступны в parser и входят в ошибку.
    if value == 0.0 and _decimal_text_is_nonzero(raw):
        raise DataSourceRecordError(
            f"{where}: исходное десятичное значение {raw!r} ненулевое, "
            "но результат преобразования в float равен 0.0 (underflow) "
            "— молчаливая подмена ненулевого значения нулём запрещена "
            f"(HE-1-A, figi={figi})",
            source_name=source_name, line_number=line, figi=figi,
            reason_code="float_underflow")
    return value


def _parse_is_complete(raw: object, *, source_name: str, line: int,
                       figi: str) -> bool:
    """Разбор is_complete (закрытое множество, ТЗ HE-1 §3.5).

    Ровно "true"/"false" (нижний регистр, без пробелов). is_complete=
    false — типизированная ошибка с номером строки: неполные свечи не
    выдаются и НЕ удаляются молча. Любое иное значение — отказ.
    """
    where = f"{source_name}:{line}:is_complete"
    if not isinstance(raw, str) or raw not in _IS_COMPLETE_VALUES:
        raise DataSourceRecordError(
            f"{where}: ожидается ровно 'true' или 'false' (закрытое "
            f"множество, ТЗ §3.5); получено {raw!r}",
            source_name=source_name, line_number=line, figi=figi,
            reason_code="unknown_is_complete_value")
    if not _IS_COMPLETE_VALUES[raw]:
        raise DataSourceRecordError(
            f"{where}: is_complete=false — свеча не является явно "
            "завершённой и к выдаче не допускается (ТЗ §3.5: не "
            "удаляется молча, dataset отказывается целиком)",
            source_name=source_name, line_number=line, figi=figi,
            reason_code="incomplete_bar_rejected")
    return True


# --- метаданные набора ------------------------------------------------------------

@dataclass(frozen=True)
class HistoricalInstrumentManifestEntry:
    """Метаданные одного инструмента в наборе (ТЗ HE-1 §4.2)."""

    figi: str
    ticker: str
    uid: Optional[str]
    source_name: str
    file_sha256: str
    bar_count: int
    first_event_time: str
    last_event_time: str
    is_complete_provided: bool


@dataclass(frozen=True)
class HistoricalDatasetManifest:
    """Неизменяемое описание загруженного набора (ТЗ HE-1 §4.2).

    instruments — канонический порядок (сортировка по FIGI);
    dataset_sha256 — общий детерминированный хеш (canonical_sha256 H.2
    по канонической структуре идентичности+файловых хешей; не зависит
    от путей и порядка подачи файлов; изменение любого байта любого
    файла меняет file_sha256 и, следовательно, dataset_sha256).
    completeness_field_status: "present_all" | "absent_all" | "mixed" —
    явное отражение наличия/отсутствия признака завершённости (ТЗ §3.5).
    """

    schema_version: str
    declared_interval: Optional[str]
    instruments: "tuple[HistoricalInstrumentManifestEntry, ...]"
    dataset_sha256: str
    completeness_field_status: str
    first_event_time: str
    last_event_time: str

    @property
    def total_bar_count(self) -> int:
        return sum(entry.bar_count for entry in self.instruments)


@dataclass(frozen=True)
class HistoricalDataset:
    """Неизменяемый результат загрузки: manifest + бары по инструментам.

    Бары хранятся по инструментам в ИСХОДНОЙ хронологии файла (проверенной
    на строгое возрастание), без пересортировки. Маппинг только для чтения.
    """

    manifest: HistoricalDatasetManifest
    _bars_by_figi: "Mapping[str, tuple[HistoricalBar, ...]]"

    def instrument_figis(self) -> "tuple[str, ...]":
        """FIGI инструментов в каноническом порядке (сортировка по FIGI)."""
        return tuple(self._bars_by_figi.keys())

    def bars(self, figi: str) -> "tuple[HistoricalBar, ...]":
        """Бары инструмента в исходной хронологии файла (проверенной)."""
        if not isinstance(figi, str) or figi not in self._bars_by_figi:
            raise HistoricalDataSourceError(
                f"bars: неизвестный инструмент {figi!r} (набор содержит: "
                f"{list(self._bars_by_figi.keys())})",
                reason_code="unknown_instrument")
        return self._bars_by_figi[figi]

    def all_bars(self) -> "tuple[HistoricalBar, ...]":
        """Все бары: канонический порядок инструментов, внутри — файл."""
        result: "list[HistoricalBar]" = []
        for figi in self._bars_by_figi.keys():
            result.extend(self._bars_by_figi[figi])
        return tuple(result)


class _ReadOnlyMapping(Mapping):
    """Только-чтение обёртка словаря баров (защита от внешних мутаций)."""

    __slots__ = ("_data",)

    def __init__(self, data: dict) -> None:
        self._data = data

    def __getitem__(self, key):
        return self._data[key]

    def __iter__(self):
        return iter(self._data)

    def __len__(self) -> int:
        return len(self._data)

    def __contains__(self, key) -> bool:
        return key in self._data

    def keys(self):
        return self._data.keys()

    def items(self):
        return self._data.items()

    def values(self):
        return self._data.values()

    def __eq__(self, other) -> bool:
        if isinstance(other, Mapping):
            return dict(self._data) == dict(other)
        return NotImplemented

    def __repr__(self) -> str:
        return f"_ReadOnlyMapping({self._data!r})"


# --- источник данных ---------------------------------------------------------------

class HistoricalDataSource:
    """Загрузка и строгая валидация явно переданных CSV-файлов (HE-1).

    Состояния не хранит; каждый вызов load — независимая чистая функция
    (исходные файлы + явные spec'и) -> детерминированный Dataset или
    типизированный отказ. Частичного успешного результата не существует
    (ТЗ HE-1 §4.3).
    """

    def load(self, specs: "Sequence[InstrumentFileSpec]", *,
             declared_interval: Optional[str] = None) -> HistoricalDataset:
        """Загрузка списка файлов (fail-closed, детерминированно).

        specs — НЕ пустой список/кортеж InstrumentFileSpec; каждый файл
        проверяется независимо; идентичность инструментов уникальна;
        порядок обработки канонический (сортировка по FIGI), поэтому
        порядок подачи не влияет ни на результат, ни на выбор первой
        ошибки. declared_interval — явная метка интервала владельца
        (метаданные manifest; интервал НЕ проверяется по календарю:
        пропуски/сессии/перерывы допустимы, ТЗ §3.1).
        """
        # --- параметр declared_interval -----------------------------------
        if declared_interval is not None:
            if not isinstance(declared_interval, str) or \
                    not _DECLARED_INTERVAL_PATTERN.match(declared_interval):
                raise DataSourceIdentityError(
                    "declared_interval: ожидается короткая метка "
                    "(например '5m') или None; получено "
                    f"{declared_interval!r}")
        # --- список spec'ов --------------------------------------------------
        if specs is None or isinstance(specs, (str, bytes)) or \
                not isinstance(specs, (list, tuple)):
            raise DataSourceIdentityError(
                "specs: ожидается непустой список/кортеж "
                f"InstrumentFileSpec; получено {type(specs).__name__}")
        if len(specs) == 0:
            raise DataSourceIdentityError(
                "specs: пустой список файлов отклонён (fail-closed: "
                "пустой Dataset не загружается)")
        for item in specs:
            if not isinstance(item, InstrumentFileSpec):
                raise DataSourceIdentityError(
                    "specs: каждый элемент обязан быть InstrumentFileSpec "
                    f"(явная идентичность + путь); получено "
                    f"{type(item).__name__}")
        # --- уникальность идентичности (ТЗ §3.1) ----------------------------
        seen_figi: "dict[str, InstrumentFileSpec]" = {}
        seen_ticker_uid: "dict[tuple, InstrumentFileSpec]" = {}
        seen_path: "dict[Path, InstrumentFileSpec]" = {}
        for spec in specs:
            if spec.figi in seen_figi:
                raise DataSourceIdentityError(
                    f"specs: повторная идентичность инструмента — FIGI "
                    f"{spec.figi!r} уже передан (файлы "
                    f"{seen_figi[spec.figi].source_name!r} и "
                    f"{spec.source_name!r})")
            key = (spec.ticker, spec.uid)
            if key in seen_ticker_uid:
                raise DataSourceIdentityError(
                    f"specs: повторная идентичность инструмента — пара "
                    f"(ticker={spec.ticker!r}, uid={spec.uid!r}) уже "
                    f"передана с FIGI "
                    f"{seen_ticker_uid[key].figi!r}; новый FIGI "
                    f"{spec.figi!r} противоречит ей (fail-closed)")
            resolved = Path(spec.csv_path)
            if resolved in seen_path:
                raise DataSourceIdentityError(
                    f"specs: один и тот же файл {str(resolved)!r} "
                    "привязан к двум инструментам "
                    f"({seen_path[resolved].figi!r} и {spec.figi!r})")
            seen_figi[spec.figi] = spec
            seen_ticker_uid[key] = spec
            seen_path[resolved] = spec
        # --- канонический порядок обработки ----------------------------------
        ordered = sorted(specs, key=lambda s: s.figi)
        # --- независимая загрузка каждого файла --------------------------------
        bars_by_figi: "dict[str, tuple[HistoricalBar, ...]]" = {}
        entries: "list[HistoricalInstrumentManifestEntry]" = []
        for spec in ordered:
            bars, file_sha256 = self._load_one_file(spec)
            bars_by_figi[spec.figi] = bars
            entries.append(HistoricalInstrumentManifestEntry(
                figi=spec.figi,
                ticker=spec.ticker,
                uid=spec.uid,
                source_name=spec.source_name,
                file_sha256=file_sha256,
                bar_count=len(bars),
                first_event_time=bars[0].event_time,
                last_event_time=bars[-1].event_time,
                is_complete_provided=bars[0].is_complete_provided,
            ))
        # --- агрегированные метаданные (детерминированные) ---------------------
        completeness_flags = [entry.is_complete_provided
                              for entry in entries]
        if all(completeness_flags):
            completeness_status = "present_all"
        elif not any(completeness_flags):
            completeness_status = "absent_all"
        else:
            completeness_status = "mixed"
        dataset_first, dataset_last = self._dataset_time_range(entries)
        payload = {
            "schema_version": DATASET_MANIFEST_SCHEMA_VERSION,
            "declared_interval": declared_interval,
            "instruments": [
                {
                    "figi": entry.figi,
                    "ticker": entry.ticker,
                    "uid": entry.uid,
                    "file_sha256": entry.file_sha256,
                    "bar_count": entry.bar_count,
                    "first_event_time": entry.first_event_time,
                    "last_event_time": entry.last_event_time,
                }
                for entry in entries
            ],
        }
        manifest = HistoricalDatasetManifest(
            schema_version=DATASET_MANIFEST_SCHEMA_VERSION,
            declared_interval=declared_interval,
            instruments=tuple(entries),
            dataset_sha256=canonical_sha256(payload),
            completeness_field_status=completeness_status,
            first_event_time=dataset_first,
            last_event_time=dataset_last,
        )
        return HistoricalDataset(
            manifest=manifest,
            _bars_by_figi=_ReadOnlyMapping(bars_by_figi),
        )

    # --- внутренние операции -------------------------------------------------

    @staticmethod
    def _dataset_time_range(
            entries: "Sequence[HistoricalInstrumentManifestEntry]",
    ) -> "tuple[str, str]":
        """Общие min/max event_time набора (сравнение мгновений, без часов)."""
        first_time: Optional[datetime] = None
        last_time: Optional[datetime] = None
        first_text = ""
        last_text = ""
        for entry in entries:
            entry_first = parse_event_time(
                entry.first_event_time,
                field_name=f"manifest[{entry.figi}].first_event_time")
            entry_last = parse_event_time(
                entry.last_event_time,
                field_name=f"manifest[{entry.figi}].last_event_time")
            if first_time is None or entry_first < first_time:
                first_time = entry_first
                first_text = entry.first_event_time
            if last_time is None or entry_last > last_time:
                last_time = entry_last
                last_text = entry.last_event_time
        return first_text, last_text

    @staticmethod
    def _load_one_file(
            spec: InstrumentFileSpec,
    ) -> "tuple[tuple[HistoricalBar, ...], str]":
        """Чтение и строгая валидация ОДНОГО файла (только чтение).

        Возвращает (кортеж баров в исходной хронологии, SHA-256 файла по
        байтам). Любое нарушение — типизированный отказ; файл не
        изменяется; промежуточные файлы не создаются.
        """
        path = Path(spec.csv_path)
        source_name = spec.source_name
        if not path.exists():
            raise DataSourceFileError(
                f"{source_name}: файл не существует ({str(path)}) — "
                "путь передан владельцем явно; автоматический поиск/обход "
                "директорий запрещён",
                reason_code="missing_file")
        if not path.is_file():
            raise DataSourceFileError(
                f"{source_name}: путь не является файлом ({str(path)})",
                reason_code="not_a_file")
        try:
            raw_bytes = path.read_bytes()
        except OSError as exc:
            raise DataSourceFileError(
                f"{source_name}: файл не читается ({type(exc).__name__}: "
                f"{exc})") from exc
        file_sha256 = hashlib.sha256(raw_bytes).hexdigest()
        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise DataSourceFileError(
                f"{source_name}: файл не является корректным UTF-8 "
                f"(позиция {exc.start}): {exc.reason}",
                reason_code="not_utf8") from exc
        if not text:
            raise DataSourceSchemaError(
                f"{source_name}: файл пуст (отказ, fail-closed)",
                source_name=source_name, reason_code="empty_file")
        reader = csv.reader(text.splitlines(), strict=True)
        bars = HistoricalDataSource._parse_rows(
            reader, spec=spec, source_name=source_name)
        return bars, file_sha256

    @staticmethod
    def _parse_rows(reader, *, spec: InstrumentFileSpec,
                    source_name: str
                    ) -> "tuple[HistoricalBar, ...]":
        """Разбор строк CSV с точной локализацией ошибок (fail-closed).

        Строка 1 — заголовок; строки данных — с 2. Порядок проверок
        строки: число полей -> время -> числа -> is_complete ->
        монотонность времени -> ПРИНЯТАЯ validate_bar_payload H.3
        (окончательный валидатор OHLC). Хронология сохраняется как в
        файле (проверенная), НЕ сортируется.
        """
        try:
            header = next(reader, None)
        except csv.Error as exc:
            raise DataSourceSchemaError(
                f"{source_name}: некорректный CSV-синтаксис в заголовке "
                f"({exc})", source_name=source_name,
                reason_code="csv_syntax") from exc
        if header is None or len(header) == 0:
            raise DataSourceSchemaError(
                f"{source_name}: файл не содержит заголовка (отказ)",
                source_name=source_name, reason_code="empty_file")
        allowed = set(REQUIRED_COLUMNS) | set(OPTIONAL_COLUMNS)
        if len(set(header)) != len(header):
            duplicates = sorted(
                name for name in set(header) if header.count(name) > 1)
            raise DataSourceSchemaError(
                f"{source_name}: дубликаты колонок в заголовке "
                f"(неоднозначная схема): {duplicates}",
                source_name=source_name, reason_code="duplicate_column")
        unknown = sorted(set(header) - allowed)
        if unknown:
            raise DataSourceSchemaError(
                f"{source_name}: неизвестные колонки (fail-closed): "
                f"{unknown}; допустимы только {list(REQUIRED_COLUMNS)} "
                f"+ необязательная {list(OPTIONAL_COLUMNS)}",
                source_name=source_name, reason_code="unknown_column")
        missing = [name for name in REQUIRED_COLUMNS
                   if name not in header]
        if missing:
            raise DataSourceSchemaError(
                f"{source_name}: отсутствуют обязательные колонки: "
                f"{missing}",
                source_name=source_name, reason_code="missing_column")
        has_completeness = "is_complete" in header
        bars: "list[HistoricalBar]" = []
        previous_time: Optional[datetime] = None
        line_number = 1
        try:
            for row in reader:
                line_number += 1
                if len(row) == 0:
                    raise DataSourceRecordError(
                        f"{source_name}:{line_number}: пустая строка "
                        "данных запрещена (fail-closed, не пропускается "
                        "молча)",
                        source_name=source_name, line_number=line_number,
                        figi=spec.figi, reason_code="empty_row")
                if len(row) != len(header):
                    raise DataSourceRecordError(
                        f"{source_name}:{line_number}: число полей "
                        f"({len(row)}) не совпадает с числом колонок "
                        f"({len(header)})",
                        source_name=source_name, line_number=line_number,
                        figi=spec.figi, reason_code="field_count_mismatch")
                values = dict(zip(header, row))
                event_time, parsed_time = _normalize_event_time(
                    values["time"], source_name=source_name,
                    line=line_number, figi=spec.figi)
                numbers = {
                    column: _parse_number(
                        values[column], column=column,
                        source_name=source_name, line=line_number,
                        figi=spec.figi)
                    for column in ("open", "high", "low", "close", "volume")
                }
                if has_completeness:
                    _parse_is_complete(
                        values["is_complete"], source_name=source_name,
                        line=line_number, figi=spec.figi)
                if previous_time is not None:
                    if parsed_time == previous_time:
                        raise DataSourceRecordError(
                            f"{source_name}:{line_number}: дубликат "
                            f"времени {event_time!r} запрещён (ТЗ §3.3)",
                            source_name=source_name,
                            line_number=line_number, figi=spec.figi,
                            reason_code="duplicate_event_time")
                    if parsed_time < previous_time:
                        raise DataSourceRecordError(
                            f"{source_name}:{line_number}: время "
                            f"{event_time!r} меньше предыдущего "
                            "(движение назад запрещено, ТЗ §3.3; строки "
                            "не сортируются — порядок проверяется)",
                            source_name=source_name,
                            line_number=line_number, figi=spec.figi,
                            reason_code="non_increasing_event_time")
                bar_payload = {
                    "open": numbers["open"],
                    "high": numbers["high"],
                    "low": numbers["low"],
                    "close": numbers["close"],
                    "volume": numbers["volume"],
                }
                # ОКОНЧАТЕЛЬНЫЙ валидатор OHLC — принятая функция H.3
                # (ТЗ HE-1 §3.4); отказ маскируется в типизированную
                # ошибку с сохранением причины и точной локализацией.
                try:
                    validate_bar_payload(
                        bar_payload,
                        where=f"{source_name}:{line_number}:bar")
                except InvalidEvent as exc:
                    raise DataSourceRecordError(
                        f"{source_name}:{line_number}: свеча не принята "
                        "ПРИНЯТОЙ функцией H.3 validate_bar_payload: "
                        f"{exc}",
                        source_name=source_name, line_number=line_number,
                        figi=spec.figi,
                        reason_code="h3_bar_validation_failed") from exc
                bars.append(HistoricalBar(
                    figi=spec.figi,
                    ticker=spec.ticker,
                    uid=spec.uid,
                    event_time=event_time,
                    open=numbers["open"],
                    high=numbers["high"],
                    low=numbers["low"],
                    close=numbers["close"],
                    volume=numbers["volume"],
                    is_complete_provided=has_completeness,
                    source_name=source_name,
                    line_number=line_number,
                    raw_event_time=values["time"],
                ))
                previous_time = parsed_time
        except csv.Error as exc:
            raise DataSourceRecordError(
                f"{source_name}:{line_number + 1}: некорректный "
                f"CSV-синтаксис ({exc})",
                source_name=source_name, line_number=line_number + 1,
                figi=spec.figi, reason_code="csv_syntax") from exc
        if not bars:
            raise DataSourceRecordError(
                f"{source_name}: файл не содержит ни одной строки данных "
                "(только заголовок); пустой набор для инструмента "
                "отклонён (fail-closed)",
                source_name=source_name, line_number=None, figi=spec.figi,
                reason_code="empty_dataset")
        return tuple(bars)
