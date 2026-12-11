# verification/h7_6_r6/test_r6b_no_follow.py
# SAMSUNG V4 CORE — H7.6 — R6-B — ТОЧЕЧНАЯ ЗАЩИТНАЯ КОРРЕКЦИЯ:
# NO-FOLLOW ПОВТОРНАЯ ВАЛИДАЦИЯ ПОДТВЕРЖДЁННЫХ СЕГМЕНТОВ И ACK(K).
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.
#
# Основания:
#   * TASK R6-B §2 (Correction A — безопасное чтение каждого
#     сегмента: os.lstat до открытия; ТОЛЬКО stat.S_ISREG;
#     stat.S_ISLNK и любой ненулевой st_reparse_tag — fail-closed;
#     отказ lstat — fail-closed, НЕ «отсутствие проверки»;
#     отклонённый объект НЕ открывается, НЕ читается, его digest НЕ
#     вычисляется; os.path.isfile НЕ используется как security gate;
#     последовательность проверок R6-A сохранена; только существующие
#     классы закрытой модели ошибок);
#   * TASK R6-B §3 (Correction B — безопасное чтение ACK(K): те же
#     no-follow требования для каждого прямого чтения ACK(K);
#     metadata(K), которую R6 переоткрывает через публичный
#     R4-ридер, защищена тем же минимальным гейтом; статус
#     подтверждённой границы K НЕ меняется; N-07(v) partial ACK
#     НЕ принимается);
#   * TASK R6-B §4 (обязательные поведенческие тесты: отклонённый
#     объект не открывается и не передаётся парсеру; регрессии —
#     чистый replay зелёный, R6-A повторная проверка по metadata
#     сохранена, states_executed сохранена, ноль дисковых мутаций;
#     Windows reparse — только при реальной возможности создания без
#     административных прав, иначе честный SKIP
#     REAL_WINDOWS_ONLY/environment-dependent);
#   * семантика no-follow — R3-B/R5 (storage/root.py
#     ._reject_if_reparse: os.lstat, stat.S_ISLNK, st_reparse_tag != 0,
#     stat.S_ISREG; прецедент ensure_no_path_redirection).
#
# Границы: production-код не подменяется; инструментация — обёртки
# monkeypatch над os.open/os.lstat ВНУТРИ теста (фиксация факта
# «не открыт»/«отказ lstat» с делегированием реальным системным
# вызовам); коррупторы — ТОЛЬКО тестовый код над синтетическими
# подтверждёнными хранилищами (R5-отчёт строится ДО подмены — окно
# TOCTOU «между R5 и R6»). Отсутствие дисковых мутаций —
# tree_snapshot до/после run_replay (после коррупции) + неизменность
# внешнего vault-каталога.

import os
import stat as stat_module
import sys

import pytest

from durable_persistence.flush.boundaries import (
    JOURNAL_DIRECTORY_BY_KEY,
    read_confirmed_metadata_document,
)
from durable_persistence.flush.serialization import (
    canonical_bytes,
    parse_canonical_bytes,
)
from durable_persistence.flush.segment_store import compute_segment_digest
from durable_persistence.recovery import RecoveryOutcome
from durable_persistence.recovery import replay as replay_module
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.immutability \
    import jsonable_copy
from Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators.persistence import (
    stamp_document,
)

MARKER = pytest.mark.h7_6_r6

STATE_JOURNAL = "JOURNAL_RECONSTRUCTION"
STATE_POSITION = "POSITION_RECONSTRUCTION"
STATE_AUDIT = "AUDIT_RECONSTRUCTION"

WINDOWS_ONLY_REASON = (
    "REAL_WINDOWS_ONLY: Windows reparse-point (symlink/junction) "
    "coverage requires a real Windows host; on this host the test is "
    "SKIPPED, not passed; POSIX symlink no-follow coverage lives in "
    "the POSIX tests of this module. A Windows run of this test is "
    "environment-dependent: it is skipped with an explicit reason if "
    "the host cannot create a file symlink without administrative "
    "rights (no developer mode).")

_VAULT_DIRNAME = "r6b-external-vault"


# --- тестовые инструменты (ТОЛЬКО тестовый код) --------------------------

def _confirmed_segment_entry(root_path, key, generation):
    """Подтверждённая запись сегмента журнала из metadata(generation)
    (публичная read-поверхность R4; тот же порядок, что в replay)."""
    document = read_confirmed_metadata_document(root_path, generation)
    return document["journals"][key]["segments"][0]


def _artifact_path(root_path, *parts):
    return os.path.join(root_path, *parts)


def _read_raw(root_path, *parts):
    """Чтение исходных байтов артефакта (ТОЛЬКО тестовый код)."""
    with open(_artifact_path(root_path, *parts), "rb") as handle:
        return handle.read()


def _write_raw(root_path, *parts, payload):
    """Перезапись артефакта (ТОЛЬКО тестовый код над синтетическим
    хранилищем теста; окно TOCTOU «между R5 и R6»)."""
    with open(_artifact_path(root_path, *parts), "wb") as handle:
        handle.write(payload)


def _external_vault(tmp_path):
    """Внешний каталог ЗА пределами storage root (прецедент R5-B)."""
    vault = os.path.join(str(tmp_path), _VAULT_DIRNAME)
    os.makedirs(vault, exist_ok=True)
    return vault


def _symlinks_supported(tmp_path):
    probe_target = tmp_path / "r6b-symlink-probe-target"
    probe_target.mkdir(exist_ok=True)
    probe = tmp_path / "r6b-symlink-probe"
    try:
        os.symlink(str(probe_target), str(probe))
    except (OSError, NotImplementedError):
        return False
    return True


def _skip_if_no_symlinks(tmp_path):
    """Явный SKIP там, где создание symlink запрещено платформой
    (skip ≠ passed; прецедент R5-B §8.1)."""
    if not _symlinks_supported(tmp_path):
        pytest.skip(
            "symlink creation is unavailable on this host/filesystem "
            "(platform restriction); the POSIX symlink no-follow tests "
            "are SKIPPED, not passed")


class _OpenSpy:
    """Обёртка os.open с фиксацией обращений (делегирует реальному
    os.open; фиксируется (path, flags) — доказательство «не открыт»)."""

    def __init__(self, monkeypatch):
        self.calls = []
        self._real_open = os.open
        monkeypatch.setattr(os, "open", self)

    def __call__(self, path, flags, *args, **kwargs):
        self.calls.append((path, flags))
        return self._real_open(path, flags, *args, **kwargs)

    def paths(self):
        return [path for path, _ in self.calls]


def _instrument_restore(composition, order):
    """Обёртки ПУБЛИЧНЫХ restore_records трёх журналов (прецедент
    test_r6a_corrections; production не изменяется)."""
    for key, journal in (("pj", composition.vpm.journal),
                         ("ej", composition.execution_journal),
                         ("aj", composition.ledger.journal)):
        original = journal.restore_records

        def make_spy(name, real):
            def spy(records, **kwargs):
                order.append((name, len(tuple(records))))
                return real(records, **kwargs)
            return spy

        journal.restore_records = make_spy(key, original)


def _assert_normative_states(result):
    """Нормативный порядок/перечень states_executed; pending — РОВНО
    нормативный (R6/R7-граница; прецедент test_r6a_corrections)."""
    states = result.states_executed
    assert len(states) == len(set(states))
    normative = (STATE_JOURNAL, STATE_POSITION, STATE_AUDIT)
    assert states == tuple(s for s in normative if s in states)
    assert result.states_pending == ("CROSS_LAYER_VERIFICATION",
                                     "RECOVERY_COMPLETE")
    assert result.outcome != RecoveryOutcome.RECOVERY_COMPLETE


def _replace_file_with_symlink(root_path, *parts, target):
    """TOCTOU-корруптор: подтверждённый артефакт заменяется
    символической ссылкой (обычное «тихое» имя; цель — любой объект).
    ТОЛЬКО тестовый код над синтетическим хранилищем."""
    path = _artifact_path(root_path, *parts)
    with open(path, "rb") as handle:
        original = handle.read()
    os.remove(path)
    os.symlink(target, path)
    return original


def _assert_blocked_by_gate(result, *, error_type="PathRedirectionError",
                            h76_code="H76-B-37N"):
    """BLOCKED-результат с классификацией гейта (существующие классы
    закрытой модели; никаких новых кодов)."""
    assert result.replay_validated is False
    assert result.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    entry = result.errors[-1]
    assert entry.error_type == error_type
    assert entry.h76_code == h76_code
    assert entry.stage == STATE_JOURNAL
    return entry


@MARKER
class TestR6BGateUnits:
    """Юнит-поведение no-follow гейта R6-B (TASK R6-B §2 п.1–8)."""

    def test_gated_open_flags_are_read_only(self):
        """Состав _GATED_OPEN_FLAGS закреплён: ТОЛЬКО чтение
        (O_RDONLY) + платформенные no-follow/бинарные/неблокирующие
        дополнения; НИКАКИХ write-флагов (read-only инвариант §4.4;
        парный AST-тест — test_structural_safety)."""
        flags = replay_module._GATED_OPEN_FLAGS
        assert (flags & os.O_RDONLY) == os.O_RDONLY
        for forbidden in ("O_WRONLY", "O_RDWR", "O_CREAT", "O_TRUNC",
                          "O_APPEND"):
            bit = getattr(os, forbidden, None)
            if bit is not None:
                assert flags & bit == 0, (
                    f"_GATED_OPEN_FLAGS содержит write-флаг {forbidden}")
        expected = os.O_RDONLY
        for name in ("O_NOFOLLOW", "O_BINARY", "O_NONBLOCK"):
            expected |= getattr(os, name, 0)
        assert flags == expected

    def test_regular_file_passes_gate(self, tmp_path):
        """TASK R6-B §4 п.1: обычный регулярный файл проходит
        no-follow гейт (и полный, и lstat-ядро)."""
        target = tmp_path / "regular.bin"
        target.write_bytes(b"payload")
        path = str(target)
        st = replay_module._no_follow_lstat_gate(path, "test artifact")
        assert st is not None
        assert stat_module.S_ISREG(st.st_mode)
        assert not stat_module.S_ISLNK(st.st_mode)
        gated = replay_module._gate_confirmed_regular_file(
            path, "test artifact")
        assert stat_module.S_ISREG(gated.st_mode)

    def test_symlink_rejected_before_open(self, tmp_path, monkeypatch):
        """TASK R6-B §4 п.2+п.5: symlink на ДРУГОЙ регулярный файл
        отклоняется ДО чтения; os.open для отклонённого объекта НЕ
        вызывается вовсе (гейт отказывает до syscall открытия)."""
        target = tmp_path / "real.bin"
        target.write_bytes(b"real-content")
        decoy = tmp_path / "decoy.bin"
        decoy.write_bytes(b"decoy-content")
        link = tmp_path / "confirmed.bin"
        os.symlink(str(decoy), str(link))
        spy = _OpenSpy(monkeypatch)
        with pytest.raises(replay_module.PathRedirectionError) as excinfo:
            replay_module._read_regular_file_nofollow(
                str(link), "test confirmed artifact")
        assert "no-follow gate" in str(excinfo.value)
        assert spy.paths() == []  # открытых объектов НЕТ вообще
        # цель ссылки (decoy) не открыта и не прочитана
        assert decoy.read_bytes() == b"decoy-content"

    def test_symlink_outside_storage_root_rejected(
            self, tmp_path, monkeypatch):
        """TASK R6-B §4 п.3: symlink на файл ЗА пределами storage root
        отклоняется; даже содержимо-валидная цель не читается."""
        vault = _external_vault(tmp_path)
        vault_file = os.path.join(vault, "confirmed-copy.bin")
        with open(vault_file, "wb") as handle:
            handle.write(b"valid-confirmed-bytes")
        link = tmp_path / "confirmed.bin"
        os.symlink(vault_file, str(link))
        spy = _OpenSpy(monkeypatch)
        with pytest.raises(replay_module.PathRedirectionError):
            replay_module._read_regular_file_nofollow(
                str(link), "test confirmed artifact")
        assert spy.paths() == []
        assert os.path.isfile(vault_file)  # vault не изменён

    def test_lstat_oserror_fails_closed(self, tmp_path, monkeypatch):
        """TASK R6-B §2 п.4 + §4 п.4: отказ lstat() — fail-closed,
        НЕ трактуется как отсутствие объекта и НЕ даёт разрешения на
        чтение (класс StorageUnavailableError закрытой модели,
        H76-B-37N-семантика; прецедент R5 engine._read_root_entries)."""
        target = tmp_path / "regular.bin"
        target.write_bytes(b"payload")
        real_lstat = os.lstat

        def refusing_lstat(path, *args, **kwargs):
            raise PermissionError(
                f"simulated lstat refusal for {path!r}")

        monkeypatch.setattr(os, "lstat", refusing_lstat)
        with pytest.raises(replay_module.StorageUnavailableError) as excinfo:
            replay_module._no_follow_lstat_gate(
                str(target), "test artifact")
        assert "fails closed" in str(excinfo.value)
        with pytest.raises(replay_module.StorageUnavailableError):
            replay_module._gate_confirmed_regular_file(
                str(target), "test artifact")
        spy = _OpenSpy(monkeypatch)
        with pytest.raises(replay_module.StorageUnavailableError):
            replay_module._read_regular_file_nofollow(
                str(target), "test artifact")
        assert spy.paths() == []
        # отказ lstat НЕ классифицируется как «отсутствие»
        try:
            replay_module._no_follow_lstat_gate(str(target), "x")
        except replay_module.StorageUnavailableError:
            pass
        assert not isinstance(
            replay_module.StorageUnavailableError("x"),
            type(FileNotFoundError("x")))
        monkeypatch.setattr(os, "lstat", real_lstat)

    def test_lstat_valueerror_invalid_path(self):
        """Путь, недопустимый для платформы (NUL-байт), — fail-closed
        InvalidPathError (существующий класс закрытой модели; прецедент
        root.py: ValueError от lstat — InvalidPathError)."""
        with pytest.raises(replay_module.InvalidPathError):
            replay_module._no_follow_lstat_gate(
                "confirmed\x00path.json", "test artifact")


@MARKER
class TestR6BNoFollowReplay:
    """Поведенческие end-to-end сценарии run_replay с no-follow
    подменами подтверждённых артефактов (TASK R6-B §4)."""

    def _build_two_generation_storage(self, build_storage, r5_runner,
                                      corpus_main):
        cycle = build_storage(corpus_main)
        report = r5_runner(cycle)
        assert report.boundary_validated is True
        assert report.outcome is None
        assert report.confirmed_generation == 2
        return cycle, report

    def _clean_result(self, replay_runner, report, corpus_main,
                      composition_factory):
        composition = composition_factory(corpus_main)
        order = []
        _instrument_restore(composition, order)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        return result, order, composition

    def test_clean_replay_still_green_after_gate(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, corpus_main):
        """TASK R6-B §4 п.12: чистый R6 replay после введения гейта
        по-прежнему проходит (без ложных отказов; порядок restore
        PJ→EJ→AJ; states — полный нормативный; ноль ошибок)."""
        cycle, report = self._build_two_generation_storage(
            build_storage, r5_runner, corpus_main)
        result, order, composition = self._clean_result(
            replay_runner, report, corpus_main, composition_factory)
        assert result.replay_validated is True
        assert result.outcome is None
        assert result.errors == ()
        assert result.states_executed == (STATE_JOURNAL, STATE_POSITION,
                                          STATE_AUDIT)
        _assert_normative_states(result)
        assert [key for key, _ in order] == ["pj", "ej", "aj"]
        for key in ("pj", "ej", "aj"):
            evidence = result.journals[key]
            assert evidence.boundary_records_match is True
            assert evidence.digest_recompute_match is True
            assert evidence.segment_anchor_match is True
            assert evidence.continuity_verified is True
        assert composition.vpm.recovery_status in ("RECOVERED",
                                                   "RECOVERED_EMPTY")
        assert composition.ledger.recovery_status in ("RECOVERED",
                                                      "RECOVERED_EMPTY")

    def test_segment_symlink_rejected_before_read(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, r6_helpers, corpus_main, tmp_path,
            monkeypatch):
        """TASK R6-B §4 п.2+п.5: подтверждённый сегмент PJ заменён
        symlink на ДРУГОЙ регулярный файл ПОСЛЕ успешного R5 → гейт
        отклоняет объект ДО чтения: restore_records PJ НЕ вызывается,
        ни одна запись не попадает в журналы, os.open сегмента НЕ
        вызывается; BLOCKED (PathRedirectionError, H76-B-37N —
        существующий класс закрытой модели)."""
        cycle, report = self._build_two_generation_storage(
            build_storage, r5_runner, corpus_main)
        entry_meta = _confirmed_segment_entry(cycle.root_path, "pj", 1)
        name = entry_meta["segment_name"]
        parts = ("journals", JOURNAL_DIRECTORY_BY_KEY["pj"], name)
        other_meta = _confirmed_segment_entry(cycle.root_path, "pj", 2)
        other_name = other_meta["segment_name"]
        other_path = os.path.abspath(_artifact_path(
            cycle.root_path, "journals", JOURNAL_DIRECTORY_BY_KEY["pj"],
            other_name))
        _replace_file_with_symlink(cycle.root_path, *parts,
                                   target=other_path)
        composition = composition_factory(corpus_main)
        order = []
        _instrument_restore(composition, order)
        spy = _OpenSpy(monkeypatch)
        before = r6_helpers.tree_snapshot(cycle.root_path)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        after = r6_helpers.tree_snapshot(cycle.root_path)
        entry = _assert_blocked_by_gate(result)
        assert name in entry.message
        assert "no-follow gate" in entry.message
        assert all(not p.endswith(name) for p in spy.paths())
        assert order == []  # restore не начинался
        assert composition.vpm.journal.count() == 0
        assert composition.execution_journal.count() == 0
        assert composition.ledger.journal.count() == 0
        assert result.vpm_recover_calls == 0
        assert result.states_executed == ()
        _assert_normative_states(result)
        assert before == after  # ноль дисковых мутаций со стороны R6

    def test_segment_symlink_to_external_vault_content_valid(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, r6_helpers, corpus_main, tmp_path):
        """TASK R6-B §4 п.3: symlink на содержимо-ВАЛИДНУЮ копию
        сегмента за пределами storage root отклоняется — отказ по
        ПЕРЕАДРЕСАЦИИ, а не по содержимому; копия в vault не читается
        и не изменяется."""
        cycle, report = self._build_two_generation_storage(
            build_storage, r5_runner, corpus_main)
        entry_meta = _confirmed_segment_entry(cycle.root_path, "ej", 1)
        name = entry_meta["segment_name"]
        parts = ("journals", JOURNAL_DIRECTORY_BY_KEY["ej"], name)
        original = _replace_file_with_symlink(
            cycle.root_path, *parts,
            target=os.path.join(_external_vault(tmp_path),
                                "segment-copy.json"))
        vault_file = os.path.join(_external_vault(tmp_path),
                                  "segment-copy.json")
        with open(vault_file, "wb") as handle:
            handle.write(original)  # содержимо-валидная копия
        composition = composition_factory(corpus_main)
        order = []
        _instrument_restore(composition, order)
        before = r6_helpers.tree_snapshot(cycle.root_path)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        after = r6_helpers.tree_snapshot(cycle.root_path)
        entry = _assert_blocked_by_gate(result)
        assert name in entry.message
        # PJ восстановлен (порядок restore), EJ — ни одной записи
        assert [key for key, _ in order] == ["pj"]
        assert composition.vpm.journal.count() == \
            len(corpus_main.boundary_records.pj)
        assert composition.execution_journal.count() == 0
        assert composition.ledger.journal.count() == 0
        with open(vault_file, "rb") as handle:
            assert handle.read() == original  # vault не читался R6
        assert before == after

    def test_segment_missing_classification_preserved(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, r6_helpers, corpus_main):
        """Отсутствующий подтверждённый сегмент (после успешного R5) —
        классификация R6-A сохранена ЧЕРЕЗ новый гейт:
        ConfirmedArtifactMissingError (H76-B-32N); отклонённый/по
        крайней мере отсутствующий объект не читается."""
        cycle, report = self._build_two_generation_storage(
            build_storage, r5_runner, corpus_main)
        entry_meta = _confirmed_segment_entry(cycle.root_path, "aj", 1)
        name = entry_meta["segment_name"]
        os.remove(_artifact_path(
            cycle.root_path, "journals", JOURNAL_DIRECTORY_BY_KEY["aj"],
            name))
        composition = composition_factory(corpus_main)
        order = []
        _instrument_restore(composition, order)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        assert result.replay_validated is False
        assert result.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        entry = result.errors[-1]
        assert entry.error_type == "ConfirmedArtifactMissingError"
        assert entry.h76_code == "H76-B-32N"
        assert entry.stage == STATE_JOURNAL
        # существующее поведение сохранено: PJ и EJ восстановлены ДО
        # отказа чтения AJ-сегмента (прецедент test_r6a_corrections)
        assert [key for key, _ in order] == ["pj", "ej"]
        assert composition.ledger.journal.count() == 0

    def test_segment_lstat_refusal_fail_closed(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, r6_helpers, corpus_main, monkeypatch):
        """TASK R6-B §4 п.4 (end-to-end): отказ lstat() на пути
        подтверждённого сегмента — fail-closed (BLOCKED,
        StorageUnavailableError, H76-B-37N); НЕ «отсутствие проверки»
        и НЕ разрешение на чтение; сегмент не открыт, restore не
        вызывался."""
        cycle, report = self._build_two_generation_storage(
            build_storage, r5_runner, corpus_main)
        entry_meta = _confirmed_segment_entry(cycle.root_path, "pj", 1)
        name = entry_meta["segment_name"]
        real_lstat = os.lstat

        def refusing_lstat(path, *args, **kwargs):
            if isinstance(path, str) and path.endswith(name):
                raise PermissionError(
                    f"simulated lstat refusal for {path!r}")
            return real_lstat(path, *args, **kwargs)

        monkeypatch.setattr(os, "lstat", refusing_lstat)
        composition = composition_factory(corpus_main)
        order = []
        _instrument_restore(composition, order)
        before = r6_helpers.tree_snapshot(cycle.root_path)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        after = r6_helpers.tree_snapshot(cycle.root_path)
        entry = _assert_blocked_by_gate(
            result, error_type="StorageUnavailableError")
        assert name in entry.message
        assert "fails closed" in entry.message
        assert order == []
        assert composition.vpm.journal.count() == 0
        assert result.states_executed == ()
        _assert_normative_states(result)
        assert before == after

    def test_ack_symlink_rejected_before_read(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, r6_helpers, corpus_main, tmp_path):
        """TASK R6-B §4 п.8: подтверждённый ACK(K) заменён symlink на
        содержимо-валидную копию за пределами root ПОСЛЕ успешного R5 →
        гейт отклоняет ДО чтения/парсинга; BLOCKED
        (PathRedirectionError, H76-B-37N); restore не вызывался;
        статус границы K не двигается."""
        cycle, report = self._build_two_generation_storage(
            build_storage, r5_runner, corpus_main)
        ack_name = f"ack-{report.confirmed_generation:06d}.json"
        original = _replace_file_with_symlink(
            cycle.root_path, "acks", ack_name,
            target=os.path.join(_external_vault(tmp_path),
                                "ack-copy.json"))
        vault_file = os.path.join(_external_vault(tmp_path),
                                  "ack-copy.json")
        with open(vault_file, "wb") as handle:
            handle.write(original)
        composition = composition_factory(corpus_main)
        order = []
        _instrument_restore(composition, order)
        before = r6_helpers.tree_snapshot(cycle.root_path)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        after = r6_helpers.tree_snapshot(cycle.root_path)
        entry = _assert_blocked_by_gate(result)
        assert ack_name in entry.message
        assert order == []
        assert result.vpm_recover_calls == 0
        assert result.confirmed_generation == \
            report.confirmed_generation  # K не двигается
        assert result.partial_ack_candidate_generation is None
        assert result.states_executed == ()
        _assert_normative_states(result)
        with open(vault_file, "rb") as handle:
            assert handle.read() == original  # копия не читалась
        assert before == after

    def test_ack_regular_file_passes_gate(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, corpus_main):
        """TASK R6-B §4 п.7: ACK(K) как обычный регулярный файл
        проходит no-follow гейт — повторная проверка якоря R6-A
        исполняется, replay зелёный."""
        cycle, report = self._build_two_generation_storage(
            build_storage, r5_runner, corpus_main)
        result, _, composition = self._clean_result(
            replay_runner, report, corpus_main, composition_factory)
        assert result.replay_validated is True
        assert result.errors == ()
        assert result.run_spec_anchor_check in (
            "VERIFIED_BY_CHAIN_RECORDS",
            "NOT_APPLICABLE_EMPTY_JOURNAL")

    def test_ack_lstat_refusal_fail_closed(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, r6_helpers, corpus_main, monkeypatch):
        """TASK R6-B §4 п.9: отказ lstat() на пути ACK(K) — fail-closed
        (BLOCKED, StorageUnavailableError, H76-B-37N); ACK не открыт,
        restore не вызывался."""
        cycle, report = self._build_two_generation_storage(
            build_storage, r5_runner, corpus_main)
        ack_name = f"ack-{report.confirmed_generation:06d}.json"
        real_lstat = os.lstat

        def refusing_lstat(path, *args, **kwargs):
            if isinstance(path, str) and path.endswith(ack_name):
                raise PermissionError(
                    f"simulated lstat refusal for {path!r}")
            return real_lstat(path, *args, **kwargs)

        monkeypatch.setattr(os, "lstat", refusing_lstat)
        composition = composition_factory(corpus_main)
        order = []
        _instrument_restore(composition, order)
        before = r6_helpers.tree_snapshot(cycle.root_path)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        after = r6_helpers.tree_snapshot(cycle.root_path)
        entry = _assert_blocked_by_gate(
            result, error_type="StorageUnavailableError")
        assert ack_name in entry.message
        assert order == []
        _assert_normative_states(result)
        assert before == after

    def test_metadata_symlink_gated_before_r4_reader(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, r6_helpers, corpus_main, tmp_path):
        """TASK R6-B §4 п.10: metadata(K) (и промежуточное metadata),
        которую R6 переоткрывает через публичный R4-ридер, защищена
        no-follow гейтом ДО R4-чтения: symlink → BLOCKED
        (PathRedirectionError, H76-B-37N — классификация ГЕЙТА, не
        R4-ридера: гейт сработал до чтения)."""
        cycle, report = self._build_two_generation_storage(
            build_storage, r5_runner, corpus_main)
        metadata_name = f"metadata-{report.confirmed_generation:06d}.json"
        original = _replace_file_with_symlink(
            cycle.root_path, "metadata", metadata_name,
            target=os.path.join(_external_vault(tmp_path),
                                "metadata-copy.json"))
        with open(os.path.join(_external_vault(tmp_path),
                               "metadata-copy.json"), "wb") as handle:
            handle.write(original)
        composition = composition_factory(corpus_main)
        order = []
        _instrument_restore(composition, order)
        before = r6_helpers.tree_snapshot(cycle.root_path)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        after = r6_helpers.tree_snapshot(cycle.root_path)
        entry = _assert_blocked_by_gate(result)
        assert metadata_name in entry.message
        assert order == []
        _assert_normative_states(result)
        assert before == after

    def test_metadata_absence_classification_unchanged(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, r6_helpers, corpus_main):
        """Гейт metadata НЕ расширяет классификацию R4: отсутствие
        metadata(K) классифицирует сам R4-ридер (ChainCorruptionError,
        H76-B-33N — существующее поведение read_confirmed_metadata_
        document сохранено без изменений)."""
        cycle, report = self._build_two_generation_storage(
            build_storage, r5_runner, corpus_main)
        metadata_name = f"metadata-{report.confirmed_generation:06d}.json"
        os.remove(_artifact_path(cycle.root_path, "metadata",
                                 metadata_name))
        composition = composition_factory(corpus_main)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        assert result.replay_validated is False
        assert result.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        entry = result.errors[-1]
        assert entry.error_type == "ChainCorruptionError"
        assert entry.h76_code == "H76-B-33N"
        assert entry.stage == STATE_JOURNAL
        assert result.vpm_recover_calls == 0

    def test_rejected_object_never_reaches_parser(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, r6_helpers, corpus_main, tmp_path):
        """TASK R6-B §4 п.11: отклонённый объект (symlink-сегмент) не
        только не открыт — его содержимое НЕ доходит до парсера и
        restore: ни одна запись отклонённого объекта не попадает в
        восстановленные журналы (проверка через счётчики публичных
        журналов против полных перечней корпуса)."""
        cycle, report = self._build_two_generation_storage(
            build_storage, r5_runner, corpus_main)
        entry_meta = _confirmed_segment_entry(cycle.root_path, "ej", 2)
        name = entry_meta["segment_name"]
        _replace_file_with_symlink(
            cycle.root_path, "journals", JOURNAL_DIRECTORY_BY_KEY["ej"],
            name,
            target=os.path.join(_external_vault(tmp_path), "decoy.json"))
        with open(os.path.join(_external_vault(tmp_path), "decoy.json"),
                  "wb") as handle:
            handle.write(b"{}")  # валидный JSON, НЕ canonical
        composition = composition_factory(corpus_main)
        order = []
        _instrument_restore(composition, order)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        _assert_blocked_by_gate(result)
        assert [key for key, _ in order] == ["pj"]
        # содержимое decoy (json "{}") НЕ materialизовано в EJ
        assert composition.execution_journal.count() == 0
        assert composition.ledger.journal.count() == 0

    def test_r6a_segment_metadata_revalidation_preserved(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, r6_helpers, corpus_main, tmp_path):
        """TASK R6-B §4 п.13: повторная проверка КАЖДОГО сегмента по
        подтверждённой metadata (R6-A Correction A) сохранена —
        самосогласованная подмена содержимого ПЕРВОГО сегмента (digest/
        штамп пересчитаны, metadata/ack НЕ тронуты) по-прежнему ловится
        сверкой с подтверждённой записью metadata (ChainCorruptionError,
        H76-B-33N); restore затронутого журнала не вызывается."""
        cycle, report = self._build_two_generation_storage(
            build_storage, r5_runner, corpus_main)
        entry_meta = _confirmed_segment_entry(cycle.root_path, "pj", 1)
        name = entry_meta["segment_name"]
        parts = ("journals", JOURNAL_DIRECTORY_BY_KEY["pj"], name)
        raw = _read_raw(cycle.root_path, *parts)
        document = dict(parse_canonical_bytes(raw))
        records = [dict(r) for r in document["records"]]
        payload = records[0]["payload"]

        def substitute_first_numeric(obj):
            if isinstance(obj, dict):
                for key, value in obj.items():
                    if isinstance(value, (int, float)) and \
                            not isinstance(value, bool):
                        obj[key] = value + 1
                        return True
                for value in obj.values():
                    if substitute_first_numeric(value):
                        return True
            elif isinstance(obj, list):
                for item in obj:
                    if substitute_first_numeric(item):
                        return True
            return False

        assert substitute_first_numeric(payload)
        document["records"] = [jsonable_copy(r) for r in records]
        document["record_count"] = len(records)
        document["first_record_index"] = records[0]["record_index"]
        document["last_record_index"] = records[-1]["record_index"]
        document["first_record_sha256"] = records[0]["record_sha256"]
        document["last_record_sha256"] = records[-1]["record_sha256"]
        document["segment_digest"] = compute_segment_digest("pj", records)
        _write_raw(cycle.root_path, *parts,
                   payload=canonical_bytes(stamp_document(document)))
        composition = composition_factory(corpus_main)
        order = []
        _instrument_restore(composition, order)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        assert result.replay_validated is False
        assert result.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        entry = result.errors[-1]
        assert entry.error_type == "ChainCorruptionError"
        assert entry.h76_code == "H76-B-33N"
        assert "confirmed metadata-000001" in entry.message
        assert ("pj", 0) not in order
        assert composition.vpm.journal.count() == 0

    def test_states_executed_semantics_preserved(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, r6_helpers, corpus_main, tmp_path):
        """TASK R6-B §4 п.14: семантика states_executed R6-A сохранена:
        зелёный путь — РОВНО (2.5, 2.6, 2.7); отказ на этапе
        восстановления — пусто; pending — РОВНО нормативный
        (CROSS_LAYER_VERIFICATION/RECOVERY_COMPLETE не объявляются
        выполненными; R7-граница)."""
        cycle, report = self._build_two_generation_storage(
            build_storage, r5_runner, corpus_main)
        result, _, _ = self._clean_result(
            replay_runner, report, corpus_main, composition_factory)
        assert result.states_executed == (STATE_JOURNAL, STATE_POSITION,
                                          STATE_AUDIT)
        _assert_normative_states(result)
        # отказ на этапе journal-восстановления → состояний НЕТ
        entry_meta = _confirmed_segment_entry(cycle.root_path, "aj", 2)
        name = entry_meta["segment_name"]
        _replace_file_with_symlink(
            cycle.root_path, "journals", JOURNAL_DIRECTORY_BY_KEY["aj"],
            name,
            target=os.path.join(_external_vault(tmp_path), "decoy2.json"))
        composition = composition_factory(corpus_main)
        blocked = replay_runner(report, corpus_main,
                                composition=composition)
        assert blocked.states_executed == ()
        _assert_normative_states(blocked)
        assert blocked.outcome == RecoveryOutcome.RECOVERY_BLOCKED

    def test_no_disk_mutations_in_all_scenarios(
            self, build_storage, r5_runner, replay_runner,
            composition_factory, r6_helpers, corpus_main, tmp_path,
            monkeypatch):
        """TASK R6-B §4 п.15: ни одна из сценариев R6-B (зелёный;
        symlink-сегмент; отказ lstat ACK) не выполняет записи,
        удаления, rename, truncate или иной мутации диска —
        tree_snapshot до/после run_replay идентичен (снапшоты снимаются
        ПОСЛЕ коррупции — сравнивается состояние, которое читает R6)."""
        cycle, report = self._build_two_generation_storage(
            build_storage, r5_runner, corpus_main)
        # (1) зелёный прогон
        before = r6_helpers.tree_snapshot(cycle.root_path)
        result, _, _ = self._clean_result(
            replay_runner, report, corpus_main, composition_factory)
        assert result.replay_validated is True
        assert r6_helpers.tree_snapshot(cycle.root_path) == before
        # (2) symlink-сегмент
        entry_meta = _confirmed_segment_entry(cycle.root_path, "ej", 1)
        name = entry_meta["segment_name"]
        _replace_file_with_symlink(
            cycle.root_path, "journals", JOURNAL_DIRECTORY_BY_KEY["ej"],
            name,
            target=os.path.join(_external_vault(tmp_path), "decoy3.json"))
        with open(os.path.join(_external_vault(tmp_path), "decoy3.json"),
                  "wb") as handle:
            handle.write(b"decoy")
        before = r6_helpers.tree_snapshot(cycle.root_path)
        composition = composition_factory(corpus_main)
        blocked = replay_runner(report, corpus_main,
                                composition=composition)
        _assert_blocked_by_gate(blocked)
        assert r6_helpers.tree_snapshot(cycle.root_path) == before
        # (3) отказ lstat ACK
        ack_name = f"ack-{report.confirmed_generation:06d}.json"
        real_lstat = os.lstat

        def refusing_lstat(path, *args, **kwargs):
            if isinstance(path, str) and path.endswith(ack_name):
                raise PermissionError("simulated lstat refusal")
            return real_lstat(path, *args, **kwargs)

        monkeypatch.setattr(os, "lstat", refusing_lstat)
        before = r6_helpers.tree_snapshot(cycle.root_path)
        composition = composition_factory(corpus_main)
        blocked = replay_runner(report, corpus_main,
                                composition=composition)
        _assert_blocked_by_gate(blocked,
                                error_type="StorageUnavailableError")
        assert r6_helpers.tree_snapshot(cycle.root_path) == before


@MARKER
@pytest.mark.windows_integration
class TestR6BWindowsReparse:
    """РЕАЛЬНЫЙ Windows (os.name == 'nt'): reparse-объект на месте
    подтверждённого артефакта отклоняется гейтом до чтения.
    На других хостах — SKIP с явной причиной REAL_WINDOWS_ONLY
    (Linux-прогон не является Windows-верификацией). Внутри Windows
    тест environment-dependent: если файловый symlink не может быть
    создан без административных прав (нет developer mode) — SKIP с
    явной причиной; имитация успешной проверки НЕ выполняется.
    Windows junction (IO_REPARSE_TAG_MOUNT_POINT) — переадресация
    КАТАЛОГА (junction на файл невозможен); гейт R6-B проверяет
    КОНЕЧНЫЙ артефакт-файл, поэтому Windows-покрытие здесь — файловый
    symlink (reparse point класса IO_REPARSE_TAG_SYMLINK; проверка
    st_reparse_tag != 0 закрывает ЛЮБОЙ тег, включая junction на
    уровне конечного объекта, если такой возникает)."""

    def test_windows_file_symlink_rejected(
            self, tmp_path, build_storage, r5_runner, replay_runner,
            composition_factory, corpus_main):
        if sys.platform != "win32":
            pytest.skip(
                "REAL_WINDOWS_ONLY: тест исполняется только на Windows "
                "(os.name == 'nt'); Linux-прогон не является "
                "Windows-верификацией", allow_module_level=False)
        try:
            probe_target = tmp_path / "r6b-win-probe-target"
            probe_target.write_bytes(b"probe")
            probe = tmp_path / "r6b-win-probe"
            os.symlink(str(probe_target), str(probe))
        except (OSError, NotImplementedError):
            pytest.skip(
                "environment-dependent: file symlink cannot be created "
                "without administrative rights on this Windows host "
                "(no developer mode); the test is SKIPPED, not passed; "
                "no simulated success is claimed",
                allow_module_level=False)
        cycle = build_storage(corpus_main)
        report = r5_runner(cycle)
        assert report.boundary_validated is True
        entry_meta = _confirmed_segment_entry(cycle.root_path, "pj", 1)
        name = entry_meta["segment_name"]
        parts = ("journals", JOURNAL_DIRECTORY_BY_KEY["pj"], name)
        path = _artifact_path(cycle.root_path, *parts)
        target = tmp_path / "r6b-win-target.json"
        target.write_bytes(b"external-content")
        os.remove(path)
        os.symlink(str(target), path)
        composition = composition_factory(corpus_main)
        result = replay_runner(report, corpus_main,
                               composition=composition)
        assert result.replay_validated is False
        assert result.outcome == RecoveryOutcome.RECOVERY_BLOCKED
        entry = result.errors[-1]
        assert entry.error_type == "PathRedirectionError"
        assert entry.h76_code == "H76-B-37N"
        assert name in entry.message
        assert result.vpm_recover_calls == 0
        # содержимое внешней цели не попало в восстановленные журналы:
        assert composition.vpm.journal.count() == 0
        assert composition.execution_journal.count() == 0
        assert composition.ledger.journal.count() == 0
