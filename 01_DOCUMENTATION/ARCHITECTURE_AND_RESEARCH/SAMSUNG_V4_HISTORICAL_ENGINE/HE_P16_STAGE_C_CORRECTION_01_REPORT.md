# HE-P16 — STAGE C — CORRECTION 01 — АКТУАЛИЗАЦИЯ OBSOLETE IMPORT-BOUNDARY ТЕСТА — ОТЧЁТ О ПОСТАВКЕ

Документ: `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/HE_P16_STAGE_C_CORRECTION_01_REPORT.md`

Тип деятельности: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO AUTOMATIC
EXECUTION ACTIVATION. Коммит/push/PR/merge/tag НЕ создавались; поставка —
ZIP, извлекаемый непосредственно в корень репозитория. Окончательное
решение о принятии Stage C — после независимой проверки поставки и
GitHub diff (ТЗ §11).

---

## 1. Идентификация задачи и точный baseline

| Параметр | Значение |
| --- | --- |
| Репозиторий / ветка | `cristal-hub/Samsung-V4-CORE`, `main` |
| Обязательный baseline HEAD | `1c66a5390f9a6ce3c55597af9e6005a04e504cc3` — verified: `git fetch origin` выполнен первым действием; `origin/main == 1c66a5390f9a6ce3c55597af9e6005a04e504cc3`; локальный HEAD выставлен на этот SHA (detached), расхождений НЕТ |
| Предыдущий уровень (Stage C поставка) | `c512967e9c522995ac871f199a92f6fafe56c55b` |
| Tracked файлов на baseline | 1047 |
| `git status --porcelain` до работ | 0 записей (после выставления baseline) |
| Python / pytest / git / ОС | Python 3.12.16, pytest 9.0.2, git 2.47.3, Linux 5.10.134-013.15.kangaroo.al8.x86_64 |
| Дата прогонов (UTC) | 2026-12-13T21:14–21:15Z (полная регрессия); шаги 1–2 ТЗ — непосредственно перед ней |
| Дата выполнения | 2026-12-14 |

Baseline-непрерывность (доказательство, что baseline ратифицирован
владельцем без искажений): 9 файлов Stage C из поставки
`HE_P16_STAGE_C_POSITION_CONTEXT_PROVIDER.zip` (присутствовавшие локально
как untracked на `c512967e`) сверены с `origin/main` ПОБАЙТНО — все 9
SHA-256 совпадают (отчёт Stage C, `providers/__init__.py`,
`providers/position_context_provider.py`, `tests/test_position_context_provider.py`,
`exit_glue/__init__.py`, `exit_glue/position_context_wiring.py`,
`exit_glue/tests/__init__.py`, `exit_glue/tests/conftest.py`,
`exit_glue/tests/test_position_context_wiring.py`). Локальные копии были
удалены, рабочее дерево выставлено ровно на baseline.

## 2. Причина устаревшего теста (регрессионный блокер)

Тест `exit_contracts/tests/test_import_boundaries.py::test_import_surface_no_provider_facades`
был написан на этапе Stage B, когда provider facades ещё не существовали,
и содержал ДВЕ проверки-отсутствия:

```python
assert not os.path.isdir(os.path.join(_PACKAGE_DIR, "providers")), \
    "providers/ запрещён в Stage B (§16.2 row B)"
assert not os.path.isdir(os.path.join(_REPO_ROOT, "exit_glue")), \
    "exit_glue/ запрещён в Stage B"
```

После легитимного добавления Stage C (§16.2 row C: subpackage
`exit_contracts/providers/` + glue-пакет `exit_glue/`, ратифицированы
владельцем на baseline `1c66a539`) эти assertions продолжают запрещать
само наличие ратифицированных компонентов — тест стал регрессионным
блокером.

Воспроизведение на baseline ДО коррекции (факт):

- файл: `1 failed, 30 passed in 0.45s` — падение
  `test_import_surface_no_provider_facades` на строке 268
  (`AssertionError: providers/ запрещён в Stage B (§16.2 row B)`);
- пакет `exit_contracts/tests`: `1 failed, 296 passed` — совпадает с
  независимой регрессией Stage C в поставке владельца
  (`HE_P16_STAGE_C_EVIDENCE/regression_summary.txt`, строка 1).

Это ЕДИНСТВЕННОЕ падение во всём репозитории на baseline; все остальные
пакеты зелёные (см. §6).

## 3. Что именно было изменено

Единственный изменённый существовавший файл:
`exit_contracts/tests/test_import_boundaries.py` (`git diff --stat`:
`384 ++++++++++++++++++++++++- … 374 insertions(+), 10 deletions(-)`).

### 3.1 Удалено (только устаревшие предположения об отсутствии Stage C)

Из `test_import_surface_no_provider_facades` удалены ровно два
assertions-отсутствия (`providers/` и `exit_glue/`). Имя теста сохранено:
его семантика «фасады не поднимаются в корневой namespace Stage B»
осталась точной.

### 3.2 Сохранено без изменений в этом тесте

Проверка `leaked = forbidden_exports & set(dir(package))` (тот же набор
семи имён фасадов) + добавлена усиленная проверка
`leaked_all = forbidden_exports & set(package.__all__)` — корневой
`__all__` проверяется явно, а не только через `dir()`.

### 3.3 Добавлено (проверки архитектурных границ Stage C, не smoke-test)

| Новый тест | Что закрепляет |
| --- | --- |
| `test_stage_c_provider_package_import_boundary` | provider package существует и импортируется допустимым способом: `__all__` уникален и разрешается; фасады Stage D (`HistoricalContextProvider`, `BarWindowSource`, `HistoricalContextResult`) не протаскиваются через Stage C (ТЗ §19); AST-allowlist обоих файлов провайдера |
| `test_stage_c_exit_glue_no_reverse_dependency` | направление единственное `exit_glue -> exit_contracts` (§15.3): (1) ни один Stage B production-модуль не импортирует `exit_glue` / `exit_contracts.providers`; (2) провайдер не импортирует `exit_glue` (иначе цикл glue→provider→glue); (3) glue-файлы соблюдают собственный AST-allowlist |
| `test_stage_c_cross_package_dependency_graph_acyclic` | кросс-пакетный граф Stage B + provider + glue ацикличен (переиспользование `_has_cycles`); слоистые направления: Stage B замкнут, provider не зависит от glue, glue указывает только вниз |
| `test_stage_c_runtime_fresh_import_direction` | рантайм-пруф в ЧИСТОМ интерпретаторе (subprocess): Stage B не загружает glue/providers автоматически; провайдер импортируется только явно; ленивая цепочка `exit_glue` резолвится; корневой namespace не мутирует; обратный порядок загрузки работает (нет циклов) |

### 3.4 AST-allowlist Stage C (allowlist-подход, не blacklist)

Новые константы `_STAGE_C_FILES` (fixed registry из 4 производственных
файлов Stage C) и `_STAGE_C_ALLOWLIST` (root-level allowlist каждого
файла: разрешённые корни, разрешённые относительные цели, разрешённые
цели `exit_contracts.*`, разрешённые импорты `virtual_position.*`).
Ключевые закреплённые ограничения:

- провайдер зависит ТОЛЬКО от stdlib (`__future__`, `abc`, `enum`,
  `dataclasses`, `typing`) и Stage B контракта
  (`exit_contracts.position_context`); `virtual_position` НЕ
  импортируется вовсе (реконсиляция §8.3 — источник данных абстрагирован
  фасадом);
- wiring: stdlib (`__future__`, `dataclasses`, `typing`) + контракт
  (`exit_contracts.position_context`) + provider
  (`exit_contracts.providers.position_context_provider`) + ПАКЕТНЫЙ
  публичный корень `virtual_position` (PositionView/PositionInputError);
  приватные подмодули `virtual_position.*` запрещены (обход public API
  VPM запрещён);
- `exit_glue/__init__.py`: ленивая поверхность (PEP 562) — только
  `typing` (верхний уровень) и `importlib` (внутри `__getattr__`);
- forbidden-корни §15.4 и I-17-токены (broker/network/…) проверяются
  поверх allowlist (defense in depth). Нюанс Stage C: корень, явно
  разрешённый allowlist'ом данного Stage C файла (публичный корень
  `virtual_position` в wiring), нарушением `FORBIDDEN_IMPORT_ROOTS` не
  считается — граница Stage B для Stage B модулей не ослаблена.

### 3.5 Служебный рефакторинг (без изменения поведения)

`_module_imports` вынесен через обобщающий парсер `_collect_imports`
(тот же результат для Stage B модулей); добавлены `import subprocess`,
`import sys` в тестовый файл. Production-код Stage B и Stage C не менялся.

## 4. Какие исходные архитектурные ограничения сохранены

Обязательный список ТЗ §4 «Сохранить обязательно» — фактическое
закрепление:

| Требование ТЗ | Где закреплено (без изменений) |
| --- | --- |
| 1. Неизменность Stage B public API | `test_import_surface_pinned`, `test_version_constants_pinned`, `test_error_hierarchy_stable`, `test_canonical_hash_uses_h2_primitives`, `test_deep_immutability_across_envelopes`, `test_json_serialization_all_envelopes`, `test_deterministic_roundtrip_all_envelopes`, `test_no_hidden_state_and_no_clock` — без изменений |
| 2. Проверка `exit_contracts.__all__` | `test_import_surface_pinned` (уникальность + разрешаемость) — без изменений; + новое явное проверка отсутствия фасадов в `__all__` |
| 3. Исходный Stage B export surface | `test_import_surface_no_stray_package_files` (ровно 8 production-модулей корня; providers/ — subpackage, не корневой модуль) — assertion без изменений; AST-allowlist `__init__` не изменился (корень не может импортировать `.providers` — относительный allowlist) |
| 4. Отсутствие provider facade exports в корне | `test_import_surface_no_provider_facades` — набор из 7 запрещённых имён сохранён; усилен проверкой `__all__` |
| 5. Запреты циклических импортов | `test_dependency_graph_acyclic` — без изменений; + новый кросс-пакетный тест ацикличности и рантайм-пруф обоих порядков загрузки |
| 6. Ограничения import direction | `test_dependency_direction_layered`, `FORBIDDEN_IMPORT_ROOTS` (`exit_glue` остаётся запрещённым для Stage B модулей), `test_ast_no_forbidden_roots`, `test_ast_import_allowlist` — без изменений; + явный тест отсутствия обратных рёбер Stage B→Stage C |
| 7. Запрет обхода public API и доступа к VPM internals | `test_ast_no_execution_paths` (VirtualExecutionEngine/VirtualPositionManager/apply) — без изменений; + для Stage C: провайдеру `virtual_position` запрещён вовсе, wiring разрешён только публичный корень пакета |

`ALLOWED_STDLIB` Stage B (включая CORRECTION 01 A: `types`) — без
изменений. Комментарий-шапка файла дополнен записью об актуализации
(«CORRECTION 01 (Stage C …)») с сохранением всей предыдущей
документации границ.

## 5. Команды тестирования и полные результаты

Примечание по окружению: лаунчер `py` (Windows) в Linux-среде песочницы
недоступен; выполнен точный эквивалент `python3 -m pytest …` (тот же
модуль, те же аргументы). Флаги `-B -p no:cacheprovider` — гигиена
протокола §14.3 (без `__pycache__`/`.pytest_cache`); шаги 1–2 выполнены
ДВАЖДЫ: точной командой ТЗ (без флагов) и в протокольной форме —
результаты идентичны.

### Шаг 1 — исправленный тест (ТЗ §6.1)

```
$ python3 -m pytest exit_contracts/tests/test_import_boundaries.py -q
...................................                                     [100%]
35 passed in 0.68s          exit_code=0
```

(до коррекции на том же baseline: `1 failed, 30 passed`;
после: 35 passed = 30 прежних + 1 исправленный + 4 новых Stage C теста).

Протокольная форма: `python3 -B -m pytest exit_contracts/tests/test_import_boundaries.py -q --no-header -p no:cacheprovider`
→ `35 passed in 0.69s`, exit_code=0.

### Шаг 2 — Stage B + Stage C tests (ТЗ §6.2)

```
$ python3 -m pytest exit_contracts/tests exit_glue/tests -q
........................................................................  [ 88%]
....................................                                     [100%]
324 passed in 1.41s         exit_code=0
```

Объединённая сессия `exit_contracts/tests exit_glue/tests` выполняется
без conftest-коллизий (301 + 23 = 324).

## 6. Full regression summary (ТЗ §6.3)

Полный регрессионный suite — 15 пакетов РАЗДЕЛЬНО (протокол Stage B
§14.3: merged sessions для большинства пакетов падают на conftest
коллизиях — [FACT]; дополнен пакетом Stage C `exit_glue/tests`).
Команда каждого прогона:
`python3 -B -m pytest <target> -q --no-header -p no:cacheprovider`.
Старт 2026-12-13T21:14:28Z, финиш 21:15:40Z.

| # | Пакет | Результат | exit |
| --- | --- | --- | --- |
| 1 | `exit_contracts/tests` | **301 passed** in 1.33s | 0 |
| 2 | `exit_glue/tests` (Stage C wiring) | **23 passed** in 0.47s | 0 |
| 3 | `historical_engine/tests/test_hep15_contract_architecture.py` | 41 passed | 0 |
| 4 | `historical_engine/tests` | 553 passed | 0 |
| 5 | `decision_engine/tests` | 180 passed | 0 |
| 6 | `decision_stream/tests` | 62 passed | 0 |
| 7 | `signal_interpretation/tests` | 53 passed | 0 |
| 8 | `risk_gate/tests` | 93 passed | 0 |
| 9 | `virtual_position/tests` | 207 passed | 0 |
| 10 | `virtual_execution/tests` | 312 passed | 0 |
| 11 | `audit_ledger/tests` | 145 passed | 0 |
| 12 | `execution_audit_glue/tests` | 54 passed, 3 warnings | 0 |
| 13 | `runtime_orchestration/tests` | 85 passed | 0 |
| 14 | `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests` | 159 passed, 1 skipped | 0 |
| 15 | `Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests` | 150 passed | 0 |

**Итого: 2418 passed + 1 skipped, 0 failed, 0 errors.** Дельта к
поставке Stage C: пакет 1 вырос 296+1failed → 301 (исправленный тест +
4 новых), остальные пакеты — идентичные счётчики.

Обязательные проверки ТЗ §6 — покрытие:

- Stage B contract tests — пакет 1 (301);
- Stage C provider tests — `exit_contracts/tests/test_position_context_provider.py` (в пакете 1);
- Stage C wiring tests — пакет 2;
- import-boundary tests — `test_import_boundaries.py` (35, вкл. 4 новых);
- fail-closed behavior — `test_exit_result_adapter.py` (A1–A6);
- immutable context behavior — deep-immutability/JSON/round-trip тесты;
- anchor identity matching, FLAT/OPEN/MISSING/INVALID distinctions — `test_position_context_provider.py`, `test_position_context_wiring.py`;
- отсутствие доступа к приватным VPM internals — AST-тесты Stage B + новые Stage C allowlist-проверки (`virtual_position.*` только публичный корень);
- отсутствие циклических импортов — `test_dependency_graph_acyclic` + новый кросс-пакетный + рантайм-тест обоих порядков загрузки.

Других ошибок не обнаружено; никаких исправлений вне allowlist не
выполнялось.

## 7. SHA-256 scope verification (ТЗ §7)

Метод: baseline = SHA-256 содержимого git-blob'ов ВСЕХ tracked файлов
HEAD (`git ls-tree -r -z` + `git cat-file blob`, 1047 файлов); post =
SHA-256 рабочих файлов всех tracked файлов после коррекции
(`git ls-files -z`, 1047). Никаких произвольных исключений; временные
артефакты (`__pycache__/`, `*.pyc`, `.pytest_cache/`) не являются
tracked файлами и в манифесты не попадают; прогоны без мусора
(`-B`, `-p no:cacheprovider`).

Манифесты (вне рабочего дерева, `work/stagec1_artifacts/`):

| Файл | SHA-256 манифеста |
| --- | --- |
| `baseline_head_sha256.txt` (1047 записей) | `9eac2c20121e30af1dd1a6a41091114e69f6ee358ade8531a24afa9c1f7570e9` |
| `post_worktree_sha256.txt` (1047 записей) | `4d83b297166fb1b631ac85ec0dc4401494c75726e37d919afcfcbc0874d6361d` |
| `scope_comparison.txt` | `d71f43754e241a7037f69be0cff83165fe1a6167e9ee9c90755f20d09ad3ea71` |

Результат сравнения:

```
baseline_head=1c66a5390f9a6ce3c55597af9e6005a04e504cc3
baseline_tracked_files=1047
post_tracked_files=1047
post_missing_working_tree_files=0
added_tracked_files=0
removed_tracked_files=0
modified_tracked_files=1
MODIFIED  exit_contracts/tests/test_import_boundaries.py
  baseline=b794f5d709de18d1ae871b9015f6c24988dab6c79408fcdb3d268ce0fa734044
  post    =c268c9799cf7446cb730da466dc3b036d1ca6eb64a7834643cb143e03150b2cb
byte_identical_files=1046
git_diff_check_exit=0
```

- Сколько tracked файлов было на baseline: **1047**.
- Сколько файлов проверено после коррекции: **1047** (100% покрыто).
- SHA совпадает у всех файлов, кроме разрешённого теста: **1046
  byte-identical**.
- Единственный изменённый существовавший файл:
  `exit_contracts/tests/test_import_boundaries.py`
  (`b794f5d7…` → `c268c979…`; SHA `b794f5d7…` совпадает с post-SHA этого
  файла в поставке Stage B CORRECTION 01 — файл вошёл в baseline
  `1c66a539` без искажений).
- `git diff --check`: **exit 0** (конфликтных маркеров/проблем
  whitespace нет).
- Post-work source snapshot SHA (SHA-256 канонического post-манифеста
  всех tracked файлов): **`4d83b297166fb1b631ac85ec0dc4401494c75726e37d919afcfcbc0874d6361d`**.

Единственный НОВЫЙ файл (untracked на момент отчёта, добавляется
владельцем из поставки): данный отчёт
`01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/HE_P16_STAGE_C_CORRECTION_01_REPORT.md`.
Его SHA-256 фиксируется в логе сборки поставки
(`zip_build_verification.log` в составе evidence) — собственный хеш
невозможно включить в текст самого отчёта.

Отсутствуют неожиданные additions/modifications/deletions: подтверждено
(0/1/0 по tracked файлам; `git status --porcelain` после коррекции
содержит ровно две записи: ` M` тест + `??` отчёт).

## 8. Список всех изменённых и добавленных файлов

| Файл | Статус | SHA-256 |
| --- | --- | --- |
| `exit_contracts/tests/test_import_boundaries.py` | MODIFIED (единственное изменение, в allowlist) | baseline `b794f5d709de18d1ae871b9015f6c24988dab6c79408fcdb3d268ce0fa734044` → post `c268c9799cf7446cb730da466dc3b036d1ca6eb64a7834643cb143e03150b2cb` |
| `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/HE_P16_STAGE_C_CORRECTION_01_REPORT.md` | NEW (единственный новый файл) | см. `zip_build_verification.log` поставки |

Больше никаких изменений нет (проверено полным SHA-256 сравнением,
§7). Защищённые Stage B/Stage C файлы — byte-identical.

## 9. Ограничения и оставшиеся проблемы

**Stage C production wiring остаётся standalone/testable component.
Production composition call site не интегрирован. Эта correction не
решает и не маскирует отсутствие production call-site integration.**

1. Лаунчер `py` недоступен в Linux-среде — использован точный эквивалент
   `python3 -m pytest` (модуль и аргументы идентичны; результаты
   воспроизводимы на Windows-среде владельца командами ТЗ дословно).
2. Рантайм-тест `test_stage_c_runtime_fresh_import_direction` запускает
   чистый subprocess с таймаутом 180 c; на текущей среде выполняется
   за ~1–2 c. Требует наличия корня репозитория и
   `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED` на sys.path (выполняется
   из baseline-дерева).
3. AST-allowlist Stage C закреплён на уровне корней импортов; при
   ратификации Stage D (HistoricalContext provider) тесты
   `test_stage_c_*` потребуют отдельной ратифицированной актуализации
   (вне этой поставки; Stage D не создавался — ТЗ §10).
4. Не проверялось и не объявлялось: принятие Stage C (решение владельца
   после независимой проверки поставки и GitHub diff); production
   call-site integration wiring (см. выделенное выше); Stage D/E.
5. Других ошибок/регрессий на baseline не обнаружено; блокеров,
   требующих расширения allowlist, нет — ТЗ §11 (STOP) не применялось.

## 10. Итоговый статус поставки

| Проверка | Статус |
| --- | --- |
| Baseline gate (fetch, HEAD == `1c66a539…`, чистое дерево) | PASS |
| Изменения строго в allowlist (1 тест + 1 отчёт) | PASS |
| Шаг 1: исправленный файл теста | PASS (35 passed, exit 0) |
| Шаг 2: `exit_contracts/tests exit_glue/tests` | PASS (324 passed, exit 0) |
| Полная регрессия (15 пакетов раздельно) | PASS (2418 passed + 1 skipped, 0 failed) |
| SHA-256 scope (1047 файлов; 1 modified / 1 new / 0 unexpected) | PASS |
| `git diff --check` | PASS (exit 0) |
| Коммит/push/PR/merge | НЕ создавались (по ТЗ §10) |

Статус коррекции: **READY FOR INDEPENDENT REVIEW** (не «accepted» —
финальное решение за владельцем, ТЗ §11).
