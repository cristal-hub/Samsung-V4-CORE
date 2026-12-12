# verification/h7_6_r7/R7_A_CONSOLIDATED_CORRECTION_REPORT.md
# SAMSUNG V4 CORE — H7.6 — CONSOLIDATED CORRECTION R7-A
# PYTHON 3.11 COMPATIBILITY + WINDOWS VERIFICATION HARNESS CORRECTIONS
#
# Режим: READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
# NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
# NO AUTOMATIC EXECUTION ACTIVATION.

Базовая линия: `fbe609905c1d94a1963960912be785c206a96a9f` (ветка main,
точно как указано в задании). Do not commit / push / PR / merge —
соблюдено: изменения оставлены рабочим деревом, история Git не
модифицировалась.

## 1. Список изменённых/добавленных файлов (РОВНО разрешённая область §6)

| Файл | Тип | Коррекция |
|---|---|---|
| `durable_persistence/recovery/crosslayer.py` | изменён | Корневая причина A |
| `verification/h7_6_r3/test_initialization.py` | изменён | R3-A |
| `verification/h7_6_r3/test_negative_constraints.py` | изменён | R3-B, R3-C |
| `verification/h7_6_r5/test_correction_r5b.py` | изменён | R5-A |
| `verification/h7_6_r5/test_correction_r5c.py` | изменён | R5-B |
| `verification/h7_6_r5/test_failclosed_readonly.py` | изменён | R5-C |
| `verification/h7_6_r8/test_r8a_structural.py` | изменён | R8 evidence |
| `verification/h7_6_r7/test_python311_compat.py` | добавлен | регрессия 3.11 |
| `verification/h7_6_r7/R7_A_CONSOLIDATED_CORRECTION_REPORT.md` | добавлен | настоящий отчёт |

Никакие иные файлы не изменялись и не добавлялись.

## 2. Корневая причина A — Python 3.11 синтаксис в R7 production

Дефект: в диагностике N6 (`crosslayer.py`, ранее ~строка 1880)
выражение f-строки было разбито на две физические строки:

```python
f"errors={len(tuple(getattr(replay_result, 'errors', ())
                   or ()))}) — машина §2.8 требует все "
```

Многострочные выражения внутри одинарной (не triple) f-строки
допустимы только с PEP 701 (Python 3.12+); Python 3.11 даёт
`SyntaxError: unterminated string literal`. Модуль не импортировался,
conftest R7 не загружался (набор не стартовал), AST-сканеры R2/R3/R5
падали каскадом при обходе production-дерева — по классификации
задания это ОДИН production-дефект, а не пять.

Исправление (предпочтительный подход задания, выполнен): счётчик
вынесен в отдельный обычный оператор перед формированием диагностики,
в f-строку подставляется уже вычисленный int. Текст диагностики
проверен на байт-в-байт идентичность (AST-экстракция обоих вариантов
message с одним и тем же stub-объектом `replay_result` — строки
совпали полностью, включая «— машина §2.8 требует все три слоя
восстановленными независимо»). Классификация ошибок, fail-closed
поведение, N6/N7-логика, RESET-матрица, ACK/N-07(v), COMPLETE/BLOCKED,
RESUME-ограничения, публичные API/enums/errors/codes и контракты
данных НЕ изменены.

Полнотекстовый сканирование всего файла `crosslayer.py` и всего
production-дерева `durable_persistence/**` на оба класса PEP
701-конструкций (A: многострочное выражение в не-triple f-строке;
B: повтор обрамляющей кавычки внутри выражения) выполнено
специализированным детектором: до исправления — ровно одна находка
(crosslayer.py:1880, класс A), после — ноль. Других
Python 3.11-несовместимых конструкций в файле и в дереве нет.
R7 из AST-сканеров не исключался и не ослаблялся: сканеры R2/R3/R5
продолжают обходить полное production-дерево и теперь успешно его
парсируют.

## 3. Коррекции тестов

### R3-A — реальный Windows-листинг инициализации
`test_real_windows_init_and_discovery`: фактический листинг
сортируется, ожидание приведено к тому же порядку
(`== sorted([...])`) — точное сравнение, независимое от порядка.
Состав РОВНО пяти записей сохранён: `storage_format.json`
(MANIFEST_FILENAME), `acks`, `journals`, `metadata`, `snapshots`.
Production-инициализация и discovery не изменялись.

### R3-B — каталоги будущих этапов
`test_no_future_stage_directories_created`: игнорируется
`__pycache__` (создаётся интерпретатором); легитимные каталоги
принятых этапов распознаются явно — `platform`, `storage`, `flush`,
`recovery`; любой неожиданный каталог по-прежнему отклоняется.
Кэши и production-каталоги для прохождения теста не удалялись.

### R3-C — скан торговых/брокерских импортов
`test_no_trading_or_broker_imports`: скан ограничен поверхностями
R2/R3 (каталоги `platform` и `storage` нового хелпера
`_r2_r3_production_python_files()`). Причина: пакет `recovery`
(R5–R7) легитимно использует публичные API `virtual_position` и
`execution_audit_glue`, которые входят в
FORBIDDEN_TRADING_IMPORT_ROOTS. Правила запрещённых импортов на
R2/R3-модулях сохранены полностью, без исключений; broker/live
зависимости по-прежнему запрещены. Проверка `no_pytest_in_production`
сохранена на ПОЛНОМ дереве production: после исправления синтаксиса
R7 её AST-скан парсит всё дерево (пройдено).

### R5-A — spy обхода WJ5
`test_WJ5_junction_at_storage_root_position`: распаковка приведена к
фактическому контракту fixture ЭТОГО модуля — `(listed, opened,
deactivate)` (`_activate_spy` файла r5b; spy с ЧЕТЫРЬМЯ значениями
`(listed, scanned, opened, deactivate)` — fixture модуля r5c, она
данному тесту не видна). Деактивация spy выполняется в `finally` —
гарантирована и при падении утверждений. Ассерты безопасности
сохранены: ни перечисления, ни открытия через перенаправленный
внешний storage root; корректная инвентаризация
(`root_entries == ()`, `uninventoried_paths == (".",)`). Проверки
no-follow/reparse-point не ослаблены.

### R5-B — POSIX-only путь RC1b
`test_RC1b_absolute_path_r3_contract_unchanged`: случай по
определению POSIX-специфичен (drive-less абсолютный путь). На POSIX
тест выполняется и по-прежнему проверяет штатную классификацию R3
(`InvalidPathError`, сообщение «no explicit drive component», guard
не подменяет отказов); на Windows — ЯВНЫЙ `pytest.skip` с причиной
(`os.path.abspath()` всегда возвращает путь с буквой диска,
например `C:\Temp\...`). Production-валидация путей R3 не
модифицировалась.

### R5-C — область сканеров G63/G62
`_production_sources()` возвращает 12 модулей (легитимно добавлены
`replay.py` (R6) и `crosslayer.py` (R7)). Введён
`_r5_owned_sources()`: РОВНО десять R5-owned модулей плана §16.3
(`__init__.py`, `ack_chain.py`, `discovery.py`, `engine.py`,
`errors.py`, `metadata_bind.py`, `report.py`, `results.py`,
`segment_inventory.py`, `tail_classification.py`), fail-closed на
отсутствие любого из них. G63 аудирует на read-only ограничения РОВНО этот набор; G62
применяет тот же R5-owned набор к скану
запрещённых broker/live/execution-activation импортов. Ограничения
на R5-модулях сохранены без исключений; R5 production-код не
изменялся; replay.py/crosslayer.py аудируются собственными
наборами R6/R7.

### R8 — структурный тест
`test_r8a_structural.py`: `R8_A_RUN_RESULTS_EVIDENCE.json`
(owner-provided evidence-файл результатов прогона, расположенный
внутри набора R8 и не являющийся production-кодом) добавлен в
`expected_roles` с комментарием. Ограничение сохранено: никакого
production-кода и никаких неожиданных файлов в R8-поставке.
Evidence JSON владельца не удалялся, не переименовывался, не
переписывался; R8-A отчёты и SHA-манифесты не изменялись.

## 4. Окружение валидации (фактически использованное)

- ОС: Linux (ядро 5.10.134, x86_64).
- Python: 3.12.16 (основной), дополнительно 3.13 — только compileall.
- **Python 3.11 в среде ОТСУТСТВУЕТ. ВАЛИДАЦИЯ НА PYTHON 3.11 И НА
  WINDOWS НЕ ВЫПОЛНЯЛАСЬ И ОСТАЁТСЯ ЗА ВЛАДЕЛЬЦЕМ** (команды
  `py -3.11 ...` из задания недоступны в этой среде). Никакие
  результаты этой среды не выдаются за Python 3.11/Windows.

## 5. Команды и результаты (точно как выполнено)

```
python3.13 -m compileall -q durable_persistence      # OK
python3    -m compileall -q durable_persistence      # OK (аналог py -3.11 недоступен)

python3 -m pytest verification/h7_6_r2 -q   # 108 passed, 9 skipped
python3 -m pytest verification/h7_6_r3 -q   # 259 passed, 11 skipped
python3 -m pytest verification/h7_6_r4 -q   # 218 passed, 5 skipped
python3 -m pytest verification/h7_6_r5 -q   # 128 passed, 7 skipped
python3 -m pytest verification/h7_6_r6 -q   # 106 passed, 2 skipped
python3 -m pytest verification/h7_6_r7 -q   #  82 passed, 1 skipped
python3 -m pytest verification/h7_6_r8 -q   #  39 passed
```

Итого: 940 passed, 35 skipped, 0 failed. Ни один набор не пропущен
молча. Пропуски — платформенные (Windows-only случаи, в т.ч. весь
`TestWindowsJunctionReparse` и REAL_WINDOWS_ONLY-класс R3) и новый
`test_crosslayer_compiles_with_real_python311_parser` (skip на хосте
3.12 с явной причиной; на 3.11 выполняется авторитетная проверка).

Сопоставление с результатами владельца (Windows/3.11):
- R7 у владельца не стартовал (conftest import) — здесь 82 passed,
  1 skipped после исправления синтаксиса;
- R8 10 passed / 29 failed у владельца — здесь 39 passed: каскад
  синтаксического дефекта R7 и устаревший `expected_roles`;
- R2/R3/R5-отказы владельца — каскады того же дефекта через
  AST-сканеры (R2-тесты не входили в разрешённую область и не
  изменялись; они зелёные после исправления production-модуля);
- точные счётчики владельца на Windows/3.11 могут отличаться от
  указанных здесь (разный состав пропусков/исполнений по
  платформам) — ожидаются фактические прогоны владельца.

## 6. Подтверждение неприкосновенности защищённых поверхностей

Не изменены: все production-файлы R2/R3/R4/R5/R6 (включая
`replay.py`), весь код и тесты H2–H7.5, HE1–HE3, тесты R2/R4/R6,
нормативные документы Stage 0, досье решений Ratification/N-07(v),
план R6/R7, R8-A файлы/отчёты/трассировка/evidence JSON/SHA-манифесты.
`git status` после всех правок содержит ровно девять файлов из §1.
Никакого рефакторинга, форматирования, конвертации окончаний строк
или посторонней чистки не выполнялось.
