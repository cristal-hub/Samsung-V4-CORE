# verification/h7_6_r4/conftest.py
# SAMSUNG V4 CORE — H7.6 — R4 — ТЕСТОВЫЙ HARNESS (прецедент R3/R2)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# РОЛЬ ЭТОГО ФАЙЛА (ТЗ R4 §13; план §10 harness-конвенции):
#   * детерминированный bootstrap sys.path (прецедент conftest R2/R3);
#   * регистрация маркеров h7_6_r4 и windows_integration;
#   * ПЕРЕИСПОЛЬЗОВАНИЕ fault-injection seam R2 без дублирования:
#     FakeWindowsApi загружается из файла verification/h7_6_r2/
#     conftest.py через importlib по явному пути — единый источник,
#     нулевой дрейф;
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
#     инициализации), read-only double'ов журналов и координатора;
#   * контрастные 8-полевые verbatim-записи с ЧЕСТНЫМИ формулами
#     record_sha256 слоёв (позиция/исполнение — six-field identity;
#     аудит — project_identity(payload));
#   * никакой случайности; системное время тестами не используется
#     (фиксированные строки времени в тестовых данных — данные, не часы).
#
# ГРАНИЦА ПРОВЕРКИ (ТЗ R4 §13/§15): подмена WinAPI допустима для
# fault-injection; тесты windows_integration исполняются на реальном
# Windows API и НЕ считаются пройденными на других хостах (SKIP с
# явной причиной REAL_WINDOWS_ONLY). R2/R3 Windows-приёмка — отдельное
# обязательство владельца.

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
                                   "platform",
                                   "durable_write_once.py")):
    raise pytest.UsageError(
        "H7_6_R4: не найден production-пакет durable_persistence/"
        "platform/durable_write_once.py — поставка R2 неполна")
if not os.path.isfile(os.path.join(
        _REPO_ROOT, "durable_persistence", "storage", "initialize.py")):
    raise pytest.UsageError(
        "H7_6_R4: не найден production-модуль durable_persistence/"
        "storage/initialize.py — поставка R3 неполна")
if not os.path.isfile(os.path.join(
        _REPO_ROOT, "durable_persistence", "flush", "coordinator.py")):
    raise pytest.UsageError(
        "H7_6_R4: не найден production-модуль durable_persistence/"
        "flush/coordinator.py — поставка R4 неполна")
_H2_VALIDATORS = os.path.join(
    _REPO_ROOT, "Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED", "validators")
if not os.path.isfile(os.path.join(_H2_VALIDATORS, "canonical.py")):
    raise pytest.UsageError(
        "H7_6_R4: не найден нормативный слой H2 validators/canonical.py "
        "— репозиторий неполон")

# --- переиспользование seam R2 (тот же файл-источник, без копии) ------------
_R2_CONFTEST_PATH = os.path.join(_VERIFICATION_DIR, "h7_6_r2",
                                 "conftest.py")
_spec = importlib.util.spec_from_file_location(
    "h7_6_r2_conftest_for_r4", _R2_CONFTEST_PATH)
_r2_conftest = importlib.util.module_from_spec(_spec)
sys.modules["h7_6_r2_conftest_for_r4"] = _r2_conftest
_spec.loader.exec_module(_r2_conftest)

FakeWindowsApi = _r2_conftest.FakeWindowsApi
FakeClock = _r2_conftest.FakeClock


# --- единая стратегия изоляции корней хранилища (R3/R4/R5) -------------------
# (исправление H76-TEST-HARNESS-CORRECTION-01; только stdlib,
# детерминированно; тела функций ИДЕНТИЧНЫ телам в conftest R3/R5 —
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


# --- принятые слои (только публичные read-only поверхности) -----------------
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.canonical import (  # noqa: E402
    canonical_sha256,
)
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.immutability import (  # noqa: E402
    deep_freeze,
    jsonable_copy,
)
from audit_ledger.dictionaries import AUDIT_JOURNAL_SOURCES  # noqa: E402
from audit_ledger.journal import journal_record_identity_payload  # noqa: E402
from audit_ledger.model import project_identity  # noqa: E402
from audit_ledger.reconcile import record_identity_for_digest  # noqa: E402
from audit_ledger.dictionaries import (  # noqa: E402
    LAYER_EXECUTION,
    LAYER_POSITION,
)

from durable_persistence.storage.initialize import (  # noqa: E402
    INITIALIZE_NEW,
    init_storage,
)
from durable_persistence.flush import (  # noqa: E402
    AckStore,
    FlushCoordinator,
    JournalSources,
    MetadataStore,
    SegmentStore,
)


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "h7_6_r4: тесты этапа R4 (FlushCoordinator + ACK_COMMIT)")
    config.addinivalue_line(
        "markers",
        "windows_integration: РЕАЛЬНЫЙ Windows API (kernel32); "
        "исполняется только на Windows (os.name == 'nt')",
    )


# --- фиксированные тестовые данные (никакой случайности; время —
# --- фиксированные СТРОКИ данных, не системные часы) -------------------------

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
    формулой record_sha256 слоя-владельца:
      * PJ/EJ — canonical_sha256 six-field identity (V-9=B);
      * AJ — canonical_sha256({…, project_identity(payload)})
        (audit_ledger AL-2).
    Значения verbatim; R4 их не пересчитывает — тестовые данные
    воспроизводят контракт источника."""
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
    append — тестовая операция воспроизведения журнала). Записи
    deep-frozen как в реальных слоях."""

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

    def count(self):
        return len(self._records)


def make_suffix(journal_key, first_index, count, *, kind_prefix=None):
    """Контрастный suffix: record_index подряд от first_index; kinds
    различимы (verbatim-порядок проверяется по содержимому)."""
    records = []
    for position in range(count):
        kwargs = {}
        if kind_prefix is not None:
            kwargs["kind"] = f"{kind_prefix}-{first_index + position:04d}"
        records.append(
            make_record(journal_key, first_index + position, **kwargs))
    return records


def tree_snapshot(root_path):
    """Детерминированный снимок состояния хранилища: путь → sha256
    содержимого (для проверок «ноль эффектов» при отказах)."""
    snapshot = {}
    for base, dirs, files in os.walk(root_path):
        dirs.sort()
        for name in sorted(files):
            full = os.path.join(base, name)
            relative = os.path.relpath(full, root_path)
            with open(full, "rb") as handle:
                snapshot[relative] = handle.read()
    return snapshot


def read_json(root_path, *parts):
    """Чтение артефакта хранилища как JSON (тест-инспекция)."""
    path = os.path.join(root_path, *parts)
    with open(path, "rb") as handle:
        return json.loads(handle.read().decode("utf-8"))


# --- fixtures ----------------------------------------------------------------

@pytest.fixture()
def fake_api():
    return FakeWindowsApi()


@pytest.fixture()
def storage_scope(tmp_path, monkeypatch):
    """Изолированная область хранилища одного теста (прецедент R3).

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

    def _make_root(name="r4-storage"):
        counter["next"] += 1
        return _isolated_storage_root(tmp_path, name, counter["next"])

    return _make_root


@pytest.fixture()
def make_storage(storage_scope, fake_api):
    """Фабрика ИНИЦИАЛИЗИРОВАННОГО хранилища: init_storage R3-C
    (единственная явная операция инициализации; R4 сам не
    инициализирует)."""

    def _make(name="r4-storage"):
        directory = storage_scope(name)
        root = init_storage(directory, mode=INITIALIZE_NEW, api=fake_api)
        return root

    return _make


@pytest.fixture()
def make_cycle(make_storage, fake_api):
    """Фабрика полного цикла: хранилище + три журнала-double + JournalSources
    + store'ы + координатор. Возврат — namespace-объект с полями:
    root, api, journals (dict pj/ej/aj), sources, segment_store,
    metadata_store, ack_store, coordinator."""

    class Cycle:
        pass

    def _make(name="r4-storage"):
        root = make_storage(name)
        journals = {key: SimpleJournal(key) for key in ("pj", "ej", "aj")}
        sources = JournalSources(
            pj=journals["pj"], ej=journals["ej"], aj=journals["aj"])
        segment_store = SegmentStore(root, api=fake_api)
        metadata_store = MetadataStore(root, api=fake_api)
        ack_store = AckStore(root, api=fake_api)
        coordinator = FlushCoordinator(
            root,
            segment_store=segment_store,
            metadata_store=metadata_store,
            ack_store=ack_store,
            journal_sources=sources,
        )
        cycle = Cycle()
        cycle.root = root
        cycle.api = fake_api
        cycle.journals = journals
        cycle.sources = sources
        cycle.segment_store = segment_store
        cycle.metadata_store = metadata_store
        cycle.ack_store = ack_store
        cycle.coordinator = coordinator
        return cycle

    return _make


def suffix_of(cycle, key, last_confirmed_index):
    """Дельта журнала после подтверждённой границы (публичный
    JournalSources.suffix_after; исходный порядок)."""
    return cycle.sources.suffix_after(
        key, last_confirmed_index=last_confirmed_index)


def flush_delta(cycle, *, last_confirmed=None):
    """flush() с дельтами всех трёх журналов от указанных границ
    (dict pj/ej/aj → last_confirmed_index; None → −1)."""
    if last_confirmed is None:
        last_confirmed = {"pj": -1, "ej": -1, "aj": -1}
    return cycle.coordinator.flush(
        suffix_pj=suffix_of(cycle, "pj", last_confirmed["pj"]),
        suffix_ej=suffix_of(cycle, "ej", last_confirmed["ej"]),
        suffix_aj=suffix_of(cycle, "aj", last_confirmed["aj"]),
    )


def boundary_of(result):
    """Подтверждённые границы из FlushResult (для следующего цикла).
    ВНИМАНИЕ: для журнала с пустой дельтой возвращает -1 (нулевая
    граница FlushResult); для мультипоколенных циклов с пропусками
    журналов используйте advance_boundary с carry-forward."""
    return {
        key: (envelopes[-1].last_record_index if envelopes else -1)
        for key, envelopes in result.segments.items()
    }


def advance_boundary(previous, result):
    """Локальная граница вызывающего ПОСЛЕ цикла с carry-forward:
    пустая дельта НЕ двигает границу журнала (план §6.6/§8.5)."""
    advanced = {}
    for key, envelopes in result.segments.items():
        if envelopes:
            advanced[key] = envelopes[-1].last_record_index
        else:
            advanced[key] = previous[key]
    return advanced
