# HE-P16 — STAGE D — RECOVERY 01

# RESTORATION OF THE ACCEPTED STAGE D CORRECTION 01 STATE

**Task ID:** HE-P16-STAGE-D-RECOVERY-01 (Phase 1 of the consolidated recovery & correction task)
**Repository:** `cristal-hub/Samsung-V4-CORE`, branch `main`
**Исходный HEAD:** `9d61f176953b884ae342787e0f21d6f664119b17` ("Add files via upload", 2026-12-14 10:38:52 +0300) = `origin/main` на момент начала работ
**Авторитетный Stage D commit:** `3ff33265d467ce659eac0f4be42a3a6d635b847e` ("Add files via upload", 2026-12-14 10:02:49 +0300)
**Альтернативная (незапрошенная) Stage D поставка:** `e27d38b80b80a7196c2c4bccfb5cef468fc38fd3` ("Add files via upload", 2026-12-14 10:33:00 +0300)
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY / без broker/network / без активации исполнения / без изменения торговой семантики
**Изменённые файлы (ровно 3, все относятся к Stage D):** `exit_glue/historical_context_wiring.py`, `exit_glue/tests/test_historical_context_wiring.py`, `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/HE_P16_STAGE_D_CORRECTION_01_REPORT.md`
**Добавленный файл (ровно 1):** этот отчёт
**Статус:** восстановление завершено и доказано; **Phase 2 (Stage E Correction) НЕ начиналась** — поставка передана владельцу на независимую проверку. Git-история не переписывалась; commit/push/PR/merge не выполнялись.

---

## 1. Резюме

После принятия Stage D Correction 01 (`3ff33265`) в репозиторий была загружена альтернативная Stage D поставка (`e27d38b`), которая повторно изменила уже принятые файлы без разрешения владельца, а затем поверх неё была загружена Stage E поставка (`9d61f17`). В результате текущий `main` содержит неподтверждённую альтернативную реализацию Stage D вместо принятой.

Восстановление выполнено **точным извлечением из Git-объектов** (`git show 3ff33265:<path>`) — без воспроизведения по памяти, без ZIP-копий, без ручного редактирования. Все три файла восстановлены **byte-identical** к `3ff33265`, что доказано SHA-256. Полный SHA-256 аудит 1 058 tracked-файлов: изменены ровно 3 файла (все — Stage D), остальные 1 055 byte-identical к исходному HEAD `9d61f17`. Stage E (все 6 файлов), Stage B/C, историческая цепочка и все прочие файлы не тронуты.

Полная регрессия репозитория после восстановления: **3 426 passed + 36 skipped + 0 failed по 21 тестовому набору**; набор `candidate/tests` не собирается из-за отсутствия `main.py` в загруженном репозитории — **pre-existing дефект baseline**, воспроизводится на нетронутом `9d61f17` и не связан с восстановлением (детали в §8). Конфликта Stage E с принятой Stage D не обнаружено: Stage E не имеет зависимостей от `exit_glue` (проверено grep'ом и AST-тестами), все тесты Stage E проходят на восстановленной Stage D.

---

## 2. Git-контекст и историческая ситуация

### 2.1. Верификация коммитов

Все SHA из задания проверены `git cat-file -t` / `git rev-parse` (полные SHA совпадают, объекты присутствуют в `origin/main` после `git fetch`):

| Commit | Тип | Дата (ISO) | Роль |
|---|---|---|---|
| `488bea9551dd3d6ec0e75517def3d16cf2341c51` | commit | 2026-12-14 09:20:18 +0300 | Stage D baseline (родитель принятой Correction 01) |
| `3ff33265d467ce659eac0f4be42a3a6d635b847e` | commit | 2026-12-14 10:02:49 +0300 | **ПРИНЯТАЯ Stage D Correction 01** — авторитет |
| `e27d38b80b80a7196c2c4bccfb5cef468fc38fd3` | commit | 2026-12-14 10:33:00 +0300 | альтернативная (незапрошенная) Stage D поставка |
| `9d61f176953b884ae342787e0f21d6f664119b17` | commit | 2026-12-14 10:38:52 +0300 | Stage E поставка = исходный HEAD данной работы |

Ancestry линейный и подтверждён прямыми ссылками: `3ff33265^ = 488bea9`, `e27d38b^ = 3ff33265`, `9d61f17^ = e27d38b`. История не переписывалась; ни один коммит не удалялся.

### 2.2. Что изменила альтернативная поставка (3ff33265 → e27d38b)

`git diff --stat 3ff33265 e27d38b` — **ровно 3 файла**, никаких посторонних изменений:

```
 .../HE_P16_STAGE_D_CORRECTION_01_REPORT.md         | 346 +++++----
 exit_glue/historical_context_wiring.py             | 348 +++++----
 exit_glue/tests/test_historical_context_wiring.py  | 800 +++++++++++++--------
 3 files changed, 905 insertions(+), 589 deletions(-)
```

Проверка на дополнительные изменения альтернативной поставки за пределами этих трёх файлов: **не обнаружены**. Восстановление посторонних файлов не требуется.

### 2.3. Что изменила Stage E поставка (e27d38b → 9d61f17)

```
 .../HE_P16_STAGE_E_TASK_E01_REPORT.md              | 189 ++++++
 exit_contracts/carriers/__init__.py                |  33 +
 exit_contracts/carriers/bar_progression.py         | 457 +++++++++++++
 exit_contracts/state_document.py                   |  51 ++
 exit_contracts/tests/test_bar_progression.py       | 711 +++++++++++++++++
 exit_contracts/tests/test_state_document.py        | 252 ++++++++
 6 files changed, 1693 insertions(+)
```

Stage E не пересекается с файлами Stage D. В этой фазе Stage E **не тронут** (доказательство — §6).

### 2.4. Происхождение альтернативной поставки [важное наблюдение для владельца]

Некоммиченная рабочая копия первого исполнителя (сохранённая в песочнице после его сессии) сравнена по SHA-256 с Git-версиями: она **byte-identical к альтернативной поставке `e27d38b`** по всем трём файлам и **НЕ совпадает с принятой `3ff33265`**:

| Файл | Некоммиченная копия / e27d38b / 9d61f17 | Принятая 3ff33265 |
|---|---|---|
| `exit_glue/historical_context_wiring.py` | `846d62d009d7daba3b84b8b8e4b168b8ca2b61168d40fea1e873e79e7e385484` | `c91d468877434e97b938fef7d7805ec66f3f37043a42d62e0d6a39f0bdc4ec3c` |
| `exit_glue/tests/test_historical_context_wiring.py` | `7306e51f63eadd1e09100872edc482b49a9a8d6a903f9d10595c9e3d779f2533` | `eb594c6ccfc889a65387fcb3a5155c285336e5568ec9aea845fb5cbc96e9ce7d` |
| `.../HE_P16_STAGE_D_CORRECTION_01_REPORT.md` | `9ae02f21f3e8b2693492518292f1dd85bc3140529bb11fd38618b13d30065173` | `10fdc0d8ec9b43d6afaee8f7f100ff8fd0861933a7890f4ba5542b4bcd3b98af` |

Интерпретация (для сведения, не является частью решения): `e27d38b` — повторная загрузка именно того варианта Stage D Correction 01, который остался у первого исполнителя, тогда как `3ff33265` — вариант, реально принятый владельцем. Авторитетным по заданию признаётся **только** `3ff33265`; альтернативная реализация не признавалась равноценной и не смешивалась с принятой.

---

## 3. Метод восстановления

Требованию «нельзя восстанавливать по памяти, из ZIP или вручную переписывать» соответствует единственный использованный механизм — побайтовое извлечение Git-объекта:

```bash
git show 3ff33265d467ce659eac0f4be42a3a6d635b847e:exit_glue/historical_context_wiring.py      > exit_glue/historical_context_wiring.py
git show 3ff33265d467ce659eac0f4be42a3a6d635b847e:exit_glue/tests/test_historical_context_wiring.py > exit_glue/tests/test_historical_context_wiring.py
git show 3ff33265d467ce659eac0f4be42a3a6d635b847e:01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/HE_P16_STAGE_D_CORRECTION_01_REPORT.md > 01_DOCUMENTATION/.../HE_P16_STAGE_D_CORRECTION_01_REPORT.md
```

Работа велась в чистой рабочей копии `9d61f17` (полный клон с настоящим каталогом `.git/`; причина выбора полного клона вместо `git worktree` — §8.4). Коммит/пуш/PR/merge не выполнялись; восстановленное состояние существует как рабочее дерево + ZIP-поставка для ручной загрузки владельцем.

---

## 4. SHA-256 доказательство восстановления

### 4.1. Три восстановленных файла

| Файл | В 9d61f17 (альтернатива, ДО) | После восстановления | В 3ff33265 (авторитет) | Совпадение |
|---|---|---|---|---|
| `exit_glue/historical_context_wiring.py` | `846d62d0…385484` | `c91d4688…c4ec3c` | `c91d4688…c4ec3c` | **IDENTICAL** |
| `exit_glue/tests/test_historical_context_wiring.py` | `7306e51f…9f2533` | `eb594c6c…9ce7d` | `eb594c6c…9ce7d` | **IDENTICAL** |
| `.../HE_P16_STAGE_D_CORRECTION_01_REPORT.md` | `9ae02f21…5173` | `10fdc0d8…b98af` | `10fdc0d8…b98af` | **IDENTICAL** |

Полные значения SHA-256 (после = авторитет):

```
c91d468877434e97b938fef7d7805ec66f3f37043a42d62e0d6a39f0bdc4ec3c  exit_glue/historical_context_wiring.py
eb594c6ccfc889a65387fcb3a5155c285336e5568ec9aea845fb5cbc96e9ce7d  exit_glue/tests/test_historical_context_wiring.py
10fdc0d8ec9b43d6afaee8f7f100ff8fd0861933a7890f4ba5542b4bcd3b98af  01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/HE_P16_STAGE_D_CORRECTION_01_REPORT.md
```

Контрольные SHA до восстановления (то, что стояло в `9d61f17` — альтернативная версия):

```
846d62d009d7daba3b84b8b8e4b168b8ca2b61168d40fea1e873e79e7e385484  exit_glue/historical_context_wiring.py
7306e51f63eadd1e09100872edc482b49a9a8d6a903f9d10595c9e3d779f2533  exit_glue/tests/test_historical_context_wiring.py
9ae02f21f3e8b2693492518292f1dd85bc3140529bb11fd38618b13d30065173  01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/HE_P16_STAGE_D_CORRECTION_01_REPORT.md
```

### 4.2. Полный аудит дерева: changed/added/deleted относительно исходного HEAD 9d61f17

Манифест SHA-256 всех 1 058 tracked-файлов построен до (pristine-контрольная копия `9d61f17`) и после восстановления; diff манифестов:

| Категория | Количество | Файлы |
|---|---|---|
| Modified | **3** | три файла Stage D из §4.1 |
| Added | **0** | — |
| Deleted | **0** | — |
| Byte-identical к `9d61f17` | **1 055 из 1 058** | всё остальное, включая Stage E, Stage B/C, `historical_engine/`, H.2/H.3/H.5, VPM, Decision Engine, execution/audit |

Точный `git diff --name-status 9d61f17` (после восстановления):

```
M	01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/HE_P16_STAGE_D_CORRECTION_01_REPORT.md
M	exit_glue/historical_context_wiring.py
M	exit_glue/tests/test_historical_context_wiring.py
```

Дополнительное доказательство консистентности: `git diff 3ff33265` от восстановленного дерева показывает **только** добавления Stage E (6 файлов, 1 693 insertions, 0 deletions) — то есть по Stage D восстановленное дерево полностью совпадает с принятым коммитом, а единственное расхождение с ним — легитимная поставка Stage E, не подлежащая откату в этой фазе.

---

## 5. Список файлов вне Stage D, оставшихся неизменными

Все 1 055 файлов вне тройки Stage D byte-identical к `9d61f17` (манифест §4.2). Ключевые группы, перечисленные по требованию задания:

| Группа | Representative файлы | Статус |
|---|---|---|
| Stage B (контракты) | `exit_contracts/historical_context.py`, `exit_contracts/position_context.py`, `exit_contracts/exit_result.py`, `exit_contracts/tests/test_historical_context.py`, `hep16b_fixtures.py` и др. | UNCHANGED |
| Stage B/C (провайдеры) | `exit_contracts/providers/historical_context_provider.py`, `exit_contracts/providers/position_context_provider.py`, `exit_contracts/tests/test_historical_context_provider.py`, `exit_glue/tests/test_position_context_wiring.py` | UNCHANGED |
| Stage E (не тронут) | все 6 файлов из §2.3 | UNCHANGED (SHA в §6) |
| Historical Engine | `historical_engine/**` (data_source, event_driver, тесты) | UNCHANGED |
| Ядро | VPM (`virtual_position/`), Decision Engine (`decision_engine/`), H.2 (`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/`), H.3 (`Samsung_V4_STAGE_H3/`), H.5, decision_stream, signal_interpretation, risk_gate, virtual_execution, audit_ledger, execution_audit_glue, runtime_orchestration, candidate | UNCHANGED |

---

## 6. Доказательство неизменности Stage E

SHA-256 всех шести файлов Stage E после восстановления совпадают с их версиями в `9d61f17`:

```
59a35434972eeabfbe4d8c1203f30268f3a7704d212a6317f09a06a856acee9b  exit_contracts/state_document.py
4370e7651a15ff2e457c3a895b4aeff945fd28865c621aedaa2a496f13d9747c  exit_contracts/tests/test_state_document.py
ac3563fe2d2de0ce3a0abfc857641b5fcb4678d0ccb31ae23db6ffd664b4017c  exit_contracts/carriers/__init__.py
d8a9511c2f1a11d37f40a88856f313f6b8a2e6deb9a2f75ed69e3bcb6e9488bc  exit_contracts/carriers/bar_progression.py
212ab48915bb57ee2236a178939827dca95c689c0b0598b538325eab09bb5ce8  exit_contracts/tests/test_bar_progression.py
d16ad026f6600562f77c6d26e757947e859b9e78f376c42b5ab80693cbadca33  01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/HE_P16_STAGE_E_TASK_E01_REPORT.md
```

### 6.1. Проверка конфликта «Stage E зависит от альтернативной Stage D»

Задание требует зафиксировать блокер, если Stage E зависит от альтернативной Stage D. Проверка: `git grep` по всем Stage E файлам на `9d61f17` (`historical_context_wiring`, `from exit_glue`, `import exit_glue`) — **совпадений нет**; все упоминания `exit_glue` внутри `exit_contracts/` — комментарии и запрещающие AST-тесты импортных границ. Все тесты Stage E проходят на восстановленной (принятой) Stage D (§8). **Блокер конфликта не обнаружен** — адаптация Stage D под Stage E не потребовалась и не выполнялась.

---

## 7. Регрессия: команды и результаты

**Среда:** Linux 5.10.134 x86_64; **Python 3.12.16** (`python --version`); **pytest 9.0.2** (`pytest --version`). Рабочая копия: полный клон, `HEAD = 9d61f176953b884ae342787e0f21d6f664119b17` + 3 восстановленных файла (working tree, без коммита).

Методика: каждый тестовый пакет запускался **отдельной командой pytest** (неслитно; conftest-изоляция соблюдена). Каждая команда: `python -m pytest <pkg> -q`; коды выхода и полные логи сохранены. Никакие skipped/warnings не скрыты.

### 7.1. Обязательные проверки Phase 1 (§2.4 задания)

| # | Проверка | Команда | Результат | Exit |
|---|---|---|---|---|
| 1 | Stage D Correction 01 тесты | `python -m pytest exit_glue/tests/test_historical_context_wiring.py -q` | **62 passed** (включая все adversarial correction01_a…j и AST-гейты) | 0 |
| 2 | Stage D provider тесты | `python -m pytest exit_contracts/tests/test_historical_context_provider.py -q` | **53 passed** | 0 |
| 3 | Stage B/C import-boundary | `python -m pytest exit_contracts/tests/test_import_boundaries.py -q` | **35 passed** | 0 |
| 4 | Stage C wiring (позиционный) | `python -m pytest exit_glue/tests/test_position_context_wiring.py -q` | **23 passed** | 0 |
| 5 | Отсутствие изменений Stage E | SHA-256 всех 6 файлов Stage E vs `9d61f17` | UNCHANGED (§6) | — |
| 6 | Чистота ZIP | `unzip -l` (§9) | без cache/wrapper | — |

### 7.2. Полная регрессия репозитория (после восстановления)

| Тестовый набор | Команда (`python -m pytest <pkg> -q`) | Результат | Exit |
|---|---|---|---|
| `exit_glue/tests` | … | **85 passed** (62 Stage D + 23 Stage C) | 0 |
| `exit_contracts/tests` | … | **409 passed** (Stage B/C контракты + провайдеры + Stage E + import-boundary) | 0 |
| `historical_engine/tests` | … | **553 passed** | 0 |
| `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests` | … | **159 passed, 1 skipped** | 0 |
| `audit_ledger/tests` | … | **145 passed** | 0 |
| `candidate/tests` | … | **collection error** (pre-existing, §8.1) | 4 |
| `decision_engine/tests` | … | **180 passed** | 0 |
| `decision_stream/tests` | … | **62 passed** | 0 |
| `execution_audit_glue/tests` | … | **54 passed**, 3 warnings (§8.3) | 0 |
| `risk_gate/tests` | … | **93 passed** | 0 |
| `runtime_orchestration/tests` | … | **85 passed** | 0 |
| `signal_interpretation/tests` | … | **53 passed** | 0 |
| `virtual_execution/tests` | … | **312 passed** | 0 |
| `virtual_position/tests` | … | **207 passed** | 0 |
| `verification/h7_5_gate2_pre/tests` (Gate-2) | … | **89 passed** | 0 |
| `verification/h7_6_r2` | … | **108 passed, 9 skipped** | 0 |
| `verification/h7_6_r3` | … | **259 passed, 11 skipped** | 0 |
| `verification/h7_6_r4` | … | **218 passed, 5 skipped** | 0 |
| `verification/h7_6_r5` | … | **128 passed, 7 skipped** | 0 |
| `verification/h7_6_r6` | … | **106 passed, 2 skipped** | 0 |
| `verification/h7_6_r7` | … | **82 passed, 1 skipped** | 0 |
| `verification/h7_6_r8` | … | **39 passed** | 0 |

**Итого: 3 426 passed + 36 skipped + 0 failed (21 выполняющийся набор); 1 набор не собирается (pre-existing).** Каталоги `durable_persistence/`, `Samsung_V4_STAGE_H3/`, `verification/h7_6_r2…r8`-корни проверены на наличие тестов: исполняемые pytest-наборы обнаружены только в перечисленных выше путях.

---

## 8. Честное описание ограничений

### 8.1. Pre-existing отказ: `candidate/tests`

На **нетронутом** `9d61f17` (контрольная копия без каких-либо изменений) и на восстановленном дереве результат идентичен: 5 тестовых файлов (`candidate/tests/test_buy_registration_fix2.py:51`, `test_fail_closed.py:7`, `test_p0_defect_fixes.py:45`, `test_trading_flag.py:24`, `test_p0_batch2_late_execution.py:59`) выполняют `import main`, а файл `main.py` **отсутствует в tracked-дереве** `9d61f17` (проверено `git ls-tree -r`; 1 058 файлов, совпадений на `main.py`/`main/__init__.py` нет). Это дефект загруженного содержимого репозитория, не связанный с восстановлением; в скоуп Phase 1 не входит (файлы `candidate/` защищены). Зафиксирован как блокер-наблюдение для владельца.

### 8.2. Pre-existing skip/warnings

- `Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/tests/test_h_determinism.py:112` — 1 skipped: штатная логика «historical_engine недоступен в standalone-окружении H.2» (skip до и после восстановления, поведение не изменилось).
- 3× `PytestUnknownMarkWarning` (`pytest.mark.h75_impl` не зарегистрирован в pytest-конфигурации) — косметика, воспроизводится на baseline, вне скоупа.

### 8.3. Артефакт окружения `git worktree` (устранён выбором полного клона)

Первоначально восстановление и регрессия выполнялись в `git worktree`. В worktree `.git` является **файлом**-ссылкой, а не каталогом, поэтому тест `historical_engine/tests/test_hep12_readiness_harness.py::test_hep12_s2_filesystem_safety` (требующий наличия `.git/`-каталога в инвентаре корня репозитория) падал с `AssertionError: .git отсутствует в инвентаре`. Для исключения ложного отрицания вся работа перенесена в **полный клон** (настоящий каталог `.git/`): указанный тест **проходит**, набор `historical_engine/tests` — **553 passed, 0 failed**. Итоговые цифры §7 относятся именно к полному клону. Этот эпизод задокументирован как демонстрация fail-closed-поведения самого набора, не как дефект поставки.

### 8.4. Прочие ограничения

- Результаты получены в среде исполнителя и **не являются независимой проверкой**.
- Восстановленное состояние не закоммичено (запрещено заданием): передача владельцу — через ZIP (§9), извлекаемый в корень репозитория поверх текущего `main` (`9d61f17`).
- Локальная некоммиченная копия первого исполнителя в песочнице не удалялась и не изменялась (безопасность состояния; содержимое задокументировано в §2.4).
- Данные исключительно исследовательские: виртуальное исполнение, без брокера/сети/реальных денег; активация исполнения не производилась.

---

## 9. ZIP-поставка `HE_P16_STAGE_D_RECOVERY_01.zip`

Состав (извлекается непосредственно в корень репозитория, без wrapper-папки):

```
exit_glue/historical_context_wiring.py
exit_glue/tests/test_historical_context_wiring.py
01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/HE_P16_STAGE_D_CORRECTION_01_REPORT.md
01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_HISTORICAL_ENGINE/HE_P16_STAGE_D_RECOVERY_REPORT.md   <- этот отчёт
```

Проверки чистоты ZIP: отсутствие `.git`, `__pycache__`, `.pytest_cache`, временных и посторонних файлов — **подтверждено** (`unzip -l`; посторонних записей нет). Archive-vs-worktree: SHA-256 каждого распакованного файла совпадает с SHA-256 рабочего дерева и с авторитетными значениями §4.1 (отчёт — с собственным SHA, приведённым в передаваемых материалах).

---

## 10. STOP GATE

Phase 1 завершена. **Phase 2 (Stage E Correction) не начиналась** и будет начата только после явного подтверждения владельцем настоящей поставки. Владельцу передаются: ZIP, этот отчёт, SHA-доказательства (§4, §6), список файлов (§5), результаты тестов (§7), точный исходный HEAD `9d61f176953b884ae342787e0f21d6f664119b17`. Для Phase 2 baseline будет зафиксирован заново по актуальному `origin/main` после принятия Phase 1 (§3.1 задания); Stage E не корректировался, его состояние в `main` сохранено без изменений.
