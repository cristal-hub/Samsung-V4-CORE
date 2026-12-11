# verification/h7_6_r7/test_r7_structural.py
# SAMSUNG V4 CORE — H7.6 — R7 — СТРУКТУРНЫЕ ТЕСТЫ БЕЗОПАСНОСТИ
# (план R6/R7 §10.4; ТЗ R7 §11 группа J; Stage 0 §12; L-1/L-17/L-21).
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Структурный контроль поставки R7 (прецедент G57/G63 R5; AST-аудит):
#   * crosslayer.py — ТОЛЬКО чтение (ноль write/delete/rename/truncate/
#     mkdir, open() отсутствует вовсе — дискового I/O нет);
#   * никаких write-поверхностей (durable_write_once/init_storage/
#     FlushCoordinator), никакой сети/брокера/секретов/времени;
#   * никаких новых публичных исключений/enum/состояний;
#   * deliver() — РОВНО один вызов (никаких авто-повторов);
#   * никакой приватной инъекции в слои (_records.append и т.п.);
#   * якорные формулировки: PI-2 НЕ заявляется доказанным (L-1);
#     witness-гейты НЕ заявляются выполненными (Mode N).

import ast
import os

import pytest

MARKER = pytest.mark.h7_6_r7

_CROSSLAYER_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))),
    "durable_persistence", "recovery", "crosslayer.py")

_FORBIDDEN_ROOT_MODULES = frozenset((
    "socket", "ssl", "urllib", "http", "requests", "ftplib", "smtplib",
    "subprocess", "multiprocessing", "threading", "asyncio",
    "secrets", "getpass", "time", "datetime", "random",
))

_FORBIDDEN_TOKENS = (
    "durable_write_once", "init_storage", "FlushCoordinator",
    "broker", "order_submit", "place_order", "cancel_order",
    "execution_enabled = True", "os.remove", "os.rename", "os.rmdir",
    "shutil", "os.mkdir", "os.makedirs", "os.truncate", "resume_token",
    "checkpoint_path", "session_journal_path",
)

_FORBIDDEN_WRITE_CALLS = frozenset((
    "remove", "unlink", "rename", "replace", "rmdir", "mkdir",
    "makedirs", "truncate", "write", "writelines",
))

_INTERNAL_RESULT_CLASSES = frozenset((
    "DeliverEvidence", "FillPairEvidence", "ResetCellClassification",
    "RecoverySessionEvidence", "AcceptanceCondition",
    "CrossLayerEvidence", "FinalRecoveryReport",
))

_FORBIDDEN_PRIVATE_MUTATIONS = (
    "_records.append", "_journal.append", "_chain.append",
    "._append", "_dedup_registry[", "_op_registry[",
)


def _source():
    with open(_CROSSLAYER_PATH, "r", encoding="utf-8") as handle:
        return handle.read()


def _code_only():
    """Исходный код БЕЗ комментариев (token-контроль относится к коду;
    нормативные комментарии documenting запрещённых операций легальны)."""
    lines = []
    for line in _source().splitlines():
        stripped = line
        position = 0
        in_string = None
        while position < len(stripped):
            char = stripped[position]
            if in_string:
                if char == in_string:
                    in_string = None
            elif char in ("'", '"'):
                in_string = char
            elif char == "#":
                stripped = stripped[:position]
                break
            position += 1
        lines.append(stripped)
    return "\n".join(lines)


def _tree():
    return ast.parse(_source(), filename="crosslayer.py")


@MARKER
class TestCrosslayerStructural:
    """Структурные гарантии поставки R7 (план §10.4; ТЗ §11-J)."""

    def test_no_disk_io_at_all(self):
        """crosslayer.py не открывает файлов и не выполняет НИ ОДНОЙ
        дисковой операции (чтение/запись/удаление/переименование/
        усечение/создание каталогов) — все входы уже восстановлены R5/R6
        и переданы объектами (план §5.2: «Дискового I/O НЕТ»)."""
        source = _source()
        assert "open(" not in source, "open() отсутствует в R7 вовсе"
        assert "os.path.isfile" not in source
        assert "os.path.isdir" not in source
        assert "os.listdir" not in source
        assert "os.scandir" not in source
        assert "Path(" not in source
        for node in ast.walk(_tree()):
            if isinstance(node, ast.Call):
                name = node.func
                if isinstance(name, ast.Attribute) and \
                        isinstance(name.value, ast.Name):
                    assert not (name.value.id == "os" and
                                name.attr in _FORBIDDEN_WRITE_CALLS), (
                        f"forbidden os.{name.attr}()")
                if isinstance(name, ast.Name):
                    assert name.id not in ("open",), (
                        "open() запрещён в R7 (дискового I/O нет)")

    def test_no_write_surfaces_no_network_no_broker(self):
        """Никаких write-поверхностей (durable_write_once/init_storage/
        FlushCoordinator), никакой сети/брокера/секретов/времени
        (Stage 0 §12 п.8/п.9; L-17; план §9 F4 запрещённые импорты)."""
        code = _code_only()
        # строковые токены проверяются по коду БЕЗ комментариев;
        # идентификаторы write-поверхностей — по AST (честные
        # формулировки-строки отчёта легальны)
        for token in ("durable_write_once", "init_storage", "os.remove",
                      "os.rename", "shutil", "os.mkdir", "os.makedirs",
                      "os.truncate", "resume_token"):
            assert token not in code, f"forbidden token: {token}"
        tree = _tree()
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                module = getattr(node, "module", "") or ""
                names = [alias.name for alias in getattr(node, "names", ())]
                for name in names + [module]:
                    root = name.split(".")[0]
                    assert root not in _FORBIDDEN_ROOT_MODULES, (
                        f"forbidden import: {name}")
            names_of_interest = []
            if isinstance(node, ast.Name):
                names_of_interest.append(node.id)
            elif isinstance(node, ast.Attribute):
                names_of_interest.append(node.attr)
            elif isinstance(node, ast.Call):
                func = node.func
                if isinstance(func, ast.Name):
                    names_of_interest.append(func.id)
            for name in names_of_interest:
                if name in ("FlushCoordinator", "durable_write_once",
                            "init_storage"):
                    raise AssertionError(
                        f"forbidden reference in code: {name}")

    def test_import_surface_is_minimal(self):
        """Разрешённые зависимости (план §9 F4): stdlib, recovery/flush
        пакеты, ПУБЛИЧНЫЙ glue-координатор, ПУБЛИЧНАЯ функция
        reset_clearing_decision_key слоя (никаких приватных импортов
        слоёв)."""
        allowed_imports = (
            "from __future__", "dataclasses", "typing",
            "durable_persistence.flush.errors",
            "durable_persistence.recovery.results",
            "execution_audit_glue",
            "virtual_position",
        )
        source = _source()
        for node in ast.walk(_tree()):
            if isinstance(node, ast.ImportFrom):
                module = node.module or ""
                assert any(module.startswith(prefix.strip("from ")) or
                           module == prefix.strip("from ")
                           for prefix in allowed_imports), (
                    f"unexpected import-from: {module}")
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name in ("dataclasses",), (
                        f"unexpected import: {alias.name}")

    def test_no_new_public_exceptions_or_enums(self):
        """Никаких новых публичных ошибок/enum/состояний (документ 4 §6;
        план §11.2): классы в crosslayer.py — только frozen dataclasses
        ВНУТРЕННИХ структур; ни один класс не наследует Exception/Enum."""
        for node in ast.walk(_tree()):
            if isinstance(node, ast.ClassDef):
                bases = [getattr(base, "id", getattr(base, "attr", ""))
                         for base in node.bases]
                for base in bases:
                    assert base not in ("Exception", "BaseException",
                                        "ValueError", "RuntimeError",
                                        "Enum", "IntEnum", "str", "StrEnum",
                                        "IntFlag"), (
                        f"forbidden base {base!r} of {node.name}")
                assert node.name in _INTERNAL_RESULT_CLASSES, (
                    f"unexpected class {node.name} (внутренние структуры "
                    "результата — прецедент ReplayResult)")

    def test_deliver_called_exactly_once(self):
        """H76-C-6: deliver() вызывается РОВНО ОДИН раз в модуле; никаких
        автоматических повторных вызовов (машина §2.8 «Запрещённые
        переходы»)."""
        source = _source()
        assert source.count(".deliver()") == 1, source.count(".deliver()")

    def test_no_private_injection_into_layers(self):
        """Никакой приватной инъекции в слои (документ 4 §7: «приватная
        инъекция _records.append запрещена»; Stage 0 §12 п.6: только
        публичные API)."""
        source = _source()
        for token in _FORBIDDEN_PRIVATE_MUTATIONS:
            assert token not in source, f"forbidden private mutation: {token}"

    def test_no_wall_clock_in_decisions(self):
        """Системные часы НЕ используются ни в вычислениях, ни в
        определении порядка (Stage 0 §12 п.9; B-2: никаких time-полей)."""
        source = _source()
        for token in ("time.time", "datetime", "now()", "utcnow",
                      "perf_counter", "monotonic"):
            assert token not in source, f"forbidden wall-clock: {token}"

    def test_anchor_wording_no_pi2_claim(self):
        """L-1/документ 5 §5: гейты ЯКОРНЫЕ, НЕ порядковые; PI-2 global
        cross-journal order остаётся NOT COVERED — модуль не заявляет
        глобальный порядок доказанным (F-03 текст-контроль)."""
        source = _source()
        assert "NOT COVERED" in source
        assert "PI-2" in source
        # никаких заявлений о доказанном глобальном порядке
        for forbidden in ("PI-2 доказан", "global order proven",
                          "доказывает PI-2", "global cross-journal order "
                          "proven"):
            assert forbidden not in source

    def test_mode_n_witness_gates_not_claimed(self):
        """Mode N-сужение (документ 2 §10; план R5 §19.1): witness-гейты
        и metadata-якорные C-8/C-9/C-11 честно фиксируются как
        НЕПРИМЕНИМЫЕ; никаких ложных заявлений о выполнении."""
        source = _source()
        assert "НЕПРИМЕНИМ" in source
        assert "NOT_APPLICABLE" in source
        for forbidden in ("C-14 выполнен", "C-16 выполнен",
                          "witness verified", "C-8 PASS",
                          "C-9 PASS"):
            assert forbidden not in source

    def test_resume_gate_honest_statement(self):
        """RESUME-гейт: честная блокировка EPOCH_CONTINUATION_UNAVAILABLE
        (L-18; OD-H76-3; машина §2.9); никаких RESUME API."""
        source = _source()
        assert "EPOCH_CONTINUATION_UNAVAILABLE" in source
        for forbidden in ("def resume", "resume_epoch", "open_new_epoch",
                          "epoch_continuation = True"):
            assert forbidden not in source

    def test_no_automatic_flush_call(self):
        """Никакого автоматического вызова FlushCoordinator для записи
        (документ 4 §7; машина §2.9): решение о фактическом flush —
        владельческое."""
        code = _code_only()
        assert "flush_after_recovery(" not in code
        for node in ast.walk(_tree()):
            if isinstance(node, ast.Name):
                assert node.id != "FlushCoordinator"
            if isinstance(node, ast.Call):
                func = node.func
                name = getattr(func, "id", getattr(func, "attr", ""))
                assert name not in ("flush", "flush_after_recovery",
                                    "FlushCoordinator")
        assert "flush_permitted" in code  # отчётное поле различено

    def test_outcome_only_closed_enum(self):
        """Наружу — только закрытый RecoveryOutcome (план §11.2): модуль
        не создаёт третьих значений исхода; RECOVERY_COMPLETE/ONLY
        RECOVERY_BLOCKED — существующие значения results.py."""
        source = _source()
        assert 'RECOVERY_COMPLETE = "' not in source
        assert 'RECOVERY_BLOCKED = "' not in source
        assert "RecoveryOutcome.RECOVERY_COMPLETE" in source
        assert "RecoveryOutcome.RECOVERY_BLOCKED" in source

    def test_no_reset_mutation_operations(self):
        """RESET-матрица — ТОЛЬКО проверка и классификация: никаких
        выполняемых RESET/удалений записей/изменений версий/переходов в
        новую эпоху (Stage 0 §9; §12)."""
        source = _source()
        for forbidden in ("on_reset(", "apply_reset(", "reset_ephemeral",
                          "_apply_reset_state", "clear_journal",
                          "truncate_journal", "delete_records"):
            assert forbidden not in source, f"forbidden: {forbidden}"

    def test_no_aj_reconstruction_from_ej(self):
        """L-21: AJ НЕ реконструируется из EJ — модуль не содержит путей
        сборки AJ-записей из EJ-содержимого (легальная догонка —
        публичный glue deliver(); уже проверен count-тестом выше)."""
        source = _source()
        for forbidden in ("AuditRecord(", "_observe_validated",
                          "observe_many(", "reconcile("):
            assert forbidden not in source, (
                f"R7 не выполняет ledger-запись напрямую: {forbidden}")
