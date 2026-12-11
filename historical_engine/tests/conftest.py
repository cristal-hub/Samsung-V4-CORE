# historical_engine/tests/conftest.py
# SAMSUNG V4 — HISTORICAL ENGINE, TASK HE-1. Фикстурная база тестов.
#
# ОКРУЖЕНИЕ (прецедент conftest H.3): корень ИНТЕГРИРОВАННОЙ базы H.2
# (Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED) и корень поставки H.3
# добавляются в sys.path; корень репозитория добавляется для импорта
# пакета historical_engine. Ожидаемая раскладка репозитория:
#
#   <корень репозитория>/
#   ├── Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/
#   ├── Samsung_V4_STAGE_H3/
#   │   └── SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/
#   └── historical_engine/          # поставка HE-1 (только новые файлы)
#
# FAIL-CLOSED ГЕЙТ МОДУЛЯ: проверяется физическое наличие
# validators/canonical.py (H.2) и strategy_runtime/events.py (H.3);
# после импорта — что импортированные пакеты ФИЗИЧЕСКИ лежат в найденных
# корнях («тихого» прогона против посторонних копий быть не может).
#
# НИКАКИХ чтений окружения, сети и внешних путей; ВСЕ fixture-данные —
# синтетические CSV, генерируемые во временных каталогах pytest
# (tmp_path) из детерминированных констант. Никаких пользовательских
# исторических данных в fixtures (ТЗ HE-1 §8).

import os
import sys

import pytest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_HE_ROOT = os.path.dirname(_THIS_DIR)          # historical_engine/
_REPO_ROOT = os.path.dirname(_HE_ROOT)         # корень репозитория


def _find_stage_roots():
    """Детерминированный поиск принятых баз H.2/H.3 по предкам."""
    h2_root = None
    h3_root = None
    current = _REPO_ROOT
    for _ in range(8):
        if h2_root is None and os.path.isfile(os.path.join(
                current, "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED",
                "validators", "canonical.py")):
            h2_root = os.path.join(
                current, "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED")
        if h3_root is None and os.path.isfile(os.path.join(
                current, "Samsung_V4_STAGE_H3",
                "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME",
                "strategy_runtime", "events.py")):
            h3_root = os.path.join(
                current, "Samsung_V4_STAGE_H3",
                "SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME")
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent
    return h2_root, h3_root


H2_ROOT, H3_ROOT = _find_stage_roots()

if H2_ROOT is None:
    raise pytest.UsageError(
        "HE-1: не найдена интегрированная база H.2 "
        "(Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED с "
        "validators/canonical.py). Поместите поставку historical_engine "
        "рядом с базой (см. раскладку в шапке этого файла).")
if H3_ROOT is None:
    raise pytest.UsageError(
        "HE-1: не найдена поставка H.3 "
        "(Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME с "
        "strategy_runtime/events.py). Поместите поставку "
        "historical_engine рядом с базой.")

for _path in (_REPO_ROOT, H2_ROOT, H3_ROOT):
    if _path not in sys.path:
        sys.path.insert(0, _path)

# --- импорт тестируемого пакета (после настройки sys.path) -----------------

import historical_engine  # noqa: E402
import strategy_runtime  # noqa: E402
import validators  # noqa: E402

if os.path.realpath(os.path.dirname(
        os.path.dirname(strategy_runtime.__file__))) != \
        os.path.realpath(H3_ROOT):
    raise pytest.UsageError(
        "HE-1: импортированный strategy_runtime лежит ВНЕ найденной "
        f"поставки H.3 ({strategy_runtime.__file__} не в {H3_ROOT}) — "
        "тесты выполнялись бы против посторонней копии (fail-closed).")
if os.path.realpath(os.path.dirname(os.path.dirname(
        validators.__file__))) != os.path.realpath(H2_ROOT):
    raise pytest.UsageError(
        "HE-1: импортированный validators лежит ВНЕ найденной базы H.2 "
        f"({validators.__file__} не в {H2_ROOT}) — тесты выполнялись бы "
        "против посторонней копии (fail-closed).")

if historical_engine.__stage__ != "HE-1":
    raise pytest.UsageError(
        "HE-1: historical_engine.__stage__ != 'HE-1' — поставка не "
        "соответствует этапу (fail-closed).")


# --- детерминированные синтетические данные (без пользовательских) ----------

HEADER = "time,open,high,low,close,volume"
HEADER_COMPLETE = HEADER + ",is_complete"

# База синтетического времени: фиксированные 5-минутные метки UTC
# 2026-01-05 10:00 .. 10:35 (8 баров; без перехода через час/день).
BASE_TIMESTAMP = "2026-01-05T10:00:00Z"
BASE_MINUTES = [(10 * 60 + 0) + 5 * index for index in range(8)]


def synthetic_timestamp(index: int) -> str:
    """Детерминированная ISO-8601 UTC метка 5-минутной сетки."""
    minute_of_day = BASE_MINUTES[index]
    hour = minute_of_day // 60
    minute = minute_of_day % 60
    return f"2026-01-05T{hour:02d}:{minute:02d}:00Z"


def synthetic_rows(count: int, *, start_index: int = 0) -> "list[str]":
    """Строки данных с детерминированными ценами/объёмами (валидные).

    Геометрия корректна по построению: high = open+2, low = open-1,
    close = open+1 (high >= max(open,close), low <= min(open,close)).
    """
    rows = []
    for offset in range(count):
        index = start_index + offset
        ts = synthetic_timestamp(index)
        open_price = 100.0 + index * 0.5
        high = open_price + 2.0
        low = open_price - 1.0
        close = open_price + 1.0
        volume = 1000.0 + 10 * index
        rows.append(
            f"{ts},{open_price},{high},{low},{close},{volume}")
    return rows


def write_csv(path, *, header: str = HEADER, rows=None, raw_bytes=None) -> None:
    """Запись синтетического CSV во временный каталог тестов.

    raw_bytes — побайтовая запись (негативные сценарии кодировки/BOM);
    в этом режиме rows/header игнорируются.
    """
    if raw_bytes is not None:
        path.write_bytes(raw_bytes)
        return
    lines = [header] + list(rows or [])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def make_spec(tmp_path, *, figi: str, ticker: str, filename: str,
              uid=None):
    """InstrumentFileSpec для синтетического файла в tmp_path."""
    from historical_engine.data_source import InstrumentFileSpec
    return InstrumentFileSpec(
        figi=figi, ticker=ticker,
        csv_path=str(tmp_path / filename), uid=uid)


# Канонические синтетические идентичности (формат FIGI соблюдён).
FIGI_A = "BBG000000001"
FIGI_B = "BBG000000002"
TICKER_A = "SYNTA"
TICKER_B = "SYNTB"
UID_A = "synth-uid-0001"
UID_B = "synth-uid-0002"


@pytest.fixture()
def data_dir(tmp_path):
    """Временный каталог синтетических данных (никаких внешних путей)."""
    return tmp_path


@pytest.fixture()
def source():
    """Общий экземпляр HistoricalDataSource (без состояния)."""
    from historical_engine.data_source import HistoricalDataSource
    return HistoricalDataSource()
