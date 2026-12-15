# HE-P16 R1.1 — FINAL DELIVERY REPORT

**Пакет:** HE_P16_R1_1 — Targeted Correction Package (закрытие пяти замечаний независимого аудита HE-P16 R1).
**Дата:** 2026-12-15. База: `654796daab5bdfe850568863944b06957d75f703` (поставка R1, загруженная владельцем; локальный HEAD `644e58c9…` — расхождение задокументировано, Git не «синхронизировался»: `HE_P16_R1_1_BASELINE_AUDIT.md` §1).
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY — соблюдён; git-операций записи нет.

---

## ИТОГОВЫЙ СТАТУС

# **PASS — READY FOR INDEPENDENT RED-TEAM REVIEW**

Обоснование: все семь обязательных Gates задания подтверждены фактическими проверками (§Гейты); пять замечаний аудита закрыты с тестовым и документальным доказательством; protected-файлы побайтно неизменны; честные границы (Windows-исполнение, одно звено custody baseline, пре-существующая нестабильность L-06) прямо перечислены и не являются провалом какого-либо Gate. Windows acceptance — ожидаемый следующий шаг владельца (формулировка задания §8), не дефект поставки.

---

## Гейты приёмки (§11 задания)

| Gate | Статус | Доказательство |
|---|---|---|
| 1 — Scope | **PASS** | изменены только `scripts/run_regression.py`, `scripts/tests/test_run_regression.py` + новые документы R1.1; удалений нет; tracked-дифф = 0 вставок/0 удалений (только mode bits); protected 28/28 после изменений; git history нетронута |
| 2 — Registry | **PASS** | оба шаблона `test_*.py`/`*_test.py` учитываются (10 тестов C1 + реальный pytest 9.0.2); legacy не включён самовольно (excluded_roots сохранён); drift обнаруживается fail-closed; self-тесты 114 passed |
| 3 — Process tree | **PASS** | реальное завершение process group доказано на реальных деревьях (7 обязательных сценариев, включая родителя-сироту и SIG_IGN-потомка); /proc-обход: сирот нет; timeout и interrupt проверены (существующий e2e SIGINT-тест сохранён + timeout-путь C2) |
| 4 — Report | **PASS** | drift-only ветка: ошибка записи → REPORT ERROR (exit 4), факт drift сохраняется (консоль + fallback-evidence); приоритет exit-кодов покрыт тестами |
| 5 — Pass floors | **PASS** | пороги обоснованы документом политики (3 класса, данные всех принятых прогонов); полностью skipped suite не получает PASS (тест); значимое выпадение обнаруживается (для STABLE — потеря любого теста); порог воспроизводим тестом соответствия REGISTRY политике |
| 6 — Protected SHA | **PASS** | история baseline восстановлена (26-эталон → F1-owned → 28-свод); 26/26 и 28/28 reconciled на 4 контрольных точках; отсутствующие эталоны НЕ подменены текущими SHA — недостающее звено честно вынесено владельцу (REQUIRES OWNER DECISION) |
| 7 — Regression | **PASS** | полная регрессия выполнена 3 раза: 23/23 PASS exit 0 (официальный), 22/23 (transient FAIL production-эталона L-06 — задокументирован, не скрыт), 23/23 PASS; результаты в `HE_P16_R1_1_REGRESSION_LOG.txt` + JSON; скрытых пропусков нет (SKIP=1 — legacy по умолчанию, состав плана прозрачен) |

## Ответы на 10 обязательных вопросов (§12)

**1. Закрыты ли все пять замечаний?**
Да. (1) discovery обоих стандартных шаблонов pytest — реализовано и доказано; (2) завершение дерева процессов по всей группе с ограниченными фазами и Windows-native Job Object — реализовано; (3) drift-only ветка приведена к единой модели ошибок (REPORT ERROR, exit 4); (4) политика pass floors переоснована (классы STABLE/PLATFORM_VARIABLE/LEGACY, floor = accepted passed); (5) protected baseline полностью сверён по 4 контрольным точкам с честным вынесением единственного процессуального пробела владельцу.

**2. Какими тестами подтверждено каждое исправление?**
C1: 10 тестов (обязательные 8 сценариев + unit-матрица имён + интеграция с реальным pytest + CLI fail-closed). C2: 10 тестов (7 обязательных POSIX на реальных subprocess с внуками/сиротами/SIG_IGN + 3 Windows-only). C3: 8 тестов (6 обязательных + fail-closed штатной ветки + приоритет exit-кодов). C4: 9 тестов (8 обязательных + floor_class в JSON). Плюс тест соответствия REGISTRY политике floors и обновлённые schema-тесты. Итого self-тесты: 119 (114 passed + 5 Windows-only skipped на Linux).

**3. Проверялись ли реальные subprocess?**
Да. Тесты C2 запускают реальные локальные python-процессы: родитель+внук (pid-файлы), родитель-сирота, потомок с SIG_IGN, timeout-путь `default_exec_fn`, /proc-обход на отсутствие сирот; интеграционный тест C1 — реальный pytest. Процессы короткоживущие, без доступа к брокеру/торговым операциям.

**4. Есть ли гарантия отсутствия оставшихся потомков?**
POSIX: да, с честной границей — завершение подтверждается исчезновением ВСЕЙ process group (SIGKILL не перехватывается; единственное исключение — uninterruptible state D, при котором runner не подтверждает очистку и пишет явное предупреждение в evidence). Windows: kernel-гарантия TerminateJobObject реализована, но НЕ исполнена на Windows — абсолютное подтверждение остаётся за owner-верификацией; fallback taskkill честно помечается как не дающий kernel-гарантии для сирот (предупреждение в evidence).

**5. Может ли `*_test.py` остаться незамеченным?**
Нет. Discovery распознаёт оба дефолтных шаблона python_files (проект не переопределяет их — проверено); каталог только с `*_test.py` обнаруживается; непокрытый реестром такой каталог даёт fail-closed REGISTRY DRIFT (exit 3) — доказано тестами и CLI-тестом.

**6. Обоснованы ли pass floors?**
Да. Документ `HE_P16_R1_1_PASS_FLOOR_POLICY.md`: данные пяти принятых прогонов (passed бит-в-бит идентичны у всех 22 production-наборов), анализ риска 75% (до 191 теста незаметной потери для historical_engine), модель трёх классов с обоснованием каждого значения, фиксированная процедура перекалибровки. Слабое место честно указано: floors откалиброваны по Linux-доказательствам; Windows-перекалибровка — чек-лист владельца.

**7. Восстановлена ли история protected baseline?**
Да: 26-эталон (принятый аудит F1, in-repo) → +2 F1-owned файла (provenance: F1 C02 манифест для `event_certification.py`; для `carrier_integration.py` — фиксация с поставки R1, пробел между C02 и R1 задокументирован ещё аудитом GLM-3 как D-F1-3) → 28-свод → 28/28 на всех контрольных точках R1.1. Таблица 28 файлов с полными SHA — в `HE_P16_R1_1_PROTECTED_SHA_RECONCILIATION.md` §3. Недостающее in-repo закрепление 28-состава вынесено владельцу как явное решение (не подменено самовольным «объявлением эталона»).

**8. Что проверено на Windows?**
Ничего не исполнялось на Windows (среда Linux) — это прямо указано во всех документах. Реализовано и подготовлено к owner-верификации: Job Object (ctypes), taskkill-fallback, 5 Windows-only self-тестов, чек-лист W1–W6 ниже.

**9. Что остаётся владельцу?**
(a) Windows-приёмка: чек-лист W1–W6; (b) решение по формализации 28-файлового protected baseline в репозитории (§5 сверки); (c) владельческая проверка стабильности production-эталонного теста L-06 (`decision_engine/tests/test_l_end_to_end.py::test_L06_regression_reference_counts` — transient FAIL в 1 из 3 прогонов; файл защищённой стадии H.6, не изменялся); (d) сверка per-suite passed на Windows с таблицей floors (§5 политики) и перекалибровка по §7 при платформенных дельтах.

**10. Не изменён ли scope предыдущих стадий?**
Нет. Пересчёт SHA-256 28 защищённых файлов до и после всех изменений — 28/28 VERIFIED UNCHANGED; tracked-дифф рабочей копии — только mode bits (0 вставок/0 удалений); H.3, VPM, F1 carrier integration, PositionContext production logic, conftest.py, `__stage__`, стратегическая семантика — не тронуты; F2/F3 не реализовывались.

## Чек-лист Windows-приёмки владельцем (W1–W6)

| # | Действие | Ожидание |
|---|---|---|
| W1 | `py -3.11 scripts/run_regression.py --list` | 24 набора, floors с классами, exit 0 |
| W2 | `py -3.11 scripts/run_regression.py --dry-run` | Точные команды, exit 0 |
| W3 | `py -3.11 scripts/run_regression.py --json-out %TEMP%\r11_report.json` | 23/23 PASS, exit 0; per-suite passed == таблице §5 политики (для STABLE) / ≥114 для scripts_selftest |
| W4 | `py -3.11 -m pytest scripts/tests/test_run_regression.py -q` | 119 passed, 0 skipped, 0 failed (все 5 Windows-only тестов исполнятся) |
| W5 | Прервать W3 по Ctrl+C в PowerShell | exit 130, JSON записан, INTERRUPTED, нет PASS, нет висящих pytest-процессов (Диспетчер задач) |
| W6 | Задать suite с зависшим процессом (например, `--suite-timeout 5` на медленном наборе) | TIMEOUT, дерево завершено (Job Object), остальные наборы выполняются, exit 1 |

## Воспроизведение

* ОС/Python: Linux, Python 3.12.16, pytest 9.0.2 (базовая 3.11 — прецедент принятых прогонов; факт в каждом JSON-отчёте). Windows: не исполнялась (честно).
* Команды: `python3 scripts/run_regression.py --json-out <путь вне репозитория>`; `python3 -m pytest scripts/tests/test_run_regression.py -q`; SHA-аудит: `python3 /home/z/my-project/scripts/r1_1_protected_audit.py` (скрипт вне репозитория).
* Полный лог: `HE_P16_R1_1_REGRESSION_LOG.txt`. JSON официального и подтверждённых прогонов: песочница поставки `work/r1_1_official.json`, `r1_1_confirmation.json`, `r1_1_confirmation2.json`.
* Счётчики официального прогона: selected=23, PASS=23, FAIL=0, TIMEOUT=0, NOT RUN=0, SKIP=1, COLL.ERR=0, INFRA=0, INTERRUPTED=0, min_pass_violations=0; 3939 passed + 41 skipped; final_status=PASS; exit 0.

## Комплект поставки (11/11)

Все обязательные файлы в корне репозитория (без обёрток): HE_P16_R1_1_BASELINE_AUDIT.md, HE_P16_R1_1_CORRECTION_REPORT.md, HE_P16_R1_1_REGISTRY_DISCOVERY_REPORT.md, HE_P16_R1_1_PROCESS_TREE_REPORT.md, HE_P16_R1_1_REPORT_ERROR_REPORT.md, HE_P16_R1_1_PASS_FLOOR_POLICY.md, HE_P16_R1_1_PROTECTED_SHA_RECONCILIATION.md, HE_P16_R1_1_REGRESSION_LOG.txt, HE_P16_R1_1_SHA256_MANIFEST.txt, HE_P16_R1_1_SELF_AUDIT.md, HE_P16_R1_1_FINAL_DELIVERY_REPORT.md. Манифест: `HE_P16_R1_1_SHA256_MANIFEST.txt`.

## Следующий шаг

Передача поставки на независимую red-team проверку GLM-3; параллельно — Windows-приёмка владельцем (W1–W6) и решения владельца (§9, вопрос 9). Основной маршрут Historical Engine (F2 → F3 → Exit Family → …) продолжается по принятому порядку после приёмки R1.1.
