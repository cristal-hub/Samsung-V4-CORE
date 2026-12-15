# HE-P16 R1.3 — WINDOWS ACCEPTANCE REPORT

**Дата:** 2026-12-15. **Статус Windows-приёмки: NOT RUN** — реальная Windows-среда в песочнице поставки недоступна (Linux). Задание §10.1: «Если Windows недоступна, Windows acceptance имеет статус NOT RUN. Никакие Linux или mock результаты не могут заменить этот пункт». Статус соблюдён дословно: ни один Windows-факт не заявлен проверенным.

---

## 1. Что ПОДГОТОВЛЕНО для приёмки (все код-артефакты готовы)

| Артефакт | Состояние |
|---|---|
| Единый WinAPI-адаптер с полными объявлениями (11 функций, pointer-sized HANDLE, GetLastError-канал) | реализован; объявления проверены тестами C5 (Linux-метаданные + двойник) |
| Job Object lifecycle (создание→Set→Assign→Terminate+подтверждение→Close, стадии отказов) | реализован; оркестрация проверена C6 на реальных subprocess |
| Fallback-контракт с полной диагностикой и доказательствами (снимок/проба/замыкание) | реализован; проверен C7 (включая «rc==0 — не доказательство») |
| W-матрица W00–W18 (19 РЕАЛЬНЫХ Windows integration tests, `skipif(os.name != "nt")`) | реализована; на Linux — честный SKIP |
| Windows-only тесты R1.2 (3 шт.) | сохранены без изменений |
| HANDLE-гигиена (владелец, идемпотентность, счётчики) | реализована; протокол реального замера — HANDLE_LIFECYCLE_REPORT §4 |

## 2. Что НЕ выполнялось и НЕ заявляется (честно)

* реальное поведение kernel32 на x64 Windows (объявления, коды ошибок, sizeof структур) — **не исполнялось**;
* AssignProcessToJobObject/QueryInformationJobObject/TerminateJobObject/Toolhelp32 на живых процессах Windows — **не вызывались**;
* taskkill fallback на реальном дереве Windows — **не запускался**;
* Ctrl+C/CTRL_BREAK доставка — **не проверялась**;
* G5 (все реальные Windows process-tree tests) и полноценная Windows-приёмка — **NOT RUN** (задание §14 допускает: G2/G3 — частично по коду и тестам; G5 — NOT RUN).

## 3. Воспроизводимый чек-лист Windows-приёмки (владелец)

Среда: Windows 10/11 x64, Python 3.11 (`py -3.11`), pytest проекта (9.x). Рабочая директория — корень репозитория.

| # | Шаг | Команда | Ожидаемый результат | Зафиксировать |
|---|---|---|---|---|
| 1 | Версии среды | `py -3.11 --version; py -3.11 -m pytest --version; systeminfo \| findstr /B /C:"OS Name" /C:"OS Version"` | Windows 10/11 x64; Python 3.11; pytest 9.x | точные строки |
| 2 | Самотесты целиком | `py -3.11 -m pytest scripts/tests/test_run_regression.py -q -p no:cacheprovider` | **162 passed + 5 skipped, 0 failed** (143 POSIX-runnable + 19 W-тестов выполнятся; 5 прежних Windows-only пропусков нет — они выполняются; единственные skip — environment-ограниченные W07/W11 при наличии) | collected/passed/failed/skipped, exit code |
| 3 | W-матрица подробно | `py -3.11 -m pytest scripts/tests/test_run_regression.py -k "_w0 or _w1" -v -p no:cacheprovider` | все W00..W18 PASS (W07 — PASS или SKIP с причиной console-ограничения) | per-test статус |
| 4 | Полная regression №1 | `py -3.11 scripts/run_regression.py --json-out <вне репо>\r1_3_win_official.json` | 23/23 PASS; scripts_selftest ≈ 162 passed + 5 skipped; exit 0 | счётчики всех 23 наборов |
| 5 | Полная regression №2 (подтверждение) | повтор команды с другим --json-out | бит-в-бит те же счётчики | дельта |
| 6 | Protected SHA audit | `py -3.11 r1_2_protected_audit.py .` | 28 файлов; MISMATCH=0; MISSING=0 | вывод |
| 7 | git scope | `git status --short; git diff --stat` | только 2 разрешённых исходника + документы R1.3 | вывод |
| 8 | W07 Ctrl+C (если тест дал SKIP) | ручной прогон runner с спящим набором + Ctrl+C в консоли | exit 130; JSON записан; pytest-потомок мёртв | факт |
| 9 | Проверка живых процессов после всех прогонов | Task Manager / `tasklist /V` — отсутствие python-процессов серии `r1_3_wmatrix_*` | ни одного оставленного процесса | скрин/вывод |
| 10 | HANDLE smoke test | протокол HANDLE_LIFECYCLE_REPORT §4 (серия ≥20 повторов) | дельта handle ≈ 0 | before/after |
| 11 | Перекалибровка floor (опционально, решение владельца) | сверить фактический selftest-счётчик Windows (ожидается 162 passed) с floor=119; при желании зафиксировать новое значение по §7 политики floors | floor остаётся 119 до явного решения | решение |

Фиксация результатов: точная версия Windows/архитектура/Python/pytest, команды, cwd, exit code, collected/passed/failed/skipped, время выполнения — добавить в этот отчёт (§5) при приёмке.

## 4. Ожидаемые значения для сверки (калибровочные)

| Метрика | Linux (факт R1.3) | Windows (ожидание) | Основание |
|---|---|---|---|
| Самотесты collected | 167 | 167 | 151 тестовая функция, параметризация без изменений |
| Самотесты passed | 143 | 162 | +19 W-тестов начнут выполняться |
| Самотесты skipped | 24 | 5 | 19 W-тестов перестанут быть skip; 5 прежних Windows-only выполнятся → skip исчезнет... **уточнение:** 5 прежних skip — это Windows-only тесты R1/R1.2, на Windows они ВЫПОЛНЯЮТСЯ → skipped=0; единственные возможные skip — W07/W11 при environment-ограничениях |
| Полная regression | 23/23 PASS, exit 0 | 23/23 PASS, exit 0 | floors неизменны; selftest floor 119 ≤ 162 |
| Production passed | 3825 | 3825 | бит-в-бит детерминизм (R1.2 прецедент) |

## 5. Результаты приёмки владельца (заполняется при выполнении)

_Место для фактических результатов владельца: дата, версии, выводы шагов 1–11, выявленные расхождения._
