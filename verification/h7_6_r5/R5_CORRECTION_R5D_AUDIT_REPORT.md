# SAMSUNG V4 CORE — H7.6 — CORRECTION R5-D
# R5_CORRECTION_R5D_AUDIT_REPORT.md
# POSIX GUARD ORDER — FINAL TARGETED FIX

**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.
**Дата:** 2026-12-10 (Europe/Moscow).
**Предыдущие поставки:** R5, R5-A (`55d0236`), R5-B (`823055e`),
R5-C (`bb013fc`).

---

## 1. Исходный HEAD

`bb013fc127af9e3a67a967ca982daa1f53ac8f7f` (ветка main). HEAD
совпадает с заданным; дерево чистое до правок; все 4 файла поставки
R5-C — побайтовое совпадение с baseline (проверено перед checkout).
Commit/push/PR/merge НЕ выполнялись.

## 2. Изменённые файлы

```
M  durable_persistence/recovery/discovery.py          (только guard-функция + импорт)
N  verification/h7_6_r5/test_correction_r5d.py       (6 порядок-тестов)
N  verification/h7_6_r5/R5_CORRECTION_R5D_AUDIT_REPORT.md (настоящий отчёт)
```

`engine.py` в R5-D НЕ изменялся. Protected paths НЕ изменены
(§7). Новые модули в `durable_persistence/` НЕ добавлялись —
закрытый перечень плана §16.3 (G63-аудит «ровно 10 модулей») не
нарушен.

## 3. Старый и новый порядок проверок

**Старый порядок (R5-C, замечание аудита):**

```
ensure_no_redirection_for_recovery(root_path):
    1. ensure_no_path_redirection(root_path)      # R3 helper — lstat
                                                  # КОНЕЧНОГО пути
    2. _posix_parents_no_redirection(root_path)   # POSIX-компоненты
```

На POSIX lstat конечного пути в R3 helper резолвит родительские
symlink при поиске конечного компонента (разрешение пути ядром) —
обращение к переадресованному пути происходило ДО проверки его
компонентов.

**Новый порядок (R5-D):**

```
ensure_no_redirection_for_recovery(root_path):
    if os.name == "posix" and os.path.isabs(root_path):
        1. _posix_parents_no_redirection(root_path)   # СНАЧАЛА —
                                                      # lstat каждого
                                                      # существующего
                                                      # компонента
    2. ensure_no_path_redirection(root_path)          # штатный R3
                                                      # helper — обе
                                                      # платформы
```

* POSIX + абсолютный путь: проверка родительских компонентов
  ПЕРВОЙ; при обнаружении symlink R3 helper НЕ вызывается вовсе;
  после успешной компонентной проверки вызывается штатный R3 helper.
* Windows и относительные пути: БЕЗ ИЗМЕНЕНИЙ — только публичный R3
  helper `ensure_no_path_redirection` (не удалён, не заменён
  собственной реализацией; Windows-механика не затронута).
* Семантика отсутствующих компонентов, ошибок и существующих
  исключений НЕ изменена (RD4): отсутствующие компоненты guard
  пропускает, затем вызывается R3 helper; классы отказов — те же
  СУЩЕСТВУЮЩИЕ R3 (`PathRedirectionError`/`PathUnavailableError`/
  `InvalidPathError`); новых исключений/H76-кодов/состояний нет.
  Честная фиксация: для пути, отказоносного для ОБОИХ guard'ов
  (например «.»/«..»), на POSIX абсолютных путях теперь первым
  срабатывает компонентный fail-closed отказ
  (`PathUnavailableError`) — тот же R3-класс, порядок отказов
  изменился в соответствии с новым порядком проверок (RD5).

## 4. Результаты теста порядка вызовов

Порядок доказывается monkeypatch-обёртками ВОКРУГ реальных функций
(поведение реальное, не заглушки): каждая фиксирует (имя, путь) и
делегирует оригиналу. `test_correction_r5d.py` — 6 passed:

| Тест | Доказательство | Результат |
|---|---|---|
| RD1 | POSIX absolute: вызовы РОВНО `["posix_parents", "r3_helper"]`, по одному разу, тот же путь, guard → None | passed |
| RD2 | symlink в родительском компоненте: вызов РОВНО `["posix_parents"]`; `r3_calls == []` — R3 helper НЕ вызван; `PathRedirectionError` (класс R3) | passed |
| RD3 | относительный путь: РОВНО `["r3_helper"]` — ветка без изменений | passed |
| RD4 | отсутствующие компоненты: порядок тот же `["posix_parents", "r3_helper"]`, семантика пропуска сохранена | passed |
| RD5 | «.»/«..» — fail-closed отказ компонентного guard'а ДО R3 helper; `r3_calls == []`; СУЩЕСТВУЮЩИЙ `PathUnavailableError` | passed |
| RD6 | e2e сквозь recovery: symlink-родитель → BLOCKED, вызовы только `posix_parents` (hoist N0 + BLOCKED-фолбэк отчёта), R3 helper ни разу; классификация R3 сохранена (B-37N) | passed |

**Попутно найденный и исправленный дефект R5-C (обнаружен RD5):**
в `discovery.py` имя `PathUnavailableError`, используемое
модульным guard'ом `_posix_parents_no_redirection`, не было
импортировано на уровне модуля (импортировалось только локально
внутри `inventory_storage_tree`) — ветка «.»/«..» завершалась
`NameError` вместо честного fail-closed отказа. Исправлено
добавлением модульного импорта (разрешённый файл); ветка покрыта
RD5.

## 5. Результаты R5 и регрессии (Linux 5.10.134-013.15.kangaroo.al8.x86_64, CPython 3.12.16; команда `py -3.11` в среде отсутствует — фактический интерпретатор указан честно)

```
python3 -m pytest verification/h7_6_r5 -q  → 120 passed, 5 skipped (0 failed)
python3 -m pytest verification/h7_6_r4 -q  → 210 passed, 3 skipped (0 failed)
python3 -m pytest verification/h7_6_r3 -q  → 250 passed, 9 skipped, 2 failed
python3 -m pytest verification/h7_6_r2 -q  → 103 passed, 9 skipped, 1 failed
```

* R5: 120 = 96 (R5-A) + 8 (R5-B POSIX) + 10 (R5-C) + 6 (R5-D);
  все тесты R5-A/B/C сохранены БЕЗ изменений.
* Известные структурные конфликты R2/R3 сохраняются и НЕ
  исправлялись (ТЗ §6): r3
  `TestStructuralNoFutureStages::test_no_future_stage_directories_created`
  и `::test_no_trading_or_broker_imports` — FAILED; r2
  `TestTW7ExternalModificationContext::test_boundary_no_recovery_in_r2`
  — FAILED.

## 6. Windows-only skipped tests (не считаются пройденными)

Ровно 5 skipped в наборе r5 — ВСЕ win32-only, на Linux-среде:

```
SKIPPED verification/h7_6_r5/test_correction_r5b.py:394  Windows junction/reparse test
SKIPPED verification/h7_6_r5/test_correction_r5b.py:408  Windows junction/reparse test
SKIPPED verification/h7_6_r5/test_correction_r5b.py:423  Windows junction/reparse test
SKIPPED verification/h7_6_r5/test_correction_r5b.py:442  Windows junction/reparse test
SKIPPED verification/h7_6_r5/test_correction_r5b.py:456  Windows junction/reparse test
```

Прочие skipped: 3 × REAL_WINDOWS_ONLY (r4), 9 × win32-only (r3),
9 × win32-only (r2). Windows-поведение в R5-D НЕ изменено (ветка
Windows — РОВНО прежний вызов R3 helper), поэтому новые win32-only
тесты не требуются.

## 7. Неизменность protected paths и сохранение R5-A/B/C

`git status --porcelain` относительно `bb013fc`: изменён ТОЛЬКО
`durable_persistence/recovery/discovery.py` + добавлены два файла в
`verification/h7_6_r5/`. НЕ изменены: `durable_persistence/storage/**`
(весь R3), `platform/**` (R2), `flush/**` (R4/R4-A), H2 validators,
H7.3/H7.4/H7.5, Stage 0, Owner Ratification, `engine.py`, verification
R2/R3/R4.

Сохранено без изменений: R5-A N-07(v) semantics; R5-B no-follow
inventory; R5-C INITIALIZE_NEW guard (guard ДО isdir, честная
redirection-пометка); Windows junction/reparse guards; штатная
классификация R3; честный partial inventory; запрет чтения внешних
файлов; отсутствие автоматического восстановления и записи; R5
реализует только N0–N4 — R6/R7, RESUME, RECOVERY_COMPLETE,
ACK_COMMIT отсутствуют; manifest/ACK/metadata/segment schemas без
изменений.

## 8. Read-only подтверждение

RD6: read-only прогон через recovery (BLOCKED при переадресации);
тесты R5-A/B/C (включая G62/G63 AST-аудиты, RC4/RC5/RC6 read-only
дайджесты) проходят без изменений; в разрешённых файлах не добавлено
ни записи, ни удаления, ни переименования.

## 9. SHA-256 изменённых/новых файлов

```
durable_persistence/recovery/discovery.py    eed03b6853264fbb76e0e40530e27d8e1839d73e4fe4214e82b76d7e62bacb09
verification/h7_6_r5/test_correction_r5d.py  50002fb6a123d886fd47056d0a13fcc9ba8f7b3e197e06e30125afb43d13d5e8
```
SHA-256 финализированного отчёта и ZIP-архива — в текстовом delivery
report поставки.

## 10. Критерии приёмки (§8)

1. На POSIX проверка родительских компонентов первой — ДА (RD1/RD4).
2. При обнаружении symlink R3 helper не вызывается — ДА (RD2/RD6:
   `r3_calls == []`).
3. После успешной POSIX-проверки вызывается штатный R3 helper —
   ДА (RD1/RD4).
4. Windows-поведение не изменено — ДА (§3, §6; ветка Windows —
   ровно прежний вызов R3 helper).
5. Все R5-A/B/C тесты сохранены — ДА (120 passed, прежние тесты не
   изменялись).
6. Protected paths не изменены — ДА (§7).
7. R5 остаётся READ-ONLY — ДА (§8).
8. Отчёт точно отражает результаты — ДА (§5: фактический
   интерпретатор 3.12.16/Linux; Windows-only skipped не считаются
   пройденными — §6; r3/r2 конфликты указаны как сохраняющиеся).
