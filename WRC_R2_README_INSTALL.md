# WRC-R2 — Windows Regression Correction Package R2 — ИНСТРУКЦИЯ УСТАНОВКИ

Поставка устраняет два подтверждённых замечания независимого аудита WRC-R1:

- **ISSUE 1 (G6):** исключение `__pycache__` в `audit_ledger/tests/test_group_g_boundaries_ast.py`
  применялось к любой записи с этим именем (файл/symlink/каталог). Сужено строго до настоящего
  каталога Python cache (PEP 3147): имя + каталог (`S_ISDIR`) + не symlink
  (`os.stat follow_symlinks=False`). Добавлены 9 обязательных сценариев G6-01..G6-09.
- **ISSUE 2 (policy doc):** `HE_P16_R1_1_PASS_FLOOR_POLICY.md` §5 (и §1/§3/§4/§6/§10)
  рассинхронизирован с фактическим `REGISTRY` после R1.2 (`scripts_selftest` 114 → 119) и
  WRC-R1 WS-A (`h7_6_r3` STABLE 259 → PLATFORM_VARIABLE `{nt: 257, posix: 259}`). Таблица и
  пояснения приведены в соответствие коду; кодовые floors НЕ изменялись.

Полное обоснование: `WRC_R2_CORRECTION_REPORT.md`.

> **Источник истины:** кодовые значения `REGISTRY` в `scripts/run_regression.py` — источник
> истины для поведения Runner. Документ описывает эти значения и не изменяет их автоматически.

## 1. Состав поставки (5 файлов, пути относительно корня репозитория)

| Файл | Тип | Назначение |
|---|---|---|
| `audit_ledger/tests/test_group_g_boundaries_ast.py` | модифицирован | G6 strict cache exclusion + 9 сценариев G6-01..G6-09 (WRC-R2 WS-A) |
| `HE_P16_R1_1_PASS_FLOOR_POLICY.md` | модифицирован | Синхронизация §5/§1/§3/§4/§6/§10 с REGISTRY (WRC-R2 WS-B) |
| `WRC_R2_CORRECTION_REPORT.md` | новый | Полный отчёт |
| `WRC_R2_README_INSTALL.md` | новый | Этот файл |
| `WRC_R2_SHA256_MANIFEST.txt` | новый | SHA-256 каждого файла поставки (кроме манифеста) |

Новые тестовые файлы отдельно не добавлялись: 9 сценариев G6 реализованы внутри существующего
`test_group_g_boundaries_ast.py`. `scripts/run_regression.py`, `scripts/tests/test_run_regression.py`,
`verification/h7_6_r5/*` и protected production-source **не изменены**.

## 2. Установка

1. Распаковать ZIP **в корень репозитория** Samsung-V4-CORE. Архив без wrapper-папки; пути
   файлов уже финальные (`audit_ledger/tests/...`, документы в корне). Файлов вне репозитория,
   в корень диска или системные каталоги поставка не пишет.
2. Заменятся ровно 2 кодовых/документных файла и добавятся 3 новых (отчёт, README, манифест).
3. Git-операций поставка не выполняет (commit/push/merge запрещены заданием); установка —
   обычная замена файлов в рабочем дереве. Решение о commit — владельца.

## 3. Сверка целостности (по манифесту)

После распаковки сверить каждый файл побайтно с `WRC_R2_SHA256_MANIFEST.txt`:

```
py -3.11 -c "import hashlib,pathlib;m=pathlib.Path('WRC_R2_SHA256_MANIFEST.txt').read_text(encoding='utf-8');[print('OK' if hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()==h else 'MISMATCH',p) for h,s,p in [l.split(None,2) for l in m.splitlines() if l and not l.startswith('#')]]"
```

Либо любым SHA-256-инструментом по `WRC_R2_SHA256_MANIFEST.txt` (формат: `SHA256  размер  путь`).

## 4. Проверка после установки

**G6 (обязательные сценарии):**
```
py -3.11 -m pytest audit_ledger/tests/test_group_g_boundaries_ast.py -q
```
Ожидается: 23 passed (включая `test_G6_01`..`test_G6_09`). На Windows сценарий G6-04 (symlink)
выполняется при доступности создания symlink (иначе корректный skip с объяснением).

**Полный audit_ledger:**
```
py -3.11 -m pytest audit_ledger -q
```

**Самотесты Runner (включая registry_floors):**
```
py -3.11 -m pytest scripts/tests/test_run_regression.py -q
py -3.11 -m pytest scripts/tests/test_run_regression.py -k "registry_floors" -q
```

**Полный regression (Windows):**
```
py -3.11 scripts/run_regression.py
```
Ожидается: 23 suite PASS, 1 suite SKIP (candidate_legacy LEGACY), `h7_6_r3` → 257 passed +
13 skipped (Windows floor `nt=257`).

## 5. Подтверждённые платформы

- **POSIX/Linux, Python 3.12.16:** TEST-VERIFIED (G6 23/154/170/36, полный regression 23 PASS/1
  SKIP, protected SHA 28/28 OK). JSON-свидетельство `wrc_r2_regression_evidence_posix.json`
  (вне ZIP).
- **Windows/Python 3.11:** NOT RUN. Windows acceptance НЕ заявляется завершённой; реальный
  Windows-прогон выполняется владельцем. Linux baseline как Windows acceptance НЕ выдаётся.

## 6. SHA-256 ZIP

SHA-256 самого ZIP вычисляется по **фактическим байтам** собранного архива
`SAMSUNG_V4_CORE_WRC_R2_CORRECTION.zip` и фиксируется в сопроводительном файле
`WRC_R2_ZIP_SHA256.txt`, поставляемом **рядом с ZIP (вне архива)**. Внутри архива
литеральное значение не приводится намеренно: ZIP-отчёт/README/манифест являются частью
архива, и внедрение в них SHA самого ZIP создало бы самоссылочную зависимость (прецедент
WRC-R1 — значение также вынесено наружу). Значение также приводится в финальной заметке
доставки исполнителя.
