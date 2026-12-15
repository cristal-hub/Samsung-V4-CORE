# HE-P16 R1.4 — WINDOWS ACCEPTANCE REPORT

**Дата:** 2026-12-15. **Статус Windows-приёмки: NOT RUN.**

Реальная Windows-среда (Windows 10/11 x64, Python 3.11, pytest 9.x) в песочнице поставки недоступна (Linux, Python 3.12.16). По заданию §12: Linux-проверки НЕ являются Windows-приёмкой; mock/двойник kernel32 НЕ выдаётся за платформенную приёмку; ни один Windows-факт не заявлен проверенным.

---

## 1. Что выполнено и что NOT RUN (честно)

| Артефакт | Состояние | Статус |
|---|---|---|
| suspended-spawn архитектура (Job pre-spawn → CREATE_SUSPENDED → Assign → Thread-snapshot → Resume) | реализована; порядок и fail-closed-оркестрация доказаны C6/C8 на двойнике + реальных subprocess Linux-стенда | код готов; **исполнение на Windows NOT RUN** |
| ResumeThread/OpenThread/Thread32* объявления и семантика возвратов | статически доказаны (C5); ((DWORD)-1)-канал, счётчик==1 | **исполнение на x64 NOT RUN** |
| Job Object: KILL_ON_JOB_CLOSE, ActiveProcesses-доказательство, наследование, breakaway-отказ, вложенные задания | реализовано; тесты W02–W06/W14/W17/W18 готовы | **NOT RUN** |
| taskkill fallback + accounting-доказательство + blind-spot | реализовано; C7/C8 + W23/W24 | **NOT RUN** |
| W-матрица W00–W30 (31 реальный Windows-тест) | реализована, `skipif(os.name != "nt")`; на Linux 31 SKIP | **NOT RUN** |
| HANDLE-баланс | двойник-стенд (C6/C8) | системный замер на Windows — NOT RUN (протокол §4 HANDLE_LIFECYCLE_REPORT) |
| Ctrl+C/CTRL_BREAK e2e | реализовано (W20) | **NOT RUN** |
| G5 (реальные Windows process-tree tests) | — | **NOT RUN** |

## 2. Калибровочные ожидания (для сверки владельцем)

| Метрика | Linux (факт R1.4) | Windows (ожидание) | Основание |
|---|---|---|---|
| Самотесты collected | 193 (157 passed + 36 skipped) | 193 | параметризации нет |
| Самотесты passed | 157 | ≥187 | 31 W-тест начнут выполняться; 5 прежних Windows-only тоже выполнятся (skip исчезает); возможные честные skip: W20 при отсутствии консольных событий |
| Самотесты skipped | 36 | ≤1 (только W20-окружение) | — |
| Полная regression | 23/23 PASS, exit 0 | 23/23 PASS, exit 0 | floors неизменны; selftest floor 119 ≤ passed |
| Production passed | 3825 | 3825 | детерминизм (прецедент R1.2/R1.3) |
| Selftest floor | 119 (PLATFORM_VARIABLE, сохранён) | 119 | floor-политика; перекалибровка — отдельное решение владельца |

## 3. Воспроизводимый чек-лист Windows-приёмки (владелец)

Среда: Windows 10/11 x64, Python 3.11 (`py -3.11`), pytest 9.x, рабочая директория — корень репозитория (содержимое ZIP перенесено в корень с сохранением путей).

| # | Шаг | Команда | Ожидаемый результат | Зафиксировать |
|---|---|---|---|---|
| 1 | Версии среды | `py -3.11 --version && py -3.11 -m pytest --version && ver` | Windows 10/11 x64; Python 3.11; pytest 9.x | точные строки |
| 2 | Структуры/ABI (W00) | `py -3.11 -m pytest scripts/tests/test_run_regression.py -k w00 -v -p no:cacheprovider` | PASS: все sizeof, THREADENTRY32W=28 | вывод |
| 3 | Suspended-контракты | `py -3.11 -m pytest scripts/tests/test_run_regression.py -k "w07 or w08 or w09" -v -p no:cacheprovider` | 3 PASS: маркеры до/после Resume | вывод |
| 4 | Отказы WinAPI | `py -3.11 -m pytest scripts/tests/test_run_regression.py -k "w10 or w11 or w12 or w13 or w14 or w15 or w16" -v -p no:cacheprovider` | все PASS: fail-closed/статусы | вывод |
| 5 | Вложенное задание и breakaway | `-k "w17 or w18"` | NESTED_OK; REFUSED | вывод |
| 6 | Деревья/timeout/Ctrl+C/сироты/циклы/параллель/launcher/слепое пятно/финал | `-k "w0[1-6] or w19 or w20 or w21 or w22 or w23 or w24 or w25 or w26 or w27 or w28 or w29 or w30"` | все PASS (W20 допускает честный skip при отсутствии консоли) | per-test |
| 7 | Полная W-матрица + C-блоки | `py -3.11 -m pytest scripts/tests/test_run_regression.py -q -p no:cacheprovider` | ≥187 passed, 0 failed, ≤1 skipped | collected/passed/skipped, exit code |
| 8 | Полная regression №1 | `py -3.11 scripts/run_regression.py --json-out <вне репо>\r1_4_win_official.json` | 23/23 PASS; selftest ≥187 passed; exit 0 | счётчики всех 23 наборов |
| 9 | Полная regression №2 | повтор с другим --json-out | бит-в-бит счётчики | дельта |
| 10 | Protected SHA audit | `py -3.11 r1_2_protected_audit.py .` | 28 файлов; MISMATCH=0; MISSING=0 | вывод |
| 11 | git scope | `git status --short` | только 2 разрешённых исходника + документы R1.4 | вывод |
| 12 | Отсутствие оставшихся процессов | `tasklist /V | findstr python` после всех прогонов; либо `py -3.11 -m pytest ... -k w30` | ни одного python-процесса серии `r1_4_wmatrix_*`; W30 PASS | вывод |
| 13 | HANDLE smoke | протокол HE_P16_R1_4_HANDLE_LIFECYCLE_REPORT.md §4 (20 циклов) | дельта ≈ 0 | before/after |
| 14 | Перекалибровка floor (опционально) | §7 HE_P16_R1_1_PASS_FLOOR_POLICY.md | floor остаётся 119 до явного решения | решение |

Фиксация результатов: точные версии/выводы шагов 1–14 внести в §4 этого отчёта при приёмке. При расхождениях — diag-поля runner'а (lifecycle/job/resume/termination_status/probe) локализуют стадию.

## 4. Результаты приёмки владельца (заполняется при выполнении)

_Место для фактических результатов владельца: дата, версии, выводы шагов 1–14, выявленные расхождения._
