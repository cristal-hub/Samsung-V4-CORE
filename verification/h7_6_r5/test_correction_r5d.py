# verification/h7_6_r5/test_correction_r5d.py
# SAMSUNG V4 CORE — H7.6 — CORRECTION R5-D — POSIX GUARD ORDER
# FINAL TARGETED FIX — РЕГРЕССИОННЫЕ ТЕСТЫ
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY.
#
# Единственное замечание аудита R5-C: в
# ensure_no_redirection_for_recovery R3 helper вызывался ПЕРВЫМ, а
# его lstat КОНЕЧНОГО пути резолвит родительские symlink при поиске
# конечного компонента (разрешение пути ядром) — т.е. обращение к
# переадресованному пути происходило ДО проверки компонентов.
# R5-D: POSIX + абсолютный путь → СНАЧАЛА
# _posix_parents_no_redirection, и только после успеха — штатный R3
# helper. Windows и относительные пути — БЕЗ ИЗМЕНЕНИЙ.
#
# Требование ТЗ §4: тест проверяет ПОРЯДОК ВЫЗОВОВ, а не только
# итоговое исключение. Порядок доказывается monkeypatch-обёртками
# ВОКРУГ реальных функций (поведение остаётся реальным, не заглушкой):
# каждая фиксирует (имя, путь) и делегирует оригиналу.

import os

import pytest

import durable_persistence.recovery.discovery as disc
from durable_persistence.recovery.discovery import (
    ensure_no_redirection_for_recovery,
)
from durable_persistence.recovery.errors import (
    PathRedirectionError,
    PathUnavailableError,
)
from durable_persistence.recovery import RECOVER_EXISTING
from verification.h7_6_r5.conftest import run_recovery
from verification.h7_6_r5.test_correction_r5b import (
    _isolated_entry_path,
    _two_cycle,
)

POSIX_ABS = (os.name == "posix")


def _instrument(monkeypatch):
    """Обёртки ВОКРУГ реальных функций: фиксируют порядок вызовов и
    путь, затем делегируют оригиналу. Возвращает (calls, r3_calls,
    parents_calls)."""
    calls = []
    real_parents = disc._posix_parents_no_redirection
    real_r3 = disc.ensure_no_path_redirection

    def spy_parents(path):
        calls.append(("posix_parents", path))
        return real_parents(path)

    def spy_r3(path):
        calls.append(("r3_helper", path))
        r3_calls.append(path)
        return real_r3(path)

    r3_calls = []
    monkeypatch.setattr(disc, "_posix_parents_no_redirection",
                        spy_parents)
    monkeypatch.setattr(disc, "ensure_no_path_redirection", spy_r3)
    return calls, r3_calls


@pytest.mark.skipif(not POSIX_ABS, reason="POSIX-only ordering contract")
def test_RD1_posix_components_checked_before_r3_helper(tmp_path,
                                                       monkeypatch):
    """ТЗ §4: POSIX абсолютный путь — СНАЧАЛА
    _posix_parents_no_redirection, ТОЛЬКО ПОСЛЕ успеха — штатный R3
    helper; оба по одному разу, с тем же путём; guard возвращает
    None. Проверяется ПОРЯДОК ВЫЗОВОВ."""
    # WRC-R1 WS-B: запись создаётся ВНУТРИ tmp_path (дефект абсолютного
    # пути Windows устранён; POSIX-поведение не изменено: путь тот же)
    root = _isolated_entry_path(tmp_path, "C:\\r5-rd1")
    root.mkdir()
    absolute = str(_isolated_entry_path(tmp_path, "C:\\r5-rd1"))
    calls, r3_calls = _instrument(monkeypatch)

    assert ensure_no_redirection_for_recovery(absolute) is None

    assert [name for name, _ in calls] == ["posix_parents", "r3_helper"]
    assert calls[0][1] == absolute and calls[1][1] == absolute
    assert len(r3_calls) == 1


@pytest.mark.skipif(not POSIX_ABS, reason="POSIX-only ordering contract")
def test_RD2_symlink_parent_blocks_before_r3_helper(tmp_path,
                                                    monkeypatch):
    """ТЗ §4: если POSIX-проверка обнаруживает symlink в родительском
    компоненте, R3 helper ВООБЩЕ НЕ вызывается; исходный тип
    исключения (PathRedirectionError R3) и fail-closed поведение
    сохранены."""
    real_dir = tmp_path / "rd2-real"
    real_dir.mkdir()
    link = tmp_path / "rd2-link"
    os.symlink(real_dir, link)
    target = str(link / "storage")
    calls, r3_calls = _instrument(monkeypatch)

    with pytest.raises(PathRedirectionError) as excinfo:
        ensure_no_redirection_for_recovery(target)

    assert [name for name, _ in calls] == ["posix_parents"]
    assert r3_calls == []          # R3 helper НЕ вызывался
    assert "rd2-link" in str(excinfo.value)


@pytest.mark.skipif(not POSIX_ABS, reason="POSIX-only ordering contract")
def test_RD3_relative_path_r3_helper_only(tmp_path, monkeypatch):
    """ТЗ §3: относительные пути — БЕЗ ИЗМЕНЕНИЙ: только штатный R3
    helper; компонентный guard для них не активируется."""
    # WRC-R1 WS-B: каталог создаётся ВНУТРИ tmp_path под тем же
    # Windows-стиль относительным именем (POSIX-поведение не изменено);
    # проверяемая строка "C:\\r5-rd3" (лексический контракт) сохранена
    root = _isolated_entry_path(tmp_path, "C:\\r5-rd3")
    root.mkdir()
    monkeypatch.chdir(tmp_path)  # относительный путь от cwd
    calls, r3_calls = _instrument(monkeypatch)

    assert ensure_no_redirection_for_recovery("C:\\r5-rd3") is None

    assert [name for name, _ in calls] == ["r3_helper"]
    assert len(r3_calls) == 1


@pytest.mark.skipif(not POSIX_ABS, reason="POSIX-only ordering contract")
def test_RD4_missing_components_order_and_semantics_kept(tmp_path,
                                                         monkeypatch):
    """ТЗ §3: семантика отсутствующих компонентов НЕ изменена — guard
    компонентов пропускает отсутствующие (пройти их нельзя), после
    чего штатный R3 helper вызывается; порядок вызовов тот же."""
    target = str(tmp_path / "no-such-dir" / "storage")
    calls, r3_calls = _instrument(monkeypatch)

    assert ensure_no_redirection_for_recovery(target) is None

    assert [name for name, _ in calls] == ["posix_parents", "r3_helper"]
    assert len(r3_calls) == 1


@pytest.mark.skipif(not POSIX_ABS, reason="POSIX-only ordering contract")
def test_RD5_failclosed_refusal_before_r3_helper(tmp_path,
                                                 monkeypatch):
    """ТЗ §4: fail-closed отказ компонентного guard'а ('.'/'..':
    резолюция ядра может пройти по ссылке) возникает ДО вызова R3
    helper; класс СУЩЕСТВУЮЩИЙ (PathUnavailableError), новых
    исключений нет."""
    target = str(tmp_path / "sub" / ".." / "storage")
    calls, r3_calls = _instrument(monkeypatch)

    with pytest.raises(PathUnavailableError):
        ensure_no_redirection_for_recovery(target)

    assert [name for name, _ in calls] == ["posix_parents"]
    assert r3_calls == []


@pytest.mark.skipif(not POSIX_ABS, reason="POSIX-only ordering contract")
def test_RD6_e2e_order_holds_through_recovery(tmp_path, make_cycle,
                                              fake_api, monkeypatch):
    """ТЗ §4/§8: порядок держится и сквозь полный recovery: при
    symlink в родительском компоненте BLOCKED возникает от
    компонентного guard'а ДО любого обращения R3 helper к конечному
    пути; исходная классификация R3 сохранена."""
    from verification.h7_6_r5.test_correction_r5c import (
        _assert_r3_classification_preserved,
    )
    cycle = _two_cycle(make_cycle("r5-rd6"))
    real_home = tmp_path / "rd6-real"
    real_home.mkdir()
    storage = real_home / "st"
    os.rename(cycle.root_path, str(storage))
    os.symlink(real_home, tmp_path / "rd6-link")
    linked_root = tmp_path / "rd6-link" / "st"

    calls, r3_calls = _instrument(monkeypatch)
    report = run_recovery(str(linked_root), RECOVER_EXISTING,
                          api=fake_api)

    # порядок: ТОЛЬКО компонентный guard (hoist N0 + BLOCKED-фолбэк
    # отчёта); R3 helper к конечному пути НЕ вызывается НИ РАЗУ
    assert [name for name, _ in calls] == ["posix_parents",
                                           "posix_parents"]
    assert r3_calls == []
    _assert_r3_classification_preserved(report)
