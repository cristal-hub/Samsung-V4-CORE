# SAMSUNG V4 CORE — H7.6 — R3 — FINAL AUDIT REPORT
# verification/h7_6_r3/R3_AUDIT_REPORT.md
# Этап: R3 — Storage Initialization & Discovery
# (StorageRoot / storage_format.json / INITIALIZE_NEW / Discovery)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 / R3 (второй программный этап H7.6)
**Base commit:** `e4ba9c583d3bc2b28551a34695d7b81c89866abf` (= HEAD
`main` после коррекции R2-B; рабочая копия чистая — проверено
`git status --porcelain` после перепровижининга: пусто).
**Авторизация:** владелец явно разрешил R3 после ратификации
архитектурных решений Q1–Q6. Разрешение касается ТОЛЬКО R3;
R4–R9 не разрешены.
**Дата отчёта:** 2026-12-09 (фактическая дата поставки; часовой
пояс Europe/Moscow).
**Правка R3-A (2026-12-10):** применена по результатам независимого
аудита владельца GitHub HEAD `5fdee4d2db147eacc3d33a6dc3218f8eb13cb834`.
Числа и таблицы настоящего отчёта соответствуют исходной поставке
R3 (HEAD `5fdee4d…`), кроме мест, где оговорено иное: правки §3,
§14, §15 и отдельный отчёт
`verification/h7_6_r3/R3-A_CORRECTION_AUDIT_REPORT.md`.
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.

---

## 0. РЕЗУЛЬТАТ (STATUS)

```
R3 IMPLEMENTED (EXECUTOR SIDE, LINUX) — STORAGE INITIALIZATION &
DISCOVERY FAIL-CLOSED LAYER COMPLETE — 260 PASSED / 10 SKIPPED (2
INTERPRETERS, IDENTICAL) — NTFS VIA R2 ONLY — MANIFEST = NORMATIVE
STAGE 0 §3.4 SCHEMA, H2 STAMP ALGORITHM — INIT ONLY BY EXPLICIT
INITIALIZE_NEW — RE-INIT BLOCKED — PARTIAL INIT NOT MASKED —
DISCOVERY READ-ONLY — NO AUTO-FALLBACK — NO AUTO-DELETE —
PROTECTED PACKAGES UNCHANGED (819 FILES: 0 CHANGED / 0 MISSING;
ROOT MANIFEST 42/42 OK) — R2 UNTOUCHED — R4–R9 NOT IMPLEMENTED —
NO DURABILITY OVERCLAIMS — WINDOWS ACCEPTANCE BY OWNER PENDING
```

**Явная граница проверки (ТЗ R3 §10, §13).** Исполнение тестов
выполнено в изолированной Linux-среде исполнителя (Python 3.12.16
и контрольный прогон 3.13.5; pytest 9.0.2 / 9.2.0). Тесты,
требующие РЕАЛЬНОГО Windows API (9 тестов набора R2 с маркером
`windows_integration` и 1 тест набора R3), в этой среде НЕ
исполнялись — они помечены `skip` с явной причиной
`REAL_WINDOWS_ONLY` и подлежат исполнению владельцем на Windows +
локальной NTFS командой:

```powershell
py -3.11 -m pytest verification/h7_6_r3 verification/h7_6_r2 -q
```

**R3 НЕ считается принятым** до реального Windows-прогона
владельца (ТЗ R3 §12: «Windows + локальная NTFS проверены
владельцем»).

---

## 1. BASE COMMIT И ПЕРЕПРОВИЖИНИНГ (п.13.1 ТЗ)

Среда исполнителя перезапускалась между этапами; репозиторий
восстановлен клонированием канонического источника
`cristal-hub/Samsung-V4-CORE`.

* Клонированный HEAD: `e4ba9c583d3bc2b28551a34695d7b81c89866abf`
  — совпадает с зафиксированной в ТЗ коррекцией R2-B.
* История подтверждена: `2fd9964` (base R2) → `b8f8515` (R2) →
  `053c029` (R2-A) → `e4ba9c5` (R2-B).
* `git status --porcelain`: пусто (чистое дерево).
* Защищённая поверхность сверена с after-списком R2-B (819
  файлов): **0 missing, 0 changed**; корневой
  `SHA256_MANIFEST.txt` (42 записи): **42/42 OK**. Файлы
  поверхности R2 (7 production + 8 verification, вне 819-списка)
  сверены байт-в-байт с поставками R2/R2-A/R2-B — идентичны.

Примечание: вспомогательный скрипт исполнителя печатает
«BASELINE: FAILED» из-за того, что в качестве «extra» учитывает
ожидаемые файлы R2 и новые файлы R3; значимые числа — 0 missing /
0 changed / 42/42. Это ограничение скрипта, не отклонение
поставки.

## 2. FINAL HEAD (п.13.2)

`git rev-parse HEAD` = `e4ba9c583d3bc2b28551a34695d7b81c89866abf`
— НЕ изменён: commit/push/PR не выполнялись (ТЗ R3 §14). Поставка
передаётся ZIP-архивом, накладываемым поверх base commit.

## 3. СПИСОК ИЗМЕНЁННЫХ ФАЙЛОВ (п.13.3)

Изменённых (модифицированных/удалённых) файлов **НЕТ**. Добавлены
**14 новых файлов** — фактический diff GitHub base `e4ba9c58…` →
HEAD `5fdee4d2…`: **14 added, 0 modified, 0 deleted** (сверено с
независимым аудитом владельца, правка R3-A п.3). Состав: 13
production/test артефактов (таблица ниже) и 14-й файл — сам
настоящий отчёт (`verification/h7_6_r3/R3_AUDIT_REPORT.md`).

| # | Файл | SHA-256 |
|---|------|---------|
| 1 | `durable_persistence/storage/__init__.py` | `edbeee95bc6577db22dd23b843d5616d1eb2006ca46289a6bc0ba6fd99991f73` |
| 2 | `durable_persistence/storage/root.py` | `5892054604f54fca02bcefb247746ab3be4b2aa3550caf7d146a4263bb235630` |
| 3 | `durable_persistence/storage/format_manifest.py` | `5f786d3c2cf1cda2bdc9d7e0fd93be4584de265cec2d0d20fffa91f35d02ba11` |
| 4 | `durable_persistence/storage/initialize.py` | `2ee798ce70f5e70a5983256bac87f83ea1eadbbf396751667724d8874601b4af` |
| 5 | `durable_persistence/storage/discovery.py` | `a999d76d4c1f89de394c8a65cf46aac6257c483b2e1d54b27ef100a92d8791d0` |
| 6 | `durable_persistence/storage/errors.py` | `04e44ff883b1a85a9f6dbca09bedcd359e91a0738d2915a79063489696481d79` |
| 7 | `verification/h7_6_r3/__init__.py` | `8465397590700201e08dc73a67cf4072aa98f13ea6d2b967f21f0c6c0ea84e83` |
| 8 | `verification/h7_6_r3/conftest.py` | `abd8b532e27798e7ddd37da22df598cb1cd22c54cee21640110e786129bb80a2` |
| 9 | `verification/h7_6_r3/test_storage_root.py` | `392f4474c1362fa8f37741f7cf2a889c421d3c9d5a75971a8beb82a3b40ec0a5` |
| 10 | `verification/h7_6_r3/test_format_manifest.py` | `d66e7558907fd3733f687d52dc28432c4746e0ee35294532bdedc5a39c414189` |
| 11 | `verification/h7_6_r3/test_initialization.py` | `5c5aa10b7845c784df1a025a475cc06200f5475bd7caeb36b7f305ae7c8a593c` |
| 12 | `verification/h7_6_r3/test_discovery.py` | `440af483e8dcfd2c0a86ca08aa4e2b34835ce9fe7dd4e2c2de4219bf55fc5de5` |
| 13 | `verification/h7_6_r3/test_negative_constraints.py` | `f725283dec88c90823b92790be37697ec506ae9f6b82a0b857f960c061bc6847` |

Пояснение состава (правка R3-A, подтверждено фактическим
диффом GitHub): приведённые 13 строк — production/test артефакты
поставки R3; четырнадцатый файл — сам настоящий отчёт, добавленный
после вычисления таблицы, поэтому его SHA-256 в таблицу не входит
(самореферентность невозможна, прецедент корневого манифеста).
Значения SHA-256 в таблице соответствуют исходной поставке R3
(HEAD `5fdee4d2…`); файлы, пересмотренные правкой R3-A
(format_manifest.py, root.py, test_format_manifest.py,
test_storage_root.py), получают новые SHA-256, приведённые в
отчёте правки `verification/h7_6_r3/R3-A_CORRECTION_AUDIT_REPORT.md`.

## 4. ОБОСНОВАНИЕ КАЖДОГО НОВОГО ФАЙЛА (п.13.4)

**Production (компактная структура ТЗ R3 §3, ровно 6 модулей):**

1. `durable_persistence/storage/errors.py` — типизированная
   иерархия ошибок R3 (ТЗ §4.1) на базовом классе R2
   `PersistenceError` (расширение, не модификация R2). Различает:
   некорректный путь, неподдерживаемый том, отсутствие корня,
   недоступность пути, конфликт артефактов (включая повторную
   инициализацию), отказ операции по метке, отказ записи паспорта,
   ошибки обнаружения (отсутствие/повреждение паспорта, несовпадение
   штампа, несовместимая версия, повреждённая структура).
2. `durable_persistence/storage/root.py` — модель `StorageRoot`
   (ТЗ §4): единственный вход `StorageRoot.from_path()`; проверка
   тома ТОЛЬКО через R2 (`volume_root_for` + `ensure_ntfs_volume`);
   требование явного диска И явного корня пути (drive-relative
   форма `C:storage` отклоняется для идентичности хранилища, при
   этом том-контракт R2 не изменяется — проверено тестом);
   отсутствие CWD-зависимости; модель без торговых действий.
3. `durable_persistence/storage/format_manifest.py` — паспорт
   `storage_format.json`: нормативная схема Stage 0 §3.4 (решение
   владельца Q1: без storage_id/platform/filesystem/mode/
   ack_protocol), канонизация и штамп — нормативный слой H2
   (`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators`; решение
   владельца Q6), строгий разбор (UTF-8, запрет NaN/Infinity,
   запрет дубликатов ключей, запрет не-объектов), строгая валидация
   (точный набор ключей; версия РАНЬШЕ содержательных проверок —
   SCHEMA_VERSIONING §2), константы нормативной раскладки §3.1.
4. `durable_persistence/storage/initialize.py` — операция
   `init_storage(directory, *, mode, api=None)` с обязательной
   явной меткой `INITIALIZE_NEW` (ТЗ §6.1 п.7); предварительные
   проверки §6.1 (путь, том через R2, пустой/несуществующий корень,
   отсутствие известных и неизвестных артефактов); создание полной
   нормативной раскладки каталогов ровно один раз (решение
   владельца Q2); запись паспорта ТОЛЬКО через R2
   `durable_write_once` (CREATE_NEW write-once блокирует перезапись
   и гонку создателей); семантика частичной инициализации §6.3
   (без отката, без очистки, без повтора).
5. `durable_persistence/storage/discovery.py` — операция
   `discover_storage(directory, *, api=None)` (ТЗ §7): только
   чтение и проверка; fail-closed на каждой неоднозначности;
   структурная инспекция ограничена корнем и каталогом `journals`
   (содержимое журналов/metadata/snapshots — семантика R4–R5);
   нулевые побочные записи (проверено побайтово).
6. `durable_persistence/storage/__init__.py` — публичный API пакета
   и явная фиксация границ R3 (импорт не выполняет действий с ФС;
   будущего функционала нет и не имитируется).

**Verification:**

7. `verification/h7_6_r3/__init__.py` — маркер тестового пакета.
8. `verification/h7_6_r3/conftest.py` — bootstrap sys.path;
   маркеры `h7_6_r3`/`windows_integration`; ПЕРЕИСПОЛЬЗОВАНИЕ
   fault-injection seam R2: `FakeWindowsApi` загружается importlib
   из файла `verification/h7_6_r2/conftest.py` (тот же
   файл-источник, нулевой дрейф); fixture `storage_scope` —
   изоляция рабочей каталог-точки теста в `tmp_path` с
   детерминированными Windows-стиль именами.
9–13. Пять тестовых файлов по разделам ТЗ §10.1–10.5 (см. §9
настоящего отчёта).

## 5. ОПИСАНИЕ STORAGEROOT (п.13.5)

`StorageRoot` — неизменяемая модель проверенного корня: атрибуты
`path` (ntpath.normpath исходной строки; явный диск + явный корень),
`volume_root` (`"X:\\"`), `file_system` (`"NTFS"`). Свойства контракта:

* путь определён явно аргументом; рабочая каталог-точка процесса не
  используется (проверено тестом под двумя разными CWD и
  AST-сканом отсутствия `getcwd`/`abspath(` в production);
* том проверен через существующий R2 API ровно один раз
  (`fake_api.sequence() == ["get_volume_information_w"]`);
* сетевые (UNC), extended/device (`\\?\`, `\\.\`), бездисковые и
  drive-relative пути отклоняются `InvalidPathError`;
* не-NTFS тома отклоняются `UnsupportedVolumeError`;
* отказ API тома → `PathUnavailableError` (причина R2 сохранена);
* ошибки R2 отображаются в типизированные ошибки R3 по `step`
  (`volume_root`/`ntfs_check`/`volume_information`) без ослабления
  отказа.

## 6. ОПИСАНИЕ СХЕМЫ storage_format.json (п.13.6)

Схема — ИСКЛЮЧИТЕЛЬНО нормативная (Stage 0 `STORAGE_DESIGN.md`
§3.4; решения владельца Q1/Q3):

```json
{
  "storage_schema_version": 1,
  "journal_ids": ["EXECUTION_JOURNAL", "POSITION_JOURNAL",
                  "AUDIT_JOURNAL"],
  "flush_order": ["EXECUTION_JOURNAL", "POSITION_JOURNAL",
                  "AUDIT_JOURNAL"],
  "stamp_algorithm": "content_sha256 (H2 validators.persistence)",
  "canonicalizer": "validators.canonical.canonical_json",
  "storage_created_at_utc": "<ISO-8601 UTC, суффикс Z; вне identity>",
  "content_sha256": "<64 hex>"
}
```

* Кодирование: канонический JSON (`canonical_json` слоя H2:
  `sort_keys`, компактные разделители, `ensure_ascii`,
  `allow_nan=False` с предварительной `validate_json_value`) +
  `"\n"`, UTF-8. Байт-равенство с конвенцией H2 проверено тестом.
* Штамп: `stamp_document`/`verify_document_stamp` слоя H2 —
  SHA-256 канонического JSON документа БЕЗ поля `content_sha256`;
  строго по нормативному алгоритму (Q6), канонизатор не копирован.
* `storage_created_at_utc` валидируется нормативным
  `require_iso_utc` слоя H2; генерируется в формате
  `YYYY-MM-DDTHH:MM:SSZ` (секундная точность).
* Строгая проверка: точный набор из 7 ключей (без пропусков и
  неизвестных полей); типы строгие (`bool` для версии отклоняется);
  версия РАНЬШЕ содержательных проверок; `SUPPORTED_STORAGE_SCHEMA_VERSION = 1`;
  значение версии ≤ 0 или не-целое — повреждение; выше поддерживаемой —
  несовместимая версия без best-effort интерпретации.
* Паспорт — описание формата, НЕ журнал состояния: позиций, ордеров,
  fills, состояния стратегии, результатов восстановления в нём нет.

## 7. ОПИСАНИЕ INITIALIZE_NEW (п.13.7)

`init_storage(directory, *, mode, api=None)`; `mode` — обязательный
keyword-only аргумент, равный константе `INITIALIZE_NEW`
("INITIALIZE_NEW"). Порядок:

1. метка операции (отказ `OperationModeError` ДО любых побочных
   действий — проверено: ни одного вызова API);
2. путь и том через `StorageRoot.from_path` (R2);
3. состояние корня: не существует ИЛИ пустой каталог; любая запись —
   `AlreadyInitializedError` (при наличии паспорта) либо
   `ArtifactConflictError` (иные известные/неизвестные артефакты);
   корень-файл — `ArtifactConflictError`; артефакты не изменяются;
4. раскладка Stage 0 §3.1 ровно один раз (`os.makedirs` без
   пересоздания; гонка — `ArtifactConflictError`);
5. паспорт по схеме §3.4 со штампом H2;
6. запись через `durable_write_once(root, "storage_format.json", …)`
   — нормативная последовательность CREATE_NEW → WriteFile →
   FlushFileBuffers → CloseHandle; `WriteOnceViolationError`
   (включая гонку создателей) → `AlreadyInitializedError`;
   IO-отказ → `ManifestWriteError`.

Частичная инициализация (§6.3): созданные каталоги и частичный файл
сохраняются как есть; автоматического повтора нет
(`create_calls == 1` во всех отказных сценариях); автоматической
очистки нет; последующий вызов обнаруживает конфликт и отказывает
(проверено тестами). Права каталогов не изменяются (рекомендация
владельцу 0700/0600 — Stage 0 §3.1).

## 8. ОПИСАНИЕ DISCOVERY (п.13.8)

`discover_storage(directory, *, api=None)` — только чтение и
проверка. Шаги: том через R2 → существование/тип корня → наличие
паспорта → допустимые записи корня → наличие и тип нормативных
каталогов → допустимые записи `journals` → строгая проверка
паспорта (версия → штамп → значения). Возвращает `DiscoveredStorage`
(корень, версия, метка, копия документа). Гарантии: нулевые побочные
записи (побайтовое сравнение состояния дерева до/после во всех
сценариях, включая отказные); никакой автоматический INITIALIZE_NEW;
никакого исправления/удаления/переименования; никакого выбора
другого пути; после discovery повторная инициализация по-прежнему
отказывает.

## 9. ТАБЛИЦА FAIL-CLOSED СЦЕНАРИЕВ (п.13.9)

| Сценарий | Ошибка | Тест |
|---|---|---|
| не-string/пустой путь | `InvalidPathError` | test_storage_root |
| путь без явного диска (`/unix/...`, `relative\...`) | `InvalidPathError` | test_storage_root |
| UNC/сетевой путь | `InvalidPathError` | test_storage_root |
| extended/device путь (`\\?\`, `\\.\`) | `InvalidPathError` | test_storage_root |
| drive-relative `C:storage` (для модели корня) | `InvalidPathError` | test_storage_root |
| не-ASCII/цифровая буква диска | `InvalidPathError` | test_storage_root |
| том не NTFS (FAT32/exFAT/ReFS) | `UnsupportedVolumeError` | test_storage_root + init + discovery |
| отказ API тома | `PathUnavailableError` | test_storage_root + init + discovery |
| корень отсутствует (discovery) | `StorageRootNotFoundError` | test_discovery |
| корень — файл (discovery) | `StructureInvalidError` | test_discovery |
| метка операции не INITIALIZE_NEW | `OperationModeError` | test_initialization |
| повторная инициализация | `AlreadyInitializedError` | test_initialization |
| паспорт существует заранее | `AlreadyInitializedError` | test_initialization |
| гонка CREATE_NEW (код 80) | `AlreadyInitializedError` | test_initialization |
| известный артефакт без паспорта | `ArtifactConflictError` | test_initialization |
| неизвестный файл в корне | `ArtifactConflictError` | test_initialization + test_discovery |
| частичная директория (init) | `ArtifactConflictError` | test_initialization |
| корень занят файлом (init) | `ArtifactConflictError` | test_initialization |
| частичная запись паспорта | `ManifestWriteError` + блокировка повтора | test_initialization |
| отказ FlushFileBuffers / CloseHandle | `ManifestWriteError` | test_initialization |
| отказ создания каталога | `PathUnavailableError` (без отката) | test_initialization |
| паспорт отсутствует (discovery) | `StorageFormatMissingError` | test_discovery |
| повреждённый JSON/пустой/кодировка | `StorageFormatInvalidError` | test_format_manifest + test_discovery |
| NaN/Infinity в тексте | `StorageFormatInvalidError` | test_format_manifest |
| дубликаты ключей JSON | `StorageFormatInvalidError` | test_format_manifest |
| пропуск/лишнее поле схемы | `StorageFormatInvalidError` | test_format_manifest |
| неверные типы полей (вкл. bool-версию) | `StorageFormatInvalidError` | test_format_manifest |
| версия 0/отрицательная | `StorageFormatInvalidError` | test_format_manifest |
| версия выше поддерживаемой | `FormatVersionUnsupportedError` | test_format_manifest + test_discovery |
| несовпадение content_sha256 | `ContentHashMismatchError` | test_format_manifest + test_discovery |
| неверные journal_ids/flush_order/stamp_algorithm/canonicalizer/created_at | `StorageFormatInvalidError` | test_format_manifest + test_discovery |
| отсутствие нормативного каталога (discovery) | `StructureInvalidError` | test_discovery |
| неизвестная запись в `journals` | `ArtifactConflictError` | test_discovery |
| паспорт — каталог | `PathUnavailableError` | test_discovery |
| отказ перечисления/чтения | `PathUnavailableError` | test_discovery |

## 10. КОМАНДЫ ТЕСТИРОВАНИЯ (п.13.10)

```bash
# Полный набор (R3 + регрессия R2) — интерпретатор 1:
python3 -m pytest verification/h7_6_r3 verification/h7_6_r2 -q

# Контрольный прогон — интерпретатор 2:
/usr/bin/python3.13 -m pytest verification/h7_6_r3 verification/h7_6_r2 -q -p no:cacheprovider

# По наборам:
python3 -m pytest verification/h7_6_r3 -q
python3 -m pytest verification/h7_6_r2 -q

# Windows (владелец, нормативная команда ТЗ):
py -3.11 -m pytest verification/h7_6_r3 verification/h7_6_r2 -q
```

## 11. ФАКТИЧЕСКИЕ РЕЗУЛЬТАТЫ (п.13.11)

| Набор | Интерпретатор 1 (3.12.16, pytest 9.0.2) | Интерпретатор 2 (3.13.5, pytest 9.2.0) |
|---|---|---|
| `verification/h7_6_r3` | 156 passed, 1 skipped | 156 passed, 1 skipped |
| `verification/h7_6_r2` (регрессия) | 104 passed, 9 skipped | 104 passed, 9 skipped |
| **Итого** | **260 passed, 10 skipped, 0 failed** | **260 passed, 10 skipped, 0 failed** |

10 skipped — только тесты `windows_integration` с причиной
`REAL_WINDOWS_ONLY` (9 из R2 + 1 из R3: реальная инициализация и
discovery на настоящем Windows API). PASS за неисполненные тесты
не записан.

## 12. ВЕРСИИ (п.13.12)

* Интерпретатор 1: Python 3.12.16, pytest 9.0.2.
* Интерпретатор 2: Python 3.13.5, pytest 9.2.0.
* Нормативная среда приёмки: Windows, `py -3.11` (владелец) —
  в среде исполнителя интерпретатор 3.11.x отсутствовал (бинарная
  сборка предыдущих сессий не пережила перезапуск среды); это
  зафиксировано честно, приёмка всё равно выполняется владельцем
  на `py -3.11`.

## 13. СРЕДА ИСПОЛНЕНИЯ (п.13.13)

Изолированная Linux-среда исполнителя (песочница; Linux, локальная
ФС). Целевая конфигурация H7.6 v1 (Windows + локальная NTFS)
проверяется: (а) детерминированно — через fault-injection seam R2
(`FakeWindowsApi`, воспроизводящий задокументированную семантику
kernel32 поверх реальной локальной ФС, с точными записями
CreateFileW-параметров), (б) реально — владельцем на Windows
(маркер `windows_integration`). Реальные Windows-проверки НЕ
подменены Linux-тестами: они помечены и пропущены с явной причиной.

## 14. WINDOWS INTEGRATION РЕЗУЛЬТАТЫ (п.13.14)

В среде исполнителя: **НЕ ИСПОЛНЕНЫ** (10 skipped,
`REAL_WINDOWS_ONLY`). Подлежат исполнению владельцем:
`py -3.11 -m pytest verification/h7_6_r3 verification/h7_6_r2 -q`
на Windows + локальной NTFS. Ожидаемый на Windows состав набора:
R3 157 тестов (156 + 1 real-windows), R2 113 тестов
(104 + 9 real-windows); суммарно 270. Числа соответствуют исходной
поставке R3; после правки R3-A (2026-12-10) состав обновлён:
R3 186 тестов (185 + 1 real-windows), R2 113; суммарно 299 —
см. R3-A_CORRECTION_AUDIT_REPORT.md (§ Регрессия).

## 15. SHA-256 ЗАЩИЩЁННЫХ ФАЙЛОВ (п.13.15)

* Защищённая поверхность предыдущих этапов: 819 файлов — сверены
  с after-списком R2-B **до** начала работ и **после** завершения:
  в обоих случаях 0 missing / 0 changed.
* Корневой `SHA256_MANIFEST.txt`: 42 записи — 42/42 OK (до и
  после).
* Файлы поверхности R2 (вне 819-списка, 15 файлов кода/отчёта):
  байт-идентичны поставкам R2/R2-A/R2-B (`cmp` по каждому).
* SHA-256 добавленных файлов R3: таблица в §3 настоящего отчёта.
* Полные снимки хешей дерева репозитория до/после: 835 файлов →
  **849 файлов**; diff: 0 changed, 0 removed, **14 added** (см. §3;
  фактический diff GitHub base → HEAD). Арифметика (пересчитана
  правкой R3-A по фактическим данным, без подгонки): снимок «до» —
  835 отслеживаемых файлов (git ls-files на base `e4ba9c58…`,
  пересчитано: 835); снимок «после» 848 был вычислен ДО добавления
  настоящего отчёта и потому исключал его; с 14-м файлом
  (R3_AUDIT_REPORT.md) фактическое дерево HEAD `5fdee4d2…` содержит
  835 + 14 = **849** файлов (пересчитано: untracked-поставка R3
  поверх base — ровно 14 файлов).

## 16. ПОДТВЕРЖДЕНИЕ ОТСУТСТВИЯ ИЗМЕНЕНИЙ R2 (п.13.16)

* `durable_persistence/platform/**` и `durable_persistence/__init__.py`
  — байт-идентичны base commit (входят в 819-список или сверены с
  поставками).
* `verification/h7_6_r2/**` — байт-идентичны base commit.
* Последовательность WinAPI, retry policy, классификация ошибок,
  публичный контракт R2, fault injection — не затронуты.
* Зависимость однонаправленная: `storage → platform` (набор
  `test_negative_constraints.py::test_r2_surface_does_not_import_storage_layer`
  подтверждает: ни один модуль R2 не импортирует слой R3).
* Полный набор R2 проходит без изменений результатов
  (104 passed + 9 skipped — как в поставке R2-B).

## 17. ПОДТВЕРЖДЕНИЕ ОТСУТСТВИЯ R4–R9 (п.13.17)

Структурный + поведенческий аудит (`test_negative_constraints.py`,
ТЗ §10.5):

* production `durable_persistence/` содержит ровно `platform/` и
  `storage/`; каталоги будущих этапов (`flush/`, `recovery/`,
  `snapshot/`, `journals/`, `execution/`) в пакете не созданы;
* файлы-заглушки журналов не создаются ни при инициализации, ни
  иначе (тест `test_no_journal_file_stubs_created` — единственный
  файл во всём дереве хранилища: паспорт);
* в production-коде R3 отсутствуют символы/токены будущих
  компонентов (координатор сброса, координатор восстановления,
  audit-реестр, протокол фиксации подтверждением записи, witness,
  retention/rotation, storage_id, ack_protocol, format_name);
  отсутствие R5-токенов восстановления подтверждено и сканом R2,
  и сканом R3;
* каталоги создаёт ТОЛЬКО `initialize.py` (AST-скан);
  `discovery.py` не содержит ни создания каталогов, ни примитива
  записи;
* импорт пакета не выполняет действий с файловой системой
  (поведенческий тест в изолированном каталоге);
* нет автоматических вызовов инициализации, автоматического
  удаления/усечения/переименования, автоматического выбора
  альтернативного пути, автоматического fallback (AST-сканы +
  поведенческие тесты);
* торговые/брокерские поверхности не импортируются
  (AST-скан по корням всех прикладных пакетов);
* R3 объявляет только: модель корня, паспорт, инициализацию,
  обнаружение. Всё остальное — будущие этапы.

## 18. ИЗВЕСТНЫЕ ОГРАНИЧЕНИЯ DURABILITY (п.13.18)

Честная граница (ТЗ §6.4; решение владельца Q5):

1. **Namespace durability — UNPROVEN (U9).** Примитив R2
   доказывает долговечность СОДЕРЖИМОГО `storage_format.json`
   (FlushFileBuffers) до потери питания. Долговечность ИМЕНИ файла
   и каталогов раскладки после потери питания не доказана и не
   заявляется; требуется отдельный этап R8-B. Никаких формулировок
   «гарантированно» в отношении namespace не используется.
2. **Окно частичной инициализации при потере питания.** Если
   питание теряется после создания раскладки, но до устойчивости
   имени паспорта: (а) раскладка сохранена, паспорт отсутствует —
   discovery отказывает (паспорт отсутствует), повторная
   инициализация отказывает (корень не пуст) — состояние требует
   владельческого разбора; (б) если неустойчивое имя паспорта
   потеряно вместе с каталогом-предком — корень может выглядеть
   пустым; по Stage 0 §3.4 хранилище без сегментов и без формата —
   легальный bootstrap; повторная инициализация создаст новый
   паспорт с новой меткой. В R3 это benign-окно (пользовательских
   данных и журналов ещё нет — их реализуют R4+), однако в
   будущее состояние требуется честная граница: паспорт, утраченный
   при наличии сегментов, — это неопределённое состояние будущей
   recovery-семантики (Stage 0 §3.4), НЕ подлежащее тихой
   реинициализации. Механизм этого различения — обязанность этапов
   R4+/R5 и здесь не реализуется.
3. **Атомарная замена не используется.** Паспорт создаётся строго
   write-once (CREATE_NEW); никаких переименований и подмен.
4. **Directory durability на Windows** (fsync каталога, как в
   POSIX-дополнении Stage 0 §4) — не реализована и не заявляется;
   относится к R8-B.
5. Права 0700/0600 — рекомендация владельцу; R3 права не меняет.

## 19. ОТКРЫТЫЕ ВОПРОСЫ (п.13.19)

1. **Flush-порядок: расхождение в ТЗ.** ТЗ R3 §1.1 приводит
   последовательность «PJ → EJ → AJ → METADATA → ACK_COMMIT», тогда
   как Stage 0 в трёх местах фиксирует **EJ → PJ → AJ**
   (STORAGE_DESIGN §3.4; JOURNAL_OWNERSHIP §4;
   H7_6_ARCHITECTURE_OVERVIEW H76-DV-1). По решению владельца Q1
   (приоритет Stage 0) в паспорт записана нормативная константа
   `flush_order = [EJ, PJ, AJ]`. Реальный flush-цикл ратифицируется
   на R4; рекомендуется владельцу сверить формулировку §1.1.
2. Точность метки `storage_created_at_utc` принята секундной
   (формат нормативного шаблона H2 `YYYY-MM-DDTHH:MM:SSZ`);
   дробные доли допустимы схемой, но не используются.
3. Глубина инспекции `metadata/`/`snapshots/`/журналов discovery —
   намеренно ограничена корнем и `journals` (семантика R4–R5); при
   желании владельца расширить — отдельная ратификация.

## 20. ЧЕСТНЫЙ ИТОГОВЫЙ СТАТУС (п.13.20)

* Реализация R3 завершена в объёме ТЗ (StorageRoot, паспорт §3.4,
  INITIALIZE_NEW, Discovery, негативные ограничения); все 260
  исполнимых тестов прошли на двух интерпретаторах без различий;
  защищённая поверхность байт-неизменна; R2 не затронут; R4–R9 не
  реализованы; commit/push/PR не выполнялись.
* **R3 НЕ ПРИНЯТ.** Приёмка возможна только после реального
  Windows-прогона владельца (`py -3.11` на Windows + локальной
  NTFS) и его вердикта. До этого объявление ACCEPTED
  неправомерно.
* Durability-заявления: только file-content durability примитива
  R2; namespace durability — UNPROVEN (U9) до R8-B.

---

## ПРИЛОЖЕНИЕ A. ТОЧНЫЕ ПУТИ ПОСТАВКИ (ТЗ §14)

```text
durable_persistence/storage/__init__.py
durable_persistence/storage/root.py
durable_persistence/storage/format_manifest.py
durable_persistence/storage/initialize.py
durable_persistence/storage/discovery.py
durable_persistence/storage/errors.py
verification/h7_6_r3/__init__.py
verification/h7_6_r3/conftest.py
verification/h7_6_r3/test_storage_root.py
verification/h7_6_r3/test_format_manifest.py
verification/h7_6_r3/test_initialization.py
verification/h7_6_r3/test_discovery.py
verification/h7_6_r3/test_negative_constraints.py
verification/h7_6_r3/R3_AUDIT_REPORT.md
```

ZIP распаковывается непосредственно в корень репозитория (без
вложенной папки), не содержит `.git`, `__pycache__`,
`.pytest_cache`, временных файлов и дубликатов.

## ПРИЛОЖЕНИЕ B. СООТВЕТСТВИЕ РЕШЕНИЯМ ВЛАДЕЛЬЦА Q1–Q6

| Решение | Применение | Подтверждение |
|---|---|---|
| Q1 — только схема §3.4 | ровно 7 нормативных полей; строгое значение полей; версия 1 | test_format_manifest (exact keys/values, no extra fields) |
| Q2 — полная нормативная раскладка | 6 каталогов §3.1 + паспорт; ровно один раз; без заглушек | test_initialization (layout, no stubs) |
| Q3 — без storage_id | никаких identity-полей; UUID не вводился | test_format_manifest (no storage_id/platform/mode/...) |
| Q4 — свои типизированные ошибки | 15 классов на базе PersistenceError; R5-токены отсутствуют в коде; соответствие — только в отчёте | errors.py + оба негативных набора |
| Q5 — namespace durability UNPROVEN | формулировки шапок модулей; отчёт §18; никакого rollback/очистки | docstrings + тесты отсутствия авто-действий |
| Q6 — H2-канонизатор без копии | импорт stamp_document/verify_document_stamp/canonical_json/require_iso_utc из Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED.validators (байт-идентичен поставке H2); запись паспорта — только через R2-примитив | format_manifest.py + test_canonical_bytes_match_h2_convention |
