# SAMSUNG V4 — STAGE H.6.1.3
# TEST_RUN_INSTRUCTIONS — ПОШАГОВЫЕ КОМАНДЫ ЗАПУСКА

**Дата:** 2026-12-02 (ревизия H.6.1.3; коммит коррекции H.6.1.2
опубликован 2026-12-01).
**Предусловие:** репозиторий `Samsung-V4-CORE`, ветка `main`, HEAD
`38808aa2af78d8d3759de290262058843f0d3492` (или дерево с распакованным
ZIP-поставкой H.6.1.3 поверх этого HEAD; для проверок принятой базы
H.6.1.2 — HEAD `e359b5501447b8b298f5ca3e5ce2028003736c23` без
распаковки коррекции; для H.6.1.1 — HEAD
`827c001fa824b3c0a8e8b0fb4a6a6a48c1d053c5`; для H.6.1 — HEAD
`aa76576adb1c8e77fb1617cfdfc9c45ec9d48142`). Все команды выполняются
ИЗ КОРНЯ репозитория. SHA-гейт conftest H.6 запрещает запуск на
изменённом H.2 (якорь `41da2575…0871090` для
`strategy_definitions/model.py`).

## 1. Windows PowerShell

```powershell
# Перейти в корень репозитория
cd C:\path\to\Samsung-V4-CORE

# (рекомендуется) чистое виртуальное окружение
python -m venv .venv-h6
.\.venv-h6\Scripts\Activate.ps1
python -m pip install --upgrade pip pytest

# 1) Acceptance-матрица H.6 (146 исходных сценариев + контроль полноты
#    + 6 регрессионных H.6.1.1 + 21 регрессионный H.6.1.2
#    + 6 регрессионных H.6.1.3 = 180)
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

Ожидаемые результаты: H.6 — 180 passed (146 исходных сценариев —
без изменений, состав групп A-25…L-8; контроль полноты матрицы;
6 регрессионных тестов test_h611_corrections.py — ожидание одного
исправлено по Q-7 в H.6.1.2; 21 регрессионный тест
test_h612_corrections.py; 6 новых регрессионных тестов
test_h613_corrections.py); H.2 — 159 passed, 1 skipped; H.3 —
150 passed; H.5 — 85 passed. Любое расхождение — blocker приёмки.

Отдельный прогон регрессионных тестов коррекций:

```powershell
python -m pytest decision_engine\tests\test_h611_corrections.py -v --no-header
# ожидается 6 passed:
#   test_q7_exit_indeterminate_overrides_entry_candidate
#   test_q7_control_entry_candidate_without_exit_logic
#   test_q7_exit_indeterminate_overrides_entry_rejected   # ожидание NO_DECISION/EXIT_INDETERMINATE (исправлено в H.6.1.2)
#   test_state_error_store_prev_not_masked
#   test_state_error_blocks_until_external_reset
#   test_eval_error_control_decision_error_continues

python -m pytest decision_engine\tests\test_h612_corrections.py -v --no-header
# ожидается 21 passed (5 — Блокер №1 Q-7; 8 — Блокер №2 Exit Trace;
# 8 — Блокер №3 DecisionStateError на всех путях):
#   test_t12_q7_entry_passed_exit_indeterminate
#   test_t12_q7_entry_blocked_exit_indeterminate
#   test_t12_q7_control_no_exit_logic_entry_passed
#   test_t12_q7_control_exit_not_fired_entry_blocked
#   test_t12_q7_control_exit_not_fired_entry_passed
#   test_t12_trace_entry_and_exit_present
#   test_t12_trace_multiple_exit_rules_preserved
#   test_t12_trace_indeterminate_reason_in_result
#   test_t12_trace_no_fictitious_entry_records
#   test_t12_trace_order_stable_on_replay
#   test_t12_trace_deeply_immutable
#   test_t12_trace_dedup_no_duplicate_records
#   test_t12_trace_sha256_covers_corrected_trace
#   test_t12_state_error_normal_path_suspends
#   test_t12_state_error_from_evaluation_error_handler
#   test_t12_state_error_from_result_error_handler
#   test_t12_state_error_blocks_following_events
#   test_t12_state_error_other_instance_unaffected
#   test_t12_state_error_reset_restores_processing
#   test_t12_evaluation_error_control_still_decision_error
#   test_t12_state_error_no_journal_record

python -m pytest decision_engine\tests\test_h613_corrections.py -v --no-header
# ожидается 6 passed (коррекция порядка операций H.6.1.3):
#   test_t13_no_error_result_on_state_error_in_evaluation_handler
#   test_t13_no_error_result_on_state_error_in_result_error_handler
#   test_t13_no_error_result_on_state_error_in_generic_handler
#   test_t13_all_handlers_suspend_raise_and_keep_journal
#   test_t13_plain_evaluation_error_still_builds_decision_error
#   test_t13_processing_continues_after_reset
```

## 2. Общие команды pytest (Linux/macOS)

```bash
cd /path/to/Samsung-V4-CORE

# 1) Acceptance-матрица H.6
python -m pytest decision_engine/tests -q --no-header

# Регрессионные тесты коррекций H.6.1.1, H.6.1.2 и H.6.1.3
python -m pytest decision_engine/tests/test_h611_corrections.py -v
python -m pytest decision_engine/tests/test_h612_corrections.py -v
python -m pytest decision_engine/tests/test_h613_corrections.py -v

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
