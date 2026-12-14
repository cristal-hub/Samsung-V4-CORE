# F1_03R1_REGRESSION_TEST_REPORT.md
# STAGE F1 — CORRECTION 03R1 — НЕЗАВИСИМЫЙ ОТЧЁТ О РЕГРЕССИИ

Среда аудита: Linux sandbox; Python 3.12.16 (CPython, Clang 23.1.3);
pytest 9.0.2; Python 3.11 ОТСУТСТВУЕТ в среде (не устанавливался,
системный Python не менялся) — совместимость с 3.11 НЕ проверялась
(ограничение зафиксировано; поставка также честно не заявляет 3.11).

Изолированная копия: клон HEAD `0bba1d59` + наложение review-поставки
03R1 (carrier_integration.py + 6 тест-файлов). Наложение разрешено
заданием (§2: «запускать тесты в изолированной копии»); корневые
исходники в НЕТРОНУТОМ клоне HEAD не изменялись (git status clean по
tracked-файлам).

Методология: per-package `python -m pytest -q <suite>` — отдельный
pytest-процесс на набор (раскладка репозитория не допускает одного
mega-run: коллизии имён conftest между пакетами — 42 collection errors
при попытке объединения; это штатная граница, не дефект 03R1).
Журналы: work/logs/*.log, exit-коды зафиксированы.

---

## 1. Полный прогон в обязательном порядке §9 (25 наборов)

| # | Набор | Exit | Результат (факт) | Заявка GLM | Совпадение |
|---|---|---|---|---|---|
| 1 | Независимый adversarial-набор (аудитора) | 0 | 41 passed | — | — |
| 2 | Поставка 03R1 (test_stage_f1_correction03r1_nonbar_witness.py) | 0 | 12 passed | 12 | ДА |
| 3 | Весь historical_engine (с наложенной поставкой) | 0 | **766 passed** | 766 | ДА |
| 4 | H.3 strategy_runtime | 0 | 150 passed | 150 | ДА |
| 5 | H.2 integrated | 0 | 159 passed, 1 skipped | 159+1 | ДА |
| 6 | exit_contracts | 0 | 445 passed | 445 | ДА |
| 7 | exit_glue | 0 | 85 passed | 85 | ДА |
| 8 | runtime_orchestration | 0 | 85 passed | 85 | ДА |
| 9 | virtual_execution | 0 | 312 passed | 312 | ДА |
| 10 | virtual_position | 0 | 207 passed | 207 | ДА |
| 11 | decision_engine | 0 | 180 passed | 180 | ДА |
| 12 | decision_stream | 0 | 62 passed | 62 | ДА |
| 13 | signal_interpretation | 0 | 53 passed | 53 | ДА |
| 14 | risk_gate | 0 | 93 passed | 93 | ДА |
| 15 | audit_ledger | 1 | **1 failed, 144 passed** | 1 failed (baseline) | ДА |
| 16 | execution_audit_glue | 0 | 54 passed, 3 warnings | 54 | ДА |
| 17 | Gate-2 pre (verification/h7_5_gate2_pre) | 0 | 89 passed | 89 | ДА |
| 18 | H7.6 R2 | 0 | 108 passed, 9 skipped | 108/9 | ДА |
| 18 | H7.6 R3 | 0 | 259 passed, 11 skipped | 259/11 | ДА |
| 18 | H7.6 R4 | 0 | 218 passed, 5 skipped | 218/5 | ДА |
| 18 | H7.6 R5 | 0 | 128 passed, 7 skipped | 128/7 | ДА |
| 18 | H7.6 R6 | 0 | 106 passed, 2 skipped | 106/2 | ДА |
| 18 | H7.6 R7 | 0 | 82 passed, 1 skipped | 82/1 | ДА |
| 18 | H7.6 R8 | 0 | 39 passed | 39 | ДА |
| 19 | Смежные delivery-тесты (03R/03/02/carrier/import) | 0 | 131 passed | — | — |

**Итог: 4006 passed / 1 failed / 36 skipped по 25 наборам**
(в чистом окружении без артефакта __pycache__: 4007 passed / 0 failed /
36 skipped). Warnings: 3 (execution_audit_glue, декларированы, не
скрыты). XFailed: нет. Skips: штатные маркеры защищённых наборов (36),
совпадают с 03R-прогоном поставки.

## 2. Единственный failed: baseline-артефакт, НЕ 03R1 (доказано)

`audit_ledger/tests/test_group_g_boundaries_ast.py::test_G6_package_composition`
— тест утверждает точный состав каталога пакета `audit_ledger`; pytest
ПРИ ИМПОРТЕ пакета создаёт `audit_ledger/__pycache__` (байт-компиляция),
после чего состав каталога содержит лишний элемент.

Независимое доказательство baseline-природы:
1. Прогон ПЕРВЫМ же набором на ЧИСТОМ клоне HEAD (без overlay, без
   предыдущих запусков) → `1 failed, 144 passed` — failure существует
   на baseline ДО каких-либо изменений 03R1.
2. Root cause: `rm -rf audit_ledger/__pycache__` + `PYTHONDONTWRITEBYTECODE=1`
   → **145 passed, 0 failed** (и в pristine-клоне, и в изолированной
   копии). Механизм полностью объясняется средой выполнения.
3. Связь с 03R1: изменения 03R1 (witness в carrier_integration.py + новый
   тест-файл) не импортируются audit_ledger и не могут создавать
   `__pycache__` в его каталоге — независимость доказана.
4. Поставка заявляет тот же отказ как baseline (1 failed / 144) с
   stash-прогоном на чистом дереве — независимо подтверждено.

## 3. Второй известный артефакт: candidate (вне обязательного списка §9)

`python -m pytest candidate/` на чистом HEAD → collection error
`ModuleNotFoundError: No module named 'main'` (candidate/conftest.py:174).
Воспроизведён на чистом HEAD без overlay — pre-existing, не связан с
03R1, поставка корректно декларирует его как baseline и не исправляет.
В полный итог не включён (не запускается вовсе — 0 тестов).

## 4. Baseline-отказы: политика

Ни один baseline-артефакт не исправлялся (запрет §9 задания соблюдён).
Сравнение с исходным состоянием выполнено на чистом клоне HEAD; доказано,
что оба артефакта не появились из-за Correction 03R1.

## 5. Сопоставление с заявкой дневного GLM

Заявлено: historical_engine 766; H.3 150; H.2 159+1; audit_ledger
«остался один baseline failure»; Python 3.12.16; 3.11 не запускался.
Независимое воспроизведение совпало ПО ВСЕМ пунктам (таблица §1).
Цифры поставки не копировались в этот отчёт до фактического прогона:
все значения получены из журналов аудита (work/logs/*.log, exit-коды).

## 6. Воспроизводимость

Точная команда каждого набора и полный stdout/stderr —
F1_03R1_REPRODUCIBILITY.md; журналы сохранены аудитором
(log-файлы 01–19; итоговая строка каждого прогона приведена в §1).
Повторный прогон полной последовательности даёт идентичные результаты
(проверено повторным запуском мастер-скрипта).
