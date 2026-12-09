# SAMSUNG V4 CORE — H7.6 — IMPLEMENTATION SPECIFICATION
# H7_6_ACCEPTANCE_AND_TEST_MATRIX.md — МАТРИЦА ПРИЁМКИ И ТЕСТОВ
# (ТРЕБОВАНИЕ → ТЕСТ → ОЖИДАНИЕ → НЕГАТИВ → ЭТАП → СТАТУС
# ДОКАЗАТЕЛЬСТВА)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Implementation Specification (документ 7 из 8 + манифест)
**Базовый commit:** `10807484873f6663d3812238e99a6a963febfac3`
**Дата:** 2026-12-09. **Статус:** ПРОЕКТ СПЕЦИФИКАЦИИ — READY FOR
OWNER REVIEW.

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
| A-06 | Неразличимость утраты последнего ack (хвост → BLOCKED) | L-9/B-1 | R5/R8-A | N-09: артефакты без ack → H76-B-31N | авто-отбрасывание хвоста — ЗАПРЕЩЕНО (тест-негатив) | R5 | DESIGN |
| A-07 | Полная классификация N-01…N-17 | док.2 §8 | R5 (+R8-A по всем точкам kill) | каждый сценарий → РОВНО предсказанный исход | любой нематричный исход → stop R8 | R5/R8 | DESIGN |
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
| W-01 | write→fsync(FlushFileBuffers)→write-through-rename | док.3 §3 | T-W1 | артефакт создан; write-once соблюдён | os.replace без WRITE_THROUGH как маркер — запрещён | R2 | DESIGN (REF-1) |
| W-02 | Отказ fsync/rename → fail-closed без target | док.3 §3 | T-W2/T-W3 | исключение; target отсутствует/классифицирован | «тихий» повтор без классификации — запрещён | R2 | DESIGN |
| W-03 | Нет ctypes/WinAPI → полный отказ примитива | док.3 §3.3 | T-W5 | PersistenceError; никакого os.replace-fallback | fallback — запрещён | R2 | DESIGN |
| W-04 | NTFS-проверка при init | док.3 §4 | T-W6 | не-NTFS → отказ init | FAT32-том принят — запрещено | R2/R3 | DESIGN |
| W-05 | process-kill матрица по фазам | док.3 §7 R8-A | R8-A | каждый kill → матричный исход | нематричный исход → stop | R8 | DESIGN |
| W-06 | Real power-loss на целевой конфигурации | BL-5/L-16 | R8-B | все исходы согласованы; ни одной тихой порчи | без R8-B — durability-заявления запрещены | R8 | **UNPROVEN (до R8-B)** |
| W-07 | Hardware write-through honesty | док.3 §5 U1 | R8-B | обнаружение → BLOCKED, не порча | заявлять гарантию — запрещено | R8 | **UNPROVEN** |
| W-08 | dir-handle flush НЕ обязателен для корректности | док.3 §5 U3 | T-W7-контекст | протокол работает без него | опора на недокументированное — запрещена | R2 | UNPROVEN-опционально |

## 6. ИНИЦИАЛИЗАЦИЯ, RECOVERY, RETENTION, ГРАНИЦЫ

| ID | Требование | Источник | Тест | Ожидание | Негатив | R | Статус |
|---|---|---|---|---|---|---|---|
| I-01 | init_storage только явный INITIALIZE_NEW; отказ при артефактах | C-9/OD-H76-11 | R3 | StorageInitRefusedError | авто/повторный init — запрещены | R3 | DESIGN (RATIFIED) |
| I-02 | Пустой каталог ≠ доказательство новизны | C-9/L-11 | R3 | RECOVER_EXISTING+пусто → H76-B-34N | «новое по пустоте» — запрещено | R3 | DESIGN (RATIFIED) |
| I-03 | Mode N: никаких witness-каталогов/witness-000000 | C-9 | R3/R5 | witness-артефакт → H76-B-28N | создание заглушек — запрещено | R3 | DESIGN (RATIFIED) |
| RC-01 | 10 состояний; BLOCKED→COMPLETE только явным path | B-3 | R5 | переход-тест | программный обход — запрещён | R5 | DESIGN (RATIFIED) |
| RC-02 | Runbook'и RB-1…RB-7 воспроизводимы | ND-3 | R9 | прогон каждого runbook | отсутствие runbook — условие не-приёмки R9 | R9 | DESIGN (ND-3 RATIFIED-defer) |
| RC-03 | Incident record при усечении/восстановлении | C-8 | R9 | записи incidents/ соответствуют форме | усечение без инцидента — запрещено | R9 | DESIGN |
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

## 7. СВОДКА

* Всего требований: 45 (A-01…A-08, M-01…M-06, R-01…R-06, F-01…F-03,
  W-01…W-08, I-01…I-03, RC-01…RC-03, RT-01…RT-02, S-01…S-08).
* UNPROVEN на момент спецификации: W-06, W-07 (до R8-B), W-08
  (недокументированное — не опора), остальное — DESIGN/до этапа.
* Ни одно требование не имеет статуса «доказано» без источника
  (код/ратификация/будущий этап).
* Матрица закрывает обязательные категории ТЗ: crash matrix, ACK,
  metadata, segment integrity, restore, replay, RESET, Fill, Windows
  durability, initialization, recovery, retention, safety boundaries.
