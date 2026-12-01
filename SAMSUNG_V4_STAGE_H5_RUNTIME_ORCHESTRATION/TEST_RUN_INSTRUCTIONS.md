SAMSUNG V4 — STAGE H.5 — TEST RUN INSTRUCTIONS
==============================================

Дата: 2026-12-01.

1. ТРЕБОВАНИЯ
-------------
* Python 3.11.6 И Python 3.12.16 (реализация прогнана на обеих;
  минимум для приёмки — 3.12.16, вторая — 3.11.6; недоступность
  версии фиксируется честно).
* pytest (в песочнице: pytest 9.2.0; совместимые 7+).
* Стандартная раскладка репозитория (корень = рабочая директория git):

    <корень репозитория>/                        # рабочая директория
    ├── runtime_orchestration/                   # поставка H.5 (из ZIP)
    ├── candidate/                               # принятая Stage A
    ├── Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/ # принятая H.2
    ├── Samsung_V4_STAGE_H3/
    │   └── SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/ # принятая H.3
    └── 01_DOCUMENTATION/...                     # принятая документация
                                                 # (нужна тесту 84b)

  Пакет из ZIP распаковать В КОРЕНЬ репозитория так, чтобы
  `runtime_orchestration/` лежал рядом с `candidate/` и базой H.2
  (поиск баз — по предкам, fail-closed; SHA-гейт H.2.1.1 в conftest).
  GitHub не изменять; коммиты не создавать.

2. POWERSHELL — ЗАПУСК H.5 (НОВЫЙ SUITE, 84 СЦЕНАРИЯ)
-----------------------------------------------------
# рабочая директория — КОРЕНЬ репозитория
cd C:\path\to\Samsung-V4-CORE

py -3.12 -m pytest runtime_orchestration/tests/ -v
py -3.11 -m pytest runtime_orchestration/tests/ -v

Ожидаемый результат (обе версии): 85 passed (84 сценария ТЗ §11 +
дополнительный тест 14b детерминизма генератора run id).

Только группа K (T-1/T-2/T-2.1), при необходимости:
py -3.12 -m pytest runtime_orchestration/tests/test_k_ordering_ambiguity.py -v

Только AST-безопасность (группа J):
py -3.12 -m pytest runtime_orchestration/tests/test_j_safety_ast.py -v

Маркер инфраструктурных тестов:
py -3.12 -m pytest runtime_orchestration/tests/ -m infrastructure -v

3. POWERSHELL — РЕГРЕССИЯ H.2 (ЭТАЛОН 159 PASSED + 1 SKIPPED)
------------------------------------------------------------
cd C:\path\to\Samsung-V4-CORE\Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED
py -3.12 -m pytest tests/ -q
py -3.11 -m pytest tests/ -q

Ожидаемый результат (обе версии): 159 passed, 1 skipped.

4. POWERSHELL — РЕГРЕССИЯ H.3 (ЭТАЛОН 150 PASSED)
-------------------------------------------------
cd C:\path\to\Samsung-V4-CORE\Samsung_V4_STAGE_H3\SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME
py -3.12 -m pytest tests/ -q
py -3.11 -m pytest tests/ -q

Ожидаемый результат (обе версии): 150 passed.

5. Linux/macOS (эквивалент)
---------------------------
python3.12 -m pytest runtime_orchestration/tests/ -v
python3.12 -m pytest Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests/ -q
python3.12 -m pytest Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests/ -q
(повторить для python3.11)

6. ПРОВЕРКА НЕИЗМЕННОСТИ БАЗЫ (после прогонов)
----------------------------------------------
cd C:\path\to\Samsung-V4-CORE
git status --porcelain        # ожидание: только '?? runtime_orchestration/'
git diff --stat 7f69fba -- candidate Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED Samsung_V4_STAGE_H3
                              # ожидание: пусто (0 изменений)

7. ЗАМЕТКИ
----------
* Тесты H.5 fail-closed: без принятых баз H.2/H.3 рядом (или без
  правильного SHA-256 strategy_definitions/model.py) запуск
  прерывается UsageError — «тихого» прогона против посторонней копии
  быть не может.
* Сценарий 84(b) читает принятые документы спецификации
  (01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/
  Samsung_V4_H5_MICRO_CORRECTION_T2_1/) — запуск выполняется в
  раскладке репозитория.
* Системное время в тестах не используется; генераторы id —
  детерминированные (программная инъекция).
