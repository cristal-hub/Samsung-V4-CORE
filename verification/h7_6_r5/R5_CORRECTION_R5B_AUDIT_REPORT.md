# SAMSUNG V4 CORE — H7.6 — CORRECTION R5-B
# R5_CORRECTION_R5B_AUDIT_REPORT.md
# SAFE READ-ONLY INVENTORY — SYMLINK / JUNCTION / REPARSE-POINT TRAVERSAL

**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.
**Дата:** 2026-12-10 (Europe/Moscow).
**Предыдущие поставки:** R5 implementation (`e4bc96e`→поставка) +
CORRECTION R5-A (baseline `db72b95`, поставка `55d0236`).

---

## 1. Исходный HEAD

`55d0236413515e8a604e9d71bcea92f7cecd96e2` (ветка main).
HEAD совпадает с заданным, рабочее дерево чистое до правок; R5-A
включена в baseline (все 9 файлов поставки R5-A — побайтовое
совпадение проверено перед checkout).

## 2. Перечень изменённых/новых файлов

Разрешённые области — только `durable_persistence/recovery/**` и
`verification/h7_6_r5/**`:

| Файл | Статус | Содержание изменения |
|---|---|---|
| `durable_persistence/recovery/discovery.py` | изменён | no-follow inventory: reparse-граница корня и каждого поддерева ДО перечисления; no-follow-проверка каждой записи; честные пометки переадресаций |
| `durable_persistence/recovery/engine.py` | изменён | reparse-граница корня в трёх местах перечисления корня (`_read_root_entries`, INITIALIZE_NEW-диагностика, fallback BLOCKED-отчёта) |
| `verification/h7_6_r5/test_correction_r5b.py` | НОВЫЙ | 14 тестов RB1–RB6, RB8, RB9 (POSIX, 8 passed) + WJ1–WJ5 (Windows junction, win32-only, 5 skipped на POSIX) |
| `verification/h7_6_r5/R5_CORRECTION_R5B_AUDIT_REPORT.md` | НОВЫЙ | настоящий отчёт |

Больше НИ ОДНОГО файла не изменено; protected paths не тронуты
(см. п. 12).

## 3. Причина дефекта R5-A

В `discover_for_recovery()` предварительный сбор inventory
(`inventory_storage_tree`) выполняется ДО вызова R3
`discover_storage()`. Реализация R5-A использовала:

* `os.path.isdir(target)` — СЛЕДУЕТ по символическим ссылкам (и по
  junction/reparse на Windows);
* `os.path.isfile(full)` — СЛЕДУЕТ по ссылкам;
* `os.listdir(target)` — перечисляет ЦЕЛЕВОЙ каталог ссылки.

Следовательно, R5 мог перечислить содержимое внешнего каталога и
прочитать внешние файлы ещё до того, как R3 `discover_storage()`
выполняет свою reparse-границу и обнаруживает перенаправление.
Это нарушало принцип: «лучше честно остановить recovery с корректной
диагностикой, чем незаметно прочитать данные за пределами storage
root».

## 4. Новый no-follow inventory

Минимальное локальное исправление в пределах существующей
архитектуры (переписывания R5 нет):

1. **Корень (§5.4 ТЗ):** ПЕРЕД любым перечислением вызывается
   публичный read-only helper R3-B
   `ensure_no_path_redirection(root_path)` — lstat каждого компонента
   пути корня; обнаруженная переадресация → `PathRedirectionError` R3
   пробрасывается КАК ЕСТЬ (ничего не листится; к исключению
   прикрепляется пустой частичный инвентарь с честной пометкой «.»).
2. **Каждое поддерево (§5.1 ТЗ):** ПЕРЕД `listdir` поддерева
   вызывается `ensure_no_path_redirection(root_path,
   relative_parts=(relative,))`. Переадресованный каталог НЕ
   перечисляется: путь помечается в `uninventoried_paths`, добавляется
   предупреждение («NOT inventoried … NOT followed … NOT read … R3
   discover_storage classifies the redirection»), обход ПРОДОЛЖАЕТСЯ
   — собирается остальное безопасное дерево (§6 ТЗ: partial inventory
   сохраняется; исходная ошибка R3 не маскируется).
3. **Каждая запись (§7 ТЗ):** `os.path.isfile()` заменён на
   `_plain_regular_file()` — `os.lstat` БЕЗ следования: обычный файл
   без `S_ISLNK` и с нулевым `st_reparse_tag` (ноль-тег, а не
   membership: документированный перечень `stat.IO_REPARSE_TAG_*` НЕ
   исчерпывающий — тот же контракт, что в R3-B). Запись-
   не-обычный-файл (symlink/junction/reparse/каталог) НЕ открывается,
   НЕ читается, digest НЕ вычисляется — классифицируется СУЩЕСТВУЮЩИМ
   правилом неизвестных артефактов `UnknownArtifactError`
   (H76-B-28N); ошибка lstat — честная пометка недоступности
   (`PathUnavailableError`, B-37N), не «неизвестный артефакт».
4. **Diagnostика incidents:** содержимое читается, как и в R5-A,
   ТОЛЬКО для повреждённых записей (A-3) — но ТОЛЬКО после
   no-follow-проверки записи; symlink-запись никогда не открывается.
5. **Engine (3 места перечисления корня):** `_read_root_entries`
   (гейт N-17), INITIALIZE_NEW-диагностика, fallback BLOCKED-отчёта —
   перед `listdir` корня добавлена та же reparse-граница;
   `PathRedirectionError` сохраняется как есть / честная пометка
   «неинвентаризируем», не «пусто».

Запрещённые единственные проверки (`os.path.isdir()` /
`os.path.isfile()` как единственная проверка безопасности) в
inventory устранены: `isdir` вызывается теперь ТОЛЬКО после
пройденной reparse-границы поддерева (различение отсутствует/файл),
`isfile` не используется вовсе.

## 5. POSIX symlink — как обрабатываются

* `os.lstat()` не проходит ссылки (документированное поведение) —
  `stat.S_ISLNK(st.st_mode)` у компонента пути → отказ ДО обращения;
* переадресованный каталог раскладки: НЕ перечисляется, честная
  пометка в `uninventoried_paths`, классификация — за R3
  (`discover_storage` проверяет те же поддеревья тем же helper'ом и
  штатно поднимает `PathRedirectionError` → H76-B-37N);
* symlink-файл (даже с именем, совпадающим с закрытым шаблоном):
  не открывается/не читается, `H76-B-28N` (существующая
  классификация, новые коды не вводятся);
* symlink в позиции storage root: перечисление не начинается
  (граница в `_read_root_entries` до listdir), R3-исключение
  сохраняется;
* покрытие — тесты RB1–RB6 (POSIX), включая доказательство
  отсутствия обхода (п. 8).

## 6. Windows junction / reparse points — как обрабатываются

* `os.path.islink()` НЕ используется как достаточная проверка: он не
  различает junction/mount points/иные reparse-объекты;
* отказ выполняется по ЛЮБОМУ ненулевому `st_reparse_tag`
  (`os.lstat(...).st_reparse_tag`, Python ≥ 3.8) — junction
  (IO_REPARSE_TAG_MOUNT_POINT), точка монтирования тома, symlink,
  фильтр-драйверные теги: контракт R3-B `_reject_if_reparse`,
  переиспользован через публичный helper, без копирования реализации;
* дополнительно проверяется `stat.S_ISLNK(st.st_mode)`
  (POSIX-ветка и страховка на Windows);
* Windows-специфичные тесты WJ1–WJ5 создают РЕАЛЬНЫЕ junction
  документированным Windows-механизмом (`_winapi.CreateJunction`) для
  journals/metadata/journal subdir/acks/storage-root-position — они
  НЕ подменены symlink-тестом;
* на текущей среде (Linux) эти тесты СКИПАЮТСЯ целиком с явной
  причиной (см. п. 10/11) — skipped не выдаётся за passed.

## 7. Как предотвращается перечисление внешнего каталога

Порядок операций в `inventory_storage_tree` после коррекции:
reparse-граница корня → (только если безопасно) listdir корня →
проверка шаблона корня → для КАЖДОГО поддерева: reparse-граница →
(только если безопасно) listdir → для КАЖДОЙ записи: сопоставление
шаблону → lstat no-follow → (только обычный файл) — в инвентарь;
содержимое снимков не читается (B-4), incidents — только A-3-
диагностика для проверенных обычных файлов. Альтернативной операции
«сначала попытаться, потом понять» не существует: обращение к
переадресованному пути не выполняется ни в одной ветке. Доказательство
— spy-тесты (п. 8): тест ПАДАЕТ, если R5 вызвал `os.listdir`/`open`
для внешнего пути.

## 8. Доказательство отсутствия обхода (§8.3 ТЗ)

Spy-инфраструктура в `test_correction_r5b.py`: обёртки над
`os.listdir` и `builtins.open` записывают ВСЕ пути, к которым
обратился R5 во время прогона (активируются ПОСЛЕ сборки хранилища,
чтобы фазы build не попадали в запись). Тесты RB1–RB4, RB6, RB9
утверждают: ноль обращений к путям вне storage root (внешний vault с
`secret.txt`/`root-file.txt`), и содержимое внешнего каталога не
попало ни в одно поле inventory (`_assert_no_external_names`).
RB5/WJ5: ноль обращений к РЕАЛЬНОМУ корню за symlink/junction
(перечисление корня не начинается). Одного утверждения о BLOCKED
недостаточно — требование ТЗ выполнено буквально.

## 9. TOCTOU limitations (честные ограничения)

* Проверка `lstat` → `listdir`/`open` НЕ атомарна: возможна
  конкурентная подмена пути между проверкой и обращением (то же
  ограничение документировано в шапке Correction R3-B). R5-B НЕ
  заявляет абсолютную защиту от TOCTOU;
* redirect уровня буквы диска (subst) не обнаруживается (наследуется
  от R3-B);
* гейты N2–N4 (R4-хелперы, защищённые пути) адресуют пути, прошедшие
  no-follow-проверку на N0/R3; между проверками N0 и N2–N4 остаётся
  тот же документированный TOCTOU-интервал; R4 не изменялся;
* новая подсистема файлового доступа НЕ добавлялась (§5.5 ТЗ):
  используется максимально консервативная проверка в пределах
  текущей архитектуры + публичный read-only контракт R3.

## 10. Результаты всех тестов (Linux, Python 3.12.x песочницы; см. п. 11)

```
python3 -m pytest verification/h7_6_r5 -q  → 104 passed, 5 skipped   (0 failed)
python3 -m pytest verification/h7_6_r4 -q  → 210 passed, 3 skipped   (0 failed)
python3 -m pytest verification/h7_6_r3 -q  → 250 passed, 9 skipped, 2 failed
python3 -m pytest verification/h7_6_r2 -q  → 103 passed, 9 skipped, 1 failed
```

* **R5 (104 passed)** = 96 тестов R5-A (включая CA1–CA5/CB1–CB9 и
  обновлённые C24/F_N07(в)) + 8 новых POSIX-тестов R5-B:
  RB1 journals-symlink, RB2 metadata-symlink, RB3 journal-subdir-
  symlink, RB4 acks-symlink, RB5 root-symlink, RB6 symlink-файл,
  RB8 R5-A regression, RB9 read-only с symlink;
* **Ни один существующий тест не ослаблен и не изменён.**

### Известные ранее структурные конфликты R2/R3 (п. 11 ТЗ)

| Тест | Статус на baseline `55d0236` | Статус после R5-B |
|---|---|---|
| r2 `TestTW7ExternalModificationContext::test_boundary_no_recovery_in_r2` | FAILED | FAILED (сохраняется) |
| r2 `TestStructuralForbiddenAPIs::test_no_forbidden_tokens_in_production_sources` | FAILED | **PASSED** (см. ниже) |
| r3 `TestStructuralNoFutureStages::test_no_trading_or_broker_imports` | FAILED | FAILED (сохраняется) |
| r3 `TestStructuralNoFutureStages::test_no_future_stage_directories_created` | FAILED | FAILED (сохраняется) |

Честная фиксация изменения набора r2 (2 → 1 failure): единственное
нарушение token-скана было `('durable_persistence/recovery/discovery.py', '.tmp')`
— упоминание литерального токена в DOCSTRING гейта N0 поставки R5-A
(ложное срабатывание: код никогда не использовал temp-инфраструктуру).
При обязательном для R5-B дополнении шапки модуля разделом
CORRECTION R5-B та же формулировка перефразирована без литерала
(«временные/backup-суффиксы и witness-подобные» — смысл закрытого
перечня документ 2 §1.2 сохранён). ТЕСТ R2 НЕ ИЗМЕНЯЛСЯ (проверено
прогоном на чистом `55d0236`: тест по-прежнему FAILED без правок
R5-B); нарушение исчезло потому, что литерал действительно отсутствует
в production-источниках. Смысловое содержание документации сохранено;
поведенческих изменений это не несёт. Остальные три конфликта
(R4/R5-этапные каталоги и recovery-токены в замороженных сканах R2/R3)
сохраняются и в рамках R5-B не исправлялись.

## 11. Windows-only skipped tests (НЕ считаются пройденными)

На Linux-среде СКИПАЕТСЯ целиком класс `TestWindowsJunctionReparse`
(WJ1–WJ5) с ЯВНОЙ причиной: «Windows junction/reparse tests require a
real Windows host …; on this host they are SKIPPED, not passed;
POSIX symlink no-follow coverage lives in the POSIX tests of this
module». Это РОВНО 5 skipped набора r5 (5 skipped = 5×WJ;
REAL_WINDOWS_ONLY-скипы прежних наборов: 3 в r4, по 9 в r2/r3 —
не считаются пройденными). При запуске на Windows-host тесты WJ1–WJ5
выполняют РЕАЛЬНЫЕ junction через `_winapi.CreateJunction`; WJ5
(junction в позиции storage root) при невозможности создания в среде
даёт ЯВНЫЙ skip с причиной ошибки создания — не подменяется symlink.

## 12. Подтверждение неизменности защищённых путей

`git status --porcelain` относительно `55d0236`: изменены ТОЛЬКО
`durable_persistence/recovery/discovery.py`, `engine.py` и добавлены
два файла в `verification/h7_6_r5/`. НЕ изменены:
`durable_persistence/platform/**` (R2), `storage/**` (R3, включая
R3-B `root.py` — helper переиспользуется импортом, без модификации),
`flush/**` (R4/R4-A), H2 validators, H7.3/H7.3.1/H7.4/H7.5, документы
Stage 0, Owner Ratification, verification R2/R3/R4. Никаких новых
H76-кодов, публичных исключений, enum-значений, состояний
RecoveryOutcome, manifest-изменений; ACK_COMMIT/схемы сегментов/
metadata/ACK не тронуты; R6/R7/RESUME не реализованы; broker API/
live orders/execution activation отсутствуют.

## 13. Подтверждение read-only поведения

* AST-аудит G62/G63 прежней поставки проходит в полном составе:
  ноль write-операций во всех production-модулях R5, `open` — только
  `rb`; запрещённых импортов нет (импорт `storage.root` разрешён —
  R5 уже импортирует модули storage);
* RB9: no-follow дайджест внешнего каталога И хранилища до/после
  recovery идентичен (ни создания, ни изменения, ни удаления, ни
  переименования, ни создания каталогов);
* RB1: то же для сценария journals-symlink; внешние файлы не
  открыты (spy);
* N-07(v): ack на диске не исправляется (CA1/RB8).

## 14. Подтверждение сохранения R5-A N-07(v) semantics

RB8 явно регрессирует ключевые инварианты R5-A после изменений R5-B:
confirmed_generation = K = 1 (кандидат G=2 НЕ включён);
next_generation = G = 2; per_journal_boundaries — подтверждённого ACK
ack-000001 (K); кандидат отдельный (`partial_ack_candidate`,
cascade_passed=True — диагностическая N2–N4); RECOVERY_COMPLETE не
эмитируется (outcome=None, full_protocol_outcome=None); honest
statements содержат «полный каскад N2–N6 НЕ выполнен», «кандидат НЕ
принят как подтверждённое поколение», «продолжение записи … НЕ
разрешается этим результатом R5». Полный прежний набор CA1–CA5/
CB1–CB9 продолжает проходить без изменений.

## 15. SHA-256 изменённых/новых файлов

```
durable_persistence/recovery/discovery.py            1260b65a0160360b0879dce714a6ab5b3fade0e24cd6c467f8a6c683ba32e828
durable_persistence/recovery/engine.py               139ef3d63cdb0f72cf47e70771255e81ae935a05fb8212037919e8f21ce818a0
verification/h7_6_r5/test_correction_r5b.py          30cece7e3144c7b5d19364b563196fb3c02f5b9eacf6c680b393c9cf11bcf157
```
SHA-256 финализированного отчёта и ZIP-архива — в текстовом delivery
report поставки (не включаются в собственную таблицу).

## 16. Честная оценка покрытия

* POSIX symlink: покрыты все случаи §8.1 ТЗ (1–7) с доказательством
  отсутствия обхода; среда Linux — тесты выполнялись фактически;
* Windows junction/reparse: тесты написаны с РЕАЛЬНЫМ Windows-
  механизмом, но на текущей Linux-среде СКИПАЕТСЯ — выполнение
  junction-ветки НЕ заявляется;
* TOCTOU: защита НЕ абсолютна (п. 9) — заявляется только
  консервативная no-follow проверка перед каждым обращением в
  пределах однопоточного прогона, как и в документации R3-B.
