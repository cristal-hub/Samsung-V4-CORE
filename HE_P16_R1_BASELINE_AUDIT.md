# HE-P16 R1 — BASELINE AUDIT (Phase A)

**Задание:** HE-P16_R1 — Regression Gate Hardening + F2/F3 Design Closure.
**Дата:** 2026-12-15. Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY. Git-операции записи не выполнялись.
**Метод:** фактическая проверка, без доверия предыдущим отчётам; каждый вывод ниже подтверждён командой воспроизведения.

---

## 1. Состояние Git

| Параметр | Значение | Проверка |
|---|---|---|
| Локальный HEAD | `644e58c9753b98855bd98285e73cdd8d92a25267` (`Normalize HE-P12 inventory paths across platforms`) | `git rev-parse HEAD` |
| Ветка | `main` | `git branch --show-current` |
| origin/main (после `git fetch`) | **`d3bc2625d09f74faa09a7e7b993b3619ce3798f8`** | `git ls-remote origin main` |
| Соотношение | `644e58c` → `9e326b4` (поставка Main GLM) → `d3bc262` (добавление обзора GLM-3): прямая линейная история | `git log 644e58c..origin/main --oneline` |
| Дельта `644e58c..d3bc262` | **ровно 10 файлов, 2641 вставка, 0 удалений**: `scripts/run_regression.py` (911), `scripts/tests/test_run_regression.py` (424), 8 документов поставки HE-P16 (включая `HE_P16_F2_F3_INDEPENDENT_RED_TEAM_REVIEW.md`, 330 строк, добавленный GLM-3) | `git diff --stat 644e58c origin/main` |

**Вывод:** ожидаемая базовая точка задания (`644e58c`) существует в истории и является предком фактического `origin/main` (`d3bc262`). Обе упомянутые в задании поставки (`9e326b4`, `d3bc262`) — прямые потомки базы.

## 2. Рабочее дерево

| Категория | Количество | Природа |
|---|---|---|
| Файлов «изменено» (git status) | 1188 | **Только смена mode bits (100644→100755), 0 вставок / 0 удалений** (`git diff --stat` итог: `1188 files changed, 0 insertions(+), 0 deletions(-)`). Артефакт файловой системы песочницы предыдущей сессии; содержимое побайтно не изменялось. На Windows целевой среды mode bits нерелевантны. |
| Неотслеживаемых (untracked) | 8 | 7 документов поставки HE-P16 + `scripts/` (runner + self-тесты) |
| Удалённых | 0 | — |
| Конфликтных | 0 | — |

**Действие R1:** ни один из 1188 файлов не перезаписывался, не восстанавливался и не удалялся (запрет §1.5 задания). Содержимое рабочего дерева для файлов поставки сверено с origin/main побайтно.

## 3. Побайтная сверка рабочее дерево ↔ origin/main (d3bc262)

| Файл | Результат |
|---|---|
| `HE_P16_T0_REGRESSION_RUNNER_REPORT.md` | MATCH (SHA-256 равен) |
| `HE_P16_STAGE_F2_PREFLIGHT_AND_DECISION_DOSSIER.md` | MATCH |
| `HE_P16_STAGE_F3_PARITY_ARCHITECTURE_DRAFT.md` | MATCH |
| `HE_P16_NEXT_STAGE_ROADMAP_UPDATE.md` | MATCH |
| `HE_P16_WORK_PACKAGE_SELF_AUDIT.md` | MATCH |
| `HE_P16_WORK_PACKAGE_SHA256_MANIFEST.txt` | MATCH |
| `HE_P16_WORK_PACKAGE_REGRESSION_LOG.txt` | MATCH |
| `scripts/run_regression.py` | MATCH |
| `scripts/tests/test_run_regression.py` | MATCH |
| `HE_P16_F2_F3_INDEPENDENT_RED_TEAM_REVIEW.md` | извлечён из origin/main в рабочее дерево verbatim (SHA совпадает с git-объектом; файл был в дереве владельца, но отсутствовал локально) |

**Вывод:** локальное рабочее дерево на старте R1 = последняя поставка (d3bc262) по содержимому. Работа R1 выполняется поверх фактического состояния поставки.

## 4. Защищённые файлы — SHA-256 baseline

Baseline принятой поставки (28 файлов, `work/protected_baseline.json`, HEAD 644e58c): 6 файлов H.3 strategy_runtime, 2 decision_engine, 11 exit_contracts, 2 exit_glue, 4 historical_engine (carrier_integration / event_certification / event_driver / virtual_integration), 1 virtual_execution/composition.py, 1 VPM-пакет (virtual_position).

**Пересчёт на старте R1: 28/28 OK, 0 mismatch, 0 missing** (скрипт `scripts/r1_protected_audit.py`, полный листинг — `HE_P16_R1_SHA256_MANIFEST.txt` §A).

**Пересчёт после hardening (конец R1): 28/28 OK** — Phase J.

## 5. Состояние файлов T-0 и документов F2/F3 (аудит заявлений прошлой поставки)

| Заявление прошлой поставки | Фактическая проверка R1 | Вердикт |
|---|---|---|
| Runner 911 строк, self-тест 424 строки, 21 тест | подтверждено чтением файлов; `python3 -m pytest scripts/tests/test_run_regression.py` → 21 passed | подтверждено |
| 22/22 regression PASS, 3825+36, exit 0 | воспроизведено R1 pre-hardening прогоном до изменений: идентичные счётчики бит-в-бит по всем 22 наборам | подтверждено |
| candidate 9 failed / 549 passed / 35 skipped | воспроизведено standalone прогоном `cd candidate && python3 -m pytest -q -p no:cacheprovider tests` (exit 1) | подтверждено |
| Защищённые SHA 28/28 | пересчитано | подтверждено |
| «Ctrl+C семантика доказана тестами» | red team D-T0-1 верен: все 21 self-теста используют инъекцию exec_fn; реальный subprocess-путь не покрыт | **недостаток подтверждён** → закрыто R1 (B1) |
| «Остаточное: ни одного» (roadmap update, Этап 1) | master roadmap §16.1 относит G-19 к T-0 («conftest pin + __stage__ bump in one authorized micro-stage», Resolve by: T-0); `historical_engine/__init__.py:53` — по-прежнему `__stage__ = "HE-1"`; правка запрещена заданием | **заявление неверно** → Phase H исправляет roadmap |
| «25 reason codes» (API map §1.2, досье F2 §1.3) | фактический `CARRIER_INTEGRATION_REASON_CODES` = 36 (пересчитано импортом константы) | D-F1-3 подтверждён (в R1 не исправляется: файл защищён; отражено в досье F2 R1) |
| Досье F2: коммит H.3 = `instance.py:504` | фактически строка коммита `self._state = new_state` — `instance.py:519` (:504 — строка аргумента `new_state_version`) | D-F1-2 подтверждён (уточнено в досье F2 R1) |
| F3 draft §3: «остаточные риски B-4/B-6/B-7/B-8 не реализованы» | **опровергнуто кодом**: Correction 03R реализовала B-4 (`CORRELATION_PARITY_JOURNAL_MISMATCH`, carrier_integration.py:1952-1963), B-7 (`CORRELATION_CERTIFICATE_CARRIER_MISMATCH`, :1744+), B-8 (`CORRELATION_NO_PARITY_COMPARISON`, :1736-1743), witness корреляции B-5/B-6 (:1970-2010). Коды присутствуют в закрытом словаре (:286-290) | **находка R1: draft устарел относительно кода** → учтено в F3 closure |

## 6. Изменения вне ожидаемого пакета

Обнаружено: 0 неожидаемых изменений содержимого. Mode-bits дрейф (§2) задокументирован, не исправлялся. Мусор/неоднозначные артефакты: `scripts/artifacts/` НЕ существует (прошлые прогоны писали JSON вне репозитория); кеш-каталоги отсутствуют на старте.

## 7. Границы изменений R1 (разрешённый scope)

| Действие | Файлы |
|---|---|
| Доработка Runner | `scripts/run_regression.py`, `scripts/tests/test_run_regression.py` |
| Новые документы | 15 файлов `HE_P16_R1_*` в корне (список — §13 задания) |
| Вспомогательные read-only скрипты | `scripts/r1_protected_audit.py` (вне репозитория — в песочнице поставки; в репозиторий не включён, чтобы не расширять дерево сверх пакета) |
| Запрещено и не выполнено | F2/F3 production-код, H.3, VPM, PositionContext production, conftest.py, `__stage__`, стратегическая логика, git-операции |

## 8. Команды воспроизведения

```bash
git rev-parse HEAD; git branch --show-current
git ls-remote origin main
git log 644e58c..origin/main --oneline
git diff --stat 644e58c origin/main                    # 10 файлов, 2641+
git status --porcelain | wc -l                         # 1196 (1188 M + 8 ??)
git diff --stat | tail -1                              # 0 insertions, 0 deletions
python3 -m pytest scripts/tests/test_run_regression.py -q   # 21 passed (до R1)
```
