# verification/h7_6_r5/test_correction_r5c.py
# SAMSUNG V4 CORE — H7.6 — CORRECTION R5-C — FINAL NO-FOLLOW PATH
# COMPONENT GUARD — РЕГРЕССИОННЫЕ ТЕСТЫ
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY.
# Тестовый код пишет ТОЛЬКО в собственные синтетические хранилища.
#
# Ключевые инварианты (ТЗ R5-C §5/§10):
#   * Fix A: INITIALIZE_NEW выполняет no-follow проверку пути ДО
#     os.path.isdir; переадресованный корень НЕ листится, НЕ
#     сканируется и НЕ открывается; отчёт НЕ утверждает, что
#     внешний каталог пуст; формат INITIALIZE_NEW диагностики
#     сохранён; новых исключений/H76-кодов/RecoveryOutcome нет;
#   * Fix B: для абсолютного POSIX-пути проверяется КАЖДЫЙ
#     существующий компонент от корня ФС до storage root (os.lstat,
#     без следования); symlink в ЛЮБОМ родительском компоненте
#     обнаруживается ДО перечисления storage root; ошибки —
#     fail-closed; Windows-контракт (публичный R3 helper) не изменён;
#   * Spy контролирует os.listdir, os.scandir И builtins.open: тест
#     ПАДАЕТ при любом обращении R5 к внешнему пути;
#   * исходная классификация R3 сохраняется (PathRedirectionError →
#     H76-B-37N); R5-A/R5-B проверки не ослаблены (весь прежний набор
#     проходит без изменений); read-only: дайджесты до/после;
#   * TOCTOU НЕ объявляется устранённым — гарантии только до
#     перечисления (см. шапку path-раздела discovery.py).

import builtins
import os
import shutil

import pytest

from verification.h7_6_r5.conftest import (
    flush_cycles,
    run_recovery,
)
from verification.h7_6_r5.test_correction_r5b import (
    _dir_digest,
    _isolated_entry_path,
    _two_cycle,
)
from durable_persistence.recovery import (
    INITIALIZE_NEW,
    RECOVER_EXISTING,
    RecoveryOutcome,
)


def _activate_spy(monkeypatch):
    """§5: spy на os.listdir, os.scandir и builtins.open. Активируется
    ПОСЛЕ сборки хранилища (фазы build не считаются обращениями R5).
    Возвращает (listed, scanned, opened, deactivate); deactivate
    восстанавливает РОВНО три обёрнутые функции (НЕ monkeypatch.undo(),
    который снял бы и chdir fixture'а storage_scope)."""
    listed, scanned, opened = [], [], []
    real_listdir = os.listdir
    real_scandir = os.scandir
    real_open = builtins.open

    def spy_listdir(path, *args, **kwargs):
        listed.append(os.fspath(path))
        return real_listdir(path, *args, **kwargs)

    def spy_scandir(path=".", *args, **kwargs):
        scanned.append(os.fspath(path))
        return real_scandir(path, *args, **kwargs)

    def spy_open(file, *args, **kwargs):
        opened.append(os.fspath(file))
        return real_open(file, *args, **kwargs)

    monkeypatch.setattr(os, "listdir", spy_listdir)
    monkeypatch.setattr(os, "scandir", spy_scandir)
    monkeypatch.setattr(builtins, "open", spy_open)

    def _deactivate():
        os.listdir = real_listdir
        os.scandir = real_scandir
        builtins.open = real_open

    return listed, scanned, opened, _deactivate


def _assert_r3_classification_preserved(report):
    """§5: исходная причина отказа сохраняется — типизированное
    R3-исключение и существующий H76-код, не общая ошибка inventory."""
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].error_type == "PathRedirectionError"
    assert report.errors[0].h76_code == "H76-B-37N"
    assert "link/junction/mount point" in report.errors[0].message or \
        "reparse point" in report.errors[0].message


def _assert_no_access_behind(spy_records, target):
    listed, scanned, opened = spy_records
    prefix = str(target) + os.sep
    listed_hit = [p for p in listed
                  if p == str(target) or p.startswith(prefix)]
    scanned_hit = [p for p in scanned
                   if p == str(target) or p.startswith(prefix)]
    opened_hit = [p for p in opened if p.startswith(prefix)]
    assert listed_hit == [], \
        f"target was LISTED behind the link: {listed_hit}"
    assert scanned_hit == [], \
        f"target was SCANNED behind the link: {scanned_hit}"
    assert opened_hit == [], \
        f"files were OPENED behind the link: {opened_hit}"


# --- Fix B: обычные пути проходят ---------------------------------------------


def test_RC1_plain_absolute_path_check_passes(tmp_path, make_cycle,
                                              fake_api):
    """§4 B: для обычного абсолютного POSIX-пути БЕЗ ссылок ПРОВЕРКА
    компонентов проходит (guard возвращает None, ни одного
    PathRedirectionError на любом из компонентов). Полный прогон по
    такому пути не выполняется: защищённый контракт R3 from_path
    требует ЯВНЫЙ volume root (абсолютный POSIX-путь без drive —
    штатный InvalidPathError R3, классификация НЕ меняется R5-C —
    RC1b); recovery e2e покрывают относительные пути (RC2/RC9)."""
    cycle = _two_cycle(make_cycle("r5-rc1"))
    absolute = os.path.abspath(cycle.root_path)
    from durable_persistence.recovery.discovery import (
        ensure_no_redirection_for_recovery,
    )
    # ПРОВЕРКА (§4 B п.1): каждый компонент от корня ФС до root —
    # существующий, без ссылок → guard проходит молча
    assert ensure_no_redirection_for_recovery(absolute) is None
    assert os.path.isabs(absolute)


def test_RC1b_absolute_path_r3_contract_unchanged(tmp_path,
                                                  make_cycle,
                                                  fake_api):
    """§5: абсолютный граничный случай — контракт R3 НЕ изменён:
    drive-less абсолютный POSIX-путь получает ШТАТНУЮ классификацию
    R3 (InvalidPathError «no explicit drive component»), guard не
    добавляет и не подменяет отказов.

    Коррекция R7-A (R5-B): случай по определению POSIX-специфичен;
    на Windows os.path.abspath() всегда возвращает валидный путь с
    буквой диска (например C:\\Temp\\...), и условие из докстринга
    невоспроизводимо. Тест выполняется только на POSIX; на Windows —
    ЯВНЫЙ skip с причиной. Классификация InvalidPathError R3 и её
    сообщение проверяются как прежде; production-код R3 не изменялся."""
    if os.name != "posix":
        pytest.skip(
            "POSIX_ONLY: drive-less absolute path is a POSIX-specific "
            "R3 contract case; on Windows os.path.abspath() always "
            "returns a drive-letter path (e.g. C:\\Temp\\...), so the "
            "documented condition cannot be reproduced")
    cycle = _two_cycle(make_cycle("r5-rc1b"))
    report = run_recovery(os.path.abspath(cycle.root_path),
                          RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].error_type == "InvalidPathError"
    assert "no explicit drive component" in report.errors[0].message
    # R5-C guard НЕ сработал (нет ссылок) — причиной осталась R3
    assert "posix path parent component" not in \
        report.errors[0].message


def test_RC2_relative_path_without_links_passes(tmp_path, make_cycle,
                                                fake_api):
    """§5: относительный путь без ссылок — контракт R3 не меняется
    (компонентный guard POSIX применяется только к абсолютным
    путям); recovery завершается штатно."""
    cycle = _two_cycle(make_cycle("r5-rc2"))
    report = run_recovery(cycle.root_path, RECOVER_EXISTING,
                          api=fake_api)
    assert report.boundary_validated is True
    assert report.outcome is None


def test_RC3_absolute_path_missing_tail_normative(tmp_path):
    """§5: абсолютный путь с отсутствующими компонентами — guard
    пропускает отсутствующие компоненты (их нельзя пройти),
    нормативный StorageRootNotFoundError (N-17) сохраняется."""
    report = run_recovery(str(tmp_path / "no-such-dir" / "storage"),
                          RECOVER_EXISTING, api=None)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert report.errors[0].error_type == "StorageRootNotFoundError"


# --- Fix B: symlink в родительских компонентах пути ---------------------------


def test_RC4_symlink_parent_component_blocked_before_listing(
        tmp_path, make_cycle, fake_api, monkeypatch):
    """§5: symlink в родительском компоненте storage root — BLOCKED ДО
    перечисления; внешний (реальный) каталог не перечисляется и не
    открывается (spy: listdir+scandir+open); классификация R3
    сохранена; storage root не изменён."""
    cycle = _two_cycle(make_cycle("r5-rc4"))
    real_home = tmp_path / "outer-real"
    real_home.mkdir()
    storage = real_home / "st"
    shutil.move(cycle.root_path, str(storage))
    os.symlink(real_home, tmp_path / "outer-link")
    linked_root = tmp_path / "outer-link" / "st"
    storage_digest = _dir_digest(storage)

    listed, scanned, opened, deactivate = _activate_spy(monkeypatch)
    report = run_recovery(str(linked_root), RECOVER_EXISTING,
                          api=fake_api)
    deactivate()

    _assert_r3_classification_preserved(report)
    assert "outer-link" in report.errors[0].message
    _assert_no_access_behind((listed, scanned, opened), real_home)
    assert _dir_digest(storage) == storage_digest


def test_RC5_symlink_earlier_component_blocked_before_listing(
        tmp_path, make_cycle, fake_api, monkeypatch):
    """§5: symlink в БОЛЕЕ РАННЕМ компоненте пути (два реальных
    компонента после него) — BLOCKED до перечисления; реальный корень
    не перечисляется/не открывается; read-only."""
    cycle = _two_cycle(make_cycle("r5-rc5"))
    real_root = tmp_path / "R1" / "R2" / "st"
    real_root.mkdir(parents=True)
    shutil.move(cycle.root_path, str(real_root))
    os.symlink(tmp_path / "R1", tmp_path / "L1")
    linked_root = tmp_path / "L1" / "R2" / "st"
    storage_digest = _dir_digest(real_root)

    listed, scanned, opened, deactivate = _activate_spy(monkeypatch)
    report = run_recovery(str(linked_root), RECOVER_EXISTING,
                          api=fake_api)
    deactivate()

    _assert_r3_classification_preserved(report)
    assert "L1" in report.errors[0].message
    _assert_no_access_behind((listed, scanned, opened), real_root)
    assert _dir_digest(real_root) == storage_digest


# --- Fix A: INITIALIZE_NEW — no-follow проверка ДО isdir ----------------------


def test_RC6_initialize_new_root_symlink_not_enumerated(
        tmp_path, make_cycle, fake_api, monkeypatch):
    """§3/§5: storage root — symlink на внешний каталог; intent —
    INITIALIZE_NEW: no-follow проверка ДО isdir — ни isdir, ни
    listdir/scandir, ни открытие содержимого не выполняются; отчёт
    НЕ утверждает, что внешний каталог пуст (честная пометка
    переадресации в существующем формате диагностики); файловая
    система не изменяется."""
    cycle = _two_cycle(make_cycle("r5-rc6"))
    # WRC-R1 WS-B: запись создаётся ВНУТРИ tmp_path (дефект абсолютного
    # пути Windows устранён; POSIX-поведение не изменено)
    link = _isolated_entry_path(tmp_path, "C:\\r5-rc6-link")
    os.symlink(cycle.root_path, link)
    storage_digest = _dir_digest(cycle.root_path)

    listed, scanned, opened, deactivate = _activate_spy(monkeypatch)
    report = run_recovery(str(link), INITIALIZE_NEW, api=fake_api)
    deactivate()

    # формат диагностики сохранён, исход не выдуман
    assert report.outcome is None
    assert report.boundary_validated is False
    assert report.confirmed_generation is None
    # переадресованный путь НЕ превращён в «успешно пустой каталог»
    assert report.inventory.root_entries == ()
    assert any("переадресован" in w and "НЕ перечислялось" in w
               for w in report.warnings)
    diagnostics = " | ".join(report.owner_diagnostics)
    assert "перечисление содержимого НЕ выполнялось" in diagnostics
    assert "НЕ утверждает, что корень пуст" in diagnostics
    assert "пуст; recovery-движок" not in diagnostics
    assert "содержит артефакты" not in diagnostics
    # spy: реальный корень (цель symlink) не перечислен и не открыт
    _assert_no_access_behind((listed, scanned, opened),
                             cycle.root_path)
    assert _dir_digest(cycle.root_path) == storage_digest


def test_RC7_initialize_new_plain_root_format_unchanged(
        tmp_path, make_cycle, fake_api):
    """§3 п.5: успешная no-follow проверка обычного корня — формат
    INITIALIZE_NEW диагностики БЕЗ ИЗМЕНЕНИЙ (артефакты перечислены,
    инициализация отклонена, никакого redirection_note)."""
    cycle = _two_cycle(make_cycle("r5-rc7"))
    report = run_recovery(cycle.root_path, INITIALIZE_NEW,
                          api=fake_api)
    assert report.outcome is None
    assert len(report.inventory.root_entries) == 5
    diagnostics = " | ".join(report.owner_diagnostics)
    assert "содержит артефакты" in diagnostics
    assert "переадресован" not in diagnostics
    assert report.warnings  # прежние предупреждения ветки на месте
    assert not any("переадресован" in w for w in report.warnings)


# --- Windows coverage: контракт не изменён (см. отчёт) ------------------------
#
# Windows продолжает использовать ПУБЛИЧНЫЙ R3 helper
# ensure_no_path_redirection (ТЗ §4 п.7): POSIX-компонентный guard на
# Windows не активируется (os.name == "posix"). Windows junction/
# reparse покрытие — без изменений: тесты WJ1–WJ5 модуля
# test_correction_r5b.py (win32-only; на Linux СКИПАЮТСЯ с явной
# причиной — не считаются пройденными). Новые win32-only тесты не
# требуются: контракт Windows не менялся.


# --- R5-A/R5-B не ослаблены (§6) ----------------------------------------------


def test_RC8_r5b_no_follow_inventory_still_enforced(tmp_path,
                                                    make_cycle,
                                                    fake_api,
                                                    monkeypatch):
    """§6: R5-B проверки не ослаблены Fix A/Fix B: symlink-каталог
    раскладки (acks) по-прежнему не перечисляется, классификация R3
    сохраняется, честная пометка uninventoried_paths на месте."""
    cycle = _two_cycle(make_cycle("r5-rc8"))
    vault = tmp_path / "external-vault-rc8"
    (vault / "critical").mkdir(parents=True)
    (vault / "critical" / "secret.txt").write_bytes(
        b"SECRET-EXTERNAL-RC8\n")
    shutil.rmtree(os.path.join(cycle.root_path, "acks"))
    os.symlink(vault, os.path.join(cycle.root_path, "acks"))

    listed, scanned, opened, deactivate = _activate_spy(monkeypatch)
    report = run_recovery(cycle.root_path, RECOVER_EXISTING,
                          api=fake_api)
    deactivate()

    _assert_r3_classification_preserved(report)
    prefix = str(vault) + os.sep
    assert [p for p in listed if p.startswith(prefix)] == []
    assert [p for p in scanned if p.startswith(prefix)] == []
    assert [p for p in opened if p.startswith(prefix)] == []
    assert "acks" in report.inventory.uninventoried_paths
    assert len(report.inventory.metadata_names) == 2
    assert "secret.txt" not in repr(report.inventory)


def test_RC9_relative_empty_and_nonempty_paths_normative(tmp_path,
                                                         make_cycle,
                                                         fake_api):
    """§5: граничные случаи относительных путей без изменения
    контракта R3: пустое хранилище → существующая
    StorageInitRefusedError-семантика (документ 4 §6),
    инициализированное — штатный протокол."""
    # WRC-R1 WS-B: пустой каталог создаётся ВНУТРИ tmp_path (дефект
    # абсолютного пути Windows устранён; POSIX-поведение не изменено)
    root = _isolated_entry_path(tmp_path, "C:\\r5-rc9-empty")
    root.mkdir()
    report = run_recovery(str(root), RECOVER_EXISTING, api=fake_api)
    assert report.outcome == RecoveryOutcome.RECOVERY_BLOCKED
    assert "StorageInitRefusedError" in report.errors[0].error_type

    cycle = _two_cycle(make_cycle("r5-rc9-full"))
    report = run_recovery(cycle.root_path, RECOVER_EXISTING,
                          api=fake_api)
    assert report.boundary_validated is True
