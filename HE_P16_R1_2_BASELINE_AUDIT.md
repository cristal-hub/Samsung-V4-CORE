# HE-P16 R1.2 — BASELINE AUDIT (обязательный предварительный аудит)

**Задание:** HE-P16 R1.2 — ACTUAL SOURCE CORRECTION (фактическая реализация пяти исправлений R1.1 с обязательной поставкой новых исходников).
**Дата:** 2026-12-15. Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY. Git-операции записи не выполнялись (commit/push/merge/rebase/reset — нет).
**Метод:** фактическая проверка без доверия предыдущим отчётам (включая R1.1); каждый вывод подтверждён командой воспроизведения.

---

## 1. Состояние Git

| Параметр | Значение | Проверка |
|---|---|---|
| Базовая поставка (задание §0) | текущий HEAD `origin/main` репозитория cristal-hub/Samsung-V4-CORE | задание §0 |
| Фактический HEAD на старте | `3c0f3fd6fc16790e628e8e5ee175f10bfe66bc76` («Add files via upload», 2026-12-15 13:02 +0300) | `git rev-parse HEAD` |
| Ветка | `main` | `git branch --show-current` |
| Рабочее дерево на старте | чистое (0 изменённых, 0 untracked) | `git status --porcelain` → пусто |
| Рабочая копия | полный клон `origin/main` в локальную песочницу; история не переписывалась; удалённый репозиторий не изменялся | `git log --oneline` (линейная история владельца) |
| Ключевые коммиты | `644e58c` (HE-P12) → `9e326b4` (поставка HE-P16 T-0) → `d3bc262` → `654796d` (поставка R1, база задания R1.1) → `4b16f60` (документы R1.1, загружены владельцем) → `3c0f3fd` (HEAD) | `git log --format="%h %ci %s"` |

## 2. Ключевой факт: несоответствие R1.1-манифеста фактическим файлам (премисс задания подтверждена)

| Источник | SHA-256 `scripts/run_regression.py` | SHA-256 `scripts/tests/test_run_regression.py` |
|---|---|---|
| Заявлено в `HE_P16_R1_1_SHA256_MANIFEST.txt` §1 | `929ad34fe627258b777cfe65c4f5377d71af195dec08ac4b6d69a6acc2f93384` | `f0834a5141e9d86b5a18ec69c6e3197e72e62dc73aee4d30e201f41fa5b4221c` |
| Фактически в HEAD (`3c0f3fd`) | `8f8d14f6f2aa63ed5048b564b73a598f93069022e576bb168a6ae1fbcece5a72` | `926c2a2a28bee17573a3dfc0100f37053fbc4313ab3b387a6d8901c4a9edcd9b` |
| Заявлено в `HE_P16_R1_SHA256_MANIFEST.txt` §1 (поставка R1, коммит 654796d) | `8f8d14f6…` — **совпадает с фактическим** | `926c2a2a…` — **совпадает с фактическим** |

Проверка по всей истории: SHA `929ad34f…` / `f0834a51…` не существуют ни в одном коммите (`git log --all` + посимвольная сверка по коммитам 9e326b4, d3bc262, 654796d, 4b16f60, 3c0f3fd).

**Вывод:** R1.1 не является доказанной поставкой исправленного исходного кода — заявленные в её манифесте файлы никогда не были загружены. Фактические исходники в HEAD = состояние поставки R1 (коммит 654796d), т.е. БЕЗ пяти исправлений. Это подтверждено и чтением кода (см. §4): ни одно из пяти исправлений, описанных в документах R1.1, в текущих исходниках отсутствует. Задача R1.2 — фактически реализовать исправления поверх текущих исходников.

## 3. Прочитанная документация R1.1 (обязательный перечень задания §2.2)

Все 10 документов прочитаны полностью: `HE_P16_R1_1_BASELINE_AUDIT.md`, `HE_P16_R1_1_CORRECTION_REPORT.md`, `HE_P16_R1_1_FINAL_DELIVERY_REPORT.md`, `HE_P16_R1_1_PASS_FLOOR_POLICY.md`, `HE_P16_R1_1_PROCESS_TREE_REPORT.md`, `HE_P16_R1_1_PROTECTED_SHA_RECONCILIATION.md`, `HE_P16_R1_1_REGISTRY_DISCOVERY_REPORT.md`, `HE_P16_R1_1_REPORT_ERROR_REPORT.md`, `HE_P16_R1_1_SELF_AUDIT.md`, `HE_P16_R1_1_SHA256_MANIFEST.txt`.

Дополнительно учтены: `HE_P16_R1_SHA256_MANIFEST.txt` (эталон защищённых §2), `HE_P16_STAGE_F1_PROTECTED_FILES_AUDIT.txt` (26-эталон), `HE_P16_STAGE_F1_CORRECTION_02_SHA256_MANIFEST.txt` (custody-цепочка F1), докстринги и код обоих исходников.

Статус документов R1.1: их СОДЕРЖАНИЕ (анализ дефектов, политика floors, механика исправлений) использовано как технический контракт; их ЗАЯВЛЕНИЯ о поставке (манифест §1) — недействительны (файлы не загружены).

## 4. Изучение текущих версий двух исходников и таблица дефектов

Исходники прочитаны полностью: `scripts/run_regression.py` (1658 строк) и `scripts/tests/test_run_regression.py` (1403 строки, 82 теста). Обязательная таблица (дефект → участок кода → текущее поведение → требуемое поведение → отсутствующий тест → план исправления):

### FIX-01. Обнаружение тестовых файлов

| Поле | Значение |
|---|---|
| Участок кода | `scripts/run_regression.py`: константа `TEST_FILE_GLOB = "test_*.py"` (строка 513, нигде не используется); `discover_test_roots()`, строка 1385: `has_tests = any(f.startswith("test_") and f.endswith(".py") for f in filenames)`; докстринг строки 1364, 93-94, 1387-1388 |
| Текущее поведение | discovery распознаёт только `test_*.py`; каталог, содержащий только `example_test.py` (дефолтный шаблон python_files pytest), остаётся незамеченным → тихий registry-разрыв |
| Требуемое поведение | оба дефолтных шаблона (`test_*.py`, `*_test.py`) с семантикой fnmatch; без дублей; без расширения за исключения/границы |
| Отсутствующие тесты | в 82 тестах нет ни одного сценария с `*_test.py` |
| План | `TEST_FILE_PATTERNS` + `is_test_filename()` (fnmatch), подключение в `discover_test_roots()`; 11 тестов C1 |

### FIX-02. Завершение дерева процессов

| Поле | Значение |
|---|---|
| Участок кода | `_posix_kill_tree()` строки 801-824 (`proc.wait(timeout=...)` после SIGTERM/SIGKILL — ожидается ТОЛЬКО родитель); `os.getpgid(proc.pid)` в `_signal_group` — гонка на собранном родителе; `_kill_process_tree()` 849-853; `_windows_kill_tree()` 827-846 (только taskkill); `default_exec_fn()` 865-912 |
| Текущее поведение | (1) завершение родителя не доказывает завершение потомков: внуки живут в группе; (2) родитель умер раньше потомка → `getpgid` бросает `ProcessLookupError` → v2 молча выходит, НЕ сигнализируя группу; (3) Windows — только taskkill /F /T (сироты вне цепочки обхода не завершаются); (4) диагностики очистки нет |
| Требуемое поведение | завершение ВСЕЙ группы: TERM → ограниченное ожидание исчезновения ВСЕЙ группы → KILL → ограниченное ожидание → диагностика; idempotent; защита своей группы; Windows — Job Object (первичный) + taskkill fallback |
| Отсутствующие тесты | нет тестов с реальным деревом (родитель+внук), с сиротой-родителем, с SIG_IGN-потомком, на idempotency |
| План | `_posix_resolve_pgid()` + `_posix_group_alive()` + новый `_posix_kill_tree()` с диагностикой; Job Object через ctypes (3 функции); интеграция в `default_exec_fn` (предупреждение при неподтверждённой очистке); 11 тестов C2 |

### FIX-03. Ошибка записи отчёта

| Поле | Значение |
|---|---|
| Участок кода | `_write_drift_only_report()` строки 1519-1547: `except OSError` только ПЕЧАТАЕТ ошибку, функция всегда возвращает `None`; `main()` строка 1631: `return EXIT_REGISTRY_DRIFT` независимо от результата записи |
| Текущее поведение | ошибка записи обязательного drift-отчёта маскируется: exit 3 (REGISTRY DRIFT) при несохранённом evidence; «успех» и «провал записи» неразличимы вне консоли; fallback-сохранения нет |
| Требуемое поведение | ошибка записи имеет однозначный приоритет: REPORT ERROR (exit 4); исходная ошибка не скрывается; drift-факты сохраняются в консоли и в fallback-evidence (system temp); «успешно сохранено» печатается только после фактической записи; защита перезаписи пользовательских отчётов (EXIT_USAGE) сохраняется |
| Отсутствующие тесты | нет ни одного теста drift + ошибка записи |
| План | `_write_drift_only_report()` → `Optional[str]` (сообщение об ошибке); `_write_drift_fallback_evidence()`; обработка в `main()`; 8 тестов C3 |

### FIX-04. Политика минимального количества успешных тестов

| Поле | Значение |
|---|---|
| Участок кода | `Suite` docstring 199-206 (модель ceil(0.75×baseline)); все 24 записи `REGISTRY` (floors = ceil(0.75×accepted)); тест `test_registry_floors_match_documented_baseline` (0.75 захардкожен) |
| Текущее поведение | floor = ceil(0.75×baseline): незаметная потеря до 25% passed-тестов набора не предотвращает PASS (historical_engine до −191, exit_contracts до −111, virtual_execution до −78); проверка поведения при малых/пустых наборах есть (fail-closed R1), но допуск потери не обоснован |
| Требуемое поведение | см. анализ политики в `HE_P16_R1_2_CORRECTION_REPORT.md` §FIX-04: модель классов STABLE/PLATFORM_VARIABLE/LEGACY с точными floors (политика, описанная в in-repo `HE_P16_R1_1_PASS_FLOOR_POLICY.md` §3/§5, подтверждаемая фактическими данными принятых прогонов); калибровка scripts_selftest по факту R1.2 |
| Отсутствующие тесты | тест 0.75-политики существует; тестов классов/точных floors/платформенной переменности нет |
| План | `floor_class` в `Suite`; floors REGISTRY = точные accepted passed (сумма 3825 — подтверждено pre-hardening прогоном R1.2 бит-в-бит); SCHEMA_VERSION 3 (аддитивно: floor_class в план/JSON/`--list`); 9 тестов C4 + policy-тест |

### FIX-05. Protected baseline provenance

| Поле | Значение |
|---|---|
| Участок | документация/эталоны: `HE_P16_STAGE_F1_PROTECTED_FILES_AUDIT.txt` (26), `HE_P16_R1_SHA256_MANIFEST.txt` §2 (28), `HE_P16_R1_1_PROTECTED_SHA_RECONCILIATION.md` (сводка 26 vs 28) |
| Текущее состояние | 26-эталон (принятый аудит F1) и 28-свод (R1-манифест §2) существуют in-repo; происхождение 2 F1-owned файлов задокументировано в R1.1-reconciliation, но у `historical_engine/carrier_integration.py` (`bd1527c9…`) между F1-C02 и R1 нет закрепляющего манифеста (custody gap D-F1-3) |
| Требуемое поведение | независимая сверка всех 28 файлов по контрольным точкам A/C/D/рабочее дерево; custody gap сохраняется честно, не скрывается |
| План | read-only скрипт сверки (вне репозитория) + `HE_P16_R1_2_PROTECTED_SHA_RECONCILIATION.md`; сверка до и после изменений |

## 5. Состояние до изменений (зафиксировано ДО редактирования)

| Проверка | Команда | Результат |
|---|---|---|
| Самотесты | `python3 -m pytest scripts/tests/test_run_regression.py -q -p no:cacheprovider` (из корня) | **80 passed, 2 skipped, 0 failed, exit 0** |
| Полная регрессия | `python3 scripts/run_regression.py --json-out <work>/r1_2_prehardening.json` (из корня) | **23/23 PASS, exit 0**; production-сумма passed ровно **3825** (бит-в-бит с принятым baseline R1.1 §5), skipped 38 |
| Protected SHA | `python3 r1_2_protected_audit.py` (скрипт вне репозитория, read-only) | **28/28 OK, 0 mismatch, 0 missing** (26 по эталону A + 2 F1-owned по эталонам C/D) |
| Drift | `check_registry_drift` на фактическом дереве | `drift=False`, new=0, missing=0, excluded=[candidate] |
| pytest | `python3 -m pytest --version` | 9.0.2 (Python 3.12.16; базовая версия задания — 3.11, прецедент принятых прогонов) |
| `git ls-files '*_test.py'` | — | 0 файлов (расширение шаблона не создаёт ложного drift в текущем дереве) |

## 6. Разрешённый scope R1.2 (зафиксировано до изменений)

**Разрешено:** `scripts/run_regression.py`, `scripts/tests/test_run_regression.py`, новые тесты Runner в составе `scripts/tests/test_run_regression.py`, новые документы R1.2 в корне репозитория (перечень — задание §6).

**Запрещено и не изменено:** 28 защищённых файлов предыдущих этапов, production-код, стратегическая семантика, пороги/условия стратегии, `conftest.py`, `__stage__`, несвязанные модули; git-операции записи; удаления файлов. Вспомогательный read-only скрипт аудита — вне репозитория (прецедент R1 §7 / R1.1 §7).

## 7. Команды воспроизведения

```bash
git rev-parse HEAD; git branch --show-current        # 3c0f3fd6…, main
git log --oneline -6                                  # линейная история владельца
sha256sum scripts/run_regression.py scripts/tests/test_run_regression.py
#   8f8d14f6… / 926c2a2a… (= 654796da; НЕ равны заявленным в R1.1 929ad34f…/f0834a51…)
git show 654796d:scripts/run_regression.py | sha256sum   # 8f8d14f6… (база R1)
git show 4b16f60:scripts/run_regression.py | sha256sum   # 8f8d14f6… (R1.1-документы без .py)
python3 -m pytest scripts/tests/test_run_regression.py -q -p no:cacheprovider   # 80 passed, 2 skipped
python3 scripts/run_regression.py --list              # 24 набора, floors ceil(0.75×baseline), exit 0
python3 scripts/r1_2_protected_audit.py               # 28/28 OK (до изменений)
```
