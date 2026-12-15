# HE-P16 R1.1 — REGISTRY DISCOVERY REPORT (Correction 1)

**Замечание аудита R1 №1:** `discover_test_roots()` ориентируется только на `test_*.py`; стандартный pytest также распознаёт `*_test.py`, поэтому каталог, содержащий только `example_test.py`, мог остаться незамеченным.

**Дата:** 2026-12-15. Режим: только исследование + правки разрешённого scope (runner + self-тесты). Production-код не изменён.

---

## 1. Фактическая конфигурация pytest проекта (исследование)

| Вопрос | Факт | Проверка |
|---|---|---|
| Конфигурационные файлы pytest в репозитории | **Отсутствуют** | `pytest.ini`, `pyproject.toml`, `setup.cfg`, `tox.ini` не существуют (ls) |
| Переопределение `python_files` | **Отсутствует** | grep `python_files` / `_test.py` по конфиг-файлам — 0 вхождений |
| Действующие шаблоны | **Дефолты pytest: `test_*.py` И `*_test.py`** | документация pytest python_files (default от 2.x до 9.x) |
| Версия pytest в песочнице | 9.0.2 (Python 3.12.16); целевая среда владельца — Python 3.11 | `python3 -m pytest --version` |
| Эмпирическая проверка 9.0.2 | каталог с `test_example.py` + `example_test.py` + `check_example.py`: собраны первые два, третий — нет | `pytest --collect-only` (фиксация в self-тесте `test_c1_real_pytest_collects_suffix_pattern`) |
| `*_test.py` в реальном дереве | 0 файлов (`git ls-files '*_test.py'`) — расширение шаблона не создаёт ложного drift на текущем дереве | до/после изменений: 24 корня, 0 uncovered |
| Релевантные test roots | 24 каталога, непосредственно содержащие тестовые файлы; все покрыты реестром (23 suite-цели + candidate/tests) | `check_registry_drift` |
| Legacy/исключённые | `candidate` (корневые test_*.py легаси-стека) — поимённое исключение; `reviev-inbox-f1-c03` — поддерево inbox-копий | DRIFT_NAMED_EXCLUSIONS / DRIFT_PRUNED_PREFIXES |

## 2. Реализация

`scripts/run_regression.py`:

* Константа `TEST_FILE_PATTERNS = ("test_*.py", "*_test.py")` с комментарием-обоснованием (дефолт python_files, проект не переопределяет).
* Функция `is_test_filename(name)` — fnmatch по ОБЕИМ маскам (семантики идентичны сопоставлению python_files в pytest; `*` допускает пустую часть — `_test.py` соответствует, как и у pytest).
* `discover_test_roots()`: `has_tests = any(is_test_filename(f) for f in filenames)`; докстринг обновлён.
* Каталог с именем `tests` по-прежнему НЕ включается автоматически — критерий остаётся «непосредственное содержание тестового файла» (тест `test_drift_ignores_irrelevant_directories` сохранён и продолжает проходить).
* Существующая классификация legacy-наборов не изменена: `candidate` — поимённое исключение с той же причиной; inbox-поддерево — то же префиксное исключение.

## 3. Обязательные тесты (задание §3) → реализация

| № | Сценарий | Тест (scripts/tests/test_run_regression.py) | Результат |
|---|---|---|---|
| 1 | Каталог с `test_example.py` | `test_c1_discovery_catalog_with_test_underscore_pattern` | PASS — корень обнаружен |
| 2 | Каталог с `example_test.py` | `test_c1_discovery_catalog_with_suffix_pattern` | PASS — корень обнаружен (ранее — незамеченным) |
| 3 | Каталог с обоими типами | `test_c1_discovery_catalog_with_both_patterns_single_root` | PASS — один корень, без дублей |
| 4 | Нерелевантный Python-файл (`check_example.py`, `helper_module.py`) | `test_c1_discovery_irrelevant_python_not_a_root` | PASS — не является корнем |
| 5 | Legacy-каталог | `test_c1_legacy_catalog_still_excluded_with_both_patterns` | PASS — `candidate` исключён поимённо, попал в excluded_roots с причиной |
| 6 | Новый test root, отсутствующий в registry (только `*_test.py`) | `test_c1_drift_new_root_with_suffix_pattern_detected` + CLI `test_c1_cli_fail_closed_on_suffix_only_new_root` | PASS — REGISTRY DRIFT, fail-closed, ни один набор не запускается (exit 3) |
| 7 | Согласованный registry (оба шаблона внутри покрытых корней) | `test_c1_drift_consistent_registry_no_drift_with_both_patterns` | PASS — drift нет |
| 8 | Переименованный / исчезнувший root | `test_c1_drift_renamed_or_missing_root_detected` | PASS — old → missing_root, new → new_root |

Дополнительно: `test_c1_is_test_filename_matches_both_standard_patterns` (юнит-матрица имён, включая негативные: `check_example.py`, `test.py`, `conftest.py`, `example_test.pyc`, `test_example.py.bak`, пустая строка) и `test_c1_real_pytest_collects_suffix_pattern` (интеграция с РЕАЛЬНЫМ pytest 9.0.2: `*_test.py` собирается дефолтным python_files).

## 4. Реальное дерево

После изменений `check_registry_drift` на фактическом корне: `drift=False`, new=[], missing=[], excluded=[candidate]. Официальные прогоны (см. `HE_P16_R1_1_REGRESSION_LOG.txt`) прошли без drift.

## 5. Критерий

**Выполнен:** ни один релевантный тестовый корень не может незаметно выпасть из Regression Runner из-за используемого стандартного шаблона pytest — discovery распознаёт оба дефолтных шаблона python_files, а любой новый корень (в т.ч. содержащий ТОЛЬКО `*_test.py`) попадает в fail-closed REGISTRY DRIFT.
