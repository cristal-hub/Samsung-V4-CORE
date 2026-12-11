# historical_engine/tests/test_safety.py
# SAMSUNG V4 — HISTORICAL ENGINE, TASK HE-1. Тесты безопасности.
#
# Покрываются обязательные сценарии ТЗ HE-1 §8 (Безопасность):
#   * исходные CSV не изменяются (побайтово, поведение + листинг каталога);
#   * нет сетевых вызовов и брокерских импортов (AST-гейт импортов:
#     закрытый allowlist stdlib + принятых пакетов; сетевые/брокерские/
#     случайные модули в импортах невозможны);
#   * нет записи файлов (AST: запрещённые вызовы/атрибуты; поведение:
#     каталог не пополняется, mtime данных не меняется);
#   * нет автоматической загрузки (никаких glob/сканирований в AST;
#     компонент читает ровно переданные пути);
#   * нет изменения торговых параметров (пакет не содержит ни одного
#     параметра/порога — публичный API исчерпывается источником данных
#     и часами);
#   * нет случайности и использования системного времени (AST:
#     datetime.now/time.time/random/monotonic запрещены);
#   * никаких жёстко прописанных локальных путей (AST/текст-гейт).
#
# AST-скан применяется к трём production-файлам поставки HE-1
# (historical_engine/__init__.py, data_source.py, clock.py).
# Комментарии не являются AST-узлами — запреты не дают ложных
# срабатываний на документацию в шапках модулей.

import ast
import hashlib
import re
from pathlib import Path

HE_PACKAGE = Path(__file__).resolve().parent.parent
PRODUCTION_FILES = (
    HE_PACKAGE / "__init__.py",
    HE_PACKAGE / "data_source.py",
    HE_PACKAGE / "clock.py",
)

# Закрытый allowlist корней импортов production-кода HE-1.
# НИЧЕГО сверх списка: никакой сети, брокера, случайности, subprocess,
# файлов-записи, окружения.
IMPORT_ALLOWLIST = {
    "__future__",      # typing-аннотации
    "dataclasses",
    "datetime",
    "hashlib",
    "io",
    "csv",
    "math",
    "re",
    "typing",
    "types",
    "pathlib",
    "collections",     # collections.abc и прямые импорты из collections
    "validators",      # принятая база H.2 (публичный canonical_sha256)
    "strategy_runtime",  # принятая база H.3 (публичные парсер/валидатор)
}

# Запрещённые вызовы БЕЗЫМЯННОЙ функцией (bare Name): встроенные
# опасные функции. Attribute-вызовы (re.compile и т.п.) сюда не входят.
BANNED_BUILTIN_CALLS = {
    "open", "eval", "exec", "compile", "__import__", "input",
    "print", "system", "popen", "urlopen", "sleep",
}

# Запрещённые имена ВЫЗЫВАЕМЫХ атрибутов (func.attr у Call).
BANNED_METHOD_CALLS = {
    # системное время
    "now", "utcnow", "today", "fromtimestamp", "time", "time_ns",
    "monotonic", "monotonic_ns", "perf_counter", "perf_counter_ns",
    "process_time", "gmtime", "localtime", "sleep",
    # окружение
    "getenv", "environ",
    # записи файлов / файловая система (production только читает)
    "write_bytes", "write_text", "unlink", "remove", "rmdir",
    "rmtree", "mkdir", "touch", "rename", "replace",
    # обход директорий / автозагрузка
    "glob", "iterdir", "scandir", "listdir", "walk",
    # сеть / брокер / случайность
    "urlopen", "create_connection", "random", "randint", "choice",
    "shuffle", "seed", "getrandbits",
}

# Подстроки, запрещённые ВЕЗДЕ в исходниках production (case-sensitive):
# сетевые/брокерские/случайные упоминания в коде и в именах.
BANNED_SOURCE_SUBSTRINGS = (
    "tinkoff", "websocket", "urllib", "aiohttp", "http.client",
    "requests.get", "socket.socket", "import random", "import socket",
    "import subprocess", "import shutil", "import os",
)

# Жёстко прописанные пути запрещены (никаких локальных путей Windows
# или Unix в production-коде, ТЗ HE-1 §3).
HARDCODED_PATH_PATTERNS = (
    re.compile(r"[A-Za-z]:[\\\\/]"),   # C:\ или C:/
    re.compile(r"/home/"),
    re.compile(r"/Users/"),
    re.compile(r"/tmp/"),
    re.compile(r"C:\\\\"),             # C:\\ в строковых литералах
)


def _production_sources():
    return {path: path.read_text(encoding="utf-8")
            for path in PRODUCTION_FILES}


def _parse_trees():
    return {path: ast.parse(text)
            for path, text in _production_sources().items()}


# --- импорты: закрытый allowlist -----------------------------------------------


def test_production_imports_within_allowlist():
    """Никаких сетевых/брокерских/случайных/файловых импортов: закрытый
    allowlist (ТЗ §8 «нет сетевых вызовов», «нет брокерских импортов»,
    «нет случайности»)."""
    trees = _parse_trees()
    found = set()
    for path, tree in trees.items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    found.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                if node.level > 0:
                    continue  # внутренние импорты пакета
                if node.module:
                    found.add(node.module.split(".")[0])
    extra = found - IMPORT_ALLOWLIST
    assert not extra, f"запрещённые импорты: {sorted(extra)}"
    assert found, "AST-скан не нашёл ни одного импорта (скан сломан?)"


def test_no_network_or_broker_imports():
    """Прямая проверка отсутствия сетевых/брокерских корней импортов."""
    banned_roots = {"socket", "ssl", "urllib", "urllib2", "http",
                    "requests", "aiohttp", "websocket", "asyncio",
                    "tinkoff", "tinkoff_invest", "grpc", "ftplib",
                    "smtplib", "telnetlib", "subprocess", "random"}
    for path, tree in _parse_trees().items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    assert root not in banned_roots, \
                        f"{path.name}: запрещённый импорт {root}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                root = node.module.split(".")[0]
                assert root not in banned_roots, \
                    f"{path.name}: запрещённый импорт {root}"


def test_no_banned_source_substrings():
    sources = _production_sources()
    for path, text in sources.items():
        for needle in BANNED_SOURCE_SUBSTRINGS:
            assert needle not in text, \
                f"{path.name}: запрещённая подстрока {needle!r}"


# --- вызовы и доступы: запреты системного времени/записи/сети ---------


def _call_name(node):
    """Имя вызова: (bare_name, attr_name) — ровно один из них не None."""
    func = node.func
    if isinstance(func, ast.Name):
        return (func.id, None)
    if isinstance(func, ast.Attribute):
        return (None, func.attr)
    return (None, None)


def test_no_banned_calls_in_production():
    for path, tree in _parse_trees().items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                bare, attr = _call_name(node)
                assert bare not in BANNED_BUILTIN_CALLS, \
                    f"{path.name}: запрещённый вызов {bare!r} " \
                    f"(строка {node.lineno})"
                assert attr not in BANNED_METHOD_CALLS, \
                    f"{path.name}: запрещённый вызов метода {attr!r} " \
                    f"(строка {node.lineno})"


def test_no_banned_attribute_access_in_production():
    for path, tree in _parse_trees().items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute):
                assert node.attr not in BANNED_METHOD_CALLS, \
                    f"{path.name}: запрещённый атрибут {node.attr!r} " \
                    f"(строка {node.lineno})"


def test_no_wall_clock_calls_anywhere():
    """Точечная проверка ТЗ §5.6/§8: ни datetime.now/utcnow/today/
    fromtimestamp, ни time.time/monotonic/perf_counter, ни random."""
    forbidden = {"now", "utcnow", "today", "fromtimestamp", "time",
                 "monotonic", "perf_counter", "process_time", "random",
                 "randint", "uniform", "choice", "seed"}
    for path, tree in _parse_trees().items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                bare, attr = _call_name(node)
                assert bare not in forbidden and attr not in forbidden, \
                    f"{path.name}: wall-clock/случайность: " \
                    f"{bare or attr!r} (строка {node.lineno})"


def test_data_source_io_is_read_only():
    """Единственные файловые операции источника — чтение: среди
    ВЫЗЫВАЕМЫХ атрибутов нет ни одной операции записи/удаления/
    обхода; чтение выполняется методом read_bytes."""
    tree = _parse_trees()[HE_PACKAGE / "data_source.py"]
    called_attrs = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            _, attr = _call_name(node)
            if attr is not None:
                called_attrs.add(attr)
    suspicious = called_attrs & BANNED_METHOD_CALLS
    assert not suspicious, \
        f"подозрительные файловые операции: {sorted(suspicious)}"
    assert "read_bytes" in called_attrs, "чтение источника не найдено"


def test_no_hardcoded_local_paths():
    """Никаких жёстко прописанных локальных путей (ТЗ §3)."""
    for path, text in _production_sources().items():
        for pattern in HARDCODED_PATH_PATTERNS:
            assert not pattern.search(text), \
                f"{path.name}: похоже на жёстко прописанный путь " \
                f"({pattern.pattern})"


def test_no_environment_reads():
    for path, tree in _parse_trees().items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute):
                assert node.attr not in {"environ", "getenv"}, \
                    f"{path.name}: чтение окружения запрещено"


def test_source_files_not_modified_by_load(source, tmp_path):
    """Загрузка не изменяет исходные CSV (побайтово) и не меняет
    состав каталога (ТЗ §8 «исходные CSV не изменяются», «нет записи
    файлов»)."""
    from conftest import FIGI_A, TICKER_A, make_spec, synthetic_rows, \
        write_csv

    write_csv(tmp_path / "a.csv", rows=synthetic_rows(3))
    write_csv(tmp_path / "b.csv", rows=synthetic_rows(2))
    listing_before = sorted(p.name for p in tmp_path.iterdir())
    hashes_before = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in tmp_path.iterdir()
    }
    spec_a = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                       filename="a.csv")
    spec_b = make_spec(tmp_path, figi="BBG000000002", ticker="SYNTB",
                       filename="b.csv")
    dataset = source.load([spec_a, spec_b])
    assert dataset.manifest.total_bar_count == 5
    listing_after = sorted(p.name for p in tmp_path.iterdir())
    hashes_after = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in tmp_path.iterdir()
    }
    assert listing_before == listing_after
    assert hashes_before == hashes_after


def test_repeated_load_does_not_grow_directory(source, tmp_path):
    from conftest import FIGI_A, TICKER_A, make_spec, synthetic_rows, \
        write_csv
    write_csv(tmp_path / "a.csv", rows=synthetic_rows(2))
    spec = make_spec(tmp_path, figi=FIGI_A, ticker=TICKER_A,
                     filename="a.csv")
    before = sorted(p.name for p in tmp_path.iterdir())
    for _ in range(3):
        source.load([spec])
    after = sorted(p.name for p in tmp_path.iterdir())
    assert before == after


# --- структурные границы этапа ----------------------------------------------------


def _camel_tokens(name: str) -> "set[str]":
    """Слова имени: snake_case/UPPER_CASE/camelCase -> lowercase слова."""
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name)
    tokens = re.split(r"[^A-Za-z0-9]+", text)
    return {token.lower() for token in tokens if token}


def test_public_api_contains_no_strategy_or_parameters():
    """Публичный API поставки исчерпывается источником данных и часами:
    никаких стратегий/параметров/порогов/фильтров/universe (ТЗ §6).
    Проверка по словам имени (не по «сырым» подстрокам: 'RecordError'
    не содержит слова 'order')."""
    import historical_engine
    public = set(historical_engine.__all__)
    forbidden_markers = {"strategy", "profile", "param", "threshold",
                         "filter", "universe", "signal", "risk",
                         "order", "fill", "position", "decision",
                         "execution", "pnl", "commission", "equity",
                         "drawdown"}
    for name in public:
        tokens = _camel_tokens(name)
        hit = tokens & forbidden_markers
        assert not hit, \
            f"публичное имя {name!r} нарушает границу HE-1 " \
            f"(маркеры {sorted(hit)})"


def test_package_exports_complete():
    import historical_engine
    assert historical_engine.__stage__ == "HE-1"
    for expected in ("HistoricalDataSource", "InstrumentFileSpec",
                     "HistoricalBar", "HistoricalDataset",
                     "HistoricalDatasetManifest", "SimulationClock"):
        assert expected in historical_engine.__all__
        assert hasattr(historical_engine, expected)
