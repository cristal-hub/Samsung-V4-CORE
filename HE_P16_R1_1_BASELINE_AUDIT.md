# HE-P16 R1.1 — BASELINE AUDIT (Phase A)

**Задание:** HE-P16 R1.1 — Targeted Correction Package (закрытие пяти замечаний независимого аудита R1).
**Дата:** 2026-12-15. Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY. Git-операции записи не выполнялись.
**Метод:** фактическая проверка, без доверия предыдущим отчётам (включая R1); каждый вывод подтверждён командой воспроизведения.

---

## 1. Состояние Git

| Параметр | Значение | Проверка |
|---|---|---|
| Локальный HEAD | `644e58c9753b98855bd98285e73cdd8d92a25267` (`Normalize HE-P12 inventory paths across platforms`) | `git rev-parse HEAD` |
| Ветка | `main` | `git branch --show-current` |
| Ожидаемая база задания R1.1 | `654796daab5bdfe850568863944b06957d75f703` | задание §0 |
| Факт | `654796daab…` = **текущий `origin/main`** (получен `git ls-remote origin main`); в локальной истории на момент старта отсутствовал | `git cat-file -t 654796da…` → fatal до fetch |
| Выполненный `git fetch origin main` | Обновлены ТОЛЬКО remote-tracking ссылки (`refs/remotes/origin/main` d3bc262→654796d, `FETCH_HEAD`). Локальный `main`, HEAD, рабочее дерево, история — НЕ тронуты. Прецедент: baseline audit R1 §1 (тот же порядок действий) | `git rev-parse HEAD` после fetch = `644e58c9…` (без изменений) |
| Соотношение | `644e58c` → `9e326b4` (поставка HE-P16 T-0) → `d3bc262` (+ обзор GLM-3) → **`654796da` (поставка R1, «Add files via upload»)**: линейная история | `git log 644e58c..origin/main --oneline` |
| Дельта `644e58c..654796da` | 25 файлов, 5937 вставок, 0 удалений: R1-поставка (runner v2 `scripts/run_regression.py` 1658 строк, self-тест 1403 строки, 15 документов `HE_P16_R1_*`, 7 документов HE-P16, обзор GLM-3) | `git diff --stat 644e58c..origin/main` |

**Вывод:** коммит задания R1.1 (`654796da`) — это поставка R1, загруженная владельцем на GitHub. Локальный HEAD остаётся на `644e58c` (запрещено выполнять commit/pull/reset — задание §1), но **фактическое состояние рабочей поставки локально = 654796da по содержимому** (см. §3). Расхождение заголовков задокументировано, не «синхронизировалось».

## 2. Рабочее дерево

| Категория | Количество | Природа |
|---|---|---|
| Файлов «изменено» | 1188 | **Только mode bits (100644→100755), 0 вставок / 0 удалений** (`git diff --stat`: `1188 files changed, 0 insertions(+), 0 deletions(-)`). Артефакт файловой системы песочницы, идентичен зафиксированному в R1 baseline audit §2. Содержимое побайтно не изменялось; на Windows целевой среды mode bits нерелевантны. Не исправлялись (запрет §1). |
| Неотслеживаемых | 24 | 7 документов HE-P16 T-0 + 15 документов R1 + `HE_P16_F2_F3_INDEPENDENT_RED_TEAM_REVIEW.md` + `scripts/` (runner + self-тесты) — все 24 побайтно совпадают с деревом 654796da (§3) |
| Удалённых / конфликтных | 0 | — |
| Каталог `work/` | В корне репозитория отсутствует | Это каталог песочницы поставки (`/home/z/my-project/work/`), ВНЕ дерева репозитория; см. Correction 5 |

## 3. Побайтная сверка рабочее дерево ↔ коммит задания (654796da)

Все 25 файлов дельты `644e58c..origin/main` сравнены по SHA-256: **25/25 MATCH** — локальные файлы побайтно идентичны коммиту задания, включая:

| Файл | Результат |
|---|---|
| `scripts/run_regression.py` | MATCH — SHA-256 `8f8d14f6f2aa63ed5048b564b73a598f93069022e576bb168a6ae1fbcece5a72` |
| `scripts/tests/test_run_regression.py` | MATCH — SHA-256 `926c2a2a28bee17573a3dfc0100f37053fbc4313ab3b387a6d8901c4a9edcd9b` |
| 23 документа `HE_P16_*` | MATCH (полный список — вывод скрипта сверки, §8) |

**Вывод:** стартовое состояние R1.1 = принятая поставка R1 (654796da) по содержимому. Пять замечаний аудита исправляются поверх этой точки, без смешения с состоянием старых коммитов.

## 4. Защищённые файлы — исходный SHA baseline (Correction 5, исходное состояние)

Три эталона зафиксированы ДО изменений (пересчёт — `HE_P16_R1_1_PROTECTED_SHA_RECONCILIATION.md`):

| Эталон | Состав | Результат на старте R1.1 |
|---|---|---|
| A. Принятый аудит F1 (`HE_P16_STAGE_F1_PROTECTED_FILES_AUDIT.txt`, в репозитории) | 26 файлов | **26/26 VERIFIED UNCHANGED** |
| B. Sandbox-baseline `work/protected_baseline.json` (HEAD 644e58c; каталог песочницы, вне репозитория) | 28 файлов | **28/28 VERIFIED UNCHANGED** |
| C. Дерево коммита задания `654796da` (origin/main, загружено владельцем) | 28 защищённых файлов | **28/28 VERIFIED UNCHANGED** |

28 = 26 (эталон A) + `historical_engine/carrier_integration.py` + `historical_engine/event_certification.py` (F1-owned; происхождение — см. Correction 5).

## 5. Состояние Runner (два файла разрешённого scope)

| Файл | Строк | Статус на старте |
|---|---|---|
| `scripts/run_regression.py` | 1658 | идентичен 654796da (SHA `8f8d14f6…`); `SCHEMA_VERSION=2`; 23+1 наборов; floor-модель `ceil(0.75×baseline)` (строки 199-205, 219-471) |
| `scripts/tests/test_run_regression.py` | 1403 | идентичен 654796da (SHA `926c2a2a…`); 82 теста (80 passed + 2 Windows-only skip на Linux, по отчёту R1) |

Подтверждённые дефекты (пять замечаний аудита) локализованы чтением кода:

| # | Замечание | Локализация |
|---|---|---|
| 1 | Discovery только `test_*.py` | `discover_test_roots()`, строка 1385: `f.startswith("test_") and f.endswith(".py")` |
| 2 | `_posix_kill_tree()` ждёт только родителя | строки 814-824: `proc.wait()` после SIGTERM/SIGKILL — завершение родителя не доказывает завершение группы |
| 3 | Drift-only report: ошибка записи только печатается | `_write_drift_only_report()` строки 1537-1547 + `main()` строка 1631: `return EXIT_REGISTRY_DRIFT` независимо от ошибки записи |
| 4 | Floor `ceil(0.75×baseline)` без обоснования | строки 199-205 + `test_registry_floors_match_documented_baseline` (0.75 захардкожен в тесте) |
| 5 | Прозрачность protected baseline | см. Correction 5; `work/protected_baseline.json` — артефакт песочницы, отсутствует в GitHub-дереве |

## 6. Исследование Correction 1 (факты до изменений)

* Конфигурационных файлов pytest в репозитории **нет** (`pytest.ini`, `pyproject.toml`, `setup.cfg`, `tox.ini` отсутствуют; `python_files` нигде не переопределён) → действуют **дефолты pytest**: `python_files = test_*.py *_test.py`.
* Фактическая версия в песочнице: **pytest 9.0.2** (Python 3.12.16; целевая среда владельца — Python 3.11). Оба шаблона поддерживаются всеми актуальными версиями pytest (default `python_files` неизменен от 2.x до 9.x — подтверждено эмпирически на 9.0.2, §8).
* Эмпирическая проверка (каталог с `test_example.py` + `example_test.py` + `check_example.py`): собраны `test_example.py::test_a` и `example_test.py::test_b`; `check_example.py` — НЕ собран. Оба стандартных шаблона активны.
* Реальное дерево: `git ls-files '*_test.py'` → **0 файлов**; discovery с добавленным шаблоном `*_test.py` не даёт новых корней (24 корня, 0 uncovered, drift отсутствует) — расширение шаблона не создаёт ложного drift в текущем дереве.

## 7. Разрешённый scope R1.1 (зафиксировано до изменений)

**Разрешено изменять:**
1. `scripts/run_regression.py`
2. `scripts/tests/test_run_regression.py`
3. Новые тесты исключительно для Regression Runner (в составе `scripts/tests/test_run_regression.py`)
4. Новые документы и отчёты R1.1 в корне репозитория (обязательный список — задание §10)

**Запрещено (и не будет изменено):** H.3 (`Samsung_V4_STAGE_H3/.../strategy_runtime`), VPM (`virtual_position`), F1 carrier integration, PositionContext production logic, реализация F2/F3, `conftest.py`, `__stage__`, стратегические условия/фильтры/пороги/сигнальная семантика, любые защищённые файлы предыдущих стадий (28 файлов §4). Production-код не меняется ради прохождения тестов. Git-операции записи не выполняются. Пользовательские отчёты и evidence-файлы не удаляются.

**План новых файлов R1.1** (все в корне репозитория, без обёрток): `HE_P16_R1_1_BASELINE_AUDIT.md`, `HE_P16_R1_1_CORRECTION_REPORT.md`, `HE_P16_R1_1_REGISTRY_DISCOVERY_REPORT.md`, `HE_P16_R1_1_PROCESS_TREE_REPORT.md`, `HE_P16_R1_1_REPORT_ERROR_REPORT.md`, `HE_P16_R1_1_PASS_FLOOR_POLICY.md`, `HE_P16_R1_1_PROTECTED_SHA_RECONCILIATION.md`, `HE_P16_R1_1_REGRESSION_LOG.txt`, `HE_P16_R1_1_SHA256_MANIFEST.txt`, `HE_P16_R1_1_SELF_AUDIT.md`, `HE_P16_R1_1_FINAL_DELIVERY_REPORT.md`.

**Вспомогательные read-only скрипты** (вне репозитория, по прецеденту R1 §7): `/home/z/my-project/scripts/r1_1_protected_audit.py` (сверка protected SHA), плюс драйверы фикстур внутри self-тестов.

## 8. Команды воспроизведения

```bash
git rev-parse HEAD; git branch --show-current          # 644e58c9…, main
git ls-remote origin main                              # 654796da… (база задания)
git fetch origin main                                  # только remote-tracking refs
git log 644e58c..origin/main --oneline                 # 654796d / d3bc262 / 9e326b4
git diff --stat 644e58c..origin/main                   # 25 файлов, 5937+
git status --porcelain | awk '{print $1}' | sort | uniq -c   # 1188 M (mode bits), 24 ??
git diff --stat | tail -1                              # 0 insertions(+), 0 deletions(-)
for f in $(git diff --name-only 644e58c..origin/main); do \
  [ "$(sha256sum "$f"|cut -d' ' -f1)" = "$(git show origin/main:$f|sha256sum|cut -d' ' -f1)" ] \
  && echo "MATCH $f" || echo "DIFFER $f"; done         # 25/25 MATCH
python3 /home/z/my-project/scripts/r1_1_protected_audit.py   # 26/26 + 28/28 + 28/28 (§4)
python3 -m pytest --version                            # pytest 9.0.2
git ls-files '*_test.py'                               # (пусто)
```
