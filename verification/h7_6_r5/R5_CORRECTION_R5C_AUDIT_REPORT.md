# SAMSUNG V4 CORE — H7.6 — CORRECTION R5-C
# R5_CORRECTION_R5C_AUDIT_REPORT.md
# FINAL NO-FOLLOW PATH COMPONENT GUARD

**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.
**Дата:** 2026-12-10 (Europe/Moscow).
**Предыдущие поставки:** R5 implementation, CORRECTION R5-A
(`55d0236`), CORRECTION R5-B (baseline `823055e`).

---

## 1. Исходный HEAD

`823055eccc8685decb1a44e2163c888451946d8f` (ветка main). HEAD
совпадает с заданным; рабочее дерево чистое до правок; все 4 файла
поставки R5-B — побайтовое совпадение с baseline (проверено перед
checkout). Commit/push/PR/merge НЕ выполнялись.

## 2. Два найденных дефекта (по аудиту R5-B)

**Дефект A (INITIALIZE_NEW, порядок проверок).** В
`engine.recover()` ветка INITIALIZE_NEW вызывала
`os.path.isdir(root_path)` ДО reparse-проверки. `os.path.isdir`
СЛЕДУЕТ по ссылкам: для корня-symlink на внешний каталог условие
принимало ветку перечисления, и только затем срабатывал guard —
т.е. операция, следующая по переадресованному пути, выполнялась до
проверки его компонентов (нарушение главного принципа ТЗ §10).
Дополнительно переадресация могла быть подменена сообщением
«корень пуст»/«не существует» без указания причины.

**Дефект B (POSIX, полнота проверки компонентов).** Публичный R3
helper `ensure_no_path_redirection` (protected, R3-B) проверяет путь
КАК ДАН (lstat полного пути — переадресация ПОСЛЕДНЕГО компонента)
и компоненты корня в Windows-каноническом разложении
(`_windows_path_components` построен на `ntpath.splitdrive`). На
POSIX родительские компоненты абсолютного пути («/a/b/root»)
проверялись не полностью: symlink в ЛЮБОМ родительском компоненте
резолвился ядром при последующих обращениях. При этом N-17 гейт
`os.path.isdir(root_path)` в `_run_protocol` тоже следовал по
родительским ссылкам до guard'а.

## 3. Исправления

**Fix A — INITIALIZE_NEW (`engine.py`).** Новый порядок: (1)
no-follow проверка пути `ensure_no_redirection_for_recovery` — ПЕРЕД
`os.path.isdir`; (2) при `PathRedirectionError` — ни `isdir`, ни
`listdir`/`scandir`, ни открытие содержимого НЕ выполняются;
(3) при успешной проверке — только затем существование/тип каталога;
(4) только после этого перечисление корня. Формат INITIALIZE_NEW
диагностики сохранён (три ветки): для переадресации `entries`
принудительно `None` и добавлена честная пометка в СУЩЕСТВУЮЩЕМ
формате отчёта — state_note «корень переадресован — содержимое НЕ
перечислялось» + diagnostics с причиной (no-follow guard, путь не
следован, исходная классификация R3 сохранена). Переадресованный
путь НЕ превращается в «успешно пустой каталог» («пуст»-ветка не
достижима для переадресации). Новых исключений, H76-кодов,
RecoveryOutcome нет; при `redirection_note=None` поведение
побайтово прежнее (R5-A/R5-B регрессии не затронуты).

**Fix A-2 — hoist guard в `_run_protocol` (тот же главный принцип).**
`ensure_no_redirection_for_recovery(root_path)` выполняется в
`_run_protocol` ДО `os.path.isdir` гейта N-17 (который следует
ссылкам). Отсутствующие компоненты guard пропускает нормативно —
StorageRootNotFoundError не изменён; Windows-поведение не изменено
(тот же R3 helper, теперь просто раньше).

**Fix B — POSIX path components (`discovery.py`, приватный helper).**
Небольшой приватный helper В СУЩЕСТВУЮЩЕМ модуле (план §16.3 —
перечень модулей закрыт; G63-аудит «ровно 10 модулей» проходит БЕЗ
изменения каких-либо тестов):

* `ensure_no_redirection_for_recovery(root_path)`: ЛЮБАЯ платформа —
  публичный R3 helper `ensure_no_path_redirection` (контракт R3 без
  изменений; Windows продолжает использовать РОВНО его — ТЗ §4 п.7);
  POSIX + абсолютный путь — ДОПОЛНИТЕЛЬНО
  `_posix_parents_no_redirection`;
* `_posix_parents_no_redirection`: лексическое разложение по «/»
  (БЕЗ realpath/normpath/startswith-эвристик — ТЗ §4 п.6); каждый
  СУЩЕСТВУЮЩИЙ компонент от корня ФС до storage root включительно —
  `os.lstat` БЕЗ следования; отказ по `stat.S_ISLNK` ИЛИ любому
  ненулевому `st_reparse_tag` (перечень IO_REPARSE_TAG_* не
  исчерпывающий — проверяется ноль-тег, контракт R3-B) →
  СУЩЕСТВУЮЩЕЕ `PathRedirectionError` R3; FileNotFoundError —
  компонент отсутствует (пройти нельзя, переадресацией быть не
  может) — проверка завершается; прочие ошибки lstat — fail-closed
  СУЩЕСТВУЮЩИМ `PathUnavailableError`; недопустимые символы —
  `InvalidPathError`; компоненты «.»/«..» — явный fail-closed отказ
  (их промежуточная резолюция выполняется ядром и может пройти по
  ссылке — гарантия «без следования» для таких путей не
  обеспечивается, честный отказ вместо тихой «проверки»);
  относительные пути — только R3 helper (контракт R3 не меняется —
  ТЗ §5).

Новая подсистема доступа к файловой системе НЕ добавлена (ТЗ §4
п.8): os.lstat + один helper; дублирования реализации R3 нет.

## 4. POSIX coverage

Тесты `test_correction_r5c.py` (10, все passed на Linux):

| Тест | Сценарий §5 | Результат |
|---|---|---|
| RC1 | обычный абсолютный путь без ссылок — ПРОВЕРКА проходит (guard возвращает None) | passed |
| RC1b | абсолютный путь — контракт R3 НЕ изменён (штатный InvalidPathError «no explicit drive component», guard отказов не добавляет) | passed |
| RC2 | обычный относительный путь — e2e штатный протокол | passed |
| RC3 | абсолютный путь с отсутствующими компонентами — нормативный StorageRootNotFoundError | passed |
| RC4 | symlink в РОДИТЕЛЬСКОМ компоненте storage root — BLOCKED ДО перечисления | passed |
| RC5 | symlink в БОЛЕЕ РАННЕМ компоненте (2 реальных компонента после) — BLOCKED ДО перечисления | passed |
| RC6 | INITIALIZE_NEW + root-symlink — ни isdir/listdir/scandir/open, отчёт НЕ утверждает «пуст» | passed |
| RC7 | INITIALIZE_NEW обычный корень — формат диагностики БЕЗ ИЗМЕНЕНИЙ | passed |
| RC8 | R5-B не ослаблен (acks-symlink: no-follow, R3-классификация, honest uninventoried) | passed |
| RC9 | относительные граничные случаи (пустое → StorageInitRefusedError-семантика; полное → штатно) | passed |

Spy (§5) контролирует **os.listdir, os.scandir И builtins.open**:
RC4/RC5/RC6/RC8 доказывают НОЛЬ обращений к реальному каталогу за
ссылкой (перечисление, сканирование, открытие); read-only —
no-follow дайджесты storage root до/после идентичны; исходная
причина отказа сохраняется (`PathRedirectionError` → H76-B-37N, не
общая ошибка inventory).

Замечание о RC1b (честная фиксация): в защищённом контракте R3
`from_path` абсолютный POSIX-путь без drive-компонента получает
штатный `InvalidPathError` («no explicit drive component») — это
СУЩЕСТВУЮЩАЯ классификация R3, R5-C её не меняет; полный e2e прогон
по абсолютному пути в этой поставке нормативно завершается этим
отказом R3, поэтому требование §4 B «проверка должна проходить»
проверяется на уровне самой проверки (RC1), а e2e-успех — на
относительных путях (RC2/RC9), как и во всех прежних наборах
(Windows-пути с ЯВНЫМ drive — нормативная ветка R3).

## 5. Windows coverage и skipped tests

Windows-контракт НЕ изменён (ТЗ §4 п.7): Windows продолжает
использовать публичный R3 helper `ensure_no_path_redirection`;
POSIX-компонентный guard активируется только при
`os.name == "posix"` и `os.path.isabs`. Windows junction/reparse
покрытие — без изменений: тесты WJ1–WJ5 `test_correction_r5b.py`
(РЕАЛЬНЫЕ junction через `_winapi.CreateJunction`; на текущей
Linux-среде СКИПАЕТСЯ класс целиком с ЯВНОЙ причиной — 5 skipped
набора r5, skipped НЕ считаются пройденными). Новых win32-only
тестов не требуется: контракт Windows не менялся (добавленный
POSIX-guard на Windows не активируется).

## 6. Результаты всех тестов (Linux, Python 3.12.16)

```
python3 -m pytest verification/h7_6_r5 -q  → 114 passed, 5 skipped   (0 failed)
python3 -m pytest verification/h7_6_r4 -q  → 210 passed, 3 skipped   (0 failed)
python3 -m pytest verification/h7_6_r3 -q  → 250 passed, 9 skipped, 2 failed
python3 -m pytest verification/h7_6_r2 -q  → 103 passed, 9 skipped, 1 failed
```

* **R5: 114 passed** = 96 (R5-A) + 8 (R5-B POSIX) + 10 (R5-C);
  5 skipped = 5 × WJ (Windows-only). Ни один прежний тест не
  изменён и не ослаблен.
* Известные структурные конфликты R2/R3 (не исправлялись, как и
  требуется): r3 `test_no_future_stage_directories_created`,
  `test_no_trading_or_broker_imports` — FAILED (сохраняются);
  r2 `test_boundary_no_recovery_in_r2` — FAILED (сохраняется);
  r2 token-scan — PASSED (состояние R5-B, см. отчёт R5-B §10:
  литерал «.tmp» в production отсутствует; тест не менялся).

## 7. Read-only подтверждение

* AST-аудиты прежних поставок проходят в полном составе: G62/G63
  (ноль write-операций, `open` только «rb», закрытый перечень 10
  модулей recovery — helper размещён в существующем модуле, новые
  модули НЕ добавлялись);
* RC4/RC5/RC6: no-follow дайджесты storage root (реального) до/после
  прогона идентичны — ни создания, ни изменения, ни удаления, ни
  переименования, ни создания каталогов;
* RC6: INITIALIZE_NEW при переадресации не мутирует ФС;
* R5 остаётся строго READ-ONLY: ни одной записи/удаления/
  переименования в разрешённых файлах не добавлено.

## 8. TOCTOU ограничения (не объявляются устранёнными)

* Проверка компонентов НЕ атомарна: между `lstat` компонента и
  последующим обращением возможна конкурентная подмена пути (то же
  документированное ограничение R3-B/R5-B);
* компоненты «.»/«..» — fail-closed отказ (промежуточная резолюция
  ядра может пройти по ссылке);
* особые POSIX-формы («//server/...») проверяются в лексическом
  разложении от «/» — документированное ограничение;
* redirect уровня буквы диска (subst) не обнаруживается (R3-B);
* гарантируется ТОЛЬКО: ни одной операции, следующей по
  переадресованному пути, до проверки его компонентов, в
  однопоточном прогоне; абсолютная защита НЕ заявляется.

## 9. Неизменность protected paths

`git status --porcelain` относительно `823055e`: изменены ТОЛЬКО
`durable_persistence/recovery/discovery.py`,
`durable_persistence/recovery/engine.py` и добавлен
`verification/h7_6_r5/test_correction_r5c.py` (+ настоящий отчёт).
НЕ изменены: `durable_persistence/storage/**` (весь R3, включая
R3-B root.py), `platform/**` (R2), `flush/**` (R4/R4-A), H2
validators, H7.3/H7.4/H7.5, Stage 0, Owner Ratification,
verification R2/R3/R4. Manifest/ACK/metadata/segment schemas,
ACK_COMMIT, N-07(v) — без изменений. Новых публичных состояний,
H76-кодов, исключений, enum-значений нет. R6/R7/RESUME/broker/live —
отсутствуют. Семантика R5-A (confirmed=K, кандидат отдельный,
next=G, границы от подтверждённого ACK) и все проверки R5-B
(root guard, guard всех подкаталогов, `_plain_regular_file`,
запрет чтения symlink/reparse-файлов, честный `uninventoried_paths`,
сохранение классификации R3, POSIX/Windows тесты) сохранены —
подтверждено прогоном полного набора r5 (114 passed) без изменений
прежних тестов.

## 10. SHA-256 изменённых/новых файлов

```
durable_persistence/recovery/discovery.py    e83e235e68a3ab80b5876cacd5633289002ea1b693f037fd8fa78663c4c415e6
durable_persistence/recovery/engine.py       2c70b670adfbedfe9e7bdd5d3cc8dd4f6f6930ab189b295f1376ab21e3ed92e6
verification/h7_6_r5/test_correction_r5c.py  792810af6642fa6dd3233b5954d949ae926d1ef0662bd73227dd1848bb3e6eec
```
SHA-256 финализированного отчёта и ZIP-архива — в текстовом delivery
report поставки.

## 11. Честная оценка готовности (§10)

1. INITIALIZE_NEW не вызывает isdir до no-follow проверки — ДА
   (Fix A; RC6; hoist N-17 — Fix A-2).
2. POSIX parent symlink обнаруживается до перечисления storage root —
   ДА (Fix B; RC4/RC5; spy: ноль listdir/scandir/open за ссылкой).
3. Внешние каталоги и файлы не перечисляются и не читаются — ДА
   (spy-доказательство в RC4/RC5/RC6/RC8).
4. Windows-защита R3 не изменена — ДА (публичный helper без
   изменений; на Windows guard = ровно R3 helper).
5. R5-B и R5-A регрессии сохранены — ДА (114 passed, прежние тесты
   не изменялись).
6. Protected paths не изменены — ДА (§9).
7. Read-only инвариант соблюдён — ДА (§7).
8. Результаты и ограничения указаны честно — ДА (§4 RC1b, §6, §8).
