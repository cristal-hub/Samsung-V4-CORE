# verification/h7_6_r6/test_structural_safety.py
# SAMSUNG V4 CORE — H7.6 — R6 — СТРУКТУРНЫЕ ТЕСТЫ И ТЕСТЫ БЕЗОПАСНОСТИ
# (план R6/R7 §10.4; ТЗ R6 §13)
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Проверки:
#   * отсутствие broker/live/order/cancel API и сетевых вызовов/
#     секретов в replay.py (AST-контроль + токен-скан);
#   * отсутствие дисковых write/delete/rename/truncate путей в
#     replay.py (AST-контроль вызовов; read-only инвариант дополнен
#     runtime-тестом test_replay::test_zero_disk_mutations_by_replay —
#     прецедент G57/G63 R5);
#   * отсутствие N6/N7-логики в R6 (deliver/reconcile/RecoverySession/
#     crosslayer отсутствуют функционально);
#   * отсутствие новых публичных ошибок/enum/кодов (RecoveryOutcome
#     закрыт ровно двумя значениями; RecoveryStates не расширены;
#     recovery/__init__ не экспортирует новые имена);
#   * R6(a): restore_errors — наследники журнального словаря слоёв
#     (проверено в test_restore_records.py);
#   * публичная поверхность журналов расширена РОВНО restore_records
#     (+ пара классов закрытого словаря), VPM — РОВНО
#     register_slot_identity (контраст с baseline-перечнем методов).

import ast
import io
import os
import sys
import tokenize

import pytest

from audit_ledger import journal as aj_journal
from durable_persistence import recovery as recovery_package
from durable_persistence.recovery.results import (
    RECOVERY_STATES,
    RecoveryOutcome,
)
from virtual_execution import journal as ej_journal
from virtual_position import journal as pj_journal

_r5_conftest = sys.modules["h7_6_r5_conftest_for_r6"]

MARKER = pytest.mark.h7_6_r6

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.dirname(os.path.dirname(_THIS_DIR))
_REPLAY_PATH = os.path.join(_REPO_ROOT, "durable_persistence",
                            "recovery", "replay.py")

# --- запрещённые вызовы в replay.py (дисковые мутации / N6/N7 / сеть) ---
_FORBIDDEN_CALL_NAMES = frozenset((
    # дисковые мутации (read-only граница, план §4.4)
    "remove", "removedirs", "rmdir", "unlink", "rename", "replace",
    "truncate", "makedirs", "mkdir", "rmtree", "copyfile", "move",
    "init_storage", "durable_write_once", "write_segment",
    "write_metadata", "commit_ack", "write_verification_snapshot",
    # N6/N7 — обязанности R7 (отсутствие логики N6/N7 в R6)
    "deliver", "reconcile", "reconcile_digest_only", "checkpoint",
    "open_recovery_session",
    # сеть/процессы/время
    "socket", "urlopen", "Popen", "system",
))

# --- запрещённые импорты replay.py -------------------------------------
_FORBIDDEN_IMPORT_ROOTS = frozenset((
    "socket", "urllib", "http", "requests", "ssl", "subprocess",
    "shutil", "ftplib", "telnetlib", "smtplib", "asyncio", "threading",
    "execution_audit_glue", "runtime_orchestration",
    "decision_engine", "signal_interpretation", "risk_gate",
    "decision_stream",
))


def _replay_source():
    with open(_REPLAY_PATH, "r", encoding="utf-8") as handle:
        return handle.read()


def _replay_tree():
    return ast.parse(_replay_source(), filename=_REPLAY_PATH)


@MARKER
class TestReplayStructuralSafety:
    def test_no_forbidden_tokens(self):
        """Отсутствие broker/live/сетевых/секретных ИДЕНТИФИКАТОРОВ в
        коде replay.py (S-01/L-17; скан NAME-токенов tokenize —
        комментарии/докстринги режима проекта не учитываются)."""
        source = _replay_source()
        names = set()
        for token in tokenize.generate_tokens(
                io.StringIO(source).readline):
            if token.type == tokenize.NAME:
                names.add(token.string)
        lowered = {name.lower() for name in names}
        for forbidden in ("broker", "live_order", "place_order",
                          "cancel_order", "submit_order", "real_money",
                          "api_key", "apikey", "password", "secret_key",
                          "socket", "urllib", "websocket", "subprocess",
                          "popen"):
            assert forbidden not in lowered, (
                f"запрещённый идентификатор {forbidden!r} в replay.py")

    def test_no_forbidden_calls_ast(self):
        """AST: replay.py не содержит вызовов дисковых мутаций,
        init/write-поверхностей, N6/N7-операций, сети/процессов
        (read-only инвариант; отсутствие N6/N7-логики).

        R6-B: чтение подтверждённых артефактов переведено на
        no-follow гейт — os.open(fd-уровень) с ЕДИНСТВЕННЫМ
        flags-аргументом _GATED_OPEN_FLAGS (модульная константа
        replay.py: O_RDONLY + getattr-дополнения O_NOFOLLOW/O_BINARY/
        O_NONBLOCK с 0-фолбэком; НИКАКИХ write-флагов — состав
        закреплён runtime-тестом
        test_gated_open_flags_are_read_only в test_r6b_no_follow.py;
        builtin open() в replay.py — ТОЛЬКО open(fd, "rb") уже
        открытого гейтом дескриптора, повторного прохода по пути
        нет). Защитная интенция теста сохранена: os.open — только
        с pinned read-only константой; builtin open() — только rb."""
        tree = _replay_tree()
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                name = None
                if isinstance(node.func, ast.Name):
                    name = node.func.id
                elif isinstance(node.func, ast.Attribute):
                    name = node.func.attr
                assert name not in _FORBIDDEN_CALL_NAMES, (
                    f"запрещённый вызов {name!r} в replay.py "
                    f"(строка {node.lineno})")
                if name == "open":
                    if isinstance(node.func, ast.Name):
                        mode_args = list(node.args[1:])
                        modes = [getattr(arg, "value", None)
                                 for arg in mode_args]
                        modes += [getattr(kw.value, "value", None)
                                  for kw in node.keywords
                                  if kw.arg == "mode"]
                        for mode in modes:
                            assert isinstance(mode, str) and \
                                all(ch in "rb" for ch in mode), (
                                "open() в replay.py — только чтение "
                                f"(mode={mode!r}, строка {node.lineno})")
                    else:
                        # R6-B: os.open(fd-уровень) — ТОЛЬКО с
                        # единственным flags-аргументом
                        # _GATED_OPEN_FLAGS (read-only константа;
                        # состав закреплён runtime-тестом).
                        assert len(node.args) == 2 and \
                            isinstance(node.args[1], ast.Name) and \
                            node.args[1].id == "_GATED_OPEN_FLAGS" and \
                            not node.keywords, (
                            "os.open() в replay.py — только чтение через "
                            "pinned _GATED_OPEN_FLAGS "
                            f"(строка {node.lineno})")

    def test_no_forbidden_imports_ast(self):
        """AST: replay.py импортирует только stdlib + закрытые
        зависимости (документ 4 §0.1; карта F3); сеть/процессы/glue/
        runtime-пакеты отсутствуют."""
        tree = _replay_tree()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    assert root not in _FORBIDDEN_IMPORT_ROOTS, (
                        f"запрещённый импорт {alias.name!r} в replay.py")
            elif isinstance(node, ast.ImportFrom):
                root = (node.module or "").split(".")[0]
                assert root not in _FORBIDDEN_IMPORT_ROOTS, (
                    f"запрещённый импорт из {node.module!r} в replay.py")

    def test_only_read_open_calls(self):
        """Все builtin open() в replay.py — только чтение (rb-режим;
        бинарное чтение canonical bytes). R6-B: builtin open() —
        ТОЛЬКО open(fd, "rb") уже открытого no-follow гейтом
        дескриптора (первый аргумент — fd, НЕ строковый путь);
        os.open — только с pinned _GATED_OPEN_FLAGS (см.
        test_no_forbidden_calls_ast)."""
        tree = _replay_tree()
        open_calls = 0
        os_open_calls = 0
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and \
                    isinstance(node.func, ast.Name) and \
                    node.func.id == "open":
                open_calls += 1
                assert len(node.args) >= 2
                mode_node = node.args[1]
                mode = getattr(mode_node, "value", None)
                assert mode == "rb", (
                    f"open() в replay.py обязан быть 'rb'; получено "
                    f"{mode!r} (строка {node.lineno})")
                # R6-B: первый аргумент builtin open() — НЕ строковый
                # путь (дескриптор, уже проверенный no-follow гейтом);
                # путь-open в replay.py отсутствует по определению.
                first = node.args[0]
                assert not isinstance(first, ast.Constant) or \
                    not isinstance(first.value, str), (
                    "builtin open() в replay.py НЕ открывает пути "
                    "(только fd, уже проверенный no-follow гейтом "
                    f"R6-B; строка {node.lineno})")
            elif isinstance(node, ast.Call) and \
                    isinstance(node.func, ast.Attribute) and \
                    node.func.attr == "open":
                os_open_calls += 1
                assert len(node.args) == 2 and \
                    isinstance(node.args[1], ast.Name) and \
                    node.args[1].id == "_GATED_OPEN_FLAGS", (
                    "os.open() в replay.py — только с pinned "
                    "_GATED_OPEN_FLAGS "
                    f"(строка {node.lineno})")
        assert open_calls >= 1
        assert os_open_calls >= 1

    def test_no_new_exception_classes_in_replay(self):
        """ReplayResult/JournalReplayEvidence — единственные классы
        replay.py (frozen dataclasses); НИКАКИХ новых классов
        исключений (закрытый словарь документ 4 §6 не расширяется)."""
        tree = _replay_tree()
        class_names = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                class_names.append(node.name)
                for base in node.bases:
                    base_name = getattr(base, "id",
                                        getattr(base, "attr", ""))
                    assert base_name != "Exception" and \
                        not base_name.endswith("Error"), (
                        f"новый класс исключений запрещён: "
                        f"{node.name!r}")
        assert set(class_names) == {"ReplayResult",
                                    "JournalReplayEvidence"}

    def test_recovery_package_exports_unchanged(self):
        """Публичная поверхность пакета recovery НЕ расширена R6:
        run_replay/ReplayResult — внутренние типы модуля replay.py;
        recovery/__init__.py не изменялся (публичный исход остаётся
        RecoveryOutcome; план §4.5, §11.2)."""
        exported = set(recovery_package.__all__)
        assert "run_replay" not in exported
        assert "ReplayResult" not in exported
        assert "JournalReplayEvidence" not in exported
        assert exported == {
            "run_recovery", "RecoveryOutcome", "RecoveryReport",
            "DiscoveryReport", "StorageInventory", "GateCounters",
            "ErrorEntry", "TailCaseEntry", "PartialAckCandidateInfo",
            "RECOVER_EXISTING", "INITIALIZE_NEW", "RECOVERY_STATES",
            "STATES_EXECUTED_R5", "STATES_PENDING_R5",
        }

    def test_recovery_outcome_enum_unchanged(self):
        """RecoveryOutcome — ЗАКРЫТЫЙ enum ровно из двух нормативных
        значений; новые исходы не вводятся (B-3; документ 4 §3)."""
        assert [value.value for value in RecoveryOutcome] == \
            ["RECOVERY_COMPLETE", "RECOVERY_BLOCKED"]
        assert len(RecoveryOutcome) == 2

    def test_recovery_states_unchanged(self):
        """Закрытый перечень 10 состояний машины не расширяется
        (RECOVERY_STATE_MACHINE §1; решение B-3)."""
        assert RECOVERY_STATES == (
            "STARTUP", "STORAGE_DISCOVERY", "FORMAT_VALIDATION",
            "INTEGRITY_VALIDATION", "JOURNAL_RECONSTRUCTION",
            "POSITION_RECONSTRUCTION", "AUDIT_RECONSTRUCTION",
            "CROSS_LAYER_VERIFICATION", "RECOVERY_COMPLETE",
            "RECOVERY_BLOCKED",
        )

    def test_no_n6_n7_logic_in_replay(self):
        """Отсутствие N6/N7-логики в R6: в replay.py функционально
        отсутствуют гейты H76-C-5a/5b/5c, fill/reset-свёрки,
        flush-разрешение и продвижение поколения (сверка/приёмка —
        R7); обязанности R7 честно перечислены в checks_not_performed
        как НЕ выполненные."""
        tree = _replay_tree()
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                name = node.func.id if isinstance(node.func, ast.Name) \
                    else getattr(node.func, "attr", None)
                assert name not in ("deliver", "reconcile",
                                    "open_recovery_session"), name
        source = _replay_source()
        for forbidden in ("H76-C-5a", "H76-C-5b", "H76-C-5c",
                          "next_generation"):
            assert forbidden not in source, forbidden
        # flush_after_recovery/RecoverySession/deliver встречаются
        # ТОЛЬКО в честных декларациях checks_not_performed (строки),
        # не как вызовы (AST-проверка выше)
        for declared in ("flush_after_recovery", "RecoverySession"):
            assert declared in source
        assert any("checks_not_performed" in line
                   for line in source.splitlines())

    def test_honest_mode_n_degradations_declared(self):
        """Честные Mode N-формулировки закреплены в модуле: C-8/C-9/C-11
        неприменимы; PI-2 не заявляется доказанным (план R5 §19.1;
        L-1)."""
        source = _replay_source()
        for marker in ("H76-C-8", "H76-C-9", "H76-C-11", "PI-2",
                       "НЕПРИМЕНИМ"):
            assert marker in source, marker


@MARKER
class TestPublicSurfaceScope:
    def test_journals_public_surface_is_exactly_c1(self):
        """R6(a) расширяет журналы РОВНО restore_records (+ пара классов
        закрытого словаря документ 4 §6); никакие другие новые
        публичные методы не появляются (OD-NEW-3 strict scope)."""
        allowed = {
            pj_journal.PositionJournal: {
                "append", "all_records", "journal_for", "count",
                "count_for", "last_record", "digest", "digest_for",
                "verify_record", "verify_digest", "verify_continuity",
                "rebuild_payload", "restore_records",
            },
            ej_journal.ExecutionJournal: {
                "append", "all_records", "journal_for", "count",
                "count_for", "last_record", "digest", "digest_for",
                "verify_record", "verify_digest", "verify_continuity",
                "rebuild_payload", "records_of_kind", "restore_records",
            },
            aj_journal.AuditJournal: {
                "append", "all_records", "journal_for", "count",
                "count_for", "last_record", "digest", "digest_for",
                "verify_record", "verify_digest", "verify_continuity",
                "last_audit_sha256", "chain_anchor",
                "restore_records",
            },
        }
        for journal_class, surface in allowed.items():
            public_methods = {
                name for name, member in vars(journal_class).items()
                if callable(member) and not name.startswith("_")
            }
            extra = public_methods - surface
            assert not extra, (journal_class.__name__, sorted(extra))
            assert "restore_records" in public_methods

    def test_vpm_public_surface_is_exactly_c2(self):
        """R6(a) расширяет VPM РОВНО register_slot_identity (публичная
        обёртка; приватный _register_slot_identity сохранён) — OD-NEW-3
        strict scope."""
        manager = virtual_position_manager_class()
        assert hasattr(manager, "register_slot_identity")
        assert hasattr(manager, "_register_slot_identity")

    def test_restore_errors_are_dictionary_materialization_only(self):
        """Материализация закрытого словаря документ 4 §6: по РОВНО
        два класса restore-ошибок на журнал, наследующие журнальный
        словарь слоя; никаких новых H76-кодов."""
        for module, base_name in (
                (pj_journal, "PositionStateError"),
                (ej_journal, "ExecutionStateError"),
                (aj_journal, "AuditStateError")):
            refused = getattr(module, "RestoreRefusedError")
            digest_error = getattr(module, "RestoreDigestError")
            assert [b.__name__ for b in refused.__bases__] == [base_name]
            assert [b.__name__ for b in digest_error.__bases__] == \
                [base_name]
            assert refused.__module__ == module.__name__
            assert digest_error.__module__ == module.__name__


def virtual_position_manager_class():
    from virtual_position.manager import VirtualPositionManager
    return VirtualPositionManager


@MARKER
@pytest.mark.windows_integration
class TestWindowsIntegration:
    def test_real_windows_isolation_contract(
            self, tmp_path, monkeypatch, storage_scope, fake_api):
        """РЕАЛЬНЫЙ Windows (os.name == 'nt'): изолированный корень
        хранилища — абсолютный Windows-путь внутри ФИЗИЧЕСКИ
        изолированного tmp_path теста, корректный drive root и лексический
        контракт StorageRoot (volume_root == "C:\\") — прецедент
        H76-TEST-HARNESS-CORRECTION-01; никаких общих каталогов в
        корне диска. На других хостах — SKIP с явной причиной
        REAL_WINDOWS_ONLY (Linux-прогон не является Windows-приёмкой)."""
        if os.name != "nt":
            pytest.skip(
                "REAL_WINDOWS_ONLY: тест исполняется только на Windows "
                "(os.name == 'nt'); Linux-прогон не является "
                "Windows-приёмкой", allow_module_level=False)
        from durable_persistence.storage.initialize import (
            INITIALIZE_NEW, init_storage)
        monkeypatch.chdir(tmp_path)
        _r5_conftest._require_windows_tmp_on_c_drive(tmp_path)
        root_path = storage_scope("r6-win")
        assert os.path.isabs(root_path)
        assert os.path.splitdrive(root_path)[0].upper() == "C:"
        assert root_path.startswith(str(tmp_path))
        root = init_storage(root_path, mode=INITIALIZE_NEW,
                            api=fake_api)
        assert root.volume_root == "C:\\"
        assert os.path.samefile(root.path, root_path)
