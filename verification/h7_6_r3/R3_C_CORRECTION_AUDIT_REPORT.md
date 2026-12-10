# SAMSUNG V4 CORE — H7.6 — R3-C — CORRECTION AUDIT REPORT
# R3_C_CORRECTION_AUDIT_REPORT.md
# Correction R3-C — Normative Alignment of Storage Manifest and Layout

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 / Correction R3-C (разрешено владельцем ТОЛЬКО R3-C;
R4–R9 не начаты)
**Дата:** 2026-12-10 (Europe/Moscow)
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.

**Итоговый статус:** R3-C РЕАЛИЗОВАНА (D1 — PASS; D2 — PASS;
регрессия R2+R3 — PASS; защищённая поверхность — byte-identical).
Windows-приёмка НЕ выполнялась и НЕ заявляется. R3 по-прежнему НЕ
принята как стадия (приёмка — только после реального Windows-прогона
владельцем). commit/push/PR/merge не выполнялись.

---

## 1. Базовый commit и база работы

| Объект | Значение | Проверка |
|---|---|---|
| Базовый commit ТЗ R3-C | `317aa16a5eb442e6726ba90e9f5dda934d4ee639` | `git fetch` (только чтение) 2026-12-10; `git rev-parse origin/main` = `317aa16a…`; рабочий checkout — detached на этом commitе |
| Состав `317aa16a` относительно `f014c3d` | РОВНО один новый файл: `R4_NORMATIVE_RECONCILIATION_REPORT.md` в корне | `git diff --name-status f014c3d 317aa16a` |
| Происхождение отчёта сверки | Байт-идентичен (SHA-256 `7fa259d3dee4e273bb345bbbafc20dcc691b926e3e8d6e97cc9e1437bc35f2b4`) отчёту, переданному исполнителем владельцу в R4-сверке; загрузка выполнена владельцем | `sha256sum` |
| Рабочее дерево до изменений | чистое (`git status --porcelain` = пусто) | выполнено |
| Рабочее дерево после изменений | ровно 6 изменённых файлов разрешённой области + 1 новый тестовый файл (см. §4) | `git status --porcelain`, `git diff --numstat` |

Среда исполнения тестов: Linux x86_64, Python 3.12.16, pytest 9.0.2
(исполнительская среда, НЕ целевая Windows). Команда ТЗ `py -3.11 -m
pytest …` — Windows-запуск; на Linux-площадке бинарный Python 3.11
недоступен в среде исполнителя, прогон выполнен документированным
способом предыдущих этапов (R3/R3-A/R3-B/сверка — тот же интерпретатор
3.12.16). Windows-прогон владельцем остаётся обязательным; Linux-результат
его не заменяет.

## 2. Обнаруженные несоответствия (что устраняет R3-C)

Несоответствия зафиксированы отчётом
`R4_NORMATIVE_RECONCILIATION_REPORT.md` (находки F-1 и F-2; решения
владельца D-1/D-2 выданы ТЗ R3-C):

* **F-1 (D1).** Паспорт R3 содержал
  `flush_order = [EXECUTION_JOURNAL, POSITION_JOURNAL, AUDIT_JOURNAL]`
  (EJ → PJ → AJ), что противоречит ратифицированному порядку фаз Mode N
  PJ → EJ → AJ → METADATA → ACK_COMMIT (решение B-1; документ 2 §6;
  Stage 0 H76-DV-1 rev. C; JOURNAL_OWNERSHIP §2.1: «причинный порядок
  PJ → EJ обеспечивается порядком фаз flush-цикла»).
* **F-2 (D2).** Поставленный R3: (а) не создавал каталог `acks/` —
  при этом примитив R2 `durable_write_once` каталог назначения не
  создаёт, а создание каталогов runtime-кодом R4 запрещено Stage 0
  §3.1 — т.е. запись ack-артефактов после init была механически
  невозможна; (б) `ROOT_ALLOWED_ENTRIES` discovery не допускал
  `acks/` и лениво создаваемой владельческой области `incidents/`
  (документ 2 §1/§1.2; документ 4 §2), т.е. discovery отклонял бы
  хранилище, в котором будущий цикл записал ack-артефакт.

## 3. Нормативные документы и разделы, которыми руководствовались

| Источник | Разделы | Что определяет для R3-C |
|---|---|---|
| Implementation Spec, документ 2 `MODE_N_ACK_AND_METADATA_PROTOCOL.md` (OWNER RATIFIED WITH LIMITATIONS, 2026-12-09) | §1 (схема каталогов Mode N, вариант A), §1.2 (закрытый перечень допустимых шаблонов имён) | Точное расположение и наименование ACK-каталога: `<storage_root>/acks/`, файлы `ack-<G>.json`; `incidents/incident-<n>.json` — корневая владельческая область; witness-каталог ОТСУТСТВУЕТ |
| Implementation Spec, документ 4 `H7_6_API_AND_DATA_CONTRACTS.md` | §2 (`IncidentRecordStore`; примечание о `incidents/`) | «Каталог создаётся лениво первым incident record — init_storage его НЕ создаёт»; `incidents/` — признанный subtree discovery |
| Implementation Spec, документ 6 `H7_6_IMPLEMENTATION_ROADMAP_R1_R9.md` | §R3 (scope/acceptance/stop этапа R3), §0 | R3 — раскладка и init/open; стоп-условие «расхождение раскладки со спецификацией → правка спецификации владельцем» — исполнено владельцем настоящим ТЗ R3-C |
| Stage 0 `STORAGE_DESIGN.md` | §3.1 (раскладка каталогов), §3.4 (схема паспорта), §3.8 (инициализация) | `acks/` — корневой каталог раскладки (те же расположение и имя, что и документ 2 §1); порядок перечисления journals → metadata → acks → snapshots; паспорт — семиполевая схема §3.4 |
| Stage 0 `H7_6_ARCHITECTURE_OVERVIEW.md` | H76-DV-1 rev. C | Порядок фаз цикла: (1) PJ → (2) EJ → (3) AJ → (4) METADATA → (…ACK_COMMIT) |
| Stage 0 `JOURNAL_OWNERSHIP_AND_DATA_MODEL.md` | §2.1 | Причинный порядок PJ → EJ обеспечивается порядком фаз flush-цикла |
| Stage 0 `SCHEMA_VERSIONING_AND_MIGRATION.md` | §2 | Версия паспорта проверяется раньше содержательных проверок (сохранено без изменений) |
| Отчёт сверки `R4_NORMATIVE_RECONCILIATION_REPORT.md` (в базе `317aa16a`) | §3 (F-1, F-2), §7 (D-1, D-2) | Формулировка несоответствий и владельческие решения, реализованные R3-C |

Однозначность D2 подтверждена: Stage 0 §3.1 и документ 2 §1 независимо
фиксируют АДРЕС и ИМЯ ACK-каталога одинаково — корень хранилища,
`acks/`. Противоречия нормативных документов между собой по вопросам,
решаемым R3-C, не обнаружено. Расхождение имён сегментов/metadata
(`journals/<journal>/seg-…`/`meta-…` Stage 0 §3.1 против
`segments/pj…/segment-…`/`metadata-…` документа 2 §1) остаётся
вне решения D-2 — ТЗ R3-C его не затрагивает (запрещено менять
существующую структуру R3 ради переименований; отображение имён
артефактов R4 — владельческое решение при ТЗ R4); зафиксировано в §9
как открытое ограничение.

## 4. Таблица изменений по каждому файлу

Изменена ТОЛЬКО разрешённая область ТЗ R3-C §4. Полный diff дерева
относительно базы: 6 изменённых + 1 новый файл, 190 добавленных /
20 удалённых строк (`git diff --numstat 317aa16a`).

| Файл | Статус | Изменения |
|---|---|---|
| `durable_persistence/storage/format_manifest.py` | изменён (57+/3−) | **D1:** значение `FLUSH_ORDER` → `("POSITION_JOURNAL", "EXECUTION_JOURNAL", "AUDIT_JOURNAL")` (строка-константа + комментарий с нормативными ссылками; пример схемы в шапке). **D2:** добавлены константы `ACKS_DIRNAME = "acks"`, `INCIDENTS_DIRNAME = "incidents"`; `STORAGE_LAYOUT_DIRECTORIES` дополнен компонентом `(ACKS_DIRNAME,)` между metadata и snapshots; `ROOT_ALLOWED_ENTRIES` дополнен `acks` и `incidents`; `__all__` дополнен двумя новыми именами. Семиполевая схема, версия (1), `JOURNAL_IDS`, `STAMP_ALGORITHM`, `CANONICALIZER`, `storage_created_at_utc`, алгоритм штампа H2 — БЕЗ изменений |
| `durable_persistence/storage/initialize.py` | изменён (32+/1−) | Только документация (шапка Correction R3-C, шаг 4 docstring, примечание к возврату): acks создаётся явной командой в нормативном расположении; incidents НЕ создаётся (документ 4 §2); прежние гарантии перечислены. КОД НЕ ИЗМЕНЯЛСЯ: создание раскладки управляется константой `STORAGE_LAYOUT_DIRECTORIES`, reparse-проверки R3-B применяются к acks автоматически |
| `durable_persistence/storage/discovery.py` | изменён (60+/11−) | **D2:** импорт `ACKS_DIRNAME`, `INCIDENTS_DIRNAME`; reparse-граница R3-B расширена компонентом `incidents` (отсутствующий компонент lstat пропускает нормативно — защита при наличии); обязательные каталоги: journals + три журнала, metadata, **acks**, snapshots; incidents — необязательная: при наличии обязана быть каталогом (файл — `StructureInvalidError`, fail-closed, объект не изменяется), при отсутствии — норма; содержимое acks/incidents НЕ инспектируется (граница инспекции прежняя: корень + journals); шапка и docstring дополнены |
| `verification/h7_6_r3/test_format_manifest.py` | изменён (16+/1−) | Параметризация `test_wrong_flush_order_rejected` перевернута по D1: прежний порядок EJ → PJ → AJ теперь в списке НЕнормативных; добавлены усечённый и PJ,EJ-варианты; добавлены константы `R3C_FLUSH_ORDER`/`OLD_FLUSH_ORDER` с комментарием и отсылкой к детальному набору R3-C |
| `verification/h7_6_r3/test_initialization.py` | изменён (10+/4−) | Ожидаемые перечни корня дополнены `acks` (успешный init, гонка CREATE_NEW, REAL_WINDOWS_ONLY-тест); добавлена проверка пустого acks после init |
| `verification/h7_6_r3/test_discovery.py` | изменён (2+/1−) | Защитный якорь `test_no_side_effects_byte_identical_state` дополнен `acks` в ожидаемой раскладке |
| `verification/h7_6_r3/test_r3c_normative_alignment.py` | НОВЫЙ (ТЗ R3-C §5) | 36 тестов: D1-блок (10), D2-init-блок (10), D2-discovery-блок (15), сводный контроль (1) — полный перечень в §6 |

## 5. Новая структура каталогов и значения flush_order

### 5.1 Структура, создаваемая явной командой `init_storage(..., mode=INITIALIZE_NEW)`

```
<storage_root>/
    storage_format.json        # паспорт §3.4, write-once, примитив R2
    journals/
        execution_journal/     # EJ (H7.5) — пустой
        position_journal/      # PJ (H7.3.1) — пустой
        audit_journal/         # AJ (H7.4) — пустой
    metadata/                  # пустой
    acks/                      # НОВОЕ (R3-C): ACK-каталог, корень,
                               # имя точно "acks" (документ 2 §1) —
                               # пустой, никаких ack-файлов не создаётся
    snapshots/                 # пустой
```

Порядок создания каталогов (`STORAGE_LAYOUT_DIRECTORIES`): journals →
journals/{execution_journal, position_journal, audit_journal} →
metadata → **acks** → snapshots (порядок перечисления Stage 0 §3.1).
`incidents/` НЕ создаётся (документ 4 §2: ленивое создание первой
incident-записью; discovery допускает её при наличии). Никаких
будущих артефактов R4–R9 не создаётся.

### 5.2 FLUSH_ORDER: старое и новое значение

| Поле | Значение до R3-C | Значение после R3-C |
|---|---|---|
| `flush_order` | `["EXECUTION_JOURNAL", "POSITION_JOURNAL", "AUDIT_JOURNAL"]` (EJ → PJ → AJ) | `["POSITION_JOURNAL", "EXECUTION_JOURNAL", "AUDIT_JOURNAL"]` (PJ → EJ → AJ) |
| `journal_ids` | `["EXECUTION_JOURNAL", "POSITION_JOURNAL", "AUDIT_JOURNAL"]` | БЕЗ ИЗМЕНЕНИЙ (другое поле: перечень журналов, не порядок фаз) |
| `storage_schema_version` | 1 | БЕЗ ИЗМЕНЕНИЙ (версия схемы остаётся 1; порядок фаз — значение поля, а не новая схема) |
| `stamp_algorithm` | `content_sha256 (H2 validators.persistence)` | БЕЗ ИЗМЕНЕНИЙ |
| `canonicalizer` | `validators.canonical.canonical_json` | БЕЗ ИЗМЕНЕНИЙ |
| `storage_created_at_utc` | метка владельца | БЕЗ ИЗМЕНЕНИЙ (алгоритм образования — прежний) |
| `content_sha256` | штамп H2 | Пересчитывается штатным алгоритмом H2 от нового значения `flush_order` (новые паспорта); строгая валидация прежних паспортов со старым порядком теперь отказывает — см. §8 |

## 6. Тесты R3-C (новый файл) и результаты

Файл `verification/h7_6_r3/test_r3c_normative_alignment.py` — 36 тестов.
Все пройдены на Linux (Python 3.12.16/pytest 9.0.2): **36 passed**.

**Manifest (D1):**
* правильный flush_order (константа и документ) — PASS;
* неизменность journal_ids (+ отличие перечня от порядка) — PASS;
* семиполевая схема, версия 1, штамповые поля без изменений — PASS;
* правильный content_sha256 (пересчёт по алгоритму H2) — PASS;
* отказ при старом порядке (с пересчитанным штампом) — PASS;
* обнаружение изменения flush_order без пересчёта хеша
  (ContentHashMismatchError) — PASS;
* пересчитанный корректный паспорт проходит валидацию — PASS;
* отказ при неизвестных полях (storage_id/profile/ack_index) — PASS;
* отказ при неподдерживаемой версии — PASS;
* детерминированность канонических байтов — PASS.

**Initialization (D2):**
* создание acks/ — PASS;
* точное нормативное расположение и наименование (корень, имя "acks",
  пустой, без вложенных уровней) — PASS;
* позиция acks в `STORAGE_LAYOUT_DIRECTORIES` (после metadata, перед
  snapshots, ровно один раз) — PASS;
* полный набор обязательных каталогов — PASS;
* отсутствие автоматического создания incidents/ — PASS;
* отсутствие заглушек будущих стадий (единственный файл в дереве —
  паспорт) — PASS;
* отказ при непустом корне (существующий acks/, существующий
  incidents/) — PASS ×2;
* fail-closed при отказе создания раскладки на acks: частичное
  состояние сохраняется как есть, паспорта нет, повторный вызов —
  ArtifactConflictError (никакого отката/удаления/повтора) — PASS;
* паспорт записывается только после создания полной нормативной
  структуры (подтверждено успешным discovery) — PASS.

**Discovery (D2):**
* успешное обнаружение полной структуры (с новым flush_order) — PASS;
* успешное обнаружение при отсутствии необязательной incidents/ — PASS;
* корректная обработка существующей incidents/ (принимается, содержимое
  не инспектируется и не изменяется) — PASS;
* граница инспекции: произвольное содержимое incidents/ не инспектируется
  (R3 не реализует incident management) — PASS;
* файл с именем incidents — отказ fail-closed без изменений объекта — PASS;
* отказ при отсутствии обязательного каталога (acks удалён; metadata
  удалена — прежнее поведение сохранено) — PASS ×2;
* отказ при неизвестной записи корня (объект сохраняется) — PASS;
* reparse-защита R3-B сохранена и расширена: symlink на месте acks —
  PathRedirectionError без чтения через ссылку — PASS; symlink на месте
  incidents — PathRedirectionError — PASS; висячая ссылка incidents —
  PathRedirectionError — PASS;
* отсутствие побочных изменений на диске (полное дерево байт-идентично
  до/после, включая incidents/) — PASS;
* discovery не создаёт каталоги (после успеха и после отказа) — PASS;
* повторная инициализация по-прежнему отказывает — PASS.

**Сводный контроль:** roundtrip init → discovery с новым паспортом и
полной раскладкой — PASS.

## 7. Полный прогон тестов

| Набор | Команда | Результат (Linux, Python 3.12.16, pytest 9.0.2) |
|---|---|---|
| База ДО изменений (R3+R2) | `python3 -m pytest verification/h7_6_r3 verification/h7_6_r2 -q` | **318 passed, 18 skipped** (совпадает с зафиксированной базой сверки R4) |
| Полная регрессия ПОСЛЕ R3-C | `python3 -m pytest verification/h7_6_r3 verification/h7_6_r2 -q` | **356 passed, 0 failed, 18 skipped** (318 базовых + 36 новых R3-C + 2 дополнительных варианта параметризации flip-теста) |
| R3 отдельно | `python3 -m pytest verification/h7_6_r3 -q` | **252 passed, 9 skipped** |
| R2 отдельно | `python3 -m pytest verification/h7_6_r2 -q` | **104 passed, 9 skipped** |
| Структурный аудит R3 (`test_negative_constraints.py`) | в составе набора | PASS: модульный состав storage неизменен (6 файлов); os.makedirs только в initialize.py; discovery без write-API; отсутствие R5–R9 (recovery/replay/snapshot/retention/witness/брокерских импортов); запрет автоматических действий |

Промежуточный прогон ПОСЛЕ производственных правок и ДО правок
существующих тестов дал ровно 4 ожидаемых отказа — все четыре вызваны
целенаправленными изменениями D1/D2 (устаревшие ожидания перечня корня
без acks ×3 и flip параметризации порядка ×1); после правок разрешённой
тестовой области — 0 failed.

### Windows-only тесты (отдельный список)

| Набор | Количество | Статус на Linux |
|---|---|---|
| REAL_WINDOWS_ONLY-скипы R3 (`os.name != "nt"`) | 9 | **NOT RUN** (skip с явной причиной REAL_WINDOWS_ONLY) |
| REAL_WINDOWS_ONLY-скипы R2 | 9 | **NOT RUN** (skip с явной причиной REAL_WINDOWS_ONLY) |
| Итого в регрессии 356 passed / 18 skipped | 18 | все 18 skip = REAL_WINDOWS_ONLY; ни один Windows-only тест не записан в PASS |

Реальные Windows-проверки (kernel32/GetVolumeInformationW, junction/
mount point, reparse-граница на NTFS, полный Windows-прогон команды
`py -3.11 -m pytest verification/h7_6_r3 verification/h7_6_r2 -q`)
выполняются владельцем на целевой платформе. НИКАКИХ заявлений о
Windows-приёмке не делается: R3 (включая R3-C) Windows-приёмку НЕ
прошла.

## 8. Совместимость и поведение валидации (честно)

* Паспорт, записанный ДО R3-C со старым порядком
  `flush_order = [EJ, PJ, AJ]`, после R3-C НЕ проходит строгую
  валидацию (`StorageFormatInvalidError`): нормативное значение
  версии 1 теперь PJ → EJ → AJ. Это прямое следствие решения D-1
  (значение поля — часть нормы версии 1; схема не расширялась и
  версия не поднималась). Обратной совместимости со старым значением
  нет — по ТЗ R3-C §1 «старый порядок … отклоняется».
* Существующие хранилища, инициализированные до R3-C, структурно
  отличаются отсутствием `acks/`; discovery такого хранилища отказывает
  (обязательный каталог). Миграции/автоисправления НЕТ и быть не
  может (запрет авто-миграции; SCHEMA_VERSIONING; решение владельца —
  переинициализация только явной владельческой операцией в
  соответствии с §3.8 и запретом повторного init поверх непустого
  корня — владелец решает владерческим runbook'ом вне R3).
* Публичный API R3 сохранён: `StorageRoot.from_path(...)`,
  `init_storage(...)`, `discover_storage(...)` — сигнатуры без
  изменений; `open_storage`, `profile`, `format_document` не введены;
  обёрток для R4 нет (ТЗ R3-C §3).

## 9. Намеренно НЕ реализовано (перечень)

* Реализация R4–R9: flush-координатор, SegmentStore/MetadataStore/
  AckStore, VERIFY-0, ack-файлы, metadata-файлы, recovery, replay,
  snapshots-записи, incidents-записи, retention/rotation, witness,
  авто-миграция — ничего не создано (в коде, раскладке и тестах).
* Файлы внутри `acks/` и `incidents/` не создаются и не инспектируются;
  шаблонный контроль `incident-<n:06d>.json` / `ack-<G:06d>.json`
  (гейт N0, документ 2 §1.2) — предмет будущих этапов, не R3-C.
* Incident management НЕ реализован: наличие `incidents/` — только
  допустимая владельческая область структуры (ТЗ R3-C §2).
* Семиполевая схема паспорта §3.4 не расширена (без storage_id, UUID,
  profile, witness-полей, ack-полей); `storage_schema_version` остаётся 1.
* Отображение имён артефактов R4 на раскладку R3 (сегменты
  `seg-…` Stage 0 §3.1 против `segment-…` документа 2 §1; каталоги
  `journals/<journal>/` против `segments/pj|ej|aj/`) НЕ решается R3-C —
  ТЗ R3-C его не содержит; фиксируется как ОТКРЫТЫЙ вопрос для ТЗ R4
  (владелец).
* Автоматические действия (создание каталогов discovery, исправление
  структуры, откат частичной инициализации, авто-повтор) отсутствуют —
  как и прежде.

## 10. Проверка защищённой поверхности (SHA-256)

Снапшоты ДО/ПОСЛЕ (409 записей: `durable_persistence/platform/**`,
`verification/h7_6_r2/**`, `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/**`,
`01_DOCUMENTATION/**`, `storage/root.py`, `storage/errors.py`,
`storage/__init__.py` (вне разрешённой области), корневой
`SHA256_MANIFEST.txt`, `durable_persistence/__init__.py`):
**diff = 0, все 409 byte-identical** (сравнение файлов снапшотов;
никакой нормализации переводов строк — снапшоты по `sha256sum`,
изменённые файлы в снапшот не входят).

| Область | Результат |
|---|---|
| R2 (`durable_persistence/platform/**`) | byte-identical |
| Тесты и seam R2 (`verification/h7_6_r2/**`) | byte-identical |
| H2 (`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/**`) | byte-identical |
| Stage 0 и прочая документация (`01_DOCUMENTATION/**`) | byte-identical |
| R3-B `root.py` и `errors.py` (reparse protection) | byte-identical |
| `storage/__init__.py` (публичные экспорты не менялись) | byte-identical |
| Корневой `SHA256_MANIFEST.txt` | без изменений |
| Переводы строк | LF сохранены; CRLF не введены (`file`-проверка изменённых файлов) |

### SHA-256 изменённых/созданных файлов (после R3-C)

| Файл | SHA-256 |
|---|---|
| `durable_persistence/storage/format_manifest.py` | `1f1518fd59e4b68034215be9085cd15c817c4053b8dec99e1edbc35c682117d0` |
| `durable_persistence/storage/initialize.py` | `952b664b39340284b70f52a44bcf778e9e9ffe32f566fde489cf337eb3730b90` |
| `durable_persistence/storage/discovery.py` | `1489bfb3366d5fc8da9e5904dfe6bf20fe171e29db10c5513f513182c2af417e` |
| `verification/h7_6_r3/test_r3c_normative_alignment.py` (новый) | `22f41b1702021fc0fc069e11eb984b1a776092d1f9e9d18970e9ed8766e17c54` |
| `verification/h7_6_r3/test_format_manifest.py` | `661bb97254dbd30f02863a33da060a8fc4e4a72f10caf155c7a79d13d22d4ba2` |
| `verification/h7_6_r3/test_initialization.py` | `09feecfcfa53d4061ce5bf0f5065205a588c80ea5968721cc5a28493421540a3` |
| `verification/h7_6_r3/test_discovery.py` | `ddc58a65ca0189cbb73195cacd56ea526b275dba59e9e9dac2b6e8443a58a909` |

## 11. Оставшиеся ограничения

1. **Windows-приёмка не выполнялась.** Все результаты — Linux-прогон
   исполнителя (Python 3.12.16). Команда ТЗ `py -3.11 -m pytest …`
   выполняется владельцем на Windows; 18 REAL_WINDOWS_ONLY-тестов —
   NOT RUN на Linux. R3-C НЕ делает R3 принятой стадией.
2. **Durability не заявляется.** Namespace durability остаётся UNPROVEN
   (U9) до R8-B; примитив R2 доказывает долговечность содержимого
   файла, не имён/каталогов после потери питания. R3-C это не меняет.
3. **Имена артефактов будущих циклов** (`seg-…/meta-…` Stage 0 §3.1
   против `segment-…/metadata-…/ack-…` документа 2 §1) остаются
   открытым владельческим вопросом для ТЗ R4; R3-C осознанно не
   переименовывал существующую раскладку (ТЗ §0: не менять
   существующую структуру R3; R4 адаптируется к API R3).
4. **TOCTOU/subst-ограничения R3-B** наследуются без изменений
   (проверка по компонентам не атомарна; redirect уровня буквы диска
   не обнаруживается) — зафиксировано в root.py, не ослаблялось.
5. **Существующие pre-R3-C хранилища** (без `acks/` или со старым
   значением flush_order) после R3-C валидацию не проходят (см. §8);
   пути их обработки — владельческое решение, R3-C никакой
   миграции не выполняет.
6. Регрессионный прогон выполнялся интерпретатором 3.12.16, а не
   3.11 (бинарный 3.11 в среде исполнителя отсутствует; `py -3.11` —
   Windows-команда владельца). Предыдущие этапы документированы тем же
   интерпретатором — сравнимость результатов сохранена.

## 12. Чёткий итоговый статус

```
R3-C IMPLEMENTATION: COMPLETE
BASE COMMIT: 317aa16a5eb442e6726ba90e9f5dda934d4ee639
D1 FLUSH_ORDER: PASS (PJ → EJ → AJ; journal_ids без изменений;
  схема/версия/штамп — без изменений; старый порядок отклоняется)
D2 STORAGE LAYOUT: PASS (acks/ в init-раскладке в нормативном
  расположении документа 2 §1; incidents/ — допустимая необязательная
  запись discovery, не создаётся; обязательные каталоги проверяются;
  reparse-граница R3-B расширена; API R3 не менялся)
R3 TESTS: PASSED 252 / FAILED 0 / SKIPPED 9 (все skip = REAL_WINDOWS_ONLY)
R2 REGRESSION: PASS (104 passed / 0 failed / 9 skipped; R2+R3 вместе:
  356 passed / 0 failed / 18 skipped)
PROTECTED SHA: MATCHED 409/409 (R2, H2, Stage 0/документация, R2-тесты,
  root.py, errors.py, __init__.py, корневой SHA256_MANIFEST.txt);
  FAILED: 0
WINDOWS-ONLY TESTS: NOT RUN (18 REAL_WINDOWS_ONLY skip; Windows-прогон
  и приёмка — обязанность владельца; НИКАКИХ заявлений о Windows-приёмке)
R4 IMPLEMENTATION: NOT STARTED
ZIP: SAMSUNG_V4_H7_6_R3_CORRECTION_C.zip
REPORT: verification/h7_6_r3/R3_C_CORRECTION_AUDIT_REPORT.md
```

R3-C устраняет нормативные расхождения F-1/F-2 и не создаёт новых
отклонений от ратифицированных документов. R3 по-прежнему НЕ является
принятой стадией до реального Windows-прогона владельца. Реализация R4
не начиналась и начинается только по отдельному ТЗ владельца.
