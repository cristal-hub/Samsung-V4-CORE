# SAMSUNG V4 CORE — H7.6 — STAGE 0 — CORRECTION C
# ARCHITECTURE_AUDIT_REPORT.md — ОТЧЁТ ПО ИСПРАВЛЕНИЮ АРХИТЕКТУРЫ +
# CORRECTION A — CHANGELOG + CORRECTION B — CHANGELOG +
# CORRECTION C — CHANGELOG
# (READY FOR H7.6 CORRECTION C AUDIT)

**Проект:** SAMSUNG V4 CORE
**Стадия:** H7.6 Stage 0 — Architecture Research / Design Specification —
**CORRECTION C**
**Базовый commit:** `984995f4910ca7bd3fd9ba56a0a55d7556724fc2` (main;
поставка Correction B — `94ebe54a01ac925615109bf63cc147c4d0484bce`;
поставка Correction A — `0d29299fd57bbbe8eeb6bfd1f3908dadf1aebe46`;
исходная поставка Stage 0 — `709343c83c2d15b8b32f6d68782ddbf61826cffb`).
Настоящая поставка — DOCUMENTATION ONLY: production-код, существующие
тесты, защищённые пакеты и корневой манифест НЕ изменяются; история
поставок Correction A/B сохранена (git-история; ZIP-поставки).
**Режим:** READ ONLY DATA / RESEARCH ONLY / VIRTUAL EXECUTION ONLY /
NO LIVE ORDERS / NO REAL MONEY / NO BROKER EXECUTION /
NO AUTOMATIC EXECUTION ACTIVATION.
**Дата:** 2026-12-08.
**Итоговый статус стадии:** **READY FOR H7.6 CORRECTION C AUDIT**
(см. §15).

---

## 0. CORRECTION A — CHANGELOG (история сохранена — не удаляется)

Все исправления Correction A — в ДОКУМЕНТАЦИИ Stage 0 (защищённые
компоненты, существующие тесты, root-манифест НЕ изменены). Общая
концепция H7.6 сохранена; протокол приведён в соответствие с
фактическими контрактами и порядком операций Samsung V4.

### CA-1 — Фазовый flush-цикл вместо «EJ → PJ → AJ» (Correction A ТЗ §3)

* **Было (Stage 0):** H76-DV-1 — порядок сброса EJ → PJ → AJ → metadata;
  инвариант «долговременный PJ-переход подразумевает долговременный
  EJ-якорь»; crash-матрица §2.2 выводила безопасность из этого порядка.
* **Факт реализации:** порядок операций Fill РОВНО обратный для пары
  (PJ transition, EJ fill_applied): `vpm.apply()` → PJ-переход, затем
  `engine.confirm_fill_applied()` → EJ fill_applied
  [ФАКТ composition.py:597-632; engine.py:2181-2187]. Порядок Stage 0
  порождал бы (при подтверждении частичного цикла) неразрешимое
  состояние «EJ fill_applied без PJ-перехода» — нарушение EXG-3,
  восстановление позиции «как применённой» запрещено, PJ-запись
  выдумывать запрещено.
* **Стало (Correction A):** H76-DV-1 rev. A — фазовый цикл EJ_PREFIX →
  PJ → EJ_SUFFIX (fill_applied) → AJ → metadata-ack. **Ревизировано
  Correction B (CB-1): фильтрация PREFIX/SUFFIX нарушала исходный
  порядок EJ — заменена единым сегментом EJ; актуальная ревизия —
  H76-DV-1 rev. C.**
* EXG-3 сохранён как обязательный ориентир, НЕ заменён односторонней
  проверкой (Correction C исходной серии Stage 0).

### CA-2 — RESET_CLEARING отделён от FILL-класса (Correction B ТЗ §4
исходной серии Stage 0)

* **Было (Stage 0):** гейт H76-C-5 требовал EJ `fill_created`-якорь для
  КАЖДОГО state-changing PJ-перехода, включая RESET_CLEARING —
  гарантированный ложный отказ: RESET_CLEARING несёт СИНТЕТИЧЕСКИЙ
  decision_sha256 `reset_clearing_decision_key(rid, stream_epoch_after)`
  [ФАКТ canonical.py:113-123] и никогда не имеет fill_created.
* **Стало:** классификация трёх классов (H76-C-5a FILL / H76-C-5b RESET /
  H76-C-5c диагностический); синтетический ключ НЕ связывается с
  fill_created/fill_applied; RESET recovery matrix (7 сценариев R1-R7) —
  RECOVERY_PROTOCOL §9. Действует без изменений; Correction B/C
  подтверждают.

### CA-3 — Двусторонняя сверка EJ↔PJ (Correction C ТЗ §5 исходной
серии Stage 0)

* **Стало:** обязательные таблицы обеих направленностей
  (RECOVERY_PROTOCOL §8.1/8.2); недоказуемое соответствие →
  RECOVERY_BLOCKED (H76-B-21). EXG-3 — в полной двусторонней семантике.
  Действует без изменений; Correction B/C сохраняют.
* **Примечание о нумерации (Correction C 2026-12-08):** маркеры
  «Correction C ТЗ §5» в исторических разделах относятся к ИСХОДНОЙ
  серии коррекций Stage 0 (двусторонняя сверка EJ↔PJ); настоящая
  поставка — CORRECTION C (ACK COMMIT ORDER, WITNESS PROTOCOL &
  EMPTY-STORE BOOTSTRAP) — отдельное последующее событие истории
  поставок. Исторические маркеры сохранены дословно.

### CA-4 — Metadata-ack как точка durable-подтверждения (Correction D
ТЗ §6)

* **Стало (Correction A):** H76-DV-9 — metadata-ack = точка
  durable-подтверждения; закрытая таблица D-1…D-8; fallback при
  отсутствующем файле metadata. **Ревизировано Correction B (CB-2):
  D-1 недоказуемо смешивала «краш до ack» и «удаление подтверждённого
  ack» — точка подтверждения перенесена в ACK-журнал, fallback
  разрешён ТОЛЬКО при доказательстве never-acked. Ревизировано
  Correction C (CC-1): порядок witness/ack изменён.**

### CA-5 — Полная ревизия crash-матрицы (Correction E ТЗ §7)

* **Стало:** 19 обязательных сценариев × 7 полей. Действует;
  Correction B дополняет обязательной серией A1-A10 (ТЗ §2.4);
  Correction C — серией W1-W9 (ТЗ §6).

### CA-6 — Сопутствующие согласующие правки (без смены концепции)

* STORAGE_DESIGN/SNAPSHOT/SCHEMA_VERSIONING/FAILURE/STATE_MACHINE/
  SECURITY/OPEN_DECISIONS/ROADMAP — ревизии Correction A; в части,
  не противоречащей Correction B/C, сохранены; в противоречащей —
  ревизированы (см. §0.1/§0.2).

## 0.1 CORRECTION B — CHANGELOG (ПЕРЕЧЕНЬ ИСПРАВЛЕННЫХ РЕШЕНИЙ; история
сохранена — не удаляется)

Исправлены два архитектурных блокера, выявленных независимым аудитом
Correction A (ТЗ Correction B §0). Все исправления — ТОЛЬКО в
документации каталога H7.6; защищённые компоненты, существующие тесты,
root-манифест НЕ изменены (§14).

### CB-1 — БЛОКЕР A: единый сегмент EJ — исходный порядок записей без
перестановок (ТЗ Correction B §2)

* **Было (Correction A, H76-DV-1 rev. A):** EJ разбивался по ТИПУ
  записи на фазы `EJ_PREFIX` (все kinds кроме fill_applied) и
  `EJ_SUFFIX` (fill_applied); порядок цикла EJ_PREFIX → PJ →
  EJ_SUFFIX; логический порядок EJ восстанавливался конкатенацией
  prefix→suffix ВНУТРИ каждого цикла.
* **Дефект:** при нескольких Fill (или RESET-записях) в одном цикле
  конкатенация ДАЁТ ПЕРЕСТАНОВКУ: для исходной последовательности
  {1: order_created, 2: fill_created, 3: fill_applied, 4: order_created,
  5: fill_created, 6: fill_applied, 7: reset_cancelled} схема
  восстанавливает 1,2,4,5,7,3,6 — прямо запрещено ТЗ Correction B
  §2.2. Реальность сценария: несколько Fill на batch/окно —
  подтверждённые режимы драйвера batch_post_pass/interleaved
  [ФАКТ composition.py:373-432] и тесты virtual_execution/tests
  (mode="interleaved"); fill_applied закономерно чередуется с прочими
  kinds, поэтому single-cut/type-filter схемы неустранимо ломают
  порядок.
* **Стало (H76-DV-1 rev. B, действует в rev. C):** ЕДИНЫЙ сегмент EJ
  на flush-цикл — ВСЕ новые записи EJ в РОВНО исходном порядке
  `record_index` (порядок самого журнала [ФАКТ journal.py:110-112]);
  классификация PREFIX/SUFFIX УДАЛЕНА; `flush_phase` ∈ {EJ, PJ, AJ}.
  Причинный порядок PJ → EJ для каждого Fill обеспечивается: (i)
  порядком ФАЗ — PJ-сегмент durable РАНЬШЕ EJ-сегмента (буквальное
  выполнение ТЗ §2.3 п.3; A4 «EJ durable, PJ не durable» структурно
  недостижимо); (ii) verify-гейтом ПЕРЕД подтверждением (ack не
  пишется, пока пара не проверена поверх записанных файлов); (iii)
  совместной подтверждённой границей (один ack на цикл — EJ/PJ/AJ
  РОВНО вместе). Обязательный пример ТЗ §2.2 разобран: один цикл →
  сегмент [1..7]; два цикла → [1..3]+[4..7]; восстановление РОВНО
  1,2,3,4,5,6,7 — перестановочные формы структурно недостижимы (гейт
  H76-C-4). Документы: STORAGE_DESIGN §3.2-3.4; JOURNAL_OWNERSHIP
  §2.1; CRASH_CONSISTENCY_MATRIX §0/§3/§5; RECOVERY_PROTOCOL §4-5;
  STATE_MACHINE §2.3/2.4/§4; SCHEMA_VERSIONING §1.

### CB-2 — БЛОКЕР B: provable metadata acknowledgement (ТЗ Correction B
§3)

* **Было (Correction A/D, правило D-1):** «сегменты поколения G есть,
  metadata G отсутствует, предыдущая целая → fallback ДОПУСТИМ (окно
  „краш до ack")». Два разных события давали одинаковое состояние
  хранилища: (A) процесс упал ДО записи metadata G; (B) metadata G
  была подтверждена, затем удалена. D-1 трактовала ОБОИХ как (A) —
  молчаливый откат подтверждённой границы в случае (B).
* **Доказательство недоказуемости локального fallback (теорема
  локальной неразличимости — STORAGE_DESIGN §3.6.1):** если
  подтверждение — последняя запись цикла в единственном месте
  хранения, состояние «после записи ack» минус ack неотличимо от
  состояния «до записи». НИКАКАЯ чисто локальная схема (metadata-
  цепочка, commit-маркеры без внешнего следа, ack-файл без witness)
  не может доказать, что ПОСЛЕДНЕЕ подтверждение никогда не
  существовало. Признаётся ЯВНО (ТЗ §3.2).
* **Стало (H76-DV-9 rev. B + H76-DV-10/11/12; действует в rev. C с
  изменённым порядком witness/ack):**
  1. **ACK-журнал** — независимая append-only цепочка write-once
     записей ack-<G>.json (новый класс артефактов, `acks/`);
     точка durable-подтверждения — ack-запись, НЕ metadata (metadata —
     манифест, фаза 4).
  2. **Verify-then-commit (H76-DV-12)** — двухфазное подтверждение:
     VERIFY (штампы, digest'ы, continuity, EXG-3 в обе стороны,
     RESET-согласованность поверх ЗАПИСАННЫХ ФАЙЛОВ) → COMMIT
     (атомарная запись ack). Требование ТЗ §2.3 п.4 закрыто
     буквально: ack НЕ может подтвердить fill_applied с недurable/
     непроверенным PJ-переходом.
  3. **Строгое правило fallback (H76-DV-10)**: отсутствие ack
     НИКОГДА не является доказательством never-acked; fallback на
     G−1 — ТОЛЬКО при доказательстве; иначе RECOVERY_BLOCKED (новый
     код H76-B-31).
  4. **Witness (H76-DV-11, режим F, OD-H76-9)** — write-once запись
     witness-<G>.json в каталоге ВНЕ корня хранилища; в ревизии B
     witness был последней фазой ПОСЛЕ ack. **Ревизировано Correction C
     (CC-1): порядок изменён — witness-предшественник ДО ack.**
  5. **Закрытая таблица D-B (B1-B11)** заменяет D-1…D-8 — все ячейки
     определены, «?» запрещены. **Ревизировано Correction C: заменена
     закрытой таблицей D-C (DC-1…DC-16, Case-семантика A–F).**
  6. **Новые коды** H76-B-31 ACK_STATE_UNPROVABLE, H76-B-32
     ACK_CONFIRMATION_LOST, H76-B-33 ACK_CHAIN_INVALID.
  Документы: STORAGE_DESIGN §3.5-3.6; JOURNAL_OWNERSHIP §5.2-5.4, §6;
  CRASH_CONSISTENCY_MATRIX §1/§5 (A1-A10); RECOVERY_PROTOCOL §2/§4;
  STATE_MACHINE §2.2/§4; SCHEMA_VERSIONING §1; SECURITY §4;
  OPEN_DECISIONS OD-H76-6/9/10; ROADMAP R4.

### CB-3 — Согласующие ревизии (без смены концепции)

* CRASH_CONSISTENCY_MATRIX: сценарии 4/5/9/10/17 ревизированы;
  классификация форм хвоста; серия A1-A10; A4 — структурная
  недостижимость; A7 — разбор примера ТЗ §2.2. **Часть форм ревизии B
  (tail-формы, B8/B9/B11) ревизирована Correction C — см. §0.2.**
* RECOVERY_PROTOCOL: STORAGE_DISCOVERY — верификация ACK-цепочки
  (H76-C-13), witness (H76-C-14), закрытая таблица; INTEGRITY —
  сквозной исходный порядок EJ; механизм-примечания таблиц 8.1/8.2 и
  RESET-матрицы переведены на «единый CP-снимок + ack цикла целиком»;
  запрещено реконструировать AJ из EJ. **Ревизировано Correction C
  (discovery: witness-цепочка, Case-семантика, гейт инициализации).**
* JOURNAL_OWNERSHIP: §2.1 — удалена фазовая классификация EJ; §2.3 —
  нереконструируемость AJ; §5 — форматы манифеста/ack/witness; §6 —
  закрытая таблица D-B; §8 CP + witness-секвенция. **Ревизировано
  Correction C (§5.3-5.5, §6 D-C).**
* STATE_MACHINE: гейты C-13/C-14; discovery/integrity ревизии; C-12 —
  сквозной исходный порядок EJ. **Ревизировано Correction C
  (H76-C-15, intent владельца).**
* SCHEMA_VERSIONING: пять версий форматов; flush_phase {EJ, PJ, AJ};
  несовместимость моделей rev. A и rev. B; правила миграции.
  **Ревизировано Correction C (rev. C, несовместимость с rev. B).**
* FAILURE_MATRIX: +3 кода (B-31/32/33); класс 12; §3.1 ревизия
  fallback; B-16 уточнена связкой с ack. **Ревизировано Correction C
  (+B-34/35, класс 13).**
* SECURITY: теорема локальной неразличимости в модели угроз; witness-
  угрозы; инвариант provable acknowledgement; границы режима F.
  **Ревизировано Correction C.**
* SNAPSHOT: привязка к границе confirmed_boundary ack-записи; снимок
  не является доказательством подтверждений. **Уточнён Correction C.**
* OPEN_DECISIONS: OD-H76-6 ревизирован; OD-H76-7 SUPERSEDED; новые
  OD-H76-9/10; риски R-H76-13…R-H76-16; расхождения D-11/D-12.
  **Ревизировано Correction C (OD-H76-11, R-H76-17…19, D-13).**
* ROADMAP: девять этапов R1-R9; каждый этап: scope/файлы/запреты/
  acceptance/negative/fail-closed. **Ревизировано Correction C.**

## 0.2 CORRECTION C — CHANGELOG (ПЕРЕЧЕНЬ ИСПРАВЛЕННЫХ РЕШЕНИЙ;
настоящая поставка)

Исправлены два архитектурных блокера, выявленных независимым аудитом
Correction B (ТЗ Correction C §2/§5). Все исправления — ТОЛЬКО в
документации каталога H7.6; защищённые компоненты, существующие тесты,
root-манифест НЕ изменены (§14).

### CC-1 — БЛОКЕР C-1: опасное окно ACK → WITNESS — порядок
WITNESS_PREPARE → ACK_COMMIT (ТЗ Correction C §2-§4)

* **Было (Correction B):** порядок хвостовых фаз flush-цикла —
  METADATA → ACK → WITNESS: ACK (фаза 5) объявлялся точкой
  durable-подтверждения, а независимая witness-запись появлялась
  ТОЛЬКО ПОСЛЕ него (фаза 6, последняя).
* **Дефект (сценарий ТЗ Correction C §2):** (1) ACK G успешно записан
  и стал durable; (2) процесс аварийно завершился до записи WITNESS G;
  (3) ACK G впоследствии отсутствует; (4) witness показывает только
  G−1; (5) таблица D-B ревизии B классифицирует G как «никогда не
  подтверждённое» поколение и разрешает молчаливый fallback — хотя
  ACK G мог существовать и подтвердить цикл. Утрата подтверждения
  маскировалась fallback'ом — НЕБЕЗОПАСНО.
* **Стало (H76-DV-1/9/10/11/12 rev. C):**
  1. **Порядок фаз изменён на PJ → EJ → AJ → METADATA →
     WITNESS_PREPARE → ACK_COMMIT** (ТЗ Correction C §2:
     рекомендованная последовательность): независимая
     запись-предшественник находится во ВТОРОМ месте хранения ДО
     окончательного ACK commit.
  2. **Формат WITNESS_PREPARE (ТЗ §3)** — witness-<G>.json вне корня
     хранилища: `flush_generation`; `metadata_content_sha256`;
     `confirmed_boundary`; `prev_witness_sha256`; `content_sha256`.
     Write-once; атомарная запись; fsync файла и каталога; непрерывная
     проверяемая цепочка (от инициализационной записи witness-000000);
     НЕ считается подтверждением цикла.
  3. **Формат ACK_COMMIT (ТЗ §3)** — ack-<G>.json: `flush_generation`;
     `metadata_content_sha256`; **`witness_content_sha256`**;
     `confirmed_boundary`; `prev_ack_sha256`; `content_sha256`.
     Записывается ТОЛЬКО после успешной проверки сегментов, metadata
     И WITNESS_PREPARE (двухстадийный verify-гейт H76-DV-12 rev. C);
     единственная точка durable-подтверждения; после успешной записи
     поколение G подтверждено; следующий flush-цикл не начинается до
     завершения ACK_COMMIT предыдущего поколения.
  4. **Ацикличность хеш-связок (ТЗ §3: «не создавать взаимную
     циклическую зависимость между witness_content_sha256 и
     ack_content_sha256»)** — доказана построением (§4.7): witness G
     зависит только от metadata G и witness G−1; ack G — от metadata G,
     witness G и ack G−1; направление сегменты → metadata → witness →
     ack; witness НЕ содержит ack_content_sha256 (metadata пишется в
     фазе 4 раньше witness/ack и НЕ содержит ссылок на них).
  5. **Case-семантика восстановления (ТЗ §4)** — обязательные случаи
     A–F (закрытая таблица D-C DC-1…DC-16, JOURNAL_OWNERSHIP §6):
     Case A (сегменты+metadata, witness G отсутствует, ack G
     отсутствует, цепочка цела до G−1) → ACK G не мог быть записан →
     fallback допустим; Case B (witness G есть, ack G отсутствует) →
     сбой до ACK неотличим от потери ACK после записи → ТОЛЬКО
     RECOVERY_BLOCKED, автоматический fallback ЗАПРЕЩЁН; Case C (ack G
     есть, witness G отсутствует) → нарушение протокола/потеря
     доказательства → RECOVERY_BLOCKED; Case D (оба есть, хеши/цепочки
     корректны) → поколение подтверждено; Case E (ack G и witness G
     отсутствуют, есть артефакты G, цепочка цела) → fallback только
     при доказуемой непрерывности witness-цепочки; Case F (witness
     недоступен/повреждён/разрыв/ветвление) → при неподтверждённом
     хвосте RECOVERY_BLOCKED. Наличие/отсутствие файла само по себе НЕ
     трактуется как доказательство — только из нового порядка записи и
     независимой цепочки.
  6. **Новая серия crash-сценариев W1–W9 (ТЗ §6)** — окна
     WITNESS_PREPARE/ACK_COMMIT, утрата ACK после commit, потеря
     WITNESS_PREPARE при живом ACK, повреждение witness-цепочки,
     потеря witness-каталога, пустой корень после существовавшего
     хранилища, пустой корень + пустой witness-каталог, повторная
     инициализация; каждый сценарий: состояние артефактов; доказуемо;
     недоказуемо; recovery status; код ошибки; владельческое
     вмешательство (CRASH_CONSISTENCY_MATRIX §6). Никаких
     оптимистичных предположений о сохранности отсутствующих файлов.
  Документы: STORAGE_DESIGN §0/§3.3-3.4/§3.6; JOURNAL_OWNERSHIP
  §1/§3-4/§5.3-5.5/§6/§8; CRASH_CONSISTENCY_MATRIX §0/§1/§3-§6;
  RECOVERY_PROTOCOL §0/§1-2/§4/§8/§11-12; STATE_MACHINE §2/§4;
  SCHEMA_VERSIONING §1-3/§5-6; FAILURE §1-3; SECURITY §3-4/§8;
  OPEN_DECISIONS OD-H76-6/9/10; ROADMAP R1/R4/R6/R8/R9.

### CC-2 — БЛОКЕР C-2: пустое хранилище и потеря всей истории (ТЗ
Correction C §5)

* **Было (Correction B, B11):** полностью пустое хранилище (нет
  сегментов, metadata, ACK, witness) — легальный bootstrap →
  RECOVERED_EMPTY. Это не отличало: действительно первое создание
  хранилища; полное удаление ранее существовавшего хранилища; потерю
  всех локальных артефактов. В режиме N (без независимого witness)
  неоднозначность особенно опасна.
* **Стало (H76-DV-13 NEW; гейт H76-C-15; коды H76-B-34/H76-B-35;**
  STORAGE_DESIGN §3.8**):**
  1. пустое хранилище НЕ может автоматически считаться новым;
  2. определена отдельная явная владельческая процедура первичной
     инициализации (`init_storage` при intent INITIALIZE_NEW —
     единственный легальный путь к пустому хранилищу; отказ при любых
     артефактах на пути — запрет автоматической переинициализации);
  3. определено проверяемое свидетельство того, что хранилище
     создано: инициализационная witness-запись `witness-000000.json`
     (record_type INIT, flush_generation 0, prev_witness_sha256 =
     "GENESIS") во ВТОРОМ месте хранения (режим F) — якорь witness-
     цепочки; в режиме N свидетельство во втором месте невозможно —
     ограничение честно зафиксировано (различение «новое/стёртое» —
     ТОЛЬКО явная владельческая декларация);
  4. отсутствие артефактов при неизвестной истории ведёт к
     RECOVERY_BLOCKED (H76-B-34 EMPTY_STORE_HISTORY_UNPROVABLE), а не
     к автоматическому RECOVERED_EMPTY;
  5. пустой корень при присутствующей witness-цепочке → хранилище
     стёрто ПОСЛЕ инициализации/подготовок/подтверждений (доказано
     независимым следом) → RECOVERY_BLOCKED (H76-B-35
     STORE_WIPED_AFTER_INIT); witness-записи циклов при пустом корне —
     протоколное нарушение → H76-B-35;
  6. поведение при потере основного корня И witness-каталога: локально
     неотличимо от «никогда не существовало» → без явной владельческой
     декларации RECOVERY_BLOCKED (H76-B-34); восстановление из внешней
     резервной копии — владельческое действие вне скоупа H7.6;
  7. режимы N и F описаны раздельно (STORAGE_DESIGN §3.8 таблица;
     OD-H76-9/11): доказуемость fallback, пустое хранилище,
     witness-зависимость восстановления;
  8. автоматическая переинициализация существующего хранилища НЕ
     вводится: `init_storage` отказывает при любых артефактах;
     переинициализация после инцидента — ТОЛЬКО явная владельческая
     операция с полной архивацией и записью инцидента.
  Документы: STORAGE_DESIGN §3.7-3.8/§5/§6/§8; JOURNAL_OWNERSHIP
  §5.5/§6 (DC-15); CRASH_CONSISTENCY_MATRIX §0/§6 (W7-W9);
  RECOVERY_PROTOCOL §0/§2; STATE_MACHINE §1/§2.1-2.2/§4;
  FAILURE §1-4 (B-34/35, класс 13); SECURITY §3-4/§8;
  OPEN_DECISIONS OD-H76-11/§12/§13; ROADMAP R1(л)/R2/R6/R8/R9(11).

### CC-3 — Согласующие ревизии (без смены концепции)

* CRASH_CONSISTENCY_MATRIX: фазовый порядок и формы хвоста ревизии C
  ({…, WP} без ACK → Case B; форма «ack без witness» структурно
  недостижима); сценарии 4/5/9/10/17 ревизированы; серия W1-W9; A5/A6
  уточнены.
* RECOVERY_PROTOCOL: принципы 7-8 (ACK_COMMIT требует WITNESS_PREPARE;
  пустое хранилище не новое); STORAGE_DISCOVERY (intent, гейт
  H76-C-15, witness-цепочка от witness-000000, Case-классификация
  D-C); INTEGRITY (witness-цепочка); §8.0 (H76-C-13/14 rev. C);
  §11 (условия COMPLETE); §12 (запреты).
* JOURNAL_OWNERSHIP: форматы ack/witness rev. C; §5.5 (witness-000000);
  §6 (D-C DC-1…DC-16 + ревизия формулировок B1-B11 + примечание о
  нумерации коррекций); §8 (CP: следующий цикл после ACK_COMMIT);
  §9 (кеденс).
* RECOVERY_STATE_MACHINE: STARTUP (обязательный intent);
  STORAGE_DISCOVERY (гейт H76-C-15, D-C); bootstrap-ветка (только
  явная инициализация); BLOCKED (B-34/35 пути); гейты C-13/14 rev. C
  + C-15.
* FAILURE_AND_CORRUPTION_MATRIX: +2 кода B-34/35; B-32/B-33 расширены;
  класс 13; §3.1 (РЕВИЗИЯ C); §4 (владелец); §5.
* SCHEMA_VERSIONING: версия 1 rev. C; несовместимость rev. B/rev. C;
  сентинелы; witness-000000; правила миграции к rev. C.
* SECURITY: witness-предшественник в модели угроз (утрата ack после
  commit не маскируется); угроза молчаливой переинициализации/очистки;
  инварианты rev. C; ограничения режима N.
* SNAPSHOT: граница rev. C (ack со witness-связкой); снимок не
  инициализационное свидетельство.
* OPEN_DECISIONS: OD-H76-6/9/10 ревизированы; новый OD-H76-11;
  правила §12 (неопределённый результат WITNESS_PREPARE); риски
  R-H76-17…R-H76-19; расхождение D-13.
* ROADMAP: R1 (л) — OD-H76-11; R2 (witness-цепочка, init, ацикличность);
  R4 (rev. C полный); R6 (D-C, B-34/35, Case-тесты); R8 (W1-W9);
  R9 (сценарии 11/14 rev. C).
* Все 14 документов согласованы; устаревшие утверждения Correction B
  о порядке ACK → WITNESS и соответствующие старые D-B-правила
  пересмотрены во всех документах (история Correction A и B сохранена
  в CHANGELOG §0/§0.1, git-истории и ZIP-поставках — НЕ удалена;
  проверка §14).

## 1. ЧТО СДЕЛАНО В CORRECTION C

Исправлены два архитектурных блокера Correction B (CHANGELOG §0.2,
CC-1/CC-2/CC-3). Общая концепция H7.6 сохранена: сегментное write-once
хранилище, verbatim-записи, восстановление принятыми протоколами,
snapshot'ы как якоря, единый сегмент EJ в исходном порядке,
двусторонняя сверка EJ↔PJ, RESET-классификация. Production-код НЕ
писался; персистентность НЕ внедрялась; существующие компоненты НЕ
изменялись (подтверждение — §14). История Correction A и Correction B
сохранена полностью (§0; §0.1; git-история `709343c` → `0d29299f` →
`94ebe54` → `984995f`).

## 2. СПИСОК ИЗУЧЕННЫХ ИСТОЧНИКОВ (перепроверка на baseline `94ebe54`;
production-код идентичен во всех baseline'ах поставок H7.6)

| № | Объект | Изученные источники |
|---|---|---|
| 1 | H7.5 ExecutionJournal + identity | `virtual_execution/journal.py` (append 57-106; all_records 110-112; verify_continuity 182-193), `identity.py`, `dictionaries.py` |
| 2 | H7.3.1 Position Journal + VPM | `virtual_position/journal.py`, `manager.py` (apply 568+; on_reset 1108-1290; recover 1315+), `canonical.py` (reset_clearing_decision_key 113-123), `model.py`, `dictionaries.py` |
| 3 | H7.4 AuditLedger | `audit_ledger/ledger.py`, `audit_ledger/journal.py`, `reconcile.py` |
| 4 | Stage 3 Coordinator | `execution_audit_glue/coordinator.py` |
| 5 | H7.5 Recovery/EXG/E2/E4/K2a | `virtual_execution/composition.py` (_execute_apply 597-632; run 373-432), `engine.py` (fill_created 1875-1899; confirm_fill_applied 2065-2192; on_reset 2204-2331; recover 2865+) |
| 6 | Тесты (реальные сценарии) | `virtual_execution/tests/` — режимы batch_post_pass/interleaved |
| 7 | Документация интеграции | RECOVERY_AND_RESET_PROTOCOL H7.5, EXECUTION_RECORD_MAPPING, Stage 3 IMPLEMENTATION_SPECIFICATION |
| 8 | 14 документов Correction B | Полностью (базовая ревизия для Correction C) |
| 9 | H2 persistence primitives | `validators/persistence.py` (write_document_once, stamp_document, verify_document_stamp), `validators/canonical.py` |

## 3. СПИСОК ИЗМЕНЁННЫХ ДОКУМЕНТОВ

Каталог `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_6_PERSISTENCE/` —
обновлены ВСЕ 13 .md + манифест; список изменённых файлов и хешей — §14.
Исходные поставки сохранены: (а) в git-истории; (б) ZIP
`SAMSUNG_V4_H7_6_STAGE_0_ARCHITECTURE_DESIGN.zip` (Stage 0),
`SAMSUNG_V4_H7_6_STAGE_0_CORRECTION_A.zip` (Correction A),
`SAMSUNG_V4_H7_6_STAGE_0_CORRECTION_B.zip` (Correction B); (в) выводы,
не противоречащие исправлениям, сохранены в текстах (помечены
«сохранено»).

## 4. ДОКАЗАТЕЛЬСТВА ПО ФАКТАМ ИСХОДНИКОВ И ПО ПОСТРОЕНИЮ

### 4.1 Доказательство порядка PJ → EJ при Fill (ТЗ Correction B §2.1 —
сохранено)

Цепочка доказательства по исходникам baseline `94ebe54`:

1. `virtual_execution/composition.py:597-632` — метод `_execute_apply()`:
   строка 607 `transition = self._vpm.apply(...)` — **запись
   PJ-перехода**; строка 624 `applied_record =
   engine.confirm_fill_applied(fill_outcome.fill_sha256, transition)` —
   **запись EJ fill_applied**; между ними — только чтение watermark'ов.
2. `virtual_execution/engine.py:1875-1899` — `fill_created` аппендится
   движком ДО apply (Шаг 1 протокола двух журналов, ED-10).
3. `virtual_execution/engine.py:2065-2192` — `confirm_fill_applied`:
   верификация якорей перехода, проверка
   `transition.transition_kind ∈ {VP_OPENED, VP_CLOSED}` (строки
   2160-2167), append `fill_applied` с 10-полевым
   `transition_binding` (строки 2181-2187).
4. `virtual_position/manager.py:568+` — `apply()` строит
   `PositionTransition` и аппендит его в PJ.
5. `virtual_execution/journal.py:110-112, 182-193` — EJ упорядочен
   РОВНО по `record_index` — исходный порядок журнала определён его
   собственным контрактом.

**Вывод:** фактический порядок PJ transition → EJ fill_applied
подтверждён; он Correction C НЕ меняется; порядок записей EJ =
`record_index`-порядок — фундамент единого сегмента (CB-1, сохранён).

### 4.2 Реальность сценария «несколько Fill подряд» (A7; сохранено)

Ратифицированные режимы драйвера `batch_post_pass`/`interleaved`
[ФАКТ composition.py:373-381]; `_window_phase` обрабатывает
ПОСЛЕДОВАТЕЛЬНОСТЬ FillOutcome внутри одного окна (строки 574-595);
тесты `virtual_execution/tests/` прогоняют mode="interleaved".
Следствие: последовательность ТЗ §2.2 — ШТАТНАЯ форма одного
CP-снимка; единый сегмент EJ (CB-1) сохранён в rev. C.

### 4.3 Доказательство неразличимости (Blocker B; ТЗ Correction B §3.1 —
сохранено и дополнено)

Формальная постановка: хранилище S; цикл G завершается записью
подтверждения a_G. Если a_G — последняя запись цикла в ЕДИНСТВЕННОМ
месте, состояние S_after \ {a_G} == S_before — сценарии «краш до
записи a_G» и «a_G записан и удалён» неразличимы (доказано
построением). Следствия:
1. metadata-цепочка Correction A (D-1) доказательств не даёт —
   исправлено CB-2;
2. **(Correction C)** в ревизии C последним артефактом цикла является
   ACK_COMMIT; witness-запись ПИШЕТСЯ ДО него и остаётся живой при
   утрате ack: наблюдаемое состояние «witness G жив, ack отсутствует»
   (Case B) НЕ трактуется как never-acked — fail-closed; состояние
   «witness G отсутствует, witness-цепочка цела до G−1» (Case A/E)
   доказывает never-acked ИЗ ПОРЯДКА ЗАПИСИ (§4.8);
3. внеузловой anchor — единственная ПОЛНАЯ форма негативного
   доказательства против согласованного злоумышленника — запрещён в
   v1 (нет сети), отнесён к OD-H76-9 (режим R) — признано ЯВНО.

### 4.4 Двусторонняя проверка EJ/PJ (ТЗ Correction B §2.5 — сохранено)

EXG-3 в полной семантике реализован гейтами H76-C-5a/5b/5c
(RECOVERY_PROTOCOL §8): таблицы §8.1/§8.2 закрывают оба направления;
недоказуемое → RECOVERY_BLOCKED. Verify-гейт H76-DV-12 rev. C
(VERIFY-1) применяет ОБЕ проверки поверх записанных файлов ДО
WITNESS_PREPARE и ACK_COMMIT.

### 4.5 RESET-семантика (ТЗ Correction B §4 — сохранено)

`manager.on_reset()` [ФАКТ manager.py:1108-1290]: PJ-последовательность
position_reset_observation → RESET_CLEARING при OPEN (синтетический
decision reset_clearing_decision_key [ФАКТ canonical.py:113-123]);
journal не очищается. Engine-последовательность ДО vpm.on_reset:
order_cancelled → reset_cancelled (подвешенная форма при unresolved
fills — engine.py:2294-2301). Семь сценариев отображены в RESET-матрицу
R1-R7 и 13-а…13-е. E2/E4 правила не меняются. Correction C НЕ меняет
RESET-семантику.

### 4.6 Metadata/manifest recovery (ТЗ Correction B §3 — ревизия C)

Закрытая таблица D-C (JOURNAL_OWNERSHIP §6) + FAILURE §3.1: fallback
только при доказательстве never-acked по Case-семантике (Case A/E);
Case B/C/F → BLOCKED; порядок по содержимому; системное время
запрещено; orphan'ы не удаляются автоматически; пустое хранилище —
явная владельческая инициализация (CC-2).

### 4.7 Доказательство ацикличности хеш-связок (ТЗ Correction C §3/§9 п.6)

**Утверждение:** между witness_content_sha256 и ack_content_sha256 НЕ
существует взаимной циклической зависимости; направление хеш-ссылок —
строгий ациклический порядок.

**Доказательство построением (по формату артефактов — JOURNAL_OWNERSHIP
§5.1/§5.3/§5.4/§5.5):**

1. Сегмент цикла G зависит от: записей журнала (identity-формы) и
   сегмента G−1 своего журнала (prev_segment_digest). НЕ зависит от
   metadata/witness/ack.
2. Metadata G зависит от: сегментов цикла (через ссылки манифеста) и
   metadata G−1 (prev_metadata_sha256). Поле `content_sha256` metadata G
   вычисляется НАД документом, НЕ содержащим witness/ack-ссылок —
   metadata пишется в фазе 4, РАНЬШЕ witness (фаза 5) и ack (фаза 6),
   и формат (§5.1) НЕ содержит полей witness_content_sha256 /
   ack_content_sha256.
3. Witness-запись G (WITNESS_PREPARE) зависит от: metadata G
   (metadata_content_sha256) и witness G−1 (prev_witness_sha256;
   для первого цикла — witness-000000, который зависит только от
   сентинелов). Формат (§5.4) НЕ содержит поля ack_content_sha256 —
   witness-запись создаётся ДО ack и не может на него ссылаться.
4. Ack-запись G зависит от: metadata G (metadata_content_sha256),
   witness G (witness_content_sha256) и ack G−1 (prev_ack_sha256).
5. Граф зависимостей: сегменты → metadata → witness → ack; внутри
   каждого класса — линейная prev-цепочка. Рёбер witness → ack НЕ
   существует (п.3); рёбер metadata → witness/ack НЕ существует (п.2).
6. Цикл в графе потребовал бы ребра «назад» (witness → ack или
   metadata → witness/ack), которых в формате НЕ существует;
   следовательно, граф ацикличен. ∎

**Дополнительное следствие:** content_sha256 ack G фиксирует РОВНО ту
версию witness G (и metadata G), на которую указывает — tamper-evidence
по обеим связкам.

### 4.8 Доказательство Case-семантики восстановления (ТЗ Correction C
§4/§9 п.1-4)

Обозначения: WP(G) — факт «witness-запись G записана и цела»;
ACK(G) — факт «ack-запись G записана и цела»; C — верифицированная
непрерывная witness-цепочка (от witness-000000/"GENESIS").

**П1. «ACK невозможно считать подтверждением до записи
WITNESS_PREPARE» (ТЗ §9 п.1).** По протоколу (H76-DV-12 rev. C) ack G
пишется ТОЛЬКО после VERIFY-2, который проверяет witness G (штамп,
цепочку, связку metadata_content_sha256). Следовательно ACK(G) ⇒
WP(G) на момент записи ack. До записи WP(G) подтверждение невозможно
ПО ПОСТРОЕНИЮ: поток записи фаз 1-6 не содержит пути к ack в обход
фазы 5. Наличие WP(G) без ACK(G) — Case B — НЕ считается
подтверждением (witness — не точка подтверждения; D-C DC-2 →
H76-B-31). ∎

**П2. «Отсутствие WITNESS_PREPARE при целой предыдущей цепочке
означает, что ACK не мог быть записан» (ТЗ §9 п.4).** Из П1: ACK(G) ⇒
WP(G). Контрапозиция: ¬WP(G) ⇒ ¬ACK(G). Условие «witness-цепочка цела
и заканчивается G−1» устанавливает ¬WP(G): witness-записи write-once
(атомарный rename + fsync файла и каталога — краш не может уничтожить
записанный файл), witness-цепочка непрерывна до G−1, следовательно
witness G не был записан (если бы был записан — он был бы цел;
удаление ПОСЛЕДНЕЙ witness-записи возможно только внешним
вмешательством вне crash-модели — граница честно задокументирована,
STORAGE_DESIGN §3.6.2). Следовательно ACK G не мог быть записан —
доказуемый never-acked → fallback на G−1 разрешён (Case A/E, DC-1/
DC-5, H76-DV-10 rev. C). ∎

**П3. «Потеря ACK после его commit не маскируется fallback» (ТЗ §9
п.2).** Сценарий блокера C-1: ACK G записан и durable; witness G
записан РАНЬШЕ (фаза 5 предшествует фазе 6) и остаётся живым (второе
место хранения; краш не удаляет witness). Наблюдаемое состояние:
WP(G) ∧ ¬ACK(G) = Case B (DC-2) → RECOVERY_BLOCKED (H76-B-31).
Автоматический fallback ЗАПРЕЩЁН (ТЗ §4 Case B): система НИКОГДА не
классифицирует это состояние как «никогда не подтверждённое». Иными
словами, при rev. C сценарий «ACK durable → краш → ACK утрачен →
witness показывает G−1» НЕВОЗМОЖЕН как последовательность событий
( witness предшествует ack), а его вырожденная форма «ack утрачен»
наблюдается как Case B (witness жив) — fail-closed, без маскировки.
Молчаливый откат возможен только при СОГЛАСОВАННОМ удалении ack G (в
корне) И witness G (во втором месте) — вне границы защиты v1, честно
задокументировано (SECURITY §4; STORAGE_DESIGN §3.6.2). ∎

**П4. «Наличие WITNESS_PREPARE без ACK не считается подтверждением»
(ТЗ §9 п.3).** Определение подтверждённой границы (JOURNAL_OWNERSHIP
§6): подтверждение = ЦЕЛАЯ ack-запись (штамп, цепочка, связки
metadata+witness). Witness-запись явно объявлена НЕ-подтверждением
(ТЗ §3; H76-DV-11 rev. C; формат witness не содержит
семантики подтверждения). Witness G без ack G → Case B →
RECOVERY_BLOCKED — ни один путь протокола не производит
функциональных действий по witness-записи в отсутствие ack (fallback
требует ОТСУТСТВИЯ witness G, не наличия). ∎

### 4.9 Доказательства семантики пустого хранилища (ТЗ Correction C
§5/§9 п.5)

**П5. «Пустое хранилище не принимается автоматически за первое
создание» (ТЗ §9 п.5).** Локальная неразличимость для хранилища
целиком: состояние «после полного удаления всех артефактов» == состояние
«до инициализации» (обе локации пусты) — различить их средствами H7.6
НЕВОЗМОЖНО (теорема §4.3, применённая к хранилищу). Следовательно,
автоматический RECOVERED_EMPTY недоказуем как «первое создание».
Ревизия C: RECOVER_EXISTING + пустой корень + witness-цепочка →
H76-B-35 (стёрто — доказано независимым следом witness-000000 в
режиме F); RECOVER_EXISTING + всё пусто → H76-B-34 (история
неизвестна — fail-closed); RECOVERED_EMPTY — ТОЛЬКО через intent
INITIALIZE_NEW + явную владельческую инициализацию + владельческую
запись решения. В режиме N свидетельство во втором месте невозможно —
ограничение зафиксировано честно (ТЗ §5: «прямо зафиксировать это
ограничение и потребовать явную процедуру владельца»). ∎

**П6. «Все crash-сценарии имеют однозначный fail-closed исход либо
строго доказуемый fallback» (ТЗ §9 п.7).** Серия W1–W9
(CRASH_CONSISTENCY_MATRIX §6): каждый сценарий имеет РОВНО ОДИН
исход — либо RECOVERY_BLOCKED с кодом из закрытого словаря H76-B-*
(W2-W9), либо доказуемый fallback (W1 — Case A/E при верифицированной
witness-цепочке, режим F; режим N → H76-B-31). Серия A1–A10 и
сценарии 1–19 — каждый разрешён ратифицированным протоколом или
явным fail-closed (§5, §2). «?» в закрытых таблицах D-C запрещены;
оптимистичные предположения о сохранности отсутствующих файлов
отсутствуют (каждая строка опирается на артефакты, которые ЕСТЬ, и на
порядок записи, а не на гипотезы об утраченном). ∎

## 5. ВЫБРАННАЯ АРХИТЕКТУРА (сохранена + ревизия C)

Хранилище — вариант A (append-only сегментное write-once, канонический
JSON, content_sha256) + шестифазный цикл PJ → EJ → AJ → METADATA →
WITNESS_PREPARE → ACK_COMMIT (ревизия Correction C) +
двухстадийный verify-then-commit + инициализационная witness-запись
(режим F). Обоснование — STORAGE_DESIGN §2-§3 (SQLite отклонён; в т.ч.
необнаружимость отката подтверждённой транзакции средствами самого
SQLite и необнаружимость полного удаления).

## 6. ОТКЛОНЁННЫЕ АЛЬТЕРНАТИВЫ (сравнение — обязательное ТЗ)

| Альтернатива | Причина отклонения |
|---|---|
| SQLite, цельные снимки, pickle/protobuf, сетевые СУБД, приватная инжекция, подкласс-двойник, персистентный watermark, snapshot-as-source, авто-миграции | как в Stage 0/Correction A/B |
| (Correction A) порядок сброса EJ → PJ | порождал неразрешимое окно «EJ fill_applied без PJ-перехода» |
| (Correction A) metadata как необязательная бухгалтерия | fallback без границ скрывал потери |
| (Correction B) EJ_PREFIX/EJ_SUFFIX с record_index-merge реконструкцией | СХЕМА запрещена ТЗ Correction B §2.2 напрямую (type-фильтрация даёт перестановку) |
| (Correction B) единый сегмент EJ с порядком фаз EJ → PJ → AJ → ack | нарушает причинный порядок PJ → EJ |
| (Correction B) мелкозернистый per-fill интерливинг | отвергнут для v1: больше crash-точек, сложнее continuity-валидация |
| (Correction B) одиночный commit-маркер без цепочки | слабее ack-цепочки; поглощено ACK-журналом |
| **(Correction B, ОТКЛОНЕНА Correction C)** witness ПОСЛЕ ack (порядок METADATA → ACK → WITNESS) | опасное окно ACK → WITNESS: «ACK durable → краш до witness → ACK утрачен → witness показывает G−1» — прежняя классификация допускала небезопасный fallback (блокер C-1, ТЗ Correction C §2); заменена порядком WITNESS_PREPARE → ACK_COMMIT |
| **(Correction C, ОТКЛОНЕНА)** взаимная хеш-зависимость witness ↔ ack (witness содержит ack_content_sha256, ack содержит witness_content_sha256) | циклическая зависимость хешей — прямо запрещена ТЗ Correction C §3; запись witness ДО ack невозможна при ссылке на ещё не существующий ack; заменена однонаправленной связкой ack → witness |
| **(Correction C, ОТКЛОНЕНА)** witness как дополнительная точка подтверждения (семантика «witness G подтверждает цикл») | размыла бы единственность точки подтверждения; witness G без ack — Case B → RECOVERY_BLOCKED (ТЗ §4 Case B) |
| **(Correction B, ОТКЛОНЕНА Correction C)** автоматический bootstrap пустого хранилища (RECOVERED_EMPTY без владельческого подтверждения) | не отличает «первое создание» от «полного удаления» (блокер C-2, ТЗ Correction C §5); заменена явной владельческой инициализацией + witness-000000 + H76-B-34/35 |
| (Correction B) внешний удалённый anchor как единственный механизм | запрещён в v1 (нет сети); форма v1 — локальный witness (режим F) + честная фиксация границы |
| (Correction B) аппаратный монотонный счётчик (TPM/NVRAM) | вне stdlib/платформенного скоупа; будущее OD |
| (Correction B) системное время/mtime для различения «не было»/«удалено» | запрещено (подделываемо; H76-DV-7) |
| (Correction B) реконструкция отсутствующих RESET-записей из observation payload | fabrication истории запрещён |
| (Correction B) реконструкция AJ из EJ | нереконструируем; потеря AJ → BLOCKED |

## 7. НЕРЕШЁННЫЕ ВОПРОСЫ (OWNER DECISIONS)

1. OD-H76-1 restore API (изменение защищённых журналов — отдельная
   будущая задача);
2. OD-H76-2 re-registration слотов;
3. OD-H76-3 продолжение stream_epoch (варианты A/B/C);
4. OD-H76-4 кеденс flush;
5. OD-H76-5 retention (вкл. ack/witness рост);
6. OD-H76-6 ратификация ack-семантики rev. C (WITNESS_PREPARE →
   ACK_COMMIT, Case-таблица D-C, коды B-31…B-35);
7. OD-H76-7 — SUPERSEDED (фазовая классификация отменена CB-1);
8. OD-H76-8 storage-допущения (ОБА места хранения) + правила при
   неопределённом результате записи;
9. OD-H76-9 witness-режим: N (строгий; ограничение «новое/стёртое»
   зафиксировано) / F (witness-предшественник + witness-000000;
   рекомендация) / R (внеузловой — запрещён в v1, будущая задача);
10. OD-H76-10 владельческое усечение и администрирование инцидентов
    (вкл. обращение с witness-записью Case B — rev. C);
11. **OD-H76-11 первичная инициализация и сертификация пустого
    хранилища (NEW — Correction C).**

API безопасного восстановления — OD-H76-1; выбранный storage backend и
его реальные гарантии — OD-H76-8; механизм durable acknowledgement —
OD-H76-6; witness-режим — OD-H76-9; первичная инициализация —
OD-H76-11.

## 8. ОГРАНИЧЕНИЯ (СОХРАНЕНЫ ДОСЛОВНО)

1. Транзакционность ИСТОЧНИКОВ EJ↔PJ↔AJ НЕ создаётся и НЕ заявляется;
   CP-атомарность подтверждения — явный storage-механизм (ACK-журнал +
   witness-предшественник + двухстадийный verify-гейт
   H76-DV-9/10/11/12 rev. C); атомарность между EJ, PJ и AJ НЕ
   заявляется без реального механизма (ТЗ §1);
2. потеря неподтверждённого хвоста легальна (не выдумывается);
   отбрасывание — только при доказательстве never-acked (Case A/E);
3. glue-watermark, окно EXECUTION_WINDOW, `_order_context`, счётчики
   view-failures — процесс-локальны;
4. upstream-журналы не персистентятся в v1;
5. RESUME после рестарта — до OD-H76-3 верификационное восстановление
   без функционального продолжения;
6. **PI-2 global EJ↔PJ ordering — NOT COVERED** (дословно); гейты
   C-5a/5b/5c — якорная связность, НЕ межжурнальный порядок;
7. **H5 singleton-run equivalence — NOT PROVEN** (дословно);
8. recovery-v1 однописательный, однопроцессный;
9. exactly-once заявляется ТОЛЬКО в объёме, доказанном механизмами
   принятых слоёв;
10. **(Correction B/C)** H7.6 НЕ активирует EXECUTION; PI-2 остаётся
    NOT COVERED; H5 остаётся NOT PROVEN; system-clock ordering
    отсутствует; автоматическое удаление/исправление повреждённой
    истории отсутствует; witness-запись не является подтверждением;
    пустое хранилище не принимается автоматически за новое.

## 9. НЕРАЗРЕШИМЫЕ CRASH WINDOWS (ТЗ §11)

Окна, приводящие к RECOVERY_BLOCKED (данные исторические — не
восстанавливаются без владельческого разбора):

1. **Подтверждённый EJ fill_applied без identity-равного PJ-перехода**
   — по построению недостижимо; при наблюдении — дефект/подмена →
   BLOCKED (H76-B-21/22; A4);
2. **Подтверждённый PJ FILL-переход без EJ fill_created** —
   недостижимо по построению; наблюдение → BLOCKED;
3. **RESET_CLEARING без reset_cancelled / observation
   position_cleared=true без RESET_CLEARING / reset_cancelled без
   observation** (13-в/13-г, R2) — недостижимо по построению;
   наблюдение → BLOCKED; fabricate запрещён;
4. **Повреждение/удаление ПОДТВЕРЖДЁННОГО сегмента; повреждённый
   штамп metadata при целом ack; доказанная потеря подтверждённого
   ack/metadata/witness-записи (Case C — DC-3/DC-9/DC-10/DC-11);
   повреждённый/ветвящийся ack или witness (DC-12/DC-13); разрыв
   metadata-цепочки** — BLOCKED (H76-B-07/16/32/33);
5. **Неподтверждённый хвост БЕЗ доказательства never-acked** — вкл.
   **Case B (witness G без ack G: W2/W3)** — BLOCKED (H76-B-31);
   автоматический fallback ЗАПРЕЩЁН; путь разблокировки — ЯВНОЕ
   владельческое усечение (OD-H76-10);
6. **Пустое хранилище при неизвестной истории (W8 — H76-B-34);
   пустой корень при witness-цепочке (W7 — H76-B-35); потеря ОБОИХ
   мест хранения** — BLOCKED; выход — резервная копия или явная
   владельческая инициализация с записью решения (OD-H76-11);
7. **Case F (witness повреждён/разрыв/ветвление — W5/W6)** — BLOCKED
   (H76-B-33/31);
8. **Конфликт sequence** (сценарий 18) — BLOCKED;
9. **E6-состояния RecoverySession** — Outcome 3, rids блокируются
   (честный исход).

Все прочие окна (в памяти; фазы 1-4 до witness при Case A/E-
доказательстве; snapshot-орфаны; AJ-отставание; E2; E4; частичное
восстановление) — разрешимы ратифицированными протоколами
(CRASH_CONSISTENCY_MATRIX §1). **В rev. C окно «ACK записан, witness
не записан» СТРУКТУРНО НЕДОСТИЖИМО (фаза 5 предшествует фазе 6) —
прямое устранение неразрешимого окна ревизии B.**

## 10. ПОДТВЕРЖДЕНИЕ ОТСУТСТВИЯ PRODUCTION/TEST ИЗМЕНЕНИЙ

Метод: (1) режим поставки — DOCUMENTATION ONLY; созданы/изменены
ТОЛЬКО 14 файлов каталога документации H7.6; (2) production-код и
существующие тесты НЕ создавались и НЕ изменялись; (3) защищённые
пакеты H7.3.1/H7.4/H7.5/Stage 3 Glue НЕ изменялись; (4) корневой
SHA256_MANIFEST.txt НЕ изменялся (отдельный манифест поставки —
SHA256_MANIFEST.txt каталога); (5) identity/digest формулы НЕ
изменялись; (6) commit/push/PR НЕ выполнялись. Python production-файлы
НЕ созданы; тесты не изменены.

## 11. ПОДТВЕРЖДЕНИЕ ОТСУТСТВИЯ LIVE/REAL EXECUTION

Не выполнялись/не подключались брокерские API, LIVE-каналы, Telegram;
`execution_enabled` не включался; runtime entry points не создавались;
документация не содержит вызовов брокеров/торговых флагов; все
контракты — VIRTUAL EXECUTION ONLY; H7.6 не активирует EXECUTION
(ТЗ §1).

## 12. СООТВЕТСТВИЕ ТРЕБОВАНИЯМ ТЗ CORRECTION C

| Требование ТЗ Correction C | Документ/раздел |
|---|---|
| §1 режим (только документация; запреты) | §8, §10, §11, §14; все документы |
| §2 Блокер C-1 (порядок WITNESS_PREPARE → ACK_COMMIT) | §0.2 (CC-1); STORAGE_DESIGN §0/§3.3/§3.6; JOURNAL_OWNERSHIP §5.3-5.4/§6; §4.7-4.8 здесь |
| §3 протокол WITNESS_PREPARE (формат, write-once, fsync файла и каталога, вне корня, цепочка, не подтверждение; формат ACK; ацикличность; секвенция) | STORAGE_DESIGN §3.4/§3.6.2-3.6.3/§4; JOURNAL_OWNERSHIP §5.3-5.5; §4.7 здесь (ацикличность) |
| §4 семантика восстановления (Cases A–F; без трактовки файла как доказательства) | JOURNAL_OWNERSHIP §6 (D-C DC-1…DC-16); RECOVERY_PROTOCOL §0/§2; §4.8 здесь |
| §5 Блокер C-2 (пустое хранилище; явная инициализация; witness-000000; H76-B-34/35; режимы N/F; запрет переинициализации) | STORAGE_DESIGN §3.8; JOURNAL_OWNERSHIP §5.5/§6 DC-15; CRASH_CONSISTENCY_MATRIX W7-W9; RECOVERY_PROTOCOL §0/§2; STATE_MACHINE §1/§2.1-2.2; FAILURE §1-4; §4.9 здесь |
| §6 crash-матрица (9 новых сценариев × 6 полей) | CRASH_CONSISTENCY_MATRIX §6 (W1-W9); ROADMAP R8/R9 |
| §7 сохраняемые ограничения (12 позиций) | §8 здесь; все документы (дословно) |
| §8 согласование 14 документов + CORRECTION C — CHANGELOG + ревизия старых D-B правил без удаления истории | §0.2; §14 |
| §9 проверка согласованности (7 доказательств) | §4.7-4.9 (П1-П6); §15 |
| §10 поставка (ZIP без wrapper; отдельный манифест; READY/BLOCKED) | SHA256_MANIFEST.txt; §14; §15 |

## 13. CORRECTION C — ЧЕСТНО ЗАФИКСИРОВАННЫЕ ГРАНИЦЫ

1. **Межжурнальная транзакция НЕ вводится** — и НЕ требуется:
   точкой подтверждения является атомарный rename ОДНОГО ack-файла;
   verify-гейты проверяют ВСЕ сегменты, metadata и witness ДО COMMIT.
2. **Case B (witness G без ack G) перманентно BLOCKED до владельческого
   разбора** — это цена fail-closed семантики: каждый краш в окне
   WITNESS_PREPARE → ACK_COMMIT требует владельца (риск R-H76-17;
   кеденс flush сокращает окно). Компенсация: witness-запись остаётся
   write-once следом; владелец располагает расследованием, резервной
   копией или явным усечением (OD-H76-10); формализация возобновления
   ack-цепочки — открытое владельческое решение.
3. **Согласованное удаление ack И witness-записи последнего цикла в
   ОБОИХ местах хранения** и **потеря ОБОИХ мест целиком** — вне
   границы защиты v1; полная защита требует внеузлового anchor
   (запрещён в v1) — будущее владельческое решение OD-H76-9 (режим R).
   Признано ЯВНО, не скрыто. **(Correction C)** в режиме N различение
   «новое/стёртое» хранилище также вне возможности v1 (обе локации
   пусты — теорема §4.3); компенсация — владельческая декларация и
   H76-B-34 (ТЗ §5: ограничение зафиксировано честно).
4. **AJ нереконструируем из EJ** — точный протокол пересборки НЕ
   определяется; потеря подтверждённого AJ → RECOVERY_BLOCKED.
5. **Case A/E-доказательство опирается на честную границу crash-модели**:
   краш не удаляет записанный и fsync-завершённый witness-файл
   (атомарный rename + fsync файла и каталога); удаление witness-
   записи — внешнее вмешательство вне crash-модели; одиночное удаление
   witness G при живом ack обнаруживается (Case C), одиночное удаление
   ack при живом witness G обнаруживается (Case B); маскировка требует
   координации двух мест (граница честно задокументирована).

## 14. ФАКТИЧЕСКАЯ ПРОВЕРКА (РЕЗУЛЬТАТ КОМАНД)

1. Изменены РОВНО 14 файлов каталога
   `01_DOCUMENTATION/ARCHITECTURE_AND_RESEARCH/SAMSUNG_V4_STAGE_H7_6_PERSISTENCE/`
   (13 .md перезаписаны; SHA256_MANIFEST.txt пересчитан);
2. production-код: 0 изменённых файлов; существующие тесты: 0
   изменённых файлов; защищённые пакеты: 0; корневой манифест: 0;
3. grep по документам: отсутствие «XXX», «TODO», «待补充», «【»,
   маркеров незавершённости; отсутствие «?» в закрытых таблицах
   D-C/W-серии — чисто;
4. устаревшие утверждения ревизии B (порядок ACK → WITNESS как
   действующее правило; B9(i) «легальное окно ack→witness»; B11
   «легальный bootstrap») удалены из действующих правил и сохранены
   ТОЛЬКО в исторических разделах CHANGELOG (§0/§0.1) и в явных
   пометках «ОТМЕНЕНО/ОТКЛОНЕНА» — история не удалена;
5. ZIP: repository-relative paths, без wrapper-папки, без __pycache__,
   только 14 файлов документации H7.6.

Список изменённых файлов Correction C (14) и хеши — SHA256_MANIFEST.txt:
H7_6_ARCHITECTURE_OVERVIEW.md; STORAGE_DESIGN.md;
JOURNAL_OWNERSHIP_AND_DATA_MODEL.md; CRASH_CONSISTENCY_MATRIX.md;
RECOVERY_PROTOCOL.md; SNAPSHOT_AND_REPLAY_DESIGN.md;
SCHEMA_VERSIONING_AND_MIGRATION.md; FAILURE_AND_CORRUPTION_MATRIX.md;
RECOVERY_STATE_MACHINE.md; SECURITY_AND_SAFETY_BOUNDARIES.md;
OPEN_DECISIONS_AND_RISKS.md; IMPLEMENTATION_ROADMAP.md;
ARCHITECTURE_AUDIT_REPORT.md; SHA256_MANIFEST.txt.

## 15. ИТОГОВЫЙ СТАТУС (ТЗ §10)

Каждое из исправлений CC-1…CC-3 опирается на: (а) проверенные факты
исходников (§4.1-4.5 — сохранены из Correction B, ревизия C не меняет
факты реализации); (б) доказательства по построению (§4.7 —
ацикличность; §4.8 — Case-семантика П1-П4; §4.9 — П5-П6); (в) закрытые
таблицы без «?» (D-C DC-1…DC-16; серия W1-W9 с 6 обязательными полями
каждый). Обязательные доказательства ТЗ Correction C §9:
1. ACK невозможно считать подтверждением до записи WITNESS_PREPARE —
   П1 (§4.8);
2. потеря ACK после его commit не маскируется fallback — П3 (§4.8);
3. наличие WITNESS_PREPARE без ACK не считается подтверждением —
   П1/П4 (§4.8);
4. отсутствие WITNESS_PREPARE при целой предыдущей цепочке означает,
   что ACK не мог быть записан — П2 (§4.8);
5. пустое хранилище не принимается автоматически за первое создание —
   П5 (§4.9);
6. нет циклических хеш-ссылок — §4.7;
7. все crash-сценарии имеют однозначный fail-closed исход либо строго
   доказуемый fallback — П6 (§4.9), серия W1-W9, таблица D-C.
Исходный порядок EJ сохраняется без перестановок (инвариант
1,2,3,4,5,6,7 — CB-1 сохранён); exactly-once заявлен только в
доказанном объёме; PI-2 и H5-ограничения сохранены дословно (§8);
система НЕ принимает отсутствие подтверждения за доказательство того,
что подтверждения никогда не было (H76-DV-10 rev. C), НЕ трактует
witness-запись как подтверждение и НЕ принимает пустое хранилище за
новое (H76-DV-13); все 14 документов согласованы (перекрёстные ссылки,
единый словарь H76-DV-*/H76-C-*/H76-B-*/Case A–F/DC-*; новые коды
B-34/35 и ревизии B-31/32/33 проведены во всех упоминаниях; устаревшие
утверждения о порядке ACK → WITNESS ревизии B пересмотрены вне
исторических разделов).

Ограничения, несовместимости и открытые решения честно перечислены
(§7, §13; OPEN_DECISIONS OD-H76-6/9/10/11, риски R-H76-13…R-H76-19) и
НЕ маскируются.

**Статус: READY FOR H7.6 CORRECTION C AUDIT.**

READY означает ТОЛЬКО готовность исправленного архитектурного проекта к
независимому аудиту. Это НЕ разрешение на H7.6 implementation, НЕ
разрешение на изменение production-кода, НЕ разрешение на активацию
EXECUTION и НЕ разрешение на реальные или live orders: реализация
начинается только после аудита и ратификации владельцем (ROADMAP R1).
