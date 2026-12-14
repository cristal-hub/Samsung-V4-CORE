# HE-P16 STAGE F1 — CORRECTION 03R — TEST REPORT
## Полный журнал фактических тестовых прогонов

Дата: 2026-12-14. Все результаты — фактические запуски pytest, без
«заявленных» значений. Среда:

| Параметр | Значение |
| --- | --- |
| Python | 3.12.16 (CPython, Clang 23.1.3) — **Python 3.11 в песочнице отсутствует**; 3.11-only синтаксис не используется |
| Рабочая директория | `/home/z/my-project/work/Samsung-V4-CORE` (клон cristal-hub/Samsung-V4-CORE) |
| HEAD | `0ccbfe98859cfc7f4a2941e2ca37f8cb779affff` (не менялся; commit/push запрещены) |
| Методология | per-package прогоны `python3 -m pytest -q <package>/tests` (прецедент регрессионных логов Corrections 01–03; корневой сбор включает копии тестов review-inbox и потому не используется — зафиксировано) |

---

## 1. ИТОГ финального прогона (после последнего изменения кода)

Лог: `HE_P16_STAGE_F1_CORRECTION_03R_REGRESSION_LOG.txt` (финальный).

| Набор | Команда (cwd = корень репо) | Exit | Результат |
| --- | --- | --- | --- |
| **NEW 03R** | `python3 -m pytest -q historical_engine/tests/test_stage_f1_correction03r_trusted_parity.py` | 0 | **31 passed** |
| historical_engine | `python3 -m pytest -q historical_engine/tests` | 0 | 754 passed |
| H.3 strategy_runtime | `… Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests` | 0 | 150 passed |
| H.2 integrated | `… Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests` | 0 | 159 passed, 1 skipped |
| exit_contracts | 0 | 445 passed |
| exit_glue | 0 | 85 passed |
| runtime_orchestration | 0 | 85 passed |
| virtual_execution | 0 | 312 passed |
| virtual_position | 0 | 207 passed |
| decision_engine | 0 | 180 passed |
| decision_stream | 0 | 62 passed |
| signal_interpretation | 0 | 53 passed |
| risk_gate | 0 | 93 passed |
| audit_ledger | **1** | 1 failed, 144 passed |
| execution_audit_glue | 0 | 54 passed |
| verification h7_5_gate2_pre | 0 | 89 passed |
| verification h7_6_r2..r8 (7 наборов) | 0 | 108/9 · 259/11 · 218/5 · 128/7 · 106/2 · 82/1 · 39 passed (skipped) |
| **СУММА** | | | **3843 passed, 36 skipped, 1 failed** |

Примечание к сумме: набор «NEW 03R» (31 тест) входит также в «historical_engine» (754); уникальное число выполненных тестов = 3812 passed. Сумма 3843 — арифметика по таблице наборов.

Причины пропусков: стандартные skip-маркеры защищённых наборов
(36 шт., идентичны прогонам C02/C03 — не связаны с 03R).

### Известные baseline failures (НЕ вызваны 03R)

1. `audit_ledger/tests/test_group_g_boundaries_ast.py::test_G6_package_composition`
   — 1 failed. **Доказательство предсуществования**: на чистом baseline
   (`git stash` всех изменений 03R) тот же тест отказывает тем же
   образом (1 failed, 13 passed). Совпадает с регрессионным логом C03
   («единственный отказ — предсуществующий audit_ledger AST-тест»).
2. `candidate/tests` — collection error `ModuleNotFoundError: No
   module named 'main'` — предсуществующий, идентичен логу C03.

## 2. Промежуточные прогоны (хронология разработки)

| Этап | Что запускалось | Результат |
| --- | --- | --- |
| Baseline до изменений | `historical_engine/tests` | 686 passed (C02-состояние) |
| C03-базис на форензик-копии | полный F1-набор на копии с применённой C03 | 722 passed, 1 failed (артефакт копии без `.git`, см. Implementation Report §1) |
| После первых дельт 03R | 10 F1-файлов | 170 passed |
| После witness-расширения (не-барные) | `historical_engine/tests` | 753 passed (до добавления `test_c03r_non_bar_substitution_refused_by_witness`) |
| Финальный полный прогон | все наборы (таблица выше; включает non-bar witness-тест) | 3843 passed / 36 skipped / 1 baseline failed (historical_engine: 754) |

Примечание: 686 → 754 = +68 тестов (37 перенесённых C03 + 31 новый 03R
− 5 объединённых/заменённых сценариев внутри новых файлов; суммарное
число совпадает с содержимым файлов: 37 + 31 = 68 добавленных кейсов
в двух файлах, плюс параметризация).

## 3. Red-team прогон

Команда: `python3 -I /home/z/my-project/scripts/redteam_03r.py <repo>`
(tempdir-данные, сеть не используется). Exit code: **0**.

| Вердикт | Количество |
| --- | --- |
| DETECTED (атака отказана/обнаружена) | 49 |
| CONTROL_OK (позитивный контроль) | 7 |
| DOCUMENTED (честная граница, исход соответствует документированному) | 1 (RT-26) |
| BYPASS (необъявленный эффект) | **0** |
| Всего | **57** |

Полный по-кейсовый журнал: `…_RED_TEAM_REPORT.md` (генерирован из
фактического JSON-вывода скрипта).

## 4. Защита от ложноположительных результатов (§9.3)

* Ни один тест не отключён и не удалён; набор C01/C02/C03 — зелёный
  без ослабления assertions (изменённые assertion'ы: только счётчик
  закрытого словаря 25→31→36 и адаптация `_capture`-helper'а к новой
  внутренней структуре фабрики — оба документированы на месте).
* Широких `except`, маскирующих ошибки, в новых тестах нет;
  `pytest.raises` всегда с конкретным типом и (как правило) проверкой
  `reason_code`.
* `pytest.skip` для скрытия дефектов не использовался (0 новых skip).
* Реальные объекты вместо mock: все свидетельства B-5 сняты с РЕАЛЬНОГО
  `RuntimeInstance.process_event` через штатный `SequentialEventLoop`
  (фикстуры `stage_f1_fixtures.py`); `SimpleNamespace` применяется
  ТОЛЬКО как атакующий снаряд, не как замена runtime.
* Тесты проверяют фактический отказ + побитовую неизменность состояния
  (`state_sha256`, ленты as_dict/as_jsonable), а не только reason code.
* Тот же payload, что передаёт атакующий, проходит через штатный
  `RuntimeEvent.from_mapping` (валидная геометрия) — тесты не
  «подсовывают» атакующему заведомо невалидные данные.

## 5. Import-boundary и Protected SHA

* `test_stage_f1_import_boundaries.py` — зелёный (allowlist расширен
  ТОЛЬКО на `hashlib`/`json` — наследование C03, детерминированные
  stdlib-примитивы; запрещённые модули недетерминизма/сети не
  добавлялись).
* Protected SHA256: 26/26 PASS до и после (см.
  `…_PROTECTED_SHA_AUDIT.txt`). 0 неожиданных изменений.
