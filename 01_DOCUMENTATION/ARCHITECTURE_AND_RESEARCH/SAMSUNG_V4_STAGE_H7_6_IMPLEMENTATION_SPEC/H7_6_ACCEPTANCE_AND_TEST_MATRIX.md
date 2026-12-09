# SAMSUNG V4 CORE — H7.6 — IMPLEMENTATION SPECIFICATION
# H7_6_ACCEPTANCE_AND_TEST_MATRIX.md — МАТРИЦА ПРИЁМКИ И ТЕСТОВ
# (ТРЕБОВАНИЕ → ТЕСТ → ОЖИДАНИЕ → НЕГАТИВ → ЭТАП → СТАТУС
# ДОКАЗАТЕЛЬСТВА)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Implementation Specification (документ 7 из 8 + манифест)
**Базовый commit:** `5519addfb4affb3981186b42badec18cae19a1e0`
**Ревизия:** **OWNER RATIFICATION** (ратификация владельца
2026-12-09: спецификация утверждена — ACCEPTED WITH LIMITATIONS;
OD-NEW-5 ACCEPT утверждает тест-методологию: pytest;
subprocess/TerminateProcess для R8-A; владельческая процедура R8-B;
содержание не изменялось — обновлены только шапки/статусы).
История: Correction A/B/C/D/E сохранены (Correction C: заголовок/
статус; W-строки соответствуют C-требованиям).
**Дата:** 2026-12-09. **Статус:** **OWNER RATIFIED WITH LIMITATIONS —
R2 NOT YET AUTHORIZED.** Спецификация утверждена владельцем
(ACCEPTED WITH LIMITATIONS); начало R2 — только после отдельного
явного разрешения владельца (ратификация §4).

**Легенда статуса доказательства:**
* `DESIGN` — требование закреплено спецификацией; доказательство
  динамикой на этапе Rx (Rx-PENDING).
* `CODE-VERIFIED` — подтверждено фактическим исходным кодом на
  baseline 1080748 (проверка настоящего аудита: composition.py:597-632,
  engine.py:1875-1899/2065-2192/2204-2331, journal.py, manager.py:1108-1290,
  canonical.py:113-123, model.py:343-359, persistence.py:82-126,
  ledger.py:211-300, coordinator.py:250-285).
* `UNPROVEN` — свойство принципиально не доказуемо до выполнения
  указанного этапа (запрещено заявлять до R8).
* `RATIFIED` — владенческое решение (Decision Record), не
  техническое доказательство.

---

## 1. КРАШ-МАТРИЦА И ACK (Mode N)

| ID | Требование | Источник | Тест | Ожидание | Негатив | R | Статус |
|---|---|---|---|---|---|---|---|
| A-01 | Полный цикл PJ→EJ→AJ→METADATA→ACK_COMMIT | B-1 | R4 acceptance | ack-<G> записан последним; chain валиден | попытка ACK до METADATA — структурно невозможна | R4 | DESIGN |
| A-02 | ACK_COMMIT — единственная точка подтверждения | B-1/Stage 0 §3.4 | R4/R5 | recovery COMPLETE только при валидном ack K | metadata без ack → B-31N BLOCKED | R4/R5 | DESIGN |
| A-03 | ACK schema без witness-полей | B-1/B-3 | R4 | схема = §3 док.2; поле witness_content_sha256 отсутствует структурно | witness-артефакт → H76-B-28N BLOCKED | R3/R4 | DESIGN |
| A-04 | ack-цепочка 1..K непрерывна, prev-хеши валидны | док.2 §7 N2 | R5 | gap/branch/hash-мismatch → H76-B-33N | удаление ack j (j<K) → BLOCKED | R5 | DESIGN |
| A-05 | ACK→metadata bind по content-hash | док.2 N3 | R5 | несуществующая metadata → H76-B-32N; mismatch → H76-B-33N | подмена metadata → BLOCKED | R5 | DESIGN |
| A-06 | Случай (a): утрачен ТОЛЬКО ack K → хвост → BLOCKED (обнаружим); случай (b): координированная утрата поколения K → COMPLETE на K−1 (принципиально необнаружим; L-9) | A-4/док.5 §10 | R5/R8-A | (a) H76-B-31N; (b) COMPLETE на K−1 с формулировкой отчёта «граница верифицирована» (НЕ «история не утрачивалась») | трактовка отсутствия хвоста как доказательства целостности истории — ЗАПРЕЩЕНА; авто-отбрасывание хвоста — запрещено | R5 | DESIGN; компенсации — **OD-NEW-2 OPEN OWNER DECISION** (док.8 §3.1) |
| A-07 | Полная классификация N-01…N-17 (N-07 — по подслучаям (а)/(б)/(в)) | док.2 §8 | R5 (+R8-A по всем точкам kill) | каждый сценарий/подслучай → РОВНО предсказанный исход | любой нематричный исход → stop R8 | R5/R8 | DESIGN |
| A-08 | Верификация prev-ack при ветвлении | L-14 | R5 | два файла G → H76-B-33N | молчаливый выбор «победителя» запрещён | R5 | DESIGN |

## 2. METADATA И СЕГМЕНТЫ

| ID | Требование | Источник | Тест | Ожидание | Негатив | R | Статус |
|---|---|---|---|---|---|---|---|
| M-01 | metadata — манифест, НЕ подтверждение | Stage 0 §3.4 | R5 | metadata без ack → хвост/B-31N | использование metadata как границы — запрещено | R5 | DESIGN |
| M-02 | metadata-цепочка prev-хешей | док.2 §2 | R5 | разрыв prev_metadata → H76-B-33N | подмена метадаты G−1 → BLOCKED | R5 | DESIGN |
| M-03 | segment_digest валиден у каждого перечисленного сегмента | док.2 N4 | R5 | подмена байтов → H76-B-33N | «проверка целостности» без пересчёта хеша — запрещена | R5 | DESIGN |
| M-04 | Единый EJ-сегмент в исходном record_index порядке | B-2 | R4/R7 | сегмент = дельта в append-порядке; перестановки → H76-B-21N | сортировка для маскировки — запрещена | R4/R7 | CODE-VERIFIED (journal.py:110-112) + DESIGN |
| M-05 | verbatim-принцип записей | B-2 | R7 | byte-equivalent payload; запись вне формы → отказ | «подгонка» формы запрещена | R6/R7 | DESIGN |
| M-06 | Границы first/last_record_index смежны между поколениями | док.2 N4 | R5 | дыра → H76-B-21N/22N | скрытая потеря → BLOCKED | R5 | DESIGN |

## 3. RESTORE И REPLAY

| ID | Требование | Источник | Тест | Ожидание | Негатив | R | Статус |
|---|---|---|---|---|---|---|---|
| R-01 | restore_records: только на пустой журнал; смежный record_index; перерасчёт record_sha256 | C-1/док.4 §4 | R6 | refusal на непустом; digest-mismatch → RestoreDigestError | приватная инъекция _records.append — запрещена структурно | R6 | DESIGN (контракт RATIFIED; реализация — R6 stop-gate) |
| R-02 | verify_continuity после restore | Stage 0 §5 | R6/R7 | 0..n−1 без дыр | дыра → отказ | R6 | CODE-VERIFIED (journal.py:182-193) |
| R-03 | Per-record identity без processing_timestamp | V-9=B | R6 | identity 6 полей; метка verbatim вне identity | время в identity — запрещено | R6 | CODE-VERIFIED (identity.py:60-80) |
| R-04 | P-ID-проекции/дайджест-композиции не изменились | Stage 0 H76-DV-7 | R6 | six-field reconcile совпадает с audit_ledger.reconcile | изменение формул — запрещено | R6 | CODE-VERIFIED (reconcile.py:61-90) |
| R-05 | Восстановление движков через существующие recovery | Stage 0 §5 | R7 | engine.recover/manager.recover/ledger.recover — поведение не меняется | любые правки protected-логики — запрещены | R7 | CODE-VERIFIED + §0 ROADMAP |
| R-06 | Снимки — только верификационные якоря | B-4 | R7 | verify поверх полного replay; mismatch → BLOCKED | снимок-как-источник — запрещён | R7 | DESIGN |

## 4. RESET И FILL

| ID | Требование | Источник | Тест | Ожидание | Негатив | R | Статус |
|---|---|---|---|---|---|---|---|
| F-01 | RESET_CLEARING — отдельный протокол (синтетический ключ, observation→CLEARING) | B-5/Stage 0 §9 | R7 | RESET-тройки валидны без fill_created | требование fill_created к RESET — запрещено | R7 | CODE-VERIFIED (canonical.py:113-123; manager.py:1264-1284) |
| F-02 | fill-пары: fill_created ↔ PJ-переход ↔ fill_applied | B-5/§8.1/8.2 | R7 | каждое нарушение строки таблиц → BLOCKED | позиция «как применённая» по одному EJ — запрещена (H76-B-22) | R7 | CODE-VERIFIED (engine.py:2065-2192; composition.py:607-624) |
| F-03 | Гейты якорные, НЕ порядковые; PI-2 NOT COVERED | L-1/B-5 | R7 (текст-контроль) | диагностики не заявляют глобальный порядок | формулировка «порядок доказан» — запрещена | R7 | DESIGN (RATIFIED L-1) |

## 5. WINDOWS DURABILITY

| ID | Требование | Источник | Тест | Ожидание | Негатив | R | Статус |
|---|---|---|---|---|---|---|---|
| W-01 | write-once = CreateFileW(CREATE_NEW) → WriteFile (проверка written==len) → FlushFileBuffers → CloseHandle; атомарность ИМЕНИ — документирована; namespace durability НЕ заявляется (U9) (Correction B-1/B-2) | док.3 §2.1/§2.5/§3.1 (REF-1a-1d) | T-W1/T-W3/T-W9 | артефакт создан; гонка создателей → ровно один успех; HANDLE↔fd не смешиваются | MOVEFILE_REPLACE_EXISTING/os.replace/temp+rename в любом пути записи — ЗАПРЕЩЕНЫ (grep-контроль); CloseHandle как маркер долговечности — запрещён | R2 | DESIGN (REF-1a-1d, документированные контракты) |
| W-02 | Отказ WriteFile/FlushFileBuffers (или written<len) → fail-closed; частичный файл финального имени классифицируется по содержимому (W-β) | док.3 §3.1/§3.2 | T-W2 | имя ≤ K → H76-B-33N; имя > K → H76-B-31N; повторная запись того же имени → WriteOnceViolationError | «тихий» повтор без классификации; запись поверх частичного файла — запрещены (B-2E) | R2/R5 | DESIGN |
| W-03 | Недоступность CREATE_NEW/O_EXCL-пути → полный отказ примитива | док.3 §3.3 | T-W5 | PersistenceError; никакого os.replace/temp-rename fallback | fallback — запрещён | R2 | DESIGN |
| W-04 | NTFS-проверка при init | док.3 §4 | T-W6 | не-NTFS → отказ init | FAT32-том принят — запрещено | R2/R3 | DESIGN |
| W-05 | process-kill матрица по фазам и окнам W-α/W-β/W-γ | док.3 §7 R8-A | R8-A | каждый kill → матричный исход (N-07 по подслучаям) | нематричный исход → stop | R8 | DESIGN |
| W-06 | Real power-loss на целевой конфигурации: исходы согласованы; результат — эмпирическое свидетельство НА ПРОВЕРЕННОЙ КОНФИГУРАЦИИ, не универсальная гарантия для всех устройств NTFS (Correction B-1F) | BL-5/L-16; док.3 §7 | R8-B | все исходы согласованы; ни одной тихой порчи; конфигурация зафиксирована в отчёте | без R8-B — durability-заявления запрещены; обобщение на все устройства — запрещено | R8 | **UNPROVEN (до R8-B; после R8-B — эмпирическое per-конфигурация)** |
| W-07 | Hardware flush-честность | док.3 §5 U1 | R8-B | обнаружение → BLOCKED, не порча | заявлять гарантию — запрещено | R8 | **UNPROVEN** |
| W-08 | dir-handle flush НЕ обязателен для корректности | док.3 §5 U3 | T-W7-контекст | протокол работает без него | опора на недокументированное — запрещена | R2 | UNPROVEN-опционально |
| W-09 | R8-A ≠ R8-B: успех process-kill тестов НЕ является durability-доказательством (Correction A-1) | док.3 §7 | R8-отчёт (evidence-классификация) | отчёт разделяет классы свидетельств | смешение классов в отчёте — запрещено | R8 | DESIGN |
| W-10 | Retry/deadline: ≤3 попытки, только ERROR_SHARING_VIOLATION/ERROR_ACCESS_DENIED, deadline 15 с только в адаптере, wall-clock не входит в артефакты/порядок (Correction A-5) | док.3 §3.4 | T-W4/T-W8 | серия детерминирована; исчерпание → StorageIOError; wall-clock-изоляция подтверждена | бесконечные ретраи; ретрай ERROR_FILE_EXISTS/обычных IO-кодов — запрещены | R2 | DESIGN |
| W-11 | Долговечность directory entry / namespace (U9): НЕ документирована Microsoft; не заявляется ни в W-γ, ни в отчётах; проверяется ТОЛЬКО R8-B эмпирически per-конфигурация (Correction B-1D) | док.3 §2.5(4)/§3.2 W-γ/§5 U9 | T-W1-контекст (формулировки) + R8-B | формулировки W-γ/отчётов содержат оговорки U9/per-конфигурация | заявлять namespace durability на основании FlushFileBuffers/CloseHandle — ЗАПРЕЩЕНО (stop док.3 §8 п.5) | R2/R8 | **UNPROVEN (U9)** |

## 6. ИНИЦИАЛИЗАЦИЯ, RECOVERY, RETENTION, ГРАНИЦЫ

| ID | Требование | Источник | Тест | Ожидание | Негатив | R | Статус |
|---|---|---|---|---|---|---|---|
| I-01 | init_storage только явный INITIALIZE_NEW; отказ при артефактах | C-9/OD-H76-11 | R3 | StorageInitRefusedError | авто/повторный init — запрещены | R3 | DESIGN (RATIFIED) |
| I-02 | Пустой каталог ≠ доказательство новизны | C-9/L-11 | R3 | RECOVER_EXISTING+пусто → H76-B-34N | «новое по пустоте» — запрещено | R3 | DESIGN (RATIFIED) |
| I-03 | Mode N: никаких witness-каталогов/witness-000000 | C-9 | R3/R5 | witness-артефакт → H76-B-28N | создание заглушек — запрещено | R3 | DESIGN (RATIFIED) |
| RC-01 | 10 состояний; BLOCKED→COMPLETE только явным path | B-3 | R5 | переход-тест | программный обход — запрещён | R5 | DESIGN (RATIFIED) |
| RC-02 | Runbook'и RB-1…RB-7 воспроизводимы | ND-3 | R9 | прогон каждого runbook | отсутствие runbook — условие не-приёмки R9 | R9 | DESIGN (ND-3 RATIFIED-defer) |
| RC-03 | Incident record при усечении/восстановлении — форма/конфликт/backup по A-3 | C-8/док.5 §9.1 | R9 + IR-01…IR-04 | записи incidents/ соответствуют форме §9.1 | усечение без инцидента; запись в обход write-once — запрещены | R9 | DESIGN |
| RT-01 | Никакого автоудаления подтверждённых записей; монотонный рост | C-5/L-22 | R4-R9 | API не имеет путей удаления подтверждённых | авто-ротация — запрещена | все | DESIGN (RATIFIED) |
| RT-02 | Disk-full → fail-closed отказ цикла до ACK | L-22 | R4 (эмуляция IO-отказа) | StorageIOError; частичный хвост классифицирован | игнор-запись — запрещена | R4 | DESIGN |
| S-01 | READ ONLY/RESEARCH ONLY/…/NO EXECUTION ACTIVATION | L-17 | R9 + grep-контроль поставки | ни одного кода активации | активация EXECUTION — запрещена | все | DESIGN (RATIFIED, безусловно) |
| S-02 | Однописатель; конкурентный доступ вне v1 | L-19 | R4 (тест-документация) | одновременный FlushCoordinator → отказ | multiprocess-поддержка — запрещена | R4 | DESIGN |
| S-03 | RESUME честно заблокирован при недоказанном продолжении эпохи | C-3/L-18 | R7 | EPOCH_CONTINUATION_UNAVAILABLE | скрытое продолжение — запрещено | R7 | DESIGN (RATIFIED) |
| S-04 | Watermark не персистентится H7.6 | L-5 | R7 | новый координатор = −1; replay+dedup | персистентный watermark — запрещён | R7 | CODE-VERIFIED (coordinator.py) |
| S-05 | Upstream-журналы не персистентятся | L-4 | R3 (раскладка) | в хранилище только pj/ej/aj | upstream-сегменты — запрещены | R3 | DESIGN (RATIFIED) |
| S-06 | AJ не реконструируется из EJ | L-21 | R5 | утрата AJ → H76-B-32N BLOCKED | синтетическая реконструкция — запрещена | R5 | DESIGN |
| S-07 | Системное время не участвует в порядке/подтверждении | B-2 | R4 (grep+schema) | нет time-полей в артефактах | time-проверки в тестах — запрещены | R4 | DESIGN (RATIFIED) |
| S-08 | Flush после каждого deliver() с непустым suffix и после RecoverySession | C-4 | R7 (интеграционная точка) | каденс соблюдён (наблюдение) | конвейеризация циклов — запрещена | R7 | DESIGN (RATIFIED) |

## 7. ВРЕМЕННЫЕ/ЧАСТИЧНЫЕ ФАЙЛЫ (Correction A-2)

| ID | Требование | Источник | Тест | Ожидание | Негатив | R | Статус |
|---|---|---|---|---|---|---|---|
| T-01 | Классификация частичного файла: до ACK_COMMIT (имя > K) → H76-B-31N; после ACK_COMMIT (имя ≤ K) → H76-B-33N | док.2 §1.2/§8; док.3 §3.2 | R5-синтез (частичный сегмент/metadata/ack в обоих диапазонах) | РОВНО матричный исход; содержимое частичного файла не подтверждается | приёмка частичного файла как подтверждённой записи — запрещена | R5 | DESIGN |
| T-02 | Неизвестное временное имя (любой `*.tmp`/`*.bak`/вне закрытого перечня) → H76-B-28N BLOCKED | док.2 §1.2/§7 N0 | R3/R5 | BLOCKED с инвентарём | молчаливое игнорирование/автоудаление — запрещены | R3/R5 | DESIGN |
| T-03 | Несколько частичных файлов одного поколения → РОВНО ОДИН исход (хвост → H76-B-31N), полный инвентарь | док.2 §1.2 | R5 | все файлы перечислены в диагностике | частичная обработка/дедуп — запрещены | R5 | DESIGN |

## 8. INCIDENT RECORDS (Correction A-3)

| ID | Требование | Источник | Тест | Ожидание | Негатив | R | Статус |
|---|---|---|---|---|---|---|---|
| IR-01 | Форма/расположение: `incidents/incident-<n:06d>.json`, write-once через durable_write_once; конфликт номера → WriteOnceViolationError и предложение n+1 | док.5 §9.1; док.4 §2 | R9 (прогон RB-2/RB-4) | записи соответствуют форме; перезапись невозможна | запись в обход write-once — запрещена | R9 | DESIGN |
| IR-02 | Discovery отличает incident-шаблон от неизвестных артефактов; повреждённый/дублирующий incident → предупреждение, НЕ BLOCKED | док.5 §9.1 п.3 | R3/R5 | предупреждение в отчёте; вердикт recovery не меняется | отсутствие/порча incident → BLOCKED — ЗАПРЕЩЕНО | R3/R5 | DESIGN |
| IR-03 | Incident records вне ACK-цепочки и вне verify-гейтов; не изменяют подтверждённую историю | док.5 §9.1 п.2; док.2 §9 п.11 | R5 (гейт-изоляция) | N2–N6 не читают incidents/ | использование incident как подтверждения — запрещено | R5 | DESIGN |
| IR-04 | Backup/restore: incidents/ копируются с деревом; валидность восстановления определяется только ACK-цепочкой; расхождение с вне-полосным журналом → предупреждение | док.5 §9.1 п.5 | R9 (RB-6) | вердикт по §3 алгоритму | влияние incident на COMPLETE/BLOCKED — запрещено | R9 | DESIGN |

## 9. СВОДКА

* Всего требований: **57** (A-01…A-08, M-01…M-06, R-01…R-06,
  F-01…F-03, W-01…W-11, I-01…I-03, RC-01…RC-03, RT-01…RT-02,
  S-01…S-08, T-01…T-03, IR-01…IR-04).
* UNPROVEN на момент спецификации: W-06, W-07 (до R8-B), W-08
  (недокументированное — не опора), **W-11 (U9 namespace durability)**,
  остальное — DESIGN/до этапа.
* OPEN OWNER DECISIONS, от которых зависят отдельные пункты (не ядро
  протокола): OD-NEW-1…OD-NEW-5 (док.8 §3; A-06/RC-01 — компенсации
  OD-NEW-2; RC-02/IR-* — runbook'и; W-01 — OD-NEW-4 примитив).
* Ни одно требование не имеет статуса «доказано» без источника
  (код/ратификация/будущий этап).
* Матрица закрывает обязательные категории ТЗ и Correction A:
  crash matrix, ACK, metadata, segment integrity, restore, replay,
  RESET, Fill, Windows durability (включая retry/deadline и классы
  свидетельств), initialization, recovery, retention, safety
  boundaries, временные/частичные файлы, incident records.
