# SAMSUNG V4 CORE — H7.6
# R6_B_CORRECTION_AUDIT_REPORT.md
# ОТЧЁТ ПОСТАВКИ R6-B: ТОЧЕЧНАЯ ЗАЩИТНАЯ КОРРЕКЦИЯ R6 —
# NO-FOLLOW ПОВТОРНАЯ ВАЛИДАЦИЯ ПОДТВЕРЖДЁННЫХ СЕГМЕНТОВ И ACK(K)

Режим проекта (неизменен): READ ONLY DATA / RESEARCH ONLY /
VIRTUAL EXECUTION ONLY / NO LIVE ORDERS / NO REAL MONEY /
NO BROKER EXECUTION / NO AUTOMATIC EXECUTION ACTIVATION.

---

## 1. ОСНОВНЫЕ ФАКТЫ ПОСТАВКИ

| Параметр | Значение |
| --- | --- |
| Задача | TASK R6-B — TARGETED SECURITY CORRECTION (no-follow revalidation of confirmed segments and ACK(K)) |
| Заявленный baseline владельца | HEAD `e1169f30963fbe509aed4efdb52118d0166a9c75` (R6-A принят upstream) |
| Локальное состояние baseline | Рабочее дерево workspace = байт-идентичное содержимое доставленного ZIP `SAMSUNG_V4_H7_6_R6_A_CORRECTION.zip` (см. §2.1); локальный фиксирующий коммит workspace: `e210f83` (создан ТОЛЬКО для гигиены diff/SHA, в поставку и в репозиторий владельца не входит) |
| Итоговое состояние | рабочее дерево workspace с изменениями R6-B; ZIP поставки — §9 |
| Разрешённый production-файл | `durable_persistence/recovery/replay.py` — ЕДИНСТВЕННЫЙ изменённый production-файл |
| Новые тесты | `verification/h7_6_r6/test_r6b_no_follow.py` — 21 тест (20 passed + 1 REAL_WINDOWS_ONLY SKIP на Linux) |
| Адаптированные R6-собственные тесты | `verification/h7_6_r6/test_structural_safety.py` — 2 структурных AST-теста приведены к заданному ТЗ fd-механизму no-follow (§8.4; полная прозрачность) |
| Отчёт | `verification/h7_6_r6/R6_B_CORRECTION_AUDIT_REPORT.md` (этот файл) |
| SHA-манифесты | `verification/h7_6_r6/R6_B_SHA256_BEFORE.json` (680 файлов, состояние до изменений), `verification/h7_6_r6/R6_B_SHA256_AFTER.json` (681 файл, итоговое состояние) |
| Тесты R6 | `python -m pytest verification/h7_6_r6 -q` → **106 passed, 2 skipped** (оба SKIP — REAL_WINDOWS_ONLY на Linux-хосте; §7) |
| Регрессии R2–R5 | R2: 108 passed, 9 skipped; R3: 257 passed, **2 failed** (pre-existing, документированы в R6-A, §7.3); R4: 218 passed, 5 skipped; R5: 127 passed, **1 failed** (G63, pre-existing, документирован в R6-IMPLEMENTATION §11.1 и R6-A §7.4) — СОСТОЯНИЕ БЕЗ ИЗМЕНЕНИЙ относительно принятого R6-A (§7) |
| Дисковые мутации | НОЛЬ (§10.3) |
| R7 / N-07(v) | Отсутствуют (§10.1) |
| Среда исполнения тестов | Linux x86_64, CPython 3.12.16 (§7.1) |

## 2. BASELINE И ИТОГОВОЕ СОСТОЯНИЕ

### 2.1 Верификация baseline (честная формулировка)

Заявленный baseline задачи — upstream-коммит `e1169f30963fbe509aed4efdb52118d0166a9c75`
(«В HEAD e1169f3 выполнена R6-A»). Песочница исполнения не имеет сетевого
доступа к репозиторию владельца, и upstream-коммит `e1169f3` локально
отсутствует (локальные коммиты владельца имеют историю «Add files via
upload»; HEAD локального снапшота — `357dacd`, состояние ДО R6-A).

Эквивалентность baseline установлена ПО СОДЕРЖИМОМУ, а не по хешу коммита:

* поставка R6-A — ZIP `SAMSUNG_V4_H7_6_R6_A_CORRECTION.zip` (5 файлов:
  `durable_persistence/recovery/replay.py`,
  `verification/h7_6_r6/R6_A_CORRECTION_AUDIT_REPORT.md`,
  `verification/h7_6_r6/R6_A_SHA256_BEFORE.json`,
  `verification/h7_6_r6/R6_A_SHA256_AFTER.json`,
  `verification/h7_6_r6/test_r6a_corrections.py`);
* все 5 файлов ZIP извлечены и сверлены SHA-256 с рабочим деревом
  workspace — **байт-идентичны** (5/5 MATCH);
* прочее содержимое рабочего дерева соответствует коммиту `357dacd`
  без изменений.

Таким образом, рабочее дерево workspace = `357dacd` + принятая поставка
R6-A = содержимое upstream `e1169f3`. Для гигиены diff/SHA это состояние
зафиксировано локальным коммитом `e210f83` (ветка `r6b-work`, создана в
workspace; коммит НЕ входит в поставку, НЕ выполнялись commit/push/PR/merge
в репозитории владельца). Все diff-ссылки отчёта — `git diff e210f83`.

Хеш-тождество с `e1169f3` заявить НЕЛЬЗЯ (недоступен offline) — задекларировано
честно; содержимое-тождество верифицировано построчно.

### 2.2 Итоговое состояние

Рабочее дерево workspace на момент формирования ZIP. Итоговые SHA-256 всех
изменённых/новых файлов — §9.1; сверка защищённых файлов — §8.

## 3. CORRECTION A — БЕЗОПАСНОЕ ЧТЕНИЕ КАЖДОГО СЕГМЕНТА (ТЗ §2)

### 3.1 Проблема

В R6-A `_reverify_segment()` проверяла наличие сегмента через
`os.path.isfile(path)` и читала через `open(path, "rb")`. Обе операции
СЛЕДУЮТ символическим ссылкам (isfile — по документированной семантике
возвращает True для цели ссылки; open — открывает цель). После успешного
R5 подмена файла сегмента символической ссылкой/junction/reparse point
направляла чтение ЗА ПРЕДЕЛЫ хранилища: содержимо-валидный redirect
проходил ВСЕ проверки R6-A (digest/штамп/границы сверяются с
прочитанными байтами) — обход подтверждённой границы.

### 3.2 Реализация (точная)

Добавлены приватные функции в `durable_persistence/recovery/replay.py`
(экспорт модуля не расширялся: `__all__ = ["run_replay"]` без изменений):

1. **`_no_follow_lstat_gate(path, what)`** — ядро гейта:
   - `os.lstat(path)` — НЕ следует ни ссылкам, ни reparse-объектам
     (документированное поведение; `st_reparse_tag` у `stat_result` на
     Windows — с CPython 3.8);
   - `stat.S_ISLNK(st.st_mode)` — запрещено;
   - `getattr(st, "st_reparse_tag", 0) != 0` — запрещено (ЛЮБОЙ
     reparse-объект: symlink, junction IO_REPARSE_TAG_MOUNT_POINT,
     точка монтирования тома, фильтр-драйверный тег; перечень
     `stat.IO_REPARSE_TAG_*` не исчерпывающий — проверяется НОЛЬ-тег, а
     не membership — семантика R3-B `storage/root.py._reject_if_reparse`);
   - `FileNotFoundError` → возврат None (классификация отсутствия —
     вызывающая сторона, существующие классы сохранены);
   - `ValueError` (путь недопустим на платформе, например NUL) →
     `InvalidPathError` (существующий класс R3; прецедент root.py);
   - прочие `OSError` → `StorageUnavailableError` (существующий класс;
     H76-B-37N; прецедент R5 `engine._read_root_entries`). Отказ lstat
     НЕ трактуется как отсутствие проверки и НЕ даёт разрешения на
     чтение (ТЗ §2 п.4).
2. **`_gate_confirmed_regular_file(path, what)`** — гейт ПОЛНОГО чтения
   (сегменты, ACK(K)): отсутствие → `ConfirmedArtifactMissingError`
   (классификация R6-A сохранена: прежде `os.path.isfile` → False);
   не-регулярность (каталог/FIFO/устройство) → `ConfirmedArtifactMissingError`
   (та же прежняя ветка `isfile` → False); переадресация →
   `PathRedirectionError` (R6-B). Возвращает lstat-результат для
   post-open сверки.
3. **`_assert_opened_matches_gate(path, what, gated, opened)`** —
   TOCTOU-сверка: открытый дескриптор обязан ссылаться на ТОТ ЖЕ объект,
   что прошёл lstat-гейт — `(st_ino, st_dev)` (на Windows `st_ino` —
   file index, `st_dev` — volume serial; CPython заполняет оба для
   lstat/fstat). Подмена между lstat и open — fail-closed
   (`PathRedirectionError`). Если идентичность сравнить невозможно
   (`st_ino == 0` на какой-либо стороне) — сверка честно пропускается
   (документированная деградация; на POSIX O_NOFOLLOW при этом всё
   равно гарантирует no-follow финального компонента).
4. **`_GATED_OPEN_FLAGS`** — единственная модульная константа флагов
   открытия: `os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) |
   getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0)`.
   НИКАКИХ write-флагов (состав закреплён runtime-тестом
   `test_gated_open_flags_are_read_only` и AST-тестом). O_NOFOLLOW —
   POSIX: атомарный no-follow финального компонента (ядро отказывает
   open ссылки с ELOOP); O_BINARY — Windows: fd без трансляции CRLF
   (паритет с `open(path, "rb")` R6-A); O_NONBLOCK — POSIX: защита от
   БЛОКИРОВКИ open на подменённом FIFO (для регулярных файлов флаг без
   эффекта).
5. **`_read_regular_file_nofollow(path, what)`** — полный гейт-цикл
   чтения: `_gate_confirmed_regular_file` → `os.open(path,
   _GATED_OPEN_FLAGS)` → `os.fstat(fd)` (fstat не следует ссылкам:
   запрет S_ISLNK/st_reparse_tag, обязательность S_ISREG) →
   `_assert_opened_matches_gate` → чтение через **builtin
   `open(fd, "rb")` уже открытого дескриптора** (повторного прохода по
   пути НЕТ — проследовать по ссылке невозможно; `closefd=True`).
   Классификация отказов open: `FileNotFoundError` →
   `ConfirmedArtifactMissingError` (TOCTOU-исчезновение);
   `errno.ELOOP` → `PathRedirectionError` (O_NOFOLLOW отказал
   следовать — обнаружена ссылка в окне гейт→open); прочие `OSError` →
   `StorageUnavailableError`. Read-фаза (fd) — raw OSError,
   классифицируется вызывающей стороной (прецедент «read failed»
   R6-A).
6. **`_reverify_segment()`** — точка входа гейта: прежняя пара
   `os.path.isfile(path)` + `open(path, "rb")` ЗАМЕНЕНА: сначала
   `_gate_confirmed_regular_file` (отказ — fail-closed ДО разбора
   имени и ДО открытия), затем `parse_segment_name` (позиция и
   классификация без изменений), затем `_read_regular_file_nofollow`
   с сохранением прежней обёртки read-фазы: `except OSError →
   ChainCorruptionError "read failed (H76-B-33N)"` (классификация
   R6-A read-фазы сохранена). ПОСЛЕ чтения — БЕЗ ИЗМЕНЕНИЙ вся
   последовательность R6-A (ТЗ §2 п.9): строгий canonical parse →
   закрытая схема сегмента (14 полей) → штамп H2 →
   поколение/journal_id/flush_phase → конверты записей/смежность в
   исходном порядке → пересчёт segment_digest (compute_segment_digest
   R4) → сверка с подтверждённой metadata → prev_segment_digest /
   journal_local_generation → границы перечня/непрерывность →
   подтверждённая граница R5 (в `_restore_one_journal`, полной
   тройкой). Двойной lstat (гейт + повторный гейт внутри чтения) —
   осознанный defense-in-depth, минимизирует окно.

### 3.3 Классификация ошибок (только существующие классы закрытой модели)

| Отказ | Класс (существующий) | Код (существующий закрытый словарь) |
| --- | --- | --- |
| Объект отсутствует (сегмент/ACK) | `ConfirmedArtifactMissingError` | H76-B-32N (классификация R6-A сохранена) |
| Не-регулярный объект (каталог/FIFO/устройство) | `ConfirmedArtifactMissingError` | H76-B-32N (прежняя ветка `isfile` → False) |
| Symlink/junction/reparse (lstat) | `PathRedirectionError` | H76-B-37N (закрытый mapping `report.py.ERROR_H76_CODE_BY_CLASS`; `_h76_code_for` дополнен той же парой, что уже существует для `StorageUnavailableError`) |
| Symlink при open (ELOOP, O_NOFOLLOW) | `PathRedirectionError` | H76-B-37N |
| Подмена объекта между lstat и open | `PathRedirectionError` | H76-B-37N |
| Отказ lstat (ValueError) | `InvalidPathError` | h76_code=None (прецедент ErrorEntry: код закрытого словаря не определён для класса; НИКАКИХ новых кодов) |
| Отказ lstat (OSError) | `StorageUnavailableError` | H76-B-37N |
| Отказ open (прочие OSError) | `StorageUnavailableError` | H76-B-37N |
| Read-фаза fd (сегменты) | `ChainCorruptionError` | H76-B-33N (классификация R6-A сохранена) |
| Read-фаза fd (ACK) | `StorageUnavailableError` | H76-B-37N (см. §4.4) |

НИКАКИХ новых публичных ошибок/кодов/enum/состояний. Импорт
`PathRedirectionError`/`InvalidPathError`/`StorageUnavailableError` — из
ЕДИНОЙ точки импорта закрытой модели recovery-пакета
(`durable_persistence/recovery/errors.py`, R5; поверхность F3 плана
«stdlib + durable_persistence.{recovery,flush,storage}»).

### 3.4 Дельты классификации против R6-A (полная прозрачность)

* сегмент: отказ open (до R6-A `ChainCorruptionError`) теперь
  разделяется: ELOOP → `PathRedirectionError` (H76-B-37N), прочие →
  `StorageUnavailableError` (H76-B-37N); read-фаза — как прежде
  `ChainCorruptionError` (H76-B-33N). Обоснование: отказ открытия —
  ДОСТУПНОСТЬ/переадресация домена, а не «повреждение цепочки»; R5
  прецедент `engine.py` (OSError листинга → StorageUnavailableError
  H76-B-37N). Обе ветки — fail-closed BLOCKED.
* сегмент: отказ lstat (до R6-A `os.path.isfile` «глотал» OSError и
  давал «missing» → `ConfirmedArtifactMissingError`) теперь честный
  fail-closed `StorageUnavailableError` — прямое требование ТЗ §2 п.4
  («ошибка lstat() не должна трактоваться как отсутствие проверки или
  разрешение на чтение»).
* ACK: read-фаза (до R6-A raw OSError ПОКИДАЛА `run_replay` сырым
  исключением) теперь `StorageUnavailableError` → детерминированный
  BLOCKED-результат — выравнивание с документированным контрактом
  `run_replay` («любой отказ шага → BLOCKED-результат») и ТЗ §3 п.4.

## 4. CORRECTION B — БЕЗОПАСНОЕ ЧТЕНИЕ ПОДТВЕРЖДЁННОГО ACK(K) И METADATA(K) (ТЗ §3)

### 4.1 Инвентаризация всех прямых чтений подтверждённых артефактов в R6

Полное сканирование `replay.py` (AST + grep `os.path.isfile|open(`):

| # | Артефакт | Где читается | Механизм до R6-B | После R6-B |
| --- | --- | --- | --- | --- |
| 1 | сегменты pj/ej/aj | `_reverify_segment()` | `os.path.isfile` + `open(path,"rb")` — НЕ безопасно | гейт + `os.open(O_NOFOLLOW…)` + fstat + `open(fd,"rb")` (§3) |
| 2 | ack(K) | `_reverify_confirmed_anchor()` | `os.path.isfile` + `open(path,"rb")` — НЕ безопасно | тот же полный гейт (§4.2) |
| 3 | metadata(1..K) | `run_replay()` R6-1 → публичный `read_confirmed_metadata_document` (R4, protected — НЕ изменяется) | внутри R4: `os.path.isfile` + `open(path,"rb")` | минимальный no-follow гейт в R6 ПЕРЕД каждым вызовом R4-ридера (§4.3) |

Прочих прямых чтений подтверждённых артефактов в replay.py НЕТ
(единственные `open`-поверхности — перечисленные; `ensure_component_directory`
— только `os.path.isdir`, каталоги не создаёт).

### 4.2 ACK(K) — замена чтения

В `_reverify_confirmed_anchor()` прежний блок

```
if not os.path.isfile(path): raise ConfirmedArtifactMissingError(...)
with open(path, "rb") as handle: raw = handle.read()
```

заменён на

```
raw = _read_regular_file_nofollow(path, f"confirmed ack head {ack_name(...)}")
```

с обёрткой read-фазы `except OSError → StorageUnavailableError
(H76-B-37N)`. Требования ТЗ §3 выполнены: lstat конечного объекта (1),
только обычный регулярный файл (2), отказ symlink/junction/mount point/
ненулевой st_reparse_tag (3), отказ lstat — fail-closed (4), отклонённый
объект не читается (5). НЕ изменены: ACK parser (parse_canonical_bytes +
validate_ack_schema R4-A), R4-A схемы, R5 ACK chain, статус подтверждённой
границы K (сверка confirmed_boundary с R5-отчётом — без изменений),
N-07(v) partial ACK НЕ принимается (ветка кандидата не читается; K не
двигается — тест `test_ack_symlink_rejected_before_read` фиксирует
`confirmed_generation` и `partial_ack_candidate_generation is None`).

### 4.3 metadata(K) — минимальный гейт перед публичным R4-ридером

R6 переоткрывает metadata(1..K) через ПУБЛИЧНУЮ read-поверхность R4
`read_confirmed_metadata_document` (строгий canonical parse + закрытая
схема + hash-проверки — дублировать её запрещено ТЗ: «не добавлять прямой
файловый обход, если для этого уже существует публичная read-поверхность»).
R4-файл защищённой границы — НЕ изменяется.

Реализация: `_gate_confirmed_metadata_path(root_path, generation)` —
вызывается в `run_replay` перед КАЖДЫМ `read_confirmed_metadata_document`:

* путь строится ТОЙ ЖЕ композицией, что в R4
  (`ensure_component_directory(root_path, METADATA_DIRNAME)` +
  `metadata_name(generation)` — закрытые имена R4);
* гейт ТОЛЬКО запрещает переадресацию (S_ISLNK / st_reparse_tag != 0 →
  `PathRedirectionError`); отказ lstat (ValueError → InvalidPathError,
  OSError → StorageUnavailableError) — fail-closed;
* отсутствие/не-регулярность объекта гейтом НЕ переклассифицируются —
  классифицирует сам R4-ридер (существующая классификация R4 сохранена
  БЕЗ изменений: missing → `ChainCorruptionError` H76-B-33N; ТЗ §3:
  «не расширять задачу на неиспользуемые пути»); тест
  `test_metadata_absence_classification_unchanged` закрепляет это;
* гейт — только чтение, сам ничего не открывает (lstat).

Дополнительный слой (уже существовавший, сохранён): содержимое
metadata(1..K) после чтения перепроверяется якорем R6-A — prev-связи
(prev_metadata_sha256 == canonical_sha256 предыдущего документа) и
bind ack(K).metadata_content_sha256 == canonical_sha256(metadata(K)) —
подмена СОДЕРЖИМОГО metadata обнаруживается независимо от гейта.

### 4.4 Иные подтверждённые артефакты

Сегменты — §3. ACK(K) — §4.2. metadata(1..K) — §4.3. Других прямых
чтений подтверждённых артефактов в R6 нет (§4.1). Задача НЕ расширена
на неиспользуемые пути.

## 5. TOCTOU-АНАЛИЗ (ТЗ §2 «Защита от TOCTOU») — точная реализация и остаточные окна

### 5.1 Реализовано

| Платформа | Механизм | Гарантия |
| --- | --- | --- |
| POSIX (Linux) | `os.open(path, O_RDONLY\|O_NOFOLLOW\|O_NONBLOCK)` после lstat-гейта | АТОМАРНЫЙ no-follow ФИНАЛЬНОГО компонента пути (ядро; ELOOP при ссылке) + post-open `fstat`-сверка идентичности (st_ino, st_dev) ловит подмену объекта в окне гейт→open (для swap на другой регулярный файл; ELOOP/не-регулярность ловятся ядром/fstat независимо) |
| Windows | lstat-гейт (S_ISLNK + ЛЮБОЙ st_reparse_tag != 0) + post-open `fstat`-сверка идентичности (file index + volume serial) | AТОМАРНАЯ no-follow гарантия НЕ заявляется: `os.open` на Windows не поддерживает O_NOFOLLOW (getattr → 0); компенсация — двухсторонняя проверка типа и идентичности объекта |

Честная формулировка (ТЗ §6: «Не заявлять атомарную no-follow гарантию,
если она фактически не обеспечена»): атомарная no-follow гарантия
открытия финального компонента обеспечена НА POSIX; на Windows
обеспечен fail-closed контроль типа и идентичности с остаточным окном
(§5.2 п.4).

### 5.2 Остаточные ограничения (честный перечень)

1. **POSIX: содержимое после успешного гейт-открытия.** Чтение через fd
   не фиксирует снимок: внешний писатель может мутировать содержимое
   файла во время чтения. Все проверки целостности R6-A (canonical
   parse, схема, штамп H2, segment_digest, сверка с metadata, границы)
   применяются к прочитанным байтам; непротиворечивое «на лету»
   изменение, сохраняющее штамп и digest, требует вычислительно
   неотличимой подделки (штамп H2 + digest композиции источника) —
   риск сведён к криптографии, но не устранён архитектурно.
2. **POSIX: промежуточные компоненты пути.** O_NOFOLLOW защищает только
   финальный компонент. Переадресация каталога-компонента (например,
   `journals/` → symlink) между R5 и R6 НЕ отвергается гейтом R6-B:
   lstat полного пути проходит по промежуточным ссылкам. Полная граница
   компонентов (публичный R3-B helper `ensure_no_path_redirection`)
   исполняется R5 на момент discovery; её повтор в R6 признан выходом
   ЗА минимальный утверждённый scope ТЗ (§0: «не расширять задачу на
   неиспользуемые пути») и НЕ выполнен — задокументировано как
   остаточное окно; покрытие — R3-B границей на момент R5.
3. **Windows: окно lstat→open.** Без O_NOFOLLOW ссылка, подменяющая
   финальный компонент ВНУТРИ окна между lstat и open, была бы открыта;
   post-open fstat-сверка идентичности (file index/volume serial)
   детектирует подмену ПОСЛЕ открытия — чтения ещё не было, исход
   fail-closed ДО передачи байтов. Окно «открыли не тот объект» остаётся
   в том смысле, что дескриптор на мгновение указывает на подменённый
   объект, но байты подменённого объекта НЕ читаются и НЕ анализируются.
4. **Windows: обход fstat-сверки при st_ino == 0.** На файловых системах/
   конфигурациях, где lstat/fstat не заполняют file index (st_ino == 0),
   сверка идентичности честно пропускается (деградация задокументирована
   в коде); на POSIX при этом O_NOFOLLOW сохраняет атомарный no-follow.
5. **metadata(K): окно гейт→R4-open.** Гейт metadata — ТОЛЬКО lstat
   (R4-ридер не изменяется, своего O_NOFOLLOW-открытия нет): подмена
   metadata-файла ссылкой в окне между гейтом и открытием в R4-ридере
   проследовала бы ссылку на POSIX. Слой компенсации — перепроверка
   СОДЕРЖИМОГО якорем R6-A (prev-связи + bind с ack(K)): подмена
   содержимого fail-closed на сверке; чистая переадресация с
   содержимо-валидной целью была бы отвергнута prev-связями только при
   несовпадении хешей — содержимо-валидный redirect всего набора
   metadata+ack НЕ обнаруживается гейтом metadata (см. п.2 — тот же
   класс остаточного окна промежуточных компонентов).
6. **Защита от FIFO-hang:** подмена финального компонента на FIFO в окне
   гейт→open на POSIX нейтрализована O_NONBLOCK (open не блокируется;
   fstat отвергает не-регулярный объект ДО чтения). На Windows
   named-pipe-объект по пути артефакта не возникает (семантика путей
   NTFS).

### 5.3 Что НЕ заявляется

* Не заявляется сквозная атомарная no-follow гарантия на Windows.
* Не заявляется защита промежуточных компонентов пути в R6 (см. §5.2 п.2).
* Не заявляется иммунитет к concurrent-записи содержимого после открытия.

## 6. WINDOWS REPARSE-ТЕСТЫ — ЧЕСТНОЕ СОСТОЯНИЕ (ТЗ §6)

| Тест | Состояние | Комментарий |
| --- | --- | --- |
| `test_r6b_no_follow.py::TestR6BWindowsReparse::test_windows_file_symlink_rejected` | **SKIP на Linux** (`REAL_WINDOWS_ONLY`, маркер `windows_integration`; reason в коде) | Файловый symlink (reparse point класса IO_REPARSE_TAG_SYMLINK) на реальном Windows: rejection-семантика та же, что POSIX-тестов; внутри Windows тест environment-dependent — при невозможности создать файловый symlink без административных прав (нет developer mode) — SKIP с явной причиной; имитация успешной проверки отсутствует |
| Windows junction (IO_REPARSE_TAG_MOUNT_POINT) | **НЕ исполнялся** | Junction — переадресация КАТАЛОГА (junction на файл невозможен); гейт R6-B проверяет КОНЕЧНЫЙ артефакт-ФАЙЛ. ЛЮБОЙ ненулевой st_reparse_tag отвергается гейтом на финальном объекте (проверка тег-независима), но НАЛИЧИЕ junction-сценария в R6-B чтении финального файла практически исключено (junction подменяет каталог). При этом junction на каталог-компонент попадает в остаточное окно §5.2 п.2 — честно задокументировано, тест не написан (написать reject-тест было бы ЛОЖЬЮ: текущий гейт финального файла каталог-переадресацию не отвергает) |
| Иные reparse-классы (OneDrive/datapoint/фильтры) | **НЕ исполнялись** | Покрытие — тег-независимой проверкой `st_reparse_tag != 0`; фактическое исполнение на реальных объектах НЕ выполнялось |

Прямая формулировка (ТЗ §6): Linux-тесты НЕ называются
Windows-верификацией; реально исполненные reparse-проверки — ТОЛЬКО
POSIX symlink (файловые, включая содержимо-валидные цели за пределами
root); Windows-объекты — SKIP/env-dependent.

## 7. ТЕСТИРОВАНИЕ — точные команды и результаты (ТЗ §6)

### 7.1 Среда

| Параметр | Значение |
| --- | --- |
| ОС | Linux 5.10.134-013.15.kangaroo.al8.x86_64 (x86_64) |
| Python | CPython 3.12.16 |
| os.name / sys.platform | posix / linux |
| os.O_NOFOLLOW | 131072 (доступен — POSIX-ветка активна) |
| os.O_BINARY | отсутствует (getattr-фолбэк 0 — Windows-ветка пассивна) |
| Windows-исполнение | НЕ выполнялось (хост Linux; §6) |

### 7.2 Основная команда (ТЗ §6) — полная зелёная R6-поверхность

```
python -m pytest verification/h7_6_r6 -q
→ 106 passed, 2 skipped in ~2.9s
```

2 SKIP — REAL_WINDOWS_ONLY (structural Windows-isolation тест R6 и
Windows-reparse тест R6-B) на Linux-хосте; НЕ засчитываются как
пройденные Windows-проверки.

Новый набор `verification/h7_6_r6/test_r6b_no_follow.py` — поимённо:

* TestR6BGateUnits (6): test_gated_open_flags_are_read_only;
  test_regular_file_passes_gate; test_symlink_rejected_before_open;
  test_symlink_outside_storage_root_rejected; test_lstat_oserror_fails_
  closed; test_lstat_valueerror_invalid_path — **6 passed**;
* TestR6BNoFollowReplay (14): test_clean_replay_still_green_after_gate;
  test_segment_symlink_rejected_before_read;
  test_segment_symlink_to_external_vault_content_valid;
  test_segment_missing_classification_preserved;
  test_segment_lstat_refusal_fail_closed;
  test_ack_symlink_rejected_before_read;
  test_ack_regular_file_passes_gate;
  test_ack_lstat_refusal_fail_closed;
  test_metadata_symlink_gated_before_r4_reader;
  test_metadata_absence_classification_unchanged;
  test_rejected_object_never_reaches_parser;
  test_r6a_segment_metadata_revalidation_preserved;
  test_states_executed_semantics_preserved;
  test_no_disk_mutations_in_all_scenarios — **15 passed**;
* TestR6BWindowsReparse (1): test_windows_file_symlink_rejected —
  **1 SKIPPED (REAL_WINDOWS_ONLY)**.

Соответствие обязательному перечню ТЗ §4: п.1→(gate-units regular),
п.2→(symlink другой файл; unit+e2e), п.3→(external vault),
п.4→(lstat OSError; unit+e2e сегмент и ACK), п.5→(os.open-spy: 0
открытий отклонённого объекта; содержимое decoy не доходит до парсера/
restore), п.6→(Windows SKIP; §6), п.7→(ACK regular green),
п.8→(ACK symlink), п.9→(ACK lstat refusal), п.10→(metadata symlink
гейтом ДО R4-ридера), п.11→(decoy не materialизован), п.12→(чистый
replay зелёный), п.13→(R6-A revalidation: самосогласованная подмена
первого сегмента ловится по metadata), п.14→(states_executed: зелёный
путь = (2.5,2.6,2.7); отказ → (); pending РОВНО нормативный),
п.15→(tree_snapshot до/после run_replay идентичен во всех сценариях).
Тесты — поведенческие (факты открытий/чтений/restore/содержимое
журналов), НЕ «наличие строки lstat в исходнике».

### 7.3 Регрессии R2–R5 (по возможности ТЗ §6) — выполнены фактически

| Набор | Команда | Результат | Сравнение с принятым R6-A |
| --- | --- | --- | --- |
| R2 | `python -m pytest verification/h7_6_r2 -q` | 108 passed, 9 skipped | без изменений (green) |
| R3 | `python -m pytest verification/h7_6_r3 -q` | 257 passed, **2 failed**, 11 skipped | без изменений: оба отказа pre-existing и документированы R6-A (§10.5/§407 отчёта R6-A: `test_no_future_stage_directories_created`, `test_no_trading_or_broker_imports` — структурные ассерты эпохи R3 о «будущих стадиях», несовместимые с самим фактом наличия поставок R6/R7 в дереве). Подтверждено прогоном на baseline e210f83 ДО изменений R6-B: идентичные 2 failed |
| R4 | `python -m pytest verification/h7_6_r4 -q` | 218 passed, 5 skipped | без изменений (green) |
| R5 | `python -m pytest verification/h7_6_r5 -q` | 127 passed, **1 failed**, 7 skipped | без изменений: отказ G63 `test_G63_structural_ast_audit_read_only` (assert 11 == 10 — счётчик модулей recovery), pre-existing с принятой поставки R6-IMPLEMENTATION-01 (документирован в §11.1 отчёта R6-IMPLEMENTATION и §7.4 отчёта R6-A; владелец признал). Подтверждено прогоном на baseline e210f83 ДО изменений R6-B: идентичный отказ |
| R6 | `python -m pytest verification/h7_6_r6 -q` | 106 passed, 2 skipped | до R6-B: 86 passed, 1 skipped → +21 тест R6-B (20 passed + 1 SKIP), ноль потерь/регрессий существующих 86 |

Ни один отказ R3/R5 не является новым для R6-B; модифицированный
`replay.py` не влияет на protected-поверхности R2–R5 (SHA-сверка §8).

### 7.4 Прочие проверки

* `python -m pyflakes` на replay.py, test_r6b_no_follow.py,
  test_structural_safety.py — 0 замечаний.
* AST-структурные тесты R6 (`test_structural_safety.py`) — 9/9 passed
  на изменённом модуле (§8.4).

## 8. ЗАЩИЩЁННЫЕ ФАЙЛЫ — SHA-256 (ТЗ §6/§7)

### 8.1 Манифесты

* `verification/h7_6_r6/R6_B_SHA256_BEFORE.json` — 680 защищённых
  файлов, состояние ДО изменений R6-B (равное принятому R6-A;
  скоуп `01_DOCUMENTATION/**` дополнен ПОСЛЕ фиксации основного
  манифеста — для этих 323 файлов baseline-тождество верифицировано
  пустым `git diff e210f83 -- 01_DOCUMENTATION`);
* `verification/h7_6_r6/R6_B_SHA256_AFTER.json` — итоговое состояние
  (681 файл: +1 новый тест R6-B).

Область манифеста: `01_DOCUMENTATION/**` (Stage 0 normative documents,
Owner Ratification, N-07(v) dossier, H7.6 спецификации),
durable_persistence/** (platform/storage/flush/recovery),
Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/** (H2 validators),
virtual_position/**, virtual_execution/**, audit_ledger/**,
execution_audit_glue/**, decision_*/risk_gate/signal_interpretation/
runtime_orchestration/**, verification/h7_6_r2..r7/** — т.е. все
защищённые стадии R2–R5, H2, слои, нормативные документы и существующие
тесты. Само-исключение: манифесты поставок и их отчёты
(R6_A_*/R6_B_*) в манифесты НЕ входят (прецедент R6_A_SHA256_AFTER.json).

### 8.2 Сравнение BEFORE/AFTER — дрейф

Сравнение 681 имён: изменения ТОЛЬКО в разрешённом scope:

```
durable_persistence/recovery/replay.py          [modified]
verification/h7_6_r6/test_r6b_no_follow.py      [added]
verification/h7_6_r6/test_structural_safety.py  [modified] (§8.4)
```

**Дрейф ВНЕ разрешённого scope: 0 файлов из 681.** Protected-поставки R2
(platform), R3 (storage), R4 (flush), R5 (recovery, кроме replay.py),
H2 validators, H7.3/H7.3.1/H7.4/H7.5, Stage 0 документы (01_DOCUMENTATION
— 323 файла), Owner Ratification, N-07(v) dossier, существующие тесты
R2–R5 — SHA-256 БЕЗ ИЗМЕНЕНИЙ.

### 8.3 Нормативные документы (Stage 0 / Owner Ratification / N07V)

`verification/h7_6_r7/R6_R7_ARCHITECTURE_PLAN.md`,
`verification/h7_6_r6/N07V_OWNER_DECISION_DOSSIER.md` и нормативные
документы Stage 0 не изменялись (отсутствуют в diff-множестве §8.2;
файлы прочитаны, но не модифицированы).

### 8.4 Адаптация двух R6-собственных структурных тестов (полная прозрачность)

`verification/h7_6_r6/test_structural_safety.py` — два AST-теста
жёстко кодировали МЕХАНИЗМ чтения R6-A (builtin `open(path, "rb")`;
каждый вызов с attr/name `open` обязан нести строковый mode "rb").
Заданный ТЗ R6-B механизм («предпочтительно открыть файл без следования
по ссылкам средствами платформы») на POSIX — `os.open` с O_NOFOLLOW —
не может нести строковый mode (флаги — int), поэтому дословная форма
ассертов принципиально несовместима с требованием ТЗ. Защитная ИНТЕНЦИЯ
тестов сохранена и усилена:

* `test_no_forbidden_calls_ast`: перечень запрещённых вызовов/импортов
  БЕЗ ИЗМЕНЕНИЙ; builtin `open()` — по-прежнему только rb;
  ДОБАВЛЕНО: `os.open` обязан иметь ровно 2 аргумента, flags — ЕДИНСТВЕННАЯ
  pinned константа `_GATED_OPEN_FLAGS`, без keywords;
* `test_only_read_open_calls`: builtin `open()` — по-прежнему только
  "rb" И первый аргумент НЕ строковый путь (fd уже проверен гейтом —
  путь-open в replay.py отсутствует по определению); ДОБАВЛЕНО: каждый
  `os.open` — только с `_GATED_OPEN_FLAGS`; счётчики: open_calls >= 1,
  os_open_calls >= 1;
* состав `_GATED_OPEN_FLAGS` закреплён runtime-тестом
  `test_gated_open_flags_are_read_only` (O_RDONLY обязателен;
  O_WRONLY/O_RDWR/O_CREAT/O_TRUNC/O_APPEND запрещены).

Изменение ограничено R6-собственной тестовой поверхностью
(verification/h7_6_r6/**); тесты R2–R5 не затронуты. Альтернативы
(обход AST-проверки через getattr-алиасы/переименование) — отвергнуты
как нечестные.

## 9. ПЕРЕЧЕНЬ ИЗМЕНЁННЫХ ФАЙЛОВ (содержимое ZIP)

### 9.1 Файлы и их SHA-256 (итоговые)

| Файл | Статус | SHA-256 до | SHA-256 после |
| --- | --- | --- | --- |
| `durable_persistence/recovery/replay.py` | modified | `a6b711ce7560a92939d2bac774c911b51a2f867a4589521e772c338f34d66edc` | `678ed684f9ca1aa049d2a43cdec90605248512ffd70f13178913ba2ad1d662ed` |
| `verification/h7_6_r6/test_r6b_no_follow.py` | new | — | `8aeb36e6487de0aa969320c6d979b437b42045cfd3acd16403b5021812e0ad16` |
| `verification/h7_6_r6/test_structural_safety.py` | modified (адаптация, §8.4) | `0aa79a00ee584b2f14e987241a5dcc2511c5f5d2489a8bc3f329d5042a8fa39b` | `a80b76048267cebd4128ff1b16070a6b0ff929f2525c4350b4510e2e180432a2` |
| `verification/h7_6_r6/R6_B_SHA256_BEFORE.json` | new | — (само-исключён) | — (само-исключён) |
| `verification/h7_6_r6/R6_B_SHA256_AFTER.json` | new | — (само-исключён) | — (само-исключён) |
| `verification/h7_6_r6/R6_B_CORRECTION_AUDIT_REPORT.md` | new | — (само-исключён) | — (само-исключён) |

ZIP извлекается НЕПОСРЕДСТВЕННО в корень репозитория (пути начинаются с
`durable_persistence/` и `verification/`), без wrapper-папки; .git/
__pycache__/.pytest_cache/временные файлы исключены; commit/push/PR/
merge НЕ выполнялись.

### 9.2 Не входит в поставку

Рабочее дерево целиком, локальный коммит `e210f83`, ветка `r6b-work`,
скрипты генерации манифестов, кеш-каталоги.

## 10. ПОДТВЕРЖДЕНИЯ

### 10.1 Отсутствие R7 и решения N-07(v) (ТЗ §6)

* N6/N7: cross-journal reconciliation, RESET-матрица, RecoverySession,
  full recovery acceptance, RECOVERY_COMPLETE, RESUME — отсутствуют
  (структурный тест `test_no_n6_n7_logic_in_replay` passed; `_CHECKS_NOT_
  PERFORMED`/`_MODE_N_DEGRADATIONS` без изменений; исход
  `RecoveryOutcome.RECOVERY_COMPLETE` не эмитируется — тесты passed);
* кандидаты N-07(v) A/B/C1/C2 не выбирались; partial ACK кандидата не
  читается и не принимается (K не двигается — тесты passed:
  `test_ack_symlink_rejected_before_read` фиксирует confirmed_generation
  == K и partial_ack_candidate_generation is None);
* стратегическая логика/параметры/пороги/фильтры — без изменений.

### 10.2 Сохранённые контракты (ТЗ §5)

* R6-A повторная проверка КАЖДОГО сегмента по metadata — сохранена
  (тест §7.2 п.13);
* семантика states_executed R6-A — сохранена (тест §7.2 п.14 + 86
  существующих тестов R6 без регрессий);
* независимые watermarks, РОВНО ОДИН вызов vpm.recover()
  (vpm_recover_calls ∈ {0,1}) — существующие тесты passed;
* публичные API/модели результатов/ошибки/коды/состояния/схемы — без
  изменений (`test_recovery_package_exports_unchanged`,
  `test_no_new_exception_classes_in_replay` и др. — passed).

### 10.3 Отсутствие дисковых мутаций со стороны R6 (ТЗ §8 п.9)

* runtime-доказательство: `tree_snapshot` (SHA-256 дерева) до/после
  `run_replay` идентичен во ВСЕХ сценариях (зелёный; symlink-сегмент;
  отказ lstat ACK) — тест `test_no_disk_mutations_in_all_scenarios`;
* AST: в replay.py отсутствуют вызовы remove/rmdir/unlink/rename/
  replace/truncate/makedirs/mkdir/rmtree/copyfile/move/write_* и прочих
  запрещённых имён (test_no_forbidden_calls_ast passed); единственные
  поверхности записи диска в replay.py — НЕТ (`os.open` — только
  O_RDONLY-состав; builtin open(fd, "rb") — только чтение);
* коррупторы/подмены — ТОЛЬКО тестовый код над синтетическими
  хранилищами (окно TOCTOU «между R5 и R6» моделируется ПОСЛЕ
  успешного R5).

### 10.4 Границы защищённых стадий

R2 platform/**, R3 storage/**, R4 flush/**, R5 recovery/** (кроме
разрешённого replay.py), H2 validators, H7.3/H7.3.1/H7.4/H7.5 —
SHA-256 без изменений (§8.2). STOP-условие «безопасное исправление
требует изменения R2/R3/R4/R5» — НЕ triggered: переносимая no-follow
гарантия реализована ВНУТРИ replay.py (lstat + getattr-флаги +
fstat-сверка), protected-код не тронут.

### 10.5 R3/R5 известные отказы — НЕ являются регрессией R6-B

(см. §7.3; pre-existing, документированы и признаны владельцем ранее.)

## 11. КРИТЕРИИ ПРИЁМКИ (ТЗ §8) — статусы

| # | Критерий | Статус |
| --- | --- | --- |
| 1 | Сегменты не читаются через symlink/reparse объекты | Выполнено (§3; тесты unit+e2e, os.open-spy) |
| 2 | ACK(K) не читается через symlink/reparse объекты | Выполнено (§4.2; тесты) |
| 3 | Прямые чтения metadata(K) защищены | Выполнено (§4.3; гейт перед каждым R4-чтением; тест) |
| 4 | Отказ lstat fail-closed | Выполнено (unit + e2e сегмент/ACK) |
| 5 | Тесты доказывают: отклонённый объект не открывается и не передаётся parser | Выполнено (os.open-spy; счётчики журналов; decoy-тест) |
| 6 | Сохранены все проверки R6-A | Выполнено (последовательность §3.2; тест §7.2 п.13; 86 тестов R6 без регрессий) |
| 7 | states_executed не регрессировал | Выполнено (тест §7.2 п.14) |
| 8 | Нет изменений protected production files | Выполнено (SHA §8.2: 0 drift вне scope) |
| 9 | Нет дисковых мутаций | Выполнено (§10.3) |
| 10 | Нет R7 и решения N-07(v) | Выполнено (§10.1) |
| 11 | Отчёт точно отражает реальные результаты и ограничения | Выполнено (весь документ; §5.2, §6, §7.3, §8.4) |

## 12. ИЗВЕСТНЫЕ ОГРАНИЧЕНИЯ ПОСТАВКИ (сводно)

1. TOCTOU-ограничения §5.2 (содержимое после открытия; промежуточные
   компоненты пути; Windows-окно lstat→open с fstat-компенсацией;
   st_ino == 0 деградация; metadata окно гейт→R4-open с содержимой
   компенсацией prev-связями/bind).
2. Windows reparse покрытие — SKIP на Linux-хосте (§6); junction на
   каталог-компонент — в остаточном окне §5.2 п.2 (честно задокументировано).
3. Дельты классификации закрытой модели §3.4 (fail-closed направление;
   только существующие классы/коды).
4. Адаптация двух R6-собственных структурных тестов §8.4 (механизм, не
   интенция).
5. Baseline эквивалентность — по содержимому (§2.1), hash-тождество с
   upstream `e1169f3` локально недоказуемо (offline).
6. Pre-existing отказы R3 (2) / R5 (1) — вне scope R6-B (§7.3).

---

Конец отчёта R6-B.
