# WRC-R1 — Windows Regression Correction Package R1 — ИНСТРУКЦИЯ УСТАНОВКИ

Поставка исправляет четыре дефекта, обнаруженных первым реальным Windows regression-прогоном
(Python 3.11): ложный FAIL `h7_6_r3` из-за платформенной дельты floors; создание объектов
`C:\r5-*` в корне диска тестами R5; ложный FAIL `audit_ledger.test_G6` на `__pycache__`;
невыполнимость самотестов Runner'а (32 ERROR) + два pre-existing дефекта HEAD, препятствовавшие
запуску selftest на любой платформе.

Полное обоснование: `WRC_R1_CORRECTION_REPORT.md` (разделы A–J). Перекалибровка floor'ов:
дополнение §10 в `HE_P16_R1_1_PASS_FLOOR_POLICY.md` (процедура §7 политики).

## 1. Состав поставки (10 файлов, пути относительно корня репозитория)

| Файл | Workstream | Назначение |
|---|---|---|
| `scripts/run_regression.py` | A | Платформенно-осведомлённые floors: `Suite.platform_min_expected_passed`, `resolve_suite_floor()`, `h7_6_r3` → PLATFORM_VARIABLE {nt:257, posix:259}, `SuiteResult.floor_platform`, план JSON + `platform_min_expected_passed`, SCHEMA_VERSION=4 |
| `scripts/tests/test_run_regression.py` | A, D | 13 тестов `test_wsa_*`; обновлённый тест политики floors; исправление двойников Toolhelp (`Thread32First/Next`) и фикстуры `proc._handle` |
| `verification/h7_6_r5/test_correction_r5b.py` | B | Helper `_isolated_entry_path`; изоляция мест r5b:319, r5b:462 |
| `verification/h7_6_r5/test_correction_r5c.py` | B | Изоляция мест r5c:250, r5c:345 |
| `verification/h7_6_r5/test_correction_r5d.py` | B | Изоляция мест r5d:71, 73, 109 (не указаны в ТЗ, найдены аудитом) |
| `audit_ledger/tests/test_group_g_boundaries_ast.py` | C | G6: строгое разделение source/cache/unknown + 7 негативных тестов |
| `HE_P16_R1_1_PASS_FLOOR_POLICY.md` | A | §10: протокол перекалибровки h7_6_r3 |
| `WRC_R1_CORRECTION_REPORT.md` | все | Полный отчёт (A–J) |
| `WRC_R1_README_INSTALL.md` | все | Этот файл |
| `WRC_R1_SHA256_MANIFEST.txt` | все | SHA-256 каждого файла поставки |
| `wrc_r1_official_linux.json` | evidence | JSON-отчёт полного regression-прогона Linux (Python 3.12, final_status PASS) — доказательство, не часть кода |

## 2. Установка

1. Распаковать ZIP **в корень репозитория** (архив без wrapper-папки; пути файлов уже финальные:
   `scripts/...`, `verification/...`, `audit_ledger/...`, документы в корне).
   Никаких файлов в корень диска, вне репозитория или в системные каталоги поставка не пишет.
2. Проверить, что заменились ровно 7 кодовых/документных файлов и добавились 4 новых
   (отчёт, README, манифест, JSON-свидетельство). Сверка целостности:
   `py -3.11 -c "import hashlib,pathlib;[print(hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest(),p) for p in [...]]"`
   либо любым SHA-256-инструментом по `WRC_R1_SHA256_MANIFEST.txt`.
3. Ничего коммитить не нужно: установка — обычная замена файлов в рабочем дереве; Git-операции
   поставка не выполняет (решение о commit — владельца).

## 3. Проверка после установки (Windows)

```
py -3.11 scripts/run_regression.py --list
py -3.11 -m pytest -q verification/h7_6_r5
py -3.11 -m pytest -q -rs verification/h7_6_r3
py -3.11 -m pytest -q audit_ledger/tests
py -3.11 -m pytest -q scripts/tests
py -3.11 scripts/run_regression.py --json-out C:\Temp\wrc_r1_windows.json
```

Ожидания и интерпретация:
* `--list`: строка `h7_6_r3 ... floor=257[PLATFORM_VARIABLE] платформы:nt=257,posix=259` (на Windows резолвится 257);
* R5: без единого `failed`; НИ ОДНОГО нового объекта в корне диска (если в `C:\` ещё лежат
  старые `C:\r5-rb5-link`, `C:\r5-rc6-link`, `C:\r5-rc9-empty` от прежнего дефектного прогона —
  это НЕ новые создания; решение об их удалении — владельца, поставка их не трогает);
* R3: `257 passed, 13 skipped` и статус PASS (floor Windows = 257; каждый skip имеет маркер в исходниках);
* audit_ledger: PASS при любом состоянии `__pycache__`; любой посторонний файл в `audit_ledger/`
  по-прежнему даёт FAIL (проверка не ослаблена);
* полный regression: все наборы PASS, кроме возможных пре-существующих environmental
  отказов, задокументированных ранее (см. политику §8 — L-06 decision_engine при флаттерах).

## 4. Ограничения

* Поставка НЕ выполняла Windows-acceptance (среда исполнителя — Linux): все Windows-числа
  помечены CODE-VERIFIED / NOT PROVEN до приёмки владельцем (честная маркировка — §J отчёта).
* Production-код (durable_persistence, audit_ledger-ядро, исторический движок, H2/H3, контракты)
  не изменялся; защищённые 28 файлов сверены по SHA-256 до и после — бит-в-бит идентичны.
* Git-операции не выполнялись; `main` не менялся.
