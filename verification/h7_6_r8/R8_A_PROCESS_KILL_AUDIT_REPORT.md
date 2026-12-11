# SAMSUNG V4 CORE — H7.6
# R8_A_PROCESS_KILL_AUDIT_REPORT.md
# TASK R8-A-IMPLEMENTATION-01 — PROCESS-KILL CRASH VALIDATION MATRIX

**Режим проекта:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION
ONLY / NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION / NO
AUTOMATIC EXECUTION ACTIVATION. Никаких реальных ордеров, брокерских
вызовов, торговых операций или автоматической активации исполнения —
по построению поставки (единственная область изменений — тестовый
пакет `verification/h7_6_r8/`; никакой торговой функциональности).

**Статус N-07(v):** решение владельцем НЕ принято; варианты A/B/C1/C2
НЕ выбраны (досье §9.4); веточные поля и веточные терминальные исходы
НЕ реализованы; кандидат частичного ACK остаётся задокументированным
объектом, НЕ принятым; подтверждённая граница K не двигается; R8-A НЕ
выдаёт RECOVERY_COMPLETE на неподтверждённом кандидате.

**ОБЯЗАТЕЛЬНАЯ ФОРМУЛИРОВКА О ГРАНИЦАХ СВИДЕТЕЛЬСТВА:** R8-A
подтверждает только поведение системы при принудительном завершении
процесса на проверенных контрольных точках. OS-кэш при таком
завершении сохраняется. Эти результаты НЕ являются доказательством
сохранности данных при потере питания, namespace durability или
универсальной durability NTFS. U1/U2/U9 остаются UNPROVEN до
отдельного R8-B.

---

## 1. BASELINE И ОКРУЖЕНИЕ

| Параметр | Значение |
|---|---|
| Репозиторий | cristal-hub/Samsung-V4-CORE (branch main) |
| Требуемый baseline HEAD | `aa5e7fccd90ad7c7228063af4e9f5cc66dc8efad` |
| Фактический HEAD | `aa5e7fccd90ad7c7228063af4e9f5cc66dc8efad` — СОВПАДАЕТ (`git rev-parse HEAD`; рабочее дерево чистое, единственные изменения — новые файлы `verification/h7_6_r8/`) |
| HEAD после работы | `aa5e7fccd90ad7c7228063af4e9f5cc66dc8efad` (НЕ изменён: commit/push/PR/merge НЕ выполнялись; поставка — новые файлы в рабочем дереве) |
| ОС исполнения | Linux x86_64 (sandbox), ядро 5.10.134; POSIX-прогон |
| Python | 3.12.16 (единственный интерпретатор среды; отдельного прогона `py -3.11` в среде НЕТ — честное ограничение окружения, §10) |
| pytest | 9.0.2 |
| Файловая система тестового тома | overlayfs (корневой overlay контейнера; `stat -f -c %T /tmp` = overlayfs); физическая изоляция — tmp_path pytest по принятому шаблону R3/R4/R5/R7 (H76-TEST-HARNESS-CORRECTION-01) |
| Команда основной приёмки | `python3 -m pytest verification/h7_6_r8 -q` (POSIX-эквивалент; Windows-команда ТЗ `py -3.11 -m pytest verification/h7_6_r8 -q` — отдельный шаг владельца) |
| Способ запуска дочернего процесса | `subprocess.Popen([sys.executable, verification/h7_6_r8/child_worker.py, --control <json>], stdin=PIPE, stdout=PIPE, stderr=PIPE, cwd=<tmp_path>)` — реальный отдельный процесс ОС |
| Способ принудительного завершения | РОДИТЕЛЬСКИЙ `subprocess.Popen.kill()`. На POSIX — `send_signal(SIGKILL)` (код выхода -9). На Windows РОВНО тот же вызов — `_winapi.TerminateProcess(self._handle, 1)` (факт исходного кода CPython `subprocess.py`, ветка os.name == 'nt': `kill = terminate`; структурный тест `test_kill_mechanism_is_terminateprocess_on_windows_and_sigkill_posix` фиксирует это свойство `Popen.kill is Popen.terminate` и наличие `_winapi.TerminateProcess` в источнике `terminate()`). В ДАННОЙ среде (Linux) TerminateProcess НЕ исполнялся — Windows-валидация является отдельным обязательным шагом владельца |
| Подтверждение смерти процесса | `proc.wait()` + `proc.poll()` is not None; ожидаемый код: TerminateProcess → 1, SIGKILL → -9 (ассерт в каждом kill-сценарии) |

**Примечание о платформе.** Все прогоны выполнены на POSIX через
ратифицированный fault-injection seam R2 (FakeWindowsApi) — тот же
принятый прецедент наборов R2–R7. WinAPI-порт WindowsKernel32Api на
POSIX недоступен fail-closed (production-гвардия R2). **POSIX-результаты
НЕ выдаются за Windows-валидацию** (ТЗ §11): Windows-приёмка (реальный
kernel32 + TerminateProcess + локальная NTFS) — отдельный шаг владельца;
набор готов к запуску `py -3.11 -m pytest verification/h7_6_r8 -q` на
Windows без изменений кода (ветвление по `os.name == "nt"` в harness и
child worker: Windows — WindowsKernel32Api и TerminateProcess).

---

## 2. СПИСОК НОВЫХ ФАЙЛОВ (единственные изменения поставки)

`git status --porcelain` = 11 × `??` (ни одного `M`; ни одного файла
вне `verification/h7_6_r8/`):

| # | Файл | Роль |
|---|---|---|
| 1 | `verification/h7_6_r8/conftest.py` | Harness набора: bootstrap, fail-closed, изоляция tmp_path, сессионный корпус |
| 2 | `verification/h7_6_r8/crash_matrix.py` | ЗАКРЫТЫЙ каталог 26 контрольных точек + ЗАКРЫТАЯ матрица ожидаемых исходов N-01…N-17 |
| 3 | `verification/h7_6_r8/crash_harness.py` | Родительская машина kill-сценариев (подготовка хранилища, граница K, spawn, kill, R5→R6→R7, снимки) |
| 4 | `verification/h7_6_r8/child_worker.py` | Дочерний test-worker: реальный FlushCoordinator.flush() с блокировкой в контрольной точке |
| 5 | `verification/h7_6_r8/test_r8a_crash_matrix.py` | 26 параметризованных тестов × 3 повтора = 78 process-kill сценариев |
| 6 | `verification/h7_6_r8/test_r8a_negative.py` | Негативные тесты внешней подмены после kill до recovery (ТЗ §7) |
| 7 | `verification/h7_6_r8/test_r8a_structural.py` | Структурные тесты безопасности (механизм kill, запрет подмен, замкнутость матрицы, только существующие seams) |
| 8 | `verification/h7_6_r8/R8_A_TRACEABILITY_N01_N17.md` | Таблица трассируемости N-01…N-17 (ТЗ §8) |
| 9 | `verification/h7_6_r8/R8_A_SHA256_BEFORE.json` | Манифест защищённых поверхностей ДО работы (256 файлов) |
| 10 | `verification/h7_6_r8/R8_A_SHA256_AFTER.json` | Манифест защищённых поверхностей ПОСЛЕ работы (256 файлов) |
| 11 | `verification/h7_6_r8/R8_A_PROCESS_KILL_AUDIT_REPORT.md` | Настоящий отчёт (ТЗ §12) |

SHA-256 файлов поставки (на момент отчёта):

```
9020095a24c25b2c89d405b127a66418474dd94d420478008f09a7cdecb88e07  verification/h7_6_r8/conftest.py
88f68982be22cf59db8419a83e9c484b188a8bb8bdda175faa623f00631989ab  verification/h7_6_r8/crash_matrix.py
284cbe6f17bdc293b86362e44db8d628de5dd327f001b21b528c1012db950cec  verification/h7_6_r8/crash_harness.py
9a8a98d17919673c532a88ec2ae115ed0d76adab3ebd3ea598615826c328346e  verification/h7_6_r8/child_worker.py
54aaa2fb3821da02f46090037e6561484f065644213ca440850842cb3bf88442  verification/h7_6_r8/test_r8a_crash_matrix.py
e29e7304d98e9b16a24e8d59b9daa38c1e812bc34973c1645d85e0f3d0e0f08d  verification/h7_6_r8/test_r8a_negative.py
e18d88b95ddcbf579a9124f29f35d759e70c1962726f16196804fe7a415a6c54  verification/h7_6_r8/test_r8a_structural.py
65123c726b8fac53c1f0db2e4382609649aef2894066e7282fef5a754e35aa3d  verification/h7_6_r8/R8_A_SHA256_BEFORE.json
232d3a90c99040411663edb5541e9d34831e0396b8dda1e2e6f5713470b71588  verification/h7_6_r8/R8_A_SHA256_AFTER.json
```

---

## 3. КОНТРОЛЬНЫЕ ТОЧКИ И ПОВТОРЫ (ТЗ §4.1/§4.2/§4.3)

Закрытый каталог — `crash_matrix.ALL_CHECKPOINTS`, 26 точек:

**Фазовые точки FlushCoordinator (6; документ 2 §6):**

1. `phase_1_pj_after_write_segment` — после ЗАВЕРШЁННОЙ фазы 1 (PJ);
2. `phase_2_ej_after_write_segment` — после фазы 2 (EJ);
3. `phase_3_aj_after_write_segment` — после фазы 3 (AJ);
4. `phase_4_metadata_after_write_metadata` — после фазы 4 (METADATA);
5. `phase_5a_verify0_after_verify` — после успешного VERIFY-0, ДО
   начала ACK_COMMIT;
6. `phase_5b_ack_commit_after_commit_ack` — после успешного возврата
   ACK_COMMIT, до штатного завершения flush-цикла.

**Точки шагов примитива durable_write_once (документ 3 §3.1;
20 = 4 шага × 5 артефактов):** для каждого артефакта, РЕАЛЬНО
создаваемого в тестовом цикле (PJ segment; EJ segment; AJ segment;
metadata; ACK), точки `after_create_file_w` (после успешного
CreateFileW(CREATE_NEW)), `after_write_file` (после успешного
WriteFile), `after_flush_file_buffers` (после успешного
FlushFileBuffers), `after_close_handle` (после успешного CloseHandle).

Все три дельты корпуса (R6 main, фаза B) непусты (PJ=2, EJ=3, AJ=4
записи), поэтому все 5 артефактов создаются реально и все 20 точек
объявлены. Пустой suffix в корпусе отсутствует — пункта «точки не
объявляются пройденными из-за пустого suffix» применить не
потребовалось.

**Повторяемость:** каждая точка × РОВНО 3 повтора = **78 kill-сценариев**.
Каждый повтор: отдельное тестовое хранилище (tmp_path-изоляция,
имя `r8a-kill-<point>-<repeat>`), собственная подтверждённая исходная
граница K=1 (реальный flush фазы A корпуса), один цикл поколения
G=K+1 в собственном дочернем процессе, нулевое использование
результатов других повторов, ноль удалений/исправлений артефактов
после kill.

**Механизм контрольных точек — только существующие test seams
(ТЗ §4.2), ни одной правки production-кода:**

* шаги примитива: параметр `api=` конструкторов
  SegmentStore/MetadataStore/AckStore (R4) → внутренний seam-параметр
  `_api` примитива `durable_write_once` (R2, ТЗ R2 §8) —
  инструментированная обёртка делегирует реальному адаптеру и
  сигнализирует после каждого успешного шага;
* фазы: параметры `segment_store=` / `metadata_store=` / `ack_store=` /
  `verify0=` конструктора FlushCoordinator (R4; `verify0`
  документирован как fault-injection параметр) — прокси-обёртки
  делегируют реальным store'ам (`read_head` и прочие методы —
  прозрачное делегирование) и сигнализируют после каждой завершённой
  фазы;
* блокировка дочернего процесса: блокирующее чтение stdin после
  маркера; завершение — только родительский kill. Никаких `os._exit()`,
  `finally`-имитаций, graceful shutdown, mock-подмен (структурные
  тесты `test_r8a_structural.py` запрещают их по AST/tokenize-коду).

---

## 4. ФАКТИЧЕСКИЕ ИСХОДЫ RECOVERY ПОСЛЕ КАЖДОГО KILL

78/78 исходов совпали с закрытой матрицей; каждая точка дала
идентичный исход во всех трёх повторах (детерминированность);
байт-снимки хранилища до/после recovery совпали во всех 78 сценариях
(никаких исправлений/удалений/перезаписей recovery-механизмом);
ложных подтверждений поколения — 0; «тихих» искажений — 0.

K=1 (подтверждённая граница, реальный flush фазы A), G=2
(kill-цикл, дельты фазы B всех трёх журналов). Формат строки:
исход R5 / код ошибки BLOCKED-отчёта / применимые N-коды /
подтверждённая граница после recovery / исход полного протокола.

| Контрольная точка | Исход R5 | Код | Применимые N-коды | K' | Полный протокол | Повторов |
|---|---|---|---|---|---|---|
| phase_1_pj_after_write_segment | RECOVERY_BLOCKED | H76-B-31N | N-02, N-15 | 1 | — (BLOCKED терминален) | 3 |
| phase_2_ej_after_write_segment | RECOVERY_BLOCKED | H76-B-31N | N-03, N-15 | 1 | — | 3 |
| phase_3_aj_after_write_segment | RECOVERY_BLOCKED | H76-B-31N | N-04, N-15 | 1 | — | 3 |
| phase_4_metadata_after_write_metadata | RECOVERY_BLOCKED | H76-B-31N | N-04, N-06, N-07(а), N-09, N-15 | 1 | — | 3 |
| phase_5a_verify0_after_verify | RECOVERY_BLOCKED | H76-B-31N | N-04, N-06, N-07(а), N-09, N-15 | 1 | — | 3 |
| phase_5b_ack_commit_after_commit_ack | граница валидирована | — | N-01, N-08, N-16 | 2 | RECOVERY_COMPLETE, next=3 | 3 |
| pj_segment.after_create_file_w | RECOVERY_BLOCKED | H76-B-31N | N-02, N-15 | 1 | — | 3 |
| pj_segment.after_write_file | RECOVERY_BLOCKED | H76-B-31N | N-02, N-15 | 1 | — | 3 |
| pj_segment.after_flush_file_buffers | RECOVERY_BLOCKED | H76-B-31N | N-02, N-15 | 1 | — | 3 |
| pj_segment.after_close_handle | RECOVERY_BLOCKED | H76-B-31N | N-02, N-15 | 1 | — | 3 |
| ej_segment.after_create_file_w | RECOVERY_BLOCKED | H76-B-31N | N-03, N-15 | 1 | — | 3 |
| ej_segment.after_write_file | RECOVERY_BLOCKED | H76-B-31N | N-03, N-15 | 1 | — | 3 |
| ej_segment.after_flush_file_buffers | RECOVERY_BLOCKED | H76-B-31N | N-03, N-15 | 1 | — | 3 |
| ej_segment.after_close_handle | RECOVERY_BLOCKED | H76-B-31N | N-03, N-15 | 1 | — | 3 |
| aj_segment.after_create_file_w | RECOVERY_BLOCKED | H76-B-31N | N-04, N-15 | 1 | — | 3 |
| aj_segment.after_write_file | RECOVERY_BLOCKED | H76-B-31N | N-04, N-15 | 1 | — | 3 |
| aj_segment.after_flush_file_buffers | RECOVERY_BLOCKED | H76-B-31N | N-04, N-15 | 1 | — | 3 |
| aj_segment.after_close_handle | RECOVERY_BLOCKED | H76-B-31N | N-04, N-15 | 1 | — | 3 |
| metadata.after_create_file_w | RECOVERY_BLOCKED | H76-B-31N | N-04, N-05, N-15 | 1 | — | 3 |
| metadata.after_write_file | RECOVERY_BLOCKED | H76-B-31N | N-04, N-06, N-07(а), N-09, N-15 | 1 | — | 3 |
| metadata.after_flush_file_buffers | RECOVERY_BLOCKED | H76-B-31N | N-04, N-06, N-07(а), N-09, N-15 | 1 | — | 3 |
| metadata.after_close_handle | RECOVERY_BLOCKED | H76-B-31N | N-04, N-06, N-07(а), N-09, N-15 | 1 | — | 3 |
| ack.after_create_file_w | RECOVERY_BLOCKED | H76-B-33N | N-07(б) | None (гейт N2 не завершён — честное поле отчёта) | — | 3 |
| ack.after_write_file | граница валидирована | — | N-01, N-08, N-16 | 2 | RECOVERY_COMPLETE, next=3 | 3 |
| ack.after_flush_file_buffers | граница валидирована | — | N-01, N-08, N-16 | 2 | RECOVERY_COMPLETE, next=3 | 3 |
| ack.after_close_handle | граница валидирована | — | N-01, N-08, N-16 | 2 | RECOVERY_COMPLETE, next=3 | 3 |

Пояснения к ключевым строкам:

* **Все точки до записи ACK** (сегменты, metadata): хвост поколения G
  по именам → H76-B-31N → RECOVERY_BLOCKED; подтверждённая граница
  K=1 НЕ сдвинута; R6/R7 по контракту машины состояний не
  исполняются (BLOCKED терминален). Содержимое, записанное WriteFile
  до kill, сохраняется (OS-кэш переживает потерю процесса) и
  классифицируется по именам хвоста — подтверждением стать не может
  до ACK.
* **metadata.after_create_file_w** — точное окно N-05 (имя создано,
  содержимое отсутствует): непустой metadata-имя парсинг не проходит →
  применимость N-05; остальные точки metadata дают полный документ →
  N-06/N-09/N-07(а).
* **ack.after_create_file_w** — точное окно N-07(б): ack-файл с
  финальным именем ПУСТ; зонд нормативной частичной формы
  (`probe_partial_ack_document`, РОВНО строгий парсер R4-A над
  `raw + b"\n"`) отказывает на пустом теле → H76-B-33N → BLOCKED;
  гейт N2 не завершился → `confirmed_generation` в BLOCKED-отчёте
  честно None. Кандидат частичного ACK НЕ создаётся, K НЕ двигается,
  RECOVERY_COMPLETE отсутствует.
* **ack.after_write_file / flush / close и phase_5b** — полный
  канонический ACK (включая финальный `\n`) на диске: цепочка
  продлевается до G=2, полный протокол R5→R6→R7 → RECOVERY_COMPLETE на
  2, next=3, subsequent_flush_permitted=True. Это НЕ ложное
  подтверждение: все хеши/границы/байты верифицированы реальными
  гейтами N0–N6 по фактически присутствующему содержимому
  (документ 2 §7; документ 3 §3.2.1). Строгий парсер R4-A в тесте
  подтверждает каноничность ack-байтов после kill.

## 4.1. Негативный тест внешней подмены (ТЗ §7)

* `test_external_tamper_of_confirmed_metadata_after_kill_is_blocked`:
  kill в точке фазы 3 (AJ) → внешняя канонически-валидная подмена
  содержимого ПОДТВЕРЖДЁННОГО metadata-000001.json (content-hash
  изменён, форма корректна) → recovery → **BLOCKED, H76-B-33N,
  применимый N-14**; подменённые байты НЕ изменены recovery; удаления/
  перезаписи нет; RECOVERY_COMPLETE нет.
* `test_external_tamper_of_tail_segment_after_kill_is_blocked`:
  kill перед ACK_COMMIT → внешняя байтовая подмена хвостового сегмента
  поколения G → recovery → **BLOCKED, H76-B-31N (N-04+N-15)**; хвост
  не удалён и не исправлен; RECOVERY_COMPLETE нет.

---

## 5. ТАБЛИЦА ТРАССИРУЕМОСТИ N-01…N-17

Полная таблица — `verification/h7_6_r8/R8_A_TRACEABILITY_N01_N17.md`.
Сводка:

| Группа | N-коды | Как получено |
|---|---|---|
| Воспроизведено настоящим process-kill | N-02, N-03, N-04, N-05, N-06, N-07(а), N-07(б), N-09, N-15; N-01/N-08/N-16 (окна чистой границы после полного ACK) | 26 точек × 3 повтора = 78 kill-сценариев; исходы точно матричные |
| Воспроизведено внешней подменой (ТЗ §7, отдельный негативный тест — НЕ process-kill) | N-14 | подмена подтверждённого metadata до recovery → BLOCKED |
| НЕ воспроизводится process-kill — покрытие существующими тестами (не изменялись) | N-07(в), N-10, N-11, N-12, N-13, N-17 | `h7_6_r5/test_ack_chain.py` (C18–C28), `h7_6_r5/test_tail_classification.py` (F_N01…F_N17), `h7_6_r5/test_metadata_bind.py` (D29–D36), `h7_6_r5/test_correction_r5a.py` (CA1–CA5), `h7_6_r5/test_startup_discovery.py`, `h7_6_r5/test_failclosed_readonly.py` (G55/G56/G58/G59), `h7_6_r7/test_crosslayer.py::test_candidate_not_becomes_k_not_restored_no_branch_terminal` |

Искусственного получения всех N-01…N-17 через process-kill не
предпринималось (ТЗ §8): состояния, нормативно требующие внешней
порчи/удаления/потери (N-07(в), N-10, N-11, N-12, N-13, N-17), через
process-kill недостижимы (process-kill сохраняет OS-кэш и не удаляет
артефакты); их покрытие подтверждено ссылками на существующие тесты.

---

## 6. РЕЗУЛЬТАТЫ R8-A (ТЗ §11)

| # | Требование приёмки | Результат |
|---|---|---|
| 1 | Каждая контрольная точка проверена минимум трижды | 26 точек × 3 повтора = 78 kill-сценариев; детерминированность по повторам — 100% |
| 2 | Для kill используется реальное завершение дочернего процесса родителем | Да: `subprocess.Popen.kill()` из родительского процесса (POSIX: SIGKILL; Windows: тот же вызов — TerminateProcess, факт CPython; структурный тест фиксирует) |
| 3 | Родитель убеждается, что процесс действительно завершён | Да: `wait()` + `poll()` + ожидаемый код выхода (POSIX -9; Windows 1) в КАЖДОМ сценарии |
| 4 | После каждого kill выполняется настоящее R5→R6→R7 recovery | Да: `run_recovery` (R5) → `run_replay` (R6) → `run_crosslayer` (R7, RecoverySession КАК ЕСТЬ) при валидированной границе; BLOCKED — терминален по машине состояний; никакой упрощённой реализации |
| 5 | Все результаты совпадают с нормативной матрицей | 78/78 исходов = закрытая матрица crash_matrix.py (документ 2 §8) |
| 6 | Нет ни одного ложного подтверждения поколения | 0: все BLOCKED-исходы сохраняют K=1 (или честный None при отказе N2); COMPLETE только на фактически верифицированном полном ACK |
| 7 | Нет ни одного тихого искажения истории | 0: байт-снимки после kill == после recovery во всех 78 сценариях |
| 8 | Нет автоматического исправления или удаления артефактов | 0 операций удаления/перезаписи/усечения в harness (структурный тест запрещает по AST); snapshots идентичны |
| 9 | Внешняя подмена обнаруживается и приводит к BLOCKED | Да: N-14-тест (подтверждённый metadata) и хвост-тест — оба BLOCKED, без тихого восстановления |
| 10 | SHA256 protected paths: 0 изменений | ДО: 256 файлов; ПОСЛЕ: 256 файлов; ИЗМЕНЁННЫХ 0, УДАЛЁННЫХ 0, НОВЫХ в защищённой области 0 (§7) |
| 11 | Нет изменений production-кода | Да: `git status` — только новые файлы `verification/h7_6_r8/` |
| 12 | Нет новых публичных типов, ошибок или кодов | Да: матрица использует только закрытые перечни (`RecoveryOutcome`, `CLOSED_CASE_IDS`, существующие коды H76-B-xxN); структурный тест проверяет |
| 13 | Никаких durability claims | Да: см. обязательную формулировку в шапке; границы сведетельства — только потеря процесса |

Прогон набора: `python3 -m pytest verification/h7_6_r8 -q` →
**39 passed** (~55 s; 26 матричных × 3 повтора внутри + 2 негативных +
11 структурных).

---

## 7. SHA-256 КОНТРОЛЬ ЗАЩИЩЁННЫХ ПОВЕРХНОСТЕЙ (ТЗ §13)

Манифесты: `verification/h7_6_r8/R8_A_SHA256_BEFORE.json` (256 файлов,
фаза before) и `verification/h7_6_r8/R8_A_SHA256_AFTER.json` (256
файлов, фаза after; тот же скрипт съёма).

Область съёма (защищённые R2–R7 production paths + нормативные
документы + Owner Ratification + досье N-07(v) + план R6/R7 +
существующие тесты R2–R7): `durable_persistence/**`,
`virtual_position/**`, `virtual_execution/**`, `audit_ledger/**`,
`execution_audit_glue/**`, H2-валидаторы
(`Samsung_V4_STAGE_H2_INTEGRATED_VERIFIED/validators/**`),
`SAMSUNG_V4_STAGE_H7_6_PERSISTENCE/**`,
`SAMSUNG_V4_STAGE_H7_6_IMPLEMENTATION_SPEC/**`,
`SAMSUNG_V4_STAGE_H7_6_OWNER_RATIFICATION/**`,
`SAMSUNG_V4_STAGE_H7_6_FINAL_DOSSIER_AUDIT/**`,
`verification/h7_6_r2/** … verification/h7_6_r7/**`,
`N07V_OWNER_DECISION_DOSSIER.md`, `R6_R7_ARCHITECTURE_PLAN.md`.

Результат сравнения before→after:

| Класс | Результат |
|---|---|
| ИЗМЕНЁННЫЕ защищённые файлы | **0** |
| УДАЛЁННЫЕ файлы | **0** |
| НОВЫЕ файлы в защищённой области | **0** |
| Новые файлы вне области съёма | 11 — только поставка R8-A (`verification/h7_6_r8/`) |

Кросс-проверка: 250 файлов, общих с манифестом AFTER поставки R7
(`verification/h7_6_r7/R7_SHA256_AFTER.json`), — все хеши совпадают
(0 расхождений); 6 дополнительных файлов текущего манифеста — сами
файлы поставки R7 (отчёт, манифесты, conftest, тесты), присутствующие
в baseline `aa5e7fcc`. Исключение для R8-A не применялось.

---

## 8. ОГРАНИЧЕНИЯ И ЧЕСТНЫЕ ЗАЯВЛЕНИЯ (ТЗ §11/§12)

1. **Платформа.** Прогоны выполнены на POSIX (Linux x86_64, overlayfs)
   через ратифицированный fault-injection seam R2 (FakeWindowsApi) и
   POSIX-механизм `Popen.kill()` = `send_signal(SIGKILL)`. **Это НЕ
   Windows-валидация.** Windows-приёмка (реальный WindowsKernel32Api,
   реальный `_winapi.TerminateProcess`, локальная NTFS, `py -3.11`)
   — обязательный отдельный шаг владельца; набор к нему готов без
   изменений кода (ветвление по `os.name`).
2. **Механизм kill.** На Windows `subprocess.Popen.kill() ==
   subprocess.Popen.terminate()` и вызывает
   `_winapi.TerminateProcess(self._handle, 1)` — факт исходного кода
   CPython 3.12 (`subprocess.py`), зафиксирован структурным тестом.
   В данной среде TerminateProcess НЕ исполнялся.
3. **Python.** Среда содержит ровно один интерпретатор — 3.12.16;
   прогона на 3.11 НЕТ (ограничение окружения; команда ТЗ `py -3.11`
   выполняется владельцем).
4. **Границы сведетельства.** Все результаты — о потере ПРОЦЕССА.
   OS-кэш при TerminateProcess/SIGKILL сохраняется; содержимое,
   записанное WriteFile до kill, читаемо после kill. Никаких
   durability-заявлений: U1/U2/U9 остаются UNPROVEN до R8-B.
5. **N-07(в) не воспроизводится process-kill.** Частичная форма ACK
   (каноническое тело без финального `\n`) требует torn write при
   потере питания (U2) — примитив пишет payload ОДНИМ WriteFile; в
   process-kill ACK либо отсутствует (до CreateFileW), либо пуст
   (после CreateFileW → N-07(б)), либо полный валидный (после
   WriteFile → N-08-состояние). Покрытие N-07(в) — существующие тесты
   (§5 таблицы трассируемости); никакая ветка N-07(v) не реализована.
6. **До-существующие падения структурных тестов baseline (НЕ R8-A).**
   На baseline `aa5e7fcc` (дерево чистое, до поставки) 4 структурных
   теста более ранних эпох падают: `h7_6_r5/test_failclosed_readonly.
   py::test_G63_structural_ast_audit_read_only` (ожидает 10 модулей
   recovery-пакета — R7 добавил crosslayer.py, стало 12),
   `::test_G62_no_broker_live_execution_imports` (скан R5-эпохи не
   знает санкционированный импорт execution_audit_glue в crosslayer.py),
   `h7_6_r3/test_negative_constraints.py::TestStructuralNoFutureStages::
   test_no_future_stage_directories_created` и `::test_no_trading_or_
   broker_imports` (сканы R3-эпохи до появления пакетов flush/recovery).
   Эти падения существовали ДО R8-A и воспроизведены на ЧИСТОМ baseline
   (поставка R8-A временно убрана из рабочего дерева — падения
   идентичны), не связаны с поставкой (защищённые тесты не изменялись)
   и не затрагивают ни один исход матрицы. Регрессионный прогон с
   поставкой R8-A: `pytest verification/h7_6_r2..r7 -q` → 895 passed,
   34 skipped, те же РОВНО 4 до-существующих падения — нового отказа
   не появилось, ни один существующий тест не сломан.
7. **Файловая система тестового тома** — overlayfs (sandbox).
   Проверка `H76_TMP_VOLUME_NOT_C` применяется на Windows
   (fail-closed); на POSIX тестовые хранилища изолируются tmp_path по
   принятому шаблону. Никаких тестов на реальном рабочем хранилище;
   никаких общих каталогов между сценариями; никаких удалений
   пользовательских данных.
8. **R8-B не выполнялся и не имитировался**: никаких физических
   экспериментов, отключений питания, перезагрузок, проверок
   hardware disk cache или namespace durability. Никаких recovery
   checkpoints, persistent session state, автоматических retry,
   автоусечений, резервных копий, дополнительных журналов/индексов/
   кэшей/механизмов восстановления не добавлено.

## 9. STOP CONDITIONS

Ни одно из условий останова не активировано: production-код R2–R7 не
изменялся; процесс достоверно останавливался во всех 26 точках (78/78
маркеров + контроль состояния диска); исходы recovery во всех
сценариях совпали с нормативной матрицей; ложных подтверждений
поколения не обнаружено; выбор N-07(v) не потребовался; изменения
protected API не потребовались; пользовательские/рабочие данные не
затронуты; физические эксперименты не выполнялись.

---

## 10. ЧЕСТНОСТЬ ОКРУЖЕНИЯ ИСПОЛНЕНИЯ

Среда исполнения (GLM sandbox) отличается от целевой среды владельца
(Windows + NTFS + `py -3.11`). Всё, что относится к Windows-специфике
(реальный kernel32, FlushFileBuffers на NTFS, TerminateProcess,
том C:, NTFS-проверка GetVolumeInformationW), исполнено ТОЛЬКО через
документированные механизмы: production-гвардию R2 (fail-closed на
не-Windows), ратифицированный seam FakeWindowsApi и структурные
проверки исходного кода CPython. Ничто из этого не выдаётся за
Windows-валидацию; Windows-часть приёмки R8-A выполняет владелец.

**Повтор обязательной формулировки:** R8-A подтверждает только
поведение системы при принудительном завершении процесса на
проверенных контрольных точках. OS-кэш при таком завершении
сохраняется. Эти результаты НЕ являются доказательством сохранности
данных при потере питания, namespace durability или универсальной
durability NTFS. U1/U2/U9 остаются UNPROVEN до отдельного R8-B.
