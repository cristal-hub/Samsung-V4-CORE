# verification/h7_6_r5/test_correction_r5b.py
# SAMSUNG V4 CORE — H7.6 — CORRECTION R5-B — NO-FOLLOW INVENTORY
# (SYMLINK / JUNCTION / REPARSE-POINT TRAVERSAL) — РЕГРЕССИОННЫЕ ТЕСТЫ
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY.
# Тестовый код пишет ТОЛЬКО в собственные синтетические хранилища.
#
# Ключевые инварианты (ТЗ R5-B §8):
#   * R5 НИКОГДА не перечисляет каталог, доступ к которому проходит
#     через symlink/junction/reparse point (доказательство —
#     spy-обёртка над os.listdir/builtins.open: тест ПАДАЕТ, если R5
#     обратился к внешнему пути);
#   * reparse-проверка выполняется ДО любого обращения к пути
#     (публичный read-only helper R3-B ensure_no_path_redirection);
#   * содержимое внешних файлов НЕ открывается и НЕ читается;
#   * классификация R3 сохраняется (PathRedirectionError,
#     H76-B-37N), не замещается общей ошибкой inventory;
#   * partial inventory честен: перенаправленный путь помечен в
#     uninventoried_paths, НЕ выдаётся за пустой инвентаризированный;
#   * R5-A N-07(v) semantics сохранены без изменений;
#   * read-only: ни создания, ни изменения, ни удаления.
#
# Windows junction/reparse тесты — win32-only и на POSIX-хосте
# СКИПАЮТСЯ (не считаются пройденными): см. TestWindowsJunctionReparse.

import builtins
import hashlib
import os
import shutil
import stat as stat_module
import sys
from pathlib import Path

import pytest

from verification.h7_6_r5.conftest import (
    drop_final_newline,
    flush_cycles,
    read_json,
    run_recovery,
    write_raw,
)
from durable_persistence.recovery import (
    RECOVER_EXISTING,
    RecoveryOutcome,
)

WINDOWS_ONLY_REASON = (
    "Windows junction/reparse tests require a real Windows host "
    "(junction via the documented Windows mechanism); on this host "
    "they are SKIPPED, not passed; POSIX symlink no-follow coverage "
    "lives in the POSIX tests of this module")

EXTERNAL_DIRNAME = "external-vault"


# --- инфраструктура доказательства отсутствия обхода --------------------------


def _symlinks_supported(tmp_path):
    probe_target = tmp_path / "symlink-probe-target"
    probe_target.mkdir(exist_ok=True)
    probe = tmp_path / "symlink-probe"
    try:
        os.symlink(probe_target, probe)
    except (OSError, NotImplementedError):
        return False
    return True


def _skip_if_no_symlinks(tmp_path):
    """§8.1: тесты корректно пропускаются там, где создание symlink
    запрещено/недоступно, с ЯВНОЙ причиной (skip ≠ passed)."""
    if not _symlinks_supported(tmp_path):
        pytest.skip(
            "symlink creation is unavailable on this host/filesystem "
            "(platform restriction); the POSIX symlink traversal "
            "tests are SKIPPED, not passed")


def _two_cycle(cycle):
    flush_cycles(cycle, [{"pj": 2, "ej": 2, "aj": 2},
                         {"pj": 1, "ej": 1, "aj": 1}])
    return cycle


def _isolated_entry_path(tmp_path, windows_style_name):
    """Путь создания записи ВНУТРИ физически изолированного tmp_path
    (WRC-R1 WS-B; прецедент test_harness_isolation.py — basename ДО join).

    Дефект (исправлен): конструкции вида tmp_path / ("C:\\r5-...") на
    Windows являются АБСОЛЮТНЫМ путём (drive-qualified строка отбрасывает
    tmp_path) и создавали объекты в КОРНЕ диска (C:\\r5-rb5-link и
    аналогичные подтверждены фактическим состоянием Windows ФС).

    Стратегия (идентична conftest-стратегии R3/R4/R5):
      * POSIX — Windows-стиль строка является ОТНОСИТЕЛЬНЫМ именем
        (posixpath.basename возвращает её целиком), путь создания
        не изменяется: tmp_path/C:\\<name>;
      * Windows — basename отсекает диск/каталоги, запись создаётся
        под обычным именем ВНУТРИ tmp_path (никаких записей в корень
        диска)."""
    return Path(os.path.join(str(tmp_path), os.path.basename(windows_style_name)))


def _external_vault(tmp_path):
    """Внешний каталог ЗА пределами storage root с содержимым, которое
    НЕ должно попасть в inventory и НЕ должно быть прочитано."""
    vault = tmp_path / EXTERNAL_DIRNAME
    (vault / "critical").mkdir(parents=True)
    (vault / "critical" / "secret.txt").write_bytes(
        b"SECRET-EXTERNAL-1\n")
    (vault / "root-file.txt").write_bytes(b"TOP-SECRET-2\n")
    return vault


def _dir_digest(root):
    """No-follow дайджест дерева (имя + режим + содержимое обычных
    файлов): symlinks учитываются только фактом lstat, их цели НЕ
    читаются (read-only инвариант для деревьев со ссылками)."""
    digest = hashlib.sha256()
    for base, dirs, files in os.walk(root):
        dirs.sort()
        for name in sorted(dirs) + sorted(files):
            full = os.path.join(base, name)
            relative = os.path.relpath(full, root).replace(os.sep, "/")
            st = os.lstat(full)
            digest.update(relative.encode())
            digest.update(repr(st.st_mode).encode())
            if stat_module.S_ISREG(st.st_mode) and \
                    not stat_module.S_ISLNK(st.st_mode):
                with open(full, "rb") as handle:
                    digest.update(handle.read())
    return digest.hexdigest()


@pytest.fixture()
def traversal_spy(monkeypatch):
    """§8.3: доказательство отсутствия обхода — spy на os.listdir и
    builtins.open. Тест ПАДАЕТ, если R5 перечислил/открыл внешний
    путь (одного утверждения о BLOCKED недостаточно)."""
    return _activate_spy(monkeypatch)


def _activate_spy(monkeypatch):
    """Активация spy ПОСЛЕ сборки хранилища: фиксируются только
    обращения, сделанные самим recovery-прогоном. Возвращает
    (listed, opened, deactivate); deactivate восстанавливает РОВНО две
    обёрнутые функции (НЕ monkeypatch.undo(), который снял бы и chdir
    fixture'а storage_scope)."""
    listed, opened = [], []
    real_listdir = os.listdir
    real_open = builtins.open

    def spy_listdir(path, *args, **kwargs):
        listed.append(os.fspath(path))
        return real_listdir(path, *args, **kwargs)

    def spy_open(file, *args, **kwargs):
        opened.append(os.fspath(file))
        return real_open(file, *args, **kwargs)

    monkeypatch.setattr(os, "listdir", spy_listdir)
    monkeypatch.setattr(builtins, "open", spy_open)

    def _deactivate():
        os.listdir = real_listdir
        builtins.open = real_open

    return listed, opened, _deactivate


def _assert_no_external_access(spy, external):
    listed, opened = spy[0], spy[1]
    prefix = str(external) + os.sep
    traversed = [p for p in listed if p.startswith(prefix)]
    read = [p for p in opened if p.startswith(prefix)]
    assert traversed == [], \
        f"external directory was LISTED through a link: {traversed}"
    assert read == [], \
        f"external files were OPENED through a link: {read}"


def _assert_r3_classification_preserved(report):
    """§8.4: исходная типизированная классификация R3 сохранена,
    НЕ замещена общей ошибкой inventory (H76-B-37N — существующий
    mapping PathRedirectionError)."""
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].error_type == "PathRedirectionError"
    assert report.errors[0].h76_code == "H76-B-37N"
    assert "link/junction/mount point" in report.errors[0].message or \
        "reparse point" in report.errors[0].message


def _assert_no_external_names(report):
    """§8.1 п.7: содержимое внешнего каталога НЕ попало в inventory."""
    inventory_repr = repr(report.inventory)
    assert "secret.txt" not in inventory_repr
    assert "root-file.txt" not in inventory_repr
    assert "TOP-SECRET" not in inventory_repr


def _assert_honest_uninventoried(report, relative):
    """§6/§8.4: перенаправленный путь помечен честно — НЕ выдан за
    пустой успешно инвентаризированный каталог."""
    assert relative in report.inventory.uninventoried_paths
    assert any("NOT inventoried" in w and "NOT followed" in w
               for w in report.warnings)


# --- POSIX symlink: перенаправленные каталоги раскладки -----------------------


def test_RB1_journals_symlink_not_traversed(tmp_path, make_cycle,
                                            fake_api, monkeypatch):
    """§8.1 п.1/п.7 + §8.3/§8.4/§8.5: journals — symlink на внешний
    каталог: внешний каталог НЕ перечисляется, содержимое НЕ читается,
    R3-классификация сохранена (B-37N), partial inventory честен,
    внешнее дерево не изменено."""
    _skip_if_no_symlinks(tmp_path)
    cycle = _two_cycle(make_cycle("r5-rb1"))
    vault = _external_vault(tmp_path)
    external_digest = _dir_digest(vault)
    shutil.rmtree(os.path.join(cycle.root_path, "journals"))
    os.symlink(vault, os.path.join(cycle.root_path, "journals"))
    # снимок хранилища — ПОСЛЕ создания symlink самим тестом
    storage_digest = _dir_digest(cycle.root_path)
    # spy активируется ПОСЛЕ всех снимков (сами снимки — не обращения R5)
    listed, opened, _deactivate = _activate_spy(monkeypatch)

    report = run_recovery(cycle.root_path, RECOVER_EXISTING,
                          api=fake_api)

    prefix = str(vault) + os.sep
    assert [p for p in listed if p.startswith(prefix)] == [], \
        "external directory was LISTED through the link"
    assert [p for p in opened if p.startswith(prefix)] == [], \
        "external files were OPENED through the link"
    _deactivate()
    _assert_r3_classification_preserved(report)
    _assert_no_external_names(report)
    _assert_honest_uninventoried(report, "journals")
    inv = report.inventory
    assert inv.journals_entries == ()
    assert all(names == () for names in inv.segment_names.values())
    # остальное дерево собрано честно (partial inventory continues)
    assert len(inv.metadata_names) == 2
    assert len(inv.ack_names) == 2
    assert len(inv.root_entries) == 5
    # read-only: ни внешнее дерево, ни хранилище не изменены
    assert _dir_digest(vault) == external_digest
    assert _dir_digest(cycle.root_path) == storage_digest


def test_RB2_metadata_symlink_not_traversed(tmp_path, make_cycle,
                                            fake_api, traversal_spy):
    """§8.1 п.2: metadata — symlink на внешний каталог: не
    перечисляется, R3-классификация сохранена, acks/сегменты собраны."""
    _skip_if_no_symlinks(tmp_path)
    cycle = _two_cycle(make_cycle("r5-rb2"))
    vault = _external_vault(tmp_path)
    shutil.rmtree(os.path.join(cycle.root_path, "metadata"))
    os.symlink(vault, os.path.join(cycle.root_path, "metadata"))

    report = run_recovery(cycle.root_path, RECOVER_EXISTING,
                          api=fake_api)

    _assert_r3_classification_preserved(report)
    _assert_no_external_access(traversal_spy, vault)
    _assert_no_external_names(report)
    _assert_honest_uninventoried(report, "metadata")
    inv = report.inventory
    assert inv.metadata_names == ()
    assert len(inv.ack_names) == 2
    assert len(inv.segment_names["pj"]) == 2


def test_RB3_journal_subdir_symlink_not_traversed(tmp_path, make_cycle,
                                                  fake_api,
                                                  traversal_spy):
    """§8.1 п.3: один из трёх каталогов журналов — symlink на внешний
    каталог: не перечисляется; остальные журналы собираются; R3
    классифицирует."""
    _skip_if_no_symlinks(tmp_path)
    cycle = _two_cycle(make_cycle("r5-rb3"))
    vault = _external_vault(tmp_path)
    pj = os.path.join(cycle.root_path, "journals", "position_journal")
    shutil.rmtree(pj)
    os.symlink(vault, pj)

    report = run_recovery(cycle.root_path, RECOVER_EXISTING,
                          api=fake_api)

    _assert_r3_classification_preserved(report)
    _assert_no_external_access(traversal_spy, vault)
    _assert_no_external_names(report)
    _assert_honest_uninventoried(report, "journals/position_journal")
    inv = report.inventory
    assert inv.segment_names["pj"] == ()
    assert len(inv.segment_names["ej"]) == 2
    assert len(inv.segment_names["aj"]) == 2
    assert len(inv.metadata_names) == 2


def test_RB4_acks_symlink_not_traversed(tmp_path, make_cycle, fake_api,
                                        traversal_spy):
    """§8.1 п.4: acks — symlink на внешний каталог: не перечисляется;
    metadata собрана; R3-классификация сохранена."""
    _skip_if_no_symlinks(tmp_path)
    cycle = _two_cycle(make_cycle("r5-rb4"))
    vault = _external_vault(tmp_path)
    shutil.rmtree(os.path.join(cycle.root_path, "acks"))
    os.symlink(vault, os.path.join(cycle.root_path, "acks"))

    report = run_recovery(cycle.root_path, RECOVER_EXISTING,
                          api=fake_api)

    _assert_r3_classification_preserved(report)
    _assert_no_external_access(traversal_spy, vault)
    _assert_no_external_names(report)
    _assert_honest_uninventoried(report, "acks")
    inv = report.inventory
    assert inv.ack_names == ()
    assert len(inv.metadata_names) == 2
    assert len(inv.segment_names["pj"]) == 2


# --- POSIX symlink: корень и записи-файлы -------------------------------------


def test_RB5_storage_root_symlink_never_listed(tmp_path, make_cycle,
                                               fake_api, monkeypatch):
    """§8.1 п.5 + §5.4: сам storage root — symlink: R5 НЕ начинает
    перечисление его содержимого (reparse-граница корня и компонентов
    ДО любого listdir); реальный целевой каталог не листится и не
    читается; R3-классификация сохранена."""
    _skip_if_no_symlinks(tmp_path)
    cycle = _two_cycle(make_cycle("r5-rb5-real"))
    # WRC-R1 WS-B: запись создаётся ВНУТРИ tmp_path (дефект абсолютного
    # пути Windows устранён; POSIX-поведение не изменено)
    link = _isolated_entry_path(tmp_path, "C:\\r5-rb5-link")
    os.symlink(cycle.root_path, link)
    # spy активируется ПОСЛЕ сборки хранилища (фазы build не считаются)
    listed, opened, _deactivate = _activate_spy(monkeypatch)

    report = run_recovery(str(link), RECOVER_EXISTING, api=fake_api)

    _assert_r3_classification_preserved(report)
    real_prefix = str(cycle.root_path) + os.sep
    listed_real = [p for p in listed
                   if p == str(cycle.root_path) or
                   p.startswith(real_prefix)]
    opened_real = [p for p in opened if p.startswith(real_prefix)]
    assert listed_real == [], \
        f"redirected storage root was LISTED: {listed_real}"
    assert opened_real == [], \
        f"redirected storage contents were OPENED: {opened_real}"
    inv = report.inventory
    assert inv.root_entries == ()
    assert inv.uninventoried_paths == (".",)


def test_RB6_symlink_file_unknown_artifact_never_read(tmp_path,
                                                      make_cycle,
                                                      fake_api,
                                                      traversal_spy):
    """§8.1 п.6 + §7: неизвестный symlink-ФАЙЛ внутри обычного каталога
    (имя совпадает с закрытым шаблоном): НЕ открывается, НЕ читается,
    digest содержимого НЕ вычисляется; существующая классификация
    неизвестных артефактов (H76-B-28N); остальные валидные имена
    собираются (обход продолжается)."""
    _skip_if_no_symlinks(tmp_path)
    cycle = _two_cycle(make_cycle("r5-rb6"))
    vault = _external_vault(tmp_path)
    external_file = vault / "critical" / "secret.txt"
    target = os.path.join(cycle.root_path, "metadata",
                          "metadata-000001.json")
    os.remove(target)
    os.symlink(external_file, target)

    report = run_recovery(cycle.root_path, RECOVER_EXISTING,
                          api=fake_api)

    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].error_type == "UnknownArtifactError"
    assert report.errors[0].h76_code == "H76-B-28N"
    assert "metadata-000001.json" in report.errors[0].message
    # symlink-файл не открывался и не читался (spy §8.3)
    _assert_no_external_access(traversal_spy, vault)
    _assert_no_external_names(report)
    # валидные имена собраны; symlink-запись в инвентарь НЕ попала
    inv = report.inventory
    assert set(inv.metadata_names) == {"metadata-000002.json"}
    assert len(inv.ack_names) == 2
    assert "NOT followed and NOT read" in report.errors[0].message


# --- Windows junction / reparse points (win32-only; на POSIX — SKIP) ----------


@pytest.mark.skipif(sys.platform != "win32", reason=WINDOWS_ONLY_REASON)
class TestWindowsJunctionReparse:
    """§8.2: РЕАЛЬНЫЕ Windows junction/reparse-механизмы (_winapi.
    CreateJunction — документированный способ создания junction).
    На POSIX-хосте класс СКИПАЕТСЯ целиком (не считается пройденным);
    покрытие POSIX symlink — тесты RB1–RB6 этого модуля."""

    @staticmethod
    def _junction(target, link):
        import _winapi
        _winapi.CreateJunction(str(target), str(link))

    def _two_cycle(self, make_cycle):
        return _two_cycle(make_cycle("r5-wj"))

    def test_WJ1_junction_on_journals(self, tmp_path, make_cycle,
                                      fake_api, traversal_spy):
        cycle = self._two_cycle(make_cycle)
        vault = _external_vault(tmp_path)
        shutil.rmtree(os.path.join(cycle.root_path, "journals"))
        self._junction(vault, os.path.join(cycle.root_path, "journals"))
        report = run_recovery(cycle.root_path, RECOVER_EXISTING,
                              api=fake_api)
        _assert_r3_classification_preserved(report)
        _assert_no_external_access(traversal_spy, vault)
        _assert_no_external_names(report)
        _assert_honest_uninventoried(report, "journals")
        assert len(report.inventory.metadata_names) == 2

    def test_WJ2_junction_on_metadata(self, tmp_path, make_cycle,
                                      fake_api, traversal_spy):
        cycle = self._two_cycle(make_cycle)
        vault = _external_vault(tmp_path)
        shutil.rmtree(os.path.join(cycle.root_path, "metadata"))
        self._junction(vault,
                       os.path.join(cycle.root_path, "metadata"))
        report = run_recovery(cycle.root_path, RECOVER_EXISTING,
                              api=fake_api)
        _assert_r3_classification_preserved(report)
        _assert_no_external_access(traversal_spy, vault)
        _assert_no_external_names(report)
        _assert_honest_uninventoried(report, "metadata")
        assert len(report.inventory.ack_names) == 2

    def test_WJ3_junction_on_journal_subdir(self, tmp_path, make_cycle,
                                            fake_api, traversal_spy):
        cycle = self._two_cycle(make_cycle)
        vault = _external_vault(tmp_path)
        pj = os.path.join(cycle.root_path, "journals",
                          "position_journal")
        shutil.rmtree(pj)
        self._junction(vault, pj)
        report = run_recovery(cycle.root_path, RECOVER_EXISTING,
                              api=fake_api)
        _assert_r3_classification_preserved(report)
        _assert_no_external_access(traversal_spy, vault)
        _assert_no_external_names(report)
        _assert_honest_uninventoried(report,
                                     "journals/position_journal")
        inv = report.inventory
        assert inv.segment_names["pj"] == ()
        assert len(inv.segment_names["ej"]) == 2

    def test_WJ4_junction_on_acks(self, tmp_path, make_cycle, fake_api,
                                  traversal_spy):
        cycle = self._two_cycle(make_cycle)
        vault = _external_vault(tmp_path)
        shutil.rmtree(os.path.join(cycle.root_path, "acks"))
        self._junction(vault, os.path.join(cycle.root_path, "acks"))
        report = run_recovery(cycle.root_path, RECOVER_EXISTING,
                              api=fake_api)
        _assert_r3_classification_preserved(report)
        _assert_no_external_access(traversal_spy, vault)
        _assert_no_external_names(report)
        _assert_honest_uninventoried(report, "acks")
        assert len(report.inventory.metadata_names) == 2

    def test_WJ5_junction_at_storage_root_position(self, tmp_path,
                                                   make_cycle, fake_api,
                                                   traversal_spy):
        """§8.2: reparse point в позиции storage root, если среда
        позволяет создать; иначе ЯВНЫЙ skip с причиной."""
        cycle = self._two_cycle(make_cycle)
        listed, opened, _deactivate = traversal_spy
        listed.clear()
        opened.clear()
        # WRC-R1 WS-B: запись создаётся ВНУТРИ tmp_path (дефект абсолютного
        # пути Windows устранён; POSIX-поведение не изменено)
        link = _isolated_entry_path(tmp_path, "C:\\r5-wj5-link")
        try:
            self._junction(cycle.root_path, link)
        except OSError as exc:
            pytest.skip(
                "junction at the storage-root position cannot be "
                f"created in this test environment: {exc}")
        report = run_recovery(str(link), RECOVER_EXISTING, api=fake_api)
        # Коррекция R7-A (R5-A): фактический контракт fixture этого
        # модуля — РОВНО (listed, opened, deactivate) (см.
        # _activate_spy; spy с четырьмя значениями — fixture другого
        # модуля r5c). Деактивация spy — в finally: восстановление
        # os.listdir/builtins.open гарантировано и при падении
        # утверждений. Ассерты безопасности (отсутствие
        # перечисления/открытия через перенаправленный внешний
        # storage root и корректная инвентаризация) сохранены.
        listed, opened, _deactivate = traversal_spy
        try:
            _assert_r3_classification_preserved(report)
            real_prefix = str(cycle.root_path) + os.sep
            assert [p for p in listed
                    if p == str(cycle.root_path) or
                    p.startswith(real_prefix)] == []
            assert [p for p in opened
                    if p.startswith(real_prefix)] == []
            assert report.inventory.root_entries == ()
            assert report.inventory.uninventoried_paths == (".",)
        finally:
            _deactivate()


# --- сохранение R5-A (§9) и read-only инвариант (§8.5) ------------------------


def test_RB8_r5a_candidate_semantics_preserved(tmp_path, make_cycle,
                                               fake_api):
    """§9: R5-B НЕ изменил R5-A: N-07(v) кандидат G=2 — confirmed=K=1,
    next=G=2, границы — подтверждённого ACK K, кандидат отдельный,
    RECOVERY_COMPLETE не появляется, продолжение записи не разрешено."""
    cycle = _two_cycle(make_cycle("r5-rb8"))
    drop_final_newline(cycle.root_path, "acks", "ack-000002.json")
    report = run_recovery(cycle.root_path, RECOVER_EXISTING,
                          api=fake_api)
    assert report.boundary_validated is True
    assert report.confirmed_generation == 1
    assert report.next_generation == 2
    assert report.outcome is None
    assert report.full_protocol_outcome is None
    candidate = report.partial_ack_candidate
    assert candidate is not None
    assert candidate.generation == 2
    assert candidate.cascade_passed is True
    confirmed_ack = read_json(cycle.root_path, "acks", "ack-000001.json")
    for key in ("pj", "ej", "aj"):
        entry = confirmed_ack["confirmed_boundary"][key]
        assert report.per_journal_boundaries[key] == (
            entry["last_record_index"],
            entry["last_segment_name"],
            entry["last_segment_digest"],
        )
    statements = " | ".join(report.honest_statements)
    assert "N2–N6 НЕ выполнен" in statements
    assert "НЕ принят как подтверждённое поколение" in statements
    assert "НЕ разрешается этим результатом R5" in statements


def test_RB9_read_only_invariant_with_symlink(tmp_path, make_cycle,
                                              fake_api, monkeypatch):
    """§8.5: при обнаружении переадресации ничего не создаётся, не
    изменяется, не удаляется; содержимое внешнего каталога и корня
    хранилища не изменяются (no-follow дайджест до/после)."""
    _skip_if_no_symlinks(tmp_path)
    cycle = _two_cycle(make_cycle("r5-rb9"))
    vault = _external_vault(tmp_path)
    external_digest = _dir_digest(vault)
    shutil.rmtree(os.path.join(cycle.root_path, "acks"))
    os.symlink(vault, os.path.join(cycle.root_path, "acks"))
    # снимок хранилища — ПОСЛЕ создания symlink самим тестом
    storage_digest = _dir_digest(cycle.root_path)
    # spy — только на время recovery-прогона
    listed, opened, _deactivate = _activate_spy(monkeypatch)

    report = run_recovery(cycle.root_path, RECOVER_EXISTING,
                          api=fake_api)

    prefix = str(vault) + os.sep
    assert [p for p in listed if p.startswith(prefix)] == []
    assert [p for p in opened if p.startswith(prefix)] == []
    _deactivate()
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert _dir_digest(vault) == external_digest
    assert _dir_digest(cycle.root_path) == storage_digest
