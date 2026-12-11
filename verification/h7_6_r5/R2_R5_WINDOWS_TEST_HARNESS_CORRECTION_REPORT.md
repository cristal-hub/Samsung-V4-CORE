# SAMSUNG V4 CORE — H7.6
# ОТЧЁТ: H76-TEST-HARNESS-CORRECTION-01
# WINDOWS TEST ISOLATION: R2 / R3 / R4 / R5

Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.

- Базовый HEAD: `806a9830f24052b33f2e8708855f479550b7a3b9` (branch `main`,
  репозиторий `cristal-hub/Samsung-V4-CORE`), работа велась строго от этого
  состояния; коммиты не выполнялись.
- Среда исполнения проверок GLM: **Linux (POSIX), Python 3.11.18,
  pytest 9.2.0**.
- **Реальные Windows-прогоны в этой среде НЕ выполнялись** и не могли
  выполняться: Windows-only тесты остались SKIP с явной причиной.
  Linux-прогоны ниже **не являются Windows-приёмкой** (честный NOT RUN
  для реальной Windows-интеграции, прецедент ТЗ R4 §15).

---

## 1. Исходная причина (root cause)

Фикстуры `storage_scope` в `verification/h7_6_r3/conftest.py`,
`verification/h7_6_r4/conftest.py`, `verification/h7_6_r5/conftest.py`
возвращали фабрику, выдающую корни хранилища строкой вида
`C:\storage-1`, `C:\r4-storage-1`, `C:\r5-storage-1` (счётчик —
локальный для каждого теста):

```python
monkeypatch.chdir(tmp_path)
counter = {"next": 0}

def _make_root(name="storage"):
    counter["next"] += 1
    return f"C:\\{name}-{counter['next']}"
```

Комментарий фикстуры утверждал, что путь «не покидает изолированный
каталог теста». Это верно только на POSIX.

## 2. Почему прежняя фикстура не изолировала Windows-пути

`FakeWindowsApi` (verification/h7_6_r2/conftest.py) — это
fault-injection seam, а не виртуальная файловая система: он выполняет
реальные операции `os.path.lexists(path)`, `open(path, "xb")`,
`open(path, "ab")` над сырой строкой пути. Производственный код
(`init_storage`, `StorageRoot.from_path`, store'ы R4) дополнительно
делает реальные `os.makedirs` / `os.listdir` / `os.lstat` по той же
строке.

- На POSIX строка `C:\storage-1\storage_format.json` — **относительное
  имя** (обратный слэш — обычный символ имени файла), разрешаемое
  относительно рабочего каталога процесса. `monkeypatch.chdir(tmp_path)`
  переносит все физические записи внутрь tmp_path теста — на Linux всё
  изолировано.
- На Windows та же строка — **абсолютный путь**: `os.path`-операции
  обходят cwd и tmp_path целиком. Каждый тест и каждый повторный запуск
  адресуют ОДНИ И ТЕ ЖЕ реальные каталоги в корне диска
  (`C:\storage-1`, `C:\r4-storage-1`, `C:\r5-storage-1`):
  - первый тест создаёт `storage_format.json` в `C:\storage-1`;
  - следующий тест/запуск получает `AlreadyInitializedError:
    storage_format.json exists` — это и есть массовые падения
    R3 (~83 failed) и R4 (128 failed, 12 errors) на реальном прогоне
    владельца;
  - тесты писали в общие каталоги непосредственно в корне `C:\`,
    что нарушает и изоляцию, и гигиену машины владельца.

Счётчик `counter` создавался заново в каждом тесте, поэтому он задавал
лишь имена (`-1`, `-2`, …), но не различие физических каталогов между
тестами/запусками на Windows.

## 3. Выбранная стратегия для Windows

Единая для R3/R4/R5 платформенно-зависимая стратегия
(`_isolated_storage_root` в conftest каждого набора, тела функций
идентичны — нулевой дрейф):

- Корень хранилища строится как **абсолютный путь внутри tmp_path
  конкретного теста**: `os.path.join(str(tmp_path), f"{name}-{n}")`
  (на Windows `os.path` — это `ntpath`, разделители корректны).
  Пример: `C:\Users\<u>\AppData\Local\Temp\pytest-of-<u>\pytest-<N>\
  test_<name>0\storage-1`.
- Свойства:
  - путь остаётся **абсолютным Windows-путём** с явным ASCII-диском и
    явным корнем тома (`ntpath.isabs` = True) — контракт StorageRoot
    не меняется (см. §5);
  - `volume_root` определяется производственным кодом лексически
    (`ntpath.splitdrive`) как диск пути — на стандартной конфигурации
    (tmp pytest на `C:`) это по-прежнему `C:\`;
  - **никаких записей в общие каталоги корня диска** (`C:\storage-*`,
    `C:\r4-storage-*`, `C:\r5-storage-*`) больше не существует;
  - все операции FakeWindowsApi и все реальные `os.*`-операции
    production-кода обращаются к файлам внутри выделенной области
    теста;
  - tmp_path pytest уникален для каждого теста и каждого запуска
    (базовый каталог `pytest-<N>` нумеруется по запускам, старые
    базы автоматически удаляются pytest'ом) — повторный запуск не
    наследует артефакты предыдущего;
  - все вложенные фабрики (`make_storage`, `make_cycle` и прочие,
    построенные над `storage_scope`) наследуют изоляцию автоматически,
    поскольку единственная точка выдачи пути — `_make_root`.
- Fail-closed диагностика конфигурации (`_require_windows_tmp_on_c_drive`,
  только Windows): тесты наборов хард-утверждают лексический контракт
  `volume_root == "C:\"`; если tmp_path pytest находится НЕ на диске
  `C:`, требования «изоляция внутри tmp_path» и «диск C:» одновременно
  невыполнимы. Молча менять контракт или писать вне изолированной
  области запрещено — фиксируется явный отказ с диагностикой
  **H76_TMP_VOLUME_NOT_C** и точным remediation:

  ```
  H76_TMP_VOLUME_NOT_C: временный каталог pytest находится на томе 'D:',
  а не на 'C:'. Наборы R3/R4/R5 проверяют лексический контракт
  StorageRoot (volume_root == 'C:\\') и обязаны оставаться в физически
  изолированной области tmp_path; молча менять контракт или записывать
  вне изоляции запрещено. Запустите pytest с --basetemp на диске C:
  (например, --basetemp=C:\h76-tmp) либо задайте TMPDIR на диске C:.
  ```

  На стандартной Windows-конфигурации (%TEMP% на `C:`) эта ветка
  мертва. Дополнительная особенность, вытекающая из production-контракта
  R3-B (не harness-дефект): если в пути tmp-области окажется
  junction/symlink-компонент, `StorageRoot.from_path` корректно
  отклонит его (PathRedirectionError) — в этом случае следует задать
  `--basetemp` на каталоге без reparse-компонентов; harness не
  маскирует эту ошибку.

## 4. Выбранная стратегия для POSIX

Без изменений по существу — сохранена существующая модель:

- фабрика по-прежнему выдаёт Windows-стиль строки
  `C:\<name>-<n>`; на POSIX это относительные имена (обратный слэш —
  обычный символ имени), разрешаемые относительно рабочего каталога
  теста (`monkeypatch.chdir(tmp_path)` сохранён);
- все тесты, намеренно использующие строки `C:\...` как относительные
  POSIX-имена (fault-injection seam, symlink/reparse-сценарии
  POSIX-уровня), продолжают работать без изменения семантики —
  подтверждено прогонами (§7) и адресными тестами
  `test_posix_windows_style_name_model_preserved`,
  `test_symlink_redirection_still_detected_through_harness`.

Разделение ветвей — ровно одна точка: `if os.name == "nt"` внутри
`_isolated_storage_root` и `storage_scope`. Проверено: на POSIX новая
фабрика выдаёт байт-в-байт те же строки, что и прежняя
(`C:\<name>-<n>`).

## 5. Почему сохранены контракты StorageRoot

- Production-код не изменён ни одной строкой (включая
  `durable_persistence/storage/root.py`): модель по-прежнему требует
  явный ASCII-диск, явный корень (`ntpath.isabs`), reparse-границу
  R3-B и NTFS-проверку R2; `volume_root` по-прежнему определяется
  лексически как диск исходной строки.
- На Windows новый корень — абсолютный путь с явным диском и корнем:
  все проверки модели проходят без послаблений; `volume_root` равен
  диску пути (на стандартной конфигурации — `C:`).
- На POSIX продолжают проверяться те же лексические контракты на тех
  же строках `C:\...` — поведение тестов не менялось вовсе.
- Хард-утверждения `volume_root == "C:\"` в существующих тестах R3
  НЕ переписывались (файлы `test_storage_root.py`,
  `test_discovery.py`, `test_reparse_boundary.py` не менялись): на
  стандартной Windows-конфигурации (tmp на `C:`) они выполняются как
  прежде; для нестандартной конфигурации введена явная
  fail-closed-диагностика вместо молчаливой подмены контракта.
- Существующие Windows-only интеграционные тесты
  (`test_windows_integration.py` R4, `TestRealWindowsIntegration` R3,
  `TestRealWindowsReparseBoundary` R3-B, junction-классы R5-B) не
  затронуты: они уже используют `tmp_path`-базированные абсолютные
  пути и динамические ожидания `volume_root` (прецедент
  `root.volume_root.startswith(str(tmp_path)[0])`).

## 6. Отдельное исправление R2 (граница структурного теста)

`verification/h7_6_r2/test_negative_constraints.py`,
тест `TestTW7ExternalModificationContext.test_boundary_no_recovery_in_r2`:

- Прежняя реализация сканировала весь `durable_persistence/**`
  (`_production_python_files()`) на наличие recovery-токенов
  (`RECOVERY_COMPLETE`, `RECOVERY_BLOCKED`, `recovery_session`,
  `H76-B-33N`, `H76-B-31N`, `verify_gate`). После поставок R3/R4/R5
  пакеты `storage/`, `flush/`, `recovery/` **легитимно** содержат
  recovery-контракты и токены (проверено по фактическому коду:
  `recovery/**` содержит `RECOVERY_COMPLETE`, `RECOVERY_BLOCKED`,
  `H76-B-33N`, `H76-B-31N`; `flush/errors.py` — `H76-B-31N`), что не
  означает реализацию recovery в R2 — тест падал на любой платформе.
- Исправление: введена `_r2_owned_production_files()` — ровно
  R2-owned production surface:
  - `durable_persistence/platform/**`;
  - корневой `durable_persistence/__init__.py` (принадлежность R2
    подтверждена по факту: шапка «Этап R2: ТОЛЬКО платформенный
    write-once примитив», `__version__ = "R2"`, экспорт — только
    публичный API R2).
- `test_boundary_no_recovery_in_r2` сканирует теперь ТОЛЬКО эту
  поверхность; `storage/**`, `flush/**`, `recovery/**` в проверку не
  входят. Запрещённые токены и семантика проверки НЕ ослаблены — на
  R2-owned коде действует тот же полный перечень.
- Все прочие структурные проверки R2
  (`test_no_forbidden_tokens_in_production_sources`,
  `test_no_forbidden_imports_ast`, `test_no_forbidden_calls_ast`,
  `test_production_has_no_pytest_dependency`,
  `test_no_durability_overclaims_in_production` и др.) сохранены с
  прежней зоной скана `durable_persistence/**` без изменений (они не
  имеют аналогичной ошибки — на текущем дереве проходят).
- Добавлен класс `TestRecoveryBoundaryScanScope` — явное подтверждение
  области скана:
  - `test_boundary_scan_scope_is_r2_owned_surface` — область скана
    состоит ТОЛЬКО из корневого `__init__.py` и модулей `platform/`,
    и содержит примитив `durable_write_once.py` (граница не вырождена);
  - `test_boundary_scope_is_subset_of_full_production_scan` — область
    recovery-границы строго вложена в общую структурную зону (общие
    проверки не сужались);
  - `test_later_stage_packages_excluded_from_boundary_scan` — пакеты
    `storage/`/`flush/`/`recovery/` (пока они присутствуют) исключены
    из recovery-границы R2;
  - `test_full_production_scan_retains_general_checks_scope` — общие
    структурные проверки продолжают сканировать весь
    production-пакет.

## 7. Точный список изменённых файлов

| Файл | Статус | Содержание изменения |
| --- | --- | --- |
| `verification/h7_6_r2/test_negative_constraints.py` | изменён | `_r2_owned_production_files()`; `test_boundary_no_recovery_in_r2` ограничен R2-owned surface; новый класс `TestRecoveryBoundaryScanScope` (4 теста) |
| `verification/h7_6_r3/conftest.py` | изменён | единая стратегия `_isolated_storage_root` + диагностика `_require_windows_tmp_on_c_drive`; переписан `storage_scope`; обновлены шапка и docstring |
| `verification/h7_6_r4/conftest.py` | изменён | та же стратегия (идентичные тела); переписан `storage_scope`; обновлены шапка и docstring |
| `verification/h7_6_r5/conftest.py` | изменён | та же стратегия (идентичные тела); переписан `storage_scope`; обновлены шапка и docstring |
| `verification/h7_6_r3/test_harness_isolation.py` | НОВЫЙ | 9 адресных тестов изоляции (§8) |
| `verification/h7_6_r4/test_harness_isolation.py` | НОВЫЙ | 10 адресных тестов изоляции, включая вложенные фабрики `make_storage`/`make_cycle` |
| `verification/h7_6_r5/test_harness_isolation.py` | НОВЫЙ | 10 адресных тестов изоляции, включая вложенные фабрики `make_storage`/`make_cycle` |
| `verification/h7_6_r5/R2_R5_WINDOWS_TEST_HARNESS_CORRECTION_REPORT.md` | НОВЫЙ | настоящий отчёт |

Больше никаких файлов не создавалось и не изменялось. Общий
тестовый helper между этапами НЕ выносился: тела `_isolated_storage_root`
и `_require_windows_tmp_on_c_drive` продублированы идентично в трёх
conftest — это сохраняет независимость наборов (отсутствие новой
межэтапной зависимости) при нулевом дрейфе текста; обоснование — в
ТЗ §4 допускался общий helper «только если это действительно
упрощает архитектуру и не создаёт лишней зависимости между этапами».

## 8. Адресные тесты изоляции (ТЗ §5) — покрытие

Требования ТЗ §5 (проверка реального расположения файлов, а не только
строк) покрыты в каждом из трёх наборов
(`test_harness_isolation.py`, маркер этапа):

| ТЗ §5 | Тест (R3 / R4 / R5) | Суть |
| --- | --- | --- |
| 1. Физически внутри изолированной области | `test_root_is_physically_inside_test_tmp_area` | manifest реально лежит в каталоге внутри tmp_path (обе платформы, каждая в своей модели) |
| 2. Два контекста — разные физические каталоги | `test_two_contexts_get_distinct_physical_roots` | два хранилища инициализируются без конфликта, manifest'ы в разных физических каталогах |
| 3. Новый контекст не встречает артефакты предыдущего | `test_reinit_in_new_context_does_not_meet_old_artifacts` | воспроизводит прежний дефект Windows (повторное использование `C:\storage-N`) и подтверждает исправление |
| 4. Windows: корректный абсолютный путь | `test_windows_root_is_absolute_with_drive_root` (WINDOWS_ONLY) | явный ASCII-диск + явный корень + `ntpath.isabs` |
| 5. `volume_root` = диску пути | `test_storage_root_volume_root_matches_path_drive` | лексический контракт; на Windows — совпадение с фактическим диском tmp_path |
| 6. POSIX-модель сохранена | `test_posix_windows_style_name_model_preserved` (POSIX_ONLY) | Windows-стиль имена без трансляции, физическое дерево внутри tmp_path |
| 7. Symlink/junction проверяют переадресацию | `test_symlink_redirection_still_detected_through_harness` (POSIX_ONLY); `test_windows_root_components_have_no_reparse_tags` (WINDOWS_ONLY) | реальный symlink на месте корня → `PathRedirectionError`, цель не получает артефактов; на Windows компоненты корня физически чисты (lstat, нулевой `st_reparse_tag`) |
| 8. Ошибки инициализации не обходятся очисткой | `test_init_error_does_not_clean_existing_artifacts` | повторный INITIALIZE_NEW → `AlreadyInitializedError`; снимок дерева до/после байт-в-байт идентичен |

Дополнительно для R4/R5: `test_nested_factories_inherit_physical_isolation`
— вложенные фабрики `make_storage`/`make_cycle` наследуют физическую
изоляцию (manifest и каталоги раскладки реально существуют внутри
tmp_path). `make_generation_cycle` в репозитории отсутствует (проверено
grep по `verification/**`); все фабрики тестов построены над
`storage_scope`, следовательно покрытие фабрики эквивалентно.

## 9. Результаты прогонов (Linux, Python 3.11.18, pytest 9.2.0)

Команды (POSIX-эквивалент выданных владельцу PowerShell-команд):

```
python3.11 -m pytest verification/h7_6_r2 -q
python3.11 -m pytest verification/h7_6_r3 -q
python3.11 -m pytest verification/h7_6_r4 -q
python3.11 -m pytest verification/h7_6_r5 -q
```

| Набор | ДО исправления (baseline 806a983) | ПОСЛЕ исправления |
| --- | --- | --- |
| R2 | 1 failed, 103 passed, 9 skipped | **0 failed, 108 passed, 9 skipped** |
| R3 | 2 failed, 250 passed, 9 skipped | **2 failed, 257 passed, 11 skipped** (те же 2; см. §10) |
| R4 | 0 failed, 210 passed, 3 skipped | **0 failed, 218 passed, 5 skipped** |
| R5 | 0 failed, 120 passed, 5 skipped | **0 failed, 128 passed, 7 skipped** |

Прирост passed/skipped — исключительно новые адресные тесты изоляции
(R3: +7 passed/+2 skipped из 9; R4/R5: +8 passed/+2 skipped из 10).
Прогоны детерминированны: два последовательных запуска всех наборов
дали идентичные результаты; артефактов в корне репозитория и вне
tmp-областей нет.

**Это Linux-прогоны. Windows-приёмкой они НЕ являются.** Реальные
Windows-only тесты (REAL_WINDOWS_ONLY / WINDOWS_ONLY) были пропущены
и не исполнялись — фактическая Windows-приёмка выполняется владельцем
(см. §12).

## 10. Классификация оставшихся падений (2, набор R3)

Оба падения существуют на baseline `806a983` на ЛЮБОЙ платформе
(воспроизведены до изменений), НЕ связаны с изоляцией путей и НЕ
входят в разрешённый ТЗ §8 список файлов — поэтому НЕ исправлялись
(для них требуется предварительное обоснование и согласование
владельцем). Классификация:

1. `test_negative_constraints.py::TestStructuralNoFutureStages::
   test_no_future_stage_directories_created`
   - Причина: guard «каталоги будущих этапов не создаются» утверждает
     `os.listdir(durable_persistence) == ["platform", "storage"]`;
     после легитимных поставок R4 (`flush/`) и R5 (`recovery/`)
     фактически `['flush', 'platform', 'recovery', 'storage']`.
   - Класс: устаревшая область структурного guard'а R3 («no future
     stages» актуален только на момент R3), тот же дефект-класс, что
     и исправленный R2 boundary-тест.
   - Предлагаемое минимальное исправление (требует согласования
     владельца; НЕ внесено): ограничить guard этапом R3 — проверять,
     что на момент R3 не создавались каталоги будущих этапов ИМЕННО
     поверхностью R3 (например, сверять фактический перечень с
     ожидаемым для текущей поставки или проверять, что R3-owned
     код (`storage/**`) не создаёт каталоги будущих этапов), либо
     владелец явно ратифицирует актуализацию перечня.
2. `test_negative_constraints.py::TestStructuralNoFutureStages::
   test_no_trading_or_broker_imports`
   - Причина: сканирует весь `durable_persistence/**` на запрещённые
     торговые/брокерские import-корни, включая `audit_ledger`;
     `durable_persistence/flush/segment_store.py` (R4) легитимно
     импортирует `audit_ledger.dictionaries`,
     `audit_ledger.journal`, `audit_ledger.reconcile` (нормативный
     слой AJ — владелец журнала аудита; контракт R4). Это НЕ выход
     на торговую/брокерскую поверхность — это нормативная
     зависимость flush-слоя от слоя журналов.
   - Класс: тот же — устаревшая область скана структурного guard'а
     R3.
   - Предлагаемое минимальное исправление (требует согласования
     владельца; НЕ внесено): ограничить область скана этого теста
     R3-owned поверхностью (`durable_persistence/storage/**` +
     корневой `__init__.py` + `platform/**`) — по прецеденту
     исправления R2; либо владелец явно исключает нормативный
     import-корень `audit_ledger` для flush-пакета R4.

Production-код при этих падениях не затрагивался (ТЗ §9 запрещает
исправление production-кода в рамках этой задачи; оба падения —
тестовые guards).

## 11. Причина каждого skip (после исправления)

| Набор | Skip | Причина |
| --- | --- | --- |
| R2 | 9 | все — `REAL_WINDOWS_ONLY: реальные вызовы kernel32 исполняются только на Windows` (test_windows_api.py ×4, test_ntfs.py ×2, test_write_once.py, test_retry.py, test_fault_injection.py) |
| R3 | 11 | 8 — `REAL_WINDOWS_ONLY` (TestRealWindowsReparseBoundary ×8, junction/symlink/mount-point семантика); 1 — `REAL_WINDOWS_ONLY` (TestRealWindowsIntegration); 2 — новые `WINDOWS_ONLY` (изоляция абсолютных путей: `test_windows_root_is_absolute_with_drive_root`, `test_windows_root_components_have_no_reparse_tags`) |
| R4 | 5 | 3 — `REAL_WINDOWS_ONLY` (test_windows_integration.py); 2 — новые `WINDOWS_ONLY` (изоляция) |
| R5 | 7 | 5 — Windows junction/reparse требуют реального Windows (test_correction_r5b.py, предсуществующие); 2 — новые `WINDOWS_ONLY` (изоляция) |

Ни одного нового skip, скрывающего падение, не добавлено: два
WINDOWS_ONLY-skip на набор — это Windows-ветки адресных
изоляционных тестов (их POSIX-эквиваленты исполняются и зелёные;
Windows-ветки исполнятся у владельца).

## 12. Проверки, требующие реального Windows (честный NOT RUN)

Ниже перечислено всё, что НЕ исполнялось в среде GLM и подлежит
исполнению владельцем (`py -3.11 -m pytest verification/h7_6_r2 -q` и
т.д.):

1. Все 9 REAL_WINDOWS_ONLY-тестов R2 (реальный kernel32:
   CreateFileW/WriteFile/FlushFileBuffers/CloseHandle,
   GetVolumeInformationW).
2. Все REAL_WINDOWS_ONLY-тесты R3 (TestRealWindowsIntegration;
   TestRealWindowsReparseBoundary: настоящие junction `mklink /J`,
   настоящие symlink, реальная NTFS-проверка, второй том).
3. Все 3 REAL_WINDOWS_ONLY-теста R4 (реальный полный цикл,
   write-once violation, цепочка поколений на NTFS).
4. Все Windows-ветки R5-B (junction/reparse через документированный
   механизм Windows).
5. **WINDOWS_ONLY-ветки новых адресных тестов изоляции** (по 2 на
   набор): абсолютный путь с drive root; чистота компонентов
   (lstat/reparse) физического корня; на Windows — совпадение
   `volume_root` с фактическим диском tmp_path.
6. Главный целевой эффект исправления — **отсутствие массовых
   `AlreadyInitializedError` на Windows** и отсутствие записей в
   `C:\storage-*`, `C:\r4-storage-*`, `C:\r5-storage-*` — может быть
   подтверждён ТОЛЬКО реальным Windows-прогоном владельца.

## 13. Подтверждение отсутствия production-изменений

Подтверждаю: **production-код не изменялся**. `git status`/`git diff`
относительно baseline `806a9830f24052b33f2e8708855f479550b7a3b9`
содержит ровно 4 изменённых тестовых-harness файла и 4 новых файла
(§7) — все внутри `verification/`. Не изменены:

- `durable_persistence/platform/**`, `durable_persistence/storage/**`,
  `durable_persistence/flush/**`, `durable_persistence/recovery/**`,
  корневой `durable_persistence/__init__.py`;
- H2 validators, H7.3, H7.3.1, H7.4, H7.5;
- нормативные документы Stage 0, Implementation Spec, Owner
  Ratification;
- `verification/h7_6_r6/N07V_OWNER_DECISION_DOSSIER.md`,
  `verification/h7_6_r7/R6_R7_ARCHITECTURE_PLAN.md`;
- существующие тесты R2–R5, кроме перечисленных в §7;
- стратегии, пороги, фильтры, торговая логика, протокол ACK_COMMIT,
  Recovery Engine, N-07(v) и варианты A/B/C1/C2;
- `FakeWindowsApi` (fault-injection seam R2) — не изменялся.

Коммит/пуш/PR/merge не выполнялись.

## 14. Итог по критериям приёмки (ТЗ §10)

1. R3/R4/R5 больше не создают переиспользуемые абсолютные каталоги в
   корне C: — выполнено в коде; окончательное подтверждение —
   Windows-прогон владельца (§12.6).
2. Физическая изоляция доказана тестами — выполнено (§8; POSIX-ветки
   исполнены, Windows-ветки исполнятся владельцем).
3. Контракт Windows StorageRoot сохранён — выполнено (§5; production
   не тронут, хард-утверждения тестов не переписывались).
4. POSIX fault-injection и symlink-сценарии сохранены — выполнено
   (§4, §8; POSIX-прогоны зелёные, включая reparse-набор R3-B).
5. R2 structural boundary test проверяет только R2-owned production
   surface — выполнено (§6) + явные тесты области скана.
6. Все четыре набора выполнены в доступной среде — выполнено (§9,
   Linux py3.11; Windows NOT RUN).
7. Нет изменений production-кода и защищённых файлов — подтверждено
   (§13).
8. Нет удаления тестов и ослабления требований — подтверждено:
   ни один тест не удалён, ни одно утверждение не ослаблено;
   recovery-граница R2 на своей (суженной до корректной) области
   проверяет тот же полный перечень токенов.
9. Отчёт разделяет выполненные проверки и проверки, ожидающие
   Windows, — выполнено (§9, §11, §12).

Не всё «зелёное»: 2 предсуществующих падения R3 классифицированы и
вынесены на согласование (§10); Windows-only проверки НЕ выдавались
за пройденные — они остались SKIP с явными причинами, а
Windows-приёмка ожидает реального прогона владельца.
