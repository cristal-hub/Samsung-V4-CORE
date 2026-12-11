# verification/h7_6_r5/conftest.py
# SAMSUNG V4 CORE — H7.6 — R5 — ТЕСТОВЫЙ HARNESS (прецедент R2/R3/R4)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# РОЛЬ ЭТОГО ФАЙЛА (ТЗ R5-IMPLEMENTATION-01 §17):
#   * детерминированный bootstrap sys.path (прецедент conftest
#     R2/R3/R4);
#   * регистрация маркеров h7_6_r5 / windows_integration;
#   * ПЕРЕИСПОЛЬЗОВАНИЕ fault-injection seam R2 без дублирования:
#     FakeWindowsApi загружается из verification/h7_6_r2/conftest.py
#     через importlib по явному пути — единый источник, нулевой дрейф;
#   * изоляция tmp_path (исправление H76-TEST-HARNESS-CORRECTION-01):
#     рабочая каталог-точка каждого теста переносится в его tmp_path
#     (monkeypatch.chdir); стратегия корня хранилища —
#     платформенно-зависимая и ЕДИНАЯ для R3/R4/R5 (см. conftest R3):
#     POSIX — Windows-стиль имена ("C:\\<name>") как относительные
#     имена внутри tmp_path; Windows — абсолютные пути
#     "<tmp_path>\\<name>" внутри физически изолированного каталога
#     конкретного теста (никаких записей в общие каталоги корня
#     диска, контракт StorageRoot сохранён; при tmp_path вне диска C:
#     — fail-closed диагностика H76_TMP_VOLUME_NOT_C);
#   * фабрики хранилища (init_storage R3 — единственная явная операция
#     инициализации) и flush-циклов через ПУБЛИЧНЫЙ FlushCoordinator
#     R4 (синтетические журналы-double с ЧЕСТНЫМИ формулами
#     record_sha256 слоёв);
#   * тестовые коррупторы (simulate окна W-β/внешние повреждения):
#     запись/усечение/порча байтов выполняется ТОЛЬКО тестовым кодом
#     над СИНТЕТИЧЕСКИМИ хранилищами; production-код R5 остаётся
#     строго read-only (проверяется тестами G57/G63).
#
# Никакой случайности; системное время не используется (фиксированные
# строки времени в тестовых данных — данные, не часы).

import importlib.util
import json
import os
import sys

import pytest

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_VERIFICATION_DIR = os.path.dirname(_THIS_DIR)
_REPO_ROOT = os.path.dirname(_VERIFICATION_DIR)

if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

# --- fail-closed: наличие production-пакетов --------------------------------
if not os.path.isfile(os.path.join(_REPO_ROOT, "durable_persistence",
                                   "recovery", "engine.py")):
    raise pytest.UsageError(
        "H7_6_R5: не найден production-пакет "
        "durable_persistence/recovery/engine.py — поставка R5 неполна")
if not os.path.isfile(os.path.join(_REPO_ROOT, "durable_persistence",
                                   "flush", "coordinator.py")):
    raise pytest.UsageError(
        "H7_6_R5: не найден production-модуль "
        "durable_persistence/flush/coordinator.py — поставка R4 неполна")
if not os.path.isfile(os.path.join(
        _REPO_ROOT, "durable_persistence", "storage", "initialize.py")):
    raise pytest.UsageError(
        "H7_6_R5: не найден production-модуль "
        "durable_persistence/storage/initialize.py — поставка R3 неполна")

# --- переиспользование seam R2 (тот же файл-источник, без копии) ------------
_R2_CONFTEST_PATH = os.path.join(_VERIFICATION_DIR, "h7_6_r2",
                                 "conftest.py")
_spec = importlib.util.spec_from_file_location(
    "h7_6_r2_conftest_for_r5", _R2_CONFTEST_PATH)
_r2_conftest = importlib.util.module_from_spec(_spec)
sys.modules["h7_6_r2_conftest_for_r5"] = _r2_conftest
_spec.loader.exec_module(_r2_conftest)

FakeWindowsApi = _r2_conftest.FakeWindowsApi


# --- единая стратегия изоляции корней хранилища (R3/R4/R5) -------------------
# (исправление H76-TEST-HARNESS-CORRECTION-01; только stdlib,
# детерминированно; тела функций ИДЕНТИЧНЫ телам в conftest R3/R4 —
# согласованное поведение трёх наборов, нулевой дрейф)

_WINDOWS_DRIVE_C = "C:"


def _require_windows_tmp_on_c_drive(base_dir):
    """Fail-closed диагностика конфигурации (только Windows).

    Тесты хард-утверждают лексический контракт StorageRoot
    (volume_root == "C:\\" для корней storage_scope), а физическая
    изоляция достигается размещением корня внутри tmp_path. Если
    tmp_path находится на другом диске, оба требования одновременно
    невыполнимы; молча менять контракт или писать вне изолированной
    области запрещено — конфигурация фиксируется явным отказом с
    точным remediation.
    """
    drive = os.path.splitdrive(str(base_dir))[0]
    if drive.upper() != _WINDOWS_DRIVE_C:
        pytest.fail(
            "H76_TMP_VOLUME_NOT_C: временный каталог pytest находится "
            f"на томе {drive!r}, а не на 'C:'. Наборы R3/R4/R5 "
            "проверяют лексический контракт StorageRoot "
            "(volume_root == 'C:\\\\') и обязаны оставаться в "
            "физически изолированной области tmp_path; молча менять "
            "контракт или записывать вне изоляции запрещено. "
            "Запустите pytest с --basetemp на диске C: (например, "
            "--basetemp=C:\\h76-tmp) либо задайте TMPDIR на диске C:.",
            pytrace=False,
        )


def _isolated_storage_root(base_dir, name, index):
    """Корень хранилища для одного теста (единая стратегия R3/R4/R5).

    Windows: абсолютный путь с явным диском и явным корнем внутри
    физически изолированного tmp_path теста (никаких общих каталогов
    в корне диска; tmp_path уникален для каждого теста и запуска).
    POSIX: Windows-стиль имя "C:\\<name>-<n>", разрешаемое
    относительно рабочего каталога теста (tmp_path); fault-injection
    seam R2 не изменяется.
    """
    if os.name == "nt":
        return os.path.join(str(base_dir), f"{name}-{index}")
    return f"C:\\{name}-{index}"


# --- принятые поверхности (только публичные read-only API) -------------------
from audit_ledger.dictionaries import AUDIT_JOURNAL_SOURCES  # noqa: E402
from audit_ledger.model import project_identity  # noqa: E402
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical import (  # noqa: E402
    canonical_sha256,
)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.immutability import (  # noqa: E402
    deep_freeze,
    jsonable_copy,
)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.persistence import (  # noqa: E402
    stamp_document,
)
from durable_persistence.flush import (  # noqa: E402
    AckStore,
    FlushCoordinator,
    JournalSources,
    MetadataStore,
    SegmentStore,
    canonical_bytes,
    parse_canonical_bytes,
)
from durable_persistence.recovery import (  # noqa: E402
    INITIALIZE_NEW,
    RECOVER_EXISTING,
    RecoveryOutcome,
    run_recovery,
)
from durable_persistence.storage.initialize import init_storage  # noqa: E402


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "h7_6_r5: тесты этапа R5 (read-only recovery engine N0–N4)")
    config.addinivalue_line(
        "markers",
        "windows_integration: РЕАЛЬНЫЙ Windows API (kernel32); "
        "исполняется только на Windows (os.name == 'nt')",
    )


# --- фиксированные тестовые данные (никакой случайности) ----------------------

EVENT_TIME = "2026-01-01T00:00:00Z"
PROCESSING_TIMESTAMP = "2026-01-01T00:00:01Z"
RUNTIME_INSTANCE_ID = "rt-instance-0001"

JOURNAL_SOURCE_BY_KEY = {
    "pj": "POSITION",
    "ej": "EXECUTION",
    "aj": AUDIT_JOURNAL_SOURCES[0],  # РОВНО "LEDGER" (DATA_CONTRACTS §8)
}

DEFAULT_KINDS = {
    "pj": "transition",
    "ej": "order_created",
    "aj": "ledger_event",
}

JOURNAL_DIRNAME_BY_KEY = {
    "pj": "position_journal",
    "ej": "execution_journal",
    "aj": "audit_journal",
}


def _six_field_identity(record):
    """Six-field identity-форма (прецедент virtual_position/journal.py)."""
    return {
        "record_index": record["record_index"],
        "kind": record["kind"],
        "source": record["source"],
        "runtime_instance_id": record["runtime_instance_id"],
        "event_time": record["event_time"],
        "payload": record["payload"],
    }


def make_record(journal, index, *, kind=None, payload=None,
                runtime_instance_id=RUNTIME_INSTANCE_ID,
                event_time=EVENT_TIME,
                processing_timestamp=PROCESSING_TIMESTAMP,
                source=None):
    """8-полевая verbatim-запись (JOURNAL_OWNERSHIP §2) с ЧЕСТНОЙ
    формулой record_sha256 слоя-владельца (прецедент conftest R4):
      * PJ/EJ — canonical_sha256 six-field identity (V-9=B);
      * AJ — canonical_sha256({…, project_identity(payload)})
        (audit_ledger AL-2)."""
    if journal not in JOURNAL_SOURCE_BY_KEY:
        raise ValueError(f"journal must be pj|ej|aj; got {journal!r}")
    if kind is None:
        kind = f"{DEFAULT_KINDS[journal]}-{index:04d}"
    if payload is None:
        payload = {"seq": index, "journal": journal}
    if source is None:
        source = JOURNAL_SOURCE_BY_KEY[journal]
    base = {
        "record_index": index,
        "kind": kind,
        "source": source,
        "runtime_instance_id": runtime_instance_id,
        "event_time": event_time,
        "payload": payload,
    }
    if journal == "aj":
        identity = {
            "record_index": base["record_index"],
            "kind": base["kind"],
            "source": base["source"],
            "runtime_instance_id": base["runtime_instance_id"],
            "event_time": base["event_time"],
            "payload": project_identity(jsonable_copy(base["payload"])),
        }
        record_sha256 = canonical_sha256(jsonable_copy(identity))
    else:
        record_sha256 = canonical_sha256(
            jsonable_copy(_six_field_identity(base)))
    record = dict(base)
    record["record_sha256"] = record_sha256
    record["processing_timestamp"] = processing_timestamp
    return record


class SimpleJournal:
    """Read-only-совместимый double журнала (публичный all_records();
    append — тестовая операция воспроизведения журнала)."""

    def __init__(self, journal_key):
        self._key = journal_key
        self._records = []

    def append_record(self, record):
        self._records.append(deep_freeze(jsonable_copy(dict(record))))

    def extend_records(self, records):
        for record in records:
            self.append_record(record)

    def all_records(self):
        return tuple(self._records)


def tree_snapshot(root_path):
    """Детерминированный снимок состояния хранилища: относительный
    путь → sha256 содержимого (для read-only инварианта G58/G59)."""
    snapshot = {}
    for base, dirs, files in os.walk(root_path):
        dirs.sort()
        for name in sorted(files):
            full = os.path.join(base, name)
            relative = os.path.relpath(full, root_path)
            with open(full, "rb") as handle:
                snapshot[relative.replace(os.sep, "/")] = \
                    handle.read()
    return snapshot


def read_json(root_path, *parts):
    """Чтение артефакта хранилища как строгого canonical JSON
    (тест-инспекция)."""
    path = os.path.join(root_path, *parts)
    with open(path, "rb") as handle:
        return parse_canonical_bytes(handle.read())


def read_raw(root_path, *parts):
    path = os.path.join(root_path, *parts)
    with open(path, "rb") as handle:
        return handle.read()


def write_raw(root_path, *parts, payload):
    """ТЕСТОВЫЙ корруптор: прямая запись байтов в синтетическое
    хранилище (имитация окна W-β/внешнего вмешательства; production-
    код R5 в эти пути не пишется — проверяется AST-аудитом G63)."""
    path = os.path.join(root_path, *parts)
    with open(path, "wb") as handle:
        handle.write(payload)


def write_document(root_path, *parts, document, stamp=False):
    """ТЕСТОВЫЙ корруптор: перезапись артефакта каноническими байтами
    изменённого документа (stamp=True — пересчитать штамп H2 сегмента,
    как это делал бы нормативный писатель)."""
    document = dict(document)
    if stamp:
        document = stamp_document(document)
    write_raw(root_path, *parts, payload=canonical_bytes(document))


def drop_final_newline(root_path, *parts):
    """ТЕСТОВЫЙ корруптор окна W-β: усечение финального '\\n'
    (байты содержимого остаются каноническими — нормативная частичная
    форма N-07(в))."""
    raw = read_raw(root_path, *parts)
    assert raw.endswith(b"\n")
    write_raw(root_path, *parts, payload=raw[:-1])


def read_bytes(root_path, *parts):
    return read_raw(root_path, *parts)


# --- fixtures ----------------------------------------------------------------

@pytest.fixture()
def fake_api():
    return FakeWindowsApi()


@pytest.fixture()
def storage_scope(tmp_path, monkeypatch):
    """Изолированная область хранилища одного теста (прецедент R3/R4).

    Единая платформенно-зависимая стратегия (_isolated_storage_root):
    Windows — абсолютный путь "<tmp_path>\\<name>-<n>" внутри
    физически изолированного tmp_path теста (контракт StorageRoot
    сохранён; при tmp_path вне диска C: — fail-closed диагностика
    H76_TMP_VOLUME_NOT_C); POSIX — Windows-стиль имя
    "C:\\<name>-<n>", разрешаемое относительно рабочего каталога
    (tmp_path).
    """
    monkeypatch.chdir(tmp_path)
    if os.name == "nt":
        _require_windows_tmp_on_c_drive(tmp_path)
    counter = {"next": 0}

    def _make_root(name="r5-storage"):
        counter["next"] += 1
        return _isolated_storage_root(tmp_path, name, counter["next"])

    return _make_root


@pytest.fixture()
def make_storage(storage_scope, fake_api):
    """Фабрика ИНИЦИАЛИЗИРОВАННОГО хранилища: init_storage R3
    (единственная явная операция инициализации; R5 не инициализирует)."""

    def _make(name="r5-storage"):
        directory = storage_scope(name)
        return init_storage(directory, mode=INITIALIZE_NEW, api=fake_api)

    return _make


class Cycle:
    """Хранилище + три журнала-double + координатор R4 (namespace)."""


@pytest.fixture()
def make_cycle(make_storage, fake_api):
    """Фабрика полного цикла: хранилище + три журнала-double +
    JournalSources + store'ы + координатор (прецедент conftest R4)."""

    def _make(name="r5-storage"):
        root = make_storage(name)
        journals = {key: SimpleJournal(key) for key in ("pj", "ej", "aj")}
        sources = JournalSources(
            pj=journals["pj"], ej=journals["ej"], aj=journals["aj"])
        cycle = Cycle()
        cycle.root = root
        cycle.root_path = root.path
        cycle.api = fake_api
        cycle.journals = journals
        cycle.sources = sources
        cycle.segment_store = SegmentStore(root, api=fake_api)
        cycle.metadata_store = MetadataStore(root, api=fake_api)
        cycle.ack_store = AckStore(root, api=fake_api)
        cycle.coordinator = FlushCoordinator(
            root,
            segment_store=cycle.segment_store,
            metadata_store=cycle.metadata_store,
            ack_store=cycle.ack_store,
            journal_sources=sources,
        )
        cycle.last_confirmed = {"pj": -1, "ej": -1, "aj": -1}
        cycle.generations = 0
        return cycle

    return _make


def append_records(cycle, key, count):
    """Дописать count записей в журнал-double (record_index подряд от
    последней подтверждённой границы)."""
    first = cycle.last_confirmed[key] + 1
    cycle.journals[key].extend_records(
        make_record(key, index) for index in range(first, first + count))


def flush_cycle(cycle, counts):
    """ОДИН полный flush-цикл R4: дельты трёх журналов заданных
    размеров (0 — пустая дельта: сегмент не создаётся, carry-forward).
    Обновляет last_confirmed/generations. Возврат — FlushResult."""
    append_records(cycle, "pj", counts.get("pj", 0))
    append_records(cycle, "ej", counts.get("ej", 0))
    append_records(cycle, "aj", counts.get("aj", 0))
    result = cycle.coordinator.flush(
        suffix_pj=cycle.sources.suffix_after(
            "pj", last_confirmed_index=cycle.last_confirmed["pj"]),
        suffix_ej=cycle.sources.suffix_after(
            "ej", last_confirmed_index=cycle.last_confirmed["ej"]),
        suffix_aj=cycle.sources.suffix_after(
            "aj", last_confirmed_index=cycle.last_confirmed["aj"]),
    )
    for key, envelopes in result.segments.items():
        if envelopes:
            cycle.last_confirmed[key] = envelopes[-1].last_record_index
    cycle.generations += 1
    return result


def flush_cycles(cycle, specs):
    """Несколько циклов подряд (список словарей счётчиков)."""
    results = []
    for counts in specs:
        results.append(flush_cycle(cycle, counts))
    return results


def recover(cycle, *, api=None):
    """run_recovery над хранилищем цикла (read-only; api — seam R2)."""
    return run_recovery(cycle.root_path, RECOVER_EXISTING,
                        api=api or cycle.api)


def segment_path(cycle_or_root, key, generation, index=1):
    root = getattr(cycle_or_root, "root_path", cycle_or_root)
    return os.path.join(root, "journals",
                        JOURNAL_DIRNAME_BY_KEY[key],
                        f"segment-{generation:06d}-{index:04d}.json")


def ack_path(cycle_or_root, generation):
    root = getattr(cycle_or_root, "root_path", cycle_or_root)
    return os.path.join(root, "acks", f"ack-{generation:06d}.json")


def metadata_path(cycle_or_root, generation):
    root = getattr(cycle_or_root, "root_path", cycle_or_root)
    return os.path.join(root, "metadata",
                        f"metadata-{generation:06d}.json")
