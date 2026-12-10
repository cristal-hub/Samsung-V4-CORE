# SAMSUNG V4 CORE — H7.6 — R3 — CORRECTION R3-B AUDIT REPORT
# verification/h7_6_r3/R3-B_CORRECTION_AUDIT_REPORT.md
# Правка: R3-B — граница reparse-объектов Windows (symlink / junction /
# точка монтирования / иные reparse-объекты): fail-closed аудит пути
# хранения по компонентам

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 / R3 / Correction R3-B (вторая правка этапа R3)
**Base правки (R3-B base / HEAD до правки):** GitHub HEAD
`9ab1385d62ae26b9f37b7c316a06c44a5866f8c3` (независимый аудит владельца).
**R3 base (поставка R3):** `e4ba9c583d3bc2b28551a34695d7b81c89866abf`.
**Предыдущая правка:** R3-A (принята владельцем в состав HEAD
`9ab1385d…`: порядок валидации версии паспорта; конструирование и
иммутабельность StorageRoot; сверка отчёта с фактическим diff).
**Авторизация:** владелец, CORRECTION SPECIFICATION R3-B (2026-12-10) —
«Windows Reparse Points / Junctions / Symlink Boundary Audit».
Разрешена только узкая правка R3; R3-B не является редизайном
StorageRoot, инициализации, discovery, H2 или R2; R4–R9 не
авторизованы; commit/push/PR/merge/изменение истории не выполнять;
поставка — ZIP, распаковываемый непосредственно в корень репозитория.
**Дата отчёта:** 2026-12-10 (часовой пояс Europe/Moscow).
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.

---

## 0. РЕЗУЛЬТАТ (STATUS)

```
CORRECTION R3-B COMPLETE (EXECUTOR SIDE, LINUX) — AUDIT QUESTION
CONFIRMED: R2 NTFS CHECK IS LEXICAL (GetVolumeInformationW ON THE
DRIVE ROOT EXTRACTED BY ntpath.splitdrive) AND DOES NOT SEE
REDIRECTION INSIDE THE PATH; os.path.isdir() FOLLOWS LINKS
(DOCUMENTED); os.path.islink() DOES NOT DETECT JUNCTIONS/MOUNT
POINTS — EMPIRICALLY REPRODUCED BEFORE THE FIX: init_storage
ACCEPTED A SYMLINKED ROOT AND CREATED THE FULL NORMATIVE LAYOUT
INSIDE THE SYMLINK TARGET (OUTSIDE THE SELECTED ROOT); DISCOVERY
FOLLOWED A REDIRECTED CHILD — FIX: FAIL-CLOSED COMPONENT-WISE
REPARSE BOUNDARY AUDIT (ensure_no_path_redirection, os.lstat ONLY,
DOCUMENTED APIs, NO NEW WINAPI ADAPTER, NO R2 CHANGES): ANY
st_reparse_tag != 0 (SYMLINK / JUNCTION / MOUNT POINT / UNEXPECTED
TAG — THE DOCUMENTED IO_REPARSE_TAG_* LIST IS EXPLICITLY NOT
EXHAUSTIVE) OR stat.S_ISLNK REJECTS THE PATH WITH NEW TYPED
PathRedirectionError BEFORE THE R2 NTFS CHECK; INITIALIZATION
RE-AUDITS AFTER EVERY DIRECTORY CREATION AND FULLY BEFORE THE
MANIFEST WRITE; DISCOVERY AUDITS ALL NORMATIVE DIRECTORIES BEFORE
ANY READ THROUGH THEM — 37 NEW TESTS (29 EXECUTED ON LINUX, 8
WINDOWS-MARKED NOT RUN BY EXECUTOR) — GATE: verification/h7_6_r3 +
verification/h7_6_r2 = 318 PASSED / 18 SKIPPED / 0 FAILED
(R2 UNCHANGED 104+9) — FULL REPO SUITE: FAILURE SET IDENTICAL TO
PRISTINE HEAD (5 PRE-EXISTING FULL-CONTEXT H2 FAILURES, PASS IN
ISOLATION AT BOTH STATES) — PROTECTED SURFACE 850 TRACKED FILES:
4 INTENDED CHANGES / 846 UNCHANGED / 0 MISSING — R2 / STAGE 0 / H2
BYTE-IDENTICAL — R4–R9 NOT IMPLEMENTED — NO COMMIT/PUSH/PR —
WINDOWS INTEGRATION NOT RUN BY EXECUTOR (LINUX); NAMESPACE
DURABILITY REMAINS UNPROVEN (U9) — CORRECTION READY FOR OWNER
AUDIT, R3 NOT ACCEPTED
```

## 1. BASE ПРАВКИ И ЭКВИВАЛЕНТНОСТЬ РАБОЧЕЙ КОПИИ (§11.1, §11.2)

* Base правки — GitHub HEAD `9ab1385d62ae26b9f37b7c316a06c44a5866f8c3`
  (история: `e4ba9c58…` R2-B → `5fdee4d…` R3 → `9ab1385d…` R3 + R3-A).
* Рабочая копия исполнителя — чистый clone `cristal-hub/Samsung-V4-CORE`
  (branch main), HEAD clone совпал с заявленным владельцем
  `9ab1385d…` байт-в-байт: полный снимок SHA-256 всех **850**
  отслеживаемых файлов HEAD зафиксирован ДО правки
  (`r3b_before_hashes.txt`).
* Правка наложена на это состояние; после правки повторный снимок
  (`r3b_after_hashes.txt`): **4 changed / 846 unchanged / 0 missing**
  (состав изменений — §8; 846 включают R2, Stage 0, H2, корневой
  `SHA256_MANIFEST.txt` — все неизменны).
* Commit/push/PR/merge/изменение истории не выполнялись. Итоговое
  состояние поставки = HEAD `9ab1385d…` + 5 файлов правки (§8) +
  настоящий отчёт (в ZIP не включён — самореферентность невозможна,
  прецедент R3-A §8; владелец добавляет отчёт при применении).

## 2. ВОПРОС АУДИТА — ПОДТВЕРЖДЁН (§11.4: root cause и evidence)

**A. Причина (root cause).** Проверка тома R2 —
`ensure_ntfs_volume(directory)` → `volume_root_for(directory)` —
определяет корень тома ЧИСТО ЛЕКСИЧЕСКИ (`ntpath.splitdrive` по
исходной строке) и вызывает `GetVolumeInformationW("C:\")`. Таким
образом проверяется том БУКВЫ ДИСКА, а не фактический том, на
который разрешается путь: `C:\some-junction\storage` проверяется как
том `C:\`, даже если junction/точка монтирования внутри пути
перенаправляет фактический каталог на другой том. Дополнительные
дефекты восприятия того же класса:

* `os.path.isdir()` ПРОХОДИТ переадресацию — документировано
  (Python 3.11, os.path): «This follows symbolic links, so both
  islink() and isdir() can be true for the same path»;
* `os.path.islink()` НЕ различает junction и точки монтирования —
  реализация 3.11 (`ntpath.islink`) — `stat.S_ISLNK(os.lstat(path)
  .st_mode)`, а на Windows `S_IFLNK` в `st_mode` выставляется только
  для тега `IO_REPARSE_TAG_SYMLINK`; junction
  (`IO_REPARSE_TAG_MOUNT_POINT`) возвращает `st_mode` каталога;
* `from_path()` до R3-B выполнял ТОЛЬКО лексические проверки
  (`splitdrive`, `isabs`, `normpath`) — ни одного OS-уровня
  обращения; `init_storage`/`discover_storage` использовали
  `os.path.exists/isdir/listdir` (следуют переадресации) без
  проверки компонентов.

**B. Эмпирическое воспроизведение ДО правки** (Linux, реальные
symlink, seam R2 FakeWindowsApi; сценарии зафиксированы
исполнителем):

1. Корень-ссылка: `init_storage("C:\storage-linked", INITIALIZE_NEW)`
   **УСПЕШНО** — вся нормативная раскладка (`journals`,
   `execution_journal`, `position_journal`, `audit_journal`,
   `metadata`, `snapshots`) и `storage_format.json` созданы ВНУТРИ
   цели ссылки, т.е. ВНЕ явно выбранного корня (фактическое
   расположение хранилища — на усмотрение создателя ссылки);
   NTFS-проверка при этом пройдена (выполнена по лексическому
   корню `C:\`).
2. Нормативный каталог-ссылка (`metadata`): `discover_storage`
   **УСПЕШНО** прошёл по переадресации — redirected-структура
   принята как валидная, ни одного отказа.

**C. Ответ на вопрос аудита (§3 ТЗ R3-B):** ДА — текущая реализация
могла принять путь, переадресующий хранилище за пределы явно
выбранного локального тома. Проверка следовала переадресации на:
выбранном корне (нет OS-проверки вовсе), родительских компонентах
(нет OS-проверки), journals/execution_journal/position_journal/
audit_journal/metadata/snapshots (только `os.path.isdir`, который
следует ссылкам). Писать через переадресацию могла и инициализация
(раскладка и паспорт создавались за ссылкой).

## 3. REPARSE-ПОВЕДЕНИЕ PYTHON 3.11 / WINDOWS (§11.5)

Документированные факты (проверены по документации Python 3.11,
исходнику CPython 3.11 `ntpath.py` и трекеру CPython):

1. `os.lstat(path)` — «Perform the equivalent of an lstat() system
   call on the given path. Similar to stat(), but **does not follow
   symbolic links**». На Windows `os.lstat` не проходит НИ ссылки,
   НИ reparse-объекты (обсуждение bpo-37834, реализация 3.8:
   «os.lstat() will not traverse any links or reparse points»).
2. `os.stat_result.st_reparse_tag` — член результата на Windows,
   добавлен в 3.8 («Changed in version 3.8: Added the st_reparse_tag
   member on Windows»); ненулевой ТОЛЬКО для reparse-объектов.
3. `stat.IO_REPARSE_TAG_SYMLINK`, `stat.IO_REPARSE_TAG_MOUNT_POINT`,
   `stat.IO_REPARSE_TAG_APPEXECLINK` — константы для сравнения с
   `st_reparse_tag`, «New in version 3.8», с прямой оговоркой
   документации: «These are well-known constants, but are **not an
   exhaustive list**» — следовательно корректная fail-closed детекция
   возможна ТОЛЬКО по ноль-тегу (любой ненулевой тег — отказ), а не
   по membership в перечне. Реализовано именно так.
4. Junction (IO_REPARSE_TAG_MOUNT_POINT, 0xA0000003) и точка
   монтирования тома несут ОДИН И ТОТ ЖЕ тег (Microsoft, Reparse
   Point Tags) — детекция junction покрывает и volume mount point;
   taxonomy тегов открыта (filter drivers добавляют свои теги).
5. `os.path.islink()` — «True if path refers to an existing
   directory entry that is a symbolic link» — на Windows истинно
   только для SYMLINK-тега (источник 3.11: `S_ISLNK(lstat().st_mode)`);
   junction/mount point НЕ различает.
6. `os.path.isdir()` — следует ссылкам (документировано, §2.A).

**Вывод (§4.6 ТЗ R3-B):** Python 3.11 на Windows предоставляет
ДОСТАТОЧНЫЙ и ДОКУМЕНТИРОВАННЫЙ механизм детекции всех релевантных
случаев (`os.lstat` + `st_reparse_tag` + `stat.S_ISLNK`) — STOP не
потребовался; гарантия не выдумана, ограничений не скрывает (§6).

## 4. API-ГАРАНТИИ И ОГРАНИЧЕНИЯ (§11.6)

Гарантии: только документированные API модулей `os`/`stat`
(`os.lstat`, `st_reparse_tag`, `stat.S_ISLNK`); никаких сторонних
зависимостей; никакого нового WinAPI-адаптера; вызова
`GetVolumeInformation` в R3 по-прежнему нет (структурный негативный
тест зелёный); контракт R2 не изменён; NTFS-проверка — исключительно
`ensure_ntfs_volume` R2 (существующий тест
`test_ntfs_checked_through_r2_exactly_once` зелёный).

Честные ограничения (задокументированы в шапках root.py/initialize.py,
без claims):

1. **TOCTOU не закрываем в рамках R3-B**: компонентная проверка НЕ
   атомарна; полная атомарность требует reparse-aware открытия
   дескрипторов на уровне WinAPI (FILE_FLAG_OPEN_REPARSE_POINT и
   родственная логика) — вне области R3-B (§6 ТЗ: без новых
   WinAPI-адаптеров и дублирования R2). Окно гонки
   проверка→создание ОГРАНИЧЕНО повторной проверкой после создания
   каждого каталога и полной проверкой перед записью паспорта:
   подмена обнаруживается до записи паспорта, отказ типизирован,
   артефакты сохраняются как есть (§6.3) — никакой очистки/отката/
   повтора/альтернативного пути.
2. **Переадресация уровня БУКВЫ ДИСКА (subst, сетевые буквы) не
   обнаруживается**: детекция требует QueryDosDevice (WinAPI) — вне
   области R3-B; зафиксировано как ограничение, НЕ гарантия.
3. **Реальная точка монтирования тома** требует отдельного тома —
   создание в тестах невозможно; тег совпадает с junction
   (MOUNT_POINT) — механизм покрыт seam-инъекцией тега и
   Windows-junction тестами; владельческая проверка — на
   конфигурации с двумя томами.
4. Namespace durability — по-прежнему **UNPROVEN (U9)**: R3-B её не
   касается и не заявляет (решение владельца Q5, R8-B).

## 5. ИСПРАВЛЕНИЕ (§11.3, §11.4) — 4 ПРОИЗВОДСТВЕННЫХ ФАЙЛА

**1) `durable_persistence/storage/errors.py`** — добавлен класс
`PathRedirectionError(InvalidPathError)`: компонент пути хранения
является symlink/junction/точкой монтирования/иным reparse-объектом.
Иерархия типизированная: `PathRedirectionError` → `InvalidPathError`
→ `StorageError` → `PersistenceError` (базовый класс persistence-слоя
H7.6); существующие классы НЕ изменяются (текстовое расширение
перечня причин в docstring `InvalidPathError`); `errors.py` добавлен
в `__all__`; `storage/__init__.py` НЕ изменялся (прецедент R3-A:
`StorageRootConstructionError` также не экспортируется через
пакетный `__init__`).

**2) `durable_persistence/storage/root.py`** — добавлен
`ensure_no_path_redirection(root_path, *, relative_parts=())`:

* проверяет ЛЮБОЕ имя компонента, которое код ФАКТИЧЕСКИ адресует:
  Windows-канонические префиксы корня (ntpath.join от drive-корня,
  лексически, без обращений к CWD), корень как задан, и все префиксы
  каждого нормативного подкаталога из `relative_parts` (накопление
  тем же `os.path.join`, которым операции адресуют их на платформе);
  дедупликация с сохранением порядка;
* на каждый путь: `os.lstat` → `FileNotFoundError` (компонент
  отсутствует — пройти его нельзя) — пропуск; `ValueError`
  (NUL/недопустимые символы) — `InvalidPathError`; прочий `OSError` —
  fail-closed `PathUnavailableError`;
* отказ: `stat.S_ISLNK(st_mode)` ИЛИ `st_reparse_tag != 0`
  (`getattr(st, "st_reparse_tag", 0)` — на Windows атрибут
  документирован с 3.8; POSIX-ветка через `S_ISLNK`) —
  `PathRedirectionError`;
* порядок проверок `from_path()` (документирован в docstring):
  1. тип/непустота; 2. ЯВНЫЙ drive (лексически, R2-B контракт);
  3. ЯВНЫЙ корень (`ntpath.isabs`); 4. **граница reparse-объектов
  (R3-B)**; 5. NTFS-проверка тома через R2 (неизменна). Отказ на
  шаге 4 возникает ДО вызова R2 API (проверено тестом:
  `fake_api.sequence() == []`), переадресованный путь не доходит до
  NTFS-проверки по лексическому drive-корню.

**3) `durable_persistence/storage/initialize.py`** — после создания
КАЖДОГО каталога раскладки — `ensure_no_path_redirection(root.path,
relative_parts=(parts,))`; полная проверка корня и ВСЕХ шести
нормативных каталогов непосредственно ПЕРЕД записью паспорта.
Существующие шаги/порядок/типизация НЕ изменены; отказ в границе —
типизированный, частичные артефакты сохраняются как есть (§6.3),
никакой очистки/отката.

**4) `durable_persistence/storage/discovery.py`** — после проверки
записей корня и ДО любых `isdir`/`listdir`/чтений нормативных
каталогов — `ensure_no_path_redirection(root.path,
relative_parts=tuple(STORAGE_LAYOUT_DIRECTORIES))` (journals + три
журнала, metadata, snapshots). Отсутствующие каталоги пропускаются
проверкой и обрабатываются нормативным путём ниже (частичная
инициализация — прежний отказ); discovery по-прежнему только читает
и проверяет.

**Не изменялось:** `durable_persistence/platform/**` (R2 — 0 файлов),
`verification/h7_6_r2/**` (R2 тесты — 0 файлов), H2 validators,
Stage 0 документы, корневой `SHA256_MANIFEST.txt`,
`storage/__init__.py`, `format_manifest.py` (R3-A контракт версии
не затронут), R3-A конструктор-гейт и иммутабельность StorageRoot
(дефектов не продемонстрировано — правка не требовалась,
ТЗ R3-B §6).

## 6. ТЕСТЫ ПРАВКИ — 37 НОВЫХ (§8 ТЗ; §11.7)

Новый файл `verification/h7_6_r3/test_reparse_boundary.py`.
Три уровня проверки (ТЗ §8: Linux-fake НЕ заменяет реального
Windows-поведения):

**Уровень 1 — РЕАЛЬНЫЕ POSIX-ссылки** (класс
`TestRealSymlinkRejectionPosix`, 9 тестов + `TestRaceSubstitutionDeterministic`,
2 теста; на Windows-хосте SKIP с причиной POSIX_REAL_SYMLINK_ONLY):
реальные `os.symlink`-объекты на реальной ФС. Покрытие пунктов ТЗ
§8: 1 (корень-ссылка: from_path/init/discovery), 2 (родительский
компонент-ссылка через Windows-канонический префикс ntpath), 5
(нормативный каталог-ссылка, включая вложенный
journals/execution_journal), 9 (обычные пути принимаются), 10
(discovery не следует переадресации — тип отказа доказывает отказ ДО
чтения через ссылку), 11 (init не создаёт данные вне корня), 12
(отказ не изменяет артефакты — снимок дерева до/после).

**Уровень 2 — SEAM-инъекция документированной Windows-семантики**
(класс `TestSeamInjectedReparseTags`, 12 тестов + unit-класс
`TestAuditHelperUnit`, 6 тестов; платформонезависимо): подмена
`os.lstat` (fault-injection seam в духе FakeWindowsApi R2) возвращает
документированную структуру stat-результата с тегами
IO_REPARSE_TAG_MOUNT_POINT (0xA0000003 — junction И точка
монтирования), IO_REPARSE_TAG_SYMLINK (0xA000000C),
IO_REPARSE_TAG_APPEXECLINK (0x8000001B), IO_REPARSE_TAG_CLOUD_1
(0x9000001A — «неожиданный» фильтр-драйверный тег). Покрытие пунктов
ТЗ §8: 3, 4, 6, 7, 8 (объект переадресации отклоняется независимо от
цели — детекция по самому компоненту), 9, 10; порядок отказов
(до R2 API), иерархия ошибок, NUL-путь, OSError-недоступность,
дедупликация инспекций.

**Уровень 3 — РЕАЛЬНЫЙ WINDOWS** (класс `TestRealWindowsReparseBoundary`,
8 тестов, маркер `windows_integration`, skipif `os.name != "nt"` с
причиной REAL_WINDOWS_ONLY): настоящие junction (`cmd /c mklink /J`
— документированная непривилегированная операция; stdlib не умеет
создавать junction — выбор subprocess для фикстур теста вынесен в
шапку файла и в настоящий отчёт для владельческого аудита),
настоящие symlink (`os.symlink`, при отсутствии привилегии — SKIP с
явной причиной SYMLINK_PRIVILEGE_UNAVAILABLE), реальная NTFS-проверка
(при не-NTFS томе — SKIP STORAGE_VOLUME_NOT_ALLOWED). Покрытие
пунктов ТЗ §8: 1, 3, 4, 5, 6, 8 (junction на другой локальный том;
при отсутствии второго тома — SKIP
SECOND_LOCAL_VOLUME_UNAVAILABLE), 9 + премиса платформы (lstat-теги
реальных объектов; islink НЕ видит junction; isdir проходит junction).
**НА СРЕДЕ ИСПОЛНИТЕЛЯ (Linux) ЭТИ 8 ТЕСТОВ НЕ ЗАПУСКАЛИСЬ — статус
NOT RUN, НЕ PASS** (ТЗ §8); исполнение — прогон владельца на
Windows + локальная NTFS.

Существующие 186 тестов R3 и 113 тестов R2 НЕ изменялись и остались
зелёными.

## 7. РЕГРЕССИЯ (§9 ТЗ; §11.8)

Среда исполнителя (изолированная): **Linux**; **Python 3.12.16**;
**pytest 9.0.2**. Нормативная Windows-приёмка — прогон владельца
(py -3.11) — исполнителем НЕ выполнялась и НЕ заявляется.

Команда-гейт (ТЗ §9, дословно):

```
python -m pytest verification/h7_6_r3 verification/h7_6_r2 -q
```

| Набор | До правки (HEAD `9ab1385d…`) | После правки (R3-B) |
|---|---|---|
| `verification/h7_6_r3` | 185 passed, 1 skipped | **214 passed, 9 skipped** |
| `verification/h7_6_r2` | 104 passed, 9 skipped | 104 passed, 9 skipped |
| **Итого** | 289 passed, 10 skipped, 0 failed | **318 passed, 18 skipped, 0 failed** |

Прирост R3: **+37** (186 → 223 collected) — ровно новые тесты правки:
29 исполняются на среде исполнителя (Linux) + 8 помечены
windows_integration и на Linux SKIP (причина REAL_WINDOWS_ONLY —
«NOT RUN, не PASS», ТЗ §8). Состав R2 не изменился (104+9 — как в
поставке R2-B; Windows-приёмка R2 владельца не пересматривалась).

Пояснение пересчёта нормативного состава R3 (ТЗ §9: «Do not alter
the previous R3 test counts … without explaining»): 186 (R3-A) →
223 (R3-B) = +37 новых тестов §6; ожидаемый Windows-состав владельца:
R3 223 collected, из них 11 POSIX-гейтовых SKIP на Windows
(9 TestRealSymlinkRejectionPosix + 2 TestRaceSubstitutionDeterministic
— их место занимают 8 real-Windows тестов класса
TestRealWindowsReparseBoundary, исполняемых на Windows) + 1
real-Windows тест уровня R3-A; R2 113. Ожидаемый итог владельца на
Windows + локальная NTFS: **325 runnable** (318 Linux-исполняемых + 8
Windows-only − 1 POSIX-замещение), возможны дополнительные SKIP по
privilege/volume с явными причинами (не считаются отказами).

**Полный защищённый регрессионный набор** (весь репозиторий):

* 5 путей имеют ошибки СБОРА на чистом HEAD `9ab1385d…` (проверено
  `git stash`: ошибки воспроизводятся ДО правки — исторические
  наборы стадий требуют собственного контекста запуска; к R3-B
  отношения не имеют): `Samsung_V4_STAGE_H3/…/test_f_isolation.py`,
  `signal_interpretation/tests/test_c_idempotency.py`,
  `signal_interpretation/tests/test_d_reset_isolation.py`,
  `virtual_position/tests/test_group_g_boundaries_ast.py`,
  `candidate` (ModuleNotFoundError: No module named 'main').
* Полный прогон без этих 5 путей:
  - чистый HEAD `9ab1385d…`: **5 failed / 1819 passed / 11 skipped**;
  - HEAD + R3-B: **5 failed / 1848 passed / 19 skipped** (+28 passed,
    +8 skipped — ровно новые тесты правки; один прогон показал
    одноразовый отказ
    `runtime_orchestration/…/test_scenario_67_…`, не
    воспроизведённый в двух контролируемых повторах: изоляция +
    повтор — PASS; классифицирован как флак полный-контекста, не
    связанный с правкой);
  - состав 5 отказов ИДЕНТИЧЕН на обоих состояниях — все в
    `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests/`
    (test_d_passports::test_param_change_changes_config_hash,
    test_g_safety × 4); в ИЗОЛЯЦИИ на ОБОИХ состояниях — PASS
    (15 passed) — предсуществующий артефакт контекста полного
    прогона (загрязнение состояния между наборами), НЕ регрессия
    R3-B.
* Вывод: R3-B не вносит НИ ОДНОГО нового отказа в полный набор;
  результат полного набора после правки эквивалентен базовому с
  точностью до +37 новых тестов правки.

## 8. ФАЙЛЫ ПРАВКИ И ИХ SHA-256 (§11.3)

ZIP правки: `SAMSUNG_V4_H7_6_R3_CORRECTION_B.zip` — распаковывается
непосредственно в корень репозитория (без вложенной папки), не
содержит `.git`, `__pycache__`, `.pytest_cache`, временных файлов.
Состав: 4 изменённых файла + 1 новый тест-файл = 5 файлов.
Настоящий отчёт в ZIP не включён (самореферентность невозможна —
прецедент R3-A §8).

| # | Файл | Старый SHA-256 (HEAD `9ab1385d…`) | Новый SHA-256 (Correction R3-B) |
|---|------|-----------------------------------|--------------------------------|
| 1 | `durable_persistence/storage/errors.py` | `04e44ff883b1a85a9f6dbca09bedcd359e91a0738d2915a79063489696481d79` | `0e5ecb1e0cf1c62ea373d7476c4515b35e9388b0f41617d8bea67d9edbd5c100` |
| 2 | `durable_persistence/storage/root.py` | `0ead77ee18ab9ac06a9bef5c55e62da4f6d3a02b06be5bf32259068636300b6d` | `ac323d71c8a3f2c80b93144fcca48df5eb1ca5840a2224498b491ad235226886` |
| 3 | `durable_persistence/storage/initialize.py` | `2ee798ce70f5e70a5983256bac87f83ea1eadbbf396751667724d8874601b4af` | `9cb5372b1eee31cd1773a01ceb8c740dff8f5e5b2777524725b5e13a5a328260` |
| 4 | `durable_persistence/storage/discovery.py` | `a999d76d4c1f89de394c8a65cf46aac6257c483b2e1d54b27ef100a92d8791d0` | `aa1b55b2d66c5ed8ef4eed001fda1b75d47f8425403df0ffb7d411b196f9d1bf` |
| 5 | `verification/h7_6_r3/test_reparse_boundary.py` | — (новый файл) | `29dc8e7ea506c4bb7dcd3b107636ba4de3a035bd786d5ecfe99a45fb6ea1c966` |

Старый SHA-256 `root.py` (строка 2) совпадает с «новым» значением
таблицы §8 отчёта R3-A — перекрёстная сверка поставок R3-A ↔ R3-B
сошлась. Диффы: root.py +159/−3, initialize.py +53/−4, discovery.py
+48/−6, errors.py +34/−2 (git diff --stat: 280 insertions,
14 deletions).

Учёт файлов R3-поставки после правки (base `e4ba9c58…`): 15 (R3 +
R3-A) + 2 новых (`test_reparse_boundary.py`, настоящий отчёт) =
**17 файлов**; `R3_AUDIT_REPORT.md` не изменялся (счётчики прежних
прогонов в нём относятся к своим поставкам; эволюция счётчиков
объяснена здесь, §7 — ТЗ §9).

## 9. SHA-256 ЗАЩИЩЁННОЙ ПОВЕРХНОСТИ (§10 ТЗ; §11.9)

Полный снимок всех **850** отслеживаемых файлов ДО и ПОСЛЕ правки:

* **850 → 850 файлов; 4 changed / 846 unchanged / 0 missing**;
* изменённые — ровно 4 файла из §8 (область правки);
* **R2 byte-identical**: `durable_persistence/platform/**` (6 файлов),
  `durable_persistence/__init__.py`, `verification/h7_6_r2/**`
  (9 файлов) — 0 изменений;
* **Stage 0 byte-identical**: `01_DOCUMENTATION/**` — 0 изменений;
* **H2 byte-identical**: `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/**`
  — 0 изменений;
* **предыдущие стадии H7.6 byte-identical**: все прочие пакеты
  (audit_ledger, decision_engine, decision_stream, execution_audit_glue,
  risk_gate, runtime_orchestration, signal_interpretation,
  virtual_execution, virtual_position, candidate) — 0 изменений;
* корневой `SHA256_MANIFEST.txt` — без изменений (все его записи
  входят в 846 неизменённых); никакой нормализации переводов строк
  защищённых файлов не выполнялось (сверка байт-в-байт);
* незатреканный новый файл правки — `test_reparse_boundary.py`
  (§8 строка 5); `__pycache__`/`.pytest_cache` в поставку не
  входят.

## 10. ПОДТВЕРЖДЕНИЯ (§11.10, §11.11)

* **R2 не тронут**: см. §9 — platform/** и тесты R2 байт-идентичны;
  альтернативная NTFS-проверка не добавлена; отдельного
  WinAPI-адаптера нет; `test_ntfs_checked_through_r2_exactly_once`
  зелёный; зависимость storage → platform однонаправленная
  (негативный структурный тест зелёный).
* **R4–R9 остаются нереализованными**: негативный структурный/
  поведенческий набор R3 зелёный (ровно 6 production-модулей;
  запрещённые токены/каталоги/автоматические действия отсутствуют);
  в правке нет журналов, replay, recovery, witness, retention,
  rotation, подтверждений, брокерских поверхностей; namespace
  durability не заявляется (U9 UNPROVEN, §4 п.4).
* **Стратегическая логика не изменена**: правка ограничена границей
  пути хранения (4 production-файла + тесты); торговые пороги,
  фильтры, стратегия, исполнение не затронуты.
* **commit/push/PR/merge/изменение истории не выполнялись**;
  поставка — ZIP.

## 11. ОГРАНИЧЕНИЯ И ЧЕСТНАЯ ГРАНИЦА (§11.12)

1. Windows-интеграция правки исполнителем НЕ исполнялась (Linux):
   8 real-Windows тестов — **NOT RUN**; junction/mount-point-семантика
   на реальном Windows подтверждается прогоном владельца. Linux-уровень
   подтверждён РЕАЛЬНЫМИ symlink-тестами и seam-инъекцией
   ДОКУМЕНТИРОВАННОЙ Windows-семантики тегов (fake-уровень честно
   помечен как не-замена реального Windows-поведения).
2. TOCTOU: компонентная проверка не атомарна; окно ограничено
   пост-проверками инициализации; полная атомарность требует WinAPI
   (вне области R3-B) — см. §4 п.1.
3. Переадресация уровня буквы диска (subst/сетевые буквы) не
   обнаруживается без QueryDosDevice — ограничение, не гарантия.
4. Реальная volume mount point и конфигурация с двумя томами —
   владельческая проверка (тег MOUNT_POINT общий с junction;
   seam-инъекция покрывает механизм).
5. Namespace durability — UNPROVEN (U9), R3-B не закрывает и не
   заявляет.
6. `subprocess` в Windows-тестовом классе — ТОЛЬКО фикстура создания
   junction (mklink /J); production-код не затрагивается; выбор
   вынесен на владельческий аудит (§6 шапки тест-файла).

## 12. СТАТУС (§11.13)

```
CORRECTION R3-B READY FOR OWNER AUDIT — R3 NOT ACCEPTED.
```

* Правка завершена на стороне исполнителя (Linux); вопрос аудита
  владельца подтверждён, воспроизведён и устранён fail-closed;
  29 новых тестов исполнены, 8 real-Windows тестов NOT RUN;
  регрессия-гейт 318/18/0; защищённая поверхность байт-неизменна
  (4 intended / 846 unchanged / 0 missing).
* **Коррекция НЕ принята** — ожидает аудита владельца.
  Windows-приёмка не повторялась (по ТЗ R3-B: до верификации правки
  владельцем). После верификации нормативная команда приёмки
  владельца: `py -3.11 -m pytest verification/h7_6_r3
  verification/h7_6_r2 -q` на Windows + локальная NTFS (ожидаемый
  состав — §7).
* Исполнитель останавливается и ожидает вердикта владельца. R4 не
  начинается.
