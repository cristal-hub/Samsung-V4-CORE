# SAMSUNG V4 — STAGE H.7.1
# TEST RUN INSTRUCTIONS — ПОШАГОВЫЕ КОМАНДЫ ЗАПУСКА

**Дата:** 2026-12-02.
**Предусловие:** репозиторий `Samsung-V4-CORE`, ветка `main`, дерево с
распакованной поставкой H.7.1 (каталог `signal_interpretation/` в
корне и `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_1/`).
Все команды выполняются ИЗ КОРНЯ репозитория. SHA-гейт conftest H.7.1
запрещает запуск на изменённом H.2 (якорь
`41da257508c9867862f36947e54f93f9d095202a768cd3250cb3222020871090`
для `strategy_definitions/model.py` — прецедент conftest
H.3/H.5/H.6/H.7.0).

## 1. Windows PowerShell

```powershell
# Перейти в корень репозитория
cd C:\path\to\Samsung-V4-CORE

# (рекомендуется) чистое виртуальное окружение
python -m venv .venv-h71
.\.venv-h71\Scripts\Activate.ps1
python -m pip install --upgrade pip pytest

# 1) Матрица H.7.1 (53 теста: группы A-17, B-6, C-5, D-6, E-11, F-8;
#    вкл. Q7-1/Q7-2/Q7-3 коррекции H.7.1.1)
python -m pytest signal_interpretation\tests -q --no-header

# 2) Регрессия H.7.0 (эталон: 62 passed)
python -m pytest decision_stream\tests -q --no-header

# 3) Регрессия H.6 (эталон: 180 passed)
python -m pytest decision_engine\tests -q --no-header

# 4) Регрессия H.2 (эталон: 159 passed, 1 skipped)
python -m pytest Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED\tests -q --no-header

# 5) Регрессия H.3 (эталон: 150 passed)
python -m pytest Samsung_V4_STAGE_H3\SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME\tests -q --no-header

# 6) Регрессия H.5 (эталон: 85 passed)
python -m pytest runtime_orchestration\tests -q --no-header

# 7) Подробный отчёт по группам матрицы H.7.1
python -m pytest signal_interpretation\tests -v --no-header
```

Ожидаемые результаты: H.7.1 — 53 passed; H.7.0 — 62 passed; H.6 —
180 passed; H.2 — 159 passed, 1 skipped; H.3 — 150 passed; H.5 —
85 passed. Любое расхождение — blocker приёмки. Результаты СЛЕДУЕТ
получать фактическим прогоном (не переносить результаты предыдущих
запусков — требование ТЗ H.7.1 §17; повторно исполнено коррекцией
H.7.1.1 — счётчики TEST_RESULTS.md §2).

## 2. Linux / macOS (bash)

```bash
cd /path/to/Samsung-V4-CORE

python3 -m venv .venv-h71
. .venv-h71/bin/activate
python -m pip install --upgrade pip pytest

python3 -m pytest signal_interpretation/tests -q --no-header          # 53 passed
python3 -m pytest decision_stream/tests -q --no-header                # 62 passed
python3 -m pytest decision_engine/tests -q --no-header                # 180 passed
python3 -m pytest Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests -q --no-header
                                                                      # 159 passed, 1 skipped
python3 -m pytest Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests -q --no-header
                                                                      # 150 passed
python3 -m pytest runtime_orchestration/tests -q --no-header          # 85 passed
```

Фактические прогоны стадии (детали в TEST_RESULTS.md §1–§3):
Python 3.12.16 + pytest 9.0.2 (основной) и Python 3.13.5 + pytest
9.2.0 (вторичный) — обе платформы полностью зелёные. Python 3.11.6 в
среде исполнителя недоступен (утерян бинарь при перезапуске
окружения; зафиксировано как отклонение окружения, не тестов).
Коррекция H.7.1.1 (2026-12-02): все шесть наборов повторно зелёные
на обеих версиях; матрица H.7.1 — 53 passed.

## 3. Проверка неизменности защищённой базы

```bash
# scripts/h71_baseline_capture.py — внутренний контрольный инструмент
# стадии H.7.1 (входит в рабочие материалы, НЕ входит в ZIP-поставку;
# прецедент h701_baseline_capture.py). Скрипт рекурсивно снимает
# SHA-256 защищённых корней репозитория. Зона снимка — все защищённые
# корни, КРОМЕ собственных артефактов стадии (signal_interpretation/,
# 01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_1/ —
# их появление разрешено ТЗ H.7.1 §16 и фиксируется в
# SHA256_MANIFEST.txt).
python scripts/h71_baseline_capture.py before baseline_before.sha256
python scripts/h71_baseline_capture.py after  baseline_after.sha256
# сравнение: все файлы before присутствуют в after с теми же SHA-256;
# расхождение — blocker (изменение защищённой базы)
```

Фактический результат стадии: 292 файла «до» = 292 файла «после», 0
изменённых, 0 удалённых, 0 новых в зоне снимка
(PREVIOUS_STAGES_IMMUTABILITY_REPORT.md §1).

## 4. Контрольные точки

* SHA-гейт conftest H.7.1 срабатывает ДО старта тестов при изменённом
  `strategy_definitions/model.py` (RuntimeError с хешами).
* Тесты группы F (AST) читают исходники пакетных модулей — запуск из
  другого каталога не влияет (пути вычисляются от `__file__`).
* Тесты H.7.1 не требуют сети, файлов вне репозитория или переменных
  окружения; системное время не используется (B-5/F-3).
* Порядок групп в verbose-отчёте — алфавитный по именам файлов
  (test_a_… → test_f_…); нумерация тестов (A-1…F-8) — в
  docstring'ах.
