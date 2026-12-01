# SAMSUNG V4 — STAGE H.6.1
# TEST_RUN_INSTRUCTIONS — ПОШАГОВЫЕ КОМАНДЫ ЗАПУСКА

**Дата:** 2026-12-01.
**Предусловие:** репозиторий `Samsung-V4-CORE`, ветка `main`, HEAD
`aa76576adb1c8e77fb1617cfdfc9c45ec9d48142` (или дерево с распакованным
ZIP-поставкой H.6.1 поверх этого HEAD). Все команды выполняются ИЗ КОРНЯ
репозитория. SHA-гейт conftest H.6 запрещает запуск на изменённом H.2
(якорь `41da2575…0871090` для `strategy_definitions/model.py`).

## 1. Windows PowerShell

```powershell
# Перейти в корень репозитория
cd C:\path\to\Samsung-V4-CORE

# (рекомендуется) чистое виртуальное окружение
python -m venv .venv-h6
.\.venv-h6\Scripts\Activate.ps1
python -m pip install --upgrade pip pytest

# 1) Acceptance-матрица H.6 (146 сценариев + контроль полноты = 147)
python -m pytest decision_engine\tests -q --no-header

# 2) Регрессия H.2 (эталон: 159 passed, 1 skipped)
python -m pytest Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED\tests -q --no-header

# 3) Регрессия H.3 (эталон: 150 passed)
python -m pytest Samsung_V4_STAGE_H3\SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME\tests -q --no-header

# 4) Регрессия H.5 (эталон: 85 passed)
python -m pytest runtime_orchestration\tests -q --no-header

# 5) Подробный отчёт по группам матрицы H.6
python -m pytest decision_engine\tests -v --no-header -m infrastructure
```

Ожидаемые результаты: H.6 — 147 passed; H.2 — 159 passed, 1 skipped;
H.3 — 150 passed; H.5 — 85 passed. Любое расхождение — blocker приёмки.

## 2. Общие команды pytest (Linux/macOS)

```bash
cd /path/to/Samsung-V4-CORE

# Полная acceptance-матрица H.6
python -m pytest decision_engine/tests -q --no-header

# Отдельные группы матрицы
python -m pytest decision_engine/tests/test_a_condition_evaluator.py -q
python -m pytest decision_engine/tests/test_e_crosses_state.py -q
python -m pytest decision_engine/tests/test_l_end_to_end.py -q

# Регрессии принятых этапов
python -m pytest Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests -q --no-header
python -m pytest Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests -q --no-header
python -m pytest runtime_orchestration/tests -q --no-header

# Всё вместе одной командой
python -m pytest decision_engine/tests \
  Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests \
  Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests \
  runtime_orchestration/tests -q --no-header
```

## 3. Проверка на двух версиях Python

Эталон H.6.1 — Python 3.11.6 и 3.12.16 (фактические результаты обеих
версий — в `TEST_RESULTS_H6.txt`).

```bash
# пример с uv (или любым способом получения 3.11.6)
uv venv --python 3.11.6 .venv311
uv pip install --python .venv311/bin/python pytest
.venv311/bin/python -m pytest decision_engine/tests -q --no-header
python -m pytest decision_engine/tests -q --no-header   # 3.12.16
```

## 4. Маркеры

Все тесты H.6 помечены `infrastructure`
(NOT_A_PROFITABLE_STRATEGY):

```bash
python -m pytest decision_engine/tests -m infrastructure -q
```

## 5. Частые проблемы

1. `RuntimeError: SHA-гейт: strategy_definitions/model.py изменён…` —
   запущено на изменённой базе; верните принятый HEAD/файлы.
2. `ImportError: decision_engine: не найдены принятые пакеты базы…` —
   каталоги `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/` и
   `Samsung_V4_STAGE_H3/` отсутствуют относительно корня; запускайте
   из корня репозитория.
3. `InvalidLifecycleTransition` в L-тестах — экземпляр не в ожидаемом
   статусе жизненного цикла; тесты сами управляют статусами принятым
   API (initialize/activate/reset), ручное вмешательство не требуется.
4. Тест L-06 выполняет регрессии H.2/H.3/H.5 в subprocess — занимает
   дополнительно несколько секунд; это штатное поведение.

## 6. Что запуск НЕ обязан делать

Никакой сети, файлового ввода-вывода из вычислительного ядра H.6,
системного времени и случайности в решениях; никакого изменения
защищённых файлов (контролируется SHA-256 до/после).
