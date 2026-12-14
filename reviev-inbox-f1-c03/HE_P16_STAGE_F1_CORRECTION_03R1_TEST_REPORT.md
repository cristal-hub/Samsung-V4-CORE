# HE-P16 STAGE F1 — CORRECTION 03R.1 — TEST REPORT
## Полный журнал фактических прогонов после точечного исправления

Дата: 2026-12-14. Все результаты — фактические запуски pytest.

| Параметр | Значение |
| --- | --- |
| Python | **3.12.16** (CPython, Clang 23.1.3). Python 3.11 в песочнице ОТСУТСТВУЕТ — на 3.11 тесты НЕ запускались; заявление о проверке совместимости с 3.11 НЕ делается |
| Рабочая копия | `/home/z/my-project/work/r1_review` (клон 0ba675fd + применённая 03R + исправление 03R.1) |
| HEAD | `0ba675fd9a1f0a9777db3e45af2a093a9da3de61` (история не менялась) |
| Методология | per-package `python3 -m pytest -q <pkg>/tests` (прецедент логов C01–03R) |
| Запуск | 2026-12-14 (UTC), см. `…_03R1_REGRESSION_LOG.txt` |

---

## 1. Хронология прогонов 03R.1

| Этап | Команда (cwd = review copy) | Exit | Результат |
| --- | --- | --- | --- |
| Baseline 03R (до исправления) | `python3 -m pytest -q historical_engine/tests` | 0 | 754 passed |
| Новый набор 03R.1 | `python3 -m pytest -q historical_engine/tests/test_stage_f1_correction03r1_nonbar_witness.py` | 0 | **12 passed** |
| historical_engine после исправления | `python3 -m pytest -q historical_engine/tests` | 0 | **766 passed** (754 + 12; ни один прежний тест не изменён и не ослаблен) |
| ФИНАЛЬНЫЙ полный per-package | все наборы (таблица ниже) | см. | **3855 суммарно / 3843 уникально passed, 36 skipped, 1 baseline failed** |

## 2. Финальный полный per-package прогон (после последнего изменения кода)

| Набор | Exit | Результат |
| --- | --- | --- |
| correction03r_trusted_parity (отдельным списком) | 0 | 31 passed (входит в historical_engine — двойной счёт в сумме) |
| **historical_engine/tests** | 0 | **766 passed** |
| H.3 strategy_runtime tests | 0 | 150 passed |
| H.2 integrated tests | 0 | 159 passed, 1 skipped |
| exit_contracts tests | 0 | 445 passed |
| exit_glue tests | 0 | 85 passed |
| runtime_orchestration tests | 0 | 85 passed |
| virtual_execution tests | 0 | 312 passed |
| virtual_position tests | 0 | 207 passed |
| decision_engine tests | 0 | 180 passed |
| decision_stream tests | 0 | 62 passed |
| signal_interpretation tests | 0 | 53 passed |
| risk_gate tests | 0 | 93 passed |
| audit_ledger tests | 1 | 1 failed, 144 passed — **baseline** |
| execution_audit_glue tests | 0 | 54 passed |
| verification/h7_5_gate2_pre | 0 | 89 passed |
| verification/h7_6_r2..r8 | 0 | 108/9 · 259/11 · 218/5 · 128/7 · 106/2 · 82/1 · 39 passed/skipped |

Причины skip: штатные skip-маркеры защищённых наборов (36, идентичны
03R-прогону).

## 3. Доказательство baseline-природы двух известных отказов (§6 задания)

Выполнено на ЧИСТОМ дереве `0ba675fd` (все изменения 03R.1 убраны
`git stash`; HEAD подтверждён `0ba675fd…` перед прогоном):

1. `audit_ledger/tests/test_group_g_boundaries_ast.py::test_G6_package_composition`
   → `1 failed, 13 passed` на чистом baseline — идентично прогону с
   03R.1 (`1 failed, 144 passed`). **Не вызван 03R.1.**
2. `candidate/tests` → collection error `ModuleNotFoundError: No module
   named 'main'` на чистом baseline — идентично прогону с 03R.1.
   **Не вызван 03R.1.** Не исправляются (вне scope).

После proof — изменения восстановлены (`git stash pop`), состав
изменений проверен (7 файлов review-набора).

## 4. Import-boundary

`test_stage_f1_import_boundaries.py` зелёный в составе
historical_engine (allowlist без изменений относительно 03R — 03R.1 не
добавляет импортов; новое сравнение — только `dict.get`/`!=`).

## 5. Adversarial-набор B-1…B-8 и multi-segment/restore

* Полный red-team скрипт (57 кейсов 03R + 8 новых 03R.1 = 65):
  exit 0 — **0 BYPASS**; все B-1…B-8 остаются DETECTED.
* Multi-segment/persistence/strict-restore/crash-window (Option A):
  тесты `test_stage_f1_correction03r_trusted_parity.py`
  (multi_segment_restart, head_mutation, restore_fail_closed_matrix) и
  C01/C02-наборы — зелёные; red-team RT-35…RT-42/RT-45 — DETECTED/
  CONTROL_OK.

## 6. Защита от ложноположительных результатов

* Ни один прежний тест не изменён (git diff тест-файлов 03R → 03R.1
  пуст, кроме нового файла).
* Каждая атака RT-01…RT-07 проверяет typed refusal ПО reason code И
  побитовую неизменность состояния (`state_sha256`, ленты
  as_jsonable/as_dict), а не только текст исключения.
* Свидетельства — РЕАЛЬНАЯ обработка: `SequentialEventLoop.run →
  EventDispatcher → RuntimeInstance.process_event`;outcome —
  фактический `DispatchOutcome`; internal-объекты не подменяются.
* RT-06 использует только публичные средства H.3 (`reset()`,
  детерминизм генератора identity) — защищённый H.3 не модифицируется.
