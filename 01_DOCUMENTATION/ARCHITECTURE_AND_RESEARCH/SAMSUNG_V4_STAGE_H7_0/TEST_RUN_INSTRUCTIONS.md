# SAMSUNG V4 — STAGE H.7.0 / H.7.0.1
# TEST RUN INSTRUCTIONS — ПОШАГОВЫЕ КОМАНДЫ ЗАПУСКА

**Дата:** 2026-12-02 (стадия H.7.0; обновлено H.7.0.1 — целевые
коррекции изоляции replay-источника и группа тестов H).
**Предусловие:** репозиторий `Samsung-V4-CORE`, ветка `main`, дерево с
распакованной поставкой H.7.0.1 (каталог `decision_stream/` в корне и
`01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_0/`).
Все команды выполняются ИЗ КОРНЯ репозитория. SHA-гейт conftest H.7.0
запрещает запуск на изменённом H.2 (якорь
`41da257508c9867862f36947e54f93f9d095202a768cd3250cb3222020871090`
для `strategy_definitions/model.py` — прецедент conftest
H.3/H.5/H.6).

## 1. Windows PowerShell

```powershell
# Перейти в корень репозитория
cd C:\path\to\Samsung-V4-CORE

# (рекомендуется) чистое виртуальное окружение
python -m venv .venv-h7
.\.venv-h7\Scripts\Activate.ps1
python -m pip install --upgrade pip pytest

# 1) Матрица H.7.0.1 (62 теста: группы A-11, B-8, C-8, D-6, E-10, F-4, G-8, H-7)
python -m pytest decision_stream\tests -q --no-header

# 2) Регрессия H.6 (эталон: 180 passed)
python -m pytest decision_engine\tests -q --no-header

# 3) Регрессия H.2 (эталон: 159 passed, 1 skipped)
python -m pytest Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED\tests -q --no-header

# 4) Регрессия H.3 (эталон: 150 passed)
python -m pytest Samsung_V4_STAGE_H3\SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME\tests -q --no-header

# 5) Регрессия H.5 (эталон: 85 passed)
python -m pytest runtime_orchestration\tests -q --no-header

# 6) Подробный отчёт по группам матрицы H.7.0.1
python -m pytest decision_stream\tests -v --no-header
```

Ожидаемые результаты: H.7.0.1 — 62 passed; H.6 — 180 passed; H.2 —
159 passed, 1 skipped; H.3 — 150 passed; H.5 — 85 passed. Любое
расхождение — blocker приёмки. Результаты СЛЕДУЕТ получать фактическим
прогоном (не переносить результаты предыдущих запусков — требование
ТЗ H.7.0.1 §5).

## 2. Linux / macOS (bash)

```bash
cd /path/to/Samsung-V4-CORE

python3 -m venv .venv-h7
. .venv-h7/bin/activate
python -m pip install --upgrade pip pytest

python -m pytest decision_stream/tests -q --no-header          # 62 passed
python -m pytest decision_engine/tests -q --no-header          # 180 passed
python -m pytest Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests -q --no-header
                                                               # 159 passed, 1 skipped
python -m pytest Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests -q --no-header
                                                               # 150 passed
python -m pytest runtime_orchestration/tests -q --no-header    # 85 passed
```

## 3. Проверка неизменности защищённой базы

```bash
# scripts/h70_baseline_capture.py — внутренний контрольный инструмент
# стадии H.7.0 (входит в рабочие материалы, НЕ входит в ZIP-поставку;
# см. CHANGE_REPORT.md п. 4). Для H.7.0.1 используется прецедент
# h701_baseline_capture.py (та же зона снимка; каталог документов
# SAMSUNG_V4_STAGE_H7_0 в защищаемую зону не входит — его изменения
# разрешены ТЗ H.7.0.1 и фиксируются в SHA256_MANIFEST.txt). Скрипт
# рекурсивно снимает SHA-256 защищённых корней репозитория.
python scripts/h70_baseline_capture.py before baseline_before.sha256
python scripts/h70_baseline_capture.py after  baseline_after.sha256
# сравнение: все файлы before присутствуют в after с теми же SHA-256;
# новые файлы допустимы ТОЛЬКО в decision_stream/ и
# 01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_0/
```

## 4. Контрольные точки

* SHA-гейт conftest H.7.0 срабатывает ДО старта тестов при изменённом
  `strategy_definitions/model.py` (RuntimeError с хешами).
* Тесты групп G (AST) читают источники пакетных модулей — запуск из
  другого каталога не влияет (пути вычисляются от `__file__`).
* Тесты H.7.0 не требуют сети, файлов вне репозитория или переменных
  окружения; системное время не используется (F-4/G-2).
