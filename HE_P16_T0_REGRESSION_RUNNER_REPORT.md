# HE-P16 — T-0 REGRESSION RUNNER REPORT
# Реализация единого воспроизводимого регрессионного запускателя

**Исходный HEAD:** `644e58c9753b98855bd98285e73cdd8d92a25267` (совпал с ожидаемым; ветка `main` == `origin/main`; рабочее дерево чистое на старте).
**Конечный HEAD:** тот же (`644e58c9…`) — Git-операции commit/push/PR/merge/reset не выполнялись (запрещены заданием); новые файлы добавлены как untracked.
**Задание:** Часть 2 (T-0). Статус: **РЕАЛИЗОВАНО И ВЕРИФИЦИРОВАНО** (verdict PASS; см. `HE_P16_WORK_PACKAGE_SELF_AUDIT.md`).

---

## 1. Исследование фактического списка regression-наборов (§2.1 задания)

Список собран из фактического дерева репозитория (полный инвентаризатор: все каталоги `tests/`, все корневые `test_*.py`, conftest-файлы) и сверён с принятыми per-package протоколами (`HE_P16_STAGE_F1_REGRESSION_LOG.txt`, `reviev-inbox-f1-c03/HE_P16_STAGE_F1_CORRECTION_03R1_REGRESSION_LOG.txt`). Устаревшие списки не копировались: в корень интегрирована Correction 03R1 (проверено маркерами `restore_trusted_parity`/`PARITY_TRUST_TOKEN` в `historical_engine/carrier_integration.py`, 2069 строк), поэтому актуальный объём `historical_engine/tests` — 766 тестов (не 640 из лога F1).

### 1.1. Production regression — 22 набора (входят в основной запуск runner'а)

| # | suite_id | Точная команда (cwd = корень) | Назначение | Статус |
|---|---|---|---|---|
| 1 | h3_strategy_runtime | `<py> -m pytest -q -p no:cacheprovider Samsung_V4_STAGE_H3/SAMSUNG_V4_STAGE_H3_STRATEGY_RUNTIME/tests` | H.3 strategy_runtime (RuntimeInstance/State/identity/blocks, strict restore OD-10) | CORE |
| 2 | h2_integrated_verified | `… Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests` | H.2 contract layer (определения/профили/паспорта/validators) | CORE |
| 3 | exit_contracts | `… exit_contracts/tests` | Stage B/C/D/E контракты TC-1..TC-4, TC-3, FR-1 носитель, AST-границы | CORE |
| 4 | exit_glue | `… exit_glue/tests` | Stage C/D provisioning glue, adversarial A-J | CORE |
| 5 | runtime_orchestration | `… runtime_orchestration/tests` | H.5 loop/dispatcher/assembler, ordering, детерминизм | CORE |
| 6 | virtual_execution | `… virtual_execution/tests` | H7.5 engine/composition/journal, EXECUTION_DISABLED | CORE |
| 7 | virtual_position | `… virtual_position/tests` | H7.3.1 VPM (lifecycle/journal/recovery/reset) | CORE |
| 8 | decision_engine | `… decision_engine/tests` | H.6 Decision Engine/InputAdapter | CORE |
| 9 | decision_stream | `… decision_stream/tests` | H7.0 reader, ResetNotice | CORE |
| 10 | signal_interpretation | `… signal_interpretation/tests` | H7.1 interpreter | CORE |
| 11 | risk_gate | `… risk_gate/tests` | H7.2.5 gate | CORE |
| 12 | audit_ledger | `… audit_ledger/tests` | H7.4 ledger/journal/reconcile (вкл. test_G6 состава пакета) | CORE |
| 13 | execution_audit_glue | `… execution_audit_glue/tests` | H7.4 glue coordinator | CORE |
| 14 | historical_engine | `… historical_engine/tests` | HE-1..HE-4 + Stage F1 + Corrections (сертификация, контур, restore, корреляция, payload parity, non-BAR witness) | CORE |
| 15 | h7_5_gate2_pre | `… verification/h7_5_gate2_pre/tests` | H7.5 gate2 pre-verification (TOBL) | VERIFICATION |
| 16-22 | h7_6_r2 … h7_6_r8 | `… verification/h7_6_rN` (тесты прямо в каталоге пакета, без `/tests`) | H7.6 durable_persistence rounds 2-8 | VERIFICATION |

Интерпретатор: фактический `sys.executable` (при `py -3.11 scripts/run_regression.py` — Python 3.11). Каждый набор — ОТДЕЛЬНЫЙ pytest-процесс (прецедент F0 §4.6/§18: merged pytest-сессии запрещены протоколом репозитория из-за коллизий conftest).

### 1.2. candidate — LEGACY (отдельная классификация; НЕ зелёный набор)

* Точная команда: `cd candidate && <py> -m pytest -q -p no:cacheprovider tests` (рабочая директория — `candidate/`).
* **Из корня** запуск невозможен: pre-existing collection error `ModuleNotFoundError: No module named 'main'` (candidate/conftest.py:174; legacy-инфраструктура; candidate защищён, не исправлялся).
* Известные environmental отказы: **9 failed** (6× test_screener.py + 3× ADX test_strategy.py — заглушка pandas_ta_classic без реального API) на 549 passed + 35 skipped. Ровно то же состояние, что в F0 §4.6 и F1-логе; подтверждено фактическим прогоном в этом пакете (§5.3).
* Статус в runner'е: зарегистрирован как `candidate_legacy` (role LEGACY), **по умолчанию НЕ входит** в основной regression (SKIP с явной причиной в плане/JSON/сводке — не скрытый пропуск); включается флагом `--include-legacy`, при котором FAIL показывается честно.

### 1.3. Явно исключённые тестовые деревья (с причинами)

| Дерево | Причина исключения из production regression |
|---|---|
| `reviev-inbox-f1-c03/historical_engine/tests`, `reviev-inbox-f1-c03/SAMSUNG_V4_CORE_STAGE_F1_CORRECTION_03_TRUSTED_PARITY/historical_engine/tests` | inbox-копии поставок C03/C03R1, УЖЕ интегрированных в корень; их прогон дублировал бы тесты устаревших версий файлов |
| `candidate/test_*.py` в корне candidate | легаси-файлы того же legacy-стека (часть candidate-набора; broker SDK/telegram/pandas) |
| `durable_persistence/**` | собственных тестов не имеет; покрытие через verification/h7_6_r2..r8 |

---

## 2. Реализация runner'а (§2.2 задания)

**Файлы:** `scripts/run_regression.py` (только stdlib: argparse/json/os/re/subprocess/sys/time/dataclasses/pathlib/typing), `scripts/tests/test_run_regression.py` (self-test; pytest только в тестах).

Соответствие требованиям (по пунктам задания §2.2):

1. Каждый пакет — отдельный pytest-процесс (Popen на набор, никакого общего discovery);
2. интерпретатор — `sys.executable` (фактический Python, которым запущен скрипт);
3. сбор результатов продолжается после отказа пакета;
4. отдельный результат каждого пакета (PASS/FAIL/NOT RUN/SKIP + exit code + счётчики + tails);
5. ненулевой exit code при любом провале: 0 — все PASS; 1 — есть FAIL/NOT RUN; 2 — конфигурация/использование; 130 — Ctrl+C;
6. понятная сводка (console-таблица + итоговая строка);
7. точные команды и рабочие директории (argv-форма — авторитетная; отображаемая форма — Windows-совместимое `subprocess.list2cmdline`);
8. машиночитаемый JSON стабильной схемы (`schema_version=1`, sort_keys; по умолчанию `scripts/artifacts/regression_report.json`, переопределяется `--json-out`);
9. исходный код и тестовые данные не изменяются; пользовательские отчёты не удаляются; сеть/API/брокер/торговые сценарии не используются; автоисправления отсутствуют;
10. явный неизменяемый реестр `REGISTRY` (frozen dataclass);
11. типизированные ошибки (`RegressionConfigError/RegressionUsageError`);
12. корректный quoting (argv-массив без shell — пробелы безопасны; display-форма с Windows-кавычками покрыта self-тестом);
13. защита от запуска не из корня (маркеры корня + точное равенство cwd; EXIT=2 с диагностикой);
14. никаких скрытых пропусков (в базовых аргументах pytest нет `-k/--ignore/--deselect/--maxfail` — само-проверено тестом);
15. диагностика отсутствующего пакета (NOT RUN + `target_not_found: …` с путём);
16. Ctrl+C: дочерний процесс терминируется, текущий и оставшиеся наборы — NOT RUN (interrupted), JSON всё равно пишется, exit 130;
17. FAIL и NOT RUN классифицированы раздельно; NOT RUN никогда не считается PASS.

**Классификация статуса:** ТОЛЬКО по exit code процесса (PASS ⇔ exit 0) — ложный PASS структурно исключён; счётчики pytest парсятся best-effort и не влияют на классификацию.

**Управление кешем (безопасное и предсказуемое):** существующие `.pytest_cache`/`__pycache__` никогда не удаляются и не изменяются (их наличие фиксируется в `environment_notes`); дочерним процессам задаются `PYTHONDONTWRITEBYTECODE=1` и `-p no:cacheprovider`, поэтому прогон не создаёт новых кеш-каталогов. Прецедент: F0-аудит использовал `python3 -B -m pytest` (§18 F0-отчёта).

**Важная находка, обосновывающая политику кеша (доказано в этом пакете):** `audit_ledger/tests/test_group_g_boundaries_ast.py::test_G6_package_composition` проверяет точное множество файлов каталога `audit_ledger/`; появление `audit_ledger/__pycache__` (создаваемого, когда более ранний набор импортировал пакет) ломает листинг. Воспроизведено бит-в-бит: при включённой записи байткода — `1 failed, 144 passed`, дословно как «известный baseline-отказ» в логе Correction 03R1; при `PYTHONDONTWRITEBYTECODE=1` (и в F1-порядке наборов, где audit_ledger шёл раньше импортирующих его наборов) — `145 passed`. Вывод: отказ G6 в логе 03R1 — order-зависимый артефакт окружения, НЕ дефект кода; политика runner'а делает результат независимым от порядка наборов и конфигурации окружения владельца. Тест не изменялся (изменение теста вне границ T-0).

---

## 3. Самопроверка runner'а (§2.3 задания)

`scripts/tests/test_run_regression.py` — 21 тест, все PASS (`21 passed in 0.22s`). Самотесты НЕ запускают реальный regression (инъекция exec_fn + фиктивный корень; требование задания).

Покрытие: формирование списка команд и cwd; Windows-quoting путей с пробелами; корневой guard (не из корня / без маркеров); PASS; FAIL (с счётчиками); SKIP (с причиной); NOT RUN (отсутствующая цель + диагностика); отсутствие ложного PASS при незапущенном пакете; продолжение сбора после отказа; ненулевой exit code; корректный JSON (schema/поля/стабильная сортировка); прерывание (Ctrl+C → NOT RUN, JSON пишется, exit 130); отсутствие побочных изменений в дереве; существующие кеш-каталоги не удаляются/не изменяются; PYTHONDONTWRITEBYTECODE у дочерних процессов; реестр: уникальность id, роли, 22+1, отсутствие скрытых фильтров; соответствие всех путей реестра фактическому дереву.

Режимы просмотра/сухого запуска: `--list` (план + SKIP-причины) и `--dry-run` (те же точные команды argv+display без запуска) — проверены фактически (§5.1).

---

## 4. Запуск regression (§2.5 задания)

### 4.1. dry-run

Показаны все 23 набора реестра: 22 к запуску (argv/display/cwd) + candidate_legacy с явной SKIP-причиной. Факт: `Всего наборов в реестре: 23; выбрано: 22; SKIP: 1`.

### 4.2. Полный production regression (официальный прогон, exit code 0)

Команда: `python3 scripts/run_regression.py --json-out <work>/regression_official.json`. Итог: `selected=22 PASS=22 FAIL=0 NOT RUN=0 SKIP=1 → PASS`, **exit code 0**.

| Набор | Результат | Время |
|---|---|---|
| h3_strategy_runtime | 150 passed | 1.57s |
| h2_integrated_verified | 159 passed, 1 skipped | 0.85s |
| exit_contracts | 445 passed | 1.66s |
| exit_glue | 85 passed | 0.92s |
| runtime_orchestration | 85 passed | 0.93s |
| virtual_execution | 312 passed | 4.69s |
| virtual_position | 207 passed | 2.45s |
| decision_engine | 180 passed | 12.18s |
| decision_stream | 62 passed | 0.89s |
| signal_interpretation | 53 passed | 0.65s |
| risk_gate | 93 passed | 1.02s |
| audit_ledger | **145 passed** (G6 зелёный при политике кеша) | 1.27s |
| execution_audit_glue | 54 passed, 3 warnings | 1.90s |
| historical_engine | 766 passed | 12.66s |
| h7_5_gate2_pre | 89 passed | 5.20s |
| h7_6_r2 | 108 passed, 9 skipped | 0.68s |
| h7_6_r3 | 259 passed, 11 skipped | 0.79s |
| h7_6_r4 | 218 passed, 5 skipped | 2.17s |
| h7_6_r5 | 128 passed, 7 skipped | 1.54s |
| h7_6_r6 | 106 passed, 2 skipped | 2.78s |
| h7_6_r7 | 82 passed, 1 skipped | 3.90s |
| h7_6_r8 | 39 passed | 26.93s |
| **ИТОГО** | **3825 passed + 36 skipped + 0 failed** | 101.6s |

Детерминизм: первый прогон этого пакета дал идентичные счётчики по всем 22 наборам (JSON сохранён). Сравнение с принятыми логами: F1-базлайн был 3699+36; текущий объём 3825+36 = 3699 + 87 (Correction 02) + 39 (Correction 03 trusted parity) + … — точная арифметика по наборам: +126 тестов historical_engine (640→766: 03/03R1/02DA-наборы) и рост остальных наборов = 0; изменение ТОЛЬКО в historical_engine — согласуется с зоной интеграции 03R1.

### 4.3. candidate (отдельно; не маскируется)

`--include-legacy`: `FAIL candidate_legacy — 9 failed, 549 passed, 35 skipped in 6.65s`; сводка `selected=23 PASS=22 FAIL=1 → FAIL`; **exit code 1**. Состояние побитово совпадает с задокументированным (F0 §4.6, F1-лог): все 9 — pandas_ta_classic-заглушка; collection error из корня воспроизведён не создавался (запуск из `candidate/`).

---

## 5. Чего НЕ удалось выполнить / ограничения (честно)

1. **Python 3.11 недоступен в среде исполнения** (есть 3.12.16; лаунчера `py` нет). Прогоны выполнены на 3.12.16 — тот же интерпретатор, что в принятом логе Correction 03R1 (строка «Python: 3.12.16 … на 3.11 НЕ запускалось»). Runner фиксирует интерпретатор в JSON и печатает примечание; на машине владельца команда `py -3.11 scripts/run_regression.py` даст прогон на 3.11.
2. **Windows-специфика не исполнялась** (среда Linux): quoting покрыт self-тестом (Windows-кавычки через list2cmdline), argv-форма не зависит от shell; `verification/h7_6_r2` NTFS-тесты зелёные и в этой среде (прецедент принятых прогонов).
3. candidate с реальными зависимостями `requirements.txt` (брокерские SDK) не ставился — вне границ T-0.
4. Скрытых пропусков нет: runner не содержит фильтров; все 36 skipped — собственные skip'ы наборов (распределение по логу).

---

## 6. Команды владельца (Windows / Python 3.11)

```bat
cd C:\путь\к\Samsung-V4-CORE
py -3.11 scripts\run_regression.py                    :: полный production regression (22 набора)
py -3.11 scripts\run_regression.py --list             :: план
py -3.11 scripts\run_regression.py --dry-run          :: точные команды без запуска
py -3.11 scripts\run_regression.py --include-legacy   :: + candidate (честный FAIL 9/549/35)
py -3.11 scripts\run_regression.py --json-out D:\tmp\report.json
py -3.11 -m pytest scripts\tests\test_run_regression.py   :: самотест runner'а (21)
```

JSON-отчёт по умолчанию: `scripts\artifacts\regression_report.json` (внутренний путь runner'а; создаётся при запуске).

## 7. Границы T-0 (соблюдены)

Создано только: runner, его self-тесты, документация runner'а и отчёты T-0. Production-код, тесты принятых пакетов, conftest.py, `__stage__`-маркеры, метаданные, run-store/comparator/TC-7 — НЕ изменялись и не создавались.
