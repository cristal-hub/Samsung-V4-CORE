# SAMSUNG V4 CORE — H7.6 — R3 — CORRECTION R3-A AUDIT REPORT
# verification/h7_6_r3/R3-A_CORRECTION_AUDIT_REPORT.md
# Правка: R3-A — порядок валидации версии паспорта / конструирование
# и иммутабельность StorageRoot / сверка отчёта с фактическим diff

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 / R3 / Correction R3-A (первая правка этапа R3)
**Base правки:** GitHub HEAD `5fdee4d2db147eacc3d33a6dc3218f8eb13cb834`
(поставка R3 владельца поверх base
`e4ba9c583d3bc2b28551a34695d7b81c89866abf`).
**Авторизация:** владелец, CORRECTION R3-A (2026-12-10) — три
замечания независимого аудита GitHub HEAD. Разрешены только три
указанных файла и необходимые тесты; R2 и защищённые предыдущие
этапы не изменять; Stage 0 и H2 не изменять; R4–R9 не реализовывать;
стратегическую логику не менять; commit/push/PR не выполнять.
**Дата отчёта:** 2026-12-10 (часовой пояс Europe/Moscow).
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.

---

## 0. РЕЗУЛЬТАТ (STATUS)

```
CORRECTION R3-A COMPLETE (EXECUTOR SIDE, LINUX) — VERSION GATING
PRECEDES SCHEMA/STAMP/CONTENT CHECKS — UNKNOWN VERSION YIELDS
FORMATVERSIONUNSUPPORTED REGARDLESS OF EXTRA/MISSING FIELDS —
INVALID VERSION TYPE REMAINS STORAGEFORMATINVALID — STRICT SCHEMA
OF VERSION 1 NOT WEAKENED — STORAGEROOT: PUBLIC CREATION ONLY VIA
FROM_PATH(), DIRECT CONSTRUCTOR FAIL-CLOSED (INTERNAL CONFIRMATION
TOKEN, NO R2 API BYPASS), MODEL FROZEN AFTER CONSTRUCTION (SETATTR/
DELATTR/NEW ATTRIBUTES IMPOSSIBLE) — R2 CONTRACT UNCHANGED, NO
ALTERNATIVE NTFS CHECK — REPORT COUNTS ALIGNED WITH ACTUAL GITHUB
DIFF: 14 ADDED / 0 MODIFIED / 0 DELETED; 13 ARTIFACTS + REPORT
ITSELF; ARITHMETIC 835 → 849 RECOMPUTED FROM ACTUAL TREE — 29 NEW
TESTS — 289 PASSED / 10 SKIPPED (2 INTERPRETERS, IDENTICAL) — R2
REGRESSION UNCHANGED (104 PASSED / 9 SKIPPED, AS R2-B DELIVERY) —
PROTECTED SURFACE 835 TRACKED FILES: 0 CHANGED / 0 MISSING —
R2 / STAGE 0 / H2 UNTOUCHED — R4–R9 NOT IMPLEMENTED — NO
COMMIT/PUSH/PR — WINDOWS RE-ACCEPTANCE DEFERRED BY OWNER UNTIL
R3-A VERIFICATION
```

## 1. БАЗА ПРАВКИ И ЭКВИВАЛЕНТНОСТЬ РАБОЧЕЙ КОПИИ

* Base правки — GitHub HEAD `5fdee4d2db147eacc3d33a6dc3218f8eb13cb834`
  (независимый аудит владельца). История поставки: `e4ba9c58`
  (R2-B) → владелец применил ZIP R3 → `5fdee4d` (R3).
* Рабочая копия исполнителя: git HEAD `e4ba9c58…` + 14 файлов
  поставки R3 как untracked. ДО начала правки каждый член
  ZIP-поставки `SAMSUNG_V4_H7_6_R3.zip` сверен SHA-256 с рабочей
  копией: **14/14 MATCH** — рабочая копия байт-в-байт эквивалентна
  HEAD `5fdee4d2…`.
* До правки зафиксирован полный снимок SHA-256 всех 835
  отслеживаемых файлов; после правки — повторный снимок:
  **0 changed / 0 missing** (включая R2, Stage 0, H2, документацию
  и корневой `SHA256_MANIFEST.txt` — все 42 его записи входят в
  835 и не изменены).
* Commit/push/PR не выполнялись (ограничение сохранено).

## 2. ЗАМЕЧАНИЕ 1 — ПОРЯДОК ВАЛИДАЦИИ ВЕРСИИ (format_manifest.py)

**A. Причина.** В `validate_manifest_document()` проверка точного
набора ключей выполнялась ДО проверки `storage_schema_version`.
Документ с неизвестной (более высокой) версией и одновременно
нарушенной схемой (дополнительные или отсутствующие поля) получал
`StorageFormatInvalidError` вместо `FormatVersionUnsupportedError` —
нарушение норматива SCHEMA_VERSIONING §2: несовместимая версия
должна распознаваться первой, никакой best-effort интерпретации.

**B. Исправленный порядок** (`durable_persistence/storage/format_manifest.py`,
`validate_manifest_document()`; штамп и содержательные проверки не
изменялись):

1. документ — отображение (`dict`), иначе `StorageFormatInvalidError`;
2. наличие ключа `storage_schema_version`, иначе
   `StorageFormatInvalidError` (version gating не может быть
   выполнен);
3. версия — положительное целое, bool исключён: не-целое/bool/
   неположительное — повреждение документа
   (`StorageFormatInvalidError`);
4. версия выше `SUPPORTED_STORAGE_SCHEMA_VERSION` — НЕМЕДЛЕННО
   `FormatVersionUnsupportedError`, ДО проверки набора ключей,
   штампа и содержательных полей;
5. точный набор ключей (без пропусков и без неизвестных полей);
6. штамп `content_sha256` по нормативному алгоритму H2;
7. значения полей — точное совпадение с нормативными константами
   версии 1.

**C. Гарантии.** Строгая схема версии 1 не ослаблена: при версии 1
любое лишнее/отсутствующее поле по-прежнему
`StorageFormatInvalidError` (тест сохранён и расширен);
некорректный ТИП версии остаётся повреждением, а не «несовместимой
версией»; fallback/best-effort интерпретация отсутствует.

## 3. ЗАМЕЧАНИЕ 2 — КОНСТРУИРОВАНИЕ И ИММУТАБЕЛЬНОСТЬ
STORAGEROOT (root.py)

**A. Причина.** Публичный конструктор
`StorageRoot(path, volume_root, file_system)` без валидации
позволял построить модель, минуя `from_path()` и проверку тома R2:
непроверенный `StorageRoot` мог существовать.

**B. Исправление** (`durable_persistence/storage/root.py`):

1. модульно-приватный маркер подтверждения `_CONSTRUCTION_CONFIRMATION`
   (не экспортируется через `__all__`, приватное имя);
2. конструктор требует маркер ключевым аргументом
   `_construction_confirmed`; без него — fail-closed отказ новым
   типизированным классом `StorageRootConstructionError`;
   `from_path()` передаёт маркер ТОЛЬКО после успешного прохождения
   ВСЕХ проверок пути и тома (тип/пустота → явный drive → явный
   корень → `ensure_ntfs_volume` R2);
3. новый класс `StorageRootConstructionError(StorageError)`
   определён в `root.py`: `errors.py` и `storage/__init__.py` — вне
   scope правки и НЕ изменялись (класс доступен как
   `durable_persistence.storage.root.StorageRootConstructionError`,
   наследует `StorageError` → базовый класс persistence-слоя H7.6,
   поверхность R2 не расширена);
4. иммутабельность после создания: `__setattr__` и `__delattr__`
   поднимают `AttributeError` для любого имени; публичные свойства
   `path`/`volume_root`/`file_system` — read-only (как прежде);
   `__slots__` сохранён — новый атрибут добавить нельзя;
5. контракт R2 не изменён, альтернативная проверка NTFS не
   добавлена: проверка тома — по-прежнему исключительно
   `ensure_ntfs_volume` R2, ровно один вызов на построение
   (существующий тест `test_ntfs_checked_through_r2_exactly_once`
   остаётся зелёным).

**C. Честная граница иммутабельности.** Заморозка действует на
уровне публичного API модели: setattr/delattr любых публичных и
внутренних атрибутов и добавление новых атрибутов невозможны.
Обход через интерпретаторные интерналы (например,
`object.__setattr__` на слот из внешнего кода, ctypes) для
замороженных Python-моделей вне контракта (прецедент
`dataclass(frozen=True)`) и ни одним тестом не заявляется как
покрытый.

## 4. ЗАМЕЧАНИЕ 3 — СВЕРКА ОТЧЁТА С ФАКТИЧЕСКИМ DIFF

**A. Причина.** `R3_AUDIT_REPORT.md` (§3, §15) указывал «13 новых
файлов» и «835 → 848»: снимок «после» вычислялся ДО добавления
самого отчёта, поэтому отчёт исключал себя из подсчёта. Фактический
GitHub diff (аудит владельца): **14 added, 0 modified, 0 deleted**.

**B. Исправление (по фактической проверке, без подгонки):**

* пересчитано: `git ls-files` на base `e4ba9c58…` = **835**
  файлов; untracked-поставка R3 поверх base = **14** файлов
  (6 production + 7 verification-артефактов + R3_AUDIT_REPORT.md);
  835 + 14 = **849**;
* состав подтверждён: 13 файлов — production/test артефакты
  (таблица §3 отчёта R3), четырнадцатый — сам
  `R3_AUDIT_REPORT.md`;
* `R3_AUDIT_REPORT.md` приведён в соответствие: §3 — «14 added,
  0 modified, 0 deleted» с раздельным пояснением состава; §15 —
  арифметика 835 → 849 с объяснением происхождения числа 848;
  §14 — обновлённый ожидаемый Windows-состав набора (299);
  шапка — примечание о правке R3-A и зоне действия чисел.

## 5. ТЕСТЫ ПРАВКИ (29 НОВЫХ)

`verification/h7_6_r3/test_format_manifest.py`,
класс `TestVersionValidationOrder` — 15 тестов:

| Требование владельца | Тест | Результат |
|---|---|---|
| неизвестная версия с дополнительными полями → FormatVersionUnsupportedError | `test_unknown_version_with_extra_fields_unsupported` (2/3/99 + `storage_id`-подобное лишнее поле) | PASS |
| неизвестная версия с отсутствующими содержательными полями → FormatVersionUnsupportedError | `test_unknown_version_with_missing_content_fields_unsupported` (v2 без journal_ids и content_sha256) | PASS |
| — (полнота) | `test_unknown_version_with_only_version_key_unsupported` | PASS |
| некорректный тип версии остаётся StorageFormatInvalidError | `test_invalid_version_type_stays_invalid` ("1", True, 1.0, None, 0, -1) | PASS |
| — (полнота) | `test_invalid_version_type_checked_before_schema` | PASS |
| — (полнота) | `test_missing_version_key_is_damage` | PASS |
| версия 1 проходит все существующие проверки | `test_version_1_passes_all_checks` | PASS |
| строгая схема версии 1 не ослаблена | `test_version_1_strict_schema_not_weakened` | PASS |

(с учётом параметризации: 3 + 1 + 1 + 6 + 1 + 1 + 1 + 1 = 15)

`verification/h7_6_r3/test_storage_root.py`,
класс `TestConstructionAndImmutability` — 14 тестов:

| Требование владельца | Тест | Результат |
|---|---|---|
| прямой конструктор не создаёт непроверенный StorageRoot | `test_direct_constructor_rejected`, `test_direct_constructor_rejected_with_kwargs` (позиционный и kwargs; 0 обращений к R2 API) | PASS |
| from_path() продолжает создавать корректную модель | `test_from_path_continues_to_build_verified_model` (полная проверка через R2, ровно один GetVolumeInformation) | PASS |
| изменение публичных атрибутов невозможно | `test_public_attributes_immutable` (path/volume_root/file_system × setattr+delattr) | PASS |
| изменение внутренних атрибутов невозможно | `test_internal_attributes_immutable` (_path/_volume_root/_file_system × setattr+delattr) | PASS |
| — (полнота) | `test_values_unchanged_after_mutation_attempts`, `test_new_attributes_not_allowed`, `test_mutation_failure_does_not_call_filesystem`, `test_existing_public_surface_intact` | PASS |
| типизированная иерархия (ТЗ §4.1) | `test_construction_error_is_typed_storage_error` (StorageError → PersistenceError) | PASS |

(с учётом параметризации: 2 + 1 + 3 + 3 + 4 + 1 = 14)

Существующие тесты StorageRoot и манифеста остаются без изменений
контракта и остаются зелёными (весь набор — см. §6).

## 6. РЕГРЕССИЯ (LINUX, ИЗОЛИРОВАННАЯ СРЕДА ИСПОЛНИТЕЛЯ)

Команда: `python -m pytest verification/h7_6_r3 verification/h7_6_r2 -q -p no:cacheprovider`

| Набор | Интерпретатор 1 (3.12.16, pytest 9.0.2) | Интерпретатор 2 (3.13.5, pytest 9.2.0) |
|---|---|---|
| `verification/h7_6_r3` | 185 passed, 1 skipped | 185 passed, 1 skipped |
| `verification/h7_6_r2` (регрессия) | 104 passed, 9 skipped | 104 passed, 9 skipped |
| **Итого** | **289 passed, 10 skipped, 0 failed** | **289 passed, 10 skipped, 0 failed** |

* Прирост R3: +29 тестов (260 → 289 суммарно) — ровно новые тесты
  правки; результаты R2 не изменились (104 + 9 — как в поставке
  R2-B, Windows-приёмка владельца 112 passed / 0 failed / 0 skipped
  относится к поставке R2-B и не пересматривалась).
* Пред-правочный baseline подтверждён: до правки 260 passed /
  10 skipped на обоих интерпретаторах (исходная поставка R3 зелёная
  — правка накладывалась на зелёное состояние).
* Обновлённый ожидаемый состав на Windows (для будущего прогона
  владельца): R3 186 тестов (185 + 1 real-windows), R2 113
  (104 + 9); суммарно **299**.
* **Windows re-acceptance НЕ выполнялась** — по явному указанию
  владельца повторный Windows-прогон отложен до верификации
  Correction R3-A.

## 7. SHA-256 ЗАЩИЩЁННЫХ ФАЙЛОВ

* Полный снимок SHA-256 всех 835 отслеживаемых файлов ДО правки и
  ПОСЛЕ правки: **0 changed / 0 missing** — `durable_persistence/
  platform/**` (R2), `verification/h7_6_r2/**`, Stage 0
  (`01_DOCUMENTATION/**`, включая STORAGE_DESIGN и
  H7_6_IMPLEMENTATION_SPEC), `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/
  **` (H2), корневой `SHA256_MANIFEST.txt` (42/42 записи) — байт-в-байт
  идентичны.
* Файлы поставки R3, не входящие в правку (9 из 14), сверены с
  ZIP-поставкой R3 ПОСЛЕ правки: **9/9 MATCH** (байт-идентичны
  HEAD `5fdee4d2…`).
* Скорректированные файлы: новая поверхность — см. §8.

## 8. ФАЙЛЫ ПРАВКИ И ИХ SHA-256

ZIP правки: `SAMSUNG_V4_H7_6_R3_CORRECTION_A.zip` — распаковывается
непосредственно в корень репозитория (без вложенной папки), не
содержит `.git`, `__pycache__`, `.pytest_cache`, временных файлов.
Состав: 5 изменённых файлов + 1 новый.

| # | Файл | Старый SHA-256 (поставка R3, HEAD `5fdee4d2…`) | Новый SHA-256 (Correction R3-A) |
|---|------|------------------------------------------------|--------------------------------|
| 1 | `durable_persistence/storage/format_manifest.py` | `5f786d3c2cf1cda2bdc9d7e0fd93be4584de265cec2d0d20fffa91f35d02ba11` | `0e91df024d4baf3277706535e5e28f8d55e97f925336593068ab3e8704f7fca5` |
| 2 | `durable_persistence/storage/root.py` | `5892054604f54fca02bcefb247746ab3be4b2aa3550caf7d146a4263bb235630` | `0ead77ee18ab9ac06a9bef5c55e62da4f6d3a02b06be5bf32259068636300b6d` |
| 3 | `verification/h7_6_r3/test_format_manifest.py` | `d66e7558907fd3733f687d52dc28432c4746e0ee35294532bdedc5a39c414189` | `29a54745fad42cfc1923869c088db8918be6315c8af4f79e933730bba19d28f2` |
| 4 | `verification/h7_6_r3/test_storage_root.py` | `392f4474c1362fa8f37741f7cf2a889c421d3c9d5a75971a8beb82a3b40ec0a5` | `3120ce488e5cb3b1ff4b7943ae91a9a967be8b040554cbb3e532b1602682f5ce` |
| 5 | `verification/h7_6_r3/R3_AUDIT_REPORT.md` | `52a4452e38f049a2478acc12b42765e5bedbf04dd3f62393128d933560de2d44` | `b9211872d12d2ef456e233e6fa2cde0df79be04e24b9d76d25d392277d5af62e` |
| 6 | `verification/h7_6_r3/R3-A_CORRECTION_AUDIT_REPORT.md` | — (новый файл) | не включён: самореферентность невозможна (прецедент §3 отчёта R3 и корневого манифеста) |

Старые SHA-256 строк 1–4 сверены с таблицей §3 отчёта R3 —
совпадают (независимая перекличка ZIP ↔ отчёт). Файл `R3_AUDIT_REPORT.md`
в таблицу §3 не входил, его старый SHA-256 вычислен из члена
ZIP-поставки R3.

**Учёт файлов поставки R3 после правки** (base `e4ba9c58…`):
15 файлов = 13 production/test артефактов + `R3_AUDIT_REPORT.md` +
`R3-A_CORRECTION_AUDIT_REPORT.md`; фактический diff GitHub
base → итог: **15 added, 0 modified, 0 deleted**. Число «14 added»
в §3 отчёта R3 относится к поставке R3 (HEAD `5fdee4d2…`) до правки
и оставлено как исторически точное для этого diff.

## 9. СОБЛЮДЕНИЕ ОГРАНИЧЕНИЙ

| Ограничение владельца | Статус |
|---|---|
| Scope: только format_manifest.py, root.py, R3_AUDIT_REPORT.md + необходимые тесты | СОБЛЮДЕНО: изменены ровно 4 код/тест-файла + 2 отчёта; production-пакет по-прежнему ровно 6 модулей (структурный тест зелёный) |
| R2 и защищённые предыдущие этапы не изменять | СОБЛЮДЕНО: 835 tracked файлов — 0 changed / 0 missing |
| Никаких изменений Stage 0 или H2 | СОБЛЮДЕНО (входит в 835-проверку) |
| R4–R9 не реализовывать | СОБЛЮДЕНО: негативный структурный/поведенческий набор зелёный (запрещённые токены, каталоги, автоматические действия) |
| Стратегическую логику не менять | СОБЛЮДЕНО: изменения ограничены порядком проверок валидатора, гейтом конструктора, заморозкой модели и текстами отчётов |
| Не делать commit/push/PR | СОБЛЮДЕНО: git HEAD не изменён; поставка — ZIP |
| Р2-контракт не менять, альтернативной проверки NTFS не добавлять | СОБЛЮДЕНО: ensure_ntfs_volume/volume_root_for как прежде; тест `test_ntfs_checked_through_r2_exactly_once` зелёный; зависимость storage → platform однонаправленная (негативный тест зелёный) |

## 10. СТАТУС ОЖИДАНИЯ

* Correction R3-A завершена на стороне исполнителя (Linux);
  все три замечания аудита устранены, 29 новых тестов добавлены,
  регрессия чистая, защищённая поверхность байт-неизменна.
* **CORRECTION R3-A НЕ ПРИНЯТА.** Правка ожидает аудита владельца.
  Повторная Windows-приёмка не проводилась (по указанию владельца —
  до верификации Correction R3-A). После верификации правки
  владельцем нормативная команда приёмки:
  `py -3.11 -m pytest verification/h7_6_r3 verification/h7_6_r2 -q`
  на Windows + локальной NTFS (ожидаемый состав — 299 тестов).
* Исполнитель останавливается и ожидает вердикта владельца.
