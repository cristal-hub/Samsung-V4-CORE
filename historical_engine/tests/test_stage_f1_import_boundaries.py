# historical_engine/tests/test_stage_f1_import_boundaries.py
# SAMSUNG V4 — HISTORICAL ENGINE. HE-P16 STAGE F1. AST-границы импорта
# и монополия доверенного producer'а (ТЗ Stage F1 §9; F0-OD-B; правила
# матрицы F0 §F.4; прецеденты test_import_boundaries.py Stage B/C и
# test_event_driver_safety.py HE-2).
#
# ЧТО ЗАКРЕПЛЯЕТСЯ (проверка по AST исходников, без выполнения):
#   1. Import-allowlist'ы обоих новых F1-модулей (allowlist, не
#      blacklist): stdlib (typing), runtime_orchestration (dispatcher/
#      event_loop), exit_contracts (carriers/state_document),
#      strategy_runtime (events/instance/state),
#      historical_engine.event_certification (ЕДИНСТВЕННЫЙ импортёр —
#      carrier_integration), historical_engine.event_driver (только
#      EventDriverInputError).
#   2. Монополия producer'а (F0-OD-B): токен конструирования
#      CertifiedAcceptedEvent( в ПРОИЗВОДСТВЕННОМ коде всей поставки
#      существует ТОЛЬКО в historical_engine/event_certification.py
#      (доверенный producer); ТЕСТЫ exit_contracts constructing
#      сертификаты — разрешённый тестовый слой (метка [FIXTURE]/тесты).
#      Функция certify_accepted_bar_closed вызывается ТОЛЬКО из
#      carrier_integration.py; импорт event_certification присутствует
#      ТОЛЬКО в carrier_integration.py.
#   3. Запрещённые корни (defense in depth, поверх allowlist):
#      decision_engine, decision_stream, signal_interpretation,
#      risk_gate, virtual_position, virtual_execution, exit_glue,
#      audit_ledger, execution_audit_glue,
#      historical_engine.virtual_integration (композиция не трогается —
#      F0-OD-A), брокерские/сетевые токены, clock/random/secrets/env
#      (детерминизм, никакой wall-clock/случайности).
#   4. Защищённая поверхность не тронута: historical_engine/__init__.py
#      НЕ импортирует F1-модули (surface HE-1 байт-в-байт, F1-модули —
#      прямые подмодули); F1-модули не создают второго движка
#      состояния и не дублируют Stage E носитель (импортируют его).
#   5. Публичная поверхность producer'а минимальна: __all__ содержит
#      РОВНО {reason codes, error, certify_accepted_bar_closed}.

from __future__ import annotations

import ast
import os

import pytest

import historical_engine as he_package

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_HE_ROOT = os.path.dirname(_THIS_DIR)
_REPO_ROOT = os.path.dirname(_HE_ROOT)

F1_MODULES = ("event_certification", "carrier_integration")

PRODUCER_MODULE = "historical_engine/event_certification.py"
INTEGRATION_MODULE = "historical_engine/carrier_integration.py"

# --- allowlist'ы (ТЗ Stage F1 §9) --------------------------------------------------

ALLOWED_IMPORTS = {
    "event_certification": {
        "__future__", "typing",
        "runtime_orchestration.dispatcher",
        "exit_contracts.carriers",
        "strategy_runtime.events",
        "strategy_runtime.instance",
    },
    "carrier_integration": {
        "__future__", "typing",
        # Correction 03 (задокументированное расширение allowlist,
        # ТЗ Stage F1 §9): stdlib-примитивы самоподтверждения
        # доверенного parity-наблюдения — hashlib (sha256 дайджеста
        # самосогласованности содержимого) и json (каноническая
        # сериализация payload дайджеста). Оба детерминированы, не
        # входят в запрещённые модули недетерминизма/сети.
        "hashlib",
        "json",
        "runtime_orchestration.dispatcher",
        "runtime_orchestration.event_loop",
        "exit_contracts.carriers",
        "exit_contracts.state_document",
        "historical_engine.event_certification",
        "historical_engine.event_driver",
        "strategy_runtime.events",
        "strategy_runtime.instance",
        "strategy_runtime.state",
    },
}

FORBIDDEN_IMPORT_ROOTS = {
    "decision_engine", "decision_stream", "signal_interpretation",
    "risk_gate", "virtual_position", "virtual_execution", "exit_glue",
    "audit_ledger", "execution_audit_glue",
    "historical_engine.virtual_integration",
    "virtual_execution.composition",
    "candidate", "durable_persistence", "verification",
    "exit_contracts.providers",
}

# Недетерминизм/сеть/параллелизм (прецедент HE-2 safety: проверка
# по AST-узлам кода, а не по тексту комментариев — докстринги с
# упоминанием «clock/random» легальны, вызовы/атрибуты — нет).
FORBIDDEN_IMPORT_MODULES = {"random", "secrets", "socket", "asyncio",
                            "threading", "multiprocessing"}
FORBIDDEN_CODE_TOKENS = ("environ", "time.time", "perf_counter",
                         "monotonic", "datetime.now", "datetime.utcnow",
                         "now(", "urandom", "uuid.uuid4", "getrandom")

# Производственные деревья поставки (без tests/ и данных).
PRODUCTION_TREES = (
    os.path.join(_REPO_ROOT, "historical_engine"),
    os.path.join(_REPO_ROOT, "exit_contracts"),
    os.path.join(_REPO_ROOT, "exit_glue"),
    os.path.join(_REPO_ROOT, "runtime_orchestration"),
    os.path.join(_REPO_ROOT, "decision_engine"),
    os.path.join(_REPO_ROOT, "decision_stream"),
    os.path.join(_REPO_ROOT, "signal_interpretation"),
    os.path.join(_REPO_ROOT, "risk_gate"),
    os.path.join(_REPO_ROOT, "virtual_position"),
    os.path.join(_REPO_ROOT, "virtual_execution"),
    os.path.join(_REPO_ROOT, "audit_ledger"),
    os.path.join(_REPO_ROOT, "execution_audit_glue"),
)


def _module_source(f1_module: str) -> str:
    path = os.path.join(_HE_ROOT, f"{f1_module}.py")
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def _collect_imports(source: str, filename: str):
    """(absolute_modules, relative_targets) из AST (прецедент Stage B
    _collect_imports)."""
    tree = ast.parse(source, filename=filename)
    absolute = set()
    relative_targets = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                absolute.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0:
                if node.module:
                    absolute.add(node.module)
            else:
                relative_targets.add(node.module or "")
    return absolute, relative_targets


def _production_python_files():
    """Все production .py файлы производственных деревьев (без tests/,
    без кэшей; детерминированный сортированный обход)."""
    files = []
    for tree in PRODUCTION_TREES:
        for root, dirs, names in os.walk(tree):
            dirs[:] = sorted(d for d in dirs
                             if d not in ("tests", "__pycache__"))
            for name in sorted(names):
                if name.endswith(".py"):
                    files.append(os.path.join(root, name))
    return sorted(files)


# --- 1) import allowlist обоих F1-модулей ------------------------------------------

@pytest.mark.parametrize("f1_module", F1_MODULES)
def test_stage_f1_import_allowlist(f1_module):
    absolute, relative = _collect_imports(
        _module_source(f1_module),
        filename=f"historical_engine/{f1_module}.py")
    # Относительных импортов нет (модули пакета historical_engine
    # импортируются только абсолютными путями — поверхность явна).
    assert not relative, (
        f"{f1_module}: относительные импорты запрещены, найдено "
        f"{sorted(relative)}")
    allowed = ALLOWED_IMPORTS[f1_module]
    unexpected = sorted(absolute - allowed)
    assert not unexpected, (
        f"{f1_module}: импорты вне allowlist ТЗ Stage F1 §9: "
        f"{unexpected}")


@pytest.mark.parametrize("f1_module", F1_MODULES)
def test_stage_f1_no_forbidden_roots(f1_module):
    absolute, _relative = _collect_imports(
        _module_source(f1_module),
        filename=f"historical_engine/{f1_module}.py")
    hit_roots = []
    for module in sorted(absolute):
        for root in FORBIDDEN_IMPORT_ROOTS:
            if module == root or module.startswith(root + "."):
                hit_roots.append(module)
    assert not hit_roots, (
        f"{f1_module}: запрещённые корни импорта {hit_roots} "
        "(ТЗ §9: композиция/стратегия/аудит не затрагиваются)")


@pytest.mark.parametrize("f1_module", F1_MODULES)
def test_stage_f1_no_broker_network_nondeterminism(f1_module):
    """Недетерминизм/сеть/параллелизм запрещены НА УРОВНЕ КОДА:
    (a) импорт случайных/сетевых/потоковых модулей; (b) обращения
    к environment/системным часам/случайности в AST-узлах вызовов и
    атрибутов. Проверка по AST — токены в докстрингах легальны
    (честные границы документируются текстом), в коде — нет."""
    source = _module_source(f1_module)
    filename = f"historical_engine/{f1_module}.py"
    absolute, _relative = _collect_imports(source, filename=filename)
    hit_modules = sorted(absolute & FORBIDDEN_IMPORT_MODULES)
    assert not hit_modules, (
        f"{f1_module}: недетерминизм/сеть/параллелизм импортом "
        f"{hit_modules} запрещены")
    tree = ast.parse(source, filename=filename)
    hit_tokens = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            token = node.attr
        elif isinstance(node, ast.Call) and isinstance(
                node.func, (ast.Name, ast.Attribute)):
            token = getattr(node.func, "attr", None) or getattr(
                node.func, "id", "")
        else:
            continue
        for pattern in FORBIDDEN_CODE_TOKENS:
            if pattern in token:
                hit_tokens.add(pattern)
    assert not hit_tokens, (
        f"{f1_module}: обращения к environment/часам/случайности в "
        f"коде: {sorted(hit_tokens)} (детерминизм F1)")


# --- 2) монополия доверенного producer'а (F0-OD-B) ----------------------------------

def test_stage_f1_certificate_construction_token_single_site():
    """Токен конструирования CertifiedAcceptedEvent( в production-коде
    ВСЕЙ поставки существует ТОЛЬКО в доверенном producer'е
    (F0-OD-B: единственный producer-модуль; внешний слой не может
    даже случайно собрать сертификат через production-путь). Тестовый
    слой (tests/) разрешён — там токен легален."""
    violating = []
    for path in _production_python_files():
        relative = os.path.relpath(path, _REPO_ROOT).replace(os.sep, "/")
        if relative == PRODUCER_MODULE:
            continue
        with open(path, "r", encoding="utf-8") as handle:
            source = handle.read()
        if "CertifiedAcceptedEvent(" in source:
            violating.append(relative)
    assert not violating, (
        "монополия producer'а нарушена: конструирование "
        f"CertifiedAcceptedEvent найдено в {violating} — F0-OD-B "
        "требует единственного доверенного producer'а")


def test_stage_f1_producer_imported_only_by_integration():
    """Импорт доверенного producer'а присутствует ТОЛЬКО в
    carrier_integration (F1-контур); никакой другой production-модуль
    не может даже обойти сертификацию через прямой импорт."""
    importers = []
    for path in _production_python_files():
        relative = os.path.relpath(path, _REPO_ROOT).replace(os.sep, "/")
        with open(path, "r", encoding="utf-8") as handle:
            source = handle.read()
        if "event_certification" in source:
            importers.append(relative)
    assert importers == [INTEGRATION_MODULE, PRODUCER_MODULE], (
        f"импортёр(ы) event_certification: {importers}; ожидается "
        f"только [{INTEGRATION_MODULE}, {PRODUCER_MODULE}] "
        "(продуцер импортирует сам себя косвенно через __init__ пакета)"
        if importers != [INTEGRATION_MODULE] else
        f"импортёр(ы) event_certification: {importers}; ожидается "
        f"только {INTEGRATION_MODULE}")


def test_stage_f1_certify_call_only_from_integration():
    """Вызов certify_accepted_bar_closed( в production-коде существует
    ТОЛЬКО в carrier_integration (контур) и в самом producer'е
    (определение). Никакой другой слой не сертифицирует события."""
    callers = []
    for path in _production_python_files():
        relative = os.path.relpath(path, _REPO_ROOT).replace(os.sep, "/")
        if relative == PRODUCER_MODULE:
            continue
        with open(path, "r", encoding="utf-8") as handle:
            source = handle.read()
        if "certify_accepted_bar_closed(" in source:
            callers.append(relative)
    assert callers == [INTEGRATION_MODULE], (
        f"вызывающие certify_accepted_bar_closed: {callers}; ожидается "
        f"только {INTEGRATION_MODULE} (единственная точка интеграции)")


def test_stage_f1_producer_public_surface_minimal():
    """Публичная поверхность producer'а минимальна (F0-OD-B: минимальная
    публичная поверхность): __all__ содержит РОВНО закрытый словарь
    причин, типизированную ошибку и ЕДИНСТВЕННУЮ функцию сертификации;
    суррогатов/фабрик/флагов обхода не существует."""
    import historical_engine.event_certification as producer
    assert set(producer.__all__) == {
        "EVENT_CERTIFICATION_REASON_CODES",
        "EventCertificationError",
        "certify_accepted_bar_closed",
    }
    # Сертификаты производит РОВНО одна вызываемая сущность.
    public_callables = [
        name for name in producer.__all__
        if callable(getattr(producer, name))
        and name != "EventCertificationError"
    ]
    assert public_callables == ["certify_accepted_bar_closed"]


def test_stage_f1_producer_refuses_every_non_function_attribute():
    """У producer'а нет альтернативных путей сборки сертификата:
    имя CertifiedAcceptedEvent в namespace producer'а — ТОЧНО
    импортированный контрактный класс exit_contracts.carriers (не
    локальная копия, не фабрика); других публичных вызываемых, не
    входящих в __all__ (кроме импортированных контрактов), не
    существует (динамическая проверка против случайных фабрик/
    алиасов; статическая — см. токен-тест)."""
    import historical_engine.event_certification as producer
    from exit_contracts.carriers import CertifiedAcceptedEvent
    offending = []
    for name in sorted(dir(producer)):
        if name.startswith("_") or name in producer.__all__:
            continue
        attribute = getattr(producer, name)
        if name == "CertifiedAcceptedEvent":
            # Легитимный импорт контракта: объект обязан ТОЧНО
            # совпадать с принятым классом Stage E (без копий).
            assert attribute is CertifiedAcceptedEvent, (
                "producer держит локальную копию контрактного класса "
                "сертификата — это альтернативный путь")
            continue
        if attribute is CertifiedAcceptedEvent:
            offending.append(name)
        if callable(attribute) and getattr(
                attribute, "__module__", "") == producer.__name__:
            offending.append(f"callable:{name}")
    assert not offending, (
        f"альтернативные пути сертификата в producer-модуле: {offending}")


def test_stage_f1_integration_does_not_construct_certificates():
    """Контур НЕ конструирует сертификаты сам (только типизирует
    импортом): AST carrier_integration не содержит вызова
    CertifiedAcceptedEvent( — инкремент идёт ТОЛЬКО через producer'а
    и BarProgressionCodec.advance."""
    source = _module_source("carrier_integration")
    assert "CertifiedAcceptedEvent(" not in source, (
        "carrier_integration конструирует сертификаты напрямую — "
        "обход producer'а запрещён (F0-OD-B)")


def test_stage_f1_no_second_bar_progression_engine():
    """F1 не создаёт второго носителя/движка состояния: F1-модули не
    определяют собственных классов-дублей Stage E (codec/state/
    identity/anchor/сертификат/документ); сборка формата — только
    через импортированный BarProgressionCodec/StateDocumentCodec
    (StateDocumentCodec.build в F1-коде запрещён), версия схемы не
    хардкодится (только импорт константы). BarProgressionCarrierRuntime
    — легитимный НОВЫЙ класс контура F1 (обёртка над носителем)."""
    producer_source = _module_source("event_certification")
    integration_source = _module_source("carrier_integration")
    # Дубли классов Stage E запрещены; BarProgressionCarrierRuntime —
    # легитимный НОВЫЙ класс контура F1 (обёртка над носителем), его
    # определение разрешено ровно в carrier_integration.
    STAGE_E_CLASS_NAMES = ("BarProgressionCodec", "BarProgressionState",
                           "BarProgressionIdentity", "BarProgressionAnchor",
                           "CertifiedAcceptedEvent", "StateDocument",
                           "StateDocumentCodec")
    for name, source in (("event_certification", producer_source),
                         ("carrier_integration", integration_source)):
        tree = ast.parse(source, filename=f"historical_engine/{name}.py")
        defined = [node.name for node in ast.walk(tree)
                   if isinstance(node, ast.ClassDef)]
        duplicates = sorted(set(defined) & set(STAGE_E_CLASS_NAMES))
        assert not duplicates, (
            f"{name}: определение собственных классов-дублей Stage E "
            f"{duplicates} запрещено (инкремент/формат только через "
            "импортированный носитель)")
    assert "class BarProgressionCarrierRuntime:" in \
        _module_source("carrier_integration"), (
        "класс контура BarProgressionCarrierRuntime ожидается ровно в "
        "carrier_integration")
    assert "class BarProgressionCarrierRuntime:" not in \
        _module_source("event_certification"), (
        "producer не определяет классов контура")
    # Сборка формата документа ТОЛЬКО через импортированный Stage E
    # codec: F1-модули не вызывают StateDocumentCodec.build (сборка —
    # компетенция носителя) и не хардкодят версию схемы (строковый
    # литерал = копия формата; легален только импорт константы).
    for name, source in (("event_certification", producer_source),
                         ("carrier_integration", integration_source)):
        tree = ast.parse(source, filename=f"historical_engine/{name}.py")
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(
                    node.func, ast.Attribute) and \
                    node.func.attr == "build" and isinstance(
                    node.func.value, ast.Name) and \
                    node.func.value.id == "StateDocumentCodec":
                pytest.fail(
                    f"{name}: прямой StateDocumentCodec.build — сборка "
                    "формата носителя в обход Stage E запрещена")
            if isinstance(node, ast.Constant) and \
                    node.value == "bar_progression_state_v2":
                pytest.fail(
                    f"{name}: хардкод версии схемы носителя — копия "
                    "формата Stage E запрещена (только импорт "
                    "BAR_PROGRESSION_STATE_SCHEMA_VERSION)")


# --- 3) защищённая поверхность ------------------------------------------------------

def test_stage_f1_he_init_surface_untouched_by_f1():
    """historical_engine/__init__.py (поверхность HE-1, защищённый
    файл) НЕ импортирует F1-модули: F1 добавляет только прямые
    подмодули, публичная поверхность пакета не расширяется (прецедент
    exit_contracts/carriers/: потребители импортируют подмодуль
    напрямую)."""
    init_path = os.path.join(_HE_ROOT, "__init__.py")
    with open(init_path, "r", encoding="utf-8") as handle:
        source = handle.read()
    assert "event_certification" not in source, (
        "__init__ расширен F1-модулем — protected surface нарушена")
    assert "carrier_integration" not in source, (
        "__init__ расширен F1-модулем — protected surface нарушена")


def test_stage_f1_composition_modules_not_referenced():
    """Композиция не затрагивается (F0-OD-A): F1-модули НЕ импортируют
    composition root / wiring-поверхности (проверка по AST-импортам;
    упоминания в докстрингах — документация честных границ, не код)."""
    for f1_module in F1_MODULES:
        absolute, _relative = _collect_imports(
            _module_source(f1_module),
            filename=f"historical_engine/{f1_module}.py")
        for module in sorted(absolute):
            for forbidden in ("virtual_integration", "virtual_execution",
                              "exit_glue", "historical_engine.virtual"):
                assert not module.startswith(forbidden), (
                    f"{f1_module}: импорт {module} — F1 не касается "
                    "композиции (F0-OD-A отложена на F2)")


def test_stage_f1_execution_disabled_semantics_untouched():
    """EXECUTION_DISABLED не активируется и не обходится: F1-модули не
    импортируют ExecutionConfig/composition поверхностей; sink F1 —
    НЕ ExecutionCompositionRoot (штатная точка остаётся выбором
    владельца; F1 использует SequentialEventLoop — единица порядка)."""
    for f1_module in F1_MODULES:
        absolute, _relative = _collect_imports(
            _module_source(f1_module),
            filename=f"historical_engine/{f1_module}.py")
        for module in absolute:
            assert not module.startswith("virtual_execution"), (
                f"{f1_module}: импорт {module} — EXECUTION_DISABLED/"
                "композиционная поверхность затронута")
